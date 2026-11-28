# File transfer: kiểm kê và bảo vệ bề mặt truyền tệp

**File transfer** là quá trình chuyển tệp giữa người dùng, hệ thống nội bộ, đối tác hoặc dịch vụ cloud. Tệp có thể được gửi qua SFTP, FTPS, HTTPS, API upload/download, SMB, NFS, rsync qua SSH hoặc dịch vụ managed file transfer (MFT). Trong môi trường cloud, việc chuyển tệp còn có thể sử dụng object storage, signed URL, multipart upload, event notification và workflow tự động.

Trong quản lý bề mặt tấn công, **file transfer surface** là tập hợp endpoint, giao thức, tài khoản, khóa, chứng thư, thư mục, bucket, đường mạng, vùng lưu tạm và tác vụ tự động có thể nhận hoặc gửi tệp. Bề mặt này bao gồm cả kết nối inbound từ đối tác và outbound đến đối tác; cả thao tác tương tác lẫn batch chạy theo lịch. Một máy chủ SFTP không công khai Internet vẫn là điểm vào nếu đối tác, VPN hoặc subnet khác có thể kết nối. Một signed URL có thời hạn ngắn vẫn là credential có thể bị lộ và bị dùng trong thời gian còn hiệu lực.

Tệp cần được coi là dữ liệu không đáng tin cậy trong suốt quá trình truyền và tiếp nhận. Mã hóa kênh giúp bảo vệ dữ liệu khi đi qua mạng nhưng không chứng minh người gửi có quyền gửi tệp đó, không bảo đảm nội dung không độc hại và không ngăn ghi nhầm tenant. Một checksum giúp phát hiện thay đổi so với giá trị tham chiếu nhưng không xác thực nguồn nếu cả tệp và checksum đều do cùng nguồn không tin cậy cung cấp. Vì vậy, cần kết hợp xác thực hai đầu, authorization theo đối tác và đường dẫn, kiểm tra integrity, staging/quarantine, kiểm soát định dạng, quyền lưu trữ và audit.

## 1. File transfer trong bề mặt tấn công tích hợp

Truyền tệp là một cơ chế trao đổi dữ liệu phổ biến giữa hệ thống doanh nghiệp, đối tác, nhà cung cấp và người dùng. Một luồng file transfer thường có các bước: tạo tệp, xác định người nhận, thiết lập kết nối, xác thực peer, truyền dữ liệu, xác minh tính toàn vẹn, lưu vào vùng tiếp nhận, xử lý và xác nhận hoàn tất.

Tệp có thể chứa dữ liệu cá nhân, thông tin tài chính, cấu hình, log, bản sao lưu, tài liệu nghiệp vụ hoặc dữ liệu phục vụ xử lý tự động. Quyền upload và download vì thế có thể tương đương quyền ghi/đọc một phần data store. Nếu một đối tác có thể ghi vào thư mục mà pipeline đặc quyền tự động xử lý, quyền upload gián tiếp trở thành quyền kích hoạt parser hoặc workflow nội bộ.

Các tác động thường gặp khi kiểm soát yếu:

- Tệp bị nghe lén hoặc thay đổi trên đường truyền do dùng giao thức không mã hóa hoặc xác minh peer không đúng.
- Kẻ tấn công sử dụng tài khoản, SSH key, client certificate hoặc signed URL bị lộ.
- Đối tác ghi tệp vào thư mục hoặc bucket của tenant khác.
- Tệp chưa kiểm tra bị consumer production đọc hoặc xử lý tự động.
- Tệp bị ghi đè, cắt cụt hoặc thay đổi trong lúc pipeline đang xử lý.
- File name hoặc path tạo ra path traversal, ghi đè tệp khác hoặc ghi ra ngoài thư mục được cấp.
- Archive gây cạn tài nguyên hoặc chứa entry nguy hiểm.
- Job retry tạo bản sao, phát lại giao dịch hoặc gửi tệp lặp.
- Tệp outbound được gửi nhầm người nhận hoặc rò rỉ dữ liệu qua kênh không được phê duyệt.
- Không có audit đủ chi tiết để xác định ai gửi, nhận, tải xuống hoặc xóa tệp.

### 1.1. Phân biệt giao thức và dịch vụ truyền tệp

| Thành phần | Vai trò | Điểm cần kiểm soát |
|---|---|---|
| Transfer protocol | Quy định cách client và server trao đổi dữ liệu | Mã hóa, xác minh peer, phiên bản và thuật toán |
| Transfer endpoint | Hostname, IP, port, URL hoặc bucket | Exposure, DNS, routing, firewall và owner |
| Client/partner identity | User, service account, SSH key, certificate hoặc token | Xác thực, vòng đời, rotation và thu hồi |
| Transfer authorization | Quyền upload/download/list/delete theo phạm vi | Tenant, thư mục, object và thao tác |
| Landing/staging zone | Nơi tệp được nhận trước khi xử lý | Quarantine, ACL, encryption và retention |
| Transfer agent/MFT | Dịch vụ điều phối, mã hóa, lịch và workflow | Quyền điều khiển, credential và audit |
| File processor | Parser, scanner, converter hoặc importer | Isolation, resource limit và input validation |
| Destination/consumer | Hệ thống nhận hoặc sử dụng tệp | Quyền truy cập, xác nhận và downstream effect |

## 2. Các mô hình truyền tệp

### 2.1. Push và pull

**Push** là khi bên gửi chủ động kết nối đến endpoint của bên nhận và upload tệp. Ví dụ, đối tác kết nối SFTP vào vùng drop của doanh nghiệp. **Pull** là khi bên nhận chủ động kết nối đến hệ thống nguồn để tải tệp. Ví dụ, một job nội bộ tải báo cáo từ SFTP của nhà cung cấp.

Với push, cần kiểm soát ai được kết nối inbound, thư mục được ghi và khả năng liệt kê hoặc đọc tệp của người gửi. Với pull, cần kiểm soát endpoint đích, host key/certificate, credential của client, DNS/egress và khả năng bị thay đổi cấu hình nguồn. Pull không tự động an toàn hơn push; một job có quyền mạng rộng có thể bị lừa kết nối đến endpoint giả hoặc tải nội dung không mong muốn.

### 2.2. Server-to-server và người dùng tương tác

Luồng server-to-server thường dùng service identity, key hoặc certificate riêng và chạy theo lịch/event. Luồng người dùng tương tác có thể dùng SSO, MFA, portal hoặc client desktop. Không dùng chung credential cá nhân cho batch job; không dùng service account không thời hạn cho người dùng cuối.

### 2.3. Managed File Transfer

MFT là nền tảng điều phối trao đổi tệp, có thể cung cấp lịch chạy, routing, encryption, key management, approval, retry, audit và dashboard. MFT có thể giảm việc quản lý script rời rạc nhưng bản thân nó là control plane nhạy cảm. Cần kiểm kê admin console, API, agent, connector, credential vault, quyền thay routing rule và khả năng gửi tệp đến đích mới.

### 2.4. Object storage và signed URL

Object storage có thể làm vùng trao đổi bằng bucket/container và prefix riêng. Signed URL hoặc pre-signed request cho phép một client thực hiện thao tác được ký trong khoảng thời gian nhất định mà không cần credential cloud dài hạn. Quyền thực tế phụ thuộc provider, method, object key, header và policy đã ký.

Signed URL là bearer capability: bất kỳ ai có URL còn hiệu lực đều có thể sử dụng theo quyền được cấp. Không ghi URL vào log, ticket hoặc chat; đặt thời hạn ngắn phù hợp, giới hạn object và method, bảo vệ kênh phân phối URL và cân nhắc ràng buộc bổ sung theo khả năng provider. Không giả định URL dùng một lần nếu dịch vụ không có cơ chế one-time enforcement. Nếu cần ngăn ghi đè, dùng object key duy nhất, conditional write hoặc versioning theo thiết kế.

## 3. Giao thức truyền tệp và đặc điểm bảo mật

Không phải mọi giao thức thường được gọi là “FTP” đều giống nhau. Cần ghi chính xác giao thức, chế độ bảo vệ và cách xác minh peer.

| Giao thức | Đặc điểm | Hướng kiểm soát |
|---|---|---|
| FTP | Giao thức truyền tệp truyền thống; thông tin đăng nhập và dữ liệu không được bảo vệ bằng mã hóa mặc định | Tránh trên mạng không tin cậy; thay bằng SFTP/FTPS/HTTPS |
| SFTP | File Transfer Protocol chạy trên SSH; không phải FTP bọc TLS | Xác minh SSH host key, dùng identity riêng, giới hạn thư mục và thuật toán theo policy |
| FTPS | FTP được bảo vệ bằng TLS; có thể dùng explicit hoặc implicit mode | Xác minh certificate/hostname, cấu hình data channel và passive port range |
| SCP | Sao chép tệp qua SSH; semantics và implementation phụ thuộc phiên bản client/server | Dùng khi cần, xác minh host key và ưu tiên công cụ hiện đại có hành vi rõ ràng |
| HTTPS upload/download | Truyền tệp qua HTTP được bảo vệ bằng TLS | Authentication/authorization, size limit, method policy, signed URL và logging an toàn |
| SMB | Chia sẻ file qua mạng, thường dùng trong môi trường Windows | Ưu tiên phiên bản hiện đại, signing/encryption theo yêu cầu, hạn chế share và ACL |
| NFS | Truy cập filesystem qua mạng | Dùng cơ chế xác thực phù hợp, giới hạn export/client, phân đoạn mạng và quyền filesystem |
| rsync over SSH | Đồng bộ file qua rsync trên kênh SSH | Xác minh host key, giới hạn module/path, quyền ghi và delete behavior |
| Object storage API | Upload/download object qua API HTTPS | IAM tối thiểu, bucket policy, object version, signed request và public access block |

### 3.1. SFTP và SSH

SFTP sử dụng SSH để bảo vệ phiên truyền. Cần xác minh server host key để client biết đang kết nối đúng máy chủ; chỉ xác thực bằng username/password hoặc public key của client là chưa đủ nếu client không kiểm tra danh tính server. Không tắt host key checking trong batch job để “tránh lỗi kết nối”. Quản lý `known_hosts` hoặc host certificate qua quy trình tin cậy và cập nhật khi thay host.

Mỗi đối tác hoặc workload nên có key riêng. Private key được lưu trong secret manager/vault hoặc cơ chế bảo vệ phù hợp; hạn chế quyền đọc file key, không gửi key qua email/chat và có quy trình thu hồi khi nhân sự/đối tác thay đổi. Giới hạn user vào thư mục cần thiết, chặn shell/port forwarding nếu không cần và cấu hình quyền file mặc định an toàn.

### 3.2. FTPS và TLS

FTPS bảo vệ kênh điều khiển và kênh dữ liệu bằng TLS theo cách triển khai. Cần xác minh cả hai kênh đều được bảo vệ đúng, certificate còn hiệu lực và hostname khớp. Với passive mode, firewall thường cần mở dải port dữ liệu; giới hạn dải này và source network, tránh mở rộng toàn bộ dải cổng. Không chỉ kiểm tra TLS trên control channel rồi mặc định data channel được bảo vệ.

### 3.3. HTTPS và API transfer

HTTPS bảo vệ dữ liệu trên đường truyền khi TLS được cấu hình đúng và client xác minh certificate. Nó không tự xác thực quyền nghiệp vụ. API upload/download vẫn cần identity, authorization theo object/tenant, giới hạn kích thước, content type, rate, concurrency và quyền delete/list. Với transfer server-to-server, cân nhắc mTLS hoặc workload identity thay vì API key tĩnh dùng chung.

### 3.4. SMB và NFS

File share nội bộ vẫn cần phân vùng và authorization. SMB share có thể bị truy cập ngang nếu ACL hoặc group membership rộng; signing giúp bảo vệ integrity của thông điệp, encryption bảo vệ nội dung phiên theo khả năng phiên bản/cấu hình. Tránh SMB1 và kiểm soát guest/anonymous access. Với NFS, giới hạn client/export, xác thực theo cơ chế được hỗ trợ và tránh xem `root_squash` hoặc một tùy chọn đơn lẻ là đủ để bảo vệ dữ liệu. Cần xem quyền trên filesystem thực tế và network path.

## 4. Kiểm kê file transfer surface

Mỗi luồng transfer nên có bản ghi riêng cho chiều gửi, chiều nhận, identity và destination. Một endpoint có thể phục vụ nhiều đối tác nhưng phải có mapping rõ ràng về user, thư mục, bucket prefix và quyền thao tác.

| Nhóm | Trường cần ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Định danh | Transfer ID, workflow, environment, region | Luồng nào đang trao đổi tệp? |
| Business purpose | Mục đích, data class, SLA, frequency | Vì sao cần truyền và dữ liệu nào được phép? |
| Direction | Inbound/outbound, push/pull, sender/receiver | Bên nào khởi tạo kết nối? |
| Endpoint | Hostname, IP, port, URL, bucket/container | Tệp đi qua điểm nào? |
| Protocol | SFTP, FTPS, HTTPS, SMB, NFS, object API | Phiên bản và cấu hình bảo vệ ra sao? |
| Peer identity | Partner ID, service account, certificate, SSH key | Ai đang ở đầu bên kia? |
| Host verification | SSH host key/certificate, TLS hostname | Client xác minh server thế nào? |
| Authorization | Upload/download/list/delete, path/prefix, tenant | Identity có thể làm gì và trên đối tượng nào? |
| Network | Source/destination zone, NAT, firewall, VPN | Đường kết nối được giới hạn ra sao? |
| Storage | Landing zone, staging, archive, destination | Tệp được lưu ở đâu và trong bao lâu? |
| File policy | Type, size, naming, archive, checksum/signature | Nội dung nào được chấp nhận? |
| Automation | Scheduler, retry, trigger, MFT agent | Điều gì kích hoạt transfer? |
| Secret | Key/cert/token reference, rotation, expiry | Credential được bảo vệ và thu hồi thế nào? |
| Integrity | Hash, signed manifest, object version, completion marker | Làm sao xác minh đúng tệp và bản đầy đủ? |
| Observability | Audit, metrics, alert, correlation ID | Có thể truy vết ai gửi/nhận/tải/xóa không? |
| Ownership | Business owner, technical owner, partner contact | Ai chịu trách nhiệm và rà soát? |
| Lifecycle | Active, exception, expiry, last review | Luồng còn cần thiết không? |

### 4.1. Nguồn dữ liệu inventory

Kết hợp MFT catalog, SFTP/FTPS server configuration, SSH authorized keys, TLS certificate inventory, DNS, IPAM, firewall/NAT, VPN/ZTNA, object storage policy, bucket access log, IAM, scheduler, ETL job, CI/CD, secret manager và audit log. Đối chiếu cấu hình với kết nối thực tế, file activity và lịch chạy.

Không chỉ kiểm kê endpoint đang có traffic. Đối tác có thể gửi theo tháng; một job khẩn cấp có thể chỉ chạy một lần; signed URL có thể được tạo từ một workflow khác; một tài khoản cũ vẫn còn quyền dù luồng đã ngừng. Tìm cả scheduled, dormant, manual và emergency transfer.

## 5. Xác thực hai đầu và quản lý danh tính

Truyền tệp an toàn cần xác minh cả bên gửi và bên nhận. Xác thực client không thay thế xác thực server. Nếu client kết nối đến server giả, credential hoặc dữ liệu có thể bị lộ dù client dùng public key authentication.

Các nguyên tắc:

- Dùng danh tính riêng cho từng đối tác, service hoặc workflow.
- Ưu tiên SSH public key/certificate, TLS client certificate, OAuth/workload identity hoặc cơ chế mạnh phù hợp giao thức.
- Xác minh server host key/certificate và hostname; không bỏ qua lỗi certificate hoặc host key mismatch.
- Tránh tài khoản anonymous, guest hoặc credential dùng chung.
- Giới hạn credential theo một endpoint, tenant, thư mục hoặc bucket prefix.
- Lưu private key, token và certificate private key trong secret manager/vault hoặc kho bảo vệ tương đương.
- Có ngày hết hạn, rotation, thu hồi và người chịu trách nhiệm cho từng credential.
- Tách tài khoản transfer khỏi tài khoản quản trị hệ điều hành, database hoặc cloud account.
- Dùng MFA/SSO cho portal và admin console; với automation, dùng workload identity hoặc key/cert riêng được quản lý.

### 5.1. SSH key và host key

Client authentication key chứng minh client có private key tương ứng. Server host key giúp client xác minh endpoint. Đây là hai vai trò khác nhau. Cần quản lý cả hai:

- Private key của client không được lưu trong repository hoặc script plaintext.
- Public key chỉ được cài vào tài khoản/thư mục tương ứng.
- Host key được pin hoặc xác minh qua CA/quy trình tin cậy.
- Thay host key phải có quy trình xác minh ngoài băng, tránh chấp nhận key mới chỉ vì cảnh báo xuất hiện.
- Thu hồi key cũ khi đối tác đổi hệ thống hoặc kết thúc hợp đồng.
- Rà soát key không còn dùng và key có quyền vượt quá luồng transfer.

### 5.2. TLS certificate và mTLS

Với FTPS/HTTPS, client cần kiểm tra certificate chain, hostname, validity period và mục đích sử dụng. mTLS bổ sung client certificate để server xác thực workload/đối tác. Cần quản lý CA, issuance, rotation, revocation và ánh xạ certificate subject/SAN sang partner identity. Không xem việc có certificate hợp lệ là đủ để cấp quyền upload mọi thư mục.

## 6. Authorization theo đối tác, thư mục và object

Sau khi xác thực peer, server phải giới hạn chính xác những thao tác peer được phép thực hiện. Quyền upload vào một thư mục không nên mặc nhiên bao gồm list, download, rename hoặc delete tệp của đối tác khác.

Mô hình quyền nên xác định:

- Đối tác được upload, download hay cả hai?
- Được thao tác trên thư mục/prefix nào?
- Có được list tên tệp hoặc metadata không?
- Có được overwrite, rename, delete hoặc tạo subdirectory không?
- Có thể tải lại tệp đã gửi hay chỉ nhận acknowledgment?
- Có thể truy cập file của tenant khác hoặc workflow khác không?
- Tệp outbound nào được gửi cho đối tác và ai phê duyệt?

Với SFTP, dùng chroot hoặc cơ chế virtual directory phù hợp để giới hạn filesystem view; xác minh quyền OS trên mọi thư mục cha và symlink. Với object storage, giới hạn IAM/resource policy theo bucket, prefix, object và action; không cấp `ListBucket` hoặc wildcard rộng nếu không cần. Với SMB/NFS, kết hợp share/export policy với ACL và quyền filesystem.

### 6.1. Tách thư mục inbound, processing và outbound

Không dùng chung một thư mục có quyền đọc/ghi rộng cho mọi đối tác và mọi workflow. Tách vùng theo partner, tenant, direction và trạng thái, ví dụ:

```text
/transfer/
  /partner-a/
    /inbound/
    /outbound/
    /archive/
  /partner-b/
    /inbound/
    /outbound/
    /archive/
  /internal-processing/
    /quarantine/
    /ready/
```

Đây chỉ là cách tổ chức minh họa. Quyền truy cập phải được thực thi bằng account, filesystem ACL, bucket policy hoặc storage control plane; tên thư mục không tự tạo ra ranh giới bảo mật. Đối tác không được list hoặc truy cập thư mục nội bộ, quarantine hay archive của bên khác.

### 6.2. Path traversal và symlink

Không ghép trực tiếp tên file do client cung cấp vào đường dẫn filesystem. Chuẩn hóa và kiểm tra path sau decode, loại bỏ path separator/encoding bất thường theo policy, dùng object ID do server tạo và bảo đảm đường dẫn cuối nằm trong root được cấp. Kiểm tra symlink, hardlink và race condition giữa kiểm tra với mở file. Khi có thể, dùng API storage thao tác object theo key đã được server quản lý thay vì path tùy ý.

## 7. Network exposure và phân vùng

Endpoint truyền tệp thường được mở cho đối tác hoặc mạng bên ngoài, do đó cần đặt trong vùng tiếp nhận được kiểm soát. Không để transfer server có quyền truy cập rộng vào mạng ứng dụng/data store chỉ vì cần nhận file.

Các nguyên tắc:

- Đặt SFTP/FTPS gateway hoặc MFT edge trong DMZ/transfer zone phù hợp.
- Chỉ mở port/protocol cần thiết từ source range đã đăng ký khi có thể.
- Hạn chế outbound từ transfer server đến đúng destination/port của workflow.
- Tách transfer endpoint khỏi management interface và admin console.
- Dùng private connectivity, VPN hoặc ZTNA cho luồng không cần public access.
- Không cho đối tác route trực tiếp đến database, internal file share hoặc management port.
- Kiểm tra NAT, passive FTPS port range, load balancer và IPv4/IPv6.
- Ghi owner, purpose và expiry cho firewall rule tạm thời.

### 7.1. DMZ và landing zone

Transfer gateway có thể nhận tệp trong DMZ rồi chuyển qua một luồng nội bộ riêng đến staging. Tài khoản đối tác chỉ được ghi vào landing zone; importer nội bộ dùng identity khác để lấy tệp và xử lý. Không mount trực tiếp thư mục inbound vào ứng dụng production với quyền ghi chung.

### 7.2. Outbound control

Một transfer job bị chiếm có thể gửi dữ liệu đến destination ngoài dự kiến. Dùng destination allowlist, DNS/hostname verification, egress firewall/proxy và policy phê duyệt người nhận. Không cho người dùng nhập hostname tùy ý vào cấu hình job có quyền truy cập dữ liệu nhạy cảm.

## 8. Integrity, authenticity và xác nhận transfer

Mã hóa kênh bảo vệ dữ liệu khi truyền nhưng không đủ để chứng minh file hoàn chỉnh hoặc đúng nguồn. Cần xác minh integrity tại điểm nhận và gắn kết quả với một object/file version cụ thể.

Các cơ chế:

- Tính hash như SHA-256 tại sender và receiver, so sánh qua kênh được xác thực.
- Dùng signed manifest chứa file name/ID, hash, size, batch ID, sender, recipient và thời điểm.
- Dùng chữ ký số khi cần xác thực nguồn và chống sửa đổi; quản lý khóa ký/verify riêng.
- Dùng object version hoặc immutable ID để tránh verdict gắn với bản khác.
- Ghi nhận byte count, transfer status và thời điểm hoàn tất.
- Xác minh tệp đã đóng/hoàn tất trước khi consumer xử lý.

Hash không phải chữ ký. Nếu attacker có thể thay cả file và checksum trên cùng kênh, checksum không chứng minh nguồn. HMAC hoặc chữ ký số có thể xác thực manifest nếu key được bảo vệ và phía nhận kiểm tra đúng identity/key version.

### 8.1. Truyền tệp chưa hoàn tất

Không để consumer xử lý tệp trong khi upload còn đang diễn ra. Có thể upload vào tên tạm, sau đó publish/rename khi hoàn tất nếu storage bảo đảm thao tác đó; hoặc dùng completion marker/manifest sau khi xác minh. Với object storage, semantics của rename/atomicity có thể khác filesystem truyền thống; cần dùng version, conditional write hoặc commit marker theo khả năng dịch vụ.

### 8.2. TOCTOU và file replacement

TOCTOU xảy ra khi file được kiểm tra khác với file được xử lý hoặc phát hành. Ví dụ, scanner xác minh object version A nhưng một upload khác ghi đè cùng key trước khi importer đọc. Gắn kết quả scan với file ID, version và hash; consumer phải đọc đúng bản đã kiểm tra. Không chỉ dựa vào tên file, path hoặc timestamp.

## 9. File naming, format và archive handling

Tên file có thể chứa path separator, ký tự điều khiển, Unicode normalization khác nhau hoặc phần mở rộng giả mạo. Không dùng tên file làm danh tính duy nhất. Tạo transfer ID/object ID ở server và giữ tên gốc như metadata đã chuẩn hóa.

Kiểm soát cần có:

- Allowlist định dạng theo nghiệp vụ; không nhận mọi loại file theo mặc định.
- So sánh extension, MIME và file signature khi định dạng hỗ trợ.
- Kiểm tra cấu trúc bằng parser phù hợp; không dựa vào extension đơn lẻ.
- Giới hạn kích thước file, số file, số entry và tổng dung lượng giải nén.
- Giới hạn archive depth, compression ratio, CPU, RAM và timeout.
- Chặn path traversal, absolute path và symlink/hardlink không được phép.
- Xử lý file mã hóa/password-protected theo policy; không tự đánh dấu clean nếu không thể scan.
- Không thực thi macro, script hoặc embedded object khi chỉ cần lưu/đọc dữ liệu.

Archive cần được giải nén trong thư mục tạm riêng, có quota và quyền tối thiểu. Mỗi entry được trích xuất cần được nhận dạng, kiểm tra path và xử lý như một file mới. Không giải nén vào thư mục dùng chung hoặc thư mục được web server phục vụ trực tiếp.

## 10. Landing zone, quarantine và release

Luồng inbound nên tách rõ tệp mới nhận với tệp đã được phê duyệt để xử lý. Một mô hình trạng thái:

- **Receiving:** phiên truyền đang diễn ra; tệp chưa được consumer đọc.
- **Received:** transfer hoàn tất và có ID/version/hash.
- **Quarantined:** tệp được giữ riêng để kiểm tra.
- **Validated:** nguồn, integrity, định dạng và policy cơ bản đã đạt.
- **Released/ready:** tệp cụ thể được phép chuyển đến consumer.
- **Rejected:** tệp vi phạm policy hoặc không thể xử lý an toàn.
- **Revoked:** tệp từng được release nhưng cần thu hồi sau phát hiện mới.
- **Archived/deleted:** tệp đã hết vòng đời theo retention.

Chỉ release sau khi kiểm tra nguồn, quyền, integrity, file type và các bước AV/CDR nếu chính sách yêu cầu. Tệp rejected không nên còn URL công khai hoặc đường truy cập từ consumer thông thường.

### 10.1. Quyền theo trạng thái

| Trạng thái | Đối tác gửi | Importer/scanner | Consumer nghiệp vụ | Operations/security |
|---|---|---|---|---|
| Receiving | Ghi đúng transfer session | Chưa xử lý | Không truy cập | Theo dõi trạng thái |
| Received/quarantined | Không sửa hoặc chỉ được gửi phiên mới theo policy | Đọc đúng object/version | Không truy cập | Review có kiểm soát |
| Validated | Không tự phát hành | Hoàn tất kiểm tra | Chưa truy cập nếu cần approval | Xem bằng chứng |
| Released | Chỉ truy cập theo quyền hợp đồng | Không ghi đè bản đã duyệt | Đọc đúng bản được phép | Có thể thu hồi |
| Rejected/revoked | Không dùng lại object cũ | Phân tích theo quy trình | Không truy cập | Incident/retention workflow |

### 10.2. Không phục vụ trực tiếp file inbound

Không lưu file chưa xác minh trong webroot hoặc bucket public. Nếu cần tải lại, dùng endpoint có authorization hoặc signed URL được giới hạn đến object cụ thể, thời hạn phù hợp và trạng thái hiện tại. Không phát hành URL trước khi policy decision hoàn tất.

## 11. Outbound transfer và chống rò rỉ dữ liệu

Outbound transfer có rủi ro gửi nhầm recipient, tenant hoặc kênh. Trước khi gửi, cần xác minh người nhận, loại dữ liệu, mục đích, quyền chia sẻ và destination đã được phê duyệt.

Các kiểm soát:

- Destination allowlist theo partner, hostname, bucket, account và path.
- Xác minh recipient identity/host key/certificate trước khi gửi.
- Phân loại dữ liệu và áp dụng DLP/redaction/tokenization nếu cần.
- Approval cho dữ liệu nhạy cảm, batch lớn hoặc recipient mới.
- Tách quyền tạo file, phê duyệt nội dung và gửi file.
- Ghi nhận file ID/hash, recipient, thời gian và kết quả transfer.
- Mã hóa file ở cấp nội dung khi cần bảo vệ ngay cả khi lưu tại destination.
- Không gửi password giải mã cùng kênh với file được mã hóa.
- Có quy trình thu hồi/notification khi gửi nhầm hoặc recipient bị xâm phạm.

TLS bảo vệ kênh truyền nhưng recipient vẫn có thể lưu hoặc chuyển tiếp tệp. Với dữ liệu nhạy cảm, cần xem cả quyền sau khi nhận, retention, encryption at rest và hợp đồng chia sẻ.

## 12. Credential, key và secret lifecycle

Transfer credential thường tồn tại lâu trong script hoặc job scheduler. Một private key bị lộ có thể cho phép truy cập liên tục đến khi bị thu hồi. Cần quản lý credential như tài sản có owner và vòng đời.

Nguyên tắc:

- Một key/certificate/identity cho mỗi partner hoặc workflow; tránh reuse giữa nhiều môi trường.
- Lưu secret trong vault/secret manager và cấp cho job qua workload identity khi có thể.
- Không hard-code password/private key trong script, container image, source repository hoặc CI log.
- Phân quyền đọc secret theo job; không cho mọi operator đọc mọi key.
- Rotation theo lịch và theo sự kiện; thu hồi ngay khi nghi ngờ lộ hoặc kết thúc hợp tác.
- Theo dõi expiry của certificate, SSH key/cert và token.
- Rà soát quyền của account sau khi đổi đối tác, endpoint hoặc owner.
- Bảo vệ backup/export của MFT configuration vì có thể chứa credential reference hoặc routing rule nhạy cảm.

Nếu dùng password-based auth theo ngoại lệ, dùng password riêng, lưu trong vault, giới hạn source, bật MFA/gateway nếu hỗ trợ và có rotation/lockout policy. Không gửi password qua cùng kênh truyền file.

## 13. Automation, retry và chống replay

Batch transfer thường tự động retry khi timeout hoặc mất kết nối. Retry có thể tạo file trùng, ghi đè hoặc kích hoạt xử lý nghiệp vụ nhiều lần. Cần định nghĩa idempotency theo transfer ID và file version.

Kiểm soát cần xem xét:

- Transfer ID duy nhất và correlation ID xuyên suốt workflow.
- Idempotency key gắn với source, batch và object version.
- Quy tắc xử lý khi file cùng tên xuất hiện lại.
- Conditional create/overwrite policy và versioning.
- Retry count, backoff, timeout và dead-letter/manual review.
- Completion marker hoặc manifest để phân biệt file hoàn chỉnh.
- Duplicate detection dựa trên ID/hash theo nghiệp vụ.
- Chống replay của signed manifest/webhook bằng timestamp, nonce hoặc event ID.
- Xác nhận kết quả ở receiver trước khi sender xóa bản nguồn.

Không xóa file nguồn ngay sau khi gửi byte cuối cùng nếu chưa có acknowledgment đáng tin và đối soát trạng thái. Ngược lại, không giữ vô thời hạn các bản tạm hoặc failed transfer; đặt retention và cleanup theo policy.

## 14. Logging, audit và giám sát

Audit cần trả lời được ai gửi hoặc nhận tệp, qua giao thức/endpoint nào, file nào, thời điểm nào, identity nào và kết quả ra sao. Không cần ghi nội dung file hoặc credential để đạt khả năng truy vết.

Thông tin nên ghi nhận:

- Transfer ID, file/object ID, hash, size và version.
- Sender/recipient identity, partner ID và tenant đã xác minh.
- Source/destination endpoint, protocol và direction.
- Thời điểm bắt đầu/kết thúc, byte count, status và retry count.
- Authentication result, host verification result và authorization decision.
- File type, validation/scanning result và quarantine reason.
- Actor phê duyệt, change/ticket reference và exception ID.
- Object path/prefix ở dạng metadata đã được kiểm soát.
- Consumer nhận file và downstream job được kích hoạt.

Không ghi password, private key, access token, signed URL đầy đủ hoặc payload nhạy cảm vào log. Dùng structured log, redaction, access control, retention và đồng bộ thời gian. Log transfer server cần được chuyển đến hệ thống tập trung mà account đối tác không thể sửa/xóa.

Các chỉ số và cảnh báo hữu ích:

- Kết nối đến từ IP/identity/host key mới hoặc ngoài dự kiến.
- Nhiều lần authentication failure, key mismatch hoặc certificate expiry.
- Upload/download tăng đột biến hoặc file size bất thường.
- Tạo signed URL cho bucket/object/recipient không nằm trong allowlist.
- File bị overwrite, rename hoặc delete sau khi đã release.
- Transfer job chạy ngoài lịch hoặc retry vượt ngưỡng.
- Tệp được consumer đọc trước khi release.
- Destination outbound thay đổi hoặc dữ liệu nhạy cảm được gửi đến recipient mới.
- Quarantine backlog, parser error, storage quota và transfer failure tăng.
- Credential/key/certificate sắp hết hạn hoặc còn tồn tại sau khi partner offboarding.

## 15. Kiểm thử file transfer có phạm vi

Kiểm thử phải xác định endpoint, partner, account, thư mục/bucket, protocol, source IP, destination và loại file được phép. Dùng tài khoản và tệp thử nghiệm; không tải dữ liệu nhạy cảm thật hoặc file độc hại vào production.

Các bước xác minh phù hợp:

1. Đối chiếu inventory với DNS, firewall/NAT, transfer server, MFT, bucket và scheduler.
2. Xác minh protocol thực tế và cấu hình TLS/SSH; kiểm tra server certificate/host key validation.
3. Kiểm tra identity hợp lệ, identity bị thu hồi và quyền không được phép.
4. Xác minh mỗi partner chỉ truy cập đúng path/prefix và thao tác được cấp.
5. Kiểm tra list/download/delete/overwrite theo policy, không chỉ upload.
6. Xác minh file upload chưa hoàn tất không bị consumer đọc.
7. Kiểm tra hash/manifest, object version và acknowledgment gắn với đúng file.
8. Kiểm tra tên file bất thường, path traversal và symlink bằng fixture an toàn trong lab.
9. Xác minh giới hạn file size, archive entry, expanded size, timeout và quota.
10. Kiểm tra retry, duplicate, replay và xử lý khi kết nối đứt giữa chừng.
11. Xác minh inbound quarantine và outbound destination allowlist.
12. Kiểm tra signed URL expiry, object scope và hành vi overwrite theo provider.
13. Rà soát log redaction, audit completeness và alert.
14. Xác minh key rotation, host key change và quy trình partner offboarding.

Không quét hoặc thử đăng nhập vào endpoint của đối tác ngoài scope. Không thử brute force, khai thác server, tải archive bomb hoặc truyền file độc hại trên production. Nếu cần kiểm tra parser, malware scanning hoặc giới hạn tài nguyên, dùng fixture vô hại và môi trường cách ly được phê duyệt.

## 16. Ưu tiên phát hiện và hướng xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| FTP không mã hóa qua mạng không tin cậy | Lộ credential và nội dung | Chuyển sang SFTP, FTPS hoặc HTTPS được cấu hình đúng |
| Client không xác minh SSH host key/TLS certificate | Kết nối đến server giả hoặc bị MITM | Bật xác minh peer và quản lý trust anchor |
| Dùng key/password chung cho nhiều partner | Khó thu hồi và mở rộng phạm vi khi lộ | Identity riêng, rotation và thu hồi theo partner |
| Tài khoản có quyền shell hoặc truy cập filesystem rộng | Upload có thể trở thành quyền truy cập host | Chroot/virtual directory, least privilege và tắt shell/forwarding |
| Partner có thể list/download/delete file của bên khác | Rò rỉ hoặc phá hoại dữ liệu | Tách account/path/prefix và kiểm tra ACL |
| File được xử lý ngay khi upload chưa hoàn tất | Parser đọc file cắt cụt hoặc trạng thái không nhất quán | Temporary object, completion marker và release gate |
| File inbound lưu trong webroot/public bucket | Tệp chưa kiểm tra bị truy cập công khai | Landing zone private và quarantine |
| Không có hash/version binding | Tệp có thể bị thay sau khi kiểm tra | Hash, immutable object version và release theo đúng version |
| Signed URL quá rộng hoặc thời hạn dài | Bearer URL bị lạm dụng | Scope object/method, expiry ngắn và bảo vệ URL |
| Path traversal hoặc symlink không được kiểm soát | Ghi/đọc ngoài thư mục được cấp | Server-generated object ID, path containment và link policy |
| Archive không giới hạn | Resource exhaustion hoặc path traversal | Giới hạn entry, depth, expanded size và timeout |
| Outbound destination do người dùng nhập tùy ý | Rò rỉ dữ liệu đến server không được phép | Destination allowlist, approval và egress control |
| Retry không idempotent | File trùng hoặc nghiệp vụ chạy nhiều lần | Transfer ID, idempotency, version và reconciliation |
| Không có audit/partner offboarding | Không phát hiện truy cập bất thường hoặc credential cũ | Central audit, owner và quy trình thu hồi |

Ưu tiên cao với endpoint public, credential dùng chung, luồng chứa dữ liệu nhạy cảm, quyền upload vào thư mục được xử lý tự động, outbound đến recipient mới hoặc transfer server có kết nối rộng đến mạng nội bộ. Một giao thức mã hóa tốt không bù được authorization sai hoặc storage policy quá rộng.

## 17. Ví dụ inventory một luồng SFTP inbound

Ví dụ dưới đây mô tả đối tác upload file vào vùng drop riêng, sau đó importer nội bộ lấy file qua một identity khác. Các giá trị chỉ minh họa cấu trúc inventory.

```yaml
file_transfer:
  id: TRANSFER-PARTNER-A-IN-001
  purpose: receive-daily-settlement-files
  direction: inbound-push
  partner:
    id: partner-a
    owner_team: partner-integrations
    identity: partner-a-sftp-user
  endpoint:
    protocol: sftp
    hostname: transfer.example.internal
    port: 22
    exposure: restricted-transfer-zone
    source_allowlist: partner-a-approved-egress
    host_key_verification: pinned-and-managed
  authentication:
    client_identity: dedicated-ssh-public-key
    private_key_storage: managed-secret-vault
    shell_access: disabled
    port_forwarding: disabled
  authorization:
    upload_path: /partner-a/inbound/
    list_scope: partner-a-only
    download: prohibited
    delete: prohibited
    overwrite: prohibited
  storage:
    landing_zone: private-partner-drop
    quarantine: isolated-file-quarantine
    object_versioning: enabled
    public_access: disabled
  file_policy:
    allowed_types:
      - csv
    max_size: policy-defined
    archive_files: rejected
    checksum_manifest: required
  processing:
    completion_marker: required
    consumer_before_release: prohibited
    malware_and_schema_validation: required
    importer_identity: partner-a-importer-limited
  integrity:
    server_side_hash: required
    bind_to_object_version: true
    duplicate_detection: enabled
  observability:
    audit: enabled
    credential_values_in_logs: prohibited
    alert_on_new_source: enabled
  lifecycle:
    state: active
    credential_review: policy-defined
    last_reviewed: "2026-11-28"
```

Khi xác minh, cần kiểm tra user SFTP thực sự bị giới hạn trong đúng thư mục, không có shell/port forwarding, không thể list hoặc đọc file của partner khác, key được quản lý riêng, host key được client xác minh và importer chỉ đọc object đã hoàn tất. Các trường `policy-defined` phải được đối chiếu với cấu hình thật.

## 18. Ví dụ luồng outbound có phê duyệt

Với outbound, tệp nên được tạo trong vùng export, kiểm tra dữ liệu và recipient, sau đó mới chuyển đến endpoint đã đăng ký.

```mermaid
flowchart TD
    A[Approved export job] --> B[Create immutable export object]
    B --> C[Classify and validate data]
    C --> D[Recipient and destination authorization]
    D --> E{Approval required?}
    E -->|Yes| F[Owner approval and audit]
    E -->|No| G[Transfer service]
    F --> G
    G --> H[Verify TLS certificate or SSH host key]
    H --> I[Transfer and verify checksum]
    I --> J[Receiver acknowledgment]
    J --> K[Record delivery and retention state]
```

Approval có thể không cần cho mọi file nhỏ, nhưng phải được quy định theo data class, recipient mới, loại thao tác và mức tác động. Không cho export job tự thay destination hoặc gửi đến hostname tùy ý chỉ dựa trên giá trị trong payload.

## 19. Vòng đời partner và quản lý thay đổi

Luồng file transfer thường tồn tại lâu hơn dự án tạo ra nó. Đối tác có thể đổi IP, hostname, host key, certificate, nhân sự, thư mục hoặc hệ thống nhận. Nếu không cập nhật inventory, cấu hình cũ có thể trở thành đường truy cập không còn owner.

Một vòng đời tham khảo:

1. **Đăng ký:** ghi business purpose, partner, owner, data class và direction.
2. **Thiết kế:** chọn protocol, endpoint, network zone, identity và storage zone.
3. **Phê duyệt:** xác nhận path, action, recipient, retention và kiểm soát dữ liệu.
4. **Cấp credential:** tạo key/certificate riêng, lưu trong vault và thiết lập rotation.
5. **Triển khai:** cấu hình allowlist, ACL, landing zone, validation và audit.
6. **Vận hành:** theo dõi transfer, file integrity, retry, recipient và quota.
7. **Rà soát:** kiểm tra key/cert, endpoint, source range, quyền và mục đích còn cần.
8. **Thay đổi:** xác minh ngoài băng host key/certificate mới, cập nhật DNS/firewall và test có phạm vi.
9. **Offboarding:** dừng job, thu hồi credential, xóa route/ACL, xử lý file còn tồn và xác nhận không còn truy cập.

Các thay đổi cần kích hoạt rà soát gồm partner mới, đổi endpoint, host key/certificate rotation, thêm thư mục/bucket prefix, đổi data class, thêm outbound recipient, thay MFT agent, mở firewall, thay retention hoặc thay workflow tự động. Ngoại lệ cần owner, lý do, scope, kiểm soát bù và ngày hết hạn.

## 20. Checklist kiểm kê file transfer

- [ ] Đã liệt kê mọi luồng inbound/outbound, push/pull, manual và scheduled.
- [ ] Mỗi luồng có business purpose, partner, owner, data class và consumer.
- [ ] Protocol thực tế được xác định chính xác: SFTP, FTPS, HTTPS, SMB, NFS, rsync hoặc object API.
- [ ] FTP không mã hóa không được dùng qua mạng không tin cậy.
- [ ] Client xác minh SSH host key hoặc TLS certificate/hostname.
- [ ] Mỗi partner/workflow có identity, key/certificate riêng và vòng đời rõ ràng.
- [ ] Private key, token và signed URL không nằm trong source, script hoặc log.
- [ ] Authorization giới hạn upload/download/list/delete/overwrite theo partner, tenant và path.
- [ ] SFTP user không có shell/forwarding nếu không cần; filesystem view được giới hạn.
- [ ] Bucket/share/prefix private và ACL được kiểm tra cả ở storage lẫn filesystem.
- [ ] Transfer gateway nằm trong network zone phù hợp; ingress/egress có allowlist.
- [ ] Inbound file được giữ trong landing/quarantine; không được consumer đọc trước release.
- [ ] File type, size, archive, path, symlink và parser policy được xác định.
- [ ] Hash/signature/manifest và object version gắn với đúng file được xử lý.
- [ ] Upload hoàn tất có completion marker hoặc cơ chế publish an toàn.
- [ ] Retry, duplicate, replay, overwrite và acknowledgment có quy tắc rõ ràng.
- [ ] Outbound recipient/destination được allowlist và phê duyệt theo data class.
- [ ] Signed URL có scope và expiry phù hợp; không giả định one-time nếu chưa hỗ trợ.
- [ ] Credential rotation, host key/certificate change và partner offboarding có quy trình.
- [ ] Audit ghi sender, recipient, endpoint, file ID/hash, trạng thái và actor.
- [ ] Log không chứa password, private key, token, signed URL đầy đủ hoặc payload nhạy cảm.
- [ ] Kiểm thử chỉ dùng endpoint, partner, account, file và môi trường trong phạm vi được duyệt.
- [ ] Ngoại lệ có owner, lý do, thời hạn và kiểm soát thay thế.

## Kết luận

File transfer là một bề mặt tích hợp có thể nhận hoặc phát tán dữ liệu giữa người dùng, hệ thống nội bộ, đối tác và cloud. Kiểm kê cần bao gồm endpoint, protocol, danh tính hai đầu, quyền theo thư mục/object, đường mạng, landing zone, automation và recipient. SFTP/FTPS/HTTPS chỉ bảo vệ tốt khi peer được xác minh và authorization được giới hạn; hash cần gắn với object version, còn chữ ký hoặc HMAC mới cung cấp bằng chứng nguồn khi key được quản lý đúng. Tách inbound, quarantine, ready và outbound; không xử lý file chưa hoàn tất; giới hạn path/archive; dùng idempotency, acknowledgment và audit giúp ngăn ghi nhầm, replay và rò rỉ dữ liệu. Quản lý key, host key, certificate, partner và ngoại lệ theo vòng đời bảo đảm mỗi luồng transfer có owner, phạm vi và bằng chứng kiểm soát.
