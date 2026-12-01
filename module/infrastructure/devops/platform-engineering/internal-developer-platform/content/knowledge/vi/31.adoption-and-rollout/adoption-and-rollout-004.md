# Tiếp nhận dịch vụ đang chạy mà không buộc tạo lại toàn bộ

Nhiều tổ chức triển khai Internal Developer Platform (IDP) sau khi đã có hàng trăm service chạy ổn định. Các service này có repository, pipeline, cloud resources, database, secrets, DNS, monitoring và quy trình vận hành riêng. Nếu yêu cầu mọi team tạo lại service theo template mới, tổ chức có thể phải thay đổi resource đang phục vụ production, di chuyển dữ liệu, đổi endpoint và tái lập quyền truy cập. Chi phí và rủi ro thường lớn hơn lợi ích của việc chuẩn hóa ngay lập tức.

Tiếp nhận dịch vụ đang chạy (brownfield onboarding) là quá trình đưa service hiện hữu vào mô hình quản lý của IDP theo từng bước, đồng thời giữ nguyên workload và resource đang hoạt động. IDP khám phá tài nguyên, xác minh owner, nhập metadata vào service catalog, liên kết trạng thái mong muốn với trạng thái thực tế, bổ sung quan sát và policy, rồi chuyển dần các thao tác quản lý sang self-service workflow.

Mục tiêu là giúp service có khả năng được tìm thấy, hiểu, hỗ trợ và quản lý qua platform mà không phải tạo lại toàn bộ. Có thể bắt đầu bằng catalog-only adoption, sau đó thêm telemetry, policy checks, deployment integration và self-service capabilities. Mỗi bước cần có bằng chứng, owner chịu trách nhiệm và cách quay lại trạng thái trước đó.

## 1. Brownfield onboarding và greenfield provisioning

Greenfield provisioning tạo service mới từ template và platform defaults. Brownfield onboarding tiếp nhận một service đã có lịch sử, state và dependency.

| Khía cạnh | Greenfield | Brownfield |
|---|---|---|
| Điểm bắt đầu | Chưa có service/resource | Workload và resource đang tồn tại |
| Cấu hình | Tạo từ template chuẩn | Khám phá và đối chiếu cấu hình hiện hữu |
| Ownership | Gán owner khi tạo | Phải xác minh và giải quyết ownership cũ |
| Infrastructure | Provision mới | Import/reference resource hiện hữu |
| CI/CD | Dùng Golden Path ngay từ đầu | Có thể cần tích hợp pipeline hiện tại |
| Secrets | Cấp qua platform workflow | Kiểm kê và liên kết secret an toàn |
| Policy | Áp dụng baseline trước khi chạy | Đánh giá, cảnh báo và remediate theo giai đoạn |
| Rủi ro | Chủ yếu ở quá trình tạo mới | Có thể ảnh hưởng production nếu reconcile sai |

Không nên xem brownfield onboarding là một lần chạy import đơn giản. Nó là quá trình xác lập quan hệ quản lý giữa IDP và một hệ thống đã tồn tại.

### 1.1. Các mức độ tiếp nhận

1. **Discover:** phát hiện service và resource, chưa thay đổi cấu hình.
2. **Catalog:** ghi metadata, owner và dependency vào service catalog.
3. **Observe:** liên kết logs, metrics, traces, deployment và incident.
4. **Govern:** đánh giá policy, security posture và lifecycle; ban đầu có thể chỉ cảnh báo.
5. **Integrate:** kết nối pipeline, repository, secrets và infrastructure state.
6. **Manage:** cho phép IDP thực hiện một số thao tác self-service có giới hạn.
7. **Standardize:** chuyển dần sang template, Golden Path và platform-managed lifecycle khi có kế hoạch riêng.

Service có thể dừng ở một mức phù hợp. Không phải mọi service đều cần chuyển sang cùng một mức quản lý hoặc cùng một thời điểm.

## 2. Nguyên tắc bảo toàn workload hiện hữu

Trong suốt onboarding, cần phân biệt rõ hành động đọc, hành động liên kết metadata và hành động thay đổi resource.

- Discover và inventory nên bắt đầu bằng quyền read-only.
- Import vào catalog không được tự động đồng nghĩa với việc controller có quyền sửa resource.
- Liên kết resource cần giữ nguyên external identity và ownership.
- Reconciliation ban đầu nên ở chế độ observe hoặc dry-run.
- Không tự động recreate resource chỉ vì IDP chưa hiểu cấu hình hiện tại.
- Mọi thay đổi có side effect cần change plan, owner, approval và rollback path.

### 2.1. Observe trước khi manage

IDP cần quan sát trạng thái thực tế trước khi gửi desired state. Nếu controller nhận một resource chưa được mô tả đầy đủ rồi áp dụng default template, nó có thể xóa field, thay network policy hoặc restart workload.

Một quy tắc an toàn là bắt đầu bằng observe-only, tiếp theo là diff-only, rồi mới cho phép managed đối với các resource đã được xác minh. Chuyển mode phải là hành động rõ ràng và có audit.

### 2.2. Không đồng nhất import với adoption hoàn tất

Import một resource ID vào state store mới chỉ xác lập tham chiếu. Cần xác minh provider account, region, project, owner, configuration drift, dependency và quyền controller trước khi coi resource đã được platform quản lý.

### 2.3. Preserve identity

Giữ nguyên service ID, cloud resource ID, database identifier, repository URL và DNS identity nếu không có yêu cầu migration riêng. Tạo ID catalog mới có thể cần thiết, nhưng phải có mapping rõ tới các identity cũ để tránh tạo resource trùng hoặc mất lịch sử.

## 3. Lập inventory trước khi tiếp nhận

Inventory là nền tảng của brownfield onboarding. Không nên bắt đầu bằng cách áp template lên mọi service có tên gần giống nhau.

Thu thập tối thiểu:

- Service name, purpose và business criticality.
- Repository, branch strategy và code owners.
- Runtime, framework, build system và deployment model.
- Environments, regions, clusters và namespaces.
- Cloud accounts/projects và resource identifiers.
- Database, queue, storage, DNS và network dependencies.
- Secrets, certificates và workload identities.
- CI/CD pipelines và deployment permissions.
- Logs, metrics, traces, dashboards và alert routes.
- SLO, on-call rotation, runbooks và incident history.
- Data classification, compliance scope và retention needs.

### 3.1. Kết hợp nhiều nguồn dữ liệu

Service catalog hiện có, cloud inventory, Kubernetes API, source control, CI/CD, observability và CMDB có thể chứa thông tin khác nhau. Mỗi field cần có nguồn authoritative.

| Dữ liệu | Nguồn có thể authoritative |
|---|---|
| Repository URL | Source control organization |
| Runtime deployment | Cluster/API hoặc deployment controller |
| Cloud resource ID | Cloud provider inventory |
| Service owner | Service catalog đã được owner xác nhận |
| On-call | Incident management/on-call system |
| SLO | SLO registry hoặc observability configuration |
| Data classification | Governance/security registry |
| Pipeline definition | CI/CD system hoặc repository |

Không nên chọn giá trị mới nhất theo timestamp một cách mù quáng. Hai nguồn có thể mô tả hai trạng thái khác nhau hoặc một nguồn đã stale.

### 3.2. Confidence và provenance

Mỗi field được phát hiện nên có nguồn, thời điểm quan sát và confidence. Ví dụ, repository có thể được tìm thấy từ label trong deployment, nhưng owner suy ra từ commit gần nhất không phải bằng chứng ownership đủ mạnh.

Giữ trạng thái như discovered, owner-confirmed, verified hoặc unknown. Không biến dữ liệu suy luận thành dữ liệu đã xác minh.

### 3.3. Phát hiện duplicate và alias

Một service có thể có nhiều tên, nhiều repository hoặc nhiều deployment. Trước khi tạo catalog entry mới, kiểm tra mapping giữa service ID, repository, workload labels, DNS và resource references. Nếu có ambiguity, đưa vào hàng đợi review thay vì tự hợp nhất.

## 4. Xác minh ownership trước khi chuyển quyền quản lý

Ownership không chỉ là tên team trong file cấu hình. Nó bao gồm trách nhiệm thay đổi, vận hành, xử lý incident và chấp nhận rủi ro.

Xác minh:

- Team chịu trách nhiệm sản phẩm và service.
- Technical owner và backup owner.
- Người có quyền duyệt thay đổi production.
- On-call và escalation route.
- Cloud account/project owner.
- Repository administrators và code owners.
- Data owner hoặc security contact khi có dữ liệu nhạy cảm.

### 4.1. Ownership claim

IDP có thể gửi ownership claim tới team được suy ra từ inventory. Team cần xác nhận hoặc chỉ định owner mới. Claim nên có thời hạn để tránh service bị treo vô hạn ở trạng thái chưa rõ.

### 4.2. Ownership conflict

Nếu repository ghi team A nhưng cloud project thuộc team B, cần phân biệt technical operator, business owner và cost owner. Không ép tất cả thành một trường owner duy nhất nếu thực tế có nhiều trách nhiệm.

### 4.3. Orphan services

Service không có owner cần được phân loại:

- Có người vận hành nhưng catalog thiếu metadata.
- Service đã ngừng nhưng resource còn tồn tại.
- Service thuộc vendor hoặc team ngoài tổ chức.
- Service có owner đã rời tổ chức.
- Resource dùng chung phục vụ nhiều service.

Không tự động xóa orphan resource. Trước hết cần owner tạm thời, risk assessment và quy trình retirement riêng.

## 5. Tạo catalog entry mà không đụng runtime

Service catalog là điểm tiếp nhận phù hợp vì có thể bổ sung discoverability và ownership mà không thay đổi workload.

Catalog entry ban đầu nên có:

- Stable service identifier.
- Tên, mô tả và domain.
- Owner và support channel.
- Repository và documentation links.
- Runtime/environment references.
- Dependency links.
- Criticality và data classification.
- SLO/dashboard/runbook links.
- Adoption level và verification state.

### 5.1. Metadata không phải desired state

Metadata mô tả service; desired state điều khiển resource. Không nên để việc nhập một catalog field vô tình kích hoạt controller thay đổi runtime.

### 5.2. Adoption status

Một số trạng thái minh họa:

- DISCOVERED: phát hiện từ inventory.
- CLAIM_PENDING: đang chờ owner xác nhận.
- CATALOGED: có catalog entry và owner.
- OBSERVED: đã kết nối telemetry.
- POLICY_ASSESSED: đã đánh giá policy.
- INTEGRATED: đã liên kết một số workflow/platform services.
- MANAGED: platform controller được phép quản lý scope đã xác định.
- EXCEPTION: có ngoại lệ được phê duyệt.
- RETIRING: đang trong quy trình ngừng service.

Trạng thái cần phản ánh bằng chứng thực tế, không chỉ việc một task đã được đánh dấu done.

## 6. Import resource và liên kết infrastructure state

Đưa resource hiện hữu vào công cụ Infrastructure as Code (IaC) hoặc state manager cần đặc biệt thận trọng. Import thường ghi nhận resource ID vào state; nó không tự chứng minh cấu hình khai báo đã khớp với thực tế.

### 6.1. Quy trình import an toàn

1. Xác định chính xác account, region, project và resource ID.
2. Xác minh resource owner và dependency.
3. Export hoặc backup state hiện tại.
4. Viết configuration mô tả resource đang tồn tại.
5. Chạy import vào state riêng hoặc workspace thử nghiệm.
6. Chạy plan/diff và phân loại mọi thay đổi.
7. Chỉ cho phép apply khi plan không có thay đổi ngoài ý muốn.
8. Theo dõi drift sau import.

### 6.2. Ví dụ Terraform import

~~~bash
terraform import \
  -var-file=production.tfvars \
  aws_db_instance.orders \
  orders-db-prod-01
~~~

Lệnh chỉ minh họa thao tác import. Cần có resource block tương ứng và backend state đúng. Sau import, chạy terraform plan để kiểm tra configuration có mô tả đúng resource hay không. Nếu plan đề xuất replace database, không apply chỉ để làm state sạch.

### 6.3. State ownership

Không để hai state backend cùng quản lý một resource. Trước khi chuyển state ownership, xác định state cũ, lock, resource address, module mapping và quy trình handover. Dùng import/move state có kiểm soát và kiểm tra state serial/version.

### 6.4. Shared resources

Resource dùng chung cho nhiều service cần một owner platform hoặc shared-service owner. Không import cùng resource vào nhiều service state riêng vì có thể tạo drift và ghi đè lẫn nhau.

## 7. Tiếp nhận workload Kubernetes đang chạy

Workload Kubernetes có thể được tạo bởi Helm, Kustomize, GitOps, operator hoặc pipeline tùy biến. IDP cần xác định nguồn quản lý trước khi can thiệp.

Kiểm tra:

- Namespace, labels, annotations và owner references.
- Deployment/StatefulSet/DaemonSet và replica status.
- Service, Ingress/Gateway và DNS.
- ConfigMaps, Secret references và ServiceAccounts.
- HPA, PDB, NetworkPolicy và admission policies.
- Helm release hoặc GitOps application.
- Operator và custom resources.

### 7.1. Không áp manifest mới ngay

Nếu IDP tạo manifest mới từ template rồi apply lên workload hiện tại, field selector hoặc immutable field có thể không tương thích. Có thể xảy ra rollout không cần thiết hoặc resource replacement.

Bắt đầu bằng export/render diff. Xác định resource nào sẽ bị patch, resource nào sẽ bị recreate và field nào do controller khác quản lý.

### 7.2. Controller ownership

Một resource nên có một controller authoritative cho desired state. Nếu Argo CD/Flux, Helm, operator và IDP controller cùng quản lý một field, chúng có thể liên tục ghi đè nhau.

Phân định ownership theo resource hoặc field ownership. IDP có thể điều phối workflow và catalog trong khi GitOps hiện tại vẫn là controller triển khai workload.

### 7.3. Pod và service identity

Giữ nguyên selector, service account, network identity và service endpoint hiện tại trong giai đoạn đầu. Thay đổi identity hoặc label có thể làm traffic routing, policy hoặc monitoring thay đổi.

## 8. Tiếp nhận CI/CD mà không thay pipeline ngay

Pipeline hiện hữu có thể có nhiều logic đặc thù: signing, approvals, artifact promotion, release branch, database migration và deployment windows.

Một lộ trình an toàn:

1. Catalog chỉ liên kết pipeline URL và owner.
2. Đọc trạng thái pipeline và deployment.
3. Chuẩn hóa metadata hoặc webhook events.
4. Đưa một số thao tác read-only vào portal.
5. Thêm policy checks hoặc reusable actions.
6. Chuyển từng bước sang platform workflow khi tương đương chức năng đã được kiểm chứng.

### 8.1. Giữ nguyên deployment authority

Trong giai đoạn đầu, IDP không nên đồng thời trigger pipeline mới và pipeline cũ cho cùng một release. Chọn một nguồn authoritative cho deployment. Nếu cần chuyển, có handover point và idempotency key rõ.

### 8.2. Pipeline adapter

Adapter có thể chuẩn hóa các thao tác như request deployment, xem status, cancel và lấy artifact reference. Adapter cần kiểm tra permission và không lộ token của CI/CD system cho developer.

### 8.3. Không ép mọi service dùng cùng workflow

Legacy service có thể cần build đặc thù hoặc manual approval theo compliance. IDP nên hỗ trợ capability profile và adoption exceptions có thời hạn, đồng thời ghi rõ rủi ro và owner.

## 9. Tiếp nhận secrets, certificates và workload identity

Secrets là một trong những phần nhạy cảm nhất khi đưa service cũ vào IDP.

Inventory cần xác định:

- Secret nằm ở secret manager, CI variable, Kubernetes Secret hay file cấu hình.
- Ai có quyền đọc và rotate.
- Workload dùng secret bằng cách nào.
- Certificate issuer, expiry và renewal process.
- Có secret dùng chung nhiều service không.
- Có hard-coded secret trong repository hoặc image không.

### 9.1. Liên kết trước, di chuyển sau

Nếu secret manager hiện tại an toàn và có ownership rõ, có thể bắt đầu bằng cách liên kết reference và metadata. Không cần rotate hoặc migrate mọi secret ngay trong lần onboarding đầu tiên.

### 9.2. Migration secret

Khi cần chuyển sang platform secret manager:

1. Tạo secret mới với scope tương đương.
2. Thiết lập quyền đọc cho workload.
3. Cập nhật một consumer canary.
4. Xác minh authentication và runtime behavior.
5. Mở rộng theo cohort.
6. Revoke secret cũ sau khi xác minh mọi consumer đã chuyển.

Rollback cần tính đến secret cũ có còn hiệu lực hay không. Không giả định đổi config reference có thể khôi phục credential đã revoke.

### 9.3. Workload identity

Chuyển từ static credential sang workload identity nên là migration riêng. Đầu tiên quan sát quyền hiện tại, xác định tối thiểu quyền cần thiết, cấp identity mới, kiểm tra access rồi mới thu hồi credential cũ.

## 10. Policy adoption theo chế độ cảnh báo trước

Service cũ có thể không đáp ứng ngay mọi baseline của IDP. Áp enforcement toàn bộ trong một lần có thể làm production bị chặn.

Các chế độ:

- **Observe:** đánh giá và ghi nhận violation, không chặn.
- **Warn:** hiển thị cảnh báo cho owner.
- **Remediate:** tạo task hoặc đề xuất thay đổi.
- **Enforce for new changes:** chỉ áp với thay đổi mới.
- **Enforce:** chặn hành động vi phạm sau khi đã có kế hoạch và exception path.

### 10.1. Phân loại violation

| Loại | Ví dụ | Hướng xử lý |
|---|---|---|
| Critical security | Public storage chứa dữ liệu nhạy cảm | Escalate và remediation khẩn cấp |
| High risk | Secret không có owner/rotation | Lập kế hoạch ưu tiên |
| Operational | Thiếu runbook hoặc alert route | Tạo adoption task |
| Metadata | Thiếu business description | Owner bổ sung |
| Accepted exception | Legacy runtime chưa thể nâng | Exception có expiry và compensating control |

### 10.2. Exception

Exception cần owner, lý do, scope, risk, compensating control, approver, expiry và review date. Exception không nên trở thành trạng thái mặc định vĩnh viễn.

### 10.3. Không làm suy yếu baseline

Observe mode là bước chuyển tiếp để hiểu impact, không phải lý do bỏ policy. Các hard security controls cần được đánh giá theo risk và xử lý ngay khi có nguy cơ nghiêm trọng.

## 11. Reconciliation giữa desired và observed state

Sau khi import, IDP có thể có catalog metadata và một số desired state. Nhưng runtime vẫn có thể thay đổi ngoài platform.

Phân biệt:

- **Discovered state:** dữ liệu thu thập từ nguồn.
- **Desired state:** trạng thái được owner hoặc controller khai báo.
- **Observed state:** trạng thái thực tế ở provider/runtime.
- **Managed state:** phần scope mà IDP được phép điều khiển.
- **Drift:** khác biệt giữa desired và observed state.

### 11.1. Chỉ reconcile trong scope được ủy quyền

Nếu IDP chỉ quản lý catalog metadata, controller không được sửa workload. Nếu chỉ quản lý DNS record, không được tự thay network policy.

Scope cần được lưu theo resource/field, không chỉ theo service tổng thể.

### 11.2. Drift không đồng nghĩa cần sửa ngay

Một khác biệt có thể là thay đổi hợp lệ do emergency fix hoặc controller khác. Trước khi remediation, xác định nguồn thay đổi, owner và tác động. Có thể ghi nhận drift, tạo review hoặc đồng bộ desired state sau khi owner xác nhận.

### 11.3. Reconciliation mode

Cho phép chọn:

- Observe-only.
- Report-only diff.
- Manual approval before apply.
- Auto-reconcile trong scope được duyệt.

Không bật auto-reconcile trên toàn service chỉ vì một resource đã được import thành công.

## 12. Kế hoạch adoption theo giai đoạn

Một service có thể đi qua các phase sau:

| Phase | Kết quả | Thay đổi được phép |
|---|---|---|
| 0. Discover | Inventory và provenance | Read-only |
| 1. Ownership | Owner và support route được xác nhận | Catalog metadata |
| 2. Catalog | Service có entry đầy đủ | Catalog liên kết |
| 3. Observe | Telemetry và deployment visibility | Read-only integrations |
| 4. Assess | Policy, risk và exception được ghi nhận | Scan và report |
| 5. Integrate | Pipeline/secret/IaC references được liên kết | Thao tác giới hạn |
| 6. Manage selected scope | IDP quản lý một số resource | Apply trong scope được duyệt |
| 7. Standardize | Golden Path adoption theo kế hoạch | Migration riêng nếu cần |

### 12.1. Không cần đạt cùng phase cho mọi thành phần

Một service có thể được catalog và observe đầy đủ nhưng vẫn giữ CI/CD hiện tại. Database có thể do DBA team quản lý, workload do GitOps quản lý, còn IDP quản lý ownership và self-service request. Adoption level nên thể hiện theo capability hoặc resource scope.

### 12.2. Exit criteria

Mỗi phase cần tiêu chí hoàn tất có thể xác minh, ví dụ owner đã xác nhận, external resource IDs đã đối chiếu, catalog links đã kiểm tra, telemetry đã nhận dữ liệu, policy findings có owner và disposition, controller scope đã được phê duyệt và rollback plan đã được thử.

## 13. Pilot và chọn cohort

Không nên bắt đầu với service quan trọng nhất hoặc service đơn giản nhất nếu chúng không đại diện cho các kiểu kiến trúc hiện có.

Chọn pilot dựa trên:

- Owner sẵn sàng tham gia.
- Workload có test/staging environment.
- Dependency đã biết.
- Criticality phù hợp.
- Có thể quan sát trạng thái và đo kết quả.
- Có cách phục hồi nếu onboarding gây vấn đề.
- Có đại diện cho một loại runtime hoặc deployment model.

### 13.1. Pilot cohort

Một cohort nhỏ có thể gồm một service stateless, một service có database và một service dùng pipeline đặc thù. Cách chọn giúp phát hiện vấn đề khác nhau mà vẫn giới hạn phạm vi.

### 13.2. Không chọn pilot chỉ vì team dễ hợp tác

Team tham gia cần có đủ thời gian và quyền quyết định. Nếu service có dependency hoặc compliance đặc biệt, cần chọn thêm đại diện tương ứng ở giai đoạn tiếp theo.

### 13.3. Đo trước và sau

Ghi baseline về thời gian tìm service, thời gian xử lý request, support effort, policy coverage và deployment reliability. Đo lại sau từng phase để biết adoption tạo giá trị gì và có phát sinh chi phí nào.

## 14. Change management và phối hợp với service owner

Brownfield onboarding thay đổi trách nhiệm và cách developer tương tác với platform. Cần thông báo:

- IDP sẽ phát hiện và lưu dữ liệu nào.
- Metadata nào cần owner xác nhận.
- Resource nào được liên kết.
- Hành động nào chỉ đọc và hành động nào có thể thay đổi resource.
- Policy nào ở observe, warn hoặc enforce.
- Ai có quyền phê duyệt và rollback.
- Developer cần thực hiện bước nào.

### 14.1. Adoption agreement

Có thể ghi nhận thỏa thuận ngắn giữa platform team và service owner:

- Phạm vi service và resource.
- Mức adoption mục tiêu.
- Owner và support route.
- Thay đổi được phép.
- Ngoại lệ và deadline.
- SLO hoặc success criteria.
- Cách xử lý incident trong rollout.

### 14.2. Không biến onboarding thành audit bất ngờ

Nếu phát hiện policy violation, giải thích nguồn và mức rủi ro, cho owner cách xử lý và thời hạn phù hợp. Các vấn đề critical vẫn cần escalation theo security process, nhưng không nên dùng onboarding như một đợt thu thập lỗi không có thông báo.

## 15. Rollback và recovery khi onboarding gặp lỗi

Onboarding có thể thất bại ở catalog import, resource state import, telemetry integration, identity mapping hoặc policy enforcement.

### 15.1. Rollback catalog

Nếu catalog entry sai, sửa hoặc xóa entry theo audit; không xóa workload. Giữ mapping để tránh tạo duplicate khi thử lại.

### 15.2. Rollback IaC state import

Nếu import state sai, dừng mọi apply, backup state và xử lý state theo quy trình của công cụ. Không dùng destroy để dọn state nếu resource thực tế đang tồn tại. Xác định state owner trước khi sửa.

### 15.3. Rollback controller integration

Nếu controller thay đổi resource ngoài dự kiến:

1. Pause reconciliation.
2. Xác định resource/field đã bị thay đổi.
3. Khôi phục cấu hình theo change plan.
4. Kiểm tra workload health và dependency.
5. Thu hồi quyền controller nếu cần.
6. Ghi incident và sửa scope/adapter.

### 15.4. Rollback policy

Nếu enforcement chặn workload hợp lệ, chuyển policy về observe/warn theo incident process, tạo exception có thời hạn và sửa rule. Không vô hiệu hóa toàn bộ security baseline nếu chỉ một rule có lỗi.

## 16. Cutover sang platform-managed workflow

Khi service đã được discover, catalog, observe và assess, có thể chuyển một capability sang IDP.

Ví dụ chuyển provisioning database:

1. Giữ database hiện tại và external ID.
2. Tạo adapter để đọc metadata và trạng thái.
3. Cho IDP tạo request workflow nhưng chưa tự provision.
4. Service owner xác nhận request map tới database hiện hữu.
5. Chuyển một thao tác an toàn, như tạo read-only access request.
6. Kiểm thử create/update trên môi trường thử nghiệm.
7. Chọn thời điểm chuyển quyền quản lý và cập nhật ownership.
8. Tắt đường thao tác cũ sau khi chứng minh workflow mới đáp ứng yêu cầu.

### 16.1. Single-writer rule

Trong cutover, mỗi resource hoặc field cần một writer authoritative. Nếu IDP và pipeline cũ cùng thay đổi resource, cần coordination hoặc ownership transfer. Không để hai automation system chạy song song mà không có fencing.

### 16.2. Coexistence period

Có thể giữ pipeline cũ trong thời gian chuyển tiếp, nhưng phải xác định pipeline nào được quyền deploy, ai phê duyệt và khi nào đường cũ bị tắt. Coexistence không có thời hạn dễ tạo hai quy trình cạnh tranh.

## 17. Ví dụ manifest mô tả service hiện hữu

Một catalog adoption manifest có thể ghi reference tới resource đã có:

~~~yaml
apiVersion: platform.example/v1
kind: ExistingServiceAdoption
metadata:
  name: orders-api
  namespace: commerce
spec:
  service:
    id: svc-orders-api
    owner: team-orders
    repository: https://git.example.com/commerce/orders-api
    criticality: tier-1
  adoption:
    mode: observe-only
    phase: catalog
  runtime:
    cluster: prod-asia-01
    namespace: orders
    workload:
      kind: Deployment
      name: orders-api
  infrastructure:
    - provider: cloud-a
      account: commerce-prod
      resourceId: db-orders-prod-01
      management: external
  integrations:
    ci:
      provider: existing-pipeline
      mode: read-only
    observability:
      dashboard: https://observe.example.com/d/orders-api
  policy:
    enforcement: observe
  ownership:
    confirmedBy: service-owner
    confirmationReference: ownership-review-2026-04
~~~

Đây là ví dụ minh họa. Không nên lưu credential, secret value hoặc thông tin nhạy cảm trực tiếp trong manifest. management external thể hiện resource vẫn do hệ thống hiện tại quản lý.

## 18. Kiểm thử brownfield adoption

Test cần chứng minh onboarding không làm thay đổi resource ngoài scope.

### 18.1. Inventory và mapping tests

- Resource discovery trả đúng account, region và external ID.
- Duplicate service được phát hiện.
- Owner không xác minh được giữ trạng thái pending.
- Nguồn dữ liệu conflict được ghi nhận.
- Catalog import không tạo resource runtime.

### 18.2. Non-destructive tests

- Dry-run không gửi mutation request.
- Import không tạo resource mới.
- Terraform plan không có replace ngoài dự kiến.
- Kubernetes diff không thay selector hoặc immutable fields.
- Controller observe-only không patch resource.
- Retry import không tạo catalog entry duplicate.

### 18.3. Ownership và access tests

- Team khác không thể claim service nếu không có quyền.
- Service owner chỉ quản lý scope được giao.
- Controller không có quyền rộng hơn adoption manifest.
- Secret reference không vượt tenant boundary.
- Ownership transfer ghi audit và invalidates quyền cũ theo policy.

### 18.4. Runtime safety tests

- Workload vẫn healthy trong lúc catalog import.
- Deployment pipeline hiện tại vẫn hoạt động.
- DNS, endpoint và network policy không thay đổi.
- Telemetry integration không gây tải vượt ngưỡng.
- Policy observe mode không chặn request.

### 18.5. Failure injection

Mô phỏng catalog unavailable, provider inventory timeout, identity mapping lỗi, controller restart, telemetry backend chậm và state import conflict. Xác minh workflow dừng an toàn, có thể retry và không làm mất external resource reference.

## 19. Metrics theo dõi adoption

Đo adoption theo capability và cohort:

| Metric | Ý nghĩa |
|---|---|
| existing_services_discovered | Số service được phát hiện |
| ownership_confirmation_rate | Tỷ lệ service có owner xác nhận |
| catalog_coverage | Tỷ lệ service đủ metadata tối thiểu |
| dependency_mapping_coverage | Tỷ lệ dependency được xác định |
| observability_linkage_rate | Tỷ lệ service có telemetry liên kết |
| policy_assessment_coverage | Tỷ lệ service đã được đánh giá policy |
| managed_scope_coverage | Tỷ lệ resource có scope quản lý được phê duyệt |
| adoption_phase_duration | Thời gian ở từng phase |
| onboarding_failure_rate | Tỷ lệ workflow onboarding thất bại |
| unintended_change_count | Số thay đổi ngoài scope |
| rollback_count | Số lần rollback onboarding |
| owner_effort | Công sức owner cần để hoàn tất onboarding |

Không dùng số service ở trạng thái MANAGED làm mục tiêu duy nhất. Một service được catalog và observe đúng cách có thể đã tạo giá trị dù chưa chuyển sang platform-managed provisioning.

### 19.1. Success criteria

Success criteria nên kết hợp:

- Service dễ tìm và có owner.
- Dependency đủ rõ để hỗ trợ incident.
- Telemetry và runbook liên kết được.
- Policy findings có owner và disposition.
- Không phát sinh downtime hoặc resource replacement ngoài kế hoạch.
- Service owner thấy quy trình rõ và có thể tự xử lý request phù hợp.

## 20. Anti-patterns

- **Recreate để dễ chuẩn hóa:** tăng rủi ro và buộc migration không cần thiết.
- **Import rồi apply ngay:** có thể replace hoặc xóa resource hiện hữu.
- **Tin owner suy luận từ commit gần nhất:** không đủ bằng chứng ownership.
- **Tạo catalog entry mà không kiểm tra duplicate:** làm phân mảnh service identity.
- **Bật auto-reconcile quá sớm:** controller có thể ghi đè cấu hình hợp lệ.
- **Để nhiều writer cùng quản lý resource:** tạo drift và loop reconcile.
- **Chuyển CI/CD cùng lúc với mọi thành phần:** làm khó xác định nguyên nhân khi rollout lỗi.
- **Rotate mọi secret trong một lần:** tăng blast radius và khả năng outage.
- **Enforce toàn bộ policy ngay:** có thể chặn workload legacy đang chạy.
- **Giữ exception không expiry:** tạo nợ governance.
- **Xóa orphan resource tự động:** có thể làm mất dữ liệu hoặc dependency dùng chung.
- **Đo adoption bằng số service managed:** khuyến khích chuyển quyền quản lý quá sớm.
- **Không có rollback plan:** khó phục hồi khi import hoặc integration sai.

## 21. Checklist tiếp nhận service đang chạy

Trước khi chuyển service vào IDP, hãy xác nhận:

- [ ] Service identity và duplicate mapping đã được kiểm tra.
- [ ] Inventory có nguồn và thời điểm quan sát.
- [ ] Owner, backup owner và on-call đã xác nhận.
- [ ] Criticality và data classification đã rõ.
- [ ] Repository, pipeline, runtime và external resources đã liên kết.
- [ ] Dependency và shared resources đã được xác định.
- [ ] Catalog import không tạo side effect runtime.
- [ ] Infrastructure state đã backup và import vào đúng backend.
- [ ] Terraform/IaC plan không có replacement ngoài ý muốn.
- [ ] Kubernetes controller ownership được phân định.
- [ ] Secrets và certificates được kiểm kê an toàn.
- [ ] Telemetry được liên kết mà không gây tải hoặc lộ dữ liệu.
- [ ] Policy bắt đầu ở mode phù hợp và có exception owner.
- [ ] Desired/observed state và managed scope được phân biệt.
- [ ] Single-writer rule được áp dụng trong cutover.
- [ ] Rollback và recovery đã được thử.
- [ ] Developer và service owner biết thay đổi, quyền và trách nhiệm.
- [ ] Success criteria và adoption metrics đã được ghi nhận.

## 22. Lộ trình triển khai trong IDP

1. **Chọn cohort brownfield:** ưu tiên service có owner tham gia và có thể kiểm soát rủi ro.
2. **Discover read-only:** thu thập repository, runtime, resource, dependency và telemetry references.
3. **Resolve identity:** hợp nhất service identity và xác minh ownership.
4. **Import catalog:** tạo entry, mapping external ID và adoption status.
5. **Observe:** liên kết logs, metrics, traces, deployment và incident.
6. **Assess:** chạy policy scans, phân loại findings và tạo exception/remediation plan.
7. **Import state có kiểm soát:** backup, import, plan/diff và xác minh no-op trước khi cho phép apply.
8. **Integrate:** thêm pipeline, secret và workflow adapters ở chế độ read-only hoặc request-only.
9. **Manage selected scope:** chuyển từng resource/capability với single-writer ownership.
10. **Verify:** kiểm tra runtime health, drift, policy và developer experience.
11. **Expand cohort:** mở rộng theo wave sau khi pilot đạt criteria.
12. **Standardize khi phù hợp:** lên kế hoạch chuyển template hoặc runtime riêng nếu có lợi ích rõ.

Nên giữ một adoption ledger để biết service nào đang ở phase nào, ai là owner, resource nào đã được liên kết và quyền controller hiện tại ra sao. Ledger giúp platform team tránh nhầm lẫn giữa đã phát hiện, đã đưa vào catalog và đã được phép quản lý.

## 23. Kết luận

Tiếp nhận service đang chạy vào IDP là quá trình đưa service vào khả năng discover, catalog, observe, govern và manage theo từng giai đoạn. Bắt đầu bằng inventory read-only và xác minh ownership; nhập metadata cùng external resource references; đối chiếu desired/observed state; tích hợp telemetry, pipeline và secrets theo scope; sau đó mới chuyển từng capability sang platform-managed workflow.

Giữ nguyên workload và resource hiện hữu đòi hỏi observe-before-manage, import có kiểm soát, single-writer ownership, policy rollout theo giai đoạn và rollback đã được chuẩn bị. Khi mỗi phase có owner, evidence và exit criteria rõ ràng, IDP có thể tiếp nhận hệ thống brownfield mà không buộc tổ chức tạo lại toàn bộ service hoặc đánh đổi độ ổn định production.
