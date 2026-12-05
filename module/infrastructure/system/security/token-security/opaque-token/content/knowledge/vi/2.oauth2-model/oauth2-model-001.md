# OAuth 2.0 giải quyết bài toán nào?

## 1. Bài toán gốc: cho phép truy cập có giới hạn mà không chia sẻ mật khẩu

Giả sử một nhân viên đang dùng ứng dụng lập lịch và muốn ứng dụng đó đọc các sự kiện trong lịch công việc của mình. Nếu chưa có cơ chế ủy quyền phù hợp, người dùng có thể bị yêu cầu nhập tên đăng nhập và mật khẩu của dịch vụ lịch vào ứng dụng lập lịch. Cách làm này tạo ra nhiều vấn đề:

- **Lộ thông tin đăng nhập:** ứng dụng bên thứ ba biết mật khẩu có thể dùng mật khẩu đó để đăng nhập như chính người dùng.
- **Quyền quá rộng:** chỉ cần đọc lịch nhưng ứng dụng có thể nhận toàn bộ quyền mà tài khoản đang có.
- **Khó giới hạn và thu hồi:** đổi mật khẩu để cắt quyền ứng dụng có thể làm gián đoạn cả những phiên đăng nhập hợp lệ khác.
- **Khó kiểm toán:** dịch vụ lịch khó phân biệt thao tác của người dùng với thao tác thay mặt người dùng của một ứng dụng cụ thể.
- **Khó mở rộng:** mỗi tích hợp phải tự nghĩ cách lưu, truyền và kiểm soát thông tin đăng nhập.

**OAuth 2.0** là một *khung ủy quyền* (authorization framework), được chuẩn hóa chủ yếu trong RFC 6749, giúp ứng dụng nhận **quyền truy cập có giới hạn** vào một tài nguyên thông qua **access token**, thay vì phải nhận mật khẩu của chủ tài nguyên. Máy chủ cấp quyền có thể giới hạn token theo phạm vi thao tác, dịch vụ đích và thời gian hiệu lực. Khi cần, quyền đã cấp có thể được chấm dứt mà không phải đổi mật khẩu người dùng.

Mục tiêu của OAuth 2.0 không chỉ dành cho ứng dụng bên thứ ba. Nó còn cung cấp mô hình cấp quyền dùng chung cho ứng dụng web, ứng dụng di động, API và giao tiếp giữa các dịch vụ trong hệ thống phân tán.

## 2. OAuth 2.0 giải quyết những việc gì — và không giải quyết việc gì?

| Nhu cầu | OAuth 2.0 hỗ trợ như thế nào? | Giới hạn cần hiểu |
| --- | --- | --- |
| Không đưa mật khẩu người dùng cho ứng dụng gọi API | Ứng dụng lấy access token từ Authorization Server theo một luồng được cho phép | Nếu token bị lộ, kẻ khác vẫn có thể dùng nó khi token là *bearer token* |
| Cấp quyền tối thiểu | Dùng `scope` để giới hạn nhóm hành động; dùng `audience`/resource để ràng buộc API đích khi hệ thống hỗ trợ | API vẫn phải kiểm tra quyền trên từng tài nguyên cụ thể |
| Giới hạn thời gian truy cập | Access token có thời hạn; có thể dùng refresh token khi phù hợp | Cần quy trình gia hạn, vòng đời token và thu hồi an toàn |
| Thu hồi hoặc thay đổi quyền | Authorization Server có thể vô hiệu hóa token hoặc khoản cấp quyền; Resource Server cần cách nhận biết trạng thái mới | Độ trễ nhận biết thu hồi phụ thuộc cách xác minh và cơ chế cache |
| Gọi API giữa các dịch vụ | `client_credentials` cho phép ứng dụng có danh tính riêng lấy token | Trường hợp này không đại diện cho một người dùng đang đồng ý cấp quyền |
| Xác thực người dùng để đăng nhập ứng dụng | Không phải mục tiêu của OAuth 2.0 | **OpenID Connect (OIDC)** bổ sung lớp xác thực danh tính và `ID token` |

Phân biệt ba câu hỏi:

1. **Authentication (xác thực):** Ai đang đăng nhập? Ví dụ: xác minh người dùng bằng mật khẩu, passkey hoặc phương thức khác.
2. **Authorization (ủy quyền):** Ứng dụng hoặc chủ thể này được phép làm gì? Đây là vấn đề OAuth 2.0 tập trung giải quyết.
3. **Kiểm soát truy cập ở API:** Với tài nguyên cụ thể này, chủ thể có được thực hiện thao tác hay không? Resource Server phải tự thực thi chính sách này.

Một access token cho phép gọi API **không tự động chứng minh danh tính người dùng đang đăng nhập vào ứng dụng khách**. Không dùng access token thay cho ID token của OIDC hoặc suy ra rằng mọi access token đều gắn với người dùng.

## 3. Bốn vai trò trong mô hình OAuth 2.0

| Vai trò | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Resource Owner** (chủ tài nguyên) | Có khả năng cho phép truy cập tài nguyên được bảo vệ | Nhân viên sở hữu lịch công việc |
| **Client** (ứng dụng khách) | Muốn thực hiện lời gọi API, với quyền riêng hoặc quyền được ủy quyền | Ứng dụng lập lịch |
| **Authorization Server (AS)** | Xác thực và kiểm soát việc cấp quyền theo luồng tương ứng; phát hành token | Dịch vụ cấp token tập trung |
| **Resource Server (RS)** | Lưu trữ/cung cấp tài nguyên và kiểm tra token, chính sách trước khi trả dữ liệu | API lịch |

Các vai trò là **vai trò logic**: AS và RS có thể được triển khai trong các sản phẩm hay cụm dịch vụ khác nhau; không bắt buộc tương ứng với bốn máy chủ vật lý.

Trong luồng người dùng cấp quyền, Resource Owner thường là người dùng. Với `client_credentials`, ứng dụng lấy token cho chính nó nên **không có bước người dùng tương tác hoặc đồng ý cấp quyền**; quyền của ứng dụng được quản trị theo chính sách hệ thống.

## 4. Token thay đổi cách phân quyền ra sao?

Sau khi cấp quyền, Client mang access token trong mỗi yêu cầu đến RS, thông dụng qua header:

```http
GET /v1/events HTTP/1.1
Host: calendar-api.example.test
Authorization: Bearer <access-token>
```

RS cần quyết định liệu yêu cầu có được phép dựa trên **hiệu lực của token** và **chính sách truy cập**:

- **Token còn hợp lệ?** Có được AS phát hành hoặc thừa nhận, chưa hết hạn, chưa bị vô hiệu hóa, và đúng những ràng buộc cần thiết?
- **Token dùng cho đúng API?** `audience` (đối tượng nhận token), nếu được cung cấp, phải phù hợp RS hiện tại. Token cho API A không được mặc nhiên dùng ở API B.
- **Token có đủ quyền thao tác?** Ví dụ `calendar.read` cho phép đọc lịch, không đồng nghĩa `calendar.write`.
- **Chủ thể có quyền trên đối tượng này?** Token đủ `scope` chưa chắc có quyền đọc lịch của một đồng nghiệp bất kỳ. RS còn phải kiểm tra chủ sở hữu, tổ chức, vai trò hoặc chính sách nghiệp vụ.

`scope`, `audience` và **thời hạn** trả lời các khía cạnh khác nhau:

| Ràng buộc | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| Scope | Được làm loại thao tác nào? | `calendar.read`, `calendar.write` |
| Audience/resource | Được gửi đến API nào? | `https://calendar-api.example.test` |
| Expiration (`exp`) | Có giá trị tới khi nào? | Token hết hạn sau 10 phút |
| Chủ thể/Client | Ai đang sử dụng hoặc được đại diện? | `sub`, `client_id` nếu có |
| Chính sách của RS | Có được làm trên bản ghi cụ thể không? | Chỉ đọc lịch của chính mình |

**Không đồng nhất scope với quyền trên mọi bản ghi.** Một lỗ hổng phân quyền vẫn có thể xảy ra dù token được xác minh hoàn toàn đúng, nếu API bỏ qua kiểm tra quyền trên đối tượng.

## 5. Ví dụ đầy đủ: cấp quyền bằng Authorization Code + PKCE

Với một ứng dụng có người dùng tương tác, một lựa chọn phổ biến trong thiết kế mới là **Authorization Code Flow kết hợp PKCE**. Luồng khái quát:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant A as Authorization Server
    participant R as Resource Server
    U->>C: Yêu cầu kết nối lịch
    C->>A: Chuyển hướng /authorize (scope, state, PKCE challenge)
    A->>U: Xác thực và xin quyền khi cần
    U-->>A: Đồng ý theo chính sách
    A-->>C: Redirect với authorization code và state
    C->>A: POST /token (code, code_verifier)
    A-->>C: Access token (và refresh token nếu được cấp)
    C->>R: GET /events + Authorization: Bearer token
    R->>A: Introspection nếu access token là opaque và RS dùng introspection
    A-->>R: Trạng thái và thuộc tính token
    R-->>C: Dữ liệu được phép truy cập
```

Diễn giải từng bước:

1. Client yêu cầu các quyền cần thiết, ví dụ `calendar.read`. Ứng dụng tạo `state` để liên kết yêu cầu với phiên bắt đầu, đồng thời tạo `code_verifier` và `code_challenge` cho PKCE.
2. Trình duyệt chuyển người dùng tới AS. AS xác thực người dùng và kiểm tra việc cấp quyền theo chính sách, có thể hiển thị màn hình đồng ý. Client **không nhìn thấy mật khẩu** của người dùng.
3. AS chuyển hướng về `redirect_uri` đã đăng ký với **authorization code** ngắn hạn. Client kiểm tra `state` rồi đổi code lấy token tại token endpoint, kèm `code_verifier` để AS kiểm tra PKCE.
4. Client gọi RS bằng access token. RS xác minh token và kiểm tra quyền trước khi trả dữ liệu.

Authorization code chỉ là mã **đổi lấy token**, không phải access token để gọi API. PKCE giảm nguy cơ kẻ khác dùng authorization code bị đánh cắp; `state` giúp bảo vệ luồng chuyển hướng khỏi việc gắn nhầm phản hồi vào phiên yêu cầu. `redirect_uri`, quyền của Client và các bước kiểm tra liên quan vẫn phải được cấu hình nghiêm ngặt.

Ở cấp giao thức, token có thể được cấp ở dạng opaque hoặc JWT tùy AS và thiết kế hệ thống. **OAuth 2.0 không bắt buộc access token là JWT.**

### Trường hợp không có người dùng: Client Credentials

Khi một dịch vụ đồng bộ nội bộ gọi API báo cáo bằng quyền riêng của nó, có thể sử dụng grant `client_credentials`:

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports.read
```

AS xác thực Client và chỉ cấp quyền trong phạm vi nó được phép. Không nên gắn giả một `sub` người dùng vào token loại này; RS cần phân biệt quyền của **dịch vụ** với quyền **được ủy quyền từ người dùng**. Token cấp từ một grant cũng không mặc nhiên có mọi thuộc tính hay quyền của grant khác.

## 6. Vì sao cần hiểu opaque access token và introspection?

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, mục tiêu là hiểu cách bảo vệ API bằng **opaque access token**: token có dạng chuỗi mà RS không thể tự giải mã để suy ra thông tin cấp quyền. Với loại token tham chiếu thường gặp, AS lưu hoặc quản lý trạng thái liên quan tới token và cung cấp cách tra cứu. Việc chuỗi token “trông như ngẫu nhiên” **không đủ để chứng minh token có độ an toàn cao**; hệ thống phát hành cần bảo đảm tính khó đoán, bí mật và quản lý vòng đời phù hợp.

Ví dụ Client nhận token minh họa:

```json
{
  "access_token": "otk_M4x7_example_only",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "calendar.read"
}
```

RS không được tự cắt chuỗi, đoán người dùng từ tiền tố `otk_`, hoặc coi một token có cú pháp giống ví dụ là hợp lệ. Khi sử dụng **OAuth 2.0 Token Introspection (RFC 7662)**, RS gửi token đến endpoint introspection của AS qua kênh được bảo vệ, đồng thời xác thực chính RS theo phương thức mà AS yêu cầu.

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=otk_M4x7_example_only&token_type_hint=access_token
```

Phản hồi *minh họa* cho token còn hoạt động:

```json
{
  "active": true,
  "scope": "calendar.read",
  "client_id": "scheduler-app",
  "sub": "user-123",
  "aud": ["https://calendar-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

Các thuộc tính ngoài `active` tùy loại token và cấu hình AS; **không phải token nào cũng có `sub`, `aud` hay mọi trường trong ví dụ**. AS có thể trả về:

```json
{ "active": false }
```

Đây là kết quả token **không hoạt động đối với bên đang introspect**; RS không nên cố phân biệt hoặc tiết lộ token chưa từng tồn tại, đã hết hạn hay đã bị thu hồi nếu AS không cung cấp thông tin đó.

Quyết định tại RS có thể mô tả bằng giả mã:

```text
token = đọc bearer token từ Authorization header
metadata = introspect_or_get_valid_cache_entry(token)

if metadata không thể được xác minh:
    từ chối truy cập (có thể trả 503 nếu AS tạm lỗi)
if metadata.active != true:
    trả 401
if metadata.exp đã hết hạn:
    trả 401
if issuer được cung cấp và khác issuer tin cậy:
    trả 401
if audience được cung cấp và không chứa định danh API hiện tại:
    trả 401
if chính sách yêu cầu ràng buộc audience mà metadata không có:
    trả 401
if "calendar.read" không có trong scope:
    trả 403
if chủ thể không có quyền đọc lịch cụ thể:
    trả 403

trả dữ liệu lịch
```

Điểm cốt lõi: **`active: true` mới chỉ là điều kiện cần**. RS còn phải kiểm tra các ràng buộc được áp dụng trong hợp đồng bảo mật giữa AS và RS. Việc AS hỗ trợ `audience` và `resource` có thể khác nhau theo sản phẩm; phải thống nhất chính sách *phát hành* và *xác minh*, không tự xem thuộc tính bị thiếu là hợp lệ.

Introspection endpoint cũng phải có cơ chế xác thực và phân quyền bên gọi; nếu mở công khai, endpoint có thể làm lộ thông tin token. Luôn sử dụng TLS và không ghi access token hay bí mật Client vào log.

## 7. Opaque token khác JWT ở đâu?

| Khía cạnh | Opaque access token | JWT access token |
| --- | --- | --- |
| Nội dung Client/RS nhìn thấy | Chuỗi không có cấu trúc công khai đáng tin cậy để tự diễn giải | Có phần header/payload chứa các claim ở dạng mã hóa Base64URL |
| Cách RS xác minh thường gặp | Gọi introspection hoặc dùng một cơ chế tra cứu trạng thái đáng tin cậy | Xác minh chữ ký và các claim bắt buộc bằng khóa của issuer |
| Phụ thuộc AS trên mỗi yêu cầu | Có thể có; cache giúp giảm số lần tra cứu | Thường xác minh cục bộ khi có khóa cần thiết |
| Thu hồi trước hạn | Thuận tiện nếu AS quản lý trạng thái và RS nhìn thấy thay đổi kịp thời | Thường cần token ngắn hạn, danh sách chặn hoặc kiểm tra trạng thái bổ sung |
| Rủi ro để lộ dữ liệu từ token | Thường ít lộ claim trực tiếp qua chuỗi token | Payload JWT ký thông thường **không được mã hóa**, có thể bị đọc |
| Đánh đổi vận hành | Độ trễ, khả dụng introspection, kiểm soát cache | Quản lý khóa/JWKS, kiểm tra claim, khó phản ánh thu hồi tức thời |

JWT là **định dạng token**; OAuth 2.0 là **mô hình ủy quyền**. Không nên xem chúng là hai giao thức cạnh tranh. JWT cũng có thể được đưa vào một hệ thống cần introspection; opaque token có thể dùng trong nhiều grant OAuth 2.0. Việc chọn định dạng token nên dựa vào khả năng thu hồi, yêu cầu latency, giới hạn lộ claim, khả năng vận hành và mô hình tin cậy.

## 8. Thời hạn, thu hồi và cache: bài toán giữa an toàn và hiệu năng

Việc xác minh token opaque qua mạng mang lại sự linh hoạt cho AS, đồng thời tạo phụ thuộc vận hành. Cần thiết kế toàn bộ vòng đời token:

**Cấp và sử dụng:** AS cấp token có thời gian sống phù hợp mức nhạy cảm của API. Client chỉ gửi bearer token qua HTTPS, giới hạn nơi lưu trữ và chống rò rỉ qua log, URL, hệ thống theo dõi hoặc lỗi ứng dụng. Bearer token cho phép bất kỳ bên giữ token sử dụng nó cho tới khi các ràng buộc khác ngăn chặn; với yêu cầu cao có thể cân nhắc cơ chế ràng buộc token với bên gửi như mTLS hoặc DPoP khi hạ tầng hỗ trợ.

**Gia hạn:** access token hết hạn thì Client lấy token mới qua quy trình phù hợp. Refresh token (nếu AS cấp) là bí mật có giá trị lớn, cần bảo vệ, giới hạn quyền và xem xét quay vòng (rotation) theo loại Client; không gửi refresh token tới RS.

**Thu hồi:** khi người dùng ngắt kết nối ứng dụng, quản trị viên khóa Client hoặc quyền bị rút lại, AS cần cập nhật trạng thái liên quan. RFC 7009 định nghĩa token revocation endpoint, nhưng mức độ hỗ trợ và hiệu ứng lên các token liên quan phụ thuộc AS. Một RS lưu kết quả introspection có thể vẫn chấp nhận token đã thu hồi **cho đến khi cache hết hiệu lực**.

**Cache introspection:** cache được phép khi phù hợp chính sách, nhưng phải coi thời gian giữ kết quả là một phần của cam kết an toàn. Ví dụ hệ thống có giới hạn dữ liệu cũ tối đa 15 giây:

```text
cache_ttl = min(
    15 giây,
    thời_gian_còn_lại_trước_exp,
    giới_hạn_khác_theo_chính_sách
)
```

- Chỉ cache kết quả introspection đã xác thực và được phép sử dụng; khóa cache cần ngăn nhầm lẫn giữa token, issuer/AS, RS và ngữ cảnh tenant khi có.
- Giới hạn TTL theo thời hạn token; cache không được kéo dài hiệu lực vượt `exp`. Ngắn TTL giúp thu hồi lan nhanh hơn nhưng tăng tải và độ trễ introspection.
- Xóa hoặc cập nhật cache khi có tín hiệu thu hồi đáng tin cậy nếu hệ thống hỗ trợ; đừng giả định rằng chỉ cần AS thu hồi là cache tại RS tự biến mất.
- Với kết quả `active: false`, nếu cache âm thì chỉ cache rất ngắn và có chủ đích; cân nhắc thay đổi trạng thái và rủi ro gây từ chối nhầm.
- Tránh lưu token thô trong log, metric, trace hay khóa cache hiển thị công khai; bảo vệ cả bản thân dữ liệu cache.

**Con số 15 giây chỉ là ví dụ thiết kế, không phải yêu cầu của OAuth 2.0.** API thao tác tài chính hoặc dữ liệu nhạy cảm có thể yêu cầu giới hạn chặt hơn; API tra cứu ít rủi ro có thể chọn TTL khác theo đánh giá của hệ thống.

## 9. Nếu Authorization Server hoặc introspection bị lỗi?

Không thể xem “không hỏi được AS” đồng nghĩa “token hợp lệ”. Khi gọi introspection, RS cần timeout ngắn phù hợp, giới hạn số lượt thử, pool kết nối, theo dõi lỗi và kiểm soát tải. Cân nhắc các tình huống:

| Trạng thái | Xử lý gợi ý tại RS |
| --- | --- |
| Introspection trả `active: false` | Từ chối token, thường là HTTP `401 Unauthorized` |
| Token hợp lệ nhưng thiếu scope hoặc không có quyền trên bản ghi | Trả `403 Forbidden`; với scope có thể dùng `WWW-Authenticate` chứa `insufficient_scope` khi phù hợp |
| Token sai audience/issuer hoặc đã hết hạn | Từ chối như token không hợp lệ; không cố cho qua |
| Endpoint introspection timeout hoặc `5xx`, không có kết quả cache còn hạn | **Không cấp quyền truy cập chưa được xác minh**; phản hồi lỗi dịch vụ như `503 Service Unavailable` tùy hợp đồng API |
| Có cache dương còn thời hạn và chính sách cho phép dùng | Có thể dùng bản cache hợp lệ; không được âm thầm kéo dài TTL sau sự cố |

Tách lỗi **token không hợp lệ** khỏi lỗi **hạ tầng xác minh đang gián đoạn** để Client và đội vận hành xử lý đúng. Không nên biến outage thành hàng loạt thông báo “người dùng đăng nhập sai”. Khi API yêu cầu chặn ngay sau thu hồi, tránh cơ chế dùng dữ liệu cache quá hạn trong lúc AS gián đoạn.

Các metric hữu ích gồm tỷ lệ introspection thành công/thất bại, latency theo percentile, tỷ lệ cache hit, số lần từ chối vì scope/audience, tần suất timeout và độ trễ thực tế từ lúc thu hồi đến lúc RS chặn. Metric chỉ nên chứa nhãn an toàn, không chứa token hoặc bí mật xác thực.

## 10. Một tình huống phân quyền thực tế

API `GET /reports/42` yêu cầu scope `reports.read` và audience `https://reports-api.example.test`. Client A nhận token có metadata:

```json
{
  "active": true,
  "client_id": "dashboard-app",
  "sub": "user-123",
  "scope": "reports.read",
  "aud": ["https://reports-api.example.test"],
  "exp": 1893456000
}
```

RS cần xét cả những trường hợp dưới đây:

| Tình huống | Quyết định | Lý do |
| --- | --- | --- |
| Token còn hạn, đúng audience, có `reports.read`, user-123 có quyền trên báo cáo 42 | Cho đọc | Đủ điều kiện token và chính sách nghiệp vụ |
| Token còn hạn nhưng chỉ có `reports.write` | Từ chối | Không có scope đọc bắt buộc |
| Token cấp cho `https://billing-api.example.test` | Từ chối | Không đúng đối tượng nhận |
| Token đúng scope/audience nhưng báo cáo 42 thuộc đơn vị mà user-123 không được truy cập | Từ chối | Scope không thay thế phân quyền theo đối tượng |
| AS đã thu hồi token, introspection trả `active: false` | Từ chối | Quyền token đã chấm dứt |
| AS bị gián đoạn và không có dữ liệu xác minh hợp lệ | Không phục vụ báo cáo | Không thể xác lập quyền truy cập an toàn |

Ví dụ thể hiện điểm mạnh và giới hạn của OAuth 2.0: **AS cấp quyền có thể kiểm soát và RS thực thi quyền đó cho từng API, từng bản ghi**. Nếu RS chỉ kiểm tra token “có tồn tại” thì mô hình chưa giải quyết xong bài toán bảo mật.

## 11. Những nhầm lẫn thường gặp

1. **“OAuth 2.0 là giao thức đăng nhập.”** Không chính xác: OAuth 2.0 quy định ủy quyền; đăng nhập liên kết thường dùng OIDC trên nền OAuth 2.0.
2. **“Access token phải là JWT.”** Không. Opaque access token là lựa chọn hoàn toàn phù hợp nếu có cách xác minh tin cậy.
3. **“`active: true` nghĩa là được gọi mọi API.”** Không. Cần kiểm tra audience, scope và chính sách của tài nguyên.
4. **“Đã dùng HTTPS thì token không thể bị lạm dụng.”** TLS bảo vệ đường truyền; rò rỉ từ log, lưu trữ hoặc ứng dụng bị xâm nhập vẫn có thể khiến bearer token bị dùng trái phép.
5. **“Thu hồi tại AS có hiệu lực tức thì ở mọi RS.”** Không nếu RS đang dùng cache hay cơ chế kiểm tra trạng thái khác; phải thiết kế mức trễ thu hồi chấp nhận được.
6. **“AS luôn trả đầy đủ metadata trong introspection.”** RFC 7662 cho phép các thuộc tính tùy chọn; RS phải định nghĩa rõ điều kiện bắt buộc và xử lý trường bị thiếu.
7. **“Mọi Client đều là ứng dụng đại diện một người dùng.”** Không. `client_credentials` là ví dụ quyền thuộc chính Client.

## 12. Câu hỏi tự kiểm tra

1. Vì sao không nên yêu cầu ứng dụng bên thứ ba giữ mật khẩu của người dùng để gọi API?
2. Trong mô hình OAuth 2.0, AS và RS chịu trách nhiệm khác nhau như thế nào?
3. Nếu token có `scope=calendar.read` nhưng `aud` trỏ đến API báo cáo, API lịch nên xử lý ra sao?
4. Vì sao `active: true` chưa đủ để cho phép đọc bản ghi chứa dữ liệu nhạy cảm?
5. Khi access token là opaque, RS có thể xác minh trạng thái bằng cơ chế nào? Điều gì xảy ra nếu introspection tạm ngừng hoạt động?
6. Cache kết quả introspection trong 30 giây ảnh hưởng thế nào đến khả năng nhận biết thu hồi token?

**Ghi nhớ:** OAuth 2.0 giải quyết bài toán **cấp và sử dụng quyền truy cập có giới hạn mà không chia sẻ thông tin đăng nhập của người dùng cho Client**. Với opaque access token, cơ chế introspection giúp Resource Server hỏi nguồn có thẩm quyền về trạng thái token; tính an toàn cuối cùng phụ thuộc việc RS kiểm tra đầy đủ **hiệu lực, scope, audience, thời hạn, thu hồi và quyền trên tài nguyên**, đồng thời kiểm soát cache và xử lý lỗi hạ tầng.
