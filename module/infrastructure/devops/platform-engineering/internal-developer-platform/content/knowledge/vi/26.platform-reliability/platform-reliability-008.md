# Sao lưu và phục hồi cấu hình, metadata, quyền và trạng thái thực thi

Internal Developer Platform (IDP) là sản phẩm nội bộ giúp lập trình viên tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để nền tảng tiếp tục hoạt động sau lỗi hạ tầng, lỗi vận hành, xóa nhầm hoặc sự cố bảo mật, cần bảo vệ nhiều loại dữ liệu khác nhau: cấu hình nền tảng, metadata trong service catalog, quan hệ ownership, policy và quyền truy cập, secret reference, trạng thái workflow, lịch sử triển khai và trạng thái của các tài nguyên được quản lý.

Một bản sao lưu database đơn lẻ không đủ để phục hồi toàn bộ IDP. Cấu hình có thể nằm trong Git; metadata và trạng thái yêu cầu nằm trong database; artifact và log nằm trong object storage; quyền được quản lý ở identity provider và policy engine; trạng thái tài nguyên thực tế lại nằm trong cloud provider hoặc Kubernetes. Nếu chỉ khôi phục một phần, IDP có thể hiển thị sai trạng thái, cấp quyền không chính xác hoặc chạy lại một workflow đã tạo tài nguyên trước đó.

Thiết kế backup và recovery cần xác định rõ dữ liệu nào là nguồn có thẩm quyền, cách tạo bản sao nhất quán qua nhiều hệ thống, thứ tự khôi phục, cách kiểm tra sau restore và cách vận hành trong môi trường sạch. Mục tiêu là khôi phục đúng khả năng phục vụ và tính toàn vẹn của nền tảng trong giới hạn RPO/RTO đã thống nhất.

## 1. Xác định những gì cần được bảo vệ

Trước khi chọn công cụ backup, hãy lập danh mục tài sản dữ liệu và xác định hậu quả nếu chúng bị mất, sai lệch hoặc lộ ra ngoài.

| Nhóm dữ liệu | Ví dụ | Rủi ro khi mất hoặc sai lệch |
|---|---|---|
| Platform configuration | Runtime profile, template, service offering, policy, workflow definition | Không thể tạo hoặc vận hành dịch vụ theo chuẩn; hành vi nền tảng thay đổi ngoài dự kiến |
| Service metadata | Service ID, owner, project, environment, dependency, catalog annotations | Mất ownership, phân quyền sai hoặc không tìm được tài nguyên |
| Identity và authorization | Group mapping, role binding, policy assignment, service ownership | Cấp quyền dư thừa hoặc từ chối quyền hợp lệ |
| Secret/certificate metadata | Secret reference, version ID, lease metadata, certificate inventory | Workload không thể lấy credential hoặc không biết credential nào còn hiệu lực |
| Secret/key material | Private key, encryption key, signing key, credential | Mất khả năng giải mã/đăng nhập hoặc tạo ra rủi ro lộ bí mật |
| Execution state | Workflow request, step status, queue/outbox/inbox, idempotency record | Chạy lặp side effect, bỏ sót thao tác hoặc không biết tài nguyên đã được tạo chưa |
| IaC state | Terraform/OpenTofu state, lock metadata, plan references | Mất liên kết giữa cấu hình khai báo và tài nguyên thực tế |
| Release/deployment metadata | Artifact digest, desired revision, deployment history, approval record | Không thể truy vết hoặc khôi phục đúng phiên bản |
| Audit và observability | Audit event, event timeline, incident metadata | Mất bằng chứng điều tra và khó xác minh hành động đã xảy ra |
| User-generated content | Service description, documentation links, onboarding metadata | Mất ngữ cảnh sử dụng và thông tin vận hành |

Danh mục cần bao gồm cả dữ liệu do IDP sở hữu và dữ liệu chỉ được IDP tham chiếu. Ví dụ, IDP có thể lưu `secretRef` nhưng giá trị secret nằm trong secret manager; catalog chỉ lưu resource ID của cloud nhưng tài nguyên thực tế do cloud provider quản lý. Backup phải ghi rõ vị trí, owner và cách khôi phục của từng loại.

## 2. Phân biệt backup với nguồn có thẩm quyền

Không phải mọi dữ liệu đều nên được phục hồi bằng cách ghi đè bản backup vào hệ thống. Một số dữ liệu có nguồn có thẩm quyền bên ngoài IDP và cần được đồng bộ lại sau recovery.

Ví dụ:

- Git repository có thể là nguồn có thẩm quyền cho template, workflow definition và policy-as-code.
- Organizational IdP hoặc directory là nguồn có thẩm quyền cho user, group và trạng thái nhân sự.
- Secret manager hoặc KMS là nguồn có thẩm quyền cho secret version và key material.
- Cloud provider hoặc Kubernetes API là nguồn có thẩm quyền cho trạng thái tài nguyên đang tồn tại.
- Database của IDP là nguồn có thẩm quyền cho operation record, catalog metadata nội bộ hoặc request history do nền tảng tạo.

Backup giữ khả năng phục hồi khi nguồn chính mất hoặc dữ liệu bị hỏng. Reconciliation đưa dữ liệu nội bộ về khớp với nguồn hiện tại. Hai cơ chế bổ sung nhau: restore bản sao gần nhất để khôi phục nền tảng, sau đó đối chiếu với các nguồn có thẩm quyền để tránh phục hồi trạng thái đã lỗi thời.

Không nên tự động ghi đè directory hoặc cloud state từ bản backup cũ nếu hệ thống nguồn vẫn hoạt động và có thay đổi mới hơn. Cần xác định rõ dữ liệu nào restore, dữ liệu nào re-import, dữ liệu nào reconcile và dữ liệu nào chỉ giữ để audit.

## 3. Xác định RPO và RTO theo từng khả năng

Recovery Point Objective (RPO) là mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian giữa thời điểm sự cố và dữ liệu gần nhất có thể phục hồi. Recovery Time Objective (RTO) là thời gian mục tiêu để khôi phục một dịch vụ hoặc khả năng về mức hoạt động đã định nghĩa.

Không nên đặt một RPO/RTO chung cho toàn bộ IDP. Mất 15 phút catalog metadata có thể chấp nhận được trong một số tổ chức, nhưng mất 15 phút thay đổi quyền thu hồi hoặc trạng thái cấp credential có thể gây rủi ro lớn hơn.

| Thành phần | RPO minh họa | RTO minh họa | Lý do cần cân nhắc |
|---|---:|---:|---|
| Platform configuration | 1 giờ hoặc theo commit | 4 giờ | Có thể tái triển khai từ Git nếu repository còn nguyên |
| Service catalog metadata | 15 phút | 2 giờ | Cần bảo toàn ownership và resource references |
| Authorization mapping | 5-15 phút hoặc đồng bộ lại từ IdP | 1 giờ | Trạng thái cũ có thể giữ quyền đã bị thu hồi |
| Workflow execution state | Gần thời gian thực cho thao tác quan trọng | 1-2 giờ | Tránh lặp provisioning hoặc bỏ sót operation đang chạy |
| IaC state | Theo mỗi lần apply thành công | 1-2 giờ | State cần khớp tài nguyên thực tế để tránh drift/phá hủy nhầm |
| Audit records | Theo yêu cầu tuân thủ, thường gần liên tục | Theo chính sách điều tra | Bằng chứng có thể cần giữ ngay cả khi hệ thống chính lỗi |

Các giá trị trên chỉ minh họa cách phân loại. RPO/RTO chính thức cần dựa trên business impact analysis, dependency, chi phí, khả năng kỹ thuật và mức dịch vụ cam kết. Phải định nghĩa “phục hồi xong” là gì: database online, API đọc được, hay người dùng thực sự hoàn thành được các journey quan trọng.

## 4. Phân loại mức độ quan trọng và thứ tự phục hồi

IDP có thể chia dữ liệu và khả năng thành các tier:

- **Tier 0 – Trust và recovery foundation:** khóa mã hóa cần thiết, backup catalog, cấu hình bootstrap, identity/federation recovery và bản sao audit quan trọng.
- **Tier 1 – Control plane core:** database catalog, workflow state, policy và cấu hình phục vụ đăng nhập, authorization, request processing.
- **Tier 2 – Delivery capabilities:** template, pipeline integration, artifact metadata, IaC state reference và deployment history.
- **Tier 3 – Convenience và historical data:** dashboard cache, dữ liệu phân tích có thể tái tạo, bản xem trước hoặc dữ liệu tạm.

Phân loại không chỉ dựa trên mức quan trọng của dữ liệu mà còn dựa vào dependency. Ví dụ, khôi phục database IDP mà không có encryption key thì dữ liệu có thể không đọc được; khôi phục API nhưng chưa có identity provider hoặc policy engine thì người dùng không thể thực hiện hành động an toàn.

Thứ tự phục hồi cần được mô tả trong recovery dependency graph và runbook. Không nên tự suy ra thứ tự chỉ từ danh sách backup job.

## 5. Chọn chiến lược backup phù hợp với từng loại dữ liệu

Các hệ thống khác nhau cần cách backup khác nhau:

| Dữ liệu | Phương pháp thường dùng | Lưu ý |
|---|---|---|
| Git-managed configuration | Git remote, protected branch/tag, mirror hoặc bundle định kỳ | Bảo vệ cả repository, permission và signing key cần thiết |
| Relational database | Snapshot, full/incremental backup, WAL/binlog archive | Cần transaction consistency và point-in-time recovery |
| Object storage | Versioning, replication, object lock hoặc backup copy | Bảo vệ khỏi xóa nhầm, overwrite và ransomware |
| IaC state | Backend versioning, snapshot và export mã hóa | Giữ lock semantics, lineage và state version |
| Workflow state | Database backup, event log hoặc durable queue snapshot | Cần tránh phục hồi trạng thái khiến side effect chạy lặp |
| Secret manager | Native encrypted backup và quy trình bảo vệ key | Backup secret phải giữ được key cần giải mã, tách quyền truy cập |
| PKI | CA database, certificate metadata, revocation data và private key | Mất CA key có thể làm mất khả năng ký hoặc xác minh |
| Audit | Append-only export hoặc immutable storage | Bảo vệ tính toàn vẹn, retention và quyền truy cập |

Không dùng một công cụ backup duy nhất cho mọi loại dữ liệu nếu nó không bảo đảm semantics phù hợp. Snapshot filesystem có thể không nhất quán với transaction database đang chạy; copy file queue khi broker đang ghi có thể không tạo được trạng thái có thể phục hồi.

## 6. Sao lưu cấu hình nền tảng theo hướng khai báo

Runtime profile, service template, workflow definition, policy và service offering nên được quản lý dưới dạng cấu hình có phiên bản. Git giúp review thay đổi, so sánh revision, truy vết người sửa và tái tạo cấu hình sau sự cố.

Một chiến lược có thể gồm:

- Lưu cấu hình chuẩn trong repository được bảo vệ.
- Bắt buộc review và code owner cho thay đổi policy, workflow đặc quyền và cấu hình production.
- Tag release hoặc ghi commit SHA được triển khai.
- Mirror repository đến vị trí backup độc lập với Git provider chính.
- Sao lưu metadata của repository, permission, branch protection và webhook configuration cần thiết.
- Lưu tài liệu bootstrap để dựng lại repository access và pipeline khi provider chính không sẵn sàng.

Git remote không phải backup đầy đủ nếu toàn bộ repository và quyền quản trị cùng phụ thuộc một tenant/provider có thể bị xóa. Cần bản sao độc lập, kiểm tra khả năng clone/restore và bảo vệ signing key hoặc credential dùng để xác minh cấu hình.

## 7. Sao lưu database metadata với tính nhất quán giao dịch

Database của IDP có thể chứa service catalog, ownership, project mapping, request record, workflow metadata, integration configuration và audit reference. Cần chọn backup theo kích thước, RPO, khả năng phục hồi và đặc tính database.

Các phương pháp phổ biến:

- Full backup định kỳ làm điểm nền.
- Incremental/differential backup để giảm thời gian và dung lượng.
- Transaction log shipping hoặc WAL/binlog archive cho point-in-time recovery.
- Snapshot nhất quán theo transaction hoặc snapshot được database hỗ trợ.
- Replica ở vùng khác để giảm thời gian khôi phục, kết hợp backup độc lập để chống lỗi logic hoặc xóa nhầm.

Replica không thay thế backup: thao tác xóa nhầm hoặc dữ liệu bị mã hóa sai có thể được replicate ngay sang bản sao. Backup cần có retention và khả năng point-in-time restore để quay lại trước thời điểm lỗi.

Khi database chứa nhiều bảng có quan hệ, phải khôi phục từ một điểm nhất quán. Không ghép snapshot của catalog ở 10:00 với workflow state ở 10:20 nếu các bản ghi có tham chiếu chéo và không có cơ chế đối chiếu.

## 8. Sao lưu metadata và quan hệ ownership

Service catalog không chỉ chứa tên dịch vụ. Metadata có thể bao gồm owner team, lifecycle state, repository URL, environment, dependency, resource reference, support channel, cost center và liên kết runbook.

Các quan hệ này cần được backup và kiểm tra tính toàn vẹn:

- Mọi service có owner hoặc trạng thái ownerless được quản lý rõ.
- Resource reference trỏ đến đúng cloud account/project và resource ID.
- Team/project membership có định danh ổn định.
- Dependency graph không tham chiếu service đã bị xóa mà không có tombstone.
- Metadata do người dùng nhập được phân biệt với metadata đồng bộ từ nguồn bên ngoài.
- Lifecycle state và lịch sử thay đổi được bảo toàn.

Khi restore, không nên tự động kích hoạt lại service đã được decommission sau thời điểm backup. Cần so sánh với cloud inventory và nguồn có thẩm quyền để xác định resource còn tồn tại hay đã bị xóa hợp lệ.

## 9. Bảo vệ backup của quyền và cấu hình authorization

Role binding, group mapping, ownership relation, policy assignment và approval configuration là dữ liệu nhạy cảm. Backup cũ có thể phục hồi quyền đã bị thu hồi; do đó restore authorization cần được xem xét đặc biệt.

Một chiến lược phù hợp:

- Backup policy-as-code cùng revision và approval history.
- Backup metadata của role/group mapping và resource scope.
- Đồng bộ lại user/group từ organizational IdP sau khi khôi phục.
- Không tự khôi phục quyền đặc quyền chỉ từ snapshot cũ nếu nguồn danh tính đã thay đổi.
- Tạm thời khóa các hành động nhạy cảm trong recovery mode cho đến khi authorization được xác minh.
- Chạy policy diff để nhận diện quyền mới được thêm, quyền cũ bị phục hồi hoặc mapping không còn hợp lệ.
- Dùng default deny khi identity hoặc policy state chưa đủ tin cậy.

Ví dụ, bản backup ghi `user-a` thuộc `platform-operators`, nhưng directory hiện tại đã loại người dùng khỏi nhóm. Nếu restore mapping cũ mà không reconcile, IDP có thể cấp lại quyền quản trị. Vì vậy, quyền được đồng bộ từ nguồn identity cần được làm mới trước khi mở lại các thao tác đặc quyền.

## 10. Backup secret, certificate và encryption key

Secret và key material cần chiến lược riêng vì backup vừa phải bảo đảm khả năng phục hồi vừa tránh tạo thêm bản sao dễ bị lộ.

Các nguyên tắc:

- Dùng native backup của secret manager hoặc KMS/HSM theo khuyến nghị của nhà cung cấp.
- Mã hóa backup bằng key quản lý độc lập với hệ thống đang được backup.
- Tách quyền tạo backup, đọc backup và khôi phục key material.
- Giữ key-encryption key hoặc quy trình recovery key ở vị trí độc lập, có kiểm soát và được kiểm thử.
- Không ghi secret plaintext vào archive, log hoặc manifest.
- Backup metadata version, lease và policy cùng với giá trị cần thiết để khôi phục.
- Kiểm tra khả năng giải mã backup trong môi trường recovery mà không đưa key vào hệ thống không tin cậy.

Nếu backup được mã hóa bằng key nằm duy nhất trong cùng KMS đang mất, bản backup có thể không sử dụng được. Ngược lại, lưu recovery key không được bảo vệ sẽ tạo ra một điểm xâm nhập có thể giải mã toàn bộ backup. Cần thiết kế key hierarchy và quy trình dual control hoặc quorum phù hợp với mức nhạy cảm.

Certificate backup có thể cần CA database, private signing key, serial number, CRL/OCSP state và trust bundle. Mất CA private key có thể buộc tổ chức phải dựng CA mới và phát hành lại certificate; không thể giả định certificate cũ có thể tiếp tục gia hạn.

## 11. Sao lưu IaC state và resource inventory

IaC state là liên kết giữa cấu hình khai báo và tài nguyên thực tế. Nó có thể chứa resource ID, thuộc tính nhạy cảm và đôi khi cả secret value. Backup state cần giữ version, lineage, serial hoặc metadata tương đương của công cụ, backend location và lock behavior.

Các biện pháp:

- Bật versioning và snapshot cho state backend.
- Mã hóa khi truyền và khi lưu.
- Giới hạn quyền đọc/ghi theo project và environment.
- Giữ lock để tránh nhiều apply hoặc restore cùng lúc.
- Sao lưu state sau mỗi lần apply quan trọng và trước migration backend.
- Không phục hồi state cũ rồi apply ngay mà chưa đối chiếu resource inventory.
- Bảo vệ state backup khỏi bị ghi đè hoặc xóa cùng với tài khoản cloud chính.

State có thể lệch với tài nguyên nếu có thay đổi thủ công hoặc sự cố giữa apply. Sau restore, cần chạy refresh/plan hoặc cơ chế import/reconcile theo quy trình an toàn để xác nhận state phản ánh tài nguyên thật. Không dùng một plan cũ sau khi state hoặc module version đã thay đổi.

## 12. Sao lưu trạng thái workflow và tác vụ đang thực thi

Execution state của IDP có thể chứa request đã nhận, trạng thái từng bước, retry count, lease, lock, callback, event inbox/outbox và idempotency record. Nếu khôi phục workflow state không đúng, một provisioning action có thể bị chạy lặp hoặc bị bỏ dở mà không ai biết.

Phân biệt các nhóm:

- **Historical execution:** workflow đã kết thúc; chủ yếu phục vụ audit và truy vết.
- **Pending execution:** đã nhận nhưng chưa bắt đầu; có thể tiếp tục nếu precondition còn hợp lệ.
- **Running execution:** có worker hoặc external operation đang thực thi; cần xác định trạng thái thật trước khi resume.
- **Partially completed execution:** một số side effect đã xảy ra; cần reconcile trước khi retry.
- **Canceled/failed execution:** giữ kết quả và trạng thái để không vô tình khởi chạy lại.

Không nên chỉ restore trạng thái `Running` từ snapshot rồi khởi động worker. Worker cũ có thể đã tạo resource ở cloud trước khi IDP mất kết nối. Recovery cần query external operation hoặc resource ID, kiểm tra idempotency key và xác định bước tiếp theo dựa trên observed state.

## 13. Giữ queue, outbox, inbox và idempotency record nhất quán

Queue và event store có thể là nguồn trạng thái quan trọng của workflow. Nếu database ghi request đã gửi nhưng queue mất message, operation có thể bị kẹt. Nếu queue được phục hồi nhưng inbox đã mất deduplication record, event có thể được xử lý lại.

Khi backup/restore cần xác định:

- Inbox record nào đã được commit và event nào đã xử lý.
- Outbox record nào đã publish và sender có thể gửi lại hay không.
- Queue offset/sequence và consumer checkpoint.
- Idempotency key, result record và TTL lưu giữ.
- Lease/lock đang được worker giữ và thời hạn của chúng.
- External operation ID ở cloud/Git/CI provider.

Sau restore, có thể cần tạm dừng consumer, khôi phục database và broker theo checkpoint tương thích, rồi chạy reconciliation trước khi mở lại queue. Nếu không thể bảo đảm snapshot đồng thời, dùng event log hoặc replay có kiểm soát từ một watermark đã xác minh.

## 14. Tạo backup nhất quán qua nhiều hệ thống

Một IDP thường lưu dữ liệu ở nhiều dịch vụ. Backup từng hệ thống vào các thời điểm khác nhau có thể tạo ra tập dữ liệu không tương thích. Ví dụ, catalog snapshot đã ghi resource mới nhưng cloud inventory backup chưa có resource đó; workflow state đã đánh dấu completed nhưng outbox chưa được backup.

Có thể chọn một trong các chiến lược:

- **Coordinated snapshot:** tạm dừng ghi hoặc dùng checkpoint chung để tạo snapshot nhất quán.
- **Application-consistent backup:** dùng transaction log, quiesce hook hoặc API snapshot của ứng dụng.
- **Event-log recovery:** restore dữ liệu nền rồi replay event sau một watermark/checkpoint.
- **Reconciliation-based recovery:** restore từng nguồn, sau đó đối chiếu trạng thái với các hệ thống có thẩm quyền.

Không phải lúc nào cũng cần dừng toàn bộ IDP để backup. Có thể dùng database-native consistent backup và event log để phục hồi theo thời điểm. Tuy nhiên, cần tài liệu hóa điểm nhất quán và các giới hạn của từng thành phần.

## 15. Mã hóa, cách ly và chống sửa đổi backup

Backup thường tập trung nhiều dữ liệu có giá trị cao: source configuration, role mapping, resource identifiers, audit, secret metadata và state. Nếu kẻ tấn công có thể xóa hoặc sửa cả production lẫn backup, khả năng phục hồi sẽ mất.

Các kiểm soát quan trọng:

- Mã hóa dữ liệu khi truyền và khi lưu.
- Dùng backup account/subscription/project tách biệt với production.
- Tách credential backup khỏi credential quản trị workload.
- Immutable storage hoặc object lock cho bản backup cần chống xóa/sửa.
- Retention policy được bảo vệ và có audit khi thay đổi.
- Multi-region hoặc off-site copy để giảm rủi ro mất vùng.
- Kiểm tra checksum, manifest và tính toàn vẹn sau khi copy.
- Giám sát thao tác xóa, thay retention, thay encryption key và truy cập backup.
- Áp dụng MFA/dual control cho thao tác restore dữ liệu nhạy cảm.

Immutability không thay thế encryption và access control. Một bản backup không thể sửa nhưng ai cũng đọc được vẫn là rủi ro lớn. Cần kiểm soát cả quyền đọc, quyền khôi phục và quyền thay đổi chính sách lưu trữ.

## 16. Thiết kế retention và vòng đời bản backup

Retention cần cân bằng khả năng phục hồi, điều tra, tuân thủ và chi phí. Lưu quá ngắn có thể không còn bản sạch trước thời điểm phát hiện sự cố; lưu quá lâu làm tăng chi phí và lượng dữ liệu nhạy cảm tồn tại.

Một chính sách có thể kết hợp:

- Backup thường xuyên với thời hạn ngắn cho phục hồi vận hành.
- Daily/weekly recovery points để khôi phục sau khi lỗi được phát hiện muộn.
- Monthly hoặc long-term archive theo yêu cầu tuân thủ.
- Immutable retention cho các bản backup quan trọng.
- Legal hold hoặc incident hold khi cần bảo toàn bằng chứng.
- Quy trình xóa hết hạn có audit và xác minh bản sao phụ.

Với secret và dữ liệu cá nhân, retention cần theo nguyên tắc tối thiểu cần thiết. Backup chứa dữ liệu đã bị xóa khỏi hệ thống chính vẫn có thể tồn tại cho đến khi hết retention; cần công bố và kiểm soát truy cập. Nếu yêu cầu xóa dữ liệu bắt buộc áp dụng cả backup, cần thiết kế quy trình cryptographic erasure hoặc expiration phù hợp, không giả định xóa record production là đủ.

## 17. Phục hồi theo thứ tự dependency

Một recovery runbook cần xác định thứ tự khôi phục để thành phần phụ thuộc không khởi động với cấu hình hoặc danh tính sai.

Thứ tự khái niệm có thể là:

1. Khôi phục recovery foundation: DNS/network cần thiết, backup access, encryption/recovery keys và trust roots.
2. Khôi phục identity và quyền quản trị tối thiểu để operator truy cập môi trường recovery.
3. Khôi phục secret manager, KMS/PKI hoặc thiết lập đường truy cập an toàn đến các dịch vụ này.
4. Khôi phục database và object storage cốt lõi của IDP.
5. Khôi phục queue, event store, workflow state và idempotency records theo checkpoint tương thích.
6. Khôi phục cấu hình khai báo, policy và service catalog; đối chiếu với Git/IdP nguồn.
7. Khôi phục controller, integration adapter, portal và API.
8. Reconcile cloud/runtime resources, kiểm tra quyền và trạng thái thực thi.
9. Mở lại các journey theo tier, bắt đầu từ read-only rồi đến thao tác có side effect.

Thứ tự cụ thể tùy kiến trúc. Ví dụ, identity provider có thể là dịch vụ SaaS bên ngoài và vẫn hoạt động; khi đó chỉ cần khôi phục federation config và provisioning connector. Điều quan trọng là runbook phải mô tả dependency thực tế, không áp dụng máy móc một danh sách chung.

## 18. Khôi phục trong môi trường sạch (clean-room recovery)

Nếu sự cố có thể liên quan ransomware, credential compromise hoặc quyền quản trị bị chiếm, không nên restore trực tiếp vào môi trường cũ mà chưa xác minh. Kẻ tấn công có thể còn giữ quyền hoặc persistence mechanism.

Clean-room recovery tạo một môi trường cách ly với:

- Tài khoản/cloud project hoặc subscription recovery riêng.
- Network segmentation và egress allowlist.
- Image nền đã xác minh chữ ký và nguồn gốc.
- Credential và key được cấp mới hoặc khôi phục theo quy trình an toàn.
- Quyền quản trị tối thiểu, MFA và dual control.
- Bản backup được kiểm tra checksum, thời điểm và nguồn.
- Không tự động kết nối với production hoặc mở webhook trước khi kiểm tra.

Trong clean room, nhóm có thể khôi phục database, kiểm tra policy, scan cấu hình, xác minh audit và chạy test. Sau khi xác định môi trường sạch, thực hiện cutover theo kế hoạch. Nếu nguyên nhân sự cố chưa rõ, cần giữ bản backup và log phục vụ điều tra thay vì ghi đè hoặc xóa chúng.

## 19. Tránh chạy lặp side effect khi phục hồi workflow

Một trong những rủi ro lớn nhất khi khôi phục IDP là chạy lại tác vụ tạo hoặc thay đổi tài nguyên đã hoàn tất ở hệ thống ngoài. Ví dụ, workflow đã tạo database nhưng chưa kịp cập nhật trạng thái `Succeeded` vào IDP. Sau restore, operation có thể hiện `Running` hoặc `Pending` dù database đã tồn tại.

Trước khi resume operation:

- Kiểm tra request ID, idempotency key và external operation ID.
- Query cloud/Git/CI provider để xác định side effect đã xảy ra chưa.
- So sánh resource ID, tag và ownership với catalog.
- Kiểm tra trạng thái queue và callback.
- Xác định operation có thể retry an toàn hay cần bước compensation.
- Đánh dấu kết quả đã được xác minh trước khi cho phép worker tiếp tục.

Nếu external API hỗ trợ idempotency key, phải giữ nguyên key qua recovery. Không sinh key mới khi retry cùng một thao tác. Nếu không có cơ chế idempotency, dùng resource identity ổn định và precondition để tránh tạo trùng.

## 20. Phục hồi authorization theo nguyên tắc fail closed

Trong thời gian recovery, dữ liệu identity và permission có thể chưa đầy đủ. Không nên mở tất cả quyền để “làm cho portal hoạt động”.

Một trình tự an toàn:

- Khôi phục một nhóm operator tối thiểu đã được xác minh để thực hiện recovery.
- Kết nối lại organizational IdP và lấy trạng thái user/group hiện tại.
- Khôi phục policy-as-code từ revision đã được review.
- Đồng bộ group mapping và ownership.
- Chạy policy diff để phát hiện role hoặc binding dư thừa.
- Kiểm tra quyền truy cập secret, production và tài nguyên dùng chung.
- Chỉ mở các action self-service khi authorization và audit hoạt động bình thường.

Nếu cần break-glass, quyền phải có thời hạn, scope hẹp, lý do, người chịu trách nhiệm và audit riêng. Sau recovery, thu hồi quyền tạm và review toàn bộ thao tác đã thực hiện.

## 21. Phục hồi secret và certificate mà không làm mất trust

Khôi phục secret manager cần đảm bảo cả dữ liệu mã hóa và khả năng giải mã. Trước khi mở truy cập workload, xác minh encryption key, version metadata, policy và audit. Nếu key có thể đã bị xâm nhập, cân nhắc tạo key mới và re-encrypt/rotate credential thay vì khôi phục nguyên trạng.

Với certificate authority:

- Khôi phục CA database và key material theo quy trình của PKI.
- Xác minh CA certificate, chain và trust anchor.
- Kiểm tra serial number, CRL/OCSP và trạng thái certificate đã revoke.
- Đánh giá certificate được cấp sau recovery point có bị thiếu khỏi database không.
- Nếu không thể khôi phục CA private key an toàn, lập kế hoạch dựng CA mới và phát hành lại certificate.
- Cập nhật trust bundle và xác minh client/server đã nhận cấu hình mới.

Không nên rollback certificate revocation state về snapshot cũ mà không đối chiếu danh sách thu hồi mới hơn. Làm vậy có thể khiến certificate đã bị thu hồi trở lại trạng thái được tin cậy.

## 22. Kiểm tra tính toàn vẹn sau khi restore

Restore hoàn tất về mặt kỹ thuật chưa có nghĩa dữ liệu và hành vi đúng. Cần chạy kiểm tra theo từng lớp:

| Lớp | Kiểm tra |
|---|---|
| Backup integrity | Checksum, manifest, encryption/decryption và backup timestamp |
| Database | Schema version, migration state, row counts hợp lý, foreign key và transaction consistency |
| Catalog metadata | Service ID duy nhất, owner hợp lệ, resource references và dependency links |
| Authorization | Group membership hiện tại, role binding, policy evaluation và default deny |
| Secrets/PKI | Có thể lấy credential được phép, key/certificate chain hợp lệ, expiry/revocation chính xác |
| Workflow | Không có operation chạy lặp; queue, inbox/outbox và idempotency state tương thích |
| IaC/resource | State đối chiếu với cloud inventory; không có plan phá hủy ngoài dự kiến |
| API/portal | Read path, search, create request và status page hoạt động |
| Audit | Event mới được ghi, thứ tự và retention được bảo toàn |
| User journey | Đăng nhập, tìm catalog, tạo sandbox resource và deploy thử hoàn tất |

Các kiểm tra cần dùng dữ liệu thử nghiệm hoặc tài nguyên sandbox trước khi mở hành động production. Nếu một lớp chưa xác minh, hiển thị rõ trạng thái degraded/recovery mode thay vì báo toàn bộ nền tảng healthy.

## 23. Thực hiện recovery theo từng giai đoạn và cutover

Không nhất thiết mở toàn bộ IDP ngay sau khi database khởi động. Có thể khôi phục theo giai đoạn:

1. **Recovery infrastructure:** network, identity bootstrap, KMS và storage.
2. **Data services:** database, object storage, queue và secret manager.
3. **Read-only control plane:** portal/catalog chỉ đọc, dashboard và trạng thái recovery.
4. **Reconciliation:** đối chiếu identity, cloud resources, Git configuration và workflow state.
5. **Limited operations:** mở các hành động ít rủi ro như đọc metadata hoặc tạo sandbox.
6. **Production operations:** mở provisioning, deploy, credential rotation và các hành động đặc quyền sau khi approval/audit được xác minh.

Cutover cần có điều kiện rõ: dữ liệu đã hội tụ, queue backlog trong ngưỡng, policy đã kiểm tra, DNS/endpoint trỏ đúng và monitoring hoạt động. Nếu có thể, giữ môi trường cũ ở trạng thái cách ly hoặc read-only cho đến khi xác minh dữ liệu đã được chuyển đầy đủ.

## 24. Xử lý thay đổi phát sinh sau recovery point

Backup có thể cũ hơn trạng thái hiện tại. Trong thời gian từ recovery point đến sự cố, có thể đã tạo service mới, thay đổi role, cấp secret, deploy release hoặc xóa tài nguyên. Những thay đổi này cần được phát hiện và xử lý.

Nguồn để tái dựng thay đổi có thể gồm:

- Git commit, tag và protected branch history.
- Cloud audit log và resource inventory.
- Organizational IdP audit/provisioning history.
- Secret manager version/lease history.
- CI/CD pipeline run và artifact registry.
- Immutable audit store, webhook event log hoặc message archive.
- Ticket/approval record và incident timeline.

Không nên replay mọi event sau recovery point một cách mù quáng. Một số event đã được phản ánh trong trạng thái nguồn hiện tại; một số đã bị supersede; một số có side effect không thể lặp. Phân loại event thành applied, superseded, pending, rejected hoặc needs manual review trước khi replay.

## 25. Kiểm soát backup và restore bằng quyền riêng

Backup và restore là hành động đặc quyền. Kẻ tấn công có thể xóa backup để cản phục hồi hoặc restore một bản cũ để đưa policy yếu trở lại.

Nên tách các vai trò:

- Backup operator: khởi chạy và theo dõi backup, không mặc định có quyền đọc plaintext.
- Backup storage administrator: quản lý retention/storage nhưng không thể thay đổi dữ liệu production.
- Restore approver: phê duyệt restore có tác động lớn hoặc dữ liệu nhạy cảm.
- Recovery operator: thực thi restore theo runbook và scope đã được duyệt.
- Security reviewer: xác minh nguồn backup, integrity và quyền sau restore.

Các hành động cần audit gồm tạo/xóa backup, thay retention, thay encryption key, export dữ liệu, restore, point-in-time selection, replay workflow và mở lại production access. Với thao tác có thể xóa dữ liệu, cần preview phạm vi và xác nhận độc lập.

## 26. Thiết kế runbook và kế hoạch disaster recovery

Runbook cần đủ cụ thể để người trực có thể thực hiện trong điều kiện áp lực và thiếu một số hệ thống thông thường.

Một runbook nên ghi:

- Phạm vi sự cố và tiêu chí kích hoạt DR.
- Người chỉ huy sự cố, vai trò và kênh liên lạc ngoài hệ thống IDP.
- Danh sách dependency và thứ tự phục hồi.
- Vị trí backup, quyền truy cập và quy trình lấy recovery key.
- Recovery point được chọn và lý do.
- Lệnh/API hoặc thao tác thực hiện theo từng bước.
- Precondition, expected result và cách xác minh từng bước.
- Quy trình xử lý dữ liệu sau recovery point.
- Điều kiện mở lại read/write và production operations.
- Kế hoạch rollback/failback nếu recovery environment không ổn định.
- Cách lưu bằng chứng và cập nhật incident timeline.

Runbook không nên phụ thuộc hoàn toàn vào portal hoặc credential đang có thể bị sự cố. Cần lưu bản sao offline hoặc ở vị trí độc lập, bảo vệ truy cập và kiểm tra khả năng sử dụng định kỳ.

## 27. Kiểm thử restore định kỳ, không chỉ kiểm tra backup job

Backup job thành công chỉ chứng minh dữ liệu đã được ghi theo quy trình của công cụ. Nó không chứng minh có thể giải mã, khôi phục đúng phiên bản, kết nối dependency hoặc hoàn tất journey.

Một chương trình kiểm thử có thể gồm:

- Kiểm tra checksum và khả năng đọc backup theo lịch.
- Restore database vào môi trường cách ly và chạy integrity checks.
- Khôi phục cấu hình từ Git mirror và dựng một instance control plane thử nghiệm.
- Khôi phục IaC state rồi đối chiếu với resource inventory trong sandbox.
- Khôi phục secret manager backup và xác minh key/lease metadata bằng test secret.
- Mô phỏng mất queue và khôi phục từ checkpoint/inbox/outbox.
- Kiểm tra policy và quyền sau khi đồng bộ lại IdP.
- Chạy synthetic journeys như login, catalog read, create sandbox service và deploy thử.
- Đo thời gian thực tế và so sánh với RPO/RTO.

Kiểm thử phải có owner, lịch, phạm vi, bằng chứng kết quả và action item khi thất bại. Nếu chỉ kiểm tra một phần, báo rõ phần nào chưa được diễn tập.

## 28. Diễn tập các kịch bản sự cố khác nhau

Một kịch bản duy nhất không bao phủ mọi kiểu lỗi. Nên diễn tập theo rủi ro:

| Kịch bản | Mục tiêu kiểm thử |
|---|---|
| Xóa nhầm catalog database | Point-in-time restore và đối chiếu resource/owner |
| Cloud region mất kết nối | Khôi phục control plane ở vùng khác và kiểm tra dependency |
| Git provider không sẵn sàng | Dùng mirror để khôi phục template, policy và workflow |
| Identity provider gián đoạn | Vận hành recovery access có kiểm soát và không fail open |
| Secret manager/KMS lỗi | Khôi phục key hierarchy và credential an toàn |
| Workflow database/queue không đồng bộ | Tránh lặp side effect và reconcile external operation |
| IaC state bị hỏng | Khôi phục version, đối chiếu inventory và tạo plan an toàn |
| Ransomware hoặc admin credential compromise | Clean-room recovery, immutable backup và credential rotation |
| Certificate authority mất key | Đánh giá khả năng khôi phục PKI hoặc dựng CA mới |

Tabletop exercise kiểm tra quyết định, vai trò và runbook; technical recovery drill kiểm tra khả năng thực thi thực tế. Cần cả hai vì runbook đúng trên giấy vẫn có thể thất bại do quyền, dependency hoặc công cụ không còn hoạt động.

## 29. Đo lường chất lượng backup và recovery

Các chỉ số cần phản ánh khả năng phục hồi, không chỉ số lượng backup job.

- Tỷ lệ backup hoàn tất và có checksum/integrity hợp lệ.
- Tuổi của recovery point gần nhất theo từng data class.
- RPO thực tế đạt được so với mục tiêu.
- RTO thực tế trong lần diễn tập hoặc sự cố gần nhất.
- Tỷ lệ restore test thành công theo loại dữ liệu.
- Số lượng dependency được khôi phục đúng thứ tự.
- Số operation cần manual reconciliation sau restore.
- Số workflow có nguy cơ chạy lặp được phát hiện và xử lý.
- Tỷ lệ policy/permission được xác minh trước khi mở production.
- Số bản backup immutable và số lần kiểm tra khả năng truy cập độc lập.
- Thời gian từ phát hiện sự cố đến khi user journey quan trọng hoạt động lại.

Một dashboard có thể hiển thị trạng thái từng data class, backup age, restore test date, RPO/RTO target và kết quả gần nhất. Không nên gộp tất cả thành một đèn xanh nếu secret recovery hoặc workflow state chưa được kiểm thử.

## 30. Ví dụ: khôi phục IDP sau khi database và queue bị mất

Giả sử một sự cố storage làm mất database metadata và queue của IDP. Git provider và organizational IdP vẫn hoạt động; cloud resources do các workload quản lý vẫn tồn tại. Backup database gần nhất được tạo lúc 09:00, queue checkpoint lúc 09:02 và sự cố xảy ra lúc 09:15.

Nhóm recovery dựng môi trường control plane sạch, xác minh backup integrity và encryption key, sau đó khôi phục database về recovery point nhất quán. Queue được phục hồi từ checkpoint tương thích. Trước khi bật worker, nhóm giữ consumer ở trạng thái pause và truy vấn cloud API để đối chiếu các provisioning request còn `Running` tại thời điểm backup.

Một request tạo database có external operation ID cho thấy cloud resource đã được tạo lúc 09:08, dù IDP chưa ghi `Succeeded`. Nhóm cập nhật operation thành partially completed/verified thay vì chạy lại provisioning. Các request khác được đối chiếu theo idempotency key và resource tags. Catalog metadata được reconcile với cloud inventory; user/group được đồng bộ lại từ organizational IdP; policy được khôi phục từ Git revision đã review và kiểm tra diff.

Sau khi audit, secret access, workflow state và resource references được xác minh, nhóm mở read-only portal rồi chạy synthetic journey tạo service trong sandbox. Cuối cùng, các thao tác production được mở lại theo từng nhóm. RPO thực tế được tính từ dữ liệu mất sau recovery point; RTO được tính đến khi journey quan trọng hoàn tất, không chỉ đến lúc database online.

## 31. Mẫu rà soát backup và recovery cho IDP

Trước khi công bố kế hoạch DR, nhóm nền tảng có thể rà soát:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Asset inventory | Cấu hình, metadata, permission, secret, workflow và state nào cần bảo vệ? |
| Source of truth | Dữ liệu nào restore, dữ liệu nào import hoặc reconcile từ nguồn khác? |
| RPO/RTO | Mục tiêu riêng cho từng data class và user journey là gì? |
| Consistency | Backup nhiều hệ thống được phối hợp hoặc đối chiếu ra sao? |
| Configuration | Git, template, policy và workflow được mirror/version hóa thế nào? |
| Database | Có full/incremental/log backup và point-in-time restore không? |
| Authorization | Làm sao tránh phục hồi role/group mapping đã bị thu hồi? |
| Secrets/keys | Backup mã hóa bằng key nào; recovery key được bảo vệ và kiểm thử ra sao? |
| Execution state | Queue, inbox/outbox, lease và idempotency được khôi phục thế nào? |
| IaC state | State có version/locking và được đối chiếu với resource inventory không? |
| Immutability | Backup có tách tài khoản, off-site copy và chống xóa/sửa không? |
| Restore order | Dependency graph và thứ tự khôi phục được ghi ở đâu? |
| Clean room | Có thể dựng môi trường sạch nếu production bị xâm nhập không? |
| Validation | Integrity, policy, resource references và user journeys được kiểm tra ra sao? |
| Replay/reconcile | Thay đổi sau recovery point được phân loại trước khi replay thế nào? |
| DR runbook | Có owner, quyền truy cập độc lập, expected result và phương án failback không? |
| Exercises | Restore drill, tabletop và technical recovery test được thực hiện khi nào? |
| Metrics | Backup age, restore success, RPO/RTO và journey recovery được đo ra sao? |

Sao lưu và phục hồi cấu hình, metadata, quyền và trạng thái thực thi là một năng lực cốt lõi của độ tin cậy nền tảng. Khi từng loại dữ liệu có nguồn có thẩm quyền, RPO/RTO, bản sao được bảo vệ và quy trình restore/reconcile rõ ràng, IDP có thể phục hồi trạng thái nhất quán mà không cấp lại quyền đã bị thu hồi hoặc chạy lặp các thao tác tạo tài nguyên. Khả năng phục hồi chỉ được chứng minh khi các hành trình quan trọng của developer và operator hoạt động trở lại trong mục tiêu đã cam kết.
