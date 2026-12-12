# Những cam kết ngữ nghĩa không thể suy ra từ kiểu dữ liệu

Trong thiết kế hợp đồng API, schema cho biết dữ liệu có **hình dạng** gì: `quantity` là số nguyên, `status` là chuỗi, `expiresAt` là chuỗi định dạng ngày giờ. Nhưng consumer còn dựa vào **ý nghĩa** của những dữ liệu đó: số lượng phải dương, trạng thái phải phản ánh kết quả thật, thời hạn phải nằm sau thời điểm tạo, và gửi lại cùng một yêu cầu không được trừ tồn kho hai lần.

Đó là các **cam kết ngữ nghĩa (semantic guarantees)**: quy tắc về ý nghĩa, quan hệ giữa các giá trị, điều kiện nghiệp vụ, thay đổi trạng thái và hành vi của API qua thời gian. Chúng có thể bị vi phạm ngay cả khi mọi request/response đều hợp lệ theo JSON Schema, OpenAPI hay kiểu Java.

Trong Java/Spring, Pact và Spring Cloud Contract giúp biến những kỳ vọng có thể quan sát thành kiểm thử hợp đồng; Pact Broker giúp theo dõi hợp đồng và kết quả xác minh theo phiên bản. Tuy nhiên, không có matcher kiểu dữ liệu nào tự chứng minh toàn bộ quy tắc nghiệp vụ. Bài này trình bày cách nhận diện cam kết ngữ nghĩa, diễn đạt chúng thành tình huống có thể xác minh và chọn đúng lớp kiểm thử cho từng loại cam kết.

## 1. Một response đúng kiểu dữ liệu vẫn có thể sai hợp đồng

Giả sử Inventory Service trả về thông tin giữ hàng:

```json
{
  "reservationId": "res-421",
  "sku": "SKU-42",
  "quantity": 2,
  "availableRemaining": 3,
  "status": "RESERVED",
  "createdAt": "2026-12-12T09:00:00Z",
  "expiresAt": "2026-12-12T09:15:00Z"
}
```

Schema có thể bắt buộc `reservationId`, `sku`, `status` là chuỗi; `quantity` và `availableRemaining` là số nguyên; hai mốc thời gian là chuỗi theo `date-time`. Tất cả điều đó vẫn chưa trả lời được:

- `quantity = -2` có được chấp nhận không, dù vẫn là số nguyên?
- Nếu tồn kho trước khi giữ là 5 và giữ 2, vì sao `availableRemaining` phải là 3?
- `status = "RESERVED"` có hợp lệ nếu dữ liệu thực tế chưa được giữ?
- `expiresAt` có bắt buộc lớn hơn `createdAt` không?
- Gửi lại request vì timeout có tạo thêm một reservation hoặc trừ thêm hàng không?
- Consumer thuộc tenant A có được xem reservation của tenant B không?
- Khi tồn kho không đủ, API phải trả lỗi nào và có được thay đổi tồn kho không?

Những câu hỏi này thuộc *ngữ nghĩa*, vì câu trả lời phụ thuộc vào quy tắc giao tiếp và nghiệp vụ đã thỏa thuận, không thể suy ra chỉ từ kiểu `string`, `integer` hay `boolean`.

| Cam kết | Ràng buộc kiểu dữ liệu | Quy tắc ngữ nghĩa cần được công bố |
|---|---|---|
| Số lượng đặt hàng | `quantity: integer` | Phải lớn hơn 0, không vượt lượng được phép giữ |
| Tiền tệ | `amount: integer`, `currency: string` | Đơn vị là gì, làm tròn thế nào, mã tiền tệ nào được hỗ trợ |
| Thời hạn | `expiresAt: string(date-time)` | UTC hay múi giờ nào, có sau thời điểm tạo không, hết hạn được hiểu ra sao |
| Trạng thái | `status: string` | Những trạng thái hợp lệ, điều kiện chuyển trạng thái và hệ quả của mỗi trạng thái |
| Nhận diện | `customerId: string` | ID thuộc tenant nào, ai có quyền truy cập, có được tái sử dụng không |
| Phân trang | `cursor: string` | Cursor còn hiệu lực bao lâu, thứ tự và tính ổn định của các trang |
| Gửi lại yêu cầu | `idempotencyKey: string` | Gửi lại cùng khóa có tạo thêm tác động phụ không |
| Xử lý bất đồng bộ | `status: "ACCEPTED"` | Được tiếp nhận nghĩa là đã hoàn tất hay chỉ được đưa vào hàng đợi |

Kiểu dữ liệu là điều kiện cần. Một contract đáng tin cậy phải nêu rõ những hành vi mà consumer thực sự dựa vào.

## 2. Các nhóm cam kết ngữ nghĩa cần tìm khi thiết kế API

### 2.1. Miền giá trị, đơn vị và quy tắc làm tròn

Một trường số có thể mang ý nghĩa rất khác nhau tùy miền nghiệp vụ. `amount = 12500` có thể là 12.500 VND, 125,00 USD nếu lưu theo cent, hoặc một số đo khác. Kiểu `integer` không mang thông tin đơn vị.

Ví dụ, API thanh toán nên làm rõ các điều khoản:

- `amountMinor` biểu diễn đơn vị nhỏ nhất theo quy ước của currency, hay `amount` biểu diễn đơn vị chính?
- `currency` sử dụng mã ISO 4217 hay một tập mã riêng?
- Số tiền âm chỉ dành cho refund hay không bao giờ được chấp nhận?
- Phép tính thuế, chiết khấu và phí dùng phương pháp làm tròn nào?
- Giá trị 0 có được chấp nhận cho giao dịch miễn phí không?

Ngay cả schema có `minimum: 0` cũng chưa diễn đạt được “tổng tiền bằng tổng các dòng hàng cộng thuế trừ chiết khấu theo quy tắc làm tròn X”. Đây là **bất biến giữa nhiều trường**; muốn kiểm chứng cần dữ liệu thử và một oracle về kết quả kỳ vọng.

### 2.2. Ý nghĩa của mã trạng thái HTTP và mã lỗi nghiệp vụ

Hai API đều trả `200 OK` và một JSON hợp lệ vẫn có thể khác nhau về ý nghĩa. Consumer cần biết `200` có nghĩa xử lý đã hoàn tất, chỉ tiếp nhận yêu cầu, hay trả về trạng thái hiện tại. Tương tự, `202 Accepted` thường chỉ biểu thị yêu cầu được tiếp nhận để xử lý tiếp, không đồng nghĩa tác vụ đã thành công.

Với một API giữ hàng, có thể thống nhất:

- `201 Created`: đã tạo và ghi nhận reservation.
- `422 Unprocessable Content`: request hợp lệ về cú pháp nhưng vi phạm quy tắc, chẳng hạn `quantity <= 0`.
- `409 Conflict`: không đủ tồn kho hoặc khóa idempotency bị sử dụng với payload khác, với mã lỗi nghiệp vụ riêng để phân biệt.
- `404 Not Found`: SKU không tồn tại hoặc không được hiển thị theo chính sách truy cập.

Điểm cốt lõi không phải chọn bộ mã trên cho mọi hệ thống; **hợp đồng phải ghi lại bộ mã và ý nghĩa mà chính API đã cam kết**. Consumer không được tự suy đoán `409` luôn có nghĩa hết hàng hay `404` luôn có nghĩa tài nguyên vĩnh viễn không tồn tại.

### 2.3. Quan hệ giữa các trường

Ràng buộc kiểu từng trường không diễn tả được quan hệ giữa chúng. Ví dụ:

- `createdAt < expiresAt`;
- `availableRemaining = stockBefore - reservedQuantity` trong điều kiện không có giao dịch đồng thời khác;
- `total = subtotal + tax - discount` theo chính sách làm tròn;
- nếu `status = "REJECTED"`, `reservationId` có thể phải vắng mặt;
- nếu `status = "RESERVED"`, reservation phải tra cứu được và tồn kho đã được cập nhật.

Đặc tả có thể hỗ trợ một phần bằng enum, quy tắc điều kiện hay schema tổ hợp. Nhưng bất biến phụ thuộc trạng thái hệ thống thường phải kiểm tra trên provider thực, nơi có dữ liệu và thao tác lưu trữ.

### 2.4. Vòng đời và chuyển trạng thái

`status: string` không cho biết máy trạng thái. Với reservation, quy tắc có thể là:

```mermaid
stateDiagram-v2
    [*] --> RESERVED: Giữ hàng thành công
    RESERVED --> CONFIRMED: Xác nhận đơn hàng
    RESERVED --> CANCELLED: Hủy trước hạn
    RESERVED --> EXPIRED: Quá hạn
    CONFIRMED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

Sơ đồ là một ví dụ thiết kế, không phải mặc định của Pact hay Spring Cloud Contract. Contract cần quyết định liệu `CONFIRMED → CANCELLED` có được phép, có thể xác nhận sau khi hết hạn không, và API báo lỗi gì khi chuyển trạng thái không hợp lệ. Kiểm tra `status` có giá trị thuộc enum mới chỉ là một phần rất nhỏ của cam kết.

### 2.5. Idempotency và tác động phụ

Một request POST có thể hợp lệ về mặt schema nhưng gây lỗi nặng nếu client gửi lại sau timeout và provider thực hiện nghiệp vụ hai lần. Vì vậy, cần xác định quy tắc **idempotency**: với cùng khóa và cùng payload trong phạm vi hiệu lực đã cam kết, provider trả về kết quả tương đương và không lặp lại tác động phụ.

Cam kết này cần làm rõ phạm vi khóa (theo tenant, endpoint hay toàn hệ thống), thời gian lưu khóa, cách xử lý cùng khóa nhưng khác payload, và response khi replay. Một `idempotencyKey` kiểu `string` không tự mang theo bất kỳ quy tắc nào trong số đó.

### 2.6. Thời gian, thứ tự, nhất quán và xử lý bất đồng bộ

Kiểu `date-time` không đủ để xác định một thời điểm được hiểu theo UTC hay offset, thời điểm nào dùng làm mốc tính hạn, và độ trễ cập nhật nào được phép. Với hệ thống event-driven, JSON của sự kiện có thể hợp lệ nhưng consumer vẫn thất bại nếu sự kiện đến sai thứ tự, lặp lại hoặc bị phát trước khi transaction commit.

Cần thỏa thuận rõ:

- API đọc theo **strong consistency** hay **eventual consistency**; sau khi ghi thành công, khi nào bản ghi có thể đọc được?
- Một message có thể được giao nhiều lần không; consumer phải deduplicate theo khóa nào?
- Thứ tự được đảm bảo theo từng aggregate, partition hay không được đảm bảo?
- `202 Accepted` có nghĩa gì và consumer lấy kết quả cuối ở đâu?
- Cursor phân trang có đảm bảo không bỏ sót hoặc lặp phần tử khi dữ liệu đồng thời thay đổi không?

Những cam kết có tính thời gian hoặc nhiều bước thường cần integration/scenario test, hoặc kiểm thử chuyên biệt cho hệ thống thông điệp. Nên tránh biến một độ trễ cụ thể của môi trường CI thành điều kiện contract nếu API không cam kết điều đó.

### 2.7. Danh tính, quyền truy cập và phạm vi dữ liệu

`userId`, `tenantId` và token có thể đều có kiểu chuỗi đúng, nhưng quyền truy cập vẫn sai. Ví dụ, provider trả về reservation của tenant B cho token của tenant A là vi phạm ngữ nghĩa nghiêm trọng. Contract có thể nêu response `403` hoặc `404` theo chính sách API, nhưng cần kiểm thử phân quyền riêng để chứng minh dữ liệu thực sự được cách ly. Contract test không thay thế kiểm thử bảo mật đầy đủ.

## 3. Tình huống xuyên suốt: giữ hàng trong Inventory Service

Giả sử Order Service là consumer, Inventory Service viết bằng Spring Boot là provider. Hai bên thống nhất request:

```http
POST /api/reservations
Content-Type: application/json
Idempotency-Key: order-501-reserve

{
  "sku": "SKU-42",
  "quantity": 2
}
```

Một response thành công mẫu:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "res-501",
  "sku": "SKU-42",
  "quantity": 2,
  "availableRemaining": 3,
  "status": "RESERVED"
}
```

Trước request, SKU-42 có 5 đơn vị khả dụng. Hợp đồng cần mô tả nhiều hơn “body chứa chuỗi và số nguyên”:

1. **Tiền điều kiện:** SKU-42 tồn tại và có 5 đơn vị khả dụng trong dữ liệu test.
2. **Giới hạn:** `quantity` phải lớn hơn 0 và không vượt tồn kho có thể phân bổ.
3. **Kết quả thành công:** tạo reservation với `status = RESERVED` và lượng khả dụng còn 3.
4. **Không có tác động phụ khi lỗi:** request có quantity không hợp lệ hoặc thiếu hàng không được giảm tồn kho.
5. **Replay:** gửi lại cùng `Idempotency-Key` và cùng payload không giữ thêm hàng; nhận lại cùng `reservationId` theo chính sách response đã công bố.
6. **Xung đột khóa:** dùng cùng khóa với payload khác trả lỗi xác định, không âm thầm tạo reservation mới.
7. **Phạm vi dữ liệu:** token của tenant khác không được xem hoặc thay đổi reservation này.

Bảng tình huống cụ thể:

| Trạng thái ban đầu | Hành động | Kỳ vọng quan sát được |
|---|---|---|
| SKU-42 còn 5 | Giữ 2, khóa `key-1` | `201`; reservation được tạo; còn 3 |
| SKU-42 còn 5 | Giữ 0, khóa `key-2` | `422`, `code=INVALID_QUANTITY`; vẫn còn 5 |
| SKU-42 còn 5 | Giữ 6, khóa `key-3` | `409`, `code=INSUFFICIENT_STOCK`; vẫn còn 5 |
| SKU-42 đã giữ 2 bằng `key-1` | Gửi lại cùng body, cùng khóa | Cùng reservation ID; vẫn còn 3 |
| SKU-42 đã giữ 2 bằng `key-1` | Gửi body quantity 1 cùng khóa | `409`, `code=IDEMPOTENCY_CONFLICT`; vẫn còn 3 |

Đây là một **thiết kế hợp đồng minh họa**: mã trạng thái, mã lỗi và hành vi replay chỉ áp dụng nếu hai bên đã thật sự thống nhất. Một hệ thống khác có thể chọn trả `200` khi replay; khi đó phải mô tả và kiểm thử đúng chính sách của hệ thống ấy.

## 4. Chuyển cam kết bằng lời thành điều kiện kiểm thử

Mỗi cam kết nên được viết dưới dạng **trạng thái ban đầu → hành động → kết quả quan sát**. Hỏi lần lượt:

1. Consumer phụ thuộc vào điều gì? Nếu provider làm khác đi, consumer sẽ tính toán sai, hiển thị sai hay gây tác động phụ gì?
2. Điều kiện ban đầu nào cần được kiểm soát để dự đoán kết quả?
3. Request hoặc message nào thể hiện tình huống?
4. Có thể quan sát gì ở ranh giới API: status, body, header hay event?
5. Có cần quan sát cả state sau lời gọi hoặc chuỗi lời gọi để chứng minh bất biến không?
6. Cam kết cần kiểm tra với một giá trị đại diện, nhiều giá trị biên hay nhiều trạng thái kế tiếp?

Ví dụ chuyển từ ngôn ngữ nghiệp vụ sang test:

| Câu mô tả mơ hồ | Cam kết có thể kiểm tra |
|---|---|
| “Số lượng phải hợp lệ” | Nếu `quantity <= 0`, trả `422/INVALID_QUANTITY` và không tạo reservation |
| “Không giữ hàng quá số lượng” | Khi còn 5 mà yêu cầu 6, trả `409/INSUFFICIENT_STOCK`; vẫn còn 5 |
| “Retry an toàn” | Cùng khóa và body trong thời gian hiệu lực cho cùng reservation ID, chỉ giảm tồn kho một lần |
| “Trạng thái đúng” | Chỉ trả `RESERVED` sau khi đã ghi nhận reservation và điều chỉnh tồn kho |
| “API trả hạn sử dụng” | `expiresAt` lớn hơn `createdAt`, theo UTC và đúng TTL nếu TTL là cam kết chính thức |
| “Khách hàng chỉ thấy dữ liệu của mình” | Tenant B không đọc được reservation của tenant A theo chính sách quyền truy cập |

Để phát hiện vi phạm thực sự, cần tạo phản ví dụ hoặc giá trị biên: 0, âm, vượt mức, thiếu trường, replay cùng khóa, replay khác payload, chuyển trạng thái sai, ID thuộc tenant khác. Chỉ kiểm thử “happy path” với một JSON mẫu dễ bỏ sót bản chất của cam kết.

## 5. Pact: mô tả kỳ vọng tương tác, nhưng phải biết giới hạn

Pact theo hướng consumer-driven: test phía consumer mô tả request cần gửi và response cần nhận từ provider. Mock server kiểm tra consumer có tạo request như hợp đồng; provider verification về sau phát request đó lên ứng dụng provider thật và so sánh response.

Pact DSL cho phép so khớp theo kiểu dữ liệu, regex hoặc giá trị chính xác. Chẳng hạn, `integerType("quantity")` mô tả kiểu số nguyên; `stringValue("code", "INVALID_QUANTITY")` yêu cầu đúng mã lỗi. **Matcher kiểu không thay cho quy tắc giá trị.** Số âm vẫn là integer; chuỗi `"SUCCESS"` có thể hợp lệ về kiểu nhưng sai ý nghĩa.

### 5.1. Biến một lỗi nghiệp vụ thành Pact interaction

Ví dụ Java/Pact JVM với JUnit 5; các import và cấu hình dependency được lược bỏ để làm rõ hợp đồng:

```java
@Pact(consumer = "Order Service", provider = "Inventory Service")
RequestResponsePact quantityCannotBeZero(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 has five units available")
        .uponReceiving("a request to reserve zero units")
        .path("/api/reservations")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json",
            "Idempotency-Key", "invalid-quantity-001"
        ))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .integerValue("quantity", 0))
        .willRespondWith()
        .status(422)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("code", "INVALID_QUANTITY"))
        .toPact();
}
```

Ở đây, `quantity = 0` là đầu vào cố ý sai theo quy tắc nghiệp vụ; `code = INVALID_QUANTITY` là kỳ vọng mang ý nghĩa cụ thể. Contract này khiến provider verification phát hiện nếu Inventory Service trả `201` hoặc trả một mã lỗi khác cho tình huống đã mô tả.

Nhưng một interaction với giá trị 0 **không chứng minh mọi số âm đều bị từ chối**, không chứng minh request thất bại không làm thay đổi tồn kho và cũng không chứng minh các quy tắc về retry. Những nghĩa vụ đó cần thêm interaction hoặc các bài kiểm thử stateful thích hợp.

### 5.2. Provider state tạo tiền điều kiện đáng tin cậy

Pact provider verification sử dụng tên state trong `given(...)` để thiết lập môi trường. Một handler minh họa trong Spring có thể là:

```java
@State("SKU-42 has five units available")
void sku42HasFiveUnits() {
    inventoryTestFixture.replaceAvailable("SKU-42", 5);
}
```

`inventoryTestFixture` đại diện cho tiện ích fixture của dự án, không phải API của Pact. Nó phải chuẩn bị dữ liệu nhất quán trên database test, xử lý record tồn tại từ trước và cô lập các lần chạy song song. Khi provider verification gọi endpoint, response của ứng dụng thật được so với Pact.

Nếu provider trả đúng `422/INVALID_QUANTITY` nhưng vẫn vô tình trừ một đơn vị tồn kho, **interaction Pact đơn lẻ vẫn có thể xanh** vì không quan sát state sau request. Do đó nên kết hợp với kiểm thử provider có quyền kiểm tra repository hoặc API đọc trạng thái.

### 5.3. Phân biệt một interaction với quan hệ qua nhiều lần gọi

Pact thông thường xác minh các interaction độc lập; không nên dựa vào thứ tự chạy interaction để chứng minh một chuỗi thay đổi trạng thái. Cam kết “cùng idempotency key không giữ hàng hai lần” là quan hệ **giữa hai request và trạng thái sau đó**. Hãy kiểm thử quan hệ này bằng test stateful của provider hoặc integration test có dữ liệu cô lập.

Ví dụ Spring Boot + MockMvc minh họa cam kết replay; project thật cần cung cấp `inventoryTestFixture` và cấu hình database kiểm thử riêng:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReservationSemanticsTest {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @Autowired InventoryTestFixture inventoryTestFixture;

    @Test
    void retryWithSameKeyDoesNotReserveTwice() throws Exception {
        String sku = "SKU-SEMANTIC-42";
        inventoryTestFixture.replaceAvailable(sku, 5);

        String body = """
            {"sku":"SKU-SEMANTIC-42","quantity":2}
            """;

        MvcResult first = mvc.perform(post("/api/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", "test-retry-42")
                .content(body))
            .andExpect(status().isCreated())
            .andReturn();

        MvcResult replay = mvc.perform(post("/api/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", "test-retry-42")
                .content(body))
            .andExpect(status().isCreated())
            .andReturn();

        String firstId = mapper.readTree(
            first.getResponse().getContentAsString()
        ).path("reservationId").asText();

        String replayId = mapper.readTree(
            replay.getResponse().getContentAsString()
        ).path("reservationId").asText();

        assertEquals(firstId, replayId);
        assertEquals(3, inventoryTestFixture.available(sku));
    }
}
```

Test kiểm tra cả response và trạng thái còn lại, qua đó chứng minh tác động phụ xảy ra đúng một lần trong tình huống này. Khóa và SKU cần riêng cho từng bài test, dữ liệu phải được reset, và nếu hệ thống hỗ trợ nhiều request đồng thời thì còn cần kiểm thử concurrency riêng. Ví dụ giả định API trả `201` cho replay theo thỏa thuận đã chọn ở mục 3.

## 6. Spring Cloud Contract: mã hóa các trường hợp mang ý nghĩa

Với Spring Cloud Contract (SCC), provider có thể quản lý file contract và dùng Verifier để sinh test chạy trên ứng dụng Spring; Stub Runner cung cấp stub cho consumer. Một hợp đồng Groovy cho trường hợp từ chối số lượng không hợp lệ:

```groovy
Contract.make {
    description "Reject a reservation with zero quantity"

    request {
        method POST()
        url "/api/reservations"
        headers {
            contentType(applicationJson())
            header("Idempotency-Key", "invalid-quantity-001")
        }
        body(
            sku: "SKU-42",
            quantity: 0
        )
    }

    response {
        status 422
        headers {
            contentType(applicationJson())
        }
        body(code: "INVALID_QUANTITY")
    }
}
```

Verifier có thể sinh kiểm thử xác minh provider thực sự trả response đã cam kết cho request này. Stub được sinh giúp consumer kiểm tra cách client xử lý lỗi `INVALID_QUANTITY`. Chúng không tự chứng minh provider giữ nguyên tồn kho khi lỗi hoặc bảo toàn tính idempotent qua nhiều lời gọi.

Các trạng thái dữ liệu dùng cho generated test phải được chuẩn bị trong lớp test của provider hoặc fixture thích hợp. Nếu muốn kiểm tra “trừ tồn kho đúng một lần”, hãy bổ sung kiểm thử stateful tương ứng; đừng cố gắng diễn đạt mọi bất biến bằng một body matcher.

Một API công khai cũng có thể công bố OpenAPI schema với `minimum`, `enum`, `format` và quy tắc bắt buộc, sau đó dùng SCC hoặc integration test để xác minh hành vi nghiệp vụ. **Schema, contract interaction và stateful test là những lớp bằng chứng bổ sung**, không phải ba cách viết lại cùng một phép kiểm tra.

## 7. Chọn lớp kiểm thử theo loại cam kết

Không phải mọi điều khoản ngữ nghĩa đều phù hợp với cùng một loại test. Hãy dựa vào điều kiện quan sát để chọn công cụ:

| Cam kết cần chứng minh | Lớp kiểm thử nên dùng | Lý do |
|---|---|---|
| Body có trường, kiểu và định dạng đã công bố | Schema check, Pact matcher hoặc SCC matcher | Quan sát được trong một request/response |
| Khi quantity = 0, trả `422` và mã lỗi cụ thể | Pact interaction hoặc SCC contract | Có request và response xác định |
| Khi tồn kho 5, giữ 2 trả giá trị theo quy tắc | Pact/SCC với provider state xác định | Response phụ thuộc tiền điều kiện |
| Request lỗi không thay đổi tồn kho | Provider integration test đọc state sau lời gọi | Phải kiểm tra tác động phụ nằm ngoài response |
| Replay cùng khóa không tạo giữ hàng thứ hai | Stateful integration test với ít nhất hai lời gọi | Là quan hệ nhiều bước |
| Hai request đồng thời không giữ quá số lượng | Concurrency test trên provider | Cần quan sát tranh chấp và tính nguyên tử |
| Tenant A không đọc được dữ liệu tenant B | Kiểm thử quyền truy cập và tenant isolation | Phụ thuộc danh tính, policy và state |
| Event gửi trùng được xử lý một lần | Integration test của consumer/subscriber với broker hoặc fixture | Có nhiều message và trạng thái xử lý |
| Độ trễ đáp ứng dưới mức SLO | Performance/load test | Không ổn định nếu đo như một contract interaction thường |
| API của vendor vẫn hoạt động như tài liệu | Sandbox smoke test và monitoring, ngoài consumer stub test | Chỉ vendor kiểm soát provider thực tế |

Có thể hình dung các lớp kiểm tra như sau:

```mermaid
flowchart TD
    A[Cam kết được mô tả bằng lời] --> B{Quan sát trong một interaction?}
    B -->|Có| C[Pact hoặc Spring Cloud Contract]
    B -->|Không| D{Phụ thuộc nhiều lời gọi, state hay concurrency?}
    D -->|Có| E[Provider integration hoặc scenario test]
    D -->|Không| F[Security, performance, end-to-end hoặc monitoring]
    C --> G[CI kiểm tra version contract]
    E --> G
    F --> G
```

Mục tiêu là có **đủ bằng chứng cho cam kết**, không phải buộc mọi phép kiểm tra đều nằm trong file Pact hoặc SCC. Một hợp đồng ngữ nghĩa đầy đủ có thể được thể hiện qua tài liệu, contract interaction, test stateful và chính sách phát hành kết hợp với nhau.

## 8. Thiết kế giá trị so khớp mà không đánh mất ý nghĩa

### 8.1. Khi nào so khớp chính xác?

Dùng exact value cho những giá trị có ý nghĩa ổn định trong tình huống thử:

- Mã lỗi `INVALID_QUANTITY` trong trường hợp quantity = 0.
- Trạng thái `RESERVED` sau khi giữ hàng thành công.
- `availableRemaining = 3` khi đã cố định tồn kho đầu vào 5 và giữ 2, không có cập nhật đồng thời.
- Header điều khiển hành vi mà consumer cần chính xác, nếu API có cam kết rõ.

Nếu dựa trên test state xác định mà vẫn sử dụng matcher “bất kỳ số nguyên nào” cho `availableRemaining`, test có thể bỏ lọt trường hợp provider trả 0, -1 hoặc 5 mà không cập nhật tồn kho.

### 8.2. Khi nào dùng matcher?

Dùng matcher cho giá trị thay đổi nhưng consumer không phụ thuộc vào một giá trị cụ thể:

- `reservationId`: đúng kiểu và định dạng ID đã công bố, không nhất thiết bằng `res-501`.
- `createdAt`: thời gian hợp lệ theo định dạng đã thống nhất, không cố định thời điểm chạy test.
- `traceId`: đúng cú pháp ID, không khóa vào một UUID cụ thể.

Tuy vậy, matcher ngày giờ không chứng minh `expiresAt > createdAt`; matcher ID không chứng minh ID thuộc tenant đang truy cập; matcher số không chứng minh công thức tính. Những cam kết đó cần thêm assertions dựa trên hai trường, tiền điều kiện hoặc trạng thái hệ thống.

### 8.3. Phân biệt vắng mặt, null, rỗng và giá trị mặc định

Các response sau có thể tương thích về mặt kiểu nhưng khác về ngữ nghĩa:

```json
{}
```

```json
{"discount": null}
```

```json
{"discount": 0}
```

Consumer cần biết: không có `discount` nghĩa là không áp dụng giảm giá, không xác định, hay lỗi thiếu dữ liệu? Giá trị `0` có nghĩa đã tính giảm giá và kết quả bằng không hay hệ thống dùng mặc định? Với boolean, `false` khác “chưa biết” nếu API có ba trạng thái.

Hãy ghi rõ trường bắt buộc, ý nghĩa của null và chính sách mặc định. Với consumer Java, kiểm tra cả cách Jackson deserialize field thiếu, null và giá trị 0, nhất là khi dùng primitive khác với wrapper type.

## 9. Tiến hóa hợp đồng: breaking change có thể không làm đổi schema

Một thay đổi được coi là an toàn khi những consumer đang được hỗ trợ vẫn hoạt động đúng theo các cam kết mà họ phụ thuộc. Một số thay đổi phá vỡ ngữ nghĩa nhưng gần như không tạo chênh lệch về kiểu dữ liệu:

| Thay đổi của provider | Vì sao nguy hiểm dù schema còn hợp lệ? | Kiểm thử/biện pháp cần có |
|---|---|---|
| `amount` trước là đồng, sau là nghìn đồng | Cùng integer nhưng số tiền hiển thị/thanh toán sai | Contract ghi rõ đơn vị; assertion giá trị tiêu biểu |
| `status = "PAID"` trước nghĩa đã ghi sổ, sau chỉ nghĩa đang xử lý | Consumer cho phép giao hàng quá sớm | Test state transition và tài liệu trạng thái |
| Giữ hàng trước 15 phút, nay 5 phút | Cùng kiểu timestamp nhưng consumer hết hạn bất ngờ | Cam kết TTL, test giá trị biên và kế hoạch thay đổi |
| Replay POST giờ tạo ID mới | JSON và HTTP status có thể vẫn hợp lệ | Test idempotency nhiều bước |
| Danh sách chuyển từ thứ tự theo ngày mới nhất sang thứ tự bất định | Consumer có thể bỏ sót khi phân trang | Test thứ tự, cursor và điều kiện đồng thời |
| `404` giờ dùng cho trường hợp hết hàng | Consumer hiểu nhầm không tồn tại SKU | Pact/SCC cho tình huống lỗi có mã nghiệp vụ |
| Thêm enum `PARTIALLY_RESERVED` | Một số consumer dùng switch exhaustive và không nhận giá trị mới | Kiểm tra client thực tế, quản lý phiên bản/feature negotiation |

Không nên kết luận “không có breaking change” chỉ vì công cụ so sánh OpenAPI không phát hiện đổi schema. Các điều khoản về đơn vị, side effect, trạng thái hoặc thứ tự phải được review như một phần hợp đồng.

Với Pact Broker, `can-i-deploy` giúp kiểm tra bằng chứng tương thích của những phiên bản consumer/provider có hợp đồng và kết quả verification được ghi nhận. Nó không tự phát hiện các cam kết ngữ nghĩa chưa được mã hóa thành interaction hoặc test. Khi thay đổi hành vi, cập nhật tình huống kiểm thử trước hoặc cùng lúc với triển khai, xác minh những consumer liên quan và quản lý thời gian chuyển đổi nếu cần.

## 10. Quy trình đưa cam kết ngữ nghĩa vào CI/CD

Một quy trình thực tế cho nhóm Java/Spring:

1. **Chọn cam kết từ mã consumer và quyết định nghiệp vụ.** Xác định các trường được đọc, các nhánh xử lý theo status và các hành vi có tác động phụ.
2. **Viết thỏa thuận có thể kiểm tra.** Ghi tiền điều kiện, request, response, hậu điều kiện, phạm vi áp dụng và chính sách lỗi. Tránh các mô tả mơ hồ như “phải hợp lệ”, “retry an toàn”.
3. **Tạo fixture và provider state cô lập.** Chuẩn bị database test, idempotency storage, dữ liệu tenant và thời gian giả lập khi cần. Mỗi test phải có thể chạy độc lập.
4. **Mã hóa từng interaction.** Với Pact, consumer test tạo Pact và provider verification chạy trên ứng dụng provider; với SCC, lưu contract và chạy generated provider tests, đồng thời xuất bản stub cho consumer.
5. **Bổ sung test stateful.** Với invariant liên quan nhiều request, side effect, thứ tự, quyền truy cập hoặc concurrency, chạy integration/scenario test thích hợp.
6. **Gắn kết quả với phiên bản.** Publish Pact và verification result theo commit/build; hoặc version contract/stub artifact SCC. Đảm bảo pipeline tham chiếu đúng phiên bản sẽ triển khai.
7. **Chặn thay đổi phá vỡ chưa được xử lý.** Dùng `can-i-deploy` cho luồng Pact phù hợp, kiểm tra schema cho API công khai và áp dụng các cổng kiểm thử nghiệp vụ liên quan.
8. **Quan sát sau triển khai.** Theo dõi mã lỗi bất thường, hành vi retry, tỷ lệ thất bại, idempotency conflict và phản hồi từ consumer để phát hiện những cam kết còn thiếu.

Cần thiết kế test có khả năng chạy lại: tạo state xác định, dọn dẹp dữ liệu, không phụ thuộc thứ tự test, không dùng đồng hồ hệ thống thật cho assertion chính xác từng mili giây, và không gọi dịch vụ ngoài có side effect trong mọi lần build.

Đối với API bên thứ ba không tham gia provider verification, contract test ở client chỉ chứng minh adapter phù hợp với fixture hoặc kỳ vọng của bạn. Khi đó, dùng thêm tài liệu của vendor, schema validation, sandbox test an toàn và monitoring để phát hiện sai khác từ provider thực tế.

## 11. Những sai lầm thường gặp

**Đồng nhất contract với JSON Schema.** Schema có thể bắt lỗi thiếu trường hoặc sai kiểu nhưng không chứng minh ý nghĩa đơn vị, trạng thái và tác động phụ. Cần mô tả riêng cam kết nghiệp vụ.

**Dùng matcher quá lỏng.** `integerType` hoặc `stringType` trên mọi field giúp giảm test thất bại giả nhưng có thể che lỗi thực. Với các giá trị quyết định luồng xử lý, nên dùng exact value hoặc matcher ràng buộc phù hợp.

**Chỉ kiểm thử một giá trị đại diện.** Test `quantity=0` không chứng minh `quantity=-1` bị từ chối. Cần chia miền dữ liệu thành các lớp tương đương và trường hợp biên, có test tương ứng với rủi ro.

**Đặt tiền điều kiện không ổn định.** Nếu tồn kho bị pipeline khác thay đổi, assertion `availableRemaining=3` sẽ lúc đúng lúc sai. Cô lập state và tránh chạy song song trên cùng fixture mutable.

**Nhầm phản hồi API với hậu điều kiện.** `201 Created` và body `RESERVED` không tự chứng minh dữ liệu đã được giữ. Với cam kết có side effect, cần kiểm tra trạng thái lưu trữ hoặc API quan sát độc lập.

**Dùng thứ tự interaction Pact để chứng minh hành vi nhiều bước.** Provider verification thường xác minh các interaction độc lập, mỗi interaction có state riêng. Quan hệ qua các lần gọi cần scenario test có thứ tự rõ ràng.

**Bỏ qua rủi ro từ thời gian và xử lý đồng thời.** Test với một request không phát hiện race condition giữa hai request giữ cùng lô hàng. Các invariant về tính nguyên tử cần concurrency test được thiết kế riêng.

**Đổi ý nghĩa mà giữ nguyên version.** Nếu ý nghĩa của `status`, `amount` hoặc quy tắc retry thay đổi, consumer có thể hỏng dù schema không đổi. Phải review thay đổi ngữ nghĩa, công bố chính sách versioning và kế hoạch migration.

## 12. Checklist trước khi công bố một hợp đồng

- [ ] Mỗi trường quan trọng có ý nghĩa, đơn vị và quy tắc vắng mặt/null rõ ràng.
- [ ] Có định nghĩa giá trị hợp lệ, trường hợp biên và quan hệ giữa các trường.
- [ ] HTTP status và mã lỗi nghiệp vụ có ý nghĩa nhất quán trong từng tình huống.
- [ ] Các trạng thái hợp lệ và chuyển trạng thái đã được diễn đạt cụ thể.
- [ ] Tác động phụ khi thành công, thất bại và retry đã được thống nhất.
- [ ] Idempotency có phạm vi khóa, thời hạn và cách xử lý xung đột rõ ràng nếu được hỗ trợ.
- [ ] Quy tắc thời gian, thứ tự và nhất quán được công bố nếu consumer phụ thuộc.
- [ ] Dữ liệu đa tenant và quyền truy cập được kiểm thử ở lớp phù hợp.
- [ ] Pact/SCC interaction kiểm tra những gì quan sát được qua request/response.
- [ ] Những invariant nhiều bước hoặc stateful có integration/scenario test bổ sung.
- [ ] Provider state và fixture đủ cô lập để test chạy lại ổn định.
- [ ] Contract và verification result hoặc stub được gắn với phiên bản có thể truy vết.
- [ ] Mọi thay đổi ngữ nghĩa được đánh giá như một breaking change tiềm năng, kể cả khi schema không đổi.

Một hợp đồng tốt mô tả được *consumer có thể tin vào điều gì* khi gọi provider. Kiểu dữ liệu chỉ bảo đảm hình dạng thông điệp; cam kết ngữ nghĩa bảo đảm cách diễn giải và kết quả của tương tác. Trong thực hành với Pact, Pact Broker và Spring Cloud Contract, hãy mã hóa các kỳ vọng cụ thể tại ranh giới API, rồi dùng kiểm thử stateful và các lớp kiểm thử khác để chứng minh những quy tắc mà một request/response đơn lẻ không thể xác nhận.
