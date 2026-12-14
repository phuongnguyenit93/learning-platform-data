# Chuẩn bị quyền, công cụ và quy trình điều tra

Khi Falco phát hiện shell bất thường trong container, image có chữ ký hợp lệ đột nhiên kết nối tới đích lạ, hoặc một Pod dùng ServiceAccount có quyền quá rộng, câu hỏi đầu tiên không nên là “chạy ngay lệnh nào để xóa Pod?”. Tổ chức cần **đúng người có quyền phù hợp, công cụ đáng tin, nguồn bằng chứng đủ để xác định phạm vi, và quy trình ra quyết định**. Nếu đội ứng phó chờ đến khi sự cố xảy ra mới đi xin quyền, tìm log hoặc tự tải tiện ích gỡ lỗi không rõ nguồn, bằng chứng dễ mất, hoạt động sản xuất có thể bị gián đoạn và việc điều tra có thể làm tăng rủi ro.

Bài **“Chuẩn bị quyền, công cụ và quy trình điều tra”** thuộc chương **Ứng phó sự cố** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Người học kết nối các lớp bảo mật container đã học — build, scan CVE, SBOM, image signing, registry, secrets, Pod Security, RBAC, workload identity, network và runtime monitoring — thành năng lực **forensic readiness** và **incident response (IR)** thực tế cho Docker/Kubernetes.

> **Tư duy nền tảng:** Chỉ có quyền đọc không đồng nghĩa dữ liệu đọc được phép xuất ra bất kỳ đâu; có quyền `kubectl exec` hoặc `kubectl debug` không đồng nghĩa thao tác đó an toàn với hiện trường. Quyền, mục đích, thời hạn, kênh lưu bằng chứng và người phê duyệt phải được xác định **trước sự cố**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa phạm vi IR cho image/container/Pod/node/registry/identity, phân biệt sự kiện kỹ thuật với sự cố đã xác nhận.
2. Chuẩn bị vai trò on-call, phương thức liên lạc dự phòng, ma trận trách nhiệm, mức ưu tiên và tiêu chí escalation.
3. Thiết kế **RBAC ít quyền** cho điều tra ban đầu, tách thu thập metadata, xem logs, truy cập Secret, `pods/exec`, `pods/ephemeralcontainers` và quyền cô lập.
4. Chuẩn bị công cụ Docker/Kubernetes/CRI/telemetry đúng phiên bản, có provenance và quyền sử dụng; nhận biết lệnh **chỉ đọc** và lệnh **làm thay đổi hiện trường**.
5. Lập danh mục chứng cứ, thứ tự ưu tiên theo độ dễ mất, thời gian UTC, image digest, Pod UID/container ID, node, cluster và audit correlation.
6. Bảo toàn tính toàn vẹn bằng hash/manifest, access control và **chain of custody**, hiểu giới hạn của file local, logs, timestamps và snapshots.
7. Thực hiện các lab an toàn: rà quyền Kubernetes chỉ đọc, thu thập dấu vết từ container Docker **giả lập**, và diễn tập ra quyết định qua log giả.
8. Viết checklist sẵn sàng, tiêu chí PASS/FAIL/INCONCLUSIVE, runbook containment có phê duyệt và kế hoạch khôi phục/revalidation.

## 1. Phạm vi: “sự cố container” gồm nhiều lớp

Container security incident không chỉ là một process độc hại đang chạy. Nó có thể xuất phát từ chuỗi cung ứng, identity, cấu hình runtime hoặc hạ tầng cụm.

| Đối tượng | Ví dụ tín hiệu | Bằng chứng thường cần | Người phối hợp |
| --- | --- | --- | --- |
| Source/build | Dependency lạ, pipeline build trái quy trình, secret trong artifact | Commit, build logs, builder identity, SBOM, provenance | App/CI/Supply chain |
| Image/registry | Image digest sai signer, tag bị thay, pull từ registry không được duyệt | Digest, registry audit, signatures, promotion approvals | Release/registry admin |
| Container runtime | Shell, process tree lạ, ghi file nhạy cảm, socket access | Falco/EDR events, container ID, image ID, host/node telemetry | SOC/Platform |
| Kubernetes API | `pods/exec` bất thường, RoleBinding mới, Pod privileged | Audit events, Kubernetes object metadata, actor/verb/time | Cluster admin/IAM |
| Workload identity | ServiceAccount token/cloud identity có dấu hiệu bị dùng sai | Audit, federation logs, IAM policies, token issuance metadata | IAM/Cloud security |
| Network/data | Egress bất thường, DNS đáng ngờ, traffic tới dữ liệu nhạy cảm | CNI flow/DNS/proxy logs, cloud access logs | Network/Data owner |
| Node/host | Runtime socket/host mount bị truy cập, kernel abnormality | Node/EDR logs, cloud instance records, forensic image theo quy trình | Platform/Endpoint IR |
| Chính sách vận hành | Falco sensor mất coverage, admission webhook bị tắt | Config change/audit, GitOps history, rule versions | Platform security |

**Điều tra theo định danh bất biến** khi có thể: image **digest** thay vì tag, Pod **UID** thay vì chỉ tên Pod, container **ID** thay vì tên ngắn, cluster identity thay vì chỉ context alias. Pod có thể bị controller tạo lại cùng tên logic; image tag có thể trỏ digest mới; container restart tạo ID khác.

### 1.1 Mô hình phòng vệ và điều tra

```mermaid
flowchart LR
  A["Detection: Falco/SIEM/cloud alert"] --> B["Triage: xác nhận nguồn + phạm vi"]
  B --> C["Forensic capture: metadata + audit + logs"]
  C --> D{"Nguy cơ đang tiếp diễn?"}
  D -- "Có" --> E["Containment được phê duyệt"]
  D -- "Chưa rõ" --> F["Thu thập thêm bằng chứng ít xâm lấn"]
  F --> D
  E --> G["Eradication + restore trusted artifacts"]
  G --> H["Verification + monitoring + lessons learned"]
  I["Govern/Prepare: quyền, công cụ, playbooks"] -.-> B
  I -.-> C
  I -.-> E
```

Đây là luồng thao tác tham khảo; **không** có thứ tự cứng “thu thập xong hết rồi mới cô lập”. Với credential đang bị khai thác hoặc dữ liệu đang bị chuyển ra ngoài, containment có thể cần thực hiện ngay sau khi đã bảo vệ các chứng cứ khả thi, theo người chỉ huy sự cố và mức độ ảnh hưởng. Tránh để sự cố tiếp tục chỉ vì mong đợi “ảnh forensic hoàn hảo”.

### 1.2 Kết nối với NIST SP 800-61 Rev. 3

**NIST SP 800-61 Revision 3 (ban hành tháng 4/2025)** gắn năng lực ứng phó sự cố vào **Cybersecurity Framework (CSF) 2.0**: Govern, Identify, Protect góp phần tạo sẵn sàng, còn Detect, Respond, Recover giúp xử lý khi incident phát sinh; có cải tiến liên tục và phối hợp quản trị. Khi dạy quy trình “chuẩn bị → phát hiện/phân tích → ngăn chặn/khắc phục → khôi phục → học tập”, hãy coi đó là **runbook vận hành dễ nhớ**, không giới thiệu nhầm là sơ đồ vòng đời chính thức duy nhất của Rev. 3.

Các năng lực chuẩn bị đặc biệt quan trọng trong container:

- **Nhanh mất:** Pod bị reschedule, container writable layer/log buffer biến mất, event TTL hết hạn, node autoscaler xóa VM.
- **Nhiều điểm tin cậy:** kube-apiserver, CRI, CNI, identity provider, registry, CI/GitOps và cloud logs không tự nằm trong một hệ thống.
- **Quyền rất mạnh:** root trên node, Docker socket, `kubectl debug node`, đọc Secret, thay RBAC/admission và xóa Pod đều có rủi ro độc lập.
- **Khả năng phục hồi:** image có thể rebuild từ digest đáng tin; nhưng nếu nguồn CI, signer hoặc ServiceAccount đã bị chiếm, chỉ restart Pod sẽ không giải quyết nguyên nhân.

## 2. Định nghĩa “sẵn sàng điều tra”

Một đội được coi là **IR-ready** không phải vì có danh sách `kubectl` dài. Đội phải chứng minh:

1. Có **owner và người thay thế** theo ca trực, kênh liên lạc ngoài hệ thống có thể đang hỏng.
2. Có **quyền đọc tối thiểu** đã cấp và được kiểm tra; quyền đặc biệt dùng JIT/break-glass có approval.
3. Có **toolkit được pin phiên bản và kiểm tra nguồn gốc** hoạt động với OS, Kubernetes/CRI, cloud/provider đang chạy.
4. Có **log/telemetry được lưu đủ thời gian**, đồng bộ UTC và có quyền truy xuất khi sự cố xảy ra.
5. Có nơi **lưu bằng chứng riêng tư, chống chỉnh sửa hoặc có integrity control**, phân quyền truy cập, retention và legal hold khi áp dụng.
6. Có cách **định danh, khoanh vùng và lựa chọn containment** không nhầm staging/production hoặc không xóa nhầm chứng cứ.
7. Có **bài diễn tập** định kỳ để chứng minh quyền, đường truyền, bằng chứng và phối hợp thực sự hoạt động.

| Trạng thái | Cách hiểu |
| --- | --- |
| **READY** | Đã diễn tập được bước cần thiết, bằng chứng truy xuất đúng phạm vi và tài khoản |
| **GAP** | Thiếu quyền, mất nguồn log, sai thời gian, chưa có owner hoặc không có recovery path |
| **INCONCLUSIVE** | Không kiểm tra được vì môi trường không cho phép/không có dữ liệu; không tự gán PASS |
| **NOT APPLICABLE** | Không dùng công nghệ đó; ghi rõ lý do, ví dụ cluster không dùng Docker Engine |

## 3. Phân vai, liên lạc và quyền ra quyết định

### 3.1 Bảng RACI tham khảo

| Công việc | Incident commander | SOC/IR | Platform/SRE | App owner | IAM/Cloud | Legal/Data |
| --- | --- | --- | --- | --- | --- | --- |
| Xếp severity, quyết định chiến lược và timeline | **A** | R | C | C | C | C |
| Xác nhận alert và correlation | C | **R/A** | C | C | C | I |
| Thu thập Kubernetes/CRI/node evidence | I | A | **R** | C | C | I |
| Xác nhận image digest, source/provenance | I | A | C | **R** | C | I |
| Thu hồi cloud/workload identity có nguy cơ | A | C | C | C | **R** | I |
| Cô lập Pod/namespace/node hoặc thay network policy | **A** | C | **R** | C | C | I |
| Đánh giá data breach, legal hold và thông báo | C | C | I | C | C | **R/A** |
| Khôi phục dịch vụ và xác minh controls | **A** | C | **R** | **R** | C | I |
| Chain of custody / kiểm soát bằng chứng | A | **R** | C | I | I | C |

**R** = thực thi, **A** = chịu trách nhiệm quyết định, **C** = tham vấn, **I** = được thông báo. RACI phải được điều chỉnh theo tổ chức; một người có thể giữ nhiều vai nhưng không được tự phê duyệt mọi bước có rủi ro cao.

### 3.2 Thông tin phải chuẩn bị trong danh bạ IR

- On-call primary/backup, incident commander, security approver và người quản trị cluster/cloud.
- Kênh chat/war room được quản lý, số liên hệ ngoài hệ thống chính, quy trình làm việc khi SSO hoặc mạng nội bộ không khả dụng.
- Khóa/nhóm quyền dành cho emergency access, người có thể cấp JIT access, cách vô hiệu hóa token sau incident.
- Thư mục/nhóm phụ trách cluster, namespace, ServiceAccount, registry, cloud account và data owner.
- Kênh chứa **bằng chứng nhạy cảm** riêng với kênh trao đổi trạng thái; không chia sẻ token/log thô trong chat rộng.
- Tiêu chí liên hệ legal/privacy/compliance khi có thể liên quan dữ liệu người dùng hoặc nghĩa vụ báo cáo.

### 3.3 Mẫu kickoff incident ngắn

```text
INCIDENT_ID: IR-YYYY-NNN (giả)
SEVERITY: SEV-? (chưa xác minh)
DETECTED_AT_UTC: 2026-12-14T08:00:00Z (ví dụ)
CLUSTER/ACCOUNT: ghi ID đã xác minh, không chỉ alias
INITIAL_SCOPE: namespace, Pod UID, node, image digest, indicator
CURRENT_IMPACT: confirmed / suspected / unknown, user impact
INCIDENT_COMMANDER: role/contact chính thức
EVIDENCE_CUSTODIAN: role/contact
APPROVED_ACTIONS: read-only triage; containment chỉ khi có approval
NEXT_CHECKPOINT: mốc cập nhật dựa trên severity
```

Không dùng incident ID giả làm ticket có hiệu lực và không gắn dữ liệu credential vào trường mô tả. Thời gian phải có timezone UTC, không dùng “lúc sáng nay” trong bằng chứng.

## 4. Ma trận quyền: chuẩn bị trước nhưng không mở rộng quá mức

### 4.1 Tách điều tra chỉ đọc khỏi thao tác làm thay đổi hệ thống

| Quyền/thao tác | Tính chất | Chính sách IR gợi ý |
| --- | --- | --- |
| `get/list pods`, `get events` trong namespace được giao | Đọc metadata, có thể vẫn chứa dữ liệu nhạy cảm nếu spec cấu hình sai | Cấp thường trực cho nhóm điều tra theo namespace/nhóm cụm |
| `get/list deployments,replicasets` | Đọc controller metadata và template | Cấp nếu điều tra cần trace owner, giới hạn scope |
| `get pods/log` | Đọc logs ứng dụng; có thể có token/PII | Cấp theo need-to-know, JIT hoặc tách role |
| `get secrets` / `list secrets` | `get` có thể đọc giá trị Secret (base64, không mã hóa nội dung) | **Không** cấp mặc định; quy trình riêng, quyền cực hẹp |
| `create pods/exec` | Chạy process bên trong container | Thao tác chủ động, thay đổi process state; JIT + audit |
| `update/patch pods/ephemeralcontainers` | Thêm debug container vào Pod đang chạy | JIT + admission/PSA review; có thể không thể gỡ debug container sau khi thêm |
| `create pods` có hostPath/privileged | Có thể chạm node/host/runtime | Không thuộc quyền IR read-only; đường escalation riêng |
| `delete pods`, `patch deployments/scale` | Thay availability và có thể làm mất bằng chứng | Containment/recovery approval, không cấp cho observer |
| `update rolebindings/clusterroles`, `impersonate` | Có thể mở rộng quyền API | Không có trong role điều tra mặc định |
| `update validatingwebhookconfigurations` / PSA policy | Thay cơ chế bảo mật cluster | Chỉ platform/security admin qua change/incident process |
| Docker daemon/socket access | Quản trị container/volumes/mounts theo quyền Engine | Quyền mạnh, cấp đúng host/context và hạn chế người dùng |
| Root/SSH vào node | Có thể đọc nhiều dữ liệu workloads và sửa kernel/logs | Break-glass, forensic access có ghi nhật ký |
| Cloud IAM/KMS/registry admin | Thu hồi credential, truy cập log/policy rất rộng | Tách vai trò và yêu cầu approval |

`kubectl debug` không phải lệnh “chỉ xem”. Theo Kubernetes, thêm ephemeral container cần quyền với **`pods/ephemeralcontainers`** và có thể thay cấu trúc Pod; debug node có thể tạo Pod với host namespaces/mount và mang rủi ro host. Không chạy các lệnh này trong lab read-only.

### 4.2 Ví dụ Role chỉ đọc trong một namespace — mẫu để security review

Ví dụ này dành cho **platform admin** áp dụng sau khi đánh giá. **Không chạy `kubectl apply` trong lab chỉ đọc.** Namespace `payments-staging`, nhóm `ir-observers` là tên giả; OIDC group cần được identity provider cấu hình thật.

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: ir-metadata-reader
  namespace: payments-staging
rules:
  - apiGroups: [""]
    resources: ["pods", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets", "daemonsets", "statefulsets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["events.k8s.io"]
    resources: ["events"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: ir-metadata-reader-binding
  namespace: payments-staging
subjects:
  - kind: Group
    name: ir-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: ir-metadata-reader
  apiGroup: rbac.authorization.k8s.io
```

**Giới hạn cố ý:** Role **không** cho phép `get secrets`, `pods/log`, `pods/exec`, `pods/ephemeralcontainers`, thay Pod, sửa RBAC hay can thiệp node. `get pods` vẫn có thể trả inline environment values nếu ứng dụng cấu hình sai; do đó người đọc phải được đào tạo bảo vệ bằng chứng và chỉ xuất **các trường metadata cần thiết**.

Muốn xem logs, cân nhắc cấp role riêng với `resources: ["pods/log"]` và verb `get`, theo ticket/TTL. Không tự thêm `secrets` chỉ vì cần điều tra ServiceAccount: ưu tiên audit **metadata/quyền/token issuance** và liên hệ IAM owner.

### 4.3 JIT, break-glass và bảo vệ quyền nâng cao

- **JIT access:** cấp thời hạn ngắn, scope cluster/namespace/resource cụ thể, liên kết ticket và người yêu cầu.
- **Break-glass:** dùng khi kênh thông thường không khả dụng; credential/identity khẩn cấp phải được bảo quản, giám sát, MFA nếu có thể, ghi lại người kích hoạt và thu hồi/hậu kiểm.
- **Separation of duties:** người chạy lệnh containment không nên tự cấp cho mình `cluster-admin` và tự duyệt thay policy.
- **Audit:** ghi grant/revoke RoleBinding, cloud IAM changes, impersonation nếu được dùng và mọi `exec/debug` với actor/time.
- **Periodic review:** rà quyền IR sau nhân sự thay đổi, cluster mới, phiên bản API/Pod Security hoặc thay đổi cách log retention.

**Cần chuẩn bị quyền cấp cứu trước, không phải cấp rộng trước.** Một nhóm IR có thể có role read-only luôn hiệu lực; thao tác nguy hiểm chỉ được mở khi có tình huống/approval cụ thể.

## 5. Công cụ: có sẵn, xác minh nguồn và dùng đúng lớp

### 5.1 Bộ công cụ tối thiểu

| Lớp | Công cụ/nguồn | Chuẩn bị trước |
| --- | --- | --- |
| Kubernetes API | `kubectl`, API discovery, `kubectl auth can-i` | Context đúng, CA/OIDC auth, phiên bản client tương thích |
| Kubernetes workload | Pod metadata, events, `kubectl logs` được cấp quyền | Namespace owner, log retention, biết `--previous` có hạn chế |
| Kubernetes audit | API audit backend, cloud control-plane logs | Có log policy cho `pods/exec`, RBAC changes, secrets read metadata; retention |
| Docker Engine | `docker context`, `docker ps`, `docker inspect --format`, `docker events` | Phân biệt Engine local/remote, tránh dump Env/secrets |
| Node/CRI | `crictl`, journald, runtime/OS logs, EDR | Chỉ platform/node forensic team, tool đã chuẩn hóa |
| Network | CNI flows, DNS/proxy/firewall logs, cloud VPC flow | Đồng bộ clock, lưu destination, scope và retention |
| Runtime alerts | Falco/eBPF/EDR/SIEM | Node coverage, sensor health, field provenance, alert ID |
| Supply chain | Registry audit, image signatures, SBOM, SLSA/provenance | Trust roots, digest, signer, pipeline build ID |
| Identity | Cloud IAM, OIDC, service account federation, Vault/KMS logs | Owner để revoke token/role, không copy secret values |
| Evidence integrity | SHA-256, controlled artifact repository, timestamped manifest | Bảo vệ dữ liệu, quyền uploader, chain of custody |

**Không** tải tùy tiện `kubectl`, `crictl`, eBPF binary hoặc “forensic tool” từ nguồn lạ trong lúc incident. Toolkit cần pin version/digest, kiểm chữ ký/checksum khi có, sử dụng repository nội bộ và chạy trước trong staging. Đừng cài thêm debug agent đặc quyền để “xem cho nhanh” khi chưa có approval.

### 5.2 Kiểm tra context là chốt an toàn bắt buộc

```bash
# Chỉ đọc; chạy trên máy điều tra được cấp quyền.
kubectl config current-context
kubectl version --client

docker context show
docker context ls
docker version --format 'Client={{.Client.Version}} Server={{.Server.Version}}'
```

**Chú ý:** Chỉ chạy nhóm lệnh Docker nếu host có Docker Engine được cấp quyền; một máy dùng containerd/CRI-O có thể không có daemon Docker. Docker context và Kubernetes context **độc lập**; `kubectl` đúng cluster không chứng minh `docker` đúng Engine. `docker version` có thể lỗi nếu daemon chưa chạy hoặc quyền thiếu: ghi `INCONCLUSIVE`, không tự đổi context sang production.

### 5.3 Công cụ thu thập không nên làm thay đổi hiện trường

Ưu tiên **API/telemetry sẵn có** thay vì SSH vào node hoặc `kubectl exec` vào container nghi vấn. Khi thật sự cần chụp process/memory/disk:

1. Incident commander phê duyệt mục đích và mức xâm lấn.
2. Chọn công cụ đáng tin với hash/version và đường forensic access được thiết kế trước.
3. Ghi thời điểm, actor, target, lệnh dự kiến và tác động tới process/container/node.
4. Chọn thứ tự thu thập theo tính dễ mất và nguy cơ sự cố đang tiếp diễn.
5. Phân tách bằng chứng thô với bản phân tích/đã che dữ liệu.

Không coi `docker exec`, `kubectl debug`, `nsenter`, `chroot` hay script đọc `/proc` là “read-only” chỉ vì câu lệnh bên trong trông như `ls`; bản thân việc khởi chạy process đã thay đổi trạng thái runtime và có thể ảnh hưởng telemetry.

## 6. Bản đồ bằng chứng: cần gì, nằm đâu và mất lúc nào?

### 6.1 Chia bằng chứng theo mức độ dễ mất

| Nguồn chứng cứ | Giá trị điều tra | Vì sao dễ mất/khó phục hồi | Chuẩn bị trước |
| --- | --- | --- | --- |
| Process/socket/state trong container đang chạy | Điều gì đang chạy và đang kết nối tới đâu | Container restart/exit; dữ liệu trong RAM biến mất | Runtime sensor/EDR, node evidence service được phê duyệt |
| Container writable layer & tmpfs | File mới/sửa, artifact tạm, dấu vết process | Container bị xóa/reschedule; tmpfs mất khi Pod kết thúc | Snapshot hoặc acquisition workflow được kiểm duyệt |
| Pod/container IDs và runtime status | Liên kết process, controller, image và node | Pod UID/container ID thay đổi qua recreate | Inventory tự động, control-plane event stream |
| Kubernetes Events | Scheduling, restart, admission/eviction hints | Event TTL/aggregation; không phải audit log đầy đủ | Event export có retention phù hợp |
| Container stdout/stderr | Ứng dụng và errors tại thời điểm sự cố | Log rotation, logging driver, buffer/collector outage | Centralized logs với privacy controls |
| Falco/EDR alert | Runtime behavior, process, node/container context | Sensor không phủ hết nodes; event drop; retention | Health/coverage metrics, SIEM correlation |
| Kubernetes API audit | Actor/API verb/subresource/response | Phụ thuộc audit policy và provider | Audit policy cho hành vi nhạy cảm, lưu trong hệ thống riêng |
| Network/DNS/cloud flow logs | Egress/lateral movement/remote endpoints | Log không bật hoặc độ trễ lớn | CNI/VPC/proxy/DNS audit và clock sync |
| IAM/KMS/registry audit | Dùng credential, ký/pull/push image, phát hành token | Các nguồn có retention/permissions riêng | IAM/registry owner và export workflow |
| CI/CD/SBOM/provenance | Supply-chain nguồn gốc, build ID, digest | Artifact bị prune/registry retention hết hạn | Artifact immutability, signing, bảo quản attestation |

**Ưu tiên thời gian:** nguồn volatile nên được xem xét sớm, nhưng không vì thế tự ý làm dump RAM hoặc thêm privileged container. Những thao tác ấy có thể chứa dữ liệu người dùng/Secret và ảnh hưởng node; cần owner, approval, công cụ và nơi lưu phù hợp.

### 6.2 Kubernetes metadata không thay Kubernetes audit

- `kubectl get pod` cho trạng thái **tại thời điểm đọc**, không trả lịch sử ai đã tạo/sửa Pod.
- `kubectl get events` là tập sự kiện vận hành với TTL, có thể thiếu actor/API request.
- `kubectl logs` là ứng dụng stdout/stderr nếu logging pipeline còn dữ liệu, **không phải** log đầy đủ mọi syscall.
- **API audit** ghi các request API phù hợp cấu hình audit policy, có thể chứa user/verb/URI/response; cần kế hoạch bảo vệ trường nhạy cảm và retention.
- `Falco` có thể thấy process event nhưng thường **không** suy ra được user gọi Kubernetes API; nối với `pods/exec` audit qua Pod UID/time.
- `registry tag` không bất biến; cần image digest và trạng thái chữ ký/provenance.

**Ví dụ:** Pod bị controller tạo mới vì ReplicaSet rollout. Sự khác biệt Pod UID, container ID và imageID giữa hai lần quan sát có thể là hành vi bình thường; muốn kết luận compromise phải đối chiếu Deployment revision, GitOps approvals, events, audit và runtime alerts.

### 6.3 Trình tự ưu tiên khi response window ngắn

1. **Tạo incident record** với thời điểm phát hiện UTC, alert ID, nguồn phát hiện, cluster/account và responder.
2. **Xác thực target:** context → namespace → Pod UID → node → container ID → image digest; không dựa vào Pod name duy nhất.
3. **Bảo vệ logs tập trung/telemetry** khỏi rotation và mất retention; thực hiện truy vấn giới hạn phạm vi.
4. **Thu các thông tin ít xâm lấn nhất**: metadata, conditions, events, owner revisions, audit pointers.
5. **Đánh giá nhu cầu containment khẩn cấp** khi nguy cơ hiện hữu vượt lợi ích thu thập thêm.
6. **Chụp trạng thái sâu hơn** (node/memory/writable layer/network) qua forensic toolchain có approval.
7. **Đối soát hash/chain of custody** và lưu bản gốc trong kho dành cho bằng chứng.

## 7. Bảo toàn tính toàn vẹn, quyền riêng tư và chain of custody

### 7.1 Hash là bằng chứng toàn vẹn, không phải bằng chứng đúng nguồn

SHA-256 có thể kiểm tra một tệp evidence **có thay đổi byte sau thời điểm hash** hay không. Nhưng hash tự nó **không** chứng minh người thu thập là ai, thời điểm thu thật, nơi dữ liệu đến từ, hoặc liệu dữ liệu trước khi ghi có bị thay đổi. Vì vậy cần:

- Tệp gốc ở kho kiểm soát access, retention/immutability phù hợp.
- Manifest chứa logical source, cluster/account, Pod UID/container ID, người thu, UTC timestamp, tool version, file size và SHA-256.
- Bản phân tích/đã redacted **khác** bản thô; mỗi bản có hash/label riêng và liên kết tới evidence gốc.
- Chuỗi bàn giao (ai nhận, khi nào, vì sao, cho ai, hoạt động gì), audit logs của evidence storage.
- Quy trình che data và cấp quyền người xem; không gửi kubeconfig, token, env dump, process argv chứa secret vào chat rộng.
- Legal hold/lưu trữ theo chính sách và luật hiện hành khi liên quan dữ liệu nhạy cảm.

### 7.2 Ví dụ manifest bằng chứng — dữ liệu giả, không phải record có hiệu lực

```yaml
incidentId: IR-DEMO-001
classification: TRAINING_SYNTHETIC
collectedAtUtc: "2026-12-14T09:00:00Z"
collector: "training-ir-observer"
source:
  platform: kubernetes
  cluster: demo-staging
  namespace: ir-demo
  podUid: "example-pod-uid-not-real"
  containerId: "example-container-id-not-real"
  imageDigest: "sha256:<verified-image-digest>"
  tool: "kubectl"
  toolVersion: "record-exact-version-here"
artifacts:
  - filename: pod-metadata-sanitized.txt
    sha256: "<sha256-of-exact-file-bytes>"
    bytes: 1024
    redaction: "names, token references and literal env values reviewed"
    originalEvidenceId: "EVIDENCE-ORIGINAL-ID"
custody:
  - actor: "training-ir-observer"
    action: "collected"
    atUtc: "2026-12-14T09:00:00Z"
storage: "approved-evidence-vault"
accessScope: "incident responders only"
```

Giá trị trên là **mẫu minh họa**; không apply YAML này lên cluster. Trong môi trường thực, quản lý `collector` bằng identity định danh được, hash/bytes chính xác, UTC time không bị người dùng tùy ý giả, và reference tới kho bằng chứng được quản trị.

### 7.3 Tránh gây thay đổi bằng chứng ngoài ý muốn

| Thao tác | Có thể làm gì? | Quy tắc |
| --- | --- | --- |
| `kubectl get` metadata | Đọc trạng thái hiện tại, tạo request audit; có thể lộ inline env trong spec | Chỉ lấy trường cần thiết, không dump toàn bộ |
| `kubectl logs` | Đọc logs, có thể thấy token/PII | Need-to-know, lọc/redact, lưu bằng chứng thô an toàn |
| `kubectl exec` | Tạo process mới, có thể thay state/timeline | JIT, ghi thao tác, không dùng trước khi triage |
| `kubectl debug` ephemeral | Thêm container vào Pod, thay thông tin Pod; không thể gỡ ephemeral container khỏi Pod đã thêm | Approval/PSA, log, image được duyệt |
| `kubectl debug node` | Tạo Pod với host namespaces và mount node theo profile | Forensic escalation đặc quyền; không dùng trong lab |
| `kubectl delete pod` / `docker rm` | Có thể xóa chứng cứ volatile/layer/metadata | Chỉ containment có approval và sau đánh giá forensic |
| Restart/rollout | Thay Pod/container IDs, che mất runtime state | Chỉ sau đánh giá tác động/bảo toàn chứng cứ |
| Snapshot disk/memory | Có thể chứa lượng lớn dữ liệu nhạy cảm và tác động hệ thống | Tool/permission/pháp lý và kho lưu chuyên biệt |

**Đánh đổi IR:** Nếu nguy cơ rò rỉ đang tiếp diễn, việc revoke token hoặc cô lập network có thể được ưu tiên hơn snapshot hoàn hảo. Incident commander ghi nhận quyết định/tác động và lý do, thay vì trì hoãn containment vô thời hạn.

## 8. Quy trình điều tra từ alert tới quyết định

### 8.1 Phân loại trạng thái bằng chứng

| Kết luận tạm | Khi dùng | Bước tiếp |
| --- | --- | --- |
| `UNTRIAGED` | Alert mới, chưa xác minh source/target | Kiểm tra tính xác thực, event time, owner |
| `SUSPICIOUS` | Hành vi ngoài baseline nhưng chưa có chứng cứ xâm nhập | Khoanh vùng, thu logs/audit, liên hệ app owner |
| `BENIGN_AUTHORIZED` | Khớp ticket/on-call, hành vi được duyệt và không có tác động khác | Đóng theo quy trình, tune alert khi cần |
| `CONFIRMED_INCIDENT` | Chứng cứ đủ theo tiêu chí tổ chức (ví dụ credential use trái phép) | Containment/IR escalation |
| `INCONCLUSIVE` | Thiếu log/quyền/metadata, không đủ attribution | Ghi khoảng trống và owner cần hỗ trợ |
| `FALSE_SIGNAL` | Tool/rule lỗi, dữ liệu trùng hoặc sự kiện không có thật | Sửa detector, lưu regression test |

Một `Falco: shell in container` là **tín hiệu hành vi**, không tự chứng minh lỗ hổng bị khai thác. Ngược lại, không có Falco alert cũng không chứng minh bình thường nếu node không có sensor hoặc event bị drop.

### 8.2 Năm câu hỏi trước khi hành động

1. **What?** Điều gì được quan sát chính xác, nguồn nào, event ID, priority và raw/sanitized link?
2. **Where?** Cluster/account, namespace, Pod UID, container ID, node, image digest?
3. **When?** UTC event time, ingestion time, thời gian thay đổi quyền/deploy và sai lệch clock?
4. **Who/why?** Kubernetes API caller, service account/cloud identity, approved ticket, process UID — những thứ này **khác nhau**.
5. **What next?** Nguy cơ tiếp diễn, dữ liệu có khả năng bị truy cập, containment có thể làm mất chứng cứ hoặc gián đoạn dịch vụ không?

### 8.3 Sơ đồ quyết định

```mermaid
flowchart TD
    A["Alert nhận từ nguồn tin cậy?"] --> B{"Có đủ event source, ID, time?"}
    B -- "Không" --> C["INCONCLUSIVE: phục hồi telemetry"]
    B -- "Có" --> D["Định danh Pod UID, container ID, node, image digest"]
    D --> E{"Có dấu hiệu nguy cơ đang tiếp diễn?"}
    E -- "Có" --> F["Incident commander duyệt containment + ghi risk tradeoff"]
    E -- "Chưa rõ" --> G["Thu metadata + events + audit ít xâm lấn"]
    G --> H{"Khớp thay đổi/hành vi được duyệt?"}
    H -- "Có" --> I["BENIGN_AUTHORIZED + evidence"]
    H -- "Không" --> J["SUSPICIOUS: mở rộng điều tra"]
    F --> K["Bảo toàn chứng cứ khả thi + identity revoke"]
    J --> K
    K --> L["Remediate, restore, verify, review"]
```

### 8.4 Cần ghi gì ở mỗi điểm quyết định?

| Điểm quyết định | Mẫu record |
| --- | --- |
| Chấp nhận alert | `alertId`, tool/rule version, source, confidence, raw location |
| Xác định scope | Cluster ID, namespace, Pod UID, container ID, node, image digest |
| Xác nhận tác động | Asset/data class, traffic, IAM usage, user impact, unknowns |
| Duyệt containment | Người đề xuất, người phê duyệt, UTC time, action, rollback, impact |
| Thu thập | Tool/hash/version, người thu, thời gian, storage, custody |
| Đóng/sau khôi phục | Root cause, remediation evidence, rotated keys, regression tests, lessons |

## 9. Quyền Kubernetes phải được kiểm tra bằng identity hiện tại

`kubectl auth can-i` giúp kiểm tra **authorization tại thời điểm gọi**; một câu trả lời `yes` không bảo đảm network/logging backend sẵn sàng hoặc dữ liệu được phép xuất công khai. `no` không phải lỗi sensor, và `Forbidden`/API unavailable là **inconclusive**, không phải `no` có căn cứ.

### 9.1 Các truy vấn RBAC cơ bản — chỉ đọc

```bash
kubectl config current-context
NS="ir-lab" # Thay bằng namespace tồn tại, được cấp phép đọc.

kubectl auth can-i get pods -n "$NS"
kubectl auth can-i list pods -n "$NS"
kubectl auth can-i list events -n "$NS"
kubectl auth can-i get pods --subresource=log -n "$NS"
kubectl auth can-i create pods --subresource=exec -n "$NS"
kubectl auth can-i patch pods --subresource=ephemeralcontainers -n "$NS"
kubectl auth can-i get secrets -n "$NS"
kubectl auth can-i delete pods -n "$NS"
```

**Mục tiêu role quan sát thông thường:** `get/list pods/events=yes`; `pods/exec`, `pods/ephemeralcontainers`, `secrets`, `delete pods=no`. `pods/log` có thể `no` với role thường trực và `yes` qua JIT được phê duyệt. Nếu tất cả là `yes` vì identity hiện tại là cluster admin, **đừng công bố role đã least privilege**; đây là phát hiện cần review và tách tài khoản.

Không dùng `--as=...` để giả danh người/ServiceAccount khác trừ khi được tổ chức cho phép kiểm thử impersonation; quyền `impersonate` là một bề mặt bảo mật riêng.

### 9.2 Những điểm cần kiểm toán với Pod/ServiceAccount

- Pod spec có `serviceAccountName` và `automountServiceAccountToken` như dự kiến không?
- Có role binding nào cho phép `pods/exec`, `pods/attach`, `pods/ephemeralcontainers` hoặc `create pods` không?
- Có ServiceAccount token volume projection? **Không đọc token**, chỉ xác minh metadata và thiết kế identity.
- Pod có `hostPID/hostNetwork`, `hostPath`, `privileged` hoặc runtime socket mounts không?
- Có workload identity cloud federation với trust policy quá rộng hoặc group claims bất thường không?
- Có `kubectl` context/namespace nhầm và caller identity không đúng on-call role không?

Các phép kiểm toán **cần được phê duyệt** và tránh dump các trường `env.value` có thể chứa literal secret trong manifest sai chuẩn.

## 10. Thu thập Kubernetes ban đầu: ít xâm lấn và có giới hạn

### 10.1 Định danh chính xác đối tượng

```bash
set -euo pipefail
kubectl config current-context

# Chọn namespace và Pod đã tồn tại, thuộc phạm vi được cấp.
NS="ir-lab"
POD="ir-synthetic-app"

kubectl get pod "$POD" -n "$NS" \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase,SA:.spec.serviceAccountName'

kubectl get pod "$POD" -n "$NS" \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.imageID}{"\n"}{end}'
```

**Lưu ý:** các tên `ir-lab`/`ir-synthetic-app` là **ví dụ**, không phải namespace/Pod đang tồn tại. Dùng tên do lab owner cung cấp. Nếu API trả `NotFound`, `Forbidden` hoặc context sai, **dừng** và ghi `INCONCLUSIVE`; không đổi sang production hoặc tạo Pod không được giao.

### 10.2 Sự kiện và lịch sử vận hành có giới hạn

```bash
# Đọc events liên quan tới Pod tại namespace được cấp.
kubectl get events -n "$NS" \
  --field-selector "involvedObject.name=$POD"

# Chỉ đọc controller metadata nếu vai trò được cấp quyền.
kubectl get deployments,replicasets -n "$NS" \
  -o custom-columns='KIND:.kind,NAME:.metadata.name,UID:.metadata.uid,CREATED:.metadata.creationTimestamp'
```

`events` có thể có TTL ngắn và bị aggregate, không thay API audit; cách liên kết event theo object name có thể thiếu sự kiện cũ/đối tượng thay UID. Không có event **không có nghĩa không có tác động**.

### 10.3 Logs là chứng cứ nhạy cảm, không thuộc role metadata

Chỉ khi được cấp quyền và có approval lưu/log handling:

```bash
# Câu lệnh chỉ để minh họa; KHÔNG chạy trên Pod chứa dữ liệu thật
# nếu chưa có quyền, ticket và quy trình redaction.
kubectl logs -n "$NS" "$POD" \
  -c app --since=10m --tail=50 --timestamps

# Trường hợp container vừa restart, logs trước có thể còn hoặc đã mất:
kubectl logs -n "$NS" "$POD" \
  -c app --previous --tail=50 --timestamps
```

**Không** mặc định rằng tên container là `app`. Kiểm tra tên container được cấp phép, log destination và retention trước. `--previous` chỉ có thể lấy log lần chạy trước đó nếu runtime/kubelet còn giữ; nó không phải cơ chế truy xuất mọi container incarnation. Không lưu raw logs trong thư mục public hoặc paste vào chat: logs có thể chứa session IDs, token, PII, SQL params hoặc thông tin nội bộ.

### 10.4 Khi API không đủ, ai được leo thang?

- `kubectl debug pod` thêm ephemeral container vào Pod theo cơ chế riêng; **làm thay đổi Pod**, cần `pods/ephemeralcontainers` + admission/PSA và ghi nhật ký.
- `kubectl debug node` tạo debugging Pod trên node với đặc quyền và host filesystem view theo cấu hình; cần runbook node-level, không chạy trong lab.
- `kubectl exec` tạo process mới, có thể thay đổi chứng cứ/telemetry; approval và session recording nếu có.
- `crictl inspect`, `ctr`, `nsenter` và host log tools cần quyền node/CRI và có thể trả dữ liệu nhạy cảm.

Nếu thiếu quyền cao, **không tự xin cluster-admin**; chuyển yêu cầu tới platform IR owner với mục tiêu, thời hạn, target node/Pod và mức độ tác động.

## 11. Docker Engine: metadata, logs và sự kiện phải được phân loại

Docker Engine ở máy lab hoặc host riêng không giống cluster dùng containerd/CRI-O. Nếu một workload Kubernetes chạy trên containerd, `docker ps` trên node đó có thể không thấy Pod và không được dùng để khẳng định Pod không tồn tại.

### 11.1 Lệnh xem trước trên Engine đã xác minh

```bash
docker context show
docker context ls

# Chỉ chọn những cột có giá trị điều tra ban đầu.
docker ps -a \
  --format 'ID={{.ID}} IMAGE={{.Image}} STATUS={{.Status}} NAME={{.Names}}'

# Các lệnh bên dưới phải dùng ID của container được cấp quyền điều tra.
docker container inspect --format \
  'ID={{.Id}} IMAGE_ID={{.Image}} CREATED={{.Created}} STARTED={{.State.StartedAt}} PRIVILEGED={{.HostConfig.Privileged}} NETWORK_MODE={{.HostConfig.NetworkMode}}' \
  IR_AUTHORIZED_CONTAINER_ID
```

Đây là các lệnh **đọc metadata**, nhưng Engine access vẫn là quyền mạnh. Không dump nguyên `docker inspect` ra chat hoặc ticket công khai: cấu trúc JSON có thể chứa environment values, mounts, labels/paths và thông tin nhạy cảm. `docker ps --no-trunc` cũng có thể hiển thị command line nhạy cảm.

### 11.2 Docker events/logs không phải kho forensic bất biến

```bash
# Chỉ minh họa; thay container ID và cửa sổ UTC đã được phê duyệt.
docker events \
  --since '2026-12-14T08:00:00Z' \
  --until '2026-12-14T08:05:00Z' \
  --filter 'type=container'

docker logs --timestamps --tail 50 \
  IR_AUTHORIZED_CONTAINER_ID
```

`docker events` có thể cung cấp các event Engine giữ được trong cửa sổ có hạn, **không** phải toàn bộ lịch sử bền vững; `docker logs` phụ thuộc logging driver, rotation và có thể không có dữ liệu khi đã xóa container. Khi cần lưu lâu dài, dùng central logging/Engine event collection từ trước. Tuyệt đối không thử tạo hoạt động đáng ngờ trên container thật để “xem có event không”.

### 11.3 Những thao tác Docker cần duyệt riêng

| Thao tác | Rủi ro |
| --- | --- |
| `docker exec` | Tạo process trong container, thay state và telemetry |
| `docker stop/kill` | Ngừng workload, mất RAM/process state; có thể cần containment |
| `docker rm` / `docker system prune` | Xóa metadata, writable layer hoặc volumes; gây mất chứng cứ |
| `docker cp` từ container bị nghi | Sao chép payload/Secret, rủi ro file độc hại, bảo vệ nơi lưu |
| `docker commit` | Tạo image từ trạng thái container nhưng **không** phải memory snapshot; có thể không chứa dữ liệu mounts và có rủi ro secret |
| Mount Docker socket trong debug container | Cho phép điều khiển Engine theo quyền daemon |
| Đổi Docker context | Có thể thao tác nhầm remote/production Engine |

Không dùng `docker commit` như biện pháp thay thế snapshot forensic có kiểm chứng. Nó không chứng minh toàn vẹn của bộ nhớ, volumes, host mounts, logs hoặc mọi trạng thái runtime.

## 12. Chuẩn hóa chất lượng bằng chứng trước khi diễn tập

### 12.1 Từ tín hiệu tới kết luận có thể kiểm chứng

| Bước | Câu hỏi | Ví dụ đáp án có căn cứ |
| --- | --- | --- |
| Alert intake | Log/alert có xác thực nguồn và timestamp không? | Falco event ID được SIEM nhận, có link record gốc |
| Identity | Có đúng Pod/container/node không? | Pod UID + container ID + node name khớp thời gian |
| Scope | Có ảnh hưởng cluster/namespace khác không? | Query audit/flow logs theo identity, chưa thấy lây lan; **chưa kết luận âm tính toàn bộ** |
| Threat hypothesis | Hành vi này khác baseline ở đâu? | Shell ngoài debug window, không có approved ticket |
| Evidence | Có bằng chứng độc lập không? | K8s audit `pods/exec` + runtime process event |
| Response | Action gì được phê duyệt? | Revoke token sau khi xác minh actor/impact, có rollback |
| Revalidation | Vi phạm đã dừng và control hoạt động chưa? | Không còn IAM usage trái phép, image digest trusted, alerts theo dõi |

**Không có bằng chứng** không phải bằng chứng rằng hệ thống an toàn. Nếu nguồn logs không được bật hoặc retention hết, ghi `NOT AVAILABLE / INCONCLUSIVE` và mở gap remediation.

### 12.2 Quy ước timestamp và timezone

- Dùng **UTC ISO 8601** khi ghi incident timeline, ví dụ `2026-12-14T09:30:00Z`.
- Phân biệt `event_time`, `collector_time`, `ingestion_time` và thời gian người điều tra thu file.
- Ghi clock offset/NTP health khi so sự kiện từ node, API server, cloud và Docker host.
- Không so bằng tên Pod đơn thuần vì recreate/rollout; map thêm Pod UID/container ID/image digest.
- Sắp theo cả nguồn và độ tin cậy; một alert có thể đến trễ dù event xảy ra trước.

### 12.3 Provenance của công cụ điều tra

Một forensic script không có xuất xứ cũng có thể trở thành điểm xâm nhập hoặc làm hỏng dữ liệu:

1. Quy định danh sách công cụ, publisher, repository và version tương thích.
2. Lưu binary/container image bằng checksum/signature khi khả dụng.
3. Kiểm thử syntax và output trên fixture **giả** thay vì trên production lúc đầu.
4. Ghi phiên bản `kubectl`/Docker/CRI/tool và timezone; không truyền kubeconfig hay credentials vào công cụ bên thứ ba chưa review.
5. Không dựa vào `curl | sh` để cài probe trên node/Pod nghi vấn.
6. Với node-level tool, có kênh forensic access được phê duyệt và log session.

## 13. Lab A — Kiểm kê quyền IR Kubernetes trong namespace được cấp

**Mục tiêu:** chứng minh responder có khả năng đọc metadata cần thiết nhưng **không có quyền thao tác thay đổi Pod/Secret** trong vai trò quan sát. Lab **không tạo/sửa Pod, RoleBinding, namespace, Secret hoặc DaemonSet**; chỉ truy vấn API bằng identity đã được cấp.

### 13.1 Điều kiện và guardrail

- Có kubeconfig hợp lệ trong môi trường đã được tổ chức duyệt; không copy nội dung kubeconfig vào report.
- Được owner giao một **namespace đang tồn tại** trong cluster lab/staging; ví dụ dùng tên giả `ir-prep-lab`.
- Có ít nhất một Pod lab/ứng dụng không nhạy cảm nếu muốn kiểm chứng định danh; **không** tìm Pod bất kỳ trên production.
- Sử dụng Bash trên Linux/macOS/WSL; trên PowerShell chuyển cú pháp biến môi trường tương ứng.
- Không dùng `--as` impersonation, không yêu cầu `cluster-admin`, không test tạo/delete tài nguyên thật.

### 13.2 Xác minh identity/context trước

```bash
set -euo pipefail
kubectl config current-context
kubectl version --client

# Chỉ định namespace THỰC SỰ được platform giao, không tự phán đoán.
NS="ir-prep-lab"

# Không đòi quyền get namespaces (resource cluster-scoped) trong Role
# chỉ đọc của namespace. Xác minh tên và chủ sở hữu qua ticket/platform.
kubectl auth can-i get pods -n "$NS"
```

**STOP** nếu context không đúng cluster được giao, không xác minh được quyền/owner của namespace qua ticket hoặc `can-i` báo lỗi. Truy vấn `kubectl get namespace` là **tùy chọn** cho người có quyền cluster-scoped; không thêm quyền này chỉ để làm lab. Không chạy lệnh trên namespace khác để “né” lỗi.

### 13.3 Positive/negative tests cho RBAC

```bash
# Positive goal: metadata read (kết quả mong đợi yes).
kubectl auth can-i get pods -n "$NS"
kubectl auth can-i list pods -n "$NS"
kubectl auth can-i list events -n "$NS"

# Negative goal: observer KHÔNG có các quyền sau.
kubectl auth can-i get secrets -n "$NS"
kubectl auth can-i create pods --subresource=exec -n "$NS"
kubectl auth can-i patch pods --subresource=ephemeralcontainers -n "$NS"
kubectl auth can-i delete pods -n "$NS"
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n "$NS"

# Kiểm tra tùy chọn nhạy cảm riêng:
kubectl auth can-i get pods --subresource=log -n "$NS"
```

**Đọc kết quả:**

| Quyền | Kỳ vọng với role `ir-metadata-reader` ví dụ | Đánh giá |
| --- | --- | --- |
| `get/list pods`, `list events` | `yes` | Positive PASS nếu API reachable và đọc metadata thành công |
| `get secrets` | `no` | Negative PASS về RBAC nếu đúng identity và policy |
| `pods/exec` | `no` | Không được điều khiển tiến trình trong Pod |
| `pods/ephemeralcontainers` | `no` | Không được thêm debug container |
| `delete pods` | `no` | Không làm mất workload/evidence |
| `create rolebindings` | `no` | Không được tự mở rộng quyền |
| `pods/log` | `no` hoặc JIT `yes` khi được duyệt | Phải ghi rõ trạng thái và ticket |

Nếu identity của người học có `yes` với các quyền nguy hiểm, **không chạy thử** các quyền đó. Ghi **GAP: role too broad for read-only responder** và yêu cầu IAM/platform review. Nếu lỗi `Forbidden`/API unavailable hoặc không xác định được context, ghi `INCONCLUSIVE`, không giải thích lỗi bằng giả định.

### 13.4 Đọc metadata tối thiểu (không dump Pod JSON/YAML)

Chỉ sau khi các positive RBAC checks `yes` và namespace đã được xác minh:

```bash
kubectl get pods -n "$NS" \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase,SA:.spec.serviceAccountName'

# Xem tên controller, không in environment, volumes hay annotations tùy ý.
kubectl get deployments,replicasets -n "$NS" \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,CREATED:.metadata.creationTimestamp'
```

Kết quả controller thứ hai chỉ hợp lệ khi role có quyền đọc `deployments/replicasets`. Nếu không có quyền, **PASS cho Pod metadata** vẫn có thể hợp lệ, nhưng phần controller inventory là `INCONCLUSIVE`. Không tự nâng quyền hoặc dùng tài khoản quản trị chỉ để lấy đủ thông tin bài tập.

### 13.5 Bằng chứng cần nộp

| Trường | Bằng chứng | Không cần thu |
| --- | --- | --- |
| Context và thời gian UTC | Context alias đã đối chiếu + thời gian kiểm tra | Nội dung kubeconfig/token |
| Namespace owner | Ticket/approval của namespace lab | Danh sách mọi namespace sản xuất |
| Quyền observer | Kết quả `can-i` và đánh giá PASS/GAP | Thử thao tác `exec`/`delete` thật |
| Workload identity | Pod UID, node, SA name, phase | `env.value` hoặc Secret raw |
| Giới hạn | API/RBAC errors và khoảng trống | Giả định mọi nguồn đã sẵn có |

**Lab A hoàn thành** khi đúng namespace, đã chứng minh khả năng đọc metadata, có bảng quyền ít đặc quyền và không phát sinh thay đổi workload. Nếu `get pods` bị từ chối trong role dự định, ghi **FAIL readiness** (không phải “không có Pod”). Nếu namespace chưa được cấp hoặc cluster offline, ghi **INCONCLUSIVE** với nguyên nhân.

## 14. Lab B — Docker local: thu chứng cứ giả và kiểm tra SHA-256

**Mục tiêu:** thực hành ghi nhận container ID/image ID, trạng thái, log có timestamp, thời gian thu thập và hash integrity mà **không chạm production container, không exec vào container nghi vấn và không đọc credential thật**.

### 14.1 Điều kiện và giới hạn

- Docker Engine **local** được phê duyệt và đã được xác minh context; không trỏ tới remote/shared/production Engine.
- Bash trên Linux, macOS hoặc WSL có Docker CLI, `date` và `sha256sum` hoặc `shasum`.
- Image demo `busybox:1.36.1` được phép pull/đã được xác minh theo chính sách lab; với production phải pin digest và scan/sign.
- Thư mục lưu bằng chứng sẽ ở máy học viên, chứa **marker giả** và không chứa Secret thật.
- Dọn **chỉ** container và thư mục do chính lab tạo. Không dùng `docker system prune`, `docker rm -f $(docker ps -aq)` hoặc restart daemon.

### 14.2 Kiểm tra context và chuẩn bị thư mục

Chạy **các bước 14.2–14.7 trong cùng một Bash session** để các biến `EVIDENCE_DIR` và `LAB_CONTAINER` không bị mất. Nếu mở terminal khác, phải xác minh lại context và đường dẫn thay vì đoán. Container sẽ tự thoát sau thời gian ngủ; khi đó có thể mất logs/metadata của bài tập, hãy ghi `INCONCLUSIVE` và bắt đầu một phiên lab mới sau khi kiểm tra ownership.

```bash
set -euo pipefail
umask 077

docker context show
docker context ls
docker version --format 'Client={{.Client.Version}} Server={{.Server.Version}}'

# Đối chiếu bằng mắt tên context và Engine endpoint với inventory của lab.
# Nếu remote Engine, chưa được xác minh ownership hoặc thiếu Docker permission: STOP.
docker context inspect "$(docker context show)" \
  --format '{{ .Endpoints.docker.Host }}'

EVIDENCE_DIR="$(mktemp -d "${TMPDIR:-/tmp}/ir-synthetic-evidence.XXXXXXXX")"
printf 'Evidence lab directory: %s\n' "$EVIDENCE_DIR"
```

**Đây là thao tác trên máy lab của người học, không phải việc worker thực thi.** Không mặc định endpoint kiểu `unix://` chắc chắn là local: nó có thể là proxy/tunnel tới Engine khác. Cần xác nhận inventory/owner trước khi tạo container.

### 14.3 Tạo container marker không có mạng/host mount

```bash
LAB_CONTAINER="ir-synthetic-evidence-demo"

if docker container inspect "$LAB_CONTAINER" >/dev/null 2>&1; then
  printf '%s\n' 'STOP: lab container name already exists; do not overwrite' >&2
  exit 1
fi

# Chỉ sau khi xác minh context local và image được phép.
docker run --detach --rm \
  --name "$LAB_CONTAINER" \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --network none \
  --pids-limit 32 \
  --memory 64m \
  --cpus 0.25 \
  busybox:1.36.1 \
  sh -c 'printf "%s\n" "IR_SYNTHETIC_MARKER_NO_SECRET"; sleep 300'
```

Container không nhận host mounts, Docker socket, credential, privileged mode, published port hoặc network. Lệnh `printf` sinh đúng một marker giả để có thể xác nhận evidence. **Không** thay lệnh bằng network scan, đọc token hoặc giả lập exploit trên node thật.

Nếu container không khởi chạy, kiểm tra image policy, OS mode và quyền Engine; không bật `--privileged` hay chuyển context sang Engine khác để ép lab thành công.

### 14.4 Thu bản chứng cứ tối thiểu vào nơi kiểm soát

```bash
printf 'COLLECTED_AT_UTC=%s\n' "$(date -u +'%Y-%m-%dT%H:%M:%SZ')" \
  > "$EVIDENCE_DIR/collection.txt"
printf 'DOCKER_CONTEXT=%s\n' "$(docker context show)" \
  >> "$EVIDENCE_DIR/collection.txt"

docker container inspect "$LAB_CONTAINER" \
  --format 'ID={{.Id}} IMAGE_ID={{.Image}} CREATED={{.Created}} STARTED={{.State.StartedAt}} STATUS={{.State.Status}} PRIVILEGED={{.HostConfig.Privileged}} NETWORK={{.HostConfig.NetworkMode}} MOUNT_COUNT={{len .Mounts}}' \
  > "$EVIDENCE_DIR/metadata.txt"

# Log chứa đúng marker giả; không chạy tương tự trên logs production
# khi chưa có phê duyệt về dữ liệu nhạy cảm.
docker logs --timestamps --tail 10 "$LAB_CONTAINER" \
  > "$EVIDENCE_DIR/logs.txt"
```

**Kỳ vọng:** `metadata.txt` có container ID, image ID, thời gian và `PRIVILEGED=false NETWORK=none MOUNT_COUNT=0`; `logs.txt` có `IR_SYNTHETIC_MARKER_NO_SECRET` với timestamp. Nếu log trống vì process đã kết thúc hoặc logging driver không hỗ trợ `docker logs`, ghi `INCONCLUSIVE`, không chế tạo dòng log.

**Không dùng `docker inspect` đầy đủ trong thực tế** nếu chưa có quy trình lưu bí mật; chỉ dùng output `--format` được review. Container ID, image ID và marker log tạo liên kết bằng chứng, **không** chứng minh integrity của Linux kernel hoặc nguồn gốc image tag.

### 14.5 Tạo manifest hash và kiểm tra lại

```bash
(
  cd "$EVIDENCE_DIR"

  # Linux/WSL: sha256sum; macOS thường có shasum.
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum collection.txt metadata.txt logs.txt > SHA256SUMS
    sha256sum -c SHA256SUMS
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 collection.txt metadata.txt logs.txt > SHA256SUMS
    shasum -a 256 -c SHA256SUMS
  else
    printf '%s\n' 'INCONCLUSIVE: no approved SHA-256 tool available' >&2
    exit 1
  fi
)
```

**Kết quả mong đợi:** mỗi dòng kiểm tra trả `OK`. Nếu thất bại, **không sửa evidence gốc cho khớp hash**; ghi lại mismatch, người thu, thời điểm và nguyên nhân, rồi thực hiện acquisition mới qua quy trình. `SHA256SUMS` là hash của ba tệp trước đó; muốn bảo vệ chính file manifest phải lưu nó vào hệ thống bằng chứng có access audit/immutability hoặc ký theo chính sách.

### 14.6 Kiểm tra dương/âm và giới hạn của lab

| Thử nghiệm | Kỳ vọng | PASS khi |
| --- | --- | --- |
| Container local | Engine/context thuộc môi trường lab | Có owner/context confirmation |
| Runtime ít quyền | `PRIVILEGED=false`, network none, 0 mount | Metadata khớp |
| Log synthetic | Marker + timestamp | `logs.txt` có đúng marker giả |
| Integrity | Hash tệp rồi verify | Mọi dòng `OK` |
| Tampering giả định | Thay byte trong bản sao để thử hash (tùy chọn) | Tool báo FAILED, **không thay evidence gốc** |
| Cleanup | Chỉ dừng/xóa container lab | Không chạm workloads/volumes khác |

Để kiểm thử âm về hash **không sửa evidence gốc**, có thể tạo **bản sao tệp trong thư mục thử nghiệm riêng** rồi so hash bản sao sau chỉnh sửa. Không chỉnh trực tiếp `collection.txt`/`metadata.txt`/`logs.txt` đã thu. Chỉ ghi PASS nếu quan sát thực tế; không tuyên bố đã làm khi chưa chạy.

### 14.7 Dọn container lab, giữ bằng chứng có chủ đích

```bash
# Chỉ khi đúng local context và container do bạn tạo:
if docker container inspect "$LAB_CONTAINER" >/dev/null 2>&1; then
  docker stop "$LAB_CONTAINER"
else
  printf '%s\n' 'INCONCLUSIVE: container already removed or Engine unavailable; verify context before any cleanup'
fi

# --rm ở lúc tạo sẽ tự xóa container khi dừng.
# Không xóa EVIDENCE_DIR trước khi verify hashes và ghi kết quả lab.
printf 'Synthetic evidence retained at: %s\n' "$EVIDENCE_DIR"
```

Với bài tập thuần giả lập, người học có thể xóa thư mục evidence **sau khi giáo viên xác nhận không cần giữ** bằng cách xác minh path thật và xóa từng file cụ thể, rồi dùng `rmdir` cho thư mục rỗng. Với incident thật, chuyển bằng chứng vào vault được phê duyệt; không để trong `/tmp` vô thời hạn, không chia sẻ file ra nơi công khai.

## 15. Lab C — Tabletop điều tra Kubernetes + cloud identity bằng log giả

**Mục tiêu:** luyện thứ tự điều tra, yêu cầu quyền và quyết định containment dựa trên **bằng chứng mô phỏng**. Không đăng nhập vào production cluster, không giả mạo `pods/exec`, không đọc token và không kích hoạt cảnh báo độc hại thật.

### 15.1 Kịch bản

Một Deployment xử lý hóa đơn tại `invoice-staging` chạy image đã được phê duyệt. Falco báo có shell không dự kiến; log Kubernetes audit có request `pods/exec` gần cùng thời gian; cloud audit cho thấy một ServiceAccount-bound identity có hoạt động bất thường. Nhóm IR chưa biết đây là tác vụ debug được duyệt hay incident.

```yaml
# TẤT CẢ LÀ DỮ LIỆU GIẢ — KHÔNG PHẢI KUBERNETES OBJECT.
incident: IR-DEMO-002
detectedAtUtc: "2026-12-14T10:00:00Z"
signals:
  - source: "Falco/SIEM (mock)"
    eventTimeUtc: "2026-12-14T09:58:12Z"
    alertId: "FALCO-DEMO-101"
    rule: "Unexpected shell in application container"
    cluster: "staging-cluster"
    namespace: "invoice-staging"
    pod: "invoice-api-abc"
    podUid: "pod-uid-demo-001"
    containerId: "container-id-demo-001"
    imageDigest: "sha256:<approved-demo-digest>"
    node: "node-staging-02"
    processName: "sh"
  - source: "Kubernetes API audit (mock)"
    eventTimeUtc: "2026-12-14T09:58:11Z"
    auditId: "AUDIT-DEMO-202"
    verb: "create"
    resource: "pods/exec"
    targetPod: "invoice-api-abc"
    user: "alice@example.invalid"
    responseCode: 101
  - source: "Cloud IAM audit (mock)"
    eventTimeUtc: "2026-12-14T09:59:44Z"
    eventId: "CLOUD-DEMO-303"
    identity: "invoice-staging-workload"
    action: "ReadObjectMetadata"
    sourceLocation: "unfamiliar-region-demo"
  - source: "Change system (mock)"
    eventTimeUtc: "2026-12-14T09:50:00Z"
    ticket: "CHG-DEMO-404"
    status: "approval not yet verified"
```

**Không kết luận đã bị xâm nhập từ dữ liệu giả này.** Log audit `pods/exec` chứng minh một API action được mô phỏng, nhưng actor, kết quả và target UID vẫn phải được liên kết chính xác. Cloud event “unfamiliar region” có thể do NAT/proxy hoặc telemetry sai; phải kiểm chứng bằng cloud IAM/data owner.

### 15.2 Bài tập của nhóm

1. **Nhận alert:** xác minh provenance (ở tabletop là mock), nguồn Falco, rule revision và event time/ingestion time.
2. **Định danh workload:** ai xác minh cluster, namespace, Pod UID, container ID, image digest, node và owner?
3. **Kiểm tra API caller:** actor thực của `pods/exec`, quyền RBAC, audit `responseCode` và khớp Pod UID/time.
4. **Kiểm tra change ticket:** ticket có được duyệt trước thao tác, phạm vi đúng và người thực hiện có được phép debug không?
5. **Đánh giá cloud identity:** những permissions/token issuance nào thuộc workload; query cloud audit theo identity/correlation.
6. **Quyết định có cần containment:** nếu nghi credential đang bị lạm dụng, đề xuất revoke/isolation có impact/rollback và người duyệt.
7. **Lập chứng cứ:** điền manifest cho **mô phỏng**, đánh dấu nguồn `MOCK`, không giả tên file đã thu thực tế.
8. **Kết luận tạm thời:** `SUSPICIOUS / BENIGN_AUTHORIZED / INCONCLUSIVE` kèm các điều kiện để nâng thành `CONFIRMED_INCIDENT`.

### 15.3 Phiếu quyết định (mẫu)

| Câu hỏi | Dữ liệu hiện có | Cần thêm gì? | Owner |
| --- | --- | --- | --- |
| Shell có thực thi trong đúng container? | Falco mock event, container ID | Sensor coverage, runtime event nguyên gốc | SOC/Platform |
| Ai tạo exec session? | API audit mock `user=alice...` | Audit ID, authentication details, Pod UID | Cluster/IAM |
| Đây là hoạt động được duyệt? | Ticket chưa xác minh | Approval, window, người được giao, mục đích | App owner/Change manager |
| Cloud identity bị lạm dụng? | Action ở region lạ | Trust policy, network/source metadata, workload egress, historical baseline | Cloud IAM |
| Cần cô lập ngay? | Chưa xác nhận nguy cơ tiếp diễn | Data impact, likelihood, lựa chọn ít gián đoạn | Incident commander |
| Evidence có tin cậy? | Toàn bộ là mock | Khi vận hành thật: raw source, hashes, custody | Evidence custodian |

**PASS cho tabletop** khi nhóm không gọi dữ liệu giả là chứng cứ production, nêu đúng các quyền cần xin JIT, chọn đường điều tra ít xâm lấn trước và có quyết định containment **có owner/approval/risk tradeoff**. **FAIL** nếu đề nghị xóa Pod, mở `cluster-admin` hoặc dump ServiceAccount token ngay mà không phân tích/phê duyệt.

## 16. Containment: chọn theo đường tấn công, không theo cảm tính

**Containment** ngăn nguy cơ tiếp diễn, còn **evidence preservation** giữ cơ sở điều tra. Hai mục tiêu có thể xung đột. Runbook phải nêu tình huống cho phép ưu tiên một mục tiêu và người quyết định.

| Nghi vấn | Tùy chọn containment | Ảnh hưởng/giới hạn | Điều kiện thực hiện |
| --- | --- | --- | --- |
| Credential cloud bị dùng sai | Revoke/disable session/token/role, thu hẹp trust policy | Có thể làm hỏng app hợp lệ; token cache hoặc workload có refresh | IAM owner + impact assessment + xác nhận revoke có hiệu lực |
| Một Pod phát traffic nguy hiểm | Network policy/CNI quarantine/egress control, service routing | NetworkPolicy chuẩn là mô hình allow **cộng gộp**; một policy deny-all không override allow rule khác | CNI owner xác minh hiệu lực, có đường phục hồi |
| Image digest bị nhiễm độc | Block promotion/rollout digest, sửa registry trust policy | Không tự dừng container đã chạy | Supply-chain owner, bảo vệ evidence của image/digest |
| Container đang hoạt động độc hại | Dừng/cô lập theo nền tảng, thay workload bằng image tin cậy | Mất process/memory state; ảnh hưởng SLO | Incident commander, capture khả thi trước |
| Node nghi compromised | Cordon, isolate qua cloud network/host controls, thu forensic | `cordon` **chỉ ngăn schedule Pod mới**, không cô lập Pod đang chạy; `drain` có thể evict Pod và mất chứng cứ | Platform/Cloud IR, kế hoạch thay node |
| ServiceAccount có RBAC quá rộng | Thu hẹp RoleBindings/workload identity, revoke ephemeral credentials khi hỗ trợ | Quyền đã bị lạm dụng có thể để lại artifact khác | IAM/Cluster admin, audit và test |
| Registry access key rò rỉ | Revoke PAT/robot token, rotate signer/trust nếu cần | Workflow build/pull bị lỗi cho tới khi cấp lại | Registry/supply-chain owner |

### 16.1 NetworkPolicy không tự là nút “quarantine”

Trong Kubernetes, các `NetworkPolicy` cho phép traffic theo ngữ nghĩa cộng gộp của các policy chọn Pod; thêm một policy có ingress/egress rỗng **không có nghĩa** nó phủ định một allow policy khác. CNI có thể có cơ chế deny ưu tiên/quarantine chuyên biệt, nhưng hành vi và khả năng enforcement phải được thử trên **cluster tương ứng**. `hostNetwork`, traffic tới node và đường network đặc thù cần kiểm tra riêng.

Nếu IR dự kiến cô lập Pod qua NetworkPolicy, phải chuẩn bị trước:

1. NetworkPolicy/CNI engine có thực thi policy trong node pool đó?
2. Những policy nào đang chọn Pod, egress/ingress nào vẫn được allow?
3. Kiểm tra cả kết nối hiện tại (established flows) và kết nối mới sau thay đổi.
4. Làm thế nào để SOC thu evidence mà không mở quá nhiều đường?
5. Ai được apply/rollback, test nào chứng minh hiệu quả, ticket và TTL?

### 16.2 Cordon/drain/scale/delete không giống nhau

- `kubectl cordon`: đánh dấu node unschedulable, **không** cắt kết nối network của workload đang chạy.
- `kubectl drain`: chủ động di chuyển/evict workloads theo điều kiện, có thể làm mất state và ảnh hưởng availability.
- Scale Deployment về 0: controller chấm dứt Pod; không phải thao tác bảo toàn hiện trường.
- Xóa Pod: có thể khiến controller lập tức tạo Pod mới, đổi Pod UID/container ID và mất dữ liệu volatile.
- Cô lập credential: giảm khả năng lạm dụng cloud/K8s API nhưng chưa chắc chặn mọi process/network trong Pod.

Đừng chọn một lệnh đơn lẻ rồi tuyên bố “đã cô lập”. Cần **phép thử độc lập** chứng minh đường lạm dụng đã bị chặn và phần dịch vụ hợp lệ còn được bảo vệ.

## 17. Playbook rẽ nhánh theo loại sự cố

### 17.1 Image/supply-chain compromise

**Tín hiệu:** image đang chạy có digest không khớp attestation, registry tag bị ghi đè hoặc phát hiện dependency độc hại.

1. Ghi image ID/digest, registry repo, signature/attestation, SBOM, CI build ID, deploy revision và namespace.
2. Xác minh tool/trust roots, phân biệt chữ ký sai với verifier downtime.
3. Block promotion tương lai và đánh giá Pod đang chạy với digest bị ảnh hưởng.
4. Quyết định containment theo impact; không chỉ xóa registry tag vì bản chạy dùng digest.
5. Rebuild từ source/builder tin cậy, re-scan/re-sign, redeploy và xác minh imageID mới.
6. Kiểm tra credential build/signing bị ảnh hưởng, revoke nếu có bằng chứng.

### 17.2 ServiceAccount/cloud workload identity misuse

**Tín hiệu:** API audit bất thường, SA token có dấu hiệu bị dùng từ nơi lạ, cloud role bị giả mạo.

1. Định danh ServiceAccount, Pod UID, token issuance/federation metadata và RBAC/cloud IAM policy; **không in token**.
2. Correlate audit actor với `pods/exec`, RoleBinding changes, cloud API actions và egress.
3. Khoanh vùng data access, chủ dữ liệu và nguồn credential exposure.
4. IAM owner đánh giá revoke/rotate/disable trust; kiểm chứng cả token đang tồn tại và refresh path.
5. Giảm RBAC, tách SA, đặt `automountServiceAccountToken: false` cho workload không cần API.
6. Quan sát hành vi sau remediation; đánh giá có persistence/role grants khác.

### 17.3 Container/runtime hoặc node compromise

**Tín hiệu:** Falco cảnh báo process lạ, syscall bất thường, runtime socket access hoặc hostPath không hợp lệ.

1. Xác định sensor coverage, event loss, container ID, Pod UID, node và process ancestry.
2. Thu audit/log metadata trước khi controller recreate hoặc node autoscaler terminate.
3. Tìm quyền Linux capabilities, `securityContext`, mount paths và ServiceAccount/identity exposure.
4. Điều tra node qua platform forensic runbook nếu nghi escape; không tự debug node/privileged.
5. Cô lập đường tiếp tục lạm dụng theo approval; bảo toàn chứng cứ phù hợp.
6. Rebuild từ trusted image, loại quyền nguy hiểm, thay node nếu xác minh node compromise.

### 17.4 Data exfiltration hoặc secret exposure

**Tín hiệu:** log chứa credential, network egress tới đích không được duyệt, object storage reads không phù hợp.

1. Không copy raw secret vào incident chat hoặc công cụ dịch vụ bên ngoài.
2. Kiểm tra data class, access logs, identity, egress flows, volume mounts và quyền đọc.
3. IAM/data owner kích hoạt revoke/rotate trong cửa sổ thích hợp.
4. Ngăn thêm egress hoặc truy cập trái phép bằng công cụ thực sự enforce.
5. Đánh giá nghĩa vụ xử lý dữ liệu cá nhân theo quy định/tổ chức, legal hold/notification.
6. Sau khôi phục: xác minh secret cũ không còn có hiệu lực, đường lộ đã bị đóng.

### 17.5 Kubernetes policy/admission or sensor bypass

**Tín hiệu:** Pod mới có `privileged`, PSA labels bị đổi, ValidatingWebhookConfiguration `failurePolicy` bị nới hoặc Falco rules tắt.

1. Lấy audit change record, actor, old/new config được cấp quyền, time và GitOps revision.
2. Xác minh đây là change được duyệt hay hành vi trái phép.
3. Khôi phục policy qua platform owner và change process; không tạo vòng phụ thuộc khiến cluster không phục hồi được.
4. Revalidate **những Pod đã được admission trong cửa sổ giảm bảo vệ**, không chỉ nhìn policy hiện tại.
5. Kiểm thử rule/PSA/admission dương và âm trên staging, kiểm tra alert pipeline end-to-end.

## 18. Trước khi kết luận khôi phục thành công

| Lớp | Tiêu chí hồi phục | Bằng chứng |
| --- | --- | --- |
| Workload | Pod chạy bản image digest đã xác minh, replicas/SLO ổn định | ImageID, deployment revision, readiness & metrics |
| IAM/secrets | Credential bị lộ đã revoke, token mới scope hẹp, không còn usage bất thường | IAM/KMS/cloud audit, credential rotation record |
| Kubernetes policy | RBAC, PSA, admission/NetworkPolicy đúng trạng thái mong muốn | Policy/GitOps diff, audit, positive/negative tests |
| Runtime | Falco/EDR healthy và coverage đầy đủ với node mới | Sensor status, event drops, marker test |
| Registry/CI | Artifact provenance/signature và scanner gate trở lại | Digest, signed attestation, CI result, release approvals |
| Incident evidence | Bản gốc được lưu đúng vault, hash/custody đủ, retention hợp lệ | Manifest, storage audit, owner signature |
| Giám sát kéo dài | Không còn hành vi bị cấm trong cửa sổ quan sát đã định | Alert, network/IAM logs theo SLO |
| Hậu kiểm | Root cause, control gaps, actions và owner/deadline | Postmortem, ticket cải tiến, kiểm thử hồi quy |

Không dùng `kubectl get pods` chỉ thấy `Running` làm điều kiện đóng incident. Một Pod Running vẫn có thể chạy image sai digest, quyền quá rộng, token còn bị lạm dụng hoặc sensor đã mất coverage.

## 19. Những lỗi chuẩn bị và điều tra thường gặp

| Hiện tượng | Nguyên nhân/hiểu nhầm | Cách xử lý đúng |
| --- | --- | --- |
| `kubectl get pods` trả Forbidden | Role chưa được cấp, context sai hoặc auth hết hạn | Xác minh role/context/JIT; không chuyển sang admin account tùy tiện |
| `kubectl auth can-i` trả `no` | Identity không có quyền API đang hỏi | Ghi `DENIED`; với quyền nhạy cảm có thể là PASS least privilege |
| API timeout hoặc kubeconfig sai | Không có response authorization tin cậy | `INCONCLUSIVE`; điều tra API/connectivity, không gọi là `no` |
| Không có Kubernetes Events | TTL/aggregation, role thiếu hoặc Pod tái tạo | Kiểm tra event exporter, API audit và GitOps timeline |
| Container ID thay giữa hai lần lấy log | Container restart/recreate | Lưu container ID và Pod UID theo time; tìm logs trước khi rotation |
| `kubectl logs --previous` không có dữ liệu | Runtime không giữ previous instance, log rotation | Central log retention/sensor/audit; không giả dữ liệu |
| `kubectl debug` được gọi là chỉ đọc | Debug thêm container hoặc tạo Pod mới trên node | JIT approval, session recording, không dùng cho lab read-only |
| `docker ps` không thấy K8s Pod | Node dùng containerd/CRI-O, không chạy Docker Engine | Dùng nguồn CRI/platform được hỗ trợ; không tự cài Docker |
| `docker inspect` phát tán secret | Raw JSON gồm Env/labels/mounts hoặc dữ liệu khác | Output allowlist, vault, privacy review và redaction |
| Hash đúng nhưng không rõ người thu | SHA-256 chỉ chứng minh byte integrity từ lúc hash | Gắn collector ID, tool/version, time, storage audit và custody |
| Hash thất bại sau khi sửa file evidence | Tệp đã thay đổi sau thu | Giữ bản gốc, ghi mismatch, acquire lại; không ghi đè manifest |
| Container đã bị xóa bởi autoscaler | Evidence volatile và node bị terminate | Chuẩn bị central logs/telemetry + retention và node acquisition path |
| Falco không cảnh báo | Sensor thiếu trên node, rule sai, events drop hoặc không có hành vi | Chạy kiểm chứng coverage/positive test và điều tra source→output |
| Tăng quyền `cluster-admin` để lấy log | Thiết kế IR role quá rộng, không có JIT flow | Tách metadata/log/privileged acquisition, approval có TTL |
| Chỉ thêm NetworkPolicy deny-all để “cô lập” | Các allow policies khác có thể vẫn cho traffic | Kiểm tra CNI semantics, test ingress/egress thực và rollback |
| Scale Deployment về 0 trước khi thu thông tin | Controller xóa Pod, có thể làm mất runtime evidence | Incident commander đánh giá containment/evidence tradeoff |
| Cordon node được xem là cắt traffic | Cordon chỉ chặn scheduling mới | Chọn network/host containment thực sự có tác dụng |
| Rotate Secret nhưng cloud token cũ vẫn hoạt động | Token cache/federation hoặc session tồn tại | Xác minh revoke và theo dõi IAM/cloud audit sau rotate |
| CI image scan PASS nên incident đóng được | Scan không xác nhận runtime/identity đã sạch | Revalidate image digest, RBAC, network, credentials và telemetry |

### 19.1 Phân biệt hạn chế quan sát với hành vi bất thường

Khi không có bằng chứng, có ít nhất ba khả năng:

1. Hành vi không diễn ra.
2. Hành vi có diễn ra nhưng không được ghi nhận do thiếu coverage, retention hoặc permissions.
3. Bằng chứng có tồn tại nhưng chưa được cấp quyền/hợp nhất vào timeline.

Không dùng khả năng (1) như kết luận duy nhất. Mọi khoảng trống phải có **owner, tác động tới confidence và hành động bù đắp**.

## 20. Đo độ sẵn sàng điều tra và diễn tập

| Chỉ số | Cách định nghĩa | Tại sao quan trọng |
| --- | --- | --- |
| Access readiness | Tỷ lệ responders dùng đúng role đọc được metadata trong staging | Giảm delay do RBAC/IAM |
| JIT approval latency | Từ yêu cầu được duyệt tới khi quyền khả dụng, rồi revoke | Tránh vừa chậm phản ứng vừa cấp rộng lâu dài |
| Context error rate | Số lần định thao tác sai cluster/Engine được phát hiện ở guard | Giảm tác động nhầm production |
| Evidence retrieval success | Số bài diễn tập truy được audit/log/Pod UID trong retention | Chứng minh logging thực sự dùng được |
| Evidence integrity success | Số tệp verify SHA-256 PASS và custody đầy đủ | Chứng minh quy trình lưu giữ ổn định |
| Identity attribution coverage | Tỷ lệ events nối được process/container ↔ API/cloud actor | Phân biệt debug hợp lệ với lạm dụng |
| Sensor/node coverage | Linux node pools có Falco/EDR healthy và drop monitoring | Không tuyên bố toàn cụm có detection từ vài Pod sensor |
| Time-to-containment | Từ quyết định được duyệt đến lúc xác minh đường lạm dụng đã chặn | Đo hiệu quả hành động, không chỉ tốc độ ra lệnh |
| False-negative/telemetry gap | Những tình huống lab không bắt được hoặc thiếu data | Ưu tiên cải thiện coverage |
| Recovery verification | Workload phục hồi + identity/controls/trust đều PASS | Tránh đóng incident chỉ vì app Running |

Đo chỉ số trên **staging hoặc tabletop**, có mô tả chính xác điều kiện thử. Không tạo hành vi độc hại trên production để lấy một con số SLO đẹp.

### 20.1 Chu kỳ diễn tập đề xuất

1. Hàng quý hoặc theo nhịp rủi ro của tổ chức, xác nhận danh bạ và on-call backup.
2. Kiểm tra `kubectl auth can-i` dưới identity observer thực ở cluster lab, không phải account admin.
3. Xác minh Docker/Kubernetes contexts và việc dùng đúng tool/source theo runtime.
4. Lấy Pod UID/container ID và audit link cho một fixture không nhạy cảm.
5. Thu chứng cứ giả, tạo SHA-256 manifest và verify; diễn tập chain of custody.
6. Diễn tập **approval** cho containment mà không thực hiện action phá vỡ dịch vụ thật.
7. Thử revalidation chain: IAM, image provenance, RBAC, network và runtime monitoring.
8. Ghi gap backlog, owner, deadline, severity và lịch kiểm chứng lại.

## 21. Checklist sẵn sàng trước sự cố

### Con người, phân vai và phê duyệt

- [ ] Có incident commander, SOC/IR, platform/on-call, app/data owner, IAM/registry/CI và contact backup.
- [ ] Có kênh liên lạc dự phòng hoạt động khi SSO hoặc ứng dụng chat chính bị lỗi.
- [ ] Ma trận quyền quyết định containment, emergency access, rotate/revoke và legal/privacy escalation đã được phê duyệt.
- [ ] Các role observer, log-reader, node forensic và containment tách nhau; `pods/exec`/`pods/ephemeralcontainers` không ở role mặc định.
- [ ] JIT/break-glass có ticket, owner, MFA/approval, TTL, audit và revoke verification.
- [ ] Không có tài khoản `cluster-admin` dùng chung không thể attribution.

### Công cụ và bề mặt cần điều tra

- [ ] `kubectl`, Docker/CRI, SIEM/Falco, cloud CLI và forensic tools được pin version, checksum/signature khi có.
- [ ] Người thao tác biết phân biệt **Kubernetes context** và **Docker context**; kiểm tra trước lệnh.
- [ ] Có inventory cluster, namespace, node pools, registry, workloads, data owners và cloud identities.
- [ ] Biết node nào chạy containerd/CRI-O, đâu có Docker Engine; không áp một bộ lệnh cho mọi runtime.
- [ ] Có logging policy đủ cho API audit, `pods/exec`, RBAC changes, registry/pipeline, cloud IAM và network flows.
- [ ] Falco/EDR có coverage báo cáo theo node và monitoring event drops/forwarding errors.
- [ ] Có đường truy xuất chứng cứ khi Pod/container/node bị xóa hoặc log rotation xảy ra.
- [ ] Đã kiểm thử công cụ trên dữ liệu giả trước, không dùng `curl | sh` trên node nghi compromise.

### Quy trình điều tra và bằng chứng

- [ ] Có tiêu chuẩn phân loại `UNTRIAGED`, `SUSPICIOUS`, `BENIGN_AUTHORIZED`, `CONFIRMED_INCIDENT` và `INCONCLUSIVE`.
- [ ] Incident record có UTC timeline, actor, target cluster/account, Pod UID, container ID, image digest và alert/audit IDs.
- [ ] Quy trình thu thập bắt đầu bằng nguồn ít xâm lấn, có escalation đến process/memory/node acquisition khi cần.
- [ ] Không dump `env.value`, Secret, kubeconfig hoặc logs thô chứa PII ra kênh công khai.
- [ ] Có evidence vault, access control, retention/immutability, SHA-256 manifest và chain of custody.
- [ ] Bằng chứng đã che và bằng chứng gốc có ID/hash riêng, không dùng bản che để thay thế bản gốc.
- [ ] Có kiểm chứng hash sau chuyển giao, ghi mismatch và provenance của từng file.
- [ ] Quy trình không tự kết luận “không có sự cố” chỉ vì thiếu log/sensor coverage.

### Containment và phục hồi

- [ ] Có decision matrix cho Pod, node, registry, cloud IAM và data exposure; biết tác động của xóa/scale/drain.
- [ ] Network quarantine được kiểm chứng đúng CNI/allow policy semantics; không giả định một deny-all override mọi allow.
- [ ] Đã định nghĩa thứ tự revoke/rotate và kiểm tra credential cũ **thật sự** không còn dùng được.
- [ ] Các thao tác thay policy/admission, debug node hoặc break-glass được kiểm soát và ghi audit.
- [ ] Khôi phục từ image digest đã ký/quét, không chỉ restart Pod cũ.
- [ ] Revalidate RBAC, identity, NetworkPolicy, admission, registry, runtime sensor và SLO sau containment.
- [ ] Có postmortem và action owner để thu hẹp gap phát hiện/quyền/retention.

### Kết quả lab

- [ ] Lab A: đúng cluster + namespace; role chỉ đọc có positive PASS và negative `no` cho quyền nguy hiểm.
- [ ] Lab B: Docker local đã xác nhận; chỉ tạo container marker giả ít quyền, thu metadata/log, SHA-256 verify PASS.
- [ ] Lab C: phân loại mock alert có căn cứ, nêu rõ data gaps, approval và chain of custody.
- [ ] Không có lab nào đọc Secret thật, sửa role production, debug node, mount Docker socket hoặc xóa workload của nhóm khác.
- [ ] Mọi kết quả ghi `PASS / FAIL / INCONCLUSIVE` đúng điều kiện; không tuyên bố đã chạy khi chỉ mới đọc tài liệu.

## 22. Câu hỏi tự kiểm tra

1. Vì sao chuẩn bị quyền, công cụ và nơi lưu bằng chứng phải diễn ra **trước** khi có incident?
2. Nêu sự khác nhau giữa image CVE scan, Pod admission, Falco và Kubernetes API audit.
3. Vì sao Pod name và image tag không đủ để định danh bằng chứng? Cần thêm ID/digest nào?
4. Những role nào trong RACI có quyền quyết định containment, và ai thực thi hành động?
5. `kubectl auth can-i get pods` trả `yes` chứng minh được điều gì? Nó **không** chứng minh điều gì?
6. Vì sao điều tra viên metadata không nên có `get secrets` hoặc `pods/exec` thường trực?
7. `pods/log` có rủi ro dữ liệu gì dù không sửa Pod?
8. `pods/ephemeralcontainers` cần được bảo vệ vì lý do nào? `kubectl debug` có phải lệnh chỉ đọc không?
9. Khi Docker Engine chạy trên context remote, `docker ps`/`docker rm` có thể ảnh hưởng tài nguyên nào?
10. Vì sao `docker inspect` thô có thể không phù hợp để gửi vào ticket/chat?
11. Kubernetes Events khác Kubernetes API audit như thế nào về identity, retention và mục đích?
12. Bằng chứng nào cần thu trước khi Pod bị restart/reschedule hoặc node autoscaler terminate?
13. SHA-256 có thể chứng minh điều gì và **không** chứng minh điều gì về nguồn/tác giả bằng chứng?
14. Chain of custody cần ghi những trường và lần chuyển giao nào?
15. Một Falco shell alert có đủ kết luận là exploit hay không? Bạn sẽ correlate với nguồn nào?
16. Khi thiếu quyền hoặc audit log, nên ghi `no incident`, `PASS` hay `INCONCLUSIVE`?
17. Vì sao thêm deny-all NetworkPolicy không luôn cô lập được Pod nếu có allow policies khác?
18. Cordon, drain, scale-to-zero và delete Pod khác nhau thế nào về scheduling, availability và chứng cứ?
19. Nếu ServiceAccount token đã lộ, vì sao restart Pod chưa đủ và phải kiểm tra token/federated role?
20. Khi nào containment cần ưu tiên hơn việc thu thập memory evidence hoàn hảo?
21. Các bằng chứng nào đủ để đóng incident liên quan image digest và workload identity?
22. Nếu một hash mismatch sau khi chuyển tệp, người điều tra nên hành động gì?
23. Vì sao lab Docker có marker và network none chỉ chứng minh quy trình thu thập **giả lập** chứ không phải hiệu quả IR production?
24. Kết quả role read-only `get pods=yes, get secrets=no, create pods/exec=no` nên được ghi như thế nào?

## Tài liệu tham khảo

- [NIST SP 800-61 Rev. 3 (2025) — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final): khung quản lý IR trong CSF 2.0, chuẩn bị, phản ứng và phục hồi.
- [NIST — Incident Response Project](https://csrc.nist.gov/projects/incident-response): tài nguyên IR và cập nhật chính thức.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API audit, policy, stages và backends.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): phân quyền theo resource/subresource/namespace.
- [Kubernetes — kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/): kiểm tra quyền dưới identity hiện tại và `--subresource`.
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): `kubectl logs`, `exec` và ephemeral/node debugging (các thao tác thay đổi hiện trường).
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/): yêu cầu `pods/ephemeralcontainers` và giới hạn debug container.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): sự phụ thuộc CNI và ngữ nghĩa cộng gộp.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): hardening Pod và ranh giới đặc quyền.
- [Docker — Container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): lấy metadata có chọn lọc bằng `--format`.
- [Docker — System events](https://docs.docker.com/reference/cli/docker/system/events/): sự kiện Docker Engine và giới hạn truy vấn thời gian.
- [Docker — Container logs](https://docs.docker.com/reference/cli/docker/container/logs/): log container, timestamps và logging driver.
- [Falco — Documentation](https://falco.org/docs/): phát hiện hành vi runtime và cảnh báo theo rules.

**Lưu ý triển khai:** Nội dung là mẫu Knowledge cho tổ chức sử dụng Docker/Kubernetes, cần kiểm tra **phiên bản Kubernetes/kubectl, runtime, provider, logging backend, quyền RBAC/IAM, CNI, evidence retention và chính sách IR thực tế** trước khi dùng trong production. Các lệnh lab chỉ để thực hành trong môi trường được phép; bài này chưa thực thi bất kỳ lệnh Docker/Kubernetes nào trên hệ thống thật. Quy trình xử lý bằng chứng pháp lý hoặc dữ liệu cá nhân cần được bộ phận có thẩm quyền của tổ chức phê duyệt.

**Ghi nhớ:** Ứng phó sự cố container hiệu quả bắt đầu **trước khi có sự cố**. Chuẩn bị role quan sát đúng phạm vi, đường JIT/break-glass có kiểm soát, toolkit đáng tin, log/telemetry đủ retention, kho bằng chứng có hash và custody, cùng runbook xác minh target bằng **Pod UID, container ID, image digest và UTC timeline**. Khi incident đến, thu thông tin ít xâm lấn trước nếu an toàn, ưu tiên containment có phê duyệt khi nguy cơ tiếp diễn, rồi revalidate identity, runtime, network và supply chain trước khi tuyên bố khôi phục.
