# Idempotent method và điều kiện retry của request cụ thể

Khi một HTTP client gặp timeout, connection reset hoặc HTTP 503, phản xạ thường thấy là gửi lại request. Nhưng với một request tạo thanh toán, đặt hàng hoặc trừ tồn kho, lần gửi đầu có thể **đã được server xử lý và commit** dù client chưa nhận được response. Gửi lại một cách mù quáng có thể tạo hai khoản thu hoặc hai đơn hàng. Ngược lại, không retry một GET đọc dữ liệu khi DNS tạm thời lỗi có thể làm giảm khả năng phục hồi không cần thiết.

Muốn retry an toàn phải trả lời ba câu hỏi riêng:

1. **HTTP method có semantics idempotent không?**
2. **Request cụ thể tới endpoint này có thực sự idempotent theo hợp đồng nghiệp vụ không?**
3. **Client có thể gửi lại cùng request một cách đầy đủ, có kiểm soát và trong deadline không?**

Bài thuộc chương **Thử lại an toàn** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, hướng đến thiết kế HTTP client tin cậy từ URI, header, method, response đến xác thực, timeout, retry và quản lý kết nối. Chúng ta sẽ phân biệt safe/idempotent method, phân tích kết quả không xác định sau lỗi mạng, dùng idempotency key, điều kiện hóa update bằng ETag/version, kiểm tra khả năng replay body và xây retry policy có deadline, backoff, jitter cùng retry budget. Các ví dụ dùng HTTP semantics theo RFC 9110, Java 17+ và Spring WebClient/Reactor khi phù hợp.

> **Nguyên tắc cốt lõi:** Không retry chỉ vì “có exception” hoặc “status là 5xx”. Retry chỉ khi request có thể được thực hiện lại an toàn theo semantics/contract, body có thể phát lại, lỗi thuộc nhóm có thể phục hồi, và còn thời gian/ngân sách retry.

## 1. Idempotency là gì?

Một thao tác **idempotent** là thao tác mà việc thực hiện nhiều lần với cùng ý định và cùng điều kiện có **hiệu ứng dự kiến trên trạng thái server giống như thực hiện một lần**.

Ví dụ, đặt trạng thái tài khoản thành `SUSPENDED` hai lần không làm trạng thái khác với việc đặt một lần. Xóa một resource đã xóa cũng không làm trạng thái cuối khác với việc xóa lần đầu.

Idempotency **không yêu cầu** response của các lần gọi phải giống hệt nhau:

- Lần đầu `DELETE /users/42` có thể trả `204 No Content`.
- Lần thứ hai có thể trả `404 Not Found`.
- Nếu trạng thái cuối vẫn là “user 42 không tồn tại”, hiệu ứng dự kiến của DELETE vẫn idempotent.

Ngược lại, một endpoint có thể luôn trả `200 OK` cho mọi lần gọi nhưng vẫn tạo side effect lặp lại ở server. Cùng status code không chứng minh idempotency.

### Idempotency không giống safe hay cacheable

Theo HTTP semantics:

- **Safe:** client không yêu cầu và không kỳ vọng server thực hiện thay đổi trạng thái nghiệp vụ. Các thao tác đọc như GET/HEAD là ví dụ điển hình.
- **Idempotent:** nhiều lần thực hiện cùng request có hiệu ứng dự kiến trên server giống một lần.
- **Cacheable:** response có thể được lưu và tái sử dụng theo caching semantics. Đây là thuộc tính khác, phụ thuộc method, status và headers.

```mermaid
flowchart TD
    A["HTTP method / endpoint"] --> B{"Có yêu cầu thay đổi trạng thái?"}
    B -->|Không| C["Safe theo semantics"]
    B -->|Có| D["Không safe"]
    C --> E{"Lặp lại cùng request có cùng hiệu ứng dự kiến?"}
    D --> E
    E -->|Có| F["Idempotent"]
    E -->|Không| G["Non-idempotent"]
    F --> H["Có thể cân nhắc retry nếu body, lỗi và deadline cho phép"]
    G --> I["Chỉ retry nếu có bảo đảm riêng: idempotency key / contract"]
```

Một thao tác safe theo đúng HTTP semantics cũng là idempotent, nhưng một thao tác idempotent như PUT/DELETE không nhất thiết safe: nó có thể thay đổi trạng thái server. Idempotency không đồng nghĩa “không có side effect”; nó nói **hiệu ứng dự kiến không bị nhân lên khi request lặp lại**.

## 2. HTTP method nào được định nghĩa là idempotent?

RFC 9110 định nghĩa method semantics. Bảng sau tóm tắt các method thường gặp:

| Method | Safe? | Idempotent? | Ý nghĩa chính |
| --- | --- | --- | --- |
| `GET` | Có | Có | Lấy representation của resource |
| `HEAD` | Có | Có | Lấy metadata tương tự GET, không có response body |
| `OPTIONS` | Có | Có | Hỏi khả năng/giao tiếp của resource hoặc server |
| `TRACE` | Có theo HTTP semantics | Có | Diagnostic loop-back; thường bị vô hiệu hóa vì lý do bảo mật |
| `PUT` | Không | Có | Tạo hoặc thay thế trạng thái resource tại URI đích |
| `DELETE` | Không | Có | Xóa resource/loại bỏ association theo semantics |
| `POST` | Không | Không được bảo đảm | Xử lý nội dung theo semantics riêng của resource |
| `PATCH` | Không | Không được bảo đảm | Áp dụng một patch document; tính lặp lại phụ thuộc phép patch |
| `CONNECT` | Không | Không | Thiết lập tunnel; không phải request thông thường để retry tự động |

Bảng thể hiện semantics chuẩn của method, **không phải bảo đảm rằng mọi API triển khai đúng**. Một GET được viết sai có thể ghi nhận lượt xem hoặc trừ tiền; một PUT có thể được triển khai với side effect tăng bộ đếm. Nếu server vi phạm HTTP semantics, client cần dựa vào contract thực tế và xem xét sửa API.

### PUT: đặt trạng thái đích

```http
PUT /v1/users/42/preferences
Content-Type: application/json

{"language":"vi","notificationsEnabled":false}
```

Ý định là resource preferences tại URI này có representation như payload. Gửi lại cùng PUT thường giữ trạng thái mong muốn như cũ.

Nếu endpoint thực tế triển khai kiểu “mỗi lần PUT tạo một phiên bản tính phí mới” thì nó đã có semantics khác với một PUT idempotent thông thường; phải sửa contract hoặc thiết kế thao tác riêng.

### DELETE: xóa cùng resource nhiều lần

```http
DELETE /v1/carts/42/items/sku-9
```

Sau lần đầu item không còn trong cart. Lần tiếp theo có thể vẫn trả 204, hoặc trả 404 tùy contract. Kết quả response có thể khác, nhưng trạng thái cuối vẫn là item không tồn tại.

DELETE một URI đại diện cho “xóa một phiên làm việc” có thể có hệ quả nghiệp vụ phức tạp; cần bảo đảm việc lặp lại không xóa nhầm một resource mới đã được tạo lại dưới cùng URI. Version/ETag hoặc identifier không tái sử dụng giúp tránh ABA-style race.

### POST: không tự idempotent

```http
POST /v1/orders
Content-Type: application/json

{"customerId":"c-42","sku":"SKU-9","quantity":1}
```

Hai lần POST có thể tạo hai order ID khác nhau. Nếu client timeout sau khi server commit lần đầu, gửi lại request có thể tạo order thứ hai. Muốn retry POST an toàn cần một **cơ chế riêng được server hỗ trợ**, chẳng hạn idempotency key hoặc một resource URI do client xác định với semantics PUT.

### PATCH: phụ thuộc patch document

Hai kiểu patch sau có hiệu ứng lặp khác nhau:

```json
{"op":"replace","path":"/status","value":"APPROVED"}
```

```json
{"op":"add","path":"/items/-","value":{"sku":"SKU-9","quantity":1}}
```

`replace` trạng thái thành `APPROVED` thường idempotent nếu cùng resource/version và không có side effect phụ phá semantics. `add` một phần tử vào cuối danh sách có thể thêm một bản sao mỗi lần gọi, nên không idempotent. JSON Merge Patch đặt cùng giá trị thường idempotent về trạng thái representation; nhưng contract nghiệp vụ vẫn cần xem xét audit, notification, version và side effects.

**Không đánh giá PATCH chỉ bằng tên method.** Hãy đọc patch format và semantics của từng phép toán.

## 3. Method idempotent không chứng minh request cụ thể an toàn

Method là một phần của contract HTTP; **request cụ thể** còn phụ thuộc URI, body, headers, server behavior và trạng thái resource.

| Request cụ thể | Method semantics | Đánh giá thực tế |
| --- | --- | --- |
| `GET /products/42` chỉ đọc product | Safe + idempotent | Thường có thể retry giới hạn |
| `GET /reports/generate` tạo report mỗi lần | GET bị triển khai sai semantics safe | Không retry mù; sửa API thành POST/job resource |
| `PUT /users/42` thay toàn bộ profile bằng cùng payload | Idempotent theo contract | Có thể retry nếu không có side effect phụ phá semantics |
| `PUT /inventory/sku-9` với số lượng được client tính lại từ state hiện tại ở mỗi attempt | Mỗi request body có thể khác nhau | Không còn là cùng một thao tác; retry có thể trừ nhiều lần |
| `DELETE /sessions/42` | Thường idempotent | Cần chắc ID không trỏ sang session mới sau khi xóa |
| `POST /orders` tạo order mới | Không mặc định idempotent | Cần idempotency key hoặc API design khác |
| `POST /search` chỉ chạy truy vấn, không có side effect | Có thể idempotent theo contract | Có thể retry nếu server cam kết semantics đó |
| `PATCH /cart/42` thêm item vào list | Phụ thuộc phép patch | Có thể tạo duplicate khi retry |
| `PATCH /users/42` đặt `status=ACTIVE` | Có thể idempotent | Xác minh side effects/version checks |
| `POST /payments/{id}/capture` | Tùy hợp đồng payment API | Phải dùng operation ID/idempotency semantics do server hỗ trợ |

### Side effect phụ cũng quan trọng

Một API PUT có thể giữ nguyên resource fields nhưng mỗi lần gọi lại gửi email, tạo audit event, phát message hoặc tính phí. Nếu những side effect đó bị nhân đôi, request không idempotent ở **góc nhìn nghiệp vụ** dù representation cuối giống nhau.

Cần xác định phạm vi “hiệu ứng” trong contract:

- Trạng thái resource cuối cùng?
- Số giao dịch tài chính đã ghi?
- Số lần gửi notification?
- Số sự kiện phát ra downstream?
- Số lần tính phí hoặc cấp phát tài nguyên?

Đối với API tạo đơn/thanh toán, điều cần bảo vệ thường là **business operation**, không chỉ JSON resource cuối cùng.

## 4. Phân loại request trước khi bật retry

Một client nên gắn policy theo **operation/endpoint**, không chỉ theo HTTP method. Ví dụ bảng quyết định:

| Loại thao tác | Ví dụ | Retry mặc định |
| --- | --- | --- |
| Đọc không side effect | GET product, HEAD metadata | Có thể retry lỗi tạm thời, có deadline |
| Đọc với query dài | POST search được contract xác nhận không side effect | Có thể retry nếu body replayable |
| Ghi trạng thái tuyệt đối | PUT profile thành một representation xác định | Có thể retry nếu contract thật sự idempotent |
| Xóa resource xác định | DELETE resource có identifier ổn định | Có thể retry nếu không tái sử dụng ID nguy hiểm |
| Tạo tài nguyên mới | POST create order | Không tự retry; cần key/contract |
| Thanh toán/capture | POST payment command | Không retry mù; cần idempotency và reconciliation |
| Tăng/giảm số lượng | POST increment hoặc PATCH append | Không idempotent nếu không có dedup |
| Update có version | PUT/PATCH kèm `If-Match` | Có thể retry theo policy; 412 cần đọc version mới và quyết định lại |
| Upload file | PUT/POST với body streaming | Chỉ khi server semantics và body replayability được bảo đảm |
| Gửi một event/message | POST event endpoint | Cần event ID/dedup contract, không dựa vào method |

Hãy viết contract cụ thể cho mỗi endpoint, chẳng hạn:

```text
Operation: Create order
Method: POST
Endpoint: /v1/orders
Side effect: tạo một order và phát một event OrderCreated
Idempotency: yêu cầu Idempotency-Key
Scope: tenant + operation name + key
Same key + same payload: trả cùng operation/order result
Same key + different payload: từ chối 409
Concurrent duplicate: chỉ một request thực hiện side effect
Retention: giữ record ít nhất bằng retry/reconciliation window
Retry: chỉ dùng lại key và payload ban đầu
Unknown outcome: GET /v1/operations/{operationId}
```

Một policy rõ như trên giúp client và server phối hợp. Nếu không có các điều kiện này, “retry POST an toàn” chỉ là giả định.

## 5. Kết quả không xác định: request có thể đã được server thực hiện

TCP connection failure, timeout và HTTP status không phải lúc nào cũng nói được server đã làm gì. Sau khi client bắt đầu gửi bytes, có thể xảy ra:

1. Client chưa gửi request body, connection lỗi.
2. Client gửi một phần body rồi socket reset.
3. Server nhận đủ body và xử lý, nhưng chưa commit.
4. Server commit nghiệp vụ, nhưng response headers không tới client.
5. Client nhận headers 200, nhưng body bị ngắt trước khi decode hoàn chỉnh.
6. Client nhận đầy đủ response nhưng quá trình lưu kết quả nội bộ thất bại.

Trong nhiều trường hợp client chỉ quan sát được `IOException`, `TimeoutException`, `WebClientRequestException` hoặc response không đầy đủ. Những lỗi này **không cung cấp bằng chứng chắc chắn rằng server chưa thực hiện thao tác**.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Order API
    participant DB as Database
    C->>S: POST /orders + Idempotency-Key
    S->>DB: Insert order
    DB-->>S: Commit thành công
    S--xC: Response bị mất / read timeout
    Note over C: Client không biết order đã được tạo
    C->>S: GET /operations/{key}
    S-->>C: SUCCEEDED + orderId
    Note over C: Đối soát, không tạo order mới
```

### “Request chưa gửi” và “request có thể đã gửi” khác nhau

Nếu DNS lookup thất bại trước khi có connection, attempt đó chưa thể gửi request tới server đích. Nếu TCP connect bị từ chối trước khi gửi application bytes, attempt đó cũng chưa được server HTTP xử lý. Tuy nhiên, **logical operation** có thể đã có attempt trước đó; chỉ xét lỗi của attempt cuối là không đủ.

Nếu socket reset sau khi gửi body, client không thể luôn biết server nhận được bao nhiêu bytes hoặc đã commit chưa. Với request ghi dữ liệu, trạng thái phù hợp có thể là `UNKNOWN`, cần tra cứu bằng operation ID hoặc idempotency key.

**Đừng biến UNKNOWN thành FAILED chỉ vì client không có response.** Điều đó dễ khiến caller tạo một lệnh mới trong khi lệnh trước đã hoàn tất.


## 6. Idempotency key: bảo vệ thao tác POST theo hợp đồng server

Với thao tác tạo mới hoặc command không idempotent theo method, client có thể dùng **idempotency key** nếu API server hỗ trợ. Key là định danh ổn định cho **một logical operation**, được gửi lại nguyên vẹn ở mọi HTTP attempt của cùng thao tác.

RFC 9333 mô tả HTTP header field `Idempotency-Key`. Ví dụ:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: "7f0e6e6d-5f3b-4db9-9f8b-7f40f42c6a10"

{"customerId":"c-42","sku":"SKU-9","quantity":1}
```

Cú pháp của field theo RFC 9333 là Structured Field string, vì vậy ví dụ có dấu nháy kép. Nhiều API hiện hữu dùng dạng key không có dấu nháy theo contract riêng; client phải theo đúng format mà server công bố, không tự giả định mọi API dùng cùng cú pháp.

### Key phải ổn định qua retry

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Order API
    participant DB as Idempotency store + Orders
    C->>C: Tạo operationId và key một lần
    C->>S: POST /orders, key K, payload P
    S->>DB: Atomically reserve K + fingerprint(P)
    S->>DB: Create order và lưu result
    DB-->>S: Commit
    S--xC: Response bị mất
    Note over C: Giữ nguyên K và P
    C->>S: Retry POST /orders, key K, payload P
    S->>DB: Tìm thấy K + cùng fingerprint
    DB-->>S: Trả result đã lưu
    S-->>C: Cùng operation/order result
```

Không sinh key trong mỗi lần gọi hàm gửi request. Ví dụ sai:

```java
// Sai: mỗi retry tạo key mới, server nhìn thấy các operation khác nhau.
Mono.defer(() -> client.post()
        .header("Idempotency-Key", UUID.randomUUID().toString())
        .bodyValue(payload)
        .retrieve()
        .bodyToMono(OrderResult.class));
```

Tạo key ở **ranh giới logical operation**, giữ lại cùng payload và key trong mọi attempt:

```java
String idempotencyKey = operation.idempotencyKey(); // Sinh/lưu một lần.
OrderCommand command = operation.command();          // Payload bất biến.

Mono<OrderResult> call = Mono.defer(() -> client.post()
        .uri("/v1/orders")
        .header("Idempotency-Key", idempotencyKey)
        .bodyValue(command)
        .retrieve()
        .bodyToMono(OrderResult.class));
```

Đoạn trên chỉ minh họa việc giữ key/payload ổn định; tự nó **chưa thêm retry policy**. `Mono.defer` tạo lại request publisher cho mỗi subscription. Đảm bảo `command` có thể serialize lại thành cùng ý nghĩa/body và key được lưu bền vững nếu logical operation phải tồn tại qua process restart.

### Server phải thực hiện deduplication như thế nào?

Chỉ nhận header `Idempotency-Key` mà không có server-side state **không tạo idempotency**. Server cần một hợp đồng xử lý rõ:

1. Xác định **scope** key, ví dụ tenant + API operation + key; không để một tenant chiếm key của tenant khác.
2. Tính request fingerprint từ payload và các field có ảnh hưởng nghiệp vụ; cùng key với payload khác phải bị từ chối hoặc xử lý theo contract.
3. Atomically reserve key trước khi chạy side effect; hai request đồng thời cùng key không được cùng thực hiện nghiệp vụ.
4. Ghi kết quả/operation ID đủ bền vững để request retry có thể nhận lại kết quả trước.
5. Bảo đảm trạng thái idempotency và side effect có tính nhất quán giao dịch; không commit order rồi crash trước khi lưu key/result.
6. Định nghĩa behavior khi request đầu vẫn đang `IN_PROGRESS`: chờ, trả 202/409 hoặc cung cấp operation resource.
7. Giữ record đủ lâu cho retry/reconciliation window; key hết hạn quá sớm có thể khiến một retry muộn tạo side effect lần nữa.

Bảng behavior minh họa:

| Trạng thái key ở server | Request mới | Hành vi cần có theo contract |
| --- | --- | --- |
| Chưa từng thấy key | Key K + payload P | Reserve K rồi thực hiện đúng một lần |
| Đang xử lý key K | Cùng payload P | Không chạy side effect lần hai; trả trạng thái in-progress hoặc chờ |
| Đã hoàn tất key K | Cùng payload P | Trả lại operation/result đã lưu |
| Đã thấy key K | Payload Q khác P | Từ chối conflict/validation; không âm thầm dùng kết quả P cho Q |
| Key thuộc tenant khác | Cùng chuỗi K | Không lộ hoặc dùng chung kết quả giữa tenants |
| Record K đã hết retention | Retry muộn | Semantics phụ thuộc retention contract; client không được giả định dedup còn hiệu lực |

### Lưu key và side effect phải nhất quán

Một cách triển khai phổ biến là đặt idempotency record và nghiệp vụ trong cùng database transaction, hoặc dùng transaction/outbox và state machine để đảm bảo recovery. Nếu order đã commit nhưng idempotency record chưa commit, request retry có thể tạo order trùng. Nếu record đánh dấu `COMPLETED` trước khi side effect hoàn tất, client có thể nhận thành công giả.

Với side effect đi qua nhiều hệ thống (payment provider, message broker, inventory), cần thêm operation ID, outbox/inbox hoặc dedup ở từng ranh giới; một bảng idempotency cục bộ không tự tạo exactly-once end-to-end.

## 7. Conditional request: ETag, If-Match và version

Một request PUT có semantics idempotent vẫn có thể bị **race** khi nhiều client cập nhật cùng resource. Conditional requests giúp chỉ áp dụng thay đổi nếu resource vẫn ở version mà client đã đọc.

Ví dụ server trả:

```http
HTTP/1.1 200 OK
ETag: "profile-v17"
Content-Type: application/json

{"id":"42","displayName":"An","version":17}
```

Client gửi update:

```http
PUT /v1/users/42
If-Match: "profile-v17"
Content-Type: application/json

{"id":"42","displayName":"An Nguyen"}
```

Nếu resource đã đổi bởi client khác, server có thể trả `412 Precondition Failed`. Đây là bảo vệ lost update; nó **không phải lỗi tạm thời để retry nguyên request vô hạn**.

### Retry conditional PUT sau khi response bị mất

Giả sử server đã áp dụng PUT và ETag chuyển thành `"profile-v18"`, nhưng response bị mất. Client gửi lại cùng PUT với `If-Match: "profile-v17"` và nhận 412. Điều này có thể có nghĩa:

- Attempt đầu đã thành công và đổi version.
- Một client khác đã đổi resource trước request của ta.
- Một process khác đã thực hiện một cập nhật khác.

Chỉ status 412 không cho biết nhánh nào đúng. Client cần GET resource/version hiện tại, so sánh trạng thái mong muốn và áp dụng policy nghiệp vụ. Nếu server hỗ trợ operation ID/idempotency key cho cập nhật, cơ chế đó có thể trả kết quả lần đầu rõ ràng hơn.

### If-None-Match cho create-if-absent

```http
PUT /v1/configurations/tenant-42
If-None-Match: *
Content-Type: application/json

{"mode":"STRICT"}
```

Điều kiện `If-None-Match: *` yêu cầu tạo resource chỉ khi nó chưa tồn tại. Lần gửi đầu có thể thành công, lần lặp lại nhận `412 Precondition Failed` vì resource giờ đã tồn tại. Client phải đối chiếu representation/operation, không coi mọi 412 là lỗi server cần retry.

### Idempotent không có nghĩa retry không cần kiểm tra precondition

- `If-Match` và `If-None-Match` bảo vệ state transition khỏi ghi đè race.
- 412 yêu cầu đọc lại state và quyết định; không tự bỏ header để “cho request qua”.
- `ETag` là validator representation, không nhất thiết là operation ID.
- Version tăng ở server có thể làm response lần hai khác response lần đầu dù effect cuối vẫn đúng.
- Một PUT idempotent có side effect ngoài transaction vẫn cần contract bảo vệ side effect đó.

## 8. Request body phải replayable

Một request có semantics idempotent vẫn **không thể retry** nếu client không tạo lại được body đúng cách. Retry không chỉ gửi lại method và URL; nó phải tái tạo payload, headers ký số, content length/encoding và mọi metadata gắn với cùng operation.

| Body source | Có thể replay? | Điều kiện |
| --- | --- | --- |
| DTO/record bất biến | Thường có | Cùng dữ liệu, cùng serialization semantics |
| `byte[]` | Có | Không bị thay đổi giữa attempts |
| Chuỗi JSON đã tạo | Có | Cùng bytes/charset, không sửa nội dung |
| File path | Có thể | File vẫn tồn tại, không đổi nội dung; mở stream mới cho mỗi attempt |
| `InputStream` đã đọc | Thường không | Stream một lần đã ở EOF; cần mở lại từ nguồn |
| Multipart upload | Phụ thuộc | Mỗi part phải mở lại được; boundary/signature/content length được tạo lại đúng |
| `Flux<DataBuffer>` nóng hoặc one-shot | Thường không | Publisher có thể đã tiêu thụ buffer hoặc không phát lại |
| Body lấy từ socket/thiết bị trực tiếp | Thường không | Cần spool/buffer an toàn hoặc giao thức resume riêng |

### Ví dụ upload từ file: tạo stream mới mỗi attempt

```java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

Path file = Path.of("/data/imports/batch.csv");

Mono<UploadReceipt> upload = Mono.defer(() -> {
    // Mỗi subscription tạo một Resource/đường đọc mới từ file.
    FileSystemResource resource = new FileSystemResource(file);

    return client.put()
            .uri("/v1/imports/{id}/content", "batch-42")
            .contentType(MediaType.TEXT_PLAIN)
            .body(BodyInserters.fromResource(resource))
            .retrieve()
            .bodyToMono(UploadReceipt.class);
});
```

Ví dụ minh họa; file cần được bảo vệ khỏi thay đổi giữa các attempts. Nếu request dùng checksum hoặc chữ ký, tính lại từ cùng nội dung và giữ cùng operation metadata. Với file lớn, nên kiểm tra size/checksum trước khi retry và cân nhắc upload session/resumable protocol.

### Những body không nên retry tự động

- `InputStreamResource` trỏ tới stream đã tiêu thụ.
- Publisher được tạo từ buffer pooled đã release.
- Multipart part đọc từ thiết bị/camera một lần.
- Request body có timestamp/random nonce được sinh lại cho mỗi subscription, làm fingerprint khác.
- Signed request có nonce/timestamp hoặc content hash không còn hợp lệ sau thời gian chờ.
- Body lớn không có cách lưu/spool lại an toàn, trong khi API không hỗ trợ resumable upload.

**Replayable body và idempotent operation là hai điều kiện độc lập.** Cần cả hai trước khi tự động gửi lại một request có body.


## 9. HTTP status nào có thể retry?

Status code giúp phân loại response, nhưng **không tự quyết định** thao tác có thể lặp lại an toàn. Cần kết hợp method/endpoint semantics, kết quả attempt, body replayability, retry budget và contract của upstream.

| Status | Ý nghĩa | Policy tham khảo |
| --- | --- | --- |
| `408 Request Timeout` | Server không nhận được request đầy đủ trong thời gian chờ | Có thể retry request idempotent; với non-idempotent cần biết request chưa được áp dụng hoặc có idempotency key |
| `425 Too Early` | Server không muốn xử lý request có thể được gửi sớm qua TLS early data | Có thể thử lại theo hướng dẫn giao thức/transport, tránh lặp side effect |
| `429 Too Many Requests` | Client gửi quá nhiều request trong một khoảng thời gian | Có thể retry sau thời gian chờ được phép, tôn trọng `Retry-After` và giới hạn tải |
| `500 Internal Server Error` | Server gặp lỗi nội bộ | Không tự động coi là transient; side effect có thể đã commit |
| `502 Bad Gateway` | Gateway nhận phản hồi không hợp lệ từ upstream | Có thể retry nếu endpoint idempotent và lỗi có khả năng tạm thời |
| `503 Service Unavailable` | Server tạm thời không sẵn sàng/quá tải/bảo trì | Có thể retry sau backoff hoặc `Retry-After`; tránh tạo retry storm |
| `504 Gateway Timeout` | Gateway không nhận response upstream kịp thời | Kết quả upstream có thể UNKNOWN; với lệnh ghi cần idempotency/reconciliation |
| `409 Conflict` | Request xung đột với trạng thái hiện tại | Không retry nguyên request mù quáng; đọc trạng thái/giải quyết conflict |
| `412 Precondition Failed` | `If-Match`/precondition không còn đúng | Đọc ETag/version mới và quyết định lại |
| `401 Unauthorized` | Thiếu/sai credential hoặc token hết hạn | Có thể refresh token một lần theo contract, sau đó gửi lại nếu request replayable |
| `403 Forbidden` | Không có quyền | Không retry liên tục |
| `404 Not Found` | Không tìm thấy resource/route theo contract | Thường không retry; một số hệ thống eventual consistency cần policy riêng |
| `413 Content Too Large` | Request body vượt giới hạn | Không retry cùng body |
| `400/422` | Request không hợp lệ hoặc validation thất bại | Sửa payload/contract trước khi gửi lại |

Đây là policy tham khảo, không phải danh sách retry bắt buộc trong HTTP. RFC 9110 cho phép một số status như 408/503 đi kèm hướng dẫn thử lại; RFC 6585 định nghĩa 429. Một API có thể quy định riêng status nào tạm thời và status nào chắc chắn không có side effect.

### Vì sao 500 không phải lúc nào cũng retry?

Server có thể thực hiện commit thành công rồi lỗi ở bước serialize response, ghi log, publish event hoặc gọi dependency tiếp theo. Client nhận 500 nhưng transaction nghiệp vụ có thể đã hoàn tất một phần. Chỉ retry khi operation idempotent hoặc có dedup/operation-status contract; nếu không, 500 có thể phải chuyển trạng thái UNKNOWN và đối soát.

### 401 refresh token không phải retry vô hạn

Một interceptor/authenticator có thể refresh token khi nhận 401 rồi gửi lại request **một lần**. Nhưng cần tránh vòng lặp nếu token mới vẫn bị từ chối, tránh refresh đồng thời hàng loạt và bảo đảm body có thể phát lại. Nếu refresh token thất bại hoặc response 403, chuyển lỗi xác thực lên caller theo contract.

## 10. Thuật toán quyết định retry cho từng request

Một policy tốt nên quyết định **trước khi gửi request** request đó thuộc nhóm nào, sau đó mới đánh giá lỗi cụ thể của từng attempt.

```mermaid
flowchart TD
    A["Tạo logical operation"] --> B["Xác định endpoint semantics"]
    B --> C{"Idempotent theo HTTP + business contract?"}
    C -->|Có| D["Kiểm tra body replayable"]
    C -->|Không| E{"Server có idempotency/dedup contract?"}
    E -->|Không| X["Không tự động retry"]
    E -->|Có| D
    D -->|Không| X
    D -->|Có| F["Gửi attempt"]
    F --> G{"Có response / lỗi?"}
    G -->|Thành công hoàn chỉnh| H["Trả kết quả"]
    G -->|HTTP response| I["Phân loại status + headers + contract"]
    G -->|Transport/decode error| J["Phân loại phase và outcome"]
    I --> K{"Lỗi tạm thời và outcome có thể retry?"}
    J --> K
    K -->|Không| L["Trả lỗi hoặc UNKNOWN/reconcile"]
    K -->|Có| M{"Còn deadline, attempt và retry budget?"}
    M -->|Không| L
    M -->|Có| N["Backoff + jitter / Retry-After"]
    N --> F
```

### Checklist trước khi gửi

- Xác định logical operation ID và endpoint semantics.
- Xác định method có idempotent không; nếu không, có idempotency key/server dedup không?
- Chuẩn bị key **một lần** và giữ ổn định qua mọi attempts.
- Xác nhận body có thể tạo lại cùng nội dung; nếu không, tắt retry hoặc dùng resumable protocol.
- Xác định deadline tổng, timeout từng attempt, max attempts và retry budget.
- Xác định status/exception nào có thể retry; các lỗi decode/auth/validation không được mặc định transient.
- Ghi attempt number, correlation ID và operation ID để đối soát.

### Checklist sau mỗi attempt

1. Có nhận được HTTP response hoàn chỉnh không?
2. Nếu có status, contract quy định đây là từ chối cuối, tạm thời, hay kết quả chưa xác định?
3. Nếu lỗi I/O, request đã có thể gửi tới server chưa? Có attempt trước nào đã thành công không?
4. Body có thể phát lại đúng như ban đầu không?
5. Retry có còn nằm trong deadline và ngân sách không?
6. Có `Retry-After` hoặc circuit breaker/bulkhead đang yêu cầu chờ không?
7. Nếu không retry, kết quả nên là FAILED, REJECTED, PENDING hay UNKNOWN?

**Đừng đặt mọi quyết định trong một interceptor chung** nếu nó không biết endpoint semantics. Policy ở tầng client có thể nhận metadata về operation, nhưng service/domain layer phải quyết định những lệnh nào có thể lặp lại.

## 11. Backoff, jitter, deadline và retry budget

Retry tức thời thường làm tình trạng quá tải nặng hơn. Nếu upstream đã chậm, nhiều client cùng gửi lại ngay có thể tạo **retry storm**. Một policy thường dùng exponential backoff có jitter:

```text
baseDelay(n) = min(maxDelay, initialDelay * 2^(n - 1))
fullJitter(n) = random(0, baseDelay(n))

Ví dụ:
retry 1 -> delay ngẫu nhiên trong [0, 200 ms]
retry 2 -> delay ngẫu nhiên trong [0, 400 ms]
retry 3 -> delay ngẫu nhiên trong [0, 800 ms]
retry 4 -> delay ngẫu nhiên trong [0, 1600 ms], tối đa theo cap
```

Trong ví dụ, `n` là số thứ tự lần retry, không phải tổng số request. Jitter phân tán thời điểm thử lại giữa nhiều client, giảm hiện tượng tất cả cùng quay lại ở một thời điểm cố định. Có nhiều thuật toán jitter (full/equal/decorrelated); hãy chọn và ghi rõ semantics, đừng trộn công thức khi tính latency.

### Timeout mỗi attempt khác deadline tổng

Giả sử một logical operation có deadline 5 giây, timeout mỗi attempt 2 giây và có tối đa hai retries. Không thể mặc định chạy đủ 3 lần × 2 giây rồi mới trả kết quả; deadline tổng phải dừng operation khi hết thời gian còn lại.

```text
Operation deadline: 5.0 s
Attempt 1: 1.2 s
Backoff:    0.2 s
Attempt 2: 2.0 s
Remaining:  1.6 s
Attempt 3:  chỉ được chạy nếu timeout + cleanup phù hợp deadline còn lại
```

Một timeout ở tầng HTTP, timeout chờ connection pool, timeout xử lý response body và timeout tổng nghiệp vụ là các đồng hồ khác nhau. Cần truyền **remaining deadline** xuống các lần gọi dependency tiếp theo; không khởi động lại một deadline mới cho mỗi retry.

### Retry budget

Ngoài max attempts cho từng request, hệ thống nên có ngân sách retry ở mức dependency/instance/tenant. Ví dụ cho phép retries chiếm tối đa một tỷ lệ nhất định so với request gốc trong một cửa sổ thời gian; khi budget cạn, fail fast hoặc dùng fallback phù hợp.

Các giới hạn thường cần phối hợp:

- Max attempts (tính rõ attempts hay retries).
- Max elapsed time/deadline tổng.
- Max delay/backoff cap.
- Concurrency/bulkhead và queue hữu hạn.
- Retry budget theo dependency.
- Circuit breaker khi tỷ lệ lỗi cao.
- Rate limit và `Retry-After` từ upstream.

**Retry không phải giải pháp thay thế capacity planning.** Nếu server quá tải kéo dài, retry thêm request chỉ tăng tải. Khi circuit breaker mở hoặc budget cạn, trả lỗi tạm thời rõ ràng và để caller có thể thử lại sau theo policy riêng.

## 12. `Retry-After` và thời điểm thử lại

Response có thể cung cấp header `Retry-After` dưới hai dạng:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
```

```http
HTTP/1.1 429 Too Many Requests
Retry-After: Fri, 11 Dec 2026 10:00:00 GMT
```

Giá trị có thể là **delay-seconds** hoặc **HTTP-date**. Không chỉ parse bằng `Integer.parseInt(...)` vì trường hợp ngày giờ sẽ thất bại. Một parser production cần:

1. Xử lý header vắng mặt hoặc sai định dạng.
2. Phân biệt số giây không âm với HTTP-date.
3. Tính thời gian chờ từ clock hiện tại, xét clock skew nếu dùng date.
4. Áp max delay theo deadline/budget của client.
5. Không retry trước thời điểm server yêu cầu nếu policy đã chấp nhận tuân thủ header.
6. Thêm jitter có kiểm soát khi phù hợp để tránh nhiều client cùng retry chính xác một thời điểm.

Nếu `Retry-After` vượt deadline còn lại, không ngủ đến khi hết deadline rồi vẫn gửi; kết thúc operation theo policy và trả trạng thái phù hợp. Nếu header sai, dùng fallback backoff giới hạn; không coi header do upstream không tin cậy là lệnh được phép chờ vô hạn.

**Không phải mọi 429/503 đều bắt buộc client retry.** Header hướng dẫn thời điểm nếu client chọn retry; semantics của endpoint, idempotency và ngân sách vẫn là điều kiện bắt buộc.

## 13. Tránh retry amplification ở nhiều tầng

Một request có thể được retry ở nhiều lớp:

- HTTP library/transport.
- Spring Cloud LoadBalancer hoặc Feign Retryer.
- Resilience4j retry ở service layer.
- API gateway/service mesh.
- Job queue hoặc caller phía trên.

Nếu mỗi tầng đều cho phép 3 attempts, tổng số request có thể nhân lên nhanh. Ví dụ bốn tầng cùng thử 3 lần mỗi tầng có thể tạo tới `3^4 = 81` attempts tới upstream cho một logical operation, tùy cách lồng retries.

| Tầng | Nên chịu trách nhiệm gì? | Điều cần tránh |
| --- | --- | --- |
| Transport | Kết nối, phát hiện socket hỏng và behavior đặc thù connector | Retry không rõ semantics nghiệp vụ |
| HTTP client | Phân loại I/O/status cơ bản và attempt instrumentation | Retry tất cả exception |
| Service/domain | Quyết định idempotency, operation ID, key và reconciliation | Không biết số retries của tầng dưới |
| Gateway/service mesh | Failover/routing và chính sách retry hạ tầng | Retry POST/streaming request không replayable |
| Job/workflow | Retry dài hạn có state, schedule và dedup | Gửi lại một operation mới khi operation cũ UNKNOWN |

Chọn **một tầng chủ đạo** sở hữu retry policy cho một logical operation; các tầng dưới nên có retry hạn chế và được tính vào tổng attempt budget. Truyền operation ID, idempotency key và deadline xuyên các tầng.

### Lưu ý theo client framework

| Client/framework | Cơ chế cần kiểm tra |
| --- | --- |
| JDK `HttpClient` | Xem behavior của JDK/runtime và transport; đừng giả định mọi I/O error tự retry an toàn |
| OkHttp | Có recovery/retry kết nối trong một số trường hợp; body replayability và method semantics vẫn quan trọng |
| Apache HttpClient 5 | Có retry strategy/handler cấu hình được; cần policy cho method, exception và response |
| Spring `RestClient` / `RestTemplate` | Không có business retry policy tự động chỉ vì dùng API đồng bộ; thường cần wrapper/resilience layer |
| Spring `WebClient` | Reactor `retryWhen` resubscribe publisher; phải bảo đảm body có thể phát lại và deadline tổng |
| Spring Cloud OpenFeign | Spring Cloud OpenFeign thường cấu hình `Retryer.NEVER_RETRY` mặc định; nếu bật Retryer hoặc LoadBalancer retry, phải kiểm tra tổng attempts và semantics của phiên bản |

Không giả định cùng một behavior giữa các phiên bản client. Kiểm tra cấu hình thực tế và test đếm request tới mock server; tránh bật retries ở cả Feign, LoadBalancer và service layer mà không có ngân sách tổng.


## 14. Ví dụ retry có điều kiện với Spring WebClient

Spring `WebClient` dùng Reactor Publisher. `retryWhen(...)` thực hiện resubscribe vào publisher nguồn; điều đó có thể tạo một HTTP request mới. Vì vậy phải **lọc exception/status** và bảo đảm request body có thể phát lại.

### Ví dụ A: GET đọc product với retry giới hạn

```java
import java.net.ConnectException;
import java.net.NoRouteToHostException;
import java.net.SocketTimeoutException;
import java.time.Duration;

import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

record ProductDto(String id, String name) {}

final class ProductGateway {
    private final WebClient client;

    ProductGateway(WebClient client) {
        this.client = client;
    }

    Mono<ProductDto> findProduct(String id) {
        return client.get()
                .uri("/v1/products/{id}", id)
                .retrieve()
                .bodyToMono(ProductDto.class)
                .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                        .maxBackoff(Duration.ofSeconds(2))
                        .jitter(0.5)
                        .filter(this::isRetryableReadFailure)
                        .onRetryExhaustedThrow(
                                (spec, signal) -> signal.failure()))
                .timeout(Duration.ofSeconds(5));
    }

    private boolean isRetryableReadFailure(Throwable error) {
        if (error instanceof WebClientResponseException response) {
            int status = response.getStatusCode().value();
            return status == 408 || status == 429
                    || status == 502 || status == 503 || status == 504;
        }

        return hasCause(error, ConnectException.class)
                || hasCause(error, SocketTimeoutException.class)
                || hasCause(error, NoRouteToHostException.class);
    }

    private boolean hasCause(Throwable error,
                              Class<? extends Throwable> expected) {
        for (Throwable current = error;
             current != null && current.getCause() != current;
             current = current.getCause()) {
            if (expected.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
```

Ở đây `Retry.backoff(2, ...)` cho phép tối đa **hai lần retry sau attempt ban đầu**. `timeout(...)` đặt deadline cho toàn publisher, bao gồm các attempt và backoff trong pipeline. Timeout connect/response ở connector vẫn cần cấu hình riêng.

Ví dụ chỉ retry một số lỗi kết nối/status trên GET. Nó cố ý **không** retry lỗi decode JSON, 400/401/403/404/409/412, SSL handshake/certificate, cancellation hoặc mọi `IOException` tùy tiện. Một DNS lookup thất bại chỉ nên retry nếu classifier biết đó là lỗi resolver tạm thời; NXDOMAIN do tên sai không được giải quyết bằng cách gửi lại liên tục.

Đoạn mẫu chưa đọc `Retry-After`. Với production, bổ sung custom delay generator để xử lý delay-seconds/HTTP-date và retry budget. Status 500 chỉ nên thêm vào allowlist khi contract của upstream xác nhận đây là lỗi transient và request có semantics an toàn.

### Ví dụ B: POST create order với key ổn định

Chỉ dùng retry cho POST nếu server triển khai idempotency key đúng contract như mục 6:

```java
import java.net.ConnectException;
import java.net.NoRouteToHostException;
import java.net.SocketTimeoutException;
import java.time.Duration;

import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

record OrderCommand(String customerId, String sku, int quantity) {}
record OrderResult(String orderId, String status) {}

final class OrderGateway {
    private final WebClient client;

    OrderGateway(WebClient client) {
        this.client = client;
    }

    Mono<OrderResult> createOrder(
            OrderCommand command, String persistedIdempotencyKey) {

        // Key đã được tạo/lưu ở ranh giới logical operation.
        // Cùng key + cùng command được dùng trong mọi subscription.
        return Mono.defer(() -> client.post()
                .uri("/v1/orders")
                .header("Idempotency-Key", persistedIdempotencyKey)
                .bodyValue(command)
                .retrieve()
                .bodyToMono(OrderResult.class))
            .retryWhen(Retry.backoff(2, Duration.ofMillis(250))
                    .maxBackoff(Duration.ofSeconds(2))
                    .jitter(0.5)
                    .filter(this::isRetryableWithKey)
                    .onRetryExhaustedThrow(
                            (spec, signal) -> signal.failure()))
            .timeout(Duration.ofSeconds(6));
    }

    private boolean isRetryableWithKey(Throwable error) {
        if (error instanceof WebClientResponseException response) {
            int status = response.getStatusCode().value();
            return status == 408 || status == 429
                    || status == 502 || status == 503 || status == 504;
        }
        return hasCause(error, ConnectException.class)
                || hasCause(error, SocketTimeoutException.class)
                || hasCause(error, NoRouteToHostException.class);
    }

    private boolean hasCause(Throwable error,
                              Class<? extends Throwable> expected) {
        for (Throwable current = error;
             current != null && current.getCause() != current;
             current = current.getCause()) {
            if (expected.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
```

Đây là mẫu cấu trúc, không phải retry policy hoàn chỉnh cho mọi API. `persistedIdempotencyKey` phải giữ nguyên cho toàn bộ operation; server phải lưu dedup result bền vững. `OrderCommand` cần bất biến và serialize lại cùng ý nghĩa. Với lệnh thanh toán, hãy thêm operation lookup/reconciliation nếu kết quả vẫn UNKNOWN sau khi hết retries.

**Không copy ví dụ B rồi bật retry cho mọi POST.** Nếu upstream không có idempotency key/dedup contract, hãy bỏ `retryWhen` cho thao tác tạo mới hoặc thiết kế lại API.

### Không đọc body trong status handler chỉ để quyết định retry

Với `retrieve().onStatus(...)`, status handler nên ánh xạ error response thành exception có metadata cần thiết (status, Retry-After, remote code) và giữ giới hạn body. Tránh đọc một body không giới hạn chỉ để log hoặc phân loại. Nếu cần đọc response tùy chỉnh, `exchangeToMono(...)` cho phép ứng dụng tự chịu trách nhiệm tiêu thụ/release body.

## 15. Kiểm thử retry: đếm attempts và mô phỏng response bị mất

Kiểm thử phải chứng minh **số HTTP attempts** và **số side effects nghiệp vụ** là hai con số khác nhau. Với retry idempotent, có thể có hai HTTP requests nhưng server chỉ thực hiện side effect một lần.

### Test GET: 503 rồi 200

Dùng MockWebServer để enqueue response lỗi tạm thời rồi response thành công. Assert client retry đúng số lần và trả kết quả cuối. Cần dùng timeout đủ rộng để bao gồm backoff; không dùng test thời gian chính xác quá nhỏ vì scheduler/CI có jitter.

### Test POST: server commit rồi đóng connection

Một test server có thể mô phỏng:

1. Nhận POST có key K và payload P.
2. Lần đầu ghi operation/result vào store mô phỏng, tăng bộ đếm side effect, rồi đóng socket trước khi trả response.
3. Client không nhận được response và retry cùng K/P.
4. Server tìm thấy K, fingerprint giống P và trả lại result đã lưu.
5. Assert server chỉ thực hiện side effect một lần dù nhận hai HTTP requests.

Ví dụ dispatcher minh họa với OkHttp MockWebServer 4.x:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import okhttp3.mockwebserver.SocketPolicy;

record StoredResult(String requestBody, String responseBody) {}

AtomicInteger sideEffects = new AtomicInteger();
ConcurrentHashMap<String, StoredResult> idempotencyStore =
        new ConcurrentHashMap<>();

Dispatcher dispatcher = new Dispatcher() {
    @Override
    public MockResponse dispatch(RecordedRequest request) {
        String key = request.getHeader("Idempotency-Key");
        String body = request.getBody().readUtf8();

        if (key == null) {
            return new MockResponse().setResponseCode(400);
        }

        StoredResult existing = idempotencyStore.get(key);

        if (existing == null) {
            StoredResult created = new StoredResult(
                    body, "{\"orderId\":\"order-42\",\"status\":\"CREATED\"}");
            existing = idempotencyStore.putIfAbsent(key, created);

            if (existing == null) {
                sideEffects.incrementAndGet();
                // Mô phỏng server đã xử lý request nhưng response mất.
                return new MockResponse()
                        .setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST);
            }
        }

        if (!existing.requestBody().equals(body)) {
            return new MockResponse()
                    .setResponseCode(409)
                    .setBody("{\"code\":\"IDEMPOTENCY_KEY_REUSED\"}");
        }

        return new MockResponse()
                .setResponseCode(201)
                .addHeader("Content-Type", "application/json")
                .setBody(existing.responseBody());
    }
};
```

Đoạn dispatcher mô phỏng một server **tuần tự hóa đơn giản** để giải thích ý tưởng; nó chưa phải triển khai idempotency production an toàn cho concurrent duplicates, crash recovery hoặc transaction với database. Trong server thật, việc reserve key, xử lý IN_PROGRESS, commit side effect và lưu response phải được đồng bộ/atomic theo contract.

Test cuối cần assert:

| Assertion | Kết quả kỳ vọng |
| --- | --- |
| Số request POST nhận bởi server | 2 |
| Số side effect tạo order | 1 |
| Idempotency key của hai request | Giống nhau |
| Request body của hai lần | Giống nhau theo fingerprint |
| Response sau retry | Trả lại order ID/result đã lưu |
| Thử lại cùng key với payload khác | HTTP 409/contract conflict |
| Gửi cùng key đồng thời | Chỉ một side effect; request còn lại nhận in-progress/result |

### Ma trận test rộng hơn

| Kịch bản | Điều cần xác minh |
| --- | --- |
| GET 503 rồi 200 | Retry đúng số attempts, response cuối được trả |
| GET 404 | Không retry |
| GET 429 có Retry-After | Delay tuân theo header trong deadline |
| PUT cùng URI/body | Server state cuối không đổi sau retry |
| DELETE lặp | Không xóa nhầm resource mới tái sử dụng cùng ID |
| POST không idempotency key, mất response | Không tự retry |
| POST cùng key/body, response mất sau commit | Retry không nhân side effect |
| Cùng key nhưng body khác | Server từ chối theo contract |
| Hai POST cùng key đồng thời | Chỉ một side effect; request còn lại nhận in-progress/result |
| Body InputStream one-shot | Retry bị chặn hoặc body được mở lại đúng cách |
| Upload file replayable | Bytes/checksum mọi attempt giống nhau |
| HTTP 412 | Đọc lại version, không retry nguyên request mù |
| Timeout tổng hết | Dừng retry, không vượt deadline |
| Circuit breaker mở/retry budget cạn | Không tạo thêm request |
| Retry nhiều tầng | Tổng attempts nằm trong ngân sách được cấu hình |
| Server commit rồi body response bị cắt | Operation chuyển UNKNOWN/reconcile, không báo success giả |

## 16. Tình huống thực hành: thanh toán có thể bị gửi hai lần

Một ứng dụng đặt hàng gửi:

```http
POST /v1/payments
Content-Type: application/json

{"orderId":"order-42","amount":"129000","currency":"VND"}
```

Payment service nhận request, trừ tiền thành công, nhưng gateway đóng connection trước khi response về client. Client nhận timeout. Nhóm phát triển đề xuất retry ba lần với exponential backoff.

### Đánh giá

- Method POST không tự idempotent.
- Server có thể đã commit payment ở lần đầu.
- Retry ba lần với key mới có thể tạo thêm ba payment.
- Chỉ dựa vào HTTP 504/timeout không chứng minh giao dịch thất bại.
- Body JSON có thể replayable, nhưng điều đó **không làm thao tác trở thành idempotent**.
- Nếu payment API có idempotency key và dedup bền vững, retry cùng key/body có thể an toàn theo contract.
- Nếu không có, client cần truy vấn trạng thái giao dịch hoặc chuyển UNKNOWN cho quy trình đối soát.

### Thiết kế phù hợp

1. Tạo operation ID và idempotency key **một lần** trước khi gửi payment.
2. Lưu key và fingerprint payload đủ bền vững để client process restart không sinh operation mới.
3. Gửi POST với cùng key cho mọi attempt thuộc operation.
4. Payment service atomically reserve key, thực hiện charge đúng một lần và lưu transaction/result.
5. Nếu request trùng khi operation đang xử lý, trả trạng thái PENDING/IN_PROGRESS theo contract.
6. Nếu response mất, client tra cứu operation bằng ID/key trước hoặc retry cùng key nếu server cho phép.
7. Chỉ kết luận CONFIRMED_SUCCESS khi nhận result/lookup đáng tin cậy; nếu chưa xác định, giữ UNKNOWN và tiếp tục reconciliation.
8. Không để gateway, Feign, HTTP client và service layer cùng retry ba lần mà không có tổng attempt budget.

### Câu hỏi tự kiểm tra

1. Idempotency khác safe ở điểm nào?
2. Vì sao DELETE có thể trả 204 lần đầu và 404 lần sau mà vẫn idempotent?
3. POST search có thể retry an toàn trong trường hợp nào?
4. Vì sao PATCH append item thường không idempotent?
5. Một PUT có side effect gửi email mỗi lần có còn idempotent theo business contract không?
6. Timeout sau khi server commit có thể cho client biết điều gì?
7. Idempotency key phải được sinh ở mỗi HTTP attempt hay mỗi logical operation?
8. Vì sao server cần lưu fingerprint payload cùng key?
9. Một request có body one-shot có thể retry dù method idempotent không?
10. Vì sao 500/504 không chứng minh server đã rollback?
11. `If-Match` trả 412 cần xử lý ra sao?
12. Retry-After có thể có những định dạng nào?
13. Vì sao retry ở nhiều tầng có thể khuếch đại tải?
14. `bodyToMono(...).retryWhen(...)` có gửi lại request không, và cần điều kiện gì?
15. Khi nào kết quả nên là UNKNOWN thay vì FAILED?

**Gợi ý:** (1) Safe không yêu cầu thay đổi trạng thái; idempotent cho phép thay đổi nhưng lặp lại cùng hiệu ứng. (2) Response khác nhưng trạng thái cuối giống. (3) Contract bảo đảm không side effect và body replayable. (4) Mỗi lần append có thể thêm bản sao. (5) Không nếu email là side effect phải thực hiện đúng một lần. (6) Không thể biết chắc nếu response mất. (7) Mỗi logical operation. (8) Ngăn cùng key được dùng cho payload khác. (9) Không, body phải replayable. (10) Server có thể commit trước khi lỗi trả response. (11) Đọc version/state mới rồi quyết định lại. (12) Delay-seconds hoặc HTTP-date. (13) Attempts nhân qua các tầng. (14) Reactor resubscribe publisher; cần policy và body phát lại. (15) Khi request có thể đã được server thực hiện nhưng client thiếu bằng chứng kết quả.

## 17. Checklist triển khai retry an toàn

- [ ] Phân biệt safe, idempotent và cacheable; không dùng chúng như từ đồng nghĩa.
- [ ] Đánh giá **request cụ thể và endpoint contract**, không chỉ nhìn HTTP method.
- [ ] Xác định side effect nghiệp vụ, kể cả event, email, audit, payment và downstream calls.
- [ ] Phân biệt lỗi trước khi gửi với lỗi sau khi request có thể đã tới server.
- [ ] Với POST/PATCH non-idempotent, chỉ retry khi có idempotency/dedup contract hoặc bằng chứng request chưa được áp dụng.
- [ ] Sinh idempotency key ở ranh giới logical operation; giữ cùng key và payload qua mọi attempts.
- [ ] Server lưu key, fingerprint, state và result đủ bền vững; xử lý concurrent duplicates và key retention.
- [ ] Dùng ETag/If-Match/version để ngăn lost update; không retry 412 mù quáng.
- [ ] Kiểm tra body replayability; mở lại file/stream và tạo publisher mới khi cần.
- [ ] Chỉ retry lỗi/status transient theo allowlist và contract; không retry validation, auth hoặc decode errors vô hạn.
- [ ] Parse Retry-After đúng cả delay-seconds và HTTP-date; giới hạn theo deadline.
- [ ] Dùng exponential backoff, jitter, attempt cap, deadline tổng và retry budget.
- [ ] Chọn một tầng chủ đạo điều phối retries; tính cả transport, Feign, LoadBalancer, gateway và workflow.
- [ ] Ghi attempt number, operation ID, correlation ID và outcome; không log token/PII.
- [ ] Kiểm thử server commit rồi response mất, cùng key/body, concurrent duplicate và key reuse với payload khác.
- [ ] Khi không thể xác nhận kết quả, giữ UNKNOWN và reconciliation thay vì tự tuyên bố FAILED hoặc gửi operation mới.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — safe methods, idempotent methods, method semantics, status codes và `Retry-After`.
- [RFC 9333 — The Idempotency-Key HTTP Header Field](https://www.rfc-editor.org/rfc/rfc9333) — format và semantics của header idempotency key.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) — HTTP 429 Too Many Requests.
- [RFC 8470 — Using Early Data in HTTP](https://www.rfc-editor.org/rfc/rfc8470) — HTTP 425 Too Early và xử lý request trong TLS early data.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789) — PATCH và yêu cầu atomic application của patch document.
- [RFC 9110 — Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110#section-13) — validators, `If-Match`, `If-None-Match` và preconditions.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — xử lý HTTP response và reactive client pipeline.
- [Project Reactor — Retry](https://projectreactor.io/docs/core/release/api/reactor/util/retry/Retry.html) — retry specification và backoff.
- [Spring Cloud OpenFeign Reference](https://docs.spring.io/spring-cloud-openfeign/reference/) — Feign retryer, client configuration và load balancing.
- [Resilience4j Retry](https://resilience4j.readme.io/docs/retry) — retry configuration, attempts và interval functions.
