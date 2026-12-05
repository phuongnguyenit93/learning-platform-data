# Opaque token: Không nhúng dữ liệu nhạy cảm vào giá trị token

## 1. Vì sao đây là nguyên tắc quan trọng?

Trong OAuth 2.0, **access token** là thông tin mà Client dùng để truy cập API tại **Resource Server (RS)**. Khi token là **bearer token**, bất kỳ bên nào chiếm được giá trị token đều có thể thử sử dụng nó trong phạm vi quyền còn hiệu lực, trừ khi hệ thống có ràng buộc bổ sung đối với bên gửi. Vì vậy, token phải được bảo vệ như một **credential**.

Một sai lầm thường gặp là tạo “opaque token” bằng cách nối thông tin người dùng, vai trò và thời gian hết hạn rồi mã hóa thành Base64:

```text
Ví dụ KHÔNG AN TOÀN:
payload = "user=alice@example.test;role=admin;tenant=company-a;expires=..."
token   = base64url(payload)

Hệ quả:
- Người nhận token có thể giải mã và đọc dữ liệu nhạy cảm.
- Thông tin người dùng/vai trò bị sao chép tới nhiều ứng dụng, proxy và log.
- Nếu RS tin vào payload không có cơ chế kiểm chứng thích hợp,
  Client có thể sửa token để mạo nhận quyền cao hơn.
```

**Base64 và Base64URL là cách biểu diễn dữ liệu, không phải mã hóa bảo mật.** Thay đổi bảng chữ cái, nén dữ liệu hoặc thêm tiền tố `otk_` không khiến nội dung trở thành bí mật.

Thiết kế thường phù hợp với **opaque access token** là: AS cấp cho Client **một chuỗi không tiết lộ thông tin có ý nghĩa về người dùng hoặc quyền**, đồng thời quản lý metadata token trong một kho trạng thái đáng tin cậy. Khi RS cần xác minh, nó sử dụng **token introspection (RFC 7662)** hoặc cơ chế tra cứu được tin cậy khác.

Nguyên tắc này giúp giảm việc *rò rỉ dữ liệu qua chính định dạng token*, hạn chế gắn chặt Client với cấu trúc dữ liệu nội bộ và cho phép AS điều chỉnh hiệu lực khi hết hạn hoặc thu hồi. **Tuy nhiên, opaque token không tự động an toàn**: nếu giá trị token bị đánh cắp, kẻ tấn công vẫn có thể sử dụng nó như bearer credential trong thời gian còn hiệu lực.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học tập trung vào cách tạo giá trị opaque token **không nhúng dữ liệu nhạy cảm**, nhưng vẫn cho phép RS nhận được đúng **scope, audience, thời hạn và trạng thái thu hồi** qua kênh xác minh được bảo vệ.

## 2. “Opaque” mô tả điều gì?

Opaque nghĩa là bên nhận **không được dựa vào hình thức/chuỗi token để tự diễn giải các thuộc tính cấp quyền**. Theo kiến trúc được chọn, chuỗi đó có thể là:

- **Reference token:** giá trị tham chiếu ngẫu nhiên trỏ đến một bản ghi hoặc trạng thái do AS quản lý. Đây là mô hình chính của bài học.
- **Giá trị được bảo vệ bằng cơ chế riêng của AS:** có thể chứa dữ liệu chỉ AS hiểu, chẳng hạn ciphertext hay cấu trúc nội bộ không công bố. RS vẫn không được tự diễn giải nếu hợp đồng yêu cầu kiểm tra qua AS.

Do đó, **không được đồng nhất “opaque” với “luôn chỉ là một ID database”**, cũng không được đồng nhất “opaque” với “đã mã hóa an toàn”. Cần đánh giá riêng cơ chế tạo token, bí mật mật mã, nơi lưu trữ và cách xác minh.

| Đặc tính | Reference opaque token được thiết kế tốt | JWT access token ký thông thường |
| --- | --- | --- |
| Giá trị Client nhìn thấy | Chuỗi khó đoán, không thể suy ra thông tin cấp quyền | Ba phần `header.payload.signature` |
| Dữ liệu người dùng/quyền trong giá trị token | Không cần nhúng, AS giữ metadata riêng | Claim có thể nằm trong payload và được đọc sau khi Base64URL decode |
| Cách RS xác minh thông dụng | Introspection hoặc tra cứu trạng thái tin cậy | Xác minh chữ ký và các claim tại RS bằng khóa đáng tin cậy |
| Thay đổi trạng thái/thu hồi | AS có thể thay đổi trạng thái và phản ánh khi RS kiểm tra lại | JWT ký cục bộ thường còn được chấp nhận đến hết hạn nếu thiếu kiểm tra thu hồi riêng |
| Nguy cơ khi giá trị token bị lộ | Bị sử dụng như bearer token nếu còn hiệu lực | Cũng bị sử dụng như bearer token nếu còn hiệu lực; payload có thể làm lộ thêm claim |

**JWT ký bằng JWS không đồng nghĩa payload được mã hóa**; chữ ký bảo vệ tính toàn vẹn và nguồn phát hành theo cơ chế xác minh đúng, không che giấu nội dung. JWT được mã hóa bằng JWE là một trường hợp khác, có chi phí và yêu cầu quản lý khóa riêng. Không nên dùng cụm “JWT luôn công khai dữ liệu” cho mọi JWT hoặc “opaque bảo vệ khỏi mọi rủi ro rò rỉ”.

## 3. Những dữ liệu nào không nên nhúng vào token?

Không có nhu cầu đưa dữ liệu nghiệp vụ hoặc thông tin cá nhân vào **giá trị opaque reference token**. Ví dụ:

| Nhóm dữ liệu | Ví dụ | Rủi ro nếu nằm trong chuỗi token |
| --- | --- | --- |
| Thông tin nhận dạng cá nhân | Email, số điện thoại, tên, địa chỉ, định danh giấy tờ | Rò rỉ trực tiếp khi token xuất hiện trong log, hỗ trợ kỹ thuật, proxy hay bộ nhớ |
| Credential và khóa | Mật khẩu, refresh token, API key, client secret, khóa ký | Một lần lộ token có thể làm lộ nhiều credential khác |
| Thông tin tài chính/sức khỏe | Số thẻ, số tài khoản, hồ sơ bệnh án | Mở rộng phạm vi dữ liệu nhạy cảm phải bảo vệ và nguy cơ bị truy cập trái phép |
| Dữ liệu tổ chức nội bộ | Tenant nội bộ, nhóm đặc quyền, chính sách bí mật, ID nghiệp vụ dễ suy đoán | Tiết lộ cấu trúc hệ thống, cho phép theo dõi hoặc tìm mục tiêu |
| Thông tin quyền chi tiết | Role, group, toàn bộ danh sách permission | Phơi bày mô hình phân quyền và dễ bị lỗi thời khi quyền thay đổi |
| Dữ liệu trạng thái phiên | IP, vị trí, fingerprint thiết bị, nguyên nhân khóa | Tăng khả năng liên kết hành vi/định danh và lộ dữ liệu ngoài mục đích |

Một số thuộc tính như `scope`, `sub`, `aud`, `client_id` và `exp` **có thể cần được AS lưu và cung cấp có chọn lọc cho RS**; nguyên tắc là **không nhúng chúng vào chuỗi opaque reference token** và không công bố vượt nhu cầu xác minh. Chúng không phải lúc nào cũng được xem là “bí mật” độc lập, nhưng thường là thông tin cần hạn chế truy cập.

### Phân biệt dữ liệu token và dữ liệu nghiệp vụ

AS chỉ cần quản lý thông tin phục vụ cấp quyền; thông tin chi tiết đơn hàng hoặc hồ sơ người dùng nên ở hệ thống nghiệp vụ tương ứng. Chẳng hạn, RS có thể nhận `sub=user-123` qua một kênh đã xác thực rồi tra cứu quyền đọc đơn hàng số 42 trong hệ thống riêng. **Không cần đưa địa chỉ giao hàng hoặc toàn bộ lịch sử đơn hàng vào access token.**

Điều này còn bảo đảm các thay đổi về dữ liệu nghiệp vụ **không buộc phải cấp lại token** chỉ để cập nhật một trường không liên quan đến quyền.

## 4. Mô hình tách bí mật token khỏi metadata tại Authorization Server

```mermaid
flowchart LR
    C[Client nhận opaque access token] -->|Bearer token| R[Resource Server]
    R -->|POST introspection qua TLS| A[Authorization Server]
    A -->|Tra cứu theo fingerprint token| S[(Kho trạng thái token)]
    S -->|Scope, audience, exp, revocation| A
    A -->|active và metadata tối thiểu được phép| R
    R -->|Kiểm tra quyền trên dữ liệu| B[(Kho dữ liệu nghiệp vụ)]
```

AS phát hành một token ngẫu nhiên, còn metadata là bản ghi được bảo vệ. Ví dụ mô hình **nội bộ mang tính minh họa**:

```json
{
  "token_lookup_key": "protected-digest-example",
  "issuer": "https://auth.example.test",
  "client_id": "dashboard-client",
  "subject_ref": "user-123",
  "scope": ["orders.read"],
  "audience": ["https://orders-api.example.test"],
  "issued_at": "2026-12-05T02:00:00Z",
  "expires_at": "2026-12-05T02:15:00Z",
  "revoked_at": null,
  "grant_ref": "grant-456"
}
```

Bản ghi này **không phải schema bắt buộc** của OAuth 2.0 hay RFC 7662. `token_lookup_key` là định danh tra cứu được bảo vệ ở phía AS, **không phải giá trị access token cấp cho Client**. Các trường nội bộ, kể cả `subject_ref` và `grant_ref`, phải có quyền truy cập và thời hạn lưu phù hợp; “không nằm trong token” chưa tự động đồng nghĩa “an toàn trong database”.

Đối với một **reference token**, RS chỉ nhận được chuỗi khó đoán. Muốn biết token còn hiệu lực, RS liên hệ AS được cấu hình tin cậy; AS sử dụng trạng thái hiện hành để trả lời. AS có thể thay đổi `revoked_at` hoặc chính sách của grant mà **không phải phát hành lại token đang tồn tại**.

### Vì sao không dùng ID người dùng hoặc số tăng dần làm token?

Ví dụ `access_token=user-123` hoặc `access_token=10000042` làm token có thể đoán được và/hoặc làm lộ định danh. Chỉ cần biết quy luật tạo token, kẻ tấn công có thể thử giá trị của người khác. **Opaque token cần khó đoán**, kể cả khi mọi logic phân quyền về sau được triển khai đúng.

Độ khó đoán phải đến từ **nguồn ngẫu nhiên mật mã**, không đến từ một biến đổi có thể đảo ngược của email, user ID hay timestamp.

## 5. Tạo opaque reference token đủ khó đoán

Trong triển khai thông dụng, AS sử dụng **cryptographically secure pseudorandom number generator (CSPRNG)** để tạo giá trị ngẫu nhiên đủ dài. Ví dụ dưới đây tạo **32 byte (256 bit) ngẫu nhiên**, rồi mã hóa **Base64URL** để dễ truyền trong header HTTP:

```javascript
// Ví dụ Node.js dùng để minh họa nguyên tắc sinh token.
import { randomBytes } from "node:crypto";

function generateOpaqueAccessToken() {
  const randomPart = randomBytes(32).toString("base64url");
  return `otk_${randomPart}`;
}

// Giá trị trả về chỉ là credential, không chứa email, user ID hay role.
const token = generateOpaqueAccessToken();
// AS lưu metadata tương ứng bằng khóa tra cứu được bảo vệ,
// và chỉ gửi token tới Client qua kênh HTTPS đã kiểm soát.
```

**256 bit là ví dụ thiết kế có độ ngẫu nhiên cao, không phải độ dài cố định do RFC 6749 quy định cho opaque access token.** Độ dài cần xét mô hình đe dọa, khả năng sinh ngẫu nhiên, cách lưu và giới hạn của hệ thống. Trong ví dụ, tiền tố `otk_` chỉ hỗ trợ phân loại hoặc vận hành; nó **không là bằng chứng issuer, loại token hay quyền hợp lệ**.

Cần chú ý:

- Không dùng `Math.random()`, timestamp, auto-increment ID, UUID phiên bản dựa theo thời gian hoặc một bộ sinh có thể đoán để tạo bí mật bearer token.
- Không tạo token bằng cách encode email/user ID cộng chuỗi dễ đoán, ngay cả khi dùng Base64URL.
- Không cho token thô xuất hiện trong log debug, telemetry hoặc crash report của AS.
- Cần có kiểm tra va chạm và phát hành/lưu trạng thái nhất quán nếu hệ thống sử dụng kho tra cứu.
- Bảo đảm cách encode phù hợp giao thức và thành phần xử lý HTTP; tránh các ký tự gây lỗi truyền hoặc bị biến đổi ngoài ý muốn.

### Sinh token khó đoán không thay thế kiểm soát quyền

Token ngẫu nhiên không tự bảo đảm nó có đúng scope hoặc audience. Nếu AS cấp một opaque token có quyền `admin.write` cho Client chỉ được đọc báo cáo, giá trị token vẫn có thể khó đoán nhưng **quyết định cấp quyền đã sai**. An toàn cần cả hai: **giá trị token khó đoán** và **quy trình phát hành/xác minh đúng chính sách**.

## 6. Lưu khóa tra cứu token mà không phải ghi token thô khắp hệ thống

AS có thể lưu một **fingerprint có bảo vệ** để tìm bản ghi token. Một hướng thiết kế là dùng HMAC với khóa riêng của AS:

```javascript
// Ví dụ về khóa tra cứu nội bộ; không phải thư viện token đầy đủ.
import { createHmac } from "node:crypto";

function tokenLookupKey(rawToken, secretLookupKey) {
  return createHmac("sha256", secretLookupKey)
    .update(rawToken, "utf8")
    .digest("hex");
}

// secretLookupKey được quản lý trong kho bí mật chuyên dụng.
// Database lưu kết quả HMAC làm khóa tra cứu và metadata,
// thay vì bắt buộc lưu rawToken ở mọi bản ghi.
```

AS tính cùng fingerprint khi introspection yêu cầu tra cứu token. Điều này giúp giảm nguy cơ lộ **giá trị có thể dùng trực tiếp để truy cập API** từ một bản sao database đơn thuần. Dẫu vậy:

- Khóa HMAC là bí mật phải được bảo vệ, phân quyền và có kế hoạch xoay vòng/migration.
- Fingerprint có thể vẫn là **định danh có khả năng liên kết các sự kiện**, không nên đưa lên dashboard công khai hoặc log có độ mở rộng lớn.
- Metadata trong database vẫn cần mã hóa, phân quyền, audit và giới hạn lưu trữ theo rủi ro.
- Với token ngẫu nhiên đủ entropy, một digest mật mã mạnh cũng có thể được dùng làm khóa tra cứu theo mô hình đe dọa. HMAC giúp bổ sung lớp bảo vệ bằng khóa; không phải yêu cầu duy nhất của tiêu chuẩn OAuth.

Nếu AS phải kiểm tra tính bằng nhau của bí mật ngoài phép tra cứu khóa, cần dùng cơ chế so sánh an toàn thích hợp, tránh thời gian phản hồi tiết lộ bí mật qua các sai khác dễ khai thác. Không dùng prefix token, độ dài hay giá trị fingerprint thay thế cho kiểm tra `active`, hạn sử dụng và chính sách.

## 7. Introspection: trao metadata cần thiết theo kênh được kiểm soát

Opaque reference token không có `scope` hoặc `exp` đọc được từ chính chuỗi. Khi nhận bearer token, RS dùng **OAuth 2.0 Token Introspection (RFC 7662)** nếu kiến trúc chọn cơ chế này.

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=otk_example_only&token_type_hint=access_token
```

AS kiểm tra token, trạng thái, grant, thời hạn, ràng buộc và quyền của **chính bên introspect**. Một phản hồi có thể là:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "dashboard-client",
  "sub": "user-123",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

Hoặc, nếu token không hoạt động đối với bên đang hỏi:

```json
{
  "active": false
}
```

Đây là các phản hồi **minh họa**. Theo RFC 7662, `active` là thuộc tính cốt lõi và cần có trong phản hồi introspection thành công; các thuộc tính còn lại không nhất thiết luôn hiện diện. AS có thể giới hạn thông tin trả về theo loại token, đối tượng nhận và quyền của RS. **Không có nghĩa là vì token không chứa PII nên AS có thể công khai toàn bộ metadata qua introspection.**

### Thiết kế nguyên tắc tiết lộ tối thiểu

| Nhu cầu của RS | Metadata có thể cần | Không cần gửi |
| --- | --- | --- |
| Xác minh token còn hoạt động | `active`, `exp` khi hợp đồng yêu cầu | Địa chỉ, số điện thoại, email cá nhân |
| Xác minh token dành cho đúng RS | `aud`, `iss` hoặc ràng buộc tương đương theo hợp đồng | Danh sách toàn bộ các API/người dùng của hệ thống |
| Kiểm tra quyền thao tác | `scope`, thuộc tính chủ thể cần thiết | Vai trò nội bộ không liên quan, mọi policy của tổ chức |
| Phân quyền trên bản ghi | Định danh chủ thể/Client đủ dùng để tra chính sách RS | Mật khẩu, refresh token, API key, hồ sơ nghiệp vụ đầy đủ |

RS phải được **xác thực và phân quyền** khi gọi introspection; endpoint cần dùng TLS, kiểm soát tốc độ/khả năng lạm dụng và tránh phản hồi dữ liệu nhạy cảm ngoài mức cần thiết. Nếu AS trả quá nhiều thông tin cho một RS, bản thân phản hồi introspection trở thành một đường rò rỉ dữ liệu, mặc dù chuỗi opaque token ban đầu không chứa chúng.

## 8. Resource Server xác minh token nhưng không đọc “quyền” từ chuỗi opaque

Sau introspection, RS vẫn phải thực hiện kiểm tra riêng cho request hiện tại. Ví dụ `GET /orders/42`:

```text
token = extract_bearer_token(request)
metadata = trusted_introspection_or_unexpired_cache(token)

if metadata không xác minh được:
    không cấp quyền; báo lỗi hạ tầng khi phù hợp
if metadata.active != true:
    từ chối 401
if exp đã hết hạn hoặc trường bắt buộc bị thiếu:
    từ chối 401
if issuer/audience không khớp yêu cầu RS:
    từ chối 401
if "orders.read" không có trong tập scope:
    từ chối 403
if chủ thể/Client không được đọc đơn hàng số 42:
    từ chối 403 hoặc 404 theo chính sách

trả dữ liệu đơn hàng được phép
```

**Không được suy ra quyền từ dạng chuỗi** như `otk_admin_*` hoặc `otk_user123_*`. Ngoài nguy cơ tiết lộ dữ liệu, cách đó tạo hợp đồng không được bảo vệ giữa AS và RS và khiến token dễ bị mạo nhận nếu RS bỏ qua bước kiểm tra AS.

Scope biểu thị loại thao tác, còn **quyền trên từng tài nguyên** phải được RS kiểm tra theo chính sách: người dùng có `orders.read` không được tự động đọc đơn hàng của một tổ chức khác.

Nếu `aud`, `iss` hoặc `exp` là thuộc tính bắt buộc theo hợp đồng RS–AS mà introspection không trả, RS **không được tự mở quyền**; cần từ chối theo chính sách. Một `active: true` không chứng minh rằng token phù hợp với *mọi* API và *mọi* thao tác.

## 9. Bảo vệ token trong URL, log, trace, cache và công cụ giám sát

“Không nhúng dữ liệu nhạy cảm” giúp giảm lộ **nội dung metadata**, nhưng **giá trị bearer token vẫn là bí mật**. Một token ngẫu nhiên hoàn hảo bị đưa vào log vẫn có thể bị kẻ tấn công sao chép và sử dụng.

| Bề mặt | Rủi ro | Biện pháp đề xuất |
| --- | --- | --- |
| **URL/query parameter** | Bị lưu vào lịch sử, access log, proxy, referrer hoặc công cụ phân tích | Gửi access token bằng header `Authorization` theo cơ chế Bearer qua HTTPS |
| **Application log** | Debug middleware log toàn bộ header `Authorization` | Redact header và request body nhạy cảm trước khi log |
| **HTTP tracing/APM** | Span tự động thu thập header, token endpoint form body | Cấu hình filter/sanitization tại nguồn, tách mã tương quan |
| **Metrics** | Dùng token, email hoặc fingerprint làm label tạo rò rỉ và cardinality cao | Ghi số lượng và phân nhóm lỗi an toàn; không dùng token làm nhãn |
| **Browser storage** | XSS hoặc script thứ ba đọc token được lưu | Giảm quyền và tuổi thọ token; cân nhắc BFF, chính sách trình duyệt/XSS phù hợp |
| **Mobile/client storage** | Thiết bị bị xâm nhập, backup chứa token | Dùng vùng lưu trữ bảo mật của nền tảng và giới hạn quyền truy cập |
| **RS introspection cache** | Lộ metadata người dùng hoặc raw token qua cache | TTL chặt, cache key có bảo vệ, mã hóa/phân quyền khi phù hợp |
| **Hỗ trợ kỹ thuật/screenshot** | Sao chép token trong mẫu lỗi, ảnh chụp hoặc ticket | Che token và tránh yêu cầu người dùng cung cấp token thật |
| **Database/backup AS** | Lộ khóa tra cứu, metadata hoặc credential | Phân quyền, mã hóa, lưu fingerprint, bảo vệ backup, audit và retention |

Ví dụ logging:

```text
SAI:
INFO GET /orders/42 Authorization: Bearer otk_secret_value

TỐT HƠN:
INFO request_id=req-8a21 endpoint=/orders/{id}
     auth_result=invalid_token issuer=auth-primary latency_ms=8
```

Nếu cần ghép các sự kiện liên quan đến một token trong điều tra nội bộ, có thể dùng **mã tương quan được bảo vệ**, nhưng phải ngăn nó trở thành một định danh theo dõi người dùng công khai. Không đưa hash/fingerprint của token vào URL hoặc metric label phổ biến chỉ vì đó “không còn là token thô”.

### Có nên mã hóa token tại Client không?

Mã hóa nơi lưu trữ có thể giảm rủi ro trong một số môi trường, nhưng **không thay thế kiểm soát XSS, phân quyền tiến trình, thời hạn token và khả năng thu hồi**. Nếu mã giải mã nằm cùng môi trường và kẻ tấn công đã có quyền thực thi mã, dữ liệu có thể vẫn bị đọc sau khi giải mã. Phải đánh giá theo loại Client và mô hình tấn công thực tế.

## 10. Thu hồi, hết hạn và cache không làm thay đổi nguyên tắc không nhúng dữ liệu

Tách metadata khỏi chuỗi token có một ưu điểm: AS có thể đánh giá **trạng thái hiện hành** khi introspection. Ví dụ người dùng bị rút quyền `orders.read`, AS có thể thu hồi token/grant hoặc áp dụng chính sách khiến introspection mới trả `active: false`.

Nhưng nếu RS đã cache phản hồi `active: true` thì nó có thể chưa nhận biết thay đổi ngay:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: Gửi opaque token
    R->>A: Introspect
    A-->>R: active true, exp và scope
    Note over R: Cache dương TTL 20 giây
    Note over A: AS thu hồi token
    C->>R: Gửi lại token cũ
    R-->>C: Có thể chấp nhận nếu cache còn hạn và policy cho phép
    Note over R: Cache hết hạn
    R->>A: Introspect lại
    A-->>R: active false
    R-->>C: Từ chối
```

**TTL 20 giây chỉ là ví dụ**, không phải tiêu chuẩn bắt buộc. Cache phải tuân thủ giới hạn thời gian còn lại trước `exp`, mức trễ thu hồi được chấp nhận và những ràng buộc khác; không được tự kéo dài hiệu lực token vì AS đang mất kết nối. Nếu cache đã hết hạn và introspection không khả dụng, RS phải **fail closed**.

Ngoài độ trễ thu hồi, **cache introspection còn có thể chứa metadata**: giữ và chia sẻ ở phạm vi tối thiểu, phân biệt issuer/tenant/audience phù hợp, giới hạn quyền đọc và thời gian lưu. Không dùng “opaque không lộ dữ liệu” làm lý do cache metadata vô hạn.

## 11. Những kiểu “ẩn dữ liệu” không đạt mục tiêu

### 11.1. Dùng Base64URL hoặc nén

```text
MẪU SAI: base64url("email=alice@example.test&role=admin")
```

Giải mã dữ liệu đã encode là thao tác đơn giản. Nếu chuỗi chứa PII hoặc credential, toàn bộ thông tin đó vẫn bị lộ cho người cầm token. Dùng gzip, Base32, hex hoặc đổi tên trường không tạo ra tính bí mật.

### 11.2. Dùng hash của email hoặc user ID

```text
MẪU RỦI RO: token = SHA256(lowercase(email))
```

Email có không gian giá trị nhỏ và dễ thu thập. Kẻ tấn công có thể thử email phổ biến để suy ra token, đặc biệt nếu token được tạo **thuần xác định** từ email. Token phải được sinh bằng CSPRNG và không thể đoán từ thông tin công khai. Hash không biến đầu vào dễ đoán thành bí mật mạnh.

### 11.3. Dùng token có tiền tố biểu thị quyền

```text
MẪU SAI: otk_admin_user123_<random>
MẪU TỐT HƠN: otk_<random-cryptographic-bytes>
```

Tiền tố vận hành cố định có thể hữu ích để phân loại; **không nhúng role, user ID, tenant, scope hoặc thông tin có thể thay đổi** vào tiền tố. RS không xác thực quyền dựa vào tiền tố.

### 11.4. Mã hóa cả hồ sơ người dùng vào token

Mã hóa payload bằng thuật toán thích hợp có thể bảo vệ bí mật nội dung khi quản lý khóa đúng, nhưng nó còn tạo gánh nặng vận hành: dữ liệu bị sao chép nhiều nơi, token lớn, khóa phải bảo vệ/xoay vòng và dữ liệu dễ cũ so với quyền hiện tại. Nếu kiến trúc chỉ cần RS hỏi AS, một **reference token ngẫu nhiên** thường giảm lý do phải nhúng dữ liệu vào chuỗi. Không tự nhận rằng token mã hóa là reference opaque token hay không có rủi ro.

### 11.5. “Đã là opaque thì khỏi cần HTTPS”

Sai. Giá trị opaque token **chính là bí mật để truy cập**. TLS bảo vệ token trên đường truyền và là yêu cầu nền tảng cho token endpoint/introspection. Tránh gửi token tới host không tin cậy và tránh chuyển tiếp header xác thực khi có redirect.

## 12. Ví dụ hoàn chỉnh: API hóa đơn cần dữ liệu tối thiểu

Một Client `invoice-dashboard` cần xem hóa đơn của đúng tổ chức mà người dùng được phép truy cập. AS cấp opaque access token:

```json
{
  "access_token": "otk_example_random_only",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "invoices.read"
}
```

**Giá trị token không chứa** email người dùng, tên công ty, số tài khoản ngân hàng, danh sách hóa đơn hay vai trò chi tiết. AS giữ quan hệ token–Client–grant và metadata trong hệ thống có phân quyền.

Khi Client gọi:

```http
GET /invoices/42 HTTP/1.1
Host: invoices-api.example.test
Authorization: Bearer otk_example_random_only
```

RS xác minh với AS và nhận metadata tối thiểu:

```json
{
  "active": true,
  "scope": "invoices.read",
  "sub": "user-123",
  "aud": ["https://invoices-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

RS sau đó:

1. Kiểm tra `active: true`, issuer, audience và thời hạn theo hợp đồng.
2. Kiểm tra scope `invoices.read` **theo phần tử**, không dựa vào tiền tố token.
3. Tra cứu quyền `user-123` với hóa đơn 42 từ hệ thống nghiệp vụ hoặc chính sách đã được xác lập.
4. Chỉ trả thông tin hóa đơn được phép; không dùng `sub` như bằng chứng người dùng có quyền với mọi hóa đơn.
5. Không ghi access token hoặc phản hồi introspection đầy đủ vào log.

Nếu lúc 10:03 quản trị viên khóa quyền đọc hóa đơn, AS cập nhật trạng thái/grant theo chính sách. Introspection mới có thể trả `active: false`; RS đang cache kết quả cũ cần tuân thủ ngân sách thu hồi. **Việc giá trị token không chứa dữ liệu nhạy cảm không làm mất đi nhu cầu kiểm tra quyền hiện hành.**

## 13. Kiểm thử việc không nhúng dữ liệu nhạy cảm

| Kiểm thử | Cách thực hiện | Kỳ vọng |
| --- | --- | --- |
| **Không suy ra danh tính** | Phát token cho hai người dùng; xem chuỗi token | Không chứa email, user ID, role, tenant rõ nghĩa |
| **Không đoán được token** | Sinh nhiều token trong môi trường kiểm thử, kiểm tra nguồn RNG và xác suất va chạm | Token không tuần tự/dựa trên timestamp hoặc định danh dễ đoán |
| **Không có dữ liệu decode được** | Kiểm tra không dùng Base64 của JSON/PII làm reference token | Không phơi bày thông tin cấp quyền qua chuỗi |
| **Không log bearer token** | Thực hiện lời gọi thành công/lỗi/timeout và kiểm tra log, trace, proxy, APM | Header `Authorization` và request body nhạy cảm được che hoặc loại bỏ |
| **Không lộ metadata qua introspection** | Gọi endpoint bằng bên không được xác thực/không được quyền | Không trả metadata token cho bên không được phép |
| **Đúng dữ liệu tối thiểu** | RS introspect token hợp lệ | AS chỉ trả metadata theo hợp đồng và quyền RS |
| **Scope và audience** | Token cấp cho API khác, quyền khác | RS từ chối dù token có định dạng giống nhau |
| **Hết hạn và thu hồi** | Thay đổi trạng thái token/grant trong AS | RS dừng chấp nhận trong giới hạn được cam kết |
| **Cache bị rò** | Kiểm tra quyền truy cập cache, key, TTL và log | Không có raw token công khai; metadata cache được giới hạn |
| **Lỗi AS/introspection** | Gây timeout hoặc HTTP `5xx` | RS không mặc định `active: true`, không dùng cache đã hết hạn |
| **Dữ liệu nghiệp vụ thay đổi** | Đổi email/địa chỉ/role nhưng token chưa hết hạn | Token string không cần đổi vì không nhúng dữ liệu; RS vẫn áp dụng chính sách quyền hiện hành |

Kiểm thử **không chỉ dựa vào việc đọc chuỗi token bằng mắt**. Một chuỗi nhìn ngẫu nhiên vẫn có thể là giá trị được mã hóa từ PII, hoặc được tạo bằng nguồn ngẫu nhiên yếu. Cần xem thiết kế phát hành, cấu trúc dữ liệu thực tế, xử lý log và hợp đồng xác minh.

## 14. Các câu hỏi tự kiểm tra

1. Vì sao một chuỗi Base64URL chứa email và role không phải cách bảo vệ dữ liệu nhạy cảm?
2. “Opaque” có bắt buộc đồng nghĩa với “một khóa tra cứu ngẫu nhiên trong database” không?
3. Token ngẫu nhiên 256 bit giải quyết điều gì, và vì sao nó vẫn phải được bảo vệ như bearer credential?
4. Khi không nhúng `scope` và `aud` vào chuỗi token, RS lấy các thông tin đó qua cơ chế nào?
5. Vì sao `active: true` vẫn chưa đủ để trả hóa đơn 42 cho người dùng?
6. Nếu AS giữ token metadata ở database, nguy cơ rò dữ liệu đã được loại bỏ hoàn toàn chưa?
7. Dùng hash email làm token có những rủi ro gì so với CSPRNG?
8. Vì sao log chứa raw opaque access token vẫn nguy hiểm dù token không có PII đọc được?
9. Cache introspection có thể làm trì hoãn thu hồi trong tình huống nào?
10. JWT ký có đảm bảo payload được giữ bí mật không? Khác JWT mã hóa ở điểm nào?
11. HMAC fingerprint phục vụ mục đích gì và vì sao vẫn phải bảo vệ khóa HMAC, metadata và log?
12. Một RS nên xử lý thế nào khi introspection thiếu trường audience mà hợp đồng bảo mật yêu cầu?

**Ghi nhớ:** Thiết kế opaque access token tốt nên để **giá trị token chỉ là credential ngẫu nhiên, khó đoán, không nhúng dữ liệu cá nhân, credential khác hoặc thông tin quyền chi tiết**. AS quản lý metadata trong kho được bảo vệ và **chỉ tiết lộ thông tin cần thiết** cho RS qua introspection có xác thực, phân quyền và TLS. RS tiếp tục kiểm tra **`active`, scope, audience, thời hạn, thu hồi và quyền trên tài nguyên**. Ngay cả khi không lộ dữ liệu từ *nội dung* token, **chính bearer token vẫn phải được bảo mật trong lưu trữ, truyền dẫn, cache và log**.
