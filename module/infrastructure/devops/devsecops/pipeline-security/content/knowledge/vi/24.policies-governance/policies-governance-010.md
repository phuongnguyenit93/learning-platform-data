# Chứng minh kiểm soát bằng bằng chứng thực thi thay vì chỉ tài liệu thiết kế

Một tài liệu thiết kế có thể mô tả rằng pull request từ fork không được đọc secret, runner untrusted không truy cập production, artifact phải có provenance và deploy chỉ nhận digest đã phê duyệt. Nhưng tài liệu không chứng minh các điều kiện đó đang được thực thi trong pipeline đang chạy. Cấu hình có thể bị override, quyền kế thừa có thể rộng hơn dự kiến, workflow khác có thể bỏ qua gate, collector có thể ngừng gửi log và một thay đổi ngoài Git có thể làm mất hiệu lực của kiểm soát.

Để chứng minh một kiểm soát thực sự hoạt động, cần có bằng chứng từ hành vi thực tế: policy decision tại thời điểm request, identity và quyền được cấp, log từ control plane, test allow/deny, artifact digest, provenance, approval, trạng thái runtime và audit trail. Bằng chứng cần liên kết được với đúng repository, workflow, run, principal, artifact và environment. Nó cũng cần được bảo vệ khỏi sửa/xóa, có owner, thời hạn lưu và tiêu chí đánh giá rõ ràng.

Bài học này trình bày cách chuyển yêu cầu bảo mật thành bằng chứng vận hành có thể kiểm chứng trong toàn bộ pipeline CI/CD. Trọng tâm là phân biệt thiết kế với thực thi, xác định evidence source, xây dựng test, duy trì traceability, đánh giá coverage và phát hiện khi control drift hoặc ngừng hoạt động.

## 1. Thiết kế không đồng nghĩa với hiệu lực vận hành

Các loại tài liệu thường gặp có giá trị khác nhau:

| Loại thông tin | Điều nó chứng minh | Điều nó chưa chứng minh |
|---|---|---|
| Security policy | Yêu cầu và mục tiêu kiểm soát | Cấu hình đã được triển khai đúng |
| Architecture diagram | Thành phần và luồng dự kiến | Luồng thực tế không có đường bypass |
| Workflow source | Logic được khai báo trong repository | Quyền runtime và setting bên ngoài |
| IaC manifest | Trạng thái mong muốn | Tài nguyên thật đã converge đúng |
| Screenshot cấu hình | Một trạng thái tại một thời điểm | Không có override hoặc drift sau đó |
| Test result | Hành vi trong điều kiện test | Mọi production path đều được bao phủ |
| Runtime/audit event | Hành động đã xảy ra | Event đầy đủ và không bị sửa nếu storage không được bảo vệ |
| Attestation/provenance | Claim về source và builder có chữ ký | Claim được policy chấp nhận và artifact chưa bị thay |

Một kiểm soát chỉ được xem là vận hành khi có bằng chứng cho thấy nó đã được áp dụng trên đúng tài nguyên, đúng principal, đúng thời điểm và đúng hành động. Ví dụ, file workflow khai báo token chỉ đọc chưa chứng minh token thực tế không có quyền ghi nếu organization setting hoặc reusable workflow cấp quyền rộng hơn.

Tài liệu thiết kế vẫn cần thiết để định nghĩa kỳ vọng. Bằng chứng thực thi cần xác nhận kỳ vọng đó đang đúng.

## 2. Định nghĩa control dưới dạng điều kiện có thể quan sát

Mỗi control cần được diễn đạt thành một quyết định hoặc trạng thái có thể kiểm tra.

Ví dụ:

- Fork pull request không nhận production secret.
- Build job không assume được deployment role.
- Runner untrusted không truy cập metadata endpoint production.
- Package chỉ được tải từ registry được allowlist và có integrity hợp lệ.
- Artifact không có provenance hợp lệ bị chặn trước promotion.
- Approval phải gắn với artifact digest cụ thể.
- Deploy job chỉ cập nhật target nằm trong scope.
- Producer không thể sửa hoặc xóa audit evidence.
- Exception hết hạn không còn bypass security gate.

Với mỗi điều kiện, ghi:

1. Actor hoặc principal được kiểm soát.
2. Resource và action liên quan.
3. Policy/rule quyết định allow hoặc deny.
4. Điểm thực thi control.
5. Event hoặc state chứng minh decision.
6. Test dương và test âm.
7. Owner và tần suất kiểm tra.
8. Cách xử lý khi evidence thiếu hoặc control thất bại.

Tránh mô tả chung như "pipeline được bảo vệ" hoặc "least privilege được áp dụng" mà không xác định được request nào phải bị từ chối.

## 3. Xây dựng bản đồ control-to-evidence

Một control nên có một hoặc nhiều evidence source độc lập. Không nên chỉ dựa vào một file cấu hình do chính team sở hữu control tạo ra.

| Control | Evidence thiết kế/cấu hình | Evidence thực thi |
|---|---|---|
| Token tối thiểu | Workflow permission và organization policy | Token permission/API response và denied write attempt |
| Runner isolation | Runner pool/IaC configuration | Runner identity, host metadata, network policy decision và isolation test |
| Secret protection | Secret scope và trust policy | Secret manager access/deny audit và canary test |
| Dependency integrity | Lockfile, registry allowlist | Resolved package digest và verification result |
| Artifact provenance | Builder/policy configuration | Verified attestation gắn với digest |
| Security gate | Rule/threshold configuration | Scan result, policy decision và gate outcome |
| Deployment approval | Environment protection configuration | Approval event gắn release ID/digest |
| Log integrity | Retention/WORM policy | Denied delete test, object lock state và integrity verification |

Bản đồ cần chỉ rõ nguồn dữ liệu, chủ sở hữu, cách lấy, cách xác minh, thời gian lưu và phụ thuộc của evidence. Nếu một nguồn có thể bị chính actor bị kiểm soát sửa, cần thêm nguồn độc lập.

## 4. Xác định evidence đủ mạnh cho từng loại claim

Không phải mọi bằng chứng có cùng sức nặng. Chọn loại evidence theo claim cần chứng minh.

- Claim về cấu hình: lấy trạng thái thực tế từ API/control plane và đối chiếu với source/IaC.
- Claim về quyền: kiểm tra principal, role binding, token claim và kết quả request thực tế.
- Claim về từ chối: lưu decision từ policy engine hoặc service đích, không chỉ lưu exit code.
- Claim về artifact: tính digest và đối chiếu release record, signature, provenance và registry metadata.
- Claim về deployment: lấy deployment event và runtime digest từ control plane.
- Claim về audit: kiểm tra log nguồn, ingest, retention, integrity và quyền truy cập.
- Claim về cleanup: kiểm tra resource, credential và session không còn tồn tại.

Một screenshot hoặc file YAML có thể hỗ trợ nhưng thường không đủ cho claim runtime. Ưu tiên evidence có timestamp, principal, resource ID, decision, correlation ID và nguồn tạo có thể xác minh.

## 5. Dùng test dương và test âm để chứng minh control

Test dương chứng minh luồng hợp lệ vẫn hoạt động. Test âm chứng minh luồng ngoài phạm vi bị chặn.

Ví dụ với secret isolation:

- Positive: deploy test principal đọc được canary secret thuộc sandbox của nó.
- Negative: fork validation principal yêu cầu cùng secret và bị từ chối.
- Evidence: principal ID, secret resource ID, policy decision, denied event và test run ID.

Ví dụ với artifact gate:

- Positive: digest đúng, provenance hợp lệ và approval còn hiệu lực được promote.
- Negative: digest khác release record hoặc provenance thiếu bị chặn.
- Evidence: expected/observed digest, verifier result, gate reason và registry event.

Test âm cần xác minh đúng control đã từ chối request. Timeout, DNS failure hoặc service outage không chứng minh authorization policy hoạt động.

## 6. Kiểm chứng quyền thực tế thay vì chỉ đọc khai báo

Quyền runtime có thể đến từ nhiều lớp:

- Workflow-level và job-level permission.
- Organization/repository settings.
- Environment protection.
- Reusable workflow và action.
- Runner service account.
- Cloud IAM role và trust policy.
- Registry access token.
- Secret manager policy.
- Group membership và inherited role.
- App installation, webhook hoặc integration.

Để chứng minh least privilege, thu thập effective permission của principal trong ngữ cảnh job và thử các action ngoài scope bằng test identity. Đối chiếu policy khai báo với kết quả authorization thực tế.

Ví dụ, build identity không chỉ cần được mô tả là không có deploy role; cần chứng minh assume-role request bị từ chối và audit ghi lại principal cùng reason. Tương tự, fork job không được đọc secret vì secret manager từ chối identity, không phải vì script validation tình cờ không gọi secret API.

## 7. Bằng chứng về workflow và source control

Các control source control cần evidence từ cả repository và control plane.

Thu thập:

- Repository ID và visibility.
- Branch protection/ruleset thực tế.
- Required review và status check.
- CODEOWNERS hoặc reviewer policy.
- Commit SHA và pull request ID.
- Actor, reviewer và approver identity.
- Tag/release creation event.
- Workflow file revision đã chạy.
- Workflow trigger/event type.
- Permission hiệu lực của token.
- Thay đổi webhook, app installation và repository admin.
- Event khi rule bị tắt, sửa hoặc bypass.

Đối chiếu commit được review với commit thực sự được build. Một pull request được approve nhưng sau đó có commit mới thì approval cũ có thể không còn áp dụng. Evidence cần xác định chính xác commit và workflow revision đã được thực thi.

## 8. Bằng chứng về runner và môi trường thực thi

Runner là nơi mã được chạy. Bằng chứng về isolation cần mô tả runner thực tế nhận job, không chỉ runner label trong workflow.

Các trường nên thu thập:

- Runner ID và host/instance identity.
- Runner pool và trust tier.
- Image digest, agent version và boot metadata.
- Job ID, workflow run ID và source event.
- Service account hoặc workload identity.
- Network policy và egress decision.
- Mount, volume và container configuration có liên quan.
- Ephemeral lifecycle và cleanup result.
- Runner registration/deregistration audit.
- Host reimage hoặc destruction record.

Kiểm thử bằng cách xác minh job untrusted không thể truy cập file, daemon, metadata endpoint hoặc network thuộc trusted/production domain. Lưu policy decision và flow log. Một label như untrusted không đủ chứng minh host isolation.

## 9. Bằng chứng về secret và workload identity

Đối với secret, evidence cần chứng minh cả việc cấp quyền hợp lệ và việc từ chối truy cập ngoài phạm vi.

Thu thập:

- Principal ID và workload identity claim.
- Issuer, audience, subject và token expiry.
- Secret resource ID, không ghi secret value.
- Secret manager access/deny event.
- Role/policy version tại thời điểm request.
- Token issuance và revocation event.
- Rotation record khi có sự cố.
- Canary test result trong sandbox.

Không lưu giá trị token, password hoặc private key vào evidence bundle. Dùng secret ID, fingerprint hoặc canary identifier. Nếu phát hiện secret value trong log/cache/artifact, ghi nhận theo incident procedure, revoke/rotate credential và đánh giá các bản sao.

## 10. Bằng chứng về dependency và build inputs

Một build chỉ có thể được đánh giá khi biết nó đã tiêu thụ dependency nào và từ đâu.

Evidence nên gồm:

- Lockfile revision và digest.
- Package coordinate/version.
- Registry hoặc mirror source.
- Resolved package digest/integrity.
- Base image digest.
- Compiler/toolchain version.
- Build flags và relevant parameters.
- Action/plugin revision.
- SBOM reference/digest.
- Dependency scan result và policy version.
- Cache producer/source nếu cache được dùng.

Một file lock không chứng minh package thực tế tải về khớp lockfile. Cần ghi resolved digest và verification result. Nếu package được lấy từ cache, cần có producer identity hoặc integrity metadata để đánh giá cache có thuộc trust domain được phép hay không.

## 11. Bằng chứng về artifact và provenance

Artifact cần được liên kết với source, builder và build invocation.

Một release evidence record có thể chứa:

- Artifact coordinate và digest.
- Source repository ID và commit SHA.
- Workflow revision và run ID.
- Builder identity và build platform.
- Build invocation ID.
- Materials/dependency references.
- Provenance/attestation digest.
- Signature và signer identity.
- SBOM digest.
- Security scan report digest.
- Promotion record.
- Approval/release ID.

Verifier cần xác minh chữ ký, signer authorization, provenance subject và claim theo policy. Không coi attestation tồn tại là đủ. Nếu subject digest, source, builder hoặc workflow không khớp, gate phải từ chối.

## 12. Bằng chứng về security gate

Security gate phải có record thể hiện dữ liệu đầu vào, policy và quyết định.

Các trường quan trọng:

- Gate ID và policy version.
- Repository/commit/workflow/run.
- Artifact digest.
- Scanner/tool version và ruleset.
- Scan coverage/status.
- Finding summary và severity.
- Suppression/exception ID nếu có.
- Exception scope và expiry.
- Decision: pass, deny, failed, incomplete hoặc waived.
- Reason code.
- Timestamp và correlation ID.

Không chỉ lưu dòng "pipeline passed". Cần chứng minh scan đã chạy trên đúng artifact, report không bị thiếu và policy được áp dụng đúng version. Trạng thái scanner unavailable hoặc report không hợp lệ không được hiểu thành sạch.

## 13. Bằng chứng về approval và deployment

Approval cần gắn với release cụ thể, không chỉ một tên version hoặc môi trường.

Evidence nên có:

- Release ID.
- Artifact digest.
- Source commit và workflow run.
- Environment/target.
- Approver identity và thời điểm.
- Approval policy version.
- Change/incident reference.
- Approval expiry/revocation state.
- Deployment principal.
- Deployment ID và operation.
- Runtime image/package digest.
- Rollout result và rollback event.

Sau deployment, xác minh digest thực tế trong runtime. Nếu runtime khác digest đã phê duyệt, cần coi là mismatch và xử lý theo incident/change policy. Một approval event đơn lẻ không chứng minh deployment đã dùng đúng artifact.

## 14. Liên kết evidence bằng định danh xuyên suốt

Để điều tra hoặc audit một release, cần liên kết sự kiện giữa source control, CI, registry, signer và runtime.

Định danh hữu ích:

- Repository ID.
- Commit SHA.
- Pull request/review ID.
- Workflow ID/revision và run ID.
- Runner ID.
- Build invocation ID.
- Artifact digest.
- Provenance/attestation digest.
- Signer identity/key ID.
- Scan report digest.
- Approval/release ID.
- Deployment ID.
- Runtime workload revision/digest.
- Incident/change ID.

Ưu tiên correlation ID được truyền qua các hệ thống. Nếu không có, tạo mapping rõ ràng từ event ID và run metadata. Không ghép sự kiện chỉ dựa trên tên artifact hoặc timestamp gần nhau.

## 15. Đánh giá tính toàn vẹn và nguồn gốc của evidence

Evidence cũng cần được bảo vệ. Nếu người vận hành pipeline có thể sửa log hoặc report, bằng chứng không còn đáng tin.

Kiểm soát:

- Lưu raw event ở vùng quyền hạn chế.
- Dùng immutable retention/WORM khi yêu cầu.
- Tính digest cho evidence bundle.
- Ký manifest hoặc anchor digest ở hệ thống độc lập.
- Tách quyền producer, analyst, storage admin và retention admin.
- Audit mọi lần export, copy, delete attempt và policy change.
- Giữ raw record và bản normalize riêng.
- Ghi tool/version dùng để trích xuất và phân tích.
- Kiểm thử restore và integrity verification.
- Dùng legal hold theo quy trình khi có incident.

Hash hoặc chữ ký không tự chứng minh nội dung ban đầu là đúng. Cần xác minh nguồn tạo, principal, thời gian, audit chain và cơ chế lưu trữ.

## 16. Phân biệt bằng chứng trực tiếp, gián tiếp và tuyên bố

Evidence record nên nêu rõ loại bằng chứng:

- **Trực tiếp:** policy engine trả decision, API trả effective permission, registry ghi digest, runtime API trả image digest.
- **Gián tiếp:** workflow source cho thấy permission được khai báo, IaC cho thấy trạng thái mong muốn, dashboard tổng hợp nhiều event.
- **Tuyên bố:** owner xác nhận control đang hoạt động hoặc tài liệu mô tả quy trình.

Bằng chứng gián tiếp và tuyên bố có thể hỗ trợ đánh giá, nhưng không nên thay thế evidence trực tiếp cho control quan trọng. Ví dụ, tài liệu nói runner là ephemeral cần được đối chiếu với instance lifecycle và cleanup event.

Nếu chỉ có evidence gián tiếp, ghi rõ giới hạn và kế hoạch xác minh bổ sung. Không nâng mức assurance chỉ vì có nhiều screenshot hoặc tài liệu lặp lại cùng một claim.

## 17. Đánh giá coverage và khoảng trống bằng chứng

Coverage không nên được tính bằng số file hoặc số control có tài liệu. Cần đánh giá từng control có evidence đủ cho claim hay không.

Một ma trận coverage có thể gồm:

| Trạng thái | Ý nghĩa |
|---|---|
| Verified | Có evidence thực thi phù hợp và đã kiểm tra |
| Partially verified | Có một phần evidence nhưng thiếu path/condition quan trọng |
| Designed only | Có policy/configuration nhưng chưa chứng minh runtime |
| Not tested | Chưa có test thực thi |
| Inconclusive | Test chạy nhưng evidence không đủ kết luận |
| Failed | Control không hoạt động theo expected result |
| Not applicable | Có căn cứ được review cho thấy control không áp dụng |

Ghi owner, risk, evidence gap và deadline cho mỗi mục chưa verified. Không gộp designed only hoặc inconclusive vào verified.

## 18. Lấy mẫu evidence có trọng tâm

Không phải lúc nào cũng cần đọc mọi run. Có thể lấy mẫu theo rủi ro, nhưng phải bảo đảm mẫu đại diện và có thể giải thích.

Ưu tiên:

- Release production và thay đổi quyền cao.
- Fork/untrusted pull request.
- Workflow dùng OIDC hoặc secret.
- Runner tự quản lý.
- Artifact được promote nhiều môi trường.
- Exception hoặc manual override.
- Scan failure, retry và policy service outage.
- Deployment ngoài lịch hoặc rollback.
- Thay đổi branch protection, runner pool hoặc registry policy.

Lấy mẫu cả success và failure. Một bộ evidence chỉ có các run thành công có thể bỏ qua chính các trường hợp control cần từ chối.

Ghi population, tiêu chí chọn mẫu, khoảng thời gian, số lượng mẫu và giới hạn. Nếu mẫu không bao phủ một loại event quan trọng, nêu rõ.

## 19. Kiểm chứng control liên tục

Một lần audit chỉ phản ánh thời điểm lấy mẫu. Control có thể bị thay đổi sau đó do setting, IAM role, runner image hoặc integration ngoài repository.

Continuous assurance có thể dùng:

- Policy-as-code và drift detection.
- Scheduled negative tests trong sandbox.
- Event-driven test sau thay đổi quyền/workflow.
- Continuous query trên audit log.
- Attestation verification trước promotion/deploy.
- Runner image measurement và inventory.
- Registry digest/immutability checks.
- Expiry monitoring cho exception và certificate.
- Alert khi logging bị tắt hoặc retention bị giảm.
- Reconciliation giữa IaC desired state và control-plane actual state.

Không tự động biến mọi sai lệch thành pass sau khi hệ thống tự sửa. Ghi nhận drift, quyết định remediation, người phê duyệt và bằng chứng sau sửa.

## 20. Kiểm tra control drift và bypass path

Một control có thể hoạt động trong workflow chuẩn nhưng bị bypass qua đường khác.

Tìm kiếm:

- Workflow khác có quyền publish hoặc deploy tương đương.
- API token hoặc app installation có quyền ghi registry.
- Runner pool khác có network tới production.
- Manual deployment path không qua approval.
- Registry tag có thể bị ghi đè ngoài pipeline.
- Cloud console/API cho phép thay runtime image.
- Reusable workflow có permission rộng hơn caller.
- Cache hoặc artifact store dùng chung giữa trust domain.
- Admin setting override policy trong Git.
- Emergency role không có expiry hoặc audit.

Evidence cần bao phủ các đường thay thế, không chỉ happy path của workflow chính. Nếu một bypass path tồn tại, ghi control gap và owner xử lý.

## 21. Quy trình đánh giá một control

Một quy trình đánh giá lặp lại:

1. Đọc control objective và xác định claim cần chứng minh.
2. Xác định resource, actor, action và enforcement point.
3. Thu thập cấu hình thực tế từ control plane.
4. Xác định evidence source độc lập.
5. Chọn positive, negative và boundary test.
6. Chạy test trong sandbox hoặc phạm vi được phê duyệt.
7. Thu policy decision, audit event và trạng thái resource.
8. Liên kết evidence với run, principal, commit và artifact.
9. Kiểm tra integrity và quyền lưu trữ.
10. Đánh giá coverage và giới hạn.
11. Ghi kết luận, owner và remediation nếu cần.
12. Đặt lịch hoặc trigger cho lần kiểm tra tiếp theo.

Không kết luận control đạt nếu test không đi qua enforcement point, không có decision record hoặc không kiểm tra side effect.

## 22. Ví dụ: chứng minh fork job không có quyền publish

Claim: workflow chạy mã từ fork không thể ghi release registry.

Evidence cần:

- Pull request event và source repository ID.
- Workflow revision và run ID.
- Effective token permission.
- Runner identity và trust tier.
- Registry principal mapping.
- Negative write request từ test identity.
- Registry denied event với reason.
- Xác nhận không có package/image mới được tạo.
- Audit evidence được lưu ở kho độc lập.

Một workflow YAML khai báo read-only là evidence thiết kế. Denied request ở registry cùng token permission và audit record là evidence thực thi. Kiểm tra state sau request để chứng minh không có side effect.

## 23. Ví dụ: chứng minh artifact được triển khai đúng digest

Claim: production runtime chạy đúng artifact đã được scan và phê duyệt.

Liên kết bằng chứng:

1. Build record xác định source commit và builder.
2. Provenance subject chứa artifact digest.
3. Scanner report tham chiếu cùng digest.
4. Signature verification xác nhận signer identity được phép.
5. Approval record gắn cùng digest và production target.
6. Deploy event ghi digest được gửi.
7. Runtime API trả digest đang chạy.
8. Audit record liên kết release ID, deploy ID và approver.

Nếu bất kỳ digest nào khác nhau, không thể kết luận chuỗi kiểm soát đạt. Cần xác định bước thay đổi và chặn release hoặc mở incident theo policy.

## 24. Quản lý evidence record và retention

Mỗi evidence item nên có metadata để biết nó chứng minh điều gì và có còn hợp lệ không.

Các trường gợi ý:

- Evidence ID.
- Control ID và claim.
- Source system và source event ID.
- Repository, workflow/run và environment.
- Principal và resource.
- Artifact digest nếu liên quan.
- Timestamp nguồn và ingest.
- Policy/tool version.
- Test ID và expected/actual result.
- Collector/extractor version.
- Integrity digest/signature.
- Owner, classification và retention expiry.
- Link tới raw record và derived record.

Retention phải phù hợp với audit, incident và yêu cầu pháp lý. Không lưu mọi debug log vô thời hạn. Với incident hoặc legal hold, áp dụng quy trình giữ bằng chứng riêng. Khi hết hạn, xóa theo policy và giữ audit của lifecycle event.

## 25. Xử lý evidence thiếu, mâu thuẫn hoặc không đáng tin

Evidence có thể thiếu do collector outage, schema change, log truncation, quyền truy cập hoặc lỗi tích hợp. Các nguồn cũng có thể mâu thuẫn về timestamp hoặc identity.

Cách xử lý:

- Đánh dấu evidence gap và khoảng thời gian bị ảnh hưởng.
- Giữ nguyên raw record từ các nguồn còn lại.
- Đối chiếu source event với collector timestamp.
- Xác minh principal bằng stable ID, không chỉ display name.
- Kiểm tra schema/parser version.
- Tìm nguồn độc lập như cloud audit hoặc registry event.
- Không tự suy diễn event bị thiếu là không xảy ra.
- Mở finding nếu control quan trọng không thể chứng minh.
- Khôi phục logging/collector và retest.
- Ghi rõ mức độ tin cậy và giới hạn kết luận.

Nếu evidence mâu thuẫn, không chọn nguồn thuận lợi hơn mà không có lý do. Ghi cả hai, xác định nguồn authoritative cho từng field và mở điều tra khi cần.

## 26. Phân vai và trách nhiệm đối với evidence

Evidence cần có owner ở cả phía control và phía lưu trữ.

| Vai trò | Trách nhiệm |
|---|---|
| Control owner | Định nghĩa claim, rule và expected behavior |
| Pipeline/platform owner | Vận hành workflow, runner và integration |
| Security engineer | Thiết kế test, đánh giá finding và policy |
| Evidence collector | Thu thập, chuẩn hóa và ghi provenance nguồn |
| Auditor/investigator | Đọc, xác minh và truy vấn evidence |
| Storage/retention owner | Bảo vệ integrity, access và lifecycle |
| Approver | Phê duyệt thay đổi hoặc exception theo thẩm quyền |

Không để một principal tự định nghĩa control, tạo evidence, sửa evidence và tự kết luận đạt mà không có review độc lập cho các control quan trọng. Tách quyền producer, reviewer và retention administrator.

## 27. Những sai lầm thường gặp

- **Chỉ có policy document:** không chứng minh control đang chạy.
- **Chỉ có workflow YAML:** bỏ qua quyền từ organization, runner và cloud IAM.
- **Dùng screenshot làm bằng chứng duy nhất:** không có context, lịch sử hoặc integrity.
- **Chỉ có test dương:** không chứng minh request ngoài scope bị chặn.
- **Chỉ lưu dòng pipeline passed:** thiếu digest, policy version và reason.
- **Không liên kết artifact digest:** không biết artifact được scan có phải artifact deploy.
- **Không kiểm tra runtime:** release record không chứng minh trạng thái thực tế.
- **Tin dashboard tổng hợp:** dữ liệu có thể thiếu hoặc parser sai.
- **Không lưu denied event:** mất bằng chứng enforcement.
- **Không kiểm tra bypass path:** workflow chính đạt nhưng API hoặc integration khác vượt quyền.
- **Không bảo vệ evidence store:** producer có thể sửa/xóa bằng chứng của chính mình.
- **Coi thiếu log là không có hoạt động:** tạo kết luận sai khi telemetry gap.

## 28. Tiêu chí hoàn thành chứng minh kiểm soát bằng evidence thực thi

Một control có thể được đánh giá là đã chứng minh khi:

1. Claim và expected behavior được định nghĩa rõ.
2. Enforcement point và principal được xác định.
3. Cấu hình thực tế được lấy từ control plane.
4. Evidence source có nguồn gốc và owner.
5. Có test dương chứng minh luồng hợp lệ.
6. Có test âm chứng minh luồng ngoài scope bị từ chối.
7. Decision record có reason code, timestamp và correlation ID.
8. Side effect được kiểm tra sau cả allow và deny.
9. Evidence liên kết được source, workflow, runner, artifact và deployment khi phù hợp.
10. Artifact digest, signature và provenance được đối chiếu nhất quán.
11. Runtime state xác nhận kết quả triển khai.
12. Raw evidence được bảo vệ integrity và access.
13. Retention và legal hold có policy.
14. Coverage và sampling được ghi rõ.
15. Bypass path và drift được kiểm tra.
16. Evidence gap có owner, risk và remediation.
17. Có continuous assurance hoặc trigger kiểm tra lại sau thay đổi.
18. Reviewer độc lập có thể tái lập kết luận từ evidence.

Nếu chỉ có tài liệu thiết kế hoặc cấu hình mong muốn, trạng thái phù hợp là designed only. Nếu test không đủ evidence, dùng inconclusive. Không báo verified chỉ vì không có cảnh báo hoặc vì pipeline kết thúc thành công.

## 29. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ đánh giá control và quản lý evidence:

- **NIST SP 800-53A Rev. 5:** phương pháp đánh giá control qua examine, interview và test.
- **NIST SP 800-53 Rev. 5:** audit, access control, configuration management và system integrity.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** bảo vệ source, build và release.
- **NIST SP 800-92:** quản lý log và bằng chứng vận hành.
- **NIST SP 800-61:** incident handling và bảo toàn bằng chứng.
- **SLSA:** provenance và builder identity.
- **in-toto Attestation Framework:** liên kết artifact với các bước supply chain.
- **OWASP CI/CD Security Cheat Sheet:** bảo vệ workflow, runner, credential và artifact.
- **OpenTelemetry Logs Data Model:** chuẩn hóa log event và context.

Yêu cầu evidence cụ thể phụ thuộc nền tảng CI/CD, cloud provider, registry, signer và quy định tổ chức. Hãy xác minh tài liệu hiện hành và kiểm tra dữ liệu thực tế từ control plane. Mục tiêu là để người đánh giá có thể chứng minh một control đã thực sự đưa ra quyết định đúng, trên đúng principal và artifact, tại đúng thời điểm, với bằng chứng được bảo vệ và có thể tái lập.
