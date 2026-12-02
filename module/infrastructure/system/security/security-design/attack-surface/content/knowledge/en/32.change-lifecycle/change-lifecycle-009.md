# Retire domain: thu hồi domain an toàn trong vòng đời bề mặt tấn công

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích domain retirement và phân biệt việc ngừng sử dụng domain với để domain hết hạn hoặc mất quyền kiểm soát.
- Kiểm kê domain gốc, subdomain, DNS zone, chứng thư, dịch vụ, danh tính và tích hợp phụ thuộc.
- Nhận diện rủi ro domain takeover, dangling DNS, subdomain takeover, giả mạo email và chiếm quyền luồng xác thực.
- Lập kế hoạch ngừng dịch vụ, chuyển hướng, thu hồi bản ghi DNS và xử lý các phụ thuộc bên ngoài.
- Thực hiện quy trình phê duyệt, triển khai, kiểm chứng, rollback và lưu bằng chứng.
- Theo dõi domain sau khi retire để phát hiện tham chiếu còn sót, cấu hình tái xuất hiện hoặc nguy cơ bị bên khác đăng ký.

## 2. Retire domain là gì?

**Retire domain (thu hồi domain khỏi sử dụng)** là quá trình có kiểm soát nhằm kết thúc việc sử dụng một tên miền trong hoạt động của tổ chức, đồng thời xử lý các dịch vụ, bản ghi DNS, chứng thư, danh tính, tích hợp và tham chiếu phụ thuộc vào tên miền đó.

Domain có thể là tên miền gốc đã đăng ký, một subdomain được ủy quyền hoặc một tên miền chuyên dụng cho ứng dụng, email, API, chiến dịch hay môi trường. Việc ngừng một website không đồng nghĩa domain đã được retire: domain vẫn có thể được dùng cho email, đăng nhập SSO, API callback, xác minh quyền sở hữu, liên kết tài liệu hoặc dịch vụ của nhà cung cấp.

Retirement không chỉ là xóa bản ghi DNS. Một domain có thể tiếp tục được tham chiếu trong cấu hình của ứng dụng, hệ thống identity, CDN, cloud, certificate authority, SaaS, mobile app và hệ thống đối tác. Nếu xóa DNS hoặc bỏ đăng ký trước khi xử lý các phụ thuộc, tổ chức có thể gây gián đoạn hoặc tạo cơ hội cho người khác chiếm quyền domain.

Một quy trình retire an toàn phải trả lời:

- Domain và các subdomain nào thuộc phạm vi?
- Ai sở hữu domain, tài khoản registrar và DNS?
- Dịch vụ, người dùng, đối tác và dữ liệu nào còn phụ thuộc?
- Có cần chuyển hướng, duy trì đăng ký hoặc giữ domain phòng vệ không?
- Chứng thư, email, SSO, API, cookie và callback nào cần cập nhật?
- Bản ghi hoặc dịch vụ nào có thể bị dangling và bị chiếm quyền?
- Điều kiện nào cho phép ngừng phân giải, chuyển registrar hoặc kết thúc đăng ký?
- Bằng chứng nào chứng minh domain đã được retire an toàn?

### 2.1. Phân biệt các trạng thái domain

| Trạng thái | Ý nghĩa | Rủi ro hoặc yêu cầu |
|---|---|---|
| Active | Đang được sử dụng cho dịch vụ hoặc nghiệp vụ | Duy trì quyền kiểm soát, DNS, chứng thư và owner |
| Planned retirement | Đã có quyết định retire nhưng dịch vụ còn hoạt động | Lập inventory, kế hoạch phụ thuộc, ngày chuyển đổi và rollback |
| Decommissioning | Đang chuyển dịch vụ và gỡ tham chiếu | Kiểm soát thay đổi, xác minh từng phụ thuộc |
| Retired but retained | Không còn phục vụ nghiệp vụ nhưng tổ chức vẫn giữ đăng ký | Bảo vệ registrar, DNS và thông tin liên hệ; có thể redirect hoặc giữ vùng trống có kiểm soát |
| Released / expired | Tổ chức không còn giữ quyền đăng ký | Có nguy cơ bên khác đăng ký và sử dụng lại domain |
| Transferred | Quyền quản lý domain được chuyển cho chủ thể khác | Cần xác minh người nhận, phạm vi và thời điểm bàn giao |

**Retired but retained** thường an toàn hơn việc để một domain có giá trị hết hạn ngay lập tức. Quyết định giữ, chuyển giao hay giải phóng domain phải dựa trên rủi ro, yêu cầu pháp lý, hợp đồng và chiến lược thương hiệu.

### 2.2. Domain retirement và attack surface

Domain là một định danh công khai nối nhiều thành phần: DNS, web, email, API, chứng thư, identity provider, cloud resource và bên thứ ba. Khi domain không còn được quản lý nhưng các tham chiếu vẫn tồn tại, tổ chức có thể mất một phần ranh giới tin cậy.

Ví dụ:

- DNS CNAME trỏ tới dịch vụ SaaS đã bị xóa. Người khác có thể đăng ký lại dịch vụ đích và tiếp quản subdomain.
- Domain hết hạn trong khi địa chỉ email vẫn được dùng để khôi phục tài khoản.
- OAuth redirect URI hoặc SAML endpoint cũ vẫn được tin cậy.
- Chứng thư hoặc cấu hình CDN tiếp tục phục vụ hostname không còn owner.
- Tài liệu, ứng dụng mobile hoặc đối tác tiếp tục gửi người dùng tới domain cũ.

Vì vậy, retire domain là một thay đổi bề mặt tấn công cần được quản lý như một dự án decommissioning, không phải thao tác xóa DNS đơn lẻ.

## 3. Các rủi ro nếu retire không đúng cách

### 3.1. Domain expiration và domain takeover

Nếu tổ chức để domain hết hạn, người khác có thể đăng ký lại sau thời gian gia hạn hoặc chu kỳ giải phóng do registrar và registry quy định. Chủ thể mới có thể kiểm soát DNS và sử dụng tên miền cho mục đích khác.

Tác động có thể gồm:

- Nhận email gửi nhầm tới địa chỉ thuộc domain cũ.
- Tạo website giả mạo hoặc trang đăng nhập lừa đảo.
- Tiếp nhận liên kết khôi phục tài khoản hoặc xác minh email còn hoạt động.
- Phục vụ nội dung độc hại tại hostname cũ được người dùng tin cậy.
- Nhận callback, webhook hoặc redirect mà ứng dụng vẫn gửi tới.
- Tận dụng danh tiếng domain, liên kết cũ hoặc cấu hình tin cậy của đối tác.

Không nên dựa vào việc domain đã ngừng hoạt động hoặc không còn truy cập được để kết luận domain không còn giá trị bảo mật.

### 3.2. Dangling DNS và subdomain takeover

Một bản ghi DNS có thể trỏ tới tài nguyên bên ngoài đã bị xóa hoặc không còn thuộc quyền kiểm soát của tổ chức. Đây là **dangling DNS reference**. Nếu dịch vụ đích cho phép người khác tạo lại tài nguyên tương ứng, họ có thể chiếm quyền phục vụ nội dung dưới subdomain của tổ chức.

Các ví dụ thường gặp:

- CNAME tới custom hostname của SaaS đã bị xóa.
- CNAME tới website hosting, storage bucket hoặc app service không còn được sở hữu.
- Bản ghi trỏ tới CDN, load balancer hoặc endpoint cloud đã bị gỡ.
- Subdomain được ủy quyền tới nameserver hoặc DNS provider không còn quản lý.
- Bản ghi A/AAAA trỏ tới địa chỉ IP đã được nhà cung cấp tái cấp cho khách hàng khác.

Khi retire, cần xóa hoặc cập nhật bản ghi DNS trước khi tài nguyên đích được giải phóng cho bên khác. Thứ tự thay đổi phải được xác minh với nhà cung cấp để tránh tạo khoảng thời gian dangling.

### 3.3. Email spoofing và nhận email trái phép

Domain có thể vẫn được dùng trong địa chỉ email, hệ thống gửi thư hoặc quy trình khôi phục tài khoản dù website đã ngừng hoạt động.

Các vấn đề cần xem xét:

- MX record còn trỏ tới mail provider.
- SPF còn cho phép nền tảng gửi thư cũ.
- DKIM selector và khóa ký còn tồn tại.
- DMARC policy chưa phản ánh trạng thái cuối.
- Email alias, forwarding và mailbox dùng cho quản trị vẫn hoạt động.
- Tài khoản bên ngoài có thể được khôi phục qua email thuộc domain cũ.

Không xóa MX hoặc đổi DMARC một cách đột ngột nếu người dùng, đối tác hoặc hệ thống vẫn cần nhận thư trong giai đoạn chuyển tiếp. Cần di chuyển mailbox, alias và cơ chế recovery trước khi ngừng domain.

### 3.4. Danh tính, SSO và xác thực

Domain có thể được dùng làm định danh tổ chức hoặc endpoint trong:

- OpenID Connect issuer, redirect URI và logout URI.
- SAML entity ID, assertion consumer service URL và metadata.
- Email domain discovery và home realm discovery.
- SCIM provisioning, webhook và directory synchronization.
- OAuth application registration và trusted origin.
- Liên kết tài khoản, khôi phục mật khẩu và xác minh domain.
- Cookie domain attribute hoặc origin allowlist.

Nếu retire domain trước khi cập nhật các cấu hình này, người dùng có thể không đăng nhập được hoặc hệ thống vẫn tin cậy endpoint đã mất quyền kiểm soát.

### 3.5. Rủi ro vận hành và pháp lý

- Bookmark, tài liệu, QR code và liên kết email cũ không còn hoạt động.
- API client, đối tác hoặc webhook gặp lỗi.
- Chứng thư hết hạn hoặc bị thu hồi không đúng thứ tự.
- Dữ liệu audit và bằng chứng không còn truy xuất được.
- Tên miền bị sử dụng lại gây nhầm lẫn thương hiệu.
- Hợp đồng, quy định lưu trữ hoặc nghĩa vụ thông báo chưa được đáp ứng.

## 4. Kiểm kê domain và các phụ thuộc

### 4.1. Xác định phạm vi domain

Lập danh sách chính xác:

- Domain gốc và các biến thể có đăng ký riêng.
- Subdomain đang hoạt động và subdomain đã biết.
- DNS zone và zone delegation.
- Nameserver authoritative và DNS provider.
- Domain dùng cho web, email, API, identity, marketing, support hoặc môi trường thử nghiệm.
- Domain được đăng ký bởi công ty con, đơn vị mua lại hoặc nhà cung cấp.
- Domain được dùng trong môi trường development, staging và production.

Không chỉ dựa vào danh sách subdomain được tìm thấy công khai. Kết hợp registrar inventory, DNS zone export, CMDB, cấu hình IaC, certificate inventory, cloud inventory và xác nhận của owner.

### 4.2. Thuộc tính inventory cần ghi

| Trường | Nội dung |
|---|---|
| Domain ID | Định danh nội bộ ổn định |
| FQDN | Domain hoặc hostname đầy đủ |
| Parent zone | Zone cha hoặc domain gốc |
| Registrar | Nhà đăng ký domain |
| Registrant / legal owner | Chủ thể đăng ký theo hồ sơ |
| Registrar account owner | Nhóm quản lý tài khoản và quyền truy cập |
| DNS provider | Nhà cung cấp DNS authoritative |
| Nameservers | Danh sách nameserver hiện tại |
| DNSSEC | Trạng thái ký zone và DS tại registrar |
| Renewal date | Ngày gia hạn và trạng thái auto-renew |
| Business purpose | Mục đích nghiệp vụ |
| Service owner | Chủ sở hữu dịch vụ |
| Dependencies | Web, email, API, SSO, SaaS, cloud, partner |
| Exposure | Public, private, delegated hoặc unused |
| Data / identity impact | Dữ liệu, danh tính hoặc luồng xác thực liên quan |
| Retirement decision | Retain, transfer, redirect hoặc release |
| Evidence | Nguồn dữ liệu và thời điểm kiểm kê |

### 4.3. Khám phá phụ thuộc

Kiểm tra các nguồn sau:

- DNS A, AAAA, CNAME, MX, TXT, NS, SRV, CAA và các bản ghi liên quan.
- Certificate inventory, certificate transparency và cấu hình TLS.
- Web server, reverse proxy, CDN, WAF, load balancer và custom domain.
- OAuth/OIDC, SAML, SCIM, identity provider và ứng dụng SaaS.
- Email gateway, mailbox, alias, SPF, DKIM và DMARC.
- API gateway, webhook, callback, CORS và allowlist hostname.
- Mobile app, desktop client, package, SDK và cấu hình update.
- Tài liệu, trang trợ giúp, liên kết chiến dịch và QR code.
- Hợp đồng, tích hợp đối tác, DNS verification và dịch vụ hỗ trợ.
- Cloud resource, storage, hosting, static site và certificate binding.

Tìm kiếm cấu hình và log phải tuân theo quyền truy cập và chính sách bảo vệ dữ liệu. Không thu thập hoặc sao chép secret chỉ để chứng minh có tham chiếu domain.

### 4.4. Mẫu phụ thuộc domain

| Nhóm | Câu hỏi kiểm tra | Owner cần xác nhận |
|---|---|---|
| DNS | Bản ghi nào còn cần, bản ghi nào trỏ tới tài nguyên đã xóa? | DNS / Network |
| Web | Hostname nào còn phục vụ, redirect nào cần duy trì? | Application |
| Email | Mailbox, alias, MX và sender nào còn hoạt động? | Messaging / IT |
| Identity | Redirect URI, issuer, SAML, SCIM hoặc recovery nào còn dùng? | IAM |
| Certificates | Chứng thư nào gắn với domain và khi nào có thể thu hồi? | PKI / Platform |
| Cloud / SaaS | Custom domain hoặc resource binding nào còn tồn tại? | Cloud / Service owner |
| Partner | Đối tác nào cần cập nhật endpoint hoặc allowlist? | Integration owner |
| Legal / Brand | Có nghĩa vụ giữ domain, thông báo hoặc bảo vệ thương hiệu không? | Legal / Brand |

## 5. Điều kiện trước khi phê duyệt retirement

### 5.1. Có quyết định và owner rõ ràng

Trước khi thay đổi, phải xác định:

- Lý do retire và phạm vi domain.
- Chủ thể có thẩm quyền phê duyệt.
- Business owner và technical owner.
- Ngày ngừng dịch vụ và thời gian chuyển tiếp.
- Quyết định giữ đăng ký, chuyển giao hay giải phóng domain.
- Yêu cầu pháp lý, hợp đồng, thương hiệu và lưu trữ dữ liệu.
- Kế hoạch thông báo người dùng và đối tác.

Không tự ý retire domain chỉ vì không thấy traffic trong một khoảng thời gian ngắn. Một domain có thể chỉ được dùng cho khôi phục tài khoản, báo cáo định kỳ hoặc quy trình ít xảy ra.

### 5.2. Kiểm tra mức độ sử dụng

Kết hợp:

- DNS query logs.
- Web, proxy, CDN và WAF access logs.
- Email gateway và mail flow.
- API gateway, application tracing và webhook logs.
- Identity provider sign-in và federation logs.
- Certificate issuance và renewal history.
- Ticket, lịch triển khai và xác nhận từ owner.

Quan sát trong một khoảng thời gian đại diện cho chu kỳ nghiệp vụ. Một báo cáo cuối tháng hoặc job theo quý có thể không xuất hiện trong dữ liệu vài ngày.

### 5.3. Đánh giá rủi ro và tác động

Xác định hậu quả nếu domain ngừng phân giải hoặc bị người khác đăng ký:

- Người dùng có bị khóa khỏi dịch vụ không?
- Email khôi phục hoặc thông báo có bị thất lạc không?
- Đối tác có tiếp tục gửi dữ liệu tới endpoint cũ không?
- Có redirect URI hoặc trust relationship nào còn hiệu lực không?
- Có thể xảy ra domain takeover hoặc nhận nhầm email không?
- Dữ liệu, audit hoặc bằng chứng có cần giữ lại không?
- Có thể rollback trong thời gian nào và bằng cách nào?

### 5.4. Kế hoạch thay thế và thông báo

Nếu domain được thay bằng domain mới:

- Xác định hostname mới cho từng dịch vụ.
- Cập nhật tài liệu, ứng dụng, API client và tích hợp.
- Cập nhật DNS, chứng thư và cấu hình identity.
- Thông báo người dùng, đối tác và nhà cung cấp.
- Chạy song song hai domain trong thời gian chuyển tiếp khi phù hợp.
- Định nghĩa thời điểm ngừng domain cũ và cách xử lý request còn sót.

Không nên dùng wildcard redirect để chuyển mọi path hoặc query sang domain mới nếu chưa đánh giá open redirect, rò rỉ token và tương thích URL.

## 6. Quy trình retire domain theo từng giai đoạn

### 6.1. Giai đoạn 1 — Mở change và đóng băng phạm vi

- Tạo change record với domain, subdomain và zone chính xác.
- Ghi owner, approver, mục đích và ngày dự kiến.
- Đánh dấu các tài sản liên quan trong inventory.
- Tạm ngừng tạo tích hợp mới dùng domain cũ.
- Xác định các thay đổi song song có thể ảnh hưởng DNS hoặc registrar.
- Thiết lập kênh liên lạc và tiêu chí dừng.

Phạm vi phải rõ để tránh xóa nhầm domain đang được dùng chung bởi nhiều ứng dụng hoặc tổ chức.

### 6.2. Giai đoạn 2 — Chuyển dịch dịch vụ

- Triển khai hostname hoặc domain thay thế.
- Cập nhật cấu hình ứng dụng, API, client và tài liệu.
- Cập nhật OAuth/OIDC redirect URI, SAML metadata, SCIM và callback.
- Cập nhật email sender, MX, alias và recovery flow.
- Cập nhật custom domain trong CDN, cloud và SaaS.
- Phát hành chứng thư cho domain mới và xác minh TLS.
- Chạy kiểm thử end-to-end với các nhóm người dùng và đối tác đại diện.

Trong thời gian song song, domain cũ vẫn cần được bảo vệ và theo dõi. Không tháo DNS hoặc registrar control trước khi xác nhận các phụ thuộc đã chuyển.

### 6.3. Giai đoạn 3 — Quan sát và xử lý traffic còn sót

Theo dõi request và truy vấn còn tới domain cũ:

- DNS queries theo hostname và nguồn.
- HTTP requests, status code, path và user agent.
- Email tới mailbox hoặc MX cũ.
- API call, webhook và callback.
- OAuth/SAML request và sign-in failure.
- Certificate request hoặc TLS handshake.
- Traffic từ đối tác hoặc ứng dụng chưa cập nhật.

Phân loại request hợp lệ, bot, scan công khai và traffic không rõ nguồn. Liên hệ owner trước khi ngắt luồng có thể ảnh hưởng tới nghiệp vụ.

### 6.4. Giai đoạn 4 — Gỡ phụ thuộc và bản ghi DNS

Khi đã xác nhận dịch vụ chuyển xong:

- Gỡ bản ghi A/AAAA/CNAME không còn cần.
- Gỡ hoặc cập nhật MX, SPF, DKIM và DMARC theo kế hoạch email.
- Xóa TXT verification và token xác minh không còn sử dụng.
- Gỡ SRV, NS delegation và các record phục vụ dịch vụ cũ.
- Kiểm tra CAA, DNSSEC và DS record trước khi thay đổi zone hoặc nameserver.
- Xóa custom domain binding ở CDN, cloud, SaaS và hosting.
- Gỡ hostname khỏi reverse proxy, WAF, load balancer và API gateway.
- Xác minh không còn CNAME trỏ tới resource đã giải phóng.

DNS có cache và TTL. Thay đổi record không có hiệu lực đồng thời ở mọi resolver. Ghi lại TTL, thời điểm thay đổi, resolver kiểm chứng và thời gian chờ trước khi giải phóng tài nguyên đích.

### 6.5. Giai đoạn 5 — Xử lý chứng thư và TLS

- Lập danh sách chứng thư chứa domain và SAN liên quan.
- Xác định chứng thư còn dùng cho hostname khác hay không.
- Phát hành và kiểm thử chứng thư thay thế trước khi ngừng dịch vụ cũ.
- Thu hồi chứng thư không còn cần theo chính sách PKI.
- Xóa certificate binding khỏi load balancer, CDN, ingress và secret store.
- Kiểm tra CAA, ACME challenge record và quy trình gia hạn tự động.
- Lưu bằng chứng issuance, revocation và ngày kết thúc.

Không thu hồi chứng thư dùng chung nếu vẫn có hostname hợp lệ phụ thuộc vào nó. Chứng thư có nhiều SAN cần được đánh giá theo từng tên trước khi thu hồi.

### 6.6. Giai đoạn 6 — Xử lý identity và email

Đối với identity:

- Xóa redirect URI, logout URI và trusted origin cũ sau khi xác nhận migration.
- Cập nhật issuer, entity ID, ACS URL và SAML metadata khi cần.
- Cập nhật SCIM endpoint, provisioning và webhook.
- Rà soát email domain discovery, account recovery và domain verification.
- Kiểm tra cookie Domain attribute, CORS allowlist và session scope.
- Thu hồi trust hoặc integration cũ không còn cần thiết.

Đối với email:

- Di chuyển mailbox, alias, group và forwarding.
- Cập nhật sender domain và dịch vụ gửi thư.
- Xác minh SPF, DKIM và DMARC cho domain thay thế.
- Chuyển địa chỉ khôi phục tài khoản và thông báo hệ thống.
- Xác nhận không còn mailbox quản trị hoặc recovery phụ thuộc domain cũ.
- Duy trì kiểm soát domain trong suốt giai đoạn chuyển tiếp.

Không để domain cũ mất quyền kiểm soát trong khi vẫn có quy trình password reset, email verification hoặc account recovery gửi tới domain đó.

### 6.7. Giai đoạn 7 — Quyết định giữ, chuyển giao hay giải phóng

Ba lựa chọn chính:

| Lựa chọn | Khi phù hợp | Kiểm soát cần có |
|---|---|---|
| Retain | Domain có giá trị thương hiệu, an ninh, pháp lý hoặc cần redirect | Gia hạn, MFA, registrar lock, DNS tối thiểu và owner |
| Transfer | Domain được bàn giao cho tổ chức hoặc chủ thể khác theo thỏa thuận | Xác minh người nhận, hợp đồng, authorization code, thời điểm và biên bản |
| Release | Domain không còn cần và rủi ro tái sử dụng đã được chấp nhận | Phê duyệt rủi ro, xử lý toàn bộ phụ thuộc, thông báo và lưu bằng chứng |

Nếu giữ domain, tiếp tục bảo vệ tài khoản registrar, DNS provider, email liên hệ và phương thức khôi phục. Một domain không còn website vẫn là tài sản có giá trị và cần quản lý.

Nếu giải phóng domain, phải đánh giá nguy cơ người khác sử dụng tên miền cho phishing, nhận email hoặc giả mạo dịch vụ. Với domain có giá trị cao, tổ chức có thể cần giữ đăng ký hoặc áp dụng biện pháp bảo vệ thương hiệu theo quyết định có thẩm quyền.

### 6.8. Giai đoạn 8 — Đóng change và lưu bằng chứng

Chỉ đóng change khi:

- Owner xác nhận các dịch vụ đã chuyển hoặc ngừng.
- Phụ thuộc DNS, email, identity, certificate, cloud và partner đã được xử lý.
- Không còn dangling DNS record đã biết.
- Quyết định retain/transfer/release được phê duyệt.
- Kiểm thử sau thay đổi đạt tiêu chí.
- Rollback window đã kết thúc hoặc rủi ro còn lại được chấp nhận.
- Inventory, CMDB, tài liệu và runbook được cập nhật.
- Bằng chứng và người phê duyệt được lưu.

## 7. Các kiểm soát kỹ thuật quan trọng

### 7.1. DNS và DNSSEC

DNS là điểm thực thi trọng yếu trong domain retirement. Cần:

- Export zone trước khi thay đổi.
- Ghi lại TTL và các bản ghi quan trọng.
- Xác minh authoritative nameserver và registrar delegation.
- Kiểm tra DNSSEC signing và DS record.
- Không để DS tại registrar trỏ tới khóa của zone đã bị xóa hoặc thay đổi sai thứ tự.
- Xác minh CNAME, A, AAAA và NS delegation không còn trỏ tới tài nguyên ngoài quyền kiểm soát.
- Dùng nhiều resolver để kiểm tra trạng thái sau thay đổi.
- Theo dõi log và truy vấn tới hostname cũ.

Thay đổi DNSSEC sai thứ tự có thể khiến domain bị lỗi phân giải đối với resolver thực thi validation. Cần làm theo quy trình của DNS provider và kiểm tra DS/DNSKEY trước khi gỡ hoặc chuyển zone.

### 7.2. Chống dangling DNS và subdomain takeover

- Đối chiếu mọi CNAME với trạng thái resource đích.
- Xác nhận resource đã được gỡ hoặc custom domain binding đã bị xóa trước khi giải phóng hostname.
- Xóa record trỏ tới IP hoặc endpoint không còn thuộc quyền kiểm soát.
- Rà soát NS delegation và zone con.
- Không để wildcard record mở rộng phạm vi hostname không cần thiết.
- Quét định kỳ record mồ côi và custom domain binding.
- Duy trì quyền kiểm soát domain trong thời gian chờ nhà cung cấp xác nhận xóa binding.

Không nên chỉ kiểm tra hostname trả về lỗi HTTP hoặc NXDOMAIN rồi kết luận an toàn. Một số dịch vụ chỉ có thể bị chiếm sau khi tài nguyên đích được tạo lại. Cần kiểm tra trạng thái ownership ở phía nhà cung cấp.

### 7.3. HTTP redirect và HSTS

Nếu giữ domain cũ để redirect:

- Chỉ redirect hostname và path đã xác định.
- Dùng đích HTTPS thuộc quyền kiểm soát của tổ chức.
- Tránh chuyển tiếp query string chứa token, mã reset hoặc dữ liệu cá nhân.
- Chặn open redirect và không cho người dùng tự chọn URL đích.
- Kiểm tra canonical URL, cache, CDN và redirect chain.
- Duy trì chứng thư TLS hợp lệ trong thời gian redirect.
- Xem xét HSTS preload và thời gian cache của trình duyệt trước khi ngừng HTTPS.

Redirect không phải biện pháp thay thế cho việc cập nhật client và tài liệu. Nếu domain cũ được giữ chỉ để redirect, cần tiếp tục bảo vệ registrar và DNS như một tài sản production.

### 7.4. Cookie, CORS và browser trust

- Rà soát cookie có thuộc tính Domain rộng bao phủ domain cũ hay không.
- Thu hẹp cookie domain để không chia sẻ session ngoài phạm vi cần thiết.
- Xóa origin cũ khỏi CORS allowlist sau khi client chuyển đổi.
- Kiểm tra Content Security Policy, trusted origin và postMessage target.
- Cập nhật service worker, manifest, OAuth callback và browser storage.
- Kiểm tra cache và link cũ không giữ dữ liệu nhạy cảm.

Cookie hoặc origin trust còn sót có thể làm tăng tác động nếu domain cũ được đăng ký lại.

### 7.5. Registrar và bảo vệ quyền kiểm soát

Nếu domain được giữ hoặc chuyển giao:

- Bật MFA mạnh cho tài khoản registrar.
- Dùng email quản trị thuộc domain độc lập, đang được bảo vệ.
- Bật registrar lock hoặc transfer lock phù hợp.
- Giới hạn người có quyền đổi nameserver, registrant và transfer.
- Bật thông báo thay đổi và gia hạn.
- Kiểm tra recovery contact không phụ thuộc domain đang retire.
- Dùng quy trình phê duyệt hai người cho thay đổi quan trọng khi phù hợp.
- Lưu hồ sơ đăng ký và bằng chứng bàn giao.

Tránh dùng mailbox thuộc chính domain sắp retire làm kênh khôi phục duy nhất cho tài khoản registrar.

## 8. Kiểm thử và xác minh sau retirement

### 8.1. Kiểm thử chức năng

- Truy cập domain mới và xác nhận TLS, redirect, nội dung và chức năng.
- Kiểm tra đăng nhập, logout, recovery và federation.
- Kiểm tra API, webhook, callback và tích hợp đối tác.
- Kiểm tra gửi và nhận email trong giai đoạn chuyển đổi.
- Kiểm tra mobile app, desktop client và tài liệu.
- Kiểm tra link cũ và phản hồi theo chính sách đã định.
- Xác minh không có dữ liệu hoặc token bị chuyển tiếp ngoài dự kiến.

### 8.2. Kiểm thử DNS và tài nguyên

- Query các loại record trước và sau thay đổi.
- Xác nhận NS delegation và DNSSEC.
- Kiểm tra CNAME target còn được tổ chức kiểm soát hay không.
- Kiểm tra IP đích có còn thuộc tài sản được quản lý không.
- Xác nhận custom domain binding đã bị xóa ở SaaS, CDN và cloud.
- Kiểm tra không có wildcard hoặc record cũ làm lộ hostname ngoài ý muốn.

### 8.3. Theo dõi sau change

Trong thời gian giám sát sau triển khai:

- Theo dõi truy vấn DNS và request tới domain cũ.
- Theo dõi lỗi đăng nhập, email bounce và API callback.
- Kiểm tra alert từ certificate transparency và certificate issuance.
- Theo dõi thay đổi registrar, nameserver và DNS record.
- Tìm tham chiếu domain cũ trong log hoặc cấu hình được phép.
- Theo dõi domain mới có phát sinh lỗi hoặc bị giả mạo không.
- Ghi nhận ngoại lệ còn tồn tại và ngày review tiếp theo.

### 8.4. Tiêu chí thành công

Một domain chỉ được đánh dấu retired khi đáp ứng tiêu chí phù hợp với quyết định:

- Không còn dịch vụ nghiệp vụ phụ thuộc domain cũ, hoặc các phụ thuộc còn lại đã được phê duyệt.
- Không còn dangling record đã biết.
- Không còn luồng identity hoặc email recovery chưa xử lý.
- Chứng thư và binding được xử lý đúng phạm vi.
- Domain được giữ, chuyển giao hoặc giải phóng theo quyết định đã ghi.
- Kiểm thử và giám sát sau change đạt yêu cầu.
- Inventory và tài liệu được cập nhật.

## 9. Rollback và xử lý sự cố

### 9.1. Điều kiện rollback

Rollback cần được chuẩn bị trước nếu:

- Người dùng không thể đăng nhập hoặc khôi phục tài khoản.
- Email nghiệp vụ hoặc thông báo quan trọng bị gián đoạn.
- API, webhook hoặc đối tác không thể kết nối.
- Redirect sai hoặc tạo vòng lặp.
- DNSSEC hoặc DNS delegation khiến domain không phân giải.
- Dịch vụ mới chưa sẵn sàng hoặc chứng thư không hợp lệ.
- Có phụ thuộc quan trọng chưa được phát hiện.

### 9.2. Nguyên tắc rollback

- Chỉ khôi phục các record và cấu hình đã lưu, không tạo wildcard mở rộng.
- Giữ nguyên registrar control và domain registration trong rollback window.
- Khôi phục certificate binding và endpoint theo kế hoạch đã kiểm thử.
- Xác minh DNS propagation, TLS, identity và email sau rollback.
- Thông báo owner và người dùng bị ảnh hưởng.
- Ghi lại nguyên nhân, thời gian và quyết định.
- Không giải phóng domain hoặc tài nguyên đích khi rollback vẫn còn khả năng cần thiết.

Rollback DNS không phải lúc nào cũng tức thời vì resolver có thể cache record cũ. Kế hoạch cần xét TTL và thời gian propagation.

### 9.3. Nếu phát hiện takeover hoặc dangling resource

Nếu phát hiện hostname có thể bị bên khác chiếm:

1. Không thử đăng ký hoặc tạo resource đích ngoài quy trình ứng phó.
2. Xác định DNS record, provider và resource liên quan.
3. Bảo toàn DNS response, timestamp, certificate và log.
4. Chặn hoặc gỡ record nguy hiểm theo phê duyệt.
5. Liên hệ nhà cung cấp để xác minh ownership và xử lý resource.
6. Kiểm tra nội dung đã được phục vụ và dữ liệu có thể bị lộ.
7. Đánh giá cookie, token, OAuth callback, email và các trust relationship liên quan.
8. Chuyển incident response nếu có dấu hiệu phishing, credential theft hoặc dữ liệu bị truy cập.
9. Cập nhật inventory, playbook và biện pháp phòng ngừa.

## 10. Ví dụ thực tế: retire domain cũ sau khi đổi thương hiệu

Một tổ chức chuyển dịch vụ từ domain cũ sang domain mới. Website chính đã chuyển nhưng domain cũ còn được dùng bởi email support, một CNAME tới nền tảng SaaS, OAuth redirect URI và chứng thư trên CDN.

Nếu tổ chức chỉ xóa DNS và để domain hết hạn, có thể xảy ra:

- CNAME cũ trở thành dangling và bị chiếm.
- Email gửi tới support domain bị người khác nhận sau khi domain được đăng ký lại.
- Ứng dụng vẫn chuyển người dùng tới OAuth callback cũ.
- Người dùng truy cập bookmark cũ thấy nội dung do bên khác kiểm soát.

Kế hoạch xử lý:

1. Mở change record, xác định domain cũ, subdomain, owner và ngày retire.
2. Kiểm kê DNS, mail flow, identity provider, CDN, SaaS, certificate và đối tác.
3. Chuyển mailbox support và recovery sang domain mới.
4. Cập nhật OAuth redirect URI và kiểm thử login/logout.
5. Triển khai redirect HTTPS có giới hạn cho website cũ trong giai đoạn chuyển tiếp.
6. Xác minh và xóa custom domain binding ở SaaS trước khi gỡ CNAME.
7. Gỡ certificate binding không còn cần, giữ chứng thư dùng chung cho hostname còn hoạt động.
8. Theo dõi request, email và callback còn tới domain cũ.
9. Giữ đăng ký domain cũ theo quyết định bảo vệ thương hiệu, khóa registrar và duy trì DNS tối thiểu.
10. Đóng change sau khi owner xác nhận, kiểm thử đạt và bằng chứng được lưu.

Kết quả mong đợi là dịch vụ mới hoạt động, các phụ thuộc cũ được xử lý và domain cũ không bị bỏ mặc để trở thành đường tấn công.

## 11. Hồ sơ change và bằng chứng

### 11.1. Nội dung change record

Một change record nên bao gồm:

- Change ID, lý do và phạm vi domain.
- Danh sách domain, subdomain và DNS zone.
- Business owner, technical owner và approver.
- Inventory phụ thuộc và nguồn xác nhận.
- Quyết định retain, transfer, redirect hoặc release.
- Kế hoạch chuyển dịch và thông báo.
- Thứ tự thay đổi DNS, certificate, email, identity và cloud.
- Thời gian thực hiện, rollback window và tiêu chí dừng.
- Kết quả kiểm thử và giám sát.
- Ngoại lệ còn lại, người chấp nhận và ngày review.

### 11.2. Mẫu hồ sơ retirement

~~~yaml
domain_retirement:
  change_id: CHG-2026-009
  domain: example.org
  scope:
    subdomains:
      - www.example.org
      - support.example.org
      - auth.example.org
    dns_zone: example.org
  ownership:
    business_owner: web-platform
    technical_owner: dns-operations
    approver: security-change-board
  decision:
    disposition: retain
    reason: brand-protection
    review_date: 2027-11-28
  dependencies:
    web: migrated
    email: migrated
    identity: verified
    certificates: reviewed
    cloud_bindings: removed
    partner_callbacks: confirmed
  validation:
    dangling_dns: none_known
    rollback_test: passed
    post_change_monitoring: active
  status: pending_final_approval
~~~

Đây là ví dụ cấu trúc minh họa. Giá trị, trường và trạng thái phải được điều chỉnh theo quy trình change management của tổ chức. Không đưa thông tin đăng nhập, authorization code hoặc private key vào change record.

### 11.3. Bằng chứng cần lưu

- DNS zone export trước và sau thay đổi.
- Registrar và nameserver state.
- Danh sách phụ thuộc và xác nhận owner.
- Certificate inventory và trạng thái thu hồi.
- Kết quả kiểm thử web, email, identity và API.
- Log giám sát sau change.
- Biên bản transfer hoặc quyết định retain/release.
- Approval, rollback và ngoại lệ.
- Inventory và tài liệu đã cập nhật.

## 12. Checklist retire domain

- [ ] Domain, subdomain, zone và registrar owner được xác định.
- [ ] Có change record, approver, business owner và technical owner.
- [ ] Đã kiểm tra mức sử dụng qua DNS, web, email, identity và API logs.
- [ ] Đã kiểm kê phụ thuộc cloud, SaaS, CDN, certificate và đối tác.
- [ ] Đã xác định domain thay thế hoặc quyết định giữ/chuyển/gỡ.
- [ ] Người dùng, đối tác và nhà cung cấp được thông báo khi cần.
- [ ] Email, mailbox, alias và recovery flow đã được xử lý.
- [ ] OAuth, OIDC, SAML, SCIM, callback và trusted origin đã được cập nhật.
- [ ] CNAME, A/AAAA, NS delegation và record trỏ tới resource đã giải phóng được rà soát.
- [ ] DNSSEC và DS record được thay đổi đúng thứ tự.
- [ ] Certificate và binding được xử lý theo phạm vi SAN.
- [ ] Redirect, HSTS, cookie và CORS đã được đánh giá.
- [ ] Registrar account có MFA, lock và recovery contact độc lập.
- [ ] Quyết định retain, transfer hoặc release có phê duyệt.
- [ ] Kiểm thử sau change và rollback đạt tiêu chí.
- [ ] Không còn dangling DNS đã biết.
- [ ] Inventory, tài liệu, evidence và lịch review được cập nhật.
- [ ] Monitoring sau retirement có owner và thời hạn rõ.

## 13. Bài tập tự kiểm tra

**Bài tập 1 — CNAME tới SaaS đã ngừng**

Một subdomain có CNAME trỏ tới dịch vụ SaaS mà tổ chức đã xóa. Hãy xác định thứ tự xử lý để tránh subdomain takeover.

**Gợi ý:** xác minh hostname và resource owner, kiểm tra trạng thái custom domain ở nhà cung cấp, gỡ binding hoặc resource theo quy trình, sau đó xóa CNAME và xác minh từ nhiều resolver. Không để record trỏ tới resource có thể được người khác tạo lại.

**Bài tập 2 — Domain cũ vẫn dùng cho khôi phục tài khoản**

Website đã chuyển domain nhưng email khôi phục tài khoản vẫn gửi tới domain cũ. Hãy liệt kê các bước cần hoàn thành trước khi domain được giải phóng.

**Gợi ý:** chuyển mailbox và địa chỉ recovery, xác minh người dùng, cập nhật identity provider và dịch vụ gửi thư, theo dõi bounce, kiểm thử quy trình khôi phục rồi mới đánh giá việc giải phóng domain.

**Bài tập 3 — Quyết định retain hay release**

Một domain chiến dịch đã ngừng hoạt động nhưng còn nhiều liên kết công khai và được dùng trong tài liệu cũ. Hãy xây dựng tiêu chí quyết định giữ, redirect, chuyển giao hoặc giải phóng.

**Gợi ý:** đánh giá thương hiệu, phishing, traffic còn sót, email, chứng thư, legal retention, chi phí duy trì, rủi ro tái đăng ký và khả năng chuyển hướng an toàn. Ghi owner, approver và ngày review.

## 14. Kết luận

Retire domain là quá trình kết thúc một định danh Internet có kiểm soát, không đơn thuần là xóa DNS hoặc để domain hết hạn. Tổ chức cần kiểm kê domain và mọi phụ thuộc, chuyển dịch vụ, xử lý email và identity, gỡ dangling DNS, quản lý chứng thư, bảo vệ registrar và quyết định rõ việc giữ, chuyển giao hay giải phóng. Kiểm thử, rollback, giám sát sau change và bằng chứng đầy đủ giúp tránh gián đoạn nghiệp vụ, domain takeover và các đường tấn công còn sót lại.
