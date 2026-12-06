# Đánh giá ứng dụng chạy ngắn, dịch vụ chạy lâu và môi trường co giãn

Một chương trình Java chạy trong vài giây, một dịch vụ API hoạt động nhiều ngày và một workload tự động tăng giảm số replica đều có thể dùng cùng JVM, nhưng chúng không có cùng mục tiêu vận hành. Ứng dụng chạy ngắn phải tính cả chi phí khởi động và kết thúc trong tổng thời gian xử lý. Dịch vụ chạy lâu có thể đầu tư thời gian warm-up để đạt throughput và latency ổn định. Môi trường co giãn phải cân bằng giữa khả năng đáp ứng tải, thời gian tạo instance mới, chi phí tài nguyên và thời gian drain khi scale-in.

Vì vậy, không nên chọn cấu hình JVM chỉ dựa trên một chỉ số như startup time, heap size hoặc CPU utilization. Cần hiểu workload thuộc nhóm nào, thời gian sống của process, mức biến động tải, tỷ lệ thời gian khởi động so với thời gian xử lý, trạng thái được giữ trong process và cách nền tảng tạo hoặc loại bỏ instance.

Ba nhóm thường gặp:

- **Ứng dụng chạy ngắn (short-lived):** process chạy một job, command, migration, batch nhỏ hoặc một lần xử lý event rồi thoát. Startup overhead có thể chiếm tỷ lệ lớn trong tổng thời gian.
- **Dịch vụ chạy lâu (long-lived):** process phục vụ request hoặc consumer liên tục trong nhiều giờ/ngày. JIT, cache, connection pool và GC behavior có thời gian đạt trạng thái ổn định.
- **Môi trường co giãn (elastic):** số instance thay đổi theo tải, lịch, queue hoặc chính sách scale. Instance có thể được tạo mới liên tục và bị dừng khi tải giảm; mỗi lần scale đều có startup, warm-up và drain cost.

Bài học này giúp đánh giá trade-off giữa ba mô hình, hiểu tác động tới JVM startup, JIT, GC, memory, thread và resource pools, đồng thời thiết kế autoscaling, rollout và benchmark phù hợp với từng workload.

## 1. Phân loại workload theo vòng đời

Không chỉ phân loại theo tên sản phẩm. Một dịch vụ có thể chứa cả request ngắn và task dài; một container chạy lâu có thể xử lý từng job độc lập; một job batch có thể được chia thành nhiều process ngắn.

| Nhóm | Thời gian sống của process | Mẫu tải | Mục tiêu thường ưu tiên |
|---|---|---|---|
| Command/job chạy ngắn | Giây đến phút | Một lần hoặc theo lịch | Tổng thời gian hoàn thành, độ tin cậy, chi phí mỗi job |
| Batch/worker chạy theo đợt | Phút đến giờ | Theo batch hoặc queue | Throughput, checkpoint, tài nguyên theo đợt |
| API/service chạy lâu | Giờ đến ngày | Liên tục hoặc có chu kỳ | p95/p99 latency, throughput, availability |
| Elastic service | Instance có thể sống ngắn hoặc lâu | Tăng/giảm theo tải | Scale response, capacity, cost và stability |
| Serverless/event function | Thời gian xử lý ngắn; runtime có thể được tái sử dụng | Theo invocation | Cold-start latency, concurrency và chi phí invocation |

### 1.1. Thời gian sống không giống thời gian xử lý

Một request có thể chỉ mất 30 ms trong một service chạy 30 ngày. Một batch job có thể xử lý 20 phút nhưng container chỉ tồn tại đúng 20 phút. Khi đánh giá JVM, cần phân biệt:
- Process lifetime.
- Thời gian từ process start tới readiness.
- Warm-up time.
- Thời gian xử lý hữu ích.
- Idle time.
- Shutdown/drain time.

Với workload chạy ngắn, startup và shutdown có thể chiếm phần lớn tổng lifecycle. Với service chạy lâu, các chi phí này thường được amortize qua rất nhiều request.

### 1.2. Đo tỷ lệ overhead

Một mô hình đơn giản:

~~~text
T_total = T_startup + T_warmup + T_work + T_shutdown
Overhead_ratio = (T_startup + T_warmup + T_shutdown) / T_total
~~~

Ví dụ:
- Job A chạy tổng cộng 4 giây, trong đó startup 1.5 giây và shutdown 0.1 giây. Overhead chiếm tỷ lệ đáng kể.
- Service B chạy 24 giờ, startup 4 giây và warm-up 30 giây. Chi phí đó nhỏ khi chia cho hàng triệu request, nhưng vẫn ảnh hưởng rollout và scale-out.

Đây là mô hình khái niệm. Khi đo thực tế, cần phân biệt cold start, warm start, time to first useful result và thời gian chờ scheduler/container platform.

## 2. Bài toán kinh tế của JVM theo workload

JVM có các chi phí cố định và biến đổi:
- Khởi tạo process và VM.
- Nạp class, linking và initialization.
- Khởi tạo framework và dependency.
- JIT profiling/compilation.
- GC và quản lý heap.
- Thread, connection pool và cache.
- Shutdown, flush và cleanup.

Lợi ích cũng thay đổi theo thời gian:
- JIT tối ưu các method nóng.
- Cache làm giảm công việc lặp lại.
- Connection pool tránh tạo kết nối liên tục.
- Class metadata và resource đã được khởi tạo.
- Runtime profile phản ánh workload thực tế.

### 2.1. JIT có thời gian để hoàn vốn hay không?

Với một job chạy 2 giây, method có thể chưa đủ nóng để đạt mức tối ưu cao nhất trước khi process thoát. Chi phí profiling và compilation có thể không được bù lại bằng thời gian tiết kiệm.

Với service chạy nhiều giờ, một method được gọi liên tục có thể được JIT tối ưu và giảm CPU mỗi request. Khi đó warm-up là khoản đầu tư có thể hoàn vốn.

Không có ngưỡng thời gian sống cố định cho mọi ứng dụng. JIT behavior phụ thuộc:
- Invocation count và loop backedge.
- Tiered compilation.
- Code path được thực thi.
- CPU quota.
- Compilation queue.
- Profile stability.
- JDK build và flags.

Đo workload thật thay vì giả định mọi service đều cần một warm-up duration giống nhau.

### 2.2. Chi phí khởi động có thể lặp lại trong môi trường elastic

Nếu autoscaler liên tục tạo và hủy instance, startup cost không còn là khoản một lần. Nó trở thành chi phí lặp lại:
- Mỗi replica mới cần tạo JVM và nạp class.
- Mỗi replica có thể mở connection pool.
- Cache local phải được nạp lại.
- JIT profile bắt đầu từ trạng thái mới.
- Instance mới có thể nhận traffic trước khi warm-up đủ.

Vì vậy, service có startup nhanh nhưng warm-up chậm vẫn có thể phản ứng kém khi scale-out.

### 2.3. Đánh giá theo đơn vị nghiệp vụ

Không chỉ so CPU hoặc memory trung bình. Có thể đo:
- Cost per job.
- Cost per 1,000 requests.
- Throughput per vCPU.
- p99 latency khi cold start.
- Thời gian tới first useful result.
- Tỷ lệ request được phục vụ bởi instance mới.
- Chi phí idle capacity.
- Số lần scale và lượng capacity dư/thiếu.

Chọn chỉ số phù hợp với mục tiêu sản phẩm. Một batch job có thể ưu tiên cost per record; API interactive thường quan tâm tail latency và availability.

## 3. Ứng dụng Java chạy ngắn

Ứng dụng chạy ngắn thường khởi động, thực hiện một công việc hữu hạn rồi thoát. Ví dụ:
- CLI tool.
- Database migration.
- Scheduled report.
- Batch partition worker.
- Build/test task.
- Event handler được khởi tạo theo invocation.
- Kubernetes Job hoặc CronJob.

### 3.1. Những chi phí startup cần đo

Một lần chạy có thể tiêu tốn thời gian cho:
1. Container/process creation.
2. JVM initialization.
3. Class loading và class initialization.
4. Framework bootstrap.
5. Dependency discovery/configuration.
6. Kết nối database, object storage hoặc message broker.
7. Nạp input và deserialize.
8. Warm-up hoặc JIT.
9. Thực hiện công việc.
10. Flush output và shutdown.

Nếu công việc hữu ích rất nhỏ, giảm framework bootstrap hoặc dùng một execution model nhẹ hơn có thể đem lại lợi ích lớn hơn tuning GC.

### 3.2. Giữ startup path nhỏ

Các cách giảm chi phí:
- Chỉ dùng framework/module thực sự cần.
- Tránh classpath scan rộng nếu có thể dùng metadata/generated indexes.
- Trì hoãn khởi tạo dependency tùy chọn.
- Tránh static initializer có I/O hoặc remote calls.
- Nạp cấu hình đúng một lần.
- Dùng connection hoặc client lifecycle có giới hạn.
- Giảm số lần tạo process phụ.
- Tránh warm-up không tạo lợi ích cho job ngắn.

Lazy initialization có thể giảm startup nhưng chuyển chi phí sang lần sử dụng đầu tiên. Với job chạy một lần, cần đo tổng thời gian chứ không chỉ thời gian tới main method.

### 3.3. JIT và compilation trong process ngắn

Một process ngắn có thể thoát trước khi phần lớn code được compile ở tier tối ưu. Tùy workload, có thể:
- Giữ tiered compilation mặc định và đo.
- Tránh ép compile sớm cho code chỉ chạy một lần.
- Giảm công việc framework trước phần xử lý hữu ích.
- Dùng CDS để giảm class loading/bootstrap khi phù hợp.
- Đánh giá native executable cho workload startup-critical.
- Tối ưu thuật toán và I/O trước khi thay đổi compiler flags.

Không tắt JIT theo mặc định cho mọi job. Một job xử lý lượng dữ liệu lớn trong vài phút vẫn có thể hưởng lợi từ compilation. So sánh end-to-end runtime trên cùng input.

### 3.4. GC trong process ngắn

Một job ngắn có thể:
- Chưa chạy nhiều chu kỳ GC.
- Cấp phát object tạm trong một đợt rồi thoát.
- Có live set tăng theo kích thước batch.
- Tạo nhiều buffer lớn và gặp memory peak.
- Bị giới hạn bởi container memory trước khi GC có cơ hội thu hồi.

Với workload này, đo peak memory và allocation rate rất quan trọng. Không tuning collector chỉ dựa trên pause count của một lần chạy ngắn. Nếu job kết thúc ngay sau xử lý, throughput và peak memory có thể quan trọng hơn pause distribution.

### 3.5. Exit nhanh và tính đúng đắn

Job phải đảm bảo:
- Output được commit hoặc ghi bền vững.
- Message chỉ được acknowledge sau khi xử lý thành công.
- Temporary file được quản lý.
- Transaction có rollback/recovery.
- Retry không tạo side effect trùng.
- Exit code phản ánh thành công/thất bại.
- Log và metrics được flush trong giới hạn.

Không dựa vào shutdown hook để commit công việc quan trọng nếu có thể thiết kế transaction/checkpoint rõ ràng. Shutdown hook có thể không chạy khi process bị SIGKILL hoặc node failure.

## 4. Dịch vụ Java chạy lâu

Service chạy lâu có đủ thời gian để JIT, cache và runtime ổn định. Mục tiêu thường là giữ throughput và latency ổn định dưới tải biến động.

### 4.1. Warm-up và steady state

Sau startup, service có thể đi qua các pha:
- Framework initialization.
- Dependency connection.
- Cache warm-up.
- Class loading.
- JIT profiling và compilation.
- GC adaptation.
- Connection pool ramp-up.
- Steady state.

Không đánh giá performance chỉ từ một request đầu tiên hoặc một benchmark đã chạy lâu mà không ghi rõ warm-up. Báo cáo cần tách cold-start performance và steady-state performance.

### 4.2. JIT profile và code cache

Trong service chạy lâu:
- Method nóng có thể được compile.
- Runtime profile giúp tối ưu branch và call sites.
- Compilation có thể tăng CPU trong giai đoạn đầu hoặc khi workload đổi.
- Deoptimization có thể xảy ra khi giả định tối ưu không còn đúng.
- Code cache có giới hạn và có thể cần theo dõi.

Khi traffic pattern thay đổi, profile mới có thể làm hiệu năng khác baseline. JFR và compiler logs có thể giúp xác định compilation/deoptimization activity, nhưng chỉ bật chi tiết khi cần điều tra.

### 4.3. Cache và connection pools

Cache local và connection pool có thể cải thiện latency, nhưng cũng tạo memory footprint:
- Cache không có eviction có thể tăng theo thời gian.
- Cache per replica làm tổng memory tăng theo số replica.
- Mỗi instance mở pool riêng làm số connection toàn hệ thống tăng khi scale-out.
- Idle pool có thể giữ native buffers và socket resources.
- Warm-up đồng loạt có thể tạo tải lên backend.

Capacity planning phải tính tổng pool size trên mọi replica, không chỉ max pool size của một process.

### 4.4. GC và live set trong service dài hạn

Theo dõi:
- Post-GC live set.
- Allocation rate.
- Old generation occupancy.
- GC pause distribution.
- Concurrent cycle duration.
- Promotion/retention.
- Metaspace/class unloading.
- Native/direct memory.

Một service ổn định thường có baseline có thể lặp lại. Nếu post-GC live set tăng liên tục qua nhiều giờ/ngày, điều tra object retention, cache, class loader hoặc workload growth.

### 4.5. Thread và resource lifecycle

Service dài hạn dễ gặp:
- Thread leak.
- Executor queue tăng.
- Connection pool leak.
- File descriptor leak.
- ThreadLocal giữ object lâu.
- Scheduled task không hủy.
- Native resource không giải phóng.

Dùng JFR, thread dump, metrics và soak test để phát hiện xu hướng. Một test ngắn có thể không bộc lộ leak tăng chậm.

## 5. Môi trường co giãn và autoscaling

Elastic environment thay đổi số instance theo tải hoặc chính sách. Mỗi lần scale-out tạo capacity mới nhưng cũng tạo startup, warm-up và resource initialization cost. Mỗi lần scale-in loại bỏ capacity và có thể gián đoạn công việc nếu drain không đúng.

### 5.1. Scale-out

Scale-out có thể xảy ra khi:
- CPU utilization tăng.
- Request queue hoặc lag tăng.
- In-flight requests vượt ngưỡng.
- Custom latency/throughput metric tăng.
- Lịch dự báo traffic sắp đến.
- Có backlog trong message broker.

Instance mới cần thời gian:
- Schedule lên node.
- Pull image.
- Mount volume.
- Start container/JVM.
- Initialize framework.
- Kết nối dependency.
- Warm-up.
- Chuyển Ready.

Thời gian từ metric trigger tới capacity hữu ích gọi là scale response time. Autoscaler cần phản ứng trước khi backlog vượt SLO, hoặc giữ một phần capacity dự phòng.

### 5.2. Scale-in

Scale-in giảm số instance khi tải thấp. Cần:
- Chọn instance có thể rút khỏi service.
- Ngừng nhận request mới.
- Drain in-flight work.
- Dừng consumers theo semantics.
- Đóng resource.
- Thoát trước grace period.
- Bảo đảm task/message chưa hoàn tất được retry hoặc phục hồi.

Scale-in quá nhanh có thể tạo churn: instance bị hủy ngay sau khi vừa warm-up, rồi lại được tạo khi traffic tăng.

### 5.3. Scale-to-zero

Scale-to-zero tiết kiệm idle capacity nhưng tạo cold-start latency khi workload quay lại. Nó phù hợp hơn với:
- Event-driven jobs.
- Workload chấp nhận queueing.
- Scheduled task không cần response tức thời.
- API có thể chấp nhận cold-start hoặc có buffering.

Với API interactive có latency SLO nghiêm ngặt, scale-to-zero có thể không phù hợp nếu startup/warm-up kéo dài. Có thể giữ min replicas hoặc dùng provisioned/warm capacity.

### 5.4. Hysteresis và stabilization

Nếu ngưỡng scale-up và scale-down quá gần nhau, hệ thống có thể dao động:
- Scale-out vì CPU tăng.
- Instance mới làm CPU giảm.
- Scale-in ngay.
- CPU lại tăng.
- Scale-out lặp lại.

Dùng:
- Scale-up nhanh hơn scale-down khi cần bảo vệ latency.
- Stabilization window cho scale-in.
- Cooldown phù hợp.
- Minimum/maximum replicas.
- Rate limits cho số replica thay đổi mỗi lần.
- Queue depth và latency signals thay vì chỉ CPU nếu workload I/O-bound.

Không chọn ngưỡng chỉ theo cảm tính. Phải kiểm thử với traffic ramp, spike và idle periods.

## 6. JVM startup trong môi trường elastic

Trong môi trường co giãn, startup cost được trả lại nhiều lần. Cần tối ưu cả JVM và nền tảng.

### 6.1. Container image và image pull

Startup có thể bị chi phối bởi:
- Image size.
- Image layer cache trên node.
- Registry latency.
- Multi-architecture manifest resolution.
- Volume mount.
- Init containers.
- Security scanning hoặc admission policies.

Tối ưu image có thể giảm scale response time, nhưng không loại bỏ class loading, JIT và application warm-up.

### 6.2. JVM/container awareness

JVM cần nhìn thấy đúng CPU và memory limits để chọn ergonomics phù hợp. Trong container, CPU quota thấp có thể làm:
- JIT compilation chậm.
- GC concurrent work chậm.
- Startup kéo dài.
- Health endpoint bị trễ khi CPU throttled.

Kiểm tra runtime flags và thông tin container mà JVM nhận diện:

~~~shell
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
java -XshowSettings:system -version
~~~

Cú pháp và output phụ thuộc JDK/vendor. Không giả định container awareness hoạt động giống nhau trên mọi JDK cũ hoặc runtime tùy biến.

### 6.3. CPU quota và JVM parallelism

Các số lượng thread mặc định có thể dựa trên số processor JVM nhìn thấy. CPU quota/cpuset ảnh hưởng giá trị này và hiệu năng startup.

Nếu quota quá thấp:
- JIT compiler cạnh tranh với application threads.
- GC worker thiếu CPU.
- Warm-up bị kéo dài.
- Probe có thể timeout.

Nếu tăng quota:
- Startup và throughput có thể cải thiện.
- Nhưng node capacity và chi phí tăng.
- Nhiều replica scale-out có thể làm tổng CPU demand vượt node capacity.

Đo startup time cùng CPU throttling, không chỉ CPU request/limit trên manifest.

## 7. Chọn chiến lược giảm startup cost

Không có một kỹ thuật phù hợp cho mọi workload. Các lựa chọn thường gặp:

| Kỹ thuật | Lợi ích chính | Trade-off/giới hạn |
|---|---|---|
| Giảm framework và classpath | Ít class và initialization hơn | Có thể giảm tính năng hoặc yêu cầu thay đổi kiến trúc |
| Lazy initialization | Giảm startup work | Tăng latency lần dùng đầu tiên |
| CDS/AppCDS | Giảm một phần class loading/bootstrap | Archive phải phù hợp JDK/classpath/module layout |
| AOT/cache profile theo framework | Có thể giảm runtime discovery hoặc compilation | Phụ thuộc framework/JDK và build pipeline |
| GraalVM Native Image | Startup nhanh, footprint runtime có thể thấp | Build phức tạp, compatibility/reflection/resource constraints và trade-off throughput |
| CRaC/checkpoint-restore | Có thể khởi động nhanh từ trạng thái đã chuẩn bị | Phụ thuộc JDK/platform, resource phải reinitialize và checkpoint phải an toàn |
| Giữ warm instances | Giảm cold-start cho request | Tốn idle capacity |
| Image/layer caching | Giảm thời gian pull/start container | Phụ thuộc node placement và registry/cache policy |

### 7.1. Class Data Sharing

CDS lưu một số class metadata trong archive để JVM có thể chia sẻ và nạp hiệu quả hơn. AppCDS có thể mở rộng cho class ứng dụng trong các cấu hình được hỗ trợ.

CDS có thể giúp startup, nhưng không tự làm:
- Database connection sẵn sàng.
- Cache được nạp.
- JIT profile hoàn tất.
- Native library có đúng ABI.
- Remote dependency khỏe.

Đo riêng JVM bootstrap và application readiness để biết phần nào được cải thiện.

### 7.2. Native Image

Native Image biên dịch ứng dụng Java thành executable native trước khi chạy. Nó có thể giảm startup time và memory footprint cho một số workload, đặc biệt process ngắn hoặc scale-to-zero.

Trade-off:
- Build-time analysis cần biết class/resource/reflection patterns.
- Một số framework cần configuration hoặc metadata.
- Runtime behavior và GC khác JVM mode.
- Peak throughput có thể khác.
- Binary phải build cho OS/architecture target.
- Debugging và profiling cần công cụ phù hợp.
- Build pipeline và artifact matrix phức tạp hơn.

Không chọn Native Image chỉ vì startup benchmark tốt. So sánh total cost, throughput, memory peak, compatibility và vận hành trong môi trường thật.

### 7.3. CRaC và checkpoint/restore

CRaC (Coordinated Restore at Checkpoint) cho phép checkpoint một JVM ở trạng thái đã khởi tạo và restore để giảm startup work trên môi trường hỗ trợ. Khả năng dùng phụ thuộc JDK distribution, OS/kernel và platform integration.

Trước checkpoint cần xử lý resource không thể giữ qua restore:
- Socket và connection pools.
- File descriptors.
- Timers và background threads.
- Random state hoặc secrets theo policy.
- Native handles.
- External leases và locks.

Sau restore, resource phải được reinitialize hoặc xác minh. Không restore một snapshot chứa connection đã stale rồi giả định nó vẫn hợp lệ. Kiểm thử cả checkpoint, restore, readiness và shutdown trên đúng môi trường triển khai.

## 8. JIT warm-up theo workload

### 8.1. Service dài hạn

Có thể dùng warm-up có kiểm soát:
- Gọi critical code paths với dữ liệu an toàn.
- Nạp serializer/query/template phổ biến.
- Tạo cache entry cần thiết.
- Đo compilation và latency.
- Chuyển Ready sau khi các điều kiện phục vụ đạt yêu cầu.

Warm-up phải tránh side effects nghiệp vụ. Không gọi API có thể charge payment, gửi email hoặc tạo message thật.

### 8.2. Job ngắn

Job ngắn nên tập trung vào phần xử lý hữu ích. Nếu warm-up riêng kéo dài gần bằng thời gian job, nó có thể làm tổng runtime tệ hơn.

Dùng workload thực tế để so:
- Không warm-up riêng.
- Warm-up nhẹ cho critical path.
- CDS/AppCDS.
- Native Image hoặc kỹ thuật startup khác nếu phù hợp.

### 8.3. Elastic service

Có thể dùng warm-up trước khi đánh dấu Ready, nhưng phải cân bằng:
- Warm-up quá dài làm capacity mới đến muộn.
- Warm-up quá nhẹ khiến request đầu tiên chịu latency lớn.
- Warm-up đồng loạt làm backend quá tải.
- Warm-up tạo cache per replica làm memory tăng theo số instance.

Có thể pre-warm một số instance trước peak, dùng startup tasks có giới hạn hoặc giữ min replicas. Chọn theo dự báo tải và chi phí.

## 9. GC và memory sizing theo vòng đời

### 9.1. Short-lived process

Ưu tiên:
- Peak memory thấp và predictable.
- Không tạo batch/object graph lớn hơn cần thiết.
- Đọc input theo streaming/chunk khi phù hợp.
- Đóng file/socket/native resources.
- Không tạo cache lớn nếu process chỉ chạy một lần.
- Chọn heap đủ cho workload nhưng không chiếm hết container budget.

Một process ngắn vẫn có thể gặp GC pause hoặc OOME nếu allocation burst lớn. Đừng bỏ qua GC chỉ vì lifetime ngắn.

### 9.2. Long-lived service

Ưu tiên:
- Live set ổn định.
- Allocation rate phù hợp CPU và collector.
- Pause/latency trong SLO.
- Metaspace và native memory không tăng vô hạn.
- Theo dõi leak qua soak test.
- Heap có headroom cho burst và promotion.

Chọn collector theo latency/throughput objective, JDK và workload. G1, ZGC, Shenandoah hoặc Parallel có trade-off khác nhau; không có collector tối ưu cho mọi service.

### 9.3. Elastic replicas

Mỗi replica có memory footprint riêng. Tổng memory cluster có thể tăng theo replica count:

~~~text
Cluster memory demand
  ≈ replica_count × per_replica_memory
    + node/system overhead
    + sidecars
    + rollout overlap
~~~

Đây là mô hình capacity planning gần đúng. Khi rollout hoặc scale-out, old và new replicas có thể cùng tồn tại; peak memory/CPU có thể lớn hơn steady state.

Không chỉ đặt Xmx theo memory limit của một pod. Tính tổng cluster capacity, node packing, sidecar memory và surge replicas.

### 9.4. Heap ergonomics và container headroom

Memory limit không phải Xmx. Process còn có Metaspace, code cache, direct buffers, thread stacks, GC/JIT structures, JNI/native libraries và OS-accounted memory.

Với elastic workloads, replica count thay đổi nên tổng native resource demand cũng thay đổi. Theo dõi:
- Heap used/committed/max.
- Post-GC live set.
- Direct/mapped buffer pools.
- Metaspace và code cache.
- Thread count và stack.
- RSS/PSS và cgroup current/peak.
- Memory high/max/oom events.
- Memory per replica theo traffic.

### 9.5. Không đặt heap theo peak một cách máy móc

Heap quá nhỏ có thể làm GC dày; heap quá lớn có thể:
- Tăng memory footprint per replica.
- Giảm số pod có thể đặt trên node.
- Tăng scale-out cost.
- Đẩy container vượt limit do native headroom thiếu.
- Làm rollout surge vượt node capacity.

Chọn heap dựa trên live set, allocation, pause target, container limit và replica density.

## 10. Thread pools, connection pools và concurrency

### 10.1. Long-lived services

Thread pool và connection pool giúp tái sử dụng resource, nhưng cần giới hạn:
- Pool size.
- Queue capacity.
- Idle timeout.
- Connection lifetime.
- Request timeout.
- Backpressure.
- Shutdown behavior.

Một pool không giới hạn có thể tăng dần theo tải và làm process mất memory hoặc chạm PID/file descriptor limits.

### 10.2. Short-lived jobs

Job ngắn không nên tạo pool lớn nếu chỉ xử lý vài task. Startup pool và connection setup có thể đắt hơn công việc. Dùng resource scope theo job và đóng khi hoàn tất.

Nếu job được chia thành nhiều partition, giới hạn concurrency theo capacity của database, object store hoặc API. Không tạo một thread cho mỗi record mà không có backpressure.

### 10.3. Elastic scaling và tổng connection count

Nếu mỗi replica mở connection pool max 40 và autoscaler tăng từ 3 lên 20 replicas, theoretical maximum connection có thể lên tới 800, chưa tính admin/consumer connections.

Công thức capacity đơn giản:

~~~text
maximum_backend_connections
  ≈ replicas_max × pool_max_per_replica
    + non_application_connections
~~~

Đây là upper bound, không phải usage dự đoán. Nhưng nó giúp phát hiện scale-out có thể làm backend quá tải. Cân nhắc pool nhỏ hơn, global concurrency limit, proxy/pooler hoặc quota theo service.

### 10.4. Virtual threads không loại bỏ giới hạn dependency

Virtual threads có thể cho phép nhiều task chờ I/O với chi phí platform thread thấp hơn. Chúng không làm database có thêm connection hoặc API có thêm capacity.

Vẫn cần:
- Semaphore/bulkhead.
- Connection pool.
- Rate limiting.
- Timeout.
- Queue bounds.
- Cancellation.
- Backpressure.

Khi scale-out và virtual threads cùng tăng concurrency, downstream overload có thể xảy ra nhanh hơn nếu không có giới hạn ở tầng nghiệp vụ.

## 11. State, cache và dữ liệu bền vững

Elasticity làm process-local state trở nên dễ mất hơn. Một replica có thể bị scale-in bất kỳ lúc nào theo policy, hoặc node có thể mất đột ngột.

### 11.1. Externalize state khi cần

Dữ liệu cần tồn tại qua restart nên được đặt trong:
- Database.
- Durable message broker.
- Object storage.
- Distributed cache có persistence/replication phù hợp.
- Checkpoint hoặc journal bền vững.

Process-local cache có thể giữ dữ liệu tạm hoặc có thể tái tạo. Không dùng local heap làm nguồn sự thật duy nhất cho trạng thái nghiệp vụ cần sống qua instance replacement.

### 11.2. Cache per replica

Cache local giúp giảm network latency nhưng:
- Mỗi replica nạp lại cache khi scale-out.
- Tổng memory tăng theo replica count.
- Cache invalidation giữa replicas phức tạp.
- Scale-in làm mất cache warm.
- Rollout có thể tạo cache stampede.

Thiết kế:
- TTL/eviction.
- Jitter khi refresh.
- Request coalescing.
- Pre-warm có giới hạn.
- Shared cache khi cần consistency.
- Capacity limit per replica.

### 11.3. Job và message processing

Với job hoặc consumer:
- Dùng checkpoint bền vững.
- Acknowledge message sau khi xử lý đúng semantics.
- Idempotency key cho retry.
- Lease/visibility timeout phù hợp.
- Xử lý duplicate delivery.
- Drain trước khi dừng consumer.
- Có thể resume từ partition/checkpoint.

Không giả định shutdown hook luôn có thời gian lưu state. Process có thể bị force kill.

## 12. Autoscaling signals và cấu hình

Autoscaler cần tín hiệu phản ánh demand thực tế và thời gian tạo capacity.

### 12.1. CPU utilization

CPU hữu ích cho CPU-bound workload. Nhưng với I/O-bound service:
- CPU có thể thấp trong khi queue và latency tăng.
- Connection pool có thể cạn dù CPU thấp.
- Downstream có thể là bottleneck.
- Scale-out có thể làm dependency quá tải hơn.

Trong Kubernetes HPA, CPU utilization thường được tính so với CPU requests. Nếu request không được cấu hình phù hợp, signal có thể không phản ánh ý định scale.

### 12.2. Queue depth và consumer lag

Với worker:
- Queue depth.
- Oldest message age.
- Consumer lag.
- Processing rate.
- In-flight tasks.
- Time to drain backlog.

Các metrics này có thể phù hợp hơn CPU cho workload chờ I/O. Tuy nhiên, cần giới hạn số worker để tránh dồn tải vào downstream.

### 12.3. Latency và concurrency

Với API:
- p95/p99 latency.
- Request rate.
- In-flight requests.
- Queue wait.
- Rejection/timeout rate.
- Saturation của connection pool.

Latency là chỉ số kết quả, có thể trễ hơn demand signal. Kết hợp request rate và concurrency để scale trước khi SLO bị vi phạm.

### 12.4. Min/max replicas và stabilization

Thiết kế autoscaling cần:
- Min replicas để giữ warm capacity.
- Max replicas theo node/backend capacity.
- Scale-up policy đáp ứng spike.
- Scale-down stabilization để tránh churn.
- Cooldown và rate limits.
- Pod startup budget.
- Readiness/warm-up.
- Rollout overlap.

Min replicas cao giảm cold start nhưng tăng idle cost. Max replicas cao không có ích nếu database hoặc node không đủ capacity.

### 12.5. Ví dụ HPA

Ví dụ minh họa autoscaling theo CPU:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: jvm-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: jvm-api
  minReplicas: 3
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
~~~

Đây chỉ là ví dụ. Cần cấu hình CPU requests trên container và kiểm tra capacity backend. Stabilization window, policy và target phải được chọn dựa trên tải và thời gian startup thực tế.

## 13. Lựa chọn runtime và deployment model

| Workload | Chiến lược thường đáng cân nhắc | Rủi ro cần đo |
|---|---|---|
| CLI/job vài giây | JVM đơn giản, startup path nhỏ, CDS nếu phù hợp | Startup chiếm phần lớn runtime |
| Batch vài phút/giờ | JVM mode với JIT, heap theo batch, checkpoint | Peak memory, allocation và retry |
| API chạy lâu | Warm-up có kiểm soát, JIT steady state, GC theo SLO | Tail latency, leak và resource pools |
| Elastic API | Min warm replicas, readiness sau warm-up, autoscale có hysteresis | Cold start, connection surge, churn |
| Event function scale-to-zero | Startup tối ưu, concurrency limit, idempotency | Cold-start latency và burst |
| CPU-bound worker | CPU quota phù hợp, JIT, bounded parallelism | CPU saturation và node capacity |
| I/O-bound worker | Virtual threads/async tùy workload, backpressure | Downstream capacity và queue growth |

Không có một lựa chọn đúng cho mọi trường hợp. Một service có thể dùng JVM mode cho API dài hạn và Native Image cho một command startup-critical trong cùng sản phẩm nếu complexity và build pipeline cho phép.

## 14. Benchmark đúng theo vòng đời

Benchmark chỉ steady state sẽ bỏ qua cold start. Benchmark chỉ cold start lại không phản ánh JIT và cache của service dài hạn.

### 14.1. Các kịch bản cần đo

1. **Cold start:** node/image cache không có hoặc process mới.
2. **Warm start:** image/layer và host cache đã có.
3. **First request:** latency của request đầu.
4. **Warm-up curve:** latency/throughput theo thời gian.
5. **Steady state:** khi JIT/cache/runtime đã ổn định.
6. **Scale-out:** từ metric trigger tới capacity Ready.
7. **Scale-in:** thời gian drain và resource release.
8. **Burst:** traffic tăng nhanh hơn tốc độ startup.
9. **Soak:** chạy lâu để phát hiện leak và drift.
10. **Restart/recovery:** process bị dừng giữa công việc.

### 14.2. Giữ điều kiện so sánh

Khi so JVM mode, CDS, Native Image hoặc CRaC:
- Cùng workload/input.
- Cùng OS/CPU architecture.
- Cùng CPU quota và memory limit.
- Cùng dependency versions.
- Cùng network/backend conditions.
- Cùng concurrency.
- Tách build time khỏi runtime cost.
- Ghi rõ warm/cold cache.
- Chạy đủ lần để đánh giá variance.

Không so một lần cold start trên node mới với một lần warm start trên node đã cache image rồi kết luận runtime A nhanh hơn runtime B.

### 14.3. Metrics cần thu

| Nhóm | Metrics |
|---|---|
| Startup | Process start, JVM ready, application ready, first useful result |
| JIT | Compilation activity, CPU during warm-up, code cache |
| GC | Pause, throughput, allocation, live set |
| Memory | Heap, RSS/PSS, cgroup current/peak, direct buffers |
| CPU | CPU usage, throttling, quota, per-request CPU |
| Elasticity | Scale trigger, pod scheduled, container started, Ready time |
| Service | RPS, p95/p99, error/timeout, in-flight |
| Shutdown | Drain duration, unfinished tasks, exit time, forced termination |
| Cost | CPU/memory seconds, cost per request/job, idle capacity |

### 14.4. JFR và log theo giai đoạn

JFR có thể ghi class loading, compilation, GC, allocation, thread và CPU samples. Dùng recording ngắn tập trung vào startup hoặc warm-up khi điều tra. Gắn custom application events cho các phase như dependency initialization, cache warm-up và readiness transition.

Không bật mọi event verbose lâu dài mà không đánh giá overhead và file size. Kiểm tra event metadata của đúng JDK.

## 15. Ví dụ đánh giá

### 15.1. CLI xử lý một file nhỏ

Tình huống:
- Process chạy 1–3 giây.
- Framework bootstrap mất 1 giây.
- Công việc hữu ích mất 0.5 giây.
- JIT không có nhiều thời gian tối ưu.

Đánh giá:
- Giảm startup path và dependency.
- Dùng CDS nếu đo thấy class loading là bottleneck.
- Tránh warm-up nhân tạo.
- So sánh JVM với Native Image nếu startup là yêu cầu quan trọng.
- Đo end-to-end time, binary compatibility và operational complexity.

### 15.2. API service chạy nhiều ngày

Tình huống:
- Startup 5 giây.
- Warm-up 30 giây.
- Sau warm-up throughput ổn định.
- p99 mục tiêu chặt.

Đánh giá:
- Readiness chỉ true khi critical warm-up hoàn tất.
- Giữ một số warm replicas.
- Theo dõi JIT, GC và live set.
- Soak test để tìm leak.
- Drain request trước scale-in.
- Tối ưu steady-state latency và resource cost.

### 15.3. Worker xử lý queue theo burst

Tình huống:
- Queue có thể tăng nhanh.
- Worker mới cần 15 giây để Ready.
- CPU không cao vì phần lớn thời gian chờ database.
- Backlog tăng khi burst tới.

Đánh giá:
- Scale theo queue depth/oldest message age, không chỉ CPU.
- Giữ min warm workers nếu latency backlog quan trọng.
- Giới hạn connection pool tổng trên toàn bộ replicas.
- Đặt concurrency per worker theo database capacity.
- Dùng checkpoint/idempotency để scale-in an toàn.
- Dùng stabilization để tránh churn.

### 15.4. API scale-to-zero

Tình huống:
- Ban đêm ít traffic.
- Startup/warm-up 8 giây.
- SLO cho request đầu là 1 giây.

Đánh giá:
- Scale-to-zero không đáp ứng cold-start SLO nếu không có cơ chế buffering hoặc pre-warm.
- Giữ min replica hoặc provisioned capacity.
- Có thể dùng queue để chấp nhận delayed response cho tác vụ không tương tác.
- Đo cold-start distribution, không chỉ median.

### 15.5. Native Image cho một service elastic

Tình huống:
- JVM mode startup lâu.
- Service thường scale từ 0 hoặc scale-out nhanh.
- Native Image giảm startup đáng kể nhưng peak throughput thấp hơn một workload cụ thể.

Đánh giá:
- So cost per request/job thay vì chỉ startup.
- Kiểm tra memory peak, binary size và architecture matrix.
- Xác minh reflection/resources/native dependencies.
- Đánh giá build pipeline và debugging.
- Chỉ chọn nếu tổng latency/cost/operations tốt hơn theo mục tiêu.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mọi Java service đều cần warm-up giống nhau | Warm-up có lợi khác nhau theo process lifetime và workload |
| JIT luôn hoàn vốn | Process ngắn có thể thoát trước khi code path được tối ưu đủ |
| Startup time là time to ready | Còn framework, dependency, cache và warm-up |
| Service chạy lâu không cần quan tâm startup | Rollout và scale-out vẫn trả startup cost |
| Scale-out chỉ cần tăng replicas | Instance mới cần image pull, startup, warm-up và dependency capacity |
| Scale-to-zero luôn tiết kiệm tốt nhất | Cold-start latency có thể vi phạm SLO |
| CPU thấp nghĩa service còn dư capacity | I/O wait, queue và dependency pool có thể đang nghẽn |
| Virtual threads loại bỏ concurrency limit | Downstream connections, rate limits và CPU vẫn hữu hạn |
| Mỗi replica có pool size riêng nên không ảnh hưởng nhau | Tổng connection tăng theo replicas × pool size |
| Heap used là toàn bộ container memory | Native, direct buffers, stacks, mappings và sidecars cũng dùng memory |
| Tăng Xmx luôn cải thiện throughput | Có thể giảm replica density hoặc gây container OOM |
| Native Image luôn nhanh hơn cho mọi workload | Trade-off throughput, compatibility, build và profiling phải được đo |
| Readiness có thể true ngay khi port listen | Instance có thể chưa warm hoặc chưa kết nối dependency |
| Scale-in có thể kill pod ngay khi CPU thấp | Phải drain request/task và giữ idempotency |
| Benchmark steady state đại diện cold start | Cần đo cold, warm, scale-out, scale-in và soak riêng |

## 17. Quy trình ra quyết định và kiểm thử

1. **Mô tả workload:** process lifetime, request/job duration, traffic shape, idle periods và state.
2. **Đặt mục tiêu:** startup-to-ready, first-result latency, throughput, p99, cost per job/request và availability.
3. **Đo baseline:** JVM startup, framework initialization, warm-up, work time và shutdown.
4. **Phân tích JIT:** xác định code path có đủ thời gian hưởng lợi từ compilation hay không.
5. **Phân tích GC/memory:** live set, allocation, peak heap, native memory và container headroom.
6. **Đánh giá resource pools:** thread, connection, queue, cache và file descriptors.
7. **Đánh giá elasticity:** scale trigger, scale response time, min/max replicas, stabilization và backend capacity.
8. **Chọn chiến lược startup:** JVM tuning, CDS/AppCDS, lazy/eager initialization, Native Image hoặc checkpoint/restore nếu môi trường hỗ trợ.
9. **Thiết kế readiness:** chỉ đưa instance vào traffic khi critical initialization/warm-up đạt yêu cầu.
10. **Thiết kế scale-in:** drain, cancellation, checkpoint, transaction và shutdown deadline.
11. **Benchmark cold/warm/steady:** cùng workload, CPU, memory, OS và dependency conditions.
12. **Stress scale-out:** tạo burst và đo backlog, capacity arrival, connection surge và node saturation.
13. **Soak test:** chạy lâu để phát hiện leak, cache growth và resource drift.
14. **Kiểm tra recovery:** restart giữa job/request, retry và idempotency.
15. **So sánh tổng chi phí:** CPU/memory seconds, idle capacity, cost per useful work và operational complexity.
16. **Triển khai theo giai đoạn:** canary, quan sát metrics và rollback nếu SLO hoặc resource budget xấu đi.

## 18. Ghi nhớ

- Short-lived process cần tối ưu tổng lifecycle; startup, warm-up và shutdown có thể chiếm phần lớn runtime.
- Long-lived service có thể amortize startup và JIT cost qua nhiều request, nhưng cần theo dõi steady state, leak và drift.
- Elastic workload trả startup/warm-up cost mỗi lần scale-out; scale-in cần drain và cleanup.
- JIT có lợi khi code path đủ nóng và process sống đủ lâu; không có một warm-up threshold chung.
- Job ngắn không nhất thiết cần warm-up nhân tạo; đo end-to-end time.
- CDS/AppCDS giảm một phần class loading; không thay thế dependency initialization hoặc JIT warm-up.
- Native Image có thể giảm cold start nhưng có trade-off build, compatibility, profiling và throughput.
- CRaC/checkpoint-restore phụ thuộc JDK/platform; resource và connection phải được xử lý trước checkpoint và sau restore.
- GC strategy phải theo workload và SLO; process ngắn vẫn có thể bị allocation burst/OOM.
- Memory per replica nhân với replica count; rollout overlap và sidecars làm peak capacity tăng.
- Thread/connection pools cần tính tổng capacity toàn cluster, không chỉ từng process.
- Virtual threads không làm tăng capacity của database hoặc downstream.
- Autoscaling cần tín hiệu phù hợp như CPU, queue depth, lag, latency và concurrency; dùng hysteresis để tránh churn.
- Scale-to-zero tiết kiệm idle cost nhưng có cold-start penalty; giữ warm capacity nếu SLO yêu cầu.
- Readiness phải phản ánh khả năng phục vụ thực tế; shutdown phải drain request/task trong grace period.
- Benchmark phải tách cold start, warm start, first request, steady state, scale-out, scale-in và soak.
- Chọn runtime/deployment model theo cost per useful work, latency, throughput, memory, availability và độ phức tạp vận hành.

Để đánh giá đúng một ứng dụng Java, hãy bắt đầu từ vòng đời và hình dạng tải. Với job ngắn, giảm chi phí trước và sau phần xử lý hữu ích; với service dài hạn, tối ưu warm-up và steady state; với môi trường co giãn, tính cả thời gian tạo capacity, cache/connection surge và drain khi scale-in. Khi benchmark bao phủ cold start, steady state và các lần scale thực tế, quyết định về JVM, GC, runtime và autoscaling mới phản ánh đúng chi phí vận hành.

## Tài liệu tham khảo

- Java launcher and JVM options: https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html
- HotSpot Garbage Collection Tuning Guide: https://docs.oracle.com/en/java/javase/24/gctuning/
- Class Data Sharing: https://docs.oracle.com/en/java/javase/24/vm/class-data-sharing.html
- JEP 295 — Ahead-of-Time Compilation: https://openjdk.org/jeps/295
- GraalVM Native Image documentation: https://www.graalvm.org/latest/reference-manual/native-image/
- CRaC project documentation: https://crac.org/
- Kubernetes Horizontal Pod Autoscaling: https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/
- Kubernetes Pod lifecycle and termination: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Kubernetes Deployments: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- Java Flight Recorder: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/package-summary.html
- Java ExecutorService: https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/ExecutorService.html

