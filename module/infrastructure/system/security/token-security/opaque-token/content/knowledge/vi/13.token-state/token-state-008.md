# Nguồn sự thật về trạng thái của opaque access token

Trong chương **Token state** thuộc module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài này làm rõ **nguồn sự thật về trạng thái** (*source of truth*) khi một hệ thống OAuth 2.0 sử dụng **opaque access token**. Mục tiêu là hiểu nơi nào có thẩm quyền kết luận token còn hiệu lực, dữ liệu nào ảnh hưởng kết luận đó, vì sao cache/replica có thể phản ánh trạng thái cũ và cách Authorization Server (AS) cùng Resource Server (RS) phối hợp qua **introspection** để kiểm soát **scope, audience, thời hạn, thu hồi và khả năng chịu lỗi**.

Opaque token thường là giá trị khó đoán, không có claims để RS tự đọc. Vì vậy, việc chấp nhận token không chỉ là so khớp một chuỗi; đó là **một quyết định dựa trên trạng thái có thẩm quyền**. Thiết kế sai nguồn sự thật có thể dẫn tới hai lỗi nghiêm trọng: **token vừa cấp bị từ chối vì bản ghi chưa đồng bộ**, hoặc **token đã thu hồi vẫn được chấp nhận quá lâu vì hệ thống chỉ đọc bản sao cũ**.

Sau bài học, bạn có thể:

- Phân biệt **trạng thái có thẩm quyền**, **kết quả introspection**, **bản sao đọc** và **cache**.
- Liệt kê các yếu tố khiến access token active/inactive, không chỉ riêng cột `revoked`.
- Thiết kế luồng phát hành, xác minh và thu hồi token có tính nhất quán phù hợp.
- Định lượng cửa sổ trạng thái cũ khi RS cache introspection hoặc AS đọc replica.
- Chọn hành vi fail-closed khi hệ thống không xác minh được token.
- Thiết kế kiểm thử, audit và chỉ số vận hành cho hệ thống nhiều instance/vùng.

## 1. “Nguồn sự thật về trạng thái” nghĩa là gì?

Trong một hệ thống phân tán, **source of truth** là tập dữ liệu và quy tắc mà hệ thống đã xác định là **có thẩm quyền** khi phải quyết định trạng thái token. Nó trả lời câu hỏi:

> Tại thời điểm kiểm tra, hệ thống dựa vào đâu để biết token đã được phát hành hợp lệ, còn hạn, chưa bị thu hồi và có còn được phép sử dụng trong ngữ cảnh đang xét?

Với opaque access token, nguồn sự thật thường thuộc về **Authorization Server và các kho dữ liệu/chính sách mà AS quản lý**. RS **không phải** nguồn phát hành hay nơi tự quyết định token có thực sự được AS cấp; RS nhận bằng chứng xác minh từ AS rồi áp dụng thêm chính sách API của mình.

Nguồn sự thật **không đồng nghĩa** với:

- **Một cột `active=true` cố định trong database.** Trạng thái có thể được tính từ thời gian, thu hồi, grant, client và chính sách.
- **Một máy database duy nhất.** Có thể có primary, quorum, transaction log hoặc hệ thống lưu trữ phân tán khác nếu tất cả cùng thực hiện hợp đồng nhất quán.
- **Một phản hồi introspection được cache tại RS.** Cache là bản chụp quyết định tại một thời điểm; nó có thể cũ sau khi token bị thu hồi.
- **Dữ liệu tự khai trong HTTP request của client.** Một header `X-User-ID` hoặc giá trị opaque token không tự chứng minh quyền.
- **Bảng quyền nghiệp vụ tại RS.** Dữ liệu đó là nguồn sự thật cho *quyền trên tài nguyên*, không tự chứng minh access token do AS cấp vẫn active.

### Ví dụ ngắn

AS phát hành token `T` cho Inventory Worker lúc 09:00, hết hạn lúc 09:15, có scope `reports:read` và audience `reports-api`. Lúc 09:05, quản trị viên thu hồi `T`.

- **Token store/grant state có thẩm quyền** phải phản ánh quyết định thu hồi.
- **AS introspection** phải xác định `T` inactive theo trạng thái và chính sách được áp dụng.
- **RS introspection cache** có thể vẫn giữ kết quả `active:true` trước 09:05 trong một khoảng TTL được thiết kế.
- **Quyền đọc từng báo cáo** vẫn do RS kiểm tra riêng, kể cả trước khi token bị thu hồi.

Một kết quả `active:true` trong cache **không phải trạng thái bất biến** của token.

## 2. Nguồn sự thật là trách nhiệm của bên nào?

Bảng dưới đây phân tách quyền quyết định:

| Thành phần | Thông tin có thẩm quyền | Không nên tự làm |
| --- | --- | --- |
| **Authorization Server (AS)** | Cấp token; xác định trạng thái token/grant, client, scope, audience và chính sách xác minh | Coi mọi lỗi database là token active |
| **Token/grant store** | Lưu token reference, thời gian, trạng thái thu hồi, liên kết grant/client/subject | Tự thay thế toàn bộ logic chính sách của AS |
| **Identity/consent/policy store** | Trạng thái chủ thể, quyền ủy quyền, consent và các điều kiện được AS áp dụng | Mặc định mọi thay đổi trong các kho đều thu hồi token nếu chưa có quy tắc |
| **Introspection endpoint** | Cung cấp kết quả có thẩm quyền của AS cho caller được xác thực, theo RFC 7662 | Trả `active:true` khi không kiểm tra được trạng thái |
| **Resource Server (RS)** | Chính sách audience, scope endpoint, quyền truy cập object/tenant của API | Tự giải mã opaque token để suy hiệu lực |
| **RS introspection cache** | Lưu tạm bằng chứng xác minh đã nhận theo TTL | Tự nhận là nguồn sự thật vĩnh viễn của AS |
| **Replica/read cache của AS** | Bản sao phục vụ truy vấn nhanh | Đảm bảo thu hồi tức thời khi dữ liệu chưa đồng bộ |

### Phân biệt hai quyết định bắt buộc

**Quyết định A — Token có còn hoạt động không?**

AS đánh giá token/grant và các chính sách liên quan rồi cung cấp `active` qua introspection. Đây là phần **token validation**.

**Quyết định B — Request cụ thể có được phép không?**

RS kiểm tra token dành cho API nào, scope cần thiết và chủ thể/client có quyền với đơn hàng/báo cáo/tenant đang yêu cầu không. Đây là phần **resource authorization**.

Chỉ khi **cả hai** đạt thì API mới được xử lý. Một token active với scope `orders:read` vẫn không được dùng để đọc đơn hàng của người khác nếu RS không cho phép.

## 3. Các lớp trạng thái trong kiến trúc opaque token

```mermaid
flowchart TD
    C["OAuth Client"] -->|"Bearer opaque token"| RS["Resource Server"]
    RS -->|"Introspection khi không có cache hợp lệ"| IE["AS Introspection API"]
    IE --> VE["Đánh giá hiệu lực token"]
    VE --> TS[("Token state có thẩm quyền")]
    VE --> GS[("Grant / consent / client policy")]
    VE --> T["Đồng hồ và quy tắc expires/nbf"]
    IE -->|"active, aud, scope, exp ... "| RS
    RS --> RC[("Introspection cache có TTL")]
    RS --> RP[("Dữ liệu và quyền tài nguyên của RS")]
    TS -.-> REP[("Replica / materialized view")]
    REP -.-> VE
```

Sơ đồ dùng đường nét đứt cho replica nhằm nhấn mạnh: **AS có thể sử dụng bản sao để phục vụ truy vấn, nhưng phải biết mức độ nhất quán và giới hạn độ trễ của nó**.

Có ít nhất bốn lớp thông tin cần tách:

1. **Trạng thái gốc của token:** token đã phát hành, thời điểm cấp, thời điểm hết hạn, dấu hiệu thu hồi, metadata liên kết.
2. **Trạng thái liên quan:** grant/consent, client, chủ thể, policy và khóa/chứng chỉ ràng buộc token nếu có.
3. **Quyết định introspection hiện tại:** AS kết hợp trạng thái và thời gian để trả `active:true` hoặc `active:false` cùng metadata được phép.
4. **Bản sao quyết định:** RS cache kết quả trong một cửa sổ giới hạn, sau đó phải hỏi lại.

“Có một nguồn sự thật” không đòi tất cả dữ liệu phải nằm một bảng. Trong hệ thống thực tế, **quy tắc tổng hợp trạng thái** là phần quan trọng của hợp đồng, còn các kho dữ liệu có thể được tổ chức thành nhiều dịch vụ.

## 4. Trạng thái token được quyết định bởi những yếu tố nào?

Một cách mô hình hóa **khái niệm**, không phải công thức chuẩn bắt buộc:

```text
active(token, now, caller_context) =
    token_exists(token)
    AND issuance_was_valid(token)
    AND not_before_is_satisfied(token, now)
    AND not_expired(token, now)
    AND not_revoked(token)
    AND grant_client_subject_policy_allows(token)
    AND introspection_caller_is_allowed_for_token(caller_context)
```

Thực tế RFC 7662 cho phép AS tự xác định `active` theo trạng thái và quyền của caller, và những điều kiện trên phụ thuộc **hợp đồng AS**. Ví dụ, một hệ thống có thể không có trường `not_before` hoặc không tự thu hồi access token cũ khi client secret được luân chuyển.

| Yếu tố | Dữ liệu/nguồn | Điều cần nhớ |
| --- | --- | --- |
| Token tồn tại và đã cấp hợp lệ | Token store hoặc cơ chế xác minh của AS | Chuỗi ngẫu nhiên đúng cú pháp không có nghĩa đã được cấp |
| `issued_at` | Metadata phát hành | Hữu ích cho audit/TTL; không tự chứng minh hiện tại active |
| `not_before` hoặc `nbf` nếu có | Metadata token/policy | Chưa tới thời điểm cho phép thì không active |
| `expires_at` / `exp` | Metadata token và đồng hồ tin cậy | Hết hạn không phụ thuộc bản ghi đã được dọn khỏi DB |
| Thu hồi token | Dấu `revoked_at`/version/tombstone | Phải vô hiệu trong phạm vi và thời điểm chính sách thu hồi |
| Grant/consent | Grant hoặc consent store | Có thể ảnh hưởng token cũ nếu AS được thiết kế kiểm tra lại |
| Trạng thái client | Client registry/policy | Client bị khóa có thể chặn cấp token mới; token cũ có tự inactive hay không là chính sách riêng |
| Trạng thái người dùng/chủ thể | Identity/policy | Khóa tài khoản có thể vô hiệu token nếu profile AS quy định |
| Scope/audience | Metadata phát hành và policy | RS vẫn phải kiểm tra phù hợp với API và thao tác |
| Caller introspection | Credential và quyền của RS | AS có thể không tiết lộ trạng thái/metadata cho caller không được phép |

### Tránh hiểu sai một trường `status`

Có hệ thống lưu:

```yaml
token_record:
  revoked: false
  expires_at: "2030-01-01T09:15:00Z"
  scope: ["reports:read"]
  audience: ["reports-api"]
```

Nếu hiện tại đã qua 09:15, token **không còn hợp lệ** mặc dù `revoked:false`. Không dùng một cột boolean `revoked` làm kiểm tra duy nhất.

Ngược lại, một token còn 10 phút trước khi hết hạn vẫn có thể inactive nếu đã bị thu hồi hoặc grant liên quan không còn hiệu lực theo chính sách AS.

## 5. Dữ liệu nguồn sự thật cần lưu như thế nào?

Trong mô hình opaque access token dựa trên trạng thái server, AS có thể sinh giá trị bí mật bằng CSPRNG và lưu **khóa tra cứu một chiều** thay vì raw bearer token.

Ví dụ:

```text
raw_token = base64url_no_padding(secure_random(32))   # 256 bit
lookup_id = HMAC_SHA256(token_lookup_secret, raw_token)
```

Token được gửi cho client **qua TLS**; raw token không nên được ghi vào access log, backup hoặc trace. HMAC key phải được giữ bí mật và có phương án rotation. Đây là một **lựa chọn kiến trúc**, không phải yêu cầu bắt buộc của RFC 6749/7662.

### Một schema minh họa

```sql
CREATE TABLE access_tokens (
    token_lookup_id BYTEA PRIMARY KEY,
    issuer_id       TEXT NOT NULL,
    client_id       TEXT NOT NULL,
    subject_id      TEXT,
    grant_id        TEXT,
    scope           TEXT[] NOT NULL,
    audience        TEXT[] NOT NULL,
    issued_at       TIMESTAMPTZ NOT NULL,
    not_before      TIMESTAMPTZ,
    expires_at      TIMESTAMPTZ NOT NULL,
    revoked_at      TIMESTAMPTZ,
    state_version   BIGINT NOT NULL DEFAULT 1
);

CREATE INDEX access_tokens_expiry_idx
    ON access_tokens (expires_at);

CREATE INDEX access_tokens_grant_idx
    ON access_tokens (grant_id);
```

Đây chỉ là **mô hình dữ liệu giảng dạy**; một AS thật có thể sử dụng key-value store, bảng khác, transaction log hoặc lưu trạng thái theo grant. Trường `state_version` có thể hỗ trợ cập nhật đồng thời và invalidation, nhưng không phải trường OAuth tiêu chuẩn.

Để đưa ra quyết định chính xác, cần ràng buộc token với:

- **Issuer**: miền phát hành nào có quyền xác nhận token.
- **Client** và subject/service principal theo loại grant.
- **Scope/audience thực sự được cấp**, không phải chỉ scope do client yêu cầu.
- **Thời điểm hết hạn và not-before** khi áp dụng.
- **Liên kết grant/consent** nếu chính sách cần thu hồi theo chuỗi.
- **Trạng thái thu hồi** được ghi có thể kiểm tra.
- **Binding metadata** nếu dùng sender-constrained token theo mTLS/DPoP.

### Không cần lưu mọi thứ trong token record

Thông tin `client_disabled` có thể ở client registry, còn `consent_revoked` có thể ở grant store. AS phải xác định rõ:

1. Những nguồn nào có thẩm quyền đối với từng loại trạng thái?
2. Tại thời điểm introspection, có cần tham vấn các nguồn đó không?
3. Nếu một nguồn không truy cập được, có còn đủ căn cứ trả `active:true` không?
4. Mức nhất quán nào được bảo đảm khi nhiều trạng thái thay đổi cùng lúc?

**Nguồn sự thật gồm dữ liệu và thuật toán quyết định**, không chỉ vị trí của một hàng database.

## 6. Mô hình trạng thái và các chuyển tiếp quan trọng

```mermaid
stateDiagram-v2
    [*] --> Requested: Client xin token
    Requested --> Denied: Grant/client/policy không hợp lệ
    Requested --> Active: AS xác minh và cấp thành công
    Active --> Expired: Đến expires_at
    Active --> Revoked: Thu hồi sớm
    Active --> InactiveByPolicy: Grant/client/subject policy không còn cho phép
    Denied --> [*]
    Expired --> [*]
    Revoked --> [*]
    InactiveByPolicy --> [*]
```

Sơ đồ mô tả **trạng thái logic**, không bắt buộc phải có tất cả giá trị đó trong một cột database. `Expired` có thể được tính từ đồng hồ thay vì ghi cập nhật định kỳ; `InactiveByPolicy` có thể do dữ liệu từ grant store hoặc policy engine.

### Ba bất biến bảo mật cần duy trì

**Bất biến 1 — Không active trước khi phát hành hợp lệ.** Chuỗi token không được xem là hợp lệ nếu AS chưa hoàn tất quyết định cấp quyền và trạng thái mà cơ chế introspection cần.

**Bất biến 2 — Không active sau thời hạn hoặc quyết định thu hồi có hiệu lực theo hợp đồng.** Token hết hạn không được “hồi sinh” chỉ vì DB chưa cleanup. Thu hồi phải được xem là chuyển tiếp không thể đảo ngược đối với **cùng định danh access token**.

**Bất biến 3 — Không dùng dữ liệu cũ vô hạn.** Cache, replica hoặc một instance AS không được giữ kết quả active vô thời hạn nếu nguồn có thẩm quyền đã thay đổi.

Khi cần cấp quyền lại, AS nên **phát hành token mới theo grant hợp lệ**. Không nên tái kích hoạt cùng token đã revoke chỉ bằng cách sửa `revoked_at` về null.

## 7. Từ phát hành đến có thể introspect: consistency đọc-sau-ghi

Một trong những lỗi vận hành đầu tiên xuất hiện ở thời điểm **token vừa được phát hành**.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as AS Token Endpoint
    participant DB as Token Store có thẩm quyền
    participant R as Replica đọc
    participant RS as Resource Server
    participant I as AS Introspection API

    C->>AS: POST /oauth2/token
    AS->>AS: Xác thực grant, client, scope/audience
    AS->>DB: Ghi token + metadata
    DB-->>AS: Commit thành công
    AS-->>C: opaque access token
    DB-->>R: Đồng bộ bất đồng bộ (có thể trễ)
    C->>RS: API request + token vừa nhận
    RS->>I: Introspect token
    I->>R: Đọc từ replica
    alt Replica chưa có bản ghi
        R-->>I: Không tìm thấy
        I-->>RS: active=false (kết quả sai so với trạng thái mới)
    else Replica đã đồng bộ
        R-->>I: Bản ghi và metadata
        I-->>RS: active=true theo điều kiện
    end
```

**Nguyên nhân:** token store đã commit ở writer nhưng replica phục vụ introspection chưa thấy dữ liệu. RS có thể nhận `active:false` ngay khi token vừa được AS cấp.

### Cách xử lý

- Dùng **read-after-write consistency** hoặc nguồn đọc bảo đảm thấy token đã được phát hành trước khi trả token response.
- Định tuyến introspection tới nguồn đọc đủ nhất quán trong cửa sổ token mới.
- Có cơ chế commit/replication acknowledgment hoặc thiết kế state replication đáp ứng yêu cầu phát hành–xác minh.
- Đo thời gian từ **token issuance commit → introspection đọc thấy active**, theo vùng và instance.
- Tránh cache `active:false` quá lâu khi mô hình có replica lag; negative cache có thể kéo dài lỗi token mới.

**Không giải quyết bằng cách yêu cầu RS chấp nhận mọi token mới có cú pháp hợp lệ.** Nếu AS trả inactive, RS không có bằng chứng để cấp quyền. Sửa consistency ở phía trạng thái/xác minh, không bỏ qua validation.

### Lỗi sau commit nhưng trước khi client nhận response

AS có thể commit bản ghi token rồi mất kết nối trước khi gửi thành công token response. Khi đó có thể tồn tại token mà client chưa nhận. Cần TTL/cleanup và xử lý retry theo từng grant; **không mặc định retry sẽ trả lại token cũ**. Với authorization code đã được dùng một lần, retry có thể cần một authorization flow mới.

## 8. Introspection là giao diện đọc trạng thái có thẩm quyền

**RFC 7662** định nghĩa **OAuth 2.0 Token Introspection** để một protected resource/RS hỏi AS về token.

Request minh họa:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-token-value&token_type_hint=access_token
```

Ở đây:

- `token` là chuỗi opaque RS nhận từ client.
- `token_type_hint` là gợi ý tùy chọn, không phải bằng chứng token active.
- RS phải xác thực với introspection endpoint như AS yêu cầu; header Basic ở request này là **credential của RS với AS**, khác bearer token gửi đến RS.
- RS chỉ gọi **AS/endpoint tin cậy đã cấu hình** qua TLS; không lấy URL introspection từ client để tránh rò rỉ token và SSRF.

### Khi AS xác nhận token hoạt động

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "inventory-worker-prod",
  "scope": "reports:read",
  "aud": ["reports-api"],
  "token_type": "Bearer",
  "iat": 1893456000,
  "exp": 1893456900
}
```

**`active` là trường bắt buộc của RFC 7662**; `iss`, `client_id`, `scope`, `aud`, `iat`, `exp` và các metadata khác đều phụ thuộc hợp đồng AS/RS. Hai timestamp minh họa cách nhau 900 giây.

Response không phải một **bản ghi DB được phép dùng để bỏ qua chính sách RS**. RS còn phải kiểm tra:

1. Kết quả đến từ **AS tin cậy**, trong ngữ cảnh issuer đã cho phép.
2. `active=true` và metadata đáp ứng điều kiện thời gian nếu AS/RS quy định.
3. `aud` là Reports API, không phải Billing API.
4. `scope` chứa chính xác `reports:read` cho endpoint được gọi.
5. Client/principal được phép đọc báo cáo hoặc tenant được yêu cầu.
6. Sender constraint nếu token được ràng buộc mTLS/DPoP theo profile áp dụng.

### Khi token không hoạt động

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

HTTP `200` nghĩa là **yêu cầu introspection thành công**, nhưng token **inactive**. AS thường không trả thêm metadata token khi inactive để tránh trở thành công cụ dò tìm thông tin.

**`active:false` khác hoàn toàn lỗi xác minh.** Nếu kho dữ liệu không truy cập được, AS timeout, JSON sai hoặc RS authentication thất bại, không nên biến tình trạng **không biết trạng thái** thành `active:true`.

## 9. Sự thật hiện tại và bản chụp trong cache không giống nhau

RS thường không hỏi AS ở mọi request vì độ trễ và tải. Nó có thể **cache kết quả introspection**, nhưng cần hiểu cache chỉ là **bản sao có thời hạn**.

| Loại dữ liệu | Có thẩm quyền quyết định gốc? | Khi thay đổi |
| --- | --- | --- |
| AS token/grant/policy state | Có, theo hợp đồng AS | Được cập nhật bằng các thao tác phát hành, thu hồi và chính sách |
| AS read replica | Có thể là bản sao phục vụ truy vấn | Cập nhật theo cơ chế replication, có thể lag |
| AS in-process cache | Không phải quyết định gốc | Chỉ phản ánh dữ liệu ở lần đọc trước |
| RS introspection cache | Không | Phản ánh response tại thời điểm xác minh |
| Log/audit pipeline | Không | Dùng để điều tra, không thay thế trạng thái token trực tiếp |
| Client `expires_in` cache | Không | Giúp client biết khi nào cần xin token mới |

### 9.1. Cache hit không phải xác minh mới

Giả sử RS introspect lúc 10:00:00 được `active:true`, lưu cache TTL 20 giây. Lúc 10:00:03, AS thu hồi token. Một request lúc 10:00:05 **có thể** vẫn được RS chấp nhận theo cache cũ nếu chưa có invalidation.

Đây là **cửa sổ chấp nhận trạng thái cũ**, không phải AS “không thu hồi được”. Thiết kế phải xác định giới hạn chấp nhận rủi ro đó.

### 9.2. TTL cần bị giới hạn bởi thời hạn token

Một công thức minh họa khi AS cung cấp `exp`:

```text
remaining_seconds = exp - trusted_now_seconds - safety_margin_seconds
effective_cache_ttl = max(0, min(configured_ttl, remaining_seconds))
```

Nếu TTL chính sách 30 giây nhưng token chỉ còn 8 giây, cache không được giữ `active:true` trong 30 giây.

Nếu phản hồi không có `exp`, RS cần TTL chặt dựa trên hợp đồng AS; **không suy ra token không có hạn dùng**. Cache key phải ràng buộc với issuer, RS/audience và ngữ cảnh chính sách khi thích hợp.

### 9.3. Khóa cache tránh lộ token và nhầm issuer

```text
cache_key =
  trusted_issuer_id + ":" +
  resource_server_id + ":" +
  policy_version + ":" +
  hex(HMAC_SHA256(cache_secret, raw_access_token))
```

HMAC chỉ là **một thiết kế minh họa**, không phải yêu cầu của RFC. Nó giúp tránh đặt raw bearer token vào tên key có thể xuất hiện trong Redis monitoring hoặc log. Cần bảo vệ khóa `cache_secret`, đồng bộ/rotation phù hợp và cache metadata với quyền truy cập tối thiểu.

Không dùng cache kết quả AS A để xác nhận token cho AS B, không dùng `active:true` của Orders API như bằng chứng đủ cho Billing API.

### 9.4. Cache `active:false` cần thận trọng

Negative caching có thể giảm tải khi bị gửi nhiều token rác, nhưng token mới phát hành có thể bị AS replica trả inactive tạm thời do lag. Cache âm tính quá lâu sẽ khiến lỗi tạm thời trở thành lỗi kéo dài.

**Không cache timeout/HTTP 5xx/response sai cấu trúc thành kết quả active hoặc inactive hợp lệ.** Lỗi hạ tầng và kết luận trạng thái token phải được phân loại riêng.

## 10. Thu hồi token: cập nhật nguồn sự thật và thời điểm RS nhận biết

Theo **RFC 7009**, client được phép có thể gửi request tới revocation endpoint để yêu cầu AS vô hiệu hóa token; AS cũng có thể thu hồi token qua giao diện quản trị, incident response hoặc chính sách của mình.

Ví dụ yêu cầu thu hồi:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded

token=<form-encoded-token>&token_type_hint=access_token
```

Request thật phải **form-encode token đúng quy tắc**; ví dụ trên dùng placeholder. Quyền thu hồi, credential và tác động trên các token liên quan phụ thuộc policy của AS.

### Thứ tự xử lý

```mermaid
sequenceDiagram
    autonumber
    participant Admin as Client/Admin
    participant AS as Authorization Server
    participant DB as Authoritative State
    participant Rep as Replica
    participant RS as Resource Server

    Admin->>AS: Revocation request / policy event
    AS->>DB: Đánh dấu token revoked, commit
    DB-->>AS: Ghi thành công
    AS-->>Admin: Xác nhận theo hợp đồng API
    DB-->>Rep: Replicate thay đổi (có độ trễ)
    opt Có cơ chế invalidation
        AS-->>RS: Sự kiện xóa introspection cache
    end
    RS->>AS: Introspect sau cache miss/expiry
    AS->>Rep: Đọc trạng thái token
    Rep-->>AS: Trạng thái đã/ chưa cập nhật
    AS-->>RS: active theo trạng thái nhìn thấy
```

Nếu AS trả `active:true` từ replica **chưa nhận bản ghi thu hồi**, hiệu lực thu hồi bị trễ **ngay cả khi RS không cache**. Nếu RS còn cache, cửa sổ trễ có thể kéo dài hơn.

### Giới hạn hiệu lực thu hồi

Độ trễ thực tế phụ thuộc:

- Thời điểm giao dịch thu hồi được commit.
- Độ trễ replication và consistency của các read path phục vụ introspection.
- TTL của cache tại AS và RS.
- Độ trễ/hệ quả mất sự kiện invalidation.
- Thời điểm một request mới thực sự được xử lý.

Vì vậy, **đừng chỉ nhìn TTL cache tại RS để khẳng định thu hồi hoàn toàn có hiệu lực trong đúng N giây**. Cần đo độ trễ **từ ghi thu hồi đến lần cuối RS còn chấp nhận token** dưới tải thực tế và ở các vùng triển khai.

### Xóa bản ghi có đủ để thu hồi?

Xóa token record có thể khiến tra cứu không thấy token và trả inactive. Tuy nhiên, ở hệ thống có replica/cache, bản ghi cũ có thể vẫn xuất hiện sau khi bị xóa tại primary. Một **tombstone** hoặc dấu `revoked_at` được giữ đủ lâu có thể giúp tránh trạng thái “hồi sinh” do replication hay đồng bộ lại bản ghi cũ.

Cách triển khai cụ thể phụ thuộc storage engine. Mục tiêu là: **sau khi token đã bị thu hồi, mọi nguồn đọc có thẩm quyền phải hội tụ về trạng thái inactive; không có tiến trình phục hồi nào âm thầm đưa token cũ trở lại active**.

## 11. Thu hồi theo grant, client và người dùng không đồng nghĩa

Một access token có thể liên kết với grant, refresh token, client và chủ thể. Những sự kiện sau không nhất thiết có cùng tác động:

| Sự kiện | Tác động thường mong muốn | Điều phải định nghĩa rõ |
| --- | --- | --- |
| Thu hồi **access token** T | T không còn active | Invalidation và TTL cache của T |
| Thu hồi **refresh token** R | R không còn xin được token mới | Có thu hồi các access token đã cấp không? |
| Thu hồi **consent/grant** | Ngăn quyền ủy quyền tiếp tục | Có làm các token còn hạn inactive không, và khi nào? |
| Vô hiệu **client credential** | Ngăn client xác thực để xin token mới | Access token cũ có bị thu hồi riêng không? |
| Khóa **user account** | Hạn chế truy cập theo chính sách định danh | AS có introspect lại trạng thái user không? |
| Sửa **scope/role nghiệp vụ** | Điều chỉnh quyền đang áp dụng | AS có đổi active/metadata hay RS tự kiểm tra policy mới? |
| Rút một **issuer** khỏi allowlist RS | Không chấp nhận token thuộc issuer đó | Xóa hoặc vô hiệu mọi cache từng tin issuer này |

**Không suy rằng đổi client secret, đăng xuất hoặc thu hồi refresh token tự động khiến mọi access token còn hạn bị vô hiệu.** Đây phải là hành vi được hợp đồng AS hỗ trợ và được thử nghiệm.

Ví dụ, một RS vẫn phải kiểm tra quyền người dùng trên báo cáo trong dữ liệu hiện tại, dù opaque token vẫn active. Thay đổi quyền trên tài nguyên **không nhất thiết** làm AS trả inactive; RS có thể tự từ chối bằng object-level policy.

## 12. Nhiều vùng và nhiều replica: chọn tính nhất quán theo rủi ro

Trong một vùng, AS có thể đọc từ primary hoặc replica. Trong kiến trúc đa vùng, dữ liệu có thể lan truyền với độ trễ lớn hơn.

### Ba mô hình tham khảo

| Mô hình | Ưu điểm | Rủi ro bảo mật/vận hành |
| --- | --- | --- |
| **Đọc từ primary/quorum có tính nhất quán mạnh** | Giảm trạng thái cũ sau cấp/revoke | Độ trễ mạng, phụ thuộc vùng, chi phí và giảm availability khi partition |
| **Đọc replica bất đồng bộ** | Latency thấp, mở rộng tốt | Token mới bị false inactive; token đã revoke bị false active |
| **Read-through cache có TTL + invalidation** | Giảm tải store | Cửa sổ trạng thái cũ; sự kiện invalidation mất/trễ |

Không có một chiến lược duy nhất phù hợp mọi hệ thống. API giao dịch tài chính hoặc quyền quản trị nhạy cảm có thể cần mức nhất quán khác với API chỉ đọc thống kê ít nhạy cảm.

**Điều cần ghi thành hợp đồng:** khi một quyết định thu hồi đã được AS xác nhận thành công, những read path nào được phép tiếp tục thấy bản ghi cũ và trong bao lâu?

### Đừng nhầm availability với quyền truy cập

Khi liên kết tới source of truth bị partition, một replica còn sống có thể trả trạng thái cũ. Nếu chính sách yêu cầu chặn ngay token bị thu hồi, RS/AS không thể đồng thời **bảo đảm quyền truy cập liên tục bằng dữ liệu cũ** và **bảo đảm thu hồi tức thời** trong mọi kịch bản partition.

Thiết kế phải chọn yêu cầu ưu tiên, giới hạn cache và hành vi từ chối phù hợp, thay vì ngầm tuyên bố vừa không bao giờ gián đoạn, vừa không bao giờ có trạng thái cũ.

### Version và fencing

Một cách thiết kế có thể dùng phiên bản trạng thái tăng đơn điệu:

```text
token_lookup_id = ...
state_version = 7
revoked_at = 2030-01-01T09:05:00Z
```

Khi nhận sự kiện thay đổi, thành phần cập nhật cache/replica có thể từ chối ghi đè `state_version=7` bằng `state_version=6`. Cơ chế này hữu ích để chống đồng bộ ngược trạng thái **nếu được triển khai đúng từ nguồn có thẩm quyền**.

Tuy nhiên, **có version không tự bảo đảm consistency mạnh**: replica chưa thấy bản ghi version mới vẫn có thể trả dữ liệu cũ. Cần kết hợp read policy, tombstone, message ordering, invalidation và quan sát thực tế.

## 13. Ví dụ transaction an toàn cho thu hồi

Một nguyên tắc là làm cho chuyển tiếp **active → revoked** của cùng token trở thành **đơn điệu**.

Ví dụ SQL minh họa:

```sql
UPDATE access_tokens
SET revoked_at = COALESCE(revoked_at, CURRENT_TIMESTAMP),
    state_version = state_version + CASE
        WHEN revoked_at IS NULL THEN 1 ELSE 0
    END
WHERE token_lookup_id = :lookup_id
RETURNING revoked_at, state_version;
```

Ý nghĩa:

- Nếu token chưa bị thu hồi, ghi thời điểm và tăng phiên bản.
- Nếu token đã bị thu hồi, không chuyển nó trở lại active.
- Nếu không có bản ghi, không nên tiết lộ cho caller không có quyền liệu token đó tồn tại hay không. RFC 7009 cũng có quy tắc phản hồi bảo vệ thông tin cho token không hợp lệ.

Đây là **ví dụ ý tưởng**, không phải thủ tục chuẩn của RFC hay câu SQL phù hợp mọi dialect/transaction isolation. Trong ứng dụng thật cần bảo vệ khóa `token_lookup_id`, xác thực caller có quyền thu hồi và xác định tác động tới grant/refresh token.

### Cleanup không làm thay đổi hiệu lực

Một job dọn token hết hạn có thể xóa hoặc lưu trữ các bản ghi cũ để tiết kiệm dung lượng. Token đã `expires_at` **vẫn phải inactive ngay cả trước khi cleanup chạy**. Đừng dùng việc bản ghi tồn tại trong DB làm điều kiện `active=true`.

Khi dọn tombstone/revoked record, cần cân nhắc replication lag, replay và thời gian token có thể còn xuất hiện trong các cache. Xóa quá sớm có thể gây nhập nhằng trong hệ thống đồng bộ không an toàn.

## 14. Khi source of truth gặp lỗi: “không biết” không phải “active”

Một hệ thống có thể quan sát ba loại kết quả:

1. **Xác minh thành công — active:** AS xác nhận token còn hoạt động và cung cấp metadata theo hợp đồng.
2. **Xác minh thành công — inactive:** AS xác nhận token không hoạt động, ví dụ đã hết hạn hoặc revoke.
3. **Không thể xác minh:** AS/store lỗi, timeout, credential introspection của RS sai hoặc response không hợp lệ.

Không được gộp kết quả **3** vào kết quả **1**.

| Sự cố | Nguồn sự thật có đủ để quyết định không? | Hành vi an toàn |
| --- | --- | --- |
| Token không có trong authoritative store | Có thể kết luận inactive nếu truy vấn đáng tin và nhất quán phù hợp | `active:false` |
| Token hết hạn theo đồng hồ tin cậy | Có | Inactive, không chờ cleanup |
| Token đã revoke và trạng thái được đọc nhất quán | Có | Inactive |
| DB timeout khi tra token | Không | Không trả `active:true` |
| AS không liên hệ được grant/policy store bắt buộc | Không | Không cấp quyền; trả lỗi phù hợp |
| Read replica được biết đang quá trễ so với yêu cầu an toàn | Không đủ bảo đảm | Đọc nguồn khác hoặc từ chối xác minh |
| Response introspection HTTP 200 + `active:false` | Có kết luận âm tính | RS từ chối |
| Response introspection HTTP 5xx/timeout | Không có kết luận mới | RS dùng cache còn hiệu lực theo policy hoặc trả lỗi tạm thời |

### RS nên xử lý ra sao?

```text
verification = introspect_or_valid_cache(token)

if verification == VERIFIED_INACTIVE:
    return HTTP_401_INVALID_TOKEN

if verification == UNAVAILABLE_OR_MALFORMED:
    return HTTP_503_TEMPORARILY_UNAVAILABLE
    # Không chuyển thành active=true

if verification == VERIFIED_ACTIVE:
    require_trusted_issuer_and_audience()
    require_required_scopes()
    require_resource_and_tenant_authorization()
    return handle_business_request()
```

Đây là pseudocode khái niệm. Chi tiết mã lỗi còn tùy API contract; theo **RFC 6750**, RS thường dùng `401` cho bearer token không hợp lệ, `403` khi thiếu scope và challenge `WWW-Authenticate: Bearer` phù hợp.

**Fail closed** là mặc định khi không có bằng chứng hợp lệ. Dùng cache đã hết TTL trong outage có thể tăng availability nhưng làm thay đổi ranh giới rủi ro; chỉ nên làm khi có **ngoại lệ được thiết kế, phê duyệt và giới hạn rõ** chứ không phải một fallback tự động.

## 15. Kết hợp source of truth với principal, scope và audience

Trạng thái active mới chỉ là bước đầu. AS có thể cung cấp metadata:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "inventory-worker-prod",
  "scope": "reports:read",
  "aud": ["reports-api"],
  "exp": 1893456900
}
```

RS cần kiểm tra:

- Issuer/AS đã được tin cậy; không gửi opaque token đi introspect tới URL do client tùy ý chỉ định.
- Audience có chứa Reports API hoặc đáp ứng hợp đồng tài nguyên.
- Scope có quyền `reports:read` theo so khớp token riêng biệt; không dùng substring.
- Workload `inventory-worker-prod` có quyền đọc đúng tenant/báo cáo, không mặc định máy gọi máy là một người dùng.
- Token còn trong giới hạn thời gian, không bị revoke theo bằng chứng mới/caching policy.
- Nếu sender-constrained token được áp dụng, RS còn phải kiểm tra mTLS/DPoP proof theo profile liên quan.

Dù AS là nguồn sự thật cho trạng thái token, **RS vẫn là nguồn quyết định cuối cho quyền trên đối tượng API**. Không nhập nhằng “access token còn sống” với “được thực hiện mọi hành động”.

## 16. Token state với opaque token khác JWT ở đâu?

| Góc nhìn | Opaque access token + introspection | JWT access token tự chứa |
| --- | --- | --- |
| RS xem trạng thái từ đâu? | AS/introspection hoặc cache có TTL | Chữ ký và claims của JWT, có thể kèm kiểm tra trạng thái |
| Thay đổi trạng thái phía AS | Có thể được phản ánh ở lần introspection mới | Claims đã ký không đổi; có thể cần denylist/trạng thái ngoài |
| Cần token store cho xác minh? | Thường có state/lookup ở AS, tùy thiết kế opaque | Không bắt buộc với xác minh chữ ký đơn thuần |
| Thu hồi trước hạn | AS có thể đánh dấu inactive, nhưng cache/replica vẫn có trễ | Có thể dùng denylist, TTL ngắn hoặc tra cứu bổ sung |
| Lỗi AS lúc RS xác minh | Có thể ảnh hưởng khi cache miss | RS thường vẫn xác minh chữ ký nếu có khóa/cấu hình còn tin cậy |
| Scope và audience | AS trả metadata; RS kiểm tra | RS đọc claims đã được kiểm chứng; vẫn phải kiểm tra |
| Quyền trên tài nguyên | RS/policy engine xác định | RS/policy engine xác định |

**JWT không mặc định “stateless toàn bộ hệ thống”**, còn opaque cũng **không tự bảo đảm thu hồi ngay lập tức**. Hai mô hình khác nhau về nơi RS lấy bằng chứng, phụ thuộc mạng và phương án đồng bộ trạng thái.

Với JWT, RS phải xác minh chữ ký, thuật toán, issuer, audience, `exp` và các điều kiện profile theo RFC 9068 khi áp dụng. Với opaque token, RS không tự decode chuỗi để tin claims: nó dùng introspection theo RFC 7662.

## 17. Tình huống thực tế: token vừa cấp, rồi bị thu hồi ở hệ thống nhiều vùng

**Bối cảnh:** Inventory Worker xin opaque access token để đọc Reports API. AS có writer ở vùng A, một replica ở vùng B, và Reports API ở cả hai vùng. TTL token là 15 phút; RS cache introspection tối đa 15 giây.

### Diễn biến

1. **09:00:00:** AS vùng A kiểm tra client credentials, scope `reports:read`, audience `reports-api`, tạo token `T` bằng CSPRNG và commit metadata vào nguồn có thẩm quyền.
2. **09:00:01:** Client nhận `T` rồi gọi Reports API vùng B. Nếu introspection ở vùng B đọc replica chưa đồng bộ, nó có thể trả `active:false` dù token đã được phát hành.
3. **Khắc phục:** Hệ thống thiết kế read-after-write/routing phù hợp để token vừa phát hành có thể xác minh theo hợp đồng; không bỏ qua validation ở RS.
4. **09:03:00:** Khi replica đã đồng bộ, RS introspect được `active:true`, `aud=reports-api`, `scope=reports:read` và cache 15 giây.
5. **09:03:03:** Quản trị viên phát hiện token bị lộ và yêu cầu revoke. AS ghi `revoked_at` ở nguồn có thẩm quyền.
6. **09:03:05:** RS vùng B có thể vẫn giữ cache `active:true` và chấp nhận request nếu không có invalidation; nếu cache hết nhưng replica chưa đồng bộ revoke, AS cũng có thể trả trạng thái cũ.
7. **Sau khi trạng thái và cache hội tụ:** introspection trả `active:false`, RS từ chối token. Hệ thống đo khoảng thời gian từ revoke commit đến lần cuối token được chấp nhận.
8. **Khi AS vùng B outage:** RS dùng cache còn hạn theo policy hoặc trả lỗi tạm thời; không tự coi token active vì không truy cập được authoritative state.

### Bốn quyết định cần ghi nhận

| Câu hỏi kiến trúc | Lựa chọn cần được tài liệu hóa |
| --- | --- |
| Khi nào AS trả token thành công? | Sau thời điểm bản ghi có thể được xác minh theo consistency contract |
| Introspection đọc trạng thái từ đâu? | Primary/quorum/replica có giới hạn lag xác định |
| Thu hồi có hiệu lực tại RS trong bao lâu? | Giới hạn từ DB replication + AS cache + RS TTL/invalidation được đo |
| AS mất kết nối thì sao? | Dùng cache còn hạn hoặc fail closed, không có fallback active vô điều kiện |

Bài học là **nguồn sự thật chỉ có ý nghĩa khi mọi đường đọc và cache tôn trọng nó trong giới hạn nhất quán đã công bố**.

## 18. Giám sát, audit và kiểm thử nguồn sự thật

### 18.1. Chỉ số vận hành nên theo dõi

- Số token phát hành thành công, lỗi ghi và trạng thái token không thể tìm thấy ngay sau cấp.
- **Read-after-write visibility lag:** thời gian từ token commit đến khi từng introspection path thấy active.
- **Revocation propagation lag:** thời gian từ revoke commit đến khi mỗi AS/replica thấy inactive.
- **End-to-end revoke enforcement lag:** thời gian từ revoke đến lần cuối RS còn chấp nhận token.
- Cache hit/miss, TTL thực tế, số entry bị invalidation và tỷ lệ negative cache.
- Tỷ lệ introspection `active:true`, `active:false`, HTTP 5xx, timeout và lỗi protocol.
- p50/p95/p99 latency của token endpoint, introspection endpoint và API request.
- Replica lag, replication errors, quorum/primary failover, version conflicts.
- Số lần RS từ chối vì scope, audience, tenant/object policy; không gộp với lỗi inactive.

**Không ghi raw bearer token, refresh token, client secret hay toàn bộ introspection response vào log.** Dùng request ID, trace ID và fingerprint/HMAC một chiều phù hợp để tương quan, với giới hạn quyền truy cập và retention.

### 18.2. Ma trận kiểm thử

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Token mới cấp và commit thành công | RS/AS xác minh được theo read-after-write contract |
| Token chưa hề được AS cấp | Introspection `active:false` |
| Token hết hạn, record chưa cleanup | Introspection inactive |
| Token có `not_before` tương lai | Chưa được chấp nhận trước thời điểm cho phép |
| Token được revoke tại primary, replica trễ | Hành vi nằm trong giới hạn consistency/propagation đã thiết kế |
| Token revoke rồi replica phát lại bản ghi cũ | Không hồi sinh token qua replication/recovery |
| Token bị revoke nhưng RS còn cache active | Cửa sổ trễ nằm trong TTL/invalidation policy |
| Grant bị thu hồi | Token liên quan được xử lý đúng chính sách cascade |
| Refresh token bị revoke, access token còn hạn | Không tự suy luật cascade không có trong contract |
| Client bị vô hiệu | Token cũ active/inactive đúng chính sách đã công bố |
| AS không đọc được token store | Không trả `active:true` dựa trên đoán |
| Introspection trả HTTP 200 + `active:false` | RS từ chối token |
| Introspection timeout, không có cache còn hạn | RS fail closed |
| Introspection trả `active:"true"` dạng string | RS từ chối response sai kiểu |
| Token active nhưng audience Billing API | Reports API từ chối |
| Token active, scope thiếu `reports:read` | RS từ chối vì thiếu quyền |
| Token active, scope đúng nhưng sai tenant | RS từ chối theo resource policy |
| Cùng token gửi vào AS khác issuer | Không tự tin câu trả lời từ nguồn không cho phép |
| Cache key chứa raw token | Vi phạm yêu cầu bảo vệ credential |
| Client Credentials Grant không có `sub` user | RS dùng service principal theo hợp đồng |
| RS nhận revocation event nhưng thứ tự sự kiện bị đảo | Không ghi đè trạng thái mới bằng trạng thái cũ |

### 18.3. Kiểm thử kiến trúc bằng mô phỏng lỗi

Một bài kiểm thử thực tế:

1. Phát hành một token thử nghiệm trong môi trường không chứa dữ liệu nhạy cảm.
2. Gửi token liên tục qua các RS instance để đo thời điểm các đường introspection đều trả active.
3. Thu hồi token và ghi lại thời điểm commit có thẩm quyền.
4. Tiếp tục gọi API có kiểm soát, ghi timestamp lần cuối còn được cho phép.
5. Lặp lại khi có replica lag, mạng chập chờn, mất sự kiện cache invalidation và AS failover.
6. Đối chiếu kết quả với **giới hạn trễ thu hồi và fail-closed** đã thiết kế.

Bài kiểm thử cần giới hạn tần suất để không làm quá tải hạ tầng, và không lưu raw token vào log hoặc file báo cáo.

## 19. Checklist thiết kế source of truth

- [ ] AS có một định nghĩa **trạng thái token có thẩm quyền**, gồm dữ liệu và quy tắc áp dụng.
- [ ] Token store/grant store/client state có chủ sở hữu rõ và đường đọc nhất quán với quyết định cần đưa ra.
- [ ] Token mới chỉ được trả khi trạng thái đủ điều kiện xác minh; đã kiểm thử read-after-write.
- [ ] Expiry và not-before được tính đúng; cleanup không quyết định việc token đã hết hạn hay chưa.
- [ ] Thu hồi của cùng token là chuyển tiếp đơn điệu, tránh token bị “hồi sinh” do replay/replica.
- [ ] Có quy tắc rõ về tác động của thu hồi refresh token, consent, client và user tới access token cũ.
- [ ] Endpoint introspection qua TLS, xác thực RS, response `active` đúng kiểu và chỉ tiết lộ metadata cho caller được phép.
- [ ] RS kiểm tra issuer, audience, scope và quyền object/tenant, không chỉ `active=true`.
- [ ] Cache introspection có namespace theo issuer/RS/policy, TTL chặn bởi hạn token khi biết `exp`.
- [ ] Có chính sách negative cache, event invalidation và đo cửa sổ stale state.
- [ ] Không có code path biến timeout/HTTP 5xx/DB outage thành `active=true`.
- [ ] Đo độ trễ phát hành tới xác minh và độ trễ thu hồi tới enforcement qua mọi vùng.
- [ ] Audit/monitoring không để lộ raw token hoặc client secret.
- [ ] Có kiểm thử nhiều vùng, đảo thứ tự sự kiện, replica lag và failover.

## 20. Câu hỏi củng cố

1. Vì sao một cột `revoked=false` không thể tự chứng minh access token còn active?
2. Sự khác biệt giữa **nguồn sự thật trạng thái token** và **cache phản hồi introspection tại RS** là gì?
3. Vì sao token vừa cấp có thể bị RS nhận `active:false` trong kiến trúc có replica?
4. AS phải xử lý ra sao khi không đọc được grant store bắt buộc để quyết định token còn hiệu lực?
5. Có thể đánh giá token đã hết hạn trước khi job cleanup xóa record không? Vì sao?
6. Vì sao thu hồi refresh token không luôn đồng nghĩa mọi access token đã cấp lập tức inactive?
7. Cache RS 20 giây và replica AS chậm lan truyền thu hồi ảnh hưởng thời gian enforcement thế nào?
8. Những trường thông tin nào phải được đưa vào cache key để tránh cross-issuer confusion?
9. Với Client Credentials Grant, vì sao không thể mặc định `sub` biểu thị user đang đăng nhập?
10. Trong API đa tenant, vì sao `active:true` cộng scope đúng chưa đủ để đọc mọi bản ghi?

### Ghi nhớ

**Nguồn sự thật về trạng thái của opaque access token** là tập **dữ liệu và chính sách có thẩm quyền ở Authorization Server** dùng để xác định token hoạt động hay không. Introspection theo **RFC 7662** đưa kết quả đó cho Resource Server; **cache, replica và log chỉ là các góc nhìn có thể cũ**, không phải sự thật bất biến.

Thiết kế an toàn cần đảm bảo **token mới có thể xác minh theo hợp đồng phát hành**, **token hết hạn/thu hồi không bị hồi sinh**, **giới hạn độ trễ thu hồi được đo**, và **không mở quyền khi thiếu bằng chứng xác minh**. Sau bước token validation, RS vẫn phải kiểm tra **issuer, audience, scope, thời hạn và quyền thực tế trên tài nguyên**.

### Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token, grant, AS và RS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): trạng thái `active` và metadata token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi access/refresh token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token tại Resource Server và mã lỗi.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn token theo audience/resource.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): thông tin AS và introspection endpoint.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): đối chiếu mô hình token tự chứa.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo mật và các ràng buộc OAuth.
