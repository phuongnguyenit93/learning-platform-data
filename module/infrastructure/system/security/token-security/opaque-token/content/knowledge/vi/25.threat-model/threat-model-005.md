# Introspection abuse: mô hình đe dọa và phòng vệ cho endpoint xác minh opaque token

**Token introspection** là cơ chế để một thành phần được ủy quyền — thông thường là **Resource Server (RS)** — hỏi **Authorization Server (AS)** về trạng thái và metadata của một access token. Theo **RFC 7662**, AS có thể trả thông tin như `active`, `scope`, `client_id`, `sub`, `aud`, `iss` và `exp` tùy token, ngữ cảnh và quyền của bên gọi. Với **opaque access token**, introspection đặc biệt quan trọng vì RS không thể tự đọc và tin metadata chỉ từ chuỗi token.

Chính điểm này khiến introspection endpoint trở thành một **mục tiêu tấn công hấp dẫn**. Nó có thể bị lạm dụng để **thăm dò token có tồn tại**, **thu thập danh tính/scope/audience**, **gây quá tải hệ thống xác thực**, **đánh cắp hoặc phát lại bearer credential**, hoặc dẫn tới **bypass phân quyền** nếu RS tin sai nguồn, cache nhầm ngữ cảnh hay coi lỗi AS là cho phép.

Bài **“Introspection abuse”** thuộc chương **Threat model** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Chúng ta phân tích luồng tin cậy và các mối đe dọa thực tế, thiết kế phòng vệ ở **AS, RS, gateway, cache, token store và hệ thống giám sát**, sau đó biến các mối đe dọa thành **invariant bảo mật, test case và playbook ứng phó**. Phạm vi gồm opaque token so với JWT, scope, audience, expiration, revocation, caching và khả năng chịu lỗi.

> **Nguyên tắc cốt lõi:** **Introspection endpoint là một API bảo mật nhạy cảm, không phải dịch vụ tra cứu token công khai.** Bên gọi phải được xác thực và được phép introspect **đúng token/ngữ cảnh**; phản hồi chỉ chứa metadata cần thiết. RS phải xác minh phản hồi đến từ AS tin cậy, kiểm tra `active`, issuer, audience, scope, thời hạn và quyền nghiệp vụ. **Không có kết luận hợp lệ thì không cấp quyền**, dù nguyên nhân là token inactive hay AS đang gặp sự cố.

## 1. Introspection thực hiện nhiệm vụ gì?

Một RS nhận request:

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_M8r2sZ...
Accept: application/json
```

Vì `opq_M8r2sZ...` là opaque token, RS thường không biết đáng tin cậy token có còn hiệu lực, thuộc client/subject nào hoặc được cấp cho resource nào. RS gọi AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-orders-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_M8r2sZ...&token_type_hint=access_token
```

AS có thể trả response thành công:

```json
{
  "active": true,
  "client_id": "orders-bff",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

Hoặc trả:

```json
{"active": false}
```

**`active:false` không nhất thiết nghĩa là “token đã hết hạn”.** Token có thể không tồn tại, đã bị thu hồi, chưa được phép sử dụng hoặc không được công bố cho caller theo chính sách của AS. AS có thể chủ động không tiết lộ nguyên nhân nhằm giảm khả năng thăm dò.

### Introspection không làm thay việc gì?

- Không thay **OAuth client authentication** tại token endpoint.
- Không tự quyết định **quyền trên bản ghi đơn hàng**.
- Không tự tạo **sender constraint** cho một bearer token thuần.
- Không khiến một token **dành cho API khác** hợp lệ tại Orders API.
- Không tự thông báo revocation tức thời tới mọi RS đang cache `active:true`.
- Không cho phép RS tin mọi metadata chỉ vì AS trả HTTP 200: phải đọc và xác minh **nội dung, kiểu dữ liệu, trust context**.

## 2. Phân biệt các actor và tài sản cần bảo vệ

| Actor | Vai trò hợp lệ | Khả năng lạm dụng cần xét |
|---|---|---|
| **OAuth client/BFF** | Nhận access token, gọi RS | Làm lộ token qua log, bị chiếm quyền, phát token sai audience |
| **Resource Server** | Xác minh token và kiểm soát API | Credential introspection bị lộ, hỏi token không thuộc quyền, cache sai |
| **Authorization Server** | Phát hành/quản lý token, introspect | Trả metadata quá mức, lỗi xác thực caller, thiếu rate limit |
| **API gateway/ingress** | Giới hạn lưu lượng, TLS, routing | Header spoofing, log token, chuyển tiếp sai trust boundary |
| **Token database/cache** | Lưu fingerprint, state, metadata | Token lookup nặng, replication lag, cache poisoning |
| **Admin/security operator** | Quản lý client/grant, xử lý sự cố | Quyền quá rộng, thao tác nhầm, audit thiếu |
| **Attacker Internet** | Không có quyền introspect | Quét endpoint, đo sự khác biệt response, gây tải |
| **Malicious/compromised RS** | Có thể có credential introspection hợp lệ | Truy vấn token của RS khác, đọc metadata PII |
| **Attacker giữ access token** | Có bearer token bị lộ | Thử phát lại tại RS khác, dùng introspection như token oracle |
| **Insider có quyền observability** | Xem logs/traces phục vụ vận hành | Lấy raw token hoặc metadata nhạy cảm |

### Tài sản quan trọng

**Bí mật và credential:** opaque access/refresh token gốc, client secret của RS introspection, private key/mTLS identity, token của AS-to-RS service account.

**Trạng thái có thẩm quyền:** `active`, expiry, revoked flag, grant state, client state, sender binding, tenant và token audience.

**Metadata nhạy cảm:** `sub`, `username`, `client_id`, `scope`, `aud`, `iss`, tenant, consent/grant và đôi khi địa chỉ email.

**Tài nguyên vận hành:** CPU, connection pool, DB read capacity, key-management service, AS rate budget, cache capacity, RS request latency.

Một threat model đúng phải bảo vệ **cả confidentiality, integrity, availability**. Chỉ chống đoán token mà không chống introspection DoS vẫn khiến API phụ thuộc AS bị tê liệt.

## 3. Xác định trust boundary trước khi liệt kê đe dọa

```mermaid
flowchart LR
    C["OAuth client / BFF"] -->|"Bearer opaque T"| R["Resource Server"]
    R -->|"Authenticated back-channel POST /introspect"| A["Authorization Server"]
    A -->|"Lookup T fingerprint"| D[("Token state store")]
    A -->|"Decision metadata"| R
    R -->|"Authorization / business ACL"| B[("Protected resource")]
    U["Untrusted caller"] -.->|"Scan token; fake headers; flood"| A
    U -.->|"Replayed bearer / spoofed issuer"| R
    L["Logs, trace, cache, replicas"] -.->|"Potential secondary exposure"| A
```

Các ranh giới cần nêu rõ:

1. **Client → RS:** Bearer token từ request là **dữ liệu chưa được xác minh**.
2. **RS → AS:** Một kết nối back-channel tới **endpoint AS được cấu hình trước**, có TLS và xác thực caller.
3. **AS → token store:** Tra cứu trạng thái có thẩm quyền; cache/replica có thể chậm hơn nguồn ghi.
4. **AS → RS:** Response introspection có quyền truy cập ngữ cảnh; không được chấp nhận như dữ liệu tùy ý từ Internet.
5. **RS → dữ liệu nghiệp vụ:** `active:true` chỉ là một đầu vào cho authorization; RS còn kiểm tra quyền tài nguyên.
6. **Logs, metrics, cache, tracing:** Có thể tạo **bản sao thứ cấp** của token và metadata bên ngoài hệ thống xác thực.

### Dữ liệu chưa đáng tin ở từng biên

| Biên | Dữ liệu chưa đáng tin | Điều kiện chuyển thành bằng chứng |
|---|---|---|
| HTTP request vào RS | Bearer string, `X-Client-Id`, `X-Issuer`, query token | RS xác minh bằng AS tin cậy/hợp đồng chính xác |
| Request vào introspection | `token`, `token_type_hint`, client-supplied identifiers | AS xác thực caller và policy theo token thực tế |
| Response introspection | JSON nhận qua mạng | Endpoint/TLS/caller config đáng tin + HTTP/schema/metadata hợp lệ |
| Cache | Metadata từng đúng ở thời điểm trước | Entry chưa quá TTL/`exp`, đúng issuer/RS/tenant/policy context |
| Request tới handler nghiệp vụ | Claims sau xác minh | Bổ sung audience/scope/tenant/ACL và policy tài nguyên |

Không cho phép client **tự chọn URL introspection** hoặc “issuer” không đáng tin rồi yêu cầu RS gọi URL đó; đây có thể dẫn đến **SSRF, gửi bearer token ra ngoài hoặc trust confusion**.

## 4. Threat model theo STRIDE

**STRIDE** là khung gợi ý nhận diện các loại đe dọa. Bảng sau ánh xạ trực tiếp vào introspection.

| STRIDE | Kịch bản cụ thể | Thiệt hại | Phòng vệ ưu tiên |
|---|---|---|---|
| **S — Spoofing** | Attacker mạo danh RS bằng credential bị lộ | Được gọi introspection và lấy metadata | Strong caller authentication, rotation, mTLS/PoP khi phù hợp |
| **S — Spoofing** | RS tin `X-Issuer`/AS URL do caller gửi | RS gọi AS giả, chấp nhận metadata giả | Issuer/endpoints cấu hình tin cậy, không user-controlled |
| **T — Tampering** | Cache entry `active:false` bị đổi thành `true` | Bypass token validation | Cache ACL, integrity, schema check, trust boundaries |
| **T — Tampering** | Proxy chỉnh `aud`/`scope` hoặc `cnf` khi forward | Token dùng ở RS sai | TLS, trusted ingress, enforce metadata từ AS |
| **R — Repudiation** | Một RS quét nhiều token nhưng log không có caller identity | Không điều tra được misuse | Audit có correlation, client auth identity, rate metric |
| **I — Information disclosure** | Token oracle cho biết token thật hoặc user/scope | Enumeration, PII/data mapping | AuthN/AuthZ, minimal response, uniform inactive |
| **I — Information disclosure** | Raw access token trong APM/log | Credential replay | Redact và giảm dữ liệu thu thập |
| **D — Denial of service** | Introspection flood, cache miss storm, DB scan | AS/RS timeout, phụ thuộc lỗi | Rate limit, quota, bounded lookup, capacity, backpressure |
| **E — Elevation of privilege** | RS chỉ xét `active:true`, bỏ `aud`/`scope` | Cross-resource access | Strict audience/scope/ACL |
| **E — Elevation of privilege** | Fail-open khi AS không khả dụng | API cấp quyền không cần xác minh | Fail closed, phân biệt unknown và invalid |
| **E — Elevation of privilege** | Bỏ kiểm tra mTLS/DPoP `cnf` | Bị phát lại token sender-constrained | Verify proof tại RS mỗi request |

Không phải mọi tình huống đều thuộc duy nhất một ô: **credential leak** có thể đồng thời gây spoofing và information disclosure; **cache poisoning** có thể gây tampering và elevation of privilege.

## 5. Những câu hỏi bắt buộc trong buổi threat-modeling

Một cuộc review hữu ích nên trả lời được:

- Endpoint introspection có thể truy cập từ Internet không? Bên gọi nào **được xác thực**?
- Một RS có được introspect **mọi token do AS phát**, hay chỉ token dành cho nó?
- Metadata nào AS trả cho RS-A khác RS-B? Có trường PII thừa không?
- Token **không tồn tại**, **revoked**, **expired** và **không thuộc quyền caller** được xử lý thế nào?
- Một client gửi một triệu token random có làm database hoặc Redis cạn tài nguyên không?
- Có thể nhận response `active:true` giả từ một AS URL do user kiểm soát không?
- Cache introspection key có chứa **issuer/RS identity/tenant/audience/policy version** khi cần không?
- `active:true` từ cache còn được dùng **sau `exp` hoặc sau revoke** trong thời gian bao lâu?
- AS gặp timeout thì RS có nhánh **allow** hay không?
- Ai xem được `Authorization` header, request body `token=...`, tracing và crash dump?
- Nếu token là mTLS/DPoP sender-constrained, RS có kiểm tra proof không?
- Cơ chế phát hiện abuse có phân biệt **token scanning** với lưu lượng cache miss hợp lệ?

Câu hỏi càng cụ thể càng dễ chuyển thành acceptance criteria. “Có security chưa?” không đủ để xác minh một hệ thống.

## 6. Abuse #1 — Endpoint introspection trở thành token oracle

Một **token oracle** cho phép bên không có quyền phân biệt “token có thể dùng” với “token không có giá trị”. Nếu endpoint công khai và trả `active:true` kèm danh tính, scope, thời hạn, attacker có thể thử các token thu được từ nơi khác để biết chúng có giá trị.

### Tình huống lỗi

Một triển khai cho phép request không có credential:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

token=opq_sample...
```

và trả:

```json
{
  "active": true,
  "sub": "user-123",
  "email": "user@example.com",
  "scope": "orders:read billing:read"
}
```

**Đây là thiết kế không an toàn** nếu caller không được xác thực/ủy quyền. Nó vừa tiết lộ trạng thái token vừa tiết lộ quan hệ client–user–scope.

### Phòng vệ

1. Bắt buộc **caller authentication** tại introspection endpoint theo RFC 7662; không mở anonymous introspection.
2. Phân quyền **caller được hỏi token nào**, theo RS/resource/audience/tenant và chính sách AS.
3. Giảm thông tin trả ra: với token inactive hoặc caller không nên biết token, trả **`{"active":false}`** theo policy thay vì metadata chi tiết.
4. Áp rate limit/quota trên **caller identity**, không chỉ IP.
5. Audit việc truy vấn bất thường mà không ghi raw token.
6. Không đưa introspection endpoint vào frontend như một API tiện ích “validate token” dùng chung.
7. Không coi một RS đã đăng nhập là được quyền introspect mọi grant của hệ thống.

**Thất bại phải kiểm thử:** một bên không có quyền introspect gửi token hợp lệ vẫn **không nhận metadata nhạy cảm**.

## 7. Abuse #2 — Mạo danh caller hoặc làm lộ introspection credentials

RFC 7662 yêu cầu introspection endpoint có cơ chế xác thực các protected resources gọi endpoint. Phương thức có thể là HTTP client authentication, mTLS hoặc bearer credential có quyền phù hợp theo AS profile.

### Những lỗ hổng thực tế

- Tất cả RS dùng **một shared secret**, khiến compromise một API mở quyền hỏi token của toàn hệ thống.
- Credential introspection đặt trong frontend JavaScript hoặc mobile binary.
- Secret nằm trong log của HTTP Basic, config dump hoặc container image.
- Secret không rotate hoặc không có cơ chế thu hồi.
- AS chỉ kiểm tra `client_id` từ HTTP form body mà không xác minh phương thức authentication.
- Gateway cho phép caller tự gửi header `X-Authenticated-Service` để giả mạo workload.

### Thiết kế phòng vệ

| Kiểm soát | Lợi ích |
|---|---|
| **Workload identity riêng cho từng RS** | Giảm blast radius, theo dõi ai đang introspect |
| **Least privilege theo audience/tenant** | RS bị chiếm không tự đọc metadata của mọi API |
| **mTLS hoặc phương thức mạnh tương đương** | Giảm giả mạo credentials, tùy profile |
| **Secret/key rotation và emergency disable** | Giới hạn thời gian credential bị lạm dụng |
| **Short TTL của credential khi phù hợp** | Giảm hậu quả leak |
| **KMS/secret manager** | Không hardcode credential trong repo/container image |
| **No-secret logs/tracing** | Không lộ Bearer/Basic/client assertion |
| **Audit theo caller identity** | Phát hiện RS bị lạm dụng |

**Cần tách hai loại credential:** bearer access token **được introspect** và credential **của RS dùng để gọi AS**. Hai giá trị không được bị hoán đổi.

## 8. Abuse #3 — RS được xác thực nhưng hỏi token không thuộc quyền

**Authenticated không đồng nghĩa authorized.** Một RS hợp pháp có thể bị chiếm hoặc cấu hình sai; nếu AS trả metadata cho bất kỳ caller được xác thực, một RS có thể đọc token của RS khác.

Ví dụ:

```text
Orders RS có credential introspection hợp lệ.
Token T được AS cấp cho Billing RS, audience=Billing API.
Orders RS gửi T tới AS để hỏi.
```

Nếu AS trả đầy đủ `sub`, `scope=billing:read` và metadata Billing, Orders RS có thể thu thập thông tin không liên quan đến nhiệm vụ. Tệ hơn, nếu Orders API cũng **không kiểm tra audience**, nó có thể dùng kết quả đó để chấp nhận token sai resource.

### Hai lớp phòng vệ độc lập

**Ở AS:** Xác định caller có quyền xem trạng thái/metadata của token trong **đúng ngữ cảnh resource** hay không; một chính sách phổ biến là trả `active:false` hoặc thông tin hạn chế cho caller không thuộc audience/ủy quyền.

**Ở RS:** Dù AS trả `active:true`, RS vẫn phải kiểm tra **audience của chính mình** và chỉ chấp nhận scope/issuer/tenant theo policy.

### Những điểm tinh tế

- `client_id` của bên **được cấp token** không phải danh tính của **RS introspection caller**.
- Một token có thể có **nhiều audience** hợp lệ; việc giới hạn metadata theo caller cần hiểu cấu trúc token.
- Một AS có thể cho RS chung được phép introspect nhiều audience theo chính sách, nhưng quyền đó phải được xác định và kiểm toán.
- Caller authorization có thể đổi trong khi cache response còn sống; cache phải theo **caller/policy context** phù hợp.

Không gắn audience bằng cách tin `resource=orders` do caller khai khi AS chưa xác minh quyền của caller với resource ấy.

## 9. Abuse #4 — Cross-tenant metadata leakage

Với hệ thống SaaS, cùng AS phục vụ nhiều tenant. Token có thể chứa `tenant_id`, `sub` hoặc một ánh xạ issuer/realm.

### Kịch bản

```text
Tenant A:
  RS-A được phép introspect các token dành cho API-A của tenant A.

Tenant B:
  Token T-B dành cho API-B, chứa sub/customer_id nhạy cảm.

Lỗi:
  RS-A gửi T-B và AS trả metadata đầy đủ vì RS-A có credential hợp lệ.
```

Đây là **rò dữ liệu liên tenant**, ngay cả khi RS-A cuối cùng không dùng token để gọi API.

### Phòng vệ

1. Ràng buộc **introspection caller identity → allowed tenant/resource/issuer context** tại AS.
2. Không dùng tên hiển thị client hoặc header `X-Tenant` tự khai làm nguồn quyền.
3. Kiểm tra tenant từ token/grant store có thẩm quyền.
4. Response minimization theo quyền caller.
5. Cấu trúc cache phân vùng tenant/issuer/caller.
6. Có test dùng **token tenant B thật trong fixture** từ RS-A; không chỉ dùng token giả.
7. Ngăn admin console/analytics truy vấn cross-tenant mà không có phân quyền rõ.

**Không phải lúc nào AS cũng cần trả `tenant_id` ra introspection.** Nếu RS cần tenant để authorize, cung cấp theo hợp đồng tối thiểu và bảo vệ phù hợp; nếu không, đừng công bố dư thừa.

## 10. Abuse #5 — Phân biệt token qua error, timing và metadata

Một endpoint có thể không trả `sub` nhưng vẫn vô tình tiết lộ token tồn tại thông qua:

- HTTP status khác nhau giữa “token không tồn tại” và “token revoked”.
- Response body với thông báo quá chi tiết.
- Độ dài JSON khác nhau.
- Độ trễ tra database của token có/không có record.
- Header cache khác nhau khi token thực sự tồn tại.
- Mã lỗi nội bộ bị phản chiếu ra caller.
- Token_type_hint hoặc lookup path tạo nhánh phản hồi dễ đo.

### Mục tiêu

Đối với caller không đủ quyền, **không cung cấp một oracle hữu ích để kiểm kê token**. Có thể dùng response `active:false` nhất quán theo policy cho token không hoạt động/không thuộc quyền. Đồng thời phải tránh hứa rằng **mọi request luôn constant-time tuyệt đối**, vì hệ phân tán có độ trễ ngẫu nhiên và giới hạn vận hành.

### Phòng vệ thực tế

| Rủi ro | Biện pháp |
|---|---|
| Response chi tiết | Giảm metadata đối với inactive/unauthorized; lỗi chung |
| Khác HTTP code khi token không tồn tại | Dùng response protocol phù hợp, thường 200 `active:false` cho introspection thành công nhưng token không active |
| Thời gian truy vấn có thể bị đo | Lookup indexed, không có đường nặng bất thường; benchmark timing distribution |
| Query rất lớn/tùy ý | Giới hạn body size/token length, parse chặt |
| Caller quét số lượng lớn | Rate limit, quota, abuse detection |
| Token tuần tự/dễ đoán | CSPRNG entropy cao; HMAC fingerprint ở store khi phù hợp |
| Thông báo nội bộ | Không tiết lộ trạng thái grant/reason/PII cho caller không có quyền |

**Đừng dùng sự khác nhau giữa `active:false` và AS timeout làm tín hiệu oracle.** Timeout phải được ghi là lỗi phụ thuộc, không phải kết luận token không tồn tại.

## 11. Token entropy: không để opaque token dễ đoán

Một opaque token **không tự mô tả** không đồng nghĩa **không thể đoán**. Nếu AS tạo token từ `userId + timestamp`, attacker có thể suy đoán candidate mà không cần đọc payload.

### Nguồn nguy cơ

```text
SAI:
  access_token = "user-123-" + current_timestamp

ĐÚNG VỀ NGUYÊN TẮC:
  access_token = encode(CSPRNG_bytes_with_sufficient_entropy)
```

Ví dụ **32 byte ngẫu nhiên an toàn** có 256 bit entropy lý thuyết nếu CSPRNG thực thi đúng; mã hóa Base64url chỉ là cách chuyển byte thành chuỗi, **không tăng entropy**.

### Token store không cần lưu raw token

Với opaque reference token, AS có thể lưu:

```text
fingerprint = HMAC_SHA256(token_lookup_key, presented_token)
record = token_store.find_by_fingerprint(fingerprint)
```

Nếu AS không cần khôi phục token gốc, fingerprint giúp tránh raw bearer token lộ khi chỉ bị đọc DB. Tuy nhiên:

- HMAC không sửa token entropy thấp.
- Token bị lộ qua client/log **vẫn có thể bị replay** khi còn hiệu lực.
- HMAC lookup key phải được bảo vệ riêng và rotation có kế hoạch.
- Metadata token trong DB vẫn có thể nhạy cảm.
- Lookup nên có chỉ mục hiệu quả và input size limit.

**Không chọn token ngắn, tuần tự để “dễ debug”.** Correlation nên dùng request ID/fingerprint có kiểm soát, không in nguyên bearer token.

## 12. Abuse #6 — DoS bằng introspection flood

Ngay cả một request hợp lệ về cú pháp có thể gây tải: xác thực caller, parse form, tìm token record, đọc grant/client state, kiểm tra revocation và serialize metadata.

Nếu RS gọi introspection **cho mỗi request API**, AS trở thành điểm tập trung có khả năng bị quá tải.

### Mô hình tải minh họa

Giả sử:

```text
Orders API requests:          20,000 requests/second
Introspection cache miss:     25%
AS introspection requests:    5,000 requests/second
Average AS DB lookups:        2 per introspection
Approximate DB read ops:      10,000 / second
```

Đây là **phép tính minh họa**, không phải số liệu từ một sản phẩm thật. Nếu attacker gây ra một đợt request với token duy nhất luôn cache miss, miss ratio có thể tăng mạnh. Việc AS có thể phục vụ bao nhiêu request phải được đo.

### Attack paths cần xem

- Internet gọi endpoint introspection trực tiếp nếu thiếu caller auth/rate limit.
- Một RS bị chiếm dùng credential hợp lệ để flood AS.
- Client gửi hàng loạt Bearer token ngẫu nhiên tới RS làm RS phát sinh introspection.
- Script scan token tạo **unique token per request**, làm negative cache kém hiệu quả.
- Token dài bất thường gây tốn CPU parse/hash/memory.
- Retry không có backoff làm nhân tải khi AS bắt đầu timeout.
- Nhiều RS restart cùng lúc, làm **cache miss storm**.
- Một AS instance chậm kéo theo thread/connection pool ở RS bị cạn.

### Ba tầng chống quá tải

1. **Ingress tại RS:** xác thực request sơ bộ, giới hạn request size/header length, IP/workload rate limit, quota phù hợp.
2. **AS introspection edge:** caller auth, per-caller quotas, global concurrency cap, token length bound, không thực thi DB query đắt đỏ cho input rác.
3. **RS/cache:** cache có TTL theo chính sách, per-key single-flight, timeout, circuit breaker, bulkhead và bounded retry.

**Không thiết kế rate limit chỉ trên IP.** Nhiều RS sau NAT/proxy có thể cùng IP; attacker có thể phân tán IP. Caller identity và workload quota thường có ý nghĩa hơn.

## 13. Cache stampede, retry storm và negative caching

### Cache stampede

```mermaid
sequenceDiagram
    participant C as N request API đồng thời
    participant R as Resource Server
    participant K as Introspection cache
    participant A as Authorization Server
    C->>R: N request dùng cùng token T
    R->>K: Lookup T
    K-->>R: Cache miss
    Note over R: Không có single-flight
    loop N lần
      R->>A: Introspect T
    end
    A-->>R: N response
```

Nếu không có **single-flight theo token/context**, một cache miss có thể tạo N request tới AS. Với token scan ngẫu nhiên, single-flight **không giúp nhiều** vì mỗi token là một key khác nhau.

### Negative caching

Cache `active:false` có thể giảm lookup lặp lại cùng token invalid. Tuy nhiên:

- Không cache toàn bộ **AS timeout/HTTP 5xx** như `active:false`.
- Chọn TTL ngắn phù hợp các tình huống token vừa phát hành nhưng replication còn trễ.
- Không dùng raw token làm cache key/log dễ đọc; dùng HMAC fingerprint kèm context.
- Không để attacker đưa vô hạn keys invalid vào cache và đẩy văng entry của người dùng hợp lệ.
- Phân vùng cache capacity và có eviction policy thích hợp.

### Retry budget

Một lỗi AS ngắn có thể chuyển thành sự cố lớn nếu mọi RS retry 5 lần không có jitter. Nên có **timeout và retry hữu hạn**; nếu không có kết quả hợp lệ, RS **không cấp quyền**. Circuit breaker nhằm bảo vệ dependency, không phải cơ chế để tự động cho phép token khi AS lỗi.

## 14. Abuse #7 — Lạm dụng token_type_hint và parser

RFC 7662 cho phép caller truyền `token_type_hint` như **gợi ý** cho AS về loại token. Nó **không phải bằng chứng xác thực, phân quyền hay đảm bảo loại token**.

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/x-www-form-urlencoded

token=opq_sample&token_type_hint=refresh_token
```

Một implementation sai có thể:

- Tin hint là sự thật và tra sai kho.
- Trả metadata refresh token cho RS không có quyền.
- Bỏ qua token hợp lệ chỉ vì hint sai.
- Kích hoạt luồng lookup cực đắt khi hint bất thường.
- Chấp nhận parameter trùng `token` và dùng giá trị khác nhau ở hai middleware.
- Coi chuỗi `active` trong request là thông tin tin cậy.

### Parser hardening

| Input | Chính sách an toàn |
|---|---|
| `token` rỗng | Từ chối request sai cấu trúc, không lookup |
| `token` rất dài | Enforce giới hạn kích thước và chi phí |
| `token` lặp nhiều lần | Chính sách parser nhất quán, thường reject ambiguous input |
| `token_type_hint` lạ | Không tự suy quyền; xử lý hint theo RFC/profile |
| Content-Type không hỗ trợ | Từ chối theo HTTP contract |
| Form encoding không hợp lệ | Không diễn giải theo nhiều parser khác nhau |
| Binary/control characters trong token | Validate đúng format/hợp đồng token |
| Body với hàng nghìn trường | Giới hạn fields/body size/concurrency |
| `Authorization` đa nguồn/conflicting | Không trộn caller credential hoặc tin header giả |

**Hãy kiểm thử parser ở cả gateway và AS.** Hai tầng giải mã form khác nhau có thể tạo **parameter pollution** hoặc phân tích token không nhất quán.

## 15. Abuse #8 — Response spoofing và trust confusion ở RS

Một RS thiết kế sai có thể nhận **“kết quả introspection” từ client**, đọc một URL trong token rồi tải JSON, hoặc chấp nhận response từ AS không thuộc issuer tin cậy.

### Mẫu nguy hiểm

```text
issuer_url = request.headers["X-Issuer"]
introspection_url = issuer_url + "/introspect"
result = HTTP_POST(introspection_url, token)
if result.active:
    allow()
```

Nếu `X-Issuer` không được kiểm chứng, attacker có thể khiến RS:

- **Gửi raw bearer token** đến server do attacker điều khiển.
- Gây **SSRF** tới mạng nội bộ/metadata endpoint.
- Nhận `{"active":true}` giả để bypass authorization.
- Nhầm issuer/tenant của token với issuer đáng tin cậy của route.

### Thiết kế đúng

1. RS có **danh sách issuer và introspection endpoints đáng tin cậy được cấu hình trước**.
2. Endpoint được chọn từ **route/resource configuration hoặc cách xác minh issuer đáng tin**, không từ URL caller tùy ý.
3. HTTP client áp TLS certificate validation, hostname verification, timeout và policy proxy/redirect phù hợp.
4. Không tự đi theo redirect sang host khác và mang nguyên token/RS credential.
5. Response phải đến từ endpoint được phép, đúng JSON/schema/hợp đồng.
6. Cache phân vùng **issuer, RS/caller identity, tenant, audience và policy context** khi cần.
7. Token của issuer B không được làm quyết định cho issuer A chỉ vì hai token có cùng string hoặc `client_id`.

### Multi-issuer

Với opaque token không tự mô tả, RS có thể **không biết issuer từ chuỗi token**. Nếu hệ thống hỗ trợ nhiều AS, cần một chiến lược đáng tin cậy để route xác minh mà **không đưa token đến AS không liên quan**, hoặc thiết kế token namespace/config hợp lý theo hợp đồng. Đừng “thử token tại mọi issuer” một cách vô hạn vì có thể vừa rò token vừa gây tải.

## 16. Abuse #9 — RS chỉ tin `active:true` rồi bỏ qua authorization

Một phản hồi `active:true` chỉ biểu thị **AS xác nhận token active trong ngữ cảnh được đánh giá**. Nó không chứng minh token được dùng đúng API hoặc có quyền trên bản ghi.

### Ví dụ vượt quyền

Token được cấp:

```json
{
  "active": true,
  "scope": "billing:read",
  "aud": "https://api.example.com/billing",
  "sub": "user-123"
}
```

Orders API chỉ làm:

```text
if introspection.active:
    return order_42
```

Đó là lỗi **cross-audience authorization bypass**.

### Quyết định đầy đủ ở RS

```text
ACCEPT only if:
  AS is trusted for this resource
  AND introspection.active is strictly boolean true
  AND issuer/tenant are accepted
  AND token audience includes this Resource Server
  AND token is within validity time
  AND scope/permission meets endpoint policy
  AND sender constraint is verified when required
  AND principal may access this specific business resource
```

**`scope` không thay ACL:** `orders:read` có thể cho phép xem đơn hàng của một tenant, nhưng không mặc định cho xem mọi order ID.

### Metadata tùy chọn

RFC 7662 bắt buộc có boolean `active` trong response introspection thành công; nhiều trường như `scope`, `aud`, `exp` là **tùy chọn**. Nếu RS cần một trường để quyết định quyền mà AS không cung cấp hoặc không có bằng chứng tương đương, **không tự suy giá trị “allow”**.

## 17. Abuse #10 — Sai kiểu `active`, JSON confusion và error mapping

Một bug rất nhỏ có thể biến token inactive thành active:

```javascript
// KHÔNG AN TOÀN: "false" là chuỗi truthy trong JavaScript.
if (response.active) {
  allowAccess();
}
```

Một kiểu lỗi khác:

```text
if HTTP status == 200:
    assume token valid
```

Introspection thành công với HTTP 200 có thể chứa `{"active":false}`. HTTP status không thay giá trị `active`.

### Parsing an toàn

- Chỉ chấp nhận **`active === true`**; không ép kiểu chuỗi `"true"`/`"false"`.
- Response là JSON object đúng contract, không nhận array/HTML/empty body thay object.
- Kiểm tra kiểu `exp`, `aud`, `scope`, `iss`, `cnf` khi chúng được dùng để cấp quyền.
- Không gộp HTTP 401 của **RS credential tại AS** với HTTP 401 của **client tại RS**.
- Không cache response protocol error hoặc network timeout như negative introspection.
- Bảo vệ khỏi duplicate JSON keys/khác biệt parser nếu stack có nguy cơ.
- Đặt giới hạn response size để AS/proxy lỗi không làm RS cạn RAM.
- Không đưa introspection error body chứa metadata nhạy cảm thẳng tới browser.

### Bảng kết quả

| Kết quả | RS hiểu gì? | Quyết định |
|---|---|---|
| HTTP 200 + `active:true` | Token active theo AS tại thời điểm kiểm tra | Kiểm tra issuer/aud/scope/exp/ACL tiếp |
| HTTP 200 + `active:false` | Không được coi là active | Từ chối, thường 401 `invalid_token` |
| HTTP 200 + `active:"true"` | Sai schema | Không cấp quyền |
| HTTP 200 + thiếu `active` | Sai schema/hợp đồng | Không cấp quyền |
| HTTP 401 từ AS introspection | RS credential không hợp lệ/không được chấp nhận | Lỗi RS–AS, không suy token hết hạn |
| HTTP 429 từ AS | Caller đang bị giới hạn | Backpressure; không cấp quyền nếu thiếu bằng chứng |
| HTTP 5xx/timeout | Không có kết luận mới | Fail closed khi không có cache hợp lệ |
| Cache `active:true` đã hết TTL | Bằng chứng cũ | Không dùng stale để cấp quyền |

## 18. Abuse #11 — Fail-open khi AS không khả dụng

Introspection tạo dependency runtime. Nếu AS bị lỗi, RS phải quyết định dựa vào bằng chứng **còn hợp lệ**, không dựa vào áp lực uptime để bỏ xác minh.

### Một anti-pattern

```text
try:
    info = introspect(token)
except Timeout:
    return ALLOW
```

Kẻ tấn công có thể cố gây AS timeout rồi gửi token không hợp lệ tới RS. Hành vi này biến **availability problem** thành **authentication bypass**.

### Phân biệt ba trạng thái

| Trạng thái | Bằng chứng | Hành động |
|---|---|---|
| **Verified valid** | `active:true`/metadata đáng tin và policy đạt | Có thể cho phép |
| **Verified invalid** | `active:false` hoặc exp/aud/scope/binding sai | Từ chối |
| **Unknown** | AS timeout, lỗi TLS, 5xx, 429, schema lỗi, cache miss | **Không cho phép**; lỗi phụ thuộc phù hợp |

**Unknown không có nghĩa `active:false`.** Cả hai đều không cấp quyền nhưng lý do cần được tách để client không bị buộc đăng nhập lại vô hạn khi AS gặp outage.

### Chính sách khi cache vẫn còn hạn

Nếu RS đã có `active:true` được xác minh và entry **còn trong TTL được phép**, một hệ thống có thể dùng cache theo hợp đồng ngay cả khi AS vừa gặp lỗi. Tuy nhiên:

- Không dùng entry sau `exp`.
- Không dùng entry qua deadline hoặc policy version đã invalid.
- Không bỏ qua sender-binding verification của **request hiện tại**.
- Không tự kéo dài TTL mỗi lần AS timeout.
- Không gọi đây là “xác minh tức thời”; vẫn tồn tại cửa sổ thu hồi trễ.

## 19. Abuse #12 — Cache poisoning và nhầm ngữ cảnh

Một cache introspection có thể trả sai metadata nếu key không phân vùng đầy đủ hoặc nếu dữ liệu bị ghi bởi nguồn không tin cậy.

### Cache key sai

```text
cache_key = raw_token
```

Key này vừa có thể rò token trong metrics/debug, vừa **thiếu ngữ cảnh** nếu kết quả introspection khác nhau theo issuer, tenant hoặc RS caller.

### Cache key theo ngữ cảnh

```text
cache_key = HMAC_SHA256(
  local_cache_secret,
  canonical_encode(
    token,
    trusted_issuer,
    rs_identity,
    tenant_context,
    expected_audience,
    introspection_policy_version
  )
)
```

Những thành phần context cần có phụ thuộc AS/RS contract; không nên nhét user-controlled string thiếu xác minh vào key rồi coi là ngữ cảnh tin cậy.

### Vấn đề cần phòng

- **Token collision across issuers:** Cùng string/token namespace không đủ định danh issuer.
- **Cross-RS cache reuse:** RS-A nhìn thấy metadata mà RS-B không được phép thấy.
- **Cache write injection:** Backend khác có quyền ghi Redis key introspection.
- **Stale `active:true`:** Token revoked nhưng entry dương vẫn còn.
- **Key confusion:** Cache key có input ghép không phân tách; có thể tạo collision cấu trúc.
- **Schema downgrade:** Cache entry cũ thiếu `aud` hoặc `cnf` được coi là hợp lệ với policy mới.
- **Cache evictions:** Scan tokens tạo nhiều key rác, đẩy entry hợp lệ ra ngoài và gây miss storm.

### Bảo vệ

Cache có ACL, namespace theo service, schema version, TTL hữu hạn, bounded capacity và circuit breaker khi bị abuse. RS chỉ cache **response đã xác minh từ AS đáng tin**, không cache JSON do user hoặc gateway không tin cậy gửi.

## 20. Abuse #13 — Stale introspection sau token revocation

Opaque token thường cho phép AS đánh dấu `revoked` tại nguồn trạng thái. Nhưng RS có thể giữ response dương trước lúc revoke.

```text
10:00:00  RS introspect T -> active:true; cache 30 giây
10:00:07  AS revoke T
10:00:15  RS vẫn dùng metadata active:true từ cache
10:00:30  Cache hết TTL
10:00:31  RS introspect lại -> active:false
```

**Tại 10:00:15, token có thể vẫn được RS chấp nhận nếu cache policy cho phép**. Đây là rủi ro tồn dư phải đo, không phải lỗi mật mã. Đối với API nhạy cảm, có thể cần TTL nhỏ hoặc invalidation event có độ tin cậy cao.

### Phân biệt revocation, expiration và cache lifetime

| Mốc | Nguồn quản lý | Quy tắc |
|---|---|---|
| Access token `exp` | AS | Không chấp nhận sau deadline theo hợp đồng |
| Revocation time | AS/token store | Token inactive từ trạng thái có thẩm quyền |
| Cache TTL | RS/AS directives | Giới hạn dùng metadata đã xác minh cũ |
| RS enforcement time | RS | Thời điểm request với token cũ bắt đầu bị từ chối |
| Session expiry tại BFF | BFF | Không tự thu hồi tất cả token AS đã cấp |

### Cắt cache dương theo `exp`

```text
remaining = trusted_exp_seconds - trusted_now_seconds
ttl = max(0, min(policy_max_positive_ttl,
                 remaining - safety_margin))
```

Không dùng `ttl=30s` bất kể `exp` chỉ còn 2s. Ngay cả khi cache entry chưa bị eviction, RS vẫn cần kiểm tra `exp` tại authorize nếu hợp đồng yêu cầu.

### Revocation event

AS có thể đẩy event tới RS để invalidate cache nhanh hơn. Event cần **nguồn xác thực, idempotency, version/sequence và retry**, không được biến thành đường “allow token” mới. Event bị mất phải có TTL làm giới hạn cuối hoặc cơ chế đồng bộ trạng thái đáng tin cậy.

## 21. Abuse #14 — Sender-constrained token bị hạ cấp thành bearer

Một token có thể được ràng buộc với **mTLS certificate** (RFC 8705) hoặc **DPoP key** (RFC 9449). Nếu RS chỉ introspect và xét `active:true`, attacker có chuỗi token có thể phát lại khi không có private key tương ứng.

### mTLS-bound access token

AS có thể trả:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "cnf": {
    "x5t#S256": "<base64url-sha256-der-client-cert>"
  }
}
```

RS phải xác minh **client certificate thực tế** tại kết nối TLS hoặc trusted gateway context, rồi so SHA-256 của **DER X.509 certificate** với `cnf.x5t#S256`. Không tin header `X-Client-Cert` do Internet caller tự gửi.

### DPoP-bound access token

DPoP dùng `cnf.jkt` và proof JWT tương ứng theo profile. RS phải kiểm tra proof signature, method/URI, thời gian, replay identifier/nonce khi áp dụng và binding. Một `cnf.jkt` **không phải** `cnf.x5t#S256`.

### Threat test

| Tình huống | Kỳ vọng |
|---|---|
| Token mTLS-bound T + đúng certificate/key | RS tiếp tục kiểm tra active/aud/scope/ACL |
| T + certificate khác | Từ chối |
| T + chỉ bản sao certificate công khai | Không đủ TLS private-key proof |
| T + header `X-Client-Cert` tự khai | Không đủ |
| Token DPoP-bound T + không có proof | Từ chối |
| T + proof sai URL/phương thức | Từ chối |
| Introspection thiếu `cnf` ở route bắt buộc sender-constrained | Không fallback sang bearer thuần |

**Kẻ tấn công lấy cả token lẫn private key vẫn có thể vượt sender constraint.** Cần bảo vệ runtime/key và có playbook thu hồi.

## 22. Abuse #15 — Ghi token và metadata vào log, trace, cache hoặc URL

Một hệ thống có thể bảo vệ introspection endpoint rất chặt nhưng **vô tình phát tán token** qua observability.

### Dữ liệu nguy hiểm

```text
Authorization: Bearer opq_real_token
Authorization: Basic base64(rs_client_id:rs_secret)
POST body: token=opq_real_token
GET /introspect?token=opq_real_token
trace tags: token=opq_real_token; sub=user-123; email=...
```

**Không đưa token vào query string** vì URL có thể nằm trong reverse proxy log, browser history, referrer hoặc analytics. Introspection RFC 7662 sử dụng HTTP POST với form-encoded body.

### Vị trí cần kiểm kê

- Reverse proxy, WAF và API gateway access/error logs.
- AS HTTP request/response logging.
- RS HTTP client logs khi gọi AS.
- Distributed tracing/APM, debug snapshots và exception reports.
- Retry queues, dead-letter queues, network capture.
- Cache keys, metrics labels và dashboards.
- Database backup, admin exports và incident evidence.

### Chính sách an toàn

- Không ghi raw `token`, `Authorization`, `Cookie`, `Set-Cookie`, client secret hoặc client assertion.
- Redaction ở **điểm thu thập**, không chỉ sau khi log đã lưu.
- Có allowlist fields cho audit, thay vì log toàn bộ JSON introspection.
- Hạn chế retention và quyền xem `sub`, client, audience/scope metadata.
- Dùng correlation ID và token fingerprint/HMAC được kiểm soát khi thật sự cần.
- Kiểm thử redaction bằng credential giả đã đánh dấu và xác nhận không xuất hiện trong CI/APM artifact.

### Ví dụ audit an toàn

```json
{
  "event": "oauth.introspection.rejected",
  "caller_rs": "orders-rs",
  "issuer": "https://auth.example.com",
  "reason": "caller_not_authorized_for_token",
  "request_id": "req-20a6",
  "decision": "deny",
  "timestamp": "2026-12-05T03:00:00Z"
}
```

Không nhất thiết ghi `sub` hoặc raw token để điều tra. Lý do chi tiết trong log nội bộ cần được phân quyền, không phản chiếu ra response công khai.

## 23. Abuse #16 — Lạm dụng introspection cho truy vấn metadata hàng loạt

Một số hệ thống thêm API nội bộ kiểu “introspect many tokens” hoặc dùng introspection để làm reporting. Điều đó có thể tạo **điểm khai thác dữ liệu hàng loạt** nếu quyền đọc metadata khác với quyền xác minh token tại RS.

### Nguy cơ

- Caller gửi danh sách token và nhận `sub/email`/`scope` không thuộc quyền.
- AS cho phép tìm token theo user ID/client ID thay vì **presented token** mà không có quyền admin riêng.
- Một RS hợp lệ tải bản ghi token của mọi tenant.
- Batch có thể dùng để quét nhanh hàng triệu candidate token, vượt per-request quota.
- Monitoring trở thành API query dữ liệu người dùng không có audit.

### Quy tắc thiết kế

**Introspection không nên trở thành user-directory API.** Nếu hệ thống cần reporting, hãy xây dựng một API **quản trị được phân quyền riêng**, với trường trả về, audit và hạn mức phù hợp. Không mở rộng introspection caller permission để phục vụ một báo cáo tạm thời.

## 24. Response minimization: AS chỉ chia sẻ metadata cần thiết

Thông tin trong introspection response có thể gồm nhận dạng người dùng, client, scopes, audiences và thời gian. Đây là **dữ liệu nhạy cảm** dù access token là opaque.

### Phân loại theo nhu cầu

| Metadata | RS có thể cần | Rủi ro khi trả quá mức |
|---|---|---|
| `active` | Bắt buộc với introspection thành công | Oracle nếu endpoint thiếu auth |
| `scope` | Xác định quyền endpoint | Lộ cấu trúc quyền/ứng dụng |
| `aud` | Đảm bảo token dành cho RS | Lộ danh mục API |
| `iss` | Phân miền tin cậy | Lộ cấu trúc issuer/tenant |
| `sub` | Principal phục vụ ACL | PII, liên kết hành vi người dùng |
| `client_id` | Client policy, audit | Mapping giữa đối tác và token |
| `exp` | Cắt cache TTL/chặn hết hạn | Lộ thời hạn token hợp lệ |
| `username`/`email` | Có thể không cần nếu RS dùng subject ID | PII không cần thiết |
| `cnf` | Kiểm tra sender-constrained token | Binding metadata có thể phục vụ correlation |
| Internal risk score/reason | Thường không cần ở RS | Lộ tín hiệu phát hiện abuse |

**Nguyên tắc:** Chỉ trả metadata mà RS được phép biết và cần để thực thi security policy. Không gửi nguyên token record hoặc thông tin tài chính/định danh thừa cho mọi caller.

### Token inactive

Response thường tối giản:

```json
{"active": false}
```

Không tự gửi thêm:

```json
{
  "active": false,
  "sub": "user-123",
  "reason": "user_disabled",
  "last_seen_ip": "192.0.2.10"
}
```

cho bên không cần biết nguyên nhân. Chi tiết trạng thái có thể được giữ trong audit AS dành cho operator đã được phân quyền.

## 25. Thiết kế các lớp kiểm soát ở Authorization Server

Một introspection endpoint bảo mật nên thực hiện **các kiểm tra theo thứ tự logic**, không nhất thiết là từng middleware y hệt.

### Lớp 1 — Kết nối và xác thực caller

- Chỉ dùng **HTTPS/TLS** với server identity hợp lệ.
- Xác thực RS caller bằng phương thức được AS cấu hình; không tin `client_id` tự khai.
- Rate limit/concurrency cap **trước khi** đi vào lookup nặng.
- Đặt request size/token length/parse bounds.
- Nếu gateway bảo đảm xác thực, chuyển workload identity qua **kênh tin cậy**, không từ public header.

### Lớp 2 — Authorization cho token được hỏi

- Xác định caller **được introspect token nào**, theo issuer/tenant/resource/audience.
- Không dùng `token_type_hint` làm quyền.
- Trả metadata tối thiểu cho caller có quyền.
- Với token không active hoặc không được phép công bố, dùng hành vi response không lộ thông tin theo policy/RFC.

### Lớp 3 — Token state

- Lookup fingerprint từ token store có thẩm quyền.
- Kiểm tra expiration, revocation, grant/client status và những ràng buộc đã định nghĩa.
- Không dùng record tồn tại làm bằng chứng active.
- Nếu DB lookup **timeout**, không trả kết luận token active/inactive như thể lookup thành công.

### Lớp 4 — Response và observability

- Serialize `active` đúng **boolean**.
- Không phản chiếu raw token vào response hoặc logs.
- Áp response size/cache policy thích hợp.
- Audit caller/result/latency/error category, không chứa bí mật.
- Không tiết lộ chi tiết nội bộ cho caller không đủ quyền.

## 26. Pseudocode AS: chống introspection abuse

```text
introspect_request(request):
    require_tls_and_trusted_endpoint_context(request)

    caller = authenticate_introspection_caller(request)
    if caller invalid:
        audit("caller_auth_failed", safe_context)
        return HTTP_401_OR_POLICY_AUTH_ERROR

    enforce_global_and_caller_rate_limits(caller)
    enforce_request_body_size_and_form_schema(request)

    token = read_single_required_form_parameter(request, "token")
    if token invalid_or_too_long:
        return HTTP_400_INVALID_REQUEST

    hint = read_optional_token_type_hint(request)
    # Hint chỉ hỗ trợ lookup; không nâng quyền caller.

    record = authoritative_token_lookup_by_fingerprint(token, hint)

    if lookup_failed_due_to_dependency:
        audit("introspection_dependency_unknown", caller)
        return HTTP_503_DEPENDENCY_ERROR

    if record missing:
        audit("inactive_or_unknown_token", caller)
        return HTTP_200_JSON({"active": false})

    if not caller_may_introspect_this_token(caller, record):
        audit("caller_not_authorized_for_token", caller)
        return HTTP_200_JSON({"active": false})  # theo chính sách

    state = evaluate_token_expiry_revocation_grant_client(record)
    if state is not ACTIVE:
        audit("inactive_token", caller)
        return HTTP_200_JSON({"active": false})

    visible = project_minimal_metadata_for_caller(caller, record)
    audit("authorized_introspection", caller)
    return HTTP_200_JSON({"active": true, ...visible})
```

**Pseudocode này không phải bản triển khai RFC đầy đủ**. Các lỗi HTTP và phương thức client authentication phải tuân theo AS profile. Điều cốt lõi là **không lookup sâu khi caller chưa được xác thực**, **không lộ metadata của token ngoài quyền**, và **không fail-open khi thiếu trạng thái**.

### Một cảnh báo về timing

Ngay cả khi response là `active:false` cho cả token không tồn tại và token ngoài quyền, các đường DB truy vấn khác nhau có thể tạo sai biệt timing. Hãy kiểm thử/thống kê độ trễ và tránh đường lookup quá khác biệt khi có nguy cơ thực tế. **Không cam kết constant-time end-to-end tuyệt đối** trên mạng phân tán.

## 27. Thiết kế các lớp kiểm soát ở Resource Server

RS bảo vệ tài nguyên. **Introspection abuse ở AS** có thể thành **authorization bypass ở RS** nếu RS triển khai sai.

### Các yêu cầu tại RS

1. Parse chính xác **một** Bearer credential hợp lệ; từ chối ambiguous/cross-source credentials.
2. Không đưa access token vào URL hoặc logs.
3. Chọn AS/issuer từ **config đáng tin**, không từ input chưa xác minh.
4. Gọi introspection với **credential riêng của RS**, TLS và timeout.
5. Chỉ chấp nhận `active` khi **boolean true**.
6. Kiểm tra metadata bắt buộc: issuer, audience, scope, expiration, tenant, sender binding và ACL khi profile yêu cầu.
7. Cache theo **token fingerprint + context**, TTL hữu hạn và không vượt `exp`.
8. AS timeout/HTTP 5xx/schema invalid → **unknown**, không mặc định allow.
9. Trả 401 cho token không hợp lệ, 403 cho thiếu quyền khi phù hợp, 503 cho lỗi phụ thuộc khi cần.
10. Không gọi handler nghiệp vụ tạo side effect khi bước xác minh còn thiếu.

### Pseudocode RS

```text
authorize_api_request(request, resource_policy):
    bearer = parse_single_bearer(request)
    if bearer absent:
        return HTTP_401_BEARER_CHALLENGE
    if bearer malformed:
        return HTTP_400_INVALID_REQUEST

    trusted_context = configured_issuer_resource_context(resource_policy)
    cached = lookup_verified_cache(bearer, trusted_context)

    if cached is valid_now:
        info = cached
    else:
        try:
            info = authenticated_introspection_to_fixed_endpoint(
                trusted_context,
                bearer
            )
        except TimeoutOrTransportOrProtocolFailure:
            return HTTP_503_AND_NO_BUSINESS_ACCESS

    if info.active is not boolean true:
        return HTTP_401_INVALID_TOKEN

    if not expected_issuer_and_tenant(info, trusted_context):
        return DENY_WRONG_TRUST
    if not expected_audience(info, resource_policy.audience):
        return DENY_WRONG_AUDIENCE
    if token_expired_under_trusted_policy(info):
        return HTTP_401_INVALID_TOKEN
    if not required_scope_present(info, resource_policy.scope):
        return HTTP_403_INSUFFICIENT_SCOPE
    if resource_policy.sender_constrained:
        if not verify_sender_proof_against_cnf(info, request):
            return HTTP_401_INVALID_TOKEN
    if not business_acl_allows(info.principal, request.resource):
        return HTTP_403_OR_404_BY_POLICY

    return ALLOW_RESOURCE_ACCESS
```

**Lưu ý:** Việc có thể cache `active:true` **không tự tạo quyền trên một đơn hàng cụ thể**. Business ACL có thể thay đổi độc lập với token lifetime và cần cơ chế cập nhật riêng.

## 28. Rate limiting và backpressure không biến thành denial-of-service tự gây ra

Một hệ thống phòng flood quá gắt có thể chặn luôn RS hợp lệ, khiến mọi API trả lỗi xác thực. Nên thiết kế **fairness và quota theo lớp**:

| Lớp | Chiến lược | Điều cần tránh |
|---|---|---|
| AS ingress | Global concurrency/CPU budget | Cho một RS chiếm toàn bộ worker |
| Caller identity | Per-RS quota, burst control | Chỉ dựa IP/NAT chung |
| Token lookup | Chỉ mục fingerprint, giới hạn body/token length | Full table scan cho token random |
| Cache | Single-flight, bounded negative cache | Unique-invalid scan làm hết RAM |
| RS HTTP client | Timeout, bounded retries, jitter | Vòng retry lũy thừa không kiểm soát |
| Circuit breaker | Cắt tải khi AS quá tải | Fallback tự cấp quyền |
| Observability | Metric theo caller, loại outcome | Raw token làm label/cardinality cực lớn |
| Incident mode | Giới hạn kênh abuse, ưu tiên RS quan trọng | Mở anonymous introspection để “giảm lỗi” |

### Tính tải từ cache hit rate

Với tổng lưu lượng `R` request/giây và tỉ lệ cache hit `h`:

```text
introspection_request_rate ≈ R × (1 - h)
```

Nếu có retry multiplier, stampede hoặc attacker gửi tokens unique, lưu lượng thực tế có thể vượt ước lượng đó đáng kể.

### Không dùng negative cache để che mọi lỗi

Không có một entry `active:false` từ AS chỉ vì AS trả 503. Khi AS hết lỗi, token thật có thể vẫn active. Cần tách **not active** với **unable to determine** trong cache và telemetry.

## 29. Phát hiện và phân loại introspection abuse qua telemetry

Một hệ thống bảo mật không thể dựa vào log raw token để điều tra. Cần **metric và audit đã tối thiểu hóa**.

| Chỉ số | Ý nghĩa | Tín hiệu cảnh báo |
|---|---|---|
| `introspection_requests_total` | Tổng request theo caller | Tăng đột biến bất thường |
| `introspection_active_false_ratio` | Tỷ lệ inactive theo caller/AS | Scan, cấu hình sai, token hết hạn hàng loạt |
| `introspection_unique_token_fingerprint_rate` | Mức đa dạng candidate token (tính có kiểm soát) | Quét token random hoặc cache-bypass |
| `introspection_caller_auth_failure_total` | Lỗi xác thực RS caller | Đoán credential/rollout lỗi |
| `introspection_caller_denied_total` | Token không thuộc quyền caller | Cross-RS/tenant probing |
| `introspection_rate_limited_total` | Request bị giới hạn | Abuse hoặc quota thiếu capacity |
| `introspection_latency_p95_p99` | Độ trễ AS | DB quá tải, retry storm |
| `introspection_db_pool_saturation` | Mức cạn pool | DoS/backpressure |
| `introspection_timeout_total` | Lỗi kết nối AS | Dependency outage |
| `rs_auth_unknown_total` | RS không xác minh được token | Chất lượng fail-closed |
| `rs_invalid_token_total` | Token không active | Hành vi client hoặc abuse |
| `rs_invalid_audience_total` | Token dùng sai API | Cross-resource replay/misconfiguration |
| `rs_sender_binding_mismatch_total` | Sai mTLS/DPoP proof | Token theft/rollout mismatch |
| `rs_revocation_detection_delay` | Thời gian RS biết token đã revoke | TTL/invalidation không đạt SLO |
| `introspection_cache_miss_rate` | Mức cache miss | Scan tokens, cold start |
| `rs_auth_fail_open_total` | Các nhánh bypass bị phát hiện | **Phải bằng 0** |

**Không đưa token raw vào metric label.** Một HMAC fingerprint vẫn là dữ liệu có thể phục vụ tương quan hành vi; giới hạn quyền và retention cho nó.

### Phân biệt dấu hiệu và kết luận

Tỷ lệ `active:false` tăng **không chứng minh chắc chắn đang bị tấn công**: có thể do client app bị lỗi, token đồng loạt hết hạn, clock drift hoặc AS replica lag. Kết hợp caller identity, loại request, quota, nguồn triển khai, client release và error category trước khi escalatе.

## 30. Kiểm thử chủ động: test fixture và phương pháp

Một bộ security test nên dùng **issuer, RS, client và token test riêng**. Không dùng access token người dùng thật để kiểm tra scanner.

### Fixture

```yaml
test_fixture:
  issuer: "https://auth.test.example"
  introspection_endpoint: "https://auth.test.example/oauth2/introspect"
  rs_callers:
    orders_rs:
      allowed_audiences: ["https://api.test.example/orders"]
      allowed_tenants: ["tenant-a"]
    billing_rs:
      allowed_audiences: ["https://api.test.example/billing"]
      allowed_tenants: ["tenant-b"]
  tokens:
    T_orders_active:
      state: "active"
      audience: "https://api.test.example/orders"
      tenant: "tenant-a"
      scope: "orders:read"
    T_billing_active:
      state: "active"
      audience: "https://api.test.example/billing"
      tenant: "tenant-b"
      scope: "billing:read"
    T_orders_revoked:
      state: "revoked"
      audience: "https://api.test.example/orders"
  policies:
    caller_auth_required: true
    no_cross_rs_metadata: true
    max_positive_cache_ttl_seconds: 30
    disallow_stale_on_auth_error: true
```

**Đây là fixture minh họa**, không phải cấu hình tiêu chuẩn của bất kỳ AS sản phẩm nào. Secret test phải được tạo/cấp riêng và không xuất hiện trong report.

### Nguyên tắc chạy test

- Dùng **fake clock** cho expiry/cache và injection cho timeout/5xx.
- Kiểm thử **cả AS response lẫn hành vi RS** sau introspection.
- Gây tải có giới hạn trong staging, không tự quét production.
- Đo **không có side effect** ở API nghiệp vụ khi xác minh fail.
- Kiểm tra PII/secret không xuất hiện trong logs/traces/test artifacts.
- Dùng concurrent test có barrier để tái hiện race/stampede.
- Tách positive tests, negative tests và chaos tests để phân loại lỗi dễ.

## 31. Ma trận kiểm thử bảo mật introspection abuse

| # | Kịch bản | Kết quả kỳ vọng |
|---:|---|---|
| 1 | Caller không có credential gọi introspection | AS từ chối xác thực; không trả metadata |
| 2 | Caller mang credential sai | AS không introspect token |
| 3 | Credential introspection của Orders RS bị disable | AS từ chối sau khi thay đổi có hiệu lực |
| 4 | Request chỉ có `client_id` tự khai mà không xác thực | Không xem là caller hợp lệ |
| 5 | Orders RS hỏi token thuộc đúng audience/tenant | Trả metadata theo quyền khi token active |
| 6 | Orders RS hỏi Billing token | Không lộ Billing metadata theo policy |
| 7 | Caller tenant A hỏi token tenant B | Không lộ cross-tenant metadata |
| 8 | Caller có quyền trên nhiều RS nhưng chỉ một subset audience | Không mở rộng quyền vượt allowlist |
| 9 | Token không tồn tại | Introspection thành công trả `active:false` |
| 10 | Token revoked | `active:false` |
| 11 | Token expired | `active:false` |
| 12 | Token chưa đến `nbf` nếu áp dụng | Không active theo hợp đồng |
| 13 | Caller không có quyền thấy token đang active | Không tiết lộ metadata/token state quá quyền |
| 14 | Token không tồn tại và token không thuộc quyền có response body khác | Test phát hiện oracle/metadata leak |
| 15 | Response chứa `sub/email` khi RS không cần | Test fail data minimization |
| 16 | Request có `token_type_hint` không đúng | Không nâng quyền, xử lý hint theo contract |
| 17 | Request thiếu `token` | 400/invalid request theo API contract |
| 18 | Request chứa token rỗng | Không lookup tốn tài nguyên |
| 19 | Request token quá dài | Bị giới hạn trước DB query nặng |
| 20 | Trùng tham số `token` với hai giá trị | Parser reject hoặc xử lý nhất quán, không ambiguous |
| 21 | Invalid form encoding | Không crash/không truy cập không kiểm soát |
| 22 | Caller gửi payload hàng MB | Enforce body size |
| 23 | Caller gửi hàng nghìn trường form | Enforce field count/parse budget |
| 24 | Token random entropy cao, hàng loạt lookup | Quota/budget/bounded cache ngăn DoS |
| 25 | RS bị chiếm dùng credential hợp lệ flood AS | Per-caller rate/quota bảo vệ hệ thống |
| 26 | Nhiều token unique khiến negative cache tăng nhanh | Bounded memory/eviction |
| 27 | 100 request cùng T tại cache miss | Single-flight giảm duplicate lookup khi phù hợp |
| 28 | AS timeout rồi RS retry vô hạn | Bounded retries và circuit breaker |
| 29 | AS trả 429 | RS không fail-open; backpressure |
| 30 | AS trả 503 + cache miss | RS không cấp quyền; phân loại lỗi phụ thuộc |
| 31 | AS trả 503 + positive cache còn hạn | RS tuân thủ TTL/policy, không kéo dài cache |
| 32 | AS trả HTTP 200 + `active:false` | RS từ chối |
| 33 | AS trả HTTP 200 + `active:"true"` | RS không chấp nhận kiểu sai |
| 34 | AS trả HTTP 200 nhưng thiếu `active` | RS fail closed |
| 35 | AS trả malformed JSON/HTML | RS fail closed, không crash handler |
| 36 | AS trả body quá lớn | RS chặn theo response size policy |
| 37 | AS trả 401 cho RS credential sai | Không suy token client invalid; báo lỗi dependency/auth |
| 38 | Caller nhét `X-Issuer`/introspection URL tùy ý | RS không thực hiện SSRF/exfiltration |
| 39 | AS trả redirect sang host không tin | RS không chuyển token/secret sang host lạ |
| 40 | Token của issuer B trùng string issuer A | Cache và trust context không dùng chéo |
| 41 | Cache thiếu caller RS identity | Test phát hiện cross-RS metadata reuse |
| 42 | Cache thiếu tenant | Test phát hiện cross-tenant leakage |
| 43 | Cache entry bị sửa thành `active:true` bởi client khác | Cache ACL/integrity chặn/nhận biết |
| 44 | Policy đổi scope/audience nhưng cache schema cũ | RS không dùng metadata không đáp ứng policy |
| 45 | Token bị revoke nhưng cache dương còn TTL | Đo cửa sổ stale, theo SLO |
| 46 | Token quá `exp` nhưng cache chưa bị eviction | RS từ chối |
| 47 | Positive cache TTL vượt `exp` | Test fail |
| 48 | Cache `active:false` đến từ AS timeout | Không lưu lỗi phụ thuộc thành kết luận inactive |
| 49 | Negative cache bị flood làm evict positive cache | Có memory/quota isolation và metric |
| 50 | Token `active:true`, sai audience | RS từ chối |
| 51 | Token `active:true`, thiếu scope | RS từ chối `insufficient_scope` |
| 52 | Token active, aud/scope đúng nhưng không sở hữu order | RS từ chối ACL |
| 53 | Token active nhưng metadata `iss` không tin cậy | RS từ chối |
| 54 | Token active nhưng thiếu metadata bắt buộc của RS | RS không tự gán quyền |
| 55 | mTLS-bound token dùng cert khác | RS từ chối dù `active:true` |
| 56 | DPoP-bound token không có proof hợp lệ | RS từ chối |
| 57 | Introspection response có `cnf` nhưng RS bỏ kiểm tra | Test security fail |
| 58 | Gateway chấp nhận `X-Client-Cert` tự khai từ Internet | Test security fail |
| 59 | Token trong URL query | Policy chặn và log không lộ |
| 60 | Access token/RS Basic credential trong HTTP logs | Redaction phải chặn |
| 61 | `sub/email` không cần thiết vào APM trace | Redaction/minimization phải chặn |
| 62 | Token candidate scan sau NAT dùng nhiều source IP | Per-caller quota vẫn có hiệu lực |
| 63 | Anonymous scan tạo nhiều active/inactive probes | Endpoint không phải public oracle |
| 64 | Client dùng refresh token tại RS như access token | RS không chấp nhận |
| 65 | RS dùng cached `active:true` của audience khác | Không cho phép |
| 66 | AS database lookup timeout | AS không trả `active:true` hay `active:false` giả |
| 67 | AS replica trễ dữ liệu revoke | Đo lag, test policy/invalidation |
| 68 | AS trả `active:false` nhưng RS chỉ check HTTP 200 | Test fail, chặn bypass |
| 69 | Tấn công bằng `token_type_hint=refresh_token` nhằm xin metadata RT | Caller authorization và minimization chặn |
| 70 | Token được lộ chỉ qua log, chưa có sender binding | Incident response xác định replay risk |
| 71 | Audit caller không có request ID | Test observability fail |
| 72 | Rate limit chặn RS hợp lệ do chia sẻ IP | Cân bằng fair quota theo identity |
| 73 | Introspection call dùng HTTP thay HTTPS | TLS policy từ chối |
| 74 | Caller gửi duplicate `Authorization`/conflicting credentials | Parser/auth policy từ chối ambiguity |
| 75 | AS/RS khôi phục sau outage | Không dùng cache stale tự động, xác minh mới |
| 76 | RS được tăng quyền introspection mà chưa audit | Governance test phát hiện permission drift |

**Yêu cầu âm tính quan trọng:** Trong các ca thất bại, assert **không có business handler side effect**, không trả dữ liệu bảo vệ, không leak raw token và không tạo một quyết định `ALLOW` do exception fallback.

## 32. Test tự động mẫu cho AS và RS

Các hàm dưới đây là **pseudocode TypeScript** của test harness, không phải thư viện chạy trực tiếp. Mục tiêu là diễn đạt bất biến.

### 32.1. Không công bố token cross-audience

```typescript
test("orders RS cannot introspect billing token metadata", async () => {
  const fx = await testHarness.createAS({
    requireCallerAuth: true,
    restrictTokenAudienceToCaller: true
  });

  const billingToken = await fx.issueOpaqueToken({
    audience: "billing-api",
    tenant: "tenant-b",
    scope: "billing:read"
  });

  const response = await fx.introspectAs("orders-rs", billingToken);

  expect(response.body.active).toBe(false);
  expect(response.body.sub).toBeUndefined();
  expect(response.body.scope).toBeUndefined();
  expect(response.body.aud).toBeUndefined();
  await fx.assertNoRawTokensInLogs();
});
```

**Expected `active:false` là chính sách giả định của fixture**. Một AS có thể có quy tắc response khác cho caller không được phép; invariant cốt lõi là **không để lộ metadata trái quyền**.

### 32.2. Không fail-open khi AS timeout

```typescript
test("RS denies resource if introspection is unavailable", async () => {
  const fx = await testHarness.createOrdersApi({
    issuer: "https://auth.test.example"
  });

  fx.introspection.stubTimeout();
  fx.introspectionCache.clear();

  const response = await fx.callOrdersApi({
    authorization: fx.sampleOpaqueToken
  });

  expect(response.status).toBe(503);
  expect(await fx.businessHandlerCallCount()).toBe(0);
  await fx.assertNoRawTokensInLogs();
});
```

### 32.3. Không chấp nhận `active:"false"`

```typescript
test("RS strictly parses active as boolean", async () => {
  const fx = await testHarness.createOrdersApi();
  fx.introspection.reply({
    active: "false",
    aud: "orders-api",
    scope: "orders:read"
  });

  const response = await fx.callOrdersApi({
    authorization: fx.sampleOpaqueToken
  });

  expect(response.status).not.toBe(200);
  expect(await fx.businessHandlerCallCount()).toBe(0);
});
```

### 32.4. Cache không vượt token expiration

```typescript
test("RS does not accept a token after exp even with old cache", async () => {
  const clock = testHarness.fakeClock(1000);
  const fx = await testHarness.createOrdersApi({ clock });

  fx.introspection.replyOnce({
    active: true,
    aud: "orders-api",
    scope: "orders:read",
    exp: 1005
  });

  clock.set(1001);
  await fx.callOrdersApi({ authorization: fx.token });

  clock.set(1005);
  const expired = await fx.callOrdersApi({
    authorization: fx.token
  });

  expect(expired.status).toBe(401);
  expect(await fx.businessHandlerCallCountAt(1005)).toBe(0);
});
```

**Không dùng test trên để khẳng định mọi AS bắt buộc trả `exp`.** Test áp dụng cho hợp đồng response có `exp` đáng tin cậy.

## 33. Incident response: phát hiện endpoint bị lạm dụng

Một tình huống: dashboard ghi nhận introspection traffic tăng gấp nhiều lần, chủ yếu là các token candidate khác nhau và `active:false`, bắt đầu sau khi một RS credential bị lộ.

### Giai đoạn 1 — Phân loại

1. Xác định **caller identity** đang gây lưu lượng, không suy chỉ từ IP.
2. Kiểm tra authentication failures, `active:false` ratio, token uniqueness (dùng fingerprint an toàn), `429`, DB saturation.
3. Phân biệt scan/token probing với **RS restart, cache cold start, lỗi client release**.
4. Xác định phạm vi issuer/tenant/RS có thể bị tiết lộ metadata.
5. Kiểm tra logs/APM có raw access token hoặc RS secret hay không.
6. Xác định từ lúc nào AS/RS đã có thể dùng trạng thái/cache không nhất quán.

### Giai đoạn 2 — Ngăn lạm dụng

1. Rate limit hoặc cô lập caller/workload nghi vấn **theo quyền và kế hoạch vận hành**.
2. Thu hồi/xoay **introspection credential** bị lộ, không phá mọi RS khác nếu có thể tránh.
3. Giới hạn truy cập endpoint qua network/service identity.
4. Bảo vệ DB pool/AS capacity và áp backpressure.
5. Nếu raw tokens bị rò, đánh giá revoke access/refresh tokens hoặc grants liên quan theo chính sách.
6. Không tắt caller authentication hoặc cho RS fail-open vì AS đang quá tải.

### Giai đoạn 3 — Xác minh và khôi phục

1. Kiểm thử credential cũ **không gọi introspection được**.
2. Xác minh legitimate RS với credential mới vẫn hoạt động.
3. Kiểm tra cross-RS/tenant query denial và metadata minimization.
4. Đo RS authentication dependency error/latency và cache correctness.
5. Kiểm tra việc revoke token đến RS sau TTL/invalidation; không tuyên bố tức thời.
6. Giữ forensic evidence có thời hạn và bảo vệ quyền; không sao chép raw token bừa bãi.
7. Sửa root cause: log leak, secret reuse, missing rate limiting, AS authorization hoặc parser bug.

### Hai playbook không nên nhầm

**Compromised RS introspection credential:** Cần thu hồi **credential để RS hỏi AS** và điều tra dữ liệu token/metadata bị xem.

**Compromised OAuth access token:** Cần cân nhắc thu hồi **token/grant** và phòng replay tại RS; không nhất thiết phải thu hồi mọi RS introspection credential.

Sự nhầm lẫn này có thể khiến hệ thống vừa không chặn đúng sự cố, vừa gây outage rộng.

## 34. Đánh giá rủi ro theo khả năng khai thác và hậu quả

Một bảng ưu tiên tham khảo (mức độ minh họa, cần chỉnh theo môi trường):

| Threat | Khả năng khi thiếu kiểm soát | Hậu quả | Ưu tiên |
|---|---|---|---|
| Anonymous introspection + metadata | Cao | Lộ token status/PII/scope | **P0** |
| Authenticated caller nhưng không có token-level ACL | Trung bình–cao | Cross-RS/tenant metadata leak | **P0** |
| RS fail-open khi AS timeout | Trung bình | Bypass authentication | **P0** |
| RS bỏ audience/scope | Trung bình | Cross-resource privilege escalation | **P0** |
| RS bỏ kiểm tra `cnf` | Trung bình | Sender-constrained token replay | **P0** |
| User-controlled introspection endpoint | Trung bình | SSRF/exfiltration/forged allow | **P0** |
| Introspection flood và DB scan | Cao | AS/RS outage, cascading failure | **P1** |
| Cache TTL quá dài, revocation trễ | Cao nếu cấu hình sai | Token bị thu hồi vẫn truy cập | **P1** |
| Raw tokens trong logs | Trung bình–cao | Credential theft/replay | **P0/P1** tùy phạm vi |
| Timing/response oracle còn sai biệt nhỏ | Phụ thuộc token entropy/rate limit | Thông tin trợ giúp probing | **P1/P2** |
| Monitoring thiếu correlation | Trung bình | Chậm phát hiện sự cố | **P1** |

**P0/P1/P2 không phải mức chuẩn của RFC.** Chúng là đề xuất ưu tiên triển khai, phải xét **threat actor, token lifetime, traffic, PII, regulatory requirement, business criticality và các kiểm soát đã có**.

### Residual risk cần ghi nhận

Ngay cả khi AS yêu cầu auth và trả metadata tối thiểu, vẫn có rủi ro:

- RS hợp pháp bị chiếm quyền có thể introspect các token **nằm trong quyền được cấp**.
- Token bị lộ tại client vẫn có thể bị replay nếu là bearer thuần và còn hiệu lực.
- Introspection cache dương tạo cửa sổ revocation lag theo chính sách.
- AS outage có thể làm RS **không cấp quyền hợp lệ**, gây giảm availability dù không fail-open.
- Insider có quyền admin/KMS/log rộng có thể vượt một số kiểm soát đơn lẻ.
- Traffic spike hợp lệ và lạm dụng có thể khó phân biệt tuyệt đối.

Ghi nhận những rủi ro này bằng **owner, SLO, kiểm soát bù trừ và incident plan**, không dùng câu “đã có OAuth nên an toàn”.

## 35. Checklist hardening introspection endpoint

### Authorization Server

- [ ] Endpoint introspection **không hỗ trợ anonymous**; caller authentication được bắt buộc.
- [ ] Mỗi RS có identity/credential riêng khi phù hợp và có rotation/emergency disable.
- [ ] AS kiểm tra caller **có quyền hỏi token cụ thể** theo issuer/audience/tenant.
- [ ] Metadata trả ra được **tối thiểu hóa** theo caller và quyền resource.
- [ ] Token inactive/unknown/không thuộc quyền không làm lộ PII hoặc trạng thái chi tiết.
- [ ] `token_type_hint` được xử lý như hint, không phải quyền.
- [ ] Parser giới hạn body/token length/field count, tránh ambiguous params.
- [ ] Token store lookup indexed theo fingerprint/HMAC khi phù hợp, không giữ raw token vô cớ.
- [ ] Token handle được sinh bằng CSPRNG với entropy đủ cao.
- [ ] Per-caller/global quotas, concurrency caps, bounded lookup và backpressure hoạt động.
- [ ] DB timeout/schema lỗi không tạo `active:true` giả; lỗi được phân loại riêng.
- [ ] Audit không có raw token, RS credential hoặc metadata PII thừa.
- [ ] Không có endpoint reporting/batch lách quyền introspection.

### Resource Server

- [ ] RS chọn **AS/issuer cố định tin cậy**, không gọi URL do user điều khiển.
- [ ] RS xác minh TLS, không tự chuyển bearer token khi redirect tới host khác.
- [ ] RS dùng **credential riêng** để introspect; không dùng client token làm credential AS.
- [ ] RS chỉ chấp nhận `active === true` với JSON/schema đúng.
- [ ] RS kiểm tra issuer, audience, scope, thời hạn, tenant và ACL.
- [ ] Sender-constrained token bắt buộc xác minh `cnf` và proof theo profile.
- [ ] Thiếu metadata bắt buộc thì fail closed, không tự cho quyền mặc định.
- [ ] Cache theo fingerprint và **caller/issuer/tenant/audience context** khi cần.
- [ ] Positive TTL hữu hạn, không vượt `exp`; không dùng stale để bypass AS outage.
- [ ] Không cache 5xx/timeout thành `active:false` đã được xác minh.
- [ ] Single-flight, retry có giới hạn, timeout và circuit breaker **không fail-open**.
- [ ] Middleware auth hoàn tất trước khi handler nghiệp vụ tạo side effect.
- [ ] Response API phân biệt 401 invalid token, 403 insufficient scope và lỗi phụ thuộc.
- [ ] Token và `Authorization` không lọt vào URL, logs, traces hoặc metric labels.

### Vận hành

- [ ] SLO cho AS latency/availability và RS revocation detection được công bố rõ.
- [ ] Có alert caller auth failure, cross-RS denial, flood, token scan, cache miss storm.
- [ ] Có test multi-region replication, issuer/tenant mixup, failover và timeout.
- [ ] Có incident playbook cho stolen RS credential, leaked access token và AS DoS.
- [ ] Có kiểm tra redaction và data retention trên tracing/APM/backup.
- [ ] Có security review khi thêm RS mới, scope/audience mới hoặc thay issuer.
- [ ] Không đánh đồng “AS trả 200” với “token active”.
- [ ] Không đánh đồng “caller đã xác thực” với “caller có quyền introspect mọi token”.

## 36. Câu hỏi tự kiểm tra

**1. Vì sao introspection endpoint không nên cho bất kỳ client Internet nào gửi token để kiểm tra?**

Vì endpoint có thể trở thành **token oracle** và nguồn tiết lộ `sub`, scope, audience, expiration. RFC 7662 yêu cầu xác thực caller; AS còn cần phân quyền token/context.

**2. Một RS có credential introspection hợp lệ. Có được đọc metadata token dành cho RS khác không?**

Không mặc định. **Authenticated không đồng nghĩa authorized**. AS nên hạn chế token-level introspection permission theo resource/audience/tenant; RS vẫn tự kiểm tra audience.

**3. Vì sao `active:false` không chắc chắn là token đã hết hạn?**

Token có thể không tồn tại, đã revoke, chưa được phép sử dụng hoặc caller không được quyền introspect. AS có thể không tiết lộ nguyên nhân.

**4. AS trả HTTP 200 với `{"active":false}`. RS có được cho phép vì response thành công không?**

Không. HTTP 200 chỉ nghĩa introspection request được xử lý thành công; token **không active**.

**5. Một response chứa `{"active":"false"}`. Nếu dùng JavaScript `if (response.active)` thì sao?**

Chuỗi `"false"` là truthy nên có nguy cơ cho phép. RS phải kiểm tra đúng boolean `active === true` và schema.

**6. Tại sao cache introspection chỉ key theo raw token có thể không an toàn?**

Vì raw token có thể rò qua logs/metrics và cache có thể nhầm giữa issuer, RS caller, tenant, audience/policy context. Cần fingerprint an toàn và phân vùng ngữ cảnh đúng.

**7. AS timeout, RS không có cache còn hạn. Có thể cho phép token để giữ availability không?**

Không. Đó là **unknown**, không có bằng chứng hợp lệ. RS fail closed và có thể trả lỗi phụ thuộc 503.

**8. Token bị revoke nhưng RS cache `active:true` 30 giây. Có thể bị chấp nhận tiếp không?**

Có thể trong cửa sổ cache theo policy. Cần TTL nhỏ/invalidation và đo độ trễ phát hiện thu hồi. Cache không được vượt `exp`.

**9. Bên gọi đặt `token_type_hint=refresh_token`. AS có nên coi caller được đọc metadata refresh token không?**

Không. Hint chỉ hỗ trợ lookup; authorization của caller phải xác minh độc lập với hint.

**10. Token có `scope=orders:read` nhưng audience là Billing API. Orders RS được cho phép không?**

Không. Scope không thay audience; RS phải kiểm tra token dành cho đúng resource.

**11. Token mTLS-bound có `active:true` nhưng client không có private key của certificate bound. RS có được phép bỏ qua proof không?**

Không. Bỏ proof biến sender-constrained token thành bearer thuần. RS phải kiểm tra binding theo profile.

**12. Một AS bị flood bằng các token random khác nhau. Negative cache có bảo vệ hoàn toàn không?**

Không. Mỗi token random là một key mới, tạo cache misses và eviction. Cần rate limit/quota, bounded lookup, resource budgets và observability.

**13. Client gửi header `X-Issuer` chỉ sang một AS giả và RS làm theo. Vì sao nguy hiểm?**

Có thể tạo SSRF, rò raw bearer token/RS credential hoặc khiến RS tin `active:true` giả. Endpoint introspection phải từ cấu hình tin cậy.

**14. Cần làm gì nếu introspection credential của một RS bị lộ?**

Thu hồi/xoay credential của RS, giới hạn/rà soát token-level introspection access, kiểm tra dữ liệu đã bị truy vấn, bảo vệ logs và xác nhận các RS hợp lệ vẫn hoạt động sau cutover.

## Ghi nhớ

**Introspection abuse là tập hợp các rủi ro khi một API xác minh token trở thành token oracle, nguồn rò metadata, điểm DoS hoặc đường bypass authorization.** Với **opaque access token**, RS cần introspection để biết trạng thái có thẩm quyền, nhưng endpoint này phải **xác thực và phân quyền caller**, giới hạn metadata, hạn chế token scanning, bảo vệ secret và có cơ chế chống quá tải.

**`active:true` không thay audience, scope, thời hạn, tenant, sender constraint hay ACL.** Không lấy issuer/URL AS từ request chưa được tin, không chấp nhận `active` sai kiểu, không dùng response HTTP 200 như quyết định quyền. Cache phải theo đúng ngữ cảnh và TTL, không kéo dài lifetime hay che mất revocation. Khi AS gặp sự cố, **không có bằng chứng hợp lệ thì fail closed**, đồng thời phân biệt **unknown** với **verified inactive** để vận hành chính xác.

**Tài liệu tham khảo:** [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707); [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705); [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700); [OWASP API Security Top 10](https://owasp.org/API-Security/).
