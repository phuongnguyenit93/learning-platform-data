# Kết hợp hợp đồng với kiểm thử nghiệp vụ và kiểm thử hạ tầng

Trong hệ thống Java/Spring gồm nhiều dịch vụ, một API trả về HTTP 200 và đúng cấu trúc JSON vẫn có thể khiến nghiệp vụ sai: hệ thống bán quá số lượng tồn kho, tính sai tổng tiền hoặc thu phí hai lần. Ngược lại, quy tắc nghiệp vụ có thể đúng trong unit test nhưng ứng dụng thất bại khi kết nối PostgreSQL, Kafka hoặc một dịch vụ bên ngoài. **Kiểm thử hợp đồng (contract testing), kiểm thử nghiệp vụ và kiểm thử hạ tầng cần tạo thành các lớp bằng chứng bổ sung cho nhau**, thay vì cố dùng một loại test để chứng minh mọi thứ.

Bài học thuộc nhóm **chiến lược hợp đồng**: cách xác định ranh giới kiểm thử, phối hợp Pact, Pact Broker và Spring Cloud Contract với các bài test Java/Spring, cô lập dữ liệu, quản lý phiên bản và đưa bằng chứng tương thích vào CI/CD.

## 1. Ba câu hỏi cần trả lời trước khi viết test

Giả sử hệ thống thương mại điện tử có các thành phần:

- `order-service`: nhận yêu cầu đặt hàng, áp dụng quy tắc đặt hàng và lưu đơn vào PostgreSQL.
- `inventory-service`: cung cấp số lượng tồn và nhận yêu cầu giữ hàng.
- `payment-service`: tạo giao dịch thanh toán và trả trạng thái.
- Kafka: truyền sự kiện `order.created` đến các thành phần xử lý bất đồng bộ.

Luồng xử lý rút gọn:

```mermaid
flowchart LR
    Client[Client / API công khai] --> Order[order-service]
    Order -->|GET /api/stock/sku| Inventory[inventory-service]
    Order -->|POST /api/reservations| Inventory
    Order -->|POST /api/payments| Payment[payment-service]
    Order --> DB[(PostgreSQL)]
    Order -->|order.created| Kafka[(Kafka)]
    Kafka --> Notification[notification-service]
```

Với mỗi hành vi muốn kiểm tra, trước hết hãy hỏi:

1. **Các hệ thống có hiểu nhau không?** Đây là câu hỏi về *hợp đồng*: request, response, header, status, schema và message có đúng thỏa thuận giữa consumer và provider không?
2. **Hệ thống có đưa ra quyết định đúng không?** Đây là câu hỏi về *nghiệp vụ*: lượng hàng có đủ không, có tính đúng tiền không, có ghi nhận đúng trạng thái không, có ngăn thanh toán trùng không?
3. **Các thành phần có vận hành đúng khi được kết nối thật không?** Đây là câu hỏi về *hạ tầng/tích hợp*: transaction có commit không, truy vấn có chạy trên database thật không, message có truyền qua Kafka không, timeout và cấu hình kết nối có hợp lệ không?

Một hành trình đầu cuối (E2E) có thể kiểm chứng kết quả kinh doanh tổng thể khi những thành phần này cùng chạy. E2E nên được chọn cho các kịch bản trọng yếu, bởi thất bại ở đó thường khó chẩn đoán hơn test tập trung tại từng ranh giới.

| Lớp bằng chứng | Đối tượng chính | Câu khẳng định có thể rút ra | Điều chưa được chứng minh |
|---|---|---|---|
| **Contract test** | Tương tác consumer–provider hoặc producer–consumer | Hai bên tuân thủ những kỳ vọng giao tiếp đã ghi trong hợp đồng | Quy tắc nghiệp vụ tổng thể, mạng thật, database và broker hoạt động ổn định |
| **Business test** | Quy tắc, use case, chính sách, bất biến nghiệp vụ | Với đầu vào và trạng thái xác định, quyết định nghiệp vụ đúng | Provider bên ngoài thực sự hỗ trợ API; wiring, serialization và cấu hình sản xuất đúng |
| **Infrastructure/integration test** | Spring context, database, broker, HTTP adapter, transaction | Các thành phần thật trong phạm vi thử nghiệm kết nối và xử lý đúng | Mọi trường hợp nghiệp vụ, mọi consumer và hành trình toàn hệ thống đều đúng |
| **E2E/acceptance test** | Luồng từ điểm vào công khai tới kết quả quan sát được | Một hành trình nghiệp vụ quan trọng vận hành qua các lớp cần thiết | Tất cả trường hợp biên và mọi tổ hợp phiên bản đều đã được kiểm tra |

Đây là **các chiều kiểm chứng**, không phải các nhãn tuyệt đối loại trừ nhau. Một provider verification có thể khởi động Spring context và truy vấn database; nó đồng thời dùng cơ chế tích hợp, nhưng mục đích và assertion chính vẫn là tuân thủ hợp đồng.

## 2. Thiết kế hợp đồng tại đúng ranh giới

`order-service` là consumer của API tồn kho. Để quyết định có cho đặt đơn hay không, nó cần thông tin tối thiểu:

```http
GET /api/stock/SKU-42
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

Một hợp đồng có ích cần làm rõ:

- Request dùng `GET` và đường dẫn có tham số `sku`.
- Response thành công trả HTTP `200`, JSON có `sku` dạng chuỗi và `availableQuantity` dạng số nguyên phù hợp với dữ liệu consumer xử lý.
- Khi SKU không tồn tại, provider phải trả lỗi có cấu trúc mà consumer thực sự xử lý, ví dụ `404` với mã lỗi thống nhất.
- Các header cần thiết như `Content-Type`, `Accept`, hoặc header định danh/ủy quyền phải được khai báo nếu là một phần mà consumer phụ thuộc.
- Những trường không được consumer sử dụng không nên bị cố định vô cớ.

Nếu provider đổi `availableQuantity` thành `quantity` mà consumer chưa cập nhật, hợp đồng có thể phát hiện sự không tương thích. Nếu provider vẫn trả đúng schema nhưng báo tồn kho `5` trong khi database thực tế chỉ có `2`, hợp đồng này **không đủ** để kết luận nghiệp vụ tồn kho đúng.

### Pact: bằng chứng từ consumer và provider

Với **Pact**, consumer test chạy HTTP client của `order-service` đối diện mock provider và khai báo tương tác mong đợi. Tệp Pact được sinh ra chính là thỏa thuận có thể thực thi. Provider verification sau đó khởi động phiên bản `inventory-service` cần xác minh và gửi lại các request tương ứng, so sánh response theo quy tắc matching của hợp đồng.

Sơ đồ trách nhiệm:

```mermaid
flowchart TD
    C[Consumer test<br/>order-service + Pact mock] --> P[Pact contract theo version]
    P --> B[Pact Broker]
    B --> V[Provider verification<br/>inventory-service]
    V --> R[Verification result theo version]
    R --> B
    B --> G[can-i-deploy trước triển khai]
```

Những điểm thực hành quan trọng:

- Dùng **matcher** cho những giá trị biến đổi như mã SKU, ID hoặc số lượng, nhưng giữ ràng buộc kiểu và cấu trúc mà consumer thực sự cần. Không hard-code mọi giá trị động, cũng không nới lỏng đến mức sai schema vẫn qua.
- **Provider state** tạo điều kiện kiểm thử xác định, chẳng hạn “SKU-42 tồn tại với số lượng khả dụng 5” hoặc “SKU không tồn tại”. State là tiền điều kiện của tương tác, không phải thay thế cho các bài test bất biến nghiệp vụ.
- Kiểm thử cả nhánh thành công và các nhánh lỗi mà consumer xử lý: hết hàng, SKU không tồn tại, lỗi ứng dụng được chuẩn hóa, v.v.
- Công bố Pact kèm **consumer version** và công bố kết quả xác minh kèm **provider version**. Không sử dụng kết quả “xanh” của một phiên bản để suy diễn sang phiên bản khác.
- Khi kiểm tra khả năng triển khai, dùng dữ liệu môi trường và phiên bản đã khai báo trên Broker với `can-i-deploy`; kết quả này phản ánh **bằng chứng tương thích hợp đồng hiện có**, không bảo đảm mọi dependency hạ tầng đang khỏe.

### Spring Cloud Contract: hợp đồng, provider test và stub

Với **Spring Cloud Contract**, nhóm có thể định nghĩa hợp đồng HTTP ở phía provider bằng DSL rồi sinh provider test và stub artifact. Ví dụ minh họa cú pháp Groovy:

```groovy
Contract.make {
    description("Truy vấn tồn kho của một SKU đã tồn tại")
    request {
        method GET()
        urlPath('/api/stock/SKU-42')
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body([
            sku: 'SKU-42',
            availableQuantity: 5
        ])
    }
}
```

Khi build provider, các kiểm thử sinh từ hợp đồng giúp xác minh endpoint. Stub sinh từ cùng contract có thể được consumer dùng thông qua Stub Runner để kiểm tra logic adapter mà không cần khởi động `inventory-service`. Để tránh hợp đồng tự xác nhận chính nó, vẫn cần đối chiếu nội dung hợp đồng với nhu cầu của consumer và kiểm tra rằng consumer thật thực sự gọi đúng endpoint.

Ví dụ DSL trên rút gọn để tập trung vào ranh giới; dự án thực tế còn cần base test, fixture/provider state, matcher, phiên bản plugin và cấu hình sinh stub phù hợp.

**Điểm giao nhau giữa hai công cụ:** Pact thường tổ chức quy trình theo kỳ vọng consumer được công bố tới Broker; Spring Cloud Contract thường tổ chức quanh hợp đồng phía provider và stub versioned. Cả hai đều có thể là thành phần chiến lược kiểm thử đa lớp. Chọn cách tổ chức dựa trên quyền sở hữu API, cách các nhóm phát triển độc lập và cơ chế kiểm soát tương thích mong muốn.

## 3. Đặt quy tắc nghiệp vụ ở lớp kiểm thử nghiệp vụ

Giả sử yêu cầu đặt `3` sản phẩm, kho chỉ còn `2`. Quy tắc của hệ thống là: **không tạo thanh toán, không ghi đơn thành công khi thiếu hàng**. Một hợp đồng với `inventory-service` có thể xác nhận API trả về số lượng dạng số hợp lệ, nhưng không chứng minh `order-service` thực hiện quyết định từ chối chính xác.

Ở lớp nghiệp vụ, nên kiểm tra các bất biến mà không cần khởi động toàn bộ hệ thống:

- Số lượng đặt phải dương; không nhận số âm hoặc bằng không.
- Không tạo thanh toán khi lượng khả dụng nhỏ hơn lượng đặt.
- Tổng tiền do server tính từ giá hợp lệ; không tin trực tiếp số tiền client gửi.
- Cùng khóa idempotency của một yêu cầu không được tạo thanh toán trùng.
- Khi thanh toán thất bại, trạng thái đơn và hành động bù trừ giữ hàng phải tuân thủ quy tắc đã chọn.
- Chuyển trạng thái chỉ được diễn ra theo quy trình cho phép, ví dụ `PENDING → PAID` hoặc `PENDING → REJECTED`.

Ví dụ JUnit 5 + Mockito ở mức use case (các interface và kiểu được định nghĩa trong ứng dụng):

```java
@Test
void thieuHang_thiKhongKhoiTaoThanhToan() {
    // Given: quy tắc nghiệp vụ, không cần provider thật.
    when(inventoryPort.availableQuantity("SKU-42")).thenReturn(2);

    // When
    PlaceOrderResult result =
        orderUseCase.place(new PlaceOrderCommand("SKU-42", 3));

    // Then
    assertThat(result.status()).isEqualTo(REJECTED_OUT_OF_STOCK);
    verifyNoInteractions(paymentPort);
    verify(orderRepository, never()).save(any());
}
```

Ví dụ này giả định use case chỉ lưu đơn khi thành công. Nếu thiết kế lưu cả đơn bị từ chối để audit, assertion về repository phải thay theo quy tắc chính thức. Điều quan trọng là **assertion phản ánh chính sách nghiệp vụ**, không bị chi phối bởi cách mock API.

Một bài test khác nên kiểm chứng hành vi khi tồn kho đủ nhưng thanh toán bị từ chối: đơn không chuyển sang `PAID`; tác vụ giải phóng reservation được yêu cầu hoặc ghi nhận để retry tùy thiết kế. Với xử lý phân tán, cần nêu rõ cơ chế eventual consistency và cơ chế bù trừ, không giả định có một transaction duy nhất bao trùm database của nhiều dịch vụ.

### Khi nào business test cần stub từ contract?

Business test có thể dùng fake implementation của interface `InventoryPort` để kiểm tra thuần logic. Khi muốn xác minh adapter thực tế chuyển request/response đúng và use case xử lý kết quả HTTP như dự kiến, có thể khởi động consumer với Pact mock server hoặc Spring Cloud Contract stub.

Hai dạng test đưa ra bằng chứng khác nhau:

- **Business test với fake port:** quyết định đặt hàng dựa trên lượng tồn kho chính xác.
- **Consumer test với contract stub:** HTTP client chuyển đúng request, parse được response, map lỗi thành kết quả mà use case hiểu.
- **Business integration test với stub:** Spring wiring và luồng gọi port → adapter → use case hoạt động; vẫn chưa chứng minh provider thật chạy trong môi trường đích.

Không nên đặt toàn bộ tập hợp quy tắc nghiệp vụ lên các contract assertion. Nếu yêu cầu mới chỉ thay đổi cách tính giá, nhưng không đổi API, đó là lý do để tăng business test, chưa chắc cần sửa hợp đồng.

## 4. Dùng integration test để chứng minh adapter và hạ tầng thật

Kiểm thử hạ tầng ở đây tập trung vào **hành vi khi kết nối dependency thật trong phạm vi kiểm thử**: PostgreSQL, Kafka, HTTP server, cấu hình Spring, bộ mã hóa dữ liệu, transaction, retry và bảo mật kết nối.

### Database và transaction

Giả sử `order-service` phải lưu đơn, khoản thanh toán tham chiếu và bản ghi outbox trong cùng transaction. Các business test dùng repository giả không thể chứng minh:

- SQL và mapping JPA hoạt động với PostgreSQL thật.
- Ràng buộc unique trên `idempotency_key` ngăn trùng lặp ngay cả khi có yêu cầu đồng thời.
- Transaction rollback toàn bộ thay đổi khi có lỗi.
- Outbox và bản ghi đơn được commit nhất quán.
- Migration schema tương thích với entity và truy vấn ứng dụng.

Có thể dùng Testcontainers khởi tạo PostgreSQL riêng cho test, sau đó chạy `@SpringBootTest` hoặc test slice phù hợp. Ví dụ cấu hình cơ sở dữ liệu động với Spring và Testcontainers:

```java
@Testcontainers
@SpringBootTest
class OrderPersistenceIT {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void configureDb(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // Các test cần assert:
    // - đơn và outbox cùng được commit
    // - lỗi trong transaction làm rollback cả hai
    // - idempotency_key trùng bị chặn theo quy tắc thiết kế
}
```

Đây là khung cấu hình; cần có dependency Testcontainers, driver, migration và các test/assertion cụ thể mới thành một bài kiểm thử hoàn chỉnh. Cách kiểm tra hữu ích là query lại database sau hành động và xác minh trạng thái đã commit thực tế, thay vì chỉ assert repository mock nhận lệnh `save()`.

### Kafka và giao tiếp bất đồng bộ

Giả sử sau khi đơn hợp lệ được lưu, `order-service` phát:

```json
{
  "eventId": "evt-1001",
  "eventType": "order.created",
  "orderId": "ord-501",
  "amount": 120000,
  "currency": "VND"
}
```

Cần phân biệt ba câu hỏi:

1. **Message contract:** consumer (ví dụ `notification-service`) có nhận được trường `orderId`, `amount` và `currency` với kiểu dữ liệu được thỏa thuận không? Nếu producer đổi `orderId` thành `id`, compatibility test phải báo lỗi cho consumer hiện tại.
2. **Messaging integration:** producer thật có serialize đúng, publish lên topic đúng, broker có nhận, consumer có deserialize và xử lý được không? Có nên xác minh partition key, serializer và retry/DLQ không?
3. **Business behavior:** khi đơn được xác nhận thì có đúng một kết quả nghiệp vụ tương ứng, hoặc xử lý lặp một event theo semantics at-least-once mà không gửi thông báo/lập giao dịch trùng không?

Contract test cho message kiểm tra **định dạng và kỳ vọng giao tiếp**. Test với Kafka container kiểm tra **hành vi truyền và nhận trên broker thật**. Test nghiệp vụ và test tích hợp kiểm tra **hệ quả đúng của event**, bao gồm deduplication và trạng thái cuối cùng.

Nếu có retry bất đồng bộ, tránh dùng `Thread.sleep(...)` cố định. Dùng polling với thời hạn rõ ràng, assert trạng thái cuối cùng và đảm bảo consumer group, topic và dữ liệu mỗi lượt test được cô lập.

### Giao tiếp mạng và cấu hình

Contract test có thể assert một header Authorization xuất hiện trong request, nhưng tự nó không chứng minh chứng chỉ TLS, secret, DNS, ingress, firewall, service discovery hoặc policy quyền truy cập ở môi trường chạy đúng. Với những rủi ro này, cần integration, smoke hoặc kiểm thử hạ tầng chuyên biệt theo bối cảnh.

Ví dụ:

- Kết nối database thật với quyền user chỉ đủ cho tác vụ cần thiết.
- Kiểm tra Kafka ACL hoặc topic name ở môi trường thử nghiệm.
- Xác minh request qua gateway với cấu hình xác thực thực tế.
- Thử timeout, retry và circuit breaker bằng lỗi kết nối được kiểm soát.
- Tách kiểm thử hiệu năng, tải và khôi phục sự cố nếu SLA yêu cầu; các mục tiêu đó vượt ngoài bằng chứng của schema contract.

Không cần kéo tất cả hệ thống thật vào một integration test. Hãy chọn một dependency quan trọng cho mỗi phạm vi có thể kiểm soát, giữ test đủ tập trung để chỉ ra nguyên nhân thất bại.

## 5. Thiết kế bộ test theo rủi ro của một hành trình đặt hàng

Cùng một use case `POST /api/orders` có thể được bao phủ bằng các lớp sau.

| Tình huống | Contract test | Business test | Infrastructure / integration test | E2E |
|---|---|---|---|---|
| `inventory-service` xóa trường `availableQuantity` | Provider verification phát hiện không đáp ứng tương tác | Không nhất thiết đổi | Có thể lỗi deserialize nếu gọi thật | Có thể thất bại tại đặt hàng |
| Tồn kho là 2 nhưng khách đặt 3 | Schema số lượng vẫn hợp lệ | **Bắt buộc** từ chối, không thanh toán | Có thể kiểm tra chuyển trạng thái DB | Chọn một luồng từ chối quan trọng |
| Yêu cầu thanh toán bị gửi lặp khi timeout | Contract xác minh request/header idempotency nếu đã thỏa thuận | **Bắt buộc** không tạo tác động trùng | Xác minh unique key, retry, xử lý đồng thời | Một kịch bản phục hồi quan trọng |
| Đổi tên topic Kafka | Message schema vẫn có thể hợp lệ | Quy tắc đơn hàng có thể không thay đổi | **Bắt buộc** xác minh publish/consume đúng topic | Có thể phát hiện thông báo không đến |
| PostgreSQL migration bỏ cột mà repository đang dùng | Không thuộc API contract | Mock repository vẫn có thể xanh | **Bắt buộc** chạy migration và truy vấn thật | Có thể thất bại nhưng khó định vị |
| Payment trả `DECLINED` | Hợp đồng mô tả status/body mà consumer dựa vào | **Bắt buộc** cập nhật đơn và bù trừ đúng | Xác minh persistence, outbox, retry | Chọn kịch bản thất bại quan trọng |
| Đổi đường dẫn API thanh toán | Contract test phát hiện request không khớp | Logic thuần có thể xanh | HTTP adapter integration có thể phát hiện | E2E có thể thất bại muộn |
| Gateway cấu hình sai route/secret | Không chứng minh route/secret môi trường | Không phát hiện | Smoke/integration môi trường phát hiện | Hành trình E2E phát hiện |

Từ bảng này có thể rút ra chiến lược: **kiểm thử hợp đồng bảo vệ ranh giới giao tiếp; kiểm thử nghiệp vụ bảo vệ quyết định và bất biến; kiểm thử hạ tầng bảo vệ cơ chế thực thi.** Chỉ dùng một bài end-to-end để thay thế toàn bộ các lớp dễ tạo vòng phản hồi chậm và lỗi khó truy vết.

## 6. Kết hợp kiểm thử theo từng điểm thay đổi

### Trường hợp A — Provider đổi cấu trúc response

`inventory-service` đổi `availableQuantity` thành `remainingStock`.

- Consumer Pact hiện hành không khớp response được xác minh ở provider: phát hiện nguy cơ phá vỡ trước khi phát hành.
- Provider có thể giữ trường cũ trong giai đoạn chuyển tiếp hoặc phối hợp consumer phát hành phiên bản mới.
- Khi consumer thay đổi cách đọc dữ liệu, cập nhật consumer test và kiểm thử nghiệp vụ liên quan.
- Integration test chỉ cần bổ sung khi cách chuyển dữ liệu hoặc dependency thật có thay đổi đáng kể.
- Trước khi triển khai, dùng kết quả xác minh đã gắn đúng version trên Broker để kiểm tra các tổ hợp đang sử dụng.

### Trường hợp B — Thay đổi chính sách giữ hàng

Quy định mới: một đơn không được giữ hàng quá 15 phút; quá hạn phải giải phóng reservation.

- HTTP schema có thể **không đổi**; contract test hiện có vẫn hợp lệ.
- Business test phải kiểm tra mốc trước/sau 15 phút bằng clock được kiểm soát, bao gồm trạng thái đã thanh toán và chưa thanh toán.
- Integration test phải kiểm tra job scheduler hoặc worker, transaction, persistence và thông điệp giải phóng reservation nếu có.
- E2E chỉ nên giữ một số kịch bản có giá trị cao; không cần chờ 15 phút thời gian thực trong mọi test.

Điều này minh họa vì sao **contract test xanh không đồng nghĩa logic mới đúng**.

### Trường hợp C — Đổi cấu hình Kafka

Nhóm đổi tên topic hoặc triển khai security policy mới.

- Nếu schema event không đổi, message contract vẫn xanh.
- Integration/smoke test phải kiểm tra producer–broker–consumer với tên topic, serializer, credential và ACL áp dụng thực tế.
- Business test vẫn kiểm tra tính idempotent của consumer và trạng thái cuối cùng khi event được phát lại.
- E2E kiểm chứng hành trình quan trọng có quan sát được kết quả bất đồng bộ.

Trọng tâm thay đổi là hạ tầng, nên chạy nhiều bài test hạ tầng phù hợp hơn thay vì sửa contract không có thay đổi schema.

## 7. Cô lập dữ liệu và trạng thái để tránh kết quả giả

Một bộ kiểm thử tốt phải **độc lập, lặp lại được và diễn giải được thất bại**.

### Cô lập ở contract test

- Consumer test dùng mock server riêng; không phụ thuộc endpoint production.
- Provider verification định nghĩa provider state rõ ràng, ví dụ `"SKU-42 tồn tại với availableQuantity=5"`.
- Mỗi tương tác chuẩn bị dữ liệu theo trạng thái của chính nó; không phụ thuộc thứ tự chạy của tương tác khác.
- Nếu provider verification dùng database, tạo hoặc reset fixture có kiểm soát, tránh tái sử dụng dữ liệu do test song song tạo.
- Matcher chấp nhận dữ liệu biến thiên hợp lệ nhưng vẫn ràng buộc những trường consumer cần.

### Cô lập ở business test

- Dùng fake/mock tại các port ra ngoài để tập trung vào quy tắc.
- Cố định clock, ID generator và input cần thiết khi kiểm tra thời hạn, idempotency hoặc retry.
- Tổ chức test với mô hình `Given–When–Then` và tên nêu rõ quy tắc.
- Assert cả tác dụng phụ **không được xảy ra**, ví dụ thiếu hàng thì không tạo yêu cầu thanh toán.

### Cô lập ở infrastructure/integration test

- Dùng database/schema/container test riêng hoặc cơ chế dọn dữ liệu đáng tin cậy.
- Dùng transaction rollback khi thích hợp; không mặc định rollback sẽ dọn dữ liệu đã gửi ra broker hoặc xử lý ở luồng khác.
- Tách topic, consumer group, khóa idempotency và các ID dữ liệu giữa các test chạy song song.
- Đợi các kết quả bất đồng bộ theo điều kiện có timeout, không phụ thuộc khoảng ngủ cố định.
- Giữ log và dữ liệu chẩn đoán đủ để biết lỗi ở ứng dụng, database, broker, serializer hay cấu hình môi trường.

### Cô lập ở E2E

- Có môi trường, user, token và payment sandbox dành cho thử nghiệm.
- Dọn hoặc đặt namespace riêng cho đơn hàng, sản phẩm, event và dữ liệu người dùng.
- Giới hạn các luồng có giá trị cao để không phụ thuộc quá nhiều dịch vụ biến động.
- Phân biệt lỗi sản phẩm với lỗi môi trường, dữ liệu bẩn hoặc hệ thống bên thứ ba.

Một lỗi test không ổn định do dùng chung dữ liệu có thể khiến nhóm bỏ qua cảnh báo thật. Do đó, cô lập dữ liệu là một phần của chiến lược tương thích, không chỉ là tối ưu kỹ thuật test.

## 8. Đưa các bằng chứng vào CI/CD

Có thể chia pipeline thành các cổng quyết định theo chi phí và phạm vi. Một ví dụ:

```mermaid
flowchart TD
    Commit[Commit / Pull request] --> Unit[Unit + business tests]
    Commit --> Consumer[Consumer contract tests]
    Commit --> Infra[Integration tests với DB / broker]
    Consumer --> Pact[Publish Pact với consumer version]
    Pact --> Verify[Provider verification theo version]
    Verify --> Broker[Publish verification result]
    Unit --> Build[Build artifact]
    Infra --> Build
    Broker --> Gate[can-i-deploy theo môi trường đích]
    Build --> Gate
    Gate --> E2E[E2E/smoke chọn lọc]
    E2E --> Deploy[Phê duyệt và triển khai]
```

Đây là sơ đồ trách nhiệm logic; pipeline thật có thể tách theo repository hoặc kích hoạt provider verification qua webhook/CI khi hợp đồng được công bố. Không nhất thiết đợi consumer pipeline thực thi provider test trực tiếp.

Một chiến lược thực hành theo thời điểm:

1. **Trên pull request của consumer:** chạy unit và business test, chạy consumer Pact test, chuẩn bị/publish hợp đồng gắn đúng định danh phiên bản theo chính sách nhóm.
2. **Khi hợp đồng mới hoặc provider code thay đổi:** chạy provider verification cho các phiên bản consumer liên quan; công bố kết quả lên Pact Broker.
3. **Trên build của từng dịch vụ:** chạy integration test quan trọng với PostgreSQL/Kafka hoặc adapter thật; thất bại về transaction, migration hoặc serializer phải chặn build tương ứng.
4. **Trước triển khai:** gọi `can-i-deploy` theo participant version và môi trường mục tiêu, bảo đảm Broker có đủ bằng chứng tương thích với phiên bản đang hiện diện.
5. **Sau triển khai hoặc ở staging:** chạy smoke/E2E cho hành trình đặt hàng trọng yếu; ghi nhận phiên bản đã triển khai vào môi trường để các lần đánh giá sau có dữ liệu chính xác.

### Điều cần phân biệt khi đặt cổng chất lượng

- **Provider verification PASS**: provider đã đáp ứng tập hợp tương tác được xác minh. Không chứng minh gateway, credential hay mọi luồng nghiệp vụ đúng.
- **Business tests PASS**: các quy tắc được mô tả trong test đúng với các fixture đã chọn. Không chứng minh provider thật đáp ứng hợp đồng.
- **Infrastructure tests PASS**: các dependency thật trong môi trường test đã phối hợp đúng cho những tình huống được kiểm tra. Không tự suy rộng sang production nếu cấu hình khác biệt.
- **`can-i-deploy` PASS**: có bằng chứng tương thích hợp đồng cho các phiên bản và môi trường được truy vấn. Không phải một bài kiểm thử triển khai thực tế.
- **E2E PASS**: hành trình đã chạy đúng trong môi trường đó. Không bảo đảm mọi nhánh hoặc mọi tải đều đúng.

Nên báo lỗi theo nhóm nguyên nhân (contract mismatch, business invariant, database/messaging, environment) và lưu version, test report, pact verification, log liên quan để điều tra nhanh. Bản thân tên test không đủ xác định bằng chứng nào đã bị vi phạm.

## 9. Tránh trùng lặp và những lỗ hổng thường gặp

**Lỗi 1 — Nhồi mọi quy tắc vào contract.** Hợp đồng bị cố định theo giá, timestamp, ID hoặc dữ liệu nội bộ. Mỗi thay đổi hợp lệ đều phá test. Cần giới hạn assertion ở những điều consumer phụ thuộc; chuyển phép tính và chính sách sang business test.

**Lỗi 2 — Mock quá sâu trong integration test.** Nếu cả database, broker và HTTP adapter đều bị mock, test có thể kiểm tra luồng orchestration nhưng khó chứng minh hạ tầng thật. Với mỗi integration test phải xác định rõ ít nhất một ranh giới kết nối thật mà nó có nhiệm vụ xác minh.

**Lỗi 3 — Dùng stub để kết luận provider đang vận hành tốt.** Stub giúp consumer chạy độc lập nhưng chỉ đại diện cho hợp đồng được định nghĩa. Cần provider verification và kiểm thử hạ tầng/triển khai khi muốn có bằng chứng về implementation và môi trường thực.

**Lỗi 4 — Chỉ test happy path.** Giao tiếp có thể đúng ở HTTP `200` nhưng consumer hỏng với `404`, HTTP `409`, timeout hoặc payment decline. Hợp đồng nên bao gồm những nhánh lỗi được thỏa thuận và consumer thật xử lý; business test phải bao gồm hậu quả nghiệp vụ tương ứng.

**Lỗi 5 — Chỉ nhìn trạng thái xanh mà bỏ qua phiên bản.** Một phiên bản provider cũ có thể đã verify thành công, nhưng bản mới chưa chạy; một consumer đã lên production có thể khác với consumer vừa được build. Phải gắn kết quả với version và môi trường tương ứng trước khi đưa ra quyết định triển khai.

**Lỗi 6 — Biến E2E thành nơi phát hiện mọi lỗi.** Khi mọi lớp chỉ được kiểm tra cuối pipeline, phản hồi chậm và khó truy nguyên. Cần đẩy các kiểm tra tập trung xuống contract, business và integration test, sau đó giữ E2E cho các hành trình mang rủi ro cao.

**Lỗi 7 — Không kiểm tra tính nhất quán khi retry.** Contract request/response có thể hoàn toàn đúng nhưng ứng dụng vẫn gửi payment hai lần hoặc xử lý event lặp. Cần business test cho idempotency, integration test cho unique constraint, outbox, broker retry và E2E phục hồi nếu quan trọng.

## 10. Mẫu lập kế hoạch test cho một thay đổi

Trước khi triển khai một thay đổi, có thể điền bảng sau để xác định cần thêm hoặc cập nhật test gì.

| Câu hỏi kiểm tra | Ví dụ với chức năng đặt hàng | Bằng chứng cần |
|---|---|---|
| Consumer phụ thuộc điều gì từ provider? | `availableQuantity` là số nguyên, HTTP `404` khi SKU không có | Pact hoặc hợp đồng Spring Cloud Contract và provider verification |
| Quy tắc nghiệp vụ nào phải đúng? | Thiếu hàng thì không thanh toán; tổng tiền do server tính | Unit/business test ở use case hoặc domain |
| Dependency thật nào có thể làm hỏng hành vi? | Transaction đơn/outbox, ràng buộc unique key, Kafka serializer | Integration test với PostgreSQL/Kafka hoặc adapter thật |
| Phản hồi lỗi và retry có hậu quả gì? | Payment decline, timeout, event lặp | Business test + integration test phù hợp |
| Phiên bản nào sẽ cùng chạy? | Consumer phiên bản mới với inventory phiên bản đang ở staging | Pact Broker verification + `can-i-deploy` |
| Hành trình nào cần chứng minh ở cấp hệ thống? | Người dùng đặt đơn thành công và nhận được trạng thái xác nhận | E2E/smoke ở môi trường có cấu hình tương ứng |

Khi một test phát hiện lỗi, câu hỏi đầu tiên là: **điều gì đã bị vi phạm — thỏa thuận giao tiếp, quy tắc nghiệp vụ hay cơ chế tích hợp?** Chọn đúng lớp kiểm thử giúp sửa lỗi tại ranh giới phù hợp và bổ sung regression test đủ gần nguyên nhân. Với chiến lược đó, Pact/Pact Broker hoặc Spring Cloud Contract bảo vệ tính tương thích giữa các dịch vụ Java/Spring, trong khi business test và infrastructure test chứng minh hệ thống thực hiện đúng công việc và hoạt động bền vững khi kết nối với các dependency thật.
