# Ranh giới tin cậy giữa client, provider và API

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Vai trò và ranh giới**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực; tìm hiểu authorization code, PKCE, scope, access token và ID token; xác minh token, quản lý phiên, consent, refresh và thu hồi; phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Đây là nội dung bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Các vai trò và ranh giới dưới đây không phụ thuộc Java, Spring hay Spring Security.

Khi một ứng dụng dùng OAuth 2.0 hoặc OpenID Connect (OIDC), nhiều thành phần cùng tham gia một quy trình nhưng không có cùng quyền hạn. Người dùng tương tác với client; client chuyển hướng đến provider; provider xác thực người dùng và phát hành token; API nhận token và quyết định có phục vụ yêu cầu hay không. Mỗi lần dữ liệu hoặc thông tin xác thực đi qua ranh giới giữa hai thành phần là một điểm cần xác định rõ bên gửi, bên nhận, mục đích và cách kiểm chứng.

Sau bài học, người học có thể:

- Nhận diện trách nhiệm và quyền hạn của người dùng, trình duyệt, OAuth client, OpenID Provider/authorization server và resource server.
- Giải thích thành phần nào tin cậy loại token nào, xác minh bằng cách nào và từ chối trong trường hợp nào.
- Phân biệt quyết định xác thực của provider với quyết định ủy quyền của API.
- Phân tích các lỗi như nhầm ID token với access token, tin dữ liệu do client gửi, cấu hình redirect URI rộng hoặc kiểm tra token không đúng audience.

## Các thành phần và trách nhiệm

OAuth 2.0 mô tả các vai trò phục vụ việc cấp quyền truy cập tài nguyên. OIDC bổ sung lớp nhận dạng và xác thực người dùng trên OAuth. Một hệ thống có thể triển khai authorization server và OpenID Provider trên cùng một sản phẩm, nhưng các trách nhiệm logic vẫn cần được phân biệt.

| Thành phần | Trách nhiệm | Điều thành phần đó không tự quyết định |
|---|---|---|
| Resource owner / người dùng | Sở hữu hoặc kiểm soát dữ liệu; đăng nhập và chấp thuận quyền khi được yêu cầu. | Không thể tự tạo token hợp lệ bằng cách gửi một `user_id` hoặc claim tùy ý. |
| User agent / trình duyệt | Hiển thị trang đăng nhập, consent và chuyển hướng giữa client với provider. | Không phải nơi đáng tin cậy để giữ bí mật lâu dài; dữ liệu quay về qua trình duyệt cần được kiểm tra. |
| OAuth client | Khởi tạo yêu cầu authorization, nhận authorization code, đổi code lấy token và sử dụng token theo mục đích. | Không được tự xác nhận người dùng chỉ từ dữ liệu giao diện hoặc tự cấp quyền API cho mình. |
| Authorization server (AS) | Xác thực client theo loại client, xác thực người dùng theo chính sách, xử lý consent và phát hành token theo grant được phép. | Không thay resource server thực thi mọi chính sách truy cập trên từng tài nguyên. |
| OpenID Provider (OP) | Vai trò provider OIDC: cung cấp kết quả xác thực, ID token và các endpoint/metadata liên quan. Thông thường OP đồng thời là AS. | Không quyết định thay ứng dụng mọi quy tắc về vai trò nghiệp vụ, quyền sở hữu bản ghi hoặc quyền thao tác trong API. |
| Resource server / API | Bảo vệ tài nguyên, xác minh access token và áp dụng scope cùng chính sách truy cập của API. | Không nên chấp nhận ID token làm bằng chứng cấp quyền gọi API. |

Trong một hệ thống nhỏ, AS, OP và API có thể do cùng một tổ chức vận hành. Trong hệ thống lớn, chúng có thể thuộc các miền quản trị khác nhau. Việc cùng một nhà cung cấp vận hành nhiều thành phần không xóa bỏ ranh giới trách nhiệm: token vẫn cần được phát hành cho đúng bên nhận và được kiểm tra tại đúng nơi sử dụng.

## Bản đồ các ranh giới tin cậy

Sơ đồ sau mô tả một luồng OIDC Authorization Code có gọi API. Các đường đi qua trình duyệt là front-channel; việc đổi code và kiểm tra token thường diễn ra qua các kết nối trực tiếp giữa các hệ thống.

```mermaid
flowchart LR
    U[Người dùng] -->|nhập thông tin / tương tác| B[Trình duyệt hoặc user agent]
    B -->|yêu cầu ứng dụng| C[OAuth client / RP]
    C -->|authorization request| B
    B -->|redirect đến OP| P[OpenID Provider / Authorization Server]
    P -->|trang đăng nhập và consent| B
    B -->|authorization response: code, state| C
    C -->|code + PKCE verifier| P
    P -->|ID token và access token| C
    C -->|access token| A[Resource server / API]
    A -->|JWKS hoặc introspection khi cần| P
    A -->|dữ liệu đã qua kiểm tra quyền| C
```

Mỗi mũi tên thể hiện một ranh giới cần bảo vệ. Chẳng hạn, trình duyệt có thể bị extension độc hại, mã JavaScript bị chèn hoặc phần mềm trên thiết bị kiểm soát; do đó không thể coi mọi dữ liệu trình duyệt gửi về là đáng tin. Client cần kiểm tra state và ràng buộc giao dịch. Provider chỉ phát hành code/token sau khi kiểm tra yêu cầu. API chỉ phục vụ khi access token hợp lệ và chính sách của API cho phép.

| Ranh giới | Dữ liệu đi qua | Câu hỏi cần trả lời |
|---|---|---|
| Người dùng ↔ client | Thông tin đăng nhập, lựa chọn tài khoản, dữ liệu biểu mẫu | Client có xử lý dữ liệu nhạy cảm đúng cách không? Có giả định dữ liệu nhập vào luôn hợp lệ không? |
| Client ↔ user agent ↔ provider | Authorization request, redirect URI, `state`, `nonce`, authorization code và lỗi authorization | Redirect có quay về đúng client không? Phản hồi có thuộc đúng giao dịch đang chờ không? |
| Client ↔ token endpoint | Authorization code, PKCE verifier, xác thực confidential client và token response | Code có được đổi bởi đúng client và đúng redirect URI không? Client có giữ token an toàn không? |
| Provider ↔ client | ID token, metadata, khóa công khai, UserInfo | Client có xác minh issuer, chữ ký, audience, thời hạn và nonce không? |
| Client ↔ API | Access token và yêu cầu tài nguyên | Token có được phát hành cho API này không? Quyền có đủ cho hành động và đối tượng cụ thể không? |
| API ↔ provider | JWKS hoặc yêu cầu introspection | API có dùng đúng issuer và cơ chế kiểm tra trạng thái token phù hợp không? |

HTTPS bảo vệ tính bí mật và toàn vẹn dữ liệu trên đường truyền, đồng thời xác thực đầu cuối TLS. HTTPS không thay thế kiểm tra token, kiểm tra quyền, xác minh redirect hay bảo vệ phiên ở tầng ứng dụng.

## Ranh giới giữa client và provider

### Client là bên yêu cầu, provider là bên phát hành

Client đăng ký trước với provider. Thông tin đăng ký thường bao gồm client ID, loại client, redirect URI hợp lệ, phương thức xác thực client nếu có và các cấu hình được phép. Client ID là định danh công khai của ứng dụng; bản thân nó không phải mật khẩu và không chứng minh rằng bên gửi là client hợp lệ.

Với **confidential client**, chẳng hạn ứng dụng web có backend, phần máy chủ có thể giữ thông tin xác thực client và dùng nó khi gọi token endpoint. Bí mật phải nằm trong môi trường máy chủ được kiểm soát, không gửi xuống trình duyệt hoặc đưa vào mã nguồn công khai. Với **public client**, như SPA chạy hoàn toàn trong trình duyệt hoặc ứng dụng native, người dùng có thể kiểm tra hoặc trích xuất mã chạy trên thiết bị. Vì thế, không thể dựa vào một client secret nhúng trong ứng dụng để chứng minh danh tính client; Authorization Code + PKCE là biện pháp ràng buộc code với yêu cầu đã khởi tạo.

Provider là bên xác thực người dùng và quyết định có cấp authorization code/token hay không theo chính sách, grant, client, scope và consent. Client không được tự tạo ID token hoặc access token bằng cách dựng một JWT có payload giống token thật. Token chỉ có ý nghĩa khi được phát hành bởi issuer mà bên nhận tin cậy và thỏa các điều kiện xác minh.

### Redirect là điểm giao tiếp nhạy cảm

Trong Authorization Code flow, provider chuyển trình duyệt về redirect URI đã đăng ký và kèm authorization code cùng `state`. Client cần:

1. Dùng redirect URI được đăng ký chính xác; không chấp nhận địa chỉ tùy ý do người dùng hoặc query parameter điều khiển.
2. Tạo `state` khó đoán cho mỗi giao dịch, lưu gắn với phiên hoặc transaction và so sánh khi nhận callback.
3. Với OIDC, tạo `nonce` và kiểm tra giá trị trong ID token để ràng buộc token với yêu cầu xác thực đã gửi.
4. Dùng PKCE với `S256`; giữ `code_verifier` bí mật và chỉ gửi đến token endpoint khi đổi code.
5. Xử lý code một lần, lỗi callback và giao dịch hết hạn; tránh để code hoặc token xuất hiện trong log, analytics hay URL được chia sẻ.

`state`, `nonce` và PKCE bảo vệ các quan hệ khác nhau. `state` liên kết callback với yêu cầu do client khởi tạo và giúp chống CSRF ở luồng redirect. `nonce` liên kết ID token với yêu cầu OIDC. PKCE chứng minh bên đổi authorization code nắm verifier tương ứng. Dùng một cơ chế không làm hai cơ chế còn lại trở nên thừa.

### Client phải xác minh kết quả từ provider

Sau khi đổi code, client nhận các token theo grant và scope được cấp. Khi có ID token, RP phải xác minh nó trước khi dùng claim để tạo danh tính đăng nhập. Việc tách và đọc payload JWT chỉ là giải mã, không phải xác minh.

RP cần kiểm tra tối thiểu:

- Chữ ký hợp lệ theo khóa và thuật toán được cấu hình cho issuer tin cậy.
- `iss` khớp chính xác issuer đã cấu hình.
- `aud` chứa client ID của RP; kiểm tra `azp` khi có nhiều audience hoặc theo quy tắc áp dụng.
- `exp` còn hiệu lực và các điều kiện thời gian khác phù hợp.
- `nonce` khớp với giao dịch đang chờ nếu client đã gửi nonce.
- Các điều kiện bổ sung mà ứng dụng yêu cầu, ví dụ `auth_time` khi dùng `max_age`.

Client nên khám phá metadata OIDC từ issuer tin cậy qua HTTPS và lấy khóa từ JWKS URI tương ứng. Không chọn issuer hoặc URL khóa dựa trên nội dung chưa xác minh của token hay dữ liệu callback. Khi provider xoay vòng khóa, client cần cập nhật khóa theo metadata và xử lý key ID không còn tồn tại một cách an toàn.

ID token chứng minh cho RP về kết quả xác thực trong ngữ cảnh OIDC. Nó không phải giấy phép tổng quát cho mọi API. Nếu client gọi UserInfo endpoint, nó gửi access token và kiểm tra `sub` trong phản hồi khớp với `sub` của ID token đã xác minh.

## Ranh giới giữa provider và API

Provider và API có thể là hai dịch vụ độc lập. Provider phát hành access token theo audience và quyền được cấp; API là bên tiêu thụ token, chịu trách nhiệm xác minh token và áp dụng chính sách truy cập.

### API xác minh access token theo hợp đồng của API

API chỉ nên chấp nhận access token được phát hành bởi issuer tin cậy và dành cho API đó. Cách xác minh phụ thuộc định dạng token:

- **JWT access token:** API kiểm tra chữ ký bằng khóa tin cậy, issuer, audience, thời hạn (`exp`), thời điểm bắt đầu hiệu lực (`nbf`) nếu có, và các claim/quyền theo profile token mà hệ thống sử dụng. Nếu token theo JWT access token profile, API cần tuân theo profile và metadata liên quan.
- **Opaque access token:** API không thể tự xác minh bằng cách giải mã. API có thể gọi introspection endpoint được bảo vệ để hỏi provider token còn hiệu lực hay không và nhận thông tin liên quan như client, subject, scope, audience hoặc thời hạn theo hợp đồng triển khai.

Không phải mọi access token đều là JWT. API không nên đoán định dạng token, tự giải mã opaque token hoặc áp dụng máy móc bộ claim của ID token cho access token. Quy tắc chính xác phải theo hợp đồng giữa issuer và resource server.

| Kiểm tra tại API | Mục đích |
|---|---|
| Issuer (`iss`) | Chỉ chấp nhận token từ authorization server đã được cấu hình tin cậy. |
| Audience (`aud`) | Bảo đảm token được phát hành cho API hiện tại, không phải client hay API khác. |
| Chữ ký hoặc introspection | Xác minh token thực sự được phát hành và còn trạng thái hợp lệ theo cơ chế sử dụng. |
| Thời hạn và trạng thái | Từ chối token hết hạn, chưa có hiệu lực hoặc đã bị vô hiệu hóa nếu cơ chế cho phép kiểm tra. |
| Scope/permission | Kiểm tra quyền cần thiết cho endpoint và hành động. |
| Subject/client context | Xác định token đại diện cho người dùng hay client, tùy grant và hợp đồng token. |

API không nên chỉ kiểm tra rằng token có chữ ký hợp lệ. Một token hợp lệ nhưng có audience dành cho API khác vẫn phải bị từ chối. Tương tự, token còn hạn nhưng thiếu scope hoặc không đáp ứng chính sách tài nguyên cũng không được phép truy cập.

### Scope không thay thế phân quyền nghiệp vụ

Scope thể hiện phạm vi quyền đã được cấp ở mức mà provider và API thống nhất, ví dụ `projects.read` hoặc `payments.write`. Scope có thể cho phép gọi một nhóm chức năng, nhưng API vẫn phải quyết định người gọi có quyền thao tác trên đối tượng cụ thể hay không.

Ví dụ, token có scope `projects.read` có thể cho phép gọi endpoint đọc dự án. API vẫn cần kiểm tra dự án có thuộc tổ chức mà người dùng tham gia hay không, người dùng có quyền xem dự án đó hay không, và dữ liệu nào được phép trả về. Nếu API chỉ kiểm tra scope mà bỏ qua quyền sở hữu tài nguyên, người dùng có thể đọc dữ liệu của người khác bằng cách thay ID trong URL.

API cũng không nên tin `user_id`, `role`, `tenant_id` hoặc trường quyền do client gửi trong body/header thông thường. Nếu thông tin đó cần thiết, API phải lấy từ access token đã xác minh hoặc nguồn dữ liệu/quy tắc nội bộ đáng tin cậy. Dữ liệu do client gửi có thể là đầu vào để tìm kiếm, nhưng không phải bằng chứng tự thân về danh tính hay quyền.

### Access token và ID token có người nhận khác nhau

| Token | Bên phát hành | Bên nhận dự kiến | Cách dùng |
|---|---|---|---|
| ID token | OpenID Provider | RP/client có client ID nằm trong `aud` | RP xác minh kết quả xác thực và claim định danh. |
| Access token | Authorization server | Resource server/API được chỉ định trong audience hoặc hợp đồng token | API xác minh token và quyền trước khi trả tài nguyên. |
| Refresh token | Authorization server | Client được cấp token | Client gửi đến token endpoint để xin token mới; không gửi đến API nghiệp vụ. |

Nếu API chấp nhận ID token như access token, API có thể bỏ qua audience dành cho chính nó và nhầm một thông điệp xác thực dành cho client thành quyền truy cập tài nguyên. Nếu client dùng access token như bằng chứng đăng nhập mà không có quy tắc OIDC, client có thể suy diễn sai danh tính từ token vốn được thiết kế cho API.

## Ranh giới giữa client và API

Client là bên gọi API và thường mang access token theo yêu cầu. Nhưng client không phải cơ quan phân quyền cuối cùng. Giao diện có thể ẩn nút hoặc màn hình dựa trên quyền đã biết để cải thiện trải nghiệm; API vẫn phải kiểm tra độc lập trên mọi yêu cầu.

Một yêu cầu mẫu:

```http
GET /v1/projects/project-42 HTTP/1.1
Host: api.example
Authorization: Bearer {access_token}
Accept: application/json
```

API phải xác minh token và quyền trước khi trả dữ liệu. Không đưa bearer token vào query string, URL, tham số điều hướng hoặc nội dung có thể bị ghi lại rộng rãi. Bearer token có thể được sử dụng bởi bất kỳ bên nào nắm giữ nó, vì vậy cần bảo vệ trong bộ nhớ, log, kênh truyền và kho lưu trữ.

Một số biện pháp bảo vệ ranh giới client–API:

- Chỉ truyền token qua HTTPS và đặt trong header `Authorization` theo quy ước của API.
- Giới hạn audience, scope và thời hạn token ở mức cần thiết.
- Không ghi token đầy đủ vào log, trace, báo cáo lỗi hoặc công cụ phân tích.
- Kiểm tra quyền trên từng endpoint và từng đối tượng; không dựa vào việc giao diện đã ẩn chức năng.
- Cân nhắc sender-constrained token như mTLS hoặc DPoP khi mô hình đe dọa và nền tảng hỗ trợ, để giảm khả năng sử dụng token bị đánh cắp từ một thiết bị khác.
- Với trình duyệt, cấu hình CORS phù hợp nhưng không xem CORS là cơ chế xác thực hoặc phân quyền. CORS chủ yếu kiểm soát việc JavaScript từ origin khác có được đọc phản hồi hay không; nó không ngăn mọi kiểu request hoặc thay thế kiểm tra access token tại API.

## Khác biệt giữa phiên đăng nhập và quyền truy cập API

OIDC có thể giúp RP xác minh người dùng đã được provider xác thực. Sau bước này, RP thường tạo phiên ứng dụng riêng. Phiên đó có thể dùng cookie phía trình duyệt hoặc cơ chế lưu trữ phù hợp với nền tảng. API vẫn kiểm tra access token mỗi khi nhận yêu cầu.

Ba trạng thái sau không đồng nhất:

1. **Phiên tại provider:** người dùng còn đăng nhập với OP hay không.
2. **Phiên tại client/RP:** ứng dụng có đang coi người dùng đã đăng nhập hay không.
3. **Quyền truy cập tại API:** access token có hợp lệ và hành động cụ thể có được chính sách API cho phép hay không.

Người dùng có thể đăng xuất khỏi ứng dụng trong khi phiên SSO tại provider vẫn còn. Một access token đã phát hành có thể còn hiệu lực trong một khoảng thời gian dù phiên RP đã bị hủy. Ngược lại, người dùng có thể vẫn có phiên ứng dụng nhưng API từ chối yêu cầu vì token hết hạn, bị thu hồi hoặc thiếu quyền. Thiết kế đăng xuất cần xử lý phiên cục bộ, token và phiên provider theo chính sách rõ ràng.

Refresh token thuộc quan hệ giữa client và authorization server. Client dùng nó tại token endpoint để xin access token mới; API nghiệp vụ không nhận refresh token. Nếu refresh token bị lộ, kẻ tấn công có thể duy trì quyền truy cập lâu hơn, nên cần lưu trữ an toàn, giới hạn phạm vi, rotation hoặc sender constraint phù hợp và thu hồi khi có dấu hiệu tái sử dụng bất thường.

## Public client, confidential client và các nền tảng

| Loại ứng dụng | Ranh giới chính | Hướng thiết kế |
|---|---|---|
| Web có backend | Backend có thể giữ client credential và token; trình duyệt chỉ nên giữ phiên cần thiết. | Backend thực hiện code exchange, xác minh ID token và quản lý token. Cookie phiên cần `Secure`, `HttpOnly`, `SameSite` phù hợp và bảo vệ CSRF. |
| SPA | Mã và bộ nhớ chạy trong trình duyệt có thể bị người dùng hoặc mã độc cùng origin quan sát. | Xem SPA là public client, dùng Authorization Code + PKCE; cân nhắc Backend-for-Frontend để token nằm ở backend và trình duyệt dùng cookie phiên. Giảm tác động XSS bằng kiểm soát nội dung và hạn chế token trong browser. |
| Ứng dụng native/mobile | Thiết bị và ứng dụng có thể bị kiểm tra; secret nhúng có thể bị trích xuất. | Dùng trình duyệt hệ thống, Authorization Code + PKCE, redirect URI được ràng buộc với ứng dụng và kho lưu trữ an toàn của hệ điều hành. Không dùng WebView nhúng để thu thập mật khẩu provider. |
| Dịch vụ gọi dịch vụ | Không nhất thiết có người dùng cuối; danh tính workload và quyền của workload là trọng tâm. | Dùng grant phù hợp như Client Credentials khi không có người dùng tham gia; quản lý credential workload, audience và scope riêng. Không diễn giải token client-only như danh tính người dùng. |

Một API có thể nhận token từ nhiều client, nhưng cần quy định rõ client nào được gọi API, scope nào được cấp và có cần phân biệt người dùng với workload hay không. Không cấp quyền rộng cho mọi client chỉ vì chúng cùng dùng một provider.

## Các tình huống vi phạm ranh giới thường gặp

| Tình huống | Ranh giới bị vi phạm | Cách xử lý |
|---|---|---|
| Client tự gửi `user_id` trong request và API dùng giá trị đó làm danh tính | Client đang tự khẳng định danh tính người dùng | API xác minh access token, lấy subject từ nguồn tin cậy và kiểm tra quyền đối với tài nguyên. |
| API chấp nhận mọi JWT có chữ ký hợp lệ | API không kiểm tra issuer/audience và hợp đồng token | Ràng buộc issuer tin cậy, audience của API, thuật toán/khóa hợp lệ, thời hạn và quyền. |
| API dùng ID token để cho phép gọi endpoint | Nhầm token dành cho RP với token dành cho resource server | Chỉ nhận access token phù hợp với API; kiểm tra audience và scope. |
| Client giải mã ID token rồi tin các claim mà không kiểm tra chữ ký | Client coi dữ liệu chưa xác minh là bằng chứng | Dùng thư viện OIDC/JWT đáng tin cậy, xác minh chữ ký và toàn bộ claim cần thiết. |
| Redirect URI dùng wildcard hoặc chuyển hướng theo URL do request cung cấp | Kẻ tấn công có thể nhận authorization code hoặc phản hồi | Đăng ký URI cụ thể, so khớp chính xác và loại bỏ open redirect. |
| Dùng client secret nhúng trong SPA/mobile | Bí mật nằm trong miền kiểm soát của người dùng cuối | Xem ứng dụng là public client, dùng PKCE; đưa xử lý token về backend nếu cần giữ credential. |
| Tin CORS để bảo vệ API | CORS bị nhầm thành xác thực hoặc phân quyền | Xác minh token và quyền ở API; cấu hình CORS chỉ là lớp kiểm soát truy cập từ trình duyệt. |
| Chỉ kiểm tra scope mà không kiểm tra quyền trên bản ghi | Quyền API tổng quát bị coi là quyền trên mọi tài nguyên | Áp dụng authorization theo đối tượng, tenant, quan hệ sở hữu và hành động. |
| Gửi refresh token đến API nghiệp vụ | Token được gửi qua ranh giới sai và có nguy cơ lộ | Chỉ gửi refresh token đến token endpoint của authorization server; API chỉ nhận access token. |

## Ví dụ phân tích một yêu cầu đọc dự án

Giả sử một người dùng đăng nhập vào ứng dụng quản lý công việc bằng OIDC. Ứng dụng cần đọc dự án `project-42` qua API.

1. Ứng dụng chuyển người dùng đến OP với scope `openid profile` và scope API `projects.read`, đồng thời tạo `state`, `nonce` và PKCE challenge.
2. OP xác thực người dùng, xử lý consent theo chính sách và trả authorization code. Client xác minh state rồi đổi code với PKCE verifier.
3. Client xác minh ID token từ OP, bao gồm chữ ký, issuer, audience, thời hạn và nonce. Client liên kết danh tính bằng cặp `(iss, sub)` trong phạm vi issuer.
4. Client gửi access token đến API. API kiểm tra token được phát hành bởi issuer tin cậy, audience dành cho API, còn hiệu lực và có scope `projects.read`.
5. API lấy subject hoặc ngữ cảnh client từ token đã xác minh, sau đó kiểm tra người dùng có thuộc tenant của dự án `project-42` và có quyền đọc dự án đó hay không.
6. Chỉ khi tất cả kiểm tra thành công, API mới trả dữ liệu. Nếu token hợp lệ nhưng người dùng không có quyền với dự án, API vẫn phải từ chối.

Trong ví dụ này, OP xác nhận kết quả xác thực và cấp quyền theo yêu cầu; RP xác minh danh tính và quản lý phiên ứng dụng; API xác minh access token và thực thi chính sách trên tài nguyên. Không thành phần nào có thể thay thế trách nhiệm của thành phần khác.

## Nguyên tắc ghi nhớ

- Client là bên yêu cầu quyền và sử dụng token; provider là bên xác thực, xử lý authorization và phát hành token; API là bên tiêu thụ access token và bảo vệ tài nguyên.
- OIDC ID token dành cho RP/client để xác minh kết quả xác thực. OAuth access token dành cho resource server/API để kiểm soát truy cập. Refresh token chỉ được gửi đến token endpoint.
- Token phải được kiểm tra theo issuer, audience, thời hạn, chữ ký hoặc introspection và hợp đồng của loại token. Chữ ký hợp lệ riêng lẻ chưa đủ.
- Consent và scope xác định phạm vi đã cấp; API vẫn phải kiểm tra quyền nghiệp vụ trên từng tài nguyên và hành động.
- Trình duyệt, thiết bị người dùng và dữ liệu do client gửi là các miền cần xem xét như đầu vào không đáng tin. HTTPS, CORS hoặc việc ẩn nút trên giao diện không thay thế xác thực và phân quyền ở phía máy chủ.
- Phiên tại provider, phiên tại ứng dụng và quyền truy cập tại API có vòng đời khác nhau; thiết kế đăng nhập, refresh, thu hồi và đăng xuất phải tính đến từng miền.
