# Thay thế workload hoặc node từ nguồn đã được kiểm chứng

> **Chương:** Ứng phó sự cố  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Một image container đã được quét lỗ hổng, phát hành SBOM, ký và đưa vào registry vẫn có thể bị khai thác khi chạy. Khi phát hiện Pod, container runtime hoặc node có dấu hiệu bị xâm nhập, câu hỏi quan trọng không chỉ là **“làm sao cho dịch vụ chạy trở lại?”** mà còn là **“có thể tin tưởng nguồn khôi phục, danh tính và hạ tầng vừa thay thế hay không?”**. Bài học hướng dẫn thiết kế quy trình thay thế workload hoặc node theo nguyên tắc nguồn đã kiểm chứng, có bảo toàn chứng cứ, thu hồi thông tin xác thực, kiểm an toàn dữ liệu và xác minh sau khôi phục.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **containment**, eradication, recovery, revalidation và post-incident review; hiểu tại sao `kubectl delete pod` hay restart container không tự xóa được nguyên nhân xâm nhập.
2. Chọn ranh giới cần thay thế: process/container, Pod, Deployment/Job, node pool, cluster hay cloud account theo **threat model và bằng chứng**.
3. Định nghĩa **known-good workload source** bằng Git release/commit, build provenance, OCI image digest, chữ ký/attestation, SBOM, vulnerability policy và cấu hình triển khai đã phê duyệt.
4. Giải thích cách xác thực nguồn node: base image/AMI/golden image, image builder và build attestations, kernel/CRI/kubelet/CNI/CSI, cloud launch template, node identity và bootstrap chain.
5. Thực hiện thay thế workload trong Kubernetes qua controller/GitOps với canary/rolling rollout, admission, readiness và rollback **không quay lại bản đã bị xác định là bị xâm nhập**.
6. Lập kế hoạch cordon/drain, quarantine, destroy/reprovision node an toàn, đặc biệt với PodDisruptionBudget, DaemonSet, local volumes, PVC/CSI, IAM, kubelet certificates và rủi ro split-brain.
7. Bảo vệ chứng cứ và dữ liệu, xử lý Secret/token/KMS/service identity đã có thể bị lộ; tránh trả workload mới vào cùng trust boundary đã bị chiếm.
8. Thực hành lab offline và trên `kind` sandbox để kiểm manifest/digest, rollout/recovery, node drain/scheduling và bảng quyết định node rebuild.
9. Xây runbook có owner, điều kiện go/no-go, kiểm thử âm/dương, bằng chứng hoàn tất, giám sát hậu sự cố và checklist production.

**Phạm vi và an toàn:** Học viên không chạy lệnh phá hủy trên production. Tất cả ví dụ `kubectl apply`, `cordon`, `drain` hoặc `kind delete cluster` chỉ áp dụng cho cluster `kind` **mới, riêng, do chính học viên tạo** và xác minh tên/context. Các trường hợp nghi compromised node trong production là **runbook có phê duyệt và giám sát của SRE/Security/Cloud**, không phải lệnh thực hành tự chạy. Không đọc ServiceAccount JWT/Secret values, không mount runtime socket/hostPath, không dùng privileged Pods và không chạy mã khai thác container escape.

## 1. Khôi phục dịch vụ khác khôi phục độ tin cậy

Một incident có thể bắt đầu từ dependency RCE, image bị thay, Kubernetes ServiceAccount token bị lộ, cấu hình Pod đặc quyền hoặc node OS/runtime compromise. Kubernetes có thể tự tạo Pod mới khi Pod cũ chết; **self-healing** hữu ích cho tính sẵn sàng nhưng **không** khôi phục security trust nếu Pod mới vẫn dùng image lỗi, config cũ hay credentials đã bị chiếm.

Ba ví dụ:

- **Image bị sửa trong registry dưới tag mutable:** `kubectl delete pod` tạo Pod mới và có thể kéo chính image đã bị tráo. Cần kiểm digest, signer/provenance và registry policy trước khi thay.
- **ServiceAccount token bị sao chép:** Pod mới sạch vẫn có thể dùng cùng identity/quyền; token/session bị lộ có thể còn hiệu lực. Cần thu hồi/rotate thích hợp và điều tra audit sử dụng.
- **Node bị nghi root/kernel compromise:** Thay Pod trên **cùng node** không bảo đảm an toàn; host có thể thao túng runtime, volumes, logs và containers mới. Cần quarantine/reprovision node từ nguồn đáng tin và đánh giá phạm vi rộng hơn.

### 1.1. Các giai đoạn ứng phó

| Giai đoạn | Mục đích | Ví dụ trong môi trường container |
| --- | --- | --- |
| **Detect & triage** | Đánh giá tín hiệu, tác động, phạm vi và confidence | API audit bất thường, host LSM alert, image digest drift |
| **Containment** | Ngăn tiếp tục gây hại mà vẫn cân nhắc chứng cứ | Chặn egress, revoke IAM, cách ly node theo incident plan |
| **Preservation** | Giữ log/evidence có provenance | Kubernetes audit, Pod spec/digest, host/CRI logs, cloud events |
| **Eradication** | Loại bỏ nguyên nhân và persistence | Xóa artifact/image đáng ngờ khỏi đường phát hành, vá CI/registry |
| **Recovery** | Tái tạo workloads/nodes từ nguồn đủ tin cậy | Pull đúng signed digest, provision node từ golden image |
| **Validation** | Chứng minh control và chức năng đã phục hồi | Sig verification, PSA, readiness, egress, storage, SLO |
| **Lessons learned** | Ngăn tái diễn, giảm thời gian phát hiện | Thêm admission test, IAM guardrail, rebuild drill |

Không nhất thiết mọi bước tuyến tính tuyệt đối: containment khẩn có thể đi trước thu thập đầy đủ vì nguy cơ đang tiếp diễn. Nhưng phải **ghi lý do và tác động forensic** khi quyết định xóa/drain ngay.

### 1.2. Thang độ tin cậy của nguồn khôi phục

Một nguồn được gọi là **known-good** chỉ theo **những điều đã kiểm**:

1. **Có danh tính**: artifact/commit/image/node image được định danh bằng hash/digest bất biến, không chỉ tag hay tên bản phát hành.
2. **Có xuất xứ**: signer, builder identity, Git/release approval, attestation và trust roots được kiểm từ nguồn độc lập.
3. **Có nội dung được phép**: SBOM, vulnerability/malware/config policy, dependencies và quyết định release trong cửa sổ được duyệt.
4. **Có môi trường tin cậy**: registry, CI runners, signing keys, GitOps controller, kubelet/CRI/node bootstrap không thuộc cùng vùng bị nghi chiếm quyền.
5. **Có kiểm sau tạo**: chạy đúng image digest, Pod security, IAM, runtime handler, Node Ready/attestation nếu áp, application behavior và metrics đạt yêu cầu.

**Digest đúng nhưng builder bị chiếm không đủ; chữ ký đúng nhưng signer bị lộ cũng không đủ.** Tính đáng tin là kết luận dựa trên threat model, bằng chứng và phạm vi compromise.

### 1.3. Biểu đồ nguồn và ranh giới

~~~mermaid
flowchart TB
  G["Source Git + reviewed commit"] --> B["Trusted build / SBOM / provenance"]
  B --> I["OCI image digest + signature"]
  I --> R["Registry / digest resolution"]
  R --> A["Admission + GitOps release policy"]
  A --> P["New Pod / workload identity"]
  N["Verified node image + bootstrap identity"] --> K["Kubelet / CRI / CNI / CSI"]
  K --> P
  S["Approved Secret / IAM / data access"] --> P
  P --> V["Health + security validation + audit"]
  V --> C{"Go / No-Go"}
~~~

Chỉ xác minh nhánh image mà bỏ nhánh node/identity/storage có thể trả workload sạch vào nơi không đáng tin. Ngược lại node được rebuild đúng nguồn nhưng Pod kéo image tag mutable vẫn chưa có **end-to-end recovery assurance**.

## 2. Chọn phạm vi thay thế theo mức nghi ngờ

### 2.1. Ma trận quyết định ban đầu

| Tình huống | Bằng chứng điển hình | Thường cần thay gì? | Cần kiểm thêm |
| --- | --- | --- | --- |
| App lỗi logic sau release | App traces, release diff, Pod Ready, không có IOC security | Revert/fix **workload release** qua pipeline | Image/config, DB migrations, SLO |
| Image build/dependency bị phát hiện có mã độc | Artifact scan, signed provenance bất thường, runtime behavior | Image/workloads sử dụng digest đó; kiểm registry/build | Signing key, CI runner, mọi node/tenant đã chạy |
| Container RCE nhưng chưa có evidence host escape | App exploit indicators, process/network evidence | Contain affected workload, deploy patched **known-good** release | Secrets, SA tokens, lateral movement, node trust |
| ServiceAccount/cloud credential bị lộ | API audit, external token use, log leakage | Thu hồi/rotate identity/session **và** workload nếu cần | RBAC/IAM, token TTL, consumers, stored copies |
| Container có hostPath/runtime socket và attacker dùng | Host/runtime alerts, suspicious PodSpec, API audit | Workload, **node nghi bị ảnh hưởng**, credential scope | Host compromise, co-located Pods, data |
| Kubelet/CRI/kernel compromise đáng tin | Host forensics, suspicious runtime behavior, node attestation failure | Quarantine, **reprovision node/pool** từ nguồn đáng tin | Node credentials, guest/host/kernel, control plane |
| Signing/CI/registry bị chiếm | Compromised builder/key, forged signature, registry changes | Quarantine release pipeline; **không dùng nguồn cũ** | Root of trust, signer revocation, independent rebuild |
| Control plane / cluster-admin compromise | API audit, etcd/cluster credentials, admission bypass | Có thể cần **cluster/control-plane recovery** thay vì chỉ node | IAM, admission, etcd backups, multi-cluster scope |
| Cloud management account bị chiếm | Cloud audit, IAM policy drift, unauthorized instances | Re-establish trust ở **cloud account/project/org** | KMS/STS, image store, node provisioning, logs |

Đây là gợi ý phân loại, **không thay incident commander**. Khôi phục từ bản “đã từng chạy ổn” không đủ nếu bản đó chứa lỗ hổng exploitable hoặc nguồn ký/build đã bị xâm nhập.

### 2.2. Trường hợp không nên chỉ restart Pod

Không coi `kubectl rollout restart deployment` hoặc `kubectl delete pod` là đủ nếu:

- Image đang trỏ tag mutable không xác định digest và provenance.
- Stateful volume chứa dữ liệu bị chỉnh sửa hoặc malware persistence.
- Token IAM/ServiceAccount, registry credentials, DB credentials đã có thể bị lộ.
- Node kernel/CRI, kubelet hoặc host path bị nghi chiếm quyền.
- Cơ chế admission/GitOps controller bị thay đổi, khiến Pod mới không còn đúng policy.
- Không có bằng chứng image “good” khác với image “compromised” ở nguồn trust độc lập.

### 2.3. Escalation theo trust boundary

Nếu chỉ bị chiếm application process, có thể thay Pod/Deployment và credentials trên node đã được xác minh. Nếu host root bị chiếm, phải xem **mọi workloads cùng node** và node IAM. Nếu attacker có cluster-admin hoặc quyền sửa admission/GitOps, **các lệnh và trạng thái báo từ API cluster đó cũng cần được kiểm từ nguồn ngoài**. Nếu cloud control plane bị chiếm, node image trong cùng account chưa chắc là gốc tin cậy.

## 3. Bảo toàn chứng cứ trước khi làm mất hiện trường

### 3.1. Nguồn evidence cần ghi nhận

| Nguồn | Giá trị điều tra | Giới hạn / quyền |
| --- | --- | --- |
| Kubernetes API audit | Principal/verb/objectRef/status cho việc tạo Pod, RBAC, Secrets, exec | Chỉ có khi policy/backend bật; không phải transcript shell |
| Pod spec/status | Pod UID, imageID/digest, SA, volumes, securityContext, Node, restart | Live object có thể bị xóa sau Pod deletion |
| Controller/GitOps | Desired template, commit/release, diff và actor | Repo/CI có thể bị chiếm; phải kiểm nguồn |
| Registry/build | Image digest, manifests, signatures/attestations, SBOM, scan reports | Signature không bảo đảm không có malware |
| Kubelet/CRI/runtime | Pull, sandbox creation, shim, runtime process logs | Node compromise có thể làm log local không đáng tin |
| Host/kernel/LSM | OOM, file/process/device, seccomp/SELinux/AppArmor, auditd | Sensor coverage/phạm vi guest/VM khác nhau |
| Network/cloud flow | Egress, DNS, metadata access, cloud API events | NAT/time skew/collector loss |
| Storage/CSI | PVC/PV snapshots, mount info, access policy, DB/WAL logs | Snapshot có thể chứa dữ liệu nhạy cảm và persistence |
| Node/cloud control | Instance launch, image ID, attestation, IAM, termination, SG changes | Provider/management-plane trust quyết định mức tin |

### 3.2. Bảo vệ metadata nhạy cảm

Một investigation **không cần in Secret values** để chứng minh một Pod có thể tham chiếu Secret; PodSpec đã mô tả volume/env refs. Không `cat /var/run/secrets/kubernetes.io/serviceaccount/token`, không xuất `kubectl config view --raw`, không chụp env dump chứa credentials hoặc upload diagnostic bundle không redact lên ticket công khai.

Evidence record nên gồm:

~~~text
Case ID: IR-TRAINING-009
Collection time UTC: ...
Source event-time range UTC: ...
Collector identity / approvals: ...
Cluster ID / namespace / Pod UID / Node / container ID: ...
Artifact: OCI digest / Git commit / node image ID / release manifest hash
Source system: Kubernetes audit / runtime / cloud / registry / CI
Collection query and filter (without raw credential): ...
Hash and storage location of evidence (per IR policy): ...
Known gaps: rotation, clock skew, missing audit, node integrity uncertainty
Chain of custody / retention / access owner: ...
~~~

**Live response vs forensic snapshot:** Việc drain/delete Pod có thể làm mất volatile memory, temporary files, process tree và một số logs. Nếu nguy cơ tiếp diễn, cần containment ngay; nếu có thể, phối hợp forensic owner chụp dữ liệu cần thiết **qua công cụ/đường đáng tin** trước khi destroy. Không dùng các lệnh forensic đọc host privileged tự chế trên production chỉ để làm lab.

### 3.3. Mẫu kiểm kê đọc-only ban đầu

~~~bash
# Chỉ dùng context/namespace được phép, không sử dụng dữ liệu thật trong bài.
kubectl config current-context
NS="APPROVED_NAMESPACE"
POD="APPROVED_POD"

kubectl get pod -n "$NS" "$POD" -o wide
kubectl get pod -n "$NS" "$POD" \
  -o jsonpath='{.metadata.uid}{" node="}{.spec.nodeName}{" imageID="}{.status.containerStatuses[*].imageID}{"\n"}'
kubectl describe pod -n "$NS" "$POD"
kubectl get events -n "$NS" --sort-by=.lastTimestamp
~~~

`imageID` là bằng chứng runtime báo cho container image thực tế nhưng cách hiển thị phụ thuộc CRI/provider; phải đối chiếu registry digest/manifest và attestation theo policy. Không xem giá trị do kubelet trên **node đang bị nghi xâm nhập** là một nguồn hoàn toàn độc lập.

## 4. Workload known-good: không dùng tag làm chứng chỉ an toàn

### 4.1. Vì sao tag không đủ?

Một image `registry.example.invalid/team/api:stable` là **tên có thể di chuyển**; tag `stable` có thể chuyển sang image khác, và `imagePullPolicy: Always` chỉ điều khiển việc resolve/pull theo chính sách, không làm tag bất biến. Một rollback bằng tag cũ không bảo đảm khôi phục đúng byte của image trước sự cố.

Một OCI image reference dùng digest:

~~~text
registry.example.invalid/team/api@sha256:<64_HEX_CHARS_OF_APPROVED_DIGEST>
~~~

Đó là **mẫu placeholder**, không phải một digest có thể pull. Digest định danh nội dung artifact ở vị trí tham chiếu theo cơ chế OCI/registry; với multi-platform image cần phân biệt **image index digest** và **platform-specific manifest digest**. Cả hai đều có ý nghĩa, nhưng quy trình phải biết loại digest nào được ký/verify/deploy. Digest **không** tự chứng minh ai tạo image hoặc nó không có mã độc.

### 4.2. Ma trận bằng chứng cho một release

| Bằng chứng | Câu hỏi | Không bảo đảm |
| --- | --- | --- |
| Git commit/PR được review | Source/config nào được chấp thuận? | Builder thực dùng đúng source nếu CI bị chiếm |
| CI build provenance/attestation | Builder identity, source ref, workflow/materials nào? | Builder/key chưa bị compromise |
| OCI digest | Artifact triển khai được chỉ định cụ thể? | Tính an toàn của chính nội dung |
| Signature verification | Ai ký artifact và trust root/identity có hợp lệ? | Image không còn CVE, signer không bị đánh cắp |
| SBOM | Có danh mục dependencies/components? | SBOM đầy đủ/chính xác 100% hoặc không có malware |
| Vulnerability scan | Các CVE đã biết đáp ứng policy ở thời điểm scan? | Không có zero-day hoặc exploit runtime |
| Registry permissions/immutability | Ai có thể push/delete/retag? | Artifact ở runtime không bị biến đổi qua đường khác |
| Admission policy | Pod có dùng approved digest/security context/runtime? | Node/cluster/cloud IAM đủ tin |
| Runtime observation | Pod thực có imageID/digest và trạng thái? | Trạng thái được báo từ node compromised là đáng tin tuyệt đối |

### 4.3. Quy tắc verify chữ ký và provenance

Ví dụ cấu trúc cho hệ thống sử dụng Cosign keyless với OIDC identity đã được tổ chức phê duyệt:

~~~bash
# MINH HỌA, không chạy với placeholder.
IMAGE='registry.example.invalid/team/api@sha256:<APPROVED_DIGEST>'
CERT_IDENTITY='https://github.com/example-org/example-repo/.github/workflows/release.yml@refs/heads/main'
CERT_ISSUER='https://token.actions.githubusercontent.com'

cosign verify \
  --certificate-identity="$CERT_IDENTITY" \
  --certificate-oidc-issuer="$CERT_ISSUER" \
  "$IMAGE"
~~~

Đây **không phải** xác minh production hoàn chỉnh: cần phiên bản Cosign phù hợp, trust roots/chứng chỉ/transparency-log policy, certificate identity/issuer đúng **release workflow thực**, signer/key lifecycle, offline/air-gapped policy, registry support và verify provenance attestations/SBOM theo chính sách. Đừng chỉ kiểm exit code của một lệnh verify lỏng ràng buộc identity rồi gọi artifact an toàn.

### 4.4. Nếu nguồn phát hành bị nghi xâm nhập

Khi CI runner, Git repository, container registry hoặc signing key bị nghi chiếm:

1. **Dừng** mọi pipeline tái dùng nguồn/credential nghi compromised; freeze release theo incident commander.
2. Ghi image digests, signatures và provenance hiện tại như evidence; không tin một tag vừa được retag.
3. Kiểm trust roots và signer từ kênh **độc lập**; rotate/revoke keys/tokens có nguy cơ lộ.
4. Xác định commit/build runner/artifact nào đáng tin trước thời điểm compromise, hoặc rebuild từ nguồn đã review trên builder sạch.
5. Quét lại và verify signatures/attestations, pinned digests bằng pipeline/node đã được kiểm.
6. Chỉ đưa artifact mới vào protected registry/release path sau khi threat boundary đã được khôi phục.

**Không dùng cùng compromised signing key để ký lại image và coi vòng tin cậy đã được khép.**

## 5. Known-good còn bao gồm deployment spec và policy

### 5.1. Image sạch nhưng Pod cấu hình sai vẫn có thể bị chiếm

Một image đã xác minh vẫn nguy hiểm nếu PodSpec bật `privileged: true`, gắn `hostPath`/container runtime socket, chạy với ServiceAccount quá quyền, cho phép egress tới mọi nơi hoặc mount Secret không cần thiết. Vì thế release recovery phải bao gồm:

- **Image:** Digest đã approve, verify chữ ký/attestation, vulnerability/malware policy và nguồn build.
- **Pod template:** SecurityContext, seccomp/LSM, non-root, `allowPrivilegeEscalation: false`, drop Linux capabilities, rootfs/volumes, `automountServiceAccountToken`.
- **Kubernetes identity:** ServiceAccount, RBAC, imagePullSecrets, cloud workload federation và authorization boundaries.
- **Scheduling:** Node pool/RuntimeClass, Node labels/taints/tolerations và host/device constraints.
- **Network:** NetworkPolicy/egress, ingress/mTLS, DNS và cloud firewall.
- **Storage:** PVC/CSI/Secrets/ConfigMaps, data ownership, access modes, snapshots.
- **Supply chain:** GitOps desired state, protected branches, approval, CI runner, signing authority, protected registry.
- **Admission:** PSA Restricted và các allowlist bổ sung cho images/runtime/volumes/identities, nếu cluster có.

Không coi việc phục hồi Pod lên một node có thể chạy container là đủ nếu **admission security controls đã bị disable** trong incident.

### 5.2. Mẫu Deployment đã harden để làm điểm xuất phát

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: approved-api
  namespace: app-secure
  annotations:
    security.example.invalid/release-ticket: "REL-APPROVED-001"
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: approved-api
  template:
    metadata:
      labels:
        app: approved-api
      annotations:
        security.example.invalid/image-provenance: "verified-by-release-gate"
    spec:
      serviceAccountName: approved-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/team/approved-api@sha256:<APPROVED_64_HEX_DIGEST>
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            initialDelaySeconds: 2
            periodSeconds: 5
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
~~~

Đây là **sơ đồ cấu hình tham khảo**, **không chạy được nguyên xi**: image digest placeholder, namespace/ServiceAccount, app/port/ready endpoint, image pull credentials và runtime/NetworkPolicy chưa được cấp. `security.example.invalid/image-provenance` là annotation có thể tự khai nên **không phải bằng chứng chữ ký**. Admission và CI phải verify digest/provenance từ nguồn tin cậy.

Không áp cứng `automountServiceAccountToken: false` cho app thật sự cần Kubernetes API mà chưa thiết kế projected token với audience/TTL/RBAC phù hợp. Mục tiêu là **chỉ cấp identity cần thiết**, không lén mở quyền để deployment chạy.

### 5.3. Bản “known-good” phải có baseline theo thời điểm

Trong incident, không dùng “release chạy tháng trước” như bằng chứng duy nhất:

1. Bản đó có còn vulnerable đối với exploit đang xảy ra không?
2. Signed digest có nằm trong danh sách artifact bị rò/compromised không?
3. Source commit, dependency lockfiles, build runner và signing identity có đáng tin không?
4. Schema/database/API backward compatibility với trạng thái hiện tại?
5. Có migration đảo ngược được không; liệu rollback app có làm dữ liệu hỏng?
6. Khi triển khai trên Node mới, IAM/Secret/NetworkPolicy có thay đổi theo phiên bản không?

**Rollback của ứng dụng** là lựa chọn kỹ thuật; **rollback về bản đã bị chiếm** là rủi ro bảo mật. Cần kiểm cả **safety** và **service compatibility**.

## 6. Credential, identity và dữ liệu có thể đã rời ranh giới

### 6.1. Vì sao xóa Pod không thu hồi token?

Kubernetes ServiceAccount projected tokens thường có thời hạn/audience/binding phụ thuộc phiên bản và cấu hình; cloud workload federation/STS credentials hoặc long-lived Secret tokens có lifecycle khác. Nếu attacker sao chép JWT/key, việc xóa Pod cũ **không bảo đảm** mọi credential/session đã bị thu hồi ngay lập tức tại tất cả relying parties.

Khi response plan cho thấy khả năng lộ:

- Liệt kê **loại credential**, issuer, audience, TTL, phạm vi RBAC/IAM, nơi lưu, những consumers.
- Kiểm API/cloud audit để tìm dấu hiệu dùng ngoài profile bình thường, theo quyền được cấp.
- Revoke/rotate khi có khả năng, giảm quyền IAM/ServiceAccount, revoke sessions hoặc trust binding theo cloud/platform mechanics.
- Thay secrets qua **approved secret manager/KMS** thay vì paste token mới vào YAML/Git/log.
- Đảm bảo workload mới dùng identity/credentials mới phù hợp least privilege và không còn mount dữ liệu cũ không cần.

Không dùng một lệnh “`kubectl delete secret --all`” để xử lý, vì có thể làm nhiều hệ thống ngừng hoạt động mà chưa vô hiệu hóa external sessions.

### 6.2. Các nguồn thông tin xác thực cần rà soát

| Nguồn | Rủi ro khi workload/node bị chiếm | Kiểm soát khôi phục |
| --- | --- | --- |
| KSA projected token | Gọi Kubernetes API hoặc exchange token qua federation | RBAC, bound token lifecycle, issuer/audience và audit |
| Long-lived KSA Secret token (nếu còn dùng) | Token sống quá lâu, dễ bị sao chép | Giảm/loại bỏ, thu hồi và chuyển sang bound tokens |
| Cloud workload identity/STS | Đọc object storage/KMS, gọi cloud API theo role | Revoke sessions nếu hỗ trợ, rà IAM/trust policy và STS logs |
| Node instance role/credentials | Quyền cloud của kubelet/node/CSI/CNI có thể rộng | Thay node role/credentials hoặc thu hồi theo incident plan |
| kubelet client/server certificates | Node identity giao tiếp API server | Kiểm CA, certificate rotation, CSR approvals/revocation mechanics |
| Registry credentials | Kéo/đẩy image hoặc sửa tags | Rotate/revoke push/pull credentials, hạn push |
| Signing keys / CI OIDC trusts | Ký artifact giả hoặc cấp build credentials | Revoke signer, khóa workflow, independent rebuild |
| Application Secret/DB/API keys | Dữ liệu/transaction bên ngoài cluster | Rotate tại backend và kiểm downstream sessions |
| KMS grants/HSM access | Giải mã hoặc ký ngoài phạm vi dự kiến | KMS audit, hạn grants, break-glass theo quy trình |

### 6.3. Giữ hoạt động kinh doanh nhưng không mở rộng quyền

Trong incident, người trực có thể muốn cấp thêm `cluster-admin`, bỏ NetworkPolicy hoặc cho app chạy với node instance role để “phục hồi trước”. Đây là **security downgrade** có thể làm sự cố lan rộng. Phương án thay thế là dùng **break-glass đã định nghĩa sẵn**, TTL và phê duyệt, hoặc tạm dừng chức năng nhạy cảm nếu chưa có boundary an toàn.

## 7. Thay thế workload an toàn trong Kubernetes

### 7.1. Workflow chuẩn theo controller, không sửa process thủ công

~~~mermaid
flowchart TB
  E["Triage + preserve evidence"] --> G{"Known-good release exists?"}
  G -->|Không| F["Freeze deployment / isolate workload / rebuild trusted artifact"]
  G -->|Có| C["Contain compromised workload and credentials"]
  C --> V["Verify digest, signature, provenance, policy, secrets"]
  V --> D["Commit approved GitOps manifest / deploy via controlled pipeline"]
  D --> P["Scheduler -> verified node pool -> new Pods"]
  P --> T["Readiness + security + data + SLO tests"]
  T --> R{"All hard gates pass?"}
  R -->|Có| S["Route traffic, monitor and close recovery phase"]
  R -->|Không| H["Stop/rollback to verified safe state; do not lower security"]
  F --> V
~~~

**Không deploy trực tiếp một image mới từ developer laptop** khi CI/signing flow đang được điều tra, trừ khi có break-glass design được Security/incident commander phê duyệt. Audit/golden evidence cần gắn với release ticket/commit/digest.

### 7.2. Preflight cho một release

~~~text
Release ticket + incident approval: ...
Git commit/repo + reviewed manifest: ...
Builder and signer identity / trust roots: ...
OCI digest / platform manifest: ...
Signature and provenance verification result: ...
SBOM and vulnerability policy at recovery time: ...
Kubernetes namespace / ServiceAccount / RBAC: ...
NetworkPolicy / Secret access / admission policy: ...
Node pool / runtimeClass + node image provenance: ...
Storage/DB compatibility + backup/restore plan: ...
Rolling/canary strategy, readiness gates, PDB/capacity: ...
Owner / observers / rollback target that remains trusted: ...
Expected tests + artifact link for post-incident evidence: ...
~~~

### 7.3. Vì sao rolling update có giới hạn

Với Deployment, `RollingUpdate` và `maxUnavailable: 0` có thể giảm gián đoạn nếu có dư năng lực; không bảo đảm mọi request không lỗi. Trong một security incident:

- Running Pods cũ có thể **vẫn tiếp tục nhận traffic** cho đến khi bị rút khỏi Service/endpoints và đóng kết nối.
- `kubectl rollout status` kiểm Deployment tiến triển, **không** chứng minh app không lộ data hoặc image signature đã verify.
- Readiness probes không thay authorization/supply-chain checks.
- Nếu discovered IOC là active exploit, cân nhắc containment traffic **trước** rollout thường; trade-off downtime vs ongoing compromise do incident commander quyết định.
- Với StatefulSet/Job/CronJob/DaemonSet, cách controller thay Pods và chi phí downtime **không giống Deployment**; cần playbook riêng.

### 7.4. Cấm silent fallback

Nếu registry/verification/admission hoặc sandbox handler không hoạt động, workload sensitive nên **fail closed** theo policy. Không tự chuyển image từ pinned digest sang latest tag, tắt signature verification, đổi ServiceAccount sang admin, bỏ `runtimeClassName` hoặc triển khai trên node chưa kiểm chỉ để Pod hiện trạng thái Running.

## 8. Kiểm hiệu lực của workload mới sau deploy

### 8.1. Ba loại acceptance test bắt buộc

**Security tests:**

- PodSpec của controller/live Pod đúng image digest và approved SecurityContext; không privileged/hostPath/container runtime socket.
- KSA/cloud IAM mới được cấp quyền hẹp; credentials đã nghi lộ được xử lý.
- Admission policy, image verifier và Node policy còn hiệu lực; positive case pass, negative case reject đúng lý do.
- Network egress/Secret/PVC access đúng danh mục, không tự mở tới metadata endpoint/management APIs.

**Functional tests:**

- Readiness thực sự đo chức năng và các dependencies; health endpoint không trả Ready khi app không xử lý được workload.
- Smoke test routes/queues, DB migration compatibility, idempotency, external APIs.
- Stateful data integrity, recoverability và không phát sinh dual writers.

**Operational tests:**

- `kubectl rollout status`, replica availability, restart/error rate, latency p95/p99, resource pressure.
- Pod UIDs/containerIDs mới, scheduling lên nodes đúng trust tier.
- Log shipping, runtime detections, Kubernetes API audit/cloud logs và incident monitoring hoạt động.
- SLO và rollback plan đã có người theo dõi, không mở traffic khi thiếu critical evidence.

### 8.2. Không chứng minh bằng một cờ duy nhất

| Kiểm tra | Có thể chứng minh | Không thể kết luận |
| --- | --- | --- |
| `rollout status` thành công | Deployment tiến triển đủ theo Kubernetes | Image được ký đúng hoặc app không có RCE |
| `Pod Ready` | Readiness condition hiện thỏa | No data exfil, no hidden persistence |
| Pod `imageID` khớp digest | Runtime báo image thực đang chạy | CI/signing root sạch, node không bị chiếm |
| `cosign verify` PASS | Cryptographic signature identity/trust policy theo lệnh kiểm | Vulnerability-free, hợp threat model |
| SBOM scan PASS | Không thấy findings vượt policy trên dataset hiện tại | Không có zero-day hay SBOM omissions |
| Node Ready | Kubelet liên lạc và đáp ứng health controller | Node/kernel/firmware sạch |
| NetworkPolicy present | Object policy tồn tại | CNI thực enforce đúng egress/ingress trong test |
| API audit present | Có records cho request được audit | Không có mọi hành vi ngoài API server |

Một quyết định “recovery complete” nên có **tập bằng chứng** phù hợp incident, owner và giờ xác nhận, không dựa trên một command exit code.

## 9. Node known-good: thay thế không chỉ là tạo máy ảo mới

### 9.1. Node có rất nhiều thành phần tin cậy

Node Kubernetes thường bao gồm:

- VM/bare-metal firmware, bootloader, secure boot/measured boot nếu nền tảng hỗ trợ;
- Base OS/golden image, kernel, kernel modules và bản vá;
- Container runtime (containerd/CRI-O), OCI runtime, sandbox RuntimeClass handler/VMM nếu có;
- kubelet, bootstrap kubeconfig, client/server certificates, node authorization;
- CNI/CSI drivers, node agents, logging/monitoring, seccomp/LSM policy;
- Cloud instance role/metadata endpoint, cloud-init/startup scripts, user data và launch template;
- Persistent/local disks, CSI attachments, snapshots, encryption/KMS/IAM;
- Node labels/taints, admission/scheduling rules, kube-proxy/eBPF/iptables/network configs.

Nếu chỉ cài lại containerd trên node bị nghi root compromise, **không** chứng minh các thành phần khác đã sạch. Nếu cùng compromised cloud image builder vẫn tạo node, quá trình “reprovision” chỉ nhân bản nguồn không đáng tin.

### 9.2. Chuỗi tin cậy khi tạo node

~~~text
Approved OS/node-image recipe + dependencies
                 |
                 v
      Trusted image build / CI
                 |
                 v
     Image digest/ID + provenance
                 |
                 v
 Protected image registry / cloud image catalog
                 |
                 v
 Approved infrastructure-as-code / launch template version
                 |
                 v
    Clean cloud instance or bare-metal provisioning
                 |
                 v
 Bootstrapped kubelet + CRI + CNI/CSI + node IAM
                 |
                 v
 Node inventory + patch + integrity/attestation checks
                 |
                 v
        Eligible node pool / scheduling
~~~

**Trường hợp platform cung cấp chứng thực:** Secure Boot/measured boot, TPM attestations, cloud instance attestation hoặc confidential computing có thể tăng bằng chứng rằng node khởi động từ cấu hình xác định. Tuy vậy, **không** mọi managed Kubernetes/node pool hỗ trợ những tín hiệu này; attestation còn cần trust roots, policy measurement, nonce/chống replay và cơ chế xử lý thất bại. Không gọi tên một image ID là “attested” nếu chỉ tra metadata.

### 9.3. Mẫu danh mục node image đã phê duyệt

| Trường | Ý nghĩa |
| --- | --- |
| Image ID + digest/checksum nếu hỗ trợ | Phân biệt version/binary image, kiểm từ control plane đáng tin |
| Image builder/recipe commit | Nguồn tạo golden image, dependency và build provenance |
| OS/kernel versions | Mức patch và support window |
| kubelet/CRI/OCI/runtime versions | Tính tương thích với cluster và policy |
| CNI/CSI/guest kernel/VMM (nếu dùng) | Network/storage/sandbox baseline |
| Launch template version | Machine family, boot user data, volumes, metadata controls |
| Instance role/profile | Cloud IAM least privilege |
| Bootstrap credentials/node authorization | Cấp danh tính mới và trust node |
| Security agent/logging baseline | Collector, runtime sensor, audit pipeline đang hoạt động |
| Protected node labels/taints | Đúng pool để scheduler không đưa workload nhạy cảm sang node sai |
| Image owner/approval/expiry | Ai review, tới khi nào phải rebuild/patch |
| Attestation result (nếu có) | Measurement, verifier, policy version, thời điểm |

### 9.4. Không kéo dài tuổi thọ node nghi compromise

Một node đã có bằng chứng đáng tin về host-level compromise thường nên được **quarantine → preserve evidence → replace**, không chỉ `apt upgrade`, `systemctl restart containerd` hoặc `kubectl delete pod`. Việc rebuild cần tách nguồn cloud image/launch template và cấp danh tính mới theo quy trình, tránh import host disks/init scripts bị nhiễm.

Trong trường hợp chỉ có một IOC mơ hồ, incident commander có thể yêu cầu phân tích trước khi destroy. Nhưng nếu host integrity không chứng minh được, **không** cho Pod sensitive mới lên node đó vì “đã hết alert”.

## 10. Kubelet, Node identity và cluster trust khi thay node

### 10.1. Node credentials không giống Pod credentials

Kubelet có client identity để giao tiếp API server theo cơ chế Node authorization. Node cloud instance profile có thể gọi APIs khác, CNI/CSI node agents có thể sở hữu tokens/keys, và Pod workloads có ServiceAccounts riêng. Khi node bị chiếm:

- Đánh giá **Node kubelet certificates/credentials**, Node object, CSR/bootstrap approvals và policy của CA.
- Thu hồi/đổi cloud instance role/STS/metadata/session phù hợp khả năng provider.
- Đánh giá ServiceAccount/Secret/PVC tokens của **mọi Pods từng chạy** trên node và các external credentials được mount.
- Kiểm quyền của privileged DaemonSets, node agents và registry credentials.
- Reprovision instance với **danh tính node mới** và kiểm node certificate/approval, không tái dùng một bản sao kubeconfig cũ.

**Cảnh báo kỹ thuật:** Xóa Node object qua `kubectl delete node` **không nhất thiết thu hồi ngay** kubelet client certificate hay tất cả cloud credentials. Cần điều khiển CA/CSR/authorization/trust policy và cloud IAM theo incident plan; ở một số thiết lập không có một thao tác instant revoke cho x509 cert đã phát, nên phải áp biện pháp khác ở trust boundary.

### 10.2. Node Ready và Protected Labels

Node `Ready` nghĩa kubelet báo trạng thái sức khỏe theo Kubernetes, không chứng minh Secure Boot, image provenance hoặc host không có malware. Nếu dùng node label để đặt workload nhạy cảm, cần:

1. Nguồn cấp label là platform authority, không để tenant tự chọn.
2. Node authorizer/NodeRestriction và protected labeling scheme khi phù hợp.
3. Node pool image/handler được kiểm **trước** khi label cho phép scheduling.
4. Admission không cho workload nhạy cảm dùng `spec.nodeName` tùy tiện để bypass placement.
5. Audit khi Node object, labels/taints, RuntimeClass hay pool template bị sửa.

### 10.3. Node image từ cùng account bị chiếm có còn trusted?

Nếu attacker có quyền sửa launch template, AMI/shared image, bootstrap script, cloud IAM hay signing policy, một VM mới vẫn có thể chạy từ source bị tráo. Khi management plane compromise là giả thuyết có bằng chứng, cần **independent trust root** (ví dụ account/build/signing context tách biệt, trusted backup và đội cloud/security) trước khi tái tạo Node. **Reboot hoặc scale-up trong cùng pool không tự sửa vấn đề trust.**

## 11. Cordon, drain, quarantine và fencing khác nhau

### 11.1. Từng thao tác thực sự làm gì?

| Thao tác | Tác dụng thông thường | Không làm được |
| --- | --- | --- |
| `kubectl cordon NODE` | Đặt Node `unschedulable` cho phần lớn Pods mới do scheduler điều phối | Không tắt network, không kill processes, không chặn Node đã có Pods |
| `kubectl drain NODE` | Cordon và evict/delete Pods theo điều kiện API/flags; hỗ trợ bảo trì | Không bảo đảm host không còn chạy process nếu Node không kết nối/compromised |
| Quarantine ở cloud/network | Hạn đường giao tiếp/tác hại của instance theo runbook | Không tự lưu đủ evidence hoặc revoke tất cả credentials |
| Fence/terminate instance | Ngừng quyền xử lý của node cũ khi đã xác nhận provider action | Không tự xóa các bản copy credentials hay data exfil |
| Delete Node API object | Xóa metadata Node khỏi cluster | Không làm VM/host chắc chắn dừng hoặc revoke mọi x509 cert |
| Rebuild new node | Provision host từ image/bootstrapping mới | Không chứng minh image nguồn/management plane đã sạch |

**Cordon không phải security isolation.** Một attacker vẫn điều khiển processes/egress trên node đã cordon nếu host chưa được cô lập. Với node đáng ngờ, network quarantine/revoke IAM có thể cần trước drain; thứ tự tùy mức ongoing harm và preservation strategy.

### 11.2. Eviction, PodDisruptionBudget và workload availability

`kubectl drain` cố gắng evict workload Pods và thường tôn trọng PodDisruptionBudget (PDB) qua Eviction API. PDB không kiểm soát mọi tình huống node failure hoặc delete trực tiếp; nếu replicas không đủ, PDB có thể **chặn drain**. Với một Pod trên node:

- Chờ replicas mới Ready trước khi cho phép cắt bớt nếu SLO yêu cầu;
- Tính đủ capacity trên các nodes đã kiểm; tránh Pod Pending do NodeSelector/taints;
- Tách DaemonSet Pods khỏi app workloads; drain có cách xử lý DaemonSets riêng;
- Kiểm local data/`emptyDir`/hostPath/mounts: một số dữ liệu sẽ mất khi Pod bị xóa;
- Không thêm `--force`, `--delete-emptydir-data`, `--disable-eviction` hoặc giảm PDB để “drain cho xong” mà không review tác động.

Trong security incident có ongoing compromise, có thể phải ưu tiên containment hơn PDB và chấp nhận outage có kiểm soát; quyết định này cần **incident commander/SRE** và bằng chứng được ghi nhận.

### 11.3. Vì sao force delete có thể nguy hiểm?

Khi node mất liên lạc, API server không biết chắc process cũ đã dừng. Force-deleting một Pod từ control plane có thể làm controller tạo bản thay thế **trong khi Pod cũ vẫn chạy** trên node bị cô lập network một phần. Với workload ghi vào dữ liệu chung, có thể xuất hiện **hai writers**, gây split-brain hoặc corruption.

Đặc biệt với StatefulSets/databases:

1. **Fencing:** Xác minh node cũ không còn khả năng ghi vào storage/backend hoặc phục vụ traffic, theo cloud/storage/system runbook.
2. **Storage attachment:** CSI detach/attach, PV reclaim, access modes, cloud EBS/NFS semantics phải được xác nhận.
3. **Application quorums/leader election:** Đảm bảo không có hai leaders/writers đồng thời.
4. **Recovery:** Kiểm WAL/transaction logs/snapshots, dữ liệu bị ghi trái phép, backups có tính nhất quán.
5. **Rejoin:** Chỉ đưa node mới tham gia khi identity/image/security checks PASS và data plane nhất quán.

Kubernetes `ReadWriteOnce` thường cho phép volume mount read-write bởi một node, **không đồng nghĩa chỉ một Pod trên node**; `ReadWriteOncePod` có semantics khác và yêu cầu CSI support. Không dựa vào access mode đơn lẻ làm cơ chế fencing trong incident.

### 11.4. Trong production phải dùng cơ chế node pool

Với managed Kubernetes, thay Node nên dùng cơ chế provider như node group/managed node pool replacement và golden image/launch template được quản trị. Với bare-metal cần nguồn boot/firmware/attestation riêng. **Không tự SSH và chạy script “làm sạch host”** rồi xem node Ready là trusted.

## 12. Dữ liệu, volumes, backups và ransomware/persistence

### 12.1. Thay image/node không sửa được dữ liệu bị thay

Nếu attacker chỉnh data trên PVC/object storage/DB hoặc đưa payload vào queue/cache, workload mới có thể xử lý dữ liệu độc hại ngay khi start. Kiểm integrity và quyền dữ liệu độc lập với container image:

- PersistentVolume/PersistentVolumeClaim/CSI backend, StorageClass, reclaim policy và volume snapshots.
- DB WAL/binlogs, transaction integrity, restore point, backups offline/immutable nếu có.
- Object storage versioning, KMS keys, IAM, bucket policy, audit of object writes/deletes.
- Shared caches/artifact repositories/message queues có thể chứa executable/dependencies bị thay.
- Secrets/ConfigMaps được mount từ backend có thể bị chỉnh sau build.

**Ví dụ:** Nếu một web container RCE đã sửa dữ liệu sản phẩm trong database, redeploy một signed image không khôi phục các rows bị ghi sai. Cần điều tra data integrity, lựa chọn restore/repair có phê duyệt và đối chiếu business records.

### 12.2. Snapshot không tự là “sạch”

Một snapshot lấy **sau khi compromise** có thể giữ persistence/malicious data. Một snapshot lấy **trước** compromise có thể không chứa transactions hợp lệ cần giữ. Chọn recovery point theo timeline, consistency và audit:

~~~text
T_compromise_estimated
        |
        v
Snapshot A --------- malicious changes? -------- Snapshot B
        |                                          |
  Older data, verify                         May retain persistence
        |
Restore candidate -> integrity checks -> legitimate transaction replay
                   -> business reconciliation -> production cutover
~~~

Không tự động restore ngay trên production database nếu chưa đánh giá RPO/RTO, recovery point, consent và data consistency. Snapshot nội dung nhạy cảm phải ở kho có encryption, IAM, retention và forensic access riêng.

### 12.3. Stateless dễ thay hơn nhưng vẫn có state bên ngoài

Một Pod stateless vẫn có thể dùng cloud token, external API, session cache, distributed lock, feature flag hoặc DNS. Thay Pod không chứng minh request cũ đã kết thúc, session bị thu hồi, rate limits/queues đã xử lý hay downstream systems sạch.

## 13. Operational gates trước khi đưa node/workload mới nhận traffic

### 13.1. Ma trận GO/NO-GO

| Gate | Bằng chứng tối thiểu | Nếu FAIL |
| --- | --- | --- |
| Scope/root cause | Incident commander ghi phạm vi, giả thuyết, dữ liệu thiếu | Chỉ mở chức năng hạn chế, tiếp tục triage |
| Independent source | Git/build/registry/signing/node image trust roots đủ độc lập | Freeze deployment, rebuild source/trust chain |
| Image integrity | Approved OCI digest, signature/attestation, source/SBOM/scan policy | Không deploy image |
| Pod policy | PSA/admission, SA/IAM, no privileged/hostPath, egress/data controls | Không route sensitive traffic |
| Node provenance | Verified image/launch template, kernel/CRI/kubelet versions, bootstrap identity | Không cho node vào sensitive pool |
| Credential handling | Revoke/rotate tokens/sessions/roles có nguy cơ bị lộ | Tiếp tục cách ly |
| Old node fencing | Old writers/egress/host access bị vô hiệu theo plan | Không kích hoạt writer replacement |
| Data integrity | PVC/DB/CSI checks, snapshot/restore validation | Không cho workload ghi |
| Scheduling/capacity | Node pool đủ resources, PDB/CSI/taints & RuntimeClass | Không ép Pod vào node chưa duyệt |
| App correctness | Readiness + smoke tests + transaction/data checks | Không mở traffic |
| Observability | App/CRI/host/audit logs và alerts hoạt động, có owner | Giữ canary/limited exposure |
| Rollback/contingency | Verified safe target hoặc fail-closed plan | Không rollout rộng |

### 13.2. Ai phê duyệt cổng nào?

| Vai trò | Phạm vi chính |
| --- | --- |
| Incident commander / Security | Scope, containment, trust decision, credential response |
| Application owner | Image/config release, app smoke tests, SLO và data semantics |
| Platform/SRE | Kubernetes controller, Node pool, PDB/CSI, scheduling, rollout/drain |
| Cloud/IAM | Golden image, launch template, instance identity, network quarantine |
| Supply chain / DevSecOps | Builder/signing roots, OCI signature, provenance, SBOM/vuln policy |
| Data/DB owner | Snapshot, fencing, WAL/consistency, restore và reconciliation |
| Monitoring/IR | Audit/host/container evidence, incident timeline, detection coverage |

Một người có quyền cluster-admin không mặc nhiên có thẩm quyền phê duyệt **mọi** bước phục hồi. Áp separation of duties và break-glass audit phù hợp.


## 14. Lab A — kiểm integrity của manifest offline

**Mục tiêu:** Phân biệt **nội dung khớp checksum** với **nguồn phát hành đáng tin**. Tạo manifest giả lập trong scratch, tính SHA-256, chỉnh một trường rồi chứng minh không còn khớp checksum ban đầu. Không cần cluster, registry, credentials hay image thật.

**Điều kiện:** Bash, `mktemp`, `sha256sum`, `sed` trên Linux/WSL. Chỉ tạo/xóa file trong scratch local; tuyệt đối không dùng dữ liệu production.

### Bước 1. Tạo một release record giả lập

~~~bash
set -euo pipefail
LAB_DIR="$(mktemp -d /tmp/ir-source-training.XXXXXX)"
cd "$LAB_DIR"

cat > release.yaml <<'YAML'
apiVersion: v1
kind: ConfigMap
metadata:
  name: synthetic-release
  namespace: training
  labels:
    security.training.example.invalid/release: known-good-v1
data:
  source: "training-reviewed-source"
  builder: "training-approved-builder"
  image: "registry.example.invalid/team/api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  ticket: "TRAINING-REL-001"
YAML

sha256sum release.yaml > release.yaml.sha256
sha256sum -c release.yaml.sha256
~~~

**Kỳ vọng:** `release.yaml: OK`. Image digest lặp `a` **chỉ là ví dụ cú pháp**, không phải artifact đã tồn tại/ký; file checksum vừa tạo không có authority ngoài máy lab.

### Bước 2. Kiểm negative case bị thay đổi

~~~bash
sed 's/known-good-v1/unreviewed-v2/' release.yaml > tampered.yaml
sed 's/  release.yaml$/  tampered.yaml/' \
  release.yaml.sha256 > tampered.sha256

if output="$(sha256sum -c tampered.sha256 2>&1)"; then
  echo "FAIL: modified file unexpectedly matches original checksum" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Fq 'tampered.yaml: FAILED'; then
    echo "PASS: original checksum rejects the modified manifest"
  else
    echo "FAIL: checksum command failed for an unrelated reason" >&2
    exit 1
  fi
fi
~~~

Nếu command báo file not found hoặc parse error thì **không** tính là phát hiện tamper PASS. Phải chứng minh checksum gốc khớp bản đầu nhưng không khớp bản bị chỉnh.

### Bước 3. Kiểm lại nguồn và giải thích trust

~~~bash
sha256sum -c release.yaml.sha256
sha256sum release.yaml tampered.yaml
~~~

**Câu hỏi:** Nếu attacker có quyền sửa **cả** `release.yaml` và `release.yaml.sha256` thì họ có thể tạo checksum mới khớp bản bị tráo không? **Có.** Hash chỉ chứng minh nội dung khớp một **giá trị tham chiếu**; nguồn tham chiếu phải được lấy từ kênh độc lập đáng tin hoặc được xác thực bằng chữ ký/attestation và trust roots.

Trong production cần verify identity signer/build provenance/trust roots, approved image digest thực và release policy. Bài test hash offline **không** chứng minh Cosign verify, artifact an toàn, Secure Boot hoặc node image đã được ký.

### Bước 4. Dọn riêng thư mục lab

~~~bash
printf 'Lab scratch directory: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/release.yaml" "$LAB_DIR/release.yaml.sha256" \
      "$LAB_DIR/tampered.yaml" "$LAB_DIR/tampered.sha256"
cd /tmp
rmdir "$LAB_DIR"
~~~

**PASS lab A:** Manifest gốc verify OK, bản sửa bị báo `FAILED` **vì checksum mismatch**, và người học nêu được giới hạn của việc chỉ kiểm một hash cục bộ. Không tạo/ghi vào file ngoài scratch do lab chỉ định.

## 15. Lab B — kind: thay thế Deployment và quan sát Pod UIDs

**Mục tiêu:** Tạo cluster `kind` cục bộ có hai worker nodes, chạy hai Pods non-root trong namespace PSA Restricted, thay Pod template để controller tạo các Pod mới; xác minh release annotation và Pod UID thay đổi. Lab kiểm **cơ chế thay thế workload**, không giả vờ một image public tag đã có chữ ký tin cậy.

**Điều kiện:** `kind`, Docker/container engine hỗ trợ kind, `kubectl`, `jq`, Bash/WSL và đủ tài nguyên cho một control-plane và hai worker nodes. Bài dùng tag `busybox:1.36` để thực hành; **production phải dùng approved OCI digest** thay tag.

### Bước 1. Preflight và tạo cluster duy nhất

~~~bash
set -euo pipefail
LAB_CLUSTER="ir-verified-recovery"
CTX="kind-$LAB_CLUSTER"
LAB_DIR="$(mktemp -d /tmp/ir-kind-lab.XXXXXX)"
cd "$LAB_DIR"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: cluster already exists, do not overwrite" >&2
  exit 1
fi

cat > kind-config.yaml <<'YAML'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
YAML

kind create cluster --name "$LAB_CLUSTER" --config kind-config.yaml
kubectl --context "$CTX" get nodes -o wide
~~~

**Bắt buộc:** Kiểm tên/context trước khi chạy tiếp. `kind create cluster` có thể đổi kubeconfig current context; **mọi lệnh Kubernetes sau đều có `--context "$CTX"`**. Nếu Node NotReady hoặc API mất kết nối, dừng bài thực hành thay vì dùng context khác.

### Bước 2. Tạo namespace PSA Restricted

~~~bash
cat > namespace.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: ir-recovery-lab
  labels:
    owner: ir-verified-recovery
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
YAML

kubectl --context "$CTX" apply -f namespace.yaml
kubectl --context "$CTX" get namespace ir-recovery-lab --show-labels
~~~

Đây là chính sách **chỉ trong kind riêng**. Trên production, việc gắn/sửa các nhãn PSA cần role được cấp và change approval; không tự áp toàn cluster để làm bài.

### Bước 3. Tạo Deployment hai replicas và PodDisruptionBudget

~~~bash
cat > workload.yaml <<'YAML'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: verified-demo
  namespace: ir-recovery-lab
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: verified-demo
  template:
    metadata:
      labels:
        app: verified-demo
      annotations:
        security.training.example.invalid/release: "v1-synthetic"
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 10
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: demo
          image: busybox:1.36
          command: ["sh", "-ec"]
          args:
            - |
              echo '{"release":"v1-synthetic","event":"started"}'
              exec sleep 3600
          readinessProbe:
            exec:
              command: ["sh", "-c", "test -r /proc/1/status"]
            initialDelaySeconds: 1
            periodSeconds: 5
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: verified-demo-pdb
  namespace: ir-recovery-lab
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: verified-demo
YAML

kubectl --context "$CTX" apply --dry-run=server -f workload.yaml
kubectl --context "$CTX" apply -f workload.yaml
kubectl --context "$CTX" -n ir-recovery-lab rollout status \
  deployment/verified-demo --timeout=180s
kubectl --context "$CTX" -n ir-recovery-lab get pods -o wide
kubectl --context "$CTX" -n ir-recovery-lab get pdb
~~~

**Kỳ vọng:** Hai Pods Ready, PDB tối thiểu một Pod available, Deployment rollout thành công nếu image pull/resources/PSA bình thường. Probe ở đây chỉ kiểm procfs có thể đọc được, **không** là health check nghiệp vụ; phải thay bằng functional readiness khi dùng production. Release annotation và image tag đều là **dữ liệu lab tự khai**, không chứng minh chữ ký artifact.

### Bước 4. Chụp Pod UID cũ và thực hiện thay đổi template

~~~bash
kubectl --context "$CTX" -n ir-recovery-lab get pods \
  -l app=verified-demo -o json |
  jq -r '.items[].metadata.uid' | sort > old-pod-uids.txt

test "$(wc -l < old-pod-uids.txt | tr -d ' ')" -eq 2

# Thay đổi spec.template, không phải metadata Deployment phía ngoài.
kubectl --context "$CTX" -n ir-recovery-lab patch \
  deployment verified-demo --type=merge \
  -p '{"spec":{"template":{"metadata":{"annotations":{"security.training.example.invalid/release":"v2-synthetic"}}}}}'

kubectl --context "$CTX" -n ir-recovery-lab rollout status \
  deployment/verified-demo --timeout=180s
kubectl --context "$CTX" -n ir-recovery-lab rollout history \
  deployment/verified-demo
~~~

**Giải thích:** Thay đổi `spec.template.metadata.annotations` sinh revision/ReplicaSet và Pods mới. Chỉ sửa annotation của Deployment object bên ngoài `spec.template` không nhất thiết trigger rollout. Image **không đổi** trong lab này để chỉ kiểm cơ chế Pod replacement; nếu ứng phó CVE/malware thật phải dùng **digest known-good đã verify**.

### Bước 5. Positive/negative verification sau rollout

~~~bash
kubectl --context "$CTX" -n ir-recovery-lab get pods \
  -l app=verified-demo -o json |
  jq -r '.items[].metadata.uid' | sort > new-pod-uids.txt

test "$(wc -l < new-pod-uids.txt | tr -d ' ')" -eq 2

if grep -Fxf old-pod-uids.txt new-pod-uids.txt; then
  echo "FAIL: old Pod UID remains after rollout" >&2
  exit 1
else
  echo "PASS: both Pod instances were replaced by the controller"
fi

kubectl --context "$CTX" -n ir-recovery-lab get deployment verified-demo \
  -o jsonpath='{.spec.template.metadata.annotations.security\.training\.example\.invalid/release}{"\n"}'

kubectl --context "$CTX" -n ir-recovery-lab get pods \
  -l app=verified-demo -o json |
  jq '[.items[] | {
    uid: .metadata.uid,
    node: .spec.nodeName,
    image: .spec.containers[0].image,
    privileged: (.spec.containers[0].securityContext.privileged // false),
    rootfs_ro: .spec.containers[0].securityContext.readOnlyRootFilesystem,
    allow_privilege_escalation: .spec.containers[0].securityContext.allowPrivilegeEscalation,
    automount_token: .spec.automountServiceAccountToken
  }]'
~~~

**Kỳ vọng:** Annotation `v2-synthetic`, UIDs mới, no privileged, rootfs RO, no automatic SA token. Nếu Pod UIDs cũ còn, không tự `kubectl delete pods --all`: kiểm Deployment conditions, `kubectl describe`, Events, image pull/readiness và Node capacity để tìm lỗi.

### Bước 6. Đọc ý nghĩa của các kết quả

| Kết quả | Được phép kết luận | Không được kết luận |
| --- | --- | --- |
| Release annotation đổi v1→v2 | Template revision được cập nhật | Image/commit cryptographically trusted |
| Hai Pod UIDs đổi | Controller thay container instances | Node kernel không compromise |
| Rollout status PASS | Deployment progressed đủ theo controller | App không còn vulnerability hoặc data persistence |
| PSA Restricted nhận Pods | PodSpec đáp ứng PSS đang enforce cho Pod | PVC/Secret/cloud IAM được kiểm theo owner |
| Readiness PASS | Process/probe lab đáp ứng | Business SLO/DB consistency đúng |
| Runtime báo imageID | Node báo digest thực dùng | Signing/provenance/CI trust đã được verify |

**Chưa dọn cluster** nếu làm Lab C. Nếu chỉ làm Lab B, dùng bước cleanup cuối Lab C để xóa đúng `kind` do bài tạo, không xóa Node/Pod của cluster khác.

## 16. Lab C — kind: cordon/drain worker không đồng nghĩa node rebuild

**Mục tiêu:** Trên **cùng cluster kind của Lab B**, chọn một worker thực sự chứa Pod lab, cordon/drain qua Kubernetes Eviction API, quan sát controller đưa Pod sang worker khác và kiểm PDB. Phân biệt thao tác scheduling/bảo trì với **quarantine, fencing, reprovision từ golden image**.

**Cảnh báo:** Chỉ chạy nếu đã tạo cluster `ir-verified-recovery` trong Lab B và xác nhận context. **Không áp các lệnh drain lên node production**. Dù kind là cluster local, drain vẫn làm Pods trên Node đích dừng/chạy lại và có thể mất local data.

### Bước 1. Xác minh cluster, namespace, replicas

~~~bash
set -euo pipefail
LAB_CLUSTER="ir-verified-recovery"
CTX="kind-$LAB_CLUSTER"

kind get clusters | grep -Fx "$LAB_CLUSTER"
kubectl --context "$CTX" get nodes -o wide
kubectl --context "$CTX" -n ir-recovery-lab get deployment verified-demo
kubectl --context "$CTX" -n ir-recovery-lab get pdb verified-demo-pdb
kubectl --context "$CTX" -n ir-recovery-lab get pods \
  -l app=verified-demo -o wide
~~~

**Dừng** nếu không thấy đúng cluster do lab tạo, Deployment không có hai Pods Ready hoặc PDB chưa cho voluntary disruption. Không tắt PDB để ép hoàn thành bài.

### Bước 2. Chọn đúng worker đang có Pod

~~~bash
TARGET_NODE="$(
  kubectl --context "$CTX" -n ir-recovery-lab get pods \
    -l app=verified-demo \
    -o jsonpath='{.items[0].spec.nodeName}'
)"

case "$TARGET_NODE" in
  "ir-verified-recovery-worker"|"ir-verified-recovery-worker2")
    echo "Selected worker in own kind cluster: $TARGET_NODE"
    ;;
  *)
    echo "STOP: target is not one of the two expected kind workers" >&2
    exit 1
    ;;
esac

kubectl --context "$CTX" get node "$TARGET_NODE" -o wide
kubectl --context "$CTX" -n ir-recovery-lab get pods \
  --field-selector "spec.nodeName=$TARGET_NODE" -o wide
~~~

Nếu không có Pod thuộc Deployment trên Node vừa chọn do race/scheduling, dừng để kiểm lại. **Không** suy tên Node từ current-context hoặc chọn Node production có tên na ná.

### Bước 3. Cordon và drain qua Eviction API

~~~bash
kubectl --context "$CTX" cordon "$TARGET_NODE"
kubectl --context "$CTX" drain "$TARGET_NODE" \
  --ignore-daemonsets \
  --timeout=240s
~~~

**Giải thích:** Drain thường dùng Eviction API theo điều kiện thích hợp; PDB `minAvailable: 1` có thể làm chậm/chặn nếu không còn Pod Ready. Bài **không** dùng `--force`, `--disable-eviction` hay `--delete-emptydir-data`; workload lab không có `emptyDir`. DaemonSet Pods trên worker có thể vẫn còn vì `--ignore-daemonsets`.

Nếu drain không thành công, **không ép xóa Pods**: đọc message, PDB, Node/Pod status, capacity/taints và readiness. Một voluntary eviction bị chặn cũng là kết quả học tập, không phải lý do bỏ bảo vệ.

### Bước 4. Kiểm Pods được bố trí lại

~~~bash
kubectl --context "$CTX" get nodes -o wide
kubectl --context "$CTX" -n ir-recovery-lab rollout status \
  deployment/verified-demo --timeout=240s

kubectl --context "$CTX" -n ir-recovery-lab get pods \
  -l app=verified-demo -o wide

kubectl --context "$CTX" -n ir-recovery-lab get pods \
  -l app=verified-demo -o json |
  jq -e --arg node "$TARGET_NODE" '
    (.items | length == 2)
    and (.items | all(.spec.nodeName != $node))
    and (.items | all(.status.phase == "Running"))
  '
~~~

**Kỳ vọng:** Node đích có trạng thái scheduling disabled, hai Pods của Deployment chạy trên Node khác. `Running` chưa đồng nghĩa Ready; cần xem Deployment availableReplicas và readiness. Nếu không có capacity trên Node khác, rollout có thể thiếu Pods Ready; **không coi recovery PASS**.

### Bước 5. Phân biệt điều vừa kiểm và điều chưa kiểm

| Thao tác lab | Có thể kết luận | Không thể kết luận |
| --- | --- | --- |
| Cordon | Scheduler tránh đặt hầu hết Pods mới lên Node | Node bị cô lập network hoặc attacker đã dừng |
| Drain/PDB | Eviction có thể thực hiện theo điều kiện | Không còn process cũ ngoài API view |
| Pods đổi Node | Controller scheduling hoạt động | Worker mới được build từ signed golden image |
| Rollout status | Controller khôi phục availability | Data integrity hay app business correctness |
| `get node Ready` | Kubelet báo health trạng thái | Host/kernel/firmware không compromise |

**Lab C không tái tạo Node từ image mới**. Nó chỉ thực hành **giai đoạn di chuyển workload**. Trong incident host compromise thật, cần quarantine/fence + evidence + rebuild, và **không uncordon node cũ** nếu chưa được Security phê duyệt.

### Bước 6. Cleanup chỉ trên kind sandbox

Nếu đây là Node lab sạch, có thể uncordon để quan sát scheduling state:

~~~bash
kubectl --context "$CTX" uncordon "$TARGET_NODE"
kubectl --context "$CTX" get nodes
~~~

**Không uncordon node nghi compromised của production.** Sau khi làm xong Lab B/C:

~~~bash
kind delete cluster --name ir-verified-recovery
~~~

Chỉ xóa các file scratch được tạo ở Lab B, sau khi kiểm `LAB_DIR` là đường do `mktemp` cấp:

~~~bash
printf 'Scratch directory: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/kind-config.yaml" "$LAB_DIR/namespace.yaml" \
      "$LAB_DIR/workload.yaml" "$LAB_DIR/old-pod-uids.txt" \
      "$LAB_DIR/new-pod-uids.txt"
cd /tmp
rmdir "$LAB_DIR"
~~~

Không dùng `kubectl delete nodes --all`, `kubectl delete pods --all -A` hay `docker system prune`. Chỉ xóa cluster kind và file lab đã tạo.

**PASS lab C:** Chọn đúng worker có Pod, PDB/eviction được tôn trọng, Deployment có 2 Pods Ready trên Node khác, và người học giải thích được **cordon/drain ≠ quarantine/fencing/node rebuild**.

## 17. Lab D — offline: cổng quyết định node nguồn verified

**Mục tiêu:** Thực hành một **go/no-go gate** trước khi nhận Node mới. So thông tin candidate với “approved golden node catalog” **giả lập** và yêu cầu old node fencing, fresh identity, logging/attestation. Không cần cloud account, quyền cluster hay bất kỳ lệnh xóa/terminate VM nào.

**Điều kiện:** Bash, `jq`, `mktemp` trong local sandbox. Mọi ID và kết quả verification đều **giả**, không thay thế việc verify chữ ký/thực thi attestation từ trusted external service.

### Bước 1. Tạo hồ sơ policy được duyệt

~~~bash
set -euo pipefail
LAB_DIR="$(mktemp -d /tmp/ir-node-gate.XXXXXX)"
cd "$LAB_DIR"

cat > approved-node.json <<'JSON'
{
  "node_image_id": "golden-node-training-v7",
  "launch_template_version": "training-lt-v5",
  "recipe_commit": "synthetic-reviewed-recipe-77",
  "builder_identity": "approved-node-builder-training",
  "kubelet_baseline": "training-kubelet-baseline",
  "cri_baseline": "training-cri-baseline",
  "trust_tier": "sensitive-worker"
}
JSON
~~~

**Không** coi file `approved-node.json` tự tạo là catalog đáng tin. Trong production, catalog nằm dưới release/Cloud/Infra change control với chữ ký/provenance/attestation và audit độc lập; lab chỉ tập ra quyết định trên các fields.

### Bước 2. Tạo hai hồ sơ candidate

~~~bash
cat > candidate-good.json <<'JSON'
{
  "node_image_id": "golden-node-training-v7",
  "launch_template_version": "training-lt-v5",
  "recipe_commit": "synthetic-reviewed-recipe-77",
  "builder_identity": "approved-node-builder-training",
  "kubelet_baseline": "training-kubelet-baseline",
  "cri_baseline": "training-cri-baseline",
  "trust_tier": "sensitive-worker",
  "bootstrap_identity": "new-unique",
  "old_node_fenced": true,
  "old_storage_writer_disabled": true,
  "attestation_checked": true,
  "logging_healthy": true,
  "admission_healthy": true
}
JSON

cat > candidate-unsafe.json <<'JSON'
{
  "node_image_id": "unreviewed-node-training-v8",
  "launch_template_version": "training-lt-v5",
  "recipe_commit": "synthetic-reviewed-recipe-77",
  "builder_identity": "approved-node-builder-training",
  "kubelet_baseline": "training-kubelet-baseline",
  "cri_baseline": "training-cri-baseline",
  "trust_tier": "sensitive-worker",
  "bootstrap_identity": "reused-old",
  "old_node_fenced": false,
  "old_storage_writer_disabled": false,
  "attestation_checked": false,
  "logging_healthy": true,
  "admission_healthy": true
}
JSON

jq -e . approved-node.json candidate-good.json candidate-unsafe.json \
  >/dev/null
echo "PASS: synthetic candidate records parse"
~~~

### Bước 3. Viết test policy và kiểm cả trường hợp cho phép/cấm

~~~bash
NODE_POLICY='
  .node_image_id == $approved[0].node_image_id
  and .launch_template_version == $approved[0].launch_template_version
  and .recipe_commit == $approved[0].recipe_commit
  and .builder_identity == $approved[0].builder_identity
  and .kubelet_baseline == $approved[0].kubelet_baseline
  and .cri_baseline == $approved[0].cri_baseline
  and .trust_tier == $approved[0].trust_tier
  and .bootstrap_identity == "new-unique"
  and .old_node_fenced == true
  and .old_storage_writer_disabled == true
  and .attestation_checked == true
  and .logging_healthy == true
  and .admission_healthy == true
'

jq -e --slurpfile approved approved-node.json \
  "$NODE_POLICY" candidate-good.json >/dev/null
echo "PASS: candidate-good matches every training gate"

if jq -e --slurpfile approved approved-node.json \
  "$NODE_POLICY" candidate-unsafe.json >/dev/null; then
  echo "FAIL: candidate-unsafe was incorrectly approved" >&2
  exit 1
else
  echo "PASS: unsafe candidate rejected; inspect its failed conditions"
fi
~~~

**Bằng chứng:** Candidate good PASS trên dataset giả lập; candidate unsafe FAIL vì image chưa được duyệt, identity tái sử dụng, old node chưa bị fence và storage writer chưa bị vô hiệu. Một rule chỉ kiểm Node `Ready=true` sẽ **bỏ sót** toàn bộ những vấn đề đó.

### Bước 4. Phân biệt unit test với xác minh thực tế

**Đây chỉ là kiểm logic.** Các boolean `attestation_checked: true`, `logging_healthy: true` trong JSON **không phải bằng chứng thật**: attacker có thể thay file. Ở production, những giá trị này phải đến từ các nguồn có kiểm chứng:

- Cloud image metadata/image copy + trust root từ cloud control plane đủ tin;
- Node image build attestation/digest/signature được verify độc lập;
- Cloud launch template/IaC approval ở phiên bản cụ thể;
- Instance identity/CSR/kubelet and IAM credentials được cấp mới;
- Fencing confirmation từ cloud/storage provider, không chỉ Kubernetes Pod status;
- Node readiness, security agent heartbeat, guest/VMM/kernel inventory và cloud audit;
- Admission/SIEM checks chứng minh security policy vẫn enforce.

Nếu một required gate không có evidence, ghi **UNKNOWN/NO-GO**, không đặt field `true` để điều kiện thông qua.

### Bước 5. Cleanup

~~~bash
printf 'Node gate scratch: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/approved-node.json" \
      "$LAB_DIR/candidate-good.json" \
      "$LAB_DIR/candidate-unsafe.json"
cd /tmp
rmdir "$LAB_DIR"
~~~

**PASS lab D:** Positive/negative policy tests đúng, xác định rõ các điều kiện gây NO-GO và có khả năng diễn giải nguồn dữ liệu nào cần một cryptographic/security verification **thực**. Không node/VM nào bị tạo hay xóa trong lab.

## 18. Lab E — kiểm kê read-only trước recovery trên cluster được cấp quyền

**Mục tiêu:** Tạo bảng bằng chứng trạng thái **workload/container image/Node** mà người điều tra **thực sự nhìn thấy** trong một namespace/cluster được phép. Không thay thế tài nguyên, không lấy token hay node forensic bundles, không đọc registry/cloud credentials.

**Điều kiện:** `kubectl`, `jq`, Kubernetes context và RBAC đã được platform owner cấp. Nếu thiếu quyền cluster-scope, chỉ báo scope limitation; không xin thêm cluster-admin để hoàn thành bài.

### Bước 1. Xác minh context và quyền

~~~bash
kubectl config current-context
NS="APPROVED_NAMESPACE"

kubectl auth can-i get deployments -n "$NS"
kubectl auth can-i get pods -n "$NS"
kubectl auth can-i list pods -n "$NS"
kubectl auth can-i get nodes
kubectl auth can-i list events -n "$NS"
kubectl auth can-i get pods/log -n "$NS"
~~~

**Nếu trả `no`:** Ghi quyền bị giới hạn, **không** chuyển qua cluster khác hoặc impersonate account để né policy. Việc lấy log từ Pod có thể tiết lộ credential nếu ứng dụng log sai; giữ phạm vi và redaction.

### Bước 2. So source image trong Deployment và imageID ở Pod status

~~~bash
NS="APPROVED_NAMESPACE"
DEPLOY="APPROVED_DEPLOYMENT"
POD="APPROVED_POD"

kubectl get deployment -n "$NS" "$DEPLOY" -o json |
  jq '{
    deployment: .metadata.name,
    replicas: .spec.replicas,
    desiredImages: [.spec.template.spec.containers[] |
      {name, image, imagePullPolicy}],
    templateSecurity: .spec.template.spec.securityContext,
    serviceAccount: .spec.template.spec.serviceAccountName
  }'

kubectl get pod -n "$NS" "$POD" -o json |
  jq '{
    podUID: .metadata.uid,
    namespace: .metadata.namespace,
    name: .metadata.name,
    node: .spec.nodeName,
    phase: .status.phase,
    containers: [.status.containerStatuses[]? |
      {name, image, imageID, restartCount, ready}]
  }'
~~~

**Quan sát:** Desired image reference nằm trong controller template, còn `imageID` do runtime báo trong Pod status. Cả hai cần được đối chiếu với **trusted registry/release evidence**. Nếu image tag mutable và chưa có pinned digest, câu hỏi “đúng byte nào đã chạy?” còn mở. Nếu Node bị nghi compromise, status từ chính node đó có thể không đáng tin độc lập.

### Bước 3. Node inventory nếu được cấp quyền

~~~bash
NODE="APPROVED_NODE"

kubectl get node "$NODE" -o json |
  jq '{
    node: .metadata.name,
    providerID: .spec.providerID,
    unschedulable: (.spec.unschedulable // false),
    nodeInfo: {
      osImage: .status.nodeInfo.osImage,
      kernelVersion: .status.nodeInfo.kernelVersion,
      kubeletVersion: .status.nodeInfo.kubeletVersion,
      containerRuntimeVersion: .status.nodeInfo.containerRuntimeVersion,
      architecture: .status.nodeInfo.architecture
    },
    conditions: [.status.conditions[]? |
      {type, status, reason}]
  }'
~~~

**Giới hạn:** Đây là **Node object/status do Kubernetes nhận**, không phải xác thực cloud instance image ID/launch template/kubelet cert provenance. Cloud/IAM/SRE owner phải đối chiếu provider instance inventory, image catalog/build records, IAM, boot attestations và cloud audit từ management plane đủ tin.

### Bước 4. Kiểm Events trong khoảng được phép

~~~bash
kubectl get events -n "$NS" --sort-by=.lastTimestamp
kubectl describe pod -n "$NS" "$POD"
~~~

Nếu Event log trống, có thể do TTL/permissions/aggregation, không chứng minh Deployment chưa từng thay. Nếu cần biết **ai tạo/sửa workload**, dùng Kubernetes API audit (khi enabled và có quyền xem), GitOps history và cloud log sink; không tự nhận Events thay cho audit.

### Bước 5. Bảng đánh giá trust dựa trên evidence, không đoán

| Câu hỏi | Nguồn bằng chứng | Kết quả ghi |
| --- | --- | --- |
| Live Pod đang tham chiếu image nào? | PodSpec, status imageID | VERIFIED / NOT VERIFIED / UNKNOWN |
| Digest đã ký đúng signer/identity? | Registry signature + trusted release policy | VERIFIED / NOT VERIFIED / UNKNOWN |
| Source/build provenance hợp lệ? | CI attestations, Git approval, independent verifier | VERIFIED / NOT VERIFIED / UNKNOWN |
| Node chạy OS/kernel/CRI nào? | Node status, provider host/instance inventory | VERIFIED / NOT VERIFIED / UNKNOWN |
| Node image + launch template thuộc approved catalog? | Cloud management + image records đủ tin | VERIFIED / NOT VERIFIED / UNKNOWN |
| Kubelet/node IAM được cấp mới? | CSR/cloud IAM logs, bootstrap records | VERIFIED / NOT VERIFIED / UNKNOWN |
| Old node đã bị fence/không thể ghi? | Infrastructure/storage fencing confirmation | VERIFIED / NOT VERIFIED / UNKNOWN |
| PVC/DB dữ liệu đủ integrity? | Data owner, CSI/storage/DB audit | VERIFIED / NOT VERIFIED / UNKNOWN |
| Audit/runtime alert pipeline đang hoạt động? | Control plane, SIEM/collector health | VERIFIED / NOT VERIFIED / UNKNOWN |

**PASS lab E:** Người học ghi rõ coverage và quyền; phân biệt được trạng thái Kubernetes với nguồn cloud/CI/registry; không coi `Node Ready` hay `Pod Ready` là toàn bộ trust proof; không tạo/sửa/xóa tài nguyên cluster.

## 19. Những lỗi recovery thường gặp và cách tránh

### 19.1. “Rollout restart” thay vì đổi nguồn

Chạy `kubectl rollout restart` khi image tag vẫn trỏ tới cùng artifact compromised sẽ tạo lại cùng rủi ro. **Biện pháp:** Chỉ định immutable approved digest; kiểm signer/provenance; kiểm release config/SA/Secrets và verify image đã deploy.

### 19.2. “Có signature là chắc chắn sạch”

Một key ký bị đánh cắp có thể ký image độc hại; một trusted builder có thể bị tấn công; signed artifact vẫn có CVE hoặc logic bug. **Biện pháp:** Trust identity/roots, release approvals, provenance, SBOM/CVE, threat model, scans, incident key revocation và independent rebuild.

### 19.3. Chuyển workload sạch sang node đã compromise

Người trực có thể scale-up Deployment nhưng scheduler đưa Pods mới lên node vẫn đang bị attacker chiếm. **Biện pháp:** Quarantine/fence node nghi vấn, protect scheduling labels, dùng node pool verified và kiểm placement sau rollout.

### 19.4. Recreate VM từ launch template bị tráo

VM mới từ một launch template/user data/machine image bị sửa bởi attacker vẫn có persistence. **Biện pháp:** So cloud image ID/launch template version với approved external catalog, source recipe/signing, bootstrap identity và cloud IAM. Nếu cloud management trust bị chiếm, escalates recovery lên tầng đó.

### 19.5. Force-delete StatefulSet Pod trước khi fence node cũ

Khi node không kết nối, process cũ có thể còn ghi storage dù API object biến mất. **Biện pháp:** Fencing/CSI detach, application quorum, DB recovery và data integrity check trước khi cho writer mới hoạt động. Đừng xem PDB là fencing.

### 19.6. Chỉ xóa Secret tại Kubernetes

Credential đã bị lộ có thể còn sessions ở cloud, DB, KMS hoặc external SaaS. **Biện pháp:** Xác định credential lifecycle, revoke/rotate ở issuer/downstream, giảm RBAC/IAM, audit và thay workload identity khi cần.

### 19.7. “No alerts” = “recovery complete”

Collector/host sensor/API audit có thể chưa hoạt động ở node mới hoặc đang mất dữ liệu. **Biện pháp:** Kiểm heartbeat, dropped logs, audit policy/backend, detector health và chạy canary test không lộ token. Không mở traffic nhạy cảm khi critical evidence không có.

### 19.8. “Rollback về image cũ” mà không xem dữ liệu

Một app cũ có thể không hỗ trợ DB schema đã migrate, hoặc dữ liệu đã bị sửa. **Biện pháp:** Canary/compatibility test, DB backup/restore plan, business reconciliation và chỉ rollback tới **verified safe state**.

### 19.9. Xóa chứng cứ để đỡ cảnh báo

Xóa Pods/Nodes ngay có thể làm mất forensic signals; tắt alerts hoặc audit vì quá nhiều noise làm mất coverage. **Biện pháp:** Phân loại urgency, preserve evidence theo IR plan, limit notification nhưng giữ evidence/retention, ghi change ticket và owner.

### 19.10. Bỏ qua Pods cùng Node và shared platform

Nếu Node bị root compromise, Pod khác đồng trú có thể bị ảnh hưởng qua host kernel, runtime, CSI, kubelet và Node IAM. **Biện pháp:** Inventory co-located Pods/volumes/identities/cloud sessions, di chuyển sang safe pool và kiểm cluster-wide patterns trước khi coi scope chỉ là một Pod.

## 20. Runbook ứng phó mẫu: thay workload từ artifact được verify

Runbook dưới đây mô tả **thứ tự hành động và điều kiện xác minh**. Không chạy như script production; mỗi quyết định containment/destroy/credential rotation cần quyền và phê duyệt theo incident policy.

### 20.1. Khi nào kích hoạt?

- App bị RCE hoặc phát hiện mã độc chạy trong Pod.
- Image digest/release không khớp catalog hoặc không còn đáp ứng vulnerability policy.
- API/cloud credentials của workload có thể bị lộ.
- Runtime behavior/egress bất thường cho thấy persistence ở process/container.
- Security owner quyết định cần loại bỏ toàn bộ Pod instances cũ.

### 20.2. Vai trò và thông tin đầu vào

~~~text
Incident ID / commander:
Service + namespace + owner:
Time window UTC + suspected compromise start:
Affected workload controller(s) + Pod UIDs + imageIDs:
Node(s) + node pool + trust tier:
Source commit / CI run / builder ID / OCI digest / signatures:
SA + Kubernetes RBAC + cloud workload identity:
Secret/PVC/CSI/IAM / data sensitivity:
Evidence owner / storage / allowed forensic scope:
Approved candidate release digest:
Storage migrations / cleanup + recovery point:
SLO, traffic routing and max allowed outage:
Approval for containment/deploy/rollback:
~~~

### 20.3. Quy trình thực hiện

1. **Triage và khoanh vùng:** Dựa trên app/runtime/host logs, API/cloud audit và image provenance để xác định Pod/Node/identities bị ảnh hưởng. Không giả định root cause chỉ vì cùng thời điểm có deployment.
2. **Preserve evidence:** Thu Pod UID/PodSpec/imageID, audit records, Node/CRI signals, network/registry events và workload trace trong giới hạn quyền. Ghi chain of custody, clock skew và missing gaps.
3. **Containment:** Theo threat model, hạn egress/ingress và credentials, rút traffic khỏi Pod bị nghi hoặc cô lập Node. Đánh giá có cần giữ Pod đang chạy để forensic hay chặn ngay.
4. **Đánh giá source:** Dừng dùng compromised tag/build/release. Verify candidate digest, signer identity, build provenance, source approval, SBOM/vulnerability policy và registry trust.
5. **Kiểm node:** Có evidence host compromise không? Nếu có, **dùng runbook node** trước khi đặt workload mới. Nếu không, đánh giá node pool, Node IAM, monitoring health và placement.
6. **Identity/data:** Rotate/revoke credentials đáng ngờ, kiểm Secret mounts, cloud STS, DB/API roles, PVC integrity, data changes; tránh dùng identity đã bị chiếm.
7. **Prepare deployment:** Render manifest/canary và chạy admission/static policy tests, verify SecurityContext/RuntimeClass/NetworkPolicy/StorageClass, DB migration/backup plan.
8. **Deploy từ nguồn được duyệt:** CI/GitOps hoặc break-glass workflow có audit, dùng image digest bất biến và protected release commit; không deploy thủ công từ laptop/registry path chưa verify.
9. **Validation:** Kiểm new Pod UID/imageID, placement vào verified node pool, readiness, errors/latency, data consistency, identity/egress, logs/alerts, API audit and negative policy tests.
10. **Cutover/closure:** Chỉ mở traffic khi hard gates PASS; tiếp tục monitoring trong cửa sổ đã định, giữ rollback target **cũng phải verified safe**, ghi kết quả evidence và action items.

### 20.4. Những nguồn kiểm chứng được phân công

| Kiểm | Owner | Bằng chứng chấp nhận |
| --- | --- | --- |
| Image/commit signed provenance | Supply chain/DevSecOps | Verification report có trust roots/identity/digest |
| PodSpec/admission | Platform/Security | Rendered config, denied unsafe manifest test, live spec |
| Cloud/SA identity | IAM/Security | RBAC/STS/Secret rotation audit, least-privilege test |
| Node runtime | Platform/Cloud | Node image catalog, bootstrap, host/guest kernel/CRI, provider metadata |
| Storage/backend | DB/data owner | Snapshot consistency, writer fencing, integrity tests |
| Availability | App/SRE | Readiness, functional smoke, SLO metrics |
| Detection coverage | Security monitoring | Collector health, audit records, runtime alerts |

**Runbook complete** nghĩa các owner đã cung cấp bằng chứng đủ tin, không phải chỉ “Pod Running” hoặc “incident ticket Closed”.

## 21. Runbook ứng phó mẫu: nghi node bị compromise

**Thay node từ nguồn đã kiểm chứng** là công việc có thể tác động nhiều Pods, StatefulSets và cloud infrastructure. Không có một chuỗi lệnh shell chung an toàn cho mọi provider, phiên bản CSI hoặc mô hình managed Kubernetes; dùng quy trình cloud/platform cụ thể đã được approve.

### 21.1. Giai đoạn 1 — xác định phạm vi và mức tin cậy

1. Kiểm alerts/host security evidence từ Node, CI/node image provenance, kubelet/CRI logs, cloud API audit, image digest và audit của Node object.
2. Liệt kê co-located Pods/ServiceAccounts/Secrets/volumes/credentials có thể bị ảnh hưởng và node pool/cluster khác dùng cùng image/template.
3. Xác định các nguồn forensic nào đủ tin nếu host đã bị chiếm; tránh chỉ dựa vào `kubectl describe node` hoặc local log do attacker có thể chỉnh.
4. Chốt mức containment được phép: isolate network/IAM, stop workload, cordon/drain, shutdown/fence và emergency availability tradeoffs.

### 21.2. Giai đoạn 2 — containment và bảo toàn chứng cứ

1. Đánh giá **đường ra cloud/registry/network** và vùng data/tenant dễ tổn thương; áp cloud/network quarantine từ control plane đủ tin khi cần.
2. Đặt node unschedulable để tránh nhận thêm workloads, nhưng **đừng gọi đây là isolation**; processes cũ vẫn có thể hoạt động.
3. Preserve forensic materials qua công cụ/platform procedure, ghi acquisition provenance, hash/access/retention; hạn dữ liệu chứa token.
4. Nếu data plane có writer, phối hợp DB/storage owner **fence node cũ** trước khi cho writer thay thế.
5. Điều tra node IAM, kubelet certificates, bootstrap tokens, CNI/CSI credentials, các workload tokens từng mount; xử lý revoke/rotation theo issuer.

### 21.3. Giai đoạn 3 — loại node không đáng tin

Sau khi approved:

- Dùng managed node pool/ASG/infra orchestration để drain/terminate/quarantine theo cơ chế provider; tránh thao tác root “lau dọn” trên host.
- Khi Node không liên lạc, **không force-delete StatefulSet/DB Pod** trước khi có bằng chứng node đã bị fence.
- Thu hồi quyền cloud instance, hạn Node API identity theo policy và kiểm CSR/certificate trust.
- Không tái sử dụng root disk, bootstrap user data, mutated CNI config hay credential cache từ Node nghi xâm nhập làm source cho Node mới.
- Giữ exception/Security evidence đúng retention; không xóa logs/audit để làm dashboard “sạch”.

### 21.4. Giai đoạn 4 — dựng node mới từ trust root đủ độc lập

1. Security/Cloud xác minh approved golden image/AMI/OS build recipe, chữ ký/attestation khi hỗ trợ, kernel/kubelet/CRI/CNI/CSI và security sensor.
2. Kiểm launch template/node pool version, cloud IAM, instance metadata settings, KMS, boot user data; so với IaC/Git đã duyệt.
3. Tạo Node **mới có danh tính/bootstrap credentials mới**, không clone node kubeconfig bị nghi lộ.
4. Đọc health/runtime details từ trusted provider/agent và đối chiếu Node object; nếu có attestation, validate measurement against policy.
5. Chỉ cấp protected node labels/taints và cho scheduling sau khi các required controls PASS.

### 21.5. Giai đoạn 5 — đưa workload vào và chứng minh an toàn

- Reschedule/redeploy **từ signed/pinned known-good image** và approved GitOps manifests.
- Kiểm Node và workload identities, Secret mounts, PSS/PSA, runtime handler, egress/storage.
- Đối với persistent volumes: verify old writer fenced, CSI attach/detach, DB leader/quorum, integrity/backup.
- Kiểm app readiness, customer transaction consistency, latency/throughput, Node capacity và log/security sensor health.
- Theo dõi Node mới và các Nodes khác trong cùng pool để phát hiện nếu root cause nằm ở shared image/CI.
- Ghi incident record: Node instance/image IDs, launch template, identities rotated, workloads recovered, remaining risks và gaps.

### 21.6. Stop conditions cho Node replacement

**Không tiếp tục cutover** nếu:

- Approved node image catalog/CI signer/launch template còn nằm dưới quyền attacker;
- Không chứng minh old node đã ngừng có khả năng ghi vào data khi có nguy cơ split-brain;
- Node mới dùng lại credentials cũ/không xác minh được IAM;
- Missing admission/security agent/logging là critical coverage gap;
- Stateful data có integrity unknown nhưng workload dự kiến ghi mới;
- Node không đủ capacity hoặc required RuntimeClass/CSI/NetworkPolicy không hoạt động.

Giữ dịch vụ ở trạng thái **degraded/fail-closed có kiểm soát** nếu cần; không ép Pod vào unverified node chỉ để làm biểu đồ availability đẹp.

## 22. Recovery metrics và evidence phải khác nhau

### 22.1. Chỉ số vận hành

| Chỉ số | Ý nghĩa | Cảnh báo cách diễn giải |
| --- | --- | --- |
| MTTD | Thời gian phát hiện sự cố | Phụ thuộc thời điểm bắt đầu được xác định |
| MTTC/containment duration | Thời gian từ phát hiện đến hạn chế tác động | Cordon đơn thuần không đồng nghĩa containment |
| MTR/MTTR | Thời gian phục hồi dịch vụ | Dịch vụ Ready không đồng nghĩa trust restored |
| Time-to-trusted-artifact | Thời gian verify/rebuild được image đủ tin | Không rút ngắn bằng bỏ signature/provenance |
| Time-to-trusted-node | Thời gian verify/provision node đúng baseline | Cần nguồn image/identity/attestation evidence |
| Credentials revoked | Bao nhiêu issuer/roles/sessions đã xử lý | Đếm “Secret được xóa” không đủ |
| Workloads moved to safe pool | Số Pod/Node/tenants đã thay và verify | Không tính Pod chạy trên compromised Node |
| Data restore integrity | Kết quả checksum/DB consistency/reconciliation | Snapshot có thể chứa persistence |
| Security alert coverage | Audit/runtime/cloud logs đủ phủ sau rebuild | No alerts không chứng minh healthy |
| Repeat compromise rate | IOC tái xuất hiện sau recovery | Có thể root cause nằm ở build/CI/control plane |

### 22.2. So sánh ba mốc cần ghi

~~~text
T0: First suspected compromise time (range / uncertainty)
T1: Harm contained / credentials and network exposure limited
T2: Verified artifact + node/identity/data trust gates passed
T3: Customer service fully restored and monitored

T1 có thể trước T2, và T3 không tự động đồng nghĩa T2.
Nếu T3 trước T2, ghi rõ thời gian dịch vụ hoạt động trong
degraded/exception mode và người phê duyệt rủi ro.
~~~

Tách **khôi phục availability** với **khôi phục trust** giúp đội điều hành không đóng sự cố chỉ vì dashboard xanh lại.

### 22.3. Post-incident regression tests

- Image tag mutable bị thay phải fail policy hoặc được phát hiện trước release.
- Một signature có signer identity không nằm trong allowlist phải bị reject.
- Vulnerable digest đã quarantined không được reintroduce bởi GitOps/rollback.
- PSA Restricted phải từ chối Pod privileged/hostPath trong canary test.
- Workload nhạy cảm không được schedule lên Node thiếu protected trust label/handler.
- Node thiếu CNI/CSI/security agent hoặc attestation cần fail closed khi policy yêu cầu.
- Untrusted node credentials/SA/cloud sessions cũ không còn quyền dự kiến.
- Stateful recovery phải có data consistency/fencing tests và không tạo dual writers.
- Audit/collector outages phải phát coverage alert, không khiến detections im lặng vô hình.

**Không thử khai thác container escape hay đọc Secret thật** để “xác minh” recovery. Dùng negative authorization/admission tests, sample credentials giả và synthetic audit events khi thích hợp, kết hợp với controls/forensic evidence do owner cung cấp.

## 23. Checklist nghiệm thu trước khi đóng recovery phase

| Nhóm | Điều kiện PASS | Minh chứng cần ghi |
| --- | --- | --- |
| Incident ownership | Có commander, Severity, timeline, scope và owner | Case ID, quyết định/phê duyệt |
| Evidence preservation | Thu Pod UID/imageID, runtime/host/API/cloud logs đúng quyền | Chain of custody, queries, hashes |
| Attack hypothesis | Có root cause hoặc các giả thuyết/rủi ro còn mở rõ | Incident summary và unknowns |
| Containment | Đường gây hại đã bị hạn đúng trust boundary | Network/cloud/IAM/admission audit |
| Release source | Git branch/commit/review đã xác nhận đủ tin | Signed approval/PR/commit evidence |
| Build provenance | Builder/workflow/materials có attestation phù hợp | CI/release verifier report |
| OCI identity | Dùng digest bất biến, không chỉ `:stable` hoặc `:latest` | Approved digest + platform manifest |
| Signature | Signer identity/trust roots/issuer được verify | Verify result, trust policy version |
| SBOM and CVE | Components/vulnerability policy đủ đạt, exceptions reviewed | SBOM+scan decision tại recovery time |
| Registry integrity | Quyền push/pull/retag và nguồn artifact bảo vệ | Registry audit, immutable policy |
| Signing compromise | Key/CI builder/registry credentials đã điều tra và xử lý | Revoke/reissue attestations và ticket |
| Deployment config | Controller template/rendered manifests được duyệt | GitOps commit + manifest hash |
| Pod security | Non-root, drop caps, no privileged/hostPath/socket | PSA/CI/admission negative tests |
| Workload identity | SA/RBAC/cloud IAM mới hoặc đã verify least privilege | Token/IAM/STS audit, permission test |
| Secrets | Credential nghi bị lộ đã rotate/revoke ở đúng issuer | Secret manager/KMS/DB confirmations |
| Network controls | Egress/ingress/mTLS/metadata access phù hợp | NetworkPolicy/CNI/cloud flow tests |
| Storage and data | PVC/CSI/DB/backups không có persistence/corruption | Data owner integrity/recovery report |
| Quarantine Node | Node nghi compromised không còn nhận workload/traffic | Cloud/network controls; không chỉ cordon |
| Old writer fencing | Node/Pod cũ không thể ghi data trước cutover | Provider/CSI/DB fencing evidence |
| Golden image | Image ID/recipe/version từ approved builder, đủ patch | Cloud/node image catalog provenance |
| Launch template | Node pool/IaC/user data không bị tráo | Template version + independent approval |
| Node bootstrap | Kubelet/node identity/CSR/IAM không tái dùng compromised keys | Auth/cloud evidence |
| Node software | Kernel/CRI/kubelet/CNI/CSI/LSM/monitoring đúng baseline | Inventory + security health |
| Node trust label | Placement labels/taints từ nguồn đáng tin | Node policy/NodeRestriction review |
| Capacity/PDB | Có node/resources để rollout/drain an toàn | Replica availability, PDB/eviction check |
| Stateful compatibility | Quorum/leader/DB schemas và PV modes đúng | Restore drill, WAL consistency |
| Readiness | Smoke tests + business transactions đúng | Application test reports |
| Runtime observation | New Pods đúng Node, imageID, Pod UIDs và security controls | Pod status, registry/admission correlation |
| Observability | App/CRI/host/cloud/API audit đang thu đúng dữ liệu | Collector health, source coverage test |
| Incident detection | IOC/rule/tamper/compromised digest bị phát hiện/chặn | Regression results |
| Rollback target | Có verified safe rollback hoặc fail-closed path | Release catalog và runbook |
| Post-cutover monitoring | Có canary/SLO/error budget và thời gian theo dõi | Dashboards/owner acknowledgements |
| Exceptions | Có phê duyệt, scope, thời hạn, biện pháp bù | Risk acceptance ticket |
| Final sign-off | Security/SRE/App/Data owner xác nhận đủ các hard gates | Signed incident recovery record |

**Nếu một hard security gate quan trọng là UNKNOWN, không tự điền PASS.** Recovery có thể đang trong chế độ **degraded/conditionally accepted**, nhưng phải công khai phần rủi ro và người phê duyệt. Không xem bảng checklist là chứng cứ nếu các nguồn dữ liệu chưa được thu.

### 23.1. Phân biệt kết quả của các lab

| Lab | Positive evidence | Negative evidence | Không chứng minh |
| --- | --- | --- | --- |
| A — hash local | File gốc khớp checksum | Manifest bị sửa không khớp | Signer/CI/OCI artifact trusted |
| B — rollout `kind` | Deployment hai Pods Ready, UIDs mới | Không còn UID cũ sau template update | Image tag sandbox có signature |
| C — drain `kind` | Pods reschedule khỏi worker, PDB không bypass | Không còn app Pod trên drained worker | Node được rebuild hoặc bị quarantine |
| D — node gate offline | Good candidate PASS synthetic policy | Unsafe candidate FAIL vì source/identity/fencing | Attestation/cloud fencing thực |
| E — read-only inventory | Nắm desired image vs imageID, Node info/limits | Không suy Node Ready = signed golden image | Security/control-plane đã sạch hoàn toàn |

## 24. Câu hỏi tự đánh giá và tình huống phỏng vấn

### 24.1. Câu hỏi

**Câu 1.** Vì sao `kubectl delete pod` không phải biện pháp đầy đủ để loại mã độc khi image tag đã bị tráo?

**Câu 2.** OCI digest bảo đảm điều gì và **không** bảo đảm điều gì?

**Câu 3.** Signature verification PASS có đồng nghĩa image không có vulnerability/zero-day không?

**Câu 4.** Cần kiểm những yếu tố nào ngoài chữ ký trước khi coi image là known-good?

**Câu 5.** Tại sao user-provided release annotation `verified-by-release-gate` không phải chứng cứ provenance?

**Câu 6.** Một CI signing key bị nghi lộ. Có thể ký lại image bằng key cũ để khôi phục trust không?

**Câu 7.** Phân biệt `cordon`, `drain`, cloud/network quarantine và instance fencing.

**Câu 8.** Vì sao cordon không ngăn attacker dùng egress/credentials trên Node đã compromise?

**Câu 9.** Khi Node mất kết nối, vì sao force-deleting StatefulSet Pod có thể gây split-brain?

**Câu 10.** Kubernetes `ReadWriteOnce` có đảm bảo chỉ một Pod duy nhất ghi được PVC không?

**Câu 11.** Một node mới có `Ready=true`. Tại sao vẫn chưa chứng minh node có nguồn đáng tin?

**Câu 12.** Tại sao tạo VM từ launch template bị attacker sửa có thể tái nhiễm?

**Câu 13.** `kubectl delete node` có tự revoke mọi kubelet certificate, cloud role và token không?

**Câu 14.** Vì sao ServiceAccount JWT bị sao chép không tự biến mất trên mọi hệ thống khi Pod bị xóa?

**Câu 15.** Những nguồn nào giúp xác định Pod mới thực sự chạy image nào?

**Câu 16.** Khi Kubernetes Deployment rollout thành công, có thể bỏ smoke/security/data validation không?

**Câu 17.** Nếu app mới chạy trên node cũ đang bị nghi root compromise, điều gì còn rủi ro?

**Câu 18.** Một image có SBOM và scan PASS có được phép bỏ signature/provenance không?

**Câu 19.** Vì sao snapshot backup lấy sau thời điểm compromise có thể không phải recovery point sạch?

**Câu 20.** Vì sao rollback tới bản app cũ có thể gây lỗi database dù bản đó được ký?

**Câu 21.** Trong Lab A, attacker sửa được cả release manifest và file checksum thì việc kiểm hash còn chứng minh source authenticity không?

**Câu 22.** Trong Lab B, Pod UID đổi sau rollout có chứng minh image patched/CVE fixed không?

**Câu 23.** Trong Lab C, Pods đã chạy trên worker còn lại có chứng minh node cũ bị fence chưa?

**Câu 24.** Trong Lab D, `attestation_checked: true` là kết quả của trusted verifier hay một string do người làm lab nhập?

**Câu 25.** Một Node source được ký đúng nhưng cloud account quản lý launch template bị chiếm. Phải xử lý scope thế nào?

**Câu 26.** Trường hợp nào nên chấp nhận degraded/fail-closed recovery hơn là phục hồi ngay 100% lưu lượng?

**Câu 27.** Vì sao cần kiểm CI/GitOps controller và admission policy trong quá trình recovery?

**Câu 28.** “Không còn security alerts sau rebuild” có đủ để đóng incident không?

**Câu 29.** Phân biệt `availability restored` và `trust restored`.

**Câu 30.** Với node root compromise, những tài nguyên nào ngoài Pod trên node cần xem xét bị ảnh hưởng?

### 24.2. Đáp án gợi ý

1. Controller có thể tạo Pod mới từ cùng tag bị tráo hoặc cùng vulnerable digest; cần trusted artifact và manifest/policy mới.
2. Digest định danh nội dung artifact OCI khi resolve đúng; không chứng minh signer, builder, vulnerability-free hay node trust.
3. **Không.** Signature chứng minh điều kiện cryptographic identity/claims của verifier, không chứng minh mọi thuộc tính bảo mật của code.
4. Git approval, builder/provenance, trust roots, digest, SBOM/CVE/malware policy, registry/access, Kubernetes manifest/IAM và Node trust.
5. Annotation có thể bị người deploy tự đặt; chỉ là metadata, không phải cryptographic verification từ nguồn độc lập.
6. **Không.** Phải thu hồi/rotate signer và tái lập trusted builder/release chain.
7. Cordon chặn scheduling phần lớn Pods mới; drain evict Pods; quarantine hạn network/IAM; fencing đảm bảo old host/writer không tiếp tục hoạt động/ghi data theo provider.
8. Cordon không dừng processes đang chạy, không chặn network/host API hoặc làm mất cloud instance role.
9. API có thể mất visibility về process cũ còn chạy và ghi storage, rồi start writer mới ở nơi khác; cần fencing/quorum/CSI/storage checks.
10. **Không.** RWO là node-oriented access mode; nhiều Pods trên cùng node có thể dùng được. RWOP có semantics khác và yêu cầu CSI support.
11. Node Ready là kubelet health signal; chưa verify image catalog, launch template, firmware/kernel/CRI, credentials hay boot attestation.
12. Node mới sao chép cùng bootstrap/malicious image/user data; cần trusted external image recipe/catalog/IaC/approval.
13. **Không nhất thiết.** Xóa Kubernetes object không tự vô hiệu mọi x509 cert/STS/session/issuer; phải có credential/CA/IAM procedure riêng.
14. Token/session có thể đã được copy và còn hiệu lực theo issuer/audience/TTL/authorization hoặc external federation; cần revoke/rotate, audit theo scope.
15. Desired Deployment/Pod spec, live Pod `status.containerStatuses[].imageID`, registry digest/manifest, signed release records và node/CRI provenance từ đủ nguồn tin.
16. **Không.** Rollout chỉ xác nhận controller availability theo criteria; chưa chứng minh image security, IAM/data integrity/business behavior.
17. Host có thể đọc/manipulate runtime, credentials, network/volumes và process mới; cần trusted node pool hoặc rebuild.
18. **Không.** SBOM/scan và cryptographic identity bổ sung nhau; nguồn build/release vẫn phải được kiểm.
19. Snapshot có thể giữ malware/persistence hoặc dữ liệu bị sửa; cần timeline/integrity checks và replay legitimate transactions.
20. DB schema/data đã migrate có thể không backward compatible; phải kiểm migrations, backups/restore, functional correctness và reconciliation.
21. **Không.** Attacker có thể tính lại checksum của manifest bị sửa; cần trusted external digest/signature/provenance.
22. **Không.** Trong lab B image không đổi; Pod UID mới chỉ chứng minh controller tạo instances mới.
23. **Không.** Drain/scheduling không tự tắt host/network hoặc chứng minh old writer không còn.
24. Là string giả lập trong JSON lab; attestation thật cần trusted verifier, measurement/policy/nonce và trust root phù hợp.
25. Nâng phạm vi lên management/cloud account trust, không đơn thuần scale node pool; kiểm IAM, IaC, image catalog và nguồn độc lập.
26. Khi artifact signer/build, Node source, credential revocation, old writer fencing hoặc data integrity chưa đạt hard gate; cần risk approval.
27. Chúng có thể bị actor sửa để tạo lại Pod không trusted hoặc bypass image/security policy, khiến recovery lặp lại compromise.
28. **Không.** Sensor/API audit có thể mất dữ liệu hoặc attacker đã dừng hành vi; kiểm telemetry health và post-recovery security tests.
29. Availability restored là khách hàng lại sử dụng được dịch vụ theo SLO; trust restored là nguồn code/node/identity/data/policy đã được kiểm theo incident scope.
30. Co-located Pods, ServiceAccounts/Secrets, node/kubelet/cloud credentials, CSI/PVC/data, CNI/runtime, registry, IAM và cluster/control plane theo evidence.

### 24.3. Bài tập tình huống: recovery trong một cluster nhiều tenant

**Tình huống giả lập, không có hệ thống thật:** Cluster `training-shared` có node pool chạy CI jobs nhận pull requests từ bên ngoài. Một node đang chạy CI job, Pod xử lý dữ liệu khách hàng và DaemonSet log agent. Đội phát hiện:

~~~text
09:00:05  Runtime sensor: unexpected process from untrusted CI job
09:00:08  Host logging: attempt to interact with container runtime socket
09:00:14  Cloud audit: node instance role invoked from unusual network path
09:01:00  Kubernetes Event: CI Pod enters CrashLoopBackOff
09:02:15  API audit: ServiceAccount token used for list Pods in same namespace
09:03:00  SRE: kubectl get node shows Ready=true
09:04:30  GitOps: current app still references registry/team/app:stable
09:05:00  Registry audit: tag stable moved to a new OCI digest
09:06:00  Storage: shared PVC currently attached to suspected node
09:07:00  Security: no independent evidence that CI signer was compromised
~~~

**Nhiệm vụ của người học:**

1. Phân biệt **observed**, **inferred** và **unknown**. Bằng chứng nào đủ để nghi Node risk nhưng chưa chứng minh host kernel compromised?
2. Khi Node Ready=true, có thể cho một Pod xử lý dữ liệu nhạy cảm mới vào đó không?
3. Cordon có ngăn Node role gọi cloud APIs hay socket process chạy không? Cần containment gì bổ sung theo quyền?
4. Nếu shared PVC đang gắn trên Node, điều gì phải được xác minh **trước** khi dùng writer mới?
5. Muốn redeploy `app:stable`, cần thêm artifact evidence nào để biết digest/signer/build được phê duyệt?
6. Trong trường hợp chưa có evidence CI signer compromise, có thể bỏ qua kiểm trust roots và attestations không?
7. Những identities nào phải được rà soát/rotate nếu có khả năng lộ?
8. Nếu cloud image/launch template nằm trong account chưa kiểm được quyền sửa, có nên scale-up node mới trong pool cũ và coi là rebuild an toàn?
9. Làm sao dùng API audit/runtime/cloud logs để đánh giá Pod khác trên cùng Node và các hoạt động xảy ra trong incident window?
10. Đề xuất điều kiện **GO/NO-GO** cho traffic cutover, SLO recovery và security trust restored.

**Đáp án định hướng:** Runtime socket/host alerts và cloud instance role use tạo nghi ngờ nghiêm trọng, nhưng cần forensics/metadata trust để xác định scope host compromise; Node Ready không chứng minh an toàn. Không cho Pod nhạy cảm lên node đáng ngờ, cần isolate network/credentials và preserve evidence. Kiểm fencing/CSI detach/DB quorum trước writer mới; không tự dùng force-delete. Tag `stable` thay đổi phải được resolve tới digest, verify release signer/provenance và nguồn build. Không có evidence signer bị chiếm không có nghĩa signer chắc chắn an toàn; vẫn cần policy verifier. Rà Node IAM, kubelet, workload tokens, CSI/registry, signing/CI và downstream sessions theo exposure. Nếu management plane trust còn unknown, node pool mới chưa đủ cơ sở GO. Cutover chỉ sau khi source, identity, node placement, data integrity, readiness, audit/monitoring và rollback gates được owner xác nhận.

### 24.4. Phiếu bàn giao ca incident mẫu

~~~text
INCIDENT: IR-TRAINING-NODE-009
STATUS: CONTAINED / RECOVERING / TRUSTED_RECOVERY / UNKNOWN
First evidence time UTC:
Incident commander / Security / SRE / Cloud / DB owner:
Affected tenants, workloads, Pods, Nodes and data:
Trust boundaries suspected affected:
Source artifacts and signer / image digests:
Old node quarantine and storage fencing evidence:
New node image / launch template / kubelet identity:
Credential/session revocation results:
Known-good workload image + GitOps deployment:
Smoke/SLO/data integrity and admission test results:
Forensic evidence location and access controls:
Open unknowns and residual risk:
Next update/owner and change approvals:
Decision: GO / NO-GO / CONDITIONAL WITH RISK ACCEPTANCE
~~~

Người bàn giao phải ghi **bằng chứng và nguồn** cho từng trường; “SRE nói node mới sạch” không đủ nếu chưa có image/launch-template/identity provenance. Không đưa JWT, private keys hay raw customer data vào phiếu.

## 25. Tài liệu tham khảo

### Kubernetes: workload, node, security và storage

- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): RollingUpdate, revisions, `rollout status` và controller replacement.
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): Pod identity, storage và thứ tự lifecycle của stateful workload.
- [Kubernetes — Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): voluntary/involuntary disruption, Eviction API và PDB.
- [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/): preflight/cordon/drain và các hạn chế cần biết.
- [kubectl drain — Command reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_drain/): `--ignore-daemonsets`, timeout, eviction và local storage flags.
- [kubectl rollout — Command reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/): theo dõi lịch sử/status/undo trên controllers.
- [Kubernetes — Nodes](https://kubernetes.io/docs/concepts/architecture/nodes/): Node objects, kubelet, Ready và Node conditions.
- [Kubernetes — Node Authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/): kubelet identity, Node authorizer và NodeRestriction.
- [Kubernetes — TLS Certificate Rotation](https://kubernetes.io/docs/tasks/tls/certificate-rotation/): kubelet certificates và lifecycle.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image names/tags/digests, pulling và imagePullPolicy.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): namespace enforce/warn/audit.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): baseline/restricted SecurityContext và host boundaries.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): identity cho workload và TokenRequest/bound token concepts.
- [Kubernetes — Secrets Good Practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): giảm exposure, RBAC và lifecycle của Secrets.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): access modes, RWOP/RWO, PVC/PV lifecycle.
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/): cơ chế snapshot theo CSI và giới hạn.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): xác định API actor/verb/objectRef/result khi audit enabled.
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): app, node/CRI, log collection/rotation.

### Trusted artifacts, node image và incident response

- [Open Container Initiative — Image Specification](https://github.com/opencontainers/image-spec): cấu trúc image manifests, multi-platform image index và digests.
- [Sigstore — Cosign verification](https://docs.sigstore.dev/cosign/verifying/verify/): ký/verify OCI artifacts và identity/trust conditions.
- [SLSA — Software Supply-chain Levels for Software Artifacts](https://slsa.dev/spec/): build provenance, trusted builder và supply-chain tampering threats.
- [OpenGitOps — Principles](https://opengitops.dev/): declarative, versioned, immutable desired state và continuous reconciliation.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): bảo mật image, registry, orchestrator, runtime và host.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): tổ chức response, preparation, recovery và improvement.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): tạo và dọn Kubernetes cluster sandbox.

**Áp dụng thực tế:** Các cloud providers có cơ chế AMI/golden-image/signing, managed node group, instance isolation, volume attachment/fencing, TPM/attestation và identity rotation khác nhau. Trước thao tác production cần đọc **tài liệu chính thức của provider, CSI driver, runtime, Kubernetes version và incident runbook của tổ chức**. Không suy rằng một ví dụ `kind` có thể thay thế quy trình forensic/managed-node replacement ở hạ tầng thật.

---

**Điểm cốt lõi:** **Thay thế workload hoặc node** trong incident không phải chỉ làm cho Pod/Node trở lại trạng thái `Running`/`Ready`. Một quy trình tin cậy phải chứng minh **nguồn image/commit/build/signing**, **deployment policy**, **node image/bootstrapping**, **IAM/Secret lifecycle**, **network và storage fencing**, **data integrity**, cùng **security/functional/operational validation**. Khi ranh giới host hoặc pipeline phát hành bị nghi chiếm, hãy **cô lập và tái tạo từ trust root độc lập đã được kiểm**, không chỉ restart/sửa tại chỗ hoặc fallback sang cấu hình yếu hơn. **GO chỉ khi các hard gates có bằng chứng; UNKNOWN không tự thành PASS**.
