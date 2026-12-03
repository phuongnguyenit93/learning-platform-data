# Identity propagation qua service

Trong một hệ thống có nhiều service, xác thực ở API Gateway mới trả lời được câu hỏi **ai đã gửi yêu cầu vào hệ thống**. Khi yêu cầu đi tiếp từ service A sang service B, hệ thống còn phải chứng minh **service nào đang gọi**, **đang hành động thay cho người dùng nào**, **được ủy quyền làm gì** và **bằng chứng đó có dành cho service B hay không**. Thiết kế truyền danh tính (*identity propagation*) giải quyết các câu hỏi này tại từng ranh giới tin cậy.

Đây là một phần của **Identity design** trong thiết kế an toàn: áp dụng đặc quyền tối thiểu, mặc định từ chối, phòng vệ chiều sâu và xác định rõ ranh giới tin cậy. Một token hoặc header được chuyển tiếp thuận tiện nhưng không được kiểm chứng đúng cách có thể biến service trung gian thành điểm leo thang đặc quyền.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt danh tính **người dùng** (*user identity*), danh tính **workload/service** (*service identity*) và **ngữ cảnh truy vết** (*trace context*) trong một yêu cầu xuyên service.
- Chọn cách chuyển tiếp chứng cứ xác thực phù hợp: access token đúng đối tượng nhận, OAuth 2.0 Token Exchange, danh tính máy qua mTLS hoặc client credentials; nhận biết giới hạn của từng cách.
- Thiết kế kiểm tra xác thực và phân quyền tại mỗi service, kể cả kiểm tra tài nguyên thuộc tenant hoặc người dùng nào.
- Phát hiện các lỗi thường gặp như tin header do client tự khai, chuyển tiếp ID token, sử dụng token sai `audience`, và cấp quyền cho người dùng chỉ vì service gọi đã được xác thực.
- Xử lý luồng bất đồng bộ, lỗi xác thực và ghi log mà không làm lộ token hay thông tin nhạy cảm.

## 1. Một yêu cầu có nhiều lớp danh tính

Giả sử người dùng **Lan** của tenant `acme` đặt hàng qua ứng dụng web:

1. Ứng dụng gửi yêu cầu tới API Gateway/BFF.
2. `orders-api` nhận yêu cầu tạo đơn hàng.
3. `orders-api` gọi `inventory-api` để kiểm tra hàng tồn.
4. `inventory-api` phải biết yêu cầu này có thực sự được phép xem hàng tồn cho tenant `acme` hay không.

Trong bước 3 có ít nhất ba loại thông tin độc lập:

| Loại | Ví dụ | Trả lời câu hỏi | Nguồn tin cậy |
|---|---|---|---|
| Danh tính người dùng (*subject*) | `user:lan-42`, tenant `acme` | Hành động này thay mặt ai? | Access token/phiên đã được IdP hoặc Authorization Server xác thực |
| Danh tính service (*actor/workload*) | `orders-api` | Service nào đang gọi `inventory-api`? | mTLS, workload identity, hoặc client authentication được kiểm chứng |
| Ngữ cảnh vận hành | `traceparent`, `request_id` | Các bước nào thuộc cùng một lượt xử lý? | Hệ thống truy vết; **không** thay thế bằng chứng xác thực |

**Danh tính không tự đồng nghĩa với quyền.** Dù Lan đã đăng nhập và `orders-api` là service hợp lệ, `inventory-api` vẫn phải kiểm tra quyền `inventory.read` và quyền truy cập bản ghi thuộc tenant `acme`. Điều kiện “service A tin cậy” không có nghĩa service A được phép làm mọi việc nhân danh mọi người dùng.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant G as Gateway / BFF
    participant A as orders-api
    participant AS as Authorization Server
    participant B as inventory-api
    U->>G: Đăng nhập, yêu cầu tạo đơn
    G->>G: Kiểm tra phiên hoặc access token
    G->>A: Access token dành cho orders-api
    A->>A: Kiểm tra token, scope, tenant và nghiệp vụ
    A->>AS: Đổi token cho inventory-api; xác thực actor
    AS->>AS: Kiểm tra quyền ủy quyền và chính sách
    AS-->>A: Access token ngắn hạn, aud=inventory-api
    A->>B: Bearer token dành cho B qua TLS
    B->>B: Kiểm tra issuer, audience, expiry, scope, tenant
    B-->>A: Dữ liệu được phép truy cập
    A-->>G: Kết quả tạo đơn
    G-->>U: Phản hồi
```

Sơ đồ minh họa một kiến trúc dùng **token exchange**. Điểm chính là mỗi service tiếp nhận một bằng chứng phù hợp với chính nó và tự chịu trách nhiệm kiểm tra. Các bước cấp phát token phụ thuộc Authorization Server hỗ trợ loại ủy quyền nào.

## 2. Ranh giới tin cậy: thông tin nào được mang qua?

Một ranh giới tin cậy xuất hiện khi dữ liệu đi từ trình duyệt vào Gateway, từ Gateway sang `orders-api`, hoặc từ `orders-api` sang `inventory-api`. Cổng mạng nội bộ, service mesh hoặc một header quen thuộc **không tự làm cho dữ liệu đáng tin**.

Các nguyên tắc cần duy trì:

1. **Xác thực tại điểm nhận**: mỗi API kiểm tra bằng chứng xác thực đúng issuer và đúng `audience` của mình. Gateway có thể kiểm tra đầu vào, nhưng không thay phần kiểm tra tại service đích.
2. **Ràng buộc danh tính với đối tượng nhận**: token cấp cho `orders-api` không mặc nhiên hợp lệ ở `inventory-api`. Điều này giảm khả năng một token bị lộ được dùng ở nhiều nơi.
3. **Phân quyền tại tài nguyên**: `scope` hoặc `role` là điều kiện cần tùy chính sách, chưa đủ để bỏ qua kiểm tra chủ sở hữu, tenant, trạng thái đơn hàng hoặc quan hệ dữ liệu.
4. **Đặc quyền tối thiểu**: một tác vụ chỉ nhận quyền, thời hạn và phạm vi cần thiết. Service đích không cấp đặc quyền mới chỉ dựa trên lời khai của service trung gian.
5. **Thất bại theo hướng an toàn**: thiếu token, chữ ký sai, sai đối tượng nhận hoặc không xác định được quyền → từ chối; không chuyển sang chế độ “tin header” để tiếp tục.

### Không dùng header tự khai làm danh tính

Một request giả mạo có thể gửi:

```http
GET /inventory/items/sku-12 HTTP/1.1
Host: inventory.internal
X-User-Id: admin
X-Tenant-Id: other-tenant
X-User-Roles: inventory-admin
```

Nếu `inventory-api` chỉ tin `X-User-Id`, `X-Tenant-Id` hoặc `X-User-Roles`, kẻ gọi có thể tự nâng quyền. Việc Gateway xóa rồi tái tạo header ở một số hệ thống chỉ an toàn khi **mọi đường vào** được khống chế, request được xác thực, kết nối Gateway → service được ràng buộc danh tính và service không thể bị gọi qua đường vòng. Mô hình này phụ thuộc chặt vào triển khai hạ tầng và dễ tạo sai sót khi mở thêm endpoint.

Ưu tiên bằng chứng có thể xác minh ở service nhận, chẳng hạn access token đúng `audience`, kết hợp xác thực workload qua mTLS. Nếu kiến trúc bắt buộc dùng header do proxy chèn, cần giới hạn nguồn nhận ở một proxy đã xác thực, loại bỏ header từ phía client và kiểm soát toàn bộ đường đi; **header không phải bằng chứng độc lập**.

## 3. Các cách truyền danh tính thường gặp

| Cách | Phù hợp khi | Điểm cần kiểm soát |
|---|---|---|
| Chuyển tiếp access token gốc | Token được cấp hợp lệ cho chính API nhận hoặc được thiết kế rõ cho nhiều resource | `audience` tại từng API; token mang quyền quá rộng sẽ tăng thiệt hại khi lộ |
| **OAuth 2.0 Token Exchange** (RFC 8693) | Service A cần gọi B nhân danh người dùng mà vẫn giới hạn token cho B | Authorization Server phải xác thực actor, cho phép quan hệ ủy quyền và phát token mới đúng `audience`/scope |
| **Client credentials / workload identity** | Tác vụ service-to-service không có người dùng cuối, như đồng bộ định kỳ | Quyền của workload; không bịa một người dùng để hợp thức hóa lệnh |
| **mTLS / SPIFFE-based workload identity** | Cần xác thực định danh workload trên kết nối hoặc qua service mesh | Xác thực peer, danh tính workload và chính sách cho từng service; mTLS không tự chứng minh quyền của người dùng cuối |
| Header ngữ cảnh tin cậy do proxy cung cấp | Hạ tầng có ranh giới proxy được kiểm soát rất chặt | Chặn đường vòng, strip header bên ngoài, kiểm chứng proxy, không dựa vào header nếu chưa có bảo đảm nguồn |

### 3.1. Access token, ID token và refresh token khác nhau

- **Access token** dùng để gọi API được chỉ định. API kiểm tra các ràng buộc như `issuer`, `audience`, thời hạn và quyền truy cập. Token có thể là JWT tự kiểm chứng hoặc token opaque cần introspection.
- **ID token** trong OpenID Connect chủ yếu cung cấp thông tin xác thực đăng nhập **cho client**. ID token có `aud` dành cho client, vì vậy không được dùng thay access token để gọi microservice.
- **Refresh token** phục vụ lấy access token mới tại client được phép sử dụng. Không truyền refresh token qua chuỗi microservice và không lưu trong log, message queue hay URL.

Không được tin JWT chỉ vì giải mã ra JSON hợp lệ. Trước khi dùng bất cứ claim nào, service phải kiểm tra chữ ký bằng khóa tin cậy và toàn bộ chính sách chấp nhận token; “decode” không phải “verify”.

### 3.2. Token exchange cho lời gọi nhân danh người dùng

OAuth 2.0 Token Exchange (RFC 8693) cho phép client gửi một security token tới Authorization Server và xin token mới phù hợp với một mục tiêu cụ thể. Ví dụ, `orders-api` xin token có `audience=inventory-api` và `scope=inventory.read` dựa trên access token của Lan.

Ví dụ HTTP rút gọn (giá trị được thay bằng placeholder, chỉ gửi qua HTTPS):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.internal
Authorization: Basic <client-authentication-for-orders-api>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<access-token-for-orders-api>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=inventory-api&
scope=inventory.read
```

Authorization Server cần kiểm tra đồng thời token đầu vào, danh tính `orders-api`, chính sách có cho phép `orders-api` đổi token nhân danh Lan và phạm vi quyền tối đa được cấp. Tham số và phương thức xác thực client thực tế phụ thuộc nhà cung cấp; ví dụ trên mô tả luồng chuẩn, không phải endpoint có sẵn ở mọi hệ thống.

Phản hồi minh họa:

```json
{
  "access_token": "<short-lived-token-for-inventory-api>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.read"
}
```

Nếu token mới ở dạng JWT, payload sau đây là **một ví dụ do Authorization Server phát hành**, không phải JSON mà service tự tạo để cấp quyền:

```json
{
  "iss": "https://auth.example.internal/",
  "sub": "user:lan-42",
  "aud": "inventory-api",
  "scope": "inventory.read",
  "tenant_id": "acme",
  "act": { "sub": "service:orders-api" },
  "iat": 1796271000,
  "exp": 1796271300
}
```

Ở đây `sub` là người dùng được đại diện; `act` thể hiện bên thực hiện hành động nếu Authorization Server hỗ trợ và phát hành claim đó. Không phải mọi hệ thống token exchange đều trả cùng tập claim, và service nhận chỉ được sử dụng các claim mà issuer đáng tin, hợp đồng token và chính sách của nó quy định. Service B không tự coi `act` là bằng chứng xác thực workload nếu chưa kiểm tra nguồn token và ràng buộc liên quan.

**Quy tắc then chốt:** đổi token phải **thu hẹp hoặc giữ trong giới hạn ủy quyền được phép**, không biến token quyền thấp thành quyền cao. Cần giới hạn service nào có quyền đổi token, token nguồn nào được phép đổi, resource đích, tenant và scope có thể xin.

### 3.3. Danh tính service không có người dùng cuối

Với tác vụ như `reconciliation-worker` đồng bộ tồn kho vào ban đêm, không có request từ Lan. Khi đó worker dùng workload identity hoặc OAuth client credentials để lấy token riêng cho `inventory-api` theo chính sách service. `sub` hoặc `client_id` biểu thị service theo hợp đồng phát hành token; không tự gán `sub=user:admin`.

Một số thao tác nhạy cảm cần **cả hai điều kiện**: kết nối đến từ workload được phép *và* yêu cầu mang ngữ cảnh ủy quyền người dùng hợp lệ. Đây là hai lớp kiểm soát bổ sung, không thể lấy một lớp thay cho lớp còn lại.

## 4. Quy trình kiểm tra tại mỗi service

Giả sử `inventory-api` nhận `GET /items/sku-12?tenant=acme`. Hãy kiểm tra theo thứ tự:

1. **Nguồn và định dạng**: token có mặt ở vị trí đã quy định, không nhận token từ query string; xác định JWT hay opaque theo hợp đồng.
2. **Tính hợp lệ mật mã và nguồn phát hành**: với JWT, kiểm tra chữ ký, thuật toán được cho phép, khóa ký từ issuer được cấu hình và claim `iss`. Không chấp nhận `alg=none`, không tin `jku`/`kid` dẫn tới nguồn khóa tùy ý do token chỉ định. Với opaque token, dùng introspection tới Authorization Server tin cậy và kiểm tra trạng thái token.
3. **Ràng buộc thời gian và người nhận**: kiểm tra `exp`, `nbf` nếu có, sai lệch đồng hồ hợp lý và `aud=inventory-api`. Với token profile yêu cầu loại token, kiểm tra cả loại token phù hợp.
4. **Quyền hành động**: kiểm tra `scope=inventory.read` hoặc permission phù hợp; nếu có actor/service policy thì kiểm tra service gọi có được phép thực hiện hành động này.
5. **Quyền tài nguyên**: so sánh tenant đã xác thực trong token/ngữ cảnh tin cậy với tenant của bản ghi; nếu cần kiểm tra chủ sở hữu, trạng thái đơn, quan hệ khách hàng hoặc chính sách ABAC/RBAC tương ứng.
6. **Ràng buộc kênh**: nếu hệ thống dùng mTLS hoặc sender-constrained token, kiểm chứng peer/certificate hoặc bằng chứng sở hữu khóa đúng như chính sách.
7. **Tạo principal nội bộ**: sau khi xác minh, xây đối tượng principal bất biến dùng cho authorization và audit; không đọc lại `X-User-Id` bên ngoài để ghi đè.

Ví dụ mã giả TypeScript để nhấn mạnh thứ tự tin cậy:

```typescript
// Mã giả: verifyAccessToken, exchangeToken và authorizeResource
// là các thành phần bảo mật cần được triển khai/cấu hình đúng.
async function getInventoryItem(request) {
  const bearer = requireBearerToken(request.headers.authorization);
  const principal = await verifyAccessToken(bearer, {
    trustedIssuer: "https://auth.example.internal/",
    expectedAudience: "inventory-api",
    requiredScope: "inventory.read"
  });

  const item = await inventoryRepository.find(request.params.sku);
  if (!item) return http404();

  // Tenant lấy từ token đã xác thực, không lấy làm bằng chứng
  // từ request query hoặc header do caller tự điền.
  if (principal.tenantId !== item.tenantId) {
    return http403();
  }

  await authorizeResource(principal, "read", item);
  audit("inventory.read", {
    subjectId: principal.subjectId,
    actorId: principal.actorId,
    itemId: item.id,
    decision: "allowed"
  });
  return http200(item);
}
```

Lấy `tenant` từ query string chỉ để chọn dữ liệu có thể đọc; việc query trùng tenant không tự cấp quyền. Thực tế nên đưa điều kiện tenant vào câu truy vấn dữ liệu để giảm nguy cơ lỗi kiểm tra ở tầng ứng dụng, ví dụ chỉ truy vấn bản ghi có `tenant_id` bằng giá trị của principal đã được xác thực.

Phía `orders-api`, dịch vụ gọi chỉ đưa token mới cho `inventory-api`:

```typescript
async function callInventory(userAccessToken, sku) {
  // Authorization Server xác thực orders-api và kiểm tra chính sách
  // trước khi cấp token đại diện cho user tới inventory-api.
  const delegatedToken = await authorizationServer.exchangeToken({
    subjectToken: userAccessToken,
    audience: "inventory-api",
    scope: ["inventory.read"]
  });

  return httpClient.get("https://inventory.internal/items/" + encodeURIComponent(sku), {
    headers: {
      Authorization: "Bearer " + delegatedToken.accessToken,
      traceparent: currentTraceContext()
    },
    tls: trustedServiceConnection
  });
}
```

Đoạn này là **mã giả kiến trúc**, không phải thư viện có thể sao chép chạy ngay. Trong triển khai, client cần giới hạn thời gian gọi, xử lý kết nối và chứng chỉ, khóa bí mật, retry, xác thực của `orders-api` với Authorization Server, đồng thời không ghi log token. `traceparent` giúp liên kết log nhưng không tạo quyền truy cập.

## 5. Những tình huống dễ sai trong hệ phân tán

### 5.1. Confused deputy: service có quyền cao bị lợi dụng

`orders-api` có thể có quyền kỹ thuật rộng để truy cập dữ liệu tồn kho. Nếu `orders-api` cho phép người dùng truyền `tenant_id` tùy ý và gọi B bằng token service đặc quyền cao, người dùng tenant A có thể khiến service truy xuất dữ liệu tenant B.

Biện pháp:

- Ràng buộc tenant và quyền theo principal đã xác thực trước khi gọi downstream.
- Ưu tiên token ủy quyền bị giới hạn về audience, scope và tenant nếu Authorization Server/policy hỗ trợ.
- Service B kiểm tra quyền với **tài nguyên thực**, không chỉ tin service A hoặc scope tổng quát.
- Không để các endpoint nội bộ mặc định bỏ qua xác thực vì “chỉ có service khác gọi”.

### 5.2. Chuỗi A → B → C

Token cho B không mặc nhiên được chuyển tiếp sang C. Khi B phải gọi C, B cần nhận token phù hợp với C theo chính sách đã cấp. Một chuỗi ủy quyền cần xác định nơi phát sinh chủ thể, actor nào đang hành động và giới hạn quyền ở mỗi bước; tránh “mượn” token service mạnh hơn để vượt quyền của người dùng.

### 5.3. Gọi bất đồng bộ qua queue hoặc event bus

Một message có thể được xử lý sau khi token gốc hết hạn hoặc người dùng bị thu hồi quyền. **Không lưu access token/refresh token của người dùng vào hàng đợi để tái sử dụng**. Thay vào đó:

- Lưu thông tin kiểm toán tối thiểu: `subject_id`, `tenant_id`, `initiated_at`, `correlation_id` và mã nghiệp vụ; giới hạn PII.
- Định nghĩa rõ nghiệp vụ chạy theo **quyền tại thời điểm khởi tạo** hay **quyền tại thời điểm thực thi**. Với thao tác nhạy cảm, thường cần kiểm tra lại trạng thái quyền và tài nguyên khi thực thi.
- Worker xác thực bằng danh tính workload riêng. Nếu phải thực hiện thay mặt người dùng, dùng cơ chế ủy quyền nền được thiết kế riêng (grant/job token có phạm vi, hạn dùng và chống replay theo chính sách), thay vì chế tạo token người dùng từ trường message.
- Ký/xác thực nguồn message nếu mô hình đe dọa yêu cầu; bảo vệ quyền publish/consume và xử lý idempotency.

### 5.4. Caching, retry và thu hồi quyền

Token ngắn hạn làm giảm thời gian bị lạm dụng khi lộ, nhưng một JWT đã phát hành có thể còn hiệu lực đến khi hết hạn tùy cơ chế thu hồi. Hệ thống cần quyết định khi nào phải introspect, kiểm tra trạng thái tài khoản hoặc có cơ chế thu hồi khác. Nếu cache token đổi hoặc quyết định phân quyền, cache key phải phân biệt chủ thể, tenant, audience, scope và thời gian hiệu lực; không chia sẻ token giữa hai người dùng.

Không tự động retry một yêu cầu thay đổi dữ liệu mà không xem xét idempotency. Nếu Authorization Server không sẵn sàng và không thể xác minh hoặc cấp token hợp lệ, trả lỗi an toàn; không âm thầm bỏ qua kiểm tra.

## 6. Tổ chức lỗi và khả năng quan sát

| Tình huống | Phản hồi thường dùng | Cách xử lý an toàn |
|---|---|---|
| Không có token, token không hợp lệ hoặc hết hạn | `401 Unauthorized` | Từ chối; gửi challenge phù hợp nếu API dùng Bearer |
| Token hợp lệ nhưng thiếu scope hoặc không được phép truy cập tài nguyên | `403 Forbidden` | Từ chối, không nâng quyền tự động |
| Authorization Server/token exchange không khả dụng | `502/503` tại tầng tích hợp tùy kiến trúc | Không đổi sang tin header, không cấp token giả |
| Tài nguyên không tồn tại hoặc cần tránh lộ sự tồn tại tài nguyên ngoài quyền | `404 Not Found` tùy chính sách | Duy trì cách trả lỗi nhất quán, không rò rỉ thông tin tenant khác |

Log và trace nên ghi nhận **ai** (subject ID), **service nào** (actor/workload ID), **đã quyết định gì**, **resource nào**, **tenant nào**, **correlation/trace ID nào** và lý do từ chối ở mức an toàn. Không ghi access token, refresh token, cookie phiên, header `Authorization`, bí mật của client hoặc JWT đầy đủ; kiểm soát quyền đọc log và thời gian lưu.

Một luồng điều tra sự cố có thể nối `trace_id` từ Gateway → A → B nhưng vẫn phân biệt `trace_id` (liên kết xử lý) với `sub`/`act` (danh tính đã xác thực) và quyết định authorization (quyền với tài nguyên).

## 7. Bài tập thiết kế và trường hợp kiểm thử

**Bài toán:** Tenant `acme` và `globex` dùng chung nền tảng. Người dùng Lan thuộc `acme` có `orders.create` nhưng không có `inventory.admin`. `orders-api` cần đọc hàng tồn để chốt đơn. Một request do Lan gửi kèm `X-Tenant-Id: globex` và `X-User-Roles: admin`. Thiết kế nào phù hợp?

Một phương án an toàn:

1. Gateway xác thực phiên của Lan; `orders-api` xác minh access token được cấp cho mình và quyền tạo đơn. Các header tự khai không được dùng làm principal.
2. `orders-api` dùng quan hệ ủy quyền hợp lệ để xin access token mới cho `inventory-api` với `inventory.read`, tenant của Lan và thời hạn ngắn.
3. `inventory-api` xác thực token cho chính mình, kiểm tra quyền đọc và tenant của bản ghi; nếu request cố đọc bản ghi `globex`, từ chối.
4. Service-to-service dùng TLS và xác thực workload theo chính sách; log quyết định theo subject, actor và trace ID mà không ghi token.

Các ca kiểm thử thiết kế nên bao gồm:

| Ca | Kích thích | Kỳ vọng |
|---|---|---|
| Sai người nhận | Token `aud=orders-api` đưa trực tiếp tới `inventory-api` | B từ chối |
| Header giả mạo | `X-User-Roles: admin` khi token chỉ có quyền đọc | Không được nâng quyền |
| Vượt tenant | Token tenant `acme` truy vấn bản ghi `globex` | B từ chối dù token còn hạn |
| Thiếu scope | Token hợp lệ không có `inventory.read` | B từ chối |
| Hết hạn/chữ ký sai | Token hết hạn hoặc JWT bị sửa payload | B từ chối |
| Workload sai | Service lạ xin token exchange cho người dùng | Authorization Server từ chối |
| Token lộ | Token cho B bị thử sử dụng ở C | C từ chối do sai audience |
| Queue chậm | Job chạy sau khi token đăng nhập hết hạn | Job theo cơ chế ủy quyền nền riêng, không tái dùng token cũ |

### Checklist trước khi triển khai

- [ ] Có sơ đồ ai gọi ai và ranh giới tin cậy ở từng bước.
- [ ] Đã phân biệt subject (người dùng), actor/workload (service) và trace context.
- [ ] Mỗi API chỉ nhận token từ issuer được cấu hình, đúng audience, thời hạn và quyền.
- [ ] Chính sách token exchange hoặc client credentials chỉ cấp đúng quyền cần thiết.
- [ ] Có kiểm tra quyền trên bản ghi/tenant tại service sở hữu tài nguyên.
- [ ] Không tin header do client tự khai, không dùng ID token/refresh token để gọi API.
- [ ] Có chính sách xử lý token hết hạn, thu hồi quyền, cache, lỗi cấp token và job bất đồng bộ.
- [ ] Audit đủ khả năng lần theo hành động mà không lộ token, thông tin đăng nhập hay dữ liệu nhạy cảm.

## Ghi nhớ

Identity propagation là **truyền bằng chứng danh tính có thể xác minh và giữ đúng giới hạn ủy quyền** qua các service, không chỉ sao chép `user_id` hay chuyển tiếp token tùy ý. Với một lời gọi nhân danh người dùng, service đích cần trả lời riêng bốn câu: *token có hợp lệ và dành cho tôi không; chủ thể/actor là ai; hành động này được phép không; tài nguyên cụ thể có nằm trong phạm vi được phép không?* Duy trì các kiểm tra đó tại mỗi ranh giới giúp giảm bề mặt tấn công và tránh việc một service trung gian vô tình trở thành nguồn cấp đặc quyền.
