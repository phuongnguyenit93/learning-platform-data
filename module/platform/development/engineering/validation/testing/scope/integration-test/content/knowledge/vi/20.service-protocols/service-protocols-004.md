# Khả năng tương thích dữ liệu khi client và server khác phiên bản

> **Chương:** Giao thức dịch vụ  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học dùng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để kiểm chứng giao thức khi nhiều phiên bản ứng dụng cùng tồn tại trên CI và trong quá trình triển khai.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa **backward compatibility**, **forward compatibility** và **full compatibility** theo góc nhìn **writer/reader của dữ liệu**, không nhầm với tên gọi “server cũ” hay “client mới”.
2. Vẽ và kiểm thử **ma trận phiên bản client × server**, đặc biệt hai cặp khó: client V1 ↔ server V2 và client V2 ↔ server V1.
3. Xác định khi nào thay đổi HTTP/JSON là mở rộng an toàn; phát hiện lỗi do thêm field bắt buộc, bỏ field cũ, đổi kiểu, đổi enum hoặc **đổi ý nghĩa mà không đổi schema**.
4. Giải thích các nguyên tắc tiến hóa **Protobuf/gRPC**, **Avro/Kafka**, JSON Schema/OpenAPI và chính sách schema registry.
5. Thiết kế integration test chạy **HTTP server thật** với JUnit/Spring Boot/PostgreSQL Testcontainers, dùng DTO của client cũ để giải mã response của server mới; bổ sung HTTP stub kiểm tra client mới đọc server cũ.
6. Kiểm tra quan hệ giữa **serialization**, **hành vi nghiệp vụ**, **transaction đã commit**, **event schema** và **read model** sau khi nâng cấp.
7. Thiết kế quy trình **expand–migrate–contract**, canary/rolling rollout, điều kiện deprecation, consumer-driven contract và test compatibility trong CI.
8. Tạo fixture/version matrix rõ ràng, dùng correlation ID/idempotency key, không chia sẻ dữ liệu giữa các bài test chạy song song.

## 1. Bài toán thực tế: client và server không nâng cấp cùng lúc

Giả sử `Order API` đang có phiên bản V1:

```http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{
  "requestId": "cc5903a3-3b86-414e-b7b9-6c331c255019",
  "sku": "BOOK-1",
  "quantity": 2
}
```

Response V1:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /orders/726f55b7-8ac1-4e3a-8ae6-e410a2858304

{
  "orderId": "726f55b7-8ac1-4e3a-8ae6-e410a2858304",
  "requestId": "cc5903a3-3b86-414e-b7b9-6c331c255019",
  "sku": "BOOK-1",
  "quantity": 2,
  "amountMinor": 3000,
  "currency": "USD",
  "status": "CREATED"
}
```

Đội phát triển muốn V2 bổ sung theo dõi vận chuyển. V2 trả thêm các field:

```json
{
  "orderId": "726f55b7-8ac1-4e3a-8ae6-e410a2858304",
  "requestId": "cc5903a3-3b86-414e-b7b9-6c331c255019",
  "sku": "BOOK-1",
  "quantity": 2,
  "amountMinor": 3000,
  "currency": "USD",
  "status": "CREATED",
  "schemaVersion": 2,
  "trackingCode": null
}
```

Nhìn sơ qua, đây chỉ là **thêm field**. Tuy nhiên trong giai đoạn rolling deployment vẫn tồn tại:

- Ứng dụng mobile V1 chưa cập nhật, gọi server V2.
- Một pod server V1 chưa được thay thế, nhận request từ client V2.
- Consumer Kafka V1 còn chạy, đọc event OrderCreated do producer V2 phát.
- Consumer V2 khởi động lại và **replay event V1** đã nằm trong Kafka log.
- Database được migration trước, trong khi một phần application V1 còn đọc/ghi schema cũ.

Nếu client V1 từ chối mọi JSON có field lạ, `schemaVersion` sẽ phá việc giải mã. Nếu client V2 mặc định có `trackingCode` trong mọi response, nó sẽ lỗi khi gặp server V1. Nếu V2 đổi `amountMinor` từ **tổng đã thanh toán** sang **giá trước chiết khấu**, client cũ có thể parse thành công nhưng đưa ra quyết định kinh doanh sai.

**Một lần release không đồng nghĩa tất cả thành phần được cập nhật đồng thời.** Integration test phải kiểm chứng những tổ hợp phiên bản thật sự có thể giao tiếp với nhau.

## 2. Trước hết, xác định ai viết dữ liệu và ai đọc dữ liệu

Các thuật ngữ “backward” và “forward” trở nên mơ hồ nếu không xác định **writer** và **reader**.

| Thuật ngữ theo schema/data evolution | Ai tạo dữ liệu? | Ai phải đọc thành công? | Ví dụ |
| --- | --- | --- | --- |
| **Backward-compatible** | Writer **cũ** | Reader **mới** | Client V2 đọc JSON response từ server V1 |
| **Forward-compatible** | Writer **mới** | Reader **cũ** | Client V1 đọc JSON response từ server V2 |
| **Full-compatible** | Cả writer cũ và mới | Cả reader cũ và mới | Hai chiều nói trên đều an toàn |
| **Transitive-compatible** | Nhiều thế hệ lịch sử | Reader/writer theo toàn bộ phạm vi version được quy định | Consumer V5 vẫn đọc được message V1 trong Kafka |

**Định nghĩa phải gắn với chiều dòng dữ liệu.** Trên HTTP response, **server là writer** và **client là reader**. Nhưng trên HTTP request, **client là writer** và **server là reader**; vì thế hai bên đổi vai trò.

Một tài liệu API đôi khi gọi “server V2 backward-compatible” khi nó còn phục vụ client V1. Đó là cách nói phổ biến ở cấp **hệ thống**, nhưng ở chiều **response JSON** theo bảng trên là tình huống **old reader đọc new writer** (forward data compatibility). Khi lập test, hãy ghi tổ hợp rõ ràng thay vì chỉ một nhãn.

### 2.1. Ma trận kiểm thử HTTP

| Server | Client | Điều đang kiểm tra | Rủi ro chính |
| --- | --- | --- | --- |
| V1 | V1 | Baseline cũ | Hợp đồng V1 vẫn đúng |
| V2 | V2 | Baseline mới | Tính năng mới và contract V2 |
| **V2** | **V1** | **Client cũ dùng server mới** | Field mới, enum mới, content type mới, đổi semantics |
| **V1** | **V2** | **Client mới dùng server cũ** | Field mới bị thiếu, server không nhận request mới, endpoint chưa tồn tại |

Với mỗi ô, cần kiểm tra **hai chiều**: request mà client gửi và response mà server trả.

### 2.2. Compatibility không phải một thuộc tính tuyệt đối

Một thay đổi có thể:

- Tương thích về **JSON syntax**, nhưng không tương thích với DTO client strict.
- Tương thích về **schema**, nhưng sai **ý nghĩa nghiệp vụ**.
- Tương thích với client V1, nhưng không tương thích với client V0.
- Tương thích khi trả 200, nhưng phá client khi trả **400/404/409** với body lỗi mới.
- Tương thích trên một server instance, nhưng không tương thích khi request đi vào pod V1/V2 xen kẽ.
- Tương thích với protobuf binary nhưng không tương thích khi payload đi qua JSON gateway/transformer làm mất unknown fields.

Vì vậy không chỉ viết trong pull request “đã thêm field nên backward compatible”. Hãy xác định **loại dữ liệu**, **chiều đọc**, **các phiên bản hỗ trợ** và **hành vi cần giữ**.

## 3. Phân tách bốn lớp hợp đồng

Một giao thức dịch vụ không chỉ có danh sách field. Nên phân tích theo bốn lớp:

| Lớp | Những điều ràng buộc | Ví dụ lỗi |
| --- | --- | --- |
| **Transport/protocol** | URL/method, HTTP status, media type, headers; hoặc gRPC service/method | Client cũ chỉ hiểu 201, server mới trả 202 |
| **Structural/schema** | Required/optional, kiểu, enum, field number, schema version | Server mới trả `amountMinor` dạng chuỗi thay vì số |
| **Semantic/business** | Ý nghĩa, đơn vị đo, state transition, idempotency, điều kiện hoàn tất | Cùng field integer nhưng chuyển từ minor units sang major units |
| **Operational/temporal** | Retry, timeout, thứ tự event, eventual consistency, rollout, retention | Consumer V2 replay event V1 không có field mới |

Một JSON response parse được chưa chắc bảo đảm HTTP status hoặc semantic. Một gRPC message deserialize được chưa chắc consumer hiểu enum mới. Một Kafka event qua schema registry chưa chắc business projection còn đúng.

**Kết luận kiểm thử:** schema validation là **điều kiện cần** cho nhiều dạng tương thích, không phải bằng chứng đầy đủ cho cả hệ thống.

## 4. HTTP/JSON: thay đổi nào có thể an toàn, thay đổi nào nguy hiểm?

### 4.1. Bảng phân loại thay đổi

| Thay đổi từ V1 → V2 | Có thể tương thích? | Điều kiện bắt buộc |
| --- | --- | --- |
| Thêm field **tùy chọn** trong response | Thường có thể | Client cũ chấp nhận unknown fields; client mới chịu được server cũ thiếu field |
| Thêm field **bắt buộc** trong request | Thường là breaking | Server V2 vẫn chấp nhận V1 request hoặc có versioned endpoint |
| Thêm field tùy chọn trong request | Có thể | Server V1 bỏ qua field mới **hoặc** client V2 không gửi khi gặp V1 |
| Xóa/đổi tên field response mà client V1 dùng | Breaking | Giữ alias/field cũ trong thời gian chuyển tiếp |
| Đổi kiểu number → string | Thường breaking | Có bộ chuyển đổi/contract version rõ |
| Thêm giá trị enum vào field cũ | Có rủi ro lớn | Client cũ có nhánh unknown/fallback an toàn |
| Đổi nghĩa tiền từ minor sang major units | **Breaking về semantics** | Field/version mới, migration logic, test nghiệp vụ |
| Bổ sung endpoint mới | Thường không phá endpoint cũ | Không đổi routing/security của đường cũ |
| Thêm yêu cầu auth scope bắt buộc | Có thể breaking | Client cũ được migrate/quản lý quyền tương thích |
| Đổi error status/body | Có thể breaking | Các client cũ xử lý được cả error contract |
| Thay `Content-Type` của response | Có thể breaking | Negotiation hoặc versioned media type |
| Biến field null thành field luôn vắng | Có thể breaking | Client đã biết cả hai semantics |

Từ “thường” trong bảng là có chủ đích. Không có quy tắc “thêm field luôn an toàn” nếu client đã khóa schema bằng `additionalProperties: false` hoặc deserializer không chấp nhận unknown properties.

### 4.2. Old reader phải quyết định cách xử lý unknown fields

Ví dụ client V1 được thiết kế để bỏ qua field mới:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderV1(
        String orderId,
        String requestId,
        String sku,
        int quantity,
        long amountMinor,
        String currency,
        String status
) {}
```

Client này có thể đọc response V2 có thêm `schemaVersion` và `trackingCode` mà không vỡ parser.

Ngược lại, nếu client V1 dùng Jackson với `FAIL_ON_UNKNOWN_PROPERTIES` bật và DTO không cho phép extra field, việc thêm `schemaVersion` có thể khiến client ném lỗi deserialize ngay khi nhận HTTP 201. Chính vì thế cần chạy **mã client V1 thực**, không suy đoán từ code V2.

**Lưu ý:** `@JsonIgnoreProperties(ignoreUnknown=true)` chỉ xử lý unknown fields. Nó **không** biến field cũ bị xóa, sai type hoặc sai ngữ nghĩa thành hợp lệ. Với trường bắt buộc, cần validation riêng sau deserialize.

### 4.3. New reader phải xử lý missing field

Client V2 có thể có DTO:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderV2(
        String orderId,
        String requestId,
        String sku,
        int quantity,
        long amountMinor,
        String currency,
        String status,
        Integer schemaVersion,
        String trackingCode
) {}
```

Khi đọc response V1, hai field mới `schemaVersion` và `trackingCode` có thể là `null`. Client V2 cần policy rõ:

- Nếu `trackingCode` chưa có, hiển thị “Chưa có thông tin vận chuyển” hoặc trạng thái được thiết kế; **không** tự giả định đã giao hàng.
- Nếu `schemaVersion` thiếu, biết đây có thể là V1 theo contract; không coi thiếu version là dữ liệu hỏng khi V1 còn được hỗ trợ.
- Với field mới dạng primitive `int`/`boolean`, một số mapper có thể đưa về 0/false khi missing, khiến “không biết” bị hiểu thành một giá trị có nghĩa. Ưu tiên wrapper/optional representation khi absence có ý nghĩa riêng.

**Ràng buộc quan trọng:** `null`, field vắng và empty string không nhất thiết tương đương. API cần định nghĩa trường hợp nào hợp lệ cho mỗi phiên bản.

### 4.4. Không thêm field bắt buộc vào request quá sớm

Giả sử server V2 bổ sung yêu cầu bắt buộc:

```json
{
  "requestId": "...",
  "sku": "BOOK-1",
  "quantity": 2,
  "deliveryPreference": "PICKUP"
}
```

Client V1 không biết `deliveryPreference` và vẫn gửi request cũ. Nếu server V2 trả 400 vì thiếu field, cặp **client V1 → server V2** đã vỡ.

Phương án có thể chấp nhận:

- V2 server xem field mới là **optional** trong cửa sổ tương thích.
- Áp dụng một default **có nghĩa nghiệp vụ được chấp thuận**, ví dụ `deliveryPreference=PICKUP` chỉ khi đó thực sự là contract.
- Dùng endpoint/media type V2 riêng cho hành vi bắt buộc mới, vẫn phục vụ V1.
- Chờ telemetry xác nhận client V1 đã rời hệ thống rồi mới bỏ hỗ trợ.

Không đặt default tùy tiện chỉ để schema validator xanh. Default có thể ảnh hưởng giao hàng, phí, pháp lý hoặc quyền của người dùng.

## 5. Compatibility về dữ liệu số, enum và thời gian

### 5.1. Số tiền: cùng JSON number nhưng có thể mất dữ liệu

`amountMinor` trong ví dụ có nghĩa **số nguyên theo minor units**. Các vấn đề thường gặp:

- Java `long` có thể chứa giá trị lớn hơn phạm vi số nguyên chính xác thường gặp trong JavaScript (`2^53 - 1`).
- JSON number không mang scale/currency policy; client có thể hiểu `3000` là 3000 USD thay vì 30.00 USD.
- Đổi sang decimal dollars hoặc nhân/chia 100 mà giữ nguyên tên field là **semantic breaking change**.
- Chuyển `long` sang `int` có thể overflow trong client cũ.
- Dùng `double` cho tiền có thể gây lỗi rounding/precision.

Khi giới hạn và đối tượng client yêu cầu, có thể định nghĩa amount bằng **decimal string có quy tắc** hoặc cấu trúc `{currency, minorUnits}`, nhưng việc chuyển representation cần versioning/test của cả hai phía.

### 5.2. Enum: không phải client nào cũng có “UNKNOWN”

Giả sử V1 định nghĩa:

```text
status = CREATED | CANCELLED
```

V2 thêm `SHIPPED` vào **cùng field**. Một client cũ dùng:

```java
switch (status) {
    case CREATED -> renderCreated();
    case CANCELLED -> renderCancelled();
    default -> throw new IllegalStateException("Unknown status");
}
```

có thể fail khi gặp giá trị mới, mặc dù JSON Schema V2 hợp lệ. Nếu client V1 map enum Java trực tiếp, Jackson có thể ném lỗi trước cả `switch`.

Các cách thiết kế:

- Cung cấp **fallback/unknown handling** ở consumer khi trạng thái không quyết định hành động nguy hiểm.
- Nếu trạng thái mới thay đổi bản chất workflow, version endpoint/field thay vì âm thầm mở rộng enum.
- Tách `status` ổn định của order khỏi `fulfillmentState` mới nếu domain cho phép.
- Test cả trường hợp unknown enum ở **client cũ**; không tự kết luận “thêm enum là additive nên safe”.

Không mặc định map một trạng thái lạ thành `CREATED` hoặc `AUTHORIZED`: như vậy có thể gây sai nghiệp vụ hoặc lỗ hổng quyền.

### 5.3. Timestamp, timezone và precision

Giả sử V1 trả:

```json
{"createdAt":"2026-12-12T08:00:00Z"}
```

V2 đổi sang:

```json
{"createdAt":1797062400000}
```

Đây là thay đổi type/đơn vị, thường breaking. Ngay cả khi đều là chuỗi ISO-8601, thay timezone offset, precision (milliseconds/nanoseconds), hoặc semantics “thời điểm tạo” thành “thời điểm cập nhật” vẫn có thể phá logic client.

Test nên parse thời gian theo contract, xác minh timezone/độ chính xác/khoảng hợp lý và các quan hệ nghiệp vụ, thay vì so nguyên chuỗi có thể đổi cách định dạng vô hại. Khi field version cũ còn được dùng, không thay semantics âm thầm.

### 5.4. ID và tính tương thích cross-language

Không giả định UUID text, numeric database ID và Protobuf `int64` được các ngôn ngữ xử lý giống nhau. JavaScript có giới hạn integer precision; Go/Java/C# có kiểu unsigned/signed khác; gRPC JSON mapping có quy tắc biểu diễn 64-bit integer riêng.

Khi API có nhiều ngôn ngữ client, compatibility matrix cần ít nhất một consumer đại diện mỗi runtime quan trọng, hoặc một bộ contract fixtures dùng chung với parser thật.

## 6. Content negotiation và versioned protocol

Không phải mọi thay đổi cần tạo `/v2`, nhưng cần chiến lược rõ ràng khi không thể giữ tương thích tại cùng endpoint.

### 6.1. Version theo URL

```http
GET /v1/orders/726f55b7-8ac1-4e3a-8ae6-e410a2858304
GET /v2/orders/726f55b7-8ac1-4e3a-8ae6-e410a2858304
```

Ưu điểm: rõ tuyến đường, tách response contract. Nhược điểm: cần duy trì nhiều endpoint, tránh phân tách nghiệp vụ sai lệch.

### 6.2. Version theo media type

```http
GET /orders/726f55b7-8ac1-4e3a-8ae6-e410a2858304 HTTP/1.1
Accept: application/vnd.example.order.v2+json
```

Nếu server hỗ trợ nhiều representation theo `Accept`, response có thể cần `Vary: Accept` để cache không trộn hai phiên bản. Test phải kiểm tra:

- `Content-Type` tương ứng với representation trả về.
- Unsupported `Accept` dẫn đến kết quả negotiation đã công bố (thường 406 nếu không thể tạo representation).
- Client V1 và V2 không nhận sai schema qua cache/CDN.
- Security headers, error body và status vẫn đúng theo contract từng version.

### 6.3. Version theo schema/event type

Với Kafka/gRPC, version có thể gắn với schema ID, namespace, service method hoặc event type. **Một con số trong field `schemaVersion` không tự tạo compatibility**; code serializer và consumer vẫn phải hỗ trợ hai dạng dữ liệu theo định nghĩa.

**Nguyên tắc:** Khi thay đổi representation không thể được client cũ đọc an toàn, hãy **cung cấp ranh giới version rõ ràng**, chứ không ép client cũ tự đoán từ body.

## 7. Hợp đồng ví dụ V1 và V2 của Order API

Để làm bài integration test, thống nhất contract minh họa:

### 7.1. V1

- `POST /orders` nhận `requestId` UUID, `sku` và `quantity` nguyên dương.
- Phản hồi `201 Created`, header `Location: /orders/{orderId}`, `Content-Type: application/json`.
- Body gồm `orderId`, `requestId`, `sku`, `quantity`, `amountMinor`, `currency`, `status`.
- `amountMinor = quantity × catalog.unit_price_minor` tại thời điểm chốt đơn, với currency policy minh họa USD.
- `status=CREATED` nghĩa là order đã được commit theo hợp đồng API đồng bộ.

### 7.2. V2 tương thích có chủ đích

- Giữ request V1 hợp lệ; thêm `clientNote` **tùy chọn** nếu cần.
- Giữ mọi field V1, không đổi name, type hoặc ý nghĩa.
- Thêm `schemaVersion=2` cho representation V2.
- Thêm `trackingCode` tùy chọn; chưa có mã vận chuyển thì `null` hoặc absent theo contract.
- Không tự ý đổi `status=CREATED` sang nghĩa “đã nhận xử lý nhưng chưa lưu”.
- Nếu cần workflow accepted bất đồng bộ, giới thiệu response `202` theo một contract/version rõ thay vì thay đổi bất ngờ semantics của 201.
- Không tự tạo Kafka `OrderCreated` trước khi DB commit rồi dùng header/schema để che lỗi nghiệp vụ.

### 7.3. Chốt ma trận expected

| Cặp | Input | Output | Kỳ vọng |
| --- | --- | --- | --- |
| Client V1 → Server V1 | Request V1 | Response V1 | Baseline pass |
| **Client V1 → Server V2** | Request V1 | Response V2 thêm field | V1 decoder bỏ unknown, core fields và nghiệp vụ giữ nguyên |
| **Client V2 → Server V1** | Request chỉ dùng field V1 | Response V1 thiếu field mới | V2 decoder coi tracking chưa biết, không crash |
| Client V2 → Server V2 | Request V1 hoặc V2 tùy chọn | Response V2 | Tính năng mới hoạt động theo hợp đồng |

**Kịch bản breaking phải bị phát hiện:** Client V2 gửi `clientNote` đến server V1 mà server V1 dùng strict JSON schema và không chấp nhận field lạ. Cần khả năng phát hiện phiên bản, không gửi field mới, hoặc endpoint V2 riêng. Không giả định server V1 hỗ trợ một field chưa từng công bố.

## 8. JUnit: client V1 giải mã response từ server V2 thật

### 8.1. Đặt ranh giới test

Bài sau dùng:

- Spring Boot 3.2+, Java 17+, Spring MVC/RestClient, Jackson, JUnit Jupiter và AssertJ.
- `@SpringBootTest(RANDOM_PORT)` để mở **HTTP server V2 thật**, không chỉ gọi controller method.
- PostgreSQL Testcontainers qua `@ServiceConnection`; migration của ứng dụng tạo schema.
- Một **DTO V1** viết độc lập theo contract đã phát hành để mô phỏng decoder phía client cũ.
- Fixture `catalog_items` có giá `1500` minor units cho SKU riêng; service V2 tạo order `quantity=2` với `amountMinor=3000`.
- Dữ liệu được cleanup theo `requestId`/SKU sau test.

**Giới hạn:** Đây là code mẫu kiểm thử cho một ứng dụng có Order API/migration đúng contract ở mục 7. Nó không tự cung cấp service/controller/repository, cũng không khẳng định một SDK V1 thực sự tương đương DTO mẫu. Để đảm bảo tương thích release, cần chạy **client artifact V1 thật** khi có thể.

### 8.2. Test class minh họa

```java
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.ActiveProfiles;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@ActiveProfiles("integration")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderMixedVersionHttpIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    // Contract client V1: không có schemaVersion/trackingCode.
    @JsonIgnoreProperties(ignoreUnknown = true)
    record LegacyOrderV1(
            String orderId,
            String requestId,
            String sku,
            int quantity,
            long amountMinor,
            String currency,
            String status
    ) {}

    @Test
    void v1ReaderCanConsumeRealV2ServerResponse()
            throws Exception {
        UUID requestId = UUID.randomUUID();
        String sku = "SKU-IT-" + UUID.randomUUID();

        jdbc.update("""
                INSERT INTO catalog_items (sku, unit_price_minor)
                VALUES (?, ?)
                """, sku, 1500L);

        try {
            // V1 request: KHÔNG gửi field clientNote của V2.
            ResponseEntity<String> response = http.postForEntity(
                    "/orders",
                    Map.of(
                            "requestId", requestId.toString(),
                            "sku", sku,
                            "quantity", 2),
                    String.class);

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);
            assertThat(response.getHeaders().getContentType())
                    .isNotNull();
            assertThat(response.getHeaders().getContentType()
                    .isCompatibleWith(MediaType.APPLICATION_JSON))
                    .isTrue();
            assertThat(response.getBody()).isNotBlank();

            // Bằng chứng V2 có representation mở rộng.
            JsonNode v2Body = mapper.readTree(response.getBody());
            assertThat(v2Body.path("schemaVersion").asInt())
                    .isEqualTo(2);

            // Cùng payload, đọc bằng DTO V1 (bỏ unknown fields).
            LegacyOrderV1 v1 = mapper.readValue(
                    response.getBody(), LegacyOrderV1.class);

            UUID orderId = UUID.fromString(v1.orderId());
            assertThat(v1.requestId())
                    .isEqualTo(requestId.toString());
            assertThat(v1.sku()).isEqualTo(sku);
            assertThat(v1.quantity()).isEqualTo(2);
            assertThat(v1.amountMinor()).isEqualTo(3000L);
            assertThat(v1.currency()).isEqualTo("USD");
            assertThat(v1.status()).isEqualTo("CREATED");

            // Không chỉ parse được: Location và DB phải nhất quán.
            assertThat(response.getHeaders().getLocation())
                    .isNotNull();
            assertThat(response.getHeaders().getLocation().getPath())
                    .isEqualTo("/orders/" + orderId);

            Map<String, Object> stored = jdbc.queryForMap("""
                    SELECT quantity, amount_minor, currency, status
                    FROM orders
                    WHERE id = ? AND request_id = ? AND sku = ?
                    """, orderId, requestId, sku);

            assertThat(((Number) stored.get("quantity")).intValue())
                    .isEqualTo(2);
            assertThat(((Number) stored.get("amount_minor")).longValue())
                    .isEqualTo(3000L);
            assertThat(stored.get("currency")).isEqualTo("USD");
            assertThat(stored.get("status")).isEqualTo("CREATED");
        } finally {
            jdbc.update("""
                    DELETE FROM orders WHERE request_id = ?
                    """, requestId);
            jdbc.update("""
                    DELETE FROM catalog_items WHERE sku = ?
                    """, sku);
        }
    }
}
```

### 8.3. Đọc đúng ý nghĩa của bài test

Bài này chứng minh:

1. Client gửi một **request V1** vẫn được server V2 hiểu.
2. Server V2 trả đúng HTTP 201/JSON và representation có extension `schemaVersion`.
3. Một decoder mang **hợp đồng DTO V1** bỏ qua field mới, vẫn đọc đúng các field cốt lõi.
4. `amountMinor`, currency, request ID, status và Location không bị thay nghĩa/giá trị.
5. PostgreSQL thật có row sau response theo contract đồng bộ, không chỉ một response được mock.

**Điều bài test chưa chứng minh:** binary/SDK V1 đang chạy ngoài đời giống hệt DTO test, server V1 vẫn hoạt động với client V2, Kafka consumer cũ còn đọc được event mới, hay ứng dụng đã phục vụ đúng gateway/TLS production.

### 8.4. Transaction và fixture quan trọng hơn vẻ ngoài test

- `@ServiceConnection` cho PostgreSQL cần Spring Boot 3.1+ và dependencies tương ứng. Tùy phiên bản, có thể dùng `@DynamicPropertySource` với JDBC URL/credentials.
- Schema phải do migration thật tạo trước khi test chạy; nếu JPA có dùng `ddl-auto=validate`, Hibernate không được tạo thay schema đang cần kiểm tra.
- Không gắn `@Transactional` vào JUnit method rồi tin rằng server HTTP sẽ rollback. `RANDOM_PORT` xử lý trong thread/transaction độc lập.
- Fixture catalog được insert/commit trước HTTP request. Cleanup cần bổ sung outbox/foreign key nếu schema thực có bảng phụ thuộc.
- Một background relay/consumer có thể thêm side effect sau response; test này chỉ bao trùm HTTP + DB theo setup. Nếu có relay, cần test profile cô lập và kiểm soát cleanup.
- Nếu ứng dụng chuyển sang 202 xử lý async, assert DB ngay sau response là một **contract khác**; phải chuyển sang polling/tracking và kiểm tra trạng thái cuối.

## 9. JUnit: client V2 đọc response V1 từ HTTP stub

Đối với hướng ngược lại, chạy **client V2** nhưng cấu hình provider là một HTTP server phát payload V1. Ví dụ sử dụng WireMock chạy cổng động.

### 9.1. Lý do dùng stub và giới hạn của nó

Không cần chạy lại toàn bộ hệ thống V1 cho mỗi unit-level compatibility check. WireMock đủ để xác minh decoder/HTTP client V2 xử lý được **fixture response V1 đã công bố**.

Tuy nhiên, WireMock **không** chứng minh artifact V1 thật đang triển khai có response đúng fixture. Với những release quan trọng, thêm bài test dùng server image/artifact V1 hoặc contract được sinh/xác nhận từ V1.

### 9.2. Một test độc lập cho consumer V2

```java
import java.util.UUID;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.github.tomakehurst.wiremock.WireMockServer;

import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.assertj.core.api.Assertions.assertThat;

class NewConsumerReadsOldServerContractTest {

    @JsonIgnoreProperties(ignoreUnknown = true)
    record OrderV2(
            String orderId,
            String requestId,
            String sku,
            int quantity,
            long amountMinor,
            String currency,
            String status,
            Integer schemaVersion,
            String trackingCode
    ) {}

    final ObjectMapper mapper = new ObjectMapper();

    @Test
    void v2ConsumerAcceptsV1Representation()
            throws Exception {
        WireMockServer oldServer = new WireMockServer(
                com.github.tomakehurst.wiremock.core.WireMockConfiguration
                    .wireMockConfig().dynamicPort());
        oldServer.start();

        UUID orderId = UUID.randomUUID();
        UUID requestId = UUID.randomUUID();

        try {
            oldServer.stubFor(get(
                    urlEqualTo("/orders/" + orderId))
                .willReturn(okJson("""
                        {
                          "orderId":"%s",
                          "requestId":"%s",
                          "sku":"BOOK-1",
                          "quantity":2,
                          "amountMinor":3000,
                          "currency":"USD",
                          "status":"CREATED"
                        }
                        """.formatted(orderId, requestId))));

            String json = RestClient.create(
                    oldServer.baseUrl())
                .get()
                .uri("/orders/{id}", orderId)
                .retrieve()
                .body(String.class);

            OrderV2 decoded = mapper.readValue(
                    json, OrderV2.class);

            assertThat(decoded.orderId())
                    .isEqualTo(orderId.toString());
            assertThat(decoded.amountMinor())
                    .isEqualTo(3000L);
            assertThat(decoded.status())
                    .isEqualTo("CREATED");

            // V1 không hứa có những field V2.
            assertThat(decoded.schemaVersion()).isNull();
            assertThat(decoded.trackingCode()).isNull();

            oldServer.verify(1, getRequestedFor(
                    urlEqualTo("/orders/" + orderId)));
        } finally {
            oldServer.stop();
        }
    }
}
```

### 9.3. Không che lỗi bằng default sai

Nếu client V2 có logic:

```java
String status = decoded.trackingCode() == null
        ? "DELIVERED"
        : "IN_TRANSIT";
```

thì việc **giải mã V1 thành công** vẫn dẫn đến kết quả nghiệp vụ sai. Một test tốt cần assert **trạng thái downstream/UI/decision logic**, chẳng hạn “không có trackingCode nghĩa là chưa có dữ liệu theo dõi”, thay vì chỉ assert `decoded.trackingCode()==null`.

### 9.4. Client mới gửi request cho server cũ

Response fixture trong test ở trên không kiểm tra khả năng server V1 **chấp nhận request V2**. Nếu V2 client luôn gửi `clientNote` vào `POST`, V1 server có thể trả 400 khi schema strict.

Cần thêm request compatibility test:

- Nếu client biết server đang ở V1, không gửi `clientNote`.
- Nếu server V1 đã được công bố bỏ qua unknown input fields, chứng minh điều đó bằng server V1/contract thật.
- Nếu hai bên không thể tương thích, dùng endpoint V2 và giữ V1 cho client cũ.

Đừng suy từ “new client đọc old response” thành “new client gọi old server an toàn ở mọi operation”.

## 10. Test âm cho những thay đổi không tương thích

Một suite tốt cần **bắt được phá vỡ hợp đồng có chủ đích**. Các ví dụ:

### 10.1. Client V1 strict từ chối field mới

```java
record StrictOrderV1(
    String orderId, String requestId, String sku,
    int quantity, long amountMinor, String currency,
    String status
) {}

ObjectMapper strictMapper = new ObjectMapper()
    .enable(com.fasterxml.jackson.databind.DeserializationFeature
            .FAIL_ON_UNKNOWN_PROPERTIES);

// Khi V2 JSON chứa schemaVersion, strictMapper có thể
// ném UnrecognizedPropertyException cho StrictOrderV1.
```

Không cần làm cho bài compatibility pass bằng cách tắt tất cả validation toàn cục mà chưa thống nhất policy consumer. Nếu client thật là strict, đó chính là **breaking change cần phát hiện**.

### 10.2. New required input khiến old request fail

Dùng request fixture V1, gọi server V2 và assert đúng status theo hợp đồng. Nếu V2 bỗng trả 400 do `deliveryPreference` bị yêu cầu bắt buộc, case phải fail dù OpenAPI V2 mô tả field required hợp lệ.

### 10.3. Mất field hoặc đổi kiểu

Tạo response V2 thử nghiệm không có `amountMinor` hoặc đổi thành `"3000"`. Contract test cần phát hiện điều này trước khi consumer cũ crash. Jackson có thể có coercion ở một số config, nên nếu contract yêu cầu **numeric JSON**, dùng JSON Schema/JsonNode assertion hoặc bật deserialization strict để không bị coercion che lỗi.

### 10.4. Same schema nhưng đổi nghĩa

Giữ `amountMinor:3000` dạng số, nhưng đổi nguồn tính từ “tổng tiền sau khuyến mãi” sang “tổng trước khuyến mãi”. Type assertion vẫn xanh. Cần fixture có promotion/tax và semantic oracle độc lập xác định kết quả.

### 10.5. Unknown enum trong consumer cũ

Đọc response V2 có `status="READY_FOR_PICKUP"` bằng client V1 strict enum parser. Nếu không có fallback an toàn, breaking test phải fail. Nếu đã định nghĩa fallback `UNKNOWN`, xác minh **logic nghiệp vụ không thực hiện hành động sai**, ví dụ không tự giao hàng.

## 11. Protobuf/gRPC: binary compatibility không giống JSON

Protocol Buffers thường lưu trường bằng **field number** thay vì tên JSON. Các thay đổi có thể tương thích ở wire format nhưng vẫn sai business semantics.

### 11.1. V1 message

```proto
syntax = "proto3";

package orders.v1;

message OrderCreated {
  string order_id = 1;
  int64 amount_minor = 2;
  string currency = 3;
  string status = 4;
}
```

### 11.2. Mở rộng tương đối an toàn ở V2

```proto
syntax = "proto3";

package orders.v1;

message OrderCreated {
  string order_id = 1;
  int64 amount_minor = 2;
  string currency = 3;
  string status = 4;

  optional string tracking_code = 5;

}
```

Các nguyên tắc:

1. **Giữ field number** của các trường đang dùng. Không đổi nghĩa số `2` từ `amount_minor` sang `tax_minor`.
2. Khi loại bỏ field đã phát hành, nên đánh dấu số field đã xóa là `reserved` (và tên nếu cần) để tránh tái sử dụng số cũ cho nghĩa mới. Không tự đánh dấu những số chưa từng dùng là “đã xóa” nếu không có lịch sử schema.
3. Thêm field mới với **number chưa dùng**; khi consumer cũ không biết field đó, parser binary thường có thể bỏ qua hoặc bảo toàn unknown fields theo runtime/luồng xử lý.
4. Không dựa vào unknown-field preservation khi message đi qua JSON conversion, mapping sang DTO khác hoặc các thao tác tái tạo message: unknown fields có thể bị mất.
5. `optional` trong proto3 cho presence semantics rõ hơn trường scalar mặc định; nếu V1 không có field, consumer V2 phải biết cách xử lý `hasTrackingCode()`/absence theo API được sinh.
6. Đổi field type, wire type, field number, repeated/singular, oneof hoặc service method cần phân tích compatibility riêng; không suy từ cú pháp `proto3` rằng mọi thay đổi đều safe.

### 11.3. Thêm enum value vẫn có rủi ro

Giả sử message status dùng enum Protobuf thay vì string. Binary parser của runtime mới/cũ có cách biểu diễn unknown enum values khác nhau. Client có thể parse nhưng switch/exhaustiveness không biết trạng thái mới.

Đừng mặc định unknown enum tương đương `CREATED`. Test với **generated code của cả version cũ và mới** nếu enum đóng vai trò quyết định trạng thái.

### 11.4. gRPC method/service compatibility

Một server V2 thêm RPC method mới thường không buộc client V1 phải dùng method đó, nhưng:

- Xóa/đổi tên service hoặc RPC mà client V1 gọi là breaking.
- Đổi request/response message nghĩa vụ cũ có thể phá dù endpoint RPC giữ nguyên.
- Đổi authentication metadata, deadline, error/status code mapping có thể phá ứng dụng.
- Streaming flow thay đổi (unary → streaming, thứ tự, kết thúc) không phải một thay đổi field additive đơn giản.

Test nên sử dụng **gRPC client/stub được generate từ proto V1** để gọi **server V2 thật** qua channel, kiểm tra metadata, payload, deadline và status. Một unit test chỉ gọi service implementation trong JVM chưa kiểm tra HTTP/2/gRPC framing/serialization.

### 11.5. Ma trận gRPC test

| Tình huống | Client/stub | Server | Kỳ vọng |
| --- | --- | --- | --- |
| Legacy RPC | Generated V1 | V2 live gRPC | Method vẫn tồn tại, message cũ parse đúng |
| New RPC | Generated V2 | V1 | Fail có chủ đích hoặc feature-detection/fallback, không assume method tồn tại |
| Message field thêm | Generated V1 | V2 | Không parse sai field cũ |
| Old message replay | Generated V2 | Payload V1 | New optional field absent, semantics rõ |
| Unknown enum | Generated V1 | V2 | Fallback/error an toàn theo domain |
| Metadata/auth thay đổi | V1 | V2 | Không vô tình nâng scope/từ chối client cũ ngoài policy |

## 12. Avro/Kafka: writer schema và reader schema

Đối với Kafka, producer và consumer không nhất thiết chạy cùng version, và dữ liệu V1 có thể còn nằm trong topic **sau khi** tất cả service đã nâng V2.

### 12.1. Avro writer/reader resolution

Schema V1:

```json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "example.orders",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amountMinor", "type": "long"},
    {"name": "currency", "type": "string"}
  ]
}
```

Schema V2 thêm field có default:

```json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "example.orders",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amountMinor", "type": "long"},
    {"name": "currency", "type": "string"},
    {"name": "trackingCode", "type": ["null", "string"],
     "default": null}
  ]
}
```

**Hai phép kiểm tra khác nhau:**

- **Writer V1 → Reader V2:** writer không có `trackingCode`, reader V2 có thể dùng `default:null` khi schema resolution áp dụng đúng. Đây là **backward data compatibility**.
- **Writer V2 → Reader V1:** reader không có `trackingCode` nên có thể bỏ qua field không cần thiết trong writer schema. Đây là **forward data compatibility**.

Với Avro, thứ tự trong union và default cần tuân thủ quy tắc schema; ví dụ `["null","string"]` với default `null` được chọn để dễ hiểu. Đừng copy thói quen “missing field luôn tự = null” cho mọi kiểu schema hoặc JSON DTO.

**Quan trọng:** Avro decoding dùng **writer schema** và **reader schema** theo cơ chế serialization/registry phù hợp. Không thể chỉ dùng JSON text parse rồi khẳng định Avro schema resolution đã hoạt động.

### 12.2. Compatibility mode của schema registry

Một schema registry thường hỗ trợ policy dạng:

| Policy | Cách hiểu theo writer/reader | Phạm vi |
| --- | --- | --- |
| `BACKWARD` | Reader mới đọc được writer của version trước theo công cụ | Thường kiểm tra một version trước |
| `FORWARD` | Reader cũ đọc được writer mới | Thường kiểm tra một version trước |
| `FULL` | Hai hướng | Thường kiểm tra một version trước |
| `BACKWARD_TRANSITIVE` | Reader mới đọc mọi version lịch sử thuộc phạm vi | Toàn lịch sử theo registry |
| `FORWARD_TRANSITIVE` | Mọi reader lịch sử đọc được writer mới | Toàn lịch sử theo registry |
| `FULL_TRANSITIVE` | Hai hướng với các version liên quan trong lịch sử | Toàn lịch sử theo registry |

Tên policy và chính xác các quy tắc kiểm tra có thể khác theo **schema type, registry implementation và configuration**. Một schema được báo compatible vẫn có thể phá client vì thay đổi semantics, enum, retry behavior hoặc event key.

### 12.3. Phép kiểm tra quan trọng với event replay

Giả sử hôm nay consumer V2 deploy và Kafka topic còn event V1 do retention/replay:

```text
2025-12: Producer V1 ghi OrderCreated V1
2026-12: Consumer V2 chạy lại offset cũ
       -> phải đọc event V1, không đòi trackingCode
       -> phải cập nhật read model đúng
```

Một test chỉ publish **event V2 mới** rồi để consumer V2 đọc thành công không kiểm tra replay của event V1. Cần fixture/serialized bytes V1 được lưu theo contract, gửi vào Kafka Testcontainers và dùng **consumer V2 thật**, rồi assert read model/DB sau khi hội tụ.

### 12.4. Đúng schema chưa đủ đúng business

Nếu event V2 vẫn có:

```json
{"orderId":"...","amountMinor":3000,"currency":"USD"}
```

nhưng `amountMinor` đổi nghĩa sang **tổng trước giảm giá**, schema registry có thể vẫn báo compatible. Ledger consumer V1 sẽ ghi sai tiền.

Integration test cần oracle độc lập, ví dụ fixture giá, giảm giá, thuế và transaction source; đối chiếu event với dữ liệu authoritative **và** business rule, không chỉ so hai bản sao của cùng số tiền sai.

### 12.5. Key và partition cũng là contract

Một producer V2 đổi Kafka key từ `orderId` sang `customerId` có thể giữ nguyên value schema nhưng đổi partitioning/ordering, làm consumer xử lý sai thứ tự. Vì vậy cần test:

- Topic name, message key, event type/schema ID.
- Event ID và idempotency key.
- Thứ tự theo aggregate khi workflow phụ thuộc.
- Consumer xử lý duplicate khi Kafka delivery theo at-least-once.
- Correlation ID và trace metadata ở headers theo policy.

Value schema compatibility **không** đủ để bảo đảm ordering và idempotency.

## 13. Chạy hai phiên bản trên một database: expand–migrate–contract

HTTP/Protobuf/Kafka tương thích nhưng database migration sai vẫn có thể làm rollout thất bại.

### 13.1. Expand

Thay vì đổi hoặc xóa cột ngay, bổ sung một cột mới tương thích:

```sql
ALTER TABLE orders
    ADD COLUMN tracking_code VARCHAR(120);
```

Trong giai đoạn này:

- Server V1 vẫn có thể đọc/ghi các cột cũ.
- Server V2 bắt đầu ghi `tracking_code` khi có.
- Cột mới **nullable** để những row V1 không bị fail.
- ORM mapping và SQL query của code V1 phải được kiểm chứng thật trên schema mới; không mặc định mọi `SELECT *` và stored procedure đều chịu được thay đổi.

### 13.2. Migrate

Nếu chuyển sang một representation mới:

1. Có thể dual-read hoặc dual-write trong một thời gian theo thiết kế.
2. Backfill dữ liệu cũ từ nguồn đáng tin.
3. Dùng metric/schema query kiểm tra tỷ lệ null và dữ liệu không hợp lệ.
4. Chạy application V1 và V2 với schema đã expand, kiểm tra cả hai đọc/ghi đúng.
5. Giữ invariant business về amount, status, idempotency và outbox.

Với tiền tệ hoặc trạng thái, **không backfill giá trị tùy ý** chỉ để thỏa `NOT NULL`.

### 13.3. Contract

Chỉ khi không còn application/consumer cũ cần field/schema cũ, mới thực hiện bước phá tương thích như xóa cột, đổi enum/ràng buộc, loại endpoint hoặc bỏ fallback.

Việc “đã deploy server V2” không chứng minh mọi mobile app/consumer/rolling pod V1 đã biến mất. Dùng telemetry, cam kết hỗ trợ version và kế hoạch deprecation được công bố.

### 13.4. Bài test database upgrade

Ma trận:

| DB schema | Application | Điều cần xác minh |
| --- | --- | --- |
| V1 | App V1 | Baseline |
| **Expanded V2** | **App V1** | Old app vẫn đọc/ghi schema mới |
| Expanded V2 | App V2 | New app đọc old rows có tracking null |
| Expanded V2 | App V1 và V2 đồng thời | Không phá request/transaction của nhau |
| Contracted V3 | App V2 | Hành vi mới đúng |
| Contracted V3 | App V1 | **Không còn là tổ hợp được hỗ trợ** khi giai đoạn deprecation đã kết thúc |

Flyway/Liquibase Testcontainers test nên chạy **migration thật**, không tự tạo bảng đúng hình dạng rồi coi tương thích. Nếu cần rolling compatibility, test với **artifact/schema thực của các bản đang hỗ trợ**.

## 14. Transaction và asynchronous messaging trong rollout

```mermaid
flowchart LR
    C1["Client V1"] --> LB["Gateway / load balancer"]
    C2["Client V2"] --> LB
    LB --> S1["Server V1"]
    LB --> S2["Server V2"]
    S1 --> DB[("PostgreSQL<br/>schema expanded")]
    S2 --> DB
    S2 --> O["Transactional outbox"]
    O --> K["Kafka<br/>events V1/V2"]
    K --> R1["Consumer V1"]
    K --> R2["Consumer V2"]
    R1 --> P[("Read model")]
    R2 --> P
```

Mỗi ranh giới có một tập compatibility cần giữ:

- **HTTP request:** client V1 phải còn được server V2 hiểu.
- **HTTP response:** client V1 phải đọc được response server V2.
- **Database:** server V1/V2 cùng thao tác được trên schema expanded.
- **Outbox payload:** event cũ và mới deserialize được theo policy.
- **Kafka replay:** consumer V2 đọc event V1 còn lưu trên topic.
- **Consumer semantics:** consumer V1 không hiểu nhầm event V2 thành trạng thái khác.
- **Read model:** idempotency và versioned update không tạo duplicate/corrupt state.

Một test API trả 201 và row DB tồn tại **không** chứng minh consumer V1 đọc được Kafka event V2. Một schema registry compatible result **không** chứng minh transaction order/outbox có atomicity đúng. Phải chọn test đúng ranh giới.

### 14.1. Thứ tự release giúp giảm rủi ro

Một chiến lược phổ biến:

1. Đưa migration **expand** (schema mới nhưng code cũ vẫn chạy).
2. Nâng cấp reader/consumer để chấp nhận cả dữ liệu cũ và mới.
3. Nâng cấp writer/server để phát dữ liệu/field mới khi được phép.
4. Theo dõi tỷ lệ client/consumer cũ; bảo đảm khả năng rollback application.
5. Backfill/validate dữ liệu; sau cửa sổ hỗ trợ mới triển khai **contract**.

Đây không phải một thứ tự tuyệt đối cho mọi hệ thống, nhưng phần quan trọng là **consumer phải sẵn sàng trước khi producer phát nội dung mà consumer cũ không hiểu**, hoặc phải có versioned channel.

### 14.2. Retry và idempotency xuyên phiên bản

Client V1 và V2 đều có thể gửi lại cùng `requestId` nếu timeout. Server V1/V2 phải thống nhất semantics của idempotency key, tránh:

- V1 ghi order, V2 nhận replay và ghi order thứ hai.
- V2 thay format key khiến V1 coi là request mới.
- Outbox event V1/V2 cùng phát cho một business operation.
- Consumer cũ/new đồng thời áp dụng side effect trùng vào cùng read model.

Test concurrency có thể gửi hai request cùng key qua hai server version và assert **một business effect cuối**, không nhất thiết một HTTP attempt. Khi cần trục này, phải có hai instance/server version thật hoặc một môi trường staging được kiểm soát; một MockMvc test đơn lẻ không chứng minh được.

## 15. Consumer-driven contract và kiểm thử phiên bản chéo

### 15.1. Vì sao không chỉ diff hai OpenAPI files?

OpenAPI diff có thể chỉ ra field/type/required/status/media type thay đổi. Nhưng nó không biết:

- Client V1 đang dùng deserializer strict hay lenient.
- Client V1 có switch enum không có default an toàn.
- Application V2 đã đổi semantics của `amountMinor`.
- Retry/transaction/idempotency có giữ nguyên không.
- Server V2 triển khai đúng OpenAPI hay chỉ file spec được cập nhật.
- Consumer Kafka V1 thật còn parse được bytes V2 hay không.

Do đó kết hợp **spec compatibility** với **executable contract tests**.

### 15.2. Consumer-driven contracts

Công cụ như Pact có thể lưu những tương tác mà consumer cần:

- Request method/path/headers/body.
- Response status/headers/body.
- Required fields, type và matcher cho field động.
- Những nhánh lỗi mà client thật xử lý.

Trong CI producer V2, chạy contract đã được consumer V1 công bố. Tuy nhiên một contract example không tự bao phủ toàn bộ enum, state machine, DB transaction hoặc tất cả consumer version. Cần phối hợp contract tests với integration tests cho invariants quan trọng.

### 15.3. Compatibility fixtures phải độc lập

Một fixture đáng tin:

```text
contracts/
  http/
    order-v1-created.json
    order-v2-created.json
    order-v1-error.json
  events/
    order-created-v1.avro-bytes
    order-created-v2.avro-bytes
  proto/
    old-order-created.bin
    new-order-created.bin
```

Cây thư mục trên **chỉ là ví dụ tổ chức dữ liệu test**, không phải yêu cầu tạo thêm file trong nhiệm vụ worker này.

Fixture phải được review, gắn với version contract đã phát hành, không được tự sinh lại hoàn toàn bằng **server V2** rồi dùng làm “bằng chứng V1”. Làm vậy có thể khiến hai phía cùng sai mà test vẫn pass.

### 15.4. Không mock cả hai phía

Nếu chỉ mock V1 client và mock V2 server trong cùng bài test, ta chưa chứng minh implementation nào thật sự tương thích. Chọn ít nhất một bên là implementation thật:

- **V2 server thật + V1 client artifact/DTO cố định**.
- **V2 client thật + V1 server artifact hoặc verified stub**.
- **V2 producer thật + V1 consumer code/serializer**.
- **V2 consumer thật + persisted V1 event bytes**.

Trường hợp bắt buộc tương thích runtime sâu, ưu tiên cả hai bên là **artifact đã build từ version riêng**, chạy với server/container thật theo test matrix.

## 16. Thiết kế CI matrix và quản lý chi phí

### 16.1. Gợi ý các tầng test

| Tầng | Công cụ/môi trường | Phát hiện được | Khi chạy |
| --- | --- | --- | --- |
| Static API/schema diff | OpenAPI/JSON Schema/Proto/Avro compatibility checker | Thay đổi cấu trúc rõ ràng | Mỗi PR |
| Serialization tests | Jackson, Avro, Protobuf generated code nhiều version | Decode/encode/missing fields/unknown enum | Mỗi PR |
| Consumer contract | Pact/fixture verified từ client V1 | V2 server giữ hành vi client V1 cần | Mỗi PR release API |
| HTTP cross-version | V2 Spring server + V1 client, V2 client + V1 stub/server | Transport, status, JSON, headers, auth | Mỗi PR quan trọng |
| DB compatibility | PostgreSQL Testcontainers + Flyway/Liquibase | Schema expanded hoạt động với code cũ/mới | Khi đổi migration |
| Kafka compatibility | Kafka Testcontainers + producer/consumer V1/V2 | Event decode, topic/key, semantic, replay | Khi đổi event |
| Rolling deployment test | Hai version app đồng thời + shared DB/broker test | Race, request routing, idempotency | Nightly/release |
| Sandbox provider | Provider thật có credential test | Auth/quota/schema thực | Pipeline kiểm soát |
| Staging canary | Hạ tầng giống production | Deployment/version coexistence | Trước rollout lớn |

Không cần chạy mọi tổ hợp trong mọi PR nếu quá đắt. Nhưng phải có chính sách “**minimum supported client/server version**” rõ ràng; không tự bỏ test V1 chỉ vì V2 đã là latest.

### 16.2. Ma trận quyết định theo mức độ rủi ro

Ví dụ:

```text
Client versions supported: V1, V2
Server versions during rollout: V1, V2

Required:
  C1 -> S2   (old client survives new server)
  C2 -> S1   (new client tolerates old server)
  C2 -> S2   (new functionality)
  C1 -> S1   (old baseline)

Kafka:
  P2 -> C1   (new producer, old consumer)
  P1 -> C2   (old events/replay, new consumer)
```

Nếu tổ chức không cho phép client V2 gọi server V1, cần thực thi điều đó bằng **routing/feature gate/capability negotiation**, không để request đi vào pod V1 ngẫu nhiên rồi coi lỗi là “ngoài phạm vi”.

### 16.3. Trace và security khi mixed-version

- `X-Correlation-Id` hoặc trace context giúp nối log hai phiên bản trong cùng request.
- Không tự thay đổi tên auth header, token audience hoặc scope trong V2 mà không có lộ trình migration client.
- Với W3C `traceparent`, outbound span có thể có span-id khác inbound dù thuộc cùng trace; test kiểm quan hệ, không so byte-for-byte.
- Không forward bearer token sang dịch vụ khác chỉ để giữ compatibility.
- Logs/contract fixtures không được chứa token thật, PII hoặc secret.
- Ghi version của caller/callee trong telemetry theo policy; không tin version string từ nguồn không xác thực để quyết định security.

### 16.4. Fixture và cleanup

- PostgreSQL Testcontainers dùng schema/migration thật, business ID/`requestId` riêng cho mỗi test.
- Nếu HTTP server chạy `RANDOM_PORT`, dữ liệu server commit không tự rollback bởi `@Transactional` trên JUnit method.
- Kafka Testcontainers cần topic, consumer group, event ID và offset strategy phù hợp; dùng correlation để không đọc nhầm message của test khác.
- WireMock server dùng dynamic port; reset stub history giữa test methods.
- Không `TRUNCATE` database dùng chung, xóa topic của runner khác hoặc bật port cứng trên CI.
- Test có deadline/polling cho eventual consistency, không `Thread.sleep` tùy ý.

## 17. Chẩn đoán lỗi compatibility: từ triệu chứng đến nguyên nhân

| Triệu chứng | Khả năng nguyên nhân | Bằng chứng cần xem |
| --- | --- | --- |
| V1 mobile nhận 201 nhưng crash JSON | Extra field + strict deserializer | Raw schema phiên bản, exception V1 decoder |
| Client V2 gọi server V1 nhận 400 | Client gửi field/validation mới | Request V2 vs OpenAPI V1, server logs |
| V1 client đọc amount sai ×100 | Đổi đơn vị/semantic | Contract money, fixture giá, DB authoritative |
| V1 client crash vì enum SHIPPED | Enum set mở rộng, không có unknown fallback | DTO/parser V1 và state machine |
| Cache trả nhầm representation V1/V2 | `Vary`/cache key/Accept thiếu | Response Content-Type, Vary, cache headers |
| gRPC nhận UNIMPLEMENTED | Client gọi RPC chưa có ở server cũ | Service descriptor và version routing |
| Protobuf decode xong thiếu field | Field absent/default hoặc bị transform mất unknown | Wire bytes và generated client version |
| Avro consumer V2 không replay V1 | New reader thiếu default/schema resolution sai | Writer V1 schema, reader V2 schema |
| Schema registry compatible nhưng ledger sai | Đổi semantic của amount/status | Independent business oracle |
| Server V1 không start sau migration | Drop/rename cột quá sớm | Migration history và V1 SQL |
| Kafka consumer lỗi lúc rollout | Producer V2 phát field/enum/key mới | Raw event/version, old consumer logs |
| Duplicate order sau retry giữa pods | Idempotency key semantics thay đổi | DB unique constraint, request correlation |
| Test pass riêng nhưng fail CI song song | Fixture/schema/topic cùng namespace | Test IDs, DB/container lifecycle |
| 201 trả trước khi commit | Changed HTTP/transaction semantics | Server transaction trace + DB query sau response |
| Error response parse sai | V2 đổi body lỗi/status/content type | Contract fixture cho 4xx/5xx |

**Cách phân tích:** Bắt đầu từ **cặp phiên bản thực** và **chiều request/response**, sau đó xác định lỗi tại transport, schema, semantic hay runtime. Không sửa “ignore unknown” ở client nếu bug thật là **thay đổi ý nghĩa giá tiền**.

## 18. Bài tập thực hành: Enrollment API qua ba phiên bản

**Bối cảnh:** Nền tảng học tập có `Enrollment API`, PostgreSQL, outbox và Kafka.

Hợp đồng V1:

```json
{
  "enrollmentId": "c984ee55-4526-4332-ae5d-b610d6037e13",
  "learnerId": "learner-42",
  "courseId": "course-7",
  "state": "ENROLLED"
}
```

V2 muốn thêm:

```json
{
  "enrollmentId": "c984ee55-4526-4332-ae5d-b610d6037e13",
  "learnerId": "learner-42",
  "courseId": "course-7",
  "state": "ENROLLED",
  "schemaVersion": 2,
  "completionDeadline": null
}
```

V3 dự kiến đổi `state=ENROLLED` thành `state=ACTIVE` và đổi trường `courseId` thành `programId`.

### 18.1. Phân loại thay đổi

| Thay đổi | Có khả năng tương thích? | Lý do |
| --- | --- | --- |
| V2 thêm `schemaVersion` | Có điều kiện | Client V1 phải chịu được extra field |
| V2 thêm `completionDeadline` optional | Có điều kiện | Client V2 phải chịu được server V1 không có field |
| V3 bỏ `courseId` | Breaking | Client V1/V2 còn dùng `courseId` |
| V3 đổi `state=ACTIVE` | Breaking hoặc rủi ro lớn | Enum V1/V2 không hiểu ACTIVE; semantics cần thống nhất |
| V3 thay `courseId` bằng `programId` nhưng cùng string | **Breaking semantic** | Entity tham chiếu có ý nghĩa khác, dù type vẫn string |

### 18.2. Yêu cầu thực hành

1. Viết DTO/decoder V1, V2 (Java/Jackson hoặc runtime đang dùng).
2. Tạo test **V1 decoder đọc V2 response**; kiểm tra field cũ/giá trị không đổi.
3. Tạo test **V2 decoder đọc V1 response**; `completionDeadline` absent được xử lý an toàn.
4. Dùng Spring Boot `RANDOM_PORT` + PostgreSQL Testcontainers gọi `POST /enrollments` với request V1, query dữ liệu sau commit.
5. Đối với V3, thiết kế một lộ trình deprecation **giữ field cũ** trong giai đoạn chuyển tiếp hoặc endpoint V3 riêng.
6. Mô tả event `EnrollmentCreated` V1/V2 bằng Avro hoặc Protobuf; kiểm tra event cũ được consumer mới đọc.
7. Thử enum `ACTIVE` với consumer V1; kiểm tra fallback/error an toàn thay vì map thành ENROLLED mù quáng.
8. Dùng Kafka Testcontainers và consumer thật khi muốn chứng minh read model, không chỉ JSON Schema pass.
9. Viết ma trận client V1/V2/V3 × server V1/V2/V3, đánh dấu chính xác tổ hợp **được hỗ trợ** trong mỗi giai đoạn rollout.
10. Cập nhật tiêu chí CI để không cho writer V3 phát message phá consumer V1 khi consumer V1 vẫn đang chạy.

### 18.3. Bảng lời giải gợi ý

| Kịch bản | Kỳ vọng |
| --- | --- |
| Client V1 + Server V2 | Parse được trường cũ; không thay state semantics |
| Client V2 + Server V1 | Không có deadline không gây crash/hiểu nhầm đã hoàn tất |
| Client V1 + Server V3 giữ field cũ | Chỉ pass nếu enum/meaning vẫn hợp lệ với V1 |
| Client V1 + Server V3 bỏ field cũ | Fail compatibility; cần versioned endpoint |
| Consumer V2 replay Kafka event V1 | Decode và cập nhật read model đúng theo event V1 |
| Consumer V1 đọc event V2 | Chỉ pass nếu schema và semantics đều còn hợp lệ |
| Server V1 trên DB expanded | Khởi động và ghi/đọc enrollment V1 thành công |
| Hai request cùng idempotency key qua V1/V2 | Chỉ một enrollment/business effect cuối |
| Server V3 trả 202 thay 201 | Chỉ hợp lệ nếu đó là contract/version được công bố, client chịu được |
| Unknown enum từ V3 | Không được tự coi là thành công/hoàn tất |

### 18.4. Câu hỏi tự đánh giá

1. **Backward data compatibility nghĩa là gì?** Reader mới đọc dữ liệu writer cũ theo phạm vi phiên bản đã công bố.
2. **Client V1 đọc server V2 có phải backward data compatibility không?** Theo chiều HTTP response, đó là **old reader đọc new writer**, tức forward data compatibility.
3. **Vì sao thêm field tùy chọn chưa chắc an toàn?** Client cũ có thể strict reject unknown properties.
4. **Vì sao default `false` hoặc `0` cho field mới có thể nguy hiểm?** Có thể đánh đồng missing/unknown với một giá trị nghiệp vụ thật.
5. **Vì sao thay `amountMinor` từ tiền nhỏ nhất sang tiền lớn là breaking dù giữ JSON number?** Vì client hiểu sai giá trị và có thể ghi sổ/thanh toán sai.
6. **Vì sao Protobuf không được reuse field number?** Vì decoder cũ có thể giải thích bytes của field mới như field cũ sai nghĩa.
7. **Vì sao Avro V2 reader cần default khi thêm field?** Để có giá trị khi đọc writer V1 vốn không ghi field đó, theo schema resolution.
8. **FULL compatibility có chứng minh semantic compatibility không?** Không; registry/schema checks không biết toàn bộ business invariants.
9. **Vì sao cần test consumer V2 replay message V1?** Kafka retention/reprocessing giữ dữ liệu lịch sử sau khi producer đã nâng cấp.
10. **Vì sao DB migration phải mở rộng trước rồi mới xóa field cũ?** Để app cũ và mới có thể cùng chạy trong giai đoạn rollout.
11. **Một V2 client dùng V1 server cần kiểm tra gì ngoài response?** Request body V2 gửi sang V1, auth, status/errors, missing fields và business behavior.
12. **Một test với DTO V1 tự viết có chứng minh artifact mobile V1 thật không?** Chưa hoàn toàn; nên test SDK/binary cũ hoặc consumer contract được phát hành/verify.
13. **HTTP 201 có bảo đảm Kafka consumer xong không?** Không, phải kiểm chứng outbox/broker/consumer theo từng ranh giới.
14. **Khi nào cần một versioned endpoint mới?** Khi không thể giữ semantics/representation an toàn cho các client đang được hỗ trợ.

## 19. Checklist trước khi kết luận hai phiên bản tương thích

- [ ] Tôi ghi rõ **client version, server version, writer, reader và chiều request/response**.
- [ ] Có ma trận hỗ trợ V1/V2 với hai cặp quan trọng: old client/new server và new client/old server.
- [ ] Tôi không nhầm backward/forward theo dữ liệu với “server mới tương thích client cũ” theo ngôn ngữ product.
- [ ] Request V1 vẫn được server V2 nhận khi contract còn hỗ trợ.
- [ ] Client V1 đọc response V2 thật, xử lý unknown fields theo policy.
- [ ] Client V2 đọc response V1, xử lý missing/null/default không sai nghiệp vụ.
- [ ] HTTP status, headers, Content-Type, media type negotiation và error responses vẫn ổn định hoặc có version rõ.
- [ ] Required fields, enum values, numeric representation, currency, timestamp và ID semantics được kiểm tra.
- [ ] Không đổi âm thầm đơn vị, ý nghĩa của field, state machine hoặc thời điểm cam kết 201/202.
- [ ] Nếu dùng Protobuf, field numbers cũ giữ nguyên, deleted numbers được reserved theo lịch sử, unknown enum được xử lý có chủ đích.
- [ ] Nếu dùng Avro/Kafka, kiểm tra cả writer V1/reader V2 và writer V2/reader V1 theo supported matrix.
- [ ] Schema registry compatibility mode và phạm vi transitive được thiết lập đúng, không dùng nó thay semantic assertions.
- [ ] Event key/topic/order/idempotency/correlation không đổi tùy tiện chỉ vì value schema compatible.
- [ ] Consumer mới có test replay event cũ còn lưu trong Kafka.
- [ ] PostgreSQL thật đã chạy migration và server V1/V2 hoạt động trên schema expanded khi rollout cần.
- [ ] Contract migration chỉ diễn ra sau khi các phiên bản cũ được ngừng hỗ trợ theo kế hoạch.
- [ ] HTTP test dùng server/HTTP client thực hoặc fixture được verify; không mock cả hai bên rồi kết luận compatibility.
- [ ] Test có oracle nghiệp vụ độc lập cho tiền, trạng thái, số lượng và transaction.
- [ ] HTTP live test query DB sau commit; không dựa vào `@Transactional` JUnit để rollback dữ liệu server.
- [ ] Messaging test đợi downstream bằng deadline/correlation; không suy từ outbox row rằng consumer đã xong.
- [ ] Fixture gắn version, được review và không tự sinh lại toàn bộ từ implementation mới.
- [ ] CI có nguồn artifact/client/schema V1 đã phát hành được giữ lại để đối chiếu.
- [ ] Test song song có business ID, Redis/Kafka namespace và cleanup riêng; không xóa dữ liệu shared.
- [ ] Logging/trace không lộ token, PII hoặc dữ liệu nhạy cảm.
- [ ] Báo cáo failure chỉ rõ tổ hợp phiên bản và lỗi transport/schema/semantic/runtime.
- [ ] Quy trình release có telemetry/deprecation trước khi bỏ compatibility.
- [ ] Kết luận nêu rõ **những phiên bản thực sự đã thử**, không chỉ ghi “compatible”.

## Ghi nhớ

**Tương thích dữ liệu là một quan hệ giữa writer và reader theo chiều dữ liệu, không phải nhãn gắn chung cho một API.** Client cũ cần đọc được server mới; client mới cần xử lý server cũ; consumer mới cần replay event lịch sử; application cũ cần sống được trong giai đoạn database schema đã mở rộng. Thêm field có thể an toàn nếu người đọc chịu được unknown/missing, nhưng đổi enum, đơn vị tiền, ý nghĩa trạng thái hoặc transaction boundary có thể phá nghiệp vụ dù JSON/Protobuf/Avro vẫn giải mã được. Hãy kiểm thử bằng **ma trận phiên bản chéo**, sử dụng HTTP/gRPC/Kafka client thật hoặc contract fixture đã kiểm chứng, kết hợp **JUnit, Spring TestContext, PostgreSQL/Kafka Testcontainers, transaction, idempotency và polling có deadline**. Chỉ kết luận tương thích khi cả **cấu trúc, ngữ nghĩa và tác dụng phụ tại các ranh giới được hỗ trợ** đều đúng trong CI.
