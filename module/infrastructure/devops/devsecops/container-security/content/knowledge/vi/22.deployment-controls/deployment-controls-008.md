# Chế độ cảnh báo trước khi cưỡng chế chính sách

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container trong suốt thiết kế image, build, quét lỗ hổng, SBOM, phân phối qua registry, giới hạn Linux privileges, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.  
> **Chương:** Kiểm soát triển khai.  
> **Mục tiêu trực tiếp:** Thiết kế giai đoạn **cảnh báo và quan sát trước khi chặn** (warn/audit → enforce) đối với các chính sách bảo mật triển khai Kubernetes, đặc biệt **Pod Security Admission (PSA)**, đồng thời gắn với kiểm tra CI/CD và vận hành production.  
> **Phạm vi thực hành:** Chỉ namespace/cluster lab được cấp phép; không thay đổi labels của namespace production, không tắt admission controller, không sử dụng Secret thật. Các tên service, namespace, image, URL là ví dụ.

## 1. Tình huống mở đầu: bật Restricted ngay và hàng loạt Pod không khởi động

Một tổ chức muốn giảm rủi ro từ `privileged`, `hostPath`, container chạy root và seccomp cấu hình yếu. Nhóm platform định chuyển mọi namespace Kubernetes sang **Pod Security Restricted** trong một lần thay đổi.

Vấn đề xuất hiện khi triển khai:

- Một Deployment vẫn có init container chạy UID 0 để sửa quyền PVC.
- Một Helm chart mới thêm sidecar nhưng không khai `capabilities.drop: ["ALL"]`.
- Workload legacy không khai `seccompProfile` và `runAsNonRoot`.
- Một DaemonSet cấp node telemetry thực sự cần host namespace/host mounts.
- Pod cũ đang chạy bình thường; khi node thay thế, controller không tạo lại được Pods mới.
- `kubectl apply` trả thành công với Deployment, nhưng ReplicaSet nhận `FailedCreate` do Pod bị admission từ chối.

Lỗi không nằm ở mục tiêu tăng bảo mật. Nó nằm ở việc chuyển thẳng từ **không có dữ liệu về vi phạm** sang **cưỡng chế chặn**. Giai đoạn cảnh báo có thể cung cấp thời gian và bằng chứng để sửa vấn đề trước khi bảo mật trở thành nguồn gây outage.

### 1.1. Câu hỏi dẫn nhập

1. Cảnh báo có khác từ chối request không?
2. Ai nhìn thấy warning; ai nhận sự kiện audit?
3. Có thể giữ `enforce=baseline` nhưng cảnh báo theo `restricted`?
4. Cảnh báo xuất hiện ở Deployment template có bảo đảm Pod sẽ qua enforce không?
5. Một Pod đã chạy có bị xóa khi namespace đổi `enforce` không?
6. Bằng chứng nào đủ để chuyển sang cưỡng chế?
7. Nếu policy engine hoặc audit pipeline mất kết nối, hệ thống phải xử lý thế nào?
8. Có thể chặn rollout mới nhưng không làm gián đoạn production cũ được không?

**Ý chính:** Warning không phải bảo mật mạnh nếu tồn tại mãi; enforcement không phải kiểm soát tốt nếu được bật mà chưa hiểu phạm vi ảnh hưởng. Một chiến lược trưởng thành cần **quan sát → phân loại → sửa → kiểm chứng → cưỡng chế → giám sát**.

## 2. Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt rõ **warn**, **audit**, **enforce**, admission denial và CI advisory.
- Hiểu PSS/PSA, ba mức Privileged/Baseline/Restricted và labels theo namespace.
- Cấu hình giai đoạn `enforce=baseline`, `warn=restricted`, `audit=restricted` trong lab.
- Giải thích version pinning, `latest` và rủi ro thay đổi theo phiên bản Kubernetes.
- Lập inventory các Pod templates, init/sidecar/ephemeral containers và exemptions.
- Thu thập audit/warning signals mà không làm lộ Secret hoặc terminal content.
- Xác định nguyên nhân gốc từ field vi phạm; sửa image và securityContext thay vì hạ policy.
- Đo mức độ sẵn sàng bằng coverage, severity, owner, remediation và clean observations.
- Tổ chức lộ trình thử nghiệm dry-run, canary, staging, rollout rồi promote enforcement.
- Mô tả điểm khác biệt khi áp PSA lên Pod trực tiếp và workload controllers.
- Thiết kế ngoại lệ tạm thời, break-glass, quyền đổi namespace labels và rollback.
- Xây dựng negative tests cho những manifest đáng lẽ bị từ chối.
- Kết hợp policy-as-code của CI/CD với admission policies tại cluster.
- Thực hiện các lab và tạo báo cáo quyết định GO/HOLD/ROLLBACK có căn cứ.

## 3. Khái niệm: chính sách được quan sát khác chính sách được cưỡng chế

Một policy có thể được thực hiện theo nhiều chế độ.

| Chế độ | Khi phát hiện vi phạm | Hiệu lực | Đối tượng sử dụng |
|---|---|---|---|
| **Warn** | Trả cảnh báo cho client nếu request được kiểm | Không chặn chỉ vì cảnh báo | Developer, CI operator |
| **Audit** | Ghi annotation/telemetry phù hợp vào API audit | Không chặn chỉ vì audit | SRE, security, compliance |
| **Enforce/Deny** | Từ chối request không phù hợp ở điểm kiểm | Ngăn tạo/thay đổi tài nguyên vi phạm | Platform admission gate |
| **CI advisory** | Job báo finding, cho phép đi tiếp có điều kiện | Chưa bảo đảm cluster chặn | Giai đoạn migration |
| **CI blocking** | Pipeline fail/không cho promotion | Chặn ở pipeline, không thay cluster enforcement | Release gates |
| **Runtime alert** | Phát hiện hành vi thực sau khi Pod chạy | Không tự ngăn API admission | Detection/incident response |

### 3.1. Warn không phải “cho phép” vô điều kiện

Một request có thể nhận warning về Restricted nhưng vẫn bị **enforce Baseline** từ chối nếu cũng vi phạm Baseline. Warning chỉ không tự chặn; admission plugins khác vẫn có thể deny.

### 3.2. Audit không đồng nghĩa ghi toàn bộ nội dung request

PSA `audit` có thể thêm annotations vào audit events. Để nhận được dữ liệu, cluster cần bật và cấu hình audit pipeline phù hợp; việc đặt namespace label không tự tạo SIEM dashboard hoặc log retention vô hạn. Không suy audit log chứa secrets hay terminal stream và không cố thu thập raw Secret để “đủ bằng chứng”.

### 3.3. Enforce không phải tự sửa manifest

PSA không chỉnh `runAsNonRoot`, `seccompProfile` hay `capabilities` để Pod đạt Restricted. Nếu request vi phạm, enforce từ chối theo policy; developer/platform phải sửa nguồn cấu hình rồi submit lại.

### 3.4. Đừng nhầm PSS với chính sách mọi tầng

PSS nhắm vào cấu hình bảo mật Pod. Image allowlist, SBOM/CVE, signature, service account RBAC, NetworkPolicy, storage access, resource quota hoặc truy cập cloud API là các lớp khác. Chúng cũng có thể trải qua warn/audit→enforce, nhưng **không phải một phần tự động của PSS**.

## 4. PSS và PSA: cơ sở của chế độ cảnh báo Kubernetes

**Pod Security Standards (PSS)** định nghĩa các mức cấu hình Pod:

- **Privileged:** không áp các hạn chế PSS; không đồng nghĩa container tự chạy privileged.
- **Baseline:** chặn nhiều cách cấu hình Pod có nguy cơ privilege escalation rõ ràng như privileged containers, host namespace và hostPath.
- **Restricted:** kế thừa Baseline và thêm non-root, không privilege escalation, drop Linux capabilities, seccomp hợp lệ và ràng buộc volume/types khác theo PSS version.

**Pod Security Admission (PSA)** là admission controller tích hợp, có thể đánh giá PSS theo namespace và các chế độ `enforce`, `warn`, `audit`. PodSecurityPolicy (PSP) là cơ chế cũ, đã bị loại bỏ từ Kubernetes 1.25; không dùng PSP như gate mới.

### 4.1. Mức càng nghiêm không làm app an toàn tuyệt đối

Một Pod thỏa Restricted vẫn có thể chứa CVE, image độc hại, secret mounts sai hoặc network egress quá rộng. Restricted là một baseline quan trọng cho **privilege ở lúc triển khai**.

### 4.2. Mức áp cho toàn Pod, không chỉ main container

Khi đánh giá PSS, cần xem cấu hình Pod-level, `containers`, `initContainers` và `ephemeralContainers` theo điều kiện cụ thể. Main container Restricted nhưng init container chạy root hoặc ephemeral debugger yêu cầu privileged có thể làm toàn Pod vi phạm.

### 4.3. Mức phù hợp với từng loại workload

Application Pods thường hướng tới Restricted. System agents như CNI/CSI hoặc node diagnostics có thể cần quyền host đặc biệt; giải pháp là tách workload/system namespace và quản trị ngoại lệ, không tắt policy cho toàn bộ nhóm ứng dụng.

## 5. Namespace labels cho ba chế độ của PSA

Namespace labels thông thường:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: training-policy
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Đây là cấu hình **chuyển tiếp**: Baseline đã được cưỡng chế, Restricted vẫn là mục tiêu quan sát. Namespace phải được tạo/cập nhật qua quy trình có quyền; không apply ví dụ vào production.

### 5.1. Từng label có mục đích gì?

| Label | Ví dụ giá trị | Vai trò |
|---|---|---|
| `pod-security.kubernetes.io/enforce` | `baseline` | Từ chối Pod mới vi phạm Baseline tại điểm enforce |
| `pod-security.kubernetes.io/warn` | `restricted` | Phát warning khi request vi phạm Restricted |
| `pod-security.kubernetes.io/audit` | `restricted` | Đánh dấu vi phạm Restricted trong audit event |
| `pod-security.kubernetes.io/enforce-version` | `v1.34` | Phiên bản quy tắc dùng cho enforce |
| `pod-security.kubernetes.io/warn-version` | `v1.34` | Phiên bản quy tắc dùng cho warn |
| `pod-security.kubernetes.io/audit-version` | `v1.34` | Phiên bản quy tắc dùng cho audit |

Các values `v1.34` chỉ là ví dụ; cần dùng phiên bản PSS mà API server hiện tại hỗ trợ. Nếu không pin version, semantics mặc định hoặc `latest` phụ thuộc release/config; ghi rõ điều đang có, đừng giả định mọi cluster giống nhau.

### 5.2. Một nhãn trên Pod không thay namespace policy

PSA thường chọn levels thông qua **Namespace labels** hoặc cluster-wide admission defaults/configuration. Gắn `pod-security.kubernetes.io/warn` vào metadata của một Pod không tương đương thay policy cho namespace.

### 5.3. Lệnh đổi label chỉ dùng trong lab

```bash
# Chỉ trên namespace lab do bạn có quyền quản lý.
kubectl label namespace training-policy \
  pod-security.kubernetes.io/enforce=baseline \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted \
  --overwrite
```

Lệnh này **ghi cấu hình Namespace**. Trước khi chạy phải biết namespace đã tồn tại, không chứa workload của người khác và có approval nếu được quản trị chung.

## 6. Vì sao `enforce=baseline` cùng `warn/audit=restricted` hữu ích?

Khi chuyển từ cấu hình tự do sang Restricted, có nhiều workload chưa sẵn sàng. Nếu chỉ audit Restricted mà không enforce gì, các cấu hình cực kỳ nguy hiểm có thể tiếp tục xuất hiện. Ngược lại, nếu cưỡng chế Restricted ngay, một số ứng dụng legacy có thể bị gián đoạn.

Mẫu chuyển tiếp thông dụng:

- **Enforce Baseline:** chặn host namespaces, privileged và các cấu hình nguy hiểm theo Baseline.
- **Warn Restricted:** cho developers thấy thiếu non-root/`drop ALL`/seccomp/no escalation trong công việc hiện tại.
- **Audit Restricted:** đo phạm vi vi phạm, team owner và xu hướng cleanup trong fleet.

### 6.1. Ba trường hợp minh họa

| Pod | Kết quả Baseline | Kết quả Restricted | Trong namespace chuyển tiếp |
|---|---|---|---|
| Có `privileged: true` | Fail | Fail | Enforce từ chối |
| Không privileged/hostPath nhưng app còn chạy root | Có thể Pass | Fail | Có thể được tạo, kèm warning/audit |
| Non-root, drop ALL, RuntimeDefault, không host access | Có thể Pass | Có thể Pass | Không có finding PSS nếu mọi trường đều phù hợp |

Bảng là mô hình; kết quả chính xác còn phụ thuộc mọi trường Pod/containers và policy version.

### 6.2. Warning phải có “điểm đến”

Một warning không có owner, issue tracking, deadline và test case sẽ trở thành tiếng ồn. Mỗi nhóm vi phạm nên được gom theo nguyên nhân, namespace/team, workload template, mức rủi ro và remediation, thay vì chỉ đếm số warning lines.

### 6.3. Chưa sẵn sàng không có nghĩa giữ chế độ cảnh báo mãi mãi

Giai đoạn warn/audit cần mục tiêu chuyển đổi rõ: workload inventory hoàn chỉnh, zero hoặc approved exceptions cho violations, dry-run/rollout tests, monitoring ổn định và change plan. Nếu warning không bao giờ được chuyển thành enforcement, policies có thể mất hiệu lực thực tế.

## 7. Luồng từ phát hiện đến cưỡng chế

```mermaid
flowchart TD
    A["Inventory workloads and cluster configuration"]
    B["Define target policy level and version"]
    C["Observe warn + audit; keep safe baseline enforce"]
    D["Classify findings: risk, owner, source template"]
    E["Remediate images, securityContext, volumes"]
    F["CI checks, server dry-run and staging"]
    G{"Acceptance gate met?"}
    H["Exception / issue with owner and expiry"]
    I["Canary namespace then enforce"]
    J["Verify new Pod creations, rollouts, autoscaling"]
    K["Continuous audit and next policy version"]
    A --> B --> C --> D --> E --> F --> G
    G -->|"No"| H --> E
    G -->|"Yes"| I --> J --> K
```

### 7.1. Tại sao thứ tự quan trọng?

Cảnh báo cho phép phát hiện lỗi mà vẫn vận hành trong thời gian chuyển đổi. Remediation từ nguồn (Dockerfile, Helm, Kustomize, GitOps) bền vững hơn sửa tay Pod đang chạy. Kiểm trước bằng server dry-run và staging giảm surprise; canary và runtime verification kiểm tác động thật. Enforce chỉ nên là bước cuối sau khi có bằng chứng.

### 7.2. Không dùng thời gian quan sát tùy ý thay cho dữ liệu

“Đợi hai tuần” không đủ nếu không có deployment mới hoặc cluster ít thay đổi. Phải tạo coverage chủ động: thử scale-out, recreate Pods, deploy tất cả chart variants, init/sidecar/ephemeral debug flows và các platform/node pool cần thiết trong môi trường phù hợp.

## 8. Điểm kiểm admission và lý do warnings có thể khác nhau

Một request `kubectl create pod`, một `kubectl apply deployment` và một update `pods/ephemeralcontainers` không hoàn toàn giống nhau.

### 8.1. Pod creation trực tiếp

PSA xem PodSpec khi nhận request tạo Pod, theo effective namespace mode/version và exemptions. Enforce có thể deny ngay ở API server; warn có thể trả warning headers mà client hiển thị.

### 8.2. Controller templates

Các tài nguyên như Deployment, StatefulSet, DaemonSet, Job/CronJob có Pod templates. PSA áp dụng warnings/audit khi request controller theo semantics hỗ trợ, nhưng **enforce không phải lúc nào từ chối ngay resource controller**. Controller có thể được lưu, sau đó ReplicaSet/Job controller cố tạo Pods và các Pod creations bị enforce từ chối.

Vì thế **`kubectl apply` exit code 0 không chứng minh rollout an toàn**.

### 8.3. Existing Pods

Đổi Namespace `enforce=restricted` không tự evict toàn bộ Pods hiện có vì chúng không đáp ứng policy mới. Lỗi có thể chỉ xuất hiện khi rollout, node replacement, rescheduling hoặc autoscaling tạo Pods mới. Đó là lý do migration cần test hành vi tạo mới, không chỉ nhìn current Running count.

### 8.4. Ephemeral debugging

Thêm ephemeral container qua `pods/ephemeralcontainers` có thể chịu kiểm PSA với các ràng buộc tương ứng. Một debug image chạy root/privileged không đương nhiên được miễn vì chỉ tồn tại trong thời gian ngắn. Cần workflow debug Restricted hoặc ngoại lệ do platform/security quản trị.

## 9. Phiên bản chính sách PSS và cảnh báo trước nâng cấp

Một namespace có thể cấu hình:

```yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: v1.34
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.34
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.34
```

Mẫu chỉ minh họa **pin v1.34**; không sử dụng nếu API server của cluster không hỗ trợ phiên bản đó.

### 9.1. `latest` có lợi và rủi ro gì?

`latest` dùng policy version mới nhất được triển khai hỗ trợ, thuận tiện tiếp nhận cập nhật. Nhưng sau control-plane upgrade, tiêu chí có thể thay đổi và khiến workload mới bị warn hoặc deny. Đặc biệt cần test các thay đổi ảnh hưởng AppArmor, SELinux, sysctls, Windows/Linux controls hoặc runtime.

### 9.2. Pin version giúp ổn định, nhưng cần deadline nâng cấp

Pin `v1.N` có thể bảo đảm behavior ổn định trong một đợt migration. Tuy nhiên pin mãi mãi có thể bỏ lỡ cập nhật bảo mật. Lưu owner, target version, test matrix và thời điểm nâng lên level/version mới.

### 9.3. Đừng chỉ cập nhật một mode mà quên modes khác

Nếu `warn-version` mới hơn `enforce-version`, warnings có thể báo những thứ hiện tại enforce chưa block. Đây có thể là chiến lược tốt để quan sát quy tắc tương lai, miễn là được ghi rõ và test. Cần biết **mỗi mode đang dùng version nào** trước khi kết luận “policy đã bật Restricted”.

## 10. Giới hạn thực tế của warn/audit: hệ thống chỉ thấy những gì được kiểm

Không phải mọi vi phạm cấu hình đều được ghi đầy đủ chỉ bằng một namespace label.

### 10.1. Warn thiên về request đang thực hiện

Warnings thường được trả về trong API response của request được admission kiểm. Nếu không có request mới, một Pod template legacy chưa được submit lại có thể không tạo warning. Do đó inventory và static CI scan cần bổ sung.

### 10.2. Audit phụ thuộc backend

PSA audit mode thêm annotation cho audit events thích hợp; nếu audit logging không được cấu hình/thu thập/retained hoặc events bị giảm thiểu theo policy, dashboard có thể thiếu tín hiệu. Cần kiểm đường ingest và retention, chứ không chỉ nhìn label.

### 10.3. External policy controllers có behavior khác

Một validating webhook, ValidatingAdmissionPolicy, Kyverno hoặc Gatekeeper có thể hỗ trợ audit/background scan/dry-run theo cách riêng. Không áp đặt semantics PSA lên mọi công cụ. Phải đọc cấu hình của policy engine: có công cụ chỉ kiểm admission requests, có công cụ quét resources hiện có nhưng không thấy đầy đủ runtime state.

### 10.4. Default/exemptions có thể thay behavior

PSA có cluster-wide defaults và exemptions do người vận hành cấu hình. Một Namespace không có label chưa chắc tương đương “không có policy”. Một Namespace bị exempt có thể bypass các kiểm soát PSS tương ứng. Hãy ghi nhận effective admission configuration, không suy chỉ từ một lệnh đọc Namespace labels.

### 10.5. Warning vẫn không ngăn được threat trong khoảng chuyển đổi

Nếu chỉ warn Restricted, một Pod Baseline-compatible vẫn có thể chạy root. Đặt mục tiêu thời hạn chuyển đổi và các controls bù trừ; không diễn giải cảnh báo là mitigated risk.
## 11. Inventory: biết tất cả workload trước khi đánh giá mức sẵn sàng

Một lỗi migration thường gặp là chỉ kiểm Pods đang Running rồi kết luận policy sẽ không gây tác động. Trong thực tế cần inventory **mẫu khai báo được dùng để tạo Pods về sau**.

### 11.1. Phạm vi inventory

| Nhóm | Cần thu thập | Tại sao? |
|---|---|---|
| Namespaces | Owner, tier, PSA labels, versions, exemptions | Xác định hiệu lực policy |
| Pods hiện hữu | SecurityContext, OS, volumes, imageIDs, ownerReference | Baseline rủi ro thực |
| Deployments/ReplicaSets | Pod template, revision, rollout strategy | Pod creation về sau |
| StatefulSets | Template, PVC/ownership, restart constraints | Rollout/scale-out đặc thù |
| DaemonSets | Host mounts/namespaces, node pool | Thường có system exceptions |
| Jobs/CronJobs | Pod templates, schedule, time-limited tasks | Có thể không tạo Pod trong thời gian quan sát |
| Init/sidecar | Image, UID, capabilities, seccomp | Lỗi Pod do container phụ |
| Ephemeral debug | Quy trình debug và image profile | Có thể bị enforce chặn khi sự cố |
| GitOps/Helm/Kustomize | Values, overlays, chart versions | Nguồn thực để remediation |
| Windows workloads | Node OS, HostProcess, policy version | Kiểm soát PSS khác Linux |
| CI images / registry | Approved digests, trust policies | Rủi ro ngoài PSS nhưng ảnh hưởng readiness |

### 11.2. Đừng dựa vào số Pods để đo số vấn đề

Một Deployment 50 replicas có thể tạo 50 warnings giống nhau từ **một template**. Ngược lại, một CronJob chưa chạy trong cửa sổ quan sát có thể chứa template sai và tạo 0 warnings. Đo **số nguồn cấu hình độc lập** (controller template/chart/commit) và **số lần request** riêng.

### 11.3. Metadata tối thiểu

Mỗi finding nên có cluster, namespace, service owner, controller/Pod UID, source Git path/commit, policy level/version, violated fields, test time, severity, exception ID và ticket. Không lưu raw Secrets hoặc runtime tokens.

### 11.4. Inventory không có nghĩa ai cũng được đọc mọi tài nguyên

Dùng collector read-only với RBAC scoped theo nhiệm vụ; tránh cấp `secrets get/list` nếu chỉ cần PodSpec và controller metadata. Khi cần kiểm admission exemptions hoặc audit backend có thể cần platform admin cung cấp metadata đã redaction.

## 12. Phân loại findings: biến warning thành hành động cụ thể

Cảnh báo thường lặp lại nhưng có nhiều nguyên nhân:

| Nhóm vi phạm | Ví dụ | Remediation ưu tiên |
|---|---|---|
| Host privileges | `privileged: true`, `hostPID`, `hostNetwork`, `hostPath` | Cấm ở app namespace; tách system workload |
| UID/root | Thiếu `runAsNonRoot`, `runAsUser: 0` | Rebuild image/permissions, test non-root |
| Linux capabilities | Thiếu `drop: ["ALL"]`, thêm `NET_ADMIN` | Drop ALL, chỉ add tối thiểu được phép |
| Privilege escalation | `allowPrivilegeEscalation` không false | Set false; kiểm startup/setuid assumptions |
| Seccomp | Missing/Unconfined | RuntimeDefault, test syscalls |
| Volume type | hostPath trực tiếp hoặc volume ngoài allowed set | PVC/CSI/emptyDir/Secret chuẩn, review backend |
| Init/sidecar | Container phụ thiếu securityContext | Sửa từng container template |
| OS-specific | Linux fields áp sai Windows, HostProcess | Theo PSS version/OS và node configuration |
| Policy drift | Namespace label bị hạ, chart dependency đổi | RBAC/approval, pin release, reconcile |
| Unknown policy source | Violation từ webhook khác PSA | Xác định policy engine và policy ID |

### 12.1. Phân loại theo rủi ro, không chỉ số lượng

Một Pod có hostPath tới runtime socket có thể nghiêm trọng hơn 200 replicas thiếu `runAsNonRoot` vì hậu quả host compromise. Đặt severity theo host exposure, credential/data sensitivity, khả năng khai thác và tier workload.

### 12.2. Phân loại theo khả năng sửa

- **Quick config fix:** thêm seccomp RuntimeDefault, no privilege escalation và drop ALL nếu ứng dụng tương thích.
- **Image rebuild:** sửa `USER`, file ownership, startup scripts.
- **Architecture change:** daemon cần host networking hoặc hostPath; tách namespace/node role.
- **Platform dependency:** CSI/CNI/monitoring chart cần bản được vendor hỗ trợ.
- **Policy exception:** yêu cầu đặc biệt đã được chứng minh và có compensating controls.
- **False attribution:** warning đến từ request khác hoặc policy version khác; kiểm lại evidence.

### 12.3. Đóng finding cần evidence

Không đóng ticket vì “đã thêm vài trường YAML”. Phải chứng minh rendered manifest không vi phạm theo target PSS version, admission test PASS, new Pods được tạo và ứng dụng hoạt động.

## 13. Xác định root cause khi warning hiển thị trường bảo mật

Ví dụ cảnh báo giả lập:

```text
Warning: would violate PodSecurity "restricted:latest":
  allowPrivilegeEscalation != false
  unrestricted capabilities
  runAsNonRoot != true
  seccompProfile
```

Cảnh báo hiển thị có thể khác theo Kubernetes version và request type; không dựa vào chuỗi ví dụ như giao thức cố định.

### 13.1. Thiếu `runAsNonRoot`

Với Linux Restricted, phải cấu hình non-root phù hợp ở Pod/container level và tránh `runAsUser: 0`. Một image có entrypoint tự ghi vào `/root` hoặc sử dụng port thấp có thể cần chỉnh Dockerfile, user/group, thư mục dữ liệu và probes.

### 13.2. Thiếu `drop ALL`

Ở Restricted Linux, các containers cần `capabilities.drop: ["ALL"]` và chỉ được thêm quyền trong tập PSS cho phép, thường là `NET_BIND_SERVICE` nếu cần. Baseline không có cùng yêu cầu drop ALL.

### 13.3. Thiếu `allowPrivilegeEscalation: false`

Đặt ở securityContext từng container áp dụng. Không kỳ vọng một main container sửa đúng sẽ tự sửa init/sidecar/ephemeral containers khác.

### 13.4. Thiếu seccomp profile

`RuntimeDefault` thường là lựa chọn đơn giản cho ứng dụng, nhưng vẫn phải test trên node/runtime thực. `Localhost` cần profile hợp lệ được provision trên nodes. Không chuyển sang `Unconfined` để “dập warning”.

### 13.5. Không bỏ qua thông báo về container phụ

Warning thường có thể cho biết field bị lỗi nhưng không luôn xác định rõ Git source file. Liên kết Pod với controller, rendered chart/overlay và image artifact để sửa đúng nguồn.

## 14. Sửa tại nguồn: image, Pod template, chart và GitOps

### 14.1. Ví dụ securityContext Restricted cho Linux

```yaml
# MẪU FRAGMENT: áp dụng ở vị trí container tương ứng.
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
  seccompProfile:
    type: RuntimeDefault
```

**Lưu ý quan trọng:** `seccompProfile` và `runAsNonRoot` có thể đặt ở Pod-level và được kế thừa theo quy tắc; `allowPrivilegeEscalation` và `capabilities` đặt ở container-level. Mẫu trên minh họa các fields hợp lệ ở container-level; cần đặt đúng cấu trúc PodSpec/containers thật.

### 14.2. Vì sao không auto-remediate bằng cách thêm mọi trường?

- Image có thể không chạy non-root.
- Chức năng mạng có thể dựa vào capability đang dùng.
- RuntimeDefault seccomp có thể chặn syscall của app legacy.
- PVC permissions có thể cần `fsGroup`/StorageClass coordination.
- Debug tools hoặc init tasks có thể cần kiến trúc khác.
- Một mutation webhook có thể sửa spec không đúng ý định người phát hành.

Tự động đề xuất patch là hữu ích; **tự mutate production workload mà không test** có thể gây lỗi nghiệp vụ và khó quy trách nhiệm.

### 14.3. Sửa Helm/Kustomize trước khi sửa Pod đang chạy

Một Pod do Deployment/Helm quản lý có thể bị recreate theo source template cũ, làm lỗi quay lại. Cần sửa chart values, base/overlay và GitOps repository, sau đó render rồi test.

### 14.4. Phân biệt hardening bổ sung với yêu cầu PSS

`readOnlyRootFilesystem: true`, `automountServiceAccountToken: false`, resource limits, NetworkPolicy, image digest/signature và Secrets RBAC là các control hữu ích nhưng **không phải tất cả đều là điều kiện PSS Restricted**. Không dùng chúng để giải thích sai nguyên nhân của một warning PSS.

## 15. Giai đoạn CI advisory trước CI blocking

Giai đoạn cảnh báo không chỉ ở Kubernetes API server; CI/CD cần nhận cùng target policy để sửa lỗi sớm.

### 15.1. Kiến trúc gates

```mermaid
flowchart LR
    Git["Git / pull request"]
    Render["Render Helm/Kustomize"]
    Validate["Schema and PSS policy test"]
    Annotate["Advisory findings + owner"]
    Stage["Staging admission and rollout"]
    Signoff["Security/SRE release decision"]
    Enforce["Production enforced admission"]
    Observe["Audit and runtime verification"]
    Git --> Render --> Validate --> Annotate --> Stage --> Signoff --> Enforce --> Observe
```

### 15.2. CI advisory

- Render mọi biến thể Pod template dự kiến deploy.
- Chạy policy-as-code target Restricted, version pin tương thích.
- Ghi finding theo file/template/field, không chỉ một dòng warning.
- Tạo issue, owner, SLA, exception rationale.
- Báo vi phạm chưa được sửa nhưng **không fail** pipeline trong giai đoạn inventory đã phê duyệt.

### 15.3. CI blocking

Khi coverage và remediation đạt tiêu chí, chuyển rule thành hard gate ở protected branches hoặc promotion jobs. Việc này ngăn manifest không phù hợp đi tới production nhưng **không thay cluster admission**; người có API access ngoài pipeline vẫn có thể tạo Pod nếu thiếu PSA/webhooks.

### 15.4. Không đồng nhất static lint và runtime readiness

Một YAML có đủ securityContext có thể được admission chấp nhận nhưng application crash vì filesystem permissions. CI phải có integration tests; staging phải kiểm startup, probes, workload chức năng, storage và image pull.

### 15.5. Guardrail cho untrusted pull requests

Không đưa credentials production, kubeconfig admin hoặc registry push token vào job chạy mã từ fork/untrusted PR để “test policy”. Có thể dùng static/offline policy checks hoặc isolated test cluster với read-only/limited identities.

## 16. Server-side dry-run: công cụ hữu ích nhưng có giới hạn

`kubectl apply --dry-run=server` gửi request tới API server để đánh giá nhiều phần validation/admission mà không persist resource nếu được hỗ trợ. Nó giúp thử policy trước khi tạo resource thật.

Ví dụ trong namespace lab:

```bash
# Chỉ dùng manifest lab không chứa credentials.
kubectl apply --dry-run=server -f pod-restricted.yaml
```

### 16.1. Những gì có thể kiểm

- Schema/API server validation.
- Một số admission decisions theo configuration.
- PSA warnings/denials phù hợp request được gửi.
- Một số validating webhooks/policies hỗ trợ dry-run.

### 16.2. Những gì dry-run không chứng minh

- Image thực sự pull được.
- Node/scheduler có thể đặt Pod.
- Runtime supports Seccomp/LSM profiles.
- App process có quyền filesystem phù hợp.
- Deployment controller sau đó tạo Pods thành công.
- Service readiness hoặc SLO không bị tác động.
- Webhook không hỗ trợ dry-run sẽ xử lý giống production.

### 16.3. Không coi dry-run Deployment là dry-run Pod creation

PSA có thể cảnh báo controller template nhưng enforce cụ thể xảy ra ở Pod admission. Nếu muốn xác minh đầy đủ, dùng **Pod test trực tiếp** trong staging/lab và sau đó rollout controller thực tế trong môi trường được cấp quyền.

### 16.4. Cần đọc chính xác nguồn lỗi

Một dry-run `Forbidden` có thể do RBAC, PSA, image policy webhook hoặc policy khác. Đọc error detail, request resource và policy ID, không đánh đồng mọi lỗi với PSS Restricted.

## 17. Đo hiệu quả cảnh báo: metrics có ý nghĩa hơn tổng số sự kiện

### 17.1. Các chỉ số nên theo dõi

| Metric | Định nghĩa khuyến nghị | Rủi ro diễn giải |
|---|---|---|
| Coverage | % workloads/templates đã được test với target policy | Chỉ đếm Pods Running sẽ bỏ CronJobs |
| Unique violations | Số template/commit distinct không đạt | Không nhầm số replica events |
| Severity distribution | Host access/root/seccomp/volumes theo risk | Không coi mọi field có cùng hậu quả |
| Ownership | % findings có owner và due date | Ticket orphan làm cảnh báo vô ích |
| Time to remediate | Tuổi finding từ detect đến verified fix | Tránh đóng chỉ vì PR merged |
| Regression rate | Số template từng PASS nay fail | Chart/dependency upgrade có thể tái phát |
| Admission deny rate | Request bị enforce từ chối theo level/reason | Deny cao có thể do bot thử sai |
| Staging rollout success | % workloads tạo mới và Ready trên staging | Không suy từ dry-run alone |
| Exception count/age | Số exceptions còn hiệu lực và thời gian tồn tại | Ngoại lệ lâu dài tạo blind spot |
| Audit ingest coverage | % clusters/namespaces có dữ liệu audit phù hợp | Thiếu dữ liệu không nghĩa zero violations |

### 17.2. Không đặt mục tiêu “zero warning” bằng cách tắt cảnh báo

Nếu giảm `warn` từ Restricted xuống Privileged, count warnings có thể về 0 nhưng rủi ro không giảm. KPI phải có **target policy, version và coverage** ở mẫu số, không chỉ event rate.

### 17.3. Đo qua hai nguồn độc lập

Kết hợp **static/CI rendered manifest checks** (đầy đủ các templates) với **admission audit/warn** (hành vi requests thật). So sánh differences để tìm deployment path không qua CI hoặc workloads chưa được tạo lại.

## 18. Thiết kế dashboard cảnh báo không lộ thông tin nhạy cảm

Một dashboard tốt giúp trả lời: ai sở hữu violation, cần sửa gì, có thể chặn ở level nào và bao giờ chuyển mode.

### 18.1. Các trường nên có

- Cluster, namespace, tier, owner và contact.
- PSS target level/version/mode.
- Workload kind/name/template revision, Git commit/chart version.
- Violation category/field và severity.
- Last seen, count, distinct template ID và rollout status.
- Ticket, remediation PR, exception ID/expiry.
- Policy test result và date of last clean full test.
- Pending blockers: image rebuild, node/runtime profile, CSI/host agent.

### 18.2. Tách dữ liệu vận hành và thông tin nhạy cảm

Không đưa API tokens, raw Kubernetes Secret `data`, Docker registry passwords, private keys, dump environment, full command arguments hoặc stdout chứa secrets vào dashboard. PSA warnings là cấu hình Pod, nhưng annotations/image paths cũng có thể nhạy cảm; áp RBAC/retention phù hợp.

### 18.3. Theo dõi thay đổi namespace labels

Dữ liệu audit chỉ phản ánh đúng khi policy không bị hạ trái phép. Cần alert khi có thay đổi `pod-security.kubernetes.io/enforce`/`*-version` bất thường, cùng actor, approval ID và phiên bản trước/sau.

## 19. Đánh giá rủi ro khi chuyển enforce trên workload có tính sẵn sàng cao

Giai đoạn cảnh báo cần đánh giá **lúc nào Pod tiếp theo được tạo**, không chỉ health hiện tại.

### 19.1. Những trigger Pod creation

- Rolling Deployment update.
- Autoscaling HPA/VPA/replica changes.
- Node reboot, eviction, spot/preemptible node loss.
- StatefulSet recreation hoặc PVC migration.
- Job/CronJob đến lịch.
- Manual restart hoặc Pod deletion.
- CI/CD deploy hotfix.
- Admission vào ephemeral debug container.
- Disaster recovery restore hoặc chuyển region.

### 19.2. Vì sao một Pod legacy vẫn “xanh” không đủ

Khi namespace chuyển `enforce=restricted`, Pod cũ có thể tiếp tục chạy. Trong đợt scale-out, ReplicaSet tạo Pods mới thì bị từ chối. Dashboard application throughput ban đầu có thể không báo lỗi dù capacity margin đã thấp. Kiểm rollout/scheduling events và planned cold-path tests.

### 19.3. Chia giai đoạn theo SLO

- **Dev/test:** policy target và static checks ngay, cho phép experiments.
- **Staging:** enforce target sớm, chạy integration và recovery drills.
- **Canary production:** một namespace/service/tier được chọn, có rollback.
- **Production mở rộng:** promotion khi evidence coverage đủ, không còn unowned violations và incident runbook đã diễn tập.

### 19.4. Không dùng rollout SLO để biện hộ giữ một lỗ hổng nghiêm trọng

Nếu phát hiện privileged/hostPath không có business need, phải nhanh chóng chặn ở Baseline hoặc thông qua controls tương ứng. Chế độ quan sát dành cho migration có kiểm soát, không nhằm cho phép một vulnerability rõ ràng tồn tại vô hạn.

## 20. Checklist chuẩn bị GO/HOLD trước khi cưỡng chế

### 20.1. Những bằng chứng tối thiểu

1. Inventory đầy đủ namespaced workloads, controllers, CronJobs và critical sidecars.
2. Effective namespace and cluster PSA settings/exemptions đã được ghi nhận.
3. Mỗi violation có owner, remediation/exception và severity.
4. Policy target level/version được pin hoặc kế hoạch `latest` được kiểm thử.
5. Rendered templates trong Git/Helm/Kustomize pass policy test.
6. Direct Pod admission tests pass/fail đúng ở staging.
7. Controller-created Pods và rollout pass thực tế.
8. Test node replacement/scale-out/DR với images và credentials approved.
9. Runtime non-root, filesystem, seccomp, probes, network và storage hoạt động.
10. Platform agents cần host access có namespace/exception riêng.
11. Audit ingestion/alerting và rollback plan sẵn sàng.
12. Label mutation permissions được hạn và có change record.

### 20.2. Quyết định

| Trạng thái | Điều kiện | Hành động |
|---|---|---|
| **GO** | Coverage/functional tests đủ; no unapproved critical blockers | Chuyển enforce theo canary/phases |
| **HOLD** | Có violations chưa phân loại, thiếu evidence hoặc platform dependency | Tiếp tục warn/audit và remediation với deadline |
| **REMEDIATE NOW** | Host privileged nguy hiểm hoặc data exposure cao | Chặn hẹp sớm và incident/change response |
| **ROLLBACK** | Sau enforce xảy ra fail rollout gây tác động lớn | Rollback manifest/policy thay đổi **có phê duyệt** và preserve evidence |

Không đặt “zero warnings” bằng cách đổi target policy xuống mức dễ hơn. Nếu có exception, phải được audit, timebox và có compensating controls.
## 21. Mẫu Pod Linux Restricted để làm baseline đích

Một mục tiêu chuyển đổi cần có manifest tham chiếu **thực sự đáp ứng các kiểm soát PSS Restricted cốt lõi**, thay vì chỉ có mô tả chung.

```yaml
# CHỈ MINH HỌA/TRAINING — dùng image và digest approved khi triển khai thật.
apiVersion: v1
kind: Pod
metadata:
  name: restricted-lab-good
  namespace: training-policy
  labels:
    app: restricted-lab-good
spec:
  os:
    name: linux
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      imagePullPolicy: IfNotPresent
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
        readOnlyRootFilesystem: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

### 21.1. PSS controls và hardening ngoài PSS

- `runAsNonRoot: true` cùng `runAsUser` khác 0: đáp ứng yêu cầu non-root khi áp dụng.
- `allowPrivilegeEscalation: false`: chặn một số đường tăng quyền Linux.
- `capabilities.drop: ["ALL"]`: bắt buộc trong Linux Restricted.
- `seccompProfile.type: RuntimeDefault`: lựa chọn hợp lệ và tương thích thường gặp.
- Không host namespaces, hostPath, privileged hoặc hostPort: phù hợp với các nhóm kiểm soát liên quan.
- `readOnlyRootFilesystem: true`: tăng cường bảo mật, **không phải điều kiện PSS Restricted bắt buộc**.
- `automountServiceAccountToken: false`: giảm lộ API token khi không cần, **ngoài PSS**.
- CPU/memory requests/limits: quản trị tài nguyên, **ngoài PSS**.

### 21.2. Chưa phải bằng chứng image ứng dụng chạy tốt

Image `pause` phục vụ lab; app image thực tế có thể cần một UID khác, writable volume, ServiceAccount API token hoặc port. Phải test chức năng ứng dụng. Production nên dùng approved digest và kiểm image signer/SBOM/vulnerability policy riêng.

### 21.3. Khi Pod qua PSS nhưng runtime fail

Nếu filesystem permissions hoặc seccomp profile khiến process không chạy, đó là vấn đề runtime, không nên đổi `warn=restricted` về `privileged`. Điều chỉnh image ownership, mount permissions hoặc profile được duyệt rồi test.

## 22. Ví dụ một Pod Baseline hợp lệ nhưng còn cảnh báo Restricted

Để minh họa **sự khác biệt giữa cảnh báo và chặn**, dùng Pod đơn giản không xin host privileges nhưng thiếu các trường hardening Linux.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: baseline-only-lab
  namespace: training-policy
spec:
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      securityContext:
        privileged: false
```

### 22.1. Dự đoán trong namespace chuyển tiếp

Nếu namespace `enforce=baseline`, `warn=restricted` và `audit=restricted`, Pod trên **có thể được chấp nhận** nếu không vi phạm các điều kiện Baseline khác, nhưng nhận warning do thiếu non-root/no escalation/capability drop/seccomp của Restricted Linux.

### 22.2. Không sử dụng Pod này làm chuẩn production

Đây là **mẫu cố tình thiếu controls** để tạo tín hiệu trong lab. Không nên deploy vào môi trường có dữ liệu thật. Đừng coi Pod Running là evidence đạt Restricted.

### 22.3. Trường hợp chuyển enforce Restricted

Khi `enforce=restricted`, cùng một manifest có thể bị từ chối khi **create mới**, ngay cả nếu bản Pod tương tự đang Running từ trước. Kiểm error source và policy version.

## 23. Ví dụ một Pod bị Enforce Baseline từ chối

Một Pod khai hostPath và hostPID nhằm kiểm thử đường deny; chỉ dùng với server-side dry-run trong lab.

```yaml
# KHÔNG TẠO POD THẬT.
apiVersion: v1
kind: Pod
metadata:
  name: rejected-hostaccess-lab
  namespace: training-policy
spec:
  hostPID: true
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      volumeMounts:
        - name: host
          mountPath: /host
  volumes:
    - name: host
      hostPath:
        path: /
```

### 23.1. Kết quả kỳ vọng

Ở `enforce=baseline` hoặc `restricted`, PSA có thể trả denial liên quan `hostPID` và `hostPath`. Nếu request fail do RBAC hoặc file không tồn tại, đó **không phải** bằng chứng PSA đã hoạt động.

### 23.2. Không kiểm bằng cách hạ policy xuống Privileged

Nếu cần test PSS, dùng dry-run hoặc test admission trong namespace lab có policy thích hợp. Việc đổi label namespace thật sang Privileged chỉ để tạo Pod nguy hiểm là một cách kiểm thử không chấp nhận được.

## 24. Enforce vs warn trên Deployment: bài học quan trọng cho CI

Một Deployment `payments-api` có thể có Pod template thiếu `seccompProfile`. Khi developer apply controller resource:

1. API server có thể chấp nhận Deployment object.
2. PSA warn/audit có thể sinh finding theo template tương ứng.
3. ReplicaSet controller tiến hành tạo Pod mới.
4. PSA enforce Restricted có thể deny Pod creation.
5. Deployment có desired replicas nhưng available replicas thấp hoặc 0.
6. Team chỉ xem `kubectl apply` thành công sẽ bỏ sót sự cố.

### 24.1. Chuỗi trách nhiệm

```mermaid
sequenceDiagram
    participant D as Developer/CI
    participant A as API server + admission
    participant C as Deployment/ReplicaSet controller
    participant E as Events/Audit
    D->>A: Apply Deployment with Pod template
    A-->>D: Saved; optional warning on template
    A->>E: Audit annotations if configured
    C->>A: Create Pod from template
    alt Pod violates enforced PSS
        A-->>C: Forbidden (PodSecurity violation)
        C->>E: FailedCreate event / controller status
    else Pod accepted
        A-->>C: Pod stored
        C->>E: Pod readiness / rollout status
    end
```

### 24.2. Check đúng kết quả

CI/CD cần xác minh cả:

- Manifest/policy check trên rendered Pod template.
- API admission response/warnings khi apply.
- ReplicaSet/Job controller events.
- Pods mới xuất hiện.
- Pod status và readiness probes.
- Runtime và application SLO sau rollout.

### 24.3. Ghi nhận version thực

Nếu warning đến từ `restricted:v1.34` nhưng enforce đang `baseline:v1.34`, report phải nêu rõ. Một thay đổi label sau đó có thể khiến behavior khác trên các lần tạo Pod tiếp theo.

## 25. Tích hợp thực hành vào GitOps mà không để drift

GitOps có thể quản lý namespaces, workloads và policies trong version control. Đây là nơi hiệu quả để đưa kết quả warn/audit thành remediation có review.

### 25.1. Quy trình khuyến nghị

- Issue/ticket gắn với namespace, controller, rendered manifest và policy version.
- PR sửa image/Pod securityContext/volume type ở source-of-truth.
- CI render tất cả overlays/environments và chạy policy checks.
- Security reviewer kiểm khác biệt quyền và unknown dependency.
- Merge protected branch; GitOps reconcile staging.
- Test Pod create + readiness + audit.
- Promote rollout production khi meets gate.
- Giám sát policy drift và exceptions.

### 25.2. Cảnh báo phải đến được nơi có người sửa

Chỉ hiện Warning vào terminal của một operator rồi biến mất sau 24 giờ không đủ. Pipeline nên xuất structured finding hoặc link tới report và tạo owner. Không nên spam mỗi replica event thành ticket độc lập.

### 25.3. Bảo vệ Namespace labels như policy code

Một PR ứng dụng không nên tự đổi `enforce=restricted` sang `privileged` hoặc kéo `*-version` về quá cũ để qua kiểm thử. Namespace policy changes cần CODEOWNERS/platform approval, RBAC hạn sửa trực tiếp và audit tất cả live mutations.

## 26. Quản lý ngoại lệ khi chưa thể cưỡng chế Restricted

Không phải mọi workload legacy có thể chuyển ngay. Nhưng exception không nên biến thành “một namespace Privileged chung cho các trường hợp khó”.

### 26.1. Hồ sơ ngoại lệ tối thiểu

| Trường | Nội dung |
|---|---|
| Exception ID | Mã duy nhất có thể audit |
| Owner/approver | Service owner + security/platform reviewer |
| Scope | Cluster/namespace/workload/image digest/node pool |
| Violation | Field và lý do chính xác |
| Risk | Host access, secrets, network/data exposure |
| Compensating controls | RBAC, node isolation, signed images, monitoring |
| Planned removal | Deadline, remediation PR và review cycle |
| Verification | Test trong target policy/exception route |
| Detection | Audit/alert khi xuất hiện workload khác sử dụng exception |

### 26.2. Phân loại ngoại lệ

- **Tạm thời với app legacy:** có deadline sửa image/chart, giữ Baseline enforce và Restricted warn/audit.
- **System agent cần host privileges:** tách namespace platform được quản trị, Pod policy đặc biệt và node trust boundaries.
- **Khẩn cấp/break-glass:** short-lived identity, incident ticket, review và revoke.
- **Vendor tool chưa hỗ trợ Restricted:** lập compatibility roadmap hoặc đổi công cụ; không cho exemption vô thời hạn nếu không có owner.

### 26.3. PSA exemptions cần hiểu cơ chế riêng

PSA có thể cấu hình exemptions trong admission configuration theo username, runtimeClass hoặc namespace. Một exemption có thể bỏ qua các kiểm soát PSA tương ứng và rất nhạy cảm; đây không đơn giản là một annotation trên Pod. Phải đánh giá cluster-level blast radius và có control bù trừ.

### 26.4. Không dùng “audit-only” vô hạn như ngoại lệ mặc định

Một violation có owner và thời hạn rõ khác một namespace bị để `enforce=privileged` vô thời hạn. Báo cáo migration phải theo dõi số ngày còn lại và người duyệt exception, không dùng warning count thấp làm bằng chứng bỏ qua rủi ro.

## 27. Khi ngoại lệ bắt buộc: hệ thống agent và node-level operations

Network plugins, storage agents, node diagnostics và host monitoring có thể yêu cầu cấu hình vượt Baseline/Restricted.

### 27.1. Câu hỏi cần review

1. Tại sao Pod cần `hostNetwork`, `hostPID` hoặc `hostPath`?
2. Có thể thay bằng API/interface read-only không?
3. Có cần `privileged: true` hay đủ permission cụ thể?
4. Có đường truy cập runtime socket, kubelet credentials, host secrets không?
5. Có thể chạy riêng node pool/namespace/RuntimeClass được không?
6. Image có pinned digest, signer, provenance và repository approved không?
7. ServiceAccount có quyền tối thiểu không?
8. Network egress và external endpoints được hạn không?
9. Ai có quyền patch DaemonSet và namespace policy?
10. Audit/monitoring hậu quả host access đã đủ chưa?

### 27.2. Vai trò của warn/audit với system workloads

Cảnh báo Restricted trên một system namespace có thể có findings được mong đợi, không phải lý do xóa. Nhưng cần **biết chính xác những field nào là exception được duyệt**, alert mọi trường hợp mới và không cho một system agent nhận nhiều quyền hơn mức vendor/architecture cần.

### 27.3. Đừng biến ngoại lệ thành permission “một lần mở, mọi người dùng”

Chỉ vì Namespace thuộc platform không có nghĩa mọi service team đều được tạo Pods trong đó. RBAC và namespace tenant isolation vẫn quan trọng.

## 28. Rollback khi mới bật enforce gây ảnh hưởng

Một rollback an toàn thường ưu tiên **rollback manifest/image/chart** về phiên bản có securityContext hợp lệ. Hạ admission policy là phương án nhạy cảm hơn, phải được phê duyệt và giới hạn.

### 28.1. Runbook khi rollout bị deny

1. Dừng rollout tiếp theo; không xóa Pods healthy trước khi đánh giá.
2. Xác định namespace policy level/version và denied fields.
3. Xác định ai/CI/controller gửi request, Git commit và source chart.
4. Kiểm Pod template và previous known-good revision.
5. Nếu có thể, sửa/rollback manifest để thỏa policy đang enforce.
6. Nếu không thể và outage nghiêm trọng, kích hoạt emergency approval, giới hạn scope/time và giám sát chặt.
7. Preserve audit events và rollout history; không xóa evidence.
8. Re-test new Pod creation, readiness, scale-out và node replacement.
9. Reconcile namespace labels/permissions, thu hồi emergency access.
10. Viết postmortem, thêm negative test regression.

### 28.2. Tại sao hạ policy nguy hiểm?

Nếu `enforce=restricted` bị đổi sang `privileged`, trong thời gian mở có thể xuất hiện các Pod privileged/hostPath từ actor khác. Khôi phục label không tự evict Pod đã được tạo trong khoảng trống đó. Do đó rollback admission có thể tạo **khoảng thời gian phơi bày** cần điều tra.

### 28.3. Rollback cũng cần kiểm version

Một policy pin `v1.34` có thể khác `latest`. Khi rollback chỉ một mode/version, ensure metadata và decision record chính xác, không tạo trạng thái enforce/warn/audit mâu thuẫn ngoài ý muốn.

## 29. Đường vượt qua cảnh báo và cưỡng chế cần được kiểm

Ngay cả khi PSA được triển khai tốt, threat model vẫn phải bao gồm người có quyền thay policy hoặc triển khai qua đường khác.

| Đường có thể ảnh hưởng | Rủi ro | Kiểm soát |
|---|---|---|
| `patch/update namespaces` | Hạ enforce hoặc thay version | Platform RBAC, policy lock, audit |
| `create/patch Pods` | Gửi PodSpec rủi ro | PSA/validating admission |
| `patch Deployments` | Đổi template sau CI | GitOps, admission, audit |
| `pods/ephemeralcontainers` | Thêm debugger quyền cao | RBAC, PSA, debug image policy |
| Cluster admission exemptions | Một namespace/identity bypass PSA | Admin-only review, audit, scope |
| Node/SSH/SSM | Có thể thao tác runtime ngoài API | PAM/JIT, node isolation |
| Docker/containerd socket | Quản trị host/runtime | Không mount cho app, socket ACL |
| RuntimeClass/OS features | Khác policy assumptions | Node policies và versioned tests |
| Missing audit backend | Không nhìn thấy findings | Telemetry SLO, gap alerts |
| Untrusted CI job | Có thể sửa manifests/tokens | Protected branches, scoped identities |

### 29.1. Tránh “chỉ cần có cảnh báo là đủ”

Một user có quyền hạ Namespace level có thể tạo Pod nguy hiểm rồi đổi lại labels. Giai đoạn warn/audit phải được bảo vệ bằng RBAC và monitoring policy changes, không chỉ tập trung remediation của app.

### 29.2. Admission không thấy hoạt động ngoài Kubernetes API

Nếu node admin dùng container runtime socket để chạy workload trực tiếp trên host, PSA không thể mặc định kiểm đường đó. Cần hardening node, audit và runtime controls.

## 30. Kiểm soát vận hành khi tăng mức policy

### 30.1. Quyền thay labels phải tách khỏi quyền deploy app

Operator deploy service không mặc định có quyền `patch namespaces` hay sửa admission exemptions. Policy owner/security reviewer và deployment owner là vai trò khác nhau.

### 30.2. Không dùng tài khoản chung cho emergency changes

Dùng per-user identity, MFA, JIT và reason/ticket; audit ai đổi mode/version và lúc nào. Shared kubeconfig admin làm mất accountability và dễ để credentials trong CI artifact.

### 30.3. Trách nhiệm bảo trì

- **Platform team:** admission configuration, namespace labels, cluster policy versions.
- **Application owner:** sửa image/container securityContext và chart templates.
- **Security:** risk severity, exceptions, guardrails và audit alerts.
- **SRE:** rollout readiness, SLO, incident response và rollback.
- **CI/GitOps team:** source-of-truth, policy-as-code checks và protected deployments.

### 30.4. Không sao chép nguyên một mẫu Restricted vào mọi app mà bỏ test

Một app cần PVC, writable cache, ephemeral debugging hoặc OS-specific config. Restricted có các controls bắt buộc, nhưng manifest được triển khai phải phù hợp runtime/node và nhu cầu hợp pháp; test chức năng sau khi chỉnh quyền là điều kiện bắt buộc.
## 31. Kết hợp cảnh báo ở cluster và cảnh báo trong CI: khác “độ bao phủ”

### 31.1. CI thấy ý định triển khai

Khi chart/manifest được render từ Git commit, policy scanner có thể kiểm nhiều variants trước khi chúng xuất hiện trên cluster. Điều này giúp bắt một CronJob không chạy trong vài tuần hoặc một overlay DR ít dùng.

Nhưng CI chỉ thấy những gì **đi qua pipeline**. Một operator dùng API trực tiếp, một controller/operator tự sinh Pod template hoặc một chart khác source có thể không nằm trong các tests hiện tại.

### 31.2. Cluster audit thấy hoạt động thật

PSA warnings/audit phản ánh requests đi qua API server đúng admission configuration và exemptions. Nó giúp phát hiện đường triển khai thực mà CI không quan sát. Tuy nhiên một workload đã tồn tại mà chưa tạo request mới có thể không phát warning lặp lại.

### 31.3. Cần phép đối chiếu

| Kiểm chứng | CI/static | API admission | Runtime |
|---|---|---|---|
| YAML schema | Có | Có thể có | Không |
| PSS target level/version | Có nếu tool cấu hình đúng | Có theo effective namespace | Không trực tiếp |
| Existing templates chưa submit | Có nếu nằm trong source | Không nhất thiết | Có thể quan sát Pods đã chạy |
| Direct API mutation ngoài GitOps | Không | Có | Có thể thấy hậu quả |
| Image pull và start | Không chắc | Không kiểm startup | Có |
| File ownership/permission | Test image nếu có | Không kiểm toàn bộ | Có |
| SLO và business behavior | Integration tests nếu có | Không | Có |
| Admission exception/path bypass | Cần platform config | Thể hiện trên effective requests | Không tự giải thích |

### 31.4. Mục tiêu kiểm chứng

Một chính sách sẵn sàng cưỡng chế khi **source manifests + API admission + runtime verification** có coverage nhất quán. Nếu một nguồn thiếu dữ liệu, report phải ghi `UNKNOWN`/`NOT TESTED`, không chuyển thành PASS.

## 32. Policy engine bổ sung: warn, audit và dry-run không cùng semantics ở mọi sản phẩm

Ngoài PSA, tổ chức có thể dùng ValidatingAdmissionPolicy, validating webhooks hoặc các policy engines để kiểm image allowlist, signer, labels, host settings, capabilities hoặc Secrets references.

### 32.1. Cảnh báo ở các cơ chế khác

- Một ValidatingAdmissionPolicy có thể được cấu hình qua các actions tương ứng như Deny/Warn/Audit tùy Kubernetes API version và policy binding.
- Một validating webhook có thể allow/deny và trả warnings tùy implementation; cấu hình `failurePolicy` quyết định cách xử lý một số lỗi kết nối/webhook, **không** biến một `Deny` hợp lệ thành `Warn`.
- Kyverno hoặc Gatekeeper có cơ chế audit/background/validation/reporting theo phiên bản và cấu hình; không mặc định chúng ghi data hay thực thi giống PSA.

### 32.2. Không dựng policy production từ YAML giả lập

Ví dụ biểu diễn **ý định**, không phải schema áp dụng trực tiếp:

```yaml
# POLICY-INTENT PSEUDOCODE — KHÔNG apply trực tiếp.
policy_rollout:
  target: "pods with high privileges"
  observation:
    advisory: true
    audit: true
  enforcement:
    enabled_for:
      - canary-namespaces
  require:
    - owner
    - evidence_of_remediation
    - expiry_for_exceptions
  report:
    - namespace
    - workload_template
    - policy_version
    - violation_fields
```

Để thực thi phải dùng schema chính thức và version đã kiểm của engine được chọn; chỉ cho platform/security owner cập nhật admission webhooks/bindings.

### 32.3. Không nhầm `failurePolicy: Ignore` với “chỉ cảnh báo”

`failurePolicy` của webhook xử lý những tình huống webhook **không gọi được hoặc lỗi thuộc nhóm được áp dụng**; nó không phải một chế độ quan sát cho mọi finding. Nếu cần giai đoạn audit-only, hãy dùng action/reporting semantics tương ứng của chính policy engine.

### 32.4. Fail-open hay fail-closed?

Đối với policy có tác động supply-chain/privileged host access, mất webhook có thể tạo cửa sổ bỏ qua kiểm soát nếu fail-open; fail-closed có thể gây outage khi webhook down. Cần review availability, timeout, replica count, audit và game-day trước khi production enforce. **PSA tích hợp** có availability/trust boundary khác webhook bên ngoài; không áp cùng một giả định triển khai cho chúng.

### 32.5. Cảnh báo quy định về image khác cảnh báo PSS

Một Pod có `seccompProfile` và non-root đúng vẫn có thể dùng image unsigned. PSS không cảnh báo image signing/registry ACL một cách mặc định. Gắn finding với policy engine và policy ID đúng để người sửa không nhầm nguồn.

## 33. Phân biệt cảnh báo có thể sửa bằng YAML với rủi ro phải đổi kiến trúc

### 33.1. Lỗi thường sửa bằng manifest

- Thiếu `seccompProfile.type: RuntimeDefault`.
- Thiếu `allowPrivilegeEscalation: false`.
- Thiếu `capabilities.drop: ["ALL"]`.
- Đặt sai `securityContext` ở Deployment metadata thay vì Pod template.
- Một sidecar không khai `runAsNonRoot` hợp lệ.
- Namespace `warn-version` không khớp target release.

Các fixes trên vẫn cần test actual process and manifests, không auto-apply mù quáng.

### 33.2. Lỗi cần image rebuild

- Image `USER root` do entrypoint cần truy cập file root-owned.
- Package/setup script chạy ở runtime và cần quyền ghi /etc hoặc /usr.
- Ứng dụng dùng port thấp và security assumptions cũ.
- Filesystem cache/log không có path writable cho UID mới.

Sửa Dockerfile, ownership và execution model trong build stage; không kéo runtime privilege lên để bù.

### 33.3. Lỗi cần thay kiến trúc

- Daemon cần `hostNetwork`, `hostPID` hoặc hostPath.
- Worker cần runtime socket quản lý container khác.
- Một agent cần đọc filesystem của nhiều Pods trên node.
- Một app muốn chạy privileged để gắn kernel module hoặc thiết bị host.

Những nhiệm vụ này có thể thuộc platform/node admin, không nên chạy chung với business application namespace. Cảnh báo là tín hiệu để review kiến trúc và trust boundary.

## 34. Tình huống thực tế 1: Helm chart cập nhật tạo thêm sidecar

**Sự kiện:** Team payments dùng chart `v2`. Ở phiên bản mới, vendor thêm telemetry sidecar; main app đã Restricted nhưng sidecar thiếu seccomp và capabilities drop.

### 34.1. Quan sát

- PR chỉ đổi chart version.
- CI kiểm Dockerfile của main app nhưng chưa render toàn bộ chart variants.
- Staging Namespace `warn=restricted` ghi warnings.
- Production vẫn `enforce=baseline` nên chart có thể deploy.
- Nếu chuyển `enforce=restricted` ngay, Pods mới của Deployment có thể bị deny.

### 34.2. Sửa đúng

1. Render Helm chart với production values.
2. Xác định sidecar container trong `spec.template.spec`.
3. Thêm/chọn vendor-supported securityContext cho sidecar.
4. Kiểm UID, writable mounts và profile compatibility.
5. Chạy static PSS checks, server dry-run và real staging rollout.
6. Sau khi mọi template variant pass, mới promote enforcement.
7. Pin chart version trong lock/release process.

### 34.3. Bài học

Cảnh báo hiệu quả nhất khi gắn trực tiếp với **rendered artifact** và owner của dependency, không chỉ source Dockerfile.

## 35. Tình huống thực tế 2: Enforce thành công nhưng outage xuất hiện sau node loss

**Sự kiện:** Namespace `payments` được chuyển sang `enforce=restricted`. Mọi Pods cũ đang Running. Sau sự cố node, ReplicaSet phải tạo lại Pods nhưng không thành công do init container `runAsUser: 0`.

### 35.1. Nguyên nhân

PodSecurity Admission không tự xóa tất cả Pods cũ khi policy đổi. **Pod create mới** mới bị enforce theo policy hiện hành. Team đã kiểm “current Pods healthy” thay vì kiểm “Pod template can be recreated”.

### 35.2. Khắc phục

- Dùng `warn/audit=restricted` và inventory cả init containers trước thay đổi.
- Test rollout/rescheduling staging và recovery paths.
- Sửa permission management: `fsGroup` khi storage hỗ trợ, build image với đúng ownership hoặc controlled migration job.
- Kiểm ReplicaSet events và desired/available replicas.
- Nếu sự cố production: rollback manifest nếu có thể, bảo vệ audit evidence và dùng emergency exception có approval nếu thật cần.

### 35.3. Bài học

Bộ tiêu chí “cảnh báo đã sạch” phải bao gồm khả năng **tạo lại workload sau lỗi node/DR**, không chỉ số warnings hiện tại.

## 36. Tình huống thực tế 3: team đổi Namespace policy để ẩn warning

**Sự kiện:** Một team thấy nhiều warnings Restricted trong CI, bèn đổi Namespace `warn=privileged` hoặc hạ `enforce` để dashboard “xanh”.

### 36.1. Lỗi quản trị

Đổi target của phép đo làm số findings giảm, nhưng Pod vẫn có quyền cũ. Nếu người dùng có quyền sửa namespace label, họ còn có thể tạo privileged Pods trong khoảng thời gian policy yếu và giữ chúng khi label được nâng lại.

### 36.2. Biện pháp

- Quản lý Namespace labels trong protected GitOps repo.
- RBAC giới hạn `patch/update namespaces`.
- Alert mọi thay đổi `pod-security.kubernetes.io/*` kèm actor/ticket.
- Kiểm policy drift so với target desired state.
- Giữ independent audit/CI baseline, tránh phụ thuộc một dashboard.
- Review những Pod đã được tạo trong thời gian policy yếu.

### 36.3. Bài học

Không chấp nhận “giảm số cảnh báo” bằng cách thay định nghĩa kiểm tra. Mục tiêu phải là **giảm cấu hình rủi ro đã được xác minh**, với cùng target policy/version.
## 37. Lab A — Đọc hiệu lực chế độ PSA mà không thay cluster

> **Loại lab:** read-only, phù hợp cluster training. Không đọc Secrets hoặc thay namespace labels.

### 37.1. Mục tiêu

Xác định mức/phiên bản của các chế độ enforce, warn và audit; phân biệt namespace labels với cluster-wide defaults/exemptions.

### 37.2. Lệnh quan sát

```bash
kubectl get namespace training-policy --show-labels

kubectl get namespaces \
  -L pod-security.kubernetes.io/enforce \
  -L pod-security.kubernetes.io/warn \
  -L pod-security.kubernetes.io/audit

kubectl auth can-i patch namespaces
kubectl auth can-i create pods -n training-policy
```

Nếu namespace `training-policy` không tồn tại thì nhận `NotFound`; không tạo/đổi namespace trong lab read-only này.

### 37.3. Bảng kết quả cần điền

| Thuộc tính | Giá trị quan sát | Nguồn |
|---|---|---|
| Cluster version | ... | Platform metadata |
| Namespace enforce | ... | Namespace labels/cluster default |
| Namespace warn | ... | Namespace labels/cluster default |
| Namespace audit | ... | Namespace labels/cluster default |
| Mỗi mode PSS version | ... | Labels/admission configuration |
| Exemptions liên quan | ... | Platform owner |
| Có quyền patch Namespace? | yes/no | `can-i` |
| Audit backend hoạt động? | verified/unknown | Platform telemetry |

### 37.4. Câu hỏi và đáp án

**Nếu Namespace không có warn label, có thể khẳng định cluster hoàn toàn không cảnh báo?** Không; cần kiểm admission defaults và effective configuration, không suy từ một label thiếu.

**Nếu user có `patch namespaces`, có rủi ro gì?** Có thể thay đổi policy level/version; phải kiểm permissions, approval và audit.

## 38. Lab B — Thiết lập namespace chuyển tiếp trong sandbox

> **Loại lab:** thay đổi cấu hình namespace. Chỉ dùng namespace mới do học viên sở hữu; không dùng namespace production hay namespace hệ thống.

### 38.1. Chuẩn bị

Xác nhận quyền tạo Namespace, không trùng namespace của nhóm khác, cluster có PSA phù hợp và không có exemptions vô hiệu hóa kiểm tra. Nếu cluster lab đã tạo Namespace, bỏ qua bước tạo thay vì xóa resource cũ.

```bash
# Chỉ trong cluster lab được cấp quyền.
kubectl create namespace training-policy

kubectl label namespace training-policy \
  pod-security.kubernetes.io/enforce=baseline \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted \
  --overwrite
```

`kubectl create namespace` có thể trả AlreadyExists; đây không phải lý do xóa namespace để thử lại. Ghi cluster context trước khi thực thi bằng quy trình lab được duyệt.

### 38.2. Kiểm chứng

```bash
kubectl get namespace training-policy --show-labels
kubectl -n training-policy get pods
```

Ghi levels và policy versions đang có. Nếu cluster dùng admission configuration đặc biệt, hỏi platform owner để xác minh effective setting.

### 38.3. Kết quả mong đợi

- Enforce Baseline đang chặn cấu hình host privilege nguy hiểm theo PSS.
- Warn/Audit Restricted phát hiện các Pods chưa đáp ứng Restricted khi request phù hợp.
- Chưa có chứng cứ rằng **tất cả** workload đã sẵn sàng Restricted chỉ bằng việc đặt labels.
- Không dùng lệnh này với namespace chứa người dùng khác.

## 39. Lab C — Negative test: Baseline từ chối Pod dùng hostPID

> **Loại lab:** chỉ **server-side dry-run**, không tạo Pod hostPID thật.

### 39.1. Manifest test

Giả sử nội dung file `bad-hostpid.yaml` trong workspace riêng của lab:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: bad-hostpid
  namespace: training-policy
spec:
  hostPID: true
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
```

### 39.2. Request thử

```bash
kubectl apply --dry-run=server -f bad-hostpid.yaml
```

### 39.3. Điều cần quan sát

- Request được tạo trong namespace nào?
- Có denial viện dẫn `PodSecurity` và `host namespaces` không?
- Client có thêm warning từ `warn=restricted` không?
- Nếu gặp Forbidden vì RBAC, có thể kết luận PSA hoạt động không?
- Nếu gặp NotFound namespace/file, đó là lỗi nào?

### 39.4. Đáp án

Khi `enforce=baseline` thực sự áp dụng và không có exemption, Pod có `hostPID: true` bị từ chối. RBAC Forbidden, missing file, thiếu namespace hoặc webhook error **không** chứng minh negative test PSS PASS. Ghi đúng response và effective policy/version.

## 40. Lab D — Baseline cho phép nhưng Restricted cảnh báo

> **Loại lab:** server-side dry-run, không cần tạo Pod thật.

### 40.1. Manifest purposely incomplete

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: baseline-incomplete
  namespace: training-policy
spec:
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      securityContext:
        privileged: false
```

### 40.2. Thực hiện

```bash
kubectl apply --dry-run=server -f baseline-incomplete.yaml
```

### 40.3. Kết quả mong đợi

Khi Baseline enforce, Restricted warn/audit, Pod trên có thể đáp ứng Baseline nhưng **thiếu các yêu cầu Linux Restricted** như non-root, no privilege escalation, drop ALL và seccomp. Client có thể nhận warning, nhưng request không bị từ chối **chỉ vì Restricted warning**.

### 40.4. Câu hỏi

- Nếu kết quả dry-run exit 0 nhưng có warning, có được triển khai production chưa?
- Nếu policy target là Restricted, nhóm nào cần sửa?
- Nếu không thấy warning, có thể do những nguyên nhân nào?
- Làm cách nào chứng minh audit mode cũng hoạt động?

### 40.5. Đáp án

Không được coi dry-run Baseline PASS là Restricted PASS. Kiểm effective modes/version, client warning support và audit backend. Sửa manifest/image ở source rồi test lại. Không dùng số warnings bằng 0 khi audit backend mất dữ liệu để tuyên bố sẵn sàng.

## 41. Lab E — Làm cho manifest đáp ứng Restricted và kiểm lại

> **Loại lab:** kiểm YAML và dry-run; chỉ tạo Pod thật trong namespace lab đã được duyệt.

### 41.1. Manifest tham khảo

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: restricted-good
  namespace: training-policy
spec:
  os:
    name: linux
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
```

### 41.2. Nhiệm vụ

1. Chạy static PSS check theo target Restricted PSS version.
2. Chạy `kubectl apply --dry-run=server` trong lab.
3. Nếu được duyệt, đặt `enforce=restricted` trong namespace thử và kiểm Pod creation thực.
4. Kiểm `runAsUser`, `runAsNonRoot`, `capabilities` và `seccompProfile`.
5. Kiểm image pull và startup riêng khỏi admission.
6. Ghi event, response, policy version và test outcome.

### 41.3. Đáp án

Về các thuộc tính PSS chính của Linux, Pod này phù hợp Restricted trong policy version tương ứng nếu không có các violations khác. Nhưng image startup/registry availability hoặc admission plugins bổ sung có thể gây fail; không nói “PSS PASS ⇒ workload healthy”.

## 42. Lab F — Controller object được nhận, Pod tạo sau đó thất bại

> **Loại lab:** có thể thực hành hoàn toàn bằng phân tích events giả lập; không cần tạo workload production.

### 42.1. Tình huống

Một Deployment có Pod template thiếu `capabilities.drop: ["ALL"]` trong namespace `enforce=restricted`. Operator thực hiện `kubectl apply` và nhận thành công, nhưng desired replicas 2, available replicas 0.

### 42.2. Lệnh điều tra read-only

```bash
kubectl -n training-policy get deployments,replicasets,pods

kubectl -n training-policy get events \
  --sort-by=.metadata.creationTimestamp

kubectl -n training-policy describe deployment payments-api
```

### 42.3. Nhiệm vụ

- Xác định có ReplicaSet nào được tạo?
- Có `FailedCreate`/PodSecurity errors không?
- Pod template trong `spec.template.spec` có đủ Restricted controls không?
- Có phải rollout error do registry auth hoặc scheduling không?
- Vì sao `kubectl apply` success không phải acceptance criterion?

### 42.4. Đáp án

Vì PSA enforce trên **Pod creation** không nhất thiết từ chối controller object ngay, ReplicaSet có thể fail khi tạo Pod. Fix ở rendered Deployment template/GitOps source, test Pod creation và rollout real, không chỉ apply command status.

## 43. Lab G — Ghép findings từ CI và API audit thành một backlog

> **Loại lab:** phân tích bảng dữ liệu giả lập, không cần truy cập log thật.

### 43.1. Dữ liệu giả lập

| ID | Nguồn | Namespace | Workload | Vi phạm | Lần thấy |
|---|---|---|---|---|---:|
| F01 | CI chart render | `prod-payments` | payments-api | Missing seccomp | 1 |
| F02 | PSA audit | `prod-payments` | payments-api | Missing seccomp | 80 |
| F03 | PSA audit | `prod-orders` | orders-worker | Root init container | 9 |
| F04 | CI only | `prod-orders` | monthly-cleanup CronJob | `hostPath` | 1 |
| F05 | PSA audit | `platform-tools` | node-agent DaemonSet | `hostNetwork` | 6 |

### 43.2. Nhiệm vụ

1. Nhóm F01+F02 thành một issue về template/release.
2. Không để số events 80 tự khiến F02 thành “80 bugs”.
3. Đặt severity F04 `hostPath` theo threat model dù CronJob chưa chạy.
4. Xác định F05 là exception system agent có owner/approval hay vi phạm ngoài mong đợi.
5. Đặt owner, issue ID, target PSS version, remediation deadline.
6. Định nghĩa điều kiện closure: PR merged + rendered policy test PASS + rollout verification.

### 43.3. Kết quả mẫu

Backlog nên có ít nhất bốn unique workload issues (payments, orders-worker, monthly-cleanup, node-agent), trong đó F01/F02 là cùng vấn đề. Severity không chỉ dựa vào event count; phơi bày host là trọng tâm.

## 44. Lab H — So sánh pin version và `latest` trước upgrade

> **Loại lab:** chỉ thiết kế test matrix, không sửa cluster production.

### 44.1. Kịch bản

Một namespace `enforce=baseline`, `warn=restricted` đang dùng `latest`; platform team chuẩn bị upgrade control plane. Một phần workload Linux dùng AppArmor custom profile, vài workloads Windows có HostProcess requirements.

### 44.2. Nhiệm vụ

- Xác định Kubernetes server/current/target versions.
- Đọc PSS changes giữa current và target trong official docs của phiên bản liên quan.
- Test rendered Pods của Linux và Windows riêng.
- Chạy target PSS static checks và staging warn/audit.
- Xác định violation mới do semantics policy, không phải do image change.
- Đặt owner/remediation cho chart versions và runtime profiles.
- Cân nhắc pin `warn-version` ở target hỗ trợ để quan sát sớm, trong khi `enforce` ổn định.
- Chỉ nâng `enforce-version` sau khi tests và SLO gates đạt.

### 44.3. Đáp án

`latest` có thể thay đổi khi nâng cluster; pin version giảm surprise nhưng phải được nâng có kế hoạch. Một Pod đang Running không chứng minh khả năng tạo Pod mới ở target policy. Phải test đúng PSS level, version và OS.

## 45. Lab I — Viết quyết định GO/HOLD từ dashboard giả lập

> **Loại lab:** đánh giá tình huống, không thao tác cluster.

### 45.1. Báo cáo đầu vào

```text
Target: Restricted v1.N
Enforce now: Baseline v1.N
Warn/Audit: Restricted v1.N

Workload templates inventoried: 120/120
Templates static-tested: 114/120
Unowned findings: 3
Critical hostPath finding: 1
Staging rollout success: 110/114
CronJobs tested: 2/12
Audit backend ingestion: intermittent
Exception reviews overdue: 2
```

### 45.2. Hãy ra quyết định

Chọn GO, HOLD hoặc ROLLBACK nếu đang enforce; viết lý do và action plan.

### 45.3. Đáp án mẫu

**HOLD**: coverage chưa đủ (6 templates chưa test), còn unowned findings, critical hostPath, CronJobs chưa được kiểm đầy đủ, audit ingestion mất ổn định và exception overdue. Cần xử lý các điểm này, lập chứng cứ trước khi enforce Restricted trên toàn bộ namespace.

### 45.4. Tiêu chí cải thiện

- Zero unreviewed critical violations.
- 100% critical templates/rendered variants được kiểm.
- Staging rollout/scale-out test đạt.
- Audit pipeline khỏe hoặc gap được đánh giá với controls bù trừ.
- Exception owner/expiry rõ.
- Có rollout window, canary và rollback runbook.

## 46. Lab J — Tabletop: xử lý outage sau khi bật enforce Restricted

> **Loại lab:** mô phỏng incident, không thay production policy.

### 46.1. Kịch bản

Sau khi đổi Namespace `enforce=restricted`, current Pods vẫn healthy. Một node failure làm controller tạo Pods mới; chúng bị deny vì init container UID 0. Có người đề xuất ngay lập tức hạ policy sang Privileged.

### 46.2. Nhiệm vụ nhóm

1. Xác nhận denial do PSA bằng ReplicaSet events.
2. Đối chiếu namespace labels, versions và exception config.
3. Xác định source manifest/commit, old known-good revision.
4. Tìm đường sửa init ownership/`fsGroup`/image mà không hạ policy.
5. Nếu business outage nghiêm trọng, xác định approval cho emergency change.
6. Đánh giá rủi ro nếu hạ Namespace level, ai khác có thể tạo Pods trong khoảng đó.
7. Định nghĩa audit evidence và how to inspect newly created Pods after restore.
8. Xác minh new Pod creation, readiness, service SLO và registry auth.
9. Đặt thời hạn thu hồi exception, postmortem/automation regression test.
10. Xác định tại sao warn/audit trước đó không phát hiện/init job chưa chạy.

### 46.3. Kết quả mong đợi

Không chọn Privileged làm mặc định. Ưu tiên rollout manifest đã được sửa/test hoặc known-good compliant version. Emergency exception phải hẹp, có approval, timebox, audit và kiểm hậu quả. Lessons learned đưa CronJob/init/DR path vào pre-enforcement coverage.
## 47. Quy trình kiểm tra sau khi chuyển từ cảnh báo sang enforce

Việc đổi Namespace label chưa kết thúc migration. **Cưỡng chế chỉ được coi thành công khi các nguồn tạo Pod thực sự hoạt động.**

### 47.1. Các nhóm kiểm hậu triển khai

| Nhóm | Cần quan sát | Điều kiện PASS |
|---|---|---|
| Namespace metadata | Enforce/warn/audit levels và versions | Đúng change record |
| API admission | Pod create success và intended denials | Mức được duyệt, denial đúng lý do |
| Controllers | ReplicaSet/StatefulSet/DaemonSet/Jobs | Không FailedCreate ngoài kế hoạch |
| Runtime | Pods new/canary Ready | Image pull, seccomp, UID, storage hoạt động |
| Scale-out | New replicas/node replacement | Pod creation/recovery thành công |
| Security exceptions | Exempt actor/workload | Đúng scope, có owner, expiry và audit |
| Audit pipeline | PSA annotations và action events | Ingestion/retention hoạt động |
| CI/CD | Rendered templates, policy tests | Không có release path bypass |
| Business SLO | Latency, availability, error rate | Không có regression ngoài ngưỡng |

### 47.2. Thời điểm kiểm

- Ngay sau đổi labels: kiểm effective namespace config và một test Pod an toàn.
- Sau canary rollout: kiểm new Pod creation, readiness, logs, service SLO.
- Trong rollout mở rộng: theo dõi controllers/FailedCreate và denied requests.
- Sau scale-out/new node: test recovery path.
- Sau nâng Kubernetes/chart version: revalidate target PSS semantics.

### 47.3. Không nhầm “chưa phát hiện denial” với “không có lỗi”

Một CronJob chưa chạy hoặc workload chưa recreate có thể chưa phát deny. Ghi test coverage cụ thể; mọi đường tạo Pod chưa được test là một unknown, không phải PASS.

## 48. Checklist từ quan sát đến cưỡng chế

### Chuẩn bị và kiểm hiệu lực

- [ ] Xác định PSS target level, version, cluster/server version, Linux/Windows scope.
- [ ] Ghi effective Namespace `enforce`, `warn` và `audit`.
- [ ] Cluster PSA defaults và exemptions đã được platform owner review.
- [ ] Không có untrusted user được tự do hạ Namespace labels hoặc sửa exemption.
- [ ] CI/GitOps nguồn manifest và chart versions được kiểm soát.
- [ ] Audit pipeline hoạt động và có retention/access controls phù hợp.
- [ ] Có alert khi enforcement mode/version bị downgrade trái phép.

### Thu thập cảnh báo và phân loại

- [ ] Inventory bao phủ Pods, Deployments, StatefulSets, DaemonSets, Jobs/CronJobs.
- [ ] Rendered manifests bao gồm init/sidecar/ephemeral workflows.
- [ ] Mọi finding gắn owner, source commit, policy level/version và ticket.
- [ ] Dedupe theo template/source, không coi mỗi replica event là bug độc lập.
- [ ] Phân loại severity dựa vào host/credential/data exposure.
- [ ] Có remediation deadline hoặc documented timeboxed exception.
- [ ] Platform agents cần host privileges nằm trong phạm vi được quản trị riêng.
- [ ] Không có critical/unreviewed privilege escalation path bị bỏ qua.

### Remediation

- [ ] Image và Dockerfile hỗ trợ non-root/runtime permissions khi cần.
- [ ] Linux Restricted khai no privilege escalation, drop ALL và seccomp hợp lệ.
- [ ] Host namespaces, hostPath, hostPort và extra capabilities đã được review theo PSS.
- [ ] Volume types và storage/secret access được kiểm độc lập.
- [ ] Helm/Kustomize/GitOps rendered templates đã được sửa ở source.
- [ ] Không dùng namespace Privileged để che lỗi ứng dụng.
- [ ] Mọi exception có approver, owner, scope, expiry và controls bù trừ.

### Kiểm thử và rollout

- [ ] Static policy checks chạy theo target version trên mọi production variants.
- [ ] Server-side dry-run trong staging/lab phù hợp.
- [ ] Negative tests xác nhận Pod vi phạm được deny khi enforce, không phải fail do RBAC.
- [ ] Positive tests xác nhận compliant Pod được nhận.
- [ ] Controller-created Pods thực sự được tạo và Ready.
- [ ] Cả Linux/Windows, init, sidecar và debug paths được kiểm theo scope.
- [ ] Node replacement, scale-out, CronJob và DR scenarios được kiểm.
- [ ] Image pull, storage, seccomp/runtime, probes và SLO đạt.
- [ ] Có canary, rollback owner, incident communication và change window.
- [ ] Không tuyên bố PASS dựa vào Running Pods cũ hoặc warning count = 0.

### Sau cưỡng chế

- [ ] PSA modes/versions đúng expected và được bảo vệ khỏi drift.
- [ ] Admission deny/event alerts được giám sát.
- [ ] Exceptions được review và thu hồi đúng hạn.
- [ ] CI blocking gate bảo vệ paths triển khai mới.
- [ ] Có review sau cluster upgrade hoặc chart dependency change.
- [ ] Có post-incident improvement khi rollout bị từ chối ngoài dự kiến.

## 49. Mẫu báo cáo quyết định GO/HOLD/ROLLBACK

```text
POLICY-ROLLOUT-ID:
Service / namespace / cluster:
Environment and owner:
Kubernetes API version:
Target PSS level / version:
Current enforce level / version:
Current warn level / version:
Current audit level / version:
Admission defaults / exemptions reviewed by:
Namespace label mutation RBAC reviewed by:

Total workload templates / unique source variants:
Templates policy-tested / coverage percent:
Linux templates / Windows templates:
Controller kinds covered:
Init / sidecar / ephemeral debug coverage:
High/critical violations:
Unowned violations:
Remediation PRs and image digests:
Approved exception IDs, owners, expiry dates:
Last clean observation window:
PSA audit ingestion status:
CI advisory/blocking gate status:
Server-side dry-run outcomes:
Positive and negative Pod admission tests:
Real staging Pod creation/rollout tests:
Scale-out / node replacement / DR test outcomes:
Service SLO baseline and canary results:

Decision: GO / HOLD / REMEDIATE NOW / ROLLBACK
Decision rationale:
Approvers (platform / app / security / SRE):
Change window:
Canary scope:
Rollback trigger and method:
Audit evidence IDs:
Post-enforcement verification:
Follow-up owners and due dates:
```

### 49.1. Hướng dẫn điền

- Không ghi raw Secrets, kubeconfigs, API tokens hoặc terminal dumps.
- Dùng `UNKNOWN` khi thiếu evidence và không tính thiếu dữ liệu là PASS.
- Nếu cần exception, ghi rõ **ai** chấp nhận rủi ro và **bao giờ** review, không dùng “được chấp thuận miệng”.
- Ghi policy version cho cả warn/audit/enforce; một câu “Restricted enabled” chưa đủ phục vụ điều tra.

## 50. Những ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| “Đã bật warn nghĩa là Pod vi phạm bị chặn.” | Warn chỉ cảnh báo, enforce mới chặn ở điểm áp dụng. |
| “Audit mode tự tạo dashboard.” | Cần API audit backend, ingest, storage và detector. |
| “Một warning là một lỗi duy nhất.” | Nhiều events có thể từ một Pod template. |
| “Không có warning nghĩa là tất cả Pods compliant.” | Có thể không có request mới, thiếu coverage hoặc backend mất dữ liệu. |
| “Chỉ cần đợi một tuần rồi bật enforce.” | Cần test coverage/owner/remediation và rollout evidence. |
| “Enforce Baseline tương đương Restricted.” | Baseline không bắt buộc toàn bộ non-root/seccomp/drop ALL. |
| “Warn Restricted với enforce Baseline luôn từ chối.” | Có thể cho phép Baseline-compatible Pod và cảnh báo Restricted. |
| “Deployment apply thành công thì Pod chắc chắn Running.” | Pod do controller tạo sau đó có thể bị admission deny. |
| “Pod cũ Running chứng minh policy mới an toàn.” | Pod mới sau scale-out/rollout có thể bị deny. |
| “Dry-run pass chứng minh app khỏe.” | Dry-run không kiểm startup, image pull, storage và SLO thật. |
| “Static lint thay thế cluster admission.” | API direct deploy/other controllers có thể bypass pipeline. |
| “Cluster audit thay thế static policy scan.” | Audit không thấy mọi template chưa submit lại. |
| “Đổi warn target sang Privileged làm môi trường an toàn.” | Làm giảm findings do tiêu chuẩn đo yếu đi. |
| “Hạ namespace policy rồi đổi lại không nguy hiểm.” | Pod tạo trong lúc policy yếu có thể tồn tại. |
| “Có thể dùng root init container miễn main non-root.” | Restricted đánh giá init containers cùng các controls liên quan. |
| “readOnlyRootFilesystem là yêu cầu PSS Restricted.” | Đây là hardening bổ sung, không phải PSS Restricted bắt buộc. |
| “Với PSA Restricted thì images đã được ký và scan.” | PSS không kiểm image signer/SBOM/CVE. |
| “Protected Namespace labels không cần RBAC.” | Người sửa label có thể hạ mức enforcement. |
| “PSA và mọi webhook có cùng failurePolicy semantics.” | PSA tích hợp và external webhooks khác nhau. |
| “Webhook failurePolicy Ignore nghĩa cảnh báo thay vì chặn.” | Đó là xử lý một số lỗi gọi webhook, không phải chế độ Warn. |
| “Pin PSS version là an toàn mãi mãi.” | Cần nâng định kỳ và kiểm thay đổi chính sách. |
| “Windows Pods phải dùng nguyên Linux securityContext.” | PSS có kiểm soát OS-dependent theo version. |
| “Có thể bỏ qua CronJobs không chạy trong cửa sổ audit.” | Chúng có thể fail khi đến lịch sau enforce. |
| “Một exception Privileged cho mọi apps là tiện nhất.” | Blast radius lớn, vi phạm least privilege. |
| “Zero denied requests chứng minh bảo mật tốt.” | Có thể không có new Pod creates hoặc policy bị vô hiệu. |

## 51. Câu hỏi tự đánh giá và đáp án

**Câu 1.** Warn khác enforce ở điểm nào?  
**Đáp án:** Warn không tự từ chối request, chỉ cung cấp warning; enforce mới deny Pod không phù hợp ở điểm kiểm theo policy.

**Câu 2.** Audit mode của PSA cần gì để hữu ích?  
**Đáp án:** API audit logging, ingestion, retention, access controls và correlation với workload owners.

**Câu 3.** Có thể cùng lúc `enforce=baseline` và `warn=restricted` không?  
**Đáp án:** Có; đó là mô hình quan sát Restricted trong khi vẫn chặn các cấu hình trái Baseline.

**Câu 4.** Một Pod Baseline-compatible nhưng không non-root có thể được tạo trong namespace chuyển tiếp không?  
**Đáp án:** Có thể, nếu không vi phạm các policies enforce khác; Restricted warning/audit có thể vẫn báo lỗi.

**Câu 5.** `kubectl apply` thành công với Deployment chứng minh Pods sẽ được tạo không?  
**Đáp án:** Không; controller có thể bị enforce từ chối khi tạo Pod, cần kiểm ReplicaSet/Pod events.

**Câu 6.** Namespace chuyển Restricted có tự xóa tất cả Pod cũ không?  
**Đáp án:** Không; các Pods mới khi rollout/reschedule/scale-out có thể bị deny, vì vậy phải test các đường đó.

**Câu 7.** Vì sao cần static CI scan cùng API audit?  
**Đáp án:** Static scan thấy templates chưa được submit; API audit thấy requests thực ngoài pipeline. Hai nguồn bổ sung nhau.

**Câu 8.** Tại sao không dùng số warnings làm metric duy nhất?  
**Đáp án:** Số replicas, mức phát sinh request và mất logs làm biến dạng count; phải dedupe theo template và kiểm coverage.

**Câu 9.** Một warning `seccompProfile` nên sửa bằng cách nào?  
**Đáp án:** Khai RuntimeDefault hoặc Localhost hợp lệ và test runtime/node; không bật Unconfined để né warning.

**Câu 10.** Vì sao thêm `runAsNonRoot` có thể làm app crash?  
**Đáp án:** Image/file ownership hoặc startup scripts có thể dựa UID 0; cần rebuild/test compatibility.

**Câu 11.** `readOnlyRootFilesystem: true` có phải PSS Restricted bắt buộc?  
**Đáp án:** Không; đó là hardening bổ sung hữu ích.

**Câu 12.** Tại sao không hạ policy sang Privileged để debug?  
**Đáp án:** Tăng quyền cho nhiều workloads trong namespace, tạo khoảng bypass khó kiểm; dùng quy trình exception/JIT riêng.

**Câu 13.** PSA có tự kiểm image signature và SBOM không?  
**Đáp án:** Không; cần supply-chain/image admission controls riêng.

**Câu 14.** Nhãn `latest` có tác động gì khi nâng Kubernetes?  
**Đáp án:** Target PSS semantics có thể thay đổi; cần staging tests và consider pinning với migration plan.

**Câu 15.** Tại sao quyền `patch namespaces` nhạy cảm?  
**Đáp án:** Có thể thay enforce level/version và cho phép tạo Pod nguy hiểm trong giai đoạn policy yếu.

**Câu 16.** Negative test bị Forbidden do RBAC có chứng minh PSA deny đúng không?  
**Đáp án:** Không; cần error nêu policy/field vi phạm và authorization đủ để exercise admission.

**Câu 17.** Vì sao một CronJob chưa chạy có thể là blocker?  
**Đáp án:** Nó có thể chứa Pod template chưa tương thích, chỉ fail khi đến lịch sau enforce.

**Câu 18.** External webhook `failurePolicy: Ignore` có phải audit-only không?  
**Đáp án:** Không; đó là behavior trong một số lỗi gọi webhook, khác với action/reporting audit-only.

**Câu 19.** Khi nào được GO chuyển Restricted?  
**Đáp án:** Khi inventory/test coverage đầy đủ, critical findings được xử lý/ngoại lệ duyệt, staging/Pod rollout và recovery tests đạt, audit/rollback/approvals sẵn sàng.

**Câu 20.** Khi mới enforce và có outage, hành động ưu tiên?  
**Đáp án:** Xác định denial, rollback/sửa manifest compliant nếu khả thi, giữ evidence; chỉ dùng policy exception/hạ level khi được phê duyệt và có giới hạn scope/time.

## 52. Thuật ngữ trọng tâm

- **PSS:** Pod Security Standards, chuẩn cấu hình Pod.
- **PSA:** Pod Security Admission, admission controller tích hợp áp PSS.
- **Privileged/Baseline/Restricted:** ba mức PSS từ ít đến nhiều hạn chế.
- **Warn:** mode trả warning với vi phạm mà không tự block.
- **Audit:** mode gắn thông tin vi phạm vào Kubernetes audit events theo configuration.
- **Enforce:** mode từ chối Pod violations ở điểm áp dụng.
- **Advisory/Observation:** giai đoạn phát hiện nhưng chưa chặn theo target policy.
- **Admission controller:** thành phần kiểm request API trước khi resource được lưu.
- **Namespace label:** metadata chọn PSA mode/level/version.
- **Policy version pinning:** ràng buộc quy tắc PSS theo phiên bản cố định.
- **Policy-as-code:** mô tả và test policies trong source control/pipeline.
- **Server-side dry-run:** API validation/admission thử nghiệm không persist resource.
- **Rendered manifest:** YAML hoàn chỉnh sau Helm/Kustomize/templating.
- **Violation/finding:** mục cấu hình không đáp ứng policy target.
- **False negative/coverage gap:** trường hợp vi phạm tồn tại nhưng chưa được kiểm/thu thập.
- **Exception:** ngoại lệ có scope, owner, reason và review.
- **Compensating control:** kiểm soát bổ sung giảm rủi ro còn lại.
- **Break-glass:** quy trình đặc quyền khẩn cấp và được audit.
- **Canary enforcement:** bật gate cho nhóm workload/namespace nhỏ trước.
- **RBAC:** phân quyền Kubernetes API.
- **Pod template:** mô tả Pod bên trong Deployment/StatefulSet/DaemonSet/Job.
- **Init/sidecar/ephemeral containers:** containers ở các vai trò/vòng đời khác nhau của Pod.
- **RuntimeDefault seccomp:** profile lọc syscall theo default CRI/runtime.
- **Capability drop ALL:** bỏ mọi Linux capabilities, chỉ thêm ngoại lệ được policy cho phép.
- **Non-root:** chạy process không dùng UID 0 khi được yêu cầu.
- **HostPath/hostPID/hostNetwork:** quyền host exposure thường bị PSS Baseline/Restricted hạn.
- **Policy drift:** cấu hình thực tế lệch desired/policy version.
- **GO/HOLD/ROLLBACK:** quyết định triển khai có dựa trên evidence.
- **SLO:** mục tiêu mức dịch vụ phục vụ đánh giá rủi ro release.

## 53. Tài liệu tham khảo chính thức

Đối chiếu tài liệu theo **Kubernetes/PSS version và policy engine** của cluster:

- Kubernetes — Pod Security Admission: https://kubernetes.io/docs/concepts/security/pod-security-admission/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Enforce PSS with Namespace Labels: https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/
- Kubernetes — Enforce PSS using Pod Security Admission: https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-admission-controller/
- Kubernetes — Migrate from PodSecurityPolicy: https://kubernetes.io/docs/tasks/configure-pod-container/migrate-from-psp/
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Validating Admission Policy: https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/
- Kubernetes — Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Seccomp: https://kubernetes.io/docs/tutorials/security/seccomp/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Audit: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — Ephemeral Containers: https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/
- Kubernetes — Debug Running Pods: https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/
- Kyverno documentation: https://kyverno.io/docs/
- OPA Gatekeeper documentation: https://open-policy-agent.github.io/gatekeeper/website/docs/

Những ví dụ v1.34 và YAML `policy_rollout` trong bài chỉ minh họa; kiểm version cluster và schema của công cụ trước khi áp dụng. Các lệnh ghi có thể ảnh hưởng namespace lab, nên cần quyền/approval; không thử việc hạ production policy chỉ để quan sát kết quả.

## 54. Tổng kết: cảnh báo để tạo bằng chứng, cưỡng chế để giữ ranh giới

**Warn/audit là bước chuyển tiếp có giá trị khi được dùng để đo khoảng cách từ cấu hình hiện tại đến mức chính sách mong muốn.** Nó cho developer cơ hội sửa image và Pod templates trước khi controller không thể tạo Pod, đồng thời giúp platform/security team phân loại rủi ro, exceptions và dependencies.

Tuy nhiên, cảnh báo không thay được policy enforcement. Một thiết kế trưởng thành cần kết nối các khâu:

1. **Biết rõ mục tiêu:** level/version cụ thể, không dùng “bảo mật hơn” như một yêu cầu mơ hồ.
2. **Giữ nền an toàn:** enforce Baseline sớm ở app namespaces nếu tương thích, song song warn/audit Restricted.
3. **Quan sát đủ:** inventory controllers/CronJobs/sidecars, CI rendered variants và API audit.
4. **Sửa tại nguồn:** Dockerfile/image permissions, chart/Deployment templates và workloads đặc quyền cần tách riêng.
5. **Phân loại ngoại lệ:** owner, scope, expiry, compensating controls; không hạ chính sách cả namespace vì một tool.
6. **Đo readiness có căn cứ:** coverage, positive/negative tests, staging rollout, node replacement/DR và service SLO.
7. **Cưỡng chế theo pha:** canary, change approval, protected namespace labels và rollback runbook.
8. **Duy trì liên tục:** audit policy drift, CI blocking gates, incident reviews và test lại khi Kubernetes/chart/runtime đổi phiên bản.

**Thông điệp cốt lõi:** Mục đích của chế độ cảnh báo **không phải kéo dài trạng thái không chặn**, mà là tạo đủ dữ liệu, ownership và thử nghiệm để việc chuyển sang cưỡng chế vừa **giảm quyền thực sự**, vừa **không phá vỡ khả năng triển khai, scale-out và phục hồi của workload**. Bảo mật triển khai tốt là một vòng lặp có bằng chứng từ source đến API admission và runtime, không phải một nhãn Kubernetes được bật một lần rồi bỏ quên.






