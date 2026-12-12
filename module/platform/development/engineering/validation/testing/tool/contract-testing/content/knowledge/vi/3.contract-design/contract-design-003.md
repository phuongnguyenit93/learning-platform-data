# Phân biệt ví dụ cụ thể và quy tắc chấp nhận dữ liệu

Trong kiểm thử hợp đồng (contract testing), một response mẫu có thể trông giống hệt kết quả mà consumer mong đợi. Tuy nhiên, **giá trị dùng để minh họa một tương tác** và **quy tắc quyết định những giá trị nào được chấp nhận** là hai điều khác nhau. Nhầm lẫn chúng có thể tạo ra hợp đồng quá chặt, khiến một thay đổi tương thích bị báo lỗi; hoặc hợp đồng quá lỏng, bỏ lọt thay đổi gây hỏng tích hợp.

Bài học thuộc phần **Thiết kế hợp đồng**, đặt trong bối cảnh tự động hóa kiểm thử hợp đồng cho ứng dụng Java/Spring bằng **Pact, Pact Broker và Spring Cloud Contract**. Mục tiêu là đọc, viết và lựa chọn đúng các ví dụ (example) và quy tắc so khớp (matching rule), sau đó hiểu tác động của chúng đến consumer test, provider verification, stub, quản lý phiên bản và CI/CD.

## 1. Hai thành phần khác vai trò

Giả sử ứng dụng `checkout-web` gọi dịch vụ Spring Boot `order-service` để hiển thị đơn hàng đã thanh toán:

```http
GET /orders/42 HTTP/1.1
Accept: application/json
```

Provider trả:

```json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "currency": "VND",
  "amount": 125000
}
```

Trong tài liệu và trong một bài kiểm thử, JSON trên có thể đóng vai trò **ví dụ cụ thể**: một payload minh họa để consumer thử đọc dữ liệu hoặc để stub trả về khi gọi API. Nhưng nó chưa tự trả lời liệu provider có được trả `"ORD-83"` thay vì `"ORD-42"` hay `125001` thay vì `125000` hay không.

**Ví dụ cụ thể (concrete example)** là một giá trị hoặc một tương tác đại diện. Nó giúp tạo test data, mô phỏng provider, minh họa cách dùng và làm dữ liệu đầu vào cho kiểm thử.

**Quy tắc chấp nhận dữ liệu (matching rule/acceptance rule)** là điều kiện có thể đánh giá để kết luận dữ liệu thực tế có đáp ứng hợp đồng hay không. Ví dụ: trường `orderId` phải khớp mẫu `^ORD-[0-9]+$`, `amount` phải là số nguyên, `status` phải đúng bằng `PAID`.

Hai thành phần cùng xuất hiện trong một hợp đồng nhưng không đồng nghĩa:

| Thuộc tính | Ví dụ cụ thể | Quy tắc chấp nhận dữ liệu |
|---|---|---|
| Trả lời câu hỏi | “Một giá trị minh họa trông như thế nào?” | “Những giá trị nào được chấp nhận?” |
| Ví dụ | `"orderId": "ORD-42"` | `orderId` là chuỗi khớp `^ORD-[0-9]+$` |
| Vai trò trong consumer test | Tạo response để consumer xử lý | Quy định request nào được mock server chấp nhận hoặc dữ liệu nào cần được kiểm tra |
| Vai trò trong provider verification | Có thể dùng để tạo request gửi provider | Đối chiếu response thực tế của provider với điều kiện đã thỏa thuận |
| Rủi ro khi lạm dụng | Khóa cứng các giá trị tình cờ | Cho phép dữ liệu ngoài khả năng xử lý hoặc thu hẹp hợp đồng quá mức |

Trong nhiều công cụ, **nếu một vị trí không có matcher**, giá trị ví dụ ở vị trí đó sẽ được so khớp theo kiểu **chính xác** (exact matching). Vì vậy, “chỉ ghi một ví dụ” không có nghĩa là hệ thống tự hiểu giá trị đó được thay đổi tùy ý.

## 2. Ba cách diễn đạt kỳ vọng cho cùng một trường

Xét trường `orderId` với giá trị mẫu `ORD-42`:

1. **Khớp chính xác:** giá trị thực tế phải là `ORD-42`. `ORD-43` không đạt.
2. **Khớp kiểu dữ liệu:** giá trị thực tế phải là chuỗi JSON. `ORD-43` có thể đạt; số `43` không đạt. Quy tắc này chưa bảo đảm chuỗi có định dạng mã đơn hàng.
3. **Khớp mẫu:** giá trị thực tế phải là chuỗi có tiền tố `ORD-`, tiếp theo là một hoặc nhiều chữ số. `ORD-43` đạt; `ORDER-43` và `ORD-ABC` không đạt.

Quy tắc mạnh hay yếu phải xuất phát từ cách consumer sử dụng trường. Nếu consumer chỉ hiển thị `orderId` như một chuỗi, kiểm tra kiểu có thể đủ. Nếu consumer dùng mã để gọi một API khác và yêu cầu định dạng `ORD-<số>`, nên dùng matcher định dạng. Nếu consumer xử lý riêng một bản ghi cố định, phép so khớp chính xác có thể hợp lý.

### So sánh trên một tập giá trị

| Giá trị provider thực trả | Exact `ORD-42` | Chuỗi bất kỳ | Regex `^ORD-[0-9]+$` |
|---|---:|---:|---:|
| `"ORD-42"` | Đạt | Đạt | Đạt |
| `"ORD-83"` | Trượt | Đạt | Đạt |
| `"X-42"` | Trượt | Đạt | Trượt |
| `""` | Trượt | Có thể đạt với quy tắc chỉ kiểm tra kiểu chuỗi | Trượt |
| `42` | Trượt | Trượt | Trượt |
| `null` | Trượt | Trượt | Trượt |

Quy tắc kiểm tra kiểu chuỗi **không mặc nhiên** áp đặt giá trị khác rỗng, mã đúng định dạng hoặc giá trị có thật trong cơ sở dữ liệu. Mỗi yêu cầu phải được biểu đạt rõ bằng matcher phù hợp hoặc một kiểm thử khác.

## 3. Ví dụ Pact trên Java: giá trị mẫu nằm cạnh matcher

Pact cho phép consumer viết tương tác HTTP mà mình phụ thuộc vào. Mã dưới đây minh họa phần khai báo hợp đồng bằng Pact JVM DSL; một lớp kiểm thử JUnit thực tế cần thêm phần khởi tạo mock server và chạy mã client.

```java
@Pact(consumer = "checkout-web", provider = "order-service")
RequestResponsePact paidOrder(PactDslWithProvider builder) {
    PactDslJsonBody body = new PactDslJsonBody()
        .stringMatcher("orderId", "^ORD-[0-9]+$", "ORD-42")
        .stringValue("status", "PAID")
        .stringValue("currency", "VND")
        .integerType("amount", 125000L);

    return builder
        .given("order 42 is paid")
        .uponReceiving("a request for paid order 42")
        .path("/orders/42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(body)
        .toPact();
}
```

Mỗi dòng trong phần `body` có ý nghĩa khác nhau:

| Khai báo DSL | Giá trị mẫu | Điều kiện khi xác minh provider |
|---|---|---|
| `stringMatcher("orderId", "^ORD-[0-9]+$", "ORD-42")` | `ORD-42` | Chuỗi khớp biểu thức chính quy |
| `stringValue("status", "PAID")` | `PAID` | Giá trị chính xác `PAID` |
| `stringValue("currency", "VND")` | `VND` | Giá trị chính xác `VND` |
| `integerType("amount", 125000L)` | `125000` | Số nguyên theo quy tắc khớp kiểu |

Trong Pact, các giá trị mẫu giúp mock provider có một response cụ thể để trả cho consumer. Khi provider verification chạy, Pact sẽ so sánh response thực tế theo **matching rules** tương ứng; giá trị mẫu của `orderId` và `amount` không tự trở thành giá trị bắt buộc nếu đã có matcher linh hoạt. Ngược lại, `status` và `currency` dùng `stringValue` ở đây là các kỳ vọng chính xác.

### Vì sao vừa có ví dụ vừa có matcher?

Mock server không thể trả về một “kiểu chuỗi” trừu tượng cho HTTP client; nó phải đưa ra một chuỗi thật, chẳng hạn `ORD-42`. Provider thật có thể trả `ORD-83` và vẫn tuân thủ quy tắc `^ORD-[0-9]+$`. Tệp Pact lưu thông tin tương tác và các quy tắc so khớp để hai phía hiểu cách kiểm tra; ví dụ cần hợp lệ với quy tắc đã khai báo.

Nếu bỏ matcher ở `orderId` và chỉ dùng:

```java
.stringValue("orderId", "ORD-42")
```

thì sự thay đổi thành `ORD-83` có thể làm provider verification thất bại dù consumer xử lý được mọi mã đơn hàng hợp lệ. Đây là tình huống hợp đồng **quá chặt vì nhầm giá trị mẫu với yêu cầu nghiệp vụ**.

Ở chiều ngược lại, nếu thay `currency` bằng matcher chỉ yêu cầu chuỗi, provider có thể trả `USD` mà vẫn vượt qua contract test. Nếu màn hình của `checkout-web` chỉ hỗ trợ VND, quy tắc đó **quá lỏng**. Lựa chọn exact hay matcher phải dựa trên phụ thuộc thật của consumer.

## 4. Spring Cloud Contract: phân biệt dữ liệu cho stub và điều kiện xác minh

Spring Cloud Contract (SCC) thường định nghĩa tương tác bằng Groovy DSL hoặc YAML, rồi có thể **sinh test phía provider** và **sinh stub** cho consumer. Cùng một hợp đồng có thể cần giá trị mẫu ổn định để stub trả dữ liệu và cần matcher để test chấp nhận các response phù hợp từ provider.

Ví dụ Groovy DSL rút gọn cho response:

```groovy
Contract.make {
    request {
        method GET()
        url '/orders/42'
    }
    response {
        status OK()
        body(
            orderId: $(consumer('ORD-42'),
                       producer(regex('^ORD-[0-9]+$'))),
            status: 'PAID',
            currency: 'VND'
        )
    }
}
```

Với **response**, phía `consumer(...)` cung cấp giá trị mẫu mà stub có thể trả, còn `producer(regex(...))` biểu đạt điều kiện mà phần test sinh ra dùng để đánh giá response của provider. Dòng `orderId` vì vậy không yêu cầu provider luôn trả đúng `ORD-42`. Hai trường dùng literal `PAID` và `VND` trong ví dụ vẫn có ý nghĩa khớp chính xác.

Cần đọc hướng `consumer` / `producer` theo **vị trí của giá trị là request hay response** trong DSL. Ví dụ, khi mô tả **request**, giá trị phía consumer có thể quyết định cách stub nhận request, trong khi phía producer cung cấp giá trị dùng để gọi provider ở test được sinh. Đừng sao chép máy móc cách đặt matcher từ response sang request mà chưa xét hướng dữ liệu.

Giá trị ví dụ và quy tắc trong SCC phục vụ các mục đích kiểm thử khác nhau. **Stub trả được dữ liệu mẫu** chứng tỏ consumer có thể chạy với mô phỏng theo hợp đồng; nó chưa chứng minh provider thật đang đáp ứng hợp đồng. Điều đó chỉ được kiểm chứng khi test provider sinh từ hợp đồng được chạy thành công.

## 5. Quy tắc chấp nhận không chỉ có exact và regex

Một hợp đồng HTTP/JSON có thể chứa nhiều dạng điều kiện. Chọn dạng phù hợp với nhu cầu thực tế của consumer.

| Loại quy tắc | Ví dụ nhu cầu | Khi nên dùng | Điều chưa được bảo đảm |
|---|---|---|---|
| Exact value | `status = PAID` | Logic phụ thuộc đúng một giá trị, một enum case hoặc mã trạng thái cụ thể | Không xác minh các nhánh nghiệp vụ khác |
| Type matcher | `amount` là số nguyên | Consumer xử lý một loại dữ liệu, không phụ thuộc giá trị mẫu | Không bảo đảm `amount >= 0` |
| Regex matcher | `orderId` khớp `^ORD-[0-9]+$` | Consumer phụ thuộc định dạng mã | Không bảo đảm mã có tồn tại |
| Matcher cho collection | `items` là mảng phần tử đúng cấu trúc | Consumer lặp qua danh sách có độ dài biến thiên | Không bảo đảm tất cả ràng buộc nghiệp vụ của từng item |
| Rule về số lượng | Danh sách có ít nhất một phần tử | Consumer không xử lý được danh sách rỗng | Không bảo đảm phần tử nào là hợp lệ theo nghiệp vụ |
| Rule về thuộc tính | Trường bắt buộc có mặt, đúng kiểu | Consumer trực tiếp truy cập field | Không bảo đảm giá trị thuộc đúng người dùng |

Các matcher có cú pháp và khả năng khác nhau tùy phiên bản Pact/SCC. Ví dụ, một matcher `eachLike` của Pact thường mô tả cấu trúc phần tử lặp lại, thay vì khóa cứng toàn bộ mảng theo một snapshot; số phần tử tối thiểu và các ràng buộc khác cần được cấu hình khi consumer có yêu cầu cụ thể.

### Danh sách: một ví dụ không có nghĩa luôn có một phần tử

Giả sử stub trả:

```json
{
  "items": [
    { "sku": "SKU-1", "quantity": 2 }
  ]
}
```

Nếu consumer chỉ cần một mảng, trong đó mọi phần tử có `sku` dạng chuỗi và `quantity` là số nguyên, thì hợp đồng nên cho phép các danh sách khác nhau đáp ứng cùng quy tắc. Chụp nguyên JSON trên làm kỳ vọng exact sẽ vô tình giới hạn danh sách vào đúng một phần tử `SKU-1` có số lượng bằng 2.

Nhưng khi consumer cần hiển thị ít nhất một sản phẩm để hoàn tất bước thanh toán, matcher cũng phải diễn tả ràng buộc **ít nhất một phần tử**. Nếu consumer phải chấp nhận giỏ hàng rỗng thì cần bảo đảm kiểm thử bao phủ trường hợp đó, thay vì để một mẫu có một phần tử khiến nhóm tưởng đã kiểm tra.

### Trường thiếu, `null`, chuỗi rỗng và trường mới

Bốn trường hợp sau không tương đương:

- Trường `customerName` **không xuất hiện** trong object.
- Trường có mặt với giá trị `null`.
- Trường có mặt với giá trị chuỗi rỗng `""`.
- Trường có mặt với giá trị chuỗi không rỗng, ví dụ `"Lan"`.

Nếu mã Java truy cập `getCustomerName().trim()`, hai trường hợp đầu có thể gây lỗi. Một matcher chỉ kiểm tra chuỗi chưa chắc đã buộc giá trị khác rỗng; khi consumer thực sự cần dữ liệu không rỗng, hãy chọn matcher hoặc bài test thể hiện yêu cầu đó.

Thêm trường response thường có thể tương thích với consumer bỏ qua trường lạ, nhưng cần xét cách JSON deserializer được cấu hình. Nếu client cấu hình từ chối thuộc tính chưa biết hoặc schema có chính sách đóng, trường mới cũng có thể gây lỗi. **Không suy luận tính tương thích chỉ từ số lượng trường trong ví dụ.**

## 6. Phân biệt kỳ vọng với dữ liệu ngẫu nhiên của môi trường kiểm thử

`ORD-42` trong ví dụ có thể là mã đơn được tạo cố định cho một lần chạy, không phải mã mà mọi provider ở mọi môi trường phải trả. Điều đáng giữ ổn định có thể là:

- Request gửi đúng `GET /orders/42` cho kịch bản đang kiểm thử.
- Provider đang ở trạng thái “order 42 is paid”.
- Response có HTTP status 200 và `status = PAID`.
- `orderId` có định dạng hợp lệ và có thể được consumer xử lý.

Tuy nhiên, nếu response phải tương ứng **đúng bản ghi đã được request**, chỉ matcher `^ORD-[0-9]+$` là chưa đủ: provider trả `ORD-99` cho `/orders/42` vẫn có thể vượt qua matcher. Khi tính đồng nhất giữa request và response là yêu cầu của consumer, cần dùng giá trị gắn với fixture, matcher có ràng buộc phù hợp, giá trị được sinh từ provider state hoặc một kiểm thử bổ sung đối chiếu quan hệ này.

Tình huống này cho thấy quy tắc chấp nhận không chỉ là chọn “exact hay regex”, mà còn là **xác định chính xác điều kiện tương thích mà consumer phụ thuộc**.

### Provider state và cô lập dữ liệu

Trong Pact, `given("order 42 is paid")` mô tả trạng thái mà provider verification cần chuẩn bị. Với Spring Boot, state handler có thể tạo bản ghi thử qua repository hoặc fixture. Để ví dụ có ý nghĩa và kiểm thử không chập chờn:

1. Tạo trạng thái cần thiết trước từng interaction, tránh dựa vào dữ liệu có sẵn của môi trường dùng chung.
2. Cố định hoặc cấp phát ID phù hợp với kịch bản; nếu ID được sinh động, dùng cơ chế truyền giá trị từ provider state hoặc thiết kế request phù hợp.
3. Cô lập hoặc dọn dẹp bản ghi sau tương tác; kiểm tra kỹ ranh giới transaction khi request được xử lý ở thread hoặc tiến trình khác.
4. Giữ provider state ở mức trạng thái nghiệp vụ, không buộc consumer phải biết cấu trúc bảng hay chi tiết nội bộ của provider.

Matcher linh hoạt giúp hợp đồng tránh khóa vào dữ liệu tình cờ, nhưng **không thay thế** việc thiết lập dữ liệu kiểm thử xác định và có thể lặp lại.

## 7. Request và response có hướng kiểm tra khác nhau

Một hợp đồng HTTP bao gồm cả chiều **consumer → provider** và chiều **provider → consumer**. Quy tắc chấp nhận ở từng phía phục vụ câu hỏi khác nhau:

| Hướng | Điều cần thể hiện | Ví dụ |
|---|---|---|
| Request từ consumer | Consumer thực sự gửi method, path, header, body nào; nếu có matcher, những request nào mock server chấp nhận | `POST /orders` với JSON gồm `customerId` và `items` |
| Response từ provider | Provider thực tế trả status, header, body như thế nào và quy tắc nào được dùng để xét hợp lệ | `201 Created`; `orderId` khớp mẫu |

Trong consumer test Pact, mock server kiểm tra request do mã consumer gửi và trả lại response ví dụ. Ở provider verification, công cụ dùng request đã mô tả để gọi provider thật, sau đó xác minh response theo hợp đồng. Vì vậy, matcher quá rộng ở **request** có thể che giấu việc client gửi sai định dạng; matcher quá rộng ở **response** có thể che giấu việc provider trả dữ liệu consumer không hiểu.

Một ví dụ về `Content-Type: application/json` thường là kỳ vọng liên quan trực tiếp đến cách client giải mã response. Đừng tự động bỏ qua header, status hay đường dẫn chỉ vì body đã có matcher. Ngược lại, đừng áp đặt một header hoặc trường không liên quan mà consumer không thực sự phụ thuộc.

## 8. Thiết kế matcher theo phụ thuộc của consumer

Giả sử provider thay đổi từng phần của response ở mục 1:

| Thay đổi từ provider | Hợp đồng ví dụ quá chặt | Hợp đồng dựa trên nhu cầu consumer |
|---|---|---|
| `orderId: "ORD-42"` → `"ORD-43"` | Trượt nếu so exact | Đạt nếu consumer chấp nhận mọi ID đúng định dạng |
| `amount: 125000` → `130000` | Trượt nếu so exact | Đạt nếu consumer chỉ cần số nguyên |
| `status: "PAID"` → `"CANCELLED"` | Trượt | Cũng trượt nếu màn hình chỉ xử lý đơn đã thanh toán |
| `currency: "VND"` → `"USD"` | Trượt | Cũng trượt nếu consumer chỉ hỗ trợ VND |
| `amount: 125000` → `"125000"` | Có thể trượt | Trượt khi consumer yêu cầu kiểu số |
| Bổ sung `discountCode` | Có thể trượt với snapshot so nguyên body | Thường đạt nếu consumer bỏ qua trường mới |

Không có quy tắc “luôn dùng type matcher” hoặc “luôn dùng exact”. Hãy trả lời lần lượt:

1. Consumer có thật sự cần giá trị chính xác hay chỉ cần biết loại dữ liệu?
2. Consumer có giả định định dạng, giá trị rỗng, ngưỡng tối thiểu/tối đa hoặc mối quan hệ giữa các trường không?
3. Nếu provider trả một giá trị khác nhưng vẫn thỏa matcher, consumer có xử lý đúng không?
4. Nếu provider trả đúng giá trị mẫu nhưng sai ngữ cảnh nghiệp vụ, có kiểm thử nào phát hiện không?
5. Khi thêm một trường hoặc tăng số phần tử của mảng, hợp đồng và mã consumer có cho phép không?

Chỉ thêm matcher khi có lý do rõ ràng; đồng thời đừng dùng giá trị mẫu để che giấu một quy tắc cần thiết.

## 9. Những lỗi thường gặp khi kiểm thử bằng stub

**Lỗi 1: Consumer test phụ thuộc vào đúng response mẫu.** Mock provider luôn trả `ORD-42`, nên một đoạn mã consumer vô tình viết `if (orderId.equals("ORD-42"))` vẫn vượt qua test. Dù hợp đồng cho phép `ORD-43`, mã consumer chưa chắc đã tổng quát. Cần thiết kế kiểm thử client với nhiều giá trị thích hợp hoặc kiểm tra hành vi xử lý giá trị biến thiên ngoài test tạo Pact.

**Lỗi 2: Định nghĩa matcher rộng hơn khả năng consumer.** Nếu consumer chỉ nhận mã tiền tệ VND, việc dùng `stringType("currency", "VND")` khiến provider trả chuỗi bất kỳ vẫn có thể vượt qua verification. Contract test xanh nhưng UI có thể hiển thị sai giá.

**Lỗi 3: Kiểm tra định dạng nhưng tưởng đã kiểm tra ngữ nghĩa.** Regex `^ORD-[0-9]+$` chỉ nói về hình thức của mã, không xác nhận đơn hàng tồn tại, thuộc đúng người dùng hay khớp với URL. Các điều kiện đó cần provider state, logic ứng dụng và kiểm thử phù hợp.

**Lỗi 4: Chỉ nhìn JSON mẫu khi review hợp đồng.** Hai tệp Pact có body ví dụ giống nhau nhưng matching rules khác nhau có thể chấp nhận những response rất khác nhau. Review phải đọc cả ví dụ, matcher, method/path, status, header và provider state.

**Lỗi 5: Coi stub là bằng chứng provider đã đúng.** Stub SCC hoặc mock provider Pact dùng dữ liệu mẫu và quy tắc để hỗ trợ consumer test. Provider verification mới kiểm tra việc triển khai provider thật có đáp ứng hợp đồng không.

## 10. Tác động đến versioning, Pact Broker và CI/CD

Hợp đồng là tài sản có phiên bản; thay matcher cũng là thay **tập dữ liệu được chấp nhận** ngay cả khi JSON ví dụ không đổi.

Ví dụ, phiên bản 1 chấp nhận `orderId` theo regex `^ORD-[0-9]+$`. Phiên bản 2 đổi thành exact `ORD-42`. Dù response mẫu vẫn là `ORD-42`, phiên bản 2 đã thu hẹp hợp đồng và có thể báo không tương thích với provider trả các mã khác. Ngược lại, đổi từ exact sang `stringType` có thể mở rộng tập chấp nhận đến mức bỏ lọt mã sai.

Với Pact và Pact Broker, luồng cơ bản là:

1. Consumer chạy test và xuất bản Pact với **phiên bản consumer xác định**, chẳng hạn commit hoặc build version.
2. Provider lấy các hợp đồng liên quan, chuẩn bị provider state và chạy provider verification.
3. Provider publish kết quả verification với **phiên bản provider xác định**.
4. Pipeline xem xét kết quả tương thích của các phiên bản dự kiến triển khai (ví dụ qua `can-i-deploy` với cấu hình Broker phù hợp).

Với Spring Cloud Contract, thay đổi matcher ảnh hưởng cả test provider được sinh và stub cung cấp cho consumer. Pipeline nên sinh/chạy test provider và phân phối đúng phiên bản stub theo quy ước của dự án. Một build consumer chỉ vượt qua stub cũ không đủ chứng minh tương thích với provider mới.

Khi review pull request đổi hợp đồng, không chỉ xem dòng JSON nào thay đổi: cần xem **tập giá trị mà matcher mới chấp nhận hoặc loại bỏ**, ảnh hưởng đến consumer hiện tại và phiên bản thực tế được kiểm tra trong CI/CD.

## 11. Bài tập suy luận từ hợp đồng

Consumer `receipt-web` nhận response:

```json
{
  "receiptId": "RC-9001",
  "state": "ISSUED",
  "total": 42000,
  "customerEmail": "lan@example.com"
}
```

Yêu cầu nghiệp vụ: màn hình chỉ hiển thị hóa đơn đã phát hành, cần `receiptId` có dạng `RC-` cộng số, `total` là số nguyên không âm, `customerEmail` để hiển thị cho người dùng (không gửi email), và consumer không phụ thuộc giá trị cố định của các trường biến thiên.

Hãy xác định loại quy tắc thích hợp cho từng trường trước khi xem gợi ý:

| Trường | Quy tắc gợi ý | Lý do |
|---|---|---|
| `receiptId` | Regex `^RC-[0-9]+$` | Cần định dạng, không cần chính xác `RC-9001` |
| `state` | Exact `ISSUED` | Màn hình đang xử lý riêng hóa đơn đã phát hành |
| `total` | Kiểu số nguyên và quy tắc không âm | Chỉ type matcher không đủ loại trừ số âm |
| `customerEmail` | Chuỗi; thêm ràng buộc không rỗng hoặc định dạng nếu UI phụ thuộc | Không khóa vào `lan@example.com`; tránh định nghĩa thừa nếu chỉ hiển thị |

Phần `total >= 0` có thể cần một matcher hỗ trợ giới hạn hoặc một kiểm thử bổ sung tùy công cụ và phiên bản đang dùng. `customerEmail` khớp một regex chưa chắc là địa chỉ email tồn tại hay có thể nhận thư. Ví dụ hợp lệ là dữ liệu cho test; quy tắc phù hợp phải xuất phát từ khả năng sử dụng của consumer.

### Câu hỏi tự kiểm tra

1. Pact mock server trả `ORD-42`, provider trả `ORD-77`, matcher là `^ORD-[0-9]+$`. Provider verification phải xét theo giá trị mẫu hay matcher? **Theo matcher**; mã mới có thể đạt.
2. Provider trả `amount = -5`, hợp đồng chỉ khai báo `integerType`. Có chắc fail không? **Không**; số âm vẫn là số nguyên và cần ràng buộc bổ sung.
3. Nếu yêu cầu mã `orderId` trong body phải khớp đúng đơn được yêu cầu trên URL, regex một mình đã đủ chưa? **Chưa**; regex không kiểm tra quan hệ giữa hai vị trí.
4. Thay một ví dụ trong stub mà giữ nguyên matcher có luôn làm đổi tiêu chí provider verification? **Không nhất thiết**; giá trị mẫu có thể đổi mà quy tắc chấp nhận vẫn như cũ, nhưng cần xem các phần exact và request mà thay đổi đó ảnh hưởng.

## 12. Checklist trước khi chốt hợp đồng

- [ ] Mỗi trường đã được phân loại rõ: **exact value**, **type**, **regex**, **collection** hay một ràng buộc khác.
- [ ] Ví dụ mẫu là giá trị hợp lệ theo matcher; consumer test không phụ thuộc vào giá trị ngẫu nhiên.
- [ ] Những phụ thuộc thật của consumer như status, currency, định dạng ID, nullability và số phần tử tối thiểu được thể hiện.
- [ ] Quy tắc không quá chặt đến mức khóa vào dữ liệu tình cờ của test, và không quá lỏng đến mức chấp nhận dữ liệu client không xử lý được.
- [ ] Đã phân biệt matcher request và matcher response, cũng như giá trị stub với điều kiện provider verification.
- [ ] Provider state chuẩn bị dữ liệu độc lập, xác định và có cách cô lập/dọn dẹp.
- [ ] Phiên bản hợp đồng, stub và kết quả xác minh gắn đúng phiên bản consumer/provider trong pipeline.

**Ghi nhớ:** Ví dụ nói “hãy dùng dữ liệu này để minh họa hoặc mô phỏng”; quy tắc chấp nhận nói “mọi dữ liệu đáp ứng điều kiện này đều được coi là phù hợp”. Trong Pact và Spring Cloud Contract, thiết kế tốt cần cả hai: ví dụ giúp chạy test và tạo stub; matcher thể hiện ranh giới tương thích thực tế giữa consumer và provider. Khi hai phần được tách bạch, hợp đồng ít mong manh hơn, đồng thời phát hiện đúng các thay đổi có nguy cơ phá vỡ tích hợp.
