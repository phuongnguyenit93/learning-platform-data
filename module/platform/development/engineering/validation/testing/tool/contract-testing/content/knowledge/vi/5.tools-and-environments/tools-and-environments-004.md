# Vai trò của OpenAPI, JSON Schema, AsyncAPI và công cụ kiểm tra đặc tả

Trong hệ thống Java/Spring có nhiều consumer và provider, câu hỏi “hai bên có tương thích hay không?” không thể trả lời chỉ bằng một file mô tả API hoặc một bài test gọi endpoint. **Đặc tả** giúp hai bên thống nhất hình dạng, giao thức và khả năng của giao diện; **kiểm thử hợp đồng** biến những thỏa thuận cần thiết thành các phép kiểm tra có thể chạy; **công cụ kiểm tra đặc tả** giúp phát hiện lỗi định nghĩa và thay đổi phá vỡ tương thích từ sớm.

Ba loại đặc tả xuất hiện thường xuyên trong công việc này là:

- **OpenAPI:** mô tả giao diện HTTP API, gồm endpoint, phương thức, tham số, request, response, status code, header và các lựa chọn bảo mật.
- **JSON Schema:** mô tả cấu trúc và ràng buộc của dữ liệu JSON, có thể dùng độc lập hoặc làm thành phần schema của các đặc tả giao tiếp.
- **AsyncAPI:** mô tả giao tiếp bất đồng bộ và hướng thông điệp, gồm kênh, thao tác gửi/nhận, message, payload và các thông tin về giao thức/broker.

Trong module thực hành contract testing bằng Pact, Pact Broker và Spring Cloud Contract, cả ba giúp cung cấp ngôn ngữ thiết kế và nguồn dữ liệu cho quá trình kiểm tra. Chúng không thay thế trực tiếp consumer test, provider verification, stub hoặc kiểm thử trạng thái nghiệp vụ.

## 1. Phân biệt đặc tả, hợp đồng và bằng chứng kiểm thử

Cần phân biệt bốn đối tượng liên quan nhưng không đồng nhất:

| Đối tượng | Nó nói lên điều gì? | Ví dụ |
|---|---|---|
| **Đặc tả (specification)** | API hoặc message được thiết kế/công bố như thế nào | `openapi.yaml`, JSON Schema của reservation, `asyncapi.yaml` |
| **Hợp đồng tương tác** | Consumer thực sự phụ thuộc vào request/response hoặc message nào | Pact interaction “giữ 2 đơn vị SKU-451 khi còn hàng” |
| **Kiểm tra đặc tả** | File đặc tả có hợp lệ, rõ ràng và không vi phạm quy ước không | OpenAPI validator, Spectral, JSON Schema validator, AsyncAPI parser |
| **Xác minh triển khai** | Ứng dụng thật có đáp ứng điều đã mô tả không | Pact provider verification, test sinh bởi Spring Cloud Contract, HTTP conformance test |

Ví dụ một OpenAPI khai báo rằng `POST /api/reservations` có thể trả `201` với JSON chứa `reservationId` kiểu chuỗi. File đó **chưa chứng minh** Spring Boot thực sự trả `201`, càng chưa chứng minh hệ thống có giữ hàng thành công.

Ngược lại, một Pact test kiểm tra đúng một interaction `201` chỉ chứng minh interaction đã mô tả được thực hiện đúng bởi phiên bản provider được xác minh. Nó **chưa chứng minh mọi endpoint** đều khớp OpenAPI, mọi nhánh lỗi đều được kiểm tra, hoặc xử lý đồng thời và idempotency đúng.

Một cách nhìn tổng quát:

```mermaid
flowchart TD
    A[Đặc tả API/message] --> B[Lint và kiểm tra cấu trúc]
    A --> C[Kiểm tra schema của dữ liệu mẫu]
    A --> D[Phân tích thay đổi tương thích]
    E[Consumer implementation] --> F[Consumer contract test / stub test]
    F --> G[Hợp đồng tương tác]
    G --> H[Provider verification]
    I[Provider implementation] --> H
    I --> J[Test nghiệp vụ và stateful]
    B --> K[CI/CD gate]
    C --> K
    D --> K
    H --> K
    J --> K
```

Mỗi mũi tên tạo ra một loại bằng chứng khác nhau. Chất lượng của contract testing đến từ việc chọn đúng bằng chứng cho đúng loại cam kết.

## 2. OpenAPI mô tả giao diện HTTP

OpenAPI Specification (OAS) dùng để mô tả các HTTP API ở mức máy có thể đọc được. Một tài liệu thường bao gồm:

- `info`: tên API, phiên bản và thông tin liên quan.
- `servers`: địa chỉ server mẫu hoặc môi trường được công bố.
- `paths` và các operation như `get`, `post`: tài nguyên, phương thức, tham số.
- `requestBody`: media type và schema cho request payload.
- `responses`: status code, header và schema response theo từng trạng thái.
- `components`: các schema, tham số, response và security scheme có thể tái sử dụng.
- `security`: cách mô tả yêu cầu xác thực/ủy quyền ở mức hợp đồng giao diện.

Ví dụ một đặc tả **OpenAPI 3.1** rút gọn cho Inventory Service:

```yaml
openapi: 3.1.0
info:
  title: Inventory Reservation API
  version: 1.2.0
servers:
  - url: https://inventory.example.test
paths:
  /api/reservations:
    post:
      operationId: createReservation
      summary: Reserve available inventory
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ReserveRequest'
      responses:
        '201':
          description: Reservation created
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Reservation'
        '409':
          description: Insufficient stock
          content:
            application/problem+json:
              schema:
                type: object
                required: [type, title, status, code]
                properties:
                  type:
                    type: string
                    format: uri
                  title:
                    type: string
                  status:
                    type: integer
                    const: 409
                  code:
                    type: string
                    const: INSUFFICIENT_STOCK
components:
  schemas:
    ReserveRequest:
      type: object
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
        quantity:
          type: integer
          minimum: 1
    Reservation:
      type: object
      required: [reservationId, status]
      properties:
        reservationId:
          type: string
        status:
          type: string
          enum: [RESERVED]
```

Đặc tả này trả lời được một số câu hỏi quan trọng: consumer gửi JSON gì, provider có thể trả status nào, response thành công có cấu trúc gì, lỗi thiếu hàng có mã nào, và trường nào là bắt buộc. Một số công cụ có thể sinh tài liệu, SDK hoặc skeleton từ đó.

Tuy nhiên, OpenAPI không tự chứng minh:

- Inventory Service có thật sự lưu reservation trước khi trả `201` hay không.
- Nếu tồn kho giảm bởi lời gọi đồng thời, `status=RESERVED` có còn phản ánh thực tế không.
- Gửi hai lần cùng `Idempotency-Key` có giữ hàng hai lần không.
- Provider có trả đúng lỗi `409` trong dữ liệu cụ thể khi hết hàng không.
- Chức năng xác thực thực tế có chặn truy cập trái phép như tài liệu công bố không.

Các hành vi đó cần contract interaction với tiền điều kiện xác định, provider test hoặc integration test bổ sung.

### 2.1. OpenAPI mô tả từng status và media type

Mỗi status có thể có một schema khác nhau. Ví dụ `201` dùng `application/json` trong khi `409` dùng `application/problem+json`. Nếu consumer thật chỉ xử lý lỗi dạng JSON thường, việc provider chuyển sang Problem Details là một thay đổi có thể phá vỡ client dù cả hai body đều là JSON.

Đặc tả nên liệt kê đủ những response mà consumer có nhánh xử lý, đặc biệt các lỗi validation, hết hàng, xung đột phiên bản, xác thực và rate limit. Đừng chỉ mô tả happy path rồi mặc định mọi lỗi có cùng hình dạng.

### 2.2. Chú ý phiên bản OpenAPI và dialect schema

OpenAPI 3.0.x và OpenAPI 3.1 có khác biệt về cách diễn đạt schema:

- OpenAPI **3.1** căn chỉnh mô hình Schema Object với JSON Schema 2020-12 theo dialect của OAS 3.1; có thể dùng những từ khóa JSON Schema như `const` trong ngữ cảnh phù hợp.
- OpenAPI **3.0.x** dùng tập schema gần với nhưng không hoàn toàn là JSON Schema chuẩn; các từ khóa và cách diễn đạt null có giới hạn riêng. `nullable: true` là cách thường gặp trong 3.0, trong khi 3.1 có thể biểu diễn kiểu cho phép null bằng `type: [string, 'null']`.
- Không nên dùng một validator chỉ hiểu OAS 3.0 để kết luận tài liệu 3.1 là sai; cũng không nên sao chép mọi JSON Schema 2020-12 vào OpenAPI 3.0 rồi mặc định các công cụ đều hỗ trợ.

Phiên bản của file đặc tả và phiên bản thực thi của công cụ kiểm tra phải tương thích nhau. Đây là yếu tố quan trọng khi nâng cấp OpenAPI Generator, validator hoặc thư viện xử lý schema trong pipeline.

## 3. JSON Schema: ngôn ngữ diễn tả ràng buộc dữ liệu

JSON Schema tập trung vào **một instance JSON có thỏa ràng buộc được khai báo hay không**. Nó có thể được sử dụng độc lập với HTTP: response JSON, cấu hình, payload sự kiện, fixture hoặc dữ liệu trao đổi giữa các thành phần.

Ví dụ một schema độc lập theo **JSON Schema Draft 2020-12**:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/inventory/reserve-request.json",
  "type": "object",
  "required": ["sku", "quantity"],
  "properties": {
    "sku": {
      "type": "string",
      "minLength": 1
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "warehouseId": {
      "type": ["string", "null"]
    }
  },
  "additionalProperties": false
}
```

Schema này từ chối body thiếu `sku`, body có `quantity` dạng chuỗi, giá trị quantity bằng 0 hoặc vượt 100, và field lạ nếu `additionalProperties: false` đang được áp dụng. Nó cũng cho phép `warehouseId` là chuỗi hoặc JSON null khi trường đó có mặt.

Điểm đáng chú ý:

| Từ khóa | Điều kiện biểu diễn | Ví dụ lỗi có thể bắt |
|---|---|---|
| `type` | Kiểu JSON | `quantity: "2"` thay vì số nguyên |
| `required` | Thành viên phải có mặt ở object | Thiếu `sku` |
| `minimum` / `maximum` | Giới hạn số | `quantity: -1` |
| `minLength` / `pattern` | Chuỗi và định dạng theo regex | SKU rỗng hoặc sai cú pháp |
| `enum` / `const` | Tập giá trị hoặc giá trị duy nhất | `status: UNKNOWN` |
| `items` | Schema của phần tử mảng | Mảng items chứa object sai cấu trúc |
| `additionalProperties` | Chính sách với thuộc tính ngoài `properties`/`patternProperties` | Body có field lạ khi schema cấm |
| `oneOf` / `anyOf` / `allOf` | Kết hợp các schema | Một payload không khớp dạng message nào |
| `$ref` / `$defs` | Tái sử dụng schema | Dùng một định nghĩa lặp ở nhiều nơi |

### 3.1. Những điều dễ hiểu sai khi kiểm tra JSON Schema

**`required` không đồng nghĩa với không null.** Một thuộc tính có trong object với giá trị `null` vẫn có mặt; nếu schema muốn từ chối null phải giới hạn `type` hoặc dùng ràng buộc thích hợp.

**`properties` không tự chặn field lạ.** Nếu không có ràng buộc khác, JSON Schema thường cho phép những field không được liệt kê. Điều này có thể thuận lợi cho khả năng mở rộng, nhưng cần quyết định có phù hợp với request, response và consumer cụ thể hay không.

**`format` cần hiểu đúng khả năng validator.** Khai báo `format: date-time` hoặc `format: email` có thể được một số validator coi là annotation nếu không bật hỗ trợ assertion tương ứng. Không nên mặc định mọi công cụ đều kiểm tra sâu định dạng chỉ vì nhìn thấy `format` trong schema.

**Schema chỉ nhìn thấy những gì instance chứa.** Nó có thể so khớp cấu trúc của `reservationId`, nhưng không tự truy cập database để biết ID đã được lưu. Nó có thể kiểm tra một timestamp đúng cú pháp, nhưng không tự chứng minh reservation hết hạn đúng thời điểm nghiệp vụ quy định.

### 3.2. Dữ liệu hợp lệ theo schema vẫn có thể sai nghiệp vụ

Ví dụ cả hai JSON dưới đây đều có kiểu `sku: string` và `quantity: integer`:

```json
{"sku":"SKU-451","quantity":2}
```

```json
{"sku":"SKU-451","quantity":20}
```

Nếu SKU chỉ còn 5 đơn vị, request thứ hai có thể không giữ được hàng dù vượt hay không vượt `maximum: 100`. Lỗi này phụ thuộc **trạng thái hiện tại của provider** và cần test có provider state thích hợp.

Với dữ liệu tiền, kiểu `integer` không cho biết đó là đồng, cent hay đơn vị khác. Với mã trạng thái, `enum` không cho biết chuyển từ `RESERVED` sang `CONFIRMED` có hợp lệ không. Kiểm tra schema là một lớp bảo vệ tốt, nhưng không thay thế kiểm thử ngữ nghĩa và trạng thái.

## 4. AsyncAPI: hợp đồng cho kênh và thông điệp bất đồng bộ

Với hệ thống Kafka, RabbitMQ, MQTT hoặc WebSocket, ranh giới tích hợp có thể là sự kiện/message chứ không phải một cặp HTTP request/response. **AsyncAPI** giúp mô tả channel/address, message, schema payload, server và khả năng gửi/nhận.

Ví dụ Inventory Service phát sự kiện `ReservationCreated` sau khi tạo reservation. Minh họa bằng **AsyncAPI 2.6**:

```yaml
asyncapi: '2.6.0'
info:
  title: Inventory Events API
  version: '1.0.0'
servers:
  local:
    url: kafka://broker.example.test:9092
    protocol: kafka
channels:
  inventory.reservation.created:
    description: Reservation successfully created
    publish:
      operationId: publishReservationCreated
      message:
        name: ReservationCreated
        contentType: application/json
        payload:
          type: object
          required: [eventId, reservationId, sku, quantity]
          properties:
            eventId:
              type: string
            reservationId:
              type: string
            sku:
              type: string
            quantity:
              type: integer
              minimum: 1
```

Trong cách nhìn **AsyncAPI 2.x**, `publish` và `subscribe` mô tả hành động tương ứng của **ứng dụng được đặc tả**. Ví dụ trên diễn tả Inventory Service xuất bản sự kiện; Order Service là subscriber cần xử lý sự kiện đó. Không nên nhầm `publish` với việc Kafka broker là bên xuất bản hay định nghĩa nó từ góc nhìn ngẫu nhiên của người đọc.

**AsyncAPI 3.x thay đổi cấu trúc mô tả** so với 2.x, nổi bật là tách channel và operation, cùng hành động `send`/`receive`. Vì vậy, khi lấy ví dụ, dùng công cụ hay chuyển tài liệu giữa phiên bản, cần ghi rõ phiên bản AsyncAPI và không tự trộn cú pháp của 2.x với 3.x.

### 4.1. Message schema chưa đủ cho hợp đồng xử lý sự kiện

Schema của `ReservationCreated` có thể yêu cầu `eventId`, `reservationId`, `sku`, `quantity` đúng kiểu. Nhưng consumer còn cần biết:

- Event có thể được giao lặp lại không? Dùng `eventId` để deduplicate như thế nào?
- Có được bảo đảm thứ tự giữa `ReservationCreated` và `ReservationCancelled` không?
- Khi xử lý message thất bại, broker hoặc ứng dụng có retry hay gửi dead-letter message không?
- `reservationId` có tồn tại trong dữ liệu khi event được phát không?
- Producer có gửi sự kiện đúng một lần sau transaction không, hay có nguy cơ mất event nếu publish trước/sau commit không đồng bộ?
- Trường mới trong payload có làm consumer dùng deserializer nghiêm ngặt thất bại không?
- Event được phát trong phạm vi tenant nào, header nào cần để trace hoặc phân quyền?

Một số thông tin có thể được mô tả trong tài liệu AsyncAPI hoặc phần ràng buộc giao thức. Nhưng các quy tắc về delivery, ordering, transaction, deduplication và side effect cần **kiểm thử tích hợp với broker hoặc tầng xử lý thực tế**, chứ không thể suy ra từ kiểu của một payload.

### 4.2. Ví dụ consumer xử lý sự kiện trong Spring

Một handler Kafka trong Spring có thể deserialize event thành một DTO:

```java
record ReservationCreated(
    String eventId,
    String reservationId,
    String sku,
    int quantity
) {}

@Component
class ReservationCreatedListener {

    private final OrderProjectionService projectionService;

    ReservationCreatedListener(OrderProjectionService projectionService) {
        this.projectionService = projectionService;
    }

    @KafkaListener(topics = "inventory.reservation.created",
                   groupId = "order-service")
    void onReservationCreated(ReservationCreated event) {
        projectionService.applyReservationCreated(event);
    }
}
```

Ví dụ tập trung vào vai trò consumer; cấu hình serializer/deserializer, authentication, DLQ và retry được lược bỏ. Test schema có thể xác nhận JSON nhận vào có các trường cần thiết. Một test khác phải xác nhận `applyReservationCreated` không cập nhật projection hai lần khi cùng `eventId` được gửi lặp, nếu đó là cam kết nghiệp vụ.

## 5. Ba đặc tả có mối quan hệ như thế nào?

| Tiêu chí | OpenAPI | JSON Schema | AsyncAPI |
|---|---|---|---|
| Đối tượng chính | HTTP API và operation | Instance dữ liệu JSON | API bất đồng bộ, channel/message/operation |
| Mô tả giao thức | HTTP method, path, parameter, status, header | Không mô tả HTTP hay broker | Broker/protocol, channel, operation và binding |
| Mô tả payload | Schema trong request/response | Schema là mục tiêu chính | Schema trong message payload |
| Dùng khi nào | REST/HTTP API giữa consumer và provider | Validation payload, fixture, cấu hình, message | Kafka/RabbitMQ/MQTT hoặc hệ thống event-driven |
| Điểm mạnh | Mô tả đầy đủ giao diện HTTP và sinh tài liệu/client | Ràng buộc kiểu, cấu trúc và giá trị của JSON | Mô tả luồng message và quy tắc giao tiếp bất đồng bộ |
| Điều chưa chứng minh | Server thực thi đúng và state nghiệp vụ | Hành vi hệ thống, side effect, thứ tự | Delivery thực tế, thứ tự, retry/deduplication, nghiệp vụ |
| Công cụ tiêu biểu | OpenAPI parser/validator, Spectral, openapi-diff | JSON Schema validator, ví dụ thư viện Java tương ứng | AsyncAPI parser/CLI, Spectral ruleset cho AsyncAPI |

Không nên đồng nhất “có JSON Schema” với “đã có HTTP contract”, vì JSON Schema không biết request được gửi ở endpoint nào hoặc status nào gắn với body ấy. Cũng không nên dùng OpenAPI để mô tả mọi vấn đề event-driven chỉ vì cả hai đều có payload JSON.

Nếu tổ chức vừa có HTTP API vừa có Kafka event, có thể dùng OpenAPI cho HTTP và AsyncAPI cho message. Những phần payload giống nhau cần có chủ sở hữu và cơ chế đồng bộ schema để tránh định nghĩa trôi lệch; không mặc định một `$ref` viết cho công cụ này sẽ được công cụ kia hiểu nguyên vẹn trong mọi dialect.

## 6. Các lớp kiểm tra đặc tả: đừng gọi tất cả là “contract test”

Cụm từ “validate API” thường bị dùng cho nhiều thao tác rất khác nhau. Nên đặt tên rõ ràng cho từng cổng kiểm tra:

### 6.1. Parsing và cấu trúc đặc tả

Kiểm tra tài liệu có đúng YAML/JSON syntax, đúng phiên bản, đúng cấu trúc OpenAPI/AsyncAPI và `$ref` giải quyết được không. Ví dụ một file có `openapi: 3.1.0` nhưng thiếu `info.version` sẽ không đáp ứng các yêu cầu cấu trúc của OAS.

**Bằng chứng nhận được:** file đặc tả có thể được đọc và tuân thủ quy tắc cấu trúc. **Chưa chứng minh:** API thực tế tồn tại hoặc hành vi đúng.

### 6.2. Linting và quy ước thiết kế

Linter đánh giá những quy tắc do nhóm lựa chọn: `operationId` phải có, đường dẫn phải nhất quán, endpoint có response lỗi rõ ràng, tên schema viết theo quy ước, ví dụ phải hiện diện ở những endpoint quan trọng.

Linter có thể báo lỗi thiết kế ngay cả khi file vẫn hợp lệ theo đặc tả. Chẳng hạn OpenAPI không bắt buộc mọi operation phải có `operationId`, nhưng nhóm có thể đặt quy tắc bắt buộc để sinh SDK ổn định.

**Bằng chứng:** đặc tả tuân thủ convention. **Chưa chứng minh:** client/server chạy đúng.

### 6.3. Validation dữ liệu mẫu hoặc dữ liệu thực tế theo schema

Dùng JSON Schema validator hoặc công cụ dựa trên OpenAPI/AsyncAPI để kiểm tra request, response, fixture và event payload. Với `quantity: 2`, schema cho phép integer dương; với `quantity: "two"`, validator có thể từ chối.

**Bằng chứng:** dữ liệu đã kiểm tra khớp schema tương ứng. **Chưa chứng minh:** tác động phụ, authorization, phân trang và trạng thái nghiệp vụ đúng.

### 6.4. Phân tích thay đổi giữa hai phiên bản

Một công cụ diff so sánh **baseline** và **candidate** của OpenAPI/schema để phát hiện thay đổi có thể phá vỡ tương thích: xóa endpoint, thêm request field bắt buộc, bỏ response field consumer đang cần, đổi kiểu hoặc media type.

**Bằng chứng:** công cụ đã nhận diện thay đổi cấu trúc theo bộ quy tắc của nó. **Chưa chứng minh:** tất cả consumer thực tế vẫn tương thích, vì còn hành vi, dữ liệu và cách deserialize cụ thể.

### 6.5. Kiểm tra sự phù hợp của implementation

Conformance/contract testing chạy request hoặc phát message qua ứng dụng thật, rồi so sánh với đặc tả hoặc tương tác kỳ vọng. Ví dụ, API công bố response `201 application/json` nhưng controller lại trả `text/plain`: static lint file không biết lỗi này, còn test trên server thật có thể bắt được.

### 6.6. Kiểm tra hành vi nhiều bước

Các bất biến như “replay cùng khóa không trừ hàng hai lần” hoặc “cùng `eventId` không được xử lý hai lần” cần fixture và nhiều lời gọi/message. Đây là **integration/scenario test** bổ sung, không phải chỉ là thao tác validate schema.

## 7. Công cụ thường dùng và cách chọn

Tên công cụ dưới đây chỉ mang tính ví dụ cho các nhóm chức năng; version tương thích và khả năng hỗ trợ dialect cần được kiểm tra trong dự án cụ thể.

| Công cụ/nhóm công cụ | Công việc phù hợp | Giới hạn cần nhớ |
|---|---|---|
| **OpenAPI parser/validator** | Đọc và kiểm tra tài liệu OpenAPI, tham chiếu, structure | Không gọi provider để chứng minh hành vi |
| **Spectral** | Lint OpenAPI hoặc AsyncAPI theo ruleset | Quy ước do ruleset quyết định; không phải provider verification |
| **openapi-diff / nhóm breaking-change analyzers** | So sánh hai bản đặc tả HTTP | Không nắm mọi phụ thuộc ngữ nghĩa của client |
| **OpenAPI Generator** | Sinh SDK, model và server skeleton từ OAS | Code sinh ra không đồng nghĩa API thật tuân thủ hợp đồng |
| **JSON Schema validator** | Kiểm tra JSON fixture và payload | Cần chọn đúng draft, format assertion và cách xử lý `$ref` |
| **AsyncAPI parser / AsyncAPI CLI** | Kiểm tra, xử lý tài liệu AsyncAPI và có thể sinh tài liệu/code tùy tool | Không tự xác nhận broker xử lý đúng ordering/delivery |
| **Pact JVM** | Consumer test và provider verification theo interaction | Chỉ bao phủ các interaction đã được viết |
| **Pact Broker** | Lưu Pact, kết quả verification, version và hỗ trợ `can-i-deploy` | Không chạy test thay CI; không biết các cam kết chưa được mô tả |
| **Spring Cloud Contract Verifier/Stub Runner** | Sinh provider tests và stub cho consumer từ contract | Đúng stub không tự chứng minh ứng dụng provider thật tương thích nếu chưa chạy generated tests |

Cùng một công cụ có thể hỗ trợ nhiều mục đích, nhưng nên gọi đúng tên **loại bằng chứng** sau mỗi lần chạy. Thông báo “spec valid” không nên được hiểu là “provider compatible”.

## 8. Ví dụ: từ OpenAPI tới kiểm thử hợp đồng bằng Pact

Giả sử Order Service sử dụng đúng một phần Inventory API. OpenAPI công bố nhiều endpoint, nhưng client chỉ gọi `POST /api/reservations` và cần hai nhánh:

- Tạo reservation thành công: `201`, response JSON chứa `reservationId` và `status=RESERVED`.
- Không đủ hàng: `409`, `application/problem+json` và mã lỗi `INSUFFICIENT_STOCK`.

Consumer có thể tạo hai Pact interaction tương ứng với hai nhánh. Ví dụ tương tác lỗi, lược bỏ import cho dễ tập trung vào hợp đồng:

```java
@Pact(consumer = "Order Service", provider = "Inventory Service")
RequestResponsePact insufficientStock(PactDslWithProvider builder) {
    return builder
        .given("SKU-451 has zero units available")
        .uponReceiving("a reservation request when stock is empty")
        .path("/api/reservations")
        .method("POST")
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-451")
            .integerValue("quantity", 2))
        .willRespondWith()
        .status(409)
        .headers(Map.of("Content-Type", "application/problem+json"))
        .body(new PactDslJsonBody()
            .stringValue("code", "INSUFFICIENT_STOCK"))
        .toPact();
}
```

Đây là ví dụ Pact JVM theo lối consumer-driven. Consumer test chạy `InventoryClient` thật với Pact mock server để xác nhận request, response mapping và xử lý lỗi. Provider verification thiết lập state `SKU-451 has zero units available`, gọi ứng dụng Inventory Service thật và kiểm tra response.

Các lớp xác minh phối hợp như sau:

1. **OpenAPI validator:** đặc tả chứa endpoint, status và schema đúng cú pháp/cấu trúc.
2. **Linter:** nhóm đã ghi đủ `operationId`, error response và naming convention theo chính sách.
3. **OpenAPI diff:** nếu đổi `409` hay đổi cấu trúc response trong đặc tả, pipeline phát hiện.
4. **Pact consumer test:** `InventoryClient` gửi đúng request, đọc đúng mã lỗi đã mô tả.
5. **Pact provider verification:** Inventory Service thực sự trả response đúng khi state hết hàng.
6. **Provider integration test:** khi trả lỗi, tồn kho thực sự không bị giảm; test này đọc state sau request.

Không có lớp đơn lẻ nào thay thế toàn bộ những lớp còn lại. Mặt khác, không nên lặp cùng một phép assertion mà không tăng khả năng phát hiện lỗi; hãy lựa chọn dựa trên rủi ro và các tương tác thực sự quan trọng.

## 9. Spring Cloud Contract kết hợp với đặc tả ra sao?

Với nhóm Java/Spring muốn provider sở hữu hợp đồng và phát hành stub, Spring Cloud Contract (SCC) là một lựa chọn. Một contract Groovy cho tình huống thành công:

```groovy
Contract.make {
    description "Reserve two units of available stock"

    request {
        method POST()
        url "/api/reservations"
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-451",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "res-451",
            status: "RESERVED"
        )
    }
}
```

Trong workflow này:

- Provider review contract cùng mã nguồn Spring.
- SCC Verifier sinh test để kiểm tra ứng dụng provider đáp ứng interaction đã mô tả.
- SCC có thể tạo stub artifact có phiên bản.
- Consumer chạy `Stub Runner` với artifact phù hợp để kiểm tra adapter mà không cần bật provider thật.
- OpenAPI vẫn có thể là đặc tả HTTP công bố, được lint/diff riêng.

Lưu ý **contract SCC và OpenAPI không tự đồng bộ chỉ vì chúng mô tả cùng endpoint**. Nhóm cần chỉ định một nguồn sự thật hoặc quy trình review kiểm tra rằng hai hình thức đều phản ánh cùng giao diện. Nếu muốn tự động sinh contract từ đặc tả, cần xác minh phạm vi và chất lượng của công cụ chuyển đổi; không mặc định mọi quy tắc nghiệp vụ đều chuyển đổi được.

## 10. Kiểm tra thay đổi phá vỡ tương thích từ góc nhìn consumer

Một công cụ diff có ích vì có thể phát hiện biến đổi mà người review dễ bỏ qua. Nhưng khái niệm “breaking change” phụ thuộc **hướng dữ liệu** và cách client sử dụng API.

| Thay đổi ở candidate | Rủi ro thường gặp | Cần xác minh thêm |
|---|---|---|
| Xóa endpoint hoặc đổi method | Consumer cũ không gọi được | Endpoint nào còn được sử dụng |
| Thêm field bắt buộc trong request | Client cũ không gửi đủ dữ liệu | Có fallback/default và migration không |
| Thu hẹp giá trị request được chấp nhận | Request trước đây hợp lệ có thể bị từ chối | Dữ liệu đầu vào thực tế của consumer |
| Bỏ field response mà consumer đọc | Deserialize hoặc nhánh nghiệp vụ hỏng | Pact/consumer tests với phiên bản thực |
| Đổi kiểu `quantity` từ integer sang string | Client DTO không tương thích | Cách Jackson/client SDK deserialize |
| Thêm field tùy chọn vào response | Thường tương thích với client bỏ qua field lạ | Có client cấu hình từ chối unknown fields không |
| Thêm giá trị enum response | Consumer dùng switch exhaustive có thể hỏng | Phân nhánh của consumer thực tế |
| Đổi `application/json` sang media type khác | Client không chấp nhận representation mới | Header `Accept`, mapper và error handler |
| Đổi ý nghĩa `status=RESERVED` mà giữ nguyên schema | Schema diff có thể không phát hiện | Test nghiệp vụ và thỏa thuận ngữ nghĩa |
| Đổi đơn vị `amount` nhưng giữ `integer` | Sai số tiền, diff thường bỏ sót | Quy tắc đơn vị và regression test |

Với message AsyncAPI, cần cân nhắc các thay đổi như xóa channel, đổi topic, bỏ field payload bắt buộc với consumer, thay đổi mã message, thay đổi event ordering hoặc delivery policy. Một số lỗi có thể phát hiện khi diff schema; các thay đổi hành vi cần kiểm thử tích hợp.

### 10.1. “Thêm field” có phải luôn tương thích?

Không. Ví dụ JSON response có thêm `discount` thường không gây lỗi nếu consumer bỏ qua các field lạ, nhưng một client được cấu hình strict deserialization có thể thất bại. Trong hướng ngược lại, bổ sung field **bắt buộc trong request** thường làm hỏng consumer cũ ngay lập tức.

Việc bật `additionalProperties: false` đột ngột với request schema có thể khiến dữ liệu trước đây được chấp nhận bị từ chối. Nhưng việc siết policy field lạ của **response** còn có thể ảnh hưởng consumer theo cách khác, tùy ai đang validate và client đang xử lý như thế nào.

Vì vậy, kết quả diff nên được xem là tín hiệu review quan trọng, không phải phán quyết cuối cùng về tương thích với mọi consumer.

### 10.2. Versioning hợp đồng và artifact

Cần phân biệt ít nhất ba lớp version:

- **Version đặc tả:** phiên bản OpenAPI/AsyncAPI/JSON Schema dialect dùng để đọc file, ví dụ `openapi: 3.1.0`.
- **Version API hoặc message:** phiên bản giao diện mà người dùng tích hợp, ví dụ `info.version: 1.2.0` hoặc event schema version.
- **Version build/commit:** phiên bản mã consumer/provider, Pact artifact, provider verification result hoặc stub artifact được đưa vào CI/CD.

Version đặc tả không phải version ứng dụng. Đổi `openapi: 3.0.3` thành `3.1.0` là đổi cách biểu diễn tài liệu; nó không tự có nghĩa HTTP API đã lên phiên bản nghiệp vụ mới. Tương tự, một file tên `reservation-v2.json` không chứng minh phiên bản provider thực tế đã hỗ trợ v2.

## 11. Lồng các phép kiểm tra vào CI/CD

Một pipeline hiệu quả phân lớp theo chi phí và thời điểm phát hiện lỗi:

```mermaid
flowchart TD
    A[Pull request chỉnh API hoặc contract] --> B[Parse và validate OpenAPI / AsyncAPI / JSON Schema]
    B --> C[Lint theo quy ước nhóm]
    C --> D[Diff với baseline đang được hỗ trợ]
    D --> E[Schema test cho fixture và payload]
    E --> F[Consumer test với Pact mock hoặc SCC stub]
    F --> G[Provider verification / generated test]
    G --> H[Stateful và integration test quan trọng]
    H --> I[Đánh giá tương thích phiên bản trước deploy]
    I --> J[Triển khai và theo dõi drift]
```

Đối với hai repository tách biệt, không nhất thiết mọi job chạy trong cùng một pipeline:

- **Pull request của đặc tả:** parse, lint, diff và kiểm tra dữ liệu mẫu.
- **Consumer CI:** dùng đặc tả để sinh/kiểm tra client nếu cần; chạy test tích hợp với Pact mock hoặc stub đã công bố; publish Pact với version/commit consumer.
- **Provider CI:** lấy Pact tương ứng hoặc chạy SCC generated tests, dựng dữ liệu test cô lập, xác minh provider và xuất bản kết quả.
- **Trước triển khai:** với Pact Broker, dùng `can-i-deploy` dựa trên thông tin phiên bản và môi trường đích; với SCC hoặc spec-driven workflow, dùng cổng tương thích và test theo quy trình của tổ chức.
- **Sau triển khai:** ghi nhận phiên bản đã được deploy và theo dõi response code, schema mismatch, lỗi deserialize và message processing failure.

Có thể mô tả các gate ở mức pseudocode như sau:

```text
On pull request:
  validate_spec(openapi_or_asyncapi_file)
  lint_spec(team_rules)
  compare_spec(baseline, candidate)
  validate_fixtures_against_schema()

On consumer build:
  run_consumer_contract_tests()
  publish_pact_with_consumer_version()  # nếu dùng Pact

On provider build:
  run_provider_verification_or_scc_generated_tests()
  run_stateful_tests()
  publish_verification_with_provider_version()  # nếu dùng Pact

Before deployment:
  check_compatibility_for_target_environment()
  deploy_only_after_required_gates_pass()
```

Đây là mô tả quy trình, không phải script sẵn chạy. Mỗi nhóm cần chọn CLI/plugin đúng phiên bản và khai báo rõ đường dẫn, nguồn baseline, branch, version và môi trường.

### 11.1. Baseline phải là phiên bản được hỗ trợ thực sự

Khi diff API, so sánh candidate chỉ với commit gần nhất trong nhánh có thể bỏ sót thay đổi gây hỏng consumer đang chạy trên một phiên bản cũ được hỗ trợ. Baseline có thể là bản đang triển khai ở production hoặc danh sách phiên bản được bảo đảm tương thích. Với event, cần xét cả subscriber chưa nâng cấp, vì producer và consumer có thể triển khai độc lập.

### 11.2. Quản lý false positive và false negative

Một linter có thể cảnh báo một convention không áp dụng cho API đó; một diff tool có thể đánh dấu thay đổi cấu trúc tưởng là phá vỡ dù consumer không dùng field bị đổi. Ngược lại, tool có thể bỏ sót việc đổi ý nghĩa của một mã lỗi.

Cần review ngoại lệ có lý do, ghi rõ rule được miễn và ngày rà soát lại. Không nên tắt toàn bộ rule hay bỏ qua cổng compatibility chỉ vì một cảnh báo chưa được phân loại.

## 12. Cô lập dữ liệu, fixture và môi trường xác minh

Các validator thường không cần database: chúng có thể đọc schema và JSON sample tại chỗ. Nhưng khi chạy **provider verification trên ứng dụng Spring**, cần kiểm soát tiền điều kiện để kết quả ổn định.

Ví dụ Pact interaction “SKU-451 còn 5 đơn vị” phải có provider state chuẩn bị dữ liệu đó trước mỗi lần xác minh:

```java
@State("SKU-451 has five units available")
void sku451IsAvailable() {
    inventoryTestFixture.replaceAvailable("SKU-451", 5);
}
```

`inventoryTestFixture` là tiện ích test do dự án xây dựng, không phải API của Pact. Nó phải có khả năng reset dữ liệu và tránh xung đột giữa các lần chạy song song. Với test phát message, cần có topic/queue hoặc consumer group được cô lập khi phù hợp, dữ liệu message xác định và cơ chế kiểm soát retry hoặc dead-letter.

Fixture phục vụ schema test nên bao gồm:

- Payload hợp lệ ở đường thành công.
- Payload sai kiểu, thiếu trường, sai phạm vi số hoặc sai giá trị enum.
- Response lỗi có mã lỗi và `Content-Type` mà client cần.
- Event hợp lệ và event thiếu field bắt buộc.
- Những payload phiên bản cũ còn được hỗ trợ, để kiểm tra việc đọc dữ liệu cũ sau khi schema tiến hóa.

Không dùng dữ liệu khách hàng thật, credential, token hay PII trong fixture được commit. Validation thành công với fixture là một bằng chứng hữu ích, nhưng nếu fixture được tạo từ cùng một giả định sai với schema thì cả hai có thể “khớp nhau” mà provider thật vẫn không tuân thủ; cần kết hợp các test gọi ứng dụng thực tế.

## 13. Chiến lược theo loại API và hệ sinh thái

### 13.1. API HTTP nội bộ

Các nhóm sở hữu consumer và provider có thể phối hợp chặt. Dùng OpenAPI để công bố giao diện và kiểm tra static, Pact khi cần theo dõi kỳ vọng riêng của nhiều consumer hoặc Spring Cloud Contract khi provider muốn quản lý contract và phát hành stub. Provider verification bảo đảm hai phía có bằng chứng khớp nhau.

### 13.2. API HTTP công khai

OpenAPI thường là nguồn công bố quan trọng đối với các client bên ngoài. Cần versioning, tài liệu migration, lint/diff và conformance tests trên provider. Các Pact từ đối tác đã biết có thể bổ sung bằng chứng nhưng không đại diện cho tất cả client công khai, đặc biệt consumer chưa biết.

### 13.3. API bên thứ ba

Bạn thường không thể chạy provider verification trong pipeline của vendor. Dùng OpenAPI/JSON Schema do vendor cung cấp để validate adapter và fixture, bổ sung consumer-side mock/stub test cùng sandbox smoke test nếu có. Theo dõi changelog và drift từ vendor. Không nên tuyên bố provider tương thích chỉ vì client test với mock do chính bạn dựng.

### 13.4. Event-driven nội bộ

Dùng AsyncAPI để công bố kênh, payload và quy ước message; dùng schema validation cho dữ liệu, thêm consumer/producer contract tests và integration tests với broker. Những cam kết như ordering, deduplication, outbox, at-least-once processing và partitioning phải được diễn đạt và kiểm chứng riêng.

## 14. Những lỗi thiết kế và sử dụng công cụ thường gặp

**Coi đặc tả hợp lệ là provider đã tương thích.** File OpenAPI có thể pass linter trong khi Spring controller trả schema hoặc status khác. Cần chạy test trên provider thực.

**Coi Pact là bản sao hoàn chỉnh của OpenAPI.** Pact phản ánh những interaction mà consumer đã mô tả; nó không tự xác minh mọi endpoint hoặc mọi lựa chọn trong tài liệu.

**Coi JSON Schema có thể chứng minh nghiệp vụ.** `quantity >= 1` không chứng minh hệ thống còn hàng, trả đúng giá hoặc cập nhật transaction đúng. Bất biến có state cần test khác.

**Không ghim phiên bản đặc tả và validator.** Nâng cấp từ OpenAPI 3.0 lên 3.1 hoặc AsyncAPI 2.x lên 3.x có thể làm các tool hiện tại không hiểu cấu trúc mới.

**Để OpenAPI, contract SCC và Pact trôi lệch nhau.** Nếu duy trì nhiều hình thức hợp đồng cho cùng ranh giới, cần có người sở hữu và quy trình kiểm tra chéo.

**Quá ràng buộc payload response.** Không phải mọi field JSON đều là nhu cầu thực tế của consumer. Schema quá chặt hoặc test so sánh mọi giá trị động có thể gây thất bại khi provider thêm field tương thích.

**Bỏ qua trường hợp âm và lỗi.** Chỉ kiểm tra response `200/201` không phát hiện consumer không xử lý `409`, `422`, `429` hoặc payload event không hợp lệ.

**Không kiểm tra compatibility theo hướng dữ liệu.** Thêm field required vào request khác với thêm field vào response. Producer và consumer có vai trò khác nhau với message; đánh giá cần xem ai gửi và ai đọc.

**Dùng dữ liệu test dùng chung.** Provider state và integration test không ổn định sẽ tạo ra báo động giả, khiến nhóm mất niềm tin vào contract test.

**Sinh client rồi mặc định client đúng với provider.** Generated client chỉ phản ánh đặc tả đầu vào và khả năng generator; nếu provider triển khai lệch tài liệu, test runtime vẫn cần thiết.

## 15. Quy trình lựa chọn và checklist áp dụng

Khi mở một tích hợp mới trong dự án Java/Spring, có thể tiến hành theo thứ tự:

1. **Xác định giao thức và ranh giới.** HTTP request/response hay thông điệp bất đồng bộ? Ai là consumer, ai là provider/producer?
2. **Chọn đặc tả phù hợp.** OpenAPI cho HTTP; AsyncAPI cho kênh/message; JSON Schema cho payload JSON. Chốt phiên bản và dialect ngay từ đầu.
3. **Xác định người sở hữu.** Ai review schema, mã lỗi, status, event name, quy tắc tương thích và lịch deprecation?
4. **Thêm parsing, validation và lint.** Bảo đảm file đúng cấu trúc, tham chiếu hợp lệ và theo convention.
5. **Thêm fixture tests.** Kiểm tra những payload hợp lệ và không hợp lệ, nhất là field mà consumer dựa vào.
6. **Thêm breaking-change analysis.** So sánh với baseline thực sự còn được hỗ trợ và phân loại cảnh báo.
7. **Viết test tương tác.** Pact hoặc SCC cho request/response quan trọng; với message, kiểm thử publisher/subscriber ở ranh giới có thể quan sát.
8. **Xác minh trên ứng dụng thật.** Dựng provider state cô lập, chạy verification, kiểm tra response/event thật cùng hậu điều kiện quan trọng.
9. **Gắn artifact với version.** Contract, stub, spec, kết quả verification và build phải truy được tới đúng commit và môi trường.
10. **Đặt cổng CI/CD và giám sát.** Chặn phát hành khi bằng chứng bắt buộc không đạt; theo dõi thay đổi chưa được test bao phủ sau khi deploy.

Trước khi coi một hợp đồng đủ sẵn sàng, hãy tự kiểm tra:

- [ ] Biết rõ khi nào dùng OpenAPI, JSON Schema và AsyncAPI.
- [ ] Đã ghi rõ version đặc tả và dialect schema.
- [ ] File đặc tả được parse/validate; lỗi `$ref` được phát hiện.
- [ ] Linter áp dụng quy ước team có người sở hữu.
- [ ] Có fixture hợp lệ và không hợp lệ cho các payload quan trọng.
- [ ] Diff so với baseline đã được hỗ trợ, không chỉ so với commit bất kỳ.
- [ ] Có test consumer qua client hoặc adapter thật, không chỉ kiểm tra DTO.
- [ ] Có provider verification hoặc generated provider test trên ứng dụng thật nếu kiểm soát provider.
- [ ] Có test bổ sung cho state, idempotency, retry, ordering và quyền truy cập khi nghiệp vụ yêu cầu.
- [ ] Hợp đồng, stub và kết quả verification được version hóa để quyết định triển khai.
- [ ] Không lưu token, thông tin người dùng hoặc bí mật sản xuất trong fixture/contract.
- [ ] Nhóm hiểu rõ những loại sai khác mà static validation **không** thể phát hiện.

**OpenAPI, JSON Schema và AsyncAPI cung cấp ngôn ngữ để mô tả hợp đồng ở những ranh giới khác nhau; công cụ validation/lint/diff giúp giữ các mô tả đó hợp lệ và có thể tiến hóa có kiểm soát.** Pact và Spring Cloud Contract bổ sung bằng chứng rằng mã consumer và provider thật đáp ứng những tương tác được cam kết. Khi kết hợp đúng các lớp và đưa chúng vào CI/CD với dữ liệu được cô lập cùng phiên bản có thể truy vết, nhóm phát hiện thay đổi phá vỡ tích hợp sớm hơn mà không đánh đồng một file đặc tả hợp lệ với một hệ thống đã hoạt động đúng.
