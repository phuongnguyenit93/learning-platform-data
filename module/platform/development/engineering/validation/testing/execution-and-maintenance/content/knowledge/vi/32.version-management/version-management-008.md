# Bàn giao quyền sở hữu khi nhóm hoặc thành phần thay đổi

Khi một nhóm chuyển giao service, module hoặc một phần hệ thống cho nhóm khác, mã nguồn chỉ là một phần của tài sản cần bàn giao. Nhóm nhận còn phải biết cách build và release, chạy test, chuẩn bị môi trường và dữ liệu, đọc evidence, xử lý defect, bảo trì test suite và liên hệ đúng người khi dependency gặp sự cố. Nếu chỉ đổi tên owner trong repository hoặc bảng phân công, tài sản có thể vẫn chạy nhưng không còn ai hiểu cách vận hành hoặc chịu trách nhiệm khi kết quả kiểm thử sai lệch.

**Bàn giao quyền sở hữu (ownership handover) là quá trình chuyển trách nhiệm ra quyết định và duy trì một thành phần cùng toàn bộ tài sản vận hành liên quan, có xác nhận của bên giao và bên nhận.** Việc chuyển giao cần giữ nguyên lịch sử phiên bản, quan hệ dependency, trạng thái quality gate, defect backlog và bằng chứng kiểm thử. Mỗi tài sản sau chuyển giao phải có một owner chịu trách nhiệm cuối cùng, phạm vi rõ và đường liên hệ có thể sử dụng.

Bài này trình bày cách xác định phạm vi ownership, lập inventory, phân công trách nhiệm, chuẩn bị kiến thức và quyền truy cập, chuyển giao test suite/CI/environment/data, bảo toàn version lineage, xác minh khả năng vận hành và đóng handover bằng tiêu chí có thể kiểm tra. Nội dung đặt trong bối cảnh tổ chức và vận hành kiểm thử: chuẩn bị môi trường, cấu hình, thực thi, thu thập evidence, phân tích failure và bảo trì test suite.

## 1. Vì sao ownership handover cần một quy trình riêng?

Ownership thường thay đổi do tái cấu trúc tổ chức, chuyển giao sản phẩm, thay đổi vendor, tách/ghép service, thay đổi kiến trúc hoặc điều chỉnh phạm vi trách nhiệm. Những thay đổi này có thể khiến tài liệu, quyền truy cập và kiến thức vận hành phân tán giữa nhiều người.

Nếu không có handover rõ ràng, nhóm nhận có thể gặp:

- Không biết test suite nào là bắt buộc trước release.
- Không biết ai sở hữu pipeline, runner, environment hoặc test data.
- Không thể tái hiện failure vì thiếu seed, configuration hoặc dependency version.
- Defect đang mở không có owner tiếp tục xử lý.
- Quarantine test hết hạn nhưng không ai review.
- Release artifact không còn truy được về commit hoặc build.
- Secret và quyền truy cập vẫn nằm trong tài khoản cá nhân của nhóm cũ.
- Runbook lỗi thời khiến nhóm nhận vận hành sai.
- Không rõ ai được phép thay đổi quality gate hoặc chấp nhận residual risk.

Một handover có kiểm soát giảm thời gian nhóm nhận phải tự khám phá, hạn chế khoảng trống trách nhiệm và giữ cho kết quả kiểm thử có thể giải thích sau khi tổ chức thay đổi.

## 2. Ownership là trách nhiệm, không chỉ là quyền truy cập

Có quyền đọc repository hoặc chạy pipeline không đồng nghĩa với sở hữu thành phần. Owner phải chịu trách nhiệm cho những quyết định và hoạt động như:

- Xác định trạng thái được hỗ trợ và phạm vi thành phần.
- Review và chấp thuận thay đổi thuộc phạm vi của mình.
- Duy trì build, release và compatibility.
- Duy trì test strategy, test suite và quality gate.
- Theo dõi defect, flaky test và maintenance backlog.
- Đảm bảo environment, test data và dependency có người vận hành.
- Giải thích evidence và xử lý failure.
- Điều phối incident và thông báo rủi ro.
- Giữ tài liệu, version metadata và ownership register cập nhật.

Quyền truy cập là điều kiện để thực hiện trách nhiệm. Ownership còn bao gồm năng lực, quyền quyết định, ngân sách/thời gian bảo trì và cơ chế escalation.

## 3. Phân biệt component owner, service owner và test owner

Một hệ thống có thể có nhiều lớp ownership:

| Vai trò | Phạm vi chịu trách nhiệm |
|---|---|
| Service/component owner | Behavior, kiến trúc, dependency, build và vận hành thành phần |
| Test suite owner | Test scope, oracle, test data, stability và bảo trì suite |
| CI/pipeline owner | Pipeline definition, runner, permission, artifact và gate execution |
| Environment owner | Provisioning, configuration, availability và cleanup môi trường |
| Test data owner | Dataset, seed, privacy, refresh và retention |
| Release owner | Release decision, sign-off và residual risk theo policy |
| Product/requirement owner | Expected behavior, acceptance criteria và thay đổi requirement |

Một người có thể giữ nhiều vai trò trong team nhỏ, nhưng register cần ghi từng trách nhiệm riêng. Không mặc định service owner cũng hiểu toàn bộ test infrastructure hoặc test owner có quyền thay đổi production release.

## 4. Xác định chính xác phạm vi bàn giao

Trước khi chuyển giao, xác định ranh giới component:

- Repository, module, package hoặc service nào thuộc phạm vi?
- API, event, database schema và contract nào do component cung cấp?
- Dependency nào do component sử dụng?
- Test suite nào xác minh behavior của component?
- Pipeline, environment và dataset nào cần cho test?
- Runbook, dashboard, alert và release procedure nào liên quan?
- Tài sản nào được chia sẻ với component khác?
- Phần nào vẫn thuộc owner cũ hoặc một platform team?

Tránh mô tả phạm vi bằng tên team chung chung. Handover cần liệt kê tài sản cụ thể và quan hệ giữa chúng để không bỏ sót các thành phần phụ thuộc.

## 5. Các loại thay đổi ownership

| Tình huống | Rủi ro cần kiểm soát |
|---|---|
| Chuyển component giữa hai team | Mất kiến thức, quyền truy cập và backlog |
| Team cũ giải thể hoặc đổi cơ cấu | Không còn người trả lời câu hỏi hoặc duyệt thay đổi |
| Chia một component thành nhiều service | Ranh giới ownership và test responsibility không rõ |
| Gộp nhiều component | Trùng lặp pipeline, test và nguồn dữ liệu |
| Chuyển repository hoặc organization | Lịch sử, permission, webhook và CI integration |
| Thay vendor/nhà cung cấp | Quyền sở hữu dữ liệu, artifact, credential và support |
| Chuyển từ dự án sang vận hành | Thiếu runbook, alert, support model và maintenance budget |
| Chuyển quyền giữa cá nhân | Knowledge concentration và quyền truy cập cá nhân |

Mỗi loại có checklist riêng, nhưng đều cần inventory, owner mới, access transfer, evidence và acceptance.

## 6. Một owner chịu trách nhiệm cuối cùng cho mỗi phạm vi

Có thể có nhiều contributor, reviewer và operator, nhưng mỗi component hoặc tài sản cần một accountable owner rõ ràng. Hai team cùng “đồng sở hữu” mà không phân định quyết định thường dẫn đến tình trạng không ai xử lý khi có sự cố.

Nếu cần chuyển tiếp theo giai đoạn, có thể có một giai đoạn shadow/dual-run. Tuy vậy, phải ghi rõ:

- Ai là accountable owner trong giai đoạn chuyển tiếp.
- Ai đang thực hiện công việc hàng ngày.
- Ai duyệt thay đổi và release.
- Ngày chuyển trách nhiệm chính thức.
- Điều kiện kết thúc dual-run.

Không để hai owner cùng có quyền quyết định cuối cùng trên cùng một gate mà không có quy tắc giải quyết xung đột.

## 7. Dùng RACI để phân định trách nhiệm

RACI có thể giúp làm rõ ai thực hiện và ai chịu trách nhiệm cuối cùng:

- **R – Responsible:** trực tiếp thực hiện.
- **A – Accountable:** chịu trách nhiệm cuối cùng và phê duyệt kết quả.
- **C – Consulted:** được tham vấn.
- **I – Informed:** cần được thông báo.

Ví dụ minh họa:

| Hoạt động | Team giao | Team nhận | QA/Test lead | Platform/Security |
|---|---|---|---|---|
| Lập inventory | R | C | C | C |
| Xác nhận ranh giới component | R | A | C | C |
| Bàn giao test suite | R | A | C | I |
| Chuyển pipeline permission | C | A | I | R |
| Review test coverage | C | A | R | I |
| Chuyển secrets/access | I | A | I | R |
| Chấp nhận residual risk | C | R | C | I |
| Ký xác nhận handover | R | A | C | C |

Mỗi hoạt động nên có đúng một A. RACI phải phản ánh quyền hạn thật của tổ chức; bảng ví dụ không thay thế policy hoặc approval workflow nội bộ.

## 8. Lập ownership inventory

Inventory là nguồn sự thật về những gì đang được chuyển giao. Tối thiểu nên ghi:

- Asset ID và tên.
- Loại asset.
- Repository/module/service.
- Phạm vi chức năng.
- Current owner và incoming owner.
- Criticality và business impact.
- Dependency chính.
- Version hiện tại.
- Environment liên quan.
- Test suite và pipeline liên quan.
- Runbook/documentation.
- Open defect/incident.
- Access/permission cần chuyển.
- Handover status và acceptance evidence.

Không chỉ lập danh sách repository. Một component có thể phụ thuộc vào test dataset, secret, scheduled job, external sandbox hoặc runner do nhóm khác quản lý.

## 9. Inventory cho tài sản kiểm thử

Với test operation, inventory cần cụ thể hơn:

| Tài sản | Thông tin phải bàn giao |
|---|---|
| Test plan/strategy | Scope, risk, test level, entry/exit criteria |
| Test cases/suite | ID, owner, tags, dependencies, critical path |
| Automation framework | Runtime, plugin, version, execution command |
| Test data | Dataset version, seed, generator, namespace, cleanup |
| Fixtures/resources | Lifecycle, owner, startup/readiness/teardown |
| Environment | Endpoint, configuration, topology, provisioning |
| CI/CD | Workflow, runner, variables, secrets reference, gate |
| Evidence | Report location, retention, trace/log correlation |
| Defects | Open items, severity, reproduction, owner, workaround |
| Flaky/quarantine | Attempts, reason, expiry, mitigation, return criteria |
| External dependencies | Provider, sandbox, contract, support contact |
| Documentation | Runbook, troubleshooting, known limitations |

Mỗi asset cần chỉ ra nơi lưu và cách truy cập. Không chép secret vào inventory; chỉ tham chiếu tới secret manager hoặc quy trình cấp quyền.

## 10. Xác định criticality và thứ tự bàn giao

Không phải mọi asset đều có mức rủi ro giống nhau. Phân loại theo:

- Business criticality.
- Security/privacy/data integrity impact.
- Release dependency.
- Tần suất vận hành.
- Mức độ phụ thuộc vào một cá nhân.
- Khả năng khôi phục khi hỏng.
- Mức độ khó tái tạo environment/data.
- Số consumer hoặc service phụ thuộc.

Ưu tiên bàn giao các tài sản có thể chặn release hoặc làm mất khả năng điều tra failure: pipeline gate, release keys/access, test environment, test data và các critical test suite. Helper ít dùng có thể chuyển sau nếu đã ghi rõ owner tạm thời và không ảnh hưởng vận hành.

## 11. Bảo toàn version lineage

Khi đổi owner, không làm mất mối liên hệ giữa source, build, artifact và test evidence. Nhóm nhận cần truy được:

- Repository và branch/tag.
- Commit SHA chứa thay đổi.
- Build ID và artifact checksum.
- Dependency lock/version.
- Database schema/migration version.
- Configuration/feature flag version.
- Test suite revision.
- Test data/dataset version và seed.
- Environment manifest hoặc infrastructure revision.
- Report, run ID và evidence reference.

Nếu chỉ bàn giao branch hiện tại mà không có release tag hoặc artifact provenance, nhóm nhận khó xác định build đang chạy thực tế. Giữ nguyên lịch sử commit và tag; không tạo lại tag cũ để trỏ sang commit khác.

## 12. Quản lý branch, tag và release ownership

Handover cần làm rõ:

- Ai quản lý protected branch và merge rules?
- Ai review thay đổi vào release branch?
- Ai tạo và xác minh release tag?
- Ai duy trì versioning convention?
- Ai phát hành artifact và cập nhật changelog?
- Ai được phép rollback hoặc phát hành hotfix?
- Ai duy trì compatibility matrix?

Trước khi chuyển quyền, ghi nhận branch/tag hiện hành và release đang được hỗ trợ. Sau khi chuyển, nhóm nhận cần xác minh quyền tạo branch, review, tag và release theo policy. Không dùng tài khoản cá nhân của người đã rời nhóm làm owner duy nhất.

## 13. Bàn giao dependency và compatibility

Component thường phụ thuộc vào service, library, database, message broker hoặc provider. Handover phải chỉ ra:

- Dependency trực tiếp và gián tiếp quan trọng.
- Version đang dùng và version được hỗ trợ.
- API/event/schema contract.
- Compatibility constraints.
- Retry/timeout/circuit breaker behavior.
- Sandbox/test endpoint.
- Support owner và escalation path.
- Các thay đổi sắp tới đã biết.

Nhóm nhận cần biết component nào có thể thay đổi độc lập và component nào cần coordinated release. Ghi lại các compatibility test và contract test bảo vệ quan hệ này.

## 14. Bàn giao test suite và test strategy

Test suite không chỉ là thư mục test source. Nhóm nhận cần biết:

- Suite bảo vệ requirement hoặc risk nào.
- Test case nào blocking và non-blocking.
- Smoke, regression, integration, E2E và specialized suite chạy ở đâu.
- Entry/exit criteria của mỗi run.
- Test nào phụ thuộc environment hoặc dữ liệu riêng.
- Test nào đang flaky/quarantined.
- Test nào manual và cần evidence gì.
- Những vùng chưa có coverage.
- Test nào được chạy trước release và ai review kết quả.

Cần có một mapping giữa requirement/component và test suite. Nếu không có mapping, nhóm nhận có thể bỏ sót critical test khi thay đổi pipeline hoặc tái cấu trúc suite.

## 15. Bàn giao quality gate và release decision

Quality gate cần được chuyển giao như một tài sản có policy:

- Điều kiện PASS/FAIL/BLOCKED.
- Suite nào là bắt buộc.
- Ngưỡng coverage hoặc quality metric.
- Cách xử lý skipped, retry và quarantined test.
- Ai có quyền override.
- Evidence bắt buộc cho override.
- Thời hạn và người chấp nhận residual risk.
- Cách thông báo gate failure.
- Quy trình rollback hoặc release hold.

Nhóm nhận phải hiểu trạng thái `PASS_WITH_QUARANTINE` hoặc trạng thái tương đương nếu pipeline hỗ trợ. Không diễn giải một gate xanh là toàn bộ test đã chạy nếu có suite bị skip hoặc quarantine.

## 16. Bàn giao CI/CD và runner

Pipeline ownership bao gồm workflow definition và những thành phần làm workflow thực thi được:

- Pipeline YAML/configuration và reusable workflow.
- Runner pool, labels, image và runtime.
- Build cache và artifact storage.
- Environment variables và configuration references.
- Secret references và service connections.
- Trigger, schedule, concurrency và timeout.
- Test selection, shard và retry policy.
- Report publishing và retention.
- Branch protection/status checks.
- Alert và escalation.

Nhóm nhận cần chạy thử pipeline trên một branch/build được phép và xác minh report, artifact, gate status được tạo đúng. Đọc file pipeline không chứng minh runner và credential còn hoạt động.

## 17. Chuyển giao quyền truy cập và secrets an toàn

Quyền truy cập cần được cấp theo vai trò và nguyên tắc least privilege:

- Repository read/write/admin.
- CI/CD workflow administration.
- Runner administration.
- Artifact registry.
- Environment deployment.
- Test database/schema.
- Secret manager.
- Monitoring/logging/tracing.
- Defect/test management tool.
- External provider sandbox.

Không gửi password, token, private key hoặc cookie trong handover document, chat hay ticket. Chỉ ghi tên secret, nơi lưu, owner, rotation policy và quy trình yêu cầu quyền. Khi chuyển owner, thu hồi quyền cá nhân không còn cần thiết và kiểm tra service account không phụ thuộc vào người cũ.

Nếu cần rotate credential, phối hợp thời điểm và xác minh pipeline/service sau rotation. Không xóa credential cũ trước khi consumer đã chuyển và xác nhận hoạt động.

## 18. Bàn giao environment và cấu hình

Environment cần có mô tả có thể tái tạo:

- Environment name và mục đích.
- Topology và dependency.
- Infrastructure-as-code repository/version.
- Runtime image và toolchain.
- Configuration source.
- Feature flags.
- Endpoint/service discovery.
- Network access và allowlist.
- Provisioning, readiness và teardown procedure.
- Monitoring, logs và known limitations.

Ghi rõ khác biệt giữa local, CI, test, staging và production-like environment. Không đưa secret trực tiếp vào manifest. Nhóm nhận nên thực hiện một lần provision hoặc health check theo runbook để xác nhận có thể vận hành độc lập.

## 19. Bàn giao test data và quyền sở hữu dữ liệu

Test data thường có nhiều owner hơn một repository. Handover cần xác định:

- Dataset nào là synthetic, masked hoặc được cấp phép.
- Nguồn và version của dataset.
- Seed và cách tái tạo.
- Schema/migration compatibility.
- Data refresh schedule.
- Namespace/tenant ownership.
- Retention và cleanup policy.
- Quyền truy cập và privacy constraints.
- Cách khôi phục sau khi data bị nhiễm.
- Data contract với service khác.

Không chuyển dataset có dữ liệu cá nhân nếu nhóm nhận chưa có quyền và cơ chế bảo vệ tương ứng. Dùng dữ liệu synthetic hoặc masked theo policy. Nhóm nhận cần xác minh có thể tạo fixture và cleanup mà không ảnh hưởng dữ liệu của team khác.

## 20. Bàn giao defect, incident và maintenance backlog

Các mục đang mở cần được chuyển kèm ngữ cảnh:

- Defect ID, severity và priority.
- Mô tả symptom và expected/actual.
- Reproduction steps và điều kiện.
- Build, environment, test data và seed.
- Log, trace, stacktrace và evidence link.
- Root cause đã xác nhận hay giả thuyết.
- Workaround và giới hạn.
- Current owner, next action và due date.
- Dependency hoặc team cần phối hợp.

Với flaky test, chuyển toàn bộ attempt history và điều kiện chạy. Với quarantine test, chuyển reason, owner, expiry, mitigation và exit criteria. Không chỉ đổi assignee mà bỏ mất lịch sử phân tích.

## 21. Bàn giao runbook và tri thức vận hành

Runbook cần đủ để người mới thực hiện các thao tác phổ biến mà không phụ thuộc vào người giao:

- Build và chạy test theo từng suite.
- Chuẩn bị/reset environment và data.
- Xem test report và evidence.
- Điều tra assertion/exception/stacktrace.
- Triage failure và phân biệt product/infrastructure/test issue.
- Retry hoặc rerun theo policy.
- Xử lý flaky/quarantine.
- Tạo và cập nhật defect.
- Dừng/khôi phục pipeline khi có incident.
- Release, rollback và escalation.

Runbook cần có ngày cập nhật, version hoặc commit nguồn, owner và bước xác minh. Tài liệu chỉ liệt kê lệnh mà không có expected result và cách xử lý lỗi thường gặp sẽ chưa đủ cho handover.

## 22. Handover theo giai đoạn

Một quy trình có thể chia thành các giai đoạn:

~~~text
Initiate transition
        |
        v
Define scope and accountable owners
        |
        v
Inventory assets, dependencies and risks
        |
        v
Prepare docs, access and version lineage
        |
        v
Knowledge transfer and shadow execution
        |
        v
Incoming team performs independent operation
        |
        v
Review gaps and remediate
        |
        v
Acceptance and ownership effective date
        |
        v
Post-handover monitoring
~~~

Mỗi giai đoạn có đầu ra và người chịu trách nhiệm. Không chuyển trạng thái sang complete chỉ vì cuộc họp handover đã diễn ra; nhóm nhận phải chứng minh có thể thực hiện các hoạt động quan trọng.

## 23. Giai đoạn khởi tạo và xác định ngày hiệu lực

Khi bắt đầu transition, ghi:

- Lý do thay đổi.
- Phạm vi và tài sản liên quan.
- Team/person giao và nhận.
- Accountable owner hiện tại và owner mới.
- Ngày bắt đầu, ngày hiệu lực và giai đoạn overlap.
- Các release/incident/deadline gần kề.
- Rủi ro nếu chuyển giao chậm.
- Người có quyền chấp thuận.

Ngày hiệu lực cần rõ để biết ai chịu trách nhiệm cho change, incident và release phát sinh sau thời điểm đó. Nếu có overlap, ghi rõ cách xử lý issue mở trong giai đoạn chuyển tiếp.

## 24. Knowledge transfer phải có thực hành

Một buổi trình bày tài liệu không đủ để xác nhận knowledge transfer. Nhóm nhận nên thực hiện các thao tác thực tế:

1. Checkout đúng repository/tag.
2. Build đúng artifact.
3. Chạy smoke test.
4. Chuẩn bị test data và environment.
5. Chạy suite bắt buộc.
6. Đọc report và truy vết một failure mẫu.
7. Tạo hoặc cập nhật defect trong công cụ được phép.
8. Kiểm tra pipeline gate và report publishing.
9. Thực hiện cleanup.
10. Tìm đúng owner của dependency và escalation path.

Nhóm giao quan sát và hỗ trợ nhưng để nhóm nhận trực tiếp thực hiện. Điều này bộc lộ sớm các quyền thiếu, bước runbook sai hoặc kiến thức chưa được truyền đạt.

## 25. Shadow, reverse-shadow và dual-run

Có thể dùng ba hình thức:

- **Shadow:** nhóm nhận quan sát nhóm giao thực hiện.
- **Reverse-shadow:** nhóm nhận thực hiện, nhóm giao quan sát và sửa sai.
- **Dual-run:** cả hai nhóm cùng vận hành trong thời gian giới hạn để so sánh kết quả và giảm rủi ro.

Reverse-shadow thường cung cấp bằng chứng tốt hơn về năng lực thực thi. Dual-run cần tránh hai team cùng thay đổi dữ liệu hoặc cấu hình gây race. Chỉ định một người điều phối và một accountable owner cho mỗi tài sản trong suốt giai đoạn này.

Kết thúc overlap cần ghi rõ thời điểm nhóm giao ngừng quyền vận hành hoặc chuyển sang vai trò hỗ trợ theo yêu cầu.

## 26. Xác minh nhóm nhận có thể vận hành độc lập

Một số tiêu chí kiểm tra:

- Có thể checkout và build từ nguồn được bàn giao.
- Có thể tạo artifact và truy provenance.
- Có thể chạy critical test suite.
- Có thể chuẩn bị/reset environment.
- Có thể tạo và cleanup test data.
- Có thể đọc evidence và phân loại failure.
- Có thể xử lý defect/quarantine theo workflow.
- Có thể sửa pipeline/test support trong quyền được cấp.
- Có thể release/rollback nếu thuộc phạm vi.
- Biết contact và escalation path của dependency.
- Không cần dùng credential cá nhân của người giao.

Tiêu chí cần điều chỉnh theo mức trách nhiệm. Nếu nhóm nhận chưa được giao release quyền production, không yêu cầu họ thực hiện thao tác production; thay vào đó, xác minh quyền và quy trình nằm trong phạm vi được ủy quyền.

## 27. Bàn giao khi component bị chia tách

Khi một component tách thành nhiều component, cần xác định lại ownership cho:

- API và event contract.
- Database/table/schema.
- Test suite và test data.
- Pipeline và deployment.
- Shared library.
- Monitoring và alert.
- Defect liên component.
- Runbook và on-call path.

Test có thể kiểm tra nhiều component nhưng vẫn cần một owner cho test case hoặc suite. Nếu suite cần chia theo service boundary, xác định test nào thuộc consumer contract, test nào thuộc provider và ai duy trì end-to-end flow.

Không để test liên component bị bỏ rơi vì mỗi team cho rằng team còn lại sở hữu nó.

## 28. Bàn giao khi component được gộp

Khi nhiều component nhập thành một phạm vi ownership, rà soát:

- Trùng lặp test suite và fixture.
- Nhiều pipeline cùng thực hiện một gate.
- Các version/dependency không đồng nhất.
- Nhiều runbook mô tả quy trình khác nhau.
- Secrets và service accounts trùng hoặc lỗi thời.
- Defect có cùng root cause nhưng được theo dõi riêng.
- Environment và dataset dùng chung có thể gây contention.

Không xóa test hoặc pipeline chỉ vì tên giống nhau. So sánh coverage, oracle, runtime và ownership trước khi hợp nhất. Giữ traceability từ test ID cũ sang test ID mới khi di chuyển.

## 29. Xử lý tài sản dùng chung và shared ownership

Một số tài sản phục vụ nhiều team như runner pool, test data platform, contract suite hoặc shared test-support library. Không nhất thiết chuyển toàn bộ ownership sang team nhận component.

Có thể phân chia:

- Platform team sở hữu hạ tầng dùng chung.
- Component team sở hữu test và cấu hình consumer.
- Data team sở hữu dataset platform hoặc policy.
- QA/test owner sở hữu oracle và suite behavior.
- Security owner quản lý secret/access policy.

Ghi rõ interface giữa các owner: ai mở incident, ai sửa lỗi, ai phê duyệt thay đổi và thời gian phản hồi kỳ vọng. Shared asset không có một accountable owner thường trở thành điểm nghẽn khi failure xảy ra.

## 30. Bảo toàn test evidence và lịch sử

Nhóm nhận cần truy cập được evidence lịch sử theo retention policy:

- JUnit/XML hoặc test report.
- Stacktrace và assertion diff.
- Log/trace reference.
- Screenshot/HAR/video đã sanitize.
- Run ID, build ID và commit SHA.
- Test data version/seed.
- Environment manifest.
- Retry/attempt history.
- Defect và incident links.
- Quality gate decision.

Nếu evidence được lưu trong workspace hoặc bucket của nhóm cũ, chuyển ownership/permission trước khi đóng tài khoản hoặc xóa resource. Kiểm tra link lịch sử từ defect và release report sau khi chuyển. Không sao chép raw evidence chứa secret/PII sang nơi không được phép.

## 31. Handover acceptance criteria

Một handover chỉ nên được chấp nhận khi các điều kiện cần thiết đạt:

| Nhóm | Tiêu chí chấp nhận |
|---|---|
| Scope | Danh sách asset và ranh giới được hai bên xác nhận |
| Ownership | Incoming accountable owner và backup được chỉ định |
| Access | Quyền tối thiểu cần thiết hoạt động; quyền cũ được xử lý |
| Versioning | Source, tag, artifact, dependency và data version truy được |
| Testing | Nhóm nhận chạy được critical suites và hiểu gate |
| Environment | Có thể provision/health-check/cleanup trong scope |
| Data | Dataset, seed, privacy và cleanup được hiểu |
| Defects | Open backlog có owner, severity và next action |
| Evidence | Report lịch sử truy cập được và liên kết còn hoạt động |
| Operations | Runbook, alert, escalation và release procedure sẵn sàng |
| Approval | Bên giao, bên nhận và approver xác nhận theo policy |

Một tiêu chí có thể được đánh dấu `ACCEPTED_WITH_ACTIONS` nếu policy cho phép, nhưng phải có action owner, due date và residual risk được chấp nhận. Không dùng trạng thái đó cho gap làm mất kiểm soát security hoặc release-critical mà chưa có phê duyệt phù hợp.

## 32. Quản lý gap và rủi ro chưa được giải quyết

Không phải mọi gap đều có thể xử lý trước ngày hiệu lực. Ghi rõ:

- Mô tả gap.
- Asset/requirement bị ảnh hưởng.
- Mức độ và khả năng xảy ra.
- Workaround hoặc mitigation.
- Owner chịu trách nhiệm.
- Due date.
- Người chấp nhận residual risk.
- Điều kiện escalation hoặc release hold.

Ví dụ: test suite E2E có thể chạy nhưng evidence storage permission chưa chuyển. Nếu evidence là bắt buộc để audit, đây là gap cần xử lý hoặc có phương án được phê duyệt trước khi nhóm nhận nhận trách nhiệm cuối cùng.

Không ghi chung “cần follow up”. Mỗi gap phải có hành động kiểm chứng được.

## 33. Ví dụ ownership register

~~~yaml
ownership:
  asset_id: checkout-service
  asset_type: service
  scope:
    repository: checkout-service
    test_suites:
      - checkout-smoke
      - checkout-regression
      - checkout-contract
    environments:
      - integration
      - staging

  transition:
    reason: team_reorganization
    effective_at: "2026-12-15"
    status: ACCEPTED

  owners:
    outgoing:
      team: commerce-platform
      accountable: former-service-owner
    incoming:
      team: checkout-engineering
      accountable: checkout-service-owner
      backup: checkout-oncall-lead

  version_lineage:
    repository_ref: main
    release_tag: v4.8.2
    build_id: build-482
    artifact_digest: sha256-example
    test_suite_revision: 91af02c
    dataset_version: checkout-fixtures-v7

  operations:
    pipeline: checkout-ci
    runbook: docs/checkout-runbook
    evidence_store: test-evidence/checkout
    defect_queue: CHECKOUT

  open_items:
    - id: TEST-1842
      type: flaky_test
      owner: checkout-test-owner
      due_date: "2026-12-18"
    - id: INC-502
      type: dependency_incident
      owner: integration-platform
      due_date: "2026-12-13"

  acceptance:
    scope_confirmed: true
    access_verified: true
    critical_suite_executed: true
    environment_verified: true
    evidence_access_verified: true
    signoff:
      outgoing: true
      incoming: true
      approver: true
~~~

Đây là ví dụ minh họa. Tên field, enum và dữ liệu thực tế cần tuân theo ownership registry của tổ chức. Không đưa secret hoặc thông tin cá nhân vào register.

## 34. Mẫu biên bản bàn giao

~~~markdown
# Component ownership handover

## Scope
- Component/service:
- Repository/module:
- Included test suites:
- Environments and dependencies:
- Excluded assets:

## Ownership
- Outgoing accountable owner:
- Incoming accountable owner:
- Backup/secondary contact:
- Effective date:
- Transition/overlap period:

## Version and operations
- Source branch/tag/commit:
- Current release/build/artifact:
- Dependency/schema/dataset versions:
- CI pipeline and quality gate:
- Runbook and evidence location:

## Readiness evidence
- Build verified:
- Critical tests executed:
- Environment/data verified:
- Defect backlog reviewed:
- Access and permissions verified:
- Incident/escalation path verified:

## Open actions and risks
| Item | Impact | Owner | Due date | Mitigation |
|---|---|---|---|---|

## Acceptance
- Outgoing owner:
- Incoming owner:
- Approver:
- Decision: ACCEPTED / ACCEPTED_WITH_ACTIONS / BLOCKED
- Date:
~~~

Biên bản phải trỏ đến evidence và inventory chi tiết, không thay thế chúng. Nếu decision là `BLOCKED`, ghi rõ trách nhiệm tạm thời và điều kiện để tiếp tục.

## 35. Chuyển giao ownership khi người chủ chốt rời nhóm

Khi một cá nhân nghỉ việc hoặc chuyển vai trò, không để tài sản phụ thuộc vào tài khoản, laptop hoặc kiến thức riêng của người đó.

Cần rà soát:

- Repository ownership và code review rules.
- Service account, token và credential rotation.
- Pipeline schedule và personal access token.
- Dashboard, alert và notification recipient.
- Defect/test management ownership.
- Runbook và local scripts chưa được commit.
- Knowledge về failure lặp lại và workaround.
- Backup owner và escalation path.

Credential cần được chuyển qua secret manager hoặc quy trình cấp lại; không chuyển password bằng email/chat. Chạy xác minh sau khi thu hồi quyền cá nhân để phát hiện automation vẫn phụ thuộc tài khoản cũ.

## 36. Theo dõi sau ngày hiệu lực

Handover không kết thúc ngay khi hai bên ký. Trong giai đoạn ổn định sau chuyển giao, theo dõi:

- Pipeline success/failure và thời gian chạy.
- Critical test suite completion.
- Environment availability.
- Test data refresh và cleanup.
- Defect aging và incident response.
- Quarantine age/expiry.
- Release delay do thiếu quyền hoặc kiến thức.
- Evidence completeness.
- Các câu hỏi/escalation phát sinh từ nhóm nhận.

Đặt thời gian review phù hợp với criticality. Các vấn đề phát hiện sau ngày hiệu lực cần có owner mới xử lý, đồng thời nhóm cũ hỗ trợ theo thỏa thuận transition nếu còn trong giai đoạn overlap.

## 37. Chỉ số đánh giá chất lượng handover

Có thể theo dõi:

- Tỷ lệ asset có incoming accountable owner.
- Tỷ lệ asset có runbook và version lineage.
- Tỷ lệ critical suite được nhóm nhận chạy độc lập.
- Số quyền truy cập còn thiếu hoặc dư.
- Số open defect không có owner.
- Số quarantine test quá hạn.
- Số pipeline failure do credential/configuration bị bỏ sót.
- Thời gian từ ngày hiệu lực đến khi nhóm nhận vận hành độc lập.
- Số incident do knowledge gap sau handover.

Metric dùng để tìm điểm yếu của quy trình, không nên trở thành mục tiêu làm đẹp bằng cách đóng ticket hoặc đánh dấu test PASS khi chưa có evidence.

## 38. Các lỗi bàn giao thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ đổi team owner trong repository | Pipeline, data và defects vẫn không có owner | Handover inventory theo asset |
| Không bàn giao version lineage | Không biết build đang chạy từ đâu | Ghi commit/tag/build/digest/test revision |
| Chuyển quyền trước khi kiểm tra | Nhóm nhận không thể vận hành | Reverse-shadow và acceptance evidence |
| Hai team cùng accountable | Quyết định bị trì hoãn hoặc xung đột | Một A cho mỗi phạm vi |
| Bỏ quên test quarantine | Coverage gap kéo dài | Chuyển owner, expiry và mitigation |
| Chuyển secrets qua tài liệu | Rò credential | Secret manager và rotation |
| Chỉ trình bày mà không thực hành | Kiến thức không được xác nhận | Nhóm nhận tự chạy pipeline/test |
| Không có interim owner | Incident phát sinh trong khoảng trống | Ghi owner tạm thời và effective date |
| Xóa resource nhóm cũ quá sớm | Mất evidence hoặc automation | Xác minh dependency trước khi revoke/delete |

## 39. Checklist hoàn tất ownership handover

~~~markdown
# Ownership handover checklist

## Scope and accountability
- [ ] Component, repository và asset boundary đã được xác nhận
- [ ] Incoming accountable owner và backup được chỉ định
- [ ] RACI và ngày hiệu lực được ghi
- [ ] Tài sản dùng chung có owner/interface rõ

## Version and dependencies
- [ ] Branch, tag, commit và release hiện hành được ghi
- [ ] Build ID, artifact digest và dependency versions truy được
- [ ] Schema, configuration và dataset version được ghi
- [ ] API/event contract và compatibility constraints được bàn giao

## Testing and operations
- [ ] Test strategy, critical suites và quality gate được bàn giao
- [ ] CI pipeline, runner và artifact storage được xác minh
- [ ] Environment provisioning và cleanup được thực hành
- [ ] Test data, seed, namespace và privacy policy rõ
- [ ] Defect, flaky test và quarantine backlog có owner
- [ ] Evidence lịch sử truy cập được
- [ ] Runbook, alert và escalation path cập nhật

## Access and security
- [ ] Incoming team có least-privilege access cần thiết
- [ ] Service account và secret ownership được xác minh
- [ ] Credential rotation hoàn tất nếu cần
- [ ] Quyền cá nhân cũ được thu hồi đúng thời điểm
- [ ] Không có secret/PII trong handover record

## Acceptance and stabilization
- [ ] Nhóm nhận tự build và chạy critical test
- [ ] Nhóm nhận đọc và phân tích được evidence mẫu
- [ ] Open risks có mitigation, owner và due date
- [ ] Outgoing và incoming owner xác nhận
- [ ] Approver chấp thuận theo policy
- [ ] Post-handover review được lên lịch
~~~

Điều chỉnh checklist theo phạm vi component, loại environment và quyền hạn của nhóm nhận. Những mục không áp dụng cần ghi lý do.

## 40. Nguyên tắc kết luận

Bàn giao quyền sở hữu khi nhóm hoặc thành phần thay đổi cần chuyển giao đầy đủ trách nhiệm, quyền truy cập, tri thức vận hành và lịch sử phiên bản. Repository ownership chỉ là một phần; test suite, quality gate, pipeline, runner, environment, test data, dependency, evidence, defect và runbook cũng phải có owner rõ.

Một handover đáng tin cậy bắt đầu bằng inventory và RACI, bảo toàn commit/tag/build/artifact/test-data lineage, cấp quyền an toàn, thực hành reverse-shadow và xác minh nhóm nhận có thể vận hành độc lập. Các gap chưa xử lý phải có interim owner, mitigation, due date và người chấp nhận residual risk. Mỗi phạm vi cần một accountable owner và ngày hiệu lực cụ thể.

Chuỗi truy vết nên duy trì từ **ownership change request → scope/inventory → RACI and incoming owner → version/access/knowledge transfer → independent operation evidence → open-risk acceptance → sign-off/effective date → post-handover monitoring**. Nhờ vậy việc thay đổi tổ chức không làm đứt quãng hoạt động kiểm thử, mất lịch sử quyết định hoặc để component không có người chịu trách nhiệm.

