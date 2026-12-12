# Thiết kế tương tác theo tình huống độc lập

Trong kiểm thử hợp đồng (*contract testing*), một hợp đồng thường gồm nhiều **tương tác** giữa consumer và provider. Mỗi tương tác đại diện cho một tình huống có ý nghĩa đối với consumer: gửi yêu cầu gì, trong điều kiện nghiệp vụ nào và mong đợi phản hồi ra sao. Thiết kế các tương tác **độc lập** giúp test chạy ổn định khi đổi thứ tự, chạy lại hoặc xác minh trên một phiên bản provider khác.

Bài học thuộc phần **Thiết kế hợp đồng** của thực hành contract testing trong Java/Spring, với Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là cách chia tình huống, cô lập dữ liệu và mô tả kỳ vọng tại ranh giới tích hợp; các quy tắc này cũng giúp nhận diện thay đổi gây lỗi khi đưa contract test vào CI/CD.

## 1. Thế nào là một tương tác độc lập?

Với một HTTP API, có thể hình dung một tương tác như sau:

```text
GIVEN   Trạng thái provider cần thiết trước khi nhận request
WHEN    Consumer gửi một request cụ thể
THEN    Provider phải trả response mà consumer dựa vào
```

Trong Pact, ba phần tương ứng với `given` (provider state), `uponReceiving` (mô tả tương tác và request) và `willRespondWith` (response kỳ vọng). Đối với input không phụ thuộc dữ liệu lưu sẵn, chẳng hạn lỗi định dạng request, tương tác có thể không cần provider state riêng.

**Độc lập** nghĩa là mọi điều kiện cần cho một tương tác đều được xác định hoặc chuẩn bị riêng cho nó. Tương tác B không được giả định rằng tương tác A đã chạy trước, tạo dữ liệu, đăng nhập hay thay đổi trạng thái giúp B thành công. Khi xác minh provider, mỗi tình huống phải chạy được từ một trạng thái khởi tạo biết trước.

Độc lập không có nghĩa là phải khởi động một server riêng cho mỗi test, cũng không có nghĩa là không được dùng lại mã fixture. Nhiều tương tác có thể dùng chung ứng dụng test và hàm tạo dữ liệu, miễn là mỗi tương tác có thể tự khôi phục các điều kiện cần của mình và không phụ thuộc vào hiệu ứng phụ của tương tác khác.

### Vì sao phải tách tình huống?

- **Không phụ thuộc thứ tự:** test vẫn đúng dù framework đổi thứ tự xác minh hoặc chạy lại một tương tác sau lỗi.
- **Dễ chẩn đoán:** một thay đổi làm mất `404` cho khách hàng không tồn tại chỉ làm thất bại tình huống tương ứng, thay vì kéo theo cả chuỗi test.
- **Phản ánh đúng nhu cầu consumer:** consumer sử dụng các khả năng API riêng lẻ, không nhất thiết đi theo một chuỗi thao tác cố định.
- **Giảm test không ổn định:** dữ liệu của tình huống khác, kết quả ngẫu nhiên hoặc trạng thái môi trường không quyết định kết quả hiện tại.
- **Tăng giá trị cho CI/CD:** provider có thể xác minh hợp đồng của nhiều consumer và nhiều phiên bản mà không cần tái hiện một hành trình người dùng đầy đủ.

## 2. Ví dụ xuyên suốt: checkout tạo đơn hàng

Giả sử ứng dụng `checkout-app` (consumer) gọi `order-service` (provider) bằng API sau:

```http
POST /orders
Content-Type: application/json

{
  "customerId": "C-101",
  "items": [
    { "sku": "SKU-01", "quantity": 2 }
  ]
}
```

Quy ước nghiệp vụ của **API minh họa trong bài** là:

- Nếu khách hàng đang hoạt động và sản phẩm còn đủ hàng, provider trả `201 Created`, gồm `orderId` và `status: CREATED`.
- Nếu `customerId` không tồn tại, provider trả `404 Not Found` cùng `code: CUSTOMER_NOT_FOUND`.
- Nếu sản phẩm không đủ hàng, provider trả `409 Conflict` cùng `code: OUT_OF_STOCK`.
- Nếu `quantity` không hợp lệ, provider trả `400 Bad Request` cùng `code: INVALID_QUANTITY`.

Đây là các quyết định thiết kế của API ví dụ, không phải mã trạng thái bắt buộc của Pact hay Spring Cloud Contract. Khi làm trong dự án thật, hãy dùng đúng mã trạng thái và cấu trúc lỗi đã được hai phía thống nhất.

Từ quy ước đó, ta chia thành **bốn tương tác riêng**:

| Tình huống | Điều kiện ban đầu | Request phân biệt | Response mà consumer cần |
|---|---|---|---|
| Tạo đơn thành công | `C-101` đang hoạt động; `SKU-01` có tồn kho ít nhất 2 | `customerId=C-101`, `quantity=2` | `201`, `orderId` là chuỗi, `status=CREATED` |
| Khách hàng không tồn tại | Không có `C-404` | `customerId=C-404` | `404`, `code=CUSTOMER_NOT_FOUND` |
| Hết hàng | `C-101` hợp lệ; `SKU-01` tồn kho bằng 0 | `customerId=C-101`, `quantity=2` | `409`, `code=OUT_OF_STOCK` |
| Số lượng không hợp lệ | Không yêu cầu dữ liệu đặc biệt | `quantity=0` | `400`, `code=INVALID_QUANTITY` |

Mỗi hàng trong bảng có thể được chạy và xác minh riêng. Chẳng hạn tình huống hết hàng **không phải** bước tiếp theo của tình huống tạo đơn thành công; trạng thái hết hàng được chuẩn bị độc lập trước khi gửi request.

### Một tình huống nên chứa những gì?

Một bản mô tả tốt nên trả lời đủ năm câu hỏi:

1. **Ai tiêu thụ kết quả?** Ví dụ `checkout-app` cần nhận `orderId` để hiển thị trang xác nhận.
2. **Điều kiện nghiệp vụ là gì?** Khách hàng tồn tại, tài khoản có hiệu lực hoặc sản phẩm hết hàng.
3. **Request nào kích hoạt tình huống?** Method, path, header, path/query parameter và JSON body có liên quan.
4. **Phần response nào consumer dựa vào?** Mã HTTP, một số header, các trường và giá trị cần xử lý.
5. **Dữ liệu nào phải được chuẩn bị hoặc cô lập?** Bản ghi khách hàng, tồn kho, dữ liệu idempotency hoặc mock của hệ thống phụ thuộc.

Tên tình huống nên mô tả **hành vi quan sát được**, ví dụ `create order when customer does not exist`, thay vì `test 2` hay `step after creating customer`. Tên provider state nên mô tả **điều kiện**, ví dụ `customer C-404 does not exist`, chứ không hàm ý đã chạy bước test khác.

## 3. Biểu diễn từng tình huống bằng Pact

Pact cho consumer mô tả request và response mà nó dựa vào, tạo file Pact từ consumer test, rồi dùng file đó để xác minh provider. Tương tác của tình huống thành công có thể viết bằng Pact JVM trong Java như sau:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact createOrderSuccessfully(PactDslWithProvider pact) {
    String request = """
        {
          "customerId": "C-101",
          "items": [{"sku": "SKU-01", "quantity": 2}]
        }
        """;

    return pact
        .given("customer C-101 active and SKU-01 has stock")
        .uponReceiving("create order for active customer with stock")
            .method("POST")
            .path("/orders")
            .headers("Content-Type", "application/json")
            .body(request)
        .willRespondWith()
            .status(201)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringType("orderId", "O-501")
                .stringValue("status", "CREATED"))
        .toPact();
}
```

Trong ví dụ này:

- `given(...)` khai báo trạng thái phải chuẩn bị khi **provider verification** chạy. Tại consumer test, Pact mock server không thực thi nghiệp vụ tồn kho; nó phản hồi theo tương tác được khai báo.
- `uponReceiving(...)`, `method(...)`, `path(...)` và `body(...)` mô tả request mà consumer cần gửi.
- `willRespondWith(...)` xác định điều consumer mong nhận. `stringType("orderId", "O-501")` dùng `O-501` làm giá trị mẫu nhưng khi provider xác minh thì chấp nhận chuỗi khác; `stringValue("status", "CREATED")` yêu cầu đúng giá trị `CREATED`.

Consumer test cần **thật sự gọi HTTP client của ứng dụng** vào Pact mock server và kiểm tra kết quả mà mã consumer nhận được. Chỉ viết phương thức `@Pact` rồi tạo file JSON mà không gọi mã consumer sẽ không chứng minh rằng consumer gửi đúng request.

Tình huống khách hàng không tồn tại là **một tương tác khác**, với một trạng thái và kỳ vọng khác:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact customerNotFound(PactDslWithProvider pact) {
    String request = """
        {
          "customerId": "C-404",
          "items": [{"sku": "SKU-01", "quantity": 2}]
        }
        """;

    return pact
        .given("customer C-404 does not exist")
        .uponReceiving("create order for missing customer")
            .method("POST")
            .path("/orders")
            .headers("Content-Type", "application/json")
            .body(request)
        .willRespondWith()
            .status(404)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("code", "CUSTOMER_NOT_FOUND"))
        .toPact();
}
```

Hai đoạn mã là phần định nghĩa tương tác minh họa; một lớp test Pact JVM thực tế còn cần import, cấu hình JUnit 5, test gọi HTTP client, dependency Pact và cấu hình môi trường. Không cần chạy tương tác thành công trước tương tác lỗi. Các provider state tương ứng sẽ được chuẩn bị khi xác minh provider.

### Không ràng buộc quá mức vào dữ liệu mẫu

Hợp đồng nên chính xác ở những điểm consumer thật sự phụ thuộc, đồng thời linh hoạt với dữ liệu hợp lệ có thể thay đổi:

- Với `orderId` do provider sinh, thường kiểm tra **kiểu dữ liệu và cấu trúc cần dùng**, thay vì buộc mọi lần chạy trả đúng `O-501`.
- Với mã lỗi `CUSTOMER_NOT_FOUND`, consumer dùng mã này để quyết định thông báo; do đó nên giữ **giá trị chính xác**.
- Với `status: CREATED`, nếu consumer rẽ nhánh theo trạng thái, cũng cần kiểm tra giá trị tương ứng.
- Không đưa toàn bộ response nội bộ vào hợp đồng nếu consumer không đọc những trường đó. Tránh buộc provider giữ mã thời gian, request ID hay metadata không quan trọng đối với consumer.

Matcher không thể thay thế điều kiện nghiệp vụ: `orderId` là chuỗi không chứng minh đơn hàng đã được lưu đúng trong cơ sở dữ liệu. Contract testing kiểm tra ranh giới giao tiếp; kiểm thử miền nghiệp vụ và tích hợp dữ liệu đảm nhận phần còn lại.

## 4. Cô lập provider state cho từng tương tác

Khi xác minh Pact, provider thực nhận request và phải trả về response khớp hợp đồng. Vì vậy, trạng thái `given` cần được biến thành dữ liệu hoặc cấu hình có thật trong môi trường test của provider.

Ví dụ trong dự án Spring Boot, các handler có thể chuẩn bị dữ liệu như sau:

```java
// Phác thảo bên trong lớp provider verification test.
// contractFixture là helper thao tác trên kho dữ liệu test riêng.

@State("customer C-101 active and SKU-01 has stock")
void activeCustomerWithStock() {
    contractFixture.reset();
    contractFixture.insertActiveCustomer("C-101");
    contractFixture.setStock("SKU-01", 10);
}

@State("customer C-404 does not exist")
void missingCustomer() {
    contractFixture.reset();
    contractFixture.setStock("SKU-01", 10);
    // C-404 không được tồn tại trong dữ liệu của tình huống này.
}

@State("SKU-01 is out of stock for active customer C-101")
void itemOutOfStock() {
    contractFixture.reset();
    contractFixture.insertActiveCustomer("C-101");
    contractFixture.setStock("SKU-01", 0);
}
```

Các phương thức trên là mã phác thảo: `contractFixture` là helper do dự án tự cài đặt; đây không phải API có sẵn của Pact. Provider verification cần thêm cấu hình chỉ tới ứng dụng Spring đang chạy và nguồn Pact phù hợp. Để tình huống hết hàng được xác minh, định nghĩa Pact tương ứng cũng phải dùng **đúng tên state** `SKU-01 is out of stock for active customer C-101`.

Một thiết kế fixture đáng tin cậy cần bảo đảm:

1. **Mỗi state tự thiết lập đủ dữ liệu.** Không phụ thuộc khách hàng hoặc tồn kho do state khác đã tạo.
2. **Dữ liệu có giá trị dự đoán được.** Dùng ID riêng cho test, dữ liệu rõ ràng và thời gian cố định nếu kết quả phụ thuộc thời gian.
3. **Có cơ chế dọn và đặt lại trạng thái.** Khởi tạo database chuyên dụng, transaction phù hợp hoặc reset bộ dữ liệu trước mỗi tương tác; các lần chạy lặp không để lại tác dụng phụ.
4. **Không dùng tài nguyên chung không kiểm soát.** Test chạy song song cần database/schema/container tách biệt, hoặc khóa và dọn trạng thái đúng cách.
5. **Kiểm soát dịch vụ phụ thuộc.** Nếu `order-service` phải gọi cổng thanh toán hoặc kho hàng bên ngoài, dùng test double hoặc môi trường phụ thuộc được quản lý để response không dao động theo hệ thống thứ ba.

**Lưu ý về `@Transactional` trong Spring:** đánh dấu transaction trên phương thức test không mặc nhiên khiến request HTTP do provider verifier gửi đến server chạy trong cùng transaction. Nếu server xử lý ở luồng hoặc transaction khác, dữ liệu có thể không nhìn thấy hoặc thay đổi không được rollback như mong đợi. Hãy thiết kế setup/cleanup theo ranh giới dữ liệu thực tế của ứng dụng thay vì mặc định dựa vào rollback của test.

Một số tình huống như `quantity=0` chỉ cần request không hợp lệ và response `400`; nếu không cần dữ liệu nền thì không cần tạo provider state giả. Tuy vậy, vẫn phải kiểm soát các điều kiện khác ảnh hưởng response, chẳng hạn xác thực hoặc chính sách validation.

## 5. Tránh biến hợp đồng thành một chuỗi thao tác phụ thuộc

Một thiết kế kém độc lập thường mô tả hành trình sau như **một chuỗi bắt buộc**:

```text
Test A: POST /orders                  -> nhận orderId=O-501
Test B: GET  /orders/O-501            -> phụ thuộc A đã tạo đơn
Test C: DELETE /orders/O-501          -> phụ thuộc B và A
```

Nếu A thất bại, B và C thất bại theo dù API GET và DELETE có thể vẫn đúng. Khi runner thay đổi thứ tự hoặc chỉ chạy B, B thiếu dữ liệu. Đây là đặc trưng của một bài kiểm thử quy trình nhiều bước, phù hợp hơn với một số integration test hoặc end-to-end test, không phải cách tốt để tổ chức các tương tác hợp đồng độc lập.

Hãy thiết kế lại:

| Tương tác | Provider state được chuẩn bị riêng | Kỳ vọng |
|---|---|---|
| `POST /orders` | Khách hàng hợp lệ, hàng đủ | `201` với `orderId` |
| `GET /orders/O-501` | Đơn `O-501` đã tồn tại trong fixture | `200` với các trường đơn mà consumer sử dụng |
| `DELETE /orders/O-501` | Đơn `O-501` tồn tại và được phép xóa | Response theo hợp đồng xóa, ví dụ `204` |

Như vậy, `GET` không cần dựa vào `POST` trước đó; `DELETE` cũng không cần dựa vào `GET`. Việc tái sử dụng ID mẫu `O-501` không tạo ra phụ thuộc nếu mỗi state tự tạo bản ghi phù hợp.

Một tương tác độc lập có thể cần nhiều điều kiện nền, nhưng nên kiểm tra **một tình huống giao tiếp rõ ràng**. Đừng gom nhiều nhánh nghiệp vụ có response khác nhau vào cùng một test rồi sử dụng `if/else` dựa trên dữ liệu môi trường; điều đó khiến hợp đồng khó đọc và khó biết thay đổi nào đang gây lỗi.

## 6. Áp dụng cùng nguyên tắc với Spring Cloud Contract

Spring Cloud Contract thường dùng các định nghĩa hợp đồng để sinh test ở phía provider và sinh stub phục vụ consumer. Mỗi định nghĩa nên mô tả một request/response có thể kiểm tra riêng, giống nguyên tắc chia tình huống ở Pact.

Ví dụ một hợp đồng Groovy DSL cho tình huống khách hàng không tồn tại:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Create order when customer does not exist'

    request {
        method 'POST'
        url '/orders'
        headers {
            contentType(applicationJson())
        }
        body([
            customerId: 'C-404',
            items: [[sku: 'SKU-01', quantity: 2]]
        ])
    }

    response {
        status 404
        headers {
            contentType(applicationJson())
        }
        body([code: 'CUSTOMER_NOT_FOUND'])
    }
}
```

Trong dự án thật, có thể đặt các định nghĩa như `create-order-success.groovy`, `create-order-customer-missing.groovy` và `create-order-out-of-stock.groovy` thành những hợp đồng riêng. Tên tệp chỉ nhằm làm rõ ví dụ, không yêu cầu phải tạo thêm file trong bài thực hành này.

Khác với `@State` của Pact, định nghĩa Spring Cloud Contract ở trên không tự tạo khách hàng hoặc xóa khách hàng trong database. Provider vẫn cần setup/fixture phù hợp để test được sinh ra luôn thấy trạng thái ban đầu đã thỏa thuận. Một mô hình thường gặp là cấu hình lớp cơ sở cho generated tests, chuẩn bị dữ liệu trước mỗi test hoặc cô lập database test. Consumer sử dụng stub được sinh ra từ contract và nên chọn đúng phiên bản stub tương ứng với phiên bản provider mà nó muốn tương thích.

| Khía cạnh | Pact | Spring Cloud Contract |
|---|---|---|
| Nơi mô tả tình huống | Tương tác consumer-driven với `given`/request/response | Một định nghĩa contract DSL với request/response |
| Chuẩn bị dữ liệu provider | Handler `@State` hoặc cơ chế setup tương ứng | Setup của generated provider test, thường qua cấu hình/base class và fixture |
| Bên consumer kiểm tra gì? | HTTP client thực gửi request vào Pact mock server | Mã consumer giao tiếp với stub sinh từ hợp đồng |
| Bên provider kiểm tra gì? | Verification chạy tương tác Pact trên provider | Test sinh từ contract kiểm tra response của provider |
| Quản lý phiên bản | Pact và kết quả verification gắn phiên bản consumer/provider, có thể dùng Pact Broker | Phiên bản contract và artifact stub/test gắn với quy trình build và phát hành |

Cả hai cách đều thất bại nếu một test ngầm phụ thuộc vào dữ liệu do test trước để lại. Tính độc lập đến từ thiết kế tình huống và môi trường xác minh, không tự xuất hiện chỉ vì sử dụng công cụ contract testing.

## 7. Thiết kế các tình huống có giá trị nhưng không trùng lặp

Không phải mọi tổ hợp dữ liệu đều cần một tương tác riêng. Chọn tình huống theo **khả năng thay đổi hành vi mà consumer cần xử lý**:

- **Luồng thành công:** dữ liệu hợp lệ và response cần thiết để consumer tiếp tục nghiệp vụ.
- **Lỗi nghiệp vụ quan trọng:** không tìm thấy khách hàng, hết hàng, trùng yêu cầu hoặc trạng thái không cho phép thao tác, nếu consumer thực sự xử lý các mã lỗi này.
- **Giá trị biên làm thay đổi response:** số lượng bằng 0 so với lớn hơn 0, thiếu một field bắt buộc, header bắt buộc không được cung cấp.
- **Khả năng tương thích khi tiến hóa API:** field response thay đổi kiểu, field bị xóa, giá trị enum mới mà consumer chưa xử lý, hoặc header/mã HTTP thay đổi.

Ngược lại, tránh tạo hàng chục tương tác chỉ để thay `customerId` từ `C-101` sang `C-102` khi cả hai đều dẫn đến cùng một hành vi và consumer không có logic đặc biệt cho từng mã. Kiểm thử đầy đủ các tổ hợp tính toán, ràng buộc miền nghiệp vụ và hiệu năng nên nằm ở lớp test thích hợp khác.

### Tiêu chí nhận diện một tương tác thiếu độc lập

| Dấu hiệu | Rủi ro | Cách sửa |
|---|---|---|
| Tên chứa `after previous test`, `step 2` | Phụ thuộc vào thứ tự | Đổi thành điều kiện nghiệp vụ và tạo state riêng |
| Response lấy ID vừa tạo bởi test khác | Dữ liệu không có nếu chạy đơn lẻ | Seed bản ghi với ID xác định trước khi verify |
| Test chỉ chạy khi database đã có dữ liệu từ môi trường | Kết quả khác nhau theo máy/CI | Dùng fixture và cơ sở dữ liệu test cô lập |
| Dựa vào đồng hồ thực, số ngẫu nhiên hoặc external API | Khó lặp lại | Cố định nguồn thời gian, dùng matcher, mock phụ thuộc phù hợp |
| Một test kiểm tra nhiều kết quả không cùng bối cảnh | Lỗi khó khoanh vùng | Tách thành các tương tác theo response mà consumer xử lý |
| Assert mọi field response dù consumer không dùng | Thay đổi vô hại cũng làm hợp đồng vỡ | Giữ những bảo đảm consumer cần; dùng matcher có chủ đích |

## 8. Đưa tương tác độc lập vào CI/CD

Với Pact và Pact Broker, quy trình thường đi theo các bước:

1. **Consumer CI:** chạy từng consumer test qua Pact mock server; công bố Pact gắn với phiên bản hoặc commit của consumer.
2. **Provider CI:** lấy các Pact liên quan từ Broker, chuẩn bị provider state cho từng tương tác, chạy provider verification trên ứng dụng Spring và công bố kết quả theo phiên bản provider.
3. **Trước triển khai:** dùng dữ liệu tương thích phiên bản, chẳng hạn `can-i-deploy` của Pact Broker khi đã cấu hình phù hợp, để ngăn đưa lên môi trường một cặp phiên bản chưa được xác minh tương thích.

Với Spring Cloud Contract, provider CI thường chạy generated tests và xuất bản stub có phiên bản; consumer CI chọn stub tương ứng để chạy test giao tiếp. Trong cả hai quy trình, tình huống độc lập giúp provider chạy lại hoặc kiểm chứng chọn lọc mà không cần dựng toàn bộ hành trình nghiệp vụ.

Ví dụ: phiên bản mới của `order-service` đổi lỗi không tìm thấy khách hàng từ `404` sang `200` kèm `success: false`. Nếu `checkout-app` dựa vào mã `404`, tương tác `create order for missing customer` sẽ thất bại tại provider verification. Tình huống thành công vẫn có thể qua; nhóm biết chính xác sự thay đổi phá vỡ hợp đồng nằm ở đâu. Việc nhận diện sự không tương thích chỉ có ý nghĩa đối với các phiên bản thực sự đã được kiểm tra và ghi nhận, vì vậy thông tin phiên bản trên Broker hoặc artifact stub phải nhất quán với pipeline.

## 9. Quy trình tự thiết kế một tương tác mới

Khi thêm một tình huống contract testing cho Java/Spring, thực hiện lần lượt:

1. **Bắt đầu từ hành vi của consumer.** Xác định đường đi trong mã consumer sử dụng response, các field và giá trị mà nó thực sự cần.
2. **Viết tên tình huống dưới dạng điều kiện và kết quả.** Ví dụ: “Khi khách hàng không tồn tại, tạo đơn trả `404` cùng `CUSTOMER_NOT_FOUND`”.
3. **Chọn request tối thiểu nhưng đủ phân biệt tình huống.** Ghi rõ method, path, body và header có ý nghĩa.
4. **Xác định state độc lập.** Liệt kê những bản ghi hoặc mock cần có và cơ chế đặt lại trạng thái trước khi chạy.
5. **Khai báo response có chủ đích.** Giữ giá trị cố định khi consumer phụ thuộc vào nó, dùng matcher khi giá trị cụ thể được phép biến thiên.
6. **Kiểm tra khả năng chạy riêng về mặt thiết kế.** Tự hỏi: “Nếu chỉ chạy tương tác này trên database test mới, nó có đủ điều kiện để thành công không?”.
7. **Gắn tương tác với phiên bản và quy trình xác minh.** Consumer test phải kiểm tra client thực, provider test phải kiểm tra implementation thực, và CI phải ghi nhận đúng kết quả tương thích.

Một hợp đồng được thiết kế tốt mô tả **một cam kết giao tiếp có thể xác minh độc lập**. Khi từng tình huống tự chứa request, response và trạng thái cần thiết, Pact hoặc Spring Cloud Contract sẽ phát huy đúng vai trò: phát hiện sớm thay đổi phá vỡ tích hợp giữa consumer và provider trong quá trình phát triển, xác minh và triển khai riêng rẽ.
