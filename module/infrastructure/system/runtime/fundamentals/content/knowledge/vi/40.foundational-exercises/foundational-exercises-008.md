# Đọc hồ sơ hiệu năng và stack trace để xác định nút thắt hoặc điểm chờ

Khi một service chậm, CPU profile có thể cho thấy phần code đang tiêu thụ CPU, còn thread dump hoặc off-CPU profile có thể cho thấy thread đang bị chặn ở đâu. Distributed trace cho biết những khoảng thời gian đó nằm ở đoạn nào của một request. Mỗi công cụ chỉ nhìn một phần của vấn đề: stack trace của exception không đo thời gian chạy, CPU profile không giải thích đầy đủ thời gian chờ I/O, và một span dài không tự nói rõ thread đang làm gì. Bài thực hành này hướng dẫn đọc các bằng chứng đó theo đúng câu hỏi, ghép chúng lại và tránh kết luận vượt quá dữ liệu.

Bài thuộc chương **Thực hành nền tảng** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các ví dụ dùng tên hàm và stack giả lập, có thể áp dụng cho nhiều runtime và hệ điều hành. Mục tiêu là học cách đọc hồ sơ hiệu năng (performance profile), stack trace, thread state và trace spans để phân biệt CPU-bound với waiting-bound, tìm nơi tiêu thụ CPU, xác định điểm chờ và đề xuất bước kiểm tra tiếp theo.

Sau bài học, bạn có thể:

- Phân biệt CPU profile, off-CPU profile, thread dump, exception stack trace và distributed trace.
- Đọc stack frame theo thứ tự gọi hàm và xác định self time với inclusive/cumulative time.
- Hiểu sample count, sampling period và giới hạn của profiling.
- Đọc flame graph và tìm nhánh chiếm nhiều CPU samples.
- Nhận diện stack đang chạy, runnable, blocked, waiting hoặc sleeping.
- Phân biệt nơi thread chờ với nơi đang giữ lock hoặc làm dependency chậm.
- Dùng trace spans để xác định request dành thời gian ở queue, application code hay dependency.
- Kết hợp profile, stack trace và trace trong cùng time window và đúng instance.
- Thực hành điều tra một tình huống CPU-bound và một tình huống chờ lock/queue/dependency.
- Viết kết luận dựa trên bằng chứng, nêu rõ điều đã biết và điều cần đo thêm.

## 1. Bản đồ công cụ: mỗi loại dữ liệu trả lời câu hỏi nào?

Trước khi đọc một file profile hoặc stack trace, hãy xác định nó được tạo để trả lời câu hỏi gì.

| Dữ liệu | Thường ghi nhận | Câu hỏi chính |
|---|---|---|
| CPU profile / on-CPU profile | Stack được lấy mẫu khi thread đang chạy trên CPU | CPU đang được tiêu thụ ở code path nào? |
| Allocation profile | Nơi tạo object hoặc cấp phát memory | Code path nào tạo nhiều allocation? |
| Off-CPU profile | Stack hoặc sự kiện trong khoảng thread không chạy | Thread đang chờ ở code path nào? |
| Thread dump | Stack và trạng thái các thread tại một thời điểm | Thread đang chạy, blocked, waiting hay sleeping? |
| Exception stack trace | Chuỗi lời gọi tại thời điểm exception được tạo/ném | Lỗi đi qua những hàm nào? |
| Distributed trace | Span và duration qua các thành phần của một request | Request mất thời gian ở công đoạn nào? |
| Runtime/OS metrics | CPU, queue, lock, GC, I/O, throttling và resource counters | Hiện tượng xảy ra ở phạm vi nào và kéo dài bao lâu? |

Không nên xem các loại dữ liệu này như những tên gọi khác nhau của cùng một thứ. CPU profile là phép đo mẫu theo thời gian; exception stack trace là dấu vết của một lần lỗi; thread dump là ảnh chụp trạng thái; distributed trace là timeline của operation.

## 2. Quy trình điều tra trước khi mở profile

Một profile có thể rất lớn nhưng không hữu ích nếu không biết lúc nào, process nào và workload nào đã được đo.

Trước khi phân tích, ghi lại:

1. **Triệu chứng:** latency tăng, throughput giảm, CPU cao, timeout hay queue backlog?
2. **Phạm vi:** service, instance, process, thread, container hay host?
3. **Thời điểm:** khoảng thời gian nào xảy ra sự cố?
4. **Workload:** endpoint, request mix, payload size và concurrency nào đang chạy?
5. **Môi trường:** phiên bản binary/runtime, CPU quota, memory limit và cấu hình liên quan.
6. **Công cụ:** loại profile, sampling period, thời gian capture và overhead dự kiến.
7. **Correlation:** request/trace ID, process ID, thread ID và instance ID nếu có.

### 2.1. Chọn đúng cửa sổ thời gian

Nếu latency tăng trong 10:05–10:10, profile thu lúc 10:30 có thể không phản ánh nguyên nhân. Hãy ưu tiên profile và trace được thu trong cùng khoảng sự cố hoặc tái hiện được cùng workload.

### 2.2. Chọn đúng instance

Một service có nhiều replica. Aggregate profile có thể che giấu một instance bị nóng CPU hoặc một node bị throttling. So sánh instance chậm với instance bình thường khi có thể.

### 2.3. Chọn câu hỏi cụ thể

Ví dụ:

- CPU tăng: hàm nào chiếm CPU samples?
- Request chậm nhưng CPU thấp: thread đang chờ gì?
- Một thread blocked: thread nào giữ lock?
- Queue tăng: thời gian chờ nằm trước worker hay trong dependency?

Đừng bắt đầu bằng việc đọc mọi dòng trong profile. Bắt đầu bằng một giả thuyết có thể kiểm chứng.

## 3. Cách đọc một stack trace

Stack trace thường hiển thị chuỗi stack frame. Mỗi frame đại diện cho một hàm/method đang nằm trên call stack tại thời điểm ghi nhận.

Ví dụ giả lập:

~~~text
at CheckoutHandler.handleRequest(CheckoutHandler)
at Router.dispatch(Router)
at HttpServer.process(HttpServer)
at Worker.run(Worker)
at Thread.startRoutine(Thread)
~~~

Thông thường, frame ở đầu là vị trí sâu nhất/đang thực thi tại thời điểm capture; các frame tiếp theo là caller. Cách trình bày cụ thể phụ thuộc công cụ và định dạng stack.

### 3.1. Đọc từ trên xuống

Với stack trên:

1. Worker đang xử lý request.
2. HTTP server gọi router.
3. Router gọi handler.
4. Handler là code ứng dụng gần nhất trong call path.

Stack chỉ cho thấy quan hệ gọi tại thời điểm capture. Nó không cho biết hàm nào mất nhiều thời gian nếu không có timing hoặc sampling data.

### 3.2. Frame thư viện không nhất thiết là nguyên nhân

Một stack có thể chứa nhiều frame runtime, framework hoặc thư viện. Frame sâu nhất có thể là nơi thread đang chờ hoặc nơi exception được ném; nguyên nhân gốc có thể nằm ở caller đã truyền dữ liệu sai, giữ lock quá lâu hoặc gọi dependency chậm.

### 3.3. Source line không phải lúc nào cũng chính xác

Optimization, inlining, stripped symbols, JIT compilation hoặc binary/source mismatch có thể làm vị trí dòng bị thiếu hoặc gần đúng. Kiểm tra symbol/build ID và đúng artifact trước khi dựa vào source line.

## 4. Exception stack trace khác performance profile

Exception stack trace được tạo khi một lỗi xảy ra. Nó giúp tìm call path dẫn tới lỗi, nhưng không đo tổng CPU time hay latency của request.

Ví dụ:

~~~text
DatabaseTimeout: operation exceeded deadline
  at DbClient.read(DbClient)
  at InventoryRepository.load(InventoryRepository)
  at CheckoutService.checkStock(CheckoutService)
  at CheckoutHandler.handle(CheckoutHandler)
~~~

Stack này cho biết exception đi qua DbClient và các caller. Nó chưa cho biết:

- Database thực sự chậm hay connection pool bị cạn.
- Request đã chờ bao lâu trước khi gọi database.
- Thread có bị scheduler delay hay throttling không.
- Đây là lỗi phổ biến hay một outlier.

Để trả lời, cần trace, database/client metrics, pool wait metrics và profile phù hợp.

## 5. Self time và inclusive/cumulative time

Trong CPU profile, hai cách tính thời gian thường gặp:

- **Self time:** thời gian/sample được quy trực tiếp cho frame đó, không cộng các hàm con.
- **Inclusive/cumulative time:** thời gian/sample thuộc frame đó và toàn bộ call subtree bên dưới.

Ví dụ call tree:

~~~text
handleRequest             inclusive 100 ms
  validateRequest         inclusive  70 ms
    parsePayload          self       45 ms
    checkRules            self       25 ms
  writeResponse           self       30 ms
~~~

Trong ví dụ này:

- handleRequest có inclusive time 100 ms.
- validateRequest có inclusive time 70 ms.
- parsePayload có self time 45 ms.
- checkRules có self time 25 ms.
- writeResponse có self time 30 ms.

Không cộng tất cả inclusive time với nhau vì thời gian của hàm con đã nằm trong inclusive time của caller. Khi tìm nơi tối ưu CPU, hãy xem self time để xác định code trực tiếp tiêu thụ CPU và inclusive time để hiểu tổng chi phí của một nhánh.

### 5.1. Hàm cha có inclusive time cao nhưng self time thấp

Điều đó thường có nghĩa hàm cha dành phần lớn thời gian trong các hàm con. Tối ưu phần thân hàm cha có thể không tác động đáng kể; cần mở rộng nhánh con để tìm nơi tiêu thụ thực sự.

### 5.2. Hàm con có self time cao

Đây là ứng viên trực tiếp để xem thuật toán, vòng lặp, parsing, copying hoặc computation. Tuy nhiên, vẫn cần xác minh nó nằm trên workload quan trọng và không phải artifact của sampling.

## 6. Sample count và sampling period

CPU profiler thường lấy mẫu stack theo chu kỳ hoặc sự kiện. Ví dụ, công cụ có thể ghi stack định kỳ khi thread đang chạy CPU. Số sample là cơ sở ước lượng phân bố CPU.

### 6.1. Tỷ lệ sample là ước lượng

Nếu 1.000 CPU samples được thu và 400 sample thuộc một nhánh, có thể ước lượng nhánh đó chiếm khoảng 40% CPU samples trong cửa sổ đo. Đây không phải phép đo chính xác từng microsecond.

### 6.2. Sample count thấp làm kết luận yếu

Một profile có 20 samples không đủ để xếp hạng ổn định các hàm chiếm 2–5%. Cần thời gian capture hoặc số lần lặp đủ lớn, đồng thời ghi rõ workload.

### 6.3. Sampling bias

Sampling period, scheduler behavior, CPU frequency, event source và profiler implementation có thể ảnh hưởng phân bố mẫu. Một số profiler dùng hardware counter hoặc event-based sampling; semantics khác với timer-based sampling.

### 6.4. Không so sánh profile khác cấu hình như thể tương đương

Khi so sánh trước/sau, dùng cùng profiler, sampling configuration, duration, workload và resource limit nếu có thể. Nếu thay đổi công cụ hoặc sampling period, ghi rõ và tránh so sánh phần trăm một cách trực tiếp.

## 7. Đọc flame graph

Flame graph biểu diễn stack samples theo các nhánh gọi hàm:

- Trục ngang thường biểu diễn số sample hoặc trọng số tích lũy, không phải timeline.
- Khối rộng biểu diễn nhiều samples hơn.
- Trục dọc biểu diễn độ sâu của call stack.
- Các khối lồng nhau biểu diễn caller/callee.

### 7.1. Khối rộng có ý nghĩa gì?

Khối rộng trong CPU flame graph cho biết nhánh đó chiếm tỷ lệ lớn trong tập CPU samples. Nó không nhất thiết có nghĩa hàm đó chạy lâu trong một lần gọi; có thể hàm được gọi rất nhiều lần.

### 7.2. Đọc nhánh từ caller tới callee

Tìm nhánh rộng rồi đi xuống các frame con để xác định nơi self samples tập trung. Nếu khối cha rộng nhưng các khối con phân tán, tổng chi phí nằm trong cả nhánh; nếu một khối con rất rộng, mở sâu hơn vào code path đó.

### 7.3. Flame graph không phải timeline

Vị trí trái/phải thường không biểu diễn thời điểm trước/sau. Không được suy ra request nào xảy ra trước chỉ từ vị trí ngang. Flame graph là hình dạng call stack có trọng số.

### 7.4. Flame graph CPU không cho thấy đầy đủ thời gian chờ

Thread đang blocked chờ network hoặc lock thường không được lấy mẫu như thread đang chạy CPU. Một flame graph CPU nhỏ không chứng minh request nhanh; cần off-CPU profile, thread dump hoặc trace.

## 8. Đọc thread dump và thread state

Thread dump thường chụp stack của nhiều thread cùng trạng thái tại một thời điểm. Nó hữu ích khi CPU thấp nhưng request vẫn chậm, hoặc khi nghi ngờ deadlock/lock contention.

Một số state phổ biến, tùy OS/runtime:

| State | Ý nghĩa khái quát | Điều tra tiếp |
|---|---|---|
| Running | Thread đang thực thi trên CPU | CPU profile, stack và core |
| Runnable/Ready | Có thể chạy nhưng chờ scheduler | Run queue, CPU saturation, affinity |
| Blocked | Chờ một điều kiện/tài nguyên, thường là lock hoặc I/O đồng bộ | Lock owner, I/O state, wait event |
| Waiting | Chờ event/condition/semaphore hoặc task khác | Ai sẽ đánh thức, điều kiện nào cần xảy ra |
| Sleeping/Timed waiting | Chờ timer hoặc timeout | Delay, polling, retry/backoff |

Tên state và ý nghĩa chính xác khác nhau giữa runtime. Ví dụ, một runtime có thể dùng “runnable” cho thread chưa được OS schedule; runtime khác báo state ở mức task.

### 8.1. Một dump là một thời điểm

Nếu một thread đang blocked tại thời điểm capture, nó có thể được đánh thức ngay sau đó. Để phân biệt chờ ngắn bình thường với chờ kéo dài, thu nhiều dump cách nhau một khoảng phù hợp hoặc dùng wait-duration metrics.

### 8.2. Nhiều thread có cùng stack

Nếu nhiều thread dừng ở cùng lock hoặc cùng queue, có thể có contention hoặc worker pool bị nghẽn. Cần xác định chúng đang chờ cùng một tài nguyên hay chỉ đi qua cùng code path.

### 8.3. Thread dump có thể không hiển thị owner rõ ràng

Một số runtime ghi lock owner hoặc monitor ID; một số công cụ không có thông tin này. Khi không thấy owner, dùng lock profiling, runtime diagnostics hoặc instrument acquire/release để tìm thread giữ tài nguyên.

## 9. Xác định điểm chờ và thread giữ lock

Stack của thread chờ lock chỉ cho biết nơi nó đang cố lấy lock. Nó chưa chỉ ra thread nào giữ lock hoặc vì sao lock chưa được nhả.

Ví dụ thread đang chờ:

~~~text
Thread-17: BLOCKED
  at Lock.acquire
  at InventoryCache.refresh
  at CheckoutService.loadInventory
  at CheckoutHandler.handle
~~~

Thread khác đang giữ lock:

~~~text
Thread-04: RUNNABLE
  at InventoryRepository.queryRemote
  at InventoryCache.refreshSnapshot
  at InventoryCache.refresh
  at ScheduledRefresh.run
~~~

Giả thuyết: ScheduledRefresh giữ lock trong lúc gọi remote repository. Checkout request phải chờ lock cho tới khi remote call kết thúc.

### 9.1. Bằng chứng cần tìm

- Lock/monitor identifier có khớp giữa waiter và owner không?
- Owner có giữ lock trong khi thực hiện I/O hoặc công việc dài không?
- Thời gian giữ lock có tương quan với request latency không?
- Có nhiều waiter cùng tranh lock không?
- Có lock ordering tạo deadlock không?

### 9.2. Không kết luận chỉ từ tên hàm

Tên InventoryCache.refresh có thể gợi ý lock contention nhưng không chứng minh. Cần xem lock identity, owner, duration hoặc tái hiện với profiler/trace.

## 10. Distributed trace: gắn stack với request latency

Trace biểu diễn đường đi của một operation qua các thành phần. Mỗi span có start time, duration, parent/child relationship và attribute tùy instrumentation.

Ví dụ một request:

~~~text
Checkout request                 850 ms
  Application queue              310 ms
  Handler execution               45 ms
  Inventory lock wait            260 ms
  Database query                 180 ms
  Serialize + response            55 ms
~~~

Các đoạn trong ví dụ được giả định là tuần tự để tổng duration bằng 850 ms. Trong trace thật, span con có thể lồng nhau hoặc chạy song song; không được cộng duration của mọi span một cách máy móc.

### 10.1. Trace cho biết thời gian nằm ở đâu

Nếu queue span dài, request chờ worker trước khi handler bắt đầu. Nếu database span dài, cần xem client pool wait, network và database server. Nếu handler span dài nhưng CPU thấp, xem lock, blocking I/O hoặc runtime scheduler.

### 10.2. Span duration không đồng nghĩa CPU time

Một span 300 ms có thể chỉ tiêu thụ 5 ms CPU và chờ phần còn lại. CPU profile và trace trả lời hai câu hỏi khác nhau.

### 10.3. Trace context và thread context

Trong runtime asynchronous, một request có thể chuyển qua nhiều thread/task. Thread ID trong một stack không nhất thiết giữ nguyên suốt request. Correlate bằng trace/span context hoặc request ID thay vì giả định một request gắn với một thread duy nhất.

## 11. Ghép profile, thread dump và trace

Một workflow hữu ích:

1. Dùng service metrics để xác định latency, throughput và instance bất thường.
2. Dùng distributed trace để tìm span hoặc phase chiếm wall-clock time.
3. Nếu CPU cao, thu CPU profile cùng instance và time window.
4. Nếu CPU thấp hoặc có wait, thu thread dump/off-CPU profile và wait metrics.
5. Nếu nghi lock, xác định waiter và owner.
6. Nếu dependency chậm, đối chiếu client span với server-side metrics.
7. Viết giả thuyết, xác định phép đo phân biệt các khả năng và kiểm chứng.

~~~mermaid
flowchart TD
    A["Latency/throughput bất thường"] --> B["Trace: request chậm ở phase nào?"]
    B --> C{"CPU execution chiếm phần lớn?"}
    C -- "Có" --> D["CPU profile / flame graph"]
    D --> E["Tìm nhánh có self samples lớn"]
    C -- "Không" --> F["Thread dump / off-CPU / wait metrics"]
    F --> G["Phân loại queue, lock, I/O, scheduler, timer"]
    E --> H["Đối chiếu cùng request/instance/time window"]
    G --> H
    H --> I["Đặt giả thuyết và đo xác nhận"]
~~~

## 12. Bài thực hành A: CPU-bound trong xử lý payload

### 12.1. Bối cảnh

Một endpoint xử lý báo cáo có p95 latency tăng khi payload lớn. CPU của instance cao, throughput không tăng tương ứng. Trace cho thấy handler execution chiếm phần lớn wall time.

CPU profile được thu trong 60 giây với workload đại diện, tổng cộng 20.000 samples:

| Nhánh/hàm | Self samples | Tỷ lệ self samples |
|---|---:|---:|
| parsePayload | 8.400 | 42% |
| normalizeRecords | 4.000 | 20% |
| calculateAggregates | 3.000 | 15% |
| serializeOutput | 2.000 | 10% |
| GC/runtime support | 1.600 | 8% |
| Other | 1.000 | 5% |
| **Tổng** | **20.000** | **100%** |

Call tree rút gọn:

~~~text
ReportHandler.generate       inclusive 100%
  parsePayload               self       42%
  normalizeRecords           self       20%
  calculateAggregates        self       15%
  serializeOutput            self       10%
  runtime/GC                 self        8%
  other                      self        5%
~~~

### 12.2. Câu hỏi

1. Nhánh nào là ứng viên CPU bottleneck đầu tiên?
2. Vì sao không nên kết luận ReportHandler.generate tự tiêu thụ 100% CPU?
3. Nếu parsePayload có inclusive time 55% nhưng self time 42%, phần còn lại đang nằm ở đâu?
4. Nên thu thập thêm dữ liệu gì trước khi sửa thuật toán?
5. Sau khi tối ưu parsePayload, cần so sánh metric nào?

### 12.3. Gợi ý

- Xem self samples để tìm code trực tiếp tiêu thụ CPU.
- Mở call tree của parsePayload để biết nó gọi helper nào.
- Kiểm tra payload size, record count và request mix.
- So sánh CPU per request cùng p95/p99 và throughput.

### 12.4. Lời giải

parsePayload là ứng viên đầu tiên vì chiếm 42% self samples, cao nhất trong profile. ReportHandler.generate có inclusive time 100% vì nó là root của call tree và bao gồm các hàm con; không có nghĩa thân hàm đó tự tiêu thụ toàn bộ CPU.

Nếu parsePayload inclusive 55% nhưng self 42%, khoảng 13% samples nằm trong các hàm con của nó. Cần mở rộng nhánh để xem helper nào chiếm phần đó. Không thể kết luận toàn bộ 42% có thể loại bỏ; parsing là công việc cần thiết, mục tiêu là giảm chi phí cho cùng kết quả.

Trước khi sửa, kiểm tra payload distribution, allocation profile, số lần parse, dữ liệu đầu vào và tính đúng đắn của output. Sau sửa, chạy cùng workload và so CPU time per operation, p95/p99, throughput, allocation/GC và error rate. Nếu payload mix thay đổi, phải phân nhóm kết quả.

## 13. Bài thực hành B: CPU thấp nhưng request chờ lock

### 13.1. Bối cảnh

Một API inventory có p95 latency tăng từ 100 ms lên 620 ms. CPU utilization của process chỉ khoảng 30%, throughput giảm. Trace của request chậm:

| Phase | Duration |
|---|---:|
| Application queue | 80 ms |
| Handler execution | 25 ms |
| Inventory lock wait | 350 ms |
| Database call | 120 ms |
| Serialize/response | 45 ms |
| **Tổng** | **620 ms** |

Thread dump ghi nhận:

~~~text
Thread-17: BLOCKED
  at InventoryLock.acquire
  at InventoryCache.refresh
  at CheckoutService.loadInventory
  at CheckoutHandler.handle

Thread-04: RUNNABLE
  at InventoryRepository.queryRemote
  at InventoryCache.refreshSnapshot
  at InventoryCache.refresh
  at ScheduledRefresh.run
~~~

### 13.2. Câu hỏi

1. Đây có phải CPU-bound bottleneck không? Bằng chứng nào hỗ trợ kết luận?
2. Thread-17 đang làm gì?
3. Thread-04 có vai trò gì trong giả thuyết?
4. Stack dump đã đủ chứng minh Thread-04 là lock owner chưa?
5. Cần thu thập thêm dữ liệu nào?
6. Vì sao tăng CPU quota có thể không cải thiện p95?

### 13.3. Gợi ý

- So sánh CPU utilization với wall-clock time.
- Phân biệt waiter và owner.
- Xác nhận lock/monitor ID.
- Kiểm tra liệu remote call có diễn ra trong critical section.
- Thu nhiều dump hoặc lock profiling để xem thời gian giữ lock.

### 13.4. Lời giải

Bằng chứng hiện tại nghiêng về waiting-bound: CPU chỉ khoảng 30%, trace ghi 350 ms ở lock wait và stack của Thread-17 cho thấy nó đang block tại thao tác acquire lock. Thread-04 đang chạy trong nhánh refresh và là ứng viên owner vì stack đi qua refreshSnapshot/refresh. Tuy nhiên, chỉ từ stack giả lập chưa thể chứng minh lock identity khớp hoặc Thread-04 đang giữ đúng lock; cần lock owner metadata hoặc profiler.

Nếu xác nhận Thread-04 giữ lock trong lúc gọi remote repository, có thể rút ngắn critical section: lấy dữ liệu bên ngoài lock rồi chỉ khóa đoạn cập nhật state cần thiết, hoặc dùng cơ chế snapshot/single-flight phù hợp. Phải kiểm tra tính nhất quán và race condition sau thay đổi.

Tăng CPU quota có thể không giúp vì waiter đang blocked chờ lock, không phải thiếu CPU capacity. Nếu owner chờ network trong khi giữ lock, tăng CPU cũng không làm remote service trả lời nhanh hơn.

## 14. Bài thực hành C: queue wait hay scheduler wait?

### 14.1. Bối cảnh

Một worker service xử lý job theo queue. Dashboard ghi:

- Host CPU utilization: 45%.
- Container CPU utilization theo quota: 95%.
- Throttled time tăng.
- Queue age tăng từ 20 ms lên 400 ms.
- Worker thread count không đổi.

Trace của job có 300 ms trước khi handler bắt đầu. Thread dump không cho thấy worker đang chạy handler ở thời điểm job đó được enqueue.

### 14.2. Câu hỏi

1. 300 ms trước handler có nhất thiết là OS run queue wait không?
2. Host CPU 45% có loại trừ CPU limit của container không?
3. Metric nào giúp xác định job đang chờ application worker hay thread runnable?
4. Vì sao cần xem quota và throttling ở container scope?

### 14.3. Lời giải

Không. Nếu job chưa được worker lấy khỏi application queue, đó là application queue wait. OS run queue chỉ liên quan khi một thread đã runnable nhưng chưa được scheduler cấp CPU. Hai khoảng chờ có thể xảy ra liên tiếp hoặc cùng góp phần vào latency.

Host CPU 45% không loại trừ container bị giới hạn vì quota của container có thể tương đương ít core hơn toàn host. Throttled time tăng là bằng chứng cần kiểm tra CPU quota. Cần quan sát enqueue/dequeue timestamp, queue depth/age, active worker, runnable delay, throttled periods và CPU usage theo container.

Nếu queue wait tăng do worker pool quá nhỏ, tăng worker có thể giúp nhưng cũng có thể tăng contention hoặc downstream load. Nếu throttling làm worker không được chạy đủ, cần xem lại quota/capacity và node contention trước khi điều chỉnh concurrency.

## 15. Bài thực hành D: dependency chậm hay code ứng dụng chậm?

### 15.1. Bối cảnh

Một request có wall-clock latency 900 ms. CPU profile của service không cho thấy hàm ứng dụng nào chiếm tỷ lệ lớn. Trace:

~~~text
GET /orders                    900 ms
  authenticate                  12 ms
  application queue             18 ms
  load order                    25 ms
  call pricing API              790 ms
  serialize response            55 ms
~~~

Client-side stack ở lúc capture:

~~~text
Thread-22: WAITING
  at HttpClient.awaitResponse
  at PricingClient.quote
  at OrderService.calculate
  at OrderHandler.get
~~~

### 15.2. Câu hỏi

1. Bằng chứng hiện tại chỉ về phía nào?
2. Vì sao CPU profile có thể không cho thấy pricing API là bottleneck?
3. Cần đối chiếu dữ liệu nào ở phía pricing service?
4. Stack WAITING có chứng minh thread bị deadlock không?

### 15.3. Lời giải

Trace cho thấy call pricing API chiếm 790 ms trong tổng 900 ms. Stack cho thấy thread đang chờ response ở HttpClient. Điều này nghiêng về dependency wait, nhưng cần kiểm tra span có bao gồm connection pool wait, DNS, connect/TLS, network transit và server processing hay không.

CPU profile của service gọi không thể hiện nhiều CPU cho thời gian thread chờ response. Cần đối chiếu trace phía pricing service, client connection pool metrics, timeout/retry, network latency và server processing. Một stack WAITING tại một thời điểm không chứng minh deadlock; nó có thể là trạng thái chờ response bình thường.

## 16. Cách phân biệt các điểm chờ thường gặp

| Dấu hiệu | Có thể là | Bằng chứng xác nhận |
|---|---|---|
| Thread runnable, chưa được chạy | Scheduler wait | Runnable delay, run queue, per-core saturation |
| Thread blocked tại mutex/monitor | Lock wait | Lock ID, owner, lock wait duration |
| Thread chờ socket response | Network/dependency wait | Client span, socket state, server trace |
| Job chưa được worker nhận | Application queue wait | Enqueue/dequeue time, queue age |
| Thread ngủ tới deadline | Timer/sleep wait | Timer event, timeout/backoff policy |
| Container bị dừng theo quota | CPU throttling | Throttled periods/time và quota |
| Thread chờ database connection | Connection pool wait | Pool pending count, acquire duration |
| Thread chờ disk operation | Disk I/O wait | I/O trace, block metrics, syscall evidence |

Không suy ra nguyên nhân chỉ từ một từ như WAITING hoặc BLOCKED. Hãy xem runtime định nghĩa state đó thế nào và tài nguyên nào đang được chờ.

## 17. Các lỗi đọc profile và stack thường gặp

### 17.1. Chọn hàm có inclusive time cao nhất rồi tối ưu

Hàm cha có thể chỉ bao trọn thời gian của các hàm con. Xem self time và mở rộng nhánh trước khi chọn điểm sửa.

### 17.2. Xem flame graph như timeline

Chiều ngang thường là sample weight, không phải thời gian xảy ra. Dùng trace timeline để biết thứ tự và duration của request.

### 17.3. Coi exception stack là performance profile

Stack của exception cho biết đường gọi dẫn tới lỗi, không phải phân bố CPU hay thời gian của toàn request.

### 17.4. Coi thread dump là bằng chứng lịch sử

Thread dump là snapshot tại thời điểm capture. Cần nhiều mẫu hoặc duration metrics để biết một trạng thái kéo dài bao lâu.

### 17.5. Nhầm waiter với owner

Stack ở lock acquire cho thấy waiter. Cần lock owner metadata hoặc profile để tìm thread giữ lock.

### 17.6. Coi CPU thấp là không có bottleneck

CPU thấp có thể đi cùng queue, lock, I/O, dependency hoặc throttling theo scope khác.

### 17.7. Coi một profile là đại diện mọi workload

Profile chỉ đại diện workload, instance, thời gian và cấu hình đã đo. Payload hoặc traffic mix khác có thể làm hotspot thay đổi.

### 17.8. Bỏ qua overhead và sampling

Profiler có thể làm tăng CPU/memory hoặc ảnh hưởng timing. Ghi cấu hình capture và so sánh với baseline không profiling khi cần.

## 18. Viết kết luận điều tra có thể kiểm chứng

Một kết luận tốt nên tách:

- **Quan sát:** điều gì được đo trực tiếp?
- **Diễn giải:** quan sát gợi ý nguyên nhân nào?
- **Mức chắc chắn:** bằng chứng đã xác nhận hay mới là giả thuyết?
- **Bước tiếp theo:** phép đo nào phân biệt các giả thuyết?

Ví dụ:

> Trong cửa sổ 10:05–10:10 trên instance api-3, p95 tăng lên 620 ms trong khi process CPU khoảng 30%. Trace ghi nhận 350 ms ở span inventory lock wait. Thread dump có nhiều waiter tại InventoryLock.acquire; một thread refresh đang chạy qua nhánh gọi repository. Bằng chứng hiện nghiêng về lock contention, có thể do refresh giữ lock trong lúc chờ dependency. Chưa xác nhận lock owner vì dump không cung cấp lock ID tương ứng. Bước tiếp theo là bật lock profiling hoặc thu owner metadata trong cùng workload.

Kết luận này có thể được kiểm chứng và không khẳng định quá mức điều chưa được đo.

## 19. Bài tập tổng hợp: chọn công cụ tiếp theo

Với mỗi tình huống, chọn loại dữ liệu nên thu tiếp và giải thích vì sao.

| Tình huống | Dữ liệu hiện có | Nên thu tiếp |
|---|---|---|
| A | CPU utilization cao, trace cho thấy handler execution dài | CPU profile/flame graph |
| B | CPU thấp, thread dump có nhiều waiter tại cùng lock | Lock owner/wait profiling |
| C | Queue age tăng, handler CPU thấp | Enqueue/dequeue metrics và worker pool metrics |
| D | Client span gọi API dài, client thread WAITING | Dependency-side trace và connection/network metrics |
| E | Exception stack cho thấy lỗi parse input | Input mẫu, error frequency và trace; profile nếu nghi chi phí CPU |
| F | Một instance chậm, aggregate service bình thường | Per-instance profile/trace và node/container metrics |

### 19.1. Tiêu chí tự đánh giá

Bạn đọc đúng khi có thể:

- Nêu được công cụ đang đo CPU, wall time, state hay call path lỗi.
- Chỉ ra self time và inclusive time khác nhau.
- Không coi flame graph là timeline.
- Phân biệt waiter với lock owner.
- Xác định trace span nào nằm trên critical path.
- Nêu được một phép đo tiếp theo để xác nhận giả thuyết.
- Ghi rõ scope, time window và giới hạn của kết luận.

## 20. Checklist thực hành

Trước khi kết thúc một lần điều tra, hãy kiểm tra:

1. Profile có đúng process, instance và time window không?
2. Workload có đại diện cho request chậm không?
3. Sampling duration và sample count có đủ không?
4. Đã phân biệt self time với inclusive time chưa?
5. Đã đọc flame graph như call-stack weight thay vì timeline chưa?
6. Stack trace là exception stack, thread dump hay profile sample?
7. Thread đang running, runnable, blocked, waiting hay sleeping theo semantics của runtime?
8. Nếu có lock wait, đã xác định lock owner chưa?
9. Trace đã tách queue, handler và dependency chưa?
10. Có nhầm span duration với CPU time không?
11. Có đối chiếu quota/throttling, connection pool và dependency metrics không?
12. Kết luận đã phân biệt quan sát, giả thuyết và bằng chứng xác nhận chưa?

## 21. Ghi nhớ và áp dụng

Khi đọc hồ sơ hiệu năng và stack trace, hãy đi theo trình tự:

1. Xác định triệu chứng, phạm vi, instance và time window.
2. Dùng trace để tìm phase chiếm wall-clock time của request.
3. Nếu CPU execution lớn, đọc CPU profile, self/inclusive time và flame graph.
4. Nếu CPU thấp hoặc có wait, đọc thread dump, off-CPU profile và wait metrics.
5. Nếu thread chờ lock, tìm owner và thời gian giữ lock.
6. Nếu thread chờ dependency, đối chiếu client span, server trace và connection/network metrics.
7. Đặt giả thuyết có thể phân biệt bằng phép đo.
8. Sau thay đổi, chạy lại cùng workload và so latency, throughput, CPU và error rate.

**CPU profile** chỉ ra code path tiêu thụ CPU; **thread dump/off-CPU profile** giúp xác định thread đang chờ ở đâu; **distributed trace** đặt các khoảng chờ và thực thi lên timeline của request; **exception stack trace** cho biết call path tại thời điểm lỗi. Kết hợp chúng trong cùng phạm vi và time window giúp phân biệt CPU bottleneck với lock, queue, I/O hoặc dependency wait.

Trong **RUNTIME_FUNDAMENTALS**, điều tra hiệu năng là quá trình liên kết trạng thái runtime với trải nghiệm của operation. Đọc đúng loại bằng chứng, hiểu giới hạn của từng công cụ và xác minh giả thuyết bằng phép đo tiếp theo giúp tìm nút thắt có cơ sở — độc lập với ngôn ngữ lập trình.
