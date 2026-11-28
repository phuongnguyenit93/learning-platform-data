# Thiết kế idempotency key theo phạm vi người gọi và thao tác

Ứng dụng bán hàng gọi `POST /v1/reservations` để giữ ba sản phẩm cho một đơn. API đã tạo bản giữ hàng, nhưng response bị mất vì kết nối gián đoạn. Client không biết thao tác **đã thành công hay chưa**, nên gửi lại request. Nếu server tạo thêm một bản giữ hàng, tồn kho bị trừ hai lần. Nhưng nếu server chỉ cấm mọi request trùng nội dung, hai đơn hàng khác nhau có cùng SKU và số lượng lại vô tình bị xem là một.

**Idempotency key** giúp client và server thống nhất: *“Đây là lần thử lại của cùng một thao tác logic, hay là một thao tác mới?”* Thiết kế đúng không chỉ là có header `Idempotency-Key`, mà còn phải xác định **khóa có hiệu lực cho người gọi nào, loại thao tác nào, với nội dung request nào, trong bao lâu và khi hai lần gọi đến đồng thời thì server hành xử ra sao**.

Bài thuộc chương **Tính lũy đẳng, đồng thời và tính nhất quán** trong module **INTEGRATION_API_FUNDAMENTALS**. Module xây nền tảng thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, dữ liệu và HTTP tới lỗi, phiên bản, khả năng tương thích, bảo mật, độ tin cậy và hiệu năng. Bài học tập trung vào **phạm vi nhận diện một thao tác logic** và những bảo đảm kỹ thuật cần có để việc retry an toàn theo hợp đồng.

Các hostname, ID, mã lỗi, TTL và quy tắc status trong bài là **thiết kế minh họa**. `Idempotency-Key` được nhiều API sử dụng theo hợp đồng riêng; đừng suy luận rằng chỉ gửi header này thì mọi HTTP server tự hỗ trợ hoặc bảo đảm hành vi giống nhau.

## 1. Tình huống căn bản: response mất, kết quả chưa rõ

Ví dụ tạo reservation:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 7f419cea-2f50-4db4-956b-9db8788e42b8

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 3}]
}
```

Nếu lần gọi đầu xử lý thành công:

```http
HTTP/1.1 201 Created
Location: /v1/reservations/res_8472
Content-Type: application/json
Cache-Control: no-store

{
  "id": "res_8472",
  "externalOrderId": "order-1042",
  "status": "reserved"
}
```

Nhưng client có thể chỉ thấy timeout. Nó phải phân biệt ba khả năng:

1. Request **chưa tới server**.
2. Request đã tới nhưng **chưa hoàn tất**.
3. Thao tác đã **commit**, chỉ có response không tới client.

Không thể suy ra khả năng nào từ một timeout đơn thuần. Nếu API hỗ trợ idempotency theo hợp đồng, client retry **cùng thao tác logic với cùng key**, còn server nhận diện để **không lặp lại side effect đã hoàn tất**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Ứng dụng bán hàng
    participant A as Reservation API
    participant D as Reservation DB
    C->>A: POST create + key K
    A->>D: Claim K và tạo res_8472
    D-->>A: Commit thành công
    A--xC: 201 Created bị mất trên mạng
    Note over C: Kết quả không rõ, không tạo key mới
    C->>A: Retry cùng POST + key K
    A->>D: Tìm kết quả đã ghi cho K
    D-->>A: Completed -> res_8472
    A-->>C: Trả kết quả đã cam kết
    Note over C,A: Một thao tác logic, không tạo res thứ hai
```

### 1.1. Vì sao request body giống nhau chưa đủ?

Hai khách hàng có thể cùng đặt ba sản phẩm `SKU-101`; một khách hàng cũng có thể chủ động tạo **hai đơn độc lập có cùng nội dung**. Nếu server deduplicate dựa duy nhất trên `JSON body`, nó sẽ từ chối những thao tác hợp lệ.

Ngược lại, chỉ dựa vào một chuỗi `Idempotency-Key` toàn hệ thống có thể làm **hai người gọi khác nhau vô tình hoặc cố ý đụng nhau**, đặc biệt nếu server trả lại response đã cache cho caller không có quyền.

Vì vậy **key phải nằm trong namespace cụ thể**, còn request phải có cơ chế kiểm tra tương đương khi key được dùng lại.

## 2. Idempotency của HTTP khác idempotency key ứng dụng

Theo ngữ nghĩa HTTP, một method **idempotent** khi nhiều request giống nhau có **tác động dự định** như một request. `GET` và `PUT` được định nghĩa là idempotent theo semantics, còn `POST` không mặc định có tính chất ấy. **Safe** và **idempotent** không phải một: `DELETE` là idempotent theo ngữ nghĩa method nhưng không safe vì nó thay đổi trạng thái.

| Khái niệm | Ví dụ | Điều nên hiểu |
| --- | --- | --- |
| **HTTP method idempotence** | Gửi lại `PUT /resource/7` với cùng representation | Tác động dự định tương đương một lần theo semantics; response từng lần không nhất thiết giống từng byte. |
| **Idempotency key ứng dụng** | Gửi lại `POST /reservations` với cùng key | Provider nhận diện **cùng thao tác logic** để ngăn side effect bị nhân đôi theo chính sách đã công bố. |
| **Request ID** | `X-Request-Id: req-981` | Định danh một lần truyền/quan sát request; không tự ngăn tạo trùng giao dịch. |
| **Business ID** | `externalOrderId: order-1042` | Định danh đối tượng nghiệp vụ; có thể là ràng buộc uniqueness riêng, không tự thay thế mọi idempotency key. |
| **Concurrency validator** | `ETag`, `If-Match` | Ngăn cập nhật dựa trên phiên bản cũ, giải quyết bài toán **lost update**; khác với retry-duplicate. |
| **Message deduplication ID** | `eventId: evt-29` | Giúp consumer xử lý lại event nhưng cần phạm vi producer/event riêng. |

Ví dụ `POST` tạo reservation với key là **một cam kết bổ sung** của endpoint, không làm `POST` trở thành HTTP safe. Endpoint vẫn có thể thay đổi dữ liệu và response sau retry có thể có header thời gian/trace khác.

### 2.1. “Idempotent” không có nghĩa không có hoạt động lần thứ hai

Khi retry, server vẫn phải nhận request, xác thực, kiểm tra phạm vi, truy vấn idempotency store và trả response. Hệ thống có thể ghi **access log riêng cho mỗi lần nhận**. Cam kết chính là không lặp lại **side effect nghiệp vụ thuộc phạm vi được bảo vệ**, không phải CPU, network hay log chỉ chạy đúng một lần.

### 2.2. Idempotency key không tạo exactly-once thần kỳ

Trên mạng không đáng tin, hệ thống thường có request hoặc message được gửi **ít nhất một lần**. Idempotency là cách đạt kết quả nghiệp vụ **không bị nhân đôi** khi xử lý trùng, trong điều kiện có đủ lưu trạng thái và ràng buộc.

Nếu API gọi một dịch vụ bên ngoài không hỗ trợ idempotency và mất kết nối sau khi bên ngoài đã commit, **database của API không thể tự chứng minh kết quả ở dịch vụ kia**. Phải thiết kế đối soát bằng mã giao dịch, chuyển tiếp key tới provider nếu họ hỗ trợ, hoặc có workflow phục hồi phù hợp.

## 3. Ba thành phần tạo danh tính một thao tác logic

Một thiết kế thực dụng:

```text
logicalAttempt = (
  callerScope,
  operationScope,
  idempotencyKey
)
```

Và gắn:

```text
requestFingerprint = H(canonicalSemanticRequest)
```

Các giá trị ấy phục vụ **hai câu hỏi khác nhau**:

- `callerScope + operationScope + key`: request mới có phải là **lần gửi lại cùng danh tính thao tác** không?
- `requestFingerprint`: một key đã được dùng có đang bị **tái sử dụng cho nội dung khác** không?

### 3.1. Phạm vi người gọi (`callerScope`)

| Lựa chọn scope | Khi có thể phù hợp | Rủi ro nếu chọn sai |
| --- | --- | --- |
| **Tenant ID đã xác minh** | Tất cả client trong một tenant dùng chung namespace thao tác theo business policy | Hai ứng dụng trong cùng tenant có thể đụng key hoặc đọc nhầm kết quả nếu kiểm tra quyền thiếu. |
| **Tenant + client ID đã xác thực** | Mỗi ứng dụng tích hợp có namespace riêng | Cùng một thao tác chuyển sang client ID khác có thể không dedup được. |
| **Tenant + subject ID ổn định** | Thao tác theo người dùng, cùng user trên nhiều thiết bị muốn dùng chung namespace | User đổi tài khoản/identity linkage có thể thay scope; không đủ để phân quyền theo object. |
| **Tenant + client ID + subject ID** | Phân tách chặt cả ứng dụng và người dùng | Khi client refresh/delegate khác cách hoặc hành động được service thực hiện thay user, cần thống nhất key nào được reuse. |
| **Partner/workload identity** | M2M API với một identity riêng mỗi đối tác | Không được lấy `partnerId` từ body tự khai; phải xác minh ở token/mTLS/registry. |

Không có công thức duy nhất cho mọi endpoint. **Chọn scope là quyết định về nghiệp vụ và bảo mật**, không chỉ cách đặt unique index. Ví dụ trong bài sử dụng:

```text
callerScope = (
  authenticatedTenantId,
  authenticatedClientId
)
```

Tức hai client `sales-web` và `erp-sync` trong cùng tenant có namespace key **khác nhau**, còn token của `sales-web` được refresh với cùng client identity không tạo namespace mới.

Một hệ thống **user-facing** có thể cần thêm `subjectId` vào scope hoặc đưa quyền chi tiết hơn vào kiểm soát replay; phải công bố chính sách đó. Không nên lấy **bearer token raw** làm phần scope: token thay khi refresh dù người gọi logic không đổi, đồng thời không nên giữ token trong idempotency store.

### 3.2. Phạm vi thao tác (`operationScope`)

Ví dụ:

```text
operationScope = "reservation.create.v1"
operationScope = "reservation.cancel.v1"
operationScope = "payment.capture.v1"
operationScope = "payment.refund.v1"
```

Mục tiêu là để **cùng một key**, nếu được client tái sử dụng, không làm endpoint tạo giữ hàng bị hiểu là endpoint hoàn tiền. Có thể dùng `HTTP method + route template + phiên bản hợp đồng`, hoặc một **operation ID ổn định** trong registry.

| Cách định danh thao tác | Ưu điểm | Điều cần quản lý |
| --- | --- | --- |
| `POST /v1/reservations` | Dễ hiểu, gắn rõ endpoint | Redirect route, alias, version và path parameter có thể đổi. |
| `reservation.create.v1` | Danh tính logic không phụ thuộc route vật lý | Cần registry, policy và quản lý nghĩa khi version thay đổi. |
| `POST /v1/reservations/{id}/confirm` | Rõ loại thao tác | Phải quyết định có bao gồm **resource ID cụ thể** trong scope hay fingerprint. |

**Không nên lấy raw URL đầy đủ tùy ý** làm operation scope rồi mặc nhiên tin nó ổn định. Thứ tự query parameter, percent-encoding, trailing slash hoặc hostname có thể khác dù cùng tác vụ. Nên nhận diện theo **route đã được server match và chuẩn hóa**, không theo một chuỗi do client tự khai.

### 3.3. Key do client tạo (`idempotencyKey`)

Key là một **opaque identifier** cho **một thao tác logic**. Client thường tạo bằng bộ sinh ngẫu nhiên mật mã hoặc UUID phiên bản được chọn phù hợp, ví dụ UUID v4:

```text
7f419cea-2f50-4db4-956b-9db8788e42b8
```

Nguyên tắc:

- **Một thao tác mới → key mới.** Hai đơn khác nhau cùng body không được dùng chung key.
- **Retry cùng thao tác → dùng lại key cũ.** Không tạo key mới chỉ vì HTTP timeout.
- Key có entropy đủ cao để giảm va chạm/đoán mò; có giới hạn độ dài và tập ký tự theo hợp đồng.
- Không nhúng access token, email, số điện thoại hoặc dữ liệu nhạy cảm vào key.
- Không lấy `Date.now()` hay một số tăng đơn giản làm key “đủ duy nhất” cho nhiều thiết bị/client nếu không có phương án phối hợp chắc chắn.
- Client phải **giữ key** xuyên suốt retry hoặc khởi động lại nếu nghiệp vụ cần; việc giữ key cũng phải giới hạn thời gian theo policy.

Một key **không phải chứng chỉ phân quyền**. Người biết key không mặc nhiên được quyền đọc kết quả; server luôn phải kiểm tra authentication/authorization khi replay.

## 4. Tại sao phải kết hợp caller, operation và key?

Giả sử hai tenant cùng dùng key `K`:

| Request | Caller scope | Operation scope | Key | Kết luận theo hợp đồng |
| --- | --- | --- | --- | --- |
| A1 | `tenant-A / sales-web` | `reservation.create.v1` | `K` | Lần đầu, xử lý mới. |
| A2 | `tenant-A / sales-web` | `reservation.create.v1` | `K` | **Cùng namespace**: kiểm fingerprint và replay. |
| B1 | `tenant-B / sales-web` | `reservation.create.v1` | `K` | Namespace khác, thao tác độc lập. |
| A3 | `tenant-A / erp-sync` | `reservation.create.v1` | `K` | Client khác, thao tác độc lập theo chính sách bài. |
| A4 | `tenant-A / sales-web` | `reservation.cancel.v1` | `K` | Operation khác, không đánh đồng với tạo reservation. |
| A5 | `tenant-A / sales-web` | `reservation.create.v1` | `K` nhưng body khác | **Lỗi reuse key**; không tạo thao tác mới với cùng danh tính. |

**Nếu chỉ lưu key toàn cục**, A1 và B1 có thể va chạm. Đây không chỉ là lỗi trải nghiệm: một implementation sai có thể trả ID hoặc body reservation của tenant A cho tenant B. Nếu chỉ kiểm caller mà không kiểm operation, key `K` dùng để hủy có thể bị hiểu là đã tạo xong; đó là nhầm lẫn nghiêm trọng.

### 4.1. Kiểm tra authorization trước và sau khi lookup

Một thứ tự suy nghĩ an toàn:

1. Xác thực request, xác định **principal/tenant/client** từ nguồn tin cậy.
2. Xác định operation đã được route tới và kiểm tra **quyền gọi operation**.
3. Kiểm tra format/độ dài key và giới hạn request.
4. Lấy hoặc claim record theo **scope đầy đủ**; kiểm fingerprint.
5. Nếu record hoàn tất, **không trả dữ liệu trái quyền** dù key đúng. Có thể cần kiểm tra quyền trên resource kết quả với trạng thái mới nhất.
6. Nếu record mới, thực hiện logic nghiệp vụ cùng các ràng buộc nhất quán/authorization tương ứng.

Không lấy `tenantId` trong JSON body hoặc header như `X-Tenant-Id` do caller tự khai làm namespace đáng tin. Nếu service-to-service truyền ngữ cảnh qua gateway, ranh giới header phải được bảo vệ và không cho bypass.

### 4.2. Thay đổi vai trò/quyền giữa hai lần gọi

Một lần retry có thể diễn ra **sau khi quyền của người dùng bị thu hồi**. Việc idempotency store đã lưu response `201` không cho phép caller hiện tại **vượt qua authorization** để lấy dữ liệu nhạy cảm.

Hợp đồng nên xác định rõ:

- Người gọi có cần quyền **gọi endpoint** ở mỗi lần retry không?
- Nếu resource được tạo nhưng caller hiện không còn quyền đọc, response replay sẽ được **từ chối/giảm thông tin** ra sao?
- Có trả cùng `Location`, hay chỉ trả trạng thái không tiết lộ dữ liệu?
- Khi user đổi tenant hoặc client ID, một key cũ có còn nằm trong namespace của họ không?

Điều này đòi hỏi **định nghĩa tương thích**: lời hứa “replay chính xác response cũ” cần được giới hạn bởi **bảo mật và những header động hợp lý**, không nên thành cơ chế làm rò dữ liệu.

## 5. Fingerprint: ngăn một key dùng cho hai request khác nhau

Nếu client gửi cùng key cho hai request:

```http
POST /v1/reservations HTTP/1.1
Idempotency-Key: 7f419cea-2f50-4db4-956b-9db8788e42b8
Content-Type: application/json

{"externalOrderId":"order-1042","items":[{"sku":"SKU-101","quantity":3}]}
```

sau đó:

```http
POST /v1/reservations HTTP/1.1
Idempotency-Key: 7f419cea-2f50-4db4-956b-9db8788e42b8
Content-Type: application/json

{"externalOrderId":"order-1042","items":[{"sku":"SKU-101","quantity":7}]}
```

thì **đây không phải một retry tương đương**: số lượng thay đổi từ 3 thành 7. Nếu server chỉ tìm key rồi replay thành công, client có thể tưởng yêu cầu 7 sản phẩm được đáp ứng; nếu server lặng lẽ tạo thêm reservation, ý nghĩa “cùng key” bị phá vỡ.

Hợp đồng nên **từ chối reuse key với request không tương đương** bằng mã lỗi ổn định, chẳng hạn `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST`.

### 5.1. Những gì thuộc fingerprint?

Không chỉ hash body raw rồi xem là đủ. Tùy endpoint, “cùng thao tác” có thể phụ thuộc vào:

| Thành phần | Ví dụ | Có thể ảnh hưởng semantics? |
| --- | --- | --- |
| HTTP method và logical operation | `POST reservation.create.v1` | Có, thường đã nằm trong `operationScope`. |
| Resource/path params | `/reservations/res_8472/confirm` | Có: confirm hai reservation khác nhau không tương đương. |
| Query params nghiệp vụ | `?dryRun=true` | Có nếu làm thay đổi hành vi. |
| Body fields | SKU, quantity, currency, order ID | Có, phải được so sánh. |
| Header nghiệp vụ | `If-Match`, phiên bản xử lý được thương lượng | Có nếu ảnh hưởng điều kiện/hành vi. |
| `Authorization` raw token | Token thay sau refresh | **Không** nên hash token; dùng caller scope đã xác minh. |
| `User-Agent`, `X-Request-Id`, trace headers | Thay theo mỗi lần thử | Thường **không**, vì không đổi thao tác logic. |
| `Accept-Language` | Có thể đổi ngôn ngữ response | Phải chọn policy: có ảnh hưởng fingerprint/response representation hay không. |

Trong ví dụ `reservation.create.v1`, fingerprint có thể được xây từ:

```json
{
  "semanticVersion": 1,
  "method": "POST",
  "operation": "reservation.create.v1",
  "path": "/v1/reservations",
  "business": {
    "externalOrderId": "order-1042",
    "warehouseId": "WH-HCM",
    "items": [{"sku": "SKU-101", "quantity": 3}]
  }
}
```

Server kiểm tra/chuẩn hóa dữ liệu theo schema rồi tính digest, ví dụ SHA-256 trên biểu diễn canonical đã quy định. Việc chọn SHA-256 là ví dụ kỹ thuật cho **so sánh fingerprint**, không phải bằng chứng xác thực caller.

### 5.2. JSON không có một dạng byte duy nhất

Hai JSON này có thể cùng ý nghĩa:

```json
{"warehouseId":"WH-HCM","quantity":3}
```

```json
{"quantity":3,"warehouseId":"WH-HCM"}
```

Nếu hash **raw bytes**, chúng cho digest khác dù có cùng key/value. Ngược lại, chuẩn hóa tùy tiện có thể khiến hai yêu cầu khác ý nghĩa bị coi là giống. Cần chọn rõ:

**Chính sách A — So raw body bytes.** Đơn giản, dự đoán được ở tầng transport, nhưng client phải gửi lại đúng byte; thay thứ tự key, khoảng trắng hoặc encoding có thể bị coi là request khác.

**Chính sách B — So semantic canonical form.** Parse/validate, chuẩn hóa một cách được định nghĩa (field order, số decimal, timezone, default fields, array semantics), rồi hash. Phức tạp hơn nhưng phù hợp với các SDK có cách serialize JSON khác nhau.

Với bài này chọn **semantic fingerprint có phiên bản**. Các quy tắc quan trọng:

- **Object field order** có thể chuẩn hóa; **array order** chỉ được đổi nếu nghiệp vụ coi array là một tập không thứ tự.
- `null`, field vắng mặt và giá trị mặc định có thể **khác nghĩa**; không tự gộp.
- `1`, `1.0` và `"1"` có thể tương đương hoặc không, tùy schema decimal/integer/string.
- Timestamp có offset khác nhau nhưng cùng instant có thể được chuẩn hóa **nếu** contract dùng instant, không phải calendar date.
- Nếu API thay default value hoặc đổi thuật toán canonicalization, cần quản lý `fingerprintVersion` để retry đang tồn tại không bị sai.

**Không canonicalize trước khi validate quyền và schema.** Chỉ những field đã được phép và có ngữ nghĩa rõ mới nên được sử dụng để quyết định request equivalence.

### 5.3. Có nên cho phép “bỏ qua thay đổi không quan trọng”?

Ví dụ message gửi tới khách hàng có trường `note` chỉ để hiển thị, không đổi side effect đặt giữ hàng. Provider **có thể** quyết định không đưa field ấy vào fingerprint, nhưng phải cân nhắc response replay: lần retry với note mới sẽ không làm note được cập nhật. Nếu client tưởng note mới có hiệu lực, vẫn xảy ra hiểu nhầm.

Chính sách an toàn, dễ giải thích là: **mọi field làm thay đổi tác dụng hoặc response cam kết phải được xét**. Nếu có field bỏ qua, ghi rõ trong contract.

## 6. Vòng đời của một key và idempotency record

Một record minh họa:

```json
{
  "scope": {
    "tenantId": "tenant-A",
    "clientId": "sales-web",
    "operationId": "reservation.create.v1"
  },
  "idempotencyKey": "7f419cea-2f50-4db4-956b-9db8788e42b8",
  "fingerprintVersion": 1,
  "requestFingerprint": "sha256:<digest>",
  "state": "COMPLETED",
  "resourceId": "res_8472",
  "createdAt": "2026-11-27T09:00:00Z",
  "completedAt": "2026-11-27T09:00:01Z",
  "expiresAt": "2026-11-28T09:00:00Z"
}
```

Record trên là **dữ liệu lưu nội bộ**, không phải response bắt buộc của API. Trường `expiresAt` là **thời hạn giữ kết quả idempotency**, không phải thời điểm reservation hết hiệu lực.

### 6.1. Mô hình trạng thái minh họa

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> IN_PROGRESS: Claim unique scope + key
    IN_PROGRESS --> COMPLETED: Business commit + stored outcome
    IN_PROGRESS --> TERMINAL_FAILURE: Definitive failure theo policy
    IN_PROGRESS --> RECOVERY_REQUIRED: Crash / lease expired / outcome unclear
    RECOVERY_REQUIRED --> IN_PROGRESS: Reconcile và reacquire an toàn
    RECOVERY_REQUIRED --> COMPLETED: Phát hiện đã commit
    TERMINAL_FAILURE --> [*]: Hết retention
    COMPLETED --> [*]: Hết retention
```

**Không được coi `lease expired` là bằng chứng tác vụ cũ chưa commit.** Worker có thể đang chậm, mất kết nối hoặc đã gọi dịch vụ ngoài thành công nhưng chưa ghi kết quả. Trước khi cấp quyền thực thi lại, cần xác minh bằng transaction/fencing/reconciliation hoặc khóa idempotency của upstream.

### 6.2. Trạng thái và phản hồi cho retry

| Record tại server | Fingerprint | Hành vi điển hình |
| --- | --- | --- |
| Chưa tồn tại | Hợp lệ | **Claim atomically** rồi thực hiện thao tác mới. |
| `IN_PROGRESS` | Khớp | Chờ có giới hạn, trả `409` với mã `IDEMPOTENCY_OPERATION_IN_PROGRESS`, hoặc `202` với job status nếu đã có mô hình async. |
| `COMPLETED` | Khớp | Trả **kết quả đã cam kết** (cùng resource/decision), không thực thi side effect lần nữa. |
| `TERMINAL_FAILURE` | Khớp | Trả kết quả lỗi đã lưu theo policy, hoặc logic retry được công bố cho lỗi đó. |
| Có record | **Khác** | Trả lỗi reuse key, không nhận là retry và không tạo thao tác mới. |
| `RECOVERY_REQUIRED` | Khớp | Khôi phục/đối soát, tránh chạy lại mù khi outcome không chắc. |
| Record đã hết TTL | Không còn record | Có thể được xem là request mới **nếu không có ràng buộc khác**; phải công bố rủi ro và lộ trình đối soát. |

Không có quy tắc HTTP bắt buộc mọi endpoint dùng một mã status duy nhất cho `IN_PROGRESS` hoặc mismatch. Bài này chọn **`409 Conflict` khi đồng thời còn xử lý** và **`422 Unprocessable Content` khi key được dùng lại với request khác**. Đây là **mapping của API ví dụ**.

## 7. Cam kết response khi retry: kết quả nào được trả lại?

### 7.1. Replay kết quả đã thành công

Request đầu:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 7f419cea-2f50-4db4-956b-9db8788e42b8

{"externalOrderId":"order-1042","warehouseId":"WH-HCM","items":[{"sku":"SKU-101","quantity":3}]}
```

Lần đầu (response có thể thất lạc):

```http
HTTP/1.1 201 Created
Location: /v1/reservations/res_8472
Content-Type: application/json
Cache-Control: no-store

{"id":"res_8472","status":"reserved","externalOrderId":"order-1042"}
```

Retry đúng key/body/scope sau khi commit:

```http
HTTP/1.1 201 Created
Location: /v1/reservations/res_8472
Content-Type: application/json
Cache-Control: no-store
Idempotency-Replayed: true

{"id":"res_8472","status":"reserved","externalOrderId":"order-1042"}
```

`Idempotency-Replayed` ở ví dụ là **header mở rộng của API**, không phải header HTTP bắt buộc. Cam kết cụ thể của bài:

- Retry trả **cùng HTTP status và body nghiệp vụ đã lưu**, với `Location` chỉ tới **cùng reservation** nếu caller còn quyền.
- Những header được sinh cho **mỗi HTTP response** (như `Date`, request ID, trace ID) có thể khác; không phải “cùng từng byte response”.
- **Không tạo reservation thứ hai**, không giữ tồn thêm lần nữa.
- Nếu caller mất quyền truy cập, áp chính sách bảo mật trước khi phản hồi; có thể từ chối replay thay vì lộ nội dung cũ.
- Response được trả lại là **kết quả của thao tác ban đầu**, không hứa snapshot mới nhất của reservation tại thời điểm retry.

Nếu client cần trạng thái tài nguyên **hiện tại**, nó nên dùng `GET /v1/reservations/res_8472` theo quyền hiện có; không coi response replay là read model mới nhất.

### 7.2. Key mới với body giống là thao tác mới

```text
POST /v1/reservations
  key = K1, body = B -> res_8472

POST /v1/reservations
  key = K2, body = B -> một thao tác tạo khác
```

Nếu nghiệp vụ không cho hai reservation cùng `externalOrderId`, server cần **unique business constraint** hoặc kiểm tra miền nghiệp vụ độc lập. **Idempotency key không tự thay quy tắc một order chỉ có một reservation**, bởi caller có thể vô tình gửi key mới.

### 7.3. Trường hợp response thất bại

Một số lỗi có thể có kết quả xác định:

- `422 VALIDATION_FAILED` xảy ra **trước khi claim key** → API có thể không lưu kết quả idempotency; client sửa payload và gửi key mới theo chính sách.
- `409 INSUFFICIENT_STOCK` được quyết định **sau khi xử lý một thao tác đã claim** → provider có thể lưu là **terminal business outcome** để retry cùng key không tự thực hiện lại trên trạng thái khác.
- `503 DEPENDENCY_UNAVAILABLE` khi chưa có side effect → có thể cho retry cùng key, với record chuyển trạng thái rõ và đồng bộ.
- Timeout nội bộ hoặc kết quả bên thứ ba chưa rõ → **không tự xóa record rồi chạy lại**; cần đối soát outcome.

Không có quy tắc phổ quát “cache mọi 5xx” hoặc “không bao giờ cache lỗi”. Phải quyết định theo **điểm side effect xảy ra**, tính xác định của kết quả và khả năng khôi phục.

## 8. Hai request đồng thời mang cùng key

Một vấn đề phổ biến: do retry nhanh hoặc UI gửi đôi, **hai request có cùng key đến đồng thời trước khi request đầu hoàn tất**.

Nếu implementation làm:

```text
if (not exists(key)):
    createReservation()
    saveKey(key)
```

thì cả hai worker có thể cùng thấy “chưa có”, cùng tạo reservation. Đây là **race condition**, và idempotency record được ghi quá muộn.

### 8.1. Claim phải nguyên tử

Tại cùng namespace, cần cơ chế đảm bảo **chỉ một execution chiếm được quyền xử lý**:

```text
UNIQUE (tenant_id, client_id, operation_id, idempotency_key)
```

Có thể dùng unique constraint/transaction/compare-and-set hay một cơ chế phân tán có **bảo đảm atomic và fencing thích hợp**. Không dựa vào một check-cache rồi set-cache không nguyên tử.

```mermaid
sequenceDiagram
    autonumber
    participant C1 as Client request 1
    participant C2 as Client retry 2
    participant A as API workers
    participant S as Idempotency store
    participant D as Reservation DB
    C1->>A: POST key K, fingerprint F
    C2->>A: POST key K, fingerprint F
    A->>S: Atomic claim (scope,K)
    S-->>A: Một worker thắng, một worker thấy IN_PROGRESS
    A->>D: Worker thắng tạo reservation
    D-->>A: res_8472 committed
    A->>S: Store COMPLETED + outcome
    A-->>C1: 201 Created
    A-->>C2: 409 in progress hoặc 201 replay khi hoàn tất
    Note over A,D: Không có hai lần commit cho cùng thao tác
```

Sơ đồ chỉ phác họa; trong implementation thật, **idempotency claim và business side effect phải được kết nối bằng bảo đảm commit/recovery**. Nếu chúng ở hai storage độc lập, crash giữa hai bước vẫn có thể để lại kết quả không rõ.

### 8.2. In-progress: chờ hay trả lỗi?

Ba chiến lược:

1. **Wait briefly:** request đến sau chờ tối đa thời gian nhỏ; nếu request đầu hoàn tất, trả replay. Ưu điểm đơn giản cho client, nhưng giữ connection và worker.
2. **409 in-progress:** trả Problem Details, cho client retry **cùng key** sau backoff. Không nên chuyển mã lỗi này thành một reservation mới.
3. **202 with job status:** phù hợp operation bất đồng bộ, server công bố `operationId`/`statusUrl` để theo dõi, tránh buộc retry liên tục.

Chọn chiến lược tùy latency và mô hình xử lý; có thể kết hợp chờ ngắn rồi `409` hoặc `202`. **Không coi `202 Accepted` là bằng chứng nghiệp vụ đã hoàn tất**.

### 8.3. Ví dụ in-progress

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 2

{
  "type": "https://api.warehouse.example/problems/idempotency-in-progress",
  "title": "Thao tác cùng khóa đang được xử lý",
  "status": 409,
  "code": "IDEMPOTENCY_OPERATION_IN_PROGRESS",
  "detail": "Yêu cầu trước với cùng khóa chưa có kết quả cuối cùng."
}
```

`Retry-After: 2` là **gợi ý thời gian**, không bảo đảm thao tác sẽ hoàn tất sau đúng hai giây. Client phải giới hạn thời hạn retry, dùng backoff/jitter và tôn trọng quota.

## 9. Khóa trùng nhưng request khác: phải báo lỗi rõ

Giả sử `K` đã được claim cho số lượng 3, sau đó client dùng `K` cho số lượng 7:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/idempotency-key-reused",
  "title": "Khóa thao tác đã được dùng cho yêu cầu khác",
  "status": 422,
  "code": "IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST",
  "detail": "Dùng khóa mới nếu đây là một thao tác mới."
}
```

Trong hợp đồng minh họa, **client không được tự động retry lại cùng key nhưng giữ body mới**. Nó cần quyết định:

- Nếu đây thực sự là thao tác mới → tạo **key mới**, giữ nguyên tính đúng đắn nghiệp vụ.
- Nếu client đã vô tình đổi payload trong quá trình retry → khôi phục payload của **thao tác ban đầu** hoặc đối soát trạng thái.
- Nếu không biết thao tác trước thành công chưa → tra cứu bằng `externalOrderId` hoặc operation status endpoint trước khi tạo mới.

**Không trả fingerprint gốc, body nguyên vẹn hay thông tin tenant khác** trong lỗi reuse key. Server có thể ghi reason code/định danh đã giảm nhạy cảm để hỗ trợ điều tra.

### 9.1. Một key không được dùng như “đặt trước chỗ” cho nhiều payload

Một chiến lược dễ sai:

```text
Create K cho request A
Nếu chưa có response, đổi A thành A' nhưng vẫn dùng K
Server "cập nhật" nội dung key đã lưu rồi chạy A'
```

Điều này phá vỡ cam kết một key ↔ một thao tác logic, nhất là khi A có thể đã commit. Sau khi claim, **fingerprint của key phải được coi là bất biến trong thời hạn bảo vệ**, trừ cơ chế migration rõ ràng được thiết kế riêng.

## 10. Retention và TTL: bảo đảm có thời hạn, không phải mãi mãi

Lưu mọi key vĩnh viễn tạo chi phí lưu trữ, dữ liệu nhạy cảm và yêu cầu xóa. Nhưng xóa quá sớm khiến retry cũ bị xem là thao tác mới.

Một policy ví dụ:

```text
Idempotency retention:
  operation: reservation.create.v1
  successful/terminal outcomes: 24 giờ sau khi claim
  active operations: chỉ cleanup sau khi reconcile outcome
  stale in-progress records: recovery workflow, không xóa mù
  expired keys: có thể được chấp nhận như thao tác mới
  separate business uniqueness: externalOrderId theo tenant
```

**24 giờ chỉ là ví dụ.** Một khoản thanh toán, hoàn tiền hay tạo shipment có thể yêu cầu khoảng thời gian/bằng chứng dài hơn, cùng quy tắc business ID không trùng.

### 10.1. TTL phải phù hợp hành vi retry thực tế

Khi chọn retention, xem:

- Tối đa thời gian client có thể giữ request trong hàng đợi offline.
- Thời gian retry network/backoff và thời hạn giao dịch nghiệp vụ.
- Độ trễ worker, message queue, failover và khả năng replay sau sự cố.
- Thời gian lưu business ID/transaction ID và nhu cầu đối soát.
- Chi phí và chính sách lưu giữ dữ liệu.

Một client offline ba ngày mà vẫn dùng lại key sau TTL 24 giờ **không còn được bảo vệ hoàn toàn chỉ bởi store này**. Hợp đồng phải nói rõ điều đó; client có thể cần kiểm tra operation status hoặc business reference trước khi quyết định gửi lại.

### 10.2. Khi hết TTL, không nên mặc định “được tạo trùng”

Nếu tạo reservation cho `externalOrderId = order-1042`, **business uniqueness** trên `(tenantId, externalOrderId)` có thể ngăn tạo trùng sau khi idempotency record hết hạn. Nhưng cách xử lý vẫn cần rõ: trả `409`, tìm và trả reservation cũ hay tạo một operation mới phụ thuộc nghiệp vụ.

Key retention và business uniqueness có **phạm vi/tuổi thọ khác nhau**; nên kết hợp khi lỗi tạo trùng gây hậu quả lớn.

### 10.3. Không để TTL phụ thuộc đồng hồ client

Server quản lý thời điểm claim và expiration theo đồng hồ/hạ tầng tin cậy. Không dùng `createdAt` do client tự khai để quyết định record đã hết hạn. Trong hệ thống phân tán, cần quản lý clock skew, TTL của storage và cơ chế cleanup phù hợp.

## 11. Gắn kết atomic giữa record và side effect

### 11.1. Một database transaction

Nếu idempotency ledger và bảng reservation cùng trong một database có transaction phù hợp, có thể:

```text
BEGIN TRANSACTION
  INSERT idempotency record (scope, key, fingerprint, IN_PROGRESS)
    -- unique constraint bảo vệ race
  CHECK quota, inventory, domain constraints
  INSERT reservation (id=res_8472, ...)
  UPDATE inventory with atomic condition
  UPDATE idempotency record SET state=COMPLETED,
    response_status=201, resource_id=res_8472, ...
COMMIT
```

Đây là **pseudocode giao dịch**. Cần tránh race giữa việc kiểm tra tồn và cập nhật tồn, và bảo đảm không đặt duplicate reservation. Nếu ledger chỉ được ghi hoàn tất **sau commit** trong một transaction độc lập, crash có thể khiến record chưa ghi kết quả dù reservation đã tồn tại.

### 11.2. Khi phải gọi provider ngoài

Ví dụ API thanh toán gọi một payment provider:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Payment API
    participant L as Local idempotency ledger
    participant P as External payment provider
    C->>A: POST charge + key K
    A->>L: Claim K
    A->>P: Create charge, provider idempotency/ref ID
    P->>P: Charge committed
    P--xA: Response bị mất
    Note over A: Không biết charge đã commit chưa
    A->>L: Mark RECOVERY_REQUIRED
    C->>A: Retry cùng K
    A->>P: Reconcile by provider transaction/reference
    P-->>A: Charge cũ đã tồn tại
    A->>L: Store COMPLETED + provider charge ID
    A-->>C: Trả kết quả charge cũ
```

Hai hệ thống không có transaction nguyên tử chung chỉ từ việc dùng chung key. An toàn hơn khi provider hỗ trợ idempotency riêng hoặc truy vấn theo **business reference ổn định**, có reconciliation và không retry blind sau timeout.

### 11.3. Outbox và message consumer

Một API có thể commit reservation rồi phát event `reservation.created` qua message broker. Nếu publish event riêng sau transaction, crash có thể làm **reservation đã tạo nhưng event bị mất**. Cân nhắc **transactional outbox** để lưu cùng transaction với business write, rồi worker publish lại có kiểm soát.

Consumer message cần **dedup theo event identity trong namespace producer/topic phù hợp** vì broker có thể giao event nhiều lần. Idempotency key HTTP ở API ingress **không tự ngăn duplicate event** ở downstream nếu event ID hoặc consumer state không được quản lý.

### 11.4. Lease, fencing và worker chạy chậm

Nếu worker A claim key rồi bị treo, lease hết hạn và worker B bắt đầu xử lý lại. Sau đó A tỉnh dậy và tiếp tục commit, cả hai có thể gây side effect. Với workload phân tán, cần **fencing token / monotonic generation**, atomic state transition hoặc mechanism tương đương ở tài nguyên được cập nhật để **worker cũ không thể commit sau khi mất quyền xử lý**.

Một distributed lock không bảo đảm an toàn nếu hết TTL mà tài nguyên đích không kiểm tra quyền sở hữu hiện tại. Đây là lý do không nên chỉ thêm Redis lock rồi tuyên bố “exactly once”.

## 12. Idempotency trong thao tác không đồng bộ

Nếu tạo reservation cần nhiều bước và API trả `202 Accepted`:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_5001
Content-Type: application/json

{
  "operationId": "op_5001",
  "status": "pending",
  "statusUrl": "/v1/operations/op_5001"
}
```

Retry cùng key phải trả về **cùng operation logic** `op_5001`, không enqueue job mới. Client theo dõi `GET /v1/operations/op_5001` để biết `pending/running/succeeded/failed` theo schema.

### 12.1. Phân biệt kết quả enqueue và kết quả nghiệp vụ

| Sự kiện | Nghĩa | Điều không được suy ra |
| --- | --- | --- |
| Nhận `202` | API đã chấp nhận request để xử lý về sau | Reservation chắc chắn đã được tạo. |
| Ghi `IN_PROGRESS` | Key đã được claim để xử lý | Side effect chắc chắn chưa xảy ra. |
| Worker tạo reservation rồi chưa cập nhật ledger | Có thể đã commit | An toàn để chạy lại ngay. |
| Operation `succeeded` | Business commit đã xác định theo hợp đồng | Tài nguyên sẽ không bao giờ thay đổi nữa. |
| Operation `failed` | Workflow báo kết thúc thất bại | Có thể bỏ qua đối soát mọi dependency. |

Với timeout khi enqueue, idempotency ở **tầng nhận job** phải gắn với same key/scope; với worker retry, cần idempotency **tầng thực thi** theo operation ID/business ID.

### 12.2. Event và callbacks

Nếu hệ thống gửi webhook báo thành công, người nhận có thể nhận event trùng do retry. Cần event ID và dedup riêng, không chỉ cho rằng vì request đầu có `Idempotency-Key` thì webhook chắc chắn được giao một lần. Hợp đồng event cần xác định phạm vi ID, version, event ordering và thời gian retention.

## 13. Phân biệt idempotency với optimistic concurrency

Đây là hai vấn đề khác nhau nhưng thường xuất hiện cùng một API:

**Idempotency:** cùng thao tác được gửi lại → không nhân đôi tác dụng.

**Concurrency control:** nhiều thao tác **khác nhau** tác động lên cùng resource → không ghi đè/xung đột sai.

Giả sử reservation `res_8472` đang `reserved` với ETag `"v4"`:

```http
POST /v1/reservations/res_8472/confirm HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Idempotency-Key: e4d9a6fb-1c85-4e48-a423-d73d187829aa
If-Match: "v4"
Content-Type: application/json

{"confirmedBy":"operator-7"}
```

| Trường hợp | Vấn đề | Kết quả minh họa |
| --- | --- | --- |
| Retry **cùng key**, cùng fingerprint sau khi confirm đã commit | Duplicate delivery | Trả kết quả confirm đã cam kết, không confirm lần nữa. |
| Request **key mới**, `If-Match: "v4"` khi resource hiện là `v5` | HTTP precondition không đạt | `412 Precondition Failed` theo semantics conditional request. |
| Request key mới, ETag hợp lệ nhưng trạng thái bị `cancelled` | Business state conflict | `409 Conflict` theo hợp đồng ví dụ. |
| Hai request key khác nhau cùng đổi trạng thái đồng thời | Concurrency race | Cần atomic state transition/transaction, không chỉ mỗi request có key riêng. |

**Đừng dùng idempotency key để thay `If-Match`**, và cũng đừng dùng ETag để ngăn tạo hai đơn có key mới. Hai cơ chế có thể kết hợp nhưng phải có quyết định thứ tự:

- Nếu key đã `COMPLETED` với fingerprint của request ban đầu, retry có thể replay **kết quả cũ** theo hợp đồng, ngay cả khi resource hiện đã có ETag mới.
- Nếu đó là **thao tác mới**, server đánh giá `If-Match` với trạng thái **hiện tại** và áp quy tắc HTTP; không replay vì trùng body.
- Nếu fingerprint có `If-Match`, client đổi ETag nhưng giữ key cũ sẽ gặp **mismatch**, không tự biến thành thao tác mới.

### 13.1. Thứ tự kiểm tra không được tạo kênh vượt quyền

Không có một thứ tự đơn giản luôn đủ cho mọi endpoint vì idempotency replay, HTTP precondition và authorization tương tác nhau. Nguyên tắc bền vững: **authentication/authorization và ranh giới tenant phải được enforce cho mọi request**, còn quyết định replay phải gắn với **same logical attempt**, không ghi mới một cách lén lút.

Hợp đồng nên minh họa trường hợp retry đã commit nhưng `If-Match` hiện không còn khớp, để client biết nhận replay hay một response conflict mới.

## 14. Bảo mật và bảo vệ khỏi lạm dụng key

### 14.1. Không dùng key làm bằng chứng danh tính

Key có thể xuất hiện trong debug log, crash report hoặc các request retry được quan sát. Nó nên khó đoán, nhưng **không có quyền tự thân**. Khi caller đưa đúng key nhưng không còn được phép gọi endpoint, API phải **từ chối** thay vì trả response chỉ vì “key đúng”.

Không lưu token raw, cookie, mật khẩu hoặc secret trong fingerprint, namespace hoặc bảng idempotency. Trường `clientId`, `tenantId` cần lấy từ **principal đã xác minh**.

### 14.2. Kẻ tấn công đoán key hoặc tạo nhiều key

| Lạm dụng | Hậu quả | Biện pháp |
| --- | --- | --- |
| Đoán key trong namespace chung | Có thể cố tìm/chiếm response của người khác | Scope theo caller và authz replay; entropy cao; không tiết lộ existence ngoài quyền. |
| Tạo vô hạn key mới | Bùng nổ ledger và side effect | Rate limit/quota, retention và giới hạn request. |
| Gửi key dài/Unicode bất thường | Parser/store hoặc log bị tăng tải | Giới hạn độ dài, encoding, grammar; reject rõ. |
| Dùng key giống nhau trên hai endpoint | Nhầm operation nếu không scope | Namespace theo operation ID/method/route chuẩn hóa. |
| Dùng key cũ sau khi đổi account/tenant | Vượt boundary hoặc tạo trùng | Scope từ danh tính hiện tại, business uniqueness và policy migration. |
| Key chứa PII/order number | Lộ dữ liệu qua header/log | Sinh key ngẫu nhiên opaque; record business ID ở trường riêng. |
| Reuse key với body khác | Có thể làm client hiểu nhầm side effect | Fingerprint versioned, trả lỗi mismatch. |

### 14.3. Log và metric

Không đưa raw key/URL query/PII làm **metric label**, vì có thể tạo cardinality lớn và rò dữ liệu. Có thể log **hash/ID đã giảm nhạy cảm** của key để tra cứu theo request ID; quyền truy cập và thời hạn lưu phải phù hợp.

Các metric hữu ích:

```text
idempotency_claim_total{operation="reservation.create.v1",result="new"}
idempotency_replay_total{operation="reservation.create.v1",result="completed"}
idempotency_conflict_total{operation="reservation.create.v1",reason="fingerprint_mismatch"}
idempotency_in_progress_total{operation="reservation.create.v1"}
idempotency_recovery_required_total{operation="reservation.create.v1"}
```

Theo dõi tỷ lệ mismatch bất thường, record ở `IN_PROGRESS` quá lâu, hit sau TTL, hot key và độ trễ lookup; không chỉ đếm HTTP `201`.

## 15. Hợp đồng lỗi, status và tài liệu cho consumer

Một endpoint có idempotency cần nêu:

| Điều kiện | HTTP status ví dụ | Mã lỗi có cấu trúc |
| --- | --- | --- |
| Thiếu key ở endpoint bắt buộc key | `400 Bad Request` | `IDEMPOTENCY_KEY_REQUIRED` |
| Key sai format hoặc quá dài | `400 Bad Request` | `INVALID_IDEMPOTENCY_KEY` |
| Lần đầu xử lý thành công | `201 Created` | Không phải lỗi; trả resource ID. |
| Retry đã hoàn tất, fingerprint khớp | `201 Created` replay theo hợp đồng | Không phải lỗi; cùng resource. |
| Key đang được xử lý | `409 Conflict` | `IDEMPOTENCY_OPERATION_IN_PROGRESS` |
| Key đã dùng cho request không tương đương | `422 Unprocessable Content` | `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST` |
| Chưa xác thực được caller | `401 Unauthorized` | `AUTHENTICATION_FAILED`, challenge phù hợp |
| Đã xác thực nhưng không được phép thực hiện/replay | `403 Forbidden` hoặc `404` theo chính sách | `INSUFFICIENT_PERMISSION` hoặc mã không tiết lộ |
| Tạm không truy cập được idempotency store | `503 Service Unavailable` có thể phù hợp | `IDEMPOTENCY_STORE_UNAVAILABLE`; **không fail open** với side effect nguy hiểm |
| Operation bất đồng bộ đã nhận | `202 Accepted` | Không phải lỗi; cung cấp operation status. |

Các mapping trên là **ví dụ nhất quán**, không phải mã status duy nhất theo mọi hệ thống. Nhiều API chọn `409` cho key mismatch; nếu thay mapping, provider phải tài liệu hóa, kiểm thử SDK và lên kế hoạch tương thích.

### 15.1. Ví dụ thiếu key

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/idempotency-key-required",
  "title": "Thiếu khóa nhận diện thao tác",
  "status": 400,
  "code": "IDEMPOTENCY_KEY_REQUIRED",
  "detail": "Endpoint này yêu cầu Idempotency-Key cho lệnh tạo reservation."
}
```

Body dùng **Problem Details (RFC 9457)**: `type`, `title`, `status`, `detail` theo mô hình chung; `code` là **extension ứng dụng**, không phải field bắt buộc của RFC. Consumer phân loại theo status và code/type ổn định, không parse câu thông báo đã được dịch.

### 15.2. Không fail open khi store lỗi

Sai:

```text
Try lookup idempotency store
If timeout:
  skip dedup
  execute createReservation() anyway
```

Nếu idempotency là cơ chế bắt buộc để ngăn nhân đôi giao dịch, cách này phá hợp đồng chính lúc hệ thống lỗi. Nên **từ chối tạm thời**, hoặc có fallback thực sự duy trì tính atomic/business uniqueness đã được thiết kế. Không thể hứa an toàn retry nếu dependency bảo vệ side effect bị bỏ qua.

### 15.3. HTTP cache khác idempotency store

`Cache-Control`, `ETag`, proxy HTTP cache và idempotency ledger có mục đích khác nhau. Không dựa vào `Cache-Control: no-store` để ngăn duplicate business operation. Ngược lại, lưu response trong idempotency ledger không tự biến nó thành response HTTP được cache công khai.

Đối với dữ liệu chứa thông tin người dùng/đơn hàng, phải có chính sách cache và replay không rò tenant. `Idempotency-Key` thường được truyền trong request header và được quản lý tại ứng dụng, không phải khóa cache chung của HTTP proxy theo mặc định.

## 16. Pseudocode triển khai với namespace và transaction

Ví dụ dưới đây là **phác thảo logic**, không phải code triển khai production. Nó giả định có một cơ chế transactional ledger + business storage và một hàm kiểm tra quyền đáng tin.

```typescript
type Scope = {
  tenantId: string;
  clientId: string;
  operationId: "reservation.create.v1";
};

type RequestData = {
  externalOrderId: string;
  warehouseId: string;
  items: Array<{ sku: string; quantity: number }>;
};

async function createReservation(req: HttpRequest) {
  const principal = await authenticate(req);
  authorize(principal, "reservation.create", req.body);

  const key = parseAndValidateIdempotencyKey(
    req.headers["idempotency-key"]
  );
  const body = validateReservationBody(req.body);
  const scope: Scope = {
    tenantId: principal.tenantId,
    clientId: principal.clientId,
    operationId: "reservation.create.v1"
  };
  const fingerprint = computeSemanticFingerprint({
    version: 1,
    operation: scope.operationId,
    body
  });

  return transaction(async tx => {
    const claim = await tx.claimOrLoadIdempotency(
      scope, key, fingerprint
    ); // atomic unique claim, không phải SELECT rồi INSERT

    if (claim.fingerprintMismatch) {
      throw problem(422, "IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST");
    }
    if (claim.completed) {
      authorizeReplay(principal, claim.resourceId);
      return claim.storedOutcome;
    }
    if (claim.inProgressByAnotherWorker) {
      throw problem(409, "IDEMPOTENCY_OPERATION_IN_PROGRESS");
    }

    const reservation = await tx.createReservationAtomically(
      principal.tenantId, body
    ); // kiểm tồn và ràng buộc miền nghiệp vụ trong DB

    const outcome = {
      httpStatus: 201,
      resourceId: reservation.id,
      body: {
        id: reservation.id,
        status: reservation.status,
        externalOrderId: reservation.externalOrderId
      }
    };
    await tx.completeIdempotency(scope, key, fingerprint, outcome);
    return outcome;
  });
}
```

Điểm cần xem kỹ khi hiện thực:

- `authorize` trên request mới không đủ; **replay cũng cần kiểm quyền** trên kết quả thực tế.
- `claimOrLoadIdempotency` phải có unique constraint/atomic behavior; nếu transaction isolation không đúng, có thể race.
- `inProgressByAnotherWorker` chỉ xảy ra khi thiết kế transaction/claim tách được trạng thái chờ; DB transaction dài không nhất thiết lộ row `IN_PROGRESS` cho request khác.
- Không tạo side effect bên ngoài transaction mà không có cơ chế phục hồi; ví dụ này chỉ phù hợp khi **business write có thể cùng commit** với ledger.
- Nếu response có thông tin nhạy cảm thay đổi theo quyền, `storedOutcome` có thể cần re-render hoặc che theo policy thay vì replay nguyên body.
- Khi response serialization thất bại sau commit, record vẫn phải giữ enough outcome để retry cho kết quả xác định.

### 16.1. Mô hình persistence gợi ý

```sql
-- SQL minh họa, phải điều chỉnh theo DB và schema thật.
CREATE TABLE api_idempotency (
    tenant_id          VARCHAR(128) NOT NULL,
    client_id          VARCHAR(128) NOT NULL,
    operation_id       VARCHAR(160) NOT NULL,
    idem_key           VARCHAR(128) NOT NULL,
    fingerprint_ver    INTEGER NOT NULL,
    request_digest     VARCHAR(128) NOT NULL,
    state              VARCHAR(32) NOT NULL,
    resource_id        VARCHAR(128),
    response_status    INTEGER,
    response_body      TEXT,
    created_at         TIMESTAMP NOT NULL,
    expires_at         TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, client_id, operation_id, idem_key)
);
```

Mục tiêu là minh họa **unique namespace**. Trong thực tế, cần xét mã hóa/truy cập response body, tối thiểu hóa dữ liệu, thời hạn lưu, index, transaction/row lock, key length, query quota, cleanup và việc một client có thể được phép gọi nhiều tenant. Không tự giả định rằng `TIMESTAMP` lưu timezone; khi thiết kế thật cần chọn kiểu thời gian và cách chuẩn hóa phù hợp.

### 16.2. Không lưu một response khổng lồ nếu không cần

Một endpoint trả nhiều dữ liệu có thể chỉ cần lưu `resourceId + operationOutcome + response schema version` rồi dựng lại representation đã được kiểm soát. Nhưng nếu API cam kết **replay chính xác body đã thấy lần đầu**, dựng lại từ trạng thái hiện tại có thể cho kết quả khác. Đây là **trade-off giữa lưu trạng thái, tương thích response và bảo mật** cần công bố ngay trong hợp đồng.

## 17. OpenAPI và tài liệu consumer cần ghi rõ gì?

OpenAPI có thể khai báo header, nhưng không tự bảo đảm unique claim và atomic side effect.

```yaml
paths:
  /v1/reservations:
    post:
      operationId: createReservation
      summary: Tạo một bản giữ hàng có bảo vệ retry
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: >
            Key ngẫu nhiên, tối đa 128 ký tự, dùng lại cho retry
            cùng logical operation trong 24 giờ (ví dụ).
            Namespace: authenticated tenant + client + reservation.create.v1.
            Cùng key với payload khác bị từ chối.
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [externalOrderId, warehouseId, items]
              properties:
                externalOrderId: {type: string}
                warehouseId: {type: string}
                items:
                  type: array
                  minItems: 1
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku: {type: string}
                      quantity: {type: integer, minimum: 1}
      responses:
        "201":
          description: Tạo thành công hoặc replay kết quả đã commit
        "400":
          description: Key/request không hợp lệ
        "401":
          description: Chưa xác thực hợp lệ
        "403":
          description: Không đủ quyền
        "409":
          description: Cùng key đang được xử lý
        "422":
          description: Key đã dùng với request không tương đương
        "503":
          description: Không thể bảo đảm xử lý an toàn tạm thời
```

Đây là **ví dụ rút gọn**: chưa có response schema, Problem Details schema, security scheme, quotas, ETag, error extension và mô tả đầy đủ cách canonicalization. Với endpoint thực, cần xác định:

1. Key bắt buộc hay tùy chọn, áp với method/path nào.
2. Phạm vi key theo **tenant, client, subject, operation và version**.
3. Điều gì được coi là **cùng request** và fingerprint được tính từ đâu.
4. Retention/TTL và hành vi sau TTL.
5. In-progress, mismatch, terminal business failure và unknown outcome trả status/code nào.
6. Retry trả lại status/body/headers như thế nào, kiểm quyền ra sao.
7. Có hỗ trợ tra operation bằng business ID/status URL khi timeout kéo dài không.
8. Đảm bảo atomic nào áp dụng với database, event và external dependency.
9. Quota, bảo mật, giám sát, migration và backward compatibility.

## 18. Kiểm thử hợp đồng: phân biệt retry, tác vụ mới và xung đột

Một test suite tốt phải quan sát **số lần side effect thực**, không chỉ so HTTP status. Nếu hai `POST` trả cùng ID nhưng database đã trừ tồn hai lần thì idempotency vẫn thất bại.

| ID | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| IDEM-01 | Lần đầu gửi key mới K, request hợp lệ | Một record được claim, một reservation được tạo. |
| IDEM-02 | Retry K với cùng scope/body sau commit | Trả kết quả cũ; **không tạo** reservation hay trừ tồn lần thứ hai. |
| IDEM-03 | Response lần đầu bị mất nhưng commit thành công | Retry cùng K tìm đúng reservation ban đầu. |
| IDEM-04 | Client dùng **key mới** với body giống | Theo idempotency là thao tác mới; business unique constraints quyết định có cho trùng order không. |
| IDEM-05 | K giống nhau nhưng tenant khác | Không va namespace, không đọc dữ liệu tenant trước. |
| IDEM-06 | K giống nhau, cùng tenant nhưng client ID khác | Tách namespace theo policy minh họa. |
| IDEM-07 | K giống nhau cho `reservation.create` và `reservation.cancel` | Không nhầm hai logical operation. |
| IDEM-08 | K giống nhau, body đổi `quantity: 3 → 7` | Lỗi `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST`, không thêm side effect. |
| IDEM-09 | K giống nhau, JSON đổi thứ tự object fields | Theo semantic fingerprint v1, được xem tương đương nếu schema xác nhận. |
| IDEM-10 | K giống nhau, array item đổi thứ tự | Theo semantics đã công bố; không tự coi array order là không quan trọng. |
| IDEM-11 | K giống nhau, field vắng mặt thay bằng null | Đánh giá theo schema; không mặc định cùng fingerprint. |
| IDEM-12 | K giống nhau, bearer token được refresh nhưng caller scope giữ nguyên | Replay được theo quyền hiện tại, không tạo namespace mới do token raw đổi. |
| IDEM-13 | K giống nhau nhưng user bị thu hồi quyền trước retry | Không phát lại dữ liệu ngoài quyền; authz được enforce. |
| IDEM-14 | K giống nhau, hai request đến cùng lúc | Chỉ một worker có quyền side effect; request kia chờ/409/202 theo policy. |
| IDEM-15 | Idempotency store bị lỗi hoặc timeout | Không tự skip dedup rồi tạo reservation. |
| IDEM-16 | Record đang `IN_PROGRESS` và client retry | Trả code in-progress hoặc cùng operation status, không tạo mới. |
| IDEM-17 | Worker crash **trước commit** | Reconcile/khôi phục an toàn; không để key kẹt vô thời hạn. |
| IDEM-18 | Worker crash **sau commit nhưng trước lưu outcome** | Tìm được side effect đã commit, không lặp lại. |
| IDEM-19 | Lease hết hạn, worker cũ tiếp tục chạy | Fencing/transaction ngăn worker cũ commit trùng. |
| IDEM-20 | Dependency ngoài commit nhưng timeout response | Dựa trên provider idempotency/reconciliation, không blind retry. |
| IDEM-21 | Request có `If-Match` cũ nhưng key **mới** | HTTP `412` theo precondition, không giải thích là replay. |
| IDEM-22 | Retry key đã hoàn tất nhưng resource ETag hiện đổi | Hành vi replay theo hợp đồng và kiểm quyền, không tự xử lý như operation mới. |
| IDEM-23 | Key được gửi sau khi retention hết hạn | Hành vi hậu TTL được công bố; business uniqueness/lookup vẫn áp dụng. |
| IDEM-24 | Key trùng, một request thuộc environment staging, một prod | Không lẫn dữ liệu/namespace giữa môi trường. |
| IDEM-25 | Key chứa credential, PII hoặc quá dài | Bị từ chối theo policy/không ghi bí mật vào log. |
| IDEM-26 | Caller tạo hàng loạt key mới | Quota và storage limits ngăn lạm dụng. |
| IDEM-27 | Async endpoint retry với K | Cùng `operationId`/job, không enqueue job mới. |
| IDEM-28 | Worker xử lý cùng event hai lần | Downstream dedup theo event/business identity, không nhân đôi giao dịch. |
| IDEM-29 | Không có key ở endpoint bắt buộc | `400` + code `IDEMPOTENCY_KEY_REQUIRED`. |
| IDEM-30 | Key reuse với body khác | `422` + code cấu trúc, không rò body gốc. |
| IDEM-31 | Cache/gateway trả lại một response thuộc tenant khác | Bị chặn; replay scoped và authorization đúng. |
| IDEM-32 | Cùng request nhưng header trace/request ID khác | Không coi là operation mới theo fingerprint policy. |
| IDEM-33 | Fingerprint version thay đổi khi nâng phiên bản API | Các record cũ vẫn được so sánh/migrate theo quy tắc ổn định. |
| IDEM-34 | Job hoàn tất nhưng response lưu quá nhiều dữ liệu nhạy cảm | Store/retention/encryption/access phù hợp; replay không lộ. |
| IDEM-35 | Server trả `409` in-progress với `Retry-After` | Client backoff đúng, không tự sinh key mới. |
| IDEM-36 | Hai request có cùng `externalOrderId` nhưng key khác | Ràng buộc business unique xử lý đúng, không dựa riêng vào key. |
| IDEM-37 | Lỗi validation trước khi claim key | Không lưu/cho sửa theo policy đã công bố; không đốt key vô cớ. |
| IDEM-38 | Business failure đã được lưu terminal | Retry đúng key trả cùng loại kết quả, không tự thực thi lại âm thầm. |
| IDEM-39 | Request bị phân phối qua hai region/instance | Unique claim mang phạm vi toàn bộ nơi cùng nhận operation; không tạo side effect hai vùng. |
| IDEM-40 | Gửi replay sau khi thay đổi quyền truy cập resource | Không dùng outcome cache để vượt authorization. |

### 18.1. Kiểm thử Given–When–Then

```text
AC-IDEM-01: Retry không nhân đôi side effect
Given tenant-A/client sales-web dùng key K cho create reservation
And   lần đầu đã commit res_8472 nhưng response bị mất
When  client retry cùng key K và request tương đương
Then  API trả lại res_8472 theo contract
And   tổng số reservation được tạo cho thao tác này bằng 1
And   tồn được giữ đúng một lần

AC-IDEM-02: Namespace ngăn lẫn tenant
Given tenant-A/client sales-web đã hoàn tất operation với key K
When  tenant-B/client sales-web gửi cùng key K cho operation của tenant-B
Then  tenant-B không nhận response/resource của tenant-A
And   thao tác tenant-B được đánh giá độc lập theo policy

AC-IDEM-03: Key reuse với payload khác
Given key K đã được claim với requestedQuantity = 3
When  client gửi lại K với requestedQuantity = 7
Then  API trả lỗi mismatch có mã ổn định
And   không tạo thêm reservation hoặc thay đổi giao dịch cũ

AC-IDEM-04: Hai worker chạy đồng thời
Given hai request cùng callerScope, operationScope, key và fingerprint
When  hai worker cùng bắt đầu ở trạng thái chưa có record
Then  chỉ một worker claim execution thành công
And   số business side effect đã commit bằng đúng một
And   worker còn lại nhận in-progress hoặc replay theo policy

AC-IDEM-05: Outcome ngoài hệ thống chưa rõ
Given payment provider có thể đã commit trước khi mạng timeout
When  local worker nhận lại yêu cầu cùng key
Then  nó đối soát bằng provider reference/idempotency
And   không gửi lệnh charge trùng một cách mù quáng
```

Khi chạy test, nên kiểm tra **unique row, số bản ghi nghiệp vụ, số thay đổi tồn/số charge, event/outbox, audit và trace**, không chỉ response. Dùng fault injection trong môi trường được cấp quyền: mất response, crash tại các điểm commit, network partition, failover giữa instance và hai request đồng thời.

## 19. Tình huống thực hành và lời giải

### Tình huống A — “Mỗi lần retry tạo UUID mới”

Ứng dụng gửi POST, timeout rồi lập tức sinh key mới.

**Lời giải:** Key mới đánh dấu **thao tác mới**, server không thể biết đó là retry của request trước. Client phải **giữ key của thao tác logic** xuyên suốt retry; nếu không biết kết quả sau TTL, tra cứu business/operation status để đối soát.

### Tình huống B — “Chỉ cần key toàn cục”

Server lưu `key → response` và bỏ qua tenant/client. Hai đối tác cùng gửi `K`.

**Lời giải:** Namespace không an toàn và có thể rò dữ liệu. Dùng `callerScope` lấy từ principal đã xác thực cộng `operationScope`, kiểm quyền trên replay; không dùng key làm quyền truy cập.

### Tình huống C — “Cùng key, thay quantity để sửa lỗi”

Client muốn đổi 3 sản phẩm thành 5 sản phẩm nhưng giữ key cũ vì “vẫn là đơn đó”.

**Lời giải:** Nếu side effect khác, đây không phải retry tương đương. Trả lỗi mismatch; sử dụng **operation cập nhật mới** hoặc key mới theo nghiệp vụ. Nếu phải đổi reservation đã tạo, dùng endpoint cập nhật với concurrency control.

### Tình huống D — “SELECT rồi INSERT”

Hai pod cùng chạy `SELECT ledger WHERE key=K`, đều thấy rỗng, cùng tạo reservation.

**Lời giải:** Check-then-act không nguyên tử. Cần unique constraint/atomic claim/transaction hoặc cơ chế phân tán có bảo đảm tương đương; kiểm thử concurrent execution thực.

### Tình huống E — “Redis lock hết hạn nên worker B làm lại”

Worker A bị chậm, lease hết hạn; B thực thi, sau đó A tỉnh dậy.

**Lời giải:** Lease expiry không chứng minh A chưa thực hiện side effect. Cần fencing token/atomic state transition hoặc provider idempotency, và đối soát trước khi chạy lại. Không xem lock có TTL là exactly-once.

### Tình huống F — “Sau 24 giờ retry vẫn phải đúng một lần”

Key record hết hạn sau 24 giờ nhưng mobile app có thể offline 72 giờ.

**Lời giải:** Cam kết idempotency đã hết hạn nếu không có lớp bảo vệ khác. Cần chỉnh retention/khả năng lookup, hoặc ràng buộc unique theo business ID để tránh tạo trùng. Không hứa toàn hệ thống exactly-once chỉ nhờ TTL 24 giờ.

### Tình huống G — “Replay đã thành công nhưng user bị thu hồi quyền”

Lần đầu user tạo reservation thành công, sau đó mất quyền; user retry K để xem response cũ.

**Lời giải:** Áp authentication/authorization hiện tại; không trả dữ liệu nhạy cảm chỉ vì key đúng. Hợp đồng có thể từ chối replay hoặc cung cấp kết quả tối thiểu đã được phép, nhưng không side effect lần nữa.

### Tình huống H — “Idempotency key thay thế ETag”

Hai request key khác nhau cùng cập nhật một reservation từ `reserved` sang hai trạng thái khác nhau.

**Lời giải:** Mỗi key chỉ ngăn **duplicate của chính request đó**, không điều phối hai thao tác khác nhau. Cần `If-Match`/optimistic concurrency, transaction/atomic state transition và phân loại `412`/`409` hợp lý.

### Tình huống I — “POST đã chuyển tiền, provider timeout”

Payment API chưa nhận response sau khi provider xử lý một khoản tiền.

**Lời giải:** Không tự gửi charge mới với key mới. Dùng provider idempotency/reference và reconciliation; giữ record local ở trạng thái chưa xác định cho đến khi có bằng chứng outcome. Audit sự kiện thực, không ghi hai charge thành công vì hai HTTP request.

### Tình huống J — “Async job trả 202, retry tạo thêm job”

API nhận yêu cầu export, trả `202` nhưng client timeout rồi gửi lại cùng key; server enqueue job khác.

**Lời giải:** Idempotency phải bao phủ **job creation**, retry cùng key trả **cùng operation ID**. Worker phía sau cũng cần dedup và job status, vì `202` chưa chứng minh export đã hoàn tất.

## 20. Checklist trước khi công bố API có Idempotency-Key

1. **Tác dụng nghiệp vụ:** thao tác nào có thể tạo side effect khi retry, và định nghĩa “cùng một thao tác” là gì?
2. **Caller scope:** xác định theo tenant, authenticated client, subject hay partner/workload nào? Có bảo vệ chéo tenant?
3. **Operation scope:** logical operation ID/method/route/resource có ổn định và không trùng giữa create/cancel/refund?
4. **Key generation:** client tạo key đủ entropy, một key cho một thao tác và giữ nguyên qua retry?
5. **Key validation:** có giới hạn format/độ dài, không mang PII/secret và không dùng làm chứng chỉ quyền?
6. **Request fingerprint:** field/headers/query nào ảnh hưởng semantics, canonicalization và version có được công bố?
7. **Mismatch:** cùng key nhưng nội dung khác được từ chối rõ ràng, không update fingerprint hoặc tạo side effect mới?
8. **Atomic claim:** unique index/transaction/CAS có ngăn hai worker cùng xử lý một key?
9. **Crash recovery:** side effect và outcome record có thể cùng commit, hoặc có outbox/reconciliation/fencing?
10. **Replay response:** status/body/Location, header động, trạng thái resource mới và quyền trên replay được định nghĩa?
11. **In-progress:** wait, `409` hay `202` được công bố kèm deadline, retry/backoff và operation status?
12. **Terminal failures:** validation, business conflict, `5xx` và unknown outcome được giữ/retry ra sao?
13. **Retention:** TTL cụ thể, cleanup, client offline/retry muộn và business uniqueness sau TTL có rõ?
14. **Consistency:** phối hợp `If-Match`, atomic state transition, multi-region và external provider theo đúng phạm vi?
15. **Downstream:** event/webhook/queue có dedup riêng, không dựa vào key ingress cho exactly-once toàn hệ thống?
16. **Bảo mật/quota:** authorization cả khi replay, cách lưu outcome, key scope, rate limits và tránh lộ tenant?
17. **Observability:** metric replay/conflict/in-progress/recovery, log giảm nhạy cảm và audit theo transaction?
18. **Compatibility:** đổi fingerprint, operation version, TTL, error code hoặc response replay có lộ trình nâng cấp client?
19. **Kiểm thử:** có test timeout sau commit, crash trước/sau commit, concurrent duplicate, TTL, mismatch và cross-tenant?

## Ghi nhớ

**Idempotency key là tên của một thao tác logic trong một namespace được định nghĩa rõ**, không phải một chuỗi toàn cục có năng lực tự ngăn trùng. Một thiết kế an toàn kết hợp **phạm vi người gọi đã xác thực + phạm vi thao tác ổn định + key do client giữ qua retry**, sau đó kiểm tra **fingerprint của request** để từ chối tái sử dụng key với mục đích mới.

Để cam kết ấy có giá trị khi mạng chập chờn và nhiều worker chạy song song, server còn phải **claim nguyên tử, lưu kết quả, xử lý in-progress/crash, kiểm quyền khi replay, công bố TTL và đối soát các side effect bên ngoài**. Idempotency bổ sung cho HTTP semantics, optimistic concurrency, business uniqueness và kiểm toán — **không thay thế chúng**. Khi những ranh giới này được ghi rõ trong API contract và test bằng side effect thực, consumer mới có thể retry một cách có căn cứ mà không vô tình nhân đôi giao dịch.
