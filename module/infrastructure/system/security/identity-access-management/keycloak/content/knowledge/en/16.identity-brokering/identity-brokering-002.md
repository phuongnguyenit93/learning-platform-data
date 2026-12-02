# Nhà cung cấp OIDC, SAML và đăng nhập mạng xã hội

Một nền tảng học tập có thể phục vụ đồng thời nhân viên đăng nhập bằng tài khoản doanh nghiệp, đối tác sử dụng SAML và người học cá nhân chọn đăng nhập bằng tài khoản mạng xã hội. Nếu từng ứng dụng tích hợp riêng với từng nguồn danh tính, số quan hệ tin cậy, callback và quy tắc ánh xạ sẽ tăng nhanh.

Trong mô hình **identity brokering**, Keycloak đứng giữa ứng dụng và các nhà cung cấp danh tính bên ngoài. Ứng dụng thiết lập quan hệ tin cậy với Keycloak; Keycloak thiết lập những quan hệ tin cậy riêng với từng nguồn danh tính. Mô hình này tập trung việc điều phối đăng nhập, nhưng vẫn cần quyết định rõ danh tính nào được tin cậy và có thể làm gì.

Bài học thuộc chương **Identity brokering** của `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`. Nội dung tập trung vào giao thức, cấu hình và ranh giới bảo mật dùng chung cho mọi công nghệ ứng dụng, không phụ thuộc Java hay Spring.

## 1. Hai phía của một identity broker

Keycloak có vai trò khác nhau trên hai chặng:

| Quan hệ | Vai trò của Keycloak | Bên tin cậy kết quả do Keycloak phát hành hoặc xác thực |
|---|---|---|
| Ứng dụng OIDC → Keycloak | OpenID Provider đối với ứng dụng | Ứng dụng kiểm tra kết quả OIDC của Keycloak |
| Keycloak → OIDC IdP ngoài | OIDC client/Relying Party | Keycloak kiểm tra kết quả từ IdP ngoài |
| Ứng dụng SAML → Keycloak | SAML Identity Provider đối với ứng dụng | Ứng dụng kiểm tra assertion của Keycloak |
| Keycloak → SAML IdP ngoài | SAML Service Provider | Keycloak kiểm tra assertion từ IdP ngoài |

Hai chặng không bắt buộc dùng cùng giao thức. Một ứng dụng dùng OIDC có thể nhận người dùng đã xác thực tại một IdP SAML thông qua Keycloak. Ngược lại, ứng dụng SAML có thể sử dụng nguồn danh tính được Keycloak kết nối bằng OIDC.

```mermaid
flowchart LR
    A[Ứng dụng web OIDC] --> K[Keycloak realm learning]
    B[Ứng dụng cũ SAML] --> K
    K --> O[IdP doanh nghiệp OIDC]
    K --> S[IdP đối tác SAML]
    K --> G[Nhà cung cấp đăng nhập xã hội]
```

Trong hành trình broker thông thường, Keycloak xác thực kết quả từ upstream rồi phát hành kết quả của mình cho ứng dụng. Không coi ID token, access token hoặc assertion của upstream là dữ liệu được chuyển nguyên vẹn xuống mọi ứng dụng. [Tổng quan identity brokering của Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_identity_broker).

Điều này tạo ra hai hợp đồng độc lập:

- **Hợp đồng nguồn danh tính:** Keycloak chấp nhận issuer, khóa, định danh và thuộc tính nào từ upstream?
- **Hợp đồng ứng dụng:** Keycloak phát hành claim, role, audience và điều kiện xác thực nào cho client?

Một upstream thêm claim mới không có nghĩa claim đó phải tự xuất hiện trong token của mọi client. Một group của upstream cũng không tự trở thành quyền quản trị trong realm.

## 2. OIDC, SAML và social login khác nhau thế nào?

OIDC và SAML là các giao thức. **Social login** mô tả cách dùng tài khoản của một dịch vụ bên ngoài để đăng nhập; đó không phải tên của một giao thức duy nhất.

| Tiêu chí | OIDC | SAML 2.0 | Đăng nhập mạng xã hội |
|---|---|---|---|
| Bản chất | Lớp danh tính trên OAuth 2.0 | Chuẩn trao đổi assertion và giao thức liên quan | Nhóm tích hợp theo nhà cung cấp |
| Dữ liệu quen thuộc | ID token, claim, endpoint JSON/HTTP | XML response, assertion, attribute | Phụ thuộc API và giao thức của dịch vụ |
| Thiết lập tin cậy | Issuer, client, endpoint, khóa xác minh | Entity ID, metadata, endpoint, chứng thư | App registration và cấu hình riêng của provider |
| Ngữ cảnh thường gặp | Ứng dụng và nền tảng danh tính hiện đại | SSO doanh nghiệp, liên kết đối tác | Sản phẩm phục vụ người dùng cá nhân hoặc cộng đồng |
| Điểm cần kiểm tra | Định danh `sub`, issuer, audience và vòng đời khóa | NameID, chữ ký, audience, binding và thời gian | Email thiếu/ẩn, scope, chính sách app và thay đổi API |

Không có kết luận chung rằng OIDC luôn an toàn hơn SAML hoặc social login luôn đủ cho mọi chức năng. Tính an toàn phụ thuộc quan hệ tin cậy, cấu hình, chính sách tài khoản và cách kiểm tra kết quả.

Một nền tảng có thể cho phép tài khoản xã hội đọc khóa học công khai nhưng yêu cầu nguồn danh tính doanh nghiệp và mức xác thực cao hơn để quản trị dữ liệu nhân sự. Quyết định đó phải được thể hiện bằng chính sách truy cập, không chỉ bằng vị trí của nút đăng nhập.

## 3. Kết nối một nhà cung cấp OIDC

### 3.1. Các thành phần phải thống nhất

Đối với upstream OIDC, Keycloak đóng vai trò client đã đăng ký tại nhà cung cấp. Bộ thông tin cơ bản gồm:

- Issuer được chấp nhận.
- Authorization endpoint và token endpoint.
- Khóa công khai hoặc JWKS để kiểm tra token theo cấu hình.
- Client ID và phương thức xác thực client được hai bên hỗ trợ.
- Redirect URI của broker tại Keycloak.
- Scope và các claim cần thiết.
- UserInfo endpoint nếu tích hợp sử dụng nó.

OIDC Discovery cho phép lấy metadata từ vị trí chuẩn, bao gồm endpoint và thông tin liên quan đến khóa. Việc discovery trả JSON hợp lệ không thay thế việc kiểm tra đúng issuer và nguồn metadata đáng tin cậy. [OpenID Connect Discovery](https://openid.net/specs/openid-connect-discovery-1_0.html).

Ví dụ metadata rút gọn dưới đây chỉ minh họa các khái niệm, không phải cấu hình nhập trực tiếp cho Keycloak:

```json
{
  "issuer": "https://login.partner.example",
  "authorization_endpoint": "https://login.partner.example/authorize",
  "token_endpoint": "https://login.partner.example/token",
  "jwks_uri": "https://login.partner.example/keys"
}
```

Chỉ sử dụng endpoint hoặc discovery URL do quản trị viên có thẩm quyền cấu hình. Nếu sản phẩm cho tenant tự khai báo IdP, cần kiểm soát đầu vào và kết nối ra ngoài; không để một URL tùy ý trở thành cách truy cập dịch vụ nội bộ qua máy chủ Keycloak.

### 3.2. Định danh ổn định quan trọng hơn email

Trong OIDC, danh tính người dùng được phân biệt bằng cặp **issuer và subject**. `sub` chỉ có ý nghĩa trong phạm vi issuer; email và tên hiển thị không phải định danh bất biến dùng chung giữa mọi nhà cung cấp. [OpenID Connect Core về tính ổn định của claim](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

Ví dụ:

```text
issuer: https://login.company-a.example
sub: 8741

issuer: https://login.company-b.example
sub: 8741
```

Hai bản ghi trên không phải cùng danh tính chỉ vì cùng giá trị `sub`. Tương tự, hai upstream trả cùng email chưa đủ chứng minh người dùng đã có quyền liên kết vào cùng tài khoản Keycloak.

Khi nguồn OIDC có subject theo từng client, thay đổi app registration có thể làm định danh nhận được thay đổi. Trước khi thay client hoặc di chuyển provider, cần kiểm tra tác động tới liên kết đã tồn tại.

### 3.3. Đường đi cơ bản

Một luồng Authorization Code qua upstream OIDC có thể được hiểu như sau:

1. Keycloak tạo yêu cầu gắn với giao dịch broker.
2. Trình duyệt được chuyển đến authorization endpoint của upstream.
3. Upstream xác thực người dùng hoặc sử dụng phiên của họ theo chính sách.
4. Upstream đưa authorization code về callback của Keycloak.
5. Keycloak đổi code tại token endpoint và xử lý kết quả theo giao thức.
6. Sau khi kết quả hợp lệ và các bước tài khoản hoàn tất, Keycloak tiếp tục chặng đăng nhập của ứng dụng.

Việc kiểm tra phải bao gồm issuer, audience, thời hạn và bảo vệ giao dịch phù hợp với flow; không chỉ giải mã token để đọc email. Các cơ chế như state, nonce hoặc PKCE cần được đánh giá theo giao thức và khả năng của phiên bản tích hợp, thay vì tự thay thế bằng một tham số tự đặt.

### 3.4. Những lỗi hay gặp

| Lỗi | Nguyên nhân cần điều tra |
|---|---|
| Redirect URI không hợp lệ | Đăng ký callback của ứng dụng nghiệp vụ thay cho callback broker |
| Issuer không khớp | Nhầm tenant, môi trường hoặc URL issuer |
| Đổi code thất bại | Client credential, phương thức xác thực hoặc endpoint không đúng |
| Không lấy được khóa xác minh | Kết nối mạng, JWKS URL, TLS hoặc luân chuyển khóa |
| Thiếu email | Scope, consent, chính sách hồ sơ hoặc provider không cung cấp |
| Đăng nhập được nhưng thiếu quyền | Ánh xạ upstream và chính sách client chưa đáp ứng hợp đồng |

Không sửa lỗi kiểm tra chữ ký bằng cách tắt kiểm tra. Trước tiên cần xác định issuer, khóa và cấu hình thuật toán mà hai bên đã thống nhất.

## 4. Kết nối một nhà cung cấp SAML

### 4.1. Entity ID và endpoint có vai trò khác nhau

Ở chặng này, Keycloak là Service Provider và hệ thống bên ngoài là Identity Provider. Các thành phần cần thống nhất gồm:

| Thành phần | Mục đích |
|---|---|
| IdP Entity ID | Nhận diện IdP phát hành assertion |
| SP Entity ID | Nhận diện Keycloak trong quan hệ SAML này |
| SSO endpoint và binding | Điểm và cách gửi yêu cầu đăng nhập tới IdP |
| ACS endpoint | Điểm Keycloak nhận phản hồi xác thực |
| Chứng thư/khóa xác minh | Kiểm tra dữ liệu đã ký từ bên được tin cậy |
| NameID và thuộc tính | Xác định chủ thể và dữ liệu hồ sơ |
| Endpoint/chính sách logout | Phối hợp kết thúc phiên nếu hai bên hỗ trợ |

**Entity ID là định danh, không đơn thuần là URL để truy cập.** Hai bên phải thống nhất giá trị chính xác. ACS cũng không phải callback OIDC của ứng dụng đích.

SAML assertion có thể mang thông tin xác thực, thuộc tính và các điều kiện áp dụng. Việc xử lý đúng cần xem xét chủ thể, bên nhận, audience, thời gian và quan hệ với yêu cầu theo profile đang dùng. [OASIS SAML 2.0 Core](https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf).

### 4.2. Metadata hỗ trợ trao đổi cấu hình, không tự tạo niềm tin

Metadata giúp giảm sai sót khi trao đổi entity ID, endpoint và khóa. Nhưng một file XML được import thành công chưa chứng minh nó thuộc đúng đối tác. Cần xác thực nguồn metadata và đối chiếu thông tin qua kênh quản trị đã thống nhất.

Khi cấu hình, cần trả lời:

- Có kiểm tra đúng issuer không?
- Dữ liệu nào bắt buộc phải được ký, bằng khóa nào?
- Keycloak có xác minh chữ ký bằng nguồn khóa được tin cậy không?
- Có yêu cầu ký AuthnRequest hoặc mã hóa assertion không?
- Binding nào được hai bên hỗ trợ?
- Sai lệch đồng hồ cho phép là bao nhiêu?
- Khi đối tác thay chứng thư, khoảng chuyển tiếp được xử lý ra sao?

Mã hóa assertion và ký assertion giải quyết hai mục tiêu khác nhau. Mã hóa bảo vệ khả năng đọc nội dung theo cơ chế đã chọn; chữ ký hỗ trợ kiểm tra nguồn và tính toàn vẹn. Không dùng một cơ chế để suy ra cơ chế còn lại đã được bảo đảm.

### 4.3. Chọn định danh lâu dài

Không nên dùng một NameID thay đổi theo phiên làm khóa bền vững để liên kết cùng người dùng qua nhiều lần đăng nhập. Cần thống nhất NameID hoặc thuộc tính định danh có độ ổn định, phạm vi và chính sách tái cấp phù hợp.

Một địa chỉ email có thể đổi khi người dùng đổi tên, chuyển bộ phận hoặc thay domain. Một mã nhân sự có thể bị tái sử dụng nếu tổ chức không có chính sách giữ định danh. Cần hỏi chủ sở hữu IdP về ngữ nghĩa và vòng đời, không chỉ nhìn giá trị mẫu trong một assertion.

Khi chứng thư hết hạn hoặc chữ ký không hợp lệ, xử lý cấu hình tin cậy và luân chuyển khóa. Không mở đường chấp nhận assertion không được kiểm tra chỉ để đăng nhập tạm thời.

## 5. Đăng nhập mạng xã hội là tích hợp theo nhà cung cấp

### 5.1. Đừng mặc định mọi social provider là OIDC

Một dịch vụ có thể dùng OIDC chuẩn, trong khi dịch vụ khác cung cấp OAuth 2.0 và API hồ sơ riêng. OAuth 2.0 tự nó không quy định đầy đủ một giao thức đăng nhập với ID token giống OIDC.

Ví dụ, tài liệu GitHub mô tả web application flow để nhận authorization code, lấy access token và gọi API theo danh tính người dùng. Đây là lý do một social adapter cần hiểu đặc điểm của provider thay vì chỉ thay URL vào một cấu hình OIDC bất kỳ. [GitHub: Authorizing OAuth apps](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps).

Trong Keycloak, chọn provider dựng sẵn nếu nó phù hợp với dịch vụ và phiên bản đang dùng; nếu dịch vụ công bố OIDC chuẩn, có thể đánh giá provider OIDC tổng quát. Không chọn theo logo hoặc mức độ phổ biến mà bỏ qua khả năng giao thức.

### 5.2. Quy trình thiết lập chung

1. Tạo app registration tại dịch vụ bên ngoài bằng tài khoản quản trị thuộc tổ chức.
2. Chọn phạm vi môi trường và người được phép sử dụng app.
3. Lấy callback do cấu hình provider trong Keycloak hiển thị.
4. Đăng ký callback chính xác tại dịch vụ bên ngoài.
5. Lưu client ID và secret bằng quy trình quản lý secret phù hợp.
6. Yêu cầu scope tối thiểu cho nhu cầu đăng nhập và hồ sơ.
7. Kiểm tra tài khoản mới, tài khoản đã liên kết, từ chối consent và email thiếu.
8. Kiểm tra khả năng mở rộng từ chế độ thử nghiệm sang đối tượng người dùng dự kiến.

Tên mục, yêu cầu duyệt app và quyền API có thể thay đổi theo provider. Khi triển khai thực tế, dùng tài liệu chính thức của nhà cung cấp cho phiên bản và loại app đang sử dụng.

### 5.3. Email có thể không tồn tại trong phản hồi

Một tài khoản xã hội có thể không công khai email, có nhiều email, dùng địa chỉ trung gian hoặc không cấp quyền chia sẻ email. Thiết kế luồng không nên mặc định mọi provider luôn trả email hợp lệ đã xác minh.

Cần xác định trước:

- Email có bắt buộc cho sản phẩm không?
- Nếu thiếu, người dùng bổ sung ở đâu và xác minh thế nào?
- Thay đổi email upstream có cập nhật hồ sơ local không?
- Ai có thẩm quyền quyết định trạng thái đã xác minh?
- Khi email trùng tài khoản local, bước nào chứng minh quyền liên kết?

Không yêu cầu thêm quyền đọc dữ liệu rộng chỉ để làm nút đăng nhập hoạt động. Scope cho phép đọc kho mã nguồn, danh bạ hoặc tài liệu không nên được thêm vào nếu sản phẩm chỉ cần biết danh tính cơ bản.

### 5.4. Tính sẵn sàng và quyền sở hữu app

App registration không nên thuộc duy nhất tài khoản cá nhân của một nhân viên. Cần có chủ sở hữu, người thay thế, quy trình xoay secret và nơi nhận thông báo thay đổi chính sách của provider.

Nếu provider gặp sự cố, người dùng có thể không đăng nhập mới được dù Keycloak vẫn khỏe. Việc có thêm nút đăng nhập khác không tự tạo đường khôi phục cho cùng tài khoản; người dùng chỉ dùng được đường đó khi liên kết và chính sách đã được thiết kế trước.

## 6. Ba loại URL dễ bị nhầm

Giả sử nền tảng có:

```text
Ứng dụng: https://learn.example.com
Keycloak: https://id.example.com
IdP ngoài: https://login.partner.example
```

Các địa chỉ cần phân biệt:

| Địa chỉ | Ai sử dụng? | Đăng ký hoặc cấu hình ở đâu? |
|---|---|---|
| Callback của ứng dụng | Keycloak trả kết quả cho ứng dụng | Client trong Keycloak |
| Callback của broker | IdP ngoài trả kết quả cho Keycloak | App/SP registration tại IdP ngoài |
| Endpoint đăng nhập của IdP | Keycloak đưa người dùng sang upstream | Provider trong Keycloak |

Một callback OIDC broker có thể có hình dạng:

```text
https://id.example.com/realms/learning/broker/corporate-oidc/endpoint
```

Đây là ví dụ cho một triển khai cụ thể. Khi cấu hình thực tế, ưu tiên giá trị Keycloak cung cấp vì hostname, đường dẫn gốc và alias của môi trường có thể khác.

Alias nhận diện provider trong realm và tham gia định tuyến của broker. Chọn tên ổn định như `corporate-oidc` hoặc `partner-saml`; đổi alias sau khi có người dùng cần được xem là thay đổi có tác động đến callback và liên kết, không chỉ đổi nhãn giao diện.

Phân tách cấu hình phát triển, thử nghiệm và production. Việc dùng cùng một app registration với nhiều callback không kiểm soát làm tăng phạm vi tác động khi một môi trường bị cấu hình sai.

## 7. Từ danh tính upstream đến tài khoản Keycloak

### 7.1. Lần đăng nhập đầu tiên cần một quyết định tài khoản

Sau khi kiểm tra kết quả upstream, Keycloak vẫn phải xác định tài khoản local tương ứng. Có thể đã có liên kết từ trước, chưa có tài khoản hoặc có tài khoản trùng một thuộc tính như email.

Đây là trách nhiệm của thiết kế first broker login và account linking. Không nên tự động gộp tài khoản chỉ vì trùng email trong môi trường mà nguồn email hoặc đăng ký người dùng chưa được kiểm soát.

Tắt tự đăng ký tại realm cũng không nên được coi là đã vô hiệu mọi khả năng tạo người dùng qua broker. Cần kiểm tra riêng chính sách tạo tài khoản từ IdP và flow được gắn cho provider. [First login flow của Keycloak](https://www.keycloak.org/docs/latest/server_admin/#_first_login_flow).

Một mô hình nhận diện khái niệm là:

```text
realm + provider đã cấu hình + định danh ngoài ổn định
    → liên kết được kiểm soát
    → user ID nội bộ của Keycloak
```

Ứng dụng có thể tiếp tục dùng danh tính do Keycloak phát hành mà không phải tự gộp người dùng từ từng social provider.

### 7.2. Tin email khác với tin quyền truy cập

Cấu hình **Trust Email** cần dựa trên ngữ nghĩa và mức tin cậy của dữ liệu upstream. Cần kiểm tra cả tín hiệu xác minh mà provider thực sự trả về và chính sách đồng bộ. Không coi một chuỗi giống địa chỉ email là bằng chứng quyền sở hữu hộp thư.

Ngay cả khi email đã được xác minh, điều đó cũng không tự chứng minh người dùng còn là nhân viên, thuộc tenant hợp lệ hoặc được phép quản trị ứng dụng. Những điều kiện đó cần nguồn và quy tắc riêng.

### 7.3. Quyết định nguồn nào làm chủ từng thuộc tính

Ví dụ một bảng hợp đồng dữ liệu:

| Dữ liệu | Nguồn có thẩm quyền | Quy tắc cập nhật |
|---|---|---|
| Định danh ngoài | Provider đã tin cậy | Giữ ổn định để liên kết |
| Tên hiển thị | Có thể là upstream hoặc người dùng | Xác định có ghi đè ở lần đăng nhập sau không |
| Email công việc | Nguồn nhân sự/IdP doanh nghiệp theo chính sách | Kiểm tra thay đổi và trạng thái xác minh |
| Tenant được phép | Hệ thống quản trị tenant | Không suy ra từ domain email tùy ý |
| Quyền quản trị ứng dụng | Quy trình phân quyền được phê duyệt | Không nhập mọi group upstream thành role đặc quyền |

Đồng bộ hồ sơ tại đăng nhập không phải quy trình đầy đủ để cấp và thu hồi quyền theo vòng đời nhân sự. Nếu người dùng không đăng nhập lại, một thay đổi ở upstream có thể chưa được phản ánh theo cơ chế đồng bộ đang dùng.

## 8. Điều hướng provider không phải kiểm soát truy cập

Ứng dụng có thể gợi ý provider bằng cơ chế như `kc_idp_hint`, hoặc realm có thể được cấu hình chuyển thẳng đến IdP mặc định. Điều này giúp trải nghiệm đăng nhập, nhưng tham số điều hướng không phải bằng chứng người dùng thuộc tổ chức nào.

Tương tự, ẩn provider trên trang đăng nhập chỉ thay đổi khả năng nhìn thấy nút. Nếu yêu cầu là “ứng dụng quản trị chỉ chấp nhận danh tính doanh nghiệp”, cần có chính sách được thực thi tại các điểm phù hợp, thay vì chỉ giấu nút social login.

Ở môi trường nhiều tenant, một domain email có thể hỗ trợ tìm đúng hành trình nhưng không nên tự quyết định quyền thành viên. Ngữ cảnh tenant phải được xác nhận và gắn với danh tính bằng quy trình đáng tin cậy.

Tránh chọn provider bằng cách phản chiếu một giá trị tùy ý từ URL vào cấu hình tin cậy. Ứng dụng có thể dùng danh sách alias được phép, còn điều kiện truy cập cuối cùng phải được kiểm tra bằng chính sách và kết quả xác thực hợp lệ.

## 9. MFA, phiên, logout và token upstream

### 9.1. Xác thực ở upstream có đáp ứng chính sách không?

Một lượt đăng nhập qua IdP không tự chứng minh đã dùng MFA. Muốn dựa vào mức xác thực của upstream, cần có hợp đồng về ngữ nghĩa, cách truyền và kiểm tra bằng chứng đó. Một tên claim giống nhau giữa hai provider không bảo đảm cùng ý nghĩa.

Nếu cần bước bổ sung tại Keycloak sau khi broker đăng nhập, hãy thiết kế flow sau đăng nhập phù hợp. Không mặc định các bước đặt sau redirect trong browser flow sẽ luôn chạy theo cách dự đoán cho mọi hành trình broker. Kiểm thử đường đi hiệu lực của provider và phiên bản đang dùng.

### 9.2. Các lớp phiên độc lập

Có thể cùng tồn tại phiên ở ứng dụng, Keycloak và IdP. Đăng xuất một lớp không bảo đảm mọi lớp khác đã kết thúc. Sự phối hợp còn phụ thuộc giao thức, endpoint logout, khả năng của provider và cấu hình client.

Cần kiểm thử:

- Đăng xuất từ ứng dụng rồi đăng nhập lại.
- Đăng xuất từ Keycloak khi upstream vẫn có SSO.
- Tài khoản upstream bị vô hiệu nhưng phiên Keycloak còn tồn tại.
- Yêu cầu xác thực lại cho chức năng nhạy cảm.
- Chuyển tài khoản tại upstream trong khi đang có phiên ứng dụng.

### 9.3. Chỉ lưu token upstream khi có nhu cầu rõ ràng

Đăng nhập và gọi API của provider là hai nhu cầu khác nhau. Một ứng dụng có thể chỉ cần token do Keycloak phát hành để vào dịch vụ nội bộ; nó không cần đọc access token của upstream.

Nếu sản phẩm phải gọi API ngoài thay mặt người dùng, cần thiết kế riêng scope, lưu trữ, thời hạn, refresh, thu hồi và bên được phép lấy token upstream. Không bật khả năng lưu/đọc token cho nhiều client chỉ vì tích hợp đăng nhập cần hoạt động.

Token upstream bị thu hồi không nhất thiết làm mọi phiên local biến mất ngay. Ngược lại, đăng xuất ứng dụng cũng không tự bảo đảm token ngoài đã bị thu hồi. Các hành vi này phải nằm trong hợp đồng và bài kiểm thử vận hành.

## 10. Ví dụ lựa chọn cho một nền tảng học tập

Giả sử nền tảng có ba nhóm người dùng:

| Nhóm | Nguồn đăng nhập | Chính sách cần thiết |
|---|---|---|
| Nhân viên công ty A | IdP OIDC của doanh nghiệp | Đúng issuer/tenant, định danh ổn định, quyền theo nguồn quản trị |
| Nhân viên đối tác B | IdP SAML hiện có | Metadata và khóa đã duyệt, NameID ổn định, ánh xạ thuộc tính rõ ràng |
| Người học cá nhân | Social provider phù hợp | Scope tối thiểu, xử lý email thiếu, linking và khôi phục an toàn |

Ứng dụng học tập có thể dùng OIDC với Keycloak cho cả ba nhóm. Đội ứng dụng không cần tích hợp riêng từng upstream, nhưng vẫn phải kiểm tra token do Keycloak phát hành và thực thi quyền truy cập.

Một cấu hình không đạt yêu cầu là cho rằng mọi người đăng nhập thành công đều trở thành thành viên công ty A. Một cấu hình khác dễ sai là nhập group tên `admin` từ mọi upstream thành role quản trị realm.

Thiết kế tốt cần nêu rõ: ai được tạo tài khoản, ai được liên kết, provider nào được tin cho dữ liệu nào, nguồn nào cấp quyền và điều kiện nào cho phép truy cập từng tenant. Sự thống nhất giao thức ở phía ứng dụng giúp giảm số tích hợp, không thay cho các quyết định đó.

## 11. Kiểm tra trước khi đưa provider vào sử dụng

| Kịch bản | Kết quả cần quan sát |
|---|---|
| Người dùng mới hợp lệ | Tạo hoặc liên kết theo đúng chính sách |
| Người dùng đã liên kết | Quay về đúng user ID nội bộ |
| Hai provider trả cùng email | Không gộp sai tài khoản |
| Email thiếu hoặc chưa xác minh | Có hành vi rõ ràng và giữ điều kiện bảo mật |
| Email hoặc tên thay đổi | Không tạo tài khoản mới ngoài ý muốn chỉ vì thuộc tính hiển thị đổi |
| Người dùng từ chối consent | Kết thúc an toàn, không tạo phiên nhầm |
| Token/assertion sai issuer hoặc hết hạn | Bị từ chối |
| Khóa/chứng thư upstream thay đổi | Có kế hoạch chuyển tiếp và xác minh đúng |
| Provider hoặc endpoint khóa không truy cập được | Lỗi có kiểm soát, có dấu vết vận hành |
| Callback không khớp | Phát hiện đúng cấu hình sai và không nới lỏng tùy ý |
| Đổi realm hoặc tenant | Không dùng nhầm cấu hình, mapping hoặc liên kết |
| Đăng xuất và đăng nhập lại | Hành vi của từng lớp phiên được hiểu rõ |
| Tài khoản upstream bị thu hồi | Thời điểm mất quyền phù hợp với thiết kế vòng đời |
| Provider bị ẩn hoặc người dùng sửa hint | Chính sách truy cập vẫn được thực thi |

Không ghi authorization code, token, assertion đầy đủ hay secret vào log thông thường. Khi điều tra, dùng mã giao dịch và metadata cần thiết, giới hạn truy cập vào dữ liệu nhạy cảm.

Bài thực hành là chọn một upstream OIDC, một upstream SAML và một social provider cho hệ thống giả định. Với mỗi lựa chọn, lập hồ sơ về giao thức, callback, định danh ổn định, nguồn khóa, dữ liệu cần lấy, chính sách liên kết và cách thu hồi quyền. Hồ sơ chỉ hoàn chỉnh khi giải thích được cả đăng nhập thành công lẫn các trường hợp người dùng đổi email, provider lỗi và tài khoản ngoài không còn hợp lệ.