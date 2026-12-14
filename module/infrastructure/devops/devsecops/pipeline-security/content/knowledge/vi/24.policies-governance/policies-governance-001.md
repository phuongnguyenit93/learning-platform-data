# Phân định trách nhiệm giữa đội phát triển, nền tảng, vận hành và bảo mật

Bảo vệ pipeline CI/CD là trách nhiệm xuyên suốt nhiều đội. Đội phát triển sở hữu source code, build definition và chất lượng thay đổi; đội nền tảng vận hành runner, identity integration, registry và dịch vụ CI; đội vận hành chịu trách nhiệm về độ ổn định, cấu hình môi trường và hoạt động triển khai; đội bảo mật xác định policy, đánh giá rủi ro và xác minh các kiểm soát. Nếu ranh giới trách nhiệm không rõ, một kiểm soát quan trọng có thể không có owner, nhiều đội có thể giả định đội khác đang xử lý, hoặc một đội có thể tự thay đổi và tự phê duyệt hành động vượt quyền.

Phân định trách nhiệm không có nghĩa chia pipeline thành các phần độc lập. Các đội cùng chịu trách nhiệm về kết quả bảo mật, nhưng mỗi hoạt động cần có người chịu trách nhiệm cuối cùng, người thực hiện, bên cần tham vấn và bên cần được thông báo. Mô hình RACI giúp làm rõ vai trò; ma trận quyền quyết định xác định ai được phê duyệt ngoại lệ, thay đổi policy hoặc triển khai đặc quyền; cơ chế escalation xác định cách xử lý khi các đội bất đồng hoặc sự cố vượt phạm vi một nhóm.

Bài học này hướng dẫn thiết kế mô hình trách nhiệm cho pipeline CI/CD, từ source và workflow đến runner, dependency, secret, artifact, security gate và production deployment. Nội dung tập trung vào ranh giới giữa đội phát triển, nền tảng, vận hành và bảo mật; phân biệt ownership với quyền thực thi; áp dụng separation of duties; quản lý rủi ro và ngoại lệ; xây dựng RACI, quy trình bàn giao, audit và review định kỳ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao ownership và quyền quyết định cần được xác định rõ trong pipeline security.
- Phân biệt Responsible, Accountable, Consulted và Informed trong mô hình RACI.
- Xác định vai trò của đội phát triển, nền tảng, vận hành, bảo mật và service owner.
- Phân định quyền sửa đổi, vận hành, phê duyệt và kiểm toán.
- Thiết kế separation of duties cho source change, release, policy và production deployment.
- Xây dựng RACI theo từng hoạt động và trust boundary của CI/CD.
- Xử lý trách nhiệm chung khi dùng dịch vụ nền tảng, nhà cung cấp hoặc shared runner.
- Quy định quyền chấp nhận rủi ro, waiver, break-glass và escalation.
- Liên kết trách nhiệm với bằng chứng, audit log, KPI/KRI và action item.
- Rà soát mô hình khi kiến trúc, đội ngũ hoặc quy trình thay đổi.

## 1. Vì sao cần phân định trách nhiệm

### Trách nhiệm mơ hồ tạo ra khoảng trống kiểm soát

Một pipeline có thể gồm hàng chục workflow và dịch vụ. Khi có sự cố hoặc thay đổi rủi ro, các câu hỏi thường gặp là:

- Ai chịu trách nhiệm khóa runner bị nghi compromise?
- Ai sở hữu policy cấp workload identity?
- Ai quyết định một vulnerability có thể được waiver?
- Ai bảo đảm release artifact không bị ghi đè?
- Ai phê duyệt deployment production?
- Ai xác minh digest được scan là digest runtime đang chạy?
- Ai cập nhật threat model sau incident?
- Ai chịu trách nhiệm khi dịch vụ CI dùng chung bị outage?

Nếu câu trả lời là “đội CI”, “đội security” hoặc “đội ứng dụng” mà không có role cụ thể, công việc có thể bị trì hoãn hoặc thực hiện bởi người không có thẩm quyền. Rủi ro tăng khi một nhóm chịu trách nhiệm vận hành công cụ nhưng không sở hữu policy, hoặc một nhóm sở hữu ứng dụng nhưng không có quyền kiểm soát runner và registry.

### Shared outcome, explicit ownership

Bảo mật pipeline là kết quả chung. Tuy nhiên, từng hoạt động cần có một owner cuối cùng chịu trách nhiệm rằng hoạt động được hoàn tất và có bằng chứng.

Ví dụ:

- Đội phát triển chịu trách nhiệm về source, dependency khai báo và build definition của service.
- Đội nền tảng chịu trách nhiệm về runner platform, CI control plane, registry service và identity integration do nền tảng cung cấp.
- Đội vận hành chịu trách nhiệm về môi trường đích, rollout, health và vận hành sau triển khai.
- Đội bảo mật chịu trách nhiệm về security policy, risk framework, threat review và xác minh độc lập.
- Service owner chịu trách nhiệm tổng thể về rủi ro và kết quả của service, kể cả khi kiểm soát được cung cấp bởi đội khác.

Không chuyển toàn bộ trách nhiệm bảo mật cho đội security. Đội security định nghĩa và tư vấn policy, nhưng đội sở hữu hệ thống vẫn phải triển khai, vận hành và duy trì kiểm soát trong phạm vi của mình.

### Phân định trách nhiệm giúp giảm quyền quá rộng

Khi quyền và ownership rõ ràng, có thể giới hạn:

- Ai được sửa workflow và ai được duyệt thay đổi workflow.
- Ai được cấu hình runner và ai được truy cập workload đang chạy.
- Ai được cấp secret và ai được sử dụng secret.
- Ai được push artifact và ai được promote artifact.
- Ai được thay đổi security gate và ai được chấp nhận waiver.
- Ai được cấp quyền production và ai thực thi deployment.

Một principal không nên có toàn bộ quyền chỉ vì các nhóm chưa thống nhất ai sẽ thực hiện từng bước.

## 2. Nguyên tắc thiết kế mô hình trách nhiệm

### Một hoạt động có một Accountable rõ ràng

Trong RACI, mỗi hoạt động nên có một role Accountable (A) duy nhất, chịu trách nhiệm cuối cùng về kết quả. Có thể có nhiều Responsible (R) cùng thực hiện, nhưng không nên để nhiều nhóm cùng được ghi là A cho cùng một quyết định nếu không có cơ chế phân xử rõ.

Nếu trách nhiệm cần chia theo domain, tách hoạt động thành các quyết định nhỏ hơn. Ví dụ, “phát hành service” có thể tách thành:

- Xác nhận source và build candidate.
- Xác minh security evidence.
- Phê duyệt release.
- Thực hiện promotion.
- Phê duyệt production deployment.
- Thực hiện rollout và xác nhận health.

Mỗi hoạt động có owner và quyền quyết định riêng.

### Ownership đi cùng khả năng kiểm soát

Không giao trách nhiệm cho một đội nếu đội đó không có quyền hoặc nguồn lực để thực hiện. Nếu đội phát triển chịu trách nhiệm bảo vệ workflow nhưng không được quyền cấu hình required review, branch protection hoặc identity claims, cần xác định control owner ở nền tảng và service owner chịu trách nhiệm đảm bảo cấu hình được áp dụng.

Mô hình nên ghi rõ:

- Người chịu trách nhiệm về kết quả.
- Người có quyền thay đổi cấu hình.
- Người phê duyệt thay đổi nhạy cảm.
- Người vận hành và phản ứng khi lỗi.
- Người kiểm tra độc lập.
- Cơ chế phối hợp nếu các quyền nằm ở nhiều hệ thống.

### Least privilege và separation of duties

Trách nhiệm không đồng nghĩa với quyền admin. Mỗi role chỉ nhận quyền cần thiết:

- Developer có thể sửa source và workflow trong phạm vi repository.
- Platform operator quản lý runner/registry nhưng không mặc nhiên có quyền phê duyệt release của mọi service.
- Security reviewer có thể xác minh policy nhưng không nhất thiết có quyền deploy.
- Production operator có quyền thực thi rollout đã duyệt nhưng không tự sửa artifact đã ký.
- Risk owner có thể chấp nhận residual risk trong thẩm quyền, nhưng không được sửa evidence.

### Quyền quyết định phải có giới hạn

Với mỗi loại quyết định, xác định:

- Scope: repository, service, environment hoặc toàn tổ chức.
- Risk level: thông thường, cao, critical hoặc emergency.
- Required approver: role nào được phép.
- Evidence: thông tin cần có trước khi quyết định.
- Validity: thời hạn, release hoặc change request được bao phủ.
- Escalation: ai giải quyết nếu không thống nhất.

Không dùng một quyền approve chung cho mọi loại thay đổi.

## 3. Các vai trò chính trong pipeline CI/CD

### Đội phát triển (Development)

Đội phát triển sở hữu logic ứng dụng và các thay đổi do repository của service tạo ra. Trách nhiệm điển hình:

- Bảo vệ source code, branch, pull request và code review.
- Duy trì build/test definition trong repository.
- Pin dependency, action, plugin và base image theo policy.
- Không đưa secret vào source, image layer, log hoặc artifact.
- Khắc phục finding trong code và dependency.
- Cung cấp SBOM, build metadata và release notes khi quy trình yêu cầu.
- Đảm bảo test gắn với đúng commit/artifact.
- Duy trì deployment configuration thuộc service.
- Phối hợp với security và platform khi thay đổi trust boundary.
- Cung cấp owner trực khi release hoặc incident.

Đội phát triển không tự quyết định ngoại lệ policy production nếu không có risk authority. Việc có quyền merge code cũng không mặc nhiên cấp quyền publish hoặc deploy production.

### Đội nền tảng (Platform/CI Platform)

Đội nền tảng cung cấp và vận hành dịch vụ dùng chung để pipeline chạy an toàn:

- CI orchestrator, runner fleet và runner image.
- Runner isolation, ephemeral lifecycle và network boundary.
- Identity federation, workload identity integration và token broker.
- Artifact registry, package proxy và cache service.
- Signing/provenance infrastructure nếu thuộc platform.
- Secret integration và secure variable delivery.
- Logging, audit pipeline và telemetry.
- Platform policy enforcement và service availability.
- Backup, recovery, capacity và patching cho dịch vụ nền tảng.

Đội nền tảng chịu trách nhiệm cho control plane và cấu hình dùng chung thuộc quyền quản lý của mình. Đội này không nên thay đổi policy nghiệp vụ của service hoặc chấp nhận rủi ro thay cho service owner.

### Đội vận hành (Operations/SRE/Release Operations)

Đội vận hành chịu trách nhiệm về môi trường và hoạt động triển khai:

- Quản lý environment, cluster/account, namespace và deployment target.
- Duy trì rollout, rollback, health check và operational runbook.
- Xác minh change window, maintenance window và readiness.
- Giám sát runtime, availability và drift.
- Quản lý incident response trong phạm vi vận hành.
- Kiểm tra deployment record và runtime artifact digest.
- Phối hợp cấp quyền production theo cơ chế JIT.
- Đảm bảo thay đổi thực tế khớp change-set đã phê duyệt.
- Quản lý backup/restore và tác động của migration theo domain.

Đội vận hành không được bỏ qua security gate chỉ để đạt mục tiêu availability. Khi có emergency, dùng break-glass đã được định nghĩa và ghi audit.

### Đội bảo mật (Security/Product Security/DevSecOps)

Đội bảo mật định nghĩa yêu cầu và giúp xác minh rủi ro:

- Duy trì security baseline và policy cho pipeline.
- Xây dựng threat model và review thay đổi trust boundary.
- Xác định required security gate và severity threshold.
- Hướng dẫn SAST/SCA/secret/container/IaC scanning.
- Xác minh provenance, signature, SBOM và supply-chain controls.
- Review quyền đặc quyền, identity và exception.
- Tư vấn incident response và điều tra compromise.
- Đánh giá residual risk và đề xuất remediation.
- Kiểm tra độc lập việc thực thi control.
- Theo dõi trend, policy drift và action item.

Đội bảo mật không thay thế trách nhiệm của đội phát triển, platform hoặc operations. Security có thể xác định điều kiện bắt buộc và quyền chấp nhận rủi ro theo governance, nhưng control phải được owner của hệ thống triển khai và vận hành.

### Service owner và product owner

Service owner chịu trách nhiệm tổng thể về service, gồm risk, reliability, release readiness và phối hợp các đội. Product owner có thể chịu trách nhiệm về ưu tiên nghiệp vụ và chấp nhận tác động sản phẩm, nhưng không mặc nhiên có quyền chấp nhận rủi ro bảo mật vượt authority.

Cần chỉ định rõ ai là:

- Service accountable owner.
- Technical owner.
- Operational owner/on-call.
- Security contact.
- Release approver.
- Risk acceptance authority.

Không để các vai trò này chỉ tồn tại trong sơ đồ tổ chức mà không có người thay thế khi vắng mặt.

### Risk owner, approver và incident commander

Các vai trò này có quyền quyết định khác nhau:

- **Risk owner:** chấp nhận residual risk trong giới hạn được ủy quyền.
- **Approver:** phê duyệt một thay đổi hoặc release cụ thể.
- **Incident commander:** điều phối ứng phó trong incident và đưa ra quyết định khẩn cấp theo incident authority.
- **Control owner:** bảo đảm một kiểm soát được thiết kế, vận hành và có bằng chứng.
- **Auditor/reviewer:** đánh giá độc lập, không tự sửa evidence hoặc control đang được kiểm tra.

Một cá nhân có thể giữ nhiều vai trò ở tổ chức nhỏ, nhưng với hành động nhạy cảm cần giữ separation of duties phù hợp.

## 4. RACI và cách sử dụng

### Bốn loại trách nhiệm

| Ký hiệu | Vai trò | Ý nghĩa |
|---|---|---|
| R — Responsible | Người thực hiện | Làm công việc hoặc vận hành quy trình |
| A — Accountable | Người chịu trách nhiệm cuối | Chịu trách nhiệm về kết quả và quyết định |
| C — Consulted | Bên tham vấn | Cung cấp chuyên môn hoặc đánh giá trước quyết định |
| I — Informed | Bên được thông báo | Nhận thông tin sau hoặc trong quá trình thực hiện |

RACI không phải danh sách người được cấp quyền trong hệ thống. Một người có thể là R nhưng không có quyền approve; một người là C không có quyền veto trừ khi policy quy định. Quyền kỹ thuật phải được enforcement riêng bằng IAM, branch protection, registry ACL, approval service và deployment control.

### Quy tắc lập RACI

- Mỗi hoạt động có một A duy nhất.
- Có ít nhất một R cho hoạt động cần thực hiện.
- C chỉ dành cho bên cần tham vấn trước quyết định; tránh biến mọi đội thành C.
- I nhận thông tin nhưng không phải chờ phê duyệt.
- RACI mô tả hoạt động cụ thể, không chỉ tên quy trình rộng.
- Phân biệt owner của control với owner của service.
- Khi A không có quyền thực hiện hoặc cấp nguồn lực, cần escalation.
- Ghi role thay vì tên cá nhân để mô hình bền vững khi nhân sự thay đổi.
- Có primary và backup owner cho hoạt động critical.
- Review RACI khi có thay đổi kiến trúc, tổ chức hoặc vendor.

### Ví dụ RACI tổng quát

Các cột: DEV = đội phát triển; PLAT = đội nền tảng; OPS = đội vận hành; SEC = đội bảo mật; SVC = service owner.

| Hoạt động | DEV | PLAT | OPS | SEC | SVC |
|---|---|---|---|---|---|
| Bảo vệ source và review code | R | C | I | C | A |
| Duy trì workflow của service | R | C | I | C | A |
| Vận hành runner platform | C | A/R | I | C | I |
| Cấu hình runner trust tier | C | R | I | A | I |
| Pin dependency của service | R | C | I | C | A |
| Vận hành dependency proxy | I | A/R | I | C | I |
| Quản lý secret của service | R | R* | C | C | A |
| Vận hành secret broker dùng chung | I | A/R | C | C | I |
| Định nghĩa security baseline | C | C | C | A/R | I |
| Khắc phục finding trong code | A/R | C | I | C | I |
| Quản lý artifact registry service | I | A/R | C | C | I |
| Publish artifact của service | R | C | I | C | A |
| Phê duyệt release thông thường | C | I | C | C | A/R |
| Vận hành production environment | I | C | A/R | C | I |
| Phê duyệt deployment production | C | I | R | C | A |
| Xác minh security gate | R | R | C | A | I |
| Chấp nhận security risk | C | I | C | R/C | A* |
| Điều phối incident | C | R | R | R | A* |
| Cập nhật threat model | C | C | C | R | A |

`*` Vai trò A cần được ánh xạ đến authority thực tế. Risk acceptance có thể thuộc risk owner được ủy quyền, không mặc định là service owner. Incident commander có thể là A trong giai đoạn incident theo incident command policy. Secret management cần tách owner của secret value, secret platform và quyền sử dụng.

Bảng là ví dụ khởi tạo, không phải RACI bắt buộc cho mọi tổ chức. Trước khi áp dụng, cần thay role bằng mô hình tổ chức thực tế, kiểm tra một A duy nhất cho từng hoạt động và xác định rõ quyền approve/revoke.

## 5. Phân định ownership theo vòng đời CI/CD

### Source và workflow

| Hoạt động | Ownership chính | Phối hợp |
|---|---|---|
| Source code và code review | Đội phát triển | Security tư vấn rule; service owner accountable |
| Branch protection và repository policy | Repo/service owner hoặc platform theo mô hình quản lý | Security định nghĩa baseline |
| Workflow definition của service | Đội phát triển | Platform cung cấp reusable workflow; security review trust boundary |
| Reusable workflow/action dùng chung | Đội nền tảng hoặc owner của shared component | Security review; consumer team pin version |
| Third-party action approval | Platform/security theo policy | Development đánh giá nhu cầu |
| Workflow permission scope | Workflow owner | Platform enforce token claims; security review |

Đội phát triển chịu trách nhiệm về logic workflow mà họ đưa vào repository. Đội nền tảng chịu trách nhiệm về cơ chế thực thi và control plane. Security xác định yêu cầu tối thiểu và kiểm tra đường cấp quyền.

### Runner và execution environment

- Platform sở hữu runner fleet, image baseline, patching, ephemeral lifecycle và isolation.
- Development chịu trách nhiệm script/build command và không đưa mã độc hoặc thao tác ngoài mục đích vào job.
- Operations phối hợp network route và yêu cầu môi trường nếu runner truy cập hệ thống vận hành.
- Security xác định trust tier, hardening baseline, isolation requirement và test.
- Service owner chấp nhận residual risk trong phạm vi authority.

Nếu runner do vendor quản lý, platform vẫn cần xác định shared responsibility, contract, evidence và cách phản ứng khi vendor incident.

### Dependency, cache và artifact

- Development pin dependency và xử lý vulnerability trong dependency của ứng dụng.
- Platform vận hành proxy, registry, cache và permission boundary.
- Security định nghĩa nguồn được phép, scan policy, provenance và immutable release requirement.
- Operations xác minh digest thực tế trong deployment và giữ deployment inventory.
- Service owner chịu trách nhiệm release risk và lifecycle của artifact.

Không giao việc “quản lý dependency” chung chung cho platform nếu chỉ đội phát triển mới biết dependency nào được ứng dụng sử dụng. Không giao toàn bộ registry security cho development nếu ACL và registry service thuộc platform.

### Secret và identity

Phân biệt:

- Secret owner: chịu trách nhiệm mục đích, rotation và consumer hợp lệ.
- Secret platform owner: vận hành secret manager/broker, audit và availability.
- Identity owner: quản lý issuer, audience, federation trust và role mapping.
- Workflow owner: khai báo nhu cầu identity tối thiểu trong job.
- Security: định nghĩa policy và review đặc quyền.
- Operations: quản lý secret/identity binding ở environment runtime.

Không để người phát triển tự tạo credential production dài hạn chỉ vì pipeline cần deploy. Ưu tiên workload identity ngắn hạn và cấp quyền theo job/environment.

### Security gate và policy

- Security sở hữu baseline, threshold và định nghĩa evidence bắt buộc.
- Platform triển khai policy enforcement trong CI control plane, registry, identity broker hoặc admission controller.
- Development khắc phục finding và cung cấp context về ứng dụng.
- Operations xác minh gate ở deployment boundary và phối hợp khi gate ảnh hưởng vận hành.
- Service owner chịu trách nhiệm bảo đảm service không phát hành khi gate bắt buộc chưa đạt.

Nếu policy engine lỗi, platform chịu trách nhiệm availability; security định nghĩa fail behavior; service owner/operations không được tự bỏ gate để tiếp tục release.

### Release và deployment

- Development tạo release candidate và metadata.
- Security xác minh evidence và risk policy.
- Release approver chấp thuận payload cụ thể.
- Platform promotion service chuyển đúng digest.
- Operations thực thi rollout và xác minh health.
- Service owner chịu trách nhiệm kết quả service.
- Audit/reviewer kiểm tra record sau triển khai.

Tách người tạo artifact, người phê duyệt và executor. Approval phải gắn digest, config revision, scope và thời hạn; executor chỉ nhận JIT credential đúng hành động đã duyệt.

## 6. Phân biệt control owner, service owner và operator

### Control owner

Control owner chịu trách nhiệm một kiểm soát cụ thể:

- Mô tả mục tiêu và phạm vi.
- Thiết kế cách enforce.
- Xác định evidence và logging.
- Duy trì cấu hình và test.
- Theo dõi lỗi, drift và exception.
- Đánh giá hiệu quả và cải tiến.

Ví dụ, platform owner có thể là control owner cho ephemeral runner; security owner là control owner cho policy yêu cầu provenance; registry owner là control owner cho immutable release repository.

### Service owner

Service owner chịu trách nhiệm tổng thể về rủi ro và kết quả service:

- Xác định owner cho các control liên quan.
- Đảm bảo dependency và shared service được quản lý.
- Ưu tiên remediation.
- Chấp nhận residual risk trong authority.
- Đảm bảo release readiness và operational ownership.
- Phối hợp incident và post-incident action.

Service owner không nhất thiết tự vận hành mọi control. Họ cần xác minh control có owner và bằng chứng.

### Operator

Operator thực hiện thao tác thường ngày hoặc theo runbook:

- Chạy deployment đã được duyệt.
- Theo dõi health và alert.
- Xử lý queue hoặc outage.
- Thu hồi credential theo incident procedure.
- Thực hiện rollback hoặc containment theo authority.

Operator không tự ý thay đổi policy hoặc chấp nhận risk ngoài quyền được giao. Nếu runbook không bao phủ tình huống, escalation thay vì tự mở rộng quyền.

### Không nhầm quyền vận hành với quyền sở hữu rủi ro

Một đội có quyền restart runner không mặc nhiên có quyền chấp nhận rủi ro runner chưa được xác minh. Một đội có quyền deploy không mặc nhiên có quyền bỏ qua security gate. Một đội quản trị registry không mặc nhiên có quyền quyết định artifact nào được phát hành.

Quyền thao tác và quyền chấp nhận rủi ro cần được mô tả riêng.

## 7. Separation of duties cho các quyết định nhạy cảm

### Source change và workflow change

Với thay đổi workflow có thể mở quyền hoặc thay đổi trust boundary:

- Author tạo thay đổi.
- Reviewer đánh giá logic và permission.
- Security/platform reviewer tham gia khi thay đổi runner, token, secret hoặc deployment scope.
- Maintainer có thẩm quyền merge.
- Control plane thực thi required review và branch protection.

Không để workflow tự quyết định rằng chính workflow đó đã được review. Required check cần đến từ service/identity đáng tin cậy.

### Build, signing và release

Tách:

- Build principal tạo artifact và provenance.
- Signing service xác minh builder claims rồi ký.
- Scanner/verifier đánh giá artifact.
- Release approver chấp thuận digest và evidence.
- Promotion principal chuyển artifact sang release repository.
- Deploy principal chỉ đọc artifact và thực thi rollout.

Không chia sẻ một token có thể build, sign, overwrite và deploy. Nếu một thành phần bị compromise, quyền của nó không nên đủ để hoàn thành toàn bộ chuỗi phát hành.

### Policy và exception

- Policy author không tự phê duyệt thay đổi làm giảm kiểm soát quan trọng.
- Security reviewer kiểm tra policy semantics và test.
- Platform triển khai policy bundle theo change control.
- Risk owner chấp nhận residual risk theo authority.
- Auditor/reviewer xác minh độc lập.

Waiver cần finding/digest/scope/expiry cụ thể. Người tạo change không tự phê duyệt waiver cho chính thay đổi đó nếu policy yêu cầu độc lập.

### Production access

- Approver chấp thuận payload và environment.
- Credential broker cấp JIT identity.
- Deployment service thực thi đúng scope.
- Admission/controller xác minh artifact và policy.
- Operations xác minh rollout và runtime digest.
- Audit store ghi lại approver, executor và resource changes.

Không chia sẻ user credential của approver với runner. Không cấp admin dài hạn chỉ để xử lý một deployment.

## 8. Ma trận quyền quyết định

### Xác định ai có quyền quyết định

RACI mô tả tham gia công việc; decision-rights matrix mô tả ai được đưa ra quyết định cuối cùng. Hai ma trận liên quan nhưng không thay thế nhau.

| Quyết định | Người đề xuất | Người đánh giá | Người quyết định | Điều kiện |
|---|---|---|---|---|
| Thay đổi workflow service | Development | Platform/Security khi ảnh hưởng trust | Repo/service maintainer | Review và required checks |
| Thay đổi runner baseline | Platform | Security/Operations | Platform owner theo policy | Test hardening và rollout |
| Thay đổi security threshold | Security | Service/platform owners | Security policy authority | Impact review và versioned test |
| Publish release candidate | Development | Automated gate/Security | Release policy engine | Provenance và scan đạt |
| Promote production artifact | Release service | Security/Operations | Release approver hoặc policy | Digest, evidence và approval |
| Production deployment | Release/Operations | Security/Service owner | Authorized production approver | Change payload và scope hợp lệ |
| Chấp nhận risk | Service owner/risk owner | Security/Control owner | Risk authority được ủy quyền | Scope, expiry và compensating controls |
| Break-glass | Incident commander/operator | Security/Platform | Emergency authority | Incident ID, least privilege, audit |
| Thu hồi compromised identity | Security/Platform | Incident commander | Identity/control owner theo runbook | Containment priority |

Tên vai trò cụ thể phải được xác định trong governance của tổ chức. Nếu quyết định liên quan nhiều domain, cần chỉ định decision owner và quy trình escalation thay vì để approval bị treo.

### Authority phải được giới hạn

Mỗi authority cần ghi:

- Decision type.
- Maximum risk level.
- Environment và service scope.
- Quyền approve/deny/revoke.
- Delegation rules.
- Backup approver.
- Required evidence.
- Expiry hoặc review date.
- Escalation path.

Không dùng chức danh chung như manager để suy ra quyền bảo mật. Quyền phải được cấp rõ ràng trong approval service và IAM.

## 9. Shared responsibility với dịch vụ nền tảng và nhà cung cấp

### Dùng shared service không xóa trách nhiệm của consumer

Khi CI runner, registry, secret manager hoặc scanner là dịch vụ dùng chung, trách nhiệm được chia:

- Provider/platform vận hành dịch vụ và control plane.
- Consumer team cấu hình đúng scope và sử dụng đúng cách.
- Security xác định baseline và đánh giá assurance.
- Service owner xác nhận dependency phù hợp với rủi ro service.
- Operations tích hợp dịch vụ vào quy trình vận hành.

Ví dụ, platform bảo vệ registry service nhưng service team vẫn phải pin digest và giới hạn package permission của workflow. Scanner provider có thể bảo đảm uptime, nhưng service owner vẫn chịu trách nhiệm không phát hành khi required scan evidence thiếu.

### Đánh giá vendor và external service

Nếu một công cụ quan trọng do vendor cung cấp:

- Xác định dữ liệu nào được gửi ra ngoài.
- Xác định identity và quyền vendor có thể sử dụng.
- Xác định vị trí xử lý/lưu trữ và retention.
- Review security assurance và incident notification terms.
- Định nghĩa SLA, support escalation và evidence access.
- Xác định phương án outage/fallback.
- Đánh giá khả năng export log và artifact.
- Xác định quy trình revoke integration khi kết thúc hợp đồng.

Không coi chứng nhận hoặc báo cáo vendor là bằng chứng rằng mọi cấu hình nội bộ đều an toàn. Consumer vẫn cần kiểm tra integration, permission và data flow.

### Ma trận shared responsibility

| Control | Platform/provider | Consumer/development | Security | Operations |
|---|---|---|---|---|
| Runner host patching | A/R | I | C | I |
| Workflow permission | C/enforce | A/R | C | I |
| Registry availability | A/R | I | C | C |
| Package provenance | C/tooling | R | A/policy | I |
| Artifact digest pinning | C/guidance | R | C | R at deploy |
| Secret broker security | A/R | R for usage scope | C | R for runtime binding |
| Production change approval | I | R for change payload | C | R for execution readiness |
| Runtime health | C/platform | C/service behavior | I/C | A/R |

Điều chỉnh theo hợp đồng và kiến trúc thực tế. Với dịch vụ managed, xác định phần control provider thực hiện và phần consumer phải cấu hình; không giả định provider chịu trách nhiệm cho toàn bộ security outcome.

## 10. Quy trình bàn giao giữa các đội

### Handoff cần có đầu vào và đầu ra rõ ràng

Một handoff tốt không chỉ là chuyển ticket. Nó cần chứa:

- Service/repository và owner.
- Incident/change/release ID.
- Artifact digest và config revision.
- Environment/resource scope.
- Evidence và policy decision.
- Việc đã hoàn tất và việc còn mở.
- Rủi ro/residual risk.
- Credential/permission cần cấp hoặc thu hồi.
- Runbook và rollback plan.
- Người nhận và thời điểm xác nhận.

Handoff phải có acknowledgement từ đội nhận đối với công việc có tác động production hoặc security.

### Ví dụ handoff từ development sang platform

Development cung cấp:

- Workflow change và revision.
- Runner capability cần thiết.
- Dependency/source access requirement.
- Expected artifact type và output.
- Test evidence và known limitations.

Platform xác nhận:

- Runner class và network scope.
- Identity/permission mapping.
- Registry destination.
- Logging/telemetry.
- Isolation và capacity.
- Những giới hạn platform cần consumer tuân thủ.

### Handoff từ security sang service owner

Security cung cấp:

- Finding và evidence.
- Policy clause và severity/risk context.
- Remediation recommendation.
- Điều kiện pass/fail hoặc waiver.
- Due date/SLA theo policy.

Service owner xác nhận:

- Owner remediation.
- Target date.
- Compensating control.
- Risk acceptance nếu có authority.
- Bằng chứng hoàn thành và kế hoạch re-test.

### Handoff từ release sang operations

Release pipeline cung cấp:

- Artifact digest và provenance reference.
- Security gate decision.
- Approval payload digest.
- Deployment configuration/plan digest.
- Environment và resource scope.
- Rollout/rollback instructions.

Operations xác minh:

- Approval còn hiệu lực.
- Target đúng scope.
- Credential JIT được cấp.
- Runtime digest khớp.
- Health và audit record được cập nhật.

## 11. Escalation và giải quyết bất đồng

### Khi các đội không thống nhất

Ví dụ tranh luận:

- Development muốn tiếp tục release dù scanner lỗi.
- Operations muốn rollback nhưng service owner lo tác động nghiệp vụ.
- Platform muốn tắt một runner pool nhưng team ứng dụng cần capacity.
- Security yêu cầu rotate credential nhưng platform chưa có quy trình.
- Risk owner muốn waiver nhưng control owner cho rằng mitigation chưa đủ.

Quy trình escalation cần xác định:

1. Ghi nhận quyết định đang bị tranh luận và evidence.
2. Xác định decision owner theo policy.
3. Đánh giá tác động và deadline.
4. Xác định các hành động an toàn có thể tiếp tục.
5. Chuyển đến risk/security/incident authority phù hợp.
6. Ghi quyết định, lý do, scope và expiry.
7. Thông báo các đội chịu ảnh hưởng.
8. Theo dõi action sau quyết định.

Không giải quyết bất đồng bằng cách cấp quyền tạm thời cho người yêu cầu rồi xem xét sau.

### Nguyên tắc khi thiếu quyết định

Với hành động nhạy cảm, nếu không có người đủ thẩm quyền phê duyệt hoặc không có bằng chứng cần thiết, giữ hành động ở trạng thái chờ hoặc chặn theo policy. Các bước không gây side effect và không tăng quyền có thể tiếp tục nếu được phân tách an toàn.

### SLA escalation

Định nghĩa thời gian phản hồi cho:

- P1/security incident.
- Production deployment block.
- Credential compromise.
- Required scanner outage.
- Risk waiver request.
- Runner/registry outage.
- Policy change critical.

SLA phải gắn với owner và kênh liên hệ. Một queue không có người trực hoặc backup không phải quy trình escalation hiệu quả.

## 12. Risk acceptance và waiver

### Ai được chấp nhận rủi ro

Risk acceptance cần do role được ủy quyền theo mức độ và scope. Service owner có thể chấp nhận rủi ro nghiệp vụ trong giới hạn, nhưng rủi ro vượt policy hoặc nghĩa vụ tổ chức có thể cần security/risk authority cao hơn.

Phân biệt:

- Finding được xác nhận là false positive.
- Exception kỹ thuật có compensating control.
- Risk acceptance cho residual risk.
- Emergency break-glass trong incident.

Mỗi loại có quy trình, authority và thời hạn riêng.

### Nội dung risk acceptance

Record cần có:

- Risk ID và threat/control liên quan.
- Artifact digest, service, repository hoặc environment.
- Finding/evidence và impact.
- Lý do chưa thể khắc phục.
- Compensating control.
- Risk owner và approver.
- Ngày tạo, expiry và review date.
- Điều kiện revoke.
- Action item và due date.
- Liên kết incident/change.

Không chấp nhận rủi ro chung chung như “chấp nhận vulnerability cho release này” mà không xác định digest và phạm vi.

### Không để waiver thay thế remediation vô thời hạn

Waiver phải hết hạn và được review. Nếu điều kiện thay đổi hoặc artifact digest mới được tạo, đánh giá lại. Theo dõi số lượng waiver, tuổi, domain và owner; waiver lặp lại có thể cho thấy policy hoặc platform thiếu khả năng hỗ trợ an toàn.

## 13. Incident ownership và phối hợp ứng phó

### Phân vai khi xảy ra sự cố pipeline

Một mô hình điển hình:

- Incident commander điều phối và ưu tiên hành động.
- Security lead đánh giá threat, compromise và evidence.
- Platform lead cô lập runner/service, thu hồi identity và khôi phục platform.
- Development lead xác định source, workflow, dependency và artifact bị ảnh hưởng.
- Operations lead đánh giá production runtime, rollout và rollback.
- Service owner quyết định tác động service và phối hợp stakeholder.
- Communications owner thông báo theo incident policy.

Incident commander có quyền điều phối nhưng không nhất thiết là người thực hiện mọi thao tác. Control owner cần thực hiện hành động trong phạm vi được giao và báo kết quả.

### Chuẩn bị trước khi incident xảy ra

Runbook cần chỉ rõ:

- Ai có quyền disable workflow/repository.
- Ai có quyền quarantine package hoặc khóa registry.
- Ai có quyền revoke workload identity/token.
- Ai có quyền cô lập runner pool.
- Ai có quyền dừng deployment hoặc rollback.
- Ai sở hữu audit/evidence store.
- Ai quyết định thông báo consumer.
- Ai cập nhật threat model và action register.

Có primary và backup contact. Diễn tập để xác nhận quyền thực tế khớp với runbook.

### Sau incident

Phân công rõ:

- Evidence preservation.
- Timeline reconstruction.
- Root cause và contributing factor.
- Threat model update.
- Control remediation.
- Regression test.
- Risk acceptance.
- Independent verification.
- Closure approval.

Không để đội gây ra thay đổi tự xác nhận toàn bộ remediation mà không có review phù hợp.

## 14. Governance cho policy và thay đổi kiểm soát

### Policy owner và implementation owner

Policy cần phân biệt:

- Policy owner: xác định mục tiêu, phạm vi và yêu cầu.
- Implementation owner: triển khai enforcement trong platform/workflow.
- Control operator: vận hành, giám sát và xử lý lỗi.
- Service owner: bảo đảm service tuân thủ.
- Reviewer/auditor: xác minh độc lập.

Ví dụ, security có thể sở hữu policy yêu cầu provenance. Platform triển khai verifier và registry enforcement. Development tạo provenance đúng format. Release service xác minh subject digest. Service owner chịu trách nhiệm release không bỏ qua gate.

### Thay đổi policy cần governance

Mỗi policy change nên có:

- Business/security rationale.
- Owner và reviewer.
- Version và effective date.
- Impact assessment.
- Test cases.
- Rollout/rollback plan.
- Exception handling.
- Communication tới consumer.
- Audit record.

Không cho một đội tự hạ security threshold trong repository của mình nếu policy là baseline toàn tổ chức.

### Quản lý drift và compliance

Định kỳ so sánh policy với cấu hình thực tế:

- Workflow permissions.
- Runner labels/group/isolation.
- Registry ACL và immutability.
- Identity trust conditions.
- Secret scope/TTL.
- Required gate và bypass.
- Approval role/scope.
- Deployment admission policy.
- Audit retention.

Owner của drift cần được xác định. Nếu control nằm trong shared platform, platform remediation; nếu service config sai, service team sửa; security xác minh baseline.

## 15. Bằng chứng và audit về trách nhiệm

### Ghi lại ai làm gì và theo thẩm quyền nào

Audit record nên liên kết:

- Principal/user/workload identity.
- Role và authority được dùng.
- Repository/service/environment.
- Workflow/run/job ID.
- Artifact/config digest.
- Action và resource.
- Approval/change/incident ID.
- Policy version và decision.
- Timestamp, correlation ID và result.
- Owner và reviewer khi có ngoại lệ.

Không chỉ ghi “approved by user X”; cần ghi payload nào được duyệt, scope nào và authority nào cho phép user đó approve.

### Bảo vệ audit

Audit log cần:

- Được lưu ngoài runner.
- Có quyền ghi/xóa tách biệt.
- Có retention phù hợp.
- Có correlation xuyên CI, registry, identity và deployment.
- Không ghi secret/token.
- Có alert khi audit pipeline bị tắt hoặc mất dữ liệu.
- Có khả năng export cho điều tra và audit độc lập.

### Bằng chứng ownership

Các bằng chứng có thể gồm:

- Service catalog với owner và backup.
- RACI/decision-rights matrix versioned.
- Access review và permission snapshot.
- Approval record.
- Control test result.
- Runbook acknowledgement.
- Incident assignment và closure evidence.
- Policy review record.
- Risk acceptance/waiver register.

Tài liệu chỉ có giá trị khi được cập nhật và phản ánh quyền thực tế.

## 16. Metrics và chỉ số quản trị

### Đo coverage và ownership

Theo dõi:

- Tỷ lệ repository có service owner và security contact.
- Tỷ lệ workflow có owner và reviewer.
- Tỷ lệ critical control có control owner và backup.
- Tỷ lệ production deployment có approval record gắn digest.
- Tỷ lệ service có RACI được review trong chu kỳ.
- Số hoạt động không có Accountable.
- Số quyền admin hoặc shared credential không có owner.
- Số waiver đang mở và quá hạn.

### Đo hiệu quả phối hợp

Có thể theo dõi:

- Thời gian từ finding đến assignment owner.
- Thời gian từ assignment đến remediation.
- Thời gian escalation.
- Tỷ lệ handoff được acknowledgement.
- Số incident bị chậm do ownership không rõ.
- Tỷ lệ action item quá hạn.
- Tỷ lệ control test thất bại do thiếu phối hợp.
- Số release bị dừng do evidence/approval không rõ.

Metrics cần được dùng để cải thiện quy trình, không dùng để khuyến khích bỏ qua gate nhằm tăng throughput.

### Review định kỳ

Rà soát hàng quý hoặc theo chu kỳ governance:

- RACI và decision rights.
- Primary/backup owner.
- Shared service/vendor responsibility.
- Permission và privileged role.
- Waiver/risk acceptance.
- Incident trend và post-incident action.
- Policy drift và test coverage.
- Service catalog và contact/escalation.

Review ngay khi có thay đổi tổ chức, kiến trúc hoặc ownership của shared service.

## 17. Ví dụ: release bị chặn vì provenance thiếu

Giả sử một service chuẩn bị phát hành image nhưng provenance service không tạo được attestation. Development muốn phát hành vì test đã đạt; platform đang xử lý outage; security yêu cầu không bỏ qua provenance; operations cần giữ lịch production change.

Mô hình trách nhiệm xử lý:

1. Development xác nhận candidate digest, source revision và build run; không tự đánh dấu provenance pass.
2. Platform xác nhận outage, phạm vi ảnh hưởng và ETA của provenance service.
3. Security xác định provenance là required gate cho release và đánh giá fallback verifier/evidence có được policy cho phép không.
4. Service owner đánh giá tác động nghiệp vụ của việc trì hoãn, nhưng không tự thay đổi security policy.
5. Release gate chuyển PAUSE; không cấp signing/promotion credential.
6. Nếu có fallback được phê duyệt, platform cung cấp evidence và security xác minh.
7. Nếu không có fallback, chờ service phục hồi; sau đó tạo/verify attestation đúng digest.
8. Release approver xem lại payload và evidence hiện hành.
9. Operations triển khai đúng digest đã duyệt và xác minh runtime.
10. Sau incident, các owner tạo action để cải thiện availability và recovery của provenance service.

RACI rút gọn:

| Hoạt động | DEV | PLAT | OPS | SEC | SVC |
|---|---|---|---|---|---|
| Xác định candidate/source | R | I | I | C | A |
| Điều tra provenance outage | I | A/R | I | C | I |
| Xác định gate/fallback policy | C | C | C | A/R | I |
| Quyết định ưu tiên service impact | C | C | C | C | A |
| Approval release payload | C | I | C | C | A/R hoặc release approver |
| Deploy đúng digest | I | C | A/R | C | I |
| Post-incident remediation | R theo action | R theo action | R theo action | C/R | A cho service |

Không có fallback hợp lệ thì không có release. Mỗi đội thực hiện phần việc thuộc quyền kiểm soát của mình và cung cấp evidence cho decision owner.

## 18. Mẫu RACI và ownership register

### Mẫu RACI dạng YAML

```yaml
raci:
  service: "service-name"
  version: "1"
  reviewed_at: "YYYY-MM-DD"
  roles:
    - DEV
    - PLAT
    - OPS
    - SEC
    - SVC
  activities:
    - id: "workflow-security"
      activity: "Review and maintain service workflow permissions"
      accountable: "SVC"
      responsible: ["DEV"]
      consulted: ["PLAT", "SEC"]
      informed: ["OPS"]
      evidence:
        - "workflow-review-record"
        - "permission-snapshot"
      review_trigger: "workflow-permission-change"
```

Mẫu này minh họa cách lưu role và evidence. Schema tổ chức có thể khác; cần validation để mỗi activity có một accountable và ít nhất một responsible.

### Mẫu ownership register

```yaml
ownership:
  service: "service-name"
  contacts:
    service_owner: "role-or-team"
    technical_owner: "role-or-team"
    platform_owner: "role-or-team"
    operations_owner: "role-or-team"
    security_contact: "role-or-team"
    release_approver: "authorized-role"
    risk_owner: "authorized-role"
  controls:
    - control_id: "CTRL-RUNNER-01"
      control_owner: "platform-team"
      operator: "ci-platform-oncall"
      verifier: "security-review"
      backup_owner: "platform-backup"
      evidence_location: "approved-evidence-store"
      review_date: "YYYY-MM-DD"
```

Không ghi credential hoặc thông tin liên hệ cá nhân nhạy cảm vào repository công khai. Dùng role/team alias và hệ thống directory nội bộ được kiểm soát.

### Mẫu decision record

```yaml
decision:
  decision_id: "DEC-0001"
  type: "production-risk-acceptance"
  subject_digest: "sha256:..."
  environment: "production"
  scope:
    service: "service-name"
    resources: ["deployment/service-name"]
    actions: ["update"]
  policy_version: "7"
  evidence_refs: []
  proposed_by: "service-team"
  consulted: ["platform-team", "security-team"]
  decided_by: "authorized-risk-owner"
  outcome: "approved-with-expiry"
  expires_at: "YYYY-MM-DDTHH:MM:SSZ"
  rationale: "Documented risk and compensating controls"
```

Decision record phải được xác minh với identity provider và approval service. YAML minh họa không tự tạo authorization.

## 19. Kiểm thử mô hình trách nhiệm

### Kiểm thử quyền và đường quyết định

| Tình huống | Kết quả mong đợi |
|---|---|
| Developer sửa workflow permission | Required review và policy check được kích hoạt |
| Developer cố tự approve production risk trái policy | Approval service từ chối |
| Platform operator cố publish artifact thay service owner | Registry scope từ chối nếu không có quyền phù hợp |
| Security reviewer yêu cầu sửa control | Owner được chỉ định và action có deadline |
| Operations cố deploy khi gate pending | Deployment API/admission từ chối |
| Release approver không có role production | Approval bị từ chối |
| Service owner chấp nhận risk vượt authority | Escalation đến risk authority |
| Shared runner incident ảnh hưởng nhiều service | Platform điều phối containment, service owners đánh giá scope |
| Vendor scanner outage | Platform/vendor owner xử lý; security xác định fail mode; service không tự bỏ gate |
| Một control không có owner | Governance review mở action để chỉ định owner |
| Owner vắng mặt | Backup/escalation path hoạt động |
| Handoff thiếu digest hoặc scope | Bên nhận từ chối nhận trách nhiệm thực thi cho đến khi đủ dữ liệu |
| Waiver hết hạn | Gate từ chối hoặc yêu cầu risk review mới |
| Audit record thiếu approver/executor | Release/deployment record không đạt yêu cầu |
| Policy bị thay đổi bởi team không có authority | Change control từ chối |
| Break-glass được sử dụng | Incident ID, approver, scope, expiry và hậu kiểm được ghi |

### Tiêu chí chấp nhận

- Mỗi hoạt động critical có một Accountable và ít nhất một Responsible.
- Service owner, control owner và operator được phân biệt.
- Quyền quyết định được ghi rõ theo scope và risk level.
- Development, platform, operations và security có ranh giới trách nhiệm cụ thể.
- Separation of duties được enforce bằng quyền hệ thống.
- Approval không đồng nghĩa với quyền thực thi.
- Shared responsibility với vendor/platform có owner và evidence.
- Handoff có subject, scope, evidence, owner và acknowledgement.
- Escalation có authority, backup và SLA.
- Risk acceptance/waiver có expiry và approver đúng thẩm quyền.
- Incident response có incident commander và control owner.
- Audit record liên kết principal, role, action, subject và decision.
- RACI/ownership register được version hóa và review định kỳ.
- Negative test xác nhận role không được phép bị từ chối.

## 20. Checklist review phân định trách nhiệm

- [ ] Đã lập inventory các hoạt động bảo mật xuyên suốt CI/CD.
- [ ] Mỗi hoạt động có một Accountable rõ ràng.
- [ ] Có Responsible thực hiện và owner có khả năng kiểm soát kết quả.
- [ ] Đã phân biệt service owner, control owner, operator, approver và risk owner.
- [ ] Development sở hữu source/workflow/dependency của service theo phạm vi.
- [ ] Platform sở hữu runner/CI/registry/identity service dùng chung theo phạm vi.
- [ ] Operations sở hữu runtime environment, rollout, health và recovery.
- [ ] Security sở hữu baseline, threat review và policy assurance.
- [ ] Shared responsibility với vendor được ghi rõ.
- [ ] Quyền sửa đổi, phê duyệt, thực thi và audit được tách.
- [ ] Decision-rights matrix có scope, risk level, authority và delegation.
- [ ] Approval gắn artifact/config digest, environment và change scope.
- [ ] Credential production được cấp JIT và không chia sẻ với approver.
- [ ] Handoff có evidence, owner, deadline và acknowledgement.
- [ ] Escalation path có primary/backup và SLA.
- [ ] Risk acceptance và waiver có owner, expiry và compensating control.
- [ ] Incident runbook phân công incident commander và control owner.
- [ ] Audit chứng minh ai làm gì, theo authority nào và trên subject nào.
- [ ] RACI và ownership register được review khi có thay đổi.
- [ ] Đã kiểm thử các trường hợp role sai, bypass và owner không sẵn sàng.

Phân định trách nhiệm giữa đội phát triển, nền tảng, vận hành và bảo mật giúp các kiểm soát CI/CD có owner, quyền quyết định và bằng chứng rõ ràng. RACI cho biết ai thực hiện và ai chịu trách nhiệm cuối; decision-rights matrix xác định ai được phê duyệt; separation of duties ngăn một principal tự tạo, tự xác minh và tự triển khai thay đổi đặc quyền. Khi shared responsibility, handoff, escalation, risk acceptance và audit được quản lý cùng nhau, các đội có thể phối hợp trên một chuỗi tin cậy chung mà không để khoảng trống ownership hoặc quyền vượt quá nhiệm vụ.
