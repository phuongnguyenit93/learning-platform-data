# Phiên bản schema, cú pháp và ngữ nghĩa của DSL

Một DSL (Domain-Specific Language) thường sống lâu hơn phiên bản đầu tiên của ứng dụng đã tạo ra nó. Sau một thời gian, nhóm phát triển cần thêm field, đổi tên toán tử, hỗ trợ kiểu dữ liệu mới, sửa quy tắc mặc định hoặc thay engine thực thi. Nếu mọi thay đổi đều được xem là “nâng version DSL”, hệ thống sẽ khó biết tài liệu cũ có còn đọc được không, câu lệnh cũ còn mang nghĩa cũ không và engine mới có thể xử lý tài liệu do engine cũ tạo ra hay không.

Để tiến hóa DSL an toàn, cần phân biệt ít nhất bốn lớp version:

1. **Document format version:** cách đóng gói tài liệu, metadata, encoding và envelope.
2. **Schema version:** cấu trúc dữ liệu được phép, field, type, constraint và quan hệ.
3. **Syntax version:** grammar và cách viết biểu thức mà parser chấp nhận.
4. **Semantic version:** ý nghĩa của biểu thức khi type-check, lập kế hoạch và thực thi.

Ngoài ra, hệ thống thường có version của schema dữ liệu nghiệp vụ, engine, plugin hoặc capability. Những version này liên quan với nhau nhưng không nên gộp thành một con số. Một tài liệu có thể giữ nguyên cú pháp nhưng đổi ngữ nghĩa; ngược lại, cú pháp mới có thể chỉ là cách viết ngắn hơn cho cùng một ý nghĩa.

## 1. Vì sao cần tách schema, syntax và semantics?

Giả sử DSL mô tả chính sách miễn phí vận chuyển:

~~~text
policy free-shipping:
  when order.total >= 500000
  then shipping.cost = 0
~~~

Trong phiên bản đầu, order.total ngầm hiểu là VND, so sánh dùng giá trị decimal chính xác và điều kiện chỉ áp dụng khi order.total có dữ liệu.

Sau đó hệ thống muốn hỗ trợ nhiều currency, thêm điều kiện theo khu vực và chạy trên một engine mới. Có thể xuất hiện ba loại thay đổi khác nhau:

- Schema thêm field currency và region.
- Syntax cho phép viết amount at least 500000 VND.
- Semantics quy định cách chuyển đổi tiền, cách xử lý giá trị thiếu và cách làm tròn.

Nếu chỉ tăng một version: 2, người đọc không biết phần nào đã đổi. Một parser mới có thể đọc được câu lệnh nhưng engine vẫn hiểu sai currency; schema validator có thể chấp nhận field mới nhưng runtime lại áp dụng default khác.

### Bốn câu hỏi khác nhau

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Document format | Tài liệu được đóng gói và nhận diện thế nào? | JSON envelope, encoding, metadata |
| Schema | Những cấu trúc và kiểu dữ liệu nào hợp lệ? | amount: Money, region: String |
| Syntax | Người dùng được viết biểu thức theo grammar nào? | >= hay at least |
| Semantics | Biểu thức hợp lệ có nghĩa gì khi thực thi? | So sánh cùng currency, NULL là unknown hay false |

Tách lớp giúp thay đổi một phần mà không vô tình đổi các phần còn lại.

## 2. Một tài liệu DSL nên khai báo version rõ ràng

Một envelope có thể chứa metadata version:

~~~yaml
documentFormatVersion: 1

dsl:
  name: shipping-policy
  schemaVersion: 2
  syntaxVersion: 2
  semanticProfileVersion: 1

specification:
  id: free-shipping
  revision: 7
  rule:
    when: order.total >= 500000 VND
    then: shipping.cost = 0 VND
~~~

Đây là ví dụ thiết kế, không phải schema của một sản phẩm cụ thể.

- documentFormatVersion cho biết cách đọc envelope và metadata.
- schemaVersion xác định shape, field, type và constraint của tài liệu.
- syntaxVersion chọn grammar/parser.
- semanticProfileVersion chọn quy tắc type-check và đánh giá biểu thức.
- revision nhận diện một bản phát hành cụ thể của policy.

Không nhất thiết mọi dự án phải có đúng năm field trên. Điều quan trọng là định nghĩa rõ version nào điều khiển phần nào và version đó được lưu ở đâu.

### Version của tài liệu khác version của ngôn ngữ

Một policy có thể được chỉnh nội dung nhiều lần nhưng vẫn dùng cùng schema, syntax và semantics. Ví dụ, đổi ngưỡng miễn phí vận chuyển từ 500.000 lên 600.000 VND là một revision mới của policy, không nhất thiết là một version ngôn ngữ mới.

Ngược lại, thêm toán tử within vào grammar là thay đổi syntax của ngôn ngữ, kể cả khi chưa có policy production nào dùng toán tử đó.

## 3. Schema version: cấu trúc nào được chấp nhận?

Schema mô tả shape của tài liệu và dữ liệu mà DSL tham chiếu. Nó có thể quy định:

- Field bắt buộc và tùy chọn.
- Kiểu dữ liệu: string, integer, decimal, boolean, date, Money, Duration, enum.
- Collection, map và object lồng nhau.
- Cardinality và uniqueness.
- Range, pattern và constraint.
- Reference đến entity hoặc schema khác.
- Quy tắc field unknown.
- Default ở mức cấu trúc nếu được định nghĩa rõ.

Ví dụ schema đơn giản:

~~~yaml
type: ShippingPolicy
required:
  - id
  - threshold
properties:
  id:
    type: string
  threshold:
    type: money
  region:
    type: string
    optional: true
~~~

Schema validator có thể xác nhận tài liệu có id, threshold đúng kiểu và region nếu có phải là string. Validator chưa chứng minh điều kiện nghiệp vụ có đúng hay policy có thể thực thi trên engine hiện tại.

### Thêm field tùy chọn

Thêm field tùy chọn thường ít phá vỡ cấu trúc:

~~~yaml
properties:
  customerTier:
    type: enum
    values: [STANDARD, GOLD, PLATINUM]
    optional: true
~~~

Nhưng optional không tự động có nghĩa tương thích. Nếu engine mới mặc định customerTier thành GOLD khi thiếu, policy cũ có thể bắt đầu áp dụng ưu đãi cho nhiều khách hàng hơn.

Một field tùy chọn chỉ an toàn khi:

- Default được xác định rõ.
- Default giữ nguyên hành vi cũ hoặc không ảnh hưởng đến kết quả cũ.
- Consumer cũ có chính sách xử lý field unknown phù hợp.
- Không làm thay đổi cách diễn giải field khác.

### Thêm field bắt buộc

Thêm field bắt buộc thường là breaking change đối với tài liệu cũ:

~~~yaml
required:
  - id
  - threshold
  - currency
~~~

Tài liệu cũ không có currency sẽ không qua validation mới. Có thể duy trì tương thích bằng migration xác định currency từ ngữ cảnh đáng tin cậy, nhưng không được tự đoán nếu dữ liệu cũ có thể mang nhiều currency.

### Xóa hoặc đổi tên field

Đổi threshold thành minimumAmount làm parser/schema mới không nhận field cũ nếu không có alias hoặc migration:

~~~yaml
minimumAmount:
  type: money
~~~

Trong giai đoạn chuyển tiếp, schema có thể chấp nhận cả hai tên nhưng phải quy định rõ:

- Nếu chỉ có field cũ, chuyển sang field mới thế nào?
- Nếu chỉ có field mới, xử lý ra sao?
- Nếu cả hai cùng có và giá trị khác nhau, từ chối hay chọn một?
- Khi serialize lại, dùng tên cũ hay tên mới?

Không nên im lặng ưu tiên một field khi hai giá trị mâu thuẫn.

### Đổi kiểu dữ liệu

Đổi threshold từ integer sang Money có currency rõ ràng là thay đổi cấu trúc và có thể thay đổi nghĩa:

~~~yaml
threshold: 500000
~~~

~~~yaml
threshold:
  amount: 500000
  currency: VND
~~~

Không thể chỉ parse integer cũ thành decimal mới mà bỏ qua câu hỏi: con số cũ dùng currency nào, scale nào, có phải minor unit không và có rounding rule nào không?

## 4. Schema của DSL khác schema dữ liệu nghiệp vụ

Một DSL có thể tham chiếu bảng orders, object Customer hoặc event PaymentCaptured. Cấu trúc của ngôn ngữ và cấu trúc dữ liệu nguồn là hai hợp đồng khác nhau.

Ví dụ:

- DSL schema nói order.total là field kiểu Money.
- Domain schema nói orders.total_amount là decimal và currency_code là string.
- Adapter ánh xạ hai field database thành một value Money cho DSL.

Nếu domain schema đổi tên cột hoặc tách currency ra một bảng khác, DSL syntax không nhất thiết phải đổi. Adapter hoặc mapping layer có thể hấp thụ thay đổi đó.

### Ghi version của schema nguồn

Nếu policy được biên dịch dựa trên một schema nghiệp vụ cụ thể, execution record nên lưu schema ID/version hoặc contract revision tương ứng. Khi đó có thể biết policy đã được type-check dựa trên shape nào.

Không nên chỉ lưu tên entity Order, vì cấu trúc Order có thể tiến hóa theo thời gian.

## 5. Syntax version: grammar và cách viết biểu thức

Syntax quy định chuỗi ký tự nào có thể được parser chuyển thành cấu trúc biểu thức.

Ví dụ syntax version 1:

~~~text
order.total >= 500000
~~~

Syntax version 2:

~~~text
order.total at least 500000 VND
~~~

Nếu hai dạng được chuẩn hóa về cùng một AST và có cùng semantics, đây có thể chỉ là thay đổi cú pháp.

### Các loại thay đổi syntax

- Thêm keyword hoặc operator.
- Thêm dạng literal như Money, Duration hoặc Date.
- Thay đổi precedence hoặc associativity.
- Thêm cú pháp block, lambda hoặc pattern matching.
- Đổi delimiter hoặc comment syntax.
- Cho phép identifier có ký tự mới.
- Loại bỏ alias hoặc cú pháp deprecated.
- Thay đổi cách escape string.

Một thay đổi tưởng như nhỏ có thể làm câu lệnh cũ parse theo cây khác.

### Precedence là một phần của syntax contract

Giả sử DSL có AND và OR:

~~~text
isPaid AND isPriority OR total >= 500000
~~~

Nếu precedence thay đổi, biểu thức có thể được hiểu thành:

~~~text
(isPaid AND isPriority) OR total >= 500000
~~~

hoặc:

~~~text
isPaid AND (isPriority OR total >= 500000)
~~~

Hai AST có thể tạo kết quả khác nhau. Khi thêm operator hoặc thay precedence, cần test parser bằng AST golden tests và cân nhắc yêu cầu dấu ngoặc tường minh.

### Alias syntax để chuyển tiếp

Có thể hỗ trợ hai cách viết cùng lúc:

~~~text
order.total >= 500000 VND
order.total at least 500000 VND
~~~

Parser chuẩn hóa cả hai về một AST canonical. Alias nên có vòng đời: introduced, preferred, deprecated và removed. Nếu không có kế hoạch loại bỏ, grammar sẽ tích lũy nhiều cách viết tương đương và khó bảo trì.

## 6. Semantic version: biểu thức có nghĩa gì?

Semantics là hợp đồng quan trọng nhất vì nó quyết định kết quả.

Một expression có thể parse thành công và qua schema validation nhưng vẫn cho kết quả khác sau khi nâng engine.

Những quy tắc thuộc semantics gồm:

- Type coercion và type promotion.
- NULL, missing và unknown.
- Default value.
- Boolean logic.
- Thứ tự đánh giá.
- Short-circuit.
- Đơn vị và currency.
- Precision và rounding.
- Timezone và calendar.
- Overflow và division by zero.
- Collection ordering và duplicate.
- Join/filter/grouping semantics.
- Error handling và fallback.
- Thời điểm đọc state.
- Transaction boundary và side effects.

### Ví dụ: NULL và missing

Trong một phiên bản, biểu thức:

~~~text
customer.age >= 18
~~~

có thể trả UNKNOWN nếu age là NULL. Một phiên bản khác có thể mặc định NULL thành 0 và trả FALSE. Với điều kiện đơn giản, hai kết quả có vẻ giống nhau; nhưng khi biểu thức được kết hợp với NOT hoặc OR, kết quả có thể khác.

~~~text
NOT (customer.age >= 18)
~~~

Nếu v1 trả UNKNOWN, NOT UNKNOWN vẫn là UNKNOWN trong logic ba giá trị. Nếu v2 chuyển NULL thành 0 trước khi so sánh, kết quả là TRUE.

Vì vậy, thay đổi null policy là thay đổi semantics và cần semantic version hoặc migration có chủ đích.

### Ví dụ: default của field tùy chọn

Giả sử region không có trong policy:

- v1: thiếu region nghĩa là áp dụng cho mọi region.
- v2: thiếu region nghĩa là không áp dụng ở region nào.

Schema không đổi, syntax không đổi, nhưng semantics đổi hoàn toàn. Tài liệu cũ có thể tạo kết quả khác khi chạy trên engine mới.

### Ví dụ: đơn vị và rounding

Một biểu thức:

~~~text
order.total >= 100
~~~

có thể mang nghĩa 100 VND, 100 USD hoặc 100 minor units tùy ngữ cảnh. Nếu engine mới suy ra currency từ order thay vì policy, kết quả có thể khác.

Tương tự, làm tròn từng dòng trước khi cộng khác với cộng trước rồi làm tròn. Thay đổi vị trí rounding là thay đổi semantics, không phải tối ưu nội bộ nếu kết quả quan sát được khác.

## 7. Không nhầm tối ưu hóa với thay đổi semantics

Engine được phép thay đổi execution plan nếu kết quả quan sát được vẫn tuân theo cùng semantics.

Ví dụ:

- Thay nested-loop join bằng hash join.
- Reorder predicate thuần và xác định.
- Push filter xuống database.
- Dùng index hoặc vectorized execution.
- Compile AST thành bytecode.

Những tối ưu này thường không cần tăng semantic version nếu giữ nguyên kết quả và các guarantee được công bố.

Nhưng nếu biểu thức có side effect, phụ thuộc thứ tự đánh giá hoặc đọc state thay đổi, reorder có thể làm khác hành vi. Khi đó, engine cần quy định rõ expression nào thuần, expression nào có effect và optimizer được phép biến đổi tới đâu.

### Tính thuần giúp giữ semantics ổn định

Một expression thuần:

- Không sửa state bên ngoài.
- Không phụ thuộc clock hoặc random không được truyền vào.
- Không gọi dịch vụ mạng.
- Cùng input và context version cho cùng kết quả.

Nếu DSL cho phép sendEmail() hoặc reserveInventory() ngay trong biểu thức, semantics phải bao gồm retry, thứ tự, transaction và idempotency. Tốt hơn là tách phần tính quyết định thuần khỏi phần thực hiện effect.

## 8. Tương thích ngược và tương thích xuôi

Khi schema hoặc DSL có nhiều version, cần xác định chiều tương thích.

- **Backward compatibility:** consumer/engine mới có thể đọc tài liệu cũ.
- **Forward compatibility:** consumer/engine cũ có thể đọc tài liệu mới trong một phạm vi được quy định.
- **Source compatibility:** source DSL cũ vẫn parse hoặc được migrate.
- **Semantic compatibility:** source cũ giữ nguyên ý nghĩa và kết quả.
- **Wire compatibility:** serialized document vẫn được truyền/đọc theo protocol.

Một parser mới đọc được tài liệu cũ chưa chứng minh semantics tương thích ngược.

### Ma trận tương thích minh họa

| Producer | Consumer | Kết quả mong muốn | Câu hỏi cần xác nhận |
|---|---|---|---|
| DSL v1 | Engine v1 | Hỗ trợ | Cặp chuẩn |
| DSL v1 | Engine v2 | Thường cần hỗ trợ | Engine mới có giữ semantics cũ? |
| DSL v2 | Engine v1 | Thường không đảm bảo | Engine cũ có hiểu field/operator mới? |
| DSL v2 | Engine v2 | Hỗ trợ | Parser, schema và semantics có khớp? |
| DSL v2 | Engine v3 | Cần contract test | Có migration hoặc compatibility mode? |

Không nên mặc định mọi engine mới đọc được mọi tài liệu cũ. Cần công bố ma trận version được hỗ trợ.

### Unknown fields: ignore, reject hay preserve?

Khi engine cũ gặp field mới, có ba chính sách phổ biến:

1. **Reject:** từ chối rõ ràng vì không hiểu cấu trúc.
2. **Ignore:** bỏ qua field không biết.
3. **Preserve:** giữ nguyên field khi đọc rồi serialize lại.

Ignore có thể nguy hiểm nếu field mới làm thay đổi chính sách bảo mật hoặc nghiệp vụ. Ví dụ engine cũ bỏ qua requireVerifiedCustomer: true rồi vẫn áp dụng ưu đãi.

Reject an toàn hơn khi field mới ảnh hưởng kết quả. Preserve hữu ích cho proxy hoặc tool chỉ chỉnh một phần tài liệu, nhưng cần giữ được dữ liệu unknown mà không diễn giải nó.

Chính sách có thể khác nhau theo loại field: metadata không ảnh hưởng execution có thể ignore; field điều khiển policy nên reject nếu chưa hiểu.

## 9. Phân loại thay đổi theo mức độ rủi ro

Không có quy tắc “thêm field luôn minor” hay “đổi parser luôn major” áp dụng cho mọi DSL. Phải xét tác động với producer, consumer và semantics.

| Thay đổi | Rủi ro thường gặp | Hướng xử lý |
|---|---|---|
| Thêm field optional không ảnh hưởng cũ | Thấp đến trung bình | Kiểm tra default và unknown-field policy |
| Thêm field required | Cao với tài liệu cũ | Migration hoặc major schema revision |
| Thêm enum value | Engine cũ có thể không hiểu | Capability/version negotiation |
| Đổi tên field | Parser/consumer cũ lỗi | Alias và migration |
| Xóa field | Tài liệu cũ không đọc được | Deprecation window |
| Đổi type | Parse/type-check hoặc dữ liệu đổi | Migration có kiểm tra |
| Thêm syntax alias cùng AST | Thường thấp | Parser test và canonicalization |
| Đổi precedence | Cao | Syntax version mới hoặc yêu cầu ngoặc |
| Đổi NULL/default/rounding | Rất cao về kết quả | Semantic version mới và regression suite |
| Thay query optimizer nhưng kết quả giống | Thấp về semantics | Plan/performance regression tests |

Đây là mức rủi ro tham khảo. Một field tưởng vô hại vẫn có thể làm đổi hành vi nếu consumer dùng nó theo cách khác.

## 10. Quy ước version: SemVer không thay thế compatibility policy

Semantic Versioning có thể hữu ích để phát hành thư viện parser hoặc engine:

- MAJOR: thay đổi không tương thích theo hợp đồng đã công bố.
- MINOR: bổ sung tương thích theo hợp đồng.
- PATCH: sửa lỗi tương thích.

Trường semanticProfileVersion của DSL không phải SemVer của package. Nó nhận diện bộ quy tắc đánh giá biểu thức mà tài liệu yêu cầu; package parser/engine có thể phát hành nhiều bản SemVer nhưng vẫn hỗ trợ cùng semantic profile.

Nhưng không nên dùng một SemVer duy nhất cho tất cả các lớp:

- Parser library version có thể là 4.2.1.
- DSL syntax version có thể là 2.
- DSL semantic profile có thể là 1.
- Schema nghiệp vụ có thể là orders@7.
- Policy revision có thể là 19.

Engine 4.2.1 có thể hỗ trợ syntax 1 và 2, nhưng chỉ hỗ trợ semantic profile 1. Nếu engine sửa bug khiến kết quả thay đổi, cần xem đó là bug fix hay behavior change theo contract; release note phải nói rõ.

### Version nên có ý nghĩa và có thể kiểm tra

Tránh version mơ hồ như latest. latest làm kết quả phụ thuộc thời điểm resolve và registry. Một policy production nên pin version hoặc semantic profile cụ thể, trừ khi có cơ chế update được kiểm soát.

### Version bất biến cho tài liệu đã phát hành

Khi policy đã được publish, revision/version của nó nên bất biến. Thay đổi nội dung tạo revision mới. Nếu sửa tại chỗ, audit trail và khả năng tái hiện kết quả sẽ mất.

## 11. Pipeline đọc một DSL versioned

Một pipeline rõ ràng có thể tách thành các bước:

~~~text
Serialized document
        |
        v
Read document envelope
        |
        v
Check document format version
        |
        v
Select schema and syntax version
        |
        v
Parse source into versioned AST
        |
        v
Validate schema and types
        |
        v
Migrate/normalize to canonical IR
        |
        v
Apply semantic profile
        |
        v
Check engine capabilities
        |
        v
Plan and execute
        |
        v
Result + execution metadata
~~~

Các bước có thể được kết hợp trong một engine, nhưng ranh giới khái niệm vẫn hữu ích để chẩn đoán lỗi.

### Mỗi lỗi nên chỉ rõ giai đoạn

| Giai đoạn | Ví dụ lỗi |
|---|---|
| Envelope | Không hỗ trợ document format version |
| Schema | Thiếu field bắt buộc |
| Parser | Token/operator không hợp lệ |
| Type checker | So sánh Money với Duration |
| Semantic validation | Currency không tương thích |
| Migration | Không thể suy ra currency cho dữ liệu cũ |
| Capability check | Engine không hỗ trợ operator mới |
| Planning | Không tạo được execution plan |
| Runtime | Timeout hoặc lỗi backend |

Không nên trả một thông báo chung invalid DSL. Giai đoạn, vị trí source và version liên quan giúp người viết tài liệu sửa đúng vấn đề.

## 12. AST, canonical IR và source mapping

Parser thường chuyển source DSL thành Abstract Syntax Tree (AST). AST biểu diễn cấu trúc cú pháp; canonical IR biểu diễn ý nghĩa đã được chuẩn hóa để engine xử lý.

Ví dụ hai cú pháp:

~~~text
order.total >= 500000 VND
order.total at least 500000 VND
~~~

có thể tạo cùng một node:

~~~text
GreaterThanOrEqual(
  left = Field("order.total"),
  right = Money(500000, "VND")
)
~~~

Canonical IR giúp nhiều syntax version dùng chung optimizer và backend khi semantics tương đương.

### Không được xóa mất semantic distinction

Nếu syntax version 1 coi missing là UNKNOWN còn syntax version 2 coi là DEFAULT, không thể chuẩn hóa cả hai về cùng node mà không giữ semantic profile.

IR có thể chứa:

- Language semantic profile version.
- Type information.
- Nullability.
- Unit/currency.
- Source span.
- Effect annotation.
- Evaluation mode.

### Source mapping để giải thích kết quả

Sau khi compile hoặc optimize, node trong IR có thể không còn tương ứng một-một với dòng source ban đầu. Source map giúp engine báo lỗi hoặc explain decision tại đúng biểu thức người dùng viết.

Ví dụ:

~~~text
IR node #42
  operator: GreaterThanOrEqual
  source: shipping.policy:12:9-12:36
  semanticProfileVersion: 1
  type: Boolean
~~~

Nếu optimizer gộp hoặc biến đổi node, giữ metadata nguồn giúp debug và audit.

## 13. Migration từ version cũ sang version mới

Migration là chuyển tài liệu từ schema/syntax/semantics cũ sang dạng mới. Nó cần được xem như một phép biến đổi có hợp đồng, không phải thao tác thay tên field đơn giản.

Một migration an toàn nên:

- Có source version và target version rõ.
- Có điều kiện áp dụng rõ.
- Có thể chạy lặp mà không làm đổi kết quả thêm lần nữa (idempotent), hoặc ghi nhận đã migrate.
- Giữ metadata cần thiết.
- Báo lỗi khi thiếu thông tin để chuyển đổi.
- Có log/audit cho tài liệu đã chuyển.
- Có test với fixture cũ và dữ liệu biên.

### Ví dụ đổi field

Version 1:

~~~yaml
schemaVersion: 1
threshold: 500000
~~~

Version 2:

~~~yaml
schemaVersion: 2
minimumAmount:
  amount: 500000
  currency: VND
~~~

Nếu hợp đồng v1 đã quy định threshold luôn là VND, migration có thể tạo:

~~~yaml
minimumAmount:
  amount: 500000
  currency: VND
~~~

Nếu v1 không quy định currency, migration không được tự gán VND. Nó phải yêu cầu metadata đáng tin cậy, dùng một migration decision được phê duyệt hoặc từ chối chuyển tài liệu.

### Migration nên tách khỏi parser

Parser đọc tài liệu theo grammar/schema version tương ứng. Migration chuyển AST hoặc document model từ version cũ sang version mới. Tách hai nhiệm vụ giúp:

- Giữ parser đơn giản.
- Kiểm thử migration độc lập.
- Chạy dry-run và báo cáo diff.
- Lưu source cũ để rollback.
- Phân biệt lỗi cú pháp với lỗi chuyển đổi.

Không nên parse tài liệu cũ bằng grammar mới rồi tự sửa các token không hiểu.

## 14. Migration ngữ nghĩa cần quyết định nghiệp vụ

Một migration cấu trúc có thể tự động nếu thông tin đủ. Migration semantics thường cần quyết định nghiệp vụ.

Ví dụ v1:

~~~text
when customer.age >= 18
~~~

Giả sử v1 xử lý age NULL là UNKNOWN. V2 muốn dùng default age = 0. Nếu chỉ thêm default, policy cũ có thể thay đổi khi dữ liệu thiếu.

Có ba hướng:

1. Giữ semantic profile v1 cho tài liệu cũ.
2. Tạo migration có chủ đích và yêu cầu chủ policy chấp thuận.
3. Từ chối chạy tài liệu cũ cho đến khi policy được cập nhật.

Chọn hướng nào phải dựa vào tác động nghiệp vụ. Không nên tự động nâng semantics cho mọi policy chỉ vì engine mới đã cài.

### Migration report

Một báo cáo migration có thể gồm:

~~~text
documentId: free-shipping
from:
  schema: 1
  syntax: 1
  semantics: 1
to:
  schema: 2
  syntax: 2
  semantics: 1
changes:
  - renamed threshold -> minimumAmount
  - assigned currency VND from approved source metadata
warnings:
  - review policy scope before publish
result: MIGRATED
~~~

Báo cáo cần phân biệt biến đổi máy móc, quyết định lấy từ metadata và cảnh báo cần người review.

## 15. Expand-contract: rollout thay đổi qua nhiều phiên bản

Trong hệ thống phân tán, producer và consumer có thể được deploy ở thời điểm khác nhau. Không thể giả định tất cả engine cùng nâng cấp trong một lần.

Chiến lược expand-contract giúp chuyển đổi theo giai đoạn.

### Giai đoạn 1: Expand

- Phát hành engine có thể đọc cả version cũ và version mới.
- Thêm schema field hoặc syntax mới theo chế độ tương thích.
- Giữ hành vi cũ khi tài liệu không khai báo feature mới.
- Chưa xóa field hoặc parser cũ.

### Giai đoạn 2: Migrate and observe

- Producer bắt đầu ghi version mới cho nhóm tài liệu thử nghiệm.
- Chạy validator và migration dry-run.
- So sánh kết quả v1/v2 trên cùng input.
- Theo dõi lỗi parse, type-check, semantic mismatch và fallback.
- Rollout theo canary hoặc tenant.

### Giai đoạn 3: Contract

- Chỉ sau khi mọi consumer cần thiết hỗ trợ version mới, ngừng tạo tài liệu cũ.
- Chuyển tài liệu cũ còn lại.
- Đợi hết retention/replay window của tài liệu cũ.
- Sau đó mới loại bỏ parser, field alias hoặc semantic compatibility mode cũ.

### Sơ đồ rollout

~~~text
Engine v1 fleet
      |
      v
Deploy engine v2 (read v1 + v2)
      |
      v
Validate/migrate sample documents
      |
      v
Canary producers emit v2
      |
      v
Compare outcomes and monitor
      |
      v
Expand v2 usage
      |
      v
Migrate remaining documents
      |
      v
Stop producing v1
      |
      v
Retire v1 after compatibility window
~~~

Nếu engine v2 không thể đọc v1 hoặc không thể giữ semantics v1, phải có migration service hoặc dual execution path trước khi rollout.

## 16. Version negotiation và capability discovery

Khi nhiều engine cùng chạy, producer cần biết engine nào hỗ trợ tài liệu.

Một engine có thể công bố:

~~~yaml
engine:
  id: rule-engine-a
  version: 4.2
  supportedSyntax: [1, 2]
  supportedSchema: [1, 2, 3]
  supportedSemantics: [1]
  capabilities:
    moneyTypes: true
    eventTimeWindows: true
    retractOutput: false
~~~

Producer hoặc router có thể so sánh yêu cầu của tài liệu với capability của engine.

### Version support không chỉ là số version

Hai engine cùng hỗ trợ syntax 2 nhưng khác capability:

- Engine A hỗ trợ Money nhưng không hỗ trợ retract.
- Engine B hỗ trợ retract nhưng không hỗ trợ session window.

Vì vậy, cần kiểm tra cả version lẫn capability feature.

### Chọn engine trước khi thực thi

Quy trình có thể là:

1. Đọc version trong document envelope.
2. Xác định schema/syntax/semantics yêu cầu.
3. Lấy capability của engine candidate.
4. Loại engine không đáp ứng.
5. Chọn engine theo policy và tie-breaker xác định.
6. Ghi engine/version/capability đã chọn vào execution metadata.

Không nên gửi tài liệu đến một engine rồi mới phát hiện giữa execution rằng operator quan trọng không được hỗ trợ, trừ khi fallback được thiết kế và quan sát rõ ràng.

## 17. Chạy song song hai version để kiểm chứng

Trước khi chuyển policy quan trọng sang semantics mới, có thể chạy shadow evaluation:

- Engine cũ là nguồn kết quả chính.
- Engine mới chạy cùng input ở chế độ không phát side effect.
- So sánh output, decision, error và plan metadata.
- Ghi mismatch để review.

Ví dụ:

~~~text
request input
   |
   +--> Engine v1 --> authoritative result
   |
   +--> Engine v2 --> shadow result
                     |
                     v
               compare + report
~~~

Shadow mode cần đảm bảo engine phụ không gửi email, trừ tiền, tạo reservation hoặc sửa desired state. Nếu DSL có effect, phải dùng dry-run/sandbox hoặc tách decision evaluation khỏi action execution.

### Phân loại mismatch

- Kết quả khác do bug.
- Kết quả khác do semantics version mới có chủ ý.
- Schema mapping khác.
- Engine thiếu capability.
- Input snapshot hoặc clock không giống nhau.
- Nondeterminism hoặc side effect bị kích hoạt.

Không nên coi mọi mismatch là lỗi engine mới. Một thay đổi semantics có chủ đích phải được xác nhận bằng policy owner và tài liệu migration.

## 18. Versioning của cấu hình desired state và policy đang hoạt động

Desired-state system thường lưu một cấu hình mong muốn và controller liên tục reconcile. Nếu schema hoặc semantics của cấu hình đổi, controller có thể đọc cùng một document theo cách khác.

Ví dụ:

~~~yaml
apiVersion: platform.example/v1
kind: DeploymentPolicy
spec:
  replicas: 3
~~~

Phiên bản mới có thể đổi field hoặc thêm rollout strategy:

~~~yaml
apiVersion: platform.example/v2
kind: DeploymentPolicy
spec:
  replicaTarget:
    minimum: 3
    maximum: 5
  rollout:
    strategy: gradual
~~~

Controller cần biết:

- API/schema version của desired state.
- Conversion path giữa version.
- Defaulting rules.
- Validation rules.
- Controller version/capability.
- Ownership và source of truth.
- Status version và điều kiện convergence.

Conversion không được vô tình tạo action nguy hiểm. Ví dụ, thiếu maximum không nên tự động diễn giải thành 0 replica nếu semantics cũ là không giới hạn.

### Spec version và observed status version

Status nên cho biết controller đã quan sát hoặc xử lý revision nào:

~~~yaml
status:
  observedGeneration: 12
  conditions:
    - type: Ready
      status: "True"
      reason: Reconciled
~~~

observedGeneration là ví dụ pattern phổ biến. Nó giúp người vận hành biết status đã phản ánh desired spec mới nhất hay vẫn đang xử lý revision cũ.

## 19. Versioning ảnh hưởng SQL, Java Stream, logic và constraint ra sao?

DSL có thể biên dịch sang nhiều dạng thực thi. Mỗi backend phải giữ semantics của version được khai báo.

### SQL

Một DSL semantic version có thể quy định:

- NULL so sánh ra UNKNOWN.
- Money so sánh chỉ khi cùng currency.
- Timestamp dùng UTC instant.

SQL generator phải tạo biểu thức tương đương. Nếu database dùng kiểu hoặc collation khác, adapter cần mô phỏng semantics DSL hoặc từ chối capability không đáp ứng.

### Java Stream

Compiler hoặc runtime Java cần giữ:

- Predicate null semantics.
- Ordering guarantee.
- Duplicate behavior.
- Numeric precision.
- Evaluation laziness nếu là một phần contract.

Không được tự thay BigDecimal bằng double chỉ vì engine mới nhanh hơn nếu kết quả có thể đổi.

### Logic/constraint

Version semantics có thể quy định:

- Closed-world hay open-world assumption.
- Negation semantics.
- Unique constraint.
- Integer domain bounds.
- Objective tie-breaker.

Nếu solver mới trả một nghiệm khác nhưng vẫn thỏa constraint và objective, có thể đó là kết quả hợp lệ nếu hợp đồng không quy định nghiệm duy nhất. Nếu cần deterministic output, phải định nghĩa tie-breaker.

### Desired state

Version schema và semantics quyết định:

- Default field.
- Ownership.
- Merge/patch behavior.
- Delete semantics.
- Drift detection.
- Reconcile retry.
- Điều kiện coi là converged.

Một thay đổi default hoặc merge rule có thể làm controller tạo/xóa tài nguyên dù YAML source không đổi.

## 20. Kiểm thử tiến hóa version

Một bộ test versioning cần nhiều lớp.

### Parser compatibility tests

- Tài liệu cũ vẫn parse được bằng parser mới nếu cam kết hỗ trợ.
- Syntax mới parse thành AST đúng.
- Syntax deprecated phát cảnh báo.
- Syntax removed trả lỗi có vị trí source rõ.
- Precedence và associativity được kiểm tra bằng AST golden tests.

### Schema compatibility tests

- Required/optional field.
- Unknown field policy.
- Enum value mới.
- Rename alias.
- Type conversion.
- Nested schema/reference.
- Null và missing.

### Semantic regression tests

- Cùng input, policy cũ và semantic profile cũ phải cho kết quả đã công bố.
- NULL/missing/default.
- Precision, rounding, unit và currency.
- Timezone, event time và boundary.
- Ordering, duplicate và collection semantics.
- Side effect, retry và idempotency.

### Migration tests

- Migration từng version step.
- Migration trực tiếp và theo chuỗi.
- Idempotency.
- Không mất metadata.
- Mismatch field cũ/mới.
- Thiếu thông tin không thể suy luận.
- Rollback hoặc giữ source document gốc.

### Engine compatibility tests

- Engine công bố đúng capability.
- Engine từ chối version không hỗ trợ.
- Router chọn engine đủ điều kiện.
- Fallback được ghi nhận.
- Cùng semantic profile cho kết quả tương đương giữa backend.
- Shadow evaluation không tạo side effect.

## 21. Golden tests, differential tests và conformance suite

Một conformance suite là bộ ví dụ chuẩn mà mọi parser/engine version phải thực hiện đúng.

Ví dụ fixture:

~~~text
case: null-age-negation
syntaxVersion: 1
semanticProfileVersion: 1
input:
  customer.age: null
expression:
  NOT (customer.age >= 18)
expected:
  UNKNOWN
~~~

Mọi engine tuyên bố hỗ trợ semantic version 1 phải trả kết quả theo fixture này.

### Golden tests

Lưu:

- Source DSL.
- Parsed AST hoặc canonical IR.
- Schema/type-check result.
- Execution result.
- Diagnostic metadata nếu cần.

Golden test phát hiện parser hoặc compiler thay đổi ngoài ý muốn.

### Differential tests

Chạy cùng tài liệu và input qua:

- Reference interpreter.
- SQL backend.
- Java backend.
- Engine version cũ.
- Engine version mới.

So sánh theo semantics đã khai báo. Nếu backend có output ordering khác nhưng contract không quy định order, chuẩn hóa đúng phạm vi; nếu order là một phần contract, giữ nguyên khi so sánh.

### Không dùng golden file như nguồn chân lý duy nhất

Golden output cũng có thể được tạo từ bug. Kết hợp test tính tay, reference implementation, invariant và review nghiệp vụ để tránh khóa nhầm hành vi sai.

## 22. Deprecation và vòng đời của một construct

Một syntax hoặc schema field không nên bị xóa ngay sau khi có cách mới.

Vòng đời có thể gồm:

1. **Proposed:** thiết kế và thảo luận.
2. **Experimental:** dùng thử, chưa có guarantee ổn định.
3. **Stable:** có contract và version policy rõ.
4. **Deprecated:** vẫn hỗ trợ nhưng khuyến nghị thay thế.
5. **Removed:** parser/schema mới từ chối.

Khi deprecate, cần công bố:

- Construct nào bị deprecated.
- Version bắt đầu cảnh báo.
- Replacement được khuyến nghị.
- Migration tự động có hay không.
- Thời điểm dự kiến loại bỏ.
- Engine nào còn hỗ trợ.

### Cảnh báo phải chỉ ra cách sửa

~~~text
WARNING DSL-SYN-014
order.total >= 500000 uses an implicit currency.
Use order.total >= 500000 VND.
The old form remains supported in syntax v1.
~~~

Thông báo chung “syntax deprecated” không đủ giúp người viết policy sửa đúng.

## 23. Release notes và provenance

Mỗi release DSL/engine nên ghi:

- Version document/schema/syntax/semantics hỗ trợ.
- Construct mới.
- Construct deprecated/removed.
- Thay đổi default hoặc type rule.
- Thay đổi NULL, time, numeric hoặc ordering semantics.
- Bug fix có thể làm đổi output.
- Migration tool và giới hạn.
- Capability mới hoặc bị loại.
- Ma trận engine compatibility.

Execution record nên lưu provenance:

~~~text
documentId
documentRevision
documentFormatVersion
schemaVersion
syntaxVersion
semanticProfileVersion
sourceSchemaVersion
engineName
engineVersion
backend
planId
configurationVersion
executedAt
~~~

Với dữ liệu cần audit, provenance cho phép tái hiện kết quả: tài liệu nào, schema nguồn nào, semantic profile nào và engine nào đã xử lý.

## 24. Quy trình thiết kế một thay đổi DSL

1. Xác định thay đổi thuộc document format, schema, syntax hay semantics.
2. Ghi rõ lý do và hành vi hiện tại.
3. Viết ví dụ trước/sau với expected result.
4. Đánh giá backward, forward, source, semantic và wire compatibility.
5. Xác định consumer/engine cũ sẽ xử lý field hoặc syntax mới thế nào.
6. Quyết định version bump và compatibility window.
7. Viết parser/schema/type/semantic tests.
8. Viết migration có source/target version và dry-run.
9. Chạy conformance và differential tests.
10. Công bố capability và ma trận hỗ trợ.
11. Rollout expand-contract hoặc canary.
12. Theo dõi mismatch, error rate, fallback và migration progress.
13. Chỉ loại bỏ construct cũ khi hết compatibility window và đã xác nhận consumer.
14. Lưu provenance và release notes.

## 25. Checklist review versioning

- Document format, schema, syntax và semantics đã được tách riêng chưa?
- Version của schema dữ liệu nguồn có được ghi không?
- Policy revision có độc lập với language version không?
- Default, NULL, missing và unknown field có quy tắc rõ không?
- Unit, currency, precision, rounding và timezone có nằm trong contract không?
- Thay đổi precedence có được xem là syntax breaking change không?
- Optimizer có giữ semantics quan sát được không?
- Engine có công bố supported versions và capabilities không?
- Có ma trận producer/consumer/engine version không?
- Migration có source/target version, dry-run, audit và idempotency không?
- Migration có từ chối khi thiếu thông tin không thể suy luận?
- Rollout có expand, migrate/observe và contract không?
- Shadow mode có ngăn side effects không?
- Conformance suite có golden, reference và differential tests không?
- Deprecation warning có replacement và lịch loại bỏ không?
- Execution provenance có đủ để tái hiện kết quả không?

## Kết luận

Tiến hóa DSL an toàn đòi hỏi tách version của document format, schema, syntax và semantics. Schema xác định cấu trúc được chấp nhận; syntax xác định cách viết và parse; semantics quyết định biểu thức thực sự có nghĩa gì khi engine chạy. Thay đổi field hoặc grammar có thể vẫn giữ nguyên kết quả, nhưng thay đổi default, NULL, unit, rounding, time hoặc ordering có thể làm policy cũ đổi hành vi dù source không đổi. Vì vậy, cần version rõ ràng, compatibility matrix, canonical IR, migration có kiểm soát, capability negotiation, expand-contract rollout và conformance tests. Khi execution record lưu đầy đủ document revision, schema, syntax, semantic profile và engine version, nhóm phát triển có thể nâng cấp engine mà vẫn giải thích và tái hiện được kết quả của các đặc tả đã phát hành.
