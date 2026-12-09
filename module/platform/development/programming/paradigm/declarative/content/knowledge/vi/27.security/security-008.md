# Truy vấn đắt, tìm kiếm nghiệm lớn và biểu thức chính quy gây cạn tài nguyên

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích vì sao một đặc tả hợp lệ về cú pháp vẫn có thể tiêu thụ CPU, bộ nhớ, I/O hoặc thời gian không giới hạn thực tế.
- Nhận diện truy vấn SQL có scan, join, sort, aggregation hoặc recursion quá lớn.
- Thiết kế ngân sách thực thi và chính sách admission control cho query engine.
- Phân biệt timeout ở client với việc hủy computation thật sự ở database hoặc worker.
- Hiểu vì sao constraint solving có thể tăng chi phí rất nhanh khi miền biến và số ràng buộc lớn.
- Giới hạn kích thước miền tìm kiếm, thời gian, bộ nhớ và số nghiệm được yêu cầu.
- Nhận diện catastrophic backtracking trong regex và nguy cơ Regular Expression Denial of Service (ReDoS).
- Chọn regex engine và quy tắc đầu vào phù hợp với dữ liệu không đáng tin cậy.
- Đưa giới hạn tài nguyên vào DSL, API và execution engine theo cách nhất quán.
- Kiểm thử, quan sát và vận hành hệ thống trước các workload đắt hoặc có chủ đích gây quá tải.

## 1. Vì sao truy vấn khai báo có thể gây cạn tài nguyên?

Lập trình khai báo cho phép người dùng mô tả kết quả mong muốn, còn engine lựa chọn cách thực thi. Sự tách biệt đó giúp optimizer có nhiều quyền tự do, nhưng cũng tạo ra một ranh giới bảo mật quan trọng: người viết đặc tả có thể không nhìn thấy chi phí thực tế của mô tả mình gửi.

Một câu query ngắn có thể đọc hàng tỷ bản ghi. Một tập constraint nhỏ về số lượng có thể tạo ra không gian tìm kiếm khổng lồ. Một regex chỉ dài vài ký tự có thể khiến backtracking engine thử rất nhiều cách phân chia input.

Các vấn đề này thường ảnh hưởng tới availability:

- CPU bị chiếm bởi một computation kéo dài.
- Heap hoặc memory quota bị tiêu thụ.
- Temporary storage và disk I/O tăng mạnh.
- Connection pool bị giữ lâu.
- Worker queue bị nghẽn.
- Request hợp lệ khác phải chờ hoặc timeout.
- Chi phí database, solver service hoặc API tăng ngoài dự kiến.

Một hệ thống an toàn cần xem chi phí thực thi là một phần của contract, không phải chi tiết chỉ quan tâm sau khi production bị quá tải.

### 1.1. Đặc tả hợp lệ không đồng nghĩa chi phí hợp lý

Parser có thể chấp nhận query đúng grammar. Type checker có thể xác nhận các field và operator đúng kiểu. Tuy nhiên, những bước đó chưa chứng minh query có thể chạy trong ngân sách.

Tương tự:

- Một constraint model có thể hợp lệ nhưng có quá nhiều biến.
- Một regex có thể đúng cú pháp nhưng có độ phức tạp rất cao trên một số input.
- Một workflow có thể không có vòng lặp cú pháp nhưng vẫn tạo fan-out lớn.
- Một recursive query có thể hợp lệ nhưng duyệt graph rất sâu hoặc có chu trình.

Vì vậy, pipeline thực thi cần thêm kiểm tra chi phí, giới hạn runtime và cơ chế hủy.

## 2. Threat model và ranh giới tin cậy

Trước khi đặt giới hạn, cần xác định ai có thể gửi đặc tả và họ có quyền tiêu thụ tài nguyên nào.

Các nguồn đầu vào có thể là:

- Người dùng cuối nhập bộ lọc hoặc biểu thức tìm kiếm.
- Khách hàng gửi SQL/DSL qua API.
- Một tenant tạo rule hoặc workflow.
- Một file cấu hình được tải lên.
- Một dịch vụ nội bộ gửi constraint model.
- Event hoặc dữ liệu bên ngoài được chuyển thành query.

Không nên giả định đầu vào nội bộ luôn đáng tin cậy. Lỗi cấu hình, dữ liệu bị kiểm soát một phần hoặc credential bị lộ cũng có thể đưa workload nguy hiểm vào engine.

### 2.1. Xác định tài sản cần bảo vệ

- CPU và số worker.
- Heap, native memory và memory quota.
- Database connection và transaction.
- Disk, temporary tablespace và spill area.
- Solver worker và queue.
- Cache capacity.
- Network và external service quota.
- Latency của các workload khác.
- Chi phí hạ tầng theo tenant hoặc user.

### 2.2. Xác định quyền của người gửi

Một API có thể cho phép người dùng lọc và sắp xếp dữ liệu nhưng không cho họ tự do chọn mọi table, function hoặc join. Một policy DSL có thể cho phép so sánh field nhưng không cho gọi network hoặc filesystem.

Giới hạn capability giúp giảm cả rủi ro bảo mật lẫn chi phí. Một biểu thức không thể gọi operation đắt tiền thì không thể sử dụng operation đó để làm cạn tài nguyên.

### 2.3. Phân biệt lỗi người dùng và lỗi hệ thống

Khi vượt ngân sách, hệ thống nên trả lỗi có cấu trúc:

- Query bị từ chối do vượt giới hạn dự kiến.
- Solver dừng vì timeout.
- Regex input vượt giới hạn.
- Worker bị hủy do request deadline.
- Hệ thống từ chối do concurrency quota.

Không nên trả một kết quả rỗng như thể computation đã chạy thành công. Cũng không nên báo UNSAT khi solver thực tế chỉ hết thời gian.

## 3. Truy vấn SQL đắt: các nguồn chi phí

SQL mô tả dữ liệu cần lấy và điều kiện quan hệ. Optimizer có thể chọn scan, index lookup, join, sort, aggregation hoặc một plan khác.

Chi phí phụ thuộc vào dữ liệu và plan, không chỉ số ký tự của query.

### 3.1. Full table scan và selectivity thấp

Nếu predicate không chọn lọc hoặc không có index phù hợp, database có thể phải đọc nhiều row để trả một kết quả nhỏ.

Ví dụ:

~~~sql
SELECT id, customer_id, total
FROM orders
WHERE status = ?
  AND created_at >= ?;
~~~

Câu query này không tự động rẻ. Cần xem:

- Số row trong orders.
- Tỷ lệ row có status tương ứng.
- Phân phối created_at.
- Index hiện có.
- Statistics của optimizer.
- Số column cần đọc.
- Partition pruning có hoạt động không.

Index có thể giảm I/O nhưng không phải lúc nào cũng tốt. Index sai thứ tự cột, selectivity thấp hoặc query trả phần lớn bảng có thể khiến scan hiệu quả hơn.

### 3.2. Join làm tăng cardinality

Join có thể tạo nhiều row hơn input nếu key không duy nhất hoặc quan hệ có nhiều bản ghi khớp.

Ví dụ một order join với nhiều event, rồi join tiếp với nhiều line item có thể làm số row trung gian tăng theo tích của cardinality ở từng phía.

Cần xác minh:

- Join key có index không?
- Key có unique không?
- Tỷ lệ match dự kiến là bao nhiêu?
- Có điều kiện join đầy đủ không?
- Có thể filter trước join không?
- Có cần giữ duplicate không?

Không được tự thêm DISTINCT để che lỗi join cardinality nếu việc loại duplicate làm thay đổi semantics.

### 3.3. Sort và aggregation

ORDER BY, GROUP BY, DISTINCT và window function có thể cần buffer, hash table hoặc sort structure.

Chi phí tăng khi:

- Số row đầu vào lớn.
- Key có cardinality cao.
- Row rộng.
- Memory grant thấp và phải spill.
- Nhiều operator blocking cùng tồn tại.
- Query yêu cầu sort trên biểu thức không có index phù hợp.

Một LIMIT nhỏ không nhất thiết làm sort rẻ. Nếu engine phải xét toàn bộ input trước khi biết top rows, chi phí đọc vẫn có thể lớn; một số plan có thể tối ưu top-N nhưng cần kiểm tra plan thực tế.

### 3.4. Recursive query và graph traversal

Recursive CTE hoặc graph traversal có thể duyệt sâu, lặp qua nhiều node hoặc gặp chu trình.

Cần có:

- Giới hạn độ sâu.
- Quy tắc phát hiện visited node hoặc cycle.
- Giới hạn số node/edge được duyệt.
- Timeout.
- Giới hạn kích thước kết quả.
- Chính sách khi chạm giới hạn.

Nếu nghiệp vụ yêu cầu traversal đầy đủ, giới hạn cần báo trạng thái incomplete thay vì âm thầm trả một phần kết quả như thể đã hoàn tất.

### 3.5. N+1 query và fan-out

Một query ban đầu có thể kích hoạt nhiều query phụ trong application layer. Ví dụ đọc danh sách 500 customer rồi gọi một query riêng cho từng customer.

Tổng số query có thể tăng theo số record. Đây là dạng fan-out thường khó thấy nếu chỉ nhìn một SQL statement.

Quan sát số query theo request, dùng batch fetch hoặc join phù hợp, và đặt giới hạn cho số operation phụ.

## 4. Đừng xem LIMIT là ngân sách đầy đủ

LIMIT giới hạn số row trả ra, nhưng không bảo đảm giới hạn CPU, rows scanned, memory hoặc I/O.

Ví dụ query tìm một row có predicate rất hiếm có thể phải scan phần lớn bảng trước khi tìm thấy row đó. Query có sort hoặc aggregation cũng có thể xử lý nhiều dữ liệu trước khi áp dụng limit.

Một ngân sách query nên cân nhắc nhiều chiều:

| Tài nguyên | Giới hạn có thể áp dụng |
|---|---|
| Wall-clock time | Deadline hoặc statement timeout |
| CPU | CPU quota hoặc execution budget |
| Rows scanned | Scan budget nếu engine hỗ trợ |
| Rows returned | Result row limit |
| Result bytes | Giới hạn payload |
| Memory | Per-query memory quota |
| Temporary I/O | Spill/temp tablespace quota |
| Join/recursion | Join, depth hoặc node budget |
| Concurrency | Số query đồng thời theo tenant |
| Queue | Queue length và queue wait deadline |

Không phải database nào cũng cung cấp mọi loại quota. Khi engine không có scan budget trực tiếp, có thể kết hợp cost estimate, workload group, timeout và giới hạn ở application layer.

## 5. Cost model và admission control

Trước khi chạy, engine có thể ước lượng chi phí dựa trên logical plan, statistics, cardinality và operator.

~~~text
Query / DSL
    |
    v
Parse and validate
    |
    v
Build logical plan
    |
    v
Estimate cost
    |
    +---- Within budget ----> Admit execution
    |
    +---- Over budget ------> Reject / require approval
                                  |
                                  v
                           Structured diagnostic
~~~

Cost estimate không phải lời tiên tri. Statistics có thể cũ, dữ liệu có phân phối lệch và parameter thực tế có thể làm cardinality khác estimate.

### 5.1. Static cost check

Có thể từ chối sớm dựa trên cấu trúc:

- Số lượng join vượt giới hạn.
- Recursive depth không có upper bound.
- Query thiếu predicate bắt buộc theo policy.
- DSL gọi function không được phép.
- Regex dài hơn giới hạn.
- Solver model có quá nhiều biến hoặc miền quá rộng.

Static check rẻ nhưng không thể dự đoán chính xác mọi chi phí dữ liệu.

### 5.2. Dynamic cost enforcement

Trong lúc chạy, engine theo dõi:

- Thời gian đã dùng.
- CPU hoặc instruction budget.
- Memory.
- Rows/edges/assignments đã xử lý.
- Kích thước intermediate state.
- Temporary I/O.
- Số lần gọi external function.

Khi vượt ngân sách, engine cần dừng và giải phóng resource theo cơ chế có kiểm soát.

### 5.3. Budget theo tenant và workload

Không nên để một tenant chiếm toàn bộ pool chỉ vì họ gửi nhiều query hợp lệ.

Có thể áp dụng:

- Per-user và per-tenant concurrency.
- Rate limit theo operation.
- Workload class: interactive, batch, admin.
- Queue riêng hoặc weighted fair scheduling.
- Daily compute quota.
- Priority có giới hạn.
- Admission control theo tải hiện tại.

Quota cần tránh starvation cho workload quan trọng và có cơ chế quan sát khi request bị throttled.

## 6. Timeout, deadline và cancellation

Timeout chỉ hữu ích khi nó dừng được computation hoặc giải phóng tài nguyên.

Cần phân biệt:

- Client timeout: client ngừng chờ response.
- Request deadline: hệ thống xác định request không còn hữu ích sau mốc.
- Engine timeout: query/solver có giới hạn thời gian riêng.
- Cancellation: tín hiệu được truyền tới computation đang chạy.
- Cleanup: connection, transaction, buffer và worker được giải phóng.

Client đóng socket không phải lúc nào cũng bảo đảm database dừng query ngay lập tức.

### 6.1. Truyền deadline xuyên hệ thống

Nếu API có deadline 2 giây, service không nên gửi query mới với timeout 30 giây rồi tiếp tục giữ worker sau khi client đã bỏ request.

Truyền deadline hoặc remaining budget qua các layer:

~~~text
API deadline
    |
    v
Application remaining budget
    |
    +--> Database statement timeout
    |
    +--> Solver time limit
    |
    +--> External call timeout
    |
    v
Cancellation and cleanup
~~~

Mỗi downstream timeout nên nhỏ hơn hoặc bằng remaining budget, có chừa thời gian cho cleanup và trả response.

### 6.2. Cancellation cần cooperative support

Engine nên kiểm tra cancellation tại các điểm an toàn:

- Giữa batch.
- Sau một số node/assignment.
- Trước operator đắt tiền tiếp theo.
- Khi nhận tín hiệu từ runtime.
- Trước khi ghi output hoặc commit.

Nếu computation không kiểm tra cancellation, request có thể timeout ở tầng ngoài nhưng worker vẫn tiếp tục chiếm CPU.

### 6.3. Không nuốt lỗi timeout

Timeout phải được phân biệt với:

- Không có kết quả.
- UNSAT.
- Query trả 0 row.
- Lỗi cú pháp.
- Lỗi kết nối.
- Internal failure.

API nên trả status và error code riêng, kèm thông tin giới hạn nào đã bị chạm nếu có thể tiết lộ an toàn.

## 7. Tìm kiếm nghiệm lớn và độ phức tạp của constraint solving

Constraint solver tìm assignment thỏa một tập điều kiện. Với một số lớp bài toán, số khả năng có thể tăng theo hàm mũ hoặc tổ hợp khi số biến và miền giá trị tăng.

Ví dụ mỗi biến Boolean có hai giá trị. Với n biến, số assignment tiềm năng là 2^n trước khi xét pruning.

Với biến nguyên có miền kích thước d, n biến độc lập có thể có d^n tổ hợp. Solver hiện đại dùng propagation, branching, learning và heuristic để tránh duyệt hết, nhưng không có bảo đảm mọi model đều giải nhanh.

### 7.1. Các nguồn làm solver đắt

- Nhiều biến.
- Miền biến rộng hoặc không bị chặn.
- Ràng buộc phi tuyến.
- Nhiều điều kiện phụ thuộc lẫn nhau.
- Objective optimization khó.
- Symmetry tạo nhiều nghiệm tương đương.
- Constraint yếu nên pruning ít.
- Encoding lớn hoặc sinh quá nhiều clause.
- Model có cấu trúc khó với solver đã chọn.

### 7.2. Kích thước model không chỉ là số dòng

Một model 20 dòng có thể biểu diễn một miền rất lớn. Ngược lại, model nhiều constraint tuyến tính có thể giải nhanh nếu cấu trúc phù hợp.

Cần đo:

- Số biến theo từng loại.
- Kích thước domain.
- Số constraint.
- Số literal/clause hoặc biểu diễn nội bộ.
- Độ sâu dependency.
- Số objective.
- Solver state và số branch.
- Thời gian propagation/search.

### 7.3. SAT, UNSAT và UNKNOWN

Không được diễn giải mọi trường hợp solver không trả nghiệm là UNSAT.

| Trạng thái | Ý nghĩa |
|---|---|
| SAT | Đã tìm được assignment thỏa ràng buộc |
| UNSAT | Đã chứng minh không có assignment trong model |
| UNKNOWN | Solver chưa xác định được |
| TIMEOUT | Hết ngân sách thời gian trước khi có kết luận |
| RESOURCE_LIMIT | Chạm giới hạn bộ nhớ/step/branch |
| ERROR | Model hoặc solver execution gặp lỗi |

Timeout không chứng minh bài toán vô nghiệm. API cần giữ rõ termination reason.

## 8. Giới hạn miền tìm kiếm và ngân sách solver

Một solver service nhận model từ người dùng cần giới hạn trước và trong khi chạy.

### 8.1. Giới hạn đầu vào

Có thể đặt:

- Số biến tối đa.
- Domain size tối đa.
- Số constraint tối đa.
- Độ dài expression.
- Số function hoặc operator.
- Kích thước objective.
- Số nghiệm được yêu cầu.
- Độ sâu AST.
- Số lượng model được queue.

Các giá trị giới hạn nên dựa trên benchmark và năng lực hạ tầng, không dùng một con số chung cho mọi loại solver.

### 8.2. Giới hạn runtime

Đặt:

- Time limit.
- Memory limit.
- Conflict/branch/step budget nếu solver hỗ trợ.
- Số nghiệm tối đa.
- Cancellation.
- Per-tenant concurrency.
- Worker isolation.

Nếu solver chạy native code hoặc có thể không dừng nhanh, process isolation với OS/container resource limit có thể cần thiết. Chỉ dùng thread interrupt không bảo đảm dừng được mọi thư viện solver.

### 8.3. Chặn miền vô hạn hoặc không có bound

Một biến nguyên không có upper/lower bound có thể làm search hoặc optimization khó kiểm soát.

Nếu nghiệp vụ cho phép, đặt bound rõ. Nếu không thể đặt bound, cần chọn solver và semantics hỗ trợ miền đó, đồng thời có budget và termination status rõ ràng.

Không tự ý cắt miền rồi báo kết quả như thể đã giải toàn bộ bài toán. Nếu dùng bounded approximation, output phải nêu giới hạn và completeness bị ảnh hưởng.

## 9. Làm model solver dễ giải hơn

Tối ưu model có thể giảm chi phí mà vẫn giữ semantics.

### 9.1. Domain reduction

Giảm miền biến bằng các quy tắc nghiệp vụ hợp lệ.

Ví dụ nếu số lượng sản phẩm phải nằm trong [0, 500], khai báo bound giúp solver không cần xem xét các giá trị ngoài miền.

Không đặt bound dựa trên phỏng đoán nếu có thể loại bỏ nghiệm hợp lệ.

### 9.2. Constraint propagation

Constraint mạnh và rõ có thể giúp solver loại giá trị không thể tham gia nghiệm.

Ví dụ thay vì chỉ nói x + y <= 100, nếu nghiệp vụ biết x và y không âm và tổng phải bằng 100, hãy mô hình hóa đầy đủ các điều kiện đã được xác nhận.

### 9.3. Symmetry breaking

Nếu nhiều biến tương đương về semantics, solver có thể khám phá nhiều nghiệm chỉ khác hoán vị. Symmetry-breaking constraint có thể loại nghiệm tương đương.

Phải chứng minh điều kiện symmetry-breaking không loại mất mọi đại diện của một lớp nghiệm hợp lệ.

### 9.4. Decomposition

Một model có thể chia thành phần độc lập hoặc theo miền:

- Giải subproblem độc lập.
- Dùng kết quả trung gian làm bound.
- Chia theo component của graph.
- Giải feasibility trước rồi optimization sau.

Decomposition chỉ đúng khi quan hệ giữa các phần được xử lý đầy đủ. Chia model tùy tiện có thể làm mất ràng buộc liên miền.

### 9.5. Incremental solving

Nếu model mới chỉ thay đổi một phần, incremental solver có thể tái sử dụng learned state hoặc base constraints. Nhưng cần quản lý lifecycle và bảo đảm không tái sử dụng state giữa tenant hoặc model không tương thích.

## 10. Tìm nhiều nghiệm cũng cần giới hạn

Một request có thể yêu cầu trả mọi nghiệm. Nếu số nghiệm rất lớn hoặc vô hạn, output và thời gian tìm kiếm có thể không giới hạn thực tế.

Nên hỗ trợ:

- Max solutions.
- Page/batch solutions nếu solver cho phép.
- First solution hoặc best solution.
- Objective và time budget.
- Cancellation.
- Giới hạn kích thước serialized result.

Nếu trả k nghiệm đầu tiên, cần nói rõ đó là một phần kết quả, không phải toàn bộ tập nghiệm. Nếu solver tìm nghiệm tối ưu, cần phân biệt incumbent solution với optimality proof.

## 11. Regex và nguy cơ ReDoS

Regular expression là một DSL nhỏ để mô tả pattern chuỗi. Nhiều regex engine dùng backtracking để thử các cách khớp khác nhau.

Với một số pattern có nhiều nhánh hoặc repetition chồng lấn, một input không khớp có thể khiến engine thử rất nhiều cách phân chia trước khi kết luận thất bại. Đây là catastrophic backtracking.

Nếu regex được áp dụng lên input do người dùng kiểm soát, attacker có thể cung cấp chuỗi làm computation kéo dài và chiếm CPU. Rủi ro này thường gọi là Regular Expression Denial of Service (ReDoS).

### 11.1. Vì sao backtracking có thể bùng nổ?

Giả sử pattern có các phần lặp có thể tiêu thụ cùng một ký tự theo nhiều cách. Engine có thể thử nhiều cách chia chuỗi thành các đoạn phù hợp. Khi chuỗi gần khớp nhưng thất bại ở cuối, engine có thể phải quay lui qua nhiều nhánh.

Số đường thử có thể tăng rất nhanh theo độ dài input. Vì vậy, chỉ nhìn regex ngắn hay dài không đủ để đánh giá chi phí.

### 11.2. Ví dụ pattern cần tránh

Một pattern minh họa thường được dùng để giải thích ambiguous nested repetition là:

~~~regex
^(a+)+$
~~~

Với input gồm một dãy ký tự a dài rồi kết thúc bằng một ký tự không phù hợp, một backtracking engine có thể thử nhiều cách chia dãy a giữa các repetition trước khi thất bại.

Ví dụ này dùng để nhận diện cấu trúc nguy hiểm trong code review và test phòng thủ. Không nên dùng pattern kiểu này trên input không giới hạn.

### 11.3. Pattern risk factors

Cần review kỹ:

- Nested quantifier.
- Alternation có prefix chồng lấn.
- Repetition trên nhóm có nhiều cách match.
- Lookaround phức tạp.
- Backreference.
- Pattern được ghép từ input người dùng.
- Input rất dài hoặc có suffix gần khớp.

Không phải mọi nested quantifier đều chắc chắn gây vấn đề; cần xem grammar và engine cụ thể. Nhưng các cấu trúc mơ hồ nên được kiểm tra trước khi dùng trên dữ liệu không đáng tin cậy.

## 12. Phòng vệ với regex

### 12.1. Ưu tiên pattern đơn giản

Nếu có thể dùng parser, tokenizer hoặc kiểm tra định dạng theo từng bước, không nên ép toàn bộ grammar vào một regex phức tạp.

Giảm ambiguity bằng cách:

- Dùng character class cụ thể.
- Tránh nested repetition không cần thiết.
- Tránh alternation có phần đầu chồng lấn.
- Neo pattern khi cần match toàn chuỗi.
- Tách pattern lớn thành các bước có giới hạn.
- Giới hạn input length trước khi match.

### 12.2. Chọn regex engine có thời gian tuyến tính khi phù hợp

Một số engine như RE2 được thiết kế để tránh catastrophic backtracking và cung cấp giới hạn độ phức tạp tốt hơn cho tập tính năng được hỗ trợ.

Trade-off là các tính năng như backreference hoặc một số lookaround có thể không được hỗ trợ. Cần kiểm tra compatibility trước khi chuyển engine.

Trong Java, có thể cân nhắc RE2/J cho pattern đến từ người dùng nếu tập cú pháp được hỗ trợ đáp ứng nhu cầu. Không nên giả định mọi regex engine có semantics và feature giống java.util.regex.

### 12.3. Giới hạn pattern và input

Đặt giới hạn cho:

- Pattern length.
- Input length.
- Số lần match trên một request.
- Số pattern được compile.
- Cache size của compiled pattern.
- CPU/time budget ở tầng thực thi.

Giới hạn input length là một lớp phòng vệ hữu ích nhưng không thay thế lựa chọn engine và review pattern. Một input ngắn vẫn có thể gây chi phí lớn với pattern xấu.

### 12.4. Timeout không phải lúc nào cũng đủ

Java java.util.regex không cung cấp timeout per-match trực tiếp. Chạy matcher trong Future rồi gọi cancel(true) không bảo đảm computation dừng ngay, vì engine không nhất thiết kiểm tra interrupt trong quá trình backtracking.

Nếu phải xử lý regex không đáng tin cậy:

- Ưu tiên engine có complexity bound phù hợp.
- Giới hạn pattern và input.
- Chạy trong worker/process có CPU và memory limit nếu cần.
- Có deadline và cancellation ở boundary.
- Không để một thread bị kẹt giữ tài nguyên không giới hạn.

Không dựa vào một timeout ở client để bảo vệ CPU của server.

## 13. Regex do người dùng cung cấp và regex do hệ thống sinh

Hai trường hợp có threat model khác nhau.

**Regex do hệ thống định nghĩa** vẫn cần review và test vì input có thể rất lớn hoặc có hình dạng bất thường.

**Regex do người dùng cung cấp** cần kiểm tra quyền và chi phí chặt hơn:

- Giới hạn kích thước pattern.
- Giới hạn tính năng cú pháp.
- Kiểm tra hoặc compile trong môi trường an toàn.
- Chọn engine có bound phù hợp.
- Giới hạn input.
- Giới hạn số lần match.
- Áp dụng per-user quota.
- Theo dõi timeout và CPU usage.

Nếu hệ thống tự tạo regex từ input, hãy escape literal đúng cách thay vì nối input trực tiếp vào pattern. Khi mục tiêu là tìm substring literal, dùng API tìm chuỗi thay vì regex nếu có thể.

## 14. Giới hạn chi phí trong DSL và query builder

Một DSL có thể làm người dùng dễ viết query, nhưng cũng cần kiểm soát khả năng biểu đạt.

Ví dụ query DSL có thể cho phép:

~~~text
from Order
where status == PAID
  and total >= 1000
select id, total
limit 100
~~~

Engine nên kiểm tra:

- Entity và field có nằm trong allowlist không?
- Có filter hoặc partition restriction bắt buộc không?
- Số join có vượt policy không?
- Sort/group key có được phép không?
- Limit có trong range không?
- Function có cost profile không?
- Expression depth và node count có hợp lý không?
- Query estimate có vượt budget không?

### 14.1. Không thực thi code tùy ý

Không chuyển DSL text thành Java, shell hoặc SQL string rồi eval tùy tiện.

Hãy parse thành AST giới hạn, resolve symbol qua schema, kiểm tra kiểu và quyền, rồi dịch sang parameterized query hoặc interpreter có kiểm soát.

### 14.2. Function registry có cost metadata

Một DSL có thể đăng ký function với metadata:

| Function | Đặc tính | Chính sách |
|---|---|---|
| lower(text) | Chi phí theo độ dài chuỗi | Giới hạn input |
| lookupCustomer(id) | I/O bên ngoài | Timeout, quota, cache |
| regexMatch(pattern, text) | Có thể đắt | Engine an toàn, giới hạn pattern/input |
| graphReachable(node) | Phụ thuộc số node/edge | Traversal budget |
| solve(model) | Search cost | Variable/time/memory budget |

Nếu function có side effect hoặc gọi service, cần phân biệt rõ với expression thuần. Optimizer không được tùy tiện reorder, cache hoặc loại bỏ effectful call.

## 15. Resource governance xuyên suốt pipeline

Giới hạn chỉ ở API là chưa đủ nếu downstream không nhận deadline hoặc có queue không giới hạn.

Một pipeline có thể áp dụng nhiều tầng:

~~~text
Ingress
  |
  +--> Authentication / tenant quota
  |
  +--> Input size and syntax limits
  |
  +--> Static complexity analysis
  |
  +--> Admission control
  |
  +--> Bounded queue
  |
  +--> Engine execution budget
  |
  +--> Cancellation / cleanup
  |
  +--> Result size limit
~~~

Mỗi tầng có thể từ chối sớm khi biết request không thể đáp ứng policy.

### 15.1. Bounded queue

Queue không giới hạn chỉ chuyển quá tải từ CPU sang memory. Khi producer gửi nhanh hơn consumer, backlog tăng và giữ payload lâu.

Dùng bounded queue, queue wait deadline và backpressure. Khi đầy, từ chối hoặc điều tiết producer theo contract thay vì tiếp tục nhận vô hạn.

### 15.2. Fairness và isolation

Một request đắt không nên làm nghẽn mọi tenant. Có thể dùng:

- Per-tenant concurrency.
- Worker pool riêng cho solver hoặc regex.
- CPU/memory quota.
- Weighted scheduling.
- Circuit breaker cho dependency.
- Bulkhead giữa workload interactive và batch.

Isolation phải được kiểm tra cả trong failure path. Worker bị timeout cần được giải phóng trước khi nhận request tiếp theo.

### 15.3. Graceful degradation

Nếu hệ thống có thể trả kết quả một phần, phải thể hiện rõ trạng thái incomplete và lý do.

Ví dụ:

- Query bị giới hạn rows scanned.
- Solver trả một incumbent nhưng chưa chứng minh optimality.
- Graph traversal dừng tại node budget.
- Search trả top results trước khi deadline.

Không biến kết quả một phần thành kết quả hoàn chỉnh trong API hoặc báo cáo.

## 16. Quan sát chi phí và phát hiện abuse

Theo dõi theo loại workload và tenant:

- Query latency và timeout rate.
- Rows scanned/returned.
- Join cardinality và spill bytes.
- Query queue wait.
- Solver variables, constraints, branches và termination reason.
- Regex pattern length, input length, match duration.
- CPU time và memory peak.
- Cancellation requested/completed.
- Rejected request theo quota.
- Queue depth và worker utilization.

Không log raw sensitive input hoặc regex chứa dữ liệu riêng tư nếu không cần thiết. Có thể ghi fingerprint, length, error category và protected reference.

### 16.1. Phân biệt workload đắt hợp lệ với abuse

Một báo cáo phân tích lớn có thể hợp lệ nhưng cần chạy ở batch pool. Một tenant gửi hàng nghìn truy vấn lặp lại có thể là bug hoặc abuse.

Kết hợp:

- Identity và tenant.
- Workload class.
- Request rate.
- Cost estimate.
- Actual resource consumption.
- Historical baseline.
- Error/retry pattern.

Rate limit chỉ theo số request có thể không đủ: một request rất đắt có thể tiêu thụ nhiều tài nguyên hơn hàng nghìn request nhỏ.

### 16.2. Alert theo tài nguyên và tác động

Alert nên phản ánh:

- CPU saturation.
- Memory pressure.
- Database connection exhaustion.
- Spill vượt baseline.
- Solver timeout tăng.
- Regex match duration bất thường.
- Queue age tăng.
- Cancellation không hoàn tất.
- Latency của workload khác bị ảnh hưởng.

## 17. Kiểm thử bảo mật và giới hạn tài nguyên

Test correctness không chứng minh hệ thống chống được resource exhaustion. Cần test riêng về giới hạn và failure behavior.

### 17.1. Query tests

- Query scan lớn bị từ chối hoặc dừng theo budget.
- Join cardinality bất thường không làm memory tăng không giới hạn.
- Recursive query có cycle bị giới hạn.
- Result byte limit hoạt động.
- Cancellation giải phóng connection và transaction.
- Một tenant không vượt concurrency quota.
- Parameterization ngăn input thay đổi cấu trúc query.

### 17.2. Solver tests

- Model có domain quá rộng bị từ chối hoặc giới hạn.
- Time limit trả TIMEOUT/UNKNOWN đúng nghĩa.
- Memory limit không làm sập process chính.
- Max solution count dừng việc liệt kê đúng lúc.
- Cancellation dừng worker.
- SAT/UNSAT không bị nhầm với timeout.
- Bounded approximation không bị báo là complete.

### 17.3. Regex tests

- Pattern length limit.
- Input length limit.
- Pattern có ambiguity bị từ chối hoặc chạy trên engine có bound.
- Match failure trên input gần khớp không chiếm CPU quá mức.
- Cache compiled pattern có eviction và size limit.
- Timeout/cancellation behavior được kiểm tra với engine thực tế.

Không nên chạy test ReDoS cực lớn trên shared CI worker không có isolation. Dùng input giới hạn và môi trường đo có quota.

### 17.4. Load và stress test

Tạo workload theo nhiều cấp:

- Một request bình thường.
- Nhiều request đồng thời.
- Một request đắt cạnh tranh với request nhỏ.
- Nhiều tenant cùng tải.
- Dependency chậm.
- Cancellation giữa computation.
- Queue đạt capacity.

Mục tiêu là xác minh hệ thống giữ được giới hạn và fairness, không chỉ đo throughput tối đa.

## 18. Checklist review đặc tả đắt

Trước khi cho query, solver model hoặc regex chạy với dữ liệu không đáng tin cậy, hãy hỏi:

- Ai có quyền gửi đặc tả?
- Có allowlist entity, field, operator và function không?
- Có giới hạn kích thước source và AST không?
- Có estimate chi phí trước execution không?
- Có deadline, CPU và memory budget không?
- Có result size và intermediate state limit không?
- Có bounded queue và per-tenant quota không?
- Có cancellation tới engine thật không?
- Có cleanup connection, transaction và worker không?
- Có báo rõ partial result, timeout và unknown status không?
- Có log/metric để nhận diện workload đắt không?
- Có regression test cho input gây cạn tài nguyên không?

## 19. Những hiểu lầm thường gặp

**"Query hợp lệ thì database phải chạy được."** Không đúng. Cú pháp hợp lệ không bảo đảm chi phí hợp lý hoặc nằm trong ngân sách.

**"LIMIT 100 làm query luôn rẻ."** Không đúng. Engine có thể scan, join hoặc sort lượng dữ liệu lớn trước khi giới hạn output.

**"Thêm index luôn giải quyết query đắt."** Không đúng. Index có chi phí ghi, có thể không chọn lọc hoặc không phù hợp plan.

**"Client timeout đồng nghĩa database đã dừng."** Không đúng. Cần truyền cancellation và xác minh engine giải phóng tài nguyên.

**"Solver không tìm được nghiệm nghĩa là UNSAT."** Không đúng. Có thể timeout, UNKNOWN hoặc resource limit.

**"Giới hạn số constraint là đủ."** Không đủ. Domain size, loại constraint, branching và objective ảnh hưởng lớn tới độ khó.

**"Mọi regex ngắn đều an toàn."** Không đúng. Cấu trúc ambiguity có thể gây backtracking lớn dù pattern ngắn.

**"Future.cancel(true) bảo đảm dừng Java regex."** Không đúng. java.util.regex không cung cấp timeout per-match và matcher không nhất thiết phản hồi interrupt trong lúc backtracking.

**"Chỉ cần rate limit theo request."** Không đủ. Chi phí mỗi request có thể chênh lệch rất lớn.

**"Timeout rồi trả kết quả hiện có là được."** Không đúng nếu API không đánh dấu incomplete. Consumer có thể hiểu nhầm kết quả một phần là đầy đủ.

**"Có thể chạy replay trên production để kiểm tra."** Không an toàn nếu query, solver hoặc workflow tạo side effect. Dùng sandbox, dry-run hoặc fake sink.

## 20. Quy trình triển khai giới hạn tài nguyên

1. **Xác định threat model**: ai gửi query, solver model hoặc regex và họ có quyền gì?
2. **Định nghĩa workload class**: interactive, batch, internal hoặc privileged.
3. **Đặt input limits**: source length, AST nodes, joins, variables, domains, pattern và input length.
4. **Phân tích cost**: static estimate, query plan, model metrics hoặc regex policy.
5. **Thiết lập budget**: wall time, CPU, memory, rows, branches, result bytes và concurrency.
6. **Admission control**: từ chối hoặc xếp hàng theo quota và tải hiện tại.
7. **Truyền deadline**: từ API tới database, solver và external dependency.
8. **Thực hiện cancellation**: dừng computation và cleanup tài nguyên.
9. **Cô lập workload**: worker pool, process hoặc resource group phù hợp.
10. **Định nghĩa partial result**: status, completeness và termination reason.
11. **Quan sát vận hành**: cost, timeout, queue, spill và resource peak.
12. **Kiểm thử abuse**: query lớn, model khó, regex rủi ro và concurrency.
13. **Review định kỳ**: cập nhật budget theo dữ liệu production và năng lực hạ tầng.

## Kết luận

Truy vấn đắt, constraint model có không gian tìm kiếm lớn và regex gây catastrophic backtracking đều có thể làm cạn tài nguyên dù đặc tả hợp lệ về cú pháp. Đây là vấn đề availability cần được xử lý trong thiết kế engine, API và ranh giới tin cậy.

Với query, cần kiểm tra cardinality, join, sort, recursion và đặt ngân sách cho scan, memory, I/O, result size cùng concurrency. Với solver, cần giới hạn biến, domain, constraint, thời gian, bộ nhớ và số nghiệm; đồng thời phân biệt SAT/UNSAT với UNKNOWN hoặc TIMEOUT. Với regex, cần tránh ambiguity gây backtracking, giới hạn pattern/input và ưu tiên engine có complexity bound phù hợp khi pattern không đáng tin cậy.

Một timeout ở client hoặc LIMIT ở query không đủ để bảo vệ hệ thống. Giới hạn phải được truyền tới engine, cancellation phải dừng computation thật, queue phải có capacity và worker cần được cô lập. Hãy đo chi phí, kiểm thử failure path và báo rõ kết quả incomplete để một đặc tả khai báo không thể vô tình hoặc cố ý chiếm hết tài nguyên của các workload khác.
