# Kiểm tra scope của opaque access token tại Resource Server

## 1. Kiểm tra scope nhằm bảo vệ điều gì?

Một Client gửi access token để gọi API không có nghĩa mọi chức năng của API đều được phép. Ví dụ ứng dụng bán hàng cần đọc đơn hàng nhưng không được xóa đơn hoặc hoàn tiền. **Scope validation** là bước Resource Server (RS) kiểm tra access token đã thực sự được cấp phạm vi thao tác cần thiết cho request hiện tại hay chưa.

Trong OAuth 2.0, **Authorization Server (AS)** quyết định scope được cấp dựa trên Client, authorization grant, quyền của chủ thể và chính sách; **Resource Server** thực thi scope ở từng endpoint. Một token có `scope=orders.read` không được tự sử dụng để gọi `POST /orders` nếu route đó yêu cầu `orders.create`.

Với **opaque access token**, token thường chỉ là một chuỗi tham chiếu khó đoán. RS không được đọc chuỗi hoặc tiền tố của nó để suy ra quyền. Một cách phổ biến là RS hỏi AS qua **OAuth 2.0 Token Introspection (RFC 7662)**, nhận metadata `active`, `scope`, `aud` và các trường khác được AS cho phép trả, rồi kiểm tra theo chính sách của API.

Đây là bài thuộc chương **Scope** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu không chỉ là biết scope là gì mà là **triển khai việc kiểm tra scope đúng, có thể kiểm thử và không mở quyền trong tình huống lỗi**, đồng thời phối hợp với issuer, audience, thời hạn, thu hồi, cache và phân quyền nghiệp vụ.

> **Quy tắc nền tảng:** Một API chỉ xử lý request khi token **được xác minh tin cậy, còn hiệu lực, dành cho đúng Resource Server, có đủ scope cần thiết**, và chủ thể/Client có **quyền trên tài nguyên cụ thể** theo chính sách.

## 2. Đặt scope validation đúng vị trí trong chuỗi xác minh token

Không kiểm tra scope tách rời khỏi quá trình xác minh token. Cùng chuỗi `scope=orders.read` có thể xuất hiện trong metadata của token hết hạn, token bị thu hồi hoặc token dành cho API khác.

Một pipeline hợp lý:

1. Nhận bearer token từ header `Authorization` qua kết nối được bảo vệ.
2. Xác định AS/issuer đáng tin cậy từ **cấu hình phía server**.
3. Lấy metadata bằng introspection hoặc cache đã xác minh và còn hợp lệ.
4. Kiểm tra `active` đúng kiểu boolean `true`, cùng những ràng buộc issuer, audience, thời hạn, token type hoặc sender constraint theo hợp đồng.
5. Ánh xạ **route + HTTP method + hành động nghiệp vụ** sang scope yêu cầu.
6. Phân tích scope được AS cấp thành **tập các scope-token**, rồi đánh giá chính sách AND/OR đã định nghĩa.
7. Kiểm tra quyền theo chủ thể, Client, tenant và đối tượng dữ liệu tại RS.
8. Chỉ khi tất cả điều kiện cần đạt mới thực thi nghiệp vụ.

```mermaid
flowchart TD
    A[Request + Bearer opaque token] --> B{Có token hợp lệ về cú pháp?}
    B -- Không --> X[401 - Missing/invalid credential]
    B -- Có --> C[Introspection hoặc cache đã xác minh]
    C --> D{Metadata tin cậy và active true?}
    D -- Không xác minh được --> Y[Không cấp quyền - lỗi hạ tầng phù hợp]
    D -- Token không active --> X
    D -- Có --> E{Issuer, audience, lifetime hợp lệ?}
    E -- Không --> X
    E -- Có --> F[Lấy scope đã cấp từ metadata]
    F --> G{Đủ scope theo policy của route?}
    G -- Không --> H[403 - insufficient_scope]
    G -- Có --> I{Được phép trên tài nguyên cụ thể?}
    I -- Không --> J[403 hoặc 404 theo chính sách]
    I -- Có --> K[Thực thi nghiệp vụ]
```

Đường đi này tách **token không hợp lệ** khỏi **token hợp lệ nhưng thiếu quyền** và **không thể xác minh token do hạ tầng lỗi**. Ba tình huống cần được xử lý khác nhau.

## 3. RS phải kiểm tra scope *được cấp*, không phải scope *được yêu cầu*

Trong OAuth 2.0 có ba khái niệm cần phân biệt:

| Khái niệm | Nguồn | RS có được tin để cấp quyền không? |
| --- | --- | --- |
| **Requested scope** | Client gửi tới authorization/token endpoint | **Không**. Đây chỉ là yêu cầu |
| **Granted/issued scope** | AS xác nhận và gắn với access token | **Có thể**, sau khi xác minh metadata và các điều kiện khác |
| **Required scope** | Chính sách API/RS định nghĩa cho route hoặc thao tác | **Có**, nếu nguồn cấu hình chính sách được bảo vệ |

Ví dụ Client yêu cầu:

```text
requested = "orders.read orders.write"
```

AS chỉ cấp:

```json
{
  "access_token": "otk_random_reference_example",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

RS phải kiểm tra theo `orders.read` thực tế được AS cấp, **không** dùng `orders.write` từ request ban đầu. Theo RFC 6749, khi scope được cấp khác scope mà Client yêu cầu, token response phải nêu scope được cấp.

**Không tin header tự đặt như `X-OAuth-Scope: orders.write`, query `?scope=admin` hoặc JSON body do Client gửi.** Các giá trị này không phải bằng chứng cấp quyền. Chính sách scope cần xuất phát từ RS, còn quyền mà token mang phải đến từ AS đáng tin cậy.

## 4. Lấy scope từ introspection của opaque access token

### 4.1. Request introspection

RS gọi endpoint introspection đã cấu hình của AS qua HTTPS. Ví dụ dùng HTTP Basic cho **credential của RS**:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_random_reference_example&token_type_hint=access_token
```

**`token`** trong body là access token cần xác minh; **Basic credential** dùng để AS xác thực/phân quyền bên introspect. `token_type_hint` chỉ là gợi ý tùy chọn; nó không xác nhận token đúng loại. Không đưa token vào URL hoặc log. Không lấy địa chỉ introspection từ input Client hay chuỗi opaque token.

### 4.2. Phản hồi khi token còn hoạt động

```json
{
  "active": true,
  "scope": "orders.read orders.list",
  "client_id": "sales-dashboard",
  "sub": "user-123",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

`exp` ở đây là **Unix timestamp minh họa**, không phải thời gian hiện hành hay cấu hình cần sao chép.

Theo **RFC 7662**, `active` là trường bắt buộc trong phản hồi introspection thành công; `scope`, `aud`, `iss`, `sub`, `client_id`, `exp` là những trường có điều kiện và **không bắt buộc xuất hiện trong mọi phản hồi**. Nếu route cần `orders.read` mà response thiếu `scope`, RS **không được mặc định cấp scope đó**. Đối với hợp đồng có yêu cầu audience, issuer, expiry, thiếu trường tương ứng cũng phải được xử lý theo nguyên tắc không cấp quyền khi thiếu bằng chứng.

### 4.3. Phản hồi token không hoạt động

```json
{
  "active": false
}
```

Nếu `active: false`, RS từ chối **trước khi** xem scope. Không tái sử dụng metadata scope của token đã bị thu hồi hoặc hết hạn. Một phản hồi HTTP `200` với `active: false` chỉ có nghĩa là **introspection request được xử lý**, không phải token được chấp nhận.

Nếu AS timeout, trả `5xx` hoặc từ chối credential introspection của RS, vấn đề là **không có bằng chứng xác minh hiện hành** hoặc lỗi tích hợp. RS không được suy diễn `active: true` từ lỗi này.

## 5. Scope được biểu diễn và so khớp chính xác ra sao?

Theo **RFC 6749 mục 3.3**, `scope` là danh sách các *scope-token* ngăn cách bằng dấu cách (`SP`). Tên scope mang ý nghĩa do AS/RS quy định, có phân biệt chữ hoa và chữ thường. RFC không quy định tự động phân cấp khi tên có dấu chấm hoặc dấu hai chấm.

```text
"orders.read orders.list" -> {"orders.read", "orders.list"}
"orders.readonly"         -> {"orders.readonly"}
"Orders.Read"             -> {"Orders.Read"}
```

Các kết luận cần kiểm tra:

- `orders.read` **không bằng** `orders.readonly`.
- `orders.read` **không bằng** `Orders.Read`.
- `orders.read` **không tự động được bao hàm** bởi `orders.write`.
- `orders.*` **không mặc nhiên là wildcard**; chỉ có nghĩa đặc biệt nếu chính sách AS/RS đặc tả rõ.
- Scope của token A **không được cộng dồn** với scope của token B chỉ vì cùng Client hoặc `sub`.

Sai lầm điển hình:

```javascript
// SAI: chuỗi con không phải quyền độc lập.
if (metadata.scope.includes("orders.read")) {
  allow();
}
// "orders.readonly" cũng chứa "orders.read".
```

Nên **parse danh sách đã được xác minh** thành tập rồi so khớp phần tử chính xác.

### 5.1. Xử lý dữ liệu sai định dạng

| Metadata `scope` | Cách đánh giá cho route cần `orders.read` |
| --- | --- |
| `"orders.read orders.list"` | Có `orders.read` |
| `"orders.readonly"` | **Không có** `orders.read` |
| `"Orders.Read"` | **Không có** `orders.read` |
| `""` | Không có scope được chứng minh |
| Không có trường `scope` | Không có bằng chứng scope cần thiết |
| JSON array/object/number | Không đúng kiểu chuỗi theo RFC 7662; không tự ép kiểu |
| `"orders.read orders.read"` | Quyền logic không tăng; có thể ghi nhận sai định dạng/hợp đồng |
| `"orders.read,orders.write"` | **Không phải** hai scope cách nhau bằng dấu cách; có thể là một token tên khác |

Với hệ thống đòi tuân thủ chặt RFC 6749, có thể **từ chối response có cú pháp `scope` bất thường** (dấu cách thừa, ký tự không hợp lệ) thay vì cố sửa lỗi. Nếu AS triển khai một biến thể được tài liệu hóa, cần hợp đồng tương thích rõ và vẫn phải bảo đảm không “mở quyền do parser khoan dung”.

## 6. Mapping route → required scope

Kiểm tra scope chỉ đúng khi **RS biết mỗi thao tác cần quyền gì**. Nên có bảng chính sách được quản lý như cấu hình/code có kiểm thử, chứ không để developer tự suy từ HTTP method rồi bỏ sót route nhạy cảm.

| Endpoint | Method | Required scope ví dụ | Kiểm tra nghiệp vụ bổ sung |
| --- | --- | --- | --- |
| `/orders` | GET | `orders.read` | Chỉ liệt kê đơn thuộc phạm vi cho phép |
| `/orders/{id}` | GET | `orders.read` | Chủ thể được đọc đơn hàng này |
| `/orders` | POST | `orders.create` | Có quyền tạo trong tenant hiện tại |
| `/orders/{id}` | PATCH | `orders.update` | Có quyền sửa đơn và trạng thái cho phép |
| `/orders/{id}/cancel` | POST | `orders.cancel` | Có quyền hủy, đơn chưa khóa |
| `/invoices/{id}` | GET | `invoices.read` | Có quyền xem hóa đơn trong tenant |
| `/invoices/{id}/export` | POST | `invoices.export` | Được phép xuất dữ liệu, xét giới hạn tải |
| `/payments/{id}/refund` | POST | `payments.refund` | Hạn mức, phân nhiệm, phê duyệt |

Các tên scope là **ví dụ ứng dụng**, không phải scope tiêu chuẩn của OAuth 2.0.

Quy tắc kiểm soát:

1. **Default deny:** route bảo vệ nhưng chưa có policy rõ không được tự thành public hoặc chấp nhận mọi token có `active:true`.
2. **Tách method và hành động:** `GET` và `POST` cùng path có thể yêu cầu scope khác nhau.
3. **Không gộp scope quá rộng vì tiện lợi:** quyền xem và quyền xuất dữ liệu có thể có rủi ro khác nhau.
4. **Áp dụng cùng policy ở mọi instance RS:** tránh một node yêu cầu `orders.update` còn node khác chỉ yêu cầu `orders.read`.
5. **Có exception rõ ràng:** public health check, tài nguyên công khai phải được khai báo riêng, không vô tình bypass middleware.

## 7. Kiểm tra một scope, nhiều scope AND và nhiều scope OR

Một route có thể cần **một** scope, **tất cả** scope hoặc **ít nhất một** trong các scope được chấp nhận. Đây là lựa chọn **chính sách của RS**; RFC 6749 không tự quy định ý nghĩa AND/OR giữa các scope.

### 7.1. Cần một scope cụ thể

```text
Policy: required = orders.read
Token scopes: {orders.read, orders.list}
Kết quả: đạt điều kiện scope
```

### 7.2. Cần tất cả scope (AND)

Ví dụ một thao tác vừa đọc dữ liệu cá nhân vừa xuất dữ liệu:

```text
Policy: allOf = [customers.read, customers.export]
Token:  {customers.read, customers.export}
=> Đủ scope

Token:  {customers.read}
=> Thiếu customers.export
```

### 7.3. Chấp nhận một trong các scope (OR)

Ví dụ một route đọc báo cáo có hai nhóm quyền được AS định nghĩa tương đương đối với **chức năng cụ thể đó**:

```text
Policy: anyOf = [reports.read, reports.audit]
Token:  {reports.audit}
=> Đủ điều kiện scope
```

**OR không đồng nghĩa “chỉ cần một scope bất kỳ”.** Danh sách thay thế phải được đặc tả bởi API owner, thẩm định sự tương đương về quyền và được kiểm thử. Trường hợp nhiều nhóm điều kiện có thể kết hợp: `allOf=[orders.read]` cùng `anyOf=[orders.own, orders.team]`, nếu AS/RS đã quy định rõ ngữ nghĩa.

### Không tự suy ra quan hệ phân cấp

`orders.admin` không mặc định bao hàm `orders.read`. Nếu hệ thống có “scope cấp cao”, nên có **bảng implication được phê duyệt** hoặc phát hành token với tập scope thực tế được chuẩn hóa; không dùng so khớp tiền tố như `orders.*` mà chưa có thiết kế. Khi đổi chính sách implication phải đánh giá tác động tới token cũ, RS cache và quyền đã cấp.

## 8. Audience và issuer phải được kiểm tra trước khi tin scope

Đôi khi nhiều API dùng scope trùng tên như `read` hoặc `write`. Token có `scope=read` nhưng **audience là billing-api** không phải bằng chứng cấp quyền cho orders-api.

```text
Token X:
  iss   = https://auth.example.test
  aud   = https://billing-api.example.test
  scope = "read"
  active = true

Request:
  GET https://orders-api.example.test/orders/42

Kết quả:
  TỪ CHỐI - audience không thuộc orders-api.
```

**Issuer** xác định nguồn phát hành được phép; **audience** xác định Resource Server được dùng token; **scope** xác định nhóm thao tác. Cả ba là những điều kiện độc lập.

Với opaque token, RS thường **không thể suy issuer từ nội dung token**. Endpoint introspection phải được chọn từ cấu hình tin cậy. Nếu hệ thống chấp nhận nhiều issuer, cần cơ chế phân giải trust domain được xác thực theo route/tenant hoặc hợp đồng, không thử gửi token tới các URL tùy ý do Client cung cấp.

`iss` và `aud` là các trường tùy chọn của RFC 7662, nhưng **RS có thể yêu cầu bắt buộc theo hợp đồng**. Nếu dùng phương án xác định issuer/resource binding từ endpoint và credential RS thay cho claim trực tiếp, phương án đó cũng phải được mô tả và kiểm thử trước, **không tự bỏ kiểm tra khi trường thiếu**.

RFC 8707 mô tả tham số `resource` trong một số yêu cầu cấp quyền/token để định danh resource đích. **`resource` không phải tham số introspection bắt buộc theo RFC 7662**; không đồng nhất việc Client xin một resource với việc token đã thực sự được cấp cho resource đó.

## 9. Phân quyền theo đối tượng: scope hợp lệ vẫn có thể bị từ chối

Một access token có `active:true`, `scope=orders.read`, issuer và audience đúng có thể được dùng bởi người dùng A. Nếu A gọi `GET /orders/42` mà đơn hàng 42 thuộc người dùng B hoặc tổ chức khác, RS phải **từ chối**.

Đây là phân biệt giữa:

| Bước | Câu hỏi |
| --- | --- |
| Token validation | Token có đang hợp lệ, đúng AS và đúng API không? |
| Scope validation | Token có phạm vi thao tác `orders.read` không? |
| Principal validation | Chủ thể hoặc Client có được nhận diện và còn được phép không? |
| Object-level authorization | Chủ thể có quyền đọc **đơn hàng 42** không? |
| Business constraints | Đơn hàng có thuộc trạng thái/khu vực cho phép thao tác không? |

**Scope không thay thế ownership, tenant isolation, RBAC, ABAC hoặc chính sách trên bản ghi.** Lỗi chỉ kiểm tra scope rồi bỏ qua quyền đối tượng là nguyên nhân phổ biến của **Broken Object Level Authorization (BOLA)**.

Đối với `client_credentials`, token thường đại diện **ứng dụng hoặc service**, không mặc nhiên đại diện một người dùng. RS phải có chính sách route dành cho service principal nếu phù hợp; không tự thay `sub` thiếu bằng `client_id` rồi cho phép truy cập “dữ liệu của người dùng”.

### Scope có thể thay đổi theo tài nguyên?

Một API có thể dùng chính sách:

```text
GET /orders/{id}:
  requiredScope = orders.read
  resourcePermission = canReadOrder(principal, id)
```

Nếu quyền đọc một đơn hàng được rút, thay đổi có thể diễn ra ở **kho chính sách nghiệp vụ** chứ không phải danh sách scope đã cấp. Vì vậy hai tầng cache (introspection và authorization nghiệp vụ) cần được quản lý riêng, có TTL và quy tắc invalidation tương ứng.

## 10. Triển khai parser và bộ đánh giá scope an toàn

Ví dụ dưới đây là **JavaScript minh họa**. Nó dùng cú pháp scope-token của RFC 6749 và **từ chối dữ liệu sai định dạng** thay vì âm thầm sửa để mở quyền. Những hàm thực thi introspection và chính sách khác được mô tả ở mục tiếp theo.

```javascript
// RFC 6749 scope-token:
// %x21 / %x23-5B / %x5D-7E ; các token ngăn cách bởi một SP.
const SCOPE_LIST_RE =
  /^[\x21\x23-\x5B\x5D-\x7E]+(?: [\x21\x23-\x5B\x5D-\x7E]+)*$/;

function parseGrantedScopes(scopeValue) {
  // Trường scope tùy chọn theo RFC 7662. Khi route cần quyền,
  // thiếu scope không phải bằng chứng có quyền đó.
  if (scopeValue === undefined) return new Set();
  if (typeof scopeValue !== "string") {
    throw new Error("invalid_introspection_scope_type");
  }
  if (scopeValue.length === 0) return new Set();
  if (!SCOPE_LIST_RE.test(scopeValue)) {
    throw new Error("invalid_introspection_scope_syntax");
  }
  return new Set(scopeValue.split(" "));
}

function checkScopePolicy(grantedScopes, policy) {
  if (!policy || !Array.isArray(policy.allOf) ||
      !Array.isArray(policy.anyOf)) {
    // Route chưa được cấu hình policy: không mở quyền mặc định.
    throw new Error("missing_or_invalid_route_policy");
  }
  const hasAll = policy.allOf.every(s => grantedScopes.has(s));
  const hasAny =
    policy.anyOf.length === 0 ||
    policy.anyOf.some(s => grantedScopes.has(s));
  return hasAll && hasAny;
}

const readPolicy = {
  allOf: ["orders.read"],
  anyOf: []
};

const exportPolicy = {
  allOf: ["invoices.read", "invoices.export"],
  anyOf: []
};

// Chỉ dùng grantedScopes được parse từ metadata tin cậy.
```

Vì parser nghiêm ngặt yêu cầu một dấu cách giữa scope-token, các response chứa khoảng trắng thừa sẽ bị xem là sai cú pháp. Nếu AS của hệ thống có quy ước khác đã được tài liệu hóa, cần viết parser theo **hợp đồng cụ thể và kiểm thử an ninh**, không tùy ý thay đổi parser từng API.

Hàm `checkScopePolicy` dùng `allOf=[]` và `anyOf=[]` cho điều kiện trống; với route thực tế cần **cấu hình policy có nghĩa**, tránh tình trạng vô ý đặt cả hai tập trống cho endpoint cần bảo vệ. Một bước kiểm tra ở thời điểm khởi động nên phát hiện policy rỗng không được phép, route trùng hoặc route chưa khai báo.

## 11. Ví dụ đầy đủ: middleware kiểm tra scope qua introspection

Đoạn mã sau chỉ minh họa **trình tự kiểm soát an ninh**, không phải một thư viện OAuth đã hoàn thiện.

```javascript
async function authorizeRoute(request, route, resourceId) {
  const token = parseBearerToken(request.headers.authorization);
  if (!token) return unauthorizedBearer();

  // Route và policy phải đến từ cấu hình server-side.
  const policy = protectedRoutePolicy(route);
  if (!policy) return denyDueToMissingRoutePolicy();

  let metadata;
  try {
    metadata = await trustedIntrospectionOrUnexpiredCache({
      token,
      issuer: TRUSTED_ISSUER,
      resourceServer: ORDERS_RS_ID
    });
  } catch (error) {
    // Timeout, HTTP 5xx, lỗi credential RS hoặc schema lỗi
    // không được xem là token hợp lệ.
    reportVerificationFailureWithoutToken(error);
    return serviceUnavailable();
  }

  if (metadata?.active !== true) return invalidToken();
  if (!issuerAudienceAndLifetimeValid(metadata, {
    issuer: TRUSTED_ISSUER,
    audience: ORDERS_RS_AUDIENCE
  })) return invalidToken();

  let grantedScopes;
  try {
    grantedScopes = parseGrantedScopes(metadata.scope);
  } catch (error) {
    // Lỗi contract của introspection, không cho qua.
    reportMalformedMetadataWithoutToken(error);
    return serviceUnavailable();
  }

  if (!checkScopePolicy(grantedScopes, policy.scope)) {
    return insufficientScope(policy.displayRequiredScopes);
  }

  // Quyền trên bản ghi được kiểm tra riêng cho mỗi request.
  const principal = await resolveTrustedPrincipal(metadata);
  if (!(await canPerformBusinessOperation(
    principal, route, resourceId
  ))) {
    return forbiddenOrNotFoundAccordingToPolicy();
  }

  return executeProtectedOperation(request, route, resourceId);
}
```

Điểm kiểm soát quan trọng:

- `TRUSTED_ISSUER`, `ORDERS_RS_ID` và `ORDERS_RS_AUDIENCE` là cấu hình **được quản trị ở phía RS**, không lấy từ header tùy ý do Client gửi.
- `trustedIntrospectionOrUnexpiredCache` cần xác thực AS, dùng TLS, kiểm soát timeout, schema, cache TTL và ngữ cảnh token.
- `metadata.active` phải thực sự là boolean `true`, không phải chuỗi `"true"` hoặc một trường truthy.
- `checkScopePolicy` đánh giá **tập scope của chính token hiện tại**, không cộng dồn token theo `sub`.
- Quyền nghiệp vụ có thể tiếp tục từ chối dù scope đã đạt.

Trong code production cần thêm giới hạn kích thước token và response, sender-constrained token nếu có, audit, retry kiểm soát, kiểm tra tenant, xử lý cache lỗi và kiểm thử đồng thời.

## 12. Trả 401, 403 hay lỗi hạ tầng?

Việc mã hóa lỗi đúng giúp Client biết nên lấy token khác, xin quyền mới hay báo dịch vụ gặp vấn đề.

| Tình huống | Phản hồi RS thường phù hợp | Giải thích |
| --- | --- | --- |
| Không gửi access token | **401 Unauthorized** | Chưa có bearer credential |
| Token hết hạn hoặc introspection `active:false` | **401**, có thể `invalid_token` | Token không được chấp nhận |
| Sai issuer/audience hoặc ràng buộc token quan trọng | **401**, khi hợp đồng áp dụng | Token không hợp lệ cho RS |
| Token hợp lệ nhưng thiếu scope route cần | **403 Forbidden**, `insufficient_scope` | Đã xác minh token nhưng quyền thao tác không đủ |
| Token đủ scope nhưng không được truy cập bản ghi | **403** hoặc **404** | Quyền nghiệp vụ từ chối hoặc che giấu sự tồn tại tài nguyên |
| AS timeout/`5xx`, cache không hợp lệ | **503** hoặc lỗi dịch vụ phù hợp | Không có đủ bằng chứng xác minh |
| Credential introspection của RS bị AS từ chối | Lỗi tích hợp/vận hành tại RS | Không phải bằng chứng Client access token sai |

Theo **RFC 6750**, lỗi thiếu scope có thể trả:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.create"
Cache-Control: no-store
```

Với token không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Trường `scope` trong `WWW-Authenticate` có thể cho Client biết phạm vi cần thiết; **không tiết lộ chi tiết nhạy cảm về chính sách hoặc tài nguyên** vượt hợp đồng API. Khi chính sách yêu cầu giấu sự tồn tại bản ghi, RS có thể áp dụng `404` mà không thay đổi quyết định từ chối thực tế.

**Không tự động coi mọi 403 là tín hiệu để refresh token.** Refresh token grant không được tăng scope vượt grant đã cấp. Nếu Client cần quyền mới, nó phải đi qua luồng cấp quyền thích hợp và được AS chấp thuận.

## 13. Kiểm tra scope sau khi refresh access token

Một Client có thể lấy access token mới bằng `grant_type=refresh_token`. Nhưng **scope của access token mới phải được đánh giá độc lập**, không copy metadata của access token trước.

```text
Token A: scope = "orders.read orders.write"
Token B: scope = "orders.read"

Client gửi Token B đến POST /orders
=> Không đủ orders.create/orders.write theo policy của route
=> Không được lấy scope từ Token A để cho qua.
```

Theo RFC 6749, khi refresh token request có `scope`, scope được yêu cầu **không được vượt phạm vi grant đã cấp ban đầu**. AS còn có thể áp dụng thay đổi chính sách hiện hành và cấp quyền hẹp hơn hoặc từ chối theo hợp đồng.

**Không nên mặc định refresh thành công nghĩa access token cũ đã bị thu hồi.** Đó là quyết định của AS. Nếu quyền bị rút, cần chiến lược thu hồi access token đã cấp hoặc kiểm tra quyền nghiệp vụ theo chính sách, chứ không chỉ dựa vào lần refresh tiếp theo.

## 14. Caching introspection mà không kéo dài quyền cũ

RS có thể cache metadata introspection để giảm độ trễ. Nhưng cache chứa `scope` là **ảnh chụp tại thời điểm AS xác minh**, không phải lời bảo đảm quyền tồn tại mãi.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Introspection cache
    participant A as Authorization Server
    C->>R: GET /orders + opaque token
    R->>A: Introspection
    A-->>R: active=true, scope=orders.read, exp=...
    R->>K: Cache metadata 15 giây
    Note over A: AS thu hồi token hoặc grant
    C->>R: GET /orders lần tiếp
    R->>K: Cache hit còn thời hạn
    K-->>R: Metadata từ trước thu hồi
    R-->>C: Có thể được xử lý nếu policy cho phép stale
    Note over R: TTL hết hoặc cache bị invalidation
    R->>A: Introspection lại
    A-->>R: active=false
    R-->>C: 401 invalid_token
```

**TTL 15 giây chỉ là ví dụ.** Nếu yêu cầu thu hồi có hiệu lực ở mọi RS trong tối đa 10 giây, cache dương 15 giây **không đáp ứng** khi thiếu cơ chế invalidation hoặc kiểm tra bổ sung được thiết kế đúng.

Một chính sách cache dương minh họa:

```text
if introspection.active is exactly boolean true:
    remaining = introspection.exp - now       # nếu exp có
    ttl = min(
        configured_max_ttl,
        remaining,
        revocation_staleness_budget,
        other_policy_limits
    )
    cache_verified_metadata_only_while_ttl_positive(ttl)
```

Khi `exp` bị thiếu, RS cần hợp đồng đủ tin cậy để quyết định TTL bảo thủ hoặc không cache; nếu `exp` là bắt buộc theo chính sách thì phải từ chối. Không để cache sống vượt thời hạn token và **không kéo dài TTL trong outage**. Cache âm `active:false` nếu sử dụng cũng phải có TTL phù hợp, không trộn với lỗi timeout/`5xx`.

### Cache key không thể chỉ dựa trên subject

Kết quả introspection có thể khác nhau theo token, issuer, RS/caller, tenant và policy. Nếu cache theo `sub=user-123`, **một token mới có scope hẹp hơn vẫn có thể nhận scope cũ**. Cache key phải gắn với **token cụ thể** và ngữ cảnh tin cậy ảnh hưởng kết quả, có thể dùng fingerprint/HMAC nội bộ để tránh lưu raw bearer token trong log/cache key công khai.

Đồng bộ thu hồi ở AS và cache RS cần được đánh giá end-to-end; xóa quyền tại AS không bảo đảm tất cả RS nhìn thấy ngay nếu còn cache và replication lag.

## 15. Scope validation trong hệ thống nhiều Resource Server

Giả sử có `orders-api`, `billing-api`, `profile-api`. Cả ba do cùng AS phát token, nhưng mỗi API có tập scope riêng:

| RS | Audience | Scope tiêu biểu |
| --- | --- | --- |
| Orders API | `https://orders-api.example.test` | `orders.read`, `orders.create` |
| Billing API | `https://billing-api.example.test` | `invoices.read`, `payments.refund` |
| Profile API | `https://profile-api.example.test` | `profile.read`, `profile.update` |

Nếu Client có token O với `scope=orders.read` và chỉ được cấp cho orders-api:

- **Orders API** có thể xử lý route đọc sau khi kiểm tra các điều kiện còn lại.
- **Billing API** phải từ chối token O do sai audience, kể cả nếu có scope trùng tên.
- **Profile API** không được nhận token O chỉ vì cùng issuer hoặc cùng `sub`.

**Không cần bắt buộc một token trên mỗi RS trong mọi thiết kế.** AS có thể phát token nhiều audience khi chính sách cho phép, nhưng tăng phạm vi tác động nếu token bị lộ. Mỗi RS vẫn phải kiểm tra đúng audience và scope cần thiết.

Với các token đa audience hoặc scope chung tên, hợp đồng cần làm rõ **scope áp dụng cho resource nào**. Nếu AS có cơ chế metadata theo caller/resource, RS phải sử dụng đúng kênh introspection và không chia sẻ phản hồi không phù hợp qua cache giữa các RS.

## 16. Bảo vệ lỗi cấu hình và drift chính sách scope

Việc đặt bảng route → scope đúng ban đầu chưa đủ. Khi hệ thống phát triển, một route mới có thể bị bỏ quên, hoặc AS và RS hiểu khác nhau về scope.

### Những nguồn drift thường gặp

| Sự thay đổi | Lỗi có thể xảy ra | Biện pháp |
| --- | --- | --- |
| Thêm route mới | Không gắn middleware scope | Test phát hiện route bảo vệ chưa có policy |
| Đổi scope `orders.write` thành `orders.update` | AS cấp tên mới, RS yêu cầu tên cũ | Versioned contract và rollout theo giai đoạn |
| Bổ sung chức năng export | Vô tình dùng scope đọc để xuất hàng loạt dữ liệu | Đánh giá rủi ro và định nghĩa scope riêng nếu cần |
| Đổi audience/issuer | Cache hoặc token cũ được tin ở API sai | Trust policy và invalidation nhất quán |
| Tách một API thành hai RS | Một token quá rộng dùng xuyên dịch vụ | Xác định lại resource indicators và audience |
| Thêm quyền “admin” | RS coi `admin` tự bao hàm mọi scope | Chỉ áp dụng implication rule được đặc tả/kiểm thử |
| Bỏ quyền của người dùng | Token cũ vẫn có scope | Revocation hoặc kiểm tra quyền hiện hành tại RS |

### Kiểm tra chính sách ở thời điểm triển khai

Nên có kiểm thử/validation trong CI để:

- Liệt kê mọi route được bảo vệ và xác nhận có policy scope rõ ràng.
- Bảo đảm tên scope tồn tại trong registry/hợp đồng AS–RS.
- Phát hiện route đang dùng wildcard/fallback dễ mở quyền.
- Test trường hợp thiếu scope, sai audience và token bị thu hồi.
- Phát hiện thay đổi policy tạo quyền mới nhưng chưa được phê duyệt.

Hướng vận hành này giúp scope validation trở thành **quy tắc hệ thống**, không phụ thuộc vào việc developer nhớ thêm một câu lệnh `if` vào từng controller.

## 17. Hiệu năng, outage và nguyên tắc fail closed

Với opaque token, một RS có thể gọi introspection trên các **cache miss**. Nếu không tối ưu, request kiểm tra scope có thể kéo theo round trip mạng đến AS.

```text
introspection_RPS ≈ API_RPS × (1 − cache_hit_ratio)
```

Ví dụ RS xử lý 8.000 API request/giây và cache hit 95%, số yêu cầu introspection khoảng **400 request/giây**, chưa tính retry và lưu lượng của RS khác. Đây là ước lượng minh họa; token dùng một lần và các biến động traffic có thể khiến cache hit thực khác nhiều.

Biện pháp thực hành:

1. Dùng connection pooling, TLS đúng, timeout hữu hạn.
2. Giới hạn concurrent introspection để AS không quá tải.
3. Dùng single-flight theo token/ngữ cảnh để giảm các cache miss đồng thời.
4. Retry ít lần, có backoff/jitter và ngân sách request rõ.
5. Cache dương trong TTL cho phép, nhưng không mở rộng thời gian thu hồi.
6. Đo p95/p99 introspection latency, cache hit và tỷ lệ lỗi.

**Không chuyển timeout hoặc HTTP `5xx` thành “scope = all” hoặc `active:true`**. Khi AS không sẵn sàng và cache không còn hợp lệ, RS **không được cấp quyền**. Một lỗi hạ tầng như `503` thường dễ chẩn đoán hơn `401 invalid_token` giả, tránh khiến Client đăng xuất hàng loạt vì sự cố AS.

Nếu AS trả `401` cho chính credential introspection của RS, RS cần cảnh báo cấu hình/quyền giữa RS–AS, không coi đó là bằng chứng scope của access token Client đã hết.

## 18. Quan sát lỗi scope mà không làm lộ token

Một hệ thống cần biết có bao nhiêu request bị từ chối vì thiếu scope, nhưng **bearer token và metadata introspection có thể chứa dữ liệu nhạy cảm**.

| Log/metric | Dữ liệu phù hợp | Dữ liệu nên tránh |
| --- | --- | --- |
| `authz_denials_total` | Route, mã lỗi `insufficient_scope`, RS | Raw bearer token, email |
| `introspection_latency_ms` | Latency p50/p95/p99, issuer ID đã kiểm soát | Token trong label |
| `introspection_cache_hit_ratio` | Hit/miss theo RS và môi trường | `sub` làm metric label |
| `scope_policy_misconfig_total` | Số route thiếu policy, loại lỗi cấu hình | Dump toàn bộ policy nhạy cảm |
| `token_revocation_propagation_ms` | Từ AS commit revoke đến RS ngừng cho phép | Chỉ đo thời điểm DB update rồi kết luận end-to-end |
| Audit request | Request ID, decision, route, actor nội bộ được bảo vệ | Header `Authorization`, client secret, toàn bộ introspection response |

Khi cần điều tra một token, dùng correlation ID hoặc fingerprint/HMAC nội bộ có bảo vệ, giới hạn truy cập và thời hạn lưu. Không ghi giá trị access token vào URL, trace, ticket hỗ trợ hoặc bản ghi debug.

Một cảnh báo đáng chú ý là **tỷ lệ `insufficient_scope` tăng mạnh sau khi đổi policy**. Nó có thể cho thấy Client chưa xin đúng scope hoặc AS không phát quyền như dự kiến; không nên “sửa nhanh” bằng cách tắt middleware scope.

## 19. Bảng kiểm thử chức năng và an ninh cho scope validation

| Kịch bản | Metadata hoặc điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Scope đúng | `active:true`, scope `orders.read`, đúng issuer/audience | Cho qua bước scope, tiếp tục kiểm tra quyền dữ liệu |
| Scope thiếu | `scope=orders.list`, route cần `orders.read` | `403 insufficient_scope` |
| Scope có tiền tố giống | `orders.readonly`, route cần `orders.read` | Từ chối, không khớp chuỗi con |
| Scope sai hoa/thường | `Orders.Read`, route cần `orders.read` | Từ chối nếu hợp đồng phân biệt |
| Không có scope | Không có trường `scope` | Không tự cấp quyền cho route có required scope |
| Scope sai kiểu | JSON array/object/number | Lỗi schema; không ép kiểu hoặc cấp quyền |
| Scope syntax sai | Dấu cách/tên token bất thường theo contract | Từ chối an toàn; không “sửa” âm thầm |
| Scope AND | Chỉ có một trong hai scope bắt buộc | Không đủ quyền |
| Scope OR | Có một scope trong tập lựa chọn đã cấu hình | Qua scope check khi các điều kiện khác đạt |
| Route chưa gắn policy | Endpoint mới bị bỏ quên | Default deny, test/CI báo lỗi |
| Token active nhưng sai audience | Token dành cho billing, gọi orders | Từ chối token trước scope |
| Token active nhưng issuer không tin cậy | Metadata từ AS không được cho phép | Không chấp nhận |
| Token hết hạn | `exp` đã qua, mặc dù cache từng active | Không cho phép |
| Token bị thu hồi | `active:false` | `401 invalid_token` |
| Token đủ scope nhưng không có quyền bản ghi | User B yêu cầu đơn của user A | Từ chối theo chính sách |
| Client credentials | Token đại diện service, không có subject user | Chỉ route/service policy phù hợp được xử lý |
| Refresh trả scope hẹp hơn | Token B thiếu `orders.create` của Token A | Không tái dùng metadata Token A |
| Hai issuer/tenant dùng chung cache | Token trùng/ngữ cảnh khác | Không trộn metadata scope và quyền |
| Cache dương còn hạn sau revoke | `active:true` cũ từ cache | Độ trễ từ chối nằm trong ngân sách an ninh |
| Cache hết TTL, AS timeout | Không có bằng chứng hiện hành | Fail closed, không cấp quyền |
| AS trả `200` với `active:false` | HTTP request thành công nhưng token inactive | Không kiểm tra scope để cho phép |
| AS từ chối credential của RS | Introspection `401` | Cảnh báo lỗi RS–AS; không coi là scope Client sai |
| Response JSON sai schema | `active="true"` hoặc scope là object | Không tự ép kiểu; từ chối |

Kiểm thử nên kết hợp **mock AS** (để tạo metadata, lỗi và timing đa dạng) với **test tích hợp AS thật** (để kiểm tra grant/scope policy, introspection credential, response format, cache và revoke). Quan trọng là đo **kết quả truy cập cuối cùng tại RS**, không chỉ xác nhận đã gọi hàm `hasScope()`.

## 20. Tình huống áp dụng: quyền xuất hóa đơn trong nền tảng B2B

Một nền tảng có Client `finance-dashboard` và RS `billing-api`. Người dùng có thể xem hóa đơn, nhưng chỉ nhóm tài chính được xuất file tổng hợp.

**Chính sách API đề xuất:**

```text
GET  /invoices/{id}
  audience: https://billing-api.example.test
  allOfScopes: [invoices.read]
  objectPolicy: canViewInvoice(principal, id)

POST /invoices/{id}/export
  audience: https://billing-api.example.test
  allOfScopes: [invoices.read, invoices.export]
  objectPolicy: canExportInvoice(principal, id)
```

AS phát token theo grant đã được cấp:

```json
{
  "active": true,
  "scope": "invoices.read",
  "client_id": "finance-dashboard",
  "sub": "user-456",
  "aud": ["https://billing-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

**Yêu cầu 1:** `GET /invoices/7`. Scope `invoices.read` đạt, nhưng RS còn kiểm tra `user-456` có quyền xem hóa đơn 7 trong tenant tương ứng.

**Yêu cầu 2:** `POST /invoices/7/export`. Token **thiếu `invoices.export`**, nên RS từ chối dù người dùng đã đăng nhập và token còn active. Client phải thực hiện luồng cấp quyền phù hợp nếu chính sách cho phép, không chỉ đặt `X-Scope: invoices.export`.

**Yêu cầu 3:** AS thu hồi `invoices.export` với một token từng có scope đó. RS đang cache metadata cũ có thể chặn trễ; phải kiểm thử thời gian từ revoke đến khi mọi RS ngừng cho phép export. Với thao tác nhạy cảm, có thể cân nhắc kiểm tra quyền nghiệp vụ hiện hành và TTL/invalidation chặt hơn.

### Bài tập thiết kế

1. Nếu một route xuất dữ liệu cần **cả** `invoices.read` và `invoices.export`, tại sao kiểm tra OR lại nguy hiểm?
2. Nếu một người dùng có đủ scope nhưng không thuộc tenant của hóa đơn 7, tầng nào phải chặn?
3. Client nhận access token mới sau refresh nhưng chỉ còn `invoices.read`; RS có được tái dùng kết quả introspection token cũ không?
4. Khi AS bị outage, cách nào giúp vừa giảm tải vừa không tự cấp quyền chưa xác minh?
5. Nếu người quản trị thay đổi route policy trong lúc RS đang có cache introspection, những dữ liệu nào phải được đánh giá lại?

## 21. Những hiểu lầm cần tránh

1. **“Chỉ cần token `active:true` là có quyền.”** Sai: phải kiểm tra scope, issuer, audience và quyền dữ liệu.
2. **“RS có thể tin scope do Client đưa thêm vào request.”** Sai: quyền được AS cấp mới có giá trị.
3. **“`orders.read` là chuỗi con của `orders.readonly` nên hợp lệ.”** Sai: phải so khớp token chính xác.
4. **“`orders.admin` tự bao hàm mọi scope.”** Không nếu không có policy implication được định nghĩa.
5. **“Mỗi route luôn chỉ cần một scope.”** Không: có thể cần AND/OR theo chính sách được đặc tả.
6. **“Thiếu trường `scope` thì cấp mọi quyền.”** Sai: thiếu bằng chứng quyền bắt buộc phải từ chối.
7. **“Có `scope=read` thì dùng được mọi API.”** Sai: audience/ràng buộc resource vẫn áp dụng.
8. **“Scope là role, nên không cần kiểm tra bản ghi.”** Sai: object-level authorization độc lập.
9. **“Lỗi AS timeout nghĩa token không hợp lệ.”** Không chắc; đây là không xác minh được và phải fail closed.
10. **“Refresh token grant là cách tăng scope.”** Sai: không mở rộng vượt grant đã cấp.
11. **“Token vừa thu hồi sẽ bị mọi RS từ chối ngay.”** Không khi cache và đồng bộ còn stale.
12. **“JWT có scope thì không cần kiểm tra audience.”** Sai: cả JWT và opaque đều cần đúng trust/resource binding.
13. **“Scope đủ thì user có quyền với mọi tenant.”** Sai: còn kiểm tra tenant và quyền tài nguyên cụ thể.

## 22. Câu hỏi tự kiểm tra

1. Tại sao phải kiểm tra `active`, issuer và audience trước khi quyết định dựa trên scope?
2. Scope mà Client **yêu cầu** và scope mà AS **thực sự cấp** khác nhau như thế nào?
3. Trong RFC 7662, `scope` có phải trường bắt buộc của introspection response không?
4. Vì sao `scope.includes("orders.read")` là cách kiểm tra nguy hiểm?
5. Trường hợp nào route cần tất cả scope (AND)? Khi nào chấp nhận một trong nhiều scope (OR)?
6. Nếu một route bảo vệ không được gắn policy scope, nên mặc định xử lý ra sao?
7. Token có `orders.read` nhưng `aud=billing-api` có dùng được ở orders-api không?
8. Nếu AS trả `active:false`, RS có được dùng metadata scope từ cache cũ để cấp quyền không?
9. Nếu token hợp lệ và có scope nhưng principal không được đọc đơn hàng 42, quyết định thuộc tầng nào?
10. Vì sao `401 invalid_token`, `403 insufficient_scope` và `503` cho AS outage phải được phân biệt?
11. Khi AS rút quyền nhưng RS còn cache `active:true`, điều gì quyết định thời gian RS phát hiện?
12. Token mới sau refresh có thể có scope hẹp hơn token cũ không? RS phải xử lý ra sao?
13. Nên kiểm thử những trường hợp nào để chắc chắn scope parser không chấp nhận dữ liệu sai kiểu hoặc tên gần giống?
14. API export hóa đơn có thể cần scope riêng khác scope đọc vì những rủi ro nào?

**Ghi nhớ:** **Kiểm tra scope** là bước Resource Server đối chiếu **phạm vi quyền thật sự được AS cấp cho access token** với **chính sách của thao tác API đang được gọi**. Với **opaque access token**, metadata scope thường đến từ **introspection RFC 7662 đã được xác thực**, không từ chuỗi token hay lời khai của Client. RS phải so khớp scope **chính xác**, áp dụng AND/OR rõ ràng, kiểm tra **`active`, issuer, audience, thời hạn và quyền trên tài nguyên**, đồng thời giới hạn cache và **không cấp quyền khi không có bằng chứng xác minh hợp lệ**.
