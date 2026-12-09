# Truy vết từ kết quả sai về dữ liệu đầu vào và điều kiện đặc tả

## 1. Vì sao cần truy vết ngược?

Trong lập trình khai báo, người viết mô tả kết quả, quan hệ hoặc trạng thái mong muốn. Engine chọn cách thực thi đặc tả đó. Khi kết quả sai, chỉ nhìn vào câu lệnh khai báo thường chưa đủ để biết nguyên nhân: lỗi có thể nằm ở dữ liệu đầu vào, cách diễn giải kiểu dữ liệu, một phép join, quy tắc suy luận, ràng buộc bị thiếu hoặc trạng thái quan sát được đã cũ.

Truy vết ngược (backward tracing) bắt đầu từ một kết quả sai cụ thể rồi lần ngược qua các phép biến đổi để xác định:

- Kết quả được tạo từ những row, event, fact hoặc trạng thái nào?
- Những điều kiện nào đã giữ, loại hoặc biến đổi dữ liệu?
- Engine đã dùng phiên bản đặc tả và cấu hình nào?
- Operator nào làm số lượng hoặc giá trị thay đổi?
- Kết quả sai bắt đầu xuất hiện ở bước nào?

Mục tiêu là biến nhận định chung như “báo cáo doanh thu sai” thành một đường dẫn có thể kiểm chứng từ output về input và quy tắc đã tạo ra output đó.

## 2. Xác định chính xác loại kết quả sai

Trước khi mở log hoặc sửa query, hãy phân loại lỗi:

| Dạng sai | Dấu hiệu | Câu hỏi đầu tiên |
| --- | --- | --- |
| Thiếu kết quả | Một row hoặc entity đáng lẽ có nhưng không xuất hiện | Bị loại ở filter, join hay source? |
| Thừa kết quả | Có row không đáng lẽ được trả về | Điều kiện nào đã cho phép row đi qua? |
| Trùng kết quả | Một entity xuất hiện nhiều lần | Join hoặc nguồn có nhân bản row không? |
| Sai giá trị | Row đúng nhưng số liệu hoặc field sai | Phép tính, cast hay dữ liệu nguồn sai? |
| Sai thứ tự | Tập kết quả đúng nhưng thứ tự sai | Có ORDER BY hoặc tie-break ổn định không? |
| Kết quả cũ | Output không phản ánh thay đổi mới | Snapshot, cache, watermark hoặc reconciliation có bị trễ? |
| Kết quả không ổn định | Cùng input nhưng output thay đổi | Có nondeterminism, clock hoặc thứ tự không được xác định? |

Phân loại giúp chọn đúng loại bằng chứng. Một row bị thiếu cần truy vết điều kiện loại row; một tổng tiền bị cao cần xem quan hệ join và thành viên của nhóm aggregate.

## 3. Chốt hợp đồng của output trước khi truy vết

Ghi rõ output mong đợi và output thực tế:

- Khóa định danh của kết quả.
- Field hoặc metric sai.
- Giá trị mong đợi và giá trị thực tế.
- Thời điểm hoặc khoảng thời gian áp dụng.
- Có cho phép duplicate hay không?
- Có yêu cầu ordering không?
- Kết quả là snapshot, changelog hay trạng thái hiện tại?

Ví dụ:

~~~text
Output key: customer_id = C-42, month = 2026-11
Expected revenue: 12,500
Actual revenue:   18,750
Difference:        6,250
~~~

Đừng bắt đầu bằng việc đọc toàn bộ log. Một khóa output và một sai lệch cụ thể sẽ giúp giới hạn phạm vi truy vết.

## 4. Tái lập lỗi với cùng điều kiện thực thi

Một kết quả chỉ có thể so sánh có ý nghĩa nếu biết nó được tạo trong điều kiện nào. Hãy lưu execution envelope:

- Đặc tả hoặc query version.
- Schema version.
- Input snapshot, transaction ID hoặc source offsets.
- Engine, compiler và connector version.
- Runtime configuration và feature flags.
- Timezone, locale và collation.
- Clock hoặc event-time context.
- Parameter đã bind, ở dạng đã redacted nếu nhạy cảm.
- Optimizer/execution plan ID nếu có.

Nếu query chạy trên snapshot hôm qua nhưng được so với dữ liệu hôm nay, khác biệt có thể đến từ dữ liệu mới chứ không phải lỗi logic.

Một lần tái lập đáng tin cậy cần giữ cùng input và cùng semantics, không chỉ copy lại câu lệnh.

## 5. Phân biệt data lineage, provenance và distributed tracing

Ba khái niệm có liên quan nhưng trả lời câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Data lineage | Dữ liệu đi qua những nguồn và phép biến đổi nào? | Bảng doanh thu được tạo từ orders và payments |
| Data provenance | Chính xác input nào đóng góp vào một output cụ thể? | Tổng của customer C-42 gồm các order nào? |
| Distributed tracing | Một request đi qua service và component nào, mất bao lâu? | API gọi query service, database và cache |

Lineage thường mô tả luồng dữ liệu ở mức dataset hoặc operator. Provenance đi sâu tới row, event, fact hoặc nhóm đầu vào tạo ra kết quả. Distributed trace mô tả đường đi và thời gian của hoạt động qua các process.

Một hệ thống debug tốt có thể liên kết cả ba bằng execution ID, query ID và stable record identifiers.

## 6. Mô hình truy vết từ output về input

Một query plan có thể được xem như đồ thị phụ thuộc:

~~~text
Source A       Source B
    \             /
     \           /
       Join
         |
       Filter
         |
      Aggregate
         |
       Project
         |
        Output
~~~

Khi một giá trị ở Output sai, ta đi ngược:

1. Xác định output row và group key.
2. Xác định operator trực tiếp tạo output.
3. Lấy các input row của operator đó.
4. Kiểm tra operator đã áp dụng điều kiện và phép tính nào.
5. Tiếp tục đi ngược tới source record.

Với một pipeline có nhiều nhánh, phải lần theo mọi nhánh đóng góp vào kết quả. Chỉ xem một source có thể bỏ sót nguồn làm nhân bản hoặc thay đổi giá trị.

## 7. Stable identifiers là nền tảng của truy vết

Mỗi tầng nên giữ định danh có thể liên kết:

- Request ID.
- Execution ID hoặc query ID.
- Trace ID và span ID.
- Source table, partition và offset.
- Primary key hoặc event ID.
- Operator ID.
- Output key.
- Specification version.

Không dùng số thứ tự row trong một lần scan làm định danh lâu dài. Thứ tự scan có thể đổi khi optimizer chọn plan khác, index khác hoặc dữ liệu được sắp xếp lại.

Nếu nguồn không có primary key, cần một cách tạo identity ổn định hoặc một composite key được định nghĩa rõ.

## 8. Ghi nhận execution context có thể tái lập

Một bản ghi debug hữu ích có thể chứa:

~~~json
{
  "executionId": "exec-8f21",
  "specificationId": "monthly-revenue",
  "specificationVersion": "17",
  "schemaVersion": "orders-v5",
  "snapshotId": "snapshot-2026-11-30",
  "engineVersion": "query-engine-4.2",
  "timezone": "Asia/Ho_Chi_Minh",
  "outputKey": {
    "customerId": "C-42",
    "month": "2026-11"
  }
}
~~~

Đây là schema minh họa. Tránh đưa toàn bộ payload hoặc dữ liệu cá nhân vào log nếu một reference hoặc hash đủ để tìm lại snapshot có kiểm soát truy cập.

## 9. Trace một predicate đã giữ hay loại row

Với filter:

~~~sql
WHERE status = 'PAID'
  AND total >= 100
~~~

Một trace ở mức row có thể ghi:

~~~text
row_id = O-104
status = PAID       -> TRUE
total >= 100        -> FALSE
filter result       -> REJECTED
~~~

Điều này giải thích vì sao row không xuất hiện. Để debug một row bị thiếu, ta cần tìm điều kiện đầu tiên khiến nó bị loại.

Với row bị thừa, ghi lại predicate nào đã đánh giá TRUE hoặc điều kiện nào không được thực thi như mong đợi.

Không nhất thiết log từng row trong production. Có thể bật sampling, debug mode giới hạn theo key hoặc tái chạy trên snapshot nhỏ.

## 10. SQL ba giá trị logic trong predicate trace

SQL predicate có thể cho TRUE, FALSE hoặc UNKNOWN. WHERE chỉ giữ row khi kết quả là TRUE.

Ví dụ:

~~~sql
WHERE cancelled_at IS NULL
  AND payment_status = 'PAID'
~~~

Nếu payment_status là NULL:

~~~text
cancelled_at IS NULL       -> TRUE
payment_status = 'PAID'    -> UNKNOWN
TRUE AND UNKNOWN           -> UNKNOWN
WHERE decision             -> REJECTED
~~~

Nếu trace chỉ ghi “false”, ta mất thông tin quan trọng rằng điều kiện không xác định do NULL.

Debug predicate cần lưu truth value và nullability, đặc biệt khi so sánh SQL với Java hoặc một DSL có Boolean hai giá trị.

## 11. Truy vết implicit cast và type coercion

Một biểu thức có thể trông đúng nhưng được đánh giá trên kiểu khác với kiểu người viết nghĩ:

~~~sql
WHERE account_code = 42
~~~

Nếu account_code là text, database có thể cast literal sang text hoặc cast cột sang numeric tùy dialect và quy tắc type resolution. Hai cách có thể khác nhau về lỗi, index usage và giá trị được so sánh.

Trace cần thể hiện:

- Kiểu khai báo của cột.
- Kiểu của literal hoặc parameter.
- Cast được chèn.
- Kiểu sau cast.
- Kết quả so sánh.
- Quy tắc lỗi hoặc overflow nếu có.

Nếu có khác biệt giữa local evaluator và remote database, hãy so sánh biểu thức sau type resolution thay vì chỉ so sánh source text.

## 12. Truy vết NULL, missing và default

Một field có thể bị:

- Không có trong payload.
- Có mặt với giá trị null.
- Có giá trị mặc định do schema hoặc application thêm.
- Bị cast thành null bởi phép parse không an toàn.

Trace cần giữ nguồn gốc của giá trị:

~~~text
field = discount_rate
source = event payload
presence = MISSING
default applied = 0
effective value = 0
~~~

Nếu giá trị mặc định được thêm ở tầng ingestion, downstream có thể không phân biệt dữ liệu gốc bị thiếu với giá trị 0 thực sự.

Hãy ghi rõ default được áp dụng ở đâu và theo schema version nào.

## 13. Truy vết một JOIN bị thiếu hoặc nhân bản row

Join là một nguồn phổ biến gây thiếu hoặc thừa kết quả:

~~~sql
SELECT o.id, p.payment_id
FROM orders AS o
JOIN payments AS p
  ON p.order_id = o.id;
~~~

Với mỗi order, cần xem:

- Có bao nhiêu payment match?
- Có row nào không match?
- Join key có null hoặc cast không?
- Điều kiện join có dùng đúng key không?
- Join có phải one-to-one, one-to-many hay many-to-many?

Một order có ba payment records sẽ tạo ba joined rows. Điều đó đúng theo semantics join, nhưng có thể sai với ý định báo cáo nếu người viết nghĩ mỗi order chỉ có một payment.

Đừng sửa duplicate bằng DISTINCT trước khi hiểu vì sao join tạo ra chúng. DISTINCT có thể che giấu lỗi quan hệ và làm mất dữ liệu hợp lệ.

## 14. Dùng cardinality để tìm operator làm sai số lượng

Ghi số row ở các ranh giới:

~~~text
Scan orders:       10,000
Filter orders:     2,000
Join customers:    2,000
Join payments:     2,450
Aggregate groups:    180
Output:              180
~~~

Nếu số row tăng bất ngờ ở một join, hãy kiểm tra cardinality của key ở hai phía. Nếu row biến mất trước aggregate, xem filter và join type.

Các số đếm phải gắn với cùng snapshot và cùng plan. Số đếm lấy từ những lần chạy khác nhau có thể gây kết luận sai khi dữ liệu đang thay đổi.

## 15. Truy vết aggregate về các thành viên của nhóm

Một aggregate output như:

~~~text
customer_id = C-42
SUM(total) = 18,750
~~~

cần có cách xác định các row đã đóng góp:

~~~text
group key: C-42
member rows:
  O-101 -> 5,000
  O-102 -> 6,250
  O-103 -> 7,500
sum = 18,750
~~~

Nếu tổng sai, kiểm tra:

- Row nào bị thêm hoặc thiếu?
- Có row bị nhân bản qua join không?
- Có NULL bị bỏ qua trong SUM không?
- Có cast hoặc rounding không?
- Có duplicate event được cộng hai lần không?
- Group key có được chuẩn hóa nhất quán không?

Đối với dữ liệu lớn, không cần giữ danh sách mọi member trong log. Có thể dùng lineage token, audit table hoặc tái tính trên một nhóm nhỏ theo output key.

## 16. Truy vết COUNT, AVG, MIN và DISTINCT

Mỗi aggregate cần bằng chứng khác nhau:

| Aggregate | Dấu vết cần kiểm tra |
| --- | --- |
| COUNT(*) | Tập row đầu vào sau filter/join |
| COUNT(column) | Row có giá trị non-NULL của column |
| SUM | Giá trị, kiểu số và mọi row đóng góp |
| AVG | Tổng, số phần tử được tính và NULL handling |
| MIN/MAX | Candidate values và các giá trị cực trị |
| COUNT DISTINCT | Quy tắc equality/collation và tập giá trị duy nhất |

COUNT(*) và COUNT(column) có thể khác nhau khi column chứa NULL. COUNT DISTINCT có thể khác giữa database và Java nếu quy tắc equality hoặc collation không giống nhau.

Trong SQL, SUM và AVG thường bỏ qua giá trị NULL; nếu mọi giá trị đầu vào đều NULL thì kết quả có thể là NULL. Một nhóm không có row và một nhóm có row nhưng mọi giá trị đều NULL cũng là hai tình huống cần phân biệt khi kiểm tra output.

## 17. Truy vết GROUP BY và khóa nhóm

Một row có thể đi vào nhóm sai nếu khóa nhóm được chuẩn hóa khác dự kiến:

- Trim khoảng trắng.
- Case folding.
- Unicode normalization.
- Timezone conversion.
- Cast số hoặc chuỗi.
- Null grouping.

Ví dụ customer_code là "c42", "C42" và "C42 " có thể thành một nhóm hoặc ba nhóm tùy normalization/collation.

Trace nên hiển thị giá trị key gốc và key sau normalization. Nếu nhóm sai, so sánh hai giá trị này trước khi điều tra SUM hoặc COUNT.

## 18. Truy vết ORDER BY, LIMIT và pagination

Nếu tập kết quả đúng nhưng row được chọn sai, kiểm tra:

- ORDER BY có đầy đủ không?
- Có tie giữa các row không?
- Có NULL ordering khác dialect không?
- LIMIT được áp dụng trước hay sau filter?
- Pagination có dùng stable sort key không?
- Dữ liệu có thay đổi giữa các page không?

ORDER BY created_at DESC không tạo thứ tự duy nhất nếu nhiều row có cùng timestamp. Nếu cần kết quả ổn định, thêm tie-break key như id.

Trace phải ghi plan và sort keys thực tế. Không suy luận thứ tự từ thứ tự vật lý của bảng.

## 19. Truy vết thời gian và snapshot

Một kết quả sai theo ngày hoặc tháng thường liên quan:

- Event time so với processing time.
- Timezone của session hoặc database.
- Biên thời gian đóng/mở.
- Timestamp precision.
- Snapshot isolation.
- Late event hoặc watermark.

Với điều kiện khoảng thời gian, ghi lại giá trị sau khi chuyển timezone:

~~~text
input timestamp: 2026-11-30T17:30:00Z
business timezone: Asia/Ho_Chi_Minh
local timestamp: 2026-12-01T00:30:00+07:00
reporting month: 2026-12
~~~

Nếu báo cáo dùng UTC nhưng người dùng kỳ vọng ngày địa phương, row có thể bị xếp vào tháng khác dù phép tính không có lỗi.

## 20. EXPLAIN để xem engine thực thi đặc tả thế nào

EXPLAIN giúp quan sát plan mà optimizer chọn:

~~~sql
EXPLAIN
SELECT customer_id, SUM(total)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Tìm:

- Scan type và source.
- Pushed predicates.
- Residual filters.
- Join order và join type.
- Estimated rows.
- Aggregate strategy.
- Sort, limit và exchange.
- Partition pruning hoặc index access.

Logical query mô tả semantics; physical plan cho biết engine dự kiến thực hiện semantics đó bằng cách nào.

## 21. EXPLAIN ANALYZE và số liệu thực tế

EXPLAIN ANALYZE thường chạy query và cung cấp actual rows, timing hoặc số liệu operator tùy database.

So sánh:

~~~text
Operator             Estimated rows    Actual rows
Scan orders              100,000          900,000
Filter paid               20,000           18,000
Join customer             20,000           18,000
~~~

Sai lệch lớn giữa estimated và actual có thể khiến optimizer chọn plan không phù hợp. Nó cũng có thể cho thấy statistics cũ hoặc dữ liệu phân phối lệch.

EXPLAIN ANALYZE có thể thực thi query thật và tạo tải. Với function có side effect hoặc query thay đổi dữ liệu, chỉ dùng khi hiểu rõ hành vi và môi trường.

## 22. Query ID và database diagnostics

Gắn query ID từ application tới database giúp nối:

- Request log.
- Application trace.
- Database statement log.
- Query plan.
- Slow query report.
- Lock/wait event.

Nếu database tạo query ID riêng, lưu mapping giữa application execution ID và database query ID.

Parameter nhạy cảm nên được redacted. Nếu cần tái lập, lưu reference tới bộ parameter đã mã hóa hoặc fixture an toàn, không ghi secret trực tiếp vào log.

## 23. Truy vết Java Stream pipeline

Java Stream là pipeline lazy. Các intermediate operations thường chỉ chạy khi terminal operation yêu cầu dữ liệu:

~~~java
List<Order> result = orders.stream()
    .filter(Order::isPaid)
    .filter(order -> order.total().compareTo(minimum) >= 0)
    .map(this::toSummary)
    .toList();
~~~

Khi output thiếu row, kiểm tra từng stage:

- Source có chứa order không?
- isPaid trả gì?
- So sánh total có đúng kiểu và scale không?
- map có trả null hoặc làm mất field không?
- Terminal operation có giới hạn kết quả không?

Có thể debug bằng breakpoint trong predicate/mapper hoặc chạy từng stage trên fixture nhỏ.

## 24. Cẩn thận khi dùng peek để debug

peek có thể hữu ích để quan sát phần tử đi qua pipeline:

~~~java
orders.stream()
    .peek(order -> log.debug("source id={}", order.id()))
    .filter(Order::isPaid)
    .peek(order -> log.debug("paid id={}", order.id()))
    .toList();
~~~

Nhưng không xem peek là nơi thực hiện logic nghiệp vụ hoặc side effect bắt buộc. Pipeline có thể short-circuit, một số stage có thể không được đánh giá như người đọc dự đoán và logging từng phần tử có thể làm thay đổi timing đáng kể.

Với lỗi khó tái lập, ưu tiên breakpoint, test fixture, wrapper instrumentation có giới hạn hoặc evaluator thuần có thể gọi độc lập.

## 25. Kiểm tra predicate và comparator trong Java

Một predicate nên có test riêng cho:

- Giá trị biên.
- Null.
- Kiểu số và precision.
- Múi giờ.
- Enum và trạng thái chưa biết.
- Dữ liệu thiếu hoặc sai định dạng.

Comparator cũng cần kiểm tra tính nhất quán: nếu a < b và b < c thì a < c; nếu hai phần tử bằng nhau theo comparator, tie-break có được định nghĩa không?

Nếu pipeline dùng parallelStream, không giả định thứ tự thực thi hoặc thứ tự log giống sequential stream. Side effect dùng chung state có thể tạo race condition.

## 26. Truy vết kết quả logic bằng proof tree

Trong logic programming, một kết quả thường được suy ra từ facts và rules. Proof tree cho biết những tiền đề nào tạo ra kết luận:

~~~text
eligible(alice)
       |
       +---- employee(alice)
       |
       +---- trained(alice)
       |
       +---- available(alice, MON)
~~~

Nếu kết luận sai, lần ngược từng fact:

- Fact đến từ source nào?
- Có version hoặc thời điểm hiệu lực nào?
- Rule nào đã được áp dụng?
- Có nhánh suy luận nào khác?
- Một fact phủ định có thực sự tồn tại hay chỉ không được tìm thấy?

Một proof tree giúp giải thích vì sao kết luận được suy ra. Nó không tự chứng minh dữ liệu nguồn là đúng.

## 27. Closed-world và open-world trong truy vết logic

Với giả định closed-world, fact không có trong cơ sở tri thức thường được xem là false cho mục đích query.

Với open-world, không tìm thấy fact chỉ có nghĩa là chưa biết. Nó không chứng minh mệnh đề sai.

Ví dụ:

~~~text
Không tìm thấy trained(alice)
~~~

Không nhất thiết đồng nghĩa Alice chưa được đào tạo nếu nguồn dữ liệu chưa đồng bộ.

Khi debug rule, ghi rõ hệ thống đang dùng closed-world hay open-world assumption, cùng completeness của nguồn facts.

## 28. Truy vết rule nào đã kích hoạt

Một rule engine nên cung cấp dấu vết:

- Rule ID và version.
- Facts đầu vào đã match.
- Binding của biến trong rule.
- Điều kiện guard.
- Kết luận được tạo.
- Fact hoặc kết luận bị retract nếu có.

Ví dụ:

~~~text
Rule: R-ELIGIBLE-03
Bindings:
  person = ALICE
  shift = MON
Matched:
  trained(ALICE) = true
  available(ALICE, MON) = true
Derived:
  eligible(ALICE, MON)
~~~

Nếu một người không đủ điều kiện vẫn xuất hiện, cần kiểm tra rule khác có thể suy ra cùng kết luận hay không và có rule ưu tiên hoặc conflict resolution nào được áp dụng.

## 29. Negative conditions và absence of evidence

Điều kiện phủ định có thể khó truy vết:

~~~text
eligible(Person) if employee(Person)
  and not blocked(Person)
~~~

Nếu blocked(Person) không có trong dữ liệu, rule có thể kết luận eligible tùy semantics engine. Nhưng nếu nguồn blocked chưa đồng bộ, kết luận đó có thể sai với thực tế.

Trace cần phân biệt:

- Fact blocked được kiểm tra và không tồn tại trong snapshot.
- Source chưa được đọc.
- Source trả lỗi.
- Source chưa hoàn tất đồng bộ.

Không biến lỗi đọc nguồn thành “không có fact” một cách im lặng.

## 30. Truy vết constraint solver bằng model và constraint IDs

Một solver thường trả assignment thỏa constraints. Khi kết quả không đúng nghiệp vụ, kiểm tra:

- Biến quyết định nào được trả về?
- Domain của biến có đúng không?
- Constraint nào gắn với từng quyết định?
- Constraint có được bật trong scenario này không?
- Có biến phụ trợ ảnh hưởng encoding không?
- Objective và tie-break có được áp dụng không?

Một model hợp lệ chỉ chứng minh nó thỏa mô hình được gửi cho solver. Nó không chứng minh mô hình đã bao gồm mọi quy tắc nghiệp vụ.

Gắn constraint ID với source location giúp đi từ assignment sai về đúng dòng DSL hoặc policy.

## 31. Model witness và counterexample

Nếu một kết quả được cho là hợp lệ nhưng thực tế vi phạm invariant, giữ lại model witness:

~~~text
assigned[MON] = AN
available[AN, MON] = false
~~~

Đây là một counterexample cho invariant “người được phân công phải sẵn sàng”.

Có thể dùng evaluator độc lập để kiểm tra model:

~~~text
for each returned assignment:
  assert all business invariants hold
~~~

Nếu solver trả model vi phạm invariant, có thể lỗi ở encoding, domain, mapping kết quả hoặc evaluator. Nếu model thỏa mọi constraint đã encode, nhiều khả năng đặc tả thiếu hoặc sai constraint.

## 32. Truy vết UNSAT bằng unsat core

Khi không có nghiệm, unsat core có thể chỉ ra một nhóm constraint đủ để tạo mâu thuẫn:

~~~text
C-AVAIL-01: An unavailable on Monday
C-MANDATORY-02: An must work Monday
~~~

Core giúp khoanh vùng nguyên nhân nhưng không nhất thiết là tập nhỏ nhất và không tự xác định yêu cầu nào đúng.

Liên kết mỗi constraint với:

- ID ổn định.
- Mô tả nghiệp vụ.
- Source file và dòng.
- Owner.
- Version.
- Scenario hoặc feature flag.

Sau đó domain owner có thể quyết định sửa dữ liệu, sửa yêu cầu hay thay đổi policy.

## 33. Truy vết objective và phương án tối ưu

Nếu solver trả phương án không như mong muốn, kiểm tra:

- Objective có được đưa vào model không?
- Minimize hay maximize có đúng chiều không?
- Đơn vị và trọng số có cùng scale không?
- Có priority/lexicographic objective không?
- Solver đã chứng minh optimal hay chỉ có incumbent?
- Nhiều phương án có cùng objective value không?

Ghi objective value, bound tốt nhất và trạng thái optimality nếu solver cung cấp. Không suy ra phương án đầu tiên trả về là tối ưu.

## 34. Truy vết source map trong DSL

Khi DSL được compile thành IR hoặc plan, cần giữ mapping:

~~~text
DSL source span
      |
      v
AST node
      |
      v
Typed IR node
      |
      v
Logical operator
      |
      v
Physical operator
~~~

Nếu một predicate gây lỗi ở physical plan, source map cho phép hiển thị lại biểu thức DSL ban đầu, file và dòng tương ứng.

Mapping cần sống qua các bước normalize, inline, rewrite và lowering. Một operator sinh ra từ nhiều biểu thức nguồn nên giữ tập source locations thay vì chỉ một vị trí tùy ý.

## 35. Truy vết sau optimizer rewrite

Optimizer có thể:

- Đẩy filter xuống scan.
- Đổi thứ tự join.
- Gộp hoặc tách projection.
- Loại bỏ expression dư thừa.
- Chọn index hoặc connector pushdown.
- Chuyển aggregate thành incremental plan.

Khi kết quả sai, cần so sánh:

1. Source specification.
2. Logical plan trước optimization.
3. Logical plan sau optimization.
4. Physical plan.
5. Query hoặc request thực tế gửi tới backend.

Nếu plan trước optimization đúng nhưng plan sau rewrite sai, nghi ngờ optimizer hoặc semantics của backend. Nếu cả hai cùng sai, kiểm tra source specification và dữ liệu trước.

## 36. Truy vết desired-state reconciliation

Trong hệ thống desired state, controller so sánh trạng thái mong muốn với trạng thái quan sát được:

~~~text
Desired specification ---> Reconciliation ---> Planned actions ---> External system
                                  ^                                      |
                                  |                                      v
                                  +------------- Observed state <--------+
                                  |
                                  v
                           Status/conditions
~~~

Observed state được đọc từ external system và đưa vào reconciliation; planned actions được gửi ngược tới hệ thống đó. Controller cũng công bố status/conditions từ phép so sánh desired-vs-observed. Sau khi hệ thống đích thay đổi, controller đọc lại observed state ở vòng tiếp theo.

Nếu resource không đạt trạng thái mong muốn, trace cần cho biết:

- Spec generation nào đang được xử lý?
- Controller đã đọc observed state nào?
- Difference nào được phát hiện?
- Action nào được lên kế hoạch?
- API bên ngoài trả kết quả gì?
- Lần reconcile tiếp theo có quan sát thấy thay đổi không?

Một status cũ có thể không phản ánh spec mới. Hãy so sánh generation của spec với observed generation hoặc version đã reconcile.

## 37. Desired state: phân biệt drift với lỗi đặc tả

Ví dụ:

~~~text
Desired replicas = 4
Observed replicas = 2
~~~

Đây có thể là:

- Drift do người vận hành thay đổi thủ công.
- Controller chưa chạy.
- Controller chạy nhưng API bên ngoài lỗi.
- Resource đang khởi tạo.
- Policy hoặc quota ngăn tăng replicas.
- Spec generation mới chưa được reconcile.

Nếu observed state khác desired state, không kết luận ngay đặc tả sai. Truy vết hành động reconciliation và phản hồi của hệ thống đích.

## 38. Desired state: idempotency và vòng lặp reconcile

Reconciliation thường chạy lặp lại. Cùng desired state và observed state nên tạo kế hoạch nhất quán, và hành động đã thành công không nên bị áp dụng lặp theo cách gây hại.

Trace cần ghi:

- Reconcile ID.
- Resource key.
- Desired generation.
- Observed resource version.
- Planned operation.
- Operation result.
- Retry count và error category.
- Condition/status được cập nhật.

Nếu mỗi lần reconcile đều tạo resource mới, có thể identity key hoặc idempotency logic bị sai.

## 39. Truy vết event-time và stream output

Với streaming query, output sai có thể do:

- Event bị duplicate hoặc mất.
- Event time parse sai.
- Watermark tiến quá nhanh.
- Late event bị drop.
- Window boundary sai.
- State cleanup quá sớm.
- Changelog upsert bị consumer cộng như append.

Trace cho một output window nên liên kết:

- Window start/end.
- Key nhóm.
- Source partition/offset hoặc event ID.
- Event time và ingestion time.
- Watermark tại thời điểm phát.
- Trigger type.
- Output mode append/upsert/retract.

Nếu kết quả thay đổi sau correction, consumer phải hiểu đây là update cho cùng key chứ không phải một giao dịch mới.

## 40. Distributed tracing: nối request qua nhiều service

Một distributed trace thường gồm nhiều span:

~~~text
HTTP request
   |
   +-- API handler
   |
   +-- DSL compiler
   |
   +-- Query engine
   |      |
   |      +-- Database
   |      |
   |      +-- Remote connector
   |
   +-- Result serializer
~~~

Trace context giúp nối các span của cùng request. Mỗi span nên có operation name, duration, status và các attribute có ích như query ID hoặc operator ID.

Distributed trace cho biết request đi đâu và chậm ở đâu. Nó không tự chứng minh row nào tạo ra kết quả; cần liên kết trace với data lineage hoặc provenance.

## 41. Logs, metrics và traces bổ sung cho nhau

| Tín hiệu | Dùng để trả lời | Ví dụ |
| --- | --- | --- |
| Logs | Sự kiện hoặc lỗi cụ thể đã xảy ra? | Predicate evaluation failed |
| Metrics | Vấn đề xảy ra thường xuyên hoặc ở mức nào? | Rejected rows tăng đột biến |
| Traces | Một execution đi qua đâu và mất bao lâu? | Connector span chiếm 80% latency |
| Lineage/provenance | Dữ liệu nào tạo ra kết quả? | Output group gồm source IDs nào |

Không dùng một loại telemetry thay cho tất cả. Metric cho biết xu hướng nhưng thường không đủ để xác định row gây sai; log chi tiết có thể tìm row nhưng khó tổng hợp xu hướng.

## 42. Thiết kế span và attributes hữu ích

Một span của operator có thể ghi:

~~~text
span.name = "aggregate.customer_revenue"
execution.id = "exec-8f21"
operator.id = "agg-07"
input.rows = 2450
output.rows = 180
duration.ms = 42
spec.version = "17"
~~~

Attributes nên có cardinality được kiểm soát. Không đưa customer ID hoặc raw SQL parameter vào metric label vì có thể tạo hàng triệu time series và rò rỉ dữ liệu.

Nếu cần tra một customer cụ thể, dùng log hoặc trace event có kiểm soát truy cập, không dùng metric label.

## 43. Sampling và debug mode

Ghi toàn bộ row-level trace trong production thường tốn tài nguyên và có thể chứa dữ liệu nhạy cảm.

Các chiến lược:

- Sampling theo request.
- Sampling theo error.
- Debug mode giới hạn theo execution ID.
- Chỉ lưu lineage token cho output quan trọng.
- Ghi aggregate counts mặc định, row details khi cần.
- Giới hạn số record và thời gian lưu.

Debug mode nên có TTL, giới hạn dung lượng và quyền truy cập. Tránh bật trace toàn bộ dữ liệu trong thời gian dài.

## 44. Correlation ID không chứng minh quan hệ nhân quả

Hai log cùng correlation ID thường thuộc cùng request hoặc execution context. Nhưng điều đó không chứng minh một record cụ thể đã gây ra output sai.

Để chứng minh đóng góp dữ liệu, cần:

- Source identity.
- Operator lineage.
- Join/group membership.
- Predicate result hoặc transformation evidence.
- Version và snapshot context.

Correlation giúp tìm các sự kiện liên quan. Provenance giúp chứng minh quan hệ dữ liệu.

## 45. Thu hẹp lỗi bằng cách chia đôi pipeline

Khi pipeline có nhiều operator, dùng binary isolation:

1. So sánh output ở giữa pipeline với expected intermediate result.
2. Xác định nửa trước hay nửa sau bắt đầu sai.
3. Tiếp tục chia đôi vùng nghi ngờ.
4. Dừng tại operator đầu tiên làm sai kết quả.

Ví dụ:

~~~text
Source -> Filter -> Join -> Aggregate -> Project
                 ^
       output sau Join đã sai
~~~

Không cần debug Project hoặc Aggregate trước khi sửa lỗi Join đã được xác định.

Kỹ thuật này hiệu quả khi có thể tái chạy các operator với cùng snapshot hoặc lưu intermediate result.

## 46. Tạo minimal reproduction

Sau khi xác định vùng lỗi, rút gọn dữ liệu nhưng giữ nguyên điều kiện làm lỗi:

- Chỉ giữ các source rows liên quan.
- Giữ duplicate hoặc NULL gây lỗi.
- Giữ các key join liên quan.
- Giữ schema và type chính xác.
- Giữ timezone và timestamp boundary.
- Giữ specification version.

Một reproduction nhỏ dễ đọc, chạy nhanh và có thể trở thành regression test.

Đừng xóa duplicate hoặc normalize dữ liệu trước khi hiểu chúng có phải nguyên nhân hay không.

## 47. Dùng differential execution để tìm sai lệch

Nếu có hai cách thực thi tương đương, so sánh chúng trên cùng input:

~~~text
Same input snapshot
       |
       +------------------+
       |                  |
       v                  v
Reference evaluator   Optimized engine
       |                  |
       v                  v
Expected output       Actual output
       |                  |
       +---------+--------+
                 |
                 v
          Compare by key
~~~

Ví dụ:

- Query trước và sau optimizer rewrite.
- SQL backend và evaluator Java.
- DSL interpreter và compiled backend.
- Desired-state planner và reference diff implementation.

So sánh theo key và semantics duplicate/order. Nếu chỉ so sánh số lượng row, hai tập khác nhau nhưng cùng cardinality vẫn có thể bị bỏ qua.

## 48. Tạo regression test từ đường truy vết

Khi đã tìm được nguyên nhân:

1. Giữ input nhỏ nhất tái hiện lỗi.
2. Ghi expected output hoặc invariant.
3. Ghi specification/schema version liên quan.
4. Chạy test qua public execution path.
5. Kiểm tra cả output lẫn diagnostics cần thiết.
6. Giữ test sau khi sửa để ngăn lỗi quay lại.

Test nên xác nhận hành vi nghiệp vụ. Tránh khóa cứng toàn bộ physical plan nếu optimizer được phép thay đổi plan mà vẫn giữ semantics.

## 49. Debug theo giả thuyết, không theo log ngẫu nhiên

Mỗi vòng điều tra nên có:

- Quan sát: điều gì sai và bằng chứng nào xác nhận?
- Giả thuyết: operator, input hoặc condition nào có thể gây ra?
- Phép thử phân biệt: dữ liệu hoặc trace nào có thể bác bỏ giả thuyết?
- Kết quả: giả thuyết được xác nhận hay loại bỏ?
- Bước tiếp: vùng nào cần thu hẹp tiếp?

Ví dụ:

~~~text
Observation:
  revenue is 25% too high

Hypothesis:
  one-to-many join duplicates order totals

Test:
  compare order IDs and payment match counts before aggregation

Evidence:
  some orders have 2 payment rows
~~~

Một giả thuyết tốt có thể bị bác bỏ bằng một phép thử rõ ràng.

## 50. Các lỗi observability thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ log output cuối | Không biết operator nào làm sai | Gắn operator IDs và intermediate counts |
| Không lưu snapshot/version | Không tái lập được | Lưu execution envelope |
| Dùng row number làm identity | Trace đứt khi plan đổi | Dùng stable keys |
| Chỉ log TRUE/FALSE | Mất trạng thái UNKNOWN | Ghi SQL truth value |
| Log toàn payload | Rò rỉ dữ liệu và tăng chi phí | Redact, sample, dùng reference |
| Dùng DISTINCT để che duplicate | Che lỗi join | Kiểm tra cardinality và join keys |
| Chỉ xem distributed trace | Biết latency nhưng không biết row nguồn | Liên kết provenance |
| Tin solver model là đúng nghiệp vụ | Có thể thiếu constraint | Kiểm tra invariant độc lập |
| Coi desired/observed mismatch là spec sai | Bỏ qua controller hoặc external API failure | Truy vết reconciliation |
| Dùng peek có side effect | Debug làm thay đổi hành vi | Breakpoint hoặc instrumentation thuần |

## 51. Bảo vệ dữ liệu trong trace và provenance

Row-level provenance có thể chứa thông tin cá nhân, dữ liệu tài chính hoặc quy tắc nội bộ.

Thiết kế cần:

- Redact hoặc tokenize field nhạy cảm.
- Phân quyền theo execution và dataset.
- Giới hạn retention.
- Audit việc truy cập debug data.
- Không ghi secret hoặc credential.
- Tách metadata truy vết khỏi payload nếu có thể.
- Xóa hoặc ẩn danh theo chính sách dữ liệu.

Một output có thể được truy vết bằng source ID và snapshot reference mà không cần sao chép nguyên payload vào log.

## 52. Quy trình truy vết end-to-end

Một quy trình dùng được cho SQL, Java Stream, logic, constraint và desired state:

1. Ghi output key, expected value và actual value.
2. Lấy execution ID, specification version và input snapshot.
3. Phân loại thiếu, thừa, duplicate, sai giá trị, stale hoặc sai thứ tự.
4. Xem logical/physical plan hoặc reconciliation plan.
5. Đo cardinality tại các operator ranh giới.
6. Lần ngược từ output về member rows, events, facts hoặc observed state.
7. Kiểm tra predicate, type, NULL, time và join semantics.
8. Xác định operator đầu tiên làm kết quả lệch.
9. Tạo minimal reproduction và differential test.
10. Sửa đặc tả, dữ liệu hoặc engine đúng tại nguyên nhân.
11. Thêm regression test và giữ execution evidence cần thiết.

Không thay đổi nhiều lớp cùng lúc. Nếu vừa sửa query vừa sửa dữ liệu và optimizer, sẽ khó biết thay đổi nào thực sự giải quyết lỗi.

## 53. Ví dụ end-to-end: doanh thu bị nhân đôi do JOIN

### Đặc tả

Yêu cầu tính tổng doanh thu đơn hàng đã thanh toán theo khách hàng:

~~~sql
SELECT
    o.customer_id,
    SUM(o.total) AS revenue
FROM orders AS o
JOIN payments AS p
  ON p.order_id = o.id
WHERE p.status = 'SUCCEEDED'
GROUP BY o.customer_id;
~~~

### Dữ liệu đầu vào

~~~text
orders:
id    customer_id    total
O-1   C-42            100
O-2   C-42            200

payments:
payment_id    order_id    status
P-1           O-1         SUCCEEDED
P-2           O-1         SUCCEEDED
P-3           O-2         SUCCEEDED
~~~

### Kết quả mong đợi theo ý định nghiệp vụ

Nếu mỗi order chỉ được tính một lần khi có ít nhất một payment thành công:

~~~text
C-42 -> 300
~~~

### Kết quả thực tế

Join tạo:

~~~text
O-1, 100, P-1
O-1, 100, P-2
O-2, 200, P-3
~~~

SUM(o.total) thành 400 vì O-1 được nhân thành hai row.

### Bằng chứng truy vết

- Source orders có hai order.
- Source payments có hai payment thành công cho O-1.
- Join key order_id tạo quan hệ one-to-many.
- Aggregate cộng total trên joined rows.
- Sai lệch bắt đầu ở join, không phải ở SUM.

### Sửa đặc tả theo đúng ý định

Nếu chỉ cần kiểm tra tồn tại payment thành công, dùng EXISTS:

~~~sql
SELECT
    o.customer_id,
    SUM(o.total) AS revenue
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM payments AS p
    WHERE p.order_id = o.id
      AND p.status = 'SUCCEEDED'
)
GROUP BY o.customer_id;
~~~

Giờ mỗi order chỉ đóng góp một lần. Nếu nghiệp vụ thực sự muốn tính từng payment, cần định nghĩa revenue theo payment amount và quy tắc xử lý partial/refund, không cộng lại order total cho mỗi payment.

## 54. Checklist review một trace

Trước khi kết luận nguyên nhân, hãy xác minh:

- Output key và expected result đã rõ chưa?
- Execution ID và snapshot có khớp không?
- Specification/schema/engine version đã được ghi chưa?
- Stable source IDs có được giữ qua pipeline không?
- Mọi input branch có được truy vết không?
- Predicate trace có phân biệt TRUE/FALSE/UNKNOWN không?
- Type coercion, NULL, missing và default có được ghi không?
- Join cardinality và group membership có kiểm chứng không?
- Timezone, event time, watermark và snapshot có phù hợp không?
- Optimized plan có khác logical specification không?
- Rule/constraint ID có map về source location không?
- Desired generation có khớp observed generation không?
- Trace có nối được request qua service không?
- Provenance có chứng minh đóng góp của input không?
- Có minimal reproduction và regression test không?
- Log có tránh lộ dữ liệu nhạy cảm không?

## Kết luận

Truy vết một kết quả sai cần đi từ output cụ thể về các input và điều kiện đã tạo ra nó. Hãy cố định snapshot cùng phiên bản đặc tả, xác định operator đầu tiên làm sai cardinality hoặc giá trị, rồi dùng lineage, provenance, query plan, proof tree, solver diagnostics hoặc reconciliation trace tùy loại engine.

Distributed tracing cho biết request đã đi qua đâu; data lineage cho biết dataset được tạo từ đâu; provenance cho biết row, event hoặc fact nào đóng góp vào output. Kết hợp các dấu vết này với predicate truth values, type resolution, join membership, aggregate inputs và source maps sẽ giúp tìm nguyên nhân có bằng chứng. Sau khi sửa, hãy giữ một reproduction nhỏ và regression test để kết quả đúng được duy trì qua những lần thay đổi đặc tả và execution plan tiếp theo.
