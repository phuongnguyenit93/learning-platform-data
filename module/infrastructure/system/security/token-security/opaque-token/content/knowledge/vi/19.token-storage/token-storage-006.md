# Mã hóa dữ liệu lưu: bảo vệ opaque token và metadata trong hệ thống OAuth 2.0

**Mã hóa dữ liệu lưu** (*encryption at rest*) là lớp bảo vệ giúp giảm nguy cơ lộ dữ liệu khi một bên không được phép đọc được bản sao cơ sở dữ liệu, ổ đĩa, snapshot hoặc backup. Đối với hệ thống sử dụng **opaque access token**, câu hỏi không chỉ là “có bật mã hóa database hay chưa?” mà là: **những bí mật nào thực sự cần lưu, ai có quyền giải mã, cần tra cứu token bằng cách nào, và điều gì xảy ra khi khóa hoặc dịch vụ mã hóa gặp lỗi?**

Một opaque access token có thể chỉ là một **handle ngẫu nhiên không tự mô tả đối với Resource Server (RS)**. Tuy nhiên, Authorization Server (AS) có thể lưu trạng thái, scope, audience, thời hạn, grant và subject liên quan. Ngoài AS, **Backend for Frontend (BFF)** hoặc confidential client có thể cần lưu access token và refresh token để gọi API thay người dùng. Mỗi vị trí lưu có yêu cầu bảo vệ khác nhau.

Bài thuộc chương **Token storage** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Nội dung kết nối mã hóa dữ liệu lưu với quản lý opaque token trong OAuth 2.0, **introspection**, scope, audience, expiration, revocation, caching, khả năng chịu lỗi, đồng thời so sánh hợp lý với JWT access token.

> **Nguyên tắc cốt lõi:** **Đừng mã hóa một giá trị chỉ để có thể so sánh bằng nhau nếu không cần giải mã nó.** Với opaque token ngẫu nhiên entropy cao mà AS chỉ cần tra cứu sự tồn tại, **fingerprint một chiều có khóa** có thể phù hợp hơn lưu raw token ở dạng mã hóa. **Khi ứng dụng cần lấy lại token gốc** — ví dụ BFF phải gửi bearer token đến RS hoặc dùng refresh token tại token endpoint — cần **mã hóa có xác thực**, quản lý khóa đúng cách và hạn chế quyền giải mã.

## 1. “Dữ liệu lưu” gồm những loại nào?

Trước khi chọn thuật toán, phải phân loại dữ liệu và thao tác cần thiết.

| Dữ liệu | Ví dụ | Ai cần truy cập? | Có bắt buộc phải giải mã? |
|---|---|---|---|
| **Opaque access token gốc** | `opq_s8Qx4...` | Client/BFF để gửi RS; AS có thể chỉ cần tra cứu | **BFF cần** nếu tái sử dụng token; **AS thường không cần** nếu dùng fingerprint lookup |
| **Fingerprint token** | `HMAC-SHA-256(k, token)` | AS để tìm bản ghi | Không; dùng so khớp một chiều |
| **Refresh token gốc** | `rft_j7Kp2...` | Client/BFF để xin access token mới | BFF cần; AS có thể chỉ cần fingerprint khi xác minh token nhận vào |
| **Metadata token** | `sub`, `client_id`, `scope`, `aud`, `exp` | AS, RS qua introspection theo quyền | Một số trường có thể cần đọc để đánh giá quyền |
| **Trạng thái thu hồi** | `status=revoked`, `revoked_at` | AS khi introspect/revoke | Cần kiểm tra nhanh; không nhất thiết phải mã hóa từng trường |
| **Client secret / private key** | Credential client hoặc khóa ký JWT assertion | Client/AS theo vai trò | Tùy cơ chế; secret so sánh có thể lưu dạng verifier, private key cần bảo vệ và sử dụng |
| **Session ID và session metadata** | `sess_...`, reference tới token | BFF và session service | Session ID để tra cứu có thể lưu fingerprint; token reference phải được kiểm soát |
| **Backup, snapshot, cache, log** | Bản sao DB hoặc object lưu vết | Ops, storage service, observability | Nên giảm tối đa dữ liệu bí mật; bảo vệ tương đương hoặc nghiêm ngặt hơn nguồn |

Cần phân biệt **nơi chứa dữ liệu có thể bị lộ** với **nơi ứng dụng cần lấy dữ liệu ra để thực hiện công việc**. Nếu một BFF bắt buộc phải đọc access token gốc từ kho để gắn vào header `Authorization`, mã hóa ở trạng thái lưu chỉ giúp bảo vệ một phần vòng đời. Khi token được giải mã trong bộ nhớ, nó vẫn là bearer credential nhạy cảm.

## 2. Ba câu hỏi trước khi mã hóa

Với mỗi trường dữ liệu, hãy hỏi:

1. **Có cần giữ giá trị gốc hay không?** Nếu chỉ cần so sánh token nhận vào với bản ghi đã phát hành, có thể dùng fingerprint an toàn.
2. **Ai phải đọc được giá trị gốc?** Nếu BFF cần dùng refresh token, chỉ workload BFF có thẩm quyền mới được gọi decrypt; worker khác không nên nhận quyền tương đương.
3. **Kẻ tấn công nào nằm trong phạm vi phòng vệ?** Mã hóa có thể giúp chống lộ snapshot/database, nhưng không tự ngăn attacker đã chiếm ứng dụng có quyền gọi dịch vụ giải mã.

### Threat model tối thiểu

| Sự cố | Mã hóa dữ liệu lưu có giúp không? | Cần thêm gì? |
|---|---|---|
| Kẻ tấn công lấy bản sao backup DB nhưng **không có khóa** | **Có**, nếu backup chứa ciphertext và khóa được bảo vệ tách biệt | Mã hóa có xác thực, quản lý khóa và phân quyền backup |
| Nhân viên có quyền đọc bảng token nhưng không có quyền decrypt | **Có** đối với field được mã hóa ở tầng ứng dụng | Quyền tối thiểu, giám sát decrypt và chống truy cập khóa trái phép |
| Kẻ tấn công chiếm máy BFF đang có quyền decrypt refresh token | **Giới hạn**; ứng dụng có thể bị lợi dụng để giải mã | Hardening runtime, least privilege, detection, token binding/rotation |
| Kẻ tấn công đọc log chứa `Authorization: Bearer ...` | **Không**, nếu log đã chứa raw token | Redaction và không thu thập token từ đầu |
| Kẻ tấn công sửa ciphertext hoặc tráo bản ghi | AEAD giúp **phát hiện sửa đổi** trong phạm vi bảo vệ | AAD gắn bản ghi/tenant, policy xác minh, backup integrity |
| Kẻ tấn công có quyền admin trên cả DB và KMS | Mã hóa có thể **không đủ** | Phân tách quyền, phê duyệt, audit, kiểm soát quản trị |
| Token bị dùng lại dù được lưu mã hóa | **Không** ngăn replay khi token đã lộ | Hạn dùng ngắn, audience/scope, revocation, sender constraint nếu hỗ trợ |

**Mã hóa dữ liệu lưu không phải một hệ thống phân quyền.** Nó giảm hậu quả của một số kiểu đọc/sao chép dữ liệu trái phép, không thay OAuth client authentication, RS token validation, authorization hoặc chống CSRF/XSS.

## 3. Mã hóa và băm/fingerprint: không dùng thay thế lẫn nhau

### Mã hóa có thể đảo ngược

Khi cần khôi phục giá trị gốc, một cơ chế mã hóa đúng cho phép chủ thể có khóa giải mã:

```text
plaintext_token --Encrypt(key, nonce, AAD)--> ciphertext + auth_tag
ciphertext + auth_tag --Decrypt(key, nonce, AAD)--> plaintext_token
```

Ví dụ BFF giữ refresh token để về sau gọi `grant_type=refresh_token`. Nó phải lấy lại giá trị gốc trong phạm vi được cấp phép. Vì vậy, **mã hóa có xác thực** là một phương án phù hợp.

### Fingerprint một chiều

Khi AS nhận một opaque token từ introspection request và chỉ cần tra cứu record, nó không nhất thiết cần lưu bản token gốc:

```text
token = secure_random_bytes(32)
fingerprint = HMAC_SHA256(lookup_secret, token)

token_store.put(
    fingerprint,
    {client_id, subject_id, scope, audience, exp, status}
)

return token_to_client_once(token)
```

Khi RS gửi token tới AS để introspect:

```text
received_token = request.form["token"]
fingerprint = HMAC_SHA256(lookup_secret, received_token)
record = token_store.find_by_fingerprint(fingerprint)
```

AS dùng fingerprint làm **khóa tra cứu** và xác minh metadata/status. Nó không cần giải mã token gốc vì token đó **không được lưu ở dạng có thể khôi phục**.

**HMAC không phải mã hóa.** HMAC fingerprint không thể dùng để khôi phục access token gốc. Nó là một cấu trúc tra cứu và giảm thiểu rủi ro rò bearer token qua database, với điều kiện token có entropy cao và khóa HMAC được bảo vệ.

### Khi nào dùng phương án nào?

| Mục tiêu | Cách thường phù hợp | Vì sao |
|---|---|---|
| AS so khớp token được gửi tới introspection | Fingerprint HMAC hoặc hash an toàn trên token ngẫu nhiên entropy cao | Không cần khôi phục bearer token |
| BFF lấy access token gốc để gọi RS | Mã hóa có xác thực | Phải khôi phục giá trị gốc |
| BFF giữ refresh token để xin token mới | Mã hóa có xác thực + quyền decrypt nghiêm ngặt | Refresh token là credential có khả năng sống lâu |
| Kiểm tra client secret nhận vào | Dạng verifier/hash phù hợp với cơ chế xác thực | Không nên lưu secret gốc chỉ vì muốn so sánh |
| Lưu private key để ký JWT client assertion | KMS/HSM hoặc mã hóa và kiểm soát việc sử dụng khóa | Workload cần chức năng ký nhưng không nhất thiết được xuất private key |
| Lưu metadata như email/subject/tenant | Tối thiểu hóa; mã hóa field nếu threat model yêu cầu | Metadata có thể nhạy cảm dù không phải credential |

**Không dùng mã hóa tất định hoặc AES-ECB để làm “khóa tìm kiếm” vì dễ triển khai.** Lộ mẫu bằng nhau và thiếu ràng buộc toàn vẹn là vấn đề. Với token random entropy cao, fingerprint một chiều có khóa và chỉ mục là giải pháp rõ nghĩa hơn.

## 4. Opaque token có cần lưu nguyên bản tại Authorization Server không?

**Không bắt buộc.** Cần phân biệt hai mô hình:

- **Reference opaque token:** AS tạo handle ngẫu nhiên, dùng metadata server-side và thường tra cứu theo fingerprint. Không nhất thiết lưu raw token.
- **Opaque tự chứa đối với RS:** AS có thể mã hóa hoặc bảo vệ payload nội bộ để chỉ AS giải mã/đánh giá. Lúc đó AS có thể ít lưu từng token hơn, nhưng **thu hồi trước hạn** thường cần trạng thái bổ sung.

Trong mô hình tham chiếu, một bản ghi nội bộ:

```yaml
token_record:
  token_fingerprint: "HMAC-SHA256-output"
  issuer: "https://auth.example.com"
  client_id: "orders-web"
  tenant_id: "tenant-7"
  subject_id: "user-123"
  scopes: ["orders:read"]
  audiences: ["https://api.example.com/orders"]
  issued_at: 1924988400
  expires_at: 1924992000
  status: "active"
  revoked_at: null
```

Đây là schema minh họa. **Không có trường raw `access_token`** vì AS có thể xử lý các request xác minh chỉ bằng fingerprint. Nếu metadata chứa thông tin cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm, cân nhắc field encryption phù hợp, nhưng vẫn cần **truy vấn được các khóa chỉ mục cần thiết** mà không mở rộng quyền decrypt không cần thiết.

### Vấn đề của token có entropy thấp

Nếu token được tạo bằng `userId + timestamp` hoặc chuỗi tăng dần, kẻ tấn công có thể suy đoán token. Hash hoặc HMAC **không sửa được việc token có thể đoán khi phát hành**. Token handle phải được tạo từ **CSPRNG**, với lượng ngẫu nhiên đủ mạnh và chính sách không trùng. Ví dụ 32 byte ngẫu nhiên có 256 bit entropy lý thuyết nếu nguồn ngẫu nhiên đạt yêu cầu; mã hóa Base64url không làm tăng entropy.

### Metadata vẫn cần được bảo vệ

Không có raw access token không có nghĩa database vô hại. Một bảng token có thể tiết lộ:

- Các client/tenant có hoạt động.
- Chủ thể và thời gian truy cập hệ thống.
- Scope được cấp, audience và cấu trúc API nội bộ.
- Grant/phiên đang sống và trạng thái thu hồi.
- Quan hệ giữa người dùng, thiết bị và ứng dụng.

Áp dụng **data minimization**, quyền đọc thích hợp, mã hóa ổ đĩa/backup và, khi cần, **field-level encryption** cho thuộc tính nhạy cảm. Không đẩy metadata dư thừa vào introspection response.

## 5. Mã hóa ở những tầng nào?

Có nhiều lớp mã hóa dữ liệu lưu, với phạm vi chống rủi ro khác nhau.

| Lớp | Ví dụ | Giúp chống | Không tự chống |
|---|---|---|---|
| **Full-disk/volume encryption** | Mã hóa volume của máy chủ | Mất ổ vật lý/snapshot thô tùy triển khai | DBA/app có quyền đọc DB qua hệ đang hoạt động |
| **Database TDE** | Transparent Data Encryption | Một số rủi ro lộ file DB, storage media và backup nếu cấu hình đúng | Query `SELECT` từ người có quyền hoặc app bị chiếm |
| **Application/field-level encryption** | Mã hóa riêng `refresh_token` trước khi ghi DB | Bên đọc DB không có quyền decrypt thấy ciphertext | Workload được quyền decrypt và bị chiếm |
| **Envelope encryption** | DEK mã hóa dữ liệu, KEK trong KMS bảo vệ DEK | Tách quyền khóa, thuận tiện quản lý khóa và rotation | Ứng dụng bị xâm nhập có quyền gọi decrypt |
| **Backup/object-store encryption** | SSE-KMS hoặc mã hóa phía ứng dụng với quản trị khóa | Bản sao ngoài DB chính | Log/source/key bị lộ, sai chính sách truy cập |
| **In-memory protection** | Giảm thời gian tồn tại plaintext, quyền tiến trình | Hạn chế một phần lộ dữ liệu runtime | Root/process compromise đầy đủ, memory dump không kiểm soát |

**Nên dùng bảo vệ nhiều lớp theo rủi ro.** Bật TDE hoặc volume encryption rất hữu ích, nhưng nếu mục tiêu là ngăn người chỉ có quyền đọc bảng lấy raw refresh token, **field-level encryption** với khóa tách quyền có thể phù hợp hơn.

### TDE có đủ cho refresh token không?

Giả sử ứng dụng lưu:

```sql
CREATE TABLE oauth_sessions (
  session_id TEXT PRIMARY KEY,
  refresh_token TEXT NOT NULL
);
```

Nếu DB đã bật TDE, khi query `SELECT refresh_token` qua quyền đọc hợp lệ, hệ quản trị DB vẫn trả **plaintext**. Nếu DB account hoặc một lỗi SQL injection bị lợi dụng, attacker có thể lấy token mà TDE không ngăn.

Nếu lưu `refresh_token_ciphertext` với AEAD ở tầng ứng dụng và chỉ BFF workload được phép dùng KMS decrypt, **quyền DB read đơn lẻ** không đủ để khôi phục refresh token. Nhưng nếu attacker kiểm soát chính BFF, tầng bảo vệ này có thể bị vượt qua thông qua việc gọi decrypt.

## 6. Mã hóa có xác thực: tại sao cần AEAD?

Một cơ chế **AEAD — Authenticated Encryption with Associated Data** vừa giữ bí mật dữ liệu vừa phát hiện sửa đổi ciphertext hoặc dữ liệu ngữ cảnh đã được xác thực.

Một lựa chọn phổ biến là **AES-256-GCM** trong thư viện đã được kiểm thử. Ngoài ra có thể có lựa chọn AEAD khác theo chính sách crypto và nền tảng. Điều quan trọng là **không tự thiết kế thuật toán mã hóa**.

Các thành phần:

| Thành phần | Vai trò | Quy tắc |
|---|---|---|
| **Plaintext** | Giá trị cần bảo vệ, ví dụ refresh token | Chỉ tồn tại trong bộ nhớ trong thời gian cần thiết |
| **DEK / encryption key** | Khóa mã hóa dữ liệu | Sinh bằng CSPRNG/được quản lý bởi KMS; không hardcode |
| **Nonce / IV** | Giá trị dùng cho một lần mã hóa | Phải **không lặp lại với cùng khóa** theo yêu cầu của thuật toán, đặc biệt AES-GCM |
| **AAD** | Dữ liệu ngữ cảnh được xác thực nhưng **không mã hóa** | Có thể gắn ciphertext với tenant, record ID, purpose và version |
| **Ciphertext** | Dữ liệu đã mã hóa | Có thể lưu trong DB |
| **Authentication tag** | Bằng chứng xác thực dữ liệu/AEAD | Bắt buộc kiểm tra khi giải mã; lỗi thì từ chối |

### Ví dụ logic

```text
plaintext = refresh_token
aad = encode_canonically(
    purpose="oauth-refresh-token",
    tenant_id="tenant-7",
    session_id="session-238",
    schema_version=1
)

nonce = secure_random_nonce_for_selected_aead()
(ciphertext, auth_tag) = AEAD.encrypt(DEK, nonce, plaintext, aad)

# Khi đọc:
plaintext = AEAD.decrypt(DEK, nonce, ciphertext, auth_tag, aad)

# Nếu tag sai / AAD khác / bản ghi bị tráo:
#   decrypt thất bại, không trả plaintext
```

Ví dụ không chỉ định nonce dài bao nhiêu vì **mỗi thuật toán và API có yêu cầu cụ thể**. Với **AES-GCM**, IV 96 bit là cấu hình phổ biến theo NIST SP 800-38D, nhưng phải kiểm soát **không tái sử dụng nonce với cùng key** và giới hạn số lần mã hóa theo chính sách thư viện/tiêu chuẩn.

**Đừng dùng AES-CBC không có xác thực hay “tự ghép AES + checksum”** cho token. Nếu dùng cơ chế mã hóa không tích hợp authentication tag, cần một cấu trúc encrypt-then-MAC được thiết kế và kiểm thử đúng; AEAD thường giảm nguy cơ lỗi tích hợp.

### AAD cần được thiết kế cẩn thận

AAD bảo vệ sự liên kết giữa ciphertext và một số thuộc tính. Ví dụ hai tenant có bản ghi `session-238`; nếu attacker sao chép ciphertext từ tenant A sang tenant B, **giải mã với AAD gắn tenant B sẽ thất bại** nếu AAD được đưa vào đúng cách.

Nhưng AAD:

- **Không được giữ bí mật** theo bản chất của AEAD.
- Không thay chính sách kiểm tra quyền tenant/session.
- Phải được mã hóa có cấu trúc **không nhập nhằng**; tránh nối chuỗi thiếu phân tách.
- Cần quản lý khi đổi record ID, di chuyển tenant hoặc cập nhật schema.
- Nếu field metadata trong DB được dùng để tạo AAD, phải bảo đảm chúng không bị attacker chỉnh để làm phát sinh luồng logic nguy hiểm.

## 7. Envelope encryption và Key Management Service

**Envelope encryption** dùng **data encryption key (DEK)** để mã hóa token và **key encryption key (KEK)** trong KMS/HSM để bảo vệ DEK. Một bản ghi có thể lưu ciphertext, nonce, tag và DEK đã được wrap, nhưng **không lưu plaintext DEK**.

```mermaid
flowchart LR
    A["BFF / token service"] -->|"Xin DEK hoặc key operation"| K["KMS/HSM<br/>Quản lý KEK"]
    K -->|"Wrapped DEK / quyền giải mã kiểm soát"| A
    A -->|"AEAD encrypt token bằng DEK"| E["Ciphertext + nonce + tag + AAD version"]
    E --> D[("Token DB / object store")]
    A -->|"DEK plaintext chỉ trong bộ nhớ giới hạn"| M["Crypto operation"]
```

Một luồng phổ biến:

1. Dịch vụ tạo DEK ngẫu nhiên hoặc nhận DEK theo cơ chế **GenerateDataKey** tương đương của KMS.
2. Dịch vụ dùng DEK để mã hóa refresh token bằng AEAD, có nonce mới và AAD phù hợp.
3. Dịch vụ lưu **ciphertext, nonce, tag, wrapped DEK, key identifier/version và metadata cần thiết**.
4. Khi cần dùng refresh token, dịch vụ đã được cấp quyền gọi KMS **unwrap/decrypt DEK**, rồi giải mã AEAD.
5. Plaintext token chỉ được sử dụng trong phạm vi gọi token endpoint, sau đó giảm thời gian tồn tại trong bộ nhớ theo khả năng runtime.

### Ví dụ record mã hóa

```json
{
  "record_id": "session-238",
  "tenant_id": "tenant-7",
  "secret_type": "oauth_refresh_token",
  "encryption": {
    "schema_version": 2,
    "algorithm": "AES-256-GCM",
    "key_id": "kms-key/oauth-token-prod",
    "key_version": "v3",
    "wrapped_dek_b64": "<wrapped-key-bytes>",
    "nonce_b64": "<nonce-bytes>",
    "ciphertext_b64": "<ciphertext-bytes>",
    "auth_tag_b64": "<tag-bytes>",
    "aad_version": 1
  },
  "expires_at": 1927590400,
  "revoked": false
}
```

**Đây là cấu trúc minh họa**, không phải JSON chuẩn của KMS hoặc RFC OAuth. Các giá trị placeholder không phải khóa/token thực. Một số SDK trả ciphertext và tag gộp chung; cần lưu đúng định dạng của thư viện.

### Không trao quyền decrypt cho mọi dịch vụ

Nên có **KMS IAM policy riêng** cho:

- **AS token service:** nếu thực sự cần mã hóa/giải mã những bí mật của AS.
- **BFF:** chỉ quyền decrypt bản ghi refresh/access token của ứng dụng mình.
- **Worker backup:** được sao chép ciphertext và backup nhưng **không tự nhận quyền unwrap khóa**.
- **Ops/DBA:** quản trị storage, schema và backup nhưng không mặc nhiên có quyền đọc plaintext credential.
- **Dịch vụ introspection:** nếu sử dụng fingerprint và metadata, có thể **không cần** quyền decrypt token gốc.

Phân chia quyền này giúp **giảm blast radius** khi lộ một loại tài khoản.

## 8. Khóa mã hóa quan trọng hơn việc ghi “AES-256” trong tài liệu

Mã hóa mạnh với khóa bị lộ vẫn thất bại. Thiết kế khóa nên làm rõ:

| Câu hỏi | Quyết định cần có |
|---|---|
| Khóa sinh ở đâu? | KMS/HSM hoặc CSPRNG đạt yêu cầu theo nền tảng |
| Ai có quyền sử dụng? | Workload identity cụ thể, least privilege, không dựa vào secret dùng chung toàn hệ thống |
| Có được xuất khóa không? | Ưu tiên key operation qua dịch vụ quản lý; hạn chế export private/master key |
| Khóa dùng cho mục đích nào? | Tách key cho HMAC lookup, AEAD token store và chữ ký nếu cần |
| Khóa thuộc môi trường nào? | Tách dev, staging, production và miền tenant nhạy cảm khi phù hợp |
| Khi nào rotate? | Theo rủi ro, chính sách nội bộ, vòng đời key, sự cố compromise |
| Làm sao decrypt bản ghi cũ? | Có key identifier/version và giai đoạn giữ khóa cũ có kiểm soát |
| Nếu KMS không khả dụng? | Không phát token hoặc dùng credential cũ khi không đủ bằng chứng/quyền; fail closed theo trường hợp |
| Khi xóa dữ liệu? | Hết hạn, retention, xóa bản ghi và khóa theo chính sách; xét backup/cache |
| Audit dùng khóa ra sao? | Log key operation, identity, result, purpose mà **không ghi plaintext token** |

**Không dùng cùng một secret cho mọi vai trò.** Ví dụ một khóa cho HMAC fingerprint, AES token store, ký session cookie và JWT sẽ làm tăng rủi ro tương quan và khiến rotation có tác động rộng. Tách khóa theo mục đích giúp kiểm toán và giới hạn ảnh hưởng.

### HMAC key khác DEK/KEK

```text
HMAC lookup key:
    tạo fingerprint một chiều, không decrypt được token

DEK:
    mã hóa / giải mã token của một record hoặc một nhóm phù hợp

KEK:
    bảo vệ DEK; thường được quản lý qua KMS

JWT signing key:
    ký/chứng minh tính xác thực; không tự dùng làm khóa mã hóa token store
```

Tách chức năng giúp tránh đưa một loại quyền vào service không cần dùng nó.

## 9. Rotation: xoay khóa không phải chỉ đổi một biến môi trường

Một hệ thống có hàng triệu session/token record. Nếu đổi KEK hoặc DEK không đúng cách, dịch vụ có thể **không giải mã được refresh token đang hoạt động**. Ngược lại, giữ khóa đã bị compromise quá lâu gây rủi ro.

### KEK rotation

Khi KMS hỗ trợ cơ chế quản lý version, một số nền tảng có thể **giải mã wrapped DEK cũ bằng key material version cũ** trong khi bản ghi mới dùng version mới. Cần kiểm tra chính xác hành vi của sản phẩm KMS.

Một kế hoạch thường có:

1. Tạo/enable key version mới và kiểm thử quyền KMS.
2. Cập nhật đường mã hóa record mới theo version mới.
3. Duy trì cơ chế giải mã record cũ **trong cửa sổ chuyển tiếp được phê duyệt**.
4. Rewrap DEK cũ khi cần, nếu nền tảng cho phép mà không giải mã toàn bộ token.
5. Đo lỗi decrypt, tỉ lệ record cũ, latency và chi phí KMS.
6. Vô hiệu khóa cũ chỉ sau khi xác nhận yêu cầu retention, backup/restore và access token/session đang sống.

### DEK rotation

Nếu thay **DEK mã hóa dữ liệu**, record có thể cần **giải mã bằng khóa cũ rồi mã hóa lại với khóa mới**, với nonce mới và AAD nhất quán. Nếu dùng một DEK riêng cho từng record, nhiều hoạt động rotation có thể được thực hiện bằng cách **rewrap DEK** khi chỉ muốn đổi KEK, giảm chi phí giải mã lại toàn bộ dữ liệu.

**Rewrap KEK và re-encrypt DEK không giống nhau.** Một hệ thống cần hiểu cấu trúc key hierarchy trước khi lập kế hoạch.

### HMAC lookup-key rotation

AS dùng `fingerprint = HMAC(key, token)` để tra cứu, nhưng **không lưu raw token**. Nếu đổi HMAC key, các record cũ không thể được tính fingerprint mới **chỉ từ fingerprint cũ**. Các phương án cần cân nhắc:

- Duy trì lookup bằng **key version** cũ cho tới khi token cũ hết hạn.
- Hỗ trợ song song một số key version và thử lookup theo cấu hình tin cậy, có giới hạn tải.
- Có kế hoạch chuyển đổi đặc thù nếu đã lưu thêm dữ liệu cho phép migration; không tự lưu raw token chỉ để tiện.
- Khi tất cả token dùng key cũ hết hạn và retention cho phép, loại key version cũ theo quy trình.

**Đây là khác biệt lớn giữa “xoay khóa mã hóa” và “xoay khóa fingerprint”**: fingerprint là một chiều, không thể re-encrypt nếu không có token gốc.

## 10. Thiết kế kho dữ liệu: truy vấn được mà vẫn bảo vệ bí mật

Một record mã hóa cần có **phần dùng để tìm bản ghi** và **phần dữ liệu bí mật**. Không phải mọi field phải mã hóa cùng cách.

Ví dụ:

```sql
CREATE TABLE oauth_bff_tokens (
  id                  TEXT PRIMARY KEY,
  tenant_id           TEXT NOT NULL,
  subject_ref         TEXT NOT NULL,
  client_id           TEXT NOT NULL,
  refresh_token_ct    BYTEA NOT NULL,
  refresh_nonce       BYTEA NOT NULL,
  refresh_tag         BYTEA NOT NULL,
  wrapped_dek         BYTEA NOT NULL,
  kms_key_id          TEXT NOT NULL,
  encryption_version  INTEGER NOT NULL,
  access_expires_at   TIMESTAMP,
  refresh_expires_at  TIMESTAMP,
  revoked_at          TIMESTAMP
);
```

Schema minh họa theo kiểu SQL PostgreSQL (`BYTEA`), không có nghĩa mọi DB dùng cú pháp này. Bảng vẫn chứa `tenant_id`/`client_id`/thời hạn **ở dạng đọc được** để hỗ trợ truy vấn, cleanup và policy; trường nhạy cảm `refresh_token_ct` được mã hóa.

### Metadata nào nên mã hóa?

Quyết định theo **mức độ nhạy cảm và nhu cầu truy vấn**:

- `scope`/`aud` có thể được xem là metadata bảo mật, dù thường không phải bí mật ngang access token.
- `sub`/email/tenant hoặc dữ liệu liên kết người dùng có thể chứa PII hoặc cấu trúc nội bộ.
- `exp`/`status` thường được tra cứu thường xuyên; mã hóa mỗi field có thể làm khó index/TTL và đẩy thao tác decrypt vào đường nóng.
- Có thể **tối thiểu hóa hoặc dùng ID tham chiếu**, không copy cả hồ sơ người dùng vào từng token record.

**Không mã hóa mọi cột rồi giải mã ở tất cả service** như một cách tăng bảo mật hình thức. Cần xác định ai truy vấn, ai có quyền decrypt và lựa chọn schema giảm rủi ro thực sự.

### Chỉ mục cho token lookup

Đối với AS reference-token store:

```text
lookup_key = HMAC_SHA256(lookup_secret, presented_access_token)
record = SELECT ... WHERE token_fingerprint = lookup_key
```

`token_fingerprint` có thể được đánh chỉ mục unique. Nếu record không có raw token, việc lộ bảng không tự cung cấp bearer token có thể dùng lại ngay. Tuy nhiên, attacker có quyền đọc bảng vẫn có thể biết metadata, nên vẫn cần bảo vệ DB và metadata.

### Không lưu raw token để “dễ debug”

Một sai lầm phổ biến là thêm cột `raw_access_token` hoặc log toàn bộ `Authorization` để truy vết. Khi cần correlation, có thể dùng:

```text
event_id + client_id + safe_token_fingerprint + timestamp
```

Fingerprint/log correlation phải có quyền truy cập thích hợp, tránh tạo chỉ số dùng theo dõi người dùng quá mức hoặc đưa token thẳng vào metric label. Không tự xuất ciphertext/khoá vào log để điều tra vì nó cũng là dữ liệu nhạy cảm.

## 11. Mã hóa ở client, BFF và Authorization Server khác nhau

### Authorization Server: có thể chỉ cần fingerprint

AS sinh opaque handle bằng CSPRNG, lưu fingerprint và metadata. Khi introspection, AS tìm bản ghi theo fingerprint, kiểm tra `active`, thời hạn, status, audience/scope và quyền caller. Nếu không cần khôi phục raw token, **đừng lưu bản có thể giải mã chỉ để tiện**.

### BFF: thường phải khôi phục access/refresh token

Browser giữ một **session cookie** (nên dùng `Secure`, `HttpOnly` và `SameSite` phù hợp). BFF giữ access/refresh token trong kho server-side được bảo vệ. Khi gọi API:

1. BFF xác minh session và chống CSRF cho thao tác nhạy cảm.
2. BFF lấy record token đúng session và đúng tenant.
3. BFF giải mã access token bằng quyền được cấp, giới hạn lifetime bộ nhớ.
4. BFF gửi `Authorization: Bearer <token>` tới đúng RS đã cấu hình tin cậy.
5. RS xác minh opaque token qua introspection hoặc cache còn hạn, kiểm tra scope/audience/quyền.

### Confidential client máy–máy

Dịch vụ sử dụng client credentials có thể **không cần lưu access token lâu dài**: giữ trong bộ nhớ cho đến khi gần hết hạn, rồi xin token mới. Nếu môi trường bắt buộc lưu qua restart, dùng kho bảo vệ phù hợp; không đưa raw token vào file config hay build artifact.

### Public browser/native client

Một SPA thuần không thể tự bảo vệ **khóa mã hóa đặt trong JavaScript**: attacker có quyền thực thi cùng origin có thể lấy hoặc sử dụng khóa, hoặc gọi code giải mã. Việc “mã hóa access token trước khi lưu localStorage rồi để key trong cùng ứng dụng” **không tạo ranh giới bảo mật đáng tin** trước XSS.

Ứng dụng native có thể dùng **OS secure storage** (Keychain/Keystore hoặc tương đương) khi cần lưu token giữa phiên. Tuy vậy, thiết bị bị xâm nhập hoặc runtime bị chiếm vẫn là rủi ro. Chọn môi trường lưu theo threat model.

### Luồng tổng quát

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant B as BFF
    participant K as KMS
    participant D as Encrypted Token Store
    participant R as Resource Server
    participant A as Authorization Server
    U->>B: Request + session cookie
    B->>D: Tìm session + token ciphertext
    D-->>B: Ciphertext, nonce, tag, wrapped DEK
    B->>K: Unwrap DEK với workload identity
    K-->>B: DEK theo quyền
    B->>B: AEAD decrypt trong bộ nhớ
    B->>R: Authorization: Bearer opaque access token
    R->>A: POST /introspect (khi cache miss)
    A-->>R: active, scope, aud, exp theo hợp đồng
    R->>R: Kiểm tra token và quyền tài nguyên
    R-->>B: Dữ liệu hoặc từ chối
    B-->>U: Response theo phiên
```

Sơ đồ không khuyến nghị gọi KMS trên **mọi request** bất kể tải; hệ thống có thể có cache khóa hoặc token trong bộ nhớ giới hạn theo chính sách. Nhưng cache plaintext làm tăng thời gian tồn tại bí mật trong RAM, cần đánh đổi giữa độ trễ và rủi ro.

## 12. Ví dụ mã hóa refresh token theo kiến trúc AES-GCM + KMS

Pseudocode sau minh họa cách phối hợp, **không phải thư viện mã hóa sản xuất**. Dùng SDK AEAD/KMS chính thức, nonce management và error handling thực tế.

```text
encrypt_refresh_token(record, raw_refresh_token):
    assert record.tenant_id is trusted
    assert raw_refresh_token is non_empty

    plaintext = UTF8(raw_refresh_token)
    dek_plaintext, dek_wrapped = KMS.generate_data_key(
        key_id=CONFIGURED_KEK,
        encryption_context={
            "purpose": "oauth-refresh-token",
            "tenant": record.tenant_id
        }
    )

    aad = canonical_encode({
        "purpose": "oauth-refresh-token",
        "tenant": record.tenant_id,
        "record_id": record.id,
        "schema_version": 2
    })

    nonce = crypto.secure_nonce_for_aes_gcm()
    ciphertext, tag = AES_GCM.encrypt(
        key=dek_plaintext,
        nonce=nonce,
        plaintext=plaintext,
        aad=aad
    )

    store_atomically({
        "record_id": record.id,
        "tenant_id": record.tenant_id,
        "ciphertext": ciphertext,
        "nonce": nonce,
        "tag": tag,
        "wrapped_dek": dek_wrapped,
        "kms_key_id": CONFIGURED_KEK,
        "schema_version": 2
    })

    discard_sensitive_buffers_when_possible(plaintext, dek_plaintext)
```

Đường giải mã:

```text
decrypt_refresh_token(record, trusted_session):
    require_session_owns_record(trusted_session, record)
    require_tenant_matches(trusted_session, record.tenant_id)
    require_refresh_use_allowed(record)
    require_not_expired_or_revoked(record)

    dek_plaintext = KMS.decrypt_data_key(
        wrapped_dek=record.wrapped_dek,
        expected_key_id=record.kms_key_id,
        encryption_context={
            "purpose": "oauth-refresh-token",
            "tenant": record.tenant_id
        }
    )

    aad = canonical_encode({
        "purpose": "oauth-refresh-token",
        "tenant": record.tenant_id,
        "record_id": record.record_id,
        "schema_version": record.schema_version
    })

    plaintext = AES_GCM.decrypt_and_verify(
        key=dek_plaintext,
        nonce=record.nonce,
        ciphertext=record.ciphertext,
        tag=record.tag,
        aad=aad
    )

    if verification_failed:
        alert_without_logging_plaintext()
        return ERROR_NO_TOKEN_EXPOSED

    return plaintext_to_authorized_token_endpoint_call_only()
```

### Điều pseudocode không thể làm thay bạn

- Quy định kích thước nonce, giới hạn thông điệp/khóa và cách sinh IV **theo SDK/tiêu chuẩn AES-GCM**.
- Đảm bảo token data và wrapped DEK được commit **nguyên tử**, không có record nửa chừng.
- Kiểm tra **encryption context của KMS** và AAD tầng AEAD; đây là hai cơ chế có thể được triển khai song song.
- Thiết kế xóa/giảm thời gian tồn tại của plaintext trong runtime có garbage collector; không hứa “xóa khỏi RAM ngay” khi nền tảng không bảo đảm.
- Hạn chế phản hồi lỗi: không để `decrypt failed` biến thành “cho phép dùng refresh token không kiểm tra”.
- Tách quyền decrypt theo tenant/record bằng IAM/authorization logic thích hợp; KMS context không tự thay kiểm tra session owner.
- Bảo vệ nonce/ciphertext/tag/metadata khỏi tráo bản ghi và kết hợp dữ liệu không nhất quán trong DB.

**Không mã hóa lại cùng plaintext với cùng DEK và cùng nonce.** Đối với AES-GCM, nonce reuse với cùng key là lỗi nghiêm trọng có thể phá bảo mật.

## 13. Cách xử lý expiry, TTL và thu hồi khi dữ liệu đã mã hóa

Mã hóa không thay đổi **vòng đời token**. Token vẫn có:

- `issued_at` / `iat` khi có.
- `expires_at` / `exp`.
- Trạng thái active/revoked.
- Quan hệ grant, refresh rotation và session.
- Audience, scope và issuer phù hợp.

### AS cần xác minh thời hạn cả khi DB record chưa bị xóa

```text
12:00  AS phát opaque token T, exp=12:10
12:10  T đã hết hạn => introspection active:false
12:13  Cleanup job mới xóa record T khỏi storage
```

Bản ghi được mã hóa vẫn nằm trong DB từ 12:10 đến 12:13 nhưng **không làm token còn hợp lệ**. TTL/cleanup chỉ là cơ chế dọn dữ liệu vật lý, không phải quy tắc cấp quyền.

### Revocation trên record mã hóa

Giả sử AS lưu `status=revoked` riêng khỏi ciphertext metadata. Khi introspection, AS vẫn phải kiểm tra trạng thái thu hồi từ **nguồn có thẩm quyền**, kể cả khi cached metadata trước đó báo active.

Nếu một số field quan trọng được mã hóa, phải đảm bảo logic cập nhật revocation **không bị phụ thuộc vào việc giải mã một blob lỗi rồi mặc định cho phép**.

### Thu hồi refresh token ở BFF

BFF có thể giữ refresh token ciphertext lâu hơn access token. Khi refresh token hết hạn hoặc bị thu hồi:

- Không dùng lại token đã bị đánh dấu revoked.
- Không cố làm mới bằng cách bỏ kiểm tra decrypt/expiry.
- Xóa hoặc vô hiệu token reference và session theo chính sách.
- Nếu cần logout toàn bộ thiết bị, phối hợp session store, AS revocation và cache RS.
- Audit sự kiện thu hồi mà không log raw refresh token.

### Retention và cryptographic erasure

Có thể xóa dữ liệu bằng việc loại key dùng để giải mã (**crypto erasure**) nếu thật sự không còn bản sao key hoặc khả năng decrypt. Nhưng khi còn **backup, bản copy DEK, cache plaintext hoặc version key phục hồi**, việc xóa một key hiện hành chưa chắc làm mọi bản sao dữ liệu không thể đọc.

**Không dùng crypto erasure như một lời hứa “xóa hoàn toàn ngay lập tức”** nếu không kiểm chứng đường backup/replication/key retention.

## 14. Metadata scope và audience cần có mặt khi RS kiểm tra quyền

Dù token đang nằm ở dạng mã hóa trong BFF hoặc metadata được bảo vệ tại AS, RS cần **bằng chứng tin cậy** khi xử lý request.

Introspection minh họa:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_q6N2p8...&token_type_hint=access_token
```

Phản hồi:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000
}
```

Theo **RFC 7662**, `active` là trường boolean cốt lõi, các metadata khác có thể tùy chọn theo AS và quyền caller. RS cần kiểm tra:

1. Response đến từ AS đã được cấu hình tin cậy và caller introspection được phép.
2. `active` đúng kiểu boolean `true`.
3. Issuer/tenant thuộc miền tin cậy của RS.
4. Audience cho phép **Orders API**.
5. Scope đúng thao tác, ví dụ `orders:read`.
6. Thời hạn token/metadata còn phù hợp.
7. Principal có quyền trên **order cụ thể**, không chỉ có scope tổng quát.

**Mã hóa metadata không giúp RS tự suy ra scope.** Nếu response `active:true` thiếu `scope` mà API yêu cầu, RS không được tự gán quyền chỉ vì BFF có session hoặc AS lưu ciphertext.

### JSON Web Token có khác không?

Với **JWT access token** được RS xác minh cục bộ, claims có thể nằm trong payload JWT đã ký; RS cần kiểm tra chữ ký, issuer, audience, lifetime và chính sách trước khi tin. **JWT ký thông thường không mã hóa payload**. Mã hóa JWT theo JWE là một cơ chế khác, không phải điều kiện bắt buộc của OAuth hoặc là giải pháp tự động cho mọi bài toán lưu token.

Dù là opaque hay JWT, nếu BFF **lưu raw token qua restart** thì cần thiết kế bảo vệ nơi lưu phù hợp. **Định dạng token** và **mã hóa dữ liệu lưu** là hai chiều kiến trúc độc lập.

## 15. Caching: nơi mã hóa thường bị bỏ sót

Tối ưu hiệu năng thường dẫn tới nhiều bản sao dữ liệu ngoài DB chính:

| Vị trí | Dữ liệu có thể xuất hiện | Rủi ro | Biện pháp |
|---|---|---|---|
| **Redis/session cache** | Access token, refresh token, metadata/session | Dump/replica/backup, key eviction, đọc trái phép | ACL, network isolation, persistence encryption, field encryption nếu cần, TTL |
| **Process memory** | Token sau decrypt, DEK trong memory, kết quả introspection | Core dump, RCE, memory scraping | Giới hạn cache, workload isolation, tránh debug dump có secret |
| **KMS DEK cache** | Data key plaintext cache ngắn | Workload bị chiếm có thể lợi dụng | TTL thấp, cache size có giới hạn, audit, least privilege |
| **Introspection cache ở RS** | `active`, scope, audience, principal metadata | Lộ PII, stale revocation, dùng chéo issuer/RS | Cache key theo ngữ cảnh, TTL, quyền truy cập |
| **Tracing/APM** | Request body/header/token response | Secret leakage ngoài DB | Scrub field, chặn capture payload, retention |
| **Backup/snapshot** | Record token, metadata, wrapped DEK | Bản sao tồn tại lâu hơn token | Mã hóa backup với quyền khóa tách biệt, retention, restore testing |
| **Temporary file/queue** | Bản copy token khi retry/export | Quên xóa, permission sai | Tránh lưu hoặc mã hóa và TTL, không đẩy token vào queue nếu không cần |

**Không thể nói “token được mã hóa at rest” nếu ứng dụng đồng thời ghi plaintext refresh token vào queue, cache snapshot hoặc log.** Phải kiểm kê **tất cả bản sao** và xử lý theo vòng đời.

### Cache introspection có thể không cần raw token

RS có thể dùng **fingerprint token kèm ngữ cảnh** làm cache key, và chỉ lưu metadata đã được xác minh:

```text
key = HMAC(
  rs_cache_key,
  unambiguous_encode(token, trusted_issuer, rs_identity, tenant, policy_context)
)
```

Không dùng `token` làm metric label. Khi AS thu hồi token, RS cache dương có thể chưa thấy trạng thái mới cho tới khi TTL hết hoặc nhận invalidation đáng tin cậy.

### Cache TTL và độ trễ thu hồi

```text
10:00:00  RS introspect T => active:true, cache 30 giây
10:00:08  AS revoke T
10:00:20  RS có thể còn dùng metadata cache T
10:00:30  Cache hết TTL
10:00:31  RS introspect lại => active:false
```

**Mã hóa cache không làm dữ liệu cache mới hơn.** Thu hồi và freshness phải được thiết kế bằng TTL/invalidation và nguồn trạng thái AS có consistency thích hợp. TTL dương không nên vượt `exp` đáng tin cậy; không mặc định dùng stale khi AS lỗi.

## 16. KMS/DB lỗi: không được biến sự cố giải mã thành quyền truy cập

Một hệ thống bảo mật phải phân biệt **lỗi giải mã/lưu trữ** với **token không hợp lệ**.

| Sự cố | Hành động hợp lý | Không được làm |
|---|---|---|
| BFF không kết nối được KMS để giải mã access token | Không gọi API khi chưa có credential hợp lệ; trả lỗi dịch vụ hoặc khôi phục theo chính sách | Tự chế Bearer token hoặc bỏ qua auth |
| BFF giải mã refresh token bị lỗi auth tag | Từ chối dùng token, cảnh báo tamper/record corruption | Trả plaintext rác, bỏ qua tag |
| DB token store AS timeout khi introspect | AS báo lỗi phụ thuộc; RS fail closed nếu không có cache còn hạn | AS mặc định `active:true` hoặc gán `active:false` như đã xác minh |
| KMS key version cũ bị xóa sớm | Không giải mã được record cũ; điều tra/khôi phục có kiểm soát | Tự giảm kiểm tra để giữ uptime |
| Redis eviction làm mất token/session | Xử lý cache miss theo nguồn có thẩm quyền; nếu không có thì từ chối | Mặc định session/token hợp lệ |
| Ciphertext bị tráo giữa tenant | AEAD/AAD hoặc kiểm tra quyền phải phát hiện và từ chối | Cố dùng token từ tenant khác |
| KMS trả 429 hoặc AS quá tải | Backoff, retry có giới hạn, circuit breaker | Retry vô hạn tạo bão phụ thuộc |
| Expiry của token đã qua | Dừng sử dụng token; làm mới qua grant hợp lệ nếu có | Dùng raw token đã decrypt chỉ vì giải mã thành công |

### Pseudocode fail closed

```text
get_access_token_for_api(session, expected_audience):
    if not session_is_valid(session):
        return DENY_SESSION

    token_record = load_token_record(session)

    if token_record unavailable:
        return DEPENDENCY_FAILURE

    if token_record.revoked or token_record.expired:
        return DENY_OR_REFRESH_BY_VALID_GRANT

    try:
        token = authenticated_decrypt(token_record)
    except KMSFailure:
        return DEPENDENCY_FAILURE
    except AuthenticationTagMismatch:
        return INTEGRITY_FAILURE

    if not authorized_token_for_audience(token_record, expected_audience):
        return DENY_WRONG_RESOURCE

    return TOKEN_FOR_TRUSTED_BACKCHANNEL_ONLY
```

**Giải mã thành công chỉ chứng minh ciphertext/tag hợp lệ dưới khóa và AAD đã chọn**, không chứng minh access token hiện vẫn `active` tại AS hoặc còn quyền ở RS.

### Độ sẵn sàng và chi phí KMS

Nếu BFF giải mã một record trên mỗi API request, KMS có thể trở thành nút nghẽn. Có thể:

- Tách thao tác unwrap DEK khỏi thao tác decrypt cục bộ.
- Dùng cache DEK/secret plaintext trong **phạm vi giới hạn**, chỉ khi threat model và SDK cho phép.
- Tận dụng session-token cache ngắn hạn để giảm decrypt lặp lại.
- Áp timeout, batching nếu phù hợp và bảo vệ rate limit.
- Chọn key hierarchy/region và quy trình failover KMS phù hợp dữ liệu.
- Đo số lượt decrypt, p95/p99 latency, error rate, cache hit, key version và chi phí.

Mọi tối ưu đều phải xét **mức độ bí mật tồn tại trong RAM** và khả năng thu hồi nhanh khi token/key bị compromise.

## 17. Logging, telemetry, audit và sao lưu

Một rò rỉ token có thể xảy ra chỉ vì log debug in nguyên form body của token endpoint:

```text
POST /oauth2/token
grant_type=refresh_token&refresh_token=rft_secret_actual_value
```

Hoặc vì API gateway ghi:

```text
Authorization: Bearer opq_actual_access_token
Cookie: __Host-session=sess_actual_session_id
```

**Phải loại bỏ hoặc che có kiểm soát**:

- `Authorization` header, `Cookie` và `Set-Cookie`.
- `access_token`, `refresh_token`, `client_secret`, `client_assertion` trong body.
- DEK plaintext, wrapped DEK hoặc KMS response nếu chứa thông tin khóa nhạy cảm.
- Ciphertext đầy đủ và AAD có PII, trừ khi có nhu cầu đặc biệt được thẩm định.
- Token trong URL/query, exception stack, APM traces, crash dump và metrics.

### Audit những gì?

Một audit event an toàn có thể ghi:

```json
{
  "event": "oauth_token_store.decrypt",
  "service": "orders-bff",
  "tenant_id": "tenant-7",
  "record_id": "session-238",
  "key_id": "kms-key/oauth-token-prod",
  "key_version": "v3",
  "result": "success",
  "request_id": "req-abc123"
}
```

Không ghi **plaintext token** vào audit. Giới hạn ai được xem log và retention, đặc biệt vì metadata vẫn có thể giúp tái dựng hành vi người dùng.

### Backup, disaster recovery và restore

Bảo vệ backup gồm hai phần:

1. **Bảo mật bản sao**: encryption, IAM, network, storage retention và không lưu secret gốc trong đường backup.
2. **Khả năng khôi phục khóa**: khi phục hồi sang vùng mới, có thể cần quyền dùng KMS key version đã mã hóa DEK cũ. Không được khôi phục DB nhưng mất khả năng decrypt, cũng không được copy master key vào chỗ không kiểm soát để “dễ restore”.

**Thử restore định kỳ** với dữ liệu kiểm thử và có xác minh policy. Nếu bài toán đòi hỏi xóa dữ liệu theo thời hạn, backup retention cần được tính cùng vòng đời khóa và dữ liệu.

## 18. So sánh mã hóa dữ liệu lưu với TLS, hash và JWT/JWE

| Cơ chế | Bảo vệ điều gì? | Không tự cung cấp điều gì? |
|---|---|---|
| **TLS** | Dữ liệu trên đường truyền giữa client–AS, BFF–RS, RS–AS, DB/KMS theo kết nối | Không mã hóa bản sao DB khi nghỉ |
| **TDE/full-disk encryption** | File/volume/storage ở trạng thái lưu theo phạm vi cấu hình | Không ngăn người có quyền query DB đọc plaintext |
| **Field-level AEAD** | Giá trị field đang lưu và phát hiện sửa đổi ciphertext/AAD | Không chống attacker chiếm workload có quyền decrypt |
| **HMAC fingerprint** | So khớp token một chiều mà không lưu raw token | Không giải mã/khôi phục token, không tự bảo vệ metadata |
| **JWT chữ ký số/JWS** | Toàn vẹn và nguồn ký của token sau xác minh | **Không mặc định giữ bí mật payload** |
| **JWE** | Mã hóa nội dung token theo hợp đồng của bên phát hành/nhận | Không tự thay chính sách lưu khóa, thu hồi hoặc kiểm tra audience/scope |
| **Session cookie `HttpOnly`** | Giảm JS đọc giá trị cookie | Không tự mã hóa DB, không chống hết CSRF/XSS |
| **mTLS/DPoP sender constraint** | Bổ sung bằng chứng bên gửi sở hữu khóa theo giao thức | Không thay mã hóa token at rest hoặc quyền trên tài nguyên |

Hai ví dụ:

- **Opaque token gốc lưu dạng plaintext trong BFF DB đã bật TDE:** có bảo vệ ở tầng storage nhưng người có quyền query DB có thể đọc raw token. Có thể cần field-level AEAD.
- **JWT ký số được BFF lưu bằng AES-GCM:** chữ ký giúp RS xác minh issuer/claims; AES-GCM giúp bảo vệ bản token ở DB. Hai lớp giải quyết hai nguy cơ khác nhau, không thay nhau.

**Không chọn JWT chỉ vì nghĩ sẽ khỏi cần lưu trữ.** Một AS vẫn có thể lưu refresh token, grant, audit; BFF vẫn có thể lưu access/refresh token. Và **opaque token không bắt buộc có DB chứa raw token**.

## 19. Tình huống thực tế: SaaS Orders BFF với nhiều tenant

Giả sử nền tảng có:

- AS tại `https://auth.example.com` phát opaque access token và refresh token.
- Browser truy cập `https://app.example.com` bằng session cookie.
- BFF gọi Orders API tại `https://api.example.com/orders`.
- Nhiều tenant, mỗi tenant có người dùng và quyền riêng.
- Access token sống 10 phút; BFF session sống tối đa 30 phút theo chính sách.
- Có yêu cầu thu hồi token sớm và đo độ trễ RS phát hiện revocation.

### Thiết kế đề xuất

**Tại AS:**

- Sinh opaque handle bằng CSPRNG, tránh token đoán được.
- Lưu **HMAC fingerprint** để lookup thay vì raw bearer token khi không cần khôi phục.
- Lưu metadata tối thiểu: `client_id`, subject, scope, audience, tenant, expiration, status, grant.
- Dùng mã hóa ổ đĩa/backup, quyền DB, cân nhắc mã hóa metadata nhạy cảm.
- Trả trạng thái qua introspection RFC 7662; lỗi DB không biến thành `active:true` hay `active:false` giả.

**Tại BFF:**

- Session cookie `__Host-session`, `Secure`, `HttpOnly`, `SameSite` phù hợp và chống CSRF.
- Raw refresh token **mã hóa AEAD** trong DB; wrapped DEK quản lý qua KMS.
- Nếu cần lưu raw access token qua restart, dùng bảo vệ tương tự, với TTL phù hợp.
- KMS identity chỉ cho workload BFF; per-record AAD gắn tenant và purpose.
- Không đưa raw token ra browser, log, session cookie hoặc queue không cần thiết.

**Tại RS:**

- Nhận Bearer token từ BFF qua TLS.
- Introspect qua AS tin cậy; kiểm tra `active`, issuer, audience, scope, thời gian và ACL.
- Cache dương ngắn theo chính sách, không quá `exp`.
- AS không khả dụng + cache miss → **không cấp quyền**.

### Một yêu cầu API đi qua các ranh giới

```text
Browser --session cookie--> BFF
BFF --load ciphertext--> DB
BFF --unwrap DEK--> KMS
BFF --decrypt access token--> BFF memory
BFF --Bearer access token over TLS--> Orders API
Orders API --introspection--> Authorization Server
Authorization Server --HMAC lookup--> Token store
Orders API --scope/audience/ACL decision--> response
```

**BFF có quyền giải mã token không có nghĩa API phải tin BFF vô điều kiện.** Orders API vẫn kiểm tra quyền trên tài nguyên. Ngược lại, **RS xác minh token thành công không có nghĩa BFF session cookie tự an toàn**: BFF còn phải chống CSRF và session hijacking.

## 20. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách xử lý |
|---|---|---|
| “Bật TDE rồi nên không cần bảo vệ refresh token field.” | DB query vẫn có thể trả plaintext | Dùng field-level AEAD khi threat model yêu cầu |
| “Đã mã hóa token nên không cần scope/audience.” | Mã hóa lưu trữ không cấp quyền API | RS xác minh token và policy |
| “Opaque token phải được lưu nguyên bản để introspect.” | Reference token có thể tra bằng fingerprint | Dùng HMAC lookup nếu không cần khôi phục |
| “Dùng hash để lưu refresh token tại BFF rồi giải hash khi refresh.” | Hash một chiều, không khôi phục được | BFF cần AEAD nếu phải lấy lại token gốc |
| “Cùng DEK + nonce AES-GCM có thể tái dùng cho nhiều record.” | Nonce reuse nguy hiểm | Đảm bảo nonce uniqueness theo AEAD |
| “AES-CBC có mã hóa nên không cần integrity check.” | Không phát hiện sửa đổi đúng cách | Ưu tiên AEAD hoặc cơ chế authenticated encryption đúng |
| “KMS key ID trong DB cho phép mọi service tự decrypt.” | Quyền KMS do IAM/policy quyết định | Least privilege, key separation |
| “Mã hóa mọi cột là an toàn nhất.” | Làm mọi service cần decrypt, tăng bề mặt rủi ro | Minimal metadata, truy vấn có kiểm soát và field encryption có mục tiêu |
| “Thay KEK đồng nghĩa đã thay DEK.” | Rewrap và re-encrypt là hai thao tác khác nhau | Thiết kế key hierarchy/version |
| “Xoay HMAC key rồi rehash record từ digest cũ.” | Fingerprint là một chiều | Dual lookup theo version hoặc chờ token cũ hết hạn |
| “Ciphertext giải mã được nghĩa là token vẫn active.” | Revocation/exp độc lập với encryption | RS/AS kiểm tra hiệu lực thực tế |
| “Xóa cookie lúc logout tự revoke access token.” | Cookie và token state do thành phần khác quản lý | Server session invalidation và AS revocation khi cần |
| “Mã hóa cache giúp phát hiện thu hồi nhanh.” | Encryption không cập nhật trạng thái cache | TTL/invalidation và theo dõi replication |
| “KMS outage thì cho phép token cũ không xác minh.” | Thiếu bằng chứng mới làm mở quyền | Fail closed theo ngữ cảnh |
| “Token đã mã hóa thì có thể log thoải mái.” | Log có thể chứa raw token trước/sau decrypt | Không thu thập secret, redaction toàn chuỗi |
| “Khóa và database cùng một role vẫn giảm rủi ro rất nhiều.” | Attacker đọc được cả ciphertext và khóa | Phân tách quyền, KMS audit và workload identity |

## 21. Checklist triển khai mã hóa dữ liệu lưu

- [ ] Đã liệt kê mọi vị trí chứa **access token, refresh token, session ID, metadata, bản sao cache, backup và log**.
- [ ] Phân biệt nhu cầu **tra cứu bằng nhau** với nhu cầu **khôi phục raw token**.
- [ ] AS reference-token store cân nhắc HMAC fingerprint thay vì lưu plaintext bearer token.
- [ ] Opaque token được tạo bằng CSPRNG có entropy đủ cao; không dùng ID/timestamp dễ đoán.
- [ ] Những field cần khôi phục raw token được bảo vệ bằng **AEAD** và quản lý khóa phù hợp.
- [ ] Không tự viết crypto primitive; dùng thư viện/SDK được kiểm thử và thuật toán được chấp nhận.
- [ ] Nonce/IV được sinh theo đúng yêu cầu của thuật toán, không tái sử dụng với cùng key.
- [ ] Dùng authentication tag và kiểm tra lỗi decrypt; không cho phép khi tag sai.
- [ ] AAD gắn đúng purpose, tenant, record ID và schema version khi phù hợp; encoding không nhập nhằng.
- [ ] KMS/KEK và DEK có phân quyền và mục đích rõ ràng; không hardcode key vào repo/config.
- [ ] Tách khóa HMAC lookup, AEAD token storage, signing và session theo mục đích.
- [ ] Đã lên kế hoạch KEK rotation, DEK re-encryption/rewrap và HMAC lookup-key migration.
- [ ] DB TDE/volume encryption và backup encryption được bật phù hợp; không dựa vào TDE để ngăn SQL read.
- [ ] Metadata nhạy cảm được tối thiểu hóa, hạn chế quyền đọc và mã hóa chọn lọc theo threat model.
- [ ] BFF/session store dùng cookie và server-side token protection; không đưa raw refresh token vào browser không cần thiết.
- [ ] Cache/session/process memory, queue, tracing và crash dump không lưu secret quá mức cần thiết.
- [ ] Có TTL và cleanup theo `exp`, session/grant lifetime và retention chính sách.
- [ ] Logout/revocation cập nhật nguồn trạng thái AS/BFF; đo độ trễ RS phát hiện qua introspection cache.
- [ ] RS kiểm tra `active`, issuer, audience, scope, thời hạn và quyền nghiệp vụ; không tin ciphertext decrypt thành công như quyết định quyền.
- [ ] Khi DB/KMS/AS lỗi hoặc thiếu bằng chứng token, đường xử lý **không cấp quyền** và phân loại lỗi đúng.
- [ ] Có audit KMS decrypt và metrics mà không log raw bearer token, refresh token, secret hay key material.
- [ ] Backup restore, key loss, key compromise và crypto erasure được diễn tập với phạm vi rõ.
- [ ] Có kiểm thử end-to-end cho dữ liệu mã hóa, tráo AAD/tenant, xoay khóa, expiry, revoke và fail closed.

## 22. Bộ kiểm thử cần có

| # | Tình huống | Kết quả mong đợi |
|---:|---|---|
| 1 | AS phát opaque access token ngẫu nhiên | Không thể đoán; có fingerprint/record theo policy |
| 2 | AS chỉ cần lookup token qua introspection | Không cần lưu raw token trong database |
| 3 | Tính HMAC cùng token/key | Fingerprint ổn định để tra cứu |
| 4 | Tính HMAC với key khác | Không trùng giá trị theo cấu trúc thông thường |
| 5 | Token không có trong AS store và lookup thành công | AS trả `active:false` theo ngữ cảnh |
| 6 | AS DB timeout | Không trả mặc định `active:true` hoặc `active:false`; báo lỗi phụ thuộc |
| 7 | BFF mã hóa refresh token, chỉ đọc DB | Không khôi phục được plaintext nếu không có khóa |
| 8 | BFF có KMS permission đúng, AAD đúng | Giải mã được token hợp lệ |
| 9 | BFF không có KMS permission | Decrypt bị từ chối, không lộ plaintext |
| 10 | Thay đổi một byte ciphertext | AEAD verification thất bại |
| 11 | Thay đổi authentication tag | Decrypt thất bại |
| 12 | Đưa ciphertext tenant A sang record tenant B | AAD/permission check khiến từ chối |
| 13 | AAD schema version không khớp | Decrypt thất bại hoặc quy trình migration rõ ràng |
| 14 | Tái sử dụng nonce với cùng DEK trong test safety | Test/cấu hình phát hiện hoặc chặn nguy cơ reuse |
| 15 | BFF không kết nối được KMS | Không xuất token, trả lỗi phụ thuộc và không chạy nghiệp vụ |
| 16 | KMS trả 429 | Retry/backoff có giới hạn, không bỏ xác thực |
| 17 | Xoay KEK, record cũ còn hợp lệ | Decrypt theo policy/key version chuyển tiếp |
| 18 | Xóa key version cũ trước khi migration xong | Test phát hiện lỗi decrypt và yêu cầu quy trình phục hồi |
| 19 | Xoay HMAC lookup key | Token cũ xử lý bằng key version đúng, không kỳ vọng rehash từ digest cũ |
| 20 | Token bản ghi đã hết `exp` nhưng chưa TTL cleanup | AS/RS từ chối token |
| 21 | Token đã revoke nhưng ciphertext vẫn còn trong DB | AS trả inactive; không coi còn record là active |
| 22 | BFF session bị revoke nhưng cookie vẫn được browser gửi | BFF từ chối ngay |
| 23 | Access token expire trong khi BFF session còn | Chỉ refresh qua grant hợp lệ hoặc từ chối |
| 24 | Introspection `active:true` nhưng thiếu scope cần thiết | RS không tự cấp quyền |
| 25 | Token active, đúng scope nhưng sai audience | RS từ chối |
| 26 | Token active, đúng audience/scope nhưng khác tenant | RS từ chối theo authorization policy |
| 27 | RS cache introspection đã hết TTL và AS timeout | Fail closed, không sử dụng stale mặc định |
| 28 | RS cache dương còn hạn và AS đã revoke | Đo cửa sổ phát hiện thu hồi, không giả định tức thời |
| 29 | Query SQL read với account không có KMS quyền | Không thấy raw refresh token nếu field AEAD được bảo vệ |
| 30 | Log token endpoint/HTTP client | Không lộ `Authorization`, refresh/access token hoặc DEK |
| 31 | Snapshot/backup token store được xuất | Bảo vệ ciphertext, quyền storage và key separation đúng |
| 32 | Restore backup với key version còn hợp lệ | Giải mã thành công theo quyền và dữ liệu kiểm thử |
| 33 | Restore DB nhưng thiếu KMS key | Fail closed, báo lỗi rõ, không dùng plaintext fallback |
| 34 | KMS decrypt từ workload không được phép | Bị từ chối và có audit event |
| 35 | DEK/secret cache quá TTL chính sách | Không dùng key/plaintext quá giới hạn đã đặt |
| 36 | BFF cố gửi token tới endpoint URL do user truyền | Không gửi bearer token; chỉ dùng destination được cấu hình |
| 37 | Chuyển session ciphertext giữa record ID khác | AAD hoặc policy chặn tráo record |
| 38 | Metadata token có email/PII không cần thiết | Test/lint schema ngăn trường dư hoặc bảo vệ theo chính sách |
| 39 | Token bị rò từ log dù DB đã mã hóa | Incident response phát hiện nguy cơ; encryption at rest không được coi là đủ |
| 40 | Thử bypass khi AEAD tag sai | Không có đường cấp quyền hay truy cập tài nguyên bảo vệ |

Bộ test cần bao gồm **assertion không có side effect**: khi decrypt, introspection hoặc policy thất bại, không gọi API được bảo vệ với credential không hợp lệ, không ghi thay đổi nghiệp vụ và không lộ token trong phản hồi.

### Kịch bản tích hợp Given–When–Then

```text
Given:
  BFF holds a refresh-token record encrypted using AES-GCM
  AAD binds the record to tenant-A and session-238
  Only the orders-bff workload can request KMS decrypt

When:
  A different tenant attempts to use the encrypted record
  or the ciphertext is modified before decryption

Then:
  BFF refuses to decrypt/use the token
  No OAuth refresh request is sent
  No protected Orders API action is performed
  Security event is recorded without plaintext token
```

## 23. Câu hỏi tự kiểm tra

**1. AS lưu opaque token dạng handle và chỉ cần so sánh khi introspection. Có bắt buộc lưu token gốc đã mã hóa không?**

**Đáp án:** Không. Nếu token ngẫu nhiên entropy cao, AS có thể lưu fingerprint một chiều như HMAC-SHA-256 để tra cứu và metadata/status; không cần lưu bản raw có thể giải mã.

**2. Vì sao BFF thường không thể chỉ lưu hash của refresh token?**

**Đáp án:** BFF cần lấy lại refresh token gốc để gửi đến AS token endpoint. Hash một chiều không thể khôi phục giá trị; cần một phương án lưu có thể khôi phục an toàn, thường là AEAD với quản lý khóa đúng.

**3. Database đã bật TDE. Điều này có ngăn tài khoản DB có quyền `SELECT` đọc refresh token plaintext không?**

**Đáp án:** Không mặc nhiên. TDE bảo vệ dữ liệu ở tầng file/storage, còn query qua DB có thể trả plaintext. Field-level AEAD với khóa ngoài DB giúp giảm rủi ro từ quyền DB read đơn lẻ.

**4. Tại sao AES-GCM phải kiểm soát nonce?**

**Đáp án:** Việc sử dụng lại nonce/IV với cùng khóa trong AES-GCM có thể gây phá vỡ bảo mật. Cần sinh và quản lý nonce đúng theo thư viện/tiêu chuẩn, không tái sử dụng cùng key.

**5. AAD có cần giữ bí mật không, và giúp gì trong token store nhiều tenant?**

**Đáp án:** AAD không cần bí mật; nó được xác thực cùng ciphertext. Gắn tenant/record ID/purpose trong AAD giúp phát hiện tráo ciphertext sang ngữ cảnh khác khi giải mã đúng quy trình. Vẫn cần kiểm tra quyền tenant/session riêng.

**6. Hệ thống xoay HMAC lookup key nhưng không lưu raw opaque token. Có thể tính fingerprint mới chỉ từ fingerprint cũ không?**

**Đáp án:** Không. Fingerprint một chiều không cho phép khôi phục token; cần dual lookup theo key version, đợi token cũ hết hạn hoặc phương án migration đã được chuẩn bị.

**7. BFF giải mã access token thành công. Orders API có được phép bỏ introspection không?**

**Đáp án:** Không chỉ vì decrypt thành công. RS vẫn phải xác minh token qua AS/cơ chế tin cậy, kiểm tra issuer, audience, scope, thời hạn, revocation và quyền nghiệp vụ.

**8. AS đã thu hồi token, nhưng RS còn cache `active:true` trong 20 giây. Mã hóa cache có làm RS phát hiện thu hồi ngay không?**

**Đáp án:** Không. Mã hóa chỉ bảo vệ bản sao lưu, không thay đổi độ mới trạng thái. Cần TTL/invalidation và consistency phù hợp mục tiêu thu hồi.

**9. Khi KMS không khả dụng, có được trả lại raw refresh token từ bản sao debug để giữ uptime không?**

**Đáp án:** Không. Một bản sao plaintext debug là lỗ hổng; cần xử lý lỗi dịch vụ và không cấp quyền/không refresh khi thiếu credential hợp lệ, trừ phương án recovery an toàn đã được thiết kế rõ.

**10. Xóa KMS key hiện tại có chắc chắn xóa mọi dữ liệu token đã mã hóa?**

**Đáp án:** Không chắc nếu key version/backup/cached DEK/plaintext vẫn còn, hoặc dữ liệu được lưu ở nơi khác. Crypto erasure phải kiểm chứng toàn bộ key hierarchy, bản sao và retention.

## Ghi nhớ

**Mã hóa dữ liệu lưu là một phần của bảo vệ vòng đời OAuth token, không phải cơ chế xác thực hoặc phân quyền.** Với **opaque reference token**, AS thường chỉ cần **HMAC fingerprint để lookup**, không cần lưu raw bearer token. Với **BFF/confidential client** phải khôi phục access/refresh token, hãy dùng **AEAD có xác thực**, khóa được quản lý qua **KMS/HSM** khi phù hợp, AAD ràng buộc đúng tenant/record và quy trình rotation có kiểm soát.

Bảo vệ toàn bộ **database, cache, process memory, backup, log và telemetry**; phân quyền decrypt theo workload, không sử dụng một khóa cho mọi mục đích. **TDE không thay field encryption**, và **encrypt thành công không chứng minh token còn active**. Resource Server vẫn phải xác minh opaque token qua introspection khi cần, kiểm tra scope, audience, thời hạn, revocation và quyền trên tài nguyên. Khi thiếu dữ liệu, khóa hoặc AS để xác minh, cần **fail closed** thay vì mặc định cấp quyền.

**Tài liệu tham khảo:** [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068); [NIST SP 800-38D — Galois/Counter Mode (GCM)](https://csrc.nist.gov/pubs/sp/800/38/d/final); [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final); [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html); [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).
