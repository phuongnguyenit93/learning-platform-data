# Theo dõi thay đổi quyền, bí mật, máy chạy và cấu hình pipeline

Trong module `DEVSECOPS_PIPELINE_SECURITY`, nhật ký CI/CD cần cho biết ai đã thay đổi quyền, ai đã truy cập secret, runner nào đã thực thi job và pipeline definition nào đã được dùng để tạo artifact. Nếu chỉ lưu log lệnh build, tổ chức có thể biết một job thất bại nhưng không xác định được ai đã cấp quyền deploy, secret nào đã được đọc, runner image có bị thay đổi hay workflow nào đã bỏ qua security gate.

Nhật ký và bằng chứng bảo mật phải nối được các sự kiện quản trị với hoạt động thực thi. Một thay đổi quyền ở repository có thể mở đường cho workflow sửa đổi; workflow mới có thể yêu cầu token rộng hơn; runner có thể được đăng ký với label đặc quyền; job có thể đọc secret và phát hành artifact. Khi các hệ thống ghi log riêng rẽ, cần một cách liên kết chúng theo actor, resource, run ID, thời gian, source revision và artifact digest.

Mục tiêu của bài học là thiết kế telemetry để theo dõi bốn nhóm thay đổi trọng yếu: **quyền và danh tính, secret, runner/máy chạy, cấu hình pipeline**. Bằng chứng cần có nguồn phát, thời điểm tin cậy, kết quả, trạng thái trước/sau và liên kết tới job hoặc release liên quan. Log không được chứa secret value, và kho bằng chứng phải được bảo vệ khỏi chính những tài khoản có quyền quản trị pipeline.

## 1. Phân biệt log vận hành, audit trail và bằng chứng

Ba loại dữ liệu có liên quan nhưng mục đích khác nhau:

- **Log vận hành:** mô tả hoạt động của job, runner, scanner, deploy tool và dịch vụ phụ trợ. Ví dụ: checkout bắt đầu, test thất bại, image được push.
- **Audit trail:** ghi lại hành động của actor hoặc service identity đối với resource. Ví dụ: ai thay `GITHUB_TOKEN` permission, ai thêm protected environment reviewer, ai đọc secret hoặc đăng ký runner.
- **Evidence:** dữ liệu được bảo vệ và có thể xác minh để chứng minh một sự kiện hoặc trạng thái. Ví dụ: audit event đã ký, snapshot cấu hình, deployment record gắn với artifact digest, kết quả xác minh provenance.

Một dòng log `deployment succeeded` không chứng minh deployment được phê duyệt hoặc dùng artifact đã kiểm tra. Một audit event `secret accessed` không chứng minh giá trị secret không bị ghi vào console. Một snapshot workflow không chứng minh workflow đó thực sự được chạy. Cần kết hợp các nguồn và liên kết bằng định danh chung.

| Câu hỏi kiểm toán | Nguồn dữ liệu phù hợp |
|---|---|
| Ai thay đổi quyền repository hoặc project? | Audit log của source control/CI platform và identity provider |
| Workflow revision nào được thực thi? | Run metadata, source commit, workflow path/revision và reusable workflow reference |
| Secret nào được truy cập, bởi job nào? | Secret manager audit, workload identity logs và CI run metadata |
| Runner nào thực hiện job? | Runner control plane, host/VM inventory, image digest và job assignment log |
| Job có quyền gì tại thời điểm chạy? | Token/permission configuration, OIDC claims, IAM decision và policy snapshot |
| Artifact nào được phát hành và deploy? | Registry audit, artifact digest, provenance, approval và deployment record |
| Security gate đã chạy với policy nào? | Scanner execution record, report digest, policy version và gate decision |

## 2. Xác định phạm vi sự kiện cần theo dõi

Không nên chỉ thu thập những gì CI platform hiển thị trong giao diện. Hãy xác định các resource và hành động có thể thay đổi trust boundary.

### Quyền và danh tính

- Thêm, xóa hoặc thay đổi thành viên, team, group, role và service account.
- Thay đổi repository/project visibility hoặc ownership.
- Thay đổi quyền token mặc định, job token allowlist và permission của workflow.
- Cấp, sửa hoặc thu hồi quyền cloud IAM, Kubernetes RBAC, registry role và secret manager policy.
- Thay đổi OIDC trust policy, issuer, audience, subject condition hoặc federated credential.
- Thêm bot, deploy key, app installation hoặc integration mới.
- Thay đổi branch protection, tag protection, CODEOWNERS và required review.

### Secret và credential

- Tạo, cập nhật, rotate, disable, revoke hoặc xóa secret.
- Thay đổi secret scope, environment binding, access policy hoặc secret reference.
- Secret manager cấp token/session/certificate cho workload.
- Job hoặc principal đọc secret, lấy secret version hoặc gọi signing operation.
- Secret access bị từ chối, tăng đột biến hoặc xảy ra từ runner/identity lạ.
- Credential hết hạn, rotation thất bại hoặc key bị đánh dấu compromise.

### Runner và máy thực thi

- Runner được tạo, đăng ký, deregister, pause, resume hoặc chuyển owner.
- Thay đổi label, group, executor, service account, network, volume hoặc privilege.
- Runner image/base image được cập nhật; image digest hoặc bootstrap script thay đổi.
- Job được gán cho runner; runner nhận source, artifact hoặc secret.
- Runner bị tái sử dụng, cleanup thất bại, process bất thường hoặc kết nối mạng ngoài policy.
- Runner được nâng cấp agent, plugin, toolchain hoặc quyền truy cập host.

### Cấu hình pipeline

- Workflow/Jenkinsfile/.gitlab-ci.yml/build definition được thêm, sửa, xóa hoặc đổi revision.
- Trigger, event filter, branch/tag rule, schedule và reusable workflow reference thay đổi.
- Job permission, environment, secret mapping, runner selector và cache/artifact path thay đổi.
- Security gate bị tắt, chuyển thành optional, `continue-on-error` được thêm hoặc threshold bị nới.
- Deployment target, command, manifest, Terraform plan hoặc release approval rule thay đổi.
- Action/plugin/dependency của pipeline được đổi version hoặc bỏ pin.

## 3. Xây dựng mô hình sự kiện thống nhất

Các hệ thống thường dùng schema khác nhau. Chuẩn hóa event giúp truy vấn và tương quan, nhưng phải giữ lại raw event để điều tra khi mapping bị sai.

Một audit event nên có những trường sau:

| Trường | Ý nghĩa |
|---|---|
| `event_id` | Định danh duy nhất của sự kiện |
| `event_time` | Thời điểm xảy ra theo UTC, kèm nguồn đồng hồ |
| `ingest_time` | Thời điểm hệ thống log nhận sự kiện |
| `source_system` | CI platform, SCM, IAM, secret manager, runner controller hoặc cloud audit |
| `actor` | User, bot, service principal hoặc workload identity thực hiện hành động |
| `actor_type` | Human, service, runner, automation hoặc system |
| `auth_context` | Issuer, subject, session ID, authentication method và MFA context nếu có |
| `action` | Hành động cụ thể: grant, revoke, read, update, register, deploy... |
| `target` | Resource ID/URI bị tác động |
| `change` | Trạng thái trước/sau hoặc diff đã lọc dữ liệu nhạy cảm |
| `result` | Success, denied, failed hoặc partially applied |
| `reason` | Lý do, ticket/change ID hoặc policy decision |
| `repository/project` | ID ổn định của project liên quan |
| `workflow/run/job` | Workflow identity, run ID và job ID |
| `source_revision` | Commit SHA hoặc build definition revision |
| `runner_identity` | Runner/VM/pod ID và image digest |
| `artifact_digest` | Digest artifact nếu sự kiện liên quan build/release/deploy |
| `policy_version` | Phiên bản policy áp dụng tại thời điểm quyết định |
| `correlation_id` | Khóa liên kết sự kiện giữa các hệ thống |
| `integrity_metadata` | Chữ ký, sequence number hoặc hash chain reference nếu hỗ trợ |

Không phải nguồn nào cũng có đủ trường. Không tự điền giá trị suy đoán; giữ `null` hoặc trạng thái `unknown`, đồng thời ghi nguồn nào thiếu dữ liệu. Phân biệt thời điểm sự kiện với thời điểm ingest để phát hiện log đến trễ hoặc đồng hồ lệch.

### Ví dụ event đã chuẩn hóa

```json
{
  "event_id": "evt-01JXYZ123",
  "event_time": "2026-12-14T09:32:11Z",
  "ingest_time": "2026-12-14T09:32:13Z",
  "source_system": "ci-control-plane",
  "actor": "user:release-admin-42",
  "actor_type": "human",
  "action": "workflow_permission_changed",
  "target": "repo:payments-api/.github/workflows/release.yml",
  "change": {
    "before": {"contents": "read"},
    "after": {"contents": "write", "id-token": "write"}
  },
  "result": "success",
  "reason": "change-REQ-1842",
  "repository_id": "repo-184",
  "workflow_revision": "<WORKFLOW_COMMIT_SHA>",
  "correlation_id": "release-change-1842"
}
```

Ví dụ không chứa credential. Trong thực tế, actor ID và target phải lấy từ nguồn audit; diff cần được lọc trước khi gửi vào kho log để tránh lộ secret value hoặc dữ liệu cá nhân không cần thiết.

## 4. Theo dõi thay đổi quyền và danh tính

Quyền có thể thay đổi ở nhiều lớp: source control, CI platform, cloud IAM, Kubernetes, registry và secret manager. Thu thập audit log từ từng control plane, sau đó nối chúng với cùng actor, resource và change request.

### Những thay đổi cần cảnh báo

- Thành viên được nâng từ read/write lên admin/owner.
- Bot hoặc service account được thêm vào nhóm có quyền deploy.
- Token permission mặc định của workflow được mở rộng.
- Job token hoặc project access token được cấp quyền truy cập project khác.
- Branch protection hoặc required review bị tắt.
- Protected environment reviewer bị xóa hoặc approval count bị giảm.
- OIDC trust condition được mở rộng sang mọi branch/workflow.
- Cloud role được thêm quyền wildcard hoặc quyền IAM administration.
- Kubernetes service account được bind vào `cluster-admin` hoặc role nhạy cảm.
- Registry credential chuyển từ pull-only sang push/delete.

### Ghi lại trạng thái trước và sau

Một event chỉ ghi `permission updated` thường không đủ để đánh giá tác động. Cần lưu tên permission/role, scope, resource, principal, trạng thái trước/sau và người phê duyệt. Với policy dạng JSON/YAML lớn, lưu snapshot hoặc diff có digest trong kho evidence; log event chỉ giữ reference và summary đã lọc.

Không ghi toàn bộ access token hoặc credential trong diff. Nếu policy có embedded secret hoặc certificate private material, loại bỏ trước khi lưu. Giữ lại digest/ID của secret version nếu cần liên kết.

### So sánh với permission baseline

Lưu snapshot quyền được phê duyệt cho repository, runner pool và environment. Định kỳ đối chiếu trạng thái hiện tại với baseline. Cảnh báo khi có drift, kể cả thay đổi được thực hiện ngoài pipeline hoặc qua giao diện quản trị. Baseline quyền phải có owner và review; không tự động cập nhật baseline sau khi phát hiện drift.

## 5. Theo dõi vòng đời và truy cập secret

Secret audit cần trả lời secret nào được sử dụng, bởi principal nào, qua cơ chế nào, vào thời điểm nào và cho workload nào. Không cần và không được ghi giá trị secret vào log.

Các sự kiện quan trọng:

- `secret.created`, `secret.version_added`, `secret.rotated`, `secret.disabled`, `secret.revoked`, `secret.deleted`.
- `secret.read`, `secret.access_denied`, `secret.lease_issued`, `secret.lease_expired`.
- `certificate.issued`, `certificate.renewed`, `certificate.revoked`.
- `signing.requested`, `signing.completed`, `signing.denied`.
- `oidc.token_issued`, `federation.exchange_succeeded`, `federation.exchange_denied`.
- Thay đổi ACL, environment binding, secret scope và rotation schedule.

Một event truy cập secret nên ghi secret identifier, version/reference, actor/workload identity, run/job ID, authentication context, action, thời điểm, kết quả và resource đích. Không ghi token, password, private key, secret payload hoặc header có bearer token.

### Secret access phải liên kết với job

Nếu secret manager hỗ trợ workload identity, dùng claim để nối request với repository, workflow, job, environment và audience. Nếu chỉ có service account chung cho nhiều runner, khả năng quy trách nhiệm sẽ yếu; nên tách identity hoặc cấp credential ngắn hạn theo job. Log secret manager và log CI cần có correlation ID hoặc session reference chung.

### Không coi masking là bảo vệ đầy đủ

Masking chỉ cố gắng ẩn một số chuỗi trong log. Secret có thể bị encode, cắt nhỏ, biến đổi, ghi vào artifact, cache, process argument hoặc file tạm. Cần kiểm soát nguồn cấp secret, quyền đọc, đường truyền, log policy và cleanup. Nếu phát hiện giá trị secret trong log, coi là sự cố lộ credential: revoke/rotate và đánh giá ai có thể đọc log.

## 6. Theo dõi thay đổi cấu hình pipeline

Workflow definition là code có thể cấp quyền và định nghĩa cách phát hành. Mọi thay đổi cấu hình cần được ghi nhận như thay đổi bảo mật.

Theo dõi các file và thiết lập:

- GitHub Actions: `.github/workflows/**`, action references, reusable workflow, environment, repository permissions và branch protection.
- GitLab CI: `.gitlab-ci.yml`, included templates, variables, runner tags, protected branches/environments và job token allowlist.
- Jenkins: Jenkinsfile, shared library, folder/job configuration, plugin, credential binding và agent labels.
- Tekton/Argo/Spinnaker: Pipeline/Task/Workflow/Trigger/Template, service account, RBAC và deployment policy.
- Build/container: Dockerfile, build scripts, build args, base image, package manager config và buildkit settings.
- Release/deploy: Helm chart, Kubernetes manifest, Terraform module/plan, approval rule và target environment.

Các thay đổi đặc biệt nhạy cảm:

- Thêm trigger mới hoặc mở rộng branch/tag filter.
- Thêm quyền `write`, `id-token`, cloud role hoặc secret mapping.
- Bỏ required check, scan step, approval hoặc policy evaluation.
- Thêm `continue-on-error`, `allow_failure` hoặc điều kiện skip gate.
- Đổi runner label sang pool có quyền cao.
- Đổi action/plugin từ SHA cố định sang tag/branch mutable.
- Thêm script tải và thực thi code từ Internet.
- Đổi artifact source, cache path hoặc cách truyền dotenv/output.
- Đổi deployment target, cluster, account hoặc namespace.

### Liên kết thay đổi với review

Ghi commit SHA, pull request/merge request ID, reviewer/approver, CODEOWNERS decision và policy check. Nếu thay đổi workflow đặc quyền, yêu cầu review của owner pipeline/security. Log merge thành công nhưng thiếu review evidence là một khoảng trống kiểm soát.

## 7. Theo dõi runner và máy thực thi

Runner là nơi mã nguồn và dependency được thực thi, do đó trạng thái máy cần được kiểm toán cùng job metadata.

Thu thập các sự kiện:

- Provision/create, register, assign, pause, resume, deregister và destroy.
- Runner group, labels, executor, service account, owner và project scope.
- OS image, AMI/container image digest, agent version, plugin và toolchain inventory.
- Network/security group, subnet, egress gateway, DNS policy và mount/volume.
- Job assignment, source revision, workflow/job ID, start/end time và exit status.
- Secret/identity được cấp cho runner và thời điểm thu hồi.
- Cleanup result, workspace removal, volume deletion và ephemeral teardown.
- Host security event: privilege escalation, process bất thường, persistence, file integrity hoặc outbound connection ngoài policy.

### Runner image và cấu hình phải có định danh

Không chỉ ghi `ubuntu-latest`, `windows-runner` hoặc label tùy chỉnh. Ghi image digest/version, runner agent version, toolchain manifest và cấu hình hardening. Nếu image thay đổi, xác định job nào chạy trên image cũ/mới. Với runner tự quản lý, inventory cần phản ánh patch level, endpoint protection, local admin, Docker daemon và network placement.

### Ephemeral runner và teardown

Với runner ephemeral, ghi thời điểm tạo, job gán vào, identity, image digest và kết quả hủy. Nếu teardown thất bại, tạo cảnh báo và không tái sử dụng máy cho job khác cho tới khi được xử lý. Runner tái sử dụng cần ghi cleanup state, workspace path và cache scope; một dòng `job completed` không chứng minh máy đã sạch.

## 8. Liên kết các sự kiện qua một lần chạy

Một sự cố có thể bắt đầu bằng thay đổi workflow, tiếp theo là runner nhận job, secret manager cấp token, registry nhận push và deployment API thay đổi môi trường. Nếu log không có khóa liên kết, điều tra sẽ phải ghép thủ công bằng thời gian.

Nên dùng một chuỗi định danh xuyên suốt:

```text
change_request_id
  -> repository_id + commit_sha
  -> workflow_id + run_id + job_id
  -> runner_id + runner_image_digest
  -> workload_identity_session_id
  -> secret_version_reference
  -> artifact_digest + provenance_id
  -> approval_id
  -> deployment_id + environment/resource
```

Correlation ID cần được tạo ở control plane hoặc release orchestrator và truyền qua các hệ thống dưới dạng metadata không nhạy cảm. Không dùng secret/token làm correlation ID. Khi một hệ thống không hỗ trợ custom correlation ID, giữ các định danh gốc như run ID, request ID, session ID và ánh xạ trong hệ thống log.

### Đồng bộ thời gian

Đồng bộ đồng hồ runner, CI control plane, cloud audit, secret manager và SIEM bằng nguồn thời gian đáng tin cậy. Lưu timestamp UTC và ingest time; ghi nhận độ lệch nếu có. Khi runner có thể bị kiểm soát, timestamp do runner tự ghi không đủ để xác định thứ tự sự kiện; đối chiếu với control plane, network gateway và dịch vụ đích.

## 9. Bảo vệ tính toàn vẹn của log và evidence

Nếu cùng một administrator có thể thay workflow, runner và xóa log, bằng chứng có thể bị sửa sau sự cố. Cần tách quyền quản trị pipeline khỏi quyền quản trị kho audit.

Các lớp bảo vệ:

- Gửi log ra ngoài runner và repository ngay khi phát sinh; không chỉ lưu trong workspace.
- Dùng kho tập trung với quyền append-only hoặc immutable/WORM khi phù hợp.
- Giới hạn quyền xóa, sửa, retention và thay đổi policy log cho nhóm độc lập.
- Dùng hash chain, signature hoặc integrity metadata để phát hiện sửa đổi nếu hệ thống hỗ trợ.
- Lưu raw event cùng normalized event; ghi rõ phiên bản parser/mapping.
- Bảo vệ audit export, snapshot policy và deployment record bằng digest/signature.
- Kiểm tra pipeline log delivery và cảnh báo khi ingestion bị gián đoạn.
- Sao lưu và thử khôi phục log theo yêu cầu điều tra.

Hash chain không tự ngăn administrator xóa toàn bộ chuỗi hoặc thay cả kho nếu key và storage cùng quyền. Cần external anchoring, separation of duties và audit độc lập. Immutable storage cũng cần access control và retention policy đúng; giữ log vô hạn không phải mặc định an toàn.

### Bằng chứng phải có nguồn gốc

Một JSON report do job tạo có thể hữu ích, nhưng không tự đáng tin. Ghi ai/what tạo report, source run, schema version, digest, signer identity nếu có và nơi lưu. Với deployment approval hoặc provenance, dùng hệ thống authority và chữ ký/attestation đã xác minh thay vì chỉ tin file trong artifact.

## 10. Tránh ghi secret và dữ liệu nhạy cảm vào log

Audit cần đủ chi tiết để truy vết mà không sao chép bí mật. Đây là cân bằng giữa khả năng điều tra và bảo vệ dữ liệu.

Không ghi:

- Giá trị secret, password, access token, refresh token, private key hoặc cookie.
- Authorization header, session cookie hoặc request body chứa credential.
- Toàn bộ environment dump, `set`, `printenv` hoặc `env` trong job có secret.
- Command line chứa password/token; URL có userinfo hoặc query token.
- Nội dung Terraform state, database dump hoặc file cấu hình có secret.
- Dữ liệu khách hàng hoặc dữ liệu cá nhân không cần cho audit.

Có thể ghi:

- Secret identifier/name, version ID hoặc reference không tiết lộ value.
- Actor/workload identity, job/run ID, action, timestamp và result.
- Token issuer/audience/subject hoặc key ID, nếu không chứa bearer credential.
- Digest của policy/config/artifact và reference tới evidence được bảo vệ.
- Loại secret hoặc loại credential bị truy cập, không ghi nội dung.

### Redaction ở nhiều lớp

Áp dụng redaction ở CI logger, runner agent, proxy, secret manager, application log và SIEM ingest. Không chỉ dựa vào một regex trong bước cuối. Giới hạn quyền đọc log, vì hostname, repository name, workflow path và release metadata cũng có thể là thông tin nội bộ.

Nếu secret đã lọt vào log, không chỉ xóa dòng log. Thu hồi credential, xác định ai đã truy cập bản log, purge/rotate bản sao theo chính sách và ghi incident record.

## 11. Thu thập snapshot và diff cấu hình

Audit event cho biết có thay đổi; snapshot giúp xác định trạng thái thực tế. Cần lưu snapshot theo chu kỳ và tại các mốc quan trọng.

Các snapshot nên có:

- Repository permission, team membership, branch protection và CODEOWNERS.
- Workflow definition revision, action pinning, trigger, permissions và environment rules.
- Secret metadata/access policy, không gồm secret value.
- Runner inventory, image digest, labels, executor, network placement và service account.
- Cloud IAM/OIDC trust policy, Kubernetes RBAC và registry access policy.
- Security gate policy, scanner configuration, threshold và exception metadata.
- Deployment environment, approval rule, target mapping và release configuration.

Tạo digest cho snapshot và lưu trong kho audit. Khi có thay đổi, tạo diff đã lọc và liên kết với change request. Với cấu hình lớn, lưu snapshot đầy đủ ở kho evidence và log summary/reference. Không ghi toàn bộ secret manager config nếu nó chứa value hoặc credential.

### Phân biệt drift có phê duyệt và drift ngoài quy trình

Một thay đổi có ticket không tự động hợp lệ. Đối chiếu diff với change request, reviewer, policy và trạng thái triển khai. Nếu trạng thái hiện tại khác baseline nhưng không có audit event hoặc approval tương ứng, coi là unmanaged drift cần điều tra.

## 12. Theo dõi thay đổi security gate và policy

Một thay đổi nhỏ trong cấu hình CI có thể vô hiệu hóa kiểm soát lớn. Vì vậy, cần giám sát riêng những thay đổi làm giảm mức bảo vệ.

Ví dụ:

- SAST/SCA/image scan bị xóa, đổi thành manual hoặc optional.
- `continue-on-error`, `allow_failure` hoặc `|| true` được thêm vào gate.
- Severity threshold tăng hoặc category bị exclude.
- Suppression/baseline được cập nhật hàng loạt.
- Required status check bị xóa khỏi branch protection.
- Environment approval bị giảm số reviewer hoặc thay đổi actor allowlist.
- Action/scanner version bị hạ hoặc đổi sang nguồn không pin.
- Artifact verification/provenance step bị bỏ.
- Deployment job được phép chạy dù scan report thiếu hoặc không xác minh được.

Mỗi thay đổi cần ghi before/after, owner, review, policy version và lý do. Nếu thay đổi làm giảm kiểm soát, yêu cầu security owner review và có thể áp dụng thời gian chờ hoặc approval bổ sung.

## 13. Quy tắc phát hiện và cảnh báo

Log có giá trị khi chuyển thành detection có thể hành động. Tạo rule theo hành vi và ranh giới, không chỉ tìm chuỗi từ khóa.

| Detection | Điều kiện ví dụ | Phản ứng |
|---|---|---|
| Permission escalation | Principal được cấp admin/write/deploy ngoài change window | Cảnh báo, xác minh actor và rollback quyền nếu trái phép |
| Branch protection weakened | Required review/check bị xóa hoặc nới | Chặn release và yêu cầu owner review |
| Secret access anomaly | Secret production được đọc từ repo/job/runner không nằm allowlist | Cô lập job, revoke session và điều tra |
| Secret enumeration | Một identity đọc nhiều secret version/namespace bất thường | Chặn identity hoặc rate limit theo incident policy |
| Runner drift | Image digest, labels, service account hoặc network thay đổi ngoài quy trình | Pause runner và xác minh host |
| Runner persistence | Runner không teardown hoặc process còn chạy sau job | Cô lập/hủy runner |
| Workflow privilege increase | Workflow thêm `write`, OIDC hoặc secret mapping | Yêu cầu review bảo mật và kiểm tra run kế tiếp |
| Gate bypass | Scanner bị skip hoặc policy threshold bị nới | Block release, giữ lại diff và approval |
| Unpinned dependency | Action/plugin/build tool chuyển sang mutable ref | Cảnh báo hoặc fail policy |
| Unusual deployment | Deploy ngoài change window hoặc từ workflow/ref lạ | Pause rollout, xác minh approval và artifact |
| Audit pipeline gap | Log source ngừng gửi hoặc sequence bị đứt | Cảnh báo telemetry failure, không coi là không có sự kiện |

### Ưu tiên theo ngữ cảnh

Một admin thay đổi permission trong change window với approval đầy đủ khác với một bot lạ nâng quyền ngoài giờ. Detection nên kết hợp actor, target, resource criticality, change ticket, source IP/device, MFA context, workflow run và kết quả. Không tự động đóng alert chỉ vì có ticket; kiểm tra ticket scope có khớp diff hay không.

## 14. Ví dụ truy vấn phát hiện hành vi đáng ngờ

Pseudocode dưới đây minh họa logic detection, không phụ thuộc một SIEM cụ thể:

```text
FROM audit_events
WHERE action IN (
  'repository_permission_changed',
  'workflow_permission_changed',
  'environment_protection_changed',
  'oidc_trust_policy_changed'
)
AND result = 'success'
AND NOT approved_change_matches(
  actor,
  target,
  change_digest,
  change_request_id,
  event_time
)
GROUP BY actor, target
WINDOW 15 minutes
EMIT alert('unapproved_pipeline_privilege_change')
```

Một rule secret access có thể phát hiện job PR truy cập secret production, hoặc một runner mới đọc nhiều secret trong thời gian ngắn. Cần xác định quan hệ giữa event secret manager và run/job identity; nếu không có correlation, tạo cảnh báo mức telemetry gap thay vì suy luận chắc chắn.

### Cảnh báo thiếu log

Không có event không đồng nghĩa không có hành động. Theo dõi heartbeat/sequence từ log source, ingest delay, dropped event count và thay đổi audit configuration. Nếu audit source bị tắt hoặc pipeline ngừng gửi log, đó là một sự kiện bảo mật cần xử lý.

## 15. Nguồn log theo nền tảng

Mỗi nền tảng có cách đặt tên và khả năng audit khác nhau. Cần xác minh phiên bản, gói dịch vụ, retention và API hiện hành trong môi trường triển khai.

| Nền tảng | Nguồn cần thu thập | Lưu ý |
|---|---|---|
| GitHub | Organization/repository audit log, workflow run/job metadata, environment/repository settings, artifact/package audit | Audit availability và retention phụ thuộc plan; kết hợp webhook/API và cloud logs |
| GitLab | Audit events, project/group settings, runner events, pipeline/job metadata, protected environment và CI variable changes | Phân biệt instance/group/project scope; feature availability phụ thuộc tier/version |
| Jenkins | Controller/system logs, job configuration history, security realm/authorization changes, credential access plugin events, agent lifecycle | Cần plugin/config bổ sung; bảo vệ controller log và shared library history |
| Kubernetes runners | Kubernetes audit log, API server events, pod lifecycle, RBAC changes, admission decisions | NetworkPolicy và CNI telemetry có thể ở nguồn riêng |
| Cloud CI/runner | Cloud audit trail, instance lifecycle, IAM/ST​​S/OIDC events, security group/route changes | Kết hợp với CI job ID và workload identity claims |
| Secret manager/KMS | Secret version/access logs, lease events, key usage/signing events, policy changes | Không log secret payload; liên kết workload identity/session |
| Registry/artifact store | Push/pull/delete/tag mutation, digest, principal, repository policy | Cần xác định artifact digest và run/source provenance |

Không dựa vào job console log để thay thế audit log quản trị. Console có thể bị workflow xóa bớt, bị giới hạn retention hoặc không ghi được thay đổi được thực hiện ngoài CI.

## 16. GitHub Actions: giám sát quyền và workflow

Với GitHub Actions, nên thu thập organization/repository audit log, webhook event, workflow run metadata, environment protection settings và thay đổi repository permission. Cần liên kết event quản trị với run ID và commit SHA.

Các điểm giám sát:

- Thay đổi default workflow permissions và permission của `GITHUB_TOKEN`.
- Thay đổi Actions policy, allowed actions và reusable workflow policy.
- Thêm/xóa self-hosted runner, runner group, labels và repository access.
- Thay đổi environment reviewer, deployment branch/tag restriction và protection rule.
- Thay đổi repository/organization secrets và variables, metadata scope và access policy.
- Thay đổi branch protection, required status checks, ruleset và CODEOWNERS.
- Workflow run từ event/ref/actor bất thường; workflow revision và reusable workflow SHA.
- Artifact upload/download, release/package publish và deployment event.

Ví dụ quy trình audit:

1. Nhận audit event qua API/webhook hoặc export được quản lý.
2. Chuẩn hóa actor, action, repository ID, target và event time.
3. Lấy snapshot workflow/permission liên quan ở commit SHA hoặc settings version phù hợp.
4. Nối với workflow run, runner và artifact digest.
5. Đối chiếu change request/approval và phát cảnh báo nếu không khớp.

Không giả định mọi sự kiện có sẵn ở mọi GitHub plan hoặc có cùng retention. Kiểm tra cấu hình tổ chức, quyền đọc audit và API rate limit; tạo cảnh báo khi nguồn không còn gửi event.

## 17. GitLab CI: giám sát biến, runner và downstream pipeline

GitLab có nhiều scope cấu hình: instance, group, project, environment và runner. Cần biết chính xác biến hoặc quyền được định nghĩa ở đâu và có thể override ra sao.

Theo dõi:

- Thay đổi project/group membership, access level và deploy token.
- CI/CD variable create/update/delete, protected/masked/hidden flags và environment scope.
- Runner registration, tags, protected status, locked project, executor và version.
- Protected branch/tag/environment, approval rule và deployment permission.
- Thay đổi `.gitlab-ci.yml`, include template, trigger/downstream variables và job token allowlist.
- Pipeline source, project ID, ref, commit SHA, parent/child pipeline ID.
- Artifact/package registry upload, download, expire và delete.
- Job trace access và audit export.

Khi có dotenv report hoặc downstream variable, ghi nguồn job và pipeline ID tạo ra. Không coi giá trị biến là control-plane truth nếu nó được tạo từ script. Audit cần xác định precedence và scope để phát hiện biến nhạy cảm bị override.

## 18. Jenkins và runner tự quản lý

Jenkins thường cần cấu hình audit chủ động vì nhiều hành động được thực hiện qua controller, plugin và shared library.

Thu thập:

- Authentication/login, group membership và role mapping.
- Job/folder configuration changes, Jenkinsfile/shared library revision.
- Credential create/update/delete/use event từ credential store/plugin có hỗ trợ.
- Plugin install/upgrade/downgrade, controller config và script approval.
- Agent/node registration, label, executor, cloud template và provisioning event.
- Job build/run ID, agent ID, workspace, source revision và artifact.
- Input/approval submitter, timestamp, parameter và deployment result.

Với runner tự quản lý, bổ sung host audit: OS login, privilege escalation, package install, service change, firewall/network route, container runtime, mount và file integrity. Log phải được gửi ra ngoài host để runner không thể xóa bằng cách xóa local log. Hạn chế quyền quản trị controller và runner host; tách chúng khỏi quyền quản trị log backend.

## 19. Giám sát OIDC, IAM và quyền ở hệ thống đích

CI audit chỉ cho biết job yêu cầu identity; cloud/IAM audit mới cho biết token được đổi thành role/session nào và API nào đã được gọi.

Liên kết các sự kiện:

- OIDC token issued: issuer, subject, audience, repository/workflow/ref claims và thời hạn.
- Federation exchange: principal được tạo, role/session name, audience và trust policy version.
- IAM decision: action, resource, allow/deny, policy ID và session identity.
- Resource change: deployment, IAM modification, secret read, network update hoặc data operation.
- Session expiry/revocation và credential rotation.

Không ghi bearer token hoặc JWT nguyên vẹn. Có thể ghi hash/token ID nếu provider hỗ trợ và chính sách cho phép, nhưng không dùng hash làm thay thế subject/audience. Đảm bảo log cloud có request ID hoặc session ID để nối với run/job ID của CI.

### Quyền hiệu lực quan trọng hơn quyền khai báo

Một workflow có thể khai báo `contents: read`, nhưng runner host có instance role hoặc credential file cho phép truy cập cloud. Ngược lại, OIDC permission có thể được cấp nhưng trust policy từ chối. Audit cần ghi cả cấu hình workflow, identity được cấp và hành động thực tế tại hệ thống đích.

## 20. Retention, quyền truy cập và quyền riêng tư

Log CI/CD có thể tiết lộ cấu trúc hệ thống, tên repository, dependency nội bộ, hostname, release schedule và thông tin actor. Retention cần dựa trên mục đích điều tra, quy định và rủi ro dữ liệu.

Thiết kế retention:

- Phân loại audit log quản trị, runner telemetry, job console, evidence phát hành và security finding.
- Xác định retention theo yêu cầu pháp lý, incident response và vòng đời artifact.
- Giữ evidence quan trọng lâu hơn cache/job log nếu cần truy vết release.
- Hạn chế quyền đọc theo vai trò; developer không mặc nhiên đọc audit secret access toàn tổ chức.
- Ghi audit cả hành động truy cập, export, xóa và thay đổi retention.
- Mã hóa khi truyền/lưu và quản lý key riêng.
- Redact dữ liệu nhạy cảm trước ingest; có quy trình xử lý log đã lộ secret.
- Kiểm tra legal hold và khả năng bảo toàn bằng chứng khi có incident.

Không đặt retention vô hạn cho mọi console log. Dữ liệu quá nhiều làm tăng chi phí và nguy cơ lộ thông tin. Ngược lại, xóa quá sớm audit log quản trị có thể khiến không thể xác định nguồn của một thay đổi production.

## 21. Kiểm tra chất lượng telemetry

Một hệ thống log chỉ đáng tin khi biết nguồn nào đang hoạt động, sự kiện nào bị thiếu và dữ liệu có đủ để tương quan.

Các kiểm tra:

- Mỗi nguồn có owner, ingestion method, schema version và retention.
- Heartbeat hoặc event sequence cho phép phát hiện nguồn bị ngắt.
- Đo ingestion delay, dropped event, parse failure và duplicate.
- Đồng bộ timestamp và ghi ingest time riêng.
- Test event cho các hành động quyền/secret/runner/workflow quan trọng.
- Đối chiếu audit event với trạng thái resource thực tế.
- Kiểm tra log có chứa secret bằng canary token giả lập.
- Xác minh log storage không thể bị runner hoặc repository admin xóa.
- Thử khôi phục evidence và kiểm tra chữ ký/hash sau restore.

### Canary secret

Có thể dùng credential giả lập có thể nhận diện, không có quyền truy cập dữ liệu, để kiểm tra liệu logger hoặc scanner có phát hiện việc in/ghi secret hay không. Không dùng secret production làm canary. Khi canary xuất hiện trong log/cache/artifact, tạo alert và sửa đường dữ liệu trước khi triển khai rộng.

## 22. Kiểm thử audit và phát hiện

Kiểm thử cần tạo hành động có kiểm soát trong sandbox để xác nhận event được phát, lưu, tương quan và cảnh báo đúng.

| Kịch bản | Evidence mong đợi |
|---|---|
| Nâng quyền repository member | Actor, role before/after, target repo, request ID và result |
| Tắt required check hoặc environment reviewer | Config diff, approver, policy version và alert |
| Đọc secret từ job được phép | Secret reference/version, workload identity, run/job ID; không có value |
| Job không được phép đọc secret | Denied event và alert nếu resource nhạy cảm |
| Rotate/revoke token | Version transition, actor, reason và thời điểm |
| Runner mới đăng ký | Runner ID, owner, labels, image digest và network scope |
| Runner teardown thất bại | Runner state, job ID, volume/workspace và alert |
| Workflow thay đổi permission | Commit SHA, review evidence, before/after permission |
| Gate bị nới hoặc scanner bị skip | Workflow diff, policy change và release block/alert |
| Artifact được push/deploy | Digest, principal, run ID, provenance, approval và target |
| Audit source ngừng gửi | Heartbeat/sequence gap và telemetry alert |
| Log chứa canary secret | Detection event, location và incident reference; không lưu value thật |

### Kiểm thử khả năng điều tra

Chọn một deployment thử nghiệm và yêu cầu nhóm vận hành truy ngược từ resource production-like về artifact digest, approval, run ID, workflow revision, runner image, secret identity và change request. Nếu không thể truy ngược, bổ sung correlation hoặc nguồn audit còn thiếu.

## 23. Quy trình điều tra thay đổi đáng ngờ

Khi detection phát hiện thay đổi quyền, secret, runner hoặc pipeline ngoài quy trình:

1. Xác định actor, resource, event time, ingest time và correlation ID.
2. Thu thập raw audit event cùng snapshot/diff trước và sau.
3. Xác định change request/approval có khớp actor, target và nội dung thay đổi không.
4. Tìm các workflow run/job đã xảy ra sau thay đổi và xác định runner/source revision.
5. Kiểm tra secret access, OIDC exchange, IAM actions, registry operations và deployment events.
6. Xác định artifact digest, provenance, scan evidence và môi trường đã nhận artifact.
7. Nếu quyền/secret có thể bị lạm dụng, revoke session/credential và cô lập runner.
8. Bảo toàn log/evidence, ghi timeline và thông báo owner/incident commander theo quy trình.
9. Khôi phục cấu hình an toàn qua change đã review; không xóa dấu vết bằng cách sửa log.
10. Tạo detection/test mới để ngăn sự cố tái diễn.

Không kết luận actor là người gây ra hành động chỉ dựa vào IP hoặc tên hiển thị. Kiểm tra identity/session, MFA, token issuer, automation account và khả năng credential bị chiếm dụng. Giữ nguyên bằng chứng gốc và ghi rõ độ tin cậy của từng nguồn.

## 24. Chỉ số vận hành và mức độ bao phủ

Đo khả năng phát hiện và truy vết thay vì chỉ đo số lượng log thu thập:

- Tỷ lệ repository/project có audit event quản trị được ingest.
- Tỷ lệ secret manager, IAM, runner controller và registry được kết nối.
- Tỷ lệ workflow/run có source SHA, workflow revision và runner identity.
- Tỷ lệ deployment có artifact digest, approval ID và provenance reference.
- Ingestion delay p50/p95 và tỷ lệ event bị mất/parse lỗi.
- Tỷ lệ thay đổi quyền có change request và approval hợp lệ.
- Tỷ lệ secret access có workload identity và run/job correlation.
- Tỷ lệ runner ephemeral teardown thành công.
- Số thay đổi pipeline làm giảm security gate được phát hiện trước release.
- Thời gian từ sự kiện bất thường tới alert, containment và credential revocation.
- Tỷ lệ audit query/incident có thể truy vết đầy đủ từ source tới deployment.

Không coi coverage 100% chỉ vì mọi nguồn có một integration. Kiểm tra event thực tế, quyền đọc log, retention, schema và các loại hành động có thể bị bỏ sót.

## 25. Checklist triển khai logging và evidence

- [ ] Có inventory nguồn log: SCM/CI, IAM/OIDC, secret manager, runner, registry, cloud và deployment.
- [ ] Theo dõi thay đổi quyền, membership, token policy, branch protection và environment approval.
- [ ] Theo dõi secret lifecycle/access mà không ghi secret value.
- [ ] Theo dõi runner registration, image digest, labels, job assignment, network và teardown.
- [ ] Theo dõi workflow, trigger, reusable workflow, permission, gate, cache và deployment config.
- [ ] Event schema có actor, action, target, time, result, source revision và correlation ID.
- [ ] Log có event time và ingest time; nguồn thời gian được đồng bộ.
- [ ] Snapshot/diff cấu hình có digest và liên kết change request/reviewer.
- [ ] Raw event được bảo toàn; normalized event có parser/schema version.
- [ ] Log/evidence được gửi ra ngoài runner và lưu trong kho có access control/tamper protection.
- [ ] Secret, token, private key và dữ liệu cá nhân được redact trước ingest.
- [ ] Detection có cho permission escalation, secret anomaly, runner drift, gate bypass và audit gap.
- [ ] Có alert khi log source ngừng gửi hoặc ingestion bị lỗi.
- [ ] Retention, legal hold, backup và quyền export/xóa được định nghĩa.
- [ ] Có test event, canary secret, restore test và incident investigation exercise.
- [ ] Có thể truy vết deployment về source SHA, workflow, runner, identity, approval và artifact digest.

## 26. Câu hỏi tự đánh giá

1. Nếu ai đó mở rộng quyền `GITHUB_TOKEN`, CI job token hoặc cloud role, hệ thống nào sẽ ghi nhận thay đổi và before/after diff?
2. Có thể xác định job nào đã đọc secret version cụ thể mà không cần ghi giá trị secret không?
3. Runner image, labels, service account và network scope có được ghi nhận tại thời điểm job chạy không?
4. Khi workflow bỏ một security gate hoặc đổi action sang tag mutable, detection nào sẽ phát hiện?
5. Audit event có liên kết với repository ID, commit SHA, workflow revision, run ID và artifact digest không?
6. Nếu runner bị xâm nhập và xóa local log, bằng chứng ở đâu và ai có quyền xóa kho đó?
7. Làm sao phát hiện audit source bị tắt hoặc event bị mất trước khi xảy ra incident?
8. Log có thể vô tình chứa token trong command line, URL, environment dump hoặc diagnostic bundle không?
9. Có thể truy vết một lần deploy từ production resource ngược về approval, provenance, runner và change request không?
10. Khi phát hiện credential bị truy cập bất thường, tổ chức có thể revoke session, cô lập runner và bảo toàn evidence trong bao lâu?

Theo dõi thay đổi quyền, bí mật, máy chạy và cấu hình pipeline tạo ra khả năng giải thích vì sao một job có quyền thực hiện hành động, ai đã cho phép và artifact nào đã được đưa vào môi trường. Khi audit event được thu thập từ control plane và hệ thống đích, liên kết bằng định danh nhất quán, bảo vệ khỏi sửa đổi và loại bỏ secret value, nhật ký trở thành bằng chứng hữu ích cho phát hiện, điều tra và cải tiến kiểm soát CI/CD.
