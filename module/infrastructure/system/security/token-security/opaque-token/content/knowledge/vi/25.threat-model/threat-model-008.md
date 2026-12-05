# Authorization Server compromise: mô hình đe dọa khi máy chủ cấp quyền OAuth 2.0 bị xâm nhập

## 1. Vấn đề cốt lõi: khi nguồn cấp và xác minh token không còn đáng tin

Trong OAuth 2.0, **Authorization Server (AS)** là thành phần phát hành access token cho Client sau khi kiểm tra grant, Client, scope, resource/audience và chính sách liên quan. Với **opaque access token**, **Resource Server (RS)** thường hỏi AS qua **token introspection (RFC 7662)** để biết token còn `active` hay không và được dùng ở đâu.

Nếu AS bị xâm nhập, điều gì xảy ra?

- Kẻ tấn công có thể **phát hành token không được phép** nếu kiểm soát logic/token store cấp phát.
- Kẻ tấn công có thể **trả lời introspection sai** nếu kiểm soát endpoint hoặc nguồn trạng thái mà endpoint tin cậy.
- Kẻ tấn công có thể **đọc hoặc thao túng refresh token, grant, client credential, scope, audience, expiration và revocation state** tùy quyền đã chiếm được.
- Với hệ thống dùng **JWT access token**, nếu khóa ký hoặc khả năng ký bị chiếm, kẻ tấn công có thể tạo JWT được RS chấp nhận nếu không còn biện pháp kiểm soát độc lập.
- Kẻ tấn công có thể **che dấu sự cố** bằng việc sửa log, xóa audit, đổi cấu hình issuer hoặc tạo quyền quản trị lâu dài.

Điểm khó nhất không phải “một token có thể bị đánh cắp” mà là **cơ chế được dùng để quyết định một token có đáng tin không cũng đã bị thao túng**. RS gọi introspection thêm một lần **không đủ** nếu chính AS trả lời đã bị kiểm soát.

Chương **Threat model**, bài **“Authorization server compromise”**, thuộc module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Bài phân tích mức độ xâm nhập khác nhau, các trust boundary, ảnh hưởng tới opaque token so với JWT, tác động của cache/revocation, biện pháp phòng vệ và quy trình ứng cứu. Phạm vi được đặt trong hệ OAuth với Client, AS, RS, scope, audience và vòng đời token.

> **Nguyên tắc:** Khi chính **nguồn có thẩm quyền cấp và chứng thực token** bị xâm nhập, phải đánh giá lại độ tin cậy của **token, metadata, khóa, grant và sự kiện bảo mật**. Các lớp bảo vệ ở RS vẫn có giá trị, nhưng không được xem một phản hồi `active:true` từ AS đang bị nghi ngờ là bằng chứng độc lập cho sự an toàn.

## 2. Xác định tài sản cần bảo vệ

Threat modeling bắt đầu từ tài sản và mục tiêu an ninh, không từ danh sách công cụ tấn công.

| Tài sản | Giá trị bảo mật | Hậu quả nếu bị xâm phạm |
| --- | --- | --- |
| **Opaque access token thô** | Bearer credential cho RS | Truy cập API trong phạm vi còn hiệu lực nếu không có sender-binding |
| **Refresh token** | Có thể xin access token mới theo grant | Duy trì truy cập trái phép, replay/rotation abuse |
| **Token state / grant store** | Quan hệ token–Client–subject–scope–audience–expiry–revocation | Sửa quyền, trạng thái hoạt động hoặc làm lộ dữ liệu nhạy cảm |
| **JWT signing key / khả năng ký** | Nguồn xác thực JWT từ AS | Tạo token được RS coi là do issuer hợp lệ ký |
| **HMAC key tra opaque token** | Digest lookup token state | Suy giảm bảo vệ kho token; có thể làm AS không tra được token khi bị sửa |
| **Introspection endpoint và credential RS** | Cung cấp trạng thái token cho RS được phép | Trả `active` giả, tiết lộ metadata, từ chối dịch vụ |
| **OAuth Client registration/secret/key** | Danh tính Client và grant được phép | Giả mạo Client, yêu cầu quyền ngoài phạm vi được cấp |
| **User session, account security state** | Chứng cứ xác thực người dùng và trạng thái an ninh | Chiếm phiên, bỏ qua yêu cầu xác thực lại |
| **Issuer metadata/JWKS/discovery** | RS nhận diện issuer, endpoint và khóa tin cậy | Dẫn RS tin sai nguồn hoặc sai khóa |
| **Audit, logs, alert và recovery config** | Phát hiện, điều tra, khôi phục sau sự cố | Che giấu hoạt động, kéo dài persistence, khó xác định thời gian xâm nhập |
| **API nghiệp vụ và dữ liệu** | Đơn hàng, tài khoản, thông tin riêng tư | Đọc/sửa/xóa dữ liệu nếu RS chỉ dựa vào token |

Không phải mọi tài sản nằm cùng một hệ thống vật lý. Một triển khai có **IdP**, **AS**, **KMS/HSM**, database và service quản lý Client tách biệt; mức độ ảnh hưởng tùy ranh giới thực tế và quyền của thành phần bị xâm nhập.

## 3. Định nghĩa rõ “AS compromise” thay vì một nhãn chung

**AS compromise không phải một biến boolean**. Phải xác định cụ thể khả năng attacker có được.

| Cấp độ/vùng bị ảnh hưởng | Kẻ tấn công có thể làm gì? | Điều chưa nên kết luận |
| --- | --- | --- |
| **Chỉ đọc backup/database** | Đọc metadata, raw token nếu hệ thống lưu thô, digest và trạng thái grant | Chưa chắc sửa được token state hay điều khiển introspection |
| **Ghi được bảng token/grant** | Thay trạng thái, scope/audience, revoke flag hoặc tạo bản ghi tùy schema/validation | Chưa chắc nắm khóa JWT hoặc code thực thi |
| **Lộ client secret/RS credential** | Giả một Client hoặc RS trong quyền mà credential đó cho phép | Chưa chắc có quyền admin toàn AS |
| **Lộ JWT signing private key** | Tạo chữ ký hợp lệ cho JWT theo khóa bị lộ | Chưa chắc sửa được opaque token store |
| **Chiếm quyền gọi KMS/HSM Sign** | Có thể dùng signing oracle để ký dù private key không xuất được | Chưa chắc trích xuất được key bytes |
| **RCE trong AS process** | Đọc token/credential đi qua tiến trình, thay quyết định cấp token/introspection | Chưa mặc định kiểm soát mọi vùng/KMS nếu IAM còn ranh giới |
| **Chiếm quyền cấu hình/admin AS** | Đổi Client registration, scope, issuer/trust, grant policy, khóa hoặc endpoint | Chưa chắc các RS độc lập sẽ chấp nhận cấu hình mới |
| **Chiếm deployment/CI/CD của AS** | Cài mã độc persistent, tái xâm nhập sau restart | Phụ thuộc kiểm soát build, ký artifact và quyền rollout |
| **Chiếm toàn bộ trust domain** | Điều khiển issuer, keys, state và introspection cùng lúc | Mọi chứng cứ từ cùng trust domain phải bị coi là không độc lập |

Khi báo cáo sự cố, nên mô tả theo **khả năng thực tế đã quan sát hoặc chưa loại trừ**. Ví dụ “read-only token DB exposure” khác hẳn “AS runtime + signing privileges compromised”; biện pháp thu hồi và phục hồi có thể khác nhiều.

### Định nghĩa mục tiêu bảo vệ

1. **Confidentiality:** Không lộ bearer/refresh token, Client secret, user metadata và quyền truy cập.
2. **Integrity:** Chỉ cấp token/grant hợp lệ; metadata introspection, scope/audience/revocation không bị giả mạo.
3. **Availability:** Token hợp lệ được kiểm tra đúng, nhưng không vì outage mà bỏ qua kiểm tra.
4. **Accountability:** Hoạt động cấp token, thay quyền, dùng key và revoke để lại bằng chứng audit đáng tin.
5. **Containment:** Một issuer/tenant/Client bị ảnh hưởng không kéo theo mọi issuer và RS khác.

## 4. Sơ đồ tin cậy và những trust boundary chính

```mermaid
flowchart LR
    C[OAuth Client] -->|OAuth grant / refresh| A[Authorization Server]
    A -->|Access token| C
    C -->|Access token + proof nếu yêu cầu| R[Resource Server]
    R -->|Authenticated introspection| A
    A -->|Token / grant state| D[(Token store)]
    A -->|Sign / verify secrets| K[KMS hoặc HSM]
    A -->|Security/audit event| E[Independent audit sink]
    R -->|Business authorization| B[(Resource / tenant policy)]
    R -->|Signals| E
    E -->|Alert| O[Security operations]
```

Các đường cần xác định rõ:

- **Client → AS:** Client proof, authorization code + PKCE, refresh token, scope/resource yêu cầu, giao diện đăng nhập.
- **AS → Client:** Access/refresh token và thời hạn.
- **Client → RS:** Bearer hoặc DPoP/mTLS-bound token; đây là nơi credential bị trình.
- **RS → AS:** Introspection qua TLS, caller authentication/authorization; metadata trả về phải ràng buộc với issuer được cấu hình.
- **AS → token store:** Đọc/ghi state; kiểm soát integrity/consistency và access policy.
- **AS → KMS/HSM:** Quyền tạo/đọc/rotate/Sign phải tách biệt và được audit.
- **RS → business policy:** Quyền trên từng bản ghi có thể được kiểm tra độc lập với “token active”.
- **AS/RS → independent audit:** Bằng chứng nên đi tới hệ thống mà tài khoản runtime AS **không có quyền xóa hay sửa lịch sử**.

Nếu AS đã bị kiểm soát, **AS và token store mà nó có toàn quyền ghi thường không còn là hai nguồn độc lập**. Ngược lại, RS có policy cố định riêng, KMS có phê duyệt tách vai trò và audit sink độc lập có thể giữ lại những ranh giới an toàn quan trọng.

## 5. Phân tích STRIDE trên hệ OAuth

STRIDE là khung để không bỏ sót các nhóm đe dọa:

| STRIDE | Ví dụ liên quan AS compromise | Kiểm soát tiêu biểu |
| --- | --- | --- |
| **Spoofing — giả mạo** | Attacker giả Client, user session, issuer hoặc RS introspection caller | Client auth, issuer pinning, xác thực đầu cuối, MFA/PAM |
| **Tampering — sửa dữ liệu** | Chỉnh grant, `active`, `scope`, `aud`, `revoked_at` hoặc JWKS | Tách quyền ghi, kiểm soát cấu hình, audit bất biến, policy độc lập |
| **Repudiation — chối bỏ** | Xóa log phát hành token hoặc sử dụng signing key | Audit sink độc lập, tương quan request ID, chống sửa lịch sử |
| **Information disclosure** | Lộ refresh token, raw bearer, user mapping, secret | Token hashing at rest, TLS, log redaction, IAM/KMS |
| **Denial of service** | Revoke toàn bộ grant, xóa key, tắt introspection, làm RS cache miss | Runbook, redundancy, rate limiting, fail-closed có kiểm soát |
| **Elevation of privilege** | Phát token có scope/audience vượt grant, tự cấp quyền admin | Least privilege, policy approval, RS object-level authorization |

**STRIDE không tự xếp mức nghiêm trọng**. Để ưu tiên cần thêm khả năng thực thi, phạm vi quyền bị chiếm, tài sản thực tế, khả năng phát hiện và chi phí phục hồi. Một token đọc đơn hàng không gây cùng thiệt hại với token có thể chuyển tiền hoặc quản trị IAM.

## 6. Những đường tác động từ AS compromise tới RS

```mermaid
flowchart TD
    X[Attacker có quyền trong AS trust domain]
    X --> A[Điều khiển phát token]
    X --> B[Điều khiển token / grant state]
    X --> C[Điều khiển introspection]
    X --> D[Điều khiển key / metadata issuer]
    A --> E[Token được cấp trái policy]
    B --> F[Grant, scope, audience hoặc revocation bị sửa]
    C --> G[Response active / metadata bị giả]
    D --> H[JWT / JWKS được RS tin sai]
    E --> I[RS kiểm tra token theo nguồn tin]
    F --> I
    G --> I
    H --> I
    I --> J{RS có policy độc lập và sender constraint?}
    J -- Có --> K[Giới hạn một số quyền/đường tấn công]
    J -- Không hoặc thiếu --> L[Nguy cơ truy cập API trái phép]
    K --> M[Không bảo đảm an toàn nếu AS có thể phát token cho attacker]
```

Một **opaque token trông như chuỗi ngẫu nhiên** không tự chứng minh do AS hợp lệ cấp. Nếu AS bị chiếm và có thể tạo bản ghi token, attacker có thể tạo một opaque token mới hợp lệ về mặt lookup. Nếu attacker có thể điều khiển introspection response, nó có thể khiến RS thấy `active:true` cho một token không đáng được chấp nhận.

Với JWT, RS có thể kiểm chữ ký cục bộ, nhưng nếu signing key hoặc signing service đã bị lạm dụng, chữ ký đúng **chưa chứng minh token được cấp theo grant hợp lệ**.

## 7. Tình huống A — chỉ lộ database token: khác chiếm AS runtime

Giả sử AS dùng opaque reference token với CSPRNG và lưu:

```text
token_lookup_digest = HMAC-SHA-256(lookup_key, raw_token)
grant_id            = G42
client_id           = orders-mobile
scope               = orders.read
audience            = orders-api
expires_at          = ...
revoked_at          = null
```

Kẻ tấn công **chỉ đọc được backup database**, không có `lookup_key` và không đọc log/token thô. Nếu raw token đủ entropy, kẻ tấn công thường **không thể lấy ngay giá trị bearer credential dùng được** từ digest. Đây là lợi ích của **hash/HMAC token at rest**.

Nhưng database vẫn có thể lộ:

- Subject/Client/grant relationships và lịch sử cấp quyền.
- Dữ liệu cá nhân hoặc metadata liên kết nhiều hệ thống.
- Cấu trúc schema và thông tin vận hành hữu ích cho tấn công khác.

**Giới hạn:** Hash at rest không bảo vệ nếu attacker **điều khiển AS runtime**, có quyền đọc token thô ở thời điểm issuance/introspection hoặc có thể chèn bản ghi token mới. Không được kết luận “đã hash thì không cần ứng cứu” khi phạm vi compromise chưa được làm rõ.

### Nếu database vừa bị đọc vừa bị ghi?

Khi có quyền sửa, attacker có thể thay grant/token state hoặc dữ liệu authorization. **HMAC digest giúp chống đảo ngược token từ DB**, nhưng không tự bảo vệ **integrity của row khác** (scope, audience, revoked flag) nếu những field đó không có kiểm soát integrity/phân quyền độc lập.

Nên tách **read-only DB exposure** với **write access/DB admin compromise** trong đánh giá và kế hoạch hồi phục.

## 8. Tình huống B — AS có thể trả introspection giả

Theo **RFC 7662**, RS được phép gọi introspection endpoint của AS để xác minh trạng thái token. Ví dụ response hợp lệ về cấu trúc:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "orders-mobile",
  "sub": "user-123",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

**`active` là trường bắt buộc trong một introspection response thành công**. Các trường như `iss`, `aud`, `scope`, `exp` là **tùy chọn theo RFC 7662**, nhưng có thể bắt buộc theo hợp đồng AS–RS.

Khi endpoint đã bị điều khiển, attacker có thể:

1. Trả `active:true` cho token bị revoke hoặc không được cấp đúng quy tắc.
2. Tăng `scope` hoặc thay `aud`/`sub` trong metadata.
3. Trả `active:false` hàng loạt để gây gián đoạn.
4. Cung cấp dữ liệu khác nhau cho từng RS, làm khó phát hiện.

**TLS và RS client authentication bảo vệ kênh và quyền truy cập endpoint**, nhưng **không làm một endpoint thật đã bị chiếm trở nên trung thực**. Một response qua HTTPS từ tên miền chính thức có thể vẫn là dữ liệu giả nếu ứng dụng phía AS đã bị attacker thao túng.

```mermaid
sequenceDiagram
    autonumber
    participant C as Bên trình token
    participant R as Resource Server
    participant A as AS introspection bị kiểm soát
    participant P as Policy độc lập tại RS
    C->>R: Bearer T1
    R->>A: POST /introspect token=T1
    A-->>R: active=true, scope=orders.admin
    R->>P: Kiểm tra route, tenant, object entitlement
    P-->>R: T1 không tự có quyền trên mọi object
    R-->>C: Chỉ cho phép nếu mọi kiểm tra độc lập đạt
```

**Lưu ý:** Nếu RS dựa hoàn toàn vào `sub`/scope do AS bị chiếm cung cấp, ngay cả policy “user này chỉ xem đơn hàng của chính mình” cũng có thể bị vượt qua bằng **giả mạo subject**. Quyền trên bản ghi là lớp bảo vệ thêm, **không phải bảo đảm độc lập tuyệt đối** khi danh tính đầu vào của policy đã bị thao túng. Phải xác định policy tin dữ liệu nào.

## 9. Tình huống C — khả năng phát hành opaque token bị chiếm

Một attacker có quyền trong AS có thể cố phát hành token cho:

- Client giả hoặc Client bị chiếm credential.
- Scope ngoài grant đã được người dùng/organization chấp nhận.
- Audience của RS khác hoặc một API nhạy cảm.
- Subject/tenant không thuộc phiên xác thực hợp lệ.
- Thời hạn quá dài hoặc refresh token không tuân thủ rotation.

Ví dụ một grant đúng chỉ cho:

```text
client_id     = orders-report
allowed_scope = orders.read
resource      = https://orders-api.example.test
subject       = user-123
```

AS bị chiếm có thể tạo metadata token:

```text
client_id = orders-report
scope     = orders.read orders.write billing.admin
audience  = https://billing-api.example.test
sub       = user-987
exp       = far_future
```

Nếu RS chỉ dựa vào AS và không có policy hạn chế **issuer–client–audience–route** đã được phê duyệt độc lập, quyền trái phép có thể đi sâu vào API.

**Không phải mọi AS compromise đều cho phép hành vi này**; chỉ khi attacker có quyền trong issuance path hoặc nguồn state/keys tương ứng. Threat model phải dựa trên quyền thực tế, không gộp với trường hợp chỉ đọc log.

## 10. Tình huống D — lộ khóa JWT ký token

Khác opaque access token có trạng thái tại AS, **JWT access token** thường có thể được RS xác minh cục bộ bằng **chữ ký và claim**. Nếu private signing key bị lộ hoặc signing service được attacker sử dụng:

- Attacker có thể tạo JWT có chữ ký được chấp nhận nếu RS vẫn tin khóa đó.
- Claim `iss`, `aud`, `sub`, `scope`, `exp` có thể trông hợp lệ với một verifier chỉ kiểm chữ ký/claim.
- Các JWT đã phát trước đó cũng trở thành đối tượng cần đánh giá về khả năng kiểm chứng issuer hợp pháp.

```text
JWT validation thông thường:
  verify_signature(trusted_key)
  AND validate_iss_aud_exp_token_type
  AND enforce_scope_and_resource_rights

Khi trusted_key có thể bị attacker dùng:
  verify_signature(...) == true
  KHÔNG còn chứng minh việc cấp token tuân thủ policy AS.
```

**KMS/HSM không tự loại bỏ rủi ro.** Dù private key non-exportable, nếu AS process bị chiếm có quyền gọi API `Sign`, attacker có thể **lạm dụng signing oracle**. Do đó, cần kiểm soát **quyền sử dụng khóa**, không chỉ cấm xuất raw key.

Nếu xác nhận signing key đã bị compromise, RS cần **ngừng tin key hoặc issuer theo phạm vi sự cố**, phối hợp chuyển sang key được tạo trong môi trường sạch và xử lý JWT còn hạn. **Chỉ xoay khóa trong AS đang bị kiểm soát** không có nghĩa đã loại bỏ attacker.

## 11. Issuer, JWKS và discovery: chuỗi tin cậy có thể bị thao túng

Một RS không chỉ tin chữ ký; nó còn tin:

- **Issuer identifier** và trust domain được cấu hình.
- **JWKS** hoặc cơ chế phân phối public key theo issuer đáng tin.
- **Token introspection endpoint** đã biết.
- Chính sách **allowed algorithms, token type, audience, Client và RS**.

Đổi JWKS/public key trên máy chủ issuer đã bị chiếm có thể khiến RS chấp nhận một khóa mới của attacker **nếu RS tự động tin mọi thay đổi không có quy trình kiểm soát độc lập**.

Với OAuth metadata/discovery như **RFC 8414**, tự động khám phá endpoint có thể giúp vận hành, nhưng cần bảo đảm **issuer binding, TLS, cấu hình trust và quy trình thay đổi**. Không lấy một URL introspection/JWKS do Client đính kèm vào request rồi tự coi là issuer tin cậy.

### Rủi ro issuer confusion

Nếu RS chấp nhận nhiều issuer, `sub=user-123` của issuer A **không đồng nghĩa** cùng danh tính của issuer B. Một token đến từ issuer khác không được hưởng quyền của user A chỉ vì trùng `sub` hoặc `client_id`.

Các policy và cache key cần tách **issuer/tenant/resource**, không chỉ dùng token hoặc sub. Khi một issuer bị compromise, cơ chế **cô lập issuer** giúp tránh ảnh hưởng tới những issuer khác.

## 12. Compromise refresh token, grant và phiên đăng nhập

AS thường lưu hoặc xử lý:

- **Refresh token** và quan hệ token family.
- **Grant** được Client và người dùng cho phép.
- Client registration, scope và resource policy.
- Session/user security state nếu AS cũng đóng vai trò IdP.

Khi attacker có thể đọc **raw refresh token** (hoặc xuất token từ runtime), họ có thể cố xin access token mới trong thời gian còn hiệu lực. Nếu có quyền sửa token family state, attacker có thể làm sai cơ chế **rotation/reuse detection** hoặc che dấu refresh token đã bị trình lại.

Khi attacker có quyền thay **grant state**, việc thu hồi một token đơn lẻ có thể **không đủ** nếu grant bị tái kích hoạt hoặc attacker phát hành credential mới.

Với **public Client**, OAuth 2.0 Security BCP (**RFC 9700**) yêu cầu cơ chế bảo vệ chống refresh token replay phù hợp khi phát refresh token, chẳng hạn **rotation hoặc sender-constraining**. Nhưng các cơ chế đó dựa vào **AS thực thi trung thực trạng thái và ràng buộc**; khi chính AS bị chiếm ở mức đủ cao, không thể mặc định chúng vẫn được thực thi.

### Phân biệt lộ refresh token và quyền AS admin

Attacker chỉ giữ một refresh token bị đánh cắp có thể bị chặn bởi binding, rotation hoặc revoke. Attacker đã chiếm **quyền issuance/admin của AS** có thể có phạm vi lớn hơn, ví dụ tạo **grant/token mới** mà không cần refresh token cũ.

Đó là lý do ứng cứu AS compromise cần xem **trust root và quyền quản trị**, không chỉ danh sách refresh token bị nghi rò.

## 13. Sender-constrained token có giúp được gì khi AS bị chiếm?

**DPoP (RFC 9449)** và **mTLS certificate-bound access token (RFC 8705)** giúp ngăn việc một bên **chỉ có raw token** sử dụng token mà không có proof hoặc chứng chỉ đúng.

Nếu **kẻ tấn công chỉ đọc được bản sao token** nhưng không có khóa DPoP/chứng chỉ mTLS tương ứng, RS thực thi sender-binding có thể từ chối request.

Tuy nhiên, nếu attacker **điều khiển AS issuance**, họ có thể cố cấp **token mới ràng buộc với khóa/chứng chỉ do attacker kiểm soát**. Nếu RS tin metadata binding từ AS bị chiếm, sender-constraining **không tự chặn được token mới đó**.

| Tình huống | DPoP/mTLS có thể giảm rủi ro? | Giới hạn |
| --- | --- | --- |
| Raw bearer token bị lộ ở log | Không nếu token thực sự bearer-only | Bearer không đòi proof |
| Raw DPoP-bound token bị lộ, private key không lộ | **Có** | Cần RS verify `cnf.jkt`/DPoP proof đúng |
| Raw mTLS-bound token bị lộ, private key cert không lộ | **Có** | Cần RS verify peer cert/binding đúng |
| Attacker lấy cả token và proof key | Hạn chế | Không còn ưu thế đối với attacker giữ được key |
| AS có thể phát DPoP token mới bound với key attacker | Không tự chặn token mới | Cần kiểm soát grant/issuer/policy độc lập |
| AS đã revoke token nhưng RS cache còn positive | Không giải quyết stale cache | Cần TTL, invalidation và consistency |

**Không nhầm “sender-constrained” với “AS không thể giả mạo authorization”.** Proof xác nhận quyền sở hữu khóa tương ứng; **không xác nhận grant do AS cấp là đúng** nếu chính AS đã bị kiểm soát.

## 14. Vì sao scope, audience và object authorization vẫn cần?

Scope và audience giới hạn **token được phép làm gì và được dùng ở đâu**. Nhưng nếu AS bị chiếm, attacker có thể cố thay metadata ở nguồn. RS nên:

1. **Kiểm issuer đã cấu hình**, không suy issuer từ input chưa tin.
2. **Kiểm audience của RS**, không chỉ `active:true`.
3. **Kiểm scope yêu cầu cho route**, không tin mọi scope đều hợp lệ.
4. **Áp dụng resource-specific business authorization**, bao gồm tenant isolation và quyền trên bản ghi.
5. Nếu có yêu cầu cao, kiểm **policy độc lập giới hạn cặp Client–audience–route/permission** thay vì tin hoàn toàn một scope do AS mới trả.
6. Kiểm sender-binding khi token profile yêu cầu.

**Giới hạn cần nêu thẳng:** Nếu attacker khiến AS trả `sub` giả là quản trị viên, một RS lấy `sub` từ token làm bằng chứng danh tính tuyệt đối có thể vẫn bị lừa. Object-level authorization **chỉ độc lập ở phần quyền mà nó thực sự kiểm từ một nguồn không bị chiếm**, không độc lập về danh tính nếu lại tin chính AS.

Đối với thao tác rất nhạy cảm, có thể cần **approval, transaction signing, reauthentication hoặc chứng cứ khác ngoài token**. Những lựa chọn này là **policy nghiệp vụ cụ thể**, không phải yêu cầu RFC cho tất cả API.

## 15. Phân tích blast radius: không phải mọi Client và RS đều bị ảnh hưởng như nhau

Mức độ ảnh hưởng phụ thuộc việc chia trust domain:

| Kiểu cô lập | Lợi ích khi một AS bị chiếm | Ràng buộc thực tế |
| --- | --- | --- |
| **Issuer per environment** | Compromise staging không tự ảnh hưởng production | Không chia signing key, Client secret hoặc issuer validation giữa hai môi trường |
| **Issuer/realm per tenant hoặc nhóm rủi ro** | Có thể ngừng tin một issuer mà không tắt mọi tenant | Quản lý trust rõ, tránh issuer mix-up |
| **RS audience riêng** | Token cho orders-api không thể dùng ở billing-api nếu RS kiểm đúng | AS compromise có thể cố phát token cho cả hai nếu cùng trust root |
| **Scope tối thiểu** | Hạn chế token được cấp hợp lệ trước sự cố | Không thay thế kiểm integrity khi AS tự cấp scope rộng |
| **KMS key per issuer/realm** | Xoay/tháo một khóa có phạm vi rõ | Cần IAM riêng, audit và recovery |
| **AS runtime IAM tối thiểu** | RCE một workload không mặc định có quyền mọi database/key | Phải tách role và quyền thực tế |
| **Policy tại RS độc lập** | Chặn một số token trái rule theo Client/route/object | Danh tính do AS cung cấp có thể vẫn bị giả |
| **Independent audit/security operations** | Phát hiện và phục hồi sau AS compromise | Không để AS admin sửa/xóa bằng chứng |

Nếu cả mười microservice cùng tin một issuer có quyền phát token `admin` cho mọi API, **issuer đó là điểm tập trung rủi ro lớn**. Thiết kế threat model cần phản ánh thực tế này dù token là opaque hay JWT.

## 16. Những security invariant cần giữ

Một **invariant** là điều luôn phải đúng, kể cả khi hệ thống lỗi hoặc có attacker trong một thành phần:

1. **RS không cho phép token `active:false`** hoặc token chưa được xác minh.
2. **Issuer và audience được RS cấu hình tin cậy**, không lấy tùy ý từ token/request.
3. **Token sai sender-binding phải bị từ chối**; không fallback sang bearer.
4. **Grant và scope không được tự mở rộng** trong refresh ngoài chính sách được phê duyệt.
5. **Một refresh token đã tiêu thụ không được tiếp tục tạo successor**; transaction phải nguyên tử.
6. **Đổi/revoke token không được hồi sinh** chỉ vì cache, đồng hồ hoặc replica cũ.
7. **AS workload không được tùy ý xóa bằng chứng audit độc lập**.
8. **Quyền quản trị phát token cho scope nhạy cảm phải hạn chế** và được giám sát.
9. **Một issuer bị cô lập không được ảnh hưởng token validation của issuer khác**.
10. **Sự cố AS không được dẫn RS tự bật chế độ allow-all**.

Không thể bảo đảm tất cả invariant trong mọi kiểu compromise. Ví dụ nếu attacker chiếm **toàn bộ trust root**, invariant “token phải được AS cấp đúng policy” có thể không còn chứng minh được bằng dữ liệu AS. Đây chính là tín hiệu phải **cô lập nguồn tin hoặc cần nguồn chứng thực độc lập**, thay vì tìm một cờ cấu hình giúp tiếp tục tin kết quả từ AS.

## 17. Kiến trúc phòng ngừa: giảm quyền và bề mặt của AS

### Phân tách vai trò và workload

- **Issuance service** chỉ thực thi các grant/token flow được phê duyệt.
- **Introspection service** đọc dữ liệu cần xác minh và trả metadata theo quyền của RS.
- **Token store** phân quyền đọc/ghi theo bảng/operation, không cấp admin DB cho mọi workload.
- **KMS/HSM** cấp quyền ký/key usage tối thiểu; tách vai trò quản trị key và quyền gọi Sign khi có thể.
- **Administrative changes** như tạo Client có scope nhạy cảm, đổi issuer hoặc thay JWKS cần workflow được phê duyệt.
- **Security telemetry** ghi về đích độc lập mà runtime AS không có quyền xóa lịch sử.

Tách service **không tự tạo an toàn** nếu tất cả cùng chạy với một credential có quyền toàn bộ. Threat model phải kiểm tra **IAM binding, mạng, secret distribution và quyền hệ điều hành**.

### Hạn chế input và đường truy cập

- Bảo vệ các endpoint `/authorize`, `/token`, `/introspect`, `/revoke`, discovery/JWKS theo vai trò.
- Kiểm tra redirect URI, PKCE và Client authentication theo grant/profile.
- Rate limit, validate input size và không ghi request body chứa secret vào log.
- Không cho người dùng cung cấp URL introspection arbitrary gây SSRF/trust bypass.
- Không đặt admin console chung internet path với public token endpoint khi không có kiểm soát riêng.

**Không thể “vá” một AS đã bị compromise chỉ bằng cách thêm rate limit ở RS**. Rate limit giảm tác động một loại lạm dụng; cần phục hồi control plane đáng tin.

## 18. Bảo vệ signing key, HMAC key và secret manager

Khóa khác nhau có vai trò khác nhau:

| Secret/key | Dùng cho | Khi compromise |
| --- | --- | --- |
| **JWT signing private key** | Ký JWT access token/id token theo profile | Cần xác định JWT còn được RS tin, key rotation/distrust và phạm vi token giả |
| **HMAC lookup key cho opaque token** | Tính digest để tra token state | Cần đánh giá mức lộ DB, key version và khả năng lookup token cũ |
| **Client secret** | Xác thực confidential OAuth Client | Revoke/rotate secret, kiểm tra grant/token cấp qua Client đó |
| **RS introspection credential** | Cho RS truy cập token metadata | Rotate/disable, giám sát metadata queries, phân quyền caller |
| **DPoP private key** | Chứng minh bên trình token sở hữu khóa | Nếu lộ cả token, giảm hiệu quả sender-binding |
| **mTLS private key** | Xác thực TLS Client và chứng minh binding | Rotate chứng chỉ/token liên quan, kiểm tra PKI/revocation |
| **Encryption key cho backup/DB** | Bảo vệ dữ liệu at rest | Đánh giá có thể đọc backup hoặc dump hay không |

**Non-exportable key giúp giảm rò raw private key nhưng không ngăn lạm dụng API Sign** nếu AS bị chiếm có quyền sử dụng key. Cần theo dõi **số lượng/chủ thể gọi Sign**, cảnh báo signing pattern bất thường, policy approval cho key use nhạy cảm và IAM riêng.

### Rotation phải dựa trên môi trường sạch

Một nguyên tắc ứng cứu quan trọng: **không tạo khóa mới rồi đưa cho cùng AS runtime đang bị attacker kiểm soát** và coi đó là phục hồi. Phải loại bỏ persistence, thay workload/credential bị chiếm và chỉ cấp quyền với khóa mới cho môi trường đã thẩm định sạch.

Với opaque token lưu **HMAC digest một chiều**, không thể tính lại digest của token cũ dưới khóa mới chỉ từ digest cũ. Kế hoạch rotation có thể cần giữ khóa v1 tạm thời trong vùng xác minh được kiểm soát, token reissue hoặc thu hồi token cũ theo mức rủi ro. Khi key đã bị xâm nhập nghiêm trọng, **không ưu tiên compatibility bằng mọi giá** nếu không thể bảo đảm tính toàn vẹn.

## 19. Introspection endpoint: xác thực RS nhưng còn phải bảo vệ integrity

Một request introspection thông thường:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_opaque_access&token_type_hint=access_token
```

Theo **RFC 7662**:

- `active` xác định liệu token có hoạt động trong ngữ cảnh AS/caller hay không.
- `active:false` là thông tin RS phải dùng để từ chối; không cần AS giải thích lý do.
- Các trường khác như `scope`, `client_id`, `sub`, `aud`, `iss`, `exp` tùy chọn theo chuẩn nhưng có thể là bắt buộc theo hợp đồng.
- Endpoint cần xác thực/phân quyền caller; không công bố metadata token tùy ý.

**Nhưng khi AS bị kiểm soát**, một HTTP 200 kèm `active:true` có thể là thông tin sai. Bảo vệ RS cần:

1. Chỉ hỏi **đúng issuer/endpoint** đã cấu hình và TLS đáng tin.
2. Xác minh đủ dữ liệu theo hợp đồng; không “suy diễn” audience/scope bị thiếu.
3. Kiểm soát **issuer trust state** bên ngoài vùng AS đang nghi ngờ, để có thể tạm đình chỉ chấp nhận issuer/Client/route rủi ro.
4. Không xem một **introspection response lặp lại từ cùng AS** là bằng chứng độc lập mới.
5. Có kênh **incident communication và revocation/invalidation** được xác thực tới RS/gateway.

Một RS có thể không đủ dữ liệu tự đánh giá token được phát đúng grant khi AS đã bị chiếm. Trong tình huống trust bị mất, việc **tạm dừng chấp nhận token của issuer** có thể cần thiết dù ảnh hưởng availability.

## 20. Cache introspection: có thể giảm hoặc kéo dài tác động tùy thiết kế

RS thường cache metadata introspection dương để giảm tải AS. Khi AS bị chiếm, cache tạo hai mặt:

- **Trước sự cố**: một snapshot hợp lệ ngắn hạn có thể giúp RS tiếp tục kiểm tra những token đã xác minh, nhưng **không đủ bảo đảm an toàn nếu policy yêu cầu trạng thái revoke mới**.
- **Trong sự cố**: AS có thể trả `active:true` giả; cache RS có thể **giữ lại phản hồi giả** đến khi TTL hết.
- **Khi phục hồi**: nếu không xóa cache/đổi trust epoch, RS có thể tiếp tục chấp nhận metadata phát sinh trong giai đoạn compromise.

```text
positive_ttl = min(
    configured_max_positive_ttl,
    remaining_token_lifetime_if_known,
    revocation_staleness_budget,
    other_security_limits
)
```

**Không gia hạn TTL khi introspection lỗi**. Một cache entry dương từ AS trước đó cũng không nên được coi là bằng chứng đủ để **vượt qua lệnh phong tỏa issuer** của control plane bảo mật độc lập.

### Tách cache theo trust context

Key cache nên chứa **token fingerprint/HMAC nội bộ + issuer + RS identity + tenant + policy/trust epoch** khi các chiều này làm thay đổi quyết định. Nếu tổ chức tạm đình chỉ issuer hoặc tăng `trust_epoch`, RS có thể **invalidate hoặc không sử dụng snapshot cũ**.

Một lần thay đổi trust policy phải có đường propagate được bảo vệ. **Token chưa bị revoke riêng lẻ có thể vẫn cần bị từ chối** khi không còn tin nguồn phát hành.

## 21. RS phải fail closed khi nghi ngờ issuer bị chiếm

Không giống outage thông thường, ở đây câu hỏi không chỉ là **AS có trả lời được không** mà là **AS có còn đủ tin cậy không**.

| Trạng thái | Hành vi RS phù hợp |
| --- | --- |
| AS đáng tin, token `active:true`, metadata đầy đủ | Tiếp tục các kiểm tra audience, scope, binding và quyền |
| Token `active:false` | Từ chối |
| AS timeout, cache không còn hợp lệ | Không cấp quyền; trả lỗi dịch vụ phù hợp |
| Introspection trả thiếu metadata bắt buộc | Không tự mặc định token đủ quyền |
| Issuer bị control plane đánh dấu **SUSPENDED** | Từ chối token thuộc issuer theo policy, kể cả cache trước đó còn TTL |
| Issuer đang **RECOVERY** nhưng key/trust chưa được thẩm định | Không tự chấp nhận vì endpoint đã trả HTTP 200 |
| Issuer đã **RE-TRUSTED** theo quy trình | Chỉ chấp nhận token/keys/epochs được policy mới cho phép |

Không phải mọi API đều phải dùng cùng response code. Token thực sự không hợp lệ có thể nhận `401`. Nếu RS không thể xác minh do sự cố hạ tầng hoặc tổ chức tạm đóng một issuer, `503` hoặc thông điệp dịch vụ theo contract có thể phù hợp. **Phản hồi HTTP là chi tiết vận hành; bất biến bảo mật là không cấp quyền khi thiếu bằng chứng tin cậy.**

### Tránh tự động “fall back” sang nguồn kém tin

Nếu issuer primary đang bị nghi ngờ, **không tự chuyển sang endpoint introspection phụ không được cấu hình hoặc replica thuộc cùng trust domain** rồi cho rằng đã có chứng cứ độc lập. Failover chỉ có giá trị khi **trust và state consistency** đã được thẩm định.

## 22. Kiến trúc RS có trust gate độc lập với introspection

Một mô hình bảo vệ bổ sung là **issuer trust registry** do security control plane riêng quản trị. Registry không thay thế AS, chỉ cho RS biết **có nên còn tin token từ issuer này ở thời điểm hiện tại hay không**.

```yaml
# Ví dụ chính sách nội bộ, không phải schema OAuth hoặc RFC.
issuer_trust:
  issuer_id: primary-auth
  issuer_url: https://auth.example.test
  state: SUSPENDED
  trust_epoch: 14
  allowed_resource_servers:
    - orders-api
    - billing-api
  emergency_policy:
    deny_new_requests: true
    invalidate_positive_introspection_cache: true
    allow_bearer_fallback: false
```

Trình tự logic:

```text
1. Xác định issuer theo config/route/trust context đáng tin.
2. Kiểm issuer_trust.state trước khi dùng token/cache.
3. Nếu SUSPENDED -> không cấp quyền.
4. Nếu TRUSTED -> xác minh token qua AS/JWT theo profile.
5. Kiểm audience, scope, sender-binding, exp, object authorization.
6. Nếu policy thay đổi trust_epoch -> invalidate/re-evaluate cache.
```

**Chỉ có lợi nếu trust registry độc lập thực sự**: AS admin không có quyền đặt lại `state=TRUSTED`, thay registry URL hoặc xóa audit. Nếu cả AS và registry dùng cùng role admin bị chiếm, đường bảo vệ độc lập chỉ tồn tại trên sơ đồ.

Tính khả dụng của trust registry cũng cần thiết kế. Khi RS không đọc được registry, chính sách có thể dựa vào snapshot trust **có thời hạn, đã xác thực và ngắn** theo yêu cầu dịch vụ; không tự coi missing config là `TRUSTED`. Với API nhạy cảm, thường phải fail closed nếu không thể xác định trust state.

## 23. Mã giả RS: khóa issuer khi mất tin cậy

Ví dụ Node.js **giả mã** cho middleware có một lớp trust gate độc lập. Các hàm `loadTrustedIssuerPolicy`, `introspectOrVerify` và `authorizeObject` đại diện cho service đã được thẩm định:

```javascript
async function authorizeProtectedRequest(request, deps) {
  const presented = deps.readAuthorizationHeader(request);
  if (!presented?.token) {
    return { allowed: false, status: 401, reason: "missing_token" };
  }

  // Issuer được xác định từ cấu hình RS và route/client contract,
  // KHÔNG lấy trực tiếp từ một header do caller tự đặt.
  const issuerId = deps.resolveExpectedIssuer(request);
  const trust = await deps.loadTrustedIssuerPolicy(issuerId);

  if (!trust || trust.state !== "TRUSTED") {
    return {
      allowed: false,
      status: 503,
      reason: "issuer_not_trusted"
    };
  }

  const metadata = await deps.introspectOrVerify({
    issuerId,
    token: presented.token,
    trustEpoch: trust.epoch
  });

  if (!metadata || metadata.active !== true) {
    return { allowed: false, status: 401, reason: "invalid_token" };
  }
  if (!deps.issuerMatches(metadata.iss, issuerId) ||
      !deps.audienceMatches(metadata.aud, deps.expectedAudience(request))) {
    return { allowed: false, status: 401, reason: "wrong_token_context" };
  }
  if (!deps.isWithinTokenLifetime(metadata)) {
    return { allowed: false, status: 401, reason: "expired_token" };
  }
  if (!(await deps.senderBindingValid(request, presented, metadata))) {
    return { allowed: false, status: 401, reason: "sender_proof_failed" };
  }
  if (!deps.hasRequiredScope(metadata.scope, request)) {
    return { allowed: false, status: 403, reason: "insufficient_scope" };
  }
  if (!(await deps.authorizeObject(metadata, request))) {
    return { allowed: false, status: 403, reason: "object_forbidden" };
  }

  // Trong môi trường có rủi ro cao, có thể cần kiểm tra trust epoch
  // trước commit hành động nhạy cảm để tránh race với issuer suspension.
  return { allowed: true };
}
```

**Giới hạn minh họa:** Code chưa phân loại rõ **introspection outage** và token invalid, chưa xử lý toàn bộ JWT/DPoP/mTLS, cache, trust gate race hoặc các bước phê duyệt nghiệp vụ. Trong production, lỗi không thể xác minh phải được trả dưới loại lỗi riêng, **không giả vờ là token thực sự invalid**.

Nếu có **TOCTOU**: request đọc `TRUSTED` rồi issuer bị đình chỉ trước khi action chuyển tiền commit, ứng dụng nhạy cảm cần xác định **điểm kiểm tra trust có hiệu lực**, khóa/epoch/transaction guard hoặc cơ chế dừng hành động phù hợp. Một boolean đọc đầu request không bảo đảm tất cả side effects sau đó đều diễn ra dưới cùng trust state.

## 24. Phát hiện sớm AS compromise bằng những dấu hiệu nào?

Các tín hiệu từ AS phải được **đối chiếu với nguồn độc lập** vì attacker có thể sửa log nội bộ:

| Tín hiệu | Vì sao đáng chú ý | Nguồn đối chiếu |
| --- | --- | --- |
| Tăng token issuance đột ngột | Grant bị lạm dụng, signing service bị dùng sai | RS traffic, KMS signing logs, client telemetry |
| Token có scope/audience hiếm hoặc không thuộc Client policy | Khả năng phát quyền vượt grant | Allowed Client–scope–resource registry độc lập |
| Token `exp` quá dài | Bỏ qua lifetime policy | AS baseline, RS observed metadata |
| Refresh grant phát token sau khi grant revoked | State inconsistency hoặc bypass | Audit revoke, RS traffic, DB replication metrics |
| JWT ký bằng `kid` không thuộc rollout | Thay khóa ngoài kế hoạch | Independent key registry/KMS audit |
| JWKS hoặc discovery thay đổi bất thường | Thay trust metadata | GitOps/change approval và HTTP snapshots có kiểm chứng |
| Số lần gọi KMS Sign tăng bất thường | Signing oracle abuse | KMS/HSM logs độc lập AS |
| Introspection trả `active:true` cho token bị revoke đã xác minh | Manipulation/stale replica | Revoke commit log, consistency probes, canary token |
| Introspection response khác nhau giữa vùng/RS | Policy drift, bị thao túng theo caller | Cross-region synthetic checks |
| Số token từ Client credential không hoạt động tăng | Client registration/secret compromise | Client inventory, policy approvals |
| Audit bị mất/đứt chuỗi | Kẻ tấn công che dấu hoạt động | Append-only sink, SIEM, network/KMS logs |
| Thay admin role, deploy, secret hoặc IAM ngoài change window | Persistence hoặc privilege escalation | Identity provider, CI/CD, IAM audit |

**Một dấu hiệu đơn lẻ không nhất thiết chứng minh compromise.** Rolling key, autoscaling, marketing event hoặc AS replica lag có thể tạo tín hiệu. Cần phân loại **security incident vs lỗi vận hành**, nhưng không dùng sự không chắc chắn để vô điều kiện tiếp tục tin một issuer có bằng chứng mạnh bị chiếm.

## 25. Synthetic canary và sự nhất quán của quyết định introspection

Một cách phát hiện một số lỗi/tampering là tạo **canary token/credential** trong môi trường kiểm thử có kiểm soát:

1. Cấp token canary có scope/audience và `exp` biết trước.
2. Xác minh RS chỉ cho phép đúng route/permission.
3. Revoke token canary qua luồng có thẩm quyền.
4. Quan sát mọi đường introspection/RS có trả inactive và ngừng cấp quyền trong ngân sách đã quy định không.
5. Theo dõi các thay đổi bất thường về issuer, metadata, signing key và cache.

**Canary có giới hạn:** Nếu attacker kiểm soát AS ở mức cao và phân biệt được canary, nó có thể **trả lời đúng cho canary nhưng sai cho token thật**. Vì vậy canary giúp phát hiện một số sai lệch, **không chứng minh AS hoàn toàn đáng tin**.

Không dùng raw canary token làm dashboard label hoặc gắn quyền production nhạy cảm vào token thử. Test phải có quyền và không tạo giao dịch nghiệp vụ nguy hiểm.

## 26. Phân biệt điều tra sự cố với bước chặn khẩn cấp

Khi có nghi ngờ AS compromise, đội vận hành phải cân bằng **bằng chứng chưa hoàn chỉnh** với **rủi ro tiếp tục cấp quyền**.

Một phân loại:

| Mức | Mô tả | Phản ứng ban đầu |
| --- | --- | --- |
| **Investigating** | Telemetry bất thường, chưa xác định phạm vi | Tăng giám sát, bảo toàn bằng chứng, hạn chế hành động admin rủi ro |
| **Suspected control-plane compromise** | Có dấu hiệu chiếm quyền issuance/admin/signing | Tạm ngừng grant/issuer/RS route nhạy cảm theo kế hoạch, kiểm chứng nguồn độc lập |
| **Confirmed bounded compromise** | Ví dụ chỉ lộ Client secret hoặc DB read-only | Cô lập/rotate đúng credential, xem xét token liên quan |
| **Confirmed AS issuance/introspection compromise** | Nguồn cấp/trả trạng thái đã bị kiểm soát | Đình chỉ tin issuer hoặc toàn bộ token theo phạm vi, recovery từ môi trường sạch |
| **Confirmed signing-key compromise** | Khóa JWT bị lộ hoặc signing oracle bị lạm dụng | Xử lý key distrust, token reissue và verifier rollout an toàn |

**Không tự động thu hồi toàn tenant chỉ vì một IP lạ**. Nhưng khi có bằng chứng rằng token source-of-truth đã bị attacker thao túng, chờ thêm hàng giờ để “chắc chắn 100%” cũng có thể mở rộng thiệt hại.

Tổ chức nên có **quyền emergency revoke/suspend**, điều kiện kích hoạt, quy trình phê duyệt và đường rollback rõ, được diễn tập trước sự cố.

## 27. Quy trình ứng cứu: containment, eradication, recovery

### Giai đoạn 1 — Xác định và giới hạn

1. Kích hoạt incident management; xác định **issuer, tenant, Client, RS, workload, key version, data store và khoảng thời gian** có thể bị ảnh hưởng.
2. Bảo toàn bằng chứng từ **audit sink độc lập**, IAM/KMS logs, network telemetry, deployment records, token/grant snapshots đã kiểm tra integrity.
3. Cô lập AS instance, admin session hoặc signing privileges bị nghi ngờ theo mức độ, nhưng có kế hoạch tránh phá hủy bằng chứng cần điều tra.
4. Tạm đình chỉ **issuance/refresh/introspection trust** hoặc chặn issuer tại RS trong phạm vi rủi ro đã được phê duyệt.
5. Không để RS tiếp tục chấp nhận token từ issuer chỉ vì **cache dương còn TTL** nếu đã có lệnh đình chỉ issuer.

### Giai đoạn 2 — Loại bỏ quyền kiểm soát của attacker

6. Xác định cửa vào: IAM credential, AS runtime vulnerability, supply chain/deployment, DB admin, Client registration, KMS permissions hoặc secret exposure.
7. Thu hồi session/credential quản trị nghi bị chiếm, hạn chế KMS Sign, cô lập workload và loại persistence.
8. Khôi phục **mã, cấu hình, image, infrastructure và quyền IAM** từ nguồn đã được xác minh sạch; kiểm tra build artifact và đường triển khai.
9. Xác định có phải thay **JWT signing keys, HMAC keys, client secrets, RS introspection credentials, mTLS cert** hay không.

### Giai đoạn 3 — Khôi phục trạng thái tin cậy

10. Xây hoặc xác minh lại **token/grant store** bằng bằng chứng có integrity; không coi dump database từ giai đoạn compromise là chân lý duy nhất.
11. Quyết định phạm vi **revoke/reissue**: token được cấp trong cửa sổ compromise, refresh families, grants, sessions và Client registrations liên quan.
12. Cập nhật **issuer trust config, JWKS/key versions, cache trust epoch** tại mọi RS; bảo đảm các RS không còn chấp nhận khóa/token phải bị loại bỏ.
13. Bật lại issuance/introspection trong môi trường sạch, kiểm thử token mới, scope/audience, binding, expiration và revocation.
14. Xác nhận **enforcement end-to-end** tại các RS/region: token cũ bị từ chối, token mới đúng quyền hoạt động.
15. Theo dõi tái xâm nhập, publish postmortem phù hợp và xử lý nghĩa vụ thông báo nếu có dữ liệu bị ảnh hưởng.

**Khôi phục availability không đồng nghĩa khôi phục trust.** Một endpoint đã hoạt động trở lại vẫn có thể phục vụ metadata sai nếu deployment/keys/grant state chưa được tin cậy lại đúng quy trình.

## 28. Chiến lược thu hồi và reissue phụ thuộc phạm vi compromise

| Phạm vi được xác nhận | Hành động có thể cần | Điều cần tránh |
| --- | --- | --- |
| Chỉ lộ raw access token của một Client | Revoke token/grant liên quan, chặn đường rò và reissue | Xoay JWT issuer key toàn hệ thống khi không cần nếu không có bằng chứng khác |
| Lộ refresh token/family | Revoke refresh family/grant, xem access token đã cấp | Chỉ revoke token cũ mà để successor của attacker active |
| Chỉ lộ DB chứa digest của opaque token ngẫu nhiên | Điều tra metadata/privacy, đánh giá key/backup và tác động | Mặc định kẻ tấn công đã lấy được raw bearer khi chỉ có digest |
| DB có quyền ghi bị chiếm | Khôi phục integrity token/grant, cô lập issuance, kiểm token phát trái phép | Tin DB hiện tại mà không có bằng chứng so sánh |
| AS introspection logic bị chiếm | Đình chỉ/giới hạn trust issuer, phục hồi runtime và state | Tin `active:true` từ cùng AS bị chiếm |
| JWT private key bị lộ | Ngừng tin key, thay key sạch, xử lý JWT còn hạn | Chỉ publish thêm key mới mà RS vẫn tin key cũ vô hạn |
| AS có thể gọi KMS Sign trái quyền | Giới hạn Sign IAM, điều tra token đã ký, thay trust/keys theo risk | Cho rằng non-exportable key hoàn toàn an toàn |
| Admin/CI pipeline AS bị chiếm | Làm sạch control plane, kiểm persistence, re-attest config/build | Restart AS rồi coi như đã giải quyết |

**Không có một thao tác “revoke tất cả” bảo đảm giải quyết mọi kiểu compromise**. Nếu attacker còn quyền issuance hoặc sign, họ có thể phát token mới. Phải **loại bỏ quyền attacker trước hoặc đồng thời với việc tái thiết lập nguồn tin**.

### Vấn đề token đã phát khi AS bị chiếm

Nếu không thể phân biệt token hợp lệ với token attacker tạo trong khoảng compromise, tổ chức có thể cần **vô hiệu hóa cả lớp token phát trong thời gian đó** hoặc ngừng tin issuer/key cho tới khi thiết lập lại. Đây là quyết định có tác động lớn tới người dùng và availability, nhưng có thể cần thiết để khôi phục tính toàn vẹn.

## 29. Lỗi thường gặp khi rotation khóa trong lúc ứng cứu

### 29.1. Không đồng bộ RS/JWKS

AS phát JWT bằng key mới nhưng một số RS còn tin key cũ hoặc chưa nhận key mới. Nếu key cũ bị lộ, chúng có thể vẫn chấp nhận JWT giả; nếu key mới chưa được phân phối, token hợp lệ lại bị từ chối.

Cần **kế hoạch phân phối key có phiên bản và kiểm chứng từng RS**, kèm khả năng cô lập issuer nếu chưa hoàn tất.

### 29.2. Chuyển HMAC key làm opaque token cũ không tra được

Nếu token state lưu `digest_v1 = HMAC(key_v1, raw_token)`, AS không thể có `digest_v2` chỉ từ digest_v1. Rotation khẩn cấp có thể làm token cũ mất khả năng lookup — đôi khi **chủ ý an ninh**, nhưng không nên là tai nạn không được ghi nhận. Cần quyết định **giữ key cũ trong vùng kiểm soát tạm thời, reissue hoặc revoke** tùy mức độ lộ.

### 29.3. Giữ session quản trị cũ

Đổi signing key nhưng không revoke admin session/client secret bị chiếm khiến attacker có thể xin quyền Sign với key mới. **Hãy điều tra root cause và persistence trước khi mở lại quyền**.

### 29.4. Bỏ qua RS cache

Đã revoke trong DB nhưng RS còn cache `active:true` hoặc key cũ. Cần **trust epoch/invalidation/TTL policy** và đo token cũ có còn được dùng tại bất kỳ RS nào không.

## 30. Privacy và forensics: bằng chứng vẫn có thể chứa dữ liệu nhạy cảm

Ứng cứu AS compromise thường thu thập nhiều log. Chính hoạt động forensics có thể tạo rủi ro mới nếu sao chép credential sang ticket hoặc kho chia sẻ.

Không nên đưa vào log/ticket:

- Raw access token, refresh token, authorization code, reset token.
- JWT ký thật còn hiệu lực khi không cần; bản JWT đầy đủ cũng có thể là credential.
- Client secret, private key, HMAC key, KMS credentials hoặc cookie phiên.
- Mật khẩu, password verifier, MFA recovery codes.

Thay vào đó, dùng:

- **Request ID, correlation ID, grant reference** và **token fingerprint HMAC** có bảo vệ;
- **Issuer, RS, Client ID, kid/key version**, dấu thời gian, lý do quyết định;
- Hash/artifact checksum của image/config với chuỗi thu thập bằng chứng;
- Số liệu tổng hợp về scope/audience bất thường và mức độ truy cập.

Các fingerprint/digest và quan hệ subject–Client–grant vẫn có thể là dữ liệu nhạy cảm và cho phép liên kết hành vi. Cần **least privilege, retention, encryption và audit truy cập**. Không trao raw credential cho đội hỗ trợ qua chat chỉ vì muốn tái hiện lỗi.

## 31. Trạng thái thu hồi, replication và clock skew trong sự cố

Ba nguồn trễ khác nhau:

1. **Revocation commit → AS read visibility:** Một replica chưa thấy grant/token đã bị revoke.
2. **AS response → RS cache expiration/invalidation:** RS còn snapshot `active:true`.
3. **Wall clock skew:** Các node đánh giá `exp`/`nbf` và timestamp không nhất quán.

Một mục tiêu enforcement có thể được mô tả:

```text
SLO:
  Sau khi trust issuer bị SUSPENDED tại control plane
  hoặc revoke token/grant được commit theo điều kiện đã nêu,
  mọi RS trong phạm vi phải ngừng cho phép token bị ảnh hưởng
  trong ngân sách thời gian đã kiểm chứng.
```

Tuy nhiên, nếu một AS replica có thể trả state cũ **không giới hạn**, hoặc RS được cấu hình gia hạn cache dương vô hạn khi AS timeout, **không thể chứng minh SLO hữu hạn**. Event invalidation làm giảm trễ trung bình nhưng có thể mất sự kiện.

**Đừng gộp SLO “revoke tại AS” và “issuer suspension tại RS” thành một**: cơ chế thứ hai là điều khiển trust độc lập, có thể ngăn cả token chưa được đánh dấu revoked ở AS.

## 32. HTTP/error và UX khi đang khôi phục trust

| Tình huống RS quan sát | Nhận định | Phản hồi có thể phù hợp |
| --- | --- | --- |
| Token không có | Thiếu credential | `401` với Bearer challenge nếu profile dùng Bearer |
| AS đáng tin trả `active:false` | Token inactive | `401 invalid_token` khi phù hợp |
| Token đúng nhưng thiếu scope | Quyền token không đủ | `403 insufficient_scope` khi phù hợp |
| Token đúng scope nhưng không có object entitlement | Quyền nghiệp vụ không đủ | `403` hoặc `404` theo policy |
| AS unreachable, cache hết TTL | Không thể xác minh | `503` hoặc lỗi hạ tầng phù hợp, không cấp quyền |
| Issuer bị đình chỉ vì compromise | Nguồn phát token không còn được tin | Từ chối; `503` hoặc mã riêng theo contract, không công bố chi tiết sự cố |
| DPoP/mTLS proof không khớp | Sender binding invalid | Từ chối theo profile |
| Request vượt rate do sự cố | Giới hạn lưu lượng | `429` nếu phù hợp |

Một response có thể dùng:

```http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Retry-After: 60
Content-Type: application/json

{"error":"temporarily_unavailable"}
```

Đây là **ví dụ API contract**, không phải yêu cầu chuẩn OAuth bắt buộc cho mọi RS. Nếu không biết thời gian khôi phục, không nên tự đặt `Retry-After` không có cơ sở.

**Không yêu cầu Client retry refresh liên tục** khi AS đang bị nghi compromised hoặc issuer bị đình chỉ. Phải tránh refresh storm, session churn và thông báo lỗi gây lộ thông tin sự cố nội bộ.

## 33. Bộ kiểm thử cho phòng ngừa, phát hiện và ứng cứu AS compromise

| Kịch bản | Cách kiểm thử được phép | Kết quả mong đợi |
| --- | --- | --- |
| Read-only token DB leak | Dùng snapshot test không chứa credential thật | Không lấy được raw opaque token nếu chỉ lưu HMAC/digest mạnh |
| AS DB write permission bị lạm dụng | Test trong sandbox với IAM tách vai | Workload không có quyền ghi ngoài nhiệm vụ |
| Access token sai audience | RS nhận metadata đúng issuer nhưng audience khác | Từ chối |
| Token `active:true` có scope vượt Client allowlist độc lập | Giả lập AS trả scope trái Client policy | Route nhạy cảm bị chặn khi allowlist áp dụng |
| Token đúng scope nhưng sai tenant/object | Test principal thiếu quyền dữ liệu | RS từ chối theo policy độc lập đã triển khai |
| AS introspection trả `active:false` | Request đến RS | RS từ chối dù cache/request trước thành công |
| AS introspection metadata thiếu `iss`/`aud` theo contract | Thử response thiếu trường bắt buộc | RS từ chối, không suy diễn |
| Issuer bị `SUSPENDED` | Cập nhật trust control plane hợp lệ | RS không dùng positive cache cũ để cho qua |
| Attacker cố giả event `issuer.trusted` | Gửi event không đủ quyền trong test | Control plane từ chối, audit |
| JWKS thay đổi ngoài approval | Giả lập key rollout trái kế hoạch | Cảnh báo và không tự tin key không được phê duyệt |
| Signing key bị disable | Verifier/RS nhận JWT ký bằng key cũ | Từ chối trong phạm vi key distrust |
| KMS Sign burst bất thường | Test telemetry tổng hợp | Security alert từ nguồn độc lập |
| AS admin cố xóa audit | Kiểm role và retention audit | Bị từ chối; lịch sử còn nguyên |
| Mất secret manager | AS không lấy được key/credential | Không tự cấp token hoặc trả `active:true` giả |
| AS registry trust bị outage | RS không đọc được trạng thái mới | Fallback theo policy có hạn; không mặc định trusted |
| DPoP-bound token thiếu proof | Request chỉ có token | RS từ chối |
| Attacker có token và DPoP key thuộc chính nó do AS giả cấp | Giả lập AS trust compromise trong test | Đánh giá issuer suspension/independent policy, không dựa DPoP một mình |
| Refresh token dùng lại sau rotation | AS family còn active | Reuse detection và revoke active successor theo policy |
| Opaque token revoke khi RS cache dương | Revoke rồi test mọi RS | Enforcement trong ngân sách đã phê duyệt |
| AS replica stale | Một replica trả state cũ | Consistency policy không phá SLO |
| Clock skew | RS lệch giờ ở test | Không hồi sinh token đã hết hạn hoặc trust đã bị thu hồi |
| Multi-issuer có cùng `sub` | Token từ issuer khác | Không trộn principal/quyền |
| Recovery key v2 | AS sạch phát token mới, RS cập nhật trust | Token mới hoạt động đúng; token cũ bị chặn theo quyết định |
| Đổi key khi attacker còn admin privilege | Diễn tập kiểm IAM/session cũ | Không tuyên bố recovered nếu persistence còn |
| Audit/log redaction | Tạo issuance/introspection/revoke/recovery test | Không lưu raw bearer, refresh, secrets |
| Canary revoked token | Revoke token synthetic | Các RS ngừng chấp nhận trong SLO |
| Ứng cứu tabletop | Diễn tập giả định AS RCE + key compromise | Có owner, lệnh cô lập, recovery gates và kiểm chứng |

**Không chạy các kiểm thử phá hủy hoặc sử dụng credential production ngoài phạm vi được ủy quyền.** Test nên dùng issuer/RS/stores giả lập, các hợp đồng đã thẩm định và dữ liệu không nhạy cảm. Với bài học này, kiểm thử giúp **chứng minh đặc tính phòng vệ**, không phải hướng dẫn chiếm quyền AS.

## 34. Case study: nhà cung cấp API đơn hàng và thanh toán cùng tin một issuer

Giả sử kiến trúc:

- **auth.example.test** là AS phát **opaque access token** cho `orders-api` và `billing-api`.
- **orders-api** chỉ cần `orders.read`; **billing-api** có thao tác `billing.refund`.
- RS gọi introspection, cache dương tối đa 15 giây.
- AS có token store, ký JWT cho một số Client khác, và dùng KMS.
- Security team có **issuer trust registry** và audit sink độc lập.

### Giai đoạn A — tín hiệu bất thường

Một đợt tăng `billing.refund` và số token phát hành cho Client hiếm, đồng thời KMS Sign tăng ngoài giờ. Chưa biết đây là bug, triển khai mới hay compromise.

Đội vận hành:

1. Đối chiếu **KMS audit độc lập** với deployment approvals.
2. Kiểm Client registration và grant entitlement đã được phê duyệt.
3. Xác định các token/issuer/key versions liên quan, **không log token thô**.
4. Xem RS đã ghi nhận yêu cầu hoàn tiền nào; không lấy `active:true` làm chứng cứ đủ.

### Giai đoạn B — xác nhận AS issuance bị chiếm

Phát hiện một credential quản trị bị sử dụng để thay policy cấp token; nhiều token có `billing.refund` được tạo ngoài quy trình. Vì source-of-truth bị ảnh hưởng, **chỉ revoke vài token biết tên là chưa đủ**.

Security control plane đặt issuer vào trạng thái **SUSPENDED** cho các RS nhạy cảm. RS ngừng chấp nhận token thuộc issuer theo quy định, kể cả có introspection cache dương. Dịch vụ có thể bị gián đoạn, nhưng không đánh đổi bằng cách tiếp tục tin AS bị chiếm.

### Giai đoạn C — cô lập và phục hồi

Đội phục hồi:

- Vô hiệu hóa admin credential và IAM bị chiếm, kiểm tra persistence trong deployment.
- Tạo môi trường AS sạch với quyền KMS/DB tối thiểu và audit độc lập.
- Đánh giá token/grant/JWT signing keys đã bị ảnh hưởng.
- Revoke/reissue token hoặc issuer keys theo phạm vi được quyết định.
- Cập nhật RS trust policy, cache epoch, JWKS và test các API.
- Đo token cũ ngừng được chấp nhận trong mọi RS và kiểm transaction business authorization.

### Tại sao DPoP/mTLS không đủ một mình?

Nếu attacker chỉ sao chép một **DPoP-bound token**, không có private key thì RS có thể chặn. Nhưng trong case này attacker có thể **phát token mới gắn với khóa/chứng chỉ do chính attacker kiểm soát**. Nếu RS chỉ tin AS và không có kiểm soát trust/issuer policy độc lập, sender-binding vẫn có thể hợp lệ về mặt kỹ thuật. Vì vậy cần **cô lập issuer và phục hồi đường cấp quyền**.

### Vì sao cần object-level authorization?

Một token có `billing.refund` không nên tự hoàn tiền bất kỳ giao dịch nào. Billing service có thể yêu cầu **quy trình phê duyệt, hạn mức và liên kết giao dịch**. Tuy nhiên, nếu chứng cứ về actor identity cũng do AS bị chiếm cung cấp, cần xác định những điều kiện nào thực sự độc lập và bổ sung chứng cứ ngoài AS cho thao tác rủi ro cao.

## 35. Bài tập thiết kế threat model cho hệ thống thật

Hãy thiết kế hệ thống SaaS có:

- Một AS quản lý 100 OAuth Client;
- Nhiều RS ở ba vùng, dùng opaque introspection;
- Một RS nội bộ dùng JWT validation offline;
- DPoP cho mobile, mTLS cho service-to-service;
- KMS dùng ký JWT, database token state và audit sink.

### Điều kiện giả định

Security team phát hiện một AS service account có thể bị lộ, nhưng **chưa biết nó chỉ đọc DB, có quyền ghi token, hay có quyền KMS Sign**.

Yêu cầu:

1. Lập **ma trận quyền của từng AS workload/role** để xác định blast radius.
2. Vẽ **trust boundaries** giữa AS, DB, KMS, RS, audit, issuer registry.
3. Phân biệt ảnh hưởng lên **opaque token introspection** và **JWT local verification**.
4. Nêu điều kiện nào khiến DPoP/mTLS còn giúp được và khi nào không.
5. Định nghĩa **trigger đình chỉ issuer**, đường thay đổi cấu hình RS và owner phê duyệt.
6. Xác định phạm vi revoke/reissue token, refresh family và Client credentials.
7. Thiết kế **key/secret rotation** sau khi đã loại persistence.
8. Định nghĩa **phép thử end-to-end** để xác nhận RS không còn nhận token trái phép.
9. Đặt SLO cho **suspension propagation** và **revocation enforcement**.
10. Đánh giá availability, dữ liệu người dùng bị ảnh hưởng và kế hoạch thông báo.

### Mẫu bảng phân tích

| Giả định attacker capability | Kiểm soát còn đáng tin | Điều phải xác minh | Ứng cứu ưu tiên |
| --- | --- | --- | --- |
| Read-only DB | RS config, KMS nếu chưa lộ, token HMAC digest | Có raw token/secret trong DB hoặc log không? | Bảo vệ DB, privacy, key exposure assessment |
| DB write | KMS/RS policy độc lập nếu tách quyền | Token/grant row có bị sửa/phát giả không? | Cô lập DB write, khôi phục integrity, revoke |
| Introspection process control | RS issuer registry, business policy một phần | Response nào đã bị thao túng? | Đình chỉ issuer, phục hồi AS |
| Signing oracle abuse | KMS audit, independent key registry nếu có | JWT nào đã ký trái phép? | Ngắt Sign privilege, key/trust rotation |
| Full AS admin/CI compromise | Independent audit, RS security control plane nếu thực sự tách | Persistence/keys/state/registrations nào bị sửa? | Cô lập issuer, clean rebuild, reissue |

Một thiết kế mạnh phải nói rõ **những điều vẫn không thể biết** khi AS bị chiếm và lựa chọn **fail closed ở phạm vi nào**. Không thể thay sự phân tích đó bằng khẳng định “chúng tôi đã mã hóa token nên an toàn”.

## 36. Những hiểu lầm thường gặp

1. **“Opaque token không thể bị giả vì không đọc được payload.”** Sai: AS bị chiếm có thể tạo token state hoặc trả introspection giả.
2. **“Introspection luôn phát hiện token giả, kể cả AS đang bị chiếm.”** Sai: câu trả lời có thể do chính attacker điều khiển.
3. **“HTTPS từ AS chính thức chứng minh token đã được cấp hợp pháp.”** Sai: TLS xác thực endpoint, không bảo đảm logic phía sau chưa bị chiếm.
4. **“Database chỉ lưu HMAC digest thì DB có quyền ghi không nguy hiểm.”** Sai: metadata/grant integrity có thể bị thao túng.
5. **“JWT có chữ ký hợp lệ thì không cần lo signing key compromise.”** Sai: signing key bị lộ có thể tạo chữ ký hợp lệ cho token giả.
6. **“HSM non-exportable làm signing oracle không thể bị lạm dụng.”** Sai: quyền API Sign bị chiếm vẫn nguy hiểm.
7. **“DPoP/mTLS tự ngăn AS tạo token mới cho attacker.”** Không: AS bị chiếm có thể bind token mới với khóa attacker.
8. **“Scope/audience đã nằm trong introspection thì là policy độc lập.”** Không nếu nguồn trả metadata bị chiếm.
9. **“Object authorization luôn an toàn dù `sub` từ AS giả.”** Không hoàn toàn; danh tính đầu vào có thể đã bị thay.
10. **“Tăng cache TTL sẽ giúp RS an toàn khi AS compromise.”** Không: có thể kéo dài quyết định sai và revoke lag.
11. **“Chỉ xóa refresh token là đủ nếu attacker còn quyền issuance.”** Sai: attacker vẫn có thể cấp token mới.
12. **“Đổi signing key trong runtime đang bị chiếm là đã phục hồi.”** Sai: phải loại persistence và key-use privilege.
13. **“JWKS do issuer trả luôn có thể tự cập nhật không cần kiểm soát.”** Không khi issuer metadata là bề mặt tấn công.
14. **“Có audit log trong cùng AS DB là bằng chứng độc lập.”** Không nếu AS admin có thể sửa/xóa.
15. **“Một cảnh báo IP lạ chứng minh full AS compromise.”** Không: cần phân loại bằng chứng/capability.
16. **“Issuer SUSPENDED nhưng RS vẫn có thể dùng positive cache cũ.”** Không nếu emergency policy đã yêu cầu đình chỉ issuer.
17. **“Fail closed nghĩa mọi lỗi đều phải trả 401 invalid_token.”** Sai: lỗi trust/outage có thể cần mã dịch vụ khác.
18. **“Mọi issuer/tenant phải bị ngừng hoạt động vì một Client secret lộ.”** Không mặc nhiên; cần xác định blast radius.
19. **“Cùng `sub` ở hai issuer là cùng user.”** Sai: danh tính phải gắn issuer/trust domain.
20. **“Revoke commit tại AS bằng thời điểm RS đã ngừng cho phép.”** Sai: còn cache, replica và propagation.
21. **“Không thể điều tra nếu không log raw bearer token.”** Sai: request ID, HMAC fingerprint và audit metadata thường phù hợp hơn.
22. **“Đã phục hồi endpoint HTTP 200 nghĩa đã phục hồi trust.”** Sai: phải xác nhận state, keys, policy và loại persistence.

## 37. Câu hỏi tự kiểm tra

1. Vì sao AS compromise khác việc một access token đơn lẻ bị lộ?
2. Nêu bốn cấp độ compromise khác nhau và những quyền không thể mặc định từ mỗi cấp.
3. Những tài sản nào của AS có ảnh hưởng trực tiếp tới issuance, introspection và revocation?
4. Hash/HMAC opaque token at rest bảo vệ kịch bản nào, và không bảo vệ kịch bản nào?
5. Vì sao `active:true` qua TLS không đủ chứng minh token được cấp hợp lệ khi AS bị chiếm?
6. Cách JWT signing key compromise khác việc bị sửa opaque token state như thế nào?
7. Vì sao non-exportable key trong HSM vẫn có thể bị lạm dụng qua API Sign?
8. DPoP/mTLS giúp chống attacker chỉ giữ raw token trong trường hợp nào?
9. Nếu AS cấp token mới bind với key của attacker, sender-constraining có tự ngăn token đó không?
10. RS có thể kiểm những chính sách nào độc lập hơn với AS, và giới hạn khi `sub`/scope từ AS bị giả là gì?
11. Khi nào cần đặt issuer vào trạng thái `SUSPENDED` thay vì chỉ revoke một token?
12. Trust registry phải được quản trị ra sao để thực sự độc lập với AS?
13. Vì sao một AS replica hoặc endpoint phụ cùng trust domain không nhất thiết là nguồn chứng cứ độc lập?
14. Một JWT verifier cần làm gì với khóa cũ bị compromise và JWT còn hạn?
15. Vì sao đổi HMAC key cho opaque token có thể khiến token cũ không tra được?
16. Những sự kiện nào cần thu thập từ KMS, IAM, CI/CD, RS và audit sink để phát hiện persistence?
17. Khi revoke token, cần đo thời gian nào để kết luận mọi RS đã chặn?
18. Clock skew và replication lag có thể che hoặc giả tạo dấu hiệu AS compromise ra sao?
19. Vì sao cần tách HTTP `401` vì token invalid với `503` vì không thể xác minh?
20. Trong một tabletop exercise, ai có quyền đình chỉ issuer và ai có quyền cho phép re-trust?
21. Nếu attacker chỉ có Client secret của một Client, bạn xác định phạm vi thu hồi như thế nào?
22. Vì sao dữ liệu audit/ticket có thể trở thành đường làm lộ thêm token trong quá trình ứng cứu?
23. Hãy mô tả quy trình chuyển từ **confirmed compromise** sang **re-trusted issuer** với các bằng chứng bắt buộc.
24. Nếu cả `billing-api` và `orders-api` tin một issuer, cơ chế nào giới hạn tác động lên API rủi ro cao?

**Ghi nhớ:** **Authorization Server compromise là sự cố ở nguồn tin cậy cấp và xác minh OAuth token**, không chỉ là mất một bearer credential. Với **opaque access token**, attacker có đủ quyền trong AS có thể **phát token giả, sửa grant/state hoặc trả introspection `active:true` sai**; với **JWT**, signing key hoặc quyền Sign bị chiếm có thể làm chữ ký hợp lệ mất ý nghĩa về **authorization chính đáng**. Hãy phân loại **mức độ compromise**, tách **issuer, Client, KMS, token store và RS trust boundary**, giảm quyền, bảo vệ audit độc lập và duy trì **scope/audience/object authorization**. **DPoP/mTLS** có thể chặn token bị sao chép đơn lẻ nhưng không tự cứu một AS có quyền cấp token cho attacker. Khi mất trust, phải **cô lập nguồn, chặn issuer/token theo phạm vi, loại persistence, xoay khóa trong môi trường sạch, revoke/reissue thích hợp, invalidation cache và kiểm chứng enforcement tại mọi RS**. **Không phục hồi quyền truy cập bằng cách tiếp tục tin vô điều kiện nguồn xác minh vừa bị xâm nhập.**
