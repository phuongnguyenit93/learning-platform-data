# Audience của gateway trong hệ thống opaque access token

**Chương:** Audience  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong một hệ thống OAuth 2.0, nhiều Client gọi API qua **API Gateway** trước khi request đến dịch vụ nghiệp vụ. Gateway có thể xác minh access token, áp dụng chính sách bảo mật và định tuyến request; đôi khi nó chỉ đóng vai trò reverse proxy. Khi thiết kế **opaque access token**, câu hỏi cần trả lời là: **token phải có audience của gateway hay của API đích?**

Không có một câu trả lời đúng cho mọi hệ thống. **Audience (`aud`) chỉ ra tài nguyên/Resource Server mà token được phát hành để sử dụng.** Nếu gateway thực sự là Resource Server ở ranh giới bảo mật, token có thể nhắm đến gateway. Nếu gateway xác thực thay nhiều API, mỗi API có thể có audience riêng và gateway phải đối chiếu với **API đích thực tế**. Nếu gateway chỉ chuyển tiếp request, Resource Server ở phía sau có trách nhiệm xác minh token của chính mình.

Điểm bất biến là **không được dùng token dành cho API A để truy cập API B chỉ vì cả hai cùng đi qua một gateway**, cũng không được coi `active: true` trong introspection là đủ để cấp quyền. Bài này đi sâu vào mô hình audience cho gateway, vai trò của Authorization Server (AS) và Resource Server (RS), định tuyến, introspection, token exchange, trust boundary, caching, thu hồi và khả năng chịu lỗi.

## 1. Gateway nằm ở đâu trong luồng OAuth 2.0?

Ví dụ kiến trúc có một cổng vào `api.example.test`, đứng trước `orders-api` và `payments-api`:

```mermaid
flowchart LR
    C["OAuth Client"] -->|"Bearer opaque token"| G["API Gateway"]
    G -->|"GET /orders"| O["orders-api"]
    G -->|"GET /payments"| P["payments-api"]
    G <-->|"Token introspection"| AS["Authorization Server"]
    O -.->|"Kiểm quyền nghiệp vụ"| DB["Dữ liệu đơn hàng"]
    P -.->|"Kiểm quyền nghiệp vụ"| DP["Dữ liệu thanh toán"]
```

Các thành phần có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm |
|---|---|
| **OAuth Client** | Xin access token cho tài nguyên cần gọi, giữ bí mật token và gửi nó qua kênh bảo vệ. |
| **Authorization Server** | Kiểm grant, Client, quyền, scope, resource/audience và thời hạn; phát token; cung cấp introspection cho bên được phép. |
| **API Gateway** | Định tuyến, xác thực/ủy quyền ở biên nếu được thiết kế như RS hoặc thành phần thực thi chính sách; không tự tạo quyền từ request. |
| **Backend Resource Server** | Xác minh quyền đối với endpoint và dữ liệu nghiệp vụ, độc lập hoặc thông qua một hợp đồng tin cậy rõ ràng với gateway. |

**Gateway là thành phần hạ tầng, không mặc nhiên là audience.** Audience được quyết định bởi **ranh giới tài nguyên được bảo vệ** mà AS và các RS thống nhất, không đơn giản theo hostname đầu tiên mà Client kết nối.

### Tách ba câu hỏi

1. **Ai nhận HTTP request đầu tiên?** Có thể là API Gateway.
2. **Token được cấp để gọi tài nguyên nào?** Đây là câu hỏi về **audience**; có thể là `api://orders`, `api://payments` hoặc `api://platform-gateway`.
3. **Ai ra quyết định cấp quyền đối với request và bản ghi?** Có thể gồm cả gateway và backend; cần chính sách được xác định rõ.

Ba câu trả lời không nhất thiết chỉ về cùng một thành phần.

## 2. Audience chính xác là gì?

Trong phản hồi **OAuth 2.0 Token Introspection (RFC 7662)**, trường `aud` mô tả **đối tượng được dự kiến sử dụng token**. Giá trị có thể là một chuỗi hoặc một danh sách chuỗi theo biểu diễn được AS hỗ trợ. `aud` là metadata *tùy chọn theo giao thức*, nhưng một hệ thống cần ràng buộc audience an toàn phải có **hợp đồng AS–RS** bảo đảm RS nhận được dữ liệu cần thiết.

Ví dụ hai token khác nhau:

```json
{
  "active": true,
  "aud": ["api://orders"],
  "scope": "orders:read",
  "client_id": "orders-web",
  "exp": 1893456000
}
```

```json
{
  "active": true,
  "aud": ["api://payments"],
  "scope": "payments:read",
  "client_id": "billing-web",
  "exp": 1893456000
}
```

Các URI `api://orders` và `api://payments` là **định danh tài nguyên minh họa do hệ thống quy ước**, không phải những giá trị được OAuth bắt buộc. AS và API phải nhất quán tuyệt đối về giá trị được dùng.

### Phân biệt audience với các trường khác

| Trường | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **`aud`** | Token **được cấp cho API/tài nguyên nào**? | `api://orders`. |
| **`scope`** | Token **được làm thao tác gì**? | `orders:read`. |
| **`client_id`** | Client nào **đã yêu cầu/được gắn với token**? | `orders-web`. |
| **`sub`** | Token đại diện cho chủ thể nào nếu có? | `employee-123`. |
| **`iss` / nguồn AS tin cậy** | Ai phát hành/quản lý token? | `https://auth.example.test`. |
| **`active`** | AS có công nhận token đang hoạt động không? | `true` hoặc `false`. |
| **`exp`** | Token hết hạn khi nào nếu được cung cấp? | Unix epoch giây. |

**Không thay phép kiểm audience bằng phép kiểm scope.** Hai API có thể cùng sử dụng tên scope `read`, nhưng token phát hành cho API này không vì vậy trở thành token hợp lệ của API kia.

Audience cũng **không phải URL callback** của Client và không đồng nghĩa `client_id`. Token được phát cho Client `orders-web` có thể dành cho `orders-api`; Client không phải Resource Server của access token đó.

## 3. Bốn mô hình audience khi có API Gateway

Trước khi cấu hình kiểm token, cần chọn rõ mô hình gateway đang thực hiện.

### Mô hình A — Gateway là Resource Server duy nhất ở biên

AS phát token có audience `api://platform-gateway`. Gateway tiếp nhận request, introspect, kiểm audience/scope và quyết định cho request đi vào các service ở mạng tin cậy.

```text
Client
  -- token aud=api://platform-gateway -->
Gateway (RS bảo vệ toàn bộ API công khai)
  -- request nội bộ có danh tính đã xác minh -->
Backend service
```

Mô hình này có thể phù hợp khi gateway **là điểm thực thi xác thực/ủy quyền bắt buộc**, backend không trực tiếp nhận request từ nguồn chưa tin và có hợp đồng bảo vệ kết nối/nội dung danh tính nội bộ.

**Rủi ro:** một audience chung cho mọi route dễ khiến token dành cho chức năng ít nhạy cảm được thử ở route nhạy cảm. Gateway bắt buộc phải kiểm **scope và chính sách theo từng route**, còn backend phải kiểm quyền nghiệp vụ. Chỉ kiểm `aud=api://platform-gateway` là **không đủ**.

Nếu một backend cần tự xác minh access token như một RS độc lập, thì token chỉ có audience của gateway **không mặc nhiên** hợp lệ cho backend đó.

### Mô hình B — Gateway kiểm token thay từng API có audience riêng

AS cấp token `aud=api://orders` cho `orders-api`, token khác `aud=api://payments` cho `payments-api`. Gateway dựa trên route đã cấu hình để xác định **expected audience**, rồi kiểm token trước khi chuyển tiếp.

```text
Client
  -- GET /orders, token aud=api://orders -->
Gateway (điểm xác minh ở biên cho orders-api)
  -- request được xác minh -->
orders-api
```

Ở đây gateway không cần một audience `api://gateway` chỉ vì nó nhận request trước. Nó đang thực hiện **kiểm tra audience cho Resource Server đích**. Ví dụ:

| Route bên ngoài | Backend đích | Expected audience | Required scope |
|---|---|---|---|
| `GET /orders` | `orders-api` | `api://orders` | `orders:read` |
| `POST /orders` | `orders-api` | `api://orders` | `orders:write` |
| `GET /payments` | `payments-api` | `api://payments` | `payments:read` |
| `POST /payments/refund` | `payments-api` | `api://payments` | `payments:refund` |

**Lợi ích:** token chỉ dành cho đơn hàng không được dùng gọi thanh toán, ngay cả khi gateway dùng một hostname công khai chung.

**Điều kiện:** route mapping đáng tin cậy, chính sách không có đường đi tắt vào backend và một hợp đồng cụ thể về việc backend dựa vào xác minh của gateway hay tự kiểm tra lại.

### Mô hình C — Gateway chỉ là reverse proxy hoặc bộ định tuyến

Gateway chuyển tiếp request mà không đứng ra xác nhận token cho API. Backend `orders-api` là RS, tự introspect và kiểm `aud=api://orders`.

```text
Client -- token aud=api://orders --> Gateway (proxy)
      -- giữ nguyên credential --> orders-api (RS xác minh)
```

Khi gateway thật sự chỉ chuyển tiếp, **không bắt buộc token phải có audience của gateway**. Nhưng proxy phải tránh làm rò token qua log, redirect, header forwarding tới host lạ hoặc định tuyến không tin cậy. Backend phải thực thi đầy đủ xác minh token và quyền.

### Mô hình D — Gateway gọi backend khác bằng token mới

Gateway nhận token dành cho tài nguyên A và cần gọi tài nguyên B. Nếu B là RS riêng, **không chuyển nguyên token `aud=A` sang B** rồi hy vọng B chấp nhận. Có thể dùng **OAuth 2.0 Token Exchange (RFC 8693)** nếu AS và hệ thống hỗ trợ, để nhận token mới với audience/scope phù hợp cho B.

```text
Client -- token aud=api://orders --> Gateway / orders-api
                      |
             trao đổi token được phép tại AS
                      |
                token aud=api://payments
                      |
                  payments-api
```

Token exchange **không tự bảo đảm được cấp thêm quyền**: AS phải xác thực bên trao đổi, kiểm delegation, actor/subject, target, scope, quyền và chính sách. Nếu không có token exchange, có thể dùng một grant dịch vụ riêng khi mục đích chỉ cần quyền service; không “tái sử dụng” token người dùng sai audience.

## 4. Chọn audience khi Client xin opaque token

AS phải biết token sẽ được dùng ở đâu để đặt ràng buộc tài nguyên. Khi AS hỗ trợ **Resource Indicators for OAuth 2.0 (RFC 8707)**, Client có thể yêu cầu tài nguyên qua tham số `resource`.

Ví dụ yêu cầu Authorization Code + PKCE cho API đơn hàng:

```http
GET /oauth2/authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&resource=https%3A%2F%2Forders.example.test&state=STATE_DEMO&code_challenge=CHALLENGE_DEMO&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

Ở đây `resource=https://orders.example.test` là **resource indicator dạng URI tuyệt đối** phù hợp ví dụ. Nó không yêu cầu AS phải dùng chính chuỗi này làm `aud`; **cách biểu diễn audience trong token hoặc introspection phải theo hợp đồng AS–RS**. Client không tự chọn audience có hiệu lực bằng cách gửi một URI bất kỳ.

### Request scope và resource là hai đề xuất riêng

- `scope=orders:read`: Client đề xuất quyền đọc.
- `resource=https://orders.example.test`: Client đề xuất nơi token sẽ được dùng.
- AS kiểm Client/grant/chính sách, có thể từ chối hoặc chỉ cấp phạm vi hẹp.
- Gateway/RS kiểm **audience thực cấp** và scope thực cấp, không dùng hai giá trị request ban đầu làm bằng chứng.

RFC 8707 có mã lỗi mở rộng `invalid_target` khi tài nguyên được đề nghị không hợp lệ, không nhận biết hoặc không được phép. Không mặc định mọi AS chấp nhận tham số tên `audience` của một nhà cung cấp cụ thể; phải kiểm profile AS đang triển khai.

### Một token cho nhiều audience có an toàn không?

Introspection có thể mô tả nhiều audience, ví dụ:

```json
{
  "active": true,
  "aud": ["api://orders", "api://reports"],
  "scope": "orders:read reports:read"
}
```

Nếu AS thực sự phát hành token được phép dùng tại cả hai RS, mỗi RS **có thể xác minh sự có mặt của audience của chính mình**. Tuy nhiên, một token dùng cho nhiều API làm tăng **phạm vi sử dụng khi bị lộ**. Chỉ phát nhiều audience khi có nhu cầu chính đáng, chính sách nhất quán và quyền tối thiểu; ưu tiên token audience hẹp khi có thể.

Không được diễn giải `aud=["api://orders","api://reports"]` thành quyền truy cập mọi route của gateway. Mỗi route vẫn cần scope và quyền đối tượng phù hợp.

## 5. Gateway xác minh audience bằng introspection như thế nào?

Với opaque access token, gateway không tự giải mã `aud` từ chuỗi token. Khi được thiết kế làm điểm xác minh, gateway gọi introspection endpoint đã cấu hình của AS và xác thực tư cách bên introspect.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as API Gateway
    participant AS as Authorization Server
    participant O as orders-api
    C->>G: GET /orders với Bearer opaque token
    G->>G: Match route -> expected aud api://orders
    G->>AS: POST /introspect (HTTPS, xác thực gateway/RS)
    AS-->>G: active=true, aud=["api://orders"], scope, exp
    G->>G: Kiểm active, issuer, aud, exp, scope
    alt Đúng audience và đủ điều kiện
        G->>O: Request qua kênh nội bộ được bảo vệ
        O->>O: Kiểm phân quyền nghiệp vụ
        O-->>G: Kết quả
        G-->>C: Kết quả được phép
    else Sai audience hoặc token inactive
        G-->>C: 401 Unauthorized
    else Introspection không sẵn sàng
        G-->>C: Không cấp quyền, có thể 503
    end
```

Client gửi:

```http
GET /orders HTTP/1.1
Host: api.example.test
Authorization: Bearer opa_DEMO_RANDOM_SECRET
```

Gateway xác định route `GET /orders` tương ứng audience `api://orders`, sau đó introspect:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-gateway-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_RANDOM_SECRET&token_type_hint=access_token
```

AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

**`exp` là Unix epoch tính bằng giây, ví dụ minh họa; không phải hạn hiện tại của một token thật.** Theo RFC 7662, trường `active` là bắt buộc trong phản hồi introspection hợp lệ, còn `aud`, `scope`, `iss` và `exp` là tùy chọn về mặt chuẩn. Nếu hợp đồng gateway cần audience, việc AS không trả `aud` phải được xử lý như **thiếu bằng chứng**, không được tự coi token dùng được ở mọi API.

### Các kiểm tra gateway phải thực hiện

1. **Chỉ tin đúng AS/issuer** được cấu hình cho miền token, tenant hoặc route; xác minh HTTPS và chứng chỉ.
2. **`active` phải là Boolean `true`**. HTTP 200 không chứng minh token hợp lệ nếu `active: false`.
3. **So khớp audience theo route đã định nghĩa**: token dành cho `api://payments` không được dùng tại `GET /orders`.
4. **Kiểm scope theo thao tác**: `GET /orders` đòi `orders:read`; không tự nhận diện `orders:read-all` là tương đương.
5. **Kiểm thời hạn/ràng buộc**: `exp`, `nbf`, loại token, sender-constraining khi hợp đồng áp dụng.
6. **Truyền ngữ cảnh đáng tin tới backend**, hoặc để backend xác minh lại; không yêu cầu backend tin header tự khai từ Client.
7. **Không bỏ qua quyền nghiệp vụ**: backend vẫn phải kiểm tenant, ownership và điều kiện trên bản ghi cụ thể.

Một phản hồi `active: true` có audience sai **phải bị từ chối** ngay cả khi token còn hạn và có scope nhìn giống đúng.

## 6. Phải so khớp audience nào tại từng route?

**Cấu hình route** là nguồn thông tin expected audience, không phải `Host`, `X-Forwarded-Host`, `X-Target-Service` hoặc URL đích do người dùng tự đặt trong header.

Ví dụ cấu hình chính sách:

```yaml
routes:
  - path: /orders
    methods: [GET]
    service: orders-api
    expected_audience: "api://orders"
    required_scopes: ["orders:read"]
  - path: /orders
    methods: [POST]
    service: orders-api
    expected_audience: "api://orders"
    required_scopes: ["orders:write"]
  - path: /payments
    methods: [GET]
    service: payments-api
    expected_audience: "api://payments"
    required_scopes: ["payments:read"]
```

Đây là **cấu hình minh họa**, không phải schema của một sản phẩm gateway cụ thể. Với route động, gateway phải tìm ra **tài nguyên thực sự được định tuyến** trước khi xác minh audience và bảo đảm middleware kiểm quyền không bị bypass bằng biến thể path, URL encoding hoặc rewrite rule.

### Không so khớp chuỗi con

Ví dụ sai:

```typescript
const aud = "api://orders-admin";

// SAI: audience dành cho orders-admin không phải orders.
const allowed = aud.includes("api://orders"); // true
```

Ví dụ đúng là **so khớp nguyên identifier** trong tập audience đã được parse và kiểm kiểu:

```typescript
function parseAudiences(value: unknown): ReadonlySet<string> | null {
  if (typeof value === "string" && value.length > 0) {
    return new Set([value]);
  }
  if (Array.isArray(value) &&
      value.length > 0 &&
      value.every((v) => typeof v === "string" && v.length > 0)) {
    return new Set(value);
  }
  return null;
}

const audience = parseAudiences(["api://orders"]);
const canUseForOrders = audience !== null && audience.has("api://orders");
// true
```

Không tự dùng `startsWith`, wildcard hay phép chuẩn hóa URI không được AS/RS thống nhất. Ví dụ `https://orders.example.test` và `https://orders.example.test/` có thể là **hai chuỗi khác nhau trong hợp đồng audience**; nếu hệ thống muốn chúng tương đương, phải định nghĩa và kiểm thử chuẩn hóa ở **cả AS lẫn RS**, tránh các lỗi URL parsing và confused deputy.

## 7. Middleware gateway: kiểm active, audience và scope cùng lúc

Một thuật toán kiểm token tại gateway có thể mô tả như sau:

```text
function gateway_authorize(request):
    route = trusted_route_match_and_normalize(request)
    if route not found:
        return 404_or_deny_by_policy

    bearer = extract_single_bearer_from_authorization_header(request)
    if bearer missing_or_malformed:
        return 401

    info = valid_permitted_cache_for_AS_and_route(bearer, route)
    if info absent:
        result = call_configured_AS_introspection(bearer)
        if result.network_error_or_HTTP_error:
            return 503                 # Không có kết luận active
        if not valid_JSON_with_boolean_active(result):
            return 503
        info = result.body
        cache_only_if_policy_permits(result, info)

    if info.active is not boolean_true:
        return 401
    if not trusted_AS_and_tenant_match(route, info):
        return 401
    if not exact_audience_present(info.aud, route.expected_audience):
        return 401
    if not required_time_claims_valid(info):
        return 401
    if not sender_binding_valid_if_required(request, info):
        return 401
    if not required_scopes_present(info.scope, route.required_scopes):
        return 403

    verified_identity = build_internal_identity_context(info, route)
    return forward_via_authenticated_channel(route, verified_identity)
```

Mã giả giả định gateway **được ủy nhiệm xác minh token cho RS đích**, có hợp đồng metadata rõ ràng với AS. Với mô hình proxy thuần, bước xác minh được đặt ở backend RS thay vì gateway. Với mô hình gateway làm RS duy nhất, `route.expected_audience` có thể là định danh gateway theo thiết kế, nhưng chính sách route và kiểm quyền vẫn không được bỏ qua.

### Một số quyết định bắt buộc khi cấu hình

| Tình huống | Hành động bảo mật |
|---|---|
| `active: false` hoặc token hết hạn. | Từ chối token, thường HTTP 401. |
| `active: true`, `aud=["api://payments"]` nhưng route là `GET /orders`. | Từ chối sai audience, không cho forward. |
| `active: true` nhưng thiếu `aud` trong hợp đồng yêu cầu audience. | Không cấp quyền; cảnh báo cấu hình AS–gateway. |
| `active: true`, audience đúng nhưng thiếu scope. | Từ chối thao tác, thường HTTP 403. |
| JSON introspection sai schema hoặc AS không phản hồi. | Không cấp quyền, có thể HTTP 503 nếu là lỗi phụ thuộc. |
| Route chưa được cấu hình chính sách hoặc match mơ hồ. | **Deny by default**; không tự chọn audience chung cho qua. |

## 8. Gateway sang backend: ranh giới tin cậy không dừng ở audience

Ngay cả khi gateway đã xác minh đúng audience và scope, **backend có được tin kết quả đó không?** Chỉ khi kiến trúc tạo được ranh giới tin cậy thật sự.

### Cách 1 — Backend tự kiểm token

Gateway forward bearer token qua đường truyền được bảo vệ tới backend RS. Backend introspect hoặc xác minh theo cách được phép và **kiểm audience của chính backend**. Đây là kiểu thiết kế dễ hiểu về mặt quyền, nhưng tăng số lần kiểm/độ trễ nếu không tối ưu.

Nếu token chỉ mang `aud=api://platform-gateway`, backend `orders-api` không được tự nhận token ấy là dành cho `api://orders` chỉ vì request đến từ gateway. Cần sửa audience contract hoặc dùng cơ chế ủy quyền nội bộ khác.

### Cách 2 — Gateway xác minh và phát ngữ cảnh nội bộ được tin

Gateway kiểm token, rồi chuyển tiếp **thông tin danh tính/quyền đã được xác minh** qua kênh gateway→backend được bảo vệ. Có thể dùng:

- mTLS nội bộ và chính sách mạng chỉ cho các gateway đã định danh gọi backend;
- ngữ cảnh đã ký/xác thực với ràng buộc issuer, audience nội bộ, thời hạn và route;
- cơ chế service mesh/API platform với hợp đồng nhận diện danh tính rõ ràng.

Backend phải **từ chối direct traffic không tin cậy** và không coi `X-User-Id`, `X-Client-Id` hay `X-Scopes` do Client bên ngoài tự gửi là dữ liệu đã được xác minh. Gateway cần **loại bỏ các header danh tính do caller cung cấp** trước khi chèn ngữ cảnh nội bộ.

**Quan trọng:** backend vẫn giữ trách nhiệm **phân quyền trên bản ghi cụ thể**. Gateway có thể biết `orders:read` nhưng thường không đủ dữ liệu để biết nhân viên có quyền đọc đơn hàng số 42 của tenant khác hay không.

### Cách 3 — Token exchange cho backend độc lập

Khi backend là RS độc lập hoặc gateway cần gọi nhiều dịch vụ với quyền khác nhau, dùng token mới **đúng audience** thường rõ ràng hơn:

```text
Incoming token:
  aud = api://orders
  scope = orders:read

AS token exchange theo chính sách:
  subject_token = incoming access token
  target resource = https://reports.example.test
  requested scope = reports:read

Resulting token (nếu AS chấp thuận):
  aud = api://reports
  scope = reports:read
```

Việc chuyển quyền từ orders sang reports **không tự động được phép chỉ vì gateway gọi token exchange**; AS phải kiểm quyền ủy quyền/delegation, actor, audience mới và các ràng buộc. Trong nhiều trường hợp, yêu cầu trao đổi này sẽ **bị từ chối** nếu không có grant thích hợp.

### Đặc biệt với sender-constrained token

Nếu access token được ràng buộc bằng mTLS hoặc DPoP, việc gateway kết thúc TLS hoặc thay đổi URL khi proxy có thể ảnh hưởng **cách xác minh bằng chứng người gửi**. Không chỉ đọc `active: true` rồi bỏ qua sender binding. Kiến trúc phải quy định nơi xác minh mTLS/DPoP, cách chuyển ngữ cảnh tin cậy và liệu backend cần token/bằng chứng mới hay không.

## 9. Nhiều issuer, tenant và môi trường triển khai

Audience có thể trùng tên giữa các môi trường hoặc tenant:

```text
Environment A:
  issuer = https://auth.staging.example.test
  audience = api://orders

Environment B:
  issuer = https://auth.example.test
  audience = api://orders
```

Một token có audience `api://orders` ở môi trường staging **không được** dùng ở production chỉ vì cùng chuỗi audience. Gateway phải xác minh **AS/issuer nguồn** và ranh giới tenant theo policy.

Các sai lầm cần tránh:

- Một gateway phục vụ nhiều tenant nhưng dùng **một cấu hình introspection/allowlist** mà không phân biệt issuer và tenant.
- Tin giá trị `iss` hoặc `tenant` do Client gửi trong header để quyết định token sẽ được gửi đến AS nào.
- Tin mọi AS trong hệ thống đều có quyền cấp token cho mọi backend.
- Gộp cache introspection của các issuer khi token string có thể trùng hoặc không thể quy trách nhiệm nguồn.

**Khóa nhận diện token có thể cần ngữ cảnh** `(trusted_issuer, tenant, token_digest)`, và quyết định cấp quyền phải gắn với route/audience, không chỉ dựa vào token digest.

## 10. Cache introspection ở gateway: lợi ích và rủi ro

Gateway thường là điểm tập trung có lưu lượng lớn. Nếu introspect mọi request, AS có thể trở thành điểm nghẽn hoặc điểm phụ thuộc sẵn sàng. Cache giúp giảm độ trễ nhưng **kéo dài thời gian sử dụng kết quả trạng thái cũ**.

### Chính sách cache an toàn

1. **Tuân thủ chỉ thị AS**: phản hồi `Cache-Control: no-store` hoặc hợp đồng cấm cache thì không lưu kết quả.
2. **Tách ngữ cảnh tin cậy**: cache theo token và issuer/tenant/đối tượng introspect; không để kết quả từ AS A được dùng cho AS B.
3. **Không bỏ kiểm audience sau cache hit**: mỗi request mới vẫn phải so audience với route đích; token cache active cho `orders-api` không trở thành quyền gọi `payments-api`.
4. **Giới hạn TTL** theo chính sách, `exp` và yêu cầu độ trễ thu hồi. Nếu thiếu `exp`, dùng TTL hữu hạn theo hợp đồng đáng tin hoặc gọi online.
5. **Không lưu token thô trong log/key có thể lộ**. Có thể dùng HMAC/digest cho khóa cache; bảo vệ phản hồi metadata.
6. **Không cache lỗi kết nối như trạng thái active**. Timeout, HTTP 5xx, phản hồi JSON sai schema không phải `active: true`.
7. **Cân nhắc invalidation** khi AS thu hồi token hoặc Client/tenant bị vô hiệu hóa; sự kiện invalidation cần đáng tin cậy.

Ví dụ công thức TTL khi AS cho phép cache:

```text
remaining_token_lifetime = max(0, exp - now)
effective_ttl = min(
    local_max_cache_ttl,
    AS_permitted_cache_ttl,
    remaining_token_lifetime
)

if response_is_no_store:
    do_not_cache()
```

`AS_permitted_cache_ttl` là giới hạn theo header/hợp đồng nếu có, **không phải trường mặc định của RFC 7662**. Nếu một token còn hạn 8 giây nhưng gateway cache `active: true` 60 giây, gateway có thể cho phép request sau khi token hết hạn — đó là lỗi bảo mật.

### Độ trễ thu hồi

Một token dành cho `api://payments` có thể bị AS thu hồi ngay khi nghi bị đánh cắp, nhưng gateway đang cache `active: true` 30 giây. Nếu không có invalidation, gateway có thể tiếp tục chấp nhận trong khoảng cache còn hạn. Yêu cầu “thu hồi ngay” phải được chuyển thành SLA/độ trễ chấp nhận được và kiểm thử thực tế.

## 11. Fail closed và lỗi ở gateway

Gateway phải phân biệt **token bị từ chối** và **không có bằng chứng xác minh token**.

| Tình huống | Kết luận | Phản hồi thường phù hợp |
|---|---|---|
| Không có Bearer token hoặc token không hợp lệ. | Chưa có credential được chấp nhận. | **401 Unauthorized** với `WWW-Authenticate: Bearer` khi phù hợp. |
| Token `active: false`. | AS không công nhận token đang hoạt động. | **401 Unauthorized**. |
| Token `active: true` nhưng audience không khớp route. | Token không dành cho tài nguyên này. | **401 Unauthorized** theo policy token; không forward. |
| Token active, audience đúng, thiếu scope yêu cầu. | Đã xác minh token nhưng không đủ quyền hành động. | **403 Forbidden**, có thể `insufficient_scope`. |
| Token active, scope/audience đúng nhưng backend từ chối bản ghi. | Thiếu quyền nghiệp vụ. | **403 Forbidden** hoặc mã phù hợp policy backend. |
| Introspection timeout/AS trả 5xx. | Trạng thái chưa xác minh được. | **Không cấp quyền**, thường **503 Service Unavailable**. |
| AS từ chối credential gateway tại introspection endpoint. | Lỗi xác thực/phân quyền giữa gateway và AS. | Không cấp quyền; sửa cấu hình, giám sát sự cố. |
| Không biết route đích hoặc cấu hình audience thiếu. | Không có chính sách tin cậy. | Deny by default; không tự cho vào audience chung. |

Ví dụ 401 khi token sai/không dành cho API:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Ví dụ 403 khi thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:read"
```

**Fail closed** nghĩa là không cấp quyền nếu thiếu bằng chứng hợp lệ; nó **không bắt buộc phải trả HTTP 401** cho lỗi hạ tầng. 503 có thể tốt hơn khi AS không sẵn sàng vì Client không nhất thiết gửi token sai.

Biện pháp vận hành: timeout có giới hạn, retry có backoff/jitter khi phù hợp, circuit breaker, hạn chế concurrency, giám sát kết quả introspection và tỷ lệ từ chối sai audience. Không bật chế độ “AS lỗi thì cho qua mọi request”.

## 12. So sánh opaque và JWT access token tại gateway

Audience là quy tắc bảo mật **không phụ thuộc định dạng token**:

| Khía cạnh | Opaque access token | JWT access token tự chứa |
|---|---|---|
| Cách gateway biết audience | Thường từ introspection AS. | Có thể từ claim `aud` trong JWT đã xác minh chữ ký và các claims liên quan. |
| Kiểm token active/thu hồi | AS có thể trả `active` khi introspect; cache ảnh hưởng độ mới. | Kiểm chữ ký/`exp` cục bộ không tự biết thu hồi; có thể cần kiểm trạng thái bổ sung. |
| Rủi ro nhầm API | Token dành cho A bị dùng tại B nếu bỏ kiểm `aud`. | Cũng như opaque; chữ ký hợp lệ **không thay kiểm audience**. |
| Bảo vệ bí mật | Opaque che metadata khỏi bên chỉ có chuỗi. | JWT ký số thường có payload đọc được; ký số không tự mã hóa thông tin. |
| Độ trễ xác minh | Có thể phụ thuộc mạng và AS. | Có thể xác minh tại gateway, nhưng cần quản lý issuer/khóa/JWKS và ràng buộc chính sách. |

**Đừng tin `aud` của một JWT chưa được xác minh**; tương tự, đừng tin `aud` do Client gửi kèm opaque token trong header riêng. Chỉ dùng metadata từ nguồn AS/issuer đáng tin theo hợp đồng xác minh.

## 13. Kiểm thử audience cho gateway

Giả sử gateway có hai route:

- `GET /orders`: expected audience `api://orders`, required scope `orders:read`.
- `GET /payments`: expected audience `api://payments`, required scope `payments:read`.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Token active, `aud=["api://orders"]`, `scope=orders:read` tại `GET /orders`. | Gateway cho qua bước token; backend tiếp tục kiểm quyền dữ liệu. |
| Cùng token đó tại `GET /payments`. | **Từ chối sai audience**, dù cả hai route đi qua một gateway. |
| Token active, `aud=["api://payments"]` tại `GET /orders`. | Từ chối token không dành cho API đơn hàng. |
| Token active, `aud=["api://orders"]` nhưng không có `orders:read`. | Từ chối thiếu scope, thường 403. |
| Token active, audience đúng nhưng `exp <= now`. | Từ chối token hết hạn. |
| Token `active: false` dù audience và scope từng đúng. | Từ chối, thường 401. |
| Token active nhưng thiếu `aud` khi route bắt buộc audience. | Không cấp quyền; phát cảnh báo tích hợp. |
| `aud` có kiểu sai, chẳng hạn số hoặc đối tượng JSON. | Không cấp quyền; không ép kiểu tùy ý. |
| `aud=["api://orders-admin"]` tại route `api://orders`. | Không cho qua bằng so khớp tiền tố/chuỗi con. |
| Token do AS staging cấp, `aud=api://orders`, gọi gateway production. | Từ chối sai miền issuer/tin cậy. |
| Client gửi `X-Expected-Audience: api://payments` vào request đơn hàng. | Bỏ qua giá trị tự khai; lấy audience từ route policy. |
| Có cache token active từ route orders, Client dùng token gọi payments. | Kiểm audience cho route payments và từ chối. |
| Gateway không tìm thấy route/chính sách. | Deny by default, không bỏ qua kiểm token. |
| AS timeout, gateway không có cache còn hạn được phép. | Không forward tới backend, xử lý lỗi phụ thuộc. |
| Gateway forward `X-User-Id` do Client tự gửi. | Bị loại bỏ/không tin tưởng; backend chỉ nhận ngữ cảnh đáng tin. |
| Gateway dùng token `aud=A` để gọi backend B độc lập. | Backend B từ chối hoặc phải có token exchange/credential khác đúng `aud=B`. |

### Tình huống thực hành: cùng gateway nhưng sai audience

**Bối cảnh:** Gateway `api.example.test` có hai route `/orders` và `/payments`. AS cấp opaque token cho `orders-web` với `aud=["api://orders"]`, `scope="orders:read"`. Một lập trình viên chỉ kiểm `active: true` và cho mọi route đi qua.

**Lỗ hổng:** token của ứng dụng đơn hàng có thể được thử ở thanh toán nếu gateway không kiểm audience theo route. Nếu endpoint còn dùng scope chung như `read`, nguy cơ **cross-resource token substitution** tăng đáng kể.

**Thiết kế khắc phục:** xác định expected audience theo route cấu hình, kiểm exact match trên metadata introspection từ AS, kiểm scope riêng cho thao tác, áp dụng phân quyền nghiệp vụ và cô lập backend khỏi request không xác thực.

**Câu hỏi tự kiểm tra:**

1. **Gateway nhận request đầu tiên có buộc `aud=gateway` không?** Không. Phụ thuộc gateway có phải RS đích hay kiểm thay RS phía sau.
2. **Token `aud=api://orders` có dùng cho `api://payments` vì đi qua cùng hostname không?** Không.
3. **`active: true` có đủ để route request không?** Không; phải kiểm audience, scope, thời hạn, issuer và các điều kiện khác.
4. **Gateway chỉ forward thì ai kiểm audience?** RS đích, trừ khi hệ thống giao rõ việc xác minh cho gateway qua hợp đồng an toàn.
5. **Gateway muốn gọi API B bằng token dành cho API A phải làm gì?** Sử dụng token đúng audience qua một grant/trao đổi được AS cho phép, không chuyển tiếp token sai đích.

## 14. Checklist triển khai và ghi nhớ

Trước khi đưa gateway ra production, xác minh:

1. **Đã chọn rõ kiến trúc**: gateway là RS, xác minh thay từng API, hay reverse proxy thuần.
2. **Đã định nghĩa expected audience** cho mỗi API/route hoặc cho gateway như RS theo hợp đồng với AS.
3. **Đã ràng buộc issuer và tenant**; không tin mọi token chỉ vì cùng một chuỗi `aud`.
4. **Đã kiểm `active`, audience, scope và hạn dùng** từ introspection đáng tin hoặc nguồn xác minh tương đương, không từ header do Client tự khai.
5. **Đã bảo vệ route mapping** trước rewrite/path bypass và có deny-by-default khi thiếu policy.
6. **Đã xác định hợp đồng gateway→backend**: backend tự xác minh, nhận ngữ cảnh đã chứng thực hoặc token mới đúng audience; luôn kiểm quyền trên bản ghi.
7. **Đã kiểm sender binding** khi dùng mTLS/DPoP; không đánh mất bằng chứng khi proxy.
8. **Đã kiểm cache và thu hồi**: TTL hữu hạn, không vượt `exp`, tôn trọng `no-store`, đo độ trễ thu hồi.
9. **Đã diễn tập lỗi AS**: timeout/5xx không biến thành cho phép; log không chứa bearer token, metadata nhạy cảm hay credential introspection.
10. **Đã kiểm thử cross-route/cross-tenant/cross-issuer** và tình huống token dùng sai backend.

**Ghi nhớ:** Audience của gateway không được xác định bằng tên gateway mà bằng **vai trò Resource Server và hợp đồng tài nguyên được bảo vệ**. Một gateway có thể xác minh `aud` thay API đích, nhưng không được biến mọi token đi qua nó thành token dùng được cho mọi route. **Opaque token + introspection** giúp tra cứu trạng thái có thẩm quyền; bảo mật thực tế vẫn phụ thuộc vào kiểm audience, scope, hạn, thu hồi, ranh giới tin cậy và quyền nghiệp vụ.

### Tài liệu tiêu chuẩn

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
