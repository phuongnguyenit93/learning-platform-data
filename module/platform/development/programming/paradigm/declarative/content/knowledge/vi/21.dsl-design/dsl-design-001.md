# Ngôn ngữ chuyên biệt miền (DSL) giải quyết phạm vi bài toán nào?

Ngôn ngữ chuyên biệt miền (Domain-Specific Language, DSL) là ngôn ngữ được thiết kế để mô tả và xử lý một nhóm vấn đề trong một miền cụ thể. Thay vì cung cấp mọi khả năng như ngôn ngữ lập trình đa mục đích, DSL tập trung vào khái niệm, quy tắc và thao tác mà người làm trong miền đó thường sử dụng.

SQL tập trung vào truy vấn và biến đổi dữ liệu quan hệ. Regular expression tập trung vào mô tả mẫu chuỗi. CSS mô tả cách trình bày giao diện. Một DSL định tuyến có thể mô tả điều kiện và đích của request; một DSL workflow có thể mô tả trạng thái, sự kiện và chuyển tiếp; một DSL build có thể mô tả task, dependency, input và output.

DSL giải quyết tốt những bài toán có từ vựng và quy tắc tương đối ổn định, lặp lại ở nhiều nơi, cần được đọc hoặc kiểm tra bởi nhiều vai trò, và có thể được chuyển thành một mô hình mà engine hiểu được. Nó đặc biệt hữu ích khi một nhóm muốn diễn đạt ý định nghiệp vụ mà không buộc mọi người phải viết lại thuật toán thực thi.

Tuy nhiên, DSL không tự làm bài toán đơn giản hơn. Một DSL chỉ có giá trị khi lợi ích từ ngôn ngữ tập trung, tính an toàn, khả năng kiểm tra và khả năng tái sử dụng lớn hơn chi phí thiết kế cú pháp, semantics, tooling, tài liệu và bảo trì. Nếu miền bài toán thay đổi liên tục hoặc chỉ có một vài thao tác đơn giản, API hoặc cấu hình thông thường có thể phù hợp hơn.

## 1. DSL là gì?

Một DSL cung cấp cách biểu đạt được tối ưu cho một miền:

- **Miền (domain):** phạm vi vấn đề mà ngôn ngữ phục vụ.
- **Từ vựng (vocabulary):** khái niệm và thuật ngữ quen thuộc trong miền.
- **Cú pháp (syntax):** cách viết các khái niệm thành biểu thức hoặc cấu trúc.
- **Ngữ nghĩa (semantics):** ý nghĩa và quy tắc của mỗi cấu trúc.
- **Mô hình thực thi:** cách diễn giải, kiểm tra, biên dịch hoặc áp dụng mô tả đó.

Ví dụ, trong miền truy vấn dữ liệu, các khái niệm như bảng, cột, phép nối, điều kiện lọc, nhóm và sắp xếp là từ vựng tự nhiên. SQL cung cấp cú pháp để kết hợp chúng và một engine thực hiện truy vấn.

~~~sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(total) > 1000000
ORDER BY revenue DESC;
~~~

Người viết mô tả tập kết quả mong muốn. Database engine quyết định kế hoạch thực thi, chọn index, thứ tự join và cách phân bổ công việc. SQL không yêu cầu người viết chỉ rõ từng bước đọc record hay cấu trúc vòng lặp.

### DSL không nhất thiết là ngôn ngữ độc lập

DSL có thể là:

- Một ngôn ngữ văn bản có grammar riêng.
- Một tập cấu trúc trong YAML, JSON hoặc XML.
- Một API fluent được xây trên ngôn ngữ đa mục đích.
- Một tập annotation hoặc macro mang ý nghĩa trong một framework.
- Một biểu thức nhỏ được nhúng vào ngôn ngữ khác.

Điểm quyết định không phải file có phần mở rộng riêng hay có parser riêng. Điều quyết định là cách biểu đạt tập trung vào một miền, với semantics và cơ chế xử lý được xác định.

### DSL không nhất thiết khai báo

DSL có thể khai báo hoặc mệnh lệnh:

- SQL thường khai báo kết quả truy vấn.
- Regular expression khai báo mẫu cần khớp.
- Một DSL workflow có thể khai báo trạng thái và chuyển tiếp.
- Một DSL automation có thể mô tả chuỗi hành động theo thứ tự.

Vì vậy, DSL và lập trình khai báo là hai khái niệm khác nhau. DSL nói về phạm vi ngôn ngữ; khai báo nói về cách mô tả công việc. Một DSL có thể dùng phong cách khai báo, mệnh lệnh hoặc kết hợp.

## 2. DSL giải quyết vấn đề gì?

DSL có giá trị khi cách diễn đạt chung của ngôn ngữ đa mục đích quá rộng hoặc quá thấp cấp so với công việc trong miền.

### Thu hẹp khoảng cách giữa nghiệp vụ và triển khai

Giả sử nhóm vận hành cần mô tả chính sách định tuyến:

- Request có header X-Region bằng VN được gửi tới cụm nội địa.
- Request có loại premium được ưu tiên.
- Request chưa xác thực chỉ được gọi route công khai.

Nếu viết toàn bộ bằng code Java, người đọc phải hiểu framework, class, object và control flow. Một DSL nhỏ có thể diễn đạt quy tắc bằng vocabulary của routing:

~~~text
route "customer-read"
  when region == "VN"
   and authenticated
  send to "customer-service-vn"
  timeout 2s
~~~

DSL này chỉ hữu ích nếu người vận hành và nhà phát triển cùng hiểu chính xác các khái niệm như region, authenticated, timeout và route. Nếu semantics mơ hồ, DSL chỉ che giấu sự phức tạp thay vì giải quyết nó.

### Giảm lặp lại của quy tắc

Một tổ chức có thể có hàng trăm route, policy, workflow hoặc build task. Nếu mọi quy tắc đều được viết bằng code tổng quát, các nhóm có thể lặp lại cùng một boilerplate và dễ lệch nhau.

DSL cung cấp một dạng biểu diễn chuẩn. Engine hoặc thư viện dùng chung diễn giải quy tắc, trong khi mỗi nhóm chỉ cung cấp dữ liệu riêng cho miền của mình.

### Giới hạn những gì người dùng được phép diễn đạt

Một DSL có thể chỉ cho phép các thao tác an toàn. Ví dụ DSL truy vấn báo cáo chỉ hỗ trợ SELECT, filter, aggregate và giới hạn thời gian; nó không cho phép sửa dữ liệu hoặc gọi tùy ý hệ thống file.

Một ngôn ngữ đa mục đích có thể biểu đạt gần như mọi hành động của chương trình. DSL có thể thu hẹp tập khả năng, từ đó giúp:

- Kiểm tra trước khi thực thi.
- Phân quyền theo loại thao tác.
- Giới hạn tài nguyên.
- Sinh kế hoạch thực thi an toàn.
- Giải thích vì sao một quy tắc được chấp nhận hoặc từ chối.

### Tách ý định khỏi cách thực thi

Một DSL có thể giữ nguyên mô tả trong khi engine thay đổi cách chạy. Ví dụ cùng một query DSL có thể được thực thi trên database cục bộ, data warehouse hoặc distributed query engine nếu các engine cùng hỗ trợ semantics cần thiết.

Sự tách biệt này có giá trị khi cách thực thi thay đổi thường xuyên nhưng hợp đồng của miền tương đối ổn định.

## 3. Phạm vi miền phải đủ rõ

Một DSL cần có ranh giới. Nếu không xác định rõ bài toán nào thuộc miền, ngôn ngữ sẽ dần biến thành một ngôn ngữ đa mục đích khó hoàn thiện.

### Xác định người dùng và công việc

Trước khi thiết kế cú pháp, hãy xác định:

- Ai viết mô tả: developer, analyst, operator, administrator hay domain expert?
- Ai đọc và review?
- Ai chịu trách nhiệm khi quy tắc sai?
- Mô tả được tạo lúc build, deploy, startup hay runtime?
- Quy tắc thay đổi thường xuyên đến mức nào?
- Mức độ chính xác và khả năng giải thích cần thiết ra sao?

Ví dụ DSL pricing có thể được viết bởi chuyên viên nghiệp vụ, nhưng engine tính giá được triển khai bởi developer. Khi đó, ngôn ngữ cần thể hiện các khái niệm giá, tiền tệ, khoảng thời gian, phân khúc khách hàng và thứ tự áp dụng rule.

### Xác định vocabulary cốt lõi

Một miền pricing có thể có:

| Khái niệm | Ý nghĩa |
|---|---|
| Product | Sản phẩm được định giá |
| Customer segment | Nhóm khách hàng |
| Base price | Giá gốc |
| Discount | Khoản giảm |
| Tax | Thuế |
| Validity period | Khoảng thời gian rule có hiệu lực |
| Priority | Thứ tự ưu tiên giữa các rule |

Nếu hai người trong miền hiểu khác nhau về discount hoặc base price, việc đặt tên trong DSL không giải quyết được vấn đề. Cần chuẩn hóa domain model trước khi định nghĩa syntax.

### Xác định phần nằm ngoài miền

Một DSL pricing có thể mô tả cách chọn rule và tính giá. Nó không nhất thiết phải mô tả:

- Giao diện đăng nhập.
- Kết nối database.
- Quản lý credential.
- Gửi email.
- Triển khai container.

Các concern này thuộc hệ thống bao quanh. Giữ phạm vi hẹp giúp ngôn ngữ dễ học và engine dễ kiểm tra.

### Domain boundary có thể giao nhau

Một workflow có thể gọi pricing service, inventory service và payment service. DSL workflow mô tả thứ tự hoặc điều kiện phối hợp; DSL pricing mô tả quy tắc tính giá. Hai miền có thể kết hợp qua interface ổn định mà không cần hợp nhất thành một ngôn ngữ khổng lồ.

## 4. DSL so với ngôn ngữ lập trình đa mục đích

Ngôn ngữ lập trình đa mục đích (General-Purpose Language, GPL) được thiết kế để giải quyết nhiều loại vấn đề. Java, Kotlin, Python, C# và JavaScript có thể mô hình hóa nhiều domain khác nhau.

DSL tập trung vào một miền và có thể loại bỏ những khả năng không cần thiết.

| Tiêu chí | GPL | DSL |
|---|---|---|
| Phạm vi | Nhiều loại vấn đề | Một miền hoặc một nhóm tác vụ hẹp |
| Vocabulary | Khái niệm tính toán tổng quát | Thuật ngữ của miền |
| Abstraction | Biến, hàm, object, control flow | Rule, query, route, schema, transition... |
| Tự do biểu đạt | Rộng | Có chủ ý giới hạn |
| Tooling | Compiler, debugger, ecosystem rộng | Phụ thuộc mức đầu tư của DSL |
| Người dùng | Thường cần kỹ năng lập trình | Có thể gồm domain expert nếu syntax phù hợp |
| Thực thi | Runtime/compiler của GPL | Interpreter/compiler/engine riêng hoặc host runtime |

### DSL không thay thế GPL

DSL thường được triển khai bằng GPL. Parser, validator, interpreter và engine là code thông thường. DSL mô tả phần việc trong miền; GPL xây dựng và vận hành hệ thống hỗ trợ nó.

Ví dụ:

- Java viết parser cho DSL pricing.
- DSL pricing mô tả các rule giảm giá.
- Pricing engine diễn giải rule và gọi domain service.

Không cần viết lại hệ thống bằng DSL chỉ vì muốn dùng DSL cho một phần nghiệp vụ.

## 5. Internal DSL và External DSL

### Internal DSL

Internal DSL được biểu diễn bằng cú pháp của một ngôn ngữ host, thường tận dụng function, method chaining, lambda, extension function hoặc builder.

Ví dụ Kotlin:

~~~kotlin
val policy = policy {
    allow("read-customer") {
        subject hasRole "support"
        resource startsWith "/customers/"
    }

    deny("delete-customer") {
        environment eq "production"
        subject lacksRole "admin"
    }
}
~~~

Đây là minh họa cú pháp. Các function, infix operation và type tương ứng phải được thư viện định nghĩa.

Ưu điểm:

- Tận dụng compiler, IDE, refactoring và type system của host language.
- Không nhất thiết phải viết parser riêng.
- Dễ kết hợp với code và thư viện hiện có.
- Có thể kiểm tra nhiều lỗi ngay khi compile.

Hạn chế:

- Người dùng phải biết host language.
- Cú pháp bị giới hạn bởi grammar và quy tắc của host.
- Một số biểu thức có thể trông giống DSL nhưng thực chất là code tùy ý, làm giảm khả năng sandbox hoặc phân tích tĩnh.

### External DSL

External DSL có cú pháp riêng, thường được lưu trong file cấu hình hoặc tài liệu:

~~~text
policy "customer-read" {
  allow when {
    role == "support"
    resource.path startsWith "/customers/"
  }
}
~~~

Ưu điểm:

- Cú pháp có thể được thiết kế theo vocabulary của domain.
- Người không biết host language vẫn có thể đọc hoặc chỉnh sửa nếu ngôn ngữ đủ đơn giản.
- Có thể giới hạn grammar và khả năng biểu đạt.
- Có thể version và review như artifact riêng.

Hạn chế:

- Cần parser, diagnostics, formatter và tooling.
- Phải thiết kế type checking, error recovery và compatibility.
- Debugging thường cần source map hoặc trace từ DSL tới engine.
- Phải duy trì một ecosystem riêng.

### Chọn loại nào?

Internal DSL phù hợp khi người dùng chủ yếu là developer, host language đã quen thuộc và compiler có thể kiểm tra phần lớn quy tắc.

External DSL phù hợp khi ngôn ngữ cần được chỉnh sửa độc lập với code, có nhiều người dùng ngoài nhóm phát triển hoặc cần giới hạn chặt những thao tác được phép.

Không có loại nào tốt hơn trong mọi tình huống. Chi phí tooling và kỹ năng người dùng thường là yếu tố quyết định.

## 6. DSL khai báo và DSL mệnh lệnh

DSL có thể thể hiện ý định hoặc thể hiện trình tự.

### DSL khai báo

DSL khai báo mô tả kết quả, quan hệ hoặc constraint:

~~~text
table "orders"
  select customer_id, sum(total)
  where status == "PAID"
  group by customer_id
~~~

Người dùng mô tả dữ liệu cần lấy; query engine chọn kế hoạch thực thi.

### DSL mệnh lệnh

DSL mệnh lệnh mô tả các bước:

~~~text
open "orders.csv"
read each row
if row.status == "PAID"
  add row.total to current_customer_total
write report
~~~

Người dùng mô tả trình tự xử lý. Engine hoặc interpreter thực hiện theo thứ tự đó.

### DSL kết hợp

Một số DSL mô tả cấu hình và quan hệ, nhưng cho phép action theo trình tự:

~~~text
workflow "fulfill-order"
  on OrderAccepted
  reserve inventory
  if inventory.available
    authorize payment
    ship order
  else
    release reservation
    notify customer
~~~

Phần workflow mô tả sự kiện, bước và nhánh. Engine quản lý trạng thái và thực hiện action. Đây là DSL domain-specific nhưng không hoàn toàn declarative.

### Vì sao phân biệt quan trọng?

Khi semantics khai báo, engine có thể có quyền chọn thứ tự, tối ưu hoặc chạy song song trong giới hạn hợp đồng. Khi semantics mệnh lệnh, thứ tự bước thường là một phần ý nghĩa và không thể tùy tiện hoán đổi.

Không nên gọi một DSL là declarative chỉ vì nó nằm trong file YAML. Cần xem người viết mô tả kết quả hay điều khiển từng bước.

## 7. DSL so với cấu hình thông thường

Cấu hình thường cung cấp giá trị cho chương trình đã có:

~~~yaml
server:
  port: 8080
  timeout: 2s
  retries: 3
~~~

Ứng dụng đọc các giá trị này và áp dụng vào hành vi đã được code định nghĩa. Đây có thể chỉ là dữ liệu cấu hình.

Một DSL có thể đi xa hơn bằng cách biểu diễn rule, biểu thức, quan hệ và composition:

~~~yaml
routes:
  - name: customer-read
    when:
      all:
        - claim: authenticated
        - header: X-Region
          equals: VN
    destination: customer-service-vn
    timeout: 2s
~~~

Ví dụ này có cấu trúc và semantics của một ngôn ngữ nhỏ: điều kiện có toán tử, rule có tên, route có đích và timeout. Engine cần xác thực cấu trúc, kiểu dữ liệu và cách đánh giá điều kiện.

Ranh giới giữa configuration và DSL không tuyệt đối. Cấu hình có thể là một DSL khi nó có grammar, semantics và composition đủ rõ. Điều quan trọng là hiểu trách nhiệm của engine và mức độ biểu đạt được cho phép.

## 8. DSL so với schema

Schema thường mô tả hình dạng dữ liệu và constraint: field nào có mặt, kiểu gì, giá trị nào hợp lệ, quan hệ nào được phép. DSL có thể mô tả thao tác hoặc quy tắc dựa trên dữ liệu đó.

Ví dụ:

- JSON Schema mô tả payload có field customerId là string và total là number.
- DSL pricing mô tả cách tính giá theo segment, thời gian và discount.
- Pricing engine kiểm tra và thực thi các rule.

Schema có thể là một phần của DSL hoặc là contract đầu vào cho DSL. Một tài liệu JSON/YAML không tự động là DSL chỉ vì có cấu trúc.

| Câu hỏi | Schema | DSL |
|---|---|---|
| Dữ liệu có hình dạng gì? | Trọng tâm | Có thể có nhưng không bắt buộc |
| Giá trị nào hợp lệ? | Constraint dữ liệu | Có thể thêm constraint domain |
| Quy tắc được kết hợp ra sao? | Có giới hạn theo schema language | Có thể mô tả composition |
| Engine làm gì với mô tả? | Validate/deserialize/generate | Interpret/compile/execute/plan |
| Có thể có control flow? | Thường không phải trọng tâm | Có thể, tùy DSL |

## 9. Những ví dụ DSL quen thuộc

### SQL: truy vấn dữ liệu quan hệ

SQL cung cấp vocabulary cho bảng, cột, join, filter, group và transaction. Query engine phân tích query, kiểm tra tên và kiểu, tối ưu execution plan rồi thực thi.

### Regular expression: mô tả mẫu chuỗi

~~~regex
^[A-Z]{2}-[0-9]{6}$
~~~

Biểu thức mô tả chuỗi gồm hai chữ hoa, dấu gạch nối và sáu chữ số. Regex engine diễn giải mẫu. Một biểu thức quá phức tạp có thể gây backtracking tốn tài nguyên, nên DSL nhỏ vẫn cần giới hạn hiệu năng.

### CSS: mô tả quy tắc trình bày

~~~css
.notice {
  color: #7a3e00;
  padding: 0.75rem;
  border-radius: 0.25rem;
}
~~~

CSS mô tả selector và declaration. Browser cascade, tính specificity và tính toán style để áp dụng cho phần tử.

### Terraform HCL: mô tả hạ tầng mong muốn

~~~hcl
resource "example_instance" "api" {
  name  = "customer-api"
  count = 2
}
~~~

HCL kết hợp cấu trúc khai báo và biểu thức. Provider và Terraform engine lập kế hoạch thay đổi để đưa hạ tầng tới trạng thái được mô tả.

### Build DSL

Một build DSL có thể mô tả:

~~~text
task "package"
  consumes compile.output
  consumes resources
  produces "app.jar"
~~~

Build engine hiểu quan hệ task và artifact để lập dependency graph. Thuật toán nén JAR nằm trong task implementation hoặc tool được gọi.

### Routing DSL

Một routing DSL có thể mô tả route theo điều kiện và đích:

~~~text
route "invoice-query"
  when method == GET
   and path startsWith "/invoices/"
  authorize "invoice:read"
  forward to "invoice-service"
~~~

Engine có thể parse, kiểm tra route conflict, xác thực authority và tạo cấu hình router. Cần xác định rõ thứ tự authorization và forwarding; không được để rule ưu tiên mơ hồ.

## 10. Khi nào DSL đem lại giá trị lớn?

DSL thường phù hợp khi có nhiều quy tắc cùng dạng, người dùng cần đọc/viết chúng thường xuyên và engine có thể cung cấp một semantics thống nhất.

Các tín hiệu tích cực:

- Một miền có vocabulary ổn định.
- Nhiều nhóm lặp lại cùng một cấu trúc.
- Người dùng domain cần chỉnh sửa mà không thay đổi code nền.
- Cần giới hạn khả năng để tăng an toàn.
- Quy tắc cần validate trước khi áp dụng.
- Cần giải thích hoặc audit cách một quyết định được tạo ra.
- Có nhiều backend/engine muốn dùng chung contract.
- Quy tắc có thể được version và quản lý độc lập.

Ví dụ tốt:

- Rule pricing được cập nhật thường xuyên nhưng engine tính giá ổn định.
- Workflow nghiệp vụ có trạng thái, event và transition rõ.
- Policy authorization cần review bởi security team.
- Query/report DSL cho analyst chỉ được đọc dữ liệu được phép.
- Build convention dùng chung giữa nhiều module.

## 11. Khi nào không nên tạo DSL?

DSL có chi phí dài hạn. Không nên tạo chỉ vì muốn cú pháp trông ngắn hơn.

### Bài toán nhỏ và ít lặp lại

Nếu chỉ có vài cấu hình tĩnh, một file YAML rõ ràng có thể đủ. Tạo grammar, parser và compiler riêng có thể tốn nhiều công hơn lợi ích thu được.

### Domain chưa ổn định

Nếu thuật ngữ và quy tắc nghiệp vụ thay đổi hàng tuần, DSL có thể liên tục phá vỡ cú pháp và semantics. Nên ổn định domain model trước, hoặc bắt đầu bằng API/configuration có cấu trúc đơn giản.

### GPL đã giải quyết tốt bài toán

Nếu người dùng là developer giàu kinh nghiệm, một thư viện type-safe hoặc API fluent có thể đáp ứng nhu cầu mà không cần tạo ngôn ngữ mới.

### Không có người sở hữu engine

Một DSL không có nhóm chịu trách nhiệm parser, validator, runtime, security và versioning sẽ nhanh chóng trở thành định dạng khó hiểu mà không ai dám thay đổi.

### Không thể giới hạn tác động

Nếu DSL cho phép gọi tùy ý Java method, truy cập file, network hoặc reflection, nó có thể có quyền gần như GPL nhưng thiếu tooling và safety guarantees của GPL. Trong trường hợp đó, DSL không tạo ra ranh giới bảo vệ đáng kể.

## 12. Thiết kế DSL bắt đầu từ domain model

Không nên bắt đầu bằng việc chọn dấu ngoặc, từ khóa hoặc YAML. Hãy bắt đầu bằng khái niệm của miền và các invariant.

### Bước 1: mô tả các khái niệm

Với DSL policy:

- Subject: ai thực hiện hành động.
- Resource: đối tượng được truy cập.
- Action: thao tác cần thực hiện.
- Condition: điều kiện áp dụng.
- Effect: allow hoặc deny.
- Priority: cách xử lý rule cạnh tranh.

### Bước 2: xác định invariant

Ví dụ:

- Mỗi rule phải có tên duy nhất.
- Mỗi rule phải có effect.
- Resource matcher phải có kiểu hợp lệ.
- Một policy phải có default decision.
- Rule deny có ưu tiên như thế nào phải được định nghĩa.

Invariant là phần cốt lõi của semantics. Nếu không xác định chúng, syntax đẹp cũng không làm DSL đáng tin.

### Bước 3: chọn đơn vị composition

Các rule có thể kết hợp bằng:

- AND: mọi điều kiện đều đúng.
- OR: ít nhất một điều kiện đúng.
- NOT: phủ định điều kiện.
- Priority: rule nào được xét trước.
- Override: rule nào có thể thay thế kết quả trước.

Không nên dùng các từ này nếu ý nghĩa không rõ. Đặc biệt, thứ tự rule và default behavior phải được công bố.

### Bước 4: xác định semantics khi thiếu hoặc lỗi

Ví dụ:

- Không có rule khớp thì deny hay allow?
- Hai rule xung đột thì rule nào thắng?
- Field không biết tên thì reject hay ignore?
- Giá trị null có nghĩa là thiếu, rỗng hay false?
- Reference không resolve được thì build fail hay runtime fail?

Mặc định an toàn phải được chọn theo miền. Với authorization, deny-by-default thường phù hợp; với query/report, có thể trả lỗi validation thay vì tạo query rỗng.

## 13. Các thành phần của một DSL hoàn chỉnh

Một DSL production thường có nhiều thành phần hơn syntax:

~~~mermaid
flowchart TD
    A[DSL source] --> B[Parser]
    B --> C[AST or intermediate model]
    C --> D[Name and reference resolution]
    D --> E[Type and semantic validation]
    E --> F[Plan or compiled representation]
    F --> G[Interpreter or execution engine]
    G --> H[Result and diagnostics]
    C --> I[Formatter / IDE support]
    E --> J[Static analysis]
~~~

### Parser

Parser chuyển văn bản hoặc cấu trúc đầu vào thành AST (Abstract Syntax Tree) hoặc một model tương đương. Parser cần phát hiện lỗi cú pháp và chỉ ra vị trí để người dùng sửa.

### Name/reference resolution

Resolver tìm các tên, component, function, resource hoặc schema được tham chiếu. Nó cần xác định namespace, scope, import và version.

### Type checking

Type checker kiểm tra biểu thức có dùng đúng kiểu không. Ví dụ không thể so sánh duration với currency hoặc truyền một resource vào vị trí yêu cầu principal nếu DSL không định nghĩa phép chuyển đổi hợp lệ.

### Semantic validation

Semantic validation kiểm tra quy tắc vượt ra ngoài grammar:

- Rule name có duy nhất không?
- Có route nào không bao giờ được chọn?
- Có hai policy mâu thuẫn?
- Có tham chiếu vòng bị cấm?
- Có action không được phép trong môi trường hiện tại?

### Execution engine

Engine diễn giải AST, biên dịch thành bytecode/query/plan hoặc chuyển thành cấu hình cho hệ thống khác. Engine phải thực hiện đúng semantics đã công bố.

### Diagnostics và tooling

Một DSL dễ dùng cần:

- Error message có file, dòng, cột và nguyên nhân.
- Formatter để chuẩn hóa style.
- Syntax highlighting.
- Completion và navigation nếu có IDE support.
- Lint rule.
- Documentation và example.
- Version-aware migration tool nếu cú pháp thay đổi.

## 14. Cú pháp dễ đọc nhưng không mơ hồ

Syntax tốt giúp người dùng biểu đạt đúng ý mà không phải hiểu parser implementation.

### Dùng từ vựng của domain

Tên như reserveInventory, validUntil, customerSegment dễ hiểu hơn step1, flagA, x2, nếu chúng phản ánh khái niệm thật.

### Tránh từ khóa có nhiều nghĩa

Một từ priority có thể là thứ tự đánh giá rule, mức độ khẩn cấp hoặc độ ưu tiên tài nguyên. Nếu cùng một DSL cần nhiều ý nghĩa, hãy dùng tên rõ hơn như evaluationOrder và urgency.

### Quy định precedence và associativity

Nếu biểu thức có AND, OR và NOT, phải xác định thứ tự ưu tiên hoặc yêu cầu ngoặc:

~~~text
allow when (role == "admin" or role == "auditor")
       and resource.region == "VN"
~~~

Không để hai parser hoặc hai phiên bản engine diễn giải biểu thức theo thứ tự khác nhau.

### Không tạo cú pháp quá ngắn

Viết tắt có thể làm file ngắn nhưng tăng gánh nặng giải mã. Một DSL dùng bởi nhiều vai trò thường nên ưu tiên rõ nghĩa, nhất quán và diagnostics tốt hơn số ký tự.

## 15. Semantics: phần quan trọng hơn cú pháp

Hai DSL có syntax giống nhau vẫn có thể có semantics khác nhau. Một DSL policy có thể chọn first-match; DSL khác có thể kết hợp tất cả rule; một DSL khác dùng deny-overrides.

Hợp đồng semantics cần mô tả:

- Thứ tự đánh giá.
- Default behavior.
- Quy tắc null/missing.
- Kiểu dữ liệu và coercion.
- Xử lý lỗi.
- Side effect được phép.
- Concurrency và isolation.
- Determinism.
- Giới hạn tài nguyên.

### Ví dụ xung đột policy

~~~text
rule "support-read"
  allow when role == "support"

rule "sensitive-deny"
  deny when resource.sensitive == true
~~~

Nếu một user support truy cập resource nhạy cảm, kết quả phụ thuộc policy composition:

- First-match: phụ thuộc thứ tự rule.
- Deny-overrides: deny thắng.
- Allow-overrides: allow thắng.
- Explicit priority: rule có priority cao hơn thắng.

Không có lựa chọn nào đúng cho mọi miền. Nhưng DSL phải chọn một semantics duy nhất, công bố và kiểm thử nó.

### Determinism

Với cùng input và cùng phiên bản policy, kết quả nên ổn định nếu miền yêu cầu reproducibility. Nếu engine phụ thuộc thời gian, random hoặc remote state, những yếu tố đó phải được đưa vào execution context và audit.

## 16. An toàn và giới hạn khả năng DSL

DSL thường được dùng để cho phép người không viết code thay đổi hành vi hệ thống. Điều đó khiến security boundary trở thành một phần thiết kế.

### Giới hạn capability

Chỉ cung cấp những capability mà miền cần:

- Query DSL chỉ đọc từ các dataset được phép.
- Policy DSL chỉ kiểm tra context, không gọi network tùy ý.
- Workflow DSL chỉ gọi action đã đăng ký.
- Build DSL chỉ đọc/ghi input/output được khai báo.

Không cung cấp reflection, arbitrary code execution hoặc truy cập filesystem nếu không cần.

### Giới hạn tài nguyên

Một biểu thức có thể hợp lệ về cú pháp nhưng gây tốn tài nguyên:

- Regex có backtracking lớn.
- Query thiếu giới hạn và quét toàn bộ dữ liệu.
- Workflow tạo vòng lặp vô hạn.
- Rule recursion quá sâu.
- Biểu thức có số lượng node quá lớn.

Engine cần timeout, giới hạn độ sâu, số bước, memory, query cost hoặc số lượng reference phù hợp.

### Không coi DSL là sandbox tự động

Một DSL chỉ an toàn khi parser, resolver và engine thực sự giới hạn khả năng. Nếu DSL có thể gọi function tùy ý hoặc engine thực thi code do người dùng cung cấp, cần threat model, sandbox và kiểm soát quyền như khi chạy code.

## 17. Kiểm thử DSL

Một DSL cần test ở nhiều tầng:

### Parser tests

- Cú pháp hợp lệ.
- Cú pháp sai.
- Biểu thức lồng nhau.
- Escape, comment và Unicode.
- Error location chính xác.

### Type/semantic tests

- Tên không tồn tại.
- Sai kiểu dữ liệu.
- Duplicate identifier.
- Reference không resolve.
- Rule conflict.
- Cycle không hợp lệ.
- Version không hỗ trợ.

### Engine tests

- Kết quả đúng với từng rule.
- Default behavior.
- Precedence và composition.
- Side effect chỉ xảy ra khi được phép.
- Timeout và resource limit.
- Deterministic result.

### Compatibility tests

- DSL version cũ được parse đúng.
- Engine mới giữ semantics cũ theo cam kết.
- Migration tool chuyển đổi source.
- Snapshot/fixture từ hệ thống thực vẫn hợp lệ.

### Property-based tests

Nếu có invariant, có thể sinh nhiều input để kiểm tra:

- Deny rule không bị allow rule ưu tiên thấp ghi đè khi policy dùng deny-overrides.
- Query DSL không thể tạo statement ghi dữ liệu.
- Workflow không thể đi vào trạng thái terminal rồi tiếp tục action.
- Parser và formatter giữ nguyên semantics sau round-trip.

## 18. Versioning và evolution của DSL

DSL là một ngôn ngữ có người dùng và tài liệu đã tồn tại. Thay đổi cú pháp hoặc semantics có thể phá hàng loạt rule.

Phân biệt:

- **Syntax change:** cách viết thay đổi.
- **Semantic change:** cùng source nhưng kết quả thực thi thay đổi.
- **Vocabulary change:** thêm hoặc đổi tên domain concept.
- **Capability change:** người dùng được phép làm thêm hoặc bị giới hạn bớt.

Semantic change thường nguy hiểm hơn syntax change vì source vẫn parse nhưng hành vi đổi.

### Chiến lược version

- Gắn language version vào tài liệu hoặc package.
- Duy trì parser theo version trong giai đoạn chuyển đổi.
- Phát cảnh báo trước khi loại bỏ keyword.
- Có migration tool cho rename hoặc syntax change.
- Dùng golden tests để xác nhận semantics.
- Ghi version engine và DSL vào audit/log.

Không nên tự động nâng mọi file lên semantics mới nếu thay đổi có thể ảnh hưởng quyết định nghiệp vụ.

## 19. Quy trình đưa DSL vào một hệ thống

Một lộ trình thực tế:

1. Xác định domain, người dùng và công việc lặp lại.
2. Viết domain model và glossary.
3. Xác định invariant và default behavior.
4. Chọn internal hay external DSL.
5. Thiết kế cú pháp nhỏ nhất đủ diễn đạt use case.
6. Xây parser/model và semantic validator.
7. Xây engine với capability và resource limits rõ.
8. Tạo diagnostics, formatter, examples và documentation.
9. Chạy pilot với quy tắc thực tế.
10. Đo mức giảm boilerplate, lỗi cấu hình và thời gian review.
11. Version language và xây compatibility policy.
12. Mở rộng vocabulary khi có nhu cầu được xác nhận.

Đừng thiết kế một DSL lớn chỉ từ vài ví dụ lý tưởng. Hãy thu thập các trường hợp thật, bao gồm trường hợp lỗi, ngoại lệ và xung đột để biết ngôn ngữ cần biểu đạt điều gì.

## 20. Tiêu chí quyết định có nên tạo DSL

| Tiêu chí | Tạo DSL có thể phù hợp khi | Nên cân nhắc giải pháp đơn giản hơn khi |
|---|---|---|
| Tần suất | Quy tắc được viết/chỉnh sửa thường xuyên | Chỉ có vài cấu hình tĩnh |
| Tính lặp lại | Nhiều cấu trúc giống nhau | Mỗi trường hợp rất khác nhau |
| Vocabulary | Domain terms ổn định | Thuật ngữ còn tranh cãi |
| Người dùng | Có nhóm cần đọc/viết độc lập với code | Chỉ developer sử dụng |
| Validation | Có thể kiểm tra trước khi chạy | Không có semantics rõ để kiểm tra |
| Safety | Cần giới hạn khả năng | Cần toàn quyền của GPL |
| Reuse | Nhiều module/engine dùng chung | Chỉ một nơi sử dụng |
| Ownership | Có nhóm duy trì parser và engine | Không có người chịu trách nhiệm |
| Evolution | Có thể quản lý version và migration | Domain đổi liên tục, không có compatibility plan |

### Cách ước lượng giá trị

~~~text
Giá trị DSL =
  giảm lặp lại
  + giảm lỗi biểu đạt
  + tăng khả năng review/validation
  + tăng khả năng tái sử dụng
  - chi phí parser/engine/tooling
  - chi phí học và migration
  - rủi ro abstraction sai domain
~~~

Đây không phải công thức tài chính chính xác. Nó nhắc nhóm phải tính cả chi phí sở hữu dài hạn, không chỉ thời gian viết syntax ban đầu.

## 21. Ví dụ tổng hợp: một DSL rule cho pricing

Giả sử hệ thống cần áp dụng discount theo customer segment và khoảng thời gian.

~~~text
pricing-policy "holiday-2026" version 1 {
  applies-to product.category == "books"
  applies-to customer.segment in ["member", "premium"]

  valid-from "2026-12-01"
  valid-until "2027-01-05"

  discount percent 10
  priority 20
}
~~~

Một thiết kế có thể gồm:

- Parser tạo AST cho policy.
- Type checker xác nhận category, segment, date và percent có kiểu hợp lệ.
- Semantic validator kiểm tra valid-until sau valid-from, discount trong khoảng cho phép và policy name duy nhất.
- Resolver xác định product/category và customer segment thuộc domain model nào.
- Engine tìm các policy khớp, áp dụng precedence và tính kết quả.
- Audit ghi policy version và các rule đã ảnh hưởng tới giá.

Nếu hai policy cùng khớp, semantics cần quy định cộng dồn, chọn priority cao nhất hay dừng ở rule đầu tiên. Không nên để kết quả phụ thuộc thứ tự file được tải.

Ví dụ trên chỉ minh họa cấu trúc ngôn ngữ. Trong hệ thống thực, ngày giờ cần timezone rõ, tiền tệ cần currency và rounding policy, còn giá cuối phải được tính bằng thuật toán domain đã kiểm thử.

## 22. Những hiểu lầm thường gặp

**“DSL là một ngôn ngữ lập trình mới hoàn chỉnh.”** Không nhất thiết. DSL có thể chỉ là một tập biểu thức nhỏ hoặc API fluent.

**“DSL luôn khai báo.”** Không đúng. DSL có thể mô tả trình tự và action.

**“File YAML là DSL.”** Không tự động. YAML chỉ là serialization syntax; semantics của nội dung mới quyết định nó có tạo thành DSL hay không.

**“DSL thay thế ngôn ngữ đa mục đích.”** Không đúng. DSL thường được triển khai bằng GPL và chỉ giải quyết phần việc thuộc domain.

**“Cú pháp ngắn nghĩa là dễ dùng.”** Không đúng. Syntax cần rõ nghĩa, có diagnostics và semantics ổn định.

**“DSL an toàn vì người dùng không viết code.”** Không đúng. Engine có thể vẫn cho phép capability nguy hiểm; cần giới hạn quyền và tài nguyên.

**“Có parser là đã có DSL hoàn chỉnh.”** Không đúng. Cần name resolution, type/semantic validation, execution model, tooling và versioning.

**“Thêm keyword không phá tương thích.”** Có thể phá semantics hoặc gây mơ hồ. Cần kiểm tra version và consumer.

## 23. Tự kiểm tra mức độ hiểu

1. DSL là gì và khác GPL ở phạm vi nào?
2. Vì sao DSL không nhất thiết là ngôn ngữ khai báo?
3. Phân biệt internal DSL và external DSL.
4. Cấu hình YAML khi nào trở thành một DSL?
5. DSL khác schema ở mục tiêu và cách thực thi ra sao?
6. Những tín hiệu nào cho thấy một domain phù hợp để có DSL?
7. Khi nào một API fluent phù hợp hơn external DSL?
8. Vì sao semantics quan trọng hơn cú pháp?
9. Một DSL production cần những thành phần nào ngoài parser?
10. Cần giới hạn capability và tài nguyên ra sao?
11. Vì sao thay đổi semantics có thể nguy hiểm hơn thay đổi syntax?
12. Những chi phí dài hạn nào cần tính trước khi tạo DSL?

DSL giải quyết tốt một miền có vocabulary ổn định, quy tắc lặp lại và nhu cầu biểu đạt chung giữa nhiều vai trò. Nó tạo ra giá trị khi giới hạn được khả năng, làm rõ semantics và cho phép engine kiểm tra hoặc thực thi mô tả một cách nhất quán. Hãy bắt đầu từ domain model và invariant, chọn internal hay external syntax theo người dùng, rồi đầu tư vào validation, tooling, security và versioning. Nếu miền chưa rõ hoặc lợi ích chưa vượt chi phí sở hữu, một API hay cấu hình đơn giản vẫn là lựa chọn hợp lý.
