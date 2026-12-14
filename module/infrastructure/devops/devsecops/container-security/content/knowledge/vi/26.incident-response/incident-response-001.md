# Dấu hiệu container bị xâm nhập và tiêu chí kích hoạt ứng phó

Một cảnh báo “container chạy shell” chưa đủ để kết luận hệ thống đã bị xâm nhập; một container có image đã ký cũng không bảo đảm ứng dụng đang chạy an toàn. Một dấu hiệu có ý nghĩa khi được đặt trong bối cảnh **workload nào, image digest nào, node nào, danh tính nào, hành động gì, thời điểm nào và có bằng chứng gì**. Khi nhiều tín hiệu kết hợp cho thấy actor trái phép đã thực thi code, truy cập credential, sửa workload, di chuyển sang node hoặc lấy dữ liệu, tổ chức phải kích hoạt quy trình ứng phó sự cố (incident response) theo mức độ ảnh hưởng.

Bài học **“Dấu hiệu container bị xâm nhập và tiêu chí kích hoạt ứng phó”** thuộc chương **Ứng phó sự cố** của module `DEVSECOPS_CONTAINER_SECURITY`. Module xây dựng tư duy bảo mật container xuyên suốt build, phân phối và runtime: thiết kế image, quét lỗ hổng, SBOM, registry, giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Nội dung bài tập trung vào việc nhận diện tín hiệu compromise và quyết định **khi nào một alert cần được nâng thành incident**, đồng thời bảo toàn chứng cứ và giảm blast radius mà không phá hủy khả năng điều tra.

> **Nguyên tắc vận hành:** phát hiện → xác minh → phân loại → kích hoạt → bảo toàn chứng cứ → containment có kiểm soát → loại bỏ nguyên nhân → khôi phục có xác minh → học hỏi. Mọi quyết định phải có người chịu trách nhiệm, timestamp, phạm vi và bằng chứng. Không chờ “chắc chắn 100%” mới báo incident khi có dấu hiệu nghiêm trọng; nhưng cũng không biến mọi CVE hoặc hành vi shell hợp lệ thành sự cố xâm nhập.

Các tên cluster, namespace, Pod, image, digest, IP và log trong bài là ví dụ giả định. Lab chỉ dùng log tổng hợp, Docker/Kubernetes sandbox và thao tác đọc metadata; không khai thác lỗ hổng, không đọc Secret thật, không lấy token, không chạy payload, không xóa Pod/container hoặc cô lập node production. Trong sự cố thật, Incident Commander (IC) và đội IR/platform quyết định các thao tác tác động dịch vụ theo quy trình tổ chức.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt event, alert, security finding, suspected compromise và confirmed incident.
2. Nhận diện dấu hiệu xâm nhập ở image/build/registry, container process/filesystem/network, Kubernetes API/identity, node/host và dữ liệu.
3. Phân biệt hành vi bất thường với hoạt động hợp lệ của debug, sidecar, init container, operator và CI/CD.
4. Xác định tiêu chí kích hoạt incident, mức độ SEV và escalation theo blast radius, sensitivity, exploitability, persistence và business impact.
5. Thực hiện triage read-only bằng Docker/Kubernetes metadata, logs, events, image digest và audit evidence.
6. Bảo toàn chứng cứ, ghi chain of custody, đồng bộ thời gian, tính hash và hạn chế lộ credentials.
7. Chọn biện pháp containment phù hợp giữa workload, namespace, node, registry, identity và network.
8. Phân biệt containment, eradication và recovery; không nhầm xóa Pod với xử lý triệt để.
9. Điều tra các đường tấn công phổ biến: RCE trong ứng dụng, credential theft, SA/RBAC abuse, image substitution, registry compromise, node escape và data exfiltration.
10. Thực hiện các lab an toàn, dùng decision matrix, runbook và checklist để báo cáo incident có bằng chứng.

## 1. Sự kiện, cảnh báo và sự cố khác nhau thế nào?

### 1.1. Event

**Event** là một điều đã xảy ra hoặc được hệ thống ghi nhận: container start/stop, Pod restart, image pull, API request, file change, DNS lookup, network connection, node reboot hoặc một user login. Event có thể hoàn toàn bình thường.

### 1.2. Alert

**Alert** là tín hiệu được rule, model hoặc analyst nâng lên để xem xét. Ví dụ:

- Một container tạo process `/bin/sh`.
- Một Pod bắt đầu kết nối đến domain chưa thấy trước đó.
- Một ServiceAccount gọi API `list secrets`.
- Một image digest mới được push vào production repository.
- Một container vượt CPU baseline.

Alert có thể là false positive hoặc hoạt động đã được phê duyệt. Alert cần triage, không tự động đồng nghĩa compromise.

### 1.3. Security finding

**Security finding** là điểm yếu hoặc vi phạm policy đã được xác định: image chứa CVE, Pod chạy root, `allowPrivilegeEscalation` bật, registry tag mutable, node thiếu patch, ServiceAccount có quyền thừa. Finding có thể tồn tại mà chưa có bằng chứng bị khai thác. Nó cần remediation theo risk; chỉ khi có dấu hiệu khai thác, exposure nghiêm trọng hoặc tác động thực tế mới nhất thiết phải mở incident.

### 1.4. Suspected compromise

**Suspected compromise** là tình huống có một hay nhiều dấu hiệu đáng tin cho thấy actor trái phép có thể đã thực thi code, sử dụng credential hoặc thay đổi tài nguyên. Chưa đủ bằng chứng để kết luận phạm vi, nhưng cần nâng mức xử lý, bảo toàn chứng cứ và thông báo người có trách nhiệm.

### 1.5. Confirmed security incident

**Confirmed incident** là sự kiện an ninh đã được xác minh hoặc có bằng chứng đủ mạnh theo tiêu chí tổ chức: truy cập trái phép thành công, code độc hại chạy, credential bị lạm dụng, dữ liệu bị truy cập/exfiltrate, workload/node/control plane bị sửa trái phép hoặc security boundary bị vượt qua.

### 1.6. Không gộp “có lỗ hổng” với “đã bị xâm nhập”

| Quan sát | Phân loại ban đầu | Việc cần làm |
| --- | --- | --- |
| Image có CVE critical nhưng chưa có exploit evidence | Security finding / high-risk exposure | Đánh giá exploitability, exposure, patch/mitigation; theo dõi threat intel |
| Scanner không hỗ trợ OS/arch | Coverage gap / UNKNOWN | Chặn release theo policy, bổ sung scanner; chưa đủ để nói bị xâm nhập |
| Container tạo shell do startup script đã duyệt | Event hoặc benign alert | Đối chiếu image, command, owner và change record |
| Container web tạo shell không có trong baseline, kết nối egress lạ | Suspected compromise | Escalate IR, preserve evidence và containment có kiểm soát |
| ServiceAccount đọc Secrets hàng loạt ngoài chức năng | Suspected/confirmed compromise tùy audit | Kiểm identity, bindings, request result và dữ liệu có thể bị lộ |
| Registry digest đổi ngoài pipeline, chữ ký không hợp lệ | Supply-chain incident nghiêm trọng | Dừng promotion/pull theo quy trình, bảo toàn registry audit |
| Pod bị restart do OOM | Availability event | Điều tra resource pressure; không tự kết luận security incident |

## 2. Mô hình phạm vi sự cố container

Container là một lớp trong hệ thống. Một sự cố có thể bắt đầu ở app nhưng lan qua identity, Kubernetes API, node, registry hoặc cloud. Triage phải kiểm theo lớp và quan hệ:

~~~mermaid
flowchart TD
  SRC["Source / CI / Build"]
  REG["Registry / Image index / Child digest"]
  K8S["Kubernetes API / Admission / RBAC"]
  POD["Pod / Container / Process / Filesystem"]
  NODE["Node OS / Kernel / Container runtime"]
  ID["ServiceAccount / Secrets / Cloud identity"]
  NET["DNS / Network / Egress / Service mesh"]
  DATA["Database / Object storage / Customer data"]
  SRC --> REG
  REG --> K8S
  K8S --> POD
  POD --> NODE
  POD --> ID
  POD --> NET
  NET --> DATA
  ID --> DATA
  NODE --> K8S
  POD --> K8S
~~~

### 2.1. Các vùng tin cậy

- **Build zone:** source repository, dependency mirror, CI runner, builder, signing identity.
- **Distribution zone:** registry, tag/digest, image signatures, SBOM, provenance, promotion pipeline.
- **Control plane:** API server, etcd/control-plane services, admission, RBAC, controllers.
- **Workload zone:** Pod spec, container process, filesystem, mounted volumes, ServiceAccount token.
- **Node zone:** host kernel/OS, kubelet, CRI/containerd/Docker, CNI, CSI, node agents.
- **External services:** cloud IAM, secret manager, database, message queue, object storage và third-party APIs.

### 2.2. Phân biệt sự cố workload và sự cố node

Container compromise có thể chỉ nằm trong một process/container; nhưng nếu container có quyền privileged, host mounts, runtime socket, kernel exploit hoặc credential node, phạm vi có thể vượt sang host. Ngược lại, một node compromise có thể ảnh hưởng nhiều Pods không liên quan trên cùng node. Không giới hạn điều tra vào namespace khi có dấu hiệu host-level access.

### 2.3. Phạm vi ảnh hưởng (blast radius)

Ghi ít nhất:

- Cluster, region/account, environment (dev/staging/prod).
- Namespace, workload/controller, Pod UID và node.
- Image repository, root index digest, selected child digest, image signature/provenance.
- ServiceAccount, Kubernetes username/groups, cloud identity và Secrets liên quan.
- Services/endpoints, network peers, data stores và tenants bị ảnh hưởng.
- Thời điểm đầu tiên có thể bị compromise, thời điểm phát hiện và thời điểm containment.

## 3. Dấu hiệu ở image, build pipeline và registry

### 3.1. Image identity và content thay đổi bất thường

Các tín hiệu:

- Tag production được cập nhật ngoài release/promotion window.
- Digest khác với release manifest hoặc GitOps desired state.
- Index có child manifest/OS/architecture mới chưa được phê duyệt.
- Image được pull từ registry/domain không nằm trong allowlist.
- Signature/attestation verification thất bại hoặc signer identity không đúng.
- SBOM subject digest không khớp image đang chạy.
- Image layers có file, binary, entrypoint hoặc package lạ so với build baseline.
- Base image thay đổi ngoài quy trình hoặc build provenance thiếu source revision.

**Không kết luận chỉ từ tag:** tag có thể mutable. So sánh immutable digest, registry audit log, signature subject và child digest thực tế.

### 3.2. Dấu hiệu CI/CD bị xâm nhập

- Pipeline chạy bởi actor/service identity không được mong đợi.
- Runner tạo network egress tới host lạ hoặc tải script chưa được pin.
- Build job truy cập secret không liên quan project.
- Signing key/OIDC identity được dùng ngoài workflow, branch hoặc environment được phép.
- Build provenance cho thấy source revision, builder hoặc materials khác release đã duyệt.
- Một job sửa Dockerfile, base image, build args hoặc promotion policy ngoài PR.
- Artifact được push nhưng không có run/build record tương ứng.

### 3.3. Dấu hiệu registry bị lạm dụng

- Push/overwrite/delete manifest bởi user/service account bất thường.
- Tạo repository/tag mới chứa image trùng tên ứng dụng nhưng khác digest.
- Pull volume tăng bất thường, đặc biệt từ IP/region không thuộc node pools.
- Pull secret được sử dụng từ namespace/cluster khác.
- Chữ ký bị thiếu, invalid, expired hoặc có issuer lạ.
- Referrers/attestations/SBOM biến mất sau copy/promotion.

### 3.4. Những gì cần giữ

Registry owner cần bảo toàn manifest/index bytes, child digests, push/pull/delete audit events, principal/credential identity, source IP, timestamps, replication/sync logs và signing/attestation metadata. Không xóa tag hoặc garbage-collect layers trước khi IR xác định chứng cứ cần giữ.

## 4. Dấu hiệu runtime bên trong container

### 4.1. Process và command bất thường

Các tín hiệu cần điều tra:

- Web/API container đột nhiên tạo shell (`sh`, `bash`, `ash`, PowerShell) mà không có debug session/change ticket.
- Process tree có interpreter/compiler/downloader không nằm trong image baseline.
- Process chạy từ thư mục writable như `/tmp`, `/dev/shm`, mounted volume hoặc thư mục cache không dự kiến.
- Binary mới xuất hiện, tên giả mạo process hệ thống hoặc executable không thuộc package inventory.
- App process bị thay parent/child, restart loop bất thường hoặc chạy dưới UID/root khác baseline.
- Cron/task/scheduled process không thuộc workload design.
- Command line có dấu hiệu tải/giải nén/chạy payload, reverse shell, credential dumper hoặc miner.

Một process shell không tự động là compromise: debug sidecar, init scripts, health tooling và maintenance jobs có thể hợp lệ. Kiểm owner, image digest, parent process, command, timestamp, change record và audit session.

### 4.2. Filesystem và integrity

- Executable, library, startup script, package database hoặc config file đổi ngoài deployment.
- File mới có quyền execute trong writable path.
- `/etc`, application directory, trust store, SSH/config hoặc cron entries bị sửa trái phép.
- Root filesystem đáng lẽ read-only nhưng có writes không giải thích được.
- Mounted volume/PVC chứa file không thuộc workload.
- Container restart nhưng file thay đổi còn tồn tại trong persistent volume.

`docker diff` hoặc file integrity monitor có thể chỉ ra filesystem changes của container; nhưng ephemeral writable layer bị mất khi container bị xóa. Bảo toàn evidence trước khi restart/recreate nếu incident cần forensics.

### 4.3. Privilege và namespace bất thường

- Container chạy root hoặc user khác expected.
- `privileged: true`, thêm Linux capabilities nhạy cảm (ví dụ `SYS_ADMIN`, `SYS_PTRACE`, `NET_ADMIN`) không có lý do.
- `allowPrivilegeEscalation: true` hoặc seccomp/SELinux/AppArmor bị tắt.
- Mount host root, `/var/run/docker.sock`, containerd socket, kubelet paths hoặc `/proc`/`/sys` nhạy cảm.
- `hostPID`, `hostNetwork`, `hostIPC`, `hostPath` hoặc device mounts xuất hiện ngoài baseline.
- Windows Pod bật HostProcess ngoài platform-agent allowlist.
- Process truy cập host namespace, runtime socket hoặc node API bất thường.

### 4.4. Resource consumption và hành vi đào tiền mã hóa

- CPU/GPU tăng đột ngột, workload không phục vụ request nhưng giữ mức sử dụng cao.
- Process lạ tiêu thụ CPU, mở nhiều threads hoặc kết nối mining pool.
- Network egress liên tục tới endpoints không liên quan chức năng.
- Disk writes, file churn hoặc memory usage tăng bất thường.

Resource spike cũng có thể do traffic, batch, memory leak, autoscaling hoặc bug. Kết hợp process/network/destination và deployment changes trước khi kết luận.

## 5. Dấu hiệu network, DNS và data exfiltration

### 5.1. Egress bất thường

- Pod gọi IP/domain chưa từng xuất hiện trong baseline hoặc không thuộc allowlist.
- Kết nối tới domain newly registered, dynamic DNS, proxy/anonymizer hoặc threat-intel IOC.
- Egress tăng đột biến theo bytes/flow, đặc biệt từ workload không có nhu cầu internet.
- DNS tunneling indicators: subdomain dài/ngẫu nhiên, query rate cao, TXT records bất thường.
- Kết nối outbound trực tiếp bypass egress gateway/service mesh.
- Container scan nội bộ hoặc kết nối tới node metadata/service endpoints ngoài thiết kế.

### 5.2. East-west movement

- Pod gọi API của service/namespace khác mà không có dependency hợp lệ.
- Một workload bắt đầu kết nối tới database/object storage của tenant khác.
- Lateral traffic từ một Pod tới nhiều nodes, kubelet endpoints hoặc control-plane endpoints.
- Service account/network identity được sử dụng từ source Pod/node không khớp.

### 5.3. Data access và exfiltration

- Database/object storage audit cho thấy principal hoặc query lạ.
- API trả nhiều records hơn baseline; bulk download hoặc export job bất thường.
- Secret/config được truy cập ngay trước khi egress tăng.
- Log/trace có credential hoặc customer data bị gửi tới endpoint ngoài tổ chức.
- Storage snapshots, backup hoặc object permissions thay đổi không được duyệt.

Network telemetry thường không thấy plaintext khi TLS; dùng DNS, flow metadata, destination reputation, workload identity, application audit và egress controls để ghép bức tranh. Không giải mã traffic hoặc truy cập dữ liệu người dùng ngoài thẩm quyền.

## 6. Dấu hiệu Kubernetes control plane, identity và policy abuse

### 6.1. API audit và RBAC

- ServiceAccount gọi `list/get/watch secrets` bất thường.
- Workload identity gọi `create pods`, `patch deployments`, `create rolebindings` hoặc sửa ClusterRoles.
- `bind`, `escalate`, `impersonate`, `serviceaccounts/token`, CSR approval hoặc `nodes/proxy` được dùng ngoài nhiệm vụ.
- RoleBinding/ClusterRoleBinding/ServiceAccount được tạo, sửa hoặc xóa ngoài GitOps window.
- Một group/subject bất ngờ nhận quyền `edit`/`admin`/`cluster-admin`.
- API request từ Pod/SA gọi endpoint control plane không nằm trong baseline.

### 6.2. Pod và workload spec changes

- Deployment/StatefulSet/DaemonSet/Job/CronJob image digest hoặc command thay đổi trái phép.
- `serviceAccountName` đổi sang SA quyền cao.
- `automountServiceAccountToken` bật ở workload vốn không cần API access.
- Secret/ConfigMap/volume mount mới, hostPath, privileged, host namespaces hoặc HostProcess.
- Node selector/toleration/affinity thay đổi để workload chuyển sang node pool nhạy cảm.
- Init container/sidecar lạ được thêm vào để lấy credential hoặc proxy traffic.

### 6.3. Admission và policy drift

- Pod Security Admission chuyển từ enforce sang warn/audit hoặc namespace label bị đổi.
- Admission webhook bị xóa, đổi `failurePolicy`, selector hoặc endpoint.
- ValidatingAdmissionPolicy/OPA/Gatekeeper/Kyverno constraints bị sửa hoặc exception mở rộng.
- NetworkPolicy bị xóa/patch; namespace label dùng policy selector bị thay.
- Runtime security agent/DaemonSet bị scale down, disable hoặc đổi image.

### 6.4. Identity misuse

- ServiceAccount token request tăng đột biến.
- Token/audience/subject được dùng từ Pod khác hoặc workload không liên quan.
- Cloud workload identity assume-role/access token ngoài project/environment.
- gMSA/credentialSpec được dùng ngoài Windows workload đã duyệt.
- User/group impersonation xuất hiện ngoài operator workflow.

### 6.5. Events không đủ thay thế audit logs

Kubernetes Events hữu ích để xem scheduling, pull, admission và lifecycle nhưng có TTL/retention và không ghi đầy đủ mọi API operations. Audit logs là nguồn quan trọng cho ai gọi API, verb/resource và result nếu audit policy ghi đủ. Không kết luận “không có thay đổi” chỉ vì `kubectl get events` không có event đáng ngờ.

## 7. Dấu hiệu node, kernel và container runtime bị ảnh hưởng

### 7.1. Linux node

- Kubelet/containerd/Docker daemon process hoặc configuration thay đổi ngoài patch window.
- Kernel/audit/EDR cảnh báo module, eBPF program, namespace/cgroup hoặc syscall bất thường.
- Host file integrity changes trong `/etc`, systemd units, kubelet config, container runtime config hoặc trusted binaries.
- Node có outbound connections không thuộc management/monitoring.
- Nhiều Pods trên cùng node đồng thời có process/network anomalies.
- Runtime socket bị truy cập từ workload không được phép.
- Node Ready flapping, kubelet restarts, container runtime errors đi kèm dấu hiệu compromise.

### 7.2. Windows node

- Windows Event Logs/EDR ghi nhận process hoặc service không thuộc baseline.
- Container/host process chạy dưới `ContainerAdministrator`/SYSTEM ngoài yêu cầu.
- HostProcess Pod/credentialSpec/gMSA mapping thay đổi.
- Windows Defender/EDR tamper, event log clearing hoặc service/task persistence indicators.
- NTFS ACL, Secret volume, node configuration hoặc container runtime files đổi bất thường.
- Node patch/build, kubelet/containerd hoặc CNI bị thay đổi ngoài change control.

### 7.3. Dấu hiệu nhiều workload cùng lúc

Nếu nhiều Pods trên cùng node/zone có biểu hiện bất thường cùng timestamp, điều tra node, runtime, CNI, admission, registry pull hoặc shared identity trước khi xử lý từng Pod riêng. Nếu nhiều clusters dùng chung builder/registry/credential, mở rộng scope sang supply chain và shared control plane.

## 8. Dấu hiệu secrets, cloud identity và dữ liệu bị lộ

- Secret được đọc hoặc mount bởi workload không nằm trong owner/allowlist.
- Credential xuất hiện trong command line, env dump, logs, crash dumps, build args hoặc image layers.
- Secret manager ghi nhận access từ principal/IP/region lạ.
- Cloud API calls không tương ứng workload role/purpose.
- Credential rotation/revocation bị vô hiệu hoặc policy IAM/Key Vault/KMS thay đổi.
- Database/object storage audit cho thấy bulk read/export, permission change hoặc unusual query.
- Token/certificate/CSR mới được tạo hoặc approve ngoài workflow.

**Không đưa giá trị Secret vào ticket/chat/log IR.** Ghi tên secret reference, namespace, resource UID/version, principal, access time và hệ thống lưu trữ. Chỉ credential owner/IR được ủy quyền mới quyết định rotate/revoke và xác nhận downstream dependencies.

## 9. Tương quan tín hiệu: từ bất thường tới bằng chứng compromise

### 9.1. Một tín hiệu đơn lẻ thường chưa đủ

Ví dụ một container tạo shell:

- Có thể là debug session được phê duyệt.
- Có thể là init/entrypoint script hợp lệ.
- Có thể là operator thực hiện maintenance.
- Có thể là attacker chạy command sau khi khai thác ứng dụng.

Muốn đánh giá, cần correlate với identity, parent process, image digest, deployment revision, thời gian, network egress và audit trail. Tín hiệu độc lập có thể trở thành bằng chứng mạnh khi cùng chỉ về một chuỗi hành động.

### 9.2. Mô hình độ tin cậy

| Mức | Mô tả | Ví dụ |
| --- | --- | --- |
| Low confidence | Baseline lệch, chưa rõ nguyên nhân | CPU tăng, process mới nhưng có change window |
| Medium confidence | Có hành vi bất thường, chưa xác nhận actor/impact | Shell bất ngờ + DNS lạ; token access chưa rõ |
| High confidence | Nhiều nguồn độc lập cùng xác nhận hành động trái phép | Audit ghi SA truy cập Secrets + egress bất thường từ Pod cùng thời điểm |
| Confirmed | Có bằng chứng thành công hoặc xác minh forensic | Image độc hại đã chạy; unauthorized RBAC binding được tạo; data export xác nhận |

Đây là mô hình hướng dẫn, không phải thang điểm thống kê. Không trì hoãn escalation khi một dấu hiệu high-impact đã đủ tiêu chí.

### 9.3. Correlation keys

Sử dụng các khóa sau để nối dữ liệu:

- UTC timestamp và time offset của nguồn.
- Cluster ID, namespace, Pod UID, container ID, node name/UID.
- Image repository, index digest, child digest và imageID/runtime reference.
- ServiceAccount username, user/groups, cloud principal.
- Source/destination IP, DNS query, service name, flow ID.
- Deployment/ReplicaSet/Job UID, revision, Git commit, CI run ID.
- Kubernetes audit event ID, registry event ID, EDR/Falco/runtime alert ID.

Không chỉ join bằng Pod name: Pod có thể bị xóa/tạo lại với cùng tên nhưng UID/container ID khác.

### 9.4. Dấu hiệu kết hợp đáng lo

| Kết hợp | Nhận định | Escalation |
| --- | --- | --- |
| Web process tạo shell không có ticket + binary mới + egress IOC | Nghi RCE/payload execution | IR ngay, preserve process/filesystem/network |
| SA gọi list Secrets + Pod spec mới + bulk data egress | Nghi credential/data compromise | SEV cao, identity/data owners |
| Registry push trái phép + digest mismatch + image đã chạy | Supply-chain compromise có runtime impact | Dừng promotion, mở incident |
| Privileged Pod + hostPath/runtime socket + node EDR alert | Nghi host boundary bị vượt | Node/cluster incident |
| Windows HostProcess ngoài allowlist + node service changes | Nghi Windows host compromise | Windows node IR, isolate theo plan |
| CVE critical nhưng chưa exploit evidence, workload exposure thấp | Vulnerability finding | Vulnerability response; theo dõi threat intelligence |

### 9.5. Đánh giá cả tín hiệu phủ định

Một giả thuyết cần kiểm bằng evidence hỗ trợ và evidence phản bác. Ví dụ process shell được tạo trong maintenance window, có ticket, đúng operator identity, đúng image và audit session đầy đủ có thể giảm confidence. Tuy nhiên, một ticket không tự chứng minh mọi command trong session hợp lệ; kiểm scope, actor, target và thời điểm.

## 10. Tiêu chí kích hoạt incident và mức độ nghiêm trọng

### 10.1. Kích hoạt ngay khi có một trong các điều kiện

Thông báo IR/Incident Commander ngay theo kênh khẩn cấp của tổ chức nếu:

1. Có bằng chứng code trái phép đang chạy trong production container, Pod hoặc node.
2. Có dấu hiệu node/host kernel, kubelet, container runtime hoặc control plane bị kiểm soát.
3. Credential/ServiceAccount/cloud identity bị dùng trái phép hoặc có nguy cơ truy cập tài sản nhạy cảm với bằng chứng cụ thể.
4. Registry/build/signing pipeline bị xâm nhập hoặc image trái phép đã được deploy.
5. Có dấu hiệu data exfiltration, bulk access trái phép, ransomware/destructive behavior hoặc ảnh hưởng tenant/customer.
6. Admission/RBAC/network guardrails bị vô hiệu hóa hoặc sửa trái phép trong khi actor có thể khai thác.
7. Nhiều workloads/clusters có cùng IOC, shared credential hoặc cùng image digest đáng ngờ.
8. Có exploit đang diễn ra hoặc persistence đã được thiết lập, kể cả chưa xác định hết phạm vi.

Các điều kiện này không yêu cầu analyst chứng minh toàn bộ attack chain trước khi mở incident. Mục tiêu là gọi đúng người, giữ evidence và đánh giá impact nhanh.

### 10.2. Không nhất thiết mở security incident chỉ vì

- Một image có CVE nhưng chưa có dấu hiệu exploitation; vẫn phải xử lý vulnerability theo SLA.
- Một Pod crash/restart/OOM không kèm hành vi an ninh.
- Một shell/process được giải thích bằng change record, owner và audit đầy đủ.
- Một scanner/EDR rule báo unsupported platform hoặc missing coverage; đây là security control gap, có thể thành incident nếu dẫn tới exposure/exploitation.
- Một login thất bại hoặc API 403 đơn lẻ không có hành động thành công.

Nếu còn nghi ngờ, tạo suspected incident/triage record theo policy thay vì đóng alert mà không lưu lý do.

### 10.3. Severity matrix mẫu

Mức severity chính thức của tổ chức có thể khác; bảng sau là mẫu để phân loại và cần map với on-call/SLA thực tế:

| Mức | Tác động / dấu hiệu | Ví dụ container | Phản ứng |
| --- | --- | --- | --- |
| **SEV-1 Critical** | Active compromise diện rộng, control-plane/node compromise, dữ liệu nhạy cảm exfiltrate, ransomware/destructive, nhiều tenant/region | Runtime escape có dấu hiệu host access; signing/registry compromise ảnh hưởng production fleet | Kích hoạt major incident, IC ngay, containment khẩn cấp theo authority, thông báo lãnh đạo/legal/compliance |
| **SEV-2 High** | Production workload/identity compromise có thể ảnh hưởng dữ liệu hoặc dịch vụ trọng yếu; blast radius chưa rõ | SA đọc Secrets trái phép; image độc hại đã chạy trong một namespace production | IR lead + platform/app owner; ưu tiên evidence và containment trong thời hạn ngắn |
| **SEV-3 Moderate** | Một workload/namespace bị nghi ngờ, impact giới hạn, chưa thấy data/host compromise | Shell/egress bất thường trong một Pod, chưa xác minh thành công | Triage có thời hạn, xác minh IOC, kiểm credentials/adjacent workloads |
| **SEV-4 Low / Security event** | Vi phạm policy hoặc dấu hiệu yếu, không có bằng chứng compromise, phạm vi giới hạn | Container chạy root do cấu hình sai; CVE chưa bị khai thác | Ghi finding, remediation SLA, monitor và nâng severity nếu xuất hiện evidence |

### 10.4. Các yếu tố điều chỉnh severity

- **Impact:** availability, integrity, confidentiality, safety, customer trust.
- **Scope:** một container, namespace, node, cluster, region hay fleet.
- **Data sensitivity:** secrets, signing keys, personal/customer/regulated data.
- **Privilege:** root, privileged, host access, cluster-admin, cloud admin.
- **Persistence:** image backdoor, startup script, RBAC binding, node service, CI workflow.
- **Exploitability:** attacker-controlled entry point, public exposure, known exploited vulnerability.
- **Confidence:** nguồn evidence độc lập, verified action, audit success/failure.
- **Business context:** production criticality, multi-tenant, regulatory/contractual obligations.

Không dùng điểm số duy nhất thay judgement. Một workload dev có quyền signing key production có thể severity cao; một Pod production restart loop có thể chỉ là availability bug.

### 10.5. Quy tắc nâng mức

- Bất kỳ evidence mới về credential use, lateral movement, host access hoặc data exfiltration đều phải đánh giá nâng severity.
- Khi chưa biết blast radius, tạm phân loại theo kịch bản hợp lý có tác động lớn nhất trong bằng chứng hiện có; cập nhật xuống khi đã chứng minh phạm vi hẹp.
- Nếu incident ảnh hưởng shared builder, registry, node image hoặc shared ServiceAccount, mở rộng scope tới mọi consumer liên quan.
- Chỉ hạ severity khi IC/IR lead ghi rõ evidence và lý do.

## 11. Ai quyết định và ai thực hiện?

### 11.1. Vai trò tối thiểu

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident Commander (IC) | Quyết định severity/priority, phân công, containment trade-offs, status và đóng incident |
| IR/Security lead | Triage kỹ thuật, hypothesis, evidence, threat hunting và remediation verification |
| Platform/Kubernetes owner | API audit, RBAC, admission, node/CRI/CNI, cluster containment |
| Application owner | Business impact, application logs, dependencies, recovery và functional tests |
| Registry/CI owner | Image digest, build provenance, push/pull audit, signing và promotion |
| Cloud/Identity owner | Revoke/rotate credentials, IAM/gMSA/secret manager, downstream access |
| SRE/Operations | Availability, traffic routing, canary/rollback, service communications |
| Scribe/Coordinator | Timeline, decision log, action owner, evidence references và handoffs |
| Legal/Privacy/Compliance/Communications | Đánh giá nghĩa vụ thông báo, dữ liệu cá nhân, hợp đồng và phát ngôn |

Một người có thể kiêm nhiều vai trò ở tổ chức nhỏ, nhưng quyết định và người thực hiện vẫn cần được ghi rõ. Người phát hiện không tự ý xóa evidence hoặc thay đổi production policy ngoài quyền hạn.

### 11.2. Khi nào cần báo các bên liên quan?

- Production/customer impact hoặc có khả năng data breach: IC thông báo lãnh đạo, privacy/legal/compliance theo policy.
- Node/cluster/registry/build system shared: thông báo platform và supply-chain owners.
- Cloud identity/Secret access: thông báo credential owner, cloud security và data owner.
- Third-party image/base image/vendor compromise: mở kênh phối hợp vendor theo contract và evidence.
- Multi-tenant cluster: đánh giá các tenant khác có cùng node, secret, service account hoặc image exposure.

Không gửi IOC, customer data, token hoặc thông tin điều tra chưa được duyệt lên kênh công khai.

## 12. Chuẩn bị trước sự cố (prepare)

### 12.1. Inventory có thể truy xuất nhanh

Giữ sẵn:

- Cluster/node inventory: version, OS, arch, region, account, node pools, runtime, CNI/CSI.
- Workload inventory: owner, namespace, ServiceAccount, image index/child digest, exposure, data sensitivity.
- Registry inventory: repository, immutable digest, signing policy, pull/push identities.
- Dependency/secret inventory: Secret references, external secret manager, cloud IAM roles, databases.
- Security controls: Pod Security labels, admission policies, NetworkPolicies, runtime agents, EDR.
- Contacts: IC/on-call, app/platform/registry/cloud/data owners, legal/privacy, vendor contacts.

### 12.2. Logging và telemetry cần có

| Nguồn | Trường cần thiết | Mục đích |
| --- | --- | --- |
| Kubernetes audit | user/groups, verb, resource/subresource, namespace/name, source, response, timestamp | Xác định ai gọi API và request có thành công |
| Kubernetes Events | Pod scheduling, image pull, admission, restart, node lifecycle | Triage lifecycle |
| Runtime detection | process tree, container ID, image digest, UID, syscall/event, node | Phát hiện execution/privilege anomalies |
| Node EDR/OS audit | process, service, file integrity, kernel/Windows events, network | Phát hiện host compromise |
| CNI/Network | DNS, source/destination, ports, bytes, policy verdict | Lateral movement/egress |
| Registry | push/pull/delete, principal, digest, source, timestamp | Supply-chain and artifact access |
| CI/CD | actor, workflow, commit, builder, materials, secret access, attestation | Xác định build integrity |
| Cloud/IAM | principal, token issuance, role assumption, data access | Credential misuse/data access |
| Application/data | auth events, tenant, query/export, error and business events | Impact assessment |

### 12.3. Đồng bộ thời gian và retention

- Dùng UTC trong incident timeline; lưu original timezone/source timestamp.
- Đồng bộ NTP/time service trên nodes, CI runners, registry và log backend.
- Lưu audit/security logs tập trung, access-controlled và chống sửa/xóa theo policy.
- Retention phải đủ dài để tìm initial access và scheduled jobs, không chỉ giữ vài giờ.
- Kiểm khả năng truy vấn nhanh bằng Pod UID/container ID/digest/identity.
- Ghi rõ nguồn nào không bật audit hoặc thiếu coverage; không diễn giải missing logs thành “không có hoạt động”.

### 12.4. Công cụ và quyền break-glass

Chuẩn bị read-only kubeconfig/registry access, approved forensic tooling, secure evidence store, immutable log export, hash utility, incident ticket template và contact tree. Break-glass identity phải có MFA/approval, audit, thời hạn và quy trình revoke. Không dùng admin kubeconfig thường ngày cho mọi analyst.

### 12.5. Runbook cần được diễn tập

Ít nhất có runbook cho:

- Compromised Pod/container, suspected RCE.
- ServiceAccount token/Secrets compromise.
- RBAC/admission/network policy tampering.
- Node/runtime/kernel compromise.
- Registry/image/signing/CI compromise.
- Data exfiltration và cloud identity abuse.
- Windows HostProcess/Windows node incident.

Mỗi runbook có trigger, owner, read-only checks, evidence requirements, containment options, rollback, communications và closure criteria.

## 13. Quy trình triage ban đầu

### 13.1. Mục tiêu 15 phút đầu

Mục tiêu đầu tiên không phải chứng minh mọi chi tiết kỹ thuật. Cần:

1. Xác định ai đang tiếp nhận và IC/on-call.
2. Xác nhận alert/source, timestamp và môi trường.
3. Ghi cluster, namespace, workload, Pod UID, node, container ID và image digest nếu có.
4. Kiểm tra hành động có thành công không (ví dụ HTTP/API status, audit response).
5. Ước lượng blast radius, data sensitivity và privilege.
6. Quyết định suspected incident/confirmed incident, severity và escalation.
7. Bảo toàn evidence có thể mất nếu Pod/container restart hoặc bị xóa.

### 13.2. Bộ câu hỏi triage

| Nhóm | Câu hỏi |
| --- | --- |
| Identity | Ai/SA/group/cloud principal thực hiện? Có impersonation? |
| Execution | Process/command nào chạy? Parent? Image digest? User/UID? |
| Target | Pod/container/node/resource/tenant nào? |
| Result | Request thành công hay bị deny? File/Secret/data có thực sự được truy cập? |
| Network | Source/destination/domain/bytes/time? Egress qua gateway hay trực tiếp? |
| Change | Có deployment/PR/maintenance window/change ticket không? |
| Scope | Có Pods khác cùng node/image/SA/registry/CI identity? |
| Persistence | Có workload/role/volume/host/service/CI change còn tồn tại? |
| Impact | Availability, integrity, confidentiality, tenant/customer? |
| Evidence | Log/audit/snapshot nào còn, ai đang giữ, có thể bị mất khi restart? |

### 13.3. Kubernetes read-only triage

Các lệnh sau chỉ đọc metadata/status trong cluster sandbox hoặc phạm vi production được cấp quyền. Thay tên namespace/Pod bằng giá trị đã xác minh:

~~~sh
# Thông tin Pod, node và image reference.
kubectl -n payments get pod api-7d9f6c7d9b-abcde -o wide
kubectl -n payments describe pod api-7d9f6c7d9b-abcde

# Metadata, spec và trạng thái container; output cần được redact trước khi chia sẻ.
kubectl -n payments get pod api-7d9f6c7d9b-abcde -o yaml

# Logs hiện tại và container trước đó (nếu có); không dump env/secret.
kubectl -n payments logs api-7d9f6c7d9b-abcde --all-containers --since=30m
kubectl -n payments logs api-7d9f6c7d9b-abcde -c api --previous --since=30m

# Events gần đây; Events không thay audit logs.
kubectl -n payments get events --sort-by=.metadata.creationTimestamp

# Pod template và rollout history metadata.
kubectl -n payments get deployment api -o yaml
kubectl -n payments rollout history deployment/api
~~~

**Chú ý:** Pod YAML/describe/logs có thể chứa environment values, URLs, annotations hoặc dữ liệu nhạy cảm do ứng dụng ghi sai. Chỉ đọc khi được phép, redaction trước khi đính kèm ticket và không dùng `kubectl get secrets -o yaml`.

### 13.4. Ghi container identity và image

~~~sh
kubectl -n payments get pod api-7d9f6c7d9b-abcde \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.spec.serviceAccountName}{"\n"}{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.image}{"\t"}{.imageID}{"\n"}{end}'
~~~

Lưu Pod UID, node, SA, containerID, image reference và imageID; runtime có thể định dạng `imageID` khác nhau. Correlate với registry root/child digest; không giả định `imageID` luôn là child manifest digest nếu chưa xác minh bằng runtime/registry evidence.

### 13.5. Docker standalone read-only triage

Trên Docker host được ủy quyền, các lệnh sau hỗ trợ thu metadata:

~~~sh
docker ps --no-trunc
docker inspect <container-id>
docker logs --timestamps --since 30m <container-id>
docker stats --no-stream <container-id>
docker diff <container-id>
docker image inspect <image-id>
docker network inspect <network-name>
docker events --since 30m
~~~

`docker inspect` có thể chứa env variables, mount paths, labels và secrets nếu operator cấu hình sai; redaction trước khi export. `docker diff` chỉ cho thấy thay đổi filesystem layer theo khả năng runtime, không thay forensic snapshot. Không dùng `docker rm`, `docker system prune`, `docker image prune`, `docker compose down` hoặc restart trước khi evidence được giữ và IC phê duyệt.

### 13.6. Kiểm tra registry và supply-chain evidence

- Resolve image tag thành immutable index digest.
- Lấy raw index/manifest bytes và child digest theo platform.
- Verify signature/attestation identity, subject digest, source revision và builder.
- Đối chiếu SBOM/scan theo child digest và scanner database timestamp.
- Kiểm registry push/pull/delete audit theo principal/source/time.
- So với release record/GitOps desired state và node imageID.

Không pull hoặc chạy image đáng ngờ trên máy analyst có credentials; sử dụng isolated forensic environment và bản sao được phê duyệt.

## 14. Bảo toàn chứng cứ và chain of custody

### 14.1. Vì sao phải preserve trước khi thay đổi?

Restart/recreate Pod có thể mất process state, ephemeral filesystem và container ID. Xóa container có thể xóa writable layer. Drain/reboot node có thể làm mất volatile data. Rotate/revoke credentials có thể thay đổi trạng thái và làm khó tái dựng. Tuy nhiên, nếu nguy cơ đang diễn ra và dữ liệu/host bị đe dọa, IC có thể ưu tiên containment ngay; ghi lại lý do và phần evidence không thể giữ.

### 14.2. Thứ tự ưu tiên evidence

Tùy incident, xem xét:

1. **Volatile:** alert context, process tree, network connections, active sessions, runtime state, memory/ephemeral data do forensic team thu.
2. **Short-lived:** container logs, Kubernetes Events, ephemeral writable layer, node-local runtime metadata.
3. **Durable:** audit logs, registry events, CI logs, image manifests/digests, SBOM, provenance, Git history, cloud audit, storage logs.
4. **Business evidence:** app logs, database audit, transaction IDs, customer impact và support records.

Không cố lấy memory dump/host forensic bằng tài khoản không đủ quyền; chuyển đội IR/forensics được ủy quyền.

### 14.3. Evidence manifest

Mỗi evidence item cần:

| Field | Ví dụ |
| --- | --- |
| Evidence ID | `EV-2026-0042-001` |
| Source | Kubernetes audit export / registry event / Pod log |
| Object identity | Cluster, namespace, Pod UID, node, digest |
| Collected by | Tên/role hoặc responder ID |
| Collected at | UTC timestamp |
| Source timestamp | UTC + original timezone nếu có |
| Method/tool | Tool/version, command hoặc API |
| Scope | Query window, selectors, fields |
| Integrity | SHA-256 hash của file export |
| Storage | Evidence store path/reference, access group |
| Transfer | Người giao/nhận, timestamp, approval |
| Redaction | Trường đã loại bỏ và lý do |

### 14.4. Tính hash và bảo vệ file

Trên bản export đã được phép lưu trong evidence directory riêng:

~~~sh
# Ví dụ Windows PowerShell:
Get-FileHash -Algorithm SHA256 -LiteralPath .\evidence\audit-export.json

# Ví dụ Linux:
sha256sum ./evidence/audit-export.json
~~~

Hash chỉ chứng minh file không đổi kể từ lúc hash; không chứng minh nội dung gốc trung thực hoặc nguồn thu thập đúng. Ghi tool/source, timestamp, access controls và giữ bản gốc read-only/immutable. Không sửa file gốc để redact; tạo bản redacted riêng và giữ mapping/approval.

### 14.5. Bảo vệ dữ liệu nhạy cảm trong evidence

- Không lưu token, password, private key, Secret values, kubeconfig hoặc customer payload nếu không cần thiết.
- Nếu logs chứa credential, hạn chế access, tạo bản redacted và thông báo credential owner để rotate.
- Chỉ lấy tối thiểu dữ liệu cần cho hypothesis; không dump toàn bộ namespace/cluster nếu không cần.
- Dùng encryption at rest/in transit, access logging, retention và deletion policy.
- Không chia sẻ evidence thô qua chat/public issue hoặc email không được duyệt.

### 14.6. Incident timeline và decision log

Ghi các mốc:

~~~text
UTC TIME | EVENT / EVIDENCE ID | OBSERVATION | DECISION | OWNER
---------|---------------------|-------------|----------|------
10:02:11 | ALERT-...           | shell process in Pod UID ... | suspected | IR
10:05:40 | AUDIT-...           | SA list secrets allowed | SEV-2 | IC
10:09:00 | REG-...             | image digest differs from release | scope expanded | Registry
10:14:20 | DEC-...             | pause rollout approved | containment | Platform
10:26:03 | EV-...              | evidence export hashed | preserve | Scribe
~~~

Phân biệt observation (điều log chứng minh), hypothesis (giả thuyết) và decision (quyết định). Không sửa timeline bằng cách xóa event bất lợi; dùng correction entry có timestamp/author.

## 15. Containment: hạn chế tác động nhưng giữ khả năng điều tra

### 15.1. Mục tiêu containment

- Ngăn attacker tiếp tục truy cập dữ liệu/credential/control plane.
- Giảm khả năng lateral movement và spread.
- Chặn image/identity bị lạm dụng.
- Duy trì dịch vụ thiết yếu khi có thể.
- Giữ evidence và khả năng xác định root cause.

Containment không đồng nghĩa đã loại bỏ malware/persistence. Một Pod bị xóa có thể được controller tạo lại từ image vẫn độc hại; một SA bị xóa token có thể vẫn có credential cloud hoặc Secret khác.

### 15.2. Các mức containment

| Phạm vi | Ví dụ hành động có thể cân nhắc | Rủi ro/điều kiện |
| --- | --- | --- |
| Request/traffic | Chặn ingress/egress route, rate limit, disable endpoint | Ảnh hưởng availability; giữ flow evidence |
| Workload | Pause rollout, remove khỏi Service endpoints, scale/canary isolate | Không xóa Pod trước khi preserve; controller có thể recreate |
| Namespace | Apply quarantine NetworkPolicy/egress deny, hạn chế workload changes | NetworkPolicy cần CNI enforcement; tránh lock out IR |
| Identity | Revoke/rotate token/secret, disable compromised principal | Phải biết downstream dependencies và thứ tự rotation |
| Registry | Dừng promotion, block digest/tag, thu hồi push identity | Không garbage-collect image/layers cần điều tra |
| Node | Cordon, isolate network, preserve disk/memory, replace node sau forensic | Cordon không dừng Pod đang chạy; drain có thể phá evidence |
| Cluster/control plane | Restrict API access, protect admission/audit, escalate provider | Tác động rộng; chỉ IC/platform authority |

### 15.3. Kubernetes workload containment

Trước khi hành động, IC/platform owner xác định có thể:

- Remove workload khỏi traffic bằng service/ingress/gateway routing.
- Pause deployment rollout để ngăn bản mới lan rộng.
- Áp network isolation/quarantine namespace theo CNI support.
- Tạm dừng job/cron trigger để tránh chạy thêm instance.
- Restrict RBAC hoặc revoke credential đã bị lạm dụng.
- Cordon node nếu có dấu hiệu node compromise và kế hoạch evidence/evacuation.

Không coi `kubectl delete pod` là biện pháp containment mặc định. Deployment/DaemonSet/Job controller có thể tạo Pod mới, đồng thời xóa ephemeral evidence. `kubectl cordon` chỉ ngăn scheduling Pod mới vào node, không cô lập network và không dừng Pods đang chạy. Drain/reboot cần IC/platform decision và evidence plan.

### 15.4. NetworkPolicy quarantine

NetworkPolicy có thể giới hạn traffic Pod khi CNI hỗ trợ và policy được enforce. Một policy deny-all cho namespace có thể cắt cả DNS, logging, control channels và IR access; cần thiết kế allowlist cho forensic/management channels hoặc isolate ở network layer bên ngoài. Không apply policy tùy tiện lên production.

~~~yaml
# Mẫu minh họa cho namespace sandbox; cần xác nhận CNI support.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: quarantine-demo
  namespace: incident-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

Mẫu trên deny ingress/egress theo semantics NetworkPolicy khi CNI enforce. Nó không chặn traffic tới host/network paths ngoài model CNI và không tự bảo đảm mọi node traffic bị cô lập. Dùng chỉ trong sandbox.

### 15.5. Docker standalone containment

Trên host Docker được ủy quyền, có thể cần chặn traffic tại firewall/orchestrator hoặc remove container khỏi load balancer. Không dùng `docker rm -f` hoặc restart trước khi evidence được thu. `docker pause` đóng băng process nhưng có thể ảnh hưởng evidence/availability và không thay network isolation; chỉ forensic/IR lead quyết định.

### 15.6. Identity containment

Khi credential có thể bị lộ:

1. Xác định credential class: Kubernetes SA token, cloud federated token, database password, registry token, signing key, gMSA/AD credential.
2. Xác định principal, audience, expiry, scopes, resources và consumers.
3. Chọn thứ tự revoke/rotate để tránh outage và giữ audit attribution.
4. Thay secret trong source of truth/secret manager, cập nhật workloads theo change plan.
5. Xác minh credential cũ không còn được chấp nhận và các session/token downstream đã được revoke khi provider hỗ trợ.
6. Theo dõi mọi lần sử dụng sau thời điểm revoke.

Không chỉ xóa Kubernetes Secret nếu credential gốc vẫn active trong database/cloud/registry.

### 15.7. Registry/build containment

- Pause promotion hoặc quarantine digest theo khả năng registry.
- Disable/rotate compromised push credential/signing identity.
- Preserve image manifest/layers, logs và attestations.
- Verify các image cùng builder/repository/identity trong time window.
- Publish clean digest từ trusted pipeline sau khi root cause được xử lý.
- Không overwrite evidence tag hoặc xóa image độc hại trước khi copy/hash và approval.

## 16. Eradication: loại bỏ nguyên nhân và persistence

### 16.1. Không chỉ xóa container

Attacker có thể để lại persistence trong:

- Image/base image hoặc registry tag/manifest.
- Deployment/DaemonSet/Job/CronJob/sidecar/init container.
- RBAC Role/RoleBinding/ClusterRoleBinding/ServiceAccount.
- Secret, cloud IAM role, access key, gMSA/credentialSpec.
- PVC, object storage, database scheduled job hoặc application plugin.
- Node systemd/service/task, kubelet/container runtime config, host binaries.
- CI workflow, runner image, dependency mirror, signing identity.
- Admission webhook/policy exception, NetworkPolicy hoặc namespace labels.

### 16.2. Quy trình eradication

1. Chốt IOC, initial access hypothesis, affected identities và affected artifact digests.
2. Sửa nguồn gốc trong source/CI/base image/dependency hoặc ứng dụng.
3. Revoke/rotate toàn bộ credentials có khả năng lộ, gồm downstream tokens.
4. Loại bỏ unauthorized workloads, bindings, webhook/policy changes và persistence sau khi preserve evidence.
5. Rebuild node từ trusted image nếu node/host integrity không thể tin cậy.
6. Rebuild application image từ clean source/base/builders; không reuse writable layer.
7. Recreate affected workload từ immutable digest đã verify.
8. Quét các namespaces/clusters/registries khác dùng chung image, builder, credential hoặc identity.

### 16.3. Xử lý node compromise

Nếu có evidence kernel/runtime/host tampering, không mặc định “xóa Pod là sạch”. Node có thể cần isolate, forensic snapshot, rebuild/reimage từ trusted source và rejoin theo platform runbook. Kiểm kubelet credentials, node certificates, runtime sockets, host network, persistent volumes và neighboring Pods. Provider-managed control plane/worker nodes cần escalation đúng cloud/provider process.

### 16.4. Xử lý registry hoặc build compromise

- Kiểm signing identity, OIDC trust conditions, runner credentials, protected branches và pipeline permissions.
- Revoke signing keys/identities theo quy trình; phát hành trust policy/key mới và xử lý old signatures theo policy.
- Xác định mọi artifact được ký/push trong compromise window.
- Rebuild/re-sign từ trusted commit và isolated builders.
- Verify index/child digest, SBOM/provenance, base image digest và promotion path.
- Tìm image digest cũ trong mọi clusters/regions và lên kế hoạch redeploy.

### 16.5. Không phá chứng cứ để đạt trạng thái “sạch”

Giữ bản forensic của image, container layer, logs và node snapshot theo chain of custody. Bản clean được build ở pipeline riêng; không sửa tại chỗ image bị nghi ngờ rồi tiếp tục dùng. Ghi rõ artifact nào là evidence, artifact nào được phép chạy production.

## 17. Recovery: khôi phục dịch vụ có xác minh

### 17.1. Điều kiện trước khi đưa workload trở lại

- Root cause đã được xử lý hoặc có mitigation được IC/security owner chấp thuận.
- Image được build từ trusted source/base/builder và pin digest.
- Signature, provenance, SBOM và vulnerability scan được xác minh.
- Không còn unauthorized RBAC bindings, ServiceAccounts, Secrets, admission exceptions hoặc workloads.
- Credentials đã được rotate/revoke và downstream consumers xác nhận.
- Node/cluster integrity được xác minh; node không tin cậy đã được rebuild/rejoin đúng quy trình.
- NetworkPolicy/egress, Pod Security và runtime monitoring đã khôi phục ở chế độ enforce.
- Data integrity/backup/restore được xác nhận nếu có ảnh hưởng database/storage.

### 17.2. Rollout an toàn

1. Deploy canary trên một node pool/namespace đại diện, theo đúng OS/architecture.
2. Xác minh image digest/child digest và runtime identity.
3. Kiểm health, latency, error rate, business transactions và security telemetry.
4. Mở traffic dần theo rollback thresholds đã định.
5. Theo dõi IOC/alert cũ và hành vi mới trong observation window.
6. Mở rộng rollout sau khi owner/IC xác nhận.

### 17.3. Kiểm tra sau khôi phục

- Không có process/file/network anomalies chưa giải thích.
- API audit không còn các hành động trái phép; các quyền cần thiết hoạt động đúng.
- Secrets không bị đọc/assume-role trái phép sau rotation.
- Registry tag/digest/signature/provenance khớp release.
- Node security agents và logs có coverage.
- SLO và data integrity ở mức bình thường.
- Rollback artifact/digest và incident contacts sẵn sàng.

### 17.4. Không kết luận “clean” chỉ vì alert biến mất

Alert có thể mất khi Pod restart, node bị tắt hoặc agent bị vô hiệu. Chỉ đóng incident khi đã kiểm root cause, persistence, credential exposure, scope, remediation và telemetry. Nếu thiếu audit/EDR coverage, ghi residual uncertainty và owner cho follow-up.

## 18. Post-incident review và cải thiện kiểm soát

### 18.1. Không tìm người để đổ lỗi

Post-incident review tập trung vào điều kiện hệ thống khiến sự cố có thể xảy ra hoặc kéo dài: least privilege chưa đủ, thiếu logging, registry policy không immutable, CI credential quá rộng, node patch chậm, admission exceptions, runbook không rõ hoặc escalation bị trễ.

### 18.2. Các câu hỏi retrospective

1. Initial access vector là gì? Có evidence hay chỉ hypothesis?
2. Detection source nào phát hiện đầu tiên? Có bao lâu giữa initial access và detection?
3. Alert có đủ context để định danh Pod/node/image/identity không?
4. Có false negatives do thiếu runtime, audit, Windows/ARM coverage hoặc log retention không?
5. Ai quyết định severity và có escalation đúng thời hạn không?
6. Evidence nào bị mất khi restart/delete/rotate? Có thể chuẩn bị tốt hơn không?
7. Containment có giảm blast radius hay gây outage không cần thiết?
8. Credential nào đã bị lộ? Downstream dependencies nào bị bỏ sót?
9. Image/registry/build provenance có thể tin cậy không?
10. Có persistence trong RBAC, CI, node, registry, volumes hoặc cloud IAM không?
11. Recovery có xác minh digest, identity, data integrity và security controls không?
12. Action item nào có owner, deadline, success metric và kiểm chứng?

### 18.3. Metrics để cải thiện

| Metric | Ý nghĩa |
| --- | --- |
| MTTD | Thời gian từ initial malicious activity (ước tính có căn cứ) tới detection |
| MTTA | Thời gian từ alert tới responder acknowledgement |
| MTTC | Thời gian từ xác nhận tới containment hiệu quả |
| MTTR | Thời gian phục hồi dịch vụ và kiểm soát |
| Evidence completeness | Tỷ lệ incident có Pod UID, image digest, identity, timeline và audit refs |
| Coverage | Tỷ lệ node/workload/OS/arch có runtime and audit telemetry |
| Credential rotation completion | Tỷ lệ credentials liên quan đã revoke/rotate và downstream validated |
| Recurrence rate | Tỷ lệ incident tái diễn cùng root cause/control gap |

Định nghĩa start/stop time nhất quán; không dùng metric để thúc đẩy containment thiếu an toàn hoặc che incident.

## 19. Lab A — Phân loại tín hiệu từ log tổng hợp

### 19.1. Mục tiêu

Học viên phân biệt event, alert, suspected compromise và confirmed incident bằng log tổng hợp. Lab không truy cập cluster, registry hoặc hệ thống thật; không có payload hay credential.

### 19.2. Dataset giả định

~~~text
2026-12-01T10:00:00Z app=orders pod=orders-api-7f9 uid=POD-A event=container_started image=sha256:111... actor=deployment-controller
2026-12-01T10:03:12Z app=orders pod=orders-api-7f9 uid=POD-A event=process_exec process=/bin/sh parent=/app/server actor=unknown
2026-12-01T10:03:14Z app=orders pod=orders-api-7f9 uid=POD-A event=dns_query domain=telemetry.example.invalid actor=container
2026-12-01T10:03:18Z app=orders pod=orders-api-7f9 uid=POD-A event=egress bytes=8400000 destination=203.0.113.44
2026-12-01T10:04:01Z app=orders pod=orders-api-7f9 uid=POD-A event=audit user=system:serviceaccount:orders:orders-api verb=list resource=secrets response=200
2026-12-01T10:05:00Z app=orders pod=orders-api-7f9 uid=POD-A event=alert rule=unexpected_shell_and_egress severity=high
2026-12-01T10:07:00Z app=orders pod=orders-api-7f9 uid=POD-A event=change_record id=CHG-0000 status=unknown
2026-12-01T10:12:00Z app=orders pod=orders-api-7f9 uid=POD-A event=deployment_change image=sha256:222... actor=unknown
~~~

Các IP/domain và IDs là ví dụ dành riêng cho tài liệu. Domain `.invalid` và IP thuộc dải tài liệu `203.0.113.0/24`; không dùng làm IOC thật.

### 19.3. Nhiệm vụ

1. Phân biệt event nào bình thường, bất thường, alert và evidence có thể xác minh.
2. Nêu ba correlation keys cần dùng.
3. Xác định hành động API nào thành công dựa trên status trong log.
4. Giải thích vì sao chưa thể kết luận dữ liệu Secret đã bị exfiltrate chỉ từ `list secrets`.
5. Quyết định có kích hoạt suspected incident không và severity ban đầu.
6. Liệt kê evidence cần giữ trước khi Pod restart/recreate.
7. Nêu giả thuyết thay thế và evidence có thể bác bỏ giả thuyết compromise.

### 19.4. Hướng phân tích

Chuỗi shell bất thường → DNS/egress tăng → ServiceAccount list Secrets với response 200 → image digest thay đổi ngoài actor đã biết là **high confidence suspected compromise**. Cần kích hoạt IR theo tiêu chí tổ chức, tối thiểu SEV-2 trong ví dụ production, vì có process execution, successful API request và egress cùng một Pod UID/time window. Tuy nhiên, audit `list secrets` không chứng minh caller đọc được mọi Secret payload hoặc data đã rời cluster; cần audit detail, API semantics, logs và downstream data access.

### 19.5. PASS criteria

Học viên phân biệt rõ observation/hypothesis/decision, không khẳng định exfiltration khi chưa có evidence, kích hoạt escalation kịp thời và không xóa Pod để “dọn sạch”.

## 20. Lab B — Read-only triage trong Kubernetes sandbox

### 20.1. Mục tiêu

Tạo một phiếu triage dựa trên Pod metadata, events và logs trong namespace sandbox được cấp phép. Không đọc Secret data, không chạy exec, không thay đổi workload, không cordon/drain node.

### 20.2. Điều kiện

- Kubeconfig trỏ đúng sandbox; ghi rõ context/cluster.
- Namespace và Pod do giảng viên cung cấp.
- Quyền get/list/describe/logs theo phạm vi lab.
- Output được lưu trong thư mục lab/evidence được phân quyền, không commit vào repo.

### 20.3. Các lệnh chỉ đọc

~~~sh
kubectl config current-context
kubectl -n incident-lab get pods -o wide
kubectl -n incident-lab describe pod <pod-name>
kubectl -n incident-lab get pod <pod-name> -o json
kubectl -n incident-lab logs <pod-name> --all-containers --since=15m
kubectl -n incident-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n incident-lab get deployment -o wide
kubectl get nodes -o wide
~~~

`-o json`/`describe` có thể lộ annotations, env references và internal metadata. Chỉ lưu trường cần thiết, redact trước khi chia sẻ. Nếu quyền đọc node không được cấp, ghi node evidence `NOT AVAILABLE` và nhờ platform owner.

### 20.4. Phiếu triage

~~~text
LAB B — KUBERNETES READ-ONLY TRIAGE
Context / cluster:
Namespace:
Pod name / UID:
Container name / containerID:
Node:
ServiceAccount:
Image reference / imageID:
Restart count / last termination:
Recent events:
Relevant log time window:
Unexpected process/network indicators:
Deployment revision / change record:
Evidence IDs and redactions:
Initial classification:
Severity / activation decision:
Unknowns and owner:
~~~

### 20.5. Điều kiện PASS

Phiếu có đủ identity, Pod UID, node, image và timestamp; phân biệt `image` với `imageID`; không có Secret value/token; không thực hiện lệnh mutate/exec. Nếu một trường không đọc được, ghi `UNKNOWN` và owner.

## 21. Lab C — Docker host read-only evidence collection

### 21.1. Mục tiêu

Thực hành thu metadata container standalone từ một Docker sandbox. Lab không dừng/xóa container, không đọc host secrets, không cài agent và không tải image nghi ngờ.

### 21.2. Lệnh quan sát

~~~sh
docker context show
docker ps --no-trunc
docker inspect <container-id>
docker logs --timestamps --since 15m <container-id>
docker stats --no-stream <container-id>
docker diff <container-id>
docker image inspect <image-id>
docker network inspect <network-name>
~~~

Không chạy `docker exec` để tìm token/credential. Nếu `docker inspect` chứa environment secrets, không copy raw output vào ticket; tạo bản redacted. Không gọi `docker stop`, `docker rm`, prune hoặc restart.

### 21.3. Nhiệm vụ

1. Ghi container ID, image ID, image tag, command, user, mounts và networks cần thiết.
2. So process/config với baseline được giảng viên cung cấp.
3. Ghi các thay đổi filesystem do `docker diff` báo và nêu giới hạn của output.
4. Xác định thông tin nào có thể bị mất khi container bị xóa.
5. Tạo evidence manifest, hash bản export redacted và ghi collector/time/tool.

### 21.4. PASS criteria

Evidence được tối thiểu hóa, redacted, có hash và chain of custody. Học viên giải thích được `docker diff` không phải full memory/host forensic và không xóa container.

## 22. Lab D — Tabletop: nghi ServiceAccount/Secret bị lạm dụng

### 22.1. Bối cảnh

Namespace `payments` có workload `invoice-api` dùng ServiceAccount `invoice-reader`. Audit tổng hợp ghi nhận:

- Pod UID `POD-77` gọi `list secrets` trong namespace và nhận response 200.
- Cùng cửa sổ thời gian, Pod tạo process lạ và egress bytes tăng.
- RoleBinding `invoice-debug` được thêm ngoài GitOps pipeline.
- Ứng dụng bình thường chỉ cần `get configmaps` và truy cập database bằng credential do secret manager cấp.
- Chưa có bằng chứng payload Secret cụ thể đã bị đọc hoặc database bị truy cập.

### 22.2. Nhiệm vụ

1. Có cần kích hoạt incident không? Chọn severity ban đầu và giải thích.
2. Evidence nào cần giữ trước khi Pod restart?
3. Ai là IC, IR lead, platform owner, credential owner và data owner?
4. `list secrets` thành công chứng minh điều gì và không chứng minh điều gì?
5. Cần kiểm RoleBinding nào, actor nào tạo, workload templates nào bị sửa?
6. Containment nào giảm rủi ro mà giữ dịch vụ và evidence?
7. Credential nào cần rotate/revoke, theo thứ tự nào?
8. Làm sao xác minh sau containment và recovery?

### 22.3. Hướng xử lý tham khảo

Kích hoạt suspected/confirmed incident theo policy, severity thường SEV-2 vì có successful API access, process/egress anomaly và unauthorized binding. Preserve Pod UID/containerID/image, audit logs, binding object/resourceVersion, registry digest, network flow và application/data logs. IC phân công platform/security/identity/data owners.

Containment có thể gồm pause rollout, remove Pod khỏi traffic, isolate egress có kiểm soát, hạn chế RBAC binding bất thường và rotate credential có khả năng lộ sau khi xác định consumers. Không chỉ xóa Secret hoặc Pod; kiểm downstream database/cloud/registry sessions. Chỉ scale/recreate từ clean digest sau khi root cause/persistence được xử lý.

### 22.4. Rubric

| Tiêu chí | Điểm |
| --- | ---: |
| Kích hoạt và severity có căn cứ | 2 |
| Preserve evidence/chain of custody | 2 |
| Phân biệt API access với confirmed data exfiltration | 2 |
| Containment và credential rotation có owner | 2 |
| Recovery verification và follow-up | 2 |
| **Tổng** | **10** |

## 23. Lab E — Registry digest mismatch và image supply-chain incident

### 23.1. Bối cảnh

Production deployment được duyệt dùng index digest `sha256:INDEX-A`. Registry audit ghi push actor `unknown-ci` tạo tag cùng tên trỏ `sha256:INDEX-B`. Một phần Pods đã chạy `INDEX-B`; signature verification thất bại và child image digest chưa có trong SBOM catalog. Không có dữ liệu cho biết attacker đã thực thi payload.

### 23.2. Nhiệm vụ

1. Đây là incident hay chỉ vulnerability finding? Giải thích.
2. Ai phải được thông báo: registry, CI, security, platform, app owner?
3. Cần bảo toàn registry manifest bytes, push logs, signing/CI evidence nào?
4. Làm sao tìm tất cả workloads/clusters đang chạy `INDEX-B`?
5. Có nên xóa tag/image ngay không?
6. Containment và rollback target nên là tag hay immutable digest?
7. Cần verify lại signatures, child manifests, SBOM, provenance và base image thế nào?

### 23.3. Hướng xử lý

Đây là supply-chain incident nghiêm trọng vì production image identity thay đổi trái phép và image đã chạy, dù chưa có exploit evidence. Pause promotion/pull theo registry/platform runbook; bảo toàn digest/index/layers/audit events và xác định push credential/CI actor. Tìm Pod image references/imageIDs trên mọi clusters. Rollback về **approved immutable digest `INDEX-A`** sau khi xác minh artifact/registry integrity; không dùng tag mutable. Rebuild/re-sign từ trusted source nếu `INDEX-A` cũng bị ảnh hưởng.

### 23.4. PASS criteria

Học viên không xóa evidence, phân biệt registry integrity compromise với runtime exploit proof, xác định scope theo digest và đề xuất rollback/verify có owner.

## 24. Decision tree: khi nào gọi IR?

~~~mermaid
flowchart TD
  A["Nhận event/alert/finding"]
  B{"Có bằng chứng hành động trái phép thành công hoặc đang diễn ra?"}
  C{"Có tín hiệu high-impact: credential, data, host, control plane, registry/signing?"}
  D["Mở suspected/confirmed incident; báo IC/IR"]
  E["Triage có thời hạn; giữ evidence; kiểm scope"]
  F{"Có giải thích được bằng change/owner/baseline và evidence độc lập?"}
  G["Ghi kết luận benign/false positive; giữ record và cải thiện rule"]
  H["Escalate suspected incident; bảo toàn chứng cứ"]
  I["Phân severity, containment và response owners"]
  A --> B
  B -->|Có| D
  B -->|Chưa rõ| C
  B -->|Không| E
  C -->|Có| D
  C -->|Không| E
  E --> F
  F -->|Có| G
  F -->|Không hoặc thiếu evidence| H
  D --> I
  H --> I
~~~

Decision tree là hướng dẫn, không thay incident policy. Nếu nghi có data breach, node compromise hoặc credential misuse, escalation theo ngưỡng tổ chức ngay cả khi chưa đủ dữ liệu để đi hết nhánh.

## 25. Những ngộ nhận thường gặp khi ứng phó sự cố container

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Một alert là một incident.” | Alert là tín hiệu cần triage; incident cần ngưỡng xác định theo evidence/impact. |
| “Có CVE critical nghĩa đã bị xâm nhập.” | CVE là finding; cần exposure/exploit evidence để kết luận compromise. |
| “Không thấy alert nghĩa không bị compromise.” | Có thể thiếu runtime/audit/OS/arch coverage, log retention hoặc rule. |
| “Container chạy shell luôn là malware.” | Debug, init và maintenance có thể hợp lệ; cần identity, parent process, ticket và baseline. |
| “Image đã ký thì an toàn.” | Signature chứng minh digest/identity theo trust policy, không chứng minh không có CVE hoặc runtime abuse. |
| “Tag image đủ để nhận diện bản đang chạy.” | Tag mutable; cần root/child digest và runtime image identity. |
| “Pod name đủ để correlation.” | Pod có thể được recreate cùng tên; dùng Pod UID/containerID. |
| “Events là đủ để biết ai sửa RBAC.” | Events không thay Kubernetes audit logs. |
| “HTTP 403 chứng minh attacker không truy cập được.” | Chỉ chứng minh request cụ thể bị từ chối; có thể có identity/route khác. |
| “Audit ghi list Secrets là đã exfiltrate Secret values.” | Nó chứng minh API request/result; payload/data exfiltration cần evidence khác. |
| “Pod restart là remediation.” | Controller có thể tạo lại từ image/config bị compromise; restart còn làm mất volatile evidence. |
| “Xóa Pod sẽ xóa attacker.” | Persistence có thể nằm ở image, RBAC, volume, node, CI, registry hoặc cloud. |
| “Cordon node là cô lập node.” | Cordon chỉ ngăn scheduling mới; không dừng Pod hoặc chặn network. |
| “Drain là thao tác vô hại.” | Drain di chuyển/evict Pods và có thể làm mất evidence, gây outage. |
| “NetworkPolicy luôn chặn toàn bộ traffic.” | Enforcement tùy CNI; host/other network paths có thể ngoài model. |
| “Deny-all egress luôn là containment tốt nhất.” | Có thể cắt DNS, logging, control channel và IR access; cần plan. |
| “Chỉ rotate Kubernetes Secret là đủ.” | Credential gốc có thể vẫn active ở database, cloud, registry hoặc downstream session. |
| “Image clean đồng nghĩa node clean.” | Host kernel/OS/runtime có persistence và patch scope riêng. |
| “Node compromise có thể xử lý như Pod compromise.” | Host/runtime compromise ảnh hưởng nhiều workloads; cần node forensic/reimage. |
| “Một cluster bị ảnh hưởng thì không cần kiểm clusters khác.” | Shared builder, registry, credential, image và identity có thể mở rộng scope. |
| “Không có logs nghĩa không có hoạt động.” | Missing logs là coverage gap, không phải evidence phủ định. |
| “Lấy toàn bộ logs/Secrets sẽ giúp điều tra nhanh hơn.” | Over-collection làm tăng rủi ro lộ data; thu tối thiểu theo hypothesis. |
| “Có thể gửi raw kubeconfig/token vào ticket để IR dùng.” | Không; credential phải được bảo vệ/rotate, evidence cần redaction. |
| “Analyst nên tự chạy exec để xem trong container.” | Exec thay đổi trạng thái và có thể lộ secrets; ưu tiên telemetry/forensics được ủy quyền. |
| “Docker inspect output luôn an toàn để chia sẻ.” | Có thể chứa env values, mounts và labels nhạy cảm; cần redact. |
| “Docker diff là full forensic snapshot.” | Chỉ mô tả filesystem changes theo runtime; không capture memory/process/network đầy đủ. |
| “docker rm -f giúp dọn malware.” | Có thể phá evidence và không xóa persistence bên ngoài container. |
| “Registry tag có thể xóa ngay khi thấy digest lạ.” | Preserve manifest/layers/audit trước; quarantine theo runbook. |
| “Rebuild image mới là đủ.” | Cần sửa root cause, rotate credential, loại persistence và verify all consumers. |
| “Khi alert biến mất là incident đã đóng.” | Alert có thể biến mất do Pod/node/agent dừng; cần closure evidence. |
| “Severity chỉ phụ thuộc số lượng Pods.” | Data sensitivity, privilege, scope, persistence và business impact quan trọng hơn. |
| “Chỉ cần Security xử lý.” | Cần IC, platform, app, registry, cloud/identity, data, SRE và legal/privacy tùy impact. |
| “Containment và eradication là cùng một bước.” | Containment hạn chế tác động; eradication loại nguyên nhân/persistence. |
| “Cứ hạ severity khi không thấy thêm event.” | Cần evidence chứng minh scope/impact và quyết định của IC/IR lead. |
| “Một false positive không cần ghi lại.” | Ghi rationale và cải thiện rule/baseline để tránh alert fatigue. |

## 26. Ba mươi lăm câu hỏi ôn tập và gợi ý trả lời

**1. Event, alert và incident khác nhau thế nào?**  
Event là dữ kiện được ghi nhận; alert là tín hiệu cần triage; incident là sự kiện an ninh đạt ngưỡng xác định theo evidence/impact.

**2. Security finding có luôn là incident không?**  
Không. CVE, root container hoặc thiếu scan coverage có thể là finding/control gap mà chưa có bằng chứng bị khai thác.

**3. Khi nào phải kích hoạt IR ngay?**  
Khi có evidence code trái phép đang chạy, credential misuse, data exfiltration, host/control-plane compromise, image trái phép đã deploy hoặc persistence/active exploit.

**4. Một shell process trong container chứng minh điều gì?**  
Chỉ chứng minh process tồn tại nếu telemetry đáng tin; cần xác định parent, actor, command, image, ticket và network để phân loại.

**5. Vì sao phải correlate bằng Pod UID?**  
Pod name có thể được reuse; UID/containerID xác định instance cụ thể và nối log chính xác hơn.

**6. Dấu hiệu image bị thay trái phép gồm gì?**  
Digest lệch release, push actor lạ, signature invalid, provenance/SBOM subject mismatch hoặc image đã chạy không có build record.

**7. `list secrets` thành công chứng minh gì?**  
API request được authorize thành công theo audit result; không tự chứng minh payload Secret đã được dùng/exfiltrate.

**8. Vì sao Events không thay audit logs?**  
Events chủ yếu phản ánh lifecycle/scheduling và có retention hạn chế; audit logs ghi identity/verb/resource/result nếu policy được cấu hình.

**9. Dấu hiệu node compromise khác Pod compromise ra sao?**  
Node compromise có thể ảnh hưởng nhiều Pods và host runtime/kernel; cần điều tra host và node identity.

**10. SEV-1 nên áp khi nào?**  
Active compromise diện rộng, host/control-plane compromise, data exfiltration nghiêm trọng, ransomware/destructive hoặc nhiều tenant/region.

**11. Nếu blast radius chưa rõ, severity nên làm gì?**  
Tạm đánh giá theo kịch bản high-impact hợp lý trong evidence hiện có và cập nhật khi scope được xác minh.

**12. Ai là Incident Commander?**  
Người chịu trách nhiệm điều phối, severity, phân công, quyết định containment trade-offs và đóng incident.

**13. Vì sao phải ghi timeline UTC?**  
Để correlate logs nhiều nguồn/timezone; vẫn lưu original source timestamp và offset.

**14. Chain of custody cần những gì?**  
Evidence ID, source, collector, time, method/tool, scope, hash, storage, access/transfer và redaction.

**15. Hash SHA-256 chứng minh điều gì?**  
Tính toàn vẹn file kể từ khi hash; không chứng minh source/content ban đầu trung thực.

**16. Vì sao không xóa Pod ngay?**  
Có thể mất process state, container ID, ephemeral filesystem và evidence; controller còn có thể recreate từ image bị compromise.

**17. Cordon node có cô lập network không?**  
Không. Cordon chỉ ngăn scheduler đặt Pod mới; Pod đang chạy và network vẫn hoạt động.

**18. NetworkPolicy deny-all có đủ cho containment không?**  
Không luôn. CNI phải enforce; cần giữ DNS/logging/IR channels và xem host/other network paths.

**19. Containment khác eradication thế nào?**  
Containment giảm spread/tác động; eradication loại initial cause, unauthorized resources và persistence.

**20. Recovery nên dùng tag hay digest?**  
Dùng immutable approved digest; tag chỉ là alias có thể thay đổi.

**21. Khi nào cần rotate credential?**  
Khi có evidence hoặc reasonable risk credential bị lộ/lạm dụng; xác định credential class, consumers, downstream sessions và thứ tự rotation.

**22. Xóa Kubernetes Secret có thu hồi database password không?**  
Không nếu database credential gốc vẫn active; rotate/revoke ở source of truth và downstream provider.

**23. Một registry signature invalid phải xử lý thế nào?**  
Dừng promotion/deploy theo policy, preserve registry evidence, xác minh signer/digest/provenance và tìm consumers.

**24. Vì sao cần kiểm nhiều clusters?**  
Shared builder, registry, credentials, image và identity có thể làm incident lan rộng.

**25. Docker inspect có thể làm lộ gì?**  
Environment variables, mount paths, labels, commands và secrets nếu cấu hình sai.

**26. `docker diff` có giới hạn gì?**  
Nó không phải memory dump/full host forensic; chỉ báo thay đổi filesystem layer mà runtime quan sát được.

**27. Vì sao không chạy `docker exec` trong lab?**  
Exec thay đổi runtime state và có thể expose secrets; metadata/logs/approved forensic process đủ cho bài học.

**28. Thiếu audit logs có nghĩa không có compromise?**  
Không. Đây là evidence gap; phải ghi uncertainty và bổ sung logging/retention.

**29. Alert biến mất sau Pod restart có nghĩa gì?**  
Có thể process không còn, nhưng nguyên nhân/persistence/credential exposure vẫn có thể tồn tại.

**30. Khi nào cần legal/privacy/compliance?**  
Khi có khả năng data breach, personal/regulated data, customer impact, contractual hoặc notification obligations.

**31. Có thể kết luận data exfiltration chỉ từ egress bytes tăng không?**  
Không. Cần destination, protocol, payload/data audit hoặc evidence khác để xác định dữ liệu nào rời hệ thống.

**32. Vì sao phải giữ registry manifest/layers trước khi quarantine/delete?**  
Để phân tích artifact, hash, provenance, child digest và chain of custody; garbage collection có thể phá evidence.

**33. Một image clean có đủ để khôi phục node compromised không?**  
Không. Node host/runtime cần forensic, rebuild/reimage và xác minh node identity/integrity.

**34. Incident closure cần gì?**  
Root cause, scope, persistence, credentials, remediation, recovery tests, monitoring, residual risks và owner/action items.

**35. False positive cần được ghi lại không?**  
Có. Lưu rationale/evidence và cải thiện rule/baseline để giảm alert fatigue mà không tạo blind spot.

## 27. Checklist production: từ phát hiện tới đóng incident

### 27.1. Detection và activation

- [ ] Alert/event có source, rule ID, severity, timestamp và raw evidence reference.
- [ ] Xác định cluster/environment, namespace, workload, Pod UID, container ID và node.
- [ ] Xác định image repository, index/child digest, imageID và release revision.
- [ ] Xác định ServiceAccount, Kubernetes username/groups, cloud principal và actor.
- [ ] Kiểm request result/status: allowed/denied, success/failure, object/action.
- [ ] Correlate process, filesystem, DNS/egress, audit, registry và CI events.
- [ ] Kiểm change ticket, maintenance window, deployment revision và owner.
- [ ] Đánh giá data sensitivity, privilege, scope, persistence, exploitability và business impact.
- [ ] Chọn event/finding/suspected/confirmed incident và ghi rationale.
- [ ] Kích hoạt IC/IR theo ngưỡng; không chờ toàn bộ attack chain nếu có high-impact evidence.
- [ ] Gán severity và on-call/response owners; ghi thời điểm acknowledgement.

### 27.2. Evidence và triage

- [ ] Pod UID/containerID/node/image identity được ghi; không chỉ dựa Pod name/tag.
- [ ] Logs, events, audit, registry, CI, network, EDR và app/data evidence có time window rõ.
- [ ] UTC timeline lưu source timezone/offset.
- [ ] Evidence ID, collector, method/tool version, scope và source được ghi.
- [ ] Hash SHA-256 hoặc integrity method được ghi cho evidence exports.
- [ ] Evidence store có encryption, access control, immutable/retention policy.
- [ ] Secrets/token/private key/customer payload đã được redact hoặc không thu thập.
- [ ] Bản gốc không bị sửa; redacted copy có mapping/approval.
- [ ] Missing telemetry/audit coverage được ghi là evidence gap.
- [ ] Observation, hypothesis và decision được phân biệt.
- [ ] Có evidence hỗ trợ và evidence phản bác giả thuyết compromise.

### 27.3. Containment và eradication

- [ ] IC/platform owner phê duyệt containment scope và availability trade-off.
- [ ] Evidence volatile được giữ nếu không làm chậm containment khẩn cấp.
- [ ] Traffic/ingress/egress được giới hạn theo network/CNI capability đã xác minh.
- [ ] Rollout/job/Pod recreation được kiểm soát để không tái phát từ image/config bị compromise.
- [ ] Không xóa Pod/container/image/layers/logs trước khi preserve và approval.
- [ ] Cordon/drain/reboot chỉ được dùng theo node incident plan.
- [ ] Credential class, owner, consumers và downstream sessions được inventory.
- [ ] Token/Secret/registry/signing/cloud credentials có nguy cơ lộ được revoke/rotate.
- [ ] RBAC, ServiceAccount, admission, webhook, NetworkPolicy và workload persistence được kiểm.
- [ ] Registry digest, build identity, CI workflow và base image được kiểm.
- [ ] Node/runtime/host integrity được đánh giá; node không tin cậy được rebuild theo runbook.
- [ ] Các clusters/workloads dùng chung image, builder, credential hoặc identity được scope.

### 27.4. Recovery và closure

- [ ] Root cause đã được sửa hoặc mitigation có owner/expiry được chấp thuận.
- [ ] Clean image được rebuild từ trusted source/base/builder và pin immutable digest.
- [ ] Signature, provenance, SBOM và scan đúng subject digest được verify.
- [ ] SecurityContext, RBAC, NetworkPolicy, admission và runtime agent đã được khôi phục.
- [ ] Node/cluster integrity và patch status được xác minh.
- [ ] Canary theo workload/platform/region đã pass functional/security tests.
- [ ] Data integrity/backup/restore và downstream credentials đã được xác nhận.
- [ ] Alert/IOC cũ và telemetry mới được theo dõi trong observation window.
- [ ] Rollback target là digest/manifest đã duyệt; có owner và threshold.
- [ ] Customer/legal/privacy/compliance notifications được đánh giá bởi người có thẩm quyền.
- [ ] Timeline, evidence manifest, decisions và unresolved unknowns được hoàn thiện.
- [ ] Post-incident review có action items, owner, deadline và success metric.
- [ ] IC/IR lead phê duyệt đóng incident; residual risk có owner.

### 27.5. Mẫu incident record

~~~text
CONTAINER SECURITY INCIDENT RECORD
Incident ID:
Status: OPEN / CONTAINED / RECOVERING / CLOSED
Severity: SEV-1 / SEV-2 / SEV-3 / SEV-4
IC / IR lead / Scribe:
Opened at (UTC):
Detected at (UTC):
Environment / cluster / region:
Affected namespaces / tenants:

INITIAL SIGNAL
Alert IDs / sources:
Observation:
Hypothesis:
Evidence confidence:
Trigger criterion:

IDENTITY AND ARTIFACT
Pod UID / container ID / node:
Workload/controller:
ServiceAccount / user / groups:
Cloud principal / registry actor:
Image repository / tag:
Index digest / child digest / imageID:
Build / Git / CI run:

IMPACT
Availability:
Integrity:
Confidentiality / data classes:
Credential exposure:
Affected customers / tenants:
Scope known / unknown:

EVIDENCE
Evidence IDs:
Timeline reference:
Hash / evidence store:
Redactions:
Missing telemetry:

RESPONSE
Containment decisions / approvers:
Credential rotation/revocation:
Eradication actions:
Recovery digest / canary:
Monitoring / validation:
Communications:

OUTCOME
Root cause:
Persistence checked:
Residual risk / unknown:
Post-incident actions / owners / deadlines:
Closure approver / timestamp:
~~~

Không đưa Secret values, raw tokens, private keys, kubeconfig hoặc dữ liệu cá nhân vào mẫu. Dùng evidence reference được phân quyền.

### 27.6. Tiêu chí PASS/FAIL/UNKNOWN

- **PASS:** trigger được đánh giá, evidence/identity/scope rõ, containment/eradication/recovery được kiểm, không còn persistence chưa giải thích và closure được phê duyệt.
- **FAIL:** có compromise chưa được containment, credential còn active, image/host không đáng tin, policy bị bypass hoặc remediation chưa hoàn tất.
- **UNKNOWN:** thiếu audit, runtime visibility, image digest, identity, data-access evidence hoặc node forensic. Ghi rõ owner/deadline và residual risk; không tuyên bố “không có impact” khi không có telemetry.

## 28. Tài liệu tham khảo chính thức

Các nguồn dưới đây hỗ trợ xây dựng quy trình. Tổ chức cần đối chiếu phiên bản Kubernetes/runtime/cloud và policy nội bộ trước khi dùng làm runbook production.

| Nguồn | Nội dung |
| --- | --- |
| [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final) | Incident response gắn với cybersecurity risk management, chuẩn bị, phát hiện, phản ứng và cải thiện |
| [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) | Audit policy, audit event stages, backend và log evidence |
| [Kubernetes Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) | Hardening control plane, nodes, workloads và policies |
| [Kubernetes RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) | Least privilege, workload creation và privilege escalation risks |
| [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) | Baseline/Restricted policy cho Pod configurations |
| [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) | Ingress/egress policy semantics và CNI enforcement considerations |
| [Kubernetes Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) | Workload API identities và token handling |
| [Docker Engine Security](https://docs.docker.com/engine/security/) | Docker daemon, namespaces, capabilities và host trust |
| [Docker Engine Protect Access](https://docs.docker.com/engine/security/protect-access/) | Bảo vệ Docker daemon remote access và TLS |
| [Falco Documentation](https://falco.org/docs/) | Runtime detection rules, event sources và alerting |
| [OCI Image Specification](https://github.com/opencontainers/image-spec) | Image manifests/config/digests dùng làm evidence identity |
| [CISA Incident Response Resources](https://www.cisa.gov/topics/cyber-threats-and-advisories/incident-response) | Hướng dẫn phối hợp, reporting và incident handling |

### 28.1. Cần tùy chỉnh theo môi trường

- Kubernetes audit backend/policy, retention, redaction và control-plane managed service.
- Container runtime: containerd, CRI-O, Docker Engine và node OS.
- Runtime detection: Falco/eBPF/EDR/vendor sensor, rule tuning và data coverage.
- CNI enforcement và khả năng isolate egress/namespace/node.
- Registry signature/attestation/referrer support và artifact immutability.
- Cloud IAM/workload identity/secret manager và token revocation semantics.
- Windows HostProcess/Windows node Event Logs/EDR nếu cluster mixed OS.
- Legal/privacy/customer notification obligations theo jurisdiction/contract.

### 28.2. Lưu ý khi áp dụng

Tài liệu công khai mô tả cơ chế kỹ thuật; severity, SLA, escalation contacts, evidence retention và authority phải được tổ chức phê duyệt. Không copy lệnh containment vào production mà không xác định scope, dependencies, rollback và người phê duyệt.

## 29. Kết luận: kích hoạt theo bằng chứng và tác động

Dấu hiệu container bị xâm nhập có thể xuất hiện ở nhiều lớp: image/build/registry, process/filesystem/network trong container, Kubernetes API/RBAC/ServiceAccount, node/kernel/runtime, cloud identity và dữ liệu. Một alert đơn lẻ thường cần triage; nhưng process trái phép kết hợp egress bất thường, API access thành công, digest thay đổi ngoài pipeline, host-level signals hoặc data access trái phép là lý do để nâng mức và gọi IR theo ngưỡng tổ chức. CVE hoặc policy violation chưa có exploit evidence cần được xử lý nghiêm túc, nhưng không tự động chứng minh đã compromise.

Khi kích hoạt incident, xác định đúng identity, Pod UID/container ID, node, image digest, action result, data sensitivity và blast radius. Bảo toàn evidence, đồng bộ UTC timeline, ghi chain of custody, hash bản export và tránh lưu token/Secret values. Containment cần giảm tác động nhưng giữ khả năng điều tra; eradication phải xử lý cả image, RBAC, credentials, volumes, node, registry và CI persistence; recovery chỉ dùng artifact/node đã xác minh, canary và theo dõi telemetry.

Trong **DEVSECOPS_CONTAINER_SECURITY**, incident response nối liền build, phân phối và runtime. Image ký không thay giám sát process; scan không thay audit; NetworkPolicy không thay identity controls; xóa Pod không thay eradication. Hãy duy trì inventory, logs, contact tree, break-glass governance và diễn tập các kịch bản container/registry/node. Mọi quyết định cần có owner, evidence, thời điểm và rollback.

Mục tiêu là **phát hiện đủ sớm, kích hoạt đúng lúc, giữ được chứng cứ, giới hạn blast radius và khôi phục từ trạng thái tin cậy**. Nếu thiếu dữ liệu, ghi rõ UNKNOWN và giao owner bổ sung; không biến sự im lặng của hệ thống giám sát thành bằng chứng rằng không có sự cố.
