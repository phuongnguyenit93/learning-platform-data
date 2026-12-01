# Đặt cổng phê duyệt, kiểm tra chính sách và điều kiện phát hành

Một pipeline có thể build thành công nhưng artifact vẫn chưa đủ điều kiện đưa vào production. Bộ kiểm thử có thể chưa bao phủ rủi ro quan trọng, image có thể chứa lỗ hổng nghiêm trọng, dependency có thể không rõ nguồn gốc, cấu hình triển khai có thể vượt quyền hoặc thay đổi có thể chưa có phương án phục hồi. Vì vậy, quy trình phân phối phần mềm cần các **release gates** để xác định khi nào một thay đổi được phép đi tiếp, khi nào cần thêm bằng chứng và khi nào phải dừng.

Release gate là một điểm quyết định trong quy trình phát hành. Gate đánh giá bằng chứng và ngữ cảnh của thay đổi theo policy đã công bố, sau đó đưa ra quyết định như cho phép, từ chối, cảnh báo hoặc yêu cầu phê duyệt. Một gate có thể được tự động hóa hoàn toàn, cần người phê duyệt hoặc kết hợp cả hai tùy mức rủi ro.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, release gates là năng lực dùng chung của IDP. Nền tảng nên cung cấp các kiểm tra nhất quán qua portal, CLI và pipeline; gắn kết quả với artifact cụ thể; công bố lý do bị chặn; và cho phép nhóm phát triển hoàn thành những bước cần thiết mà không phải tự suy đoán quy định phát hành.

## Release gate giải quyết vấn đề gì?

Không có gate, mỗi nhóm có thể tự định nghĩa điều kiện đưa phần mềm vào production. Nhóm này yêu cầu test, nhóm khác chỉ cần build thành công; nhóm khác nữa phê duyệt qua chat mà không lưu bằng chứng. Kết quả là mức độ an toàn và khả năng truy vết khác nhau giữa các dịch vụ.

Gate tạo ra một hợp đồng có thể kiểm chứng giữa nhóm phát triển và tổ chức:

- Những điều kiện nào phải đạt trước khi phát hành?
- Bằng chứng nào chứng minh điều kiện đã đạt?
- Bằng chứng có gắn với đúng source revision và artifact không?
- Ai hoặc hệ thống nào có quyền quyết định?
- Khi không đạt, người dùng cần làm gì?
- Khi có ngoại lệ, ai chấp nhận rủi ro và trong bao lâu?
- Sau khi phát hành, hệ thống xác định thế nào là thành công hoặc cần rollback?

Gate không chỉ là một nút Approve trong giao diện. Nó là một quyết định được thực thi bởi policy, dựa trên evidence và được lưu lại để có thể giải thích về sau.

## Phân biệt pipeline stage, quality check và release gate

Một pipeline stage là một bước thực thi, ví dụ build image hoặc deploy vào staging. Quality check là phép kiểm tra cụ thể như unit test, scan dependency hoặc đo coverage. Release gate là quyết định tổng hợp xem các điều kiện bắt buộc đã được đáp ứng để chuyển sang giai đoạn tiếp theo hay chưa.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Pipeline stage | Hệ thống đang làm bước nào? | Build, test, package, deploy staging |
| Check | Một thuộc tính có đạt yêu cầu không? | Unit test pass, image scan không có critical finding |
| Evidence | Có dữ liệu nào chứng minh kết quả? | Test report, scan attestation, SBOM, provenance |
| Policy | Quy tắc đánh giá bằng chứng là gì? | Không cho phát hành nếu có critical vulnerability chưa được xử lý |
| Gate decision | Có được đi tiếp không? | Pass, deny, warn hoặc require approval |
| Approval | Ai chấp nhận thay đổi có rủi ro? | Release approver xác nhận production deployment |

Một check pass không tự động đồng nghĩa release được phép. Ví dụ, image scan không phát hiện lỗ hổng nhưng service chưa có owner, chưa có backup policy hoặc đang triển khai ngoài maintenance window. Gate cần đánh giá các điều kiện liên quan đến mục tiêu của từng môi trường.

## Các nhóm điều kiện phát hành

Một release gate thường tổng hợp nhiều nhóm policy. Không phải release nào cũng cần cùng số lượng kiểm tra; yêu cầu nên phụ thuộc loại workload, môi trường, mức độ quan trọng và dữ liệu mà service xử lý.

### Chất lượng mã và kiểm thử

Các điều kiện chất lượng giúp giảm khả năng phát hành thay đổi có lỗi rõ ràng:

- Build và package thành công từ source revision đã xác định.
- Unit test và integration test đạt ngưỡng.
- Contract test tương thích với consumer hoặc API được hỗ trợ.
- Static analysis không có lỗi vượt ngưỡng.
- Test coverage đạt mức yêu cầu cho phần mã có rủi ro phù hợp.
- Migration test và backward compatibility test đạt yêu cầu.
- Không có test bắt buộc bị bỏ qua mà không có lý do được phê duyệt.

Coverage chỉ là một tín hiệu. Coverage cao không chứng minh test có assertion hữu ích; coverage thấp cũng không tự động chứng minh phần mềm không an toàn. Policy nên kết hợp kết quả test, vùng mã thay đổi, criticality và lịch sử lỗi.

### Bảo mật và chuỗi cung ứng phần mềm

Gate bảo mật cần kiểm tra cả nội dung artifact lẫn bằng chứng về nguồn gốc và quá trình build:

- Dependency và image scan theo mức severity.
- Secret scanning và kiểm tra credential vô tình được commit.
- License policy cho dependency.
- SBOM mô tả thành phần trong artifact.
- Artifact được ký bởi danh tính phát hành được tin cậy.
- Provenance gắn với source revision, builder và build process.
- IaC và container configuration đáp ứng policy.
- Artifact không bị thay đổi sau khi kiểm tra và ký.

Một kết quả scan cần gắn với digest của artifact. Nếu image được build lại hoặc tag được trỏ sang digest khác, evidence cũ không chứng minh artifact mới an toàn.

### Tuân thủ và quản trị

Tổ chức có thể cần điều kiện theo dữ liệu, môi trường hoặc nghĩa vụ kiểm soát:

- Dịch vụ có owner và service catalog metadata.
- Data classification được khai báo.
- Region và nơi lưu dữ liệu nằm trong phạm vi được phép.
- Retention, encryption và access policy đáp ứng yêu cầu.
- Thay đổi production có change record hoặc approval theo policy.
- Audit event được tạo và có thể truy xuất.
- Quyền deploy nằm trong phạm vi của caller và workload identity.

Gate cần kiểm tra những điều kiện thực sự áp dụng cho service. Một workload xử lý dữ liệu nội bộ có thể có policy khác workload xử lý dữ liệu nhạy cảm hoặc thuộc hệ thống quan trọng.

### Sẵn sàng vận hành

Một artifact có thể chạy nhưng chưa đủ điều kiện vận hành production. Những điều kiện thường gặp:

- Health checks và graceful shutdown được cấu hình.
- Log, metrics và traces được thu thập.
- Dashboard, alert và runbook có owner.
- Capacity và quota phù hợp.
- Backup/restore hoặc disaster recovery đáp ứng service tier.
- Rollback hoặc roll-forward strategy được xác định.
- Dependency và downstream compatibility đã được kiểm tra.
- Deployment window và người chịu trách nhiệm được xác định khi cần.

Với scheduled job, điều kiện vận hành có thể gồm timezone, concurrency policy và cảnh báo khi bỏ lỡ lịch. Với worker, cần kiểm tra graceful drain, retry và dead-letter handling. Gate nên áp dụng theo workload kind.

## Phân loại gate theo hành vi

Không phải mọi điều kiện đều cần cùng một cách xử lý. Nếu mọi cảnh báo đều chặn phát hành, developer sẽ tìm cách bỏ qua hệ thống. Nếu mọi điều kiện đều chỉ cảnh báo, gate không còn khả năng bảo vệ.

| Loại gate | Hành vi | Trường hợp phù hợp |
|---|---|---|
| Blocking / hard gate | Không đạt thì dừng | Artifact signature sai, critical policy violation |
| Advisory / soft gate | Hiển thị cảnh báo nhưng cho đi tiếp | Khuyến nghị tối ưu chưa bắt buộc |
| Approval gate | Chờ người có thẩm quyền quyết định | Production release, thay đổi rủi ro cao |
| Conditional gate | Chỉ áp dụng khi điều kiện đúng | Dữ liệu nhạy cảm, region hạn chế, thay đổi schema |
| Progressive gate | Cho phép theo từng bước và đánh giá sau triển khai | Canary, staged rollout |
| Time-based gate | Chỉ cho phép trong cửa sổ xác định | Maintenance window hoặc release freeze |

Mỗi gate cần có owner, policy version, đầu vào, evidence requirement, decision, thời hạn và hành vi khi hệ thống đánh giá không khả dụng.

## Thiết kế policy-as-code

Policy-as-code đưa quy tắc phát hành vào dạng có thể version hóa, review, kiểm thử và thực thi tự động. Thay vì ghi điều kiện trong tài liệu rồi yêu cầu người vận hành nhớ, nền tảng đánh giá policy bằng dữ liệu của release.

Một policy nên có:

- **Scope:** loại workload, service tier, môi trường và hành động áp dụng.
- **Inputs:** artifact digest, source revision, caller, target environment, change metadata.
- **Evidence:** test results, scan reports, SBOM, signature, provenance và operational metadata.
- **Rules:** điều kiện pass, deny, warn hoặc approval.
- **Decision reason:** mã và thông điệp giải thích kết quả.
- **Policy version:** phiên bản quy tắc đã dùng để ra quyết định.
- **Owner:** nhóm chịu trách nhiệm thay đổi và duy trì policy.

Policy cần được kiểm thử với bộ input đại diện: trường hợp đạt, trường hợp vi phạm, dữ liệu thiếu, evidence hết hạn và đầu vào không hợp lệ. Thay đổi policy cần qua review như thay đổi mã nguồn quan trọng.

### Ví dụ policy cho production

~~~yaml
apiVersion: platform.example/v1
kind: ReleasePolicy
metadata:
  name: production-default
  version: 3
spec:
  scope:
    environments:
      - production
    workloadKinds:
      - service
      - worker
  requirements:
    artifact:
      requireImmutableDigest: true
      requireSignature: true
      requireProvenance: true
    quality:
      requiredChecks:
        - unit-tests
        - integration-tests
        - contract-tests
    security:
      blockSeverity:
        - critical
      requireSbom: true
      requireSecretScan: true
    operations:
      requireOwner: true
      requireDashboard: true
      requireRunbook: true
      requireRollbackPlan: true
    approval:
      requiredFor:
        - production
      minApprovers: 1
      separationOfDuties: true
~~~

Đây là manifest minh họa, không phải schema chuẩn. Nền tảng thực tế cần định nghĩa cách xác thực evidence, severity threshold, thời hạn hợp lệ, phạm vi approver và hành vi khi policy engine lỗi.

### Ví dụ policy logic

~~~text
decision evaluate(release):
    if release.target == "production":
        require release.artifact.digest is immutable
        require verify_signature(release.artifact)
        require verify_provenance(release.artifact)
        require release.tests.required_checks == "passed"
        require release.security.critical_findings == 0
        require release.owner is present
        require release.rollback_plan is present

        if release.risk == "high":
            require valid_approval(release.change_id, release.artifact.digest)

    return ALLOW
~~~

Đoạn pseudo-policy mô tả ý tưởng. Khi triển khai, policy engine phải kiểm tra chữ ký và provenance bằng cơ chế xác minh tin cậy; không nên tin một trường JSON do pipeline tự khai là signature valid hoặc tests passed.

## Evidence phải gắn với đúng artifact và thay đổi

Gate chỉ đáng tin khi bằng chứng phản ánh đúng thứ sẽ được phát hành. Nếu test chạy trên commit A nhưng deploy image từ commit B, kết quả test không chứng minh image B đã được kiểm tra.

Evidence cần liên kết ít nhất:

- Source repository và revision.
- Build run và builder identity.
- Artifact name, version và immutable digest.
- Test suite, scan tool, tool version và kết quả.
- SBOM, signature và provenance.
- Change request hoặc release ID.
- Target environment và cấu hình liên quan.
- Thời điểm tạo, thời hạn và trạng thái thu hồi nếu có.

Một evidence record có thể mô tả:

~~~json
{
  "subject": {
    "artifact": "registry.example.internal/commerce/orders-api",
    "digest": "sha256:abc123..."
  },
  "predicateType": "security-scan",
  "result": "passed",
  "scanner": {
    "name": "image-scanner",
    "version": "4.2"
  },
  "sourceRevision": "8e2f1c7",
  "createdAt": "2026-12-01T03:00:00Z"
}
~~~

Ví dụ này chỉ minh họa cấu trúc. Hệ thống cần bảo vệ tính toàn vẹn của evidence, xác minh danh tính tạo evidence và ngăn pipeline giả mạo kết quả. Evidence có thể được lưu dưới dạng attestation hoặc record bất biến, được liên kết bằng digest.

### Kiểm tra tính mới và phạm vi evidence

Một bằng chứng hợp lệ về mặt chữ ký vẫn có thể không còn phù hợp. Ví dụ, vulnerability database đã cập nhật và phát hiện lỗ hổng mới trong dependency; hoặc policy yêu cầu scan trong một khoảng thời gian nhất định.

Gate cần xác định:

- Evidence có đúng artifact digest không?
- Tool và policy version có còn được chấp nhận không?
- Kết quả có hết hạn theo quy định không?
- Artifact hoặc dependency có bị thu hồi sau khi scan không?
- Evidence có thuộc đúng branch, commit và build không?
- Target environment có thêm yêu cầu chưa được kiểm tra không?

Không nên chạy lại mọi test cho mỗi lần promotion nếu artifact bất biến và evidence vẫn còn hợp lệ. Tuy nhiên, policy có thể yêu cầu đánh giá lại một số tín hiệu thay đổi theo thời gian, như vulnerability intelligence, approval freshness hoặc môi trường đích.

## Quy trình promotion qua các môi trường

Một nguyên tắc quan trọng là build artifact một lần, sau đó promote cùng artifact qua các môi trường. Nếu mỗi môi trường build lại từ source, artifact production có thể khác artifact đã được kiểm thử ở staging.

Một pipeline điển hình:

1. Developer tạo pull request và chạy các kiểm tra trước merge.
2. Sau khi merge, pipeline build artifact từ revision xác định.
3. Artifact được scan, tạo SBOM, ký và sinh provenance.
4. Gate đánh giá chất lượng, bảo mật và policy cho development hoặc test.
5. Artifact được triển khai vào staging bằng digest đã xác minh.
6. Integration, performance hoặc acceptance test được thực hiện.
7. Gate đánh giá evidence và yêu cầu approval nếu target là production.
8. Cùng digest được promote sang production với cấu hình môi trường riêng.
9. Progressive delivery theo dõi canary hoặc rollout.
10. Sau triển khai, runtime checks xác nhận kết quả và cập nhật service catalog.

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Review and CI checks"]
    B --> C["Build immutable artifact"]
    C --> D["SBOM, scan, signature, provenance"]
    D --> E{"Development gate"}
    E -->|Deny| X["Fix and rebuild"]
    E -->|Pass| F["Deploy to staging"]
    F --> G["Integration and acceptance tests"]
    G --> H{"Production policy gate"}
    H -->|Deny| X
    H -->|Approval required| I["Risk-based approval"]
    I --> J["Promote same artifact digest"]
    H -->|Pass| J
    J --> K["Canary / progressive rollout"]
    K --> L{"Automated health analysis"}
    L -->|Healthy| M["Complete release"]
    L -->|Unhealthy| N["Pause and rollback / roll forward"]
~~~

Cấu hình môi trường có thể khác nhau, nhưng cần được quản lý và kiểm tra riêng. Artifact digest phải giữ nguyên giữa staging và production; config, secrets và target resources được inject theo environment policy.

## Đặt cổng theo mức rủi ro

Không phải mọi thay đổi đều cần cùng số lớp phê duyệt. Một tài liệu nội bộ hoặc service development có thể chỉ cần CI checks; thay đổi production cho hệ thống quan trọng có thể cần approval, change window và canary.

Có thể đánh giá rủi ro theo:

- Mức độ quan trọng của service.
- Phạm vi người dùng hoặc hệ thống bị ảnh hưởng.
- Loại dữ liệu được xử lý.
- Quy mô và tính khó đảo ngược của thay đổi.
- Số lượng dependency và consumer.
- Mức độ thay đổi quyền, network hoặc hạ tầng.
- Kết quả scan, test và lịch sử sự cố.
- Khả năng rollback hoặc phục hồi.

| Mức rủi ro | Ví dụ | Gate phù hợp |
|---|---|---|
| Thấp | Thay đổi tài liệu hoặc service development | Automated checks, không cần approval riêng |
| Trung bình | Thay đổi service nội bộ ở staging | Test, scan, owner review và policy |
| Cao | Production service có nhiều consumer | Full evidence, risk-based approval, canary và rollback |
| Rất cao | Thay đổi dữ liệu nhạy cảm, identity hoặc hạ tầng trọng yếu | Approval nhiều vai trò, change window, evidence bổ sung và giám sát tăng cường |

Risk classification cần dựa trên metadata đáng tin cậy và policy, không chỉ dựa vào nhãn do caller tự gửi. Ví dụ, developer không thể tự đặt risk = low để bỏ qua approval production.

## Approval gate và separation of duties

Approval gate cần cung cấp đủ thông tin để người duyệt đưa ra quyết định. Một nút Approve không có context dễ biến thành thao tác hình thức.

Thông tin cần hiển thị:

- Service, owner và môi trường đích.
- Artifact digest và source revision.
- Nội dung thay đổi hoặc diff.
- Kết quả test, scan, SBOM và provenance.
- Policy decision và lý do cần approval.
- Mức rủi ro và phạm vi ảnh hưởng.
- Thời điểm triển khai và maintenance window.
- Kế hoạch rollback/roll-forward.
- Các approval đã có và còn thiếu.

### Phân tách nhiệm vụ

Separation of duties giảm nguy cơ một người vừa tạo thay đổi vừa tự phê duyệt hành động có rủi ro cao. Tổ chức có thể yêu cầu:

- Người tạo release không được là approver duy nhất.
- Production approver phải thuộc nhóm có thẩm quyền.
- Người phê duyệt chỉ được duyệt trong phạm vi service hoặc môi trường được giao.
- Thay đổi policy hoặc quyền approver cần review riêng.
- Approval gắn với release ID, artifact digest và target environment cụ thể.

Approval không nên tồn tại vô thời hạn. Nếu artifact, diff, target hoặc policy thay đổi sau khi phê duyệt, approval có thể trở nên stale và cần đánh giá lại. Hệ thống phải kiểm tra approval tại thời điểm thực thi, không chỉ khi người dùng nhấn nút.

### Approval theo thời hạn và điều kiện

Một approval có thể có expiration, phạm vi, người duyệt và lý do. Nếu quá thời hạn hoặc thay đổi được duyệt không còn khớp với release đang chạy, gate phải yêu cầu phê duyệt lại.

Với triển khai khẩn cấp, có thể có break-glass path nhưng cần danh tính riêng, lý do bắt buộc, audit, giới hạn thời gian và hậu kiểm. Break-glass không nên trở thành đường tắt thường xuyên để bỏ qua policy.

## Xử lý policy violation và ngoại lệ

Khi gate từ chối, người dùng cần biết điều kiện nào không đạt và cách khắc phục. Thông báo chung như “Release blocked” không đủ để giúp developer tiếp tục.

Một decision nên có:

- Mã policy và phiên bản.
- Gate và rule bị vi phạm.
- Severity hoặc mức độ rủi ro.
- Evidence liên quan.
- Hành động khắc phục được đề xuất.
- Có cho phép request exception không.
- Owner hoặc nhóm hỗ trợ.

### Exception/waiver có kiểm soát

Một số trường hợp có thể cần ngoại lệ tạm thời, ví dụ dependency chưa có bản vá nhưng service cần phát hành để khắc phục một sự cố khác. Ngoại lệ phải thể hiện rõ rủi ro được chấp nhận.

Một waiver nên có:

- Policy rule được miễn và phạm vi cụ thể.
- Artifact digest, service và môi trường áp dụng.
- Lý do nghiệp vụ và phân tích rủi ro.
- Người chịu trách nhiệm chấp nhận rủi ro.
- Approval theo vai trò phù hợp.
- Thời hạn hết hiệu lực.
- Biện pháp giảm thiểu tạm thời.
- Kế hoạch khắc phục và ticket liên quan.
- Audit record và trạng thái đóng waiver.

Waiver không nên miễn toàn bộ policy hoặc áp dụng cho mọi artifact tương lai. Khi hết hạn, gate tự động áp dụng lại rule. Nếu không thể đáp ứng yêu cầu bắt buộc hoặc rủi ro vượt ngưỡng chấp nhận, release vẫn phải bị chặn.

## Progressive delivery và gate sau triển khai

Một release gate không kết thúc ở thời điểm artifact được đưa vào production. Canary hoặc progressive delivery tạo thêm điểm quyết định dựa trên hành vi thực tế.

Ví dụ, pipeline có thể triển khai 5% traffic vào phiên bản mới, theo dõi trong một khoảng thời gian và so sánh với baseline:

- Error rate và latency.
- Saturation của CPU, memory và connection.
- Tỷ lệ request thành công theo endpoint.
- Business metric như checkout success.
- Crash/restart và readiness.
- Queue lag hoặc job failure nếu workload có xử lý nền.

Nếu metric vượt ngưỡng trong cửa sổ phân tích đủ dữ liệu, rollout dừng hoặc rollback. Nếu đạt điều kiện, traffic được tăng theo từng bước. Ngưỡng cần tránh phản ứng quá nhạy với một mẫu nhỏ hoặc một đợt traffic bất thường.

### Rollback và roll-forward

Rollback phù hợp khi phiên bản cũ còn tương thích với dữ liệu và trạng thái hiện tại. Nhưng một số thay đổi không thể đảo ngược đơn giản, đặc biệt database migration hoặc event schema thay đổi.

Trước release cần xác định:

- Có thể quay về artifact trước không?
- Config có thể khôi phục không?
- Migration có backward-compatible không?
- Có cần expand-contract để hai phiên bản cùng hoạt động không?
- Nếu rollback không an toàn, có phương án roll-forward không?
- Ai quyết định dừng rollout và ai chịu trách nhiệm điều tra?

Không nên tự động rollback chỉ vì một metric tạm thời dao động. Cần có ngưỡng, thời gian quan sát, phạm vi lỗi và điều kiện bảo vệ. Khi rollback có thể gây mất dữ liệu hoặc không tương thích, hệ thống cần dừng rollout và yêu cầu quyết định vận hành có thẩm quyền.

## Tích hợp release gates vào IDP

IDP nên cung cấp gate như một capability dùng chung, thay vì mỗi template tự triển khai một quy trình phê duyệt khác nhau.

Các thành phần có thể gồm:

- Policy catalog lưu policy theo service tier và môi trường.
- Evidence store lưu kết quả test, scan, signature và provenance.
- Policy evaluator đưa ra decision có reason code.
- Approval service quản lý người duyệt, expiration và separation of duties.
- Deployment orchestrator thực thi promotion và progressive delivery.
- Service catalog liên kết service, owner, release và operation.
- Audit pipeline ghi lại quyết định, evidence reference và hành động.

Portal, CLI và CI/CD cùng gọi một API đánh giá hoặc khởi tạo release. API phải xác thực caller, kiểm tra quyền và lấy evidence từ nguồn tin cậy. Không nên để client gửi một trường boolean như approved=true rồi coi đó là quyết định hợp lệ.

Một bộ API minh họa:

| Method | Endpoint | Mục đích |
|---|---|---|
| POST | /v1/releases | Tạo release request |
| GET | /v1/releases/{id} | Xem trạng thái release |
| POST | /v1/releases/{id}/evaluate | Đánh giá các gate |
| GET | /v1/releases/{id}/evidence | Liệt kê evidence đã liên kết |
| POST | /v1/releases/{id}/approvals | Ghi nhận approval |
| POST | /v1/releases/{id}/promotions | Yêu cầu promote sang môi trường |
| POST | /v1/releases/{id}/exceptions | Đề xuất waiver |
| GET | /v1/policies/{id}/versions/{version} | Xem policy version đã áp dụng |

Các endpoint chỉ minh họa contract. Các thao tác có thể kéo dài cần operation ID, idempotency và trạng thái như Pending, Evaluating, AwaitingApproval, Blocked, Promoting, Deploying, Verifying, Succeeded hoặc Failed.

## Ví dụ: phát hành orders-api lên production

Giả sử team-commerce chuẩn bị phát hành phiên bản mới của orders-api. Pipeline đã tạo image, SBOM, scan report và provenance. IDP cần xác định artifact này có đủ điều kiện vào production hay không.

1. Pipeline tạo release request với source revision, artifact digest và target production.
2. API xác thực workload identity của pipeline và quyền phát hành cho service.
3. Evidence store cung cấp test results, scan, SBOM, signature và provenance.
4. Policy evaluator kiểm tra digest, evidence freshness, critical findings, owner, runbook và rollback plan.
5. Nếu tất cả hard gates pass, policy đánh giá risk classification.
6. Vì service có criticality cao, approval gate yêu cầu một approver độc lập.
7. Approver xem diff, evidence, risk và rollout plan rồi xác nhận.
8. Release orchestrator kiểm tra approval còn hiệu lực và digest vẫn khớp.
9. Artifact đã được kiểm tra ở staging được promote nguyên digest sang production.
10. Canary nhận một phần traffic; automated analysis theo dõi error rate, latency và business metrics.
11. Nếu đạt ngưỡng, rollout mở rộng; nếu không, pipeline pause và thực hiện rollback/roll-forward theo kế hoạch.
12. Release status, policy decision, approval và telemetry được liên kết vào service catalog.

~~~mermaid
sequenceDiagram
    participant CI as CI/CD
    participant IDP as Release API
    participant EV as Evidence Store
    participant PE as Policy Engine
    participant AP as Approval Service
    participant OR as Release Orchestrator
    participant RT as Runtime

    CI->>IDP: Submit release (digest, target)
    IDP->>EV: Resolve evidence for digest
    EV-->>IDP: Tests, SBOM, scan, provenance
    IDP->>PE: Evaluate policy
    PE-->>IDP: Pass + approval required
    IDP->>AP: Create approval request
    AP-->>IDP: Approved for digest and target
    IDP->>PE: Revalidate approval and policy
    PE-->>IDP: Allow promotion
    IDP->>OR: Promote immutable artifact
    OR->>RT: Deploy canary
    RT-->>OR: Health and rollout signals
    OR-->>IDP: Release succeeded / paused
~~~

Nếu evidence thiếu hoặc signature không hợp lệ, release bị chặn trước khi deploy. Nếu approval được cấp cho digest A nhưng pipeline cố promote digest B, gate phải từ chối và yêu cầu đánh giá lại.

## Audit và khả năng giải thích quyết định

Mọi quyết định gate quan trọng cần có thể truy vết. Khi có sự cố hoặc kiểm toán, tổ chức cần biết artifact nào được phát hành, ai yêu cầu, policy version nào được áp dụng và bằng chứng nào hỗ trợ quyết định.

Một audit record nên liên kết:

- Release ID, service ID và owner.
- Source revision, build ID và artifact digest.
- Target environment và deployment strategy.
- Evidence references và kết quả xác minh.
- Policy ID, policy version và decision reason.
- Risk classification.
- Approver identity, thời điểm và nội dung approval.
- Exception/waiver và thời hạn nếu có.
- Promotion, canary, rollback hoặc roll-forward events.
- Kết quả sau triển khai.

Audit cần chống sửa đổi trái phép, có quyền truy cập phù hợp và thời hạn lưu giữ theo policy. Không ghi secrets, token hoặc dữ liệu nhạy cảm vào record. Một quyết định chỉ lưu “approved” mà không có policy version và evidence reference sẽ khó giải thích khi quy tắc thay đổi.

## Đo lường hiệu quả release gate

Gate tốt cần bảo vệ production mà không tạo thời gian chờ hoặc thao tác thủ công không cần thiết. Nên đo cả hiệu quả kiểm soát và trải nghiệm developer.

| Chỉ số | Ý nghĩa |
|---|---|
| Gate pass rate | Tỷ lệ release đạt điều kiện ngay lần đánh giá đầu |
| Block rate by reason | Tỷ lệ bị chặn theo policy rule |
| False-positive/appeal rate | Tần suất kết quả bị khiếu nại hoặc cần xem xét lại |
| Approval lead time | Thời gian từ lúc yêu cầu đến khi có quyết định |
| Evidence completeness | Tỷ lệ release có đủ evidence bắt buộc |
| Evidence freshness | Tỷ lệ evidence còn hiệu lực tại thời điểm promotion |
| Waiver rate and age | Tần suất và thời gian tồn tại của ngoại lệ |
| Policy evaluation latency | Thời gian đánh giá gate |
| Change failure rate | Tỷ lệ thay đổi gây lỗi sau triển khai |
| Rollback rate | Tỷ lệ release phải rollback |
| Time to production | Thời gian từ commit hoặc merge đến production |
| Manual intervention | Số lần cần operator xử lý ngoài luồng |

Block rate cao có thể cho thấy policy đang phát hiện vấn đề thực tế, nhưng cũng có thể là do rule quá chặt hoặc evidence pipeline không ổn định. Cần xem reason code và phản hồi của developer. Approval lead time dài có thể phản ánh thiếu approver hoặc yêu cầu approval không phân loại theo rủi ro.

## Những sai lầm thường gặp

- **Dùng approval thủ công cho mọi release:** tạo hàng đợi mà không tăng tương ứng mức an toàn.
- **Chỉ kiểm tra build thành công:** bỏ qua security, compliance và operational readiness.
- **Tin kết quả do client tự khai:** pipeline có thể gửi trường testsPassed=true mà không có evidence xác minh.
- **Không gắn evidence với digest:** test hoặc scan của artifact khác bị dùng nhầm.
- **Build lại khi promote:** artifact production khác artifact đã kiểm tra ở staging.
- **Approval không gắn với thay đổi cụ thể:** một approval cũ bị dùng cho digest hoặc target mới.
- **Không có separation of duties:** người tạo thay đổi tự phê duyệt thay đổi rủi ro cao.
- **Waiver không hết hạn:** ngoại lệ tạm thời trở thành policy ngầm.
- **Gate lỗi nhưng cho qua mặc định:** policy engine hoặc evidence store mất kết nối làm release vượt kiểm soát.
- **Gate lỗi nhưng không giải thích:** developer không biết cần sửa gì hoặc liên hệ ai.
- **Chỉ kiểm tra trước deploy:** bỏ qua hành vi thực tế sau canary và rollout.
- **Rollback không được kiểm thử:** kế hoạch tồn tại trên tài liệu nhưng không thể thực hiện khi sự cố.
- **Không đo thời gian chờ:** gate bảo vệ tốt nhưng làm giảm trải nghiệm phát hành mà không ai nhận ra.

## Checklist thiết kế release gates

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Scope | Gate áp dụng cho workload, service tier và môi trường nào? |
| Quality | Test và static analysis bắt buộc đã được định nghĩa theo rủi ro chưa? |
| Security | Scan, SBOM, signature và provenance có được xác minh không? |
| Evidence | Evidence có gắn với source revision và immutable artifact digest không? |
| Freshness | Evidence và approval có còn hiệu lực tại thời điểm promotion không? |
| Policy | Policy có version, owner, test và decision reason không? |
| Decision | Có phân biệt hard gate, advisory, conditional và approval gate không? |
| Risk | Mức phê duyệt có tương xứng với criticality và phạm vi thay đổi không? |
| Approval | Approver có đúng quyền và separation of duties không? |
| Exception | Waiver có phạm vi hẹp, owner, lý do, biện pháp giảm thiểu và expiration không? |
| Promotion | Có promote cùng artifact digest giữa các môi trường không? |
| Delivery | Có canary, automated analysis và điều kiện pause/rollback không? |
| Operations | Có runbook, alert, health, capacity và recovery plan không? |
| Audit | Có lưu release ID, policy version, evidence, approval và quyết định không? |
| Experience | Developer nhận được lý do bị chặn và bước khắc phục cụ thể không? |
| Metrics | Có đo approval lead time, block reason, waiver age và change failure rate không? |

## Kết luận

Release gates giúp IDP biến các yêu cầu chất lượng, bảo mật, tuân thủ và vận hành thành những quyết định phát hành có thể kiểm chứng. Một thiết kế tốt liên kết policy với evidence của đúng artifact, phân loại gate theo rủi ro, yêu cầu approval có trách nhiệm, quản lý ngoại lệ có thời hạn và tiếp tục đánh giá sau khi triển khai.

Đội platform engineering nên cung cấp policy-as-code, evidence store, approval service, promotion workflow và audit như năng lực dùng chung. Khi cùng một artifact bất biến được kiểm tra và promote qua các môi trường, developer hiểu rõ điều kiện cần đạt, người duyệt có đủ ngữ cảnh để quyết định và tổ chức có thể giải thích vì sao một release được cho phép hoặc bị chặn.

