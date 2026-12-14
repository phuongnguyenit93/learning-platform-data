# Rollback và rủi ro quay lại image có lỗ hổng

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — bảo mật container từ build, SBOM, registry và quét lỗ hổng đến Kubernetes, runtime monitoring, giảm quyền và ứng phó sự cố.  
> **Chương:** Cập nhật và khắc phục.  
> **Đề bài:** Đánh giá **rollback khi bản vá hoặc image mới gây sự cố** nhưng phiên bản cũ có CVE, cấu hình nguy hiểm hoặc vấn đề chuỗi cung ứng; lựa chọn phương án phục hồi dịch vụ mà không vô tình phục hồi trạng thái mất an toàn.  
> **Phạm vi thực hành:** Kubernetes Linux, container images/OCI, CI/CD, registry, GitOps và các workload controllers. Ví dụ dùng `registry.example.invalid`, namespace giả định `rollback-lab`, CVE `CVE-20XX-DEMO` và digest dạng `sha256:<64-hex-thuc>` — tất cả chỉ là chỗ giữ chỗ. Chỉ thao tác trong môi trường học được phép; mặc định mọi thao tác trên production đều **read-only** và các lệnh thay đổi chỉ là minh họa cần approval.

## 1. Tình huống mở đầu: khôi phục 200 OK nhưng mở lại CVE

Ứng dụng thanh toán `payments-api` chạy image A. Một advisory mới cho thấy thư viện xử lý TLS trong image A có lỗ hổng được đánh giá cao. Đội phát triển cập nhật dependency, build image B, tạo SBOM, scan và ký image B. Deployment bắt đầu rolling update. Sau khi chuyển 20% traffic, yêu cầu tới ngân hàng đối tác thất bại vì thay đổi thư viện TLS làm mất tương thích với endpoint cũ.

SRE cân nhắc chạy `kubectl rollout undo deployment/payments-api` để khôi phục A. Quyết định này **có thể chữa lỗi chức năng nhưng khôi phục phần mềm bị ảnh hưởng**. Nếu A được triển khai trở lại, security ticket không còn ở trạng thái “đã khắc phục”, dù rollback controller báo thành công.

Những vấn đề cùng xuất hiện:

- Revision trước có thể là A vulnerable; revision mới B đã vá nhưng lỗi chức năng.
- A có thể còn được registry giữ để rollback, song retention không đồng nghĩa A được phê duyệt quay lại.
- Policy image signature có thể chấp nhận A vì A cũng có chữ ký hợp lệ; chữ ký không chứng minh image còn an toàn theo thông tin CVE mới.
- Autoscaler và StatefulSet/CronJob có thể tạo workload A khác với Deployment đang được sửa.
- Một số Pod B vẫn phục vụ traffic trong khi Pod A khởi động; trạng thái bảo mật thực tế là **hỗn hợp**.
- Nếu chính sách admission ngăn quay lại A, `rollout undo` có thể không tạo Pods khỏe, dù Pod template đã đổi.
- Database migration trong B có thể không tương thích với A; rollback kỹ thuật có thể làm hỏng dữ liệu.
- Trong một số tình huống, cô lập endpoint lỗi, giảm traffic, dùng bản C đã vá hoặc **forward-fix B'** an toàn hơn quay về A.

**Thông điệp trung tâm:** Rollback là thao tác thay đổi phiên bản triển khai, không phải phép chứng nhận bảo mật. Phải kiểm đồng thời **dịch vụ có phục hồi không** và **sự phơi bày lỗ hổng có quay lại không**.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa rollback về revision cũ, rollback traffic, rollback cấu hình, rollback image, rollback dữ liệu và forward-fix.
2. Xác định chính xác image digest nào có CVE, bản vá ở digest nào và Pod hiện đang chạy artifact nào.
3. Lập bảng lựa chọn giữa rollback về bản dễ bị tấn công, rollback về bản cũ đã vá, forward-fix, tạm dừng phát hành và cô lập tính năng.
4. Đọc Kubernetes Deployment revision, Pod template, container status, GitOps commit và registry image metadata mà không cần đọc Secrets.
5. Nêu giới hạn của `kubectl rollout undo`, `rollout history`, ReplicaSet revision và `rollout status`.
6. Xác định vì sao một Pod Ready, image signed hoặc pipeline green không chứng minh CVE đã được xử lý.
7. Phân biệt image reference dùng mutable tag, OCI index digest và platform-specific manifest digest.
8. Đặt ràng buộc admission/RBAC/VEX/exceptions cho emergency rollback có kiểm soát.
9. Lựa chọn mitigation để giảm khả năng khai thác trong khi forward-fix còn cần thời gian.
10. Chuẩn bị rollback an toàn với database schema, session state, API contracts và StatefulSet data.
11. Kiểm toàn bộ Deployments, Jobs, CronJobs, StatefulSets, DaemonSets, init/sidecar và node pool theo phạm vi.
12. Xây dựng monitoring, canary, SLO và bằng chứng end-to-end sau mỗi rollback.
13. Thiết kế tabletop và lab không tạo exploitable container hay sự cố production.
14. Đưa ra quyết định GO, HOLD, BLOCK, MITIGATE, FORWARD_FIX hoặc ROLLBACK có chủ sở hữu và thời hạn.
15. Viết evidence pack để không đóng nhầm remediation ticket khi một image có lỗ hổng đã được phục hồi.

## 3. Khái niệm: rollback không phải lúc nào cũng cùng một hành động

| Hành động | Thay đổi gì? | Nguy cơ khi image cũ vulnerable |
|---|---|---|
| **Image rollback** | Pod template đổi từ digest B về A | Trực tiếp khôi phục bytes A bị ảnh hưởng |
| **Revision rollback** | Controller quay về Pod template trước | Có thể đồng thời đổi image, env, SA, probes, securityContext |
| **Traffic rollback** | Route request trở lại blue/old backend | Image A có thể bắt đầu nhận traffic dù Pod không bị recreate |
| **Config rollback** | Khôi phục ConfigMap/feature flag/values | Có thể mở lại exploit path mà image vẫn giữ B |
| **Data/schema rollback** | Trả database/storage về trạng thái trước | Có thể mất dữ liệu hoặc làm app image không tương thích |
| **GitOps revert** | Trả source-of-truth về commit cũ | Có thể kéo về image A sau reconcile |
| **Rollback node pool** | Chuyển về OS/kernel/container runtime cũ | Có thể khôi phục CVE ở host ngoài image |
| **Forward-fix** | Tạo B' đã vá và sửa regression của B | Cần build/scan/test/rollout mới; giữ mục tiêu security |
| **Isolation/mitigation** | Giới hạn đường khai thác, endpoint hoặc quyền | Có thể giảm chức năng nhưng không tuyên bố đã vá |

### 3.1. Định nghĩa bản A, B, C, B'

Trong bài:

- **A:** phiên bản ứng dụng hoạt động, nhưng đã được xác nhận hoặc nghi có CVE ảnh hưởng.
- **B:** bản vá image mới đã sửa dependency/base nhưng có regression chức năng.
- **C:** bản fallback *khác A*, có evidence vẫn đáp ứng patch/security policy và tương thích ứng dụng.
- **B':** bản forward-fix phát triển từ B nhằm chữa regression mà **không bỏ bản vá bảo mật**.

Nếu không có C và B' chưa sẵn, quyết định có thể là **HOLD/ISOLATE** hoặc rollback có chấp nhận rủi ro thời hạn ngắn dưới thẩm quyền thích hợp. Không mặc nhiên gọi rollback là “an toàn”.

### 3.2. Điểm kết thúc nào được gọi là phục hồi?

Phân biệt:

- **Availability restored:** endpoint/probe/SLO hoạt động trở lại.
- **Security restored:** không còn active affected vulnerable artifact trong scope và policy đạt.
- **Data integrity restored:** transactions/DB schema/volumes không bị sai hoặc mất dữ liệu.
- **Release controlled:** đúng commit/digest/signature, owner approval và audit trail.
- **Incident closed:** evidence, risk acceptance hoặc remediation đầy đủ, monitoring và follow-up hoàn tất.

Một nhánh chỉ đạt availability không tự đóng security finding.

## 4. Bốn trục quyết định: khả dụng, phơi bày, dữ liệu và chuỗi cung ứng

Một rollback phải được thẩm định đồng thời trên bốn trục:

1. **Availability:** tỷ lệ 5xx, p95/p99 latency, throughput, kết nối phụ thuộc và thời gian phục hồi.
2. **Security exposure:** CVE affected range, exploitability, public reachability, privileges, data access, network controls, exploit active hay chưa.
3. **Data correctness:** migrations, transaction schema, durable state, checkpoint, API backward compatibility và idempotence.
4. **Artifact trust:** image digest, signed provenance, scanner freshness, SBOM, registry integrity, admission và runtime imageID.

### 4.1. Ma trận rủi ro minh họa

| Phương án | Availability | CVE quay lại? | Dữ liệu | Điều kiện xem xét |
|---|---|---|---|---|
| Tiếp tục B đang fail | Kém | Không với CVE đã vá | Có thể mất giao dịch | Tạm thời trong giới hạn SLO rất hẹp |
| Rollback A vulnerable | Có thể cải thiện | **Có** | Phải kiểm tương thích | Emergency acceptance + mitigations |
| Chuyển C đã vá, verified | Có thể cải thiện | Không theo finding đã xét | Test compatibility | **Ưu tiên nếu có** |
| Forward-fix B' | Có thể đạt sau test | Giữ patch | Test đầy đủ | Ưu tiên khi không có C |
| Giữ B, cô lập endpoint lỗi | Có thể giảm chức năng | Giữ patch | Cần bảo vệ giao dịch | Chấp nhận partial degradation |
| Disable vulnerable service temporarily | Service giảm/không có | Hạn exposure | Cần vận hành phù hợp | Khi exploit risk quá cao |

Đây không phải bảng quyết định tự động. Mỗi ô cần evidence thực, người phê duyệt và deadline; trong một số ngành/quy định, rollback A có thể hoàn toàn không được phép.

### 4.2. “Rollback được” khác “được phép rollback”

Kubernetes có thể cho phép revert revision nhưng tổ chức vẫn có thể cấm image A vì CVE, mã độc, signer bị thu hồi hoặc vi phạm tuân thủ. Policy nên có quyền chặn yêu cầu nguy hiểm và đường xử lý ngoại lệ có audit, thay vì để nút “undo” mặc định là emergency bypass.

## 5. Threat model: image dễ bị tấn công quay lại gây hại cho ai?

Ví dụ image A có thư viện decode dữ liệu nhận từ Internet bị lỗi memory safety:

- **Attacker capability:** gửi request đến endpoint có code path bị ảnh hưởng.
- **Workload privileges:** app chạy UID non-root, drop capabilities, seccomp nhưng vẫn có quyền đọc một số customer records.
- **Kubernetes exposure:** Deployment public hoặc qua API gateway có một route dễ bị tấn công.
- **Credential access:** mounted ServiceAccount token/cloud identity hoặc secret volumes; càng nhiều quyền, blast radius càng lớn.
- **Node impact:** nếu container escape là bước tiếp theo, phụ thuộc kernel/runtime/host hardening; không mặc định CVE application cho host root.
- **Operational dependency:** rollback có thể được kích hoạt lúc incident khi người trực chịu áp lực, dễ bị bỏ qua approval/logging.

### 5.1. Threat model phải gắn digest, không gắn tag chung

Một CVE có thể áp cho package trong digest A và không áp digest C. `orders-api:stable` có thể di chuyển giữa các digest, nên yêu cầu “rollback stable” chưa đủ để đánh giá rủi ro.

### 5.2. Không suy “CVE critical” đồng nghĩa exploit được ngay

Điều kiện khai thác có thể cần input đặc biệt, package reachable, auth, user interaction hoặc cấu hình. Nhưng thiếu evidence về reachability cũng không chứng minh không có risk. Dùng vendor advisory, scanner, SBOM, exposure và compensating controls theo mức tin cậy.

### 5.3. Biện pháp giảm quyền không thay patch

Non-root, seccomp, read-only root FS, network policy và short-lived tokens có thể giảm hậu quả, nhưng không biến thư viện vulnerable thành patched. Khi quay về A, ghi trạng thái là **vulnerable with mitigations**, không gọi **remediated**.

## 6. Bằng chứng tối thiểu trước khi quyết định rollback

```yaml
# DATA FIXTURE — không phải manifest Kubernetes.
rollback_review_id: RB-LAB-001
service: payments-api
environment: production
reason: patched_image_regression
current_release:
  image_digest: sha256:<B-image-digest>
  patch_evidence: SBOM-and-scan-for-B
  observed_error_rate: 12-percent
rollback_candidate:
  image_digest: sha256:<A-image-digest>
  known_finding: CVE-20XX-DEMO
  affected_package: libexample
  fixed_version: "2.0.2"
  observed_installed_version: "2.0.1"
security:
  internet_exposed: true
  exploit_status: unknown
  serviceaccount_scope: restricted
  mitigations: [restrict_affected_endpoint]
options: [safe_fallback_C, forward_fix_Bprime, isolation, risk_accepted_A]
decision: HOLD
owner: payments-platform
security_approver: security-review
expiry: "2027-01-01T00:00:00Z"
```

**Tất cả tên CVE, digest và số liệu là giả lập**, không phải đánh giá một production service.

### 6.1. Những trường không được bỏ qua

- Exact old/new/fallback digest, OCI platform index và child manifests.
- CVE/advisory, affected/fixed version theo đúng distro hoặc language ecosystem.
- Ứng dụng có dùng vulnerable code path và public exposure không?
- Severity, exploit intelligence và những compensating controls đang có.
- Node/Pod workload scope, ServiceAccount privileges, data classification.
- SLO/availability impact và compatibility khi rollback.
- Người có quyền phê duyệt và thời hạn exception.
- Validation/monitoring sau thao tác.
- Có phương án B'/C để thay A ngay khi có thể hay không?

## 7. Vòng đời quyết định: sửa regression mà không khôi phục CVE

```mermaid
flowchart TD
    F["Patched release B fails health/SLO"]
    Stop["Pause rollout + preserve evidence"]
    Q{"Approved patched fallback C exists?"}
    C["Canary C + verify digest/health"]
    P{"Can forward-fix B' within safe window?"}
    FP["Build/test/sign B' + canary"]
    M{"Can isolate failing or vulnerable path?"}
    I["Scoped mitigation / reduced service"]
    A{"Emergency return to vulnerable A allowed?"}
    Risk["Time-boxed approval, restrictions and live monitoring"]
    Block["HOLD/BLOCK: do not silently restore A"]
    Check["Verify runtime images + app SLO + CVE exposure"]
    F --> Stop --> Q
    Q -->|Yes| C --> Check
    Q -->|No| P
    P -->|Yes| FP --> Check
    P -->|No| M
    M -->|Yes| I --> Check
    M -->|No| A
    A -->|Yes, documented| Risk --> Check
    A -->|No| Block
```

### 7.1. Không nên trì hoãn quyết định để hoàn thiện tất cả dữ liệu

Trong sự cố thật, time-to-decision quan trọng. Có thể dùng checklist rút gọn, approved emergency runbook và dữ liệu đáng tin sẵn có; những thông tin chưa biết phải ghi **UNKNOWN** và đặt guardrails, không tự điền PASS.

### 7.2. “Có fallback C” cần bằng chứng thực

C phải có digest cụ thể, advisory scan gần với thời điểm quyết định, image provenance, test compatibility, khả năng cold pull và policy admission. Một nhãn `known-good` trên dashboard không đủ nếu C đã xuất hiện finding mới sau lần kiểm trước.

## 8. Kubernetes Deployment: `rollout undo` thực sự làm gì?

`kubectl rollout undo deployment/<name>` yêu cầu Deployment quay về Pod template của một revision cũ (thường revision ngay trước, hoặc `--to-revision` được chọn). Controller sẽ cố thay thế Pods để đạt template đó. Đây **không phải** phép đảo ngược bytes của image trong registry và cũng không tự rollback database, ConfigMaps độc lập hoặc traffic routing ngoài controller.

### 8.1. Revision là lịch sử Pod template, không là registry version history

Revision của Deployment thường được liên kết với ReplicaSet và annotation của controller, chịu giới hạn `revisionHistoryLimit`/garbage collection. Một revision được giữ chỉ mô tả template; image digest có thể không còn pull được do registry cleanup.

### 8.2. Lệnh đọc và thao tác có kiểm soát

```bash
# Read-only; thay namespace, tên workload trong môi trường được ủy quyền.
kubectl -n rollback-lab rollout history deployment/payments-api
kubectl -n rollback-lab describe deployment payments-api
kubectl -n rollback-lab get rs -l app=payments-api -o wide

# LỆNH THAY ĐỔI: minh họa, CHỈ chạy trong sandbox sau approval.
# kubectl -n rollback-lab rollout undo deployment/payments-api --to-revision=2
```

Không copy lệnh `undo` vào production chỉ vì version B bị lỗi. Trước hết phải kiểm revision 2 trỏ digest nào, CVE state, admission policy và data compatibility.

### 8.3. `rollout status` không kiểm bảo mật

`kubectl rollout status` cho biết trạng thái triển khai theo controller; không quét CVE, không verify signer, không biết A đang vulnerable và không kiểm mọi workload/sidecar trong các controllers khác.

### 8.4. `rollout undo` không phải always-safe

Nếu rollback candidate đã vi phạm admission rule, image không còn trong registry, thiếu CPU capacity hoặc readiness fail, rollout có thể dừng giữa chừng. Nếu database đã thay schema không tương thích, app A có thể crash hoặc đọc/sửa dữ liệu sai. Việc lựa chọn image không thể dựa riêng vào controller history.

## 9. Giải thích trạng thái hỗn hợp sau rollback

### 9.1. Pod template đổi không có nghĩa mọi Pods đổi ngay

Khi Deployment chuyển từ B về A, có thể tồn tại:

- Pods A từ bản cũ được scale lên.
- Pods B còn đang phục vụ trong lúc controller thay thế.
- Pods mới A Pending/ImagePullBackOff.
- ReplicaSets cũ với replicas=0 nhưng có history.
- Sidecar khác revision hoặc image patch status.
- Canary/blue-green route ngoài Deployment vẫn trỏ B.

### 9.2. Time window bảo mật

Xác định thời điểm Pod A đầu tiên **quay lại phục vụ traffic** và thời điểm Pod A cuối cùng **ngừng phục vụ/chạy** khi khắc phục. Một finding có thể reopen dù chỉ một replica vulnerable hoạt động trong vài phút; ghi duration và exposure context.

### 9.3. Đúng nguồn sự thật

- GitOps commit / deployment object: **desired state**.
- ReplicaSet/Pod template: **controller revision**.
- Pod `status.containerStatuses[*].imageID`: **actual runtime image identity** (format khác theo CRI).
- Service Endpoints/traffic metrics: **backend nào thực nhận request**.
- Registry/SBOM/scanner: **artifact patch state**.

Cần kết hợp, không chọn một dashboard làm bằng chứng duy nhất.

## 10. Thời điểm nào phải dừng rollback A?

Các điều kiện BLOCK/HOLD điển hình:

1. Known exploited vulnerability có đường khai thác phù hợp production, không có mitigation hữu hiệu.
2. A chứa malicious code/image hoặc chữ ký/provenance đã bị thu hồi.
3. Registry không xác minh được exact bytes của A, chỉ có mutable tag `old`.
4. Scanner report A trống/lỗi hoặc fixed-version status UNKNOWN.
5. A đòi privileged/hostPath, Node IAM hoặc ServiceAccount quyền rộng trái policy.
6. Database/schema/transaction state không rollback an toàn được.
7. A không tương thích current API/other services và có thể gây corruption.
8. A không hỗ trợ production architecture (amd64/arm64) hoặc còn lỗi critical trên một platform.
9. A có token/secret bị lộ trong image layer chưa được thu hồi.
10. Security owner/incident commander không chấp nhận rủi ro và không có emergency exception path.
11. Không có observability đủ để xác nhận runtime image/traffic sau rollback.
12. Không có kế hoạch/owner/deadline đưa hệ thống trở lại bản đã vá.

Một ngoại lệ là **quyết định có điều kiện**, không phải thao tác vượt qua mọi kiểm soát. Nếu risk vượt ngưỡng tổ chức, cần giữ phiên bản đã vá với chức năng giảm, chuyển C/B' hoặc tạm ngừng service.
## 11. Immutable digests và mutable tags khi quay lại phiên bản cũ

### 11.1. Tại sao tag không đủ cho rollback?

Một tag `payments-api:stable` có thể hôm nay trỏ tới B, ngày mai trỏ A hoặc C. Nếu runbook ghi “rollback về stable”, không ai xác nhận được bytes nào sẽ chạy sau một tháng. Kể cả tag `v1.7.2` cũng có thể mutable nếu registry không khóa.

### 11.2. OCI digest phải được xác nhận với registry

Dùng `registry.example.invalid/payments/api@sha256:<digest-hop-le>` để gắn yêu cầu triển khai với artifact cụ thể. Digest là content address của manifest/index, nhưng **không tự là chữ ký, CVE result hay risk approval**. Verify output identity, subject of scan/SBOM/signature và registry authorization.

### 11.3. Multi-platform cần child manifests

OCI image index có thể gồm `linux/amd64` và `linux/arm64`; mỗi platform có child image digest khác nhau. Nếu A-arm64 bị ảnh hưởng khác A-amd64, một báo cáo scan trên amd64 không thể làm toàn bộ rollback A trở thành an toàn. Runtime `imageID` có thể trả child digest, index digest hoặc format đặc trưng CRI; normalize trước khi so.

### 11.4. Registry artifact tồn tại chưa chắc còn đáng tin

Một image được giữ cho rollback có thể đã hết thời kỳ hỗ trợ, xuất hiện CVE mới, signer bị thu hồi hoặc không đáp ứng admission hiện tại. Registry retention **phục vụ khả năng phục hồi kỹ thuật**, không trao quyền bypass security policy.

### 11.5. Đừng xóa A bừa bãi

Xóa digest A khi còn Pod đang chạy hoặc cần forensic có thể phá recovery, tăng lỗi cold pull trên node mới và mất chứng cứ. Thay vì xóa ngay, dùng release metadata/policy để **cấm deploy A** khi cần, lưu artifact theo retention có owner và cleanup an toàn sau thời hạn.

## 12. GitOps revert: rollback có thể xảy ra sau khi SRE đã sửa

Trong hệ thống Argo CD/Flux hoặc GitOps tương đương, Git revision và rendered manifests thường là source-of-truth. SRE sửa live Deployment sang B', nhưng Git vẫn trỏ A; controller reconcile có thể khôi phục A sau đó.

### 12.1. Trình tự rollback GitOps an toàn

1. Xác định current live revision, desired Git commit và release owner.
2. Kiểm candidate commit có thay image, securityContext, ServiceAccount, Ingress, NetworkPolicy hay Secret references không.
3. Render Helm/Kustomize đúng environment/namespace/cluster.
4. Verify all images/candidate digest, SBOM/scan/signature và exceptions.
5. Chạy manifest security policy tests.
6. Review database migrations và backward compatibility.
7. Commit/approve rollback hoặc forward-fix trong protected source branch.
8. Reconcile có kiểm soát; theo dõi sync/health và traffic.
9. Đọc actual Pod imageIDs, old ReplicaSets và policy state.
10. Ghi risk và re-open remediation nếu A vulnerable đã active.

### 12.2. Không revert “tất cả” nếu lỗi chỉ ở một field

Revert toàn bộ commit có thể bỏ cả những hardening fixes: `allowPrivilegeEscalation: false`, `seccompProfile`, drop capabilities, egress policy hoặc image signature annotations. Một rollback source code không nên tự đảo lại những security changes không gây regression.

### 12.3. Helm release history và chart version

`helm rollback` có thể khôi phục release manifest/config trước, không chỉ image. Chart phiên bản cũ có thể đổi PVC templates, hooks, RBAC hoặc admission labels. Render/diff manifests và kiểm security gates trước khi thực thi; Kubernetes admission có thể chặn một phần các objects.

### 12.4. Không có một nút rollback cho cả hệ thống phân tán

Application image, gateway, database schema, queue consumer, feature flags và cloud IAM có thể có vòng đời khác nhau. Runbook phải xác định phạm vi atomically controlled và thứ tự phối hợp; việc khôi phục image A không hoàn nguyên mọi phụ thuộc.

## 13. Revision history, quyền sửa và tính tái lập

### 13.1. Revision numbers chỉ có ý nghĩa trong controller cụ thể

`--to-revision=2` của Deployment X không tương ứng `revision=2` ở cluster Y hay Helm release của service. Không hardcode số revision trong runbook dùng chung; lấy runtime history của đúng workload/namespace.

### 13.2. `revisionHistoryLimit`

ReplicaSet history có thể bị cleanup sau các rollout thành công theo giới hạn và điều kiện controller. Không coi `kubectl rollout history` là kho lưu artifact/provenance vĩnh viễn. Git, registry, CI release records và evidence store mới là nguồn audit dài hạn.

### 13.3. Đọc đúng Pod template cũ

Revision có thể chứa image A, env vars trỏ external secrets, initContainer image, securityContext, resource requests và volumes khác B. Khi rollback, kiểm đầy đủ template và diff để tránh vô tình tái cấp quyền hoặc mount sensitive path.

### 13.4. Restore historical manifest qua Git cũng cần verify mới

Một commit cũ từng PASS scanner có thể không PASS hôm nay do CVE database cập nhật. Before promote: re-scan exact archived digest, verify signer/provenance validity, compare current admission policies, test functional compatibility và architecture.

### 13.5. CI release record phải chứa

`source_commit`, `builder_id`, `base_digest`, `image_digest`, `SBOM_subject`, `scanner_db_timestamp`, `signature_identity`, `test_ids`, `GitOps_revision`, `rollout_id`, `platform_children`, `expiry/status`. Không lưu token/password trong evidence.

## 14. StatefulSet rollback: state và schema khó hơn Pod template

StatefulSet có thể có ordered update, partition, PVCs và quorum. Một revision image A từng chạy với database schema v1, nhưng image B đã migrate schema lên v2. Reverting image A có thể khiến A không đọc được v2 hoặc ghi dữ liệu sai.

### 14.1. Hai câu hỏi phải trả lời

- **Binary compatibility:** A có đọc/ghi database schema v2 đúng không? Các API/clients có backward/forward compatibility không?
- **Data rollback:** nếu cần khôi phục dữ liệu, có backup/checkpoint verified, RPO/RTO và quy trình khôi phục transactional không?

### 14.2. Partition và ordinal

StatefulSet update strategy có thể chỉ cập nhật một số ordinals, khiến A và B cùng tồn tại lâu. Nếu rollback, kiểm từng Pod/ordinal, currentRevision/updateRevision và actual imageID; không tuyên bố toàn bộ cluster đã trở lại phiên bản cũ hoặc đã vá chỉ nhờ một trạng thái controller.

### 14.3. PVC không rollback cùng image

Image rollback **không** khôi phục PersistentVolume content. Một số migrations không thể đảo ngược hoàn toàn (delete column, irreversible encryption change). Nếu không có verified rollback, chọn forward-fix B' hoặc reduce functionality thay vì quay lại A.

### 14.4. Operator quản Stateful workload

Database Operators có custom resources và vòng đời riêng; sửa StatefulSet live có thể bị Operator reconcile về trạng thái cũ. Dùng supported operator upgrade/rollback procedure, test trong staging và quản lý quorum.

## 15. CronJob và Job: lịch sử dễ tạo lại image vulnerable

### 15.1. CronJob template không tự đổi Jobs đã tạo

Nếu CronJob ở revision A, một image rollback/revert có thể khiến các Jobs tương lai tiếp tục sinh A. Jobs đã được tạo bởi template A giữ image theo PodSpec riêng. Một Deployment B' đã được vá không làm CronJob trở thành an toàn.

### 15.2. Job đang chạy có thể mất dữ liệu khi forced rollback

Không xóa training/ETL/payment reconciliation Job chỉ để thay image nếu chưa có checkpoint, idempotency keys, transaction boundaries và input reprocessing plan. Dùng công cụ vận hành đã approved cho workload loại đó.

### 15.3. Rollback candidate cho batch image

Kiểm cả version of data-processing library, schema compatibility và fixed CVE state. Nếu A có CVE nhưng batch Job không nhận untrusted input, risk có thể khác Internet API; cần đánh giá thật, không tự xem là 0.

### 15.4. Tài liệu evidence

Lưu CronJob `spec.jobTemplate` digest, Job UIDs, active Pods, run window và actual runtime imageID; nếu A còn được scheduling trong lịch sau rollback, ticket vẫn OPEN/EXCEPTION_ACCEPTED.

## 16. DaemonSet và thành phần đặc quyền: blast radius lớn hơn app

CNI, CSI, logging, runtime monitoring, device plugins và GPU Operators có thể chạy DaemonSets với quyền host/network/kernel đặc biệt. Rollback image của chúng có thể khôi phục vulnerability ở **hạ tầng bảo vệ toàn node**, và gây outage nhiều workloads.

### 16.1. Khác biệt với Deployment app

- Cần platform owner và change approval tách application team.
- Driver/kernel/CRI compatibility có thể làm rollback fail.
- Pod security exemptions phải có scope, không nới cho namespace tenant.
- DaemonSet rollout trên mỗi node có thể thay network/storage/device path.
- Cần canary node pools/maintenance windows, health và host telemetry.
- Reverting security agent có thể mở lại detection blind spot.

### 16.2. Không cho app deployer patch system namespace

RBAC/admission phải bảo vệ DaemonSets đặc quyền. Một attacker trong CI của app không nên có quyền dùng `helm rollback` toàn cluster để đưa monitoring agent về image chứa lỗi.

### 16.3. Node kernel/CRI CVE không chữa bằng app rollback

Một image app B' có thể hoàn toàn patched trong khi node cũ vulnerable. Quay lại kernel/node image cũ khi xử lý driver regression cần platform incident review và node runtime verification riêng.

## 17. Traffic rollback khác Pod image rollback

### 17.1. Blue-green

Có thể giữ B (green) và A (blue) song song; rollback traffic đơn thuần chuyển Service/Ingress/Gateway tới blue. Kubernetes Pods không đổi image, nhưng vulnerable A **đang nhận request**, nên rủi ro quay lại ngay lập tức.

### 17.2. Canary rollout

Nếu 20% traffic được chuyển B và 80% vẫn A trong quá trình canary, risk A chưa được xử lý hoàn toàn. Canary chỉ là giai đoạn kiểm chức năng; không phải patch closure. Theo dõi thời điểm last A backend rời serving endpoints.

### 17.3. Traffic weight không phải security exposure hoàn hảo

Một backend có weight=0 vẫn có thể reachable qua direct Pod IP, admin path, internal services, health endpoint hoặc mTLS bypass tùy cấu hình. Khi thông báo “A đã được cô lập”, kiểm network path và policy enforcement, không chỉ load balancer weight.

### 17.4. Tránh false assurance từ dashboard

Đo request rate per backend version, live endpoint/Pod UID map, not just overall success rate. Nếu health traffic tốt nhưng A vẫn nhận request, điều kiện bảo mật chưa đạt.

## 18. Admission policy: chữ ký không đủ để ngăn CVE quay lại

Một image A có thể được ký hợp lệ lúc phát hành nhưng về sau lộ lỗ hổng. Admission chỉ kiểm signature/signer không nhất thiết cấm A sau advisory.

### 18.1. Nhiều điều kiện phải đồng thời đạt

- **Origin/integrity:** signer/trust root/provenance đáng tin.
- **Fresh scan:** artifact digest và scanner DB/advisory window được định nghĩa.
- **Risk gate:** không có unreviewed affected critical finding phù hợp scope.
- **Policy state:** A không nằm trong revoked/denylist image digests.
- **Platform:** OCI index/child architectures đã verify.
- **Pod privilege:** không khôi phục privileged/hostPath/SA trái policy.
- **Exception:** nếu có, issuer/owner, subject digest, CVE, scope và expiry được check.
- **Runtime:** admission PASS không tự chứng minh rollout hoàn tất.

### 18.2. Test policy không phải khai thác CVE

Dùng synthetic registry finding/fixture về digest A để assert admission DENY trên Pod template A, ALLOW cho C/B' đã approved và HOLD cho unknown. Không cần chạy vulnerable image thật.

### 18.3. Admission scope cần hiểu

Validating/mutating admission webhooks, imagePolicy controllers hoặc policy engines có coverage/availability khác nhau. Một số controllers tạo Pods gián tiếp; cần kiểm pathway tương ứng và exception/bypass policy. **Fail-open** webhook khi mất kết nối có thể cho image A qua; xem `failurePolicy` cùng operational requirements.

### 18.4. Audit denial

Khi rollback bị từ chối, ghi rõ policy ID/digest/CVE, user/SA, namespace và approval route; không hướng dẫn tắt admission hoặc tăng cluster-admin như workaround.

## 19. VEX, severity và exception: không dùng giấy miễn trừ vô hạn

### 19.1. VEX là gì?

VEX (Vulnerability Exploitability eXchange) mô tả tình trạng ảnh hưởng của một product/artifact đối với vulnerability, có lý do có thể kiểm. Một VEX “not affected” yêu cầu technical justification; nó không phải tùy chọn đánh dấu “bỏ qua mọi CVE”.

### 19.2. Image A đã quay lại cần đánh giá tại thời điểm mới

Có thể lúc deploy ban đầu A không bị ảnh hưởng theo thông tin khi đó. Sau khi vendor xác nhận exploit path, exception cũ không còn phù hợp. Re-scan A bằng dữ liệu mới, đánh giá exposure/mitigations và cập nhật approval.

### 19.3. Hồ sơ chấp nhận rủi ro thời hạn ngắn

```yaml
# POLICY RECORD MINH HỌA, không apply lên Kubernetes.
exception_id: RB-EXCEPTION-001
cve: CVE-20XX-DEMO
subject_digest: sha256:<exact-old-artifact>
namespace: payments-production
workload: payments-api
reason: critical_availability_regression
current_risk: confirmed_affected
allowed_duration_hours: 4
required_controls:
  - restrict_vulnerable_endpoint
  - short_lived_credentials
  - heightened_runtime_alerts
approvers: [incident_commander, security_risk_owner]
replacement_target: patched_release_Bprime
expires_at: "2026-12-14T18:00:00Z"
```

Đây là dữ liệu giả lập, không phải một đường bypass tự động của Kubernetes. Trong thực tế, exception engine phải xác minh thời hạn ở clock tin cậy, revoke đúng scope và báo trước khi hết hạn.

### 19.4. Nếu C không có CVE nhưng scanner báo mới

Vulnerability intelligence thay đổi theo thời gian; không cứ digest cũ là vulnerable, cũng không cứ “trước đây approved” là safe. Quyết định dựa advisory thật, package/fixed versions và trust evidence mới nhất.

## 20. RBAC, phân tách nhiệm vụ và quyền rollback khẩn cấp

### 20.1. Quyền rollback có thể là quyền khôi phục lỗ hổng

Actor được `patch/update deployments`, thay image/GitOps release, hoặc `create pods` có thể đưa image cũ trở lại nếu không có admission guardrail. Chỉ giới hạn `get secrets` không đủ ngăn actor tạo Pod tham chiếu một số secrets cùng namespace trong những điều kiện nhất định.

### 20.2. Phân tách vai trò

| Vai trò | Quyền phù hợp | Không nên có mặc định |
|---|---|---|
| App developer | PR fix/rollback proposal, test | Patch production DaemonSet/Node |
| CI builder | Build & push staging artifact | Registry admin/delete all releases |
| Security reviewer | CVE/SBOM/policy exception review | Full data-plane admin |
| Release controller | Deploy approved digest cho workload | Override admission/signature tùy ý |
| SRE on-call | Diagnose/rollout theo approved runbook | Permanent unrestricted cluster-admin |
| Incident commander | Coordinated emergency decision | Single-person bypass all controls |
| Auditor | Read evidence/release records | Pull raw secrets/model data |

### 20.3. Break-glass có thời hạn

Nếu service outage nghiêm trọng buộc dùng quyền đặc biệt, quyền phải được cấp JIT, có MFA/identity, scope workload, ticket, thời hạn, audit và hậu kiểm. Không ghi `kubectl --as=system:admin` vào runbook như cách chuẩn để bỏ qua policy.

### 20.4. Admission không thay reviewer

Một policy có thể kiểm digest/exception, nhưng data compatibility, business harm và exploit path cần con người quyết định khi các nguồn bằng chứng không đầy đủ. Đặt approval matrix trước incident để không phải tranh luận từ đầu trong thời gian khẩn cấp.
## 21. Bảo vệ khi không thể rollback an toàn

Nếu B làm dịch vụ lỗi nhưng A có CVE không chấp nhận được, có thể chọn biện pháp giảm chức năng tạm thời thay vì phục hồi A.

### 21.1. Giới hạn đường khai thác

- Tạm disable endpoint/feature đã được vendor xác định vulnerable nếu cơ chế feature flag được kiểm.
- Chặn untrusted inbound traffic tại API gateway, Ingress hoặc WAF theo threat model.
- Giới hạn source networks, rate limits, auth requirements và suspicious payload patterns nếu phù hợp.
- Thu hẹp egress tới downstream endpoints và secrets access.
- Tách workload chứa dữ liệu nhạy cảm vào node/network tier phù hợp.
- Bật runtime detections cho hành vi khai thác có thể quan sát, không thu raw secrets.
- Đặt temporary availability mode (read-only/degraded) để giữ dữ liệu an toàn.

### 21.2. Không dùng biện pháp thay thế vô căn cứ

NetworkPolicy hoặc WAF có thể không ngăn exploit qua trusted internal traffic hoặc encoded payload. Mọi mitigation cần test positive/negative, owner, expiry và documented residual risk. Không gọi “đã vá” nếu chỉ đặt firewall rule.

### 21.3. Bảo vệ theo thứ tự

Tạm dừng rollout B nếu làm outage; cô lập đường lỗi nếu có thể; tạo B' hoặc triển khai C đã patched. Nếu rollback A là lối duy nhất để duy trì dịch vụ bắt buộc, kích hoạt emergency approval, giảm exposure và deadline thay thế **trước** khi bật lại traffic.

### 21.4. Không tắt telemetry lúc rollback

Bản A vulnerable cần monitoring chặt hơn, không phải ít hơn. Verify node sensor, Kubernetes audit `pods/exec`, network egress anomalies, Secret access logs và image changes. Cảnh báo khi any workload quay về denied digest.

## 22. Tính thời gian phơi bày và “lần cuối Pod A nhận traffic”

### 22.1. Ba mốc khác nhau

- **T0:** advisory/cve known hoặc vulnerability phát sinh; không nhất thiết bằng thời điểm attacker khai thác.
- **T1:** A được triển khai lại hoặc traffic được chuyển tới A.
- **T2:** Pod A cuối cùng không còn hoạt động/không còn reachable trong scope.

Exposure window mới có thể tính từ T1 đến T2, với rủi ro trước T1 xét riêng. Số liệu yêu cầu timestamps UTC và evidence của endpoint membership/Pod imageIDs.

### 22.2. Đếm Pods chưa đủ

Có 10 Pods A nhưng chúng bị cách ly hoàn toàn thì exposure khác 1 Pod A public. Một Pod A vẫn nhận 1% traffic vẫn có attack surface. Kết hợp counts theo Pod UID/revision với traffic route, network path và workload sensitivity.

### 22.3. Ví dụ số học

A được chuyển nhận traffic lúc 10:20 UTC. B' thay thế A hoàn tất lúc 11:05 UTC. Nếu không còn đường truy cập khác, khoảng phục hồi exposure là 45 phút. Nhưng nếu một Job ở namespace khác vẫn chạy A đến 14:30, remediation scope phải tính cả Job đó.

### 22.4. Metrics hữu ích

`active_vulnerable_pods`, `vulnerable_traffic_requests`, `rollback_exception_remaining_time`, `time_since_advisory`, `patch_to_runtime_lead_time` và `unknown_image_ids`. Đây là **metric design names minh họa**, không phải metrics Kubernetes có sẵn.

## 23. Evidence khi đưa image A quay lại: không chỉ chụp ảnh dashboard

### 23.1. Cần giữ trước rollback

- Change/incident ID, người đề xuất, phê duyệt, thời điểm.
- A/B/C/B' digests và current scanner/advisory state.
- GitOps commit, current controller revision, rendered PodSpec.
- Current Pod UIDs, actual imageIDs, Node/architecture và traffic backend.
- SLO/error rate/latency và business impact của B.
- Migration/database state và kế hoạch revert/compatibility.
- Scanner DB timestamp, SBOM/provenance/signature subjects.
- VEX/exception reason, expiry và owner nếu cho phép A.
- Monitoring coverage, audit/alert destination và escalation.

### 23.2. Cần giữ sau rollback

- New Pod UIDs/owner/revision/imageID, mapping OCI index→child digest.
- Endpoints thực phục vụ và last B/A switch time.
- App SLO, database integrity checks và synthetic transactions.
- Policy admission/denial events, runtime alerts.
- Effective network/feature isolation controls.
- Exception remaining time và target B'/C.
- Report về số lượng vulnerable instances còn chạy.

### 23.3. Không thu Secrets để chứng minh imageID

`kubectl get pods -o json` và registry artifact metadata thường đủ cho identity. Không chạy `kubectl exec ... env` hoặc dump Secret volumes chỉ để biết image version. Sanitized evidence được lưu trong access-controlled store.

## 24. Runtime image verification: desired vs actual

### 24.1. Lệnh read-only cho môi trường đã được phép

```bash
kubectl config current-context
kubectl -n rollback-lab get deployments,replicasets,pods -o wide
kubectl -n rollback-lab rollout history deployment/payments-api
kubectl -n rollback-lab get pods -l app=payments-api \
  -o custom-columns=NAME:.metadata.name,NODE:.spec.nodeName,PHASE:.status.phase,IMAGES:.spec.containers[*].image
```

Nếu không có `rollback-lab` hoặc RBAC deny, dùng JSON fixtures/offline; không chuyển sang namespace production tùy tiện.

### 24.2. Xem image IDs thực tế

```bash
kubectl -n rollback-lab get pods -l app=payments-api \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.metadata.name}{"\t"}{.spec.nodeName}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

Ví dụ này tóm tắt output; để điều tra thật cần **join theo container name**, phân tách initContainerStatuses, ephemeralContainerStatuses và xem Node OS/architecture. Không suy từ một imageID trống là “đã vá”.

### 24.3. OCI index vs platform child

Nếu Pod template pin digest của multi-arch index B, runtime imageID có thể là child manifest digest trên amd64 hoặc arm64, không bằng literal index digest. Map digest qua registry manifest/index verified; không yêu cầu mọi imageID strings giống hệt.

### 24.4. ImageID không chứng minh SLO

Pod có imageID đúng B' nhưng app crash, chưa có traffic hoặc filesystem migration fail. Cần controller Ready/Available, endpoints, logs/metrics và business tests. Ngược lại, Pod Ready với A không được ghi security PASS.

### 24.5. Verification không là thay thế registry scanning

Container status cho biết artifact, nhưng không nói artifact có vulnerability. Cần join với SBOM/advisory/scanner/provenance theo digest và timestamp.

## 25. Kiểm đầy đủ container và controllers trong scope

### 25.1. Container types

Kiểm `spec.containers`, `spec.initContainers`, `spec.ephemeralContainers` (nếu có và được phép), container statuses tương ứng, sidecars và injected service mesh proxies. Một rollback app image B→A không tự rollback sidecar, nhưng Helm revert toàn release có thể làm điều đó.

### 25.2. Controller types

- Deployment/ReplicaSet: revision và desired/actual Pods.
- StatefulSet: ordinals, PVCs, partition, updateRevision.
- CronJob/Job: future template, active Jobs, historic Pods còn chạy.
- DaemonSet: privileged node-level agents, per-node coverage.
- Standalone Pods: không có controller tự rollback.
- Operators/CRDs: reconciliation logic riêng và workload image field.
- GitOps/Helm: desired images và env-specific overlays.
- Node OS/kernel/CRI: patch plane khác.

### 25.3. Multi-cluster/multi-region

Một rollback ở region A không có nghĩa region B đã cùng state. Risk acceptance phải có region/cluster scope và time window, không để blanket approval “payments-api” cho mọi môi trường không cần thiết.

### 25.4. Dormant workloads

Một CronJob chạy mỗi đêm vẫn đáng kiểm dù không có active Pods lúc ticket đóng. Nếu template còn A, lần chạy tiếp theo có thể phục hồi CVE. Đồng thời cần đánh giá restart/scale-out/redeploy và disaster recovery manifests.

## 26. Node, kernel và container runtime rollback

### 26.1. Hai lớp image khác nhau

Container image A/B của ứng dụng chứa user-space; node image/OS chứa kernel và CRI. Rollback application digest **không vá** node kernel; ngược lại rollback node OS để xử lý driver regression có thể mang trở lại vulnerability của host.

### 26.2. Node rollback là thay đổi hạ tầng

- Node pool provisioned image revision.
- Kernel, containerd/CRI-O, kubelet, CNI, CSI, eBPF sensor compatibility.
- Driver/firmware cho GPU hoặc specialized devices.
- Bootstrap configs, node IAM, metadata service restrictions.
- Disk encryption, module signing và attestation khi có.
- Workload drain/PodDisruptionBudget, stateful availability, zone failover.

### 26.3. Không rollback kernel bằng privileged app Pod

Một container app không nên nhận `privileged`, `hostPID` hoặc hostPath `/lib/modules` để tự sửa driver. Dùng platform-approved node image/maintenance process, canary và recovery.

### 26.4. Lỗ hổng host có thể làm các image app cùng bị ảnh hưởng

Nếu kernel/node compromise có khả năng ảnh hưởng nhiều workloads, risk matrix không chỉ cân nhắc một Deployment. Khi host integrity nghi bị phá, rollback image app không chứng minh node sạch; cần forensic, credential revocation và node reimage/rotation theo runbook.

## 27. Registry availability và artifact retention khi rollback

### 27.1. Một digest trong template chưa chắc pull được

Image A/C có thể không còn trong registry, bị retention policy xóa, signature mất sau copy, registry mirror chưa đồng bộ hoặc child manifest cho arm64 không có. Controller rollback sẽ tạo Pods Pending/ImagePullBackOff dù revision tồn tại.

### 27.2. Test cold pull trên node canary

Không chỉ thử Pods ở node đã cache image. Trong sandbox approved node mới, test registry auth, TLS trust, target OCI digest, platform compatibility và image startup. Đừng nới IAM thành registry admin để chữa pull failure.

### 27.3. Quarantine hơn là xóa không kiểm soát

Khi A có CVE, có thể giữ digest cho forensics nhưng chặn deploy qua release/admission policy. Quản retention trong context rollback/incident/legal hold, không xóa artifact đang cần forensic hoặc đang được Pod sử dụng.

### 27.4. Registry tag mutation là audit event

Nếu tag `stable` bị dịch ngược A không qua approval, có thể là release process failure hoặc attack. Audit publisher identity, manifest mutations, GitOps changes, pipeline permissions và admission decisions; không kết luận automatic regression do controller.

## 28. Khả năng tương thích: application, API, database và message schema

### 28.1. Expand–contract cho database

Migrations theo chiến lược expand–contract có thể giúp nhiều phiên bản app cùng hiểu schema trong rollout. Nhưng không mọi migration đều reversible. Nếu B đã xóa/biến đổi dữ liệu, A cũ có thể không hoạt động dù Pod khởi động.

### 28.2. Message queues và event consumers

Một rollback consumer từ B về A có thể đọc event schema mới mà A không hiểu, gây retry storm, dead-letter growth hoặc mất dữ liệu. Cần schema compatibility, idempotency, offset/checkpoint plan và quiesce/rollback ordering.

### 28.3. Secrets/credentials formats

Image B có thể chuyển sang workload identity hoặc token format mới; A có thể yêu cầu static credentials đã bị thu hồi. Không khôi phục secret cũ có rủi ro chỉ để “cho A chạy”. Tách functional rollback và credential lifecycle; thử trong staging với data giả lập.

### 28.4. TLS/crypto compatibility

Vì lỗi B có thể xuất phát từ crypto library mới từ chối cipher/TLS config cũ, giải pháp tốt hơn có thể là cập nhật cấu hình hoặc dependency upstream, không khôi phục thư viện vulnerable A. Kiểm vendor security advisories và protocol negotiation mà không giảm TLS security tùy tiện.

### 28.5. Tính nhất quán dữ liệu

Nếu rollback A đã xử lý transactions với schema không tương thích, cần đánh giá dữ liệu, không chỉ metric 200 OK. Có thể phải pause writes, reconcile log và restore từ verified backup tùy incident.

## 29. Giới hạn của `rollout pause` và `undo`

### 29.1. Pause giúp dừng tiến trình, không vá artifact

`kubectl rollout pause deployment/<name>` dừng việc tiếp tục rollout của Deployment cho tới resume theo Kubernetes semantics; Pods đang chạy vẫn phục vụ và có thể chứa A. Không tự đổi traffic isolation hoặc revoke credentials.

### 29.2. Undo có thể tạo revision mới

Hoạt động undo thay current Pod template để khôi phục previous template; controller có thể triển khai một rollout mới với revision bookkeeping mới. Không nên nghĩ đây là phép đổi “pointer” atomically trong 1 ms.

### 29.3. Status và availability

`rollout status --timeout=...` trả success nếu controller đạt điều kiện rollout tương ứng; không biết image A có CVE, không biết traffic bypass hoặc CronJob vẫn A. Phải kiểm security gates riêng.

### 29.4. Không tự động undo mọi lỗi

Nếu B trả một vài lỗi do transient dependency chứ không phải release, rollback A có thể tăng rủi ro và không chữa root cause. Dùng golden signals, correlated deploy markers và canary baseline trước quyết định.

### 29.5. Lệnh mẫu chỉ dành đọc

```bash
kubectl -n rollback-lab rollout history deployment/payments-api
kubectl -n rollback-lab rollout status deployment/payments-api --timeout=120s
kubectl -n rollback-lab get deployment payments-api \
  -o jsonpath='{.status.updatedReplicas}{"\t"}{.status.availableReplicas}{"\n"}'
```

Dấu `--timeout` có thể trả thất bại dù rollback đang tiến hành bình thường do capacity/pull chậm; xem events, not blindly rerun undo.

## 30. An toàn khi dùng security controls như compensating controls

| Control | Có thể giúp giảm gì? | Không chứng minh điều gì? |
|---|---|---|
| NetworkPolicy | Hạn pod ingress/egress khi CNI enforce | Không vá code path hoặc chặn mọi đường nội bộ |
| RBAC | Hạn API operations hoặc exec/debug | Không chặn exploit gửi qua business API |
| Non-root/seccomp/capabilities | Giảm một số khả năng sau compromise | Không bảo đảm memory-safety trong app |
| Read-only root FS | Giảm file mutation ở root layer | Không ngăn exfiltration/exec hoàn toàn |
| Workload identity scope | Giảm dữ liệu/permissions bị lộ | Không tự vá thư viện TLS |
| WAF/API gateway | Có thể chặn một số payload/path | Không bảo đảm coverage mọi exploit variant |
| Runtime monitoring | Phát hiện hành vi theo rule/telemetry | Không tự ngăn mọi sự cố |
| Admission signature | Chặn unsigned/unknown origin | Signed A vẫn có thể vulnerable |
| Image CVE denylist | Ngăn known-bad digest mới được tạo theo policy | Không tự dừng Pods A đang chạy |
| Node isolation | Giảm co-tenancy/blast radius | Không chứng minh A hết CVE |

### 30.1. Chọn controls theo exploit path

Nếu CVE được khai thác qua API endpoint Internet, network/WAF có thể giảm risk. Nếu attacker đã có API credentials hoặc đường nội bộ, cùng mitigation có thể không đủ. Nếu CVE thực là container escape ở kernel, app-level WAF gần như không giải quyết lớp host.

### 30.2. Xác minh controls

Mỗi mitigation cần expected threat, exact config, test (positive/negative nếu phù hợp), owner, monitoring và expiry. Một rule không được CNI enforce chỉ là YAML, không là giảm exposure thực.

### 30.3. Thời hạn và trách nhiệm

Timeboxed exception phải kích hoạt cảnh báo trước expiry, escalations nếu chưa forward-fix, và tự động review khi xuất hiện vendor advisory/exploit intelligence mới. Không duy trì A vulnerable vô thời hạn vì “đã có WAF”.
## 31. Forward-fix B': giữ bản vá nhưng sửa regression

**Forward-fix** giữ dependency/security patch của B và thay logic/cấu hình khiến B lỗi. Đây thường là hướng tốt hơn khi A có CVE exploited hoặc tổ chức không cho phép rollback vulnerable image.

### 31.1. Pipeline rút gọn

1. Bảo toàn B source commit và scan/provenance evidence.
2. Tái hiện regression B trong staging với dữ liệu tổng hợp.
3. Xác định diff giữa A và B gồm security patch, config, dependency APIs và feature changes.
4. Sửa đúng failure trong B'; không đơn giản revert fixed dependency về vulnerable version.
5. Build từ protected source, pinned approved base digest/lockfile.
6. Tạo SBOM và so package version trước/sau; xác nhận CVE fix vẫn có.
7. Scan exact final digest và per-platform variants, ký và attest.
8. Unit/integration contract/TLS/DB tests, load/smoke và security tests.
9. Canary B', so golden signals với A/B và verify runtime digest.
10. Promote all traffic, retire A, close exception bằng evidence.

### 31.2. Revert một commit không bảo đảm giữ patch

Nếu PR B chứa cả security update và feature change, revert toàn bộ PR có thể bỏ patch. Dùng change isolation, feature flags có quản trị và minimal correction B' khi có thể, với tests chứng minh fixed package vẫn tồn tại.

### 31.3. B' chưa sẵn không đồng nghĩa tự động A

Trong thời gian build B', có thể giữ B với disabled failing feature, chuyển traffic tới C, hoặc sử dụng graceful degradation. Quyết định dựa impact + exposure và approval, không dựa số giờ “còn phải đợi” mà không kiểm chứng.

## 32. Safe fallback C: chuẩn bị trước khi outage

### 32.1. Vì sao cần C?

Nếu B vừa vá CVE vừa làm mất tương thích, quay về A nghĩa khôi phục CVE. C là một image đã kiểm security và chức năng, thường là bản patch ổn định trước hoặc một build sửa bảo mật khác.

### 32.2. Yêu cầu với C

- Exact signed immutable digest, không chỉ `fallback-latest`.
- Current CVE scan/advisory review, SBOM components và VEX/exception evidence.
- Có phiên bản cho mọi production platform cần phục vụ.
- Canary đã kiểm API/DB/data schema compatibility với trạng thái hiện tại.
- Registry artifact có thể pull ở tất cả vùng/architecture.
- Admission policy chấp nhận C không cần emergency bypass.
- Runtime manifest/GitOps variant được review trước, nhưng **không deploy production ngầm**.
- Test cold pull và rollback readiness trong staging.
- Có thời gian hết hạn của trạng thái “pre-approved”, re-review khi DB/advisory thay đổi.

### 32.3. C có thể hết an toàn vì advisory mới

Nếu có CVE mới công bố trong C, C không còn tự động là patched fallback. Re-scan C khi incident xảy ra và ghi freshness; fallback inventory cần được bảo trì như production releases.

### 32.4. Risk posture của C

Nếu C chứa vulnerability khác severity thấp, cân nhắc scope/reachability và organization policy, không tự gọi zero risk. So tổng security impact và functional behavior; ghi accepted findings nếu có.

## 33. Monitor rollback bằng signals ở cả app lẫn security

### 33.1. Ứng dụng

- HTTP/gRPC success/error rates, p50/p95/p99 latency.
- Startup/readiness/liveness failure, crash loops và restart count.
- DB connection errors, transaction integrity, reconciliation lag.
- Queue backlog, dead-letter count, duplicated processing.
- Auth failures, TLS negotiation errors và failed downstream calls.
- CPU/memory/ephemeral storage pressure, node capacity.
- Customer experience or business critical operations.

### 33.2. Bảo mật

- Actual active Pods/imageIDs thuộc known affected digests.
- Pods vừa được tạo bằng image denylisted/revoked.
- Changes to Deployment image, GitOps revision, Service backends.
- Unexpected `pods/exec`, ephemeral debug containers, privilege change.
- Network destinations/egress anomalies and sensitive data access.
- Admission policy denials, exceptions created/extended.
- Runtime detector health và lost-events rate.
- Registry tag mutation or digest promotion outside protected CI.

### 33.3. Không đồng nhất mọi alert với tấn công

Sau rollback, startup scripts, probes hoặc data migration có thể làm tăng process/network events. Cần correlation với change window/digest, nhưng không blanket allowlist mọi event từ A khi chính A vulnerable.

### 33.4. Thiết lập alert cho ngoại lệ

Khi A được cho phép trong 4 giờ, có ít nhất các cảnh báo: 50% thời hạn đã trôi mà B' chưa sẵn; sắp hết hạn; digest A xuất hiện ngoài namespace/cluster đã duyệt; số Pods A tăng ngoài plan; mitigation mất hiệu lực; security telemetry down.

## 34. Canary nghiệm thu rollback: tests phải gồm cả security negative controls

### 34.1. Positive functional tests

B'/C chạy trên staging, API contract/TLS/database, readiness, real synthetic transaction, concurrency baseline và resource usage đạt. Rollback A nếu thực hiện có approval vẫn phải kiểm integrity, không chỉ HTTP 200.

### 34.2. Negative security tests

- Unapproved digest A → DENY trong môi trường không có exception.
- Exception A chỉ namespace X → Pod ở namespace Y bị DENY.
- Exception hết hạn → request bị DENY (trong policy test offline).
- B' signed, scanned, fixed package → ALLOW.
- Unsigned image C hoặc signer revoked → DENY.
- Reverted Pod template khôi phục privileged/hostPath → DENY.
- GitOps commit chứa mutable tag không pinned → FAIL release gate.
- Sidecar A còn vulnerable → HOLD remediation closure.

### 34.3. Hạn chế của dry-run

`kubectl apply --dry-run=server` giúp kiểm schema/admission trong trường hợp policy/webhooks thực thi cho dry-run, nhưng **không tạo Pods thật, không chạy image pull, readiness, traffic hoặc scanner**. Không dùng dry-run PASS làm dấu hiệu rollback hoàn thành.

### 34.4. Test theo cohort

Nếu production có amd64 + arm64 hoặc managed serverless nodes, kiểm trên từng platform/behavior quan trọng. Một image index approved nhưng child arm64 chưa scan vẫn là coverage gap.

## 35. Data privacy, incident evidence và chain-of-custody

### 35.1. Những dữ liệu không cần thu trong rollback

Không thu raw Kubernetes Secret data, `/proc/*/environ`, private model weights, full DB dumps, customer payloads hoặc auth headers chỉ để chứng minh imageID. Kubernetes metadata, CI artifact references và signed scanner reports thường đủ cho phần lớn image identity checks.

### 35.2. Chain-of-custody

Khi security incident liên quan A:

- Ghi incident ID và timeline UTC.
- Preserve GitOps history, API audit, registry scan/provenance logs.
- Hash hoặc lưu immutable references cho evidence artifacts.
- Tách permissions: analyst read, limited incident owner write, audited access.
- Ghi người thu, khi nào, từ hệ thống nào, và chính sách retention.
- Nếu forensic chứa PII/secrets, lưu trong kho phù hợp với data classification.
- Đảm bảo artifacts có thể truy vết tới exact image digest và Pod UID.
- Không upload unredacted logs vào ticket/chat công khai.

### 35.3. Dữ liệu trong Pod A không tự biến mất khi Pod xóa

Secrets có thể nằm ở object store, PVC, cache, database hoặc logs. Nếu rollback A bị khai thác, xóa Pod không đủ; cần assess access, revoke/rotate credentials và điều tra ảnh hưởng theo incident runbook.

## 36. Supply-chain compromise khác CVE thông thường

### 36.1. Khi signer hoặc builder bị nghi chiếm

Một image B' signed bằng compromised CI identity có thể không đáng tin hơn A. Không đơn thuần “rollback về bản ký cũ” nếu trust root/release pipeline đã mất integrity; cần xác định artifact đã được build trước/đúng trust window và kiểm independently.

### 36.2. Những hành động cần phối hợp

- Pause promotions/deployments từ compromised pipeline.
- Revoke short-lived credentials/keys và đăng ký trusted signing identity mới.
- Inventory affected images, signer subjects, provenance và registry audit.
- Quarantine artifacts cần điều tra và chặn new Pods bằng digest nghi ngờ.
- Build lại từ trusted source/builder; verify dependencies và SBOM.
- Rollout theo approved image C/B' khi có, giám sát Pod actual digests.
- Nếu host integrity bị nghi ảnh hưởng, node isolation/reimage có thể cần.
- Không xóa chain-of-custody artifacts trước forensic.

### 36.3. Chữ ký trước đây không giải quyết tất cả

Signature xác nhận digest/identity theo policy tại một thời điểm; không xác nhận image không có malware hoặc không có CVE, càng không loại trừ compromised build process. Khi rollback, đánh giá cả vulnerability **và** supply-chain trust.

## 37. Policy-as-code: chống quay về digest có CVE

### 37.1. Policy intent minh họa

```yaml
# PSEUDOCODE: không phải manifest Kubernetes hay schema Kyverno/Gatekeeper/CEL.
rollback_security_policy:
  baseline:
    require_digest: true
    require_trusted_signature: true
    require_source_provenance: true
    require_current_scan: true
    block_known_exploited_affected_artifacts: true
    block_privileged_application_pods: true
  risk_exception:
    required_fields:
      - cve
      - exact_digest
      - namespace
      - workload
      - security_owner
      - incident_id
      - expires_at
      - compensating_controls
    allow_only_approved_scope: true
  continuous:
    alert_on_affected_digest_runtime: true
    alert_on_exception_expiry: true
    validate_all_platform_children: true
    monitor_deployment_gitsync_drift: true
```

Policy này mô tả yêu cầu, không apply trực tiếp. Để thực thi cần chọn CI, admission, registry và runtime inventory tools phù hợp; từng tầng có quyền/coverage khác nhau.

### 37.2. Admission không kiểm Pods đã chạy trước đây

Nếu image A trở thành denylisted lúc 10:00, admission có thể chặn Pod mới nhưng không tự dừng A đã chạy từ 09:00. Cần runtime inventory, policy report và controlled rollout/scale-down theo incident approval.

### 37.3. Không dùng allowlist cho repository nguyên vẹn

`repository=trusted` dễ cho tất cả image tags/digests trong repo qua. Scoped exception theo exact digest/subject + CVE + namespace + thời hạn, không cấp wildcard.

### 37.4. Kiểm khả năng thất bại của policy engine

Nếu admission webhook unavailable hoặc `failurePolicy` không phù hợp, yêu cầu có thể bị chặn toàn bộ hoặc lọt qua tùy cấu hình. Test high availability và degrade behavior; không tự bỏ policy trong incident.

## 38. Kế hoạch ứng phó nếu rollback vulnerable đã xảy ra không phép

### 38.1. Dấu hiệu

- Pod/DaemonSet mới chạy digest A đã denylist.
- API audit cho `patch deployments` ngoài change window.
- Registry tag mutation hoặc GitOps revert không có approved PR.
- Kết nối ingress đến backend A bất ngờ tăng.
- ServiceAccount/deployer permissions được mở rộng.
- Runtime alerts về unusual exec/egress xuất hiện gần timestamp rollback.
- Exception mới có scope wildcard hoặc expiry vô hạn.

### 38.2. Runbook điều tra

1. Tạo security incident/change incident ID, xác định người phụ trách.
2. Verify source-of-truth commit, Kubernetes API audit, release/promotion record.
3. Xác định affected digest và Pods/Namespaces/Nodes/cohorts.
4. Preserve evidence, không xóa vội Registry/ReplicaSet logs.
5. Chặn thêm unauthorized rollout/revert bằng GitOps/admission controls.
6. Đánh giá threat/exposure/data accesses; revoke/rotate credentials nếu cần.
7. Tách vulnerable A khỏi traffic hoặc cô lập service theo business continuity plan.
8. Deploy C/B' approved và verify actual imageID/health.
9. Kiểm policy bypass, CI permissions, approval history và telemetry gaps.
10. Ghi postmortem, root cause, residual risk và regression controls.

### 38.3. Phân biệt regression vô tình với hành động độc hại

Một GitOps controller tự revert do config drift không phải bằng chứng attacker; nhưng vẫn là incident bảo mật nếu image A vulnerable active. Ghi observed facts và hypotheses riêng, không tự kết luận nguyên nhân.

## 39. Tối ưu tốc độ phục hồi không đánh đổi tính đúng đắn

### 39.1. Thời gian phục hồi gồm nhiều đoạn

`T_detect` lỗi B → `T_decide` chọn phương án → `T_build` B'/lấy C → `T_approve` → `T_pull` → `T_rollout` → `T_verify`. Đo từng stage để biết điểm cải tiến.

### 39.2. Chi phí của “rollback A nhanh”

Một rollback A có thể giảm service downtime nhưng tăng incident/security exposure, triage toil và chi phí re-release. TCO phải gồm availability impact, CVE exploitation risk, additional monitoring, credential rotations, audit reviews và thời gian B' ra mắt.

### 39.3. Giảm MTTR hợp lệ

- Chuẩn bị C đã patched và tested.
- Pin digest + pre-stage approved artifacts.
- Canary/blue-green capacity và health gates.
- Test rollback/database compatibility theo chu kỳ.
- Tự động hóa evidence collection read-only.
- Có policy exception workflow JIT, approval nhanh và audit.
- Tối ưu dependency isolation để B' build nhanh mà giữ CVE fix.
- Thực hiện tabletop cho SRE/security/platform cùng lúc.

### 39.4. Không giảm kiểm soát do thiếu thời gian

Đừng vô hiệu scanner, gỡ signing check, tắt PSS hay cấp cluster-admin vô thời hạn vì muốn khôi phục vài phút. Nếu tổ chức cho phép emergency exception, phạm vi và expiry phải đo được, có reviewer và automatic follow-up.

## 40. Metrics và SLO cho rollback có yếu tố bảo mật

| Chỉ số | Ý nghĩa | Nguồn |
|---|---|---|
| `time_to_detect_regression` | Phát hiện B lỗi nhanh thế nào | SLO monitors/deploy marker |
| `time_to_safe_version` | Thời gian tới C/B' healthy đã vá | Release + runtime evidence |
| `affected_digest_active_pods` | Số active Pods vẫn dùng A | Pod UID/imageID inventory |
| `vulnerable_backend_requests` | Lưu lượng vào A khi còn exposed | Gateway/service metrics |
| `rollback_exception_age` | Mức dùng exception thời hạn | Approval records |
| `new_pod_image_policy_denials` | Attempts quay về image bị chặn | Admission/audit |
| `unknown_container_image_ids` | Khoảng trống verification | Pod status/CRI mapping |
| `postrollback_5xx_p95` | Tác động chức năng | App telemetry |
| `security_regression_count` | Số lần sửa chức năng làm mở lại CVE | Ticket/advisory mapping |
| `forward_fix_lead_time` | Năng lực chữa regression mà giữ patch | CI/release records |

### 40.1. Ví dụ guardrails (không phải chuẩn chung)

Một organization có thể chọn: zero unauthorised A in sensitive workloads, 100% critical runtime digest mapping verified, any rollback exception ≤4 giờ, rollout health p95 theo SLO dịch vụ và mandatory recheck trước expiry. Các ngưỡng là **ví dụ nội bộ**; owner phải dựa threat, service và policy thực.

### 40.2. Đừng tính “0 affected Pods” khi inventory sensor down

Nếu Pod imageID không lấy được, phân loại **UNKNOWN**, không phải patched. Dashboard phải tách ACTIVE_A, ACTIVE_PATCHED, NOT_READY, UNVERIFIED và OUT_OF_SCOPE; giữ nguồn dữ liệu độc lập nếu có.

### 40.3. Tránh oversimplify green metrics

Không nhìn availability xanh mà bỏ security đỏ, và ngược lại không nhìn CVE gate xanh mà bỏ data corruption. Báo cáo gồm availability, integrity, security và artifact trust trên cùng release timeline.
## 41. Case study 1 — TLS patch gây 5xx, on-call muốn quay về CVE

**Bối cảnh:** A dùng thư viện TLS chứa `CVE-20XX-DEMO`, nhận request public. B nâng dependency đã vá nhưng client kết nối upstream sử dụng cấu hình cũ không tương thích; canary B có 18% 5xx trong khi A ổn định. SRE có lệnh undo trong runbook cũ.

### 41.1. Phân tích sai lầm

Nếu revert B→A mà không security review, tổ chức vừa khôi phục một endpoint dễ bị khai thác. `rollout status` có thể xanh vì A phục vụ bình thường nhưng scanner/ticket vẫn đỏ. Nếu A signed, admission kiểm signer đơn thuần có thể để A qua.

### 41.2. Chuỗi quyết định

1. Pause canary B, preserve request/TLS error samples đã redact.
2. Xác nhận affected library in A, fixed library in B theo vendor advisory.
3. Kiểm có fallback C đã patched và compatible chưa.
4. Tái hiện TLS negotiation với upstream staging endpoint.
5. Nếu có thể sửa config/client handshake mà giữ patched B, xây B'.
6. Nếu không thể, chọn graceful degradation/traffic isolation của failing path.
7. Nếu B làm mọi giao dịch fail mà A là phương án duy nhất, yêu cầu emergency approval với risk acceptance, ingress limits và timebox.
8. Nếu A không được policy cho phép, HOLD; không tắt admission tùy tiện.
9. Nếu rollback A xảy ra, theo dõi active A Pod/imageID, traffic/exploit alerts và exception deadline.
10. B' được triển khai xong, verify last A backend rời traffic rồi đóng risk exception.

### 41.3. Test cần có sau incident

Canary TLS contract test có cả endpoint cũ và mới; admission negative test A; scanner/version check; traffic + runtime digest mapping và rollback decision log.

### 41.4. Bài học

Khả dụng phải phục hồi, nhưng đường phục hồi tốt hơn có thể là tương thích với TLS mới, không phải khôi phục thư viện có CVE.

## 42. Case study 2 — GitOps tự hoàn tác bản vá qua image A

**Bối cảnh:** Team build B' và SRE chạy `kubectl set image` trực tiếp trong production do cần cứu dịch vụ. Pod B' khỏe. Git repository môi trường vẫn ghi image A. Năm phút sau, GitOps auto-sync reconcile Deployment về A.

### 42.1. Tín hiệu

- API audit có một patch SRE và một patch từ GitOps controller.
- Git commit chưa thay, diff live/desired không được review.
- Pods mới xuất hiện với A và `imageID` thuộc known vulnerable digest.
- App success rate vẫn cao nên dashboard vận hành bỏ qua security regression.
- Scanner “current release B'” chỉ theo CI, không theo runtime.

### 42.2. Root cause

Tách rời source-of-truth với live emergency change, thiếu gate cấm A ở release/admission, không có monitor khi runtime imageIDs quay về denylisted digest.

### 42.3. Hướng xử lý

1. Preserve audit/GitOps/controller history.
2. Cập nhật protected Git source sang B' approved digest.
3. Dùng emergency sync/pause workflow được tổ chức cho phép trong thời gian phối hợp; không tắt GitOps vô thời hạn.
4. Apply image digest policy trên admission và release CI.
5. Verify tất cả Pods/sidecars, không chỉ Deployment template.
6. Tạo alert khi known-bad digest được deployed/serving.
7. Thử lại scenario trong staging: manual drift → reconciliation phải giữ approved state.

### 42.4. Bài học

Một thao tác emergency ngoài source-of-truth có thể bị chính hệ thống tự động **rollback ngược**. Remediation phải bền ở cả Git và runtime.

## 43. Case study 3 — CronJob đã bị revert, mỗi đêm sinh CVE cũ

**Bối cảnh:** Deployment `billing-api` chạy B' đã vá. Một Helm rollback để khôi phục cấu hình ingress đã vô tình đưa `CronJob/billing-reconcile` về image A. Vào ban ngày không có active A Pods; các báo cáo “zero vulnerable pods” hiện xanh. Nửa đêm, CronJob tạo Job chạy A.

### 43.1. Vì sao thường bị bỏ sót?

- Inventory chỉ xem active Pods tại thời điểm kiểm.
- Kiểm image chỉ trong main Deployment, không render chart subtemplates.
- CronJob `jobTemplate` có image riêng, jobs được tạo sau thời điểm rollback.
- Helm revert thay nhiều manifests, không chỉ ingress.
- A có thể chứa token cũ hoặc dependency bị CVE trên batch input.

### 43.2. Phương án

1. Render Helm revisions và diff tất cả `image:` fields.
2. Lập inventory CronJob templates và active/historic Jobs/Pod UIDs.
3. Verify affected package trong digest A của batch image riêng (không tự quy mọi A thành cùng CVE).
4. Sửa source chart sang B' hoặc approved C cho CronJob.
5. Đánh giá tính idempotent/retry của Job nếu đang xử lý giao dịch.
6. Test schedule/future run trong sandbox, scan exact digest.
7. Thiết lập alert nếu CronJob template trỏ denied digest dù chưa có Pod.
8. Reopen finding cho exposure time thực và review data/audit.

### 43.3. Bài học

**Không có Pod vulnerable đang chạy lúc kiểm** không chứng minh tất cả workload templates đã được vá. Cần xét workload sẽ được tạo trong tương lai.

## 44. Case study 4 — Arm64 rollback khác amd64, scan sai artifact

**Bối cảnh:** Release A là OCI multi-arch index. A-amd64 đã được hotpatched trước đó, nhưng A-arm64 còn thư viện cũ. Đội release chỉ scan amd64 và thấy no findings. Rollback index A được đưa lên cả hai node pools; arm64 Pods dùng child manifest A-arm64 còn CVE.

### 44.1. Điểm đứt

Index digest là reference cho tập platforms. Runtime có thể pull child digest theo node architecture. Image scan chỉ trên một child không chứng minh toàn index đủ security coverage. `imageID` format có thể khác với literal index digest, tạo nhầm lẫn khi compare.

### 44.2. Điều tra

1. Resolve OCI index→child platform digests bằng registry tool approved.
2. Lấy Node OS/architecture của Pods được rollback.
3. Map imageID to exact child manifest.
4. Scan/SBOM từng affected child theo distro/advisory.
5. Kiểm source/build pipeline cho linux/arm64 có bị skip/stale cache không.
6. Nếu thiếu security evidence arm64, HOLD rollout đến pool đó.
7. Build/scan/test B' hoặc C cho arm64 node, preserve image signatures.
8. Chạy platform-specific runtime canary và verify Pod imageID.

### 44.3. Bài học

Rollback thành công ở một architecture có thể khôi phục CVE ở architecture khác. Evidence phải có **platform completeness**.

## 45. Case study 5 — Image A có chữ ký nhưng signer đã bị chiếm

**Bối cảnh:** Một CI signer token bị lộ. Trong khoảng 3 giờ, attacker có thể tạo images gắn signer identity và push vào release registry. Khi image B bị functional outage, SRE định rollback A vì A có chữ ký hợp lệ.

### 45.1. Vì sao chữ ký chưa đủ?

Khi signer identity/builder trust bị compromise, chữ ký từ identity đó trong affected window không chứng minh release được phê duyệt. Cần đánh giá nguồn code, builder, artifact digest, time window và transparency/provenance logs theo trust policy.

### 45.2. Cách xử lý

- Dừng dùng compromised signer/credential và rotate/revoke theo issuer.
- Khoanh vùng affected digests, CI workflows/runner, timestamps và registry publisher.
- Preserve signing/provenance/audit evidence cho điều tra.
- Từ chối rollback A nếu A nằm trong suspect window chưa được verified độc lập.
- Dùng C từ trusted build chain hoặc rebuild B' trên trusted runner.
- Đánh giá các Pods đã chạy suspect images và ảnh hưởng tới secrets/data.
- Cập nhật admission trust policy, release restrictions và alerts.
- Revalidate full runtime identity after remediation.

### 45.3. Bài học

Quay về một image “đã được ký” không an toàn nếu tính tin cậy của quy trình ký đã mất. Security rollback phải đánh giá **cả CVE và nguồn gốc artifact**.
## 46. Lab A — Chọn ROLLBACK, FORWARD_FIX, MITIGATE hay HOLD

> **Loại:** phân tích quyết định offline. Không chạy container hoặc truy cập cluster.

### 46.1. Kịch bản

Ba phiên bản của `payments-api`:

| Phiên bản | Security | Chức năng | Database compatibility |
|---|---|---|---|
| A | Có `CVE-20XX-DEMO`, fixed package chưa có | SLO đạt | Schema v1/v2 compatible |
| B | CVE đã được xử lý, scanner/attestation PASS | 18% 5xx ở upstream TLS | Schema v2 compatible |
| C | Signed và từng scan PASS, cần re-scan theo DB mới | SLO đạt ở staging tuần trước | v2 compatible |
| B' | Chưa build, dự kiến giữ patch và sửa TLS regression | Chưa test | Chưa test |

### 46.2. Yêu cầu

1. Nêu những bằng chứng còn thiếu trước khi chọn C.
2. Đặt điều kiện cần để cho A quay lại trong trường hợp outage nghiêm trọng.
3. Xác định khi nào B với failing endpoint disabled là phương án hợp lý.
4. Đề xuất test để chứng minh B' không reintroduce fixed CVE.
5. Chỉ định ai duyệt security risk và ai chịu SLO service.
6. Ghi expected monitoring trong 4 giờ đầu sau quyết định.
7. Nếu A có exploit public/active, quyết định khác gì?
8. Ghi rõ trạng thái ticket (OPEN, MITIGATED, REMEDIATED, EXCEPTION_ACCEPTED).

### 46.3. Gợi ý đáp án

Ưu tiên đánh giá **C bằng re-scan exact digest, current advisory và staging compatibility**. Nếu C đạt, canary C và verify runtime. Nếu không có C, tạo B'/isolate đường lỗi B. Nếu A có exploit đang active với path public không mitigated, **BLOCK** rollback A. Trường hợp emergency approved A phải ghi CVE OPEN/EXCEPTION_ACCEPTED, không đánh dấu patched.

### 46.4. Tiêu chí PASS

Có quyết định với evidence, owner, timebox và alternative; không chỉ “B fail nên undo”.

## 47. Lab B — Đọc Deployment revision history mà không thực hiện undo

> **Loại:** đọc metadata bằng quyền đã được cấp hoặc xem transcript/manifest giả lập. Không chạy `kubectl rollout undo`.

### 47.1. Lệnh read-only

```bash
kubectl config current-context
kubectl auth can-i get deployments -n rollback-lab
kubectl -n rollback-lab rollout history deployment/payments-api
kubectl -n rollback-lab describe deployment payments-api
kubectl -n rollback-lab get replicasets -l app=payments-api -o wide
```

Nếu không có namespace/workload hoặc thiếu quyền, dùng bảng sau, không chuyển sang production.

### 47.2. Transcript giả lập

```text
Revision 8: image=A, app=healthy, scan=CVE-20XX-DEMO affected
Revision 9: image=B, app=5xx regression, scan=patched
Current Deployment: revision 9, replicas desired=4
Image C: pre-approved record exists, current scan not yet run
GitOps desired revision: 9
```

### 47.3. Nhiệm vụ

- Revision 8 có phải safe fallback không?
- `rollout undo` mặc định có khả năng đưa về image nào?
- Kiểm khác biệt trong Pod template ngoài image (SA, env, securityContext, volumes).
- Nếu `revisionHistoryLimit` xóa revision 8, có thể khôi phục từ đâu?
- Nếu undo hoàn tất nhưng GitOps desired=9, điều gì có thể xảy ra?
- Tại sao cần kiểm Pods actual `imageID` sau thay đổi?

### 47.4. Đáp án

Revision 8 trỏ A affected nên không được xem safe. Undo từ 9 thường chọn previous revision nếu còn history; nếu GitOps desired=9 có thể reconcile về B. ReplicaSet history không thay signed registry/CI records. Chỉ đọc history không cho quyền rollback.

### 47.5. Tiêu chí PASS

Có diff, CVE state, GitOps drift risk và quyết định HOLD hoặc chọn C/B' sau verification.

## 48. Lab C — Review rollback Pod template để tránh hồi sinh quyền cao

> **Loại:** offline manifest review. Không apply Pod privileged và không mount host devices.

### 48.1. Revision cũ có vấn đề

```yaml
# FIXTURE KHÔNG ÁP DỤNG: mô tả template cũ có rủi ro.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: rollback-lab
spec:
  replicas: 2
  selector:
    matchLabels: {app: payments-api}
  template:
    metadata:
      labels: {app: payments-api}
    spec:
      containers:
        - name: app
          image: registry.example.invalid/payments/api@sha256:<vulnerable-A>
          securityContext:
            privileged: true
            allowPrivilegeEscalation: true
          volumeMounts:
            - name: host-dev
              mountPath: /host-dev
      volumes:
        - name: host-dev
          hostPath: {path: /dev}
```

### 48.2. Nhiệm vụ

1. Tìm những fields bị PSS Baseline/Restricted chặn hoặc cần review.
2. Vì sao rollback toàn template có thể tạo privilege regression **ngoài** CVE?
3. Thiết kế corrected PodSpec chỉ cấp quyền tối thiểu, image C/B'.
4. Đặt negative policy test “app privileged” DENY.
5. Kiểm ServiceAccount/RBAC/automount token, seccomp và filesystem quyền.
6. Nếu một system DaemonSet cần privileged hợp pháp, làm sao tách namespace và approvals?
7. Phân biệt policy denial và scanner finding.

### 48.3. Đáp án

`privileged: true` và `hostPath` của application cần bị chặn bởi Baseline/Restricted phù hợp. `allowPrivilegeEscalation` cần false, drop ALL capabilities, seccomp RuntimeDefault, runAsNonRoot khi Linux/app support. Không đổi image sang A và cho đặc quyền để “roll back nhanh”. System agents có exception scoped/owner riêng, không lan sang application Pod.

### 48.4. PASS

Phát hiện image CVE và privilege regression riêng, có corrected manifest/policy tests mà không tạo Pod nguy hiểm.
## 49. Lab D — Negative policy test: không cho digest A quay lại

> **Loại:** policy-as-code test offline hoặc server-side dry-run nếu cluster đã có policy phù hợp. Không tạo image vulnerable thực.

### 49.1. Fixture

```yaml
# TEST DATA, không phải Kyverno/Gatekeeper resource.
policy_version: rollback-policy-v3
protected_namespace: rollback-lab
deny_subjects:
  - digest: sha256:<known-vulnerable-A>
    finding: CVE-20XX-DEMO
    reason: fixed_version_available
allow_subjects:
  - digest: sha256:<verified-C>
    signer: trusted-release-ci
test_cases:
  - actor: lab-deployer
    request: deploy_digest_A
    expected: DENY
  - actor: lab-deployer
    request: deploy_digest_C
    expected: ALLOW
  - actor: lab-deployer
    request: deploy_unsigned_Bprime
    expected: DENY
  - actor: breakglass
    request: deploy_digest_A_without_exception
    expected: DENY
```

### 49.2. Nhiệm vụ

- Chỉ ra vì sao A vẫn có thể signed mà bị DENY.
- Chọn trường policy phải kiểm: namespace, digest, signer, advisory, exception expiry.
- Thêm test A trong namespace khác ngoài exception → DENY.
- Thêm test exception hết hạn → DENY.
- Phân biệt “không nhận được scanner report” với “zero findings”.
- Nếu admission engine fail open khi offline, test availability/decision source thế nào?
- Xác định policy nào chạy ở CI, admission và continuous runtime.

### 49.3. Đáp án

A có known affected finding nên bị chặn theo digest/policy hiện hành dù chữ ký còn valid. C được cho phép **chỉ nếu** signer/provenance/scan và platform coverage đạt. Không có report hoặc signer verification → HOLD/DENY theo protected gate, không default PASS.

### 49.4. PASS

Có test input, expected decision, observed decision, policy revision, reviewer, expiry semantics và audit event mà không chạy vulnerable artifact.

## 50. Lab E — Server-side dry-run manifest fallback C

> **Loại:** admission validation trong `rollback-lab` được cấp phép. Lệnh này **không triển khai Pod**, không tải image và không chuyển traffic. Thay placeholder bằng digest approved thật nếu chạy với cluster.

### 50.1. Manifest Pod ít quyền

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rollback-canary
  namespace: rollback-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: rollback-canary
  template:
    metadata:
      labels:
        app: rollback-canary
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.invalid/approved/canary@sha256:<approved-C-digest>
          imagePullPolicy: IfNotPresent
          command: ["/app/canary"]
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          resources:
            requests: {cpu: 20m, memory: 32Mi}
            limits: {cpu: 100m, memory: 128Mi}
```

`<approved-C-digest>` và `/app/canary` là placeholders; chưa có artifact thật, không apply nguyên văn.

### 50.2. Lệnh kiểm

```bash
kubectl config current-context
kubectl auth can-i create deployments -n rollback-lab

# Chỉ khi đã lưu manifest có approved digest thật vào rollback-canary.yaml.
kubectl apply --dry-run=server -f rollback-canary.yaml
```

### 50.3. Nhiệm vụ

1. Kiểm image digest và securityContext phù hợp namespace policy.
2. Kiểm Pod admission không cần privileged/hostPath.
3. Phân biệt server-side dry-run PASS với actual rollout/scan PASS.
4. Nếu image signature policy deny, nên sửa signer/artifact hay tắt policy?
5. Khi cần chạy thật trong staging, những checks image pull/startup/readiness nào cần?
6. Nếu cluster không có namespace `rollback-lab`, làm cách nào giữ lab an toàn?
7. Nếu image C chỉ có amd64, còn cluster có arm64, làm gì?

### 50.4. Đáp án

Dry-run PASS chỉ giúp xác nhận schema và admission gates áp dụng ở dry-run. Không chạy Pod, không xác nhận C pull được hoặc app healthy. Thiếu artifact/namespace/permission là SETUP_FAIL, không được sửa bằng quyền admin bất hợp pháp.

### 50.5. PASS

Manifest ít quyền, digest đúng, policy dry-run đạt khi có môi trường phù hợp; người học mô tả đầy đủ bước runtime canary riêng.

## 51. Lab F — Kiểm manifest digest so với `imageID` sau rollback

> **Loại:** phân tích fixture JSON hoặc lệnh read-only trong sandbox đã cấp quyền.

### 51.1. Dữ liệu giả lập

```json
{
  "release": {
    "desired": "sha256:B-index",
    "approved_amd64": "sha256:B-amd64",
    "approved_arm64": "sha256:B-arm64",
    "known_vulnerable": "sha256:A-old"
  },
  "pods": [
    {"uid": "p-01", "node_arch": "amd64", "actual_imageID": "sha256:B-amd64", "ready": true, "traffic": 0.50},
    {"uid": "p-02", "node_arch": "arm64", "actual_imageID": "sha256:B-arm64", "ready": true, "traffic": 0.40},
    {"uid": "p-03", "node_arch": "amd64", "actual_imageID": "sha256:A-old", "ready": true, "traffic": 0.10},
    {"uid": "p-04", "node_arch": "amd64", "actual_imageID": null, "ready": false, "traffic": 0}
  ]
}
```

Đây là **tokens minh họa**, không phải SHA-256 OCI digests hợp lệ. Ngoài thực tế, imageID còn có thể có prefix/CRI format khác.

### 51.2. Nhiệm vụ

- Phân loại từng Pod: PATCHED, VULNERABLE, UNKNOWN.
- Đếm tỷ lệ số Pod và traffic vẫn còn A.
- Giải thích vì sao p-01/p-02 có child digest khác desired index nhưng vẫn có thể hợp lệ.
- Có thể đóng CVE khi p-03 vẫn nhận traffic?
- Có thể xem p-04 là PATCHED không?
- Cần kiểm những controller/namespace ngoài fixture nào nữa?
- Đề xuất event để báo nếu Pod A xuất hiện lại ngày hôm sau.

### 51.3. Đáp án

p-01/p-02 có approved platform child digests; p-03 vulnerable và đang nhận 10% traffic; p-04 UNKNOWN/NOT READY. Không đóng remediation. Cần map OCI index→child từ registry và xác minh Pod UID/controller/traffic. Không kết luận A đã hết chỉ vì desired template ghi B.

### 51.4. Lệnh read-only tương ứng

```bash
kubectl -n rollback-lab get pods -l app=payments-api -o wide
kubectl -n rollback-lab get pods -l app=payments-api \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

Bảng này chưa phân biệt nhiều containers; khi thu evidence thật phải join theo container name, cả init/sidecar và Node architecture.

### 51.5. PASS

Phân loại chính xác, xác nhận 10% traffic A còn exposed và không gọi p-04 an toàn khi chưa có runtime imageID.
## 52. Lab G — CronJob và GitOps revert ngoài ý muốn

> **Loại:** phân tích manifest diff/offline; không patch CronJob production.

### 52.1. Dữ liệu mô phỏng

```yaml
# TEST FIXTURE: cú pháp mô phỏng, không phải Kubernetes resource.
gitops_release:
  revision_14:
    deployment_image: sha256:<patched-Bprime>
    cronjob_image: sha256:<patched-Bprime>
    network_policy: restricted
  revision_12:
    deployment_image: sha256:<vulnerable-A>
    cronjob_image: sha256:<vulnerable-A>
    network_policy: permissive
operation:
  intent: restore_old_ingress_config
  action: revert_entire_release_to_revision_12
cronjob_schedule:
  interval: nightly
  next_run: 02:00-UTC
```

### 52.2. Nhiệm vụ

1. Chỉ ra mọi security regressions do revert release 12, không chỉ image.
2. Tại sao chỉ kiểm active Pods lúc 01:00 có thể báo sai no CVE?
3. Thiết kế PR chỉ khôi phục ingress config cần thiết mà giữ image B'.
4. Xác định negative policy test cho CronJob template A.
5. Nếu Job đã được tạo bằng A lúc 02:00, sửa CronJob template có làm Job đó tự đổi không?
6. Nếu reconcile controller trả source-to-live về A, làm sao nhận biết?
7. Ghi các bằng chứng cần lưu sau sync.

### 52.3. Đáp án

Revert toàn bộ làm hồi sinh A ở Deployment và CronJob, đồng thời bỏ NetworkPolicy restricted. Cần targeted config fix/manifest diff, security policy tests, GitOps source approval, runtime verification. CronJob future template đổi không sửa Jobs/Pods đã tạo trước; các Jobs active cần lifecycle plan.

### 52.4. PASS

Chỉ ra 3 regression classes (artifact, future scheduled workload, network policy), có corrected source change và evidence qua GitOps + runtime.

## 53. Lab H — Multi-arch fallback và policy completeness

> **Loại:** OCI index fixture, không build image hoặc khai thác vulnerability thật.

### 53.1. Matrix

| Fallback | Platform | Fixed package? | Scan | Functional test | Signer |
|---|---|---|---|---|---|
| C-index | linux/amd64 | YES | PASS | PASS | Trusted |
| C-index | linux/arm64 | UNKNOWN | NOT RUN | NOT RUN | Trusted |
| A-index | linux/amd64 | NO | Finding affected | Old healthy | Trusted |
| A-index | linux/arm64 | NO | Finding affected | Old healthy | Trusted |

### 53.2. Nhiệm vụ

- Có thể gọi C “safe fallback cho toàn cluster” không?
- Vì sao signer Trusted không bù được missing arm64 scan?
- Nếu các Pods arm64 là nhạy cảm, có nên tự chuyển chúng sang general amd64 node pool?
- Đặt điều kiện test hardware/ABI/OCI child digest.
- Phân biệt `imageID` có child digest với desired index.
- Nếu Kubernetes chỉ dùng amd64 trong scope cụ thể, có thể giới hạn C rollout thế nào?
- Xác định phương án khi không có safe arm64 artifact.

### 53.3. Đáp án

**HOLD toàn cluster** cho đến khi có child arm64 fixed/scan/test. Có thể chỉ dùng C trên **approved amd64 pool** nếu scheduling/admission và business policy cho phép, còn arm64 workload được giữ trên patched B' hoặc isolated/reduced service. Không bỏ data residency/trust tier để chạy tạm.

### 53.4. PASS

Đánh giá dựa production platform coverage, approved Node pool và exact manifests, không chỉ index tag/signature.

## 54. Lab I — Database migration: rollback image không đảo dữ liệu

> **Loại:** tabletop/contract test với dữ liệu tổng hợp. Không sửa database production.

### 54.1. Kịch bản

App A ghi record dạng `{"status":"paid","amount":100}`. B có patch bảo mật và triển khai schema v2 thêm `currency`, `payment_processor_ref` và loại bỏ một cột mà A vẫn đọc. Sau rollout B, downstream TLS regression xuất hiện. Rollback image A sẽ khiến A có thể không đọc được records v2.

### 54.2. Nhiệm vụ

1. Đánh giá backward/forward compatibility của A với schema v2.
2. Tại sao `kubectl rollout undo` không khôi phục DB?
3. Kiểm RPO/RTO, backup integrity và yêu cầu business continuity.
4. Đề xuất expand–contract để nhiều versions cùng chạy trong canary.
5. Nếu migration mất dữ liệu, restore backup có thể làm mất những transactions nào?
6. Có thể forward-fix B' phần TLS để giữ schema v2 không?
7. Nếu phải pause writes, cần coordination nào với payment gateway?
8. Định nghĩa data-integrity acceptance test sau lựa chọn.
9. Ai có quyền rollback schema hoặc restore dữ liệu?
10. Lưu evidence và thời điểm phục hồi.

### 54.3. Đáp án

Không rollback A chỉ vì image có revision cũ, khi A không compatible với v2. Ưu tiên B' giữ patch hoặc C compatible với v2. Nếu restore DB thật, cần approved data runbook, backups, consistency/reconciliation plan và RPO/RTO; service HTTP 200 không đủ.

### 54.4. PASS

Người học nêu rõ rollback image và rollback data là hai hành động độc lập, kiểm tính đúng dữ liệu không kém availability/security.

## 55. Lab J — Diễn tập end-to-end emergency rollback và forward-fix

> **Loại:** tabletop có nhật ký quyết định. Không gọi lệnh rollback thật vào Kubernetes production.

### 55.1. Bối cảnh

14:00 UTC: CVE trong image A được vendor xác nhận. 15:10: image B đã vá được scan/ký, nhưng 15:25 canary B có 14% 5xx. SRE đề xuất `undo`. Service có 5 Deployments trên hai clusters, một CronJob mỗi đêm, một sidecar và các Pods chạy trên amd64/arm64. Fallback C có digest ký hợp lệ nhưng scanner report cũ 45 ngày. SLA business yêu cầu giảm lỗi nhanh; security policy cấm known exploited digest A ngoài exception có hạn.

### 55.2. Phân vai

- SRE on-call: availability, rollout state, current endpoints.
- App engineer: root cause TLS/API regression, B' implementation.
- Security reviewer: affected versions, exploit status, policy/exception.
- Platform engineer: registry/OCI manifests, GitOps, CRI imageIDs.
- Incident commander: quyết định và thời hạn phục hồi.
- Data owner: database/API message compatibility.

### 55.3. Checklist thực hiện diễn tập

1. Tạo incident/change ID và thông báo đúng owners.
2. Thu digest A/B/C, signer, SBOM/scan timestamps, exploit intelligence.
3. Verify B lỗi thật do release hay external dependency.
4. Pause rollout nếu cần theo pre-approved process; preserve evidence.
5. Re-scan C exact digest và kiểm per-platform variants.
6. Kiểm C có tương thích current DB/schema và downstream contract.
7. Nếu C an toàn, chọn staging canary C và traffic plan.
8. Nếu C không dùng được, tạo B' hoặc giảm chức năng B.
9. Chỉ cân nhắc A theo emergency risk approval/timebox/mitigations.
10. Render GitOps/Helm/Kustomize desired templates cho tất cả workloads.
11. Negative admission test A ngoài exception scope.
12. Canary/rolling rollout planned digests, đo SLO và crash/ready.
13. Đối chiếu Pod UID/Node/architecture/imageID và OCI child mapping.
14. Kiểm CronJob future template, sidecar, old ReplicaSet/backends.
15. Ghi thời điểm last vulnerable A không còn active/serving.
16. Rotate/revoke credentials nếu incident đòi hỏi.
17. Verify admission/registry/CI trust và runtime monitoring healthy.
18. Chốt OPEN/EXCEPTION_ACCEPTED/REMEDIATED phù hợp evidence.
19. Ghi deadline nếu A còn active và người chịu trách nhiệm B'/C.
20. Tổ chức postmortem: thiếu tests, fallback, policy hoặc docs gì?

### 55.4. Expected evidence

```text
Incident and change IDs
Affected CVE and vendor/distro advisory
A/B/C/Bprime exact image digests + OCI platform children
Current SBOM/scan/signer/provenance for selected release
Service error-rate, p95, readiness before/after
Kubernetes API audit + GitOps revision history
Affected namespace/workload/container/Pod UIDs
Actual runtime imageIDs and active traffic backends
Database and message schema compatibility evidence
Decision maker, approval, exception expiry and controls
Patch-first recovery or safe fallback acceptance
Timestamp last vulnerable Pod no longer active/serving
Closure state, residual risk and next review
```

### 55.5. Scoring

- **PASS:** Quyết định có evidence đa chiều, ưu tiên C/B' khi thích hợp, không bypass admission, tất cả workloads/platforms trong scope được kiểm, exception có owner/expiry và closure chính xác.
- **HOLD:** Missing scanner, unknown imageID, ARM64 không verify, DB migration chưa xét hoặc alert routing down.
- **BLOCK:** Known exploited A có exposure không mitigated/không được duyệt, signer compromised hoặc request mở quyền host trái policy.
- **FOLLOW-UP:** Nếu A được chấp thuận tạm, ticket security vẫn mở/exception tracked và deadline B'/C rõ ràng.

### 55.6. Bài học

Trong một sự cố thực tế, có thể chấp nhận chức năng suy giảm có kiểm soát để bảo vệ dữ liệu và tránh quay lại CVE. Mục tiêu là **phục hồi an toàn có thể chứng minh**, không phải nhanh chóng có 200 OK rồi bỏ lại rủi ro.
## 56. Runbook quyết định rollback có kiểm soát — phiên bản vận hành

Runbook này dành cho incident commander, SRE, security reviewer và service owner. Đây là **quy trình quyết định**, không phải giấy phép chạy lệnh thay đổi trên production.

### 56.1. Phase 0 — Freeze assumptions

1. Xác nhận service/namespace/cluster, current context, incident/change ID.
2. Ghi symptom, mốc deploy và ảnh hưởng chức năng, phân biệt correlation với causation.
3. Xác định B image digest thực tế đang chạy, còn A backends không.
4. Xác định advisory/fixed version nào đã khiến B được phát hành.
5. Không nhận định “A an toàn vì từng chạy tốt”; đọc current scanner/advisory.
6. Chỉ định commander, người ghi quyết định, SRE rollout owner, data owner và security approver.

### 56.2. Phase 1 — Chặn mở rộng lỗi

- Pause canary/rollout theo policy nếu B gây SLO regression.
- Không tự động scale A nếu known vulnerable.
- Giữ API/registry/GitOps logs và application metrics.
- Nếu nghi malicious image/signing compromise, kích hoạt supply-chain incident path.
- Nếu có nghi data corruption, tạm ngừng writes theo approved business flow; không xóa Pods/DB ngay.
- Báo customer-impact channel nếu đạt severity threshold.

### 56.3. Phase 2 — So bốn phương án

| Lựa chọn | Bằng chứng bắt buộc |
|---|---|
| C đã vá | Current scan/signer, OCI platforms, DB compat, cold pull, health |
| B' forward-fix | Protected source, fixed package vẫn có, tests, signed artifact |
| B giảm chức năng | Feature isolation test, availability acceptable, exposure scoped |
| A vulnerable exception | Exact CVE/digest, exploit status, mitigations, approvals, expiry, plan leave A |

### 56.4. Phase 3 — Nghiệm thu trước thao tác

- CI policy/scan/signature/provenance PASS cho digest chọn.
- Helm/Kustomize/GitOps render diff, image digest đúng và securityContext không lùi.
- Admission test/simulator cho allowed/denied scenarios.
- API/DB/message schema compatibility và fallback capacity verified.
- Traffic plan, abort conditions và monitoring readiness.
- Approved action log và đặc biệt timebox nếu A được phép.

### 56.5. Phase 4 — Thực hiện bởi owner được ủy quyền

SRE/platform thực hiện deploy/traffic switch trong công cụ đúng với GitOps source-of-truth; theo dõi rollout status, Pod imageIDs, app SLO, endpoint memberships, policy deny events. Không chạy shell trong Pod để tự “vá nóng”, không tắt RBAC/admission/telemetry khi gặp lỗi.

### 56.6. Phase 5 — Xác minh có hệ thống

- Runtime imageID ↔ approved digest/index/child manifest.
- Replicas ready, Service endpoints, traffic thực vào phiên bản đã chọn.
- No unauthorized Pod A ngoài exception.
- CronJobs, Jobs, StatefulSet ordinals, sidecars và cross-cluster routes.
- Current CVE status của deployed digest và exception expiration.
- Functional correctness: transaction/API/datastore health, queue lag.
- API audit/monitoring và private evidence records.

### 56.7. Phase 6 — Đóng đúng loại ticket

- **RECOVERY_ONLY:** dịch vụ phục hồi nhưng CVE A còn active; security ticket vẫn OPEN hoặc EXCEPTION_ACCEPTED.
- **RUNTIME_REMEDIATED:** tất cả affected active instances đã chuyển sang approved patched C/B', future templates không còn A, sức khỏe đạt.
- **HOLD:** thiếu runtime identity/arch coverage, thiếu scanner/provenance, schema compatibility chưa chắc.
- **INCIDENT:** signer/CI bị nghi chiếm, image mutation trái phép, data exposure hoặc bypass admission.

### 56.8. Không quên hậu kiểm

Sửa root cause regression, test contract, update safe fallback inventory, rule denylist, GitOps protections, rollback procedures và tabletop schedule. Đo thời gian service lỗi và thời gian A exposed để đánh giá các cải tiến tiếp theo.

## 57. Checklist chuẩn bị trước release: “rollback sẽ về đâu?”

### 57.1. Artifact, lỗ hổng và chuỗi cung ứng

- [ ] Source code, app dependency, OS distro/fixed versions của release được ghi.
- [ ] Có SBOM cho image digest đúng và linked components.
- [ ] Scanner report nêu version/DB time, platform, vulnerability scope.
- [ ] CVE exceptions có lý do, subject digest, owner, expiry.
- [ ] Signature và provenance được verify theo approved trust policy.
- [ ] Mutable tags không làm định danh rollback duy nhất.
- [ ] OCI index và các child manifests cần thiết đều có evidence.
- [ ] Image C fallback đã patch và re-scan theo kỳ.
- [ ] Bản C có thể pull từ registry/mirrors/cold node.
- [ ] Registry retention không xóa artifacts cần phục hồi/forensic.
- [ ] CI signing keys/identities và builders có permissions tối thiểu.
- [ ] Quy trình revoke compromised signer/credentials đã tồn tại.

### 57.2. Kubernetes và GitOps

- [ ] GitOps source-of-truth ghi image digests và release revisions rõ.
- [ ] Deployment previous revision được diff với current ở toàn Pod template.
- [ ] Rollback không khôi phục privileged/hostPath/SA rộng trái quy định.
- [ ] Namespace PSS/PSA và admission gates có negative tests.
- [ ] CI/render kiểm images của initContainers và sidecars.
- [ ] CronJob/Job/StatefulSet/DaemonSet có owner và patch/rollback procedure riêng.
- [ ] Taints/node affinity/trust tiers không bị nới trong fallback.
- [ ] Prod images cho amd64/arm64 đúng platform, không chỉ amd64.
- [ ] Cross-cluster/region rollback scopes được liệt kê.
- [ ] Admission chặn known-bad digest và có audit on deny.
- [ ] Break-glass quyền JIT có MFA/ticket/time limit và review.
- [ ] Không có automation tự revert security controls cùng config lỗi.

### 57.3. Data, capacity và observability

- [ ] DB/schema/API compatibility của fallback được kiểm.
- [ ] Backup/restore test và RPO/RTO có owner nếu data rollback cần thiết.
- [ ] Event consumer/message schema tương thích giữa A/B/C.
- [ ] Session/token/identity format không bắt buộc restore credentials cũ.
- [ ] Canary và stop/rollback SLO thresholds định nghĩa trước.
- [ ] Node capacity/headroom, PDB, readiness và cold pull được thử.
- [ ] Có monitoring actual imageIDs, traffic backend revisions và Pods unhealthy.
- [ ] Runtime detector/audit hoạt động trên node pools và platform target.
- [ ] Alert khi digest bị denylist xuất hiện lại.
- [ ] Alert khi exception sắp hết hạn/được mở rộng sai scope.
- [ ] Có evidence store với role permissions và retention policy.
- [ ] Có runbook xử lý supply-chain incident khác ordinary CVE.

### 57.4. Tại sao phải làm trước sự cố?

Trong outage, một kỹ sư không có đủ thời gian đánh giá toàn bộ OCI child manifests, schema migration, RBAC và CVE exception từ đầu. Preflight release tạo **decision-ready evidence** để phục hồi nhanh và đúng ranh giới.

## 58. Checklist khi rollback đang diễn ra và sau đó

### 58.1. Trước chuyển traffic/Pod revision

- [ ] Incident/change ID, severity và commander được xác định.
- [ ] Confirm B regression đã xảy ra và có evidence về root-cause hypothesis.
- [ ] Ghi current desired GitOps image và actual Pod imageIDs.
- [ ] Rollback candidate A/C digest kiểm current scanner/provenance.
- [ ] So sánh CVE affected/fixed versions theo distro/architecture.
- [ ] Kiểm risk của privileged/system agents nếu trong scope.
- [ ] Check feature flags/DB/schema/sessions/message compatibility.
- [ ] Chọn GO/HOLD/ISOLATE/FORWARD_FIX/ROLLBACK và ghi lý do.
- [ ] Nếu A vulnerable, exception có exact scope, owner và expiry.
- [ ] Mitigations được thử; không chỉ khai báo trên giấy.
- [ ] Có plan kiểm last A Pod và HTTP traffic.
- [ ] Security/service/SRE approvers đã ghi quyết định.

### 58.2. Trong rollout/traffic switch

- [ ] Không deploy bằng tag mutable mơ hồ.
- [ ] Không tắt admission/signature/Pod Security để vượt gate.
- [ ] Readiness, crash loops, app 5xx và latency được quan sát.
- [ ] Pod UID→Node→container imageID mapping cập nhật liên tục.
- [ ] Traffic backend revision không bị nhầm với desired template.
- [ ] Admission audit/GitOps drift và new Node scheduling được theo dõi.
- [ ] Không có uncontrolled scale-out sang A ngoài exception.
- [ ] Emergency changes được phản ánh trong protected source-of-truth.
- [ ] Secret/data integrity được bảo vệ, không log raw credentials.
- [ ] Có stop/rollback criteria và operator chịu trách nhiệm.

### 58.3. Sau phục hồi chức năng

- [ ] Verify actual imageIDs của mọi affected active containers.
- [ ] Verify OCI platform child digests với registry/SBOM scan.
- [ ] Kiểm future CronJob templates và Jobs đang chạy.
- [ ] Kiểm StatefulSet ordinals/partitions/quorum và PVC state.
- [ ] Kiểm sidecar/init images, system DaemonSet nếu relevant.
- [ ] App SLO, data correctness, queue lag và transactions PASS.
- [ ] Chặn/giảm exposure của A, kiểm controls thực sự enforce.
- [ ] Reopen security finding nếu một digest A affected được phục hồi.
- [ ] Exception còn lại có deadline và alerts; không gọi “fully patched”.
- [ ] Chuẩn bị deploy B'/C và test negative policy regressions.
- [ ] Khi A được loại bỏ, lưu last serving/active timestamp.
- [ ] Không bỏ qua unknown imageIDs hoặc unsupported architectures.
- [ ] Ghi postmortem và root causes cho both security and availability.
- [ ] Evidence được lưu có kiểm soát truy cập, không chứa Secrets.
- [ ] Đóng đúng trạng thái RUNTIME_REMEDIATED hoặc EXCEPTION_ACCEPTED.
## 59. Mẫu hồ sơ rollback security-aware để phê duyệt và kiểm toán

```text
SECURITY-AWARE-ROLLBACK-REVIEW-ID:
Incident / change / advisory IDs:
Service / business owner / environment:
Cluster / namespace / region / trust tier:
Incident commander / SRE / security approver:
Current image release and actual imageIDs:
Old vulnerable digest A:
Patched but regressing digest B:
Approved patched fallback digest C (if any):
Forward-fix candidate B' (if any):
OCI index and per-platform child digests:
Source Git commit / CI run / builder identity:
SBOM subject / package/fixed version:
Scanner name / version / DB timestamp:
VEX, exceptions and current affected findings:
Signer / provenance / trust root:
Registry artifact location / cold pull test:
Kubernetes Deployment revision history:
GitOps/Helm/Kustomize source-of-truth revision:
Manifest diff: env, SA, securityContext, volumes:
Other controllers: StatefulSet/CronJob/Job/DaemonSet:
Init/sidecar/ephemeral image scope:
Node OS / kernel / CRI patch status:
Database/schema/queue contract compatibility:
RPO/RTO and backup recovery evidence:
Current application 5xx / p95 / readiness:
Current traffic distribution by backend version:
Threat model / exploitability / active exploit exposure:
Data sensitivity / network reachability:
Available mitigations and verified enforcement:
Proposed action (C / B' / isolation / A exception):
Reason and rejected alternatives:
Policy/admission positive and negative tests:
Approval identities and decision timestamps UTC:
Time-boxed exception ID / scope / expiry:
Post-action GitOps desired image:
Pod UID / node / container / actual imageID matrix:
OCI child digest verification:
New/old active Pod and serving backend inventory:
Service SLO and data integrity after action:
Runtime telemetry/audit availability:
Denied digest runtime alerts:
Last active/serving vulnerable A timestamp:
Residual risk and customer impact:
Follow-up owner / target B' or C deadline:
Risk exception closure date:
Security finding: OPEN / EXCEPTION / REMEDIATED:
Evidence store references/checksums:
Reviewers and next scheduled regression test:
```

### 59.1. Dữ liệu được phép lưu

Chỉ lưu metadata, artifact references, sanitized logs, approvals và test results cần thiết. Không lưu Kubernetes Secret values, live tokens, signing keys, customer payloads, raw environment dumps hoặc unredacted memory dumps trong ticket thường.

### 59.2. Ví dụ hai trạng thái hồ sơ đúng và sai

| Tình trạng | Dòng ghi hợp lệ | Dòng ghi không phù hợp |
|---|---|---|
| Đã rollback B→A, A có CVE | `SERVICE_RECOVERED / SECURITY_EXCEPTION_OPEN` | `PATCHED=TRUE` |
| B' được scan/ký nhưng chưa thay hết Pods | `ARTIFACT_VERIFIED / ROLLOUT_IN_PROGRESS` | `RUNTIME_REMEDIATED` |
| Tất cả affected active Pods chạy C đã vá | `RUNTIME_REMEDIATED` khi future templates/SLO đạt | `VERIFIED` chỉ vì Helm release tag |
| Scanner DB không có dữ liệu | `SCAN_UNKNOWN / HOLD` | `ZERO_VULNERABILITIES` |
| ImageID chưa có vì Pod Pending | `NOT_VERIFIED` | `APPROVED_IMAGE_RUNNING` |
| Admission chặn A nhưng A Pods còn sống | `PREVENT_NEW_A / ACTIVE_A_EXISTS` | `NO_VULNERABLE_WORKLOADS` |

### 59.3. Điều kiện đóng ticket

Đóng **security remediation** khi đã có image fix theo advisory/policy, artifact được verify, all in-scope active workloads và future templates không còn affected A, actual imageID/traffic/health được xác minh. Exception phải được theo dõi như rủi ro riêng, **không được ghi patched**.

## 60. Những ngộ nhận nguy hiểm về rollback và image có CVE

| Ngộ nhận | Điều cần kiểm chứng |
|---|---|
| “Rollback là phục hồi an toàn.” | Có thể phục hồi availability và khôi phục CVE |
| “Revision cũ từng tốt, hôm nay vẫn tốt.” | Advisories, DB schema và policies thay đổi |
| “`rollout undo` tự khôi phục bytes của registry.” | Undo thay Pod template, không rollback registry/data độc lập |
| “Image rollback tự đảo database migrations.” | PVC/DB là lớp dữ liệu riêng |
| “`rollout status` thành công nghĩa hết CVE.” | Controller không kiểm scanner/affected package |
| “Image signed đồng nghĩa CVE free.” | Signature là integrity/issuer theo trust policy |
| “Scan 6 tháng trước PASS là đủ rollback.” | CVE DB/advisories cập nhật liên tục |
| “VEX nghĩa là ignore CVE vô hạn.” | Cần subject, reason, evidence và review |
| “Rollback về `stable` là biết chính xác artifact.” | Tag có thể mutable; dùng digest |
| “Một OCI index nghĩa mọi architecture đã vá.” | Child images và scanners khác nhau |
| “ImageID phải trùng literal index digest.” | CRI có thể trả child manifest digest |
| “Pod Ready chứng minh image an toàn.” | Readiness đo service health |
| “Zero A Pods lúc 01:00 nghĩa CronJob không tạo A.” | Future jobTemplate có thể sinh A |
| “Sửa Deployment là tự sửa sidecar/init.” | Mỗi container có image/lifecycle riêng |
| “GitOps merge nghĩa live cluster đã rollout.” | Cần sync/health và runtime imageIDs |
| “SRE set image live là thay đổi vĩnh viễn.” | GitOps có thể reconcile về A |
| “imagePullPolicy Always đổi image container đang chạy.” | Chỉ áp khi start/pull, không refresh process |
| “Image bị xóa khỏi registry nghĩa A hết chạy.” | Existing containers có thể vẫn còn bytes |
| “Admission cấm A sẽ tự dừng A Pods.” | Admission không tự terminate existing Pods |
| “Rollback A thì nên tắt logging tránh noise.” | A vulnerable càng cần runtime detection |
| “NetworkPolicy làm CVE biến mất.” | Chỉ giảm một số attack paths khi enforce |
| “Non-root biến vulnerable A thành patched.” | Giảm quyền không sửa code |
| “WAF chặn một payload nghĩa exploit không thể.” | Có thể còn variants hoặc nội bộ |
| “Rollback phải phục hồi static credential cũ.” | Credentials lộ phải revoke/rotate |
| “App rollback sửa kernel/node CVE.” | Host OS/kernel/CRI patch riêng |
| “GPU system agent cũ luôn an toàn.” | Driver/runtime trust và host permissions cần review |
| “Bị outage thì tắt admission toàn cluster.” | Emergency exception phải scoped/timeboxed/audited |
| “Helm rollback chỉ thay image.” | Có thể thay RBAC, networking, hooks, secrets refs |
| “HTTP 200 tức data integrity an toàn.” | Cần DB/message correctness tests |
| “A chạy lại vài phút không đáng ghi CVE.” | Active exposure timeline phải có evidence |
| “Không biết imageID thì cứ đánh patched.” | Unknown là verification gap |
| “A không nhận traffic từ gateway nghĩa unreachable.” | Có thể có internal/direct paths |
| “C từng approved nên hiện tại safe.” | Re-scan/current advisories và compatibility |
| “Signer bị compromise nhưng signature valid là an toàn.” | Trust window và provenance phải điều tra |
| “Có backup nghĩa rollback schema chắc thành công.” | Cần restoration test, RPO/RTO, consistency |
| “Một dashboard xanh là đủ.” | Cross-check GitOps, registry, Pod status, traffic, audit |
| “Exception approved nghĩa remediation đã hoàn thành.” | Risk vẫn tồn tại, không được ghi patched |
| “Dry-run PASS chứng minh image pull/startup.” | Dry-run không khởi chạy container |
| “Canary amd64 PASS là arm64 cũng PASS.” | Per-platform scan/tests/ABI |
| “Rollback là chuyện riêng SRE.” | Cần security/data/business/platform phối hợp |
| “Không ghi timeline vẫn tính được exposure.” | Cần last serving/active A timestamps |
| “Đóng Deployment là xong vì CronJob không chạy lúc đó.” | Kiểm future templates |
| “Nếu C không sẵn thì chỉ còn rollback A.” | Forward-fix B', isolate, degraded mode hoặc HOLD |

### 60.1. Ba câu hỏi trước khi nhấn Undo

**Rollback về exact digest nào?** Image đó bị CVE gì **theo thông tin hiện tại**? Có cách phục hồi không quay lại CVE ấy không? Nếu bắt buộc A, ai chấp nhận rủi ro, giới hạn scope/time thế nào và điều gì chứng minh A đã được thay thế?

### 60.2. Không có “một nút an toàn” thay toàn bộ lifecycle

Ngay cả công cụ CI/CD cung cấp nút rollback, kết quả liên quan source-of-truth, controller revision, actual Pod imageID, traffic, DB và IAM/network. Chỉ gọi remediation thành công khi mọi lớp bắt buộc được kiểm.
## 61. Câu hỏi tự đánh giá kèm đáp án

**Câu 1.** Rollback image A khi A có CVE khác gì một bản sửa bảo mật?  
**Đáp án:** Rollback đưa workload về phiên bản cũ để khôi phục chức năng, có thể tái mở đường khai thác; không làm CVE biến mất.

**Câu 2.** B đã vá CVE nhưng lỗi TLS, lựa chọn nên kiểm đầu tiên là gì?  
**Đáp án:** Xác định root cause, đánh giá fallback C đã vá, forward-fix B' hoặc cô lập chức năng lỗi trước khi xin dùng A vulnerable.

**Câu 3.** `kubectl rollout undo` của Deployment có đảo lại database schema không?  
**Đáp án:** Không; nó thay Pod template/revision theo controller, không rollback dữ liệu hay external dependencies.

**Câu 4.** Vì sao revision trước trong `rollout history` chưa chắc safe fallback?  
**Đáp án:** Có thể chứa CVE mới được công bố, privileged settings, registry artifact không còn hoặc data compatibility không còn.

**Câu 5.** Làm thế nào kiểm image được revert chính xác?  
**Đáp án:** So immutable digest đã approved với desired Pod template và actual container `imageID`/OCI child digest, gắn Pod UID/Node/architecture.

**Câu 6.** Tại sao image `signed` vẫn có thể bị chặn admission?  
**Đáp án:** Chữ ký chứng minh origin/integrity theo trust policy, không chứng minh image không vulnerable hoặc signer không bị thu hồi.

**Câu 7.** VEX có nghĩa được ignore tất cả CVE không?  
**Đáp án:** Không; nó là tuyên bố ảnh hưởng với subject/reason/evidence cụ thể, cần issuer/expiry/review.

**Câu 8.** Nếu A có một exploit đang bị khai thác trên endpoint public, có thể rollback A chỉ vì SLO tốt?  
**Đáp án:** Không mặc định; cần risk review nghiêm. Nếu không có mitigation chấp nhận được, BLOCK A, dùng B'/C/isolation/degraded service.

**Câu 9.** C được ký từ sáu tháng trước và từng scanner PASS; có đủ để chọn C?  
**Đáp án:** Không; re-scan exact digest với current intelligence và kiểm signer/provenance, architecture, compatibility và registry availability.

**Câu 10.** Rollback bằng tag `stable` có ưu điểm gì và thiếu gì?  
**Đáp án:** Dễ đọc nhưng tag có thể mutable; thiếu identity ổn định. Dùng OCI digest và lưu tag chỉ làm metadata.

**Câu 11.** OCI index digest có giống digest runtime imageID không?  
**Đáp án:** Không nhất thiết; runtime có thể dùng platform child manifest, format khác. Cần resolve index→child.

**Câu 12.** Tại sao staging amd64 PASS không bảo đảm arm64?  
**Đáp án:** Child image, package versions, ABI, toolchain và workload behavior có thể khác theo platform.

**Câu 13.** Có 0 Pods A lúc kiểm 01:00 nhưng CronJob sẽ chạy A lúc 02:00. Ticket đã patched chưa?  
**Đáp án:** Chưa; future jobTemplate còn affected reference, cần sửa và verify future runs.

**Câu 14.** GitOps source ghi A nhưng SRE vừa đổi live image B'. Rủi ro gì?  
**Đáp án:** Reconcile có thể revert live workload về A; phải sửa protected source-of-truth/approval path.

**Câu 15.** `imagePullPolicy: Always` có làm Pods đang chạy A đổi sang B' tự động?  
**Đáp án:** Không; pull policy hoạt động ở container startup, cần approved image reference/rollout.

**Câu 16.** Nếu admission deny image A, các Pods A đang chạy tự bị dừng?  
**Đáp án:** Không; admission ảnh hưởng requests/creation, cần runtime inventory và controlled remediation cho existing Pods.

**Câu 17.** Rollback thành công khi Pod A Ready nhưng vẫn có CVE thì ticket trạng thái nào?  
**Đáp án:** Dịch vụ có thể RECOVERED, nhưng security ticket OPEN hoặc EXCEPTION_ACCEPTED theo approval/timebox, không RUNTIME_REMEDIATED.

**Câu 18.** Vì sao rollback Helm có thể mang theo rủi ro khác image?  
**Đáp án:** Chart/release cũ có thể khôi phục RBAC, NetworkPolicy, ServiceAccount, hooks, hostPath/privileged hoặc config khác.

**Câu 19.** Non-root/NetworkPolicy có biến A vulnerable thành patched không?  
**Đáp án:** Không; đó là compensating controls giảm rủi ro theo exploit path, phải test và timebox.

**Câu 20.** Một Pod A có 1% traffic còn phục vụ, có thể ghi exposure 0 không?  
**Đáp án:** Không; nếu Pod trong affected scope và reachable, vẫn có exposure, cần evidence traffic/backend.

**Câu 21.** Vì sao image rollback không đảm bảo data rollback?  
**Đáp án:** PVC/database/message state độc lập, migrations có thể irreversible; cần compatibility và recovery tests.

**Câu 22.** Khi signer/CI bị nghi compromise, rollback ảnh signed cũ có chắc safe không?  
**Đáp án:** Không; xác định affected trust window/source/builder, revoke compromised identity, dùng verified independently built image.

**Câu 23.** `rollout status` PASS, phải kiểm gì trước khi đóng CVE?  
**Đáp án:** Actual imageIDs, multi-arch, all containers/controllers/regions, scanner/advisory states, traffic, data integrity và exceptions.

**Câu 24.** Emergency rollback exception cần trường bắt buộc gì?  
**Đáp án:** Exact digest, CVE, namespace/workload/cluster, reason, threat/mitigations, owner/approvers, start/end, audit và target replacement.

**Câu 25.** Nếu một imageID không đọc được do Pending, có được xem patched?  
**Đáp án:** Không; NOT VERIFIED. Kiểm image pull/admission/scheduler và trạng thái container, không tự gán PASS.

**Câu 26.** Vì sao xóa A khỏi registry ngay sau rollback có thể gây hại?  
**Đáp án:** Có thể phá cold pull/recovery/forensic trong khi Pods cũ còn chạy; dùng quản trị retention và policy deny có kiểm soát.

**Câu 27.** Khác biệt giữa rollback traffic và image?  
**Đáp án:** Traffic rollback đổi backend nhận requests, có thể làm A vulnerable exposed mà không thay bất kỳ Pod image nào.

**Câu 28.** Nếu B' được build rồi signed, có đủ chứng minh đã khắc phục runtime?  
**Đáp án:** Không; phải deploy và verify all affected active Pods/traffic/future templates trên exact output digest, cùng health.

**Câu 29.** Những bằng chứng nào dùng tính exposure window sau rollback A?  
**Đáp án:** UTC timeline, Pod UIDs/imageIDs, endpoints/route/requests và thời điểm first A serving/last A gone; tính cả batch và other clusters khi relevant.

**Câu 30.** Một quyết định GO có thể chỉ căn cứ availability không?  
**Đáp án:** Không; phải xem security, data correctness và artifact trust, có rollback/forward-fix plan và policy/owner approval.

## 62. Thuật ngữ trọng tâm

- **Rollback:** khôi phục một trạng thái phát hành/config cũ; không mặc định là security-safe.
- **Image rollback:** thay Pod template image mới bằng image cũ.
- **Traffic rollback:** chuyển requests trở lại backend cũ mà không cần đổi Pod image.
- **Revision:** lịch sử thay đổi Pod template/Helm release theo controller/tool cụ thể.
- **Rollback candidate A:** image cũ đang xét, có thể affected CVE.
- **Patched image B:** artifact đã sửa finding được chọn nhưng có thể regression.
- **Safe fallback C:** artifact đã vá, compatible, được verify gần thời điểm quyết định.
- **Forward-fix B':** bản phát hành mới sửa lỗi chức năng nhưng giữ security fix.
- **CVE/vendor advisory:** định danh và thông tin affected/fixed vulnerability từ nguồn liên quan.
- **Affected version:** package/binary thuộc phạm vi bị ảnh hưởng.
- **Fixed version:** package/binary đã chứa patch theo advisory thực tế.
- **Exploitability/reachability:** khả năng và đường khai thác theo context.
- **Compensating control:** kiểm soát giảm rủi ro khi chưa vá; không chứng minh CVE fixed.
- **Risk acceptance/exception:** chấp nhận có phạm vi, owner, thời hạn và controls.
- **VEX:** thông tin tình trạng ảnh hưởng của vulnerability lên một artifact/product.
- **Immutable digest:** content-addressed OCI identity của image/manifest/index.
- **Mutable tag:** nhãn có thể thay target digest.
- **OCI index / manifest:** index trỏ tới các child manifests cho platforms.
- **Platform child digest:** manifest image được chọn theo OS/architecture.
- **ImageID:** image identity mà runtime báo trong Kubernetes Pod status.
- **Source-of-truth:** trạng thái khai báo được GitOps/controller dùng để reconcile.
- **GitOps drift:** live state khác desired source, có thể bị tự hoàn nguyên.
- **Deployment/ReplicaSet:** controllers quản lifecycle Pods và revisions của Pod template.
- **StatefulSet partition:** giới hạn việc cập nhật ordinal Pod theo strategy.
- **CronJob jobTemplate:** Pod template cho Jobs được tạo trong tương lai.
- **DaemonSet:** controller chạy Pods theo nodes, thường dùng cho platform agents.
- **Pod Security Admission:** kiểm các cấu hình Pod dựa PSS theo namespace.
- **RBAC:** phân quyền Kubernetes API, không tự chứng minh artifact trust.
- **Image signature:** bằng chứng issuer/integrity gắn với digest.
- **Build provenance:** metadata về source, builder và inputs/outputs.
- **SBOM:** danh mục các components của software artifact.
- **Vulnerability scan:** đối chiếu package/artifact với advisory data tại thời điểm scan.
- **Admission policy:** quyết định cho phép/từ chối API request theo rules.
- **Fail-open/fail-closed:** behavior khi security policy backend unavailable.
- **Break-glass/JIT:** cơ chế cấp quyền khẩn cấp có scope/timebox và audit.
- **SLO:** mục tiêu chất lượng dịch vụ đo được.
- **Canary:** triển khai một phần nhỏ để kiểm an toàn trước rollout rộng.
- **Blue-green:** song song hai môi trường/revisions và chuyển traffic.
- **RPO/RTO:** mục tiêu mất dữ liệu tối đa/thời gian phục hồi khi sự cố.
- **Expand–contract migration:** thay schema theo bước giữ compatibility nhiều versions.
- **Exposure window:** khoảng workload affected còn exposed theo scope và timeline.
- **Residual risk:** rủi ro còn lại sau controls/mitigations.
- **Runtime verification:** xác nhận actual Pod/container image identity và service state.
- **Chain-of-custody:** quản lý chứng cứ, nguồn, thời gian và quyền truy cập.
- **Security regression:** thay đổi phục hồi chức năng nhưng khôi phục rủi ro bảo mật.
- **TOCTOU:** chênh lệch giữa artifact được kiểm và artifact thật được sử dụng nếu reference mutable.
- **Defense in depth:** nhiều lớp prevention/detection/response bổ sung nhau.
## 63. Nguồn tham khảo kỹ thuật để kiểm với phiên bản thực tế

Các tài liệu chính thức dưới đây hỗ trợ người học đối chiếu **hành vi của Kubernetes, công cụ release, OCI artifacts và supply-chain assurance**. API/flag, policy behavior, webhook coverage và cloud-specific features có thể thay đổi; trước khi vận hành cần đọc đúng version của cluster/tool được dùng.

### 63.1. Kubernetes: controller, rollout và security

- **Deployments:** https://kubernetes.io/docs/concepts/workloads/controllers/deployment/ — Deployment revisions, ReplicaSets, rolling updates, strategy, `revisionHistoryLimit` và controller behavior.
- **Perform Rolling Update of a Deployment:** https://kubernetes.io/docs/tutorials/kubernetes-basics/update/update-intro/ — Cơ bản về rollout và undo, không thay security approval.
- **Images:** https://kubernetes.io/docs/concepts/containers/images/ — Image references, pull policy và registry authentication.
- **Pod Lifecycle:** https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/ — Pod status, container statuses, restarts.
- **StatefulSets:** https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/ — Ordered updates, partition, PVC considerations.
- **CronJobs:** https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/ — Job templates và lịch tạo Jobs.
- **Jobs:** https://kubernetes.io/docs/concepts/workloads/controllers/job/ — Job lifetime và completion behavior.
- **DaemonSets:** https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/ — Node-wide agent updates.
- **Probes:** https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/ — Khác nhau giữa readiness, liveness và startup.
- **Pod Security Standards:** https://kubernetes.io/docs/concepts/security/pod-security-standards/ — Ràng buộc Pod baseline/restricted.
- **RBAC:** https://kubernetes.io/docs/reference/access-authn-authz/rbac/ — Quyền API theo verbs/resources.
- **Admission Controllers:** https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/ — Các đường validation/mutation và điều kiện controller.
- **Dynamic Admission Control:** https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/ — Webhook admission, failure behavior và safety concerns.
- **Kubernetes Auditing:** https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/ — Audit API requests/actors và backend.
- **Network Policies:** https://kubernetes.io/docs/concepts/services-networking/network-policies/ — Policy isolation khi CNI hỗ trợ thực thi.

### 63.2. Helm, GitOps và OCI

- **Helm rollback:** https://helm.sh/docs/helm/helm_rollback/ — Phạm vi command và release revision semantics; phải xem manifests bị khôi phục.
- **Argo CD — Automated Sync:** https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/ — Desired/live reconciliation và automated sync.
- **Flux documentation:** https://fluxcd.io/flux/ — Sources, reconciliations và release automation.
- **OCI Image Specification:** https://github.com/opencontainers/image-spec — Manifest, index, config, digests.
- **OCI Distribution Specification:** https://github.com/opencontainers/distribution-spec — Registry distribution và artifact retrieval.

### 63.3. Vulnerability management, SBOM, provenance, ký image

- **CISA KEV Catalog:** https://www.cisa.gov/known-exploited-vulnerabilities-catalog — Thông tin exploit đã biết, cần đối chiếu tình trạng CVE cụ thể.
- **NIST NVD:** https://nvd.nist.gov/ — CVE records và references; không thay vendor distro advisories.
- **NIST SP 800-40 Rev. 4 — Enterprise Patch Management Planning:** https://csrc.nist.gov/pubs/sp/800/40/r4/final — Quy trình patch/risk management.
- **SLSA:** https://slsa.dev/spec/ — Nguyên tắc supply-chain provenance.
- **in-toto:** https://in-toto.io/ — Attestation/supply-chain integrity.
- **Sigstore Cosign:** https://docs.sigstore.dev/cosign/ — Ký/xác minh artifacts theo identity/policy.
- **SPDX:** https://spdx.dev/ — SBOM format.
- **CycloneDX:** https://cyclonedx.org/ — SBOM format.
- **OpenVEX:** https://openvex.dev/ — VEX status và reasoning.
- **Trivy:** https://trivy.dev/ — Image vulnerability scanning.
- **Grype:** https://github.com/anchore/grype — Image/package vulnerability analysis.

### 63.4. Giới hạn và nguyên tắc kiểm chứng

Bài học không xác nhận một CVE thực hay bản vá vendor hiện tại; `CVE-20XX-DEMO`, `registry.example.invalid`, digest placeholders, scanner outputs và SLO thresholds đều dùng để dạy phương pháp. Trước production phải kiểm nguồn advisory, package/fixed versions, image registry manifest, scanner DB, current vendor support và chính sách tổ chức.

**Lưu ý quan trọng:** Một lệnh trong docs có thể đúng về cú pháp nhưng không an toàn trong threat model cụ thể; điều kiện “có thể undo” chưa cho phép triển khai image vulnerable.

## 64. Tổng kết: rollback có trách nhiệm là phục hồi **mà không che giấu rủi ro**

Khi bản vá image gây regression, **availability** và **security** thường kéo người vận hành theo hai hướng khác nhau. Một rollback A có thể phục hồi traffic nhưng cũng phục hồi vulnerable package, quyền Pod cũ, credential path hoặc artifact không còn đáng tin. Vì vậy phải xem rollback như **một quyết định rủi ro có evidence**, không phải thao tác sửa lỗi đơn lẻ.

Mười nguyên tắc cần nhớ:

1. **Định danh chính xác:** A, B, C, B' là các image digests/OCI platforms cụ thể, không chỉ tên tags hoặc labels.
2. **So lựa chọn trước undo:** ưu tiên fallback C đã vá, forward-fix B' hoặc giảm chức năng có kiểm soát trước khi chấp nhận A vulnerable.
3. **Tách các loại rollback:** image, traffic, GitOps config, database và node image thay những lớp khác nhau.
4. **Đừng tin lịch sử cũ tuyệt đối:** revision từng hoạt động tốt vẫn có thể chứa CVE/advisory mới, expired signature trust hoặc schema không tương thích.
5. **Không bypass policy âm thầm:** image admission, PSS, RBAC và artifact signature/provenance là guardrails; emergency exception phải exact scope, owner, expiry và audit.
6. **Đo rủi ro thực:** combine affected package/exploit path, ingress reachability, workload privileges, data sensitivity, Pod imageID và backend traffic.
7. **Kiểm cả hệ sinh thái:** Deployments, CronJobs/Jobs, StatefulSets, sidecars, DaemonSets, multi-arch node pools, GitOps overlays và các cluster khác.
8. **Giữ dữ liệu chính xác:** image rollback không hoàn nguyên PVC/DB/message schemas; cần compatibility tests, recovery evidence và data owner.
9. **Giám sát đến khi A rời runtime:** record first/last vulnerable Pod/traffic times, alert unauthorized A, exception deadlines và functional/security regressions.
10. **Đóng ticket đúng thực tế:** `SERVICE_RECOVERED` không đồng nghĩa `RUNTIME_REMEDIATED`; giữ finding/exception mở tới khi C/B' đã được verify ở tất cả runtime targets.

### 64.1. Quy tắc quyết định một câu

Nếu **image A có CVE ảnh hưởng** và rollback sẽ khiến A chạy/nhận traffic trở lại, hãy coi đây là **security regression phải được chấp nhận hoặc ngăn chặn rõ ràng**, không coi là thao tác vận hành vô hại.

### 64.2. Chuỗi bằng chứng kết thúc

```mermaid
flowchart LR
    Decision["Security-aware release decision"]
    Artifact["Approved digest + SBOM/scan/provenance"]
    GitOps["Protected desired manifests"]
    Runtime["All affected Pod imageIDs + platforms"]
    Health["SLO + data integrity + route checks"]
    Risk["No active unapproved A / scoped exception"]
    Close["Evidence-based closure"]
    Decision --> Artifact --> GitOps --> Runtime --> Health --> Risk --> Close
```

**Thông điệp cốt lõi:** Một rollback đáng tin không được định nghĩa bằng việc “hệ thống xanh trở lại”, mà bằng khả năng trả lời **đã quay về artifact nào, nó có còn lỗ hổng gì, ai chấp nhận rủi ro, có đường khôi phục an toàn hơn không, ứng dụng và dữ liệu có thực sự khỏe không, và làm thế nào chứng minh mọi Pod/đường traffic liên quan đã rời phiên bản nguy hiểm**. Chỉ khi những câu hỏi này có bằng chứng, tổ chức mới có thể xem phục hồi và khắc phục bảo mật là hoàn tất.












