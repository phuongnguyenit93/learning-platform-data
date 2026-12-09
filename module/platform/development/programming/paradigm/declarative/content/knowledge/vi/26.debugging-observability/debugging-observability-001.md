# Đọc thông báo lỗi theo giai đoạn phân tích, lập kế hoạch hoặc thực thi

Một đặc tả khai báo có thể trông ngắn gọn nhưng đi qua nhiều giai đoạn trước khi tạo ra kết quả. Engine phải đọc cú pháp, phân giải tên và kiểu, kiểm tra ràng buộc, xây dựng kế hoạch logic, chọn kế hoạch vật lý rồi mới thực thi trên dữ liệu và tài nguyên thực tế. Lỗi có thể xuất hiện ở bất kỳ giai đoạn nào; cùng một dòng đặc tả đôi khi chỉ là nơi biểu hiện của một nguyên nhân nằm ở schema, optimizer, connector hoặc runtime.

Muốn gỡ lỗi hiệu quả, trước tiên hãy xác định **lỗi phát sinh ở giai đoạn nào**, sau đó đọc code, vị trí, đối tượng liên quan và nguyên nhân gốc. Lỗi phân tích thường yêu cầu sửa đặc tả hoặc schema; lỗi lập kế hoạch thường liên quan khả năng thực thi, metadata hoặc lựa chọn operator; lỗi runtime thường cần xem dữ liệu thực tế, tài nguyên, quyền, kết nối và trạng thái hệ thống.

Bài học này xây dựng cách đọc diagnostics theo vòng đời của một chương trình khai báo, dùng ví dụ SQL, DSL và Java Stream để minh họa, đồng thời chỉ ra cách kết hợp thông báo lỗi với execution plan, log, metric và trace.

## 1. Nhìn lỗi theo vòng đời của đặc tả

Một pipeline khai báo thường đi qua chuỗi bước sau:

```mermaid
flowchart TD
    A[Source text / configuration] --> B[Lexing and parsing]
    B --> C[Name, type and semantic analysis]
    C --> D[Logical plan construction]
    D --> E[Optimization and physical planning]
    E --> F[Runtime execution]
    F --> G[Output / side effects]
```

Có thể nhóm thành ba giai đoạn lớn:

1. **Phân tích (analysis):** kiểm tra cú pháp, tên, kiểu, schema và semantics của đặc tả.
2. **Lập kế hoạch (planning):** chuyển đặc tả thành logical plan, tối ưu và chọn physical plan/operator phù hợp.
3. **Thực thi (execution):** đọc dữ liệu, chạy operator, gọi connector, cấp phát tài nguyên và ghi kết quả.

Việc phân loại giúp thu hẹp vùng tìm kiếm. Nếu parser báo thiếu dấu `}`, không cần bắt đầu bằng cách tăng memory. Nếu planner báo không có operator phù hợp, sửa dữ liệu đầu vào có thể không giải quyết được. Nếu query đã chạy và lỗi khi đọc record thứ 50.000, nguyên nhân có thể là một giá trị dữ liệu cụ thể hoặc lỗi I/O.

### 1.1. Giai đoạn báo lỗi không phải lúc nào cũng là nơi có nguyên nhân gốc

Một lỗi type analysis có thể do schema nguồn khai báo sai. Một lỗi planner có thể do connector không công bố capability cần thiết. Một lỗi runtime có thể bắt nguồn từ cấu hình hợp lệ về cú pháp nhưng sai quyền hoặc sai endpoint.

Vì vậy, hãy phân biệt:

- **Failure phase:** giai đoạn engine phát hiện và báo lỗi.
- **Root cause:** điều kiện thực sự khiến thao tác thất bại.
- **Failure location:** vị trí trong source, plan hoặc runtime context nơi lỗi được quan sát.

Ba khái niệm có thể trùng nhau, nhưng không nên mặc định chúng luôn giống nhau.

## 2. Đọc cấu trúc của một diagnostic

Một thông báo lỗi tốt thường có một số thành phần:

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| Phase/category | Lỗi thuộc parse, analysis, planning hay execution? |
| Error code | Có mã ổn định để tra tài liệu hoặc tìm trong log không? |
| Severity | Error, warning hay thông tin? |
| Primary location | File, dòng, cột hoặc biểu thức nào cần xem? |
| Object/context | Bảng, field, function, operator, partition hay task nào liên quan? |
| Message | Điều gì không đáp ứng hợp đồng? |
| Cause/related info | Kiểu thực tế, giá trị, dependency hoặc lỗi gốc nào liên quan? |
| Suggested action | Nên sửa source, schema, plan, cấu hình hay môi trường? |
| Correlation/trace ID | Có thể nối diagnostic với log và trace nào? |

Ví dụ:

```text
orders.dsl:8:14: error[DSL-ANALYSIS-021]: Không tìm thấy trường `custmer_id`.
  8 | group by custmer_id
    |              ^^^^^^^^^^
  context: source `orders`, schema version `17`
  note: Trường gần nhất là `customer_id`.
  help: Kiểm tra tên trường trong schema của nguồn `orders`.
```

Thông báo cho biết phase, code, vị trí, tên field, schema context và hướng kiểm tra. Đây là thông tin có thể hành động hơn một câu chung chung như `Invalid query`.

### 2.1. Error code quan trọng hơn việc nhớ nguyên văn câu chữ

Message có thể được dịch, thay đổi cách diễn đạt hoặc định dạng theo CLI/IDE/API. Error code ổn định giúp tra cứu tài liệu, tìm issue, nhóm log và viết test.

Khi gỡ lỗi, hãy lưu cả code lẫn message. Đừng chỉ tìm một câu tiếng Anh trên mạng vì cùng câu có thể được nhiều phiên bản engine dùng cho nguyên nhân khác nhau.

### 2.2. Primary location và related location

Primary location thường là nơi người dùng có thể sửa trực tiếp. Related location có thể chỉ nơi khai báo schema, function, biến hoặc cấu hình được tham chiếu.

Ví dụ, lỗi tham chiếu cột có thể trỏ vào biểu thức `customer_region`, đồng thời cung cấp vị trí schema nơi các cột hợp lệ được khai báo. Nếu lỗi do hai khai báo trùng tên, primary location có thể là khai báo thứ hai và related location là khai báo đầu tiên.

### 2.3. Đọc cause chain có thứ tự

Một exception có thể bọc lỗi khác:

```text
QueryExecutionException
  caused by ConnectorException
    caused by SocketTimeoutException
```

Lớp ngoài cho biết thao tác tổng thể thất bại; lớp trong thường gần nguyên nhân kỹ thuật hơn. Tuy vậy, exception sâu nhất không phải lúc nào cũng là nguyên nhân gốc có ý nghĩa nghiệp vụ. Hãy đọc toàn bộ cause chain, message, context và thời điểm phát sinh.

## 3. Lỗi ở giai đoạn phân tích (analysis)

Analysis xác định đặc tả có hợp lệ theo grammar, symbol, type và semantics hay không. Nhiều engine thực hiện các bước này trước khi truy cập dữ liệu thật.

Các nhóm lỗi phổ biến:

- Lexical: ký tự hoặc literal không hợp lệ.
- Syntax: token không khớp grammar.
- Name resolution: không tìm thấy bảng, cột, biến hoặc function.
- Type checking: kiểu đầu vào/đầu ra không tương thích.
- Semantic validation: vi phạm ràng buộc miền hoặc cấu hình.
- Authorization analysis: danh tính hiện tại không có quyền theo chính sách kiểm tra sớm.

### 3.1. Lỗi lexical và syntax

Ví dụ DSL:

```text
pipeline sales {
    source "orders.csv"
    where amount >
}
```

Parser cần một biểu thức sau `>` nhưng gặp `}`. Diagnostic nên chỉ ra token mong đợi và vị trí parser không thể tiếp tục:

```text
error[DSL-PARSE-003]: Thiếu biểu thức sau toán tử `>`.
  expected: expression
  found: `}` at line 3, column 24
```

Hãy kiểm tra token ngay trước vị trí báo lỗi. Parser đôi khi phát hiện vấn đề ở token kế tiếp, dù lỗi thực tế là một dấu phẩy hoặc dấu ngoặc bị thiếu trước đó.

### 3.2. Lỗi name resolution

Ví dụ SQL:

```sql
SELECT customer_id, total_amount
FROM orders;
```

Nếu bảng `orders` không có cột `total_amount`, engine có thể báo:

```text
ERROR: column "total_amount" does not exist
```

Các bước kiểm tra:

1. Xác nhận đúng database, schema và bảng đang được tham chiếu.
2. Kiểm tra tên cột và quy tắc chữ hoa/chữ thường.
3. Xác nhận schema version hoặc view definition.
4. Kiểm tra alias: cột có thể thuộc alias khác hoặc chỉ tồn tại trong một scope khác.
5. Nếu dùng dynamic schema, xác nhận metadata đã được refresh.

Đừng thêm cột vào bảng chỉ vì message báo thiếu tên. Có thể query đang dùng nhầm schema hoặc alias.

### 3.3. Lỗi type checking

Ví dụ:

```sql
SELECT amount + 'free' FROM orders;
```

Nếu `amount` là Decimal và `'free'` là String, phép cộng có thể bị từ chối. Hãy đọc cả kiểu thực tế và kiểu mong đợi, sau đó xác định conversion nào được phép.

Không nên ép kiểu tùy tiện chỉ để query qua analysis. Một cast có thể làm mất dữ liệu, tạo null hoặc chuyển lỗi từ analysis sang runtime.

### 3.4. Lỗi semantic validation

Đặc tả có thể đúng grammar và type nhưng vẫn vi phạm điều kiện miền:

```yaml
retry:
  max-attempts: 0
```

Nếu hợp đồng yêu cầu số lần thử ít nhất là 1, đây là lỗi giá trị cấu hình. Hãy tìm giới hạn được tài liệu hóa và xác nhận cấu hình có bị override bởi environment hoặc profile khác không.

### 3.5. Schema mismatch

Một lỗi analysis có thể xuất hiện vì schema registry hoặc catalog không khớp dữ liệu thực tế. Ví dụ DSL tham chiếu `event_time: Timestamp` nhưng catalog ghi `event_time: String`.

Hãy so sánh:

- Schema được engine nhìn thấy.
- Schema thực tế tại nguồn.
- Schema version hoặc registry subject.
- Quy tắc inference và conversion.
- Cache metadata và thời điểm refresh.

Nếu schema thay đổi sau khi pipeline được compile, lỗi có thể chỉ xuất hiện khi lập kế hoạch lại hoặc khi thực thi. Ghi nhận schema version giúp thu hẹp nguyên nhân.

## 4. Lỗi ở giai đoạn lập kế hoạch (planning)

Sau analysis, engine thường tạo logical plan rồi tối ưu và chọn physical plan. Lỗi planning xảy ra khi engine không thể tạo kế hoạch thực thi hợp lệ hoặc một bước tối ưu không đáp ứng điều kiện.

Các nguyên nhân thường gặp:

- Không có operator hoặc strategy phù hợp.
- Connector không hỗ trợ phép toán được yêu cầu.
- Thiếu metadata, statistics hoặc partition information cần thiết.
- Tham số planner hoặc resource limit không hợp lệ.
- Một rewrite không thể áp dụng do semantics hoặc capability.
- Không thể tìm được execution path đáp ứng constraint.

### 4.1. Phân biệt logical plan và physical plan

Logical plan mô tả phép toán và quan hệ dữ liệu. Physical plan chọn cách thực hiện cụ thể như table scan, index scan, hash join, sort merge join hoặc remote scan.

Ví dụ logical plan:

```text
Aggregate by customer_id
        |
Filter status = 'PAID'
        |
Scan orders
```

Physical plan có thể dùng index scan và hash aggregate. Nếu database không có index, điều đó thường không làm query invalid; optimizer có thể chọn table scan. Nhưng nếu connector không triển khai một operator bắt buộc, planner có thể báo không có execution strategy phù hợp.

### 4.2. Đọc thông báo không có physical operator

Ví dụ:

```text
PlanningException: no execution strategy for operation `MERGE` on source `legacy_csv`
```

Đừng vội thay đổi cú pháp `MERGE`. Hãy kiểm tra:

1. Connector `legacy_csv` có hỗ trợ operation này không?
2. Phiên bản connector đang chạy có hỗ trợ không?
3. Operation có yêu cầu transaction, key hoặc capability chưa được cấu hình không?
4. Có thể thực hiện operation ở engine layer thay vì pushdown không?
5. Có alternative plan an toàn được hỗ trợ không?

Thông báo “no strategy” thường là vấn đề capability/planner, không nhất thiết là lỗi dữ liệu.

### 4.3. Đọc estimated cardinality và statistics

Optimizer dùng statistics để ước lượng số dòng, độ rộng record, selectivity và chi phí. Nếu estimate sai nhiều, plan có thể không phù hợp dù vẫn hợp lệ.

Ví dụ:

| Operator | Estimated rows | Actual rows |
| --- | ---: | ---: |
| Scan orders | 1.000.000 | 980.000 |
| Filter status = PAID | 12.000 | 410.000 |
| Join customers | 14.000 | 495.000 |

Estimate filter thấp hơn thực tế nhiều lần có thể khiến planner chọn nested loop hoặc cấp memory không phù hợp. Hãy xem thống kê đã cũ, histogram, data skew, correlation giữa cột hoặc parameter sensitivity.

### 4.4. Cost estimate không phải runtime guarantee

Cost là ước lượng nội bộ để so sánh các kế hoạch. Không nên đọc `cost=1200` như 1.200 ms trừ khi engine định nghĩa rõ đơn vị như vậy.

Hãy xem tài liệu engine để hiểu cost units, estimated rows, startup cost và total cost. Actual plan mới cho biết thời gian, số dòng và tài nguyên đã quan sát.

### 4.5. Rewrite bị từ chối không nhất thiết là lỗi

Optimizer có thể không áp dụng predicate pushdown hoặc join reordering vì không chứng minh được semantics tương thích. Việc giữ logical plan và chọn một cách thực thi khác có thể là hành vi đúng.

Nếu plan chậm, hãy kiểm tra lý do rewrite không được áp dụng, nhưng không ép bật một rewrite khi connector, null semantics hoặc side effect chưa đáp ứng điều kiện.

## 5. Lỗi ở giai đoạn thực thi (execution)

Execution bắt đầu khi engine thực sự chạy operator, đọc dữ liệu, gọi connector, xử lý record và ghi output. Đặc tả có thể vượt qua analysis và planning nhưng vẫn lỗi khi gặp dữ liệu hoặc điều kiện môi trường thực tế.

Nhóm lỗi thường gặp:

- Data conversion hoặc validation failure.
- File, table hoặc object không tồn tại.
- Permission denied hoặc credential hết hạn.
- Network timeout, connection reset hoặc service unavailable.
- Out of memory, disk full, spill failure hoặc quota exceeded.
- Task/worker failure, executor lost hoặc checkpoint failure.
- Deadlock, lock timeout hoặc transaction conflict.
- Sink write failure hoặc commit failure.

### 5.1. Lỗi dữ liệu xuất hiện khi chạy

Ví dụ:

```sql
SELECT CAST(raw_amount AS DECIMAL(12, 2))
FROM imported_orders;
```

Analysis có thể chấp nhận cú pháp và kiểu kết quả, nhưng một record chứa `raw_amount = 'unknown'` làm cast thất bại khi đọc record đó.

Hãy tìm:

- Partition, file hoặc record gây lỗi.
- Giá trị đầu vào sau khi đã được redaction phù hợp.
- Kiểu dữ liệu nguồn và kiểu đích.
- Chính sách cast: fail, return null, quarantine hay skip.
- Số lượng record đã xử lý trước lỗi.

Nếu engine hỗ trợ safe cast, có thể dùng nó khi semantics nghiệp vụ cho phép. Không nên đổi mọi lỗi thành null vì có thể che giấu dữ liệu hỏng.

### 5.2. Lỗi connector và I/O

Một query có thể lập kế hoạch thành công nhưng runtime không đọc được file do:

- Đường dẫn resolve khác dự kiến.
- File bị di chuyển hoặc chưa được publish.
- Service account không có quyền.
- Token hoặc credential hết hạn.
- Network/DNS/TLS lỗi.
- Remote endpoint bị giới hạn rate hoặc không khả dụng.

Đọc cause chain và connector context. Phân biệt lỗi cấu hình đường dẫn với lỗi kết nối tạm thời; hai trường hợp cần cách sửa khác nhau.

### 5.3. Lỗi tài nguyên

`OutOfMemoryError`, `MemoryLimitExceeded`, `Disk quota exceeded` hoặc spill failure cho biết tài nguyên đã vượt giới hạn hoặc không thể sử dụng thêm.

Hãy xem:

- Operator nào đang giữ nhiều state hoặc buffer.
- Peak memory, allocation rate và GC.
- Số partition và kích thước partition lớn nhất.
- Có data skew hoặc join build side quá lớn không.
- Spill có được bật và thư mục tạm còn dung lượng không.
- Concurrency có làm nhiều query tranh chấp cùng tài nguyên không.

Tăng heap hoặc memory limit có thể là một phần giải pháp, nhưng trước đó cần xác định liệu plan có tạo dữ liệu trung gian không cần thiết hay không.

### 5.4. Lỗi ghi output và commit

Nếu execution xử lý xong dữ liệu nhưng sink lỗi khi commit, cần biết output có thể đã ghi một phần hay chưa.

Các câu hỏi quan trọng:

- Sink có transaction/atomic commit không?
- Có thể retry mà không tạo duplicate không?
- Checkpoint/offset đã được commit ở thời điểm nào?
- Có temporary output hoặc file staging cần cleanup không?
- Có thể chạy lại toàn bộ job an toàn không?

Không nên tự động retry một thao tác ghi nếu chưa hiểu idempotency và partial commit semantics.

## 6. Cùng một vấn đề có thể biểu hiện ở nhiều phase

Một trường hợp phổ biến là schema không nhất quán:

1. Parser đọc được `event_time`.
2. Analysis dùng catalog cũ và nghĩ trường có kiểu Timestamp.
3. Planner tạo projection và window operator hợp lệ.
4. Runtime đọc record mới, trong đó `event_time` là chuỗi sai định dạng.
5. Cast thất bại khi xử lý một partition.

Failure phase là execution, nhưng root cause là schema drift hoặc dữ liệu không tuân thủ contract. Nếu chỉ sửa retry hoặc tăng timeout, lỗi vẫn lặp lại.

Một ví dụ khác là thiếu capability connector:

- Analysis chấp nhận cú pháp `MERGE`.
- Planner không tìm được strategy cho connector hiện tại.
- Execution chưa bắt đầu.

Đây là planning failure; tìm record lỗi hoặc đọc stack trace runtime sẽ không giúp nhiều.

## 7. Cách đọc execution plan để định vị lỗi và chậm

Execution plan là bản đồ các operator mà engine dự kiến hoặc đã chạy. Khi có lỗi runtime hoặc hiệu năng kém, plan giúp xác định phần nào đang hoạt động.

Một số thông tin cần xem:

- Operator tree và quan hệ cha/con.
- Estimated rows và actual rows.
- Số lần loop hoặc invocation.
- Rows/bytes vào và ra.
- Join strategy, sort, aggregate và exchange/shuffle.
- Actual time, wait time và blocking behavior.
- Memory peak, spill, disk I/O và network transfer.
- Partition/task bị lỗi.

### 7.1. SQL EXPLAIN

`EXPLAIN` thường hiển thị kế hoạch ước lượng mà chưa thực thi query. Ví dụ:

```sql
EXPLAIN
SELECT customer_id, SUM(amount)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

Dùng nó để hiểu scan, filter, join và aggregate mà optimizer dự kiến chọn. Cú pháp và mức chi tiết tùy database.

### 7.2. SQL EXPLAIN ANALYZE

`EXPLAIN ANALYZE` hoặc cơ chế tương đương thường chạy query và thu thập số liệu thực tế. Nó giúp so estimated rows với actual rows và tìm operator gây chi phí.

Lưu ý: câu lệnh này có thể thực sự thực thi thao tác. Với DML, function có side effect hoặc truy vấn nặng, hãy dùng môi trường an toàn và hiểu transaction semantics trước khi chạy.

### 7.3. Đọc plan từ trên xuống và từ dưới lên

Đọc từ root để hiểu kết quả cuối và các stage; đọc từ leaf để xem nguồn dữ liệu và lượng record ban đầu. Với mỗi node, hỏi:

- Nó nhận bao nhiêu dòng?
- Nó phát ra bao nhiêu dòng?
- Nó tốn bao nhiêu thời gian/tài nguyên?
- Có chênh lệch estimate/actual bất thường không?
- Node có spill, retry hoặc wait không?

Node có thời gian lớn nhất chưa chắc là nguyên nhân gốc; nó có thể đang chờ node con hoặc bị ảnh hưởng bởi operator trước đó.

## 8. Đọc stack trace Java và lỗi trong Java Stream

Java Stream thường lazy: các intermediate operation như `map` và `filter` chỉ mô tả pipeline; terminal operation như `collect`, `toList`, `count` hoặc `reduce` mới kích hoạt xử lý.

Ví dụ:

```java
Stream<Integer> parsed = rawValues.stream()
    .map(Integer::parseInt);

List<Integer> values = parsed.toList();
```

Nếu một chuỗi không chuyển được sang số, exception có thể xuất hiện ở dòng `toList()`, dù biểu thức gây lỗi nằm trong lambda `map`.

Khi đọc stack trace:

1. Đọc exception type và message đầu tiên.
2. Xem `Caused by` nếu exception được bọc.
3. Tìm frame đầu tiên thuộc code ứng dụng.
4. Kiểm tra lambda/method reference nào đang chạy.
5. Xác định terminal operation kích hoạt pipeline.
6. Tìm input record gây lỗi, nếu có thể tái hiện an toàn.

Ví dụ:

```text
NumberFormatException: For input string: "unknown"
  at Integer.parseInt(...)
  at OrderMapper.lambda$parseAmounts$0(OrderMapper.java:42)
  at java.util.stream.ReferencePipeline$3$1.accept(...)
  at java.util.stream.ReferencePipeline.toList(...)
  at OrderMapper.parseAmounts(OrderMapper.java:45)
```

Frame `OrderMapper.java:42` là nơi mapper gọi parse; `toList()` kích hoạt pipeline ở dòng 45. Đừng kết luận rằng `toList()` làm sai dữ liệu chỉ vì nó xuất hiện ở frame cuối phía ứng dụng.

### 8.1. Parallel Stream làm stack trace khó đọc hơn

Với `parallelStream()`, exception có thể xuất hiện từ worker thread hoặc được bọc trong exception khác. Thứ tự xử lý không cố định, và record đầu tiên gây lỗi có thể thay đổi giữa các lần chạy.

Khi điều tra, hãy thử tái hiện bằng sequential stream nếu phép tính thuần và việc đổi mode không làm thay đổi semantics liên quan. Nếu lỗi chỉ xảy ra khi chạy song song, kiểm tra shared mutable state, thread safety, race condition và combiner/collector contract.

### 8.2. Lambda không nên che mất ngữ cảnh

Nếu exception chỉ ghi `Invalid value`, hãy bổ sung context an toàn như record ID, field name, source partition hoặc correlation ID. Không log toàn bộ record nếu chứa dữ liệu nhạy cảm.

## 9. Đọc lỗi trong DSL và cấu hình desired state

DSL và cấu hình khai báo thường có nhiều lớp kiểm tra:

- Parse file và schema cấu hình.
- Resolve resource hoặc extension ID.
- Validate kiểu, range và quan hệ giữa trường.
- Build plan hoặc dependency graph.
- Reconcile desired state với observed state.
- Gọi API hoặc thực thi action.

Ví dụ cấu hình desired state:

```yaml
service:
  replicas: 3
  image: registry.example/app:v2
```

Thông báo lỗi có thể phát sinh ở các thời điểm khác nhau:

| Giai đoạn | Ví dụ lỗi | Hướng kiểm tra |
| --- | --- | --- |
| Parse | YAML indentation hoặc kiểu scalar sai | Vị trí dòng/cột, cú pháp YAML. |
| Analysis/validation | `replicas` phải là số nguyên dương | Schema và constraint. |
| Planning | Không tìm được resource dependency hoặc provider | Registry, plugin, capability và version. |
| Execution/reconcile | API server từ chối request hoặc image pull thất bại | Quyền, endpoint, image, quota và trạng thái thực tế. |

### 9.1. Desired state khác với observed state

Trong hệ thống reconcile, cấu hình mong muốn có thể hợp lệ nhưng hệ thống thực tế không đạt được trạng thái đó do quota, quyền, dependency hoặc tài nguyên thiếu.

Hãy phân biệt:

- **Desired state:** trạng thái được khai báo.
- **Observed state:** trạng thái hệ thống đang có.
- **Reconciliation result:** kết quả lần thử đưa observed state gần desired state.

Thông báo `3 replicas desired, 2 available` không nhất thiết là lỗi parse hoặc planner. Nó cho biết controller chưa hội tụ. Cần xem event, condition, retry count và nguyên nhân của resource chưa sẵn sàng.

### 9.2. Reconcile loop có thể lặp lại

Một controller có thể thử lại định kỳ. Nếu lỗi là transient, retry có thể thành công; nếu lỗi là cấu hình sai hoặc thiếu quyền, retry liên tục chỉ tạo noise.

Hãy xem retry/backoff, last transition time, condition reason và event history để biết lỗi có đang tiến triển hay lặp vô hạn.

## 10. Phân biệt lỗi deterministic, transient và systemic

Phân loại này giúp quyết định có retry hay không.

| Loại | Đặc điểm | Ví dụ | Cách xử lý thường gặp |
| --- | --- | --- | --- |
| Deterministic/input | Cùng input và điều kiện thường thất bại lại | Syntax, type, cast dữ liệu sai | Sửa source/schema/data; retry không giúp. |
| Transient | Có thể tự hết sau một khoảng | Timeout mạng ngắn, throttling tạm thời | Retry có backoff, giới hạn và idempotency. |
| Systemic/capacity | Nhiều request hoặc task cùng bị ảnh hưởng | Disk full, pool cạn, quota hết | Khắc phục dependency/tài nguyên; tránh retry storm. |
| Permission/configuration | Thiếu quyền hoặc cấu hình sai | Access denied, endpoint sai | Sửa policy/credential/config; retry chỉ sau khi sửa. |
| Data-dependent | Chỉ lỗi với một số record/partition | Parse một giá trị bất thường | Cô lập record, quarantine hoặc sửa dữ liệu. |

Một timeout không tự động là transient. Nếu endpoint sai hoặc service đã ngừng, retry vô hạn không giải quyết vấn đề. Tương tự, `OutOfMemoryError` có thể cần giảm tải hoặc sửa plan chứ không phải retry ngay.

## 11. Quy trình điều tra lỗi theo từng bước

Khi nhận một diagnostic, có thể làm theo trình tự sau:

1. **Ghi nhận sự kiện:** thời điểm, request/job ID, engine version và môi trường.
2. **Xác định phase:** analysis, planning hay execution.
3. **Đọc code và location:** tìm source range hoặc operator/task cụ thể.
4. **Đọc toàn bộ cause chain:** xác định exception gốc và lỗi bọc bên ngoài.
5. **Thu context:** schema version, connector, parameter, partition, user/service identity.
6. **Tái hiện tối thiểu:** giảm query hoặc fixture để giữ lại lỗi.
7. **Đối chiếu hợp đồng:** grammar, type, capability, resource limit và side effect.
8. **Chọn biện pháp:** sửa source, schema, plan, config, data hoặc môi trường.
9. **Xác minh:** chạy lại cùng input và kiểm tra kết quả/side effect.
10. **Ghi nhận:** thêm regression test hoặc tài liệu nếu lỗi có thể tái xuất hiện.

Không nên thay nhiều tham số cùng lúc. Nếu đồng thời đổi schema, index, timeout và parallelism, rất khó biết yếu tố nào thực sự giải quyết vấn đề.

## 12. Dùng log, metric và trace để bổ sung cho error message

Error message thường chỉ là một lát cắt. Observability giúp nối sự kiện đó với quá trình chạy.

### 12.1. Logs

Log nên ghi sự kiện có ngữ cảnh:

- Timestamp và severity.
- Error code/category.
- Job/query/request ID.
- Operator, task, partition hoặc connector.
- Retry attempt và failure cause.
- Engine/connector version.
- Correlation hoặc trace ID.

Log không nên ghi password, token hoặc toàn bộ payload nhạy cảm. Hãy dùng identifier, field name và giá trị đã redaction khi cần.

### 12.2. Metrics

Metric cho biết lỗi là cá biệt hay diện rộng:

- Số lỗi theo phase và error code.
- Query/job failure rate.
- Retry count và retry exhaustion.
- Task restart, executor loss.
- Queue depth và backpressure.
- CPU, memory, GC, spill, disk và network.
- Connector latency và connection pool wait.
- Reconciliation success/failure và time-to-converge.

Đếm lỗi theo code thường hữu ích hơn đếm tất cả exception thành một nhóm `failure`.

### 12.3. Distributed tracing

Trace có thể nối request từ API đến planner, worker, connector và sink. Span cho thấy thời gian nằm ở bước nào, dependency nào chậm và lỗi truyền qua service ra sao.

Khi điều tra, dùng trace ID từ diagnostic/log để mở đúng trace. Không suy luận rằng span dài nhất là root cause nếu nó chỉ đang chờ một dependency ở span con.

### 12.4. Correlation ID phải xuyên suốt

Một query có thể tạo nhiều task ở nhiều worker. Nếu mỗi worker log ID riêng mà không có query/job ID chung, rất khó gom sự kiện. Hãy duy trì correlation ID từ lúc nhận đặc tả tới lúc ghi output.

## 13. Những anti-pattern khi đọc lỗi

| Anti-pattern | Vì sao không hiệu quả | Cách tốt hơn |
| --- | --- | --- |
| Chỉ đọc dòng message đầu tiên | Bỏ qua cause chain và context | Đọc code, location, notes và toàn bộ nguyên nhân bọc. |
| Mặc định mọi lỗi là runtime | Có thể sửa nhầm tài nguyên | Phân loại phase trước. |
| Thấy planner lỗi thì thêm index ngay | Index không giải quyết thiếu operator/capability | Đọc plan và planner message. |
| Thấy cast lỗi thì đổi tất cả thành null | Che dữ liệu hỏng | Xác định record, policy và yêu cầu nghiệp vụ. |
| Retry mọi exception | Tạo retry storm với lỗi deterministic | Phân loại transient/input/systemic. |
| Tăng timeout để chữa mọi query chậm | Che cardinality hoặc plan sai | Đọc actual plan, queue và profile. |
| Chỉ xem log của một worker | Bỏ mất bối cảnh phân tán | Dùng job ID, trace ID và partition context. |
| Chỉ xem stack trace sâu nhất | Có thể bỏ qua nguyên nhân nghiệp vụ | Đọc cả lớp bọc và context. |
| Log toàn bộ payload | Rủi ro lộ dữ liệu | Redact và chỉ giữ dữ liệu tối thiểu. |
| Sửa nhiều yếu tố cùng lúc | Không xác định được nguyên nhân | Thay đổi có kiểm soát và đo lại. |

## 14. Ví dụ xuyên suốt: query tổng hợp đơn hàng thất bại

Query:

```sql
SELECT c.region, SUM(CAST(o.raw_amount AS DECIMAL(12, 2))) AS revenue
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE o.status = 'PAID'
GROUP BY c.region;
```

Giả sử query chạy qua analysis và planning nhưng lỗi khi thực thi:

```text
QueryExecutionException: stage 4 failed
  caused by DataConversionException:
  cannot cast value "unknown" to DECIMAL(12,2)
  source: orders/partition-17/record-8841
```

Phân tích:

1. **Phase:** execution, vì operator đang xử lý record thực tế.
2. **Operator:** cast trong projection/aggregate input.
3. **Root cause khả dĩ:** dữ liệu `raw_amount` không tuân thủ schema/contract.
4. **Context:** partition 17, record 8841.
5. **Không phải nguyên nhân trực tiếp:** join strategy hoặc thiếu index, trừ khi có bằng chứng riêng.

Hướng xử lý:

- Xác nhận record có hợp lệ theo quy tắc nguồn không.
- Nếu `unknown` là dữ liệu hợp lệ biểu thị thiếu số tiền, mô hình hóa trạng thái đó rõ ràng.
- Nếu là dữ liệu hỏng, quarantine hoặc sửa upstream.
- Nếu nghiệp vụ cho phép bỏ record, ghi nhận số lượng và audit; không âm thầm bỏ.
- Thêm test cho conversion và dữ liệu biên.
- Chạy lại trên fixture nhỏ để xác nhận output và số record bị xử lý.

Nếu query thay vào đó báo `column c.region does not exist`, đó là analysis/name-resolution issue. Nếu planner báo connector không hỗ trợ aggregate pushdown, đó là planning/capability issue. Cùng một query có thể tạo các lỗi khác nhau tùy môi trường và giai đoạn.

## 15. Khi nào nên retry, rollback hoặc dừng?

Quyết định phụ thuộc loại lỗi và trạng thái side effect.

| Tình huống | Hành động thường phù hợp |
| --- | --- |
| Parse/type/semantic error | Dừng; sửa đặc tả hoặc schema. |
| Unsupported operator/capability | Chọn execution path được hỗ trợ hoặc thay đổi thiết kế. |
| Temporary network timeout trước khi side effect | Retry có backoff và giới hạn. |
| Sink timeout sau khi gửi commit | Kiểm tra trạng thái commit/idempotency trước khi retry. |
| Partial file output | Xác định staging/atomic rename/cleanup; tránh ghi chồng tùy tiện. |
| Data record lỗi | Quarantine, fail hoặc xử lý theo policy đã công bố. |
| Resource exhaustion | Giảm concurrency, sửa plan, tăng tài nguyên có căn cứ hoặc chia nhỏ workload. |
| Permission denied | Sửa quyền hoặc identity; retry chỉ sau khi policy thay đổi. |

Không nên rollback hoặc retry theo phản xạ nếu chưa biết transaction boundary. Một thao tác ngoài database có thể đã thành công dù client nhận timeout.

## 16. Kiểm thử và phòng ngừa lỗi tái diễn

Sau khi tìm được root cause, hãy chuyển phát hiện thành kiểm thử phù hợp:

- Parse error: test grammar và source range.
- Name/type error: test schema, scope và type contract.
- Planning error: test connector capability và logical-to-physical planning.
- Runtime data error: test record biên, null, conversion và malformed input.
- Resource failure: test giới hạn, skew và concurrency trên môi trường kiểm soát.
- Retry/commit failure: test idempotency, partial commit và recovery.
- Reconciliation failure: test desired/observed state, retry/backoff và condition.

### 16.1. Minimal reproduction

Một reproduction tốt gồm:

- Đặc tả tối thiểu vẫn tạo lỗi.
- Schema và cấu hình liên quan.
- Fixture dữ liệu nhỏ hoặc record đã redaction.
- Engine/connector version.
- Expected behavior và actual diagnostic.

Không cần đính kèm toàn bộ dữ liệu production nếu một vài record tổng hợp đã tái hiện được lỗi.

### 16.2. Regression test

Khi sửa bug, giữ lại fixture để xác nhận lỗi không quay lại. Với lỗi planner, lưu logical plan, điều kiện metadata và plan mong đợi ở mức abstraction phù hợp. Tránh test phụ thuộc quá mức vào format text của execution plan nếu format đó không phải API ổn định.

### 16.3. Kiểm thử observability

Xác nhận error code, phase, correlation ID và metric được phát khi lỗi xảy ra. Một lỗi đã được sửa nhưng không thể quan sát trong production vẫn có thể gây khó khăn khi gặp lại.

## 17. Checklist đọc một thông báo lỗi

Khi gặp một lỗi mới, hãy trả lời các câu hỏi sau:

1. Error code và phase là gì?
2. Engine đã dừng ở analysis, planning hay execution?
3. Primary location trỏ tới source, schema, plan hay task?
4. Đối tượng cụ thể nào thất bại: field, function, operator, connector, partition hay sink?
5. Cause chain có lỗi gốc nào?
6. Lỗi deterministic, transient, data-dependent hay systemic?
7. Có schema/config/version nào không khớp?
8. Có execution plan, actual metrics hoặc trace để đối chiếu không?
9. Đã có side effect hoặc partial commit chưa?
10. Có thể tạo minimal reproduction và regression test không?

## 18. Liên hệ với lập trình khai báo

Trong lập trình khai báo, người viết mô tả kết quả hoặc trạng thái mong muốn; engine đảm nhiệm phân tích, lập kế hoạch và thực thi. Vì nhiều bước nằm bên trong engine, một thông báo lỗi cần cung cấp đủ ngữ cảnh để người dùng hiểu phần nào của hợp đồng đã bị vi phạm.

Phân loại lỗi theo phase giúp nối ba góc nhìn:

- **Đặc tả:** grammar, schema, type, constraint và cấu hình có hợp lệ không?
- **Kế hoạch:** engine có execution strategy phù hợp và plan có hợp lý không?
- **Vận hành:** dữ liệu, dependency, quyền và tài nguyên có cho phép thực thi không?

Logs, metrics, traces và execution plans bổ sung bằng chứng cho diagnostic. Khi error code, phase và correlation ID được giữ xuyên suốt, người vận hành có thể truy từ thông báo ban đầu tới operator, worker và dependency thực sự gây lỗi.

## Kết luận

Đọc lỗi theo giai đoạn phân tích, lập kế hoạch hoặc thực thi giúp xác định đúng vùng cần điều tra. Lỗi analysis thường liên quan cú pháp, tên, kiểu, schema hoặc constraint; lỗi planning liên quan logical/physical plan, statistics và connector capability; lỗi execution liên quan dữ liệu thực tế, I/O, quyền, tài nguyên, worker và sink.

Hãy đọc error code, source location, context và toàn bộ cause chain; phân biệt failure phase với root cause; dùng execution plan, logs, metrics và traces để xác minh; phân loại lỗi trước khi retry; sau đó tạo minimal reproduction và regression test. Cách làm này giảm việc sửa mò và giữ được tính đúng đắn của đặc tả khai báo trong cả môi trường phát triển lẫn production.
