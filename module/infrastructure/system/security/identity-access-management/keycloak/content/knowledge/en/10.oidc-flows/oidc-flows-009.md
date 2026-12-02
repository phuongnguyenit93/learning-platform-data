# Implicit Flow và lý do cần đánh giá lại hệ thống cũ

Implicit Flow xuất hiện trong nhiều ứng dụng web cũ vì cho phép nhận token trực tiếp từ authorization response, không cần bước đổi authorization code tại token endpoint. Khi một hệ thống tiếp tục chạy ổn định, đội vận hành dễ giữ nguyên luồng này mà không xem lại giả định bảo mật ban đầu.

Điểm cần đánh giá là **token được đưa qua front channel của trình duyệt, ai có thể quan sát hoặc xử lý nó và ứng dụng xác minh sự liên kết của response như thế nào**. Việc Keycloak vẫn hỗ trợ một lựa chọn cấu hình không tự chứng minh lựa chọn đó phù hợp với kiến trúc hiện tại.

Với ứng dụng trình duyệt có thể nâng cấp, hướng thiết kế cần ưu tiên xem xét là Authorization Code cùng PKCE S256, kết hợp client authentication khi client có khả năng giữ credential. Quyết định còn phải tính đến cách lưu token, XSS, phiên ứng dụng và những consumer cũ cần chuyển đổi.

## 1. Nhận diện đúng loại luồng

Không chỉ đọc tên thư viện hoặc tên project. Cần quan sát `response_type` thực tế của authorization request và loại dữ liệu trở về callback.

| Response type | Phân loại | Dữ liệu đáng chú ý ở authorization response |
|---|---|---|
| `code` | Authorization Code | Code để đổi token ở bước sau |
| `id_token` | OIDC Implicit | ID token trực tiếp |
| `id_token token` | OIDC Implicit | ID token và access token trực tiếp |
| `token` | OAuth implicit | Access token trực tiếp; không tự tạo hợp đồng đăng nhập OIDC |
| Các tổ hợp `code` với token | Hybrid | Có code nhưng vẫn có dữ liệu token qua front channel theo tổ hợp |

Không coi một luồng có chữ `code` là tự động giống code flow thuần. Một hybrid response có thể vẫn đưa access token hoặc ID token qua trình duyệt ngay ở bước cấp phép.

Tên luồng trên giao diện Keycloak hoặc trong thư viện có thể khác theo phiên bản. Giá trị request và response thực tế là bằng chứng quan trọng để phân loại.

## 2. Implicit Flow đưa token đến ứng dụng như thế nào?

Ví dụ OIDC implicit request yêu cầu:

```text
response_type=id_token token
client_id=legacy-portal
scope=openid
state=<gia-tri-giao-dich>
nonce=<nonce-cua-giao-dich>
```

Đây chỉ là các tham số minh họa, không phải authorization request đầy đủ.

Với cách trả fragment thường gặp, callback có thể có dạng:

```text
https://legacy.example.test/callback
  #access_token=<token>
  &id_token=<token>
  &token_type=Bearer
  &expires_in=<thoi-han>
  &state=<gia-tri>
```

JavaScript tại callback đọc fragment, xử lý token và đưa ứng dụng vào trạng thái đăng nhập theo implementation.

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant L as Ứng dụng cũ
    participant K as Keycloak
    participant A as API
    B->>K: Authorization request yêu cầu token trực tiếp
    K->>K: Xác thực người dùng và điều kiện cấp phép
    K-->>B: Authorization response mang token qua front channel
    B->>L: Tải callback và xử lý dữ liệu trả về
    L->>L: Xác minh response, quản lý token
    L->>A: Gọi API bằng access token
    A->>A: Xác minh token và phân quyền
```

Không có bước code đổi token làm trung gian theo mô hình code flow thuần. Vì vậy, không thể thêm một tham số PKCE vào request implicit rồi coi kiến trúc đã được chuyển đổi.

## 3. Vì sao luồng này từng được sử dụng?

Các ứng dụng chạy hoàn toàn trong trình duyệt không giữ được shared secret tĩnh an toàn. Trong các thiết kế trước đây, việc nhận token trực tiếp giúp tránh yêu cầu browser thực hiện một bước trao đổi token mà hệ sinh thái và thư viện chưa hỗ trợ tốt theo cách mong muốn.

Các giả định đó cần được kiểm tra lại khi:

- Thư viện và server hỗ trợ code flow với PKCE phù hợp.
- Hệ thống đã có backend/BFF có thể giữ token ở máy chủ.
- Ứng dụng có thêm API hoặc dữ liệu nhạy cảm.
- Token có nhiều role hoặc phạm vi rộng hơn trước.
- Cách chạy silent renew phụ thuộc cookie/iframe không còn ổn định.
- Frontend tải nhiều mã bên thứ ba hoặc có lịch sử XSS.

Không cần chứng minh hệ thống đã bị khai thác mới bắt đầu rà soát. Một lựa chọn có lý do trong kiến trúc cũ có thể không còn là lựa chọn tốt cho nhu cầu hiện tại.

## 4. Rủi ro cốt lõi: token qua front channel

Access token là bằng chứng truy cập. Khi đưa nó trực tiếp qua trình duyệt, phải đánh giá mọi thành phần có thể đọc, lưu hoặc xử lý dữ liệu đó.

Các bề mặt cần xem gồm:

- JavaScript của callback và những script cùng trang.
- Lịch sử/trạng thái điều hướng và công cụ quan sát phía client.
- Mã theo dõi lỗi có thu thập toàn bộ URL.
- Extension hoặc thành phần có quyền quan sát trình duyệt theo mô hình môi trường.
- Cách ứng dụng lưu token sau khi nhận.
- Domain callback và nội dung được phục vụ tại cùng origin.

### Fragment không được gửi như query trong HTTP thông thường

Cần mô tả chính xác: fragment sau `#` không được trình duyệt gửi như một phần request HTTP thông thường đến server callback, và không trở thành fragment trong Referer thông thường.

Vì vậy, không nói rằng mọi implicit token trong fragment tự động nằm trong access log của web server. Nó có thể bị lộ qua JavaScript, telemetry thu thập URL đầy đủ hoặc cách xử lý riêng của ứng dụng.

Nếu hệ thống cũ/tùy biến đặt token trong query, rủi ro log và truyền URL lại khác. Không chuyển token sang query như một cách sửa lỗi fragment.

Một response mode khác như form post, khi được hỗ trợ và dùng đúng, có thể giảm một số phơi lộ qua URL. Nó không tự tạo ra bước đổi code với PKCE hoặc loại bỏ mọi rủi ro của token qua browser.

## 5. Rủi ro response injection và nhầm ngữ cảnh

Ứng dụng không chỉ cần biết token có chữ ký đúng. Nó phải biết response thuộc giao dịch đăng nhập mà nó đã bắt đầu và dành cho đúng client.

Nếu bỏ qua liên kết này, một response khác có thể bị đưa vào callback, gây nhầm danh tính hoặc trộn token không cùng ngữ cảnh.

Với OIDC implicit, cần xử lý đầy đủ theo giao thức và thư viện phù hợp, bao gồm:

- State và liên kết transaction theo thiết kế.
- Nonce bắt buộc của luồng implicit và đối chiếu đúng giao dịch.
- Chữ ký/thuật toán của ID token bằng nguồn khóa đã tin cậy.
- Issuer, audience, thời hạn và các điều kiện liên quan.
- Liên kết access token với ID token bằng kiểm tra hash như `at_hash` khi luồng yêu cầu.
- Loại token và mục đích sử dụng đúng.

Không tự viết một parser lấy `sub` rồi coi người dùng đã đăng nhập. Không chấp nhận một ID token dành cho client khác chỉ vì cùng Keycloak ký.

### OAuth access token không tự là hợp đồng đăng nhập

Response `token` theo OAuth không có cùng ý nghĩa với một ID token OIDC đã được xác minh. Nếu ứng dụng cũ dùng bất kỳ access token giải mã được để tạo phiên đăng nhập, phải đánh giá lại cách xác định danh tính và bên nhận.

API vẫn kiểm tra access token theo issuer, audience, thời hạn, quyền và tài nguyên. Việc frontend coi người dùng đã đăng nhập không thay quyền quyết định của API.

## 6. PKCE cải thiện phần nào khi chuyển sang code flow?

Trong code flow với PKCE, browser nhận một code ngắn hạn. Bên đổi code cần chứng minh sở hữu verifier tương ứng challenge của transaction.

```text
Authorization Code + PKCE:
  front channel nhận code
  token endpoint kiểm tra code, client và verifier

Implicit:
  front channel nhận token theo response type
  không có bước đổi code tương ứng để verifier bảo vệ
```

PKCE giúp chống những tình huống bên không có verifier cố đổi code bị chặn hoặc lấy được. Nó không làm access token không thể bị đánh cắp sau khi đã đến ứng dụng.

Hai giới hạn cần hiểu:

1. Code flow với PKCE vẫn cần state/nonce và xác minh token theo luồng phù hợp.
2. Nếu SPA nhận token và lưu trong môi trường JavaScript, XSS vẫn có thể tác động token hoặc hành động trong phiên.

Không quảng bá việc đổi response type như giải pháp cho mọi nguy cơ frontend. Nó là thay đổi quan trọng của luồng, đi cùng các kiểm soát khác.

## 7. Public client không cần được biến thành confidential client

Một SPA có thể dùng Authorization Code với PKCE mà không có shared secret tĩnh trong browser.

Sai lầm thường gặp là cho rằng muốn bỏ implicit thì phải đưa client secret vào frontend. Secret trong bundle, file cấu hình được phân phối hoặc mã đã làm rối vẫn không được giữ kín trước người sử dụng.

Nếu có backend/BFF thực hiện token exchange, backend có thể dùng credential máy chủ theo cấu hình. Khi đó phải xác định rõ:

```text
ai giữ PKCE verifier?
ai gọi token endpoint?
ai giữ access/refresh token?
trình duyệt nhận token hay cookie phiên ứng dụng?
API nào nhận token từ thành phần nào?
```

Code flow không tự giữ token khỏi browser trong mọi kiến trúc. Điều đó phụ thuộc việc token request và lưu token nằm ở SPA hay backend.

BFF có thể giảm việc phân phối bearer token cho JavaScript, nhưng cần bảo vệ cookie, CSRF, phiên và API tương ứng. XSS vẫn có thể gây hành động dưới phiên theo khả năng của ứng dụng.

## 8. Lưu token và phạm vi quyền cần được rà soát cùng lúc

Một migration luồng nhưng vẫn giữ token rộng quyền và tồn tại lâu có thể để lại phần lớn tác động của sự cố.

Cần xem:

| Thành phần | Câu hỏi |
|---|---|
| Role/scope | Client có nhận quyền ngoài nhiệm vụ không? |
| Audience | Token có dành đúng API không? |
| Thời hạn | Quyền cũ có thể tồn tại bao lâu khi token bị lấy hoặc quyền bị thu hồi? |
| Lưu trữ | Token ở bộ nhớ, storage trình duyệt hay backend? |
| XSS | Mã cùng origin và thư viện bên thứ ba được quản trị ra sao? |
| Logout/thu hồi | Dừng phiên có tác động gì đến token đã phát hành? |
| Telemetry | URL, fragment hoặc token có bị thu thập không? |

LocalStorage và sessionStorage đều có thể bị JavaScript trong ngữ cảnh phù hợp đọc; khác biệt thời gian lưu không biến chúng thành nơi chống XSS. Lưu trong bộ nhớ giảm một số độ bền của dữ liệu nhưng không chống mọi mã độc đang chạy trong trang.

Không có một lựa chọn lưu trữ tự giải quyết toàn bộ bảo mật. Cần chọn kiến trúc theo yêu cầu và kiểm chứng những ranh giới thực tế.

## 9. Silent renew và phiên SSO

Ứng dụng implicit thường cần cách lấy token mới vì không dựa vào refresh token như một luồng code được cấu hình tương ứng. Một cách cũ là gọi authorization endpoint không tương tác, đôi khi qua iframe với `prompt=none`.

Cách này phụ thuộc vào:

- Phiên SSO còn hiệu lực.
- Cookie được gửi trong ngữ cảnh trình duyệt đó.
- Frame policy cho phép kiến trúc nhúng tương ứng.
- Authentication flow không yêu cầu tương tác mới.
- Logic xử lý lỗi của thư viện.

Chính sách cookie bên thứ ba hoặc hạn chế trình duyệt có thể làm luồng không tương tác thất bại dù Keycloak và credential vẫn đúng.

Không chữa bằng cách mở Web Origins thành wildcard. CORS, frame policy và cookie là các lớp khác nhau. Không bỏ required action hoặc MFA chỉ để silent renew luôn thành công.

Khi chuyển code flow, phải kiểm tra chiến lược làm mới token/phiên mới thay vì giữ nguyên giả định cũ. Refresh token, nếu được cấp, là một bằng chứng nhạy cảm cần bảo vệ và có vòng đời riêng.

## 10. Kiểm kê hệ thống cũ bằng bằng chứng thực tế

Một cuộc rà soát nên thu thập dữ liệu đã lọc, không sao chép token thật vào tài liệu.

### Đường đăng nhập

- Client ID, realm và chủ sở hữu.
- `response_type`, `response_mode`, scope thực tế.
- Redirect URI và cách callback được phục vụ.
- Thư viện/phiên bản và cấu hình flow.
- State, nonce và các bước xác minh đang có.

### Dữ liệu token

- Token nào đi qua browser.
- Audience và các quyền được phát hành.
- Thời hạn, cách làm mới và cơ chế logout.
- Nơi lưu token, proxy/gateway và hệ thống quan sát liên quan.

### Consumer

- Các ứng dụng web, mobile hoặc phiên bản cũ dùng cùng client.
- API chấp nhận loại token nào.
- Có consumer đang nhầm ID token với access token không.
- Những domain/callback còn thuộc quyền quản lý hay đã ngừng sử dụng.

Không dựa riêng vào access log server để kết luận không có token trong fragment, vì fragment không được gửi theo request HTTP thông thường. Cần quan sát browser và mã xử lý callback bằng cách bảo vệ dữ liệu nhạy cảm.

## 11. Kế hoạch chuyển sang Authorization Code với PKCE

### Bước 1: Xác định kiến trúc đích

Chọn SPA trao đổi trực tiếp hoặc backend/BFF dựa trên yêu cầu. Xác định nơi giữ verifier, credential, token và phiên ứng dụng.

### Bước 2: Chuẩn bị client và thư viện

Cấu hình code flow/Standard Flow phù hợp, PKCE S256 theo hồ sơ và client authentication đúng loại client. Giới hạn redirect URI và scope theo nhu cầu.

Nếu SPA gọi token endpoint cross-origin, chuẩn bị Web Origins đúng. Backend gọi token endpoint không chịu CORS của browser.

### Bước 3: Cập nhật xử lý transaction và callback

Callback cần nhận code, kiểm state/transaction và đổi code với verifier đúng. Sau đó xác minh ID token và thiết lập phiên theo thiết kế.

Không để parser implicit cũ tiếp tục chấp nhận token từ fragment như một đường đăng nhập thay thế không được quản trị.

### Bước 4: Kiểm tra token và API

So sánh claim/role/audience với hợp đồng ứng dụng, xử lý schema và những khác biệt của luồng. Kiểm tra cả trường hợp phải bị từ chối.

### Bước 5: Triển khai có phạm vi và thời hạn chuyển tiếp

Có thể dùng client mới hoặc thay cấu hình client hiện có theo kế hoạch. Mỗi cách có ảnh hưởng đến Client ID, role namespace, scope, audience, phiên và consumer.

Nếu cần giữ hai luồng tạm thời, ghi rõ consumer nào còn dùng implicit, thời hạn và chủ sở hữu migration. Không để trạng thái “tạm thời” trở thành mặc định vô hạn.

### Bước 6: Tắt đường cũ và kiểm chứng

Sau khi consumer đã chuyển, tắt khả năng implicit tương ứng trong Keycloak và cấu hình liên quan. Thử một request implicit cũ để xác nhận bị từ chối theo kế hoạch.

Việc ứng dụng mới gửi `response_type=code` chưa đủ nếu client vẫn cho phép request implicit ngoài dự kiến. Phải dọn cả khả năng server và parser/consumer cũ.

## 12. Những điểm cần chú ý trong cấu hình Keycloak

Một client có thể có các lựa chọn về Standard Flow, Implicit Flow và những capabilities khác tùy phiên bản giao diện.

Cần kiểm tra:

- Standard Flow phục vụ kiến trúc code mới đã được bật và kiểm chứng.
- Implicit Flow có còn bật cho client nào và lý do gì.
- Client Policies có thể thực thi những yêu cầu nào trong phiên bản đang dùng.
- PKCE S256 được yêu cầu theo hồ sơ, không chỉ do frontend tự nguyện gửi.
- Client authentication phù hợp public/confidential client.
- Default/optional client scopes không mở rộng quyền ngoài kế hoạch.
- Valid Redirect URIs và Web Origins đúng phạm vi riêng của từng cấu hình.

Không bật Direct Access Grants hoặc gán secret frontend để thay cho việc sửa code flow. Không mở wildcard callback để làm phiên bản thư viện cũ tiếp tục chạy mà không đánh giá rủi ro.

Nếu policy bao phủ nhiều client, thử từng nhóm trước khi triển khai. Một yêu cầu dành cho browser không nhất thiết phù hợp worker hoặc client SAML.

## 13. Kiểm soát trong giai đoạn chưa chuyển đổi xong

Nếu chưa thể loại bỏ implicit ngay, cần giới hạn thời gian và giữ những kiểm soát còn có thể thực hiện:

- Xác minh response OIDC đầy đủ theo luồng, gồm nonce và hash liên quan.
- Thu hẹp redirect URI, scope, role và audience.
- Bảo vệ callback khỏi script không cần thiết và xử lý dữ liệu URL an toàn.
- Không ghi token/fragment đầy đủ vào telemetry.
- Kiểm soát XSS và các nguồn mã frontend.
- Hiểu thời hạn token, chiến lược làm mới và thu hồi.
- Theo dõi consumer còn dùng đường cũ và kế hoạch nâng cấp.

Làm sạch fragment khỏi lịch sử sau xử lý có thể giảm một số phơi lộ về sau. Nó không bảo vệ dữ liệu khỏi mã đã có khả năng đọc fragment trước thời điểm làm sạch.

Những biện pháp này giúp quản trị giai đoạn chuyển tiếp, không biến implicit thành code flow với PKCE. Ngoại lệ cần có trách nhiệm, phạm vi và tiêu chí kết thúc cụ thể.

## 14. Token cũ và logout sau migration

Tắt một response type chủ yếu chặn các lần cấp mới theo đường đó. Nó không tự sửa token đã phát hành hoặc mọi phiên ứng dụng đang tồn tại.

Cần đánh giá riêng:

```text
ngừng phát hành qua implicit
kết thúc phiên tại client/Keycloak theo nhu cầu
hiệu lực access token cũ ở API
refresh/session/cache mà consumer đang giữ
```

API xác minh JWT cục bộ có thể tiếp tục chấp nhận token cũ còn hạn nếu không có cơ chế thu hồi bổ sung phù hợp. Vì vậy kế hoạch kết thúc implicit cần tính cả thời gian tồn tại của bằng chứng cũ.

Nếu phát hiện token bị lộ, không chỉ đổi response type rồi kết luận sự cố đã được chặn. Cần điều tra phạm vi quyền, token/phiên liên quan và hành động tại API.

## 15. Tình huống áp dụng

Một portal cũ dùng `response_type=id_token token`, lưu token trong trình duyệt và dùng iframe cho silent renew. Gần đây, ứng dụng có thêm chức năng xuất hóa đơn và telemetry bắt đầu thu thập URL đầy đủ ở phía client.

Rà soát phát hiện ba vấn đề độc lập:

1. Access token đi qua callback browser và có thể bị xử lý bởi mã telemetry.
2. Token chứa quyền export dù đa số người dùng chỉ cần đọc trong phiên đó.
3. Silent renew phụ thuộc cookie/iframe, gây lỗi không đồng đều giữa môi trường trình duyệt.

Kế hoạch phù hợp cần chuyển luồng cùng thư viện, giới hạn role/scope, sửa cách thu thập dữ liệu và kiểm chứng cơ chế làm mới token. Chỉ đổi `response_type` không tự sửa telemetry hoặc quyền export rộng.

Sau triển khai, đội nền tảng phải xác nhận code được đổi bằng verifier đúng, token đáp ứng hợp đồng, API từ chối hành động ngoài quyền và request implicit cũ không còn được chấp nhận ngoài ngoại lệ đã duyệt.

## 16. Ma trận kiểm chứng đánh giá lại hệ thống cũ

| Trường hợp | Điều cần xác nhận |
|---|---|
| Quan sát authorization request thực tế | Phân loại đúng implicit, code hoặc hybrid |
| Token nằm trong fragment | Không giả định có trong HTTP log; kiểm tra JavaScript/telemetry |
| Response có nonce sai hoặc không khớp transaction | Không tạo phiên đăng nhập hợp lệ |
| ID token sai issuer/audience | Bị từ chối dù chữ ký có thể hợp lệ ở nguồn khác |
| Access token/ID token không được liên kết đúng theo luồng | Không bỏ qua kiểm tra hash bắt buộc |
| API nhận ID token | Không dùng thay access token đúng mục đích |
| Code flow mới thiếu/sai verifier | Bị từ chối khi PKCE được yêu cầu |
| SPA sau migration | Không chứa client secret tĩnh |
| Backend/BFF sau migration | Credential/token và cookie phiên được bảo vệ theo thiết kế |
| Token mới quá nhiều role hoặc sai audience | Không coi migration luồng là hoàn tất |
| Client vẫn bật implicit | Có lý do, phạm vi và thời hạn hoặc được tắt |
| Request implicit cũ sau khi tắt | Bị từ chối theo kế hoạch |
| Browser/consumer cũ chưa nâng cấp | Có hành vi xử lý và mốc kết thúc rõ ràng |
| Token cũ sau khi tắt implicit | Hiệu lực được đánh giá riêng |
| Silent renew/refresh/logout | Được kiểm chứng theo kiến trúc mới |
| Audit và telemetry | Không chứa token hoặc dữ liệu callback nhạy cảm nguyên vẹn |

Đánh giá lại implicit là xem lại toàn bộ cách ứng dụng nhận, xác minh, giữ và sử dụng bằng chứng đăng nhập. Luồng mới có giá trị khi giảm đúng rủi ro của đường cũ và được kết hợp với quyền tối thiểu, bảo vệ frontend cùng xác minh tại API.