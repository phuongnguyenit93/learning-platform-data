# Token reference trong OAuth 2.0

> **Chương:** Tổng quan opaque token  
> **Trọng tâm:** Token reference là gì, cách nó liên kết với trạng thái ở Authorization Server và cách Resource Server kiểm tra quyền truy cập an toàn.

## 1. Token reference là gì?

Trong OAuth 2.0, **access token** đại diện cho quyền mà Authorization Server (AS) cấp cho một client để truy cập tài nguyên được bảo vệ. OAuth 2.0 không bắt buộc access token phải có định dạng JWT hay một cấu trúc cụ thể. Đối với client, giá trị access token cần được xem là một chuỗi **opaque**: client nhận token, giữ an toàn và gửi nó đến Resource Server (RS), không tự giải mã hoặc suy luận quyền từ các ký tự của token.

**Reference token** là một cách triển khai access token: giá trị mà client cầm chỉ đóng vai trò **khóa tham chiếu bí mật (handle)** đến trạng thái cấp quyền do AS quản lý. Bản thân giá trị token không cần chứa `sub`, `scope`, `aud`, thời điểm hết hạn hay bất kỳ claim nào có thể đọc trực tiếp. Khi cần xác minh, hệ thống tra cứu thông tin liên kết với handle đó thông qua AS, thường bằng **OAuth 2.0 Token Introspection** (RFC 7662).

Ví dụ giả định:

```text
Client nhận:     access_token = "rft_Jq7sP9..."       (chuỗi không có ý nghĩa tự thân)
Authorization Server lưu:
  lookup_key     = HMAC-SHA256(access_token, secret_key)
  subject        = user-42
  client_id      = storefront-web
  audience       = https://api.example.com/orders
  scopes         = orders:read
  expires_at     = 2030-01-01T11:00:00Z
  revoked_at     = null
```

`rft_` chỉ là tiền tố minh họa để thuận tiện quan sát; nó **không** tạo ra tính an toàn. Tính an toàn đến từ việc token khó đoán, được bảo vệ khi lưu và truyền, cùng với việc AS và RS xác thực đúng trạng thái và quyền sử dụng.

Một số phân biệt rất dễ nhầm:

- **Opaque** mô tả cách bên nhận cần đối xử với nội dung token: không dựa vào cấu trúc bên trong. **Reference** mô tả cách triển khai: dùng giá trị token để tìm metadata/trạng thái do AS giữ. Trong thực tế, reference access token thường là chuỗi opaque ngẫu nhiên; không phải cứ gọi một chuỗi là opaque thì chắc chắn có một bản ghi cơ sở dữ liệu tương ứng.
- **JWT** là định dạng token có cấu trúc gồm header, payload và chữ ký hoặc cơ chế bảo vệ tương ứng. JWT access token thường cho phép RS xác minh tại chỗ bằng khóa của issuer. Reference token thường cần tra cứu từ xa. Cả hai đều có thể là access token trong OAuth 2.0.
- **Bearer** nói về cách sử dụng: bên nào nắm được token thì có thể trình token để yêu cầu truy cập, trừ các ràng buộc bổ sung. Bearer/DPoP/mTLS và reference/JWT thuộc các chiều thiết kế khác nhau.
- **`jti`** là mã định danh token có thể nằm trong JWT hay metadata; `jti` tự nó không đồng nghĩa với chuỗi reference token mà client sử dụng.

### Khi nào nên nghĩ đến reference token?

Ví dụ hệ thống gồm một AS tập trung và ba API `orders`, `payments`, `inventory`. Tài khoản bị khóa hoặc một phiên đăng nhập bị thu hồi giữa thời hạn token. Nếu các API luôn hỏi AS về trạng thái hiện tại, AS có thể phản ánh quyết định thu hồi mà không phải chờ JWT tự hết hạn. Đổi lại, mỗi API phụ thuộc vào độ sẵn sàng, độ trễ và chính sách cache của bước kiểm tra từ xa. Đây là sự đánh đổi cốt lõi khi chọn reference token.

## 2. Các thành phần và vòng đời

| Thành phần | Trách nhiệm |
| --- | --- |
| **Client** | Xin access token theo luồng OAuth phù hợp, bảo vệ token và gửi đến API. Không đọc hoặc chỉnh sửa nội dung token. |
| **Authorization Server (AS)** | Cấp token, quản lý trạng thái cấp quyền, thời hạn, scope, audience, thu hồi và cung cấp endpoint introspection có kiểm soát truy cập. |
| **Token store** | Lưu ánh xạ từ định danh tra cứu của token đến metadata và trạng thái. Có thể là cơ sở dữ liệu hoặc hạ tầng lưu trữ khác do AS quản lý. |
| **Resource Server (RS)** | Nhận token, gọi AS để xác định hiệu lực khi cần, rồi **tự** kiểm tra token có phù hợp API, thao tác và chính sách nghiệp vụ hay không. |

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant TS as Token store
    participant RS as Resource Server (Orders API)

    C->>AS: Yêu cầu access token theo OAuth grant
    AS->>TS: Lưu định danh tra cứu và thông tin cấp quyền
    AS-->>C: access_token = opaque handle, token_type = Bearer
    C->>RS: GET /orders, Authorization: Bearer <token>
    RS->>AS: POST /introspect (RS tự xác thực)
    AS->>TS: Tra cứu, kiểm tra hạn và thu hồi
    TS-->>AS: Metadata và trạng thái
    AS-->>RS: active, scope, aud, exp, ...
    RS->>RS: Kiểm tra audience, scope và quyền nghiệp vụ
    RS-->>C: 200 nếu hợp lệ; nếu không trả 401/403
```

Vòng đời điển hình:

1. **Cấp phát:** AS xử lý OAuth grant và kiểm tra quyền được cấp; tạo một giá trị token bí mật đủ khó đoán, gắn nó với metadata và thời hạn.
2. **Sử dụng:** client gửi access token trong `Authorization: Bearer ...` qua HTTPS đến RS dự kiến.
3. **Kiểm tra:** RS được AS cho phép introspect, hoặc sử dụng thông tin introspection đang được cache hợp lệ theo chính sách của hệ thống.
4. **Phân quyền:** RS xác nhận token dành cho chính tài nguyên này và có quyền thực hiện thao tác cụ thể; sau đó mới áp dụng các quy tắc nghiệp vụ như quyền sở hữu đơn hàng.
5. **Hết hạn hoặc thu hồi:** AS đánh dấu token không còn hoạt động; các lần introspection tiếp theo phản ánh trạng thái mới. Nếu RS dùng cache, hiệu lực thu hồi có thể bị trễ đến lúc cache hết hạn hoặc được vô hiệu hóa chủ động.

### Metadata cần giữ ở AS

Một thiết kế token store có thể có các trường sau (đây là **mô hình minh họa**, không phải schema bắt buộc của OAuth):

| Trường | Vai trò |
| --- | --- |
| `token_lookup_hash` | Dấu vết tra cứu được tính từ handle; tránh lưu access token thô khi không cần thiết. |
| `subject_id` | Danh tính người dùng hoặc chủ thể được đại diện nếu grant có chủ thể tương ứng. Với client credentials, có thể không có người dùng cuối. |
| `client_id` | Client đã được cấp token. |
| `audiences` | Resource Server/API được phép chấp nhận token. |
| `scopes` | Tập quyền được cấp, ví dụ `orders:read`, `orders:write`. |
| `issued_at`, `not_before`, `expires_at` | Mốc phát hành, bắt đầu hiệu lực (nếu có) và hết hạn. |
| `revoked_at`, `grant_id` | Trạng thái thu hồi và liên kết đến phiên/grant để hỗ trợ thu hồi theo chính sách. |
| `binding` (nếu có) | Dữ liệu ràng buộc token với khóa/chứng chỉ cho mTLS hoặc DPoP, cần kiểm tra tương ứng khi sử dụng. |

Vì token reference có thể được dùng như mật khẩu tạm thời, AS nên tạo handle bằng **bộ sinh số ngẫu nhiên mật mã (CSPRNG)**. Ví dụ 32 byte ngẫu nhiên (256 bit) mã hóa `base64url` là một lựa chọn triển khai có biên an toàn lớn; con số này là khuyến nghị thiết kế, không phải kích thước bắt buộc cho mọi OAuth token. Không tạo token bằng số thứ tự cơ sở dữ liệu, timestamp, tên người dùng hoặc chuỗi có thể dự đoán.

Để giảm thiểu hậu quả rò rỉ kho lưu trữ, AS có thể chỉ lưu `HMAC-SHA-256(token, lookupKey)` làm khóa tra cứu, rồi tính lại giá trị này khi introspect. Khóa HMAC cần được bảo vệ và có chiến lược luân chuyển; không log token thô hoặc nhúng token vào URL. AS vẫn phải bảo vệ metadata và các bản sao lưu vì chúng thể hiện quyền truy cập của người dùng.

## 3. Resource Server xác minh qua introspection

[RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html) định nghĩa endpoint để RS hỏi AS về trạng thái và metadata của token. RS gửi **HTTP POST**, đặt token trong body dạng `application/x-www-form-urlencoded`, và xác thực với AS bằng cơ chế được hệ thống cho phép (ví dụ client authentication, mTLS hoặc cơ chế được AS hỗ trợ).

Yêu cầu minh họa dưới đây dùng tài khoản dịch vụ dành cho introspection. Các biến môi trường là giá trị bí mật do hệ thống cấu hình, **không** phải access token của người dùng:

```bash
curl --request POST 'https://auth.example.com/introspect' \
  --user "${INTROSPECTION_CLIENT_ID}:${INTROSPECTION_CLIENT_SECRET}" \
  --header 'Accept: application/json' \
  --data-urlencode 'token=<OPAQUE_ACCESS_TOKEN>' \
  --data-urlencode 'token_type_hint=access_token'
```

`token` là tham số bắt buộc; `token_type_hint` là gợi ý tùy chọn để AS tối ưu tra cứu, **không** phải chứng cứ token thuộc loại đó. Chỉ định địa chỉ introspection từ cấu hình tin cậy: tuyệt đối không lấy endpoint từ token hoặc một URL do client gửi. Kênh này cần HTTPS, kiểm tra chứng chỉ máy chủ và quyền truy cập riêng cho từng RS.

**Ví dụ phản hồi token đang hoạt động:**

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "storefront-web",
  "sub": "user-42",
  "scope": "orders:read orders:list",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "iat": 1893492000,
  "exp": 1893495600
}
```

Trong RFC 7662, trường **`active` là bắt buộc**; các trường metadata như `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, `iat` là tùy chọn theo triển khai. `scope` nếu có là chuỗi các scope phân cách bằng dấu cách; `exp` và `iat` là số giây Unix time. Do đó, RS cần thỏa thuận rõ với AS về các trường bắt buộc cho chính sách của mình. Nếu API yêu cầu audience nhưng introspection không cung cấp audience đáng tin cậy, API không được tự giả định token thuộc về mình.

**Ví dụ token đã hết hạn, bị thu hồi, không tồn tại hoặc RS không được phép biết trạng thái của token:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

HTTP `200` trong ví dụ **chỉ có nghĩa yêu cầu introspection được xử lý hợp lệ**, không đồng nghĩa access token có hiệu lực. Theo RFC 7662, AS không nên tiết lộ lý do token bất hoạt hay metadata của nó trong phản hồi `active: false`. Nếu RS dùng sai thông tin xác thực để gọi endpoint, AS có thể trả `401` cho **lệnh introspection**; đây là lỗi xác thực giữa các dịch vụ, khác với việc token của người dùng không hợp lệ.

### Ba tầng kiểm tra trước khi cho phép truy cập

Introspection trả lời token có đang hoạt động và cung cấp ngữ cảnh quyền; **`active: true` chưa đủ để thực hiện bất kỳ API nào**.

| Tầng | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Hiệu lực** | Token do AS tin cậy quản lý, đã đến thời điểm sử dụng, chưa hết hạn/thu hồi và đáp ứng các ràng buộc token? | `active === true`; `exp` vẫn còn trong tương lai; kiểm tra binding nếu dùng token ràng buộc. |
| **Đúng đích** | Token có được cấp cho chính RS này không? | `aud` chứa `https://api.example.com/orders`; `iss` phù hợp AS đã cấu hình khi claim này được cung cấp. |
| **Đúng quyền** | Scope và điều kiện nghiệp vụ có cho phép thao tác đang yêu cầu? | `orders:read` cho phép đọc theo chính sách, không cấp quyền `orders:write`; người dùng chỉ xem được đơn hàng của mình. |

Giả sử client giữ token có `scope = "orders:read"` và `aud = "https://api.example.com/orders"`:

- `GET /orders/123` trên Orders API: có thể được phép nếu token active, đúng audience **và** người dùng có quyền xem đơn `123`.
- `POST /orders`: bị từ chối vì thiếu `orders:write`, dù token vẫn active và đúng audience.
- `GET /payments/123` trên Payments API: bị từ chối vì token không dành cho audience của Payments API, kể cả có một scope trùng tên.

Trong ngữ cảnh OAuth bearer token, thông lệ theo [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html) là trả `401` cùng lỗi `invalid_token` khi token không hợp lệ, và `403` cùng lỗi `insufficient_scope` khi token hợp lệ nhưng thiếu scope. Các quy tắc nghiệp vụ có thể cần cách xử lý riêng để không tiết lộ tài nguyên của người khác.

### Ví dụ bộ lọc quyền ở Resource Server

Pseudocode JavaScript sau tập trung vào **quyết định phân quyền**, giả định hàm `introspectWithTimeout` đã được triển khai với HTTPS, xác thực RS và thời gian chờ hữu hạn:

```javascript
const EXPECTED_ISSUER = "https://auth.example.com";
const ORDERS_AUDIENCE = "https://api.example.com/orders";

async function checkReadOrders(authorizationHeader) {
  const match = /^Bearer ([A-Za-z0-9._~+\/-]+=*)$/.exec(
    authorizationHeader ?? ""
  );
  if (!match) return { status: 401, error: "invalid_token" };

  let tokenInfo;
  try {
    tokenInfo = await introspectWithTimeout(match[1]);
  } catch {
    // Mạng lỗi, timeout, HTTP lỗi hoặc dữ liệu introspection không tin cậy.
    return { status: 503, error: "authorization_service_unavailable" };
  }

  if (tokenInfo.active !== true) {
    return { status: 401, error: "invalid_token" };
  }

  const audiences = Array.isArray(tokenInfo.aud)
    ? tokenInfo.aud : [tokenInfo.aud];
  const now = Math.floor(Date.now() / 1000);

  if (
    tokenInfo.iss !== EXPECTED_ISSUER ||
    !audiences.includes(ORDERS_AUDIENCE) ||
    !Number.isFinite(tokenInfo.exp) || tokenInfo.exp <= now
  ) {
    return { status: 401, error: "invalid_token" };
  }

  const scopes = new Set((tokenInfo.scope ?? "").split(/\s+/).filter(Boolean));
  if (!scopes.has("orders:read")) {
    return { status: 403, error: "insufficient_scope" };
  }

  // Sau bước này vẫn phải kiểm tra quyền sở hữu đơn hàng.
  return { status: 200, principal: tokenInfo.sub ?? tokenInfo.client_id };
}
```

Đoạn này minh họa một **hợp đồng introspection chặt chẽ**: Orders API bắt buộc nhận đủ `iss`, `aud` và `exp`. Trong triển khai thực tế, RS cần xác nhận các trường này luôn được AS cấp, dùng thư viện/middleware xác thực phù hợp, kiểm tra tính ràng buộc DPoP/mTLS nếu có, và chỉ trả `200` sau khi xử lý nghiệp vụ thành công. Không lấy `sub` làm bằng chứng sở hữu tài nguyên nếu chưa tra cứu quyền tương ứng.

## 4. Scope, audience và ngữ cảnh cấp quyền

**Scope** mô tả quyền đã được AS cấp; **audience** xác định bên nhận token. Hai yếu tố trả lời những câu hỏi khác nhau: “được làm gì?” và “được làm ở đâu?”. Một token `orders:read` dành cho Orders API không tự nhiên hợp lệ ở Payments API.

Trong hệ thống nhiều API, nên xác định audience khi yêu cầu token, ví dụ với cơ chế [Resource Indicators for OAuth 2.0 (RFC 8707)](https://www.rfc-editor.org/rfc/rfc8707.html) khi AS hỗ trợ. Sau đó AS phát hành token với đúng đối tượng nhận, RS so khớp audience khi xác minh và chỉ diễn giải những scope thuộc chính sách của mình. Không tái sử dụng cùng một token rộng quyền cho mọi dịch vụ nếu có thể cấp token hẹp hơn.

**Một số tình huống dễ bỏ sót:**

1. `scope` được trả về dưới dạng **chuỗi**, không phải mảng JSON theo định nghĩa chuẩn RFC 7662; tách trên khoảng trắng và so khớp từng scope nguyên vẹn. `orders:read-all` không đồng nghĩa với `orders:read` trừ khi chính sách quy định rõ.
2. `active: true` không chứng minh người dùng còn quyền xem một đối tượng cụ thể trong ứng dụng; RS phải kiểm tra ACL, tenant, owner hoặc chính sách nghiệp vụ hiện tại.
3. Với luồng `client_credentials`, token có thể đại diện cho một ứng dụng/dịch vụ mà không có `sub` người dùng cuối; không thiết kế logic bắt buộc luôn có người dùng.
4. AS có thể giới hạn metadata mà từng RS được xem; cùng một token có thể mang những phản hồi introspection khác nhau tùy bên hỏi và chính sách quyền riêng tư.
5. Nếu dùng **sender-constrained token** (mTLS hoặc DPoP), RS phải kiểm tra bằng chứng sở hữu khóa/chứng chỉ theo cơ chế tương ứng; `active: true` riêng lẻ không thay cho bước kiểm tra này.

## 5. Thu hồi và caching: độ mới của trạng thái

Reference token thuận tiện khi AS cần quản lý trạng thái tập trung. Ví dụ quản trị viên thu hồi một access token do nghi ngờ bị lộ:

```text
10:00:00  AS cấp token, hết hạn lúc 10:30
10:01:00  RS introspect: active=true; cache kết quả 30 giây
10:01:05  AS thu hồi token
10:01:06  RS sử dụng cache cũ -> vẫn có thể chấp nhận token
10:01:30  Cache hết hạn, RS introspect lại -> active=false
```

Đây là lý do **khả năng thu hồi tập trung không đồng nghĩa thu hồi tức thì ở mọi RS**. Trong ví dụ, độ trễ có thể gần 25 giây; độ trễ thực tế phụ thuộc TTL, thời điểm cache, hạ tầng phân tán và cơ chế invalidation. Cách hạn chế gồm TTL ngắn, push invalidation đáng tin cậy, hoặc introspection trên từng yêu cầu đối với thao tác nhạy cảm.

### Nguyên tắc cache an toàn

- Cache **phản hồi introspection hợp lệ**, theo một khóa bảo vệ được tính từ token (chẳng hạn HMAC), có xét ngữ cảnh issuer/RS khi hệ thống có nhiều AS hoặc các quyền introspection khác nhau. Không ghi token thô vào log, metric hay khóa cache có thể bị lộ.
- TTL kết quả `active: true` phải **không dài hơn thời gian sống còn lại của token**. Khi có `exp`, có thể chọn `TTL = max(0, min(TTL_cấu_hình, exp - now - biên_an_toàn))`; nếu thiếu `exp`, phải có chính sách rõ ràng, thường là TTL rất ngắn hoặc từ chối đối với API đòi hỏi expiry bắt buộc.
- Kể cả khi dùng cache, RS vẫn phải kiểm tra `exp`, audience và scope trên mỗi yêu cầu. Cache metadata không có nghĩa cache kết quả phân quyền cho mọi tài nguyên.
- Không cache lỗi mạng hoặc HTTP `5xx` như một kết quả `active: true`. Nếu cache `active: false`, đặt TTL rất ngắn và xem xét tác động đến tải hệ thống/khả năng chống lạm dụng.
- Bảo vệ dữ liệu cache vì introspection có thể mang `sub`, `client_id`, scope hoặc thông tin nhạy cảm khác. Có thể dùng cơ chế xóa cache khi thu hồi token, đổi trạng thái tài khoản hoặc thay đổi quyền.
- Đo tỷ lệ cache hit, thời gian phản hồi introspection, `active: false`, lỗi upstream và độ trễ thu hồi; không xuất token thô ra hệ thống theo dõi.

**Bài toán lựa chọn TTL:** API cần gần như tức thì phản ánh lệnh khóa tài khoản. Cache 5 phút là không phù hợp nếu không có kênh invalidation đáng tin cậy; cache 5–15 giây giảm độ trễ thu hồi nhưng tăng số lần gọi AS. Không có TTL tối ưu chung: phải xác định giới hạn chấp nhận được của sản phẩm và đo tải thật trước khi chọn.

## 6. Xử lý lỗi và tính sẵn sàng

Với reference token, AS/introspection và kho trạng thái token là thành phần nằm trên đường xác thực. Nếu cả hai phụ thuộc vào một cơ sở dữ liệu không có dự phòng, sự cố của cơ sở dữ liệu có thể khiến API không xác minh được các token chưa cache.

| Tình huống | Hành vi an toàn của RS | Lưu ý |
| --- | --- | --- |
| Không có token hoặc token sai định dạng | `401 Unauthorized` | Có thể trả `WWW-Authenticate: Bearer`. |
| Introspection thành công, `active: false` | `401 Unauthorized` | Không tiết lộ token đã hết hạn, bị thu hồi hay không tồn tại. |
| Token active nhưng sai audience/issuer hoặc quá hạn theo chính sách | Từ chối, thường `401` với `invalid_token` | Không tin `active` thay cho chính sách của RS. |
| Token active, đúng audience nhưng thiếu scope | `403 Forbidden` với `insufficient_scope` | Không tự suy quyền từ một scope gần giống. |
| Introspection timeout, lỗi mạng, trả `5xx`, lỗi cấu hình hoặc xác thực RS | **Không cho phép truy cập dựa trên kết quả không xác minh được**; thường trả `503` | Phân biệt sự cố hạ tầng với token người dùng không hợp lệ. |
| Cache còn hợp lệ theo TTL và chính sách sự cố | Có thể dùng dữ liệu cache cho những thao tác cho phép | Chỉ trong giới hạn rủi ro đã định, tuyệt đối không sử dụng dữ liệu đã quá hạn. |

Để giảm ảnh hưởng sự cố, hệ thống có thể cấu hình timeout ngắn, connection pooling, retry ít lần với ngân sách thời gian hữu hạn, circuit breaker, giới hạn tải, cache hợp lệ và triển khai AS/token store có dự phòng. Cần tránh “retry storm” khiến AS đang quá tải càng khó hồi phục. Quan trọng nhất, **không tự chuyển sang cho phép mọi truy cập** khi introspection lỗi; với thao tác nhạy cảm, chính sách mặc định phải là từ chối khi không xác minh được.

Một số hệ thống đặt introspection ở API Gateway để giảm số lượng điểm tích hợp. Nếu làm vậy, các API phía sau chỉ tin kết quả xác thực do gateway chuyển tiếp qua kênh nội bộ có bảo vệ, không tin các header `X-User-*`, `X-Scope-*` do client bên ngoài tự gửi.

## 7. Bảo mật thiết kế reference token

| Rủi ro | Biện pháp |
| --- | --- |
| **Đoán hoặc quét token** | Handle ngẫu nhiên bằng CSPRNG, entropy đủ cao; giới hạn và giám sát lạm dụng introspection. |
| **Đánh cắp và phát lại bearer token** | HTTPS giữa mọi bên; không đưa token vào query string, URL, log, analytics hay thông báo lỗi; cân nhắc mTLS/DPoP nếu cần bảo vệ khỏi phát lại. |
| **Rò rỉ kho token** | Tránh lưu token thô khi không cần; lưu định danh tra cứu bằng hash/HMAC và bảo vệ khóa, metadata, bản sao lưu. |
| **Lạm dụng introspection endpoint** | RS phải xác thực và được phân quyền; áp dụng quyền tối thiểu, hạn mức, giám sát và không trả thêm metadata khi `active: false`. |
| **Token dùng nhầm API** | Ràng buộc audience và scope tối thiểu; RS xác minh đúng audience của chính mình và quyền của từng endpoint. |
| **Trạng thái thu hồi bị cũ** | TTL ngắn, invalidation, expiry tuyệt đối; chọn chính sách riêng cho các thao tác có rủi ro cao. |
| **AS hoặc mạng lỗi** | Timeout, dự phòng, giới hạn retry và fail closed; không biến lỗi introspection thành quyền truy cập. |
| **Sai phân quyền nghiệp vụ** | Sau xác minh token vẫn kiểm tra owner, tenant, role/ACL và trạng thái tài nguyên. |

`refresh_token` và `access_token` cần phân biệt rõ: refresh token được dùng theo quy trình cấp token mới tại AS, không được chấp nhận như access token để gọi API. Khi thu hồi một grant hay refresh token, việc ảnh hưởng đến các access token liên quan phụ thuộc chính sách AS và cách nó triển khai [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html); không mặc định rằng tất cả access token đã cấp đều tự động bị vô hiệu hóa tức thời ở mọi RS.

## 8. So sánh reference token với JWT access token

| Tiêu chí | Reference access token | JWT access token tự xác minh tại RS |
| --- | --- | --- |
| Giá trị client cầm | Thường là chuỗi opaque ngẫu nhiên, chỉ dùng làm handle. | Chuỗi có cấu trúc, có thể chứa claim và chữ ký. Client vẫn phải xem token là opaque theo giao ước OAuth. |
| Cách RS xác minh | Thường introspect hoặc gọi cơ chế tra cứu đáng tin cậy; cần AS/token state. | RS thường kiểm chữ ký, issuer, audience, expiry và claim tại chỗ bằng khóa tin cậy. |
| Thu hồi trước hạn | AS có thể cập nhật trạng thái tập trung; độ trễ phụ thuộc cache và thông tin phân tán. | Nếu chỉ kiểm chữ ký tại chỗ, token thường vẫn hiệu lực đến khi hết hạn; cần thêm denylist, introspection hoặc cơ chế khác để thu hồi sớm. |
| Độ trễ và tải | Có thêm truy vấn mạng và tải AS, giảm bằng cache/cấu trúc hạ tầng phù hợp. | Kiểm tra tại chỗ thường ít phụ thuộc mạng trên mỗi request, nhưng cần phân phối và luân chuyển khóa. |
| Lộ metadata qua giá trị token | Handle không nhất thiết tiết lộ danh tính hoặc quyền khi nhìn vào chuỗi. | Payload của JWT dạng thông thường có thể đọc được dù đã ký; ký không đồng nghĩa mã hóa. |
| Phù hợp khi | Cần quản lý trạng thái tập trung, thu hồi linh hoạt và tránh đưa metadata vào token. | Cần xác minh phân tán, lưu lượng lớn hoặc giảm phụ thuộc gọi AS trên đường xử lý. |

Đây là hai lựa chọn kiến trúc, không phải một lựa chọn luôn an toàn hơn lựa chọn kia. Chất lượng bảo mật phụ thuộc vào toàn bộ vòng đời token, cách giới hạn quyền, giữ bí mật, xác thực issuer/audience, thời hạn và chính sách xử lý sự cố. Introspection theo RFC 7662 cũng có thể áp dụng cho token có cấu trúc, không chỉ riêng token reference.

## 9. Ví dụ quyết định thiết kế: Orders API

Giả sử hệ thống bán hàng có `Auth Service`, `Orders API` và `Payments API`.

**Yêu cầu:** Khi nhân viên nghỉ việc, quyền truy cập đơn hàng phải được thu hồi nhanh; các endpoint tạo/hoàn tiền có mức rủi ro cao; API có lưu lượng lớn và không thể phụ thuộc vào một AS duy nhất không dự phòng.

Một thiết kế hợp lý có thể là:

1. AS cấp reference access token ngẫu nhiên, thời hạn ngắn, chỉ với audience của Orders API và scope được cấp theo nhu cầu.
2. AS lưu trạng thái có khả năng thu hồi theo token/grant; triển khai token store và introspection có dự phòng, xác thực từng RS với quyền tối thiểu.
3. Orders API kiểm `active`, issuer/audience, expiry, scope và quyền sở hữu dữ liệu; Payments API từ chối token dành cho Orders API.
4. Với API đọc ít nhạy cảm, dùng cache introspection TTL ngắn và giới hạn bởi `exp`. Với hành động rủi ro cao, giảm TTL hoặc yêu cầu kiểm tra trạng thái mới và áp dụng chính sách nghiệp vụ bổ sung.
5. Khi thu hồi quyền nhân viên, AS cập nhật trạng thái; hệ thống chủ động xóa cache hoặc chấp nhận độ trễ tối đa đã được định nghĩa và đo lường.
6. Nếu introspection không hoạt động và không có dữ liệu cache hợp lệ theo chính sách, API trả lỗi tạm thời thay vì cho phép request chưa xác minh.

Lợi ích chính của thiết kế này là **kiểm soát trạng thái cấp quyền tập trung** và tránh lộ claim trong chuỗi token. Chi phí chính là **đường phụ thuộc runtime** tới AS và bài toán nhất quán cache. Chính hai điểm đó phải được đưa vào mục tiêu độ trễ, độ sẵn sàng và thời gian thu hồi của kiến trúc.

## 10. Ghi nhớ và các hiểu lầm thường gặp

> **Token reference là một bí mật dùng để tra cứu quyền, không phải bản thân quyết định phân quyền.** AS xác nhận trạng thái và cung cấp ngữ cảnh; RS chịu trách nhiệm quyết định request cụ thể có được phép hay không.

- **“Chuỗi token trông ngẫu nhiên nên chắc chắn hợp lệ.”** Sai. Định dạng không chứng minh hiệu lực; cần xác minh từ nguồn tin cậy.
- **“Introspection trả HTTP 200 nên cho qua.”** Sai. Cần xem `active`, audience, scope, expiry và các ràng buộc khác.
- **“`active: true` là người dùng được làm mọi việc.”** Sai. Token có thể thiếu scope, sai audience hoặc không thỏa mãn quyền trên đối tượng.
- **“Reference token thu hồi được ngay dù cache bao lâu cũng được.”** Sai. RS có thể tiếp tục dùng metadata cũ đến khi cache bị vô hiệu hóa hoặc hết hạn.
- **“Không giải mã được token thì không cần giữ bí mật.”** Sai. Bearer token bị đánh cắp vẫn có thể bị sử dụng như quyền truy cập cho đến khi hết hạn/thu hồi.
- **“AS không phản hồi thì tạm chấp nhận request.”** Sai. Khi không đủ bằng chứng để xác minh, phải theo chính sách an toàn đã thiết kế, mặc định từ chối.

### Tài liệu chuẩn để đối chiếu

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): khái niệm và vòng đời access token.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): request, response, `active`, metadata, yêu cầu bảo mật và caching.
- [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): truyền bearer token qua HTTP, các lỗi `invalid_token` và `insufficient_scope`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): endpoint và ngữ nghĩa thu hồi token.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): chỉ định tài nguyên nhận token.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) và [RFC 9449 — DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): các lựa chọn ràng buộc token với người trình token.
