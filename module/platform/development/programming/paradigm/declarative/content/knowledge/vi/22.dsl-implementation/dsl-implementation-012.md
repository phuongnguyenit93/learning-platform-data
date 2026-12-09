# Giới hạn tài nguyên và xử lý lỗi trong từng giai đoạn

Một DSL có thể mô tả một truy vấn, quy tắc, workflow hoặc trạng thái mong muốn. Nhưng một biểu thức hợp lệ về cú pháp và kiểu vẫn có thể tiêu thụ quá nhiều CPU, bộ nhớ, kết nối database hoặc thời gian. Một query có thể quét hàng triệu bản ghi; một biểu thức lồng sâu có thể làm tràn stack; một regex có thể chạy rất lâu; một function extension có thể gọi dịch vụ ngoài liên tục; hoặc nhiều request hợp lệ có thể đồng thời làm cạn tài nguyên của toàn hệ thống.

Vì vậy, giới hạn tài nguyên và xử lý lỗi phải được thiết kế xuyên suốt pipeline DSL. Mỗi giai đoạn cần biết giới hạn nào áp dụng, lỗi nào có thể phục hồi, lỗi nào phải dừng ngay và thông tin nào được trả cho người dùng. Chỉ đặt timeout ở bước thực thi là chưa đủ: lexer, parser, type checker và optimizer cũng có thể bị khai thác bằng input có chủ đích hoặc vô tình quá lớn.

Một implementation an toàn coi mỗi lần compile/execute là một công việc có ngân sách (budget), deadline, cancellation signal và error model rõ ràng. Các giai đoạn tiêu thụ ngân sách theo cách có kiểm soát; khi vượt giới hạn, engine dừng công việc, giải phóng tài nguyên và trả diagnostic có thể hành động. Những điều kiện phụ thuộc dữ liệu runtime vẫn phải được kiểm tra ở backend hoặc trong transaction phù hợp.

## 1. Threat model: DSL có thể tiêu thụ tài nguyên ở đâu?

Nguồn DSL có thể đến từ lập trình viên, file cấu hình, tenant, người dùng cuối hoặc một service khác. Ngay cả khi grammar không cho phép thực thi code tùy ý, một biểu thức vẫn có thể gây tốn kém:

- Source rất dài hoặc chứa hàng triệu token.
- Chuỗi literal, số literal hoặc identifier có kích thước bất thường.
- Ngoặc lồng sâu khiến parser dùng đệ quy quá mức.
- AST có rất nhiều node hoặc cấu trúc rộng.
- Name resolution phải tra cứu hàng nghìn symbol hoặc import.
- Type inference tạo quá nhiều constraint hoặc overload candidate.
- Regex có backtracking theo cấp số nhân.
- Optimizer thử quá nhiều cách sắp xếp join.
- Query thiếu điều kiện chọn lọc và đọc quá nhiều hàng.
- Function extension gọi network hoặc filesystem.
- Nhiều request cùng chạy làm cạn connection pool hoặc worker thread.
- Kết quả quá lớn khiến ứng dụng giữ toàn bộ dữ liệu trong heap.

Giới hạn phải áp dụng cả ở mức một biểu thức và ở mức toàn hệ thống. Một request có thể nằm trong giới hạn riêng nhưng hàng nghìn request cùng lúc vẫn vượt capacity.

## 2. Resource budget là hợp đồng của một lần xử lý

Một budget mô tả lượng tài nguyên tối đa mà một công việc được phép tiêu thụ. Tùy DSL và môi trường, budget có thể gồm:

| Nhóm tài nguyên | Ví dụ giới hạn |
|---|---|
| Source | Số byte, số ký tự, encoding |
| Lexer | Số token, độ dài token, độ sâu comment/string |
| Parser | Độ sâu lồng, số production, thời gian parse |
| AST | Số node, chiều sâu, số child mỗi node |
| Resolution | Số symbol lookup, số import, số scope |
| Type checking | Số constraint, overload candidate, vòng inference |
| Planning | Số rewrite, số plan node, số join candidate |
| Execution | CPU time, wall-clock deadline, số bước |
| Memory | Heap estimate, buffer, working set |
| Database | Statement timeout, row limit, fetch size |
| Network | Số call, bytes, timeout, rate |
| Output | Số hàng, số byte, kích thước từng record |
| Concurrency | Số job đồng thời theo tenant và toàn hệ thống |

Không phải DSL nào cũng cần mọi giới hạn. Nhưng mỗi giới hạn được chọn phải có đơn vị, phạm vi áp dụng, cách đo và hành vi khi vượt ngưỡng.

## 3. Phân biệt per-expression, per-request, per-tenant và global budget

Một hệ thống nên có nhiều tầng quota:

- **Per-expression:** giới hạn một biểu thức như số node AST hoặc độ sâu lồng.
- **Per-request:** tổng thời gian và tài nguyên của một lần compile/execute.
- **Per-tenant:** tổng số job, query hoặc dung lượng kết quả mà một tenant được dùng trong một khoảng thời gian.
- **Global:** giới hạn connection, worker, memory pool và throughput của toàn hệ thống.

Ví dụ, một request được phép dùng tối đa 2 giây CPU và 5 giây wall-clock. Một tenant chỉ được chạy 10 query đồng thời. Toàn hệ thống chỉ có 100 execution slot và một connection pool hữu hạn.

Nếu chỉ giới hạn per-request, một tenant có thể gửi nhiều request hợp lệ để chiếm toàn bộ worker. Nếu chỉ giới hạn global, một tenant có thể làm đói tenant khác. Cần quota, admission control và scheduling ở nhiều tầng.

## 4. Budget cần được truyền qua các giai đoạn

Không nên để mỗi thành phần tự đặt timeout riêng mà không biết deadline tổng. Một CompileContext hoặc ExecutionContext có thể mang:

- Deadline tuyệt đối theo monotonic clock.
- Cancellation token.
- Counter cho token, AST node, rewrite hoặc function call.
- Giới hạn memory/output.
- Tenant identity và quota policy.
- Trace/correlation ID.
- Capability được phép sử dụng.

Pseudocode minh họa:

~~~java
record WorkBudget(
    long deadlineNanos,
    long maxAstNodes,
    long maxFunctionCalls,
    long maxResultRows,
    long maxResultBytes
) {}

record WorkContext(
    WorkBudget budget,
    CancellationToken cancellation,
    TenantId tenantId,
    TraceId traceId
) {}
~~~

Đây là mô hình minh họa. deadlineNanos là mốc tuyệt đối trên monotonic clock, chẳng hạn được tạo từ System.nanoTime() cộng thời lượng cho phép; không phải timestamp lịch. Cách này tránh thay đổi đồng hồ hệ thống làm thời gian còn lại tăng hoặc giảm bất thường. Các counter phải kiểm tra overflow và được cập nhật an toàn khi có nhiều worker.

## 5. Deadline khác với timeout của từng bước

Nếu mỗi giai đoạn có timeout 5 giây, một pipeline gồm 8 giai đoạn có thể chạy gần 40 giây. Một deadline tổng đặt giới hạn cho toàn bộ công việc:

~~~text
Request accepted at T0
Deadline = T0 + 5 seconds

Lexer       uses remaining budget
Parser      uses remaining budget
Type check  uses remaining budget
Planner     uses remaining budget
Executor    uses remaining budget

Any stage after deadline -> stop
~~~

Mỗi stage tính thời gian còn lại trước khi bắt đầu hoặc tiếp tục. Timeout riêng của database hoặc HTTP client không được vượt deadline còn lại của request.

Timeout là giới hạn thời gian chờ hoặc chạy; deadline là thời điểm cuối cùng mà toàn bộ công việc phải dừng. Cần truyền deadline xuyên suốt để tránh mỗi service downstream tự bắt đầu một khoảng timeout mới.

## 6. Cancellation phải được truyền và kiểm tra hợp tác

Một timeout ở tầng HTTP không tự dừng parser, query hoặc function đang chạy. Cancellation cần lan tới các thành phần:

- Lexer/parser kiểm tra cancellation theo lô token hoặc node.
- Type checker và optimizer kiểm tra giữa các vòng lặp.
- Executor dừng vòng xử lý khi token bị cancel.
- Database statement được cancel hoặc timeout ở driver/server.
- HTTP client hủy request nếu API hỗ trợ.
- Stream publisher/subscriber truyền cancellation theo semantics của framework.
- Tài nguyên như cursor, file, lock và buffer được đóng trong finally hoặc cơ chế resource scope.

Pseudocode:

~~~java
for (AstNode node : nodes) {
    context.cancellation().throwIfCancelled();
    budget.consumeAstNode();
    analyze(node);
}
~~~

Cancellation hợp tác chỉ có hiệu lực khi code kiểm tra signal hoặc API downstream hỗ trợ hủy. Một function extension bị kẹt trong vòng lặp vô hạn mà không kiểm tra cancellation có thể tiếp tục chiếm CPU. Vì vậy, extension phải tuân thủ contract và có giới hạn thực thi phù hợp.

## 7. Giới hạn ở giai đoạn nhận source

Trước khi parse, cần kiểm tra:

- Kích thước source theo byte và ký tự.
- Encoding được chấp nhận.
- Số dòng hoặc độ dài một dòng nếu tooling cần.
- Ký tự điều khiển và Unicode normalization policy.
- Kích thước comment, string literal và numeric literal.
- Số lượng biểu thức trong một request.

Không nên decode một payload khổng lồ vào String rồi mới kiểm tra kích thước. Ở HTTP boundary, có thể giới hạn body size trước khi materialize. Với file cấu hình, giới hạn kích thước file và số lượng file import.

Nếu source vượt ngưỡng, trả lỗi SourceTooLarge hoặc RequestBodyTooLarge. Không cắt ngắn source rồi tiếp tục parse vì phần còn lại có thể làm thay đổi ý nghĩa biểu thức.

## 8. Lexer cần giới hạn token và chi phí quét

Lexer thường quét source theo chiều dài đầu vào, nhưng vẫn có thể gặp token bất thường:

- Identifier dài hàng megabyte.
- String literal không có dấu kết thúc.
- Numeric literal chứa quá nhiều chữ số.
- Comment lồng sâu nếu grammar hỗ trợ nested comment.
- Escape sequence không hợp lệ.
- Unicode sequence sai hoặc không được hỗ trợ.

Nên đặt maxTokenLength, maxTokenCount và giới hạn độ sâu comment/string. Lexer phải bảo đảm tiến triển: mỗi vòng lặp tiêu thụ ít nhất một ký tự hoặc trả lỗi; không để parser/lexer lặp vô hạn tại cùng offset.

Diagnostic cần có source span và mã lỗi như LEX-STRING-UNTERMINATED hoặc LEX-TOKEN-TOO-LONG. Chỉ trả một lỗi giới hạn đầu vào, không đưa toàn bộ payload khổng lồ vào log.

## 9. Tránh regex có độ phức tạp không kiểm soát

Nếu DSL cho phép regex literal hoặc function matches, cần chú ý catastrophic backtracking. Một pattern và input được thiết kế đặc biệt có thể làm thời gian khớp tăng rất nhanh.

Các lựa chọn:

- Dùng regex engine có giới hạn thời gian hoặc cơ chế linear-time phù hợp.
- Giới hạn chiều dài pattern và input.
- Hạn chế construct nguy hiểm nếu không cần.
- Dùng glob hoặc pattern language đơn giản hơn khi nghiệp vụ cho phép.
- Thực thi regex trong worker có timeout/cancellation.

Không nên giả định mọi regex đều có chi phí tuyến tính. Một biểu thức DSL đúng kiểu String × Regex -> Boolean vẫn có thể là một request tốn kém.

## 10. Parser cần giới hạn độ sâu và số node

Grammar đệ quy có thể tạo call stack sâu với input như:

~~~text
((((((((((((total > 100))))))))))))
~~~

Với độ sâu rất lớn, recursive descent parser có thể ném StackOverflowError. Parser nên có maxNestingDepth và maxProductionCount. Nếu có thể, dùng parser iterative hoặc stack tường minh cho những cấu trúc dễ bị lồng sâu.

Ngoài chiều sâu, cần giới hạn tổng số node và độ rộng của list:

- Số operand trong AND/OR chain.
- Số argument của function.
- Số phần tử trong collection literal.
- Số nhánh trong match/case.
- Số import hoặc declaration.

Khi vượt giới hạn, parser dừng có kiểm soát và trả ParseLimitExceeded. Không tiếp tục tạo AST một phần rồi chuyển sang executor.

## 11. Error recovery không được làm AST sai trở thành executable

IDE hoặc editor có thể cần parser phục hồi sau lỗi để hiển thị nhiều diagnostic. Ví dụ parser có thể bỏ qua token đến dấu chấm phẩy hoặc keyword tiếp theo rồi tiếp tục phân tích.

Nhưng AST được phục hồi phải được đánh dấu incomplete/containsErrors. Nó có thể dùng cho autocomplete hoặc syntax highlighting, nhưng không được dùng để execute.

Nên tách:

- **Editor parse mode:** ưu tiên phục hồi và diagnostics, cho phép AST một phần.
- **Execution compile mode:** yêu cầu AST đầy đủ và không có syntax error.

Không dùng cùng một cờ success mơ hồ cho cả hai chế độ. Execution gate cần kiểm tra trạng thái hoàn chỉnh rõ ràng.

## 12. Giới hạn AST và macro expansion

AST có thể lớn hơn source đáng kể nếu có macro, desugaring hoặc expansion. Một macro ngắn có thể tạo ra hàng nghìn node; macro lồng nhau có thể tạo tăng trưởng bùng nổ.

Cần giới hạn:

- Tổng node sau expansion.
- Độ sâu macro expansion.
- Số lần một macro được gọi.
- Tổng kích thước generated source/AST.
- Thời gian expansion.
- Số lần rewrite tạo node mới.

Nếu macro có thể tự gọi đệ quy, cần phát hiện cycle hoặc giới hạn expansion depth. Source map phải giữ nguồn gốc node sinh ra để diagnostic trỏ về macro invocation hoặc definition.

## 13. Name resolution và type checking cũng tiêu thụ ngân sách

Một symbol table lớn hoặc import graph có chu trình có thể khiến resolution tốn kém. Type inference có thể sinh nhiều constraint; overload resolution có thể thử quá nhiều candidate.

Giới hạn phù hợp:

- Số symbol và import được duyệt.
- Độ sâu scope chain.
- Số overload candidate.
- Số type constraint và số vòng solver.
- Số lần thử conversion.
- Thời gian tối đa cho một expression hoặc compilation unit.

Nếu type inference không hội tụ trong budget, trả TypeInferenceBudgetExceeded hoặc AmbiguousType thay vì để compile treo. Không được chọn overload đầu tiên chỉ để tránh hết thời gian; kết quả phải có semantics xác định.

Cache name resolution hoặc type result có thể giúp tăng tốc, nhưng cache key phải bao gồm schema version, registry version và context liên quan. Không chia sẻ cache giữa tenant nếu symbol visibility hoặc policy khác nhau.

## 14. Semantic validation cần giới hạn cả dữ liệu lẫn phép kiểm tra

Semantic validation có thể kiểm tra:

- Range, cardinality và cross-field constraint.
- Quyền truy cập field/function.
- Backend capability.
- Schema reference và import.
- Query clause placement.
- Resource budget và policy.

Một validator có thể bị tốn kém nếu phải truy vấn metadata ngoài, đọc schema lớn hoặc thực hiện network lookup. Nên phân biệt validation thuần có thể chạy cục bộ với validation cần I/O. I/O validation cần deadline, cache có kiểm soát và lỗi dependency riêng.

Không nên truy vấn database cho mọi field reference chỉ để kiểm tra tên. Hãy dùng schema/metamodel đã được nạp và version hóa khi có thể.

## 15. Optimizer cần giới hạn số lần rewrite và không gian tìm kiếm

Optimizer có thể áp dụng predicate pushdown, constant folding, join reordering hoặc rule normalization. Một số thuật toán tìm kiếm kế hoạch có thể tăng chi phí nhanh theo số bảng hoặc node.

Giới hạn nên gồm:

- Max optimizer passes.
- Max rewrite count.
- Max plan nodes.
- Max join-order candidates.
- Max planning time.
- Max memo groups hoặc alternative plans nếu dùng optimizer dạng memo.
- Max expression depth.

Nếu optimizer không đạt fixed point trong budget, engine có thể dừng tối ưu ở plan hợp lệ gần nhất nếu contract cho phép. Nếu chưa có plan an toàn, phải trả PlanningBudgetExceeded. Không được thực thi một plan chưa hoàn chỉnh chỉ vì hết thời gian.

## 16. Chi phí join enumeration có thể tăng rất nhanh

Với nhiều bảng, số cách sắp xếp join tăng theo số tổ hợp. Một optimizer cost-based có thể phải đánh giá nhiều candidate dựa trên statistics.

Các biện pháp:

- Giới hạn số relation được join trong một query.
- Dùng heuristic hoặc dynamic programming có giới hạn.
- Dừng tìm kiếm khi hết planning budget.
- Ưu tiên plan đã biết hợp lệ.
- Dùng statistics có version và freshness.
- Cảnh báo khi statistics thiếu hoặc stale.

Giới hạn planner không thay thế query timeout ở database. Một plan có thể được tạo nhanh nhưng chạy rất lâu; ngược lại, query đơn giản cũng có thể làm planner tốn thời gian nếu biểu thức đầu vào phức tạp.

## 17. Execution budget cần kiểm soát nhiều loại tài nguyên

Khi chạy query hoặc evaluator, cần quan sát:

- CPU time và wall-clock time.
- Heap, direct memory và buffer.
- Số row được đọc, xử lý và trả về.
- Số byte input/output.
- Số database round trip.
- Số remote function call.
- Số task/thread hoặc parallel worker.
- Số lần retry.

Không nên chỉ giới hạn số hàng trả về. Một query có thể đọc hàng triệu row rồi mới trả 10 row sau sort; row limit ở output không ngăn chi phí scan/sort. Cần query timeout, execution plan policy, database resource governance và row/output limit phối hợp.

## 18. Database phải có giới hạn ở phía server

Client-side timeout chỉ dừng việc chờ ở ứng dụng; database statement có thể vẫn tiếp tục nếu driver không gửi cancellation hoặc server không hỗ trợ.

Nên phối hợp:

- Statement/query timeout ở driver hoặc ORM.
- Timeout/resource group ở database server nếu có.
- Fetch size và streaming cursor.
- Max rows/bytes trả về.
- Connection pool limit và acquisition timeout.
- Transaction timeout và lock timeout.
- Cancellation khi request bị hủy.

Nếu query timeout, cần đóng ResultSet, Statement và Connection theo đúng lifecycle. Nếu transaction đang mở, rollback hoặc cleanup theo transaction manager. Không giữ connection trong khi ứng dụng serialize một kết quả rất lớn nếu có thể stream theo batch.

## 19. Giới hạn output và backpressure

Một DSL có thể tạo kết quả lớn hơn khả năng xử lý của consumer. Các chiến lược:

- Giới hạn số row và byte.
- Phân trang hoặc cursor pagination.
- Streaming theo batch.
- Backpressure trong reactive pipeline.
- Giới hạn kích thước từng record.
- Giới hạn thời gian consumer có thể giữ stream mở.

Nếu output bị cắt do limit, response phải nói rõ là truncated/partial. Không được trả danh sách rút gọn như thể đó là kết quả đầy đủ.

Với streaming, consumer chậm có thể làm buffer tăng. Backpressure cần được truyền về nguồn hoặc dùng bounded buffer với policy rõ. Unbounded queue là rủi ro memory exhaustion.

## 20. Concurrency và admission control

Một hệ thống có thể có budget đúng cho từng request nhưng vẫn quá tải khi nhiều request đồng thời.

Admission control quyết định có nhận thêm công việc hay không dựa trên capacity:

- Số execution slot còn trống.
- Tenant quota.
- Connection pool availability.
- Queue depth.
- CPU/memory pressure.
- Backend health.

Khi quá tải, có thể trả lỗi TooManyRequests/ServiceBusy với retry hint phù hợp, hoặc đưa công việc vào queue có giới hạn. Queue không giới hạn chỉ chuyển vấn đề từ worker sang memory.

Fair scheduling giúp một tenant có query nặng không chiếm hết worker. Cần đặt concurrency limit theo tenant và global, cùng giới hạn thời gian chờ trong queue.

## 21. Error taxonomy theo giai đoạn

Lỗi nên có stage và category rõ:

| Giai đoạn | Nhóm lỗi | Ví dụ |
|---|---|---|
| Input | Input invalid/too large | Encoding sai, source vượt byte limit |
| Lexer | Lexical | Token lạ, string chưa đóng |
| Parser | Syntax | Thiếu operand, dấu ngoặc không cân |
| Resolution | Name/scope | Field không tồn tại, biến ngoài scope |
| Type checker | Type/overload | Money cộng Date, overload mơ hồ |
| Semantic | Constraint/policy | Range đảo, field bị cấm |
| Planner | Capability/planning | Backend thiếu operator, hết rewrite budget |
| Executor | Runtime/budget | Timeout, row limit, cancellation |
| Backend | Dependency | Database unavailable, network reset |
| Output | Serialization/size | Record quá lớn, output byte limit |

Mỗi lỗi cần phân biệt là do input người dùng, policy, budget, hệ thống hay dependency bên ngoài. Phân loại này quyết định HTTP status, retry policy, log level và cách hiển thị cho người dùng.

## 22. Error object nên có cấu trúc ổn định

Một diagnostic có thể gồm:

- Code ổn định, ví dụ DSL-PARSE-004 hoặc DSL-EXEC-TIMEOUT.
- Stage phát sinh lỗi.
- Severity.
- Source span nếu lỗi gắn với biểu thức.
- Resource limit và mức tiêu thụ nếu phù hợp.
- Retryable hay permanent.
- Correlation/trace ID.
- Message an toàn cho người dùng.

Ví dụ JSON:

~~~json
{
  "code": "DSL-PLAN-BUDGET",
  "stage": "planning",
  "message": "Biểu thức vượt giới hạn lập kế hoạch",
  "retryable": false,
  "traceId": "trc-7f21",
  "details": {
    "limit": "maxJoinCandidates",
    "maximum": 5000
  }
}
~~~

Không trả stack trace, SQL nội bộ, tên bảng nhạy cảm, connection string hoặc raw secret. Với người dùng DSL, message có thể nói cách đơn giản hơn; log nội bộ giữ thêm chi tiết đã được redaction.

## 23. Fail-fast, error accumulation và giới hạn diagnostics

Fail-fast phù hợp khi:

- Source quá lớn hoặc encoding không hợp lệ.
- Lexer không thể tiến triển an toàn.
- Parser mất cấu trúc nghiêm trọng.
- Budget compile đã hết.
- Một lỗi khiến các bước sau không còn đáng tin cậy.

Error accumulation phù hợp khi nhiều lỗi độc lập có thể được phát hiện cùng lúc, ví dụ nhiều field sai kiểu trong một biểu thức cấu hình.

Tuy nhiên, số diagnostics cũng cần giới hạn. Một input có thể tạo hàng nghìn lỗi giống nhau. Đặt maxDiagnostics và có summary như “còn 120 lỗi khác đã được lược bỏ”. Không để việc báo lỗi trở thành một vector gây cạn memory.

Khi một node có kiểu Error, các node cha nên tránh tạo thêm lỗi dây chuyền không hữu ích. Chỉ tiếp tục kiểm tra những nhánh độc lập có thể phân tích an toàn.

## 24. Retry chỉ dành cho lỗi có thể phục hồi

Không phải lỗi nào cũng nên retry:

| Loại lỗi | Retry? | Lý do |
|---|---|---|
| Syntax/type/semantic error | Không | Cùng source vẫn sai |
| Permission denied | Không | Cần thay đổi quyền hoặc input |
| Resource budget exceeded | Thường không | Retry ngay có thể làm quá tải nặng hơn |
| User cancellation | Không | Caller đã yêu cầu dừng |
| Database/network transient | Có thể | Lỗi có thể tạm thời |
| Rate limit | Theo retry hint | Phải tôn trọng thời gian chờ |
| Conflict/serialization failure | Có thể có điều kiện | Cần retry transaction toàn bộ theo policy |
| Unknown backend outcome | Cần idempotency | Side effect có thể đã xảy ra |

Retry cần exponential backoff, jitter, max attempts và deadline tổng. Không retry vô hạn hoặc bắt đầu một deadline mới cho mỗi lần thử.

## 25. Idempotency và side effect khi retry

Nếu DSL cho phép function extension có side effect, retry có thể thực hiện cùng hành động nhiều lần. Ví dụ function reserveInventory gọi service ngoài; request đầu có thể thành công nhưng response bị timeout. Retry mà không có idempotency key có thể tạo hai reservation.

Nguyên tắc:

- Predicate và expression dùng trong planning nên thuần.
- Side effect nên nằm ở execution action có lifecycle rõ.
- Gắn idempotency key ổn định với một operation logic.
- Ghi nhận trạng thái để deduplicate.
- Dùng outbox nếu cần nối database commit với publish.
- Không tự retry một operation có kết quả không xác định nếu chưa có cơ chế idempotency hoặc reconciliation.

Timeout không chứng minh operation thất bại. Caller chỉ biết chưa nhận được kết quả trong deadline.

## 26. Partial result phải có semantics tường minh

Một query có thể trả một phần kết quả rồi timeout hoặc bị cancel. Hệ thống cần chọn contract:

- **All-or-nothing:** không trả kết quả nếu chưa hoàn tất.
- **Partial allowed:** trả các phần đã hoàn thành cùng cờ partial, cursor hoặc continuation token.
- **Streaming:** consumer nhận từng phần và một terminal signal báo complete/error/cancel.

Không được trộn partial result với complete result mà không đánh dấu. Nếu consumer dùng partial result để ra quyết định nghiệp vụ, có thể tạo hành vi sai.

Với transaction ghi dữ liệu, partial commit thường cần tránh bằng transaction hoặc state machine rõ ràng. Với query read-only, partial streaming có thể chấp nhận nếu client biết kết quả chưa hoàn chỉnh.

## 27. Phân biệt lỗi compile với lỗi execute

Compile-time errors:

- Syntax invalid.
- Unknown field/function.
- Type mismatch.
- Constraint literal không hợp lệ.
- Backend capability không có.

Execution-time errors:

- Parameter runtime sai range.
- Database timeout hoặc unavailable.
- Permission theo resource bị từ chối.
- Data conflict hoặc serialization failure.
- Result/output limit.
- Cancellation.

Compile thành công không bảo đảm execution thành công. Dữ liệu và trạng thái môi trường có thể thay đổi sau compile. Ngược lại, lỗi execution không nên làm mất diagnostic compile đã có.

Nếu compiled plan được cache, cần xác minh schema, extension registry, backend capability và policy version còn tương thích trước khi dùng.

## 28. Error boundary giữa các lớp

Mỗi lớp nên chuyển lỗi nội bộ thành error model phù hợp với lớp gọi:

~~~text
HTTP / API boundary
       |
       v
DSL service
       |
       v
Compiler / Planner
       |
       v
Execution engine
       |
       v
Database / connector / extension
~~~

- Parser trả diagnostics về source.
- Type checker trả type/name/constraint diagnostics.
- Planner trả unsupported feature hoặc planning budget error.
- Executor trả timeout, cancellation và execution error.
- Connector phân loại lỗi backend, retryability và unknown outcome.
- API boundary ánh xạ error code sang response status và message công khai.

Không để exception của JDBC, HTTP client hoặc plugin rò trực tiếp ra API. Nhưng cũng không bắt mọi exception rồi đổi thành một lỗi chung làm mất thông tin phục vụ vận hành.

## 29. Cleanup và rollback khi lỗi xảy ra

Khi một stage thất bại hoặc bị cancel, cần xác định tài nguyên nào đã được mở:

- Parser buffer hoặc temporary file.
- Database connection, statement và cursor.
- File handle hoặc socket.
- Executor task và worker lease.
- Memory buffer và stream subscription.
- Lock, transaction hoặc temporary table.

Dùng try-with-resources, finally, structured concurrency hoặc lifecycle hook phù hợp. Transaction ghi dữ liệu cần rollback theo policy. Side effect ngoài database không tự rollback; cần compensation, idempotency hoặc outbox tùy use case.

Cleanup phải an toàn khi chạy nhiều lần. Một resource có thể chưa được tạo hoặc đã được đóng trước khi cleanup được gọi.

## 30. Observability: biết lỗi xảy ra ở stage nào và tiêu thụ bao nhiêu

Một trace cho một request DSL nên có span hoặc event cho các giai đoạn:

~~~text
dsl.receive
  dsl.lex
  dsl.parse
  dsl.resolve
  dsl.typecheck
  dsl.validate
  dsl.plan
  dsl.execute
    database.query
  dsl.serialize
~~~

Metrics hữu ích:

- Số compile/execute theo kết quả và stage.
- Thời gian từng stage.
- Budget consumed và budget remaining.
- Số AST node, rewrite và query row.
- Timeout/cancellation.
- Queue depth và concurrency.
- Backend latency và connection wait.
- Output size và partial result count.

Không đưa raw DSL, customer ID, tenant ID hoặc literal nhạy cảm làm metric label có cardinality cao. Dùng trace ID và log đã redaction để truy vết một request cụ thể.

## 31. Không để diagnostic trở thành kênh rò rỉ thông tin

Một lỗi “field không tồn tại” và “field có tồn tại nhưng bị cấm” có thể tiết lộ schema nội bộ nếu trả khác nhau cho caller không đủ quyền. Chính sách công khai có thể gộp hai trường hợp thành “field không khả dụng trong context này”, trong khi audit log nội bộ giữ nguyên nguyên nhân.

Tương tự:

- Không trả SQL query có dữ liệu nhạy cảm.
- Không trả stack trace hoặc classpath.
- Không ghi access token, password hoặc secret trong diagnostic.
- Redact parameter values.
- Giới hạn số ký tự source được ghi log.
- Chỉ expose source span và tên field caller được phép biết.

Error model phải hỗ trợ cả debug nội bộ và bảo vệ thông tin bên ngoài.

## 32. Ví dụ tổng hợp: xử lý một truy vấn có budget

Pseudocode:

~~~java
CompileResult compiled = compiler.compile(
    request.source(),
    schemaSnapshot,
    compileBudget
);

if (compiled.hasErrors()) {
    return apiErrors.from(compiled.diagnostics());
}

ExecutionPlan plan = planner.plan(
    compiled.typedAst(),
    backendCapabilities,
    planningBudget
);

ExecutionResult result = executor.execute(
    plan,
    request.parameters(),
    executionContext.withDeadline(requestDeadline)
);

return responseWriter.write(result, outputBudget);
~~~

Đây là pseudocode mô tả ranh giới. Mỗi stage phải trả lỗi có cấu trúc; executor chỉ nhận plan hợp lệ; output writer phải phân biệt complete và partial result. Deadline tổng được truyền tới database và connector thay vì đặt lại ở từng lớp.

## 33. Kiểm thử giới hạn và xử lý lỗi

Một test suite nên bao gồm:

| Nhóm | Ca kiểm thử |
|---|---|
| Source | Payload quá lớn, encoding sai, literal quá dài |
| Lexer | Token count, token length, unterminated string/comment |
| Parser | Nesting sâu, AST node limit, syntax recovery |
| AST/macro | Expansion depth, generated node explosion |
| Resolution | Symbol count, import cycle, scope depth |
| Type checker | Overload explosion, constraint budget, inference timeout |
| Semantic | Forbidden field, invalid range, unsupported capability |
| Optimizer | Rewrite loop, join enumeration limit, plan node cap |
| Execution | Query timeout, cancellation, row/byte limit |
| Concurrency | Tenant quota, queue full, global saturation |
| Retry | Transient failure, deadline, idempotency, unknown outcome |
| Output | Partial result, serialization error, oversized record |
| Cleanup | Connection/cursor/transaction released on error |
| Security | Diagnostic redaction, no raw SQL/secret leakage |

Fuzz testing hữu ích cho lexer/parser và DSL grammar. Load test xác nhận quota hoạt động khi nhiều tenant gửi request đồng thời. Chaos test có thể mô phỏng database timeout, network reset và process restart giữa các bước side effect.

## 34. Những lỗi thiết kế thường gặp

- Chỉ đặt timeout ở executor mà bỏ quên parser và optimizer.
- Dùng timeout riêng cho từng stage nhưng không có deadline tổng.
- Kiểm tra body size sau khi đã materialize payload lớn.
- Không giới hạn token, nesting depth hoặc AST node count.
- Cho phép regex và extension không có budget.
- Dùng queue không giới hạn để hấp thụ quá tải.
- Chỉ giới hạn số row trả về mà không giới hạn scan/planning.
- Không truyền cancellation tới database hoặc remote client.
- Retry lỗi validation, permission hoặc budget exceeded.
- Retry side effect mà không có idempotency.
- Trả partial result như thể đã hoàn tất.
- Bắt mọi exception và đổi thành lỗi chung.
- Ghi raw DSL, parameter hoặc secret vào log.
- Không cleanup connection, cursor và transaction khi timeout.
- Cache plan mà không xét schema/policy/backend version.

## 35. Checklist vận hành DSL có giới hạn

Trước khi đưa DSL vào production, hãy xác nhận:

1. Source size và encoding có giới hạn trước khi parse không?
2. Lexer/parser có giới hạn token, nesting, node và recovery không?
3. Macro, resolution, inference và overload có budget không?
4. Optimizer có giới hạn rewrite, join search và planning time không?
5. Execution có deadline tổng, CPU, memory, query và output budget không?
6. Database/server có statement timeout, row limit và cancellation không?
7. Network/function extension có timeout, capability và rate limit không?
8. Concurrency có admission control, tenant quota và fair scheduling không?
9. Error code phân biệt syntax, type, policy, budget, cancellation và backend không?
10. Retry policy chỉ áp dụng cho lỗi transient phù hợp không?
11. Side effect có idempotency/deduplication hoặc outbox khi cần không?
12. Partial result có được đánh dấu rõ không?
13. Resource cleanup và transaction rollback được kiểm tra không?
14. Diagnostic/log có redaction và giới hạn kích thước không?
15. Metrics/traces theo dõi stage latency, budget và failure không?
16. Fuzz, load, concurrency và chaos tests đã bao phủ trường hợp biên chưa?

Giới hạn tài nguyên và xử lý lỗi là một phần của semantics vận hành của DSL. Mỗi giai đoạn từ nhận source, lexer, parser, resolution, type checking, planning đến execution đều cần budget, cancellation và error contract phù hợp. Khi vượt giới hạn, engine phải dừng có kiểm soát, không tạo kết quả giả hoặc side effect ngoài dự kiến, giải phóng tài nguyên và trả diagnostic an toàn. Kết hợp quota theo request/tenant/global, deadline xuyên suốt, retry có điều kiện và observability theo stage giúp DSL hoạt động ổn định ngay cả khi biểu thức lớn, backend lỗi hoặc hệ thống chịu tải cao.
