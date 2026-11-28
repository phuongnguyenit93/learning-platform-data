# Lưu kết quả, thời hạn lưu và xử lý cùng khóa nhưng khác nội dung

## 1. Vì sao chỉ nhận một Idempotency-Key là chưa đủ?

Một ứng dụng bán hàng gửi yêu cầu thanh toán 250.000 VND. Ngân hàng hoặc Payment Service đã tạo giao dịch và trừ tiền, nhưng response bị mất do gateway timeout. Client không biết thao tác đã hoàn tất hay chưa.

Nếu client tạo request mới và Payment Service thực hiện lại như một giao dịch độc lập, khách hàng có thể bị thu tiền hai lần. Nếu client giữ **cùng một khóa idempotency** nhưng server không lưu kết quả và không đối chiếu nội dung, khóa ấy cũng không giúp ngăn tác động trùng một cách đáng tin cậy.

Ví dụ request đầu tiên:

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: checkout-order-771-v1
Content-Type: application/json
Accept: application/json

{
  "orderId": "ord_771",
  "amountMinor": 250000,
  "currency": "VND"
}
```

Tại thời điểm nhận request, hệ thống phải trả lời ba câu hỏi quan trọng:

1. **Khóa này đã được dùng cho ý định nào?** Phạm vi gồm tenant, client, thao tác và dữ liệu có liên quan.
2. **Ý định đó đang xử lý, đã thành công hay có kết quả cuối cùng khác?** Server có trạng thái và kết quả để phục hồi không?
3. **Nếu cùng khóa nhưng nội dung đã đổi thì sao?** Phải từ chối xung đột hay cho thực hiện như giao dịch mới?

Bài **“Lưu kết quả, thời hạn lưu và xử lý cùng khóa nhưng khác nội dung”** thuộc chương **Tính lũy đẳng, đồng thời và tính nhất quán** của module `INTEGRATION_API_FUNDAMENTALS`. Module hướng tới thiết kế API như hợp đồng giao tiếp giữa các hệ thống, từ request–response, HTTP, dữ liệu trao đổi và mã lỗi đến bảo mật, độ tin cậy, hiệu năng, phiên bản và khả năng tương thích. Với idempotency, các chi tiết như **phạm vi khóa, so khớp request, lưu kết quả, TTL, race và trạng thái không chắc chắn** là một phần thực sự của hợp đồng tích hợp.

**Kết quả học tập:** Người học có thể thiết kế bảng lưu idempotency record, định nghĩa request fingerprint, chọn thời điểm hết hạn, trả response khi retry, xử lý nhiều request cùng khóa và bảo vệ thao tác nghiệp vụ khỏi thực hiện lặp trong những giới hạn đã cam kết.

## 2. Phân biệt idempotency, retry và exactly-once

**Idempotent** là đặc tính mà việc thực hiện cùng một thao tác nhiều lần có **cùng tác động dự định** như thực hiện một lần trong phạm vi định nghĩa. Nó không nhất thiết có nghĩa mọi phản hồi, log, thời điểm và network packet đều giống hệt nhau.

**Retry** là hành vi client thử gửi lại request khi gặp lỗi kết nối, timeout, phản hồi retryable hoặc không biết chắc kết quả.

**Exactly-once** thường là cách nói dễ gây nhầm. Một hệ thống phân tán có thể nhận message nhiều lần, ghi log nhiều lần hoặc kết nối lại; điều cần bảo đảm là **một ý định nghiệp vụ không tạo tác động trùng ngoài quy tắc đã định**. Chỉ gửi header `Idempotency-Key` không biến toàn bộ mạng, database và dịch vụ đối tác thành nền tảng “exactly-once”.

| Khái niệm | Ý nghĩa | Điều không được suy ra |
|---|---|---|
| Idempotency của HTTP method | `PUT`, `DELETE` được định nghĩa idempotent theo ngữ nghĩa HTTP | Không có nghĩa response mọi lần phải giống nhau; không đảm bảo mọi side effect ngoài ý định đều biến mất |
| Idempotency cho POST | Server cung cấp hợp đồng chống xử lý trùng cùng một ý định | Không tự có với mọi POST; phải lưu và đối chiếu trạng thái |
| Retry an toàn | Client có thể thử lại trong điều kiện hợp đồng cho phép | Không có nghĩa request trước chắc chắn thất bại |
| Idempotency key | Một định danh cho ý định trong **phạm vi** đã quy định | Không phải token truy cập, ID tài nguyên hay khóa duy nhất toàn cầu |
| Request fingerprint | Dấu vân tay cho những phần dữ liệu có ý nghĩa | Không phải bằng chứng phân quyền hoặc chữ ký người dùng |
| Retention/TTL | Khoảng thời gian server giữ khả năng nhận diện retry | Không có nghĩa giao dịch có hiệu lực hoặc được bảo vệ chống trùng mãi mãi |
| Business uniqueness | Ràng buộc như một payment per order hoặc external transaction ID | Không thể thay hoàn toàn bằng cache kết quả idempotency ngắn hạn |

**Điểm phân biệt:** Nếu hai request dùng hai idempotency key khác nhau nhưng cùng một `orderId`, chúng có thể là hai ý định khác nhau **hoặc** một thao tác trùng nghiệp vụ. Muốn ngăn thu tiền hai lần cho cùng đơn, cần cả **idempotency theo request** và **ràng buộc nghiệp vụ** phù hợp.

## 3. Xác định khóa đại diện cho ý định nào

Một khóa như `checkout-order-771-v1` chỉ có ý nghĩa khi server quy định **được so sánh ở phạm vi nào**.

Ví dụ một hệ thống nhiều tenant có thể chọn:

```text
Idempotency scope =
    tenantId đã xác thực
  + client/application identity đã xác thực
  + operation = POST /v1/payments
  + idempotencyKey do client cấp
```

Đây là lựa chọn hợp đồng, không phải công thức bắt buộc của HTTP. Một hệ thống có thể dùng namespace rộng hơn hoặc hẹp hơn, miễn rõ ràng, không tạo xung đột hoặc vượt quyền.

### 3.1. Vì sao cần namespace?

Giả sử cả tenant A và tenant B đều gửi `Idempotency-Key: import-batch-001`. Nếu server chỉ lưu một bản ghi theo chuỗi key, request của B có thể nhận lại kết quả của A — **lỗi cô lập dữ liệu nghiêm trọng**.

Đối chiếu phải dùng tenant và danh tính client từ **nguồn đã xác thực**, không lấy bừa `tenantId` do client tự khai rồi coi đó là phân vùng an toàn. Khi một khóa được dùng trong các endpoint khác nhau, policy cần nói rõ chúng độc lập hay bị coi là cùng không gian tên.

### 3.2. Không nhầm khóa với quyền truy cập

Biết hoặc đoán đúng idempotency key **không cấp quyền** xem kết quả của giao dịch. Server phải xác thực và phân quyền request hiện tại, kể cả khi trả lại response đã lưu. Không trả hóa đơn, mã giao dịch hoặc chi tiết khách của tenant khác chỉ vì key khớp.

### 3.3. Khóa nên được sinh trước lần gửi đầu

Client cần tạo khóa ổn định **trước khi có khả năng request đầu tiên được gửi**, rồi lưu cùng ý định. Nếu sau timeout client tạo khóa mới, server có thể hiểu là một ý định mới và thực hiện lại.

```text
Đúng:
  Checkout intent #771 → key K
  POST lần đầu (K)
  timeout
  POST retry (vẫn K, cùng nội dung có ý nghĩa)

Rủi ro:
  Checkout intent #771 → key K1
  POST lần đầu (K1)
  timeout
  POST retry (key K2)
  → Có thể tạo payment thứ hai
```

Một **Idempotency-Key không phải Order ID**: client có thể giữ cùng `orderId` nhưng tạo các ý định khác nhau, ví dụ trả tiền bổ sung hoặc hoàn tiền một phần, nếu nghiệp vụ cho phép.

## 4. Bốn tình huống cốt lõi cần phân biệt

Giả sử endpoint là `POST /v1/payments` và khóa đã được chuẩn hóa trong phạm vi hợp lệ.

| Tình huống | Tình trạng record | Nội dung | Hành vi đúng về mặt mục tiêu |
|---|---|---|---|
| **Khóa mới** | Chưa tồn tại | Request hợp lệ | Dành quyền xử lý, ghi trạng thái, thực hiện nghiệp vụ một lần |
| **Retry cùng khóa, cùng nội dung, đã hoàn tất** | `COMPLETED` | Fingerprint khớp | Trả lại kết quả đã cam kết, không thực hiện nghiệp vụ lần nữa |
| **Retry cùng khóa, cùng nội dung, đang xử lý** | `IN_PROGRESS` | Fingerprint khớp | Không chạy song song lần hai; trả trạng thái chờ/lỗi xung đột có thể phục hồi theo hợp đồng |
| **Cùng khóa nhưng nội dung khác** | Record còn hiệu lực | Fingerprint không khớp | **Từ chối**, không coi là sửa request cũ hoặc tạo giao dịch mới |

Ngoài ra còn tình huống **record đã hết hạn**. Khi đó hệ thống có thể không còn nhớ khóa, request mới có thể được xử lý như lần đầu. Chính sách TTL và ràng buộc nghiệp vụ quyết định điều gì xảy ra; đây là phần quan trọng không được bỏ qua.

## 5. Cấu trúc idempotency record cần lưu

Một mô hình dữ liệu khái niệm:

```json
{
  "scope": {
    "tenantId": "tenant_9",
    "clientId": "checkout-app",
    "operation": "POST /v1/payments"
  },
  "key": "checkout-order-771-v1",
  "requestFingerprint": "sha256:...",
  "state": "COMPLETED",
  "resourceRef": "/v1/payments/pay_901",
  "result": {
    "statusCode": 201,
    "headers": {
      "Location": "/v1/payments/pay_901",
      "Content-Type": "application/json"
    },
    "body": {
      "id": "pay_901",
      "orderId": "ord_771",
      "status": "SUCCEEDED"
    }
  },
  "createdAt": "2026-11-27T08:00:00Z",
  "completedAt": "2026-11-27T08:00:02Z",
  "expiresAt": "2026-11-28T08:00:02Z"
}
```

Các trường là **ví dụ API nội bộ**, không phải schema chuẩn của RFC 9110. Một triển khai có thể chỉ lưu `resourceRef` và thông tin tái tạo response thay vì nguyên JSON body; lựa chọn nào cũng phải giữ đúng cam kết khi retry.

### Những trường đáng cân nhắc

| Nhóm | Ví dụ | Vai trò |
|---|---|---|
| **Namespace/khóa** | `tenantId`, `clientId`, `operation`, `key` | Chống va chạm giữa khách hàng, ứng dụng và endpoint |
| **Đối chiếu request** | `requestFingerprint`, version của thuật toán canonicalization | Phát hiện cùng khóa nhưng nội dung có ý nghĩa khác |
| **Trạng thái** | `IN_PROGRESS`, `COMPLETED`, `FAILED_FINAL` | Phân biệt xử lý đang chạy và kết quả cuối |
| **Định danh tác động** | `resourceRef`, `businessOperationId` | Liên kết kết quả với tài nguyên/side effect thực tế |
| **Phản hồi** | Status, những header cần giữ, body hoặc tham chiếu | Trả lại kết quả hợp đồng mà không tái thực hiện |
| **Thời gian** | Created, updated, completed, expires | Recovery, TTL, audit |
| **Điều phối** | Lease owner/fencing token, attempt/version | Ngăn worker cũ ghi đè sau khi quyền xử lý đã đổi |
| **Quan sát** | Trace ID đầu, replay count, error class | Chẩn đoán mà không ghi secret hoặc nội dung nhạy cảm |

**Không bắt buộc lưu cả access token hoặc toàn bộ request body.** Thường nên lưu fingerprint và tối thiểu thông tin cần thiết, đồng thời mã hóa/bảo vệ dữ liệu kết quả nếu chứa thông tin thanh toán hay cá nhân.

## 6. Fingerprint: thế nào là “cùng một request”?

**Idempotency key định danh ý định**; **request fingerprint** giúp xác nhận retry đang lặp **đúng ý định ấy**. Nếu request vẫn dùng key cũ nhưng số tiền tăng từ 250.000 lên 350.000, server không được âm thầm trả kết quả cũ như thể đã xử lý số tiền mới.

Request đầu:

```json
{
  "orderId": "ord_771",
  "amountMinor": 250000,
  "currency": "VND"
}
```

Request thứ hai dùng **cùng key** nhưng khác:

```json
{
  "orderId": "ord_771",
  "amountMinor": 350000,
  "currency": "VND"
}
```

Đây là **khác ý nghĩa nghiệp vụ**. Kết quả đúng thường là lỗi **key reused with different request** theo policy, không thu thêm tiền hoặc thay đổi giao dịch cũ.

### 6.1. Chọn trường có ý nghĩa trong fingerprint

Một policy có thể tính fingerprint từ:

```text
versionFingerprint = "v1"

canonicalInput = canonicalSerialize({
  operation: "payments.create",
  orderId: "ord_771",
  amountMinor: 250000,
  currency: "VND",
  paymentMethodId: "pm_16"
})

requestFingerprint = SHA256(versionFingerprint + canonicalInput)
```

Pseudocode trên minh họa khái niệm. Trong thực tế cần **định nghĩa chính xác cách ghép bytes**, độ dài, ký tự phân tách/encoding hoặc dùng một representation có cấu trúc đã chuẩn hóa trước khi băm để tránh các biểu diễn mơ hồ. Không tự coi ghép chuỗi tùy tiện là canonical serialization.

### 6.2. Những trường thường cần được xét

- Method + operation/route có ngữ nghĩa.
- Những field có tác động đến quyết định ghi: `orderId`, amount, currency, payment method, recipient, destination.
- API version hoặc schema version nếu ngữ nghĩa request thay đổi.
- Những tham số quan trọng từ path/query/header mà body không chứa.
- Bối cảnh đã xác thực như tenant/client — có thể đặt trong namespace thay vì fingerprint, nhưng phải bảo đảm cùng tác dụng cô lập.

**Không lấy toàn bộ `Authorization` bearer token vào fingerprint**: token có thể thay đổi sau refresh trong khi ý định vẫn như cũ. Tương tự, trace ID, request timestamp kỹ thuật, header User-Agent hay network correlation ID thường không phải tham số của giao dịch.

### 6.3. Fingerprint không thay authorization

Một request có fingerprint khớp nhưng caller hiện **không còn quyền truy cập kết quả** vẫn có thể phải bị từ chối. Replay không được là cánh cửa bí mật để lấy dữ liệu mà lẽ ra caller hiện tại không được đọc theo chính sách.

## 7. So khớp bytes thô hay JSON có ngữ nghĩa?

Hai body JSON này chứa cùng dữ liệu theo cách hiểu object JSON thông thường:

```json
{"orderId":"ord_771","amountMinor":250000,"currency":"VND"}
```

```json
{
  "currency": "VND",
  "amountMinor": 250000,
  "orderId": "ord_771"
}
```

Nếu hash **bytes thô**, chúng cho fingerprint khác vì khoảng trắng và thứ tự key. Nếu server chuẩn hóa **object JSON** trước khi băm, chúng có thể được coi là cùng request. **Cả hai là lựa chọn hợp đồng có thể tồn tại**, nhưng phải công bố và kiểm thử nhất quán.

### Các bẫy khi canonicalization

| Trường hợp | Vì sao cần định nghĩa rõ |
|---|---|
| Khoảng trắng và thứ tự key JSON | Không nên vô tình khiến một client retry với serializer khác bị từ chối nếu contract tuyên bố semantic match |
| JSON number `1` và `1.0` | Có thể cùng numeric value trong một số mô hình, khác trong mô hình khác; không tự cho là như nhau |
| Trường thiếu và `null` | Với PATCH thường có ý nghĩa khác; không được chuẩn hóa như nhau khi nghiệp vụ phân biệt |
| Chuỗi rỗng và trường thiếu | Có thể là “xóa giá trị” so với “không thay đổi” |
| Array thay thứ tự | Có ý nghĩa nếu thứ tự phần tử là một phần dữ liệu |
| `"VND"` và `"vnd"` | Không tự lowercase nếu code cần đúng enum/case |
| Timezone `+07:00` và `Z` | Có thể chỉ cùng một instant nhưng cần quy tắc chuẩn hóa và độ chính xác |
| Unicode biểu diễn khác nhau | Nếu chuẩn hóa Unicode, cần nêu thuật toán và phạm vi; không làm client–server bất đồng |
| Content-Type hoặc API version thay đổi | Có thể đổi cách diễn giải body dù bytes giống |
| Multipart, file binary | Cần quy định dựa trên bytes, hash từng part, tên field, thứ tự và metadata có ý nghĩa |

**Không đưa nguyên object JSON qua `JSON.stringify` một cách tùy tiện rồi gọi là canonicalization xuyên nền tảng**. Khi cần canonical JSON, có thể nghiên cứu quy tắc như RFC 8785 (JSON Canonicalization Scheme) hoặc định nghĩa một cấu trúc nghiệp vụ có gõ kiểu rõ. Vẫn cần phân biệt **ngữ nghĩa domain** với chỉ phép chuẩn hóa cú pháp JSON.

### 7.1. Với PATCH và giá trị null

Ví dụ JSON Merge Patch:

```json
{"nickname":null}
```

khác hoàn toàn:

```json
{}
```

Trong JSON Merge Patch, `null` có thể biểu thị loại bỏ thuộc tính, còn thuộc tính vắng mặt nghĩa là không sửa. Fingerprint không được bỏ trường null rồi coi hai request như nhau nếu endpoint áp dụng ngữ nghĩa đó.

### 7.2. Với file upload

Một file có thể được gửi qua multipart với boundary khác nhau mỗi lần retry nhưng **nội dung file giống nhau**. Hash toàn HTTP body sẽ khác dù người dùng có cùng ý định. Có thể định nghĩa fingerprint từ **hash nội dung file, thứ tự/tên part có nghĩa và metadata nghiệp vụ**, thay vì hash boundary ngẫu nhiên. Chính sách phải chống thay file khác dưới cùng key.

## 8. Cùng khóa nhưng khác nội dung: không được “chọn một”

Một lỗi thiết kế phổ biến:

```text
if key exists:
    return saved result
```

Thiếu bước đối chiếu fingerprint khiến client vô tình giữ key sau khi người dùng đổi số tiền vẫn thấy response thanh toán cũ, dẫn tới hiểu sai rằng số tiền mới đã được xử lý.

Một lỗi khác:

```text
if key exists and payload differs:
    execute again with same key
```

Điều này phá mục tiêu “một key là một ý định trong thời hạn lưu”. Khi hai request đồng thời dùng cùng key nhưng khác payload, hành vi càng khó dự đoán.

**Chính sách nên công bố rõ:**

- Trong cùng namespace, một key đã được nhận gắn với **một fingerprint bất biến**.
- Retry cùng fingerprint được đối chiếu trạng thái/kết quả.
- Retry khác fingerprint bị từ chối; không sửa record đang xử lý và không tạo side effect khác.
- Nếu muốn thực hiện nghiệp vụ mới, client phải tạo **ý định mới với key mới**, nhưng vẫn chịu business constraints (không tự động cho phép thanh toán lại cùng đơn).
- Thời hạn ràng buộc key và hành vi sau hạn phải được công bố.

### Ví dụ lỗi khác payload

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/idempotency-key-mismatch",
  "title": "Idempotency key was reused with different request data",
  "status": 422,
  "detail": "Use the original request data for a retry, or create a new intent with a new key.",
  "code": "IDEMPOTENCY_KEY_MISMATCH"
}
```

`422` là **một lựa chọn hợp đồng minh họa**; một API có thể chọn `409 Conflict` với error code rõ ràng. HTTP không quy định bắt buộc một status duy nhất cho mọi trường hợp idempotency key mismatch. Không trả toàn bộ payload trước hoặc PII nhạy cảm trong body lỗi để giải thích sự khác biệt.

## 9. Trạng thái record: đang xử lý, đã hoàn tất, thất bại cuối

Một state machine hữu ích:

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> IN_PROGRESS: Atomic reserve(key, fingerprint)
    IN_PROGRESS --> COMPLETED: Business commit + record result
    IN_PROGRESS --> FAILED_FINAL: Kết quả từ chối không retryable theo policy
    IN_PROGRESS --> UNKNOWN: Worker mất tín hiệu/lease hết hạn
    UNKNOWN --> IN_PROGRESS: Recovery/resume sau reconcile
    UNKNOWN --> COMPLETED: Tìm thấy nghiệp vụ đã commit
    UNKNOWN --> FAILED_FINAL: Xác minh chưa/không thực hiện, kết thúc theo policy
    COMPLETED --> EXPIRED: Hết retention theo policy
    FAILED_FINAL --> EXPIRED: Hết retention theo policy
    EXPIRED --> [*]: Dọn record an toàn
```

Đây là **trạng thái ứng dụng minh họa**, không phải phần mở rộng HTTP. Với hệ thống thật, `UNKNOWN` không nên được quyết định chỉ bằng timeout: worker/recovery phải đối soát database và downstream trước khi xử lý lại.

### Ý nghĩa mỗi trạng thái

| State | Tình trạng có thể chứng minh | Hành vi retry cùng key/fingerprint |
|---|---|---|
| `ABSENT` | Chưa có record trong retention window | Có thể dành quyền xử lý |
| `IN_PROGRESS` | Một worker/operation đang giữ quyền | Không chạy song song; cho client theo dõi/backoff |
| `COMPLETED` | Kết quả nghiệp vụ đã commit và được liên kết | Trả lại response đã cam kết, không thực thi nữa |
| `FAILED_FINAL` | Kết quả cuối cùng có chính sách không thực thi lại | Trả lại lỗi/kết quả cuối theo contract |
| `UNKNOWN` | Chưa xác định chắc side effect đã xảy ra chưa | Reconcile trước khi retry nghiệp vụ |
| `EXPIRED` | Không còn cam kết nhận diện/replay dựa trên record cũ | Có thể coi như request mới nếu các ràng buộc nghiệp vụ cho phép |

**Không mặc định mọi `500 Internal Server Error` là `FAILED_FINAL`.** Một lỗi server có thể xảy ra sau khi side effect được commit; cần chính sách rõ về việc lưu và tái trả lỗi, cùng cơ chế đối soát.

## 10. Kho kết quả phải sống lâu hơn một tiến trình

Lưu `idempotencyKey → response` trong bộ nhớ một instance có thể hoạt động khi demo, nhưng thất bại khi:

- Load balancer chuyển retry sang instance khác.
- Tiến trình khởi động lại.
- Một node mất kết nối trước khi gửi response.
- Hai request đồng thời tới hai worker khác nhau.

Một kho chung, bền vững hoặc được thiết kế nhất quán phù hợp với mức bảo đảm là cần thiết. Có thể dùng database transaction, kho key-value hỗ trợ ghi điều kiện, hoặc một dịch vụ idempotency chuyên dụng. Chọn công nghệ dựa trên **atomicity, consistency, TTL, phân vùng, quyền và khả năng recovery**, không chỉ tốc độ tra cứu.

### 10.1. Cần unique constraint ở đúng scope

Một schema SQL minh họa:

```sql
CREATE TABLE idempotency_records (
    tenant_id          VARCHAR(80) NOT NULL,
    client_id          VARCHAR(100) NOT NULL,
    operation          VARCHAR(120) NOT NULL,
    idempotency_key    VARCHAR(200) NOT NULL,
    fingerprint        CHAR(64) NOT NULL,
    fingerprint_version SMALLINT NOT NULL,
    state              VARCHAR(30) NOT NULL,
    resource_id        VARCHAR(100),
    response_status    INTEGER,
    response_body      TEXT,
    created_at         TIMESTAMP NOT NULL,
    updated_at         TIMESTAMP NOT NULL,
    completed_at       TIMESTAMP,
    expires_at         TIMESTAMP,
    PRIMARY KEY (tenant_id, client_id, operation, idempotency_key)
);
```

Đây là schema **giả định để giải thích**; kiểu dữ liệu, mã hóa, index, bảo vệ PII, vùng thời gian và cách lưu response cần điều chỉnh theo hệ quản trị cụ thể. Ví dụ dùng `TIMESTAMP` không tự quy định timezone; trong hệ thống thật nên chọn kiểu/cách lưu mốc tuyệt đối nhất quán.

### 10.2. Reserve không được là “SELECT rồi INSERT” không bảo vệ

Hai worker có thể cùng thấy chưa có key và đều gọi dịch vụ thanh toán:

```text
Worker A: SELECT key → ABSENT
Worker B: SELECT key → ABSENT
Worker A: charge payment
Worker B: charge payment
Worker A: INSERT record
Worker B: INSERT bị lỗi duplicate
```

Unique constraint lúc cuối **không cứu được side effect đã xảy ra hai lần**. Phải **reserve key atomically trước khi thực thi**, bằng insert-if-absent/unique key/transaction và quyền xử lý được quản lý đúng.

## 11. Thuật toán reserve–compare–replay ở mức khái niệm

```text
handle(request):
    principal = authenticate_and_authorize(request)
    scope = derive_namespace(principal, operation)
    fingerprint = calculate_validated_semantic_fingerprint(request)
    key = validate_idempotency_key(request)

    record = atomic_reserve_or_get(scope, key, fingerprint)

    if record.fingerprint != fingerprint:
        return KEY_MISMATCH, không thực hiện tác động

    if record.state == COMPLETED:
        authorize_access_to_saved_result(principal, record)
        return replay_saved_result(record)

    if record.state == FAILED_FINAL:
        return replay_final_failure_according_to_policy(record)

    if record đang được worker khác xử lý:
        return IN_PROGRESS_RESPONSE hoặc trạng thái theo dõi

    if record cần recovery:
        reconcile_original_operation_before_any_new_effect()

    execute_business_logic_once_under_reservation()
    atomically_commit_or_reconcile_result()
    return committed_result()
```

Đây là **pseudocode của giao thức**, không thể đưa nguyên vào production. Cần làm rõ xử lý lỗi DB, lease expiration, transaction boundary, idempotency của side effects bên ngoài, outbox, conflict khi compare và thông tin giữ lại qua restart.

**Quan trọng:** Phải kiểm tra quyền ngay cả với retry, không làm lộ kết quả cũ khi quyền user/client đã bị thu hồi hoặc chuyển tenant. Nếu phải trả đúng body cũ nhưng body chứa dữ liệu không còn được phép xem, API cần một chính sách cân bằng rõ giữa replay semantics và quyền riêng tư.

## 12. Ghi nghiệp vụ và kết quả idempotency: bài toán atomic commit

Vấn đề khó nhất thường không phải lưu key, mà là **đồng bộ bản ghi key với tác động nghiệp vụ**.

### 12.1. Cửa sổ lỗi nguy hiểm

```text
Bước 1: INSERT idempotency row IN_PROGRESS
Bước 2: INSERT payment vào database và COMMIT
Bước 3: UPDATE idempotency row COMPLETED
Bước 4: HTTP 201 tới client
```

Nếu server crash **sau bước 2 nhưng trước bước 3**, record vẫn `IN_PROGRESS`, còn payment đã tồn tại. Một worker khác thấy lease hết hạn rồi **thực hiện lại payment** sẽ tạo trùng, dù key đã được dành trước.

### 12.2. Khi có thể, commit dữ liệu và kết quả trong cùng transaction

Nếu payment record và idempotency record cùng một transactional database, có thể thiết kế:

```text
BEGIN TRANSACTION
  kiểm tra quyền xử lý key và fingerprint
  tạo hoặc cập nhật payment/business entity đúng uniqueness
  lưu response/status/resourceRef vào idempotency record
  chuyển state = COMPLETED
  INSERT outbox event nếu cần
COMMIT
```

Nhờ giao dịch, **kết quả idempotency và payment cùng được commit hoặc cùng rollback** trong phạm vi database ấy. Phải kiểm tra mức isolation, unique constraints và concurrency để tránh race.

**Không kéo một external payment API call vào transaction database rồi tưởng có atomicity giữa hai hệ thống.** Database transaction không thể tự rollback một charge đã được ngân hàng thực hiện.

### 12.3. Khi side effect nằm ở hệ thống ngoài

Với gateway thanh toán, email, queue hoặc một API đối tác:

- Gắn một **businessOperationId** bền vững với ý định.
- Gửi một **idempotency key phía đối tác** nếu đối tác hỗ trợ, với đúng phạm vi/TTL của họ.
- Lưu trạng thái và correlation/reference do đối tác cấp.
- Sau timeout, **hỏi trạng thái giao dịch gốc** hoặc reconciliation theo đối tác trước khi gọi lại.
- Dùng outbox/inbox, dedup ở consumer và cơ chế xử lý ít nhất một lần khi phù hợp.
- Không hứa **exactly-once toàn chuỗi** chỉ nhờ một bảng local.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Payment API
    participant D as DB + Idempotency
    participant P as External Provider
    C->>A: POST payment, key=K
    A->>D: Atomic reserve K + fingerprint F
    A->>P: Charge với provider-key tương ứng intent K
    P-->>A: Charge thành công, providerRef
    A->>D: Commit result + providerRef (reconcile nếu cần)
    A--xC: Response mất trên mạng
    C->>A: Retry key K + fingerprint F
    A->>D: Đọc record K
    D-->>A: COMPLETED, original result
    A-->>C: Replay kết quả, không charge lần nữa
```

Sơ đồ giả định việc lưu trạng thái theo hợp đồng provider và một bản ghi đủ tin cậy. Nếu server chết sau khi provider charge nhưng trước khi lưu `providerRef`, recovery phải **đối soát qua provider-key, businessOperationId hoặc nguồn giao dịch ngoài**; không tự gọi charge mới.

## 13. Retry đang xử lý: không được để hai worker cùng thực hiện

Hai request dùng cùng key và cùng nội dung có thể đến **đồng thời**, không chỉ tuần tự.

```text
T0: Client gửi POST K
T0+20ms: Gateway tự retry POST K
T0+25ms: Hai request đến hai instance API
T0+30ms: Chỉ một instance được giữ quyền chạy thao tác
T0+35ms: Instance còn lại phải chờ/tra trạng thái/từ chối tạm thời
```

Không được dùng một biến `isProcessing` trong RAM riêng của từng instance để ngăn trùng; cần cơ chế phối hợp chung.

### 13.1. Chọn hành vi khi IN_PROGRESS

Có nhiều lựa chọn:

- Trả `409 Conflict` kèm mã `IDEMPOTENCY_REQUEST_IN_PROGRESS`, hướng dẫn client chờ và thử lại.
- Trả `202 Accepted` nếu endpoint **có hợp đồng operation status** và trả URI theo dõi có ý nghĩa rõ.
- Chờ trong thời gian ngắn để có kết quả rồi replay; phải giới hạn wait và connection usage.
- Trả trạng thái qua `GET /v1/operations/{id}` hoặc endpoint truy vấn theo client intent nếu thiết kế có resource tương ứng.

Không có **HTTP status phổ quát duy nhất** cho một duplicate request còn `IN_PROGRESS`. Điều bắt buộc về mặt ngữ nghĩa là **không chạy thêm một effect cùng intent chỉ vì request thứ hai đến**.

### 13.2. Lease và fencing token

Một worker có thể giữ lease trong 30 giây rồi bị dừng lâu; worker B tiếp quản sau lease expired; worker A tỉnh lại và tiếp tục ghi kết quả. Nếu không có **fencing token hoặc version check**, worker A có thể ghi đè trạng thái mới.

Một cơ chế minh họa:

```text
record K:
    state = IN_PROGRESS
    leaseOwner = workerB
    leaseVersion = 7

Mọi commit/transition phải so sánh leaseVersion đang hợp lệ.
WorkerA mang leaseVersion = 6 bị từ chối ghi đè.
```

**Fencing bảo vệ trạng thái trong phạm vi lưu trữ kiểm tra phiên bản**, không thể tự ngăn một giao dịch ngân hàng ngoài hệ thống đã gửi đi. Vì vậy vẫn cần business ID và reconciliation với các side effects không thể rollback.

## 14. Trả lại kết quả đã lưu: lưu những gì và replay ra sao?

Một response thành công đầu tiên:

```http
HTTP/1.1 201 Created
Location: /v1/payments/pay_901
Content-Type: application/json
Cache-Control: no-store

{
  "id": "pay_901",
  "orderId": "ord_771",
  "amountMinor": 250000,
  "currency": "VND",
  "status": "SUCCEEDED"
}
```

Khi retry cùng key, server có thể trả **cùng status, Location và body** mà không thực hiện charge nữa:

```http
HTTP/1.1 201 Created
Location: /v1/payments/pay_901
Content-Type: application/json
Cache-Control: no-store
Idempotency-Replayed: true

{
  "id": "pay_901",
  "orderId": "ord_771",
  "amountMinor": 250000,
  "currency": "VND",
  "status": "SUCCEEDED"
}
```

`Idempotency-Replayed` ở đây là **header ứng dụng minh họa**, không phải header mặc định do HTTP yêu cầu. `201` được replay vì đó là kết quả của **lần tạo đầu tiên**; nó **không có nghĩa một payment mới vừa được tạo** ở lần retry. Hợp đồng phải giải thích cách phân biệt nếu client cần biết.

### 14.1. Hai chiến lược lưu kết quả

| Cách | Lưu | Lợi ích | Đánh đổi |
|---|---|---|---|
| **Result snapshot** | Status, header được chọn, body ban đầu | Replay đúng response đã cam kết | Tốn storage; có PII; schema cũ có thể còn được trả |
| **Resource reference** | `paymentId`, operation status, phiên bản và thông tin tái tạo | Gọn, dễ đối chiếu bản ghi nghiệp vụ | Response tái dựng có thể khác lần đầu nếu resource đã thay đổi |
| **Kết hợp** | Kết quả tối thiểu + ref + bản ghi bất biến | Cân bằng khả năng replay và chi phí | Cần quy định rõ response fields nào được giữ |

Nếu contract hứa **replay nguyên response ban đầu**, việc chỉ lưu ID rồi gọi GET tài nguyên hiện tại có thể vi phạm cam kết: trạng thái payment, các trường hiển thị, thời gian hoặc schema có thể đã đổi.

### 14.2. Header nào không nên lưu mù quáng?

Một số header gắn với từng lần giao tiếp: `Date`, trace/request ID, connection headers, set-cookie, thông tin auth hoặc URL ký có hạn. Không lưu rồi phát lại toàn bộ như một blob khi có thể khiến token hết hạn được phát lại hoặc lộ thông tin.

Hợp đồng cần xác định **status/body/Location/resource ID** nào được replay nguyên, và những header nào được tạo lại với ngữ nghĩa phù hợp. `Content-Length` phải phản ánh bytes thực trả, không copy một giá trị đã sai khi body được tái mã hóa.

### 14.3. Nếu tài nguyên đã bị xóa sau lần đầu?

Giả sử `pay_901` ban đầu được tạo, rồi đã bị xóa hoặc bị redacted theo chính sách. Khi retry, việc trả body cũ có thể không phù hợp với chính sách dữ liệu hiện tại. API cần nêu hành vi: phản hồi đã được làm sạch, kết quả giới hạn, lỗi tài nguyên không còn khả dụng, hoặc vẫn replay trong phạm vi retention được phê duyệt. **Không để tính lũy đẳng làm lý do giữ PII vô hạn**.

## 15. Lưu kết quả thất bại hay chỉ lưu thành công?

Giả sử request đầu gặp lỗi:

- Input sai schema, chưa thực hiện nghiệp vụ.
- Thanh toán bị từ chối một cách dứt khoát.
- Server trả `500` do database tạm ngắt.
- Timeout xảy ra sau khi đã gửi giao dịch tới provider và chưa nhận được kết quả.
- Hạn mức/quyền của caller không hợp lệ.

Không có một quy tắc duy nhất nên cache tất cả lỗi như kết quả cuối. **Hợp đồng phải phân loại.**

| Loại kết quả | Hướng chính sách thường cần cân nhắc | Rủi ro nếu lưu sai |
|---|---|---|
| **Validation lỗi trước khi nhận ý định** | Có thể không dành key; cho phép client sửa input theo quy tắc công bố | Nếu key đã bị reserve rồi, sửa request cùng key sẽ mismatch |
| **Business denial dứt khoát** | Có thể lưu như `FAILED_FINAL` và replay theo thời hạn | Nếu cứ retry sẽ tạo tác động không mong muốn hoặc mất audit |
| **Lỗi server tạm thời trước side effect** | Có thể cho phục hồi/cố gắng lại cùng key nếu chứng minh chưa ghi | Nếu cache 500 vô hạn sẽ kẹt ý định dù backend đã hồi phục |
| **Kết quả external không rõ** | Giữ trạng thái `UNKNOWN` và reconcile | Nếu coi failed rồi gọi mới có thể tạo trùng |
| **Lỗi authentication/authorization** | Thường xử lý trước khi reserve; không lưu token/đáp ứng nhạy cảm để replay | Nếu replay bỏ qua phân quyền, có nguy cơ lộ dữ liệu |

Một API có thể chọn lưu cả **response `500` của một lần xử lý đã bắt đầu** để bảo đảm replay giống lần đầu; đó là **policy cụ thể** và cần cơ chế xử lý trường hợp side effect thực tế chưa rõ. Không suy ra từ `500` rằng đã hoặc chưa tạo giao dịch.

## 16. TTL: thời hạn giữ khóa phải được công bố

Idempotency record không thể tùy tiện chiếm dung lượng vô hạn. **Retention window / TTL** quy định server giữ bằng chứng đủ để phát hiện retry và replay kết quả trong khoảng bao lâu.

Ví dụ hợp đồng:

```text
POST /v1/payments
- Yêu cầu Idempotency-Key cho operation tạo thanh toán.
- Trong namespace (tenant, client, operation), key gắn với một fingerprint.
- Server giữ kết quả terminal ít nhất 24 giờ kể từ completedAt.
- IN_PROGRESS không bị coi là expired chỉ vì đã chạy lâu hơn 24 giờ;
  được quản lý bởi lease/recovery policy riêng.
- Sau retention, server có thể xóa record; dùng lại key có thể được
  xử lý như một yêu cầu mới, nhưng vẫn chịu ràng buộc nghiệp vụ.
```

**24 giờ trong ví dụ chỉ là giả định để học**, không phải con số chuẩn áp dụng cho mọi Payment API.

### 16.1. TTL bắt đầu từ đâu?

Có ít nhất ba mốc có thể được chọn:

- **Khi lần đầu reserve**: `createdAt + TTL`.
- **Khi có kết quả cuối**: `completedAt + TTL`.
- **Khi replay gần nhất**: sliding TTL, nếu chính sách cho phép.

Các lựa chọn dẫn đến hành vi khác nhau:

| Mốc TTL | Ưu điểm | Nguy cơ/đánh đổi |
|---|---|---|
| Từ `createdAt` | Dễ giới hạn thời gian sống tối đa | Request xử lý lâu có thể gần hết hạn khi vừa hoàn thành |
| Từ `completedAt` | Client có toàn cửa sổ retry sau khi có kết quả | Record đang xử lý phải có quản lý vòng đời riêng |
| Sliding TTL | Chống mất khả năng replay khi client retry lâu | Một client lỗi có thể giữ record rất lâu; cần absolute cap/quota |

Không để một cleanup job chỉ nhìn `createdAt` rồi xóa **record IN_PROGRESS đang có side effect chưa đối soát**. Cũng không mặc định row bị xóa chính xác ở mili-giây `expiresAt`: TTL ở nhiều kho là **thời điểm đủ điều kiện hết hạn**, quá trình dọn vật lý có thể trễ. Logic nhận request phải xác định trạng thái hiệu lực nhất quán với policy.

### 16.2. Công bố bảo đảm tối thiểu, không chỉ số phút mơ hồ

Thay vì “cache trong khoảng một ngày”, nên nêu:

- Tối thiểu bao lâu kể từ mốc nào.
- Client có được retry sau cửa sổ đó không?
- Kết quả terminal nào được giữ: success, failure dứt khoát, unknown?
- Có thể tra cứu bằng business ID sau khi key hết hạn không?
- Hệ thống xử lý thời gian đồng hồ lệch, dữ liệu bị archive/cleanup ra sao?

**Không bắt client suy ra TTL từ timestamp trong response** nếu endpoint chưa công bố mốc retention rõ ràng.

## 17. Sau khi TTL hết: idempotency không còn là “bảo hiểm trùng” vĩnh viễn

Giả sử server giữ key 24 giờ. Ngày thứ hai client cũ gửi lại `checkout-order-771-v1` sau khi record đã được dọn. Nếu API coi đó là key mới, một charge khác **có thể** được tạo dù key giống hệt ban đầu.

Đối với thanh toán, đơn hàng và các thao tác khó hoàn tác, cần phân biệt:

1. **Request-level idempotency**: ngăn replay trong cửa sổ ngắn.
2. **Business-level uniqueness**: không cho phép nhiều charge không hợp lệ cho cùng một đơn/ý định.
3. **Ledger/audit/reconciliation**: có căn cứ lâu dài để biết giao dịch nào đã được thực hiện.
4. **Partner idempotency/retention**: giới hạn riêng của hệ thống bên ngoài.

Ví dụ thêm constraint theo nghiệp vụ:

```sql
-- Pseudocode: khóa duy nhất theo ý định charge đã được phê duyệt
CREATE UNIQUE INDEX uq_payment_intent
ON payments (tenant_id, payment_intent_id);
```

Đây là một ràng buộc **miền nghiệp vụ giả định**, không có nghĩa mọi đơn chỉ được phép có đúng một payment. Một đơn có thể có thanh toán nhiều đợt, retry thực sự hoặc hoàn tiền; hãy chọn `paymentIntentId` thay vì áp một unique rule quá rộng lên `orderId`.

### TTL và chính sách dữ liệu

Cửa sổ giữ key càng dài càng tăng chi phí và lượng thông tin phải bảo vệ. Nếu record chứa response có tên khách hoặc token, việc giữ nhiều tháng có thể trái yêu cầu privacy/retention. Có thể giữ **dấu vân tay và tham chiếu bất biến** lâu hơn body nhạy cảm, nếu hợp đồng vẫn phục hồi đủ thông tin.

## 18. Ba “cửa sổ mất response” cần thiết kế rõ

Một hệ thống phân tán không thể chỉ dựa vào việc client đã nhận `201` hay chưa.

| Điểm lỗi | Thực tế server | Điều client thấy | Cần làm |
|---|---|---|---|
| **Trước reserve/commit** | Chưa có tác động nào | Timeout/lỗi kết nối | Retry với key cũ nếu an toàn |
| **Sau reserve, trước side effect** | `IN_PROGRESS` nhưng chưa có tác động nghiệp vụ | Timeout | Recovery/lease cho phép tiếp tục một lần, không tạo song song |
| **Sau side effect, trước lưu kết quả/response** | Tác động có thể đã commit | Timeout/`5xx` | Reconcile bằng business ID/provider reference; không thực hiện mù |
| **Sau lưu kết quả, trước client nhận** | `COMPLETED` có stored result | Timeout | Retry cùng key → replay |
| **Sau record hết hạn** | Side effect cũ vẫn có thể tồn tại | Client gửi key cũ | Business uniqueness/check trạng thái gốc là lớp bảo vệ tiếp theo |

**Nguyên tắc:** Không nhận được response **chưa đủ kết luận thao tác thất bại**. Client nên giữ khóa và dùng endpoint status, kết quả lưu hoặc reference có thẩm quyền để xác định kết quả trước khi sinh ý định mới.

## 19. Các response HTTP trong hợp đồng idempotency

HTTP định nghĩa ý nghĩa method/status, nhưng không tự định nghĩa mọi chi tiết nghiệp vụ của `Idempotency-Key`. Các API cần nhất quán trong việc giải thích và tài liệu hóa.

Một ma trận ví dụ:

| Tình huống | Response ví dụ | Cần giải thích rõ |
|---|---|---|
| Tạo payment lần đầu thành công | `201 Created` + `Location` | Payment resource ID và trạng thái nghiệp vụ |
| Retry cùng key/fingerprint đã xong | Replay `201` và cùng resource ref | Không tạo tác động mới; optional replay indicator |
| Request cùng key/fingerprint còn đang chạy | `409 Conflict` hoặc `202` với operation | Backoff/tra cứu; không chạy hai lần |
| Cùng key nhưng fingerprint khác | `422 Unprocessable Content` hoặc `409` | Không tạo tác động; cần sửa key/intent |
| Thiếu key khi endpoint bắt buộc | `400 Bad Request` | Cách sinh key và giới hạn |
| Key sai format/quá dài | `400 Bad Request` | Ký tự hợp lệ, độ dài và quy tắc chuẩn hóa |
| Token không hợp lệ | `401 Unauthorized` | Challenge và xác thực, không replay PII |
| Caller không có quyền với intent/resource | `403 Forbidden` hoặc che `404` | Không lộ kết quả tenant khác |
| Quá rate limit | `429 Too Many Requests` | Giới hạn/backoff, `Retry-After` nếu có |
| Internal failure/unknown downstream | `5xx` hoặc operation pending theo contract | Không kết luận chưa commit từ status duy nhất |

### 19.1. Phân biệt “khác payload” và “đang chạy”

Đây là hai tình huống khác nhau:

```json
{
  "code": "IDEMPOTENCY_KEY_MISMATCH",
  "message": "The same key was used for different request data."
}
```

```json
{
  "code": "IDEMPOTENCY_REQUEST_IN_PROGRESS",
  "message": "The original request is still being processed."
}
```

Một lỗi dùng lại key với payload khác cần client **không retry chính payload mới với cùng key**. Một lỗi `IN_PROGRESS` có thể hướng dẫn **chờ và retry đúng payload gốc** hoặc truy vấn trạng thái.

### 19.2. Không biến 409 thành vòng lặp retry nóng

Nếu API dùng `409` cho request đang chạy, client nên áp **bounded exponential backoff**, jitter và giới hạn tổng thời gian. `409` có thể có nguyên nhân khác không retryable; client phải dựa trên **mã lỗi ứng dụng** và hướng dẫn hợp đồng, không retry mọi `409` vô điều kiện.

### 19.3. Problem Details không tự giải quyết trạng thái không chắc

`application/problem+json` theo RFC 9457 biểu diễn lỗi có cấu trúc. Tuy nhiên, một body lỗi rõ ràng chỉ cho biết **điều server khẳng định ở thời điểm trả**, không thay thế bằng chứng side effect ở downstream đã xảy ra hay chưa. Khi kết quả thực sự chưa xác định, nên cung cấp operation status/reconciliation thay vì khẳng định “failed” thiếu căn cứ.

## 20. Trình tự request lần đầu, retry và mismatch

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Orders/Payment API
    participant S as Idempotency Store
    participant B as Business Store
    C->>A: POST /payments, key=K, body=F1
    A->>S: Reserve K + fingerprint F1
    S-->>A: New reservation
    A->>B: Commit pay_901 + result liên kết K
    B-->>A: Commit thành công
    A->>S: Record COMPLETED + response R1
    A--xC: HTTP 201 bị mất
    C->>A: Retry K + body=F1
    A->>S: Lookup K
    S-->>A: COMPLETED, fingerprint=F1, R1
    A-->>C: Replay R1; không charge thêm
    C->>A: POST K + body=F2 khác F1
    A->>S: Lookup K + so fingerprint
    S-->>A: MISMATCH
    A-->>C: 422 hoặc 409; không chạy nghiệp vụ
```

Sơ đồ nhấn mạnh ý nghĩa, không bảo đảm atomicity xuyên hai kho `S` và `B`. Nếu khác database hoặc side effect ngoài, cần triển khai outbox/reconciliation và xử lý crash window như đã phân tích.

## 21. Thiết kế OpenAPI và tài liệu hợp đồng

Một mô tả **OpenAPI 3.1 rút gọn** cho thanh toán:

```yaml
openapi: 3.1.0
info:
  title: Payment API
  version: 1.0.0
paths:
  /v1/payments:
    post:
      summary: Tạo một payment intent có bảo vệ idempotency
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
          description: >
            Unique for one intent within the authenticated tenant,
            client and operation. Reuse with different semantic input
            is rejected. Terminal results are retained at least 24
            hours after completion in this example.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [orderId, amountMinor, currency]
              properties:
                orderId:
                  type: string
                amountMinor:
                  type: integer
                  minimum: 1
                currency:
                  type: string
                  enum: [VND]
      responses:
        "201":
          description: Created payment or replayed original creation result
          headers:
            Location:
              schema:
                type: string
        "400":
          description: Missing/invalid idempotency key or request
        "401":
          description: Authentication required
        "403":
          description: Not authorized for this order
        "409":
          description: Original intent still in progress or another conflict
        "422":
          description: Same key used with different request data
        "429":
          description: Rate limit reached
        "500":
          description: Internal error; final business effect may be uncertain
```

**Các giá trị maxLength=128 và retention 24 giờ chỉ là ví dụ**, không phải tiêu chuẩn do HTTP quy định. OpenAPI mô tả hình dạng header và lỗi; các bảo đảm dưới đây vẫn cần ghi thành tài liệu rõ:

- Namespace chính xác của key; có hay không phân biệt hoa/thường.
- Client sinh và lưu khóa ở thời điểm nào.
- Fingerprint gồm trường nào, xử lý JSON null/thứ tự/metadata ra sao.
- Những response nào được lưu/replay; headers nào là ngoại lệ.
- Khi request còn xử lý, client nên đợi, tra cứu hay retry thế nào.
- Mốc bắt đầu và thời lượng giữ key; hành vi sau TTL.
- Xử lý same key/different payload, khóa đã hết hạn, rate limit, auth changes.
- Đường tra cứu payment/operation nếu response mất.
- Ranh giới trách nhiệm khi có external provider và dữ liệu lịch sử.

Không công bố `Idempotency-Key` như **bằng chứng ngăn thanh toán trùng vĩnh viễn**. Cần nêu rõ sự tồn tại và thời hạn của business constraints.

## 22. Bảo mật và riêng tư của kho kết quả

Idempotency store có thể trở thành kho lưu dữ liệu nhạy cảm nếu cất nguyên request, bearer token, kết quả giao dịch hoặc số thẻ.

### Các nguyên tắc bảo vệ

- Dẫn xuất namespace từ tenant/client đã xác thực và kiểm tra quyền khi replay.
- Không ghi nguyên `Authorization` header, token, secret hay thông tin thanh toán không cần thiết trong record.
- Không đưa key mang PII vào URL nếu không cần; khóa nên là giá trị opaque, khó đoán và không thể suy ra thông tin cá nhân.
- Giới hạn độ dài/ký tự header, tránh HTTP header injection hoặc storage exhaustion.
- Bảo vệ database bằng least privilege, encryption at rest, network policy và audit.
- Đặt retention phù hợp nhu cầu; xóa hoặc làm sạch body nhạy cảm sau khi không còn cần.
- Không để tenant khác suy đoán sự tồn tại của một key qua status, thời gian phản hồi hoặc response details.
- Nếu dùng hash/fingerprint, nhớ rằng **hash không làm dữ liệu chắc chắn ẩn danh**; dữ liệu đầu vào có entropy thấp có thể bị đoán qua dictionary attack nếu người tấn công có đủ thông tin.
- Khi cần bảo vệ fingerprint nội bộ, có thể cân nhắc keyed hash/HMAC theo threat model, nhưng phải quản lý secret và version để tránh mất khả năng đối chiếu sau rotation.

**Không dùng key idempotency thay cho access token.** Khóa chỉ giúp nối các lần thử của một ý định; authentication/authorization vẫn phải được thực thi riêng.

## 23. Tối ưu hiệu năng và quản lý lưu trữ

Một lượng lớn POST có thể tạo số record idempotency rất cao, đặc biệt nếu mỗi request có key riêng. Các quyết định hiệu năng cần cân nhắc cùng độ tin cậy:

| Chủ đề | Hướng tiếp cận | Điều cần đo |
|---|---|---|
| **Atomic reserve** | Unique constraint/conditional insert thay vì check-then-act | Collision/race, transaction latency |
| **Index** | Khóa theo namespace + key, truy vấn TTL | p95 lookup, bloat và write amplification |
| **Response storage** | Lưu tối thiểu body/ref phù hợp cam kết | Storage per record, PII retention |
| **TTL cleanup** | Chỉ dọn terminal expired, có watchdog cho stuck states | Số record expired, cleanup backlog |
| **Hot key** | Nhiều retry cùng một ý định | Lock contention, repeated lookup, client backoff |
| **External recovery** | Provider ref, outbox/inbox, reconciliation job | UNKNOWN duration, duplicate side effects |
| **Sharding/multi-region** | Đảm bảo cùng key đi qua authority nhất quán | Split brain, conflict và độ trễ |
| **Audit/metrics** | Ghi namespace đã giảm nhạy cảm, outcome | Mismatch rate, replay rate, data leakage |
| **Rate limit** | Giới hạn người dùng/client/tenant và cả key mới | Abuse, chi phí, ảnh hưởng lưu lượng hợp lệ |

### 23.1. Đừng để TTL cleanup xóa nghiệp vụ đang chạy

Một batch job dọn `expiresAt < now` có thể xóa record đang `IN_PROGRESS` nếu TTL được đặt quá sớm. Cần điều kiện trạng thái, lease/reconciliation và ranh giới dọn phù hợp. **Business ledger không được xóa theo TTL của idempotency cache** khi vẫn cần giữ dữ liệu thanh toán theo nghiệp vụ.

### 23.2. Phân tán nhiều vùng cần một nguồn có thẩm quyền

Nếu Region A và Region B đồng thời nhận cùng key, nhưng lưu vào hai kho chưa đồng bộ với nhau, cả hai có thể reserve thành công và cùng gửi charge. Với thao tác nhạy cảm, cần một cơ chế **single logical authority** cho key hoặc đồng bộ/unique constraint đủ mạnh theo độ nhất quán yêu cầu. Cùng key chỉ được kiểm tra tại một Redis instance địa phương **không tự bảo đảm chống trùng xuyên vùng**.

## 24. Quan sát vận hành và phân loại lỗi

Các metric quan trọng:

- `new_intent_count`: số key mới đã được reserve.
- `replay_count`: số request cùng key/fingerprint được trả kết quả đã lưu.
- `in_progress_collision_count`: số retry đến khi bản gốc chưa xong.
- `payload_mismatch_count`: số lần cùng key khác fingerprint.
- `unknown_outcome_count` và thời gian trung bình giải quyết `UNKNOWN`.
- `duplicate_business_operation_count`: phát hiện nhiều effect trái chính sách cho một business intent.
- `terminal_record_retention` và backlog cleanup.
- Số request từ chối do cross-tenant/authorization, timeout, `5xx` downstream.
- Độ trễ reserve/commit/result replay và lock contention.

### Log không cần chứa nguyên payload

```json
{
  "requestId": "req_901",
  "tenantAlias": "tenant-opaque-9",
  "operation": "payments.create",
  "keyFingerprint": "sha256:short-safe-diagnostic",
  "requestFingerprintVersion": 2,
  "decision": "REPLAY",
  "resourceRef": "pay_901",
  "state": "COMPLETED"
}
```

Đây là **log minh họa**. Cần kiểm soát khả năng liên kết log với PII, không ghi raw key nếu key có thể chứa dữ liệu nhạy cảm; không lưu bearer token, full request body hoặc số thẻ trong log. Nếu cần forensic, audit nghiệp vụ nên tách khỏi cache idempotency và có retention riêng.

### Khi thấy mismatch tăng bất thường

Nguyên nhân có thể là client tái sử dụng key sai, sự khác nhau giữa serializer của hai phiên bản, một thiết bị bị retry có sửa amount, hoặc request bị đồng bộ không nhất quán. Điều tra cần dựa trên key namespace, phiên bản fingerprint và trace, **không phát lại giao dịch thanh toán** chỉ để debug.

## 25. Ma trận kiểm thử hợp đồng idempotency

Một bộ test chỉ gửi hai POST giống nhau rồi xác nhận hai response `201` là **chưa đủ**: cần kiểm tra số tác động thực sự trong database/provider, concurrency và TTL.

| Tình huống | Kết quả cần chứng minh |
|---|---|
| Key mới, request hợp lệ | Một idempotency record + một payment/operation được tạo |
| Retry cùng key + nội dung + cùng tenant sau hoàn tất | Replay cùng business result; không charge thêm |
| Retry khác whitespace/thứ tự key JSON | Theo quy tắc fingerprint đã công bố |
| Retry cùng key nhưng `amountMinor` khác | Trả lỗi mismatch, không sửa/charge khác |
| Retry cùng key nhưng `orderId` khác | Trả lỗi mismatch, không tham chiếu đơn sai |
| Retry cùng key nhưng body khác trường `null`/vắng mặt | Không bị chuẩn hóa sai nếu ngữ nghĩa khác |
| Hai request cùng key đồng thời, giống payload | Chỉ một worker thực hiện effect; request còn lại chờ/replay |
| Hai request cùng key đồng thời, khác payload | Một request có thể được reserve; request kia mismatch, không có hai effect |
| Request đầu commit xong nhưng response mất | Retry đọc record/ledger, không thực thi lại |
| Crash sau reserve, trước nghiệp vụ | Recovery không giữ stuck record vĩnh viễn |
| Crash sau business commit, trước result record | Reconcile phát hiện business effect và không gọi provider lần hai |
| Crash sau result commit, trước HTTP response | Retry trả saved result |
| Lease hết hạn nhưng worker cũ tỉnh lại | Fencing/version ngăn worker cũ ghi đè |
| Retry với token vừa refresh | Không bị mismatch chỉ vì access token mới; quyền hiện tại vẫn được kiểm tra |
| User bị thu hồi quyền sau success | Không lộ result nhạy cảm chỉ vì key đúng |
| Cùng key tại hai tenant khác nhau | Namespace cách ly; không replay dữ liệu tenant khác |
| Cùng key tại hai operation khác nhau | Theo namespace policy, không trộn kết quả |
| Cùng key khác Content-Type/API version | Theo quy tắc fingerprint, không diễn giải sai body |
| Client tự tạo key quá dài/sai ký tự | Lỗi validation, không làm phình storage |
| Request còn `IN_PROGRESS` | Client nhận trạng thái/409/202 theo contract, không chạy lại effect |
| Terminal failure sau business denial | Hành vi lưu/replay theo policy, không biến thành success bất ngờ |
| Lỗi `500` chưa rõ provider side effect | Giữ unknown/reconcile, không suy ra thất bại |
| Record terminal chưa hết TTL | Replay đúng trong thời gian cam kết |
| Hết TTL nhưng business intent vẫn tồn tại | Không tạo trùng trái chính sách business uniqueness |
| Cleanup đang chạy trong khi retry | Không làm hai worker cùng reserve một key còn hiệu lực |
| Multi-region nhận cùng key đồng thời | Không double effect dù replication trễ |
| Response lưu chứa header động | Không replay token/cookie/URL hết hạn trái policy |
| Kết quả chứa dữ liệu cá nhân | Kiểm tra retention, encryption, audit và phân quyền khi replay |
| Rate limit và replay storm | Không gây quá tải, client nhận hướng dẫn backoff |

### 25.1. Kiểm thử bằng curl

Dùng credential thử nghiệm, cùng key và cùng body:

```bash
curl -i --max-time 15 \
  -H 'Authorization: Bearer <test_token>' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: checkout-order-771-v1' \
  --data '{"orderId":"ord_771","amountMinor":250000,"currency":"VND"}' \
  'https://api.example.test/v1/payments'
```

Gửi lại **đúng request** với cùng key, quan sát resource ID, response và số payment thực tế. Sau đó thử **cùng key nhưng `amountMinor` khác** trong môi trường test:

```bash
curl -i --max-time 15 \
  -H 'Authorization: Bearer <test_token>' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: checkout-order-771-v1' \
  --data '{"orderId":"ord_771","amountMinor":350000,"currency":"VND"}' \
  'https://api.example.test/v1/payments'
```

`example.test` là miền ví dụ, không phải dịch vụ thanh toán thật. Không thực hiện bài test này bằng tiền thật hoặc tài khoản production. **Status 201/422 một mình không chứng minh tránh double charge**: phải đối chiếu business store, external provider stub và audit.

## 26. Bài tập tình huống: thanh toán gián đoạn và thay đổi giỏ hàng

Một ứng dụng giao đồ ăn có `POST /v1/payments`, nhận `Idempotency-Key`, order ID, số tiền và currency. Hiện trạng:

- Client sinh key khi người dùng nhấn “Thanh toán”, nhưng sau timeout lại sinh key mới.
- Server lưu key trong RAM của một pod, không đồng bộ sang pod khác.
- Code server kiểm tra `key exists` rồi trả kết quả cũ **mà không kiểm tra amount**.
- Payment provider có API idempotency riêng, giữ key theo policy của họ trong một khoảng hữu hạn.
- Server ghi payment và idempotency result ở **hai lần commit riêng**, không có reconciliation.
- Bảng key có TTL 24 giờ tính từ `createdAt`; cleanup xóa cả record đang chạy.
- Người dùng có thể sửa giỏ hàng sau khi bấm thanh toán, gửi lại cùng key với amount mới.
- Một request khác từ tenant B vô tình dùng trùng key với tenant A.
- Bộ phận hỗ trợ muốn lưu mọi request/response kèm bearer token “để debug dễ”.
- Một job sau 3 ngày tự gửi lại request thanh toán nếu không nhận `201`.

### Câu hỏi

1. Chỉ ra tối thiểu **tám lỗi thiết kế** theo nhóm client, namespace, fingerprint, lưu kết quả, TTL, bảo mật và xử lý đồng thời.
2. Client nên sinh/lưu key khi nào và giữ key nào khi retry sau timeout?
3. Nếu cùng key có amount đổi do sửa giỏ hàng, server nên trả gì? Vì sao không được tự thực thi số tiền mới?
4. Kho key cần primary/unique key theo những trường nào?
5. Làm sao ngăn hai pod cùng chạy một payment khi request đến đồng thời?
6. Nếu provider charge thành công nhưng server crash trước khi lưu result, cần recovery ra sao?
7. TTL 24 giờ tính từ `createdAt` có nhược điểm gì nếu payment bị treo lâu?
8. Khi job gửi lại sau 3 ngày và key đã hết hạn, lớp nào ngăn charge trùng?
9. Nên lưu response nguyên hay chỉ resource reference? Quyết định dựa trên cam kết replay và privacy nào?
10. Đề xuất ít nhất **mười contract tests**, có kiểm tra cả payment provider stub và business ledger.

### Gợi ý giải quyết

- **(1)** Key mới sau timeout, cache local RAM, không fingerprint, commit không nguyên tử, không reconciliation, cleanup nhầm IN_PROGRESS, tenant scope thiếu, log token/PII, replay sau TTL và giỏ hàng đổi là những rủi ro rõ ràng.
- **(2)** Client tạo key trước request đầu, gắn với payment intent đã chốt và giữ nguyên khi retry ý định đó.
- **(3)** Trả lỗi mismatch như `422` hoặc `409` theo contract, không charge amount mới dưới key cũ. Muốn thanh toán số tiền mới cần intent được chấp thuận và key mới, vẫn chịu ràng buộc nghiệp vụ.
- **(4)** Khóa theo namespace như `(tenantId, clientId, operation, idempotencyKey)` lấy từ danh tính đáng tin cậy.
- **(5)** Reserve atomically với unique constraint/conditional insert; request khác không thực hiện effect, dùng lease/fencing/recovery khi có nhiều worker.
- **(6)** Dùng provider key ổn định, transaction reference và reconciliation; không tự gọi charge mới khi outcome unknown.
- **(7)** TTL từ lúc tạo có thể hết khi request vẫn chạy; cần phân biệt lease/recovery với retention của terminal result.
- **(8)** Business payment intent uniqueness/ledger và chính sách provider; key cache đã hết hạn không đủ chống trùng.
- **(9)** Lưu status/body/Location khi cần replay đúng, hoặc ref + kết quả bất biến; loại token, PII thừa, header động và đặt TTL phù hợp.
- **(10)** Test cùng key/same body, same key/different amount, concurrency hai pod, crash windows, cross-tenant, auth revoked, fingerprint canonicalization, TTL, 500 unknown, log privacy và provider idempotency.

**Bài tập mở rộng:** Thiết kế một bảng idempotency record, viết transaction pseudocode và trình bày hai sơ đồ sequence: (a) response mất sau commit; (b) provider charge xong nhưng server crash. Với mỗi sơ đồ, chỉ rõ **điểm có bằng chứng kết quả** và điều kiện cho phép retry mà không tạo charge thứ hai.

## 27. Checklist trước khi công bố hợp đồng idempotency

- [ ] Đã xác định thao tác nào cần key, ai sinh và lưu key.
- [ ] Namespace key được ràng buộc với tenant, client/workload và operation theo policy.
- [ ] Key không được dùng như credential hoặc tài nguyên ID.
- [ ] Request fingerprint có quy tắc chuẩn hóa, trường có ý nghĩa, version rõ ràng.
- [ ] Same key/different payload bị từ chối, không thực hiện tác động mới.
- [ ] Same key/same payload/COMPLETED được replay theo response contract.
- [ ] IN_PROGRESS được xử lý bằng một quyết định rõ (409/202/status) và không chạy hai lần.
- [ ] Kho kết quả bền vững, có unique constraint/atomic reserve trên toàn phạm vi cần thiết.
- [ ] Có transaction phù hợp để đồng bộ business commit với idempotency result khi có thể.
- [ ] Side effects ngoài transaction có provider idempotency, reference và reconciliation.
- [ ] Lease/stuck state, crash windows và fencing được thiết kế.
- [ ] TTL có mốc bắt đầu, thời gian giữ tối thiểu và trạng thái được dọn rõ.
- [ ] Cleanup không xóa record đang xử lý hoặc business ledger cần giữ.
- [ ] Sau TTL, business uniqueness/ledger vẫn chặn tác động trùng trái chính sách.
- [ ] Stored result gồm đúng status/body/headers/ref cần để replay, không lưu token/PII thừa.
- [ ] Authorization/tenant isolation vẫn được kiểm tra khi replay.
- [ ] HTTP error contract rõ cho missing key, mismatch, in-progress, rate limit và unknown.
- [ ] Client có cách hỏi kết quả sau timeout, không suy ra “không nhận response = chưa thực hiện”.
- [ ] Retry có giới hạn/backoff và không dùng key mới cho cùng intent.
- [ ] Multi-instance/multi-region concurrency được kiểm thử thay vì giả định database cache sẽ tự xử lý.
- [ ] Có metric về replay/mismatch/unknown, audit business và retention theo bảo mật.
- [ ] Contract tests kiểm tra side effects thực tế, không chỉ HTTP status.

## 28. Ghi nhớ

**Idempotency không chỉ là nhận một chuỗi header.** Để chống tác động trùng khi client retry, API phải ràng buộc **khóa + phạm vi + fingerprint request + trạng thái xử lý + kết quả lưu**, cùng cơ chế tranh chấp đồng thời và phục hồi sau lỗi.

- **Cùng khóa, cùng nội dung, đã hoàn tất:** trả lại kết quả theo hợp đồng và không chạy nghiệp vụ lần nữa.
- **Cùng khóa, cùng nội dung, đang xử lý:** không cho hai worker cùng thực hiện; trả trạng thái chờ hoặc lỗi có thể phục hồi.
- **Cùng khóa, khác nội dung:** từ chối rõ ràng; không gán giao dịch cũ cho dữ liệu mới.
- **Khóa hết hạn:** cam kết replay có thể kết thúc, nhưng hiệu ứng nghiệp vụ cũ vẫn tồn tại; cần uniqueness/ledger/reconciliation để tránh hành động trùng nguy hiểm.

Một hệ thống đáng tin cậy phải xử lý đúng các **cửa sổ mất response và crash** — đặc biệt khi nghiệp vụ đã commit nhưng kết quả idempotency chưa kịp lưu. Kho kết quả, TTL, fingerprint, transaction/outbox, policy bảo mật và giao ước lỗi là các phần của **hợp đồng tích hợp API**, chứ không chỉ là cấu hình cache. Những điều khoản đó giúp các hệ thống retry an toàn, xử lý đồng thời và tiếp tục hoạt động sau sự cố mà vẫn bảo toàn tính đúng đắn.

**Tài liệu tham khảo:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (idempotent methods, retry, conditional requests và status); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (cấu trúc lỗi); [RFC 8785 — JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785) (canonical JSON); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (phân biệt cache HTTP với idempotency result store); [RFC 7232/RFC 9110 — HTTP Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110) (`If-Match`, `If-None-Match`); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (mô tả header và response); [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530) (kiểm tra digest nếu có request/file bytes).
