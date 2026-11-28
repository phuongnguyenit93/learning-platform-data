# Backup endpoint

Backup endpoint (điểm cuối sao lưu và khôi phục) là giao diện mạng, API, dịch vụ hoặc điểm kết nối mà hệ thống dùng để tạo, truyền, lưu, quản lý hoặc khôi phục bản sao dữ liệu. Endpoint có thể là API của backup server, cổng quản trị của nền tảng backup, dịch vụ snapshot của cloud, giao diện database backup, agent listener trên máy chủ, object storage repository, replication target, catalog service hoặc restore portal.

Trong data store attack surface, backup endpoint có giá trị cao vì nó thường có quyền đọc lượng lớn dữ liệu và có thể ghi, xóa hoặc khôi phục bản sao trên nhiều hệ thống. Attacker chiếm được endpoint hoặc credential backup có thể lấy dữ liệu hàng loạt, xóa bản sao để cản trở phục hồi, thay đổi retention, làm hỏng catalog hoặc khôi phục dữ liệu độc hại vào production. Một endpoint chỉ nằm trong mạng nội bộ vẫn có thể bị khai thác sau khi một máy chủ, workload hoặc tài khoản quản trị bị xâm nhập.

Bảo vệ backup endpoint cần kiểm kê toàn bộ đường đi của dữ liệu và lệnh điều khiển, tách danh tính backup khỏi danh tính production, giới hạn network reachability, mã hóa dữ liệu và khóa, bảo vệ bản sao khỏi sửa/xóa, kiểm soát restore và xác minh khả năng phục hồi. Trạng thái backup job thành công chưa đủ để chứng minh dữ liệu có thể khôi phục; cần kiểm tra integrity và diễn tập restore theo RPO/RTO đã xác định.

## 1. Các loại backup endpoint

Một hệ thống backup thường có nhiều endpoint với quyền và mục đích khác nhau:

| Loại endpoint | Chức năng | Rủi ro cần đánh giá |
|---|---|---|
| Backup management API | Tạo job, cấu hình policy, quản lý repository và lịch chạy | Chiếm quyền điều khiển hoặc thay đổi retention |
| Backup server/console | Quản trị hệ thống backup | Quyền admin rộng, credential và cấu hình nhạy cảm |
| Agent endpoint | Nhận lệnh hoặc truyền dữ liệu từ máy chủ được bảo vệ | Bị truy cập từ nguồn không được phép |
| Database backup endpoint | Tạo dump, snapshot hoặc stream dữ liệu database | Đọc dữ liệu lớn hoặc lạm dụng quyền backup |
| Snapshot API | Tạo, sao chép hoặc xóa snapshot của volume/VM | Xóa bản sao hoặc tạo snapshot ngoài policy |
| Backup repository | Lưu backup file, object, block hoặc archive | Đọc, ghi đè, xóa hoặc mã hóa dữ liệu sao lưu |
| Replication endpoint | Đồng bộ bản sao sang site, region hoặc account khác | Lây lan dữ liệu sai hoặc xóa đồng bộ |
| Catalog/index service | Lưu metadata để tìm và khôi phục backup | Lộ tên tài sản, cấu trúc dữ liệu và vị trí bản sao |
| Restore API/portal | Chọn bản sao và ghi dữ liệu trở lại hệ thống | Khôi phục nhầm, ghi đè production hoặc đưa malware trở lại |
| Monitoring endpoint | Thu thập trạng thái job, capacity và cảnh báo | Lộ thông tin vận hành hoặc bị dùng để che giấu lỗi |

Không nên coi một backup product là một endpoint duy nhất. Control plane, data plane, repository, agent và restore path có thể chạy ở các host, subnet, account hoặc dịch vụ khác nhau. Inventory phải mô tả từng thành phần và quan hệ giữa chúng.

## 2. Luồng dữ liệu và luồng điều khiển

Một luồng backup điển hình gồm hai loại traffic khác nhau:

- **Data plane:** dữ liệu thực tế được đọc từ nguồn, truyền qua mạng, ghi vào repository, nhân bản hoặc phục hồi.
- **Control plane:** lệnh tạo job, cấu hình policy, quản lý danh tính, đặt lịch, chọn snapshot, thay retention và khởi tạo restore.

Hai luồng có thể dùng endpoint và quyền khác nhau. Nếu cùng một credential hoặc cùng một mạng có thể điều khiển job, đọc mọi dữ liệu và xóa mọi bản sao, một compromise đơn lẻ có thể ảnh hưởng toàn bộ chuỗi backup.

Với mỗi luồng, cần ghi nguồn, đích, hướng kết nối, protocol, port, identity, loại dữ liệu, quyền thao tác, mã hóa, owner và mục đích. Ví dụ, agent có thể khởi tạo kết nối outbound tới backup gateway; gateway ghi dữ liệu vào repository riêng; quản trị viên dùng một management endpoint khác để phê duyệt policy và restore.

Không giả định hướng kết nối dựa trên tên sản phẩm. Một số hệ thống dùng agent push, một số dùng backup server pull, một số kết hợp cả hai. Cần xác minh kiến trúc và cấu hình runtime thực tế.

## 3. Kiểm kê backup endpoint

Inventory cần liên kết endpoint với dữ liệu được bảo vệ, danh tính có quyền truy cập và quy trình phục hồi.

| Trường | Nội dung cần ghi |
|---|---|
| Endpoint ID | Định danh duy nhất của API, server, agent hoặc repository |
| Cluster/account/site | Phạm vi hạ tầng và vị trí triển khai |
| Endpoint type | Management, agent, database, storage, replication, catalog hoặc restore |
| Hostname/address | DNS, IP, service name hoặc private endpoint |
| Protocol/port | Giao thức, cổng và phiên bản |
| Direction | Ingress, egress hoặc kết nối hai chiều |
| Source/destination | Workload, subnet, account hoặc site được phép |
| Identity | User, service account, workload identity hoặc certificate |
| Permissions | Read, backup, restore, write, delete, retention admin hoặc policy admin |
| Data classification | Mức nhạy cảm của dữ liệu đi qua hoặc được lưu |
| Encryption | TLS, encryption at rest và key reference |
| Retention/immutability | Thời gian giữ, lock và quyền thay đổi |
| Owner | Nhóm vận hành và người chịu trách nhiệm |
| Logging | Audit, data access và thời gian lưu |
| Recovery evidence | Ngày restore test gần nhất và kết quả |

Cần kiểm kê endpoint đang chạy, endpoint được khai báo trong IaC, endpoint được cấu hình trong backup console và endpoint xuất hiện trong network flow. Các nguồn có thể không đồng nhất; khác biệt cần được điều tra thay vì tự động coi một nguồn là đầy đủ.

## 4. Xác định exposure và trust boundary

Backup endpoint có thể được đặt trong mạng quản trị, subnet riêng, VPC/VNet, mạng storage, data center hoặc dịch vụ cloud. Private address không tự động đồng nghĩa với private access: route, peering, VPN, transit gateway, bastion, proxy hoặc workload trong cùng mạng có thể mở rộng phạm vi kết nối.

Cần phân loại exposure:

- Public endpoint truy cập từ Internet.
- Private endpoint chỉ trong một mạng hoặc account.
- Management endpoint chỉ dành cho admin network.
- Agent endpoint nhận kết nối từ backup server hoặc gateway.
- Storage endpoint truy cập qua private service endpoint hoặc public service URL.
- Replication endpoint kết nối giữa site, region hoặc organization.
- Restore endpoint có quyền ghi vào production hoặc recovery environment.

Các biện pháp:

- Ưu tiên private connectivity và giới hạn source theo nhu cầu.
- Không mở management console hoặc agent listener ra Internet nếu không cần.
- Tách mạng backup khỏi mạng user và workload thông thường.
- Giới hạn đường từ production tới repository để workload production không thể tùy ý xóa bản sao.
- Kiểm soát peering, VPN, transit và đường quản trị.
- Rà soát cả IPv4 và IPv6, DNS và endpoint cũ.
- Xác minh endpoint nào có thể truy cập trực tiếp ngoài gateway hoặc proxy.

Network isolation giảm khả năng tiếp cận, nhưng không thay thế authentication, authorization và integrity check. Một workload được phép kết nối vẫn có thể bị xâm nhập; dịch vụ đích phải xác minh danh tính và giới hạn thao tác.

## 5. Threat model cho backup endpoint

Các tài sản cần bảo vệ gồm dữ liệu nguồn, bản backup, catalog, khóa mã hóa, credential, policy, lịch chạy, log và năng lực restore. Các actor có thể gồm người vận hành, developer, workload, service account, nhà cung cấp, đối tác replication và attacker đã chiếm một phần hạ tầng.

Các kịch bản cần xem xét:

- Ransomware xâm nhập production rồi dùng credential backup để xóa hoặc mã hóa repository.
- Credential quản trị backup bị đánh cắp và dùng để giảm retention hoặc tắt job.
- Backup endpoint public hoặc agent listener không xác thực bị truy cập.
- Service account production có quyền đọc hoặc xóa backup ngoài nhu cầu.
- Replication đồng bộ thao tác xóa hoặc dữ liệu bị hỏng sang bản sao khác.
- Backup catalog bị sửa khiến operator không tìm được bản sao hợp lệ.
- Backup file hoặc snapshot bị đọc để đánh cắp dữ liệu hàng loạt.
- Restore endpoint bị lạm dụng để ghi dữ liệu độc hại hoặc ghi đè hệ thống.
- Signing key hoặc encryption key bị xóa cùng account chứa backup.
- Backup job báo thành công nhưng dữ liệu không nhất quán hoặc không thể phục hồi.

Đánh giá từng kịch bản theo khả năng tiếp cận, quyền cần có, dữ liệu bị ảnh hưởng, khả năng phát hiện và thời gian phục hồi. Đặc biệt xem xét trường hợp production identity bị compromise nhưng backup control plane và repository vẫn có thể bị bảo vệ độc lập hay không.

## 6. Authentication và authorization

Backup endpoint thường xử lý dữ liệu có độ nhạy cảm cao, vì vậy cần xác thực mạnh và phân quyền theo chức năng.

Nên tách các vai trò:

- Backup operator: theo dõi job và xử lý lỗi thường ngày.
- Backup policy administrator: tạo hoặc sửa policy và lịch.
- Repository administrator: quản lý storage, quota và lifecycle.
- Restore operator: khôi phục dữ liệu theo quy trình được duyệt.
- Security/audit reviewer: đọc log và kiểm tra policy.
- Service identity: agent, backup server hoặc replication workload.
- Break-glass administrator: quyền khẩn cấp có kiểm soát riêng.

Các nguyên tắc:

- Không dùng chung tài khoản quản trị giữa nhiều người hoặc pipeline.
- Bật MFA cho truy cập quản trị tương tác.
- Dùng workload identity, certificate hoặc credential ngắn hạn cho service khi hỗ trợ.
- Tách quyền backup/read khỏi quyền delete/retention administration.
- Giới hạn repository, source asset và thao tác theo owner.
- Dùng just-in-time access cho quyền cao.
- Yêu cầu phê duyệt kép cho xóa backup, thay retention hoặc tắt immutability khi phù hợp.
- Thu hồi identity khi host, agent hoặc nhân sự không còn được quản lý.

Quyền backup có thể cho phép đọc toàn bộ dữ liệu ứng dụng. Quyền restore có thể ghi đè dữ liệu hiện có. Vì vậy, không nên coi các quyền này là quyền vận hành thông thường hoặc gộp tất cả vào một role.

## 7. Credential và secret của backup service

Credential backup có thể nằm trên agent, backup server, CI job, cloud role, database account, Kubernetes Secret hoặc file cấu hình. Nếu credential bị lộ, attacker có thể truy cập nhiều nguồn dữ liệu hoặc repository.

Cần áp dụng:

- Tạo identity riêng cho từng agent, workload hoặc nhóm tài sản.
- Ưu tiên credential ngắn hạn và workload identity.
- Lưu secret trong secret manager hoặc kho credential được bảo vệ.
- Hạn chế quyền đọc file cấu hình, memory dump và log.
- Không hardcode password, token hoặc private key trong script và image.
- Không truyền secret qua command line hoặc environment nếu cơ chế đó làm lộ trong process listing/log.
- Tách credential đọc dữ liệu nguồn khỏi credential ghi repository.
- Xoay vòng credential và kiểm thử quy trình rotation.
- Thu hồi nhanh credential khi endpoint hoặc host bị compromise.
- Theo dõi việc sử dụng credential ngoài lịch hoặc nguồn dự kiến.

Nếu một backup server cần truy cập nhiều database, hãy tránh dùng tài khoản database có quyền quản trị toàn cục. Cấp quyền backup phù hợp theo database và chức năng; đánh giá quyền đọc transaction log, snapshot hoặc metadata riêng.

## 8. Network segmentation và firewall rule

Backup network nên được thiết kế thành vùng riêng với các đường giao tiếp tối thiểu. Mục tiêu là giới hạn workload production có thể kết nối tới backup control plane và repository, đồng thời cho phép luồng backup/restore cần thiết.

Một mô hình có thể gồm:

- Production workload zone.
- Backup gateway/management zone.
- Backup repository/storage zone.
- Replication hoặc offsite zone.
- Recovery/clean-room zone.
- Admin access zone.
- Monitoring zone.

Với mỗi luồng, xác định source, destination, protocol, port, direction và owner. Dùng allowlist cụ thể; tránh cho toàn bộ production CIDR kết nối tới mọi endpoint backup. Chỉ mở management port từ admin network hoặc access proxy được phê duyệt.

Cần xem xét cả kết nối backup và restore. Luồng restore có thể đi theo hướng ngược với backup và thường có quyền ghi vào hệ thống. Không mở đường hai chiều rộng chỉ để đơn giản hóa cấu hình. Kiểm tra stateful/stateless behavior, traffic phản hồi, DNS và endpoint service discovery.

## 9. Tách backup control plane khỏi production

Nếu cùng một danh tính hoặc miền quản trị có thể điều khiển production và xóa backup, ransomware có thể phá hủy cả hệ thống nguồn lẫn khả năng phục hồi.

Các biện pháp tách biệt:

- Dùng account, project hoặc subscription riêng cho backup repository.
- Dùng danh tính quản trị backup riêng với production admin.
- Tách credential của backup operator khỏi workload production.
- Giới hạn production chỉ có quyền gửi dữ liệu backup cần thiết.
- Không cho production workload sửa retention hoặc xóa repository.
- Bảo vệ management endpoint qua admin network và MFA.
- Dùng approval riêng cho hành động phá hủy hoặc giảm bảo vệ.
- Giữ audit log ở hệ thống độc lập với control plane backup.
- Thiết kế recovery credential và break-glass access ngoài phạm vi compromise thông thường.

Tách account không tự động bảo vệ dữ liệu nếu role cross-account quá rộng hoặc cùng identity có quyền quản trị cả hai. Cần kiểm tra effective permission, trust relationship và quyền assume role.

## 10. Repository immutability và chống xóa bản sao

Immutable backup giúp ngăn thay đổi hoặc xóa bản sao trong thời gian retention được bảo vệ. Tùy nền tảng, cơ chế có thể là WORM/object lock, retention lock, immutable snapshot, append-only repository hoặc bản sao offline.

Cần xác minh:

- Retention có thể bị rút ngắn bởi ai?
- Ai có thể tắt immutability hoặc xóa repository?
- Lock áp dụng cho object, snapshot, volume hay toàn repository?
- Có chế độ governance/compliance và cơ chế override nào?
- Credential production có thể xóa bản sao không?
- Backup admin có thể thay đổi retention mà không có phê duyệt không?
- Bản sao có nằm trong account hoặc domain quản trị độc lập không?
- Lifecycle hoặc garbage collection có xóa dữ liệu còn cần thiết không?
- Restore có thể truy cập được bản sao trong thời gian lock không?

Immutable không có nghĩa là không thể bị mất trong mọi tình huống. Quyền quản trị đặc biệt, key destruction, account closure, lỗi cấu hình hoặc mất hạ tầng vẫn có thể ảnh hưởng khả năng phục hồi. Kết hợp immutability với bản sao độc lập, separation of duties, audit và restore test.

## 11. Encryption và quản lý khóa

Backup thường chứa bản sao đầy đủ của dữ liệu production, vì vậy cần mã hóa cả khi truyền và khi lưu.

- **Encryption in transit:** dùng TLS cho kết nối agent, backup server, repository, replication và restore.
- **Encryption at rest:** mã hóa file, object, volume hoặc snapshot theo khả năng nền tảng.
- **Client-side encryption:** mã hóa trước khi dữ liệu rời nguồn nếu threat model yêu cầu.
- **Key management:** kiểm soát tạo, lưu, sử dụng, rotation, backup và thu hồi khóa.

Cần tách quyền quản lý backup khỏi quyền quản lý encryption key. Nếu cùng một principal có thể xóa repository và xóa key, attacker có thể làm bản backup không thể giải mã. Ngược lại, key bị mất có thể khiến backup còn nguyên nhưng không thể restore.

Quy trình recovery phải kiểm tra khả năng lấy lại key khi control plane chính gặp sự cố. Bảo vệ key backup, escrow hoặc recovery material theo policy; kiểm thử khôi phục khóa trong môi trường kiểm soát. Không ghi key hoặc credential vào backup catalog, log hay ticket.

## 12. Bảo vệ giao thức và endpoint dịch vụ

Backup endpoint có thể dùng HTTPS API, giao thức database-native, agent protocol, SMB/NFS, block storage, object storage API hoặc giao thức riêng của vendor. Mỗi giao thức có cách xác thực và rủi ro riêng.

Cần:

- Chỉ bật protocol và port cần thiết.
- Dùng phiên bản giao thức được hỗ trợ và vá lỗi.
- Bắt buộc TLS hoặc cơ chế mã hóa tương đương khi truyền qua mạng.
- Xác minh certificate, hostname và peer identity.
- Tắt anonymous access, guest access và tài khoản mặc định.
- Giới hạn share, export hoặc mount theo client được duyệt.
- Tránh cho repository mount writable từ mọi production host.
- Giới hạn quyền filesystem và service process.
- Tách management interface khỏi data transfer interface.
- Theo dõi listener và service mới xuất hiện.

Không dùng số port để kết luận giao thức hoặc mức bảo vệ. Một dịch vụ có thể dùng port tùy chỉnh hoặc được proxy qua cổng phổ biến. Inventory phải xác minh process, protocol, endpoint và policy thực tế.

## 13. Backup database và quyền nhất quán dữ liệu

Database backup endpoint có thể dùng native backup API, logical dump, physical snapshot, transaction log shipping hoặc storage snapshot. Mỗi cách có yêu cầu khác nhau về consistency và quyền.

Cần xác định:

- Backup là logical, physical, snapshot hay point-in-time recovery.
- Account backup có quyền tối thiểu nào trên database.
- Có cần quyền đọc transaction log hoặc system catalog không.
- Snapshot có application-consistent hay chỉ crash-consistent.
- Cách đồng bộ giữa database, filesystem và application state.
- Backup có chứa dữ liệu mã hóa, key hoặc credential phụ thuộc không.
- Có kiểm tra checksum và restore validation không.
- Có tách quyền tạo backup khỏi quyền xóa snapshot không.

Một snapshot volume đơn lẻ có thể không đủ để khôi phục database đang ghi liên tục. Cần dùng cơ chế quiesce, checkpoint, database-native backup hoặc quy trình consistency phù hợp. Kiểm tra restore trên môi trường tương đương để phát hiện thiếu transaction log, dependency hoặc metadata.

## 14. Catalog, metadata và thông tin bị lộ

Backup catalog giúp tìm kiếm asset, phiên bản, thời gian và vị trí bản sao. Catalog có thể chứa thông tin nhạy cảm ngay cả khi không chứa nội dung file.

Metadata có thể tiết lộ:

- Tên host, database, namespace, tenant hoặc ứng dụng.
- Đường dẫn filesystem và object key.
- Tên khách hàng hoặc người dùng trong filename.
- Thời gian hoạt động, lịch backup và mô hình retention.
- Vị trí repository, region, bucket hoặc snapshot ID.
- Kích thước, loại dữ liệu và tần suất thay đổi.
- Tên job, service account, credential reference hoặc key ID.

Giới hạn quyền list/search catalog theo vai trò. Không public dashboard hoặc export metadata nếu không có nhu cầu. Redact thông tin nhạy cảm trong log và ticket. Bảo vệ catalog backup riêng vì nếu catalog bị sửa hoặc mất, operator có thể không tìm được bản sao dù dữ liệu vẫn còn.

## 15. Restore endpoint và clean recovery zone

Restore endpoint thường có quyền ghi dữ liệu trở lại production, mount volume, tạo VM hoặc triển khai database. Đây là endpoint có tác động cao và cần kiểm soát chặt như một thao tác thay đổi production.

Các nguyên tắc:

- Chỉ người hoặc service có vai trò restore được phê duyệt mới có quyền.
- Yêu cầu ticket, mục đích, target và thời điểm restore rõ ràng.
- Dùng dual approval cho restore lớn hoặc ghi đè hệ thống trọng yếu.
- Xác minh digest, checksum, snapshot ID và nguồn backup.
- Restore vào clean-room hoặc recovery zone trước khi đưa vào production khi có nghi ngờ compromise.
- Quét malware và kiểm tra integrity trước khi kết nối lại.
- Xác minh cấu hình, secret và persistence mechanism có thể đã nằm trong bản backup.
- Giới hạn destination và không cho phép ghi đè nhầm asset.
- Ghi audit đầy đủ cho ai yêu cầu, ai duyệt, nguồn nào và target nào.
- Kiểm tra quyền sau restore và xoay vòng credential nếu cần.

Backup cũ có thể chứa lỗ hổng hoặc malware đã tồn tại trước khi sự cố được phát hiện. Restore không đồng nghĩa với sạch. Cần chọn restore point đáng tin cậy và xác minh trong môi trường cô lập trước khi đưa hệ thống trở lại hoạt động.

## 16. Replication, offsite và bản sao độc lập

Replication giúp duy trì bản sao ở site hoặc region khác, nhưng có thể nhân rộng cả dữ liệu bị hỏng và thao tác xóa. Nếu hai repository dùng chung identity hoặc cùng control plane, compromise một nơi có thể ảnh hưởng cả hai.

Cần đánh giá:

- Replication một chiều hay hai chiều.
- Nguồn nào có quyền khởi tạo và xóa bản sao đích.
- Delete propagation và versioning behavior.
- Có độ trễ đủ để phát hiện thay đổi độc hại không.
- Account, region và admin domain có độc lập không.
- Có bản sao offline hoặc không thể truy cập thường xuyên không.
- Có immutability và retention riêng ở đích không.
- Key và credential của đích có tách khỏi nguồn không.
- Có kiểm tra integrity sau replication không.

Không coi replication là backup độc lập nếu thao tác xóa hoặc mã hóa được đồng bộ ngay lập tức. Kết hợp nhiều bản sao với domain quản trị khác nhau, retention lock và khả năng phục hồi từ một bản không bị ảnh hưởng.

## 17. Logging, audit và phát hiện bất thường

Backup endpoint cần audit cả hoạt động dữ liệu và hoạt động quản trị.

Các sự kiện quan trọng:

- Đăng nhập thành công/thất bại và cấp phát token.
- Tạo, sửa, tạm dừng hoặc xóa backup job.
- Thay đổi schedule, retention, encryption hoặc immutability.
- Tạo, đọc, tải xuống hoặc xóa snapshot/object.
- Thay đổi repository, bucket policy, ACL hoặc replication.
- Tắt agent, monitoring hoặc audit.
- Tạo hoặc sử dụng restore job.
- Thay đổi credential, service account hoặc key.
- Tăng đột biến read/download hoặc xóa hàng loạt.
- Truy cập từ source, identity hoặc thời điểm bất thường.

Cảnh báo ưu tiên:

- Backup job bị tắt hoặc thất bại liên tiếp.
- Retention bị rút ngắn hoặc immutability bị thay đổi.
- Nhiều bản sao bị xóa trong thời gian ngắn.
- Identity production truy cập management endpoint.
- Repository bị truy cập từ mạng ngoài allowlist.
- Encryption key bị disable, delete hoặc policy bị thay đổi.
- Restore tới target không thường lệ.
- Catalog hoặc audit log bị xóa.
- Replication bị dừng hoặc đổi destination.

Log nên ghi principal, endpoint, action, resource, source, target, result, timestamp và request ID. Không ghi password, token, private key hoặc URL có chữ ký đầy đủ. Lưu audit log ở account hoặc hệ thống độc lập để attacker chiếm backup control plane không dễ xóa dấu vết.

## 18. Kiểm thử endpoint và khả năng restore

Kiểm thử cần xác minh cả kiểm soát truy cập và kết quả phục hồi. Chỉ kiểm tra dashboard báo job success là chưa đủ.

Các nhóm kiểm tra:

1. **Exposure:** xác minh endpoint chỉ reachable từ source zone được duyệt.
2. **Authentication:** request không credential hoặc credential sai bị từ chối.
3. **Authorization:** identity backup chỉ thực hiện đúng thao tác và repository được cấp.
4. **Separation of duties:** production identity không thể xóa backup hoặc thay retention.
5. **Encryption:** xác minh TLS, certificate validation và encryption at rest.
6. **Immutability:** thử xác minh backup không thể bị sửa/xóa trong thời hạn lock theo role thông thường.
7. **Catalog access:** user không được phép không thể liệt kê metadata hoặc vị trí backup.
8. **Replication:** xác minh bản sao có integrity và không bị xóa ngoài policy.
9. **Restore:** khôi phục file, database hoặc workload trong môi trường cô lập.
10. **Consistency:** kiểm tra dữ liệu, transaction log và dependency sau restore.
11. **RPO/RTO:** đo thời gian và mức mất dữ liệu thực tế so với mục tiêu.
12. **Incident simulation:** mô phỏng credential bị lộ hoặc repository bị cô lập theo kế hoạch được phê duyệt.
13. **Key recovery:** xác minh có thể lấy lại khóa cần thiết trong kịch bản disaster recovery.
14. **Audit:** xác minh hành động nhạy cảm có log và cảnh báo.

Test restore cần có tần suất, phạm vi, owner, tiêu chí pass/fail và bằng chứng. Không chỉ restore một file nhỏ nếu hệ thống yêu cầu phục hồi database hoặc dịch vụ hoàn chỉnh.

## 19. Incident response khi backup endpoint bị compromise

Khi endpoint hoặc credential backup bị nghi ngờ bị chiếm quyền, ưu tiên là bảo vệ các bản sao còn an toàn, ngăn thao tác phá hoại và giữ bằng chứng.

Quy trình tham khảo:

1. Xác định endpoint, account, repository, principal và khoảng thời gian bị ảnh hưởng.
2. Bảo toàn audit log, network flow, job history, catalog metadata và policy hiện tại.
3. Cô lập endpoint hoặc identity bị compromise theo kế hoạch ứng phó.
4. Thu hồi token, certificate và credential liên quan; giữ credential recovery độc lập.
5. Tạm dừng thao tác xóa, lifecycle hoặc replication có nguy cơ lan truyền.
6. Xác định bản backup, snapshot và replica nào còn integrity.
7. Kiểm tra thay đổi retention, encryption key, policy, schedule và catalog.
8. Xác định dữ liệu đã bị đọc hoặc tải xuống nếu log hỗ trợ.
9. Khôi phục từ bản sao đã xác minh trong clean recovery zone.
10. Xoay vòng credential production và backup có liên quan.
11. Kiểm thử lại endpoint, quyền và khả năng restore trước khi mở lại.
12. Cập nhật inventory, threat model và guardrail để ngăn tái diễn.

Không xóa repository hoặc reset catalog một cách vội vàng khi chưa bảo toàn bằng chứng. Cần phối hợp đội hạ tầng, database, cloud, identity, security và owner nghiệp vụ để xác định tác động dữ liệu và thứ tự khôi phục.

## 20. Ví dụ: bảo vệ backup database production

Một tổ chức có database production được backup hàng ngày vào object storage. Ban đầu, database host dùng credential có quyền ghi và xóa trong bucket; backup console dùng cùng account quản trị cloud với production; bản sao ở region thứ hai nhận delete propagation.

Rà soát cho thấy attacker chiếm database host có thể lấy credential và xóa backup. Nếu chiếm production cloud admin, attacker có thể thay đổi policy ở cả nguồn và đích.

Cách gia cố:

1. Tách backup account/project khỏi production account.
2. Dùng workload identity riêng cho backup agent, chỉ có quyền ghi vào prefix/repository được chỉ định.
3. Không cấp quyền delete, retention admin hoặc policy admin cho database host.
4. Bật immutable retention ở repository đích với quyền override được tách riêng.
5. Tách replication identity và ngăn production credential điều khiển bản sao.
6. Bảo vệ encryption key bằng role và recovery procedure riêng.
7. Chỉ cho backup gateway và admin network truy cập endpoint tương ứng.
8. Gửi audit log tới hệ thống độc lập và cảnh báo delete/retention change.
9. Thực hiện restore test database trong recovery zone, kiểm tra consistency và RPO/RTO.
10. Ghi lại owner, permission, endpoint và bằng chứng kiểm thử trong inventory.

Sau khi gia cố, compromise một database host không còn đủ quyền để xóa toàn bộ bản backup. Khả năng phục hồi vẫn cần được xác minh bằng diễn tập định kỳ và kiểm tra key recovery.

## 21. Chỉ số quản lý backup endpoint

Các chỉ số có thể theo dõi:

- **Tỷ lệ endpoint có owner và inventory đầy đủ:** gồm exposure, protocol, identity và data classification.
- **Tỷ lệ endpoint private/restricted theo baseline:** phân loại theo nhu cầu truy cập.
- **Tỷ lệ service identity riêng:** đo mức độ tách credential giữa source, backup, restore và admin.
- **Số quyền có thể xóa backup hoặc thay retention:** theo dõi đặc quyền nguy hiểm.
- **Tỷ lệ repository có immutability:** theo dữ liệu quan trọng và thời hạn yêu cầu.
- **Tỷ lệ backup được mã hóa và key có recovery test:** đánh giá cả bảo vệ lẫn khả năng giải mã.
- **Tỷ lệ backup job thành công:** chỉ số vận hành, cần đi kèm restore validation.
- **Tỷ lệ restore test thành công:** đo khả năng phục hồi thực tế.
- **Mức đạt RPO/RTO:** so sánh kết quả diễn tập với mục tiêu nghiệp vụ.
- **Thời gian phát hiện backup job bị tắt hoặc retention bị đổi:** đo khả năng giám sát.
- **Thời gian thu hồi credential backup bị lộ:** đo phản ứng.
- **Số bản sao độc lập đã xác minh:** phản ánh khả năng chống phá hoại đồng thời.

Không nên coi tỷ lệ job success là chỉ số duy nhất. Một backup có thể hoàn tất nhưng không nhất quán, thiếu transaction log, không có key hoặc không thể restore. Cần kết hợp job health, integrity, restore success và RPO/RTO.

## 22. Sai lầm thường gặp

- **Coi backup endpoint nội bộ là an toàn:** bỏ qua workload và tài khoản đã bị xâm nhập.
- **Dùng chung identity production và backup:** cho phép compromise nguồn ảnh hưởng bản sao.
- **Cấp quyền delete cho backup agent:** tăng khả năng ransomware xóa repository.
- **Đặt backup và production trong cùng domain quản trị:** làm giảm tính độc lập của recovery.
- **Chỉ có replication:** delete hoặc corruption có thể lan sang bản sao.
- **Tin snapshot là backup hoàn chỉnh:** snapshot có thể thiếu consistency hoặc dependency.
- **Mã hóa nhưng không kiểm tra key recovery:** backup còn nhưng không giải mã được.
- **Bảo vệ data plane mà bỏ control plane:** attacker có thể tắt job hoặc đổi retention.
- **Không bảo vệ catalog:** mất metadata làm chậm hoặc cản trở restore.
- **Restore thẳng vào production:** đưa malware hoặc cấu hình bị compromise trở lại.
- **Chỉ kiểm tra job success:** không chứng minh restore được.
- **Không ghi audit độc lập:** attacker có thể xóa dấu vết cùng hệ thống backup.
- **Cho phép mạng quá rộng:** endpoint và repository có thể bị dò tìm hoặc truy cập ngang.
- **Không kiểm tra quyền replication:** thao tác xóa có thể lan rộng qua nhiều site.

## 23. Checklist thực hành

Khi thiết kế hoặc rà soát backup endpoint, hãy kiểm tra:

- [ ] Đã kiểm kê management API, agent, database backup, repository, replication, catalog và restore endpoint chưa?
- [ ] Mỗi endpoint có owner, purpose, protocol, port, direction và data classification không?
- [ ] Đã phân biệt data plane với control plane và xác định mọi đường truy cập chưa?
- [ ] Endpoint chỉ reachable từ source zone và identity được phê duyệt chưa?
- [ ] Management console và agent listener có bị public ngoài nhu cầu không?
- [ ] Backup identity được tách khỏi production identity và có quyền tối thiểu không?
- [ ] Quyền backup, read, restore, delete, retention admin và policy admin được tách không?
- [ ] MFA, workload identity, credential rotation và break-glass access được quản lý không?
- [ ] TLS, certificate validation và encryption at rest được bật phù hợp không?
- [ ] Encryption key được tách quyền, backup và kiểm thử recovery không?
- [ ] Repository có immutability/retention lock và quyền override được kiểm soát không?
- [ ] Production workload có thể xóa hoặc thay retention của backup không?
- [ ] Account, region, admin domain và replication path có đủ độc lập không?
- [ ] Backup database có đảm bảo application consistency và transaction log cần thiết không?
- [ ] Catalog và metadata được bảo vệ khỏi truy cập hoặc thay đổi trái phép không?
- [ ] Restore endpoint có approval, target restriction và clean-room validation không?
- [ ] Có audit cho job, policy, retention, snapshot, delete, replication và restore không?
- [ ] Log được lưu độc lập và không chứa credential hoặc signed URL đầy đủ không?
- [ ] Có cảnh báo cho backup job bị tắt, delete hàng loạt, key change và retention change không?
- [ ] Có restore test định kỳ, key recovery test và đo RPO/RTO không?
- [ ] Có incident playbook để cô lập endpoint, bảo toàn bản sao và phục hồi an toàn không?

Backup endpoint là một phần có đặc quyền cao của data store attack surface vì nó kết nối dữ liệu nguồn với bản sao, khóa, catalog và quy trình phục hồi. Khi các endpoint được kiểm kê theo cả data plane và control plane, danh tính và quyền được tách biệt, mạng được giới hạn, repository có khả năng chống sửa/xóa, khóa được bảo vệ độc lập và restore được kiểm thử trong môi trường sạch, tổ chức có thể giảm nguy cơ mất dữ liệu hàng loạt và duy trì khả năng phục hồi khi production hoặc hệ thống backup bị xâm nhập.
