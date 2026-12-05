# RFC 7662: OAuth 2.0 Token Introspection

> **Chương:** Token introspection  
> **Bài học:** RFC 7662  
> **Bối cảnh:** OAuth 2.0 sử dụng opaque access token; Resource Server cần biết token còn hiệu lực, được cấp cho API nào và mang quyền gì.  
> **Mục tiêu:** Đọc và triển khai giao thức introspection đúng chuẩn, phân biệt trạng thái token với trạng thái HTTP, thiết kế ranh giới tin cậy và xử lý an toàn việc thu hồi, cache, lỗi mạng.

## 1. RFC 7662 giải quyết bài toán gì?

Trong OAuth 2.0, **Authorization Server (AS)** cấp access token cho client và **Resource Server (RS)** dùng token để xác minh quyền truy cập. Access token có thể là JWT mang claim được ký, hoặc là **opaque reference token** chỉ chứa một handle bí mật khó đoán. Với opaque token, RS không thể tự đọc chuỗi token để biết `scope`, `aud`, chủ thể hay thời điểm hết hạn.

[RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html) định nghĩa một cơ chế để một bên được ủy quyền, điển hình là RS, **gửi token đến AS và nhận trạng thái/metadata có thể dùng để đưa ra quyết định**.

```text
Client giữ: access_token = "random-opaque-handle"

Resource Server cần biết:
  - Token này đang hoạt động hay không?
  - Ai/cái gì được đại diện?
  - Token dành cho chính API này không?
  - Có scope để thực hiện thao tác không?
  - Đã hết hạn hay bị thu hồi chưa?

Authorization Server:
  - Xác thực và phân quyền caller của introspection.
  - Tra cứu trạng thái theo token.
  - Trả active cùng metadata được phép tiết lộ.
```

RFC 7662 chuẩn hóa **giao diện tra cứu**, không quy định AS nhất thiết lưu một bản ghi SQL cho mỗi token, cũng không bắt buộc access token phải là opaque. **JWT cũng có thể được introspect** nếu AS và RS lựa chọn cách xác minh có trạng thái. Khác biệt thường gặp là JWT có thể được kiểm chữ ký cục bộ, còn opaque reference token thường đòi hỏi introspection hoặc một cơ chế lookup tin cậy.

Một điểm nền tảng: **introspection cung cấp dữ kiện xác minh token, không ra quyết định phân quyền cuối cùng cho mọi API**. RS phải áp dụng audience, scope, kiểm tra ràng buộc sender và quyền nghiệp vụ trên tài nguyên được yêu cầu.

## 2. Các vai trò và ranh giới tin cậy

| Thành phần | Chức năng trong introspection | Bí mật và trách nhiệm |
| --- | --- | --- |
| **Client OAuth** | Nhận access token và trình token khi gọi API | Giữ token an toàn, không tự đọc opaque token hoặc tự xác nhận quyền |
| **Resource Server** | Nhận token, gọi introspection, đánh giá kết quả | Xác thực với AS bằng credential riêng; kiểm audience, scope, chính sách endpoint |
| **Authorization Server** | Cấp/thu hồi token, bảo vệ introspection endpoint | Xác thực và phân quyền bên gọi, quyết định `active`, trả metadata tối thiểu |
| **Token/Grant Store** | Cung cấp trạng thái token và quyền cấp token cho AS | Lưu expiry, revoked, grant, client, subject, audience và scope theo thiết kế |
| **Gateway/sidecar** (nếu có) | Có thể thực hiện introspection thay cho API sau nó | Không tin header danh tính do client tự gửi; bảo vệ đường truyền tới backend |

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant S as Token State Store

    C->>RS: GET /orders/123 + Bearer <opaque-token>
    RS->>AS: POST /introspect + token (RS đã được xác thực)
    AS->>S: Kiểm tra token, expiry và thu hồi
    S-->>AS: Trạng thái và metadata
    AS-->>RS: JSON active, scope, aud, exp, ...
    RS->>RS: Kiểm hiệu lực, audience và scope
    RS->>RS: Kiểm owner/tenant của đơn hàng 123
    RS-->>C: 200, 401, 403 hoặc 404 theo kết quả
```

**Hai HTTP request khác nhau** xuất hiện ở đây:

1. Client gửi access token tới RS để **dùng tài nguyên**.
2. RS gửi chính giá trị token tới AS qua kênh nội bộ đã bảo vệ để **kiểm tra token**.

Credential mà RS dùng để xác thực với introspection endpoint **khác với access token của client đang được kiểm tra**. Việc AS trả lỗi xác thực cho RS phải được xử lý khác với việc AS đánh giá access token là `active: false`.

## 3. Request introspection theo RFC 7662

RFC 7662 dùng **HTTP POST** tới introspection endpoint của AS. URL của endpoint do hệ thống cấu hình/công bố theo cơ chế tin cậy, không được lấy tùy ý từ token hoặc input của client.

Body gửi dưới dạng `application/x-www-form-urlencoded` với các tham số chính:

| Tham số | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| `token` | **Có** | Chính giá trị token mà RS cần kiểm tra |
| `token_type_hint` | Không | Gợi ý loại token để AS tra cứu hiệu quả, ví dụ `access_token` hoặc `refresh_token`; không phải bằng chứng token thuộc loại đó |

Ví dụ HTTP tối giản (mọi dữ liệu và domain đều minh họa):

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

`Authorization: Basic` ở request này chỉ minh họa một phương thức xác thực RS; AS có thể sử dụng phương thức khác theo hợp đồng và chính sách bảo mật, ví dụ mTLS. Không nhầm nó với `Authorization: Bearer <opaque-access-token>` trên request **client → RS**.

Ví dụ thực hành với `curl`, giả định biến môi trường đã được tạo và bảo vệ an toàn:

```bash
curl --request POST "https://auth.example.com/oauth/introspect" \
  --user "${INTROSPECTION_CLIENT_ID}:${INTROSPECTION_CLIENT_SECRET}" \
  --header "Accept: application/json" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=${ACCESS_TOKEN}" \
  --data-urlencode "token_type_hint=access_token"
```

Lệnh ví dụ cho phép hiểu wire format; trong sản phẩm, credential của RS nên được cấp/quản lý bởi hệ thống secret hoặc workload identity phù hợp. Tránh đưa token hoặc secret vào shell history, log, error report và tham số tiến trình có thể bị các thành phần khác đọc. Bật TLS certificate verification, đặt timeout hữu hạn và giới hạn kích thước phản hồi.

### Gợi ý token_type_hint có phải kiểm tra bảo mật?

**Không.** AS phải dựa vào token thực tế, loại token được hỗ trợ và trạng thái do mình quản lý. `token_type_hint` có thể giúp chọn kho tra cứu ưu tiên, nhưng không được cho phép một token tự biến thành access token bằng cách khai `token_type_hint=access_token`.

Một hệ thống có endpoint riêng cho các loại token vẫn cần kiểm tra loại thực tế trước khi trả metadata. Tránh dùng `token_type_hint` để bỏ qua các kiểm tra audience, expiry, thu hồi hoặc quyền truy vấn introspection.

## 4. Response thành công: `active: true` và metadata

Với một token đang hoạt động và caller được phép nhận thông tin, AS phản hồi JSON. Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read orders:list",
  "client_id": "storefront-web",
  "username": "customer42",
  "token_type": "Bearer",
  "exp": 1893495600,
  "iat": 1893492000,
  "nbf": 1893492000,
  "sub": "customer-42",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "jti": "internal-token-id-862"
}
```

`Cache-Control: no-store` là lựa chọn bảo vệ minh họa của hệ thống trên; RFC 7662 không đòi hỏi mọi hệ thống cấm cache introspection. Nếu AS/RS cho phép cache, cần triển khai chính sách riêng như trình bày phía dưới.

### Các trường chuẩn cần hiểu

| Trường | Kiểu và ý nghĩa | Điểm cần chú ý |
| --- | --- | --- |
| **`active`** | **Boolean, bắt buộc**. AS xác định token đang hoạt động hay không. | Chỉ chấp nhận boolean `true`, không ép kiểu từ chuỗi `"true"` hoặc số `1`. |
| `scope` | Chuỗi các scope phân tách bằng **dấu cách**. | Không mặc định response là mảng JSON; kiểm từng scope nguyên vẹn. |
| `client_id` | Client OAuth đã được cấp token. | Không đồng nghĩa user cuối hoặc Resource Server. |
| `username` | Định danh người dùng ở dạng người có thể đọc được. | Không dùng làm định danh bất biến hoặc khóa phân quyền nếu chưa có hợp đồng. |
| `token_type` | Loại token theo ngữ nghĩa OAuth, ví dụ `Bearer`. | RS phải xử lý theo loại token được hỗ trợ; không đoán từ cấu trúc chuỗi. |
| `exp` | Thời điểm hết hạn, số giây Unix time. | Kiểm hiện tại trước `exp`; giới hạn TTL cache bởi `exp`. |
| `iat` | Thời điểm token được cấp, số giây Unix time. | Hữu ích cho audit/chính sách; không tự thay thế `exp`. |
| `nbf` | Thời điểm token bắt đầu có hiệu lực, số giây Unix time. | Nếu được trả, kiểm không sử dụng token trước `nbf`. |
| `sub` | Subject mà token đại diện, định danh do issuer xác định. | Có thể không phải user cuối (ví dụ grant cho ứng dụng); thiết kế principal rõ ràng. |
| `aud` | Audience/service đích, có thể là chuỗi hoặc danh sách chuỗi. | RS phải xác nhận token dành cho **chính mình**. |
| `iss` | Issuer đã phát hành token. | Chỉ tin issuer trong cấu hình; không nhận issuer tự khai ở client. |
| `jti` | Định danh token theo ngữ nghĩa JWT ID khi AS cung cấp. | Không tự lấy `jti` làm bearer token hoặc quyền truy cập. |

**Chỉ `active` là trường bắt buộc theo RFC 7662**. Các trường khác trong bảng đều tùy chọn theo chuẩn; AS có thể cung cấp ít hơn, hoặc thêm trường mở rộng có namespace/hợp đồng riêng. Ví dụ, AS có thể không trả `username` cho RS vì lý do tối thiểu hóa dữ liệu.

Điều này dẫn đến yêu cầu thiết kế quan trọng: **RS và AS phải thỏa thuận hợp đồng metadata**. Nếu Orders API bắt buộc biết issuer, audience, scope, expiry để phân quyền, đừng mặc định `active: true` sẽ luôn đi cùng những trường đó chỉ vì đọc ví dụ trong RFC.

## 5. Response token bất hoạt: `active: false`

Một giá trị token có thể:

- Không tồn tại trong kho hoặc không có cách xác minh được AS công nhận.
- Đã hết hạn theo `exp`.
- Đã bị thu hồi riêng hoặc bị vô hiệu thông qua grant/session/policy.
- Chưa đến thời điểm có hiệu lực, nếu AS xác định chưa active.
- Không thuộc phạm vi mà caller introspection được phép biết.

Với trường hợp này, AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Theo RFC 7662, response cho token không hoạt động **không nên chứa thêm metadata về token**. Điều đó giúp tránh tiết lộ token có từng tồn tại, thuộc người dùng nào hoặc vì sao bị thu hồi. AS có thể cố ý trả `active: false` khi không muốn cung cấp thông tin về token cho caller.

**Cần đọc cả hai tầng status:** HTTP `200` nghĩa request introspection được xử lý hợp lệ; `"active": false` nghĩa **token không được xem là đang hoạt động**. Resource Server thường trả `401 Unauthorized` với Bearer `invalid_token` cho request API tương ứng.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

RS không nên báo công khai “token không tồn tại”, “token vừa bị quản trị viên thu hồi” hoặc “tài khoản đó bị khóa” chỉ vì thấy `active: false`. Nó cần phản hồi theo hợp đồng API và ghi lại chẩn đoán vận hành một cách an toàn.

### `active: true` có bảo đảm sử dụng ở mọi API không?

**Không.** AS có thể biết token tồn tại và vẫn active, nhưng nó được cấp riêng cho Payments API hoặc chỉ có scope đọc. RS phải tiếp tục kiểm:

- Issuer và audience đúng API của mình.
- Thời gian hiệu lực, loại token và các ràng buộc sender nếu áp dụng.
- Scope cho endpoint.
- Quyền nghiệp vụ như owner, tenant, ACL, trạng thái tài nguyên.

Không nên thay thế những bước này bằng một câu điều kiện duy nhất `if (result.active) allow()`.

## 6. Phân biệt lỗi của introspection endpoint và kết quả trạng thái token

Đây là điểm rất dễ gây lỗi production. Cần nhìn **đúng request nào** đang có HTTP status:

| Phản hồi từ AS cho lệnh introspection | Ý nghĩa | Xử lý an toàn ở RS |
| --- | --- | --- |
| `200` + `{"active": true, ...}` | AS công nhận token đang active; cần kiểm ngữ cảnh | Tiếp tục xác minh metadata và quyền nghiệp vụ |
| `200` + `{"active": false}` | Token bất hoạt hoặc không được tiết lộ trạng thái | Từ chối request client, thường `401 invalid_token` |
| `400` cho request thiếu `token` hoặc malformed | **RS gửi request introspection không hợp lệ** | Báo lỗi tích hợp, không mặc nhiên coi token client sai |
| `401`/`403` vì bên gọi introspection chưa được phép | Credential/quyền **của RS** có vấn đề | Fail closed, cảnh báo vận hành; không chụp lỗi cho token client |
| `429`, `5xx`, timeout, TLS certificate lỗi | AS, mạng hoặc chính sách tải gặp sự cố | Không suy ra token active; retry có giới hạn/circuit breaker |
| `200` nhưng không có `active`, sai kiểu JSON hoặc dữ liệu không hợp đồng | Không có phản hồi xác minh đáng tin cậy | Từ chối, điều tra hợp đồng/triển khai |

Với lỗi hạ tầng khi chưa có cache hợp lệ, RS có thể trả `503 Service Unavailable` cho client để phân biệt **không xác minh được** với **đã xác minh token không hợp lệ**. Nếu lỗi cấu hình nội bộ là nguyên nhân, mã `500` có thể phù hợp theo chính sách API. Điều không được phép là biến lỗi upstream thành `active: true` hoặc thực hiện tác vụ được bảo vệ.

**Lỗi `401` từ AS introspection khác với `401` do RS trả cho client.** Một cái nói RS chưa được AS xác thực/phân quyền; cái còn lại nói client chưa có access token hợp lệ đối với tài nguyên. Đánh đồng hai trường hợp có thể làm client refresh/đăng nhập lại vô hạn mà không sửa được credential đã hết hạn của RS.

## 7. Triển khai đúng phần Resource Server

Một luồng xử lý có thể phân thành các bước sau:

1. **Trích xuất credential** từ kênh được phép, thường `Authorization: Bearer <token>`. Không tự nhận token từ query string khi API không hỗ trợ.
2. **Kiểm request hợp lệ** và giới hạn độ dài input trước khi liên hệ AS.
3. **Kiểm cache introspection còn hiệu lực** nếu có; nếu không, gọi endpoint tin cậy bằng credential riêng của RS.
4. **Phân biệt response hợp lệ và lỗi upstream**. Chỉ dùng response đã được xác thực nguồn, parse đúng và có `active` boolean.
5. **Từ chối nếu inactive**, đồng thời kiểm issuer, audience, expiry, token type và binding theo hợp đồng.
6. **Kiểm scope** tương ứng với endpoint (ví dụ `orders:read`).
7. **Kiểm quyền nghiệp vụ** theo chủ thể, tenant và tài nguyên hiện tại.
8. **Cho xử lý request** chỉ sau khi tất cả điều kiện bắt buộc được đáp ứng.

```mermaid
flowchart TD
    A[RS nhận Bearer token] --> B{Token được truyền hợp lệ?}
    B -->|Không| C[401 hoặc 400 theo lỗi]
    B -->|Có| D[Cache hợp lệ hoặc gọi introspection]
    D --> E{Phản hồi xác minh đáng tin?}
    E -->|Không| F[Không xử lý request; 503 nếu lỗi hạ tầng]
    E -->|Có| G{active === true?}
    G -->|Không| H[401 invalid_token]
    G -->|Có| I{Issuer, aud, exp, binding hợp lệ?}
    I -->|Không| H
    I -->|Có| J{Scope đầy đủ?}
    J -->|Không| K[403 insufficient_scope]
    J -->|Có| L{Có quyền trên tài nguyên?}
    L -->|Không| M[403/404 theo chính sách]
    L -->|Có| N[Cho xử lý nghiệp vụ]
```

Đối với một hệ thống lớn, lớp middleware chung có thể đảm nhận việc gọi introspection, nhưng RS vẫn phải nắm rõ **audience** mình chấp nhận và scope cho thao tác cụ thể. Nếu gateway gửi header principal cho backend, nó cần xóa các header cùng tên do client ngoài nhập và dùng kênh nội bộ xác thực; backend không được tin header tùy ý từ Internet.

## 8. Pseudocode gọi introspection an toàn

Đoạn mã JavaScript dưới đây **minh họa cấu trúc một adapter RS → AS**; giả định `authConfig` và credential được cấu hình bằng nguồn đáng tin cậy. Trong production cần thư viện HTTP hỗ trợ timeout, TLS verification, observability và xử lý lỗi phù hợp.

```javascript
// Chạy ở Resource Server, KHÔNG chạy trong trình duyệt.
// Các giá trị secret phải được cung cấp bởi secret manager / config.
async function introspectWithTimeout(accessToken, authConfig) {
  const body = new URLSearchParams({
    token: accessToken,
    token_type_hint: "access_token"
  });

  const credentials = Buffer.from(
    authConfig.clientId + ":" + authConfig.clientSecret,
    "utf8"
  ).toString("base64");

  const response = await fetch(authConfig.introspectionEndpoint, {
    method: "POST",
    headers: {
      "Authorization": "Basic " + credentials,
      "Content-Type": "application/x-www-form-urlencoded",
      "Accept": "application/json"
    },
    body: body.toString(),
    signal: AbortSignal.timeout(1500)
  });

  if (!response.ok) {
    // HTTP 401 của endpoint là lỗi auth giữa RS và AS;
    // không phải bằng chứng rằng token người dùng inactive.
    throw new Error("introspection_http_error_" + response.status);
  }

  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.toLowerCase().includes("application/json")) {
    throw new Error("invalid_introspection_content_type");
  }

  const result = await response.json();
  if (
    result === null ||
    typeof result !== "object" ||
    Array.isArray(result) ||
    typeof result.active !== "boolean"
  ) {
    throw new Error("invalid_introspection_response");
  }

  return result;
}
```

**Lưu ý khi áp dụng:** `authConfig.introspectionEndpoint` phải đến từ cấu hình tin cậy, không lấy từ token/header request. Basic authentication minh họa không phù hợp với mọi phương thức xác thực AS; nếu dùng mTLS, private_key_jwt hay cơ chế khác, cần thay bằng adapter tương ứng. `AbortSignal.timeout` là API có trong những môi trường Node.js hiện đại; nếu môi trường không hỗ trợ thì thay bằng cơ chế timeout của HTTP client được lựa chọn.

Không log `accessToken`, body `token=...`, giá trị `Authorization` gửi AS hoặc secret. Một HTTP client thông thường có thể tự động log request body khi debug; cần bật redaction và giới hạn metadata quan sát.

### Đưa kết quả introspection vào quyết định quyền

```javascript
const ISSUER = "https://auth.example.com";
const ORDERS_AUD = "https://api.example.com/orders";

function validateReadOrderToken(info, nowUnixSeconds) {
  if (info.active !== true) {
    return { ok: false, status: 401, error: "invalid_token" };
  }

  // Hợp đồng riêng của Orders API yêu cầu các trường này.
  const audiences = Array.isArray(info.aud) ? info.aud : [info.aud];
  const contextIsValid =
    info.iss === ISSUER &&
    audiences.includes(ORDERS_AUD) &&
    Number.isSafeInteger(info.exp) &&
    info.exp > nowUnixSeconds &&
    (info.nbf == null ||
      (Number.isSafeInteger(info.nbf) && info.nbf <= nowUnixSeconds));

  if (!contextIsValid) {
    return { ok: false, status: 401, error: "invalid_token" };
  }

  if (typeof info.scope !== "string") {
    // Thiếu dữ kiện theo hợp đồng introspection của hệ thống.
    return { ok: false, status: 503, error: "invalid_introspection_contract" };
  }

  const scopes = new Set(info.scope.split(/\s+/).filter(Boolean));
  if (!scopes.has("orders:read")) {
    return { ok: false, status: 403, error: "insufficient_scope" };
  }

  return { ok: true, subject: info.sub ?? null, clientId: info.client_id };
}
```

Đoạn mã trả `ok: true` khi **chỉ vừa qua kiểm tra token và scope**. Handler vẫn phải kiểm owner/tenant/ACL và điều kiện nghiệp vụ trước khi trả dữ liệu. Với `client_credentials`, `sub` có thể không đại diện cho người dùng cuối; không mặc định `sub` là owner của tài nguyên.

Nếu dùng mTLS/DPoP-bound access token, RS còn phải kiểm dữ liệu ràng buộc và bằng chứng possession tại request; các pseudocode trên chưa thể hiện bước đó.

## 9. Introspection cho opaque token và JWT khác nhau thế nào?

| Câu hỏi | Opaque reference access token | JWT access token có chữ ký |
| --- | --- | --- |
| RS có đọc quyền từ chuỗi token không? | Thường không: handle không chứa claim đọc trực tiếp | Có thể đọc claim nhưng vẫn phải xác minh chữ ký và ngữ cảnh |
| AS có thể biết trạng thái thu hồi trước hạn không? | Thường có nếu quản lý lookup/grant | Có thể có nếu duy trì trạng thái thu hồi hoặc denylist |
| Có dùng RFC 7662 được không? | Có, rất phổ biến | Có, RFC 7662 không giới hạn theo định dạng |
| Có thể kiểm token hoàn toàn cục bộ không? | Thường không nếu RS chỉ nhận handle và không sở hữu trạng thái | Có thể, nếu RS có khóa tin cậy và chính sách không yêu cầu trạng thái động |
| AS outage ảnh hưởng ra sao? | RS chưa có cache hợp lệ có thể không xác minh được | RS có thể tiếp tục kiểm chữ ký cục bộ nếu đã có khóa |
| Thu hồi nhìn thấy khi nào? | Khi introspection/cache nhận trạng thái mới | Nếu chỉ kiểm chữ ký thì thường đến expiry; nếu introspect/denylist thì theo cơ chế trạng thái |

Việc lựa chọn RFC 7662 là **quyết định xác minh có tra cứu**, không làm một JWT “biến thành opaque”. JWT access token vẫn có thể dùng introspection để phản ánh trạng thái thu hồi, nhưng hiệu suất và khả năng chịu lỗi khi ấy phụ thuộc AS giống các mô hình xác minh có trạng thái khác.

## 10. Introspection và kiểm soát quyền dữ liệu

Trường `active` mô tả token đang hoạt động theo AS; những metadata khác đưa ra ngữ cảnh. Các giá trị `scope` và `aud` giải quyết các câu hỏi khác nhau:

- **Audience:** token được cấp cho Resource Server nào?
- **Scope:** những loại hành động nào đã được cấp?
- **Quyền nghiệp vụ:** chủ thể có quyền đối với **đối tượng cụ thể** ngay tại request này không?

Giả sử AS trả:

```json
{
  "active": true,
  "scope": "orders:read",
  "sub": "customer-42",
  "client_id": "storefront-web",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893495600
}
```

Khi đó:

| Request | Quyết định |
| --- | --- |
| `GET /orders/123`, đơn thuộc `customer-42` | Có thể cho phép sau khi đủ các kiểm tra |
| `POST /orders` yêu cầu `orders:write` | Từ chối `403 insufficient_scope` |
| `GET /payments/123` tại Payments API | Từ chối vì sai audience |
| `GET /orders/999`, đơn thuộc `customer-99` | Từ chối theo owner/tenant; có thể `403` hoặc `404` |
| Token `active: false` dù request từng thành công | Từ chối `401 invalid_token` |

**Không chỉ xác minh `sub`**. RS cần xác định rõ loại principal và kiểm dữ liệu theo hợp đồng AS. Nếu chủ thể là service account từ `client_credentials`, quyền có thể dựa vào client/grant thay vì một user cuối. Nếu metadata `username` chỉ phục vụ hiển thị, không nên dùng làm khóa phân quyền ổn định.

## 11. Cache introspection: tối ưu đổi lấy độ mới

RFC 7662 cho phép các RS áp dụng cache theo chính sách hệ thống, nhưng caching tạo một **cửa sổ có thể dùng trạng thái cũ**. Điều này đặc biệt quan trọng với opaque reference token vì AS có thể thu hồi token trước khi hết hạn.

```text
10:00:00  RS introspect token A -> active=true; cache 20 giây.
10:00:05  AS thu hồi A.
10:00:07  RS dùng cache active=true -> có thể vẫn chấp nhận A.
10:00:20  Cache hết hạn, RS introspect mới -> active=false.
```

Nếu sản phẩm cần thu hồi trong tối đa 5 giây, cache TTL 20 giây **không có invalidation đáng tin cậy** không đáp ứng yêu cầu. Cần định nghĩa rõ thời điểm bắt đầu tính SLA (ví dụ khi AS xác nhận đã ghi lệnh thu hồi), độ trễ cache, replica và sự kiện invalidation.

### Công thức TTL minh họa

Khi AS trả `exp` dạng giây Unix:

```text
remaining_lifetime = exp - now - safety_margin
ttl = max(0, min(configured_max_ttl, remaining_lifetime))
```

TTL **không được làm token vượt hạn `exp`**. RS vẫn phải kiểm `exp` trên mỗi request, kể cả khi cache hit. Nếu hợp đồng yêu cầu `exp` nhưng AS không gửi, RS không nên tự đoán thời hạn.

Các nguyên tắc cache thực tế:

1. Cache dữ liệu introspection **đã được xác minh**, không cache HTTP lỗi mạng/`5xx` thành `active: true`.
2. Dùng khóa cache không tiết lộ bearer token thô, ví dụ HMAC của token. Phân biệt issuer, RS hoặc ngữ cảnh introspection nếu metadata/ quyền truy vấn khác nhau.
3. Nếu cache `active: false`, lựa chọn TTL ngắn và xem xét khả năng lạm dụng/chi phí; đây là quyết định thiết kế riêng.
4. Bảo vệ cache vì metadata có thể chứa subject, username, scope và client ID.
5. Khi AS hỗ trợ thông báo thu hồi, cache invalidation giúp giảm độ trễ; vẫn cần TTL hữu hạn phòng khi sự kiện bị chậm/mất.
6. Tránh **cache quyết định phân quyền tài nguyên** chung với cache token; owner/tenant/ACL có thể đổi độc lập.

Khi AS gặp sự cố, việc dùng cache **còn hợp lệ** chỉ hợp lý nếu chính sách của endpoint cho phép. Không tự kéo dài cache quá TTL chỉ để giữ API hoạt động.

## 12. Thu hồi và tính nhất quán giữa AS với RS

Reference token có lợi thế là AS có thể cập nhật trạng thái thu hồi mà không sửa chuỗi token client giữ. Nhưng một lệnh thu hồi sẽ đi qua nhiều lớp:

```mermaid
flowchart LR
    R[Thu hồi token/grant] --> S[Kho trạng thái AS]
    S --> A[AS replica và cache nội bộ]
    A --> I[Introspection response]
    I --> C[Cache tại RS hoặc Gateway]
    C --> D[Quyết định truy cập]
```

Mỗi lớp có thể gây chậm nếu dữ liệu bị cache hoặc replica chưa đồng bộ. Vì thế:

- **Cập nhật ở AS** không đồng nghĩa **tất cả request tiếp theo ở mọi RS đã bị từ chối**.
- RS có thể introspect ngay mỗi request cho thao tác nhạy cảm, hoặc dùng TTL ngắn và invalidation phù hợp mức rủi ro.
- Kể cả introspection mới, AS vẫn cần truy vấn đủ mới đối với trạng thái token/grant.
- Khi token đã revoked/expired, AS trả `active: false`; RS không nên chấp nhận token do lỗi parse, cache hoặc mã ứng dụng.

[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html) định nghĩa cơ chế **revocation**; RFC 7662 định nghĩa cơ chế **hỏi trạng thái**. Hai chuẩn bổ sung nhau, nhưng không có nghĩa mọi AS tự động thu hồi ngay tất cả token liên quan đến refresh token/grant theo cùng một cách. Phạm vi thu hồi phải được thiết kế và kiểm thử theo AS thực tế.

## 13. Bảo mật introspection endpoint

Endpoint introspection đặc biệt nhạy cảm vì một token gửi vào có thể trả về subject, client, scope và thông tin quyền truy cập. Những kiểm soát cần có:

| Rủi ro | Cách bảo vệ |
| --- | --- |
| **Dò token (token scanning)** | AS yêu cầu quyền truy cập introspection, xác thực/phân quyền RS; rate limit và giám sát; trả `active: false` khi không được xem token |
| **Lộ token trên đường truyền** | TLS với kiểm tra chứng chỉ; tránh URL query và log request body chứa token |
| **Dùng introspection làm oracle về user/token** | Chỉ trả metadata tối thiểu cho caller được phép; không tiết lộ lý do `active: false` |
| **Credential introspection bị đánh cắp** | Secret manager/mTLS/credential riêng cho RS; luân chuyển và quyền tối thiểu |
| **SSRF hoặc endpoint giả** | RS lấy URL introspection từ cấu hình tin cậy; không theo URL do client/token cung cấp |
| **Replay của bearer token đánh cắp** | Giảm TTL/scope/audience; sender-constrained token (mTLS/DPoP) nếu phù hợp |
| **Cache dùng nhầm ngữ cảnh** | Khóa cache theo issuer/RS/token và thời hạn; kiểm metadata tại RS |
| **AS bị quá tải do introspection hàng loạt** | Cache hợp lệ, backpressure, rate limit, pooling, timeout, capacity planning |
| **Lộ thông tin cá nhân qua metrics/log** | Chỉ log mã lỗi, request ID và định danh an toàn; không log raw token/response đầy đủ |

**Phân quyền bên hỏi là khác phân quyền API.** AS quyết định một RS có được *xem thông tin token* hay không; RS quyết định principal đó có được *thực hiện hành động với tài nguyên* hay không.

Nếu introspection được triển khai qua API Gateway, lớp gateway phải loại bỏ các header nhận dạng do client có thể tự gửi như `X-User-Id` và chỉ chuyển thông tin đã được xác minh qua đường nội bộ đáng tin cậy.

## 14. Khả năng chịu lỗi: fail closed nhưng phân biệt nguyên nhân

Introspection là dependency runtime nếu RS phải hỏi AS để xác minh token. Vì vậy cần thiết kế cả đường thành công và đường lỗi.

Một RS production nên có:

- Timeout hữu hạn, giới hạn connection, backoff/retry có ngân sách và jitter khi lỗi tạm thời.
- Circuit breaker để tránh hàng loạt RS đồng thời làm AS đang lỗi càng quá tải.
- AS/token store có dự phòng, quan sát thời gian replication và sự nhất quán trạng thái thu hồi.
- Cache introspection hợp lệ nếu SLA và chính sách rủi ro cho phép.
- Trạng thái **fail closed** khi không có kết quả xác minh tin cậy, cùng mã lỗi phù hợp để client không retry vô hạn bằng token giả định sai.

Ví dụ bảng lỗi:

| Vấn đề | Điều RS thực sự biết | Hành động phù hợp |
| --- | --- | --- |
| `active: false` | Token không active theo phản hồi AS | `401 invalid_token` |
| `active: true`, sai audience | Token không được sử dụng tại RS hiện tại | `401 invalid_token` |
| `active: true`, thiếu scope | Token hợp lệ nhưng thiếu quyền | `403 insufficient_scope` |
| Timeout introspection | Chưa biết trạng thái token | Từ chối, thường `503`, trừ trường hợp cache hợp lệ theo policy |
| AS trả `401` cho caller introspection | RS chưa xác thực/được phép tại AS | Lỗi tích hợp; không biến thành `invalid_token` của client |
| AS trả JSON không có `active` | Phản hồi không tuân thủ hợp đồng | Từ chối và báo lỗi tích hợp |
| ACL/tenant store lỗi | Chưa đủ bằng chứng về quyền nghiệp vụ | Từ chối; không cho xử lý tài nguyên |

Một hệ thống muốn chịu lỗi tốt cũng cần kiểm thử khi mạng chập chờn, AS trả chậm, response bị cắt, token store mất replica và khi token bị thu hồi ngay trước/đang trong một request.

## 15. Tình huống tích hợp thực tế: Orders API

Giả sử:

```text
Authorization Server: https://auth.example.com
Orders API audience: https://api.example.com/orders
Payments API audience: https://api.example.com/payments
Client: storefront-web
Orders GET scope: orders:read
Orders POST scope: orders:write
```

AS cấp một opaque token và lưu metadata nội bộ:

```json
{
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893495600,
  "revoked": false
}
```

Khi Orders API introspect, AS có thể trả:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893495600
}
```

Các request có kết quả khác nhau:

| Request | Kết quả theo thiết kế ví dụ | Giải thích |
| --- | --- | --- |
| `GET /orders/123`, đơn thuộc customer-42 | Có thể `200` nếu mọi điều kiện đúng | Active, đúng audience, scope và owner |
| `GET /orders/999`, đơn thuộc customer-99 | `403` hoặc `404` theo policy | Token hợp lệ nhưng sai quyền đối tượng |
| `POST /orders` cần `orders:write` | `403 insufficient_scope` | Scope chỉ cấp `orders:read` |
| Cùng token gọi Payments API | `401 invalid_token` | Audience không chứa Payments API |
| AS đã thu hồi token | `401 invalid_token` sau khi RS nhìn thấy trạng thái mới | Introspection trả `active: false`; cache có thể gây độ trễ |
| AS timeout và RS không có cache hợp lệ | Thường `503` | Không đủ bằng chứng xác minh |

Trong tình huống này, một token có `active: true` **không được** suy ra là có mọi quyền trên Orders API. Nếu cần giới hạn tenant, số tiền hoặc role, RS còn phải tra dữ liệu nghiệp vụ hiện tại.

## 16. Kịch bản kiểm thử bắt buộc khi tích hợp RFC 7662

| Kiểm thử | Kết quả cần xác minh |
| --- | --- |
| RS gọi introspection đúng credential, token active | AS trả `200` JSON với `active: true` và metadata theo hợp đồng |
| Token không tồn tại/đã thu hồi/đã hết hạn | AS trả `active: false` mà không lộ metadata |
| Bên hỏi không được phép xem token | AS không tiết lộ trạng thái/metadata nhạy cảm |
| RS dùng credential introspection sai | AS trả lỗi truy cập endpoint; RS không quy kết token client sai |
| Thiếu tham số `token` | AS xử lý lỗi request theo giao thức, không cấp quyền dựa vào input thiếu |
| `token_type_hint` sai loại | Không được làm AS cho phép token sai hoặc bỏ qua xác minh |
| JSON thiếu `active` hoặc `active` sai kiểu | RS từ chối kết quả không hợp lệ |
| `active: true` nhưng `aud` không chứa RS | RS từ chối request API |
| Scope thiếu hoặc không phù hợp | RS từ chối với mã phân quyền phù hợp |
| Token hết hạn khi metadata còn cache | RS không cho phép dù cache hit |
| Thu hồi ngay sau lần introspection thành công | Đo cửa sổ trạng thái cũ theo TTL và invalidation |
| AS timeout, `429` hoặc `5xx` | RS fail closed, retry có giới hạn và không tạo permission ảo |
| RS lỗi ACL/tenant/owner | Không cho phép thao tác nghiệp vụ chưa xác minh |
| Header `Authorization` hoặc body bị log | Hệ thống redaction bảo đảm token/secret không lọt log |
| Gateway nhận header `X-User-Id` giả từ client | Backend chỉ tin metadata đã xác minh từ kênh nội bộ an toàn |
| Token mTLS/DPoP thiếu proof hợp lệ | RS từ chối dù response introspection `active: true` |

Kiểm thử phải chạy ở mức tích hợp giữa RS–AS (hoặc mock có hợp đồng chính xác), vì nhiều lỗi chỉ xuất hiện tại ranh giới HTTP: kiểu dữ liệu JSON, timeout, sai credential RS, metadata thiếu và caching.

## 17. Những hiểu nhầm thường gặp

- **“RFC 7662 chỉ dành cho opaque token.”** Sai. RFC áp dụng cho token cần introspect; JWT cũng có thể được tra cứu trạng thái.
- **“HTTP 200 từ AS nghĩa token hợp lệ.”** Sai. Phải kiểm `active` boolean.
- **“`active: true` là được phép gọi mọi API.”** Sai. RS phải kiểm audience, scope, expiry và quyền nghiệp vụ.
- **“RFC bắt buộc mọi response có `sub`, `aud`, `scope`, `exp`.”** Sai. Các trường đó là tùy chọn theo chuẩn; RS cần hợp đồng với AS.
- **“RS có thể introspect mà không cần xác thực.”** Không nên và trái yêu cầu bảo vệ endpoint; AS phải kiểm soát bên được truy vấn để chống dò token.
- **“Gửi `token_type_hint=access_token` chứng minh token là access token.”** Sai. Chỉ là gợi ý, AS quyết định loại thực.
- **“Introspection trả `401` tức là access token của user sai.”** Sai. Nó có thể cho thấy credential introspection của RS sai.
- **“Opaque token thu hồi tức thì dù cache 5 phút.”** Sai. Cache/replica làm trạng thái bị cũ.
- **“Lỗi AS thì cứ tạm cho truy cập.”** Sai. Nếu không thể xác minh và không có cache hợp lệ theo policy, phải fail closed.

## 18. Checklist triển khai

### Authorization Server

- [ ] Có introspection endpoint POST theo RFC 7662, xử lý form `token` và `token_type_hint`.
- [ ] Xác thực/phân quyền caller, giới hạn metadata lộ ra và rate limit chống quét token.
- [ ] Tính `active` từ trạng thái token/grant, thời hạn và chính sách phù hợp.
- [ ] Trả `active: false` cho token bất hoạt mà không tiết lộ lý do hoặc metadata.
- [ ] Công bố/hợp đồng các trường tùy chọn cần RS sử dụng như `scope`, `aud`, `iss`, `exp`.
- [ ] Bảo vệ TLS, token state store, secret của caller và log.
- [ ] Đo thời gian thu hồi có hiệu lực, đồng bộ replica và kiểm thử outage.

### Resource Server

- [ ] Dùng endpoint introspection từ cấu hình tin cậy, không lấy URL từ client.
- [ ] Gửi POST form-encoded qua HTTPS, xác thực bằng credential riêng và đặt timeout.
- [ ] Phân biệt HTTP lỗi endpoint với `200 active:false`.
- [ ] Kiểm boolean `active`, issuer, audience, expiry, scope và binding theo hợp đồng.
- [ ] Tiếp tục kiểm quyền theo tài nguyên, tenant và owner; không dừng ở scope.
- [ ] Cache theo TTL hữu hạn không vượt `exp`, bảo vệ metadata và đo độ trễ thu hồi.
- [ ] Fail closed khi thiếu bằng chứng; chỉ dùng cache còn hạn nếu policy cho phép.
- [ ] Trả `401`/`403`/`503` phù hợp và không log raw token.

## 19. Câu hỏi tự kiểm tra

**1. AS trả `HTTP 200` với `{"active": false}`. RS được hiểu rằng token hợp lệ không?**

Không. HTTP 200 chỉ xác nhận introspection request được xử lý; trường `active: false` nghĩa token không được xem là đang hoạt động.

**2. Nếu response `active: true` không có `aud`, Orders API có nên tự coi token dành cho mình không?**

Không. `aud` tùy chọn theo RFC 7662, nhưng nếu chính sách của Orders API bắt buộc audience, thiếu trường này là thiếu bằng chứng hoặc vi phạm hợp đồng. RS phải từ chối.

**3. `token_type_hint` có thể thay thế kiểm tra trạng thái và loại token thực tế ở AS không?**

Không. Nó chỉ giúp tối ưu tra cứu; AS phải xác minh token theo nguồn trạng thái tin cậy.

**4. RS gửi credential introspection sai nên AS trả HTTP 401. RS có nên báo client “token của bạn bị thu hồi” không?**

Không. Đây là lỗi giữa RS và AS. RS cần fail closed, báo lỗi vận hành và không xác nhận sai rằng access token của client không hợp lệ.

**5. Token có `active: true`, đúng audience và scope, nhưng đơn hàng thuộc tenant khác. Tầng nào chặn?**

Resource Server, tại bước phân quyền đối tượng/tenant. Metadata token không thay thế kiểm quyền nghiệp vụ.

**6. Token bị thu hồi trong lúc RS cache `active: true`. Điều gì quyết định khi nào RS từ chối token?**

TTL, thời điểm cache được tạo, sự kiện invalidation, độ trễ đồng bộ và hợp đồng thu hồi. Introspection tại AS không tự xóa mọi bản cache ở RS.

**7. Vì sao AS phải bảo vệ endpoint introspection bằng xác thực/phân quyền?**

Để ngăn bên không có quyền dò token và đọc metadata nhạy cảm về subject, client hoặc quyền được cấp.

**8. Cùng một RFC 7662 có thể dùng cho JWT không?**

Có. RFC 7662 quy định giao thức hỏi trạng thái token; nó không hạn chế token phải là chuỗi opaque.

## 20. Tài liệu tham khảo và hướng đọc

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): **nguồn chính**. Đọc phần 2.1 (introspection request), 2.2 (response), 2.3 (error), phần 4 (privacy), phần 5 (security) và phần liên quan đến caching.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): các vai trò client, AS, RS, scope, grant và token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): client trình access token, Bearer challenge, `invalid_token` và `insufficient_scope`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): cơ chế thu hồi và mối liên hệ với trạng thái introspection.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): ràng buộc access token với resource/audience dự kiến.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) và [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): token ràng buộc người trình và các bước kiểm tra bổ sung.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): trường hợp access token là JWT và RS có thể xác minh claim theo profile.

> **Ghi nhớ:** RFC 7662 trả lời câu hỏi **“token hiện có đang hoạt động, và AS được phép chia sẻ metadata gì cho bên kiểm tra?”**. Nó không trả lời thay câu hỏi **“request này có quyền thao tác trên tài nguyên cụ thể hay không?”**. Thiết kế đúng cần cả introspection đáng tin cậy, kiểm audience/scope/expiry tại RS, xử lý `active: false` khác lỗi HTTP, cùng chính sách cache, thu hồi và fail closed rõ ràng.
