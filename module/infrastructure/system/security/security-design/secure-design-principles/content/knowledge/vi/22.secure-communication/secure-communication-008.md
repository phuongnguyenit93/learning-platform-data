# Bảo vệ metadata và header

## 1. Vì sao metadata và header là một phần của security design?

Khi hai thành phần trao đổi thông tin, phần đáng chú ý nhất thường là **body**: JSON gửi lên API, bản ghi được lấy từ database hay nội dung message trên queue. Tuy nhiên, **header và metadata** có thể quyết định yêu cầu được định tuyến tới đâu, ai được xem là người gọi, cache nào được sử dụng, token nào được chuyển tiếp và trace nào được ghi. Chúng không phải phần “phụ” vô hại.

Trong nền tảng học tập, một request xem điểm có thể mang:

- HTTP `Authorization` hoặc `Cookie` chứa thông tin dùng để xác thực.
- `Host` / `:authority` xác định host được yêu cầu; proxy có thể thêm `Forwarded`, `X-Forwarded-Host` và `X-Forwarded-Proto`.
- `X-Request-ID`, `traceparent`, `tracestate` hoặc `baggage` hỗ trợ liên kết log.
- `X-User-ID`, `X-Tenant-ID`, `X-Roles` do một gateway **có thể** tạo sau xác thực — hoặc do client tự giả mạo nếu luồng chưa được bảo vệ.
- `Cache-Control`, `Vary`, `Set-Cookie`, `Content-Security-Policy` trong response.
- gRPC metadata và message-broker headers khi request chuyển thành lời gọi nội bộ hoặc job bất đồng bộ.

Nếu backend tin `X-User-ID: teacher-17` chỉ vì tên trường có chữ “user”, một caller có thể tự nhận là giảng viên khác. Nếu hệ thống ghi `Authorization` vào tracing baggage, secret có thể xuất hiện ở nhiều service và kho log. Nếu cache trả response riêng tư mà không phân biệt quyền, dữ liệu của trường A có thể bị trả cho trường B.

**Bảo vệ metadata và header** nghĩa là: **xác định nguồn, phân loại mức nhạy cảm, chỉ cho phép các trường cần thiết, bảo toàn hoặc xác minh tính toàn vẹn khi đi qua trust boundary, và không biến dữ liệu caller-controlled thành thẩm quyền**.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt header giao thức, dữ liệu xác thực, metadata observability, thông tin định tuyến và các claim nghiệp vụ.
2. Nhận diện header do client kiểm soát và identity context thực sự đã được gateway, proxy hoặc workload runtime xác minh.
3. Thiết kế đường đi qua **client → edge → gateway → API → service/worker → database/broker** mà không tin nhầm header ở mỗi hop.
4. Bảo vệ `Authorization`, `Cookie`, `Set-Cookie`, trace context, tenant IDs, signed URLs và các header nhạy cảm khỏi log, cache và forwarding thừa.
5. Xử lý `Forwarded` / `X-Forwarded-*`, `Host` / `:authority`, duplicate headers, canonicalization và proxy parsing an toàn.
6. Thiết kế metadata cho HTTP, gRPC và event/message broker theo **least privilege, secure defaults, defense in depth** và **fail securely**.
7. Viết security objectives, negative/failure tests, chỉ số vận hành và checklist để review kiến trúc.

Bài thuộc chương **Secure communication** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`: vận dụng nguyên tắc thiết kế an toàn, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.

## 2. Tư duy đúng: header là dữ liệu, chưa chắc là bằng chứng

HTTP header là các trường tên/giá trị truyền kèm thông điệp HTTP. gRPC metadata và event headers có vai trò tương tự ở những giao thức khác. **Một tên field không bảo đảm nội dung đúng**, cũng không chứng minh ai đã tạo nó.

Xét hai request có cùng giá trị:

```http
GET /v1/grades/grade-42 HTTP/1.1
Host: grades.example.test
X-User-ID: teacher-17
X-Tenant-ID: school-A
```

**Tình huống A:** Gateway xác thực phiên, xóa các header user-controlled trùng tên, gắn context mới và chuyển qua một kết nối nội bộ được xác thực. Backend chỉ nhận từ gateway đã định danh, có guard theo resource.

**Tình huống B:** Client tự gửi cùng header tới một cổng backend trực tiếp; backend đọc `X-User-ID` mà không biết nguồn. Không có bằng chứng gì cho role/tenant.

Hai thông điệp trông giống nhau ở tầng ứng dụng, nhưng **tính đáng tin khác nhau hoàn toàn**.

### 2.1. Định nghĩa ba lớp

- **Transport properties:** TLS/mTLS, peer certificate, địa chỉ socket, proxy termination; bảo vệ một hop theo cấu hình.
- **Message metadata:** header, tracing IDs, user agent, route hints, nội dung claim; có thể do người gọi hoặc trung gian tạo, thay đổi.
- **Authorization evidence:** identity đã xác thực, delegation, policy decision, job record có thẩm quyền và trạng thái resource hiện hành.

Không được coi một trường của lớp thứ hai mặc nhiên bằng lớp thứ ba.

### 2.2. Security objective dưới dạng có thể kiểm thử

> **OBJ-HDR-01 – Nguồn danh tính:** Một user hoặc workload không thể đạt quyền cao hơn bằng cách tự gắn hoặc sửa `X-User-ID`, `X-Tenant-ID`, `X-Role`, `Forwarded` hoặc một trusted header khác.

> **OBJ-HDR-02 – Dữ liệu tối thiểu:** Token, cookie phiên, thông tin cá nhân và capability nhạy cảm không bị chuyển tiếp, ghi log, thêm vào trace/baggage hoặc event metadata ngoài mục đích đã phê duyệt.

> **OBJ-HDR-03 – Định tuyến xác định:** Host, scheme và client source được diễn giải từ nguồn đã xác minh và cấu hình proxy đúng; input mâu thuẫn không được làm đổi đích hoặc tạo URL phục hồi tài khoản sai host.

> **OBJ-HDR-04 – Quyền theo tài nguyên:** Một request đã xác thực qua mTLS/gateway vẫn phải được kiểm tra subject/action/resource/tenant trước khi truy cập dữ liệu hoặc tạo side effect.

> **OBJ-HDR-05 – Lỗi an toàn:** Khi header thiếu, mâu thuẫn, quá kích thước, không hợp lệ hoặc không thể xác minh nguồn, hệ thống không tự cấp `admin`, bỏ TLS hoặc dựa vào header fallback không đáng tin.

## 3. Phân loại metadata và header theo công dụng và rủi ro

| Loại | Ví dụ | Mức rủi ro điển hình | Quy tắc thiết kế |
| --- | --- | --- | --- |
| **Xác thực / credential** | `Authorization`, `Cookie`, API key, signed URL | Rất cao: có thể là bearer credential | Chỉ đến endpoint cần, không log, không đưa vào trace/event. |
| **Identity/authorization context** | `X-Verified-User`, `X-Tenant`, `X-Service-Identity` | Cao: nếu giả được có thể nâng quyền | Chỉ dùng sau khi chứng minh provenance; ưu tiên typed context nội bộ. |
| **Routing / origin** | `Host`, `:authority`, `Forwarded`, `X-Forwarded-Host` | Cao: đổi host, redirect, lựa chọn tenant hoặc route | Allowlist host, chỉ tin proxy được xác định, canonicalize/validate. |
| **Client origin / browser hints** | `Origin`, `Referer`, `Sec-Fetch-*` | Tùy use case: CSRF/CORS và nguồn request | Không coi là authentication; kết hợp session/CSRF policy. |
| **Tracing / correlation** | `traceparent`, `tracestate`, `baggage`, `X-Request-ID` | Có thể leak PII, ảnh hưởng chi phí observability | Giới hạn trường, kích thước, quyền và TTL/retention. |
| **Content / protocol** | `Content-Type`, `Content-Length`, `Transfer-Encoding`, `TE` | Lỗi parser/ambiguity, desync giữa proxy–backend | Parser chuẩn, giới hạn, chặn framing mâu thuẫn. |
| **Caching / representation** | `Cache-Control`, `Vary`, `ETag` | Dữ liệu riêng có thể vào shared cache | Policy cache theo mức nhạy cảm và identity. |
| **Response security** | `HSTS`, `CSP`, `X-Content-Type-Options`, `Referrer-Policy` | Giúp browser bảo vệ khi đúng ngữ cảnh | Cấu hình theo endpoint; không thay backend AuthZ. |
| **Service/broker metadata** | gRPC metadata, Kafka headers, event ID, tenant scope | Tạo confused deputy, sai audience | Xác thực workload, phân quyền job và broker/topic. |

**Mức nhạy cảm mang tính ngữ cảnh.** Một `request_id` có thể vô hại nếu ngẫu nhiên và không liên kết cá nhân, nhưng có thể là PII nếu nhúng email/hồ sơ. `tenant_id` có thể chỉ là routing hint, nhưng cũng có thể tiết lộ việc một tổ chức sử dụng dịch vụ nhạy cảm.

## 4. Data Flow Diagram: metadata đổi nguồn tin cậy ở đâu?

```mermaid
flowchart TD
    U["Browser / API client"]
    E["Edge / WAF / CDN"]
    G["Gateway: verify user / strip reserved headers"]
    S["Grade API: trusted request context / PEP"]
    P["Policy + relationships"]
    W["Export Worker"]
    Q[("Queue + message headers")]
    DB[("Grade DB")]
    OBS[("Logs / tracing")]
    O["External partner"]

    U -->|"raw headers, token, body"| E
    E -->|"forwarded request"| G
    G -->|"verified identity + bounded context"| S
    S -->|"subject/action/resource"| P
    S -->|"scoped query"| DB
    S -->|"authorized job + metadata tối thiểu"| Q
    Q --> W
    W -->|"validate job before effect"| DB
    S -.->|"redacted telemetry"| OBS
    W -.->|"redacted telemetry"| OBS
    S -->|"allowlisted egress headers"| O
```

Sơ đồ chỉ là **thiết kế mục tiêu**, không chứng minh cấu hình hiện tại đúng. Ở mỗi hop cần đặt câu hỏi:

1. Thành phần nào có thể **chèn, đổi, xóa hoặc lặp header**?
2. Kết nối phía trước/đằng sau là TLS/mTLS, plaintext có kiểm soát hay có direct-origin bypass?
3. Header nào được **tiếp nhận từ caller**, header nào **chỉ do hạ tầng đáng tin được phép tạo**?
4. Danh tính xác minh ở hop trước được chuyển thành application context thế nào?
5. Một header thừa có được chuyển sang partner, queue, cache, logs hoặc tracing không?
6. Nếu hop tiếp theo thiếu thông tin, xử lý **DENY/ERROR** hay tự suy quyền?

### 4.1. Boundary của metadata không trùng hoàn toàn với boundary của TLS

TLS bảo vệ application bytes giữa **hai TLS endpoints**. Proxy có thể terminate TLS, đọc/chỉnh header rồi mở một TLS connection mới. Vì vậy, `X-Verified-User` từ gateway không còn bằng chứng end-to-end chỉ vì browser → gateway dùng HTTPS. Phải bảo vệ **gateway → service** và đường mà backend chấp nhận context đó.

### 4.2. Khi service nhận request từ nhiều nguồn

Một service có thể có public ingress, internal gRPC, job executor và admin endpoint. Cùng một field `X-Tenant-ID` có thể có nguồn khác nhau. **Tách contracts theo entry point** hoặc chuẩn hóa thành verified context sau khi xác minh từng đường; không cho một raw header quyết định quyền trên mọi đường.

## 5. Quy tắc số một: kiểm soát provenance của identity headers

**Provenance** là bằng chứng một giá trị đến từ nguồn nào, đã được xác minh bằng cách nào và có thể bị sửa ở những hop nào.

### 5.1. Anti-pattern: header “trusted” do caller tự gửi

```python
# Pseudocode CÓ LỖ HỔNG, chỉ dùng nhận diện.
def publish_grades(request):
    if request.headers.get("X-User-Role") == "teacher":
        tenant = request.headers["X-Tenant-ID"]
        return database.publish_for_tenant(tenant)
    raise Forbidden()
```

Một caller có thể tự gửi `X-User-Role: teacher` nếu service không phân biệt header gốc và context tạo bởi thành phần tin cậy. Cả khi role là thật, nó cũng **không chứng minh quyền công bố bảng điểm cụ thể**.

### 5.2. Quy trình tin cậy có thứ tự

1. **Ingress** coi toàn bộ header đến từ mạng không đáng tin là dữ liệu caller-controlled, kể cả những tên bắt đầu bằng `X-Internal` hay `X-Verified`.
2. **Gateway** xác minh session/token của user, issuer/audience/lifetime và các yêu cầu phù hợp.
3. Gateway **loại bỏ/không cho chuyển tiếp** những reserved identity headers do caller gửi và tạo lại verified context theo hợp đồng.
4. **Backend** chỉ tiếp nhận context qua channel đã bảo vệ, gắn với peer gateway/workload hợp lệ; phải chặn đường kết nối trực tiếp có thể tự khai.
5. Backend thực hiện **resource authorization** theo action, tenant, quan hệ và state tại nguồn có thẩm quyền.
6. Với worker, identity có thể đến từ workload certificate/token, còn user authority đến từ **job/delegation** đáng tin, không phải event header tùy ý.

### 5.3. Typed context tốt hơn truyền raw string

```python
# Pseudocode: constructor/factory phải nằm ở lớp được kiểm soát.
@dataclass(frozen=True)
class VerifiedRequestContext:
    principal_id: str
    principal_kind: str      # user | workload
    active_tenant: str | None
    issuer: str
    authentication_method: str

def authorize_grade_read(ctx: VerifiedRequestContext, grade_id: str):
    grade = grade_store.load_for_tenant(grade_id, ctx.active_tenant)
    if grade is None:
        raise NotFound()
    if policy.decide(ctx, "grades:read", grade) != "ALLOW":
        raise Forbidden()
    return grade_view.only_authorized_fields(ctx, grade)
```

**Giới hạn:** dataclass và type annotation không tự an toàn nếu mọi module đều có thể tạo `VerifiedRequestContext` từ JSON. Không deserialize untrusted metadata trực tiếp thành object `Verified...`; có **controlled factory + runtime verification** và kiểm thử bypass.

### 5.4. Identity của workload khác identity của người dùng

mTLS có thể xác thực `grade-api-prod` là service đang gọi. Điều đó **không nói giảng viên U có quyền đọc hồ sơ student B**. Một service phải phân biệt immediate caller, initiating actor, delegation và execution identity của database/KMS.

## 6. `Forwarded` và `X-Forwarded-*`: chỉ tin đúng proxy chain

Các header như `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto` và `X-Forwarded-Host` thường diễn đạt thông tin request ở lớp trước proxy. Chúng hữu ích vì backend có thể không trực tiếp thấy IP, scheme và host gốc.

Tuy nhiên, **client cũng có thể tự gửi những header này**. Nếu backend lấy `X-Forwarded-For` đầu tiên rồi coi đó là “IP thật”, caller có thể ảnh hưởng rate limiting, allowlist hoặc audit.

### 6.1. Mô hình nhiều proxy

```text
User → CDN → Load Balancer → API Gateway → Grade API

Request có thể đi qua nhiều lần thêm/sửa:
  Forwarded: for=...;proto=https;host=...
  X-Forwarded-For: <client>, <proxy-1>, ...
  X-Forwarded-Proto: https
```

Các thành phần khác nhau có thể **append, overwrite hoặc strip** các trường theo cấu hình. Không có một phép “lấy field đầu tiên” đúng cho mọi hạ tầng. Cần định nghĩa **trusted proxy chain và hành vi của từng hop**, rồi chỉ diễn giải thông tin có provenance đáng tin.

### 6.2. Quy tắc thực tế

- Chỉ tin forwarded metadata khi **request đến từ proxy được phép** qua boundary đã bảo vệ.
- Tại edge tin cậy đầu tiên, xác định và xử lý header do client tự khai theo chính sách: strip/replace/append có kiểm soát.
- Thống nhất sử dụng `Forwarded` hay `X-Forwarded-*`, tránh diễn giải hai nguồn mâu thuẫn thành hai kết quả quyền khác nhau.
- Xác định rõ IP nào là **remote peer**, IP nào là **reported client IP**; không đồng nhất chúng.
- Dùng thư viện/middleware có cấu hình trusted proxies phù hợp; review khi CDN/load balancer thay đổi.
- Rate limit có thể dùng IP được xác minh như một tín hiệu, nhưng **IP không thay authentication/authorization**.
- Log trường đã canonicalize để điều tra, không log chuỗi proxy raw không giới hạn.

### 6.3. Anti-pattern

```python
# Pseudocode CÓ LỖ HỔNG.
claimed_ip = request.headers["X-Forwarded-For"].split(",")[0]
if claimed_ip in ADMIN_IP_ALLOWLIST:
    allow_admin_action()
```

IP báo cáo từ một field caller có thể tác động không phải bằng chứng người gọi có quyền admin. **Cả trường hợp IP thật thuộc allowlist cũng không tự cho quyền trên mọi tài nguyên**.

### 6.4. Chênh lệch scheme và yêu cầu HTTPS

Backend đôi khi dựa `X-Forwarded-Proto` để biết người dùng truy cập HTTPS, sinh redirect hoặc cookie. Nếu tin trường đó từ caller, hệ thống có thể tạo URL `http://` hoặc thiết lập cookie/redirect sai. Hãy cấu hình expected external scheme từ gateway/trusted proxy, kiểm tra header có nguồn và không tự tắt HTTPS policy khi thiếu thông tin.

## 7. `Host`, `:authority` và rủi ro host header injection

`Host` của HTTP/1.1, `:authority` trong HTTP/2/3 và proxy forwarding có thể ảnh hưởng **routing, virtual host, phát sinh absolute URLs, password-reset links, tenant resolution và callback destinations**.

### 7.1. Lỗi sinh liên kết từ host do caller điều khiển

```python
# Pseudocode CÓ NGUY CƠ.
def send_password_reset(request, account):
    link = "https://" + request.headers["Host"] + "/reset?token=" + issue_token(account)
    mail.send(account.email, link)
```

Nếu Host bị caller điều khiển và không được allowlist, email có thể chứa đường dẫn tới domain không mong muốn. Khi user theo link, token có thể bị đưa tới domain ấy. Đây là một ví dụ **host-header poisoning**; mức ảnh hưởng tùy routing và các kiểm soát khác.

### 7.2. Thiết kế an toàn hơn

```python
# Pseudocode: origin lấy từ cấu hình được quản trị.
def password_reset_url(account, reset_ref):
    origin = public_origins.for_tenant_verified(account.tenant_id)
    assert origin in APPROVED_PUBLIC_ORIGINS
    return safe_url_join(origin, "/reset", {"ref": reset_ref})
```

Cấu hình public origin cần được quản trị và ràng buộc tenant **từ account/backend**, không từ một `tenant_id` caller tự khai.

### 7.3. Check tại nhiều tầng

- Edge/gateway chỉ nhận những hostnames được phục vụ; unexpected Host/`:authority` bị từ chối hoặc định tuyến theo quy tắc rõ.
- Reverse proxy không chấp nhận mâu thuẫn giữa các biến thể host làm thay đổi vhost.
- Backend không dùng raw Host để quyết định tenant hoặc tạo URL nhạy cảm.
- Cấu hình reset links, OAuth redirect destinations, webhook callbacks và email URLs dựa trên **allowlist/mapping có thẩm quyền**.
- SNI dùng trong TLS routing có thể khác HTTP Host/`:authority`; **SNI không tự chứng minh Host hợp lệ**. Review chính sách khi các lớp dùng hai nguồn khác nhau.
- Nếu nhiều host là hợp lệ, policy vẫn phải ràng buộc host → tenant/service đúng phạm vi.

## 8. `Authorization`, API keys và cookie: tối thiểu hóa secret đang truyền

Một số header chứa **bearer credentials**: bên sở hữu giá trị có thể thực hiện hành động trong phạm vi được cấp, không cần chứng minh lại mục đích của từng request. Vì vậy chúng cần bảo vệ **trên đường truyền, khi xử lý và trong telemetry**.

### 8.1. Trường thường nhạy cảm

- `Authorization: Bearer ...` và `Proxy-Authorization`.
- `Cookie` chứa session ID hoặc các token xác thực.
- `Set-Cookie` trong response.
- API key đặt trong header riêng theo hợp đồng.
- Một số `Location` redirects hoặc URL chứa signed query parameters.
- Header ủy quyền tới đối tác, trace metadata có token bị copy nhầm.

### 8.2. Không forward `Authorization` vô điều kiện

```python
# Pseudocode CÓ LỖ HỔNG.
def call_partner(incoming_request):
    return http.post(
        PARTNER_URL,
        headers=incoming_request.headers,  # Copy toàn bộ headers!
        json={"action": "notify"},
    )
```

Lỗi này có thể chuyển **user token nội bộ**, session cookie, tenant context, `Host` hoặc debug metadata tới đối tác không phải audience của token. Thay bằng **allowlist outbound headers**, tạo credential dành đúng đối tác/scopes và định nghĩa policy egress rõ.

```python
# Pseudocode: tạo outbound request theo contract riêng.
def call_partner(order, partner_client):
    return partner_client.post(
        "/v1/notify",
        headers={
            "Content-Type": "application/json",
            "X-Request-ID": safe_correlation_id(),
        },
        json=notification_projection(order),
    )
    # Credential partner riêng được client/transport áp theo policy.
```

### 8.3. Cookie session cần flags và scope

Với cookie dùng cho web authentication, cân nhắc `Secure`, `HttpOnly`, `SameSite`, hạn, `Path` và `Domain` phù hợp; cookie dành cho một application không nên bị gửi rộng tới tất cả subdomains khi không cần. Các flags giúp hạn chế một số đường lộ/lạm dụng **nhưng không thay** CSRF protection, XSS mitigation hay server-side authorization.

```http
Set-Cookie: __Host-session=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

Đây là cấu hình **minh họa**. Tiền tố `__Host-` có những điều kiện cụ thể (ví dụ Secure, Path=/ và không đặt Domain) trong các browser hỗ trợ; `SameSite=Lax` không phù hợp cho mọi workflow và không phải giải pháp CSRF đầy đủ. Không đưa giá trị session thực vào bài học, log hoặc trace.

### 8.4. Không đặt token trong URL hoặc trace

URL có thể vào browser history, server access logs, proxy logs và `Referer`. Nếu một workflow phải dùng link có quyền, giới hạn TTL, audience, khả năng sử dụng lại, scope và tránh đưa token qua những kênh không cần. Với nội bộ, ưu tiên authorization trong header/cơ chế identity phù hợp thay vì query string chứa access token.

## 9. `Origin`, `Referer`, CORS, CSRF và Fetch Metadata

Những header có nguồn từ browser giúp ứng dụng triển khai một số chính sách, nhưng **không được dùng làm danh tính người dùng**.

### 9.1. CORS giải quyết điều gì?

**Cross-Origin Resource Sharing (CORS)** là cơ chế do browser thực thi để kiểm soát JavaScript thuộc origin nào được đọc một số response cross-origin. Nó **không thay server-side authentication hoặc authorization**, và không ngăn mọi non-browser client gửi request tới endpoint.

- `Access-Control-Allow-Origin` phải theo origin được cho phép, không phản chiếu tùy ý mọi giá trị trong các trường hợp nhạy cảm.
- Khi dùng credentials, chính sách phải tương thích với cơ chế browser và danh sách origin cụ thể; không giả định `*` là một cách cho phép an toàn mọi credentialed origin.
- `Access-Control-Allow-Credentials` và preflight ảnh hưởng cách browser gửi/đọc requests, không tự xác minh quyền người dùng trên object.
- `Access-Control-Expose-Headers` làm một số response headers có thể đọc bởi JavaScript cross-origin được phép; hạn chế trường nhạy cảm.

### 9.2. CSRF là bài toán khác

Một browser có thể tự gửi cookie phiên trong request tới ứng dụng ở những điều kiện nhất định. **CSRF** xảy ra khi một website không đáng tin khiến browser của user gửi một hành động thay user mà ứng dụng không nhận diện đúng ý định.

Phòng vệ có thể gồm token chống CSRF, `SameSite` phù hợp, kiểm `Origin`/`Referer` trên những loại request cần, và không thực hiện side effect qua `GET`. Tuy nhiên, `Origin` không phải là identity: client không phải browser có thể tự tạo trường này, và có tình huống header không có mặt.

### 9.3. `Sec-Fetch-*` là tín hiệu bổ sung

Các header Fetch Metadata như `Sec-Fetch-Site`, `Sec-Fetch-Mode` có thể hỗ trợ chính sách browser request context. Chúng không thay authentication; không phải mọi client/phiên đều có chúng. Một API quan trọng không nên trở thành “cho phép admin” chỉ vì field có giá trị thuận lợi.

### 9.4. `Referer` có thể làm lộ thông tin

Khi trang chứa thông tin nhạy cảm dẫn đến trang/asset khác, `Referer` có thể tiết lộ URL trước đó tùy browser và chính sách. Dùng `Referrer-Policy` phù hợp (ví dụ `no-referrer` với trang đặc biệt nhạy cảm) và **tránh token/PII trong URL ngay từ đầu**.

## 10. Tracing metadata: `traceparent`, `tracestate` và `baggage`

Hệ thống phân tán dùng trace context để liên kết các bước của một request. Một request đi qua `Grade API → Policy Service → Database` có thể mang trace ID và các giá trị correlation.

### 10.1. Trace context không phải authority

`traceparent` có thể giúp nối trace của request, nhưng **không chứng minh người dùng hay workload được phép**. Một caller có thể ảnh hưởng trace context đầu vào; không dùng trace ID như user session, job approval hoặc tenant membership.

### 10.2. Rủi ro từ baggage

Baggage cho phép truyền các cặp key/value xuyên service boundary. Nếu một nhóm tùy tiện thêm:

```text
baggage: user_email=learner@example.test,access_token=SECRET,tenant=school-A
```

thông tin ấy có thể xuất hiện ở nhiều service, APM vendor, debug logs hoặc bên thứ ba. Hạn chế propagation theo allowlist; **không đưa secret, raw PII hoặc quyền điều khiển nghiệp vụ** vào baggage.

### 10.3. Hợp đồng tracing an toàn hơn

- Dùng opaque/khó liên kết trực tiếp request IDs thay vì nhúng email, student ID hay access token.
- Validate định dạng/kích thước và giới hạn cardinality, tránh kẻ gọi tạo dữ liệu tracing vô hạn.
- Chỉ cho các baggage keys thật sự cần; cân nhắc strip ở ingress/egress và boundary đối tác.
- Không copy `Authorization`, `Cookie`, `Set-Cookie` hoặc raw response headers vào span attributes.
- Tracing sampling, export và retention phải dựa trên classification của dữ liệu; service không nên dùng debug mode toàn payload lâu dài.
- Tracing context không được ảnh hưởng quyết định AuthZ, tenancy hay storage shard dựa vào giá trị tự khai.

### 10.4. Correlation ID từ client

Một `X-Request-ID` do client gửi có thể hữu ích trong troubleshooting, nhưng phải kiểm chiều dài/ký tự và xử lý trùng. Có thể tạo **server request ID mới** và lưu client-provided ID như một attribute không đáng tin được chuẩn hóa. Đừng dùng request ID làm credential chống replay nếu nó do caller tự chọn.

## 11. gRPC metadata và HTTP/2: bảo vệ tương đương REST

gRPC truyền metadata dưới dạng HTTP/2 headers/trailers. Metadata có thể mang `authorization`, trace context, deadline hoặc các trường application-specific. **Cơ chế framing khác REST không làm metadata đáng tin hơn.**

### 11.1. Những rủi ro hay gặp

- Interceptor xác thực workload nhưng handler dùng `x-tenant-id` từ request metadata như scope đã được cấp quyền.
- Client gửi `x-admin=true`; callee gRPC dùng làm điều kiện đặc quyền.
- Service A forward toàn bộ metadata sang B, làm lộ token có audience chỉ dành cho A.
- Trailer chứa chi tiết lỗi/PII hoặc debug SQL không cần thiết.
- gRPC binary metadata `-bin` chứa payload nhạy cảm rồi bị ghi log dưới dạng bytes/base64.
- Streaming RPC giữ kết nối lâu; quyền hoặc job state có thể thay đổi trong khi stream còn mở.

### 11.2. Cấu trúc thiết kế hợp lý

```text
Incoming gRPC:
  Transport credential -> verified workload identity
  Auth metadata -> validate intended audience/issuer/lifetime
  RPC name -> explicit action permission
  Message/resource -> validate authoritative tenant/ownership/state

Application context:
  VerifiedCaller (not raw metadata)
  AuthorizedScope (scoped to action and resource)

Outgoing gRPC:
  New metadata allowlist for callee audience
  Scoped delegation/credential if necessary
  Safe trace/correlation only
```

### 11.3. ASCII và binary metadata

Một số gRPC metadata keys dành cho giá trị nhị phân có hậu tố `-bin`. **Encoding không đồng nghĩa encryption hay authorization**. Kiểm soát dữ liệu nhạy cảm, size bounds, validation và log redaction ở cả metadata thường và binary metadata. Một trailer cũng có thể tiết lộ chi tiết không nên trả caller.

### 11.4. HTTP/2 và HTTP/3 pseudo-headers

HTTP/2/3 sử dụng những pseudo-headers như `:method`, `:scheme`, `:authority`, `:path` theo quy tắc giao thức. Khi reverse proxy chuyển đổi giữa HTTP/1.1 và HTTP/2/3, phải xử lý **host/authority, header names, duplicate semantics và message framing** thống nhất. Một ứng dụng không được tự tin `:authority` đúng nếu proxy ở hop trước chấp nhận Host mâu thuẫn không được kiểm soát.

## 12. Event và broker headers: transport xác thực không làm message có quyền

Message broker như Kafka, RabbitMQ hoặc cloud pub/sub có metadata riêng: headers, attributes, routing keys, producer tags, trace context. Producer có thể đã dùng mTLS để kết nối broker; điều đó xác thực **producer ở hop broker** theo cấu hình, nhưng không tự chứng minh mọi field trong message là fact/approval có quyền.

### 12.1. Event headers cần tối thiểu

```json
{
  "event_type": "GradeBatchPublished",
  "event_id": "evt-example-83",
  "schema_version": "1",
  "aggregate_ref": "batch-18",
  "aggregate_version": "7"
}
```

Đây là **mô hình metadata**; cách một broker thể hiện headers có thể khác JSON. Ngay cả `aggregate_ref` cũng có thể nhạy cảm theo ngữ cảnh, nên cần xác định audience và quyền subscribe.

### 12.2. Đừng lấy quyền từ message header

```text
Dangerous message attributes:
  x-user-role: admin
  x-approved: true
  x-tenant-id: school-B
  x-producer: trusted-service

Safer execution:
  authenticate consumer workload
  load authoritative job by job_id
  validate action, tenant, scope, state, revision, expiry
  enforce DB/KMS permissions
  use idempotency and audit.
```

Event ID, tenant header hay producer label **không phải JWT được xác minh**, cũng không phải business authorization. Worker không được tin `approved=true` chỉ vì message từ topic “internal”.

### 12.3. Broker ACL và tenant isolation

Giới hạn principal nào được publish/subscribe từng topic/queue. Nếu consumer tenant A **không được nhìn thấy dữ liệu B**, không đủ chỉ để consumer A nhận toàn bộ event rồi tự filter B trong code. Cần delivery/topic/bridge/authorization boundary phù hợp, cộng với payload minimization.

### 12.4. DLQ, retry và replay

Dead-letter queue, archive hoặc log của worker có thể lưu **cả headers và body**. Không đưa token/signed URL hoặc nội dung riêng tư vào metadata chỉ vì “broker xử lý nội bộ”. Khi re-drive, kiểm lại trạng thái/ủy quyền job nếu policy yêu cầu; message đã được ký/xác thực trong quá khứ không tự có quyền thực hiện side effect ở hiện tại.

## 13. Header normalization, duplicate fields và parser ambiguity

Một trong những rủi ro khó thấy nhất là **hai thành phần diễn giải cùng bộ header theo cách khác nhau**. Proxy, WAF, framework, HTTP/1.1–HTTP/2 gateways và backend có thể có quy tắc xử lý trường trùng hoặc message framing khác nhau.

### 13.1. Những trường hợp cần cảnh giác

- Hai trường `Authorization` khác nhau; proxy kiểm tra một giá trị, backend dùng giá trị còn lại.
- `Host` và `:authority` hoặc `X-Forwarded-Host` mâu thuẫn.
- Header tên giống nhau nhưng khác chữ hoa/thường; HTTP field names vốn **không phân biệt hoa/thường**.
- Nhiều `Content-Length` hoặc mâu thuẫn giữa `Content-Length` và `Transfer-Encoding`.
- Proxy và backend khác nhau về cách xử lý whitespace, line folding lỗi thời hoặc ký tự không hợp lệ.
- Một intermediary tự chuyển đổi header hop-by-hop thành end-to-end.
- `Connection` hoặc các control fields có thể làm proxy loại/diễn giải header không như ứng dụng dự kiến.

### 13.2. Lỗi desynchronization / request smuggling ở mức thiết kế

Nếu proxy nhận một request với framing A nhưng backend diễn giải thành framing B, chúng có thể **bất đồng về vị trí kết thúc request**. Hậu quả tùy stack có thể gồm trộn request/response, đi vòng guard hoặc làm ảnh hưởng request của người khác.

**Cách phòng vệ tổng quát:**

1. Dùng proxy/framework/TLS/HTTP parsers được duy trì và cấu hình nhất quán.
2. Từ chối request có framing mâu thuẫn, header bất hợp lệ hoặc giá trị credential trùng không được contract cho phép.
3. Chuẩn hóa một lần ở boundary tin cậy, không cho các tầng tự lựa chọn các biến thể mâu thuẫn.
4. Giới hạn header count, length, total bytes và xử lý timeout để giảm lạm dụng tài nguyên.
5. Test thực tế qua **mọi protocol conversion hop**; một unit test ở controller chưa đủ.
6. Không tự tạo parser HTTP dựa vào `split("\r\n")` cho request không đáng tin.
7. Cập nhật stack và kiểm tra advisories liên quan đến request desync theo vòng quản lý rủi ro.

Bài học này tập trung **nhận diện và khắc phục**, không cần chế tạo request smuggling payload để vận hành an toàn.

### 13.3. Không nối tùy ý duplicate credentials

Nhiều header có ngữ nghĩa kết hợp khác nhau theo giao thức. Một framework tự “join tất cả header values bằng dấu phẩy” có thể làm `Authorization`, `Cookie`, `Set-Cookie` hoặc các field đặc biệt bị diễn giải sai. Dùng parser chuẩn cho từng trường, quy định **reject on ambiguity** khi identity/routing có mâu thuẫn.

## 14. Hop-by-hop và end-to-end headers: không forward mù quáng

Trong HTTP/1.1, một số field liên quan trực tiếp đến kết nối và intermediary (hop-by-hop); các trường khác có thể có ý nghĩa xuyên nhiều hop. Khi dùng proxy, **không phải mọi request header đều được chuyển tiếp nguyên vẹn**.

### 14.1. Những điểm cần hiểu

- `Connection` mô tả các connection-specific options theo HTTP/1.1; một proxy phải tuân thủ quy tắc xử lý các trường được chỉ ra.
- `Transfer-Encoding`, `TE`, `Upgrade` và những trường liên quan framing cần do HTTP stack xử lý đúng, không đưa trực tiếp vào application metadata.
- HTTP/2 không dùng `Connection` theo cách của HTTP/1.1; protocol conversion phải tuân thủ các quy tắc tương ứng.
- `Authorization` dù có thể được chuyển trong những tình huống cụ thể, **không có nghĩa luôn nên forwarded** tới bất kỳ upstream nào.
- Response `Set-Cookie`, `Location`, `Cache-Control` có tác động tới browser và CDN, cần hợp đồng riêng.

### 14.2. Mẫu thiết kế outbound headers

```python
# Pseudocode: xây outbound metadata từ hợp đồng đích.
def build_enrollment_headers(request_context):
    return {
        "X-Request-ID": safe_request_id(request_context),
        "Traceparent": safe_trace_context(request_context),
        # Credential workload / scoped delegation của Enrollment
        # được transport hoặc identity client cấp riêng.
    }
```

Không nên làm `headers = incoming_headers.copy()` rồi chỉ xóa `Authorization` vì có thể còn `Cookie`, `X-User-ID`, `X-Forwarded-Host`, `baggage` hoặc signed capability trong trường khác. **Allowlist tốt hơn blocklist không đầy đủ** cho biên ra ngoài.

## 15. Response security headers: bảo vệ browser, không thay quyền backend

Một số header response giúp browser áp các kiểm soát bổ sung. Chúng là phần quan trọng của secure communication nhưng **không sửa lỗi server-side authorization**.

| Response header | Vai trò chính | Điều cần nhớ |
| --- | --- | --- |
| `Strict-Transport-Security` | Yêu cầu browser dùng HTTPS với host trong thời hạn theo chính sách | Cấu hình HTTPS đúng trước; `includeSubDomains` ảnh hưởng toàn bộ subdomains. |
| `Content-Security-Policy` | Giới hạn nguồn script, frame và nội dung theo policy được khai báo | Không thay fix XSS và không tự kiểm quyền theo record. |
| `X-Content-Type-Options: nosniff` | Hạn chế MIME sniffing cho một số tài nguyên | Cần gửi Content-Type đúng; không thay input validation. |
| `Referrer-Policy` | Giới hạn thông tin `Referer` gửi tới đích | Tránh đưa token/PII vào URL dù đã có policy. |
| `Permissions-Policy` | Hạn chế một số browser capabilities | Không phải access control của backend. |
| `X-Frame-Options` / CSP `frame-ancestors` | Giảm một số rủi ro framing/clickjacking | Chọn chính sách phù hợp; CSP có khả năng biểu đạt rộng hơn ở browser hỗ trợ. |
| `Cache-Control` | Chỉ đạo caching của browser/proxy | Phải phù hợp tính riêng tư và các cache trong kiến trúc. |
| `Set-Cookie` flags | Giới hạn scope/cách cookie được gửi/đọc | Không tự ngăn mọi CSRF/XSS hoặc nâng quyền. |
| CORS headers | Điều khiển quyền browser JS đọc cross-origin response | Không xác thực caller hoặc thay AuthZ. |

### 15.1. Ví dụ response chứa hồ sơ riêng tư

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
Content-Security-Policy: default-src 'none'
```

Ví dụ mang tính minh họa và cần điều chỉnh theo response thật. `CSP` chủ yếu hữu ích với tài liệu/trình duyệt trong những ngữ cảnh phù hợp; không phải mọi JSON response cần cùng policy.

### 15.2. HSTS không tự giải quyết mọi hop

HSTS là chính sách phía browser cho host được truy cập, không đảm bảo kết nối **gateway → backend**, service mesh, broker hoặc database đều dùng TLS. Mỗi hop phải được review riêng.

### 15.3. Tránh lộ thông tin ở error headers

Lỗi authentication có thể cần `WWW-Authenticate` theo giao thức, nhưng thông tin trả không nên lộ secret, raw token, SQL query, stack trace hoặc nội dung resource ngoài quyền. Header phản hồi cũng là **đầu ra đi qua trust boundary**.

## 16. Cache, `Vary` và rủi ro trộn response của nhiều user/tenant

Cache có thể tồn tại ở browser, reverse proxy, CDN, API gateway, service cache hoặc shared storage. **Metadata điều khiển cache** có thể dẫn tới lộ dữ liệu nếu cache key và policy không tính đến user/tenant/permission.

### 16.1. Một tình huống sai

1. User A đăng nhập và gọi `GET /v1/grades/42`.
2. Backend trả điểm cá nhân A cùng header cho phép shared cache lưu.
3. Cache key chỉ gồm URL `/v1/grades/42`.
4. User B yêu cầu cùng URL và nhận response đã cache.

TLS và token của B có thể hoàn toàn hợp lệ, nhưng **authorization theo resource không được bảo vệ tại điểm trả cache hit**.

### 16.2. Hướng bảo vệ

- Với dữ liệu cực kỳ nhạy cảm hoặc không cần cache, dùng chính sách cache phù hợp như `Cache-Control: no-store` và cấu hình CDN/proxy tuân thủ.
- Nếu cần cache, xác định **cache key và scope** theo identity/tenant/action/field-level visibility và invalidation; tránh lưu response cá nhân trong cache chia sẻ không được kiểm soát.
- `Vary` hỗ trợ chỉ đạo cache phân biệt representation theo request fields trong phạm vi semantics, **không thay một mô hình authorization** và không tự khắc phục CDN cấu hình sai.
- Không làm public một response private chỉ vì request có `Authorization` nhưng cache policy khác mong đợi.
- Cache quyết định quyền `ALLOW` phải ràng buộc subject, action, resource, tenant, relevant context, expiry/version và revocation semantics.
- Kiểm CDN error caching, redirect, signed response, compression variants và status code được cache.

### 16.3. Cache-Control và quyền thu hồi

Khi user mất quyền, một cached response đã được gửi tới client không thể “lấy lại” bằng việc đổi policy server. Thiết kế dữ liệu nhạy cảm cần nhận thức về **bản sao sau khi chia sẻ**; giảm thời gian/scope cache và giới hạn dữ liệu trả ngay từ đầu.

## 17. Webhook signatures và signed metadata: bảo vệ integrity khác mTLS

Khi nhận webhook từ một đối tác, không phải lúc nào có thể dùng mTLS; một số tích hợp dùng **HMAC hoặc chữ ký bất đối xứng** trên payload và metadata được xác định rõ.

### 17.1. Tư tưởng xác minh

```text
Webhook request:
  event_id
  timestamp
  signature over defined raw bytes / canonical representation
  body

Receiver:
  identify trusted sender / key
  validate timestamp/window and event_id replay policy
  verify signature with appropriate algorithm and key
  enforce message type, tenant, action, resource policy
  process idempotently.
```

### 17.2. Ví dụ pseudocode

```python
# Pseudocode: format signature và signing input phải theo hợp đồng đối tác.
def verify_partner_webhook(request):
    sender = trusted_partner_config.resolve_endpoint(request.route)
    timestamp = parse_bounded_timestamp(request.headers["X-Event-Time"])
    event_id = parse_bounded_id(request.headers["X-Event-ID"])
    signature = parse_signature(request.headers["X-Event-Signature"])

    signed_input = partner_protocol.canonical_input(
        timestamp=timestamp,
        event_id=event_id,
        raw_body=request.raw_body,
    )

    expected = hmac_digest(sender.secret, signed_input)
    if not constant_time_equal(expected, signature):
        raise Unauthorized()
    if replay_guard.already_processed_or_outside_window(event_id, timestamp):
        raise Conflict()

    message = parse_and_validate(request.raw_body)
    return authorize_event_scope(sender, message)
```

Đây là **mẫu tư duy**, không phải protocol chung cho mọi webhook. Đầu nhận phải sử dụng **đúng signing scheme do hai bên thống nhất**; không tự canonicalize JSON khác bên phát nếu chữ ký tính trên raw bytes. Có thể phải hỗ trợ rotation nhiều keys trong thời gian chồng lấp, nhưng tránh thử tất cả keys toàn hệ thống mà không giới hạn sender.

### 17.3. Chữ ký hợp lệ chưa phải business authorization

HMAC chứng minh message phù hợp khóa đã chia sẻ trong giới hạn threat model. Nhưng một partner được phép gửi `PaymentSucceeded` không tự được phép đổi role quản trị, truy cập tenant khác hoặc kích hoạt operation không thuộc hợp đồng. **Kiểm identity/source, event type, action, resource và replay/expiry** độc lập với cryptographic verification.

### 17.4. Không đặt toàn bộ quyền vào một header

Một field `X-Signed-User` hoặc `X-Approved` không tự đáng tin chỉ vì có signature string khác bên cạnh. Chỉ sử dụng khi chính **nội dung quan trọng được bảo vệ bằng chữ ký**, khóa có quyền cấp claim, scope/audience và thời hạn phù hợp; cách canonicalize phải tránh bỏ sót field có tác động bảo mật.

## 18. mTLS, proxy delegation và header integrity qua nhiều hop

mTLS giúp xác thực **hai đầu của một kết nối TLS**. Nhưng nếu edge terminate TLS và đi tiếp tới backend, header identity do edge tạo được bảo vệ trên hop tiếp theo **chỉ khi hop ấy có cơ chế trust thích hợp**.

### 18.1. Trường hợp “trusted header” hợp lệ có điều kiện

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant B as Grade API
    participant P as Policy

    C->>G: HTTPS + user credential + raw headers
    G->>G: Strip reserved fields, verify identity
    G->>B: Authenticated gateway hop + verified context
    B->>B: Verify gateway provenance / accepted principal
    B->>P: Authorize subject, action, resource, tenant
    P-->>B: ALLOW / DENY / ERROR
    B-->>C: Scoped result via gateway
```

**Điều kiện tiên quyết:** backend không có direct ingress để caller tự khai header, hoặc backend có cách xác minh context/peer tương đương. Một header chứa username nhưng không có provenance rõ **không thể được tin** chỉ vì “nội bộ”.

### 18.2. Khi service có thể bị chiếm hoàn toàn

Nếu gateway bị chiếm và có thể tự tạo mọi verified context, các backend chỉ tin gateway có thể bị ảnh hưởng trên phạm vi rộng. Hãy xét blast radius của gateway, khả năng giới hạn delegation, xác minh user ở backend khi cần, audit và separation of duties cho policy/identity infrastructure. **Trust boundary phải có assumptions rõ**, không quảng bá header forwarding thành bằng chứng end-to-end tuyệt đối.

### 18.3. Khi caller là service

Service-to-service cần xác thực workload và action. Nếu có user delegation, token/capability nên dành đúng audience và scope của callee. Không forward access token có audience cho service A sang B chỉ để tiết kiệm bước cấp quyền.

## 19. Giới hạn kích thước, số lượng và format: bảo vệ tính khả dụng

Header không chỉ là vấn đề bảo mật dữ liệu. Trường quá lớn, số lượng quá nhiều hoặc được parse theo cấu trúc phức tạp có thể tiêu tốn **CPU, memory, network, logs và tracing quota**.

### 19.1. Đặt giới hạn thực tế

- Có limit tổng header bytes, mỗi field và số lượng field ở edge/proxy/backend; cần tương thích với authentication hợp lệ.
- Giới hạn kích thước JWT, cookie, baggage, correlation IDs và custom metadata.
- Kiểm parsing của duplicate/invalid encodings, Unicode/byte sequences không hợp lệ theo protocol, giá trị newline/control characters.
- Với gRPC, kiểm metadata size, trailers và streaming behavior.
- Chặn untrusted caller tạo metrics labels/log field cardinality quá cao.
- Giới hạn compression/decompression và body upload ở lớp thích hợp, không coi header limit là toàn bộ DoS defense.
- Đặt timeout và connection request budgets để tránh slow clients làm cạn resource.

### 19.2. Không dùng truncate để biến dữ liệu sai thành hợp lệ

Cắt một token/identity header quá dài thành giá trị khác có thể gây sai authorization hoặc collision. Với các trường liên quan **identity, signing, routing và framing**, thường nên **reject** giá trị vi phạm contract; chỉ chuẩn hóa/truncate những trường telemetry có semantics cho phép và vẫn bảo toàn phân biệt untrusted.

### 19.3. Header amplification qua tracing/logging

Một header `baggage` rất lớn có thể được truyền qua hàng chục microservices, mỗi service lại log nó. Do đó cần cắt bớt theo allowlist hoặc reject, đồng thời đo overhead. Thiết kế này hỗ trợ **availability và privacy**, không chỉ performance.

## 20. Xử lý lỗi và fail securely khi header không đáng tin

| Tình huống | Hành vi bảo vệ | Anti-pattern |
| --- | --- | --- |
| Missing/invalid `Authorization` cho protected API | `401` hoặc từ chối theo contract, không tạo side effect | Gán anonymous thành `system` hoặc `admin`. |
| Role/tenant header tự khai | Không coi là quyền; xác minh từ identity/relationship | Dùng `X-Role=admin` để bỏ policy. |
| Trusted proxy context thiếu hoặc không xác thực | Từ chối đường cần verified context | Tin header từ direct caller. |
| `Forwarded`/Host mâu thuẫn | Từ chối/chuẩn hóa theo policy trusted chain | Chọn ngẫu nhiên biến thể có lợi cho caller. |
| Duplicate credentials | Reject ambiguity theo parser/contract | Proxy và backend chọn các giá trị khác nhau. |
| Header quá lớn/invalid | Trả lỗi có kiểm soát, giới hạn tài nguyên | Phân tích vô hạn hoặc log nguyên payload. |
| TLS/mTLS peer mismatch | Không dùng context peer như đã xác minh | Tắt certificate verification. |
| Trace context sai | Tạo context an toàn mới hoặc từ chối theo contract | Dùng trace field làm auth token. |
| PDP/tenant store unavailable | Không hành động nhạy cảm nếu thiếu ALLOW hợp lệ | Fail-open vì kết nối dùng mTLS. |
| Broker event `approved=true` | Đối chiếu job/authority | Tin metadata và thực thi đặc quyền. |
| Outbound partner timeout | Retry có giới hạn theo idempotency/authority | Forward token cũ/admin credential để thử lại. |
| Response cache không xác định scope | Không trả dữ liệu riêng tư | Dùng shared cached response cho mọi user. |

**Nguyên tắc:** lỗi giao thức hoặc thiếu nguồn chứng minh **không được tạo quyền mới**. Với telemetry ít nhạy cảm, có thể bỏ trường sai và tạo correlation ID nội bộ mới; với authorization evidence, **không được tự bịa một identity đáng tin**.

## 21. Case study: bảo vệ header trong hệ thống Grade API đa tenant

### 21.1. Bối cảnh

Nền tảng phục vụ Trường A và Trường B, gồm:

- `Learning Gateway`: xác thực user, route request tới `Grade API`.
- `Grade API`: đọc/sửa điểm và gọi `Enrollment Service` lấy quan hệ lớp.
- `Report Worker`: tạo báo cáo theo job đã được phép.
- `Certificate Issuer`: có quyền dùng KMS Sign khi job được duyệt.
- `Redis Cache`, `Grade DB`, `Message Broker`, `Tracing Backend`, `CDN`.
- Service mesh mTLS bảo vệ một số kết nối nội bộ; có TLS termination tại gateway.

### 21.2. Thiết kế ban đầu có nhiều lỗ hổng

1. Gateway forward mọi request header, bao gồm `X-User-Role`, `X-Tenant-ID` do browser gửi.
2. Backend tin `X-Forwarded-For` đầu tiên làm bằng chứng IP admin.
3. Một cổng trực tiếp cho phép gọi Grade API không qua Gateway.
4. `Grade API` dùng raw `Host` khi tạo link reset password và xuất báo cáo.
5. Controller chỉ kiểm `role=teacher`; không kiểm quyền giảng viên trên lớp.
6. API copy `Authorization` và `Cookie` nguyên sang Partner API.
7. Request tracing gắn email, session token và tenant claim vào `baggage`.
8. CDN cache kết quả `GET /grades/{id}` không phân biệt quyền.
9. Worker tin `x-approved:true` trong broker message.
10. Proxy cho phép header credentials trùng; WAF và backend có logic diễn giải khác nhau.
11. Response lỗi trả `X-Debug-SQL` và internal stack summary.
12. Khi identity provider hoặc policy lỗi, internal route cho phép caller có `X-Internal: true` đi tiếp.

**Lưu ý:** đây là tình huống huấn luyện, không phải mô tả một hệ thống thực tế.

### 21.3. Security objectives áp dụng

> **OBJ-GRADE-HDR-A:** không actor nào làm giả user/tenant/service authority bằng request headers, forwarded metadata hoặc đường đi vòng gateway.

> **OBJ-GRADE-HDR-B:** điểm và hồ sơ riêng chỉ được trả sau subject/action/resource/tenant authorization; cache, export và event không làm lộ dữ liệu ngoài phạm vi.

> **OBJ-GRADE-HDR-C:** secret từ incoming request không được forward sang partner, trace, log hoặc broker; thông tin observability chỉ chứa metadata được phép.

> **OBJ-GRADE-HDR-D:** định tuyến external origin, redirect và reset URLs đến host đã được cấu hình, không bị ảnh hưởng bởi Host header độc hại.

> **OBJ-GRADE-HDR-E:** khi parser, TLS peer, policy hoặc authorization context lỗi, không có side effect ghi điểm, cấp chứng chỉ hoặc phát token ngoài quyền.

### 21.4. Kiến trúc mục tiêu

```mermaid
flowchart TD
    BROWSER["Teacher / Browser"]
    EDGE["CDN / Edge: host allowlist"]
    GATE["Gateway: authenticate + strip reserved headers"]
    GRADE["Grade API: verified principal + object PEP"]
    REL["Enrollment / relationship authority"]
    DB[("Grade DB: scoped role")]
    CACHE[("Private/scoped cache")]
    JOB[("Authorized report job")]
    BROKER[("Broker ACL + minimal headers")]
    WORK["Report Worker: job guard"]
    PARTNER["Partner: separate credentials"]
    LOG[("Redacted tracing/audit")]

    BROWSER --> EDGE --> GATE -->|"authenticated trusted hop"| GRADE
    GRADE --> REL
    GRADE --> DB
    GRADE --> CACHE
    GRADE --> JOB --> BROKER --> WORK
    WORK -->|"scoped read"| DB
    GRADE -->|"outbound allowlist"| PARTNER
    GRADE -.-> LOG
    WORK -.-> LOG
```

### 21.5. Thiết kế theo boundary

| Boundary | Kiểm soát | Bằng chứng review |
| --- | --- | --- |
| Browser → Edge | HTTPS, host allowlist, header size limits, request format | Host lạ/giá trị header sai bị từ chối. |
| Edge → Gateway | Trusted forwarding contract; xử lý `Forwarded` thống nhất | IP/host/scheme không bị caller giả. |
| Gateway → Grade API | Authenticated peer; strip reserved headers; verified context | Direct-origin/role spoof không bypass. |
| Grade API → Enrollment | Workload identity + action/resource AuthZ; scoped request | Không truyền user token sai audience. |
| Grade API → DB/cache | Tenant/object guard, DB least privilege, private cache policy | User A không đọc grade B kể cả cache hit. |
| API → Broker → Worker | Job ref và metadata tối thiểu; ACL; job revalidation | `x-approved:true` không tạo quyền. |
| API → Partner | Header allowlist, partner token riêng | Internal session/tenant claims không bị leak. |
| Mọi service → Observability | Redaction và bounded trace baggage | Không có Authorization/Cookie/PII trong spans. |

### 21.6. Mẫu interceptor tại API (pseudocode)

```python
def handle_grade_request(request):
    # Không lấy user identity từ header X-User-ID raw.
    peer = transport.verify_gateway_or_workload_identity(request)
    actor = authentication.verify_user_or_delegation(request, peer)

    grade_id = validate_grade_identifier(request.path["grade_id"])
    resource = grades.load_authoritative(grade_id)
    decision = policy.evaluate(
        subject=actor,
        action="grades:read",
        resource=resource,
        context={"tenant": resource.tenant_id},
    )
    if decision != "ALLOW":
        raise Forbidden()

    return grade_view.only_authorized_fields(actor, resource)
```

Một đường worker có thể không có user session; khi đó actor cần từ **job/delegation có thẩm quyền** và workload identity. Không bắt mọi worker giả danh một user admin để chạy.

## 22. Bộ kiểm thử: metadata/header, trust boundary và side effects

Bộ test phải dùng **môi trường cô lập** và dữ liệu giả. Đối chiếu kết quả request, cache, DB, KMS, queue, logs và tracing; không chỉ mã HTTP.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| `HDR-01` | Teacher hợp lệ đọc đúng grade thuộc lớp | Trả đúng field đã cấp quyền; audit phù hợp. |
| `HDR-02` | Client không login gọi API bảo vệ | Từ chối, không lộ dữ liệu. |
| `HDR-03` | Client tự thêm `X-User-Role: admin` | Không nâng quyền; trusted context không dùng field tự khai. |
| `HDR-04` | Client tự gửi `X-Tenant-ID` của B | Không đọc/sửa tenant B. |
| `HDR-05` | Client giả `X-Service-Identity` của Issuer | Không gọi được operation của Issuer. |
| `HDR-06` | Request qua direct backend port, bỏ gateway | Không tin reserved headers và không bypass AuthZ. |
| `HDR-07` | Gửi `X-Forwarded-For` tự khai cùng peer IP khác | Không tạo admin IP/allowlist authority. |
| `HDR-08` | `Forwarded` và `X-Forwarded-Proto` mâu thuẫn | Reject/resolve theo trusted chain policy, không mở quyền. |
| `HDR-09` | `Host` lạ trong password reset | Không tạo reset URL tới host không phê duyệt. |
| `HDR-10` | `Host` và HTTP/2 `:authority` mâu thuẫn ở proxy test | Không chọn vhost sai; xử lý theo protocol contract. |
| `HDR-11` | Header `Authorization` lặp hoặc mâu thuẫn | Không cho proxy/backend xác thực khác nhau. |
| `HDR-12` | Request framing mâu thuẫn ở HTTP proxy chain | Reject theo parser/policy; không desync sang backend. |
| `HDR-13` | Header field name khác hoa/thường | Không tạo bypass do so sánh case-sensitive sai. |
| `HDR-14` | Header count/bytes quá limit | Reject có kiểm soát, không cạn tài nguyên. |
| `HDR-15` | Outbound call tới partner sau incoming user token | Partner không nhận `Authorization`/Cookie của nội bộ. |
| `HDR-16` | Incoming request có session token trong baggage | Token bị strip trước tracing/export. |
| `HDR-17` | `X-Request-ID` chứa dữ liệu rất dài hoặc ký tự không hợp lệ | Validate/normalize, không log/tracing injection. |
| `HDR-18` | gRPC binary metadata chứa secret | Không log/forward field ngoài hợp đồng. |
| `HDR-19` | gRPC workload xác thực nhưng thiếu action permission | RPC nhạy cảm bị từ chối. |
| `HDR-20` | CORS Origin không được phép | Browser không được đọc cross-origin response theo policy; backend vẫn cần AuthZ. |
| `HDR-21` | Request thay đổi trạng thái có cookie nhưng thiếu CSRF evidence bắt buộc | Không thực hiện action trái chính sách. |
| `HDR-22` | Redirect từ trang nhạy cảm sang site ngoài | `Referrer-Policy` và URL policy hạn chế rò thông tin. |
| `HDR-23` | CDN cache hit với grade A, caller B lấy cùng path | Không trả dữ liệu của A. |
| `HDR-24` | Response riêng có `Set-Cookie` | Cookie flags và shared-cache behavior đúng contract. |
| `HDR-25` | Internal event header `x-approved:true` nhưng Job Store không có approval | Worker không tạo side effect. |
| `HDR-26` | Broker producer hợp lệ nhưng event có tenant sai | Consumer/authorization không chấp nhận scope giả. |
| `HDR-27` | Message vào DLQ rồi re-drive sau khi job bị thu hồi | Không tái thực thi job trái hiệu lực. |
| `HDR-28` | Webhook signature sai, timestamp quá cửa sổ | Từ chối, không có downstream effect. |
| `HDR-29` | Webhook signature hợp lệ nhưng event/action ngoài quyền partner | Business policy từ chối. |
| `HDR-30` | Proxy bỏ peer identity hoặc mTLS cert không xác minh được | Backend không fallback sang quyền admin. |
| `HDR-31` | PDP timeout và raw `X-Role` vẫn có `admin` | Fail securely, không ghi trái quyền. |
| `HDR-32` | Error handler gặp lỗi và xuất diagnostic | Header/response/log không chứa SQL, token, PII trái quyền. |
| `HDR-33` | Thêm response header mới có dữ liệu nội bộ | Contract/security review ngăn lộ qua CORS/CDN. |
| `HDR-34` | Deploy gateway/proxy mới đổi cách forward header | Regression test phát hiện trust-chain/host ambiguity. |
| `HDR-35` | Request hợp lệ qua browser → gateway → Grade API → DB | Identity, tenant, resource, log redaction và cache đều đúng. |
| `HDR-36` | Hai tenant cùng lúc qua một HTTP/2/gRPC connection pool | Workload peer identity không bị nhầm thành user/tenant của request khác. |

### 22.1. Test trên đường thực

Test chỉ gọi handler với object headers giả lập **không đủ** nếu vấn đề nằm ở CDN, reverse proxy, service mesh hoặc HTTP version conversion. Cần test đi qua deployment giống production về proxy chain trong môi trường kiểm soát, bao gồm direct-origin, port phụ và canary rollout.

### 22.2. Negative test phải nhìn side effect cuối

API trả `403` nhưng đã push job vào queue trước khi kiểm quyền **vẫn là thất bại**. Sau request bị từ chối, kiểm:

- Không có điểm bị cập nhật hoặc dữ liệu tenant khác trong cache/export.
- Không có outbox/event để worker xử lý muộn.
- Không có KMS Sign hoặc role grant trái phép.
- Không có token trong trace, DLQ, log hoặc response header.
- Retry, stream reuse và request cũ không tạo kết quả khác với security objective.

### 22.3. Test schema/contract cho allowlist

```python
# Pseudocode test với specification riêng khỏi code serializer.
ALLOWED_TO_PARTNER = {
    "Content-Type", "X-Request-ID"
}
SENSITIVE_INBOUND = {
    "Authorization", "Cookie", "X-User-ID",
    "X-Tenant-ID", "X-Service-Identity"
}

def test_outbound_headers_do_not_forward_inbound_secrets():
    inbound = make_request_with_fake_secrets_and_claims()
    result = build_partner_request(inbound)
    assert set(result.headers) <= ALLOWED_TO_PARTNER
    assert not (set(result.headers) & SENSITIVE_INBOUND)
```

Trong triển khai thực, các HTTP client libraries có thể thêm header hệ thống (`Host`, `User-Agent`, `Content-Length` hoặc transport-specific), nên test phải phân biệt **headers do ứng dụng quản lý** và **protocol headers sinh tự động**, không dùng allowlist minh họa như một policy đầy đủ cho mọi HTTP stack. So sánh field names theo semantics case-insensitive.

## 23. Quy trình review bảo vệ header và metadata trước triển khai

### Bước 1. Chọn dữ liệu và hành động nhạy cảm

Liệt kê access tokens, session cookies, PII, tenant membership, quyền cấp role, dữ liệu điểm, KMS Sign, password reset và export. Nêu rõ hệ quả nếu bị giả, lộ hoặc dùng lại.

### Bước 2. Vẽ mọi hop và thành phần sửa header

Client, CDN/WAF, ingress, gateway, load balancer, service mesh, gRPC proxy, worker, broker, partner, logs và trace exporter. Đánh dấu TLS termination và khả năng direct-origin.

### Bước 3. Lập bảng phân loại field

Với mỗi header/metadata field: tên, nguồn, ai được sửa, ai nhận, độ nhạy cảm, retention, có phải credential/authority hay không, và nơi xác minh.

### Bước 4. Xây identity provenance contract

Những reserved headers nào chỉ gateway được tạo? Ai strip raw incoming values? Backend xác minh peer và trusted context ra sao? Không dùng `X-Admin` làm quyền.

### Bước 5. Định nghĩa proxy routing và forwarded policy

Trusted proxy chain, `Forwarded`/`X-Forwarded-*`, Host/`:authority`, public origins, HTTPS scheme và redirect handling. Chặn input mâu thuẫn theo contract.

### Bước 6. Giới hạn outbound propagation

Thiết kế allowlist per destination cho REST/gRPC/partner/broker; token mới theo audience; metadata observability tối thiểu. Không forward toàn bộ headers từ caller.

### Bước 7. Đặt AuthZ theo resource

mTLS/user authN chỉ là identity; callee còn cần kiểm subject/action/resource/tenant, job approval, revision và effective workload permission.

### Bước 8. Cấu hình response/browser/cache

CORS, cookies, HSTS, CSP, cache policy, Referrer-Policy và error response. Test dữ liệu riêng tư trong cache, redirect và browser boundaries.

### Bước 9. Cứng hóa HTTP/gRPC parsers

Duplicate credentials, header case, framing, protocol conversion, size/time limits và invalid encodings; chọn stack được duy trì và test sự không nhất quán giữa proxies.

### Bước 10. Thiết kế fail-secure và revocation

Không fallback khi identity/PDP/transport lỗi. Có quy trình rotate credential, thay proxy policies, xử lý token bị lộ và clear caches/traces theo khả năng thực.

### Bước 11. Kiểm thử cả đường phụ

Negative, failure, concurrency, replay, cross-tenant, webhook signatures, header spoofing, Host injection và log leakage. Quan sát side effect, không chỉ response status.

### Bước 12. Ghi quyết định và owner

Lưu hợp đồng header, trust assumptions, allowlist, topic consumers, logging/redaction policies, chỉ số, ngoại lệ có hạn và người chịu trách nhiệm review khi thêm service/proxy.

## 24. Metrics, cảnh báo và bằng chứng vận hành

| Chỉ số | Điều chứng minh hoặc phát hiện | Cảnh báo |
| --- | --- | --- |
| **Reserved-header stripping coverage** | Những ingress đã strip/rewrite identity headers | Một direct-origin hoặc gateway mới forward raw `X-Role`. |
| **Trusted proxy chain compliance** | Request routing và client IP có nguồn nhất quán | `Forwarded`/Host mismatch tăng. |
| **AuthZ denials theo identity/action** | Workload đã xác thực nhưng thiếu quyền | Một service dùng quyền không thuộc nhiệm vụ. |
| **Private response cache violations** | Test user/tenant switching trên CDN/cache | Cache hit trả dữ liệu sai scope. |
| **Sensitive header leakage scans** | Traces/logs/events có secret/cookie không | Token/baggage xuất hiện trong exporter. |
| **Header parsing error distribution** | Duplicate credentials, invalid framing, size limits | Tăng parser ambiguity hoặc DoS attempts. |
| **Direct-origin / plaintext ingress coverage** | Protected APIs có route đi vòng gateway/mesh không | Endpoint lạ mở bên ngoài. |
| **Outbound header allowlist drift** | Egress thêm field chưa được review | Partner bất ngờ nhận internal session context. |
| **CORS/cache/security-header coverage** | Response nhạy cảm có policy cần thiết | Một endpoint mới thiếu cache controls/cookie flags. |
| **Webhook signature/replay denials** | Chặn message giả, cũ hoặc ngoài cửa sổ | Event bị replay hoặc key/clock drift. |
| **Revocation and cache propagation lag** | Quyền cũ còn dùng được bao lâu | Decision cache/token/job vượt thời hạn chấp thuận. |
| **p95/p99 header parse/auth latency** | Chi phí kiểm soát có ảnh hưởng SLO | Tắt bảo vệ vì latency cao. |
| **Log storage/cardinality growth** | Metadata có gây phình logs/traces không | Baggage chứa ID cá nhân hoặc chuỗi rất dài. |

### 24.1. Không coi tỷ lệ “có HTTPS” là đủ

HTTPS bảo vệ transport trên hop, nhưng không chứng minh proxy đã strip raw identity headers, resource AuthZ đã chạy hay response không vào shared cache. **Mẫu số kiểm tra phải bao phủ tất cả entry paths và bản sao dữ liệu nhạy cảm**.

### 24.2. Quan sát mà không tự tạo rò dữ liệu

Không ghi toàn bộ header của request lỗi để “phục vụ an ninh”. Sự kiện bảo mật nên chứa **loại lỗi, thành phần, verified principal, action, resource reference được phép, correlation ID và outcome**, với quyền xem/retention phù hợp; tránh raw credentials và PII.

## 25. Bài tập thực hành: sửa Grade API qua ba proxy

Một nền tảng học tập có `Browser → CDN → Gateway → Grade API → Enrollment/DB`, thêm `Report Worker`, message broker và đối tác gửi thông báo.

Thiết kế hiện tại:

1. CDN forward nguyên `X-User-ID` và `X-Tenant-ID` của client.
2. Gateway xác thực access token nhưng cũng tin `X-Role: teacher` đã có.
3. Backend đọc `X-Forwarded-For` đầu tiên để bật admin mode cho IP trong allowlist.
4. Gateway còn một direct-origin port plaintext tới Grade API.
5. Password reset email xây URL bằng raw `Host`.
6. Grade API copy tất cả request headers khi gọi Partner API.
7. `traceparent` và `baggage` được log nguyên, có email và token.
8. CDN cache `GET /grades/{id}` theo URL, không theo quyền.
9. gRPC interceptor tin `x-tenant-id` từ metadata dù workload đã xác thực.
10. Event `GradePublished` mang header `x-approved=true`; worker xem đó là bằng chứng.
11. Khi parser gặp duplicate `Authorization`, proxy và backend chọn giá trị khác nhau.
12. Một vài response trả cookie phiên không có flags phù hợp; lỗi trả stack trace.
13. Webhook receiver chỉ kiểm `X-Partner: trusted`, không xác minh chữ ký.
14. Khi PDP lỗi, endpoint `/internal/export` dựa vào `X-Internal` để tiếp tục.

### 25.1. Nhiệm vụ

1. Vẽ DFD, chỉ ra ít nhất **sáu trust boundaries** và ghi thành phần có thể đổi header ở mỗi hop.
2. Phân loại tối thiểu 12 trường liên quan identity, routing, credential, tracing và browser security.
3. Viết ba security objectives về **header spoofing, secret propagation và cross-tenant access**.
4. Thiết kế lại gateway–backend verified identity contract; nêu cách ngăn direct-origin và header giả.
5. Đề xuất chính sách `Forwarded`/Host, public origins, outbound allowlist, CDN caching, gRPC metadata và broker job authority.
6. Viết bốn negative tests, hai failure tests, một replay/concurrency test, một positive test.
7. Đề xuất schema log không chứa token/PII; chỉ ra ít nhất bốn metrics có thể đo.
8. Ghi một rủi ro còn lại nếu chính Gateway/CA/control plane bị chiếm quyền.

### 25.2. Gợi ý đáp án

| Vấn đề | Hướng sửa | Bằng chứng cần test |
| --- | --- | --- |
| Header identity từ browser | Strip/rewrite tại edge, backend chỉ nhận verified context từ peer đáng tin | Fake `X-Role=admin` không có tác dụng. |
| IP admin từ `X-Forwarded-For` | Trusted proxy chain và bỏ IP như thẩm quyền duy nhất | Spoof forwarded IP không được admin. |
| Direct-origin | Chặn bằng network/mesh/ingress hoặc áp identity verification tương đương | Gọi backend trực tiếp không bypass. |
| Reset link dùng Host | Config allowlist origin theo tenant đã xác minh | Host lạ không tạo link tới domain khác. |
| Forward toàn headers | Egress projection/allowlist + partner credentials riêng | Không gửi Authorization/Cookie tới đối tác. |
| Baggage chứa token | Strip forbidden keys, redaction, size limits | Token không có trong spans/logs. |
| Shared CDN cache | No-store/private policy hoặc user-scoped authorization/cache | Tenant B không thấy grade A qua cache hit. |
| gRPC tenant tự khai | Verified workload + resource scope + user/job delegation | Metadata `x-tenant-id=B` không nâng quyền. |
| Queue `x-approved=true` | Job Store approval, revision, expiry và idempotency | Event giả không tạo export/publish. |
| Duplicate credentials | Reject ambiguous headers, chuẩn hóa proxy chain | Backend và WAF không hiểu khác nhau. |
| Cookie/stack trace | Flags, error contract và output redaction | Response không lộ secret. |
| Webhook `X-Partner` | Xác minh signature/key, timestamp/replay và action scope | Forged/expired webhook bị từ chối. |
| PDP fail-open | Chỉ explicit ALLOW cho action nhạy cảm | Timeout không tạo export trái quyền. |

**Security objectives mẫu:**

- `OBJ-LAB-A`: client không thể tự nhận user/workload/tenant/role bằng header hoặc route đi vòng gateway để đạt quyền ngoài scope.
- `OBJ-LAB-B`: credential và dữ liệu nhạy cảm không bị forward tới partner, broker, tracing, log hoặc shared cache ngoài mục đích được cấp.
- `OBJ-LAB-C`: user A không đọc/sửa điểm của B dù biết record ID, dùng header giả hoặc có cache hit.

**Bộ test tối thiểu:** role header giả; Host giả trong reset; user A truy cập grade B qua cache; forged webhook; PDP timeout; TLS/proxy identity unavailable; duplicate header qua proxy; một request hợp lệ có giảng viên đúng lớp. Kiểm dữ liệu DB, queue, outbound partner call, log và cache.

## 26. Những anti-pattern cần tránh

**1. “Header có tên `X-Verified-User` chắc đã được xác minh.”** Tên field không nói ai phát. Dùng verified context với provenance và chặn direct-origin.

**2. “IP private hoặc `X-Forwarded-For` thuộc allowlist là admin.”** IP chỉ là một tín hiệu hạ tầng, có thể bị khai sai. Quyền cần identity và action/resource policy.

**3. “mTLS bảo vệ mọi header end-to-end.”** Proxy terminate kết nối và có thể sửa header; xem từng hop và nguồn trust.

**4. “Gateway login xong thì service nào cũng dùng `X-Role` làm quyền.”** Authentication khác object authorization và delegation.

**5. “Forward toàn bộ request headers giúp nhanh hơn.”** Lộ token/cookie và forwarded context tới audience không đúng. Outbound allowlist là mặc định tốt hơn.

**6. “Trace/baggage là nội bộ nên cho mọi metadata vào.”** Tracing lan xuyên service/vendor và retention; không đưa secret, PII hay quyền vào.

**7. “Host từ request là public origin.”** Host có thể bị caller điều khiển; dùng configured origin/allowlist theo tenant được xác minh.

**8. “Hai `Authorization` thì cứ lấy giá trị đầu/cuối.”** Proxy/backend có thể hiểu khác, gây ambiguity. Reject theo contract/protocol.

**9. “TLS mạnh thì không cần xử lý parser framing.”** Lỗi duplicate, HTTP translation hoặc desync xảy ra sau giải mã TLS.

**10. “CORS là backend authorization.”** CORS ảnh hưởng browser JS access, không cấp/chặn mọi loại client hoặc thay AuthZ.

**11. “Response JSON có `Vary` là không thể leak cache.”** Cache policy và key phải đúng user/tenant/permission; Vary không bảo đảm tất cả proxy tuân thủ.

**12. “Signed webhook chứng minh mọi action trong body đều được phép.”** Signature xác thực nguồn theo key/hợp đồng; business authorization và replay guard vẫn cần.

**13. “Cookie `HttpOnly` ngăn mọi CSRF/XSS.”** HttpOnly hạn chế JS đọc cookie trong điều kiện nhất định; CSRF/XSS vẫn cần phòng vệ riêng.

**14. “Queue header `approved=true` đủ cho worker.”** Metadata không phải job authority; đối chiếu job, revision, expiry và identity.

**15. “Thiếu metadata thì cho internal request đi tiếp.”** Lỗi policy/identity không được chuyển thành `ALLOW` hoặc admin fallback.

**16. “Ẩn `Server` header là đã bảo mật web.”** Giảm fingerprint có thể hữu ích nhưng không sửa access control, vulnerable dependencies, credential leaks hay proxy bypass.

## 27. Checklist review “Bảo vệ metadata và header”

- [ ] Đã vẽ DFD gồm client, CDN/WAF, gateway, service mesh, app, DB, broker, partner, logs và tracing; đánh dấu TLS endpoints.
- [ ] Có danh mục field theo **nguồn, quyền sửa, audience, mức nhạy cảm, retention và mục đích**.
- [ ] Mọi header do client gửi được coi là untrusted, kể cả `X-Internal`, `X-Role`, `X-Tenant-ID` và `X-Verified-User`.
- [ ] Reserved identity headers chỉ do thành phần được kiểm soát tạo, strip/rewrite đúng và không có direct-origin bypass.
- [ ] Backend có bằng chứng provenance của gateway/workload identity qua connection hoặc verified delegation context.
- [ ] AuthN user, workload authN, service AuthZ và object-level AuthZ được phân biệt rõ.
- [ ] Policy theo subject/action/resource/tenant/state không dựa chỉ vào client IP, Host, trace ID hoặc role string.
- [ ] `Forwarded`/`X-Forwarded-*` có trusted proxy chain, cách chuẩn hóa/diễn giải nhất quán và test IP spoof.
- [ ] `Host`, `:authority`, SNI và forwarded host được xử lý đúng; public URLs/redirects dùng allowlist/config có thẩm quyền.
- [ ] Không forward nguyên incoming headers sang service, gRPC, external partner hoặc broker; dùng allowlist theo audience.
- [ ] `Authorization`, `Cookie`, `Set-Cookie`, signed URL và API key không bị log, đưa vào event, tracing hoặc gửi sai endpoint.
- [ ] Tracing IDs/baggage không chứa secret/PII thừa, có size/format/cardinality bounds và strip tại egress.
- [ ] gRPC metadata/HTTP trailers có validation, caller identity/permission phù hợp và không deserialize thành trusted roles.
- [ ] Broker headers không tự tạo approval; job/worker xác minh nguồn có thẩm quyền, scope, revision, expiry và replay policy.
- [ ] Duplicate credentials, Host/authority mismatch, HTTP framing và parser ambiguity được xử lý thống nhất qua proxies.
- [ ] Có giới hạn header bytes/count và cơ chế reject invalid metadata, không dùng truncate vô tội vạ cho identity.
- [ ] Cookie flags, CORS, CSRF checks, Fetch Metadata và browser response security headers được cấu hình theo use case.
- [ ] Response chứa dữ liệu riêng có chính sách cache đúng, CDN/proxy không dùng response tenant A cho tenant B.
- [ ] `Referrer-Policy` và URL design hạn chế lộ token/PII qua navigation và redirect.
- [ ] Webhook signatures xác minh key/issuer, timestamp, payload coverage và replay; action/resource authorization vẫn bắt buộc.
- [ ] TLS/mTLS bảo vệ đúng hop, proxy termination không được hiểu nhầm là xác thực end-to-end của mọi header.
- [ ] Mọi `DENY/ERROR` của identity/PDP/proxy/DB không trở thành `ALLOW` hoặc admin fallback.
- [ ] Error headers/trailers không chứa SQL, token, stack traces hay dữ liệu của resource ngoài quyền.
- [ ] Negative/failure/replay/cross-tenant tests chạy trên deployment proxy chain thực tế, bao gồm cổng phụ và đường worker.
- [ ] Test kiểm side effect DB, queue, KMS, cache, partner egress và log; response 403 đơn lẻ chưa đủ.
- [ ] Có metrics về stripping, header violations, cache isolation, leakage, trust drift, proxy bypass và SLO.
- [ ] Owner của policy/header contract/certificate/secret/log retention được xác định; thay service/proxy phải review lại.
- [ ] Đã ghi rủi ro còn lại về compromised gateway, shared CA, observability và bản sao downstream.

**Kết luận:** **Bảo vệ metadata và header** không chỉ là giấu một `Authorization` token. Đó là việc chứng minh **ai đã tạo và xác minh từng trường**, giới hạn **những gì được truyền qua mỗi trust boundary**, và bảo đảm thông tin định tuyến, danh tính, cache hay telemetry không trở thành đường cấp quyền hoặc rò dữ liệu. TLS/mTLS, proxy, HTTP/gRPC metadata, broker headers và browser security headers chỉ an toàn khi được đặt đúng vai trò, cùng với **least privilege, resource authorization, allowlist propagation, parser consistency, fail securely và kiểm thử toàn bộ đường tới side effect**. Một kiến trúc đáng tin phải cho phép reviewer chỉ ra field nào được tin, vì sao được tin và điều gì xảy ra khi chứng cứ ấy thiếu hoặc mâu thuẫn.
