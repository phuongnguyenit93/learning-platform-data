# Thời gian lưu giữ phù hợp với điều tra và yêu cầu tổ chức

Trong module `DEVSECOPS_PIPELINE_SECURITY`, log và bằng chứng giúp tổ chức xác định mã nào đã chạy, ai đã cấp hoặc sử dụng quyền, artifact nào được tạo, kiểm tra nào đã đạt và nội dung nào đã được triển khai. Những dữ liệu này chỉ hữu ích khi còn tồn tại, có thể truy xuất và giữ được tính toàn vẹn vào thời điểm cần điều tra. Nếu xóa quá sớm, nhóm có thể không xác định được phạm vi compromise hoặc chứng minh quyết định phát hành. Nếu giữ mọi dữ liệu vô thời hạn, chi phí, rủi ro lộ thông tin và nghĩa vụ bảo vệ dữ liệu sẽ tăng.

Thời gian lưu giữ cần được thiết kế theo mục đích, mức độ rủi ro, yêu cầu pháp lý/hợp đồng, khả năng điều tra và chính sách dữ liệu của tổ chức. Không có một con số chung phù hợp cho mọi loại log. CI run log, cloud audit, runner telemetry, registry events, SBOM, provenance, approval và deployment record có giá trị cũng như vòng đời khác nhau. Mỗi loại cần có owner, thời hạn, cách lưu, điều kiện legal hold, quyền truy cập và quy trình xóa rõ ràng.

## 1. Vì sao retention là một kiểm soát bảo mật?

Retention là thời gian và cách thức dữ liệu được giữ trước khi hết hạn hoặc bị xóa theo chính sách. Trong CI/CD, retention không chỉ phục vụ debug. Nó là một phần của khả năng truy vết supply chain, ứng phó sự cố, kiểm toán và chứng minh artifact được phát hành theo quy trình.

Giữ log quá ngắn có thể gây ra các vấn đề:

- Alert xuất hiện sau nhiều ngày nhưng log runner hoặc CI đã hết hạn.
- Không xác định được commit, action revision, actor hoặc runner đã tạo artifact.
- Không thể đối chiếu thời điểm credential được cấp, sử dụng và thu hồi.
- Không biết tag registry đã trỏ đến digest nào tại thời điểm phát hành.
- Không chứng minh được security gate đã chạy trên artifact digest nào.
- Không truy được service nào đã tiêu thụ package hoặc image bị nghi vấn.
- Không đủ bằng chứng để điều tra hành động trái phép hoặc xác minh rollback.

Giữ dữ liệu quá lâu cũng có rủi ro:

- Log có thể chứa thông tin cá nhân, source fragment, đường dẫn nội bộ hoặc dữ liệu nhạy cảm.
- Credential vô tình bị ghi vào log tiếp tục tồn tại trong nhiều bản sao và backup.
- Kho evidence trở thành mục tiêu có giá trị cao nếu quyền truy cập quá rộng.
- Chi phí lưu trữ, indexing, backup và truy vấn tăng nhanh.
- Dữ liệu cũ không còn mục đích hợp lệ nhưng vẫn bị sử dụng ngoài ngữ cảnh ban đầu.
- Việc xóa dữ liệu theo yêu cầu hoặc theo hợp đồng trở nên khó thực hiện.

Retention tốt phải cân bằng khả năng điều tra với tối thiểu hóa dữ liệu. Mỗi loại dữ liệu cần một mục đích cụ thể và thời hạn được phê duyệt; không dùng “có thể hữu ích sau này” làm lý do duy nhất để giữ vô hạn.

## 2. Xác định mục đích sử dụng trước khi đặt thời hạn

Không nên bắt đầu bằng câu hỏi “giữ bao nhiêu ngày?”. Trước tiên cần xác định dữ liệu hỗ trợ quyết định hoặc hoạt động nào. Mục đích khác nhau có thể yêu cầu thời hạn và độ chi tiết khác nhau.

Các mục đích thường gặp:

- **Điều tra sự cố:** tái dựng timeline, xác định actor, commit, runner, credential, artifact và deployment bị ảnh hưởng.
- **Phát hiện và cảnh báo:** phân tích hành vi bất thường, tương quan sự kiện và phát hiện truy cập trái phép.
- **Kiểm toán pipeline:** chứng minh workflow, approval, security gate và release policy đã được thực thi.
- **Truy xuất nguồn gốc artifact:** liên kết digest với source, builder, materials, signer và deployment.
- **Vận hành và khắc phục lỗi:** tìm nguyên nhân build/test/deploy thất bại và so sánh trạng thái trước/sau.
- **Yêu cầu hợp đồng hoặc quy định:** đáp ứng thời hạn lưu giữ, khả năng cung cấp và kiểm soát dữ liệu theo nghĩa vụ áp dụng.
- **Hỗ trợ khách hàng hoặc tranh chấp:** xác định release nào đã được giao hoặc triển khai và các quyết định liên quan.

Một log có thể phục vụ nhiều mục đích, nhưng cần xác định mục đích chính và các mục đích phụ được phép. Nếu một bản log được dùng cho điều tra, không tự động mở rộng quyền sử dụng sang phân tích hiệu suất nhân viên hoặc mục đích không liên quan.

## 3. Phân loại log và bằng chứng trong CI/CD

Các nguồn log có cấu trúc, mức độ nhạy cảm và giá trị điều tra khác nhau. Phân loại giúp đặt retention riêng thay vì áp dụng một TTL cho cả hệ thống.

| Nhóm dữ liệu | Ví dụ | Giá trị điều tra |
|---|---|---|
| CI orchestration | Workflow run, job, step, event, actor, ref, approval, cancel/rerun | Xác định logic và người kích hoạt pipeline |
| Source control | Commit, PR review, branch/tag change, ruleset audit | Xác định source revision và thay đổi được phê duyệt |
| Runner telemetry | Runner ID, image, process, lifecycle, network, cleanup | Xác định môi trường thực thi và dấu hiệu compromise |
| Identity/IAM | OIDC claims, role/session, token issuance/revocation, IAM/RBAC changes | Xác định quyền được cấp và hành động của principal |
| Secret manager | Secret access metadata, key rotation, policy change | Xác định ai truy cập secret và khi nào |
| Dependency/registry | Package download, push/pull/delete, tag movement, mirror sync | Truy vết nguồn package và artifact |
| Build record | Source SHA, workflow revision, builder, toolchain, materials, invocation | Tái dựng quá trình tạo artifact |
| Security evidence | SAST/SCA/secret/image/IaC scan, test report, policy result | Chứng minh kiểm tra nào đã chạy và kết quả |
| SBOM/provenance/signature | Component inventory, attestation, signer, certificate, transparency reference | Xác minh nội dung và nguồn gốc artifact |
| Deployment/control plane | Approval, deployment ID, resource change, rollout, rollback | Xác định digest đã được triển khai và nơi chạy |
| Runtime/security telemetry | Audit ứng dụng, workload, network, admission, alert | Xác định tác động sau triển khai |
| Incident/evidence record | Timeline, decision log, exported evidence, chain of custody | Tái dựng sự cố và quyết định ứng phó |

Không phải mọi hệ thống đều phát ra đầy đủ các trường trên. Ghi rõ nguồn nào được bật, nguồn nào thiếu và giới hạn của dữ liệu. Không coi việc thiếu log là bằng chứng hành động không xảy ra.

## 4. Xây dựng retention schedule theo mức độ rủi ro

Retention schedule là bảng quy định loại dữ liệu, mục đích, owner, thời hạn, nơi lưu, quyền truy cập và hành động khi hết hạn. Schedule cần được phê duyệt bởi owner kỹ thuật và các bộ phận chịu trách nhiệm về bảo mật, quyền riêng tư, pháp lý hoặc compliance theo cơ cấu tổ chức.

Các yếu tố quyết định thời hạn:

- Mức độ đặc quyền của hệ thống phát sinh log.
- Khả năng phát hiện sự cố muộn và thời gian trung bình trước khi phát hiện.
- Mức độ nghiêm trọng nếu mất dữ liệu điều tra.
- Chu kỳ release, support window và vòng đời artifact.
- Nghĩa vụ pháp lý, hợp đồng, tiêu chuẩn hoặc yêu cầu khách hàng thực sự áp dụng.
- Khả năng lưu trữ an toàn, truy vấn và bảo toàn tính toàn vẹn.
- Mức độ nhạy cảm và lượng dữ liệu cá nhân/secret có thể xuất hiện.
- Chi phí lưu trữ, indexing, backup và phục hồi.
- Nhu cầu legal hold hoặc điều tra đang mở.

Một schedule cần nêu rõ thời điểm bắt đầu tính retention. Ví dụ, log CI có thể tính từ lúc run kết thúc; audit event có thể tính từ lúc event được tạo; artifact evidence có thể tính từ ngày release hoặc ngày artifact ngừng được hỗ trợ. Nếu không xác định mốc bắt đầu, các hệ thống có thể xóa dữ liệu sớm hơn dự kiến.

## 5. Mẫu retention matrix để tổ chức điều chỉnh

Bảng sau là mẫu thiết kế, không phải thời hạn bắt buộc hoặc tư vấn pháp lý. Tổ chức cần điền thời hạn sau khi đánh giá yêu cầu áp dụng, mức độ rủi ro, khả năng lưu trữ và phê duyệt nội bộ.

| Loại dữ liệu | Mục đích chính | Retention cần xác định | Owner điển hình |
|---|---|---|---|
| CI run/job logs | Điều tra workflow và build | Theo mức rủi ro repo và khả năng phát hiện muộn | CI/CD Platform |
| Source/review audit | Truy vết commit, PR, branch/tag | Theo yêu cầu audit và vòng đời sản phẩm | Repository Platform |
| Runner security logs | Điều tra host và process | Theo độ đặc quyền và thời gian incident detection | Runner/Platform Security |
| IAM/OIDC/cloud audit | Truy vết session và API action | Theo mức độ quan trọng của identity và nghĩa vụ audit | IAM/Cloud Security |
| Registry access logs | Truy vết package/artifact | Theo vòng đời artifact và khả năng phát hiện supply-chain attack | Registry Owner |
| SBOM/provenance/signature | Xác minh artifact và nguồn gốc | Gắn với vòng đời artifact, support và deployment | Release/Supply-chain Security |
| Test/scan reports | Chứng minh gate | Gắn với artifact digest và thời hạn hỗ trợ/release | Product Security/QA |
| Deployment/approval records | Chứng minh ai deploy gì, ở đâu | Theo vòng đời service và yêu cầu change/audit | SRE/Service Owner |
| Runtime security telemetry | Điều tra tác động sau deploy | Theo mức độ rủi ro và mục đích giám sát | Security Operations |
| Incident evidence | Điều tra và hậu kiểm | Theo case, legal hold và policy incident | Incident/Security Owner |

Trong schedule thực tế, mỗi hàng cần bổ sung: thời hạn cụ thể, mốc bắt đầu, storage class, encryption, immutable setting, access group, legal hold behavior, deletion method, backup handling và bằng chứng hoàn tất xóa. Nếu một loại dữ liệu phục vụ nhiều mục đích với thời hạn khác nhau, xác định bản nào là record chính và bản nào chỉ là bản sao tạm.

## 6. Dùng thời hạn theo tier thay vì một TTL chung

Có thể tổ chức dữ liệu theo tier để cân bằng chi phí và khả năng truy xuất. Tier là cách phân loại vận hành, không thay thế retention schedule.

| Tier | Dữ liệu phù hợp | Cách lưu gợi ý |
|---|---|---|
| Hot | Log mới, cảnh báo đang xử lý, dữ liệu cần truy vấn nhanh | Search/index store có giới hạn truy cập và TTL ngắn hơn |
| Warm | Log cần tra cứu thường xuyên trong điều tra hoặc audit | Object storage/analytics store với truy vấn có kiểm soát |
| Cold/archive | Bằng chứng ít truy cập nhưng cần giữ theo policy | Kho archive mã hóa, metadata/index tối thiểu, quy trình restore |
| Legal hold/evidence vault | Evidence của incident hoặc tranh chấp đang mở | Kho riêng, quyền rất hẹp, immutable/versioned và audit truy cập |

Khi chuyển tier, không được vô tình xóa metadata hoặc làm mất liên kết giữa log, run ID, artifact digest và incident. Cần kiểm tra thời gian restore từ archive có đáp ứng yêu cầu điều tra không. Dữ liệu được giữ nhưng không thể khôi phục kịp thời có thể không đáp ứng mục đích vận hành.

Không giữ mọi log ở hot tier chỉ vì tiện truy vấn. Ngược lại, không chuyển evidence đang được điều tra sang archive mà không thông báo cho incident owner hoặc kiểm tra khả năng truy cập.

## 7. Đồng bộ retention giữa các nguồn liên quan

Một cuộc điều tra source-to-deploy cần liên kết nhiều nguồn. Nếu CI log còn nhưng registry audit đã bị xóa, nhóm có thể không xác định được artifact nào đã được publish. Nếu deployment record hết hạn trước provenance, khó chứng minh digest nào đang chạy.

Các nguồn cần đồng bộ về thời hạn hoặc có cách lưu liên kết lâu dài:

- CI run/job record với workflow revision và source commit.
- Source control audit với PR, tag và commit history.
- Runner log với runner image, instance ID và job ID.
- Identity audit với OIDC claims, principal và session ID.
- Registry event với artifact digest và producer run.
- SBOM/provenance/signature với artifact digest.
- Security gate evidence với scanner/database/policy version.
- Approval và deployment record với digest, environment và resource ID.

Không nhất thiết mọi raw log phải có cùng thời hạn. Tuy nhiên, các record tối thiểu cần đủ để duy trì liên kết và xác minh quyết định trong suốt vòng đời artifact/service. Nếu raw log hết hạn trước, giữ một record audit đã được chuẩn hóa, có hash và reference đến nguồn gốc theo policy.

## 8. Giữ bằng chứng artifact theo vòng đời phát hành

Artifact có thể được phát hành, triển khai, hỗ trợ trong nhiều năm và tiếp tục bị ảnh hưởng bởi advisory mới. SBOM, provenance, chữ ký và release record cần được quản lý cùng vòng đời artifact.

Với mỗi artifact release, nên giữ:

- Digest và package/image coordinates.
- Source repository, commit SHA và workflow revision.
- Builder identity, build run ID và materials/dependency metadata.
- SBOM cùng digest của SBOM.
- Provenance/attestation và chữ ký xác minh được.
- Test, SAST, SCA, image scan và policy evidence cần thiết.
- Approval, release ref, environment và deployment record.
- Thời điểm publish, promote, deploy, deprecate và end-of-support.
- Incident/quarantine record nếu artifact từng bị ảnh hưởng.

Không chỉ giữ file report trong CI artifact store với TTL ngắn nếu sản phẩm được hỗ trợ lâu hơn. Cần một kho release evidence bền vững, được kiểm soát quyền và gắn với digest. Khi artifact bị thay thế hoặc ngừng hỗ trợ, giữ record lịch sử theo schedule; không xóa bằng chứng chỉ vì tag không còn được dùng.

## 9. Retention của CI logs và workflow metadata

CI logs có thể chứa command, path, dependency URL, event input, actor, environment name và một số dữ liệu nhạy cảm nếu workflow ghi sai. Cần lưu đủ để điều tra nhưng giảm nguy cơ log trở thành kho secret thứ hai.

Thiết kế:

- Bật audit cho workflow dispatch, permission changes, environment approvals, runner registration và workflow file changes nếu nền tảng hỗ trợ.
- Ghi run ID, attempt, job ID, actor, event, ref, commit SHA và workflow revision.
- Ghi action/reusable workflow resolved SHA hoặc digest thực tế.
- Ghi runner ID/group/image digest và thời gian thực thi.
- Ghi artifact/cache references và producer/consumer links.
- Redact secret và hạn chế in environment hoặc command chứa dữ liệu nhạy cảm.
- Export audit quan trọng sang kho độc lập nếu retention của nền tảng không đáp ứng yêu cầu.
- Đặt TTL cho log thô và retention riêng cho release/audit record đã chuẩn hóa.

Không giả định retention mặc định của CI provider đáp ứng yêu cầu tổ chức. Kiểm tra giới hạn gói dịch vụ, repository settings, organization policy, loại log và khả năng export. Một số loại audit event có thời hạn hoặc khả năng truy cập khác với job log thông thường.

## 10. Retention của runner và host telemetry

Runner logs có giá trị cao khi điều tra persistence, credential exposure hoặc lateral movement. Tuy nhiên, runner ephemeral có thể bị xóa nhanh và log cục bộ có thể biến mất khi instance kết thúc.

Nên chuyển log cần thiết ra khỏi runner theo thời gian gần thực:

- Runner registration, deregistration và job assignment.
- Instance/image provisioning, patch và configuration drift.
- Process/service execution metadata theo chính sách được phép.
- Authentication, privilege escalation và access đến metadata/secret endpoint.
- Network egress, DNS/proxy và kết nối tới registry/control plane.
- Workspace/cache lifecycle và cleanup result.
- Container/VM lifecycle, snapshot reference và termination event.

Không gửi toàn bộ file workspace hoặc memory dump vào log tập trung theo mặc định. Dữ liệu đó có thể chứa source proprietary, secret hoặc dữ liệu người dùng. Chỉ thu thập sâu khi có căn cứ incident và quy trình phê duyệt. Log thường nhật nên ưu tiên metadata cần thiết để xác định runner, job, thời điểm và hành vi.

## 11. Retention của IAM, OIDC và secret access audit

Identity audit giúp xác định principal nào đã nhận quyền và gọi API nào. Đây thường là bằng chứng quan trọng để đánh giá phạm vi compromise.

Các sự kiện cần xem xét lưu giữ:

- OIDC token issuance/exchange metadata: issuer, audience, subject, repository/workflow/ref claims và thời điểm.
- Assume-role/session creation, session ID, principal, role và expiry.
- IAM/RBAC policy, trust relationship, service account và role binding changes.
- Secret manager access metadata, secret version access và rotation/revocation events.
- API calls thay đổi registry, runner, deployment, network hoặc identity.
- Failed authorization và access từ principal không thường gặp.

Không lưu token bearer, private key hoặc secret value dạng rõ trong audit. Giữ key ID, secret version ID, principal, request ID và access metadata. Với OIDC, lưu claims đã được xác minh theo chính sách và tránh lưu toàn bộ token nếu không có mục đích hợp lệ. Kiểm tra retention của cloud provider và export các event quan trọng sang hệ thống tập trung nếu cần.

## 12. Retention của registry, package và artifact events

Registry logs hỗ trợ xác định package nào được push, kéo, xóa hoặc retag. Đối với supply-chain incident, lịch sử tag và digest có thể quan trọng hơn tên version.

Giữ các metadata phù hợp:

- Registry/repository/namespace và package coordinates.
- Artifact digest, manifest digest, tag/version và size.
- Principal/token identity, client và source network metadata theo policy.
- Push, pull, overwrite, delete, retag, replication và quarantine events.
- Thời điểm tạo, promote, deprecate và xóa artifact.
- Producer run/job ID và provenance reference nếu được tích hợp.
- Consumer/deployment reference khi có thể liên kết.

Retention cần bao phủ khoảng thời gian artifact có thể còn được sử dụng. Nếu image vẫn chạy production, việc tag hết hạn không có nghĩa evidence có thể xóa ngay. Duy trì deployment inventory và liên kết digest để biết artifact đã rời registry nhưng vẫn tồn tại trong runtime.

## 13. Retention của security scan và vulnerability database context

Scan report cần đi cùng phiên bản công cụ, rule set và dữ liệu nền. Nếu chỉ giữ kết quả `passed` mà không lưu scanner/database context, sau này khó giải thích vì sao artifact được cho phép phát hành.

Mỗi scan evidence nên ghi:

- Subject: source commit/tree digest, lockfile/SBOM digest hoặc artifact/image digest.
- Scanner name/version và scan options.
- Rule/policy version và exclusions.
- Vulnerability database timestamp/version hoặc source snapshot.
- Finding, severity, status, exception và remediation reference.
- Thời điểm scan, workflow/run ID và identity tạo report.
- Report digest/signature hoặc reference trong evidence store.

Giữ report gốc và lịch sử finding theo schedule. Khi database cập nhật, tạo kết quả đánh giá mới; không ghi đè report cũ. Điều này giúp chứng minh quyết định tại thời điểm release và xác định artifact cũ có bị advisory mới ảnh hưởng hay không.

## 14. Legal hold và preservation hold

Legal hold hoặc preservation hold là yêu cầu tạm ngừng xóa một tập dữ liệu liên quan đến điều tra, tranh chấp, yêu cầu cơ quan có thẩm quyền hoặc quy trình nội bộ được phê duyệt. Nó có thể ghi đè lịch xóa thông thường trong phạm vi được xác định.

Quy trình cần có:

- Người có thẩm quyền yêu cầu và phê duyệt hold.
- Phạm vi dữ liệu, hệ thống, repository, identity, artifact và khoảng thời gian liên quan.
- Lý do, incident/case ID và ngày bắt đầu.
- Các bản sao, backup, archive và export cần giữ.
- Owner chịu trách nhiệm áp dụng hold ở từng hệ thống.
- Xác nhận lifecycle/TTL job không xóa dữ liệu thuộc hold.
- Audit việc truy cập, sao chép, chuyển giao và gỡ hold.
- Điều kiện và người phê duyệt khi hold kết thúc.

Không tự suy diễn nghĩa vụ legal hold hoặc thời hạn pháp lý. Legal/compliance owner cần xác định phạm vi và yêu cầu áp dụng cho tổ chức. Khi nhận hold, dừng deletion trong phạm vi được chỉ định và ghi nhận hệ thống nào chưa thể bảo đảm. Không mở rộng hold sang toàn bộ dữ liệu không liên quan nếu không có căn cứ.

## 15. Xử lý backup, replica và bản sao

Xóa dữ liệu khỏi primary store không đồng nghĩa dữ liệu đã biến mất. Log có thể tồn tại trong replica, snapshot, backup, search index, export, local download hoặc cache.

Retention schedule cần nêu rõ:

- Primary store và các replica.
- Backup frequency, backup retention và restore behavior.
- Snapshot/versioning/object lock.
- Search index và data lake copy.
- Export cho vendor hoặc hệ thống analytics.
- Bản tải xuống cục bộ và cache.
- Cách xử lý khi có legal hold.
- Khi nào bản sao được purge hoặc hết vòng đời backup.

Nếu dữ liệu cần xóa theo policy, xác định liệu backup có thể được purge ngay hay sẽ hết hạn theo chu kỳ. Nếu không thể xóa tức thời, dữ liệu cần được cách ly, hạn chế restore/access và ghi thời điểm dự kiến biến mất theo chính sách. Khi restore backup, áp dụng lại deletion marker và legal hold state để tránh hồi sinh dữ liệu đã hết hạn hoặc thuộc phạm vi hạn chế.

## 16. Bảo vệ tính toàn vẹn của log và evidence trong thời gian lưu

Retention chỉ có giá trị khi dữ liệu không bị sửa hoặc xóa trái phép. Kho log/evidence cần tách quyền ghi, đọc, quản trị và xóa.

Các biện pháp:

- Gửi log từ nguồn đến collector/kho độc lập với runner và workflow tạo log.
- Dùng transport bảo vệ và xác thực nguồn gửi.
- Mã hóa dữ liệu khi truyền và khi lưu theo baseline tổ chức.
- Phân quyền theo role, repository, environment và incident scope.
- Dùng versioning, append-only hoặc immutable/WORM storage khi phù hợp.
- Bật audit cho truy cập, export, thay đổi retention và deletion.
- Tính hash/checksum cho evidence export; ký hoặc bảo vệ manifest nếu yêu cầu.
- Tách quyền quản trị storage khỏi quyền tạo log của pipeline.
- Kiểm tra integrity và khả năng phục hồi định kỳ.

Immutable storage giúp chống sửa/xóa trong thời hạn khóa, nhưng không tự chứng minh log ban đầu chính xác hoặc đầy đủ. Cần xác minh nguồn, clock, collector và pipeline gửi log. WORM/object lock cũng phải được cấu hình đúng chế độ, thời hạn và quyền quản trị; một cấu hình sai có thể khiến dữ liệu bị xóa sớm hoặc bị khóa quá lâu.

## 17. Đồng bộ thời gian và metadata để điều tra được

Log được giữ lâu nhưng thiếu timestamp, timezone hoặc object ID vẫn khó sử dụng. Các hệ thống CI, runner, registry, cloud và deployment cần có đồng hồ đồng bộ và metadata tương quan.

Nên chuẩn hóa:

- Lưu timestamp theo UTC hoặc ISO 8601 có offset.
- Giữ timestamp gốc và timezone nếu nguồn không dùng UTC.
- Ghi event time và ingestion time khi có độ trễ chuyển log.
- Dùng request ID, run ID, job ID, trace ID, principal/session ID và digest để tương quan.
- Ghi source system, schema version và collector identity.
- Theo dõi clock drift của runner và host quan trọng.
- Không ghi đè timestamp nguồn khi chuẩn hóa dữ liệu.

Nếu đồng hồ runner lệch, timeline có thể đặt sai thứ tự credential access và artifact upload. Ghi độ lệch đã biết và đối chiếu với nguồn thời gian tin cậy. Khi dữ liệu cũ thiếu metadata, ghi rõ giới hạn thay vì tự thêm giá trị ước lượng như thể là dữ liệu gốc.

## 18. Quyền truy cập và tối thiểu hóa dữ liệu

Kho log có thể chứa thông tin nhạy cảm hơn ứng dụng thông thường. Quyền truy cập cần dựa trên nhiệm vụ và phạm vi, không cấp toàn bộ log cho mọi developer.

Phân quyền gợi ý:

- Developer: xem log build/test của repository mà họ được phép làm việc.
- Service owner: xem deployment và runtime evidence của service.
- Security responder: truy cập evidence liên quan incident được giao.
- Auditor: read-only theo phạm vi và thời gian kiểm toán.
- Storage operator: quản lý nền tảng lưu trữ nhưng không mặc định đọc nội dung nhạy cảm.
- Retention administrator: thay đổi lifecycle policy qua approval và audit riêng.

Áp dụng masking/redaction cho secret, token, PII và source fragment không cần thiết. Tuy nhiên, không redaction theo cách làm mất object ID hoặc dữ liệu cần cho điều tra. Nếu cần giữ bản gốc nhạy cảm, đặt trong evidence vault có quyền hẹp và tạo bản redacted riêng cho truy cập rộng hơn.

Không dùng retention như lý do để lưu mọi environment variable, request body hoặc workspace archive. Thu thập theo mục đích, giảm trường dữ liệu, giới hạn nội dung và ghi nhận lý do khi cần giữ dữ liệu nhạy cảm.

## 19. Tự động hóa lifecycle và deletion có kiểm soát

Lifecycle policy giúp áp dụng retention nhất quán, nhưng cần tránh xóa nhầm evidence đang được điều tra hoặc artifact còn được triển khai.

Một quy trình lifecycle nên:

1. Gắn data class và retention start time khi dữ liệu được tạo.
2. Gán owner và storage location.
3. Kiểm tra legal hold/incident hold trước khi hết hạn.
4. Chuyển tier nếu schedule yêu cầu.
5. Thông báo owner trước deletion khi dữ liệu quan trọng sắp hết hạn.
6. Xóa hoặc purge theo phương thức được phê duyệt.
7. Xử lý replica, index, backup và export theo schedule.
8. Ghi deletion record tối thiểu: object reference, policy version, thời điểm và kết quả.
9. Kiểm tra mẫu để xác nhận dữ liệu đã hết hạn thực sự không còn truy cập được.

Không cho phép pipeline job tự đặt retention vô hạn hoặc tự kéo dài thời hạn cho artifact của mình. Thay đổi retention policy cần owner, review và audit. Nếu deletion thất bại, ghi trạng thái pending/error và giao owner khắc phục; không báo hoàn tất chỉ vì lifecycle job đã chạy.

## 20. Ví dụ retention policy dạng khai báo

Ví dụ YAML sau minh họa cấu trúc policy. Các giá trị `REVIEW_WITH_OWNER` là placeholder, không phải thời hạn khuyến nghị hay nghĩa vụ pháp lý.

```yaml
retention_policy:
  version: pipeline-evidence-v1
  timezone: UTC
  classes:
    ci_execution_logs:
      purpose: incident-investigation-and-operations
      owner: ci-platform
      retention: REVIEW_WITH_OWNER
      start_event: workflow_run_completed
      storage_tier: hot_then_archive
      legal_hold_supported: true
      redact_secrets: true
    identity_audit:
      purpose: privileged-access-investigation
      owner: iam-security
      retention: REVIEW_WITH_OWNER
      start_event: event_created
      storage_tier: warm_then_archive
      legal_hold_supported: true
    release_evidence:
      purpose: artifact-provenance-and-release-audit
      owner: supply-chain-security
      retention: REVIEW_WITH_OWNER
      start_event: artifact_published
      storage_tier: archive
      immutable: true
      legal_hold_supported: true
  deletion:
    check_legal_hold: true
    record_result: true
    include_replicas_and_backups: true
```

Đây là schema minh họa; cần chuyển thành cấu hình mà storage platform thực tế hỗ trợ. `immutable: true` phải được triển khai bằng cơ chế storage tương ứng, không chỉ là metadata. `REVIEW_WITH_OWNER` phải được thay bằng thời hạn được phê duyệt. Không đưa policy này vào production trước khi xác minh behavior của lifecycle, archive, replica và legal hold.

## 21. Ví dụ kiểm tra trước khi xóa dữ liệu hết hạn

Pseudocode sau minh họa deletion guard. Nó không phải API của một cloud provider.

```text
for object in retention_candidates:
    policy = policy_for(object.data_class)
    age = now_utc() - object.retention_start

    if age < policy.retention_period:
        continue

    if legal_hold_service.is_held(object.reference):
        record(object, state="held", reason="legal-hold")
        continue

    if incident_service.is_preservation_required(object.reference):
        record(object, state="held", reason="incident-preservation")
        continue

    verify_owner_and_scope(object, policy)
    delete_from_primary_and_managed_copies(object)
    verify_deletion_result(object)
    record(object, state="deleted", policy_version=policy.version)
```

Trong triển khai thực tế, `legal_hold_service` và `incident_service` phải là nguồn có xác thực và audit; deletion job không được tự bỏ qua hold. Cần xác định behavior cho backup không thể xóa tức thời và ghi thời hạn purge. Nếu kiểm tra hold hoặc owner scope không khả dụng, dừng deletion đối với đối tượng đó thay vì mặc định không có hold.

## 22. Đáp ứng yêu cầu pháp lý, hợp đồng và kiểm toán

Yêu cầu retention có thể đến từ pháp luật, hợp đồng khách hàng, tiêu chuẩn nội bộ, yêu cầu kiểm toán hoặc điều tra cụ thể. Phạm vi và thời hạn phụ thuộc tổ chức, khu vực pháp lý, loại dữ liệu và vai trò của tổ chức. Không nên áp dụng một thời hạn được tìm thấy trên internet cho mọi log mà không có xác nhận từ legal/compliance owner.

Quy trình quản trị:

- Lập inventory loại log/evidence và nơi lưu.
- Xác định data owner, data controller/processor role nếu có liên quan và classification.
- Thu thập yêu cầu áp dụng từ legal, privacy, compliance, security và hợp đồng.
- Ghi nguồn yêu cầu, phạm vi dữ liệu, thời hạn và ngày review.
- Xác định legal hold, access, export và deletion behavior.
- Kiểm tra khả năng đáp ứng yêu cầu truy xuất trong thời hạn quy định.
- Lưu bằng chứng cấu hình retention và kết quả kiểm tra.
- Review khi sản phẩm, thị trường, hợp đồng hoặc nghĩa vụ thay đổi.

Nếu yêu cầu mâu thuẫn, ví dụ một nghĩa vụ yêu cầu giữ bằng chứng trong khi yêu cầu khác yêu cầu xóa dữ liệu cá nhân, chuyển cho legal/privacy owner đánh giá phạm vi, minimization, pseudonymization hoặc tách dữ liệu. Không tự giải quyết xung đột bằng cách giữ tất cả hoặc xóa tất cả.

## 23. Kiểm tra khả năng truy xuất và phục hồi evidence

Retention chỉ có ích nếu nhóm có thể tìm và đọc dữ liệu khi cần. Archive có thể rẻ nhưng thời gian restore dài; index có thể hết hạn trước object store; encryption key có thể bị rotate hoặc mất.

Kiểm tra định kỳ:

- Truy vấn được bằng run ID, commit SHA, artifact digest, principal/session ID và deployment ID.
- Archive restore hoạt động và đáp ứng thời gian điều tra mục tiêu.
- Schema/version cũ vẫn có thể parse hoặc có migration path.
- Encryption key và quyền truy cập archive còn hợp lệ.
- Index/reference không trỏ đến object đã bị xóa.
- Evidence hash/checksum có thể xác minh.
- Backup restore không làm mất legal hold/deletion marker.
- Owner trực và quy trình cấp quyền khẩn cấp được xác định.

Thực hiện restore test bằng bản sao hoặc dữ liệu thử nghiệm, không thay đổi evidence gốc. Ghi thời gian tìm kiếm, restore và xác minh. Nếu một nguồn log không thể truy xuất trong thời gian cần thiết, đánh giá lại storage tier, indexing hoặc cách export evidence quan trọng.

## 24. Xử lý incident khi log sắp hết hạn

Nếu incident được phát hiện gần thời điểm log hết hạn, cần nhanh chóng xác định nguồn nào có thể bị xóa tự động và áp dụng preservation hold đúng phạm vi.

Các bước:

1. Xác định incident ID, khoảng thời gian và object/reference liên quan.
2. Liệt kê CI logs, runner telemetry, identity audit, registry events, artifact evidence và deployment records.
3. Kiểm tra retention deadline, archive tier và backup expiry.
4. Yêu cầu hold theo thẩm quyền, ghi scope và owner.
5. Xác nhận lifecycle job đã loại trừ đối tượng được hold.
6. Export evidence quan trọng vào kho điều tra có access control, hash và chain of custody.
7. Kiểm tra replica, index, backup và bản export khác.
8. Ghi dữ liệu đã hết hạn hoặc không thể khôi phục như evidence gap.
9. Sau incident, gỡ hold có phê duyệt và đưa dữ liệu trở lại schedule phù hợp.

Không kéo dài retention toàn bộ hệ thống chỉ vì một incident nếu có thể xác định object scope. Ngược lại, không chỉ giữ CI job log mà bỏ sót cloud audit hoặc registry event có liên quan. Incident owner cần xác nhận tập evidence đủ để tái dựng source-to-deploy.

## 25. Những lỗi retention thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Một TTL cho mọi loại log | Dữ liệu quan trọng có thể hết hạn sớm hoặc dữ liệu nhạy cảm bị giữ quá lâu | Dùng retention matrix theo data class và mục đích |
| Chỉ dựa vào mặc định của CI provider | Audit/runner/approval log có thể có retention khác nhau | Kiểm tra từng nguồn và export khi cần |
| Không xác định retention start time | Hệ thống tính thời hạn không nhất quán | Định nghĩa event bắt đầu theo từng data class |
| Giữ log nhưng không giữ artifact digest/provenance | Không liên kết được log với nội dung đã phát hành | Giữ release evidence theo digest và run ID |
| Giữ raw log vô thời hạn | Tăng chi phí và rủi ro lộ dữ liệu | Mục đích rõ, TTL, archive và minimization |
| Xóa primary nhưng quên replica/backup/index | Dữ liệu vẫn tồn tại ngoài dự kiến | Quản lý lifecycle trên toàn bộ bản sao |
| Lifecycle job bỏ qua legal hold | Có thể xóa bằng chứng đang được bảo toàn | Kiểm tra hold trước deletion và audit kết quả |
| Immutable storage không đúng cấu hình | Evidence có thể bị xóa hoặc bị khóa quá lâu | Kiểm tra mode, retention period và quyền admin |
| Không đồng bộ thời gian | Timeline điều tra sai thứ tự | UTC/offset, event time, ingestion time và clock monitoring |
| Không có owner cho data class | Không ai chịu trách nhiệm retention và deletion | Gán owner và review định kỳ |
| Không kiểm tra restore | Evidence tồn tại nhưng không truy xuất được | Diễn tập search/restore/integrity verification |
| Không giữ lịch sử scanner/database | Không giải thích được quyết định gate trong quá khứ | Lưu tool, rule, database và policy version |
| Ghi secret vào log rồi giữ lâu | Mở rộng phạm vi credential exposure | Redact, hạn chế access, rotate và giữ bản điều tra có kiểm soát |

## 26. Checklist xây dựng và vận hành retention schedule

- [ ] Inventory mọi nguồn log/evidence trong chuỗi source-to-deploy.
- [ ] Mỗi data class có mục đích, owner, classification và retention start event.
- [ ] Thời hạn được xác định theo rủi ro, nhu cầu điều tra và yêu cầu tổ chức đã xác nhận.
- [ ] Không áp dụng một TTL chung cho CI, IAM, runner, registry, artifact và deployment evidence.
- [ ] Có retention matrix bao gồm primary, replica, index, archive, backup và export.
- [ ] SBOM, provenance, signature, scan/test evidence và approval gắn với artifact digest được lưu theo vòng đời release.
- [ ] Log có run ID, commit SHA, workflow revision, runner ID, principal/session và timestamp phù hợp.
- [ ] Thời gian được chuẩn hóa, giữ timezone/offset và phân biệt event time với ingestion time.
- [ ] Secret, token, private key và PII được tối thiểu hóa/redact theo policy.
- [ ] Kho evidence có encryption, access control, audit và integrity protection.
- [ ] Legal hold/incident preservation có quy trình, owner và kiểm tra trước deletion.
- [ ] Lifecycle xử lý replica, backup, index và bản export; không chỉ primary store.
- [ ] Deletion được ghi nhận và có xác minh kết quả.
- [ ] Thay đổi retention policy cần review/approval và có version.
- [ ] Archive restore, search, checksum và key recovery được kiểm tra định kỳ.
- [ ] Có quy trình xử lý incident khi log sắp hết hạn.
- [ ] Khoảng trống retention/telemetry được ghi nhận và có kế hoạch khắc phục.

Retention phù hợp giúp tổ chức giữ đủ bằng chứng để tái dựng hoạt động pipeline mà vẫn kiểm soát chi phí và rủi ro dữ liệu. Hãy phân loại CI logs, identity audit, runner telemetry, registry events, artifact evidence và deployment records theo mục đích; gán owner, mốc bắt đầu và thời hạn được phê duyệt; đồng bộ liên kết giữa commit, run, digest và environment; đồng thời bảo vệ dữ liệu bằng access control, integrity, legal hold và deletion có kiểm chứng. Khi cần điều tra, nhóm phải tìm và xác minh được bằng chứng trong thời gian yêu cầu; khi hết mục đích lưu giữ, dữ liệu phải được xử lý theo lifecycle đã phê duyệt thay vì giữ hoặc xóa tùy tiện.
