# Quan sát giá trị trung gian mà không vô tình kích hoạt lại phép tính

Trong hệ thống khai báo, một biểu thức hoặc pipeline có thể được dựng trước rồi mới tính khi có nhu cầu. Một query builder có thể chỉ tạo logical plan; Java Stream thường trì hoãn duyệt dữ liệu tới terminal operation; reactive publisher có thể bắt đầu công việc khi subscribe; một workflow engine có thể chỉ thực thi node khi dependency đã sẵn sàng. Vì vậy, việc “xem thử giá trị” đôi khi không đơn giản là đọc một biến đã có sẵn.

Nếu debugger, logger hoặc công cụ quan sát gọi lại biểu thức để hiển thị giá trị, hệ thống có thể chạy query lần thứ hai, gọi remote service lần nữa, tiêu thụ stream lần nữa hoặc lặp side effect. Kết quả quan sát khi đó vừa tốn tài nguyên vừa có thể khác lần đầu vì dữ liệu, thời gian, random state hoặc trạng thái bên ngoài đã thay đổi.

Nguyên tắc cốt lõi là phân biệt **đặc tả**, **phép tính đang được thực thi** và **giá trị đã được tính**. Muốn quan sát an toàn, hãy đọc cấu trúc đặc tả hoặc ghi nhận giá trị tại đúng lần đánh giá vốn có; nếu cần xem lại, hãy dùng snapshot/materialized result có vòng đời rõ. Chỉ replay khi chủ động yêu cầu chạy lại và chấp nhận semantics của lần chạy mới.

## 1. Vì sao quan sát có thể làm chương trình chạy thêm lần nữa?

Xét một DSL:

```java
QuerySpec spec = query("orders")
    .where(eq(column("status"), value("PAID")))
    .select("order_id", "total");
```

`spec` có thể chỉ là dữ liệu mô tả query. Nhưng nếu debugger hiển thị `spec.execute()` để xem kết quả, thao tác inspect đã thực hiện I/O. Nếu người dùng bấm refresh trong cửa sổ debug, query có thể chạy thêm lần nữa.

Các tình huống phổ biến:

- Logger gọi `supplier.get()` để in giá trị lazy.
- Debugger đánh giá watch expression có gọi method.
- `Stream` bị terminal operation tiêu thụ; người dùng gọi terminal operation lần nữa.
- Reactive publisher lạnh bị subscribe lại và chạy lại nguồn.
- Query object bị `collect()` hai lần, tạo hai lần đọc dữ liệu.
- Getter dùng lazy loading mở query database khi debugger mở object.
- `toString()` duyệt collection, tải dữ liệu hoặc gọi remote API.
- Một metrics callback đọc lại state qua accessor có tác dụng phụ.

Quan sát vì vậy có thể làm thay đổi thời gian chạy, số lần gọi, lượng I/O và cả kết quả mà ta đang cố tìm hiểu.

## 2. Ba đối tượng cần phân biệt: specification, execution và value

| Đối tượng | Nội dung | Cách quan sát an toàn thường dùng |
|---|---|---|
| Specification | Ý định/cấu trúc cần thực hiện | In AST, logical plan, query text hoặc metadata |
| Execution | Một lần chạy cụ thể | Trace/span, execution ID, operator metrics, lifecycle event |
| Materialized value | Giá trị đã được tính và lưu lại | Đọc snapshot/result buffer đã có |

Một specification có thể được execute nhiều lần. Mỗi lần execute có execution ID và có thể đọc snapshot dữ liệu khác nhau. Một execution có thể phát nhiều intermediate value. Nếu chỉ lưu specification mà không lưu kết quả, không thể giả định rằng “xem kết quả” là thao tác thuần.

### 2.1. Đừng nhầm inspect với evaluate

`toString(spec)` nên trình bày cấu trúc đã có. `evaluate(spec)` hoặc `execute(spec)` có thể chạy công việc. Tên API, tài liệu và debugger integration cần phân biệt hai hành động này.

### 2.2. Định danh một lần thực thi

Gắn execution ID hoặc run ID vào mọi event giúp biết hai log thuộc cùng lần chạy hay hai lần replay. Cùng một specification hash không đủ để xác định execution, vì cùng đặc tả có thể chạy nhiều lần với parameter, snapshot hoặc context khác nhau.

## 3. Lazy và deferred evaluation làm thay đổi ý nghĩa của “xem giá trị”

Lazy evaluation trì hoãn tính toán cho đến khi giá trị được yêu cầu. Deferred execution trì hoãn toàn bộ hoặc một phần công việc tới một boundary như `execute`, `collect`, `subscribe` hoặc `commit`.

Ví dụ Java Stream:

```java
Stream<Order> paid = orders.stream()
    .filter(Order::isPaid)
    .map(this::enrich);
```

Ở đây `filter` và `map` chưa duyệt dữ liệu. Khi gọi `count()`, `toList()` hoặc terminal operation khác, pipeline mới được tiêu thụ.

Nếu debugger đánh giá `paid.toList()` để hiển thị, nó đã tiêu thụ stream. Gọi tiếp `paid.toList()` không phải “đọc lại biến”; stream đã dùng không được tái sử dụng và thường ném `IllegalStateException`.

### 3.1. Cold và hot source

Một cold publisher thường bắt đầu một execution riêng cho mỗi subscriber. Subscribe lần thứ hai có thể đọc file, query hoặc gọi API lần nữa. Hot publisher có thể chia sẻ một nguồn đang chạy giữa nhiều subscriber; subscriber mới có thể chỉ nhận phần dữ liệu từ thời điểm tham gia.

Do đó, thao tác thêm một subscriber để debug không trung lập. Nó có thể tạo execution mới, làm tăng tải hoặc thay đổi cách backpressure tác động tới source.

### 3.2. Giá trị có thể chưa tồn tại

Với deferred computation, trước execution chỉ có biểu thức/plan, chưa có “giá trị trung gian” để đọc. Debugger nên hiển thị `not evaluated`, `pending` hoặc trạng thái tương ứng, thay vì tự kích hoạt evaluation để tạo giá trị.

## 4. Quan sát cấu trúc thay vì chạy đặc tả

Khi muốn biết engine sẽ làm gì, trước tiên hãy inspect representation:

- AST và node type.
- Logical plan sau parse/validation.
- Physical plan đã được planner chọn.
- SQL hoặc DSL đã sinh.
- Parameter metadata (đã che giá trị nhạy cảm).
- Capability và effect annotation.
- Dependency graph, operator order và source origin.

Đây là quan sát cấu trúc. Nó có thể cho biết query có join nào, filter nào, node nào được cache hoặc operator nào được chọn mà không cần đọc dữ liệu thật.

### 4.1. Phân biệt estimated plan và actual execution

Logical/physical plan trước khi chạy thường chứa estimate: số hàng, cost, memory hoặc partition dự kiến. Actual execution mới có số hàng thực tế, thời gian và bytes đã đọc. Không nên chạy query chỉ để có actual metrics nếu mục tiêu chỉ là hiểu cấu trúc.

### 4.2. Plan inspection phải có hợp đồng rõ

Một API `explain()` nên nói rõ nó chỉ compile/plan hay có thể truy cập metadata từ catalog. Một số planner cần đọc schema hoặc statistics; việc đó vẫn là I/O, dù chưa chạy query nghiệp vụ. Giao diện debug nên thể hiện boundary này.

## 5. Snapshot giá trị tại lần tính đầu tiên

Nếu cần xem intermediate value, cách đáng tin cậy là ghi nhận nó ngay khi pipeline vốn đã tính giá trị đó:

```text
value = evaluate(expression)
snapshot.record(executionId, nodeId, value)
downstream.consume(value)
```

Snapshot lưu lại giá trị đã được tạo ra trong execution hiện tại. Debugger đọc snapshot mà không gọi lại `evaluate(expression)`.

### 5.1. Snapshot phải gắn với execution và node

Mỗi snapshot nên có:

- Execution/run ID.
- Node/operator ID.
- Sequence hoặc partition ID nếu có nhiều giá trị.
- Timestamp hoặc logical event time.
- Type/schema version.
- Giá trị hoặc bản biểu diễn đã serialize.
- Trạng thái completeness: full, sampled, truncated hoặc redacted.

Nếu không gắn execution ID, người xem có thể nhầm snapshot của lần chạy trước với lần chạy hiện tại.

### 5.2. Snapshot là bản ghi quan sát, không phải nguồn sự thật mới

Snapshot có thể bị cắt, lấy mẫu hoặc che dữ liệu nhạy cảm. UI cần hiển thị rõ mức độ đầy đủ. Không dùng snapshot đã truncate để quyết định logic nghiệp vụ hoặc thay thế nguồn dữ liệu chính.

### 5.3. Snapshot không tự động bất biến

Nếu lưu reference tới mutable object, object có thể bị thay đổi sau khi snapshot ghi nhận. Muốn quan sát đúng trạng thái tại thời điểm đó, cần copy sâu, serialize thành immutable representation hoặc dùng versioned value. Shallow copy một list vẫn có thể giữ reference tới các phần tử mutable.

## 6. Materialization: tính một lần rồi đọc lại kết quả

Materialization biến một computation lazy thành dữ liệu đã được lưu trong một boundary rõ ràng.

Ví dụ Java:

```java
List<OrderSummary> snapshot = orders.stream()
    .filter(Order::isPaid)
    .map(this::toSummary)
    .toList();

// Có thể inspect snapshot nhiều lần mà không chạy lại pipeline.
int size = snapshot.size();
OrderSummary first = snapshot.isEmpty() ? null : snapshot.get(0);
```

Pipeline chạy một lần để tạo list. Các lần đọc `snapshot` sau đó không gọi lại `filter` hoặc `toSummary`. `Stream.toList()` có từ Java 16; với Java 8–15 có thể dùng `collect(Collectors.toList())` và thêm import tương ứng.

### 6.1. Chi phí và giới hạn của materialization

Materialize toàn bộ dữ liệu có thể tốn memory, tăng latency trước khi có phần tử đầu và không phù hợp với stream vô hạn. Với dữ liệu lớn, cân nhắc:

- Chỉ materialize trường cần quan sát.
- Lấy sample hoặc giới hạn số record.
- Ghi snapshot theo batch/partition.
- Spill snapshot ra file/object store có TTL.
- Dùng ring buffer giữ vài phần tử gần nhất.
- Chỉ bật snapshot cho execution được chọn.

### 6.2. Materialize không đồng nghĩa cache vô thời hạn

Snapshot có thể chỉ hợp lệ trong execution hiện tại. Cần định nghĩa TTL, quota, encryption, quyền truy cập và cleanup. Không nên giữ vô hạn dữ liệu debug có thể chứa thông tin nhạy cảm.

## 7. Memoization và cache khác snapshot quan sát

Memoization lưu kết quả của một phép tính để lần gọi sau dùng lại thay vì tính lại. Nó thay đổi semantics thực thi bằng cách chia sẻ kết quả theo cache key và cache lifetime.

Snapshot ghi lại một giá trị của một execution để quan sát. Cache/memoization có mục tiêu tối ưu hoặc chia sẻ kết quả giữa các lần gọi.

| Cơ chế | Mục tiêu | Câu hỏi quan trọng |
|---|---|---|
| Snapshot | Debug/audit một execution | Giá trị tại node này trong run nào? |
| Materialization | Tạo dữ liệu có thể đọc lại | Kết quả được giữ ở đâu và bao lâu? |
| Memoization | Tránh tính lại | Cache key có bao gồm mọi dependency không? |
| Replay | Chạy lại computation | Input/context có giống lần trước không? |

### 7.1. Chỉ memoize khi cache key đầy đủ

Nếu kết quả phụ thuộc tenant, authorization, schema version, parameter, locale, clock hoặc data snapshot, cache key phải phản ánh những dependency đó. Nếu thiếu tenant hoặc quyền, cache có thể trả dữ liệu của caller khác.

### 7.2. Không cache biểu thức volatile như pure function

`random()`, `currentTime()` hoặc function đọc external state không thể được memoize tùy tiện. Cần định nghĩa rõ scope của giá trị: một lần gọi, một request, một transaction hay toàn execution.

### 7.3. Memoization có thể làm mất lần gọi quan sát được

Nếu function phát audit event hoặc có side effect, cache hit có thể bỏ qua lần gọi mà trước đó vẫn xảy ra. Vì vậy effectful computation không được coi là pure chỉ vì giá trị trả về giống nhau.

## 8. Tap/peek operator: quan sát trên đường dữ liệu hiện có

Một tap operator nhận giá trị đang đi qua pipeline, ghi nhận metadata hoặc gửi bản sao quan sát rồi chuyển chính giá trị đó tới downstream.

```text
source
  -> map(transform)
  -> tap(recordSnapshot)
  -> filter(predicate)
  -> sink
```

Tap tốt không subscribe thêm, không gọi lại upstream và không thay đổi giá trị được truyền tiếp. Nó quan sát cùng lần đánh giá.

### 8.1. Tap phải được thiết kế như một observer

Callback nên:

- Nhận giá trị đã được tính.
- Không gọi lại producer hoặc supplier.
- Không mutate object dùng chung.
- Không block thread xử lý chính quá lâu.
- Có giới hạn kích thước, sampling và backpressure riêng.
- Không ném exception làm thay đổi kết quả pipeline, trừ khi contract chủ ý quy định vậy.

### 8.2. Logging callback có thể làm đổi hành vi

Nếu callback gọi `value.toString()` và `toString()` kích hoạt lazy loading hoặc đọc network, tap không còn thuần quan sát. Nên dùng serializer/formatter an toàn, chỉ đọc field đã có và có giới hạn depth/size.

### 8.3. Tap không nên giữ reference lâu

Đẩy object mutable sang queue logging bất đồng bộ có thể khiến logger thấy state đã thay đổi sau đó. Tạo immutable event/snapshot nhỏ ngay tại tap, rồi gửi event đó sang hệ thống quan sát.

## 9. Java Stream: peek không phải công cụ replay hoặc snapshot tổng quát

Java Stream có `peek(Consumer)` để thực hiện hành động khi phần tử đi qua pipeline. Ví dụ:

```java
List<String> names = orders.stream()
    .filter(Order::isPaid)
    .peek(order -> metrics.increment("paid_order_seen"))
    .map(Order::customerName)
    .toList();
```

Trong pipeline này, `peek` quan sát các phần tử được duyệt trên đường tới terminal operation. Nhưng không nên coi `peek` là hook bảo đảm mọi phần tử luôn được thăm trong mọi pipeline.

### 9.1. Optimization có thể bỏ qua stage

Stream implementation được phép bỏ qua một số stage hoặc behavioral parameter nếu kết quả terminal operation vẫn xác định được. Ví dụ `count()` trên source có size đã biết có thể tính count mà không cần duyệt mọi phần tử; các stage trung gian như `peek` có thể không được gọi.

Vì vậy, không dùng `peek` làm nơi thực hiện business side effect bắt buộc hoặc làm bằng chứng kiểm toán rằng mọi phần tử đã được xử lý. Nếu cần quan sát từng phần tử thực sự được xử lý, hãy đặt instrumentation ở boundary thực thi mà contract bảo đảm hoặc dùng collector/terminal logic phù hợp.

### 9.2. Terminal operation chỉ tiêu thụ stream một lần

```java
Stream<Order> stream = orders.stream().filter(Order::isPaid);

List<Order> firstRun = stream.toList();
// stream.toList() lần nữa là sử dụng lại stream đã tiêu thụ.
```

Nếu cần vừa lưu kết quả vừa inspect, hãy materialize một lần vào collection rồi dùng collection đó. Không gọi terminal operation thứ hai chỉ để log.

### 9.3. Parallel Stream và thread safety

`peek` có thể được gọi từ nhiều thread trong parallel pipeline. Counter, collector hoặc buffer quan sát phải thread-safe và không dựa vào thứ tự callback nếu ordering không được bảo đảm. Đồng bộ hóa quá mức cũng có thể làm thay đổi hiệu năng mà ta đang đo.

## 10. Reactive Streams: tap khác với subscribe lần thứ hai

Reactive library thường cung cấp hook như `doOnNext`, `doOnEach`, `doOnComplete`, `doOnError` hoặc `tap` tùy thư viện. Các hook này gắn vào một subscription và quan sát signal trong lần chạy đó.

```java
Flux<Order> observed = source
    .map(this::normalize)
    .doOnNext(order -> snapshotStore.record(order.id(), order.status()));
```

Khi subscriber tiêu thụ `observed`, hook nhận phần tử đang đi qua. Nhưng nếu code gọi `subscribe()` thêm lần nữa hoặc `block()` để “xem kết quả”, một cold publisher có thể chạy lại source và operator chain.

### 10.1. Một subscriber cho execution cần quan sát

Gắn hook trước khi subscribe, sau đó quan sát log/trace của subscription đó. Tránh tạo subscriber debug thứ hai nếu không muốn tạo thêm execution.

### 10.2. Hot publisher và multicast

Với hot source, subscriber bổ sung có thể thay đổi demand, buffer hoặc retention policy. Nếu subscriber debug chậm, nó có thể gây backpressure hoặc làm đầy queue tùy operator. Chọn cơ chế tap/metrics được thiết kế cho fan-out và có policy khi observer chậm.

### 10.3. Observe signal mà không giữ payload nhạy cảm

Hook có thể chỉ ghi execution ID, node ID, type, size, duration và trạng thái. Không nhất thiết phải lưu toàn bộ payload để biết operator có chạy hay không.

## 11. SQL: EXPLAIN không giống EXPLAIN ANALYZE

Trong SQL, cần phân biệt công cụ xem plan với công cụ chạy query để đo actual metrics.

- `EXPLAIN` thường trả plan ước lượng mà không thực thi statement nghiệp vụ.
- `EXPLAIN ANALYZE` thường thực sự chạy statement và thu số hàng/thời gian thực tế.

Ví dụ PostgreSQL:

```sql
EXPLAIN
SELECT order_id, total
FROM orders
WHERE status = 'PAID';
```

Lệnh trên xem plan dự kiến. Còn:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, total
FROM orders
WHERE status = 'PAID';
```

sẽ thực thi query để thu metrics. Tùy DBMS, cú pháp và hành vi có thể khác. Với `INSERT`, `UPDATE`, `DELETE` hoặc function có side effect, analyze có thể thay đổi dữ liệu hoặc tạo tác động bên ngoài. Transaction rollback không nhất thiết hoàn tác sequence, message, HTTP call hoặc effect ngoài transaction.

### 11.1. Actual metrics của lần chạy gốc

Nếu cần actual rows/time của một query đã chạy, ưu tiên lấy execution statistics từ chính execution đó nếu engine lưu được, thay vì chạy query lần nữa. Không phải DBMS nào cũng lưu đầy đủ metrics mặc định; cần thiết kế observability trước.

### 11.2. Query result cache và materialized view

Đọc kết quả từ result cache/materialized view có thể tránh tính lại, nhưng phải biết snapshot/version và freshness. Kết quả cache cũ không đại diện chính xác cho lần chạy mới nếu dữ liệu đã đổi.

## 12. Observe một operator mà không kích hoạt downstream

Một số engine có operator metrics hoặc debug mode để ghi nhận số hàng vào/ra, thời gian, memory và spill. Đây thường là cách ít xâm lấn hơn việc gọi lại toàn query.

Ví dụ thông tin cần ghi:

| Trường | Mục đích |
|---|---|
| `executionId` | Gắn event với một lần chạy |
| `operatorId` | Xác định node trong plan |
| `inputRows` / `outputRows` | Biết cardinality thực tế |
| `duration` | Đo thời gian operator |
| `bytesRead` / `bytesWritten` | Đo I/O |
| `bufferedItems` | Quan sát queue/backpressure |
| `errorCount` | Biết lỗi ở stage nào |
| `sampledValue` | Ví dụ payload đã được giới hạn/che |

### 12.1. Metrics không cần payload

Để xác định filter loại bỏ bao nhiêu hàng, chỉ cần input count và output count. Không cần log từng record. Dùng metrics aggregate giảm chi phí và rủi ro lộ dữ liệu.

### 12.2. Instrumentation overhead

Đo thời gian bằng clock, tạo span, serialize event và gửi telemetry đều tốn tài nguyên. Hãy đo overhead của instrumentation và có chế độ sampling/disable khi cần. Đừng để metrics queue không giới hạn làm đầy memory.

## 13. Distributed tracing và correlation qua nhiều stage

Trong pipeline phân tán, một giá trị có thể đi qua nhiều service/worker. Trace/span giúp liên kết các bước trong cùng execution mà không cần chạy lại computation.

Một trace có thể ghi:

- Span của source read.
- Span của parse/normalize.
- Span của filter/join/aggregate.
- Span của network exchange.
- Span của sink/write.
- Event khi retry, checkpoint hoặc cancel.

Mỗi span nên có trace ID, parent span ID, execution ID và operator/partition ID phù hợp. Khi debug giá trị trung gian, dùng node ID và sequence để tìm event snapshot tương ứng.

### 13.1. Trace không phải snapshot payload

Trace thường mô tả thời gian, quan hệ và metadata. Nó không tự chứa giá trị mọi phần tử. Nếu cần payload, phải bật snapshot có kiểm soát riêng.

### 13.2. Context propagation

Trace context cần được truyền qua executor thread, scheduler, message header và remote call. Nếu context bị mất ở async boundary, trace bị đứt và người vận hành có thể nhầm một execution thành nhiều lần chạy.

### 13.3. Sampling

Không nhất thiết trace mọi request ở 100%. Head sampling chọn từ đầu; tail sampling có thể giữ trace sau khi biết có lỗi hoặc latency cao. Dù dùng sampling, cần đảm bảo policy không tạo tải đột biến hoặc làm mất toàn bộ trace của một nhóm quan trọng.

## 14. Debugger watch expression và getter có tác dụng phụ

Debugger có thể đánh giá watch expression nhiều lần khi dừng ở breakpoint hoặc khi UI refresh. Những biểu thức sau không an toàn nếu method có tác dụng phụ:

```java
account.loadTransactions()
repository.findAll()
stream.toList()
publisher.block()
```

Chúng có thể truy cập database, tiêu thụ stream hoặc subscribe publisher. Ngay cả getter cũng có thể lazy-load dữ liệu hoặc tính giá trị mới.

### 14.1. Ưu tiên inspect field đã tồn tại

Khi có thể, xem primitive/immutable field hoặc snapshot do chương trình ghi nhận. Tắt auto-evaluate method/toString trong debugger nếu framework có tùy chọn này.

### 14.2. Cẩn thận với ORM lazy loading

Mở collection hoặc gọi `toString()` trên entity có thể kích hoạt query khi persistence context còn mở. Debugger có thể vô tình tạo N+1 query chỉ bằng việc mở object tree. Dùng projection/DTO hoặc công cụ ORM inspection không kích hoạt lazy load.

### 14.3. Không dùng getter để thực hiện command

Getter nên trả dữ liệu đã có hoặc tính toán thuần. Nếu một method có thể I/O, ghi trạng thái hoặc consume stream, đặt tên thể hiện hành động và không để debugger tự động gọi.

## 15. Logging an toàn: ghi giá trị đã có, không gọi producer

Một mẫu nguy hiểm:

```java
logger.debug("result={}", query.execute());
```

Tùy cách logger đánh giá argument, `query.execute()` có thể chạy ngay cả khi debug logging bị tắt, vì Java đánh giá method argument trước khi gọi logger.

Mẫu an toàn hơn:

```java
List<Row> result = query.execute();
logger.debug("resultCount={}", result.size());
```

Query được thực thi đúng tại dòng chủ động; logger chỉ đọc giá trị đã có. Với dữ liệu lớn, log count hoặc sample giới hạn thay vì toàn bộ collection.

### 15.1. Guard logging không thay thế việc tách evaluation

```java
if (logger.isDebugEnabled()) {
    logger.debug("result={}", query.execute());
}
```

Guard ngăn execute khi debug bị tắt, nhưng khi bật debug query vẫn được thực thi trong logging block. Nếu query đã chạy trước đó, hãy log biến result đã có thay vì gọi lại query.

### 15.2. Lazy supplier của logging framework

Một số logging API nhận *logging supplier* để trì hoãn tạo message. Supplier chỉ nên format giá trị đã tính hoặc metadata nhẹ. Đừng đặt một business computation có effect vào supplier chỉ vì nó lazy; logger có thể gọi supplier tùy level/configuration và có thể gọi khác số lần theo implementation.

```java
logger.debug("result={}", (Supplier<String>) () -> format(snapshot));
```

Ở đây `snapshot` đã được materialize trước đó; supplier chỉ định dạng dữ liệu có sẵn. Tránh viết supplier gọi `query.execute()`, `repository.findAll()` hoặc `publisher.block()`.

### 15.3. Bounded logging

Đặt giới hạn số phần tử, độ sâu object, độ dài string và tốc độ log. Tránh serialize toàn bộ object graph hoặc payload vô hạn. Ghi số lượng đã bỏ/truncate để người đọc biết log không đầy đủ.

## 16. Observability có thể làm thay đổi điều đang quan sát

Instrumentation có thể tạo hiệu ứng quan sát:

- Logging làm chậm thread và thay đổi timing race.
- Debugger pause làm timeout hoặc lease hết hạn.
- Snapshot copy sâu làm tăng memory/GC.
- Metrics lock làm tăng contention.
- Subscriber debug làm thay đổi backpressure.
- Query analyze tạo tải mới lên database.
- Serialization gọi getter và lazy loading.

Đây không phải lý do để bỏ observability. Nó là lý do phải đo overhead, chọn điểm instrument phù hợp và ưu tiên ghi nhận trong execution gốc.

### 16.1. Sampling và ring buffer

Với dữ liệu lớn, giữ một ring buffer giới hạn số event gần nhất hoặc sample theo tỷ lệ. Khi phát hiện lỗi, có thể flush buffer gắn với execution ID. Cần bảo vệ memory và tránh giữ object reference lâu.

### 16.2. Low-overhead counters

Nếu chỉ cần biết số phần tử qua operator, dùng counter/aggregated metric thay vì lưu mọi value. Với parallel execution, chọn counter thread-safe và hiểu chi phí contention.

## 17. Quan sát dữ liệu nhạy cảm và kiểm soát quyền

Intermediate value có thể chứa password, token, personal data, payment details hoặc tenant data. Snapshot/log/tracing cần có policy:

- Redact hoặc tokenize field nhạy cảm trước khi ghi.
- Allowlist field được quan sát.
- Giới hạn ai có thể xem snapshot và trace payload.
- Mã hóa dữ liệu lưu tạm và đặt TTL.
- Không đưa payload vào metric label.
- Audit thao tác mở snapshot hoặc tải debug artifact.
- Xóa snapshot theo retention policy.
- Không log secret trong exception hoặc query parameter.

Một công cụ debug có thể chỉ hiển thị `customerId`, `recordSize` và `status`, trong khi ẩn `cardNumber` hoặc access token. Giá trị đã che phải được đánh dấu là redacted, không hiển thị như dữ liệu gốc.

## 18. Quan sát giá trị theo partition và stream vô hạn

Với stream vô hạn, “xem toàn bộ giá trị trung gian” không có nghĩa thực tế. Hãy xác định phạm vi:

- Một execution ID.
- Một partition/key.
- Một time window.
- Một khoảng sequence.
- Một số phần tử đầu/cuối.
- Một mẫu theo tỷ lệ.

Nếu cần inspect stateful operator, có thể snapshot state/checkpoint theo cơ chế của engine thay vì subscribe thêm vào source.

### 18.1. Event time và processing time

Giá trị snapshot cần ghi rõ timestamp là event time hay processing time. Một event có thể đến muộn; snapshot theo thời gian xử lý không nhất thiết phản ánh thứ tự nghiệp vụ.

### 18.2. Watermark và late data

Khi debug windowed stream, ghi watermark và window ID cùng intermediate value. Nếu không, người xem có thể nghĩ event bị mất dù nó đang chờ late-data policy hoặc đã đến sau khi window đóng.

### 18.3. State snapshot khác việc chạy lại stream

Checkpoint/state snapshot ghi lại state và offset theo semantics của engine. Restore từ checkpoint là một quy trình phục hồi có kiểm soát. Subscribe lại từ đầu để “xem state” là replay mới và có thể lặp side effect nếu sink không idempotent.

## 19. Replay có chủ đích và cách phân biệt với quan sát thụ động

Replay có ích khi tái hiện bug, nhưng cần coi đó là một execution mới. Để replay có thể so sánh:

- Cố định input dataset hoặc event log revision.
- Cố định parameter và schema version.
- Cố định clock/seed nếu logic phụ thuộc thời gian hoặc random.
- Ghi engine version và capability profile.
- Cô lập sink hoặc dùng dry-run/test environment.
- Gắn execution ID mới và liên kết với run gốc.
- Ngăn side effect production lặp lại bằng mock, sandbox hoặc idempotency key.

### 19.1. Replay không luôn tái tạo được lỗi

External service state, concurrency, timing, data race và nondeterministic scheduling có thể khác lần đầu. Lưu input và trace giúp tăng khả năng tái hiện nhưng không bảo đảm cùng physical interleaving.

### 19.2. Dry-run phải được định nghĩa rõ

Dry-run có thể bỏ sink write nhưng vẫn đọc dữ liệu, gọi API hoặc tạo resource tạm. Hãy nêu rõ effect nào bị vô hiệu hóa và effect nào vẫn xảy ra. Không gọi dry-run là side-effect-free nếu chưa chứng minh.

## 20. Error diagnostics: gắn lỗi với node và giá trị đã quan sát

Một diagnostic hữu ích có thể gồm:

- Execution ID và specification revision.
- Node/operator ID và source location.
- Input/output type.
- Parameter hoặc value snapshot đã redacted.
- Partition/key/window nếu có.
- Error code và exception chain.
- Trace/span ID.
- Retry attempt và checkpoint offset.

Không cần log toàn bộ payload để giải thích mọi lỗi. Có thể ghi type, size, nullability, range hoặc sample đã kiểm soát.

### 20.1. Không evaluate lại expression để tạo error message

Tránh:

```java
throw new ValidationException("invalid value: " + expression.evaluate(context));
```

nếu `evaluate` có thể chạy lại query hoặc side effect. Hãy giữ giá trị đã được tính tại bước validation:

```java
Object actual = evaluateOnce(expression, context);
if (!isValid(actual)) {
    throw new ValidationException(format(actual));
}
```

Diagnostic dùng chính `actual` của lần tính đang được kiểm tra.

## 21. API quan sát nên làm rõ nó có thể kích hoạt công việc hay không

Thiết kế API/debugger có thể phân biệt các hành động bằng tên và kiểu trả về:

| API/Action | Hành vi kỳ vọng |
|---|---|
| `inspectStructure()` | Đọc AST/metadata đã có, không execute |
| `explain()` | Tạo/đọc plan; ghi rõ có truy cập catalog hay không |
| `snapshot()` | Đọc snapshot đã ghi của execution cụ thể |
| `materialize()` | Chủ động chạy và lưu kết quả |
| `replay()` | Chủ động tạo execution mới từ input đã chọn |
| `subscribe()` | Bắt đầu/đăng ký nhận signal theo semantics publisher |
| `collect()` | Tiêu thụ nguồn và tạo kết quả theo API |

UI có thể yêu cầu xác nhận trước các thao tác `materialize`, `replay` hoặc `subscribe` nếu chúng có thể tạo I/O hay side effect. Cảnh báo cần mô tả rõ thao tác sẽ chạy gì, không chỉ nói “refresh”.

## 22. Kiểm thử để chứng minh observation không chạy lại computation

Test cần kiểm tra cả giá trị quan sát và số lần thực thi.

| Test | Cách kiểm tra |
|---|---|
| Inspect AST | Execution counter vẫn bằng 0 |
| Read snapshot | Producer invocation count không tăng |
| Logging | Query/remote call count không tăng do format message |
| Debug watch | Getter/lazy-load invocation không tăng ngoài dự kiến |
| Tap operator | Mỗi signal được quan sát trong cùng subscription, không tạo subscription mới |
| Java Stream | Source chỉ được consume một lần; snapshot đọc lại không consume stream |
| Cold publisher | Không có subscription thứ hai do debugger/metrics |
| Materialization | Producer chạy đúng một lần, nhiều lần inspect đọc cùng stored result |
| Replay | Execution ID mới và side effect được sandbox/kiểm soát |
| Snapshot mutability | Giá trị ghi nhận không đổi khi object nguồn bị mutate sau đó |
| Sampling/buffer | Giới hạn memory và số event được giữ |
| Redaction | Secret không xuất hiện trong log/snapshot/trace |

### 22.1. Dùng spy hoặc fake producer

Tạo producer tăng counter mỗi lần được gọi. Gọi inspect, format, snapshot lookup và UI refresh; xác minh counter không tăng. Sau đó gọi execute có chủ đích và xác minh counter tăng đúng một lần.

### 22.2. Test side effect, không chỉ invocation count

Một method có thể được gọi một lần nhưng phát hai message hoặc tạo nhiều query bên trong. Test nên đếm effect thực tế ở boundary: database statement, outbound request, message publish hoặc file open.

### 22.3. Test concurrency và observer chậm

Với stream song song hoặc reactive, mô phỏng observer chậm và cancellation. Xác minh tap không làm queue không giới hạn, không block event loop và không làm thay đổi số phần tử business xử lý.

## 23. Những anti-pattern thường gặp

- Gọi `execute()` trong `toString()` hoặc log argument.
- Subscribe thêm một lần chỉ để xem dữ liệu.
- Gọi terminal operation lần hai trên Java Stream.
- Dùng `peek` làm business side effect bắt buộc.
- Cho debugger tự động gọi getter có lazy loading.
- Gọi `block()` trong watch expression để xem publisher.
- Chạy `EXPLAIN ANALYZE` mà không biết nó thực thi statement.
- Log toàn bộ object graph hoặc stream vô hạn.
- Lưu reference mutable thay vì snapshot.
- Dùng cache như thể đó là snapshot của execution hiện tại.
- Không gắn snapshot với execution ID/revision.
- Replay trên production sink và lặp side effect.
- Ghi payload nhạy cảm vào trace/metrics.
- Để instrumentation queue không giới hạn hoặc block thread chính.

## 24. Checklist quan sát giá trị trung gian an toàn

1. Đối tượng cần xem là specification, execution event hay materialized value?
2. API inspect có thực thi query, subscribe, consume hoặc gọi remote service không?
3. Debugger/watch expression có thể gọi method, getter hoặc `toString()` không?
4. Stream/publisher là one-shot, cold hay hot; thêm subscriber có tạo execution mới không?
5. Có thể đọc AST/logical/physical plan thay vì chạy query không?
6. Giá trị đã được tính có thể ghi snapshot ngay tại node hiện hữu không?
7. Snapshot có execution ID, node ID, revision và completeness metadata không?
8. Object có mutable; cần deep copy hoặc immutable representation không?
9. Có nên materialize toàn bộ, sample, truncate hay dùng ring buffer?
10. Memoization/cache key có chứa mọi dependency, tenant và authorization context không?
11. Tap/peek có quan sát signal hiện tại mà không subscribe thêm không?
12. `peek` hoặc logging hook có được contract bảo đảm chạy cho mọi phần tử không?
13. SQL `EXPLAIN` hay `EXPLAIN ANALYZE` đang được dùng; lệnh có thực thi side effect không?
14. Trace context có được truyền qua async/distributed boundary không?
15. Instrumentation overhead, sampling và queue limit đã được đo chưa?
16. Snapshot/log/trace có redaction, access control, encryption và TTL không?
17. Replay có execution ID mới, input revision cố định và sink an toàn không?
18. Test có chứng minh inspect/log/snapshot lookup không làm tăng producer invocation hoặc side effect không?

Quan sát giá trị trung gian an toàn nghĩa là đọc cấu trúc đã có, ghi nhận giá trị ngay trong lần thực thi vốn có hoặc đọc snapshot đã lưu. Debugger, logger và tap không nên tự gọi lại producer, subscribe thêm hay tiêu thụ nguồn lần nữa. Với lazy computation, hãy phân biệt rõ inspect, execute, materialize và replay; với stream, hiểu lifecycle và one-shot behavior; với SQL, phân biệt plan estimate với actual execution. Gắn dữ liệu quan sát với execution ID, giới hạn payload, đo instrumentation overhead và kiểm thử số lần gọi sẽ giúp chẩn đoán chính xác mà không vô tình làm hệ thống chạy thêm công việc hoặc phát sinh side effect trùng lặp.
