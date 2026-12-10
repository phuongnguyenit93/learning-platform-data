# Khả năng truy cập backup, secret, DNS và dịch vụ danh tính

Một kế hoạch khôi phục thảm họa có thể mô tả rất rõ cách phục hồi database và khởi động ứng dụng, nhưng vẫn thất bại nếu đội vận hành không truy cập được bản backup, không lấy được khóa giải mã, không phân giải được tên miền hoặc không đăng nhập được vào hệ thống quản trị. Những thành phần này thường được xem là hạ tầng hỗ trợ, trong khi trên thực tế chúng là các dependency cần thiết để bắt đầu và hoàn tất quá trình phục hồi.

Kiểm thử độ tin cậy cần chứng minh rằng môi trường khôi phục có thể tiếp cận các tài nguyên thiết yếu bằng danh tính hợp lệ, qua đường mạng và DNS phù hợp, đồng thời sử dụng được bản backup và các khóa cần thiết. Việc một bucket backup tồn tại, một vault còn chạy hoặc một DNS record vẫn hiển thị trong giao diện quản trị chưa đủ chứng minh hệ thống có thể phục hồi. Cần thử từ đúng môi trường DR, bằng đúng quyền, network path và quy trình mà đội vận hành sẽ sử dụng khi sự cố xảy ra.

## 1. Nhìn khôi phục thảm họa như một chuỗi phụ thuộc

Phục hồi dịch vụ thường cần nhiều lớp hoạt động cùng lúc:

1. Người vận hành có thể xác thực và truy cập công cụ điều phối.
2. Môi trường DR có kết nối mạng đến các dịch vụ hạ tầng cần thiết.
3. DNS phân giải đúng các endpoint nội bộ và bên ngoài.
4. Dịch vụ danh tính cấp được quyền cho người vận hành, máy và workload.
5. Secret, chứng chỉ và khóa mã hóa có thể được truy xuất an toàn.
6. Kho backup có thể được truy cập, xác minh và đọc dữ liệu.
7. Database, storage và các thành phần ứng dụng được khôi phục theo thứ tự phụ thuộc.
8. Traffic được định tuyến đến dịch vụ đã phục hồi và các SLI đạt tiêu chí.

Một chuỗi phụ thuộc có thể hình dung như sau:

| Lớp | Thành phần | Câu hỏi cần trả lời |
|---|---|---|
| Quyền vận hành | Tài khoản khẩn cấp, MFA, quyền quản trị | Đội phục hồi có thể đăng nhập khi SSO chính bị gián đoạn không? |
| Kết nối | VPN, private link, route, firewall, proxy | Môi trường DR có đường đi đến backup, vault, DNS và identity endpoint không? |
| Định danh | IdP, directory, federation, service account | Người và workload có thể xác thực, nhận đúng quyền không? |
| DNS | Authoritative DNS, recursive resolver, private zone | Tên miền cần thiết có phân giải đúng trong môi trường phục hồi không? |
| Secret và khóa | Vault, KMS, HSM, chứng chỉ | Có thể lấy credential và giải mã backup mà không phụ thuộc vào site bị mất không? |
| Backup | Repository, catalog, metadata, immutable copy | Có thể tìm, đọc, kiểm tra và khôi phục đúng điểm dữ liệu không? |
| Dữ liệu và ứng dụng | Database, object storage, queue, service | Có thể phục hồi theo đúng thứ tự và kiểm tra tính nhất quán không? |
| Phục vụ traffic | Load balancer, routing, certificate | Người dùng có thể truy cập dịch vụ đã khôi phục không? |

Các lớp có thể phụ thuộc lẫn nhau. Ví dụ, muốn truy cập vault cần DNS và identity; muốn đăng nhập identity có thể cần DNS và chứng chỉ; muốn đọc backup mã hóa cần credential truy cập repository và khóa KMS. Nếu mọi thông tin khôi phục đều nằm trong cùng một vùng bị sự cố, đội vận hành có thể rơi vào vòng phụ thuộc không thể tự tháo gỡ.

Hãy lập dependency graph từ các bước thực tế của runbook. Với mỗi bước, ghi rõ dịch vụ nào phải sẵn sàng, endpoint nào được gọi, danh tính nào được dùng, secret hoặc key nào cần và nơi lưu bằng chứng. Tập trung tìm các dependency bootstrap: những thành phần phải hoạt động trước khi có thể khôi phục các thành phần còn lại.

## 2. Kiểm chứng khả năng truy cập backup

### 2.1. Có bản backup không đồng nghĩa có thể restore

Một bản backup chỉ hữu ích khi có thể tìm thấy, đọc được, xác minh tính toàn vẹn, giải mã và khôi phục trong thời gian cho phép. Các lỗi thường gặp gồm:

- Repository nằm trong vùng hoặc tài khoản bị ảnh hưởng bởi cùng thảm họa.
- Backup có tồn tại nhưng credential truy cập đã hết hạn hoặc chỉ được lưu trong hệ thống chính.
- Catalog, manifest hoặc metadata cần để xác định chuỗi backup bị mất.
- Bản backup phụ thuộc vào các bản incremental trước đó không còn truy cập được.
- Object bị mã hóa nhưng khóa giải mã hoặc quyền KMS không khả dụng.
- Bản sao đã replicate nhưng chưa hoàn tất hoặc bị hỏng.
- Dữ liệu đọc được nhưng không nhất quán với ứng dụng vì backup không có application-consistent snapshot.
- Băng thông, quota hoặc giới hạn API khiến restore kéo dài vượt RTO.

Do đó, kiểm thử cần đi hết đường từ xác định recovery point đến khởi động dữ liệu đã phục hồi. Một thao tác liệt kê object thành công chỉ chứng minh quyền liệt kê; không chứng minh có thể tải nội dung, giải mã và restore.

### 2.2. Vị trí, tính độc lập và khả năng chống xóa

Xác minh backup được lưu ở vị trí đáp ứng chiến lược DR: khác vùng, khác failure domain hoặc khác tài khoản quản trị khi cần. Nếu backup và hệ thống chính dùng chung danh tính quản trị, khóa, network path hoặc quyền xóa, một sự cố bảo mật có thể ảnh hưởng cả hai.

Với backup quan trọng, kiểm tra các cơ chế như:

- Bản sao ngoài vùng hoặc ngoài tài khoản vận hành chính.
- Immutable retention hoặc object lock theo chính sách.
- Quyền xóa tách biệt với quyền đọc và quyền ghi backup.
- Kiểm soát thay đổi retention và audit trail.
- Bản sao offline hoặc air-gapped nếu mô hình đe dọa yêu cầu.
- Cơ chế phát hiện backup bị xóa, bị mã hóa lại hoặc bị thay đổi bất thường.

Không nên chỉ xác minh cờ immutable trong cấu hình. Hãy kiểm tra quyền thực tế: tài khoản backup, tài khoản restore và tài khoản quản trị có thể thực hiện những thao tác nào; thời hạn bảo vệ còn hiệu lực bao lâu; quy trình khôi phục có cần phê duyệt bổ sung không.

### 2.3. Kiểm tra quyền và network path từ môi trường DR

Thực hiện kiểm tra từ máy, subnet, account hoặc cluster dự kiến dùng để phục hồi. Một tài khoản có quyền đọc backup từ production subnet chưa chắc có quyền tương tự từ DR subnet.

Xác minh:

- DNS của repository endpoint phân giải được từ môi trường DR.
- Route, firewall, security group, proxy và private endpoint cho phép kết nối.
- TLS certificate của endpoint còn hiệu lực và được trust.
- Danh tính phục hồi có đúng quyền đọc object, manifest và metadata.
- Quota, rate limit và giới hạn số kết nối không ngăn việc tải dữ liệu lớn.
- Kết nối không phụ thuộc vào một VPN hoặc gateway duy nhất nằm trong failure domain chính.

Kiểm tra cả thao tác đọc một object nhỏ và tải một tập backup đại diện. Với dữ liệu lớn, tốc độ thực tế và khả năng truyền liên tục quan trọng hơn việc một request thử nghiệm ngắn thành công.

### 2.4. Kiểm tra tính toàn vẹn và khả năng phục hồi

Một lượt restore thử nên xác minh:

1. Tìm được đúng backup theo thời điểm hoặc recovery point đã chọn.
2. Catalog và manifest đọc được, chuỗi full/incremental hợp lệ.
3. Checksum hoặc cơ chế integrity validation đạt yêu cầu.
4. Có thể tải dữ liệu đầy đủ qua đường mạng DR.
5. Có đủ khóa và quyền để giải mã.
6. Database hoặc ứng dụng có thể phục hồi dữ liệu.
7. Kiểm tra schema, số bản ghi, quan hệ và các bất biến nghiệp vụ.
8. Ghi lại thời gian từng giai đoạn để tính RTO.

Với database, cần xác định backup là crash-consistent hay application-consistent, có cần transaction log hoặc point-in-time recovery hay không. Với object storage, kiểm tra version, retention, metadata và liên kết giữa object. Với hệ thống nhiều thành phần, kiểm tra khả năng khôi phục về một mốc tương thích giữa database, file và message.

### 2.5. Đo tốc độ phục hồi và dung lượng cần thiết

Thời gian restore phụ thuộc kích thước dữ liệu, số object, tốc độ đọc, băng thông, giải nén, giải mã, IOPS, số worker và bước recovery của ứng dụng. Ghi lại:

- Thời điểm bắt đầu yêu cầu restore.
- Thời điểm bắt đầu đọc backup.
- Thời gian tải, giải mã và xác minh.
- Thời gian import hoặc replay log.
- Thời điểm database sẵn sàng nhận truy vấn.
- Thời điểm ứng dụng vượt qua kiểm tra nghiệp vụ.

Không chỉ kiểm tra tốc độ trung bình. Hãy xem throughput theo thời gian, retry, throttling, queue và các điểm nghẽn. Một restore có thể bắt đầu nhanh nhưng chậm dần khi gặp giới hạn API hoặc I/O.

## 3. Secret, chứng chỉ và khóa mã hóa

### 3.1. Phân biệt secret với encryption key

Secret thường là thông tin xác thực hoặc dữ liệu nhạy cảm như mật khẩu, API token, private key, connection string và credential của service account. Encryption key là khóa dùng để mã hóa hoặc giải mã dữ liệu. Một số hệ thống lưu secret trong vault và dùng KMS/HSM để bảo vệ khóa mã hóa của secret đó.

Khi phục hồi, có thể cần nhiều lớp khóa:

- Credential để truy cập backup repository.
- Secret để xác thực database, storage, broker hoặc cloud API.
- Khóa KMS/HSM để giải mã data encryption key.
- Chứng chỉ và private key để thiết lập TLS hoặc mutual TLS.
- Khóa ký hoặc DNSSEC key nếu quy trình khôi phục DNS yêu cầu.

Nếu một lớp không truy cập được, các lớp phía sau có thể không sử dụng được dù dữ liệu vẫn còn nguyên.

### 3.2. Tránh vòng phụ thuộc khi truy cập vault

Một tình huống nguy hiểm là secret để truy cập vault lại chỉ được lấy từ vault đang không thể truy cập. Ví dụ, service account cần token do identity provider chính cấp, nhưng identity provider lại phụ thuộc vào database hoặc DNS trong site bị mất.

Thiết kế recovery cần có bootstrap path được kiểm soát:

- Tài khoản hoặc credential khẩn cấp được lưu theo cơ chế độc lập, bảo vệ mạnh và có quy trình truy cập rõ ràng.
- Có thể xác thực đến control plane hoặc vault phục hồi mà không cần hệ thống đang bị sự cố.
- Có bản sao hoặc cơ chế recovery cho khóa cần giải mã backup.
- Quyền khẩn cấp có phạm vi tối thiểu, thời hạn và audit.
- Có quy trình xoay vòng hoặc thu hồi credential sau khi khôi phục.

Bootstrap credential không nên là một mật khẩu dùng chung không thời hạn. Cần xác định người được quyền truy cập, cơ chế phê duyệt, cách ghi nhận, thời hạn sử dụng, nơi lưu và quy trình kiểm tra định kỳ. Thử nghiệm chỉ dùng secret giả lập hoặc tài khoản thử nghiệm; không đưa giá trị bí mật vào log, ticket hoặc tài liệu báo cáo.

### 3.3. Kiểm tra KMS/HSM và khả năng giải mã

Backup mã hóa có thể không khôi phục được nếu khóa đã bị xóa, vô hiệu hóa, hết quyền truy cập hoặc nằm trong vùng không khả dụng. Kiểm tra:

- Khóa đang ở trạng thái sử dụng được và đúng phiên bản.
- Chính sách key policy, IAM role và grant cho phép danh tính DR thực hiện thao tác giải mã.
- Endpoint KMS/HSM có thể truy cập qua network path DR.
- Quota, throttling và giới hạn request không làm chậm restore quá mức.
- Quy trình key rotation giữ lại các phiên bản cần để giải mã backup cũ.
- Có bản sao hoặc quy trình phục hồi khóa theo chính sách của hệ thống.
- Các thao tác giải mã được audit và không cấp quyền rộng hơn cần thiết.

Một key mới có thể mã hóa dữ liệu mới nhưng không thay thế được key cũ nếu backup trước đó được mã hóa bằng key cũ. Vì vậy, phải thử giải mã một backup thực tế đã chọn, với quyền và key version đúng như quy trình phục hồi.

### 3.4. Secret rotation và chứng chỉ hết hạn

Một bài DR dài hạn có thể thất bại do secret hoặc certificate hết hạn giữa lúc phục hồi. Hãy kiểm tra:

- Thời hạn credential đủ bao phủ thời gian restore và thời gian vận hành sau phục hồi.
- Token có được refresh từ môi trường DR không?
- Certificate chain, CA bundle và đồng hồ hệ thống có hợp lệ không?
- Secret mới đã được phân phối đến mọi thành phần cần thiết chưa?
- Các phiên bản ứng dụng cũ và mới có cùng khả năng đọc secret không?
- Khi xoay vòng, có khoảng thời gian mà cả credential cũ và mới đều được chấp nhận theo kế hoạch không?

Không giả định mọi secret đều có thể refresh tự động. Một số private key hoặc credential bootstrap cần quy trình cấp lại có kiểm soát. Kịch bản nên bao gồm credential sắp hết hạn, credential đã bị thu hồi và vault tạm thời không khả dụng.

## 4. DNS và khả năng định tuyến trong môi trường DR

### 4.1. Các lớp DNS cần kiểm tra

Một ứng dụng có thể phụ thuộc vào:

- **Authoritative DNS:** nơi quản lý bản ghi chính thức của domain.
- **Recursive resolver:** máy chủ phân giải mà client hoặc workload sử dụng.
- **Private DNS zone:** tên miền nội bộ cho database, vault, storage hoặc service discovery.
- **Public DNS:** tên miền người dùng truy cập từ Internet.
- **Split-horizon DNS:** cùng một tên có câu trả lời khác nhau tùy mạng hoặc vị trí.
- **DNSSEC:** chữ ký xác thực dữ liệu DNS nếu domain sử dụng.
- **Registrar và quyền quản trị domain:** nơi quản lý quyền sở hữu, nameserver và thay đổi delegation.

Kiểm tra một public record từ laptop không chứng minh workload trong private subnet có thể phân giải tên nội bộ. Tương tự, truy cập được giao diện quản trị DNS không chứng minh resolver đang dùng đã nhận bản ghi mới.

### 4.2. Kiểm tra record, TTL và cache

Khi failover, DNS có thể được dùng để chuyển endpoint hoặc vùng phục vụ. Hãy xác minh:

- Record A/AAAA, CNAME, SRV hoặc loại record cần thiết trỏ đến đích đúng.
- TTL phù hợp với mục tiêu chuyển đổi và đặc tính client.
- Resolver thực tế đã nhận câu trả lời mới.
- Cache dương và cache âm không giữ kết quả cũ quá lâu.
- Ứng dụng không giữ IP hoặc connection pool cũ vượt thời gian cho phép.
- Private zone và public zone nhất quán với kiến trúc dự kiến.

TTL thấp không bảo đảm mọi client chuyển đổi ngay. Resolver có thể áp dụng giới hạn cache riêng; ứng dụng có thể cache DNS lâu hơn; connection đang mở có thể tiếp tục dùng endpoint cũ. Đo thời gian chuyển đổi từ client và workload thực tế, không chỉ xem cấu hình TTL.

### 4.3. DNSSEC, chứng chỉ và quyền quản trị domain

Nếu domain sử dụng DNSSEC, thay đổi nameserver hoặc bản ghi ký phải giữ được chuỗi xác thực. DS record ở registrar và DNSKEY ở authoritative DNS cần tương thích. Một cấu hình sai có thể khiến resolver xác thực từ chối câu trả lời dù bản ghi tồn tại.

Kiểm tra thêm:

- Có thể truy cập tài khoản quản trị domain và nhà cung cấp DNS khi SSO chính bị lỗi không?
- Người có quyền thay đổi record có đúng vai trò và có phê duyệt không?
- DNSSEC signing key và quy trình rollover có được bảo vệ và phục hồi không?
- Certificate cho endpoint DR có đúng hostname và chain tin cậy không?
- Certificate automation có phụ thuộc DNS challenge hoặc identity service đang bị sự cố không?

Không nên thử thay đổi registrar hoặc DNS production một cách tùy tiện. Hãy dùng domain thử nghiệm, zone thử nghiệm hoặc cơ chế diễn tập được phê duyệt để kiểm tra quy trình và quyền.

### 4.4. Kiểm tra từ đúng góc nhìn

Thực hiện phân giải và kết nối từ:

- Máy quản trị DR.
- Workload hoặc subnet phục hồi.
- Client bên ngoài nếu dịch vụ cần phục vụ Internet.
- Các vùng còn lại nếu ứng dụng đa vùng.

Ghi lại resolver được dùng, câu trả lời, TTL còn lại, thời điểm truy vấn, endpoint kết nối thực tế và kết quả TLS. Kiểm tra cả tên nội bộ lẫn public endpoint. Một DNS record đúng nhưng firewall hoặc route sai vẫn khiến dịch vụ không thể truy cập.

## 5. Dịch vụ danh tính và quyền truy cập khẩn cấp

### 5.1. Các dependency về identity

Dịch vụ có thể dùng một hoặc nhiều thành phần:

- Directory như Active Directory hoặc LDAP.
- Identity provider cho SSO và federation.
- Dịch vụ MFA hoặc thiết bị xác thực.
- Hệ thống quản lý service account và workload identity.
- Certificate authority hoặc dịch vụ cấp chứng chỉ.
- Hệ thống cấp quyền cloud/IAM và policy engine.

Nếu identity provider chính không khả dụng, người vận hành có thể không đăng nhập được console, vault, backup hoặc DNS. Workload cũng có thể không lấy được token để truy cập dependency dù process vẫn đang chạy.

### 5.2. Kiểm tra đường đăng nhập của người vận hành

Trong môi trường thử nghiệm, xác minh:

- Tài khoản khẩn cấp có thể đăng nhập theo quy trình đã phê duyệt khi SSO chính không hoạt động.
- MFA hoặc phương thức xác thực dự phòng thực sự sẵn sàng và không phụ thuộc vào cùng hệ thống lỗi.
- Quyền đủ để thực hiện các bước DR nhưng không rộng hơn mức cần thiết.
- Quy trình phê duyệt và ghi audit hoạt động trong tình huống khẩn cấp.
- Có thể truy cập runbook và thông tin liên lạc khi công cụ cộng tác chính bị gián đoạn.
- Sau diễn tập, quyền tạm thời được thu hồi hoặc giảm về mức bình thường.

Tài khoản break-glass là cơ chế truy cập khẩn cấp, không phải lối tắt bỏ qua kiểm soát. Phải có người chịu trách nhiệm, quy trình kiểm tra định kỳ, lưu trữ an toàn, giám sát sử dụng và kiểm tra sau sự cố. Không lưu thông tin đăng nhập thật trong bài học hoặc log thử nghiệm.

### 5.3. Kiểm tra workload identity và service account

Không chỉ người vận hành cần đăng nhập. Ứng dụng, agent backup, restore worker, database và pipeline triển khai có thể cần workload identity hoặc service account.

Xác minh:

- Danh tính được cấp ở môi trường DR có đúng audience, issuer và trust relationship không?
- Token có thể được cấp và refresh khi identity provider chính bị gián đoạn không?
- Role hoặc policy cho phép đúng hành động: đọc backup, giải mã, ghi vào storage phục hồi và truy cập dependency.
- Credential không gắn cứng với instance hoặc subnet của site chính.
- Service account không bị vô hiệu hóa khi chuyển vùng hoặc đổi project/account.
- Quyền tạm thời được thu hồi sau khi hoàn tất.

Thử ít nhất một thao tác end-to-end bằng workload identity thực tế trong môi trường DR. Việc xem policy trong giao diện quản trị chỉ chứng minh cấu hình được khai báo, chưa chứng minh token thực tế được cấp và quyền được áp dụng.

## 6. Kiểm tra các vòng phụ thuộc và kịch bản kết hợp

Một dependency có thể hoạt động riêng lẻ nhưng vẫn không truy cập được khi một thành phần khác bị lỗi. Ví dụ:

| Thành phần cần phục hồi | Dependency ẩn | Câu hỏi kiểm chứng |
|---|---|---|
| Backup repository | DNS, network, service account, credential | Có đọc được backup từ DR khi site chính mất không? |
| Vault | DNS, identity, KMS/HSM, TLS | Có đăng nhập và lấy được secret cần thiết khi SSO chính lỗi không? |
| KMS/HSM | IAM, endpoint, network, key policy | Có giải mã được backup cũ bằng key version đúng không? |
| DNS quản trị | Registrar, identity, MFA, signing key | Có thể cập nhật record hoặc delegation khi control plane chính không truy cập được không? |
| Database restore | Backup, KMS, secret, DNS, storage | Có khôi phục và mở database mà không cần gọi ngược về site chính không? |
| Ứng dụng sau restore | Identity, secret, DNS, certificate, database | Workload có xác thực và kết nối được toàn bộ dependency không? |

Thiết kế bài kiểm thử theo cấp độ:

1. **Kiểm tra từng dependency:** xác minh endpoint, quyền và thao tác cơ bản.
2. **Kiểm tra chuỗi bootstrap:** dùng quyền khẩn cấp để truy cập identity/vault/KMS, sau đó đọc backup.
3. **Kiểm tra restore end-to-end:** phục hồi một tập dữ liệu đại diện trong môi trường DR và khởi động ứng dụng.
4. **Kiểm tra sự cố dependency:** làm một thành phần không khả dụng, ví dụ identity provider hoặc DNS chính, rồi chạy lại các bước phụ thuộc.
5. **Kiểm tra kết hợp có kiểm soát:** mô phỏng failure domain chính không truy cập được trong khi đội vận hành phải dùng backup và credential độc lập.

Không nên bắt đầu bằng việc làm hỏng đồng thời mọi dependency. Hãy xác định từng vòng phụ thuộc, thử từng lỗi, sau đó mới kết hợp các tình huống đã hiểu rõ. Điều này giúp xác định nguyên nhân khi một bước phục hồi thất bại.

## 7. Xây dựng kịch bản DR có thể đo lường

### Bước 1: Chọn mục tiêu và phạm vi phục hồi

Xác định dịch vụ, dữ liệu, vùng và failure domain cần phục hồi. Ghi rõ mục tiêu RTO, RPO, SLI/SLO, các dependency bắt buộc và các bước được phép thực hiện thủ công. Phân biệt mục tiêu khôi phục một database với mục tiêu khôi phục toàn bộ dịch vụ cho người dùng.

### Bước 2: Lập dependency map

Với từng bước trong runbook, ghi:

- Tên dịch vụ và endpoint.
- DNS zone/resolver được sử dụng.
- Danh tính người hoặc workload.
- Secret, certificate hoặc key version cần thiết.
- Network path, port và policy.
- Failure domain và vị trí bản sao dự phòng.
- Người/phê duyệt cần thiết.
- Bằng chứng thành công.

Đánh dấu các thành phần bootstrap và các dependency có chung failure domain với hệ thống chính.

### Bước 3: Xác minh quyền và kết nối từ DR

Đăng nhập bằng tài khoản diễn tập, lấy token workload, phân giải DNS và kết nối tới repository, vault, KMS và các endpoint cần thiết. Dùng thao tác có ý nghĩa như đọc manifest, giải mã một mẫu backup hoặc truy xuất secret thử nghiệm. Ghi lại danh tính, quyền được sử dụng, thời gian và kết quả.

### Bước 4: Thực hiện restore thực tế

Chọn recovery point đại diện. Tìm backup, xác minh chuỗi, tải, kiểm tra checksum, giải mã và restore vào môi trường cách ly. Đối soát dữ liệu, khởi động ứng dụng và chạy kiểm tra end-to-end. Không ghi đè production trong một diễn tập thông thường.

### Bước 5: Đo các mốc RTO/RPO

Ghi thời điểm bắt đầu sự cố, thời điểm đội vận hành có thể đăng nhập, thời điểm truy cập backup thành công, thời điểm giải mã, thời điểm dữ liệu sẵn sàng và thời điểm dịch vụ đạt tiêu chí phục vụ. RTO phải tính đến khi dịch vụ thực sự phục vụ đúng yêu cầu.

Để đo RPO, so sánh recovery point được khôi phục với các giao dịch đã được xác nhận trước sự cố. Kiểm tra dữ liệu thiếu, trùng và chưa xác định. Không suy ra RPO từ timestamp của file backup nếu chưa đối soát dữ liệu nghiệp vụ.

### Bước 6: Kiểm tra quy trình kết thúc

Sau diễn tập, thu hồi quyền tạm thời, xoay vòng credential thử nghiệm nếu cần, xác minh log/audit, xóa dữ liệu thử theo chính sách và ghi nhận các thay đổi DNS hoặc routing đã thực hiện. Đảm bảo môi trường không còn ở trạng thái failover ngoài ý muốn.

## 8. Ví dụ: khôi phục dịch vụ đơn hàng khi vùng chính mất

Giả sử dịch vụ đơn hàng chạy ở vùng A. Backup được lưu ở vùng B trong một tài khoản lưu trữ riêng. Secret nằm trong vault, khóa dữ liệu do KMS quản lý, DNS nội bộ dùng private zone và người vận hành đăng nhập qua SSO.

Khi vùng A không thể truy cập, đội phục hồi phát hiện một vấn đề: SSO chính và vault đều phụ thuộc vào endpoint chỉ có ở vùng A. Dù backup ở vùng B còn nguyên, đội không lấy được credential để đọc repository và khóa để giải mã dữ liệu.

Một thiết kế DR có thể giải quyết vòng phụ thuộc bằng cách:

- Duy trì đường truy cập khẩn cấp được kiểm soát đến control plane và repository.
- Có identity/bootstrap path độc lập với site chính.
- Cho phép workload DR nhận role giới hạn để đọc backup và gọi KMS.
- Bảo vệ key version cần thiết và kiểm tra khả năng giải mã định kỳ.
- Có DNS/resolver dự phòng cùng quyền quản trị domain phù hợp.
- Lưu runbook và hướng dẫn phê duyệt ở nơi vẫn truy cập được khi công cụ nội bộ chính bị lỗi.

Kịch bản kiểm thử:

1. Giả lập vùng A mất kết nối.
2. Người vận hành đăng nhập bằng quy trình khẩn cấp trong môi trường diễn tập.
3. Môi trường DR phân giải repository, vault, KMS và database endpoint.
4. Workload identity được cấp role đọc backup và giải mã.
5. Restore một recovery point đã chọn, xác minh checksum và dữ liệu.
6. Khởi động database và ứng dụng trong môi trường DR.
7. Cập nhật DNS/routing trên zone thử nghiệm và kiểm tra từ client.
8. Đo thời gian từ lúc bắt đầu phục hồi đến khi các giao dịch kiểm thử hoạt động đúng.
9. Thu hồi quyền diễn tập và đối chiếu audit.

Giả sử backup tải xong trong 18 phút, giải mã và restore mất 32 phút, ứng dụng khởi động mất 6 phút, nhưng đội vận hành mất 25 phút mới truy cập được identity và vault. Tổng RTO không thể chỉ tính 56 phút của các bước dữ liệu và ứng dụng; thời gian chờ quyền truy cập cũng là một phần của quá trình phục hồi. Cần xem các giai đoạn song song hay tuần tự trong runbook để tính tổng thời gian thực tế, không cộng máy móc các bước có thể diễn ra đồng thời.

## 9. Tiêu chí chấp nhận và bằng chứng cần lưu

Một kịch bản nên có tiêu chí rõ ràng trước khi chạy:

| Hạng mục | Bằng chứng chấp nhận |
|---|---|
| Quyền vận hành | Người được phân công đăng nhập và thực hiện được các bước cần thiết qua quy trình khẩn cấp |
| Network | DR truy cập được endpoint backup, vault, KMS, DNS và dịch vụ dữ liệu cần thiết |
| DNS | Resolver trong DR trả về endpoint đúng; client kết nối được đích mới |
| Identity | Người và workload nhận đúng danh tính, token và quyền tối thiểu |
| Secret/key | Lấy được secret thử nghiệm và giải mã được backup đã chọn bằng key version phù hợp |
| Backup | Tìm, tải, kiểm tra integrity và restore thành công recovery point |
| Dữ liệu | Đối soát đạt các bất biến, phạm vi mất dữ liệu nằm trong RPO |
| Dịch vụ | Kiểm tra end-to-end đạt SLI/SLO đã định |
| Thời gian | Các mốc phục hồi đáp ứng RTO theo tiêu chí dịch vụ |
| Kiểm soát | Audit đầy đủ, quyền tạm thời được thu hồi và môi trường trở về trạng thái an toàn |

Lưu bằng chứng gồm timestamp, request/job ID, danh tính đã dùng, endpoint và resolver, key version (không lưu giá trị key), backup ID, checksum, thời gian tải/giải mã/restore, kết quả đối soát, SLI và audit event. Không đưa password, token, private key hoặc secret thật vào báo cáo.

## 10. Các lỗi thường gặp khi diễn tập

- **Chỉ kiểm tra backup tồn tại:** không tải, giải mã và restore.
- **Dùng quyền production:** diễn tập thành công nhờ quyền sẵn có ở site chính nhưng môi trường DR không có quyền tương tự.
- **Credential phụ thuộc vào chính hệ thống bị lỗi:** không có bootstrap path để truy cập vault hoặc repository.
- **Không kiểm tra key cũ:** KMS hoạt động nhưng key version cần cho backup đã bị xóa hoặc không còn grant.
- **Chỉ kiểm tra DNS public:** bỏ qua private zone, resolver nội bộ, split-horizon và cache của workload.
- **Không thử identity outage:** tài khoản người vận hành hoặc workload không lấy được token khi IdP chính mất.
- **Không đo băng thông restore:** backup đọc được nhưng tải quá lâu hoặc bị throttling.
- **Không đối soát dữ liệu:** restore kết thúc nhưng bản ghi hoặc transaction không nhất quán.
- **Bỏ qua certificate và đồng hồ:** TLS thất bại do chain, hostname hoặc thời gian hệ thống không hợp lệ.
- **Không thu hồi quyền diễn tập:** credential tạm thời và quyền break-glass còn tồn tại sau bài thử.
- **Cộng thời gian sai cách:** bỏ qua thời gian chờ phê duyệt hoặc cộng trùng các bước diễn ra song song.

## 11. Checklist cho kế hoạch và báo cáo DR

| Nhóm | Câu hỏi cần xác minh |
|---|---|
| Backup | Bản sao có độc lập failure domain, immutable và có catalog/metadata cần thiết không? |
| Restore | Có tải, kiểm tra integrity, giải mã và restore được từ môi trường DR không? |
| Network | Route, firewall, private endpoint, VPN và băng thông có đủ không? |
| Secret | Credential truy cập backup và dependency có thể lấy được khi site chính mất không? |
| KMS/HSM | Key version cũ còn dùng được; identity DR có quyền giải mã không? |
| DNS | Public/private zone, resolver, TTL, cache, DNSSEC và quyền quản trị domain đã được thử chưa? |
| Identity | SSO, directory, MFA, break-glass và workload identity có đường phục hồi độc lập không? |
| Certificate | CA chain, private key, hostname và thời hạn có đáp ứng môi trường DR không? |
| Runbook | Người vận hành có thể đọc và thực hiện runbook khi công cụ cộng tác chính không khả dụng không? |
| Dữ liệu | Recovery point, checksum, số bản ghi, transaction và bất biến nghiệp vụ đã được đối soát chưa? |
| RTO/RPO | Đã tính cả quyền truy cập, DNS, key, tải backup, restore và kiểm tra dịch vụ chưa? |
| Bảo mật | Audit đầy đủ, secret không bị lộ và quyền tạm thời đã được thu hồi chưa? |

## 12. Mẫu kết luận kiểm thử

**Phạm vi DR:** [dịch vụ, vùng nguồn/đích, failure domain và recovery point].

**Backup:** [repository, vị trí, backup ID, integrity, thời gian tải và kết quả restore].

**Network/DNS:** [đường kết nối, resolver, record, TTL, endpoint và kết quả truy cập].

**Identity/secret/key:** [danh tính người và workload, quyền được cấp, vault, key version và kết quả giải mã; không ghi giá trị bí mật].

**Dữ liệu:** [checksum, số bản ghi, giao dịch đã xác nhận, sai lệch và kết quả reconciliation].

**RTO/RPO và SLI:** [các mốc thời gian, thời điểm dịch vụ đạt tiêu chí và mức mất dữ liệu thực tế].

**Giới hạn:** [dependency chưa thử, bước cần phê duyệt, khoảng telemetry thiếu hoặc khác biệt so với production].

**Hành động tiếp theo:** [cập nhật runbook, bổ sung quyền hoặc network path, sửa dependency bootstrap và lịch diễn tập lại].

Kết luận phải chỉ ra môi trường DR đã thực hiện được thao tác nào bằng quyền và đường kết nối nào. “Backup truy cập được” cần được hỗ trợ bằng bằng chứng tải, kiểm tra integrity, giải mã và restore. “Có tài khoản khẩn cấp” cần được hỗ trợ bằng một lần đăng nhập và thực hiện tác vụ có kiểm soát. “DNS đã cập nhật” cần được xác minh từ resolver và client thực tế.

## 13. Ghi nhớ

Khả năng khôi phục thảm họa phụ thuộc vào việc tiếp cận được toàn bộ chuỗi hỗ trợ: backup, network, DNS, identity, secret, chứng chỉ và khóa mã hóa. Những dependency này cần có failure domain phù hợp, quyền truy cập được kiểm soát và đường bootstrap không phụ thuộc hoàn toàn vào site chính.

Một diễn tập có giá trị phải chạy từ môi trường DR, dùng danh tính và network path thực tế, tải và giải mã backup, restore dữ liệu, khởi động dịch vụ, kiểm tra DNS/routing và đối soát nghiệp vụ. Đo RTO đến khi dịch vụ đạt tiêu chí phục vụ; đo RPO từ dữ liệu đã được xác nhận. Lưu bằng chứng mà không để lộ secret, thu hồi quyền tạm thời sau diễn tập và cập nhật runbook từ những dependency bị phát hiện. Chỉ khi chuỗi này được thử đầu-cuối, tổ chức mới có bằng chứng rằng backup thực sự có thể sử dụng trong tình huống thảm họa.
