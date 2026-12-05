# Trường `sub` trong OAuth 2.0 Token Introspection Response

## 1. `sub` trả lời câu hỏi gì?

Trong OAuth 2.0, **Client** nhận access token từ **Authorization Server (AS)** rồi gửi token tới **Resource Server (RS)** để gọi API. Với **opaque access token**, RS thường không thể đọc nội dung chuỗi token để biết ai hoặc thực thể nào liên quan đến quyền được cấp. Khi RS dùng **OAuth 2.0 Token Introspection (RFC 7662)**, AS có thể trả metadata giúp RS xác minh token, trong đó có **`sub`**.

**`sub` (subject)** là một **định danh của chủ thể mà token nói đến**, theo cách AS định nghĩa và quản lý. Nó có thể giúp RS liên kết token với một chủ thể phù hợp khi quyết định quyền truy cập, chẳng hạn người dùng đang yêu cầu xem đơn hàng. Nhưng `sub` **không tự chứng minh quyền**: một token gắn với người dùng A không mặc nhiên cho phép A truy cập mọi tài nguyên.

Ví dụ RS nhận phản hồi introspection đã được xác thực:

```json
{
  "active": true,
  "client_id": "orders-dashboard",
  "sub": "usr_a4c8",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

RS có thể hiểu rằng **theo AS**, token hiện gắn với chủ thể `usr_a4c8`. Để cho phép `GET /orders/42`, RS vẫn phải biết:

1. Token thực sự còn hoạt động và phản hồi đến từ AS tin cậy hay không.
2. Token có được cấp cho đúng **orders-api** và còn thời hạn hay không.
3. Token có scope `orders.read` hay không.
4. Chủ thể `usr_a4c8` trong đúng ngữ cảnh issuer/tenant có được đọc đơn hàng 42 hay không.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, trường `sub` cần được hiểu cùng **`active`, scope, audience, thời hạn, thu hồi và caching**. Không tách `sub` ra khỏi các ràng buộc bảo mật còn lại để coi nó như một “vé đăng nhập”.

## 2. `sub` được chuẩn hóa ra sao trong RFC 7662?

RFC 7662 định nghĩa introspection response là một **JSON object**. Trong phản hồi thành công, **`active` là trường bắt buộc**. Trường **`sub` là tùy chọn**, mô tả chủ thể của token theo định nghĩa về claim `sub` trong **RFC 7519 (JWT)**.

Một số thuộc tính cần nắm:

| Thuộc tính | Ý nghĩa thực hành |
| --- | --- |
| **Tên** | `sub`, viết thường và phân biệt chính xác tên trường |
| **Kiểu dữ liệu** | Chuỗi JSON; không phải object, array, boolean hay số |
| **Vai trò** | Định danh chủ thể mà token đề cập |
| **Tính bắt buộc** | **Không bắt buộc** trong mọi introspection response theo RFC 7662 |
| **Ý nghĩa duy nhất** | Phải được hiểu theo **issuer** và hợp đồng AS–RS; không mặc nhiên duy nhất trên toàn Internet |
| **Tính nhạy cảm** | Có thể là dữ liệu định danh hoặc cho phép liên kết hoạt động, dù không phải email/tên thật |
| **Giá trị phân quyền** | Là đầu vào để kiểm tra quyền, **không phải quyết định cho phép độc lập** |

Định nghĩa `sub` của JWT (RFC 7519) yêu cầu giá trị nhận diện subject phải **duy nhất cục bộ trong ngữ cảnh issuer hoặc duy nhất toàn cục** theo cách cấp phát. So sánh các giá trị chuỗi cần tính đến **phân biệt chữ hoa/thường**; không tự thay đổi chữ hoa, loại dấu hoặc chuẩn hóa giá trị nếu AS không quy định.

RFC 7662 không bắt buộc AS cung cấp `sub` cho mọi token. AS có thể không có subject người dùng, không muốn tiết lộ subject cho RS đó, hoặc áp dụng một hợp đồng metadata khác. **RS không được tự điền `sub` bằng `client_id`, `username` hoặc email chỉ vì trường này vắng mặt.**

## 3. Phân biệt `sub` với các trường dễ nhầm

| Trường | Trả lời câu hỏi | Có thay thế `sub` không? |
| --- | --- | --- |
| `active` | AS có coi token đang hoạt động trong ngữ cảnh introspection không? | **Không**. `active: true` không cho biết chủ thể |
| `sub` | Chủ thể mà token gắn với là gì? | Chính là định danh subject |
| `client_id` | OAuth Client nào được cấp token? | **Không**. Client gọi API có thể khác người dùng được đại diện |
| `username` | Tên người dùng dễ đọc, nếu AS cung cấp | **Không**. Có thể thay đổi, trùng hoặc chứa thông tin cá nhân |
| `scope` | Token được cấp những phạm vi thao tác nào? | **Không**. Scope không định danh người dùng |
| `aud` | Token hướng tới Resource Server/API nào? | **Không**. Audience là bên nhận token |
| `iss` | Authorization Server nào phát hành token? | **Không**, nhưng cần dùng để hiểu đúng phạm vi định danh `sub` |
| `exp`, `iat`, `nbf` | Hạn sử dụng, thời điểm phát hành và thời điểm bắt đầu hiệu lực | **Không**. Là ràng buộc thời gian |
| `jti` (nếu có) | Định danh của **token**, khi AS cung cấp theo hợp đồng | **Không**. Token ID không phải subject ID |

Một lỗi nghiêm trọng là xây dựng hệ thống như sau: “RS thấy `client_id=orders-dashboard` nên coi mọi request đều thuộc người dùng quản trị của dashboard”. Một Client có thể phục vụ **hàng nghìn người dùng khác nhau**. Ngược lại, trong machine-to-machine, không nhất thiết có người dùng trực tiếp liên quan đến token.

**`sub` cũng không phải bearer token.** Client có thể nhìn thấy một `sub` dạng chuỗi khi AS tiết lộ thông tin trong ngữ cảnh khác, nhưng chỉ biết `sub` không chứng minh người gọi sở hữu access token hợp lệ.

## 4. Khi nào `sub` là người dùng và khi nào không?

Không được gắn cứng định nghĩa `sub` = “ID người đang đăng nhập”. Ý nghĩa subject phụ thuộc **grant**, token, hồ sơ định dạng và chính sách của AS.

### 4.1. Authorization Code Flow có người dùng

Giả sử người dùng được AS xác thực và cấp quyền cho ứng dụng `orders-dashboard` xem đơn hàng. Phản hồi introspection có thể chứa:

```json
{
  "active": true,
  "client_id": "orders-dashboard",
  "sub": "usr_a4c8",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"]
}
```

Ở đây `sub` có thể định danh **người dùng**, còn `client_id` định danh **ứng dụng**. RS phải kiểm tra chính sách đối với người dùng và ứng dụng khi cần, không coi hai trường là một.

### 4.2. Client Credentials Flow

Trong `client_credentials`, Client thường xin token bằng quyền **của chính ứng dụng hoặc dịch vụ**, không có bước người dùng tương tác trực tiếp. Tùy AS và hồ sơ token, phản hồi có thể **không có `sub`** hoặc có `sub` định danh **Client/service principal** theo hợp đồng.

```json
{
  "active": true,
  "client_id": "daily-report-job",
  "scope": "reports.generate",
  "aud": ["https://reports-api.example.test"]
}
```

RS **không được** suy ra “người dùng đang đăng nhập” từ token này. Route dành cho người dùng cần chính sách khác với route dành cho dịch vụ. Nếu AS dùng `sub` trùng với định danh Client trong một loại token, sự tương ứng đó vẫn phải được **quy định và xác minh theo hợp đồng**, không phải quy tắc chung của RFC 7662.

### 4.3. Delegation và token exchange

Trong hệ thống ủy quyền nhiều tầng, token có thể được cấp sau một bước chuyển đổi/ủy nhiệm. **Subject**, **Client** và **actor/bên thực hiện** có thể là những thực thể khác nhau theo profile áp dụng. Một `sub` đơn lẻ không mô tả đầy đủ mọi chuỗi ủy nhiệm.

Nếu API cần biết *dịch vụ nào thực hiện thay cho người dùng nào*, hãy dùng dữ liệu/claim và chính sách mà AS đã chuẩn hóa cho tình huống đó. Không tự lấy `client_id` làm actor hoặc suy diễn chuỗi ủy nhiệm từ `sub` nếu hợp đồng không xác nhận.

## 5. Dòng xử lý introspection đến quyết định quyền trên tài nguyên

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant R as orders-api / Resource Server
    participant A as Authorization Server
    participant P as Kho chính sách và đơn hàng
    U->>C: Yêu cầu xem đơn hàng 42
    C->>R: GET /orders/42 + Bearer opaque token
    R->>A: POST /introspect, xác thực bằng credential RS
    A->>A: Kiểm tra token, grant, thời hạn và thu hồi
    A-->>R: active, sub, scope, aud và metadata được phép
    R->>R: Kiểm tra active, issuer, audience, scope, exp
    R->>P: Tra quyền của subject đối với đơn hàng 42
    P-->>R: Cho phép hoặc từ chối theo nghiệp vụ
    R-->>C: Dữ liệu hợp lệ hoặc lỗi tương ứng
```

**Hai nguồn dữ liệu phục vụ hai mục đích**:

- **AS** là nguồn đáng tin về token đã phát hành và metadata của token, gồm `sub` khi có.
- **RS** là bên thực thi chính sách với tài nguyên cụ thể; nó có thể phải tra cơ sở dữ liệu và chính sách của chính mình.

Ví dụ `sub=usr_a4c8`, `scope=orders.read` và `active: true` là chưa đủ để trả đơn hàng 42. Nếu đơn hàng thuộc tổ chức khác và chủ thể này không có quyền truy cập, RS phải từ chối. Đây là một biện pháp chống lỗi phân quyền ở cấp đối tượng, thường được gọi là **Broken Object Level Authorization (BOLA)** khi xử lý sai.

## 6. Introspection response có và không có `sub`

RS gửi introspection request qua HTTPS theo RFC 7662:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_A&token_type_hint=access_token
```

Một phản hồi có subject:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "sub": "usr_a4c8",
  "client_id": "orders-dashboard",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

Một phản hồi **active nhưng không chứa `sub`**, có thể phù hợp với loại token hoặc chính sách AS:

```json
{
  "active": true,
  "client_id": "daily-report-job",
  "scope": "reports.generate",
  "aud": ["https://reports-api.example.test"]
}
```

Một phản hồi cho token không hoạt động:

```json
{
  "active": false
}
```

**HTTP 200 từ introspection không đồng nghĩa token được phép dùng**; RS phải kiểm tra `active`. Khi `active: false`, RS không được dùng `sub` từng lưu từ token trước đó để “cứu” request. Khi AS timeout hoặc trả lỗi không xác thực, RS **không biết** token còn hoạt động hay không; không tự biến sự cố mạng thành `active: true`.

Những thời gian số nguyên trong ví dụ là **Unix timestamp giả định**, không phải cấu hình đề xuất.

## 7. Hợp đồng `sub` giữa AS và Resource Server

Vì `sub` là tùy chọn, RS phải xác định **khi nào yêu cầu nó** thay vì kiểm tra bừa mọi token.

| Loại API/route | Ràng buộc `sub` minh họa | Hành vi khi không đủ dữ liệu |
| --- | --- | --- |
| `GET /me/orders`, thao tác thay mặt người dùng | `sub` phải là chuỗi định danh người dùng từ issuer tin cậy | **Không cấp quyền**; xử lý lỗi theo hợp đồng |
| `GET /orders/{id}` dành cho nhân viên | Cần `sub` có ánh xạ tới nhân viên và quyền với đơn hàng | Từ chối nếu thiếu hoặc ánh xạ không hợp lệ |
| `POST /jobs/daily-report` dành riêng cho service | Chính sách có thể dựa trên `client_id`/service identity và token type, không buộc phải có user `sub` | Không tự tạo user giả để “đáp ứng” route |
| API hỗn hợp cho user và service | Phải tách rõ loại principal và chính sách cho mỗi loại | Không dùng fallback `sub || client_id` |

AS có thể cung cấp những định danh subject khác nhau cho các RS hoặc Client để giảm khả năng theo dõi chéo. Vì vậy, hợp đồng cần trả lời:

1. Khi nào AS trả `sub`, khi nào cố ý không trả?
2. `sub` đang đại diện người dùng, Client, hay một loại subject khác?
3. `iss`/issuer được cấu hình như thế nào và có đủ để phân biệt không gian tên `sub`?
4. Nếu có nhiều tenant, `sub` có duy nhất trong toàn issuer hay phải kết hợp với tenant?
5. `sub` có ổn định theo thời gian, theo Client hoặc theo RS không? Có thể được tái cấp phát hay không?
6. RS lấy dữ liệu ánh xạ chủ thể tới người dùng nội bộ bằng cơ chế nào, và xử lý tài khoản bị khóa ra sao?

Không được dùng “AS thường trả sub” làm bảo đảm thiết kế. Một trường **tùy chọn theo chuẩn** có thể trở thành **bắt buộc theo hợp đồng riêng của route**, nhưng cần kiểm thử đầy đủ.

## 8. Không trộn định danh giữa các issuer, tenant và Client

`sub` **không phải định danh toàn cục mặc định**. Hai AS có thể cùng phát hành `sub=user-123` cho hai người hoàn toàn khác nhau. Ngay một AS phục vụ nhiều tenant cũng có thể dùng namespace subject khác nhau theo thiết kế.

Ví dụ:

| Issuer | Tenant | `sub` | Có chắc là cùng một người? |
| --- | --- | --- | --- |
| `https://auth-a.example.test` | `tenant-x` | `user-123` | Không |
| `https://auth-b.example.test` | `tenant-x` | `user-123` | Không |
| `https://auth-a.example.test` | `tenant-y` | `user-123` | Phụ thuộc hợp đồng định danh của AS |

Nếu RS tra dữ liệu người dùng chỉ bằng `sub`, nó có thể **nhầm chủ thể giữa các issuer/tenant**, gây lộ dữ liệu. Một hướng an toàn là dùng **định danh chủ thể đã xác minh có namespace**, chẳng hạn `(trusted_issuer, tenant_if_needed, sub)`; chỉ kết hợp tenant khi tenant thực sự là một phần của namespace và đã được xác minh đáng tin cậy.

```text
KHÔNG AN TOÀN:
lookupUser(sub)

HỢP ĐỒNG RÕ RÀNG:
lookupUser({
    issuer: validatedIssuer,
    tenant: validatedTenantContextIfRequired,
    subject: validatedSub
})
```

**Không lấy tenant chỉ từ header tùy ý do Client gửi để chọn quyền sở hữu `sub`**. Tenant cần được xác định bằng cơ chế tin cậy: token metadata có thẩm quyền, tuyến API đã xác thực, liên kết Client/tenant hoặc chính sách nội bộ được kiểm chứng.

### Tên hiển thị và email không phải khóa subject an toàn

Email có thể thay đổi, tái sử dụng, khác cách chuẩn hóa giữa hệ thống hoặc là dữ liệu không được xác minh. `username` có thể trùng và dễ đọc. Không dùng email hoặc tên hiển thị thay cho `sub` để liên kết tài khoản chỉ vì giá trị “trông giống người dùng”. Nếu cần tính năng liên kết danh tính giữa AS, phải có **quy trình account linking được xác thực**, có ràng buộc và audit riêng.

## 9. Tính ổn định, pseudonym và bảo vệ quyền riêng tư

Một giá trị `sub` như `usr_a4c8` không tiết lộ tên người dùng trực tiếp, nhưng vẫn có thể là **pseudonymous identifier**: nếu xuất hiện ở nhiều RS, log hoặc nền tảng phân tích, nó có thể cho phép liên kết các hoạt động về cùng một chủ thể.

Trong OpenID Connect, AS/Identity Provider có thể dùng **public subject** hoặc **pairwise subject** tùy cấu hình và sector identifier. Subject pairwise giúp giảm khả năng liên kết danh tính giữa các Client thuộc các sector khác nhau. Đây là một cơ chế định danh có quy tắc riêng của OIDC, **không có nghĩa mọi `sub` trong OAuth introspection tự động là pairwise**.

Tương tự, không được mặc định rằng `sub` trong **ID token OIDC** và `sub` trong **access token/introspection** luôn có thể ghép một-một giữa mọi profile, Client và AS. Nếu nghiệp vụ cần liên kết, phải dựa trên **hợp đồng xác thực định danh cụ thể**, không suy diễn từ tên claim giống nhau.

Biện pháp bảo vệ dữ liệu:

- AS chỉ cung cấp `sub` cho RS được phép và **thực sự cần** dữ liệu này.
- Nếu RS không cần biết người dùng mà chỉ cần scope cho một service route, cân nhắc không tiết lộ `sub` người dùng.
- Không đưa `sub` vào log công khai, metric label nhiều giá trị, query URL hoặc công cụ phân tích vượt mục đích.
- Áp dụng phân quyền, thời hạn lưu, pseudonym hóa và cơ chế xóa dữ liệu theo chính sách.
- Dùng mã tương quan riêng cho request và điều tra; không dùng `sub` như một tracing ID toàn hệ thống mặc định.

**Opaque token không tự loại bỏ vấn đề quyền riêng tư:** chuỗi token có thể không chứa PII, nhưng **introspection response** vẫn có thể tiết lộ subject và metadata nhạy cảm.

## 10. RS có nên tin `sub` trong response?

Chỉ khi **nguồn và ngữ cảnh xác minh đã đáng tin**. Một trường `sub` bất kỳ do Client gửi trong body, header, query hoặc payload chưa được xác thực không tương đương `sub` từ AS.

```mermaid
flowchart TD
    A[Nhận opaque access token] --> B[Tra cache tin cậy hoặc introspect tại AS]
    B --> C{Xác minh thành công?}
    C -- Không --> X[Không cấp quyền]
    C -- Có --> D{active là boolean true?}
    D -- Không --> Y[Từ chối token]
    D -- Có --> E{Issuer, audience, hạn token và scope hợp lệ?}
    E -- Không --> Y
    E -- Có --> F{Route yêu cầu subject người dùng?}
    F -- Không --> G[Áp dụng chính sách cho Client hoặc service principal]
    F -- Có --> H{Có sub dạng chuỗi hợp lệ?}
    H -- Không --> Y
    H -- Có --> I[Ánh xạ subject theo issuer/tenant tin cậy]
    I --> J{Được phép trên tài nguyên cụ thể?}
    J -- Không --> Z[Từ chối truy cập]
    J -- Có --> K[Cho phép thao tác]
    G --> J
```

Kiểm tra ở RS:

1. Chỉ chấp nhận response từ **introspection endpoint của AS đã cấu hình**, qua TLS và xác thực hai bên theo phương thức thích hợp.
2. Kiểm tra HTTP status, response schema và `active` đúng kiểu **boolean** `true`, không coi chuỗi `"true"` là hợp lệ.
3. Kiểm tra issuer, audience, thời hạn và scope theo hợp đồng; nếu trường bắt buộc thiếu thì **từ chối**.
4. Nếu route cần `sub`, kiểm tra đây là chuỗi hợp lệ theo quy tắc AS–RS và ánh xạ trong namespace chính xác.
5. Kiểm tra **trạng thái tài khoản** và **quyền trên dữ liệu** ở nơi có thẩm quyền, không dựa chỉ vào `sub` và scope.

Không suy ra “đã biết `sub` nên token khác cùng `sub` cũng hợp lệ”; **mỗi token có vòng đời riêng**, có thể khác audience, scope, expiry và trạng thái thu hồi.

## 11. Ví dụ giả mã kiểm tra `sub` khi gọi API

Giả sử route `GET /orders/{id}` chỉ cho phép token đại diện một người dùng, có scope `orders.read` và audience `orders-api`:

```javascript
// Giả mã minh họa, không phải middleware production hoàn chỉnh.
async function authorizeOrderRead(request, orderId) {
  const token = parseBearerToken(request.headers.authorization);
  if (!token) return unauthorized();

  let metadata;
  try {
    // Sử dụng AS tin cậy hoặc cache introspection còn hạn,
    // tách theo issuer/RS/tenant theo hợp đồng.
    metadata = await introspectOrTrustedCache(token);
  } catch (err) {
    // Timeout/5xx là lỗi không xác minh được, không phải active=true.
    recordOperationalFailureWithoutToken(err);
    return serviceUnavailable();
  }

  if (metadata?.active !== true) return invalidToken();
  if (!validIssuerAudienceAndTime(metadata, {
    issuer: "https://auth.example.test",
    audience: "https://orders-api.example.test"
  })) return invalidToken();

  const scopes = new Set((metadata.scope ?? "").trim().split(/\s+/));
  if (!scopes.has("orders.read")) return insufficientScope();

  // Route này đòi hỏi user subject. Không dùng client_id thay thế.
  if (typeof metadata.sub !== "string" || metadata.sub.length === 0) {
    return invalidTokenForThisContract();
  }

  const tenant = resolveVerifiedTenantContext(request, metadata);
  const principal = await mapExternalSubject({
    issuer: metadata.iss, tenant, subject: metadata.sub
  });
  if (!principal || principal.disabled) return forbidden();

  // Scope không thay thế quyền đọc đơn hàng cụ thể.
  if (!(await canReadOrder(principal, orderId))) return forbidden();
  return loadOrderForAuthorizedPrincipal(principal, orderId);
}
```

Đây là ví dụ logic. Triển khai thực tế cần thêm giới hạn độ dài/loại dữ liệu của `sub`, so khớp claim đúng ngữ nghĩa, bảo vệ cache, sender-constrained token nếu áp dụng và xử lý lỗi HTTP nhất quán. Các hàm `resolveVerifiedTenantContext` và `mapExternalSubject` **không** được dựa trên một user ID tùy ý do Client cung cấp.

Nếu không có hợp đồng để ánh xạ subject đáng tin cậy, RS **không nên suy từ `sub` rằng đó là khóa trực tiếp của bảng người dùng**. Phải xác định cách ánh xạ và trường hợp chủ thể bị vô hiệu hóa.

## 12. Cache introspection và nguy cơ dữ liệu `sub` bị lỗi thời

RS có thể cache phản hồi introspection để giảm độ trễ. Nhưng cache chứa `sub` là **bản chụp metadata**, không phải xác nhận vĩnh viễn về người dùng hoặc quyền.

| Tình huống | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Token bị thu hồi tại AS khi RS còn cache `active: true` | RS có thể chấp nhận token tới hết TTL | TTL theo ngân sách thu hồi, cơ chế invalidation nếu có |
| Người dùng bị khóa nhưng dữ liệu tài khoản ở RS còn cache | Chính sách nghiệp vụ có thể chưa phản ánh trạng thái mới | Kiểm tra trạng thái principal và TTL riêng phù hợp |
| Hai issuer cùng dùng `sub=user-123` | Trộn danh tính nếu cache theo `sub` | Cache theo token và issuer/ngữ cảnh tin cậy |
| Hai tenant có `sub` giống nhau | Cross-tenant access nếu ánh xạ sai | Gắn namespace tenant đã xác minh, kiểm thử isolation |
| Token mới sau refresh dùng cùng `sub` | Có thể có scope/audience khác | **Không tái sử dụng metadata token cũ** |
| AS trả `sub` khác nhau theo RS/policy | Trộn metadata giữa caller | Cache key xét RS identity/caller và policy khi cần |

Một chính sách TTL dương:

```text
if response.active != true:
    do_not_authorize()

remaining = response.exp - now  # nếu exp có và hợp đồng cho phép
ttl = min(configured_max_ttl, remaining, other_security_limits)
cache_verified_metadata_by_token_issuer_and_rs_context(ttl)
```

Nếu `exp` thiếu, RS cần hợp đồng riêng về hiệu lực và TTL; nếu `exp` bắt buộc theo chính sách RS thì phải từ chối. Không tự kéo dài TTL sau khi AS mất kết nối. **Cache `sub`/account mapping có thể có chính sách khác cache introspection**, nhưng cả hai đều phải tránh làm quyền đã bị thu hồi tồn tại vượt giới hạn an ninh.

## 13. `sub`, thu hồi token và tài khoản bị khóa

Một người dùng có thể có nhiều access token (khác Client, audience, scope và thời hạn). Nếu chỉ biết cùng `sub`, RS **không thể tự xác định** token nào đã bị thu hồi, grant nào còn hiệu lực hoặc Client nào được cấp quyền.

```text
Token A: sub=usr_a4c8, aud=orders-api, scope=orders.read, active=true
Token B: sub=usr_a4c8, aud=billing-api, scope=billing.read, active=true
Token C: sub=usr_a4c8, aud=orders-api, scope=orders.write, active=false
```

Ba token cùng `sub` nhưng điều kiện sử dụng khác nhau. Nếu RS dùng kết quả xác minh token A để chấp nhận token C, nó đã **bỏ qua trạng thái thu hồi của token C**.

AS có thể thu hồi một token, một refresh-token family, một authorization grant hoặc quyền của Client tùy chính sách. Một tài khoản người dùng bị khóa cũng có thể khiến AS dừng cấp token mới, nhưng **cách những access token đã cấp bị vô hiệu hóa phải được thiết kế và kiểm thử**, không suy ra chỉ từ `sub`.

Độ trễ nhận biết thu hồi tại RS có thể phụ thuộc cache introspection và đồng bộ trạng thái. Khi có yêu cầu chặn quyền nhanh, cần đo từ **thời điểm AS cam kết thu hồi** đến **lần cuối các RS còn chấp nhận token**; không chỉ nhìn database AS.

## 14. Bảo vệ quyền riêng tư khi xử lý và ghi log `sub`

Mặc dù `sub` thường là mã kỹ thuật, nó có thể cho phép liên kết hành vi người dùng. Phân quyền dữ liệu cá nhân và bảo mật cần áp dụng cả với mã định danh giả danh.

| Bề mặt | Rủi ro | Biện pháp |
| --- | --- | --- |
| **Log API** | Toàn bộ request log lưu `sub` và URL tài nguyên | Ghi request ID, loại quyết định và thông tin tối thiểu |
| **APM/tracing** | `sub` được đưa vào span attribute khắp hệ thống | Redact/pseudonym hóa và hạn chế truy cập |
| **Metrics** | `sub` làm label có cardinality lớn và rủi ro theo dõi | Chỉ tổng hợp theo nhóm lỗi, route, RS |
| **Cache introspection** | `sub` và metadata token bị lộ từ cache | TTL, phân quyền, bảo vệ khóa và cache key |
| **Phản hồi lỗi Client** | API trả chi tiết identity mapping, subject nội bộ | Trả lỗi ngắn gọn, không tiết lộ metadata nhạy cảm |
| **Admin/debug tool** | Tra cứu `sub` không kiểm soát | RBAC, audit, mục đích sử dụng và thời hạn lưu |

Trong trường hợp cần đối chiếu sự kiện điều tra, dùng **request correlation ID**; nếu dùng mã định danh giả danh từ `sub`, phải bảo vệ khóa hoặc quy tắc tạo và kiểm soát khả năng liên kết chéo. Tránh ghi **raw access token**, refresh token, toàn bộ introspection response hoặc credential RS vào log.

## 15. Lỗi thường gặp khi sử dụng `sub`

1. **“`sub` luôn là email.”** Không. Nó là subject identifier; email không phải định dạng bắt buộc và thường không phù hợp làm khóa ổn định.
2. **“`sub` luôn đại diện người dùng.”** Không. Với machine-to-machine, AS có thể không trả `sub` hoặc dùng định danh service/client theo hợp đồng.
3. **“`sub` và `client_id` là một.”** Không. `client_id` định danh Client; `sub` định danh subject của token.
4. **“`active: true` nghĩa là đã xác thực danh tính người dùng để đăng nhập.”** Không. OAuth access token phục vụ ủy quyền API; OIDC có cơ chế danh tính riêng khi cần.
5. **“`sub` giống nhau ở hai issuer nghĩa là cùng người.”** Không. Phải giữ namespace issuer, tenant nếu cần.
6. **“Route thiếu `sub` có thể tự lấy `username` hoặc email.”** Không khi không có hợp đồng ánh xạ đã được xác minh.
7. **“Có `sub` là có quyền đọc mọi bản ghi của chủ thể đó.”** Không. RS vẫn kiểm tra sở hữu tài nguyên và chính sách nghiệp vụ.
8. **“Có thể dùng `sub` làm khóa cache chung cho mọi token.”** Không. Mỗi token có hiệu lực, scope, audience và trạng thái khác nhau.
9. **“`sub` không phải PII vì chỉ là mã.”** Không thể khẳng định. Nó có thể cho phép liên kết hoạt động hoặc nhận dạng gián tiếp.
10. **“Introspection trả `active:false` thì lấy `sub` từ cache cũ để phục hồi.”** Sai. Metadata cũ không biến token không hoạt động thành hợp lệ.

## 16. Kiểm thử hợp đồng `sub` cho Resource Server

| Tình huống | Dữ liệu giả lập | Kết quả mong đợi |
| --- | --- | --- |
| User token hợp lệ | `active:true`, `sub` string, đúng issuer/audience/scope | RS tiếp tục kiểm tra quyền với tài nguyên |
| User token thiếu `sub` | `active:true` nhưng không có `sub` | Route yêu cầu user subject phải từ chối |
| `sub` có kiểu sai | `sub` là object, số hoặc array | Không ép kiểu thành danh tính; từ chối an toàn |
| Hai issuer trùng `sub` | `iss` khác, `sub` giống nhau | Không ánh xạ vào cùng người dùng nếu không có account linking có kiểm chứng |
| Hai tenant trùng `sub` | Tenant A/B có cùng chuỗi subject | Không truy cập chéo tenant |
| Token thuộc Client khác người dùng | `client_id=app-x`, `sub=user-y` | Không nhầm Client với user |
| Token service không có subject người dùng | `client_credentials`, `client_id` hợp lệ | Chỉ route service hợp lệ xử lý theo chính sách riêng |
| Đúng `sub` nhưng sai audience | Token cấp cho API khác | RS từ chối token |
| Đúng `sub`, đúng audience nhưng thiếu scope | Không có `orders.write` | RS không cho phép thao tác ghi |
| Đúng `sub`, scope hợp lệ nhưng không sở hữu bản ghi | User A gọi đơn hàng của user B | RS từ chối truy cập đối tượng |
| Token bị thu hồi | AS trả `active:false` | RS từ chối, không tái dùng `sub` cache cũ |
| AS timeout và cache hết TTL | Không có metadata tin cậy còn hạn | Fail closed, báo lỗi dịch vụ phù hợp |
| `sub` khác nhau theo RS/issuer policy | AS trả subject pseudonymous theo ngữ cảnh | Cache/mapping không trộn metadata giữa RS |
| Tài khoản bị khóa sau khi token cấp | Status principal thay đổi | RS chặn theo chính sách và giới hạn trễ đã cam kết |
| Lộ dữ liệu qua log | Các request thành công/thất bại | Không log raw token, introspection body hoặc `sub` không cần thiết |

Khi kiểm thử, nên sử dụng **mock AS trả nhiều dạng introspection response** và bài tích hợp với AS thật để kiểm tra kiểu dữ liệu, tính tùy chọn của trường, ngữ nghĩa identity mapping, đặc quyền RS và tác động của cache. Test chỉ kiểm tra `sub` “có tồn tại” là chưa đủ.

## 17. Bài tập tình huống: hai tổ chức, một chuỗi subject

Giả sử nền tảng thương mại phục vụ hai tổ chức A và B. Cả hai dùng hệ thống định danh với chuỗi `sub="user-123"` trong hai namespace khác nhau. API `orders-api` có endpoint `GET /orders/{id}`.

**Thiết kế sai:**

```text
subject = introspection.sub
user = users.find_by_external_subject(subject)
return orders.find_by_id(orderId) if user exists
```

Thiết kế này vừa bỏ qua issuer/tenant, vừa không kiểm tra người dùng có quyền với `orderId` hay không. Token của người dùng ở tổ chức B có thể bị ánh xạ nhầm tới tài khoản của tổ chức A.

**Hướng giải quyết:**

1. Xác minh `active`, issuer, audience, thời hạn và scope từ metadata tin cậy.
2. Xác định tenant đã được xác minh qua hợp đồng AS/RS và tuyến API.
3. Ánh xạ `(issuer, tenant, sub)` tới principal nội bộ tương ứng, khi tenant là một phần namespace thực tế.
4. Kiểm tra trạng thái principal, tư cách trong tổ chức và quyền đọc đơn hàng cụ thể.
5. Không lấy subject/tenant từ header tùy ý làm nguồn danh tính.
6. Kiểm thử cùng `sub` giữa hai issuer, giữa hai tenant và sau sự kiện thu hồi quyền.

Điểm mấu chốt không phải “thêm càng nhiều trường vào cache key càng tốt”, mà là **mỗi định danh phải được hiểu và xác minh trong đúng namespace và đúng chính sách**.

## 18. Câu hỏi tự kiểm tra

1. Theo RFC 7662, `sub` có bắt buộc trong mọi introspection response không? Trường nào là bắt buộc?
2. `sub` khác gì với `client_id`, `username`, `aud` và `scope`?
3. Vì sao `sub` của access token dùng `client_credentials` không nhất thiết chỉ tới một người dùng?
4. Hai AS cùng trả `sub="user-123"` có chắc đang nói về cùng một người không?
5. Khi nào một route có thể xem `sub` là dữ liệu bắt buộc dù RFC 7662 định nghĩa nó là trường tùy chọn?
6. Vì sao không nên fallback `sub || client_id` trong route yêu cầu chủ thể người dùng?
7. Opaque token không chứa PII có giúp loại bỏ toàn bộ rủi ro lộ `sub` qua introspection không?
8. Vì sao RS vẫn phải kiểm tra scope, audience và quyền bản ghi khi đã có `active:true` cùng `sub`?
9. Nếu AS thu hồi token, liệu cached `sub` có thể chứng minh token đó vẫn được dùng không?
10. `sub` của ID token OIDC và `sub` của introspection có được mặc định liên kết ở mọi AS không?
11. Cache introspection chia sẻ giữa nhiều RS/tenant có thể gây lỗi gì khi xử lý `sub`?
12. Khi không thể liên hệ AS và cache đã hết TTL, RS nên xử lý request có subject từng được nhìn thấy thế nào?

**Ghi nhớ:** Trong **OAuth 2.0 Token Introspection (RFC 7662)**, **`sub` là trường tùy chọn mô tả chủ thể của token**, không phải email, `client_id` hay bằng chứng độc lập cho quyền truy cập. Resource Server chỉ sử dụng `sub` từ **metadata đã xác minh**, trong **namespace issuer/tenant đúng hợp đồng**, và luôn kiểm tra **`active`, scope, audience, thời hạn, trạng thái thu hồi và quyền trên tài nguyên cụ thể**. Với opaque token, introspection giúp RS nhận đúng metadata, nhưng metadata có thể nhạy cảm, cache có thể cũ và lỗi AS không bao giờ là lý do để tự cấp quyền.
