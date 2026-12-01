# Keycloak làm Identity Provider hoặc làm broker SAML

Keycloak có thể trực tiếp cung cấp đăng nhập SAML cho ứng dụng, hoặc nhận kết quả đăng nhập từ một Identity Provider SAML bên ngoài rồi cung cấp danh tính cho các ứng dụng trong realm. Hai cách này khác nhau về vai trò giao thức, metadata cần trao đổi, bên phát hành thông tin xác thực và nơi quyết định chính sách đăng nhập.

Nắm rõ sự khác biệt giúp tránh một lỗi cấu hình phổ biến: tạo SAML client khi thực ra cần kết nối một Identity Provider, hoặc nhập metadata của ứng dụng vào vị trí dành cho nhà cung cấp danh tính.

Bài học này trình bày hai mô hình, cách chọn, luồng hoạt động và những điểm phải kiểm chứng khi đưa SAML vào nền tảng quản lý danh tính tập trung. Nội dung áp dụng độc lập với ngôn ngữ hoặc framework của ứng dụng.

## 1. Ba khái niệm cần phân biệt

| Khái niệm | Vai trò |
|---|---|
| Identity Provider, viết tắt IdP | Xác thực người dùng và phát hành SAML response/assertion cho bên sử dụng |
| Service Provider, viết tắt SP | Ứng dụng hoặc dịch vụ yêu cầu đăng nhập, kiểm tra kết quả SAML và tạo phiên sử dụng |
| Identity broker | Trung gian sử dụng danh tính từ IdP bên ngoài, áp dụng quy tắc nội bộ và phục vụ các ứng dụng phía sau |

Broker không phải một loại thông điệp SAML riêng. Khi Keycloak kết nối tới một IdP SAML bên ngoài, Keycloak đóng vai SP trên kết nối đó. Khi Keycloak phục vụ một ứng dụng SAML phía sau, nó đóng vai IdP trên kết nối với ứng dụng ấy.

Vì vậy, cùng một Keycloak realm có thể vừa là SP với IdP doanh nghiệp, vừa là IdP với một ứng dụng SAML. Nếu ứng dụng phía sau dùng OIDC, Keycloak phục vụ nó theo vai trò OpenID Provider; không cần buộc ứng dụng chuyển sang SAML chỉ vì nguồn đăng nhập là SAML.

## 2. Mô hình A: Keycloak làm SAML Identity Provider

Trong mô hình này, ứng dụng là SP và tin cậy Keycloak. Keycloak xác thực người dùng bằng các cơ chế được cấu hình trong realm, chẳng hạn mật khẩu cục bộ, người dùng federation, MFA hoặc một nguồn danh tính khác trong một thiết kế rộng hơn.

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant A as Ứng dụng SAML SP
    participant K as Keycloak IdP
    B->>A: Truy cập tài nguyên cần đăng nhập
    A-->>B: Chuyển hướng kèm AuthnRequest
    B->>K: Gửi AuthnRequest
    K->>B: Xác thực hoặc dùng phiên SSO hợp lệ
    K-->>B: SAML Response dành cho ứng dụng
    B->>A: Gửi Response đến ACS
    A->>A: Kiểm tra SAML và tạo phiên ứng dụng
    A-->>B: Cho phép truy cập theo quyền
```

Đây là luồng SP-initiated thường gặp. Binding thực tế được lựa chọn theo khả năng và cấu hình của hai bên; ví dụ request qua HTTP-Redirect, response qua HTTP-POST.

Trong Keycloak, cấu hình ứng dụng này được biểu diễn bằng **client có giao thức SAML**. Ứng dụng sử dụng metadata IdP của Keycloak; Keycloak cần thông tin SP của ứng dụng.

### Ví dụ thực tế

Một hệ thống quản lý nhân sự cũ chỉ hỗ trợ SAML. Doanh nghiệp muốn đưa nó vào hệ thống SSO cùng các ứng dụng khác:

```text
Ứng dụng nhân sự: SAML SP
Keycloak: SAML IdP
Nguồn người dùng: theo cấu hình realm
Quyền ứng dụng: role/group và mapper đã được thiết kế
```

Ứng dụng phải kiểm tra assertion do Keycloak phát hành và tạo phiên của riêng mình. Nó không cần biết người dùng tại Keycloak được lưu cục bộ hay được xác thực qua LDAP.

## 3. Mô hình B: Keycloak làm broker tới IdP SAML bên ngoài

Trong mô hình này, nguồn đăng nhập có thể là IdP doanh nghiệp, IdP của đối tác hoặc một hệ thống danh tính đã tồn tại. Keycloak chuyển người dùng đến nguồn đó, nhận và kiểm tra kết quả SAML, sau đó liên kết hoặc tạo người dùng trong realm theo chính sách.

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant A as Ứng dụng
    participant K as Keycloak broker
    participant I as IdP SAML bên ngoài
    B->>A: Truy cập ứng dụng
    A-->>B: Bắt đầu đăng nhập với Keycloak
    B->>K: Yêu cầu đăng nhập
    K-->>B: Chuyển hướng kèm AuthnRequest đến IdP
    B->>I: Gửi AuthnRequest
    I->>B: Xác thực hoặc dùng phiên IdP hợp lệ
    I-->>B: SAML Response dành cho Keycloak
    B->>K: Gửi Response đến endpoint broker
    K->>K: Kiểm tra SAML, liên kết tài khoản, áp dụng chính sách
    K-->>B: Kết quả đăng nhập mới dành cho ứng dụng
    B->>A: Hoàn tất giao thức với ứng dụng
    A->>A: Kiểm tra kết quả và tạo phiên
```

Kết nối ứng dụng → Keycloak có thể là OIDC hoặc SAML. Sơ đồ không đồng nghĩa cùng một assertion được chuyển nguyên vẹn qua hai kết nối.

Trong Keycloak, nguồn này được cấu hình ở **Identity Providers**, bằng một provider loại SAML và một alias cụ thể. Trên kết nối đó:

- IdP bên ngoài phát hành assertion có audience là Keycloak SP theo thỏa thuận metadata.
- Keycloak kiểm tra response/assertion và nhận danh tính nguồn ngoài.
- Keycloak áp dụng luồng đăng nhập lần đầu, liên kết tài khoản và mapper.
- Keycloak tạo kết quả đăng nhập riêng cho client phía sau.

### Ví dụ thực tế

Một doanh nghiệp đã có IdP SAML phục vụ nhân viên nhưng muốn các ứng dụng mới dùng OIDC:

```text
IdP doanh nghiệp -- SAML --> Keycloak -- OIDC --> Các ứng dụng mới
```

Ứng dụng tin cậy issuer và khóa của Keycloak. Nó không kiểm tra assertion SAML của IdP doanh nghiệp. Ngược lại, IdP doanh nghiệp tin cậy cấu hình SP của Keycloak, không cần đăng ký từng ứng dụng OIDC phía sau như một SP SAML riêng.

## 4. So sánh để chọn đúng cấu hình

| Câu hỏi | Keycloak làm IdP cho ứng dụng SAML | Keycloak làm broker tới IdP SAML |
|---|---|---|
| Bên bắt đầu yêu cầu với Keycloak | Ứng dụng SP hoặc luồng đăng nhập được hỗ trợ | Ứng dụng phía sau, rồi Keycloak chọn nguồn đăng nhập |
| Vai trò SAML của Keycloak trên kết nối đang xét | IdP | SP |
| Cấu hình chính trong realm | SAML client | SAML Identity Provider |
| Metadata đưa vào Keycloak | Metadata SP của ứng dụng | Metadata IdP bên ngoài |
| Metadata đưa cho bên kia | Metadata IdP của Keycloak | Metadata SP/broker của Keycloak |
| Bên phát hành assertion gửi đến Keycloak | Không áp dụng cho riêng kết nối IdP → ứng dụng | IdP SAML bên ngoài |
| Bên phát hành kết quả cho ứng dụng phía sau | Keycloak | Keycloak |
| Nơi xử lý liên kết tài khoản nguồn ngoài | Chỉ cần nếu thiết kế còn có broker | Luồng broker của Keycloak |
| Giao thức ứng dụng phía sau | SAML trong mô hình đang xét | OIDC hoặc SAML |

Nếu ứng dụng nói “chúng tôi cần metadata IdP để tích hợp SAML”, thường đang cần mô hình A. Nếu bộ phận danh tính nói “hãy cho chúng tôi metadata SP của Keycloak để kết nối IdP doanh nghiệp”, thường đang cần mô hình B.

## 5. Metadata: trao đổi đúng vai trò và đúng môi trường

Metadata là mô tả giao thức có cấu trúc, thường bao gồm:

- Entity ID của IdP hoặc SP.
- Các endpoint và binding được hỗ trợ.
- Chứng thư công khai phục vụ xác minh chữ ký hoặc mã hóa.
- Thông tin về định dạng NameID và khả năng logout, tùy metadata.

Metadata giúp giảm nhập tay nhưng không tự chứng minh bên cung cấp đáng tin. Cần lấy nó từ nguồn được xác nhận, kiểm tra đúng môi trường và xác minh thông tin khóa theo quy trình quản lý tin cậy của tổ chức.

### 5.1. Khi Keycloak là IdP

Các thông tin điển hình cần thống nhất:

| Thông tin | Vai trò |
|---|---|
| SP Entity ID | Định danh của ứng dụng SP; thường liên hệ với Client ID trong cấu hình SAML client |
| ACS URL | Endpoint của ứng dụng nhận SAML response |
| Binding của ACS | Cách response được chuyển đến ứng dụng |
| IdP Entity ID và SSO endpoint | Thông tin Keycloak mà ứng dụng phải tin cậy |
| Chứng thư ký của IdP | Khóa công khai để ứng dụng kiểm tra thông điệp do Keycloak ký |
| Endpoint và binding logout | Dùng khi hai bên triển khai logout tương thích |

Một địa chỉ metadata IdP thường gặp của realm:

```text
https://sso.example.org/realms/workforce/protocol/saml/descriptor
```

Địa chỉ phải phản ánh URL công khai thực tế của triển khai. Nếu hệ thống được cấu hình một đường dẫn gốc khác, phải sử dụng địa chỉ tương ứng, không sao chép ví dụ như một hằng số.

### 5.2. Khi Keycloak là broker

Keycloak cần metadata của IdP bên ngoài để biết issuer, endpoint và khóa xác minh. IdP bên ngoài cần metadata SP của kết nối broker để biết audience, ACS và khóa của Keycloak khi cần.

Endpoint nhận kết quả broker thường có dạng:

```text
https://sso.example.org/realms/workforce/broker/corporate-saml/endpoint
```

Trong đó `corporate-saml` là alias của Identity Provider. Sử dụng thông tin SP descriptor/metadata mà Keycloak cung cấp cho provider đó để cấu hình bên ngoài, thay vì tự đoán Entity ID hoặc endpoint từ ví dụ.

Một realm có nhiều provider SAML có thể có nhiều alias và đường nhận kết quả tương ứng. Alias, realm và hostname phải khớp với môi trường đăng ký ở IdP bên ngoài.

### 5.3. URL công khai phải nhất quán

Reverse proxy, hostname và TLS termination có thể làm hệ thống sinh URL nội bộ hoặc URL sai giao thức nếu cấu hình không đúng. Hậu quả thường xuất hiện dưới dạng sai Destination, ACS, Recipient hoặc redirect đến hostname không truy cập được.

Cần kiểm tra metadata được tải từ phía người dùng thực tế, không chỉ từ mạng nội bộ. Môi trường thử nghiệm và sản xuất nên có metadata, khóa và cấu hình tin cậy riêng theo thiết kế.

## 6. SAML không chỉ là “XML có chữ ký”

Một response hợp lệ cần được kiểm tra theo cả ngữ cảnh giao thức. Bên nhận phải sử dụng triển khai SAML đáng tin cậy và cấu hình đúng, thay vì tự đọc vài trường XML rồi tạo phiên.

Các kiểm tra quan trọng gồm:

| Thành phần | Mục đích |
|---|---|
| Issuer | Xác nhận thông điệp đến từ IdP đã được cấu hình tin cậy |
| Chữ ký và khóa tin cậy | Xác minh tính toàn vẹn và nguồn phát hành của phần dữ liệu được sử dụng |
| Audience | Assertion dành cho đúng SP |
| Destination và Recipient | Thông điệp được gửi đến đúng endpoint dự kiến |
| InResponseTo | Liên hệ với yêu cầu đăng nhập đang chờ trong luồng có request |
| Điều kiện thời gian | Chặn assertion chưa có hiệu lực hoặc đã hết hạn, với clock skew có kiểm soát |
| Subject confirmation | Xác nhận điều kiện sử dụng assertion theo profile áp dụng |
| Chống replay | Ngăn sử dụng lại một kết quả ngoài ngữ cảnh được phép |
| Status | Không tạo phiên thành công từ response báo lỗi |

Chỉ nhìn thấy một thẻ `Signature` là chưa đủ. Cần bảo đảm dữ liệu dùng để tạo danh tính chính là dữ liệu được xác minh và được ràng buộc với ngữ cảnh đúng. Việc này đặc biệt quan trọng với XML signature wrapping và các kiểu xử lý XML không an toàn.

Khi Keycloak làm IdP, ứng dụng SP chịu trách nhiệm kiểm tra các điều kiện phía nhận. Khi Keycloak làm broker, Keycloak chịu trách nhiệm kiểm tra response từ IdP bên ngoài; ứng dụng phía sau vẫn phải kiểm tra kết quả do Keycloak phát hành trên kết nối riêng của nó.

### Chữ ký, mã hóa và TLS có mục đích khác nhau

- Chữ ký bảo vệ tính toàn vẹn và nguồn phát hành.
- Mã hóa assertion bảo vệ nội dung trước các bên không được giữ khóa giải mã.
- TLS bảo vệ đường truyền giữa các điểm kết nối.

Không dùng mã hóa để thay thế kiểm tra chữ ký, cũng không dùng HTTPS để bỏ qua xác minh SAML. Chứng thư dùng ký SAML và chứng thư HTTPS không nhất thiết là cùng chứng thư hoặc có cùng vòng đời.

Chọn thuật toán theo khả năng tương thích và chính sách bảo mật hiện hành của hai bên; tránh duy trì thuật toán yếu chỉ vì một cấu hình cũ từng hoạt động.

## 7. NameID và thuộc tính: định danh trước, phân quyền sau

SAML NameID biểu diễn chủ thể theo một định dạng được hai bên thỏa thuận. Các định dạng như persistent, transient hoặc email có ý nghĩa khác nhau.

| Lựa chọn | Điều cần cân nhắc |
|---|---|
| Persistent | Phù hợp khi cần liên kết ổn định theo ngữ nghĩa và phạm vi mà IdP/SP thống nhất |
| Transient | Không nên dùng làm khóa hồ sơ lâu dài nếu giá trị thay đổi theo phiên |
| Email | Dễ hiểu nhưng email có thể đổi, tái sử dụng hoặc không duy nhất theo chính sách |

Không chọn NameID chỉ vì ứng dụng có sẵn một trường tên `username`. Cần xác định tính ổn định, phạm vi duy nhất và hành vi khi người dùng đổi email hoặc tài khoản được tạo lại.

### Khi Keycloak làm IdP

Mapper SAML của client quyết định thuộc tính được đưa vào assertion, chẳng hạn email, họ tên, group hoặc role. Cần thống nhất tên thuộc tính, định dạng tên và cách biểu diễn nhiều giá trị với SP.

Việc có role tại Keycloak không bảo đảm SP tự hiểu role đó. Hai bên phải thống nhất dữ liệu nào được gửi và ý nghĩa cấp quyền của từng giá trị.

### Khi Keycloak làm broker

Mapper của Identity Provider ánh xạ thông tin nguồn ngoài vào người dùng hoặc quyền trong realm. Sau đó, mapper phía client tiếp tục quyết định dữ liệu nào được phát hành cho từng ứng dụng.

```text
Thuộc tính IdP bên ngoài
    ↓ mapper của Identity Provider
Dữ liệu người dùng/quyền trong realm
    ↓ mapper và chính sách của client
Claim OIDC hoặc thuộc tính SAML cho ứng dụng
```

Đây là hai bước độc lập. Không cần chuyển toàn bộ thuộc tính nguồn ngoài cho mọi client, đặc biệt với dữ liệu cá nhân hoặc các nhóm không liên quan.

Không ánh xạ tùy ý một chuỗi nhóm do nguồn ngoài cung cấp thành quyền quản trị realm. Mỗi nguồn phải có phạm vi dữ liệu và quyền được phép ảnh hưởng rõ ràng.

## 8. Liên kết tài khoản là ranh giới bảo mật của broker

Ở lần đăng nhập đầu tiên qua IdP bên ngoài, Keycloak cần xác định người này:

- Là một người dùng mới cần được tạo trong realm.
- Đã có tài khoản và cần liên kết nguồn đăng nhập mới.
- Hay đang cung cấp dữ liệu trùng với người khác nhưng chưa đủ bằng chứng để liên kết.

Một assertion hợp lệ chứng minh IdP tin cậy đã đưa ra khẳng định về chủ thể. Nó không tự chứng minh rằng chủ thể ấy có quyền sở hữu một tài khoản cục bộ bất kỳ chỉ vì cùng email.

Ví dụ:

```text
Tài khoản cục bộ có email: admin@example.org
IdP đối tác gửi email: admin@example.org

Không được tự suy ra đây là cùng chủ sở hữu nếu chính sách tin cậy,
kiểm soát email và quy trình liên kết chưa bảo đảm điều đó.
```

Cần thiết kế First Broker Login flow và cơ chế xác minh/liên kết phù hợp. Tránh tắt các bước chứng minh quyền sở hữu chỉ để luồng lần đầu ít màn hình hơn.

Ngoài ra, cần thống nhất:

- Thuộc tính chỉ import lần đầu hay được cập nhật ở các lần đăng nhập sau.
- Nguồn nào thắng khi dữ liệu cục bộ khác dữ liệu IdP.
- Định danh nguồn được dùng để giữ liên kết khi email đổi.
- Chính sách khi tài khoản bị khóa hoặc xóa tại IdP.
- Quyền nào được cấp từ nguồn ngoài và quyền nào do realm quản lý.

Broker không đồng nghĩa Keycloak được phép đọc hoặc đổi mật khẩu ở IdP bên ngoài. Mật khẩu thường vẫn thuộc nguồn xác thực đó.

## 9. Chính sách MFA và mức xác thực cần được chứng minh

Nếu người dùng đăng nhập ở IdP bên ngoài, không nên mặc nhiên đánh dấu rằng họ đã thực hiện MFA theo yêu cầu của mọi ứng dụng phía sau.

Cần xác định:

1. IdP ngoài thực hiện yếu tố nào và theo chính sách nào.
2. Có thông tin AuthnContext hoặc tín hiệu mức xác thực mà hai bên cùng hiểu hay không.
3. Keycloak có yêu cầu hoặc kiểm tra được ngữ cảnh cần thiết trong tích hợp cụ thể không.
4. Ứng dụng cần đăng nhập mới hay chấp nhận phiên SSO đã tồn tại.
5. Có cần bước xác thực bổ sung tại Keycloak theo thiết kế không.

Yêu cầu xác thực mới hoặc MFA chỉ có giá trị khi được thực thi và kiểm chứng trên toàn bộ luồng. Một tên role như `mfa-user` hoặc một thuộc tính tự khai báo không thay thế bằng chứng về lần xác thực thực tế.

## 10. Phiên SSO và logout có nhiều lớp

Trong mô hình broker có thể cùng tồn tại:

```text
Phiên tại IdP bên ngoài
Phiên SSO tại Keycloak
Phiên tại ứng dụng
Token hoặc assertion đã được phát hành
```

Logout khỏi ứng dụng không mặc nhiên kết thúc cả phiên Keycloak và phiên IdP bên ngoài. Logout khỏi Keycloak cũng không bảo đảm mọi ứng dụng đã xóa phiên nếu chúng không hỗ trợ hoặc chưa cấu hình cơ chế logout tương ứng.

SAML Single Logout cần sự tương thích về endpoint, binding, chữ ký, định danh phiên và hành vi của hai bên. Trong chuỗi broker, cần kiểm tra cả hai kết nối thay vì chỉ thấy một yêu cầu LogoutRequest được gửi là coi toàn bộ quy trình hoàn tất.

Nếu phiên IdP ngoài còn tồn tại, người dùng có thể quay lại Keycloak và được đăng nhập lại mà không nhập mật khẩu. Đây có thể là hành vi SSO đúng, nhưng không phù hợp với một yêu cầu “đăng xuất hoàn toàn” nếu tổ chức chưa xử lý lớp nguồn ngoài.

## 11. SP-initiated và IdP-initiated cần được đánh giá riêng

SP-initiated bắt đầu từ ứng dụng, tạo yêu cầu đăng nhập rồi nhận phản hồi trong một giao dịch có thể tương quan bằng request ID.

IdP-initiated bắt đầu từ phía IdP hoặc một cổng ứng dụng và có thể gửi response mà không có AuthnRequest tương ứng đang chờ ở SP. Luồng này cần cấu hình hỗ trợ rõ ràng và được đánh giá riêng về correlation, chống replay, điều hướng và ràng buộc đích.

Không nới lỏng kiểm tra response trên toàn hệ thống chỉ để làm một liên kết IdP-initiated hoạt động. Nếu phải hỗ trợ, giới hạn theo client/provider cụ thể và kiểm chứng cùng bên tích hợp.

RelayState có thể giúp duy trì trạng thái hoặc đích sau đăng nhập, nhưng không phải bằng chứng xác thực. Đích điều hướng cần được ràng buộc và kiểm tra để tránh biến luồng đăng nhập thành đường chuyển hướng tùy ý.

## 12. Quy trình cấu hình mô hình IdP

1. **Thu thập hợp đồng SP.** Entity ID, ACS URL, binding, yêu cầu ký/mã hóa, NameID, thuộc tính và logout.
2. **Tạo hoặc nhập SAML client.** Kiểm tra lại giá trị sau khi nhập metadata, đặc biệt endpoint và phạm vi URL.
3. **Thiết lập tin cậy khóa.** Thống nhất khóa xác minh request nếu yêu cầu và khóa để SP xác minh response/assertion; cấu hình mã hóa khi có yêu cầu phù hợp.
4. **Thiết kế mapper.** Gửi đúng thuộc tính và role cần thiết cho ứng dụng.
5. **Cung cấp metadata IdP của realm cho SP.** Kiểm tra hostname, chứng thư và môi trường.
6. **Kiểm thử bằng tài khoản quyền thấp.** Xác minh đăng nhập, quyền, lỗi, thời gian và logout.

Không mở rộng ACS hoặc các URL hợp lệ bằng wildcard rộng chỉ để vượt qua lỗi cấu hình. Endpoint được phép nhận kết quả đăng nhập là một phần của ranh giới tin cậy.

## 13. Quy trình cấu hình mô hình broker

1. **Thu thập metadata và chính sách của IdP bên ngoài.** Kiểm tra issuer, endpoint, khóa, NameID, thuộc tính và mức xác thực.
2. **Tạo SAML Identity Provider trong realm.** Chọn alias ổn định và nhập thông tin nguồn đã được xác nhận.
3. **Đăng ký Keycloak như SP ở phía nguồn.** Dùng metadata SP của đúng provider/realm, bao gồm ACS và thông tin khóa cần thiết.
4. **Thiết kế First Broker Login flow.** Quyết định tạo người dùng, xác minh và liên kết tài khoản.
5. **Thiết kế mapper và cập nhật dữ liệu.** Giới hạn thuộc tính/quyền nguồn ngoài được ảnh hưởng.
6. **Chọn cách điều hướng đến nguồn.** Hiển thị lựa chọn đăng nhập hoặc dùng quy tắc điều hướng phù hợp; cách điều hướng không thay thế xác minh nguồn.
7. **Cấu hình ứng dụng phía sau độc lập.** Client OIDC hoặc SAML vẫn cần contract và kiểm chứng riêng.
8. **Kiểm thử cả chuỗi.** Quan sát kết quả từ nguồn ngoài đến phiên Keycloak và quyền thực tế tại ứng dụng.

## 14. Checklist kiểm chứng trước vận hành

Bảng dưới là kế hoạch kiểm thử, không phải kết quả đã chạy:

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Đăng nhập bình thường | Đúng chủ thể, đúng ứng dụng và đúng quyền |
| Response từ issuer khác | Không được tạo phiên hợp lệ |
| Chữ ký không hợp lệ hoặc khóa không tin cậy | Bị từ chối |
| Audience hoặc Recipient sai | Bị từ chối |
| Response hết hạn hoặc lệch thời gian quá mức cho phép | Bị từ chối |
| Dùng lại kết quả ngoài ngữ cảnh | Không cấp phiên ngoài chính sách |
| Tài khoản cục bộ trùng email với nguồn ngoài | Không liên kết khi thiếu bằng chứng theo thiết kế |
| Đổi email tại IdP ngoài | Giữ hoặc cập nhật đúng liên kết định danh, không tạo nhầm người dùng |
| Thuộc tính group/role không thuộc phạm vi | Không phát sinh quyền ngoài dự kiến |
| Phiên IdP ngoài còn tồn tại sau logout ứng dụng | Hành vi đăng nhập lại đúng yêu cầu đã công bố |
| Thay chứng thư ký | Hai bên tiếp tục xác minh theo kế hoạch xoay khóa |
| IdP ngoài không truy cập được | Lỗi rõ ràng và không tự mở đường đăng nhập yếu hơn |

Khi ghi bằng chứng, hạn chế lưu assertion chứa dữ liệu cá nhân hoặc dữ liệu còn có thể sử dụng lại. Dùng tài khoản và dữ liệu thử nghiệm, kiểm soát quyền truy cập nhật ký chẩn đoán.

## 15. Vận hành tin cậy và xoay khóa

Chứng thư ký SAML có thể thay đổi độc lập với chứng thư HTTPS. Cần biết bên nào cung cấp khóa mới, cách bên kia cập nhật và có giai đoạn chấp nhận đồng thời các khóa cần thiết hay không.

Không giả định rằng nhập metadata từ một URL đồng nghĩa mọi thay đổi sau đó được tự cập nhật đúng hạn. Cơ chế cập nhật, cache và hành vi của từng bên phải được xác minh.

Kế hoạch vận hành nên bao gồm:

- Kiểm kê các bên tin cậy, entity ID, endpoint và người chịu trách nhiệm.
- Đồng bộ thời gian cho các thành phần tham gia.
- Theo dõi lỗi chữ ký, issuer, audience, thời gian và liên kết tài khoản.
- Kiểm thử xoay khóa và khôi phục cấu hình trong môi trường phù hợp.
- Đánh giá riêng từng realm, provider và client khi phục vụ nhiều tenant hoặc đối tác.

Sự khác nhau cốt lõi nằm ở hướng tin cậy: khi làm IdP, Keycloak phát hành danh tính SAML cho ứng dụng; khi làm broker SAML, Keycloak nhận danh tính từ một IdP bên ngoài rồi tạo quan hệ tin cậy riêng với các ứng dụng phía sau. Thiết kế đúng phải chỉ rõ vai trò của từng kết nối, nguồn định danh và quyền, cùng hành vi phiên trong toàn bộ chuỗi.