# Giả định mọi pipeline đều có đầy đủ ngữ nghĩa dataflow

Một pipeline thường được vẽ thành các bước nối tiếp nhau: source đọc dữ liệu, các stage biến đổi, rồi sink ghi kết quả. Nhưng hình dạng pipeline chỉ cho biết dữ liệu hoặc công việc đi qua những bước nào. Nó không tự bảo đảm các bước được lập lịch theo dependency, chạy song song, giữ thứ tự, truyền backpressure, lưu state, xử lý event time, phục hồi sau lỗi hay giao dữ liệu đúng một lần.

Đây là một nhầm lẫn phổ biến khi dùng từ “dataflow” cho nhiều loại công cụ khác nhau. Một chuỗi hàm đồng bộ, một đồ thị CompletableFuture, một luồng Reactive Streams, một distributed stream processor và một workflow orchestrator đều có thể được gọi là pipeline, nhưng semantics và guarantee của chúng rất khác nhau.

Trong module **DATAFLOW_PROGRAMMING**, cần phân biệt rõ:

- **Pipeline topology:** các node/stage và đường nối giữa chúng.
- **Dataflow semantics:** quy tắc quyết định khi nào node chạy, dữ liệu nào được chuyển, trạng thái nào được giữ, lỗi được xử lý ra sao và khi nào toàn graph được xem là hoàn tất.
- **Runtime guarantees:** những hành vi cụ thể mà implementation cam kết trong điều kiện bình thường, overload, cancellation, restart và phân tán.

Đừng suy luận guarantee từ tên sản phẩm, sơ đồ graph hoặc việc API có các hàm mang tên `map`, `filter`, `flatMap`. Hãy xác định contract, đọc tài liệu đúng phiên bản và kiểm chứng bằng test.

## 1. Pipeline topology không đồng nghĩa với dataflow semantics

Một pipeline là cách tổ chức các stage và kết nối giữa chúng. Dataflow semantics quy định cách dữ liệu và dependency điều khiển việc thực thi.

Ví dụ topology:

```mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> T["Transform"]
    T --> W["Write"]
```

Sơ đồ này chưa trả lời:

- Stage chạy ngay khi nhận item hay chờ đủ batch?
- Stage sau có chạy trên thread khác không?
- Có bao nhiêu item được xử lý đồng thời?
- Nếu Validate thất bại thì item bị bỏ, retry hay làm dừng toàn pipeline?
- Nếu Write chậm thì Source có bị pause không?
- Khi process restart, dữ liệu được đọc lại từ đâu?
- Completion của Write có nghĩa là request đã gửi hay dữ liệu đã commit bền vững?

Hai implementation có topology giống nhau vẫn có thể cho kết quả khác nhau về ordering, timing, failure và recovery.

### Pipeline tuyến tính, DAG và graph có feedback

| Cấu trúc | Đặc điểm | Cần xác minh |
| --- | --- | --- |
| Sequential pipeline | Stage chạy lần lượt trong cùng luồng điều khiển | Blocking, exception propagation và resource lifecycle |
| DAG | Node có dependency có hướng, không có chu trình | Readiness, scheduling, fan-out/fan-in và failure policy |
| Cyclic/feedback graph | Dữ liệu có thể quay lại node trước | Iteration boundary, termination, state và deadlock |
| Distributed graph | Node chạy trên nhiều worker/process | Partition, serialization, network, checkpoint và consistency |

Một thư viện hỗ trợ composition hàm không nhất thiết là runtime lập lịch cho DAG. Một workflow engine có DAG task cũng không nhất thiết xử lý từng event liên tục.

### Static dataflow và dynamic dataflow

Trong static/synchronous dataflow (SDF), số token mỗi actor tiêu thụ và phát trên mỗi lần chạy được xác định trước. Runtime có thể dùng các production/consumption rate này để kiểm tra cân bằng và xây static schedule. Khi graph và rate cố định, một số quyết định scheduling có thể được tính trước.

Trong dynamic dataflow, số lượng item hoặc dependency có thể phụ thuộc dữ liệu và trạng thái runtime. Scheduler phải theo dõi token readiness, nhánh điều kiện, fan-out hoặc số task phát sinh khi chạy.

Với một edge SDF, nếu actor A phát (p) token mỗi lần chạy và actor B tiêu thụ (c) token mỗi lần chạy, repetition count (q_A), (q_B) phải thỏa:

\[
q_A \times p = q_B \times c
\]

Ví dụ A phát 2 token, B tiêu thụ 3 token; một repetition vector tối giản là (q_A=3), (q_B=2). Điều kiện cân bằng này là cơ sở để tìm static schedule, nhưng graph vẫn cần kiểm tra deadlock, initial token và buffer capacity. Có rate cố định không tự chứng minh mọi lịch chạy đều khả thi.

Hai khái niệm cần tách biệt:

- **Synchronous dataflow** nói về mô hình token/rate và khả năng lập lịch của graph.
- **Synchronous/blocking API** nói về cách một lời gọi chờ kết quả trong thread gọi.

Một hệ thống SDF không nhất thiết phải dùng I/O blocking; một API bất đồng bộ cũng không tự biến graph thành SDF.

## 2. Giả định sai: khai báo graph là runtime tự biết thứ tự và dependency

Một sơ đồ thể hiện A nối tới C và B nối tới C chỉ nói C phụ thuộc vào A/B theo topology. Runtime phải có cơ chế theo dõi completion của hai nhánh và chỉ chạy C khi điều kiện readiness thỏa mãn.

### Data dependency và control dependency

- **Data dependency:** node cần giá trị output của node trước.
- **Control dependency:** node chỉ được phép chạy sau một sự kiện/trạng thái, dù không cần payload của node trước.

Nếu chỉ mô tả data dependency mà bỏ qua control dependency, pipeline có thể chạy sai thứ tự nghiệp vụ, ví dụ gửi thông báo trước khi transaction commit.

### Ví dụ dependency join

```mermaid
flowchart TD
    A["Load profile"] --> J["Join"]
    B["Load permissions"] --> J
    J --> C["Build response"]
```

Node Build response chỉ sẵn sàng khi cả profile và permissions đã có kết quả hợp lệ. Cần xác minh runtime có semantics join/all-of hay code ứng dụng tự ghép hai kết quả.

### Kiểm tra readiness

- Node chạy khi tất cả dependency bắt buộc hoàn tất hay chỉ cần một nhánh?
- Nhánh optional có timeout/fallback không?
- Dependency thất bại có làm graph fail ngay hay chờ các nhánh còn lại?
- Node có thể chạy nhiều lần khi upstream phát nhiều item không?
- Có phân biệt một lần chạy của task với nhiều record đi qua operator không?

Đừng dùng một sơ đồ DAG để suy ra số lần thực thi. Một node có thể chạy một lần cho cả job, một lần cho mỗi partition hoặc một lần cho từng item.

## 3. Giả định sai: mọi stage đều chạy bất đồng bộ và song song

Một pipeline được viết theo kiểu chaining chưa chắc đã chạy song song. Nhiều API chỉ biểu diễn composition; execution policy phụ thuộc cách tạo stage, executor và implementation.

### Ví dụ CompletableFuture

```java
ExecutorService ioPool = Executors.newFixedThreadPool(8);

CompletableFuture<Profile> profile =
    CompletableFuture.supplyAsync(() -> loadProfile(userId), ioPool);

CompletableFuture<Permissions> permissions =
    CompletableFuture.supplyAsync(() -> loadPermissions(userId), ioPool);

CompletableFuture<Response> response =
    profile.thenCombine(
        permissions,
        (p, auth) -> buildResponse(p, auth)
    );
```

Hai source task được submit độc lập vào executor nên có thể chạy chồng lấp. Stage kết hợp chỉ chạy khi cả hai kết quả đã sẵn sàng.

Ngược lại, `thenApply` trên một future đã hoàn tất có thể thực thi callback ngay trên thread gọi đăng ký continuation; `thenApplyAsync` chuyển callback sang executor. Không nên giả định mọi continuation đều có thread riêng.

### Cần kiểm tra

- API có lazy hay eager execution?
- Stage chạy inline, trên caller thread, common pool hay executor được chỉ định?
- Có giới hạn worker và queue không?
- Callback blocking có chiếm event loop/worker quan trọng không?
- Có bảo đảm thứ tự callback không?
- Cancellation hoặc rejection khi executor shutdown được xử lý thế nào?

### Sai lầm thường gặp

Tạo nhiều CompletableFuture bằng `thenApply` rồi kết luận chúng chạy song song. Chaining chỉ thể hiện dependency; task có thực sự chạy song song còn phụ thuộc source scheduling và executor.

## 4. Giả định sai: pipeline luôn eager hoặc luôn lazy

Một số pipeline bắt đầu thực thi ngay khi subscribe/submit; một số chỉ chạy khi có demand hoặc khi terminal operation được gọi.

| Kiểu thực thi | Thời điểm bắt đầu thường gặp | Câu hỏi |
| --- | --- | --- |
| Eager | Khi tạo/submit task | Có task chạy trước khi consumer sẵn sàng không? |
| Lazy | Khi terminal operation/subscribe | Có thể bỏ pipeline mà không thực thi không? |
| Cold publisher | Mỗi subscription thường tạo một execution độc lập | Nhiều subscriber có đọc nguồn nhiều lần không? |
| Hot publisher | Source phát độc lập với subscriber | Subscriber đến muộn có bỏ lỡ item không? |
| Scheduled workflow | Khi trigger/lịch chạy | Trigger trùng, retry và backfill được xử lý thế nào? |

Không đánh đồng lazy với backpressure. Lazy chỉ nói khi nào computation bắt đầu; backpressure nói producer điều chỉnh tốc độ theo demand/capacity của consumer.

## 5. Giả định sai: mọi stream đều có event time, watermark và window

Một stream chỉ là chuỗi item được phát theo thời gian. Điều đó không tự cung cấp event-time semantics.

### Ba khái niệm thời gian

- **Processing time:** thời điểm runtime xử lý event.
- **Ingestion time:** thời điểm hệ thống nhận event.
- **Event time:** timestamp gắn với sự kiện tại nơi nó xảy ra.

Nếu event bị trễ do mạng hoặc retry, processing order có thể khác event-time order. Một API reactive thông thường không tự biết watermark, late event hay window aggregation.

### Ví dụ

Một thiết bị gửi event có timestamp 10:00, nhưng do mất kết nối, event tới server lúc 10:07. Nếu pipeline dùng processing time, event có thể rơi vào cửa sổ 10:07. Nếu dùng event time, nó thuộc cửa sổ 10:00 và có thể được xem là late.

### Cần xác minh

- Runtime có event-time clock không?
- Watermark được tạo từ source hay operator?
- Watermark có thể đi lùi không?
- Late event được drop, side output, update window hay trigger correction?
- Window là tumbling, sliding hay session?
- State của window được giữ tới khi nào?

Nếu yêu cầu chỉ là xử lý từng item ngay khi đến, không cần chọn stream engine có event-time chỉ vì dữ liệu đến liên tục. Nếu cần analytics theo thời điểm sự kiện, phải chọn runtime có semantics tương ứng.

## 6. Giả định sai: mọi pipeline tự giữ state và khôi phục state

Một transformation thuần có thể không giữ state giữa các item. Một stateful operator cần định nghĩa state scope và lifecycle.

### Các loại state khác nhau

| State | Ví dụ | Phạm vi |
| --- | --- | --- |
| Local variable | Counter trong callback | Một lần gọi |
| Process state | Cache trong JVM | Một process |
| Operator state | Buffer/aggregate state của operator | Một operator instance/partition |
| Keyed state | Tổng tiền theo customer ID | Một key/partition |
| Durable state | Database hoặc state backend có persistence | Qua restart theo guarantee của storage/runtime |

Việc dùng một map trong lambda không tạo ra distributed keyed state. Nếu task được chạy trên nhiều worker, mỗi worker có thể có bản map riêng.

### Cần xác minh

- State gắn với task, worker, key hay job?
- State có thread-safe không?
- State có được checkpoint/snapshot không?
- State có TTL/cleanup không?
- Khi rescale, state được phân phối lại thế nào?
- Schema state thay đổi có tương thích không?
- Restart từ checkpoint có khôi phục cả source position không?

Không coi local cache là state bền vững. Không coi checkpoint của operator là bằng chứng source và sink cùng có consistent snapshot.

## 7. Giả định sai: thứ tự input luôn được giữ ở output

Ordering phụ thuộc phạm vi: một producer, một partition, một key, một subscription hay toàn graph.

Ví dụ, một stage nhận event 1, 2, 3 rồi xử lý song song. Event 3 có thể hoàn tất trước event 1 nếu công việc có thời gian khác nhau. Nếu output được phát ngay khi hoàn tất, thứ tự có thể là 3, 2, 1.

### Các mức ordering

- FIFO trong một queue;
- Ordering trong một partition;
- Ordering theo key;
- Ordering theo source;
- Total ordering toàn hệ thống.

Total ordering trong hệ thống phân tán thường tốn coordination và giảm parallelism. Nhiều workload chỉ cần ordering theo key.

### Cần xác minh

- Queue có FIFO không?
- Nhiều worker có xử lý cùng partition đồng thời không?
- Completion order hay input order được dùng khi emit?
- Retry có làm record cũ xuất hiện sau record mới không?
- Join/fan-in có yêu cầu reorder buffer không?

Nếu cần ordering, viết invariant cụ thể, ví dụ “mọi event cùng account giữ sequence tăng dần”, thay vì nói chung chung “pipeline phải có thứ tự”.

## 8. Giả định sai: mọi pipeline đều có backpressure

Backpressure yêu cầu consumer có thể truyền thông tin demand/capacity về upstream và producer tuân thủ thông tin đó.

Một pipeline có queue giữa hai stage nhưng producer vẫn submit không giới hạn không có backpressure; nó chỉ có buffer.

### Reactive Streams demand

Trong Reactive Streams/Java Flow, subscriber yêu cầu số item bằng `Subscription.request(n)`. Publisher phải tôn trọng demand của subscription. Nhưng adapter nối với một nguồn không kiểm soát được tốc độ vẫn có thể cần buffer hoặc policy riêng.

### Các cơ chế overload không giống nhau

| Cơ chế | Ý nghĩa |
| --- | --- |
| Backpressure | Consumer giảm demand; producer điều chỉnh phát |
| Bounded queue | Giới hạn số item chờ |
| Rate limit | Giới hạn số item/request theo thời gian |
| Concurrency limit | Giới hạn operation in-flight |
| Drop/reject | Bỏ hoặc từ chối item khi quá tải |
| Durable buffer | Ghi backlog ra storage/broker |

### Cần xác minh

- Buffer có bounded không?
- Khi đầy thì block, reject, drop hay spill?
- Tín hiệu demand có truyền qua adapter tới source không?
- Blocking có thể làm nghẽn event loop không?
- Một subscriber chậm có làm chậm các subscriber khác không?
- Có metric queue depth, lag, demand và dropped/rejected item không?

Không gọi một pipeline là reactive chỉ vì API trả về Publisher hoặc Flux. Hãy kiểm tra demand propagation xuyên suốt source, operator, adapter và sink.

## 9. Giả định sai: retry đồng nghĩa với exactly-once

Retry tạo khả năng một logical item được thực hiện qua nhiều attempt nếu operation có thể chạy lại sau timeout hoặc lỗi không rõ kết quả; các attempt có thể tạo duplicate side effect. Chỉ gọi đó là at-least-once delivery khi source/retry policy thực sự bảo đảm item sẽ được giao lại tới khi xác nhận hoặc được chuyển sang một cơ chế xử lý lỗi có chủ đích. Exactly-once effect cần phối hợp source position, processing state và sink commit hoặc dùng idempotency.

### Các guarantee cần phân biệt

| Guarantee | Ý nghĩa khái quát | Rủi ro |
| --- | --- | --- |
| At-most-once | Không retry; item có thể bị bỏ khi lỗi trước xác nhận | Có thể mất dữ liệu |
| At-least-once | Source/retry policy tiếp tục giao lại tới khi xác nhận hoặc chuyển lỗi theo contract | Có thể duplicate |
| Exactly-once state processing | Runtime khôi phục state/position theo checkpoint nhất quán trong phạm vi hỗ trợ | Không tự bảo đảm external side effect |
| Exactly-once effect | Kết quả quan sát ở sink chỉ xảy ra một lần theo contract | Cần transaction/idempotency và boundary rõ |

### Ví dụ ambiguous outcome

Client gửi payment request. Server commit thành công nhưng response bị mất. Client timeout và retry. Nếu không có idempotency key, payment có thể bị ghi hai lần dù pipeline chỉ có một logical item.

### Cần xác minh

- Retry ở cấp item, batch, task hay job?
- Có exponential backoff, jitter và retry budget không?
- Timeout có nghĩa server chưa commit hay kết quả chưa biết?
- Sink hỗ trợ transaction/idempotency key không?
- Source offset và sink commit có cùng transaction boundary không?
- Dead-letter/replay có giữ được original identity không?

Không dùng cụm exactly-once nếu tài liệu chỉ nói operator state được checkpoint. Phải ghi rõ phạm vi guarantee và external system nào nằm ngoài transaction.

## 10. Giả định sai: lỗi ở một node luôn dừng hoặc luôn cô lập toàn pipeline

Failure policy phụ thuộc loại graph và runtime:

- Một lỗi có thể fail-fast toàn job;
- Một record lỗi có thể được reject sang side output;
- Một stage có thể retry độc lập;
- Một nhánh có thể fail trong khi nhánh khác tiếp tục;
- Một workflow task có thể được retry mà không chạy lại các task đã thành công.

### Phân biệt lỗi

| Lỗi | Ví dụ | Policy cần xác định |
| --- | --- | --- |
| Data error | Schema sai, field thiếu | Reject, quarantine hoặc fail |
| Transient error | Network timeout, rate limit | Retry có giới hạn |
| Infrastructure error | Worker/node chết | Restart, reschedule, restore |
| Programming error | Null bug, invariant violation | Fail, alert, không retry mù quáng |
| Partial batch error | Một record trong batch không hợp lệ | Partial commit, split hay fail cả batch |

### Cần xác minh

- Error có giữ record identity và context không?
- Retry có lặp side effect không?
- Một nhánh fail có cancel nhánh khác không?
- Có timeout và terminal error signal không?
- Dead-letter queue có retention/replay policy không?
- Cleanup có chạy khi error xảy ra trong error handler không?

Một pipeline không có error contract sẽ dễ biến lỗi dữ liệu thành mất dữ liệu im lặng hoặc retry storm.

## 11. Giả định sai: cancellation tự dừng mọi computation

Cancellation có thể chỉ thay đổi trạng thái future hoặc gửi yêu cầu dừng. Tác vụ blocking, native call hoặc HTTP request có thể tiếp tục chạy nếu không có cơ chế hủy thực sự.

Ví dụ, `CompletableFuture.cancel(true)` không bảo đảm interrupt computation nền đã tạo ra future. Trong contract của `CompletableFuture`, tham số `mayInterruptIfRunning` không được dùng để interrupt computation nền. Nếu cần dừng task do `ExecutorService` tạo, phải giữ và cancel đúng `Future<?>` của task đó hoặc gọi cancellation API của client. Cancellation của future chỉ làm future chuyển sang trạng thái cancelled/exceptional theo contract.

Reactive Streams `Subscription.cancel()` là yêu cầu hủy bất đồng bộ. Subscriber không nên coi việc method return là bằng chứng publisher, transport hoặc side effect bên dưới đã cleanup xong; có thể còn tín hiệu/công việc đang in-flight trong cuộc đua với cancellation.

### Cần xác minh

- Cancel có ngăn task mới được submit không?
- Có interrupt thread hoặc gọi cancellation API của client không?
- In-flight request đã gửi có được hủy không?
- Có output phát sau terminal cancellation không?
- Resource/permit được release khi task thực sự dừng hay ngay khi future đổi state?
- Cancel một subscriber có ảnh hưởng subscriber khác không?

Phân biệt rõ cancel-requested, cancelled future và operation thực sự stopped.

## 12. Giả định sai: completion của pipeline nghĩa là dữ liệu đã bền vững

Một stage có thể complete khi:

- Đã nhận item;
- Đã đưa item vào queue;
- Đã submit async request;
- Đã nhận response;
- Đã commit transaction;
- Đã fsync/được broker xác nhận theo durability policy.

Các mốc này không tương đương.

### Completion boundary

```mermaid
flowchart LR
    A["Accepted"] --> Q["Queued"]
    Q --> P["Processed"]
    P --> S["Sent to sink"]
    S --> C["Committed"]
    C --> D["Durable confirmation"]
```

Hãy xác định API future/callback đại diện cho mốc nào. Nếu future hoàn tất sau khi request được submit, caller không được hiểu đó là durable commit.

### Cần xác minh

- Completion của source có nghĩa đã đọc hay đã acknowledge?
- Completion của operator có nghĩa đã phát output hay downstream đã xử lý?
- Sink trả success trước hay sau transaction commit?
- Checkpoint có chờ sink transaction hoàn tất không?
- Shutdown có flush buffer và chờ durable acknowledgment không?

## 13. Giả định sai: graph phân tán hoạt động như một process dùng chung memory

Khi graph chạy trên nhiều worker, edge có thể phải serialize dữ liệu, truyền qua network, partition và retry. Một reference Java không thể tự nhiên được chia sẻ giữa hai process.

### Khác biệt khi phân tán

| In-process | Distributed |
| --- | --- |
| Function call/reference | Serialization/network message |
| Shared heap hoặc object reference | Heap riêng từng process |
| Local executor queue | Remote queue/broker/shuffle |
| Local exception | Remote failure/timeout/ambiguous response |
| Một process restart | Worker restart, reschedule, partial failure |
| Local clock | Clock giữa node có thể lệch |

### Cần xác minh

- Partition key và partition count;
- Data locality và network shuffle;
- Serialization format/schema evolution;
- Retry khi message đã gửi nhưng acknowledgment mất;
- Worker loss và state reassignment;
- Clock skew và event-time semantics;
- Network partition và split-brain behavior;
- Resource isolation và multi-tenancy.

Một graph được biểu diễn trong code không chứng minh runtime có distributed scheduler. Một distributed scheduler cũng không bảo đảm mọi operator có thể scale tuyến tính.

## 14. Giả định sai: graph deterministic và có thể replay giống hệt

Kết quả có thể không deterministic khi phụ thuộc:

- Wall-clock time hoặc random number;
- Thứ tự thread hoàn tất;
- Shared mutable state;
- External API/database thay đổi;
- Non-deterministic iteration order;
- Retry timing và race;
- Floating-point aggregation theo thứ tự khác nhau.

### Cách giảm nondeterminism

- Inject clock và random seed;
- Dùng immutable input và deterministic key;
- Ghi source offset, schema version và configuration;
- Tránh side effect không idempotent trong transformation;
- Ghi rõ ordering guarantee;
- Dùng replay fixture có input, timing và external response được kiểm soát.

Replay cùng input không đảm bảo cùng output nếu pipeline gọi service ngoài hoặc phụ thuộc state thay đổi theo thời gian.

## 15. Giả định sai: mọi transformation đều thuần và an toàn để retry

Một transformation thuần (pure function) chỉ phụ thuộc input và không tạo side effect quan sát được. Nhưng stage thực tế có thể ghi database, gửi email, cập nhật cache hoặc gọi API.

### Pure transformation và side effect

| Loại stage | Ví dụ | Có thể retry an toàn? |
| --- | --- | --- |
| Pure map/filter | Chuẩn hóa chuỗi, tính field | Thường có, nếu input giống nhau |
| Read-only lookup | Đọc profile | Có thể, nhưng dữ liệu trả về có thể đổi |
| Idempotent write | Upsert theo stable key | Có thể theo contract |
| Non-idempotent write | Tăng balance, tạo payment mới | Không nếu thiếu idempotency |
| External notification | Gửi email/SMS | Có thể gửi trùng |

### Cần xác minh

- Stage có side effect gì?
- Side effect có idempotency key không?
- Có transaction boundary rõ không?
- Retry có thể chạy song song với attempt cũ chưa dừng không?
- Có deduplication window và retention phù hợp không?

Không đặt side effect tùy ý trong callback rồi giả định runtime sẽ rollback khi downstream fail.

## 16. Giả định sai: mọi pipeline có cùng lifecycle và ownership

Một stage có thể sở hữu executor/client/publisher; stage khác chỉ mượn chúng. Đóng sai thứ tự có thể làm continuation bị reject hoặc callback dùng resource đã đóng.

### Lifecycle cần làm rõ

1. Khi nào source bắt đầu nhận dữ liệu?
2. Ai chịu trách nhiệm stop admission?
3. Ai đóng publisher và chờ terminal signal?
4. Ai chờ in-flight task drain?
5. Ai shutdown executor?
6. Ai đóng client, connection pool và state store?
7. Shutdown deadline và forced cancellation là gì?

Một workflow orchestrator có thể đánh dấu task hoàn tất khi process trả exit code 0; điều đó không tự chứng minh consumer downstream đã xử lý dữ liệu mà task gửi đi.

## 17. Giả định sai: mọi pipeline đều tự quản lý schema và data contract

Pipeline nối được hai hệ thống không có nghĩa schema tương thích. Một field đổi kiểu, enum thêm giá trị hoặc timezone thay đổi có thể làm stage sau xử lý sai.

### Contract cần kiểm tra

- Schema format và version;
- Required/optional field;
- Default value và null semantics;
- Backward/forward compatibility;
- Serialization/coder compatibility;
- Validation boundary;
- Malformed record policy;
- Data classification, privacy và retention.

Nên validate contract ở ingress hoặc boundary rõ ràng. Khi schema không tương thích, quarantine record và ghi lý do thay vì chuyển dữ liệu sai sâu vào graph.

## 18. Giả định sai: có graph là đã quan sát được toàn bộ execution

Execution graph chỉ mô tả topology hoặc plan. Nó có thể không cho thấy queue wait, pending task, retry, backpressure, state size hoặc remote dependency.

### Bộ tín hiệu cần có

| Tín hiệu | Câu hỏi trả lời |
| --- | --- |
| Throughput theo stage | Stage nào xử lý ít hơn input? |
| Queue depth/lag | Dữ liệu đang chờ ở đâu? |
| Queue wait và processing time | Chậm do chờ hay do tính toán? |
| In-flight/concurrency | Có quá nhiều operation đang mở không? |
| Retry/error/rejection | Stage nào thất bại hoặc bị quá tải? |
| Checkpoint/restore | State có được lưu và phục hồi đúng không? |
| Partition skew | Một worker/key có bị nóng không? |
| End-to-end trace | Một item đi qua graph theo đường nào? |

Không chỉ đo job RUNNING. Cần biết graph có tiến triển và dữ liệu có đạt completion boundary hay không.

## 19. Bảng đối chiếu: pipeline nào có semantics nào?

Bảng sau chỉ mô tả xu hướng phổ biến; guarantee thực tế phụ thuộc API, phiên bản, cấu hình và adapter.

| Loại công cụ | Dependency composition | Backpressure | Durable state/recovery | Event time/window | Distributed scheduling |
| --- | --- | --- | --- | --- | --- |
| Hàm tuần tự trong ứng dụng | Do code điều khiển | Không mặc định | Không mặc định | Không mặc định | Không |
| CompletableFuture | Completion dependency | Không phải demand protocol | Không mặc định | Không | Không |
| Reactive Streams/Flow | Operator/subscription graph | Có demand contract | Không mặc định | Không mặc định | Không |
| Broker consumer pipeline | Offset/message flow | Ứng dụng thường phải phối hợp pause/resume, poll size và quota | Broker lưu message/offset theo config | Không mặc định | Consumer group/partition coordination |
| Distributed stream processor | DAG/operator graph | Thường có flow control | Có thể có checkpoint/state recovery | Tùy engine | Có |
| Workflow orchestrator | Task dependency DAG | Không phải item-level backpressure mặc định | Lưu task/run metadata; data state tùy hệ thống | Lịch/trigger, không đồng nghĩa event time | Có thể phân phối task |

Không dùng bảng này để thay tài liệu sản phẩm. Dùng nó để đặt câu hỏi đúng category trước khi chọn công cụ.

## 20. Quy trình kiểm chứng semantics trước khi thiết kế

### Bước 1: mô tả workload

Ghi rõ batch hay stream, item rate, payload, burst, key distribution, latency budget, ordering, state, external side effect và failure expectation.

### Bước 2: viết contract cho từng stage và edge

Mỗi stage cần trả lời:

- Input/output schema;
- Trigger và scheduling;
- Concurrency/parallelism;
- Ordering;
- State scope;
- Error/retry;
- Cancellation;
- Completion boundary;
- Resource ownership.

Mỗi edge cần trả lời buffer capacity, byte budget, backpressure, drop/reject policy và durability.

### Bước 3: phân biệt capability mặc định và capability cần cấu hình

Ghi từng tính năng là:

- Có sẵn theo contract;
- Có nhưng cần bật/cấu hình;
- Cần adapter/custom code;
- Không hỗ trợ;
- Chưa xác minh.

Không coi “có thể tự code” là capability built-in của runtime. Workaround cần có owner, test và chi phí bảo trì.

### Bước 4: kiểm tra bằng test nhỏ

| Test | Điều cần chứng minh |
| --- | --- |
| Dependency gate | Node join chỉ chạy khi đủ dependency |
| Thread/executor | Stage chạy trên executor nào và có block không |
| Ordering | Output order ở đúng phạm vi yêu cầu |
| Slow consumer | Buffer bounded và overload policy đúng |
| Late event | Event-time/window behavior đúng nếu cần |
| Restart | State/source position được khôi phục |
| Retry | Duplicate và side effect được kiểm soát |
| Cancellation | Task/network/resource thực sự dừng theo contract |
| Shutdown | Drain, flush và durable completion |
| Schema change | Compatibility và malformed record policy |

### Bước 5: ghi evidence và giới hạn

Với mỗi guarantee, lưu tài liệu/version, cấu hình, test result và giới hạn đã biết. Nếu chỉ có marketing claim hoặc demo đơn giản, đánh dấu chưa xác minh.

## 21. Ví dụ: cùng topology nhưng khác semantics

Giả sử hai pipeline cùng có topology:

```mermaid
flowchart LR
    S["Source"] --> M["Map"]
    M --> F["Filter"]
    F --> W["Sink"]
```

### Implementation A: hàm tuần tự

```java
for (Event event : source.readAll()) {
    Event mapped = map(event);
    if (isValid(mapped)) {
        sink.write(mapped);
    }
}
```

Các stage chạy theo flow điều khiển của vòng lặp. Nếu `sink.write` block, vòng lặp dừng đọc tiếp. Có thể có implicit backpressure do blocking, nhưng không có nghĩa có Reactive Streams demand protocol, distributed checkpoint hay event-time window.

### Implementation B: CompletableFuture

```java
CompletableFuture<Result> result =
    CompletableFuture.supplyAsync(source::readOne, ioExecutor)
        .thenApplyAsync(this::map, cpuExecutor)
        .thenApplyAsync(this::filterAndValidate, cpuExecutor)
        .thenCompose(this::writeAsync);
```

Đây là một chain completion bất đồng bộ cho một logical item. Đoạn code là ví dụ minh họa, giả định các method và executor đã được khai báo. Nó không tự tạo bounded stream buffer, không định nghĩa event time, không lưu durable state và không bảo đảm retry exactly-once. Muốn xử lý nhiều item đồng thời phải có admission/concurrency policy riêng.

### Điều rút ra

Topology giống nhau nhưng execution, buffering, concurrency, failure và recovery khác nhau. Hãy so sánh semantics theo yêu cầu thay vì so sánh hình vẽ pipeline.

## 22. Những câu hỏi cần hỏi trước khi tin một pipeline

1. Dependency nào là data dependency, dependency nào là control dependency?
2. Node chạy một lần, một lần mỗi partition hay một lần mỗi item?
3. Execution eager, lazy, push hay pull?
4. Stage chạy trên thread/executor nào?
5. Có giới hạn queue, bytes và in-flight không?
6. Khi consumer chậm, source nhận feedback nào?
7. Ordering được bảo đảm trong phạm vi nào?
8. Có event time, watermark và late-data policy không?
9. State được lưu ở đâu và scope là gì?
10. Checkpoint có bao gồm source position và sink commit không?
11. Retry có thể tạo duplicate side effect không?
12. Cancellation có dừng computation và I/O thật không?
13. Completion nghĩa là accepted, processed, committed hay durable?
14. Restart/rescale có khôi phục state và partition đúng không?
15. Schema evolution và malformed record được xử lý thế nào?
16. Có metric/trace để quan sát queue, lag, retry và in-flight không?

## 23. Bài tập tự kiểm tra

**Câu 1.** Một API có các hàm map/filter/flatMap. Có thể kết luận nó hỗ trợ distributed dataflow không?

*Đáp án:* Không. Đây có thể chỉ là operator composition trong một process. Cần kiểm tra distributed scheduling, partitioning, state, network và recovery.

**Câu 2.** Hai nhánh được nối vào một join node. Điều gì cần xác minh?

*Đáp án:* Join chờ tất cả hay một nhánh, behavior khi một nhánh fail/timeout/cancel, và node chạy một lần hay nhiều lần theo item/partition.

**Câu 3.** Vì sao CompletableFuture chain không tự cung cấp backpressure?

*Đáp án:* CompletionStage biểu diễn dependency của kết quả; nó không định nghĩa demand protocol hoặc giới hạn số future đang được tạo. Ứng dụng phải quản lý admission và in-flight.

**Câu 4.** Dữ liệu đến liên tục có đồng nghĩa runtime hỗ trợ event time không?

*Đáp án:* Không. Event time cần timestamp semantics, watermark, window và late-event policy.

**Câu 5.** Retry một request sau timeout có thể tạo kết quả gì?

*Đáp án:* Kết quả ban đầu có thể đã commit nhưng response bị mất. Retry có thể duplicate side effect nếu thiếu idempotency hoặc transaction.

**Câu 6.** Vì sao local HashMap trong operator không phải distributed state?

*Đáp án:* Mỗi process/worker có thể có bản map riêng, không tự partition, checkpoint hay restore đồng nhất.

**Câu 7.** Publisher đã gửi onComplete. Có thể kết luận sink đã durable commit mọi item không?

*Đáp án:* Không. onComplete chỉ là terminal signal theo publisher contract. Phải theo dõi công việc subscriber offload và sink commit/durability riêng.

**Câu 8.** Cần ghi gì khi một capability chưa được chứng minh?

*Đáp án:* Đánh dấu chưa xác minh, ghi phiên bản/cấu hình, test cần chạy, owner và giới hạn/rủi ro; không tự suy diễn là có.

## Ghi nhớ

Pipeline là topology; dataflow semantics là contract của execution. Không phải pipeline nào cũng có dependency scheduler, asynchronous parallelism, demand/backpressure, event time, keyed state, ordering, distributed checkpoint, exactly-once effect hay cancellation đầy đủ.

Hãy hỏi mỗi stage chạy khi nào, trên executor nào, với bao nhiêu item in-flight; hỏi mỗi edge giới hạn buffer ra sao; hỏi state, retry, ordering và completion được định nghĩa ở boundary nào. Phân biệt capability built-in với workaround, kiểm chứng bằng test và ghi rõ giới hạn theo phiên bản/cấu hình. Chỉ khi semantics phù hợp workload và đã có evidence, pipeline mới là nền tảng đáng tin cho hệ thống dataflow.
