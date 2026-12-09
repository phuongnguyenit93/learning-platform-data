# Xác định kết quả cần đạt trước khi chọn công cụ khai báo

Khi thiết kế một giải pháp khai báo, câu hỏi đầu tiên không nên là “nên dùng SQL, Java Stream, DSL hay rule engine?”. Câu hỏi cần trả lời trước là “hệ thống phải tạo ra kết quả nào, trong điều kiện nào, và làm sao biết kết quả đó đúng?”. Nếu chọn công cụ trước khi làm rõ kết quả, nhóm rất dễ ép bài toán vào mô hình quen thuộc: dùng SQL cho mọi thứ vì dữ liệu nằm trong database, dùng stream vì đang viết Java, hoặc xây DSL dù chỉ cần một vài điều kiện cố định.

Lập trình khai báo cho phép mô tả tập kết quả, quy tắc, quan hệ hoặc trạng thái mong muốn; engine lựa chọn cách thực thi. Nhưng mỗi mô hình có semantics và giới hạn riêng. SQL có NULL logic, bag semantics và transaction; Java Stream có encounter order, laziness và terminal operation; logic/constraint mô tả quan hệ và miền nghiệm; DSL cần grammar, type system và evaluator; desired-state controller hoạt động theo vòng reconcile và có thể hội tụ bất đồng bộ. Một thiết kế tốt phải bắt đầu từ outcome và hợp đồng, sau đó mới chọn biểu diễn phù hợp.

Bài viết đưa ra phương pháp review thiết kế theo hướng outcome-first. Ta xác định stakeholder, kết quả quan sát được, invariant, phạm vi dữ liệu, workload, thời gian, thứ tự, side effects, lỗi và yêu cầu vận hành. Từ đó đánh giá công cụ theo bản chất bài toán, xem xét kiến trúc kết hợp, thử nghiệm giả thuyết quan trọng và ghi lại quyết định thiết kế có thể kiểm chứng.

## 1. Bắt đầu bằng kết quả, không bắt đầu bằng công nghệ

Một đề xuất thiết kế thường mở đầu bằng tên công nghệ: “chúng ta sẽ chuyển sang SQL”, “dùng Java Stream” hoặc “xây một DSL”. Cách mở đầu đó chưa nói rõ vấn đề cần giải quyết.

Hãy mô tả kết quả theo ngôn ngữ của người sử dụng:

- Người dùng hoặc hệ thống nào cần kết quả?
- Họ cần nhận được dữ liệu, quyết định hay trạng thái nào?
- Kết quả phải đúng tại thời điểm nào?
- Điều gì được phép xảy ra khi dữ liệu thiếu hoặc dependency lỗi?
- Hệ thống hiện tại chưa đáp ứng điều gì?
- Bằng chứng nào cho thấy giải pháp mới đã đáp ứng yêu cầu?

Ví dụ, “dùng stream để xử lý đơn hàng” là một lựa chọn triển khai. “Trong mỗi batch, tìm các đơn đã thanh toán, chưa bị hủy, tổng tiền dương; tính tổng theo khách hàng và trả kết quả trong 2 giây” là mô tả outcome có thể review.

### 1.1. Viết problem statement ngắn

Một problem statement tốt gồm:

1. Người hoặc hệ thống đang gặp vấn đề.
2. Kết quả hiện tại và khoảng cách so với mong muốn.
3. Tác động nếu không giải quyết.
4. Ranh giới của vấn đề đang xem xét.

Ví dụ:

~~~text
Nhân viên vận hành cần biết tổng số đơn đã thanh toán theo khách hàng
trong mỗi ngày. Báo cáo hiện tại đọc nhiều bảng và thường cập nhật chậm.
Thiết kế mới cần trả kết quả nhất quán theo ngày nghiệp vụ, xử lý đơn
đến muộn theo chính sách rõ ràng và có thể đối chiếu với dữ liệu nguồn.
~~~

Problem statement không cần nhắc đến SQL hoặc framework.

### 1.2. Phân biệt outcome với output

Output là thứ hệ thống phát ra, ví dụ JSON, danh sách Order hoặc số đếm. Outcome là kết quả có ý nghĩa đối với người dùng, ví dụ nhân viên có thể phát hiện đơn chưa thanh toán trước khi đóng ngày.

Một output đúng định dạng nhưng không giúp người dùng đạt mục tiêu vẫn có thể là thiết kế sai.

## 2. Xác định stakeholder và người sở hữu kết quả

Một hệ thống thường có nhiều stakeholder với tiêu chí thành công khác nhau.

| Stakeholder | Mối quan tâm |
|---|---|
| Người dùng nghiệp vụ | Kết quả có phản ánh đúng quy tắc không? |
| Consumer/API client | Schema, latency và compatibility có ổn định không? |
| Data owner | Nguồn dữ liệu, lineage, quality và retention ra sao? |
| Developer | Quy tắc có dễ đọc, test và thay đổi không? |
| Operator/SRE | Có thể quan sát, phục hồi và giới hạn tài nguyên không? |
| Security/compliance | Ai được đọc, sửa policy và xem dữ liệu? |
| Product owner | Outcome có đo được và có đúng phạm vi ưu tiên không? |

### 2.1. Có một owner cho từng quyết định

Người review kỹ thuật có thể đánh giá cách triển khai, nhưng không nên tự quyết định ý nghĩa nghiệp vụ chưa rõ. Ví dụ, “đơn đến muộn” được tính vào ngày nào là quyết định nghiệp vụ cần owner xác nhận.

### 2.2. Consumer cũng là stakeholder

Một query có thể trả đúng dữ liệu nhưng đổi tên field, thứ tự hoặc semantics của NULL khiến consumer cũ lỗi. Review cần nhận diện tất cả consumer, kể cả batch job và integration ít chạy.

### 2.3. Ghi nhận xung đột ưu tiên

Nghiệp vụ có thể muốn kết quả gần real-time, trong khi compliance yêu cầu audit đầy đủ và data platform chỉ cập nhật theo batch. Đừng che xung đột bằng một lựa chọn công nghệ. Hãy đưa trade-off ra để owner quyết định.

## 3. Biến outcome thành tiêu chí chấp nhận quan sát được

Một kết quả cần có tiêu chí để xác nhận. Tránh câu như “nhanh”, “ổn định”, “đúng” hoặc “dễ mở rộng” nếu chưa định nghĩa cách đo.

Ví dụ:

| Thuộc tính | Tiêu chí có thể kiểm tra |
|---|---|
| Correctness | Mọi đơn thỏa điều kiện đều xuất hiện đúng một lần trong báo cáo |
| Freshness | Báo cáo phản ánh dữ liệu đã ingest đến watermark được công bố |
| Latency | 95% truy vấn hoàn tất trong 2 giây với workload mục tiêu |
| Availability | Báo cáo có thể được tạo trong cửa sổ vận hành đã cam kết |
| Auditability | Mỗi kết quả truy ngược được tới policy version và data snapshot |
| Safety | Người dùng chỉ xem được tenant mà họ được cấp quyền |

Các con số trong ví dụ phải được xác nhận theo workload thực tế; chúng không phải mặc định chung.

### 3.1. Định nghĩa success metric và guardrail

Success metric đo mục tiêu chính, ví dụ thời gian tạo báo cáo. Guardrail bảo vệ các thuộc tính không được hy sinh, ví dụ không tăng tỷ lệ mất hàng hoặc không vượt ngân sách memory.

### 3.2. Xác định cách đo

Ghi rõ:

- metric hoặc test nào đo tiêu chí;
- nguồn đo ở đâu;
- khoảng thời gian và cohort;
- baseline hiện tại;
- ngưỡng pass/fail;
- ai xác nhận kết quả.

### 3.3. Không dùng benchmark thay cho acceptance test

Benchmark nhanh hơn không chứng minh outcome nghiệp vụ đúng. Cần cả kiểm thử semantics và đo hiệu năng.

## 4. Xác định phạm vi và những gì không thuộc bài toán

Một thiết kế khó review nếu không rõ ranh giới.

Hãy ghi:

- chức năng nào nằm trong phạm vi;
- nguồn dữ liệu nào được tin cậy;
- consumer nào nhận output;
- hệ thống nào sở hữu state;
- side effect nào được phép;
- trường hợp nào được xử lý ở hệ thống khác;
- giới hạn hoặc giả định nào được chấp nhận.

Ví dụ, báo cáo doanh thu có thể chỉ đọc dữ liệu đã commit và không chịu trách nhiệm sửa trạng thái thanh toán. Nếu nhóm không ghi ranh giới này, người review có thể kỳ vọng query xử lý cả reconciliation.

### 4.1. Ranh giới dữ liệu

Chỉ rõ nguồn dữ liệu có thẩm quyền, replica, cache hay projection. Nếu nhiều nguồn có thể khác nhau, xác định precedence và freshness.

### 4.2. Ranh giới trách nhiệm

Phân biệt ai xác thực input, ai áp dụng policy, ai ghi kết quả và ai gửi notification. Một module không nên âm thầm nhận thêm trách nhiệm chỉ vì nó đang có sẵn dữ liệu.

### 4.3. Phạm vi loại trừ phải có lý do

Ghi rõ các trường hợp chưa xử lý và rủi ro còn lại. “Ngoài phạm vi” không có nghĩa là trường hợp đó không tồn tại.

## 5. Mô hình hóa dữ liệu và miền giá trị

Trước khi chọn công cụ, review hình dạng dữ liệu và những giá trị hợp lệ.

### 5.1. Entity, event, fact hay state?

- **Entity:** đối tượng có identity và vòng đời, như Order.
- **Event:** điều đã xảy ra, như PaymentReceived.
- **Fact:** dữ kiện được dùng để đánh giá một quy tắc.
- **State:** trạng thái hiện tại được quản lý, như replicas mong muốn.

Một bài toán có thể cần nhiều loại. Query lịch sử event khác với đọc state hiện tại; desired state khác với event mô tả thay đổi.

### 5.2. Kiểu, đơn vị và nullability

Với mỗi field, ghi:

- kiểu logic;
- đơn vị;
- miền giá trị;
- có thể thiếu hay không;
- có thể null hay không;
- default có ý nghĩa gì;
- độ chính xác và rounding.

BigDecimal không tự cho biết số tiền là VND hay USD. Instant không tự cho biết timestamp là event time hay processing time.

### 5.3. Phân biệt absent, null và giá trị mặc định

Trong API cập nhật, absent có thể nghĩa là giữ nguyên, null có thể nghĩa là xóa, còn empty string có thể là giá trị thật. Nếu gộp ba trường hợp này, engine có thể áp dụng sai policy.

### 5.4. Cardinality và duplicate

Xác định key nào duy nhất, quan hệ một-nhiều và duplicate có ý nghĩa gì. SQL mặc định có thể giữ duplicate; một số logic xử lý theo set. Chọn semantics trước khi chọn backend.

## 6. Xác định invariant và constraint

Invariant mô tả điều phải luôn đúng. Constraint giới hạn các trạng thái hoặc kết quả hợp lệ.

Ví dụ:

- một order chỉ có một trạng thái cuối cùng;
- tổng phân bổ không vượt ngân sách;
- một tài nguyên không được cấp cho hai tenant cùng lúc;
- mọi event đã commit phải có event id duy nhất;
- ngày kết thúc phải lớn hơn ngày bắt đầu.

### 6.1. Phân biệt rule và invariant

Rule có thể quyết định một trường hợp cụ thể, ví dụ đơn VIP được ưu tiên. Invariant là điều không được vi phạm ở mọi trạng thái, ví dụ không phân bổ quá năng lực.

### 6.2. Tìm constraint mâu thuẫn

Một tập điều kiện có thể không có nghiệm. Với miền nhỏ, thử liệt kê; với miền lớn, dùng solver. Nếu không có nghiệm, cần biết đó là lỗi mô hình hay một trạng thái thực sự không thể đạt.

### 6.3. Invariant phải kiểm tra được

Mỗi invariant nên có assertion, database constraint, property test, monitor hoặc validation tại boundary. Một câu trong tài liệu mà không có cơ chế xác nhận rất dễ bị quên.

### 6.4. Phân biệt hard constraint và preference

Hard constraint không được vi phạm. Preference là điều muốn tối ưu nhưng có thể không đạt trong một số tình huống. Không biến preference thành hard constraint nếu nghiệp vụ cho phép fallback.

## 7. Xác định semantics trước khi chọn engine

Hai biểu thức nhìn giống nhau có thể khác semantics giữa các môi trường.

Review cần trả lời:

- NULL có thể xuất hiện không và được hiểu ra sao?
- Kết quả là set, bag hay sequence?
- Có bảo đảm thứ tự không?
- Function có thuần và deterministic không?
- Có short-circuit không?
- Lỗi được ném, trả về hay ghi diagnostic?
- Kết quả có phụ thuộc thời gian hoặc context không?
- Có được chạy song song không?
- Có cần transaction hoặc snapshot consistency không?

### 7.1. SQL semantics

SQL có three-valued logic với TRUE, FALSE và UNKNOWN; query result thường giữ duplicate nếu không dùng DISTINCT; thứ tự chỉ được bảo đảm khi có ORDER BY. NULL, collation, timezone và transaction isolation đều ảnh hưởng kết quả.

### 7.2. Java Stream semantics

Java Stream có intermediate operation lazy và terminal operation kích hoạt việc tiêu thụ. Một số nguồn có encounter order; parallel execution có thể đổi thứ tự thực thi. Lambda có side effect có thể làm kết quả phụ thuộc cách chạy.

### 7.3. Logic và constraint semantics

Logic engine có thể tìm các fact suy ra từ rule; constraint solver tìm assignment thỏa miền và điều kiện, đôi khi tối ưu objective. Phải phân biệt không có nghiệm, chưa giải xong, có nghiệm và đã chứng minh tối ưu.

### 7.4. DSL semantics

DSL phải định nghĩa grammar, kiểu, operator, null behavior, function whitelist, error model và version. Không thể dựa vào tên operator để giả định nó giống SQL hoặc Java.

### 7.5. Desired-state semantics

Desired state mô tả trạng thái cần đạt. Controller có thể reconcile nhiều lần, actual state có độ trễ và cần chính sách drift, retry, ownership và idempotency.

## 8. Mô tả workload và quy mô

Lựa chọn công cụ phụ thuộc dữ liệu và tải thực tế.

Ghi lại:

- số lượng bản ghi hoặc event;
- tốc độ phát sinh;
- kích thước payload;
- cardinality của key;
- tỷ lệ duplicate và NULL;
- phân bố skew;
- số consumer đồng thời;
- tốc độ tăng dữ liệu;
- batch size hoặc cửa sổ xử lý;
- peak load và burst.

### 8.1. Batch hay stream?

Batch phù hợp khi có tập dữ liệu hữu hạn và có thể xử lý theo lịch. Stream phù hợp khi cần phản ứng với dữ liệu liên tục. Một yêu cầu “cập nhật mỗi phút” có thể là micro-batch chứ không nhất thiết cần engine streaming liên tục.

### 8.2. In-memory hay external engine?

Nếu dữ liệu nhỏ và nằm sẵn trong process, Java Stream có thể đủ. Nếu cần filter/join dữ liệu lớn gần nơi lưu trữ, database query thường tránh kéo toàn bộ dữ liệu qua mạng. Nếu cần state phân tán theo key và event time, cần engine có mô hình streaming phù hợp.

### 8.3. Đừng thiết kế theo peak chưa có bằng chứng

Overengineering làm tăng chi phí vận hành. Nhưng cũng không nên bỏ qua growth đã có dự báo. Ghi rõ baseline, growth assumption và ngưỡng phải xem xét lại thiết kế.

## 9. Xác định yêu cầu về thời gian và freshness

Thời gian là một phần của semantics.

### 9.1. Request time, processing time và event time

- Request time: lúc client yêu cầu kết quả.
- Processing time: lúc engine xử lý.
- Event time: lúc sự kiện thực sự xảy ra theo timestamp nguồn.

Không dùng lẫn các mốc này nếu outcome phụ thuộc ngày nghiệp vụ hoặc cửa sổ sự kiện.

### 9.2. Freshness và consistency

“Dữ liệu mới nhất” cần được định nghĩa: mới nhất đã commit, đã replicate, đã ingest hay đã qua watermark? Read replica có thể trễ; cache có thể giữ snapshot cũ.

### 9.3. Deadline và timeout

Ghi deadline cho kết quả và cách xử lý khi không kịp. Timeout không đồng nghĩa kết quả rỗng hoặc không có nghiệm.

### 9.4. Kết quả có thể thay đổi sau khi phát không?

Với event đến muộn hoặc dữ liệu được sửa, một aggregate có thể cần correction. Xác định consumer có chấp nhận update/retraction hay chỉ nhận kết quả cuối.

## 10. Xác định thứ tự, tính xác định và khả năng lặp lại

Một số outcome cần cùng input tạo cùng kết quả. Một số khác chấp nhận kết quả thay đổi theo thời gian hoặc state.

### 10.1. Determinism

Ghi rõ các nguồn không xác định:

- clock;
- random;
- iteration order;
- parallel completion;
- database row order;
- external service response;
- solver heuristic.

Nếu cần reproducibility, truyền clock/seed/context rõ ràng và lưu version của engine.

### 10.2. Ordering

Nếu consumer yêu cầu thứ tự, đưa sort key và tie-breaker vào contract. Không dựa vào thứ tự tự nhiên của database hoặc collection không ordered.

### 10.3. Idempotency

Nếu cùng request có thể được gửi lại, xác định key và semantics xử lý trùng. Idempotency đặc biệt quan trọng khi retry, replay event hoặc reconcile.

### 10.4. Replayability

Nếu cần tái hiện quyết định, phải giữ input hoặc reference tới snapshot, policy version, schema version và engine version theo thời hạn cần thiết.

## 11. Xác định side effects và transaction boundary

Đặc tả có thể thuần, nhưng engine thực thi thường phải tương tác với thế giới bên ngoài.

Hãy liệt kê:

- đọc database hoặc gọi API;
- ghi state;
- publish event;
- gửi notification;
- cấp hoặc thu hồi resource;
- cập nhật cache;
- ghi audit;
- thao tác không thể đảo ngược.

### 11.1. Tách quyết định khỏi hành động

Ví dụ, specification trả về APPROVE hoặc REJECT; application service chịu trách nhiệm commit trạng thái và phát event. Ranh giới này giúp test policy mà không tạo side effect thật.

### 11.2. Xác định transaction scope

Nếu nhiều thay đổi phải cùng thành công, ghi rõ transaction boundary. Nếu database và message broker không chia sẻ transaction, cân nhắc outbox hoặc workflow bù trừ.

### 11.3. Retry cần idempotency

Retry một phép tính thuần thường dễ an toàn. Retry một thao tác thanh toán hoặc tạo resource cần idempotency key và quy tắc deduplication.

### 11.4. Compensating action không phải rollback hoàn hảo

Một event đã được consumer xử lý không thể luôn “xóa đi”. Có thể cần correction event hoặc hành động bù trừ. Thiết kế phải mô tả hành vi này.

## 12. Chọn công cụ theo hình dạng bài toán

Sau khi xác định outcome, semantics, workload và effects, mới đánh giá công cụ.

| Hình dạng bài toán | Công cụ thường phù hợp | Khi cần cân nhắc lựa chọn khác |
|---|---|---|
| Lọc, join, group và aggregate dữ liệu quan hệ | SQL | Quy tắc suy luận phức tạp, state theo event time hoặc logic không ánh xạ tốt sang SQL |
| Biến đổi collection hữu hạn trong Java | Java Stream | Dữ liệu quá lớn để giữ trong process hoặc cần distributed state |
| Suy luận từ facts và rules | Logic/rule engine | Quy tắc đơn giản, cố định hoặc cần kiểm soát thứ tự thủ tục rõ |
| Tìm assignment thỏa nhiều điều kiện | Constraint solver | Bài toán chỉ là lọc/tổng hợp đơn giản |
| Quy tắc cần người dùng cấu hình bằng ngôn ngữ giới hạn | DSL | Chỉ có vài tham số cấu hình, không cần ngôn ngữ riêng |
| Quản lý trạng thái mong muốn qua thời gian | Desired-state controller | Chỉ cần một lần thực thi đồng bộ |

### 12.1. SQL

Chọn SQL khi dữ liệu quan hệ nằm trong database, query có thể biểu đạt bằng relational operators và database là nơi phù hợp để filter/join/aggregate. Review NULL semantics, duplicate, indexes, transaction, isolation và portability giữa dialect.

### 12.2. Java Stream

Chọn Java Stream khi dữ liệu hữu hạn đã có trong process, phép biến đổi phù hợp với map/filter/reduce/grouping và không cần distributed coordination. Review memory, encounter order, laziness, parallelism và side effects.

### 12.3. Logic và rule engine

Chọn logic/rule engine khi cần suy luận từ tập facts, áp dụng quy tắc có quan hệ hoặc giải thích kết luận. Review rule conflict, termination, agenda, truth maintenance và provenance.

### 12.4. Constraint solver

Chọn constraint solver khi cần tìm một hoặc nhiều assignment trong miền biến sao cho thỏa nhiều điều kiện, có thể kèm objective. Review domain size, feasibility, optimality, timeout, explainability và reproducibility.

### 12.5. DSL

Chọn DSL khi người dùng cần biểu đạt nhiều quy tắc biến đổi theo thời gian và ngôn ngữ giới hạn tạo ra giá trị thực. Review grammar, type system, versioning, validation, permissions, evaluator, diagnostics và backward compatibility.

### 12.6. Desired state

Chọn desired-state model khi hệ thống phải duy trì trạng thái qua thời gian và tự reconcile drift. Review ownership, convergence, retries, idempotency, dependencies, permissions và actual-state observation.

## 13. Dùng ma trận quyết định thay vì chọn theo sở thích

Ma trận giúp làm rõ trade-off. Điểm số chỉ hỗ trợ thảo luận; nó không thay thế bằng chứng và judgment.

Ví dụ các tiêu chí:

| Tiêu chí | Câu hỏi |
|---|---|
| Semantic fit | Công cụ có biểu đạt đúng outcome và edge cases không? |
| Data locality | Dữ liệu có được xử lý gần nơi lưu trữ không? |
| Scale | Có đáp ứng volume, throughput và state size không? |
| Latency/freshness | Có đáp ứng deadline và freshness không? |
| Determinism | Có tái hiện được kết quả khi cần không? |
| Side effects | Có kiểm soát transaction, retry và idempotency không? |
| Operability | Có explain, logs, metrics, tracing và recovery không? |
| Security | Có kiểm soát data access và policy authoring không? |
| Evolvability | Có versioning và compatibility không? |
| Total cost | Chi phí phát triển, hạ tầng và vận hành là bao nhiêu? |

### 13.1. Gán trọng số theo outcome

Một báo cáo tài chính có thể ưu tiên correctness, auditability và snapshot consistency. Một pipeline telemetry có thể ưu tiên throughput, bounded state và freshness. Không có trọng số chung cho mọi hệ thống.

### 13.2. Không cộng điểm để che điều kiện bắt buộc

Nếu công cụ không thể bảo đảm một hard requirement, điểm cao ở các tiêu chí khác không làm nó trở thành lựa chọn hợp lệ. Đánh dấu hard constraints trước khi chấm trade-off.

### 13.3. Ghi lý do loại bỏ

Ghi vì sao một lựa chọn không phù hợp, dựa trên semantics hoặc vận hành. Điều này giúp review sau này hiểu quyết định khi workload hoặc công nghệ thay đổi.

## 14. Khi nào nên kết hợp nhiều mô hình khai báo?

Một giải pháp có thể dùng nhiều công cụ ở các ranh giới khác nhau.

Ví dụ:

~~~text
SQL
  -> đọc và lọc dữ liệu quan hệ
  -> Java Stream
  -> biến đổi một tập kết quả nhỏ
  -> Constraint solver
  -> chọn phân bổ hợp lệ
  -> Desired-state controller
  -> duy trì resource theo kết quả đã chọn
~~~

### 14.1. Mỗi engine cần một trách nhiệm rõ

Đừng để SQL và Java cùng áp dụng một policy khác nhau; hoặc controller và application cùng sở hữu một resource. Ghi rõ ai là source of truth và nơi chuyển semantics.

### 14.2. Chuẩn hóa contract giữa các engine

Định nghĩa schema, type, unit, nullability, error model, ordering và version ở boundary. Adapter chịu trách nhiệm chuyển đổi semantics khác nhau.

### 14.3. Giới hạn số lần chuyển dữ liệu

Một pipeline SQL -> application -> solver -> database có thể tốn network và tạo consistency gap. Chỉ materialize dữ liệu khi cần, giới hạn payload và xác định snapshot.

### 14.4. Theo dõi provenance xuyên suốt

Kết quả cuối cần biết được query version, policy version, solver status và reconcile generation đã tạo ra nó.

## 15. Thiết kế thử nghiệm nhỏ để kiểm tra giả thuyết

Khi chưa chắc công cụ phù hợp, hãy xây proof of concept (PoC) nhỏ có mục tiêu rõ.

### 15.1. Chọn giả thuyết rủi ro cao nhất

Ví dụ:

- SQL có giữ đúng NULL semantics cần thiết không?
- Java Stream có đáp ứng memory với batch lớn không?
- Solver có giải được miền biến trong deadline không?
- DSL có đủ biểu đạt nhưng vẫn kiểm soát được quyền không?
- Controller có hội tụ ổn định khi dependency chậm không?

### 15.2. Dùng dữ liệu đại diện và edge cases

PoC không nên chỉ chạy với 10 hàng đơn giản. Tạo fixture có NULL, duplicate, skew, boundary, dữ liệu lỗi và kích thước gần workload dự kiến.

### 15.3. So sánh với baseline

Chạy cách hiện tại và cách đề xuất trên cùng snapshot. So sánh correctness, latency, memory, resource, error behavior và mức độ quan sát.

### 15.4. Đặt tiêu chí dừng

Nếu hard requirement không đạt, dừng PoC hoặc thay hướng. Không tiếp tục chỉ vì đã đầu tư nhiều code.

### 15.5. PoC không phải production design

PoC trả lời một số câu hỏi kỹ thuật. Trước production vẫn cần security, deployment, versioning, rollback, ownership, monitoring và operational runbook.

## 16. Review kiến trúc thực thi

Khi đã chọn mô hình, kiểm tra đường đi từ specification đến kết quả.

~~~mermaid
flowchart TD
    A["Desired outcome and contract"] --> B["Specification / query / rules"]
    B --> C["Parse and validate"]
    C --> D["Plan / optimize"]
    D --> E["Execute in engine"]
    E --> F["Validate result"]
    F --> G["Effect boundary / consumer"]
    G --> H["Observe and audit"]
~~~

Các câu hỏi review:

- Specification được lưu và version ở đâu?
- Ai có quyền sửa?
- Validation chạy trước khi publish hay lúc runtime?
- Optimizer có thể rewrite những gì?
- Engine thực thi tuần tự, song song hay phân tán?
- State trung gian được lưu ở đâu và có giới hạn không?
- Kết quả được materialize hay stream tới consumer?
- Side effect bắt đầu ở boundary nào?
- Có thể tái hiện một quyết định lịch sử không?

### 16.1. Phân biệt plan với execution

Một execution plan cho biết engine dự định làm gì. Runtime metrics cho biết thực tế đã làm gì. Cần cả hai khi điều tra performance hoặc optimizer.

### 16.2. Xác định resource budget

Đặt giới hạn memory, CPU, query timeout, state TTL, concurrency, queue/buffer và solver budget. Thiết kế khai báo không tự loại bỏ chi phí thực thi.

### 16.3. Failure semantics

Khi parser lỗi, dependency timeout, solver unknown hoặc controller bị từ chối quyền, kết quả được biểu diễn ra sao? Consumer có phân biệt được lỗi cấu hình, lỗi dữ liệu và lỗi tạm thời không?

## 17. Review vận hành, bảo mật và quản trị

Một công cụ phù hợp về semantics vẫn có thể không phù hợp nếu không vận hành hoặc bảo vệ được.

### 17.1. Observability

Xác định logs, metrics, traces, explain output, plan, diagnostics, mismatch rate, lag, state size và reconcile status. Metric label phải có cardinality kiểm soát; dữ liệu nhạy cảm phải được redact.

### 17.2. Access control

Ai được đọc dữ liệu, chạy query, sửa policy, deploy DSL hoặc thay desired state? Phân quyền theo action, scope, environment và resource.

### 17.3. Auditability

Ghi actor, version, thời điểm hiệu lực, input reference và reason code cho quyết định quan trọng. Audit log cần chống sửa đổi trái phép theo yêu cầu hệ thống.

### 17.4. Change management

Định nghĩa review, approval, staged rollout, canary, rollback và deprecation. Policy production không nên bị sửa âm thầm.

### 17.5. Cost và ownership

Ghi owner của engine, connector, schema, policy và on-call. Đánh giá cả chi phí license, compute, network, storage, training và incident response.

## 18. Những dấu hiệu thiết kế chưa sẵn sàng

- Outcome chỉ được mô tả bằng tên công nghệ.
- Không có expected result hoặc acceptance criteria.
- Không biết nguồn dữ liệu có thẩm quyền.
- Nullability, unit, duplicate hoặc ordering chưa được định nghĩa.
- Không phân biệt hard constraint và preference.
- Không rõ ai sở hữu side effect hoặc state.
- Giả định engine thực thi đúng theo thứ tự source.
- Không có cách so sánh với baseline.
- Không có cách quan sát plan, mismatch hoặc drift.
- Không có rollback hoặc correction plan.
- Policy không có owner/version/effective time.
- Không có giới hạn resource hoặc failure semantics.

Khi gặp một trong các dấu hiệu này, review nên yêu cầu làm rõ contract hoặc PoC trước khi phê duyệt lựa chọn công cụ.

## 19. Ví dụ thiết kế: phân bổ tài nguyên cho công việc

Giả sử một hệ thống cần phân bổ worker cho các job. Mỗi job có priority, duration và skill requirement; mỗi worker có capacity và skills. Mục tiêu là tạo lịch phân bổ hợp lệ, giảm thời gian chờ và tránh vượt capacity.

### 19.1. Xác định outcome

- Mỗi job được phân bổ cho worker đủ skill hoặc được ghi rõ chưa thể phân bổ.
- Tổng thời gian được giao cho mỗi worker không vượt capacity.
- Job ưu tiên cao được xem xét trước theo policy đã duyệt.
- Kết quả có thể tái hiện theo input snapshot và policy version.
- Lịch mới được áp dụng mà không tạo assignment trùng.

### 19.2. Xác định hard constraints và objective

Hard constraints:

- worker phải có đủ skill;
- không vượt capacity;
- mỗi job chỉ có một assignment active.

Objective:

- giảm tổng thời gian chờ;
- cân bằng tải giữa worker;
- ưu tiên job có priority cao.

Objective có thể có trọng số hoặc thứ tự ưu tiên; cần owner xác nhận vì các lựa chọn này có thể tạo lịch khác nhau.

### 19.3. Chọn mô hình

SQL có thể đọc jobs, workers và facts liên quan. Constraint solver phù hợp để tìm assignment thỏa nhiều điều kiện. Desired-state controller hoặc workflow có thể áp dụng lịch và reconcile trạng thái thực tế. Java service giữ transaction boundary, authorization và side effects.

### 19.4. Hợp đồng giữa các bước

| Boundary | Input | Output/contract |
|---|---|---|
| Data query | Snapshot jobs/workers | Facts có schema và version |
| Solver | Facts, constraints, objective | Solution hoặc infeasible/unknown/timeout |
| Validator | Candidate solution | Chỉ chấp nhận assignment thỏa hard constraints |
| Apply service | Validated solution | Commit có idempotency và audit |
| Reconciler | Desired assignments | Actual assignments tiến tới trạng thái mong muốn |

### 19.5. Tiêu chí PoC

Chạy dữ liệu đại diện và đo:

- tỷ lệ job được phân bổ;
- số hard constraint violation (phải bằng 0);
- objective score;
- thời gian giải và tỷ lệ timeout;
- memory;
- độ ổn định của nghiệm;
- thời gian hội tụ khi apply;
- khả năng rollback hoặc bù trừ.

Nếu solver timeout thường xuyên ở workload mục tiêu, có thể cần chia bài toán, thay objective hoặc xem lại yêu cầu thời gian. Không nên che timeout bằng cách coi kết quả chưa được chứng minh là optimal.

## 20. Mẫu ghi nhận quyết định thiết kế

Một design decision record (DDR) nên đủ ngắn để review nhưng đủ rõ để tái hiện lý do lựa chọn.

~~~text
Title:
<Tên outcome hoặc capability>

Problem and stakeholders:
<Ai cần kết quả nào, vấn đề hiện tại là gì?>

Desired outcome:
<Kết quả quan sát được và acceptance criteria>

Scope and boundaries:
<Input, output, owners, systems in/out of scope>

Data and semantics:
<Schema, units, nullability, duplicates, ordering, time>

Invariants and constraints:
<Hard constraints, preferences, preconditions, postconditions>

Workload:
<Volume, throughput, latency, freshness, growth>

Effects and failure behavior:
<Reads/writes/events, transactions, retries, timeout, recovery>

Options considered:
<SQL / Java Stream / logic / constraint / DSL / desired state / hybrid>

Decision:
<Lựa chọn và ranh giới trách nhiệm>

Trade-offs and rejected options:
<Lợi ích, chi phí, lý do loại bỏ>

Validation plan:
<Fixtures, contract tests, PoC, benchmark, operational checks>

Operations and security:
<Logs, metrics, traces, access, audit, owner, runbook>

Revisit triggers:
<Workload, semantics hoặc constraint nào thay đổi sẽ cần review lại?>
~~~

## 21. Checklist cho buổi design review

### Outcome và stakeholder

- [ ] Outcome được viết bằng ngôn ngữ nghiệp vụ.
- [ ] Có owner nghiệp vụ và owner kỹ thuật.
- [ ] Acceptance criteria đo được.
- [ ] Success metric và guardrail được xác định.

### Data và semantics

- [ ] Source of truth và lineage rõ ràng.
- [ ] Schema, type, unit, nullability và default được định nghĩa.
- [ ] Duplicate, ordering và consistency được làm rõ.
- [ ] Time semantics và determinism được xác định.

### Rules và effects

- [ ] Invariant và hard constraints có thể kiểm tra.
- [ ] Preference/objective được phân biệt với hard constraint.
- [ ] Side effects và transaction boundary được liệt kê.
- [ ] Retry, idempotency và compensation được xem xét.

### Tool fit và execution

- [ ] Lựa chọn công cụ xuất phát từ outcome.
- [ ] Semantics của engine phù hợp với contract.
- [ ] Workload và resource budget được đánh giá.
- [ ] Plan, state và failure behavior có thể quan sát.

### Operations và evolution

- [ ] Security, access control và audit được định nghĩa.
- [ ] Contract/specification có owner và version.
- [ ] Có test, PoC và baseline comparison.
- [ ] Có rollout, rollback và trigger để review lại.

## 22. Bài tập tự kiểm tra

### Bài 1: Viết outcome

Một nhóm yêu cầu “chuyển báo cáo sang Java Stream”. Hãy viết lại problem statement không nhắc công nghệ, xác định stakeholder và ba acceptance criteria.

### Bài 2: Phân loại semantics

Một báo cáo cần giữ duplicate, bỏ hàng có status NULL và sắp xếp theo timestamp giảm dần. Những phần nào phải có trong contract trước khi chọn SQL hay Java Stream?

### Bài 3: Hard constraint và preference

Trong bài toán xếp lịch, “không vượt capacity” và “cân bằng tải” có cùng mức bắt buộc không? Hãy định nghĩa cách biểu diễn và kiểm thử từng loại.

### Bài 4: Chọn công cụ

So sánh SQL, Java Stream và constraint solver cho bài toán phân bổ worker. Xác định dữ liệu ở đâu, output cần gì và vì sao một engine đơn lẻ có thể chưa đủ.

### Bài 5: Time semantics

Một event xảy ra trước nửa đêm nhưng được ingest sau nửa đêm. Hãy xác định câu hỏi nghiệp vụ cần trả lời trước khi chọn batch query hay stream window.

### Bài 6: Side effects

Một specification trả về APPROVE và application service ghi database rồi publish event. Hãy xác định transaction boundary, retry policy và idempotency key.

### Bài 7: PoC

Thiết kế PoC để kiểm tra một DSL có đủ biểu đạt cho policy nhưng vẫn giới hạn quyền. Nêu fixture, tiêu chí pass/fail và điều kiện dừng.

### Bài 8: Design decision record

Chọn một quy trình hiện có trong hệ thống. Viết DDR ngắn gồm outcome, constraints, options, decision, trade-offs và revisit triggers.

## 23. Ghi nhớ

Thiết kế khai báo nên bắt đầu từ kết quả cần đạt, người sở hữu kết quả và bằng chứng xác nhận thành công. Trước khi chọn công cụ, hãy làm rõ phạm vi, schema, miền giá trị, invariant, semantics về NULL/thứ tự/thời gian, workload, side effects, failure behavior và yêu cầu vận hành.

SQL, Java Stream, logic/constraint, DSL và desired state giải quyết các hình dạng bài toán khác nhau. Chọn theo semantic fit và hard requirements, dùng ma trận để thảo luận trade-offs, rồi kiểm chứng giả thuyết rủi ro bằng PoC trên dữ liệu đại diện. Một thiết kế sẵn sàng review phải có contract, owner, acceptance criteria, observability, security, kế hoạch rollout/rollback và điều kiện xem xét lại khi giả định thay đổi.
