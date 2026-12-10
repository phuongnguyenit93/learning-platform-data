# Java Flight Recorder, GC log và thread dump phục vụ chẩn đoán

Khởi động lại một JVM có thể giải phóng trạng thái lỗi tạm thời, nhưng cũng có thể làm mất bằng chứng quan trọng về nguyên nhân. Trong một ứng dụng có state và nhiều dependency, restart còn tác động đến request đang xử lý, transaction, message consumer, connection pool, cache và các phiên làm việc trong bộ nhớ. Nếu chỉ nhìn thấy process mới chạy và health check chuyển xanh, nhóm chưa biết vì sao JVM cũ suy giảm hoặc liệu ứng dụng đã phục hồi đúng hay chưa.

Java Flight Recorder (JFR), GC log và thread dump cung cấp ba góc nhìn bổ sung để chẩn đoán: JFR ghi lại sự kiện runtime theo thời gian; GC log giải thích hoạt động bộ nhớ và các khoảng dừng; thread dump cho thấy thread đang chạy, chờ hoặc bị khóa tại một thời điểm. Khi liên kết chúng với log ứng dụng, metric, thời điểm restart và trạng thái dependency, nhóm có thể xác định nguyên nhân trước restart và xác minh hành vi sau restart.

Trong module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, các bằng chứng này hỗ trợ kiểm thử độ tin cậy của ứng dụng Java khi có lỗi dependency, quá tải, chạy dài hạn và phục hồi. Bài học tập trung vào cách thu thập JFR, GC log và thread dump có kiểm soát, đặc biệt trong kịch bản khởi động lại JVM khi ứng dụng đang giữ state hoặc phụ thuộc database, broker, cache và các dịch vụ bên ngoài.

## 1. Vì sao cần thu bằng chứng trước và sau restart

Restart thường làm biến mất trạng thái runtime gây ra sự cố. Sau khi process mới khởi động, thread bị deadlock đã biến mất, heap cũ không còn, connection pool được tạo lại và queue consumer có thể được phân phối lại. Nếu không thu bằng chứng trước khi dừng JVM, nhóm có thể mất cơ hội xác định nguyên nhân.

Các câu hỏi cần trả lời trước khi restart:

- JVM đang chậm do GC pause, allocation pressure, lock contention, thread pool exhaustion hay dependency latency?
- Thread nào đang RUNNABLE, BLOCKED, WAITING hoặc giữ lock quan trọng?
- Heap, old generation, metaspace và allocation rate biến động thế nào trước khi suy giảm?
- Request hoặc message nào đang xử lý; transaction đã commit hay còn pending?
- JVM đã mất kết nối tới database/broker hay dependency vẫn khỏe nhưng client pool bị cạn?

Sau restart, cần tiếp tục trả lời:

- JVM mới có khởi động và đạt readiness trong mục tiêu không?
- Connection pool, broker consumer, cache và các dependency có kết nối lại ổn định không?
- Message hoặc request đang xử lý trước restart có bị mất, xử lý trùng hoặc để lại trạng thái dở dang không?
- GC, thread và latency sau warm-up có trở lại baseline không?
- Có restart loop, memory leak, queue backlog hoặc connection leak sau khi phục hồi không?

Một bộ bằng chứng tốt phải bao phủ cả trước, trong và sau restart. Chỉ thu JFR sau khi JVM mới chạy không thể giải thích nguyên nhân của process cũ; chỉ thu thread dump trước restart cũng chưa chứng minh ứng dụng đã phục hồi.

## 2. Vai trò của JFR, GC log và thread dump

| Nguồn bằng chứng | Quan sát chính | Câu hỏi chẩn đoán |
|---|---|---|
| Java Flight Recorder | Sự kiện JVM, CPU, allocation, lock, I/O, class loading, GC và custom event | JVM đã dành thời gian cho việc gì trong cửa sổ suy giảm? |
| GC log | Chu kỳ GC, heap trước/sau GC, pause, promotion, concurrent cycle và safepoint | Bộ nhớ hoặc GC có tạo ra latency, pause dài hay áp lực tài nguyên không? |
| Thread dump | Stack trace, thread state, monitor/lock, deadlock và thread pool | Thread đang chạy, chờ dependency, tranh chấp lock hay bị kẹt ở đâu? |
| Application log | Request, lỗi dependency, transaction, restart hook và lifecycle | Sự kiện nghiệp vụ nào xảy ra quanh thời điểm JVM dừng? |
| Metrics | CPU, RSS, heap, pause, request latency, pool, queue và restart time | Mức độ ảnh hưởng và thời gian phục hồi là bao nhiêu? |

Không nguồn nào tự giải thích toàn bộ sự cố. JFR cho bức tranh runtime theo thời gian nhưng cần log/metric để hiểu tác động nghiệp vụ. GC log cho thấy thời điểm và loại GC nhưng không giải thích một request cụ thể chờ lock nào. Thread dump là ảnh chụp tại một thời điểm; nhiều dump liên tiếp mới giúp nhận diện thread bị kẹt lâu hay chỉ đang chờ bình thường.

## 3. Java Flight Recorder: ghi lại hoạt động runtime

JFR là cơ chế ghi sự kiện trong JVM với timestamp, metadata và mức chi tiết được cấu hình. Một recording có thể chứa sự kiện CPU, thread scheduling, allocation, garbage collection, monitor contention, file/socket I/O, class loading và sự kiện do ứng dụng tự phát.

JFR hữu ích khi cần:

- Tìm khoảng thời gian CPU tăng và xác định method hoặc thread tiêu thụ CPU.
- Xem allocation rate, object allocation hot spots và áp lực tạo object.
- Xác định lock contention hoặc thread bị chặn.
- Liên hệ GC pause với latency của request.
- Phân tích I/O chậm hoặc hoạt động class loading bất thường.
- So sánh JVM trước và sau restart trong cùng workload.

### Recording liên tục và ring buffer

Với ứng dụng chạy dài, có thể duy trì recording trên disk với giới hạn tuổi/dung lượng để giữ cửa sổ gần nhất. Cách này hữu ích khi sự cố xảy ra bất ngờ: nhóm có thể dump phần recording đã lưu trước khi restart. Cần kiểm tra dung lượng, quyền ghi và cơ chế rotation để recording không lấp đầy disk.

JFR có các cấu hình như `default` và `profile`; profile thường thu nhiều chi tiết hơn và có thể tạo overhead/dung lượng lớn hơn. Chọn cấu hình theo mục tiêu, phiên bản JDK và ngân sách overhead đã kiểm chứng. Không bật mọi event hoặc stack trace ở mức chi tiết cao trên production mà không đánh giá tác động.

Ví dụ dùng `jcmd` trên các JDK hỗ trợ JFR:

```bash
# Kiểm tra các recording hiện có
jcmd <pid> JFR.check

# Bắt đầu recording có giới hạn thời gian và dung lượng
jcmd <pid> JFR.start name=Reliability settings=profile disk=true maxage=30m maxsize=256m dumponexit=true

# Dump recording trước khi restart
jcmd <pid> JFR.dump name=Reliability filename=/var/tmp/reliability-before-restart.jfr

# Dừng recording nếu không cần tiếp tục
jcmd <pid> JFR.stop name=Reliability
```

Các lệnh là ví dụ; cú pháp và khả năng phụ thuộc phiên bản JDK, quyền attach và cấu hình runtime. Hãy kiểm tra `jcmd <pid> help JFR.start` trên đúng JDK đang chạy. Đường dẫn lưu phải tồn tại, có đủ dung lượng và được bảo vệ theo chính sách dữ liệu.

### Đọc JFR theo câu hỏi, không chỉ theo dashboard

Khi phân tích, khoanh đúng time range và run ID. Một số nhóm event đáng chú ý:

- **Execution/CPU:** thread nào tiêu thụ CPU, có hot method hoặc vòng lặp bất thường không?
- **Allocation:** loại object nào được tạo nhiều, allocation rate có tăng đột biến không?
- **Garbage Collection:** pause và chu kỳ GC có trùng với request latency không?
- **Monitor/lock contention:** thread nào chờ monitor, lock nào bị tranh chấp?
- **Thread park/sleep:** thread pool có nhiều thread chờ hoặc bị giữ bởi dependency không?
- **Socket/file I/O:** thao tác I/O có latency cao hoặc lỗi bất thường không?
- **Class loading/JIT:** startup hoặc warm-up có tốn thời gian do class loading/compilation không?

JFR có thể chứa custom event của ứng dụng. Ví dụ, service có thể ghi event `PaymentCall` với operation ID giả lập, dependency name và duration. Không ghi token, dữ liệu cá nhân hoặc payload nhạy cảm vào event. Event custom giúp nối runtime với nghiệp vụ nhưng phải dùng schema ổn định và dữ liệu an toàn.

## 4. GC log: hiểu hoạt động bộ nhớ và pause

GC log ghi lại chu kỳ garbage collection, lượng heap trước/sau, thời gian pause, concurrent phase và safepoint. Với JVM hiện đại, unified logging được cấu hình qua `-Xlog`.

Ví dụ cấu hình cho JDK hỗ trợ unified logging:

```bash
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
```

Các thành phần chính:

- `gc*`: thu các tag liên quan đến garbage collection.
- `safepoint`: ghi sự kiện safepoint để phân tích các khoảng dừng JVM.
- `time,uptime`: thêm thời gian thực và thời gian JVM đã chạy.
- `filecount` và `filesize`: giới hạn số file và kích thước mỗi file để rotation.

Cú pháp chính xác có thể khác theo JDK/vendor. Cần xác minh JVM đã nhận flag, file log được tạo và rotation hoạt động. Không để GC log ghi vô hạn vào filesystem của container hoặc host.

### Các dấu hiệu cần phân tích

- **Pause dài:** thời gian stop-the-world tăng và trùng với p99 latency hoặc timeout.
- **Allocation rate cao:** ứng dụng tạo object nhanh hơn khả năng thu hồi, khiến GC diễn ra dày hơn.
- **Promotion tăng:** object sống lâu chuyển lên old generation; có thể phản ánh cache tăng, object retention hoặc workload thay đổi.
- **Old generation không giảm:** sau các chu kỳ GC phù hợp, heap vẫn tăng; cần kết hợp JFR/heap analysis để phân biệt memory leak với working set lớn.
- **Full GC thường xuyên:** có thể do heap pressure, allocation pattern, explicit GC hoặc cấu hình collector.
- **Metaspace tăng:** class loader hoặc dynamic class generation có thể giữ class lâu hơn dự kiến.
- **Safepoint delay:** thời gian đạt safepoint có thể tạo pause ngoài thời gian GC được báo cáo.

Không kết luận memory leak chỉ từ một ảnh chụp heap hoặc một chu kỳ GC. Hãy so sánh xu hướng qua nhiều chu kỳ, cùng workload và cùng thời gian sau warm-up. Một heap sau GC cao có thể là working set hợp lệ; cần tìm bằng chứng object retention hoặc tăng trưởng không giới hạn.

## 5. Thread dump: trạng thái và stack của thread

Thread dump cho biết các thread tại một thời điểm: tên, ID, trạng thái, stack trace và quan hệ lock/monitor. Có thể dùng `jcmd`:

```bash
jcmd <pid> Thread.print -l > /var/tmp/threads-before-1.txt
```

Để nhận diện vấn đề kéo dài, lấy một số dump cách nhau vài giây trong cùng cửa sổ, nếu tình trạng hệ thống cho phép:

```bash
jcmd <pid> Thread.print -l > /var/tmp/threads-before-1.txt
# Chờ một khoảng ngắn theo runbook và lấy snapshot tiếp theo
jcmd <pid> Thread.print -l > /var/tmp/threads-before-2.txt
jcmd <pid> Thread.print -l > /var/tmp/threads-before-3.txt
```

Không dùng một dump duy nhất để kết luận thread bị treo. Thread có thể ở `WAITING` hoặc `TIMED_WAITING` bình thường khi chờ queue, timer hoặc pool. Cần so sánh stack qua nhiều snapshot và liên hệ với request/metric.

Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa tổng quát | Điều cần xem xét |
|---|---|---|
| `RUNNABLE` | Thread đang chạy hoặc sẵn sàng chạy trong JVM | CPU hot loop, syscall, hoặc thread thực sự tiêu thụ CPU? |
| `BLOCKED` | Chờ lấy monitor lock | Thread nào đang giữ lock; có lock contention hoặc deadlock không? |
| `WAITING` | Chờ vô thời hạn một điều kiện | Queue, future, latch, lock hoặc coordination nào? |
| `TIMED_WAITING` | Chờ có thời hạn | Sleep, timed wait, socket/client timeout hay backoff? |
| `TERMINATED` | Thread đã kết thúc | Có thread pool/task nào bị cạn hoặc không được tạo lại không? |

Các dấu hiệu đáng chú ý:

- Nhiều thread cùng chờ một monitor do một thread giữ.
- Thread request bị BLOCKED trên lock dùng chung.
- Nhiều worker nằm trong socket read/connect đến cùng dependency.
- Pool không còn worker rảnh; task queue tăng.
- Deadlock được JVM phát hiện hoặc chuỗi lock dependency tạo vòng chờ.
- Thread scheduler/background task không tiến triển qua nhiều dump.

Thread dump có thể chứa tên thread, SQL, URL, tên người dùng hoặc dữ liệu trong stack/argument. Xem nó như artifact nhạy cảm: hạn chế quyền truy cập và redaction khi cần.

## 6. Kết hợp ba nguồn để xác định nguyên nhân

Một triệu chứng như p99 tăng có thể do nhiều nguyên nhân. Dùng metric để khoanh cửa sổ, JFR để phân tích runtime trong cửa sổ đó, GC log để xem pause/memory, và thread dump để xác định các thread đang chờ gì.

| Triệu chứng | JFR | GC log | Thread dump |
|---|---|---|---|
| p99 tăng, CPU cao | Hot method, CPU sample và allocation | GC pause có thể tăng hoặc không | Nhiều thread RUNNABLE ở cùng code path |
| p99 tăng, CPU thấp | Socket/I/O latency, park hoặc lock event | Pause có thể bình thường | Nhiều thread chờ network, future hoặc lock |
| Timeout khi database chậm | Socket/monitor event và call duration | GC có thể không liên quan | Thread chờ connection pool hoặc database call |
| Pause dài | GC events và allocation | Pause, heap và safepoint timeline | Thread dump có thể cho thấy tác động tại thời điểm dừng |
| Startup chậm sau restart | Class loading/JIT và startup event | GC trong warm-up | Thread chờ DNS, secret, database hoặc broker |
| Thread pool cạn | Thread park/lock và execution | GC pressure có thể là nguyên nhân phụ | Worker blocked, queue và stack lặp lại |

Ví dụ, nếu p99 tăng cùng lúc GC pause ngắn và đều, trong khi thread dump cho thấy phần lớn worker chờ database connection, nguyên nhân chính có thể là pool/dependency chứ không phải GC. Nếu JFR cho thấy allocation tăng mạnh và GC log ghi pause dài trùng các request timeout, cần điều tra allocation/retention trước khi tăng timeout.

Không chọn một nguồn làm “sự thật duy nhất”. Hãy xây timeline có timestamp và đối chiếu bằng ít nhất hai tín hiệu độc lập khi kết luận có tác động lớn.

## 7. Chuẩn bị chẩn đoán trước khi khởi động lại JVM

Trong ứng dụng stateful, restart cần có trình tự để giữ dữ liệu và bằng chứng. Trước khi restart, xác định:

- JVM instance/pod nào sẽ được restart; các replica khác còn đủ capacity không?
- Request đang xử lý, transaction đang mở và message chưa ACK có thể kết thúc hoặc được chuyển giao thế nào?
- State nào chỉ nằm trong heap: session, cache, lock, in-memory queue, scheduler hoặc local checkpoint?
- State nào đã được lưu bền vững ở database, broker hoặc storage?
- Dependency nào cần có khi JVM mới khởi động: DNS, secret manager, database, broker, cache, identity service?
- Điều kiện nào cho phép đưa instance ra khỏi load balancer và khi nào readiness được bật lại?

Trước khi dừng process, nếu hệ thống còn đủ ổn định:

1. Ghi run ID, instance ID, JVM PID, JDK version, image/config revision và thời điểm.
2. Bắt đầu hoặc xác nhận JFR recording đang giữ cửa sổ cần điều tra.
3. Dump JFR vào artifact bền vững trước khi process kết thúc.
4. Lưu phần GC log gần nhất và cấu hình rotation.
5. Lấy các thread dump liên tiếp nếu nghi ngờ deadlock, lock contention hoặc worker bị kẹt.
6. Ghi metric: heap/RSS, CPU, GC pause, request latency, pool usage, queue depth, consumer lag và dependency health.
7. Ghi số request/transaction/message đang xử lý và trạng thái ACK/commit nếu có thể lấy an toàn.

Nếu restart khẩn cấp vì process không phản hồi hoặc host sắp mất, không được trì hoãn phục hồi chỉ để thu đủ mọi artifact. Hãy dùng telemetry đã stream ra ngoài và log còn sẵn; ghi rõ nguồn bằng chứng bị thiếu. Shutdown hook không được đảm bảo chạy khi process bị kill cứng, OOM hoặc host mất đột ngột.

## 8. Quản lý state và dependency trong quá trình restart

Restart JVM xóa heap của process cũ. Bất kỳ state nào chỉ nằm trong memory sẽ mất, trừ khi ứng dụng có thể tái tạo hoặc state đã được lưu bền vững.

| Thành phần/state | Rủi ro khi restart | Kiểm tra cần có |
|---|---|---|
| In-flight HTTP request | Client timeout; server có thể đã commit nhưng response chưa gửi | Idempotency key, request status và transaction reconciliation |
| Database transaction | Transaction chưa commit bị rollback; commit có thể xảy ra trước khi response mất | Transaction ledger, commit result và retry safety |
| Message consumer | Message chưa ACK có thể được redeliver; offset có thể sai thứ tự | Commit/ACK sau khi xử lý bền vững, deduplication và consumer lag |
| In-memory session/cache | Session mất hoặc cache lạnh làm tăng tải | Session externalization, cache rebuild và warm-up policy |
| Distributed lock/lease | Lease có thể hết hạn trong lúc JVM cũ vẫn còn thao tác | Fencing token, lease ownership và quyền ghi duy nhất |
| Scheduled task | Task có thể bị bỏ lỡ hoặc chạy trùng khi instance mới khởi động | Durable scheduler, leader/lease và idempotent execution |
| Connection pool | Socket cũ stale; reconnect đồng loạt gây tải lên dependency | Đóng pool cũ, reconnect có jitter và giới hạn concurrency |
| Local queue/checkpoint | Công việc chưa persist có thể mất | Durable queue/checkpoint hoặc quy tắc chấp nhận mất rõ ràng |

Không giả định JVM restart là một thao tác “stateless” chỉ vì dữ liệu chính nằm trong database. Session, cache, scheduler, consumer offset, lease và request đang xử lý vẫn tạo ra trạng thái cần kiểm soát.

### Trình tự shutdown an toàn

Một quy trình graceful shutdown thường gồm:

1. Đánh dấu instance không nhận traffic mới (readiness false hoặc drain khỏi load balancer).
2. Ngừng nhận request/message mới theo cơ chế của framework và broker.
3. Chờ in-flight request/transaction hoàn tất trong giới hạn timeout đã định.
4. Commit dữ liệu và ACK message theo đúng thứ tự; không ACK trước khi xử lý bền vững.
5. Dừng scheduler/producer/consumer theo policy; lưu checkpoint cần thiết.
6. Đóng connection pool và client dependency.
7. Dump JFR, flush GC/app logs và lưu trạng thái cuối.
8. Kết thúc JVM trong thời gian shutdown grace period.

Nếu quá thời gian graceful shutdown, cần có chính sách timeout và xử lý công việc chưa hoàn tất. Không kéo dài vô hạn khiến deployment bị kẹt; cũng không ACK hoặc đánh dấu hoàn tất các tác vụ chưa được commit.

## 9. Khởi động JVM mới và xác minh readiness

Process mới chạy không có nghĩa ứng dụng đã sẵn sàng phục vụ. Quá trình startup có thể gồm class loading, JIT warm-up, cấu hình, secrets, kết nối database/broker, cache warm-up, consumer rebalance và health check.

Trình tự startup cần xác minh:

- Runtime dùng đúng JDK, JVM flags, heap/container limit và agent đã phê duyệt.
- Cấu hình và secret được nạp đúng phiên bản; không ghi secret ra log.
- Database connection pool được tạo với giới hạn hợp lý và không reconnect dồn dập.
- Broker consumer tham gia group, nhận partition và bắt đầu xử lý đúng checkpoint.
- Cache được warm-up theo policy; tránh stampede vào database khi cache lạnh.
- Scheduler không chạy trùng task của instance cũ nếu có leader/lease.
- Readiness chỉ chuyển true sau khi các dependency bắt buộc và invariant khởi tạo đạt.
- Traffic được mở dần nếu cần, theo dõi SLI/SLO và capacity của các replica còn lại.

JFR sau restart có thể cho biết startup time bị chi phối bởi class loading, compilation, allocation hay I/O. GC log cho thấy warm-up tạo allocation burst hay không. Thread dump giúp nhận diện startup thread bị chờ ở DNS, secret manager, database hoặc broker.

## 10. Thiết kế reliability test cho JVM restart

Một thí nghiệm cần xác định giả thuyết, phạm vi restart, workload và tiêu chí dữ liệu trước khi chạy.

Ví dụ giả thuyết:

> Khi restart có kiểm soát một JVM instance đang phục vụ request và consume message, các replica còn lại tiếp tục đáp ứng SLO; request/message đang xử lý được hoàn tất hoặc phát lại an toàn; instance mới chỉ nhận traffic sau khi dependency sẵn sàng; không mất hoặc tạo trùng tác dụng nghiệp vụ; dịch vụ phục hồi trong RTO đã phê duyệt.

Các pha:

1. **Baseline:** chạy workload đại diện; thu JFR, GC log, thread dump khi cần, metric và trạng thái dependency.
2. **Pre-restart capture:** đánh dấu thời điểm, lưu JFR recording, GC log, thread dump và danh sách request/message đang xử lý.
3. **Drain:** loại instance khỏi traffic, dừng nhận công việc mới và chờ xử lý trong giới hạn.
4. **Restart:** dừng JVM mục tiêu và khởi động process mới với cùng cấu hình đã ghi nhận.
5. **Dependency recovery:** xác minh database, broker, cache, DNS và secret; đo thời gian kết nối lại và consumer rebalance.
6. **Readiness/canary:** chạy smoke test và mở traffic theo bước; tiếp tục thu telemetry.
7. **Verify:** đo SLI/SLO, queue drain, transaction reconciliation, duplicate/missing message và thời gian phục hồi.

Chỉ restart một instance trong mỗi lượt nếu mục tiêu là kiểm tra rolling restart và hệ thống cần giữ capacity. Nếu giả thuyết kiểm tra mất toàn bộ một failure domain, phải thiết kế một kịch bản riêng với phạm vi và điều kiện dừng rõ ràng; không suy rộng từ restart một process.

## 11. Metric và tiêu chí cần theo dõi

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| JVM lifecycle | Process uptime, restart count, startup-to-ready time | JVM mới có khởi động và đạt readiness đúng mục tiêu không? |
| Heap/runtime | Heap used/committed, RSS, metaspace, allocation rate | Có memory pressure hoặc tăng trưởng bất thường sau warm-up không? |
| GC | Pause duration, frequency, full GC, safepoint time | GC có làm suy giảm latency không? |
| Threads | Live/blocked threads, pool active/queue, deadlock | Có thread starvation hoặc lock contention không? |
| Request | Success/error rate, p95/p99, timeout và in-flight | Hành trình người dùng bị ảnh hưởng trong bao lâu? |
| Dependency | Connection success, pool wait, DB latency, broker rebalance | Dependency có sẵn sàng và ổn định sau restart không? |
| Async work | Consumer lag, queue depth, redelivery, dead-letter | Message có được xử lý lại an toàn và backlog có drain không? |
| Correctness | Missing/duplicate transaction, invariant mismatch | State nghiệp vụ có được giữ đúng không? |
| Recovery | Time to service ready, SLI restored, data reconciled | RTO/RPO có đạt không? |

Định nghĩa rõ mốc RTO. Có thể đo riêng thời gian process start, thời gian readiness, thời gian hành trình đạt SLO và thời gian dữ liệu/queue hội tụ. Không dùng một mốc duy nhất nếu hợp đồng dịch vụ yêu cầu cả service và data recovery.

RPO cần dựa trên dữ liệu đã xác nhận và điểm phục hồi nhất quán. Với restart cùng process trên cùng database, RPO có thể không phải rủi ro chính; nhưng message chưa ACK, local checkpoint hoặc in-memory state vẫn có thể mất. Cần xác định state nào nằm ngoài durability boundary.

## 12. Liên kết JFR, GC log, thread dump và timeline

Mỗi lần test cần `test_run_id`, `scenario_id`, `instance_id` và `restart_id`. Ghi timestamp UTC cho các mốc:

- `baseline_started`
- `pre_restart_capture_started`
- `drain_started`
- `jvm_shutdown_started` và `jvm_exit`
- `jvm_startup_started`
- `dependency_connected`
- `readiness_passed`
- `traffic_restored`
- `sli_restored`
- `queue_drained` và `data_reconciled`

JFR có timestamp riêng và thời gian uptime; GC log thường có cả wall-clock và uptime; thread dump cần ghi thời điểm lấy ở tên file hoặc manifest. Đối chiếu chúng với log ứng dụng và metric bằng `test_run_id` cùng time range. Nếu đồng hồ các host lệch nhau, ghi nhận clock skew và không suy luận thứ tự chỉ từ timestamp ingest.

Một cấu trúc artifact có thể là:

```text
jvm-restart-run-0042/
  manifest.json
  final-status.json
  timeline.json
  before-restart/
    recording.jfr
    gc.log
    thread-1.txt
    thread-2.txt
  after-restart/
    recording.jfr
    gc.log
    startup.log
    thread-1.txt
  metrics/
    jvm-summary.json
    service-sli.json
    dependency-recovery.json
  validation/
    transaction-reconciliation.json
    consumer-offsets.json
    state-invariants.json
```

Không nhất thiết mọi lượt test đều cần thread dump hoặc JFR ở mức profile. Manifest phải nói rõ nguồn nào được thu, cửa sổ nào bị thiếu và lý do. Nếu JFR không thể dump do JVM đã crash, ghi trạng thái partial và dùng telemetry đã stream ra ngoài.

## 13. Ví dụ thực hành: restart JVM của consumer có database và broker

Giả sử một ứng dụng Java vừa nhận HTTP request để tạo đơn, vừa consume event từ broker. Ứng dụng dùng database lưu đơn và cache giữ dữ liệu tra cứu. Nhóm muốn restart một JVM instance để kiểm tra graceful shutdown và phục hồi khi dependency vẫn đang có tải.

**Trước restart:**

- Ghi `test_run_id`, JDK version, JVM flags, container limit, image digest và config revision.
- Bắt đầu JFR recording; lưu GC log và metric heap/CPU/thread/connection/queue.
- Lấy thread dump liên tiếp nếu worker đang chậm hoặc có lock contention.
- Ghi số HTTP request in-flight, message chưa ACK, consumer lag và transaction ledger.

**Drain và shutdown:**

- Đánh dấu instance không nhận request mới và ngừng nhận message mới.
- Chờ request/transaction hoàn tất trong grace period.
- Commit transaction trước khi ACK message; lưu checkpoint đúng semantics.
- Dump JFR, flush log và lưu thread dump cuối nếu cần; sau đó kết thúc JVM.

**Startup:**

- Khởi động JVM mới với cùng phiên bản và cấu hình đã ghi trong manifest.
- Xác minh database pool, broker group, cache và secret được kết nối.
- Chỉ bật readiness khi dependency bắt buộc khỏe và consumer đã ở trạng thái hợp lệ.
- Theo dõi startup JFR, GC warm-up, thread và connection pool; mở traffic dần.

**Đối soát:**

- So sánh message đã nhận, đã commit và đã ACK; kiểm tra redelivery có được xử lý idempotent không.
- Đối chiếu order/transaction ID để phát hiện mất hoặc trùng side effect.
- Xác minh cache có thể tái tạo và dữ liệu đọc tuân thủ freshness policy.
- Đo thời gian service đạt SLO, queue drain và data reconciliation.

Nếu JFR trước restart cho thấy worker chờ database connection, thread dump xác nhận pool wait và metric cho thấy active connection đạt giới hạn, nhóm có cơ sở điều tra pool exhaustion. Nếu sau restart pool hoạt động nhưng queue backlog không giảm, cần xem capacity và consumer concurrency thay vì kết luận restart đã giải quyết sự cố.

## 14. Lệnh thu thập mẫu và lưu ý vận hành

Ví dụ sau minh họa các lệnh chẩn đoán trên JVM có hỗ trợ `jcmd`. Thay PID và đường dẫn theo môi trường; thực hiện trong quyền vận hành đã được cấp.

```bash
# Thông tin JVM và các lệnh JFR khả dụng
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> JFR.check

# Lấy recording và thread dump trước restart
jcmd <pid> JFR.dump name=Reliability filename=/var/tmp/before-restart.jfr
jcmd <pid> Thread.print -l > /var/tmp/before-restart-threads.txt

# Sau khi JVM mới khởi động, xác định PID mới và thu recording mới
jcmd <new-pid> VM.version
jcmd <new-pid> JFR.start name=AfterRestart settings=default disk=true maxage=20m maxsize=128m
jcmd <new-pid> Thread.print -l > /var/tmp/after-restart-threads.txt
```

PID thay đổi sau restart; không tiếp tục gửi lệnh đến PID cũ. JFR recording trước và sau cần tên file riêng để không ghi đè. Các lệnh attach có thể thất bại do quyền, container namespace, JVM flags hoặc runtime không hỗ trợ; ghi rõ lỗi thay vì bỏ qua.

Không lấy thread dump quá dày hoặc chạy JFR profile nặng trong thời gian dài nếu chưa đánh giá overhead. Thu đủ bằng chứng để trả lời giả thuyết, nhưng theo dõi tác động của chính công cụ quan sát lên CPU, disk và latency.

## 15. Bảo mật và retention của artifact JVM

JFR, GC log và thread dump có thể chứa thông tin nhạy cảm: tên class/package nội bộ, đường dẫn file, SQL, URL, thread name, custom event payload và một số giá trị nghiệp vụ. Cần:

- Lưu artifact trong storage có quyền truy cập giới hạn theo project/role.
- Mã hóa khi truyền và khi lưu theo policy.
- Redact secret/token/credential trước khi xuất nếu nguồn có thể chứa chúng.
- Không ghi payload cá nhân hoặc nội dung request đầy đủ vào custom JFR event.
- Giữ checksum, run ID, JDK version và thời gian tạo để xác minh nguồn gốc.
- Đặt retention theo mục đích điều tra và chính sách dữ liệu; xóa theo lịch được phê duyệt.
- Không upload JFR/thread dump lên nơi chia sẻ công khai hoặc đính kèm vào ticket có phạm vi truy cập quá rộng.

Thread dump và JFR có thể lớn. Nên lưu summary/metadata cùng artifact thô, ghi kích thước và hash, và kiểm tra upload hoàn tất trước khi xóa bản cục bộ.

## 16. Tiêu chí PASS, FAIL và INCONCLUSIVE

**PASS** khi:

- JFR, GC log và thread dump được thu theo kế hoạch hoặc các nguồn thay thế được ghi rõ.
- JVM shutdown theo quy trình; in-flight request/transaction/message được hoàn tất hoặc chuyển giao an toàn.
- JVM mới dùng đúng runtime/config và chỉ nhận traffic sau khi dependency/readiness đạt.
- Không mất hoặc tạo trùng tác dụng nghiệp vụ; queue/consumer state và cache phục hồi theo policy.
- SLI/SLO trở lại ngưỡng trong mục tiêu; RTO/RPO đạt theo định nghĩa.
- Artifact trước/sau restart liên kết được với cùng run ID và có thể đọc lại.

**FAIL** khi có bằng chứng vi phạm tiêu chí bắt buộc: request/transaction đã ACK bị mất, message bị ACK trước khi xử lý bền vững, side effect trùng, readiness bật khi dependency chưa sẵn sàng, restart loop, RTO vượt mục tiêu hoặc SLI không phục hồi.

**INCONCLUSIVE** khi collector không thu được cửa sổ quan trọng, runner/JVM crash khiến thiếu bằng chứng và không có telemetry thay thế, load generator không đạt workload hoặc môi trường dependency khác với kịch bản; chưa có vi phạm bắt buộc nào khác được xác minh.

Thiếu JFR không tự động có nghĩa ứng dụng FAIL nếu các tiêu chí khác có bằng chứng đủ; nhưng nếu mục tiêu cụ thể của bài test là chẩn đoán CPU/lock và không có nguồn thay thế, kết luận về mục tiêu đó phải là INCONCLUSIVE. Không được ghi PASS chỉ vì process mới đã chạy.

## 17. Những sai lầm thường gặp

- **Restart trước khi lưu bằng chứng.** Mất heap/runtime state và thread stack của process gây lỗi.
- **Chỉ dùng một thread dump.** Không phân biệt được trạng thái chờ bình thường với thread bị kẹt lâu.
- **Chỉ nhìn GC pause.** Bỏ qua allocation, safepoint, dependency wait và lock contention.
- **Coi JFR luôn miễn phí.** Recording chi tiết vẫn tiêu tốn CPU, disk và dung lượng; cần giới hạn cấu hình.
- **Không rotation GC log.** Log có thể lấp đầy filesystem và gây lỗi thứ cấp.
- **Dùng PID cũ sau restart.** Lệnh chẩn đoán không còn trỏ tới process mới.
- **Bật readiness ngay khi process sống.** Dependency, consumer và cache có thể chưa sẵn sàng.
- **ACK message trước commit.** Restart có thể làm mất công việc đã bị broker coi là hoàn tất.
- **Không kiểm tra request timeout sau commit.** Client retry có thể tạo giao dịch trùng.
- **Restart tất cả replica cùng lúc.** Hệ thống có thể mất capacity hoặc quorum.
- **Tin shutdown hook luôn chạy.** Kill cứng, OOM hoặc host failure có thể bỏ qua hook.
- **Không liên kết artifact với timeline.** Không thể ghép JFR, GC log và thread dump với đúng cửa sổ fault.
- **Không bảo vệ artifact.** Thread dump/JFR có thể làm lộ thông tin nhạy cảm.

JFR, GC log và thread dump có giá trị nhất khi được thu có chủ đích trước và sau một sự kiện, gắn với cùng timeline và run ID. Trong môi trường JVM có state và dependency, chẩn đoán phải đi cùng quy trình drain, shutdown, startup, readiness và đối soát dữ liệu. Khi kết hợp bằng chứng runtime với SLI/SLO, trạng thái queue/transaction và RTO/RPO, nhóm có thể xác định nguyên nhân suy giảm, đánh giá tác động của restart và chứng minh ứng dụng đã phục hồi an toàn thay vì chỉ thấy process mới hoạt động.
