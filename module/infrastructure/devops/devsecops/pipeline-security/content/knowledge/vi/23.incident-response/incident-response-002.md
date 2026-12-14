# Phân công người điều phối và xác định phạm vi ảnh hưởng ban đầu

Trong module `DEVSECOPS_PIPELINE_SECURITY`, sự cố có thể bắt đầu từ một pull request, workflow, runner, dependency, registry, signing identity hoặc deployment credential. Những thành phần này liên kết với nhau nên một dấu hiệu nhỏ có thể ảnh hưởng đến nhiều repository, artifact và môi trường. Khi có cảnh báo, nhóm cần nhanh chóng xác định ai điều phối, ai chịu trách nhiệm kỹ thuật và phạm vi nào đang có nguy cơ, để việc xử lý không bị phân tán hoặc bỏ sót đường lan truyền.

Điều phối sự cố không có nghĩa một người tự quyết định mọi thao tác kỹ thuật. Incident commander chịu trách nhiệm duy trì bức tranh chung, phân công owner, quản lý ưu tiên và điều phối quyết định. Các chuyên gia theo từng lớp xác minh bằng chứng và đề xuất biện pháp. Phạm vi ban đầu cần được ghi rõ theo repository, workflow, identity, runner, registry, artifact digest, service và environment; đồng thời phân biệt điều đã xác nhận, điều đang nghi ngờ và điều chưa biết.

## 1. Mục tiêu của giai đoạn điều phối ban đầu

Giai đoạn đầu của incident response nhằm tạo một nhóm xử lý có trách nhiệm rõ ràng và hình thành phạm vi ảnh hưởng đủ tin cậy để containment. Không cần biết toàn bộ root cause trước khi phân công; cần biết ai đang điều phối, ai có quyền thực hiện hành động khẩn cấp và thông tin nào còn thiếu.

Các mục tiêu chính:

- Xác nhận tín hiệu có khả năng là sự cố bảo mật hoặc sự cố ảnh hưởng đến tính toàn vẹn pipeline.
- Chỉ định incident commander và người thay thế nếu người điều phối chính không sẵn sàng.
- Xác định technical lead và owner cho các lớp CI/CD liên quan.
- Mở một incident record duy nhất làm nguồn thông tin chung.
- Ghi thời điểm, nguồn phát hiện, triệu chứng, mức độ tin cậy và hệ thống bị ảnh hưởng.
- Xác định phạm vi ban đầu: repository, workflow, runner, credential, package, artifact, signer, environment và service.
- Nhận diện các hành động cần containment ngay và người có thẩm quyền thực hiện.
- Bảo toàn log/evidence quan trọng trong khi hạn chế thiệt hại.
- Thiết lập kênh liên lạc, nhịp cập nhật và quy tắc escalation.

Một incident có thể được điều phối tốt ngay cả khi nhiều chi tiết còn chưa rõ. Điều quan trọng là mọi giả định phải được đánh dấu, có owner xác minh và không bị trình bày như sự thật đã được chứng minh.

## 2. Khi nào cần mở incident và chỉ định người điều phối?

Không phải mọi cảnh báo scanner hoặc lỗi build đều cần kích hoạt quy trình incident đầy đủ. Tuy nhiên, khi có dấu hiệu ảnh hưởng đến tính toàn vẹn, credential hoặc quyền triển khai, cần có một người điều phối rõ ràng để đánh giá và quyết định bước tiếp theo.

Các tín hiệu có thể kích hoạt:

- Workflow chạy từ event, ref, repository hoặc actor không được mong đợi.
- Pull request hoặc input không tin cậy có thể đã truy cập secret, token hoặc runner có đặc quyền.
- Runner xuất hiện process, file, network activity hoặc thay đổi cấu hình bất thường.
- OIDC role, service account hoặc cloud principal được sử dụng từ workflow/ref ngoài policy.
- Signing key, certificate, registry token hoặc deployment credential có dấu hiệu bị lộ.
- Artifact digest, package checksum, provenance hoặc chữ ký không khớp.
- Package registry có push, overwrite, delete hoặc tag movement bất thường.
- Security gate bị bỏ qua, report bị sửa hoặc kết quả kiểm tra không gắn với đúng artifact.
- Có deployment không có release record, approval hoặc source revision hợp lệ.
- Nhiều repository/service cùng phát hiện một dependency, action hoặc runner image đáng ngờ.

Nếu chưa rõ đây là sự cố hay lỗi cấu hình, có thể mở incident ở mức triage để phân công người xác minh. Khi bằng chứng cho thấy hoạt động bình thường và không có tác động bảo mật, incident có thể được đóng theo quy trình với lý do. Không nên trì hoãn điều phối chỉ vì chưa thể kết luận root cause.

## 3. Chỉ định Incident Commander

Incident commander (IC) là người chịu trách nhiệm điều phối tổng thể. IC không nhất thiết là người hiểu sâu nhất về CI platform hoặc cloud IAM; vai trò chính là giữ cho mọi người cùng làm theo một mục tiêu, quyết định theo mức độ rủi ro và đảm bảo các hành động có owner.

Trách nhiệm của IC:

- Xác nhận incident được mở và xác định mức độ ưu tiên ban đầu.
- Chỉ định technical lead và owner theo từng hệ thống.
- Xác định phạm vi điều tra trước mắt và các câu hỏi cần trả lời.
- Điều phối quyết định containment, freeze, credential revocation hoặc quarantine theo thẩm quyền.
- Giải quyết xung đột ưu tiên giữa bảo toàn bằng chứng, duy trì dịch vụ và ngăn thiệt hại.
- Đảm bảo quyết định, giả định và thay đổi phạm vi được ghi vào incident record.
- Thiết lập nhịp cập nhật, escalation và handoff giữa các ca trực.
- Chỉ định người phê duyệt việc mở lại release/deployment khi điều kiện phục hồi đạt.

IC cần có quyền gọi đúng owner và kích hoạt quy trình khẩn cấp. Nếu IC không có quyền thực hiện một hành động, phải biết ai có quyền và cách liên hệ. Không để một incident phụ thuộc vào một cá nhân duy nhất; luôn xác định deputy hoặc escalation contact.

IC không nên tự sửa workflow, thay IAM policy hoặc xóa runner nếu không có chuyên môn và quyền phù hợp. Những thao tác này do owner kỹ thuật thực hiện theo quyết định và phạm vi đã thống nhất.

## 4. Phân vai trong nhóm xử lý

Một incident pipeline thường liên quan nhiều nhóm. Phân vai sớm giúp tránh hai người cùng thay đổi một hệ thống hoặc một lớp quan trọng không có owner.

| Vai trò | Trách nhiệm chính | Ví dụ bằng chứng/đầu ra |
|---|---|---|
| Incident Commander | Điều phối, ưu tiên, phê duyệt quyết định theo thẩm quyền | Incident timeline, quyết định, scope và trạng thái |
| Technical Lead | Kết nối phân tích kỹ thuật và đề xuất containment | Giả thuyết nguyên nhân, dependency map, kế hoạch kiểm tra |
| CI/CD Platform Owner | Workflow, runner, action, queue và CI settings | Run/job IDs, workflow revision, runner inventory |
| Identity/IAM Owner | OIDC, token, secret, IAM/RBAC và session | Principal, claims, role/session audit, revocation status |
| Source/Repository Owner | Branch/tag, review, CODEOWNERS và source history | Commit SHA, PR, branch rules, workflow changes |
| Registry/Artifact Owner | Package registry, artifact store, digest và tag | Push/pull audit, digest, quarantine status |
| Signing/Provenance Owner | Signing service, certificate, key và attestations | Signer identity, key ID, provenance verification |
| Service/Environment Owner | Staging/production, deployment và health | Deployment revision, resource ID, service impact |
| Security Analyst | Triage alert, threat hypothesis và evidence | Finding, timeline, severity, IOC/context phù hợp |
| Scribe/Communications Lead | Ghi chép, cập nhật trạng thái và thông báo đã duyệt | Decision log, update, stakeholder list |

Với incident nhỏ, một người có thể kiêm nhiều vai trò, nhưng cần ghi rõ vai trò nào đang được kiêm nhiệm. Không để cùng một người vừa yêu cầu thay đổi đặc quyền vừa tự phê duyệt ngoại lệ production nếu chính sách yêu cầu phân tách nhiệm vụ.

## 5. Xác định quyền quyết định và escalation

Ngay từ đầu cần làm rõ ai được phép thực hiện hành động có tác động lớn. Một incident commander có thể điều phối freeze nhưng việc revoke cloud role, quarantine package hoặc dừng production service có thể cần owner khác.

| Quyết định/hành động | Người đề xuất | Người thực hiện/phê duyệt phù hợp |
|---|---|---|
| Mở incident và đặt severity ban đầu | Người phát hiện/IC | IC theo quy trình |
| Tạm dừng release queue | IC/Technical Lead | CI/CD Platform Owner hoặc principal được ủy quyền |
| Revoke/rotate credential | Security/IAM Owner | Identity/IAM Owner theo emergency procedure |
| Drain hoặc quarantine runner | Technical Lead/CI Owner | CI/CD Platform Owner |
| Quarantine artifact/digest | Security/Registry Owner | Registry/Artifact Owner |
| Vô hiệu hóa signer/key | Security/Signing Owner | Signing service/key custodian |
| Dừng rollout production | IC/Service Owner | Environment/Service Owner theo change authority |
| Rollback hoặc forward fix | Technical Lead/Service Owner | Service Owner và approver vận hành |
| Gỡ freeze | IC/Technical Lead đề xuất | Principal/approver độc lập theo release policy |

Các vai trò cụ thể tùy tổ chức. Điều cần thiết là có một bảng escalation cập nhật gồm primary contact, deputy, kênh liên lạc, giờ trực và người có quyền khẩn cấp. Không để nhóm incident phải tìm người phê duyệt trong lúc hành động đang cần được thực hiện.

## 6. Tạo incident record làm nguồn thông tin chung

Ngay khi mở incident, tạo một record duy nhất có ID, owner và trạng thái. Chat room có thể hỗ trợ trao đổi nhanh nhưng không nên là nơi duy nhất lưu quyết định hoặc bằng chứng.

Incident record nên có:

- Incident ID, tiêu đề ngắn, trạng thái và severity ban đầu.
- Thời điểm phát hiện, thời điểm bắt đầu nghi vấn và thời điểm mở incident.
- Người phát hiện, incident commander, technical lead và các owner.
- Mô tả triệu chứng, nguồn alert và link đến evidence gốc.
- Repository, workflow, run/job ID, runner, principal, artifact digest và environment đã biết.
- Những gì đã xác nhận, giả thuyết đang kiểm tra và thông tin chưa biết.
- Hành động đã thực hiện, người thực hiện, thời gian và kết quả.
- Quyết định containment/freeze, scope và lý do.
- Các câu hỏi mở, owner xác minh và deadline.
- Stakeholder cần thông báo và trạng thái thông báo.
- Lịch sử cập nhật và handoff.

Không ghi token, private key, password hoặc secret dạng rõ vào incident record. Dùng reference đến secret manager, key ID, session ID hoặc log có kiểm soát. Giới hạn quyền đọc record theo mức độ nhạy cảm; tránh đưa thông tin điều tra chưa xác minh vào kênh công khai.

## 7. Xác định phạm vi ảnh hưởng ban đầu theo chuỗi CI/CD

Pipeline security cần xem xét toàn bộ đường đi từ source đến deployment. Một thành phần bị ảnh hưởng có thể làm thay đổi độ tin cậy của thành phần downstream.

Các lớp cần kiểm tra:

| Lớp | Câu hỏi ban đầu | Ví dụ định danh cần thu thập |
|---|---|---|
| Source repository | Repository/branch/tag nào liên quan? Có commit hoặc PR lạ không? | Repository ID, commit SHA, PR, ref, actor |
| Workflow definition | Workflow/action/reusable workflow nào chạy? Có thay đổi permission/trigger không? | Workflow path, revision, event, run ID |
| Build dependency | Package, base image hoặc toolchain nào được tải? | Lockfile digest, PURL, registry, image digest |
| Runner | Runner nào thực thi? Có dùng chung với job khác không? | Runner ID, group, image version/digest, job ID |
| Identity/secret | Token, OIDC role, key hoặc secret nào có thể truy cập? | Principal, issuer/audience/subject, role/session/key ID |
| Artifact store | Artifact/package nào được tạo hoặc tải? | Digest, package version, registry URI, tag |
| Signing/provenance | Artifact nào được ký? Signer nào đã dùng? | Signer identity, certificate/key ID, attestation reference |
| Deployment | Service/environment nào nhận artifact? | Cluster/account, namespace, resource ID, deployed digest |
| Observability | Log/audit nào xác nhận hoạt động? | Audit event ID, timestamp, trace/deployment ID |

Không chỉ nhìn vào thành phần phát cảnh báo. Ví dụ, cảnh báo từ runner có thể liên quan đến token mà runner dùng để push package; package đó có thể được service khác kéo về và deploy. Phạm vi ban đầu phải theo các quan hệ phụ thuộc và quyền truy cập có thể có.

## 8. Dựng bản đồ blast radius

Blast radius là tập hệ thống, dữ liệu, identity và môi trường có thể bị ảnh hưởng nếu giả thuyết sự cố đúng. Ở giai đoạn đầu, bản đồ có thể chưa đầy đủ; cần ghi mức độ tin cậy cho từng liên kết.

Một cách dựng bản đồ:

1. Xác định entry point hoặc thành phần phát tín hiệu.
2. Xác định principal, token, role hoặc runner mà thành phần đó có thể sử dụng.
3. Liệt kê repository, registry, cloud account, cluster và service principal có thể truy cập.
4. Tìm artifact/package được tạo, ký, publish hoặc tải trong khoảng thời gian liên quan.
5. Xác định downstream workflow và service đã tiêu thụ artifact đó.
6. Xác định môi trường đã triển khai digest liên quan.
7. Xác định các thành phần dùng chung như reusable workflow, runner image, cache, signer hoặc registry namespace.
8. Đánh dấu từng liên kết là confirmed, suspected hoặc unknown.

Ví dụ, nếu một reusable workflow dùng chung được phát hiện có revision đáng ngờ, phạm vi không chỉ là repository chứa workflow. Cần tìm mọi repository gọi workflow đó, ref/SHA đã gọi, permission và secret được truyền, artifact được tạo và các môi trường đã tiêu thụ.

Không mở rộng phạm vi chỉ dựa trên suy đoán không có căn cứ. Ghi rõ tại sao một hệ thống được đưa vào scope, bằng chứng nào hỗ trợ và ai sẽ xác minh. Khi có thông tin mới, cập nhật bản đồ và thông báo cho các owner bị ảnh hưởng.

## 9. Xác định khoảng thời gian và timeline ban đầu

Thời gian giúp xác định artifact, session và deployment có thể liên quan. Không chỉ dùng thời điểm alert được gửi; hoạt động bất thường có thể bắt đầu trước đó.

Thu thập:

- Thời điểm cuối cùng được xác nhận hoạt động bình thường.
- Thời điểm đầu tiên có dấu hiệu bất thường.
- Thời điểm workflow/job chạy và hoàn tất.
- Thời điểm credential được cấp, sử dụng, rotate hoặc revoke.
- Thời điểm artifact được tạo, push, ký, tải và deploy.
- Thời điểm tag/branch/policy/runner configuration thay đổi.
- Thời điểm alert được tạo, nhận và triage.
- Thời điểm containment được kích hoạt và xác nhận.

Chuẩn hóa timestamp về UTC hoặc lưu rõ timezone/offset. Giữ timestamp gốc từ nguồn log và ghi nguồn của từng sự kiện. Đồng hồ giữa runner, CI platform, registry và cloud có thể lệch; không tự kết luận thứ tự chỉ từ log không đồng bộ.

Timeline ban đầu nên tách sự kiện xác nhận được khỏi mốc ước lượng. Nếu một log không có timestamp đáng tin, ghi rõ độ bất định. Không chỉnh sửa log gốc; mọi ghi chú hoặc suy luận được lưu trong incident record riêng.

## 10. Phân loại mức độ nghiêm trọng ban đầu

Severity cần phản ánh tác động có thể xảy ra, độ tin cậy của tín hiệu và phạm vi. Một lỗi pipeline ở môi trường thử nghiệm có thể thấp hơn một dấu hiệu signer production bị lạm dụng, dù cả hai đều làm workflow thất bại.

Các yếu tố đánh giá:

- **Integrity:** source, workflow, dependency, artifact hoặc provenance có thể bị thay đổi không?
- **Credential exposure:** secret, signing key, OIDC role hoặc deploy token có thể đã bị truy cập không?
- **Privilege:** principal có quyền ghi source, publish package, ký artifact hoặc deploy production không?
- **Reachability:** mã/credential bị ảnh hưởng có thể tác động đến hệ thống khác không?
- **Production impact:** service, dữ liệu hoặc người dùng production có bị ảnh hưởng không?
- **Scope:** một job, một repository, nhiều repository hay trust infrastructure dùng chung?
- **Persistence:** runner, token, webhook, action hoặc policy có thể duy trì quyền truy cập không?
- **Evidence confidence:** log/audit xác nhận hay mới chỉ là heuristic/alert chưa kiểm chứng?
- **Containment status:** hoạt động nguy hiểm còn tiếp diễn hay đã được chặn?

| Mức độ minh họa | Dấu hiệu | Phản ứng ban đầu |
|---|---|---|
| Critical | Signer/production identity bị lạm dụng; artifact độc hại có thể đã deploy; trust root dùng chung bị compromise | Kích hoạt incident cấp cao, freeze phạm vi liên quan, escalation ngay |
| High | Credential có quyền publish/deploy bị lộ; runner đặc quyền bị nghi compromise; workflow có thể bypass gate | Điều phối security/platform/IAM owner, containment ưu tiên cao |
| Medium | Một repository hoặc job có cấu hình sai, chưa thấy credential/production impact | Triage có owner, giới hạn quyền và xác minh phạm vi |
| Low | Alert chưa xác nhận, lỗi scan/build không có dấu hiệu compromise | Điều tra có kiểm soát, ghi nhận và đóng nếu xác minh là false positive |

Đây là ví dụ để thống nhất trao đổi, không phải severity policy bắt buộc. Tổ chức cần định nghĩa tiêu chí và SLA riêng. Severity có thể tăng hoặc giảm khi có bằng chứng mới; ghi lại lý do thay đổi.

## 11. Phân biệt confirmed, suspected và unknown

Một lỗi phổ biến là biến giả thuyết ban đầu thành sự thật trong thông báo hoặc quyết định. Ghi rõ trạng thái thông tin giúp người xử lý không đưa ra containment quá rộng hoặc bỏ qua rủi ro chưa rõ.

| Trạng thái thông tin | Ý nghĩa | Cách ghi |
|---|---|---|
| Confirmed | Có log/bằng chứng đáng tin xác nhận | Ghi nguồn, timestamp, object ID và người xác minh |
| Suspected | Có dấu hiệu hợp lý nhưng chưa đủ bằng chứng kết luận | Ghi giả thuyết, căn cứ và bước kiểm tra tiếp theo |
| Unknown | Chưa có dữ liệu hoặc không thể truy cập nguồn | Ghi rõ khoảng trống, owner và deadline xác minh |
| Ruled out | Đã kiểm tra và có căn cứ loại trừ | Ghi phương pháp và nguồn xác minh, không chỉ ghi “không thấy” |

Ví dụ: “Token production bị lộ” là một kết luận mạnh. Nếu hiện chỉ thấy job có `id-token: write`, hãy ghi “workflow có quyền yêu cầu OIDC token; chưa xác nhận token được đổi thành production role”. Tiếp theo, IAM owner kiểm tra STS/cloud audit và OIDC trust logs.

Không coi việc không tìm thấy log là bằng chứng hoạt động không xảy ra nếu retention, logging hoặc permission có khoảng trống. Ghi rõ nguồn dữ liệu nào không có sẵn.

## 12. Xác định containment cần thiết trong khi điều tra

Containment ban đầu nhằm ngăn hoạt động nguy hiểm tiếp diễn mà không làm mất bằng chứng hoặc gây gián đoạn không cần thiết. IC điều phối; owner kỹ thuật đánh giá và thực hiện thao tác phù hợp.

Các câu hỏi trước khi containment:

- Hoạt động nào cần chặn ngay: release mới, job đang chờ, deploy, credential, signer hay runner?
- Hành động có thể làm mất log hoặc snapshot cần điều tra không?
- Có thể giới hạn theo digest, repository, environment hoặc principal thay vì dừng toàn bộ không?
- Ai có quyền thực hiện và ai xác minh kết quả?
- Hành động có ảnh hưởng đến service production đang chạy không?
- Nếu thao tác thất bại hoặc control plane không phản hồi, phương án tiếp theo là gì?

Ví dụ biện pháp theo phạm vi:

- Release queue đáng ngờ: tạm dừng publish/promotion của workflow hoặc repository liên quan.
- Credential nghi lộ: ngừng cấp session mới và revoke/rotate theo quy trình IAM.
- Runner nghi compromise: drain khỏi pool, ngăn nhận job mới và cô lập theo runbook.
- Artifact nghi vấn: quarantine theo digest và chặn downstream promotion.
- Signer identity nghi bị lạm dụng: tạm khóa yêu cầu ký từ identity đó và rà soát chữ ký liên quan.
- Deployment bất thường: pause rollout hoặc chặn deploy mới trong environment bị ảnh hưởng; đánh giá trạng thái resource.

Không tự động rollback hoặc dừng production workload chỉ vì pipeline có alert. Đó là quyết định vận hành riêng, cần service owner đánh giá data/schema, health và tác động người dùng.

## 13. Bảo toàn evidence và tránh làm thay đổi hiện trường

Trong khi xác định scope, hạn chế thao tác có thể ghi đè hoặc xóa bằng chứng. Tuy nhiên, containment có thể cần ưu tiên nếu hoạt động nguy hiểm đang tiếp diễn. Ghi lại trade-off và người quyết định.

Evidence cần xem xét:

- CI workflow/run/job log và event payload.
- Git commit, PR metadata, branch/tag change và workflow diff.
- Runner agent log, instance metadata, process/service inventory và workspace/cache reference.
- OIDC token claims đã được ghi nhận an toàn, role session và cloud audit event.
- Secret manager access log, key usage và revocation event.
- Registry push/pull/delete/tag movement và artifact digest.
- Signing service request, certificate/key ID, transparency record và attestation.
- Deployment controller, Kubernetes API audit, cloud control plane và runtime status.
- Security scan report, policy result, database version và approval record.

Không copy secret/token dạng rõ vào incident chat hoặc report. Nếu cần bảo toàn snapshot, log hoặc disk, sử dụng kho điều tra có quyền hạn chế và ghi checksum/chain of custody theo quy trình. Không chạy thêm script trên runner nghi compromise trước khi đánh giá tác động đến bằng chứng.

## 14. Thiết lập kênh liên lạc và nhịp cập nhật

Incident cần một kênh phối hợp chính, một incident record và một cách cập nhật thống nhất. Tránh nhiều nhóm trao đổi riêng rồi đưa ra quyết định mâu thuẫn.

Thông tin ban đầu nên bao gồm:

- Incident ID và severity hiện tại.
- Incident commander, technical lead và owner từng lớp.
- Mô tả ngắn sự kiện và những gì đã xác nhận.
- Phạm vi hiện tại và các hệ thống đang được kiểm tra.
- Hành động containment đã thực hiện hoặc đang chờ phê duyệt.
- Các unknown quan trọng và người chịu trách nhiệm xác minh.
- Thời điểm cập nhật tiếp theo và điều kiện escalation.

Nhịp cập nhật tùy severity và tốc độ diễn biến. Incident nghiêm trọng cần cập nhật thường xuyên hơn, nhưng không nên tạo báo cáo liên tục không có thông tin mới. Mỗi update cần phân biệt thay đổi về scope, trạng thái, quyết định, blocker và next checkpoint.

Chỉ communications lead hoặc người được chỉ định gửi thông báo rộng. Không công bố tên người bị nghi ngờ, chi tiết credential, IOC nhạy cảm hoặc kết luận chưa xác minh ra kênh công khai. Thông báo stakeholder nên nêu tác động đã xác nhận, dịch vụ bị ảnh hưởng, biện pháp đang thực hiện và thời điểm cập nhật tiếp theo.

## 15. Handoff giữa các ca trực và nhóm chuyên môn

Incident có thể kéo dài qua nhiều ca trực hoặc cần nhiều nhóm. Handoff phải đủ chi tiết để người tiếp nhận không phải dựng lại toàn bộ tình hình từ chat.

Handoff cần ghi:

- Incident ID, severity và trạng thái hiện tại.
- IC/technical lead đang giữ vai trò và người tiếp nhận.
- Scope đã xác nhận, suspected và unknown.
- Timeline và các sự kiện mới nhất.
- Hành động đã thực hiện, kết quả và thay đổi trạng thái.
- Quyết định đang chờ, approver và deadline.
- Evidence reference, vị trí log và hạn chế truy cập.
- Rủi ro cần theo dõi ngay.
- Next actions với owner cụ thể.
- Điều kiện escalation hoặc kích hoạt lại containment.

Người bàn giao và tiếp nhận nên xác nhận cùng hiểu severity, scope và quyết định đang có hiệu lực. Nếu incident commander thay đổi, ghi thời điểm chuyển giao và ai chịu trách nhiệm ra quyết định từ thời điểm đó.

## 16. Ví dụ record phạm vi ảnh hưởng ban đầu

Mẫu sau có thể dùng để ghi nhanh phạm vi ban đầu. Đây là cấu trúc minh họa, cần điều chỉnh theo hệ thống incident management của tổ chức.

```yaml
incident_id: INC-<ID>
title: Suspected CI/CD pipeline compromise
severity: high
status: triage
commander:
  primary: <INCIDENT_COMMANDER>
  deputy: <DEPUTY>
technical_lead: <TECHNICAL_LEAD>
detected_at: <RFC3339_TIMESTAMP>
scope:
  repositories:
    - id: <REPOSITORY_ID>
      confidence: suspected
  workflows:
    - path: .github/workflows/release.yml
      revision: <WORKFLOW_COMMIT_SHA>
      run_id: <CI_RUN_ID>
      confidence: confirmed
  identities:
    - principal: <PRINCIPAL_OR_ROLE_ID>
      confidence: unknown
  runners:
    - runner_id: <RUNNER_ID>
      confidence: suspected
  artifacts:
    - digest: sha256:<ARTIFACT_DIGEST>
      confidence: suspected
  environments:
    - name: production
      confidence: unknown
actions:
  - action: <CONTAINMENT_ACTION>
    owner: <ACTION_OWNER>
    status: pending
open_questions:
  - question: Was the production role assumed by this workflow?
    owner: <IAM_OWNER>
    due: <RFC3339_TIMESTAMP>
```

Các giá trị trong dấu ngoặc nhọn là placeholder. Không ghi token, private key hoặc secret. Trạng thái `confirmed`, `suspected` và `unknown` cần có bằng chứng hoặc câu hỏi xác minh tương ứng. Không dùng YAML mẫu này làm nguồn authorization; nó chỉ là record điều phối.

## 17. Ví dụ ma trận phân công trong giờ đầu

Ma trận dưới đây giúp IC giao việc song song nhưng vẫn giữ một nguồn điều phối chung.

| Workstream | Câu hỏi đầu tiên | Owner | Đầu ra mong đợi |
|---|---|---|---|
| CI/workflow | Run nào, event nào, workflow revision nào? | CI/CD Platform Owner | Run/job IDs, workflow diff, queue status |
| Source | Commit/PR/ref nào có thay đổi đáng ngờ? | Repository Owner | Commit SHA, PR, branch/tag protection state |
| Identity | Principal/token/session nào được cấp và sử dụng? | IAM Owner | Claims, role session, audit và revocation options |
| Runner | Runner nào chạy job và có nhận job khác không? | Runner Owner | Runner ID, image, process/log và isolation status |
| Artifact/registry | Digest/package nào được push hoặc tải? | Registry Owner | Digest, tag history, access log và quarantine status |
| Signing | Artifact nào được ký bởi identity nào? | Signing Owner | Signer/key ID, signature/attestation reference |
| Deployment | Service/environment nào nhận artifact? | Service Owner | Deployed digest, resource state và impact |
| Coordination | Scope, severity, update và quyết định? | Incident Commander/Scribe | Incident record và next checkpoint |

IC không cần chờ mọi workstream hoàn tất mới ra quyết định containment nếu có nguy cơ đang tiếp diễn. Tuy nhiên, phải ghi rõ thông tin nào đang dựa trên giả thuyết và owner xác minh.

## 18. Những lỗi điều phối thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Không chỉ định IC | Nhiều người ra quyết định rời rạc hoặc không ai chịu trách nhiệm | Chỉ định IC và deputy ngay khi mở incident |
| IC tự làm mọi việc | Thiếu góc nhìn chuyên môn, chậm containment và audit | Phân workstream theo CI, IAM, runner, registry, signer, service |
| Scope chỉ dựa trên alert đầu tiên | Bỏ sót downstream artifact hoặc identity dùng chung | Dựng dependency/blast-radius map từ source đến deployment |
| Gộp confirmed với suspected | Quyết định dựa trên giả định sai | Gắn confidence và evidence reference cho từng claim |
| Không xác định quyền phê duyệt | Chậm revoke/freeze hoặc thao tác vượt thẩm quyền | Dùng escalation matrix và emergency authority đã định nghĩa |
| Trao đổi ở nhiều kênh không đồng bộ | Quyết định mâu thuẫn, mất timeline | Một incident record và một kênh điều phối chính |
| Không ghi timestamp/source | Khó tái dựng trình tự sự kiện | Lưu nguồn, timezone và timestamp gốc |
| Xóa runner/log quá sớm | Mất bằng chứng hoặc không xác định phạm vi | Bảo toàn evidence khi an toàn; ghi lý do nếu phải ưu tiên containment |
| Dừng toàn bộ production theo phản xạ | Gây outage ngoài phạm vi | Chọn containment theo resource, identity, digest và environment |
| Không có deputy/handoff | Incident đình trệ khi owner vắng mặt | Xác định backup và handoff template |
| Thông báo kết luận chưa xác minh | Gây nhầm lẫn và ảnh hưởng uy tín | Chỉ phát hành thông tin đã xác nhận, ghi rõ unknown |

## 19. Checklist phân công và xác định phạm vi ban đầu

- [ ] Có tín hiệu/tiêu chí mở incident được ghi nhận.
- [ ] Incident commander và deputy được chỉ định, có quyền liên hệ owner liên quan.
- [ ] Technical lead và các workstream owner được phân công.
- [ ] Incident ID và record chung đã được tạo; không chứa secret dạng rõ.
- [ ] Severity ban đầu có lý do và có thể điều chỉnh khi có bằng chứng mới.
- [ ] Nguồn alert, timestamp, event, run/job ID và workflow revision được lưu.
- [ ] Repository, branch/tag, action/reusable workflow và commit liên quan được xác định.
- [ ] Runner, runner group/image, principal, OIDC claims, token/key/session được liệt kê.
- [ ] Registry, package, artifact digest, signer và provenance reference được kiểm tra.
- [ ] Service, environment, deployment revision và downstream consumer được xác định.
- [ ] Blast radius có phân loại confirmed/suspected/unknown và owner xác minh.
- [ ] Containment cần thiết có scope, người thực hiện, approver và cách xác minh hiệu lực.
- [ ] Evidence quan trọng được bảo toàn hoặc ghi rõ lý do không thể bảo toàn.
- [ ] Kênh điều phối, communications lead, nhịp cập nhật và escalation được thiết lập.
- [ ] Handoff có trạng thái, quyết định, unknown và next action rõ ràng.

## 20. Sau khi có phạm vi ban đầu

Phạm vi ban đầu là giả thuyết có cấu trúc, không phải kết luận cuối cùng. Khi các workstream trả kết quả, IC cần cập nhật scope, severity và containment. Những liên kết mới có thể mở rộng phạm vi sang repository, identity hoặc environment khác; bằng chứng loại trừ có thể thu hẹp phạm vi.

Các bước tiếp theo thường gồm:

- Xác minh đường truy cập và quyền thực tế của principal/runner/workflow.
- Xác định artifact, package và digest được tạo hoặc tiêu thụ trong khoảng thời gian rủi ro.
- Đánh giá credential/session, signer và trust policy có cần revoke hoặc rotate không.
- Quyết định freeze, quarantine, runner isolation hoặc deployment pause theo scope.
- Bảo toàn evidence và xây dựng timeline chi tiết.
- Lập kế hoạch eradication/recovery với owner, điều kiện hoàn tất và approver.
- Cập nhật stakeholder theo tác động đã xác nhận và thời điểm review tiếp theo.

Không để incident ở trạng thái triage vô thời hạn. Mỗi câu hỏi mở phải có owner và mốc đánh giá. Nếu thiếu dữ liệu vì log không được bật hoặc retention không đủ, ghi nhận đây là khoảng trống kiểm soát để xử lý sau incident.

Điều phối tốt giúp nhóm chuyển từ cảnh báo rời rạc sang một bức tranh có trách nhiệm và có thể hành động. Chỉ định một incident commander, phân công owner theo từng lớp của chuỗi CI/CD, ghi rõ điều đã xác nhận và dựng blast radius từ source đến deployment. Khi scope, quyền quyết định, evidence và nhịp liên lạc đã rõ, nhóm có thể containment đúng nơi, giảm tác động ngoài ý muốn và tiếp tục điều tra mà không đánh mất dấu vết quan trọng.
