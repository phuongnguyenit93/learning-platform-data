# Cấu hình metadata, endpoint, bí mật và khóa tin cậy

## Mục tiêu và bối cảnh

Trong **Identity brokering**, Keycloak nhận kết quả xác thực từ một nhà cung cấp danh tính bên ngoài rồi cấp danh tính cho các ứng dụng của mình. Để quá trình này an toàn, Keycloak phải biết đang giao tiếp với ai, gửi yêu cầu tới đâu, dùng thông tin gì để xác thực bản thân và dùng khóa nào để kiểm tra phản hồi.

Bốn nhóm cấu hình thường bị nhầm là metadata, endpoint, client credential và khóa tin cậy. Một kết nối HTTPS thành công không chứng minh token có đúng issuer. Một chữ ký hợp lệ không có ý nghĩa nếu khóa xác minh được lấy từ nguồn do kẻ tấn công lựa chọn. Một metadata có đầy đủ endpoint cũng không thay thế việc đăng ký đúng callback.

Bài học trình bày cấu hình OIDC và SAML trong Keycloak theo nguyên tắc độc lập ngôn ngữ, phù hợp môi trường một realm hoặc nhiều tenant, từ thử nghiệm đến vận hành cụm có tính sẵn sàng cao.

Sau bài học, người học có thể:

- Phân biệt vai trò của Keycloak ở phía IdP bên ngoài và phía ứng dụng nội bộ.
- Đọc metadata để xác định issuer/entity ID, endpoint và khóa ký.
- Đăng ký đúng callback, bảo vệ credential và thiết lập nguồn khóa đáng tin cậy.
- Kiểm thử chữ ký, audience, tương quan giao dịch và các trường hợp cấu hình sai.
- Chuẩn bị luân chuyển secret, chứng thư và khóa ký mà không mất kiểm soát tin cậy.

## 1. Hai phía tin cậy của Keycloak

```mermaid
flowchart LR
    A[Ứng dụng] -->|Đăng nhập qua OIDC/SAML| K[Keycloak realm]
    K -->|Broker: OIDC client hoặc SAML SP| I[IdP bên ngoài]
    I -->|Kết quả xác thực đã được kiểm tra| K
    K -->|Token/assertion của Keycloak| A
```

Ở phía ứng dụng, Keycloak là nhà cung cấp danh tính. Ở phía nhà cung cấp bên ngoài, Keycloak là OIDC client hoặc SAML service provider. Cấu hình của hai phía có liên quan nhưng không đồng nhất.

| Thành phần | Phía IdP bên ngoài | Phía ứng dụng |
|---|---|---|
| Issuer OIDC | Issuer của IdP bên ngoài | Issuer của realm Keycloak |
| OIDC client ID | Định danh đăng ký của Keycloak tại IdP ngoài | Định danh ứng dụng tại Keycloak |
| Callback | Endpoint broker của Keycloak | Endpoint callback của ứng dụng |
| Khóa xác minh | Khóa ký của IdP bên ngoài | Khóa ký của Keycloak |
| SAML entity ID | Entity ID của IdP và của SP broker | Entity ID theo quan hệ Keycloak–ứng dụng |
| Secret/private key | Credential Keycloak dùng với IdP ngoài | Credential của ứng dụng khi cần |

Không đưa client secret của ứng dụng nội bộ vào cấu hình broker chỉ vì cả hai đều dùng OIDC. Không dùng JWKS của Keycloak để kiểm tra ID token do một IdP khác phát hành.

## 2. Bốn nhóm cấu hình và trách nhiệm bảo vệ

| Nhóm | Ví dụ | Cần bảo vệ điều gì? |
|---|---|---|
| Metadata | OIDC discovery document, SAML metadata XML | Tính xác thực, tính toàn vẹn, đúng môi trường và đúng bên đối tác |
| Endpoint | Authorization, token, JWKS, SSO, SLO, ACS | Đích đến, HTTPS, binding/phương thức và khả năng kết nối |
| Bí mật/credential | Client secret, private key, chứng chỉ xác thực client | Tính bí mật, phạm vi sử dụng, quyền đọc và vòng đời |
| Khóa tin cậy | Khóa công khai JWKS, chứng thư ký SAML | Nguồn gốc, mục đích sử dụng, thuật toán và luân chuyển |

Khóa công khai không cần giấu như private key, nhưng phải bảo vệ khỏi bị thay thế. Một thay đổi trái phép vào khóa xác minh có thể khiến hệ thống chấp nhận danh tính giả.

TLS certificate của máy chủ, chứng thư ký SAML và khóa ký JWT có thể cùng dùng cấu trúc chứng thư/khóa, nhưng phục vụ các lớp khác nhau. Không đổi lẫn chúng chỉ vì đều nhìn giống một khối PEM.

## 3. Thiết lập nguồn tin cậy trước khi import metadata

Metadata giảm thao tác nhập tay nhưng không tự tạo ra niềm tin. Đầu tiên cần biết endpoint metadata hoặc file nhận được thực sự thuộc IdP mong muốn.

Quy trình nên gồm:

1. Nhận issuer, entity ID và URL metadata qua kênh quản trị đáng tin cậy của đối tác.
2. Xác nhận môi trường: production, staging hoặc tenant cụ thể.
3. Kiểm tra HTTPS, hostname và chuỗi chứng thư khi tải qua mạng.
4. Đối chiếu issuer/entity ID cùng các endpoint và khóa quan trọng với thông tin đã được xác nhận.
5. Nếu metadata được ký, xác minh bằng một trust anchor đã tin cậy từ trước theo cơ chế hỗ trợ.
6. Ghi nhận chủ sở hữu, thời điểm lấy và quy trình cập nhật.

Một file XML tự chứa chứng thư rồi tự ký bằng chính chứng thư đó chưa chứng minh nó thuộc đối tác. Phải có một cách ràng buộc chứng thư hoặc nguồn metadata với bên đã được tổ chức tin cậy.

Không nhận URL discovery tùy ý từ người dùng đăng nhập rồi để máy chủ tải mà không kiểm soát. Việc truy xuất URL phía máy chủ có thể tạo rủi ro SSRF, đặc biệt khi URL trỏ tới mạng nội bộ hoặc dịch vụ metadata của hạ tầng. Chỉ quản trị viên được phân quyền mới nên cấu hình IdP; áp dụng kiểm soát egress và kiểm tra đích theo kiến trúc triển khai.

## 4. Đọc metadata OIDC

Một IdP OIDC thường cung cấp discovery document ở URL được công bố cho issuer. Ví dụ dưới đây chỉ minh họa các trường thường gặp, không phải cấu hình Keycloak hoàn chỉnh:

```json
{
  "issuer": "https://idp.example.net/realms/workforce",
  "authorization_endpoint": "https://idp.example.net/realms/workforce/protocol/openid-connect/auth",
  "token_endpoint": "https://idp.example.net/realms/workforce/protocol/openid-connect/token",
  "userinfo_endpoint": "https://idp.example.net/realms/workforce/protocol/openid-connect/userinfo",
  "jwks_uri": "https://idp.example.net/realms/workforce/protocol/openid-connect/certs",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"],
  "id_token_signing_alg_values_supported": ["RS256"]
}
```

### Issuer là danh tính của bên phát hành

Giá trị `issuer` phải tương ứng với IdP/tenant được cấu hình và khớp với `iss` của token theo quy tắc giao thức. Không tắt kiểm tra issuer để chữa lỗi do dùng nhầm URL nội bộ, nhầm realm hoặc sai hostname công khai.

Hai issuer khác nhau có thể dùng cùng phần mềm và cùng kiểu endpoint nhưng vẫn là hai miền tin cậy khác nhau. Trong môi trường nhiều tenant, đúng host nhưng sai đường dẫn realm vẫn là sai đối tác.

### Các endpoint có vai trò khác nhau

| Endpoint | Bên thường truy cập | Dữ liệu/hoạt động chính |
|---|---|---|
| Authorization | Trình duyệt người dùng | Bắt đầu xác thực, chuyển hướng và tương quan giao dịch |
| Token | Keycloak qua back channel | Đổi authorization code lấy token và xác thực client theo phương thức đã đăng ký |
| JWKS | Keycloak | Lấy tập khóa công khai dùng xác minh chữ ký theo cấu hình |
| UserInfo | Keycloak khi luồng/cấu hình sử dụng | Lấy thông tin người dùng bằng token phù hợp |
| Logout | Trình duyệt hoặc back channel tùy giao thức | Tham gia quá trình đăng xuất theo khả năng hai bên |

Không coi mọi endpoint là các biến thể có thể tự đoán từ một URL gốc. Một số nhà cung cấp dùng host khác nhau cho các chức năng. Cần kiểm tra đó là thiết kế hợp lệ của đối tác, được bảo vệ bằng TLS và được phép trong chính sách mạng.

Discovery còn có thể mô tả phương thức xác thực token endpoint, thuật toán, PKCE và các khả năng khác. Việc metadata công bố hỗ trợ không đồng nghĩa cấu hình broker hiện tại đã sử dụng khả năng đó. Đối chiếu với tùy chọn thực tế của phiên bản Keycloak.

## 5. Đăng ký Keycloak như OIDC client tại IdP ngoài

Ở IdP ngoài, tạo một đăng ký client dành cho Keycloak broker. Thông tin thường gồm client ID, loại luồng, phương thức xác thực client và callback được phép.

### Callback phải lấy từ cấu hình thực tế

Keycloak thường hiển thị redirect URI cho identity provider trong Admin Console. Hãy dùng URI đó để đăng ký với IdP. Dạng đường dẫn thường gặp là:

```text
https://sso.example.org/realms/learning/broker/workforce/endpoint
```

Đây là ví dụ. Hostname, context path, realm và alias phụ thuộc triển khai; một hệ thống có thể dùng tiền tố đường dẫn khác. Không sao chép URL mẫu hoặc dùng URL callback của ứng dụng thay cho callback broker.

Callback cần:

- Dùng hostname công khai đúng của Keycloak và HTTPS trong production.
- Khớp chính xác quy tắc đăng ký redirect của IdP.
- Có alias ổn định; đổi alias có thể làm thay callback và ảnh hưởng liên kết hiện có.
- Không chứa email hoặc thông tin hồ sơ thêm vào để nhận diện người dùng.
- Tránh wildcard rộng nếu không có nhu cầu cụ thể và kiểm soát tương ứng.

Trong cụm nhiều node, thông thường dùng URL công khai của dịch vụ qua load balancer, không đăng ký callback theo địa chỉ từng pod. Cấu hình proxy, hostname và đường dẫn phải làm Keycloak sinh ra URI nhất quán.

### Chọn phương thức xác thực client

Các phương thức có thể gồm secret qua phương thức được đăng ký, hoặc xác thực bằng khóa riêng nếu cả hai bên và phiên bản hỗ trợ. Phải khớp cấu hình của IdP; không thử luân phiên tùy ý các phương thức rồi chọn cái không báo lỗi.

Client ID thường không phải bí mật. Client secret và private key là bí mật. Một secret xác thực client không tự thay thế khóa công khai dùng kiểm tra chữ ký của IdP. Nếu dùng thuật toán đối xứng trong một thiết kế cụ thể, cần đánh giá riêng việc chia sẻ khóa và giới hạn thuật toán; không để hệ thống tùy ý diễn giải cùng vật liệu khóa cho các mục đích khác nhau.

Với authorization code flow, kiểm tra `state`, `nonce`, PKCE nếu áp dụng, phương thức xác thực token endpoint và yêu cầu scope. Không dùng secret để thay thế các kiểm soát tương quan giao dịch.

## 6. Cấu hình OIDC identity provider trong Keycloak

Quy trình tổng quát:

1. Chọn đúng realm và tạo identity provider OIDC phù hợp.
2. Đặt alias ổn định, không chứa bí mật hoặc dữ liệu cá nhân.
3. Import discovery theo khả năng phiên bản, hoặc nhập các endpoint đã được xác nhận.
4. Cấu hình issuer, client ID và phương thức/credential tương ứng.
5. Bật kiểm tra chữ ký và cấu hình nguồn khóa/thuật toán theo cơ chế hỗ trợ.
6. Chọn scope tối thiểu phục vụ danh tính; kiểm tra cách lấy dữ liệu từ ID token và UserInfo.
7. Cấu hình mapper, first login flow và chính sách liên kết tài khoản một cách riêng biệt.
8. Thử đăng nhập với tài khoản thử trước khi mở cho toàn bộ người dùng.

Tên trường, tùy chọn mặc định và hành vi import có thể khác giữa phiên bản Keycloak. Không suy ra import discovery sẽ tự cập nhật mọi trường mãi mãi. Xác định trường nào đã được lưu thành cấu hình và trường nào được tải/cập nhật động khi vận hành.

### Những kiểm tra token cần được duy trì

Chính sách xác minh phải bao gồm các điều kiện phù hợp của luồng OIDC, chẳng hạn:

- Chữ ký hợp lệ bằng khóa của đúng IdP và thuật toán được chấp nhận.
- `iss` đúng bên phát hành được cấu hình.
- `aud` và khi áp dụng `azp` đúng quan hệ client.
- Thời hạn và các điều kiện thời gian hợp lệ.
- `nonce` hoặc ràng buộc giao dịch tương ứng được kiểm tra theo luồng.
- Dữ liệu người dùng từ các nguồn trong cùng giao dịch nhất quán theo yêu cầu giao thức.

Không dùng UserInfo hoặc claim email để bỏ qua việc kiểm tra token. Metadata đúng không tự khiến các phản hồi nhận qua trình duyệt trở nên đáng tin nếu những kiểm tra này bị vô hiệu hóa.

## 7. JWKS, `kid` và vòng đời khóa OIDC

JWKS chứa các khóa công khai. Một token có thể chứa `kid` trong header để giúp chọn khóa phù hợp. `kid` là chỉ dẫn lựa chọn, không phải bằng chứng tin cậy tự thân.

Keycloak phải lấy khóa từ nguồn đã cấu hình/tin cậy cho IdP. Không để các trường như `jku` hoặc `x5u` trong token không tin cậy tự quyết định một URL bất kỳ để tải khóa. Không chấp nhận một khóa do người gửi token đính kèm chỉ vì nó xác minh được chữ ký của chính token đó.

### Kịch bản luân chuyển lành mạnh

1. IdP công bố khóa công khai mới cùng khóa cũ trong JWKS.
2. Các bên xác minh có cơ hội lấy khóa mới theo cơ chế cache/refresh.
3. IdP bắt đầu ký token bằng khóa mới và `kid` tương ứng.
4. Khóa cũ được giữ đủ lâu cho token đã phát hành và độ trễ hợp lệ.
5. Khóa cũ bị loại bỏ theo kế hoạch sau khi không còn cần thiết.

Chi tiết cache, tốc độ tải lại và cách xử lý `kid` chưa biết phụ thuộc phiên bản/cấu hình. Kiểm thử các hành vi đó thay vì mặc định việc đổi khóa luôn tức thời. Tải JWKS quá thường xuyên cũng có thể tạo phụ thuộc mạng và tải không cần thiết.

Khi JWKS không truy cập được, một hệ thống có thể tiếp tục xác minh bằng các khóa đã có trong cache theo cơ chế triển khai. Tuy nhiên, không được đổi sang chấp nhận token chưa xác minh để duy trì đăng nhập. Khả năng sẵn sàng phải được giải quyết bằng kế hoạch cache, mạng, provider và vận hành phù hợp.

Nếu dùng khóa nhập tĩnh, cần quy trình cập nhật rõ ràng. Khóa tĩnh đơn giản về nguồn truy xuất nhưng dễ gây gián đoạn khi IdP luân chuyển mà broker chưa được cập nhật.

## 8. Đọc SAML metadata

SAML dùng metadata XML để mô tả entity và các khả năng giao tiếp. Với IdP ngoài, các thông tin quan trọng thường nằm trong `EntityDescriptor` và `IDPSSODescriptor`.

| Trường/thành phần | Ý nghĩa |
|---|---|
| `entityID` | Định danh của entity; không nhất thiết là một URL có thể truy cập |
| `SingleSignOnService` | Endpoint đăng nhập và binding được hỗ trợ |
| `SingleLogoutService` | Endpoint đăng xuất nếu được công bố/hỗ trợ |
| `KeyDescriptor use="signing"` | Khóa/chứng thư được công bố cho mục đích ký |
| `KeyDescriptor use="encryption"` | Khóa/chứng thư phục vụ mã hóa theo vai trò tương ứng |
| `WantAuthnRequestsSigned` | Mong muốn/yêu cầu về chữ ký request theo metadata và cấu hình đối tác |
| `NameIDFormat` | Các định dạng NameID được công bố |

Không coi `entityID` là URL SSO. Không dùng chứng thư mã hóa thay cho chứng thư xác minh chữ ký chỉ vì cả hai nằm trong cùng metadata.

Metadata có thể chứa nhiều entity hoặc nhiều khóa. Phải chọn đúng entity IdP và đúng mục đích. Trong giai đoạn luân chuyển, nhiều khóa ký cùng tồn tại là tình huống có thể hợp lệ; không tùy ý giữ một chứng thư duy nhất nếu điều đó trái kế hoạch của đối tác.

Import metadata chỉ là một bước cấu hình. Xác nhận phiên bản Keycloak có tự cập nhật metadata/chứng thư hay chỉ nhập một bản chụp. Không giả định khả năng cập nhật JWKS của OIDC đồng nghĩa SAML metadata cũng được làm mới theo cùng cơ chế.

## 9. Trao đổi metadata SAML hai chiều

Ở quan hệ broker, Keycloak là SAML SP đối với IdP ngoài. Vì vậy cần hai tập thông tin:

- Keycloak nhận metadata IdP: entity ID, SSO/SLO, khóa ký và binding.
- IdP nhận metadata SP của Keycloak: SP entity ID, ACS và các khóa/khả năng tương ứng.

Nên lấy SP metadata hoặc các giá trị được Keycloak hiển thị theo cơ chế của phiên bản triển khai. Không dùng metadata SAML của một client ứng dụng nội bộ làm metadata SP broker.

### Các điểm cần thỏa thuận

| Nội dung | Điều phải khớp |
|---|---|
| SP entity ID | Giá trị IdP dùng làm audience cho assertion gửi đến broker |
| ACS | Endpoint nhận phản hồi trên Keycloak, đúng URL công khai và binding |
| IdP entity ID | Issuer được Keycloak mong đợi |
| Binding | HTTP-Redirect, HTTP-POST hoặc khả năng khác mà hai bên thực sự hỗ trợ |
| Chữ ký AuthnRequest | Keycloak có ký không, IdP yêu cầu gì và IdP dùng khóa nào xác minh |
| Chữ ký response/assertion | Chính sách xác minh của Keycloak và cách IdP ký phản hồi |
| Mã hóa assertion | Nếu yêu cầu, IdP phải dùng đúng khóa công khai và Keycloak phải có private key tương ứng |
| NameID/thuộc tính | Định dạng và tính ổn định cần cho liên kết người dùng |

Khóa Keycloak dùng ký request hoặc giải mã assertion thuộc phía SP. Khóa IdP dùng ký assertion thuộc phía IdP. Việc đổi một phía có thể yêu cầu cập nhật metadata của phía kia.

### Kiểm tra phản hồi SAML

Cấu hình cần duy trì xác minh chữ ký theo chính sách, issuer, audience, destination/recipient, thời hạn và tương quan với request khi luồng yêu cầu. `InResponseTo` có vai trò trong các luồng SP-initiated; đăng nhập IdP-initiated là lựa chọn riêng cần đánh giá, không phải lý do để bỏ kiểm tra tương quan ở mọi luồng.

Không coi việc XML có một phần tử chữ ký là đủ. Thư viện và luồng được hỗ trợ phải xác minh đúng thành phần được sử dụng để xác thực, tránh nhận nội dung không được bảo vệ. Không tự viết trình đọc XML đơn giản để thay thế cơ chế kiểm tra SAML của Keycloak.

## 10. Quản lý bí mật và khóa riêng

Client secret, private key và các mật khẩu bảo vệ vật liệu khóa cần được quản lý theo vòng đời. Không ghi chúng vào repository, ảnh container, ticket hoặc log cấu hình.

Cần xác định:

- Ai có quyền tạo, xem, cập nhật và thu hồi credential.
- Secret được cấp cho realm nào, IdP nào và môi trường nào.
- Giá trị được đưa vào Keycloak bằng cách nào.
- Database, export, backup và công cụ triển khai có lưu bản sao không.
- Cách kiểm tra sử dụng credential mới và cách quay lại khi chuyển đổi thất bại.

Nếu dùng kho secret hoặc vault, xác nhận trường cấu hình broker và provider tương ứng thực sự hỗ trợ cơ chế tham chiếu đó. Không giả định một cú pháp tham chiếu dùng được ở loại cấu hình khác sẽ tự hoạt động ở đây.

Che trường secret trên Admin Console không chứng minh giá trị đã được loại khỏi mọi export, backup hoặc log API. Kiểm tra hành vi thực tế bằng dữ liệu thử và bảo vệ dữ liệu quản trị theo mức nhạy cảm phù hợp.

### Luân chuyển client secret

Nếu IdP cho hai secret cùng hiệu lực, tạo secret mới, cập nhật broker, kiểm tra các luồng trên cụm rồi thu hồi secret cũ. Nếu chỉ một secret hiệu lực, cần kế hoạch chuyển đổi và cửa sổ gián đoạn phù hợp. Không ghi một bước rollback không thể thực hiện sau khi secret cũ đã bị thu hồi.

### Luân chuyển khóa SAML

Đối với khóa ký của IdP, cập nhật tập khóa broker tin cậy theo kế hoạch chồng lấn nếu được hỗ trợ. Đối với khóa ký/giải mã phía Keycloak, trao đổi metadata hoặc khóa công khai mới với IdP trước khi sử dụng. Kiểm tra rõ các khóa đang dùng, các khóa chỉ để xác minh dữ liệu cũ và thời điểm loại bỏ.

Không xử lý lỗi luân chuyển bằng cách tắt xác minh chữ ký. Nếu nghi ngờ khóa bị lộ, quy trình ứng phó có thể cần thu hồi nhanh, đánh giá phiên và các phản hồi đã phát hành, thay vì áp dụng lịch chồng lấn thông thường.

## 11. Mạng, hostname và cụm nhiều node

Brokering có cả front channel và back channel. Trình duyệt cần tới authorization/SSO endpoint; các node Keycloak cần tới token, JWKS, UserInfo hoặc các endpoint back channel được sử dụng.

Một lần mở trang IdP thành công trong trình duyệt không chứng minh Keycloak gọi được token endpoint. Tương tự, một node gọi được JWKS không chứng minh tất cả node trong cụm có DNS, CA và chính sách egress giống nhau.

Kiểm tra:

- DNS và kết nối từ các node thực sự xử lý đăng nhập.
- Trust store/cơ chế trust theo phiên bản, không dùng tin cậy mọi chứng thư.
- Proxy outbound nếu môi trường yêu cầu.
- Timeout và khả năng xử lý khi IdP hoặc JWKS chậm.
- Đồng hồ các hệ thống để kiểm tra thời hạn token/assertion.
- Hostname công khai, forwarded headers và context path của Keycloak.
- Cache khóa và hành vi sau khi thay cấu hình trên toàn cụm.

Chỉ cho egress đến các đích cần thiết theo kiến trúc. Nếu provider dùng nhiều host hợp lệ, danh sách phải phản ánh thiết kế đó; không vô tình chặn token/JWKS trong khi chỉ cho phép host đăng nhập.

## 12. Metadata không thay thế chính sách danh tính

Một token/assertion được xác minh thành công chứng minh dữ liệu đến từ bên tin cậy theo quan hệ đã cấu hình. Nó không tự trả lời mọi câu hỏi nghiệp vụ.

Cần cấu hình riêng:

- Định danh ngoài nào được dùng để liên kết tài khoản.
- First login flow và cách xử lý tài khoản trùng email.
- Có tin cậy trạng thái email verified từ IdP không.
- Thuộc tính/role/group nào được ánh xạ và nguồn nào có thẩm quyền.
- Mức xác thực hoặc MFA có đáp ứng yêu cầu truy cập không.
- Chính sách đồng bộ thuộc tính ở các lần đăng nhập sau.

Với OIDC, `sub` có ý nghĩa trong ngữ cảnh issuer; email có thể thay đổi. Với SAML, cần thống nhất NameID hoặc thuộc tính định danh có tính ổn định phù hợp. Không tự động gộp người dùng chỉ vì hai phản hồi có cùng email nếu chính sách liên kết không có bằng chứng đủ mạnh.

Đồng thời, IdP bên ngoài có MFA không có nghĩa mọi giao dịch đều đã dùng MFA. Nếu nghiệp vụ cần mức đảm bảo cụ thể, phải thỏa thuận cách yêu cầu và kiểm tra dữ liệu đảm bảo theo giao thức/khả năng triển khai, thay vì suy ra từ tên nhà cung cấp.

## 13. Kiểm thử cấu hình và lỗi có chủ đích

Danh sách này dùng cho kiểm thử triển khai, không khẳng định mọi tùy chọn có cùng tên hoặc cùng mặc định qua các phiên bản.

| Nhóm | Tình huống cần thử | Kỳ vọng |
|---|---|---|
| Nguồn metadata | Sai tenant, sai issuer/entity ID hoặc metadata bị thay | Không đưa vào sử dụng như đúng đối tác |
| Callback | Sai realm, alias, hostname hoặc redirect không đăng ký | Bị từ chối theo giao thức, không nới wildcard để chữa nhanh |
| OIDC chữ ký | Token ký bằng khóa khác, thuật toán không được phép | Không xác thực thành công |
| OIDC nội dung | Sai issuer/audience, hết hạn, sai nonce theo luồng | Không xác thực thành công |
| JWKS | `kid` mới, JWKS gián đoạn, khóa cũ bị bỏ | Hành vi cache/refresh được ghi nhận và không bỏ kiểm tra chữ ký |
| Client credential | Secret sai, bị thu hồi, phương thức auth sai | Đổi code thất bại rõ ở log đã lọc dữ liệu |
| SAML chữ ký | Thiếu/sai chữ ký so với chính sách | Không dùng dữ liệu không được bảo vệ để đăng nhập |
| SAML ngữ cảnh | Sai audience, destination, issuer hoặc hết hạn | Bị từ chối theo kiểm tra áp dụng |
| SAML request | Sai tương quan response với request | Bị từ chối trong luồng yêu cầu tương quan |
| Cụm | Bắt đầu ở node A, callback xử lý ở node B | Hoạt động theo thiết kế cụm, không tạo cấu hình riêng lệch nhau |
| Luân chuyển | Chuyển khóa/secret trong môi trường thử | Hoàn thành theo kế hoạch và có dấu vết thay đổi |

Khi thử lỗi mật mã hoặc token, dùng môi trường được phép và tài khoản thử. Không đưa token thật lên website giải mã công khai hoặc dán secret vào ticket để nhờ kiểm tra.

## 14. Chẩn đoán lỗi thường gặp

| Hiện tượng | Cần đối chiếu |
|---|---|
| Trình duyệt báo redirect URI không hợp lệ | Callback broker hiển thị ở Keycloak, URI đăng ký ở IdP, realm/alias và URL công khai |
| Đăng nhập ở IdP xong nhưng broker lỗi | Token endpoint, client ID/secret, phương thức auth, state/nonce và issuer |
| Lỗi chỉ xảy ra khi IdP đổi khóa | `kid`, tập JWKS/chứng thư tin cậy, cache, mạng và kế hoạch chồng lấn |
| Lỗi TLS ở back channel | Hostname, chuỗi chứng thư, CA tin cậy và cấu hình proxy outbound |
| SAML báo audience hoặc destination sai | SP entity ID, ACS, metadata phía IdP và hostname Keycloak |
| SAML chỉ lỗi khi ký request | Khóa Keycloak đang dùng, chứng thư SP đã trao đổi và thuật toán/binding đối tác chấp nhận |
| Một node đăng nhập được, node khác không | Cấu hình trust, DNS, egress, đồng hồ và trạng thái/cache theo triển khai |
| Người dùng được tạo nhưng liên kết sai | Chính sách first login/linking và mapper; không chỉ kiểm tra metadata |

Log chẩn đoán nên dùng mã tương quan, realm/alias phù hợp và loại lỗi, tránh ghi nguyên ID token, SAML assertion, authorization code hoặc secret. Phân biệt lỗi kết nối, lỗi xác thực client, lỗi xác minh phản hồi và lỗi liên kết người dùng; bốn loại này cần cách xử lý khác nhau.

## 15. Ví dụ cấu hình quan hệ tin cậy cho cổng học tập

Cổng học tập dùng realm `learning` của Keycloak. Nhân viên đăng nhập qua IdP doanh nghiệp có alias broker `workforce`.

Một bản ghi thiết kế có thể nêu:

```text
Quan hệ: Keycloak learning -> IdP workforce production
Giao thức: OIDC authorization code
Issuer mong đợi: https://idp.example.net/realms/workforce
Callback: lấy từ cấu hình identity provider trên Keycloak
Client ID tại IdP: learning-broker
Credential: do kho secret/quy trình được hỗ trợ cấp
Nguồn khóa: JWKS đã xác nhận của IdP
Chủ sở hữu: đội quản lý danh tính
Thử nghiệm bắt buộc: sai issuer, sai audience, khóa mới, secret mới, nhiều node
```

Bản ghi không chứa secret thật. Đội triển khai đối chiếu metadata, đăng ký đúng callback, xác minh token và thử luân chuyển khóa. Đội ứng dụng chỉ tin token do realm Keycloak của mình phát hành; không cần nhận secret broker hoặc trực tiếp tin mọi khóa của IdP ngoài.

Nếu sau này chuyển sang SAML, phải thiết kế lại entity ID, ACS, binding và trao đổi metadata/khóa theo SAML. Không thể chỉ đổi một token endpoint rồi giữ nguyên các giả định của OIDC.

## 16. Những nguyên tắc cần nhớ

- Import metadata là nhập mô tả kỹ thuật từ một nguồn phải được tin cậy trước; nó không thay thế quyết định tin cậy.
- Issuer/entity ID, endpoint và callback có vai trò khác nhau và phải đúng cả môi trường lẫn tenant.
- Client secret xác thực Keycloak với IdP; khóa công khai của IdP dùng kiểm tra phản hồi. Không đổi lẫn trách nhiệm.
- TLS certificate, khóa ký và khóa mã hóa bảo vệ các lớp khác nhau.
- Khóa công khai cần bảo vệ tính toàn vẹn; private key và secret cần bảo vệ cả tính bí mật.
- Kiểm tra chữ ký phải đi cùng issuer, audience, thời hạn và tương quan giao dịch phù hợp.
- Luân chuyển khóa/secret, cache và cụm nhiều node cần được kiểm thử trước khi áp dụng production.
- Metadata đúng chưa đủ để liên kết tài khoản, tin cậy email, ánh xạ quyền hoặc kết luận MFA đã xảy ra.