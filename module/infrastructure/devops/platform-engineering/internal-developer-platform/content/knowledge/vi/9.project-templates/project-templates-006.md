# Xác định trách nhiệm cập nhật sau khi dự án đã được tạo từ template

Project template giúp developer khởi tạo repository và dịch vụ mới từ một cấu trúc đã được chuẩn hóa. Template có thể tạo mã nguồn ban đầu, pipeline CI/CD, cấu hình runtime, kiểm tra bảo mật, tài liệu, metadata ownership và liên kết tới các năng lực của Internal Developer Platform (IDP). Tuy nhiên, khi dự án đã được tạo, công việc duy trì nó tiếp tục trong nhiều tháng hoặc nhiều năm. Dependency được nâng cấp, runtime thay đổi, policy được cập nhật, lỗ hổng mới xuất hiện và nhu cầu sản phẩm phát triển. Nếu không xác định ai chịu trách nhiệm cho từng phần sau thời điểm khởi tạo, repository dễ bị bỏ quên, template maintainer bị kéo vào hỗ trợ mọi ứng dụng hoặc application team không biết mình cần tiếp nhận những việc gì.

Vì vậy, một template tốt phải thiết kế cả quá trình bàn giao trách nhiệm. Template maintainer chịu trách nhiệm về chất lượng và vòng đời của template cùng cơ chế cập nhật do họ phát hành. Application team tiếp nhận quyền sở hữu mã nguồn và vận hành sản phẩm được tạo ra. Platform team duy trì các năng lực dùng chung như catalog, pipeline service, runtime và cơ chế self-service. Security hoặc control owner xác định và giám sát các yêu cầu bảo vệ thuộc phạm vi của họ. Các trách nhiệm có thể phối hợp, nhưng cần có owner rõ cho từng tài sản, quyết định và hành động cập nhật.

Bài viết trình bày cách phân định trách nhiệm sau khi sinh dự án, thiết kế handoff, quản lý thay đổi từ template gốc, xử lý drift và vulnerability, tổ chức quy trình cập nhật, cùng ví dụ vận hành một repository được tạo từ template của IDP.

## Vì sao cần xác định ownership sau khi tạo dự án?

Template chỉ tạo điểm bắt đầu. Nó không thể biết đầy đủ logic nghiệp vụ, mức độ quan trọng, dữ liệu thực tế, lịch phát hành hay quyết định kiến trúc mà application team sẽ đưa ra sau đó. Một repository được tạo thành công không có nghĩa là nó đã có owner vận hành, đã sẵn sàng production hoặc sẽ tự nhận mọi cập nhật từ template gốc.

Nếu ownership không rõ, một số vấn đề thường xuất hiện:

- **Không ai cập nhật dependency:** project giữ thư viện hoặc base image dễ bị tổn thương vì team nghĩ template maintainer sẽ lo.
- **Template maintainer bị gán trách nhiệm sai:** nhóm duy trì template nhận ticket cho lỗi nghiệp vụ hoặc cấu hình riêng của từng ứng dụng.
- **Thay đổi upstream không đến được project:** template được sửa nhưng repository đã tạo vẫn dùng phiên bản cũ.
- **Policy bị bỏ qua:** application team tùy biến pipeline và vô tình loại bỏ kiểm tra bắt buộc.
- **Catalog mất độ tin cậy:** owner, support channel hoặc lifecycle của service không được cập nhật khi team thay đổi.
- **Incident bị chậm xử lý:** không biết ai có quyền deploy, rollback, xoay secret hoặc liên hệ on-call.
- **Chi phí tăng âm thầm:** project tiếp tục chạy resource hoặc license mà không có người chịu trách nhiệm.

Định nghĩa ownership ngay từ lúc tạo project giúp mọi người biết ai tiếp nhận repository, ai duy trì nền tảng sinh ra nó và ai chịu trách nhiệm khi một thành phần thay đổi. Đây cũng là điều kiện để self-service thực sự hoàn tất: người dùng nhận được một project có thể tiếp tục phát triển và vận hành, không chỉ một thư mục mã nguồn.

## Phân biệt các loại ownership

Không nên gộp mọi trách nhiệm vào một khái niệm “owner”. Một dự án được tạo từ template thường có nhiều tài sản và lớp quản lý khác nhau.

| Loại ownership | Phạm vi | Ví dụ owner |
| --- | --- | --- |
| Template ownership | Template source, schema đầu vào, generator, scaffold và release của template | Platform product team hoặc template maintainer |
| Repository ownership | Mã nguồn, cấu hình riêng, pull request, review và release của ứng dụng | Application team |
| Service ownership | Chất lượng, SLO, roadmap, incident và vòng đời service | Team chịu trách nhiệm sản phẩm |
| Platform capability ownership | CI/CD service, catalog, runtime, cluster, secrets integration và API dùng chung | Platform team tương ứng |
| Security/control ownership | Policy, tiêu chuẩn kiểm soát, threat model và yêu cầu compliance | Security hoặc control owner |
| Resource ownership | Database, queue, bucket, namespace, cloud resource và ngân sách | Team được ghi nhận là resource owner; platform có thể vận hành control plane |
| Documentation ownership | Hướng dẫn sử dụng template, runbook nền tảng và tài liệu ứng dụng | Chia theo nội dung và phạm vi hỗ trợ |

Một team có thể đảm nhiệm nhiều vai trò, nhưng mỗi loại trách nhiệm cần được ghi nhận riêng. Ví dụ, platform team có thể vận hành Kubernetes cluster nhưng application team vẫn chịu trách nhiệm về manifest, resource request, health check và hành vi của workload. Security team có thể định nghĩa policy, trong khi application team phải sửa code hoặc dependency để đáp ứng policy đó.

### Ranh giới giữa template maintainer và application team

Template maintainer chịu trách nhiệm giữ template có thể tạo ra project hợp lệ và đáp ứng phạm vi hỗ trợ đã công bố. Họ thường quản lý:

- source của template, generator và schema tham số;
- cấu trúc repository ban đầu và các file được đánh dấu do template quản lý;
- phiên bản dependency hoặc action được đóng gói sẵn trong template;
- cấu hình pipeline mẫu và integration với platform API;
- tài liệu khởi tạo, hướng dẫn nâng cấp và compatibility matrix;
- kiểm thử template, release note, deprecation và hỗ trợ migration;
- thông báo về thay đổi nền tảng ảnh hưởng tới các project đã tạo.

Application team chịu trách nhiệm về project sau khi tiếp nhận, bao gồm:

- mã nguồn và logic nghiệp vụ được phát triển trong repository;
- dependency được thêm hoặc thay đổi riêng sau khi khởi tạo;
- cấu hình ứng dụng, biến môi trường và integration riêng;
- test, review, build, release và deploy của service;
- SLO, dashboard, alert, runbook và phản ứng incident theo support model;
- vulnerability remediation trong code và dependency thuộc phạm vi ứng dụng;
- metadata owner, tài liệu và lifecycle của service;
- chi phí, quota và resource được team sử dụng.

Ranh giới cụ thể cần được công bố. Nếu template tạo một file pipeline do platform team quản lý và cập nhật tự động, file đó có thể có ownership riêng. Nếu application team sao chép file và tùy biến, trách nhiệm thay đổi có thể chuyển sang team ứng dụng. Không nên giả định rằng mọi file được sinh ra đều sẽ tiếp tục được đồng bộ với template gốc.

## Thiết kế hợp đồng bàn giao khi tạo project

Một workflow tạo project nên kết thúc bằng một bước handoff có thể kiểm chứng. Handoff xác nhận project có owner, repository được bảo vệ, metadata đã đăng ký, các hướng dẫn vận hành được cung cấp và application team biết nghĩa vụ sau khởi tạo.

### Những thông tin cần được ghi nhận

Tối thiểu, project hoặc service record nên lưu:

| Trường | Mục đích |
| --- | --- |
| `repository_id` / `service_id` | Định danh ổn định để liên kết catalog, CI/CD và audit |
| `owner_team` | Team chịu trách nhiệm mã nguồn và service |
| `technical_contact` | Kênh liên hệ kỹ thuật hoặc nhóm hỗ trợ |
| `template_id` | Template đã dùng để khởi tạo |
| `template_version` | Phiên bản template tại thời điểm tạo |
| `template_source_revision` | Commit hoặc release của template dùng để sinh project |
| `created_by` và `created_at` | Người khởi tạo và thời điểm tạo |
| `support_model` | Phạm vi hỗ trợ của application team và platform team |
| `update_policy` | Cách nhận cập nhật từ template hoặc nền tảng |
| `criticality` và `data_classification` | Mức quan trọng và phân loại dữ liệu khi đã xác định |
| `lifecycle` | Trạng thái của service hoặc project |
| `runbook_url` và `documentation_url` | Nơi tìm hướng dẫn vận hành |

Ví dụ metadata minh họa:

```yaml
apiVersion: platform.example/v1
kind: ProjectRegistration
metadata:
  repository: payments/ledger-api
  serviceId: ledger-api
spec:
  ownerTeam: payments-platform
  technicalContact: team:payments-platform
  template:
    id: http-service
    version: "3.2.1"
    sourceRevision: "7f31c2a"
  createdBy: user:developer-123
  createdAt: "2026-12-01T09:00:00Z"
  updatePolicy: pull-request
  supportModel:
    application: code-and-service-operation
    platform: shared-pipeline-and-runtime
  lifecycle: development
  documentationUrl: https://docs.example.invalid/ledger-api
  runbookUrl: https://docs.example.invalid/ledger-api/runbook
```

Schema và tên trường thực tế phụ thuộc vào catalog của tổ chức. Không ghi token, secret hoặc thông tin xác thực vào metadata. `template_version` và `source_revision` cho biết project được tạo từ đâu; chúng không tự chứng minh rằng project vẫn đồng bộ với template hiện tại.

### Điều kiện để handoff hoàn tất

Một project chỉ nên được đánh dấu đã bàn giao khi các điều kiện bắt buộc được thỏa mãn:

- owner team tồn tại và có thể liên hệ;
- repository được tạo trong tổ chức hoặc namespace đúng;
- quyền admin/review/deploy được gán theo policy;
- CODEOWNERS hoặc cơ chế review tương đương được cấu hình;
- service được đăng ký trong catalog với owner và template provenance;
- pipeline tối thiểu chạy được và không chứa credential mẫu có thể sử dụng;
- tài liệu nêu rõ cách build, deploy, rollback và yêu cầu hỗ trợ;
- application team xác nhận tiếp nhận trách nhiệm;
- các việc còn thiếu được ghi thành task có owner và hạn xử lý.

Nếu một bước như production approval hoặc phân loại dữ liệu cần thực hiện sau, trạng thái project phải thể hiện rõ chưa sẵn sàng production. Không nên coi việc tạo repository thành công là bằng chứng mọi điều kiện vận hành đã hoàn tất.

### Luồng bàn giao

```mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal as Developer Portal
    participant Gen as Template Generator
    participant SCM as Source Control
    participant Catalog as Service Catalog
    participant Team as Application Team

    Dev->>Portal: Chọn template và khai báo owner
    Portal->>Gen: Gửi input đã validate
    Gen->>SCM: Tạo repository từ template version
    SCM-->>Gen: Repository URL và repository ID
    Gen->>Catalog: Đăng ký service và template provenance
    Gen-->>Portal: Repository, pipeline và handoff checklist
    Portal-->>Team: Gửi yêu cầu xác nhận ownership
    Team->>Portal: Xác nhận owner và support model
    Portal-->>Dev: Project đã bàn giao và các bước tiếp theo
```

Hệ thống có thể tự động tạo repository và đăng ký catalog, nhưng việc tiếp nhận trách nhiệm cần có tín hiệu xác nhận của team được chỉ định. Nếu team không tồn tại hoặc từ chối ownership, workflow nên dừng ở trạng thái cần xử lý, không gán mặc định cho người tạo project rồi coi đó là ownership dài hạn.

## Ma trận trách nhiệm sau khởi tạo

RACI giúp phân biệt người thực hiện (Responsible), người chịu trách nhiệm cuối cùng (Accountable), người cần tham vấn (Consulted) và người cần được thông báo (Informed). Một hoạt động chỉ nên có một Accountable rõ ràng, dù có nhiều nhóm cùng tham gia.

| Hoạt động | Application team | Template maintainer | Platform team | Security/control owner |
| --- | --- | --- | --- | --- |
| Duy trì source template và generator | I | A/R | C | C |
| Sửa logic nghiệp vụ trong project | A/R | I | I | C khi ảnh hưởng control |
| Nâng cấp dependency riêng của ứng dụng | A/R | I | C nếu dùng runtime chung | C theo mức rủi ro |
| Cập nhật template và phát hành version mới | C | A/R | C | C |
| Đưa thay đổi template vào repository hiện có | A/R cho việc chấp nhận và merge | R cho hướng dẫn/migration | C | C nếu thay đổi policy |
| Vận hành CI/CD service dùng chung | I | C | A/R | C |
| Sửa lỗi pipeline do cấu hình ứng dụng | A/R | C nếu liên quan scaffold | C | I |
| Duy trì runtime/cluster control plane | I | I | A/R | C |
| Duy trì cấu hình workload và SLO service | A/R | I | C | C |
| Định nghĩa policy bảo mật | R trong việc tuân thủ | C | C | A/R |
| Xử lý vulnerability trong code ứng dụng | A/R | C nếu có nguồn từ scaffold | C | C/giám sát |
| Cập nhật metadata owner và service lifecycle | A/R | I | C | I |
| Deprecate template | C | A/R | C | C |
| Retire service đã tạo từ template | A/R | I | C | C theo yêu cầu lưu trữ |

Ma trận này là ví dụ. Tổ chức cần điều chỉnh theo cơ cấu và support model thực tế. Nếu template maintainer cũng là platform team, có thể gộp vai trò trong tổ chức nhưng vẫn nên giữ ranh giới trách nhiệm ở cấp hoạt động.

## Quản lý cập nhật từ template gốc

Một điểm dễ hiểu nhầm là template đã được cập nhật thì mọi project được tạo trước đó cũng tự động thay đổi. Trong đa số hệ thống tạo repository từ template, quá trình khởi tạo sao chép nội dung tại một thời điểm. Sau đó, repository mới có lịch sử và thay đổi riêng. Cập nhật template source không đồng nghĩa với cập nhật các repository đã sinh ra.

Vì vậy, cần công bố rõ cơ chế update:

| Cơ chế | Cách hoạt động | Phù hợp khi |
| --- | --- | --- |
| Snapshot only | Project giữ nội dung tại thời điểm tạo; team tự cập nhật | Template chỉ tạo scaffold ban đầu, ít file dùng chung |
| Update pull request | Hệ thống phát PR đề xuất thay đổi từ upstream | Cần application team review và kiểm soát thay đổi |
| Managed files | Một số file được công cụ quản lý và cập nhật theo contract | Pipeline hoặc policy file cần đồng bộ có kiểm soát |
| Versioned module | Project tham chiếu package/action/module được version hóa | Muốn chia sẻ logic mà không sao chép toàn bộ code |
| Automated migration | Tool chuyển đổi project giữa schema/template version | Có migration xác định được và có thể kiểm thử |

Không có một cơ chế phù hợp cho mọi file. Code nghiệp vụ, cấu hình deployment và tài liệu do team ứng dụng sở hữu thường cần review như thay đổi thông thường. Một action hoặc reusable workflow được version hóa có thể được nâng cấp qua dependency update. Policy bắt buộc có thể được áp dụng tập trung ở server hoặc CI service để giảm nguy cơ bị sửa trong repository.

### Template version và provenance

Mỗi project nên lưu template ID, version và source revision tại thời điểm tạo. Điều này giúp xác định project được sinh từ phiên bản nào, hỗ trợ điều tra lỗi generator và chọn migration phù hợp.

Ví dụ release note của template có thể phân loại:

- **Patch:** sửa lỗi scaffold hoặc cập nhật an toàn, không đổi contract đầu vào.
- **Minor:** thêm tham số tùy chọn hoặc capability tương thích ngược.
- **Major:** đổi schema, cấu trúc file, runtime baseline hoặc hành vi yêu cầu migration.

Semantic versioning là một quy ước có thể áp dụng, nhưng quan trọng hơn là định nghĩa compatibility rõ. Nếu template `3.2.1` thêm trường tùy chọn có default an toàn, project hiện tại có thể không cần thay đổi. Nếu template `4.0.0` thay đổi cách cấu hình identity hoặc pipeline, application team cần nhận migration guide và kiểm thử trước khi merge.

### Phân loại thay đổi upstream

| Loại thay đổi | Ví dụ | Cách phân phối |
| --- | --- | --- |
| Security fix bắt buộc | Cập nhật action có lỗ hổng, loại bỏ base image nguy hiểm | Tạo PR ưu tiên cao, deadline theo severity; có thể áp dụng control tập trung |
| Platform compatibility | Đổi API endpoint hoặc runtime support window | Migration guide, compatibility window và PR theo nhóm project |
| Improvement tùy chọn | Thêm dashboard mẫu hoặc cải thiện README | Release note và PR tùy chọn |
| Breaking change | Đổi schema, pipeline interface hoặc cấu trúc cấu hình | Major version, migration tool, test và kế hoạch chuyển đổi |
| Deprecation | Ngừng hỗ trợ runtime hoặc template version cũ | Thông báo, thời hạn và lộ trình nâng cấp |

Không nên tự động ghi đè thay đổi của application team. Nếu generator phát PR, nó cần cho thấy diff, lý do, nguồn thay đổi và kiểm tra tương thích. Team ứng dụng review và merge theo quy trình của repository, trừ các control bắt buộc đã được thực thi tập trung theo policy.

## Trách nhiệm cập nhật theo từng lớp kỹ thuật

Để tránh khoảng trống, hãy liệt kê các lớp tài sản được tạo và chỉ rõ ai cập nhật chúng.

| Lớp | Ví dụ | Trách nhiệm thường gặp sau handoff |
| --- | --- | --- |
| Application source | Business logic, API handler, worker | Application team |
| Application dependencies | Framework, library, SDK | Application team; template maintainer cung cấp baseline ban đầu |
| Base image/runtime | Container base image, JDK, Node.js runtime | Platform/runtime owner công bố baseline; application team rebuild và kiểm thử workload |
| CI pipeline | Pipeline file, reusable workflow, runner | Chia theo file/contract; platform team duy trì service dùng chung, application team duy trì logic riêng |
| Security checks | Secret scan, SAST, image scan, policy gate | Security/control owner định nghĩa; platform tích hợp; application team sửa finding |
| Infrastructure configuration | IaC module, resource profile, deployment manifest | Platform team duy trì module dùng chung; application team sở hữu cấu hình resource của service |
| Secrets and identity | Workload identity, secret reference, rotation | Platform/security duy trì cơ chế; application team khai báo nhu cầu và bảo vệ cách sử dụng |
| Observability | Instrumentation, dashboard, alert, SLO | Platform cung cấp integration; application team định nghĩa tín hiệu và ngưỡng theo service |
| Documentation | Template guide, service README, runbook | Template maintainer sở hữu hướng dẫn template; application team sở hữu tài liệu ứng dụng và vận hành |
| Catalog metadata | Owner, lifecycle, links, dependencies | Application team cập nhật dữ liệu service; catalog service/platform team duy trì schema và đồng bộ |

Một lớp có thể có nhiều phần thuộc các owner khác nhau. Ví dụ, platform team duy trì reusable workflow nhưng application team quản lý file gọi workflow đó và tham số build riêng. Cần dùng contract, CODEOWNERS và tài liệu để thể hiện ranh giới, không dựa vào giả định truyền miệng.

## Thiết lập ownership ngay trong repository

Các dấu hiệu ownership cần hiện diện ở nơi developer và công cụ thường sử dụng. Một repository mới có thể chứa:

- `README.md`: mục đích service, owner, cách chạy local, test, build và deploy;
- `CODEOWNERS`: nhóm chịu trách nhiệm review các vùng mã nguồn;
- `catalog-info.yaml` hoặc metadata tương đương: tên, owner, lifecycle, template provenance và liên kết;
- `docs/` hoặc `runbooks/`: hướng dẫn vận hành và xử lý sự cố;
- `DEPENDENCY_UPDATE.md` hoặc cấu hình bot: quy tắc nâng cấp dependency;
- pipeline config: liên kết tới reusable workflow và phiên bản được hỗ trợ;
- file support hoặc service manifest: kênh hỗ trợ, criticality, SLO và escalation path.

Ví dụ CODEOWNERS minh họa:

```text
# Application source is owned by the service team
* @payments-platform

# Shared deployment interface requires platform review
/.platform/ @platform-engineering
/.github/workflows/deploy.yml @platform-engineering @payments-platform

# Security policy configuration requires security review
/.security/ @security-engineering
```

CODEOWNERS chỉ giúp định tuyến review trong hệ thống quản lý mã nguồn. Nó không tự thay thế quyền repository, authorization của production, trách nhiệm on-call hoặc quy trình phê duyệt policy. Quyền thực tế cần được cấu hình ở các hệ thống tương ứng.

### README cần nói rõ điều gì thuộc về ai?

README được sinh từ template nên có thể bắt đầu bằng một phần ownership rõ ràng:

```markdown
# Ledger API

Owner: payments-platform
Support: #team-payments-platform
Template: http-service@3.2.1

## Responsibilities
- Application team: source code, dependencies, service SLO, deployment config.
- Platform team: shared runtime, CI runners, platform APIs and reusable workflows.
- Security: policy definitions and control guidance.

## Operations
- Runbook: ./docs/runbook.md
- Dashboard: <service-dashboard-link>
- On-call: <team-on-call-reference>
```

Các placeholder phải được thay bằng giá trị hợp lệ trong quá trình tạo project. Không để liên kết giả hoặc owner mặc định chung chung tồn tại trong service production.

## Cập nhật dependency, runtime và security finding

Application team cần có quy trình cập nhật chủ động. Việc project được tạo từ template có dependency mới nhất tại thời điểm đó không đảm bảo các dependency sẽ an toàn mãi mãi.

### Dependency của ứng dụng

Application team thường chịu trách nhiệm:

- theo dõi advisory của thư viện và framework được sử dụng;
- bật bot tạo pull request nâng cấp dependency phù hợp;
- chạy unit, integration, contract và regression tests;
- đánh giá breaking change và cập nhật code;
- loại bỏ dependency không còn được dùng;
- lưu lại lý do và thời hạn nếu cần trì hoãn bản vá.

Template maintainer có thể cập nhật version mặc định cho project mới và phát hành PR nâng cấp cho project hiện có nếu cơ chế đã được công bố. Tuy nhiên, application team vẫn cần kiểm thử ảnh hưởng tới logic nghiệp vụ và quyết định merge, trừ trường hợp tổ chức có quy trình remediation bắt buộc được quản lý riêng.

### Base image và runtime

Platform/runtime owner công bố các phiên bản runtime được hỗ trợ, base image đã kiểm tra, thời điểm kết thúc hỗ trợ và lộ trình nâng cấp. Application team chịu trách nhiệm rebuild, kiểm thử và triển khai service theo thời hạn phù hợp.

Nếu runtime đã hết hỗ trợ, platform team cần thông báo rõ ngày kết thúc, phiên bản thay thế và mức độ ảnh hưởng. Không nên chỉ đổi tag base image trong template rồi giả định tất cả repository cũ đã được cập nhật.

### Vulnerability và thời hạn khắc phục

Một vulnerability cần có owner xử lý dựa trên vị trí phát sinh:

| Nguồn finding | Owner khắc phục chính | Phối hợp |
| --- | --- | --- |
| Business dependency hoặc code ứng dụng | Application team | Security hỗ trợ severity và deadline |
| Scaffold chứa dependency lỗi ở template mới | Template maintainer sửa source và phát hành update | Application team áp dụng PR vào project hiện có |
| Shared runner, reusable workflow hoặc platform API | Platform team | Security đánh giá mức ảnh hưởng |
| Policy hoặc control definition | Security/control owner | Platform tích hợp; application team xử lý vi phạm |
| Base image hoặc managed runtime | Runtime/platform owner phát hành bản an toàn | Application team rebuild và deploy |

Thời hạn remediation cần dựa trên severity, exploitability, exposure và policy tổ chức. Một finding xuất hiện trong project không tự động có nghĩa template maintainer chịu trách nhiệm; cần truy ngược nguồn thành phần và provenance để xác định owner.

## Quản lý drift giữa project và template

Drift là khác biệt tích lũy giữa project đã tạo và phiên bản template hoặc baseline hiện được hỗ trợ. Drift có thể xuất hiện vì application team thay đổi file, template được nâng cấp hoặc platform thay đổi API và policy.

Không phải mọi drift đều xấu. Code nghiệp vụ và cấu hình riêng là lý do project tồn tại. Cần phân biệt:

- **Expected customization:** khác biệt có chủ đích do application team sở hữu.
- **Upstream update pending:** thay đổi mới của template chưa được project tiếp nhận.
- **Managed configuration drift:** file hoặc cấu hình do platform quản lý đã lệch khỏi baseline.
- **Policy drift:** project không còn đáp ứng guardrail bắt buộc.
- **Unknown drift:** khác biệt chưa có owner hoặc lý do được ghi nhận.

### Theo dõi nguồn gốc và trạng thái đồng bộ

Catalog hoặc repository metadata nên cho biết template version, thời điểm kiểm tra update gần nhất, PR upstream đang mở và các control đang lệch. Công cụ không nên chỉ so sánh toàn bộ file theo byte vì nhiều khác biệt là tùy biến hợp lệ. Cần biết file nào do template quản lý, file nào là extension point và file nào thuộc application team.

Một cách đơn giản là phân loại file:

| Phân loại | Ví dụ | Cách xử lý update |
| --- | --- | --- |
| Template-owned | Generator metadata, scaffold config chưa được tùy biến | Có thể tạo PR cập nhật tự động sau kiểm thử |
| Platform-managed | Reusable workflow reference, policy bundle | Quản lý tập trung hoặc PR có owner review |
| Application-owned | Business source, domain config, tests | Không ghi đè; chỉ đề xuất thay đổi khi có lý do |
| Extension-owned | Hook hoặc plugin theo contract | Cập nhật theo compatibility contract và test |

Việc phân loại nên được ghi trong tài liệu hoặc manifest. Nếu không, một bot update có thể ghi đè logic riêng hoặc bỏ qua một file cần security fix.

### Tạo pull request cập nhật an toàn

Một PR từ template maintainer nên chứa:

- template ID, phiên bản nguồn và phiên bản đích;
- danh sách file thay đổi và lý do;
- mức độ tương thích và breaking change nếu có;
- vulnerability hoặc policy finding liên quan;
- migration instruction và cách rollback;
- test đã chạy và kết quả;
- owner cần review và deadline nếu là bản vá bắt buộc.

Không nên merge tự động các thay đổi có thể ảnh hưởng tới behavior ứng dụng hoặc production mà không có policy cho phép. Có thể tự động merge các thay đổi nhỏ, đã kiểm chứng, trên file template-owned nếu team đã opt-in và có rollback phù hợp.

## Vòng đời trách nhiệm sau khi tạo project

Ownership có thể thay đổi theo thời gian. Team có thể đổi tên, service chuyển sang nhóm khác, repository được archive hoặc application được thay thế. Vì vậy, handoff không phải một sự kiện duy nhất; metadata và quyền cần được rà soát định kỳ.

Một vòng đời điển hình:

```mermaid
stateDiagram-v2
    [*] --> Generated
    Generated --> HandoffPending
    HandoffPending --> Owned: team accepts
    HandoffPending --> NeedsAssignment: owner missing or rejects
    NeedsAssignment --> HandoffPending: assign new owner
    Owned --> Maintained: normal development and operations
    Maintained --> OwnershipTransfer: team changes
    OwnershipTransfer --> Maintained: new owner accepts
    Maintained --> Deprecated: service retirement planned
    Deprecated --> Archived: workload stopped and retention satisfied
    Archived --> [*]
```

Các mốc cần xem xét:

- **Generated:** template generator đã tạo repository và metadata provenance.
- **Handoff pending:** application team được thông báo và cần xác nhận owner, support model.
- **Owned:** repository, catalog, quyền review và tài liệu có owner hợp lệ.
- **Maintained:** application team thực hiện cập nhật, release và vận hành định kỳ.
- **Ownership transfer:** team cũ bàn giao code, quyền, on-call, runbook, chi phí và exception cho team mới.
- **Deprecated/Archived:** service dừng phát triển hoặc vận hành; owner xử lý dependency, dữ liệu, resource và retention.

Khi chuyển ownership, không chỉ thay một trường `ownerTeam`. Cần xác nhận team mới có quyền repository, quyền deploy, quyền xem log, truy cập secret, on-call, ngân sách và khả năng tiếp nhận incident. Team cũ chỉ nên được gỡ khỏi quyền sau khi handoff hoàn tất.

## Ví dụ: project ledger-api được tạo từ template

Một developer của team `payments-platform` tạo `ledger-api` từ template `http-service@3.2.1`. Generator tạo repository, pipeline, README, CODEOWNERS, catalog metadata và liên kết tới reusable workflow của platform.

### Tại thời điểm tạo

1. Developer chọn owner team và khai báo tên service, runtime, environment.
2. Portal kiểm tra team tồn tại, người tạo có quyền tạo project và các tham số hợp lệ.
3. Generator tạo repository và ghi lại template version cùng source revision.
4. Catalog đăng ký service ở lifecycle phù hợp, ban đầu có thể là `development`.
5. CODEOWNERS, branch protection, pipeline và tài liệu được cấu hình.
6. Application team nhận thông báo handoff và xác nhận owner, support channel, runbook và trách nhiệm vận hành.
7. Workflow chỉ đánh dấu project đã bàn giao khi các điều kiện bắt buộc hoàn tất.

### Sau khi project hoạt động

- Application team nâng cấp Spring dependency, sửa code, duy trì test, cấu hình SLO và xử lý vulnerability trong dependency của service.
- Template maintainer phát hành `http-service@3.3.0`, bổ sung kiểm tra cấu hình và sửa một lỗi trong scaffold. Công cụ tạo PR cho project đang dùng phiên bản cũ.
- Platform team nâng cấp reusable workflow và runner service. Project tiếp nhận thay đổi theo contract của workflow.
- Security team cập nhật policy về secret scanning. Policy được thực thi trong pipeline dùng chung; application team xử lý finding nếu code hoặc repository vi phạm.
- Catalog đồng bộ owner, repository link, lifecycle và template provenance. Application team cập nhật metadata khi service chuyển sang production hoặc thay đổi owner.

Nếu PR từ template thay đổi file pipeline có ảnh hưởng tới cách deploy production, application team cần review và chạy test trước khi merge. Nếu thay đổi là bản vá bảo mật khẩn cấp, policy tổ chức có thể đặt deadline và quy trình escalation. Template maintainer chịu trách nhiệm phát hành bản sửa và hướng dẫn; application team chịu trách nhiệm áp dụng vào service, trừ khi phần đó được quản lý tập trung.

## Đo lường chất lượng ownership và cập nhật

Để biết cơ chế handoff có hoạt động, platform team cần đo cả mức độ rõ ràng của ownership và khả năng các project nhận cập nhật.

| Chỉ số | Ý nghĩa | Câu hỏi quản trị |
| --- | --- | --- |
| Owner coverage | Tỷ lệ project có owner team hợp lệ | Có project nào không ai chịu trách nhiệm không? |
| Handoff completion | Tỷ lệ project hoàn tất xác nhận ownership | Developer có tiếp nhận nghĩa vụ sau khi tạo không? |
| Time to ownership | Thời gian từ generated tới owner accepted | Có điểm nghẽn trong bàn giao không? |
| Template provenance coverage | Tỷ lệ project lưu template ID/version/revision | Có truy được nguồn gốc project không? |
| Update adoption | Tỷ lệ project áp dụng upstream update theo deadline | Các bản sửa quan trọng có tới được project hiện có không? |
| Vulnerability remediation time | Thời gian từ finding tới khi khắc phục | Owner có xử lý đúng hạn không? |
| Managed drift | Số hoặc tỷ lệ project lệch managed baseline | Có cấu hình nền tảng nào bị trôi không? |
| Overdue update | PR cập nhật quá hạn hoặc chưa được xử lý | Có project đang tích lũy rủi ro không? |
| Ownership transfer completion | Tỷ lệ chuyển owner có đủ quyền và support handoff | Team mới có thể vận hành ngay không? |
| Orphaned project | Project không có owner hoặc owner không còn tồn tại | Có tài sản bị bỏ quên cần xử lý không? |

Các chỉ số cần có định nghĩa và phạm vi. Ví dụ, `update adoption` chỉ nên tính những project đủ điều kiện nhận thay đổi, không tính project đã retired hoặc đã pin version có lý do được chấp nhận. Tỷ lệ owner coverage cao cũng chưa đủ nếu owner không có quyền truy cập hoặc không biết mình chịu trách nhiệm.

Không nên dùng số lượng PR update làm thước đo duy nhất. Nhiều PR có thể phản ánh template thay đổi quá thường xuyên hoặc update automation tạo quá nhiều nhiễu. Cần xem tỷ lệ merge, thời gian xử lý, lỗi sau update và phản hồi của application team.

## Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Cho rằng template maintainer sở hữu mọi project được sinh ra | Không có application owner thực sự; platform team bị quá tải | Bắt buộc xác nhận owner trong handoff |
| Không lưu template version và source revision | Khó truy nguồn lỗi và xác định migration | Ghi provenance vào repository và catalog |
| Nghĩ cập nhật template tự sửa project cũ | Project tiếp tục dùng scaffold hoặc dependency lỗi thời | Công bố update mechanism và tạo PR/migration rõ ràng |
| Bot ghi đè file đã tùy biến | Mất logic ứng dụng hoặc cấu hình riêng | Phân loại file ownership, dùng diff và review |
| Không phân biệt shared workflow với pipeline riêng | Trách nhiệm sửa lỗi bị đùn đẩy | Xác định contract và owner cho từng lớp |
| Không có CODEOWNERS hoặc support contact | PR và incident không tới đúng người | Sinh ownership metadata và xác minh khi handoff |
| Security chỉ gửi finding mà không có remediation owner | Lỗ hổng tồn tại lâu | Gắn finding với source component và owner cụ thể |
| Không chuyển quyền khi đổi team | Team mới không thể deploy hoặc xử lý incident | Dùng checklist transfer bao gồm code, access, on-call và cost |
| Để project không owner tiếp tục hoạt động | Rủi ro vận hành và chi phí không kiểm soát | Phát hiện orphan và quy trình reassignment/retirement |
| Chỉ đo template adoption | Không biết project có được duy trì tốt sau khởi tạo không | Đo handoff, update adoption, drift và remediation |

## Checklist trách nhiệm sau khi sinh project

Trước khi đóng workflow tạo project, hãy xác nhận:

- owner team và technical contact đã được xác minh;
- application team đã chấp nhận repository và service ownership;
- template ID, version và source revision được lưu lại;
- repository permission, CODEOWNERS và branch protection phù hợp;
- ranh giới giữa application-owned, template-owned và platform-managed được tài liệu hóa;
- README, runbook, support channel và dashboard có liên kết hợp lệ;
- cơ chế cập nhật template và reusable workflow được công bố;
- dependency, base image và runtime có owner cùng quy trình patch;
- policy/security finding có người xử lý và deadline phù hợp;
- catalog metadata có nguồn chuẩn và owner cập nhật;
- quy trình transfer, deprecation và archive có trách nhiệm rõ;
- dashboard theo dõi owner coverage, handoff và update adoption.

Template tạo ra một dự án có thể bắt đầu nhanh; ownership rõ ràng giúp dự án tiếp tục an toàn và bền vững. Khi application team, template maintainer, platform team và control owner hiểu đúng phần việc của mình, các cập nhật có thể đi tới repository hiện có mà không ghi đè thay đổi riêng hoặc tạo khoảng trống trách nhiệm. Đó là điều kiện để project template trở thành một năng lực sản phẩm được duy trì xuyên suốt vòng đời ứng dụng trong Internal Developer Platform.
