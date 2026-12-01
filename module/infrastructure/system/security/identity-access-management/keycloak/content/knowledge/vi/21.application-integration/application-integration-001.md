# Chọn thư viện OIDC hoặc SAML phù hợp nền tảng

## Mục tiêu và bối cảnh

Keycloak cung cấp nền tảng danh tính tập trung, nhưng ứng dụng vẫn cần thành phần thực hiện giao thức đăng nhập và quản lý trạng thái phía ứng dụng. Chọn đúng thư viện giúp tránh tự xử lý callback, token, chữ ký XML hoặc vòng đời phiên theo những cách dễ sai.

Một ứng dụng chạy trên trình duyệt, một website có backend, một API chỉ nhận bearer token và một cổng doanh nghiệp dùng SAML không có cùng nhu cầu. Vì vậy, câu hỏi đầu tiên không phải “thư viện nào phổ biến nhất”, mà là “ứng dụng đóng vai trò gì, chạy ở đâu và cần giao thức nào?”.

Sau bài này, người học có thể:

- Chọn giữa OIDC và SAML theo yêu cầu tích hợp thực tế.
- Phân biệt thư viện đăng nhập, middleware phiên và thư viện xác thực token của API.
- Lập danh sách ứng viên theo nền tảng ngoài hệ sinh thái Java/Spring.
- Đánh giá khả năng bảo mật, tương thích runtime, hỗ trợ vận hành và vòng đời thư viện.
- Xây một thử nghiệm nhỏ để chứng minh tích hợp với Keycloak trước khi triển khai rộng.

## 1. Xác định vai trò ứng dụng trước khi chọn package

Hãy ghi rõ loại ứng dụng và nơi xử lý giao thức:

| Kiểu ứng dụng | Nơi xử lý đăng nhập | Nhu cầu chính |
|---|---|---|
| SPA chạy trực tiếp trên trình duyệt | Trình duyệt hoặc backend đi kèm, tùy kiến trúc | Chuyển hướng, Authorization Code với PKCE, vòng đời đăng nhập |
| Website dựng trang phía server | Backend | OIDC client hoặc SAML SP, cookie phiên và bảo vệ callback |
| Backend for frontend – BFF | Backend chuyên phục vụ frontend | Giữ token phía server, tạo phiên trình duyệt và gọi API |
| API chỉ phục vụ dữ liệu | Resource server | Xác thực access token và phân quyền trên tài nguyên |
| Ứng dụng native/desktop | Ứng dụng phối hợp trình duyệt hệ thống | Public client, PKCE và redirect phù hợp nền tảng |
| Dịch vụ chạy nền | Backend không tương tác | Xác thực client và lấy token máy với máy khi được cấp quyền |

Một API chỉ nhận bearer token không cần tự mở màn hình đăng nhập ở mỗi request. Ngược lại, một thư viện chỉ kiểm tra chữ ký JWT chưa tạo thành một OIDC client hoàn chỉnh cho website.

Cũng cần ghi các ràng buộc triển khai:

```text
Runtime và phiên bản đang dùng
Có backend bảo mật credential hay không
Framework web và cách lưu session
Số node, load balancer và reverse proxy
Yêu cầu tenant/realm
Các luồng đăng nhập và logout cần hỗ trợ
```

Client secret chỉ phù hợp với thành phần có thể giữ secret. Không đưa secret vào bundle JavaScript, mã nguồn frontend phân phối cho người dùng hoặc file cấu hình công khai.

## 2. Chọn giao thức theo hợp đồng tích hợp

### 2.1. Khi OIDC thường là hướng bắt đầu thuận lợi

OIDC phù hợp khi ứng dụng cần đăng nhập dựa trên OAuth 2.0 và tiếp tục gọi API bằng access token. Hệ sinh thái web, mobile và backend hiện đại thường có sẵn thư viện cho Authorization Code, PKCE, discovery và xác thực ID token.

Trong mô hình OIDC, ứng dụng đăng nhập là Relying Party hoặc client; Keycloak đóng vai OpenID Provider. API nhận access token là resource server. Một chương trình có thể thực hiện nhiều vai trò, nhưng thư viện và cấu hình cho từng vai trò vẫn cần được xác định riêng.

Không nhầm OAuth 2.0 client credentials với đăng nhập người dùng. Dịch vụ lấy token bằng credential của chính nó không tự có danh tính của một người dùng cuối.

### 2.2. Khi SAML là yêu cầu phù hợp

SAML thường được chọn khi ứng dụng hoặc đối tác đã có hợp đồng SAML SSO, sử dụng metadata, entity ID, Assertion Consumer Service và các yêu cầu về assertion, chữ ký hoặc chứng thư.

Ứng dụng thường đóng vai Service Provider – SP; Keycloak đóng vai Identity Provider – IdP trong liên kết đó. Nếu Keycloak tiếp tục liên kết với IdP khác, vai trò trên từng liên kết phải được xem riêng.

SAML Web Browser SSO cung cấp kết quả xác thực để ứng dụng tạo phiên. Không mặc định lấy một SAML assertion nhận ở callback rồi dùng nó như bearer access token cho mọi REST API. Nếu ứng dụng còn cần truy cập API, phải thiết kế cơ chế cho phần đó một cách rõ ràng.

### 2.3. Quyết định ngắn gọn

| Điều kiện | Hướng xem xét |
|---|---|
| Ứng dụng mới, chủ động chọn giao thức và cần gọi API | OIDC là ứng viên đầu tiên để đánh giá |
| Đối tác yêu cầu SAML metadata và ACS | Chọn thư viện SAML SP phù hợp |
| Ứng dụng cũ đã có module SAML được duy trì | Đánh giá module hiện có và khả năng kết nối Keycloak trước khi thay thế |
| Frontend mới nhưng tổ chức có một hệ thống SAML cũ | Cân nhắc broker hoặc backend; không buộc SPA tự xử lý XML assertion |
| Chỉ cần xác thực access token ở API | Chọn thành phần resource server; không chọn chỉ theo khả năng login |

Quyết định cuối cùng phải dựa trên yêu cầu đối tác, năng lực đội vận hành và tính năng đã được xác minh, thay vì coi một giao thức là đáp án chung cho mọi hệ thống.

## 3. Phân biệt các lớp thư viện

Một package có chữ “JWT”, “OAuth” hay “SSO” trong tên chưa chứng minh nó đáp ứng toàn bộ nhu cầu.

| Loại thành phần | Thường cung cấp | Phần cần làm rõ thêm |
|---|---|---|
| JOSE/JWT library | Xử lý JWS/JWE/JWK/JWT | Không tự tạo đủ quy trình OIDC login, session hoặc logout |
| OAuth/OIDC client | Discovery, authorization request, token exchange theo luồng, validation liên quan | Cách tích hợp session, cookie, callback và framework |
| Middleware đăng nhập | Tích hợp challenge/callback, session và cơ chế xác thực của framework | Tính năng giao thức thực tế và các mặc định bảo mật |
| SAML toolkit/SP | Metadata, AuthnRequest, xử lý Response/Assertion | Chữ ký, replay cache, session, binding và logout cần cấu hình |
| Resource server middleware | Xác thực access token nhận ở API | Phân quyền nghiệp vụ, tenant và tài nguyên cụ thể |
| Wrapper của framework | Gắn thư viện nền vào vòng đời framework | Vòng đời của cả wrapper lẫn thư viện nền |

Thư viện nền tốt nhưng wrapper bị bỏ bảo trì vẫn có thể là lựa chọn khó vận hành. Ngược lại, một wrapper rất ít mã nhưng buộc tắt validation để tương thích cũng không đạt yêu cầu.

Ưu tiên thành phần có phạm vi trách nhiệm rõ ràng. Không tự viết một “OIDC client tối giản” bằng vài lệnh HTTP và decode token nếu thư viện phù hợp đã hỗ trợ các kiểm tra giao thức cần thiết.

## 4. Một số ứng viên theo nền tảng

Bảng dưới là điểm bắt đầu để lập danh sách khảo sát, không phải danh sách bảo đảm mọi phiên bản đều phù hợp. Trước khi dùng, kiểm tra release, security policy, runtime và tài liệu đúng nhánh phiên bản.

| Nền tảng/vai trò | Ứng viên để khảo sát | Điểm cần đối chiếu |
|---|---|---|
| Browser SPA tích hợp Keycloak | `keycloak-js` | Public client, PKCE, vòng đời token và hạn chế cookie của trình duyệt |
| JavaScript/TypeScript phía server | `openid-client` | Runtime, module system, API của major version và cách tích hợp session |
| Python web dùng OIDC | Authlib | Integration của framework, callback và session phía server |
| ASP.NET Core web dùng OIDC | `Microsoft.AspNetCore.Authentication.OpenIdConnect` | Phiên bản framework, cookie session, claim mapping và cấu hình provider |
| Node.js dùng SAML SP | `@node-saml/node-saml` | Binding, validation, request correlation, replay và cache nhiều node |
| Python dùng SAML | PySAML2 | Vai trò SP, dependency XML/mật mã, metadata và integration của framework |
| PHP dùng SAML SP | SimpleSAMLphp | Triển khai SP, metadata, session và API tích hợp ứng dụng |

Nguồn chính thức cho từng nhóm:

- [Keycloak JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter) mô tả adapter trình duyệt, Authorization Code, PKCE và các giới hạn liên quan cookie bên thứ ba.
- [openid-client](https://github.com/panva/openid-client) cung cấp API OAuth/OIDC cho các JavaScript runtime được hỗ trợ; cần kiểm tra yêu cầu ESM, Web Crypto và Fetch của phiên bản chọn dùng.
- [Authlib Web Clients](https://docs.authlib.org/en/stable/oauth2/client/web/index.html) cung cấp các integration như Flask, Django và Starlette.
- [Microsoft OIDC Web authentication](https://learn.microsoft.com/en-us/aspnet/core/security/authentication/configure-oidc-web-authentication) mô tả handler OIDC cùng cookie cho ứng dụng web ASP.NET Core.
- [Node-SAML](https://github.com/node-saml/node-saml) mô tả bộ xử lý SAML không phụ thuộc framework và các tùy chọn validation.
- [PySAML2](https://github.com/IdentityPython/pysaml2) là triển khai SAML 2 cho Python; [SimpleSAMLphp SP QuickStart](https://simplesamlphp.org/docs/stable/simplesamlphp-sp.html) mô tả triển khai PHP ở vai trò Service Provider.

Một framework có thể có plugin dùng các thư viện này bên dưới. Khi đánh giá plugin, lần theo dependency thực tế và phiên bản đang bị khóa; không chỉ đọc trang giới thiệu của plugin.

Không bắt buộc mọi ứng dụng phải dùng adapter mang tên Keycloak. Thư viện triển khai giao thức chuẩn có thể tích hợp với Keycloak, miễn là hỗ trợ đúng tính năng và được cấu hình, kiểm chứng đầy đủ.

## 5. Tiêu chí bắt buộc cho ứng viên OIDC

### 5.1. Luồng đăng nhập và kiểm tra callback

Với đăng nhập tương tác, một hồ sơ lựa chọn thông thường nên yêu cầu:

- Authorization Code và PKCE với phương pháp `S256`.
- Cơ chế liên kết callback với yêu cầu ban đầu, gồm state và nonce theo luồng/cấu hình được sử dụng.
- Kiểm tra issuer, chữ ký, audience, thời hạn và các điều kiện ID token theo đặc tả.
- Discovery từ issuer đã được cấu hình tin cậy.
- Xử lý JWKS cache và xoay khóa mà không tắt kiểm tra chữ ký.
- Callback URI được đăng ký chính xác và quy trình lỗi rõ ràng.

Thực hành bảo mật OAuth hiện hành ưu tiên bảo vệ code flow và không dùng password grant để ứng dụng trực tiếp thu mật khẩu người dùng. Xem [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html).

Không đánh giá thư viện chỉ bằng ca “đăng nhập đúng mật khẩu thành công”. Cần chứng minh callback sai tương quan, token sai issuer hoặc code không hợp lệ bị từ chối.

### 5.2. Phiên ứng dụng và token có vòng đời riêng

Thư viện OIDC có thể xử lý giao thức nhưng ứng dụng vẫn cần quyết định:

- Cookie nào đại diện phiên cục bộ, với thuộc tính bảo vệ phù hợp?
- Token được giữ ở backend hay trong runtime trình duyệt?
- Ai chịu trách nhiệm refresh và xử lý refresh thất bại?
- Logout cục bộ khác logout tại Keycloak như thế nào?
- Có cần RP-Initiated Logout hoặc back-channel logout không, và thư viện có hỗ trợ đúng không?

Không lưu token vào nơi bền vững chỉ để làm demo thuận tiện mà chưa đánh giá rủi ro XSS và vòng đời dữ liệu. Với BFF, việc giữ token ở server làm thay đổi loại rủi ro; cookie và CSRF vẫn cần thiết kế đúng.

Một thư viện có tính năng silent SSO không bảo đảm tính năng đó hoạt động trên mọi trình duyệt. Cần thử trên các trình duyệt thực tế với chính sách cookie và tracking protection tương ứng.

### 5.3. Phân biệt ID token và access token

ID token giúp client xử lý kết quả xác thực. Access token phục vụ quyền truy cập API theo audience và hợp đồng của resource server. Chọn thư viện có khả năng làm rõ hai vai trò, không chỉ trả một object “user” rồi bỏ qua phần bảo vệ API.

Frontend hiển thị role không thay thế kiểm tra quyền tại API. Đăng nhập thành công cũng không tự cấp quyền trên mọi tenant hay dữ liệu.

## 6. Tiêu chí bắt buộc cho ứng viên SAML

SAML cần nhiều hơn một parser XML. Hồ sơ lựa chọn nên chỉ rõ:

| Nhóm yêu cầu | Câu hỏi cần trả lời |
|---|---|
| Tin cậy IdP | Metadata và khóa ký đến từ nguồn nào? Thay chứng thư ra sao? |
| Chữ ký | Thư viện xác minh đúng phần tử được dùng làm dữ liệu danh tính không? |
| Phạm vi người nhận | Có kiểm tra issuer, audience, recipient/destination theo profile sử dụng không? |
| Thời gian | Có kiểm tra khoảng hiệu lực và độ lệch đồng hồ có giới hạn không? |
| Tương quan yêu cầu | SP-initiated login có gắn response với AuthnRequest đã tạo không? |
| Chống phát lại | Assertion hoặc request ID đã dùng có được theo dõi không? Cache có dùng chung khi nhiều node không? |
| XML | Cơ chế parser và signature validation chống các lớp lỗi XML liên quan thế nào? |
| Session/logout | Có đáp ứng binding và kiểu SLO cần dùng không? |

Các kiểm tra thông điệp, chữ ký và xử lý giao thức được trình bày trong [OWASP SAML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SAML_Security_Cheat_Sheet.html).

Không lấy giá trị NameID hoặc Attribute từ một XML tùy ý trước khi thư viện đã xác minh thông điệp theo profile. Việc tìm thấy một chữ ký hợp lệ ở đâu đó trong tài liệu không đủ để bảo đảm phần tử được ứng dụng đọc là phần tử được bảo vệ.

### 6.1. SP-initiated và IdP-initiated là hai yêu cầu khác nhau

Với SP-initiated SSO, ứng dụng tạo AuthnRequest và có thể yêu cầu response trả lời đúng request đó. Với IdP-initiated SSO, không có cùng chuỗi tương quan từ request của SP; cần chủ ý hỗ trợ và đánh giá các kiểm soát tương ứng.

Đừng tắt kiểm tra `InResponseTo` chỉ để một response không được yêu cầu bắt đầu chạy. Hãy xác định mô hình đăng nhập, chống replay và cache phù hợp. Node-SAML là ví dụ thư viện có các tùy chọn cho những quyết định này; mặc định và API phải được đọc theo phiên bản thực tế.

### 6.2. Chứng thư SAML khác chứng thư HTTPS

Chứng thư dùng để tin cậy chữ ký SAML và chứng thư TLS của website có vai trò khác nhau. Quy trình thay một loại không tự cập nhật loại còn lại.

Ứng viên thư viện phải cho phép vận hành xoay khóa/chứng thư theo cách tổ chức dự kiến, bao gồm giai đoạn chuyển tiếp nếu cần. Không hardcode một chứng thư vào mã nguồn rồi coi đó là cấu hình sẽ tồn tại mãi.

## 7. Đánh giá tính tương thích và vòng đời bảo trì

Một package phù hợp về giao thức vẫn có thể không phù hợp với môi trường vận hành.

Những điểm cần kiểm tra:

- Phiên bản runtime tối thiểu và các nhánh runtime được dự án hỗ trợ.
- ESM/CommonJS với JavaScript, sync/async và integration framework với Python, hoặc phiên bản framework .NET.
- Phụ thuộc XML/mật mã, image container và nền tảng hệ điều hành nếu chọn SAML toolkit.
- Cách lưu session, state, nonce, request ID và replay cache trong môi trường nhiều node.
- Tài liệu migration giữa major version và cách cập nhật cấu hình.
- Security policy, advisory, lịch phát hành bản sửa và khả năng nâng cấp dependency bắc cầu.
- Giấy phép và điều kiện sử dụng theo yêu cầu tổ chức.

Không lấy số sao repository làm tiêu chí thay thế cho bảo trì. Cũng không coi “chạy được với Keycloak bản cũ” là bằng chứng tương thích bản đang triển khai.

Chứng nhận giao thức, nếu có cho đúng sản phẩm và profile, là một bằng chứng hữu ích về khả năng tương tác. Nó không thay thế kiểm tra cấu hình ứng dụng, dependency thực tế hoặc advisory bảo mật hiện hành.

Một cặp thư viện có tên gần giống nhau có thể thuộc hai nhánh phát triển khác nhau. Ghi lại tên package chính xác, repository chính thức, major version và ngày đánh giá để tránh cài nhầm hoặc áp dụng tài liệu sai phiên bản.

## 8. Thử tích hợp với cấu hình Keycloak tối thiểu

### 8.1. Với OIDC

Bắt đầu từ issuer tin cậy của realm. Keycloak công bố discovery tại:

```text
https://id.example.test/realms/workforce/.well-known/openid-configuration
```

Discovery cung cấp thông tin endpoint và khả năng giao thức; xem [hướng dẫn OIDC endpoints của Keycloak](https://www.keycloak.org/securing-apps/oidc-layers).

Chuẩn bị các giá trị theo hợp đồng ứng dụng:

```text
Issuer: https://id.example.test/realms/workforce
Client ID: portal-web hoặc portal-spa theo kiến trúc
Redirect URI: URL callback cụ thể của ứng dụng
Client authentication: theo khả năng bảo mật credential
Flow: Authorization Code
PKCE: S256
Scope đăng nhập: openid và các scope thật sự cần
```

Không nhập issuer hoặc URL discovery tùy ý từ request để tự tạo client động. Với đa tenant/realm, cần một danh mục issuer được phép và cơ chế chọn cấu hình đáng tin cậy.

Ví dụ rất nhỏ với ứng viên trình duyệt `keycloak-js`:

```javascript
import Keycloak from 'keycloak-js';

const identityClient = new Keycloak({
  url: 'https://id.example.test',
  realm: 'workforce',
  clientId: 'portal-spa'
});

await identityClient.init({
  onLoad: 'login-required',
  pkceMethod: 'S256'
});
```

Đoạn mã chỉ minh họa hình dạng tích hợp browser adapter. Cần cấu hình public client, redirect URI và web origin phù hợp trong Keycloak; API downstream vẫn phải xác thực access token và kiểm tra quyền. Nếu chọn BFF, phần OIDC client sẽ đặt ở backend theo thư viện tương ứng.

### 8.2. Với SAML

Chuẩn bị:

```text
SP entity ID ổn định
ACS URL của ứng dụng
IdP entity ID và metadata tin cậy từ Keycloak
Binding dùng cho yêu cầu và response
Yêu cầu ký/mã hóa theo hợp đồng
NameID và attribute mapping
Logout endpoint và binding nếu cần
```

Trao đổi metadata theo cách đã kiểm chứng, đối chiếu URL công khai qua reverse proxy và bảo đảm ACS route được thư viện xử lý đúng. Không viết một endpoint chỉ decode BASE64 rồi coi các attribute tìm thấy là người dùng đã xác thực.

## 9. Dùng một PoC nhỏ để ra quyết định có bằng chứng

PoC nên có cả ca thành công lẫn ca bị từ chối. Bảng sau là tiêu chí kiểm chứng đề xuất; bài học chưa chạy các thư viện trên một hệ thống cụ thể.

| Kịch bản | Bằng chứng cần thu được |
|---|---|
| Đăng nhập bình thường | Danh tính, issuer và phiên ứng dụng được thiết lập đúng |
| Callback sai state hoặc request correlation | Không tạo phiên đăng nhập |
| Token/assertion sai issuer hoặc audience | Bị từ chối |
| Token/assertion hết hạn | Bị từ chối theo giới hạn clock skew đã định nghĩa |
| Response hoặc code được dùng lại | Hành vi chống replay đúng profile và cấu hình |
| Keycloak xoay khóa/chứng thư | Có thể tiếp tục xác minh theo kế hoạch chuyển tiếp |
| Callback tới node khác | Không mất state hoặc bỏ qua kiểm tra tương quan |
| Người dùng thiếu quyền | Đăng nhập có thể thành công nhưng API vẫn từ chối thao tác trái phép |
| Logout | Phiên cục bộ và phiên Keycloak có hành vi đúng yêu cầu |
| Trình duyệt chặn cookie bên thứ ba | Có hành vi fallback hoặc giới hạn được chấp nhận |
| Keycloak tạm không sẵn sàng | Lỗi được xử lý rõ ràng, không mở quyền ngoài thiết kế |

Ngoài kết quả kỹ thuật, ghi số lượng cấu hình đặc thù, phần mã tự viết và thao tác vận hành cần thiết. Một thư viện tiết kiệm vài dòng callback nhưng khiến thay chứng thư hoặc nâng runtime khó khăn có thể tạo chi phí lớn hơn về sau.

## 10. Ghi lại quyết định chọn thư viện

Một bản quyết định ngắn có thể dùng cấu trúc:

```text
Ứng dụng và runtime:
Vai trò: browser client / server client / resource server / SAML SP
Giao thức và luồng:
Thư viện, package, major version:
Tài liệu chính thức được đối chiếu:
Các yêu cầu bảo mật bắt buộc:
Kết quả PoC và các giới hạn còn lại:
Cách quản lý session, secret, khóa và cache:
Người chịu trách nhiệm nâng cấp và theo dõi advisory:
```

Ví dụ kết luận hợp lý là chọn middleware OIDC của framework cho website có backend vì nó đáp ứng code flow, PKCE, cookie session và các yêu cầu callback đã được kiểm chứng. Với một ứng dụng PHP bắt buộc SAML, một SP toolkit có quy trình metadata và xoay chứng thư rõ ràng có thể phù hợp hơn.

Lựa chọn tốt là lựa chọn khớp vai trò của ứng dụng, hỗ trợ đúng giao thức và có thể vận hành lâu dài bằng các kiểm tra đã chứng minh. Keycloak giữ vai trò nền tảng danh tính; thư viện giúp ứng dụng tham gia giao thức đúng cách, còn ứng dụng chịu trách nhiệm quản lý phiên và bảo vệ dữ liệu theo quyền thực tế.