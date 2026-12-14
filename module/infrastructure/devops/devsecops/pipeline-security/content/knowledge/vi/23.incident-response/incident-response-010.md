# Điều kiện khôi phục pipeline và xác nhận kiểm soát đã hoạt động

Trong module `DEVSECOPS_PIPELINE_SECURITY`, khôi phục pipeline sau sự cố không chỉ là bật lại workflow hoặc đưa runner trở lại trạng thái online. Pipeline có thể đã bị ảnh hưởng ở source, workflow, action, runner, credential, registry, artifact, signer hoặc deployment control plane. Nếu chỉ sửa triệu chứng rồi mở lại toàn bộ quyền, nguyên nhân gốc có thể vẫn tồn tại và pipeline sẽ tiếp tục phát hành artifact không đáng tin.

Khôi phục cần dựa trên bằng chứng rằng nguyên nhân đã được xử lý, môi trường thực thi đã được tái lập từ nguồn tin cậy, credential và trust policy đã được kiểm tra, artifact mới có provenance và digest hợp lệ, security gate hoạt động, và deployment chỉ được mở lại trong phạm vi đã phê duyệt. Mỗi bước cần có tiêu chí hoàn tất, người chịu trách nhiệm và record kiểm toán. Chỉ khi các kiểm soát được xác nhận bằng phép thử có thể lặp lại, tổ chức mới nên gỡ freeze và đưa pipeline trở lại hoạt động bình thường.

## 1. Khôi phục pipeline khác với kết thúc incident

Incident có thể được đánh dấu đã containment khi hoạt động nguy hiểm đã bị chặn, nhưng pipeline vẫn chưa đủ điều kiện để phát hành. Ngược lại, một service có thể cần được phục hồi khẩn cấp trong khi điều tra pháp chứng vẫn tiếp tục. Cần phân biệt các trạng thái để tránh mở lại quyền quá sớm.

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Detected | Có tín hiệu nghi ngờ hoặc xác nhận sự cố | Triage, xác định phạm vi và owner |
| Contained | Đường gây thiệt hại đã bị chặn hoặc giới hạn | Bằng chứng cho thấy hoạt động nguy hiểm không tiếp tục lan rộng |
| Eradicated | Nguyên nhân và persistence đã được loại bỏ | Runner, workflow, credential, image hoặc policy bị ảnh hưởng đã được xử lý |
| Rebuilt | Thành phần cần thiết được tạo lại từ nguồn tin cậy | Image, toolchain, workflow và artifact có nguồn gốc xác minh được |
| Validated | Các kiểm soát đã được thử và đạt tiêu chí | Test, scan, identity, policy, audit và deployment checks đều có evidence |
| Restored | Pipeline được mở lại theo phạm vi phê duyệt | Freeze được gỡ có kiểm soát và monitoring đang hoạt động |
| Closed | Incident được kết thúc theo quy trình | Root cause, tác động, remediation và bài học đã được ghi nhận |

Không chuyển từ `Contained` thẳng sang `Restored` chỉ vì alert đã hết hoặc workflow chạy lại thành công. Một attacker có thể đã để lại credential, action bị sửa, runner persistence hoặc artifact độc hại. Cần chứng minh các thành phần bị ảnh hưởng đã được làm sạch hoặc thay thế và các trust relationship đã được xác minh.

## 2. Xác định điều kiện khôi phục theo phạm vi sự cố

Điều kiện khôi phục phụ thuộc vào thành phần bị ảnh hưởng. Sự cố của một runner PR không nhất thiết yêu cầu đóng băng toàn bộ signer; sự cố của trust root hoặc signing identity dùng chung có thể buộc tổ chức phải rà soát mọi artifact được ký trong một khoảng thời gian.

| Phạm vi sự cố | Điều kiện khôi phục chính |
|---|---|
| Source repository/branch | Quyền truy cập và branch rules được xác minh; commit/workflow độc hại bị loại bỏ; review và history được kiểm tra |
| Workflow/action/reusable workflow | Nội dung được review, dependency pinning được xác minh, trigger/permission/secret scope được kiểm tra lại |
| Runner/runner image | Host bị ảnh hưởng được cách ly; image sạch được tái tạo; agent, registration, network và cleanup được kiểm tra |
| Credential/OIDC trust | Token/key bị thu hồi hoặc xoay vòng; trust policy hẹp được xác minh; session cũ được xử lý |
| Registry/package source | Quyền ghi và nguồn package được rà soát; artifact nghi vấn được quarantine; digest và metadata được xác minh |
| Signing service/key | Signer identity/key được bảo vệ lại; artifact trong khoảng thời gian rủi ro được rà soát; consumer trust policy được cập nhật |
| Artifact/provenance | Artifact mới được build từ source/builder tin cậy; digest, provenance, SBOM, test và scan được xác minh |
| Deployment control plane | IAM/RBAC, admission policy, environment approval, deployment controller và audit được kiểm tra |
| Toàn bộ chuỗi pipeline | Tất cả lớp liên quan được đánh giá; khôi phục theo từng giai đoạn và có giám sát tăng cường |

Trước khi bắt đầu remediation, lập danh sách component, identity, repository, artifact digest và môi trường có khả năng liên quan. Không suy ra phạm vi chỉ từ alert đầu tiên. Ví dụ, một runner bị xâm nhập có thể đã dùng token để sửa workflow, đẩy package hoặc gọi cloud API; điều tra phải theo các đường truy cập mà runner có.

## 3. Xác lập tiêu chí “đủ điều kiện khôi phục”

Mỗi incident cần có tiêu chí phục hồi cụ thể trước khi gỡ freeze. Tiêu chí nên đo được và có bằng chứng, tránh mô tả chung chung như “đã xử lý xong” hoặc “hệ thống có vẻ bình thường”.

Các nhóm tiêu chí cơ bản:

1. **Nguyên nhân:** root cause đã được xác định ở mức đủ để loại bỏ đường tấn công; giả thuyết còn mở được ghi rõ.
2. **Containment:** principal, session, runner, workflow hoặc artifact nguy hiểm đã bị chặn.
3. **Eradication:** persistence, file độc hại, action bị thay, credential tồn dư hoặc cấu hình sai đã được loại bỏ.
4. **Trust:** source, builder, signer, issuer, runner image và registry được xác minh.
5. **Integrity:** artifact, provenance, SBOM, report và deployment target được định danh bằng digest/version phù hợp.
6. **Security gates:** test, SAST, SCA, image scan, secret scan, IaC scan và policy bắt buộc đã chạy với dữ liệu đủ mới.
7. **Identity:** quyền được cấp tối thiểu, trust policy đúng repository/workflow/ref/environment và credential ngắn hạn.
8. **Operations:** rollback/forward fix, health check, capacity và monitoring đã sẵn sàng.
9. **Audit:** quyết định, người phê duyệt, hành động và bằng chứng được lưu ở nơi không bị pipeline sửa.
10. **Approval:** owner và approver độc lập chấp nhận phạm vi mở lại.

Không phải mọi sự cố đều cần mọi loại scan, nhưng policy phải chỉ rõ gate nào bắt buộc với service và loại artifact. Nếu một gate không áp dụng, ghi lý do và người chấp nhận rủi ro. Nếu gate bị lỗi hoặc không thể xác minh, không coi là pass.

## 4. Bảo toàn bằng chứng trước khi tái tạo môi trường

Trong quá trình containment, có thể cần hủy runner hoặc rotate credential nhanh để giảm thiệt hại. Tuy nhiên, nếu có thể thực hiện an toàn, hãy bảo toàn bằng chứng cần cho điều tra trước khi xóa máy, workspace hoặc log.

Bằng chứng thường cần giữ:

- Incident ID, thời gian phát hiện, thời gian containment và timeline sự kiện.
- Repository, commit SHA, branch/tag, workflow path và workflow revision.
- CI run ID, job ID, runner ID, runner image digest và network identity.
- Principal, role/session ID, OIDC claims, token/key ID và thời điểm credential được cấp/thu hồi.
- Artifact/package/image digest, registry URI, tag và provenance/attestation reference.
- Test/scan report, scanner version, database timestamp và policy version.
- Cloud/Kubernetes audit, registry audit, signing service log và environment approval record.
- Runner process, workspace, cache, volume hoặc snapshot cần thiết theo chính sách pháp chứng.
- Deployment revision, resource ID, image digest và trạng thái rollout.

Không lưu token, private key hoặc secret dạng rõ trong incident ticket. Bảo vệ log và snapshot bằng quyền truy cập hạn chế, checksum và chain of custody phù hợp. Nếu phải hủy máy ngay để ngăn lateral movement, ghi lại lý do, trạng thái đã thu thập và phần bằng chứng không thể giữ.

## 5. Xác minh nguyên nhân gốc đã được loại bỏ

Khôi phục không nên dựa trên việc xóa file hoặc rotate một secret đơn lẻ nếu attacker có thể đã tạo persistence ở nơi khác.

Các câu hỏi điều tra:

- Entry point là pull request, credential, dependency, action, runner, registry hay deployment API?
- Attacker hoặc lỗi cấu hình đã có quyền nào và trong khoảng thời gian nào?
- Workflow/action/script nào đã thực thi và từ revision nào?
- Có credential nào được đọc, sao chép, dùng để tạo session hoặc cấp quyền khác không?
- Có thay đổi branch/tag, runner registration, OIDC trust, IAM/RBAC, registry hoặc signing policy không?
- Có artifact, package, image hoặc attestation nào được tạo/ký/publish trong khoảng thời gian rủi ro không?
- Có process, scheduled task, runner service, webhook, deploy key hoặc token tồn dư không?
- Có service hoặc repository khác dùng chung identity, runner, cache, action hoặc registry namespace không?

Root cause có thể gồm nhiều mắt xích. Ví dụ, workflow injection có thể là entry point, token `contents: write` là quyền bị lạm dụng, runner lâu dài là nơi persistence và package registry là nơi attacker phát tán artifact. Chỉ sửa expression injection mà không rà soát token và artifact đã phát hành sẽ chưa đủ.

Nếu chưa xác định đầy đủ root cause, có thể phục hồi một phạm vi không liên quan bằng biện pháp cô lập và giám sát tăng cường. Tuy nhiên, phải ghi rõ giả thuyết còn mở, lý do cho phép hoạt động và giới hạn quyền. Không khôi phục thành phần phụ thuộc trực tiếp vào đường tấn công chưa được kiểm soát.

## 6. Tái tạo runner và toolchain từ nguồn tin cậy

Runner bị nghi xâm nhập không nên được đưa trở lại pool chỉ bằng cách xóa workspace. Host có thể có process nền, service sửa đổi, credential cache, runner binary bị thay hoặc cấu hình hệ thống bị drift.

Quy trình tái tạo:

1. Drain runner khỏi pool và thu hồi registration/identity cũ.
2. Giữ bằng chứng cần thiết trước khi hủy instance/disk nếu điều tra yêu cầu.
3. Tạo instance mới từ image đã được phê duyệt và định danh bằng version/digest.
4. Cài runner agent và toolchain từ nguồn đã xác minh; pin version và kiểm tra checksum/chữ ký.
5. Áp dụng baseline hardening, user không đặc quyền, firewall, egress và logging.
6. Cấp identity ngắn hạn theo đúng runner pool và job class.
7. Kiểm tra workspace/cache sạch, process tree cleanup và ephemeral lifecycle.
8. Chạy test không secret để xác minh runner hoạt động đúng policy.
9. Đưa runner vào pool giới hạn trước; theo dõi trước khi mở rộng.

Không clone snapshot từ máy bị compromise rồi chỉ thay hostname hoặc registration token. Snapshot có thể chứa persistence hoặc credential. Nếu cần tái sử dụng image, phải xác minh nguồn và tính toàn vẹn độc lập; ưu tiên build lại từ pipeline quản trị sạch.

## 7. Khôi phục workflow và action an toàn

Workflow là mã thực thi có quyền. Trước khi bật lại, cần kiểm tra nội dung thay đổi và các dependency mà workflow gọi.

Checklist kỹ thuật:

- So sánh workflow với revision cuối cùng được review hoặc bản backup đã xác minh.
- Rà soát `permissions`, secret scope, `id-token: write`, environment và runner labels.
- Kiểm tra trigger như `pull_request_target`, `workflow_run`, `workflow_dispatch` và comment event.
- Xác minh event input không được nội suy trực tiếp vào shell.
- Pin action/reusable workflow bên ngoài theo commit SHA đầy đủ.
- Kiểm tra container action/image theo digest và nguồn registry.
- Xác minh script build/deploy và tool bootstrap không bị thay đổi.
- Kiểm tra branch protection, CODEOWNERS, ruleset và required checks.
- Rà soát reusable workflow được gọi từ repository khác và quyền caller/callee.
- Chạy lint/security scanner và policy-as-code trên workflow đã phục hồi.

Không khôi phục workflow từ bản backup nếu không biết bản đó được tạo trước hay sau thời điểm compromise. Xác minh commit, reviewer và nguồn lưu trữ. Nếu workflow dùng action có thể đã bị xâm nhập trong upstream, pin một revision đã review và kiểm tra release advisory trước khi sử dụng lại.

## 8. Khôi phục credential, OIDC trust và IAM/RBAC

Credential bị nghi lộ cần được revoke hoặc rotate ở hệ thống phát hành, không chỉ xóa khỏi CI settings. Session đã cấp có thể vẫn còn hiệu lực đến khi hết hạn hoặc bị provider thu hồi.

Các bước:

1. Liệt kê secret/token/key, principal, role và service account liên quan.
2. Xác định credential nào bị lộ, có thể bị truy cập hoặc có session còn sống.
3. Revoke token/key và thu hồi session theo khả năng provider.
4. Xoay vòng credential tĩnh và cập nhật secret manager/consumer liên quan.
5. Rà soát OIDC issuer, audience, subject, repository, workflow, ref và environment condition.
6. Gỡ trust relationship hoặc role binding không còn cần thiết.
7. Kiểm tra quyền gián tiếp như tạo role, gắn policy, impersonate service account hoặc đọc secret rộng.
8. Tạo identity mới với scope resource/action tối thiểu.
9. Xác minh bằng một job test không có quyền vượt phạm vi dự kiến.
10. Theo dõi audit để phát hiện session hoặc principal cũ tiếp tục gọi API.

Không cấp lại role production rộng chỉ để khôi phục nhanh. Nếu workflow chỉ cần cập nhật một deployment, role mới chỉ nên có quyền cập nhật đúng resource đó. Tách build, sign, publish và deploy identity; không đưa signing key hoặc production secret vào job test.

## 9. Xác minh registry và artifact store

Nếu registry hoặc artifact store bị ảnh hưởng, cần xác định nội dung nào đáng tin trước khi mở lại pull/publish.

Kiểm tra:

- Principal và token có quyền push, overwrite, delete hoặc thay tag.
- Audit log của registry trong khoảng thời gian rủi ro.
- Artifact digest, manifest, package checksum và tag movement.
- Quyền của mirror/cache và đồng bộ upstream.
- Retention/immutability policy, repository namespace và access control.
- Artifact nào đã được tải xuống, deploy hoặc dùng làm base image.
- Provenance, SBOM và chữ ký có thể bị tạo bởi identity bị compromise hay không.

Quarantine artifact theo digest cụ thể. Không chỉ xóa tag vì tag có thể được tạo lại hoặc digest cũ vẫn được tham chiếu. Nếu registry không cung cấp immutable storage hoặc audit đủ tin cậy, cân nhắc chuyển artifact được phép phát hành sang kho mới đã được bảo vệ.

Artifact được build trước incident không mặc nhiên an toàn. Nếu builder, signer hoặc credential đã bị compromise trong khoảng thời gian tạo artifact, cần xác định lại trust của các digest liên quan và có thể phải rebuild từ source/toolchain sạch.

## 10. Tạo lại artifact và bằng chứng build

Sau khi source, workflow, builder và dependency source được xác minh, tạo artifact mới từ môi trường sạch. Không dùng cache hoặc output từ runner bị ảnh hưởng trừ khi đã xác minh nguồn và integrity.

Quy trình build tin cậy:

1. Checkout repository và commit SHA đã được review.
2. Xác minh workflow revision và action/toolchain đã pin.
3. Lấy dependency từ registry/namespace được allowlist; xác minh lockfile và integrity.
4. Dùng runner image sạch đã định danh bằng digest.
5. Tạo artifact mới và tính digest sau mọi bước đóng gói.
6. Tạo SBOM từ artifact cuối cùng và ghi scope/tool version.
7. Tạo provenance có subject digest, source, builder identity và invocation.
8. Chạy test và security gate trên đúng source/artifact theo policy.
9. Ký artifact/attestation bằng signer identity đã được khôi phục và giới hạn.
10. Lưu evidence vào kho có quyền ghi riêng và audit.

Không rebuild từ cùng commit rồi mặc định artifact giống bản cũ. Dependency có thể thay đổi, base image có thể cập nhật và build tool có thể khác. Digest mới phải được coi là artifact mới; mọi gate phụ thuộc nội dung cần có evidence cho digest đó.

## 11. Xác nhận security gate thực sự hoạt động

Một pipeline chạy xanh không chứng minh gate đã bảo vệ release. Có thể gate bị skip, report không gắn đúng digest, scanner lỗi bị nuốt hoặc job publish không phụ thuộc job verify.

Xác nhận từng lớp:

| Kiểm soát | Phép xác minh | Kết quả cần thấy |
|---|---|---|
| Unit/integration test | Chạy test trên artifact thử nghiệm đã xác định | Evidence gắn đúng digest/suite revision; lỗi test làm gate fail |
| SAST | Quét source snapshot đã biết | Report có commit, scanner/rule version; finding policy chặn đúng |
| SCA | Quét lockfile/SBOM/artifact với database được xác định | Package identity, database timestamp và policy result rõ |
| Secret scan | Đưa fixture giả chứa pattern test vào môi trường thử | Finding được phát hiện; không dùng secret thật |
| Image/IaC scan | Quét image/config thử nghiệm có finding kiểm soát | Gate chặn theo ngưỡng và ghi report đúng subject |
| Provenance | Xác minh attestation đúng subject/source/builder | Artifact sai digest hoặc builder không tin cậy bị từ chối |
| Signature | Verify signer identity, issuer và subject digest | Chữ ký không hợp lệ hoặc signer ngoài allowlist bị từ chối |
| Approval | Thử thiếu approval hoặc sai environment | Production promotion bị từ chối |
| Artifact promotion | Thử artifact digest không khớp | Publish/deploy không tiếp tục |
| Freeze policy | Thử release khi freeze active trong môi trường test | Request bị từ chối và có audit |

Thử nghiệm nên dùng fixture, artifact giả và môi trường không production. Không cố tình đưa secret thật hoặc payload độc hại vào hệ thống đang chạy. Xác minh cả đường thành công lẫn đường bị từ chối; chỉ kiểm tra một lần chạy pass là chưa đủ.

## 12. Xác nhận deployment control plane và rollback readiness

Sau khi pipeline được phục hồi, deployment controller phải kiểm tra identity, artifact digest, approval và policy trước khi thay đổi tài nguyên.

Kiểm tra:

- Role production chỉ được assume từ workflow/ref/environment được phép.
- Deployment identity chỉ có quyền trên service/namespace/resource cụ thể.
- Admission policy từ chối image không có digest hoặc từ registry không được phép.
- Deployment chỉ dùng artifact đã ký và provenance đã xác minh.
- Approval gắn với digest và environment đích.
- Freeze/denylist/quarantine được áp dụng ở control plane, không chỉ trong workflow.
- Rollback target là digest đã biết, đã được kiểm tra và còn tương thích với dữ liệu/schema.
- Health check, metrics, logs và alert có thể quan sát rollout.
- Audit liên kết CI run, principal/session, resource ID và digest.

Rollback không phải lúc nào cũng là lựa chọn an toàn. Nếu migration database đã thay đổi schema không tương thích, quay về image cũ có thể làm lỗi dữ liệu hoặc dịch vụ. Đánh giá rollback/forward fix với owner ứng dụng và database; kiểm tra backup/restore và khả năng phục hồi trước khi thực hiện.

## 13. Khôi phục theo từng giai đoạn và phạm vi nhỏ

Không nên gỡ freeze toàn tổ chức cùng lúc nếu chỉ một phần pipeline đã được xác minh. Khôi phục theo giai đoạn giúp kiểm tra kiểm soát dưới tải thực tế nhưng vẫn giới hạn phạm vi thiệt hại.

Một trình tự có thể áp dụng:

1. **Read-only investigation:** cho phép truy xuất log, source và artifact cần điều tra; chưa mở quyền ghi/publish.
2. **Isolated validation:** chạy lint/test/scan trong runner mới, không secret và không production access.
3. **Trusted build:** cho phép build artifact trên pool tin cậy, nhưng giữ publish/deploy freeze.
4. **Internal artifact validation:** publish vào staging/quarantine registry hoặc namespace thử nghiệm.
5. **Staging deployment:** mở quyền staging với identity riêng và giám sát tăng cường.
6. **Canary/limited production:** chỉ khi có approval độc lập, deploy một phạm vi nhỏ bằng digest đã xác minh.
7. **Full production restoration:** mở rộng sau khi health, audit, policy và monitoring đáp ứng tiêu chí.

Mỗi giai đoạn cần điều kiện vào/ra, owner và thời gian quan sát. Nếu phát hiện bất thường, quay lại trạng thái freeze tương ứng. Không để một lần deploy staging thành công tự động mở toàn bộ production.

## 14. Theo dõi tăng cường sau khi khôi phục

Trong thời gian đầu sau incident, tăng cường giám sát để phát hiện dấu hiệu tái xâm nhập hoặc lỗi kiểm soát chưa được nhận diện.

Các tín hiệu nên theo dõi:

- Workflow chạy từ ref/event không mong đợi hoặc permission thay đổi bất thường.
- OIDC role được assume từ subject/audience/repository/workflow ngoài policy.
- Token/key bị revoke vẫn xuất hiện trong audit hoặc principal cũ tiếp tục gọi API.
- Runner mới có image digest sai, drift, process lạ hoặc cleanup failure.
- Registry có tag movement, overwrite, delete hoặc push từ principal bất thường.
- Artifact digest không khớp provenance/SBOM/test evidence.
- Security gate bị skip, error, timeout hoặc dùng database quá cũ.
- Deployment ngoài release record hoặc image không theo digest đã duyệt.
- Thay đổi IAM/RBAC, environment protection, branch/tag ruleset hoặc signer policy.
- Alert/metric về error rate, latency, restart, resource usage và data integrity của service.

Đặt thời gian monitoring tăng cường theo mức độ incident và rủi ro, không dùng một TTL cố định cho mọi sự cố. Ghi owner theo dõi, kênh cảnh báo và tiêu chí kết thúc heightened monitoring. Nếu có tín hiệu tái diễn, kích hoạt containment tương ứng thay vì chờ hết thời gian quan sát.

## 15. Ví dụ ma trận quyết định khôi phục

Ma trận dưới đây giúp hội đồng incident/release đánh giá bằng chứng trước khi mở lại một phạm vi pipeline.

| Điều kiện | PASS khi | BLOCK khi |
|---|---|---|
| Root cause | Đã xác định và có remediation hoặc containment được chấp nhận | Còn đường tấn công chưa kiểm soát liên quan trực tiếp |
| Runner | Instance sạch, image/agent xác minh, không còn persistence | Runner cũ chưa được đánh giá hoặc có dấu hiệu drift |
| Workflow | Revision đã review, trigger và permission đúng | Action/ref/secret scope còn không rõ hoặc bypass chưa đóng |
| Identity | Credential cũ bị revoke/rotate; trust policy hẹp | Session cũ có thể còn hiệu lực hoặc role vẫn quá rộng |
| Artifact | Digest, provenance, SBOM và chữ ký khớp | Artifact không có nguồn gốc hoặc bị quarantine |
| Security gate | Required checks chạy, evidence mới và đúng subject | Gate skip, error, stale hoặc report không khớp digest |
| Approval | Approver đúng thẩm quyền và gắn với digest/environment | Approval cũ hoặc sai môi trường |
| Deployment | Canary/health/audit đạt tiêu chí | Rollout không quan sát được hoặc có dấu hiệu bất thường |
| Monitoring | Alert, log và owner trực đã sẵn sàng | Không có khả năng phát hiện sự cố tái diễn |

Một điều kiện `BLOCK` không nhất thiết ngăn mọi hoạt động read-only hoặc điều tra. Nó ngăn mở lại hành động có rủi ro tương ứng như sign, publish hoặc production deploy. Ghi rõ phạm vi bị chặn và phạm vi được phép hoạt động để tránh hiểu nhầm trạng thái incident.

## 16. Ví dụ record xác nhận khôi phục

Record khôi phục nên liên kết incident với artifact, identity, gate và approval. Dưới đây là cấu trúc khái niệm:

```yaml
incident_id: INC-<ID>
scope:
  repository: acme/payments-api
  service: payments-api
  environment: staging
recovery:
  root_cause_reference: <POSTMORTEM_OR_TICKET>
  runner_image_digest: sha256:<APPROVED_RUNNER_IMAGE_DIGEST>
  workflow_revision: <REVIEWED_WORKFLOW_COMMIT>
  credential_rotation_reference: <SECRET_MANAGER_RECORD>
  artifact_digest: sha256:<NEW_ARTIFACT_DIGEST>
  provenance_reference: <VERIFIED_ATTESTATION>
  sbom_digest: sha256:<SBOM_DIGEST>
  required_gates:
    tests: passed
    sast: passed
    sca: passed
    image_scan: passed
    signature: verified
  approval:
    approver: <AUTHORIZED_REVIEWER>
    environment: staging
    approved_at: <RFC3339_TIMESTAMP>
  monitoring:
    owner: <ON_CALL_OWNER>
    window: <APPROVED_MONITORING_WINDOW>
decision:
  state: ready_for_staged_restore
  decided_by: <INCIDENT_COMMANDER>
  decided_at: <RFC3339_TIMESTAMP>
```

Các giá trị trong dấu ngoặc nhọn là placeholder. Đây không phải schema YAML chuẩn của một nền tảng cụ thể. Record thật cần được validate theo schema nội bộ, ký hoặc lưu trong hệ thống incident management có audit. Không đưa token, private key hoặc secret vào record. Mỗi reference phải trỏ đến evidence có thể truy xuất và xác minh.

## 17. Những lỗi khôi phục thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Bật lại workflow khi alert hết | Root cause hoặc persistence có thể còn | Dùng tiêu chí eradication và validation có bằng chứng |
| Chỉ xóa secret trong CI | Session/token đã cấp có thể vẫn hoạt động | Revoke tại provider, kiểm tra session và audit |
| Tái sử dụng runner bị nghi compromise | Persistence hoặc credential tồn dư tiếp tục tồn tại | Tái tạo từ image sạch và xác minh baseline |
| Khôi phục workflow từ backup không xác minh | Bản backup có thể chứa thay đổi độc hại | Xác minh commit, reviewer, action và thời điểm backup |
| Dùng artifact cũ vì cùng version tag | Digest có thể đã bị thay hoặc không xác định | Build mới, kiểm tra digest/provenance và quarantine bản nghi vấn |
| Chỉ chạy pipeline xanh một lần | Không chứng minh gate có thể chặn lỗi | Thử cả pass/fail, sai digest, thiếu approval và scanner error |
| Gỡ freeze toàn bộ cùng lúc | Phạm vi thiệt hại tăng nếu còn lỗi | Mở theo service/environment và theo dõi từng giai đoạn |
| Tự động hết hạn freeze | Release có thể tự mở khi incident chưa xử lý | Yêu cầu review/gỡ freeze có approval |
| Rollback không đánh giá schema/data | Có thể gây hỏng dữ liệu hoặc outage | Kiểm tra tương thích và kế hoạch phục hồi dữ liệu |
| Không lưu audit | Không truy vết được quyết định và hành động | Lưu incident, actor, digest, run ID và approval |
| Đóng incident ngay sau deploy | Bỏ qua dấu hiệu tái xâm nhập | Duy trì heightened monitoring và tiêu chí kết thúc |

## 18. Checklist xác nhận pipeline đủ điều kiện khôi phục

- [ ] Incident có scope, owner, timeline và tiêu chí khôi phục được phê duyệt.
- [ ] Root cause và các đường persistence liên quan đã được xử lý hoặc có containment được chấp nhận.
- [ ] Bằng chứng cần thiết được bảo toàn; log/snapshot có quyền truy cập và audit phù hợp.
- [ ] Runner bị ảnh hưởng đã được drain, revoke và tái tạo từ image sạch khi cần.
- [ ] Workflow/action/reusable workflow đã được review, pin và kiểm tra permission/trigger/secret scope.
- [ ] Branch/tag ruleset, environment protection và CODEOWNERS được xác minh.
- [ ] Credential/session/key bị ảnh hưởng đã revoke/rotate; OIDC trust và IAM/RBAC đã được rà soát.
- [ ] Registry, cache và artifact store đã được kiểm tra; digest nghi vấn được quarantine.
- [ ] Artifact mới được build từ source, builder, dependency và runner đã xác minh.
- [ ] Digest, provenance, SBOM, signature và test evidence khớp với đúng artifact.
- [ ] Scanner/rule/database version và freshness đáp ứng policy.
- [ ] Các gate bắt buộc đã được thử cả đường pass và đường fail; lỗi/skip không bị coi là pass.
- [ ] Deployment identity, resource scope, approval và freeze policy được xác minh.
- [ ] Rollback/forward fix và data recovery đã được đánh giá với owner ứng dụng.
- [ ] Khôi phục theo từng giai đoạn; staging/canary đạt tiêu chí trước khi mở rộng.
- [ ] Monitoring tăng cường có owner, thời gian và tiêu chí kết thúc.
- [ ] Gỡ freeze được thực hiện bởi principal có thẩm quyền và có audit độc lập.
- [ ] Incident record liên kết run ID, commit, digest, principal, approval và deployment state.

## 19. Sau khôi phục: đóng vòng cải tiến

Khôi phục thành công chỉ xác nhận pipeline đã trở lại trạng thái vận hành được theo tiêu chí đã chọn. Tổ chức vẫn cần chuyển bài học từ incident thành kiểm soát bền vững.

Các hoạt động sau sự cố:

- Cập nhật threat model và trust boundary nếu incident cho thấy giả định cũ không còn đúng.
- Thêm policy-as-code để ngăn cấu hình permission, trigger hoặc runner nguy hiểm tái xuất hiện.
- Tăng kiểm soát provenance, digest binding và artifact immutability.
- Bổ sung test cho kill switch, credential revocation và deployment freeze.
- Cải thiện runner lifecycle, cache isolation và cleanup.
- Rút ngắn session credential, tách identity và giảm quyền resource scope.
- Thêm detection cho hành động bất thường trong CI, registry, signer và cloud control plane.
- Cập nhật runbook, contact, escalation path và quyền break-glass.
- Diễn tập lại kịch bản trong môi trường an toàn và đo thời gian containment/recovery.
- Theo dõi action item đến khi có owner, deadline và bằng chứng hoàn tất.

Không chỉ ghi “đã đào tạo” hoặc “đã nhắc nhở” làm remediation cho một lỗi kỹ thuật. Ưu tiên thay đổi có thể kiểm tra tự động: policy chặn, permission hẹp, runner ephemeral, identity federation, immutable artifact và audit liên kết. Nếu chấp nhận rủi ro còn lại, ghi rõ owner và ngày đánh giá lại.

Pipeline chỉ nên được khôi phục khi có bằng chứng rằng nguồn thực thi, danh tính, artifact và security gate đã trở lại trạng thái tin cậy. Tái tạo runner/workflow từ nguồn đã xác minh, revoke credential cũ, build lại artifact theo digest, kiểm tra gate trên đúng đối tượng và mở lại theo từng giai đoạn sẽ giảm nguy cơ sự cố tái diễn. Việc gỡ freeze cần được phê duyệt, ghi audit và theo dõi tăng cường; trạng thái workflow xanh đơn lẻ không đủ để chứng minh pipeline đã an toàn.
