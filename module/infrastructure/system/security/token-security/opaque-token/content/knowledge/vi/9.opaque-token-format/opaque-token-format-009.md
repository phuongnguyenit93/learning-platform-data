# So sánh opaque token trước và sau: định dạng, lưu trữ và vòng đời

Khi làm việc với **opaque access token** trong OAuth 2.0, câu hỏi “token trước và sau có gì khác?” chỉ có câu trả lời chính xác khi xác định **trước và sau thao tác nào**: trước/sau khi sinh token, lưu vào cơ sở dữ liệu, trình cho Resource Server, introspection, refresh, thu hồi hay hết hạn. Những thao tác này không đồng nghĩa với việc cùng một chuỗi token bị biến đổi.

**Nguyên tắc trung tâm:** một opaque bearer token đã phát hành là một **giá trị bí mật** mà client trình nguyên vẹn cho API. Introspection, thay đổi quyền, hết hạn và thu hồi chủ yếu thay đổi **trạng thái hoặc quyết định xác minh** phía máy chủ; chúng **không tự sửa chuỗi token đã cấp**. Ngược lại, một lần cấp access token mới, chẳng hạn sau refresh hoặc token exchange, tạo ra **giá trị token mới** theo cơ chế phát hành.

Bài thuộc chương **Định dạng opaque token** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Các so sánh dưới đây gắn với cách Authorization Server (AS) quản lý **scope, audience, thời hạn, revocation**, cách Resource Server (RS) dùng **introspection và cache**, cùng giới hạn an toàn khi AS gặp sự cố.

## 1. Bảng tổng quan: chính xác điều gì thay đổi trước và sau?

| Thao tác / mốc | Trước | Sau | Chuỗi access token client đang giữ có đổi không? |
| --- | --- | --- | --- |
| **Phát hành lần đầu** | Chưa có token | AS tạo một opaque token ngẫu nhiên và ghi metadata | **Có token mới**, vì trước đó chưa tồn tại |
| **Lưu trạng thái token** | AS giữ giá trị raw tạm thời khi tạo | AS có thể lưu HMAC/fingerprint và metadata thay cho raw token | **Không**; client nhận giá trị raw, kho lưu trữ có thể chỉ giữ fingerprint |
| **Gửi bearer token** | Client giữ token | Client gắn token vào `Authorization` header | **Không**; gửi nguyên giá trị token |
| **Introspection** | RS chưa biết token có hiệu lực không | RS nhận `active` và metadata được AS công bố | **Không**; chỉ có kết quả xác minh mới |
| **Thu hồi** | AS công nhận token đang hoạt động | AS đánh dấu token bị thu hồi | **Không**; token cũ vẫn là chuỗi ấy nhưng không được chấp nhận khi RS biết trạng thái mới |
| **Hết hạn** | Thời điểm hiện tại còn trong hạn | Đã qua `expires_at` | **Không**; trạng thái hiệu lực thay đổi |
| **Xin access token mới bằng refresh** | Client có access token T1 và refresh token hợp lệ | AS có thể cấp access token T2 | **Có** với **T2**; không nên đồng nhất T1 và T2 |
| **Token exchange để gọi API khác** | Token dành cho API A | AS cấp token mới dành cho API B, nếu chính sách cho phép | **Có**; token cho B có audience riêng |
| **Đổi scope/audience được cấp** | Token cũ gắn với phạm vi cũ | AS/RS phải cập nhật chính sách, thường thu hồi và cấp token mới theo nhu cầu | **Không thể tự sửa token cũ từ phía client** |

**Không có phép “giải mã opaque token” theo chuẩn chung để đọc scope/audience/expiration.** Mọi minh họa metadata dưới đây là dữ liệu AS quản lý hoặc RS nhận từ cơ chế xác minh đáng tin cậy, không phải nội dung mà client lấy được bằng cách tách chuỗi opaque token.

## 2. Trước và sau khi thiết kế định dạng: token dễ đoán so với token ngẫu nhiên

Opaque token **không có một cú pháp chuẩn bắt buộc** như ba phần `header.payload.signature` của JWS/JWT. Một hệ thống có thể dùng chuỗi base64url, hex hoặc định dạng khác miễn đáp ứng giao thức và yêu cầu an toàn. Đối với bearer token, điều quan trọng nhất là **không thể đoán giá trị token hợp lệ**.

| Thiết kế trước (không nên dùng) | Thiết kế sau (nên dùng) |
| --- | --- |
| `access_100024` dựa trên bộ đếm | Chuỗi được sinh bằng **CSPRNG**, không suy ra từ token trước |
| `user123_2026_12_05` chứa danh tính và thời điểm | Giá trị ngẫu nhiên, không mang PII hoặc quyền có thể đọc từ token |
| Giá trị ngắn, entropy thấp; thử đoán khả thi | Ví dụ **32 byte (256 bit) ngẫu nhiên** trước khi biểu diễn thành chuỗi |
| Dùng `Math.random()` hoặc hàm ngẫu nhiên không dùng cho mật mã | Dùng `crypto.randomBytes` / CSPRNG tương đương của nền tảng |
| Kết luận token an toàn vì có tiền tố lạ | Đánh giá **entropy, thời hạn, cách lưu trữ, quyền và chống lộ token** |

Ví dụ các giá trị giả để minh họa cấu trúc:

```text
Trước (dễ đoán, không nên dùng):
access_user123_00042

Sau (dạng minh họa, không phải credential thật):
opq_m7T1Qp8vA3kB2nL6cX9wR4sJ5uD0eF7yH8zK3gV1bP2
```

**Tiền tố `opq_` chỉ là quy ước tùy chọn**, không chứng minh giá trị theo sau đủ entropy. Một token cũng có thể không có tiền tố nào. Token thật phải được tạo bằng CSPRNG ngay khi phát hành; không sao chép các chuỗi minh họa trong tài liệu vào sản phẩm.

### Ví dụ sinh token bằng Node.js

```ts
import { randomBytes, createHmac } from "node:crypto";

// Token raw chỉ trả cho client qua token endpoint được bảo vệ.
const accessToken = randomBytes(32).toString("base64url");

// HMAC key là secret lấy từ kho quản lý khóa, không hard-code trong source.
function tokenLookupKey(rawToken: string, secret: Buffer): string {
  return createHmac("sha256", secret)
    .update(rawToken, "utf8")
    .digest("hex");
}

// AS sẽ ghi lookup key cùng metadata về scope/audience/expiration.
// Không ghi accessToken vào log, trace hay lỗi.
```

Đây chỉ là ví dụ về **sinh giá trị và fingerprint**, chưa phải một triển khai token endpoint. Trong thực tế cần xác thực grant/client, quyết định quyền, lưu trạng thái theo giao dịch, quản lý secret, phát hành token response và chống lạm dụng. Với 32 byte ngẫu nhiên, biểu diễn base64url không padding thường dài **43 ký tự**; ký tự và độ dài không phải dấu hiệu xác nhận token đã được AS chấp thuận.

## 3. Trước và sau khi lưu: raw token, fingerprint và metadata

Phân biệt ba đối tượng sau:

| Đối tượng | Ai sử dụng? | Mục đích |
| --- | --- | --- |
| **Raw token** | Client, RS nhận từ client, AS trong quá trình cấp/xác minh | Chứng cứ bearer mà bên nắm giữ trình khi gọi API |
| **Fingerprint / lookup key** | Kho trạng thái và thành phần xác minh của AS | Tra bản ghi token mà không cần lưu raw bearer secret trong database |
| **Metadata** | AS và RS được cấp quyền qua introspection | Quyết định `active`, audience, scope, subject, hạn và chính sách |

Ví dụ **trước khi lưu**, AS vừa tạo một giá trị raw:

```text
raw_access_token = "opq_example_X2p7aQ9..."
```

Ví dụ **sau khi lưu**, bản ghi nội bộ có thể trông như sau:

```json
{
  "lookup_key": "HMAC_SHA256_HEX_EXAMPLE_NOT_A_REAL_DIGEST",
  "client_id": "sales-portal",
  "subject": "user-123",
  "audience": ["orders-api"],
  "scopes": ["orders.read"],
  "issued_at": "2026-12-05T02:00:00Z",
  "expires_at": "2026-12-05T02:15:00Z",
  "revoked_at": null
}
```

Giá trị `lookup_key` và thời gian là mô phỏng cấu trúc, **không phải HMAC của chuỗi ví dụ**. Với cách lưu HMAC, AS tính fingerprint từ raw token mà RS trình khi introspect, rồi tìm bản ghi bằng fingerprint đã lưu. Khóa HMAC phải được bảo vệ độc lập với cơ sở dữ liệu; phải có kế hoạch luân chuyển khóa nếu thay đổi cách tạo fingerprint.

**So sánh quan trọng:** từ phía client, token vẫn là chuỗi raw ban đầu; từ phía database, không cần lưu raw token để tra cứu. Việc “token biến thành hash” chỉ là **biểu diễn lưu trữ**, không phải yêu cầu client đổi sang gửi hash. Nếu client gửi fingerprint thay raw token, đó là **một credential khác** và thông thường sẽ không được AS công nhận.

Một hash thuần như SHA-256 có thể dùng làm khóa tra cứu khi token có entropy đủ mạnh, nhưng HMAC bổ sung lớp bí mật riêng cho lookup key nếu kho dữ liệu bị lộ. Không coi fingerprint là bí mật có thể thay cho TLS, phân quyền cơ sở dữ liệu hoặc giới hạn quyền token.

## 4. Trước và sau khi gọi API: token không đổi, bối cảnh xác minh đổi

Client dùng `Authorization: Bearer` theo RFC 6750:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_example_X2p7aQ9
Accept: application/json
```

Khi RS nhận token, nó không thể tin rằng token hợp lệ chỉ vì giá trị không rỗng hoặc có một tiền tố quen thuộc. Với opaque access token, RS thường gửi token qua TLS tới **introspection endpoint** của AS bằng thông tin xác thực dành cho chính RS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_example_X2p7aQ9&token_type_hint=access_token
```

`Basic` ở đây chỉ là placeholder minh họa cơ chế xác thực; AS có thể yêu cầu phương thức khác. Không gửi token lên URL hoặc log. Sau khi kiểm tra bản ghi và chính sách, AS có thể trả:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "exp": 1924992000
}
```

`exp` và các định danh chỉ là ví dụ. Theo RFC 7662, **`active` là trường cốt lõi**; các thuộc tính khác có thể vắng mặt tùy AS và quyền của RS. RS cần hợp đồng xác minh rõ ràng về audience, scope, hạn và các ràng buộc cần thiết. Nếu thiếu metadata bắt buộc, RS không được tự suy đoán quyền.

| Trước introspection | Sau introspection |
| --- | --- |
| RS chỉ có chuỗi opaque do client gửi | RS có kết quả đáng tin cậy từ AS nếu endpoint trả thành công và đã xác thực nguồn |
| Chưa biết trạng thái token | Có `active: true` hoặc `active: false` |
| Chưa biết token có được cấp cho API này | Có thể đối chiếu `aud=orders-api` nếu AS công bố theo hợp đồng |
| Chưa biết scope | Có thể kiểm tra `orders.read` sau khi nhận metadata |
| Chưa thể quyết định quyền trên bản ghi | Vẫn phải kiểm tra **tenant, chủ sở hữu và chính sách nghiệp vụ** tại RS |

Kết quả introspection không “giải mã” chuỗi token thành một token khác. RS đang **tham vấn máy chủ cấp token về trạng thái**, sau đó tự thực hiện phân quyền. Khi thiếu scope để gọi `POST /orders`, RS thường trả `403 insufficient_scope` dù token có thể vẫn đang `active: true`.

## 5. Trước và sau khi refresh: access token cũ và token mới

**Refresh token** là một credential khác access token, chỉ được gửi cho **token endpoint** của AS. Client có thể dùng refresh token hợp lệ để xin access token mới theo scope/audience và chính sách cho phép. Không được gửi refresh token tới Resource Server như bearer access token.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant RS as orders-api
    C->>AS: Grant hợp lệ để lấy access token T1
    AS-->>C: T1 (opaque), expires_in=900
    C->>RS: Bearer T1
    RS-->>C: 200 sau khi xác minh và phân quyền
    C->>AS: grant_type=refresh_token (nếu được cấp)
    AS->>AS: Kiểm tra refresh, ràng buộc, scope và audience
    AS-->>C: Access token T2 mới (+ refresh token mới nếu có rotation)
    C->>RS: Bearer T2
    RS-->>C: 200 nếu T2 hợp lệ và đủ quyền
```

Ví dụ bảng đối chiếu hai token được phát hành:

| Thuộc tính | Access token T1, trước refresh | Access token T2, sau refresh |
| --- | --- | --- |
| Giá trị raw | `opq_example_T1...` | `opq_example_T2...` — **mới, không đoán được từ T1** |
| Thời điểm phát hành | 09:00 | 09:10 |
| Thời hạn minh họa | 09:15 | 09:25, nếu TTL vẫn là 15 phút |
| Scope | `orders.read` | Có thể giữ `orders.read` hoặc **hẹp hơn** do chính sách |
| Audience | `orders-api` | Chỉ audience còn được grant/chính sách cho phép |
| Trạng thái T1 | Hoạt động khi mới phát hành | **Không mặc nhiên bị thu hồi** chỉ vì đã cấp T2 |
| Trạng thái T2 | Chưa tồn tại | Hoạt động nếu AS phát hành thành công |

Các mốc giờ là ví dụ; mỗi AS có chính sách riêng. **Làm mới access token không đồng nghĩa tự động thu hồi access token cũ**. AS có thể chọn vô hiệu hóa T1 khi phát hành T2, nhưng đó là chính sách được thiết kế thêm. Tương tự, **refresh token rotation** là việc thay refresh token cũ bằng refresh token mới, không phải việc “sửa ký tự” trong access token.

Nếu scope hoặc quyền đã bị thu hẹp, T2 không nên được cấp quyền vượt phạm vi refresh grant ban đầu chỉ vì client gửi yêu cầu mới. Những thay đổi quyền cần có chính sách xử lý T1 đang còn hạn, nhất là với API nhạy cảm.

## 6. Trước và sau khi thu hồi: chuỗi token vẫn thế, `active` thay đổi

Giả sử AS phát hành access token **T1** cho `orders-api` lúc 10:00, thời hạn 15 phút. Tại 10:03, AS thu hồi T1 vì người dùng đăng xuất hoặc token bị nghi lộ.

| Mốc | Token raw T1 | Bản ghi AS | Introspection không dùng cache cũ |
| --- | --- | --- | --- |
| 10:00 — vừa cấp | `opq_example_T1...` | `revoked_at = null`; chưa hết hạn | `active: true` nếu đáp ứng chính sách |
| 10:02 — đang sử dụng | **Không đổi** | Vẫn hoạt động | `active: true` |
| 10:03 — AS thu hồi | **Không đổi** | `revoked_at = 10:03` | `active: false` sau khi trạng thái thu hồi được áp dụng |
| 10:04 — client còn giữ T1 | **Không đổi** | Đã thu hồi | `active: false`; RS phải từ chối |
| 10:15 — hết hạn tự nhiên | **Không đổi** | Hết hạn và đã thu hồi | `active: false` |

AS có thể quản lý trạng thái khác với `revoked_at`, nhưng logic chấp nhận token phải xem xét cả thu hồi và hết hạn. Theo RFC 7662, AS thường chỉ công bố cho RS:

```json
{
  "active": false
}
```

**Không cần đổi giá trị raw token để thu hồi.** Client có thể tiếp tục gửi đúng chuỗi T1, nhưng nếu RS biết T1 không còn hoạt động thì phải từ chối, thường với HTTP `401 invalid_token`.

Lưu ý: việc AS xác nhận thu hồi không bảo đảm RS nhận biết *tức thời* nếu RS **cache** kết quả introspection cũ. Sự khác biệt giữa “trạng thái tại AS” và “trạng thái RS đang dùng” là vấn đề thiết kế cần kiểm soát.

## 7. Trước và sau khi hết hạn: không có “token tự phân rã”

Với token có `expires_at = 10:15`:

```text
10:14:59  raw=T1, thời gian còn hạn, nhưng T1 vẫn có thể đã bị thu hồi
10:15:00  raw=T1, đã đến hạn, không được chấp nhận theo chính sách hết hạn
10:15:01  raw=T1, vẫn là cùng chuỗi, không biến thành chuỗi khác
```

`expires_in` trong token response cho client biết thời gian sống được công bố từ thời điểm cấp token; nó không phải bằng chứng token chắc chắn còn hoạt động cho đến giây cuối cùng. Trên RS, việc xác minh thời hạn phải dựa trên nguồn tin cậy (introspection, hoặc claim `exp` đã xác minh ở JWT), cùng chính sách bù sai lệch đồng hồ hợp lý.

Client có thể chủ động xin token mới khi T1 gần hết hạn. Nếu RS trả `401 invalid_token`, client chỉ nên thử refresh và gửi lại **có giới hạn** khi có quyền làm mới. Khi RS trả `403 insufficient_scope`, việc xin lại access token có cùng scope cũ thường không giải quyết vấn đề; có thể cần luồng xin quyền khác.

## 8. So sánh trước/sau khi cấp token cho API khác

Audience và scope gắn với **quyết định cấp quyền**, không thể được sửa bằng cách chỉnh chuỗi opaque token ở client.

| Tiêu chí | Token T-orders đã cấp | Token T-billing được cấp mới |
| --- | --- | --- |
| Đối tượng nhận | `orders-api` | `billing-api` |
| Scope | `orders.read` | `invoices.read` nếu được phép |
| Giá trị raw | `opq_example_orders...` | `opq_example_billing...` |
| Cách có token | Grant OAuth ban đầu | Grant phù hợp hoặc token exchange theo RFC 8693 nếu AS hỗ trợ |
| RS chấp nhận | `orders-api` nếu mọi điều kiện đều đạt | `billing-api` nếu mọi điều kiện đều đạt |

Không gửi T-orders tới billing-api và hy vọng API “hiểu là cũng có quyền”. Nếu một service A cần gọi service B, AS có thể hỗ trợ **token exchange** để cấp token mới có audience B và scope giới hạn, sau khi xác thực bên yêu cầu và kiểm tra chính sách ủy quyền. Việc đổi này **không tự xảy ra** khi chuyển tiếp bearer token.

Kể cả khi token được cấp đúng audience và scope, RS vẫn phải kiểm tra quyền trên đối tượng, tổ chức và người dùng. Ví dụ scope `orders.read` không đồng nghĩa người dùng được đọc đơn của tenant khác.

## 9. So sánh opaque token và JWT: “trước/sau” không phải chuyển đổi định dạng

Opaque và JWT là hai **cách biểu diễn access token**, không phải hai giai đoạn bắt buộc của cùng token.

| Khía cạnh | Opaque access token | JWT access token |
| --- | --- | --- |
| Giá trị client nhìn thấy | Chuỗi không tự mô tả theo cấu trúc công khai | JWT có cấu trúc, thường là JWS ký |
| Scope/audience/thời hạn | RS thường nhận qua introspection hoặc nguồn kiểm tra đáng tin | RS đọc claim **sau khi xác minh chữ ký và điều kiện tin cậy** |
| Thu hồi | AS có thể trả `active: false`, phụ thuộc cache tại RS | Chữ ký hợp lệ không tự cho biết token bị thu hồi sau phát hành |
| Tính bí mật metadata | Chuỗi opaque không tiết lộ metadata theo cú pháp chung | Payload JWT ký thường đọc được, **không được mã hóa bí mật** |
| Chi phí | Có thể cần request introspection, giảm bằng cache | RS xác minh chữ ký cục bộ; quản lý JWKS/khóa ký |
| Bearer/replay | Nếu token bị lấy cắp còn hiệu lực, có nguy cơ bị phát lại | Cũng có nguy cơ phát lại nếu JWT dùng dưới dạng bearer |

Không có bước chuẩn “chuyển opaque token thành JWT bằng decode” hoặc “lấy JWT rồi hash thành opaque token” trên client. Nếu kiến trúc cần đổi dạng token (ví dụ token bên ngoài opaque, token nội bộ JWT), việc **phát hành token mới** phải do thành phần có thẩm quyền thực hiện theo cơ chế phù hợp, như token exchange hoặc phát hành nội bộ được bảo vệ.

## 10. Cache introspection: so sánh trạng thái tại AS với nhận thức tại RS

Giả sử RS cache introspection `active: true` của T1 trong 30 giây. AS thu hồi T1 sau khi cache được tạo 5 giây:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: Bearer T1
    RS->>AS: Introspection T1
    AS-->>RS: active=true, aud, scope, exp
    Note over RS: Cache tối đa 30 giây theo policy
    AS->>AS: Thu hồi T1 (active=false)
    C->>RS: Bearer T1 lần nữa
    Note over RS: Có thể còn dùng cache active=true
    RS->>RS: Vẫn phải kiểm tra audience/scope/quyền
    Note over RS: Cache hết TTL
    C->>RS: Bearer T1
    RS->>AS: Introspection lại
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

**Trước khi thu hồi**, AS và cache RS đều có thể coi token đang hoạt động. **Ngay sau khi thu hồi**, AS đã biết T1 không hoạt động nhưng RS có thể vẫn đang sử dụng dữ liệu cũ cho tới TTL; **sau khi cache hết hạn và introspection lại**, RS mới nhìn thấy `active: false`. Chuỗi T1 **không đổi ở cả ba mốc**.

Thiết kế cache an toàn cần:

1. Chỉ cache dữ liệu từ **AS đã xác thực**; ràng buộc lookup với token/fingerprint, issuer và bối cảnh kiểm tra audience/resource.
2. Giới hạn **TTL ngắn**, không vượt thời gian hiệu lực còn lại; trường hợp metadata thiếu `exp` phải có chính sách TTL cụ thể.
3. Với API nhạy cảm hoặc yêu cầu thu hồi nhanh, cân nhắc TTL rất ngắn, không cache hoặc cơ chế invalidation chủ động.
4. Không dùng token raw làm cache key dễ lộ qua log/metric; hạn chế lưu metadata nhạy cảm ngoài ranh giới tin cậy.
5. **Không tự kéo dài TTL** khi AS gặp sự cố, trừ khi có chính sách ngoại lệ được thiết kế rõ ràng và đánh giá rủi ro.

TTL ví dụ 30 giây là giá trị minh họa, **không phải khuyến nghị chung** cho mọi API.

## 11. Trước và sau khi AS không sẵn sàng: tình trạng xác minh chưa rõ

Một lỗi thường gặp là coi “không introspect được” tương đương “token còn hợp lệ theo lần trước”. Cần phân biệt rõ:

| Tình huống | AS trả lời gì? | RS nên làm gì? |
| --- | --- | --- |
| Token thực sự bị thu hồi | `active: false` | Từ chối token, thường `401 invalid_token` |
| Token hoạt động, đủ metadata | `active: true` và metadata cần thiết | Tiếp tục kiểm tra audience/scope/quyền rồi mới cho phép |
| Introspection timeout, **không có cache còn hạn** | Không có kết quả đáng tin cậy | Không cấp quyền; có thể trả `503` theo chính sách API |
| Introspection timeout, **có cache còn trong TTL đã phê duyệt** | Chưa có thông tin mới | Chỉ sử dụng cache theo policy và tiếp tục kiểm tra quyền nghiệp vụ |
| Có cache nhưng **đã hết TTL** | Kết quả cũ không còn đủ tin cậy | Không mặc định dùng lại; thực hiện xử lý lỗi phụ thuộc |

Trong trường hợp AS lỗi, **token raw vẫn không đổi**; điều thay đổi là khả năng RS xác minh trạng thái. Dùng timeout, retry giới hạn, backoff, circuit breaker và đo tỷ lệ lỗi introspection giúp tăng khả năng chịu lỗi. Không biến `503` do xác minh không khả dụng thành `401` do token bị thu hồi nếu chưa có bằng chứng.

## 12. Tình huống xuyên suốt: nhìn T1 trước/sau năm mốc

Giả sử client `sales-portal` được cấp **opaque bearer access token T1** cho `orders-api`, scope `orders.read`, TTL 15 phút. AS dùng lookup HMAC và RS cache introspection tối đa 10 giây theo chính sách giả định.

| Mốc | Điều xảy ra | Token mà client giữ | Bản ghi / kết quả xác minh |
| --- | --- | --- | --- |
| **09:00** | AS cấp T1 | `T1` raw mới | Fingerprint T1, scope/audience, `exp=09:15`, active |
| **09:01** | Client gọi `GET /orders/42` | **Vẫn T1** | RS introspect, `active: true`, kiểm tra quyền bản ghi |
| **09:05** | Client refresh hợp lệ và nhận T2 | `T2` raw mới; có thể vẫn còn T1 ở client nếu chưa xóa | T2 có fingerprint/trạng thái riêng; T1 không tự bị thu hồi |
| **09:06** | AS thu hồi T1 do chính sách | T1 nếu còn bản sao **không đổi** | AS đánh dấu T1 không hoạt động; RS nhận biết theo cache |
| **09:15** | T1 vượt thời hạn | T1 vẫn giữ cùng chuỗi nếu chưa được xóa | `active: false`; T2 được đánh giá theo trạng thái riêng |

Điểm mấu chốt: **không thể đoán T2 từ T1**, không thể suy scope và audience từ nội dung T1, và **không dùng fingerprint thay raw token** để gọi API. Khi T1 bị thu hồi hoặc hết hạn, mã token không đổi nhưng **quyền sử dụng mất đi**.

### Một lỗi triển khai dễ gây sự cố

Đội phát triển lưu token raw trong log để “so sánh trước/sau” khi debug. Việc này biến log thành kho bearer credential mà bất kỳ ai truy cập được cũng có thể phát lại token khi còn hạn.

Cách thay thế: dùng **request/correlation ID**, định danh bản ghi nội bộ không phải credential hoặc fingerprint có kiểm soát để nối các sự kiện phát hành, introspection, refresh và thu hồi. Không gửi access token, refresh token hay authorization code vào log, URL, analytics hoặc hệ thống theo dõi lỗi.

## 13. Checklist để so sánh token đúng cách

- Xác định mốc “trước” và “sau” là **thao tác phát hành, lưu trữ, sử dụng, xác minh, refresh, thu hồi hay hết hạn**.
- Nếu là **cùng một token raw**, không suy ra nội dung chuỗi thay đổi sau introspection, revocation hoặc expiration.
- Nếu là **token mới**, bảo đảm CSPRNG tạo giá trị độc lập, AS quyết định scope/audience và ghi metadata thành công trước khi trả token.
- Phân biệt raw bearer token với **fingerprint trong kho lưu trữ**; RS vẫn nhận raw token, AS tự tính lookup key để xác minh.
- Không đánh đồng **access token rotation** với **refresh token rotation**; chính sách thu hồi access token cũ phải được định nghĩa riêng.
- Không suy quyền bằng cách decode hoặc parse chuỗi opaque token; lấy metadata từ AS/cơ chế xác minh tin cậy.
- Tại RS luôn kiểm tra **active, audience, scope, thời hạn và quyền tài nguyên**; không cho phép chỉ dựa trên việc token “có vẻ đúng định dạng”.
- Mô hình cache cần nêu rõ độ trễ tối đa phát hiện thu hồi và hành vi khi AS timeout.
- Không lưu raw token vào log hoặc nơi client bên thứ ba có thể đọc; khi so sánh hệ thống dùng định danh quan sát **không phải credential**.

### Câu hỏi tự kiểm tra

1. Khi AS trả `active: false` sau khi token bị thu hồi, client phải nhận một chuỗi raw token đã bị chỉnh sửa hay không?
2. Vì sao `HMAC_SHA256(token)` trong kho lưu trữ **không phải** giá trị client nên gửi đến RS?
3. Khi refresh token được dùng để cấp access token T2, T1 có tự động mất hiệu lực không?
4. Nếu RS cache `active: true` trong 30 giây, điều gì xảy ra khi AS thu hồi token sau 5 giây?
5. Token dành cho `orders-api` có thể được client đổi một vài ký tự để sử dụng tại `billing-api` không?
6. Một JWT access token được ký có giống opaque token ở đặc điểm bearer và nguy cơ bị replay không?

**Ghi nhớ:** khi so sánh opaque token “trước/sau”, cần tách ba thứ: **giá trị raw mà client đang nắm**, **bản ghi và trạng thái tại Authorization Server**, và **quyết định đã xác minh của Resource Server**. Phát hành/refresh/token exchange có thể tạo token mới; introspection, revocation và expiry chỉ thay đổi trạng thái hoặc cách đánh giá token cũ. Sự phân biệt này giúp triển khai quản lý scope, audience, thời hạn, caching và chịu lỗi an toàn.

**Tài liệu chuẩn tham khảo:** RFC 6749 (The OAuth 2.0 Authorization Framework); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 7009 (Token Revocation); RFC 7662 (Token Introspection); RFC 8693 (Token Exchange); RFC 8707 (Resource Indicators); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (OAuth 2.0 Security Best Current Practice).
