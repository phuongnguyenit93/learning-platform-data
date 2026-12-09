# Thiết kế khả năng giải thích vì sao một kết quả hoặc quyết định được tạo ra

Trong lập trình khai báo, người dùng mô tả điều kiện, quy tắc hoặc trạng thái mong muốn; engine lựa chọn cách thực hiện. Khi nhận một kết quả, họ thường cần biết nhiều hơn việc chương trình đã chạy thành công: **vì sao kết quả này xuất hiện, dữ liệu nào góp phần tạo ra nó, quy tắc nào được áp dụng, giả định nào có hiệu lực và phiên bản nào đã đưa ra quyết định**.

Khả năng trả lời những câu hỏi đó được gọi là *explainability* (khả năng giải thích). Nó đặc biệt quan trọng với SQL, pipeline dữ liệu, rule engine, hệ thống constraint, DSL và bộ điều khiển desired state. Một execution plan cho biết engine dự định hoặc đã thực hiện công việc như thế nào; một explanation cần làm rõ ý nghĩa của kết quả và căn cứ dẫn tới kết quả đó. Hai loại thông tin có liên quan nhưng không thay thế nhau.

Bài học này trình bày cách thiết kế explanation có thể kiểm tra và truy vết: lưu nguồn gốc dữ liệu, quy tắc và phiên bản; giải thích cả kết quả được chọn lẫn kết quả bị loại; kết nối explanation với execution trace; và bảo vệ dữ liệu nhạy cảm khi cung cấp bằng chứng.

## 1. Explainability trả lời câu hỏi “vì sao?”

Giả sử một truy vấn trả về đơn hàng `ORD-1042` trong báo cáo “đơn hàng cần rà soát”. Người vận hành có thể hỏi:

- Vì sao đơn hàng này xuất hiện trong kết quả?
- Điều kiện nào của truy vấn đã đúng?
- Những trường dữ liệu nào ảnh hưởng tới quyết định?
- Đơn hàng nào không xuất hiện và vì sao?
- Quy tắc hoặc cấu hình nào được dùng tại thời điểm chạy?
- Nếu dữ liệu đầu vào thay đổi, kết quả có thay đổi không?

Một hệ thống có explainability cần lưu đủ thông tin để trả lời các câu hỏi đó mà không phải đoán từ output cuối cùng.

### 1.1. Phân biệt các khái niệm liên quan

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Explainability | Vì sao kết quả hoặc quyết định này được tạo ra? | Đơn hàng bị gắn cờ vì tổng tiền vượt ngưỡng và quốc gia nằm trong danh sách cần rà soát. |
| Interpretability | Con người có thể hiểu cách biểu diễn hoặc mô hình không? | Một cây quyết định hiển thị các nhánh điều kiện dễ đọc. |
| Data lineage | Dữ liệu đến từ đâu và đi qua những bước nào? | Cột `revenue` được tính từ `orders.amount` sau khi lọc trạng thái. |
| Execution tracing | Công việc đã chạy qua những thành phần nào và mất bao lâu? | Query đi qua scan, filter, join, aggregate và sink. |
| Auditability | Có thể chứng minh ai/phiên bản nào đã thực hiện điều gì không? | Lưu actor, timestamp, policy version, input reference và outcome. |
| Reproducibility | Có thể tái tạo kết quả từ cùng ngữ cảnh không? | Replay cùng snapshot dữ liệu và cùng phiên bản quy tắc. |

Các khái niệm hỗ trợ nhau. Lineage cho biết nguồn dữ liệu; trace cho biết đường chạy; audit lưu bằng chứng; explanation kết hợp chúng để trả lời câu hỏi về ý nghĩa.

### 1.2. Execution plan không phải explanation của kết quả

SQL `EXPLAIN` có thể cho biết query dùng index scan, hash join và aggregate. Điều đó trả lời “engine thực hiện query thế nào?”. Nó không nhất thiết trả lời “vì sao khách hàng A được xếp vào nhóm rủi ro cao?”.

Một explanation nghiệp vụ cần nối kết quả với:

- Các giá trị đầu vào liên quan.
- Các phép biến đổi và điều kiện đã ảnh hưởng.
- Quy tắc hoặc constraint được kích hoạt.
- Ngưỡng, cấu hình và phiên bản có hiệu lực.
- Lý do một nhánh được chọn hoặc một ứng viên bị loại.

Execution plan vẫn hữu ích để giải thích chi phí, độ trễ hoặc lỗi vận hành. Hãy dùng đúng loại bằng chứng cho đúng câu hỏi.

## 2. Xác định đối tượng cần giải thích

Trước khi thiết kế dữ liệu explanation, cần xác định hệ thống đang giải thích điều gì:

- Một dòng trong kết quả truy vấn.
- Một giá trị trong một cột được tính toán.
- Một quyết định của rule engine.
- Một lời giải của constraint solver.
- Một trạng thái được controller lựa chọn hoặc hành động reconcile.
- Một kết quả tổng hợp của window hoặc pipeline.

Phạm vi giải thích càng rõ, dữ liệu cần lưu càng dễ xác định.

### 2.1. Giải thích ở cấp dòng (row-level)

Ví dụ, một dòng được trả về vì thỏa điều kiện `status = 'PAID'` và `amount > 100`.

```text
Order ORD-1042 được đưa vào kết quả vì:
  status = 'PAID'       -> đúng
  amount = 250.00       -> 250.00 > 100 -> đúng
```

### 2.2. Giải thích ở cấp cột (column-level)

Một giá trị `net_amount` có thể được tính từ nhiều cột:

```text
net_amount = gross_amount - discount + shipping_fee
```

Explanation cần cho biết giá trị đầu vào nào được dùng, phép tính và quy tắc làm tròn. Chỉ lưu kết quả cuối `217.50` không đủ để tái dựng căn cứ.

### 2.3. Giải thích ở cấp quyết định (decision-level)

Một quyết định có thể chọn một trong nhiều hành động. Ví dụ, hệ thống duyệt, từ chối hoặc chuyển yêu cầu sang kiểm tra thủ công. Explanation cần chỉ ra các điều kiện dẫn đến nhánh được chọn và các nhánh khác không được chọn vì sao.

### 2.4. Giải thích ở cấp tổng hợp

Một chỉ số như doanh thu theo vùng có thể được tính từ hàng triệu dòng. Thay vì lưu toàn bộ dòng vào một explanation duy nhất, hệ thống có thể lưu lineage tới partition/snapshot, quy tắc lọc, phép tổng hợp và các mẫu record hỗ trợ truy vấn điều tra.

## 3. Thiết kế một explanation record có cấu trúc

Không nên chỉ lưu một câu văn tự do như `Được duyệt vì hợp lệ`. Hãy lưu dữ liệu có cấu trúc rồi tạo cách trình bày cho UI, log hoặc API.

Một mô hình khái niệm:

```json
{
  "explanationId": "exp-7f21",
  "decisionId": "decision-1042",
  "subject": {
    "type": "order",
    "id": "ORD-1042"
  },
  "outcome": "MANUAL_REVIEW",
  "reasonCodes": ["AMOUNT_THRESHOLD", "COUNTRY_REVIEW_LIST"],
  "evidence": [
    {
      "field": "amount",
      "valueReference": "orders.amount",
      "observed": "250.00",
      "operator": ">",
      "expected": "200.00"
    },
    {
      "field": "country",
      "valueReference": "orders.country",
      "observed": "XZ",
      "ruleReference": "review-countries-v4"
    }
  ],
  "ruleVersion": "review-policy@4.2.1",
  "inputSnapshot": "orders-snapshot-2026-12-09T10:00Z",
  "evaluatedAt": "2026-12-09T10:02:15Z"
}
```

Đây là schema minh họa, không phải chuẩn bắt buộc. Một explanation record thường cần:

- **Identity:** ID của explanation, decision, subject hoặc query.
- **Outcome:** kết quả hoặc hành động được chọn.
- **Reason codes:** mã lý do ổn định, có thể tra tài liệu.
- **Evidence:** dữ kiện, giá trị hoặc tham chiếu đã ảnh hưởng đến kết quả.
- **Rule/plan version:** phiên bản logic, schema, policy hoặc DSL.
- **Input reference:** snapshot, offset, partition hoặc ID của dữ liệu nguồn.
- **Time/context:** thời điểm đánh giá, tenant, actor hoặc execution context phù hợp.
- **Links:** liên kết tới trace, lineage, log hoặc audit record.

### 3.1. Dùng reason code ổn định

Reason code như `AMOUNT_THRESHOLD` có thể được hiển thị bằng nhiều ngôn ngữ mà không thay đổi định danh. Nó cũng giúp nhóm thống kê, viết test và tích hợp API.

Không nên dùng nguyên văn câu message làm mã. Câu chữ có thể thay đổi; semantics của reason code cần được quản lý phiên bản và tài liệu hóa.

### 3.2. Phân biệt evidence với kết luận

Evidence là dữ kiện đầu vào hoặc kết quả trung gian. Reason là cách diễn giải dữ kiện theo một quy tắc. Outcome là quyết định cuối.

Ví dụ:

- Evidence: `amount = 250`.
- Rule: `amount > 200`.
- Reason: `AMOUNT_THRESHOLD`.
- Outcome: `MANUAL_REVIEW`.

Nếu gộp cả bốn thành một câu, hệ thống khó kiểm tra xem lỗi nằm ở dữ liệu, rule hay phần diễn giải.

### 3.3. Ghi nguồn gốc của giá trị

Với mỗi evidence, lưu source reference đủ để truy ngược tới:

- Bảng/cột hoặc event field.
- File/record/partition/offset.
- Schema version.
- Transformation hoặc expression đã tạo ra giá trị.
- Snapshot hoặc thời điểm dữ liệu được đọc.

Không nhất thiết phải sao chép toàn bộ giá trị nhạy cảm vào explanation. Có thể lưu reference, hash, masked value hoặc truy vấn có kiểm soát tới kho dữ liệu gốc.

## 4. Data lineage: truy nguồn gốc dữ liệu qua các phép biến đổi

Data lineage mô tả dữ liệu đi từ nguồn nào qua các bước nào để tạo thành output.

Ví dụ pipeline:

```mermaid
flowchart LR
    A[orders.amount] --> C[Filter PAID]
    B[orders.status] --> C
    C --> D[Group by region]
    E[orders.region] --> D
    D --> F[SUM amount]
    F --> G[regional_revenue]
```

Lineage có thể được ghi ở nhiều mức:

- **Dataset-level:** bảng hoặc dataset nguồn nào tạo ra dataset đích.
- **Column-level:** cột output phụ thuộc vào cột input nào.
- **Row-level:** dòng output được tạo từ những dòng input nào.
- **Field/value-level:** một giá trị cụ thể được tính từ giá trị nào và biểu thức nào.

Mức chi tiết càng cao thì chi phí lưu trữ và xử lý càng lớn. Hãy chọn theo câu hỏi cần trả lời và yêu cầu kiểm toán.

### 4.1. Lineage không tự chứng minh quan hệ nhân quả

Nếu `risk_score` phụ thuộc `amount` và `country`, lineage cho biết hai trường được dùng trong phép tính. Nó không chứng minh trường nào là nguyên nhân duy nhất khiến một quyết định xảy ra nếu còn nhiều rule hoặc tương tác.

Để đưa ra kết luận nhân quả mạnh hơn, cần hiểu semantics của rule/model và các điều kiện phản thực (*counterfactual*) phù hợp. Tránh diễn giải “được dùng trong phép tính” thành “một mình nó gây ra quyết định”.

### 4.2. Lineage khi dữ liệu được tổng hợp

Với `SUM(amount)` theo `region`, output phụ thuộc vào tập record thỏa filter và khóa nhóm. Một explanation có thể lưu:

- Dataset snapshot và partition range.
- Predicate lọc.
- Group key.
- Aggregate function và semantics null.
- Số dòng đầu vào và số dòng bị loại.
- Tham chiếu tới dữ liệu chi tiết khi người dùng có quyền drill down.

Nếu không lưu danh sách từng record, vẫn có thể tái tạo bằng snapshot và query version khi dữ liệu nguồn được giữ bất biến.

## 5. Giải thích kết quả SQL: vì sao dòng được chọn?

SQL thường mô tả tập dòng cần trả về. Để giải thích một dòng, cần xác định predicate, join path, group và aggregate đã tạo ra nó.

Ví dụ:

```sql
SELECT o.order_id, o.customer_id, o.amount
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = 'PAID'
  AND c.country = 'VN'
  AND o.amount > 200;
```

Một explanation cho `ORD-1042` có thể là:

```text
ORD-1042 được trả về vì:
  orders.status = 'PAID'      -> TRUE
  customers.country = 'VN'    -> TRUE
  orders.amount = 250         -> 250 > 200 -> TRUE
  join customers.id = orders.customer_id -> có dòng khớp
```

### 5.1. Giải thích vì sao một dòng không xuất hiện

Đây là câu hỏi khó hơn. Một dòng có thể không xuất hiện vì:

- Không thỏa predicate.
- Không có dòng khớp trong inner join.
- Bị loại bởi `HAVING` sau aggregate.
- Bị giới hạn bởi `LIMIT` hoặc top-N.
- Bị loại bởi row-level security hoặc policy filter.
- Giá trị predicate là `UNKNOWN` do null.

Explanation cần xác định đúng điểm loại bỏ. Chỉ nói “không thỏa query” không đủ để người dùng sửa dữ liệu hoặc điều chỉnh điều kiện.

### 5.2. SQL null và three-valued logic

Trong SQL, predicate có thể là `TRUE`, `FALSE` hoặc `UNKNOWN`. Với `WHERE`, chỉ `TRUE` được giữ.

Ví dụ:

```sql
WHERE status <> 'PAID'
```

Nếu `status` là `NULL`, biểu thức thường trả `UNKNOWN`, nên dòng bị loại. Explanation cần nêu `status` null và semantics đã áp dụng, không nên báo đơn giản `status is not PAID`.

### 5.3. Inner join và outer join

Với inner join, dòng không có bản ghi khớp sẽ không xuất hiện. Với left join, dòng bên trái vẫn được giữ và các cột bên phải thành null.

Nếu người dùng hỏi vì sao một dòng bị mất, explanation cần chỉ ra join key và việc không tìm thấy match. Nếu predicate ở `WHERE` lọc cột bên phải của left join, nó có thể loại dòng null-extended; đây là khác biệt quan trọng khi giải thích.

### 5.4. Giải thích aggregate

Với một dòng output `region = NORTH, revenue = 150`, cần cho biết tập đầu vào nào góp phần tạo tổng, predicate nào chọn chúng và aggregate có bỏ qua null hay không.

Không nên chỉ lưu giá trị `150` nếu nghiệp vụ yêu cầu truy vết từng giao dịch. Nếu lưu lineage theo snapshot và expression version, có thể truy vấn lại tập record nguồn khi cần.

## 6. Provenance: bằng chứng về dữ liệu góp phần tạo kết quả

Data provenance là thông tin mô tả dữ liệu nguồn đã góp phần tạo ra output. Với một truy vấn, provenance có thể biểu diễn tập record đầu vào hoặc mối quan hệ giữa các record đầu vào và record đầu ra.

Ví dụ, nếu output `regional_revenue` được tạo từ ba đơn hàng `o1`, `o2`, `o3`, provenance có thể lưu:

```text
regional_revenue(NORTH, 150)
  <- o1.amount + o2.amount + o3.amount
  where each order.status = 'PAID'
```

### 6.1. Provenance theo record

Một cách đơn giản là lưu ID các record đóng góp. Cách này dễ hiểu nhưng có thể rất lớn nếu một output tổng hợp từ hàng triệu record.

### 6.2. Provenance biểu thức

Với truy vấn phức tạp, có thể biểu diễn provenance như một biểu thức mô tả phép kết hợp và lựa chọn dữ liệu. Một số hệ thống lý thuyết dùng provenance semirings để mô hình hóa ảnh hưởng của phép union và join.

Ở mức trực giác:

- Phép hợp có thể biểu diễn các nguồn thay thế bằng phép cộng.
- Phép join có thể biểu diễn sự phụ thuộc đồng thời bằng phép nhân.

Đây là mô hình toán học chuyên sâu; triển khai thực tế cần xác định rõ semantics của duplicate, null, aggregate và operator ngoài quan hệ.

### 6.3. Provenance không nhất thiết lưu raw data

Có thể lưu ID, offset, snapshot hoặc hash rồi truy xuất dữ liệu gốc theo quyền. Cách này giảm sao chép dữ liệu và tránh tạo thêm kho chứa thông tin nhạy cảm.

## 7. Giải thích quyết định của rule engine

Rule engine thường đánh giá một tập điều kiện rồi kích hoạt một hoặc nhiều rule. Để giải thích outcome, cần lưu rule nào được kiểm tra, rule nào match, rule nào bị loại và cơ chế giải quyết xung đột.

Ví dụ:

```text
RULE high_amount_review:
  IF order.amount > 200
  THEN decision = MANUAL_REVIEW

RULE trusted_customer:
  IF customer.trusted = true
  THEN decision = AUTO_APPROVE

RULE default_review:
  IF no previous decision
  THEN decision = MANUAL_REVIEW
```

Giả sử đơn hàng có amount 250 và khách hàng trusted. Cả hai rule đầu có thể match. Kết quả phụ thuộc priority, salience, agenda strategy hoặc quy tắc kết hợp đã định nghĩa.

Explanation cần ghi:

- Rule nào match.
- Rule nào không match và điều kiện nào sai.
- Thứ tự hoặc priority áp dụng.
- Conflict resolution đã chọn rule nào.
- Rule nào bị bỏ qua sau khi quyết định đã được chốt.

Không nên giải thích chỉ bằng rule cuối cùng nếu nhiều rule cùng ảnh hưởng.

### 7.1. Rule firing trace

Một rule firing trace có thể lưu chuỗi sự kiện:

```text
1. Evaluate high_amount_review
   amount = 250; threshold = 200 -> MATCH
2. Evaluate trusted_customer
   trusted = true -> MATCH
3. Resolve conflict
   priority(high_amount_review) = 100
   priority(trusted_customer) = 50
4. Apply high_amount_review
   outcome = MANUAL_REVIEW
```

Trace giúp giải thích vì sao một rule được chọn khi nhiều rule cùng thỏa điều kiện.

### 7.2. Rule không match cũng có giá trị giải thích

Ví dụ `trusted_customer` có thể không match vì `trusted` là null, chứ không phải false. Nếu rule engine dùng three-valued logic hoặc có defaulting, cần ghi semantics tương ứng.

## 8. Giải thích constraint và kết quả solver

Constraint solver tìm một lời giải thỏa các ràng buộc hoặc chứng minh không có lời giải trong mô hình đã khai báo.

Ví dụ:

```text
capacity(workerA) <= 8
capacity(workerB) <= 8
assigned(task1) + assigned(task2) + assigned(task3) <= capacity(workerA)
task1 must run on workerA
task2 must run on workerA
task3 must run on workerA
```

Nếu tổng nhu cầu của ba task vượt capacity workerA, solver có thể báo unsatisfiable.

### 8.1. Unsatisfiable core

Một *unsatisfiable core* là tập con các constraint đã đủ để chứng minh mô hình không có lời giải. Nó giúp người dùng tìm nhóm ràng buộc xung đột.

Ví dụ explanation:

```text
Không thể lập lịch ba task trên workerA vì:
  C1: workerA có capacity tối đa 8
  C2: task1 bắt buộc chạy trên workerA, cần 4
  C3: task2 bắt buộc chạy trên workerA, cần 3
  C4: task3 bắt buộc chạy trên workerA, cần 3
  Tổng nhu cầu = 10 > 8
```

Unsatisfiable core không nhất thiết là tập constraint nhỏ nhất, trừ khi solver bảo đảm minimality. Giao diện cần nói rõ đây là một tập đủ để chứng minh xung đột hay một tập tối thiểu.

### 8.2. Giải thích vì sao một lựa chọn được chọn

Nếu solver tìm được nhiều lời giải, kết quả được chọn có thể phụ thuộc objective function hoặc tie-breaker. Explanation nên nêu:

- Constraint bắt buộc đã thỏa.
- Objective được tối ưu.
- Giá trị objective của lời giải được chọn.
- Các tie-breaker hoặc thứ tự ưu tiên.
- Nếu có, khoảng cách giữa lời giải tốt nhất và các ứng viên khác.

Chỉ nói “solver found a solution” không giải thích vì sao lời giải này được ưu tiên.

### 8.3. Không nhầm infeasible với timeout

Solver trả `UNSAT` có nghĩa mô hình được chứng minh không có lời giải theo semantics và assumptions đã dùng. Solver timeout hoặc hết tài nguyên có thể chỉ có nghĩa chưa tìm thấy lời giải. Hai trạng thái phải được phân biệt trong diagnostic và explanation.

## 9. Giải thích kết quả Java Stream và pipeline trong ứng dụng

Java Stream thường biến đổi dữ liệu qua chuỗi `filter`, `map`, `flatMap`, `distinct`, `sorted` và reduction. Nếu cần giải thích vì sao một phần tử có mặt hoặc bị loại, hãy xác định stage và điều kiện đã tác động.

Ví dụ:

```java
List<Order> flagged = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .filter(order -> order.amount().compareTo(new BigDecimal("200")) > 0)
    .toList();
```

Một explanation cho order `ORD-1042` có thể ghi:

```text
filter status == PAID: PASS
filter amount > 200: PASS (250.00 > 200.00)
result: INCLUDED
```

Một order khác có thể bị loại ở filter đầu tiên. Nếu không instrument pipeline, output cuối không cho biết phần tử đã bị loại ở stage nào.

### 9.1. Instrumentation không nên làm thay đổi semantics

Việc thêm logging hoặc counter vào lambda có thể làm thay đổi side effect, timing và khả năng chạy song song. Hãy ưu tiên:

- Predicate thuần có thể được đánh giá trong chế độ explain riêng.
- Instrumentation ở ranh giới stage do pipeline kiểm soát.
- Counter tổng hợp thay vì log từng record nếu không cần row-level detail.
- Sampling hoặc trace có giới hạn khi dữ liệu lớn.

Không nên gọi lại một function không thuần chỉ để tạo explanation; lần gọi thứ hai có thể cho kết quả khác hoặc phát side effect mới.

### 9.2. Explain mode và execute mode

Một số hệ thống có thể chạy chế độ giải thích để ghi lại stage decisions, còn chế độ production chỉ ghi metadata tối thiểu. Nếu explain mode đánh giá lại pipeline, cần bảo đảm dữ liệu và context giống lần chạy cần giải thích.

### 9.3. Parallel Stream

Với parallel stream, thứ tự xử lý không nhất thiết là encounter order. Explanation nên ghi stage/partition hoặc event ID, không dựa vào thứ tự log để suy ra thứ tự quyết định. Shared mutable state trong instrumentation có thể tạo race hoặc thay đổi kết quả; dùng collector hoặc cơ chế thread-safe phù hợp.

## 10. Giải thích desired state và quyết định reconcile

Controller khai báo so sánh desired state với observed state rồi quyết định hành động để đưa hệ thống tới trạng thái mong muốn.

Ví dụ:

```yaml
service:
  replicas: 3
  image: registry.example/app:v2
```

Observed state hiện có 2 replica sẵn sàng. Controller có thể quyết định tạo thêm một replica.

Một explanation hữu ích:

```text
Desired replicas: 3
Observed ready replicas: 2
Difference: +1
Action: create one replica
Reason: observed state does not satisfy desired replica count
```

Nếu controller không tạo được replica vì quota, explanation cần nối quyết định với lỗi API hoặc điều kiện tài nguyên:

```text
Action not completed: create replica
Reason: namespace quota exceeded
Requested: 1 CPU
Available quota: 0.5 CPU
```

### 10.1. Desired, observed và action là ba lớp riêng

- Desired state là mục tiêu người dùng khai báo.
- Observed state là điều controller đọc được từ hệ thống.
- Action là thao tác controller quyết định thực hiện.

Explanation nên lưu cả ba. Nếu chỉ lưu action `create replica`, người vận hành không biết controller đang cố đạt mục tiêu nào và observed state lúc đó ra sao.

### 10.2. Reconciliation lặp lại

Controller thường chạy nhiều lần. Một lần reconcile có thể không tạo thay đổi nếu observed state đã đạt desired state. Explanation cần cho biết lần này là no-op, retry, update hay rollback, đồng thời gắn với generation/resource version phù hợp.

### 10.3. Không nhầm quyết định với thành công

Controller có thể quyết định tạo resource nhưng API từ chối. Explanation cần phân biệt `planned action`, `attempted action` và `completed action`. Nếu gộp chúng, UI có thể hiển thị “đã tạo” dù thao tác thất bại.

## 11. Counterfactual: điều gì sẽ làm kết quả thay đổi?

Một explanation sâu hơn có thể trả lời câu hỏi “nếu một điều kiện khác đi thì kết quả có đổi không?”. Đây là *counterfactual explanation*.

Ví dụ:

```text
Outcome hiện tại: MANUAL_REVIEW
Rule: amount > 200
Observed amount: 250

Counterfactual:
Nếu amount <= 200 và các điều kiện khác giữ nguyên,
rule AMOUNT_THRESHOLD sẽ không còn match.
```

Counterfactual hữu ích để hiểu ranh giới quyết định, nhưng phải nêu rõ giả định “các điều kiện khác giữ nguyên”. Nếu các rule tương tác hoặc có side effect, thay đổi một trường có thể làm thay đổi nhiều phần khác.

### 11.1. Minimal change

Một hệ thống có thể tìm thay đổi nhỏ nhất đủ để đổi outcome, ví dụ giảm `amount` xuống ngưỡng 200 hoặc thấp hơn. Nhưng “nhỏ nhất” cần định nghĩa metric: chênh lệch số học, số trường thay đổi, chi phí nghiệp vụ hay khoảng cách trong không gian constraint.

### 11.2. Counterfactual không phải lời khuyên tự động

Explanation cho biết một thay đổi có thể làm outcome khác theo mô hình hiện tại. Nó không khẳng định thay đổi đó hợp pháp, khả thi hoặc nên được thực hiện. UI cần phân biệt phân tích giả định với hướng dẫn hành động.

## 12. Vì sao một kết quả không xuất hiện?

“Why-not explanation” giải thích vì sao một dòng, ứng viên hoặc hành động không xuất hiện trong kết quả.

Các nguyên nhân phổ biến:

- Predicate không thỏa.
- Join không tìm thấy match.
- Null tạo kết quả `UNKNOWN`.
- Constraint loại ứng viên vì xung đột.
- Rule khác có priority cao hơn.
- Policy/authorization ẩn kết quả.
- Limit/top-N chỉ giữ một tập ứng viên.
- Resource hoặc execution failure khiến kết quả chưa được tạo.

Ví dụ SQL:

```text
Order ORD-1043 không xuất hiện vì:
  status = 'PENDING' -> predicate status = 'PAID' không thỏa
  các điều kiện sau không cần đánh giá cho dòng này
```

Ví dụ constraint:

```text
Worker B không được chọn vì:
  task cần 6 CPU
  worker B còn 4 CPU capacity
  constraint capacity would be violated
```

### 12.1. Không đánh giá mọi ứng viên nếu quá tốn kém

Why-not explanation có thể đòi hỏi kiểm tra nhiều ứng viên không được chọn. Với tập dữ liệu lớn, hãy giới hạn phạm vi hoặc chỉ giải thích các ứng viên người dùng yêu cầu.

### 12.2. Phân biệt “bị loại” với “chưa được xét”

Một ứng viên không xuất hiện có thể chưa được engine xử lý vì query bị hủy, timeout hoặc partition chưa hoàn tất. Không nên gán reason `FILTERED_OUT` nếu engine không có bằng chứng rằng predicate đã được đánh giá.

Explanation cần phân biệt:

- Evaluated and rejected.
- Not evaluated.
- Evaluation failed.
- Result not yet complete.

## 13. Phiên bản hóa và tái lập explanation

Một quyết định chỉ có thể được giải thích chính xác nếu biết logic và dữ liệu nào đã có hiệu lực tại thời điểm quyết định.

Hãy lưu những phiên bản phù hợp:

- DSL/query/rule version.
- Schema/catalog version.
- Function/UDF/plugin version.
- Configuration và feature flag version.
- Model/solver version nếu có.
- Connector/engine version khi ảnh hưởng semantics.
- Input snapshot hoặc source offsets.
- Timezone, locale và context có ảnh hưởng kết quả.

### 13.1. Replay cần dữ liệu và logic bất biến

Để tái tạo một kết quả, cần biết dữ liệu nguồn tại thời điểm đó. Nếu bảng nguồn đã bị cập nhật, chạy lại cùng SQL trên dữ liệu hiện tại không tái tạo quyết định cũ.

Có thể dùng snapshot, event log, versioned table hoặc immutable input reference. Cần ghi cả logic version và context.

### 13.2. Determinism và nondeterminism

Hàm random, clock, external API, thứ tự không xác định hoặc dữ liệu mutable có thể làm kết quả replay khác. Nếu chúng ảnh hưởng quyết định, cần lưu output của dependency hoặc seed/context cần thiết, hoặc ghi rõ kết quả không thể tái lập chính xác.

### 13.3. Explanation phải khớp lần chạy thật

Không nên chạy lại rule hoặc query sau sự kiện để tạo explanation rồi trình bày như thể đó là trace của lần chạy gốc. Nếu logic hoặc dữ liệu đã đổi, kết quả tính lại có thể khác.

Hãy phân biệt:

- **Recorded explanation:** bằng chứng được ghi trong lần chạy thực tế.
- **Reconstructed explanation:** được tái dựng từ snapshot và phiên bản logic đã lưu.
- **Hypothetical explanation:** mô phỏng điều gì sẽ xảy ra với input hoặc rule khác.

Ba loại này có mức độ bằng chứng khác nhau và cần được gắn nhãn rõ.

## 14. Kết hợp explanation với observability

Explanation trả lời vì sao; logs, metrics và traces cung cấp bằng chứng về quá trình vận hành.

Một mô hình liên kết có thể là:

```mermaid
flowchart TD
    A[Decision / output ID] --> B[Explanation record]
    B --> C[Input lineage]
    B --> D[Rule and version]
    B --> E[Execution trace]
    E --> F[Logs]
    E --> G[Metrics]
    E --> H[Operator/task spans]
```

Nên có identifier chung như `decisionId`, `queryId`, `jobId`, `traceId` hoặc `correlationId` để đi từ UI explanation tới log và trace.

### 14.1. Logs

Log nên ghi các sự kiện quan trọng như rule matched, operator failed, action attempted hoặc commit completed. Không nên log mọi record ở production nếu volume lớn và không có giới hạn.

### 14.2. Metrics

Metric tổng hợp cho biết hệ thống có bất thường không:

- Số quyết định theo outcome/reason code.
- Số record bị loại theo nhóm predicate.
- Tỷ lệ rule match và conflict.
- Số constraint unsatisfiable và timeout.
- Số reconcile no-op/success/failure.
- Tỷ lệ explanation được tạo thành công.
- Kích thước lineage và chi phí ghi explanation.

Metric tổng hợp không thay thế evidence cho một quyết định cá thể, nhưng giúp phát hiện xu hướng và kiểm soát chất lượng.

### 14.3. Distributed trace

Trace cho biết quyết định đi qua service, operator hoặc connector nào. Một span có thể gắn attribute như rule ID, operator type hoặc dataset version; tránh đưa raw payload nhạy cảm vào span.

## 15. Bảo mật và quyền truy cập explanation

Explanation có thể chứa dữ liệu nhạy cảm hơn output cuối, vì nó phơi bày lý do, trường đầu vào, policy và các quy tắc nội bộ.

Các nguyên tắc:

- Chỉ hiển thị evidence mà người xem có quyền truy cập.
- Mask hoặc redact thông tin cá nhân, token và bí mật.
- Không tiết lộ rule nội bộ hoặc threshold bảo mật cho mọi đối tượng.
- Phân biệt explanation cho người dùng, vận hành và kiểm toán.
- Audit việc truy cập explanation có dữ liệu nhạy cảm.
- Giới hạn thời gian lưu và phạm vi dữ liệu theo policy.
- Không cho phép người dùng sửa explanation record đã được ghi như bằng chứng.

### 15.1. Explanation nhiều mức chi tiết

Một người dùng cuối có thể chỉ cần reason code và câu giải thích ngắn. Nhân viên hỗ trợ có thể cần field evidence đã mask. Kiểm toán viên được cấp quyền có thể cần rule version và nguồn dữ liệu chi tiết.

Hãy thiết kế mức chi tiết theo role và purpose. Không nên trả cùng một payload đầy đủ cho mọi caller.

### 15.2. Chống giả mạo và sửa đổi

Với quyết định quan trọng, có thể lưu audit event append-only, checksum hoặc chữ ký của record. Mục tiêu là phát hiện thay đổi trái phép và chứng minh explanation khớp với lần đánh giá. Cơ chế cần phù hợp threat model và không nên được xem là thay thế kiểm soát quyền.

## 16. Chi phí và chiến lược thu thập explanation

Ghi mọi chi tiết ở cấp record có thể làm tăng storage, CPU và network. Không phải workload nào cũng cần cùng mức chi tiết.

Các chiến lược:

- **Always-on summary:** luôn lưu outcome, reason code, version và correlation ID.
- **On-demand detail:** chỉ tạo lineage chi tiết khi có yêu cầu điều tra.
- **Sampling:** lưu chi tiết cho một tỷ lệ trường hợp hoặc nhóm request.
- **Selective capture:** lưu đầy đủ cho quyết định rủi ro cao hoặc lỗi.
- **Aggregated provenance:** lưu partition, snapshot, count và expression thay vì từng record.
- **Retention tiers:** lưu summary lâu hơn, evidence chi tiết trong thời hạn ngắn hơn theo policy.

Nếu chỉ tạo explanation sau khi có khiếu nại, hãy bảo đảm dữ liệu và logic snapshot vẫn còn để tái dựng. Nếu không, cần ghi summary/evidence tối thiểu ngay tại thời điểm quyết định.

## 17. Kiểm thử chất lượng explanation

Một hệ thống có thể trả đúng kết quả nhưng giải thích sai hoặc thiếu. Vì vậy, explanation cần được kiểm thử như một phần của contract.

### 17.1. Kiểm tra reason code

Với từng input fixture, xác nhận:

- Outcome đúng.
- Reason code đúng.
- Evidence trỏ đúng field/source.
- Rule/version đúng.
- Explanation không ghi một điều kiện chưa được đánh giá.

### 17.2. Kiểm tra lineage

- Mỗi output column có source lineage phù hợp.
- Join lineage giữ đúng quan hệ record.
- Aggregate lineage phản ánh tập record đóng góp.
- Filter lineage ghi được điều kiện chọn/loại nếu yêu cầu.
- Schema và snapshot reference có thể truy xuất.

### 17.3. Kiểm tra why-not

Tạo fixture cho mỗi cách loại bỏ: predicate false, null/unknown, join miss, constraint conflict, policy filter, limit và execution incomplete. Xác nhận hệ thống phân biệt `rejected`, `not evaluated`, `failed` và `pending`.

### 17.4. Kiểm tra counterfactual

Thay một input có kiểm soát và xác nhận explanation nêu đúng điều kiện thay đổi. Nếu nhiều rule tương tác, kiểm tra các thay đổi đồng thời và không khẳng định một field là nguyên nhân duy nhất khi chưa chứng minh.

### 17.5. Kiểm tra bảo mật

- Role không đủ quyền không xem được evidence nhạy cảm.
- Secret không xuất hiện trong message, trace hoặc log.
- Masking nhất quán giữa UI và API.
- Audit ghi nhận truy cập explanation có kiểm soát.

### 17.6. Kiểm tra replay

Chạy lại cùng snapshot và version, so sánh outcome, reason code và evidence. Nếu kết quả khác do nondeterminism được chấp nhận, explanation cần ghi nguyên nhân và mức độ không tái lập.

## 18. Ví dụ thiết kế explanation end-to-end

Giả sử pipeline quyết định đơn hàng nào cần kiểm tra thủ công.

Đặc tả logic:

```text
decision review_order(order, customer):
    high_amount = order.amount > 200
    restricted_country = customer.country in REVIEW_COUNTRIES

    if high_amount or restricted_country:
        return MANUAL_REVIEW
    else:
        return AUTO_APPROVE
```

Input:

```json
{
  "order": {
    "id": "ORD-1042",
    "amount": 250.00
  },
  "customer": {
    "id": "CUS-17",
    "country": "VN"
  }
}
```

Giả sử `REVIEW_COUNTRIES` không chứa `VN`. Explanation:

```text
Decision: MANUAL_REVIEW

Evidence:
  order.amount = 250.00
  threshold = 200.00
  high_amount = TRUE

  customer.country = VN
  VN in REVIEW_COUNTRIES = FALSE

Reason:
  AMOUNT_THRESHOLD matched

Rule version:
  review-order@3.4

Input snapshot:
  order-event-offset = 918221
  customer-profile-version = 17
```

Explanation cho thấy chỉ cần một trong hai điều kiện đúng để chọn `MANUAL_REVIEW`; trong trường hợp này, `high_amount` là điều kiện match. Không nên nói cả hai điều kiện đều gây ra outcome.

Counterfactual đơn giản:

```text
Nếu amount giảm xuống 200.00 hoặc thấp hơn,
và country vẫn là VN với cùng rule version,
thì cả hai điều kiện sẽ false và outcome sẽ là AUTO_APPROVE.
```

Điều này giả định không có rule khác hoặc policy ngoài ví dụ tác động tới quyết định.

## 19. Những anti-pattern trong thiết kế explainability

| Anti-pattern | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| Chỉ lưu outcome | Không có căn cứ để giải thích | Lưu reason code, evidence và version. |
| Dùng execution plan làm explanation nghiệp vụ | Plan mô tả cách chạy, không nhất thiết mô tả vì sao kết quả được chọn | Bổ sung rule trace và data provenance. |
| Chỉ giải thích kết quả được chọn | Người dùng không biết vì sao ứng viên khác bị loại | Hỗ trợ why-not với trạng thái evaluated/rejected/not evaluated. |
| Ghi một câu tự do | Khó test, dịch và tích hợp | Lưu explanation record có cấu trúc. |
| Chạy lại logic để tạo explanation | Dữ liệu/logic có thể đã đổi hoặc side effect bị lặp | Ghi evidence trong lần chạy gốc hoặc tái dựng từ snapshot/version. |
| Log toàn bộ payload | Tốn kém và có thể lộ dữ liệu | Lưu reference, mask và áp dụng quyền. |
| Không lưu rule/schema version | Không tái lập được quyết định cũ | Version hóa logic và input context. |
| Xem lineage là quan hệ nhân quả | Diễn giải quá mức bằng chứng | Phân biệt dependency với causal claim. |
| Bỏ qua null và điều kiện chưa đánh giá | Explanation có thể sai | Ghi TRUE/FALSE/UNKNOWN và trạng thái đánh giá. |
| Không ghi conflict resolution | Không hiểu vì sao rule này thắng rule khác | Lưu priority, agenda và quyết định chọn nhánh. |
| Gộp planned với completed action | Báo thành công khi thao tác chưa hoàn tất | Lưu attempted/completed/failed riêng. |

## 20. Quy trình xây dựng khả năng giải thích

Khi thêm explainability cho một query, rule engine hoặc controller, có thể đi theo các bước:

1. **Xác định câu hỏi:** người dùng cần biết vì sao output xuất hiện, vì sao bị loại hay vì sao action được chọn?
2. **Chọn mức giải thích:** dataset, column, row, decision hay constraint.
3. **Định nghĩa reason code:** ổn định, có tài liệu và version khi semantics thay đổi.
4. **Xác định evidence:** input field, rule, predicate, constraint và trạng thái đánh giá.
5. **Thiết kế lineage:** source, transformation, snapshot, schema và output reference.
6. **Lưu execution context:** logic version, configuration, actor, time và correlation ID.
7. **Định nghĩa why-not:** phân biệt rejected, not evaluated, failed và pending.
8. **Xác định replay/counterfactual:** ghi giả định và phân biệt recorded với hypothetical.
9. **Thiết kế quyền:** masking, role, retention và audit access.
10. **Kiểm soát chi phí:** summary, sampling, on-demand detail hoặc aggregated provenance.
11. **Kiểm thử:** outcome, reason, evidence, lineage, security và replay.
12. **Tích hợp observability:** liên kết explanation với trace, log, metric và execution plan.

## 21. Liên hệ với lập trình khai báo

Lập trình khai báo tách điều người dùng muốn khỏi cách engine thực hiện. Sự tách biệt đó đem lại tự do tối ưu, nhưng cũng khiến người dùng cần bằng chứng để hiểu kết quả.

Một hệ thống explainable nên trả lời được hai nhóm câu hỏi:

- **Ngữ nghĩa:** dữ liệu và quy tắc nào khiến kết quả hoặc quyết định này đúng theo đặc tả?
- **Vận hành:** engine, operator, connector và dependency nào đã thực thi đặc tả, với phiên bản và trạng thái nào?

SQL lineage giúp truy nguồn dữ liệu; rule trace cho biết điều kiện nào match; constraint explanation cho biết ràng buộc xung đột; Java pipeline instrumentation cho biết stage nào giữ hoặc loại phần tử; desired-state explanation cho biết controller chọn action nào để hội tụ. Khi các bằng chứng được liên kết bằng ID và version, người dùng có thể hiểu kết quả mà không cần dựa vào phỏng đoán.

## Kết luận

Thiết kế explainability cần bắt đầu từ câu hỏi cụ thể mà người dùng muốn trả lời. Hãy lưu outcome cùng reason code, evidence, lineage, rule/schema version và input reference; giải thích cả kết quả được chọn lẫn ứng viên bị loại; phân biệt dependency với quan hệ nhân quả; và nối explanation với execution trace để kiểm tra vận hành.

Explanation phải phản ánh đúng lần chạy thực tế, không âm thầm tính lại bằng dữ liệu hoặc logic mới. Với hệ thống quan trọng, cần kiểm soát quyền truy cập, masking, retention và audit. Khi explanation trở thành một phần có cấu trúc của hợp đồng hệ thống, kết quả khai báo dễ kiểm tra, tái lập và tin cậy hơn.
