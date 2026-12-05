# Introspection endpoint

Trong hệ thống OAuth 2.0 sử dụng **opaque access token**, **introspection endpoint** là giao diện do **Authorization Server (AS)** cung cấp để bên được ủy quyền, thường là **Resource Server (RS)**, kiểm tra một token có đang hoạt động hay không và đọc metadata phù hợp để đưa ra quyết định cấp quyền. Cơ chế này được mô tả trong **RFC 7662 — OAuth 2.0 Token Introspection**.

Đây là thành phần trọng yếu của kiến trúc xác thực token: khả năng sẵn sàng của endpoint ảnh hưởng trực tiếp tới API, độ mới của trạng thái token quyết định tốc độ phát hiện thu hồi, còn cách công bố metadata ảnh hưởng tới bảo mật của chủ thể, scope và audience. Bài thuộc chương **Thành phần hệ thống** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, giúp hiểu cách RS xác minh opaque access token, so sánh với JWT và thiết kế thời hạn, thu hồi, caching, xử lý lỗi an toàn.

> **Điểm mấu chốt:** Introspection là **truy vấn trạng thái và thuộc tính token từ nguồn tin cậy**, không phải thao tác “giải mã opaque token”. Kết quả `active: true` là điều kiện để tiếp tục xét quyền, không phải giấy phép truy cập mọi tài nguyên.

## 1. Endpoint nằm ở đâu trong mô hình OAuth 2.0?

Giả sử client muốn truy cập dữ liệu đơn hàng tại Orders API:

- **Client** giữ một access token đã nhận qua luồng OAuth 2.0 phù hợp và gửi nó trong `Authorization: Bearer ...`.
- **Resource Server** nhận request, xác định quyền cần cho thao tác và kiểm tra token.
- **Authorization Server** quản lý trạng thái token, metadata và endpoint introspection.
- **Introspection endpoint** nhận token từ RS đã xác thực, tra cứu và đánh giá trạng thái, rồi trả lại thông tin RS được phép biết.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server (Orders API)
    participant I as AS - Introspection endpoint
    participant S as Kho trạng thái token
    C->>R: GET /orders/42 + Bearer token
    R->>R: Tra cache token hợp lệ
    opt Không có cache còn hạn
        R->>I: POST /introspect + token + xác thực RS
        I->>I: Xác thực và cấp quyền bên hỏi
        I->>S: Tra cứu trạng thái và metadata
        S-->>I: Dữ liệu token
        I-->>R: active + metadata được phép công bố
    end
    R->>R: Kiểm tra active, issuer, audience, scope
    R->>R: Kiểm tra quyền trên đơn hàng 42
    R-->>C: Dữ liệu hoặc lỗi truy cập
```

**Client không cần truy vấn introspection trực tiếp để truy cập API.** Luồng quan trọng là giao tiếp backend-to-backend giữa RS và AS. Nếu endpoint được công bố trên mạng, nó vẫn phải được bảo vệ bởi xác thực và phân quyền của bên gọi; không nên mở khả năng kiểm tra token tùy ý cho mọi ứng dụng.

### Introspection endpoint khác endpoint OAuth nào?

| Endpoint | Chức năng chính | Kết quả |
|---|---|---|
| Authorization endpoint | Điều phối bước cấp quyền có tương tác khi luồng yêu cầu | Authorization code hoặc kết quả luồng |
| Token endpoint | Cấp access token và các token liên quan theo grant | Token response |
| **Introspection endpoint** | Truy vấn token còn hoạt động và metadata nào được phép đọc | `active` và các trường được công bố |
| Revocation endpoint (RFC 7009) | Tiếp nhận yêu cầu vô hiệu hóa token theo chính sách | Trạng thái xử lý yêu cầu thu hồi |

Introspection **không tự thu hồi token**; lệnh thu hồi và lệnh kiểm tra trạng thái có mục đích khác nhau. AS có thể triển khai các endpoint này cùng một dịch vụ hoặc phân tách hạ tầng.

## 2. Hợp đồng request introspection theo RFC 7662

Một request minh họa:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_k8M4rW2jP7x...&token_type_hint=access_token
```

Trong đó:

| Thành phần | Vai trò |
|---|---|
| `POST` | Phương thức truy vấn trạng thái token |
| `/oauth2/introspect` | Đường dẫn ví dụ; URL thực tế do AS công bố hoặc cấu hình, RFC không yêu cầu tên đường dẫn cố định |
| `Content-Type: application/x-www-form-urlencoded` | Định dạng mã hóa body yêu cầu |
| `token` | **Bắt buộc**: token mà bên gọi yêu cầu AS kiểm tra |
| `token_type_hint` | **Tùy chọn**: gợi ý loại token, chẳng hạn `access_token`; không chứng minh hiệu lực |
| `Authorization: Basic ...` | Một lựa chọn xác thực RS với AS; có thể thay bằng mTLS, private-key JWT hoặc phương thức được hỗ trợ khác |

**Luôn sử dụng TLS** cho introspection. Token và credential của RS không được ghi vào URL, access log hoặc báo cáo lỗi. Nếu client dùng `token_type_hint` sai, AS có thể tận dụng hint để tối ưu tra cứu nhưng không được xem hint như bằng chứng token hợp lệ.

Không nên cấu hình URL introspection từ dữ liệu người dùng gửi đến API, ví dụ lấy từ claim chưa xác minh hoặc request header. RS cần chọn **endpoint AS tin cậy** theo cấu hình/tenant đã được xác định an toàn, tránh SSRF và chuyển token sang máy chủ ngoài ý muốn.

### Xác thực và ủy quyền bên hỏi

AS cần biết **RS nào đang introspect**. Các lựa chọn tùy thiết kế:

- **HTTP Basic với client ID và secret:** đơn giản nếu secret được bảo vệ, có vòng đời và rotation rõ ràng.
- **Mutual TLS:** RS dùng chứng thư client được AS tin cậy; cần quản lý khóa riêng, chứng thư và thời điểm thay thế.
- **Private-key JWT client authentication:** RS gửi client assertion ký bằng khóa riêng; phải kiểm tra audience, thời hạn và chống phát lại.
- **Cơ chế nội bộ tương đương:** chỉ phù hợp nếu xác thực, phân quyền và bảo vệ đường truyền đầy đủ.

**Xác thực thành công chưa chắc được tra cứu mọi token.** AS có thể giới hạn quyền introspect theo RS, audience, loại token, issuer hoặc tenant. Một RS phục vụ Orders API không nên được quyền tùy ý đọc thông tin của các token chỉ dành cho Billing API.

## 3. Response: `active` có nghĩa gì?

RFC 7662 xác định một đối tượng JSON phản hồi có trường **`active`** kiểu **boolean**. Ví dụ token hoạt động:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "storefront-web",
  "sub": "user-123",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "exp": 1924992000,
  "iat": 1924988400
}
```

Đây là **ví dụ minh họa**, không phải tập trường bắt buộc của mọi AS. Trong RFC 7662, `active` là trường cốt lõi; các trường khác được công bố theo loại token, hợp đồng AS–RS và chính sách quyền xem metadata.

| Trường | Ý nghĩa | Lưu ý cho RS |
|---|---|---|
| `active` | Token đang hoạt động trong ngữ cảnh AS đánh giá | Chỉ chấp nhận **boolean true**, không ép kiểu lỏng |
| `scope` | Các scope được cấp, thường là chuỗi ngăn cách bởi dấu cách | Tách thành từng scope, so khớp chính xác |
| `client_id` | Client OAuth được cấp token | Có ích với client credentials và chính sách ứng dụng |
| `sub` | Chủ thể liên quan token, nếu có | Không giả định luôn là người dùng cuối |
| `aud` | Một audience hoặc danh sách audience token dành cho | So với API đích RS đang bảo vệ |
| `iss` | Định danh issuer | Đối chiếu nếu hợp đồng có yêu cầu, tách miền tin cậy |
| `exp` | Thời điểm hết hạn | Unix timestamp tính theo **giây** |
| `iat` | Thời điểm phát hành | Không thay thế `exp` |
| `nbf` | Thời điểm chưa được dùng trước đó | Nếu có, áp dụng kiểm tra thời gian |
| `token_type` | Kiểu token, ví dụ `Bearer` | Kiểm tra theo ngữ cảnh sử dụng |
| `jti` | Định danh token nếu được AS cung cấp | Có thể hỗ trợ giám sát/truy vết an toàn |
| `username` | Tên đăng nhập nếu được công bố | Thông tin nhạy cảm, không cấp quyền chỉ bằng tên |

Nếu AS trả:

```json
{
  "active": false
}
```

thì RS **phải từ chối token**. AS có thể trả như vậy vì token không tồn tại, đã hết hạn, bị thu hồi hoặc không thể được xác nhận là hoạt động trong ngữ cảnh kiểm tra. Phản hồi tối giản giúp tránh tiết lộ trạng thái hoặc thông tin về token cho caller không có quyền biết.

### Những giá trị không được coi là `active: true`

```json
{"active": "true"}
```

```json
{"active": 1}
```

```json
{"status": "valid"}
```

Chúng không đáp ứng kiểu dữ liệu `active` bắt buộc. RS nên dùng parser JSON và **schema validation nghiêm ngặt**; không cho phép vì chuỗi “true” hoặc một trường tùy biến mang nghĩa gần giống.

Nếu AS không cung cấp những trường RS **cần** để quyết định quyền (ví dụ audience, scope), RS phải dựa vào cơ chế tương đương đã được xác minh theo hợp đồng hoặc **từ chối truy cập**. Không suy đoán quyền từ sự có mặt của `active: true`.

## 4. Luồng xử lý bên trong Authorization Server

Introspection endpoint thường có hai quyết định bảo mật tách biệt: **bên hỏi có quyền xem thông tin không?** và **token có còn hoạt động không?**

```mermaid
flowchart TD
    A["POST /introspect qua TLS"] --> B{"Bên hỏi đã xác thực?"}
    B -- Không --> X["Từ chối request: 401"]
    B -- Có --> C{"Được quyền introspect?"}
    C -- Không --> Y["Từ chối/ẩn thông tin theo chính sách"]
    C -- Có --> D["Tra cứu token an toàn"]
    D --> E{"Token hoạt động và được phép công bố?"}
    E -- Không --> F["200 và active: false"]
    E -- Có --> G["Chọn metadata caller được phép biết"]
    G --> H["200 và active: true cùng metadata"]
```

Trách nhiệm của AS gồm:

1. **Xác thực caller**, kiểm tra credential, chứng thư hoặc assertion.
2. **Cấp quyền introspection** theo RS, tenant, loại token và các chính sách liên quan.
3. **Tra cứu token** trong kho trạng thái hoặc cơ chế xác minh nội bộ.
4. **Đánh giá trạng thái:** đã phát hành hợp lệ, chưa hết hạn, chưa bị thu hồi, đáp ứng các điều kiện thời gian và chính sách AS.
5. **Giảm thông tin phản hồi:** chỉ trả metadata caller được phép biết và RS thực sự cần.
6. **Ghi nhận vận hành:** thời gian phản hồi, kết quả, loại lỗi, định danh correlation; không log raw bearer token.

### Pseudocode phía AS

```text
introspect(request):
    verify_tls_and_method(request)

    caller = authenticate_caller(request)
    if caller == INVALID:
        return HTTP_401

    if not caller.can_introspect:
        return HTTP_403_OR_CONFIGURED_DENIAL

    token = required_form_parameter(request, "token")
    hint = optional_form_parameter(request, "token_type_hint")

    record = secure_lookup(token, hint)

    if record == NOT_FOUND:
        return HTTP_200_JSON({"active": false})

    if not caller_may_learn_status(caller, record):
        return HTTP_200_JSON({"active": false})

    if record.is_revoked or record.is_expired or not record.usable_now:
        return HTTP_200_JSON({"active": false})

    metadata = allowed_metadata_for_caller(caller, record)
    return HTTP_200_JSON({"active": true, ...metadata})
```

Mẫu này chỉ mô tả **luồng thiết kế**. Cách trả lỗi khi caller không có quyền xem token phải tuân theo chính sách của AS và tránh biến endpoint thành công cụ dò token. Tùy kiến trúc, trạng thái cũng có thể phụ thuộc audience hoặc quy tắc tài nguyên.

### Lưu trữ token an toàn

Một opaque token có thể là **handle khó đoán**, sinh bằng bộ tạo số ngẫu nhiên an toàn với entropy đủ cao. AS có thể lưu **fingerprint một chiều** như HMAC của token làm khóa tra cứu, kèm bản ghi có `client_id`, `sub`, `scope`, `aud`, `exp` và cờ thu hồi. Việc này giúp giảm tác động nếu dữ liệu tra cứu bị đọc trái phép, nhưng không thay thế bảo vệ token trong request, bộ nhớ ứng dụng và log.

Không dùng ID tăng tuần tự, email hoặc giá trị công khai làm bearer token; cũng không đưa token gốc vào metrics hoặc traces.

## 5. Resource Server phải làm gì với response?

Với opaque token, RS không có khả năng tự suy ra claims từ chuỗi. Introspection mang lại thông tin từ AS, nhưng **AS và RS có trách nhiệm khác nhau**:

- **AS** trả trạng thái token và metadata được phép.
- **RS** xác minh token phù hợp với **API và hành động hiện tại**, rồi thực thi phân quyền tài nguyên.

Một pipeline tại Orders API:

```text
handle_get_order(request, order_id):
    token = extract_bearer_token(request)

    if token missing or malformed:
        return HTTP_401

    result = read_introspection_cache(token, trusted_as, rs_context)

    if result missing:
        result = introspect_with_authenticated_as(token)

    if result.active is not boolean true:
        return HTTP_401_INVALID_TOKEN

    require_expected_issuer_and_tenant(result)
    require_expected_audience(result.aud, "https://api.example.com/orders")
    require_time_constraints(result.exp, result.nbf)

    scopes = parse_space_delimited_scope(result.scope)
    if "orders:read" not in scopes:
        return HTTP_403_INSUFFICIENT_SCOPE

    principal = derive_principal(result.sub, result.client_id)
    order = load_order(order_id)

    if not may_read(principal, order):
        return HTTP_403_OR_404_BY_POLICY

    return HTTP_200_WITH_ORDER
```

Các kiểm tra cần hiểu rõ:

**Issuer và tenant:** một token đến từ AS khác hoặc tenant khác không được chấp nhận chỉ vì trông giống token hợp lệ. Nếu có nhiều AS, cấu hình lựa chọn AS phải đáng tin cậy, không do client điều khiển tùy ý.

**Audience:** token của Billing API không dùng tại Orders API. `aud` có thể là chuỗi hoặc mảng tùy thông tin AS công bố. RS kiểm tra audience mục tiêu theo hợp đồng.

**Scope:** `scope = "orders:read orders:write"` biểu thị hai scope. Không kiểm tra bằng tìm chuỗi con; `orders:read` không tương đương `orders:read-all`. Endpoint sửa hoặc xóa cần scope phù hợp riêng.

**Quyền nghiệp vụ:** có `orders:read` không có nghĩa được đọc đơn hàng của người khác. RS phải kiểm tra ACL, ownership, quan hệ tổ chức, trạng thái đối tượng và chính sách truy cập liên quan.

**Client credentials:** token được cấp cho một ứng dụng không nhất thiết có `sub` của người dùng cuối. RS cần mô hình principal đúng theo grant và metadata AS cung cấp.

## 6. Phân biệt trạng thái token với lỗi xác minh

Một sai lầm phổ biến là coi mọi kết quả introspection “không thành công” đều là token không hợp lệ, hoặc ngược lại tự cho qua khi AS bị lỗi để giữ uptime. Phải phân loại:

| Tình huống | Diễn giải | Hành động RS |
|---|---|---|
| HTTP `200` + `active: true` | Token đang hoạt động theo AS | Kiểm tra tiếp issuer/tenant, audience, scope, thời gian, quyền nghiệp vụ |
| HTTP `200` + `active: false` | Token không hoạt động trong ngữ cảnh kiểm tra | Từ chối token, thường HTTP 401 cho client |
| HTTP `401` từ AS | RS xác thực tới AS không hợp lệ | Không cấp quyền; sửa credential/cấu hình |
| HTTP `403` từ AS | RS không có quyền introspection | Không cấp quyền; sửa quyền/cấu hình |
| HTTP `429` nếu endpoint áp dụng | Vượt giới hạn tải truy vấn | Retry có kiểm soát/giảm tải, không tự cho phép |
| HTTP `5xx`, timeout, lỗi TLS | Không có kết quả xác minh tin cậy mới | Fail closed nếu không có cache còn hạn |
| HTTP `200` nhưng JSON/schema lỗi | Phản hồi vi phạm hợp đồng | Không cấp quyền; báo lỗi xác minh |

**HTTP 200 từ introspection không đồng nghĩa token hợp lệ.** Trường `active` mới quyết định trạng thái. Đồng thời, HTTP 401 do **RS xác thực với AS sai** không chứng minh bearer token của người dùng đã hết hạn; đó là lỗi phụ thuộc hoặc cấu hình.

Ở API, token không hợp lệ thường dẫn đến **401 Unauthorized** kèm `WWW-Authenticate: Bearer` theo RFC 6750; token hợp lệ nhưng thiếu scope thường dẫn đến **403 Forbidden** với `insufficient_scope`. Khi introspection không khả dụng và RS không có bằng chứng xác minh còn hạn, API có thể trả **503 Service Unavailable**; không tự trả dữ liệu.

Ví dụ phản hồi thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:read"
Content-Type: application/json

{"error":"insufficient_scope"}
```

Không tiết lộ token, credential RS hoặc dữ liệu chủ thể vào lỗi công khai.

## 7. Caching kết quả introspection

Nếu một RS gọi introspection trên mọi API request, AS sẽ nằm trực tiếp trên đường xử lý của từng yêu cầu. **Cache kết quả introspection** có thể giảm độ trễ và tải, nhưng tạo khoảng thời gian RS sử dụng **trạng thái cũ**.

Giả sử:

```text
10:00:00  RS introspect -> active: true
10:00:00  RS cache kết quả trong 60 giây
10:00:10  AS thu hồi token
10:00:25  RS nhận request: cache còn hạn, có thể vẫn chấp nhận token
10:01:00  Cache hết TTL
10:01:01  RS introspect lại: active: false, từ chối
```

Dù AS thu hồi tại 10:00:10, RS có thể tiếp tục chấp nhận token gần **50 giây**, nếu không có event invalidation và không bị giới hạn bởi yếu tố khác. Vì thế “hệ thống thu hồi tức thì” không thể chỉ dựa vào việc sử dụng opaque token.

### Những quy tắc cache quan trọng

- **TTL dương có giới hạn:** nếu biết `exp`, không cache trạng thái `active: true` vượt thời hạn token. Ví dụ `TTL = max(0, min(TTL_policy, exp - now))`, có điều chỉnh theo clock skew và yêu cầu nghiệp vụ.
- **Thiếu thời hạn:** cần TTL ngắn theo hợp đồng hoặc không cache, tránh duy trì trạng thái active không giới hạn.
- **Key theo ngữ cảnh:** phân tách AS/issuer, tenant, RS và các điều kiện có thể ảnh hưởng introspection. Không chia sẻ metadata của token giữa sai audience hoặc tenant.
- **Dữ liệu nhạy cảm:** bảo vệ cache, dùng HMAC/fingerprint phù hợp làm key khi cần và không ghi raw token vào log.
- **Cache âm thận trọng:** `active: false` có thể cache rất ngắn theo chính sách; **không cache timeout/5xx/auth failure như token âm**.
- **Không mở rộng cache ngầm khi AS lỗi:** sử dụng metadata sau TTL là quyết định chấp nhận rủi ro riêng, không nên bật mặc định cho thao tác nhạy cảm.
- **Tách cache token và ACL:** quyền trên đơn hàng có thể thay đổi độc lập với `active`, `scope`; RS vẫn kiểm tra quyền nghiệp vụ cho request hiện tại.
- **HTTP cache policy:** khi AS gửi chỉ thị `Cache-Control: no-store`, không được bỏ qua chỉ thị chỉ để tăng cache hit; cache ứng dụng cần tuân thủ hợp đồng và chính sách bảo mật.

Nếu yêu cầu phát hiện thu hồi trong vài giây, cân nhắc introspection thường xuyên hơn, cache TTL thấp, event invalidation tin cậy hoặc kiểm tra lại tại hành động nhạy cảm. Cần **đo độ trễ thu hồi thực tế** gồm thời gian đồng bộ trạng thái ở AS và thời gian còn lại của cache RS.

## 8. Khả năng chịu lỗi khi endpoint không sẵn sàng

Lỗi DNS, TLS, timeout, AS quá tải hoặc credential hết hạn có thể khiến introspection không trả được metadata. Với opaque token, **cache miss + AS lỗi** thường đồng nghĩa RS chưa thể xác minh yêu cầu.

```mermaid
flowchart TD
    A["RS nhận opaque token"] --> B{"Có cache hợp lệ?"}
    B -- Có --> C["Sử dụng metadata còn hạn"]
    B -- Không --> D["POST introspection qua TLS"]
    D --> E{"Phản hồi?"}
    E -- "active: true" --> C
    E -- "active: false" --> F["Từ chối token"]
    E -- "Timeout/5xx/schema lỗi" --> G["Không cấp quyền; trả lỗi dịch vụ"]
    C --> H["Kiểm tra audience, scope, thời hạn, ACL"]
    H --> I["Cho phép hoặc từ chối theo quyền"]
```

Các biện pháp thiết kế vận hành:

1. **Timeout theo ngân sách độ trễ** của API, không chờ AS vô hạn.
2. **Retry có giới hạn và backoff**, tránh tạo bão truy vấn khi AS đang suy giảm.
3. **Connection pooling, keep-alive**, nhiều instance của AS và tuyến kết nối dự phòng.
4. **Circuit breaker / bulkhead** hạn chế một phụ thuộc bị lỗi chiếm toàn bộ tài nguyên RS.
5. **Rate limit** các request chứa token ngẫu nhiên để tránh truy vấn dồn dập tới AS.
6. **Giám sát theo RS, tenant và error class** để phân biệt lỗi hệ thống với token thực sự không hợp lệ.
7. **Fail closed khi thiếu bằng chứng còn hiệu lực**; nếu chọn stale cache, phải có chính sách cụ thể, giới hạn rõ và không dùng tùy tiện.

Nếu RS buộc phải xác minh token **offline** trong thời gian dài, kiến trúc **JWT access token được xác minh cục bộ** có thể phù hợp hơn. JWT vẫn cần kiểm tra chữ ký, issuer, audience, thời hạn, scope và quyền tài nguyên; xác minh chữ ký cục bộ không tự phát hiện thu hồi trước `exp`.

## 9. Các nguy cơ bảo mật đặc thù

Introspection endpoint xử lý **bearer token và thông tin ủy quyền**, nên cần coi là API bảo mật có mức độ quan trọng cao.

| Nguy cơ | Biểu hiện | Biện pháp |
|---|---|---|
| Dò token | Gửi nhiều chuỗi ngẫu nhiên để phát hiện token sống | Token entropy cao, xác thực caller, rate limit, giám sát |
| Rò metadata | Caller đọc `sub`, `scope`, `client_id` của token không thuộc quyền mình | Phân quyền introspection, lọc response, trả dữ liệu tối thiểu |
| Lộ credentials RS | Kẻ tấn công có thể giả danh RS truy vấn endpoint | Secret manager, khóa riêng an toàn, rotation, revoke |
| Lộ raw token | Header/body token vào access log, tracing, APM | Redact, không lưu raw token, giới hạn retention |
| Nhầm issuer/tenant | Token từ một miền tin cậy dùng ở miền khác | Cấu hình AS và audience tin cậy, tách cache |
| SSRF | Caller điều khiển URL RS dùng để introspect | Không cho URL từ input không tin cậy, pin endpoint |
| Token đã thu hồi vẫn được nhận | RS tin cache active đã cũ | TTL, invalidation, giới hạn trạng thái stale |
| Tấn công làm quá tải AS | Gửi token rác tạo hàng loạt introspection | Rate limit, breaker, giới hạn song song, sizing |
| Phát lại bearer token | Token bị đánh cắp được thử dùng trước khi hết hạn | TLS, bảo vệ token, thời hạn hợp lý, cân nhắc sender constraint |

**Opaque không mặc nhiên chống phát lại.** Nếu kẻ tấn công có bearer token đang hoạt động, họ có thể thử sử dụng token. Với nhu cầu phòng ngừa cao hơn, có thể áp dụng **sender-constrained access token** (ví dụ token ràng buộc mTLS hoặc DPoP khi hệ thống hỗ trợ). Đây là biện pháp độc lập với việc token opaque hay JWT.

### Giới hạn metadata

Ngay cả khi một RS được phép introspect, AS chỉ nên trả metadata **tối thiểu cần thiết**. Ví dụ Orders API có thể cần `active`, `aud`, `scope`, `client_id` và `sub`, nhưng không nhất thiết cần email hay nhóm nội bộ không phục vụ phân quyền. Việc giới hạn metadata giảm hậu quả nếu RS hoặc credential introspection bị xâm nhập.

### Trạng thái đồng bộ trong AS phân tán

Nếu AS có nhiều vùng, token bị thu hồi ở vùng A có thể chưa được cập nhật ngay tới vùng B. Thời gian phát hiện thu hồi thực tế phụ thuộc **độ trễ ghi và đồng bộ ở AS, cách introspection đọc trạng thái, TTL cache tại RS và cơ chế invalidation**. Không công bố “thu hồi tối đa 5 giây” chỉ dựa vào TTL 5 giây nếu đồng bộ AS còn chậm hơn.

## 10. Kiến trúc mẫu với hai Resource Server

Giả sử một tổ chức dùng Identity Service phát hành opaque access token cho hai API:

| Resource Server | Audience chấp nhận | Scope đọc |
|---|---|---|
| Orders API | `https://api.example.com/orders` | `orders:read` |
| Billing API | `https://api.example.com/billing` | `invoices:read` |

AS cung cấp endpoint `https://auth.example.com/oauth2/introspect`. Hai API có **credential introspection riêng** để AS xác thực và giới hạn metadata được hỏi.

Một token được cấp cho Orders API:

```text
token: opq_k8M4rW2jP7x...
audience: https://api.example.com/orders
scope: orders:read
subject: user-123
active: true
```

Orders API gọi introspection, nhận:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

Orders API có thể cho phép `GET /orders/42` **nếu** user-123 có quyền xem đơn 42. Nhưng Billing API **phải từ chối** token này vì audience không cho phép Billing API và thiếu `invoices:read`, ngay cả khi AS trả `active: true`. Theo chính sách, AS cũng có thể trả `active: false` hoặc hạn chế metadata cho Billing API nếu token nằm ngoài quyền introspection của API đó.

### Cấu hình minh họa Resource Server

```yaml
resource_server:
  trusted_issuer: "https://auth.example.com"
  introspection_endpoint: "https://auth.example.com/oauth2/introspect"
  expected_audience: "https://api.example.com/orders"
  introspection_auth_method: client_secret_basic
  introspection_client_id: "<from-secret-manager>"
  introspection_client_secret: "<from-secret-manager>"
  request_timeout_ms: 400
  positive_cache_max_ttl_seconds: 15
  fail_closed_when_unverified: true
  endpoint_scopes:
    read_order: "orders:read"
    update_order: "orders:write"
```

Đây là **pseudoconfig**, không phải cú pháp chuẩn của framework. Các giá trị 400 ms, 15 giây là **giả định** để minh họa cách cấu hình, không phải ngưỡng bắt buộc của OAuth 2.0. Phải đo thực tế trước khi áp dụng, và không lưu secret trực tiếp trong mã nguồn hoặc cấu hình chia sẻ.

## 11. Vận hành và giám sát introspection endpoint

Bộ chỉ số tối thiểu để phát hiện sự cố và đánh giá thiết kế:

| Chỉ số | Câu hỏi trả lời |
|---|---|
| `introspection_requests_per_second` | AS đang xử lý bao nhiêu truy vấn từ các RS? |
| `introspection_latency_p50/p95/p99` | Kiểm tra token ảnh hưởng bao nhiêu đến độ trễ API? |
| `introspection_http_401_403` | RS có sai credential hoặc quyền truy vấn không? |
| `introspection_http_429_5xx_timeout` | AS quá tải, hỏng hoặc kết nối không ổn định? |
| `active_false_ratio` | Có tăng token không hoạt động hoặc token rác bất thường? |
| `rs_introspection_cache_hit_ratio` | Cache đang giảm tải AS được bao nhiêu? |
| `revocation_detection_delay` | Sau lệnh thu hồi, mất bao lâu RS thực sự từ chối token? |
| Lưu lượng phân theo RS/tenant | Có một caller nào bị lỗi hoặc tạo tải bất thường? |

Không đặt **raw token** vào metric label, trace baggage hoặc log. Dùng correlation ID và fingerprint được tạo an toàn khi cần đối chiếu sự kiện, đồng thời giới hạn quyền xem và thời gian lưu. Khi thay đổi endpoint, xoay secret/chứng thư hoặc thay schema response, cần kế hoạch rollout tránh làm nhiều RS đồng loạt mất khả năng xác minh.

### Lập kế hoạch tải

Một ước lượng gần đúng là:

```text
introspection_RPS ≈ protected_API_RPS × cache_miss_ratio
                    + các yêu cầu kiểm tra lại đặc biệt
```

Ước lượng cần được đo thực tế vì mỗi RS, token và thời điểm hết TTL ảnh hưởng cache hit. Nên kiểm tra cả tình huống **cache stampede** (nhiều request cùng lúc miss cho cùng token), retry khi AS chậm và đỉnh lưu lượng. Giải pháp đồng bộ request phải tôn trọng ngữ cảnh issuer/tenant/audience và không tái sử dụng thông tin sai phạm vi.

## 12. Bảng kiểm thử hợp đồng introspection

| Trường hợp | Kết quả mong đợi |
|---|---|
| Token hợp lệ, RS có quyền hỏi | JSON `active: true` cùng metadata đúng theo hợp đồng; RS kiểm tra quyền tiếp |
| Token không tồn tại | `active: false`, không tiết lộ thông tin nội bộ |
| Token đã hết hạn | `active: false` khi AS đã ghi nhận hết hạn |
| Token đã bị thu hồi | `active: false` ở lần introspection mới sau khi trạng thái được cập nhật |
| Sai credential introspection | AS từ chối caller; RS không cấp quyền |
| Caller không được quyền đọc token | Không lộ trạng thái/metadata trái phép |
| HTTP 200 nhưng `active` là chuỗi | RS coi là schema sai, không cấp quyền |
| Response thiếu `aud` cần thiết | RS không tự cho phép; xử lý theo hợp đồng tin cậy |
| Token đúng scope nhưng sai audience | RS từ chối |
| Token đúng audience nhưng thiếu scope | RS từ chối |
| Token hợp lệ nhưng user không được xem tài nguyên | RS từ chối theo quyền nghiệp vụ |
| AS timeout, cache miss | Fail closed, báo lỗi dịch vụ phù hợp |
| AS timeout, cache còn hạn | Xử lý theo chính sách cache và tiếp tục kiểm tra quyền |
| Thu hồi giữa TTL | Đo khoảng trễ RS ngừng chấp nhận token |
| Hai tenant/issuer | Không có hiện tượng chấp nhận token hoặc cache chéo |
| Bão request token giả | Rate limit, breaker và giám sát hoạt động |

Các bài kiểm thử cần đo **hệ thống cuối cùng**, không chỉ unit test của endpoint. Ví dụ kiểm thử thu hồi phải kiểm tra cả thời gian AS ghi trạng thái, thời gian các vùng AS đồng bộ và TTL của từng RS.

## 13. Những nhầm lẫn dễ gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Introspection dùng để giải mã opaque token.” | Introspection **tra cứu và đánh giá trạng thái** từ nguồn tin cậy; token không bắt buộc chứa metadata có thể giải mã |
| “HTTP 200 là token hợp lệ.” | HTTP 200 có thể chứa `active: false`; phải kiểm tra body |
| “`active: true` đủ để truy cập.” | Phải kiểm tra audience, scope và quyền trên tài nguyên cụ thể |
| “Ai có token cũng được gọi endpoint introspection.” | Bên hỏi cần xác thực và phân quyền; metadata phải được giới hạn |
| “AS timeout tức là token sai.” | Timeout là lỗi xác minh; không phải bằng chứng token bị thu hồi |
| “Opaque thu hồi tức thời.” | Cache RS và đồng bộ AS có thể tạo độ trễ |
| “Cache introspection là cache quyền nghiệp vụ.” | Quyền trên bản ghi là chính sách độc lập, có thể thay đổi trong lúc token còn hạn |
| “JWT không thể dùng introspection.” | JWT access token vẫn có thể introspect tùy thiết kế; JWT không đồng nghĩa bắt buộc kiểm tra offline |
| “Không đọc được opaque nên không sợ lộ token.” | Bearer token bị lộ vẫn có thể bị dùng để truy cập khi còn hiệu lực |

## 14. Câu hỏi tự kiểm tra

**1. RS gọi introspection và nhận HTTP 200, body `{"active": false}`. Có được cho client lấy dữ liệu không?**

Không. HTTP 200 chỉ cho thấy request introspection được xử lý; `active: false` nghĩa là token không hoạt động trong ngữ cảnh đánh giá.

**2. Endpoint trả `{"active": true, "scope": "orders:read"}` nhưng không có `aud`, trong khi Orders API bắt buộc audience. Có thể cho phép không?**

Không tự mặc định cho phép. RS cần bằng chứng về audience theo hợp đồng tin cậy; nếu không có, phải từ chối hoặc xử lý lỗi xác minh theo chính sách.

**3. Token bị AS thu hồi lúc 14:00:10; RS cache `active: true` từ 14:00:00 trong 90 giây. Có bảo đảm ngừng chấp nhận ngay không?**

Không. RS có thể dùng trạng thái cache đến khoảng 14:01:30 nếu không có invalidation hoặc ràng buộc thời gian khác. TTL phải phù hợp mục tiêu phát hiện thu hồi.

**4. AS trả HTTP 401 cho RS vì RS nhập sai introspection secret. Điều đó có chứng minh access token của user hết hạn?**

Không. Đó là lỗi xác thực giữa RS và AS. RS không được cấp quyền, cần giám sát và sửa cấu hình; đây không phải một kết quả `active: false`.

**5. Cùng AS cấp token cho Orders API, Billing API introspect và nhận `active: true`. Billing API có thể chấp nhận ngay không?**

Không. Billing API vẫn phải kiểm tra token dành cho đúng audience, có scope yêu cầu và được phép đối với tài nguyên cụ thể.

## Ghi nhớ

**Introspection endpoint là thành phần xác minh trạng thái token có thẩm quyền** trong kiến trúc OAuth 2.0 với opaque access token. Endpoint phải xác thực và phân quyền bên hỏi, bảo vệ token và metadata, trả `active` rõ ràng; Resource Server phải kiểm tra đầy đủ issuer/tenant, audience, scope, thời gian và quyền nghiệp vụ. **TTL cache, thu hồi, timeout và hành vi fail closed** quyết định giới hạn thực tế giữa hiệu năng, khả năng sẵn sàng và an toàn của hệ thống.

**Tài liệu tham khảo:** [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
