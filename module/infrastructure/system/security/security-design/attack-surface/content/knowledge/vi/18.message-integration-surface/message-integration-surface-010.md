# Email integration: bảo vệ luồng gửi, nhận và xử lý email

Email integration là cách một ứng dụng kết nối với hệ thống email để gửi thông báo, nhận thư, xử lý phản hồi hoặc đồng bộ hộp thư. Ứng dụng có thể gửi email qua SMTP relay hoặc API của nhà cung cấp, nhận email qua MX/inbound gateway, xử lý sự kiện delivery/bounce qua webhook và truy cập mailbox bằng OAuth hoặc API như Microsoft Graph hay Gmail API. Những kết nối này giúp hỗ trợ đăng ký tài khoản, xác minh địa chỉ, đặt lại mật khẩu, thông báo giao dịch, hóa đơn, cảnh báo bảo mật, ticket support và trao đổi dữ liệu với đối tác.

Email integration mở rộng **message và integration attack surface** vì nó kết nối ứng dụng với một hệ sinh thái bên ngoài có nhiều ranh giới tin cậy: DNS, mail transfer agent, mailbox provider, identity provider, SMTP/API credential, webhook, nội dung MIME, tệp đính kèm và người nhận. Một cấu hình sai có thể cho phép giả mạo người gửi, gửi thư hàng loạt, lộ dữ liệu giữa tenant, chiếm quyền mailbox, chèn header, xử lý attachment độc hại hoặc dùng email làm đường vòng cho xác thực tài khoản.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, cần kiểm kê cả luồng outbound và inbound, identity được dùng để gửi/đọc thư, domain và DNS authentication, API/SMTP credential, template, webhook, mailbox scope, dữ liệu đi qua nhà cung cấp và cơ chế audit. Mục tiêu là xác định ai có thể gửi thư dưới danh nghĩa tổ chức, ứng dụng nào được phép đọc mailbox, email nào được tin cậy để kích hoạt hành động và cách xử lý nội dung không tin cậy trước khi nó đi vào hệ thống.

## 1. Email integration gồm những thành phần nào?

Email không chỉ là một API gửi thông báo. Một tích hợp hoàn chỉnh có thể gồm nhiều thành phần:

| Thành phần | Vai trò | Điểm cần bảo vệ |
|---|---|---|
| Application mailer | Tạo nội dung và yêu cầu gửi thư | Recipient authorization, template, dữ liệu nhạy cảm và rate limit |
| SMTP submission/relay | Nhận thư từ ứng dụng rồi chuyển tiếp | TLS, authentication, relay restriction và credential |
| Email provider API | Gửi thư hoặc thao tác mailbox qua HTTPS API | OAuth scope, API key, token, tenant và permission |
| Mail transfer agent (MTA) | Chuyển thư giữa các mail server | DNS/MX, TLS, relay policy, queue và abuse control |
| DNS records | Công bố MX, SPF, DKIM, DMARC và policy liên quan | Domain ownership, record integrity, alignment và key rotation |
| Inbound gateway/parser | Nhận và phân tích email đến | MIME parser, sender trust, attachment và resource limits |
| Webhook/event endpoint | Nhận delivery, bounce, complaint hoặc inbound event | Signature, replay, authorization và idempotency |
| Mailbox/API connector | Đọc, tìm kiếm hoặc gửi thư từ mailbox | OAuth consent, delegated/app permission và mailbox scope |
| Template/rendering engine | Tạo HTML/text từ dữ liệu nghiệp vụ | Contextual escaping, template injection và URL validation |
| Attachment processor | Quét, chuyển đổi hoặc lưu file đính kèm | Malware, MIME spoofing, archive bomb và sandbox |
| Audit/analytics | Theo dõi gửi/nhận, delivery và lỗi | PII, token, recipient visibility và retention |

Một hệ thống có thể dùng nhiều nhà cung cấp: một dịch vụ gửi transactional email, một Microsoft 365 hoặc Google Workspace cho mailbox nhân viên, một inbound parser cho support và một webhook platform cho delivery event. Inventory cần nối các thành phần này theo domain, tenant, identity và data flow.

## 2. Luồng outbound và inbound

### 2.1. Luồng gửi email

Một luồng outbound thường diễn ra như sau:

1. User hoặc backend tạo yêu cầu nghiệp vụ, ví dụ gửi hóa đơn hoặc email xác minh.
2. Ứng dụng xác thực caller và xác định người nhận được phép.
3. Mailer lấy template, dữ liệu đã được kiểm tra và sender identity được cấu hình.
4. Ứng dụng gọi SMTP submission hoặc email provider API bằng credential riêng.
5. Provider/MTA xác thực domain, xếp hàng và chuyển thư đến MX của người nhận.
6. Hệ thống nhận thư đánh giá SPF, DKIM, DMARC và các tín hiệu reputation/anti-abuse khác.
7. Provider phát sự kiện delivery, bounce, complaint hoặc suppression qua webhook/event stream.
8. Ứng dụng cập nhật trạng thái gửi và audit record.

~~~mermaid
flowchart LR
    User["User / business event"] --> App["Application mailer"]
    App --> Auth["Authorization + recipient policy"]
    Auth --> Template["Template + safe rendering"]
    Template --> Provider["SMTP relay / Email API"]
    Provider --> DNS["SPF / DKIM / DMARC"]
    DNS --> MTA["Internet mail transfer"]
    MTA --> Recipient["Recipient MX / mailbox"]
    Provider --> Events["Delivery / bounce / complaint"]
    Events --> Hook["Signed webhook"]
    Hook --> App
    App --> Audit["Audit + suppression state"]
~~~

Điểm quan trọng là ứng dụng phải kiểm soát ai có thể yêu cầu gửi thư, gửi từ domain/address nào và đến recipient nào. Một API gửi email không nên trở thành relay mở cho mọi caller.

### 2.2. Luồng nhận email

Một luồng inbound thường gồm:

1. Sender gửi thư đến domain hoặc địa chỉ được tổ chức công bố.
2. DNS MX định tuyến thư đến mail provider hoặc inbound gateway.
3. Gateway nhận kết nối, kiểm tra protocol, reputation và các lớp chống spam/malware.
4. Provider chuyển nội dung đến webhook, queue, mailbox hoặc storage.
5. Ứng dụng xác minh event/request, parse header và MIME, sau đó phân loại nội dung.
6. Attachment hoặc URL được xử lý trong pipeline cách ly, quét và giới hạn tài nguyên.
7. Ứng dụng chỉ thực hiện hành động nghiệp vụ sau khi xác minh sender, recipient, token và authorization theo yêu cầu.

~~~mermaid
flowchart TD
    Sender["External sender"] --> MX["MX / inbound mail gateway"]
    MX --> Filter["Spam, malware and protocol checks"]
    Filter --> Route["Mailbox / inbound route / queue"]
    Route --> Webhook["Authenticated event or webhook"]
    Webhook --> Verify["Signature, timestamp, replay check"]
    Verify --> Parse["MIME and header parser"]
    Parse --> Quarantine["Quarantine attachments / untrusted content"]
    Quarantine --> Scan["Scan, validate and classify"]
    Scan --> App["Application workflow"]
    App --> Audit["Audit, retention and response"]
~~~

Không coi email đến là một lệnh đáng tin chỉ vì nó được gửi đến địa chỉ nội bộ hoặc có From trông giống địa chỉ nhân viên. Email là dữ liệu đầu vào do bên ngoài kiểm soát; cần xác minh danh tính và quyền theo ngữ cảnh nghiệp vụ.

## 3. Kiểm kê email integration attack surface

Inventory nên bao gồm domain, sender, mailbox, connector, credential, webhook, template và nơi dữ liệu được chuyển đến.

| Trường | Nội dung cần ghi |
|---|---|
| Integration ID | Định danh tích hợp email |
| Business purpose | Transactional, marketing, support, alert, mailbox sync hoặc inbound processing |
| Owner | Business owner, technical owner và nhóm vận hành |
| Provider | SMTP relay, cloud email API, mailbox provider hoặc inbound gateway |
| Domain/subdomain | Domain gửi, nhận, tracking và bounce |
| Sender identity | From, Reply-To, Return-Path và display name được phép |
| Direction | Outbound, inbound hoặc hai chiều |
| Entry points | API route, job, queue, mailbox, MX, webhook và connector |
| Identity/auth | SMTP account, OAuth app, service principal, API key hoặc workload identity |
| Permission/scope | Mail.Send, Mail.Read, mailbox scope hoặc SMTP permission tương ứng |
| Recipient policy | Allowlist, tenant mapping, suppression và external recipient rules |
| DNS authentication | SPF, DKIM selector, DMARC policy, MTA-STS/TLS reporting nếu dùng |
| Template/content | Template owner, rendering engine, variables và HTML policy |
| Attachment handling | File type, size limit, quarantine, scan và storage |
| Webhook security | Signature, timestamp, replay protection, endpoint auth và retry |
| Data classification | PII, invoice, reset token, support content và attachment |
| Logging/retention | Message ID, event, recipient visibility, redaction và retention |
| Network path | Egress, proxy, provider endpoint, inbound source và private connectivity |
| Lifecycle | Credential rotation, app consent review, domain/key rotation và decommission |
| Evidence | DNS snapshot, provider config, permission review, test result và ngày xác minh |

Không lưu API key, OAuth refresh token, SMTP password, signed webhook secret hoặc nội dung email thật vào inventory. Chỉ lưu credential reference, key ID, scope, owner, trạng thái và vị trí secret manager.

### 3.1. Nguồn phát hiện

- DNS zone và registrar/domain management.
- Cloud email provider, SMTP relay và mailbox administration portal.
- OAuth app registrations, enterprise applications và consent grants.
- Repository, IaC, CI/CD variables, secret manager và environment configuration.
- API gateway, backend route, scheduled job, queue và worker.
- MX/inbound routing, mailbox forwarding rule và transport rule.
- Webhook subscriptions, event destination và retry configuration.
- Email template repository, CMS và localization content.
- SIEM, message trace, delivery log, bounce/complaint report và audit.
- Vendor contract, data processing agreement và provider integration inventory.

Chỉ kiểm tra ứng dụng code là chưa đủ. Domain có thể có SPF/DKIM/DMARC cũ, mailbox có thể có forwarding rule, OAuth app có thể giữ quyền lâu dài và nhà cung cấp có thể tiếp tục gửi webhook đến endpoint không còn được sở hữu.

## 4. Sender identity và domain alignment

Email có nhiều trường nhận diện người gửi. Các trường thường gặp:

- **From:** địa chỉ hiển thị cho người nhận và thường được dùng để hiển thị sender.
- **Reply-To:** địa chỉ nhận phản hồi; có thể khác From.
- **Return-Path/envelope sender:** địa chỉ dùng cho SMTP bounce handling.
- **Display name:** tên hiển thị, có thể bị giả mạo hoặc gây nhầm lẫn.
- **DKIM signing domain (d=):** domain dùng để ký nội dung/header bằng DKIM.
- **HELO/EHLO identity:** tên máy chủ được SMTP client công bố khi bắt đầu phiên.

Không phải tất cả các trường đều được người nhận nhìn thấy hoặc có cùng ý nghĩa xác thực. Kẻ tấn công có thể dùng display name giống lãnh đạo, From giống thương hiệu hoặc Reply-To trỏ đến hộp thư khác. Cần thiết kế sender identity rõ ràng và không coi tên hiển thị là bằng chứng xác thực.

### 4.1. Tách domain theo mục đích

Có thể dùng subdomain riêng cho transactional, marketing, support và internal notification, ví dụ:

- transactional.example.com
- news.example.com
- support.example.com
- alerts.example.com

Tách domain/subdomain có thể giúp quản lý reputation, sender policy và luồng xử lý độc lập. Tuy nhiên, cần tránh tạo quá nhiều domain không có owner hoặc không được giám sát. Cần thống nhất From, Return-Path, DKIM signing domain và DMARC alignment cho từng luồng.

### 4.2. SPF

Sender Policy Framework (SPF) công bố trong DNS các máy chủ hoặc dịch vụ được phép gửi thư dùng envelope sender domain. Mail receiver có thể kiểm tra IP gửi có nằm trong policy SPF của domain đó hay không.

Các nguyên tắc:

- Chỉ khai báo provider và server thực sự được phép gửi.
- Xác minh mọi nguồn gửi hợp lệ: transactional provider, mailbox platform, CRM, ticketing và hệ thống legacy.
- Tránh nhiều SPF TXT record cho cùng một domain; cần hợp nhất theo quy tắc SPF.
- Theo dõi giới hạn DNS lookup của SPF (10 lookup-triggering terms theo chuẩn) và tránh chuỗi include quá sâu.
- Không dùng policy quá rộng như cho phép mọi IP nếu không có lý do.
- Chọn cơ chế kết thúc phù hợp; hiểu khác biệt giữa -all, ~all và ?all.
- Rà soát record sau khi thêm/bỏ provider.

SPF xác thực envelope sender domain, không trực tiếp chứng minh địa chỉ From hiển thị là hợp lệ. DMARC dùng alignment để liên kết kết quả SPF/DKIM với From domain.

### 4.3. DKIM

DomainKeys Identified Mail (DKIM) cho phép hệ thống gửi ký một phần header và body bằng private key; người nhận dùng public key công bố trong DNS để xác minh chữ ký. DKIM giúp kiểm tra thư có được ký bởi domain tương ứng và nội dung đã ký có bị thay đổi trên đường truyền hay không.

Kiểm soát:

- Bảo vệ private signing key trong provider hoặc secret/key management phù hợp.
- Dùng selector riêng và có quy trình rotate key.
- Theo dõi DNS record và selector đang được provider sử dụng.
- Giới hạn ai có thể thay đổi DKIM configuration và DNS.
- Xác minh signing domain phù hợp với domain tổ chức.
- Không coi DKIM pass là bằng chứng nội dung email an toàn hoặc sender là người cụ thể.

Một thư có DKIM hợp lệ vẫn có thể là thư lừa đảo từ một domain hợp lệ bị chiếm quyền. DKIM xác minh chữ ký domain, không xác minh ý định hoặc độ tin cậy của nội dung.

### 4.4. DMARC

Domain-based Message Authentication, Reporting and Conformance (DMARC) liên kết kết quả SPF/DKIM với domain trong From header thông qua alignment. DMARC cho phép domain owner công bố policy xử lý thư không đạt alignment và nhận báo cáo.

Các policy thường gặp:

| Policy | Ý nghĩa |
|---|---|
| p=none | Thu thập báo cáo/quan sát, không yêu cầu receiver quarantine hoặc reject theo DMARC policy |
| p=quarantine | Yêu cầu receiver xử lý thư fail DMARC theo hướng nghi ngờ, thường đưa vào spam/quarantine |
| p=reject | Yêu cầu receiver từ chối thư fail DMARC theo policy |

Triển khai thường theo giai đoạn: bắt đầu bằng quan sát, xác định mọi nguồn gửi hợp lệ, sửa alignment rồi tăng dần policy. Có thể dùng pct để rollout theo tỷ lệ nếu phù hợp với receiver/provider. Không chuyển sang reject trước khi xác minh các hệ thống gửi hợp lệ, nếu không thư nghiệp vụ có thể bị từ chối.

DMARC aggregate report giúp phát hiện nguồn gửi không mong muốn và cấu hình sai. Báo cáo có thể chứa thông tin về hạ tầng gửi và recipient domain; cần quản lý nơi nhận, retention và quyền truy cập. Forensic/failure report nếu sử dụng có thể chứa dữ liệu nhạy cảm hơn, vì vậy cần đánh giá privacy và provider support.

### 4.5. SPF, DKIM và DMARC bổ trợ nhau

| Cơ chế | Điều được kiểm tra | Không chứng minh |
|---|---|---|
| SPF | IP gửi được phép cho envelope sender domain | From hiển thị là thật hoặc nội dung an toàn |
| DKIM | Chữ ký domain hợp lệ và phần nội dung/header đã ký không bị thay đổi | Người gửi cụ thể là người thật hoặc tài khoản không bị chiếm |
| DMARC | SPF hoặc DKIM đạt alignment với From domain theo policy | Email không chứa phishing, malware hoặc nội dung độc hại |

Không cơ chế nào thay thế xác thực người dùng trong ứng dụng hoặc xác minh yêu cầu nhạy cảm qua kênh độc lập.

## 5. SMTP submission và relay security

Ứng dụng có thể gửi thư qua SMTP submission đến provider. Cần phân biệt SMTP server nhận thư từ Internet (MTA-to-MTA) với SMTP submission nhận thư từ ứng dụng hoặc user. Submission thường yêu cầu xác thực và policy gửi riêng.

### 5.1. TLS và xác thực

- Dùng TLS khi gửi credential và nội dung email qua SMTP.
- Xác minh certificate chain và hostname của SMTP server.
- Dùng cổng submission được provider chỉ định, thường là 587 với STARTTLS hoặc 465 với implicit TLS; xác minh tài liệu provider.
- Không hạ cấp âm thầm sang plaintext khi TLS handshake thất bại.
- Dùng credential riêng theo ứng dụng/environment.
- Không chia sẻ mailbox password của nhân viên cho backend.
- Ưu tiên OAuth hoặc cơ chế credential ngắn hạn nếu provider hỗ trợ.
- Rotate/revoke credential và theo dõi last-used.

STARTTLS là bước nâng cấp kết nối SMTP lên TLS; client cần xác minh TLS thực sự được thiết lập. Việc chỉ gửi lệnh STARTTLS mà không kiểm tra kết quả hoặc chấp nhận certificate không tin cậy có thể làm lộ credential/nội dung.

### 5.2. Ngăn open relay

Open relay là SMTP server cho phép bên ngoài gửi thư qua server đến người nhận không được phép mà không có xác thực hoặc policy phù hợp. Một relay mở có thể bị lạm dụng để phát spam, phishing, malware và làm hỏng reputation domain/IP.

Kiểm soát:

- Chỉ cho phép relay từ identity, network hoặc client được xác thực.
- Không cho anonymous client relay đến domain bên thứ ba.
- Phân biệt domain local/authorized recipient và external recipient.
- Giới hạn recipient count, message size, rate và concurrency.
- Theo dõi queue, deferred message, failed auth và outbound volume.
- Tắt relay/service không cần và giới hạn listener trên interface phù hợp.
- Không dựa duy nhất vào IP allowlist nếu client có thể bị xâm phạm hoặc IP dùng chung.

### 5.3. Envelope sender và recipient

SMTP envelope sender/recipient điều khiển định tuyến và bounce handling, còn From/To/Cc/Bcc là header trong nội dung thư. Cần bảo đảm ứng dụng không cho caller tùy ý đặt envelope sender hoặc sử dụng domain không thuộc quyền quản lý. Bcc phải được xử lý cẩn thận vì lộ Bcc trong log hoặc header có thể tiết lộ người nhận ẩn.

Không cho phép user gửi email từ địa chỉ của người khác chỉ bằng cách truyền chuỗi From. Sender identity phải được ánh xạ đến domain/address được provider cho phép và quyền của caller.

## 6. Email provider API và OAuth

Provider API thường dùng HTTPS với API key, OAuth access token hoặc service principal. Mailbox API như Microsoft Graph/Gmail API có thể cho phép đọc, tìm kiếm, gửi, sửa hoặc xóa thư. Quyền cần được giới hạn theo đúng tác vụ.

### 6.1. Phân biệt delegated và application permission

- **Delegated permission:** ứng dụng thao tác trong ngữ cảnh user đã đăng nhập và consent, thường bị giới hạn theo quyền user và scope được cấp.
- **Application permission:** ứng dụng chạy không cần user đang đăng nhập, thường có thể truy cập rộng hơn theo tenant/admin consent và policy của provider.

Application permission có thể cần cho service gửi thư tự động hoặc xử lý mailbox chung, nhưng blast radius lớn nếu credential bị lộ. Cần giới hạn mailbox, resource và operation bằng cơ chế provider hỗ trợ; không mặc định cấp quyền đọc tất cả mailbox nếu chỉ cần gửi từ một mailbox dịch vụ.

### 6.2. OAuth scope và consent

Review các scope như send mail, read mail, read/write mailbox, offline access, contacts hoặc directory access. Tên scope cụ thể khác nhau giữa provider. Cần:

- Chỉ yêu cầu scope cần thiết.
- Tách app gửi thư khỏi app đọc mailbox nếu chức năng khác nhau.
- Ưu tiên delegated access khi nghiệp vụ cho phép.
- Với application permission, giới hạn mailbox scope bằng policy phù hợp của provider.
- Review admin consent và user consent.
- Bảo vệ client secret/certificate và refresh token.
- Theo dõi app registration, owner, redirect URI và credential expiry.
- Thu hồi consent và credential khi tích hợp không còn sử dụng.

Không coi access token ngắn hạn là vô hại nếu refresh token hoặc app credential có thể tạo token mới. Bảo vệ toàn bộ chuỗi cấp và refresh token.

### 6.3. API key và provider credential

Nếu provider dùng API key:

- Tạo key riêng cho từng app/environment.
- Giới hạn permission gửi, đọc event hoặc quản lý template theo khả năng provider.
- Lưu trong secret manager, không hardcode trong code, image hoặc client-side bundle.
- Không gửi key qua query string hoặc log.
- Rotate và revoke khi có dấu hiệu lộ.
- Theo dõi nguồn IP, volume và API action.
- Tách key sandbox khỏi production.

Một key có quyền gửi thư có thể bị dùng để phishing hoặc spam dưới danh nghĩa tổ chức. Vì vậy, cần alert theo volume, recipient pattern, domain và sender identity.

## 7. Webhook delivery, bounce và inbound event

Email provider thường gửi webhook cho sự kiện delivered, deferred, bounced, complaint, opened, clicked hoặc inbound message. Webhook là một endpoint public hoặc private được provider gọi, vì vậy cần được bảo vệ như một API tích hợp.

### 7.1. Xác minh webhook

Ưu tiên cơ chế signature/HMAC hoặc asymmetric signature do provider hỗ trợ:

- Xác minh chữ ký trên raw request body theo đúng thuật toán và canonicalization của provider.
- Kiểm tra timestamp và giới hạn độ lệch thời gian để giảm replay.
- Dùng constant-time comparison khi so sánh MAC.
- Xác minh key/secret theo provider và có quy trình rotation.
- Không tin chỉ vì request đến từ IP có vẻ thuộc provider; IP allowlist là lớp bổ sung.
- Chống replay bằng event ID/idempotency key và lưu trạng thái đã xử lý.
- Giới hạn kích thước body, content type, timeout và request rate.
- Trả response nhanh sau khi xác minh và enqueue công việc nặng.

Một số provider dùng token challenge, shared secret trong header hoặc cơ chế xác minh riêng. Làm đúng tài liệu provider; không tự thiết kế một header bí mật mà không có chữ ký hoặc xác thực đủ mạnh.

### 7.2. Idempotency và event ordering

Webhook có thể được gửi lại khi endpoint timeout, provider không nhận được acknowledgement hoặc retry policy kích hoạt. Sự kiện cũng có thể đến trễ hoặc sai thứ tự. Handler cần:

- Dùng event ID/message ID để chống xử lý trùng.
- Ghi trạng thái xử lý theo transaction/idempotency.
- Không giả định delivered event luôn đến trước open/click hoặc bounce.
- Xử lý trạng thái cuối theo quy tắc nghiệp vụ và event timestamp/provider sequence.
- Có dead-letter queue và quy trình replay an toàn.
- Không thực hiện thao tác không thể lặp lại trước khi xác minh event.

Không dùng webhook event chưa xác thực để tự động hoàn tiền, mở quyền, đổi trạng thái thanh toán hoặc xác nhận danh tính.

### 7.3. Bảo vệ endpoint webhook

- Dùng HTTPS và certificate hợp lệ.
- Xác thực signature/token theo provider.
- Chỉ nhận method/content type cần thiết.
- Giới hạn request size và rate.
- Không để webhook chia sẻ route với endpoint quản trị không liên quan.
- Redact email body, recipient và attachment metadata trong log.
- Theo dõi tỷ lệ signature fail, replay, duplicate và retry.
- Định kỳ kiểm tra subscription URL, secret và owner.

## 8. Inbound email và MIME parsing

Email là định dạng phức tạp. Một message có thể chứa nhiều header, multipart body, text/plain, text/html, inline image, attachment, nested MIME part, encoded filename và transfer encoding. Parser cần xử lý dữ liệu do sender kiểm soát.

### 8.1. Header parsing và sender identity

Không parse header bằng cách tách chuỗi thủ công. Dùng thư viện MIME/email được duy trì và xử lý đúng folded header, encoded word, duplicate header, charset và malformed input.

Các trường cần hiểu:

- From, Sender, Reply-To.
- To, Cc, Bcc (Bcc có thể không còn trong thư nhận).
- Subject, Date, Message-ID.
- Return-Path và Received chain.
- Authentication-Results, DKIM-Signature và các header provider thêm.
- Content-Type, Content-Transfer-Encoding và MIME boundary.

Header có thể bị giả mạo nếu không được tạo bởi trusted MTA. Authentication-Results chỉ nên được tin khi nó được thêm bởi mail gateway/provider trong trust boundary đã xác định; sender bên ngoài có thể tự gửi header cùng tên. Received chain cần được đọc từ hop tin cậy và không lấy mọi header như bằng chứng xác thực.

### 8.2. MIME type và nội dung thực tế

Content-Type và filename do sender cung cấp có thể không khớp nội dung thực tế. Một file có phần mở rộng .pdf vẫn có thể chứa nội dung khác; một attachment có thể là archive, HTML, SVG hoặc polyglot. Cần kết hợp:

- Allowlist loại file cần thiết cho nghiệp vụ.
- Kiểm tra magic bytes/file signature và parse theo định dạng.
- Giới hạn kích thước raw message, decoded body và từng attachment.
- Giới hạn số MIME part và độ sâu multipart.
- Từ chối hoặc cách ly định dạng không hỗ trợ.
- Quét malware và kiểm tra file trong sandbox.
- Không mở hoặc render attachment trực tiếp trong ngữ cảnh ứng dụng tin cậy.
- Sinh tên file lưu trữ phía server, không dùng path do sender cung cấp.

### 8.3. HTML email và link

HTML email có thể chứa script-like markup, remote image, CSS, link lừa đảo và nội dung theo dõi. Email client thường chặn một số nội dung chủ động, nhưng ứng dụng tự render email trong webview hoặc dashboard có thể tạo XSS nếu không sanitize.

Khi hiển thị email trong ứng dụng:

- Render text/plain nếu đủ nhu cầu.
- Nếu render HTML, dùng sanitizer allowlist được duy trì và loại bỏ script, event handler, dangerous URL scheme, iframe và nội dung không cần.
- Dùng sandboxed iframe/origin riêng khi kiến trúc yêu cầu hiển thị HTML phức tạp.
- Không chèn raw HTML vào DOM từ email.
- Kiểm tra URL scheme; chặn javascript:, data: và scheme không được phép.
- Cân nhắc proxy ảnh remote để giảm tracking và SSRF risk; nếu fetch remote, áp dụng egress/SSRF controls.
- Cảnh báo rõ link external và không tự động tải tài nguyên không tin cậy.

Không coi việc email client đã render được HTML là bằng chứng nội dung an toàn khi ứng dụng xử lý lại cùng message.

## 9. Attachment, malware và tài nguyên

Email attachment thường là nguồn đưa file không tin cậy vào hệ thống. Rủi ro gồm malware, macro, exploit parser, archive bomb, file polyglot, path traversal khi giải nén và tiêu thụ CPU/RAM/disk.

### 9.1. Quy trình xử lý an toàn

1. Nhận message trong vùng cách ly.
2. Giới hạn kích thước email và số MIME part.
3. Parse MIME bằng thư viện cập nhật trong worker cô lập.
4. Tách attachment bằng tên file do server tạo.
5. Xác minh định dạng thực tế, extension và metadata.
6. Quét malware và áp dụng CDR nếu nghiệp vụ phù hợp.
7. Nếu giải nén archive, áp dụng path traversal protection, entry count, decompressed byte, depth và timeout limits.
8. Lưu file chưa duyệt trong quarantine với quyền tối thiểu.
9. Chỉ chuyển sang vùng được sử dụng sau khi policy checks hoàn tất.
10. Ghi audit metadata đã redacted và dọn file tạm theo retention.

Không chỉ quét file email bên ngoài; cần quét các file con sau giải nén hoặc chuyển đổi. Không để attachment được thực thi hoặc phục vụ public trước khi được kiểm tra.

### 9.2. Giới hạn tài nguyên

- Kích thước raw email tối đa.
- Tổng byte decoded sau base64/quoted-printable.
- Kích thước tối đa từng attachment.
- Số MIME part và nested multipart depth.
- Số file trong archive và tổng byte giải nén.
- CPU, memory, wall-clock timeout và worker concurrency.
- Số lần retry và tổng thời gian xử lý một message.

Metadata kích thước trong email có thể không đáng tin. Đếm byte thực tế trong stream và dừng khi vượt quota. Xử lý lỗi phải cleanup staging và không để message ở trạng thái một phần có thể bị downstream hiểu nhầm là đã duyệt.

## 10. Email template, header injection và nội dung động

Email template thường kết hợp dữ liệu user, order, invoice, URL, tên hiển thị và nội dung HTML. Nếu không encode đúng ngữ cảnh, attacker có thể chèn HTML, link độc hại hoặc nội dung giả mạo.

### 10.1. Header injection

Các trường header như Subject, From display name, Reply-To và recipient cần được tạo bằng email library. Không nối chuỗi input trực tiếp vào header. CR/LF hoặc ký tự điều khiển có thể làm tách header, thêm recipient hoặc thay đổi nội dung nếu thư viện/cách xử lý không an toàn.

Biện pháp:

- Dùng API tạo address/header chuẩn, không tự serialize RFC message bằng nối chuỗi.
- Từ chối CR/LF và control character trong field không cho phép.
- Validate mailbox address bằng parser phù hợp; không dùng regex đơn giản như tiêu chuẩn duy nhất.
- Giới hạn độ dài subject/display name và số recipient.
- Không cho caller tự chọn From/Return-Path ngoài allowlist.
- Kiểm thử Unicode, quoted display name, comma, semicolon và folded header.

### 10.2. Template injection và contextual escaping

Không đánh giá template do user gửi như mã template có quyền truy cập object hoặc function của server. Nếu cần template tùy chỉnh, dùng engine sandbox, giới hạn biến và cấm gọi function/loader tùy ý.

Khi render:

- HTML-escape dữ liệu trong text node.
- Attribute-escape dữ liệu trong HTML attribute.
- URL-encode/validate URL trước khi đặt vào href/src.
- Dùng plain-text template song song với HTML để tăng khả năng tương thích.
- Không đưa dữ liệu user vào CSS, JavaScript hoặc raw HTML.
- Kiểm tra output cuối cùng bằng sanitizer khi nội dung có HTML không tin cậy.

Một chuỗi đã HTML-escape không mặc nhiên an toàn trong URL, CSS hoặc JavaScript context. Encoding phải phù hợp đúng ngữ cảnh.

### 10.3. Link và token trong email

Email xác minh và đặt lại mật khẩu thường chứa link có token. Token cần:

- Được tạo bằng cryptographic random generator.
- Có thời hạn ngắn và gắn với đúng user/action.
- Chỉ sử dụng một lần hoặc có cơ chế invalidation sau khi hoàn tất.
- Không chứa dữ liệu nhạy cảm trực tiếp trong URL.
- Không bị ghi vào access log, analytics hoặc referrer.
- Được kiểm tra phía server trước khi thực hiện hành động.
- Không xây dựng URL từ Host/X-Forwarded-Host tùy ý; dùng canonical origin được cấu hình.

Đặt reset token trong query string có thể làm token xuất hiện ở browser history, proxy log hoặc referrer. Có thể dùng fragment hoặc flow đổi token phù hợp, nhưng cần hiểu hành vi của browser/client và vẫn phải xác minh token ở server.

## 11. Email cho xác minh tài khoản và khôi phục mật khẩu

Email thường là một phần của account recovery, vì vậy email address có thể trở thành yếu tố kiểm soát quyền truy cập. Nếu email account bị chiếm, attacker có thể nhận reset link hoặc verification code.

Các nguyên tắc:

- Không coi email address đã nhập là đã xác minh cho đến khi người dùng hoàn thành flow.
- Token xác minh/reset phải ngắn hạn, dùng một lần và có thể thu hồi.
- Không tiết lộ tài khoản có tồn tại hay không qua response khác biệt rõ ràng.
- Rate limit theo account, IP, device và destination domain phù hợp.
- Không gửi mật khẩu hoặc secret lâu dài qua email.
- Với thay đổi email, xác minh địa chỉ mới và cân nhắc thông báo tới địa chỉ cũ.
- Với hành động nhạy cảm, yêu cầu reauthentication hoặc step-up authentication ngoài email khi cần.
- Không dùng email làm yếu tố duy nhất cho thao tác có tác động cao nếu threat model yêu cầu MFA mạnh.

Email delivery chậm, bị spam/quarantine hoặc bị forward đến hộp thư khác. Không xây dựng luồng bảo mật giả định email luôn được nhận ngay hoặc chỉ người dùng dự kiến mới có thể đọc.

## 12. Mailbox integration và quyền truy cập thư

Một ứng dụng có thể kết nối mailbox để đọc thư support, tạo ticket, đồng bộ lịch sử hoặc gửi email thay mặt nhân viên. Quyền mailbox thường nhạy cảm hơn quyền gửi thông báo transactional vì có thể chứa hợp đồng, thông tin cá nhân, password reset, file đính kèm và trao đổi nội bộ.

### 12.1. Giới hạn mailbox scope

- Chỉ kết nối mailbox/shared mailbox cần thiết.
- Tách ứng dụng đọc thư khỏi ứng dụng gửi thư nếu chức năng khác nhau.
- Dùng delegated permission khi phù hợp với trải nghiệm user.
- Với application permission, giới hạn mailbox được truy cập bằng policy/provider feature.
- Không cấp quyền đọc/xóa toàn tenant nếu chỉ cần một support mailbox.
- Không bật quyền gửi thay mặt user nếu ứng dụng chỉ cần đọc.
- Review OAuth consent và app owner định kỳ.
- Thu hồi token/consent khi nhân sự hoặc integration kết thúc.

### 12.2. Mailbox forwarding và rule

Mailbox rule có thể tự động forward thư ra ngoài, xóa thư, chuyển thư vào folder hoặc thay đổi xử lý. Attacker chiếm mailbox có thể tạo forwarding rule để âm thầm lấy dữ liệu hoặc xóa cảnh báo bảo mật.

Theo dõi:

- Rule mới forward đến domain ngoài.
- Auto-forward được bật ở cấp mailbox hoặc tenant.
- Rule ẩn/xóa thư chứa cảnh báo, invoice hoặc security notification.
- Thay đổi delegate, mailbox permission và send-as/send-on-behalf.
- App consent mới có quyền đọc/gửi mailbox.
- OAuth token được sử dụng từ client hoặc location bất thường.

Chính sách forwarding cần được cấu hình ở cấp tổ chức và mailbox; không chỉ dựa vào user tự quản lý rule.

## 13. Webhook, event và provider subscription lifecycle

Một integration có thể đăng ký webhook hoặc event subscription để nhận message event. Subscription có thể hết hạn, cần renew hoặc trỏ đến URL cũ sau khi hệ thống đổi domain.

Kiểm soát:

- Ghi owner, callback URL, event type, credential và expiry của từng subscription.
- Bảo vệ thao tác tạo/sửa/xóa subscription bằng RBAC.
- Xác minh URL challenge/token theo provider.
- Gia hạn trước expiry và cảnh báo khi renew thất bại.
- Xóa subscription không còn dùng.
- Kiểm tra callback URL sau khi domain hoặc ingress thay đổi.
- Có quy trình rotate webhook secret và xử lý secret overlap.
- Không để subscription của sandbox gửi event đến production endpoint hoặc ngược lại.

Một subscription cũ vẫn có thể gửi dữ liệu đến endpoint do bên khác kiểm soát nếu domain hết quyền hoặc DNS bị thay đổi. Cần kiểm kê và xác minh quyền sở hữu callback URL trong suốt vòng đời.

## 14. Privacy, dữ liệu email và retention

Email thường chứa PII và dữ liệu nghiệp vụ: tên, địa chỉ, hóa đơn, mã đơn hàng, token, thông tin hỗ trợ, nội dung trao đổi và attachment. Provider có thể xử lý dữ liệu ở region khác hoặc lưu message/event theo retention riêng.

Các câu hỏi cần trả lời:

- Email nào chứa dữ liệu nhạy cảm và có thật sự cần gửi qua email không?
- Provider lưu message body, attachment và event metadata trong bao lâu?
- Có dùng provider subprocessor hoặc region nào?
- Ai có thể xem message trace, template, bounce report và mailbox?
- Tracking pixel/click tracking có được bật và có phù hợp privacy policy không?
- Log có lưu recipient, subject, URL hoặc body không?
- Retention của mailbox, archive, quarantine và backup ra sao?
- Yêu cầu xóa dữ liệu có bao gồm provider, backup, export và webhook store không?

Giảm dữ liệu trong email: gửi thông báo ngắn và dẫn đến ứng dụng đã xác thực thay vì đính kèm toàn bộ dữ liệu nhạy cảm. Không gửi password, API key, reset secret lâu dài hoặc thông tin tài chính không cần thiết. Dùng encryption hoặc secure portal theo yêu cầu nghiệp vụ.

### 14.1. Tracking pixel và click tracking

Tracking pixel và link rewriting có thể ghi nhận thời gian mở thư, IP, user agent và hành vi click. Dữ liệu này có thể là dữ liệu cá nhân hoặc tạo rủi ro privacy. Nếu dùng:

- Chỉ bật cho mục đích được phê duyệt.
- Thông báo phù hợp trong privacy notice.
- Hạn chế dữ liệu và retention.
- Không dùng open event làm bằng chứng chắc chắn người nhận đã đọc thư; proxy/cache và privacy protection có thể tạo event giả hoặc prefetch.
- Bảo vệ tracking endpoint khỏi enumeration và abuse.

## 15. Bounce, complaint, suppression và sender reputation

Email gửi ra có thể bị deferred, bounced hoặc bị recipient đánh dấu spam. Hệ thống cần xử lý phản hồi để tránh gửi lặp đến địa chỉ không hợp lệ hoặc người đã khiếu nại.

Các khái niệm:

- **Hard bounce:** địa chỉ không tồn tại hoặc lỗi vĩnh viễn theo phân loại provider.
- **Soft bounce/deferred:** lỗi tạm thời, ví dụ mailbox đầy hoặc server tạm từ chối.
- **Complaint:** người nhận đánh dấu thư là spam.
- **Suppression list:** danh sách địa chỉ/domain không được gửi tiếp theo policy.
- **Unsubscribe:** yêu cầu ngừng nhận loại email marketing hoặc nội dung theo quy định.

Kiểm soát:

- Phân loại bounce theo provider reason code.
- Không retry vô hạn với hard bounce hoặc complaint.
- Áp dụng backoff cho lỗi tạm thời.
- Tôn trọng unsubscribe và suppression xuyên các hệ thống gửi.
- Chống một user lạm dụng API để gửi đến danh sách lớn.
- Tách transactional và marketing consent.
- Theo dõi volume, complaint rate, bounce rate và reputation.
- Bảo vệ suppression list khỏi bị xóa hoặc sửa trái phép.

Không dùng suppression list làm kho dữ liệu người nhận không có quyền truy cập. Hạn chế người có thể export list và chỉ giữ thông tin cần thiết để thực thi policy.

## 16. Network egress và bảo vệ integration

Ứng dụng thường cần kết nối đến SMTP host, provider API, OAuth token endpoint, webhook endpoint hoặc mailbox API. Cần kiểm soát egress theo hostname/port/provider endpoint và identity của workload.

Các nguyên tắc:

- Chỉ cho phép workload cần email integration truy cập provider endpoint cần thiết.
- Dùng HTTPS/TLS và xác minh certificate.
- Hạn chế SMTP relay đến server được phê duyệt; không cho arbitrary host/port.
- Không cho caller điều khiển SMTP host hoặc API base URL tùy ý.
- Nếu có chức năng fetch remote image/link từ email, áp dụng SSRF protection và chặn metadata/private network theo policy.
- Dùng proxy/egress gateway nếu cần kiểm soát outbound tập trung.
- Tách egress sandbox và production.
- Không cho inbound parser truy cập metadata service, secret endpoint hoặc mạng quản trị.

Một email processing service có thể trở thành SSRF primitive nếu tự động tải URL trong body, remote image hoặc attachment reference. Chỉ fetch URL khi nghiệp vụ yêu cầu, parse bằng thư viện chuẩn, giới hạn scheme/host/port, resolve DNS và kiểm tra IP đích, xử lý redirect có kiểm soát, giới hạn response size và timeout.

## 17. Secrets, key rotation và service identity

Email integration thường dùng SMTP password, API key, OAuth client secret, certificate, refresh token, DKIM signing key và webhook secret. Mỗi credential cần owner, scope, rotation và revocation plan.

Kiểm soát:

- Lưu credential trong secret manager hoặc key vault.
- Không đưa secret vào source code, container image, frontend bundle, email template hoặc log.
- Tách credential theo app, environment và chức năng.
- Ưu tiên workload identity/federation và token ngắn hạn.
- Hạn chế ai có thể đọc, rotate hoặc export secret.
- Theo dõi last-used và API activity.
- Rotate trước expiry và sau thay đổi nhân sự/vendor.
- Thu hồi ngay credential bị lộ và rà soát hoạt động trong khoảng thời gian liên quan.
- Xác minh consumer đã chuyển sang key mới trước khi thu hồi key cũ nếu cần overlap.

DKIM private key và webhook signing secret có tác động riêng: một key lộ có thể cho phép ký thư giả dưới domain hoặc giả mạo event đến ứng dụng. Không dùng chung một secret cho nhiều provider, endpoint hoặc môi trường.

## 18. Logging, audit và monitoring

Email log cần giúp trả lời ai yêu cầu gửi/nhận, integration nào xử lý, recipient thuộc phạm vi nào, provider trả kết quả gì và event đã được xác minh ra sao. Tuy nhiên, log có thể vô tình chứa nội dung email hoặc credential.

Metadata hữu ích:

- Integration ID, provider, environment và sender identity.
- Internal message ID và provider message ID.
- Caller/user/workload identity đã xác thực.
- Recipient count và recipient domain; hạn chế lưu địa chỉ đầy đủ nếu không cần.
- Template ID/version và loại nghiệp vụ.
- Event type, provider status, bounce/complaint category và timestamp.
- Webhook event ID, signature verification result và replay result.
- SMTP/API response code đã chuẩn hóa.
- Attachment count/size/type và scan status, không lưu nội dung.
- OAuth app ID, scope và token operation metadata, không lưu token.
- Credential/key ID và rotation event.

Không log password, API key, OAuth token, refresh token, DKIM private key, webhook secret, signed link token hoặc toàn bộ body/attachment. Subject và recipient cũng có thể chứa dữ liệu nhạy cảm; cần redaction hoặc pseudonymization.

### 18.1. Tín hiệu bất thường

- Outbound volume tăng đột biến hoặc recipient domain mới xuất hiện.
- Một app gửi từ sender identity không thuộc allowlist.
- Tỷ lệ hard bounce/complaint tăng nhanh.
- API key/SMTP credential được dùng từ nguồn lạ.
- OAuth consent mới cấp scope đọc/gửi mailbox rộng.
- Mailbox tạo forwarding rule đến domain ngoài.
- Webhook signature fail, timestamp cũ hoặc event replay tăng.
- Nhiều email reset/verification được yêu cầu cho cùng account.
- Một integration bắt đầu gửi attachment hoặc nội dung ngoài baseline.
- SPF/DKIM/DMARC record bị thay đổi bất thường.
- DKIM signing key hoặc webhook secret bị rotate ngoài change window.
- Inbound parser timeout, MIME part count hoặc attachment size tăng bất thường.
- Suppression list/unsubscribe state bị xóa hoặc sửa hàng loạt.

Kết hợp provider message trace, application audit, identity log, DNS change history và ticket/change record trước khi kết luận. Không dựa vào một metric đơn lẻ vì chiến dịch gửi hợp lệ cũng có thể tạo volume tăng.

## 19. Quy trình review email integration có kiểm soát

Một đợt review nên đi từ domain và identity đến nội dung, webhook và mailbox:

1. **Chốt phạm vi:** domain, provider, mailbox, API, SMTP relay, webhook, environment và loại email được phép rà soát.
2. **Lập data flow:** vẽ outbound/inbound, provider, DNS, mailbox, queue, attachment processor và log destination.
3. **Kiểm kê sender identity:** From, Reply-To, Return-Path, subdomain, domain owner và quyền gửi.
4. **Kiểm tra DNS authentication:** SPF, DKIM selector, DMARC alignment/policy, MTA-STS/TLS reporting nếu dùng.
5. **Kiểm tra SMTP/API auth:** TLS, relay restriction, OAuth scope, app permission, key storage và rotation.
6. **Kiểm tra recipient authorization:** caller, tenant, recipient allowlist, suppression và rate limit.
7. **Kiểm tra template:** header construction, contextual escaping, URL, reset token và HTML rendering.
8. **Kiểm tra inbound parser:** MIME, sender trust, attachment, archive, resource limit và quarantine.
9. **Kiểm tra webhook:** signature, timestamp, replay, idempotency, subscription owner và expiry.
10. **Kiểm tra mailbox scope:** delegated/application permission, forwarding rule, delegate và app consent.
11. **Kiểm tra privacy:** body/attachment retention, tracking, log redaction và provider data processing.
12. **Kiểm tra monitoring:** send volume, bounce, complaint, auth failure, DNS change và credential use.
13. **Mô hình hóa attack path:** caller → mailer credential → provider/domain → recipient hoặc inbound sender → parser/webhook → application action.
14. **Khắc phục và xác minh:** thu hẹp quyền, sửa record/policy, test bằng mailbox/domain thử nghiệm và cập nhật inventory.

Chỉ gửi email thử nghiệm đến mailbox/domain thuộc phạm vi đã được cho phép. Không gửi spam, phishing hoặc attachment độc hại đến người nhận thật. Dùng sandbox provider, test mailbox và attachment vô hại để xác minh policy.

## 20. Ví dụ: email xác minh và thông báo giao dịch

Một SaaS dùng email provider API để gửi xác minh đăng ký, reset password và hóa đơn. Ban đầu, backend dùng một API key production có quyền gửi từ mọi sender identity; API nhận recipient, From, subject và HTML body trực tiếp từ frontend. Provider webhook cập nhật delivery status nhưng endpoint chỉ kiểm tra một header tĩnh. Một mailbox support khác được kết nối bằng application permission có thể đọc toàn bộ mailbox tenant.

Review xác định các rủi ro:

- User có thể yêu cầu gửi thư từ địa chỉ giả hoặc đến recipient ngoài policy.
- HTML/body có thể chứa nội dung chưa escape và header có thể bị injection.
- API key có phạm vi rộng và được dùng chung giữa nhiều chức năng.
- Webhook event có thể bị giả mạo hoặc replay.
- Support connector có quyền đọc nhiều mailbox hơn nhu cầu.

Thiết kế cải thiện:

1. Backend chỉ nhận loại email nghiệp vụ được định nghĩa; frontend không được gửi From hoặc HTML tùy ý.
2. Sender identity được ánh xạ server-side theo template và domain đã xác minh.
3. Tách credential transactional, support và sandbox; lưu trong secret manager.
4. Dùng provider API qua TLS, token/key scope hẹp và rotation có owner.
5. Recipient được kiểm tra theo account/tenant; áp dụng rate limit và suppression.
6. Template dùng contextual escaping, URL canonical origin và token ngắn hạn dùng một lần.
7. Domain công bố SPF/DKIM/DMARC; DMARC được rollout từ quan sát đến policy nghiêm ngặt sau khi xác minh nguồn gửi.
8. Webhook xác minh signature/timestamp, chống replay và xử lý idempotent.
9. Support connector chỉ truy cập shared mailbox cần thiết; application permission được giới hạn bằng provider policy.
10. Log chỉ lưu message/event metadata đã redacted; alert khi volume, complaint hoặc OAuth scope thay đổi.

Thiết kế mới giới hạn ai có thể gửi thư, domain/address nào được dùng và mailbox nào được đọc. Email vẫn là một kênh bên ngoài; reset token và hành động nhạy cảm được xác minh ở server thay vì tin nội dung email hoặc event chưa xác thực.

## 21. Baseline bảo mật cho email integration

| Miền | Baseline khuyến nghị |
|---|---|
| Ownership | Mỗi provider/domain/mailbox/webhook có owner và business purpose |
| Sender identity | From, Reply-To và Return-Path được allowlist; không nhận từ caller tùy ý |
| DNS | SPF hợp nhất, DKIM ký hợp lệ, DMARC alignment và policy rollout có giám sát |
| SMTP | TLS được xác minh, submission auth, relay restriction và không có open relay |
| Provider API | OAuth/API key scope hẹp, credential riêng theo app/environment |
| Mailbox | Delegated/application permission đúng nhu cầu; giới hạn mailbox scope |
| Recipient | Authorization theo user/tenant, quota, rate limit và suppression |
| Template | Email library chuẩn, header validation, contextual escaping và URL validation |
| Token link | Token ngẫu nhiên, ngắn hạn, dùng một lần, không log và canonical origin |
| Inbound | MIME parser cập nhật, sender trust rõ, attachment quarantine và resource limit |
| Webhook | Signature/timestamp verification, replay defense, idempotency và subscription lifecycle |
| Attachment | Allowlist, scan, sandbox, archive limits và safe storage |
| Privacy | Data minimization, retention, tracking transparency và provider review |
| Secrets | Secret manager, key rotation, owner và revocation plan |
| Network | Egress allowlist, TLS validation và SSRF controls cho remote fetch |
| Logging | Message/event metadata tối thiểu, redaction và audit độc lập |
| Abuse response | Bounce/complaint handling, suppression và incident process |
| Lifecycle | Review consent, DNS, domain, webhook và credential khi thay đổi/đóng integration |

Ngoại lệ cần owner, lý do, phạm vi, thời hạn và biện pháp bù trừ. Không dùng một API key hoặc mailbox permission toàn tổ chức chỉ để giảm công sức cấu hình.

## 22. Sai lầm thường gặp

- **Chỉ cấu hình SPF:** bỏ sót DKIM, DMARC alignment và các nguồn gửi không được inventory.
- **Coi SPF/DKIM pass là email an toàn:** domain hợp lệ vẫn có thể bị chiếm hoặc dùng để gửi phishing.
- **Đặt DMARC reject ngay khi chưa inventory nguồn gửi:** có thể làm mất email hợp lệ từ CRM, ticketing hoặc hệ thống legacy.
- **Dùng mailbox password trong backend:** tạo credential dài hạn và khó giới hạn scope.
- **Cấp application permission đọc mọi mailbox:** mở rộng blast radius khi app credential bị lộ.
- **Cho frontend quyết định From/recipient/body:** biến mailer thành công cụ gửi thư tùy ý.
- **Nối chuỗi header trực tiếp:** tạo nguy cơ CRLF/header injection.
- **Render HTML email chưa sanitize:** có thể tạo stored/reflected XSS trong dashboard.
- **Tin From hoặc Authentication-Results do sender tự gửi:** bỏ qua trust boundary của mail gateway.
- **Tin webhook chỉ vì IP nguồn:** bỏ sót giả mạo, replay hoặc cấu hình provider thay đổi.
- **Xử lý webhook không idempotent:** retry có thể gửi thư, hoàn tiền hoặc tạo ticket trùng.
- **Tin Content-Type/filename của attachment:** bỏ sót MIME spoofing và file độc hại.
- **Quét attachment ngay trong API request:** dễ tạo timeout, resource exhaustion và ảnh hưởng dịch vụ.
- **Fetch URL trong email không kiểm soát:** tạo SSRF qua remote image/link preview.
- **Log token reset hoặc signed link:** biến log thành nơi chứa credential.
- **Không tôn trọng bounce/complaint/unsubscribe:** gây abuse và làm giảm sender reputation.
- **Không kiểm tra forwarding rule:** mailbox bị chiếm có thể âm thầm chuyển thư ra ngoài.
- **Không decommission webhook/OAuth app cũ:** dữ liệu vẫn có thể được gửi đến endpoint hoặc app không còn owner.

## 23. Checklist kiểm thử

| Trường hợp | Kết quả mong đợi |
|---|---|
| Caller không có quyền yêu cầu gửi email | API từ chối |
| Caller truyền From ngoài allowlist | Backend bỏ qua hoặc từ chối |
| Recipient thuộc tenant khác | Không gửi nếu caller không có quyền |
| Subject/display name chứa CR/LF | Bị từ chối hoặc encode an toàn |
| Template chứa HTML do user cung cấp | Output được escape/sanitize theo context |
| Reset link dùng token hết hạn hoặc đã dùng | Server từ chối |
| URL được tạo từ Host header tùy ý | Không dùng; canonical origin được cấu hình |
| SMTP TLS certificate sai | Client từ chối kết nối, không fallback plaintext |
| SMTP relay request không xác thực | Không relay đến external recipient |
| API key sandbox gọi production endpoint | Bị từ chối theo provider/environment policy |
| OAuth app xin scope vượt nhu cầu | Consent/policy review phát hiện và chặn |
| Webhook signature sai hoặc timestamp quá cũ | Request bị từ chối |
| Webhook event ID gửi lại | Handler xử lý idempotent |
| Inbound email có MIME malformed | Parser xử lý lỗi an toàn, không crash worker |
| Attachment vượt size/part/depth limit | Bị từ chối hoặc quarantine |
| Attachment có định dạng không allowlist | Không được phân phối hoặc mở tự động |
| Mailbox tạo forwarding rule ra ngoài | Có audit/alert theo policy |
| DMARC source chưa được xác minh | Được phát hiện trước khi nâng policy |
| Bounce/complaint/unsubscribe | Suppression state được cập nhật và tôn trọng |
| Log có token/API key/body nhạy cảm | Không ghi hoặc được redaction |
| Webhook subscription hết hạn/endpoint cũ | Có cảnh báo và quy trình renew/decommission |

Lưu integration ID, test mailbox, sender domain, event ID giả, provider response code và thời điểm. Không lưu credential, reset token, signed URL hoặc email chứa dữ liệu thật vào báo cáo.

## 24. Tự kiểm tra

1. Outbound và inbound email flow có những trust boundary nào?
2. SPF, DKIM và DMARC xác minh những điều gì, và chúng không chứng minh điều gì?
3. Vì sao From, Reply-To và envelope sender cần được quản lý riêng?
4. Open relay tạo ra rủi ro gì cho domain và hạ tầng gửi?
5. Delegated permission khác application permission như thế nào?
6. Webhook email cần xác minh signature, timestamp và event ID vì sao?
7. MIME parser và attachment processor cần giới hạn những tài nguyên nào?
8. Header injection và template injection có thể xảy ra trong email flow như thế nào?
9. Vì sao signed reset link phải ngắn hạn, dùng một lần và không được ghi vào log?
10. Mailbox forwarding rule và OAuth consent có thể tạo đường rò rỉ dữ liệu ra sao?
11. Vì sao CORS, SPF/DKIM pass hoặc IP allowlist không thể thay thế authorization và identity verification?
12. Inventory cần nối domain, provider, identity, webhook, mailbox, attachment và audit evidence như thế nào?

Khi trả lời được các câu hỏi này, bạn có thể kiểm kê email integration từ domain/DNS đến SMTP/API, mailbox, webhook và parser; giới hạn quyền gửi/đọc; xác thực sender domain; xử lý nội dung và attachment không tin cậy; và phát hiện lạm dụng qua bounce, complaint, event hoặc thay đổi credential. Email integration an toàn cần được quản lý xuyên suốt vòng đời gửi, nhận, xử lý, lưu trữ và thu hồi quyền.
