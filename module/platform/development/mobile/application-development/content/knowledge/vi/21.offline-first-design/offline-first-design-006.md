# Định danh thao tác và chống ghi trùng khi thử lại

## Mục tiêu học tập

Sau khi học xong bài này, người học có thể:

1. Phân biệt **thao tác nghiệp vụ (operation/command)**, **lần thử gửi (attempt)**, **request ID**, **resource ID**, **phiên người dùng** và **idempotency key**; biết danh tính nào phải giữ ổn định qua timeout, retry và khởi động lại ứng dụng.
2. Giải thích vì sao **timeout hoặc hủy request không chứng minh máy chủ chưa commit**, tại sao truyền tải có thể diễn ra nhiều lần và idempotency cần được thực thi ở phía nhận.
3. Thiết kế **hợp đồng API có idempotency**, bao gồm key scope, fingerprint của payload, xử lý request trùng đồng thời, phản hồi khi key bị dùng với nội dung khác, thời hạn lưu dấu và xác thực/ủy quyền.
4. Xây dựng **outbox bền vững** cho Android và iOS: tạo operation ID một lần, lưu dữ liệu và lệnh trong transaction, claim/retry có kiểm soát và đánh dấu ACK đúng lệnh.
5. Kết hợp **revision/ETag, thứ tự phụ thuộc, trạng thái đồng bộ, khóa/lease, giới hạn tải và retry/backoff** mà không nhầm chúng với chống ghi trùng phía máy chủ.
6. Phân biệt thao tác **retry an toàn** với **ý định mới của người dùng**, kể cả thao tác tạo phiếu giống hệt nhau hoặc chỉnh sửa payload sau khi đã bấm Lưu.
7. Viết test có thể tái hiện các lỗi khó: **commit rồi mất ACK, hai worker gửi cùng key, process death, ACK đến muộn, key hết hạn, đổi tài khoản, HTTP 409/412/422/429**, và chấp nhận/khước từ theo nghiệp vụ.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng Android/iOS phải lưu được dữ liệu ngoại tuyến, dùng SDK gốc, xử lý lifecycle và đồng bộ qua API kể cả khi mạng biến động. Với các thao tác có tác dụng ghi như **tạo phiếu, xác nhận giao hàng, gửi đơn hàng, cập nhật kho, upload ảnh**, lỗi nguy hiểm không chỉ là “không gửi được”. Lỗi nguy hiểm hơn là **gửi thành công hai lần** hoặc **không biết lần gửi trước đã thành công chưa**.

**Thông điệp cốt lõi:** *Một ý định nghiệp vụ có thể dẫn đến nhiều lần thử mạng, nhưng không được tự động biến thành nhiều tác dụng nghiệp vụ*. Client cần lưu danh tính của ý định; server cần thực thi idempotency trong phạm vi đã thỏa thuận. Chỉ giảm số lần bấm nút hay gọi WorkManager một lần **không đủ**.

## 1. Tình huống mở đầu: đã tạo phiếu nhưng điện thoại báo timeout

Giả sử nhân viên kiểm kê tạo một phiếu `DOC-201` tại kho `WH-01` khi mạng di động chập chờn. Ứng dụng gửi:

```http
POST /v1/documents HTTP/1.1
Authorization: Bearer TEST_TOKEN
Content-Type: application/json
Idempotency-Key: OP-201

{"clientDocumentId":"DOC-201","warehouseId":"WH-01","quantity":12}
```

Máy chủ xác thực, ghi phiếu và commit. Tuy nhiên, kết nối bị ngắt **sau khi commit** nhưng **trước khi điện thoại nhận được ACK**.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant App as Ứng dụng / Outbox
    participant Net as Mạng
    participant S as Backend
    U->>App: Bấm Lưu DOC-201
    App->>App: Ghi draft + OP-201 cục bộ
    App->>Net: POST + Idempotency-Key OP-201
    Net->>S: Chuyển request
    S->>S: Transaction: tạo DOC-201 và lưu OP-201
    S--xNet: ACK bị mất
    Net--xApp: Timeout
    Note over App: Kết quả CHƯA XÁC ĐỊNH, không phải chắc chắn thất bại
    App->>Net: Retry CÙNG OP-201
    Net->>S: POST + Idempotency-Key OP-201
    S->>S: Nhận ra thao tác đã commit
    S-->>App: Trả kết quả đã ghi / trạng thái tương đương
    App-->>U: Đã đồng bộ đúng một phiếu
```

Nếu client sinh `OP-202` cho lượt gửi thứ hai, server có thể hiểu đó là **hai yêu cầu tạo phiếu độc lập** và ghi hai phiếu. Ngược lại, nếu client gọi kết nối timeout là “chắc chắn không lưu được” rồi xóa nháp, người dùng cũng có thể mất dấu một phiếu đã được máy chủ tạo.

**Dữ liệu trong bài:** các tên phiếu, số lượng, operation IDs và endpoint đều là ví dụ giả định. `TEST_TOKEN` là token giả, không phải credential có thể sử dụng. Trong sản phẩm thật, dùng hợp đồng API và định dạng ID của hệ thống.

## 2. Từ vựng: sáu loại định danh không được đánh đồng

### 2.1. Một thao tác có nhiều lần thử

| Tên | Định danh cái gì? | Có đổi khi retry cùng ý định? | Phạm vi dùng |
| --- | --- | --- | --- |
| **Business operation ID** (`operationId`) | Một ý định nghiệp vụ đã được ghi nhận, ví dụ “tạo phiếu DOC-201”. | **Không.** | Outbox, backend idempotency, đối soát, audit. |
| **Idempotency key** | Khóa server dùng để nhận diện các request lặp thuộc **cùng operation**. | **Không.** | HTTP/API theo contract; thường dùng operation ID hoặc giá trị dẫn xuất ổn định. |
| **Attempt ID** | Một lần gửi qua network của operation. | **Có.** | Logging, metrics, timeout, lease/fencing, chẩn đoán. |
| **Request/trace ID** | Một request HTTP hoặc chuỗi xử lý distributed tracing. | Thường đổi theo attempt hoặc tracing contract. | Quan sát kỹ thuật, không mặc định dùng để chống trùng. |
| **Resource/document ID** | Định danh phiếu/tài nguyên được tạo hoặc sửa. | Thường ổn định theo tài nguyên. | REST path, DB primary/business key, UI. |
| **Account/tenant/session identity** | Ai đang thực hiện và trong phạm vi quyền nào. | Session có thể đổi; tenant/account phải được kiểm lại. | Authorization, scope idempotency, phân tách dữ liệu. |

Ví dụ:

```text
operationId      = 3a2c...  (sinh một lần khi nhân viên chọn Lưu)
documentId       = DOC-201  (business identity của phiếu)
attemptId #1     = try-001  (mất kết nối)
attemptId #2     = try-002  (gửi lại)
idempotencyKey   = 3a2c...  (giữ nguyên)
requestTrace #1  = req-abc
requestTrace #2  = req-def
tenant           = COMPANY-A
account          = EMP-17
```

**Không** dùng một timestamp mili giây, thứ tự trong mảng hoặc ID của một `Task`/`Job` làm operation ID bền vững. Timestamp không tự bảo đảm duy nhất, còn Task/Job thường biến mất sau process death.

### 2.2. ID của thao tác khác ID của tài nguyên

Một lệnh `CREATE_DOCUMENT` có thể dùng `documentId` do client sinh để server tránh tạo hai tài nguyên có cùng ID. Tuy nhiên:

- Cùng một document có thể có **nhiều thao tác khác nhau** (CREATE, UPDATE, ADD_PHOTO, COMPLETE), mỗi thao tác có **operation ID riêng**.
- Hai lần bấm “Tạo phiếu mới” với cùng nội dung **có thể là hai ý định hợp lệ** — không được dedup chỉ vì payload giống nhau.
- Hai request dùng cùng key nhưng payload khác **không nên lặng lẽ được chấp nhận** như cùng operation.
- `NSManagedObjectID`, SwiftData persistent ID hoặc SQLite `rowid` không mặc nhiên là business ID hoặc idempotency key.

Một thiết kế tốt có thể dùng **cả client-generated resource ID và operation ID**: một ID xác định **đối tượng**, ID kia xác định **lệnh** được áp lên nó.

### 2.3. Sinh operation ID tại thời điểm nào?

Thời điểm thường hợp lý: ngay khi user/use case **chấp nhận một ý định lưu cụ thể**, trước khi ghi outbox và trước khi gửi network. Ví dụ `UUID.randomUUID()` trên Kotlin hoặc `UUID()` trên Swift dùng nguồn tạo UUID của nền tảng; hệ thống có yêu cầu bảo mật đặc thù nên dùng định danh đủ ngẫu nhiên, không dự đoán được và phù hợp contract.

**Sau khi ID đã được gắn với snapshot/payload đã lưu, mọi retry của cùng ý định phải dùng lại ID đó**. Khi người dùng sửa nội dung sau đó và xác nhận một thao tác mới, tạo operation ID mới, đồng thời thiết kế dependency/revision tương ứng.

## 3. Vì sao mạng không thể đảm bảo “gửi đúng một lần”?

### 3.1. Những cửa sổ lỗi thường gặp

```text
Client                 Network                     Server
  | --- request -------->| (A) drop request           |
  | -------------------->| --------->| (B) xử lý lỗi trước commit
  | -------------------->| --------->| commit thành công
  | <--- response lost ---| (C) drop response          |
  | [timeout]            |                            |
```

Đối với client, (A), (B), (C) đều có thể hiện ra như **timeout/no response**. Ở (C), tác dụng nghiệp vụ đã xảy ra. Đôi khi client biết server trả một status lỗi, nhưng status đó cũng không tự chứng minh những side effects ở hệ thống phụ đã/không được thực hiện trừ khi contract đảm bảo.

### 3.2. At-most-once, at-least-once và hiệu ứng đúng một lần

| Mục tiêu | Cách gần đúng | Trade-off |
| --- | --- | --- |
| **At-most-once attempt** | Không retry sau timeout. | Có nguy cơ **mất thao tác**. |
| **At-least-once delivery/processing attempt** | Lưu outbox và retry đến khi có kết luận. | Request có thể **đến server nhiều lần**. |
| **Exactly-once business effect trong phạm vi định nghĩa** | Retry cùng operation ID; server dedup atomic với nghiệp vụ; downstream cũng phải có bảo vệ phù hợp. | Cần thiết kế server/transaction/retention; **không đồng nghĩa HTTP chỉ chạy một lần**. |

Trong thực tế, offline-first thường hướng tới **at-least-once attempts + idempotent effects**. Không nên tuyên bố có bảo đảm “exactly once toàn hệ thống” chỉ vì dùng một queue/actor đơn lẻ hoặc vì HTTP framework tự hủy request.

### 3.3. Hủy, timeout và mất ACK có nghĩa gì?

- **Cancel một coroutine/Swift Task** có thể yêu cầu client ngừng chờ hoặc hủy transport, nhưng không rollback transaction **đã commit ở server**.
- **Call timeout** chỉ mô tả rằng client không quan sát được kết quả trong thời hạn; không chứng minh server đã hay chưa xử lý.
- **Mất ACK** biến kết quả thành **unknown outcome**. Để đối soát, dùng ID bền, endpoint truy vấn trạng thái hoặc retry idempotent theo contract.
- **Không có mạng** không đồng nghĩa outbox cần xóa hay cần tạo ID mới. Nó chỉ khiến operation chờ.

## 4. Idempotency thực chất là gì?

### 4.1. Khái niệm

Một operation được thực thi *idempotent* trong một phạm vi xác định khi **gửi lại cùng operation** không làm thay đổi tác dụng nghiệp vụ thêm lần nữa ngoài tác dụng được chấp nhận ban đầu. Backend có thể gửi **lại kết quả cũ**, gửi trạng thái hiện tại hoặc mã phản hồi được hợp đồng quy định. HTTP response byte-for-byte không nhất thiết giống nhau, nhưng kết quả nghiệp vụ phải đáp ứng contract.

Ví dụ:

```text
OP-201: tạo phiếu DOC-201, quantity=12
Gửi lần 1 -> server commit một phiếu.
Gửi lần 2 cùng OP-201 -> không tạo phiếu thứ hai.
Gửi lần 3 cùng OP-201 -> vẫn không tạo phiếu thứ ba.

OP-202: tạo phiếu DOC-202, quantity=12
Đây có thể là ý định mới hợp lệ, dù payload giống OP-201.
```

### 4.2. HTTP methods không thay idempotency nghiệp vụ

GET/PUT/DELETE có semantics idempotent được định nghĩa trong HTTP, còn POST không được bảo đảm idempotent theo mặc định. Tuy nhiên:

- `PUT` với cùng resource và cùng representation có semantics idempotent theo giao thức, nhưng **side effects bổ sung** của app (gửi thông báo, thu phí, audit) vẫn cần thiết kế riêng.
- `DELETE` lặp lại có thể trả 404 thay vì 200; tác dụng xóa tài nguyên vẫn idempotent theo định nghĩa HTTP.
- `POST` thường được dùng để tạo resource hoặc chạy action có side effect, nên có thể cần **idempotency key do API quy định**.
- Tránh tự động retry các HTTP requests **chưa rõ tính an toàn** chỉ vì thư viện đánh dấu chúng là retryable.

Một request body giống nhau không tự biến POST thành idempotent; phải có **hợp đồng và bảo đảm phía server**.

### 4.3. Chống double tap chỉ là UX

Vô hiệu hóa nút “Gửi” khi đang gửi, debounce hoặc dùng `distinctUntilChanged` có thể giảm thao tác nhầm trên một màn hình. Nhưng:

- App có thể có hai cửa sổ hoặc hai thiết bị.
- WorkManager và người dùng bấm “Thử lại” có thể cùng khởi động sync.
- Một worker có thể chết sau server commit, rồi worker khác retry.
- Mạng có thể tự retransmit ở tầng dưới mà ứng dụng không thấy.

Do đó **disable button, single-flight UI, unique work và mutex chỉ giảm số lần gửi không cần thiết; server idempotency vẫn là hàng rào cuối cùng**.

## 5. Hợp đồng API idempotency cần quy định những gì?

### 5.1. Request minh họa

```http
POST /v1/documents HTTP/1.1
Authorization: Bearer TEST_TOKEN
Content-Type: application/json
Idempotency-Key: 7f8b4f6e-d0e0-4ea1-a528-9f5feafc2a91

{
  "clientDocumentId": "DOC-201",
  "warehouseId": "WH-01",
  "quantity": 12,
  "expectedRevision": 0
}
```

`Idempotency-Key` là một cách thể hiện phổ biến, **không mặc định mọi API đều hỗ trợ hoặc có cùng semantics**. Với backend riêng, client và server phải thống nhất tên header/body, phạm vi key, xử lý trùng, thời hạn lưu, tình huống concurrent in-flight và cách đối soát. Không tự thêm header rồi cho rằng server sẽ xử lý đúng.

### 5.2. Phạm vi nhận diện key

Server cần định nghĩa key theo scope, ví dụ:

```text
(tenantId, authenticatedPrincipalId, operationType, idempotencyKey)
```

Tuỳ chính sách, scope có thể dựa trên **tenant + operation type + key** thay vì user, nếu có thao tác được retry hợp lệ sau khi service account thay đổi; nhưng mọi trường hợp cần **authorization riêng**. Một key có thể đoán được hoặc được biết bởi account khác **không phải credential** và không thể cho người đó đọc kết quả riêng tư.

### 5.3. Quy tắc cho cùng key

| Request tới | Server đã biết key? | Cách xử lý kỳ vọng theo contract |
| --- | --- | --- |
| Key mới, payload hợp lệ | Chưa | Thực hiện transaction và ghi kết quả chống trùng. |
| Cùng key, **cùng thao tác/payload** sau khi commit | Đã hoàn tất | Không tạo side effect mới; trả kết quả cũ hoặc trạng thái tương đương. |
| Cùng key, **payload khác** | Đã biết | Từ chối vì key bị dùng cho nội dung khác; không coi là retry bình thường. |
| Cùng key đang chạy ở request khác | Đang xử lý | Chờ có giới hạn, hoặc trả trạng thái `IN_PROGRESS`/retry-later theo contract. |
| Key mới nhưng business ID trùng | Không biết key | Business uniqueness/constraints xử lý; idempotency key **không thay thế** constraint. |
| Key hết thời hạn lưu | Không còn record dedup | Không còn bảo đảm tránh trùng qua key đó; phải có truy vấn trạng thái/business ID hoặc retention đủ dài. |

Mã HTTP cụ thể (200/201 cho replay, 202 cho pending, 409/422 cho key conflict…) **phụ thuộc API**, không có một bộ status thống nhất bắt buộc cho mọi hệ thống. Test phải dùng quy tắc đã ghi trong hợp đồng.

### 5.4. Request fingerprint

Để tránh cùng ID áp cho hai lệnh khác nhau, backend thường lưu fingerprint của **method, resource, operation type và payload có ý nghĩa**. Có thể hash một dạng canonical representation theo contract:

```text
fingerprint = SHA-256(
  canonical(method, route, operationType, tenantScope, payload)
)
```

**Không** phụ thuộc vào thứ tự khóa JSON hoặc whitespace ngẫu nhiên nếu hai client serializer hợp lệ có thể tạo bytes khác nhau. Cần quy tắc canonicalization hoặc so sánh những field nghiệp vụ xác định; bỏ qua các metadata thay đổi giữa attempts như `requestId` nếu chúng không thuộc định nghĩa operation. Hash không thay authorization hoặc validation.

### 5.5. Retention và giới hạn bảo đảm

Nếu một nhân viên offline **14 ngày**, nhưng server chỉ giữ idempotency records **24 giờ**, lần retry sau 14 ngày có thể bị coi là một thao tác mới. Cần ít nhất một trong các chiến lược:

- Giữ ledger idempotency trong một khoảng tương ứng **thời gian retry ngoại tuyến lớn nhất đã cam kết**, cộng biên phù hợp.
- Dùng **business operation ID** hoặc **client-generated resource ID** bền trong bảng nghiệp vụ, có unique constraint để nhận diện lâu dài.
- Cung cấp **endpoint đối soát operation status** qua ID bền trước khi quyết định gửi lại.

Thời gian retention, xử lý khi key đã hết hạn và quyền xóa dữ liệu phải có trong hợp đồng backend. Không hứa chống ghi trùng vô thời hạn khi server chỉ lưu ledger ngắn hạn.

## 6. Bảo đảm ở client và server phải ghép đúng chỗ

### 6.1. Ranh giới trách nhiệm

```mermaid
flowchart TD
    U["Một ý định được user xác nhận"] --> A["Client: sinh operationID đúng một lần"]
    A --> B["Local transaction: Draft + Outbox"]
    B --> C["Worker claim + retry, giữ nguyên ID/payload"]
    C --> D["HTTP + Idempotency-Key + Auth"]
    D --> E["Server: kiểm scope và fingerprint"]
    E --> F["Atomic: business effect + idempotency ledger"]
    F --> G["ACK/Result gắn đúng operationID"]
    G --> H["Client compare-and-set ACK + cập nhật UI"]
    C -->|Timeout| I["UNKNOWN/RETRY_WAIT, không tạo ID mới"]
    I --> C
```

**Client bảo đảm:** một ý định được lưu bền, operation ID ổn định, retry hợp lý, không quên payload, không tự báo synced. **Server bảo đảm:** cùng operation không tạo side effect lặp trong phạm vi contract, kiểm auth/quyền/revision và trả thông tin để client đối soát.

### 6.2. Ba tầng “chống trùng”

1. **UI prevention:** nút đang gửi bị disable, sự kiện double tap được kiểm soát. Giảm request thừa nhưng không có guarantee toàn hệ thống.
2. **Local scheduler dedup:** nhiều worker/scene cùng claim một outbox entry bằng transaction/lease. Tránh lãng phí và tranh chấp trên thiết bị nhưng vẫn có crash/retry.
3. **Server idempotency:** unique constraints và atomic business commit. Đây là nơi xác định hiệu ứng nghiệp vụ có được áp thêm lần nữa hay không.

Nếu app chỉ triển khai tầng 1–2 mà không có tầng 3, **response loss sau commit** vẫn có nguy cơ tạo trùng.

### 6.3. Hai điều không được khẳng định

**Sai:** “Có `Mutex` trong ViewModel nên không có request trùng.” Mutex chỉ bảo vệ vùng critical section trong cùng scope/runtime, không bảo vệ nhiều process hoặc server.

**Sai:** “HTTP POST đã bị hủy nên server chắc chắn không tạo phiếu.” Tác vụ có thể đã commit. Phải đối soát bằng ID bền thay vì đoán.

## 7. Thiết kế outbox bền vững: một ý định, một bản ghi thao tác

### 7.1. Outbox lưu cái gì?

Một outbox entry là **bản ghi của lệnh nghiệp vụ đã được chấp nhận cục bộ nhưng chưa được server xác nhận**. Khác với một network request tạm thời, nó cần sống qua app foreground/background, process death, restart và retry có giới hạn.

| Trường | Ý nghĩa | Bất biến cần bảo vệ |
| --- | --- | --- |
| `operationId` | Identity bất biến của lệnh. | Không tạo lại khi retry. |
| `tenantId/accountId` | Chủ sở hữu, phạm vi quyền và storage partition. | Không gửi dưới tài khoản khác chỉ vì đã login lại. |
| `documentId` | Business entity chịu tác động. | Liên kết với draft đúng tenant. |
| `kind` | `CREATE_DOCUMENT`, `UPDATE`, `ATTACH_FILE`, `COMPLETE`… | Retry cùng ngữ nghĩa. |
| `payloadVersion` | Phiên bản schema của payload/command. | App mới vẫn biết cách đọc old pending operation. |
| `payloadSnapshot` | Dữ liệu đóng băng của thao tác. | Không âm thầm đổi payload khi retry cùng key. |
| `expectedRevision` | Precondition từ server hoặc aggregate. | Không ghi đè bản mới bằng bản cũ. |
| `dependsOn` | Operation cần ACK trước khi chạy lệnh này. | Tôn trọng thứ tự nghiệp vụ. |
| `state` | PENDING/IN_FLIGHT/RETRY_WAIT/ACKED/NEEDS_ACTION… | UI hiển thị đúng điều đã biết. |
| `attemptCount/nextRetryAt` | Policy retry và backoff. | Không spam hoặc retry vô tận. |
| `attemptToken/leaseUntil` | Phát hiện worker claim/ACK lỗi thời. | Một worker cũ không ghi đè kết quả của worker mới. |
| `serverResult/serverRevision` | Kết quả đã được backend chấp nhận. | Chỉ ghi ACK khi khớp operation và scope. |

**Không lưu raw access token hoặc refresh token cùng payload outbox.** Worker lấy credential hợp lệ từ auth layer lúc gửi, rồi server kiểm quyền tại thời điểm xử lý. Nếu token được refresh hoặc account bị thu hồi, operation ID và payload nghiệp vụ vẫn giữ nguyên.

### 7.2. Ghi nháp và outbox trong cùng transaction

Nếu ứng dụng commit nháp thành công nhưng crash **trước khi thêm outbox**, người dùng nhìn thấy “Đã lưu” nhưng thao tác sẽ không được gửi. Nếu chỉ thêm outbox nhưng nháp chưa commit, worker có thể upload dữ liệu thiếu. Bởi vậy:

```text
User ấn "Lưu" cho DOC-201
  → Use case validate
  → operationId = một UUID mới cho ý định này
  → payload snapshot = phiếu tại thời điểm nhấn Lưu
  → DATABASE TRANSACTION:
       upsert local document
       insert outbox(operationId, immutable payload, PENDING)
     COMMIT
  → UI: "Đã lưu trên thiết bị · Chờ đồng bộ"
```

Nếu transaction lỗi, app không được báo “đã lưu trên thiết bị”. Nếu lưu ảnh như file riêng, phải thiết kế **staging/rename và phục hồi crash windows** vì transaction DB không bao trùm filesystem.

### 7.3. Có cần chống double tap ngay tại outbox không?

Có. Nếu hai event “bấm Lưu” cùng một ý định đến rất sát nhau, đừng chỉ dựa trên trạng thái UI. Cần use case dùng **intent token** ổn định cho lượt submit đang diễn ra hoặc constraint nghiệp vụ như `(tenantId, draftId, submissionGeneration)` để bảo đảm không sinh hai operation cùng ý định. Khi user chủ động tạo **hai phiếu khác nhau**, hai ID khác nhau vẫn hợp lệ.

Không tự dedup bằng `SHA-256(payload)` đơn độc: hai đơn giao hàng có nội dung giống hệt vẫn có thể là hai giao dịch thật.

## 8. State machine của operation: lưu thật, chờ thật, ACK thật

### 8.1. Những trạng thái hữu ích

```mermaid
stateDiagram-v2
    [*] --> PENDING: local transaction commit
    PENDING --> IN_FLIGHT: worker claim operation
    IN_FLIGHT --> ACKED: server confirmed matching operation
    IN_FLIGHT --> RETRY_WAIT: timeout/5xx/transport failure
    RETRY_WAIT --> IN_FLIGHT: due + network + authorization
    IN_FLIGHT --> REAUTH_REQUIRED: session cannot be refreshed
    REAUTH_REQUIRED --> RETRY_WAIT: trusted sign-in completed
    IN_FLIGHT --> NEEDS_CORRECTION: validation/conflict/permission
    NEEDS_CORRECTION --> [*]: user resolves via new operation
    ACKED --> [*]: durable audit / retention policy
```

Các tên chỉ là một **state machine gợi ý**. Một ứng dụng có thể dùng `UNKNOWN_RESULT` tạm sau timeout thay vì đưa ngay vào `RETRY_WAIT`; điều quan trọng là **không báo chắc chắn failed** khi server có thể đã commit.

### 8.2. Phân biệt trạng thái operation và trạng thái phiếu

Một phiếu có thể:

- Được **lưu local** ở version nháp N, trong khi operation cập nhật N đang `PENDING`.
- Có operation N đã `ACKED`, nhưng người dùng tiếp tục sửa nháp thành N+1 chưa được sync.
- Có operation khác bị `NEEDS_CORRECTION` do server từ chối, trong khi một phần dữ liệu trước đã đồng bộ thành công.

Vì vậy **không đặt duy nhất một cờ `isSynced=true` cho cả phiếu** nếu có nhiều revisions và attachments. Trạng thái hiển thị phải phản ánh **revision nào đã được xác nhận** và có operation pending nào sau đó.

### 8.3. Những chuyển trạng thái không hợp lệ

| Chuyển sai | Vì sao sai |
| --- | --- |
| `PENDING → ACKED` ngay khi WorkManager enqueue. | Enqueue không phải server ACK. |
| `IN_FLIGHT → FAILED_FOREVER` vì client timeout. | Outcome có thể unknown sau server commit. |
| `ACKED → IN_FLIGHT` vì callback worker cũ tới muộn. | ACK là terminal cho operation đó; không mở lại bởi attempt cũ. |
| `REAUTH_REQUIRED → ACKED` chỉ nhờ biometric local prompt. | Backend vẫn chưa xác thực và ACK thao tác. |
| `NEEDS_CORRECTION → PENDING` sau khi sửa payload nhưng giữ key cũ. | Đã thành **ý định/payload khác**, cần lệnh mới với dependency/revision thích hợp. |

### 8.4. Retry cùng payload, tạo lệnh mới khi thay đổi nội dung

Giả sử user tạo phiếu quantity=12 với `OP-201`. Khi server trả 422, họ sửa quantity=10:

```text
OP-201: CREATE(quantity=12) -> REJECTED_VALIDATION
User sửa dữ liệu và xác nhận lại:
OP-202: CREATE(quantity=10) -> thao tác mới theo business workflow
```

Nếu server đã xử lý `OP-201`, lệnh thứ hai có thể phải là **UPDATE** dựa trên tài nguyên cũ thay vì CREATE. App cần đối soát trước khi cho tạo operation mới khi kết quả cũ còn unknown. Với 422 từ một backend xác nhận không commit, tạo operation mới có thể đúng; với timeout không rõ kết quả, không được tự suy ra điều đó.

## 9. Android: Room transaction cho bản nháp và outbox

### 9.1. Ví dụ entity tối giản

Ví dụ Kotlin dùng Room; các tên bảng và fields thuộc bài học, không phải schema production:

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Index
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Transaction
import androidx.room.Upsert

@Entity(tableName = "documents", primaryKeys = ["tenantId", "documentId"])
data class DocumentRow(
    val tenantId: String,
    val documentId: String,
    val quantity: Int,
    val localRevision: Long,
    val lastAckedRevision: Long?
)

@Entity(
    tableName = "outbox",
    primaryKeys = ["tenantId", "operationId"],
    indices = [Index(value = ["state", "nextAttemptAtMs"])]
)
data class OutboxRow(
    val tenantId: String,
    val operationId: String,
    val documentId: String,
    val kind: String,
    val payloadJson: String,
    val payloadVersion: Int,
    val expectedRevision: Long?,
    val state: String = "PENDING",
    val attemptCount: Int = 0,
    val nextAttemptAtMs: Long = 0L,
    val attemptToken: String? = null,
    val leaseUntilMs: Long? = null
)

@Dao
interface DocumentOutboxDao {
    @Upsert
    suspend fun upsertDocument(row: DocumentRow)

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertOperation(row: OutboxRow)

    @Transaction
    suspend fun saveDraftAndEnqueue(
        document: DocumentRow,
        operation: OutboxRow
    ) {
        require(document.tenantId == operation.tenantId)
        require(document.documentId == operation.documentId)
        upsertDocument(document)
        insertOperation(operation)
    }
}
```

**Điểm chính:** Room thực hiện phương thức `@Transaction` như một giao dịch database, vì vậy lỗi chèn operation (ví dụ key trùng) phải làm toàn bộ transaction bị rollback. Trong sản phẩm thật:

- Phải validation command identity ở **use case**, scope tenant và foreign-key/constraints phù hợp.
- Dùng ID sinh **một lần** và lưu trước khi khởi tạo retry. Không gọi lại `UUID.randomUUID()` trong worker.
- Không dùng `@Upsert` để **ghi đè một outbox row đã có** bằng payload mới dưới cùng key.
- Cần thêm `dependsOn`, payload hash, file references, account scope, timestamps và indices phù hợp workload.
- `localRevision` khác với `serverRevision`: phải định nghĩa chuyển đổi và chính sách merge rõ.

### 9.2. Tách một lần claim khỏi lần gửi HTTP

Worker không nên mở SQLite transaction, giữ lock suốt một request mạng 20 giây, rồi mới commit. Thay vào đó:

1. Chọn operation đủ điều kiện.
2. **Claim bằng UPDATE có điều kiện trong transaction ngắn** (compare-and-set), gắn `attemptToken` mới và lease.
3. Commit claim, sau đó **mới gửi HTTP** ra ngoài transaction.
4. Sau response, mở transaction ngắn để kiểm **attemptToken/lease owner** và state trước khi ghi ACK hoặc schedule retry.

Ví dụ một câu lệnh claim trên Room:

```kotlin
@Query("""
    UPDATE outbox
    SET state = 'IN_FLIGHT',
        attemptToken = :attemptToken,
        leaseUntilMs = :leaseUntilMs,
        attemptCount = attemptCount + 1
    WHERE tenantId = :tenantId
      AND operationId = :operationId
      AND state IN ('PENDING', 'RETRY_WAIT')
      AND nextAttemptAtMs <= :nowMs
""")
suspend fun claim(
    tenantId: String,
    operationId: String,
    attemptToken: String,
    nowMs: Long,
    leaseUntilMs: Long
): Int
```

**Lưu ý:** đoạn trên là **một phương thức thêm vào DAO**; chưa bao gồm việc chọn ứng viên, dependency validation, reclaim IN_FLIGHT đã hết lease hoặc kiểm phân quyền. Reclaim cần logic rõ và transaction: một attempt cũ có thể vẫn gửi request, nên dù có lease local, **server vẫn phải idempotent**. Nếu nhiều worker claim đồng thời, một UPDATE thành công cần được nhận diện qua số row affected, không phải “đã gọi hàm claim”.

### 9.3. Đánh dấu ACK theo identity và version

Ví dụ query guard:

```kotlin
@Query("""
    UPDATE outbox
    SET state = 'ACKED',
        attemptToken = NULL,
        leaseUntilMs = NULL
    WHERE tenantId = :tenantId
      AND operationId = :operationId
      AND state = 'IN_FLIGHT'
      AND attemptToken = :attemptToken
""")
suspend fun acknowledgeAttempt(
    tenantId: String,
    operationId: String,
    attemptToken: String
): Int
```

Thực tế, ACK transaction còn cần **xác minh server returned resource/operation ID, response revision và account scope**, cập nhật trạng thái phiếu và operation cùng lúc. Nếu client đã có local revision mới hơn, ACK cũ **không được đánh dấu cả phiếu là đồng bộ hoàn toàn**. Cơ chế `attemptToken` là local fencing cho callback worker; bản ghi idempotency phía server vẫn là nguồn tránh side effect lặp.

### 9.4. Room không tự đồng bộ

Room/SQLite đảm bảo transaction local. Nó không tự cung cấp **idempotent HTTP semantics, server permissions, token refresh, network retry policy, WorkManager scheduling** hay điều phối nhiều thiết bị. Những thứ đó phải được xây ở Repository/sync layer và kiểm thử riêng.

## 10. Android: WorkManager và retry cùng operation ID

### 10.1. WorkManager là bộ điều phối cơ hội thực thi

WorkManager hữu ích khi Android cần đảm bảo một số công việc bền qua app restart và chạy lại khi điều kiện phù hợp. Tuy nhiên:

- WorkManager có thể retry hoặc khởi tạo lại worker sau process death.
- `enqueueUniqueWork` giúp tránh các **lịch WorkManager trùng** theo tên/policy, nhưng không chứng minh POST server chỉ xảy ra một lần.
- WorkManager input `Data` không thay thế database cho payload lớn/ảnh; nên truyền work type hoặc ID ngắn, đọc outbox từ Room.
- Constraints `NetworkType.CONNECTED` không bảo đảm API thực tế sẵn sàng; request có thể vẫn timeout hoặc nhận 503/429.

### 10.2. Skeleton worker theo storage authority

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class OutboxSyncWorker(
    context: Context,
    params: WorkerParameters,
    private val syncRepository: SyncRepository
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result =
        when (syncRepository.processReadyOperations()) {
            SyncOutcome.Idle -> Result.success()
            SyncOutcome.Completed -> Result.success()
            SyncOutcome.NeedsRetry -> Result.retry()
            SyncOutcome.RequiresUserAction -> Result.success()
        }
}

interface SyncRepository {
    suspend fun processReadyOperations(): SyncOutcome
}

enum class SyncOutcome {
    Idle, Completed, NeedsRetry, RequiresUserAction
}
```

Đây là **skeleton**: WorkManager không tự inject constructor `SyncRepository`; production cần cấu hình `WorkerFactory` hoặc DI integration phù hợp. `processReadyOperations` chịu trách nhiệm đọc/claim đúng outbox, gửi cùng ID/key, kiểm quyền, xử lý errors và lưu state. `RequiresUserAction` được giữ trong DB; trả `Result.success()` **không có nghĩa nghiệp vụ đã thành công**, chỉ nghĩa worker không cần retry ngay một lỗi người dùng chưa giải quyết.

### 10.3. Chính sách retry ở đâu?

Có thể kết hợp WorkManager backoff với `nextRetryAtMs` trong outbox, nhưng phải có **một nguồn chính** để tránh worker đánh thức liên tục khi entry chưa đến hạn. Nếu backend trả `Retry-After`, app cần tính thời điểm đủ điều kiện và lập lại lịch theo khả năng OS, không hứa chạy đúng từng mili giây.

WorkManager bị hủy hoặc hoạt động trùng không đồng nghĩa rollback request HTTP đã đi. Worker chỉ được đổi state của operation **trong transaction được guard bởi attempt token** và không được tạo ID mới cho một retry.

## 11. iOS: outbox transaction và URLSession

### 11.1. Giao diện storage có thể kiểm thử

Trên iOS, có thể hiện thực outbox bằng **Core Data, SwiftData hoặc SQLite**. Dù chọn giải pháp nào, nên có API thể hiện rõ **transaction + claim + ACK**:

```swift
import Foundation

struct PendingCommand: Sendable, Codable {
    let operationID: UUID
    let documentID: UUID
    let tenantID: String
    let expectedRevision: Int?
    let payloadData: Data
    let kind: String
}

struct ClaimedCommand: Sendable {
    let command: PendingCommand
    let attemptToken: UUID
}

protocol OutboxStore: Sendable {
    // Atomic: ghi draft + operation cùng commit.
    func saveDraftAndEnqueue(
        document: Data,
        command: PendingCommand
    ) async throws

    // Claim một entry sẵn sàng, dựa trên transaction/lease.
    func claimNext(now: Date) async throws -> ClaimedCommand?

    func acknowledge(
        operationID: UUID,
        attemptToken: UUID,
        serverRevision: Int
    ) async throws

    func deferRetry(
        operationID: UUID,
        attemptToken: UUID,
        nextAttemptAt: Date
    ) async throws
}
```

Trong implementation thật, `acknowledge` phải đối chiếu tenant/document, state và response ID, rồi commit ACK + revision theo policy. Tham số `document: Data` chỉ là placeholder bài giảng; production nên nhận domain snapshot đã validate và tách payload file/metadata để không đưa ảnh lớn vào DB.

### 11.2. Swift URLSession gửi key bền vững

```swift
import Foundation

struct APIReceipt: Decodable, Sendable {
    let operationId: String
    let documentId: String
    let revision: Int
}

enum UploadError: Error {
    case invalidHTTPResponse
    case serverRejected(Int)
    case invalidReceipt
}

func submitCommand(
    _ command: PendingCommand,
    token: String,
    baseURL: URL,
    session: URLSession = .shared
) async throws -> APIReceipt {
    let url = baseURL.appending(path: "v1/documents")
    var request = URLRequest(url: url)
    request.httpMethod = "POST"
    request.setValue("application/json", forHTTPHeaderField: "Content-Type")
    request.setValue("Bearer " + token, forHTTPHeaderField: "Authorization")
    request.setValue(
        command.operationID.uuidString,
        forHTTPHeaderField: "Idempotency-Key"
    )
    request.httpBody = command.payloadData

    let (data, response) = try await session.data(for: request)
    guard let http = response as? HTTPURLResponse else {
        throw UploadError.invalidHTTPResponse
    }
    guard (200...299).contains(http.statusCode) else {
        throw UploadError.serverRejected(http.statusCode)
    }
    let receipt = try JSONDecoder().decode(APIReceipt.self, from: data)
    guard receipt.operationId.caseInsensitiveCompare(
        command.operationID.uuidString
    ) == .orderedSame else {
        throw UploadError.invalidReceipt
    }
    return receipt
}
```

**Giới hạn ví dụ:**

- `baseURL.appending(path:)` cần kiểm availability với iOS deployment target; nếu hỗ trợ OS cũ hơn, dùng `URLComponents`/cách tạo URL đã được kiểm thử.
- Ví dụ minh họa **POST create**. Với UPDATE/ATTACH_FILE, URL và method phải dựa vào `command.kind`; không gửi tất cả operation tới một endpoint create.
- Đang dùng token đưa vào tham số để dạy contract; production lấy từ **auth/session manager** có kiểm tra account/expiry, không log token hay lưu nó trong outbox.
- Error mapper phải phân biệt 401, 403, 409/412, 422, 429, 5xx và transport errors. Đoạn code ném status để tầng gọi áp policy; **không retry mọi status giống nhau**.
- Một 2xx chưa đủ: cần kiểm receipt có tenant/document ID, revision và expected operation để không ACK nhầm.
- Để truyền file nền, cân nhắc **background URLSession** theo lifecycle riêng; một `Task` thường không tự chạy xuyên process termination.

### 11.3. Không giữ SQLite/SwiftData/Core Data transaction trong lúc chờ HTTP

Với Swift Concurrency, cách làm đúng tương tự Android:

```text
1. Storage actor/context/queue: claim OP-201 và commit lease.
2. URLSession: gọi POST OP-201, await response, không giữ DB transaction.
3. Storage actor/context/queue: kiểm attemptToken, account, ACK.
4. Nếu timeout: defer retry bằng chính OP-201.
5. Nếu process bị kill giữa các bước: khởi động lại, reclaim sau lease
   và gửi OP-201 với payload không đổi.
```

Kết quả của `URLSession.data(for:)` có thể đến sau khi màn hình đã đóng; **Repository** xử lý operation bền, UI chỉ quan sát state. Không đưa `ModelContext` hoặc `NSManagedObject` qua actor boundary không đúng contract; dùng snapshot/ID an toàn.

## 12. Server: chống trùng phải được commit cùng tác dụng nghiệp vụ

### 12.1. Tại sao check trước rồi insert sau là sai?

Phản mẫu:

```text
Request A: SELECT idempotencyKey -> chưa có
Request B: SELECT idempotencyKey -> chưa có
Request A: INSERT document
Request B: INSERT document
Request A: INSERT ledger
Request B: INSERT ledger hoặc bị lỗi unique quá muộn
```

Nếu một worker thấy key chưa tồn tại rồi thực hiện side effect trước khi giữ khóa/constraint, **hai request đồng thời có thể tạo hai phiếu**. Kiểm “đã xử lý key này chưa” bằng cache hoặc memory map đơn lẻ không đủ khi có nhiều API server instances.

### 12.2. Ledger idempotency

Một schema quan hệ ở backend có thể là:

```sql
CREATE TABLE idempotency_ledger (
    tenant_id           TEXT NOT NULL,
    principal_id        TEXT NOT NULL,
    operation_type      TEXT NOT NULL,
    idempotency_key     TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    state               TEXT NOT NULL,
    response_status     INTEGER,
    response_json       TEXT,
    resource_id         TEXT,
    created_at_ms       BIGINT NOT NULL,
    expires_at_ms       BIGINT NOT NULL,
    PRIMARY KEY (
        tenant_id, principal_id,
        operation_type, idempotency_key
    )
);
```

Schema là **minh họa**, không dùng thay migration SQL production. Lưu full response cần cân nhắc PII, mã hóa, kích thước và retention. Một lựa chọn khác lưu **resource ID + outcome reference** để tái dựng phản hồi đã được authorize.

### 12.3. Pseudocode transaction atomic

```text
handle POST /documents (authenticated principal):
  validate auth, tenant, request schema
  key = (tenant, principal, CREATE_DOCUMENT, idempotencyKey)
  fingerprint = canonical hash(command fields)

  BEGIN TRANSACTION
    INSERT/CLAIM ledger(key, fingerprint) via UNIQUE constraint
      (được đồng bộ hóa cho concurrent calls)
    IF existing key has different fingerprint:
       return stable KEY_REUSED_WITH_DIFFERENT_PAYLOAD error
    IF existing key already committed:
       authorize access to result
       return recorded outcome / resource reference
    IF another request is in progress:
       wait boundedly or return IN_PROGRESS per contract

    validate current business state and permissions
    enforce unique business resource ID and revision precondition
    write exactly one business effect for this operation
    write ledger completed result FOR SAME OPERATION
  COMMIT TRANSACTION

  send HTTP response
```

Đây là **pseudocode logic**; cách acquire lock/unique row, cô lập transaction, xử lý transaction chờ và trả response phụ thuộc database/backend framework. Điều bất biến là **business effect và kết quả dedup được commit cùng transaction** khi dùng chung database. Nếu server crash sau commit nhưng trước HTTP response, lần retry nhìn thấy ledger hoàn tất và **không tạo thêm một hiệu ứng tương đương**.

### 12.4. Race ở key chưa có và key đang IN_PROGRESS

Hai POST dùng cùng key có thể đến **gần như đồng thời**. Có ít nhất hai chiến lược:

1. Một request được chọn làm **owner** thông qua unique insert/lock; request còn lại chờ trong một deadline, rồi trả kết quả owner nếu xong.
2. Request còn lại nhận phản hồi **đang xử lý** và client đối soát/retry theo contract; không tạo thêm một bản ghi nghiệp vụ.

Nếu ledger lưu `IN_PROGRESS` **ngoài** transaction nghiệp vụ, server phải thiết kế recovery cho owner chết giữa chừng, lease/fencing và cách phát hiện đã commit business effect hay chưa. Không coi một row IN_PROGRESS tồn tại vĩnh viễn là tình huống có thể bỏ qua.

### 12.5. Nếu business effect nằm ở hệ thống khác?

Một server có thể đồng thời **ghi DB, gửi email, cập nhật kho trong ERP và phát event**. Một transaction ở database của API **không thể tự atomic với mọi hệ thống bên ngoài**.

Một thiết kế thường dùng là **transactional outbox phía server**:

```mermaid
flowchart LR
    API["POST + operationID"] --> TX["Transaction: business row + ledger + server outbox"]
    TX --> ACK["HTTP ACK"]
    TX --> PUB["Background event publisher"]
    PUB --> DOWN["Downstream service"]
    DOWN --> DEDUP["Inbox/unique event ID"]
```

Publisher có thể gửi event lặp sau crash; downstream phải có **inbox/idempotent consumer** hoặc transaction/constraint tương ứng. Không tuyên bố “exactly once trên tất cả hệ thống” chỉ vì API DB đã tránh duplicate.

## 13. Chống trùng không thay thế thứ tự hay kiểm tra phiên bản

### 13.1. Hai thao tác khác nhau trên cùng một phiếu

Giả sử nhân viên có phiếu `DOC-201` ở server revision 7:

```text
OP-A: UPDATE quantity=12, expectedRevision=7
OP-B: UPDATE quantity=15, expectedRevision=8
```

`OP-A` và `OP-B` là **hai ý định khác nhau**, mỗi ý định có key riêng. Nếu B tới trước A, server current revision vẫn là 7 nên B không được tự ghi đè bằng một request vô điều kiện. Cần:

- **Dependency/sequence:** B chờ A được ACK trước khi gửi, trừ khi domain có cơ chế merge khác.
- **Precondition:** server kiểm `expectedRevision` hoặc `If-Match` trước khi update.
- **Idempotency:** nếu OP-A bị retry, server không tăng revision hoặc áp thay đổi lần nữa.

```mermaid
flowchart TD
    A["OP-A update rev 7 -> 8"] --> B["ACK A: rev 8"]
    B --> C["OP-B update rev 8 -> 9"]
    C --> D["ACK B: rev 9"]
    E["OP-C của DOC-202"] --> F["Có thể chạy song song nếu đủ slot"]
```

Idempotency ngăn **cùng một operation** lặp tác dụng; optimistic concurrency ngăn **hai operation khác nhau** gây lost update. Hai vấn đề tách biệt.

### 13.2. ACK cũ đến sau thay đổi mới

```text
T0: Local DOC-201 revision 8, OP-A pending.
T1: User sửa tiếp quantity -> localRevision 9, OP-B pending.
T2: Server ACK OP-A, serverRevision 8.
T3: Nếu app đặt document.synced=true cho mọi thay đổi -> SAI.
```

Ứng dụng chỉ được đánh dấu **OP-A đã ACK**; phiếu còn OP-B pending nên UI vẫn cần hiển thị **“Có thay đổi chưa đồng bộ”**. Không dùng thứ tự HTTP callbacks làm bằng chứng revision nào mới nhất; phải so operation ID, revision/sequence và source of truth.

### 13.3. Nếu hai thiết bị sửa cùng phiếu

Thiết bị A và B có thể gửi `OP-A1`/`OP-B1` với key khác nhau, cùng expectedRevision=7. Cả hai key đều **hợp lệ** xét theo idempotency, nhưng chỉ một thay đổi có thể được chấp nhận theo policy revision server. Request còn lại nhận conflict, yêu cầu:

- Fetch phiên bản hiện tại và so diff.
- Merge những trường độc lập nếu domain cho phép.
- Yêu cầu người dùng chọn hoặc tạo lệnh sửa đổi mới với revision phù hợp.
- Giữ bản nháp local trong trạng thái cần xử lý cho tới khi có kết luận.

Không retry vô hạn `409/412` với cùng expectedRevision đã bị conflict; đó không còn là lỗi mạng tạm thời.

### 13.4. Dependency không nhất thiết là một chuỗi duy nhất

Ảnh đính kèm có thể upload song song nếu backend hỗ trợ, còn lệnh `FINALIZE` phụ thuộc tất cả ảnh:

```mermaid
flowchart LR
    A["CREATE DOCUMENT OP-1"] --> B["UPLOAD PHOTO OP-2"]
    A --> C["UPLOAD PHOTO OP-3"]
    A --> D["UPLOAD PHOTO OP-4"]
    B --> E["FINALIZE OP-5"]
    C --> E
    D --> E
```

Mỗi upload có **operation ID riêng**, cùng file asset ID ổn định nếu API hỗ trợ; worker giới hạn độ song song để tránh quá tải CPU/network. Không gửi FINALIZE khi một ảnh chưa được ACK, trừ khi nghiệp vụ chấp nhận hoàn tất một phần.

## 14. Retry/backoff: thử lại đúng việc và đúng thời điểm

### 14.1. Bảng phân loại kết quả

| Tình huống | Có thể retry tự động? | Điều cần giữ |
| --- | --- | --- |
| Offline/DNS/connection reset | Có, nếu chưa có kết luận nghiệp vụ, với backoff và idempotency. | Operation ID, payload snapshot, account scope. |
| Timeout sau POST | Có thể **đối soát hoặc retry idempotent**. | Không tự tạo key mới, không báo chắc “server chưa lưu”. |
| HTTP 500/502/503/504 | Có điều kiện theo backend contract; với write cần dedup. | Operation identity; phân biệt permanent vs transient. |
| HTTP 429 | Theo giới hạn/thông tin `Retry-After`. | Lịch retry, không tạo request storm. |
| HTTP 401 | Thử refresh/reauth theo policy, không retry vô hạn. | Không đổi owner của operation. |
| HTTP 403 | Thường cần quyền lại hoặc người dùng xử lý. | Giữ draft; không gửi dưới account khác. |
| HTTP 409/412 | Conflict/version mismatch. | Reconcile, không chỉ tăng delay rồi resend. |
| HTTP 422 | Payload không đáp ứng validation. | Sửa dữ liệu và tạo **operation mới** nếu contract yêu cầu. |
| Parse response lỗi sau 2xx | Outcome có thể không rõ nếu client không đọc được receipt. | Đối soát operation; không coi là thành công chắc chắn. |
| User bấm “Thử lại” | Có, nếu chính operation chưa terminal và được phép. | **Cùng operation ID**. |

Mã lỗi chỉ là gợi ý. **API contract** có thể có semantics khác; không thiết kế retry dựa vào status đơn thuần mà không đọc error code và tình trạng nghiệp vụ.

### 14.2. Exponential backoff có jitter

Một chính sách minh họa:

\[
d_n = \min(d_{\max}, d_0 \cdot 2^{n-1}), \qquad
\text{actualDelay}_n \sim U(0, d_n)
\]

Với `d0 = 2 giây`, `dmax = 60 giây`:

| Lần retry n | Mức trần d_n | Delay thực tế nếu dùng full jitter |
| --- | --- | --- |
| 1 | 2 giây | 0–2 giây |
| 2 | 4 giây | 0–4 giây |
| 3 | 8 giây | 0–8 giây |
| 4 | 16 giây | 0–16 giây |
| 5 | 32 giây | 0–32 giây |
| 6 trở đi | Tối đa 60 giây | 0–60 giây |

Đây là số học của **một policy giả định**, không phải lựa chọn tối ưu cho mọi sản phẩm. Với tải lớn, có thể dùng equal jitter hoặc giới hạn delay tối thiểu; luôn tính mức retry theo SLA, pin, network data và điều kiện OS. Khi backend đưa `Retry-After`, policy phải tôn trọng mốc khả dụng theo hợp đồng và tránh “retry sớm hơn vì random jitter”.

### 14.3. Thời gian thực thi không thuộc quyền ứng dụng

WorkManager trên Android và BGTaskScheduler/background URLSession trên iOS có thể chạy **muộn hơn** `nextRetryAt`, hoặc không chạy khi các điều kiện chưa phù hợp. Store vẫn phải giữ operation và deadline; một cron/timer phía app không thể cưỡng ép OS luôn chạy đúng giờ khi ứng dụng bị đình chỉ.

### 14.4. Retry budget và tình trạng cần hỗ trợ

Một outbox entry chờ 40 ngày, retry 1.000 lần và chiếm pin là một lỗi vận hành. Cần:

- Số lần thử và retry age tối đa cho từng loại thao tác.
- Phân biệt transient, permanent, reauthentication và conflict.
- UI có trạng thái **“Chưa thể đồng bộ; dữ liệu vẫn được lưu trên thiết bị”**.
- Đường để người dùng thử lại hoặc liên hệ hỗ trợ mà **không xóa bản nháp**.
- Metrics backlog/oldest pending age để đội vận hành phát hiện vấn đề.

Nếu sau nhiều lần vẫn không biết server đã commit hay chưa, app nên hiển thị **cần đối soát** thay vì cho người dùng tạo thao tác mới một cách mù quáng.

## 15. Upload tệp: thao tác nào được tính là trùng?

### 15.1. Upload ảnh khác với tạo phiếu

Khi gửi ảnh hiện trường, có thể có:

1. Tạo phiếu với `OP-CREATE`.
2. Upload ảnh X với `OP-PHOTO-X`, ảnh Y với `OP-PHOTO-Y`.
3. Finalize phiếu với `OP-FINALIZE`.

Không dùng một key chung cho toàn bộ các request HTTP nếu API xem chúng là **những operation riêng**. Mỗi ảnh có thể có **asset ID/content hash** để phát hiện retry chunk/file, nhưng hash nội dung **không tự xác định một giao dịch ảnh mới hay cũ**: hai lần tải cùng ảnh vào hai phiếu khác nhau có thể hợp lệ.

### 15.2. File phải tồn tại sau khi app bị kill

Để gửi lại ảnh an toàn:

- Lưu file trong thư mục app phù hợp với Data Protection/quyền truy cập và chính sách backup.
- Outbox tham chiếu **file ID/relative path** và checksum nếu cần, không giữ chỉ `UIImage`/`Bitmap` ở RAM.
- Kiểm file còn tồn tại và dung lượng/format trước khi retry; nếu không, chuyển `NEEDS_CORRECTION`.
- Không xóa ảnh sau một HTTP timeout: server có thể đã nhận, nhưng app cần đối soát.
- Chỉ cleanup khi operation đã ACK theo contract hoặc người dùng hủy hợp lệ và retention policy cho phép.

### 15.3. Tính nguyên tử giữa DB và filesystem

**DB transaction không bao trùm file system.** Một mẫu an toàn hơn:

```text
Staging image:
  write temp file -> fsync/validate theo yêu cầu -> rename trong cùng filesystem
  DB transaction: document metadata + file pointer + outbox operation
  COMMIT

Crash windows:
  file đã có, DB chưa commit -> orphan file; garbage collect an toàn
  DB commit nhưng file bị mất -> NEEDS_CORRECTION + recovery UI
  server nhận file, ACK mất -> retry cùng upload operation identity
```

Chi tiết fsync/rename, protection/backup và file coordinators tùy Android/iOS, không mặc định đổi tên file là transaction với database. Định nghĩa checkpoint và cleanup theo **reference count, operation state, tuổi file và lease của worker**; không xóa file đang được một upload hợp lệ sử dụng.

### 15.4. Multipart/chunk uploads

Với file lớn, server có thể hỗ trợ resumable upload theo `uploadSessionId`, `chunkIndex` và `checksum`. Khi đó, **dedup từng chunk** và **finalize toàn file** là hai cấp operation khác nhau. Server phải kiểm:

- Session gắn đúng account/resource.
- Chunk index/offset/checksum, không ghi hai lần hoặc lệch vị trí.
- Tổng số bytes và content hash cuối cùng.
- Finalize chỉ một lần cho cùng upload operation.
- Cleanup khi session hết hạn và retry từ offset được xác nhận.

Không giả định background upload là một HTTP POST duy nhất hoặc có thể khởi chạy lại với UUID mới mà không tạo thêm file/asset.

## 16. Bảo mật: operation ID không phải giấy phép

### 16.1. Server phải xác thực lại mỗi attempt

Một idempotency key có thể bị lộ qua log hoặc được đoán trong thiết kế kém. Nó **không phải bearer token**. Mỗi request, kể cả replay, cần đi qua authentication/authorization và tenant scoping phù hợp, trước khi lộ response cũ hoặc ghi dữ liệu.

Nếu tài khoản A gửi `OP-201`, tài khoản B biết key đó **không được xem kết quả A**. B có thể dùng cùng chuỗi key ở scope B theo contract mà không tạo collision tenant, hoặc bị từ chối nếu backend dùng global keys. Quy tắc này phải được backend quy định rõ và test.

### 16.2. Refresh token khác retry operation

Khi access token hết hạn trong lúc sync:

1. Operation outbox vẫn giữ `OP-201`, payload và tenant.
2. Auth manager kiểm phiên, refresh token theo **single-flight** nếu được phép.
3. Worker chỉ gửi request khi credential phù hợp **đúng account/tenant**.
4. Nếu người dùng đã logout/đổi tài khoản, worker **không** âm thầm dùng token mới của B để gửi thao tác A.
5. Nếu cần reauthentication, operation chuyển trạng thái chờ và bản nháp vẫn được giữ theo policy.

Không lưu access token vào payload để “retry giống hệt”. **Giống hệt về ý định nghiệp vụ** không yêu cầu dùng một token đã hết hạn; chỉ cần key, payload nghiệp vụ và authorization scope nhất quán.

### 16.3. Dữ liệu nào có thể ghi log?

| Có thể (sau khi đánh giá privacy) | Không nên |
| --- | --- |
| Operation ID đã được kiểm soát truy cập, attempt ID, loại operation. | Raw access/refresh token, cookie, private key. |
| Latency, HTTP status, attempt count, retryAt, ID hash/anonymized khi cần. | Toàn bộ nội dung phiếu, ảnh chụp, thông tin cá nhân, payload text nhạy cảm. |
| Correlation/tracing ID, server receipt reference an toàn. | Header Authorization và response body chứa thông tin khách hàng. |
| Độ tuổi của pending queue, loại conflict. | Địa chỉ chính xác, dữ liệu vị trí/biometric không cần thiết. |

Ngay cả operation ID cũng có thể được xem là dữ liệu có thể liên kết với một giao dịch; chỉ log trong phạm vi, retention và quyền truy cập phù hợp. Tránh chèn operation ID vào public analytics events nếu không cần.

### 16.4. Giới hạn phía server

Server nên áp dụng:

- Giới hạn kích thước key và request body; từ chối key trống/sai định dạng theo contract.
- TTL/retention hợp lý và cleanup ledger an toàn.
- Rate limiting theo account/tenant, không chỉ theo idempotency key.
- Kiểm fingerprint/payload consistency và uniqueness/business constraints.
- Audit trace đủ tìm được nghiệp vụ khi client không nhận ACK.
- Không trả replay outcome cho requester không có quyền hiện hành đọc nó.

Idempotency cần bảo vệ cả **tính toàn vẹn dữ liệu** và **tính riêng tư của kết quả**.

## 17. Đổi tài khoản, đa cửa sổ và lifecycle

### 17.1. Một iPad có hai scene, một Android có hai điểm kích hoạt

Ví dụ scene A và B cùng hiển thị `DOC-201`; A bấm Lưu, B bấm Đồng bộ, đồng thời BGTaskScheduler/WorkManager được phép chạy. Nếu cả ba chỗ đều `SELECT PENDING` rồi gửi mà không claim atomic, sẽ có **nhiều HTTP attempts cho cùng operation**.

Thiết kế:

- Scene chỉ gửi **ý định** tới use case/repository; UI không sở hữu outbox.
- Sync scheduler dùng **claim transaction** vào outbox chung, không mỗi ViewModel một queue.
- Server idempotency vẫn bảo vệ khi các attempt chồng lên nhau do lease hết hạn.
- Các callback response ghi về repository nếu operation/attempt còn phù hợp; không cập nhật trực tiếp một view đã đóng.

### 17.2. Logout và session generation

```text
T0: account A; OP-A đang IN_FLIGHT với attempt token T1.
T1: user logout A, login B; auth session epoch tăng.
T2: HTTP response của OP-A tới muộn.

Không hợp lệ:
  dùng response A để mark document của B đã SYNCED
  dùng token B để retry operation A mà không có quyền phù hợp

Hợp lệ:
  storage tách tenant/account; callback được kiểm scope
  lưu ACK của A nếu policy/storage authority cho phép, không rò sang B
  hoặc trì hoãn đối soát A theo chính sách bảo mật/logout
```

**Không có một chính sách xóa dữ liệu duy nhất cho mọi app.** Một ứng dụng quản lý thiết bị doanh nghiệp có thể xóa dữ liệu local khi logout; một ứng dụng có bản nháp chưa gửi có thể cần thông báo rõ trước khi xóa. Nhưng **không bao giờ gộp outbox của hai tài khoản chỉ vì cùng một thiết bị**.

### 17.3. Khi app bị hệ điều hành chấm dứt

Những thứ **không được phụ thuộc RAM**:

- `operationId`, payload snapshot và operation state.
- File attachment đã được chấp nhận là lưu trên thiết bị.
- Retry time, dependency, server revision và account scope.
- Trạng thái không chắc chắn sau timeout nếu chưa có ACK.

Những thứ có thể tạo lại sau restart:

- `Task`/`Job` hoặc worker runtime.
- Connection, HTTP client, attempt token mới, claim lease mới.
- UI local loading/progress và observers.

Một process death không phải sự kiện “xóa hàng chờ”; bộ sync đọc DB và tiếp tục **cùng operation**, có thể với attempt mới.

### 17.4. Thu hồi quyền khi offline

Nếu admin thu hồi quyền kho trong lúc nhân viên offline, thao tác đã lưu local vẫn có identity ổn định nhưng **server có quyền từ chối nó khi reconnect**. Idempotency không cho phép bypass authorization và không biến một thao tác bị từ chối thành thao tác đã được chấp nhận. Chuyển `NEEDS_CORRECTION/REAUTH_REQUIRED` theo hợp đồng; không tự tạo ID mới và gửi lại vô hạn.

## 18. Quan sát, chẩn đoán và vận hành hàng đợi

### 18.1. Timeline chẩn đoán cần những ID nào?

```text
2026-...  UI  draft DOC-201         intent accepted, OP-201
2026-...  DB  OP-201                local commit PENDING
2026-...  SYNC OP-201 try-A         claim lease to T1
2026-...  HTTP OP-201 try-A        POST dispatched
2026-...  SERVER OP-201            business COMMIT success
2026-...  HTTP OP-201 try-A        response lost / timeout
2026-...  DB  OP-201                RETRY_WAIT, outcome unknown
2026-...  SYNC OP-201 try-B         retry same ID
2026-...  SERVER OP-201            replay recognized
2026-...  DB  OP-201                ACKED with matching receipt
```

Các mốc chỉ là ví dụ timeline, không phải audit log có dữ liệu người thật. Trong production, clock client/server có thể lệch; dùng monotonic clock cho latency và server-generated timestamps/correlation IDs theo contract để điều tra.

### 18.2. Metrics nên theo dõi

| Chỉ số | Ý nghĩa |
| --- | --- |
| `pendingCount` và `oldestPendingAge` | Lượng việc tồn đọng, có phiếu chờ quá lâu không? |
| `retryAttemptRate` và `retrySuccessRate` | Mạng hay backend có vấn đề? |
| `serverDuplicateSuppressionCount` | Đã ngăn bao nhiêu attempt lặp? |
| `keyPayloadConflictCount` | Client có tái dùng key cho payload mới không? |
| `unknownOutcomeCount` | Có nhiều lần client không nhận ACK? |
| `leaseReclaimCount` | Worker crash/timeout hoặc claim policy có vấn đề? |
| `authBlockedCount` | Bao nhiêu operation chờ đăng nhập lại/quyền? |
| `conflictByRevisionCount` | Có lost-update contention cần UX giải quyết? |
| `attachmentOrphanCount` | Storage/file crash recovery có hiệu quả? |
| `endToEndSyncLatency` | Từ local commit tới server ACK lâu bao nhiêu? |

Không tối ưu chỉ để `pendingCount=0` bằng cách xóa operation lỗi. Chỉ số quan trọng là **tính đúng và khả năng phục hồi**; queue rỗng giả tạo có thể che giấu mất dữ liệu.

### 18.3. Những câu hỏi khi phát hiện hai phiếu trùng

1. Hai phiếu có **cùng operation ID** hay khác ID?
2. Có cùng account/tenant, resource ID và payload fingerprint không?
3. Client đã tạo ID ở UI mỗi lần bấm hay ở retry worker?
4. Server ledger/unique constraint có được ghi **atomic với business commit** không?
5. Có hai backend replicas xử lý đồng thời mà không dùng shared transactional authority không?
6. Ledger có hết TTL trước khi thiết bị offline trở lại không?
7. Tác dụng lặp xảy ra ở **database chính**, event consumer hay một hệ thống bên ngoài?
8. Có dữ liệu từ hai tài khoản bị ghép nhầm không?

Phân loại đúng nguồn duplicate quyết định cách sửa. Nếu hai thao tác độc lập có key khác nhau nhưng payload giống hệt, không thể luôn kết luận đó là lỗi; cần xác định **ý định người dùng** và business uniqueness.

## 19. Kiểm thử deterministic: cố tình gây trùng và mất ACK

### 19.1. Tại sao không nên chỉ test “POST thành công 201”?

Một bài test thành công đơn lẻ không chứng minh idempotency. Cần chủ động tái hiện:

- Hai POST **cùng key** tới gần như đồng thời.
- Một POST **đã commit** nhưng response bị drop.
- Worker bị chấm dứt **sau khi network đã gửi** nhưng trước khi local lưu ACK.
- Lần retry sau restart lấy operation ID từ DB, **không tạo lại**.
- Cùng key nhưng payload khác phải bị từ chối.
- Một request của tenant khác không được đọc kết quả đã lưu của tenant trước.
- Server trả ACK của operation cũ sau khi user sửa local document tiếp.
- Một lệnh phụ thuộc chưa được gửi khi lệnh cha chưa ACK.

**Không dựa vào `Thread.sleep` hoặc `Task.sleep` ngẫu nhiên** để hy vọng race xảy ra. Dùng fake backend có barrier/deferred, injected clock hoặc test dispatcher để điều khiển thứ tự sự kiện.

### 19.2. Kotlin: fake backend đã commit nhưng cố tình mất ACK

Ví dụ đơn giản kiểm một business effect cho một key; code dùng mutex vì fake có thể bị gọi đồng thời:

```kotlin
import java.io.IOException
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class FakeIdempotentBackend {
    private val guard = Mutex()
    private val receipts = mutableMapOf<Pair<String, String>, String>()
    private var requests = 0
    var effects = 0
        private set

    suspend fun create(
        tenantId: String,
        operationId: String
    ): String {
        val (documentId, dropResponse) = guard.withLock {
            requests += 1
            val scope = tenantId to operationId
            val id = receipts.getOrPut(scope) {
                effects += 1
                "DOC-$effects"
            }
            id to (requests == 1)
        }

        if (dropResponse) {
            // Giả lập commit đã xảy ra, ACK mất trên mạng.
            throw IOException("Simulated lost ACK after server commit")
        }
        return documentId
    }
}
```

Kịch bản unit test:

```kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class IdempotencyTest {
    @Test
    fun sameOperationAfterLostAckCreatesOneDocument() = runTest {
        val server = FakeIdempotentBackend()
        var firstAttemptFailedAtClient = false
        try {
            server.create("TENANT-A", "OP-201")
        } catch (_: IOException) {
            firstAttemptFailedAtClient = true
        }
        assertTrue(firstAttemptFailedAtClient)

        val receipt = server.create("TENANT-A", "OP-201")
        assertEquals("DOC-1", receipt)
        assertEquals(1, server.effects)
    }
}
```

**Giới hạn của fake:** fake này chỉ chứng minh replay cùng `(tenantId, operationId)` không tăng số lần tạo, và cố ý làm mất response lần đầu. Nó **chưa thử fingerprint, authorization, storage transaction, crash/persistence, key TTL hoặc nhiều server instances**. Những bảo đảm đó cần test server thật/test database có unique constraints và mô phỏng crash ở ranh giới commit/ACK.

### 19.3. Kiểm thử hai request đồng thời

Tạo hai request cùng key và **barrier** để chúng cùng vào điểm tranh chấp trên server:

1. Worker A bắt đầu `POST OP-201`, dừng ở barrier trước claim ledger.
2. Worker B bắt đầu cùng `OP-201`, cũng dừng ở barrier.
3. Giải phóng barrier, để hai request tranh chấp unique key.
4. Assert **một business row** được tạo, ledger không có hai completed records cùng scope.
5. Mỗi request nhận outcome phù hợp contract: một được xử lý, một chờ/replay/được báo in-progress.
6. Khởi động một retry khác sau khi commit và xác minh vẫn chỉ một effect.

Nếu test chỉ dùng một `Mutex` trong fake application server, nó chưa thử unique constraint dưới concurrent DB transactions thật. Nên có một **integration test** với chính DB/transaction manager và ít nhất hai request workers/handlers.

### 19.4. Test timeout sau commit khác timeout trước commit

| Trường hợp | Server đã làm gì? | Client phải làm gì? |
| --- | --- | --- |
| Network drop trước khi request tới server | Chưa biết operation. | Retry cùng key, giữ outbox. |
| Server từ chối validation trước commit | Không tạo phiếu theo contract. | Giữ draft, yêu cầu sửa; operation mới sau khi thay payload. |
| Server commit, ACK bị mất | **Đã tạo phiếu**. | Retry/đối soát cùng key, tuyệt đối không tạo ý định mới. |
| Server ACK, client crash trước khi ghi ACK local | **Đã tạo phiếu**. | Sau restart retry/đối soát, ACK local một lần. |
| Server đang xử lý khi client timeout | Chưa có kết luận. | Chờ/poll/retry idempotent theo contract. |

Để thử đúng lỗi sau commit, fake/test server phải **lưu effect trước khi làm rơi response**. Chỉ cho socket disconnect ngay lúc kết nối bắt đầu không kiểm được trường hợp nguy hiểm nhất.

### 19.5. Ma trận kiểm thử tổng hợp

| ID | Tình huống | Kết quả mong đợi | Tầng |
| --- | --- | --- | --- |
| IDE-01 | Một lần bấm Lưu lúc offline. | Draft và một outbox entry được commit với một operation ID. | Repository. |
| IDE-02 | Double tap thuộc cùng một ý định. | Không sinh hai operation ngoài policy; UI không báo lưu hai lần. | UI/use case. |
| IDE-03 | User thực sự tạo hai phiếu giống hệt. | Hai ID khác nhau được chấp nhận nếu nghiệp vụ cho phép. | Domain/backend. |
| IDE-04 | Retry 3 lần do mất mạng. | Cả ba HTTP attempts dùng cùng idempotency key và payload. | HTTP client. |
| IDE-05 | Server commit rồi mất response. | Retry/đối soát nhận kết quả cũ, chỉ một phiếu. | Stateful backend. |
| IDE-06 | Process chết trước local transaction commit. | Không hiển thị nháp đã lưu nửa chừng; có recovery hợp lý. | DB/device. |
| IDE-07 | Process chết sau local commit trước gửi. | Draft+outbox tồn tại khi restart. | DB/device. |
| IDE-08 | Process chết sau HTTP send trước local ACK. | Restart dùng ID cũ; không tạo phiếu mới. | End-to-end. |
| IDE-09 | Hai workers claim cùng operation. | CAS transaction chỉ một owner local tại thời điểm hợp lệ. | DB concurrency. |
| IDE-10 | Lease hết hạn trong lúc HTTP cũ chưa xong. | Worker mới retry cùng key; server không double-effect. | Client/server. |
| IDE-11 | ACK từ attempt cũ đến sau owner mới. | Không ghi đè state qua attemptToken/lease guard. | Repository. |
| IDE-12 | Hai POST cùng key đồng thời trên backend. | Unique constraint/atomic ledger ngăn side effects trùng. | Server integration. |
| IDE-13 | Key cũ + payload khác. | Server từ chối với error code phù hợp contract. | Server contract. |
| IDE-14 | Hai operation ID khác nhau nhưng cùng body. | Không mặc định dedup; business uniqueness xử lý nếu cần. | Domain/backend. |
| IDE-15 | User sửa quantity sau khi operation đã gửi. | Operation mới, không mutate payload/key cũ. | Repository/use case. |
| IDE-16 | HTTP 401, refresh token thành công. | Retry cùng operation ID với token mới đúng account. | Auth/sync. |
| IDE-17 | HTTP 403 sau bị thu hồi quyền. | Không bypass; giữ dữ liệu, chuyển trạng thái cần xử lý. | Auth/server. |
| IDE-18 | HTTP 409/412 vì revision cũ. | Conflict được xử lý; không retry vô hạn với cùng precondition. | Domain/backend. |
| IDE-19 | HTTP 422 field error. | Giữ draft; sửa thành lệnh mới khi đã xác định outcome. | UI/repository. |
| IDE-20 | HTTP 429 và `Retry-After`. | Retry không sớm hơn policy cho phép. | Scheduler. |
| IDE-21 | Response 503/timeout liên tục. | Backoff+jitter có giới hạn, operation không mất. | Scheduler/client. |
| IDE-22 | CREATE chưa ACK nhưng ATTACH đã pending. | ATTACH chưa gửi trước dependency. | Outbox. |
| IDE-23 | Hai phiếu khác nhau cùng chờ upload. | Có thể chạy song song có giới hạn, không khóa toàn cục vô lý. | Sync scheduler. |
| IDE-24 | ACK của phiên bản cũ tới sau thay đổi mới. | Chỉ operation cũ ACK; phiếu vẫn pending phiên bản mới. | Repository/UI. |
| IDE-25 | Server ledger hết TTL khi client offline lâu. | Không hứa dedup cũ; truy vấn trạng thái/unique business ID. | Contract/retention. |
| IDE-26 | Cùng key được gửi từ account khác. | Không rò outcome; auth và tenant scope đúng. | Security. |
| IDE-27 | Logout A/login B khi A đang gửi. | B không dùng payload/token A; callback không rò dữ liệu. | Client/security. |
| IDE-28 | File ảnh staging thành công, DB commit lỗi. | File orphan được phục hồi/cleanup, UI không báo đã lưu. | File+DB. |
| IDE-29 | Upload ảnh đã commit, ACK mất. | Retry cùng upload identity; không tạo asset duplicate ngoài policy. | File/backend. |
| IDE-30 | Backend DB commit rồi crash trước publish event. | Server outbox publish sau restart, consumer idempotent. | Backend integration. |
| IDE-31 | Thử mạng Wi-Fi → di động, app background. | Retry trong giới hạn OS, không tạo ID mới/không báo synced giả. | Device. |
| IDE-32 | VoiceOver/TalkBack với pending/error. | Thông báo trung thực, nút retry/đối soát dễ truy cập. | Accessibility. |
| IDE-33 | API trả 2xx nhưng receipt sai operation ID. | Client không ACK nhầm, có trạng thái đối soát. | Client contract. |
| IDE-34 | Bản Release và dữ liệu tenant nhạy cảm. | Log không lộ token/payload; storage protection, idempotency đúng. | Release/security. |

### 19.6. Tái lập thứ tự bằng fake scheduler

Một bộ test chất lượng không phụ thuộc delay may rủi:

```text
Given OP-CREATE trong outbox:
  Gate A: backend bắt đầu xử lý request.
  Gate B: backend đã commit transaction nhưng chưa trả ACK.
  Gate C: client worker đã timeout.
  Gate D: local outbox được khởi động lại từ DB.

When:
  Mở Gate A, Gate B -> cho backend commit.
  Mô phỏng mất response trước ACK.
  Restart worker, retry cùng key.

Then:
  Backend có một business effect và một completed ledger entry.
  Client cuối cùng có đúng một ACK cho OP-CREATE.
  Payload và operation ID không thay đổi qua lần restart.
```

Kotlin có thể dùng `CompletableDeferred` và `kotlinx-coroutines-test`; Swift có thể dùng actor/checked continuations hoặc test fake transport. **Phải cleanup continuation/gate khi test fail hoặc cancellation** để không treo CI. Với HTTP transport thực cần một số integration tests có socket và thời gian thật; tách chúng khỏi unit tests.

## 20. Tình huống tích hợp: hai chỉnh sửa, một phản hồi bị mất

### 20.1. Dữ kiện giả định

Ứng dụng kiểm kê chạy Android Compose và iOS SwiftUI. Một nhân viên tạo phiếu `DOC-401` thuộc tenant `ACME-A` tại kho `WH-02` khi không có mạng.

- Nháp ban đầu có `quantity=12`.
- Lần bấm **Tạo phiếu** chấp nhận ý định `OP-C401`, lưu snapshot quantity=12.
- Một lần đồng bộ đầu tiên gửi `OP-C401`; server **commit phiếu DOC-401, revision=1**, nhưng ACK bị mất.
- Trong khi chưa có ACK, người dùng sửa quantity thành **15**. App tạo ý định mới `OP-U401`, phụ thuộc `OP-C401`; snapshot của OP-C401 **không đổi**.
- Khi kết nối trở lại, client retry `OP-C401`; server replay receipt revision 1.
- Sau khi CREATE được xác nhận, client gửi `OP-U401` với precondition `expectedRevision=1`; server chấp nhận UPDATE và trả revision 2.
- Nếu người dùng lại sửa quantity thành **18** khi OP-U401 đang bay, đó là một operation mới; ACK revision 2 không được đánh dấu bản mới đã synced.
- Backend giữ idempotency records **30 ngày**, còn sản phẩm có thể offline **tối đa 14 ngày** theo chính sách giả định; cần kiểm ảnh hưởng của hai khoảng này trong yêu cầu lưu trữ thực.

Đây là **bộ dữ kiện bài học**, không phải giới hạn mặc định của một API. Trong sản phẩm thật, thời hạn offline/retry phải được xác nhận bằng nhu cầu, chính sách backup và retention server.

### 20.2. Timeline kỳ vọng

```mermaid
sequenceDiagram
    participant U as Nhân viên
    participant C as Client + Local Outbox
    participant S as Backend
    U->>C: Tạo DOC-401 quantity 12
    C->>C: Commit local OP-C401 PENDING
    C->>S: POST CREATE OP-C401
    S->>S: Commit DOC-401 rev 1 + ledger OP-C401
    S--xC: ACK bị mất
    U->>C: Sửa quantity thành 15
    C->>C: Commit OP-U401 dependsOn OP-C401
    C->>S: Retry POST CREATE cùng OP-C401
    S-->>C: Replay receipt rev 1
    C->>C: ACK OP-C401, mở dependency
    C->>S: UPDATE OP-U401, expectedRevision 1
    S->>S: Commit revision 2 + ledger OP-U401
    S-->>C: ACK OP-U401 rev 2
    C-->>U: Đồng bộ tới revision 2
```

Không được gửi lệnh UPDATE trước CREATE chỉ vì mạng nhanh, không mutate snapshot create từ 12 thành 15 khi retry, và không tạo `OP-C402` để "gửi lại" CREATE. Mỗi operation có identity riêng; thứ tự được điều phối qua dependency và precondition.

### 20.3. Phân tích những lỗi thiết kế

| Bug giả định | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Server có hai bản DOC-401 giống nhau. | Client tạo operation ID mới sau timeout, backend thiếu unique business ID. | Giữ OP-C401, server ledger transaction + unique constraint resource ID. |
| Response retry bị báo "phiếu đã tồn tại" như lỗi vô hạn. | Server không phân biệt replay same operation với duplicate business ID khác operation. | Contract replay/lookup rõ, request fingerprint và result reference. |
| Server nhận CREATE quantity=15 ở lần retry. | Worker đọc payload từ bản nháp mới, không từ snapshot OP-C401. | Outbox payload immutable, OP-U401 riêng. |
| OP-U401 bị 404 vì CREATE chưa hoàn tất ở server. | Dispatcher bỏ qua dependency. | Gửi UPDATE sau CREATE ACK và precondition hợp lệ. |
| Client báo toàn phiếu synced ở revision 2 dù đã sửa thành 18. | ACK chỉ được gắn operation, không gắn local revision. | Hiển thị pending revision 3/op mới cho đến server ACK. |
| Worker trên iPad đóng scene rồi không retry. | Outbox bị giữ trong UI/scene state. | Repository/DB owner độc lập view; background scheduling. |
| App login tenant khác rồi gửi lại OP-C401. | Không scope operation theo tài khoản/tenant. | Auth manager + tenant-partitioned outbox, không gửi dưới token sai. |
| Ảnh staging bị xóa khi timeout. | Cleanup dựa vào network exception thay vì trạng thái operation. | Giữ file tới ACK/retention policy, đối soát khi missing. |

### 20.4. Tiêu chí nghiệm thu

| Mã | Tiêu chí | Phép thử |
| --- | --- | --- |
| OFF-01 | CREATE có operation ID ổn định sau restart. | Lưu offline, kill process, đọc lại outbox. |
| OFF-02 | Mất ACK sau commit không tạo phiếu thứ hai. | Fake server commit-drop-response, retry cùng OP-C401. |
| OFF-03 | UPDATE không chạy trước CREATE ACK. | Chặn receipt CREATE, kiểm chưa có UPDATE request. |
| OFF-04 | Payload CREATE không đổi qua các lần retry. | Sửa local quantity 12→15, so request bodies theo operation ID. |
| OFF-05 | ACK rev 1 và rev 2 chỉ cập nhật đúng state. | Kiểm cuối cùng rev 2 và operation mới còn pending nếu có. |
| OFF-06 | Server reject key reused with changed payload. | Gửi OP-C401 với body khác, assert conflict contract. |
| OFF-07 | Backend enforce authorization và version. | 403 khi thu hồi quyền, 409/412 khi revision stale. |
| OFF-08 | UI phân biệt local saved và server synced. | Offline/timeout/ACK, kiểm text và accessibility. |
| OFF-09 | Retry tuân backoff/Retry-After. | Inject fake clock, kiểm nextRetryAt. |
| OFF-10 | Có phương án retention dài ngày. | Thử retry sau 14 ngày; contract 30 ngày vẫn bảo vệ. |
| OFF-11 | Không leak token/payload vào log. | Kiểm tracing/logging ở Debug và Release. |
| OFF-12 | Android/iOS nền và nhiều scene không làm mất outbox. | Device test WorkManager/BGTaskScheduler/URLSession phù hợp. |

## 21. Bài tập thực hành

**Đề bài:** Thiết kế tính năng giao hàng offline cho ứng dụng Android/iOS có REST API. Nhân viên có thể tạo biên bản, thêm ảnh rồi xác nhận giao hàng. Server dùng transaction database, supports operation-key idempotency trong **21 ngày**, còn thiết bị theo chính sách có thể offline **7 ngày**. Dữ liệu là tình huống giả định; không cộng với thời hạn retention ở mục 20.

Các yêu cầu:

- Mỗi lần **Tạo biên bản** là một ý định tạo mới với `operationId`.
- Một lần bấm lại **Thử đồng bộ** phải retry đúng operation cũ.
- Thứ tự: CREATE biên bản → UPLOAD 3 ảnh (độc lập, tối đa 2 ảnh đồng thời) → COMPLETE.
- Một lần retry của POST có thể diễn ra **sau server commit nhưng trước client nhận response**.
- Server bắt buộc kiểm tenant, quyền của tài khoản, expected revision và idempotency.
- App có thể bị kill giữa local transaction, giữa upload hoặc trước khi ghi ACK.
- Người dùng có thể chuyển tài khoản giữa hai lần đồng bộ.

### 21.1. Nhiệm vụ

1. Vẽ sơ đồ **operation ID, attempt ID, resource ID, request trace ID** cho một CREATE có ba lần gửi; xác định ID nào giữ nguyên.
2. Thiết kế schema outbox với key, tenant, immutable payload, kind, dependency, revision, lease/attempt, retryAt và trạng thái.
3. Viết pseudocode **một transaction** ghi biên bản local + outbox; cho biết phải làm gì khi insert operation ID trùng.
4. Thiết kế worker Android dùng Room + WorkManager và iOS dùng Repository + BGTaskScheduler/background URLSession; cho biết phần nào không thể bảo đảm chạy ngay.
5. Mô tả backend ledger với unique constraint và transaction để hai POST cùng key **không tạo hai biên bản**.
6. Dùng fake backend cho **commit nhưng mất ACK**, sau đó retry cùng key. Viết assertion cả số phiếu server lẫn state operation client.
7. Định nghĩa bước upload ba ảnh và dependency của COMPLETE; xác minh tối đa 2 ảnh đang upload và không gửi COMPLETE sớm.
8. Viết bảng retry policy cho timeout, 401, 403, 409/412, 422, 429 và 503. Trường hợp nào yêu cầu user sửa/thao tác mới?
9. Mô phỏng account A logout/login account B trong lúc POST A đang chạy; nêu cách tránh rò dữ liệu hoặc dùng token sai.
10. Phân tích khi **server xóa idempotency record sớm hơn thời gian thiết bị offline**: cần đổi retention hay bổ sung unique business ID/reconciliation gì?
11. Lập ít nhất 15 test cases, gồm crash windows, stale ACK, key reused with different payload, two concurrent retries, lost attachment và backend downstream duplicate event.
12. Thiết kế ba thông báo người dùng khác nhau cho **đã lưu cục bộ**, **kết quả server chưa xác minh** và **đã được server ACK**, có hỗ trợ TalkBack/VoiceOver.

### 21.2. Gợi ý tự đối chiếu

- **Same intent → same operation ID**, mỗi attempt mới có thể có attempt ID mới.
- **New intent → new operation ID**; không dedup hai biên bản độc lập chỉ vì cùng payload.
- Outbox phải ghi cùng data local trong transaction và sống qua process death.
- Với file ngoài DB, cần staging, crash recovery và không cleanup khi timeout chưa có kết luận.
- Một local mutex/unique work không bảo đảm chống trùng nếu backend không kiểm key transactionally.
- Timeout sau commit cần **replay/lookup cùng operation identity**, không tạo key khác.
- Nếu cùng key nhưng payload khác, backend cần từ chối và client phải điều tra state/payload.
- CREATE ACK trước các upload, COMPLETE đợi cả ba; upload có thể chạy song song giới hạn 2.
- 401/403/409/422 cần xử lý theo auth/permission/business policy, không retry như timeout.
- Tính đúng của offline-first là **không mất dữ liệu, không tạo trùng, không báo synced giả**, dù network và OS thay đổi.

## 22. Checklist trước khi phát hành

- [ ] Đã phân biệt operation ID, attempt ID, resource ID, tracing ID và tenant/session identity.
- [ ] ID thao tác được tạo một lần ở use case khi user xác nhận ý định, trước local transaction và network.
- [ ] Retry qua timeout, refresh token, worker restart và process death **giữ nguyên ID** và snapshot nghiệp vụ.
- [ ] Hai ý định hợp lệ có cùng nội dung không bị dedup sai chỉ bằng content hash.
- [ ] Nếu payload đổi sau submit, có operation mới và dependency/revision thích hợp.
- [ ] Outbox lưu operation, immutable payload, schema version, account/tenant, attempt count, retryAt và state.
- [ ] Lưu draft + outbox qua một transaction local; khi lỗi không báo đã lưu.
- [ ] File ảnh có lưu bền/staging, cleanup và crash recovery, không phụ thuộc UIImage/Bitmap trong RAM.
- [ ] WorkManager/BGTaskScheduler/background URLSession chỉ điều phối; không giả định OS chạy đúng thời điểm.
- [ ] Local dispatcher có claim/lease/attemptToken và update ACK có điều kiện, không giữ DB lock qua HTTP.
- [ ] Mọi retry từ Android/iOS gọi đúng API và gửi cùng idempotency key theo contract server.
- [ ] Backend có uniqueness/scope cho key theo tenant/account/operation type và kiểm fingerprint.
- [ ] Backend idempotency ledger được cập nhật atomic với business effect hoặc có cơ chế đảm bảo tương đương đã review.
- [ ] Concurrent POST cùng key chỉ tạo đúng một tác dụng nghiệp vụ.
- [ ] Key đã commit được replay/đối soát theo hợp đồng, không chạy side effect thêm lần.
- [ ] Key reuse với payload khác bị phát hiện và từ chối, không lấy kết quả cũ che một lỗi client.
- [ ] Ledger retention và offline retry horizon đã được thống nhất; có giải pháp khi key hết hạn.
- [ ] Business resource ID/unique constraint vẫn được kiểm độc lập với idempotency key.
- [ ] Revision/If-Match và dependency bảo vệ nhiều thao tác **khác nhau** trên cùng aggregate.
- [ ] ACK cũ chỉ hoàn thành operation tương ứng, không đánh dấu local version mới hơn là synced.
- [ ] Timeout/cancellation được coi là outcome có thể unknown, không tự rollback một server commit.
- [ ] 401/403, 409/412, 422, 429 và 5xx có chính sách retry/reauth/conflict riêng.
- [ ] Retry dùng exponential backoff/jitter, có giới hạn và tôn trọng Retry-After theo API.
- [ ] Không giữ bearer token/refresh token trong outbox payload hoặc log.
- [ ] Key không cho phép truy cập kết quả của tenant khác; server xác thực/ủy quyền cả replay.
- [ ] Logout/account switch invalidates stale callbacks và ngăn gửi lệnh của A bằng token B.
- [ ] Server outbox/downstream consumers cũng có bảo vệ duplicate nếu side effects vượt một DB.
- [ ] UI có trạng thái “đã lưu trên thiết bị”, “đang/đợi đồng bộ”, “chưa xác minh kết quả” và “đã server ACK” rõ ràng.
- [ ] Tất cả trạng thái và nút retry/recovery dùng được với TalkBack/VoiceOver, không chỉ màu hoặc spinner.
- [ ] Có unit tests deterministic cho lost ACK, double tap, concurrent claims, stale receipt và thay đổi payload.
- [ ] Có integration test với DB unique constraint/transaction thật, không chỉ mutex trong fake.
- [ ] Có device test offline, process death, background, network switch, account change và bản Release.
- [ ] Metrics theo dõi duplicate suppression, pending age, retry budget, auth/conflict/error, không che lỗi bằng cách xóa queue.

**Ghi nhớ:** **Định danh thao tác** trả lời “đây có còn là cùng một ý định hay không?”; **outbox bền vững** giữ ý định đó khi app hoặc mạng gián đoạn; **idempotency phía server** đảm bảo retry không tự động tạo side effect mới; **revision và dependency** bảo vệ thứ tự và nội dung nghiệp vụ. Để ứng dụng Android/iOS hoạt động ngoại tuyến đáng tin cậy, cần kết hợp đủ bốn yếu tố và chứng minh bằng test **server commit nhưng client mất ACK**. Đích đến không phải “mỗi HTTP request chỉ chạy đúng một lần”, mà là **một thao tác nghiệp vụ được chấp nhận đúng một lần trong phạm vi bảo đảm đã công bố, có thể đối soát và không làm mất dữ liệu khi phải thử lại**.



