# Nonce trong replay protection của OAuth 2.0 và opaque access token

> **Chương:** Replay protection  
> **Bài học:** Nonce  
> **Bối cảnh:** OAuth 2.0 dùng opaque access token; Authorization Server (AS) phát token và Resource Server (RS) có thể xác minh qua introspection theo RFC 7662. Các cơ chế chống phát lại cần được bổ sung khi threat model yêu cầu chứng minh người trình credential hoặc độ mới của một request.  
> **Mục tiêu:** Hiểu nonce là gì, phân biệt nonce với `jti`, `iat`, PKCE, `state` và ID Token nonce; biết thiết kế challenge-response, DPoP nonce theo RFC 9449, replay cache, hạn sử dụng, ranh giới AS/RS, và xử lý an toàn lỗi, retry, đa vùng.

## 1. Nonce là gì?

**Nonce** là một giá trị được dùng trong một ngữ cảnh giao thức để thể hiện **tính mới** hoặc ràng buộc một thông điệp với một thử thách. Tên gọi thường được giải thích là *number used once*, nhưng **ngữ nghĩa dùng một lần hay dùng nhiều lần tùy giao thức cụ thể**.

Một giao thức challenge-response có thể hoạt động như sau:

```text
Server tạo nonce N, gửi cho client.
Client tạo thông điệp/proof gắn N, ký bằng khóa riêng.
Server xác minh proof, rằng N đúng và còn trong cửa sổ được chấp nhận.
Server áp dụng thêm quy tắc chống phát lại theo giao thức.
```

Nonce hữu ích vì một proof hoặc thông điệp ký **có liên hệ với challenge mới do server chọn**; attacker khó lấy một proof chuẩn bị từ rất lâu trước rồi dùng vào một thời điểm bất kỳ.

Tuy nhiên, **nonce không tự chứng minh danh tính hoặc quyền truy cập**. Một chuỗi ngẫu nhiên trong header không phải bằng chứng sở hữu khóa. Nó chỉ có giá trị an ninh khi được **ràng buộc bằng mật mã** vào một proof đã được xác minh và được kiểm trong đúng ngữ cảnh.

Đối với **opaque bearer access token thông thường**, RFC 6750 **không yêu cầu client gửi nonce mỗi request**. Nếu attacker lấy được bearer token còn hiệu lực, thêm nonce tùy ý ở gateway không đủ để ngăn attacker trình lại token. Muốn ràng buộc với người trình, phải dùng giao thức sender-constrained phù hợp như DPoP hoặc mTLS và kiểm đủ proof.

## 2. Replay attack là gì?

**Replay attack (tấn công phát lại)** xảy ra khi một thông điệp, credential hoặc proof đã được sử dụng bị sao chép rồi gửi lại để đạt tác động mà giao thức không mong muốn.

Ví dụ đơn giản:

```text
Lần 1:
  Client -> Orders API: "Authorization: Bearer T"
  RS chấp nhận T nếu còn active và đủ quyền.

Lần 2:
  Attacker -> Orders API: "Authorization: Bearer T"
  Nếu T là bearer token bị lộ và còn hiệu lực:
    RS có thể chấp nhận lần 2.
```

Ba lớp phát lại cần phân biệt:

| Loại | Thứ bị phát lại | Rủi ro | Cơ chế phòng vệ phù hợp |
| --- | --- | --- | --- |
| **Bearer token replay** | Raw opaque access token | Người có token có thể giả người trình | TLS, chống lộ token, TTL, revoke, audience, sender-constrained token |
| **DPoP proof replay** | Một JWT proof được ký cho request | Proof có thể bị gửi lại tại cùng endpoint | `jti` replay detection, cửa sổ thời gian, nonce khi được yêu cầu, key binding |
| **Business request replay/duplicate** | `POST` thanh toán/tạo đơn | Tác vụ bị thực hiện lặp, kể cả khi proof mới hợp lệ | Idempotency key, transaction uniqueness và authorization nghiệp vụ |

Một nonce chỉ giải quyết được **phần replay mà giao thức đặt nó vào**. Nó không thay thế token validity, database transaction hay business idempotency.

## 3. Vì sao hệ thống opaque token vẫn cần hiểu nonce?

Opaque token có hai tính chất dễ gây nhầm:

- Chuỗi token thường là một **reference bí mật** không chứa claim đọc được.
- AS có thể quản lý trạng thái token và RS có thể kiểm `active` qua introspection.

Hai tính chất đó **không ngăn bearer replay**. Nếu attacker có đúng raw opaque access token T, AS có thể trả `active:true` cho T vì token vẫn còn hiệu lực; RS không tự biết ai là người trình T.

```mermaid
flowchart LR
    C[OAuth Client giữ opaque token T] -->|Bearer T| RS[Orders Resource Server]
    A[Attacker sao chép T] -.->|Bearer T| RS
    RS -->|Introspect T| AS[Authorization Server]
    AS -->|active=true, aud, scope| RS
```

Để giảm nguy cơ, có thể dùng **DPoP-bound opaque access token**:

1. Client có một cặp khóa bất đối xứng.
2. AS gắn access token với **public key thumbprint** của client.
3. Client trình token **và DPoP proof** ký bằng khóa riêng cho từng request.
4. RS kiểm proof, key binding, token hash, URI/method, thời gian, và quy tắc chống phát lại.
5. Khi RS cần độ mới do server kiểm soát, nó cấp thêm **DPoP nonce**.

Trong mô hình này, **access token vẫn có thể opaque**; chính **DPoP proof** là một JWT ký riêng cho request. Định dạng JWT của proof **không biến opaque access token thành JWT access token**.

## 4. Những giá trị tên gần giống nhưng không tương đương

| Giá trị | Nguồn phát hành | Mục đích | Có phải nonce DPoP? |
| --- | --- | --- | --- |
| **Server-provided DPoP nonce** | AS hoặc RS | Giới hạn độ mới/thời gian proof và chống pre-generation | **Có** |
| **`jti` trong DPoP proof** | Client | Định danh duy nhất của **một proof**, hỗ trợ chặn proof replay | **Không** |
| **`iat` trong DPoP proof** | Client | Thời điểm tạo proof; server xét cửa sổ thời gian | Không |
| **`ath` trong DPoP proof** | Client tính từ access token | Ràng buộc proof với access token được trình | Không |
| **OIDC ID Token `nonce`** | RP/client tạo trong authentication request | Liên kết ID Token với phiên xác thực OIDC | **Không** |
| **OAuth `state`** | Client/RP | Liên kết authorization response với request và chống CSRF khi áp dụng đúng | Không |
| **PKCE `code_verifier`/`code_challenge`** | Client | Ràng buộc authorization code exchange với client đã khởi tạo | Không |
| **Idempotency-Key** | Client theo API nghiệp vụ | Tránh tạo thanh toán/đơn trùng khi retry | Không |
| **Opaque access token** | AS | Credential truy cập RS; có thể sender-constrained | Không |

Không đặt tên mọi giá trị ngẫu nhiên là `nonce` rồi dùng chung một nơi lưu. Mỗi giá trị có **ngữ nghĩa, issuer, receiver, lifetime và cách xác minh** khác nhau.

## 5. Nonce có phải luôn dùng một lần?

**Không.** Đây là điểm đặc biệt quan trọng khi học RFC 9449.

Trong một giao thức challenge-response tự thiết kế, server **có thể** yêu cầu một nonce chỉ được chấp nhận đúng một lần, rồi đánh dấu `consumed`. Nhưng RFC 9449 nêu rõ đối với **DPoP server-provided nonce**, client **có thể tái sử dụng cùng nonce** cho nhiều proof trong một khoảng thời gian; server cũng có thể chấp nhận cùng nonce nhiều lần.

Vì sao vẫn chống replay?

- Mỗi DPoP proof phải có **`jti` riêng**.
- Server có thể lưu những `jti` đã thấy trong cửa sổ proof được chấp nhận để từ chối proof bị dùng lại.
- Nonce góp phần bảo đảm proof sử dụng **challenge đủ mới do server cấp**, hạn chế proof tạo sẵn quá lâu.
- `htm`, `htu`, chữ ký và `ath`/key binding giúp ngăn proof được dùng sai đích hoặc gắn với token khác.

```text
DPoP nonce N (server cấp) còn trong cửa sổ:
  Proof P1: nonce=N, jti=J1, signed -> có thể được chấp nhận.
  Proof P2: nonce=N, jti=J2, signed -> có thể được chấp nhận.
  Phát lại P1: nonce=N, jti=J1, signed -> từ chối nếu J1 đã được ghi nhận.

Sai:
  P1 thành công => đánh dấu N consumed toàn cục => mọi request hợp lệ sau đó dùng N bị chặn.
```

Cơ chế single-use đối với **`jti`** là một biện pháp hiệu quả nhưng việc lưu state trên mọi replica cần được thiết kế; RFC 9449 cũng thảo luận hạn chế thực tiễn khi nhiều server không chia sẻ state. Không được viết tài liệu rằng “RFC 9449 bắt buộc nonce chỉ được dùng một lần” vì đó là mô tả sai chuẩn.

## 6. Nonce đóng góp yếu tố nào cho DPoP?

DPoP dùng proof ký bởi client để chứng minh sở hữu khóa cho một HTTP request. Tại mức khái niệm, proof chứa:

```json
{
  "jti": "unique-proof-identifier",
  "htm": "GET",
  "htu": "https://api.example.com/orders/123",
  "iat": 1893492000,
  "nonce": "server-issued-nonce-if-required",
  "ath": "base64url-sha256-access-token"
}
```

Đây là **payload minh họa**. DPoP proof phải là JWT **được ký đúng JOSE/JWK/algorithm** theo RFC 9449, không phải JSON thuần; `ath` dùng công thức chính xác, không phải chuỗi chữ như ví dụ.

Khi server yêu cầu nonce, proof phải mang `nonce` phù hợp giá trị server đã cấp. Server kiểm:

1. Chữ ký hợp lệ bằng public key trong header proof theo các quy tắc DPoP.
2. `typ`, thuật toán chữ ký và cấu trúc header/payload đúng.
3. `htm` khớp HTTP method.
4. `htu` khớp HTTP target URI theo quy tắc RFC 9449.
5. `iat` và/hoặc thời gian server gắn với nonce nằm trong cửa sổ chấp nhận.
6. `jti` đủ duy nhất, xử lý replay theo policy.
7. `nonce` đúng server và còn hợp lệ nếu server đã yêu cầu.
8. Khi có access token, `ath` là SHA-256 của **giá trị access token** được trình, encode Base64URL.
9. Public key của proof khớp **khóa mà token bị ràng buộc**, chẳng hạn `cnf.jkt` từ introspection.

**Nonce không thay thế chữ ký và không thay thế key binding.** Nếu RS chỉ kiểm `nonce` đúng mà không kiểm key binding, attacker có bearer token và copy nonce vẫn có thể qua được một cơ chế sai thiết kế.

## 7. Ba nhóm thuộc tính bảo vệ trong DPoP

Có thể hình dung:

| Nhóm | Dữ liệu | Câu hỏi được giải quyết |
| --- | --- | --- |
| **Đích request** | `htm` + `htu` | Proof được tạo cho method/URI này không? |
| **Ràng buộc credential** | `ath` + public key / `cnf.jkt` | Proof có dành cho token này và được ký bởi key của chủ token không? |
| **Tính mới và chống phát lại** | `iat`, `nonce`, `jti` | Proof có còn mới và đã bị dùng lại không? |

Không nhóm nào đủ một mình. Ví dụ:

- Chỉ kiểm `jti` mà không kiểm chữ ký: attacker có thể tự tạo ID mới tùy ý.
- Chỉ kiểm `iat` mà không ghi nhận `jti`: một proof đã ký có thể bị gửi lại nhiều lần trong cửa sổ.
- Chỉ kiểm `nonce` mà không kiểm `jti`: một DPoP proof đã ký vẫn có thể bị replay khi nonce còn hợp lệ.
- Chỉ kiểm `ath` mà không kiểm audience/scope: token bị dùng sai RS hoặc sai quyền.
- Chỉ kiểm chữ ký mà không kiểm `htu`/`htm`: proof của request khác có thể bị tái sử dụng.

Thiết kế chính xác là **xác minh một tập điều kiện**, không tìm một header “chống replay” kỳ diệu.

## 8. Luồng nonce challenge do Authorization Server cấp

Theo RFC 9449, AS **có thể** yêu cầu DPoP proof ở token endpoint mang nonce do AS cấp. Khi AS cần nonce mà client chưa gửi, AS có thể trả **HTTP 400** với `use_dpop_nonce` và header `DPoP-Nonce`.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant NS as Nonce / Proof State

    C->>AS: POST /oauth/token + DPoP proof chưa có nonce
    AS->>NS: Nonce cần thiết?
    NS-->>AS: Cần challenge N1
    AS-->>C: HTTP 400 + error=use_dpop_nonce + DPoP-Nonce: N1
    C->>C: Lưu N1 của AS; tạo proof MỚI jti=J2, nonce=N1
    C->>AS: POST /oauth/token + proof ký mới
    AS->>AS: Verify signature, htm, htu, jti, nonce, iat, client/grant
    AS-->>C: OAuth response thành công nếu đủ điều kiện
```

Ví dụ response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
DPoP-Nonce: n-AS-opaque-random-example
Cache-Control: no-store

{"error":"use_dpop_nonce"}
```

Client **không cần hiểu nội dung nonce**; nonce là chuỗi opaque với client. Nó phải tạo **một DPoP proof mới** chứa giá trị vừa nhận và một `jti` mới khi retry. Không sửa payload của JWT đã ký rồi gửi lại chữ ký cũ.

AS có thể cấp nonce mới ngay trong một **response thành công** qua header `DPoP-Nonce`. Client phải dùng nonce mới cho các token requests tiếp theo tới AS cho đến khi AS cung cấp nonce khác.

Không có điều kiện mọi request DPoP của mọi AS **bắt buộc** dùng nonce; đây là cơ chế tùy chính sách theo RFC 9449. Khi AS **đã yêu cầu nonce**, client không được bỏ nó để ép server “hạ cấp” sang proof không có nonce.

## 9. Luồng nonce challenge do Resource Server cấp

RS cũng có thể yêu cầu nonce cho DPoP proof của request truy cập tài nguyên. Khi thiếu nonce, RS dùng **HTTP 401** với `WWW-Authenticate: DPoP` và `DPoP-Nonce`.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: n-RS-opaque-random-example
Cache-Control: no-store
```

Client nhận challenge rồi tạo proof ký mới cho **chính HTTP request tới RS**:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: DPoP <opaque-dpop-bound-access-token>
DPoP: <fresh-signed-proof-with-RS-nonce>
```

Đây là request minh họa, không phải JWT proof đầy đủ. Trường `Authorization: DPoP` dùng khi token được cấp theo DPoP; không đánh đồng với `Bearer` scheme của token bearer thông thường.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders API
    participant AS as Authorization Server

    C->>RS: GET /orders/123 + DPoP-bound T + proof thiếu nonce
    RS-->>C: 401 use_dpop_nonce + DPoP-Nonce: N-RS
    C->>C: Tạo proof mới, jti=J2, nonce=N-RS, ath=hash(T)
    C->>RS: GET /orders/123 + DPoP T + proof mới
    RS->>AS: Introspect opaque T nếu cần
    AS-->>RS: active=true, cnf.jkt, aud, scope, exp
    RS->>RS: Kiểm chữ ký, nonce, jti, ath, key binding và quyền
    RS-->>C: Dữ liệu Orders nếu tất cả hợp lệ
```

**AS nonce và RS nonce là hai giá trị thuộc hai bên cấp độc lập.** Nonce của AS không được tự dùng tại Orders API; nonce do Orders API cấp không tự có giá trị ở token endpoint của AS.

## 10. Bảo quản nonce theo issuer/receiver

Một client có thể kết nối nhiều AS và RS:

```text
https://auth.example.com/token       -> nonce AS: N-AS-1
https://api.example.com/orders       -> nonce RS Orders: N-ORDERS-1
https://api.example.com/payments     -> nonce RS Payments: N-PAY-1
```

Không ghi tất cả vào một biến global `currentNonce` vì response từ Payments có thể ghi đè nonce Orders, làm request sau dùng sai challenge.

Thiết kế client nên giữ nonce theo **receiver/issuer context** tin cậy, ví dụ một key theo AS được đăng ký hoặc origin và nhóm resource server theo contract. Nếu một RS có nhiều endpoint chung một nonce policy, không nhất thiết mỗi URL path là một kho riêng; nhưng không được trộn hai issuer không tin cậy.

Các điểm an toàn:

- Không chấp nhận challenge từ URL tùy ý do attacker kiểm soát để thay nonce của AS chính.
- Không làm lộ DPoP private key khi cập nhật nonce.
- Nonce có thể được lưu ngắn hạn ở client, nhưng không phải client secret hay bearer token.
- Chỉ lấy nonce từ header response của bên được tin cậy theo TLS/endpoint config.
- Nếu nhiều request chạy song song và server cấp nonce mới, cần xử lý phiên bản/response ordering để tránh liên tục cập nhật về nonce cũ.
- Khi đổi issuer/environment, xóa nonce cache cũ theo policy.

**Không đặt nonce trong raw opaque access token** để RS tự đọc, trừ khi đó là một thiết kế token khác hoàn toàn đã được mô hình hóa. Với DPoP, nonce thuộc **proof request**, còn access token có ràng buộc khóa được AS quản lý.

## 11. `jti` mới là định danh của từng DPoP proof

`jti` trong DPoP proof phải có xác suất trùng không đáng kể trong ngữ cảnh/cửa sổ sử dụng. RFC 9449 mô tả có thể dùng ít nhất **96 bit pseudorandom data** encode phù hợp hoặc UUID version 4.

```javascript
import { randomBytes } from "node:crypto";

function newDpopProofId() {
  // 16 random bytes = 128 bit; đạt biên an toàn lớn hơn ví dụ 96 bit.
  return randomBytes(16).toString("base64url");
}
```

Mỗi **proof JWT mới** phải có `jti` mới. Một nonce có thể vẫn giữ nguyên:

```text
N-RS vẫn hợp lệ:
  GET /orders/1 -> jti=J1, nonce=N-RS
  GET /orders/2 -> jti=J2, nonce=N-RS
  POST /orders  -> jti=J3, nonce=N-RS

Kẻ phát lại proof J2 lần nữa:
  -> RS có thể phát hiện J2 đã được sử dụng.
```

Không tạo `jti` bằng chỉ timestamp, user ID hoặc một counter được reset sau restart nếu không có cơ chế bảo đảm uniqueness tương đương. Đừng tái sử dụng `jti` giữa các proof chỉ vì chúng cùng sử dụng một nonce.

`jti` không chứa secret và không nên dùng làm access token. Nó vẫn là dữ liệu nhạy cảm về traffic correlation; nếu lưu hãy dùng fingerprint/hash hoặc key không tiết lộ dữ liệu không cần thiết.

## 12. Nonce ngăn proof pre-generation như thế nào?

Một attacker kiểm soát client/runtime hoặc có khả năng lấy các proof ký sẵn có thể cố tạo proof ở thời điểm T0 để sử dụng vào thời điểm T1 rất xa trong tương lai. Nếu server chỉ tin `iat` do client chọn và không có cơ chế thời gian phù hợp, proof tạo trước có thể trở thành rủi ro.

Khi dùng **server-provided nonce**:

1. Server chỉ phát nonce có hiệu lực cho một cửa sổ hiện tại.
2. Client phải có nonce gần đây để ký proof được chấp nhận.
3. Proof ký từ trước khi nonce mới được cấp không thể chứa nonce mới khó dự đoán.
4. Server đổi nonce theo chính sách và từ chối proof dùng nonce đã quá cũ.

```text
T0: Attacker ký 100 proof chứa iat tương lai, không biết nonce N-future.
T1: RS yêu cầu nonce N-future vừa được cấp.
T1: Những proof cũ thiếu N-future -> bị từ chối.
```

**Nonce không tạo bằng chứng sống nếu server chỉ kiểm một chuỗi đoán được**. Nonce phải khó dự đoán và có ràng buộc thời gian/receiver. Chữ ký proof vẫn phải hợp lệ và liên kết token/key.

Dù vậy, nếu attacker vẫn điều khiển **khóa riêng và runtime tại T1**, họ có thể ký proof mới chứa nonce đúng. Nonce chống một kiểu pre-generation/replay; nó không bảo vệ được hệ thống đã bị chiếm toàn bộ signing key.

## 13. Sinh nonce bằng CSPRNG

Với nonce ngẫu nhiên do server cấp, nên dùng **cryptographically secure random number generator (CSPRNG)**.

Ví dụ Node.js:

```javascript
import { randomBytes } from "node:crypto";

function createOpaqueNonce() {
  return randomBytes(24).toString("base64url"); // 192 random bits.
}
```

Độ dài 24 byte ở đây là một **lựa chọn thiết kế** để có entropy lớn, không phải yêu cầu mọi nonce OAuth phải dài đúng 24 byte. RFC 9449 yêu cầu DPoP nonce **không thể dự đoán**; chuẩn không buộc ứng dụng dùng chính hàm Node này.

Tránh các giá trị:

```text
BAD: nonce = "12345"
BAD: nonce = currentTimestamp.toString()
BAD: nonce = userId + ":" + minute
BAD: nonce = Math.random().toString()
BAD: nonce = sequentialDatabaseId
BAD: nonce = publicHash(clientId)
```

Một timestamp có thể giúp quản lý thời hạn nếu nằm **bên trong giá trị có xác thực**, nhưng timestamp đơn lẻ **dễ dự đoán** và không đủ làm nonce bí mật. Hash một giá trị công khai không tạo ra entropy.

### Không trộn nonce với token secret

Nonce thường không cần giữ bí mật khỏi chính client nhận challenge. Token bearer thì **phải được bảo vệ như credential**; nonce không phải credential để gọi API.

Tuy nhiên, nonce có thể liên quan đến phiên/receiver và làm lộ metadata nếu thiết kế nhúng user ID/tenant/timestamp rõ ràng. Nên giữ giá trị opaque đối với client và không đưa dữ liệu riêng tư vào nonce nếu không cần.

## 14. Nonce stateful và nonce có xác thực không cần state

Hai họ thiết kế:

| Phương án | Cách cấp và kiểm | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Random nonce stateful** | Sinh ngẫu nhiên, lưu với expiry, receiver/scope; client trình lại | Quản lý và thu hồi rõ | Cần storage/distributed cache |
| **Nonce mang dữ liệu đã xác thực** | Encode version/time/context/random + MAC/AEAD, server kiểm mà không cần record riêng | Giảm lookup trạng thái nonce | Nếu không giữ `jti`/consumed state, **không** tự phát hiện replay proof |
| **Nonce one-time challenge riêng** | State có `consumed_at`, chỉ một response được chấp nhận | Phù hợp giao thức thực sự yêu cầu một lần | Dễ xung đột request song song; không được áp đặt nhầm lên DPoP |
| **DPoP nonce trong cửa sổ** | Server cấp nonce mới theo chính sách, cho phép nhiều proof dùng cùng nonce | Phù hợp RFC 9449, giảm số challenge | Vẫn cần kiểm `jti` và lifetime/proof constraints |

**Stateless nonce có MAC hợp lệ không ngăn phát lại chính nonce**. Một attacker có thể gửi cùng chuỗi nhiều lần khi nonce còn hiệu lực. Bảo vệ proof cần chữ ký, ngữ cảnh request, thời gian và `jti` replay detection theo chính sách.

Với DPoP, server **không cần đánh dấu nonce consumed sau một request**. Nếu muốn ngăn gửi lại **cùng proof**, ghi `jti` đã thấy trong cửa sổ; đó là state khác.

## 15. Thiết kế bảng lưu nonce và replay marker

Một mô hình PostgreSQL **minh họa**:

```sql
CREATE TABLE dpop_nonce_windows (
  nonce_hash     BYTEA PRIMARY KEY,
  receiver_id    TEXT NOT NULL,
  issued_at      TIMESTAMPTZ NOT NULL,
  expires_at     TIMESTAMPTZ NOT NULL,
  key_version    SMALLINT NULL,
  CHECK (expires_at > issued_at)
);

CREATE INDEX dpop_nonce_expiry_idx
  ON dpop_nonce_windows (expires_at);

CREATE TABLE dpop_seen_proofs (
  receiver_id      TEXT NOT NULL,
  proof_key_jkt    TEXT NOT NULL,
  jti_hash         BYTEA NOT NULL,
  accepted_at      TIMESTAMPTZ NOT NULL,
  expires_at       TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (receiver_id, proof_key_jkt, jti_hash)
);

CREATE INDEX dpop_seen_proofs_expiry_idx
  ON dpop_seen_proofs (expires_at);
```

Đây là schema học tập, không phải schema RFC bắt buộc. Production có thể chọn Redis, KV có atomic insert/TTL, hoặc cơ chế phân tán khác. Nếu cùng một receiver chấp nhận proof ở nhiều host/pod, **replay state cần được chia sẻ và cập nhật nguyên tử** trong phạm vi bảo vệ đã định nghĩa.

Giá trị `nonce_hash` hay `jti_hash` không phải bearer token; hashing giúp hạn chế lưu giá trị client gửi. Hash phải có domain separation; nếu dùng HMAC cần bảo vệ key.

### Điểm then chốt của dữ liệu

- **Nonce windows:** trả lời “nonce do receiver này cấp có còn được chấp nhận không?”.
- **Seen proofs:** trả lời “proof có `jti` này trong key/context đã bị dùng không?”.
- **Access-token introspection:** trả lời “opaque token có active, đúng audience, scope và binding không?”.
- **Business idempotency state:** trả lời “thanh toán/order với idempotency key này đã thực thi chưa?”.

Không gộp bốn câu hỏi thành một flag `valid=true` rồi bỏ kiểm quyền.

## 16. Atomic replay cache: chặn hai request đồng thời

Nếu RS chỉ làm:

```text
GET seen(J1) -> false
GET seen(J1) -> false (replica khác)
SET seen(J1) = true
SET seen(J1) = true
=> cả hai request cùng được chấp nhận (race).
```

Hệ thống cần thao tác **atomic first-writer-wins**, ví dụ một `INSERT ... ON CONFLICT DO NOTHING` với unique constraint:

```sql
INSERT INTO dpop_seen_proofs (
  receiver_id,
  proof_key_jkt,
  jti_hash,
  accepted_at,
  expires_at
) VALUES (
  :receiver_id,
  :proof_key_jkt,
  :jti_hash,
  :now_utc,
  :replay_record_expiry
)
ON CONFLICT DO NOTHING
RETURNING jti_hash;
```

Giải thích:

- Có row trả về: request là lần đầu tiên ghi marker trong phạm vi uniqueness.
- Không có row trả về: đã tồn tại marker, nên **từ chối proof trùng**.
- Unique constraint bảo đảm chỉ một transaction thắng dù có nhiều replica.
- Trước khi insert, server phải xác minh proof đủ điều kiện: chữ ký, method/URI, freshness, nonce nếu cần, key binding và schema.
- **Tuyệt đối không xóa marker cũ rồi retry insert vì nghĩ đó là lỗi cache.**

`expires_at` của marker phải tồn tại **ít nhất cho tới khi proof không còn được server chấp nhận**, tính cả window và clock skew cho phép. Nếu cleanup xóa marker quá sớm trong khi proof vẫn nằm trong cửa sổ, attacker có thể replay sau khi marker biến mất.

Nếu sử dụng Redis, thao tác tương đương phải là **SET key value NX EX...** với TTL được tính đúng. Không dùng chuỗi `GET` rồi `SET` tách rời.

### Nếu replay store outage?

Không được tự “allow” do không thể ghi marker, nếu security policy yêu cầu single-use proof. Có thể trả lỗi hạ tầng/gián đoạn tạm thời hoặc áp một chế độ an toàn đã định nghĩa. Việc đưa một replay cache local trong mỗi pod làm fallback có thể phá bảo đảm chống replay trên toàn cụm.

## 17. Cách tính thời hạn nonce và `jti` retention

Có ít nhất hai cửa sổ thời gian:

1. **Nonce acceptance window:** server còn chấp nhận nonce mà nó đã cấp.
2. **Proof validity window:** một DPoP proof còn có thể được chấp nhận dựa trên `iat` hoặc thời gian server kiểm qua nonce.

Ví dụ policy minh họa:

```text
Nonce N1: accepted from 10:00:00 until 10:05:00.
Proof creation window: 30 seconds + bounded skew.
Seen jti J1: retained at least through the last instant
             that J1 could still be accepted.
```

Không có thời hạn chuẩn duy nhất áp dụng cho mọi triển khai. Các số **5 phút, 30 giây** ở trên là ví dụ để thảo luận, không phải thời hạn do RFC 9449 bắt buộc.

Cần bảo đảm:

- Khi nonce hết hạn, proof chỉ dựa vào nonce đó không được tự trở lại hợp lệ.
- Một proof đã được đánh dấu seen không được chấp nhận lại trong **bất kỳ** cửa sổ nào nó còn hợp lệ.
- Nếu server cho phép clock skew, replay marker retention bao gồm khoảng skew đó.
- Cleanup job chậm không làm nonce quá hạn trở nên hợp lệ; server phải kiểm `now < expires_at`.
- Nếu AS/RS đổi policy time window, phải bảo đảm các marker cũ không bị dọn sớm hơn cửa sổ thực tế.
- Không reset thời hạn nonce thành “5 phút kể từ lần cuối client dùng” nếu policy là absolute expiry.

Nên ghi rõ acceptance interval, replay cache TTL, clock tolerance và nguồn thời gian chuẩn trong contract triển khai.

## 18. Server cấp nonce trước hay sau khi xác minh token?

Server có thể phải challenge một client chưa có nonce. Nhưng **phát nonce không có nghĩa cấp quyền**.

Ví dụ:

```text
Request #1: thiếu nonce
  -> 401 challenge chứa nonce N-RS.

Request #2: proof mới, nonce=N-RS
  -> RS vẫn phải:
      verify signature/jti/htu/htm/ath/key binding
      introspect access token (nếu opaque)
      kiểm active/issuer/aud/scope/exp/nbf
      kiểm tenant/owner/ACL.
```

AS cũng tương tự: khi client retry token endpoint sau challenge, nó vẫn phải kiểm grant, client authentication, refresh token validity, code replay, scope/resource và sender binding.

Nếu endpoint cấp nonce công khai, cần chống abuse:

- Rate limit/throttle hợp lý theo identity, source và context.
- Không cấp nonce chứa user ID/session/PII rõ.
- Giới hạn kích thước nonce và request input.
- Chống attacker dùng challenge để tạo hàng triệu record quá hạn không được dọn.
- Không cho nonce của tenant/issuer khác được chấp nhận.
- Không cho client tự quyết định nonce mà server chưa cấp.

Tuy nhiên, **không tự đặt quy tắc “phải xác thực bearer token trước khi cấp nonce”** nếu làm như vậy tạo vòng lặp bất khả thi cho client muốn lấy nonce để gửi proof. Tách **challenge issuance** khỏi **authorization decision**.

## 19. Một proof DPoP của opaque access token tại Resource Server

Giả sử Orders API nhận:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: DPoP <opaque-access-token-T>
DPoP: <signed-proof-JWT-P>
```

RS kiểm opaque token qua AS bằng introspection:

```json
{
  "active": true,
  "client_id": "storefront-bff",
  "sub": "customer-42",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders:read",
  "token_type": "DPoP",
  "exp": 1893495600,
  "cnf": {
    "jkt": "example-jwk-thumbprint"
  }
}
```

Response là **minh họa hợp đồng**. `cnf.jkt` là metadata confirmation có thể được introspection trả theo profile DPoP/RFC 9449; không phải trường bắt buộc trong mọi RFC 7662 response. Nếu RS **bắt buộc sender binding** mà AS không trả dữ kiện liên kết khóa, RS phải **fail closed** theo contract của nó.

Sau đó RS cần:

1. Kiểm token active, thời gian, issuer theo trust config và audience Orders.
2. Kiểm scope `orders:read` và quyền owner/tenant.
3. Kiểm proof JWT có chữ ký hợp lệ, alg/typ/JWK phù hợp.
4. Kiểm thumbprint public key proof **khớp `cnf.jkt`**.
5. Kiểm `ath` khớp hash **giá trị raw opaque access token T**.
6. Kiểm `htm=GET`, `htu` đúng URL request theo quy tắc RFC 9449.
7. Kiểm `iat`/nonce recent và `jti` chưa từng dùng trong acceptance context.
8. Chỉ sau khi toàn bộ điều kiện thành công mới cho handler thực thi.

**RS không được “tin luôn” trường `cnf` do client gửi ở request**. Nó phải đến từ token hoặc AS có trust thích hợp. Phần proof JWT chỉ chứa public key của client; một attacker có thể tự ký proof bằng khóa khác, nên phải so binding với access token.

## 20. Pseudocode RS: kiểm nonce, replay và token binding

Ví dụ mã dưới đây cố ý tách phần xác minh JOSE ra khỏi logic replay để tránh minh họa một hàm “verify” giả mà có thể bị dùng thẳng vào production.

```javascript
const EXPECTED_AUDIENCE = "https://api.example.com/orders";

async function authorizeDpopOrdersRequest(req, deps) {
  const rawAccessToken = deps.extractDpopAccessToken(req);
  const rawProofJwt = deps.extractDpopProofHeader(req);

  if (!rawAccessToken || !rawProofJwt) {
    return { allowed: false, status: 401, error: "invalid_token" };
  }

  // 1. Adapter trả về introspection đã xác minh qua AS tin cậy.
  //    Lỗi mạng/credential RS sai phải throw lỗi hạ tầng, không fail open.
  const info = await deps.introspectAccessToken(rawAccessToken);
  if (
    info?.active !== true ||
    !deps.tokenAudienceMatches(info.aud, EXPECTED_AUDIENCE) ||
    !deps.tokenTimeIsValid(info) ||
    info.token_type !== "DPoP" ||
    typeof info.cnf?.jkt !== "string"
  ) {
    return { allowed: false, status: 401, error: "invalid_token" };
  }

  // 2. Thư viện JOSE/DPoP đã được kiểm toán xác minh signature,
  //    typ, alg, JWK, htm, htu, iat, ath và trả thumbprint.
  const proof = await deps.verifyDpopProofWithVettedLibrary({
    proofJwt: rawProofJwt,
    request: req,
    accessToken: rawAccessToken
  });

  if (proof.jwkThumbprint !== info.cnf.jkt) {
    return { allowed: false, status: 401, error: "invalid_dpop_proof" };
  }

  // 3. Nonce đúng receiver, chưa hết hạn nếu RS yêu cầu.
  if (deps.nonceRequiredFor(req)) {
    if (!(await deps.isRecentNonceFromThisRS(proof.nonce))) {
      return await deps.newDpopNonceChallenge(req);
    }
  }

  // 4. Chỉ nhận một lần theo receiver/key/jti. Hàm này PHẢI ATOMIC
  //    trên mọi replica và giữ marker hết cửa sổ proof có thể hợp lệ.
  const firstUse = await deps.proofReplayStore.tryInsertOnce({
    receiverId: deps.receiverId,
    proofKeyJkt: proof.jwkThumbprint,
    jti: proof.jti,
    acceptedAt: deps.now(),
    expiresAt: deps.endOfProofAcceptanceWindow(proof)
  });

  if (!firstUse) {
    return { allowed: false, status: 401, error: "invalid_dpop_proof" };
  }

  if (!deps.scopeAllows(info.scope, "orders:read")) {
    return { allowed: false, status: 403, error: "insufficient_scope" };
  }

  // Handler phải kiểm owner/tenant/ACL với đơn hàng thực tế.
  return { allowed: true, subject: info.sub ?? null };
}
```

Các giới hạn cần đọc trước khi áp dụng:

- Đây là **pseudocode**, không phải middleware hoàn chỉnh; `deps.verifyDpopProofWithVettedLibrary` và các adapter là thành phần phải triển khai/chọn thư viện.
- DPoP proof verification phải **chống algorithm confusion** và xử lý đúng `htu` khi qua reverse proxy; không tự parse JWT rồi tin payload.
- `newDpopNonceChallenge` phải tạo response theo RFC 9449 với `WWW-Authenticate: DPoP error="use_dpop_nonce"` và `DPoP-Nonce` ở RS.
- Nếu replay store không thể ghi do outage, **không** cho phép request như thể `firstUse=true`.
- Phải kiểm grant/scope/owner/tenant theo policy; example chưa áp đặt các check đặc thù từng service.
- Tránh log raw proof hoặc raw access token trong diagnostics.

## 21. AS và RS có replay store khác nhau

AS kiểm DPoP ở **token endpoint**; RS kiểm DPoP ở **protected resource endpoint**. Nonce và replay state cần phân biệt theo **receiver**.

```text
AS https://auth.example.com
  nonce window: N-AS-v3
  seen jti:     proof IDs dùng tại token endpoint

RS Orders https://api.example.com/orders
  nonce window: N-ORD-v7
  seen jti:     proof IDs dùng tại Orders

RS Payments https://api.example.com/payments
  nonce window: N-PAY-v2
  seen jti:     proof IDs dùng tại Payments
```

Không cho một `nonce` do Payments cấp vượt qua kiểm nonce của Orders. Nếu các dịch vụ có cùng ingress/gateway, cần cấu hình ranh giới **logical receiver** rõ ràng, để token/grant và proof không bị nhận sai audience.

Có thể dùng chung công nghệ storage nhưng phải **tách namespace và quyền truy cập**. Một RS không nên được quyền đổi nonce window của AS token endpoint trừ khi có lý do kiến trúc đã được bảo vệ.

### Shared store có phải luôn bắt buộc?

Với strict single-use replay detection trên một logical RS chạy nhiều replica, các replica cần có **trạng thái dùng chung/điểm tuyến tính hóa** hoặc cơ chế tương đương. Nếu không, cùng proof có thể được chấp nhận trên hai instance khác nhau.

RFC 9449 thừa nhận thực tế không phải deployment nào cũng giữ được shared state cho `jti`. Hệ thống phải đánh giá tradeoff và các bảo vệ thay thế (thời hạn proof ngắn, nonce, rate limiting, sender binding, giảm blast radius), **không được tự tuyên bố có strict replay prevention** nếu state không đủ nhất quán.

## 22. Nonce và đồng hồ: xử lý `iat`, skew và expiry

`iat` do client khai trong proof có thể bị sai vì đồng hồ lệch hoặc bị attacker kiểm soát. Server cần giới hạn proof lifetime theo chính sách.

Ví dụ:

```text
RS now: 10:00:00 UTC
Proof iat: 09:59:50 UTC
Allowed lifetime: 60 seconds
=> Có thể nằm trong cửa sổ nếu các điều kiện khác đạt.

Proof iat: 09:30:00 UTC
=> Từ chối vì quá cũ.

Proof iat: 10:30:00 UTC
=> Từ chối vì tương lai quá xa theo policy.
```

DPoP nonce có thể giảm phụ thuộc vào đồng hồ client: server dùng **thời gian nó gắn với nonce đã cấp** để giới hạn proof, thay vì chỉ tin `iat`. Đây là một lý do quan trọng của server-provided nonce.

Cần bảo đảm:

- AS/RS dùng nguồn thời gian server tin cậy, giám sát NTP và time drift.
- Không chấp nhận bất kỳ `iat` tương lai nào vô hạn chỉ vì proof có chữ ký.
- Nonce không được tạo từ timestamp dễ đoán và không xác thực.
- Khi đồng hồ server nhảy lùi, nonce/replay marker không được vô tình kéo dài hiệu lực.
- Negative case về iat thiếu/sai kiểu/quá cũ/tương lai phải được kiểm thử.

Không xem `iat`, `nbf` và `exp` của opaque token là cùng loại trường. `iat` proof mô tả tạo proof; `nbf`/`exp` token mô tả hiệu lực token; nonce có cửa sổ **riêng**.

## 23. Nonce qua gateway, load balancer và reverse proxy

Khi server đứng sau proxy, `htu` trong DPoP proof là **public-facing target URI** theo RFC. Nếu backend kiểm URL nội bộ thay vì URI client ký, nó có thể từ chối sai:

```text
Client ký:
  htu = https://api.example.com/orders/123

Backend thực nhận:
  http://orders-service.namespace.svc:8080/orders/123

Nếu backend so đúng chuỗi internal URL:
  -> mismatch dù client hợp lệ.
```

Giải pháp không phải **bỏ kiểm `htu`**. Phải có một canonical URI reconstruction đáng tin:

- Gateway thiết lập metadata gốc (scheme/host) theo đường đã xác thực.
- Xóa/ghi đè `Forwarded`/`X-Forwarded-*` do Internet client tự gửi.
- Backend cấu hình trust đúng những proxy được phép.
- So URI theo quy tắc normalization RFC 9449, **không** so substring/prefix.
- Ràng buộc replay state theo logical receiver rõ ràng.
- Không cho đường backend public bypass gateway và bỏ kiểm proof.

**DPoP `htu` không bao gồm query/fragment** theo RFC 9449. Vì thế nếu request khác nhau chủ yếu ở query parameter hoặc body, DPoP proof không tự bảo vệ mọi dữ liệu nghiệp vụ; vẫn cần TLS, authorization và idempotency/validation ở tầng ứng dụng.

## 24. Nonce và HTTP retry: xử lý challenge đúng cách

Nonce challenge tạo thêm một round-trip. Client có thể cần retry khi nhận `use_dpop_nonce`, nhưng phải làm có điều kiện:

1. Xác nhận response đến từ **AS/RS được cấu hình tin cậy**.
2. Đọc `DPoP-Nonce` từ response phù hợp.
3. Cập nhật nonce cache **của đúng receiver**.
4. Sinh **proof JWT mới** với nonce mới, `jti` mới và thời gian/URI/method phù hợp.
5. Retry có **giới hạn** thay vì lặp vô tận.
6. Đối với request nghiệp vụ có side effect, cân nhắc **idempotency** nếu request có thể đã được xử lý.

### Không tái sử dụng JWT proof cũ

```text
Sai:
  P1 = JWT đã ký với nonce cũ
  nhận 401 use_dpop_nonce
  đổi một field của JSON payload nhưng giữ chữ ký cũ
  gửi lại P1

Đúng:
  nhận nonce N2
  tạo payload mới, jti J2
  ký lại toàn bộ proof bằng private key đúng
  gửi request với proof mới
```

### DPoP retry khác refresh token retry

Một DPoP challenge vì thiếu nonce thường được phát ra **trước khi request được xử lý thành công** theo contract. Tuy nhiên không được tổng quát hóa thành “mọi POST /token đều retry vô hạn an toàn”.

Nếu **refresh token rotation** đã commit rồi response bị mất do timeout, phát lại cùng refresh token có thể kích hoạt reuse detection. Client phải phân biệt **challenge có cấu trúc rõ** với **timeout/unknown outcome**.

## 25. Replay cache và khả năng chịu lỗi

Một RS có thể đặt replay cache ở shared Redis hoặc database. Hệ thống cần xử lý:

| Tình huống | Nguy cơ | Hành vi mong đợi |
| --- | --- | --- |
| Atomic insert thành công | Proof mới được đánh dấu used | Tiếp tục authorization nếu mọi điều kiện khác đạt |
| Insert thấy key trùng | Proof có thể replay | Từ chối proof |
| Store timeout | Không biết proof đã được ghi hay chưa | Fail closed hoặc xử lý an toàn theo policy, không mặc định allow |
| RS replica không chia sẻ store | Cùng proof có thể được nhận ở hai pod | Thống nhất state/receiver hoặc công bố giới hạn |
| TTL marker quá ngắn | Proof cũ được dùng lại khi chưa hết acceptance | Tăng retention theo proof window |
| TTL marker quá dài | Tốn dung lượng, có thể denial-of-service | Giới hạn kích thước `jti`, quota, cleanup đúng |
| Nonce window cũ mất khi restart | Request đang dùng N cũ bị từ chối | Challenge nonce mới và retry có giới hạn |
| Cache data restore rollback | `jti` từng dùng bị quên | Không tuyên bố strict single-use; reconcile/invalidate hoặc chặn cohort |
| Split-brain multi-region | Hai vùng cùng xem proof chưa seen | Fencing/writer hoặc consistency phù hợp |
| Redis bị eviction do áp lực bộ nhớ | Seen marker bị xóa trước hạn | Giám sát và chọn chế độ lưu không làm mất bảo đảm |

**DoS qua replay state** cũng là vấn đề. Attacker có thể gửi vô số proof có `jti` dài để làm đầy cache. RFC 9449 nhắc tới giới hạn kích thước `jti` hoặc lưu hash. Server còn cần rate limit và kiểm schema trước khi tạo record.

Không đưa raw bearer token làm cache key được log hoặc dashboard hiển thị. Có thể dùng HMAC fingerprint cho token và proof identifier theo ngữ cảnh, cùng retention ngắn.

## 26. Nonce và revoke/expiry của opaque token

Giả sử attacker có một DPoP proof hợp lệ cũ và opaque access token T:

```text
Token T:
  active tại 10:00
  aud = Orders
  exp = 10:15

DPoP nonce N:
  có thể dùng tới 10:05

10:03 AS revoke T.
10:04 client có thể tạo proof mới với nonce N còn hạn.
```

**Proof mới đúng nonce không khiến access token T hoạt động trở lại.** RS phải kiểm T qua introspection/cache theo policy và từ chối khi token inactive. Ngược lại, token T active đúng audience cũng không bỏ qua kiểm DPoP proof nếu token yêu cầu sender binding.

Thời hạn độc lập:

- **Nonce expiry:** điều kiện của challenge/proof.
- **`jti` retention:** ngăn cùng proof trong khoảng còn được chấp nhận.
- **Token `exp`/`nbf`:** điều kiện thời gian của access token.
- **Grant/family revocation:** điều kiện quyền ở AS.
- **RS introspection cache TTL:** độ trễ cập nhật trạng thái token từ AS.

Một hệ thống có thể có **nonce đủ mới nhưng token đã bị thu hồi**, hoặc **token active nhưng proof nonce cũ**. Cả hai trường hợp phải được xử lý theo chính sách riêng và không fail open.

## 27. Nonce khác OIDC ID Token nonce

Trong OpenID Connect (OIDC), client/Relying Party có thể gửi tham số `nonce` trong **authentication request**. Khi nhận ID Token, RP phải kiểm claim nonce theo quy tắc OIDC để liên kết ID Token với request/phiên đã khởi tạo.

Đây **không phải DPoP nonce**:

```text
OIDC:
  RP tạo nonce N-Login.
  RP gửi N-Login trong authentication request.
  ID Token trả về có nonce N-Login.
  RP kiểm login response với phiên đã khởi tạo.

DPoP:
  AS hoặc RS cấp nonce N-DPoP.
  Client tạo DPoP proof có claim nonce N-DPoP.
  Server kiểm proof, key, htm, htu, jti, iat/nonce và token binding.
```

Không dùng ID Token nonce làm DPoP nonce tại RS. Không dùng header `DPoP-Nonce` để thay thế kiểm `state`/`nonce` của luồng OIDC.

### Nonce khác OAuth state và PKCE

- **`state`** gắn authorization response với request của client và được dùng trong CSRF defense theo mô hình OAuth.
- **PKCE** ràng buộc authorization code với `code_verifier` của client, giảm một số kiểu chặn mã authorization.
- **DPoP nonce** ràng buộc proof request với challenge mới của server, hỗ trợ chống pre-generation.

Một ứng dụng có thể cần cả **state, PKCE, OIDC nonce và DPoP nonce** tùy giao thức triển khai. Chúng không thay thế lẫn nhau.

## 28. Nonce có chống double payment hoặc tạo đơn trùng không?

Không tự động. Một client có thể tạo **hai DPoP proof hợp lệ khác nhau** cho cùng một lệnh thanh toán:

```text
POST /payments, amount=100, proof P1, jti=J1 -> hợp lệ.
POST /payments, amount=100, proof P2, jti=J2 -> cũng hợp lệ.
```

Nonce/replay cache không biết hai request đó có cùng **ý định thanh toán** hay không. Để tránh double charge, Payments API cần các biện pháp riêng:

- **Idempotency-Key** gắn với thao tác nghiệp vụ.
- Unique constraint/giao dịch atomic tại ledger/payment record.
- Ràng buộc idempotency key với user/tenant/merchant/body hash theo policy.
- Không thực hiện lại giao dịch đã commit khi client retry.
- Audit đầy đủ trạng thái pending/success/failure của payment.

Đừng dùng DPoP `jti` như **idempotency key** vì client phải tạo `jti` mới cho proof mới. Tính duy nhất của proof không mang cùng ngữ nghĩa với tính duy nhất của yêu cầu nghiệp vụ.

**Replay protection của credential và idempotency của giao dịch là hai tầng bổ trợ, không thể thay thế.**

## 29. Các sai lầm triển khai nonce phổ biến

| Sai lầm | Vì sao sai | Thiết kế đúng |
| --- | --- | --- |
| Coi DPoP nonce luôn chỉ dùng một lần | RFC 9449 cho phép một nonce dùng với nhiều proof trong cửa sổ | Kiểm nonce recent, dùng `jti` để phát hiện proof replay |
| Chỉ có nonce, không có signature verification | Attacker có thể copy nonce | Kiểm chữ ký và key binding |
| Chỉ kiểm `iat`, không kiểm `jti` | Proof có thể replay trong cửa sổ | Dùng replay marker atomic khi yêu cầu strict replay protection |
| Sinh nonce bằng timestamp/`Math.random` | Dễ dự đoán hoặc entropy không đủ | Dùng CSPRNG hoặc nonce có MAC/entropy phù hợp |
| Dùng nonce của AS tại RS | Khác bên phát hành và ngữ cảnh | Phân tách nonce AS/RS |
| Client sửa payload JWT nhưng giữ chữ ký | Chữ ký không còn hợp lệ | Ký proof mới, `jti` mới |
| Lấy `htu` từ header client tùy ý khai | URI có thể bị giả để bypass | Tin proxy metadata được cấu hình, normalize đúng |
| So URI bằng substring/prefix | Proof endpoint khác có thể bị chấp nhận | Kiểm method và target URI chuẩn |
| Bỏ `ath` hoặc `cnf.jkt` | Proof có thể không gắn với token đúng | Kiểm token hash và public-key binding |
| Cache replay chỉ local mỗi pod | Một proof có thể qua hai pod | Shared atomic state hoặc thiết kế tương đương |
| Dọn `jti` sớm hơn proof validity | Tạo cửa sổ replay lần nữa | TTL marker đủ dài |
| Store outage thì cho qua | Mất bảo đảm replay protection | Fail closed theo policy |
| Dùng nonce như access token | Nonce không chứng minh quyền | Token phải được AS cấp và RS xác minh |
| Coi DPoP bảo vệ toàn bộ body | `htu` không bao gồm query/body | TLS, validation, business idempotency |
| Coi DPoP là client authentication | DPoP chứng minh key possession, không thay thế mọi client auth | Dùng cơ chế auth client đúng registration |
| Coi OIDC `nonce` là DPoP nonce | Hai giao thức có trust boundary khác nhau | Tách namespace/verification |
| Revoke token nhưng vẫn chấp nhận vì nonce mới | Hai điều kiện độc lập | Kiểm token active và proof cùng lúc |
| Retry refresh token sau timeout không biết commit | Có thể kích hoạt rotation reuse detection | Xử lý unknown outcome riêng |
| Server cấp nonce quá dài trong response/log | Tăng DoS/privacy risk | Giới hạn length, không log secret/proof raw |

## 30. Kịch bản hoàn chỉnh: Orders API với opaque DPoP-bound token

Giả sử:

```text
AS issuer:        https://auth.example.com
RS:               https://api.example.com/orders
Client:           storefront-bff
Token T:          opaque, token_type=DPoP
Audience:         Orders API
Scope:            orders:read
Binding:          cnf.jkt = thumbprint(key K)
RS nonce window:  N-Orders-7
Proof JTI store:  shared across Orders replicas
```

### Bước 1 — AS cấp token

Client dùng grant hợp lệ và chứng minh sở hữu key K bằng DPoP proof. AS kiểm client/grant/resource theo policy rồi cấp opaque access token T gắn với `cnf.jkt` của K. Nếu AS yêu cầu nonce ở token endpoint, nó cấp **N-AS**, không phải N-Orders.

### Bước 2 — Client gọi Orders

Client gửi:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: DPoP <T>
DPoP: <signed-proof-with-jti-J1-and-maybe-nonce>
```

### Bước 3 — RS yêu cầu challenge

Nếu Orders yêu cầu nonce mà proof chưa có hoặc đã cũ, RS trả `401 use_dpop_nonce` kèm `DPoP-Nonce: N-Orders-7`. Client tạo proof mới có `jti=J2`, nonce N-Orders-7 rồi retry.

### Bước 4 — RS xác minh

RS introspect T qua AS và nhận metadata token, gồm `active`, `aud`, `scope`, `exp` và `cnf.jkt` theo hợp đồng DPoP. RS kiểm proof:

- Chữ ký từ key K.
- `htm=GET`, `htu=https://api.example.com/orders/123`.
- `ath` khớp T.
- `jti=J2` chưa seen trong context.
- `nonce=N-Orders-7` còn được chấp nhận.
- Audience Orders, scope, thời gian và owner/tenant hợp lệ.

### Bước 5 — Phát lại proof

Attacker gửi lại **nguyên proof J2**. Orders tra replay marker J2 và từ chối nếu đã seen. Nếu attacker chỉ có token T và proof cũ, không có key K để tạo proof mới, nên giảm đáng kể khả năng trình lại bearer credential đơn thuần.

### Bước 6 — Request khác dùng cùng nonce

Client hợp lệ gửi `GET /orders/124` với **proof mới J3** nhưng cùng nonce N-Orders-7 còn hiệu lực. RS **có thể** chấp nhận theo RFC 9449 nếu mọi điều kiện đúng. Không được từ chối chỉ vì N-Orders-7 đã xuất hiện trong proof J2 trước đó.

### Bước 7 — AS thu hồi T

AS thu hồi T; RS ngừng chấp nhận khi trạng thái mới được quan sát theo cache policy. Dù client có proof hợp lệ J4 và nonce mới, token T đã inactive vẫn bị từ chối.

| Tình huống | Kỳ vọng |
| --- | --- |
| T active, J2 mới, nonce đúng, binding đúng | Cho qua lớp xác minh token/proof, rồi kiểm quyền |
| Phát lại nguyên proof J2 | Từ chối nếu strict `jti` check |
| Proof J3 mới, cùng nonce đang còn hiệu lực | Có thể chấp nhận |
| Proof dùng nonce của AS ở Orders | Từ chối/challenge nonce Orders |
| Proof ký key khác `cnf.jkt` | Từ chối |
| `ath` không khớp T | Từ chối |
| Token T bị revoke, proof mới hợp lệ | Từ chối access token |
| Query/body khác nhưng proof `htm`/`htu` vẫn khớp | DPoP chưa đảm bảo idempotency; kiểm quyền và nghiệp vụ |
| Replay state Redis outage | Không tự cho qua nếu policy yêu cầu strict replay |

## 31. Ma trận kiểm thử nonce và replay protection

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Sinh 100.000 nonce bằng CSPRNG | Không dùng timestamp/`Math.random`; kiểm format và tính hợp lệ |
| Nonce client tự khai chưa từng được AS/RS cấp | Từ chối khi nonce bắt buộc |
| Nonce đúng receiver nhưng đã quá hạn | Từ chối/challenge nonce mới |
| Nonce AS được dùng tại RS | Không được chấp nhận |
| Nonce Payments được dùng tại Orders | Không được chấp nhận |
| Nonce N được dùng cho proof J1, rồi J2 khác nhau | Có thể được chấp nhận trong cửa sổ DPoP |
| Proof J1 được gửi lại y nguyên | Bị từ chối khi replay detection strict |
| JTI trùng giữa hai request song song tới hai replica | Chỉ một atomic insert thắng |
| Replay store trả timeout | Không cho request qua khi policy đòi seen marker |
| Replay store eviction sớm | Test phát hiện TTL không đạt bảo đảm |
| JTI là chuỗi cực dài | Validation/size limit hoặc hash storage chống DoS |
| `iat` quá cũ | Từ chối |
| `iat` tương lai vượt skew | Từ chối |
| Client clock skew nhưng nonce server hợp lệ | Xử lý theo nonce/time policy đã định nghĩa |
| DPoP JWT signature sai | Từ chối |
| `typ` hoặc algorithm sai | Từ chối |
| `htm` khác method thực | Từ chối |
| `htu` không đúng public target URI | Từ chối |
| Client giả `Forwarded` để thay `htu` | Proxy/backend không tin dữ liệu từ client |
| `ath` khác hash opaque access token thực | Từ chối |
| `cnf.jkt` introspection khác key của proof | Từ chối |
| Access token `active:false` | Từ chối dù nonce/proof đúng |
| Token active nhưng audience khác | Từ chối |
| Token active nhưng scope không đủ | `403 insufficient_scope` khi phù hợp |
| Client nhận AS `400 use_dpop_nonce` | Lưu đúng nonce AS và ký proof mới |
| Client nhận RS `401 use_dpop_nonce` | Lưu đúng nonce RS và ký proof mới |
| AS cấp nonce mới qua response thành công | Client dùng nonce mới cho request sau |
| Nhiều response nonce đến không đúng thứ tự | Client cập nhật state theo policy, không loop vô hạn |
| Client retry proof cũ mà không ký lại | Từ chối |
| Refresh token rotation response mất sau commit | Không retry refresh token cũ mù |
| Hai RS region không chia sẻ replay state | Test chỉ ra giới hạn strict single-use |
| Restore cache state cũ | Không hồi sinh proof đã seen theo security policy |
| DPoP key bị lộ cùng token | Nhận diện rằng nonce không cứu được hoàn toàn runtime compromise |
| POST payment hai proof JTI khác nhau | Business idempotency vẫn chặn double charge |
| Logs/traces/metric | Không ghi raw token/proof/private key; hạn chế metadata nhạy cảm |

Các test cần có đồng hồ giả lập, request đa luồng, proxy và storage thật ở môi trường kiểm thử. Chỉ test “nonce khớp một lần” là không đủ để đánh giá DPoP replay protection trong production.

## 32. Checklist production

### Authorization Server

- [ ] Nếu triển khai DPoP nonce tại token endpoint, dùng `use_dpop_nonce` và `DPoP-Nonce` đúng RFC 9449.
- [ ] Sinh nonce khó đoán bằng CSPRNG hoặc cơ chế xác thực có entropy phù hợp.
- [ ] Xác định nonce issuance, validity window và thay nonce theo policy.
- [ ] Không nhầm DPoP nonce với `jti` hoặc OIDC nonce.
- [ ] Kiểm proof signature, `htm`, `htu`, `iat`/nonce, `jti` và client/grant theo contract.
- [ ] Ràng buộc access token DPoP với public key; không cấp token bằng proof sai.
- [ ] Có replay-store semantics rõ nếu yêu cầu strict single-use proof.
- [ ] Không đưa raw token, private key, refresh token hoặc proof vào log.
- [ ] Không hạ cấp sang chấp nhận proof thiếu nonce sau khi đã yêu cầu.

### Resource Server

- [ ] Không chấp nhận opaque bearer token bị lộ chỉ nhờ nonce tự khai của client.
- [ ] Nếu token_type DPoP, kiểm `Authorization: DPoP` cùng proof JWT đúng format.
- [ ] Introspect opaque token qua AS được tin cậy, kiểm `active`/issuer/audience/scope/`exp`.
- [ ] Kiểm `cnf.jkt` từ metadata token với key của proof.
- [ ] Kiểm `ath` hash của raw opaque token.
- [ ] Kiểm `htm`/`htu` đúng request, nhận diện URI gốc qua trusted proxy.
- [ ] Nếu yêu cầu RS nonce, trả `401 use_dpop_nonce` + `DPoP-Nonce`.
- [ ] Cho phép nhiều proof có `jti` khác nhau sử dụng cùng DPoP nonce đang còn hạn.
- [ ] Nếu cần strict replay prevention, dùng atomic shared `jti` store và TTL đủ.
- [ ] Fail closed khi không có dữ kiện chứng minh token/proof hợp lệ.
- [ ] Kiểm quyền owner/tenant/ACL và idempotency nghiệp vụ riêng.

### Client và vận hành

- [ ] Giữ DPoP private key an toàn; không log và không truyền cho RS/AS.
- [ ] Nonce cache phân biệt AS/RS và receiver; không một biến global cho mọi endpoint.
- [ ] Sau challenge, ký proof mới với nonce đúng và `jti` mới.
- [ ] Có retry budget và xử lý concurrent nonce updates.
- [ ] Phân biệt challenge `use_dpop_nonce` với timeout chưa rõ kết quả refresh rotation.
- [ ] Giám sát challenge rate, nonce mismatch, replay rejection, store latency/eviction.
- [ ] Kiểm thử proxy/public URI, multi-region và replay race.
- [ ] Định nghĩa retention cho nonce window, seen-jti và dữ liệu audit.
- [ ] Không coi DPoP nonce là idempotency key cho payment/order.
- [ ] Có phương án recovery khi store mất state mà không tuyên bố strict replay prevention sai thực tế.

## 33. Câu hỏi tự kiểm tra

**1. Nonce là gì?**  
Một giá trị dùng để ràng buộc thông điệp/proof với challenge và hỗ trợ kiểm tính mới. Ngữ nghĩa dùng một hay nhiều lần tùy giao thức.

**2. DPoP server-provided nonce trong RFC 9449 có bắt buộc chỉ được dùng một lần không?**  
Không. Server có thể chấp nhận cùng nonce trong nhiều proof mới, mỗi proof có `jti` riêng, trong cửa sổ nonce hợp lệ.

**3. `jti` có vai trò gì?**  
Định danh riêng cho từng DPoP proof, giúp server nhận diện proof bị phát lại trong cửa sổ chấp nhận.

**4. Nếu proof P1 có nonce đúng nhưng `jti` đã seen, có nên chấp nhận không?**  
Không khi hệ thống thực thi strict `jti` replay detection. Nonce đúng không ghi đè quy tắc chống phát lại.

**5. Opaque bearer token bình thường có tự chống replay nhờ khó đoán không?**  
Không. Khó đoán giảm nguy cơ đoán trúng; nếu token bị đánh cắp, attacker có thể trình bearer token còn hạn.

**6. DPoP proof là JWT có khiến opaque access token thành JWT access token không?**  
Không. Proof được ký ở tầng request, còn access token vẫn có thể là opaque reference token.

**7. Tại sao phải kiểm `ath`?**  
Để ràng buộc DPoP proof với **giá trị access token** được trình, tránh dùng proof hợp lệ của token khác.

**8. `cnf.jkt` có tác dụng gì?**  
Liên kết access token với public key; RS phải xác minh key thumbprint của proof khớp binding đó.

**9. AS và RS có thể dùng chung nonce vừa cấp không?**  
Không tự động. RFC 9449 quy định nonce của AS và RS là riêng theo bên cấp, không nhầm lẫn.

**10. AS yêu cầu nonce trong token request trả lỗi gì?**  
Thường `HTTP 400` với `error=use_dpop_nonce` và header `DPoP-Nonce` theo RFC 9449.

**11. RS yêu cầu nonce cho protected resource trả lỗi gì?**  
`HTTP 401` với `WWW-Authenticate: DPoP error="use_dpop_nonce"` và header `DPoP-Nonce`.

**12. Vì sao `GET seen -> SET seen` không chống replay đủ trong cluster?**  
Hai replica có thể cùng thấy chưa seen rồi cùng chấp nhận. Cần thao tác insert-if-absent nguyên tử.

**13. Nonce chứa timestamp rõ ràng nhưng không có phần ngẫu nhiên/xác thực có tốt không?**  
Không. Giá trị dễ đoán, attacker có thể dựng trước. Dùng CSPRNG hoặc một cơ chế nonce được xác thực với entropy phù hợp.

**14. Một nonce mới có làm token đã revoked active lại không?**  
Không. Token validity và proof freshness là hai điều kiện khác nhau.

**15. Có thể dùng `jti` làm idempotency key cho payment không?**  
Không nên. `jti` mới cho mỗi proof, còn idempotency key biểu diễn **cùng một ý định nghiệp vụ** qua các lần retry.

**16. Nếu RS replay cache outage, có thể cho mọi proof qua để bảo đảm uptime không?**  
Không nếu chính sách đòi strict proof replay prevention. Cần fail closed hoặc chế độ fallback đã đánh giá và công bố giới hạn.

**17. OIDC ID Token nonce và DPoP nonce có cùng nguồn cấp không?**  
Không. ID Token nonce do RP/client dùng để ràng buộc authentication flow; DPoP nonce do AS/RS cấp cho proof request.

**18. Nếu attacker chiếm cả DPoP private key và runtime, nonce có ngăn hoàn toàn không?**  
Không. Attacker có thể tạo proof mới với nonce đúng; cần thêm bảo vệ key, workload, revocation, giám sát và hạn quyền.

## 34. Tài liệu tham khảo

- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): nguồn trọng tâm của `jti`, `htm`, `htu`, `iat`, `ath`, `nonce`, `DPoP-Nonce` và replay protection; xem đặc biệt Sections 4–9 và 11.1–11.3.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, metadata và xác minh opaque access token tại RS.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bản chất bearer token và các rủi ro khi credential bị lấy cắp.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): các biện pháp bảo vệ access/refresh token, replay, sender binding và best practices.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): client, AS, RS, grant, access/refresh token và token endpoint.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): giải pháp sender constraint dựa trên TLS/chứng chỉ.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): claim `jti`, `iat` và ngữ nghĩa thời gian trong JWT.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html): phân biệt code verifier/challenge với nonce của proof DPoP.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): làm token/grant không còn hợp lệ trước expiry.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): tham số/claim `nonce` của ID Token, không đồng nhất với DPoP nonce.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): triển khai OAuth với ranh giới tin cậy, PKCE và các khuyến nghị bảo vệ token.

> **Ghi nhớ:** Nonce giúp server kiểm **độ mới của một proof** trong giao thức có ràng buộc mật mã; nó không tự biến một opaque bearer token thành token chống phát lại. Với DPoP theo RFC 9449, **nonce do AS/RS cấp có thể được dùng nhiều lần cho các proof mới trong một cửa sổ**, còn **`jti` phải mới cho mỗi proof** và có thể được RS/AS lưu để phát hiện proof bị phát lại. Chữ ký, `htm`/`htu`, `ath`, `cnf.jkt`, thời gian, introspection, audience/scope và authorization nghiệp vụ đều phải được kiểm cùng nhau. Replay protection chính xác đòi hỏi **receiver-specific nonce, atomic replay store, TTL phù hợp, không hạ cấp khi state lỗi và test nhiều replica**.
