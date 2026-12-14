# Quy trình tiếp nhận, đổi quyền và gỡ bỏ thành phần

Trong module **DEVSECOPS_PIPELINE_SECURITY**, pipeline CI/CD được ghép từ nhiều thành phần: action/plugin, reusable workflow, shared library, runner image, build tool, dependency, secret integration, artifact registry, scanner và deployment connector. Mỗi thành phần có thể đưa code vào môi trường thực thi, nhận credential, đọc source, ghi artifact hoặc tác động tới hạ tầng. Vì vậy, việc thêm một thành phần mới, thay đổi quyền của thành phần đang dùng hoặc gỡ bỏ nó đều là thay đổi trust boundary cần được quản trị.

Quy trình tiếp nhận, đổi quyền và gỡ bỏ thành phần thiết lập vòng đời thống nhất từ lúc có nhu cầu đến khi thành phần được sử dụng hoặc thu hồi hoàn toàn. Mỗi quyết định phải xác định thành phần, nguồn gốc, owner, phạm vi sử dụng, quyền hiệu lực, evidence kiểm chứng và cách quay lại trạng thái an toàn. Việc cài một plugin hoặc thêm một action vào workflow không chỉ là thao tác kỹ thuật; nó có thể mở rộng quyền của mọi job sử dụng thành phần đó.

Mục tiêu của bài học là xây dựng quy trình có thể kiểm tra cho ba loại thay đổi:

- **Tiếp nhận:** đánh giá và cho phép một thành phần mới tham gia pipeline.
- **Đổi quyền:** thay đổi permission, secret access, identity, runner scope hoặc quyền trên resource của thành phần hiện hữu.
- **Gỡ bỏ:** ngừng sử dụng, thu hồi quyền/credential, xóa cấu hình và xác minh không còn đường thực thi hoặc truy cập tồn dư.

## 1. Xác định thành phần thuộc phạm vi quản trị

Thành phần pipeline là bất kỳ code, service, identity, image, package hoặc integration nào ảnh hưởng đến quá trình build, kiểm tra, phát hành hay triển khai.

| Nhóm thành phần | Ví dụ | Rủi ro cần đánh giá |
|---|---|---|
| Pipeline code | Action, plugin, reusable workflow, shared library, template | Code được thực thi, quyền kế thừa, nguồn update |
| Runner/executor | VM image, container image, runner agent, executor plugin | Cô lập, host privilege, network, credential |
| Build toolchain | Compiler, package manager, build plugin, signing tool | Dependency integrity, script execution, version drift |
| Dependency | Library, package, base image, build action | Vulnerability, typosquatting, license, provenance |
| Security tooling | SAST/SCA scanner, secret scanner, policy engine | Độ tin cậy của kết quả, quyền đọc source/artifact |
| Identity integration | OIDC provider, service account, deploy identity | Trust policy, audience/subject, effective permissions |
| Secret integration | Secret manager, vault plugin, credential broker | Secret scope, rotation, audit, leakage |
| Artifact integration | Registry, package repository, cache, artifact store | Read/write/delete, immutability, retention |
| Deployment integration | Kubernetes connector, cloud deploy plugin, IaC provider | Target scope, approval, production impact |
| Observability/audit | Log shipper, telemetry agent, audit exporter | Data exposure, log integrity, retention |

Không chỉ quản lý thành phần được cài đặt trực tiếp. Một action có thể gọi action khác; plugin có thể tải thư viện lúc chạy; reusable workflow có thể tham chiếu template ngoài; runner image có thể chứa binary và credential helper. Inventory phải ghi cả dependency bắc cầu và nguồn tải động khi chúng có ảnh hưởng tới trust.

## 2. Một thành phần có thể tác động những gì?

Trước khi tiếp nhận hoặc đổi quyền, lập bản đồ khả năng thực tế:

- Đọc source, pull request, branch protection metadata hoặc repository variables.
- Đọc/ghi cache, artifact, package registry hoặc release tag.
- Nhận token CI, OIDC token, secret, certificate hoặc signing request.
- Thực thi lệnh trên runner host, container, VM hoặc Kubernetes pod.
- Truy cập network nội bộ, metadata endpoint, cloud API hoặc control plane.
- Thay đổi workflow, policy, runner configuration, IAM hoặc deployment target.
- Gửi log, source fragment, SBOM hoặc report tới dịch vụ bên ngoài.
- Tải và thực thi code/dependency khác trong lúc chạy.

Đánh giá cả quyền khai báo và quyền hiệu lực. Một plugin không yêu cầu secret trong manifest vẫn có thể đọc environment của process hoặc filesystem nếu chạy trong cùng job. Một runner label không phải security boundary nếu nhiều nhóm job cùng dùng một host hoặc service account.

## 3. Nguyên tắc quản trị vòng đời

Áp dụng các nguyên tắc sau cho mọi thay đổi thành phần:

1. **Có nhu cầu và owner:** nêu mục đích, consumer, người chịu trách nhiệm và ngày review.
2. **Có định danh:** ghi tên, vendor/project, version, digest, nguồn và dependency.
3. **Có đánh giá rủi ro:** xét quyền, nguồn code, data access, network và blast radius.
4. **Có kiểm chứng:** xác minh nguồn phát hành, chữ ký/checksum, provenance và scan evidence phù hợp.
5. **Có phạm vi:** giới hạn repository, workflow, runner pool, environment và resource.
6. **Có approval:** người phê duyệt độc lập với requester khi mức rủi ro yêu cầu.
7. **Có kiểm soát thực thi:** policy được enforce ở control plane, IAM, registry hoặc runner.
8. **Có audit:** lưu request, diff, approver, decision, rollout và kết quả.
9. **Có kế hoạch thu hồi:** biết cách revoke token, gỡ integration, dọn cache và xử lý artifact.
10. **Có xác minh sau thay đổi:** kiểm tra quyền thực tế và xác nhận không còn đường truy cập cũ.

Không tiếp nhận thành phần chỉ dựa vào tên phổ biến, số lượt tải hoặc việc nó đã được một repository khác sử dụng. Những dữ kiện đó có thể hỗ trợ đánh giá nhưng không thay thế xác minh publisher, source, version và quyền.

## 4. Vòng đời và các cổng quyết định

Một vòng đời thành phần có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| **REQUESTED** | Có nhu cầu tiếp nhận hoặc thay đổi | Có requester, owner và mục đích |
| **ASSESSING** | Đang kiểm tra nguồn, quyền và rủi ro | Evidence và phạm vi được thu thập |
| **APPROVED** | Được chấp thuận với scope/version cụ thể | Approval authority hợp lệ |
| **PILOT** | Đang thử trong phạm vi giới hạn | Test và monitoring được bật |
| **ACTIVE** | Được phép sử dụng theo policy | Pilot đạt và inventory được cập nhật |
| **CHANGE_PENDING** | Có đề nghị đổi version/quyền/cấu hình | Diff và impact assessment sẵn sàng |
| **SUSPENDED** | Tạm ngừng vì nghi ngờ hoặc điều kiện không còn đạt | Có quyết định điều tra/khôi phục |
| **RETIRING** | Đang gỡ khỏi consumer và thu hồi quyền | Consumer migration được xác nhận |
| **REVOKED** | Credential/trust/permission đã bị thu hồi | Không còn được phép thực thi |
| **RETIRED** | Gỡ bỏ hoàn tất và evidence được lưu | Kiểm tra residual access đạt |

Không cho một thành phần chuyển thẳng từ REQUESTED sang ACTIVE chỉ vì đã cài được. Với thay đổi khẩn cấp, dùng quy trình break-glass được phê duyệt và hậu kiểm; vẫn cần record, actor, scope và thời hạn.

## 5. Hồ sơ tiếp nhận thành phần

Mỗi request cần có thông tin đủ để người review xác định chính xác thứ gì đang được đưa vào pipeline:

- Tên chuẩn, loại thành phần, vendor/maintainer và URL nguồn chính thức.
- Version cụ thể, digest/checksum, tag/release và commit SHA nếu có.
- Publisher identity, chữ ký hoặc provenance của bản phát hành.
- Mục đích sử dụng, consumer, repository/project và workflow/job liên quan.
- Dependency trực tiếp/bắc cầu và cách tải dependency lúc build/runtime.
- Permission/token/secret mà thành phần yêu cầu hoặc có thể truy cập.
- Dữ liệu thành phần đọc, ghi, truyền ra ngoài và retention của dịch vụ nhận.
- Runner/executor, network endpoint và resource đích.
- Kết quả vulnerability/license scan, review source và test.
- Owner, reviewer, approver, thời hạn review và kế hoạch gỡ bỏ.

Định danh phải đủ chính xác để tránh nhầm package cùng tên từ registry khác nhau. Ghi namespace, registry, publisher và digest; không chỉ ghi latest, tên package hoặc branch.

## 6. Xác minh nguồn gốc và tính toàn vẹn

Nguồn tải là một phần của trust decision. Một dependency có tên đúng nhưng đến từ publisher hoặc registry giả mạo vẫn có thể đưa mã độc vào pipeline.

Các bước kiểm tra:

- Lấy package/action/plugin từ registry hoặc repository chính thức được allowlist.
- Xác minh publisher, organization, maintainer và lịch sử phát hành.
- Pin version bất biến; ưu tiên commit SHA hoặc digest thay vì tag mutable.
- Kiểm tra checksum/signature bằng trust root đã được quản trị.
- Xác minh provenance/attestation nếu publisher cung cấp.
- So sánh source commit, build workflow và release artifact khi có evidence.
- Kiểm tra dependency bắc cầu, script cài đặt và binary tải trong lúc chạy.
- Lưu digest của nội dung đã được chấp thuận trong inventory.

Nếu không thể xác minh chữ ký hoặc provenance, ghi rõ giới hạn và đánh giá rủi ro. Với thành phần có quyền cao hoặc ảnh hưởng release, thiếu bằng chứng nguồn gốc có thể là lý do từ chối. Không tự tạo checksum từ một file vừa tải rồi coi checksum đó chứng minh publisher đáng tin; checksum chỉ giúp nhận biết nội dung sau khi đã có nguồn tham chiếu đáng tin.

## 7. Đánh giá quyền và phạm vi truy cập

Review quyền trước khi cài đặt hoặc thay đổi. Phân biệt quyền được yêu cầu, quyền được cấp và quyền mà process thực tế có thể sử dụng.

Kiểm tra:

- API permission/token scope và quyền kế thừa từ workflow/project/organization.
- Secret/variable/environment mà thành phần có thể đọc.
- OIDC issuer, audience, subject claim và trust policy.
- File system, workspace, host socket, container runtime và mounted volume.
- Network egress, DNS, proxy, metadata service và private endpoint.
- Registry/package permissions: pull, push, overwrite, delete, administer.
- Cloud/IAM/Kubernetes role và resource scope.
- Khả năng tạo process con, tải code hoặc gọi plugin khác.

Áp dụng quyền tối thiểu theo job và thời điểm. Nếu thành phần chỉ cần đọc package, cấp read-only cho namespace cần thiết. Nếu chỉ cần publish artifact, credential write chỉ được cấp trong publish job sau khi gate đạt. Không cấp quyền admin toàn tổ chức để xử lý một thao tác trên một repository.

## 8. Đánh giá rủi ro và phân cấp phê duyệt

Mức review phụ thuộc vào quyền và blast radius:

| Mức | Ví dụ | Review tối thiểu |
|---|---|---|
| Thấp | Formatter hoặc linter không có secret/network access | Owner review, dependency/license scan |
| Trung bình | Action đọc source, tải dependency hoặc gửi report | Owner và security/platform review theo policy |
| Cao | Plugin đọc secret, ghi registry, cấp OIDC hoặc chạy trên runner dùng chung | Security, platform/IAM owner và test trong sandbox |
| Rất cao | Thành phần quản trị runner, policy engine, signing, IAM hoặc production deploy | Nhiều approver độc lập, threat review và rollout có kiểm soát |

Đánh giá các yếu tố: nguồn code, quyền hiệu lực, mức cô lập, dữ liệu truy cập, network, độ phức tạp dependency, lịch sử sự cố, khả năng cập nhật và hậu quả khi bị chiếm quyền. Một plugin nhỏ chạy trong controller có quyền admin có thể rủi ro cao hơn một thư viện lớn chạy trong sandbox.

Requester không tự approve thay đổi của mình. Người quản trị nền tảng không mặc nhiên được bỏ qua security review khi thay đổi trust root hoặc runner fleet.

## 9. Tiếp nhận action, plugin và reusable workflow

Action/plugin/shared workflow có thể thực thi code với quyền của job hoặc controller. Trước khi đưa vào sử dụng:

- Review source hoặc artifact đã phát hành, entrypoint và install script.
- Kiểm tra quyền token, secret, environment variable và filesystem.
- Kiểm tra dependency, dynamic download, telemetry và outbound network.
- Pin action/library theo commit SHA hoặc version bất biến đã xác minh.
- Kiểm tra lịch sử release, maintainer và quy trình security disclosure.
- Thử trong repository và runner sandbox riêng.
- Xác minh output, artifact và cache không làm rò rỉ dữ liệu hoặc vượt trust boundary.
- Đặt allowlist consumer và version; theo dõi version đang sử dụng.

Reusable workflow cần contract input/output có schema. Không truyền toàn bộ secret hoặc permission của caller nếu không cần. Kiểm tra caller repository/ref và ngăn workflow dùng quyền của mình thay caller thực hiện hành động vượt phạm vi (confused deputy).

### Thay version

Mỗi version update là một change request mới. So sánh diff, changelog, dependency, permission và digest. Không tự động cập nhật hàng loạt production consumer chỉ vì upstream phát hành phiên bản mới. Thử canary trước và lưu phiên bản trước để rollback.

## 10. Tiếp nhận runner image và executor

Runner là nơi source và dependency được thực thi. Runner image, agent và executor cần được quản lý như thành phần đặc quyền.

Hồ sơ runner image nên có:

- Base image, OS version, package inventory và image digest.
- Runner agent/executor version và plugin được cài.
- User, group, capability, service account và quyền host.
- Container runtime, socket, mount, workspace và cleanup behavior.
- Network placement, egress policy, DNS và metadata access.
- Patch level, vulnerability scan, hardening baseline và endpoint protection.
- Cách build image, source pipeline, signer và provenance.

Không nhận image từ registry công khai chỉ vì tag có tên quen thuộc. Xác minh registry, publisher, digest và nguồn build. Tách pool untrusted, trusted build, release và production deployment; không đổi label để biến một runner yếu thành runner đặc quyền.

### Đổi runner permission

Thay service account, network, label, executor, host mount hoặc role là thay đổi quyền. Cần diff trước/sau, đánh giá job nào có thể nhận runner và kiểm tra quyền hiệu lực sau rollout. Nếu thêm quyền cloud, xác minh IAM ở phía cloud và ghi session/request ID.

## 11. Tiếp nhận dependency và build tool

Dependency có thể chạy script cài đặt, plugin hook hoặc code trong quá trình build. Đánh giá:

- Package manager/registry và namespace nguồn.
- Lockfile, checksum, signature và version resolution.
- Dependency bắc cầu, optional dependency và install hook.
- Vulnerability, license, maintainer health và release cadence.
- Binary/native extension và code tải động.
- Khả năng tái tạo build và cách ghi dependency inventory.
- Quyền truy cập registry và secret cần để tải package.

Ưu tiên lockfile và immutable digest. Không dùng credential publish để tải dependency. Nếu package cần credential private registry, dùng token read-only theo scope và thời hạn, không ghi vào lockfile, build log hoặc artifact.

### Dependency update

Update phải đi qua review và scan. Nếu thay version làm thay đổi package graph, tạo SBOM/evidence mới. Không giả định patch version luôn an toàn hoặc không thay đổi behavior. Với dependency quan trọng, kiểm tra changelog, source diff, signature và provenance trước khi promote.

## 12. Tiếp nhận integration với secret, identity và signing

Integration có thể tạo đường truy cập từ CI tới hệ thống bên ngoài. Đánh giá cả hai phía: quyền mà pipeline yêu cầu và trust policy của hệ thống đích.

- Dùng OIDC/workload identity khi nền tảng hỗ trợ.
- Ràng buộc issuer, audience, subject, repository, workflow, ref và environment.
- Tạo role/service account riêng theo capability và environment.
- Cấp credential ngắn hạn và thu hồi tự động sau job.
- Giới hạn secret theo project/environment/job và audit mỗi lần đọc.
- Không để private signing key trong workspace hoặc runner image.
- Dùng KMS/signing service với policy giới hạn signer identity và subject digest.
- Kiểm tra rotation, revocation, audit log và xử lý sự cố credential.

Khi tiếp nhận integration mới, thử cả allow và deny path. Chứng minh repository/ref không được phép sẽ không thể lấy token hoặc ký artifact. Không chỉ kiểm tra cấu hình thành công của trường hợp hợp lệ.

## 13. Quy trình tiếp nhận theo từng bước

Một quy trình intake có thể triển khai như sau:

1. **Request:** requester nêu mục đích, consumer, owner và thời gian cần.
2. **Inventory check:** xác định thành phần đã có chưa, version nào đang được dùng và có thể tái sử dụng không.
3. **Source verification:** xác minh publisher, registry, digest, signature và provenance.
4. **Permission review:** liệt kê quyền hiệu lực, secret, identity, network và resource.
5. **Security assessment:** scan, review source, license, dependency và threat model.
6. **Sandbox test:** kiểm tra hành vi, output, network, cleanup và failure mode.
7. **Approval:** owner/security/platform/IAM approver duyệt theo mức rủi ro.
8. **Controlled rollout:** pilot ở scope nhỏ, quan sát log và policy decision.
9. **Activation:** thêm vào allowlist/inventory, pin version và xác nhận consumer.
10. **Periodic review:** kiểm tra owner, version, CVE, quyền và trạng thái upstream.

Không cài vào production runner hoặc controller trước khi hoàn tất review cần thiết. Nếu cần thử nghiệm, dùng môi trường sandbox không có credential production.

## 14. Quy trình đổi quyền cho thành phần hiện hữu

Đổi quyền có thể làm tăng hoặc giảm khả năng của thành phần. Mọi thay đổi đều cần được đánh giá và audit, kể cả thay đổi nhằm giảm quyền.

### Trước thay đổi

- Xác định principal/identity và permission hiện tại.
- Xác định resource/action mới cần thiết và lý do.
- Xác định consumer, job, workflow và environment bị ảnh hưởng.
- Tính quyền hiệu lực từ role kế thừa, group, token, runner và hệ thống đích.
- Đề xuất quyền hẹp nhất và thời hạn nếu quyền chỉ cần tạm thời.
- Chuẩn bị test positive/negative, rollback và owner.

### Phê duyệt và thực thi

- Yêu cầu review độc lập nếu thêm write, admin, secret, signing hoặc production permission.
- Dùng change request gắn với diff và resource scope.
- Thay đổi ở nguồn authority (IAM/CI control plane/secret manager), không chỉ sửa label hoặc biến trong workflow.
- Cấp credential sau approval và chỉ trong bước cần dùng.
- Kiểm tra quyền thực tế bằng test hoặc audit decision.
- Ghi actor, before/after, timestamp, policy version và kết quả.

### Sau thay đổi

- Xác minh job được phép có thể thực hiện đúng hành động.
- Xác minh job/identity ngoài scope bị từ chối.
- Kiểm tra log, token lifetime, secret access và network path.
- Cập nhật inventory, owner và review date.
- Nếu quyền không còn cần thiết, thu hồi ngay và kiểm tra session/token đã cấp trước đó.

Không coi việc xóa một permission khỏi workflow YAML là đã thu hồi quyền nếu cloud role, project token hoặc runner host credential vẫn cho phép hành động đó.

## 15. Quản lý credential và secret khi đổi quyền

Khi permission thay đổi, xác định credential hiện hữu có cần rotate hoặc revoke không. Một token cũ có thể giữ quyền tới khi hết hạn dù policy mới đã được cập nhật.

- Tạo credential mới theo scope mới nếu cần.
- Chuyển consumer và xác minh hoạt động.
- Revoke token/key cũ và kiểm tra session đang hoạt động.
- Xóa credential khỏi runner variable, file, cache và secret binding cũ.
- Xác minh secret manager audit và IAM logs không còn truy cập ngoài dự kiến.
- Kiểm tra bản sao credential trong backup/log/artifact theo quy trình xử lý dữ liệu nhạy cảm.
- Ghi key ID/version và thời điểm revoke; không ghi giá trị credential.

Với OIDC, cập nhật trust policy và kiểm tra session duration/audience/subject. Với signing key, có thể cần rotate key, cập nhật trust store và xác minh signature của artifact trước/sau chuyển đổi.

## 16. Gỡ bỏ thành phần: chuẩn bị và lập bản đồ phụ thuộc

Gỡ bỏ không chỉ là xóa một dòng cấu hình. Thành phần có thể còn được gọi gián tiếp, được cache, có credential tồn tại hoặc có artifact phụ thuộc.

Trước khi retirement:

- Tìm tất cả workflow, repository, shared library và runner đang sử dụng.
- Tìm dependency bắc cầu, include/template, plugin hook và scheduled job.
- Xác định secret, token, service account, IAM role, deploy key và integration liên quan.
- Xác định artifact/cache/image được tạo hoặc tải bởi thành phần.
- Xác định log, report, SBOM, provenance và retention obligation.
- Xác định consumer thay thế và kế hoạch migration.
- Xác định ngày ngừng, owner và phương án rollback nếu migration thất bại.

Inventory phải dựa trên usage log, control plane và source search. Chỉ tìm tên trong một repository không đủ để chứng minh không còn consumer.

## 17. Quy trình retirement và thu hồi

Thứ tự gỡ bỏ cần tránh để lại credential hoạt động hoặc làm mất evidence:

1. Đánh dấu thành phần RETIRING và ngăn onboarding consumer mới.
2. Thông báo owner/consumer và chuyển sang phiên bản/thành phần thay thế.
3. Tắt trigger hoặc remove reference khỏi workflow theo change review.
4. Dừng job/schedule mới; chờ hoặc hủy run đang hoạt động theo incident/change plan.
5. Thu hồi token, key, certificate, OIDC trust và service account liên quan.
6. Xóa quyền registry, cloud, Kubernetes, secret manager và repository.
7. Gỡ runner/plugin/image hoặc connector khỏi pool/control plane.
8. Xóa cache/config/runtime artifact không còn cần, theo retention policy.
9. Xác minh không còn process, session, webhook, callback hoặc consumer truy cập.
10. Lưu evidence, cập nhật inventory và chuyển trạng thái RETIRED.

Nếu nghi ngờ compromise, ưu tiên revoke credential và cô lập thành phần ngay theo incident process; không chờ migration hoàn tất. Bảo toàn evidence trước khi xóa host hoặc artifact nếu việc đó không làm tăng rủi ro.

## 18. Thu hồi quyền và kiểm tra residual access

Sau khi gỡ bỏ, kiểm tra quyền tồn dư ở từng hệ thống:

- CI platform: app installation, runner registration token, project/group token, webhook và deploy key.
- Cloud IAM: role trust, access key, federated credential, STS session và resource policy.
- Secret manager: ACL, lease, token, certificate, secret binding và rotation schedule.
- Kubernetes: service account, RoleBinding/ClusterRoleBinding, kubeconfig và namespace secret.
- Registry: pull/push/delete token, robot account, package permission và immutable tag policy.
- Source control: bot/app access, branch protection bypass, webhook và deploy key.
- Network: firewall rule, security group, egress allowlist, DNS record và private endpoint.
- Signing: key grant, signer identity, certificate, trust store và revocation status.

Xác minh cả credential dài hạn lẫn session đã cấp trước đó. Thu hồi policy mới không tự động hủy token/session cũ nếu hệ thống không hỗ trợ revocation. Ghi thời điểm revoke và kết quả xác minh ở hệ thống authority.

## 19. Cache, artifact và dữ liệu sau retirement

Thành phần có thể đã tạo cache hoặc artifact được pipeline khác sử dụng. Cần phân loại:

- Cache dependency/build: xác định namespace, writer, reader, trust domain và thời hạn.
- Artifact release: giữ theo retention/compliance; xác minh digest/provenance trước khi tiếp tục dùng.
- Container image/runner image: đánh dấu deprecated, ngăn pull mới và xử lý tag mutable.
- SBOM/provenance/report: giữ evidence theo retention, gắn với digest và builder.
- Workspace/temp file: dọn sau khi xác minh không còn job cần.
- Secret/log: không xóa tùy tiện nếu cần evidence; xử lý theo quy trình dữ liệu nhạy cảm.

Không xóa artifact đã phát hành chỉ vì tool tạo ra nó bị retire. Đánh giá artifact có bị ảnh hưởng bởi compromise hay không, giữ evidence và quyết định quarantine/revoke/replace theo risk assessment.

## 20. Quản lý thay thế và migration

Khi thay một thành phần, không chuyển quyền cũ sang thành phần mới một cách tự động.

- So sánh capability, permission, data handling và dependency.
- Xác minh nguồn gốc/version/digest của thành phần thay thế.
- Thiết kế input/output contract và compatibility test.
- Cấp quyền mới theo least privilege; không sao chép toàn bộ secret scope.
- Pilot trên consumer giới hạn và theo dõi log/decision.
- Chuyển consumer theo nhóm, ghi version và ngày cutover.
- Xác minh rollback path và giữ phiên bản cũ trong thời gian được duyệt.
- Sau cutover, revoke credential và retire thành phần cũ.

Nếu hai thành phần cùng hoạt động trong giai đoạn chuyển đổi, tách identity và quyền. Không để cả thành phần cũ và mới cùng có quyền write production lâu hơn cần thiết.

## 21. Schema quản lý thành phần

Inventory nên có schema máy đọc được để hỗ trợ policy, audit và truy vấn vòng đời.

Ví dụ YAML:

```yaml
apiVersion: security.example.internal/v1
kind: PipelineComponent
metadata:
  componentId: comp-0184
  name: artifact-publisher
  type: reusable-workflow
spec:
  source:
    registry: scm.example.internal/platform/pipeline-library
    revision: "<FULL_COMMIT_SHA>"
    digest: "sha256:<APPROVED_DIGEST>"
    publisher: platform-security
  ownership:
    owner: team-platform
    reviewers:
      - team-security
  consumers:
    repositories:
      - repo-184
  permissions:
    ciToken:
      contents: read
      packages: write
    identity:
      audience: artifact-registry
      subject: "<PROTECTED_WORKFLOW_SUBJECT>"
  lifecycle:
    state: ACTIVE
    approvedAt: "<UTC_TIMESTAMP>"
    reviewAt: "<UTC_TIMESTAMP>"
    retirementPlan: "change-REQ-1842"
```

Đây là cấu trúc minh họa, không phải schema tiêu chuẩn. Cần định nghĩa type, enum, identity reference, timestamp, digest format và nguồn authority. Không đưa secret value vào inventory. Permission record cần được đối chiếu với effective permission từ control plane; file inventory không tự chứng minh quyền thực tế.

## 22. Ví dụ request đổi quyền

Một request đổi quyền nên mô tả quyền trước/sau và test xác minh:

```text
Change ID: REQ-1842
Component: artifact-publisher@<APPROVED_REVISION>
Principal: workload:release-pipeline
Resource: registry/project/payments
Action before: packages:read
Action requested: packages:write
Reason: publish the verified release digest
Scope: protected main workflow, release job only
Duration: short-lived identity per job
Approver: platform owner + security reviewer
Positive test: approved release can publish the requested digest
Negative test: pull request workflow and other repositories are denied
Rollback: revoke new grant and restore read-only policy
```

Ví dụ là nội dung request; approval phải được lưu ở change authority. Không cấp write ở organization scope nếu chỉ cần write vào một repository/package namespace.

## 23. Ví dụ kiểm tra quyền bằng policy

Pseudocode mô tả quyết định cho phép một component thực hiện hành động:

```python
def allow_component_action(component, request, policy):
    return all([
        component.state == "ACTIVE",
        component.digest in policy.approved_component_digests,
        request.repository_id in component.allowed_consumers,
        request.workflow_revision in policy.allowed_workflows,
        request.action in component.allowed_actions,
        request.resource in component.allowed_resources,
        request.identity.subject == component.expected_subject,
        request.identity.audience == component.expected_audience,
    ])
```

Đây là pseudocode. Trạng thái, digest, consumer, workflow revision và identity claim phải được lấy từ nguồn authority và verifier độc lập. Không tin các giá trị do workflow tự khai. Với state RETIRING, SUSPENDED, REVOKED hoặc RETIRED, từ chối request mới.

## 24. Tích hợp quy trình với GitHub Actions

Với GitHub Actions, quản trị component có thể gồm action reference, reusable workflow, environment, repository permission, GitHub App, self-hosted runner và secret.

- Dùng allowlist action/reusable workflow và pin theo commit SHA đã review.
- Quản lý reusable workflow trong repository được bảo vệ; ghi caller/consumer và version.
- Giới hạn GITHUB_TOKEN permission ở workflow/job.
- Theo dõi thay đổi app installation, repository access, runner group và environment reviewer.
- Dùng CODEOWNERS/ruleset cho workflow, policy và inventory.
- Gắn approval với change request và diff; audit admin bypass.
- Khi retire, xóa workflow reference, app access, runner registration và secret scope; xác minh webhook/token còn tồn tại.

Không coi việc xóa một action reference là đã gỡ toàn bộ quyền. GitHub App installation, deploy key, runner group và cloud trust policy có thể tồn tại độc lập với file workflow.

## 25. Tích hợp quy trình với GitLab CI và Jenkins

GitLab CI:

- Theo dõi include/component reference, CI template, runner, project/group variable và job token allowlist.
- Bảo vệ branch/tag chứa template dùng chung và yêu cầu review owner.
- Xác minh runner tag/protected status và project scope trước khi cho phép consumer.
- Khi đổi quyền, kiểm tra group inheritance, protected variables, environment và downstream pipeline.
- Khi retire, xóa include/trigger, runner assignment, token và integration; kiểm tra child pipeline/consumer.

Jenkins:

- Quản lý plugin, shared library, agent template và credential binding qua inventory.
- Review plugin publisher, version, dependency, script approval và quyền controller.
- Tách quyền Install/Upgrade Plugin, Configure, Manage Credentials và Script Approval.
- Khi đổi quyền, kiểm tra folder/job role, agent service account và credential scope.
- Khi retire, gỡ plugin/library reference, revoke credential, xóa agent/template và kiểm tra job còn phụ thuộc.

Feature và audit detail phụ thuộc phiên bản/gói triển khai. Kiểm tra effective permission bằng test trên instance thật, không suy luận chỉ từ tên role hoặc cấu hình YAML.

## 26. Kiểm thử trước và sau thay đổi

Mỗi request cần test phù hợp với loại thay đổi.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Thành phần từ publisher không được tin cậy | Intake bị từ chối |
| Digest khác version đã duyệt | Không cài hoặc không chạy |
| Action yêu cầu quyền vượt scope | Policy deny |
| PR/fork gọi workflow có secret production | Không nhận secret/identity |
| Consumer ngoài allowlist gọi reusable workflow | Request bị từ chối |
| Runner image đổi digest không có approval | Runner không vào trusted pool |
| Thành phần mới gửi dữ liệu ra endpoint ngoài policy | Egress bị chặn và alert |
| Quyền write được cấp cho release job đã duyệt | Positive test pass trong scope |
| Job khác thử dùng cùng identity | Negative test deny |
| Token cũ sau đổi quyền | Token/session bị revoke hoặc hết hiệu lực theo xác minh |
| Component ở trạng thái RETIRING/REVOKED | Không nhận request mới |
| Gỡ plugin nhưng còn consumer gián tiếp | Retirement chưa hoàn tất |
| Cache chứa output từ component cũ | Không được dùng nếu integrity/trust không xác minh |
| Audit source bị ngắt | Telemetry alert được phát |

Sau thay đổi, kiểm tra cả đường hợp lệ và đường bị từ chối. Một positive test thành công không chứng minh quyền đã được giới hạn; cần negative test để chứng minh actor/resource ngoài scope không thể thực hiện hành động.

## 27. Audit và bằng chứng vòng đời

Lưu các sự kiện sau:

- Request, business/technical rationale và owner.
- Component ID, type, source, version, digest, publisher và dependency inventory.
- Risk assessment, review findings, test result và approval event.
- Permission before/after, principal, resource, policy version và effective time.
- Pilot/rollout scope, consumer, workflow revision và runner identity.
- Secret/identity issuance, access, rotation và revocation reference.
- Retirement plan, consumer migration, cleanup result và residual access check.
- Artifact/cache disposition và retention decision.
- Exception/incident liên quan và quyết định cuối cùng.

Audit record phải có correlation ID và timestamp đáng tin cậy. Gửi log ra kho ngoài runner/repository để thành phần không thể xóa bằng cách tự gỡ hoặc thay log local. Không lưu secret value, token hoặc private key trong evidence.

## 28. Theo dõi định kỳ và phát hiện drift

Sau khi thành phần ở trạng thái ACTIVE, tiếp tục theo dõi:

- Version/digest có thay đổi ngoài quy trình không.
- Publisher, maintainer hoặc registry có thay đổi đáng kể không.
- Vulnerability/license/advisory mới có ảnh hưởng không.
- Consumer có tăng ngoài allowlist không.
- Permission, secret scope, OIDC trust hoặc network access có mở rộng không.
- Runner image/plugin/toolchain có drift khỏi baseline không.
- Thành phần đã deprecated hoặc hết hỗ trợ chưa.
- Owner còn active và review date còn hiệu lực không.
- Thành phần đã RETIRING có còn nhận request hoặc giữ credential không.

Phát hiện drift cần tạo ticket/alert có owner và severity. Với thay đổi nguồn hoặc quyền có thể dẫn tới compromise, suspend component, quarantine runner hoặc revoke credential theo incident policy. Không tự động cập nhật inventory thành trạng thái mới chỉ vì control plane đã đổi.

## 29. Xử lý sự cố liên quan thành phần

Khi publisher bị compromise, package độc hại, plugin có lỗ hổng nghiêm trọng hoặc credential bị lạm dụng:

1. Xác định component ID, version/digest, consumer và quyền hiệu lực.
2. Suspend hoặc block version bị ảnh hưởng tại registry/policy engine.
3. Revoke token, signing grant, OIDC trust hoặc credential liên quan.
4. Cô lập runner/job đang chạy thành phần; bảo toàn evidence cần thiết.
5. Tìm các run đã sử dụng version/digest và artifact được tạo.
6. Xác minh provenance, SBOM, signature và deployment history của artifact liên quan.
7. Quarantine/rebuild/replace artifact theo risk assessment.
8. Thông báo owner/consumer và hướng dẫn chuyển sang version an toàn.
9. Ghi timeline, audit evidence và quyết định khôi phục.
10. Thêm test, detection và cập nhật intake criteria để ngăn tái diễn.

Không chỉ nâng version rồi coi incident đã đóng. Xác định credential/session và artifact đã bị ảnh hưởng, kiểm tra downstream consumer và thu hồi quyền tồn dư.

## 30. Metrics quản trị thành phần

Các chỉ số giúp đánh giá chất lượng quy trình:

- Tỷ lệ thành phần có owner, source, version/digest và consumer inventory.
- Tỷ lệ thành phần có provenance/signature đã xác minh.
- Tỷ lệ thành phần có permission scope được review.
- Số component mới được pilot và tỷ lệ bị từ chối sau assessment.
- Thời gian từ request tới approval/activation.
- Số thay đổi permission có before/after evidence và negative test.
- Số thành phần deprecated/unsupported hoặc không có owner.
- Số credential/integration còn tồn tại sau retirement.
- Tỷ lệ retirement có residual access check đạt.
- Số consumer ngoài allowlist bị chặn.
- Số drift/incident theo publisher, component type và runner pool.
- Thời gian từ phát hiện compromise tới suspend/revoke.

Không tối ưu thời gian tiếp nhận bằng cách bỏ source verification hoặc security review. Tối ưu bằng inventory tốt, schema rõ, test tự động và approval theo mức rủi ro.

## 31. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ ghi tên thành phần, không ghi digest | Không biết chính xác code đã chạy | Pin revision/digest và lưu provenance |
| Dùng tag mutable như latest | Nội dung có thể đổi mà không qua review | Pin immutable version và kiểm tra drift |
| Cài plugin vào controller trước khi review | Mở rộng quyền control plane | Intake và sandbox test trước |
| Cấp quyền toàn tổ chức cho một job | Blast radius lớn | Scope theo repo/job/resource |
| Không kiểm tra dependency bắc cầu | Code tải động có thể né review | Inventory và scan dependency graph |
| Đổi permission chỉ trong YAML | Quyền IAM/token cũ vẫn hoạt động | Thu hồi ở authority và test effective access |
| Xóa reference nhưng giữ token | Thành phần đã gỡ vẫn truy cập được | Revoke credential/session và kiểm tra audit |
| Chỉ tìm consumer trực tiếp | Bỏ sót shared workflow/trigger gián tiếp | Kết hợp source search, control plane và usage log |
| Xóa artifact không theo retention | Mất bằng chứng hoặc phá release | Phân loại artifact và giữ evidence cần thiết |
| Chuyển quyền cũ sang component mới | Thành phần mới được cấp thừa quyền | Review capability và cấp quyền lại từ đầu |
| Không có owner/review date | Thành phần cũ tồn tại không ai quản lý | Owner bắt buộc và periodic review |

## 32. Checklist tiếp nhận, đổi quyền và gỡ bỏ

- [ ] Thành phần được phân loại và có component ID duy nhất.
- [ ] Request có mục đích, owner, consumer và phạm vi sử dụng.
- [ ] Publisher, source, version, digest, signature/provenance được kiểm tra.
- [ ] Dependency bắc cầu, install hook và dynamic download được đánh giá.
- [ ] Permission hiệu lực, secret, identity, network và resource được lập bản đồ.
- [ ] Risk review và approval phù hợp với blast radius.
- [ ] Pilot/sandbox có positive và negative tests.
- [ ] Inventory/allowlist được cập nhật sau khi activation.
- [ ] Mọi permission change có diff before/after, owner, approver và rollback.
- [ ] Token/session/secret cũ được revoke khi quyền thay đổi.
- [ ] Retirement có inventory consumer, migration và ngày ngừng.
- [ ] Credential, OIDC trust, role, webhook, runner và integration được thu hồi.
- [ ] Cache/artifact/report được xử lý theo integrity và retention policy.
- [ ] Residual access check được thực hiện ở CI, IAM, registry, secret manager và network.
- [ ] Audit evidence được lưu ngoài quyền của component/runner.
- [ ] Drift, vulnerability, deprecation và owner review được giám sát định kỳ.

## 33. Câu hỏi tự đánh giá

1. Thành phần mới đến từ publisher/registry nào và digest nào đã được phê duyệt?
2. Nó có thể đọc source, secret, token, filesystem hoặc network nào trong lúc chạy?
3. Quyền hiệu lực có được kiểm tra ở cả CI control plane và hệ thống đích không?
4. Ai là owner, reviewer và approver cho thành phần có quyền cao?
5. Thành phần có dependency hoặc tải code động nào chưa được inventory không?
6. Khi đổi permission, hệ thống có kiểm tra token/session cũ và quyền kế thừa không?
7. Có negative test chứng minh consumer ngoài scope bị từ chối không?
8. Khi gỡ bỏ, làm sao tìm được consumer gián tiếp và scheduled job còn dùng thành phần?
9. Credential, OIDC trust, runner registration và webhook nào phải thu hồi?
10. Làm sao chứng minh không còn residual access và artifact/cache cũ vẫn được xử lý đúng?

Quy trình tiếp nhận, đổi quyền và gỡ bỏ thành phần giúp kiểm soát toàn bộ vòng đời của các mắt xích trong CI/CD. Khi nguồn gốc được xác minh, quyền được cấp theo scope, thay đổi có approval và test, còn retirement bao gồm thu hồi credential cùng kiểm tra residual access, tổ chức có thể thay đổi pipeline mà vẫn giữ được ranh giới tin cậy, khả năng truy vết và tính toàn vẹn của artifact phát hành.
