# Credential rotation trong Client authentication

Trong OAuth 2.0, nhiều ứng dụng và dịch vụ phải **xác thực chính mình với Authorization Server (AS)** trước khi được cấp access token hoặc được phép gọi các endpoint nhạy cảm. Thông tin dùng để xác thực có thể là **client secret**, **khóa riêng để ký JWT assertion**, hoặc **chứng chỉ và khóa mTLS**. Việc định kỳ thay thế các thông tin này, cũng như thay thế ngay khi nghi ngờ bị lộ, được gọi là **credential rotation** — luân chuyển thông tin xác thực.

Credential rotation không chỉ là “tạo secret mới và xóa secret cũ”. Một hệ thống đang phục vụ hàng nghìn request phải giải quyết **sự chồng lấp giữa credential cũ/mới, các instance triển khai lệch phiên bản, cache khóa công khai, kết nối TLS đang tồn tại, thời hạn token và kế hoạch thu hồi**. Nếu làm sai, ứng dụng có thể ngừng lấy token mới; nguy hiểm hơn, secret cũ bị lộ vẫn có thể được chấp nhận quá lâu.

Bài này thuộc chương **Client authentication** của mô-đun **opaque access token**. Trọng tâm là thiết kế quy trình rotation **an toàn, có kiểm chứng và ít gián đoạn** cho client gọi token endpoint hoặc Resource Server/gateway gọi **introspection endpoint** (RFC 7662), đồng thời phân biệt rotation credential với **thu hồi opaque access token**, **refresh token**, caching và cơ chế phân quyền theo scope/audience.

## 1. Credential nào cần được rotation?

Một **client** trong OAuth là ứng dụng được AS định danh bằng `client_id`. Tùy loại client và phương thức xác thực, nó có thể dùng những credential khác nhau.

| Credential/phương thức | Ví dụ sử dụng | Bên cần phối hợp khi rotation |
| --- | --- | --- |
| **Client secret** | `client_secret_basic` hoặc `client_secret_post` tại token endpoint | Client, AS, secret manager |
| **Khóa riêng ký client assertion** | JWT client authentication, thường gọi `private_key_jwt` trong một số profile | Client ký assertion, AS xác minh khóa công khai/JWKS |
| **Chứng chỉ và khóa mTLS** | Xác thực client bằng mutual TLS tại token/introspection endpoint | Client, AS, PKI/CA, TLS gateway |
| **Credential của Resource Server khi introspect** | RS/gateway xác thực với AS để kiểm tra opaque token | RS, AS; có thể là secret, JWT hoặc mTLS |
| **Credential của dịch vụ quản trị token** | Công cụ quản trị có quyền thu hồi/điều chỉnh client | Đơn vị vận hành và AS |

**Không phải mọi OAuth client đều có client secret**. Public client như SPA hoặc ứng dụng di động không có khả năng giữ secret lâu dài một cách đáng tin; việc đặt “secret” cố định trong mã nguồn public app không biến nó thành confidential client. Với authorization code flow, **PKCE** bảo vệ code exchange nhưng không biến public client thành client có bí mật. Đối với public client, cần rotation **session/token, khóa ràng buộc thiết bị hoặc credential khác nếu có**, chứ không cố áp dụng kế hoạch xoay client secret như máy chủ.

### 1.1. Credential rotation không phải access-token rotation

Có ba vòng đời khác nhau:

1. **Client credential**: dùng để chứng minh ứng dụng/dịch vụ đang gọi AS là client được đăng ký.
2. **Access token**: được AS phát hành để client gọi Resource Server với **scope**, **audience**, hạn dùng và các ràng buộc cụ thể.
3. **Refresh token**: nếu được cấp, dùng để xin access token mới trong giới hạn grant/policy; refresh-token rotation là một cơ chế riêng.

Thay client secret **không tự động** khiến mọi access token hoặc refresh token đã cấp bị vô hiệu hóa. Hiệu lực của chúng do **trạng thái token, grant và chính sách AS** quyết định. Ngược lại, thu hồi một access token **không tự làm mất hiệu lực client secret** dùng để xin token mới.

Đây là điểm đặc biệt quan trọng với opaque token: Resource Server tra cứu trạng thái qua introspection; nếu AS vẫn báo `active: true` cho token đã cấp, việc client credential đã được đổi **không phải lý do để RS mặc nhiên coi token inactive**.

## 2. Vì sao phải luân chuyển credential?

Các mục tiêu chính:

- **Giới hạn thời gian một bí mật bị lộ còn có giá trị**: secret cũ không tồn tại vĩnh viễn.
- **Giảm hậu quả từ sự cố rò rỉ**: log, biến môi trường, bản sao lưu, CI/CD, máy cá nhân hoặc tài khoản vận hành có thể làm lộ credential.
- **Thực thi chính sách tổ chức/PKI**: thời hạn của chứng chỉ, yêu cầu khóa mới, chuẩn thuật toán và quy trình kiểm soát.
- **Thay đổi môi trường tin cậy**: dịch vụ chuyển chủ sở hữu, đổi secret store, thay khóa hoặc CA tin cậy.
- **Giữ khả năng vận hành**: có quy trình trước khi một credential hết hạn đột ngột.

Rotation cũng mang theo rủi ro:

- Ứng dụng cũ dùng credential đã bị vô hiệu hóa sẽ **không lấy được token mới**.
- AS đã cập nhật nhưng các instance client chưa cập nhật sẽ tạo lỗi `invalid_client`.
- Khóa ký mới chưa có trong JWKS/AS cache khiến assertion bị từ chối.
- Cert mTLS mới không khớp cấu hình trust hoặc binding khiến kết nối xác thực thất bại.
- Cửa sổ cho phép cả credential cũ và mới kéo dài làm tăng bề mặt lạm dụng.

Vì vậy phải thiết kế **quy trình có giai đoạn, có đo lường và có điều kiện kết thúc**.

## 3. Ranh giới xác thực: client, Resource Server và Authorization Server

Một sơ đồ đơn giản với opaque access token:

```mermaid
flowchart LR
    C["Confidential Client"] -->|"Client authentication + token request"| AS["Authorization Server"]
    AS -->|"Opaque access token"| C
    C -->|"Bearer token"| RS["Resource Server"]
    RS -->|"RS authentication + introspection"| AS
    AS -->|"active, aud, scope, exp..."| RS
```

Có **hai mối quan hệ xác thực khác nhau**:

1. **Client → AS token endpoint**: AS xác thực client theo phương thức đã đăng ký trước khi cấp token nếu grant/client yêu cầu xác thực.
2. **RS/gateway → AS introspection endpoint**: AS xác thực và phân quyền caller theo chính sách trước khi tiết lộ trạng thái/metadata của token.

Nếu cả hai dùng client secret, đó **không nhất thiết là cùng một secret hoặc cùng một `client_id`**. Nên đăng ký và cấp credential có phạm vi riêng cho từng dịch vụ/nhóm quyền, tránh dùng một bí mật chung cho mọi Resource Server.

### 3.1. Sai lầm: credential của RS bị lộ có thể đọc trạng thái mọi token

Introspection endpoint có thể tiết lộ `sub`, `client_id`, `scope`, `aud` và thời điểm hết hạn, nên credential để gọi nó cũng nhạy cảm. AS cần:

- Xác thực caller.
- Chỉ cho introspect token và nhận metadata **trong phạm vi caller được phép**.
- Giới hạn tốc độ, theo dõi lạm dụng và không công khai chi tiết token inactive.
- Hỗ trợ rotation credential của RS mà không làm hệ thống API **fail open**.

Credential rotation vì thế liên quan trực tiếp tới **khả năng chịu lỗi của token validation**.

## 4. Các chiến lược rotation

### 4.1. Rotation có chồng lấp (overlap/grace period)

Một chiến lược phổ biến để giảm gián đoạn:

```text
Trước rotation:
    Credential A = ACTIVE

Trong giai đoạn chuyển đổi:
    Credential A = ACTIVE (legacy)
    Credential B = ACTIVE (new)
    Tất cả instance client dần chuyển sang B

Sau khi xác minh hoàn tất:
    Credential A = REVOKED
    Credential B = ACTIVE
```

**Cảnh báo:** việc giữ đồng thời hai client secret hoặc nhiều khóa xác thực cho cùng một client **là khả năng do AS triển khai/policy cung cấp**, không phải mọi AS đều hỗ trợ. Nếu AS chỉ chấp nhận một credential tại một thời điểm, cần giải pháp triển khai khác (chẳng hạn broker xác thực, đăng ký client mới và chuyển lưu lượng theo thiết kế) hoặc chấp nhận một cửa sổ đổi có kiểm soát.

### 4.2. Rotation không chồng lấp

```text
Credential A = ACTIVE
    |
    | Thay thế tức thời
    v
Credential A = REVOKED
Credential B = ACTIVE
```

Phù hợp khi rủi ro tiếp tục sử dụng credential A **cao hơn** rủi ro gián đoạn, ví dụ secret đã được xác nhận lộ. Nó có thể khiến các instance cũ ngừng lấy token. Cần **kế hoạch khôi phục dịch vụ bằng credential mới**, không khôi phục secret đã bị xâm phạm chỉ vì muốn giảm lỗi.

### 4.3. Luân chuyển định kỳ và luân chuyển khẩn cấp

| Tiêu chí | Rotation định kỳ | Rotation khi có sự cố |
| --- | --- | --- |
| Thời điểm | Theo vòng đời hoặc trước ngày hết hạn | Ngay khi có dấu hiệu/khẳng định credential bị lộ |
| Overlap | Có thể dùng cửa sổ ngắn có giám sát | Hạn chế hoặc không có overlap, theo mức độ rủi ro |
| Mục tiêu chính | Thay khóa an toàn, không gián đoạn | Chặn kẻ đang sở hữu credential cũ |
| Xử lý token đã cấp | Theo chính sách bình thường | Cân nhắc revoke token/grant liên quan |
| Rollback | Có thể quay về phiên bản đã chuẩn bị nếu **credential chưa bị lộ** | Không bật lại credential đã bị xâm phạm |
| Audit | Ghi lịch sử vòng đời và phê duyệt | Ghi incident ID, thời gian vô hiệu hóa và phạm vi ảnh hưởng |

## 5. State machine của credential

Có thể dùng mô hình trạng thái sau để điều phối:

```mermaid
stateDiagram-v2
    [*] --> Prepared: Tạo credential mới
    Prepared --> Published: Đăng ký với AS / JWKS / trust
    Published --> Active: Client bắt đầu sử dụng
    Active --> Retiring: Giảm dần sử dụng credential cũ
    Retiring --> Revoked: Hết cửa sổ overlap
    Revoked --> [*]
    Prepared --> Revoked: Hủy khóa chưa đưa vào dùng
    note right of Published: Chờ AS/clients nhìn thấy cấu hình mới
    note right of Retiring: Theo dõi lỗi và lưu lượng còn dùng khóa cũ
```

Đây là **mô hình vận hành**, không phải state machine bắt buộc của OAuth. Trong quá trình chuyển đổi, credential cũ và mới có thể đồng thời tồn tại với các trạng thái khác nhau. Quan trọng nhất là định nghĩa **khi nào được phép chuyển từ Retiring sang Revoked**:

- Tất cả replica cần thiết đã tải credential mới.
- AS chấp nhận credential mới tại đúng endpoint/môi trường.
- Số request còn sử dụng credential cũ đã về 0 hoặc dưới ngưỡng được chấp thuận trong thời gian quan sát.
- Không còn job định kỳ, worker ít chạy, automation, disaster-recovery instance hoặc vùng dự phòng nào còn dùng A.
- Điều kiện rollback và hạn chót thu hồi A đã được xác định.

**Đừng để giai đoạn overlap thành vô hạn.** Nếu còn phụ thuộc A đến hết hạn, phải xử lý phụ thuộc đó hoặc quyết định rõ mức gián đoạn chấp nhận được.

## 6. Runbook rotation với client secret

Giả sử `reporting-service` là confidential client sử dụng `client_secret_basic`. Hiện AS đăng ký:

```text
client_id   = reporting-service
credential  = secret-A
token_url   = https://auth.example/oauth2/token
```

### Bước 1 — Kiểm kê

Xác định:

- Tất cả workload sử dụng `reporting-service`: API servers, cron jobs, queue workers, batch imports, replica dự phòng.
- Các môi trường **development, staging, production** và client registration tương ứng.
- Vị trí lưu secret: secret manager, cấu hình triển khai, workload identity, CI runner.
- Phương thức auth đang dùng: `client_secret_basic` hay một phương thức khác.
- Endpoint cần xác thực: token, introspection hoặc endpoint quản trị riêng.
- Credential có liên quan tới token refresh, service delegation và AS policy nào không.

Không đọc secret từ log, không sao chép nó vào ticket hoặc biến secret thành metadata công khai để “kiểm kê”.

### Bước 2 — Tạo secret B an toàn

Sinh bằng **CSPRNG** với độ ngẫu nhiên phù hợp chính sách, thông qua AS hoặc secret management system được tin cậy. Không tạo bằng timestamp, tên ứng dụng, password dễ đoán hoặc chuỗi cố định.

Lưu `secret-B` trong **secrets manager** với ACL hẹp, audit access, encryption và cấu hình cấp phát workload. Hạn chế số người/process có quyền đọc giá trị thô.

Ví dụ định danh bí mật (không phải secret thật):

```text
secret reference:
  prod/oauth/reporting-service/client-secret
versions:
  v17 = A (legacy)
  v18 = B (new)
```

Không lưu secret vào Git, Docker image, biến cấu hình public, ảnh chụp màn hình hay mô tả build. Kubernetes Secret chứa giá trị base64 **không tự đồng nghĩa mã hóa an toàn hoặc phân quyền phù hợp**; cần bảo vệ control plane, etcd/at-rest encryption và quyền truy cập.

### Bước 3 — Đăng ký credential mới tại AS

Nếu AS hỗ trợ **nhiều client secret đồng thời** cho một client registration, thêm B ở trạng thái chấp nhận và giữ A trong overlap được duyệt.

Nếu AS chỉ hỗ trợ **thay secret đơn**:

- Xác định việc thay có **vô hiệu hóa A tức thì** hay không.
- Tạo phương án blue/green hoặc registration riêng nếu sản phẩm hỗ trợ và không phá vỡ grant/client identity.
- Không giả định `client_id` mới sẽ tự thừa hưởng refresh token, grant hoặc consent của `client_id` cũ.
- Chuẩn bị cửa sổ chuyển đổi được chấp thuận nếu không thể thay không gián đoạn.

### Bước 4 — Smoke test credential B

Kiểm tra B với AS **trước khi chuyển toàn bộ traffic**. Trong môi trường thử hoặc đường canary được phép, gọi token endpoint với grant/scope/audience phù hợp.

Ví dụ dạng wire (placeholder, không chứa bí mật thật):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example
Authorization: Basic <base64(client_id:secret-B)>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.orders.example
```

Lưu ý với `client_secret_basic` theo RFC 6749: trước khi tạo giá trị Basic, `client_id` và `client_secret` phải được mã hóa theo quy tắc `application/x-www-form-urlencoded` của RFC 6749, rồi ghép `encoded_client_id:encoded_secret` và Base64. Dùng **OAuth library chuẩn** thay vì tự ghép header, đặc biệt nếu giá trị chứa ký tự đặc biệt. Dùng **TLS**, không log Authorization header.

Kiểm tra:

- Token endpoint xác thực thành công với B.
- Scope và audience được cấp vẫn đúng giới hạn mong muốn.
- Token là opaque như hợp đồng, được RS introspect và dùng đúng API.
- AS audit ghi đúng client ID mà không ghi raw secret.

### Bước 5 — Chuyển workload sang B

Cập nhật **tham chiếu/phiên bản secret** trong cấu hình workload hoặc secret injector, không viết B vào mã nguồn. Chuyển từng cụm replica/region:

```mermaid
sequenceDiagram
    autonumber
    participant OP as Operator / Secret Manager
    participant AS as Authorization Server
    participant C1 as Client Replica A
    participant C2 as Client Replica B
    OP->>AS: Đăng ký secret B; A vẫn active nếu hỗ trợ
    OP->>C2: Cập nhật secret reference đến B
    C2->>AS: Token request với B
    AS-->>C2: Token hoặc lỗi cần xử lý
    OP->>OP: Quan sát lỗi, rollout và phiên bản secret
    OP->>C1: Cập nhật/restart tới B
    C1->>AS: Token request với B
    AS-->>C1: Token mới
    OP->>AS: Thu hồi A sau khi đủ điều kiện
```

Một số SDK giữ credential trong memory và **không tự reload** khi secret manager đổi giá trị. Cần hot reload đúng cách, recreate client hoặc restart có kiểm soát. Xác nhận các **worker ít chạy** và tác vụ hẹn giờ không dùng A khi được đánh thức.

### Bước 6 — Thu hồi A và kiểm chứng

Sau overlap hữu hạn và quan sát đầy đủ:

1. Vô hiệu hóa A tại AS.
2. Kiểm tra request thử bằng A **bị từ chối**, còn B được chấp nhận.
3. Kiểm tra token endpoint, luồng refresh phù hợp, introspection caller và các job liên quan vẫn hoạt động.
4. Thu hồi quyền đọc A ở secrets manager và dọn tham chiếu cũ theo chính sách lưu trữ/audit.
5. Ghi kết quả rotation, thời điểm, owner và bất thường; **không ghi secret**.

Không nên “xóa audit trail” chỉ vì secret hết hiệu lực; giữ metadata vận hành an toàn để truy vết.

## 7. Rotation khóa dùng ký client assertion

Một confidential client có thể xác thực bằng **JWT client assertion** theo RFC 7523; trong một số profile cơ chế này có tên `private_key_jwt`.

Thay vì gửi shared secret, client ký một JWT bằng **private key** của mình; AS dùng **public key tin cậy** để xác minh.

### 7.1. Client assertion hoạt động ra sao?

Các trường điển hình của assertion có thể như sau:

```json
{
  "iss": "reporting-service",
  "sub": "reporting-service",
  "aud": "https://auth.example/oauth2/token",
  "iat": 1893455700,
  "exp": 1893455760,
  "jti": "random-unique-id-123"
}
```

Header JWT ví dụ:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "reporting-service-key-v2"
}
```

Đây là dữ liệu minh họa; thuật toán, `aud` chính xác, TTL, `jti`, replay prevention và các claim bắt buộc phải theo **AS và profile xác thực**. `kid` là **gợi ý định danh khóa** để chọn key đúng, **không tự là bằng chứng tin cậy**. AS không được tùy tiện tải khóa theo URI do assertion lạ yêu cầu.

### 7.2. Quy trình rotation key pair

1. **Tạo key pair mới B** bằng công cụ mật mã đáng tin, giữ private key trong KMS/HSM hoặc keystore có ACL phù hợp.
2. **Đăng ký public key B** với AS hoặc thêm vào JWKS mà AS đã tin cậy; **không bao giờ** đưa private key vào JWKS.
3. **Chờ khóa B được AS quan sát** qua cơ chế refresh cache/JWKS và kiểm tra AS chấp nhận assertion ký bởi B.
4. **Chuyển client bắt đầu ký với B** và đặt `kid` tương ứng, đồng thời giữ public key A trong thời gian overlap cần thiết.
5. **Quan sát các replica**: còn instance nào ký bằng A hay không, có lỗi signature validation hay `unknown kid` nào không.
6. **Gỡ A khỏi trust set** sau khi mọi assertion cũ hết hạn và grace period được duyệt kết thúc; xóa quyền sử dụng private key A.
7. **Kiểm thử A bị từ chối, B được chấp nhận**; kiểm tra AS/JWKS cache ở mọi vùng.

**Thứ tự quan trọng:** công bố/đăng ký **public key B trước** khi client bắt đầu ký B. Nếu client phát assertion với `kid=B` mà AS vẫn dùng JWKS cache chỉ có A, token endpoint sẽ từ chối, tạo gián đoạn.

### 7.3. Những lỗi hay gặp

- **Private key B bị ghi vào JWKS công khai** — tuyệt đối không.
- Dùng lại `kid` cho khóa khác và dựa vào cache cũ — làm tăng nguy cơ chọn nhầm khóa.
- Cho phép `alg=none` hoặc tin thuật toán do assertion đề xuất ngoài allowlist — nguy cơ phá ranh giới xác thực.
- Tin public key do client tự chỉ vào một URL không được đăng ký — nguy cơ key substitution/SSRF.
- Gỡ public key A trước khi các assertion ký A đang còn sống hoặc các replica client đã đổi hoàn toàn — gián đoạn xác thực.
- Cho phép assertion sống quá lâu, dùng lại `jti` không được kiểm soát hoặc chấp nhận assertion sai audience — tăng nguy cơ replay.

Khác với việc thay một secret chia sẻ, rotation với JWT client authentication cần xử lý **private key lifecycle**, **public key distribution**, **JWKS cache** và **JWT assertion validation** cùng lúc.

## 8. Rotation chứng chỉ mTLS

**Mutual TLS (mTLS)** cho phép AS xác thực client dựa trên chứng chỉ được trình trong TLS handshake, theo cơ chế mà AS hỗ trợ. OAuth 2.0 mTLS client authentication được mô tả tại **RFC 8705**.

Credential có thể gồm:

- **Private key** dùng cho chứng chỉ phía client.
- **Chứng chỉ X.509** và chain.
- **Trust policy** tại AS: CA, subject DN hoặc SAN theo kiểu xác thực/cấu hình.
- Thông tin binding giữa client identity với chứng chỉ đã đăng ký.

### 8.1. Quy trình luân chuyển certificate

1. Phát hành **private key và chứng chỉ mới B** theo PKI policy.
2. Xác minh B có EKU, thời hạn, chain, key usage và subject/SAN phù hợp cơ chế được AS sử dụng.
3. **Cập nhật trust hoặc registration** để AS có thể chấp nhận B. Với một số cấu hình xác thực dựa trên SAN/DN, việc đổi cert giữ nguyên định danh được hỗ trợ; với cách pin leaf cert/thumbprint, cần đăng ký B rõ ràng.
4. Chạy kết nối mTLS thử tới đúng endpoint và xác nhận client identity được ánh xạ đúng.
5. Chuyển client/gateway sang B; xác minh các connection pool và kết nối TLS mới thực sự dùng B.
6. Chờ thời gian chuyển đổi được duyệt, sau đó bỏ trust của A và vô hiệu hóa key/cert A khi phù hợp.
7. Kiểm thử A không còn được chấp nhận, B vẫn hoạt động; giám sát TLS handshake failures.

**Không có guarantee chung** rằng hai chứng chỉ cũ/mới cùng được chấp nhận: điều này phụ thuộc AS, trust store và phương thức mTLS client authentication.

### 8.2. Đặc biệt: mTLS-bound access token

RFC 8705 cũng mô tả **certificate-bound access token**. Khi token bị ràng buộc với chứng chỉ A, Resource Server có thể cần thấy đúng chứng chỉ A (hoặc bằng chứng tương ứng) để chấp nhận token.

Nếu client chuyển sang chứng chỉ B, **access token đã cấp và đang bị bind với A có thể không dùng được cùng B**, dù AS vẫn trả `active: true`.

Vì vậy kế hoạch rotation mTLS cần tách hai câu hỏi:

- **AS chấp nhận B để xác thực client và cấp token mới chưa?**
- **RS có chấp nhận các token cũ được ràng buộc với A khi request trình chứng chỉ B không?** Thông thường **không**, trừ khi có cơ chế/binding khác được quy định rõ.

Một chiến lược an toàn là **phát hành token mới gắn B**, chuyển lưu lượng sang B, giữ đường tương thích có hạn cho token cũ nếu chính sách cho phép, sau đó thu hồi A. Không vô tình biến token sender-constrained thành Bearer token tự do để “làm cho rotation chạy được”.

### 8.3. Các yếu tố khác với client secret

- Kết nối TLS sống lâu có thể giữ session/connection state cũ; cần bảo đảm **connection pool được tạo lại** khi chuyển sang B.
- AS có thể kiểm tra cert tại layer proxy; proxy và ứng dụng cần thống nhất **identity được xác thực**, tránh tin header certificate do client tự giả mạo.
- Chứng chỉ và khóa là hai hiện vật khác nhau; rotation có thể cần **re-key** thay vì chỉ renew cùng private key.
- Gia hạn thời hạn certificate không tự cập nhật những token đã được ràng buộc với dấu vân tay chứng chỉ cũ.

## 9. Credential rotation tại introspection endpoint

Trong hệ thống opaque token, Resource Server hoặc gateway thường phải **xác thực với AS mỗi khi gọi introspection** nếu không dùng cache còn hạn.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <introspection-caller-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_example_access_token&token_type_hint=access_token
```

Nếu credential introspection bị rotation sai:

- AS có thể trả HTTP `401`/`403` cho **caller introspection**.
- RS **không nhận được kết quả `active` đáng tin**.
- Các request API mới không thể xác minh opaque token nếu không có cache hợp lệ.
- Một implementation sai có thể **cho qua request khi introspection lỗi**: đây là lỗi bảo mật nghiêm trọng.

### 9.1. Lỗi caller authentication không phải token inactive

Cần phân biệt:

| Kết quả từ AS introspection | Ý nghĩa |
| --- | --- |
| HTTP 200, `{"active": true, ...}` | AS công nhận token đang hoạt động, tiếp tục kiểm tra scope/audience/quyền |
| HTTP 200, `{"active": false}` | Token không hoạt động; RS từ chối |
| HTTP 401/403 từ AS khi gọi introspection | Credential hoặc quyền **của RS/caller** có vấn đề; không tự kết luận token inactive |
| HTTP 5xx, TLS error, timeout | Chưa có kết quả mới từ AS |
| HTTP 200 nhưng thiếu `active` hoặc `active` sai kiểu | Phản hồi sai hợp đồng; không cấp quyền |

**Nguyên tắc fail closed:** khi AS/introspection không đưa ra chứng cứ hợp lệ và RS không có cache còn hạn đúng chính sách, **không cấp quyền**. Có thể trả `503 Service Unavailable` cho lỗi phụ thuộc thay vì gán sai token thành `invalid_token`.

### 9.2. Thiết kế rotation RS credential ít gián đoạn

1. Chuẩn bị credential mới cho **mỗi introspection caller** và đăng ký với AS.
2. Smoke test introspection bằng B trong staging và production canary với **token kiểm thử** hợp lệ theo chính sách.
3. Chuyển từng RS/gateway replica sang B.
4. Theo dõi tỷ lệ lỗi caller auth và số cache hit/miss.
5. Chỉ khi mọi instance dùng B, thu hồi A; nếu không hỗ trợ overlap, lập kế hoạch thay thế khác.
6. Sau thu hồi, xác minh request introspection với A không còn được chấp nhận.
7. Kiểm thử khi AS lỗi: API không được fail open hoặc dùng cache đã hết hạn.

Đối với introspection, **cửa sổ cache token active có thể che giấu lỗi rotation**. Một RS tiếp tục xử lý request nhờ cache chưa chắc đã xác thực được với AS bằng credential mới. Smoke test phải **buộc một lần introspection mới** trong phạm vi kiểm thử để chắc chắn B hoạt động.

## 10. Rotation và vòng đời opaque access token

Đây là bảng phân biệt sự kiện và tác động **không nên nhầm lẫn**:

| Sự kiện | Client có lấy token mới được không? | Token đã cấp có tự hết hiệu lực không? |
| --- | --- | --- |
| Thay secret A bằng B, cùng client ID, AS chấp nhận B | Có, nếu request/grant hợp lệ | **Không nhất thiết**; AS quyết định token/grant state |
| Thu hồi client secret A | Client dùng A không lấy token mới | Token đã cấp **có thể** vẫn active |
| Thu hồi access token tại AS | Client vẫn có thể có credential B hợp lệ | Token bị thu hồi phải được RS từ chối khi trạng thái mới được phản ánh |
| Thu hồi refresh token/grant | Theo policy, các luồng mới có thể cần authorization lại | Access token đã cấp có thể chịu tác động tùy AS policy |
| Rotate private key JWT client assertion | Client dùng khóa B ký assertion mới | Existing access token không tự đổi audience/scope |
| Rotate mTLS cert cho token có certificate binding | Token mới có thể bind với B | Token cũ bind A **có thể không dùng được với B** |
| AS vô hiệu hóa toàn client registration | Client không được xác thực nữa | Tác động đến token đã cấp phụ thuộc AS và chính sách thu hồi |

**Tình huống bảo mật cần đánh giá riêng:** client secret A bị lộ và kẻ tấn công có thể đã xin các access token hợp lệ. Việc vô hiệu hóa A **chỉ chặn dùng A để xin token mới**; những access token kẻ tấn công đã lấy **có thể vẫn hoạt động**. Trong sự cố thật, AS cần cân nhắc **revoke token/grant/client sessions** liên quan và đo độ trễ thu hồi ở Resource Server.

### 10.1. Caching introspection và rotation

Một RS có thể cache phản hồi:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

TTL cache tích cực phải hữu hạn và, nếu có `exp`, không vượt thời hạn còn lại của token:

```text
remaining = max(0, exp - now - clockSkewMargin)
cacheTtl  = min(configuredMaxPositiveTtl, remaining)
```

Khi AS thu hồi token do lộ credential, cache `active: true` có thể khiến RS **tiếp tục chấp nhận token trong cửa sổ TTL** nếu không có invalidation. Vì vậy incident response cần đo độ trễ **revoke → RS deny**, không chỉ báo “AS đã thu hồi xong”.

Nếu AS/introspection timeout trong lúc credential rotation, RS **không** được kéo dài cache đã hết TTL hoặc tự cho qua token.

## 11. Thiết kế secrets manager và phân phối credential

Một hệ thống an toàn cần phân biệt **nơi lưu bí mật**, **nơi đăng ký bí mật với AS** và **nơi client tải bí mật vào runtime**.

```mermaid
flowchart TD
    OPS["Operator / Rotation Controller"] --> SM["Secrets Manager / KMS"]
    OPS --> AS["Authorization Server Registration"]
    SM --> W1["Client Replica 1"]
    SM --> W2["Client Replica 2"]
    SM --> W3["Scheduled Worker"]
    W1 -->|"Client auth"| AS
    W2 -->|"Client auth"| AS
    W3 -->|"Client auth"| AS
    AS --> OBS["Audit / Metrics"]
```

### 11.1. Yêu cầu vận hành

- **Quyền tối thiểu**: mỗi workload chỉ đọc được credential của chính nó, không phải tất cả client secret.
- **Versioning**: có thể nhận biết instance đang dùng version A hay B **không cần log giá trị secret**.
- **Atomic update**: tránh đọc nửa cert mới/nửa key cũ khi cập nhật file/cấu hình.
- **Hot reload hoặc rolling restart**: quyết định rõ thư viện nào đọc secret mỗi request, thư viện nào giữ vào memory.
- **Audit**: ai tạo/đăng ký/thu hồi credential, lúc nào và cho client nào.
- **Disaster recovery**: dự phòng hoặc batch worker cũng phải lấy credential mới; không dựa vào bản sao secret cũ trong image.
- **Hạn chế phơi bày**: không in `Authorization` header trong tracing, debug HTTP hoặc error report.
- **Phân tách môi trường**: không dùng cùng secret ở production và staging.
- **Giám sát**: thông báo trước hết hạn và sau khi secret còn được sử dụng vượt grace period.

### 11.2. Mẫu cấu hình không chứa secret

```yaml
oauth:
  client_id: reporting-service
  token_endpoint: https://auth.example/oauth2/token
  client_auth_method: client_secret_basic
  secret_reference: prod/oauth/reporting-service/client-secret
  expected_resource: https://api.orders.example
  required_scope: orders.read

rotation:
  overlap_policy: limited-and-audited
  reload_strategy: rolling-restart
  old_version_disable_after_verified_cutover: true
```

Đây là **cấu hình ví dụ**, không phải chuẩn OAuth hoặc schema của một sản phẩm cụ thể. `secret_reference` trỏ đến secret manager; **không lưu client secret thực trong YAML**.

## 12. Pseudocode orchestration rotation

Sau đây là mô hình vận hành an toàn cho **AS hỗ trợ hai client credential đồng thời**. Không áp dụng máy móc cho AS chỉ cho phép một credential.

```text
function rotateClientCredential(clientId):
    assert authorizedOperatorAndChangeWindow()
    oldVersion = registry.currentCredentialVersion(clientId)
    newCredential = secureGenerator.createNewCredential()
    secretStore.writeRestrictedNewVersion(clientId, newCredential)

    asRegistry.enableAdditionalCredential(clientId, newCredential)
    assert canAuthenticateAndObtainExpectedToken(clientId, newCredential)

    rollout.replaceCredentialReferenceGradually(clientId, newCredential.version)

    metrics = observeAuthenticationByVersionAndErrorRate(clientId)
    if rolloutFailed(metrics):
        stopFurtherRollout()
        investigateWithoutLoggingSecrets()
        if oldVersion is NOT compromised:
            revertWorkloadsToOldVersionWithinApprovedOverlap()
        else:
            keepOldCredentialDisabledOrLimitExposure()
            activateIncidentRecoveryPlan()
        return FAILED

    assert allExpectedWorkloadsUse(newCredential.version)
    assert oldCredentialUseIsZeroForAgreedObservationWindow()
    assert newCredentialWorksForTokenAndIntrospectionPathsAsNeeded()

    asRegistry.revokeCredential(clientId, oldVersion)
    assert oldVersionRejectedByAS(clientId)
    assert newCredentialStillAcceptedByAS(clientId)

    secretStore.restrictOrRetireOldVersion(clientId, oldVersion)
    audit.recordRotationMetadataOnly(clientId, oldVersion, newCredential.version)
    return COMPLETED
```

Trong thực tế, các bước trên phải có **timeout, idempotency, retry có giới hạn, kiểm tra trạng thái phân tán và phê duyệt đúng trách nhiệm**. Nếu client secret đã lộ, cần chạy **incident response** và không mở lại A chỉ vì rollout gặp lỗi.

### 12.1. Idempotency và trường hợp lỗi giữa chừng

Một hệ thống tự động hóa có thể bị crash sau khi thêm B nhưng trước khi cập nhật workload. Nếu lần chạy sau không nhận biết B đã tồn tại, nó có thể tạo thêm nhiều credential, kéo dài overlap và làm khó audit.

Rotation controller nên giữ **operation ID**, **version**, **trạng thái từng bước** và khả năng tiếp tục dựa trên trạng thái thực tế ở AS và secret store. Mỗi lần chạy phải biết:

- B đã được tạo chưa?
- AS đã chấp nhận B chưa?
- Bao nhiêu workload đã chuyển?
- A còn đang active không?
- Thời hạn thu hồi A là khi nào?

Đừng coi rollback là thao tác “chạy ngược” vô điều kiện. Với credential A **đã bị lộ**, rollback bằng cách kích hoạt lại A là sai về bảo mật.

## 13. Khi rotation gây lỗi: chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra an toàn |
| --- | --- | --- |
| Token endpoint trả `invalid_client` hàng loạt | Client dùng A đã bị revoke; cấu hình sai ID/secret; AS chưa nhận B | Kiểm tra credential version và AS auth logs (không log secret) |
| Chỉ vài replica lỗi | Rolling update chưa xong; process không reload secret | Kiểm tra version fingerprint an toàn/triển khai theo replica |
| Job chạy ban đêm mới lỗi | Batch worker vẫn dùng A | Inventory toàn bộ workload và lịch chạy |
| JWT assertion bị lỗi `unknown kid` | AS/JWKS cache chưa thấy public key B | Kiểm tra JWKS publication, cache TTL và key registration |
| JWT assertion bị báo chữ ký sai | Private key không khớp public key, algorithm mismatch | Kiểm tra trust registration và chữ ký test không lộ key |
| TLS handshake fail sau cert rotation | Sai chain, SAN/DN, CA trust, EKU hoặc connection pool | Kiểm tra mTLS config và logs an toàn |
| Token mới lấy thành công nhưng API trả 401 | Audience/scope không phù hợp, token binding mTLS khác, token inactive | Introspection/validation test theo đúng route |
| RS introspection trả 401 từ AS | Credential introspection của RS đã bị rotate sai | Smoke test caller auth bằng B |
| API đột nhiên 503 khi cache hết hạn | Introspection caller credential lỗi và cache trước đó che khuất | Buộc cache miss kiểm thử, đo AS errors |
| Client cũ vẫn lấy token bằng A sau cutoff | AS chưa thật sự revoke A hoặc cấu hình replica lệch | Test negative auth với A qua mọi AS entry point |
| Không thể thu hồi secret cũ vì cần rollback | Quy trình migration chưa hoàn tất | Dừng rollout, xử lý workload còn A; không gia hạn vô hạn |
| Credential bị lộ nhưng AS chỉ đổi secret | Token đã bị attacker lấy có thể còn active | Điều tra grant/token và kế hoạch revoke/invalidation |

### 13.1. Ranh giới fail closed

Nếu client không thể xác thực với AS, nó **không được tự tạo opaque token** hoặc dùng secret bị thu hồi để “thử lại vô hạn”.

Nếu RS không thể introspect vì rotation credential của RS, nó **không được bỏ kiểm tra token** hoặc tin `active: true` từ dữ liệu không đáng tin. Có thể dùng cache còn hạn theo chính sách, hoặc trả lỗi phụ thuộc; **không cấp quyền khi thiếu bằng chứng**.

## 14. Rotation trong sự cố credential bị lộ

Khi có chỉ dấu credential đã bị lộ, quy trình khác rotation định kỳ. Một trình tự tham khảo:

1. **Khoanh vùng và bảo vệ chứng cứ**: xác định client ID, môi trường, thời điểm nghi ngờ và quyền của credential.
2. **Hạn chế khai thác mới**: vô hiệu hóa A sớm theo mức rủi ro, có thể chấp nhận gián đoạn.
3. **Cấp B bằng kênh tin cậy độc lập**: tránh tạo B trên máy hoặc pipeline nghi đã bị xâm nhập.
4. **Đổi credential của mọi workload liên quan**, gồm batch, dự phòng và introspection callers nếu cùng phạm vi rủi ro.
5. **Kiểm tra access/refresh token hoặc grant có thể đã bị tạo bằng A**: nếu có rủi ro, thu hồi/thu hẹp theo AS policy; cân nhắc phải cấp quyền lại.
6. **Đẩy nhanh việc RS nhận trạng thái revoke**: giảm TTL cache, invalidation hoặc kiểm tra mới nếu thiết kế cho phép; kiểm tra trực tiếp tại API.
7. **Tìm và xóa nguồn rò rỉ**: log, secret in CI, backup, repo, monitoring; đánh giá quyền truy cập và thời gian lưu.
8. **Xác minh A không còn hoạt động**, B hoạt động, không có instance dùng A; ghi post-incident review.
9. **Không rollback về A** đã bị xâm phạm ngay cả khi có lỗi. Phải dùng B hoặc tạo C theo quy trình khôi phục.

Điều cần tránh là đồng nhất “đã thay secret” với “đã chặn mọi truy cập từ credential bị lộ”. Với opaque token, kẻ tấn công có thể đã sở hữu **access token được cấp trước khi A bị revoke**; phải xem xét trạng thái của chính token.

## 15. Bảng kiểm thử end-to-end

| Test case | Kết quả mong đợi |
| --- | --- |
| Trước rotation, A hợp lệ và B chưa được đăng ký | A được AS chấp nhận; B bị từ chối |
| AS hỗ trợ overlap, B được thêm đúng cách | Cả A và B được chấp nhận trong cửa sổ có kiểm soát |
| Client rollout sang B | Các request mới xác thực bằng B, không lộ secret |
| Một replica vẫn dùng A | Metrics/audit phát hiện trước cutoff |
| Sau khi revoke A | A bị từ chối trên mọi AS entry point, B vẫn được chấp nhận |
| AS không hỗ trợ nhiều secret | Quy trình không giả định overlap; có kế hoạch thay thế rõ |
| Batch worker chỉ chạy mỗi ngày dùng A | Được phát hiện và đổi trước khi thu hồi A |
| Ứng dụng không reload secret trong memory | Rolling restart/recreate client được kiểm tra |
| Client gửi Basic auth với secret có ký tự đặc biệt | OAuth library encode chính xác theo RFC 6749 |
| Client cố gửi cả Basic và body secret như hai phương thức | Không dùng nhiều phương thức client auth đồng thời |
| Private-key JWT, public key B chưa đến AS | Không chuyển client ký B trước khi AS tin khóa mới |
| Private-key JWT, `kid` sai | AS từ chối assertion |
| Private-key JWT, sai `aud`, `exp` hoặc chữ ký | AS từ chối assertion |
| Đã chuyển ký B, key A được gỡ sau TTL | B vẫn xác thực được, A bị từ chối |
| Cert mTLS mới sai chain/SAN | AS từ chối, không bypass TLS |
| Cert mTLS B được chấp nhận | AS xác thực đúng client identity |
| Access token bind chứng chỉ A được trình với B | RS từ chối khi binding không khớp |
| Opaque token được cấp trước secret rotation vẫn active theo AS | RS dùng introspection đúng; không suy luận tự hết hiệu lực |
| Secret A bị lộ, attacker đã lấy token | Incident procedure xem xét revoke token/grant |
| Credential introspection RS mới B hoạt động | RS cache miss vẫn introspect thành công |
| Credential introspection RS cũ A bị revoke | AS từ chối A; RS không fail open |
| AS introspection lỗi và cache hết hạn | RS không cấp quyền |
| AS introspection lỗi nhưng cache còn hạn đúng ngữ cảnh | Chỉ xử lý theo policy, không vượt TTL/`exp` |
| Token đã thu hồi nhưng RS cache active | Đo và xác minh độ trễ revoke → deny |
| AS rolling update dẫn đến replica nhận B, replica không nhận | Test trên mọi endpoint/region phát hiện lệch cấu hình |
| Rotation bị crash giữa bước đăng ký B và rollout | Retry idempotent, không tạo tràn credential |
| Rollback trong rotation định kỳ, A chưa lộ | Chỉ thực hiện trong phạm vi policy |
| Rollback khi A bị lộ | Không kích hoạt lại A |
| Credential nằm trong log/CI artifact | Kiểm tra ngăn lưu và phát hiện rò rỉ |
| Token đúng active nhưng scope/audience sai | Resource Server vẫn từ chối API request |

Ngoài pass/fail, ghi nhận **thời gian chuyển đổi**, phần trăm workload dùng B, số xác thực bằng A sau thời điểm bắt đầu retire, mã lỗi `invalid_client`, lỗi JWT `kid`, TLS handshake failure, introspection p95/p99 và thời gian **token revoke → RS deny**. Không đưa credential thô vào metrics/audit.

## 16. Checklist vận hành credential rotation

1. **Kiểm kê loại client:** public hay confidential, có cơ chế client authentication nào thực sự?
2. **Gắn ownership:** client ID, môi trường, team, workload, endpoint và nơi lưu credential.
3. **Xác định khả năng AS:** hỗ trợ nhiều secret/key/cert đồng thời, cache JWKS, mTLS registration và hạn thu hồi.
4. **Tạo credential B an toàn:** CSPRNG/KMS/HSM/PKI, quyền tối thiểu, không ghi Git/log.
5. **Đăng ký và kiểm tra B trước rollout** nếu cơ chế cho phép.
6. **Chọn chiến lược triển khai:** canary, rolling update, secret reload/restart và batch workers.
7. **Xác minh end-to-end:** AS cấp token đúng client, scope, audience; RS introspect và cho phép đúng tài nguyên.
8. **Thu hồi A đúng hạn:** không kéo dài overlap vô thời hạn; kiểm tra A bị AS từ chối.
9. **Quản lý token đã cấp:** secret rotation khác revoke token; nếu compromise phải đánh giá access/refresh token và grant.
10. **Xử lý mTLS-bound token:** cert mới có thể cần token mới gắn cert B.
11. **Bảo vệ introspection caller:** rotation lỗi không được dẫn tới fail open tại Resource Server.
12. **Giới hạn cache:** TTL hữu hạn, không vượt `exp`, invalidation cho sự cố thu hồi nếu cần.
13. **Đảm bảo khả năng phục hồi:** rollback chỉ với credential chưa bị lộ, kế hoạch khôi phục bằng B/C cho incident.
14. **Audit và giám sát:** theo dõi phiên bản không nhạy cảm, lỗi xác thực, thời điểm retire và trạng thái replica.
15. **Kiểm thử định kỳ:** diễn tập cả rotation thông thường và tình huống khẩn cấp khi credential bị lộ.

**Kết luận:** Credential rotation là **quy trình đổi bằng chứng xác thực của OAuth client/Resource Server đối với Authorization Server**, không đơn thuần đổi một chuỗi bí mật. Luân chuyển tốt phải có **inventory, phân phối an toàn, overlap hữu hạn khi AS hỗ trợ, xác minh khóa/chứng chỉ mới, rollout, thu hồi credential cũ và đo lường**. Với opaque access token, đặc biệt phải nhớ: **đổi client credential không đồng nghĩa thu hồi token đã cấp**, và lỗi credential dùng cho introspection **không bao giờ được khiến Resource Server cho qua token không được xác minh**.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** client authentication, token endpoint, client secret và các grant.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** sử dụng access token tới Resource Server và Bearer errors.
- **RFC 7662 — OAuth 2.0 Token Introspection:** xác thực caller, kiểm tra `active` và metadata của opaque token.
- **RFC 7009 — OAuth 2.0 Token Revocation:** thu hồi token và vòng đời token/grant.
- **RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants:** client assertion ký số.
- **RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol:** đăng ký metadata client và cơ chế quản trị khi được hỗ trợ.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** khám phá metadata về endpoint và phương thức xác thực được AS công bố.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS authentication và token gắn chứng chỉ.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** giới hạn token theo Resource Server đích.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** ràng buộc người trình token bằng khóa, có thể liên quan đến kế hoạch thay khóa.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** các hướng dẫn bảo mật OAuth 2.0.
