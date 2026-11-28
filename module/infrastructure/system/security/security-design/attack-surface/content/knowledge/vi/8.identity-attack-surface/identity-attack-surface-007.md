# Identity federation

Trong một tổ chức, nhân viên có thể đăng nhập vào nhiều ứng dụng bằng một tài khoản công ty. Đối tác có thể truy cập cổng chia sẻ dữ liệu bằng danh tính do tổ chức của họ quản lý. Một workload trên cloud cũng có thể dùng danh tính máy để gọi dịch vụ ở tài khoản hoặc nền tảng khác. Những luồng này giúp giảm số tài khoản và mật khẩu phải quản lý, đồng thời tạo ra một ranh giới tin cậy giữa các hệ thống.

**Identity federation (liên kết danh tính)** là cơ chế cho phép một hệ thống chấp nhận thông tin xác thực hoặc khẳng định danh tính do một hệ thống khác phát hành, dựa trên quan hệ tin cậy và các quy tắc xác minh đã thỏa thuận. Hệ thống phát hành danh tính thường được gọi là Identity Provider (IdP); ứng dụng hoặc dịch vụ chấp nhận danh tính thường được gọi là Service Provider (SP) hoặc Relying Party (RP), tùy giao thức.

Federation là một phần quan trọng của identity attack surface. Khi một ứng dụng tin cậy IdP, quyền truy cập của người dùng phụ thuộc vào cấu hình giữa hai bên: issuer, audience, chữ ký, khóa, redirect URI, claims, nhóm, vai trò và vòng đời tài khoản. Một cấu hình sai hoặc một IdP bị xâm phạm có thể ảnh hưởng đồng thời nhiều ứng dụng và nhiều tổ chức.

## 1. Các thành phần của mô hình federation

Một mô hình federation thường có các thành phần sau:

- **Identity Provider (IdP):** xác thực người dùng hoặc workload, quản lý danh tính và phát hành assertion hoặc token.
- **Service Provider / Relying Party (SP/RP):** ứng dụng nhận thông tin từ IdP, xác minh và tạo phiên hoặc quyết định truy cập.
- **Subject:** chủ thể được mô tả trong assertion hoặc token, thường là người dùng hoặc workload.
- **Federation trust:** cấu hình tin cậy giữa IdP và SP/RP, xác định issuer, endpoint, khóa, giao thức và điều kiện chấp nhận.
- **Assertion / token:** thông tin có cấu trúc mà IdP phát hành để chứng minh một số thuộc tính hoặc quyền của subject.
- **Claims / attributes:** các thuộc tính về subject, ví dụ định danh ổn định, email, nhóm, tenant hoặc mức xác thực.
- **Metadata / discovery document:** thông tin cấu hình giúp các bên tìm endpoint, thuật toán và khóa công khai cần thiết.
- **Provisioning:** quy trình tạo, cập nhật, khóa hoặc xóa tài khoản và quyền ở ứng dụng đích.
- **Session:** trạng thái đăng nhập được ứng dụng tạo sau khi chấp nhận kết quả federation.

Federation xác minh danh tính dựa trên một nguồn tin cậy. Nó không tự động quyết định rằng người dùng được phép đọc mọi dữ liệu hoặc thực hiện mọi hành động trong ứng dụng. Ứng dụng vẫn phải kiểm tra quyền, tenant, trạng thái tài khoản và ngữ cảnh của từng yêu cầu.

### 1.1. IdP và SP/RP

IdP chịu trách nhiệm xác minh danh tính theo chính sách của tổ chức, chẳng hạn mật khẩu, MFA, thiết bị hoặc phương thức xác thực khác. Sau khi xác thực, IdP phát hành assertion hoặc token cho một bên nhận cụ thể.

SP/RP phải xác minh rằng thông tin nhận được thực sự do IdP được tin cậy phát hành, dành cho đúng ứng dụng, còn hiệu lực và đáp ứng yêu cầu xác thực. Sau đó ứng dụng ánh xạ subject và claims sang tài khoản, vai trò hoặc quyền nội bộ.

Một tổ chức có thể đóng vai IdP trong quan hệ với ứng dụng SaaS, đồng thời đóng vai SP khi chấp nhận danh tính từ một đối tác. Mỗi quan hệ cần được quản lý như một trust relationship riêng.

### 1.2. SSO và federation

Single Sign-On (SSO) cho phép người dùng đăng nhập một lần rồi truy cập nhiều ứng dụng theo chính sách phiên và xác thực của tổ chức. Federation thường là cơ chế trao đổi thông tin danh tính giữa các miền quản trị khác nhau để hỗ trợ SSO.

SSO không có nghĩa mọi ứng dụng chia sẻ cùng một session hoặc cùng một mức quyền. Mỗi ứng dụng có thể tạo session riêng, yêu cầu xác thực tăng cường hoặc áp dụng thời gian hết hạn khác nhau.

### 1.3. Federation khác provisioning

Federation trả lời câu hỏi “IdP xác nhận subject nào đang đăng nhập?”. Provisioning trả lời câu hỏi “Tài khoản và quyền tương ứng có tồn tại ở ứng dụng đích không, và trạng thái của chúng là gì?”.

Một người dùng có thể đăng nhập thành công qua IdP nhưng chưa được cấp quyền vào ứng dụng. Ngược lại, nếu tài khoản ở ứng dụng chưa bị khóa sau khi người dùng rời tổ chức, provisioning không đồng bộ có thể để lại quyền truy cập dù IdP đã ngừng cho phép đăng nhập.

## 2. Các giao thức thường dùng

Các giao thức federation có cách biểu diễn và luồng trao đổi khác nhau. Cần hiểu vai trò của từng giao thức để không nhầm xác thực với ủy quyền.

### 2.1. SAML 2.0

Security Assertion Markup Language (SAML) 2.0 là tiêu chuẩn trao đổi assertion dựa trên XML, thường được dùng cho SSO giữa tổ chức và ứng dụng doanh nghiệp.

Các khái niệm chính:

- **Identity Provider (IdP):** xác thực subject và phát hành SAML assertion.
- **Service Provider (SP):** yêu cầu hoặc nhận assertion và tạo phiên ứng dụng.
- **Assertion:** chứa subject, điều kiện hiệu lực và các attribute được IdP khẳng định.
- **Issuer:** định danh IdP phát hành assertion.
- **Audience:** xác định bên nhận mà assertion được phát hành cho.
- **Destination / Recipient:** chỉ ra endpoint nhận thông điệp hoặc phản hồi theo luồng.
- **Signature:** chữ ký số giúp bên nhận xác minh nguồn gốc và tính toàn vẹn.
- **RelayState:** dữ liệu trạng thái được dùng để nối tiếp luồng điều hướng; cần được kiểm soát để tránh chuyển hướng không an toàn.

SP cần xác minh chữ ký theo khóa tin cậy, issuer, audience, recipient, thời gian hiệu lực, trạng thái phản hồi và các điều kiện của assertion. Không nên chấp nhận assertion chỉ vì XML parse thành công hoặc có một phần tử chữ ký.

### 2.2. OpenID Connect (OIDC)

OpenID Connect là lớp xác thực danh tính xây dựng trên OAuth 2.0. OIDC cho phép client xác minh người dùng thông qua ID Token và các endpoint của OpenID Provider.

Các thành phần quan trọng:

- **OpenID Provider (OP):** vai trò IdP trong OIDC.
- **Relying Party (RP):** ứng dụng dựa vào OP để xác minh người dùng.
- **ID Token:** JWT chứa claims về xác thực và subject.
- **Issuer (iss):** OP phát hành token.
- **Subject (sub):** định danh subject trong phạm vi issuer.
- **Audience (aud):** client được phép nhận token.
- **Expiry (exp) và Issued At (iat):** thời hạn và thời điểm phát hành.
- **Nonce:** giá trị liên kết request xác thực với ID Token, giúp chống phát lại trong luồng phù hợp.
- **State:** giá trị liên kết request và callback của client, giúp chống request giả mạo và nhầm phiên.
- **JWKS:** tập khóa công khai để RP xác minh chữ ký token.

RP phải kiểm tra chữ ký, issuer, audience, thời hạn, nonce khi áp dụng và các điều kiện của luồng. Không được coi mọi JWT có thể giải mã là token hợp lệ.

### 2.3. OAuth 2.0

OAuth 2.0 là framework ủy quyền cho phép client nhận quyền truy cập tài nguyên thay mặt resource owner hoặc theo quyền của client. OAuth tự nó không phải giao thức xác thực người dùng.

Trong kiến trúc OIDC, OAuth 2.0 cung cấp luồng ủy quyền và OIDC bổ sung ID Token cùng quy tắc xác thực. Cần phân biệt:

- **Access Token:** được dùng để gọi resource server với phạm vi quyền được cấp.
- **ID Token:** cung cấp thông tin xác thực về subject cho client OIDC.
- **Refresh Token:** có thể dùng để xin access token mới theo chính sách của authorization server.
- **Scope:** giới hạn loại quyền được yêu cầu hoặc cấp.
- **Authorization Code Flow với PKCE:** luồng thường được khuyến nghị cho ứng dụng người dùng; PKCE ràng buộc việc đổi code với client đã khởi tạo request.

Không dùng access token như bằng chứng đăng nhập nếu thiết kế không quy định điều đó. Resource server phải xác minh token theo loại token, issuer, audience, chữ ký hoặc cơ chế introspection được áp dụng, thời hạn và quyền cần thiết.

### 2.4. So sánh giao thức

| Giao thức | Mục tiêu chính | Dạng thông tin | Thành phần cần xác minh |
|---|---|---|---|
| SAML 2.0 | Federation và SSO, thường trong ứng dụng doanh nghiệp | XML assertion | Chữ ký, issuer, audience, recipient, thời hạn và request correlation |
| OIDC | Xác thực người dùng trên nền OAuth 2.0 | ID Token JWT và claims | Chữ ký, issuer, audience, expiry, nonce và state |
| OAuth 2.0 | Ủy quyền truy cập tài nguyên | Access token và authorization response | Client, redirect URI, scope, token audience, thời hạn và cơ chế bảo vệ luồng |

Việc lựa chọn giao thức phụ thuộc hệ sinh thái ứng dụng, khả năng của IdP, yêu cầu đối tác và mô hình client. Dù dùng giao thức nào, trust configuration và authorization trong ứng dụng vẫn cần được rà soát riêng.

## 3. Luồng federation điển hình

### 3.1. SSO khởi tạo từ ứng dụng (SP/RP initiated)

Trong luồng khởi tạo từ ứng dụng:

1. Người dùng truy cập ứng dụng chưa có session hợp lệ.
2. Ứng dụng tạo authentication request và lưu trạng thái cần thiết.
3. Trình duyệt được chuyển tới IdP theo endpoint và tham số đã cấu hình.
4. IdP xác thực người dùng theo chính sách, có thể yêu cầu MFA.
5. IdP phát hành assertion hoặc authorization response.
6. Trình duyệt chuyển kết quả về callback hoặc ACS endpoint của ứng dụng.
7. Ứng dụng xác minh kết quả, ánh xạ subject và claims, rồi tạo session.
8. Ứng dụng áp dụng authorization cho tài nguyên mà người dùng yêu cầu.

Sơ đồ khái quát:

~~~mermaid
sequenceDiagram
  participant U as Người dùng / trình duyệt
  participant RP as Ứng dụng RP/SP
  participant IdP as Identity Provider
  U->>RP: Truy cập ứng dụng
  RP-->>U: Chuyển hướng đến IdP
  U->>IdP: Authentication request
  IdP->>U: Xác thực và MFA theo chính sách
  IdP-->>U: Assertion hoặc authorization response
  U->>RP: Callback / ACS
  RP->>RP: Xác minh issuer, audience, chữ ký, thời hạn
  RP->>RP: Ánh xạ subject và claims, tạo session
  RP-->>U: Trả kết quả truy cập
~~~

Ứng dụng cần liên kết callback với request đã khởi tạo, kiểm tra state hoặc request correlation và chỉ chấp nhận response tại endpoint đã đăng ký.

### 3.2. SSO khởi tạo từ IdP (IdP initiated)

Trong một số hệ thống SAML, người dùng chọn ứng dụng từ portal của IdP và IdP gửi assertion đến SP mà không có authentication request tương ứng do SP khởi tạo ngay trước đó.

Luồng này có thể thuận tiện nhưng cần đánh giá kỹ việc liên kết assertion với ý định đăng nhập của người dùng, chống login CSRF và replay. Nếu hỗ trợ IdP-initiated SSO, SP cần có biện pháp kiểm soát phù hợp với đặc tính giao thức và rủi ro của ứng dụng.

### 3.3. Federation cho workload

Workload federation cho phép máy ảo, container, pipeline hoặc dịch vụ dùng danh tính từ môi trường nguồn để nhận credential có phạm vi giới hạn ở môi trường đích, thay vì lưu khóa dài hạn.

Ví dụ, một workload trên cloud A có thể dùng identity token của nền tảng A để xin quyền truy cập bucket hoặc secret ở cloud B. Hệ thống đích phải xác minh issuer, subject, audience và điều kiện trust; sau đó ánh xạ đúng workload vào role tối thiểu.

Federation cho workload cũng cần quản lý vòng đời, vì một cấu hình trust quá rộng có thể cho phép nhiều workload ngoài dự kiến nhận quyền ở tài khoản đích.

## 4. Trust relationship và ranh giới tin cậy

Federation tạo ra một quan hệ tin cậy có chủ đích. SP/RP chấp nhận một phần khẳng định do IdP phát hành, nhưng chỉ trong các điều kiện đã thỏa thuận.

Một trust relationship cần xác định:

- IdP hoặc issuer nào được tin cậy.
- SP/RP hoặc audience nào được phép nhận assertion/token.
- Endpoint authorization, token, metadata và callback nào được sử dụng.
- Khóa công khai hoặc chứng thư nào xác minh chữ ký.
- Subject được định danh bằng thuộc tính nào.
- Claims nào được chấp nhận và cách ánh xạ sang quyền.
- Thuật toán ký và yêu cầu bảo vệ thông điệp.
- Thời hạn token/assertion và quy tắc đồng bộ thời gian.
- Quy trình thêm, sửa, luân chuyển và thu hồi trust.
- Owner của cả hai phía và quy trình ứng phó khi một bên bị xâm phạm.

### 4.1. Tin cậy có phạm vi

Không nên chấp nhận mọi issuer, mọi audience hoặc mọi subject chỉ vì chúng đến từ một nhà cung cấp IdP quen thuộc. Trust phải giới hạn theo ứng dụng, tenant, workload và mục đích cụ thể.

Ví dụ, một workload chỉ cần đọc một nhóm object trong một bucket thì không nên được ánh xạ vào role có quyền quản trị toàn bộ tài khoản cloud. Một ứng dụng đối tác chỉ cần nhận danh tính nhân viên thuộc một nhóm cụ thể thì không nên tự động tin tất cả claims hoặc nhóm do IdP gửi.

### 4.2. Trust boundary qua nhiều thành phần

Luồng federation có thể đi qua trình duyệt, IdP, DNS, CDN, reverse proxy, gateway, callback endpoint, thư viện xác thực, session store và hệ thống provisioning. Mỗi thành phần có thể ảnh hưởng đến tính toàn vẹn của request hoặc response.

Cần xác định:

- Nơi assertion/token được nhận và xác minh.
- Nơi subject được liên kết với tài khoản nội bộ.
- Nơi claims được chuyển thành role hoặc permission.
- Nơi session được tạo, gia hạn và thu hồi.
- Nơi provisioning cập nhật tài khoản và nhóm.
- Các log và hệ thống giám sát lưu bằng chứng federation.

## 5. Claims, subject và ánh xạ danh tính

Claims là các thuộc tính mà IdP cung cấp về subject hoặc ngữ cảnh xác thực. Ví dụ: định danh người dùng, email, tên hiển thị, nhóm, vai trò, tenant, thời điểm xác thực hoặc mức độ xác thực.

### 5.1. Dùng định danh ổn định

Không nên mặc định email là định danh duy nhất và bất biến. Email có thể thay đổi, được tái sử dụng hoặc trùng giữa các miền quản trị. Khi có thể, nên dùng cặp issuer và subject ổn định, hoặc một định danh federation được quản lý rõ ràng.

Trong OIDC, sub có ý nghĩa trong phạm vi issuer. Cùng một giá trị sub từ hai issuer khác nhau không nhất thiết là cùng một người. Khi ánh xạ tài khoản, cần xét cả issuer và subject.

### 5.2. Chỉ nhận claims cần thiết

Mỗi claim được chấp nhận làm tăng lượng dữ liệu và quyền mà ứng dụng cần tin cậy. Nên:

- Chỉ yêu cầu và lưu claims phục vụ chức năng.
- Xác định nguồn có thẩm quyền cho từng thuộc tính.
- Kiểm tra kiểu, định dạng và miền giá trị.
- Không dùng display name hoặc email để quyết định đặc quyền.
- Xác định cách xử lý khi claim bị thiếu hoặc thay đổi.
- Tránh đưa dữ liệu cá nhân không cần thiết vào log.

### 5.3. Ánh xạ nhóm và vai trò

Một IdP có thể gửi danh sách nhóm, nhưng tên nhóm không tự động là quyền ứng dụng. Cần có mapping tường minh giữa nhóm được phép và role nội bộ.

Ví dụ, nhóm finance-readers có thể được ánh xạ sang quyền đọc báo cáo tài chính; nhóm không nằm trong allowlist phải không được cấp quyền chỉ vì có trong token. Cần kiểm soát thay đổi nhóm, số lượng group claim, nested groups và hành vi khi claim bị cắt do giới hạn kích thước.

Không nên ánh xạ trực tiếp một claim do người dùng có thể tự sửa thành quyền quản trị. Việc cấp role đặc quyền cần dựa trên nguồn quản trị có thẩm quyền và quy trình phê duyệt.

### 5.4. Tenant và tổ chức

Với ứng dụng đa tenant, cần xác định claim nào đại diện cho tenant và nguồn nào được phép phát hành. Người dùng thuộc nhiều tổ chức có thể có membership khác nhau; không được suy ra tenant từ email domain hoặc tên hiển thị nếu chưa có quy tắc tin cậy.

Mỗi lần tạo session hoặc xử lý request, ứng dụng cần xác minh membership và quyền trong tenant context. Claim tenant trong token chỉ có giá trị theo trust mapping đã cấu hình, không thay thế kiểm tra quyền trên tài nguyên.

## 6. Federation và provisioning tài khoản

Federation và provisioning cần được thiết kế cùng nhau nhưng có trạng thái và bằng chứng riêng.

### 6.1. Just-in-Time provisioning

Just-in-Time (JIT) provisioning tạo tài khoản ứng dụng khi người dùng đăng nhập liên kết lần đầu. Cách này giảm công việc tạo tài khoản thủ công nhưng cần xác định:

- Issuer và tenant nào được phép tạo tài khoản.
- Domain hoặc nhóm nào được phép tham gia.
- Claims nào bắt buộc để tạo hồ sơ.
- Vai trò mặc định và quyền tối thiểu.
- Cách xử lý khi email hoặc subject đã tồn tại.
- Ai phê duyệt tài khoản đặc quyền.
- Điều gì xảy ra khi người dùng không còn thuộc tổ chức.

Không nên tự động cấp role quản trị hoặc quyền rộng chỉ vì người dùng đăng nhập thành công qua IdP.

### 6.2. SCIM provisioning

System for Cross-domain Identity Management (SCIM) là tiêu chuẩn hỗ trợ tự động hóa việc tạo, cập nhật và vô hiệu hóa danh tính giữa hệ thống quản lý danh tính và ứng dụng.

SCIM thường được dùng để đồng bộ:

- Người dùng và các thuộc tính hồ sơ.
- Nhóm và quan hệ thành viên.
- Trạng thái active/inactive.
- Thay đổi thuộc tính hoặc membership.
- Vô hiệu hóa hoặc xóa đối tượng theo chính sách.

SCIM là kênh provisioning; nó không thay thế giao thức đăng nhập federation. Endpoint SCIM thường có quyền thay đổi nhiều tài khoản nên cần xác thực mạnh, token riêng, quyền tối thiểu, giới hạn mạng khi phù hợp, ghi log và bảo vệ chống lạm dụng.

### 6.3. Deprovisioning và thu hồi quyền

Khi nhân viên rời tổ chức hoặc đối tác chấm dứt hợp đồng, cần xử lý đồng bộ:

- Vô hiệu hóa danh tính ở nguồn có thẩm quyền.
- Thu hồi hoặc làm mất hiệu lực session và refresh token theo khả năng hệ thống.
- Vô hiệu hóa tài khoản ứng dụng và membership.
- Thu hồi API key, chứng thư máy và credential liên quan.
- Xóa hoặc chuyển giao tài nguyên do người dùng sở hữu.
- Kiểm tra quyền truy cập qua ứng dụng, VPN, cloud và công cụ hỗ trợ.
- Lưu bằng chứng hoàn tất và xử lý ngoại lệ.

Việc IdP ngừng phát hành token mới không tự động chấm dứt mọi session đã tồn tại ở ứng dụng. Cần có chính sách session lifetime, token revocation, back-channel logout hoặc biện pháp thu hồi phù hợp với kiến trúc.

## 7. Các rủi ro phổ biến trong identity federation

### 7.1. Issuer hoặc audience không được xác minh

Nếu ứng dụng chấp nhận token từ issuer không được phép hoặc token dành cho client khác, một token hợp lệ trong ngữ cảnh khác có thể bị dùng sai mục đích. Cần xác minh issuer chính xác và audience phải bao gồm đúng ứng dụng nhận.

### 7.2. Chữ ký và khóa xác minh không an toàn

Ứng dụng có thể xác minh chữ ký sai cách, chấp nhận thuật toán không được phép, tin khóa do token tự cung cấp hoặc dùng metadata/key cũ không được cập nhật. Cần cố định chính sách thuật toán, lấy khóa từ nguồn tin cậy và xử lý key rotation có kiểm soát.

### 7.3. Redirect URI và callback sai cấu hình

Redirect URI quá rộng, wildcard không cần thiết hoặc callback không được ràng buộc có thể khiến authorization response bị gửi tới nơi không mong muốn. Cần đăng ký chính xác redirect URI, so khớp theo quy tắc chặt chẽ và tránh chuyển hướng tới URL do client tùy ý cung cấp.

### 7.4. State, nonce và request correlation bị thiếu

Nếu client không liên kết callback với request ban đầu, kẻ tấn công có thể tìm cách làm lẫn phiên hoặc khiến trình duyệt chấp nhận response không tương ứng. Cần tạo state khó đoán, ràng buộc với phiên trình duyệt và xác minh nonce trong luồng OIDC khi áp dụng.

### 7.5. Assertion hoặc token bị phát lại

Một assertion/token bị lộ có thể bị sử dụng lại trong thời hạn hiệu lực nếu ứng dụng không kiểm tra các điều kiện cần thiết. Với SAML, cần kiểm tra thời gian, recipient, audience, request correlation và cơ chế chống replay phù hợp. Với OIDC/OAuth, cần quản lý state, nonce, authorization code, PKCE, thời hạn và cơ chế sử dụng token.

### 7.6. Nhầm lẫn giữa ID Token và Access Token

ID Token dành cho client xác minh đăng nhập; access token dành cho resource server kiểm soát truy cập tài nguyên. Dùng sai loại token hoặc bỏ qua audience có thể khiến token được chấp nhận ở sai nơi.

### 7.7. Ánh xạ claim quá rộng

Nếu mọi group claim đều được chuyển thành role hoặc email được dùng làm định danh duy nhất, thay đổi ở IdP có thể cấp nhầm quyền hoặc liên kết nhầm tài khoản. Mapping cần allowlist, owner và kiểm thử khi claim thay đổi.

### 7.8. Liên kết tài khoản không an toàn

Khi người dùng liên kết tài khoản nội bộ với danh tính bên ngoài, chỉ so sánh email có thể dẫn đến account takeover nếu email không được xác minh hoặc được tái sử dụng. Cần dùng issuer và subject ổn định, xác minh quyền sở hữu tài khoản hiện tại và yêu cầu xác thực phù hợp trước khi hợp nhất.

### 7.9. Metadata hoặc khóa cũ

Metadata SAML, JWKS hoặc chứng thư có thể thay đổi. Nếu ứng dụng không cập nhật khóa đúng cách, có thể từ chối người dùng hợp lệ hoặc tiếp tục tin một khóa đã bị thu hồi. Cần quy trình rotation, thời gian chuyển tiếp và xác minh nguồn cập nhật.

### 7.10. IdP hoặc tài khoản quản trị IdP bị xâm phạm

IdP là điểm tin cậy có ảnh hưởng rộng. Kẻ tấn công kiểm soát tài khoản quản trị IdP có thể thay đổi policy MFA, thêm ứng dụng, chỉnh claims, đăng ký credential hoặc cấp quyền cho subject khác.

Do đó, tài khoản quản trị IdP cần xác thực mạnh, quyền tối thiểu, phê duyệt thay đổi, giám sát và phương án ứng phó riêng. Không nên coi việc dùng IdP tập trung là loại bỏ rủi ro danh tính; nó làm thay đổi nơi tập trung quyền và mức ảnh hưởng.

### 7.11. Provisioning bị lạm dụng hoặc không đồng bộ

Token SCIM bị lộ hoặc quyền provisioning quá rộng có thể cho phép tạo tài khoản, thêm nhóm, thay đổi thuộc tính hoặc vô hiệu hóa người dùng. Ngược lại, provisioning không cập nhật khi nhân viên rời tổ chức có thể để lại tài khoản mồ côi.

## 8. Thiết kế trust configuration an toàn

Một trust relationship cần được thiết kế theo nguyên tắc đặc quyền tối thiểu và xác minh tường minh.

### 8.1. Cấu hình phía IdP

- Chỉ đăng ký SP/RP, client ID và redirect URI cần thiết.
- Chọn đúng signing key và thuật toán được hỗ trợ.
- Chỉ phát hành claims cần thiết cho ứng dụng.
- Giới hạn nhóm hoặc tenant được phép truy cập.
- Yêu cầu MFA hoặc xác thực tăng cường cho hành động nhạy cảm.
- Bảo vệ tài khoản quản trị, recovery và quy trình thay đổi policy.
- Ghi log việc thêm ứng dụng, đổi credential, thay claims và thay policy.

### 8.2. Cấu hình phía SP/RP

- Chỉ tin issuer đã được cấu hình rõ ràng.
- Xác minh chữ ký theo khóa lấy từ nguồn tin cậy.
- Kiểm tra audience, recipient, thời hạn và request correlation.
- Chỉ chấp nhận thuật toán và loại token phù hợp.
- Ràng buộc redirect URI và callback.
- Kiểm tra state, nonce và PKCE theo luồng áp dụng.
- Ánh xạ subject bằng định danh ổn định.
- Ánh xạ claims sang quyền qua allowlist.
- Tạo session với thời hạn và cookie flags phù hợp.
- Không ghi token, assertion hoặc secret vào log.

### 8.3. Cấu hình cho workload federation

- Ràng buộc issuer, subject và audience theo workload cụ thể.
- Không dùng wildcard subject rộng nếu không có lý do được phê duyệt.
- Ánh xạ sang role chỉ có quyền cần thiết.
- Giới hạn thời hạn credential và khả năng đổi token.
- Theo dõi workload mới, thay đổi trust policy và hành vi sử dụng role.
- Thu hồi trust khi repository, pipeline, namespace hoặc workload không còn được phép.

## 9. Quản lý khóa, chứng thư và metadata

Federation phụ thuộc vào khóa xác minh và metadata. Cần quản lý chúng như tài sản bảo mật.

Các hoạt động cần có:

- Lưu metadata và cấu hình IdP/SP ở nguồn có kiểm soát phiên bản.
- Xác minh nguồn tải metadata và endpoint discovery.
- Theo dõi thời hạn chứng thư và khóa.
- Lập kế hoạch rotation trước khi khóa hết hạn.
- Hỗ trợ giai đoạn chuyển tiếp khi có nhiều khóa hợp lệ theo thiết kế.
- Loại bỏ khóa cũ sau khi xác minh không còn phụ thuộc.
- Có quy trình khẩn cấp khi khóa hoặc tài khoản IdP bị lộ.
- Ghi nhận ai phê duyệt và thực hiện thay đổi.

Không nên lấy khóa xác minh từ URL hoặc header do token không tin cậy tự khai báo. Khóa phải được lấy từ metadata hoặc JWKS của issuer đã được xác minh, theo chính sách endpoint và TLS phù hợp.

## 10. Inventory cho federation

Tổ chức cần lập danh mục các trust relationship để biết ứng dụng nào tin IdP nào, quyền gì được ánh xạ và ai chịu trách nhiệm.

### 10.1. Trường thông tin nên có

| Trường | Mục đích |
|---|---|
| Federation ID | Định danh quan hệ trust |
| IdP / issuer | Hệ thống phát hành danh tính |
| SP / RP / audience | Ứng dụng hoặc dịch vụ nhận |
| Protocol | SAML 2.0, OIDC hoặc workload federation |
| Client ID / SP entity ID | Định danh ứng dụng trong quan hệ |
| Endpoints | Authorization, token, metadata, ACS hoặc callback |
| Signing keys / certificates | Tham chiếu khóa và trạng thái rotation |
| Redirect URI / recipient | Địa chỉ callback được phép |
| Subject mapping | Quy tắc định danh người dùng hoặc workload |
| Claims / attributes | Thuộc tính được nhận và cách ánh xạ |
| Group / role mapping | Quy tắc chuyển nhóm thành quyền |
| Provisioning | JIT, SCIM hoặc quy trình thủ công |
| Session policy | Thời hạn, logout và thu hồi |
| Scope / trust condition | Phạm vi quyền và điều kiện chấp nhận |
| Owner | Nhóm chịu trách nhiệm hai phía |
| Lifecycle | Active, review, deprecated hoặc revoked |
| Last reviewed | Ngày rà soát và bằng chứng |

### 10.2. Ví dụ bản ghi federation

Ví dụ YAML minh họa:

~~~yaml
federation_id: FED-CUSTOMER-PORTAL-01
protocol: oidc
issuer: https://idp.example.com
relying_party:
  client_id: customer-portal
  audience: customer-portal
  redirect_uris:
    - https://portal.example.com/auth/callback
subject_mapping:
  key: issuer_and_sub
claims:
  accepted:
    - sub
    - email
    - groups
  role_mapping:
    customer-readers: customer:read
provisioning:
  method: scim
  default_role: customer:limited
session:
  max_age_minutes: 60
owner: identity-platform-team
status: active
last_reviewed: 2026-11-20
~~~

Giá trị chỉ mang tính minh họa. Inventory không chứa client secret, private key, access token hoặc refresh token.

### 10.3. Trust matrix

Với nhiều ứng dụng và IdP, có thể dùng ma trận để phát hiện quan hệ tin cậy không cần thiết:

| IdP / nguồn | Ứng dụng nhận | Subject được phép | Quyền được ánh xạ | Owner |
|---|---|---|---|---|
| Corporate IdP | Employee portal | Nhân viên đang hoạt động | Employee role theo nhóm | Identity team |
| Partner IdP A | Partner workspace | Thành viên đối tác A | Quyền theo workspace A | Partner platform |
| Cloud workload issuer | Reporting service | Workload đã xác minh | Chỉ đọc dataset được chỉ định | Data platform |

Ma trận cần được đối chiếu với cấu hình thực tế, không chỉ dựa vào tài liệu thiết kế.

## 11. Quy trình triển khai federation mới

Một quy trình có kiểm soát có thể gồm:

### Bước 1: Xác định mục đích và chủ thể

Ghi rõ ứng dụng hoặc workload cần federation, loại người dùng, dữ liệu và hành động được phép. Xác định tổ chức hoặc hệ thống nào là IdP có thẩm quyền.

### Bước 2: Đánh giá mức tin cậy

Xác minh danh tính tổ chức, chủ sở hữu IdP, quy trình quản trị, MFA, bảo vệ khóa, giám sát và khả năng ứng phó. Với đối tác, xác định trách nhiệm khi tài khoản hoặc IdP của họ bị xâm phạm.

### Bước 3: Chọn giao thức và luồng

Chọn SAML, OIDC hoặc workload federation phù hợp. Xác định luồng khởi tạo, callback, audience, issuer, scope và yêu cầu xác thực.

### Bước 4: Thiết lập trust tối thiểu

Đăng ký endpoint chính xác, khóa, redirect URI, subject condition và audience. Giới hạn claims, nhóm và role được chấp nhận.

### Bước 5: Thiết kế provisioning và deprovisioning

Quy định cách tạo tài khoản, thay đổi nhóm, khóa tài khoản và thu hồi session. Xác định xử lý khi IdP hoặc kênh provisioning không sẵn sàng.

### Bước 6: Kiểm thử bảo mật và nghiệp vụ

Kiểm tra token/assertion hợp lệ và không hợp lệ, sai issuer/audience, replay, claim thiếu, role mapping, tenant isolation, logout và thu hồi tài khoản.

### Bước 7: Triển khai có giám sát

Bắt đầu với nhóm người dùng hoặc workload giới hạn. Theo dõi lỗi xác thực, mapping quyền và sự kiện quản trị trước khi mở rộng.

### Bước 8: Ghi inventory và xác nhận owner

Lưu trust configuration, người phê duyệt, bằng chứng kiểm thử, thời điểm review và quy trình rotation.

## 12. Kiểm thử federation

Kiểm thử cần xác minh cả luồng thành công và điều kiện từ chối. Nên dùng tenant, tài khoản và workload thử nghiệm trong phạm vi được phê duyệt.

### 12.1. Ma trận kiểm thử cơ bản

| Hạng mục | Tình huống | Kết quả mong đợi |
|---|---|---|
| Issuer | Token/assertion từ issuer không được tin | Từ chối |
| Audience | Token dành cho ứng dụng khác | Từ chối |
| Signature | Chữ ký sai hoặc khóa không tin cậy | Từ chối |
| Algorithm | Thuật toán không được cho phép | Từ chối |
| Expiry | Token/assertion hết hạn | Từ chối |
| Not-before / clock | Thời gian chưa hợp lệ hoặc lệch ngoài ngưỡng | Từ chối theo chính sách |
| Nonce / state | Giá trị không khớp request đã tạo | Từ chối |
| Redirect URI | Callback không nằm trong danh sách đăng ký | Không chuyển response tới đích đó |
| Replay | Assertion hoặc authorization code đã dùng | Từ chối |
| Subject mapping | Subject từ issuer khác nhưng cùng email | Không tự động hợp nhất tài khoản |
| Claims | Claim không được phép hoặc sai kiểu | Bỏ qua hoặc từ chối theo chính sách |
| Group mapping | Nhóm không nằm trong allowlist | Không cấp quyền |
| Provisioning | Người dùng bị vô hiệu hóa ở nguồn | Tài khoản đích bị thu hồi theo SLA |
| Session | Logout hoặc thu hồi được yêu cầu | Session bị vô hiệu theo chính sách |
| Workload trust | Subject hoặc audience ngoài phạm vi | Không cấp credential |

### 12.2. Kiểm thử liên kết tài khoản

Kiểm tra các tình huống:

- Người dùng đã có tài khoản nội bộ đăng nhập lần đầu qua IdP.
- Email thay đổi nhưng subject ổn định.
- Cùng email xuất hiện ở hai issuer khác nhau.
- Tài khoản nội bộ đã bị khóa nhưng IdP vẫn xác thực thành công.
- Người dùng bị xóa rồi được tạo lại với định danh khác.
- Một người dùng có membership ở nhiều tenant.

Kết quả mong đợi là tài khoản được liên kết theo định danh và quy tắc có thẩm quyền, không tự động hợp nhất chỉ dựa vào chuỗi email.

### 12.3. Kiểm thử provisioning

Thử tạo, cập nhật, chuyển nhóm, vô hiệu hóa và xóa người dùng qua kênh provisioning. Xác minh token SCIM có quyền tối thiểu, thay đổi được ghi log và việc thu hồi hoàn tất ở ứng dụng, session, API key và tài nguyên liên quan.

## 13. Giám sát và ứng phó sự cố federation

Federation cần log ở cả IdP và SP/RP để nối được sự kiện xác thực với quyết định truy cập trong ứng dụng.

Các trường log hữu ích:

- Issuer và client/application ID.
- Subject đã được che hoặc định danh theo chính sách.
- Thời điểm xác thực và mức xác thực.
- Kết quả kiểm tra chữ ký, audience và thời hạn.
- Claims hoặc nhóm đã được ánh xạ ở dạng không nhạy cảm.
- Kết quả provisioning và thay đổi membership.
- Session được tạo, gia hạn, logout hoặc thu hồi.
- Người thực hiện thay đổi trust configuration.

Không ghi assertion XML đầy đủ, token, authorization code, client secret, private key hoặc dữ liệu cá nhân không cần thiết vào log. Log cần được bảo vệ khỏi sửa đổi và chỉ cấp cho người có nhiệm vụ.

### 13.1. Tín hiệu bất thường

- Số lượng lớn đăng nhập thất bại hoặc issuer không hợp lệ.
- Một client ID xuất hiện từ vị trí hoặc hành vi khác thường.
- Thay đổi bất ngờ về redirect URI, signing key, issuer hoặc claims.
- Một subject được cấp role đặc quyền mà không có thay đổi phê duyệt.
- Số lượng lớn tài khoản được tạo, cập nhật nhóm hoặc vô hiệu hóa qua SCIM.
- Workload mới nhận role cloud có phạm vi rộng.
- Token hoặc assertion được sử dụng lặp lại ngoài hành vi dự kiến.
- Một phiên bản ứng dụng hoặc IdP cũ tiếp tục phát hành credential.

### 13.2. Khi IdP hoặc trust bị xâm phạm

Khi có dấu hiệu IdP, tài khoản quản trị hoặc khóa ký bị xâm phạm:

1. Xác định issuer, ứng dụng, tenant và workload nằm trong trust bị ảnh hưởng.
2. Phối hợp với owner IdP để khóa tài khoản, thu hồi session hoặc dừng phát hành credential khi cần.
3. Thu hồi hoặc thay khóa theo quy trình khẩn cấp.
4. Tạm dừng trust hoặc giới hạn quyền bị ảnh hưởng nếu có thể làm an toàn.
5. Xác định assertion/token đã phát hành trong khoảng thời gian liên quan.
6. Thu hồi session, refresh token, API key và quyền được cấp từ federation theo khả năng hệ thống.
7. Rà soát thay đổi claims, group mapping, provisioning và role.
8. Điều tra hoạt động truy cập dữ liệu hoặc hành động đặc quyền.
9. Khôi phục trust từ cấu hình đã xác minh và kiểm thử trước khi mở lại.
10. Cập nhật inventory, bằng chứng và bài học sau sự cố.

Kế hoạch ứng phó cần được chuẩn bị trước vì một IdP có thể phục vụ nhiều ứng dụng. Việc thu hồi ở một bên không bảo đảm session hoặc credential ở mọi ứng dụng khác tự động mất hiệu lực.

## 14. Duy trì vòng đời federation

Trust relationship cần được rà soát khi có thay đổi và theo chu kỳ:

- Thêm hoặc xóa ứng dụng, tenant, đối tác hoặc workload.
- Thay đổi issuer, endpoint, redirect URI, audience hoặc client ID.
- Thay khóa, chứng thư, thuật toán hoặc metadata.
- Thay đổi claims, group mapping, role và provisioning.
- Thay đổi chính sách MFA, session lifetime hoặc logout.
- Thay đổi nhà cung cấp, tổ chức sở hữu hoặc hợp đồng.
- Ứng dụng ngừng hoạt động hoặc workload bị xóa.

Khi ngừng federation:

- Chặn luồng đăng nhập và provisioning.
- Thu hồi credential, khóa hoặc chứng thư dành riêng cho quan hệ đó.
- Vô hiệu session và tài khoản được cấp qua trust theo chính sách.
- Xóa mapping nhóm, role và endpoint không còn cần.
- Xác minh không còn route hoặc workload nào dựa vào trust cũ.
- Lưu bằng chứng đóng và cập nhật trạng thái inventory.

Một số chỉ số theo dõi:

- Tỷ lệ trust relationship có owner và ngày review.
- Số ứng dụng chấp nhận issuer hoặc audience không còn cần.
- Số trust có wildcard subject hoặc redirect URI quá rộng.
- Tỷ lệ người dùng được deprovision trong SLA.
- Số credential hoặc khóa quá hạn.
- Số role đặc quyền được cấp qua mapping federation.
- Thời gian thu hồi session sau khi tài khoản bị vô hiệu hóa.

## 15. Những sai lầm thường gặp

- **Tin cậy IdP theo tên nhà cung cấp:** không xác minh issuer, audience và cấu hình cụ thể của ứng dụng.
- **Nhầm OAuth với xác thực:** dùng access token thay cho ID Token hoặc bỏ qua mục đích token.
- **Chỉ kiểm tra chữ ký:** bỏ qua audience, issuer, thời hạn, nonce hoặc request correlation.
- **Dùng email làm định danh duy nhất:** dễ liên kết nhầm hoặc chiếm tài khoản khi email thay đổi/tái sử dụng.
- **Ánh xạ mọi group claim thành quyền:** cấp quyền vượt nhu cầu hoặc quyền quản trị ngoài ý muốn.
- **Redirect URI quá rộng:** tạo đường chuyển authorization response tới đích không mong muốn.
- **Không quản lý key rotation:** khóa cũ tiếp tục được tin hoặc khóa mới không được cập nhật đúng.
- **Coi SSO là authorization:** người dùng đăng nhập thành công nhưng vẫn cần kiểm tra quyền trên tài nguyên.
- **Không đồng bộ deprovisioning:** tài khoản ứng dụng và session còn hoạt động sau khi người dùng rời tổ chức.
- **SCIM token quá rộng:** kênh provisioning trở thành đường quản trị tài khoản.
- **Không có owner cho trust:** cấu hình tồn tại nhưng không ai chịu trách nhiệm review.
- **Không có kế hoạch ứng phó IdP:** một sự cố ở nguồn danh tính làm nhiều ứng dụng bị ảnh hưởng mà không thể thu hồi đồng bộ.

## 16. Checklist rà soát federation

Trước khi đưa trust relationship vào vận hành hoặc tiếp tục hỗ trợ, hãy kiểm tra:

- [ ] IdP, SP/RP và owner của hai phía được xác định.
- [ ] Giao thức và luồng khởi tạo được tài liệu hóa.
- [ ] Issuer, audience, recipient và endpoint được cấu hình chính xác.
- [ ] Chữ ký, thuật toán, khóa và metadata được xác minh từ nguồn tin cậy.
- [ ] Redirect URI và callback được giới hạn chính xác.
- [ ] State, nonce, PKCE hoặc request correlation được dùng theo luồng phù hợp.
- [ ] Subject được ánh xạ bằng định danh ổn định, có xét issuer.
- [ ] Claims được giới hạn và kiểm tra; group mapping dùng allowlist.
- [ ] Authentication được tách biệt với authorization và tenant checks.
- [ ] JIT/SCIM provisioning có quyền tối thiểu và deprovisioning được kiểm thử.
- [ ] Session, logout, token lifetime và thu hồi được xác định.
- [ ] Khóa và chứng thư có lịch rotation và quy trình khẩn cấp.
- [ ] Có log an toàn và cảnh báo thay đổi trust/role/provisioning.
- [ ] Có kiểm thử issuer, audience, signature, replay, claims và account linking.
- [ ] Inventory có owner, trạng thái, ngày review và bằng chứng.
- [ ] Có kế hoạch xử lý khi IdP hoặc trust bị xâm phạm.

## 17. Tự kiểm tra

1. Identity federation khác SSO và provisioning ở điểm nào?
2. Vì sao ứng dụng cần xác minh cả issuer và audience?
3. OIDC bổ sung điều gì trên nền OAuth 2.0?
4. Vì sao email không nên là khóa duy nhất để liên kết tài khoản?
5. Claims và group mapping có thể tạo ra rủi ro cấp quyền như thế nào?
6. Điều gì cần xảy ra khi một người dùng bị vô hiệu hóa ở IdP?
7. Vì sao một IdP bị xâm phạm có thể ảnh hưởng nhiều ứng dụng cùng lúc?

Identity federation tạo ra quan hệ tin cậy giữa các miền danh tính. Quản lý an toàn đòi hỏi xác minh đúng issuer, audience, chữ ký và luồng; giới hạn claims và quyền; đồng bộ provisioning và thu hồi; bảo vệ khóa, session và tài khoản quản trị; đồng thời duy trì inventory và giám sát thay đổi. Khi mỗi trust relationship có phạm vi rõ ràng và owner chịu trách nhiệm, tổ chức có thể dùng SSO và federation mà vẫn kiểm soát được identity attack surface.
