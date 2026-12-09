# Chọn từ vựng, khái niệm và mức biểu đạt theo người sử dụng

Domain-Specific Language (DSL) là ngôn ngữ được thiết kế để mô tả một miền vấn đề hoặc một nhóm công việc cụ thể. Một DSL tốt giúp người dùng diễn đạt điều họ cần bằng những khái niệm quen thuộc của công việc. Nó không buộc người dùng phải hiểu toàn bộ chi tiết của engine, database, framework hay hạ tầng bên dưới.

Thiết kế DSL vì vậy bắt đầu từ người sử dụng và quyết định họ cần đưa ra, không bắt đầu từ việc chọn YAML, JSON hay một parser. Từ vựng, khái niệm và mức biểu đạt phải phù hợp với nhiệm vụ, kiến thức, quyền hạn và trách nhiệm của người viết đặc tả. Cùng một yêu cầu có thể cần cách diễn đạt khác nhau cho chuyên gia nghiệp vụ, lập trình viên và người vận hành.

Trong lập trình khai báo, DSL có thể mô tả truy vấn, quy tắc, constraint, pipeline dữ liệu, policy hoặc trạng thái mong muốn. Người viết nêu kết quả hay điều kiện cần đạt; engine diễn giải đặc tả, lập kế hoạch và thực thi. DSL cần làm rõ ranh giới giữa điều người dùng khai báo và hành vi do engine chịu trách nhiệm.

## 1. Bắt đầu từ người dùng và công việc của họ

Không có một DSL tối ưu cho mọi nhóm người dùng. Trước khi chọn từ vựng, cần xác định ai viết đặc tả, ai đọc, ai phê duyệt và ai chịu trách nhiệm khi kết quả sai.

| Người sử dụng | Công việc chính | Điều họ cần thấy |
|---|---|---|
| Chuyên gia nghiệp vụ | Diễn đạt policy, điều kiện và ngoại lệ | Thuật ngữ nghiệp vụ, ví dụ gần thực tế, lý do được/không được |
| Nhà phân tích dữ liệu | Chọn dữ liệu, lọc và tổng hợp | Trường dữ liệu, phép lọc, nhóm, phép tổng hợp |
| Lập trình viên | Tích hợp DSL vào ứng dụng | Kiểu dữ liệu, API, AST, validation, khả năng test |
| Người vận hành | Cấu hình và điều chỉnh môi trường | Tài nguyên, giới hạn, trạng thái, lỗi và tác động triển khai |
| Quản trị viên/policy owner | Kiểm soát quyền và thay đổi | Phạm vi áp dụng, audit, phê duyệt, version và rollback |

Một chuyên gia nghiệp vụ có thể hiểu “đơn hàng ưu tiên” nhưng không biết customer.priority_flag = true. Người vận hành có thể hiểu “ba bản sao” nhưng không muốn viết trực tiếp cấu trúc Deployment API. Lập trình viên lại cần biết chính xác field nào được bind, kiểu dữ liệu gì và lỗi được báo ở đâu.

### Phân tích nhiệm vụ trước khi phỏng vấn từ vựng

Hãy hỏi người dùng:

- Họ cần mô tả điều gì: truy vấn, policy, workflow hay trạng thái mong muốn?
- Họ thường dùng danh từ và động từ nào khi giải thích công việc?
- Họ cần viết từ đầu hay chủ yếu chỉnh sửa mẫu có sẵn?
- Họ có hiểu cấu trúc lồng nhau, biểu thức Boolean và kiểu dữ liệu không?
- Họ cần nhìn thấy kết quả dự kiến trước khi áp dụng không?
- Sai sót nào gây hậu quả lớn và cần ngăn chặn?
- Họ cần quyền biểu đạt đến mức nào?
- Ai sẽ đọc và bảo trì đặc tả sau sáu tháng?

Nên quan sát cách họ giải quyết công việc hiện tại. Từ vựng người dùng thực sự dùng thường đáng tin hơn các thuật ngữ mà nhóm kỹ thuật tự nghĩ ra trong phòng họp.

## 2. Dùng ngôn ngữ chung của miền

Trong Domain-Driven Design, Ubiquitous Language là ngôn ngữ chung được nhóm phát triển và chuyên gia miền sử dụng nhất quán trong trao đổi, mô hình và mã nguồn.

DSL nên phản ánh ngôn ngữ chung này:

- Dùng cùng một tên cho cùng một khái niệm.
- Tránh dùng một từ cho nhiều ý nghĩa khác nhau.
- Phân biệt trạng thái, hành động, điều kiện và kết quả.
- Giữ các ngoại lệ và ranh giới nghiệp vụ trong mô hình.
- Tránh để tên field nội bộ của database quyết định từ vựng công khai.

Ví dụ, hệ thống bán hàng có các khái niệm:

| Thuật ngữ miền | Ý nghĩa cần thống nhất |
|---|---|
| Đơn hàng đã thanh toán | Payment đã được xác nhận thành công |
| Đơn hàng được chấp nhận | Đơn hàng vượt qua các điều kiện nghiệp vụ để tiếp tục |
| Đơn hàng sẵn sàng giao | Hàng đã được chuẩn bị và các điều kiện giao đã thỏa |
| Khách hàng ưu tiên | Khách hàng có membership hoặc policy cụ thể |
| Vùng phục vụ | Khu vực mà phương thức giao hàng được hỗ trợ |

Không nên dùng “đã xử lý” nếu người dùng có thể hiểu nó là đã thanh toán, đã đóng gói hoặc đã giao. Thuật ngữ mơ hồ sẽ lan vào DSL và làm kết quả khó giải thích.

### Tạo glossary có ví dụ và phản ví dụ

Một glossary tốt không chỉ ghi định nghĩa. Nó nên có:

- Tên chính thức.
- Định nghĩa nghiệp vụ.
- Ví dụ hợp lệ.
- Trường hợp gần giống nhưng không hợp lệ.
- Chủ sở hữu khái niệm.
- Quan hệ với các khái niệm khác.

Ví dụ, “đơn hàng đã thanh toán” cần phân biệt với “đã gửi yêu cầu thanh toán” và “đã được cổng thanh toán tiếp nhận”. Những trạng thái này có thể khác nhau về thời điểm và bảo đảm.

## 3. Chọn danh từ, động từ và toán tử có ý nghĩa

Từ vựng DSL thường gồm:

- **Danh từ:** Order, Customer, Product, Region, Replica, Dataset.
- **Thuộc tính:** status, total, delivery method, capacity.
- **Động từ:** include, exclude, require, match, group, sort, ensure.
- **Toán tử:** equals, greater than, within, before, and, or, not.
- **Giá trị miền:** PAID, CANCELLED, PRIORITY, HOME_DELIVERY.

Tên nên nói rõ đối tượng và ý định. Ví dụ:

~~~text
include orders where status is PAID
~~~

dễ đọc hơn:

~~~text
select rows where st = 2
~~~

nhưng chỉ khi orders, status và PAID thực sự là các khái niệm ổn định với người dùng.

### Dùng động từ theo loại thao tác

Không nên trộn lẫn động từ chỉ truy vấn và động từ chỉ thay đổi trạng thái:

| Ý định | Động từ có thể dùng | Ví dụ |
|---|---|---|
| Đọc dữ liệu | find, select, list, show | Find paid orders |
| Kiểm tra điều kiện | require, match, validate | Require an active customer |
| Tính toán | calculate, derive, aggregate | Calculate order total |
| Yêu cầu thay đổi | create, reserve, release, ensure | Reserve inventory |
| Mô tả trạng thái mong muốn | ensure, maintain, declare | Ensure three replicas |

Động từ ensure có thể hàm ý controller sẽ tiếp tục reconcile cho đến khi đạt trạng thái. Động từ create thường mô tả một yêu cầu tạo mới cụ thể. Hai từ này không thể thay thế nhau trong mọi DSL.

### Tránh viết tắt khó hiểu

Tên như ordSt, custFlg hoặc pmtOK có thể ngắn với người viết mã cũ nhưng gây khó khăn cho người mới, chuyên gia nghiệp vụ và công cụ tìm kiếm tài liệu. Chỉ dùng viết tắt khi đó là thuật ngữ phổ biến trong miền và có glossary.

## 4. Chọn đúng mức trừu tượng

Mức biểu đạt là lượng chi tiết mà người dùng phải chỉ định. Một DSL quá thấp buộc người dùng thao tác với cấu trúc kỹ thuật. Một DSL quá cao có thể che giấu các quyết định quan trọng và không cho người dùng diễn đạt ngoại lệ.

Có thể hình dung ba mức:

1. **Mức nghiệp vụ:** mô tả mục tiêu bằng khái niệm công việc.
2. **Mức mô hình:** mô tả điều kiện, quan hệ, policy và giới hạn.
3. **Mức thực thi:** mô tả chi tiết API, bảng, class, resource hoặc thao tác engine.

Ví dụ với giao hàng:

**Mức nghiệp vụ**

~~~text
Ưu tiên giao đơn hàng đã thanh toán cho khách hàng ưu tiên.
~~~

**Mức mô hình**

~~~text
priority =
    paymentStatus is PAID
    AND customerTier is PRIORITY
~~~

**Mức thực thi**

~~~sql
SELECT o.id
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.payment_status = 'PAID'
  AND c.tier = 'PRIORITY';
~~~

Không có mức nào luôn tốt hơn. Người dùng nghiệp vụ có thể cần mức đầu để tạo policy; lập trình viên cần mức mô hình để review; database engineer cần SQL và execution plan để tối ưu.

### Dấu hiệu DSL quá thấp

- Người dùng phải biết tên bảng, cột hoặc class nội bộ.
- Policy chứa nhiều chi tiết về join, index hoặc transaction dù người dùng không quản lý chúng.
- Một thay đổi schema làm hỏng nhiều đặc tả công khai.
- Người dùng phải sao chép boilerplate để diễn đạt một khái niệm nghiệp vụ đơn giản.

### Dấu hiệu DSL quá cao

- Người dùng không thể thấy điều kiện thực sự được áp dụng.
- Mặc định quan trọng bị ẩn.
- Các ngoại lệ phổ biến không thể diễn đạt.
- Engine tự quyết định thay người dùng những điều cần được phê duyệt.
- Không thể giải thích vì sao một đối tượng được chọn hoặc bị loại.

### Giữ quyền kiểm soát ở đúng nơi

Người dùng nên điều khiển các quyết định thuộc trách nhiệm của họ. Engine nên tự chọn những chi tiết triển khai không ảnh hưởng đến hợp đồng công khai, chẳng hạn chọn execution plan SQL hoặc thứ tự tối ưu phép lọc khi semantics cho phép.

Người viết policy có thể quyết định “đơn hàng phải được thanh toán”. Họ không nhất thiết cần chọn index nào. Nhưng nếu engine tự quyết định “khách hàng ưu tiên được miễn phí giao hàng” mà policy owner chưa phê duyệt, DSL đã vượt quá quyền được giao.

## 5. Chọn hình thức DSL theo kỹ năng và môi trường người dùng

DSL có thể được biểu diễn theo nhiều hình thức. Cú pháp không phải bản thân semantics; cùng một mô hình có thể có nhiều bề mặt biểu đạt.

| Hình thức | Điểm mạnh | Giới hạn | Phù hợp khi |
|---|---|---|---|
| Ngôn ngữ văn bản riêng | Có thể gần ngôn ngữ miền, biểu đạt linh hoạt | Cần grammar, parser, tooling và diagnostics | Người dùng cần viết policy/workflow phức tạp |
| YAML/JSON | Dễ sinh, đọc bằng công cụ phổ biến, hỗ trợ cấu trúc lồng nhau | Nhiều dấu ngoặc/indent, có thể dài và khó đọc với người không kỹ thuật | Cấu hình, manifest, rule có cấu trúc |
| Fluent API | Có type checking và hỗ trợ IDE | Thường cần biết ngôn ngữ lập trình | Lập trình viên xây query/rule trong code |
| Annotation | Gần class/method, thuận tiện cho metadata | Bị giới hạn bởi vị trí và semantics framework | Cấu hình gắn với code |
| Bảng quyết định | Dễ xem tổ hợp điều kiện và kết quả | Khó biểu đạt cấu trúc đệ quy hoặc workflow lớn | Policy có nhiều nhánh rõ |
| UI/visual builder | Dễ tiếp cận, có thể hướng dẫn người dùng | Có giới hạn biểu đạt và dễ tạo cấu trúc rối | Người dùng nghiệp vụ chỉnh sửa rule thường xuyên |

### External DSL và Internal DSL

**External DSL** có cú pháp riêng, được parser đọc độc lập với ngôn ngữ host. Ví dụ một rule file YAML hoặc một ngôn ngữ truy vấn chuyên miền.

**Internal DSL** dùng cú pháp và khả năng của ngôn ngữ host. Ví dụ:

~~~java
Specification<Order> eligible =
    where(Order::paymentStatus).is(PAID)
        .and(Order::isNotCancelled)
        .and(Order::hasActiveCustomer);
~~~

Internal DSL thường được hưởng type checking, IDE và compiler của ngôn ngữ host. External DSL có thể dễ trao cho người không lập trình hơn, nhưng nhóm thiết kế phải xây parser, schema, diagnostics và versioning.

### Đừng chọn YAML chỉ vì nó phổ biến

YAML phù hợp với cấu hình có cấu trúc, nhưng không tự làm policy dễ hiểu. Một cấu hình nhiều tầng all, any, not, field, operator, value có thể khó đọc hơn một câu DSL nhỏ.

Ngược lại, một ngôn ngữ tự nhiên tùy chỉnh có thể dễ đọc ở ví dụ đơn giản nhưng khó phân tích, kiểm tra và version khi thêm ngoại lệ. Hãy thử nghiệm với người dùng bằng các tác vụ thật trước khi chốt cú pháp.

## 6. Một mô hình, nhiều bề mặt biểu đạt

Nên tách mô hình khái niệm và semantics khỏi cách viết cụ thể. Ví dụ, quy tắc miễn phí vận chuyển có thể được nhập từ UI, YAML hoặc fluent API, sau đó chuẩn hóa về cùng một AST (Abstract Syntax Tree).

~~~text
DSL text / YAML / UI / Fluent API
               |
               v
        Parser / Adapter
               |
               v
          Domain AST
               |
               v
       Validation / Type check
               |
               v
       Planning / Interpretation
               |
               v
          Runtime engine
~~~

AST đại diện cấu trúc và ý nghĩa của đặc tả, ví dụ:

~~~text
And(
  Equals(paymentStatus, PAID),
  NotEquals(orderStatus, CANCELLED),
  Or(
    GreaterThanOrEqual(total, threshold),
    Equals(customerTier, PRIORITY)
  )
)
~~~

Các bề mặt biểu đạt khác nhau có thể tạo cùng AST. Nhờ vậy, engine không cần có logic nghiệp vụ riêng cho YAML, UI và fluent API.

### AST nên chứa khái niệm miền

Không nên để AST chỉ là cây các chuỗi tùy ý:

~~~text
Operator("==", Field("x"), Literal("1"))
~~~

nếu miền đã có kiểu rõ hơn:

~~~text
Equals(
  Order.PaymentStatus,
  PaymentStatus.PAID
)
~~~

Node có kiểu và định danh miền giúp validation, diagnostics, migration và explainability tốt hơn.

## 7. Thiết kế grammar đơn giản và nhất quán

Grammar xác định cấu trúc nào được chấp nhận. Ví dụ một DSL rule nhỏ:

~~~text
rule       := "rule" identifier "when" expression "then" action
expression := disjunction
disjunction := conjunction ("or" conjunction)*
conjunction := term ("and" term)*
term       := predicate | "not" term | "(" expression ")"
predicate  := path comparator literal
comparator := "is" | "is not" | "greater than" | "within"
~~~

Grammar này thể hiện AND có độ ưu tiên cao hơn OR. Nếu ngôn ngữ cần precedence khác, hãy thay grammar và tài liệu tương ứng. Người dùng cũng có thể dùng ngoặc để diễn đạt ý định rõ hơn.

### Một số nguyên tắc grammar

- Dùng cùng một cách viết cho cùng một khái niệm.
- Tránh có nhiều cú pháp cho cùng ý nghĩa nếu không cần thiết.
- Dùng ngoặc cho biểu thức lồng nhau.
- Giới hạn độ sâu và độ dài nếu DSL do người dùng bên ngoài cung cấp.
- Không tạo cú pháp quá gần ngôn ngữ host nếu semantics khác nhau.
- Thông báo lỗi nên chỉ rõ vị trí và cấu trúc được mong đợi.

### Từ vựng có thể thay đổi, semantics phải ổn định

Ví dụ, DSL có thể chấp nhận cả is paid và status is PAID trong giai đoạn chuyển tiếp. Nhưng cả hai nên được chuẩn hóa thành cùng một node có kiểu. Alias cần có tài liệu, thời hạn hỗ trợ và kế hoạch loại bỏ.

Đừng để một alias mang semantics hơi khác vì cách viết gần giống nhau.

## 8. Quy tắc kiểu dữ liệu và toán tử

Một DSL đáng tin cậy cần biết loại dữ liệu của từng field và phép toán nào hợp lệ.

| Kiểu | Toán tử thường phù hợp | Ví dụ |
|---|---|---|
| Boolean | is, is not | customer is active |
| Number/Money | equals, greater than, between | total is at least 500000 |
| String | equals, contains, starts with | code starts with VN- |
| Enum | is, is one of | status is PAID |
| Date/Time | before, after, within | created within last 7 days |
| Set/List | contains, any, all, none | every line is available |
| Entity reference | belongs to, has relation | order belongs to customer |

Không nên cho phép so sánh một Money với một Date chỉ vì cả hai có thể được biểu diễn bằng số hoặc chuỗi ở tầng lưu trữ.

### Kiểu miền tốt hơn kiểu lưu trữ

Nếu một trường là tiền, DSL nên hiểu Money với currency và precision. Không nên phơi một decimal trần nếu người dùng có thể nhầm 100 USD với 100 VND.

Nếu một trường là thời gian, cần xác định timezone, instant hay local date-time. Nếu trường là trạng thái, dùng enum miền thay vì mã số nội bộ.

### Literal và coercion

DSL cần định nghĩa:

- 5 có thể so sánh với 5.0 không?
- Chuỗi "5" có tự đổi thành số không?
- So sánh chuỗi có phân biệt hoa thường không?
- Ngày 2026-12-09 được hiểu theo timezone nào?
- Giá trị tiền có currency mặc định không?
- Field thiếu có khác null tường minh không?

Coercion ngầm giúp viết ngắn nhưng dễ tạo kết quả bất ngờ. Với policy ảnh hưởng đến tiền, quyền truy cập hoặc tài nguyên, nên ưu tiên kiểu rõ và lỗi validation cụ thể.

## 9. Định nghĩa semantics cho AND, OR, NOT và giá trị thiếu

DSL cần công bố rõ:

- AND yêu cầu tất cả nhánh đúng hay có quy tắc khác?
- OR là inclusive OR hay exactly-one?
- NOT trên giá trị unknown trả unknown, false hay lỗi?
- Path không tồn tại được xem là lỗi cấu hình hay dữ liệu thiếu?
- all trên danh sách rỗng trả true hay bị từ chối?
- Thứ tự đánh giá có được bảo đảm không?
- Engine có thể tối ưu/reorder biểu thức không?

Không nên dựa vào cú pháp quen thuộc để suy ra semantics. Một DSL dùng chữ and có thể định nghĩa null khác SQL hoặc Java.

### Mô hình ba trạng thái

Nếu dữ liệu có thể chưa biết, DSL có thể dùng kết quả:

- TRUE: điều kiện được chứng minh đúng.
- FALSE: điều kiện được chứng minh sai.
- UNKNOWN: chưa đủ thông tin để kết luận.

Một số hệ thống chọn fail-closed: UNKNOWN không cho phép hành động nhạy cảm. Một số workflow có thể giữ trạng thái pending để chờ dữ liệu. Quyết định phải theo rủi ro và miền, đồng thời được thể hiện rõ trong tài liệu.

### Không dùng biểu thức để che giấu thứ tự hành động

Điều kiện nên mô tả việc đánh giá. Nếu cần “kiểm tra quyền, sau đó ghi audit, rồi gửi thông báo”, hãy mô tả bằng workflow hoặc sequence có semantics thứ tự. Không đặt các side effect trong các predicate rồi hy vọng AND/OR sẽ gọi chúng theo đúng thứ tự.

## 10. Chọn vocabulary theo một ví dụ thực tế

Giả sử người dùng cần cấu hình chính sách miễn phí vận chuyển.

Yêu cầu nghiệp vụ:

- Đơn hàng phải được thanh toán và chưa bị hủy.
- Khách hàng đang hoạt động.
- Tổng tiền đạt ngưỡng hoặc khách hàng thuộc hạng ưu tiên.
- Phương thức giao hàng được hỗ trợ.

### Cách viết quá kỹ thuật

~~~yaml
all:
  - field: payment_status
    op: EQ
    value: 2
  - field: order_status
    op: NE
    value: 9
  - field: customer.active_flag
    op: EQ
    value: 1
  - any:
      - field: total_amount
        op: GTE
        value: 500000
      - field: customer.tier_code
        op: EQ
        value: 3
~~~

Người dùng phải biết tên cột, mã trạng thái, kiểu operator và cấu trúc dữ liệu nội bộ.

### Cách viết gần ngôn ngữ miền

~~~text
policy free-shipping:
  require order is paid
  require order is not cancelled
  require customer is active
  require order total is at least 500000 VND
      or customer tier is PRIORITY
  require delivery method is HOME or STORE_PICKUP
~~~

Cách này dễ đọc hơn với policy owner, nhưng engine vẫn phải định nghĩa chính xác precedence, kiểu tiền, null và trạng thái.

### Cách viết cho người vận hành

~~~yaml
policy: free-shipping
enabled: true
appliesTo:
  market: VN
conditions:
  all:
    - order.paymentStatus: PAID
    - order.status:
        not: CANCELLED
    - customer.active: true
    - any:
        - order.total:
            gte:
              amount: 500000
              currency: VND
        - customer.tier: PRIORITY
    - order.deliveryMethod:
        in: [HOME, STORE_PICKUP]
~~~

Người vận hành có thể cần cấu trúc có thể diff, review và triển khai bằng pipeline cấu hình. Policy owner có thể cần một form hoặc câu chữ gần nghiệp vụ. Hai giao diện có thể cùng tạo AST và cùng đi qua một bộ validation.

### Mức nào nên chọn?

Hãy thử giao cho mỗi nhóm người dùng các tác vụ:

- Tạo policy mới từ yêu cầu.
- Tìm vì sao một đơn hàng không được miễn phí.
- Thay đổi ngưỡng từ 500.000 lên 600.000 VND.
- Thêm một phương thức giao hàng.
- Review thay đổi trước khi áp dụng.

Đo thời gian hoàn thành, số lỗi, mức cần trợ giúp và khả năng giải thích kết quả. Cách biểu đạt phù hợp là cách giúp đúng nhóm người dùng hoàn thành đúng nhiệm vụ, không phải cách có vẻ giống ngôn ngữ tự nhiên nhất.

## 11. Thiết kế giải thích kết quả và lỗi cho người dùng

DSL không chỉ cần nhận đầu vào; nó phải giúp người dùng hiểu điều engine đã diễn giải.

Ví dụ, thay vì chỉ báo:

~~~text
Rule evaluation: FALSE
~~~

nên có thể giải thích:

~~~text
Không đủ điều kiện miễn phí vận chuyển:
- Đơn hàng đã thanh toán: đạt
- Đơn hàng chưa bị hủy: đạt
- Khách hàng đang hoạt động: đạt
- Tổng tiền đạt ngưỡng: không đạt
- Khách hàng thuộc hạng ưu tiên: không đạt
~~~

### Diagnostics nên có nhiều lớp

- **Syntax error:** cú pháp sai, chỉ rõ dòng/cột và token liên quan.
- **Name resolution error:** không tìm thấy field, function hoặc khái niệm.
- **Type error:** kiểu dữ liệu không tương thích.
- **Semantic error:** tổ hợp điều kiện không hợp lệ hoặc mâu thuẫn.
- **Authorization error:** người dùng không có quyền dùng field/action.
- **Runtime error:** dữ liệu, provider hoặc resource gặp lỗi khi thực thi.

Không nên biến mọi lỗi thành “invalid rule”. Người dùng cần biết họ phải sửa cú pháp, tên field, kiểu dữ liệu, quyền hay dữ liệu runtime.

### Preview và explain

Trước khi áp dụng policy, có thể cho người dùng:

- Xem AST hoặc biểu thức đã chuẩn hóa.
- Xem các field và nguồn dữ liệu được tham chiếu.
- Chạy thử trên dữ liệu mẫu hoặc snapshot được phép.
- Xem số bản ghi/resource sẽ bị ảnh hưởng.
- Xem lý do từng nhánh pass/fail/unknown.
- Xem cảnh báo về chi phí, quyền và side effect.

Preview không thay thế kiểm soát concurrency. Dữ liệu có thể thay đổi giữa lúc preview và lúc áp dụng; nếu cần bảo đảm, phải có version, transaction hoặc cơ chế kiểm tra lại.

## 12. Giới hạn khả năng biểu đạt để bảo vệ người dùng và hệ thống

Một DSL không cần cho phép mọi thứ mà ngôn ngữ host có thể làm. Nếu DSL cho phép gọi arbitrary Java method, SQL fragment hoặc shell command, người dùng có thể vô tình hoặc cố ý tạo side effect vượt phạm vi.

Nên:

- Chỉ expose các field và function được cho phép.
- Phân biệt function thuần với command có side effect.
- Giới hạn độ sâu, số node, kích thước và thời gian đánh giá.
- Có timeout, quota và giới hạn concurrency phù hợp.
- Kiểm soát truy cập theo tenant, resource và policy owner.
- Chặn truy vấn hoặc biểu thức có thể đọc dữ liệu ngoài phạm vi.
- Không thực thi code tùy ý từ cấu hình không đáng tin cậy.
- Ghi audit cho thay đổi policy và thao tác áp dụng.

### Phân biệt query, rule và action

Một cấu trúc có thể có ba phần:

~~~text
when:
  order is paid
  AND customer is active

then:
  mark order as eligible
  publish EligibilityGranted
~~~

Phần when là điều kiện. Phần then là hành động và có side effect. DSL phải định nghĩa hành động có chạy một lần hay mỗi lần rule được đánh giá, retry thế nào, idempotency ra sao và lỗi có thể phục hồi thế nào.

Đối với DSL chỉ dùng để mô tả query hoặc policy, nên giữ phần đánh giá thuần và chuyển side effect sang API/command được kiểm soát riêng.

### Quyền biểu đạt phải khớp quyền hạn

Người dùng được quyền chỉnh ngưỡng chính sách không nhất thiết được quyền thay đổi nguồn dữ liệu, tạo credential hay chạy lệnh hạ tầng. Phân quyền nên được kiểm tra cả khi validate và tại thời điểm thực thi; không chỉ dựa vào việc UI ẩn một tùy chọn.

## 13. Tránh DSL biến thành ngôn ngữ đa mục đích

Một DSL mất trọng tâm khi liên tục thêm:

- Vòng lặp tổng quát.
- Biến mutable và assignment.
- Hàm tùy ý.
- Điều khiển luồng phức tạp.
- Truy cập hệ thống file hoặc mạng trực tiếp.
- Cơ chế reflection và dynamic loading.

Những khả năng đó có thể biến DSL thành một ngôn ngữ lập trình tổng quát khó sandbox và khó bảo trì.

Không phải mọi DSL đều phải cực kỳ nhỏ. Một workflow DSL có thể cần branching, retry, timeout và compensation. Nhưng mỗi cấu trúc cần phục vụ miền cụ thể và có semantics được kiểm thử.

### Dấu hiệu nên dùng ngôn ngữ host thay vì mở rộng DSL

- Người dùng cần viết thuật toán tổng quát.
- DSL phải thêm quá nhiều cấu trúc điều khiển để đáp ứng yêu cầu.
- Mọi biểu thức đều phải gọi function custom.
- Không còn cách giải thích ngắn gọn semantics của một construct.
- Chi phí parser, tooling và migration vượt lợi ích của DSL.

Khi đó, một API có kiểu trong Java hoặc một thư viện domain model có thể là lựa chọn phù hợp hơn.

## 14. Versioning và tiến hóa từ vựng

DSL thường sống lâu hơn một phiên bản ứng dụng. Tên field, enum và policy có thể thay đổi theo miền hoặc tổ chức.

Một kế hoạch tiến hóa nên quy định:

- Phiên bản schema/grammar.
- Tên cũ và tên mới.
- Alias tương thích trong bao lâu.
- Cách phát hiện construct đã deprecated.
- Quy tắc migration tự động và migration cần review.
- Khả năng đọc lại policy cũ.
- Cách rollback phiên bản policy.
- Tương thích giữa producer và consumer.

Ví dụ:

~~~yaml
version: 2
policy: free-shipping
conditions:
  all:
    - order.paymentStatus: PAID
    - customer.membershipTier: PRIORITY
~~~

Nếu customer.tier đổi thành customer.membershipTier, parser có thể hỗ trợ alias cũ trong một khoảng thời gian, đồng thời cảnh báo. Không nên âm thầm đổi semantics của field cũ.

### Phân biệt đổi tên và đổi nghĩa

- Đổi tên nhưng giữ nguyên nghĩa: có thể dùng alias hoặc migration.
- Đổi nghĩa: cần version hoặc thay đổi policy có chủ ý.
- Xóa field: cần biết policy cũ có thể được đọc, đánh giá hay migrate không.
- Thêm giá trị enum: phải xác định consumer cũ xử lý giá trị mới như thế nào.

Một thay đổi từ “priority customer” sang “premium customer” có thể là đổi tên, nhưng cũng có thể là thay đổi tiêu chí thành viên. Cần review miền trước khi coi hai từ là tương đương.

## 15. Quy trình thiết kế DSL theo người sử dụng

Một quy trình thực tế có thể gồm:

1. Chọn một nhóm người dùng và một nhiệm vụ cụ thể.
2. Thu thập ví dụ, thuật ngữ, ngoại lệ và cách họ giải thích quyết định.
3. Xây glossary và mô hình khái niệm.
4. Xác định quyền quyết định của người viết đặc tả.
5. Chọn mức nghiệp vụ, mô hình hay thực thi cho từng phần.
6. Chọn hình thức DSL: text, YAML/JSON, fluent API, annotation, bảng hoặc UI.
7. Định nghĩa AST và semantics độc lập với cú pháp.
8. Định nghĩa kiểu dữ liệu, toán tử, null và precedence.
9. Viết parser/adapter, validation và diagnostics.
10. Thiết kế preview, explain và audit.
11. Kiểm tra giới hạn biểu đạt, quyền và chi phí thực thi.
12. Thử nghiệm với người dùng bằng tác vụ thực tế.
13. Đo lỗi, thời gian hoàn thành và mức cần hỗ trợ.
14. Versioning và migration trước khi đưa DSL vào sử dụng rộng.

### Đánh giá khả năng sử dụng

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Learnability | Người mới có tạo được policy đơn giản không? |
| Expressiveness | Người dùng có diễn đạt được trường hợp thật không? |
| Readability | Người khác có hiểu policy mà không cần tác giả giải thích không? |
| Error prevention | Cú pháp và validation có ngăn lỗi phổ biến không? |
| Explainability | Có giải thích được kết quả và nhánh điều kiện không? |
| Safety | Người dùng có thể gây side effect vượt quyền không? |
| Evolvability | Có thể đổi schema và từ vựng mà không phá policy cũ không? |
| Performance | Engine có đánh giá đặc tả trong giới hạn tài nguyên không? |

Đừng chỉ hỏi “bạn có thích cú pháp này không?”. Hãy giao tác vụ và quan sát xem người dùng có hoàn thành chính xác, độc lập và hiểu kết quả không.

## 16. Những lỗi thiết kế thường gặp

### Thiết kế theo sở thích của nhóm triển khai

Một DSL có thể rất tiện cho parser nhưng xa lạ với người dùng. Cần ưu tiên ngôn ngữ chung của miền và kiểm chứng với người thực hiện công việc.

### Dùng tên field database làm vocabulary công khai

Schema database thường thay đổi vì tối ưu lưu trữ. DSL công khai nên dựa trên domain model ổn định và có lớp mapping.

### Trộn lẫn query với action

Điều kiện đánh giá không nên âm thầm gửi email, trừ tiền hoặc tạo tài nguyên. Nếu DSL có action, cần hợp đồng side effect riêng.

### Che giấu quyết định quan trọng bằng default

Default về timezone, currency, null, retry hoặc quyền truy cập có thể thay đổi kết quả. Hãy hiển thị và tài liệu hóa default có ảnh hưởng đến nghiệp vụ.

### Cho phép quá nhiều cú pháp tương đương

Nhiều cách viết cùng một ý làm tăng parser, tài liệu và migration. Chỉ thêm alias khi có nhu cầu người dùng rõ.

### Không có diagnostics và explain

Người dùng không biết vì sao policy không hợp lệ hoặc một bản ghi không thỏa. Cần chỉ vị trí lỗi và lý do theo khái niệm miền.

### Không có versioning

Đổi tên field hoặc enum có thể làm hỏng policy đã lưu. Cần schema version, cảnh báo deprecated và migration.

### Dùng DSL cho công việc không cần DSL

Nếu chỉ có một cấu hình nhỏ và người dùng đều là lập trình viên, một API có kiểu hoặc config đơn giản có thể dễ bảo trì hơn một ngôn ngữ mới.

## 17. Checklist review từ vựng và mức biểu đạt

Trước khi phát hành DSL, hãy kiểm tra:

- Nhóm người dùng chính và nhiệm vụ của họ đã được xác định chưa?
- Các thuật ngữ có xuất phát từ ngôn ngữ chung của miền không?
- Danh từ, động từ và trạng thái có định nghĩa rõ không?
- Có phân biệt query, rule, command và desired state không?
- Mức trừu tượng có che giấu quyết định người dùng cần kiểm soát không?
- Có bắt người dùng biết chi tiết triển khai không cần thiết không?
- Hình thức DSL có phù hợp với kỹ năng và quy trình review không?
- AST có độc lập với cú pháp không?
- Kiểu dữ liệu, null, precedence và coercion đã rõ chưa?
- Diagnostics có chỉ ra vị trí và nguyên nhân theo ngôn ngữ miền không?
- Có preview/explain và audit cho thay đổi quan trọng không?
- Quyền biểu đạt có khớp quyền của người dùng không?
- Có giới hạn tài nguyên và side effect không?
- Versioning và migration đã được thiết kế chưa?
- Người dùng đã thử các tác vụ thật và phản hồi được đo lường chưa?

## Kết luận

Thiết kế DSL hiệu quả bắt đầu từ người sử dụng và công việc họ cần hoàn thành. Từ vựng phải phản ánh ngôn ngữ chung của miền; danh từ, động từ và trạng thái cần có định nghĩa ổn định; mức trừu tượng phải cho người dùng quyền kiểm soát đúng các quyết định thuộc trách nhiệm của họ. Text DSL, YAML/JSON, fluent API, annotation, bảng quyết định và UI là các hình thức khác nhau có thể cùng biểu diễn một mô hình miền. Hãy tách cú pháp khỏi AST và semantics, định nghĩa kiểu dữ liệu cùng cách xử lý giá trị thiếu, cung cấp diagnostics và explain, giới hạn side effect theo quyền, rồi thử nghiệm bằng tác vụ thực tế. Một DSL tốt giúp người dùng diễn đạt đúng ý định bằng ngôn ngữ của công việc và giúp engine thực thi ý định đó một cách nhất quán, an toàn và có thể kiểm chứng.
