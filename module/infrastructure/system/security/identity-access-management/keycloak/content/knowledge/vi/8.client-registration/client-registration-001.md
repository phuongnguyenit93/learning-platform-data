# Client OIDC và client SAML

Để một ứng dụng sử dụng Keycloak làm nơi đăng nhập tập trung, cần đăng ký ứng dụng đó dưới dạng client trong một realm. Loại client xác định giao thức mà ứng dụng và Keycloak dùng để trao đổi yêu cầu đăng nhập, kết quả xác thực và thông tin người dùng.

Hai lựa chọn phổ biến là OpenID Connect, thường viết tắt OIDC, và SAML 2.0. Cả hai có thể phục vụ đăng nhập một lần, nhưng khác nhau về vai trò giao thức, định dạng thông điệp, endpoint, cách quản lý khóa và cách ứng dụng tiếp tục truy cập tài nguyên sau khi đăng nhập.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Xác định client OIDC hoặc client SAML cần đại diện cho thành phần nào.
- Giải thích quan hệ giữa Keycloak và ứng dụng trong từng giao thức.
- Phân biệt client ID, redirect URI, SAML Entity ID và ACS URL.
- Chuẩn bị cấu hình đăng ký tối thiểu, có kiểm soát về luồng, khóa và dữ liệu truyền đi.
- Chọn giao thức theo khả năng ứng dụng và nhu cầu tích hợp.
- Kiểm tra những điều kiện tin cậy quan trọng trước khi coi đăng nhập là thành công.

Bài học sử dụng ứng dụng web và API làm ví dụ, không phụ thuộc ngôn ngữ hay framework. Tên mục trong Admin Console có thể khác giữa phiên bản; nội dung tập trung vào ý nghĩa cấu hình và kết quả cần xác minh.

## 2. Client trong Keycloak đại diện cho điều gì?

Một realm có thể phục vụ nhiều ứng dụng:

```text
Realm: company
  |
  +-- Client OIDC: employee-portal
  +-- Client OIDC: warehouse-web
  +-- Client SAML: legacy-expense
  +-- Client cho mô hình quyền/API: orders-api, nếu kiến trúc cần
```

Client là bản đăng ký của một thành phần tham gia tích hợp với Keycloak. Bản đăng ký xác định cách thành phần đó được nhận diện, giao thức được dùng, những endpoint tin cậy, luồng được phép và dữ liệu có thể nhận.

Không nên dùng một client chung cho tất cả ứng dụng chỉ vì chúng ở cùng realm. Khi các ứng dụng có callback, chủ sở hữu, mức tin cậy hoặc cơ chế quản lý credential khác nhau, dùng client riêng giúp giảm phạm vi ảnh hưởng và quản trị rõ ràng hơn.

Cũng không có quy tắc bắt buộc cứ mỗi API kiểm tra JWT là phải có một client thực hiện đăng nhập tương tác. Trong một số kiến trúc, client được tạo cho API để quản lý client role hoặc audience; API vẫn đóng vai trò resource server và không cần tự mở trang đăng nhập. Cần phân biệt vai trò của thành phần với đối tượng cấu hình được tạo trong Keycloak.

## 3. Vai trò của các bên trong OIDC và SAML

### Với OIDC

Keycloak đóng vai trò OpenID Provider và cung cấp các chức năng authorization server liên quan. Ứng dụng muốn đăng nhập người dùng đóng vai trò OIDC client, còn gọi là Relying Party.

```text
Người dùng và trình duyệt
  -> Ứng dụng OIDC / Relying Party
  -> Keycloak / OpenID Provider
```

OIDC xây trên OAuth 2.0 để cung cấp lớp danh tính. OAuth 2.0 tập trung vào ủy quyền truy cập tài nguyên; OIDC bổ sung cơ chế để client nhận và xác minh kết quả xác thực người dùng.

### Với SAML

Keycloak thường đóng vai trò Identity Provider, viết tắt IdP. Ứng dụng sử dụng đăng nhập SAML đóng vai trò Service Provider, viết tắt SP.

```text
Người dùng và trình duyệt
  -> Ứng dụng SAML / Service Provider
  -> Keycloak / Identity Provider
```

Client SAML đăng ký trong Keycloak đại diện cho SP mà Keycloak sẽ tin cậy và gửi kết quả xác thực đến.

Keycloak cũng có thể liên kết tới một IdP bên ngoài bằng cơ chế identity brokering. Đó là cấu hình một phía tích hợp khác: khi cấu hình ứng dụng làm client SAML, không đồng nghĩa bạn đang cấu hình một SAML IdP bên ngoài cho realm.

## 4. So sánh tổng quan

| Tiêu chí | Client OIDC | Client SAML |
|---|---|---|
| Vai trò ứng dụng đăng nhập | Relying Party / OIDC client | Service Provider |
| Vai trò Keycloak | OpenID Provider | Identity Provider |
| Dữ liệu xác thực chính | ID token và các thông tin giao thức liên quan | SAML assertion trong response |
| Định dạng thường gặp | JSON, JWT và tham số HTTP | XML |
| Luồng minh họa | Authorization Code với PKCE theo loại ứng dụng | SP-initiated SSO bằng AuthnRequest và SAML Response |
| Định danh ứng dụng | Client ID | SP Entity ID, thường được dùng làm client ID SAML trong Keycloak |
| Điểm nhận kết quả ở ứng dụng | Redirect URI / callback | Assertion Consumer Service URL, viết tắt ACS |
| Cấu hình khám phá | OIDC discovery document | SAML metadata |
| Quản lý khóa | Khóa ký của OP, JWKS; credential client nếu có | Certificate và khóa ký của IdP/SP theo cấu hình |
| Truy cập API | Access token theo kiến trúc OAuth/OIDC | Assertion SSO không tự là access token API thông thường |
| Làm mới token | Có thể có refresh token nếu luồng và chính sách cho phép | Không có cơ chế refresh token tương đương ngay trong SAML SSO |
| Đăng xuất | Cơ chế OIDC/logout được Keycloak và client hỗ trợ | SAML Single Logout khi hai bên hỗ trợ và cấu hình phù hợp |

OIDC không chỉ dành cho ứng dụng mới, và SAML không chỉ dành cho ứng dụng cũ. Khả năng giao thức của sản phẩm, yêu cầu hợp đồng và năng lực vận hành mới là căn cứ lựa chọn.

## 5. Client OIDC: những cấu hình cốt lõi

### 5.1. Client ID

Client ID nhận diện ứng dụng trong realm. Ví dụ:

```text
employee-portal
```

Client ID thường được truyền trong yêu cầu giao thức, vì vậy không phải bí mật. Không coi việc biết client ID là đủ để giả mạo một confidential client; cơ chế xác thực client là lớp cấu hình riêng.

Nếu ứng dụng có các môi trường phát triển, kiểm thử và sản xuất, nên có bản đăng ký và credential theo ranh giới môi trường đã thiết kế. Không dùng cùng một secret cho mọi môi trường chỉ để giảm số cấu hình.

### 5.2. Redirect URI

Redirect URI là nơi Keycloak được phép đưa trình duyệt trở lại sau bước giao thức tương ứng. Ví dụ:

```text
https://portal.example.internal/oidc/callback
```

Ứng dụng gửi redirect URI trong yêu cầu; Keycloak phải kiểm tra nó với danh sách được đăng ký. Đăng ký URI quá rộng có thể tạo cơ hội đưa kết quả đăng nhập đến endpoint không mong muốn.

Ưu tiên callback cụ thể. Nếu có nhu cầu dùng mẫu hoặc nhiều callback, giới hạn chúng theo khả năng triển khai và xác minh từng trường hợp. Không sao chép một wildcard rộng từ môi trường phát triển sang sản xuất.

Redirect URI, URL gốc của ứng dụng và URL sau đăng xuất có mục đích khác nhau. Điền URL trang chủ không bảo đảm callback hoặc logout đã được cấu hình đúng.

### 5.3. Khả năng giữ bí mật và xác thực client

Ứng dụng có thể giữ credential an toàn ở máy chủ thì có thể sử dụng cơ chế xác thực client phù hợp. Một ứng dụng chạy hoàn toàn trong trình duyệt hoặc ứng dụng được phân phối tới thiết bị người dùng không nên được xem là có khả năng giữ một secret dùng chung một cách bí mật.

| Kiểu ứng dụng | Hướng thiết kế điển hình |
|---|---|
| Web có backend giữ credential | Authorization Code, xác thực client phù hợp và PKCE theo chính sách |
| Ứng dụng trình duyệt không có nơi giữ secret | Public client, Authorization Code với PKCE và cấu hình trình duyệt phù hợp |
| Ứng dụng native | Public client, Authorization Code với PKCE và callback theo nền tảng |
| Dịch vụ nền không có người dùng tương tác | Client credentials nếu phù hợp, service account và quyền được cấp riêng |

Một secret nhúng trong JavaScript, ứng dụng desktop hoặc gói cài đặt không trở thành an toàn vì được làm rối mã. PKCE giúp bảo vệ quá trình đổi authorization code theo luồng; nó không biến public client thành nơi giữ secret.

### 5.4. Chỉ bật khả năng cần thiết

Một client web dùng Authorization Code không nhất thiết cần các grant hoặc khả năng không liên quan. Service account cũng không cần được bật chỉ vì ứng dụng có một backend.

Đăng ký client nên xác định rõ:

- Có đăng nhập tương tác không.
- Có sử dụng service account không.
- Có những grant hoặc khả năng bổ sung nào được cho phép.
- Cơ chế PKCE và xác thực client nào được yêu cầu.
- Các giới hạn hoặc chính sách client liên quan.

Không bật mọi khả năng để tránh phải quyết định. Mỗi đường phát hành token thêm vào đều là một đường cần kiểm tra và vận hành.

### 5.5. Web origins và CORS

Với tích hợp có yêu cầu từ trình duyệt, cấu hình origin được phép theo nhu cầu thực tế. Origin thường gồm scheme, host và port, không phải callback path.

Ví dụ:

```text
Origin:       https://portal.example.internal
Redirect URI: https://portal.example.internal/oidc/callback
```

CORS không xác thực người dùng và không thay thế kiểm tra redirect URI. Một API vẫn phải xác minh token và quyền ngay cả khi yêu cầu đến từ origin được phép.

## 6. Luồng OIDC minh họa

Với Authorization Code và PKCE:

```text
1. Người dùng mở employee-portal.
2. Ứng dụng tạo dữ liệu liên kết yêu cầu, state và PKCE.
3. Trình duyệt được đưa tới authorization endpoint của Keycloak.
4. Keycloak xác thực người dùng theo chính sách của realm.
5. Keycloak đưa trình duyệt về callback đã được đăng ký, kèm code.
6. Client đổi code tại token endpoint, kèm dữ liệu PKCE và xác thực client nếu có.
7. Client xác minh kết quả theo giao thức và tạo trạng thái phiên ứng dụng.
8. Khi gọi API, dùng access token phù hợp với API đó.
```

Ứng dụng cần bảo vệ việc liên kết yêu cầu với phản hồi. `state`, PKCE và `nonce` khi được sử dụng có các mục đích cụ thể, cần được tạo, lưu và kiểm tra đúng theo luồng cùng thư viện giao thức.

Không coi việc callback có tham số `code` là người dùng đã được xác thực. Client còn phải hoàn tất trao đổi và xác minh kết quả.

### Ba loại token không đồng nghĩa

| Loại token | Mục đích chính trong kiến trúc thông thường |
|---|---|
| ID token | Cung cấp kết quả xác thực cho client OIDC theo hợp đồng giao thức |
| Access token | Cho phép truy cập resource server/API trong phạm vi được cấp |
| Refresh token | Xin token mới theo phiên và chính sách, nếu được cấp |

ID token có `aud` hướng tới client nhận kết quả xác thực. Access token cần audience và phạm vi phù hợp với API. Không dùng ID token để gọi API chỉ vì nó cũng là JWT có chữ ký.

## 7. Client SAML: những cấu hình cốt lõi

### 7.1. SP Entity ID và client ID

SP Entity ID là định danh của Service Provider trong trao đổi SAML. Trong Keycloak, client ID của client SAML thường cần khớp Entity ID mà SP sử dụng.

Ví dụ:

```text
https://expense.example.internal/saml/metadata
```

Entity ID có thể có hình thức URL nhưng chức năng chính là định danh; không nên tự suy rằng mọi Entity ID đều là endpoint để nhận đăng nhập.

Entity ID của SP cũng khác Entity ID của Keycloak IdP. Hai bên cần biết đúng định danh của nhau qua cấu hình hoặc metadata.

### 7.2. ACS URL

ACS là endpoint mà SP dùng để nhận và xử lý SAML Response. Ví dụ:

```text
https://expense.example.internal/saml/acs
```

ACS không phải trang chủ hoặc trang đăng nhập tùy ý. Nếu nhập nhầm endpoint, trình duyệt có thể đến đúng tên miền nhưng ứng dụng không xử lý được kết quả xác thực.

Phải giới hạn endpoint nhận assertion phù hợp với SP được đăng ký. Không cho phép một yêu cầu đưa response tới địa chỉ bất kỳ chỉ vì yêu cầu đó chứa một Entity ID đã biết.

### 7.3. Binding

SAML có nhiều binding xác định cách chuyển thông điệp qua HTTP. Trong một cấu hình SSO trình duyệt, có thể gặp HTTP-Redirect cho yêu cầu và HTTP-POST cho phản hồi, tùy khả năng hai bên.

Cấu hình phải thống nhất giữa IdP và SP. HTTP-POST không đồng nghĩa thông điệp tự được mã hóa; bảo vệ đường truyền vẫn cần HTTPS, và mã hóa assertion là một cấu hình khác.

### 7.4. NameID và thuộc tính

NameID là cách biểu diễn định danh chủ thể trong assertion theo format đã thỏa thuận. SP có thể yêu cầu một format cụ thể hoặc sử dụng một thuộc tính riêng làm khóa liên kết người dùng.

Cần quyết định:

- Định danh nào ổn định trong phạm vi tích hợp.
- Nếu đổi email hoặc username thì liên kết tài khoản có bị ảnh hưởng không.
- Có cần định danh riêng theo SP không.
- Những thuộc tính nào thực sự cần truyền.

Không dùng email làm khóa bất biến mà không phân tích khả năng đổi hoặc tái sử dụng địa chỉ. Cũng không đổi NameID tùy tiện sau khi SP đã tạo quan hệ dữ liệu với người dùng.

### 7.5. Chữ ký và mã hóa

Hai bên cần thống nhất:

- SP có ký AuthnRequest hay không và IdP có yêu cầu chữ ký đó không.
- Response, assertion hoặc cả hai được ký theo chính sách nào.
- SP tin certificate nào của IdP để kiểm tra chữ ký.
- Có mã hóa assertion không và SP có khóa giải mã phù hợp không.

Chữ ký giúp xác minh nguồn và tính toàn vẹn trong phạm vi cơ chế tin cậy đã thiết lập. Mã hóa bảo vệ nội dung cho bên nhận. Hai cơ chế có mục đích khác nhau và không thay thế kiểm tra audience, destination, thời gian hay liên kết yêu cầu.

Certificate công khai phục vụ xác minh không phải private key. Không đưa private key của IdP hoặc SP vào tài liệu dùng chung, repository hoặc phiếu hỗ trợ.

## 8. Luồng SAML minh họa

Với SP-initiated SSO:

```text
1. Người dùng truy cập legacy-expense.
2. SP tạo AuthnRequest và lưu thông tin liên kết yêu cầu.
3. Trình duyệt chuyển yêu cầu tới Keycloak IdP bằng binding đã cấu hình.
4. Keycloak xác thực người dùng theo chính sách của realm.
5. Keycloak tạo SAML Response chứa assertion và bảo vệ theo cấu hình.
6. Trình duyệt chuyển response tới ACS của SP.
7. SP kiểm tra toàn bộ điều kiện tin cậy và ràng buộc giao thức.
8. SP tạo phiên ứng dụng cho người dùng đã được liên kết.
```

SP không nên coi một XML có trường tên người dùng là bằng chứng đăng nhập. Nó cần thư viện SAML tin cậy và cấu hình xác minh đầy đủ.

Những điều kiện kiểm tra thường gồm:

- Issuer đúng IdP được tin cậy.
- Chữ ký hợp lệ với khóa được tin cậy và chính sách ký đã thỏa thuận.
- Audience phù hợp với SP.
- Destination, Recipient và endpoint nhận phù hợp.
- Các điều kiện thời gian và độ lệch đồng hồ được giới hạn hợp lý.
- Liên kết với yêu cầu, chẳng hạn `InResponseTo`, trong luồng cần liên kết.
- Cơ chế chống phát lại và xử lý subject confirmation phù hợp.

Đừng tự viết bộ phân tích XML và kiểm tra chữ ký riêng chỉ để “đọc assertion”. Việc xác minh phải gắn chữ ký với đúng dữ liệu được sử dụng, tránh chấp nhận một phần XML không được bảo vệ như kỳ vọng.

### IdP-initiated SSO là một trường hợp riêng

Một số ứng dụng hỗ trợ khởi đầu đăng nhập từ phía IdP mà không có AuthnRequest tương ứng trước đó. Luồng này có điều kiện và giới hạn khác về liên kết yêu cầu.

Chỉ bật khi SP và chính sách tích hợp cho phép, rồi kiểm tra riêng. Không vô hiệu hóa kiểm tra liên kết của luồng SP-initiated chỉ để làm một cấu hình IdP-initiated hoạt động.

## 9. Discovery và metadata

Cả hai giao thức đều có cơ chế công bố cấu hình để giảm lỗi sao chép endpoint và khóa.

Ví dụ với Keycloak có URL gốc `https://sso.example.internal` và realm `company`:

```text
OIDC discovery:
https://sso.example.internal/realms/company/.well-known/openid-configuration

SAML IdP metadata:
https://sso.example.internal/realms/company/protocol/saml/descriptor
```

URL gốc phải phản ánh hostname và context path thực tế của triển khai. Nếu Keycloak nằm sau reverse proxy, cần cấu hình URL công khai nhất quán; không để ứng dụng nhận issuer hoặc endpoint nội bộ không thể truy cập.

### Với OIDC discovery

Discovery cung cấp thông tin như issuer, authorization endpoint, token endpoint và địa chỉ JWKS theo khả năng máy chủ.

Client nên sử dụng nguồn cấu hình tin cậy, kiểm tra issuer và xử lý luân chuyển khóa theo cơ chế thư viện hỗ trợ. Không tải một discovery URL do người dùng tùy ý nhập rồi mặc định tin mọi issuer được trả về.

### Với SAML metadata

Metadata có thể mô tả Entity ID, endpoint, binding và certificate. Có metadata IdP để SP biết Keycloak, và metadata SP để IdP biết ứng dụng.

Import metadata là một bước tiện lợi, không phải bảo đảm mọi cấu hình đều phù hợp. Sau import vẫn cần kiểm tra ACS, Entity ID, chính sách ký, NameID, logout và thuộc tính được truyền.

Metadata công khai có thể chứa certificate và endpoint, nhưng nguồn cung cấp phải được xác minh. Một metadata bị thay thế có thể làm ứng dụng tin nhầm khóa hoặc gửi thông điệp tới sai nơi.

## 10. Thuộc tính, role và quyền ứng dụng

Cả client OIDC và SAML đều có thể nhận dữ liệu người dùng và role thông qua mapper phù hợp.

| Nhu cầu | OIDC | SAML |
|---|---|---|
| Dữ liệu hồ sơ | Claim trong token hoặc đầu ra tương ứng | Attribute trong assertion |
| Định danh người dùng | Issuer và subject theo cấu hình | IdP cùng NameID hoặc thuộc tính định danh đã thỏa thuận |
| Role | Claim role theo mapper | Attribute role theo mapper |
| Phạm vi quyền | Client scope, role scope và mapper liên quan | Mapper và cấu hình tích hợp tương ứng |
| Thực thi nghiệp vụ | API hoặc ứng dụng kiểm tra | SP hoặc ứng dụng kiểm tra |

Không mặc định ứng dụng sẽ hiểu role chỉ vì Keycloak đã phát nó. Hợp đồng cần ghi rõ tên claim hoặc attribute, định dạng một hay nhiều giá trị, namespace và ý nghĩa quyền.

Ví dụ, `reader` của ứng dụng đơn hàng không tự có cùng ý nghĩa với `reader` của ứng dụng tài chính. Nếu gom mọi role vào một thuộc tính không phân biệt client, ứng dụng có thể diễn giải sai phạm vi.

Với hệ thống đa tenant, một role hành động vẫn cần đi cùng kiểm tra membership và tenant của tài nguyên. Chọn OIDC hay SAML không tự cung cấp phân tách dữ liệu giữa các tenant.

## 11. Đăng nhập một lần không đồng nghĩa phiên ứng dụng giống nhau

Keycloak có phiên của mình, còn mỗi ứng dụng có thể có phiên riêng. Khi người dùng đã có phiên SSO hợp lệ ở Keycloak, ứng dụng thứ hai có thể hoàn tất xác thực mà không yêu cầu nhập lại credential, theo chính sách và điều kiện phiên.

```text
Phiên Keycloak
  +-- phiên employee-portal
  +-- phiên legacy-expense
  +-- token hoặc phiên của ứng dụng khác
```

Đăng xuất một ứng dụng không chắc đã kết thúc phiên Keycloak hoặc mọi ứng dụng khác. Ngược lại, kết thúc phiên Keycloak không bảo đảm mọi ứng dụng tự quản phiên đã nhận và xử lý thông báo đúng.

### Với OIDC

Cần kiểm tra các khả năng logout được sử dụng, endpoint, redirect sau logout và cơ chế thông báo đến client nếu có. Access token đã phát hành có cách hết hiệu lực hoặc thu hồi riêng theo kiến trúc.

### Với SAML

Single Logout cần sự hỗ trợ và cấu hình tương ứng ở IdP và SP, bao gồm endpoint, binding, chữ ký và thông tin phiên liên quan. Không bật một tùy chọn rồi mặc định mọi SP đều hỗ trợ đầy đủ.

Cần thử nghiệm cả trường hợp người dùng có nhiều ứng dụng mở đồng thời và trường hợp một ứng dụng không nhận được thông báo đăng xuất.

## 12. Chọn OIDC hay SAML?

| Tình huống | Hướng xem xét |
|---|---|
| Ứng dụng hỗ trợ OIDC tốt, cần tích hợp với API và mô hình OAuth | OIDC thường là lựa chọn phù hợp |
| Sản phẩm doanh nghiệp chỉ cung cấp SAML SSO | Dùng SAML theo hợp đồng của SP |
| Ứng dụng native hoặc trình duyệt với luồng hiện đại được hỗ trợ | Đánh giá OIDC với PKCE và mô hình client phù hợp |
| Đối tác có bộ metadata và yêu cầu SAML cụ thể | Đánh giá SAML cùng yêu cầu về khóa, NameID và logout |
| Dịch vụ nền cần gọi API không có người dùng | Đánh giá OAuth client credentials và service account, không xem SAML browser SSO là thay thế trực tiếp |
| Hai giao thức đều được hỗ trợ | So sánh thư viện, khả năng xác minh, vận hành khóa, logout và hợp đồng dữ liệu |

Không chọn chỉ vì “JWT dễ đọc hơn XML” hoặc “SAML có certificate nên an toàn hơn”. An toàn phụ thuộc luồng được chọn, điều kiện xác minh, giới hạn endpoint, quản lý khóa và cách ứng dụng thực thi quyền.

Cũng không cần buộc mọi ứng dụng trong realm dùng cùng một giao thức. Keycloak có thể cung cấp một trải nghiệm xác thực trung tâm trong khi từng ứng dụng dùng giao thức phù hợp với nó.

## 13. Quy trình đăng ký client có thể kiểm tra được

### Bước 1: thu thập hợp đồng ứng dụng

Trước khi tạo client, cần biết:

```text
Tên ứng dụng và chủ sở hữu
Môi trường triển khai
Giao thức hỗ trợ
Vai trò ứng dụng: RP, SP, resource server hay dịch vụ nền
URL công khai và endpoint nhận kết quả
Khả năng giữ credential hoặc private key
Định danh người dùng cần dùng
Role và thuộc tính thực sự cần nhận
Yêu cầu phiên và đăng xuất
```

Không lấy một cấu hình client khác rồi đổi tên nếu chưa kiểm tra các trường phụ thuộc môi trường và mức tin cậy.

### Bước 2: chọn đúng giao thức và định danh

Với OIDC, thống nhất client ID và các luồng được phép. Với SAML, đối chiếu client ID với SP Entity ID và metadata của SP.

Nếu thay đổi giao thức của một tích hợp đang hoạt động, hãy xem đó là một kế hoạch chuyển đổi hợp đồng. Không coi OIDC và SAML là hai cách đóng gói có thể thay thế mà không ảnh hưởng ứng dụng.

### Bước 3: giới hạn endpoint

Đăng ký callback, ACS, logout và origin đúng mục đích. Tách endpoint phát triển khỏi sản xuất theo ranh giới môi trường đã thiết kế.

HTTPS và hostname công khai phải nhất quán với ứng dụng cùng cấu hình Keycloak sau proxy.

### Bước 4: cấu hình trust và credential

Với OIDC, thiết lập xác thực client nếu cần, PKCE và cơ chế tin cậy khóa ký của Keycloak. Với SAML, thiết lập certificate, ký, mã hóa nếu dùng, cùng các điều kiện tin cậy ở SP.

Lập kế hoạch luân chuyển credential và khóa trước khi chúng trở thành phụ thuộc vận hành không ai sở hữu.

### Bước 5: giới hạn dữ liệu

Chọn mapper, scope và role cần thiết. Không truyền toàn bộ hồ sơ, group hoặc danh mục quyền chỉ vì ứng dụng có thể bỏ qua phần không dùng.

### Bước 6: kiểm tra cả thành công lẫn thất bại

Kiểm tra đăng nhập hợp lệ, người thiếu quyền, endpoint sai, token/assertion sai đối tượng, hết hạn và logout. Bằng chứng cần xác nhận ứng dụng đã kiểm tra đúng giao thức, không chỉ rằng trình duyệt được chuyển hướng thành công.

## 14. Quản lý khóa và thay đổi cấu hình

### OIDC

Client cần xử lý khóa ký của Keycloak theo JWKS và cơ chế thư viện phù hợp. Khi khóa luân chuyển, cần tránh tình trạng client chỉ biết một khóa đã sao chép thủ công và từ chối mọi token mới.

Nếu client dùng secret hoặc khóa riêng để xác thực, phải có chủ sở hữu và quy trình luân chuyển tương ứng. Credential của client khác với khóa Keycloak dùng để ký ID token hoặc access token.

### SAML

SP và IdP cần thống nhất cách cập nhật certificate và khoảng chuyển tiếp khi đổi khóa. Một SP chỉ tin certificate cũ có thể ngừng đăng nhập ngay khi IdP đổi sang khóa ký mới.

Không sửa bằng cách tắt xác minh chữ ký. Hãy cập nhật nguồn trust theo kế hoạch và kiểm tra metadata, certificate cùng thông điệp thực tế.

### Thay đổi định danh và endpoint

Đổi client ID, Entity ID, issuer, callback hoặc ACS có thể làm hỏng liên kết và xác minh. Những trường này cần được quản lý như hợp đồng tích hợp, có đánh giá phụ thuộc và phương án chuyển đổi.

Đổi email hay username của người dùng cũng phải được thử nếu ứng dụng dùng một trong các trường đó để nối tài khoản.

## 15. Lỗi thường gặp khi tích hợp

| Triệu chứng | Nguyên nhân cần kiểm tra |
|---|---|
| OIDC bị từ chối redirect | URI thực tế không khớp đăng ký, scheme/host/path hoặc proxy sai |
| OIDC đổi code thất bại | Client ID, xác thực client, PKCE, redirect URI hoặc code không hợp lệ |
| API từ chối token sau đăng nhập OIDC | Dùng nhầm ID token, sai audience, thiếu role hoặc token không còn hợp lệ |
| SAML báo không tìm thấy client/SP | Entity ID không khớp client ID hoặc yêu cầu đến sai realm |
| SAML response đến trang không xử lý được | ACS hoặc binding không khớp khả năng SP |
| SAML báo lỗi chữ ký | Sai certificate, chính sách ký không khớp, khóa đã đổi hoặc thông điệp không hợp lệ |
| SAML báo lỗi audience/recipient | Entity ID, ACS hoặc điều kiện nhận không khớp |
| Đăng nhập được nhưng tạo tài khoản trùng | Quy tắc định danh hoặc liên kết tài khoản không ổn định |
| Một ứng dụng logout, ứng dụng khác vẫn còn phiên | Tích hợp logout và phiên ứng dụng chưa được xử lý đầy đủ |
| Môi trường thử nghiệm chạy, sản xuất lỗi | URL công khai, proxy, credential, metadata hoặc endpoint không được tách đúng |

Không tắt kiểm tra thời gian, audience, chữ ký hoặc liên kết yêu cầu chỉ để vượt qua lỗi cấu hình. Hãy xác định trường không khớp và sửa hợp đồng của hai bên.

## 16. Bài thực hành đối chiếu hai client

Trong realm thử nghiệm, chuẩn bị một ứng dụng mẫu OIDC và một SP SAML có khả năng xác minh chuẩn.

| Bước | OIDC | SAML |
|---|---|---|
| 1 | Tạo client và đăng ký callback cụ thể | Tạo client theo SP Entity ID và ACS |
| 2 | Cấu hình luồng, PKCE và xác thực client phù hợp | Cấu hình binding và chính sách chữ ký |
| 3 | Dùng discovery để xác định endpoint, khóa | Trao đổi metadata đúng chiều IdP/SP |
| 4 | Thỏa thuận subject và claim tối thiểu | Thỏa thuận NameID và attribute tối thiểu |
| 5 | Đăng nhập và xác minh ID token theo giao thức | Đăng nhập và xác minh response/assertion |
| 6 | Gọi API bằng access token phù hợp nếu có | Tạo phiên SP; không dùng assertion như API token tùy ý |
| 7 | Thử callback hoặc audience sai | Thử ACS, audience hoặc điều kiện thời gian sai |
| 8 | Thử logout và phiên đồng thời | Thử SLO và phiên đồng thời |
| 9 | Thực hành luân chuyển khóa/credential có kế hoạch | Thực hành cập nhật certificate có kế hoạch |

Dùng tài khoản và dữ liệu thử nghiệm. Không gửi token thật, assertion chứa dữ liệu cá nhân hoặc private key tới công cụ phân tích công khai.

Sau mỗi bước, ghi nhận bằng chứng ở cả Keycloak và ứng dụng. Sự kiện xác thực thành công tại Keycloak chưa đủ chứng minh SP/RP đã xác minh đúng hoặc áp dụng đúng quyền nghiệp vụ.

## 17. Câu hỏi tự đánh giá

1. Trong tích hợp ứng dụng SAML với Keycloak, bên nào là SP và bên nào là IdP?
2. Client ID OIDC có phải bí mật không? Credential client dùng để giải quyết vấn đề gì khác?
3. Redirect URI và ACS URL có vai trò tương tự ở mức nào, và vì sao không thể thay thế tùy ý?
4. Vì sao ứng dụng trình duyệt không nên giữ một client secret dùng chung?
5. Access token và ID token khác nhau về đối tượng sử dụng như thế nào?
6. SAML Entity ID khác endpoint nhận assertion ở điểm nào?
7. Metadata giúp giảm lỗi gì, và vì sao import metadata chưa đủ để hoàn tất kiểm tra?
8. Những điều kiện nào SP cần kiểm tra ngoài việc response chứa tên người dùng?
9. Vì sao đăng xuất tại Keycloak không tự chứng minh mọi phiên ứng dụng đã kết thúc?
10. Khi cả OIDC và SAML đều được hỗ trợ, các yếu tố vận hành nào nên ảnh hưởng đến lựa chọn?

Client OIDC và client SAML đều là các hợp đồng tin cậy giữa ứng dụng với Keycloak. Chọn giao thức theo khả năng tích hợp, khai báo đúng định danh và endpoint, giới hạn dữ liệu được phát hành, rồi kiểm tra đầy đủ ở ứng dụng nhận kết quả. Đăng ký đúng client là nền tảng để đăng nhập một lần hoạt động ổn định và để các lớp phân quyền phía sau có đầu vào đáng tin cậy.