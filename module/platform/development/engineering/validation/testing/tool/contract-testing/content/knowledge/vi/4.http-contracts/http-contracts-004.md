# JSON object, thuộc tính lồng nhau và trường bổ sung

Trong hệ thống Java/Spring, một HTTP API thường trả về JSON gồm nhiều object lồng nhau. Ví dụ, endpoint lấy đơn hàng cung cấp thông tin người mua, địa chỉ giao hàng, tổng tiền và các dòng sản phẩm. Một consumer có thể chỉ cần `order.id`, `shipping.address.city` và `total.currency`; consumer khác lại cần toàn bộ các dòng hàng. Khi provider thêm trường mới hoặc sắp xếp lại cấu trúc JSON, câu hỏi quan trọng của contract testing là: **consumer hiện có còn đọc và xử lý được dữ liệu mà nó phụ thuộc hay không?**

Bài học thuộc phần **Hợp đồng HTTP**, tập trung vào cách mô tả JSON object, đường dẫn thuộc tính lồng nhau và các trường bổ sung (*additional fields*) trong hợp đồng. Các ví dụ sử dụng Java/Spring cùng Pact, Pact Broker và Spring Cloud Contract, từ lúc viết kỳ vọng phía consumer, xác minh response của provider đến quản lý thay đổi trong CI/CD.

## 1. Một JSON response có những ranh giới hợp đồng nào?

Giả sử `orders-api` cung cấp endpoint `GET /orders/ord-42`:

```http
GET /orders/ord-42 HTTP/1.1
Accept: application/json
```

Response mẫu:

```json
{
  "id": "ord-42",
  "status": "CONFIRMED",
  "buyer": {
    "id": "cus-7",
    "displayName": "Lan"
  },
  "shipping": {
    "address": {
      "city": "Ha Noi",
      "postalCode": "100000"
    },
    "method": "STANDARD"
  },
  "total": {
    "amount": 199.50,
    "currency": "VND"
  },
  "lines": [
    {
      "sku": "SKU-1",
      "quantity": 2
    }
  ],
  "traceId": "tr-123"
}
```

Đây là một **JSON object gốc**, có các thuộc tính nhận giá trị vô hướng (`id`, `status`), object (`buyer`, `shipping`, `total`) và array (`lines`). Bên trong object `shipping` còn có object `address`. Một consumer có thể chỉ dùng một phần cấu trúc này.

Chẳng hạn, `checkout-service` cần trạng thái đơn hàng và loại tiền, còn `shipping-service` cần thành phố nhận hàng. Không nên mặc định cả hai consumer phụ thuộc vào trường `traceId` hoặc `buyer.displayName`. Một contract tốt mô tả **phần giao diện quan sát được và được sử dụng**, không sao chép vô điều kiện mọi trường trong response tại một thời điểm.

### Phân biệt cấu trúc JSON với vị trí trường

| JSON path | Loại giá trị trong ví dụ | Ý nghĩa đối với contract |
|---|---|---|
| `$.id` | String | Định danh đơn hàng |
| `$.status` | String | Trạng thái nghiệp vụ |
| `$.buyer` | Object | Nhóm thông tin người mua |
| `$.buyer.id` | String | Thuộc tính nằm trong object `buyer` |
| `$.shipping.address.city` | String | Thuộc tính lồng ba mức |
| `$.total.amount` | Number | Giá trị tiền |
| `$.total.currency` | String | Đơn vị tiền tệ |
| `$.lines` | Array | Danh sách dòng sản phẩm |
| `$.lines[0].sku` | String | SKU của phần tử đầu tiên |
| `$.traceId` | String | Metadata hỗ trợ truy vết |

Ký hiệu `$` là object gốc trong biểu thức JSONPath. `$.shipping.address.city` chỉ tới một vị trí cụ thể. Nếu provider chuyển `city` từ `shipping.address.city` thành `shipping.city`, tên trường `city` vẫn tồn tại nhưng **đường dẫn đã thay đổi**; consumer dùng đường dẫn cũ có thể hỏng.

## 2. Hợp đồng được mô tả từ nhu cầu của consumer

Với mô hình consumer-driven contract testing, `checkout-service` có thể chỉ phụ thuộc vào:

```json
{
  "id": "ord-42",
  "status": "CONFIRMED",
  "total": {
    "currency": "VND"
  }
}
```

Đây là một **mẫu kỳ vọng**, không nhất thiết là toàn bộ response mà provider phải trả về. Provider có thể trả thêm `buyer`, `shipping`, `lines` và `traceId`. Với cơ chế so khớp response thông thường của Pact, các key bổ sung ở phía provider được chấp nhận khi những key và giá trị mà pact mô tả vẫn khớp.

Cần phân biệt ba điều:

1. **Trường được contract yêu cầu:** phải hiện diện và thỏa mãn matcher hoặc giá trị đã khai báo.
2. **Trường không được contract đề cập:** thường không ảnh hưởng đến Pact provider verification của response; tuy vậy, logic hoặc bộ giải mã JSON của consumer vẫn có thể bị ảnh hưởng.
3. **Trường tùy chọn theo nghiệp vụ:** có thể xuất hiện hoặc vắng mặt theo một quy tắc cụ thể. Quy tắc này cần được kiểm tra bằng các tình huống thích hợp; không thể suy ra chỉ từ việc bỏ trường đó khỏi pact.

Một response mock chứa quá ít dữ liệu vẫn có thể giúp test client xác nhận các trường cần thiết; nhưng nó không tự chứng minh client chịu được mọi biến thể JSON ngoài thực tế. Khi khả năng chịu thêm field là yêu cầu quan trọng, cần kiểm tra trực tiếp cách client giải mã payload có trường bổ sung.

## 3. So khớp JSON object trong Pact JVM

Pact JVM cho phép consumer khai báo cấu trúc JSON response bằng `PactDslJsonBody`. Ví dụ sau dùng JUnit 5 và Pact consumer test để mô tả trường đơn giản lẫn object lồng nhau:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "orders-api")
class CheckoutOrderContractTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact confirmedOrder(PactDslWithProvider builder) {
        return builder
            .given("order ord-42 is confirmed")
            .uponReceiving("checkout retrieves a confirmed order")
                .method("GET")
                .path("/orders/ord-42")
                .headers("Accept", "application/json")
            .willRespondWith()
                .status(200)
                .headers("Content-Type", "application/json")
                .body(new PactDslJsonBody()
                    .stringType("id", "ord-42")
                    .stringValue("status", "CONFIRMED")
                    .object("total")
                        .decimalType("amount", 199.50)
                        .stringValue("currency", "VND")
                    .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "confirmedOrder")
    void canReadConfirmedOrder(MockServer server) {
        OrdersClient client = new OrdersClient(server.getUrl());

        OrderSummary summary = client.findSummary("ord-42");

        assertEquals("CONFIRMED", summary.status());
        assertEquals("VND", summary.currency());
    }
}
```

Đây là mã minh họa Pact JVM/JUnit 5; các import, dependency và lớp `OrdersClient`/`OrderSummary` phụ thuộc cấu trúc dự án thực tế. Ý nghĩa các thành phần:

- `@Pact(consumer = "checkout-service")` khai báo bên sử dụng API; `@PactTestFor(providerName = "orders-api")` xác định provider.
- `given(...)` đặt tên trạng thái dữ liệu mà provider phải chuẩn bị khi verify.
- `uponReceiving(...)` mô tả một interaction theo hành vi của consumer.
- `object("total") ... closeObject()` xác định rằng `total` là object và chứa các thuộc tính hợp đồng quan tâm.
- `stringType("id", "ord-42")` so khớp kiểu string và dùng `ord-42` làm giá trị ví dụ.
- `stringValue("status", "CONFIRMED")` kiểm tra đúng giá trị `CONFIRMED` của tình huống.
- `decimalType("amount", 199.50)` diễn đạt kỳ vọng kiểu số thập phân thay vì khóa vào đúng một giá trị tổng tiền.
- Consumer test trỏ client thật vào Pact mock server, nhờ đó kiểm tra request và cách client đọc response.

Một lưu ý: Java phân biệt kiểu số, còn JSON chỉ có loại giá trị `number`, không có kiểu Java `BigDecimal` hay `Double`. Việc dùng matcher số nên phản ánh chính xác yêu cầu ở ranh giới JSON; kiểm tra độ chính xác tài chính là vấn đề riêng của logic nghiệp vụ và cách biểu diễn tiền.

### 3.1. Khi cần object lồng nhiều cấp

Nếu consumer cần `shipping.address.city`, có thể mở rộng body:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .stringType("id", "ord-42")
    .object("shipping")
        .object("address")
            .stringType("city", "Ha Noi")
        .closeObject()
    .closeObject();
```

Contract diễn đạt rằng:

- Object gốc có trường `shipping` là object.
- Bên trong `shipping` có trường `address` là object.
- Bên trong `address` có trường `city` là string.

Nếu provider đổi `address` thành string, trả về `shipping: null`, bỏ `address` hoặc chuyển `city` sang vị trí khác, response không còn đáp ứng đường dẫn đã mô tả.

Nếu provider bổ sung `shipping.address.postalCode` hoặc `shipping.address.country`, những thuộc tính đó thường không làm Pact response matching thất bại khi contract chỉ khai báo `city`. Đây là cơ sở để provider phát triển API theo hướng bổ sung mà không buộc tất cả consumer cập nhật hợp đồng ngay.

## 4. Trường bổ sung được hiểu thế nào?

Một **additional field** là thuộc tính có mặt trong JSON thực tế nhưng không xuất hiện ở phần object tương ứng trong contract. Ví dụ contract quan tâm:

```json
{
  "id": "ord-42",
  "shipping": {
    "address": {
      "city": "Ha Noi"
    }
  }
}
```

Trong khi provider trả về:

```json
{
  "id": "ord-42",
  "shipping": {
    "address": {
      "city": "Ha Noi",
      "postalCode": "100000",
      "country": "VN"
    },
    "method": "STANDARD"
  },
  "updatedAt": "2026-01-15T09:30:00Z"
}
```

Các trường `postalCode`, `country`, `method` và `updatedAt` là bổ sung so với mẫu kỳ vọng. Theo cách so khớp response thông thường của Pact, provider có thể trả thêm các trường này miễn những phần hợp đồng đã khai báo vẫn khớp.

### 4.1. Response và request không có cùng giả định

Đừng áp dụng quy tắc “bỏ qua các trường không khai báo” cho mọi phía của HTTP contract. Trong Pact, việc so khớp response thường cho phép thêm key ngoài mẫu; so khớp **request** có thể chặt hơn, bởi request là dữ liệu do consumer gửi và provider được quyền phản ứng khác nhau khi có key/header không mong đợi. Cách matcher hoạt động cụ thể còn phụ thuộc phiên bản đặc tả Pact và loại body.

Vì vậy, khi consumer POST một object lên provider, hãy mô tả chính xác các trường mà client gửi, kể cả khi provider về sau chấp nhận thêm thuộc tính tùy chọn. Một thay đổi ở request body có thể làm thay đổi việc định tuyến hoặc xử lý nghiệp vụ của provider; không thể suy ra an toàn chỉ từ quy tắc khớp response.

### 4.2. “Có thể thêm field” không đồng nghĩa “mọi consumer đều an toàn”

Provider verification có thể đạt nhưng consumer thực tế vẫn gặp lỗi nếu bộ giải mã không chấp nhận trường lạ. Ví dụ một DTO Jackson được cấu hình với `FAIL_ON_UNKNOWN_PROPERTIES = true` có thể từ chối JSON có field bổ sung. Ngược lại, nhiều cấu hình Spring Boot/Jackson bỏ qua trường lạ; hành vi cụ thể phải được kiểm tra trong ứng dụng.

Có thể chọn làm DTO rõ ràng về khả năng mở rộng:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderSummaryDto(
    String id,
    String status,
    TotalDto total
) {}

public record TotalDto(
    BigDecimal amount,
    String currency
) {}
```

Annotation `@JsonIgnoreProperties(ignoreUnknown = true)` làm bộ giải mã Jackson bỏ qua thuộc tính chưa khai báo ở `OrderSummaryDto`. Nếu object lồng như `TotalDto` cũng có thể nhận trường bổ sung, cần đảm bảo cách cấu hình xử lý unknown property cũng áp dụng cho kiểu lồng đó.

Contract test nên kiểm tra các trường consumer dùng, còn unit/integration test của phần giải mã nên có ít nhất một payload chứa field lạ ở cấp gốc và trong object lồng nhau nếu đó là yêu cầu tương thích của client. Kết quả Pact verification không thay thế việc kiểm tra cấu hình bộ giải mã.

### 4.3. Bổ sung field có thể gây rủi ro ngoài khả năng tương thích

Một trường mới có thể làm lộ dữ liệu cá nhân, tăng kích thước response hoặc khiến consumer chọn nhầm thuộc tính. Vì vậy, “Pact không báo lỗi khi thêm field” chỉ nói về một lớp tương thích kỹ thuật. Đội provider vẫn phải xem xét quyền truy cập, dữ liệu nhạy cảm, kích thước payload và hợp đồng nghiệp vụ trước khi bổ sung.

## 5. Bắt buộc, thiếu, null và rỗng là bốn tình huống khác nhau

Khi làm việc với object lồng nhau, sự nhầm lẫn phổ biến là coi field không xuất hiện, field bằng `null`, chuỗi rỗng và object rỗng là một. Chúng khác nhau:

| Response | Ý nghĩa cú pháp | Rủi ro với consumer |
|---|---|---|
| `{}` | Không có thuộc tính | Truy cập field bắt buộc có thể lỗi |
| `{"shipping": null}` | Field hiện diện nhưng giá trị null | Consumer có thể gặp null dereference |
| `{"shipping": {}}` | Field là object rỗng | Có object nhưng thiếu thuộc tính con |
| `{"shipping": {"address": null}}` | `shipping` có object nhưng `address` null | Mất cấu trúc nested tại cấp `address` |
| `{"shipping": {"address": {"city": ""}}}` | `city` là chuỗi rỗng | Đúng kiểu nhưng có thể sai ý nghĩa |
| `{"shipping": {"address": {"city": "Ha Noi"}}}` | Đường dẫn đầy đủ và có giá trị | Đáp ứng nhiều kỳ vọng kiểu string |

Nếu một interaction yêu cầu `shipping.address.city` tồn tại và là string, những response thiếu object ở bất kỳ cấp nào đều không đáp ứng kỳ vọng đó. Nhưng matcher `stringType` chỉ đảm bảo kiểu string; nếu nghiệp vụ yêu cầu thành phố không rỗng, cần bổ sung quy tắc giá trị hoặc matcher định dạng phù hợp.

Không nên diễn đạt một field tùy chọn bằng cách đơn giản xóa nó khỏi tất cả hợp đồng nếu consumer có hành vi khác nhau khi field hiện diện và vắng mặt. Thay vào đó, tạo những interaction đại diện cho các nhánh:

- Đơn hàng có địa chỉ giao hàng.
- Đơn hàng nhận tại cửa hàng, không có địa chỉ giao hàng.
- Đơn hàng có địa chỉ nhưng mã bưu chính chưa được cung cấp.

Một số DSL có matcher cho giá trị nullable hoặc optional, nhưng cú pháp và ngữ nghĩa phải được chọn theo phiên bản công cụ. Với yêu cầu nghiệp vụ có hai đường xử lý khác nhau, hai interaction rõ ràng thường dễ hiểu và dễ debug hơn một mẫu quá chung.

## 6. Array chứa object: lưu ý về số phần tử và hình dạng từng item

Các dòng đơn hàng ở `lines` là **JSON array**, khác với object. Ví dụ:

```json
{
  "lines": [
    { "sku": "SKU-1", "quantity": 2 },
    { "sku": "SKU-2", "quantity": 1 }
  ]
}
```

Với Pact, cần phân biệt:

1. **Kiểu container:** `lines` phải là array, không phải object hoặc string.
2. **Kiểu item:** mỗi item được quan tâm là object có `sku` string và `quantity` number.
3. **Số phần tử:** consumer có cần đúng một item, ít nhất một item, có thể rỗng hay bất kỳ số lượng nào?
4. **Thứ tự:** consumer có phụ thuộc thứ tự các item không, chẳng hạn dòng đầu tiên là dòng ưu tiên?
5. **Trường bổ sung trong item:** provider có thể trả thêm `unitPrice` cho mỗi dòng nếu các key consumer cần vẫn khớp.

Nếu sử dụng ví dụ array có đúng một phần tử mà không cấu hình matcher cho độ dài, verifier có thể kiểm tra số lượng hoặc vị trí theo mẫu theo cách không phù hợp với danh sách thực. Pact DSL cung cấp các matcher dạng list, chẳng hạn `eachLike` và các biến thể có ràng buộc độ dài tối thiểu, để biểu đạt một mẫu item lặp lại. Cần lựa chọn dựa trên quy tắc thực tế, không phải chỉ vì test dễ viết.

Ví dụ yêu cầu nghiệp vụ:

| Nhu cầu consumer | Thiết kế matcher hợp lý |
|---|---|
| Danh sách có thể rỗng | Có interaction cho array rỗng; kiểm tra nhánh consumer xử lý rỗng |
| Danh sách ít nhất một dòng | Dùng matcher cho item và độ dài tối thiểu |
| Consumer chỉ dùng `sku`, `quantity` | Không buộc `unitPrice` và metadata khác vào mọi item |
| Thứ tự có ý nghĩa nghiệp vụ | Kiểm tra thứ tự hoặc quy tắc sắp xếp bằng test phù hợp |
| Consumer cần tổng số dòng chính xác | Kiểm tra kích thước khi đây là cam kết API thực sự |

Một điểm dễ bỏ sót: **cho phép thêm key trong object không có nghĩa tự động cho phép thêm item trong array**. Đây là hai chiều thay đổi khác nhau; matcher array phải thể hiện đúng kỳ vọng về số lượng phần tử.

## 7. Thay đổi nào tương thích và thay đổi nào phá vỡ hợp đồng?

Giả sử `shipping-service` sử dụng đường dẫn `shipping.address.city` và `checkout-service` sử dụng `total.amount`, `total.currency`.

| Thay đổi của provider | Tác động thường gặp | Lý do |
|---|---|---|
| Thêm `shipping.address.country` | Thường tương thích với consumer cũ | Đường dẫn mà consumer dùng vẫn còn |
| Thêm `updatedAt` ở cấp gốc | Thường tương thích với Pact response matching | Trường ngoài phạm vi kỳ vọng |
| Đổi `shipping.address.city` thành `shipping.city` | Breaking với consumer dùng đường dẫn cũ | Đường dẫn JSON thay đổi |
| Xóa `total.currency` | Breaking với consumer dùng field đó | Thiếu trường bắt buộc |
| Đổi `total.amount` từ number sang string | Breaking với consumer dùng kiểu number | Sai loại JSON |
| Đổi `shipping.address` thành `null` | Có thể breaking | Object cần thiết không còn |
| Thêm object `tax` | Thường tương thích | Bổ sung dữ liệu; cần xem xét client và quyền truy cập |
| Đổi `lines` từ array thành object | Breaking với consumer đọc list | Sai hình dạng container |
| Bổ sung phần tử mới vào `lines` | Tùy matcher và logic consumer | Phụ thuộc kích thước/thứ tự danh sách |
| Đổi `status` từ `CONFIRMED` sang `PAID` | Có thể breaking về nghiệp vụ | Dù vẫn là string, consumer có thể phân nhánh theo giá trị |

Không nên suy ra tương thích chỉ từ việc JSON vẫn hợp lệ. Contract testing kiểm tra **khả năng đáp ứng kỳ vọng của từng consumer**, gồm đường dẫn thuộc tính, kiểu dữ liệu, giá trị quan trọng và quy tắc số lượng.

### 7.1. Ví dụ refactor object lồng nhau an toàn hơn

Provider muốn chuyển từ:

```json
{
  "shipping": {
    "address": { "city": "Ha Noi" }
  }
}
```

sang:

```json
{
  "delivery": {
    "destination": { "city": "Ha Noi" }
  }
}
```

Nếu bỏ ngay `shipping.address.city`, consumer cũ có thể hỏng. Một lộ trình mở rộng trước rồi thu hẹp sau:

1. Provider tạm thời trả **cả** `shipping.address.city` và `delivery.destination.city`.
2. Consumer mới sử dụng đường dẫn mới; cập nhật Pact hoặc contract liên quan.
3. Provider verification chạy với pact của consumer cũ và mới.
4. Pact Broker lưu kết quả theo version, pipeline dùng `can-i-deploy` cho môi trường đích.
5. Chỉ xóa đường dẫn cũ khi không còn consumer version đang hoạt động phụ thuộc vào nó.

Cách này giúp chuyển đổi dần mà vẫn có bằng chứng về tác động. Nếu provider không thể trả cả hai dạng vì dữ liệu có ngữ nghĩa khác nhau, cân nhắc version endpoint hoặc một giai đoạn tương thích được thiết kế rõ ràng.

## 8. Spring Cloud Contract: JSON nested path và bodyMatchers

Trong Spring Cloud Contract (SCC), nhóm provider có thể mô tả response JSON bằng Groovy DSL, sinh test xác minh provider và phân phối stub cho consumer. Cấu trúc lồng nhau có thể biểu diễn bằng nested map:

```groovy
Contract.make {
    description "checkout retrieves a confirmed order"

    request {
        method GET()
        urlPath("/orders/ord-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "ord-42",
            status: "CONFIRMED",
            total: [
                amount: 199.50,
                currency: "VND"
            ],
            shipping: [
                address: [
                    city: "Ha Noi"
                ]
            ]
        )
        bodyMatchers {
            jsonPath('$.id', byType())
            jsonPath('$.total.amount', byType())
            jsonPath('$.shipping.address.city', byType())
        }
    }
}
```

Trong ví dụ:

- `body` cung cấp cấu trúc và giá trị mẫu của response.
- Nested map `shipping: [address: [city: ...]]` diễn đạt object lồng nhau.
- `bodyMatchers` dùng JSONPath để xác định các giá trị được khớp theo kiểu tại những đường dẫn cụ thể.
- `status OK()` và `contentType(applicationJson())` mô tả status code cùng media type.

Các plugin Maven/Gradle và test base class của Spring Cloud Contract phải được cấu hình phù hợp để sinh và chạy provider test. Stub artifact có thể được dùng qua Spring Cloud Contract Stub Runner trong test phía consumer.

### 8.1. Cẩn thận với trường bổ sung trong SCC

Pact có quy tắc so khớp response theo consumer với mức dung nạp key bổ sung thông thường. Với Spring Cloud Contract, kết quả khi provider trả thêm một trường phụ thuộc vào test được sinh, loại assertion, DSL matcher và cấu hình framework. **Không mặc định rằng mọi test SCC đều chấp nhận hoặc từ chối field bổ sung giống Pact.**

Muốn provider được phép mở rộng response mà không làm hỏng consumer, hãy lựa chọn matcher và cách kiểm tra JSON theo chính sách tương thích của API. Nếu consumer cần kiểm tra schema JSON đầy đủ, đó là cam kết mạnh hơn và có thể cố ý chặn thuộc tính bổ sung.

Nếu provider quản lý nhiều consumer, mỗi nhóm hợp đồng chỉ nên khóa các trường thực sự cần thiết cho consumer tương ứng. Stub artifact được sinh cần mang version nhất quán và được consumer sử dụng có kiểm soát để tránh giả định sai về response của provider đang chạy.

## 9. Pact Broker và bằng chứng khi thêm thuộc tính

Giả sử provider `orders-api` thêm `shipping.address.country`. Bước xác minh có giá trị không phải chỉ là xem thay đổi có compile hay không, mà là kiểm tra phiên bản provider mới với các pact liên quan.

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    participant D as Deploy pipeline
    C->>B: Publish pact + consumer version
    P->>B: Lấy pact cần verify
    P->>P: Chạy provider states và kiểm tra JSON
    P->>B: Publish verification + provider version
    D->>B: can-i-deploy cho môi trường đích
    B-->>D: Kết quả tương thích theo bằng chứng
```

Một quy trình đáng tin cậy gồm:

1. Consumer CI chạy Pact test với mã client thực tế rồi publish pact với consumer name, provider name, Git SHA/version build và branch.
2. Provider CI chọn các pact đang liên quan, gồm pact của consumer đang triển khai ở môi trường cần bảo vệ và pact mới cần xác minh.
3. Provider CI chạy verification trên provider build cụ thể, với provider state và fixture độc lập.
4. Kết quả verification được publish cùng provider version bất biến.
5. Trước triển khai, pipeline hỏi `can-i-deploy` bằng đúng participant, version và môi trường đích.
6. Sau triển khai thành công, ghi nhận deployment để Broker biết version nào đang chạy.

Ví dụ lệnh kiểm tra provider trước production:

```bash
pact-broker can-i-deploy \
  --pacticipant orders-api \
  --version "$GIT_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Nếu một consumer contract không còn khớp vì provider xóa `shipping.address.city`, kết quả verification có thể thất bại cho đúng cặp consumer-provider đó. Nếu provider chỉ thêm `country`, các pact không phụ thuộc vào field mới có thể tiếp tục đạt. Dù vậy, một test tích hợp hoặc test giải mã JSON ở phía consumer vẫn hữu ích để phát hiện cấu hình xử lý trường lạ, null và các quy tắc nghiệp vụ ngoài phạm vi pact.

`can-i-deploy` phụ thuộc vào bằng chứng đã được publish và dữ liệu deployment đúng. Nó không đảm bảo toàn bộ chức năng ứng dụng hoạt động; nó chỉ đánh giá tính tương thích theo các quan hệ mà Broker biết.

## 10. Cô lập dữ liệu để kiểm tra object lồng nhau

Một nested JSON contract dễ bị lỗi giả khi dữ liệu đầu vào thay đổi không kiểm soát. Ví dụ `shipping.address.city` không tồn tại vì fixture đơn hàng chưa có địa chỉ, chứ không phải provider cố ý đổi API.

Hãy thiết kế provider state đủ cụ thể:

```java
@State("order ord-42 has a shipping address")
void orderHasShippingAddress() {
    orderRepository.deleteAll();
    orderRepository.save(
        new OrderEntity(
            "ord-42",
            "CONFIRMED",
            new AddressEntity("Ha Noi", "100000")
        )
    );
}
```

Đây là minh họa cách seed dữ liệu; entity và repository phải tương thích với dự án cụ thể. Chỉ thực hiện thao tác dọn bảng trên database test cô lập. State handler cần xác định chính xác điều kiện mà interaction yêu cầu, chạy độc lập và có kết quả lặp lại.

Những điều cần giữ ổn định:

- **Object bắt buộc:** fixture phải tạo đủ các cấp, ví dụ `shipping`, `address` và `city`.
- **Giá trị động:** timestamp, UUID hoặc số tiền thay đổi nên có matcher phù hợp hoặc được cố định nếu nghiệp vụ yêu cầu giá trị chính xác.
- **Dữ liệu dùng chung:** tránh tương tác sau phụ thuộc vào dữ liệu do tương tác trước tạo.
- **Phụ thuộc bên ngoài:** dùng test double, môi trường riêng hoặc fixture đã kiểm soát khi provider lấy địa chỉ/tỷ giá từ dịch vụ khác.
- **Thông tin nhạy cảm:** dùng tên, địa chỉ và ID giả; không đưa dữ liệu người dùng thật vào pact, stub hoặc log.

Cũng cần kiểm tra các nhánh phản hồi như địa chỉ không tồn tại hoặc danh sách `lines` rỗng nếu consumer có xử lý riêng. Không nên cố dùng một fixture “đầy đủ mọi trường” để đại diện cho tất cả tình huống nghiệp vụ.

## 11. Lỗi thường gặp và cách tìm nguyên nhân

| Dấu hiệu | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| Pact báo thiếu `shipping.address.city` | Provider xóa hoặc đổi đường dẫn, hoặc fixture thiếu object | So sánh JSON thực tế, provider state và path trong pact |
| Test đạt dù provider thêm nhiều trường | Pact response thường cho phép key bổ sung | Xem consumer có dùng hoặc từ chối field lạ không |
| Consumer ném lỗi khi deserialize response mới | DTO/mapper không chấp nhận unknown field hoặc kiểu thay đổi | Kiểm tra cấu hình Jackson và test giải mã payload thực tế |
| `total.amount` trả về string thay vì number | Provider đổi serializer/schema | Khôi phục kiểu JSON hoặc chuyển đổi API theo version |
| `shipping.address` là `null` | State dữ liệu hoặc nghiệp vụ cho phép thiếu địa chỉ | Tách interaction theo nhánh nghiệp vụ; xác định field nào bắt buộc |
| `lines` có hai item nhưng pact chỉ mô tả một | Matcher array không phù hợp với số lượng thực tế | Chọn matcher array theo quy tắc độ dài và item |
| Provider verification thất bại không ổn định | Dữ liệu fixture, thời gian hoặc dịch vụ ngoài biến động | Cô lập dữ liệu và cố định điều kiện test |
| SCC generated test thất bại khi response thêm field | Assertion của test sinh ra quá chặt hoặc cấu hình khác kỳ vọng | Xem contract DSL, matcher và test được sinh |
| Broker cho kết quả thiếu bằng chứng | Pact, verification result hoặc deployment chưa publish đúng version | Kiểm tra participant name, Git SHA, selector và môi trường |

Không nên chữa mọi lỗi bằng cách bỏ matcher hoặc cho phép mọi kiểu JSON. Nếu consumer thật sự cần `total.currency` để tính tiền, việc xóa assertion có thể làm test xanh nhưng để lọt breaking change. Ngược lại, khóa mọi trường trong response có thể tạo kết nối không cần thiết giữa consumer và chi tiết triển khai provider.

## 12. Bài thực hành: đánh giá một thay đổi JSON

Cho contract của `shipping-service`:

```json
{
  "id": "ord-42",
  "shipping": {
    "address": {
      "city": "Ha Noi"
    }
  }
}
```

Giả sử consumer dùng `id` và `shipping.address.city` để tạo nhãn vận chuyển. Xem ba phiên bản response sau.

**Phiên bản A — thêm thuộc tính:**

```json
{
  "id": "ord-42",
  "shipping": {
    "address": {
      "city": "Ha Noi",
      "district": "Ba Dinh"
    }
  },
  "tracking": {
    "enabled": true
  }
}
```

Các đường dẫn consumer dùng vẫn có mặt và đúng kiểu. Với Pact response matching thông thường, những trường mới có thể được chấp nhận. Nên kiểm tra thêm client deserializer nếu consumer có chính sách từ chối trường không biết.

**Phiên bản B — chuyển cấp thuộc tính:**

```json
{
  "id": "ord-42",
  "shipping": {
    "city": "Ha Noi"
  }
}
```

`shipping.address.city` không còn tồn tại. Provider đã tạo breaking change đối với consumer sử dụng đường dẫn cũ, dù giá trị `Ha Noi` vẫn có mặt ở nơi khác.

**Phiên bản C — giữ tên nhưng đổi kiểu:**

```json
{
  "id": "ord-42",
  "shipping": {
    "address": {
      "city": {
        "name": "Ha Noi",
        "code": "HN"
      }
    }
  }
}
```

Đường dẫn `shipping.address.city` vẫn tồn tại nhưng giá trị trở thành object, không còn là string. Matcher string và client dùng kiểu `String` có thể thất bại.

Bài tập rút ra một cách kiểm tra cụ thể: **xác định đường dẫn, kiểu JSON và giá trị có ý nghĩa của các trường mà consumer phụ thuộc; sau đó xem phần nào đã thay đổi**. Một khóa còn tồn tại không đảm bảo hợp đồng còn tương thích nếu vị trí hoặc kiểu dữ liệu đã đổi.

## 13. Checklist thiết kế hợp đồng JSON có thể mở rộng

- [ ] Xác định đúng consumer và provider, cùng các endpoint hoặc message được tiêu thụ.
- [ ] Phân biệt rõ object, array, string, number, boolean và null trong JSON.
- [ ] Ghi đúng đường dẫn các trường lồng nhau mà consumer thực sự sử dụng.
- [ ] Dùng matcher kiểu hoặc định dạng khi consumer không phụ thuộc vào giá trị ví dụ.
- [ ] Dùng matcher giá trị chính xác cho trạng thái hoặc mã nghiệp vụ quan trọng.
- [ ] Không sao chép toàn bộ response schema vào Pact chỉ vì provider trả về đầy đủ các trường.
- [ ] Hiểu cách Pact so khớp **response** có trường bổ sung và không áp dụng máy móc cho **request**.
- [ ] Kiểm tra bộ giải mã Jackson/DTO với field bổ sung nếu yêu cầu chịu thay đổi là quan trọng.
- [ ] Tách kịch bản field vắng mặt, null, object rỗng và giá trị rỗng khi consumer xử lý khác nhau.
- [ ] Với array, xác định rõ kiểu phần tử, độ dài, thứ tự và có cho phép thêm item hay không.
- [ ] Với Spring Cloud Contract, dùng nested body và body matcher đúng mục tiêu; xem cấu hình assertion được sinh.
- [ ] Dùng provider state và fixture cô lập, có thể tái lập cho từng interaction.
- [ ] Publish pact và kết quả provider verification theo version bất biến, kiểm tra `can-i-deploy` trước khi triển khai.
- [ ] Thực hiện lộ trình mở rộng rồi thu hẹp khi cần đổi đường dẫn hoặc kiểu thuộc tính.
- [ ] Không để dữ liệu nhạy cảm lọt vào response mới hoặc fixture, dù việc thêm trường có thể tương thích về mặt matcher.

**JSON object, thuộc tính lồng nhau và trường bổ sung** là những điểm quyết định độ bền của hợp đồng HTTP. Một contract tốt chỉ ràng buộc consumer với các đường dẫn, kiểu và giá trị thật sự cần thiết; provider có không gian bổ sung thông tin mà không phá vỡ tích hợp. Pact giúp mô tả và verify các kỳ vọng từ phía consumer; Pact Broker gắn bằng chứng với phiên bản và triển khai; Spring Cloud Contract giúp provider tạo test và stub từ định nghĩa contract. Kết hợp quy tắc matcher đúng với test giải mã JSON và dữ liệu kiểm thử ổn định là cách phát hiện thay đổi phá vỡ API ngay trong CI/CD.

