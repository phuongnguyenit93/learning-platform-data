# Kiểm soát bước thay đổi dữ liệu, quyền và cấu hình bảo mật

Trong module **DEVSECOPS_PIPELINE_SECURITY**, một deployment đặc quyền có thể làm nhiều hơn việc thay phiên bản ứng dụng. Nó có thể thay đổi dữ liệu production, cấp hoặc thu hồi quyền, sửa network policy, thay cấu hình mã hóa, đổi admission rule, cập nhật secret binding hoặc điều chỉnh logging. Những thay đổi này có phạm vi ảnh hưởng rộng và đôi khi không thể hoàn tác bằng cách triển khai lại phiên bản ứng dụng trước đó.

Vì vậy, pipeline phải nhận diện các bước có khả năng thay đổi trạng thái nhạy cảm và áp dụng kiểm soát phù hợp trước, trong và sau khi thực thi. Mỗi thay đổi cần có mục tiêu, phạm vi, trạng thái mong đợi, quyền được cấp, điều kiện dừng và phương án phục hồi. Job chỉ được cấp quyền cần thiết cho đúng tài nguyên và đúng thời điểm; approval phải gắn với change plan cụ thể; kết quả thực tế phải được đối chiếu với kế hoạch và lưu audit.

Bài học tập trung vào ba nhóm thay đổi thường có rủi ro cao: dữ liệu, quyền truy cập và cấu hình bảo mật. Chúng có thể xuất hiện trong migration, IaC, Kubernetes manifest, IAM policy, database grant, secret manager, network rule hoặc security policy. Cần đánh giá tác động kết hợp vì một thay đổi cấu hình nhỏ có thể mở rộng quyền truy cập dữ liệu, còn một migration dữ liệu có thể làm thay đổi cách áp dụng authorization.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Nhận diện bước pipeline có thể thay đổi dữ liệu, quyền hoặc cấu hình bảo mật.
- Phân loại mức độ rủi ro và xác định approval, separation of duties phù hợp.
- Xây dựng change plan có phạm vi, trạng thái trước/sau và điều kiện dừng rõ ràng.
- Kiểm tra migration dữ liệu về tương thích, backup, transaction, idempotency và phục hồi.
- Đánh giá thay đổi IAM/permission theo least privilege và phát hiện quyền mở rộng ngoài dự kiến.
- Kiểm soát thay đổi security configuration bằng policy-as-code, review và drift detection.
- Thực hiện preflight, staged rollout, monitoring và post-change verification.
- Chọn rollback, roll-forward hoặc restore theo tính chất thay đổi.
- Bảo vệ credential đặc quyền và lưu audit đầy đủ cho từng hành động.

## 1. Nhận diện các bước thay đổi nhạy cảm

Không phải mọi deployment đều có cùng mức rủi ro. Pipeline cần phân biệt bước chỉ đọc/kiểm tra với bước thay đổi trạng thái hoặc quyền.

| Nhóm | Ví dụ | Tác động có thể xảy ra |
|---|---|---|
| Thay đổi dữ liệu | Database migration, backfill, data transformation, retention purge, reindex | Mất dữ liệu, sai quan hệ, thay đổi semantics hoặc ảnh hưởng tính sẵn sàng. |
| Thay đổi quyền | IAM role/policy, database grant, Kubernetes RBAC, service account binding, repository permission | Mở rộng quyền, tạo đường truy cập mới hoặc làm mất quyền vận hành cần thiết. |
| Thay đổi security configuration | Network policy, firewall, TLS, encryption, admission control, WAF, audit logging | Mở bề mặt tấn công, giảm khả năng phát hiện hoặc làm gián đoạn dịch vụ. |
| Thay đổi secret binding | Secret version, workload identity, certificate mapping, key rotation | Dịch vụ có thể nhận credential sai, mất khả năng truy cập hoặc lộ quyền. |
| Thay đổi trust boundary | OIDC trust policy, runner group, artifact registry permission, deployment environment rule | Job hoặc identity mới có thể truy cập tài nguyên đặc quyền. |
| Thay đổi guardrail | Security gate, policy exception, deny rule, approval requirement | Thay đổi điều kiện cho phép triển khai và hành vi kiểm soát. |

Một bước có thể thuộc nhiều nhóm. Ví dụ, migration tạo bảng mới rồi cấp quyền đọc cho service account vừa thay đổi dữ liệu vừa thay đổi quyền. Thay network policy có thể làm một service mới truy cập database. Phân loại theo tác động thực tế, không chỉ theo tên file hoặc tên job.

### Tách bước kiểm tra và bước thực thi

Job phân tích plan, render manifest hoặc tạo migration preview thường không cần quyền ghi production. Job thực thi mới cần credential có quyền thay đổi. Tách chúng giúp reviewer kiểm tra kế hoạch trước khi quyền đặc quyền được cấp.

Không cho job build/test hoặc PR validation mang sẵn quyền database admin, cloud admin hay cluster-admin chỉ vì pipeline có một bước deploy về sau.

## 2. Đánh giá tác động và phân loại thay đổi

Trước khi phê duyệt, xác định thay đổi ảnh hưởng đến dữ liệu, danh tính, tài nguyên và kiểm soát bảo mật nào.

Một change assessment nên trả lời:

- Tài nguyên nào sẽ được tạo, sửa, xóa hoặc thay quyền?
- Dữ liệu nào bị đọc, ghi, chuyển đổi, xóa hoặc tái phân loại?
- Identity/role nào được thêm, thu hồi hoặc mở rộng?
- Security control nào thay đổi trạng thái, ngưỡng hoặc phạm vi?
- Có tác động tới tenant khác, service khác hoặc môi trường khác không?
- Thay đổi có tương thích với phiên bản ứng dụng đang chạy không?
- Có thao tác không thể đảo ngược hoặc có thể gây downtime không?
- Cần quyền nào, trong bao lâu và từ identity nào?
- Điều kiện nào khiến pipeline phải dừng?
- Phục hồi bằng rollback, roll-forward hay restore?

Phân loại tham khảo:

| Mức | Đặc điểm | Kiểm soát tham khảo |
|---|---|---|
| Thấp | Thay đổi hẹp, tương thích ngược, không mở quyền hoặc giảm security control | Automated checks, owner review và audit. |
| Trung bình | Thay đổi schema/config có ảnh hưởng một service hoặc cần rollout theo đợt | Peer review, test môi trường gần production, approval theo service owner. |
| Cao | Thay đổi dữ liệu lớn, IAM scope, network exposure, encryption, authentication hoặc control plane | Security/owner approval, separation of duties, canary, monitoring và rollback plan đã kiểm thử. |
| Khẩn cấp | Cần xử lý incident hoặc lỗ hổng đang bị khai thác | Break-glass có phê duyệt độc lập, TTL, scope hẹp và hậu kiểm bắt buộc. |

Mức phân loại phải dựa trên tác động và blast radius. Một thay đổi chỉ một dòng IAM policy có thể là mức cao nếu nó cấp quyền quản trị toàn account.

## 3. Change plan và trạng thái mong đợi

Approval chỉ có ý nghĩa khi reviewer biết chính xác điều gì sẽ thay đổi. Mỗi thay đổi đặc quyền cần có plan bất biến hoặc snapshot có thể đối chiếu.

Change plan nên ghi:

- Change ID, service, owner và môi trường.
- Source commit, workflow revision và artifact digest nếu có.
- Danh sách tài nguyên, schema, table, role, policy hoặc rule bị ảnh hưởng.
- Trạng thái hiện tại và trạng thái mong đợi sau thay đổi.
- Diff ngữ nghĩa, không chỉ raw text diff.
- Migration/operation order và dependency.
- Quyền cần cấp, identity sử dụng và TTL.
- Backup/snapshot hoặc recovery point.
- Test, validation và success criteria.
- Monitoring, stop condition và rollback/roll-forward plan.
- Approval, change window và expiry.

Plan phải được tạo từ input đã xác minh và gắn với commit/digest cụ thể. Nếu migration script, IAM policy hoặc manifest thay đổi sau approval, cần đánh giá lại. Không sửa plan đã duyệt để khớp với nội dung mới mà không tạo revision và audit.

## 4. Separation of duties và approval

Người tạo thay đổi không nên tự kiểm soát toàn bộ quá trình từ viết plan đến phê duyệt và thực thi thay đổi có tác động cao. Separation of duties giảm nguy cơ lỗi hoặc hành vi cố ý được thực hiện mà không có kiểm tra độc lập.

Một mô hình trách nhiệm:

| Vai trò | Trách nhiệm |
|---|---|
| Change author | Đề xuất migration, policy hoặc permission change; giải thích mục tiêu và tác động. |
| Service/data owner | Xác nhận phạm vi nghiệp vụ, tương thích và ảnh hưởng dữ liệu. |
| Security reviewer | Đánh giá quyền, trust boundary, security control và blast radius. |
| Platform/database owner | Xác nhận khả năng thực thi, backup, capacity, lock và phục hồi. |
| Approver | Chấp nhận change plan cụ thể trong scope/time window. |
| Deployment identity | Thực thi đúng plan với quyền tạm thời. |
| Auditor/incident reviewer | Kiểm tra evidence và quyết định sau thay đổi. |

Không phải thay đổi nào cũng cần mọi vai trò. Policy nên quy định mức approval theo mức rủi ro. Với IAM admin, encryption key, network exposure hoặc migration không thể đảo ngược, nên yêu cầu reviewer độc lập với author và owner có trách nhiệm.

Approval cần ràng buộc change ID, plan digest, target, permission scope và expiry. Một trạng thái approval chung không đủ để cho phép bất kỳ plan nào trong workflow.

## 5. Preflight trước khi cấp quyền thực thi

Preflight xác minh điều kiện hiện tại trước khi cấp credential đặc quyền.

Kiểm tra tối thiểu:

- Đúng repository, workflow, run, commit và artifact digest.
- Đúng môi trường, account, cluster, database hoặc namespace.
- Change plan chưa hết hạn và vẫn khớp nội dung đã duyệt.
- Approval đủ vai trò và chưa bị revoke.
- Security gate và provenance của artifact đạt policy.
- Backup/recovery point đã hoàn tất nếu cần.
- Database state, schema version hoặc IaC state không làm plan stale.
- Identity/role và permission boundary đúng scope.
- Maintenance window và concurrency lock sẵn sàng.
- Monitoring, alert và người trực đã sẵn sàng với thay đổi mức cao.

Nếu một điều kiện bắt buộc không xác minh được, không cấp credential. Ghi trạng thái unverifiable hoặc blocked cùng lý do; không chuyển lỗi control plane, backup hoặc policy service thành PASS.

## 6. Kiểm soát thay đổi dữ liệu

Thay đổi dữ liệu thường khó phục hồi hơn thay đổi ứng dụng. Một migration có thể đổi schema, chuyển đổi hàng triệu bản ghi, xóa dữ liệu, thay index hoặc thay quyền truy cập dữ liệu.

Trước khi thực thi, xác định:

- Dataset/database/schema/table và tenant bị ảnh hưởng.
- Số bản ghi ước tính và kích thước dữ liệu.
- Quy tắc chuyển đổi và điều kiện dữ liệu hợp lệ.
- Tính tương thích với phiên bản ứng dụng cũ/mới.
- Lock, transaction, replication lag và tác động hiệu năng.
- Backup, snapshot hoặc point-in-time recovery.
- Khả năng chạy lại an toàn và idempotency.
- Cách xác minh dữ liệu sau migration.
- Cách xử lý partial completion và dữ liệu sai.

Không dùng production data trong môi trường thử nghiệm nếu không có căn cứ và biện pháp bảo vệ dữ liệu phù hợp. Test migration với dữ liệu tổng hợp hoặc bản sao đã được xử lý theo chính sách.

## 7. Thiết kế database migration an toàn

Migration nên được thiết kế theo hướng tương thích và có thể triển khai theo nhiều bước, nhất là khi ứng dụng có nhiều replica hoặc không thể dừng toàn bộ dịch vụ.

Một cách tiếp cận phổ biến là expand-migrate-contract:

1. **Expand:** thêm schema mới theo cách phiên bản ứng dụng hiện tại vẫn hoạt động; tránh xóa/đổi tên ngay.
2. **Deploy compatible code:** triển khai code có thể đọc/ghi theo schema cũ và mới nếu cần.
3. **Migrate/backfill:** chuyển dữ liệu theo batch có giới hạn, checkpoint và khả năng resume.
4. **Verify:** kiểm tra count, checksum, constraint và nghiệp vụ.
5. **Switch:** chuyển ứng dụng sang schema/field mới sau khi xác minh.
6. **Contract:** chỉ xóa field/index cũ sau khi mọi consumer đã chuyển và approval riêng đã đạt.

Không phải migration nào cũng dùng được mô hình này, nhưng nó giúp giảm phụ thuộc vào một thao tác phá hủy duy nhất.

### Transaction, lock và batch

- Dùng transaction khi database hỗ trợ và kích thước thay đổi phù hợp.
- Đánh giá thời gian lock và ảnh hưởng tới traffic.
- Với dữ liệu lớn, chia batch, checkpoint và giới hạn tốc độ.
- Thiết kế thao tác có thể resume mà không nhân đôi dữ liệu.
- Kiểm tra deadlock, replication lag và disk capacity.
- Dừng batch khi error rate hoặc invariant vi phạm ngưỡng.
- Ghi số lượng bản ghi trước/sau và trạng thái từng batch.

Không giả định mọi DDL đều transactional trên mọi database engine. Xác minh semantics của hệ quản trị đang dùng và thử trên phiên bản/cấu hình tương ứng.

## 8. Backup, restore và kiểm tra khả năng phục hồi

Backup chỉ hữu ích nếu có thể khôi phục trong thời gian và phạm vi cần thiết. Trước migration có rủi ro cao:

- Xác định recovery point và phạm vi dữ liệu.
- Kiểm tra backup hoàn tất, mã hóa và có quyền truy cập phù hợp.
- Xác nhận retention không bị lifecycle xóa trong change window.
- Thử restore trên môi trường độc lập theo lịch.
- Đo thời gian phục hồi và tính nhất quán.
- Xác định ai có quyền khởi động restore.
- Lưu reference/ID của backup, không ghi secret truy cập.
- Kiểm tra replication và downstream consumer trước khi phục hồi.

Với thao tác xóa hoặc chuyển đổi không thể đảo ngược, approval cần xem cả kế hoạch restore và thời gian phục hồi dự kiến. Không coi lệnh rollback ứng dụng là phương án phục hồi dữ liệu.

## 9. Idempotency và xử lý migration một phần

Job có thể timeout sau khi database đã áp dụng một phần thay đổi. Nếu retry mù, migration có thể tạo dữ liệu trùng hoặc phá hỏng trạng thái.

Thiết kế:

- Mỗi migration có ID/version bất biến.
- Ghi trạng thái bắt đầu, checkpoint, hoàn tất và lỗi trong migration ledger.
- Kiểm tra precondition trước khi thực thi.
- Dùng transaction hoặc checkpoint theo batch.
- Chỉ đánh dấu complete sau khi postcondition đạt.
- Khi retry, đọc ledger và trạng thái dữ liệu trước khi tiếp tục.
- Dừng nếu trạng thái thực tế không khớp bất kỳ trạng thái dự kiến nào.
- Có quy trình manual recovery được ghi nhận khi dữ liệu ở trạng thái không xác định.

Không dùng câu lệnh kiểm tra sự tồn tại của object như bảo đảm idempotency duy nhất. Cần xác minh object hiện có có đúng schema/definition và dữ liệu tương ứng hay không.

## 10. Kiểm soát thay đổi quyền và IAM

IAM change có thể tạo thêm principal, mở rộng role, đổi trust relationship hoặc cấp quyền trên nhiều tài nguyên. Cần xem permission diff theo ngữ nghĩa và xác định ai có thể sử dụng quyền mới.

Kiểm tra:

- Principal được thêm/sửa/xóa.
- Action/resource scope mới.
- Wildcard action/resource và điều kiện bị loại bỏ.
- Trust policy, issuer, audience và subject condition.
- Permission boundary, organization policy và deny guardrail.
- Quyền assume role hoặc impersonate identity.
- Service account/token audience và namespace.
- Quyền đọc secret, ký artifact, publish hoặc deploy.
- Thời hạn, session duration và điều kiện MFA/approval.

Ưu tiên quyền cụ thể theo resource và action. Cần đánh giá kỹ wildcard, quyền quản trị, quyền sửa policy, quyền tạo identity mới và quyền tắt audit/logging.

### Permission diff phải tính quyền hiệu lực

Raw policy diff có thể không phản ánh quyền hiệu lực do policy inheritance, group membership, permission boundary, explicit deny, organization policy hoặc trust relationship. Trước khi apply, dùng policy simulator/analysis phù hợp và kiểm tra các nguồn policy liên quan.

Không kết luận quyền đã giảm chỉ vì một statement bị xóa; một group hoặc role khác có thể vẫn cấp quyền tương đương. Lưu effective permission analysis cùng change evidence.

## 11. Thay đổi database grant và Kubernetes RBAC

Database grant và Kubernetes RBAC thường bị xem nhẹ vì thay đổi có vẻ cục bộ, nhưng có thể mở rộng quyền truy cập dữ liệu hoặc cluster.

Database permission:

- Xác định database/schema/table và principal cụ thể.
- Phân biệt read, write, execute, create, alter, drop và admin.
- Tránh cấp quyền owner/superuser cho ứng dụng.
- Tách migration identity khỏi runtime application identity.
- Đánh giá default privileges và quyền được kế thừa.
- Thu hồi grant cũ sau khi xác minh consumer đã chuyển.

Kubernetes RBAC:

- Xác định namespace/cluster scope.
- Tránh quyền cluster-admin nếu chỉ cần resource/verb cụ thể.
- Kiểm tra quyền tạo pod có thể mount secret hoặc hostPath.
- Đánh giá quyền tạo/sửa RoleBinding và ServiceAccount.
- Kiểm tra impersonate, exec, port-forward và secret read.
- Rà soát service account token audience và automount.

Một role chỉ có quyền tạo pod vẫn có thể dẫn tới quyền cao nếu pod được phép mount host path hoặc dùng service account mạnh. Đánh giá đường dẫn leo thang quyền, không chỉ danh sách verb trực tiếp.

## 12. Kiểm soát thay đổi security configuration

Security configuration bao gồm các control có thể cho phép, chặn, mã hóa, ghi nhận hoặc giám sát hoạt động.

Ví dụ:

- Network security group, firewall, ingress/egress và network policy.
- TLS version, cipher, certificate binding và trust store.
- Encryption at rest, key policy và key rotation.
- WAF, API gateway, rate limit và authentication policy.
- Kubernetes admission policy, Pod Security và security context.
- Audit logging, retention, alert routing và telemetry pipeline.
- Secret manager policy, KMS permissions và workload identity trust.
- Branch protection, required checks và deployment environment rules.

Với mỗi thay đổi, ghi control đang bảo vệ tài sản nào, threat nào được giảm, control nào bị thay thế và cách kiểm chứng sau áp dụng. Nếu thay đổi làm giảm một control, cần xác định compensating control, thời hạn và approval riêng.

### Không tắt control để làm pipeline chạy qua

Không bỏ TLS verification, tắt audit, nới firewall, bỏ admission rule hoặc hạ security gate chỉ để xử lý lỗi deploy mà không có change review. Nếu một control cản trở thao tác hợp lệ, tìm nguyên nhân và điều chỉnh scope có kiểm soát. Ngoại lệ khẩn cấp phải có expiry, owner và hậu kiểm.

## 13. Policy-as-code và quản lý cấu hình

Security configuration nên được quản lý như code để có diff, review, test và lịch sử. Tuy nhiên, việc nằm trong repository không tự làm thay đổi trở nên an toàn.

Quy trình:

- Lưu policy/config trong repository được bảo vệ.
- Dùng CODEOWNERS/reviewer cho security-sensitive paths.
- Pin module/provider/action và dependency.
- Validate schema, syntax và policy semantics.
- Chạy unit/negative test cho allow/deny cases.
- Render cấu hình cuối cùng theo đúng environment.
- Tạo diff ngữ nghĩa và đánh giá blast radius.
- Gắn commit/digest và approval vào deployment request.
- Apply bằng identity riêng và xác minh trạng thái thực tế.

Không để PR có thể sửa policy production và dùng cùng workflow để tự approve thay đổi đó. Thay đổi branch protection, required checks hoặc deployment approval rule cần được kiểm soát bằng quyền quản trị tách biệt.

## 14. Thay đổi network, TLS và encryption

Các thay đổi network/TLS/encryption có thể gây ảnh hưởng rộng hoặc tạo cửa sổ mất bảo vệ.

Network:

- Xác định source/destination, port, protocol và direction.
- Tránh mở dải địa chỉ hoặc egress rộng nếu không có lý do.
- Kiểm tra rule precedence, route và network policy inheritance.
- Xác minh service cần kết nối vẫn hoạt động.
- Theo dõi flow log và reject counter sau thay đổi.

TLS/certificate:

- Kiểm tra certificate chain, SAN, expiry và trust anchor.
- Xác minh client/server tương thích phiên bản TLS.
- Triển khai certificate mới trước khi thu hồi cũ nếu cần overlap.
- Không tắt verification để né lỗi handshake.
- Kiểm tra cả ingress, service-to-service và outbound clients.

Encryption/key:

- Xác định dữ liệu và resource sử dụng key.
- Kiểm tra key policy, principal và operation được phép.
- Xác nhận backup/recovery và key availability.
- Thử rotation trên môi trường phù hợp.
- Không xóa/disable key cũ trước khi xác minh mọi consumer đã chuyển.
- Audit encrypt/decrypt usage và lỗi sau thay đổi.

## 15. Thay đổi secret policy và trust relationship

Secret manager và workload identity thường là điểm trung tâm của pipeline. Một thay đổi policy có thể cho phép workflow mới đọc production secret hoặc đổi audience/subject condition.

Kiểm tra:

- Repository/workflow/ref nào được phép yêu cầu secret.
- Secret path và environment mapping.
- Identity issuer, audience, subject và claim condition.
- Quyền read/list/write/delete/rotate.
- Lease TTL và renewal policy.
- KMS key policy và secret encryption context.
- Audit event và alert khi secret được truy cập.
- Thu hồi trust khi workflow/repository không còn được phép.

Không cấp quyền đọc toàn bộ secret namespace cho một deployment job nếu chỉ cần một secret reference. Không đưa secret value vào plan hoặc log; dùng reference/version và xác minh access audit.

## 16. Thứ tự thực hiện và dependency giữa thay đổi

Thay đổi dữ liệu, quyền và cấu hình có thể phụ thuộc lẫn nhau. Thứ tự sai có thể gây outage hoặc tạo cửa sổ quyền quá rộng.

Ví dụ:

- Tạo database schema mới trước khi deploy code sử dụng schema đó.
- Cấp quyền migration tạm thời trước khi chạy migration và thu hồi sau.
- Cấu hình network path trước khi chuyển traffic, nhưng giữ phạm vi hẹp.
- Tạo secret/certificate mới, triển khai consumer, xác minh rồi thu hồi credential cũ.
- Cập nhật admission policy sau khi workload đã đáp ứng policy mới, nếu quy trình cần chuyển đổi.

Change plan nên mô tả dependency graph và điểm kiểm tra giữa các bước. Không gom mọi thao tác vào một job dài có quyền rộng. Tách job theo chức năng, mỗi job dùng identity phù hợp và truyền trạng thái/bằng chứng qua contract.

## 17. Cấp quyền đặc quyền chỉ trong bước cần thiết

Pipeline nên dùng identity riêng cho migration, IAM update và security config update. Mỗi identity có role/policy riêng, thay vì một deploy token có quyền quản trị toàn bộ hệ thống.

Ví dụ phân tách:

| Job | Quyền |
|---|---|
| Plan/render | Đọc state/config; không apply hoặc sửa production. |
| Data migration | Quyền migration trên database/schema được chỉ định; không quản trị IAM/cloud. |
| IAM change | Quyền sửa policy/role cụ thể theo change plan; không đọc application secret nếu không cần. |
| Security config | Quyền cập nhật rule/resource được chỉ định; không tắt audit hoặc sửa trust ngoài scope. |
| Verification | Read-only kiểm tra trạng thái sau thay đổi. |
| Cleanup/revoke | Thu hồi lease/quyền tạm thời và ghi receipt. |

Credential chỉ được cấp sau approval và preflight. Job không được tự nâng quyền bằng cách sửa role request hoặc đổi target parameter. Broker/control plane phải kiểm tra scope từ approval record.

## 18. Staged rollout và canary cho thay đổi nhạy cảm

Thay đổi có blast radius lớn nên được triển khai theo đợt khi hệ thống hỗ trợ.

Một rollout tham khảo:

1. Lab: kiểm tra trên môi trường thử nghiệm.
2. Pre-production: dùng dữ liệu/cấu hình đại diện và chạy negative tests.
3. Canary: áp dụng cho một tenant, shard, node pool hoặc nhóm tài nguyên nhỏ.
4. Observe: theo dõi error, latency, access denied, policy violation và audit.
5. Expand: mở rộng theo batch khi tiêu chí đạt.
6. Verify: đối chiếu trạng thái thực tế với plan.
7. Close: thu hồi quyền tạm, ghi change result và cập nhật inventory.

Với migration dữ liệu, canary có thể là một tập tenant hoặc partition. Với IAM, có thể áp dụng cho một service account trước. Với network/security policy, có thể dùng dry-run/audit mode nếu sản phẩm hỗ trợ trước khi enforce.

Không triển khai hàng loạt nếu canary chưa đạt tiêu chí. Định nghĩa stop condition trước khi bắt đầu, không quyết định tùy tiện khi đã có lỗi.

## 19. Monitoring và điều kiện dừng

Trong và sau thay đổi, theo dõi cả sức khỏe dịch vụ và trạng thái bảo mật.

Chỉ số gợi ý:

- Database latency, lock, replication lag, error rate và row count.
- Authorization denied/allowed bất thường và access pattern.
- IAM policy simulation hoặc effective permission diff.
- Network flow, rejected connection và exposure mới.
- TLS handshake/certificate error.
- Encryption/KMS failure và key usage.
- Admission deny, pod restart và workload security posture.
- Audit log ingestion delay hoặc logging gap.
- Secret access anomaly và lease chưa thu hồi.

Stop condition cần cụ thể, ví dụ error rate vượt ngưỡng, replication lag tăng quá mức, số principal được cấp quyền ngoài dự kiến, network exposure mở rộng hoặc audit logging bị gián đoạn. Khi đạt điều kiện dừng, ngừng batch tiếp theo, thu hồi quyền tạm nếu an toàn và chuyển sang quy trình đánh giá.

Không tự động rollback mọi thay đổi khi có alert. Xác định trạng thái đã áp dụng và tác động trước khi chọn rollback, roll-forward hoặc restore.

## 20. Rollback, roll-forward và phục hồi dữ liệu

Không phải mọi thay đổi đều có rollback tương đương.

| Loại thay đổi | Cách phục hồi thường dùng | Lưu ý |
|---|---|---|
| Application/config version | Rollback về revision trước | Kiểm tra schema và config vẫn tương thích. |
| IAM permission | Revoke grant hoặc khôi phục policy revision | Kiểm tra session/token đã phát hành và quyền được kế thừa. |
| Network rule | Khôi phục rule set trước | Xác minh không mở lại đường truy cập đã bị cố ý chặn. |
| TLS/certificate | Chuyển binding về certificate hợp lệ trước | Theo dõi expiry và trust chain; tránh tái sử dụng key bị lộ. |
| Encryption/key policy | Khôi phục policy hoặc key routing theo kế hoạch | Không disable/xóa key khi còn dữ liệu phụ thuộc. |
| Database schema | Forward-fix hoặc migration tương thích ngược | DDL/data transform có thể không đảo ngược an toàn. |
| Data deletion/corruption | Restore/PITR hoặc phục hồi từ backup | Có thể mất dữ liệu phát sinh sau recovery point. |

Rollback phải được thiết kế trước và kiểm thử trong môi trường phù hợp. Với migration không thể đảo ngược, ưu tiên roll-forward/fix-forward hoặc restore theo recovery plan. Ghi rõ RPO/RTO và dữ liệu có thể mất nếu restore.

### Quyền rollback cũng là quyền đặc biệt

Không cấp quyền admin rộng cho job rollback mặc định. Rollback có thể xóa dữ liệu, khôi phục quyền cũ hoặc mở lại cấu hình không an toàn. Cần approval/identity riêng và kiểm tra trạng thái trước khi thực hiện.

## 21. Post-change verification

Sau khi job báo success, cần xác minh trạng thái thực tế tại target. Không chỉ tin output của script đã thực hiện thay đổi.

Kiểm tra:

- Schema/data version và invariant sau migration.
- Row count, checksum, constraint và sample validation phù hợp.
- Effective permission và principal membership.
- Security policy/config version và rule thực tế.
- Network path/exposure và TLS/encryption state.
- Secret reference/version và lease/revoke status.
- Audit log tiếp tục được ingest.
- Runtime service health và business transaction.
- Drift giữa desired state và actual state.

Verification job nên dùng read-only identity riêng. Nếu actual state khác plan, ghi drift và chặn đóng change cho tới khi được giải thích. Không cho deployment job tự xác nhận chính nó bằng cùng dữ liệu cục bộ mà nó vừa ghi.

## 22. Ví dụ migration có preflight và postcondition

Ví dụ pseudocode minh họa cách tách plan, execution và verification. Lệnh thực tế phụ thuộc database engine và công cụ migration.

1. Nạp change ID và migration plan bất biến.
2. Xác minh plan digest, target database và approval.
3. Xác minh backup/recovery point và schema preconditions.
4. Yêu cầu broker cấp database migration lease theo target, schema và TTL đã duyệt.
5. Thực thi migration theo batch/transaction đã xác định.
6. Kiểm tra schema postconditions và data invariants.
7. Thu hồi lease và xác minh trạng thái thu hồi.
8. Ghi change result cùng plan digest và evidence.

Đây là trình tự minh họa. Broker phải lấy approval và permission scope từ nguồn có thẩm quyền; không nhận quyền tùy ý do migration script chỉ định. Nếu execution timeout, kiểm tra migration ledger và database state trước khi retry. Không đánh dấu complete chỉ vì process trả exit code 0 nếu postcondition chưa đạt.

## 23. Ví dụ thay đổi IAM có policy diff

Với IAM, pipeline nên tạo bản diff dễ review và mô phỏng quyền hiệu lực trước khi apply.

Quy trình tham khảo:

1. Render policy từ source đã review.
2. Validate schema và principal/resource references.
3. Tính diff giữa policy hiện tại và policy mong đợi.
4. Phát hiện wildcard, quyền admin, trust expansion và quyền sửa audit.
5. Chạy policy simulator/analysis theo identity và resource liên quan.
6. Yêu cầu security/owner approval theo risk tier.
7. Cấp credential JIT có quyền cập nhật đúng policy/resource.
8. Apply đúng policy digest đã duyệt.
9. Đọc lại effective permissions và trust relationship.
10. Thu hồi credential và lưu audit.

Không dùng raw text diff làm bằng chứng duy nhất. Policy inheritance, group membership, permission boundary và explicit deny có thể khiến effective permission khác nội dung một file policy.

## 24. Ví dụ thay đổi security configuration

Một thay đổi network policy hoặc admission policy cần có expected state và test cases.

Các bước:

- Xác định resource/namespace/service bị ảnh hưởng.
- Mô tả traffic hoặc hành vi được cho phép/chặn.
- Render cấu hình cuối cùng và kiểm tra policy.
- Chạy test positive/negative trên môi trường thử nghiệm.
- Đánh giá các rule hiện hữu có bị shadow hoặc override không.
- Phê duyệt change plan và target.
- Cấp quyền cập nhật đúng resource.
- Áp dụng theo canary hoặc batch.
- Kiểm tra effective policy, traffic/log và service health.
- Thu hồi credential và đóng change record.

Với security control đang bảo vệ hệ thống, thay đổi làm giảm enforcement cần có compensating control và expiry. Nếu mục tiêu là tắt control để khắc phục sự cố, phải ghi rõ rủi ro, phạm vi, người chịu trách nhiệm và thời điểm bật lại.

## 25. Xử lý khi pipeline hoặc hệ thống đích gặp sự cố

Nếu job thất bại giữa một thay đổi đặc quyền:

1. Dừng các bước tiếp theo và không cấp thêm quyền.
2. Ghi step, command, request ID, lease ID và trạng thái cuối quan sát được.
3. Query target bằng read-only identity để xác định thay đổi đã áp dụng đến đâu.
4. Đối chiếu audit event và change plan.
5. Xác định thao tác có thể retry an toàn hay đã ở trạng thái partial.
6. Chọn resume, roll-forward, rollback hoặc restore theo recovery plan.
7. Thu hồi credential tạm và xác minh session còn hoạt động.
8. Bảo toàn log, plan, backup reference và evidence.
9. Thông báo owner/incident responder nếu có data loss, privilege expansion hoặc security control outage.
10. Chỉ đóng change khi postcondition và audit đầy đủ.

Không retry mù quáng một migration, IAM update hoặc network change. API có thể đã thực hiện thao tác dù runner timeout trước khi nhận response. Kiểm tra state và idempotency trước khi gửi lại.

## 26. Break-glass cho thay đổi khẩn cấp

Có thể cần thay đổi quyền hoặc security configuration trong incident. Break-glass phải được thiết kế trước:

- Có incident/change ID và lý do khẩn.
- Người yêu cầu và người phê duyệt độc lập được xác định.
- Credential riêng, TTL ngắn và scope tối thiểu.
- Target/action cụ thể; không cấp quyền quản trị không giới hạn nếu có lựa chọn hẹp hơn.
- Ghi log/audit độc lập và theo dõi trực tiếp.
- Có expiry tự động cho ngoại lệ hoặc rule tạm.
- Thu hồi credential và khôi phục security control ngay khi điều kiện cho phép.
- Hậu kiểm diff, dữ liệu, quyền và hành động đã thực hiện.

Không dùng break-glass để né review thông thường hoặc để triển khai lặp lại một thay đổi chưa được thiết kế. Mọi ngoại lệ phải có owner, expiry và post-incident review.

## 27. Audit evidence cho thay đổi dữ liệu, quyền và cấu hình

Audit cần cho phép tái dựng ai yêu cầu, ai phê duyệt, identity nào thực thi, nội dung gì thay đổi và trạng thái sau cùng.

Lưu:

- Change ID, plan digest, source commit và workflow/run/attempt.
- Resource inventory và trạng thái trước/sau.
- Database migration ID/version, batch/checkpoint và validation result.
- IAM principal, policy digest, effective permission diff và simulator output.
- Security config resource, policy version và rendered digest.
- Approval ID, approver identity, thời điểm và expiry.
- Deployment identity, role/session/lease ID, scope và TTL.
- API request ID, target response và control-plane event.
- Backup/recovery point reference và restore result nếu có.
- Stop/rollback/roll-forward decision và người phê duyệt.
- Post-change verification và drift result.

Không ghi secret value, token hoặc private key. Audit phải được gửi tới hệ thống độc lập với job thực thi; identity triển khai không được quyền xóa log của chính nó.

## 28. Chỉ số vận hành

Theo dõi cả chất lượng thay đổi và hiệu quả kiểm soát:

- Tỷ lệ thay đổi dữ liệu/quyền/security config có plan và approval gắn digest.
- Số thay đổi đặc quyền bị chặn do plan/target/permission mismatch.
- Tỷ lệ migration có backup/restore test và postcondition.
- Số migration partial, retry và manual recovery.
- Số IAM change tạo wildcard/admin privilege hoặc mở trust condition.
- Số security config change làm giảm enforcement hoặc gây logging gap.
- Tỷ lệ deployment dùng credential JIT và thu hồi đúng hạn.
- Thời gian từ thay đổi tới post-change verification.
- Số drift được phát hiện sau khi apply.
- Số break-glass và tỷ lệ hậu kiểm hoàn tất.
- Số change rollback/roll-forward và nguyên nhân.

Không tối ưu bằng cách giảm số lần rollback hoặc approval. Mục tiêu là phát hiện thay đổi sai trước khi gây ảnh hưởng và bảo đảm phục hồi có kiểm soát khi sự cố xảy ra.

## 29. Checklist kiểm soát bước thay đổi dữ liệu, quyền và cấu hình bảo mật

- [ ] Mọi job có khả năng thay đổi dữ liệu, quyền hoặc security configuration được phân loại rõ.
- [ ] Change plan ghi resource, trạng thái trước/sau, dependency, target và success criteria.
- [ ] Plan/snapshot có digest và approval gắn đúng change ID, target, action và expiry.
- [ ] Author, reviewer, approver và deployment identity được tách theo mức rủi ro.
- [ ] Preflight xác minh source, artifact, plan, target, approval, backup và maintenance window.
- [ ] Data migration có compatibility plan, transaction/batch strategy, idempotency và recovery path.
- [ ] Backup/restore được kiểm tra; migration không thể đảo ngược có phương án roll-forward/restore.
- [ ] IAM diff được phân tích theo effective permissions, trust policy, wildcard và privilege escalation path.
- [ ] Database grant và Kubernetes RBAC có scope hẹp; runtime identity tách khỏi migration identity.
- [ ] Security config có policy-as-code, review, negative tests và rendered output được kiểm tra.
- [ ] Thay đổi network/TLS/encryption không tạo khoảng trống bảo vệ hoặc mất khả năng phục hồi key.
- [ ] Secret/trust policy thay đổi có owner, scope, expiry và audit.
- [ ] Credential đặc quyền chỉ được cấp JIT cho đúng job/resource/action và được thu hồi sau dùng.
- [ ] Rollout theo canary/batch khi phù hợp; stop condition và monitoring được xác định trước.
- [ ] Post-change verification đọc trạng thái thực tế bằng identity read-only độc lập.
- [ ] Failure/timeout kiểm tra trạng thái target trước retry; không chạy lại thao tác không idempotent một cách mù quáng.
- [ ] Rollback/roll-forward/restore có approval và quyền riêng; không mặc định rollback luôn an toàn.
- [ ] Break-glass có approval độc lập, TTL, scope, audit và hậu kiểm.
- [ ] Audit lưu plan, approval, identity, permission, request ID, trạng thái trước/sau và evidence.
- [ ] Có test negative cho quyền mở rộng, migration partial, policy drift, target mismatch và revoke failure.

Nếu một mục chưa đạt, ghi rõ resource, dữ liệu, quyền hoặc control bị ảnh hưởng, owner, mức độ rủi ro và điều kiện cần hoàn tất trước khi thực thi. Ưu tiên thay đổi có thể gây mất dữ liệu, mở quyền quản trị, làm giảm enforcement hoặc tắt audit.

## Kết luận

Thay đổi dữ liệu, quyền và cấu hình bảo mật cần được quản lý như các thao tác đặc quyền có phạm vi và trạng thái mong đợi rõ ràng. Pipeline phải tạo change plan bất biến, đánh giá tác động, yêu cầu approval phù hợp, kiểm tra backup và permission diff, sau đó cấp quyền JIT cho đúng job và tài nguyên. Thực thi theo batch/canary khi phù hợp, theo dõi điều kiện dừng và xác minh trạng thái thực tế bằng identity độc lập. Khi có lỗi, kiểm tra trạng thái trước khi retry và chọn rollback, roll-forward hoặc restore theo tính chất thay đổi. Audit cần liên kết plan, approval, identity, request, trạng thái trước/sau và bằng chứng phục hồi. Những kiểm soát này giúp giảm nguy cơ mất dữ liệu, mở rộng quyền ngoài ý muốn và làm suy yếu các lớp bảo vệ trong quá trình triển khai.
