# Kiểm tra issuer và audience khi xác minh opaque access token

## 1. Vì sao token còn hiệu lực vẫn có thể bị từ chối?

Giả sử một hệ thống có hai API: `orders-api` và `billing-api`. **Authorization Server (AS)** cấp opaque access token cho ứng dụng dashboard để đọc đơn hàng. Token còn hạn, chưa bị thu hồi và có scope `orders.read`. Nếu Client đưa chính token đó đến `billing-api`, API hóa đơn có được chấp nhận không?

**Không, trừ khi token thực sự được phát hành và cho phép sử dụng tại billing-api theo hợp đồng bảo mật.** Việc token còn hoạt động không có nghĩa nó được sử dụng ở mọi dịch vụ. Đó là lý do **kiểm tra issuer (`iss`) và audience (`aud`)** nằm ở trung tâm của **token validation**:

- **Issuer:** Bên phát hành token có phải **Authorization Server mà Resource Server (RS) tin cậy** hay không?
- **Audience:** Token có thực sự được cấp **cho chính RS đang nhận request** hay không?

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, RS thường nhận **opaque access token**: một chuỗi không tự công bố chữ ký, `iss`, `aud`, scope hoặc hạn dùng theo cách RS có thể xác minh bằng cách đọc chuỗi. RS cần một **cơ chế xác minh tin cậy**, điển hình là **OAuth 2.0 Token Introspection (RFC 7662)**, để biết token còn hoạt động và lấy metadata cần thiết. Từ đó RS kiểm tra **issuer, audience, scope, thời hạn, trạng thái thu hồi và quyền trên dữ liệu**.

**Nguyên tắc:** `active: true` là thông tin về trạng thái token theo AS. Nó **không thay thế** điều kiện token phải đến từ đúng nguồn tin cậy và được cấp cho đúng API.

## 2. Định nghĩa chính xác issuer và audience

| Trường | Câu hỏi bảo mật | Ví dụ minh họa | Ai chịu trách nhiệm? |
| --- | --- | --- | --- |
| `iss` (*issuer*) | Ai phát hành token? | `https://auth.example.test` | AS định danh mình; RS xác minh nguồn tin cậy |
| `aud` (*audience*) | Token hướng đến API hoặc tập bên nhận nào? | `https://orders-api.example.test` | AS ràng buộc khi cấp; RS kiểm tra lúc nhận |
| `active` | AS có coi token đang hoạt động trong ngữ cảnh introspection không? | `true` | AS đánh giá; RS chỉ tin kết quả từ endpoint tin cậy |
| `scope` | Token cho phép những nhóm thao tác nào? | `orders.read` | AS cấp quyền; RS kiểm tra theo route |
| `sub` | Chủ thể token liên quan đến, nếu có? | `user-123` | AS cung cấp metadata; RS ánh xạ đúng ngữ cảnh |
| `client_id` | OAuth Client nào được cấp token? | `orders-dashboard` | AS liên kết; RS áp dụng chính sách khi cần |

Hai trường `iss` và `aud` không thể thay thế nhau. **Cùng issuer** có thể phát hành token cho hàng chục API. **Cùng audience** có thể xuất hiện trong hệ thống nhiều issuer, nhưng RS phải có chính sách rõ ràng issuer nào được chấp nhận.

Ví dụ về ba kết quả:

| Issuer | Audience | Trạng thái | Quyết định ở `orders-api` |
| --- | --- | --- | --- |
| AS tin cậy | `orders-api` | `active:true` | *Có thể* đi tiếp tới kiểm tra scope, thời hạn và quyền |
| AS tin cậy | `billing-api` | `active:true` | **Từ chối**: sai audience |
| AS không nằm trong tập tin cậy | `orders-api` | Dù nơi đó tự báo active | **Từ chối**: nguồn phát hành không được tin cậy |

Không chọn mức độ tin cậy dựa trên tên miền “trông quen” hay chuỗi token có tiền tố `otk_`. Issuer và audience phải đến từ **cấu hình tin cậy và hợp đồng đã xác minh**, không do Client tự quyết định trong mỗi request.

## 3. Mô hình đe dọa: issuer confusion và audience confusion

### 3.1. Audience confusion — dùng token hợp lệ ở sai API

Một access token được phát cho `billing-api` nhưng bị gửi đến `orders-api`. Nếu orders-api chỉ kiểm tra token “đang active” và có một scope chung tên `read`, nó có thể nhận nhầm token như một quyền đọc dữ liệu đơn hàng.

Hậu quả là **token substitution / cross-resource access**: một credential dành cho resource ít nhạy cảm bị sử dụng tại resource có quyền truy cập khác.

### 3.2. Issuer confusion — tin nhầm nguồn phát hành

Giả sử `orders-api` chỉ chấp nhận token của `https://auth.company.example`. Kẻ tấn công dựng một AS khác phát token tự mang `aud=orders-api` và `scope=orders.read`. Nếu RS cho phép Client chỉ định introspection URL, hoặc tin mọi endpoint nào trả `active:true`, kẻ tấn công có thể khiến RS coi token giả là hợp lệ.

**Không thể giải quyết bằng cách kiểm tra `aud` đơn lẻ.** Chỉ metadata do AS đã được tin cậy xác minh mới được dùng. Nếu AS không thuộc trust policy, toàn bộ thông tin `active`/`aud`/`scope` do nó trả đều không phải bằng chứng được chấp nhận.

### 3.3. Confused deputy

API đôi khi có quyền truy cập database hoặc dịch vụ phía sau mạnh hơn Client. Khi API nhận token sai audience rồi thực hiện hành động thay cho người gọi, nó trở thành **bên được ủy quyền nhầm mục đích**. Kiểm tra audience giúp bảo vệ ranh giới giữa các resource có mức tin cậy khác nhau.

## 4. Với opaque token, issuer được xác minh bằng cách nào?

Với **JWT có chữ ký**, RS thường có thể đọc `iss` rồi xác minh chữ ký qua khóa thuộc issuer **đã được cấu hình tin cậy**. Với **opaque access token**, RS không được tự parse chuỗi để suy ra issuer hoặc audience.

Một mô hình thông dụng:

1. RS được cấu hình tin cậy với issuer `https://auth.example.test` và introspection endpoint tương ứng.
2. Client gửi opaque token đến RS qua `Authorization: Bearer ...`.
3. RS gọi introspection endpoint của AS **đã cấu hình**, xác thực chính RS và dùng HTTPS/TLS.
4. AS kiểm tra token, grant, thời hạn, thu hồi và chính sách; trả `active` cùng metadata được phép công bố.
5. RS kiểm tra trạng thái và thông tin issuer/audience theo **hợp đồng RS–AS** rồi mới xét scope và quyền nghiệp vụ.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant O as orders-api (RS)
    participant A as AS tin cậy
    C->>O: GET /orders/42 + Bearer opaque token
    O->>A: POST /introspect + credential của RS
    A->>A: Xác minh token, thời hạn, revoke và chính sách
    A-->>O: active + metadata được phép trả
    O->>O: Xác minh nguồn AS, issuer, audience
    alt Nguồn/issuer/audience phù hợp
        O->>O: Kiểm tra exp, scope và quyền với đơn hàng 42
        O-->>C: 200 nếu đáp ứng mọi điều kiện
    else Không đủ bằng chứng
        O-->>C: Từ chối token
    end
```

**Không gửi cùng bearer token thử lần lượt đến mọi AS trên Internet** để hỏi “ai nhận token này?”. Việc đó có thể làm rò credential và mở rộng bề mặt tấn công. Nếu hệ thống chấp nhận nhiều issuer, phải có **cơ chế chọn issuer đã được thiết kế trước**, không dựa vào URL tùy ý từ Client hoặc chuỗi chưa xác minh.

## 5. Trường `iss` trong introspection response: tùy chọn theo chuẩn, có thể bắt buộc theo hợp đồng

Theo **RFC 7662**, phản hồi introspection thành công là JSON object có trường **`active` kiểu boolean**. Các trường **`iss`** và **`aud`** đều là **tùy chọn theo chuẩn**, dù chúng thường rất hữu ích cho RS.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "client_id": "orders-dashboard",
  "sub": "user-123",
  "exp": 1893456000
}
```

**`iss` trong phản hồi không tự xác thực chính nó.** Nó chỉ có giá trị nếu phản hồi đến qua kênh đáng tin, có xác thực đúng phía RS/AS theo kiến trúc. Khi AS phát hành token nhưng metadata được lấy từ nguồn không được tin cậy, so sánh chuỗi `iss` là vô nghĩa.

Hai cách triển khai hợp lệ về mặt ý tưởng:

- **Hợp đồng bắt buộc có `iss`:** RS chỉ chấp nhận khi `iss` là chuỗi chính xác và trùng issuer đã cấu hình. Thiếu hoặc sai `iss` → không cấp quyền.
- **Hợp đồng AS cố định không trả `iss`:** RS được phép dựa vào **định danh AS suy ra từ endpoint introspection đã xác thực và cấu hình tin cậy**, **chỉ khi** hợp đồng của AS bảo đảm mọi token được báo `active:true` thuộc issuer đó. Phải kiểm tra thêm audience hoặc bằng chứng tương đương.

Không tự lựa chọn cách thứ hai chỉ vì phía AS quên trả `iss`. **Chứng cứ issuer phải được thiết kế và tài liệu hóa trước**; thiếu trường bắt buộc không được ngầm biến thành “issuer nào cũng được”.

## 6. Kiểm tra audience theo hợp đồng của Resource Server

Trong một phản hồi introspection, `aud` có thể được cung cấp dưới dạng **chuỗi** hoặc **danh sách chuỗi** theo hợp đồng và các kiểu dữ liệu chuẩn áp dụng. RS phải định nghĩa rõ các dạng được hỗ trợ.

```json
{
  "active": true,
  "aud": "https://orders-api.example.test"
}
```

```json
{
  "active": true,
  "aud": [
    "https://orders-api.example.test",
    "https://reports-api.example.test"
  ]
}
```

**Quy tắc đúng:** xác minh audience thực sự **chứa định danh resource mà RS được cấu hình đại diện**, theo phép so khớp chính xác trong hợp đồng. Không coi một chuỗi chỉ “có chứa tên” là khớp audience.

```text
expectedAudience = "https://orders-api.example.test"

matchesAudience(aud):
    if aud is an allowed string:
        return aud == expectedAudience
    if aud is an allowed array of strings:
        return expectedAudience is an exact element of aud
    return false
```

Ví dụ sai:

```text
SAI: audience.includes("orders-api")
SAI: audience.startsWith("https://orders-api.example.test")
SAI: audience thiếu → cho phép mọi API
SAI: active == true → khỏi kiểm tra audience
```

Giá trị `https://orders-api.example.test.evil.invalid` có tiền tố tương tự nhưng **không phải** định danh resource được tin cậy. Không tự ý chuẩn hóa URL bằng cách loại path, port hoặc phân biệt chữ hoa/thường nếu hợp đồng resource identifier không định nghĩa cách đó.

**Nếu hợp đồng yêu cầu `aud` mà introspection response không có `aud`, RS phải từ chối.** Nếu AS dùng phương thức khác để bảo đảm token được ràng buộc duy nhất với RS, cơ chế đó phải được kiểm chứng và viết rõ trong hợp đồng; không suy ra từ chuỗi opaque token.

## 7. `resource` trong RFC 8707 có vai trò gì?

**RFC 8707 — Resource Indicators for OAuth 2.0** định nghĩa tham số `resource` để Client có thể chỉ định resource dự kiến khi đề nghị cấp quyền hoặc xin token, trong những trường hợp AS hỗ trợ. AS dùng thông tin đó cùng grant và chính sách để phát hành access token đúng đối tượng nhận.

Ví dụ token request:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Forders-api.example.test
```

Ở đây `resource=https://orders-api.example.test` là **yêu cầu của Client**, không phải bằng chứng chắc chắn AS sẽ cấp token cho resource đó. AS phải kiểm tra resource có được phép, grant có hỗ trợ, scope có hợp lệ và các ràng buộc khác. AS có thể gắn audience tương ứng vào trạng thái token.

**Không nhầm `resource` của RFC 8707 với tham số chuẩn của introspection (RFC 7662).** Request introspection tiêu chuẩn gồm `token` và `token_type_hint` tùy chọn; RFC 7662 **không quy định `resource` là tham số introspection bắt buộc**. Một nhà cung cấp AS có thể bổ sung extension, nhưng phải ghi rõ giao thức, xác thực, phân quyền và cách RS dùng extension đó.

### Tại sao nên phát token theo resource hẹp?

Phát một token có thể dùng đồng thời tại orders, billing và admin giúp Client đỡ quản lý nhiều token nhưng **mở rộng tác động khi token bị rò rỉ**. Hạn chế token theo resource và scope tối thiểu giúp giảm phạm vi lạm dụng. Không phải mọi hệ thống bắt buộc mỗi API một token; lựa chọn phải dựa trên chính sách và threat model.

## 8. Cùng một issuer, nhiều Resource Server

Một AS có thể phát token cho `orders-api`, `billing-api`, `profile-api`. Cả ba RS đều có thể được cấu hình tin cậy cùng issuer.

```mermaid
flowchart TD
    A[AS tin cậy: auth.example.test] -->|Token O: aud orders-api| O[orders-api]
    A -->|Token B: aud billing-api| B[billing-api]
    A -->|Token P: aud profile-api| P[profile-api]
    X[Client có token O] -->|Gọi orders-api| O
    X -->|Thử dùng token O| B
    B --> C{Audience chứa billing-api?}
    C -- Không --> D[Từ chối token]
    C -- Có --> E[Tiếp tục kiểm tra scope và quyền]
```

Với **token O**, `orders-api` có thể tiếp tục nếu `active:true`, đúng audience, scope và quyền. `billing-api` phải từ chối nếu audience token chỉ chứa orders-api, **kể cả nếu cùng issuer hoặc cùng người dùng**.

Không dùng `sub` hoặc `client_id` để suy ra một token hợp lệ cho mọi RS; một Client hoặc người dùng có thể được cấp nhiều token với các audience/scope khác nhau.

## 9. Nhiều issuer và môi trường nhiều tenant

Trong một tổ chức lớn, các RS có thể tích hợp nhiều AS: AS nội bộ cho nhân viên, AS đối tác hoặc AS chuyên biệt cho tenant. Đây là trường hợp dễ mắc lỗi **issuer confusion**.

| Tình huống | Rủi ro | Quy tắc thiết kế |
| --- | --- | --- |
| Hai AS cùng phát token cho orders-api | Chấp nhận issuer không được chính sách cho phép | Duy trì allowlist issuer và chính sách trust cụ thể |
| Hai issuer cùng có `sub=user-123` | Trộn danh tính khác người/tenant | Ánh xạ subject theo issuer và tenant được xác minh khi cần |
| Client gửi `issuer` tùy ý trong header | RS gọi introspection endpoint giả | Không tạo URL động từ input không tin cậy |
| Nhiều tenant dùng cùng AS | Metadata hoặc cache bị dùng chéo tenant | Có tenant context tin cậy và kiểm soát phân vùng |
| Issuer endpoint hoặc khóa thay đổi | Tạm thời xác minh sai do config cũ | Quản trị cấu hình tin cậy, thay đổi có kiểm soát |

Ví dụ cấu hình **minh họa**:

```yaml
trusted_issuers:
  - issuer: https://auth-a.example.test
    introspection_endpoint: https://auth-a.example.test/introspect
    allowed_audiences:
      - https://orders-api.example.test
  - issuer: https://auth-b.example.test
    introspection_endpoint: https://auth-b.example.test/introspect
    allowed_audiences:
      - https://orders-api.example.test
```

Đây chỉ là cấu hình thiết kế, **không phải schema OAuth chuẩn**. Thực tế còn cần ràng buộc Client/tenant, credential RS riêng cho từng AS, cách chọn issuer trước introspection và quản lý mạng/kết nối.

### Chọn issuer trước khi introspect opaque token

Opaque token không có claim issuer đọc được một cách tin cậy. Vì vậy RS phải có **cơ chế chọn trust domain** không tùy tiện, chẳng hạn:

- Cấu hình endpoint/tenant đã được xác thực trước khi đọc token, với ánh xạ một-một sang AS.
- Tách gateway/route theo issuer, nếu kiến trúc và chính sách cho phép.
- Cơ chế phân giải token thuộc trust domain đã được thiết kế riêng và bảo vệ, không tiết lộ token đến AS tùy ý.

Không triển khai kiểu “thử tất cả AS cho đến nơi nào trả `active:true`” nếu không có một thiết kế bảo vệ và căn cứ an ninh rõ ràng. **Không lấy `iss` trong token thô, nội dung do Client tự khai hoặc URL redirect để tự động chọn nơi gửi credential.**

## 10. Mối quan hệ giữa issuer, audience và các kiểm tra còn lại

Kiểm tra issuer và audience là **cần thiết**, nhưng không phải toàn bộ token validation.

| Kiểm tra | Câu hỏi | Nếu không đạt |
| --- | --- | --- |
| **Nguồn introspection tin cậy** | Có đúng AS cấu hình, TLS và credential RS không? | Không tin metadata |
| **`active`** | Có phải boolean `true` từ AS được xác minh không? | Từ chối token |
| **Issuer** | Token thuộc trust domain được RS cho phép không? | Từ chối token |
| **Audience** | Token được phép dùng tại đúng RS không? | Từ chối token |
| **Thời hạn** | Token còn hiệu lực, chưa qua `exp` và thỏa `nbf` nếu hợp đồng dùng? | Từ chối token |
| **Scope** | Token có quyền cho thao tác đang gọi không? | Từ chối thao tác |
| **Chủ thể/Client** | Metadata tương ứng đúng loại principal, tenant và Client? | Từ chối theo chính sách |
| **Quyền trên tài nguyên** | Chủ thể có quyền xem/sửa bản ghi cụ thể không? | Từ chối thao tác |
| **Sender constraint** (nếu áp dụng) | Bên gửi có bằng chứng sở hữu khóa tương ứng không? | Từ chối token |

Ví dụ introspection trả `active:true`, `iss=https://auth.example.test` và `aud=orders-api`. Khi request `DELETE /orders/42`, RS vẫn phải xác minh scope xóa, role liên quan, quyền trên đơn hàng 42 và các quy tắc nghiệp vụ; **issuer và audience đúng không tự cấp quyền xóa**.

## 11. Triển khai quy trình validation cho opaque token

Một thứ tự xử lý rõ ràng giúp tránh tình trạng **kiểm tra thiếu một điều kiện nhưng vẫn cấp quyền**:

```mermaid
flowchart TD
    A[Nhận Bearer token] --> B{Có issuer/AS tin cậy theo route/config?}
    B -- Không --> X[Không cấp quyền]
    B -- Có --> C[Tra cache đúng ngữ cảnh hoặc introspect]
    C --> D{Nhận metadata tin cậy?}
    D -- Không --> Y[Không cấp quyền, lỗi xác minh/hạ tầng]
    D -- Có --> E{active đúng kiểu boolean true?}
    E -- Không --> Z[401 invalid_token]
    E -- Có --> F{Issuer phù hợp hợp đồng?}
    F -- Không --> Z
    F -- Có --> G{Audience khớp chính xác RS?}
    G -- Không --> Z
    G -- Có --> H{Thời hạn và scope phù hợp?}
    H -- Không --> I[Từ chối token/thao tác theo nguyên nhân]
    H -- Có --> J{Có quyền trên tài nguyên cụ thể?}
    J -- Không --> K[403 hoặc 404 theo chính sách]
    J -- Có --> L[Cho phép xử lý API]
```

Ví dụ **giả mã JavaScript**, không phải middleware hoàn chỉnh:

```javascript
async function authorizeReadOrder(request, orderId) {
  const token = parseBearerToken(request.headers.authorization);
  if (!token) return unauthorizedBearer();

  // Cấu hình server-side: không lấy từ header của Client.
  const trustedIssuer = "https://auth.example.test";
  const expectedAudience = "https://orders-api.example.test";

  let metadata;
  try {
    metadata = await introspectUsingTrustedConfiguration({
      token,
      issuer: trustedIssuer,
      endpoint: "https://auth.example.test/introspect"
    });
  } catch (error) {
    // Lỗi mạng/cấu hình không được chuyển thành active=true.
    reportIntrospectionFailureWithoutToken(error);
    return serviceUnavailable();
  }

  if (metadata?.active !== true) return invalidToken();
  if (typeof metadata.iss !== "string" ||
      metadata.iss !== trustedIssuer) return invalidToken();

  const aud = metadata.aud;
  const audienceMatches =
    (typeof aud === "string" && aud === expectedAudience) ||
    (Array.isArray(aud) &&
      aud.every(x => typeof x === "string") &&
      aud.includes(expectedAudience));
  if (!audienceMatches) return invalidToken();

  if (!isNotExpiredAndWithinTimePolicy(metadata)) return invalidToken();

  const scopes = new Set((metadata.scope ?? "").trim().split(/\s+/));
  if (!scopes.has("orders.read")) return insufficientScope();

  if (!(await canReadOrderForPrincipal(metadata, orderId))) {
    return forbiddenByBusinessPolicy();
  }
  return loadOrder(orderId);
}
```

Đoạn mã **chủ động yêu cầu `iss` và `aud` đều hiện diện**, phù hợp hợp đồng ví dụ. Nếu AS dùng phương án bảo đảm issuer khác, RS cần **triển khai nhánh xác minh riêng được đặc tả**, không đơn giản bỏ kiểm tra. Khi tích hợp thật, cần thêm giới hạn kích thước token/response, kiểm tra JSON schema, kiểm tra TLS, cache, timeout, sender-constraining nếu áp dụng và audit.

Một chi tiết quan trọng: **không dùng `scope.includes("orders.read")`** vì scope `orders.readonly` có thể gây so khớp nhầm. Scope phải được tách thành các token theo biểu diễn và quy tắc của AS.

## 12. So sánh validation issuer/audience giữa opaque và JWT

| Khía cạnh | Opaque token xác minh bằng introspection | JWT access token xác minh cục bộ |
| --- | --- | --- |
| Dữ liệu trước khi xác minh | Chuỗi opaque không đủ bằng chứng về issuer/audience | Có thể đọc claim, nhưng **chưa được tin trước khi verify** |
| Căn cứ nguồn tin cậy | URL introspection và credential/TLS theo AS cấu hình | Chữ ký/khóa xác minh từ issuer tin cậy, thuật toán được cho phép |
| Kiểm tra issuer | Metadata được xác minh hoặc ràng buộc AS theo hợp đồng | Kiểm tra claim `iss` sau xác minh chữ ký với đúng trust domain |
| Kiểm tra audience | Đối chiếu `aud` từ introspection hoặc resource binding tương đương | Đối chiếu `aud` theo token profile/hợp đồng |
| Thu hồi trước hạn | Introspection mới có thể phản ánh thay đổi | Cần cơ chế trạng thái bổ sung nếu phải thu hồi nhanh |
| Độ trễ | Có thể có round trip AS; giảm bằng cache hạn chế | Thường thấp khi khóa đã có và chữ ký được xác minh cục bộ |
| Rủi ro đặc thù | AS outage/cache stale, introspection endpoint giả, metadata rò rỉ | Chọn sai khóa/thuật toán, nhầm token type hoặc issuer, thu hồi chậm |

Với JWT, **đọc claim trước khi verify chỉ được dùng như dữ liệu chưa tin cậy**, không phải căn cứ cấp quyền. RS phải giới hạn thuật toán và nguồn khóa trong cấu hình đã tin cậy, không tự tải khóa theo URL `jku`/`x5u` chưa được kiểm chứng. Sau chữ ký, vẫn phải kiểm tra issuer, audience, thời hạn, scope và loại access token theo profile áp dụng (ví dụ RFC 9068 nếu triển khai).

Đối với opaque token, AS có thể nội bộ dùng cơ chế nào đó để xác minh token; RS không nên giả định token là JWT chỉ vì chuỗi “trông giống ba phần có dấu chấm”. **Cách xác minh do hợp đồng với AS quyết định**, không dựa vào thử giải mã một chuỗi chưa xác thực.

## 13. Cache introspection không được xóa bỏ ranh giới issuer/audience

Cache kết quả introspection giúp giảm số request RS gửi AS nhưng tạo rủi ro nếu kết quả bị sử dụng ngoài ngữ cảnh.

Ví dụ sai:

```text
cacheKey = hash(token)
cache[cacheKey] = { active: true, scope: "read" }

# Sau đó API khác dùng cùng token và kết luận "đã active".
```

Nếu cache chia sẻ giữa nhiều RS hoặc nhiều issuer, **cùng token string không có nghĩa là cùng nguồn tin cậy hay cùng audience hợp lệ**. Kết quả introspection có thể khác nhau tùy issuer và bên hỏi (AS có thể lọc metadata theo caller).

Cache key nên ràng buộc những chiều làm thay đổi quyết định:

- Token (qua cơ chế khóa/fingerprint được bảo vệ).
- **Issuer/AS đã được chọn hợp lệ**.
- **Resource Server identity và audience** đang áp dụng.
- Tenant/ngữ cảnh chính sách khi chúng có tác động đến trust hoặc metadata.
- Phiên bản cấu hình/chính sách nếu việc thay đổi đòi hỏi loại bỏ cache cũ.

TTL dương phải bị giới hạn theo thời hạn token và ngân sách phát hiện thu hồi. Ví dụ:

```text
if metadata.active is not boolean true:
    do_not_authorize()

ttl = min(
    configured_max_positive_ttl,
    metadata.exp - now,        # khi exp có và theo hợp đồng
    other_security_limits
)

cache_only_if_ttl_positive_and_context_matches(ttl)
```

Nếu `exp` không được AS trả, RS cần chính sách bảo thủ và hợp đồng riêng để cache; nếu `exp` là bắt buộc thì phải từ chối. **Không gia hạn cache quá TTL khi AS lỗi**. Sau khi cache hit, RS vẫn phải kiểm tra audience, scope và phân quyền tài nguyên ở request hiện tại. Không tái dùng kết quả introspection của **token cũ** cho **token mới** sau refresh.

## 14. Thu hồi và thay đổi chính sách issuer/audience

Các tình huống thay đổi trạng thái có thể ảnh hưởng đến quyết định validation:

| Sự kiện | Rủi ro nếu không xử lý |
| --- | --- |
| Token bị thu hồi tại AS | RS có cache `active:true` có thể tiếp tục chấp nhận trong thời gian TTL |
| Grant hoặc Client bị khóa | Token đã cấp có thể không còn phù hợp với chính sách |
| RS thay đổi audience identifier | Token phát hành trước đó không còn khớp audience mới, cần kế hoạch chuyển đổi |
| Ngừng tin cậy một issuer | Cache metadata issuer cũ có thể vẫn cấp quyền nếu không invalidation |
| AS thay đổi resource binding | RS phải áp dụng hợp đồng mới, tránh token có audience quá rộng |
| Đổi tenant routing | Nguy cơ xác minh token qua issuer không đúng tenant |

Ví dụ đội vận hành loại `https://auth-legacy.example.test` khỏi danh sách issuer được chấp nhận lúc 14:00. **Không được chờ cache introspection 5 phút hết hạn mới bắt đầu áp dụng trust policy mới**, nếu yêu cầu an ninh nói issuer đó bị chặn ngay. Cần cơ chế làm mất hiệu lực cache thuộc issuer vừa bị bỏ và thay đổi cấu hình nhất quán tại mọi RS.

Tương tự, revocation tại AS chỉ được RS nhận biết khi introspection mới, invalidation đáng tin cậy hoặc cơ chế tương đương cập nhật trạng thái. **TTL cache phải nằm trong ngân sách độ trễ thu hồi** và vẫn tính đến replication lag, đồng hồ và nhiều tầng gateway/cache.

## 15. Lỗi thường gặp và mã HTTP phù hợp

| Tình huống | Diễn giải | Hành vi RS thường phù hợp |
| --- | --- | --- |
| Không có Bearer token | Client chưa gửi credential | `401` kèm `WWW-Authenticate: Bearer` |
| Introspection trả `active:false` | Token không được chấp nhận | `401`, có thể `invalid_token` |
| Token đúng trạng thái nhưng sai `iss` | Nguồn phát hành không được phép | `401`, không phục vụ dữ liệu |
| Token đúng trạng thái nhưng sai `aud` | Token cấp cho API khác | `401`, không phục vụ dữ liệu |
| Metadata thiếu issuer/audience bắt buộc | Không đủ bằng chứng theo hợp đồng | Không chấp nhận token |
| Token hợp lệ nhưng thiếu scope | Không đủ quyền cho thao tác | `403`, có thể `insufficient_scope` |
| Token có scope nhưng không có quyền trên bản ghi | Chính sách nghiệp vụ từ chối | `403` hoặc `404` theo chính sách API |
| AS timeout/`5xx`, không có cache hợp lệ | RS **không xác minh được** | Fail closed; có thể `503` theo hợp đồng API |
| AS từ chối credential introspection của RS | Sai cấu hình/quyền RS–AS | Lỗi vận hành, không coi là access token Client sai |

Lưu ý **HTTP 200 từ introspection không chứng minh token hợp lệ**; response có thể là `{"active":false}`. Tương tự, **HTTP 401 từ introspection endpoint** có thể là lỗi xác thực chính RS, không có nghĩa Client vừa đưa sai token. Không trả nguyên JSON metadata introspection hoặc lý do nội bộ cho Client.

Ví dụ lỗi bearer token tại RS theo RFC 6750:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Đừng tự động retry vô hạn introspection khi AS quá tải. Timeout, backoff/jitter, giới hạn concurrency và single-flight theo cache key giúp giảm retry storm. **Không biến lỗi mạng thành `active:true` để duy trì uptime**.

## 16. Checklist triển khai và kiểm thử issuer/audience

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Token `active:true`, đúng issuer/audience/scope và có quyền bản ghi | RS cho phép thao tác hợp lệ |
| Token active nhưng `aud` của billing-api gửi tới orders-api | Orders-api từ chối |
| Token active nhưng `iss` khác issuer tin cậy | RS từ chối |
| Issuer không có trong cấu hình | Không tự introspect ở URL do Client cung cấp |
| AS không trả `iss` trong hợp đồng bắt buộc `iss` | RS từ chối |
| AS không trả `aud` trong hợp đồng bắt buộc `aud` | RS từ chối |
| `aud` là string chính xác | RS chấp nhận phần audience nếu các điều kiện khác đạt |
| `aud` là array có audience phù hợp | RS chấp nhận phần audience nếu các điều kiện khác đạt |
| `aud` là object/number hoặc array sai kiểu | Không ép kiểu; từ chối |
| `aud` chứa domain có tiền tố gần giống (`orders-api.example.test.evil.invalid`) | RS từ chối |
| `scope=orders.readonly` nhưng route cần `orders.read` | RS không nhầm scope |
| Hai issuer có cùng `sub` | Không ánh xạ nhầm danh tính giữa issuer |
| Multi-tenant: token tenant A tới route tenant B | RS không cho phép truy cập chéo tenant |
| Cache chia sẻ giữa RS/issuer | Không trả nhầm kết quả đã xác minh của nguồn/đích khác |
| Issuer bị loại khỏi trust policy khi cache còn hạn | RS dừng dùng cache/nguồn không còn tin cậy theo yêu cầu |
| AS bị gián đoạn, không có cache hợp lệ | Fail closed và báo lỗi dịch vụ phù hợp |
| Token bị thu hồi khi cache còn `active:true` | Đo độ trễ từ revoke tới RS ngừng chấp nhận |
| Token sau refresh có audience khác | RS xác minh token mới độc lập |
| Introspection trả `active:true` nhưng user không sở hữu bản ghi | RS từ chối quyền nghiệp vụ |

Các test này nên chạy cả với **mock introspection** (để tạo đủ kiểu phản hồi) và AS thật (để kiểm chứng cấu hình, credential, metadata, trust policy và cache). Đừng chỉ test hàm `isTokenActive()`; cần chứng minh **quyết định cuối cùng tại RS** đúng trong tình huống sai issuer, sai audience và outage.

## 17. Tình huống thực tế: thay Authorization Server nhưng giữ nguyên Resource Server

Giả sử ứng dụng `orders-api` ban đầu tin duy nhất `https://auth-v1.example.test`. Tổ chức đang chuyển sang `https://auth-v2.example.test`.

**Thiết kế rủi ro:** Trong thời gian chuyển đổi, nhóm kỹ thuật bỏ hẳn bước kiểm tra issuer và cho RS gọi introspection theo địa chỉ `issuer_url` do Client gửi. Một kẻ tấn công có thể cung cấp URL tới server giả và trả `active:true`, `aud=orders-api`.

**Thiết kế kiểm soát:**

1. Tạo **danh sách issuer được phép** cho giai đoạn chuyển đổi, chỉ gồm v1 và v2 khi chính sách phê duyệt.
2. Cấu hình endpoint introspection, credential RS, TLS và audience chính xác **cho từng issuer**.
3. Xác định cơ chế chọn issuer đáng tin cậy cho opaque token hoặc tách route/tenant theo trust domain; không để Client tùy ý chọn endpoint.
4. Kiểm tra `active`, issuer/binding, audience và các ràng buộc khác với từng yêu cầu.
5. Nếu có hai issuer đồng thời, cache phải tách theo issuer và không trộn metadata hoặc namespace `sub`.
6. Đặt ngày kết thúc tin cậy v1; xóa cache và cấu hình liên quan đúng thời điểm, không dùng kết quả cũ của v1 sau khi v1 bị loại.
7. Kiểm thử token v1, token v2, token giả, token sai audience, issuer bị ngừng tin cậy, lỗi AS và đồng bộ giữa nhiều instance RS.

Việc dùng đồng thời hai issuer là một **chính sách có chủ đích và có thời hạn**, không phải “cho phép mọi issuer”. Đối với API nhạy cảm, một bộ đếm hoặc cảnh báo riêng về token từ issuer cũ giúp phát hiện Client chưa chuyển đổi và xử lý trước khi chặn hoàn toàn.

## 18. Những nhầm lẫn thường gặp

1. **“`active:true` là đủ để cho phép API.”** Không. Cần issuer, audience, thời hạn, scope và quyền trên tài nguyên.
2. **“Cùng AS thì mọi token dùng được cho mọi RS.”** Không. Audience giới hạn đối tượng nhận.
3. **“Có `scope=read` nghĩa là đọc được mọi resource.”** Không. Scope và audience là hai trục khác nhau.
4. **“`iss` trong JSON tự chứng minh AS thật.”** Không. Phải xác thực nguồn introspection và trust domain trước.
5. **“Opaque token có thể tự decode để lấy issuer.”** Không theo hợp đồng của opaque reference token; RS phải dùng nguồn xác minh tin cậy.
6. **“`aud` chỉ cần chứa tên API là đủ.”** Không. Phải so khớp theo định danh và cú pháp của hợp đồng.
7. **“`iss`/`aud` luôn xuất hiện trong introspection.”** Không. Theo RFC 7662 chúng là trường tùy chọn; hợp đồng RS có thể yêu cầu chúng.
8. **“`resource` là tham số bắt buộc của RFC 7662.”** Không. `resource` được định nghĩa trong RFC 8707 cho yêu cầu cấp quyền/token khi AS hỗ trợ.
9. **“Cache theo token là đủ cho mọi issuer và audience.”** Không khi các trust domain hoặc caller khác nhau.
10. **“AS timeout thì cho token đi qua vì từng dùng được.”** Không. Không dùng cache quá hạn hoặc tự đánh dấu `active:true`.

## 19. Câu hỏi tự kiểm tra

1. `iss` và `aud` giải quyết hai loại nhầm lẫn bảo mật nào?
2. Vì sao `active:true` của introspection chưa đủ để `orders-api` trả dữ liệu?
3. Nếu opaque token chỉ là chuỗi ngẫu nhiên, RS lấy thông tin issuer/audience từ đâu?
4. RFC 7662 có bắt buộc phản hồi introspection luôn có `iss` và `aud` không? Khi nào RS được yêu cầu các trường đó?
5. Phân biệt `resource` trong RFC 8707 và `aud` được RS dùng lúc validation.
6. Tại sao kiểm tra `aud.includes("orders-api")` có thể gây lỗi bảo mật?
7. Trong hệ thống nhiều issuer, tại sao không nên thử token ở mọi endpoint do Client cung cấp?
8. Nếu `iss` thiếu nhưng RS gọi một AS đã cấu hình cố định, trong điều kiện nào có thể dùng ràng buộc issuer từ endpoint?
9. Vì sao cache introspection cần phân biệt issuer, RS/tenant và các chiều chính sách có liên quan?
10. Token bị thu hồi nhưng RS còn cache `active:true`: điều gì quyết định thời gian nhận biết thu hồi?
11. Khi đổi AS từ v1 sang v2, những cấu hình và cache nào phải thay đổi để không tin issuer cũ quá lâu?
12. Một token đúng issuer/audience nhưng thiếu scope hoặc không có quyền trên bản ghi sẽ được xử lý thế nào?

**Ghi nhớ:** **Issuer xác định nguồn phát hành được tin cậy; audience xác định Resource Server mà token được phép sử dụng.** Với opaque access token, RS thường dựa vào **introspection từ AS đã cấu hình và xác thực** để nhận trạng thái, issuer/audience hoặc bằng chứng ràng buộc tương đương. RS phải so khớp **đúng issuer và đúng audience theo hợp đồng**, đồng thời kiểm tra `active`, scope, thời hạn, thu hồi và quyền dữ liệu. Không tin endpoint do Client chỉ định, không tái sử dụng cache sai ngữ cảnh, và khi không có bằng chứng hợp lệ thì **không cấp quyền**.
