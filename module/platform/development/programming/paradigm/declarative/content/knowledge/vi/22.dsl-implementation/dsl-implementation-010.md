# Tách bộ tối ưu hóa khỏi bộ thực thi và lớp tích hợp

Một DSL thường bắt đầu từ nhu cầu mô tả quy tắc, truy vấn, workflow hoặc trạng thái mong muốn. Khi DSL được đưa vào hệ thống thực tế, nó cần nhiều thành phần để biến mô tả thành hành vi: parser đọc cú pháp, bộ kiểm tra xác nhận tên và kiểu, bộ tối ưu hóa cải thiện kế hoạch, bộ thực thi chạy kế hoạch đó, còn lớp tích hợp kết nối database, API, file hoặc message broker.

Nếu gom tất cả vào một lớp, bộ tối ưu hóa có thể vô tình gọi database, executor có thể tự phân tích cú pháp, connector có thể thay đổi semantics của biểu thức, và lỗi từ một tầng khó được định vị. Khi các trách nhiệm được tách rõ, mỗi phần có hợp đồng nhỏ, có thể kiểm thử độc lập và thay thế mà không làm thay đổi ý nghĩa của DSL.

Bài học này tập trung vào ranh giới giữa ba thành phần thường bị trộn lẫn:

- **Optimizer:** biến đổi mô hình kế hoạch để giảm chi phí nhưng phải giữ nguyên semantics.
- **Executor:** thực thi kế hoạch đã chọn và quản lý vòng đời của một lần chạy.
- **Integration layer:** cung cấp khả năng truy cập nguồn dữ liệu, dịch vụ và hệ thống bên ngoài.

Để hiểu ranh giới đó, cần nhìn toàn bộ pipeline từ source DSL tới kết quả.

## 1. Pipeline triển khai DSL

Một kiến trúc điển hình có thể được tổ chức như sau:

~~~mermaid
flowchart TD
    A[DSL source] --> B[Parser]
    B --> C[AST]
    C --> D[Name resolution and type checking]
    D --> E[Logical IR]
    E --> F[Logical optimizer]
    F --> G[Physical planner]
    G --> H[Physical plan]
    H --> I[Executor]
    I --> J[Operator runtime]
    J --> K[Integration adapters]
    K --> L[Database / API / Files / Broker]
    J --> M[Result / Metrics / Trace]
~~~

Các giai đoạn có mục đích khác nhau:

1. Parser biến source thành cấu trúc cú pháp.
2. Resolver và type checker xác định tên, kiểu và tính hợp lệ của biểu thức.
3. Logical IR biểu diễn ý nghĩa của yêu cầu độc lập với backend.
4. Logical optimizer áp dụng các phép biến đổi bảo toàn semantics.
5. Physical planner chọn thuật toán và operator cụ thể dựa trên khả năng, thống kê và chi phí.
6. Executor chạy physical plan, điều phối dữ liệu, tài nguyên, cancellation và lỗi.
7. Integration adapters thực hiện I/O qua các giao thức được xác định.

Không phải hệ thống nào cũng cần một physical planner riêng. Một DSL nhỏ có thể tối ưu logical plan rồi diễn giải trực tiếp. Nhưng dù triển khai đơn giản, các trách nhiệm và hợp đồng vẫn nên được phân biệt.

### Vì sao cần nhiều biểu diễn?

AST phản ánh cách người dùng viết DSL. Logical IR phản ánh ý nghĩa sau khi tên và kiểu đã được giải quyết. Physical plan phản ánh cách hệ thống sẽ thực hiện ý nghĩa đó.

Ví dụ một query:

~~~sql
SELECT customer_id, SUM(total)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

AST có thể lưu các node SELECT, FROM, WHERE và GROUP BY theo cấu trúc cú pháp. Logical IR có thể biểu diễn Scan(orders), Filter(status = PAID), rồi Aggregate(group by customer_id, sum(total)). Physical plan có thể chọn index scan, hash aggregate hoặc sort aggregate.

Nếu optimizer làm việc trực tiếp trên text hoặc AST, nó phải hiểu chi tiết cú pháp. Nếu executor nhận AST, nó có thể phải tự giải quyết tên, kiểu và chọn chiến lược. Logical IR và physical plan tạo ra ranh giới rõ hơn.

## 2. Trách nhiệm của optimizer

Optimizer nhận một kế hoạch logic hợp lệ và tạo ra kế hoạch khác có chi phí dự kiến thấp hơn hoặc có đặc tính vận hành tốt hơn, trong khi kết quả quan sát được vẫn tuân theo semantics của DSL.

Một optimizer thường:

- Viết lại biểu thức theo quy tắc tương đương.
- Đẩy filter gần nguồn dữ liệu hơn khi an toàn.
- Loại bỏ phép chiếu hoặc tính toán không cần thiết.
- Chọn thứ tự join.
- Gộp các phép biến đổi có thể kết hợp.
- Loại bỏ node dư thừa.
- Chuẩn bị các phương án logic hợp lệ; trong kiến trúc tách lớp, physical planner chọn operator cụ thể dựa trên thống kê và capability.

Optimizer không nên:

- Tự mở connection tới database.
- Gửi request HTTP để lấy dữ liệu thật.
- Ghi file hoặc cập nhật trạng thái bên ngoài.
- Giữ session hoặc credential của người dùng.
- Tự quản lý thread, retry hoặc cancellation của lần chạy.
- Thay đổi kết quả chỉ vì một kế hoạch có vẻ nhanh hơn.

Optimizer có thể dùng metadata, catalog, statistics hoặc connector capability đã được cung cấp qua interface. Nó không cần trực tiếp thực hiện I/O để có thông tin lập kế hoạch.

### Optimizer là phép biến đổi mô hình

Một cách nhìn hữu ích:

~~~text
optimizedPlan = optimize(logicalPlan, planningContext)
~~~

Đầu vào là mô hình bất biến và context đã xác định. Đầu ra là một mô hình mới. Với cùng plan, context và phiên bản optimizer, kết quả nên xác định nếu hệ thống yêu cầu reproducible planning.

Optimizer không nên âm thầm sửa object plan đang được chia sẻ giữa các request. Dùng immutable node hoặc copy-on-write giúp tránh race condition và làm cache plan an toàn hơn.

### Logical optimization và physical planning

Hai hoạt động này có liên quan nhưng khác nhau:

- **Logical optimization** biến đổi biểu thức hoặc quan hệ ở mức ý nghĩa, ví dụ đẩy filter qua projection khi điều kiện hợp lệ.
- **Physical planning** chọn cách thực hiện, ví dụ hash join hay nested-loop join, index scan hay full scan, streaming aggregate hay sort aggregate.

Một số engine kết hợp hai bước trong cost-based optimizer. Dù vậy, phân biệt chúng giúp xác định quy tắc nào bảo toàn logic và quy tắc nào phụ thuộc vào đặc tính backend.

## 3. Trách nhiệm của executor

Executor nhận physical plan đã được xác thực và thực hiện nó. Executor chịu trách nhiệm cho vòng đời một lần chạy:

- Tạo execution context.
- Cấp phát và giải phóng tài nguyên.
- Lập lịch operator và task.
- Truyền dữ liệu giữa các operator.
- Quản lý buffer và backpressure.
- Thực hiện cancellation và timeout.
- Xử lý lỗi runtime.
- Thu thập metrics, trace và profile.
- Đóng cursor, stream, transaction hoặc handle khi kết thúc.

Executor không nên tự viết lại query theo các heuristic riêng mà không thông qua optimizer/planner. Nếu executor phát hiện cần chọn một operator khác do runtime condition, đó nên là một cơ chế adaptive execution có hợp đồng rõ và được quan sát.

### Executor không đồng nghĩa với connector

Executor điều phối một plan. Connector biết cách giao tiếp với một hệ thống cụ thể. Ví dụ:

- Executor chạy Scan operator.
- Scan operator gọi interface DataSource.
- Adapter PostgreSQL tạo SQL và đọc ResultSet.
- Adapter REST gọi endpoint và chuyển response thành record.

Executor không nên chứa các nhánh if-else theo từng database hoặc từng API. Khi đó mỗi backend mới lại buộc sửa lõi thực thi.

### Execution context

Mỗi lần chạy nên có context riêng:

~~~java
public record ExecutionContext(
    String requestId,
    Instant deadline,
    CancellationToken cancellation,
    Map<String, Object> parameters,
    ExecutionLimits limits
) {}
~~~

Context có thể mang deadline, cancellation, tham số đã bind, tenant đã xác thực, giới hạn bộ nhớ và trace context. Không nên dùng biến global mutable để lưu thông tin theo request vì các lần chạy song song sẽ ghi đè lẫn nhau.

Credential hoặc secret cần được cung cấp qua một credential provider có quyền hạn và vòng đời rõ ràng. Không ghi secret vào logical plan, physical plan, explain output hoặc log.

## 4. Trách nhiệm của lớp tích hợp

Integration layer là ranh giới giữa mô hình nội bộ và hệ thống bên ngoài. Nó chuyển yêu cầu đã chuẩn hóa thành lời gọi cụ thể và chuyển dữ liệu trả về thành dạng mà executor hiểu.

Các thành phần thường gặp:

- Database adapters.
- HTTP/API clients.
- File readers và writers.
- Message broker clients.
- Object storage adapters.
- Catalog và metadata providers.
- Secret/credential providers.
- Transaction hoặc session adapters.

Lớp tích hợp chịu trách nhiệm chi tiết giao thức, connection pool, serialization, authentication, timeout, retry theo hợp đồng và mapping lỗi. Nó không nên tự thay đổi ý nghĩa của DSL.

### Port và adapter

Có thể dùng Ports and Adapters (Hexagonal Architecture):

~~~mermaid
flowchart LR
    A[DSL compiler and planner] --> P[Ports]
    E[Executor] --> P
    P --> D[Database adapter]
    P --> H[HTTP adapter]
    P --> F[File adapter]
    P --> Q[Queue adapter]
    D --> X[(Database)]
    H --> Y[Remote service]
    F --> Z[File storage]
    Q --> W[Message broker]
~~~

Core định nghĩa interface theo nhu cầu của domain. Adapter triển khai interface bằng công nghệ cụ thể. Core không phụ thuộc trực tiếp vào driver PostgreSQL, SDK cloud hay HTTP library.

### Ví dụ port cho data source

~~~java
public interface DataSource {
    SourceSchema schema(SourceHandle source);

    ScanResult scan(
        ScanRequest request,
        ExecutionContext context
    );

    SourceCapabilities capabilities(SourceHandle source);
}
~~~

Đây là interface khái niệm; hệ thống thật có thể dùng cursor/iterator, reactive stream hoặc asynchronous publisher. Điều quan trọng là request, result, capability và lifecycle được định nghĩa rõ.

Một adapter PostgreSQL có thể triển khai port này bằng JDBC. Một adapter REST có thể gọi API và ánh xạ JSON thành record. Executor chỉ biết DataSource, không cần biết implementation nào đang được dùng.

## 5. Hợp đồng giữa các tầng

Tách lớp chỉ có ý nghĩa khi các lớp thống nhất hợp đồng dữ liệu và lỗi.

| Tầng | Nhận | Trả | Không chịu trách nhiệm |
|---|---|---|---|
| Parser | DSL source | AST và diagnostics cú pháp | Query execution |
| Resolver/type checker | AST, catalog, type environment | Typed AST hoặc logical IR | I/O nghiệp vụ |
| Logical optimizer | Logical IR, rule set | Logical IR đã viết lại | Mở connection |
| Physical planner | Logical IR, statistics, capabilities | Physical plan | Chạy operator |
| Executor | Physical plan, execution context | Result, metrics, runtime errors | Parse DSL |
| Adapter | Request theo port, context | Data/response hoặc integration error | Đổi semantics |

### Typed IR

IR nên lưu thông tin đủ để các tầng sau không phải đoán:

- Node kind.
- Data type.
- Nullability.
- Resolved field/source identity.
- Expression semantics.
- Source location để tạo diagnostics.
- Provenance hoặc lineage nếu cần.

Ví dụ:

~~~java
public sealed interface LogicalNode
    permits ScanNode, FilterNode, ProjectNode, AggregateNode {}

public record FilterNode(
    LogicalNode input,
    TypedExpression predicate
) implements LogicalNode {}

public record ScanNode(
    SourceHandle source,
    List<ResolvedField> fields
) implements LogicalNode {}
~~~

Các node nên bất biến. Optimizer tạo node mới thay vì sửa input đang được chia sẻ.

### Plan và execution request là hai thứ khác nhau

Plan mô tả cách xử lý dữ liệu. Execution request cung cấp tham số và context của một lần chạy. Không nhúng thông tin nhạy cảm hoặc giá trị thay đổi theo request vào plan cache.

Ví dụ plan có predicate status = parameter(:status). Execution request bind :status thành PAID. Nếu thay giá trị parameter làm thay đổi cardinality hoặc plan choice, engine có thể cần parameter-sensitive planning; chính sách đó phải rõ.

## 6. Tối ưu hóa phải bảo toàn semantics

Một optimizer chỉ được áp dụng rewrite nếu có cơ sở cho thấy biểu thức mới tương đương theo semantics của DSL.

### Ví dụ filter pushdown

Logical plan ban đầu:

~~~text
Project(customer_id, total)
  Filter(status = "PAID")
    Scan(orders)
~~~

Có thể biểu diễn lại thành:

~~~text
Project(customer_id, total)
  Scan(orders, pushedFilter = status = "PAID")
~~~

Nếu nguồn dữ liệu có thể lọc đúng theo cùng semantics, ít record hơn sẽ được truyền về executor. Điều này có thể giảm network, memory và CPU.

### Điều kiện để pushdown an toàn

Phải xác nhận:

- Connector hỗ trợ toán tử và kiểu dữ liệu tương ứng.
- Quy tắc NULL/unknown giống nhau.
- Collation và case sensitivity tương thích.
- Timezone, precision và rounding tương thích.
- Cast và overflow semantics giống nhau.
- Function được dùng có cùng ý nghĩa.
- Predicate không có side effect hoặc volatility làm thay đổi kết quả.

Ví dụ chuỗi so sánh không phân biệt hoa thường ở một database có thể khác với phép so sánh trong runtime Java. Đẩy predicate xuống nguồn mà không xét collation có thể làm mất hoặc thêm record.

### Projection pushdown

Nếu query chỉ cần hai cột, connector có thể chỉ đọc hai cột đó thay vì toàn bộ row. Nhưng cần giữ lại các cột phục vụ filter, join, sort, partition và security policy, kể cả khi chúng không xuất hiện trong kết quả cuối.

### Join reordering

Với phép join quan hệ thuần, một số thứ tự join có thể tương đương và có chi phí khác nhau. Nhưng outer join, lateral join, window operation, volatile function hoặc giới hạn hàng có thể làm phép đổi thứ tự không còn an toàn.

Optimizer cần biết loại join, null semantics, cardinality và các ràng buộc trước khi đổi thứ tự.

## 7. Rule-based và cost-based optimizer

### Rule-based optimization

Rule-based optimizer áp dụng tập rewrite có điều kiện:

- Constant folding.
- Predicate simplification.
- Filter pushdown.
- Projection pruning.
- Elimination of redundant operators.
- Combining compatible projections.

Ví dụ:

~~~text
Filter(true, input)  -> input
Filter(x > 10 AND x > 5, input) -> Filter(x > 10, input)
Project(a, Project(a, input)) -> Project(a, input)
~~~

Các rewrite chỉ hợp lệ khi semantics của biểu thức và kiểu dữ liệu được giữ nguyên. Không được coi phép rút gọn Boolean cổ điển là đúng nếu DSL có unknown/null semantics khác.

### Điều phối rewrite và điều kiện dừng

Một optimizer thường có nhiều rule tương tác. Rewrite A có thể tạo ra mẫu mà rewrite B nhận ra; B lại có thể tạo điều kiện để A áp dụng lần nữa. Vì vậy, không nên chạy rule trong một vòng lặp không giới hạn.

Các chiến lược thường dùng:

- Chia optimizer thành phase, ví dụ normalization, predicate rewrite, projection pruning và join optimization.
- Chỉ chạy rule trên node kind mà rule hỗ trợ.
- Dùng fixed-point iteration với giới hạn số vòng và dừng khi plan fingerprint không đổi.
- Theo dõi số lần áp dụng rule và phát hiện chu kỳ rewrite.
- Đặt budget thời gian hoặc số node cho planning trên query lớn.

Thứ tự rule có thể ảnh hưởng tốc độ hội tụ và hình dạng plan. Nếu thứ tự không thuộc semantics, nó vẫn cần ổn định để dễ tái lập và so sánh plan. Nếu optimizer không hội tụ trong budget, hệ thống cần trả plan hợp lệ gần nhất hoặc báo lỗi planning theo policy đã định, không treo request vô hạn.

### Cost-based optimization

Cost-based optimizer ước lượng chi phí của các phương án và chọn phương án có cost phù hợp:

~~~text
cost(plan) =
  cpuCost
  + ioCost
  + networkCost
  + memoryCost
  + startupLatency
~~~

Đây là mô hình khái niệm. Engine thực tế có thể dùng công thức, trọng số và ràng buộc khác nhau.

Optimizer có thể cần:

- Row count/cardinality estimates.
- Distinct value counts.
- Data size và average row width.
- Index/partition metadata.
- Network throughput và latency.
- Memory budget.
- Connector capabilities.
- Runtime statistics từ lần chạy trước.

Statistics sai có thể dẫn đến plan chậm. Cần cho phép xem estimate và actual để chẩn đoán.

### Không để cost model thay đổi semantics

Cost model chỉ chọn trong tập plan đã được chứng minh hợp lệ. Một phương án rẻ hơn nhưng trả kết quả khác không phải là optimization hợp lệ.

## 8. Connector capabilities và pushdown contract

Mỗi connector có khả năng khác nhau. Một database có thể hỗ trợ filter, projection, aggregation và limit pushdown; một REST API có thể chỉ hỗ trợ filter theo một số field; file CSV có thể chỉ hỗ trợ projection ở runtime.

Có thể mô tả capability:

~~~java
public record SourceCapabilities(
    Set<ExpressionOperator> filterOperators,
    boolean projectionPushdown,
    boolean aggregationPushdown,
    boolean limitPushdown,
    Set<DataType> supportedTypes
) {}
~~~

Optimizer dùng capability đã được adapter công bố để quyết định có thể push operation nào. Capability không chỉ là boolean; trong hệ thống phức tạp có thể cần mô tả giới hạn theo type, function, collation, isolation hoặc transaction.

### Pushdown là đề nghị có xác nhận

Một giao diện có thể trả về phần đã push và phần còn lại:

~~~java
public record PushdownResult(
    SourceScan acceptedScan,
    List<LogicalExpression> residualPredicates
) {}
~~~

Connector xác nhận phần nó thực hiện được. Executor vẫn áp dụng residual predicate trong runtime. Không được bỏ predicate chỉ vì connector đã nhận request; cần biết rõ connector cam kết thực hiện chính xác phần nào.

### Capability có thể phụ thuộc nguồn cụ thể

Hai table trên cùng một database engine có thể khác capability do view, quyền truy cập hoặc data type. Capability nên gắn với source/handle cụ thể hoặc một metadata snapshot, không nên giả định toàn bộ connector có cùng đặc tính.

## 9. Tách planning context khỏi execution context

Optimizer cần metadata để lập kế hoạch. Executor cần dữ liệu runtime để thực thi. Hai context có thể chia sẻ một số thông tin nhưng không nên trộn.

| Planning context | Execution context |
|---|---|
| Schema/catalog snapshot | Bound parameters |
| Statistics và cardinality | Deadline và cancellation |
| Connector capabilities | Connection/session handles |
| Cost model configuration | Memory/CPU quotas |
| Optimizer rule version | Trace/request identity |
| Target backend constraints | Authenticated tenant/principal |

Planning context nên có version hoặc fingerprint. Nếu schema, statistics hay capability thay đổi, cached plan có thể không còn phù hợp.

Execution context tồn tại cho một lần chạy và phải được dọn khi hoàn tất. Không cache connection hoặc tenant context bên trong plan dùng chung.

## 10. Side effects và tính thuần của optimizer

Optimizer dễ kiểm thử nhất khi nó là thành phần thuần: cùng input plan và context tạo cùng output plan, không gọi dịch vụ bên ngoài và không thay đổi trạng thái toàn cục.

Lợi ích:

- Có thể chạy nhiều lần mà không tạo tác dụng phụ.
- Dễ kiểm tra equivalence và idempotence của rewrite.
- Dễ cache kết quả planning.
- Không phụ thuộc network availability.
- Có thể chạy song song trên các plan độc lập.

### Không thực thi function nghiệp vụ trong optimizer

Giả sử DSL có function lookupCustomerRisk(customerId). Nếu optimizer gọi function này để ước lượng predicate, nó đã biến planning thành runtime evaluation. Kết quả có thể thay đổi giữa lúc plan và lúc execute, đồng thời tạo network side effect.

Thay vào đó:

- Phân loại function theo semantics: immutable, stable hoặc volatile.
- Chỉ constant-fold function được chứng minh thuần và có đủ input.
- Để runtime operator thực thi function cần dữ liệu runtime.
- Đưa statistics vào planning context dưới dạng snapshot có thời hạn.

Tên phân loại volatility tùy engine; điều quan trọng là contract phải nói function có thể phụ thuộc thời gian, trạng thái ngoài hoặc side effect hay không.

### Executor được phép có side effect

Executor và adapter thực hiện I/O là điều bình thường. Nhưng side effect cần nằm trong operator/adapter có contract rõ, được quản lý transaction, retry và idempotency phù hợp.

Không nên cache một lần thực thi publish/deploy như thể nó chỉ là phép biến đổi file thuần. Plan có thể cache; kết quả thực thi có side effect cần chính sách riêng.

## 11. Transaction, retry và cancellation

Optimizer không nên quyết định retry một thao tác đã ghi dữ liệu. Retry là chính sách runtime gắn với semantics của operator và connector.

### Retry phải xét idempotency

- Đọc dữ liệu thường có thể retry nếu snapshot semantics cho phép.
- Ghi dữ liệu cần idempotency key hoặc transaction để tránh ghi lặp.
- Gửi message có thể cần producer transaction hoặc deduplication.
- Gọi API có side effect cần biết timeout xảy ra trước hay sau khi server áp dụng thao tác.

### Transaction boundary

Transaction có thể do executor quản lý hoặc do connector/session adapter cung cấp. Cần xác định transaction bao phủ operator nào, khi nào commit/rollback và cách xử lý lỗi giữa các nguồn khác nhau.

Không thể giả định một transaction ACID duy nhất bao phủ đồng thời database, HTTP service và message broker. Với workflow nhiều hệ thống, có thể cần saga, outbox hoặc compensation.

### Cancellation và timeout

Cancellation cần truyền từ execution context tới operator và adapter. Adapter phải dừng query, đóng stream hoặc hủy request nếu protocol hỗ trợ. Executor phải bảo đảm cleanup cả khi lỗi hoặc timeout.

Optimizer không nên giữ resource runtime nên không tham gia đóng connection hoặc hủy request.

## 12. Error model xuyên suốt pipeline

Mỗi tầng cần phân biệt lỗi thuộc trách nhiệm của mình:

| Lỗi | Tầng phát hiện | Ví dụ |
|---|---|---|
| Syntax error | Parser | Thiếu dấu ngoặc |
| Name resolution error | Resolver | Field hoặc function không tồn tại |
| Type error | Type checker | Cộng duration với currency |
| Invalid rewrite | Optimizer validation/test | Rewrite vi phạm rule semantics |
| No feasible plan | Physical planner | Không có operator đáp ứng constraint |
| Runtime error | Executor/operator | Hết bộ nhớ, operator thất bại |
| Integration error | Adapter | Database timeout, HTTP 503 |

Lỗi nên mang error code ổn định, message dễ hiểu, source location nếu có, tầng phát sinh và thông tin correlation. Không đưa credential, token hoặc dữ liệu nhạy cảm vào diagnostics.

Optimizer không nên biến lỗi connector thành một plan giả. Nếu connector capability không đủ, planner có thể chọn phương án xử lý ở runtime hoặc báo không hỗ trợ, tùy hợp đồng.

## 13. Explain plan và khả năng quan sát

Một DSL engine cần giải thích vì sao nó chọn một kế hoạch.

### Explain

Explain có thể hiển thị:

- Logical plan trước tối ưu.
- Các rewrite đã áp dụng.
- Logical plan sau tối ưu.
- Physical operators được chọn.
- Connector pushdown đã được chấp nhận.
- Residual filters còn chạy trong executor.
- Cost estimate và statistics snapshot.

Ví dụ:

~~~text
PhysicalPlan
  HashAggregate(groupBy=customer_id)
    PostgreSQLScan(
      table=orders,
      pushedFilter=status = 'PAID',
      columns=[customer_id, total]
    )
~~~

### Explain Analyze

Explain Analyze có thể chạy thật và bổ sung actual rows, elapsed time, memory, bytes read, network transfer và operator timings. Vì nó thực thi query, cần quyền và cảnh báo phù hợp; không nên nhầm nó với explain tĩnh.

### Metrics theo tầng

Đo riêng:

- Parse/resolve/type-check latency.
- Optimization time và số rewrite.
- Planning time.
- Queue wait và scheduling time.
- Operator CPU/memory.
- Connector latency và retry count.
- Rows/bytes đọc và truyền.
- Cancellation và timeout.

Nếu chỉ đo tổng thời gian, khó biết bottleneck nằm ở optimizer, executor hay hệ thống bên ngoài.

## 14. Kiểm thử từng lớp độc lập

### Optimizer tests

Optimizer nên có unit tests cho từng rewrite:

- Input plan trước biến đổi.
- Output plan mong đợi.
- Điều kiện áp dụng.
- Điều kiện phải từ chối.
- Kiểm tra semantics tương đương.

Có thể dùng property-based tests để sinh biểu thức và kiểm tra:

- Evaluate trước và sau rewrite cho kết quả tương đương trên tập input hợp lệ.
- Rewrite không làm thay đổi null semantics.
- Rewrite giữ nguyên kiểu và nullability.
- Rewrite idempotent khi được thiết kế như vậy.
- Không tạo vòng lặp rewrite vô hạn.

Với query engine, có thể chạy differential tests trên dữ liệu fixture bằng interpreter tham chiếu đơn giản và engine tối ưu.

### Planner tests

Kiểm tra planner:

- Chọn operator được connector hỗ trợ.
- Không chọn operator vi phạm type hoặc ordering constraints.
- Cost estimate phản ánh statistics.
- Plan có thể giải thích được.
- Fallback rõ khi không có capability.

### Executor tests

Dùng fake operator/source để kiểm tra:

- Dữ liệu được truyền đúng giữa operator.
- Backpressure không làm mất hoặc nhân đôi record.
- Cancellation dừng các operator.
- Resource được đóng khi thành công và thất bại.
- Deadline được truyền xuống adapter.
- Runtime errors được ánh xạ đúng.

### Adapter contract tests

Mỗi adapter nên chạy chung một bộ contract tests:

- Schema mapping chính xác.
- NULL và type conversion đúng.
- Timeout/cancellation hoạt động.
- Pagination/streaming không mất record.
- Transaction semantics được giữ.
- Capability công bố khớp hành vi thật.
- Lỗi hệ thống bên ngoài được ánh xạ ổn định.

### End-to-end tests

Cuối cùng, chạy DSL source thực qua parser, optimizer, planner, executor và adapter để xác minh toàn pipeline. End-to-end tests không thay thế unit/contract tests vì lỗi sẽ khó định vị hơn.

## 15. Ví dụ tích hợp: query DSL với hai nguồn dữ liệu

Giả sử một query đọc đơn hàng từ PostgreSQL và dữ liệu vùng từ REST service. DSL mô tả:

~~~text
query "paid-orders-by-region"
  from postgres.orders
  join rest.customer-regions
    on orders.customer_id == customer-regions.customer_id
  where orders.status == "PAID"
  group by customer-regions.region
  select region, count(orders.id)
~~~

Pipeline có thể hoạt động:

1. Parser tạo AST.
2. Resolver tìm hai source và kiểm tra field.
3. Type checker xác nhận join key cùng kiểu.
4. Logical IR mô tả Scan, Join, Filter, Aggregate và Project.
5. Optimizer đẩy filter status xuống PostgreSQL nếu semantics phù hợp.
6. Planner chọn PostgreSQL scan và REST adapter scan, sau đó chọn join strategy.
7. Executor đọc stream từ hai nguồn, thực hiện join và aggregate.
8. Adapter xử lý connection, HTTP pagination, timeout và mapping.

### Không thể push mọi phép join xuống một nguồn

PostgreSQL không thể tự join với REST service nếu connector không cung cấp cơ chế federation. Planner có thể chọn:

- Đọc tập dữ liệu nhỏ từ REST rồi broadcast vào join.
- Đọc hai nguồn và hash join trong executor.
- Dùng cache/snapshot của region data nếu semantics cho phép.

Optimizer cần statistics và capability để chọn phương án. Executor thực hiện plan đã chọn; adapter lo giao thức cụ thể.

### Kiểm tra semantics trước khi tối ưu

Nếu REST source trả dữ liệu thay đổi trong lúc query chạy, cần xác định snapshot consistency. Nếu PostgreSQL scan chạy trong transaction còn REST call không có snapshot chung, kết quả có thể phản ánh hai thời điểm khác nhau.

Đây là vấn đề semantics và consistency của tích hợp. Không thể giải quyết bằng cách đổi thứ tự operator đơn thuần.

## 16. Cache ở đúng tầng

Có nhiều loại cache với semantics khác nhau:

| Cache | Nội dung | Điều kiện invalidation |
|---|---|---|
| Parse cache | AST theo source/version | Source hoặc grammar version đổi |
| Logical plan cache | Typed logical IR | Source, schema, catalog hoặc parameter shape đổi |
| Optimized plan cache | Plan đã rewrite | Optimizer rules/version hoặc planning context đổi |
| Physical plan cache | Operator plan | Statistics, capability, backend hoặc cost model đổi |
| Result cache | Dữ liệu kết quả | Data freshness, authorization và parameter thay đổi |
| Connector metadata cache | Schema/capabilities | Source metadata hoặc quyền thay đổi |

Không cache execution context hoặc credential trong plan. Result cache phải xét tenant, authorization và data freshness; không thể chỉ key theo query text.

Một plan cache key có thể cần:

- Canonical query/IR fingerprint.
- Schema/catalog version.
- Bound parameter types hoặc shape.
- Optimizer/planner version.
- Connector capability fingerprint.
- Relevant statistics version.
- Backend/session constraints.

Cache key thiếu thông tin có thể tái sử dụng plan sai; cache key quá rộng làm giảm hit rate.

## 17. Mở rộng optimizer và connector an toàn

### Optimizer rule plugin

Nếu cho phép đăng ký rule:

- Rule phải khai báo node kind có thể xử lý.
- Rule cần điều kiện trước và sau.
- Có thứ tự hoặc phase rõ.
- Có giới hạn số vòng lặp.
- Có test semantics.
- Không được thực hiện I/O tùy ý.

Một rule plugin không nên có quyền sửa executor state hoặc truy cập credential.

### Connector plugin

Connector mới cần triển khai port đã công bố và khai báo:

- Supported source types.
- Schema and type mapping.
- Predicate/function support.
- Projection/aggregation/limit pushdown.
- Transaction/isolation behavior.
- Streaming/pagination behavior.
- Timeout, retry và cancellation.
- Authentication và secret handling.

Không cho optimizer suy luận capability chỉ từ tên connector. Capability phải được khai báo và kiểm chứng bằng contract tests.

### Version hóa interface

IR node, plan schema và connector SPI có thể thay đổi. Nên version interface và có compatibility policy. Không serialize plan dài hạn rồi giả định engine version mới luôn đọc được.

Nếu plan được lưu hoặc truyền qua process, cần schema version, validation và migration strategy.

## 18. Những anti-pattern thường gặp

**Optimizer gọi database để tự lấy kết quả.** Planning phụ thuộc network, có side effect và khó tái lập. Dùng statistics snapshot hoặc metadata provider có hợp đồng.

**Executor tự parse DSL.** Logic cú pháp và runtime bị trộn. Parse và validate trước khi execute.

**Connector tự rewrite query không khai báo.** Kết quả có thể khác semantics. Connector chỉ thực hiện pushdown đã thương lượng hoặc báo rõ phần được hỗ trợ.

**Optimizer giữ connection hoặc credential.** Kế hoạch bị gắn với request và khó cache. Credential thuộc integration/execution context.

**Dùng một mutable plan cho nhiều request.** Có race condition và rò rỉ tham số. Dùng plan immutable và context riêng.

**Pushdown mọi predicate.** Khác biệt NULL, collation, timezone hoặc function volatility có thể làm kết quả sai. Chỉ push phần có semantic equivalence.

**Retry mọi lỗi runtime.** Ghi dữ liệu hoặc gửi message có thể bị lặp. Retry cần phân loại lỗi và idempotency.

**Cache kết quả không xét tenant.** Có thể trả dữ liệu của tenant khác. Cache key và authorization phải được ràng buộc.

**Chỉ có end-to-end test.** Khi lỗi xảy ra khó biết tầng nào sai. Bổ sung optimizer, executor và adapter contract tests.

## 19. Quy trình thiết kế ranh giới

Khi triển khai một DSL engine, hãy trả lời tuần tự:

1. AST thể hiện cú pháp hay đã chứa type/name resolution?
2. Logical IR có độc lập với backend không?
3. Những rewrite nào được chứng minh bảo toàn semantics?
4. Optimizer nhận metadata qua interface nào?
5. Physical planner dùng capability và statistics ra sao?
6. Executor quản lý cancellation, memory, transaction và backpressure thế nào?
7. Adapter chịu trách nhiệm I/O, mapping và lỗi nào?
8. Pushdown được thương lượng và phần residual được giữ ở đâu?
9. Plan cache invalidated khi schema/statistics/capability đổi thế nào?
10. Mỗi tầng có unit, property hoặc contract tests nào?
11. Explain plan có cho biết rewrite và operator được chọn không?
12. Có thể thay một connector mà không sửa optimizer/executor không?

Nếu không thể trả lời câu hỏi về semantics hoặc data ownership, chưa nên tối ưu sâu. Trước tiên hãy xác định hợp đồng giữa các tầng và dữ liệu nào mỗi tầng được phép đọc hoặc thay đổi.

## 20. Checklist trước khi đưa DSL engine vào production

- Parser và resolver tạo typed IR rõ ràng.
- IR và physical plan có cấu trúc, version và source provenance.
- Optimizer không thực hiện I/O hoặc side effect.
- Mỗi rewrite có điều kiện áp dụng và kiểm thử tương đương.
- Cost-based planning dùng statistics có nguồn và thời điểm rõ.
- Connector capability được công bố và kiểm chứng.
- Pushdown giữ residual predicate khi connector không nhận toàn bộ.
- Executor có deadline, cancellation, resource limits và cleanup.
- Retry phù hợp với idempotency và transaction semantics.
- Adapter quản lý protocol, credentials và error mapping.
- Plan cache không chứa request context hoặc secret.
- Result cache xét tenant, authorization và freshness.
- Explain và metrics phân biệt planning, execution và integration.
- Unit, property, contract và end-to-end tests đều có chỗ đứng.
- Interface/IR/connector version có chính sách evolution.

## 21. Tự kiểm tra mức độ hiểu

1. Vì sao optimizer không nên mở connection tới database?
2. Logical IR khác AST và physical plan như thế nào?
3. Phân biệt logical optimization với physical planning.
4. Executor chịu trách nhiệm gì trong một lần chạy?
5. Integration adapter nên sở hữu những chi tiết nào?
6. Vì sao filter pushdown cần kiểm tra NULL, collation và volatility?
7. Cost-based optimizer cần statistics và capability nào?
8. Planning context khác execution context ở đâu?
9. Retry một thao tác ghi cần điều kiện gì?
10. Vì sao plan cache và result cache có invalidation khác nhau?
11. Cần những test nào để chứng minh optimizer giữ semantics?
12. Có thể thêm connector mới mà không sửa core bằng cách nào?

Một DSL engine dễ phát triển khi mỗi tầng có một nhiệm vụ và một hợp đồng rõ. Optimizer biến đổi mô hình bằng các rewrite có thể chứng minh; planner chọn operator từ capability và cost; executor điều phối một lần chạy; adapter giao tiếp với hệ thống bên ngoài. Giữ các ranh giới này giúp thay đổi backend, mở rộng rule và tối ưu hiệu năng mà vẫn kiểm soát được semantics, side effects và khả năng kiểm thử.
