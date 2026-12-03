# Phân biệt lỗi khởi động, treo, chậm, rò rỉ và kết thúc đột ngột

## 1. Vì sao các triệu chứng dễ bị nhầm lẫn?

Một chương trình không phản hồi có thể đang khởi động chưa xong, bị treo khi chờ tài nguyên, xử lý quá chậm, cạn tài nguyên do rò rỉ hoặc đã crash nhưng một supervisor đang tự khởi động lại. Những tình huống này có thể tạo ra biểu hiện bên ngoài giống nhau: người dùng không nhận được kết quả, request timeout hoặc cửa sổ ứng dụng biến mất.

Tuy nhiên, nguyên nhân và cách xử lý rất khác nhau. Tăng timeout không sửa được deadlock. Restart liên tục không xử lý được memory leak. Tăng worker có thể làm overload nặng hơn. Cài lại package không giải quyết được dependency bên ngoài đang mất kết nối. Muốn sửa đúng, trước hết phải xác định **điều gì đã xảy ra, xảy ra ở tầng nào và bắt đầu từ thời điểm nào**.

Bài này phân biệt năm nhóm vấn đề thường gặp:

1. **Startup failure:** chương trình không khởi động được hoặc không hoàn tất giai đoạn khởi tạo.
2. **Hang:** chương trình hoặc một phần công việc không tiến triển dù vẫn còn tồn tại.
3. **Slowness:** chương trình vẫn tiến triển nhưng latency cao hoặc throughput thấp.
4. **Resource leak:** tài nguyên được giữ hoặc tích lũy mà không được giải phóng đúng vòng đời.
5. **Crash/abnormal termination:** process hoặc thành phần thực thi kết thúc bất thường.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Các khái niệm dưới đây áp dụng cho process, service, worker, engine, VM, ứng dụng desktop, hệ thống nhúng và phần mềm phân tán.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt năm nhóm triệu chứng và xác định phạm vi ảnh hưởng.
2. Dùng timeline để tìm thời điểm lỗi bắt đầu.
3. Thu thập log, metric, trace, stack dump và crash dump đúng cách.
4. Phân biệt hang với slowness và một dependency đang chậm.
5. Nhận diện dấu hiệu resource leak so với workload tăng bình thường.
6. Phân tích crash qua exit status, signal, exception và dump.
7. Đặt giả thuyết, kiểm tra từng giả thuyết và thu hẹp nguyên nhân.
8. Chọn biện pháp khôi phục phù hợp mà không làm mất bằng chứng quan trọng.

## 2. Bắt đầu từ triệu chứng, không bắt đầu từ lời đoán

Người dùng thường mô tả điều họ quan sát được:

- “Ứng dụng không mở.”
- “Màn hình cứ quay.”
- “Request lúc nhanh lúc chậm.”
- “Chạy một lúc thì hết bộ nhớ.”
- “Process tự biến mất rồi chạy lại.”

Đây là triệu chứng, chưa phải kết luận về nguyên nhân.

### 2.1. Mô tả điều quan sát được

Ghi rõ thao tác nào được thực hiện, kết quả mong đợi và kết quả thực tế. “Không mở” có thể nghĩa process không được tạo, process tạo rồi thoát, cửa sổ không hiện hoặc giao diện đang chờ một service.

### 2.2. Xác định phạm vi

Lỗi xảy ra ở một request, một worker, một process, một máy hay toàn hệ thống? Một worker bị treo không nhất thiết có nghĩa toàn process bị treo.

### 2.3. Xác định thời điểm

Lỗi xảy ra ngay lúc launch, sau khi khởi tạo, khi tải tăng, sau một thời gian chạy hay ngay sau một thay đổi? Thời điểm thường giúp loại trừ nhiều giả thuyết.

### 2.4. Ghi lại điều kiện tái hiện

Lưu phiên bản artifact, cấu hình, OS, kiến trúc, workload, dữ liệu đầu vào, quyền chạy và dependency. Một lỗi chỉ xuất hiện ở production có thể phụ thuộc resource limit, dữ liệu hoặc network policy khác máy phát triển.

### 2.5. Phân biệt sự kiện với diễn giải

“Process exit code 137” là dữ kiện; “chắc chắn bị OOM” là diễn giải cần thêm bằng chứng. “CPU 100%” là quan sát; “vòng lặp vô hạn” là giả thuyết cần kiểm tra.

## 3. Bảng phân biệt nhanh năm nhóm vấn đề

| Nhóm | Dấu hiệu chính | Bằng chứng nên tìm đầu tiên |
| --- | --- | --- |
| Startup failure | Không đạt trạng thái sẵn sàng hoặc thoát ngay sau launch | Exit status, startup log, loader/config/dependency error |
| Hang | Một hoạt động không tiến triển trong khi process có thể vẫn sống | Thread/task state, stack samples, wait reason, queue age |
| Slowness | Có tiến triển nhưng chậm hơn mức mong đợi | Latency percentiles, throughput, CPU/I/O wait, traces |
| Resource leak | Mức dùng tài nguyên tăng theo thời gian và không giảm phù hợp | Usage trend, allocation/ownership, handle/thread/connection counts |
| Crash | Process hoặc thành phần kết thúc bất thường | Exit reason, signal/exception, crash dump, last logs |

### 3.1. Có thể xảy ra đồng thời

Một memory leak có thể cuối cùng gây crash. Một dependency chậm có thể khiến request trông như bị treo. Startup failure có thể là hậu quả của resource leak ở lần chạy trước nếu tài nguyên bên ngoài chưa được giải phóng.

### 3.2. Phân loại theo triệu chứng hiện tại và nguyên nhân gốc

Ví dụ, triệu chứng là “request timeout”; nguyên nhân có thể là thread deadlock, queue quá dài, database chậm, CPU throttling hoặc process liên tục restart. Không nên dừng điều tra ở tên triệu chứng.

### 3.3. Xác định ranh giới quan sát

“Ứng dụng còn sống” có thể nói về process, trong khi “dịch vụ không dùng được” nói về khả năng nhận request. Hãy ghi rõ ranh giới đang kiểm tra.

## 4. Dùng timeline để dựng lại sự cố

Timeline nối các sự kiện theo thời gian để tìm quan hệ giữa thay đổi và triệu chứng.

~~~text
T-10m  Deploy artifact/configuration
T-05m  Process starts
T-04m  Initialization begins
T-03m  Readiness succeeds
T+00m  Traffic or workload increases
T+02m  Queue age and latency rise
T+04m  Memory/connection usage grows
T+06m  Timeout or crash occurs
T+07m  Supervisor restarts process
~~~

Đây chỉ là ví dụ minh họa. Timeline thực tế cần lấy từ log, event của hệ điều hành, deployment system và telemetry.

### 4.1. Ghi mốc quan trọng

Ghi thời điểm deploy, config change, process start, readiness, first error, latency increase, resource limit event, restart và recovery.

### 4.2. Đồng bộ thời gian

Log từ nhiều máy có thể lệch clock. Dùng timestamp có timezone, đồng bộ thời gian hệ thống và lưu monotonic duration ở nơi phù hợp. Không suy luận thứ tự nhân quả chỉ từ wall-clock timestamp chưa đồng bộ.

### 4.3. So sánh trước và sau

So sánh metric trước sự cố với lúc bắt đầu và sau khi recovery. Một thay đổi xuất hiện trước triệu chứng là manh mối, nhưng chưa tự chứng minh quan hệ nhân quả.

### 4.4. Phân biệt thời gian bắt đầu và thời gian phát hiện

Alert có thể phát sau khi vấn đề đã tồn tại vài phút. Ghi cả first observed, estimated onset và detection time nếu có thể.

## 5. Lỗi khởi động: process không bắt đầu hoặc không sẵn sàng

Startup failure xảy ra khi chương trình không thể tạo process, không nạp được executable/runtime hoặc không hoàn tất khởi tạo để đạt trạng thái phục vụ.

Các giai đoạn có thể lỗi:

1. Launcher hoặc service manager không tìm thấy lệnh.
2. OS không nạp được executable hoặc loader.
3. Thiếu shared library hoặc runtime engine.
4. Cấu hình, secret hoặc resource bắt buộc không hợp lệ.
5. Permission hoặc identity không đủ.
6. Dependency bắt buộc không sẵn sàng.
7. Khởi tạo nội bộ thất bại hoặc vượt startup deadline.

### 5.1. Process không được tạo

Nếu không có process instance, kiểm tra executable path, permission, format, architecture, command line, service definition và policy của OS.

### 5.2. Process tạo rồi thoát ngay

Thu thập exit code, signal, standard error, startup log và event của supervisor. Có thể lỗi xảy ra trước khi logging framework của ứng dụng khởi tạo.

### 5.3. Process còn sống nhưng chưa ready

Process có thể tồn tại trong khi đang nạp dữ liệu, migrate schema hoặc chờ dependency. Phân biệt startup in progress với startup failure bằng deadline và tiến độ khởi tạo.

### 5.4. Readiness failure không nhất thiết là startup crash

Một instance có thể chạy bình thường nhưng chưa thể nhận traffic vì database hoặc service bắt buộc chưa sẵn sàng. Giữ process sống, retry có giới hạn hoặc đánh dấu not ready có thể phù hợp hơn restart liên tục.

### 5.5. Kiểm tra startup theo từng giai đoạn

Log các mốc như process created, executable loaded, runtime initialized, config validated, dependencies checked, listeners bound và readiness achieved. Tránh chỉ có một dòng “starting” rồi không có thông tin tiếp theo.

## 6. Các nguyên nhân startup failure thường gặp

| Nhóm | Ví dụ | Cách kiểm tra |
| --- | --- | --- |
| Package/platform | Sai architecture, executable format không hỗ trợ | Kiểm tra artifact và target platform |
| Loader/library | Thiếu shared library, symbol hoặc runtime engine | Kiểm tra dependency closure và loader output |
| Configuration | Thiếu key, sai kiểu, giá trị không hợp lệ | Validate config và báo key lỗi |
| Permission | Không đọc được file hoặc bind resource | Kiểm tra identity, ownership và policy |
| Resource | Hết memory, file descriptor, disk hoặc port | Kiểm tra quota và resource usage |
| Dependency | Database, DNS, identity provider không sẵn sàng | Kiểm tra endpoint, timeout và service health |
| Data/schema | File dữ liệu hỏng, schema không tương thích | Validate dữ liệu và migration state |
| Initialization | Lỗi nội bộ khi tạo pool hoặc nạp module | Thu thập stack/log ở giai đoạn khởi tạo |

### 6.1. Port đã được sử dụng

Listener có thể không bind được vì port đã có process khác sử dụng hoặc policy không cho phép. Cần kiểm tra socket owner và cấu hình port thực tế.

### 6.2. Working directory và relative path

Service manager có thể khởi chạy process từ thư mục khác với terminal của developer. File tương đối vì thế có thể không được tìm thấy.

### 6.3. Environment khác nhau

Biến môi trường, locale, timezone, proxy, certificate store và PATH có thể khác giữa shell, service và container.

### 6.4. Migration thất bại

Ứng dụng có thể khởi động nhưng không ready vì migration đang lỗi hoặc schema ở trạng thái trung gian. Không tự động lặp migration không idempotent nếu chưa xác định trạng thái dữ liệu.

## 7. Hang: chương trình không tiến triển

Hang là tình trạng một process, thread, task hoặc operation không đạt tiến triển mong đợi trong khoảng thời gian được coi là bất thường.

### 7.1. Process hang

Process tồn tại nhưng không phản hồi thao tác, không nhận request hoặc không hoàn tất shutdown. Có thể mọi thread đều chờ, một thread quan trọng bị block hoặc event loop không được chạy.

### 7.2. Thread hang

Một thread có thể bị mắc ở lock, I/O, condition hoặc vòng lặp. Các thread khác vẫn có thể tiếp tục nên process không nhất thiết hoàn toàn ngừng hoạt động.

### 7.3. Task/job hang

Một job có thể không tạo checkpoint hoặc không cập nhật trạng thái trong thời gian dài dù process và worker vẫn hoạt động. Cần quan sát progress ở cấp job.

### 7.4. Hang có thể là chờ hợp lệ

Một tác vụ chờ người dùng xác nhận hoặc chờ timer dài có thể đúng thiết kế. Chỉ gọi là hang khi vượt SLA/deadline hoặc không còn đường tiến triển hợp lệ.

### 7.5. Xác định đối tượng bị treo

Ghi rõ process, thread, task, request hay dependency. Nếu chỉ một request bị kẹt, restart cả process có thể ảnh hưởng các công việc khác và làm mất bằng chứng.

## 8. Phân biệt hang, deadlock, livelock và starvation

Các khái niệm này mô tả những cách không tiến triển khác nhau.

### 8.1. Deadlock

Deadlock xảy ra khi các hoạt động chờ lẫn nhau theo một chu trình. Ví dụ, thread A giữ lock X và chờ Y; thread B giữ Y và chờ X.

### 8.2. Livelock

Các thành phần vẫn hoạt động nhưng liên tục nhường, retry hoặc đổi trạng thái mà không tạo tiến triển hữu ích. CPU có thể vẫn được sử dụng đáng kể.

### 8.3. Starvation

Một thread hoặc job liên tục không được cấp tài nguyên vì công việc khác luôn được ưu tiên. Nó có thể vẫn runnable hoặc queued.

### 8.4. Infinite loop

Một thread có thể tiêu thụ CPU trong vòng lặp không kết thúc hoặc điều kiện thoát không bao giờ xảy ra. Stack sample lặp lại ở cùng vùng mã và CPU time tăng có thể là manh mối.

### 8.5. Dependency hang

Ứng dụng có thể chờ một service không phản hồi. Stack cho thấy thread ở network read hoặc future wait; cần kiểm tra timeout, connection và trạng thái dependency.

### 8.6. Phân biệt bằng wait graph

Với lock/future, xây dựng quan hệ “ai đang chờ ai” có thể phát hiện chu trình deadlock. Với dependency ngoài, ghi rõ operation, endpoint và thời gian chờ.

## 9. Chẩn đoán hang bằng stack và trạng thái luồng

Stack trace cho biết thread đang thực thi hoặc chờ ở đâu tại thời điểm lấy mẫu.

### 9.1. Lấy nhiều snapshot

Một snapshot có thể bắt trúng một lần chờ bình thường. Nhiều snapshot cách nhau một khoảng thời gian giúp nhận ra stack không đổi, vòng lặp lặp lại hoặc thread chuyển trạng thái.

### 9.2. Xem trạng thái scheduler

Phân biệt runnable nhưng không được cấp CPU với blocked/waiting trên lock hoặc I/O. Hai tình huống cần cách điều tra khác nhau.

### 9.3. Xác định lock owner

Nếu thread chờ mutex, tìm thread đang giữ lock, stack của nó và các lock khác mà nó đang chờ. Không kết luận deadlock chỉ từ số lượng thread blocked.

### 9.4. Xem event loop

Nếu event loop không xử lý callback, kiểm tra callback đang chạy, blocking call, queue backlog và thời gian giữa các event loop tick.

### 9.5. Task bất đồng bộ

Kernel stack có thể chỉ hiện scheduler hoặc worker. Cần logical stack, task ID, future state và continuation chain do runtime cung cấp.

### 9.6. Dump có thể chứa dữ liệu nhạy cảm

Memory dump có thể bao gồm token, password, payload và dữ liệu người dùng. Lưu trữ, chia sẻ và truy cập dump theo chính sách bảo mật; không gửi công khai.

## 10. Slowness: có tiến triển nhưng không đạt hiệu năng mong đợi

Slowness khác hang ở chỗ công việc vẫn hoàn tất, nhưng latency cao, throughput thấp hoặc biến động lớn.

### 10.1. Latency

Latency đo thời gian một operation từ mốc bắt đầu tới mốc hoàn tất theo ranh giới đã định. Nên tách queue time, execution time và dependency time nếu có.

### 10.2. Throughput

Throughput đo số công việc hoàn tất trong một đơn vị thời gian. Hệ thống có thể có latency cao nhưng throughput ổn định nếu nhiều request xử lý song song; hoặc throughput thấp dù latency của từng request nhỏ khi tải đầu vào thấp.

### 10.3. Percentiles

p50 mô tả mức trung vị; p95/p99 giúp thấy phần đuôi chậm. Trung bình có thể che giấu một nhóm nhỏ request bị chậm nghiêm trọng.

### 10.4. Queueing delay

Request có thể mất phần lớn thời gian để chờ worker, connection hoặc CPU. Tối ưu code thực thi không giải quyết được nếu queue time chiếm phần lớn latency.

### 10.5. So sánh theo workload

So sánh cùng loại request, kích thước dữ liệu, concurrency và dependency. Một endpoint xử lý file lớn không nên so trực tiếp với endpoint trả dữ liệu nhỏ.

## 11. Các nguyên nhân slowness thường gặp

| Nhóm | Dấu hiệu | Hướng điều tra |
| --- | --- | --- |
| CPU saturation | CPU cao, runnable queue dài | Profile CPU, quota, scheduling và hot path |
| I/O bottleneck | Thread chờ disk/network | I/O latency, throughput và queue thiết bị |
| Lock contention | Nhiều thread chờ cùng lock | Lock owner, critical section và contention |
| Dependency latency | Trace cho thấy một service chậm | Dependency metrics, network và timeout |
| Queue buildup | Queue age/depth tăng | Arrival/completion rate và worker capacity |
| Memory pressure | Reclaim, paging, GC hoặc allocation delay | Memory footprint, heap/native memory và limits |
| Excessive work | Fan-out, serialization hoặc retry nhiều | Số operation, payload và algorithm |
| Resource throttling | CPU/IO quota bị giới hạn | Cgroup/job/host throttling metrics |

### 11.1. CPU-bound

Nếu CPU time tăng cùng với work completion, workload có thể đang tính toán nhiều. Nếu CPU cao nhưng progress đứng yên, điều tra spin, retry loop, lock contention hoặc thuật toán không kết thúc.

### 11.2. I/O-bound

CPU thấp không đồng nghĩa hệ thống rảnh. Worker có thể chờ database, disk hoặc network; đo wait time và dependency latency.

### 11.3. Lock contention

Một critical section quá dài hoặc lock dùng chung có thể tuần tự hóa công việc. Tăng worker đôi khi làm số thread chờ tăng mà throughput không cải thiện.

### 11.4. Retry amplification

Timeout và retry có thể tạo thêm tải lên dependency chậm. Theo dõi retry rate, attempt count, backoff và deadline.

### 11.5. Throttling

Container có thể bị CPU throttling dù host chưa bão hòa. So sánh quota, throttled time, runnable count và latency.

## 12. Phân tích latency theo từng chặng

Một request có thể đi qua nhiều chặng:

~~~text
Client
  |
  v
Network / Gateway
  |
  v
Application queue
  |
  v
Worker scheduling
  |
  v
Application execution
  |
  v
Dependency call
  |
  v
Serialization / Response
~~~

### 12.1. Queue time

Thời gian từ khi nhận request tới khi worker bắt đầu xử lý. Queue time cao gợi ý thiếu worker, scheduler delay hoặc admission policy.

### 12.2. Execution time

Thời gian thực thi phần logic của ứng dụng, bao gồm CPU và các thao tác nội bộ. Profile giúp xác định hàm hoặc operation tiêu tốn thời gian.

### 12.3. Dependency time

Thời gian chờ database, network service, storage hoặc broker. Distributed trace giúp nhận ra chặng nào chiếm latency.

### 12.4. Response time

Thời gian serialize, ghi socket và truyền response cũng có thể đáng kể, đặc biệt với payload lớn hoặc client đọc chậm.

### 12.5. Đo cùng ranh giới

Tổng latency cần nhất quán với timestamp đầu/cuối. Không cộng các span chồng lấp như thể chúng chạy tuần tự; parallel calls cần phân tích critical path.

## 13. Resource leak: tài nguyên tăng mà không được thu hồi đúng lúc

Resource leak xảy ra khi chương trình tiếp tục giữ tài nguyên sau khi không còn cần thiết hoặc mất đường giải phóng tài nguyên.

Tài nguyên có thể rò rỉ:

- Heap object hoặc native memory.
- File descriptor, handle và socket.
- Thread, worker hoặc timer.
- Connection và transaction.
- Lock, semaphore hoặc permit.
- Buffer, mapping và cache không có giới hạn.
- Subscription, callback hoặc event listener.

### 13.1. Leak khác với cache tăng có chủ đích

Cache có thể tăng đến capacity rồi eviction; leak thường tiếp tục tích lũy hoặc không giảm sau khi workload kết thúc. Cần kiểm tra ownership, retention và giới hạn.

### 13.2. Leak có thể không tăng đều

Một leak chỉ xuất hiện khi xử lý loại request hiếm, khi một error path bỏ qua cleanup hoặc khi reconnect lặp lại. Đường tăng có thể theo bậc thay vì tuyến tính.

### 13.3. Leak có thể ở ngoài heap

Process RSS có thể tăng do native allocation, mmap, socket buffer hoặc library handle dù heap metric không tăng. Đối chiếu nhiều lớp accounting.

### 13.4. Leak có thể gây triệu chứng khác

File descriptor leak có thể làm startup hoặc accept connection thất bại. Thread leak có thể làm scheduler contention tăng. Memory leak có thể dẫn tới OOM hoặc crash.

## 14. Phân biệt leak với workload tăng và cache bình thường

Một lần chụp memory usage không đủ để kết luận leak.

### 14.1. Đo sau khi workload kết thúc

Chạy một workload xác định, đợi các tác vụ hoàn tất và quan sát tài nguyên có trở về baseline hoặc plateau dự kiến không.

### 14.2. Lặp lại cùng workload

Nếu mỗi vòng lặp để lại thêm object, handle hoặc connection không được giải phóng, mức sử dụng có thể tăng theo số vòng.

### 14.3. Kiểm tra số lượng đối tượng/handle

Theo dõi loại object, allocation site, owner, reference path hoặc resource creation/close count. Số lượng tăng liên tục có thể chỉ ra nơi retention xảy ra.

### 14.4. So sánh heap và process memory

Heap tăng gợi ý managed object retention; RSS tăng nhưng heap ổn định gợi ý native memory, mapping hoặc resource khác. Đây là manh mối, không phải kết luận cuối.

### 14.5. Kiểm tra cache policy

Cache có capacity, TTL, eviction và hit rate rõ ràng có thể là hành vi bình thường. Cache không có giới hạn hoặc key cardinality tăng vô hạn có thể trở thành memory leak về mặt vận hành.

## 15. Các loại leak và cách phát hiện

| Loại leak | Dấu hiệu | Bằng chứng |
| --- | --- | --- |
| Memory leak | Heap/RSS tăng qua các chu kỳ | Heap snapshot, allocation profile, native memory map |
| File/handle leak | Handle count tăng, lỗi mở file/socket | Handle inventory, open/close tracing |
| Thread leak | Thread count tăng theo thời gian | Thread creation stack, pool metrics |
| Connection leak | Pool active tăng, idle giảm | Connection lease/return metrics |
| Timer/listener leak | Callback tiếp tục được giữ | Registration/unregistration counts |
| Lock/permit leak | Permit không được trả, công việc chờ mãi | Ownership, acquisition/release events |

### 15.1. Memory leak

Tìm allocation site và đường tham chiếu giữ object sống. Với native memory, dùng allocator statistics, memory map hoặc profiler phù hợp.

### 15.2. File descriptor/handle leak

Ghi nhận nơi mở và đóng file/socket/handle. Kiểm tra error path, cancellation và exception path có thực hiện cleanup không.

### 15.3. Thread leak

Tìm nguồn tạo thread, thread name, stack và lý do thread chưa kết thúc. Xem pool có giới hạn và có shutdown đúng cách không.

### 15.4. Connection leak

Theo dõi thời gian mượn connection, vị trí acquire/release và transaction chưa kết thúc. Timeout của caller không nhất thiết trả connection nếu cleanup không chạy.

### 15.5. Listener/subscription leak

Một component được đăng ký nhiều lần nhưng không hủy đăng ký có thể tiếp tục nhận callback và giữ object graph sống.

## 16. Crash và kết thúc bất thường

Crash là việc process hoặc thành phần thực thi kết thúc bất thường, thường do lỗi không được xử lý, lỗi bộ nhớ, signal, exception nghiêm trọng hoặc hành động từ hệ thống quản lý.

### 16.1. Process exit bình thường

Process có thể kết thúc theo yêu cầu, hoàn thành command hoặc nhận tín hiệu shutdown. Exit code theo contract có thể cho biết thành công.

### 16.2. Abnormal termination

Process có thể kết thúc bởi fatal exception, access violation, illegal instruction, abort, signal hoặc runtime fatal error.

### 16.3. External termination

Supervisor, administrator, job manager hoặc OOM handler có thể kết thúc process. Không phải mọi process biến mất đều là crash do bug ứng dụng.

### 16.4. Crash của một worker/component

Một process có thể vẫn sống trong khi worker thread, plugin hoặc child process gặp lỗi. Cần xác định phạm vi kết thúc và cách runtime cô lập lỗi.

### 16.5. Crash loop

Process khởi động, lỗi rồi supervisor restart lặp lại. Quan sát restart count, uptime ngắn, exit reason và cùng một startup phase để tìm nguyên nhân gốc.

## 17. Các nguyên nhân crash thường gặp

| Nhóm | Ví dụ | Bằng chứng |
| --- | --- | --- |
| Memory safety | Invalid access, use-after-free, buffer overrun | Crash dump, sanitizer, memory diagnostics |
| Resource exhaustion | OOM, stack exhaustion, handle limit | OS event, memory/handle metrics, exit reason |
| Runtime fatal error | Internal invariant violation, corrupted state | Runtime diagnostic log, dump |
| CPU/platform | Illegal instruction, unsupported feature | Fault address/instruction, CPU capability |
| Dependency | Native library crash, incompatible plugin | Module list, stack, symbol/version |
| External action | Kill signal, service stop, host eviction | Supervisor/OS audit event |
| Data/configuration | Invalid state triggers fatal path | Input, config version, reproduction |

### 17.1. Memory corruption

Lỗi ghi sai vùng nhớ có thể chỉ làm process crash ở thời điểm sau, tại một vị trí tưởng như không liên quan. Cần giữ dump và tìm thời điểm corruption xảy ra bằng diagnostic tooling.

### 17.2. Stack exhaustion

Recursion quá sâu hoặc stack allocation lớn có thể làm cạn stack. Crash dump và stack trace thường giúp nhận ra chuỗi gọi sâu bất thường.

### 17.3. Native dependency

Một thư viện native hoặc plugin có thể crash process chủ. Kiểm tra module, version, symbol và call stack quanh fault.

### 17.4. OOM termination

Hệ điều hành có thể kill process do vượt memory limit. Xác minh bằng cgroup/job/host event và memory usage; exit code đơn lẻ không đủ trong mọi nền tảng.

## 18. Exit code, signal và exception

Kết quả kết thúc là bằng chứng quan trọng nhưng cần diễn giải theo nền tảng.

### 18.1. Exit code

Exit code là giá trị process trả về hoặc được hệ điều hành/supervisor ghi nhận. Ý nghĩa của từng mã thường do ứng dụng, runtime hoặc service manager định nghĩa.

### 18.2. Signal

Trên Unix-like systems, process có thể kết thúc do signal. Cần phân biệt signal yêu cầu dừng có chủ đích với signal phát sinh từ lỗi hoặc hệ thống.

### 18.3. Exception/fault

Một exception có thể được xử lý và không làm process kết thúc. Fatal exception hoặc unhandled exception có thể dẫn tới process exit. Cần xem loại exception, handler và chính sách runtime.

### 18.4. Exit status có thể bị wrapper thay đổi

Shell script hoặc launcher có thể trả exit code của lệnh cuối, mã hóa lỗi hoặc không truyền nguyên trạng kết quả process con. Kiểm tra cả child process và wrapper.

### 18.5. Ghi nhận termination reason

Lưu process instance ID, PID, start time, exit code, signal/exception, thời điểm, host/container identity và actor yêu cầu kết thúc nếu có.

## 19. Crash dump và core dump

Dump lưu một phần hoặc toàn bộ trạng thái process tại thời điểm lỗi để điều tra sau đó.

### 19.1. Core/crash dump

Dump có thể chứa register, thread stack, memory region, module và trạng thái process. Công cụ phân tích cần đúng binary, symbol và build identifier tương ứng.

### 19.2. Dump có thể bị thiếu

Dump có thể không được tạo do policy, quota đĩa, permission, sandbox, crash handler lỗi hoặc process bị kill cưỡng bức. Không có dump không chứng minh không có crash.

### 19.3. Symbol và build identity

Một dump không khớp binary/symbol có thể tạo stack trace sai hoặc thiếu tên hàm. Lưu artifact, debug symbol và build ID cho mỗi release.

### 19.4. Dump chứa dữ liệu nhạy cảm

Dump có thể chứa credential, dữ liệu cá nhân và payload. Cần kiểm soát access, encryption, retention và quy trình chia sẻ.

### 19.5. Crash handler

Crash handler nên làm ít việc nhất có thể và tránh gọi các thành phần có thể đang hỏng hoặc giữ lock. Ghi log tối thiểu rồi để cơ chế dump đáng tin cậy xử lý.

## 20. Thu thập bằng chứng: log, metric, trace và dump

Mỗi loại telemetry trả lời một câu hỏi khác nhau.

| Bằng chứng | Trả lời câu hỏi | Giới hạn |
| --- | --- | --- |
| Logs | Sự kiện nào được ghi nhận và theo thứ tự nào? | Có thể thiếu do crash trước flush hoặc log không đủ ngữ cảnh |
| Metrics | Tài nguyên và hành vi thay đổi ra sao theo thời gian? | Thường là aggregate, không giải thích đầy đủ một request |
| Traces | Một operation đi qua những thành phần nào và mất thời gian ở đâu? | Cần propagation và sampling phù hợp |
| Thread/stack dump | Thread đang chạy hoặc chờ ở đâu? | Là snapshot tại thời điểm lấy |
| Heap snapshot | Object nào đang được giữ và bởi ai? | Có overhead và có thể không thấy native memory |
| Core/crash dump | Trạng thái process khi crash là gì? | Dữ liệu lớn, nhạy cảm và cần symbol đúng |
| OS/supervisor events | Ai đã tạo hoặc kết thúc process, có OOM/throttling không? | Cần quyền và cấu hình ghi nhận |

### 20.1. Logs

Log nên có timestamp, severity, process instance, component, operation ID và error category. Không ghi secret hoặc toàn bộ payload nhạy cảm.

### 20.2. Metrics

Theo dõi restart count, startup duration, request latency, throughput, queue age, CPU, memory, handle count, GC/reclaim, connection pool và error rate.

### 20.3. Traces

Trace giúp nối thời gian ở gateway, queue, worker và dependency. Span cần có operation name, status, duration và correlation context.

### 20.4. Dumps

Chọn loại dump theo giả thuyết: thread dump cho hang, heap snapshot cho managed memory retention, native memory profile cho RSS tăng, core dump cho crash.

### 20.5. Giữ evidence trước khi restart

Nếu có thể và an toàn, thu thập process state, stack, metrics, logs và dump trước khi restart. Restart có thể giải phóng trạng thái tạm thời cần cho điều tra.

## 21. Quy trình gỡ lỗi có hệ thống

Một quy trình lặp giúp tránh thay đổi nhiều yếu tố cùng lúc:

1. **Mô tả triệu chứng:** ghi thao tác, kết quả mong đợi và phạm vi ảnh hưởng.
2. **Dựng timeline:** xác định deploy/config/workload change và thời điểm bắt đầu.
3. **Phân loại sơ bộ:** startup, hang, slowness, leak hay crash; cho phép nhiều nhóm cùng tồn tại.
4. **Thu thập bằng chứng:** log, metric, trace, process/thread state, dump và OS events.
5. **Đặt giả thuyết:** mỗi giả thuyết phải giải thích được các quan sát chính.
6. **Chọn phép thử phân biệt:** thay đổi hoặc đo một yếu tố có thể xác nhận/bác bỏ giả thuyết.
7. **Tái hiện có kiểm soát:** dùng input, workload và môi trường tối thiểu cần thiết.
8. **Khoanh vùng:** xác định component, resource hoặc dependency gây lỗi.
9. **Sửa nguyên nhân:** xử lý gốc, thêm guard/limit/cleanup hoặc sửa contract.
10. **Xác minh:** kiểm thử tình huống lỗi, workload bình thường và recovery.
11. **Theo dõi sau sửa:** xác nhận metric trở về baseline và không tạo hồi quy.
12. **Ghi lại bài học:** nguyên nhân, bằng chứng, biện pháp và cách phát hiện sớm.

## 22. Đặt giả thuyết và chọn phép thử

Giả thuyết tốt giải thích được triệu chứng và đưa ra dự đoán có thể kiểm tra.

### 22.1. Ví dụ với startup failure

Giả thuyết: process không khởi động vì thiếu shared library. Dự đoán: loader báo tên thư viện thiếu và lỗi xuất hiện trước application initialization. Phép thử: kiểm tra dependency trên clean target và đối chiếu package manifest.

### 22.2. Ví dụ với hang

Giả thuyết: hai thread deadlock trên hai lock. Dự đoán: nhiều thread dump cho thấy cùng các lock owner và wait cycle. Phép thử: lấy dump lặp lại, xây dựng wait graph hoặc dùng lock diagnostics.

### 22.3. Ví dụ với slowness

Giả thuyết: request chậm vì queue time. Dự đoán: queue age tăng, execution time tương đối ổn định. Phép thử: tách timestamp enqueue/dispatch và so sánh dưới các mức tải.

### 22.4. Ví dụ với leak

Giả thuyết: mỗi lần xử lý request để lại một connection chưa trả. Dự đoán: active connection tăng theo số request và không giảm sau khi workload kết thúc. Phép thử: theo dõi acquire/release và connection lease duration.

### 22.5. Ví dụ với crash

Giả thuyết: process bị OOM-kill. Dự đoán: memory usage chạm limit và có event từ OS/cgroup/supervisor gần thời điểm exit. Phép thử: đối chiếu resource events và dump/exit reason.

## 23. Tái hiện và cô lập lỗi

Một lỗi khó sửa nếu không thể tái hiện hoặc không biết điều kiện kích hoạt.

### 23.1. Minimal reproduction

Giảm chương trình, dữ liệu và thao tác xuống trường hợp nhỏ nhất vẫn tái hiện lỗi. Điều này giảm số biến và giúp xác định component liên quan.

### 23.2. Giữ môi trường tương đương

So sánh OS, architecture, runtime version, dependency, resource limit, permission, config và network. “Chạy trên máy tôi” có thể do một dependency ẩn.

### 23.3. Giảm tải có kiểm soát

Với lỗi chỉ xảy ra dưới tải, thay đổi concurrency hoặc request rate từng bước và ghi lại ngưỡng xuất hiện. Không thay đồng thời worker, timeout, memory và retry vì sẽ khó biết yếu tố nào tác động.

### 23.4. Fault injection

Có thể mô phỏng dependency chậm, mất network, disk đầy hoặc worker bị dừng trong môi trường kiểm thử để xác minh timeout, cancellation và recovery. Không thử gây lỗi phá hủy trên production nếu chưa có cơ chế bảo vệ phù hợp.

### 23.5. Xác định tần suất và xác suất

Lỗi hiếm cần nhiều lần chạy hoặc sampling đủ lâu. Ghi số lần thử, số lần lỗi và điều kiện để tránh nhầm một lần không tái hiện với việc đã sửa.

## 24. Khôi phục tạm thời và xử lý nguyên nhân gốc

Khôi phục dịch vụ và sửa lỗi là hai mục tiêu liên quan nhưng khác nhau.

### 24.1. Restart

Restart có thể giải phóng trạng thái tạm thời, nhưng cũng có thể làm mất dump, queue trong bộ nhớ hoặc dữ liệu chưa flush. Thu thập bằng chứng cần thiết trước nếu có thể.

### 24.2. Failover

Chuyển traffic sang instance khỏe có thể giảm ảnh hưởng. Cần kiểm tra instance thay thế có đủ capacity và không làm quá tải dependency chung.

### 24.3. Circuit breaker và load shedding

Khi dependency chậm, giới hạn request mới hoặc tắt capability phụ có thể ngăn lỗi lan rộng. Phải giữ đúng contract và phản hồi rõ cho caller.

### 24.4. Rollback

Nếu sự cố bắt đầu sau deploy/config change, rollback có thể là biện pháp giảm tác động. Kiểm tra schema/data compatibility trước khi rollback binary.

### 24.5. Root-cause fix

Sau khi ổn định, sửa code, configuration, resource policy hoặc dependency contract gây lỗi. Thêm regression test hoặc telemetry để phát hiện lại sớm.

## 25. Phân biệt leak, overload và capacity limit

Ba tình huống có thể cùng làm tài nguyên tăng nhưng cách diễn biến khác nhau.

| Dấu hiệu | Leak | Overload | Capacity limit |
| --- | --- | --- | --- |
| Quan hệ với workload | Có thể tăng sau mỗi operation và không thu hồi | Tăng theo arrival rate/concurrency | Chạm một quota/capacity cố định |
| Sau khi giảm tải | Mức giữ lại thường còn cao | Queue/usage thường giảm dần | Usage có thể giảm nhưng limit không đổi |
| Theo thời gian | Có xu hướng tích lũy | Có thể tăng rồi giảm theo tải | Có thể ổn định tại ngưỡng |
| Bằng chứng | Ownership/retention không được giải phóng | Arrival > completion, queue tăng | Throttling, quota event, allocation rejection |
| Biện pháp | Sửa lifecycle/cleanup | Backpressure, admission, scale hoặc giảm tải | Điều chỉnh limit hoặc concurrency |

### 25.1. Leak có thể bị che bởi restart

Nếu process restart định kỳ, memory leak có thể tạo đồ thị dạng răng cưa: tăng dần rồi giảm mạnh sau mỗi restart. Cần xem tuổi process và xu hướng trong từng instance.

### 25.2. Overload có thể trông giống leak

Queue và in-flight request tăng có thể làm memory tăng. Khi tải giảm, memory/queue có thể trở về mức nền; đây có thể là overload thay vì leak.

### 25.3. Capacity limit có thể kích hoạt overload

CPU quota giảm hoặc connection pool nhỏ có thể làm completion rate giảm. Arrival giữ nguyên khiến queue tăng; đây là tương tác giữa capacity và overload.

## 26. Ví dụ tổng hợp: ứng dụng không khởi động trên máy đích

Một executable chạy tốt trên máy build nhưng service trên máy đích thoát ngay sau launch.

### 26.1. Bằng chứng ban đầu

- Process được tạo rồi exit sau thời gian rất ngắn.
- Không có application-ready log.
- Service manager ghi nhận lỗi khởi động.
- Loader hoặc standard error báo thiếu một shared library.

### 26.2. Phân loại

Đây là startup failure ở giai đoạn load dependency. Chưa có bằng chứng cho thấy ứng dụng bị hang hoặc crash trong business logic.

### 26.3. Kiểm tra

- Xác minh architecture và OS target.
- Kiểm tra loader và shared library closure.
- Đối chiếu package manifest với file đã cài.
- Chạy trong clean environment cùng platform.

### 26.4. Khắc phục

Bundle dependency hợp lệ hoặc khai báo/cài đúng runtime package. Sau đó kiểm tra startup và readiness dưới service identity thực tế.

## 27. Ví dụ tổng hợp: dịch vụ còn sống nhưng request bị treo

Một service process vẫn tồn tại và liveness probe thành công, nhưng một nhóm request không trả lời.

### 27.1. Bằng chứng

- Process uptime tăng bình thường.
- Một số worker đang blocked trên cùng lock.
- Thread dump lặp lại cho thấy lock owner chờ một lock khác.
- Queue age tăng và completed throughput giảm.

### 27.2. Phân loại

Triệu chứng là hang ở nhóm request/worker; wait graph cho thấy deadlock là giả thuyết mạnh. Process-level liveness không phản ánh được tiến triển của request.

### 27.3. Khắc phục

Sửa thứ tự acquire lock hoặc rút ngắn critical section; bổ sung lock timeout/diagnostics nếu phù hợp. Sau sửa, kiểm tra concurrency và wait duration dưới tải.

## 28. Ví dụ tổng hợp: memory tăng và process bị kết thúc

Một worker xử lý batch lớn. Sau mỗi batch, RSS tăng và không trở về mức nền; sau một thời gian container bị OOM-kill.

### 28.1. Phân loại

Có thể là memory leak, cache không giới hạn hoặc workload giữ batch quá lâu. OOM termination là hậu quả cuối, chưa xác định nguyên nhân ban đầu.

### 28.2. Bằng chứng

- Memory current và RSS theo thời gian.
- Heap snapshot hoặc native allocation profile.
- Số lượng buffer/connection/handle theo batch.
- Cgroup memory events và supervisor termination reason.

### 28.3. Khắc phục

Xác định owner giữ memory, đóng resource đúng vòng đời, giới hạn cache/batch và đặt admission control theo memory budget. Xác minh bằng nhiều chu kỳ batch.

## 29. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Process không phản hồi nghĩa là process đã crash.”**  
Process có thể còn sống nhưng bị hang, quá tải hoặc chờ dependency.

**Nhầm lẫn 2 — “Startup failure và crash là một.”**  
Startup failure có thể do loader, config hoặc dependency trước khi logic ứng dụng chạy; crash có thể xảy ra ở bất kỳ giai đoạn nào.

**Nhầm lẫn 3 — “Thread waiting chứng minh deadlock.”**  
Waiting có thể là I/O, timer hoặc event bình thường. Cần wait graph và tiến triển theo thời gian.

**Nhầm lẫn 4 — “CPU cao nghĩa là chương trình đang làm việc hữu ích.”**  
CPU có thể bị tiêu tốn bởi spin, retry hoặc vòng lặp không tiến triển.

**Nhầm lẫn 5 — “CPU thấp nghĩa là không có bottleneck.”**  
Worker có thể chờ I/O, lock, connection hoặc scheduler.

**Nhầm lẫn 6 — “Memory tăng là memory leak.”**  
Cache, workload, queue hoặc allocator behavior cũng làm memory tăng. Cần xem xu hướng sau khi tải kết thúc và ownership.

**Nhầm lẫn 7 — “Heap ổn định nghĩa là process memory ổn định.”**  
Native allocation, stack, mapping và buffer có thể tăng ngoài heap.

**Nhầm lẫn 8 — “Restart là sửa xong.”**  
Restart thường chỉ khôi phục tạm thời và có thể xóa bằng chứng; nguyên nhân gốc vẫn còn.

**Nhầm lẫn 9 — “Exit code đủ để kết luận nguyên nhân crash.”**  
Cần kết hợp signal/exception, OS events, supervisor logs và dump.

**Nhầm lẫn 10 — “Không có crash dump nghĩa là không crash.”**  
Dump có thể bị tắt, không đủ quyền, hết disk hoặc không tạo được khi process bị kill.

**Nhầm lẫn 11 — “Một stack trace là đủ để kết luận hang.”**  
Stack trace là snapshot; nhiều snapshot và wait reason cho thấy thread có đang tiến triển không.

**Nhầm lẫn 12 — “Tăng timeout giải quyết request chậm.”**  
Timeout dài hơn có thể chỉ giữ tài nguyên lâu hơn nếu bottleneck không được sửa.

## 30. Tự kiểm tra kiến thức

### Tình huống A: process tạo rồi thoát

Service manager ghi nhận process exit sau 100 ms, không có ready log và loader báo thiếu library. Nên phân loại thế nào?

**Gợi ý:** startup failure ở giai đoạn load dependency. Kiểm tra package closure, loader và platform compatibility.

### Tình huống B: process sống, worker không tiến triển

Process vẫn live, thread dump lặp lại cùng một chu trình lock wait. Điều gì cần kiểm tra?

**Gợi ý:** lock owner và wait-for graph để xác định deadlock; kiểm tra nhiều snapshot và tác động tới work progress.

### Tình huống C: latency tăng nhưng throughput vẫn có

Request vẫn hoàn tất nhưng p99 tăng mạnh và queue age tăng. Đây là hang hay slowness?

**Gợi ý:** slowness/overload nếu công việc vẫn tiến triển. Tách queue time, execution time và dependency time.

### Tình huống D: RSS tăng nhưng heap ổn định

Nên tìm bằng chứng ở đâu?

**Gợi ý:** native allocation, memory mapping, thread stack, buffer và shared library; so sánh process/container accounting.

### Tình huống E: process exit sau OOM event

Có nên kết luận nguyên nhân gốc chỉ là “thiếu RAM”?

**Gợi ý:** OOM là cơ chế kết thúc. Tiếp tục tìm nguyên nhân memory tăng: leak, cache, batch, concurrency hoặc limit sai.

### Tình huống F: CPU cao, progress không đổi

Các giả thuyết nào đáng kiểm tra?

**Gợi ý:** infinite loop, spin, livelock, retry loop hoặc contention; dùng CPU profile và progress counter.

### Tình huống G: dependency chậm

Nhiều worker waiting trên network read, process live và CPU thấp. Đây có nhất thiết là hang nội bộ?

**Gợi ý:** có thể là dependency latency. Kiểm tra trace, timeout, network và tiến triển của service bên ngoài.

### Tình huống H: restart làm hệ thống chạy lại

Sau restart, service hoạt động bình thường trong vài giờ rồi lỗi lại. Nên làm gì?

**Gợi ý:** thu thập bằng chứng trước restart tiếp theo; kiểm tra leak, workload tích lũy, restart pattern và resource trend theo tuổi process.

## 31. Ghi nhớ cốt lõi

**Startup failure, hang, slowness, resource leak và crash là các nhóm triệu chứng khác nhau; cần phân loại bằng trạng thái, tiến độ, tài nguyên và dòng thời gian.**

- Startup failure xảy ra khi process không được tạo, không nạp được runtime/dependency hoặc không đạt readiness.
- Hang là thiếu tiến triển ở process, thread, task hoặc operation; deadlock, livelock, starvation và dependency wait cần được phân biệt.
- Slowness vẫn có progress nhưng latency cao hoặc throughput thấp; tách queue, execution và dependency time.
- Resource leak là tài nguyên không được giải phóng đúng vòng đời; theo dõi xu hướng, ownership và trạng thái sau khi workload kết thúc.
- Crash là kết thúc bất thường; exit status, signal, exception, OS event và dump giúp xác định phạm vi cùng nguyên nhân.
- Log, metric, trace, stack dump, heap snapshot và core dump trả lời những câu hỏi khác nhau.
- Timeline, môi trường tái hiện và phép thử phân biệt giúp tránh sửa theo phỏng đoán.
- Restart, failover và rollback có thể giảm tác động nhưng không thay thế root-cause fix.
- Liveness, readiness và work progress cần được quan sát riêng.
- Bằng chứng cần được bảo vệ vì dump/log có thể chứa dữ liệu nhạy cảm.

Gỡ lỗi hiệu quả bắt đầu từ việc xác định **đối tượng nào gặp vấn đề, triệu chứng bắt đầu khi nào, công việc còn tiến triển không và tài nguyên nào đang thay đổi**. Sau đó dùng bằng chứng để kiểm tra từng giả thuyết và sửa đúng nguyên nhân trong runtime của chương trình và phần mềm nói chung.
