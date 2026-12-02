# Hướng dẫn bắt đầu với xác thực, môi trường thử nghiệm và lời gọi đầu tiên

> **Chương:** Đặc tả và tài liệu phục vụ tích hợp  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Một đối tác vừa nhận tài liệu API của nền tảng đào tạo. Họ thử mở URL lấy danh sách khóa học và nhận `401 Unauthorized`. Để “thử cho nhanh”, một thành viên định gắn access token vào frontend, còn người khác muốn chuyển ngay sang production vì sandbox có ít dữ liệu. Một yêu cầu đơn giản như “gọi API lần đầu” bỗng trở thành rủi ro về **xác thực, phân quyền, chọn môi trường, dữ liệu thử nghiệm và bảo vệ credential**.

Một hướng dẫn bắt đầu tốt phải giúp người tích hợp trả lời tuần tự: **Gọi ở đâu? Gọi với danh tính nào? Được phép làm gì? Cần gửi request như thế nào? Và bằng chứng thành công là gì?**

Trong học phần `INTEGRATION_API_FUNDAMENTALS`, API được thiết kế như **hợp đồng giao tiếp giữa các hệ thống**: request–response, dữ liệu, HTTP, lỗi, phiên bản, tính tương thích, bảo mật, độ tin cậy và hiệu năng. Vì thế, bài này không chỉ cung cấp một lệnh curl; nó xây dựng quy trình có thể tái lập, có thể hỗ trợ và đủ an toàn để mở rộng từ lời gọi đọc đầu tiên sang môi trường production.

**Quy ước:** mọi tên miền `example.test`, client ID, tenant, course ID, token, payload và response ở đây đều **giả lập**. Các endpoint ví dụ **không phải dịch vụ thật** và credential được minh họa không dùng được. Thông số và status thực tế phải theo hợp đồng của nhà cung cấp API.

Hoàn thành bài học, bạn có thể:

1. Đọc một quickstart và OpenAPI để tìm **base URL, version, method, path, authentication, scopes, params và response schema**.
2. Phân biệt **authentication** với **authorization**, chọn API key, OAuth client credentials hoặc authorization code + PKCE theo loại consumer.
3. Thiết lập **sandbox/test environment** riêng production, bảo vệ credential, chọn đúng tenant và dữ liệu seed.
4. Gửi **GET đầu tiên** bằng HTTP, curl, PowerShell hoặc backend JavaScript; kiểm status, Content-Type, JSON và request ID.
5. Giải thích nguyên nhân phổ biến của `400`, `401`, `403`, `404`, `406`, `415`, `429` và `5xx` mà không nới lỏng bảo mật.
6. Tiến tới POST thử nghiệm có kiểm soát, phân biệt `201 Created` và `202 Accepted`, xử lý idempotency và kết quả chưa rõ khi timeout.
7. Chuẩn bị bằng chứng hỗ trợ đã loại secret, kiểm thử negative cases và tiêu chí sẵn sàng production.

## 1. Đặt nghĩa cho “lời gọi API đầu tiên thành công”

Một request nhận HTTP 200 có thể là điểm khởi đầu tốt, nhưng chưa đủ để xác nhận **tích hợp đúng** nếu:
- Server trả JSON của phiên bản khác;
- Token có quyền quản trị vượt quá nhu cầu;
- Response chứa dữ liệu tenant khác;
- Client nhầm sandbox với production;
- Consumer không đọc được body hoặc không hiểu pagination;
- Endpoint thử có side effect không được công bố.

Một **first call** phù hợp nên là **GET read-only**, có dữ liệu kiểm chứng hoặc định nghĩa rõ rằng mảng rỗng vẫn hợp lệ, dùng quyền tối thiểu và phản hồi theo schema tài liệu.

Ví dụ:

```http
GET /v1/courses?limit=2 HTTP/1.1
Host: sandbox.api.example.test
Authorization: Bearer SANDBOX_TOKEN_REDACTED
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-Id: req_demo_001
Cache-Control: private, no-store

{
  "items": [
    {
      "courseId": "course_demo_101",
      "title": "API Fundamentals",
      "status": "PUBLISHED"
    }
  ],
  "nextCursor": null
}
```

Trong ví dụ, `X-Request-Id` là **header tùy biến** của API, không phải header bắt buộc của HTTP. Một hệ thống khác có thể dùng `traceparent`, `X-Correlation-Id` hoặc trường `requestId` trong JSON.

**Tiêu chí:** nhận đúng status, media type, schema, tenant và quyền; không lộ credential; có cách lặp lại request hoặc chẩn đoán lỗi.

## 2. Hành trình onboarding từ tài liệu đến lời gọi đầu tiên

```mermaid
flowchart TD
    A[Đọc tài liệu và chọn API version] --> B[Chọn sandbox, tenant, dữ liệu mẫu]
    B --> C[Chọn auth flow theo loại client]
    C --> D[Nhận credential qua kênh an toàn]
    D --> E[Lấy token nếu cần]
    E --> F[Gửi GET read-only có Accept và Authorization]
    F --> G{Status + schema + quyền đúng?}
    G -->|Không| H[Chẩn đoán môi trường, token, scope, HTTP, dữ liệu]
    H --> I[Đối chiếu docs và request ID]
    I --> F
    G -->|Có| J[Lưu bằng chứng đã redact]
    J --> K[Thử pagination và lỗi có kiểm soát]
    K --> L[Đánh giá POST sandbox và production readiness]
```

Mỗi bước có điều kiện kiểm chứng. Đừng sửa đồng thời base URL, token, scope, tenant và method trong một lần thử: khi kết quả thay đổi sẽ rất khó biết **yếu tố nào là nguyên nhân**.

## 3. Điều kiện tiên quyết: cần yêu cầu provider cung cấp gì?

| Nhóm thông tin | Cần có | Nếu thiếu sẽ gặp vấn đề |
| --- | --- | --- |
| **Tài liệu** | Quickstart, OpenAPI/reference đúng phiên bản, changelog. | Đoán sai path, field hoặc hành vi. |
| **Môi trường** | Sandbox và production base URL, region, cách phân tách dữ liệu. | Gửi nhầm môi trường hoặc dữ liệu thật. |
| **Xác thực** | API key/Bearer/OAuth flow, token URL, client registration. | 401, lộ secret hoặc chọn sai grant. |
| **Quyền** | Scopes, roles, tenant/resource grants. | 403 dù token có vẻ hợp lệ. |
| **First endpoint** | Method, path, headers, query và expected response. | Không phân biệt lỗi HTTP và dữ liệu rỗng. |
| **Fixtures** | Tenant thử, course ID mẫu, reset policy. | Dò ID hoặc dùng dữ liệu production. |
| **Mạng** | HTTPS/TLS, firewall/IP allowlist/mTLS nếu áp dụng. | Lỗi kết nối trước HTTP. |
| **Giới hạn** | Request timeout, rate/quota, pagination, retry. | Thử quá tải hoặc retry không an toàn. |
| **Hỗ trợ** | Kênh hỗ trợ, request ID/error codes, owner. | Không thể tái hiện lỗi. |

Không phải mọi API đều có OAuth, IP allowlist, webhook hay sandbox riêng. Tài liệu cần nói rõ **cơ chế được hỗ trợ**, thay vì consumer tự giả định.

### 3.1. Mẫu phiếu cấu hình không chứa secret

```yaml
integration:
  provider: Example Learning API
  environment: sandbox
  version: v1
  api_base_url: https://sandbox.api.example.test
  auth_base_url: https://sandbox.auth.example.test
  authentication:
    scheme: oauth2-client-credentials
    required_scope: courses:read
  tenant:
    source: provider-assigned-context
  first_call:
    method: GET
    path: /v1/courses
    limit: 2
    success_status: 200
  data: synthetic-only
  credential_source: approved-secret-manager
```

Không ghi `client_secret`, API key hoặc access token thật vào YAML chia sẻ, tài liệu, source code hay commit history.

## 4. Dùng hợp đồng API làm bản đồ

Để gọi đúng endpoint, hãy đọc:

1. **`servers`/base URL:** host, scheme HTTPS, base path và môi trường.
2. **API version:** `/v1` trong URL, header version hoặc media type nếu provider chọn.
3. **`paths` và HTTP method:** `GET` khác `POST` dù cùng path.
4. **Authentication scheme:** nơi và cách gửi credential.
5. **Required scopes:** quyền ở mức action; còn cần kiểm tenant/resource.
6. **Parameters:** path, query, header, defaults, bounds và nullable.
7. **`requestBody`:** media type, field, validation, enum, định dạng thời gian.
8. **`responses`:** status, headers, schema, paging và error body.
9. **Behavioral notes:** caching, consistency, async, retry, idempotency.
10. **Rate limit và hỗ trợ:** quota và request ID.

**OpenAPI là hợp đồng mô tả, không tự thực thi chính sách.** Một server có thể sai so với spec; lỗi ấy cần được phát hiện bằng contract test thay vì âm thầm chấp nhận.

### 4.1. Chọn đúng version trước khi khởi tạo SDK

Nếu server trả v2 với `status: "ISSUED"` nhưng SDK v1 chờ `issued: true`, lỗi là **contract version mismatch**, không nhất thiết là lỗi mạng. Đừng suy từ SDK release `4.2.0` rằng API sẽ dùng `/v4`; vòng đời SDK và API độc lập.

## 5. Phân biệt xác thực và cấp quyền

**Authentication — xác thực:** xác định danh tính của caller bằng credential hợp lệ.  
**Authorization — cấp quyền:** quyết định caller có được làm hành động này trên tài nguyên này, ở tenant/trạng thái này không.

| Trạng thái | Ví dụ | Hành vi thường thấy |
| --- | --- | --- |
| Thiếu credential | Không có `Authorization`. | 401 nếu endpoint yêu cầu auth. |
| Token sai/hết hạn | Token sai issuer/audience hoặc hết hạn. | 401 theo auth contract. |
| Token hợp lệ, thiếu scope | Token chỉ có `courses:read`, gọi cấp chứng chỉ. | 403 hoặc lỗi quyền theo policy. |
| Đủ scope nhưng sai tenant | Caller tenant A muốn đọc course tenant B. | 403/404 để tránh tiết lộ, theo policy. |
| Đủ quyền nhưng resource không tồn tại | Course ID không có. | 404 theo contract. |
| Đủ quyền nhưng query sai | `limit=999999` vượt maximum. | 400/422 theo error contract. |

**Một token hợp lệ không phải quyền xem toàn bộ hệ thống.** Scope và object/tenant policy là những điều kiện độc lập. Không tin `tenantId` do request tự khai như bằng chứng quyền.

## 6. Chọn cơ chế authentication theo loại client

| Cơ chế | Trường hợp thường dùng | Điều cần nhớ |
| --- | --- | --- |
| **API key** | Một số API B2B/service integrations đơn giản. | Key có scope, rotation, không nhúng vào frontend, dùng HTTPS. |
| **Bearer access token** | Resource server nhận token từ client. | Token là credential; không đặt ở URL/log. |
| **OAuth 2.0 client credentials** | Confidential backend dưới danh tính ứng dụng. | Không tự đại diện cho người dùng cuối; cần audience/scope phù hợp. |
| **OAuth 2.0 authorization code + PKCE** | Ứng dụng truy cập thay mặt người dùng. | Có user authentication/consent, PKCE, state và redirect URI đúng. |
| **mTLS/request signing** | Một số B2B API có yêu cầu cao. | Quản lý private key/certificate, replay, proxy termination. |
| **Session cookie** | Một số ứng dụng browser. | Cần CSRF, cookie flags, CORS và session lifecycle. |

Chọn cơ chế **provider công bố cho operation**, không thử ngẫu nhiên tất cả credential. Nếu dùng OAuth Bearer, gửi một API key không được hỗ trợ sẽ không làm endpoint vượt 401.

### 6.1. API key minh họa

```http
GET /v1/partner/catalog HTTP/1.1
Host: sandbox.api.example.test
X-API-Key: SANDBOX_KEY_REDACTED
Accept: application/json
```

`X-API-Key` là **header tùy biến của ví dụ**. API thật có thể dùng tên khác hoặc không hỗ trợ key.

### 6.2. Bearer token minh họa

```http
GET /v1/courses?limit=2 HTTP/1.1
Host: sandbox.api.example.test
Authorization: Bearer SANDBOX_ACCESS_TOKEN_REDACTED
Accept: application/json
```

Bearer token có thể bị lợi dụng bởi bên nắm giữ trong phạm vi quyền của nó, nên không log, dán vào ticket/chat hoặc truyền qua HTTP không mã hóa.

## 7. OAuth 2.0 client credentials cho backend-to-backend

Nếu LMS backend muốn đồng bộ danh sách khóa học dưới **danh tính ứng dụng**, provider có thể hỗ trợ `client_credentials`:

```mermaid
sequenceDiagram
    autonumber
    participant C as Partner Backend
    participant AS as Authorization Server
    participant RS as Learning API
    C->>AS: POST token (client credentials + client auth)
    AS-->>C: access_token, token_type, expires_in
    C->>RS: GET courses + Authorization: Bearer token
    RS->>RS: Xác thực token và kiểm scope/tenant
    RS-->>C: 200 JSON hoặc lỗi auth/policy
```

Ví dụ token request ở mức giao thức:

```http
POST /oauth2/token HTTP/1.1
Host: sandbox.auth.example.test
Authorization: Basic REDACTED_CLIENT_AUTHENTICATION
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=courses%3Aread
```

`Basic` trong ví dụ là cơ chế xác thực client do provider hỗ trợ; Base64 **không** phải mã hóa bảo mật, chỉ dùng qua TLS. Provider cũng có thể yêu cầu `private_key_jwt`, mTLS hoặc phương án khác. Không tự chế token endpoint bằng cách ghép base URL API với `/token` nếu tài liệu không công bố.

Token response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "SANDBOX_TOKEN_REDACTED",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "courses:read"
}
```

- `token_type` giúp biết cách dùng token.
- `expires_in` thường là số giây còn hiệu lực theo phản hồi cấp token.
- `scope` phản ánh phạm vi được cấp; có thể khác yêu cầu.
- Một số token là JWT, số khác opaque. Client không chỉnh sửa claims hoặc tự giả token.
- Client credentials **không tự đòi hỏi refresh token**; có thể lấy token mới bằng xác thực client khi cần.

### 7.1. Token chỉ có scope vẫn có thể gặp 403

`courses:read` chỉ là một điều kiện. Resource server có thể còn xác minh tenant membership, object-level permission, visibility của course và gói dịch vụ.

### 7.2. Không đăng nhập thay user bằng client credentials

Một endpoint trả chứng chỉ cá nhân có thể cần **ủy quyền người dùng cuối**. Backend không được coi client credentials là giấy phép gắn `learnerId` tùy ý để xem hồ sơ bất kỳ.

## 8. OAuth authorization code + PKCE khi có người dùng cuối

Một ứng dụng web/mobile truy cập thay mặt người dùng thường cần **authorization code flow với PKCE** khi provider hỗ trợ:

1. Client tạo `code_verifier` ngẫu nhiên, `code_challenge`, `state` để ràng buộc flow.
2. Hướng user đến authorization endpoint qua cơ chế browser phù hợp.
3. Authorization server xác thực user và xử lý consent.
4. Chuyển hướng tới `redirect_uri` đã đăng ký kèm code và state.
5. Client xác minh state và đổi code lấy token với `code_verifier`.
6. Dùng access token theo scopes/audience được cấp để gọi API.

`PKCE` giúp bảo vệ luồng mã ủy quyền, nhưng không khiến access token có thể log tùy ý. Với SPA/mobile public client, **không nhúng client secret lâu dài** vào ứng dụng; nó không thể được giữ bí mật đáng tin. Confidential backend có thể có client authentication theo provider.

### 8.1. Khi nào không dùng flow người dùng?

Một batch job chạy lúc 2 giờ sáng để đồng bộ catalog của chính một tổ chức có thể phù hợp client credentials hơn, nếu nghiệp vụ không yêu cầu danh tính người dùng. Chọn flow theo **ai đang ủy quyền cho ai**, không theo thứ gì dễ gửi curl nhất.

## 9. Sandbox và production phải có cấu hình tách biệt

Giả sử provider công bố:

| Thuộc tính | Sandbox (giả định) | Production (giả định) |
| --- | --- | --- |
| API URL | `https://sandbox.api.example.test` | `https://api.example.test` |
| Auth URL | `https://sandbox.auth.example.test` | `https://auth.example.test` |
| Client registration | Sandbox client riêng | Production client riêng |
| Dữ liệu | Synthetic/seeded; có thể reset | Dữ liệu nghiệp vụ thật |
| Issuer/audience | Thuộc sandbox | Thuộc production |
| Quota | Giới hạn thử nghiệm | Theo hợp đồng production |
| Callback/webhook | Test callback hoặc mock | Callback production đã đăng ký |
| Side effects | Theo chính sách sandbox | Có thể có tác dụng/phí thật |

Đừng suy rằng sandbox luôn miễn phí và **không thể** phát sinh SMS, email, giao dịch hay side effects. Một số môi trường thử dùng provider ngoài thật hoặc webhook thật. Phải đọc chính sách mô phỏng và giới hạn.

### 9.1. Các bất biến quan trọng

- Sandbox token/secret không được dùng cho production.
- Production secret không gửi tới sandbox.
- Sandbox không tự có quyền đọc dữ liệu production.
- Test script **không mặc định trỏ tới production** khi biến cấu hình rỗng.
- Không copy thông tin học viên thật vào sandbox nếu không được phép.
- Không bỏ TLS hostname/certificate validation cho sandbox.
- Region/tenant/organization phải khớp môi trường và data residency policy.

### 9.2. Cấu hình chỉ gồm thông tin không nhạy cảm

```yaml
api:
  environment: sandbox
  base_url: https://sandbox.api.example.test
  auth_url: https://sandbox.auth.example.test
  version: v1
  timeout_ms: 10000
  credential_source: secret-manager
```

Credential thật phải lấy từ nguồn quản lý bí mật của tổ chức, không nằm trong file cấu hình chia sẻ.

## 10. Chuẩn bị dữ liệu thử đúng quyền và scope

Một first GET có thể trả:

```json
{
  "items": [
    {
      "courseId": "course_demo_101",
      "title": "API Fundamentals",
      "status": "PUBLISHED"
    }
  ],
  "nextCursor": null
}
```

Nếu cùng tenant không có khóa học visible theo quyền, có thể nhận:

```json
{
  "items": [],
  "nextCursor": null
}
```

**Mảng rỗng không tự là lỗi**. Nó có thể biểu thị filter không khớp, dữ liệu seed chưa được tạo hoặc quyền chỉ cho xem subset. Không “sửa” bằng cách đổi sang token admin hoặc dò ID của tenant khác. Hãy dùng fixture/seed được provider công bố.

### 10.1. Chọn first endpoint ít rủi ro

Một endpoint phù hợp thường là `GET /v1/courses?limit=2` với scope `courses:read`. Không dùng `POST /payments/refunds`, `DELETE /users` hay `POST /notifications/send` làm bài kiểm tra kết nối đầu tiên.

## 11. Quản lý secrets khi bắt đầu

Những thông tin phải bảo vệ gồm:
- API key;
- OAuth client secret;
- Access/refresh token;
- mTLS private key;
- Cookie/session token;
- Webhook signing secret;
- Signed URL có quyền truy cập tài nguyên.

Tránh đặt chúng trong:
- Source code và commit history;
- URL query string;
- Tài liệu hướng dẫn và ví dụ copy-paste;
- Ticket hỗ trợ hoặc screenshot;
- Log/trace/metrics;
- Frontend bundle hoặc mobile app nếu là confidential secret.

Biến môi trường thuận tiện nhưng **không phải secret vault tự thân**; có thể lộ qua process inspection, command history hoặc CI logs. Dùng secret manager và quyền tối thiểu theo môi trường.

### 11.1. Rotation và revocation

Cần biết ai được rotate, thời gian chuyển từ secret cũ sang mới, cách thu hồi, xử lý sự cố rò rỉ và audit. Nếu secret lộ, **xóa khỏi README không đủ**: phải revoke/rotate và kiểm ảnh hưởng.

## 12. Request HTTP GET đầu tiên

```http
GET /v1/courses?limit=2 HTTP/1.1
Host: sandbox.api.example.test
Authorization: Bearer SANDBOX_ACCESS_TOKEN_REDACTED
Accept: application/json
User-Agent: example-learning-client/1.0
```

Diễn giải:

| Thành phần | Vai trò | Lỗi hay gặp |
| --- | --- | --- |
| `GET` | Phương thức truy xuất tài nguyên. | Gọi POST nhầm route GET. |
| `/v1/courses` | Path và API version. | Đọc docs v2 rồi gọi v1. |
| `limit=2` | Query có giới hạn. | Dùng tên param không tồn tại hoặc vượt maximum. |
| `Host` | Domain sandbox. | Gọi production hoặc sai region. |
| `Authorization` | Bearer token được cấp đúng flow. | Hết hạn, issuer/audience không khớp. |
| `Accept` | Response JSON mong muốn. | Chọn media type không được hỗ trợ. |
| `User-Agent` | Nhận diện client theo policy. | Coi đây là bằng chứng authentication. |

Với GET không có body thông thường **không cần `Content-Type: application/json`**. `Accept` mô tả **điều client muốn nhận**, còn `Content-Type` mô tả **body đang được gửi** khi có body.

### 12.1. Giải thích response

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-Id: req_demo_002
Cache-Control: private, no-store

{
  "items": [
    {
      "courseId": "course_demo_101",
      "title": "API Fundamentals",
      "status": "PUBLISHED"
    }
  ],
  "nextCursor": null
}
```

`200` nói request đọc thành công. Kiểm:
- `Content-Type` và schema;
- `items` là array, field/enum đúng tài liệu;
- `nextCursor` theo contract;
- Không có dữ liệu tenant khác;
- `X-Request-Id` nếu provider hỗ trợ;
- Không có dấu hiệu response bị cache sai người.

Không giả định field JSON có thứ tự cố định. Không suy rằng `200` luôn có body JSON: `204 No Content` hoặc các status khác cần xử lý riêng theo contract.

## 13. Chạy curl đầu tiên an toàn

Các biến sau phải được cấu hình trước từ nguồn được phép:
- `API_BASE_URL` = sandbox API URL đã xác minh.
- `ACCESS_TOKEN` = token hợp lệ được quản lý an toàn.

Ví dụ shell kiểu Bash:

```bash
# Không in giá trị ACCESS_TOKEN.
test -n "$API_BASE_URL" || {
  echo "Missing API_BASE_URL" >&2
  exit 1
}
test -n "$ACCESS_TOKEN" || {
  echo "Missing ACCESS_TOKEN" >&2
  exit 1
}

curl --request GET \
  --url "$API_BASE_URL/v1/courses?limit=2" \
  --header "Authorization: Bearer $ACCESS_TOKEN" \
  --header "Accept: application/json" \
  --include \
  --show-error
```

`--include` hiển thị status/headers cùng body. `--show-error` hiển thị lỗi transport khi có. **cURL có thể trả exit code 0 dù HTTP status là 401/403/500**, tùy options; cần kiểm HTTP status hoặc dùng `--fail-with-body` nếu phiên bản cURL hỗ trợ.

### 13.1. Chốt môi trường trước khi gọi

Một script nghiêm túc nên có **allowlist môi trường** và từ chối gọi nếu base URL không rõ. Không tự đặt fallback sang production khi `API_BASE_URL` rỗng.

### 13.2. Không vô tình in secret vào hỗ trợ

Response/cURL trace có thể chứa header và dữ liệu nhạy cảm nếu bật debug. Chỉ gửi cho support bản ghi **đã redact**; đặc biệt không gửi `Authorization`, cookies, raw PII hoặc client secret.

## 14. PowerShell trên Windows: curl.exe khác alias curl

Trên Windows PowerShell 5.1, `curl` có thể trỏ đến `Invoke-WebRequest`, không phải cURL CLI. Nếu tài liệu dùng flags cURL chuẩn, gọi `curl.exe` khi đã được cài.

Ví dụ PowerShell dạng một lệnh:

```powershell
$apiBase = $env:API_BASE_URL
$token = $env:ACCESS_TOKEN
if ([string]::IsNullOrWhiteSpace($apiBase)) { throw "Missing API_BASE_URL" }
if ([string]::IsNullOrWhiteSpace($token)) { throw "Missing ACCESS_TOKEN" }
if ($apiBase -ne "https://sandbox.api.example.test") {
  throw "Refusing an unapproved target environment"
}
curl.exe --request GET --url "$apiBase/v1/courses?limit=2" --header "Authorization: Bearer $token" --header "Accept: application/json" --include --show-error
```

Tên miền trong điều kiện kiểm tra chỉ là **giả lập**; tích hợp thật phải cấu hình allowlist từ provider đúng môi trường.

Hoặc dùng PowerShell cmdlet:

```powershell
$headers = @{
  Authorization = "Bearer $env:ACCESS_TOKEN"
  Accept = "application/json"
}
$result = Invoke-RestMethod -Method Get -Uri "$env:API_BASE_URL/v1/courses?limit=2" -Headers $headers
$result.items | Select-Object courseId, title, status
```

Việc xử lý non-2xx và lấy status/headers từ `Invoke-RestMethod` có thể khác theo phiên bản PowerShell; hãy xử lý exception hoặc dùng `Invoke-WebRequest` khi cần thông tin hỗ trợ đầy đủ.

## 15. Client backend JavaScript: gửi và kiểm response

Ví dụ **Node.js ở backend** có global `fetch` và `AbortSignal.timeout`, dùng token từ môi trường an toàn; không phải code để nhúng client secret vào frontend:

```js
const apiBase = process.env.API_BASE_URL;
const token = process.env.ACCESS_TOKEN;
const sandboxAllowlist = ["https://sandbox.api.example.test"];

async function listCourses() {
  if (!apiBase || !token) throw new Error("Missing API configuration");
  if (!sandboxAllowlist.includes(apiBase)) {
    throw new Error("Unapproved environment");
  }

  const url = new URL("/v1/courses", apiBase);
  url.searchParams.set("limit", "2");

  const response = await fetch(url, {
    method: "GET",
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/json"
    },
    signal: AbortSignal.timeout(10_000)
  });

  const requestId = response.headers.get("x-request-id");
  const contentType = response.headers.get("content-type") || "";
  const raw = await response.text();

  let body = null;
  if (raw.length > 0 && contentType.includes("json")) {
    try {
      body = JSON.parse(raw);
    } catch {
      throw new Error("Invalid response JSON; requestId=" + requestId);
    }
  }

  if (!response.ok) {
    const code = body?.code || "HTTP_ERROR";
    throw new Error(
      "API failure: " + response.status +
      ", code=" + code + ", requestId=" + requestId
    );
  }

  if (!body || !Array.isArray(body.items)) {
    throw new Error("Unexpected courses schema; requestId=" + requestId);
  }
  return { items: body.items, nextCursor: body.nextCursor ?? null };
}
```

Đây là **minh họa**. Chưa có token refresh, per-operation monitoring, backoff, schema validation đầy đủ, media type parsing chuẩn, retry policy hoặc xử lý AbortError. Trong production, dùng SDK/client được phê duyệt và không log token/raw body chứa dữ liệu cá nhân.

### 15.1. Không parse mọi 2xx thành JSON

`204` không có body; `304` mang ngữ nghĩa conditional cache; một endpoint download có thể trả PDF/stream. Parser phải xem **status và media type** trước khi quyết định parse.

### 15.2. Đừng coi code ví dụ là bằng chứng API có thật

Không thể chạy các lệnh này thành công với `example.test` và token `REDACTED`. Người học phải dùng sandbox và credential **chính thức** được provider cấp.

## 16. Nguồn xác thực và quyền được kiểm theo đường đi

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant A as Resource Server
    participant P as Authorization / Policy
    participant DB as Data Store
    C->>G: GET + Bearer token
    G->>A: Route tới API version/môi trường
    A->>P: Validate token issuer/audience/expiry/scope
    P-->>A: Principal và claims đã xác minh
    A->>P: Kiểm action, tenant, resource
    P-->>A: Permit/Deny
    alt Permit
        A->>DB: Query theo tenant/resource scope
        DB-->>A: Dữ liệu hợp lệ
        A-->>C: 200 + JSON
    else Deny
        A-->>C: 401/403/404 theo policy
    end
```

Dù gateway đã validate token, resource server vẫn phải bảo vệ **object-level authorization**, tenant isolation, field-level privacy và trạng thái tài nguyên. Không chấp nhận một `tenantId` tùy ý từ query/header làm chứng cứ cấp quyền.

## 17. Đọc OpenAPI để biết request nào là hợp lệ

Đây là một đặc tả **rút gọn, giả lập** minh họa cách provider công bố first call:

```yaml
openapi: 3.1.0
info:
  title: Example Learning API
  version: 1.0.0
servers:
  - url: https://sandbox.api.example.test
    description: Sandbox, synthetic data
  - url: https://api.example.test
    description: Production
paths:
  /v1/courses:
    get:
      operationId: listCourses
      summary: Đọc danh sách khóa học được phép truy cập
      security:
        - ClientCredentials:
            - courses:read
      parameters:
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          required: false
          schema:
            type: string
      responses:
        "200":
          description: Danh sách khóa học theo trang
          headers:
            X-Request-Id:
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [items, nextCursor]
                properties:
                  items:
                    type: array
                    items:
                      type: object
                      required: [courseId, title, status]
                      properties:
                        courseId: {type: string}
                        title: {type: string}
                        status:
                          type: string
                          enum: [DRAFT, PUBLISHED, ARCHIVED]
                  nextCursor:
                    type:
                      - string
                      - "null"
        "400":
          description: Query không hợp lệ
        "401":
          description: Thiếu hoặc sai credential
        "403":
          description: Không đủ quyền
        "429":
          description: Quá giới hạn lưu lượng
components:
  securitySchemes:
    ClientCredentials:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://sandbox.auth.example.test/oauth2/token
          scopes:
            courses:read: Đọc khóa học trong phạm vi được cấp
```

### 17.1. Tìm đúng thông tin trong spec

- `servers[].url`: danh sách base URLs; chọn đúng môi trường, không suy token có thể dùng chéo.
- `paths./v1/courses.get`: endpoint, method, operation ID, summary.
- `security`: OAuth client credentials và scope `courses:read`.
- `components.securitySchemes`: cơ chế cấp token và token URL.
- `parameters`: `limit`/`cursor` với bounds/default.
- `responses.200.content.application/json`: response body và schema.
- `responses.401`/`403`/`429`: những nhánh client phải chuẩn bị xử lý.
- `info.version` là **phiên bản tài liệu đặc tả**; không mặc nhiên là API major path.

### 17.2. Spec không thay thế kiểm thử với sandbox

OpenAPI không bảo đảm:
- Sandbox có sẵn course seed;
- Token đã được cấp quyền tenant;
- Quota và latency giống production;
- Mọi response thực tế khớp schema;
- Dữ liệu trả về đã được kiểm object-level authorization.

Vì vậy lời gọi đầu tiên vừa kiểm **cấu hình consumer**, vừa có thể phát hiện **contract drift** ở provider. Khi sai khác, ghi lại evidence an toàn thay vì viết parser chấp nhận mọi schema mới một cách mù quáng.

## 18. Phân biệt lỗi HTTP để sửa đúng bước

| HTTP status | Khả năng thường gặp | Điều cần kiểm đầu tiên |
| --- | --- | --- |
| **`400 Bad Request`** | Query/header/body không đúng contract. | Kiểu, bounds, default, required fields. |
| **`401 Unauthorized`** | Thiếu/invalid/expired credential. | Auth scheme, token source, issuer/audience/expiry. |
| **`403 Forbidden`** | Caller không có quyền trên action/resource. | Scope, role, tenant và object ownership. |
| **`404 Not Found`** | Sai path/version/ID hoặc resource bị ẩn. | Base URL, route, tenant, quyền, test fixture. |
| **`405 Method Not Allowed`** | Method không hỗ trợ cho URI. | GET/POST/PATCH đúng OpenAPI chưa? |
| **`406 Not Acceptable`** | Response media type không đáp ứng `Accept`. | Accept/version/format. |
| **`409 Conflict`** | Trạng thái nghiệp vụ hoặc idempotency conflict. | Business state/duplicate intent. |
| **`412 Precondition Failed`** | `If-Match` hoặc precondition không đạt. | Representation ETag/concurrent update. |
| **`415 Unsupported Media Type`** | Server không hỗ trợ Content-Type body request. | Content-Type/encoding. |
| **`422 Unprocessable Content`** | Syntax hợp lệ nhưng không thỏa semantic constraints. | Business validation theo API. |
| **`429 Too Many Requests`** | Rate/quota/concurrency policy. | Retry-After và quota đã cấp. |
| **`500 Internal Server Error`** | Server gặp lỗi nội bộ. | Request ID, provider support. |
| **`502 Bad Gateway`** | Gateway nhận upstream response không hợp lệ. | Trạng thái dependency/gateway. |
| **`503 Service Unavailable`** | Provider tạm không sẵn sàng. | Sức khỏe dịch vụ/overload. |
| **`504 Gateway Timeout`** | Gateway hết thời gian chờ upstream. | Deadline và kết quả chưa rõ của POST. |

**Đây là bảng chẩn đoán, không phải quy tắc rằng mọi API luôn trả đúng một mã cho mỗi lỗi.** Provider cần có taxonomy nhất quán; consumer dựa vào tài liệu của API.

### 18.1. 401: kiểm xác thực, không nới bảo mật

Ví dụ một Bearer challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="learning-api", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://sandbox.api.example.test/problems/invalid-token",
  "title": "Authentication failed",
  "status": 401,
  "code": "INVALID_ACCESS_TOKEN",
  "requestId": "req_demo_401"
}
```

Thử kiểm:
1. `Authorization: Bearer ...` có được gửi đúng không?
2. Token còn hiệu lực không?
3. Issuer và audience có thuộc sandbox này không?
4. Token type/scheme có khớp provider không?
5. Credential đã bị revoke/rotate chưa?
6. Header có bị proxy hoặc client middleware loại bỏ không?

Không đính token thật vào support ticket để “kiểm giùm”, không tắt TLS hoặc bỏ token validation.

### 18.2. 403: kiểm scope lẫn tenant/resource

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type": "https://sandbox.api.example.test/problems/forbidden",
  "title": "Insufficient permission",
  "status": 403,
  "code": "INSUFFICIENT_PERMISSION",
  "requestId": "req_demo_403"
}
```

Một token có scope `courses:read` vẫn có thể không được đọc course của tenant khác. Nếu caller đã xác thực nhưng không có quyền, **xin token y hệt thường không sửa được lỗi**. Cần kiểm client registration, scope grants, tenant membership, object ownership và resource state.

### 18.3. 404: không dò ID ngoài quyền

API có thể trả 404 khi không tìm thấy resource **hoặc** để che sự tồn tại của resource không được phép. Hãy kiểm route/version và ID mẫu chính thức, đối chiếu quyền hợp lệ, không brute-force IDs.

## 19. JSON response, metadata và lỗi nghiệp vụ

Ví dụ một response có payload:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-Id: req_demo_012
Cache-Control: private, no-store

{
  "items": [],
  "nextCursor": null
}
```

Một client cần kiểm:
- **Status**: `200` là thành công đọc request.
- **Content-Type**: server trả định dạng phù hợp Accept.
- **Schema**: `items` là array, cursor nullable đúng contract.
- **Business meaning**: `items=[]` là kết quả hợp lệ trong một số hoàn cảnh.
- **Permissions**: dữ liệu không vượt phạm vi caller.
- **Metadata**: request ID, rate-limit headers nếu provider hỗ trợ.
- **Caching**: tuân Cache-Control cho dữ liệu riêng tư.

### 19.1. Đừng dựa vào vị trí trường JSON

Object JSON không nên được xử lý như record có field theo thứ tự cố định. Client phải đọc theo tên trường, kiểm kiểu và xử lý field optional/null đúng hợp đồng.

### 19.2. `application/problem+json` không giống response thành công

Một response lỗi có thể dùng format problem details với `type`, `title`, `status`, `detail` và các extension như `code`/`requestId`. Đừng parse body 401/403 theo schema `CourseList`, cũng đừng để raw error body được ghi vào log nếu nó có thông tin riêng tư.

### 19.3. Cẩn thận với HTTP 204 và 304

`204 No Content` không có response body. `304 Not Modified` liên quan conditional request/cache validation. Một HTTP client gọi `response.json()` vô điều kiện trên cả hai có thể throw; đó là lỗi của client, không phải cơ chế authentication.

## 20. Từ GET sang POST thử nghiệm có kiểm soát

Sau khi GET đầu tiên thành công, consumer có thể thử một **operation ghi trong sandbox** nếu provider cấp quyền, có fixtures và chính sách cleanup rõ ràng.

Ví dụ nhận yêu cầu cấp chứng chỉ:

```http
POST /v1/certificate-requests HTTP/1.1
Host: sandbox.api.example.test
Authorization: Bearer SANDBOX_ISSUE_TOKEN_REDACTED
Content-Type: application/json
Accept: application/json
Idempotency-Key: demo-cert-cmp-8245-01

{
  "completionAttemptId": "cmp_demo_8245",
  "templateId": "tmpl_demo_1"
}
```

Response giả định:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/certificate-requests/cerq_demo_8245
X-Request-Id: req_demo_202
Cache-Control: no-store

{
  "operationId": "cerq_demo_8245",
  "processingStatus": "PENDING",
  "statusUrl": "/v1/certificate-requests/cerq_demo_8245"
}
```

`202` ở đây **không có nghĩa chứng chỉ đã được cấp**: chỉ xác nhận request được tiếp nhận xử lý theo hợp đồng. Nếu API thực sự tạo tài nguyên ngay lập tức, `201 Created` có thể phù hợp hơn. Chọn status theo **mốc hoàn tất**, không chỉ theo method POST.

### 20.1. Vì sao idempotency key cần thiết?

Giả sử POST đã được server tiếp nhận, nhưng response mất giữa mạng. Consumer không biết đã tạo operation hay chưa. Khi retry **cùng ý định**:
- Giữ **cùng key** trong thời hạn/scope provider hỗ trợ.
- Không tạo key mới chỉ vì timeout.
- Không tái sử dụng key cũ cho một ý định **khác**.
- Nếu dùng lại key với payload khác, provider nên có chính sách conflict rõ.
- Lưu operation/business ID nếu response đã nhận.

`Idempotency-Key` là tên header được nhiều API áp dụng nhưng **không tự có cùng behavior ở mọi provider**; tuân hợp đồng về TTL, scope, dedup và fingerprint.

### 20.2. Những điều cần xác minh trước first POST

- Token có scope viết/cấp chứng chỉ phù hợp, không mặc định dùng `courses:read`.
- Tenant/attempt/template ID là dữ liệu synthetic thuộc quyền.
- Operation không gửi email/SMS/notification thật khi chưa được phép.
- Có quota, rate limit, cleanup/retention policy.
- Có đường đối soát nếu response mất.
- Có quyền đọc trạng thái operation/result.
- Không chạy lại thử nghiệm vô hạn khi gặp lỗi.

## 21. Nhận diện trạng thái tác vụ bất đồng bộ

Đọc operation theo URL được cấp:

```http
GET /v1/certificate-requests/cerq_demo_8245 HTTP/1.1
Host: sandbox.api.example.test
Authorization: Bearer SANDBOX_ACCESS_TOKEN_REDACTED
Accept: application/json
```

Một kết quả terminal success:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "cerq_demo_8245",
  "processingStatus": "SUCCEEDED",
  "result": {
    "certificateId": "cert_demo_8245",
    "href": "/v1/certificates/cert_demo_8245"
  }
}
```

Hai tầng thành công cần phân biệt:
- `HTTP 200`: đã **đọc trạng thái operation** thành công.
- `processingStatus=SUCCEEDED`: công việc đạt **mốc nghiệp vụ cuối** do provider định nghĩa.

Nếu response là `200` nhưng `processingStatus=FAILED`, nghiệp vụ **đã thất bại**. Nếu `PENDING`/`RUNNING`, cần chờ theo contract, không báo cấp chứng chỉ thành công.

### 21.1. Polling có giới hạn

- Tôn trọng polling interval hoặc `Retry-After` khi có ý nghĩa.
- Dùng backoff/jitter và deadline tổng.
- Phân biệt `429`, `503` với `401`/`403`.
- Dừng ở terminal state.
- Hết deadline polling nghĩa **chưa biết kết quả**, không phải chắc chắn failed.
- Không gửi lại POST chỉ vì status vẫn PENDING.

Nếu provider có webhook, cần xác thực/chữ ký và dedup; webhook là **một HTTP request khác** từ provider, không phải response cuối của POST ban đầu. Cần đường GET status để đối soát khi webhook không đến.

## 22. Lời gọi collection đầu tiên và pagination

Một GET danh sách có thể trả:

```json
{
  "items": [
    {"courseId": "course_demo_101", "title": "API Fundamentals"}
  ],
  "nextCursor": "opaque_demo_cursor"
}
```

Trang tiếp:

```http
GET /v1/courses?limit=2&cursor=opaque_demo_cursor HTTP/1.1
Host: sandbox.api.example.test
Authorization: Bearer SANDBOX_ACCESS_TOKEN_REDACTED
Accept: application/json
```

Quy tắc:
- Cursor là **opaque** nếu contract nói vậy, không tự decode/chỉnh sửa.
- Giữ filter/sort/tenant context theo quy tắc provider.
- Không dùng cursor như credential cấp quyền.
- Tôn trọng page size maximum, không yêu cầu “all” không giới hạn.
- Collection eventual có thể thay đổi khi phân trang; cursor không tự chứng minh snapshot.
- `nextCursor=null` và field không tồn tại chỉ tương đương nếu schema định nghĩa vậy.

Quickstart đầu có thể chỉ đọc một trang; tích hợp đồng bộ toàn bộ phải theo pagination và consistency contract.

## 23. Vòng đời token và quyền: lỗi có thể xuất hiện sau lần gọi đầu

Các tình huống:
- Token hết hạn;
- Credential bị rotate/revoke;
- Client giữ token cũ trong memory/cache qua deploy;
- Issuer/audience không khớp do đổi region/env;
- Quyền tenant bị thu hồi;
- Clock skew làm đánh giá thời gian sai;
- Concurrent requests cùng làm mới token gây stampede.

### 23.1. Hướng dẫn xử lý

1. Dựa vào `expires_in` hoặc cơ chế hạn dùng được công bố.
2. Làm mới/lấy token sớm có biên thích hợp cho clock skew/network.
3. Với client credentials, lấy token mới theo flow; **không tự giả định có refresh token**.
4. Hạn chế số request đồng thời làm mới; dùng token cache an toàn.
5. Không retry 401 vô hạn với cùng credential sai.
6. Khi scope/tenant bị thu hồi, **không** dùng cache Permit cũ để vượt quyền.
7. Log lý do phân loại ở mức an toàn, không ghi raw token hoặc credential metadata nhạy cảm.

### 23.2. Quyền ít vẫn cần quản lý chặt

Một token chỉ có `courses:read` vẫn có thể đọc danh mục riêng của tổ chức. Không coi read-only token là “không cần bảo vệ”.

## 24. Rate limit, retry và timeout

Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 3

{
  "type": "https://sandbox.api.example.test/problems/rate-limited",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED"
}
```

`Retry-After: 3` đưa gợi ý chờ (giây) theo semantics HTTP; nó **không cam kết** sau ba giây mọi request đều thành công. Consumer cần:
- Retry budget và deadline tổng;
- Exponential backoff với jitter nếu phù hợp;
- Concurrency limit;
- Phân biệt lỗi không retry (401 chưa có cách cấp token mới, 403, validation 400/422) và lỗi tạm thời;
- Kiểm idempotency cho write attempts.

### 24.1. Timeout sau GET và timeout sau POST khác nhau

GET read-only thường có thể retry an toàn hơn theo HTTP semantics và điều kiện hạ tầng, trong khi POST có side effects có thể **đã commit** trước khi client timeout.

`502`/`503`/`504` hoặc connection reset sau POST không phải bằng chứng rollback. Đối soát theo idempotency key, operation ID hoặc business ID trước khi quyết định phát lệnh mới.

### 24.2. Đừng biến quickstart thành load test

Một lần GET hợp lệ nhằm chứng minh kết nối/auth/schema. Đừng cố gửi hàng nghìn request/s để “chắc API hoạt động”; kiểm thử tải cần kế hoạch riêng, môi trường được phép và safety gates.

## 25. Lỗi DNS, TLS, proxy và CORS không phải cùng một thứ

Có những lỗi xảy ra **trước khi có HTTP response**:
- DNS không phân giải được host;
- Connection refused;
- TLS certificate validation failed;
- Proxy bị chặn/không đăng nhập;
- Connection reset;
- Network timeout trước response header.

### 25.1. Trình tự chẩn đoán

1. Kiểm base URL và region.
2. Kiểm DNS, VPN, firewall, IP allowlist theo provider.
3. Kiểm HTTPS/TLS hostname và trust chain.
4. Nếu provider dùng mTLS, kiểm client certificate/key đúng scope.
5. Kiểm proxy forwarding header/credential theo hạ tầng.
6. Sau khi transport hoạt động, mới kiểm token/authorization.
7. Ghi lỗi **đã redact** và request ID nếu có, nhờ hỗ trợ đúng kênh.

**Không dùng `curl --insecure`/`-k` để sửa lỗi certificate** trong quy trình chuẩn. Nó bỏ xác minh server, khiến Bearer token/secret có thể bị gửi tới điểm cuối giả mạo. Nếu sandbox dùng CA nội bộ, cần cấu hình trust store/CA bundle chính thức.

### 25.2. CORS chỉ được browser enforce trong ngữ cảnh thích hợp

Một backend gọi API qua cURL/Node.js không thường bị chặn bởi **browser same-origin policy**. Nếu cURL được mà SPA bị CORS, cần kiểm:
- `Access-Control-Allow-Origin` có khớp origin được phép;
- Preflight method/headers;
- `Authorization` hoặc custom version headers có được cho phép;
- Credential mode, cookie flags/CSRF nếu dùng session;
- Không dùng wildcard cùng credentialed requests khi không hợp lệ.

Không bật CORS wildcard hoặc bỏ authentication chỉ để trình duyệt “chạy được”.

## 26. Sandbox mock có giới hạn: một GET 200 không phải production readiness

Sandbox có thể:
- Trả dữ liệu seed cố định hoặc fake responses;
- Reset dữ liệu định kỳ;
- Không gửi webhook thật;
- Không chạy worker cấp chứng chỉ thật;
- Có quota thấp hoặc khác production;
- Không kiểm mọi điều kiện của provider ngoài;
- Có endpoint thử một số thao tác có side effect thật theo policy.

### 26.1. Kết quả 200 chứng minh được gì?

Một GET 200 đúng schema chứng minh cấu hình **sandbox first call** hoạt động với identity/tenant/fixture đã chọn. Nó **không tự chứng minh**:
- Production token, issuer, audience và IAM đã sẵn;
- Production DNS/firewall/region đúng;
- Quota sản xuất đủ;
- PII handling đạt yêu cầu;
- Workflow async/webhook/tải thực được kiểm;
- SDK xử lý đầy đủ mọi status/error/edge case.

### 26.2. Cần mô tả giới hạn trong quickstart

Provider nên nêu rõ dữ liệu seed, những thao tác mock, reset schedule, retention, quota và cách xử lý sự cố. Consumer không suy từ nhãn “sandbox” rằng thao tác gửi SMS, tạo refund hoặc xóa user luôn vô hại.

## 27. Evidence pack để báo hỗ trợ mà không lộ secret

Một yêu cầu hỗ trợ hữu ích có thể dùng:

```json
{
  "environment": "sandbox",
  "apiVersion": "v1",
  "method": "GET",
  "routeTemplate": "/v1/courses",
  "queryShape": "limit=2",
  "utcObservedAt": "2026-11-27T08:00:00Z",
  "httpStatus": 403,
  "errorCode": "INSUFFICIENT_PERMISSION",
  "requestId": "req_demo_403",
  "authMethod": "oauth2-client-credentials",
  "clientCategory": "backend-service",
  "expected": "200 for an authorized tenant",
  "actual": "403 from sandbox resource server"
}
```

Không đưa vào ticket:
- Authorization/access token/client secret/API key;
- Cookie/session IDs;
- Raw learner PII;
- Private key/certificate;
- Full signed download URL;
- Dữ liệu tenant khác.

### 27.1. Request ID không phải operation ID

- **Request ID:** một HTTP attempt cụ thể, để tra log.
- **Idempotency key:** gắn retry cùng ý định theo policy.
- **Operation ID:** tác vụ đã được tiếp nhận, có trạng thái nghiệp vụ.

Khi một POST bị timeout, request ID giúp điều tra **HTTP attempt**, nhưng không đủ để khẳng định business operation chưa hoặc đã commit nếu không có cách đối soát thêm.

### 27.2. Gặp tài liệu và runtime khác nhau

Ghi OpenAPI/spec version, route/method, môi trường, headers không nhạy cảm, status, schema summary, timestamp và request ID. Provider cần kiểm **contract drift**; consumer không nên tự chấp nhận schema sai đối với tài chính/chứng chỉ/quyền nhạy cảm.

## 28. Hành trình ví dụ: đối tác LMS gọi Courses API

**Bối cảnh giả định:** LMS backend cần đồng bộ những khóa học thuộc tenant được phép.

Provider công bố:
- Sandbox API: `https://sandbox.api.example.test`.
- Sandbox OAuth: `https://sandbox.auth.example.test/oauth2/token`.
- API contract: `v1` trong URL.
- Client type: confidential backend.
- OAuth grant: `client_credentials`.
- Scope: `courses:read`.
- Endpoint đầu tiên: `GET /v1/courses?limit=2`.
- Response: JSON `items` và `nextCursor`.
- Tenant ID: `tenant_demo_a` được server ràng buộc qua quyền đã xác minh.
- Error body có `code` và `requestId`.

### 28.1. Các bước đúng

1. Nhận tài liệu và xác minh version, môi trường.
2. Đăng ký sandbox client và quyền `courses:read` trong tenant thử.
3. Lưu client secret trong vault.
4. Lấy Bearer token từ sandbox issuer.
5. Gửi GET với `Accept: application/json`.
6. Nhận 200, parse `items`, xác minh schema và scope tenant.
7. Ghi status, request ID và duration, không log token.
8. Thử trường hợp token hết hạn/thiếu scope nếu được phép.
9. Thử pagination và data-empty.
10. Sau khi có đủ bằng chứng, xây SDK và production readiness riêng.

### 28.2. Lần đầu gặp 401

Consumer dùng token của production issuer để gọi sandbox. Resource server từ chối vì issuer/audience không khớp. Không “khắc phục” bằng cách bỏ kiểm audience; cần dùng token sandbox đúng đăng ký.

### 28.3. Lần đầu gặp 403

Token hợp lệ có `courses:read`, nhưng client chưa được grant tenant `tenant_demo_a`. Cần quyền tenant thích hợp; không tăng scope thành admin vô điều kiện.

### 28.4. Trả 200 nhưng mảng rỗng

Có thể chưa có course visible, filter sai hoặc policy chỉ cho xem subset. Hỏi provider về fixture, không thử ID ngẫu nhiên của tổ chức khác.

### 28.5. Kết quả đầu tiên đạt tiêu chí

GET trả 200 JSON đúng schema, course thuộc tenant được cấp quyền, request ID có thể đối chiếu và script có thể lặp lại mà không cần lộ secret. Đây là mốc **đủ để bắt đầu tích hợp**, chưa phải chứng nhận toàn bộ production readiness.

## 29. Điều kiện chuyển từ sandbox sang production

Một checklist readiness cần:
- Production client registration và secret riêng;
- Token issuer/audience đúng;
- Production region, allowlist/mTLS và tenant grants;
- API version/SDK đã chốt;
- Timeout/retry/backoff/idempotency;
- Pagination, data consistency và schema validation;
- 401/403/404/429/5xx handling;
- Monitoring errors, p95/p99 latency và correlation IDs;
- Webhook signature/retention nếu có;
- PII privacy, encryption, log retention;
- Quota và SLA/SLO của provider;
- Runbook, kênh hỗ trợ, rollback và incident response;
- Negative tests và permission isolation;
- Bản xác nhận hành vi sandbox mock khác production.

**Không chỉ thay chuỗi `sandbox.api` thành `api` trong cấu hình** rồi coi đã xong. Credentials, network, data policy và hành vi upstream có thể khác đáng kể.

## 30. Bảng xử lý nhanh theo triệu chứng

| Quan sát | Kiểm điều gì? | Tránh điều gì? |
| --- | --- | --- |
| Không resolve host | Base URL, DNS, proxy, VPN. | Đổi bừa sang production. |
| TLS validation fail | Hostname, certificate chain, trust store. | `--insecure`. |
| 400 | Query/headers/body/version. | Retry không thay đổi input. |
| 401 | Bearer/API key, token expiry, issuer/audience. | Bỏ authentication hoặc gửi secret vào ticket. |
| 403 | Scope, role, tenant/resource grant. | Dùng admin token ngoài quyền. |
| 404 | ID/path/version, visibility, policy. | Dò resource ID khác. |
| 405 | HTTP method. | Cố gửi GET tới POST-only route. |
| 406 | Accept/media type. | Bỏ negotiation không có căn cứ. |
| 415 | Request Content-Type. | Đoán kiểu body. |
| 422 | Business validation. | Bỏ kiểm constraints. |
| 429 | Rate limit/quota. | Thêm concurrency/retry storm. |
| 502/503/504 | Gateway/dependency/unavailable. | Suy POST chắc chắn rollback. |
| 200 + items rỗng | Test fixture, filter, tenant scope. | Tự tạo dữ liệu production. |
| 202 + PENDING | Operation status. | Báo nghiệp vụ đã hoàn tất. |
| 200 nhưng schema sai | Version, content negotiation, contract drift. | Parse tùy tiện hoặc bỏ schema check. |
| Browser CORS error | Preflight/origin/allowed headers/credentials. | Wildcard CORS thiếu kiểm soát. |

## 31. Tiêu chí chấp nhận Given–When–Then

### AC-01 — Quickstart đủ thông tin tự thực hiện first call

```gherkin
Given một consumer mới có tài liệu API
When consumer tìm hướng dẫn lời gọi đầu tiên
Then có sandbox URL, API version, method/path và expected response
And có security scheme, scope và dữ liệu thử phù hợp
And không cần đoán production credential hoặc tenant
```

### AC-02 — Credentials không dùng chéo môi trường

```gherkin
Given sandbox và production có issuer/audience riêng
When client dùng token sandbox gọi production API
Then resource server từ chối theo authentication policy
And không tự chuyển môi trường hoặc bỏ validation
```

### AC-03 — GET đầu tiên thành công và đúng quyền

```gherkin
Given client có token sandbox hợp lệ với courses:read
And client đã được cấp quyền đọc tenant A
When GET /v1/courses?limit=2 tới sandbox
Then response 200 có JSON đúng schema
And dữ liệu trả về không vượt tenant/resource permission
```

### AC-04 — Empty collection hợp lệ

```gherkin
Given một tenant chưa có course visible
When client có quyền gọi GET list
Then API có thể trả 200 cùng items rỗng theo contract
And client không tự coi empty list là lỗi authentication
```

### AC-05 — Không có token phải xử lý 401

```gherkin
Given GET yêu cầu Bearer access token
When client gửi thiếu hoặc sai credential
Then API từ chối theo authentication contract
And không trả dữ liệu được bảo vệ
```

### AC-06 — Token hết hạn không bị retry vô hạn

```gherkin
Given token client đã hết hạn
When API trả 401 invalid_token
Then client không phát lại vô hạn với cùng token
And dùng flow lấy token mới được provider hỗ trợ khi phù hợp
```

### AC-07 — Đúng token nhưng thiếu scope

```gherkin
Given token hợp lệ chỉ có scope courses:read
When caller gọi POST cần certificates:issue
Then API từ chối theo authorization policy
And không coi authentication success là quyền ghi
```

### AC-08 — Cô lập tenant

```gherkin
Given caller chỉ được phép đọc tenant A
When caller thử GET resource của tenant B
Then API không tiết lộ dữ liệu tenant B
And không tin tenantId do caller tự khai làm bằng chứng quyền
```

### AC-09 — JSON đầu vào dùng Content-Type đúng

```gherkin
Given POST được công bố nhận application/json
When client gửi một request body media type không hỗ trợ
Then API từ chối theo contract với lỗi phù hợp
And không đoán schema body từ nội dung không đáng tin
```

### AC-10 — Accept chọn response, không mô tả request body

```gherkin
Given GET endpoint trả JSON
When client gửi Accept application/json không kèm request body
Then response thành công có Content-Type JSON phù hợp
And client không bị yêu cầu Content-Type JSON vô lý cho GET không body
```

### AC-11 — Rate limit được tôn trọng

```gherkin
Given sandbox giới hạn số request của caller
When caller vượt quota
Then API có thể trả 429 theo contract
And client áp retry budget/backoff thay vì tăng tải không giới hạn
```

### AC-12 — Lỗi hỗ trợ có request ID

```gherkin
Given một request hợp lệ gặp 5xx và provider hỗ trợ requestId
When consumer chuẩn bị hỗ trợ
Then có thời điểm, route, HTTP status, errorCode và requestId
And không chia sẻ secret hoặc PII thô
```

### AC-13 — Timeout POST không nhân đôi nghiệp vụ

```gherkin
Given POST với idempotency key K đã được server tiếp nhận
And HTTP response bị mất
When client retry cùng ý định trong scope/TTL hỗ trợ
Then API liên kết với kết quả/operation ban đầu theo contract
And không tạo side effect trùng chỉ vì retry
```

### AC-14 — 202 chưa phải nghiệp vụ thành công

```gherkin
Given POST certificate request trả 202 cùng operationId
When client nhận processingStatus PENDING
Then client không coi chứng chỉ đã được phát hành
And có thể tra operation đến SUCCEEDED hoặc FAILED
```

### AC-15 — Status operation cần phân quyền

```gherkin
Given operation thuộc tenant A
And client tenant B biết operationId
When client B GET operation
Then không trả trạng thái hoặc kết quả nhạy cảm ngoài quyền
And áp policy hiện hành của operation/resource
```

### AC-16 — Không bỏ TLS verification

```gherkin
Given sandbox dùng HTTPS
When server certificate không hợp lệ theo trust policy
Then client không coi kết nối là an toàn
And không gửi credential bằng cách tắt certificate verification
```

### AC-17 — Thông tin support được redact

```gherkin
Given request trả lỗi kèm requestId
When consumer mở ticket hỗ trợ
Then ticket chỉ gồm environment, version, method/path, status, errorCode và mốc thời gian thích hợp
And không chứa Authorization, client secret, cookie hoặc PII
```

### AC-18 — OpenAPI phù hợp runtime

```gherkin
Given provider công bố OpenAPI cho GET courses
When chạy contract test được phép trên sandbox
Then method, parameters, auth và response schema phù hợp spec
And mọi sai khác được ghi nhận để xử lý contract drift
```

### AC-19 — Không gọi nhầm production khi test

```gherkin
Given script integration test thiếu xác nhận environment
When người dùng chạy lệnh thử nghiệm
Then script từ chối hoặc yêu cầu cấu hình sandbox được phép
And không tự fallback sang production URL
```

### AC-20 — Credential rotation an toàn

```gherkin
Given client credential cần rotate
When tích hợp nhận secret mới
Then lưu secret qua kênh quản lý được phê duyệt
And không ghi secret vào repository, logs hoặc support ticket
```

### AC-21 — CORS được cấu hình có chủ đích

```gherkin
Given browser frontend muốn gửi Authorization cross-origin
When preflight không được chấp nhận
Then nhóm kiểm origin, methods, allowed headers và credential mode
And không bật wildcard CORS hoặc bỏ authentication tùy tiện
```

### AC-22 — Cursor tiếp tục đúng phạm vi

```gherkin
Given GET list trả cursor cho tenant A
When client đọc trang tiếp theo
Then giữ filter/sort và quyền theo contract
And cursor không trở thành công cụ xem dữ liệu tenant khác
```

### AC-23 — Sandbox mocks được công bố

```gherkin
Given sandbox dùng mock cho external signing
When client thử cấp chứng chỉ
Then tài liệu nêu rõ side effects nào là mock và giới hạn kiểm chứng
And không tuyên bố production workflow đã được thử toàn bộ
```

### AC-24 — Readiness production được đánh giá riêng

```gherkin
Given lời gọi đầu tiên trên sandbox đã đạt
When đội tích hợp chuẩn bị triển khai production
Then đăng ký production identity, token issuer/audience, quyền và mạng riêng
And kiểm monitoring, error paths, quotas và bảo mật trước go-live
```

## 32. Bài thực hành: tích hợp LMS với Learning API

**Bối cảnh:** Một LMS backend cần đồng bộ khóa học cho một tổ chức. Provider hỗ trợ OAuth client credentials trong sandbox, trả JSON phân trang và yêu cầu quyền `courses:read`.

### 32.1. Nhiệm vụ thực hành

1. Viết bảng onboarding gồm document version, API base URL, auth server, scope, tenant thử, data fixtures, quota và support.
2. Nêu vì sao backend đồng bộ catalog có thể dùng client credentials; khi nào phải dùng authorization code + PKCE.
3. Vẽ chuỗi: lấy token → GET `/v1/courses` → parse JSON → lưu request ID.
4. Viết lệnh curl sử dụng biến môi trường và không hardcode token.
5. Kiểm trường hợp success `items=[]`, phân biệt với 401/403.
6. Mô tả tối thiểu ba nguyên nhân của 401 và ba nguyên nhân của 403.
7. Thiết kế cấu hình để test script không thể gọi nhầm production.
8. Viết response `400`, `401`, `403`, `429` minh họa với errorCode/requestId.
9. Đề xuất cách xin fixture sandbox chính thức nếu không có course visible.
10. Nếu thử POST cấp chứng chỉ, chỉ rõ scope, data synthetic, idempotency key và cách tra operation.
11. Mô tả cách xử lý response POST mất giữa mạng.
12. Thiết kế retry budget/backoff cho `429` và kiểm expiry/token refresh policy.
13. Viết một evidence pack không có secret để báo lỗi schema khác docs.
14. Viết ba Given–When–Then cho success GET, wrong tenant và expired token.
15. Lập checklist production readiness tách khỏi kết quả sandbox.

### 32.2. Đáp án định hướng

Một phương án:
- **GET đầu tiên:** `GET /v1/courses?limit=2`.
- **Auth:** Bearer token cấp bằng client credentials từ **sandbox auth server**, có `courses:read`.
- **Quyền:** server xác minh tenant và resource, không chỉ scope.
- **Expected result:** 200 JSON `items`/`nextCursor`, kể cả danh sách rỗng khi hợp lệ.
- **Error handling:** 401 kiểm identity/token; 403 kiểm scope/tenant/role; 429 backoff có budget.
- **POST:** dùng idempotency key và status endpoint nếu được phép; 202 không phải terminal success.
- **Safety:** giữ secret trong vault, không dùng `--insecure`, không test ở production.
- **Support:** request ID và schema summary đã che dữ liệu.
- **Go-live:** production credentials, region, ACLs, quotas và monitoring được xác nhận riêng.

### 32.3. Một chuỗi kết quả cần giải thích

```text
Lần 1: DNS/TLS failure
  -> Kiểm URL, proxy, trust store; không tắt TLS verification.

Lần 2: 401 INVALID_ACCESS_TOKEN
  -> Kiểm Bearer token, issuer/audience/expiry.

Lần 3: 403 INSUFFICIENT_PERMISSION
  -> Kiểm scope và tenant/resource grant.

Lần 4: 200 {"items":[],"nextCursor":null}
  -> GET hợp lệ, nhưng hiện không có course visible.

Lần 5: 200 {"items":[{"courseId":"course_demo_101"}],"nextCursor":null}
  -> Đã xác minh sample representation thuộc quyền thử nghiệm.
```

Lần 5 đủ chứng minh **first call** với fixture cụ thể, không chứng minh toàn bộ API production đúng hoặc không còn edge cases.

## 33. Những hiểu lầm thường gặp

| Hiểu lầm | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| “Có URL là gọi được ngay.” | Thiếu version, auth, scope, tenant. | Đọc contract và điều kiện tiên quyết. |
| “401 và 403 như nhau.” | Xin token mới không sửa quyền. | Tách authentication và authorization. |
| “Token hợp lệ xem mọi resource.” | Rò dữ liệu tenant. | Kiểm object/tenant permissions. |
| “Client credentials đại diện user.” | Sai mô hình ủy quyền dữ liệu cá nhân. | Token là danh tính app, không tự có user consent. |
| “Client secret có thể ở SPA/mobile.” | Secret bị trích xuất. | Dùng flow public client phù hợp, bảo vệ secret tại backend. |
| “Bearer token chỉ là metadata.” | Credential bị lộ. | Đối xử như secret. |
| “Basic Base64 là mã hóa mạnh.” | Lộ thông tin client nếu thiếu TLS. | TLS và bảo vệ credential là bắt buộc. |
| “Sandbox luôn không có side effects.” | Gửi email/SMS hay tạo phí thật. | Kiểm chính sách provider. |
| “Sandbox token gọi production được.” | Sai issuer/audience và quyền. | Tách client registration. |
| “GET luôn cần Content-Type JSON.” | Gửi header không cần thiết. | Accept chọn response, Content-Type mô tả body. |
| “Items rỗng tức API lỗi.” | Tạo data thật hoặc xin quyền thừa. | Có thể là kết quả đúng theo filter/tenant. |
| “HTTP 200 luôn có JSON body.” | Parse lỗi với 204/304/stream. | Đọc status/media type. |
| “Curl exit 0 nghĩa HTTP thành công.” | Bỏ qua 401/500. | Kiểm HTTP status. |
| “curl trong Windows là cùng CLI.” | Flags lỗi do alias. | Dùng curl.exe/PowerShell cmdlet. |
| “TLS lỗi thì thêm -k.” | Mất xác minh server. | Sửa trust/certificate. |
| “CORS chặn mọi HTTP client.” | Chẩn đoán sai. | Browser enforce CORS, không phải backend thông thường. |
| “403 thì xin quyền admin.” | Vượt least privilege. | Xin đúng action/tenant/resource grant. |
| “202 là cấp chứng chỉ thành công.” | Báo hoàn tất quá sớm. | Tra terminal operation status. |
| “POST timeout nghĩa không ghi gì.” | Tạo duplicate. | Idempotency và đối soát. |
| “Request ID là operation ID.” | Không tra được nghiệp vụ dài. | Phân biệt attempt và job. |
| “OpenAPI tồn tại nghĩa runtime đúng.” | Contract drift bị bỏ qua. | Test end-to-end. |
| “Sandbox first call pass là production ready.” | Bỏ quotas, region, auth và monitoring. | Readiness riêng. |
| “Gửi token vào support cho tiện.” | Lộ credential. | Evidence pack đã redact. |

## 34. Checklist bàn giao quickstart và first call

- [ ] Đã mô tả mục tiêu và endpoint GET đầu tiên **không gây side effect** theo contract.
- [ ] Có sandbox URL, production URL, API version và vùng triển khai nếu cần.
- [ ] OpenAPI/reference docs có method/path/query/headers/schemas/status.
- [ ] Có cơ chế auth đúng theo loại consumer, kèm cách nhận credential an toàn.
- [ ] OAuth flow, token URL, scopes, issuer/audience được provider công bố.
- [ ] Không có secret/token thật trong ví dụ, code, ticket hoặc log.
- [ ] Có tenant/fixtures/dữ liệu synthetic rõ ràng và chính sách reset.
- [ ] Có mô tả mock vs real side effects trong sandbox.
- [ ] Có ví dụ HTTP GET với `Authorization` và `Accept` phù hợp.
- [ ] Có cURL dùng biến môi trường, kiểm HTTP status và không log token.
- [ ] Có lưu ý curl.exe/Invoke-RestMethod trên PowerShell nếu consumer dùng Windows.
- [ ] Có hướng dẫn kiểm JSON schema và trường hợp danh sách rỗng.
- [ ] Có phân biệt 401, 403, 404, 429, 5xx, DNS/TLS và CORS.
- [ ] Có request ID, error code và evidence pack phục vụ support.
- [ ] Có rate limit, retry budget, backoff/Retry-After và timeout phù hợp.
- [ ] GET không đòi quyền admin/ghi khi chỉ kiểm read.
- [ ] Client không tự chuyển sang production khi cấu hình sandbox thiếu.
- [ ] TLS verification được giữ, không dùng `--insecure` làm cách sửa.
- [ ] Browser auth/CORS/PKCE/cookies đúng ngữ cảnh nếu áp dụng.
- [ ] Nếu thử POST, có quyền sandbox, synthetic data, idempotency/cleanup policy.
- [ ] Nếu POST 202, có operation ID/status endpoint và terminal outcome.
- [ ] Không kết luận POST rollback chỉ vì response timeout/5xx.
- [ ] Có hướng dẫn pagination, filter, data freshness và default bounds.
- [ ] Có token expiry, rotation, revocation và secret incident process.
- [ ] Có negative tests cho wrong token, wrong tenant, wrong scope và invalid input.
- [ ] Có cách xử lý schema/runtime khác OpenAPI mà không âm thầm bỏ validation.
- [ ] Có kênh hỗ trợ, nơi dùng request ID và cách bảo vệ PII.
- [ ] Production readiness được kiểm riêng về auth, network, quotas, privacy, observability.
- [ ] Ví dụ ghi rõ domain/credential giả, không thể gọi trực tiếp.

**Ghi nhớ:** Lời gọi API đầu tiên nên bắt đầu từ **đặc tả đúng phiên bản**, **sandbox và tenant đúng**, **cơ chế xác thực phù hợp loại consumer**, credential được quản lý an toàn và một **GET read-only có quyền tối thiểu**. Kết quả thành công cần đúng **HTTP status, media type, schema, dữ liệu và phạm vi quyền**; lỗi phải được phân loại bằng status, error code và request ID mà không lộ bí mật. Sau mốc GET đầu tiên, mới mở rộng sang **pagination, POST với idempotency, async operation, retry và quy trình production readiness** để giữ toàn vẹn hợp đồng tích hợp về dữ liệu, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích.

