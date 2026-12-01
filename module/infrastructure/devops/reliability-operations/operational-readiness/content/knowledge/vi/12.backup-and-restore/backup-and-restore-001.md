# Xác định dữ liệu, cấu hình và bằng chứng cần sao lưu

Khi một dịch vụ gặp lỗi phần cứng, thao tác nhầm, lỗi phần mềm, tấn công mã độc hoặc mất cả một vùng triển khai, đội vận hành cần khôi phục được dữ liệu và các điều kiện cần thiết để dịch vụ hoạt động trở lại. Một bản sao lưu chỉ chứa database có thể chưa đủ: ứng dụng còn cần cấu hình, schema, khóa mã hóa, danh tính dịch vụ, định nghĩa hạ tầng, artifact, thông tin phụ thuộc và tài liệu vận hành. Nếu thiếu một thành phần quan trọng, dữ liệu có thể còn nguyên nhưng đội ngũ vẫn không thể khôi phục dịch vụ.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Xác định đúng dữ liệu, cấu hình và bằng chứng cần sao lưu là nền tảng để chứng minh khả năng phục hồi. Đội ngũ phải biết thứ gì cần bảo vệ, vì sao cần bảo vệ, bản sao được lưu ở đâu, ai chịu trách nhiệm, cần khôi phục theo thứ tự nào và bằng chứng nào xác nhận dữ liệu có thể sử dụng lại.

Bài học này hướng dẫn cách lập phạm vi backup dựa trên tác động nghiệp vụ, phân loại tài sản, liên kết với RPO/RTO, xác định loại bản sao phù hợp, bảo vệ backup và duy trì catalog có thể dùng trong sự cố. Trọng tâm là quyết định **cần sao lưu những gì và cần lưu bằng chứng nào để có thể khôi phục**, trước khi lựa chọn lịch và công cụ cụ thể.

## 1. Sao lưu để khôi phục điều gì?

Backup là bản sao được tạo và giữ lại để phục hồi dữ liệu hoặc trạng thái hệ thống sau khi dữ liệu gốc bị mất, hỏng, thay đổi sai hoặc không còn truy cập được. Một chiến lược backup tốt bắt đầu từ kết quả cần khôi phục, không bắt đầu từ danh sách công cụ đang có.

Hãy xác định các kết quả nghiệp vụ mà dịch vụ phải khôi phục:

- Người dùng có thể đăng nhập và truy cập đúng tài khoản.
- Đơn hàng, giao dịch, trạng thái thanh toán và lịch sử xử lý còn đầy đủ, nhất quán.
- Ứng dụng có thể khởi động với phiên bản và cấu hình tương thích.
- Các tác vụ nền có thể tiếp tục từ điểm xử lý phù hợp mà không làm mất hoặc nhân đôi công việc.
- Đội vận hành có quyền, khóa, chứng thư và thông tin cần thiết để phục hồi.
- Dashboard, alert và runbook hoạt động để theo dõi sau khi khôi phục.
- Có thể chứng minh dữ liệu đã được phục hồi tới một thời điểm phù hợp và các kiểm tra nghiệp vụ đã đạt.

Phạm vi backup cần bao phủ những tài sản mà nếu mất sẽ ngăn cản một hoặc nhiều kết quả trên. Không phải mọi file hoặc metric đều cần backup với cùng tần suất; mức bảo vệ cần tương xứng với tác động khi mất và khả năng tái tạo.

### Phân biệt backup với các cơ chế khác

| Cơ chế | Mục đích chính | Giới hạn cần hiểu |
|---|---|---|
| Backup | Giữ bản sao để phục hồi sau mất mát, hỏng hoặc thay đổi sai | Cần kiểm tra khả năng restore, tính toàn vẹn và thời hạn lưu |
| Replication | Duy trì bản sao gần thời gian thực để tăng tính sẵn sàng hoặc đọc dữ liệu | Lỗi logic, xóa nhầm hoặc mã độc có thể được sao chép sang replica |
| High availability/failover | Chuyển hoạt động sang thành phần hoặc vùng khác khi có lỗi | Không nhất thiết giữ được lịch sử dữ liệu trước khi lỗi |
| Archive | Giữ dữ liệu lâu dài theo yêu cầu lưu trữ hoặc tra cứu | Có thể không đáp ứng RTO khôi phục dịch vụ nhanh |
| Snapshot | Ghi nhận trạng thái tại một thời điểm của volume hoặc hệ thống | Tính nhất quán phụ thuộc cách snapshot và workload được phối hợp |
| Export/rebuild | Tạo lại tài sản từ nguồn khai báo hoặc dữ liệu chuẩn | Chỉ phù hợp khi nguồn tái tạo đầy đủ và đã kiểm thử |

Replica không thay thế backup. Nếu người dùng xóa nhầm một bảng và thao tác được replicate ngay sang vùng dự phòng, cả hai bản có thể cùng mất dữ liệu. Backup cần có điểm khôi phục trước sự kiện đó và được bảo vệ khỏi việc xóa hoặc ghi đè cùng lúc.

## 2. Bắt đầu từ tác động nghiệp vụ và yêu cầu phục hồi

Không thể quyết định phạm vi và tần suất backup chỉ dựa vào kích thước dữ liệu hoặc khả năng của công cụ. Hãy bắt đầu từ mức độ quan trọng của chức năng, tác động khi mất dữ liệu và thời gian tổ chức có thể chấp nhận để khôi phục.

### Xác định dữ liệu quan trọng theo chức năng

Với mỗi chức năng quan trọng, hỏi:

- Dữ liệu nào được tạo, cập nhật hoặc đọc trong hành trình này?
- Dữ liệu nào là nguồn sự thật (system of record)?
- Dữ liệu nào có thể tái tạo từ nguồn khác?
- Dữ liệu nào cần khôi phục cùng nhau để giữ tính nhất quán?
- Nếu mất dữ liệu trong một khoảng thời gian, người dùng hoặc nghiệp vụ bị ảnh hưởng thế nào?
- Nếu dữ liệu bị khôi phục về thời điểm cũ, có cần đối soát hoặc phát lại sự kiện không?
- Ai có quyền quyết định điểm khôi phục và chấp nhận phần dữ liệu có thể mất?

Ví dụ, dịch vụ đặt hàng có thể cần bảo vệ đơn hàng, payment ledger, tồn kho, thông tin khách hàng, event/outbox và lịch sử đối soát. Một bản cache sản phẩm có thể tái tạo từ catalog, trong khi payment ledger không thể thay thế bằng cách dựng lại từ cache.

### Liên kết với RPO và RTO

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu diễn bằng khoảng thời gian từ sự cố trở về điểm dữ liệu có thể phục hồi.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ hoặc chức năng về mức có thể sử dụng.

RPO/RTO cần được phê duyệt theo yêu cầu nghiệp vụ và phụ thuộc. Chúng không tự động bằng chu kỳ backup hoặc thời gian khởi động ứng dụng.

Ví dụ, nếu một chức năng chỉ chấp nhận mất tối đa 15 phút dữ liệu, backup chạy mỗi 24 giờ không đáp ứng RPO đó trừ khi có thêm log backup, replication hoặc cơ chế phục hồi theo thời điểm. Nếu RTO là 2 giờ, một bản archive cần 8 giờ để tải và restore không đáp ứng mục tiêu dù dữ liệu được lưu đầy đủ.

RPO/RTO có thể khác nhau giữa các loại dữ liệu trong cùng dịch vụ. Đơn hàng và payment ledger có thể cần mục tiêu chặt hơn dữ liệu phân tích hoặc cache.

## 3. Phân loại tài sản cần xem xét sao lưu

Một danh mục backup nên bao phủ dữ liệu nghiệp vụ, dữ liệu kỹ thuật, cấu hình, hạ tầng và bằng chứng vận hành. Những nhóm dưới đây là điểm bắt đầu; từng dịch vụ cần chọn các mục thực sự tồn tại và ghi rõ mục nào không áp dụng.

### Dữ liệu nghiệp vụ và dữ liệu trạng thái

- Database giao dịch: đơn hàng, tài khoản, thanh toán, tồn kho, quyền và trạng thái nghiệp vụ.
- Database cấu hình hoặc metadata: mapping, feature state, tenant setting và tham số nghiệp vụ.
- Object storage: tài liệu, hình ảnh, hóa đơn, tệp tải lên và nội dung do người dùng tạo.
- Search index, materialized view và dữ liệu dẫn xuất nếu không thể tái tạo trong RTO.
- Cache có chứa state không thể tái tạo hoặc session quan trọng.
- Queue, event stream, dead-letter queue và offset/checkpoint khi cần tiếp tục xử lý.
- Ledger, audit trail, reconciliation record và lịch sử thay đổi cần cho điều tra hoặc nghĩa vụ lưu trữ.

Phải phân biệt nguồn dữ liệu gốc với dữ liệu có thể tái tạo. Nếu một search index có thể được dựng lại từ database trong thời gian chấp nhận được, có thể chỉ cần lưu cấu hình và bằng chứng rebuild thay vì backup index với cùng mức bảo vệ. Tuy nhiên, nếu rebuild mất nhiều ngày hoặc nguồn gốc không còn đầy đủ, index có thể cần backup riêng.

### Cấu hình và định nghĩa hạ tầng

- Infrastructure as Code (IaC): module, manifest, template và tham số triển khai.
- Cấu hình ứng dụng: feature flag, routing rule, timeout, retry, pool size và giới hạn.
- Kubernetes resource: deployment, stateful set, service, ingress, network policy, RBAC và custom resource cần thiết.
- Cloud resource configuration: network, security group, load balancer, storage policy, DNS, backup policy và IAM.
- Database schema, migration history, stored procedure, trigger và extension.
- API specification, schema registry, event contract và cấu hình broker.
- CI/CD pipeline, deployment workflow, release manifest và cấu hình build.
- Service catalog, dependency map, topology và inventory có giá trị cho phục hồi.

Cấu hình có thể được tái tạo từ repository nếu repository, lịch sử và quyền truy cập của nó được bảo vệ. Cần lưu cả phiên bản đã triển khai hoặc release reference để tránh dựng lại từ nhánh mới nhất rồi tạo ra một hệ thống không tương thích với dữ liệu đang phục hồi.

### Bí mật, khóa và chứng thư

- Secret reference, danh tính workload và chính sách cấp quyền.
- Tham chiếu tới secret manager, key vault hoặc hệ thống PKI.
- Khóa mã hóa, khóa ký và chứng thư cần để đọc dữ liệu backup hoặc xác thực dịch vụ.
- Cấu hình rotation, key version, certificate chain và quy trình cấp lại.

Không sao chép secret dạng rõ vào tài liệu hoặc một kho backup thông thường. Nếu cần backup key material, phải dùng cơ chế bảo vệ chuyên biệt, mã hóa, kiểm soát quyền, phân tách nhiệm vụ và quy trình phục hồi đã được phê duyệt. Mất khóa có thể khiến backup tồn tại nhưng không thể giải mã; ngược lại, lộ khóa có thể làm mọi bản backup bị đọc trái phép.

### Tài liệu và bằng chứng vận hành

- Runbook phục hồi, incident response và escalation path.
- Sơ đồ kiến trúc triển khai, luồng dữ liệu và dependency.
- RPO/RTO đã được phê duyệt và ma trận ưu tiên phục hồi.
- Báo cáo backup job, restore test và checksum/integrity verification.
- Danh mục backup, retention policy, vị trí bản sao và owner.
- Bằng chứng quyền truy cập, audit log và phê duyệt thay đổi liên quan.
- Phiên bản ứng dụng, artifact reference, image digest và release notes.
- Hướng dẫn bootstrap môi trường, khôi phục danh tính và truy cập break-glass.

Những tài liệu này không thay thế bản sao dữ liệu, nhưng là bằng chứng và hướng dẫn để đội ngũ có thể sử dụng bản sao đúng cách.

## 4. Quyết định tài sản nào cần backup và tài sản nào có thể tái tạo

Không phải mọi thành phần đều cần lưu bản sao riêng. Một số có thể được dựng lại từ source of truth hoặc IaC; một số cần backup trực tiếp vì không thể tái tạo đầy đủ.

### Ma trận quyết định

| Loại tài sản | Có thể tái tạo? | Hướng xử lý tham khảo |
|---|---|---|
| Database giao dịch | Thường không thể tái tạo đầy đủ | Backup nhất quán, log/PITR và kiểm thử restore |
| Object do người dùng tải lên | Không, trừ khi có nguồn độc lập | Versioning/backup và kiểm tra tính toàn vẹn |
| Cache dẫn xuất | Có thể nếu nguồn còn đủ và rebuild đạt RTO | Lưu cấu hình, kiểm thử rebuild; backup nếu rebuild quá lâu |
| Container image | Có thể build lại nếu source/dependency/artifact được giữ | Lưu source, lockfile, artifact digest và registry retention |
| IaC/manifest | Có thể tái tạo từ repository được bảo vệ | Version control, mirror/backup và bảo vệ quyền quản trị |
| Secret | Có thể cấp lại trong một số trường hợp, nhưng không phải lúc nào cũng vậy | Bảo vệ secret/key hoặc quy trình cấp lại đã diễn tập |
| DNS/network policy | Có thể dựng lại từ IaC nếu đầy đủ | Lưu cấu hình, state cần thiết và bằng chứng đã áp dụng |
| Log/audit | Không phải lúc nào cũng tái tạo được | Lưu theo yêu cầu điều tra, bảo mật và retention |
| Metric ngắn hạn | Có thể không cần backup nếu không có yêu cầu lưu | Giữ dashboard/query và chính sách; archive khi cần phân tích dài hạn |
| Runbook/architecture | Có thể có bản trong repository nhưng cần truy cập khi sự cố | Lưu bản có kiểm soát và bản tham chiếu ngoài miền lỗi chính |

### Điều kiện để coi là tái tạo được

Một tài sản chỉ nên được đánh dấu “rebuildable” khi:

- Nguồn gốc được xác định và có owner.
- Source, dependency, version và artifact cần thiết còn sẵn.
- Quy trình dựng lại được tự động hóa hoặc mô tả đủ chi tiết.
- Quyền truy cập và công cụ cần thiết còn có thể lấy được trong sự cố.
- Thời gian tái tạo đã được đo và nằm trong RTO.
- Kết quả dựng lại có thể được kiểm tra về tính đúng đắn.

Không coi một image là tái tạo được chỉ vì Dockerfile còn tồn tại nếu base image, package registry hoặc dependency đã biến mất. Không coi cấu hình là tái tạo được nếu repository cần quyền truy cập qua chính identity provider đang bị mất trong sự cố.

## 5. Chọn loại backup theo đặc tính dữ liệu

Các loại dữ liệu khác nhau cần phương pháp sao lưu khác nhau. Cần hiểu cách backup tạo ra điểm khôi phục và giới hạn nhất quán của từng phương pháp.

### Database

Các phương pháp thường gặp:

- **Full backup:** bản sao đầy đủ database tại một thời điểm hoặc theo cơ chế snapshot nhất quán.
- **Incremental/differential backup:** lưu thay đổi kể từ một mốc backup, giảm dung lượng và thời gian tạo bản sao.
- **Transaction log/WAL/binlog backup:** lưu log thay đổi để phục hồi tới một thời điểm cụ thể (point-in-time recovery).
- **Snapshot:** bản chụp volume hoặc storage; cần bảo đảm database đã ở trạng thái snapshot-consistent hoặc application-consistent.
- **Logical export:** xuất schema và dữ liệu ở mức logic, hữu ích cho di chuyển hoặc phục hồi chọn lọc nhưng có thể chậm với dữ liệu lớn.

Một chiến lược có thể kết hợp full backup định kỳ với incremental và log backup thường xuyên hơn. Cần ghi rõ chuỗi phụ thuộc giữa các bản backup: nếu thiếu một incremental hoặc log segment, điểm phục hồi sau đó có thể không sử dụng được.

### Object storage và file

Xem xét:

- Versioning để khôi phục object bị ghi đè hoặc xóa.
- Replication sang tài khoản/vùng khác theo chính sách.
- Backup độc lập hoặc copy có retention/immutability.
- Metadata, object tag, ACL, lifecycle policy và encryption key.
- Multipart upload đang dở và dữ liệu liên quan nếu cần.
- Kiểm tra checksum, số lượng object và kích thước dữ liệu.

Versioning trong cùng bucket không nhất thiết bảo vệ trước việc kẻ tấn công có quyền xóa mọi version hoặc xóa cả bucket. Cần đánh giá quyền và miền lỗi của bản sao.

### Queue, event stream và checkpoint

Đối với hệ thống xử lý bất đồng bộ, cần quyết định có cần sao lưu:

- Message chưa xử lý.
- Dead-letter queue và metadata lỗi.
- Consumer offset/checkpoint.
- Schema registry và event contract.
- Outbox/inbox record và operation ID liên quan.
- Thông tin partition, retention và cấu hình broker.

Nếu message có thể được phát lại từ nguồn sự kiện bền vững, cần chứng minh nguồn đó còn đủ dữ liệu và có thể replay trong RTO. Nếu queue chứa công việc không thể tái tạo, cần backup hoặc cơ chế lưu trữ phù hợp. Khi restore, phải phối hợp offset và trạng thái nghiệp vụ để tránh mất hoặc xử lý lặp ngoài dự kiến.

### Cấu hình và artifact

Lưu phiên bản cấu hình đã được triển khai, không chỉ phiên bản mới nhất trong repository. Artifact cần có digest hoặc định danh bất biến để đảm bảo có thể triển khai đúng binary/image đã được kiểm chứng.

Với IaC, cần lưu:

- Source repository và commit/tag tương ứng.
- Module/provider version và lock file.
- Biến cấu hình theo môi trường nhưng không chứa secret rõ.
- State file nếu công cụ cần state để quản lý tài nguyên, cùng cơ chế bảo vệ và locking.
- Policy, permission và quy trình bootstrap quyền truy cập.
- Tham chiếu resource ID, account/project và region.

Không nên khôi phục state file bằng cách ghi đè một state đang hoạt động mà chưa đánh giá drift và lock. State có thể chứa dữ liệu nhạy cảm và cần bảo vệ tương đương secret.

## 6. Bảo đảm tính nhất quán giữa dữ liệu liên quan

Backup của từng hệ thống riêng lẻ có thể đều hợp lệ nhưng không nhất quán với nhau. Ví dụ, database ghi đơn hàng ở thời điểm T1, queue snapshot ở T2 và object storage snapshot ở T3. Khi restore, hệ thống có thể có đơn hàng tham chiếu tới tệp chưa tồn tại hoặc event đã được xử lý nhưng trạng thái database vẫn cũ.

### Xác định consistency boundary

Hãy xác định nhóm dữ liệu cần khôi phục cùng nhau:

- Database chính và transaction log.
- Database cùng outbox/inbox hoặc event store.
- Metadata database và object storage chứa file liên quan.
- Nhiều database tham gia một quy trình nghiệp vụ.
- Queue offset và trạng thái consumer.
- Schema registry và dữ liệu event được ghi theo schema đó.

Ghi rõ cách tạo điểm nhất quán: transaction-aware backup, quiesce/freeze workload, snapshot coordination, application hook, log position hoặc checkpoint.

### Crash-consistent và application-consistent

- **Crash-consistent:** tương tự trạng thái dữ liệu sau khi máy bị dừng đột ngột; filesystem hoặc volume có thể nhất quán ở mức block nhưng ứng dụng cần recovery log.
- **Application-consistent:** ứng dụng được đưa về trạng thái an toàn hoặc dùng cơ chế native để tạo bản sao nhất quán theo transaction.

Snapshot storage không tự động là application-consistent. Với database, ưu tiên cơ chế backup native hoặc quy trình snapshot được nhà cung cấp/database hỗ trợ.

### Thứ tự khôi phục

Khi nhiều thành phần phụ thuộc nhau, xác định thứ tự restore và điểm đồng bộ:

1. Chuẩn bị quyền, khóa, network và hạ tầng cần thiết.
2. Khôi phục database hoặc nguồn dữ liệu chuẩn.
3. Khôi phục schema, metadata và cấu hình tương thích.
4. Khôi phục object/file và xác minh tham chiếu.
5. Khôi phục event/outbox/inbox hoặc queue theo điểm checkpoint.
6. Triển khai đúng phiên bản ứng dụng và cấu hình.
7. Chạy kiểm tra nghiệp vụ và đối soát.
8. Mở traffic theo từng giai đoạn.

Thứ tự thực tế phụ thuộc kiến trúc. Một số thành phần cần được dựng trước nhưng chỉ được phép nhận traffic sau khi dữ liệu và dependency đã sẵn sàng.

## 7. Sao lưu cấu hình, secret và khả năng truy cập

Khôi phục dữ liệu mà không có cấu hình và quyền truy cập phù hợp có thể khiến dịch vụ không thể khởi động. Tuy nhiên, backup secret và key cần mức bảo vệ cao hơn các tài liệu thông thường.

### Cấu hình không bí mật

Lưu các cấu hình cần để dựng lại hành vi dịch vụ:

- Feature flag và trạng thái cấu hình có ảnh hưởng nghiệp vụ.
- Endpoint, routing, timeout, retry, circuit breaker và pool limits.
- Schema/version của ứng dụng và database.
- Network, DNS, load balancer và policy.
- Autoscaling, quota reference và resource sizing.
- Dashboard, alert rule, notification routing và integration config.

Phân biệt cấu hình có thể tái tạo từ code với cấu hình động được thay đổi trong production. Nếu cấu hình động không được đồng bộ về repository hoặc hệ thống quản lý chuẩn, cần có backup/export và lịch sử thay đổi.

### Secret, key và certificate

- Secret reference và hệ thống quản lý.
- Owner, purpose, scope và môi trường.
- Key version, certificate chain và thời hạn.
- Quy trình cấp lại hoặc khôi phục.
- Quyền break-glass và người phê duyệt.
- Bằng chứng kiểm tra giải mã/đọc backup trong môi trường an toàn.

Không lưu secret rõ trong Markdown, YAML mẫu, log backup hoặc file export không được bảo vệ. Nếu key mã hóa backup được lưu trong cùng miền lỗi hoặc phụ thuộc vào chính dịch vụ không thể truy cập sau thảm họa, bản backup có thể trở nên vô dụng. Cần có phương án khôi phục key độc lập, được bảo vệ và kiểm thử.

### Bootstrap identity và quyền

Đội phục hồi cần có cách truy cập hạ tầng khi hệ thống identity chính gặp sự cố. Ghi rõ:

- Identity hoặc account break-glass được phép sử dụng.
- Cách xác thực nhiều yếu tố và nơi lưu recovery material.
- Người có quyền phê duyệt và quy trình kiểm soát kép.
- Quyền tối thiểu cần để đọc backup, khôi phục key và triển khai.
- Cách audit và thu hồi quyền khẩn cấp sau phục hồi.

Không để hướng dẫn khôi phục phụ thuộc duy nhất vào một hệ thống đã mất hoặc một cá nhân không có mặt.

## 8. Xác định bằng chứng cần sao lưu và bằng chứng cần lưu cùng backup

Bằng chứng backup có hai vai trò: giúp xác nhận bản sao đã được tạo đúng và giúp đội vận hành thực hiện restore. Một bản backup không có catalog, timestamp, nguồn dữ liệu và kết quả kiểm tra có thể khó tìm hoặc không đủ căn cứ để chọn đúng điểm phục hồi.

### Bằng chứng về backup job

- Job ID, workload và nguồn dữ liệu.
- Loại backup và phương pháp tạo.
- Thời điểm bắt đầu/kết thúc, thời lượng và trạng thái.
- Điểm nhất quán, LSN/SCN/binlog position hoặc snapshot ID nếu áp dụng.
- Dung lượng, số lượng object/record hoặc phạm vi được bảo vệ.
- Vị trí lưu, account/project, region và bản sao phụ.
- Encryption/key reference và kết quả kiểm tra policy.
- Retention, immutability/lock và thời điểm hết hạn.
- Cảnh báo, lỗi, retry và người xử lý.

### Bằng chứng về tính toàn vẹn

- Checksum/hash hoặc integrity check phù hợp.
- Kết quả đọc/kiểm tra metadata của bản backup.
- Số lượng record/object và đối chiếu với nguồn.
- Database consistency check hoặc log-chain continuity.
- Chữ ký, manifest hoặc catalog xác nhận nội dung.
- Kết quả phát hiện corruption và hành động xử lý.

Checksum chứng minh nội dung không thay đổi so với lúc tạo checksum; nó không chứng minh dữ liệu nghiệp vụ đầy đủ hoặc restore thành công. Cần kết hợp kiểm tra logic và thử khôi phục.

### Bằng chứng về khả năng restore

- Restore test ID, thời điểm, môi trường và backup point được dùng.
- Phiên bản công cụ/engine và cấu hình phục hồi.
- Thời gian restore thực tế và so sánh với RTO.
- Điểm dữ liệu phục hồi và so sánh với RPO.
- Kết quả kiểm tra schema, record count, referential integrity và nghiệp vụ.
- Kết quả kiểm tra quyền, key, certificate và kết nối dependency.
- Người thực hiện, reviewer, vấn đề phát hiện và hành động khắc phục.

### Tài liệu phải có sẵn ngoài hệ thống production

Một số bằng chứng cần có thể truy cập ngay cả khi production hoặc hệ thống quản lý tài liệu chính bị mất:

- Runbook backup/restore và contact/escalation list.
- Danh mục backup cùng đường dẫn hoặc resource reference.
- Sơ đồ kiến trúc và dependency.
- Hướng dẫn bootstrap identity, key và network.
- Phiên bản artifact/IaC và cách lấy chúng.
- RPO/RTO, thứ tự ưu tiên và tiêu chí xác nhận phục hồi.
- Lịch sử restore test và các khoảng trống còn mở.

Nên giữ bản tham chiếu ở miền quản trị độc lập phù hợp, với quyền truy cập được kiểm soát và kiểm tra định kỳ.

## 9. Thiết kế chính sách retention và bản sao độc lập

Backup cần được giữ đủ lâu để phục hồi các sự cố được dự đoán, nhưng retention cũng phải đáp ứng chi phí, quyền riêng tư, nghĩa vụ lưu trữ và yêu cầu xóa dữ liệu.

### Chọn retention

Xác định theo:

- RPO/RTO và tần suất thay đổi dữ liệu.
- Thời gian phát hiện sự cố, kể cả phát hiện muộn.
- Thời gian cần để điều tra và chọn điểm sạch trước khi dữ liệu bị hỏng.
- Yêu cầu nghiệp vụ, kiểm toán, hợp đồng và quy định áp dụng.
- Chi phí lưu trữ, restore và truyền dữ liệu.
- Chính sách xóa, legal hold và vòng đời dữ liệu.

Nếu mã độc hoặc thao tác xóa nhầm chỉ được phát hiện sau vài tuần, retention một ngày sẽ không cung cấp điểm phục hồi sạch. Cần cân bằng giữa bản sao gần thời gian thực và các điểm khôi phục lịch sử.

### Nguyên tắc nhiều bản sao và miền lỗi độc lập

Có thể tham khảo nguyên tắc 3-2-1-1-0:

- Có nhiều bản sao dữ liệu, bao gồm bản đang hoạt động và các bản backup.
- Dùng ít nhất hai loại phương tiện hoặc miền lưu trữ phù hợp.
- Có ít nhất một bản sao ở vị trí khác.
- Có một bản sao offline hoặc immutable/air-gapped phù hợp với mô hình đe dọa.
- Không còn lỗi backup chưa được xác minh; integrity và restore được kiểm tra.

Đây là hướng dẫn thiết kế, không phải quy tắc thay thế đánh giá rủi ro. Điều quan trọng là bản sao phải độc lập đủ mức với miền lỗi, quyền quản trị và danh tính của hệ thống chính.

### Immutability và quyền xóa

Backup immutable hoặc object lock có thể giảm nguy cơ bị sửa/xóa trong một khoảng thời gian. Cần xác minh:

- Ai có thể tạo, đọc, xóa hoặc thay đổi retention lock.
- Admin production có thể xóa cả backup account không.
- Thời hạn immutable có phù hợp với retention và yêu cầu xóa không.
- Quy trình legal hold hoặc exception được kiểm soát thế nào.
- Khóa mã hóa có thể bị xóa độc lập làm backup không đọc được không.

Không coi immutable là bảo đảm tuyệt đối nếu cùng một identity có quyền quản trị cả workload, backup và khóa.

## 10. Bảo vệ quyền truy cập và dữ liệu backup

Backup thường chứa toàn bộ dữ liệu nhạy cảm của dịch vụ. Bản sao lưu phải được bảo vệ ít nhất tương đương dữ liệu gốc, đôi khi cần kiểm soát nghiêm ngặt hơn vì backup tập trung nhiều dữ liệu trong một nơi.

### Kiểm soát cần có

- Mã hóa khi truyền và khi lưu.
- Quản lý key tách biệt, có versioning, audit và recovery path.
- Quyền đọc backup giới hạn theo role và nhiệm vụ.
- Quyền xóa/đổi retention được tách khỏi quyền tạo backup.
- MFA và kiểm soát kép cho thao tác đặc quyền.
- Audit log cho read, restore, delete, retention change và key operation.
- Network isolation/private endpoint nếu phù hợp.
- Secret không xuất hiện trong backup catalog hoặc log.
- Dữ liệu non-production được bảo vệ khi restore bản sao production.

### Khôi phục vào môi trường khác

Khi restore production backup vào staging hoặc môi trường điều tra, cần:

- Phê duyệt mục đích và người truy cập.
- Cô lập mạng, tránh gửi email, webhook hoặc thanh toán thật.
- Mask/tokenize dữ liệu nếu có thể.
- Ngăn job định kỳ và integration tự động gây side effect.
- Dùng credential riêng cho môi trường restore.
- Áp dụng retention và xóa môi trường sau khi hoàn tất.

Một bản backup hợp lệ không có nghĩa được phép khôi phục tùy ý vào mọi môi trường. Cần xét phân loại dữ liệu và chính sách áp dụng.

## 11. Lập catalog backup và ma trận phạm vi

Catalog là danh mục giúp người vận hành tìm đúng bản backup, hiểu nội dung, chọn điểm phục hồi và biết ai chịu trách nhiệm. Catalog nên lưu metadata và reference, không chứa secret hoặc dữ liệu nhạy cảm không cần thiết.

### Mẫu catalog

~~~yaml
service: "<service-name>"
environment: "production"
asset:
  name: "<asset-name>"
  type: "database"
  business_function: "<critical-function>"
  owner: "<team>"
  source_of_truth: true
protection:
  method: "<full-plus-log-or-snapshot>"
  schedule: "<approved-schedule>"
  rpo: "<approved-target>"
  rto: "<approved-target>"
  retention: "<approved-retention>"
  immutable_copy: "<reference-or-not-applicable>"
  encryption_key_reference: "<key-reference>"
location:
  primary: "<backup-vault/account/region>"
  secondary: "<independent-copy-location>"
evidence:
  latest_backup_job: "<job-reference>"
  integrity_check: "<result-reference>"
  latest_restore_test: "<test-reference>"
  last_verified_at: "<YYYY-MM-DD>"
recovery:
  dependencies:
    - "<identity/network/key/schema>"
  runbook: "<runbook-reference>"
  priority: "<recovery-tier>"
~~~

### Ma trận phạm vi tham khảo

| Tài sản | Owner | Phương pháp dự kiến | RPO/RTO | Bằng chứng cần có |
|---|---|---|---|---|
| Database giao dịch | Data/DB owner | Full + incremental/log/PITR | Theo yêu cầu nghiệp vụ | Backup chain, log position, restore test |
| Object storage | Storage owner | Versioning + independent copy | Theo mức thay đổi | Object count, checksum, restore sample |
| Queue/event store | Messaging owner | Retention/replay hoặc backup theo thiết kế | Theo khả năng tái tạo event | Offset, schema, replay test |
| IaC/config | Platform owner | Version control + protected mirror | Theo release/change | Commit, module version, state recovery |
| Secret/key/certificate | Security/platform owner | Vault/PKI recovery process | Theo yêu cầu truy cập/giải mã | Key recovery test, access audit |
| Artifact/image | Release/platform owner | Registry retention/mirror | Theo release cần phục hồi | Digest, signature, retrieval test |
| Runbook/architecture | Service owner | Versioned repository + independent reference | Cập nhật theo change | Read access và review history |
| Audit/log | Security/operations owner | Archive theo policy | Theo điều tra/tuân thủ | Retention, integrity, retrieval test |

Điền RPO/RTO theo mục tiêu đã phê duyệt, không sao chép một giá trị chung cho mọi hàng. Nếu tài sản chưa có owner hoặc chưa xác định được phương pháp bảo vệ, ghi rõ gap và kế hoạch xử lý.

## 12. Kiểm chứng backup có thể phục hồi

Backup job báo thành công chỉ chứng minh bước tạo bản sao đã hoàn tất theo tiêu chí của công cụ. Nó chưa chứng minh dữ liệu đầy đủ, có thể giải mã, tương thích với ứng dụng hoặc restore trong RTO.

### Kiểm tra tự động sau backup

- Job status, duration và dung lượng có nằm trong baseline không.
- Chuỗi full/incremental/log có liên tục không.
- Checksum, manifest hoặc integrity check có đạt không.
- Số record/object có biến động bất thường không.
- Backup có nằm đúng location/account/region và retention policy không.
- Bản sao phụ đã hoàn tất và không chỉ là trạng thái pending không.
- Key reference còn hoạt động và được bảo vệ đúng không.
- Alert được gửi khi job thất bại hoặc quá hạn không.

### Restore test

Thực hiện restore vào môi trường cô lập hoặc môi trường thử nghiệm được phê duyệt:

1. Chọn một backup point theo kịch bản cần kiểm chứng.
2. Xác nhận quyền, key, artifact và công cụ cần thiết.
3. Khôi phục dữ liệu theo đúng runbook.
4. Kiểm tra schema, log chain, checksum và quan hệ dữ liệu.
5. Khởi động ứng dụng với phiên bản/cấu hình tương thích.
6. Chạy kiểm tra nghiệp vụ và dependency.
7. Đo thời gian thực tế và điểm dữ liệu phục hồi.
8. Ghi vấn đề, owner và hành động khắc phục.

Restore test nên bao gồm cả một phần dữ liệu và kịch bản phục hồi toàn bộ theo mức độ quan trọng. Một sample restore có thể phát hiện lỗi cơ bản nhưng không chứng minh hệ thống lớn có thể khôi phục trong RTO.

### Kiểm tra tính hợp lệ nghiệp vụ

Không chỉ đếm số hàng. Hãy xác minh:

- Quan hệ khóa ngoại và tham chiếu object.
- Số dư, tổng tiền, trạng thái đơn và ledger.
- Event đã xử lý so với offset/checkpoint.
- Không có giao dịch trùng hoặc khoảng trống bất thường.
- Schema tương thích với phiên bản ứng dụng.
- Quyền và audit trail vẫn đúng.
- Chức năng người dùng quan trọng hoạt động đầu cuối.

## 13. Vai trò và trách nhiệm

Backup là trách nhiệm phối hợp giữa service owner, data owner, platform/operations, security và nhóm ứng dụng.

| Vai trò | Trách nhiệm |
|---|---|
| Service owner | Xác định chức năng quan trọng, tác động, RPO/RTO và ưu tiên phục hồi |
| Data owner | Phân loại dữ liệu, xác định nguồn sự thật, retention và tính toàn vẹn |
| DBA/data platform | Chọn phương pháp backup database, log, consistency và restore |
| Platform/infrastructure | Bảo vệ IaC, network, storage, account, quota và backup infrastructure |
| Security/key owner | Bảo vệ key/secret, quyền truy cập, immutability và audit |
| Application owner | Xác định cấu hình, artifact, schema, dependency và kiểm tra nghiệp vụ |
| Operations/on-call | Theo dõi backup job, xử lý cảnh báo, thực hiện runbook và ghi bằng chứng |
| Review/approval authority | Phê duyệt mục tiêu, ngoại lệ, rủi ro còn lại và điều kiện go-live |

Với mỗi tài sản cần một owner rõ ràng. Nếu nhiều nhóm cùng chịu trách nhiệm, phải ghi ai chịu trách nhiệm cuối cùng khi backup thất bại hoặc cần quyết định điểm phục hồi.

## 14. Ví dụ: phạm vi backup của dịch vụ đặt hàng

Giả sử dịch vụ đặt hàng có Order API, database giao dịch, payment worker, queue, object storage lưu hóa đơn, cấu hình triển khai và một số dịch vụ bên ngoài.

Nhóm phân tích theo chức năng:

- Tạo đơn hàng cần database, schema, cấu hình API, danh tính truy cập và outbox event.
- Thanh toán cần payment operation record, provider reference, worker config và reconciliation history.
- Hóa đơn cần object data, metadata database, encryption key và quyền truy cập storage.
- Xử lý bất đồng bộ cần queue hoặc nguồn event có thể replay, offset và inbox/deduplication.
- Khởi động lại dịch vụ cần artifact đúng phiên bản, IaC, network, secret reference, certificate và service identity.
- Điều tra sau sự cố cần audit log, backup job history, restore test, runbook và change record.

Nhóm quyết định database giao dịch cần full backup định kỳ kết hợp log backup để hỗ trợ point-in-time recovery; object storage cần versioning và bản sao độc lập; queue cần retention đủ cho replay và quy trình đồng bộ offset với trạng thái nghiệp vụ; IaC và artifact cần được giữ theo release; secret và key dùng quy trình recovery riêng.

Trong restore test, database được phục hồi nhưng ứng dụng chưa khởi động được vì certificate private key nằm trong một vault không có bản sao độc lập. Đây là một gap quan trọng: dữ liệu backup có thể đọc được nhưng workload không thể thiết lập kết nối bảo mật. Nhóm bổ sung quy trình khôi phục key/PKI có kiểm soát, diễn tập quyền break-glass và cập nhật runbook.

Ví dụ này cho thấy phạm vi backup phải bao gồm các điều kiện phụ trợ để sử dụng dữ liệu, không chỉ bản thân database và file.

## 15. Dùng danh mục backup trong Operational Readiness Review

ORR cần xác nhận các tài sản quan trọng đã được nhận diện, bảo vệ và có bằng chứng có thể phục hồi.

### Câu hỏi về phạm vi

- Các chức năng quan trọng và nguồn dữ liệu chuẩn đã được liệt kê chưa?
- Database, object, queue, event, file và audit data có owner không?
- Cấu hình, IaC, schema, artifact và release reference có thể lấy lại không?
- Secret/key/certificate có quy trình recovery an toàn không?
- Tài sản được coi là tái tạo có nguồn, quy trình và thời gian rebuild đã kiểm chứng không?

### Câu hỏi về mục tiêu và chính sách

- RPO/RTO có được phê duyệt theo tác động nghiệp vụ không?
- Backup method có đáp ứng consistency và point-in-time recovery cần thiết không?
- Retention có đủ để phát hiện sự cố muộn không?
- Bản sao có độc lập với miền lỗi và quyền quản trị production không?
- Immutability, encryption, key management và access control đã được xác minh chưa?

### Câu hỏi về bằng chứng và phục hồi

- Backup job có báo cáo và alert khi thất bại không?
- Có checksum/integrity verification và catalog để tìm đúng backup không?
- Restore test có đo RPO/RTO và kiểm tra nghiệp vụ không?
- Runbook, quyền, khóa và dependency có thể truy cập khi production mất không?
- Có owner, reviewer và hành động cho các gap chưa đóng không?

Nếu backup chưa từng được restore, key không thể khôi phục hoặc catalog không xác định được bản sao cần dùng, ORR cần ghi nhận khoảng trống trước khi quyết định triển khai.

## 16. Checklist xác định phạm vi backup

Trước khi bàn giao dịch vụ, hãy xác nhận:

- [ ] Chức năng quan trọng, tác động khi mất dữ liệu và nguồn sự thật đã được xác định.
- [ ] RPO/RTO được phê duyệt cho từng nhóm tài sản quan trọng.
- [ ] Database, object, file, queue/event, ledger và audit data đã được xem xét.
- [ ] Cấu hình ứng dụng, IaC, schema, policy, pipeline và artifact có thể khôi phục.
- [ ] Secret, key, certificate và bootstrap identity có quy trình bảo vệ/phục hồi riêng.
- [ ] Tài sản được đánh dấu tái tạo có nguồn, quy trình và thời gian rebuild đã kiểm chứng.
- [ ] Consistency boundary và thứ tự restore giữa các hệ thống được mô tả.
- [ ] Backup location, miền lỗi, encryption, retention và immutability được ghi nhận.
- [ ] Catalog có owner, resource reference, backup point và runbook.
- [ ] Backup job có log, alert, integrity check và lịch sử thực thi.
- [ ] Restore test xác minh dữ liệu, cấu hình, key và chức năng nghiệp vụ.
- [ ] Bằng chứng có thể truy cập khi hệ thống production hoặc tài liệu chính không khả dụng.
- [ ] Các gap chưa đóng có owner, deadline và quyết định rủi ro.

## Kết luận

Phạm vi backup cần phản ánh những gì dịch vụ cần để khôi phục chức năng nghiệp vụ, không chỉ những dữ liệu dễ sao lưu nhất. Database, object, queue, cấu hình, IaC, schema, artifact, secret/key, quyền truy cập và bằng chứng vận hành có vai trò khác nhau nhưng có thể cùng cần thiết cho một lần phục hồi thành công.

Khi mỗi tài sản có owner, mục tiêu RPO/RTO, phương pháp bảo vệ, vị trí bản sao, retention, dependency và bằng chứng restore, đội ngũ có thể xác định khoảng trống trước production và tổ chức phục hồi theo thứ tự có kiểm soát. Backup chỉ thực sự có giá trị vận hành khi đội ngũ tìm được, giải mã, khôi phục và xác nhận dữ liệu cùng cấu hình hoạt động đúng trong thời gian mục tiêu.
