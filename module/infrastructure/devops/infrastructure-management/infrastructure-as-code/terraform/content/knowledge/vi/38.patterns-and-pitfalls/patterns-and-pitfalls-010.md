# Xây dựng danh sách rà soát trước triển khai và trước hủy hạ tầng

**Chương: Mẫu thiết kế và lỗi thường gặp**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Một thay đổi hạ tầng có thể tạo thêm máy chủ, mở rộng mạng, thay thế database hoặc xóa một hệ thống đã vận hành nhiều năm. Cùng một cấu hình có thể an toàn khi triển khai nhưng nguy hiểm khi hủy, vì hai thao tác có mục tiêu và hậu quả khác nhau.

Checklist trước triển khai giúp xác nhận đúng môi trường, state, quyền, đầu vào, dependency, bảo mật, chi phí và nội dung plan. Checklist trước hủy giúp xác nhận đúng phạm vi tài nguyên, quyền sở hữu dữ liệu, backup, retention, phụ thuộc bên ngoài, thứ tự decommission và khả năng phục hồi. Cả hai phải gắn với plan cụ thể và người phê duyệt phù hợp.

Bài học này xây dựng một quy trình rà soát thực tế cho Terraform: chuẩn bị thay đổi, đọc plan, triển khai có kiểm soát, chuẩn bị destroy, thực hiện hủy theo dependency graph và kiểm tra sau cùng. Checklist không thay thế hiểu biết về hệ thống; nó giúp nhóm ghi nhận các điều kiện cần được xác minh trước khi thực hiện một thao tác có tác động.

## 1. Vì sao cần hai checklist riêng?

Trước triển khai và trước hủy có một số kiểm tra chung như xác minh workspace, backend, state và quyền. Tuy nhiên, câu hỏi cần trả lời khác nhau:

- Trước triển khai: thay đổi mới có đáp ứng yêu cầu, an toàn và tương thích với hệ thống hiện tại không?
- Trước hủy: tài nguyên nào sẽ mất, dữ liệu nào cần giữ, consumer nào sẽ bị ảnh hưởng và có thể phục hồi như thế nào?

Ví dụ, tạo một database mới cần kiểm tra encryption, network, backup policy, capacity và credential. Hủy database cần xác minh owner dữ liệu, retention, final snapshot, consumer đã chuyển đi và approval cho việc xóa. Việc tạo database thành công không phải bằng chứng rằng có thể xóa nó an toàn.

| Khía cạnh | Trước triển khai | Trước hủy |
|---|---|---|
| Mục tiêu | Tạo hoặc thay đổi trạng thái mong muốn | Loại bỏ tài nguyên trong phạm vi đã duyệt |
| Rủi ro chính | Sai cấu hình, outage, privilege, chi phí | Mất dữ liệu, gián đoạn consumer, orphan hoặc xóa nhầm |
| Bằng chứng trọng tâm | Plan, test, policy result, review | Destroy plan, inventory, backup/restore, ownership approval |
| Phụ thuộc | Tài nguyên cần có trước khi tạo | Tài nguyên cần được dọn trước khi xóa |
| Hậu kiểm | Health, connectivity, policy và drift | Không còn tài nguyên ngoài dự kiến, dữ liệu được giữ đúng policy |

## 2. Checklist là cổng kiểm soát có bằng chứng

Một ô được đánh dấu hoàn thành phải có bằng chứng có thể kiểm tra, ví dụ:

- Workspace và backend được xác nhận qua cấu hình/run metadata.
- State backup có timestamp và nơi lưu bảo mật.
- Plan artifact gắn với commit cụ thể.
- Reviewer và approver được ghi trong change record.
- Backup có kết quả restore test hoặc bằng chứng theo quy trình.
- Owner dữ liệu xác nhận retention và decommission.

Không đánh dấu hoàn thành chỉ vì “đã xem qua”. Nếu một mục không áp dụng, ghi rõ lý do và người chấp nhận quyết định đó. Nếu một mục chưa có bằng chứng, giữ trạng thái chưa hoàn thành.

Checklist nên được lưu cùng change request hoặc run record. Không ghi credential, state đầy đủ hoặc secret vào ticket chỉ để chứng minh đã kiểm tra.

## 3. Bước đầu tiên: xác minh đúng repository, root module và môi trường

Trước khi chạy lệnh Terraform, xác nhận:

- Repository và branch đúng với change request.
- Commit đang review là commit dự kiến triển khai.
- Working directory là đúng root module.
- Terraform CLI version phù hợp với yêu cầu của cấu hình.
- Provider và module source/version đã được xác định.
- Workspace và backend trỏ đúng môi trường.
- Variable files và environment variables là bộ dành cho môi trường mục tiêu.
- Không có thay đổi local chưa được commit hoặc không thuộc change request.

Một lỗi thường gặp là chạy đúng lệnh nhưng ở sai thư mục hoặc workspace. Cấu hình production có thể được áp dụng vào staging hoặc ngược lại nếu context không được kiểm tra.

Các lệnh read-only hữu ích:

~~~bash
terraform version
terraform workspace show
terraform workspace list
terraform providers
terraform state list
~~~

Một số lệnh hiển thị state hoặc thông tin provider có thể tiết lộ metadata nhạy cảm. Hạn chế quyền đọc và không đưa output đầy đủ vào log công khai.

## 4. Xác minh backend và state trước triển khai

State xác định các resource address mà Terraform đang quản lý. Trước khi thay đổi, cần xác nhận:

- Backend type và state key đúng.
- Workspace đúng.
- State có thể đọc và backend hoạt động bình thường.
- Locking được hỗ trợ và không có operation khác đang ghi state.
- State lineage/serial hoặc state version không có dấu hiệu bất thường.
- State hiện tại thuộc đúng account, project, subscription hoặc tenant.
- Backup/version history đáp ứng yêu cầu phục hồi.

Nếu state không đọc được, lineage không như mong đợi hoặc workspace có run khác đang apply, dừng triển khai và điều tra. Không đổi backend, xóa lock hoặc chỉnh state để làm cho pipeline tiếp tục khi chưa hiểu nguyên nhân.

State có thể chứa password, token, endpoint, connection string hoặc thuộc tính nhạy cảm. Bảo vệ file state, plan và log như dữ liệu nhạy cảm.

## 5. Xác minh đầu vào và biến môi trường

Rà soát mọi input có ảnh hưởng đến resource:

- Region, zone, account, project và subscription.
- CIDR, subnet, route và security group.
- Instance type, replica count, disk size và capacity.
- Image ID, provider version và module version.
- Feature flags và điều kiện tạo resource.
- Tags như owner, environment, cost center và data classification.
- Secrets và credential được cung cấp qua kênh bảo mật.

Kiểm tra default values. Một giá trị mặc định phù hợp với development có thể không phù hợp với production. Kiểm tra validation và precondition/postcondition nếu cấu hình có sử dụng.

Không commit secret trong tfvars hoặc HCL. Nếu cần lưu biến nhạy cảm trong hệ thống CI/CD hoặc nền tảng Terraform, giới hạn quyền đọc và thời gian tồn tại theo chính sách.

## 6. Xác minh provider, module và dependency versions

Provider và module version ảnh hưởng đến schema, default behavior và cách resource được tạo hoặc thay thế.

Trước triển khai:

- Kiểm tra required_version của Terraform.
- Kiểm tra required_providers và version constraints.
- Xác nhận .terraform.lock.hcl đã được cập nhật có chủ đích.
- Kiểm tra module source và version/ref.
- Xác nhận provider aliases trỏ đúng account/region.
- Xem release notes nếu đang nâng provider hoặc module.
- Xác nhận runner có thể tải provider/module từ registry hoặc mirror.

Không nâng provider version trong cùng một thay đổi lớn nếu chưa hiểu tác động lên resource lifecycle. Khi có thể, tách dependency upgrade và infrastructure change để plan dễ review.

## 7. Kiểm tra quyền và danh tính thực thi

Terraform có thể tạo resource bằng quyền của user, service principal, workload identity hoặc CI role. Trước apply, cần xác nhận:

- Identity thực thi là identity dự kiến.
- Quyền cloud phù hợp với resource và thao tác.
- Quyền không rộng hơn mức cần thiết.
- Quyền đọc/ghi state tách biệt hợp lý với quyền cloud.
- Quyền truy cập Kubernetes API hoặc dịch vụ nội bộ đã được cấp đúng.
- Credential còn hiệu lực trong thời gian run.
- Audit log có thể truy vết actor và run.

Không cấp quyền administrator toàn tài khoản chỉ để tránh lỗi access denied. Nếu thiếu quyền, xác định API action và resource scope cần thiết rồi yêu cầu cấp theo least privilege.

## 8. Kiểm tra network, security và dữ liệu

Trước triển khai, xem xét:

- Resource có public exposure ngoài ý muốn không?
- Ingress/egress có giới hạn source/destination và port không?
- Private endpoint, DNS, routing và firewall có đúng không?
- Encryption at rest và in transit đã bật chưa?
- KMS key và quyền sử dụng key có phù hợp không?
- Secret có bị đưa vào output, state hoặc log không?
- Database có backup, deletion protection và retention phù hợp không?
- Resource có tag phân loại dữ liệu và owner không?

Một plan không có thay đổi bất thường về số lượng resource vẫn có thể tạo rủi ro nếu thuộc tính security group, IAM policy hoặc public endpoint bị thay đổi. Review thuộc tính quan trọng, không chỉ đếm resource.

## 9. Kiểm tra dependency và thứ tự tạo

Terraform xây dựng dependency graph từ tham chiếu thuộc tính và depends_on. Trước apply, xác định:

- Resource nào cần có trước?
- Có dependency ngầm qua DNS, IAM propagation, API readiness hoặc service availability không?
- Có circular dependency không?
- Có external dependency không được mô hình hóa trong cùng state?
- Có provider configuration phụ thuộc resource mới tạo không?
- Có cần chia thành nhiều root configuration hoặc pipeline stage không?

depends_on giúp điều khiển thứ tự giữa các resource trong graph nhưng không tự bảo đảm dịch vụ bên ngoài đã sẵn sàng. Với Kubernetes, database hoặc hệ thống có API readiness riêng, có thể cần stage kiểm tra readiness trước khi triển khai phần phụ thuộc.

## 10. Kiểm tra lifecycle và replacement

Plan có thể cho biết resource sẽ được tạo, cập nhật tại chỗ, thay thế hoặc hủy. Các thay đổi replacement cần được xem xét kỹ.

Rà soát:

- Thuộc tính nào buộc resource replacement?
- Có downtime không?
- Resource cũ và mới có thể tồn tại đồng thời không?
- Tên, IP, DNS hoặc quota có xung đột không?
- create_before_destroy có phù hợp không?
- prevent_destroy có đang bảo vệ resource quan trọng không?
- ignore_changes có che giấu drift ngoài ý muốn không?
- Dữ liệu có được giữ khi compute bị thay thế không?

Không dùng create_before_destroy máy móc. Một số resource không thể tồn tại song song do tên duy nhất, IP, attachment hoặc giới hạn dịch vụ.

## 11. Kiểm tra format, validation và test

Các kiểm tra tĩnh giúp phát hiện lỗi trước khi review plan:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
terraform test
~~~

Lệnh và cách init cần điều chỉnh theo cấu trúc repository, backend và test. Một số test apply cần môi trường sandbox và credential riêng. Không chạy apply test trên production.

Ngoài Terraform native checks, pipeline có thể chạy TFLint, Checkov, Trivy, OPA/Conftest hoặc policy engine nội bộ. Cần biết rõ công cụ nào đang kiểm tra HCL, provider schema, security policy hay hành vi thực tế.

fmt và validate thành công không chứng minh plan an toàn. Đây là bằng chứng về cấu trúc và tính hợp lệ của cấu hình, không thay thế plan review.

## 12. Kiểm tra drift trước triển khai

Drift xảy ra khi trạng thái thực tế của resource khác với cấu hình hoặc state do thay đổi ngoài Terraform, thay đổi mặc định của dịch vụ hoặc thao tác vận hành.

Trước apply:

- Xác định có thay đổi thủ công nào kể từ lần apply trước không.
- Review refresh result và plan diff.
- Phân biệt drift với thay đổi có chủ đích trong commit.
- Xác minh resource bị mất hoặc không truy cập được.
- Không tự động áp dụng plan chỉ vì pipeline tạo được plan.

Plan bình thường thường refresh thông tin resource trước khi tính toán thay đổi. Nếu cần chỉ cập nhật state theo remote object mà không thay đổi infrastructure, có thể đánh giá workflow refresh-only phù hợp. Không dùng refresh-only để che drift cần được xử lý trong HCL.

## 13. Tạo và review saved plan

Với thay đổi cần phê duyệt, nên tạo saved plan và review đúng artifact sẽ được apply:

~~~bash
terraform plan -out=change.tfplan
terraform show -no-color change.tfplan
~~~

Reviewer cần kiểm tra:

- Resource create/update/replace/destroy.
- Thuộc tính security, network và identity.
- Thay đổi dữ liệu, storage, database và retention.
- Giá trị unknown sẽ được xác định khi apply.
- Output có thể làm lộ thông tin nhạy cảm.
- Chi phí, quota và capacity.
- Resource ngoài phạm vi change request.

Saved plan có thể chứa dữ liệu nhạy cảm. Giới hạn quyền truy cập, nơi lưu và thời gian lưu artifact. Không đính kèm plan hoặc plan JSON vào ticket công khai.

## 14. Review chi phí và capacity

Trước triển khai, kiểm tra:

- Số lượng instance, node, disk và database.
- Instance type/tier và storage class.
- Region có chênh lệch giá không?
- Snapshot, log, NAT gateway, load balancer hoặc data transfer có phát sinh chi phí không?
- Autoscaling có giới hạn min/max không?
- Quota có đủ cho thay đổi không?
- Cost estimate có dựa trên giả định usage phù hợp không?
- Budget owner đã phê duyệt nếu vượt ngưỡng chưa?

Cost estimate là dự báo, không phải hóa đơn hoặc spending cap. Kết hợp budget, billing alerts, quotas và monitoring chi phí thực tế.

## 15. Phê duyệt và thời điểm triển khai

Trước apply, xác nhận:

- Pull request hoặc change request đã được review.
- Người phê duyệt có đúng thẩm quyền.
- Plan artifact tương ứng với commit được duyệt.
- Policy/security checks đạt hoặc ngoại lệ còn hiệu lực và khớp scope.
- Có maintenance window nếu thay đổi gây gián đoạn.
- Có người theo dõi trong thời gian apply.
- Có phương án rollback/recovery khả thi.
- Không có pipeline khác đang ghi cùng state.

Không dùng một approval cũ cho plan mới nếu HCL, variables hoặc provider version đã thay đổi sau khi phê duyệt.

## 16. Apply có kiểm soát

Khi plan đã được review và phê duyệt, áp dụng đúng saved plan:

~~~bash
terraform apply change.tfplan
~~~

Trong lúc apply:

- Theo dõi output và provider operation.
- Không chạy apply song song trên cùng state.
- Không kill runner chỉ vì thao tác kéo dài nếu chưa kiểm tra trạng thái.
- Nếu cần cancel, dùng quy trình cancellation có kiểm soát.
- Nếu process dừng bất thường, xác minh state lock và cloud operation trước khi retry.
- Ghi lại run ID, commit và actor.

Apply có thể thực hiện nhiều API operation và không phải giao dịch nguyên tử. Nếu dừng giữa chừng, một phần resource có thể đã được thay đổi.

## 17. Hậu kiểm sau triển khai

Sau apply:

- Xác nhận resource tồn tại trong account/region đúng.
- Kiểm tra health, connectivity và application smoke test.
- Kiểm tra DNS, TLS, IAM và network policy.
- Xác nhận tags, encryption, backup và monitoring.
- Kiểm tra output và consumer integration.
- Xác nhận state được ghi và không còn lock bất thường.
- Lưu plan, apply result và approval evidence theo chính sách.
- Theo dõi metric/log/alert sau thay đổi.

Nếu apply thành công nhưng ứng dụng không hoạt động, không vội chạy destroy hoặc apply lặp lại. Xác định lỗi ở tầng Terraform, cloud resource, network, identity hay ứng dụng và chọn remediation phù hợp.

## 18. Khi nào nên dừng trước apply?

Dừng và chuyển sang điều tra nếu:

- Backend/workspace không đúng hoặc không xác định được.
- Có state lock chưa rõ owner.
- Plan chứa destroy/replace ngoài dự kiến.
- Provider identity không đúng.
- Có secret hoặc dữ liệu nhạy cảm bị lộ.
- Backup hoặc recovery path chưa đáp ứng yêu cầu.
- Dependency chưa sẵn sàng.
- Policy vi phạm chưa được xử lý hoặc waiver hết hạn.
- Cost/capacity vượt ngưỡng chưa có approval.
- Plan đã thay đổi sau lần review.

Một lần dừng có lý do rõ ràng tốt hơn một lần apply không thể giải thích hoặc phục hồi.

## 19. Checklist trước triển khai

| Nhóm | Mục cần xác minh | Bằng chứng |
|---|---|---|
| Context | Repository, branch, commit, root module đúng | PR/commit và working directory |
| Version | Terraform, provider, module versions phù hợp | Version constraints và lock file |
| Backend | Backend, workspace, state key đúng | CLI/platform run metadata |
| Locking | Không có writer khác, backend locking hoạt động | Run queue/lock status |
| Inputs | Variables và environment đúng | Variable review |
| Identity | Provider dùng đúng principal, quyền tối thiểu | Identity/audit context |
| Network | CIDR, route, endpoint, firewall đúng | Plan và network review |
| Security | Encryption, IAM, public exposure, secrets | Policy/security scan |
| Data | Backup, retention và deletion protection phù hợp | Backup policy và owner |
| Dependency | Resource và external service sẵn sàng | Dependency/readiness review |
| Lifecycle | Replacement/destroy có được dự kiến không | Plan review |
| Tests | fmt, validate, test và policy checks đạt | CI result |
| Drift | Thay đổi ngoài Terraform đã được phân loại | Plan/refresh evidence |
| Cost | Estimate, quota và budget owner đã xem | Cost report/approval |
| Approval | Reviewer, approver và exception hợp lệ | Change record |
| Execution | Saved plan đúng commit và được bảo vệ | Plan artifact ID |
| Recovery | Có rollback/recovery path và người trực | Runbook/owner |

## 20. Vì sao cần checklist riêng trước destroy?

Destroy loại bỏ resource khỏi hạ tầng theo state và cấu hình mục tiêu. Hậu quả có thể gồm:

- Dữ liệu bị xóa hoặc mất khả năng truy cập.
- DNS, endpoint hoặc load balancer ngừng phục vụ.
- Consumer còn hoạt động nhưng dependency bị xóa.
- Backup, log hoặc encryption key bị xóa sớm.
- Resource ngoài Terraform còn tham chiếu tới resource bị hủy.
- Chi phí vẫn tiếp tục phát sinh từ orphaned resource.

Trước destroy, cần xác định không chỉ “Terraform sẽ xóa gì” mà còn “ai hoặc hệ thống nào còn cần những resource đó”.

## 21. Xác minh đúng state và phạm vi hủy

Đây là kiểm tra quan trọng nhất trước destroy:

- Đúng repository, root module và working directory.
- Đúng backend, state key và workspace.
- Đúng account, project, subscription và region.
- Đúng resource ownership.
- Đúng change request và người phê duyệt.
- Không có state khác hoặc pipeline khác cùng quản lý resource.

Lệnh read-only hỗ trợ inventory:

~~~bash
terraform workspace show
terraform state list
terraform state show aws_instance.application
~~~

State list cho biết resource address Terraform đang quản lý trong state hiện tại. Nó không liệt kê mọi resource tồn tại trong cloud. Cần đối chiếu với inventory của provider/cloud và ownership record để phát hiện tài nguyên ngoài state.

Không suy ra phạm vi destroy chỉ từ tên folder hoặc tên workspace.

## 22. Kiểm kê dữ liệu và owner trước khi hủy

Với mỗi resource có thể chứa hoặc bảo vệ dữ liệu, xác định:

- Data owner và business owner.
- Data classification.
- Retention/legal hold.
- Consumer và dependency hiện tại.
- Có cần giữ dữ liệu, archive hoặc chuyển giao không?
- Backup nào tồn tại và thời điểm gần nhất?
- Restore đã được thử nghiệm chưa?
- Encryption key còn khả dụng sau khi destroy không?
- Có final snapshot hoặc export cần tạo không?

Không xóa database, object bucket, volume hoặc KMS key chỉ vì chúng xuất hiện trong destroy plan. Cần có quyết định riêng cho dữ liệu và key lifecycle.

## 23. Backup trước destroy

Backup cần phù hợp với loại dữ liệu và yêu cầu khôi phục:

| Dữ liệu/resource | Bằng chứng cần xem |
|---|---|
| Database | Snapshot/backup, transaction log/PITR, restore test |
| Block volume | Snapshot, consistency và volume identity |
| Object storage | Versioning, replication, retention/object lock |
| File storage | Backup theo file tree và quyền truy cập |
| Terraform state | State version/backup, backend path và thời điểm |
| KMS key | Key policy, retention và kế hoạch giữ key để decrypt backup |
| Application artifact | Image, package, configuration và deployment manifest |

Backup thành công không đồng nghĩa restore thành công. Với hệ thống quan trọng, phải có bằng chứng restore test và kiểm tra tính toàn vẹn.

Lưu ý: backup Terraform state không phải backup dữ liệu ứng dụng. Snapshot database không phục hồi Terraform resource mapping. Hai loại backup cần được quản lý riêng.

## 24. Kiểm tra external dependencies

Terraform chỉ biết dependency được mô hình hóa trong configuration/state. Trước destroy, tìm các phụ thuộc có thể nằm ngoài graph:

- DNS record và client cache.
- Certificate, secret manager và KMS key.
- IAM role/policy được workload khác dùng.
- Peering, transit gateway, private endpoint và firewall rule.
- Monitoring, alert, log shipping và SIEM.
- CI/CD pipeline, deployment agent và GitOps controller.
- Database consumer, queue subscriber và service integration.
- Backup catalog, replication target và archive workflow.
- Contract, license hoặc dịch vụ bên ngoài.

Một resource không còn được tham chiếu trong HCL vẫn có thể đang được hệ thống khác sử dụng.

## 25. Decommission theo trình tự nghiệp vụ

Trước khi destroy resource, có thể cần:

1. Thông báo owner và consumer.
2. Dừng nhận traffic mới.
3. Chuyển traffic hoặc dependency sang hệ thống thay thế.
4. Dừng ghi dữ liệu hoặc đưa ứng dụng vào maintenance mode.
5. Export/snapshot và xác minh dữ liệu.
6. Thu hồi credential hoặc quyền không còn cần.
7. Dọn resource phụ thuộc.
8. Xác nhận thời gian rollback đã kết thúc.

Thứ tự nghiệp vụ có thể khác thứ tự Terraform dependency graph. Terraform chỉ biết các quan hệ được khai báo; con người và pipeline phải xử lý những điều kiện như chuyển traffic, xác nhận dữ liệu và thông báo consumer.

## 26. Hiểu destroy dependency graph

Terraform thường hủy resource theo thứ tự ngược với dependency khi tạo. Nếu resource B tham chiếu resource A, B thường phải được hủy trước A.

Ví dụ:

~~~text
Network
  |
  v
Compute instance
  |
  v
Volume attachment
  |
  v
Application workload
~~~

Đồ thị thực tế có thể phức tạp hơn và phụ thuộc vào reference, explicit depends_on, provider behavior và resource lifecycle. Kiểm tra destroy plan để hiểu hành động dự kiến.

depends_on chỉ áp dụng trong dependency graph mà Terraform đang xử lý. Nó không tự tạo thứ tự giữa hai root configuration hoặc hai state độc lập. Pipeline phải điều phối các state theo thứ tự.

## 27. Tách state và destroy order

Nếu cluster và in-cluster resources, network và workload, hoặc database và application được quản lý bởi các state khác nhau, Terraform không thể tự xây dựng một graph chung giữa chúng.

Pipeline cần quy định:

1. Dừng hoặc chuyển workload.
2. Destroy application/in-cluster state.
3. Xác minh resource phụ thuộc đã được dọn.
4. Destroy compute/cluster state.
5. Destroy network/identity chỉ khi không còn consumer.

Tương tự, khi provision, state nền tảng phải được tạo trước state phụ thuộc. Hãy lưu thứ tự này trong pipeline và runbook, không chỉ dựa vào tài liệu truyền miệng.

## 28. Review destroy plan

Tạo saved destroy plan:

~~~bash
terraform plan -destroy -out=destroy.tfplan
terraform show -no-color destroy.tfplan
~~~

Review:

- Tổng số resource sẽ destroy.
- Resource có dữ liệu hoặc ảnh hưởng bảo mật.
- Database, volume, bucket, key và backup.
- DNS, load balancer, network và IAM.
- Resource shared hoặc dùng chung nhiều workload.
- Resource ngoài change request.
- Resource có deletion protection hoặc prevent_destroy.
- Resource có external dependency chưa được dọn.

Đối chiếu plan với inventory và change request. Nếu có resource không nhận diện được hoặc scope lớn hơn dự kiến, dừng và điều tra.

Saved destroy plan có thể chứa thông tin nhạy cảm. Bảo vệ artifact như plan triển khai thông thường.

## 29. Dùng lifecycle guard đúng cách

Terraform lifecycle prevent_destroy có thể chặn việc destroy resource khi block vẫn còn trong configuration. Một số dịch vụ còn có deletion protection hoặc resource lock riêng.

Các guardrail này không thay thế backup và không ngăn mọi con đường xóa resource. Ví dụ, nếu resource block bị xóa khỏi configuration, prevent_destroy đi cùng block đó không còn là bảo vệ đáng tin cậy cho resource bị bỏ khỏi cấu hình.

Trước destroy:

- Xác định guardrail nào đang bảo vệ resource.
- Xác định ai có quyền tháo guardrail.
- Ghi nhận lý do và approval.
- Xem xét tác động của việc tháo deletion protection.
- Tạo plan mới sau khi guardrail được thay đổi.
- Review lại chính xác resource sẽ bị xóa.

Không xóa guardrail chỉ để làm cho destroy plan xanh.

## 30. Các trường hợp destroy đặc biệt

Một số tình huống cần quy trình riêng:

| Tình huống | Kiểm tra bổ sung |
|---|---|
| Database | Final snapshot, retention, PITR và consumer cutover |
| Object bucket | Versioned objects, object lock, lifecycle và empty/delete behavior |
| KMS key | Backup còn cần decrypt không, key deletion schedule |
| Kubernetes namespace | PVC/PV, finalizer, operator và resource do controller tạo |
| Cluster | In-cluster state phải được dọn trước khi cluster mất API |
| Network | Peering, route, private endpoint và consumer còn sử dụng |
| IAM | Role/policy có principal hoặc workload khác phụ thuộc không |
| Shared service | Có consumer ngoài phạm vi project không |

Đối với resource có deletion protection, Terraform có thể báo lỗi khi destroy cho đến khi protection được tắt theo quy trình. Đây là tín hiệu cần xử lý có chủ đích, không phải lý do để bypass guardrail.

## 31. Không dùng -target như quy trình destroy mặc định

Tùy chọn -target có thể giới hạn một thao tác vào resource hoặc module cụ thể, nhưng nó làm thay đổi phạm vi graph được Terraform xét đến và có thể bỏ qua thay đổi liên quan khác.

Không dùng target để “xóa nhanh” một resource khi chưa hiểu dependency. Nếu cần decommission một phần hệ thống, hãy xác định state ownership, cập nhật configuration có chủ đích, review plan và chỉ dùng targeting như biện pháp ngoại lệ có giải thích.

Tương tự, không dùng state rm để giả vờ resource đã được hủy. State rm chỉ bỏ mapping khỏi state; nó không xóa resource thật. Resource có thể trở thành orphaned và tiếp tục phát sinh chi phí hoặc rủi ro.

## 32. Approval và cửa sổ hủy

Destroy cần approval tương ứng với mức độ tác động:

- Owner của resource xác nhận không còn nhu cầu.
- Data owner xác nhận retention và backup.
- Security/platform xác nhận quyền, network và key dependencies.
- Service owner xác nhận consumer đã được chuyển.
- Finance/cost owner xác nhận chi phí và thời điểm dừng.
- Approver có thẩm quyền xác nhận destroy plan cuối.

Với production, cần maintenance window, thông báo người dùng và người trực xử lý. Approval phải gắn với saved destroy plan hoặc commit/run cụ thể. Nếu plan thay đổi sau review, cần review và phê duyệt lại.

## 33. Thực hiện destroy bằng saved plan

Sau khi destroy plan được review và phê duyệt:

~~~bash
terraform apply destroy.tfplan
~~~

Trong lúc destroy:

- Theo dõi provider operations và log.
- Không chạy apply/destroy song song trên cùng state.
- Không kill process giữa thao tác nếu chưa đánh giá tác động.
- Nếu lỗi, xác định resource nào đã bị xóa và resource nào còn tồn tại.
- Không chạy lại destroy mù quáng.
- Ghi lại run ID và actor.

Destroy có thể chỉ hoàn tất một phần nếu provider API lỗi hoặc process dừng. State và hạ tầng cần được đối chiếu trước khi retry.

## 34. Hậu kiểm sau destroy

Sau khi thao tác hoàn tất:

- Xác nhận resource mục tiêu đã bị xóa.
- Xác nhận resource cần giữ vẫn tồn tại và hoạt động.
- Kiểm tra backup/snapshot có thể truy cập.
- Kiểm tra DNS, route, IAM và endpoint không còn tham chiếu sai.
- Kiểm tra orphaned resource ngoài Terraform state.
- Kiểm tra cost/billing để phát hiện tài nguyên còn chạy.
- Thu hồi credential và access không còn cần.
- Xác nhận monitoring/alert được cập nhật.
- Lưu approval, destroy plan, run result và evidence.
- Cập nhật inventory, owner và tài liệu vận hành.

Không coi state trống là bằng chứng toàn bộ tài nguyên đã bị xóa. Resource có thể đã bị bỏ khỏi state trước đó hoặc tồn tại ngoài Terraform.

## 35. Nếu destroy thất bại giữa chừng

Khi destroy bị gián đoạn:

1. Dừng retry tự động.
2. Xác định đúng backend, workspace và state.
3. Kiểm tra lock owner và process còn hoạt động.
4. Xác định các provider operation đã thành công.
5. Đối chiếu resource thực tế với state.
6. Kiểm tra dữ liệu và backup còn nguyên.
7. Xác định resource nào cần retry, import hoặc reconcile.
8. Tạo plan mới và review toàn bộ diff.
9. Chỉ tiếp tục khi owner/approver chấp thuận.

Không restore state cũ chỉ vì destroy bị lỗi. State cũ có thể tham chiếu resource đã bị xóa thật. Cần xác định snapshot nào là authoritative trước khi thực hiện state recovery.

## 36. Checklist trước hủy hạ tầng

| Nhóm | Mục cần xác minh | Bằng chứng |
|---|---|---|
| Scope | Đúng root, backend, workspace, account và region | Context/run metadata |
| Ownership | Owner và consumer đã xác nhận | Inventory/owner approval |
| State | State backup/version đã được bảo vệ | Backend history/backup record |
| Data | Phân loại, retention, legal hold và transfer | Data owner approval |
| Backup | Snapshot/export có thể restore | Backup record và restore test |
| Key | KMS key/credential cần giữ được bảo vệ | Key owner review |
| Dependencies | DNS, IAM, network, API và consumer đã xử lý | Dependency inventory |
| Traffic | Traffic/write đã dừng hoặc chuyển | Change record/health check |
| Lifecycle | Deletion protection/prevent_destroy được xử lý có chủ đích | Guardrail approval |
| Plan | Destroy plan chỉ chứa resource dự kiến | Saved plan review |
| Cost | Chi phí sau hủy và orphan đã được đánh giá | Cost/inventory review |
| Approval | Đủ approver theo rủi ro | Change approval |
| Recovery | Có phương án restore/rollback | Runbook và owner |

## 37. Checklist sau hủy

- [ ] Destroy run kết thúc với trạng thái được xác nhận.
- [ ] Resource mục tiêu không còn tồn tại.
- [ ] Resource cần giữ không bị xóa nhầm.
- [ ] Backup và snapshot được giữ đúng retention.
- [ ] KMS key cần cho restore vẫn khả dụng.
- [ ] DNS, network và IAM reference đã được cập nhật.
- [ ] Không còn orphaned resource ngoài state.
- [ ] Billing/cost report không còn chi phí ngoài dự kiến.
- [ ] Credential và access không cần thiết đã được thu hồi.
- [ ] Monitoring, alert và inventory được cập nhật.
- [ ] Owner xác nhận hệ thống đã decommission.
- [ ] Evidence và approval được lưu theo chính sách.

## 38. Mẫu change record

Một change record có thể tổ chức thông tin như sau:

~~~text
Change ID:
Environment / Workspace:
Repository / Commit:
Terraform version:
Backend / State key:
Change type: Deploy | Replace | Destroy
Resource scope:
Business owner:
Technical owner:
Data owner:
Plan artifact:
Policy/security result:
Cost estimate:
Backup / restore evidence:
Dependency and consumer review:
Risk and rollback/recovery plan:
Maintenance window:
Reviewer:
Approver:
Execution run ID:
Post-change verification:
Outcome and incident reference:
~~~

Đây là mẫu thông tin quản trị, không phải file Terraform hay schema bắt buộc. Tổ chức có thể tích hợp các trường vào hệ thống change management hiện có.

## 39. Ví dụ tình huống: triển khai và hủy một môi trường thử nghiệm

Một nhóm cần tạo môi trường thử nghiệm gồm network, compute, database và object storage.

Trước triển khai:

1. Xác nhận workspace staging và backend key.
2. Xác nhận provider identity chỉ có quyền trong account thử nghiệm.
3. Kiểm tra CIDR không xung đột.
4. Xác nhận database encryption và backup retention.
5. Kiểm tra compute chỉ truy cập database qua private network.
6. Review plan, cost estimate và quota.
7. Phê duyệt saved plan rồi apply.
8. Kiểm tra health, connectivity và backup job.

Trước khi hủy:

1. Xác nhận môi trường không còn tester hoặc consumer.
2. Data owner xác nhận dữ liệu thử nghiệm có thể xóa.
3. Kiểm tra retention/legal hold.
4. Tạo snapshot/export nếu cần giữ bằng chứng.
5. Dừng workload và ngừng traffic.
6. Review destroy plan để chắc chắn không chạm shared network hoặc shared IAM.
7. Destroy application/database resources theo thứ tự.
8. Xóa compute và network sau khi không còn consumer.
9. Kiểm tra orphaned disk, snapshot, IP, load balancer và log.
10. Xác nhận billing và cập nhật inventory.

Tình huống này cho thấy destroy một môi trường thử nghiệm vẫn cần owner, data review và plan review. “Không phải production” không có nghĩa là có thể bỏ qua backup hoặc xóa nhầm tài nguyên dùng chung.

## 40. Các anti-pattern cần tránh

| Anti-pattern | Rủi ro | Cách cải thiện |
|---|---|---|
| Apply không xem plan | Tạo thay đổi ngoài dự kiến | Lưu và review plan |
| Destroy theo lệnh trong terminal mà không inventory | Xóa nhầm state hoặc environment | Xác minh scope và saved destroy plan |
| Dùng workspace name làm bằng chứng duy nhất | Có thể trỏ sai backend/account | Kiểm tra cả state key và cloud identity |
| Coi backup là đã restore được | Không biết khả năng phục hồi thật | Thực hiện restore test |
| Chỉ kiểm tra resource trong state | Bỏ sót orphaned resource | Đối chiếu cloud inventory |
| Chỉ dựa vào dependency graph | Bỏ sót consumer ngoài Terraform | Kiểm tra external dependencies |
| Bỏ qua cost và quota | Vượt ngân sách hoặc không tạo được resource | Cost/capacity review |
| Dùng -target để dọn từng resource tùy tiện | Graph không đầy đủ | Decommission theo ownership và plan |
| Dùng state rm thay cho destroy | Resource vẫn tồn tại ngoài state | Chỉ dùng state rm trong state operation có chủ đích |
| Xóa guardrail trước khi review | Tăng nguy cơ xóa nhầm | Approval và plan mới sau thay đổi |
| Retry tự động sau apply/destroy lỗi | Lặp thao tác không hiểu trạng thái | Điều tra partial operation trước |

## 41. Kết luận

Checklist trước triển khai xác nhận Terraform đang làm việc trên đúng repository, root module, backend, workspace và identity; đầu vào, dependency, security, cost và plan đều đã được review. Sau apply, cần kiểm tra hạ tầng thực tế, health, policy và state.

Checklist trước hủy xác nhận chính xác resource scope, ownership, dữ liệu, backup/restore, retention, external dependency, guardrail, destroy plan và approval. Destroy phải theo thứ tự phù hợp với dependency và quy trình nghiệp vụ; khi state được tách, pipeline phải điều phối thứ tự giữa các state.

Không có checklist nào thay thế việc đọc plan và hiểu hệ thống. Giá trị của checklist nằm ở bằng chứng, owner và quyết định rõ ràng: mỗi thay đổi được triển khai có kiểm soát, mỗi lần hủy có căn cứ, và mỗi lỗi giữa chừng đều có quy trình đối chiếu state với hạ tầng trước khi tiếp tục.
