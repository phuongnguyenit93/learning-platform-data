# Rà soát quyền truy cập và cấu hình định kỳ

Quyền trong pipeline CI/CD thường được cấp khi một repository, workflow, runner hoặc nhóm vận hành được tạo. Sau đó, dự án đổi chủ, nhân sự chuyển nhóm, workflow được thay thế, runner được mở rộng, secret được thêm mới và môi trường triển khai thay đổi. Nếu không rà soát định kỳ, các quyền ban đầu có thể tồn tại lâu hơn nhu cầu thực tế: contributor vẫn có quyền admin, bot giữ token ghi rộng, runner cũ còn truy cập mạng nội bộ, hoặc workflow không còn dùng vẫn có thể lấy credential production.

Trong phần **Chính sách và quản trị** của module DEVSECOPS_PIPELINE_SECURITY, bài học này tập trung vào **rà soát quyền truy cập và cấu hình định kỳ**. Mục tiêu là thiết lập một quy trình có chủ sở hữu, phạm vi, chu kỳ, bằng chứng và quyết định rõ ràng để xác nhận ai hoặc workload nào còn cần quyền gì; cấu hình nào vẫn đáp ứng baseline; và thay đổi nào cần thu hồi, sửa hoặc chấp nhận ngoại lệ có thời hạn. Rà soát phải bao phủ cả danh tính con người, service account, bot, workload identity, runner, secret, registry, signer và quyền triển khai.

## 1. Vì sao rà soát định kỳ là một kiểm soát bảo mật?

Quyền truy cập và cấu hình thay đổi theo vòng đời hệ thống. Một quyền hợp lệ tại thời điểm cấp có thể trở thành rủi ro khi bối cảnh thay đổi.

Các tình huống thường gặp:

- Nhân viên chuyển nhóm hoặc nghỉ việc nhưng vẫn là repository administrator hoặc production approver.
- Thành viên được thêm vào team có quyền ghi package, quản lý runner hoặc sửa branch ruleset mà không còn nhiệm vụ tương ứng.
- Bot hoặc GitHub App được cài trên nhiều repository hơn phạm vi cần thiết.
- Personal access token, deploy key hoặc service credential không còn owner nhưng chưa bị thu hồi.
- Workflow cũ không còn được gọi vẫn có quyền cấp OIDC token, ghi package hoặc truy cập secret.
- Runner self-hosted cũ còn đăng ký, có network route tới production hoặc dùng image chưa được vá.
- Environment protection bị nới lỏng để xử lý một lần release khẩn cấp nhưng không được khôi phục.
- Registry cho phép overwrite/delete tag hoặc package mà không còn phù hợp với chính sách phát hành.
- Signer/KMS role có quyền ký mọi artifact dù chỉ cần ký một sản phẩm.
- Secret không được dùng trong thời gian dài nhưng vẫn tồn tại và có quyền cao.
- Required check, CODEOWNERS hoặc policy threshold bị thay đổi mà không có reviewer độc lập.

Rà soát định kỳ giúp phát hiện quyền dư thừa, cấu hình lệch baseline, danh tính không còn owner và ngoại lệ đã hết hạn. Nó cũng tạo bằng chứng rằng tổ chức đã đánh giá quyền theo nhu cầu công việc thay vì chỉ dựa vào cấu hình lịch sử.

Rà soát không thay thế kiểm soát liên tục. Khi có sự kiện như nhân viên rời tổ chức, incident, đổi owner, lộ credential hoặc thay đổi trust boundary, cần đánh giá ngay, không đợi đến kỳ tiếp theo.

## 2. Xác định phạm vi cần rà soát

Bắt đầu bằng inventory đầy đủ. Nếu chỉ kiểm tra thành viên repository mà bỏ qua bot, runner hoặc cloud role, quyền đặc quyền vẫn có thể tồn tại ngoài tầm nhìn.

| Miền kiểm soát | Đối tượng cần inventory | Câu hỏi chính |
|---|---|---|
| Source control | Organization/team, repository collaborator, admin, branch/ruleset, CODEOWNERS | Ai được đọc, ghi, merge, quản trị hoặc bypass? |
| CI workflow | Workflow, reusable workflow, action, app integration, workflow permissions | Job nào được chạy và có thể nhận quyền nào? |
| Runner | Hosted/self-hosted runner, group, label, image, network, registration token | Workload nào có thể dùng runner và runner chạm tới tài nguyên nào? |
| Identity | Human account, bot, GitHub App, service principal, OIDC trust, cloud role | Danh tính nào còn hoạt động và được tin cậy bởi hệ thống nào? |
| Secret | Repository/org/environment secret, vault path, deploy key, certificate | Owner, consumer, scope, rotation và expiry là gì? |
| Artifact/registry | Package repository, publisher, reader, delete/overwrite, retention | Ai có thể pull, push, promote, xóa hoặc thay tag? |
| Signing | KMS/HSM key, signer identity, certificate, trust policy | Ai có thể yêu cầu ký và ký loại artifact nào? |
| Deployment | Environment, approver, deployment role, cluster namespace, cloud resource | Ai được deploy, approve, rollback hoặc thay target? |
| Governance | Policy-as-code, required checks, exception, audit configuration | Ai có thể thay đổi điều kiện chấp nhận và bypass? |

Inventory cần bao gồm cả cấu hình đang hoạt động lẫn tài nguyên tồn tại nhưng không còn sử dụng. Một workflow bị xóa khỏi branch chính vẫn có thể còn run history, app permission hoặc secret mapping liên quan; một runner không nhận job gần đây vẫn có thể còn đăng ký và kết nối mạng.

Ghi nguồn của từng inventory: API/control plane, identity provider, cloud IAM, secret manager, registry, runner controller hoặc CMDB. Không chỉ dựa vào spreadsheet do owner tự khai nếu có thể lấy dữ liệu từ hệ thống quản trị.

## 3. Chọn chu kỳ theo mức rủi ro

Không phải mọi quyền cần được rà soát với cùng tần suất. Chu kỳ phải dựa trên mức đặc quyền, khả năng bị lạm dụng, độ rộng phạm vi và tốc độ thay đổi.

| Mức rủi ro | Ví dụ | Chu kỳ gợi ý |
|---|---|---|
| Rất cao | Organization admin, production deploy, signer/KMS admin, runner admin, trust policy/OIDC role | Hàng tháng và khi có thay đổi quan trọng |
| Cao | Repository admin/write, registry publisher, secret manager access, environment approver | Hàng quý |
| Trung bình | Repository read/write theo nhóm, non-production deploy, automation bot scope hẹp | Mỗi 6 tháng |
| Thấp | Quyền đọc tài liệu hoặc log không nhạy cảm | Hàng năm hoặc theo chu kỳ governance |
| Tạm thời | Break-glass, incident role, exception, credential lease | Sau mỗi lần dùng và khi hết hạn |

Đây là điểm khởi đầu; tổ chức cần điều chỉnh theo threat model, yêu cầu pháp lý, quy mô và khả năng tự động hóa. Một quyền production có blast radius lớn nên được kiểm tra thường xuyên hơn quyền đọc repository tài liệu.

Ngoài lịch định kỳ, tạo trigger rà soát ngoài chu kỳ khi:

- Nhân viên vào/ra tổ chức hoặc đổi vai trò.
- Repository chuyển owner, organization hoặc mức phân loại dữ liệu.
- Workflow, runner group, cloud role hoặc trust policy thay đổi.
- Secret/key bị rotate, revoke hoặc nghi bị lộ.
- Incident cho thấy quyền bị lạm dụng hoặc logging không đầy đủ.
- Một exception/break-glass được sử dụng.
- Hệ thống chuyển CI provider, registry, cloud account hoặc deployment platform.

## 4. Phân biệt danh tính con người và danh tính máy

Rà soát phải xem xét từng loại principal vì cách chứng minh nhu cầu và cách thu hồi khác nhau.

| Principal | Bằng chứng cần xem | Điều cần xác nhận |
|---|---|---|
| Human user | Account ID, team/group, role, manager/owner, hoạt động gần đây | Người đó còn nhiệm vụ cần quyền không? |
| Bot/service account | Service owner, purpose, consumer workflow, credential type | Có thể thay bằng workload identity hoặc quyền hẹp hơn không? |
| GitHub App/integration | App ID, installation scope, permission set, owner | App có cần toàn bộ repository và quyền hiện tại không? |
| OIDC workload | Issuer, subject, audience, repo/workflow/ref/environment claims | Trust policy có chỉ chấp nhận workload dự kiến không? |
| Cloud role/service principal | Role policy, trust relationship, session history | Quyền resource/action có quá rộng hoặc không còn dùng? |
| Runner identity | Runner group, instance lifecycle, network role, registration | Runner còn thuộc pool tin cậy và có owner không? |
| Signing identity | Key ID, signer policy, allowed subjects/artifacts | Ai được yêu cầu ký và key có được bảo vệ đúng mức? |

Không dùng lần đăng nhập gần nhất làm bằng chứng duy nhất cho nhu cầu. Một approver production có thể ít hoạt động nhưng vẫn cần vai trò; ngược lại, một bot hoạt động hàng ngày có thể đang làm việc vượt quá phạm vi được giao. Owner phải xác nhận purpose và resource scope, còn dữ liệu usage chỉ là tín hiệu hỗ trợ.

Với workload identity, kiểm tra trust policy và claim thực tế, không chỉ tên role. Một role có thể không có access key dài hạn nhưng vẫn nguy hiểm nếu bất kỳ workflow nào trong organization đều có thể lấy OIDC token để assume role đó.

## 5. Quy trình rà soát có thể kiểm toán

Một kỳ review cần có owner, reviewer, thời hạn, dữ liệu đầu vào và kết quả được ghi lại. Quy trình gợi ý:

1. **Chốt phạm vi:** xác định organization/repository, environment, registry, runner group, cloud account và hệ thống liên quan.
2. **Thu thập inventory:** lấy danh sách principal, permission, trust policy, secret consumer, runner và cấu hình từ API/control plane.
3. **Đối chiếu owner:** xác định business owner, technical owner và người chịu trách nhiệm phê duyệt.
4. **So với baseline:** kiểm tra quyền tối thiểu, branch/ruleset, required checks, runner isolation, secret scope và registry policy.
5. **Đánh giá nhu cầu:** owner xác nhận quyền, resource và thời hạn còn cần thiết.
6. **Phân tách phê duyệt:** người có quyền được rà soát không tự phê duyệt quyền của chính mình; quyền đặc quyền cần reviewer độc lập.
7. **Quyết định:** giữ, giảm scope, chuyển owner, thu hồi, điều tra hoặc tạo exception có thời hạn.
8. **Thực thi:** áp dụng thay đổi qua quy trình change được bảo vệ.
9. **Xác minh:** đọc lại cấu hình từ hệ thống nguồn để xác nhận thay đổi có hiệu lực.
10. **Đóng kỳ review:** lưu evidence, danh sách pending, người chịu trách nhiệm và ngày đến hạn.

Không đánh dấu review hoàn tất chỉ vì đã gửi email hoặc tạo ticket. Cần có quyết định cụ thể cho từng quyền hoặc nhóm quyền, người xác nhận, thời điểm và bằng chứng cấu hình sau xử lý.

## 6. Rà soát quyền repository và organization

Các câu hỏi cần kiểm tra:

- Có account cá nhân nào giữ organization owner hoặc repository admin mà không còn nhiệm vụ?
- Team nào có quyền write/admin trên nhiều repository hơn phạm vi công việc?
- Collaborator bên ngoài còn quyền truy cập sau khi hợp đồng hoặc dự án kết thúc?
- Bot/App installation có quyền trên toàn organization trong khi chỉ cần vài repository?
- Branch protection/ruleset có yêu cầu PR, review độc lập và required status checks?
- Admin bypass có bị giới hạn và audit không?
- CODEOWNERS có owner hiện tại, team còn hoạt động và review bắt buộc?
- Secret/release file/policy path có owner chuyên trách?
- Token/deploy key cũ có còn được sử dụng và có scope rộng?
- Repository archive/transfer có thu hồi integration và deploy permission liên quan?

Ưu tiên quyền theo vai trò và team thay vì cấp trực tiếp cho từng cá nhân nếu nền tảng hỗ trợ. Tuy nhiên, membership của team cũng phải được rà soát; nhóm quá rộng có thể làm mất ý nghĩa của role-based access.

Với quyền admin hoặc bypass, yêu cầu business justification, owner, MFA, audit và quy trình cấp quyền tạm thời. Không để tài khoản dùng chung đứng tên admin vì sẽ mất khả năng quy trách nhiệm.

## 7. Rà soát workflow và quyền của job

Workflow có thể tự khai báo quyền token hoặc gọi action/reusable workflow bên ngoài. Rà soát cần xem quyền thực tế ở từng job và các nguồn code được thực thi.

Kiểm tra:

- Workflow nào còn được trigger và workflow nào đã lỗi thời?
- Có job nào dùng quyền write-all hoặc quyền rộng ở cấp workflow?
- Job nào nhận quyền cấp OIDC token, ghi package, ghi repository hoặc quyền deploy?
- Có workflow nào chạy mã PR/fork trong context có secret hoặc quyền cao?
- Action/reusable workflow có được pin bằng commit SHA hoặc digest?
- Workflow đặc quyền có được bảo vệ bằng CODEOWNERS và review độc lập?
- Required check có thể bị skip, đổi tên hoặc thay nguồn không?
- Self-hosted runner có được gán cho workflow không đáng tin?
- Workflow có còn sử dụng secret, token hoặc environment không?
- Có job nào giữ credential qua artifact, cache, output hoặc workspace?

So sánh quyền khai báo với quyền cần cho từng hành động. Một job scan source thường chỉ cần read; job ký cần identity ký riêng; job publish cần quyền ghi package cụ thể; job deploy cần role trên target environment. Không giữ quyền ghi rộng ở cấp workflow chỉ để một step sử dụng.

Nếu reusable workflow được gọi từ repository khác, ghi revision được pin, owner và trust boundary. Khi owner/revision thay đổi, kích hoạt review ngoài chu kỳ.

## 8. Rà soát runner và môi trường thực thi

Runner là nơi mã và credential cùng tồn tại. Một runner có quyền network hoặc host access rộng có thể làm tăng blast radius của một job.

Inventory và review:

- Runner group, repository access và workflow allowlist.
- Hosted/self-hosted, ephemeral/persistent và lifecycle.
- OS/image version, patch level, agent version và provisioning source.
- Network route, egress, access tới metadata service, internal API và production.
- Docker socket, privileged container, host mount và local administrator.
- Cache/workspace sharing giữa job có trust level khác nhau.
- Runner registration token, instance identity và certificate.
- Quyền quản trị runner và khả năng thay image/label.
- Log/telemetry, heartbeat và cách thu hồi instance.
- Runner không hoạt động hoặc không có owner.

Runner đặc quyền nên tách khỏi runner chạy PR/fork. Ưu tiên ephemeral runner được tạo từ image đã xác minh và hủy sau job. Nếu phải dùng persistent runner, yêu cầu cleanup, kiểm tra drift và chứng minh credential/cache không còn sau khi job kết thúc.

Rà soát cấu hình runner phải bao gồm quyền ở cloud/IAM và network layer, không chỉ label trong CI console. Label production không tự chứng minh runner thực sự được cô lập hoặc chỉ workflow được phép mới có thể sử dụng.

## 9. Rà soát secret, certificate và workload identity

Với mỗi secret hoặc identity, ghi rõ owner, purpose, consumer, scope, thời điểm tạo, lần dùng gần nhất, rotation/expiry và cơ chế revoke.

Kiểm tra:

- Secret được lưu ở repository, organization, environment hay external secret manager?
- Workflow/job nào có thể đọc secret?
- Secret có bị chia sẻ giữa dev/staging/production không?
- Có secret nào không có owner hoặc consumer đã nghỉ hoạt động?
- Token có quyền admin/write rộng hơn nhu cầu?
- Certificate/private key có expiry, rotation và revocation rõ?
- OIDC trust có ràng buộc repository, workflow, ref, event, environment và audience?
- Cloud role có session duration ngắn và permission policy hẹp?
- Secret có xuất hiện trong log, artifact, cache, output hoặc runner workspace?
- Có credential dài hạn nào có thể thay bằng short-lived token hoặc dynamic lease?

Không tự động thu hồi chỉ vì một secret không có hoạt động gần đây; trước tiên xác minh consumer và owner. Nhưng secret không có owner, purpose hoặc bằng chứng sử dụng cần được đánh dấu để điều tra và lên lịch revoke. Khi thay credential, cập nhật consumer, xác minh không còn sử dụng bản cũ rồi thu hồi; không để hai credential cùng quyền tồn tại vô thời hạn.

## 10. Rà soát registry, artifact và quyền ký

Quyền với artifact có thể cho phép thay nội dung phát hành hoặc phá hủy bằng chứng.

Registry/package:

- Ai có quyền pull, push, delete, overwrite và quản lý retention?
- Tag/version có immutable cho release không?
- Publisher identity có giới hạn theo repository/workflow?
- Có package orphan, version không owner hoặc token publisher không còn dùng?
- Mirror/cache có đồng bộ deny/quarantine state?
- Audit push/pull/delete có được lưu độc lập?

Signing/KMS/HSM:

- Key owner, key purpose, allowed signer identity và policy version là gì?
- Ai có thể yêu cầu ký, rotate, disable hoặc export key material?
- Signer có thể ký mọi digest hay chỉ artifact/repository được phép?
- Có separation giữa người build, người ký và người approve release?
- Key/certificate có expiry, rotation, revocation và incident procedure?
- Signing audit có liên kết request ID, artifact digest và workload identity?

Quyền ký không đồng nghĩa quyền publish; quyền publish không đồng nghĩa quyền deploy. Tách role theo hành động và resource để một credential bị lộ không thể thực hiện toàn bộ chuỗi phát hành.

## 11. Rà soát deployment environment và quyền production

Production là miền cần kiểm soát chặt vì một quyền nhỏ có thể gây thay đổi trực tiếp tới dịch vụ và dữ liệu.

Rà soát:

- Danh sách required reviewer và điều kiện không tự phê duyệt.
- Protected branch/tag và workflow được phép deploy.
- Cloud role, Kubernetes RBAC, namespace và resource scope.
- Deployment broker, service account và OIDC trust.
- Quyền rollback, scale, secret read và thay đổi network.
- Approval có gắn với artifact digest, source SHA và target environment?
- Exception/break-glass có owner, approver, expiry và audit?
- Deployment history, runtime image digest và cloud/Kubernetes audit.
- Quyền quản trị environment, runner group và secret mapping.
- Tài khoản/vendor/third-party integration còn quyền truy cập production.

Tách quyền approve khỏi quyền thực thi deploy khi rủi ro yêu cầu dual control. Người tạo release không nên tự approve chính release của mình. Nếu nền tảng không hỗ trợ ngăn tự phê duyệt, triển khai policy/broker kiểm tra actor và approver độc lập trước side effect.

## 12. So sánh cấu hình thực tế với baseline và phát hiện drift

Rà soát chỉ có giá trị khi biết cấu hình hiện tại có khác chuẩn được phê duyệt hay không. Baseline nên được version hóa dưới dạng policy-as-code hoặc cấu hình quản trị có owner.

| Cấu hình | Baseline mong đợi | Dấu hiệu drift |
|---|---|---|
| Workflow token | Quyền tối thiểu theo job | Quyền ghi toàn cục hoặc quyền không có nhu cầu |
| Required checks | Gate bắt buộc từ nguồn tin cậy | Check bị xóa, skip hoặc đổi provider |
| Branch/ruleset | PR + review + owner review | Direct push hoặc bypass mở rộng |
| OIDC trust | Claims cụ thể theo workflow/ref/environment | Subject wildcard quá rộng |
| Runner | Ephemeral, image được quản lý | Runner cũ, persistent hoặc network mở |
| Secret | Owner, consumer, expiry/rotation | Secret orphan hoặc không rõ scope |
| Registry | Immutable release, publisher allowlist | Overwrite/delete rộng |
| Signing | Key purpose và signer scope hẹp | Nhiều workload dùng chung signer |
| Production | Approval độc lập và target cố định | Self-approval hoặc role admin |
| Audit | Log độc lập, retention được bảo vệ | Logging tắt hoặc retention bị giảm |

Phân loại drift:

- **Expected:** thay đổi đã có ticket/approval và nằm trong thời gian hiệu lực.
- **Unapproved:** thay đổi không có record phê duyệt.
- **Stale:** cấu hình không còn owner hoặc phục vụ hệ thống đã ngừng.
- **Unknown:** không thể xác định nguồn hoặc mục đích thay đổi.
- **Critical:** mở rộng quyền đặc quyền, tắt gate, thay trust root hoặc làm mất audit.

Drift critical cần chặn hành động liên quan hoặc kích hoạt incident theo policy. Không tự động sửa cấu hình nếu chưa hiểu tác động; trước tiên bảo toàn bằng chứng, xác định owner và dùng quy trình change có kiểm soát.

## 13. Bằng chứng và tiêu chí quyết định review

Mỗi mục review nên có một record đủ để người khác kiểm tra lại:

- Principal/resource được rà soát và ID ổn định.
- Permission/trust/config hiện tại từ nguồn authoritative.
- Owner và mục đích sử dụng đã xác nhận.
- Usage evidence trong khoảng thời gian xác định.
- Baseline/policy version được so sánh.
- Rủi ro hoặc drift được phát hiện.
- Quyết định: retain, reduce, transfer, revoke, investigate hoặc exception.
- Reviewer, approver, timestamp và ticket/change reference.
- Ngày đến hạn hoặc kỳ review tiếp theo.
- Evidence sau khi thay đổi và kết quả xác minh.

Không dùng một checkbox reviewed chung cho hàng trăm quyền nếu không có cách xác định từng principal đã được xem xét. Có thể nhóm theo policy hoặc team khi quyền, owner và mục đích giống nhau, nhưng các ngoại lệ và quyền đặc biệt phải được review riêng.

Tiêu chí quyết định:

| Kết quả | Khi nào dùng | Hành động |
|---|---|---|
| Retain | Nhu cầu, owner, scope và cấu hình còn phù hợp | Giữ, ghi lý do và ngày review tiếp |
| Reduce | Quyền rộng hơn nhu cầu | Giảm scope/role/resource |
| Transfer | Owner đã thay đổi | Chuyển owner, xác nhận trách nhiệm |
| Revoke | Không còn nhu cầu hoặc credential không được phép | Thu hồi và xác minh hiệu lực |
| Investigate | Nguồn, usage hoặc owner không rõ | Tạm hạn chế theo risk policy và mở điều tra |
| Exception | Có nhu cầu tạm thời và risk được chấp nhận | Approver độc lập, compensating control, expiry |

## 14. Quản lý exception và quyền khẩn cấp

Một exception không nên trở thành cách giữ quyền dư thừa lâu dài. Yêu cầu ngoại lệ phải nêu:

- Quyền hoặc cấu hình baseline cần miễn.
- Principal, repository, workflow, artifact hoặc environment liên quan.
- Lý do nghiệp vụ và rủi ro còn lại.
- Phạm vi, hành động được phép và thời hạn.
- Biện pháp bù trừ như approval bổ sung, monitoring hoặc network restriction.
- Owner chịu trách nhiệm khắc phục.
- Approver độc lập theo risk tier.
- Ticket/incident và điều kiện thu hồi.

Break-glass cần được rà soát sau mỗi lần sử dụng. Kiểm tra ai kích hoạt, quyền nào được cấp, target nào bị tác động, có đúng thời hạn không, credential đã bị thu hồi chưa và audit có đầy đủ không. Không để break-glass account trở thành tài khoản admin thường trực.

Hệ thống nên tự cảnh báo trước khi exception hết hạn và deny quyền sau expiry nếu nền tảng hỗ trợ. Nếu không thể tự thu hồi, phải có owner và ticket được theo dõi tới khi xác minh hoàn tất.

## 15. Tự động hóa inventory và evidence collection

Tự động hóa giúp giảm sai sót và tăng độ bao phủ, nhưng automation không nên tự phê duyệt quyền chỉ dựa trên usage hoặc metadata chưa xác minh.

Một quy trình tự động có thể:

1. Chạy theo lịch bằng workload identity read-only.
2. Thu thập principal, permission, runner, secret metadata và policy configuration từ API.
3. Chuẩn hóa ID, owner, scope, last-used và expiry.
4. So sánh với baseline được bảo vệ.
5. Phát hiện quyền không owner, wildcard, stale, drift và exception sắp hết hạn.
6. Tạo review package cho owner/reviewer.
7. Ghi decision và evidence sau khi con người hoặc policy engine có thẩm quyền phê duyệt.
8. Xác minh lại cấu hình sau khi remediation được thực hiện.

Không đưa secret value vào inventory; chỉ lưu secret identifier, metadata, consumer và rotation/expiry. Không dùng token admin để thu thập mọi thứ nếu có thể chia thành connector read-only theo miền.

Ví dụ policy review minh họa:

```yaml
reviewPolicy:
  version: "2026.3"
  cadence:
    organizationAdmin: P30D
    productionDeploy: P30D
    repositoryAdmin: P90D
    registryPublisher: P90D
    nonProductionAccess: P180D
  requiredEvidence:
    - principalId
    - resourceId
    - permissionSet
    - ownerId
    - purpose
    - sourceSystem
    - lastUsedAt
    - policyVersion
    - reviewerId
    - decision
  decisions:
    - retain
    - reduce
    - transfer
    - revoke
    - investigate
    - exception
  exception:
    requireIndependentApprover: true
    requireExpiry: true
    maximumDays: 30
    autoExpire: true
  missingOwner:
    decision: investigate
  unknownPermission:
    decision: deny
```

Các chu kỳ và thời hạn trong ví dụ là giá trị minh họa, cần điều chỉnh theo policy của tổ chức. Policy thực tế nên được lưu ở repository quản trị, review bằng CODEOWNERS và thay đổi có audit. Không để repository đang được rà soát tự sửa policy áp dụng cho chính nó.

## 16. Ví dụ GitHub Actions thu thập review evidence

Ví dụ sau chạy theo lịch và chỉ thu thập metadata bằng token read-only. Action được pin bằng commit SHA đầy đủ, phải lấy dữ liệu từ API chính thức và xuất báo cáo không chứa secret. Workflow không tự thu hồi quyền; quyết định remediation đi qua quy trình approval/change riêng.

```yaml
name: access-and-config-review-inventory

on:
  schedule:
    - cron: "17 3 1 * *"
  workflow_dispatch:

permissions: {}

jobs:
  collect:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
      actions: read
      packages: read
    steps:
      - name: Collect access and configuration inventory
        uses: ORG/collect-governance-evidence@<40_HEX_COMMIT_SHA>
        with:
          policy-ref: protected-governance-policy
          include-human-principals: "true"
          include-machine-principals: "true"
          include-runner-and-workflow-config: "true"
          include-secret-values: "false"

      - name: Validate and publish review package
        uses: ORG/validate-review-package@<40_HEX_COMMIT_SHA>
        with:
          require-owner: "true"
          require-source-system: "true"
          reject-secret-values: "true"
          output-format: "signed-json"
```

Trước khi áp dụng:

1. Thay action placeholder bằng commit SHA đầy đủ đã review; xác minh action chỉ đọc metadata từ API và không chạy code từ repository đang được kiểm tra.
2. Scope permission phải khớp API thực tế của organization/provider; nếu provider không hỗ trợ permission ở mức đó, dùng GitHub App/service principal read-only với repository/org scope nhỏ nhất.
3. Không cấp quyền đọc secret value, OIDC token, ghi package, admin hoặc deployment cho collector.
4. Không export secret value, token, private key hoặc authorization header; chỉ lấy metadata cần cho review.
5. Review package phải có source system, timestamp, policy version, principal/resource ID và evidence reference để truy xuất lại.
6. Chữ ký review package phải đến từ identity riêng của collector; chữ ký chỉ xác nhận nguồn tạo package, không thay thế quyết định của reviewer.
7. Tạo issue/ticket hoặc review record cho owner; yêu cầu approver độc lập cho quyền đặc quyền.
8. Remediation phải qua workflow/change được bảo vệ, sau đó collector chạy lại để xác minh quyền đã thay đổi.

Ví dụ minh họa luồng thu thập bằng chứng. Permission names và API scope cần được điều chỉnh theo provider; không sao chép cấu hình nếu nền tảng không hỗ trợ đúng các scope này.

## 17. Đo lường hiệu quả của access review

Đo lường giúp biết quy trình có thực sự giảm quyền dư thừa hay chỉ hoàn thành biểu mẫu.

Các chỉ số hữu ích:

- Tỷ lệ principal có owner và purpose được xác nhận.
- Tỷ lệ quyền đặc quyền được review đúng hạn.
- Số quyền admin/write bị giảm hoặc thu hồi.
- Số service account/bot không có owner.
- Số OIDC trust policy có wildcard hoặc scope rộng.
- Số secret/key không có expiry/rotation evidence.
- Số runner không hoạt động, image cũ hoặc không có owner.
- Số exception quá hạn hoặc thiếu compensating control.
- Thời gian trung bình từ phát hiện drift tới remediation.
- Tỷ lệ remediation đã được xác minh từ control plane.
- Số bypass hoặc config change không có ticket/approval.
- Số trace/audit gap ảnh hưởng khả năng chứng minh quyết định.

Không đặt mục tiêu chỉ giảm số lượng quyền vì một số quyền cần thiết cho vận hành. Đánh giá chất lượng dựa trên việc quyền có owner, scope phù hợp, thời hạn rõ, evidence đầy đủ và remediation được xác minh. Theo dõi false positive để cải thiện inventory và baseline.

## 18. Checklist cho mỗi kỳ rà soát

- **Scope:** Đã bao gồm repository, workflow, runner, identity, secret, registry, signing và deploy?
- **Inventory:** Dữ liệu lấy từ API/control plane có timestamp và source rõ ràng?
- **Ownership:** Mỗi principal/resource có owner và purpose?
- **Human access:** Thành viên, team, collaborator và admin còn đúng nhiệm vụ?
- **Machine access:** Bot, App, service account và workload identity có scope tối thiểu?
- **Workflow:** Quyền token theo job, action/reusable workflow và secret consumer còn cần thiết?
- **Runner:** Runner group, image, network, lifecycle và quyền quản trị đáp ứng baseline?
- **Secrets:** Secret/certificate có owner, consumer, expiry, rotation và revoke?
- **Registry/signing:** Publisher, delete/overwrite, signer và KMS permission được tách biệt?
- **Deployment:** Production approver, role, target và rollback permission có đúng?
- **Configuration drift:** Branch/ruleset, required checks, OIDC trust, retention và audit không bị nới lỏng trái phép?
- **Evidence:** Có source, ID, policy version, reviewer, decision và kết quả sau remediation?
- **Exceptions:** Có owner, approver độc lập, compensating control và expiry?
- **Follow-up:** Mọi finding có người chịu trách nhiệm, hạn xử lý và xác minh đóng?

## Kết luận

Rà soát quyền truy cập và cấu hình định kỳ phải dựa trên inventory từ nguồn authoritative, phân loại rủi ro và owner rõ ràng. Hãy xem xét cả human principal, bot, workload identity, runner, secret, registry, signer và deployment; so sánh với baseline được bảo vệ; yêu cầu reviewer độc lập cho quyền đặc quyền; rồi giữ, giảm, chuyển, thu hồi hoặc tạo exception có thời hạn. Tự động hóa có thể thu thập và phát hiện drift, nhưng quyết định phải có policy, bằng chứng và audit. Một kỳ review chỉ hoàn tất khi remediation đã được áp dụng và xác minh lại từ hệ thống quản trị.
