# Xác định phần việc thuộc bảo mật container và bảo mật hạ tầng

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Ranh giới Kubernetes  
> **Trọng tâm:** Phân định và phối hợp trách nhiệm bảo vệ **image, ứng dụng, container đang chạy, Pod, Kubernetes cluster, node, mạng, lưu trữ, định danh và cloud**. Xác định rõ **ai cấu hình, ai thực thi, ai xác minh và ai ứng phó** đối với mỗi rủi ro.

## 1. Mục tiêu học tập và tình huống mở đầu

Sau bài học, người học có thể:

1. Phân biệt **container security**, **workload security**, **Kubernetes platform security**, **host/infrastructure security** và **cloud provider responsibility** mà không tạo ranh giới giả tạo.
2. Chỉ ra vị trí của một kiểm soát trong chuỗi **source → build → registry → admission → kubelet/CRI → runtime/kernel → network/storage/cloud**.
3. Lập bảng phân công **RACI** cho nhóm ứng dụng, platform/SRE, Security/IAM và nhà cung cấp dịch vụ.
4. Giải thích vì sao cùng một rủi ro có thể cần **nhiều chủ sở hữu**: người khai báo Pod policy khác người bảo đảm CNI, admission hoặc runtime thực thi chính sách.
5. Phân loại sự cố image có CVE, Pod privileged, rò Kubernetes ServiceAccount token, metadata credential, lỗi CNI/CSI, node kernel CVE và runtime socket bị lộ.
6. Kiểm tra cấu hình và **hiệu lực thực tế** bằng các bước an toàn, phân quyền, không dùng quyền node-root khi không cần.
7. Thiết kế quy trình xử lý ngoại lệ, vận hành, đo kiểm, nâng cấp và ứng phó sự cố xuyên các lớp.

**Tình huống:** Một Pod trong namespace `payments` chạy bằng image đã quét CVE và ký, nhưng Deployment cho phép `hostPath` vào một thư mục node có quyền ghi. Ngày hôm sau, nhóm phát hiện file host bị sửa. Developer nói: “Đây là lỗi hạ tầng vì file nằm trên node.” Platform nói: “Ứng dụng đã yêu cầu mount, nên là lỗi container.” Security chỉ ra admission policy chưa chặn `hostPath` trong namespace production.

Không bên nào có thể kết luận chỉ từ vị trí file: Developer sở hữu **nhu cầu mount và manifest**, Platform sở hữu **node/runtime và thực thi admission**, Security sở hữu **ngưỡng rủi ro và kiểm soát**, còn đội vận hành dữ liệu chịu trách nhiệm **khôi phục trạng thái host** theo runbook. Sự cố minh họa lý do cần phân công theo **hành động có thể kiểm soát và bằng chứng**, không theo nhãn “container” hay “infrastructure” đơn giản.

Trong phạm vi `DEVSECOPS_CONTAINER_SECURITY`, bài học kết nối thiết kế image, scanning, SBOM, registry, Linux privilege, secrets, Pod policy, runtime monitoring và incident response thành một mô hình trách nhiệm có thể vận hành.

## 2. Định nghĩa ranh giới: không phải hai chiếc hộp tách biệt

### 2.1. Container security thường bao gồm những gì?

**Bảo mật container** là các biện pháp bảo vệ artifact và workload được đóng gói/chạy dưới dạng container:

- **Source/build:** dependency, base image, multi-stage build, secrets trong pipeline, reproducibility, provenance.
- **Artifact:** scan vulnerabilities, SBOM, chữ ký, digest, registry IAM, tag immutability, retention.
- **Workload runtime:** user/group non-root, capability, seccomp profile được yêu cầu, read-only root filesystem, secrets mount, health/readiness và network egress needs.
- **Deployment:** image pin theo digest, PodSpec securityContext, RuntimeClass, volumeMounts, ServiceAccount và admission expectations.
- **Giám sát hành vi:** phát hiện process bất thường, privilege escalation attempt, unauthorized network/file access.

Nhóm ứng dụng thường **định nghĩa nhu cầu và chịu trách nhiệm sản phẩm**. Nhưng quyền thực thi seccomp, kernel isolation, CNI policy hay lưu trữ secrets phụ thuộc hạ tầng; vì vậy công việc bảo mật container phải được kiểm chứng **cùng Platform và Security**.

### 2.2. Infrastructure/Kubernetes platform security gồm những gì?

**Bảo mật hạ tầng** tập trung vào nền tảng thực thi và ranh giới dùng chung:

- Kubernetes control plane và API authentication/authorization/audit.
- Cluster/node bootstrap, kubelet, CRI/containerd/CRI-O, OCI runtime, kernel, OS patching.
- Network infrastructure, CNI enforcement, firewall, egress gateway, cloud IMDS restrictions.
- CSI/storage backend, KMS, encryption, backup/restore và host filesystem integrity.
- Node pools, isolation between tenants, Pod Security Admission settings, policy controllers.
- Runtime socket, node credentials, privileged agents và hostPath exceptions.
- IAM/cloud roles, trust boundaries giữa tenant/project/account và cluster access.
- Log collection, SIEM plumbing, SLO/availability, capacity, upgrades, disaster recovery.

Trong managed Kubernetes, một phần do **nhà cung cấp** vận hành; phạm vi còn lại thuộc nhóm sở hữu cluster. Không đồng nhất managed control plane với việc mọi cấu hình node/Pod được nhà cung cấp bảo vệ thay bạn.

### 2.3. Cách phân định hiệu quả hơn câu hỏi “nằm ở đâu?”

Hỏi theo bốn trục:

| Câu hỏi | Ví dụ |
|---|---|
| **Ai khai báo/thiết kế?** | Developer chọn `runAsNonRoot: true` và image digest |
| **Ai thực thi ở tầng kỹ thuật?** | Kubelet/CRI/OCI runtime/kernel thực thi UID và capabilities |
| **Ai bảo vệ nền tảng thực thi?** | Platform vá kernel, runtime và cấu hình node/policy |
| **Ai xác minh và chịu trách nhiệm khi fail?** | CI kiểm image/manifest; Platform test runtime; Security rà policy; incident commander điều phối |

**Ranh giới quản trị** và **ranh giới thực thi kỹ thuật** không giống nhau. Một field trong YAML có thể thuộc nhóm ứng dụng khai báo nhưng do hệ thống node thực thi; policy bảo mật và kiểm chứng thường cần nhiều nhóm.

## 3. Sơ đồ nhiều lớp và đường đi của một image

```mermaid
flowchart TD
    A["Source / developer: code, dependencies"] --> B["CI build: image, SBOM, provenance"]
    B --> C["Registry: digest, signing, access control"]
    C --> D["Kubernetes API / admission policy"]
    D --> E["Scheduler / kubelet"]
    E --> F["CRI: containerd hoặc CRI-O"]
    F --> G["OCI runtime: runc/crun"]
    G --> H["Linux kernel: namespace, cgroup, LSM"]
    E --> N["CNI / network datapath"]
    E --> S["CSI / volume node driver"]
    H --> W["Workload process"]
    N --> W
    S --> W
    W --> O["Runtime logs, audit, detections"]
    O --> P["Incident response / remediation"]
```

### 3.1. Điểm giao giữa các lớp

| Điểm giao | Nhóm app/release chịu phần gì? | Nhóm platform/security chịu phần gì? |
|---|---|---|
| **Image → registry** | Build sạch, scan, ký, chọn digest, không commit secrets | Registry IAM, trust roots, replication, retention, scanning policy |
| **Registry → admission** | Publish artifact đủ bằng chứng, khai báo đúng image | Admission verify chữ ký/issuer và enforce policy; theo dõi fail-open |
| **PodSpec → kubelet** | Chỉ yêu cầu quyền tối thiểu, probes/resources phù hợp | Node/kubelet và validation admission thực sự áp |
| **CRI → kernel** | Không dựa vào root/privileged, kiểm thử app | Vá CRI/OCI runtime/kernel, seccomp/LSM baseline, runtime socket |
| **Pod → network** | Xác định egress/ingress nghiệp vụ, không mở toàn Internet | CNI, firewall, DNS, NetworkPolicy enforcement, cloud metadata |
| **Pod → volume** | Chỉ dùng đường dẫn/mode cần thiết, dữ liệu nhạy cảm hợp lý | CSI, ACL, encryption, snapshots, hostPath restrictions |
| **Pod → IAM** | Nhu cầu API cloud/K8s cụ thể, lựa chọn ServiceAccount | Workload identity federation, RBAC/IAM least privilege, secrets/KMS |
| **Alerts → incident** | App logs, reproduction và fix | Runtime/node/cloud evidence, cô lập nền tảng, forensic, policy improvement |

### 3.2. Ví dụ một image được ký nhưng Pod vẫn không an toàn

Image `payments/api@sha256:<digest-hop-le>` đã có chữ ký khớp signer identity và qua CVE gate, nhưng manifest:

```yaml
# MINH HỌA RỦI RO - KHÔNG TRIỂN KHAI
apiVersion: v1
kind: Pod
metadata:
  name: payments-unsafe
spec:
  containers:
    - name: api
      image: registry.example.invalid/payments/api@sha256:<digest-hop-le>
      securityContext:
        privileged: true
      volumeMounts:
        - name: host
          mountPath: /host
  volumes:
    - name: host
      hostPath:
        path: /
        type: Directory
```

Đây là cấu hình **nguy hiểm**: `privileged` và mount root filesystem của host làm mất nhiều lớp cách ly. Chữ ký kiểm soát **nguồn gốc artifact**, không làm vô hiệu các quyền mà Deployment cấp tại runtime.

Ai phải sửa? Developer loại bỏ quyền không cần thiết; Platform chặn privileged/hostPath bằng Pod Security Admission và policy; Security quản lý ngoại lệ và kiểm thử. **Không đem manifest này áp lên cluster thật.**

## 4. Ma trận trách nhiệm theo chu kỳ DevSecOps

### 4.1. Quy tắc RACI

- **R — Responsible:** thực hiện công việc hoặc vận hành kiểm soát.
- **A — Accountable:** người/nhóm chịu trách nhiệm quyết định cuối, lý tưởng một owner rõ cho mỗi nhiệm vụ.
- **C — Consulted:** cần được tham vấn.
- **I — Informed:** nhận thông tin về quyết định/kết quả.

Không dùng “mọi nhóm đều A”: khi có sự cố, không biết ai có quyền quyết định. RACI dưới đây là **mẫu giả định cho một tổ chức**; cần sửa theo cấu trúc và mô hình managed/self-managed thật, không coi là phân công mặc định của Kubernetes.

### 4.2. Bảng phân công tham khảo

| Hoạt động | App/Release | Platform/SRE | Security/IAM | Cloud/Managed |
|---|---|---|---|---|
| Sửa CVE trong thư viện ứng dụng | **A/R** | I | C | I |
| Cập nhật base image và rebuild app | **A/R** | C (image baseline) | C | I |
| Thay đổi CVE/SBOM gate tại CI | R | C | **A** | I |
| Chữ ký image/provenance release | **A/R** | R (tích hợp) | C | I |
| Registry IAM, retention, trust root | C | **A/R** | R (chính sách) | R/C tùy managed |
| PodSpec securityContext, probes | **A/R** | C | C | I |
| Pod Security Admission/policy controller | C | **A/R** | R (baseline) | I |
| Kubelet, CRI/containerd/CRI-O và node OS patch | I | **A/R** | C | R nếu provider quản lý node |
| Kernel CVE trên self-managed nodes | I | **A/R** | C | I |
| NetworkPolicy ứng dụng cần luồng nào | **A/R** | R (review) | C | I |
| CNI/egress datapath thực thi | C | **A/R** | C | R/C nếu managed |
| IAM role cho Pod và trust mapping | R (nhu cầu) | R (integration) | **A/R** | R/C (dịch vụ IAM) |
| PVC/CSI, KMS, backup hạ tầng | C (RPO/RTO dữ liệu) | **A/R** | C | R nếu managed |
| Secrets trong code/build | **A/R** | R (secret store) | C | I |
| Audit/telemetry nền tảng và retention | R (app logs) | **A/R** | R (detection policy) | C |
| Incident triage xuyên lớp | R | R | **A** (IR coordination) | C theo phạm vi |

**Phân biệt “A” của hạ tầng với “A” của dữ liệu/ứng dụng:** Platform có thể accountable cho backup service, nhưng owner dữ liệu vẫn chịu trách nhiệm xác định RPO/RTO và tính đúng đắn của phục hồi dữ liệu nghiệp vụ. Hợp đồng RACI nên chia nhỏ nhiệm vụ khi trách nhiệm không thể gộp một dòng.

### 4.3. Bảng không áp đặt quyền vượt nhiệm vụ

RACI không có nghĩa developer có quyền root node hoặc nhóm Security tự sửa Deployment production mà không thông qua change management. Với mỗi hoạt động, phải chỉ rõ **quyền cần thiết, quy trình duyệt, nơi lưu bằng chứng và kênh escalation**.

## 5. Biên giới trách nhiệm về image và chuỗi cung ứng

### 5.1. Những việc chủ yếu thuộc app/release

- Chọn base image có hỗ trợ cập nhật bảo mật, pin digest khi phù hợp.
- Thiết kế Dockerfile giảm package/tool dư thừa, không chứa token/private key.
- Giám sát dependencies, cập nhật khi có lỗ hổng và rebuild image.
- Tạo SBOM/provenance theo quy trình, ký artifact và dùng tag/digest đúng chính sách.
- Khai báo UID/GID, entrypoint, port, filesystem write paths và probes phù hợp.
- Bảo đảm CI job không có quyền publish image production trừ workflow được duyệt.

### 5.2. Những việc hạ tầng và Security phải cung cấp

- Private registry/managed registry được patch, IAM đúng và audit.
- Tính sẵn sàng của scanner/signer/attestation service, storage và mirror.
- Policy xác minh image digest/signature/certificate identity/OIDC issuer, liên kết với release.
- Quarantine/denylist và thu hồi signing key/workflow identity khi bị lộ.
- Hệ thống thu log, cảnh báo hành vi bất thường, kiểm soát admission enforce.

**Không giao toàn bộ việc ký image cho “registry”**. Registry lưu và phân phối artifact, nhưng publisher tạo chữ ký; verifier/admission/CI ra quyết định chấp nhận theo policy. Chữ ký hợp lệ không bảo đảm image không có CVE hoặc không có đường mount nguy hiểm.

### 5.3. Ví dụ triage CVE

Một scanner báo CVE trên thư viện Linux trong image runtime:

1. **App owner** xác định image/digest, thành phần có được dùng không, ảnh hưởng và phương án rebuild; không cố sửa host kernel để vá package trong image.
2. **Platform** kiểm tra golden base image, dependency và môi trường registry/CI; có thể cung cấp image baseline mới.
3. **Security** đánh giá severity, exploitability và deadline, tạo exception có thời hạn nếu có căn cứ.
4. **Release** build/scan/ký image mới, rollout theo digest, kiểm tra Pod imageID.
5. **Platform/Security** xác minh gate và không để image cũ tái xuất hiện trong admission/registry policy.

Ngược lại, nếu CVE nằm trong **kernel host hoặc container runtime**, việc chỉ rebuild image ứng dụng **không vá host**; Platform/vendor phải xử lý node patch/reprovision có kiểm soát.

## 6. Phân định ở runtime: PodSpec so với node/kernel

### 6.1. Phân tách khai báo và thực thi

| Kiểm soát | Được khai báo ở đâu? | Do đâu thực thi? | Cần ai xác minh? |
|---|---|---|---|
| `runAsUser/runAsGroup` | Pod/container securityContext | Kubelet/CRI/OCI runtime/kernel | App kiểm thử process; Platform kiểm baseline |
| `runAsNonRoot` | Pod/container securityContext | Kubelet/runtime theo khả năng xác định user | App + Platform/admission |
| `allowPrivilegeEscalation: false` | Container securityContext | Runtime/kernel qua no-new-privileges khi hỗ trợ | App lab test; Platform audit |
| `capabilities.drop: ["ALL"]` | Container securityContext | OCI runtime và Linux capabilities | App + Platform kiểm `CapEff` |
| `seccompProfile: RuntimeDefault` | Pod/container securityContext | Runtime seccomp policy và kernel | Platform xác minh profile; App test compatibility |
| AppArmor/SELinux | Policy host, Pod/container securityContext phù hợp | Linux Security Modules | Platform/Security |
| `readOnlyRootFilesystem: true` | Container securityContext | Runtime rootfs mount | App kiểm đường ghi; Platform kiểm enforcement |
| `RuntimeClass` | Pod/runtime handler | Node CRI và runtime handler | Platform thiết lập; App test workload |
| Node kernel/systemd/cgroups | Node image và runtime config | OS/kernel | Platform hoặc managed provider |

**Lưu ý:** một Pod khai báo `runAsNonRoot` không có nghĩa mọi container/process trong Pod đều đúng. Container-level settings có thể override, init/ephemeral containers khác biệt; process có thể đổi ID trong phạm vi quyền cho phép. Muốn kết luận phải quan sát đúng process và quyền runtime.

### 6.2. Mẫu Pod tương đối an toàn để giải thích trách nhiệm

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: app-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/team/api@sha256:<approved-digest>
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 256Mi
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
```

**Đây là mẫu minh họa, không áp dụng nguyên bản:** image/digest và namespace là placeholder. Trong production cần image đã ký, ứng dụng hỗ trợ port 8080 và rootfs chỉ đọc, quyền volume phù hợp, probes và ServiceAccount thích hợp. `emptyDir` có quota theo điều kiện node và không phải nơi lưu dữ liệu bền vững.

**Ai chịu trách nhiệm?** Developer xác định app có ghi `/tmp` và UID 10001 hay không; Platform đảm bảo runtime/cgroup/volume và policy enforce; Security đặt baseline và exception process; SRE/Release đo lỗi khởi động sau rollout.

### 6.3. Vì sao không thể “vá runtime CVE bằng Dockerfile”?

Dockerfile có thể thay package trong image, nhưng không cập nhật kernel host, kubelet, containerd/CRI-O hoặc CNI plugin trên node. Khi CVE nằm ở OCI runtime/kernel:

- Platform/người quản lý node phải đánh giá advisory tương ứng OS/runtime distribution và vá qua node image/update có kiểm soát.
- App/Release có thể giảm quyền container và tránh feature dễ bị khai thác như privileged, hostPath, capability dư thừa.
- Security đánh giá phạm vi, áp control tạm thời và giám sát.
- Với managed nodes, chủ sở hữu cluster phải hiểu phần vendor đã vá và phần node pool mà họ tự nâng cấp.

## 7. Mạng container: app khai báo, CNI/host enforce

### 7.1. Ai sở hữu egress?

Developer biết ứng dụng cần gọi `payments-db:5432`, DNS và một API bên ngoài. Platform sở hữu CNI/network policy implementation và gateway; Security định nghĩa segmentation giữa namespace/tenant, vùng internet/metadata và exception.

```mermaid
flowchart LR
    A["Ứng dụng xác định nhu cầu egress"] --> B["NetworkPolicy / GitOps review"]
    B --> C["Kubernetes API"]
    C --> D["CNI / eBPF / host networking"]
    D --> E{"Traffic thực bị allow/deny?"}
    E --> F["Connection test + CNI audit"]
    F --> G["Owner app + platform + security ký nghiệm thu"]
```

**Không nhầm cấu hình API và hiệu lực:** Kubernetes NetworkPolicy chỉ có tác dụng khi CNI hỗ trợ/enforce. Nhiều policy áp lên một Pod tạo **hợp** của các lưu lượng được phép, không phải deny-overrides. Link-local/node traffic, hostNetwork, NAT, DNS và service mesh có khác biệt theo plugin.

### 7.2. Ví dụ policy default-deny chỉ chọn một ứng dụng

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-api-egress
  namespace: app-lab
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Egress
  egress: []
```

**Không áp trực tiếp vào production:** nếu workload cần DNS, service discovery, cloud workload identity hay API bên ngoài thì chính sách này có thể làm ứng dụng mất kết nối. App phải cung cấp flow list; Platform bổ sung allow cụ thể và test CNI; Security xác nhận không mở quá rộng.

### 7.3. SSRF và cloud metadata: trách nhiệm giao thoa

Ứng dụng URL fetcher có thể bị SSRF do user chọn URL nội bộ; đó là lỗi thiết kế **app**. Nhưng cloud node IMDS, egress firewall và IAM role lại do **Platform/Security/cloud** cấu hình. Khi role node quá rộng, mức ảnh hưởng tăng.

- App dùng resource ID/fixed-origin hoặc fetch proxy hạn quyền, kiểm tra redirect/DNS.
- Platform/CNI chặn egress không cần, hiểu link-local/host-network exceptions.
- Cloud/IAM owner dùng workload identity đúng nền tảng, tách node role và Pod role.
- Security giám sát API calls bất thường và yêu cầu test có kiểm soát.
- Không truy vấn credential metadata thật chỉ để chứng minh NetworkPolicy chặn; dùng mock + kiểm tra config/telemetry được phép.

## 8. Lưu trữ container: phân biệt filesystem của image và dữ liệu host

### 8.1. Các loại volume và phạm vi ảnh hưởng

| Cơ chế | Rủi ro chính | Trách nhiệm ưu tiên |
|---|---|---|
| Image root filesystem | Image có secrets/package CVE; app ghi vào đường dẫn không phù hợp | App build, Platform runtime baseline |
| `emptyDir` | Dữ liệu ephemeral theo vòng đời Pod, đầy dung lượng | App scope/size, Platform node capacity |
| PVC/CSI | Quyền, encryption, availability, snapshots, backup và isolation | App RPO/RTO dữ liệu; Platform/Storage quản driver và backup |
| Docker bind mount | Ghi trực tiếp file host với UID/GID/ACL phù hợp | App yêu cầu mount; Host admin kiểm source; Security review |
| Kubernetes `hostPath` | Đọc/sửa file node, socket hoặc dữ liệu tenant khác | App/agent request; Platform enforce deny-by-default |
| Secret/ConfigMap/projected volumes | Lộ dữ liệu nhạy cảm nếu cấp quyền rộng; không dành cho ghi tùy ý | App thiết kế; Platform secret delivery; Security policy |

### 8.2. Đọc-ghi qua `hostPath` không bị chặn bởi rootfs chỉ đọc

```yaml
# PSEUDOCODE VỀ LỖI - KHÔNG TRIỂN KHAI
containers:
  - name: app
    securityContext:
      readOnlyRootFilesystem: true
    volumeMounts:
      - name: host-data
        mountPath: /data
        readOnly: false
volumes:
  - name: host-data
    hostPath:
      path: /srv/shared
      type: Directory
```

Ở đây `readOnlyRootFilesystem` chỉ bảo vệ root filesystem của container; `hostPath` vẫn là mount khác có quyền ghi nếu host ACL/UID phù hợp. Việc sửa file host **không làm image digest thay đổi** và có thể tồn tại sau khi Pod bị xóa. Không thể chỉ redeploy image sạch để khôi phục dữ liệu host.

Khi ứng dụng cần đọc, ưu tiên `readOnly: true`, mount đúng thư mục hẹp, bỏ socket đặc quyền và test quyền thực tế. Nếu cần ghi, thiết kế volume riêng, UID/GID/ACL, backup và audit cụ thể.

### 8.3. CSI không đồng nghĩa ứng dụng an toàn

CSI driver hỗ trợ Kubernetes mount/provision storage, không tự quyết dữ liệu nào ứng dụng được đọc/ghi hoặc phải backup theo RPO nào. `fsGroup` có thể hỗ trợ một số volume nhưng phụ thuộc CSI/driver và policy; không `chmod -R 777` để sửa lỗi permission. Ranh giới:

- App chủ trì data classification, write paths, schema/migration, recovery tests ở mức nghiệp vụ.
- Platform/Storage chủ trì driver, PV/PVC lifecycle, encryption, snapshot, restore infrastructure.
- Security/Compliance xác định retention, ACL, crypto và audit.
- Vendor chịu các nghĩa vụ managed storage đúng hợp đồng, không đảm bảo đúng logic dữ liệu của app.

## 9. Danh tính và secret: ba quyền khác nhau

### 9.1. Namespace, ServiceAccount và Linux UID/GID không thay nhau

| Định danh | Quyền tương ứng | Cần bảo vệ bởi |
|---|---|---|
| **Linux UID/GID của container** | Filesystem, process và một số kernel permission | App securityContext, OCI runtime/kernel/LSM, host ACL |
| **Kubernetes ServiceAccount** | Quyền gọi Kubernetes API theo RBAC | Kubernetes API auth, RoleBinding/ClusterRoleBinding, token mount |
| **Cloud IAM/workload identity** | Quyền cloud resource/API | IAM/federation, cloud metadata/credential agent, provider |
| **Registry robot/publisher identity** | Pull/push/delete OCI artifacts | Registry auth, token scope và release policy |
| **CI signing/workflow identity** | Ký artifact và chứng minh release provenance | CI OIDC, signer/trust roots, approval và audit |

Một process UID 10001 vẫn có thể gọi Kubernetes API nếu nó đọc được ServiceAccount token có RBAC rộng; non-root không thu hẹp RBAC. Một Pod không mount Kubernetes token vẫn có thể nhận cloud credential qua agent/workload identity tùy platform.

### 9.2. Chia trách nhiệm về secret

- **App:** xác định secret nào cần, không hard-code hoặc log, rotate client khi thay credential, dùng scope hẹp.
- **Platform:** cung cấp secret delivery, mount/volume và kết nối tới secret manager/KMS, backup/availability.
- **Security/IAM:** policy cấp/truy cập/revoke, audit, incident runbook và secret scanning.
- **Cloud vendor:** cung cấp IAM/KMS/Secret Manager managed; trách nhiệm quyền sử dụng/cấu hình vẫn theo shared-responsibility.

**Khi phát hiện secret trong image**, app/release phải build lại và loại secret khỏi source/artifact; Security/IAM thu hồi quyền credential; Registry/Platform có thể quarantine artifact và rà lịch sử pull. Chỉ xóa tag không thu hồi bản sao đã tải hoặc session còn hiệu lực.

## 10. Kubernetes API, RBAC và boundary đa tenant

### 10.1. Namespace không phải lớp cách ly hoàn chỉnh

Kubernetes namespace là ranh giới tổ chức/resource naming và scope của nhiều API object, **không tự tạo sandbox kernel riêng** hay chặn Pod ở namespace A nói chuyện với namespace B. Muốn multi-tenant, cần kết hợp:

- RBAC least privilege và nhóm danh tính độc lập.
- Namespace-scoped policy/admission enforce phù hợp.
- Network segmentation được CNI thực thi.
- ResourceQuota/LimitRange, ưu tiên/scheduling và node pools/trust zones khi cần.
- Storage isolation, KMS, secrets, audit và backup.
- Runtime hardening, hạn chế `hostNetwork`/`hostPID`/`hostPath`/`privileged`.
- Tùy mức tin cậy, cách ly bằng node riêng hoặc sandbox runtime theo khả năng tương thích.

### 10.2. Pod Security Admission và policy engine

Pod Security Admission (PSA) có các mức `privileged`, `baseline` và `restricted`, với các chế độ namespace `enforce`, `audit`, `warn`. **Chỉ cấu hình warn/audit không chặn Pod nguy hiểm.**

| Việc | Vai trò |
|---|---|
| Định nghĩa chuẩn Pod Security và exception | Security + Platform |
| Cấu hình PSA labels/controller ở namespace | Platform |
| Sửa PodSpec đáp ứng Restricted | App/Release |
| Kiểm tra apply/admission và negative tests | App + Platform, Security kiểm kết quả |
| Quản lý policy-as-code, review ngoại lệ và expiry | Security/Platform theo quy trình |

Không giả định PSA Restricted tự quyết định mọi yêu cầu doanh nghiệp như egress FQDN, một dải UID số cố định, image provenance, workload IAM hoặc secret access; có thể cần policy engine bổ sung và kiểm thử.

### 10.3. Runtime socket: tại sao đây là quyền hạ tầng?

Unix socket như `/run/containerd/containerd.sock` hoặc `/run/crio/crio.sock` cho phép các client có quyền giao tiếp với daemon runtime, có thể ảnh hưởng mạnh đến containers/node. Mount socket vào một Pod dù `readOnly: true` **không biến API thành read-only**, vì process vẫn có thể gửi yêu cầu điều khiển qua socket.

- App không được dùng socket để “lấy danh sách container” nếu có API/agent ít quyền hơn.
- Platform quản lý quyền socket, node access, patch và observability agent.
- Security đánh giá ngoại lệ privileged/hostPath, cảnh báo truy cập và quy trình ứng phó.
- Operator không chạy lệnh xóa CRI objects trực tiếp trên production để chữa sự cố khi chưa có phê duyệt/rollback.

## 11. Điểm chuyển giao trong incident response

### 11.1. Phân loại theo **nguyên nhân** và **nơi khắc phục**

| Tình huống | Owner triage đầu tiên | Nhóm phối hợp | Điều cần kiểm tra |
|---|---|---|---|
| App dependency CVE trong image | App/release | Security, base-image owner | SBOM, package distro advisory, image digest |
| Node kernel/CRI CVE | Platform/node SRE | Security, vendor | Node image/kernel/runtime versions và patch status |
| Kubernetes ServiceAccount RBAC quá rộng | IAM/Platform | App, Security | RoleBindings, token exposure và API audit |
| Image ký đúng nhưng push trái phép | Registry/release + Security | Platform | Signer identity, issuer, CI release và registry audit |
| Pod được cho privileged trái policy | Platform + Security | App | Admission mode, PodSpec, controller template, exception |
| CNI không chặn egress | Platform/network | App, Security | NetworkPolicy selection, datapath và actual traffic |
| App có SSRF tới metadata | App + Platform | Cloud IAM, Security | URL logic, routes, role permissions và cloud audit |
| PVC mount lỗi hoặc dữ liệu thiếu | Storage/Platform | App/data owner | CSI, ACL, RPO/RTO, backup và app integrity |
| Runtime socket/hostPath bị lộ | Platform + Security | App/agent owner | Host logs, PodSpec, node containment và evidence |
| Node NotReady trong rollout runtime | Platform | App/SRE, vendor | Kubelet/CRI, cgroups, CNI/CSI, node conditions |

### 11.2. Mô hình điều phối

```mermaid
flowchart TD
    A["Alert / incident"] --> B{"Phân loại artifact, app, Kubernetes API, node hay cloud?"}
    B --> C["Chỉ định incident commander"]
    C --> D["App owner: code, image, user behavior"]
    C --> E["Platform: node, CRI, CNI, CSI, cluster policy"]
    C --> F["Security/IAM: danh tính, phát hiện, scope, revocation"]
    C --> G["Vendor: managed platform nếu liên quan"]
    D --> H["Correlate timestamp, Pod UID, digest, node, identity"]
    E --> H
    F --> H
    G --> H
    H --> I["Containment + recovery được phê duyệt"]
    I --> J["Validate end-to-end và cập nhật RACI"]
```

**Không phải cứ Pod lỗi thì Platform chịu, hoặc image CVE thì App đơn độc chịu.** Phân loại ban đầu giúp chọn người có quyền và thông tin phù hợp, sau đó mở rộng theo bằng chứng. Đừng chờ tranh luận trách nhiệm xong mới cô lập một credential đã lộ.

### 11.3. Bằng chứng cần liên kết xuyên lớp

- **Ứng dụng:** source revision, release ID, request ID, app logs, dependency/SBOM.
- **Image/registry:** repository, tag, immutable digest, signatures, provenance, pull/push audit.
- **Kubernetes:** namespace, Pod UID, nodeName, ServiceAccount, securityContext, Events, Pod imageID.
- **Node/runtime:** kubelet, CRI/containerd/CRI-O, kernel audit, mount/network namespace và cgroup.
- **Mạng/lưu trữ:** CNI verdict, DNS, NetworkPolicy, CSI/PVC, volume snapshots, file integrity.
- **Cloud/IAM:** role, session, API audit, IMDS/workload identity config, KMS events.
- **Điều phối:** timeline UTC, owner, approval, containment, recovery/rollback, residual risk.

Không đưa token/secret hoặc raw runtime inspect chứa credential vào ticket. Lưu evidence ở kho hạn quyền và chỉ chia sẻ trường tối thiểu đã redact.

## 12. Thực hành: kiểm tra ranh giới trách nhiệm


**Mục tiêu:** dùng Kubernetes API **chỉ đọc** để phân biệt cấu hình workload với chứng cứ của nền tảng. Không yêu cầu node root hoặc CRI socket.

**Điều kiện:** cluster lab/staging được phép quan sát, máy quản trị có `kubectl` và `jq`. Nếu RBAC không cho liệt kê Node hoặc nhiều namespace, chỉ dùng phạm vi được cấp và ghi hạn chế; không xin quyền cluster-admin chỉ để làm lab.

### 12.1. Runtime node và trạng thái Ready

```bash
kubectl get nodes -o json | jq -r '
  .items[]
  | [
      .metadata.name,
      (.status.nodeInfo.containerRuntimeVersion // "unknown"),
      (.status.nodeInfo.kubeletVersion // "unknown"),
      ([.status.conditions[]?
        | select(.type == "Ready") | .status][0] // "Unknown")
    ]
  | @tsv
'
```

Thông tin này là điểm xuất phát của **Platform/node SRE**. Runtime version/Node Ready không chứng minh kernel đã vá đầy đủ hay Pod image đã được ký.

### 12.2. Quan sát mọi container trong Pod

```bash
ns="app-lab"

kubectl -n "$ns" get pods -o json | jq -r '
  .items[] as $p
  | (
      ($p.spec.containers // [])
      + ($p.spec.initContainers // [])
      + ($p.spec.ephemeralContainers // [])
    )[] as $c
  | [
      $p.metadata.name,
      $c.name,
      ($c.securityContext.runAsUser
       // $p.spec.securityContext.runAsUser
       // "unset"),
      (if ($c.securityContext // {}) | has("privileged")
       then ($c.securityContext.privileged | tostring)
       else "unset" end),
      (if ($c.securityContext // {}) | has("allowPrivilegeEscalation")
       then ($c.securityContext.allowPrivilegeEscalation | tostring)
       else "unset" end)
    ]
  | @tsv
'
```

Thay namespace bằng namespace đã được cấp quyền. Giá trị `unset` chỉ là chưa khai báo ở những nơi kiểm tra; không tự động chứng minh container đang chạy root hay non-root. Cần đối chiếu image `USER`, Pod-level settings, admission mutation và trạng thái process thực nếu cần.

### 12.3. Kiểm tra hostPath theo từng container

```bash
kubectl -n "$ns" get pods -o json | jq -r '
  .items[] as $p
  | ($p.spec.volumes // [])[]
  | select(.hostPath != null) as $v
  | (
      ($p.spec.containers // [])
      + ($p.spec.initContainers // [])
      + ($p.spec.ephemeralContainers // [])
    )[] as $c
  | ($c.volumeMounts // [])[]
  | select(.name == $v.name)
  | [
      $p.metadata.name, $c.name,
      $v.hostPath.path, .mountPath,
      (if has("readOnly") then (.readOnly | tostring)
       else "unset" end)
    ]
  | @tsv
'
```

**Bàn giao finding:** Developer/agent owner giải thích lý do mount; Platform kiểm tra quyền source và đường node; Security xác định exception; nhóm phối hợp xác minh mount thực tế. Read-only trên socket Unix không có nghĩa API daemon chỉ cho phép đọc.

### 12.4. Pod UID, imageID và ServiceAccount

```bash
kubectl -n "$ns" get pods -o json | jq -r '
  .items[]
  | [
      .metadata.name, (.metadata.uid // "-"),
      (.spec.nodeName // "UNSCHEDULED"),
      (.spec.serviceAccountName // "default"),
      ([.spec.containers[]?.image] | join(",")),
      ([.status.containerStatuses[]?.imageID] | join(","))
    ]
  | @tsv
'
```

ImageID có thể là manifest digest theo platform thay vì image index digest; không so sánh mù quáng khi image đa kiến trúc. Tên ServiceAccount không tự nói hết quyền RBAC hay cloud IAM.

### 12.5. Tiêu chí đạt

| Kiểm tra | Kết quả cần có |
|---|---|
| Node inventory | Phân biệt image/kubelet/runtime phiên bản, biết người quản |
| SecurityContext | Đọc đúng Pod-level và các container-level overrides |
| hostPath | Tìm Pod/container mount RW, có người xác minh |
| Image | Ghi tag/digest/imageID, biết ranh giới verifier |
| IAM | Xác định ServiceAccount cần điều tra RBAC/cloud IAM tiếp |
| Bảo mật lab | Không sửa Node, Pod hay Secrets, không in token |

**PASS:** mỗi finding có chủ sở hữu hành động và người nghiệm thu, không dựa vào “cấu hình trông đúng” để tuyên bố runtime đã an toàn.

## 13. Thực hành B — Kiểm chứng Pod Security Admission trong namespace lab

**Mục tiêu:** thấy sự khác nhau giữa **ứng dụng đề xuất PodSpec** và **nền tảng enforce chính sách**. Bài này thử một Pod nguy hiểm **chỉ bằng server-side dry-run**, không khởi chạy Pod privileged.

**Điều kiện:** cụm kind hoặc lab riêng, quyền tạo namespace và gán nhãn Pod Security Admission. Không thay đổi namespace production/dùng chung; không tắt policy của cluster để ép bài lab chạy.

### 13.1. Namespace với Restricted enforce

```bash
# Chỉ chạy trên cluster LAB do bạn quản lý.
kubectl create namespace boundary-lab

kubectl label namespace boundary-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  --overwrite

kubectl get namespace boundary-lab --show-labels
```

Chỉ dùng `--overwrite` khi bạn vừa tạo namespace này; nếu tên đã tồn tại, hãy chọn namespace lab khác thay vì thay nhãn của ai đó. Ở production, có thể pin phiên bản chuẩn Restricted được phê duyệt để thay đổi Kubernetes không làm khác policy ngoài dự kiến.

### 13.2. Pod sai chính sách (chỉ dry-run)

Lưu thành `unsafe-pod.yaml` trong thư mục lab:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-pod
  namespace: boundary-lab
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
```

```bash
kubectl apply --dry-run=server -f unsafe-pod.yaml
```

**Kỳ vọng:** bị từ chối vì không đạt Restricted, trong đó có `privileged: true`. Nếu API chấp nhận, **không áp thật**, mà điều tra PSA configuration, namespace labels, exemptions và các admission webhooks. Trách nhiệm sửa gồm hai hướng: App phải loại quyền nguy hiểm khỏi manifest, Platform phải đảm bảo enforcement đúng và Security phải review baseline.

### 13.3. Pod giảm đặc quyền

Lưu thành `safer-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: safer-pod
  namespace: boundary-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 8Mi
        limits:
          cpu: 50m
          memory: 32Mi
```

```bash
kubectl apply --dry-run=server -f safer-pod.yaml
```

**Kỳ vọng:** manifest được PSA Restricted chấp nhận trong cluster lab phù hợp. Nhưng cluster có policy riêng về image digest, chữ ký, registry, quota hoặc ResourceLimits vẫn có thể từ chối; không nên hạ bảo vệ để đạt kết quả.

Nếu muốn xác minh process ở **cluster lab riêng** và dry-run đã PASS:

```bash
# TÙY CHỌN, CHỈ TRÊN CLUSTER LAB:
kubectl apply -f safer-pod.yaml
kubectl -n boundary-lab wait \
  --for=condition=Ready pod/safer-pod --timeout=120s

kubectl -n boundary-lab exec safer-pod -- \
  sh -c 'id; grep -E "^(Uid|Gid|CapEff|NoNewPrivs):" /proc/1/status'

kubectl -n boundary-lab delete pod safer-pod --ignore-not-found
```

Admission PASS là kiểm tra **API policy**; runtime process identity và capabilities phải được đối chiếu riêng. Nếu image không có `sh`/`grep`, dùng telemetry/debug được phép, không tăng quyền production.

### 13.4. Bảng trách nhiệm

| Bước | Ai chịu trách nhiệm |
|---|---|
| Developer sửa insecure manifest | App/Release |
| Cài đặt và bảo trì PSA enforce | Platform |
| Đặt baseline, exception và test âm | Security |
| Runtime smoke test sau deploy | App + Platform |
| Đóng finding có bằng chứng | Accountable owner được chỉ định |

Dọn namespace **chỉ khi chính bạn tạo riêng và chắc chắn không có tài nguyên của người khác**:

```bash
# kubectl delete namespace boundary-lab
```

## 14. Thực hành C — Phân loại finding bằng dữ liệu giả

**Mục tiêu:** học phân công owner theo root cause/khả năng sửa, không theo nhãn “container” hay “infra”. Lab offline, không dùng quyền cloud/cluster.

**Điều kiện:** Bash và `jq`.

### 14.1. Dữ liệu JSONL

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"

cat > "$lab_dir/findings.jsonl" <<'EOF'
{"id":"F01","signal":"app dependency CVE","owner":"app"}
{"id":"F02","signal":"node kernel CVE","owner":"platform"}
{"id":"F03","signal":"privileged Pod admitted","owner":"platform"}
{"id":"F04","signal":"unnecessary hostPath requested","owner":"app"}
{"id":"F05","signal":"CNI failed to enforce egress","owner":"platform"}
{"id":"F06","signal":"workload IAM role too broad","owner":"security"}
{"id":"F07","signal":"release image missing signature","owner":"app"}
{"id":"F08","signal":"CSI backup missing","owner":"platform"}
EOF

wc -l "$lab_dir/findings.jsonl"
```

Kỳ vọng: **8 finding**. Đây là mapping giả định để luyện cách suy nghĩ; tổ chức phải tự điều chỉnh RACI.

### 14.2. Nhóm theo owner

```bash
jq -sr '
  group_by(.owner)
  | .[]
  | [
      .[0].owner,
      (length | tostring),
      (map(.id) | join(","))
    ]
  | @tsv
' "$lab_dir/findings.jsonl"
```

Kỳ vọng:

```text
app       3   F01,F04,F07
platform  4   F02,F03,F05,F08
security  1   F06
```

F03 thuộc Platform ở góc độ **admission enforcement thất bại**, nhưng App vẫn phải bỏ yêu cầu privileged và Security phải kiểm exception. Nếu F07 không phải do pipeline quên ký mà do chữ ký bị mất trong registry replication, owner điều tra có thể chuyển sang Platform/Registry; không dùng kết quả CSV/JSONL mock thay root-cause analysis.

### 14.3. Dọn lab

```bash
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

## 15. Diễn tập D — SSRF vượt ranh giới app/network/IAM

**Dữ kiện:** `invoice-preview` nhận URL bên ngoài và fetch dữ liệu. Pod đã chạy non-root nhưng không có NetworkPolicy egress. Node cloud role có quyền đọc dữ liệu object storage quá rộng; ServiceAccount có quyền list secrets dù app không cần. Một cảnh báo cho biết Pod cố gọi địa chỉ link-local, nhưng chưa chứng minh metadata đã trả credential.

### 15.1. Phân vai và câu hỏi

| Vai trò | Câu hỏi bắt buộc trả lời |
|---|---|
| Developer | Có thể nhận resource ID và origin cố định thay URL tùy ý không? |
| Platform/CNI | Có đường tới node/metadata không? Policy egress thực thi đến đâu? |
| Security/IAM | Node role và ServiceAccount được cấp quá quyền nào? |
| Cloud/managed owner | Hỗ trợ IMDS/workload identity và giới hạn gì trên node pool này? |
| SRE/IR | Tách blocked attempt khỏi confirmed credential misuse thế nào? |

### 15.2. Phương án phối hợp

1. App sửa URL validation, redirect/DNS handling, hoặc chuyển fetch sang proxy/fetcher ít quyền.
2. App liệt kê luồng mạng cần thiết; Platform/CNI enforce và test đường thực, Security duyệt scope.
3. IAM dùng workload role riêng và least privilege, giảm node role và quyền Kubernetes RBAC.
4. Platform kiểm cloud metadata protection và workload identity agent; tránh chặn mù khiến SDK hoặc system agent hỏng.
5. SRE/Security thu logs đã redact, Pod UID, egress verdict, IAM API audit và timeline.
6. Dùng endpoint metadata giả để test, **không gọi credential endpoint thật chỉ để chứng minh deny**.

**Kết luận:** non-root và image scan PASS không chữa SSRF; NetworkPolicy YAML không tự bảo đảm CNI đã enforce; workload identity giúp giới hạn quyền nhưng không thay sửa code. Mỗi kiểm soát cần owner và bằng chứng PASS riêng.

## 16. Diễn tập E — HostPath và policy chỉ cảnh báo

**Tình huống giả định:**

- 10:00 image có chữ ký, CVE gate PASS.
- 10:20 một sidecar được cập nhật với `hostPath` đọc-ghi.
- 10:30 file host đổi checksum; một dịch vụ node lỗi.
- 10:35 audit cho thấy namespace PSA chỉ ở chế độ `warn`, không `enforce`.
- 10:40 runtime telemetry ghi process sidecar UID0 ghi file.
- Chưa xác nhận người thay manifest và mục đích của hostPath.

### 16.1. Phân tích bề mặt trách nhiệm

| Finding | Root cause cần kiểm | Hành động |
|---|---|---|
| Image ký hợp lệ | Artifact provenance, không quyết định runtime mount | Không kết luận image độc hại chỉ vì host bị sửa |
| Sidecar yêu cầu hostPath RW | Nhóm app/agent có nhu cầu thật hay không | Bỏ mount hoặc thay volume ít quyền |
| PSA chỉ warn | Platform chưa enforce; exceptions? | Kiểm tra admission config, enforce phù hợp |
| UID0 ghi file host | Runtime/mount/ACL thực tế | Bảo tồn evidence, chặn quyền ghi |
| File host mất integrity | Backup/snapshot và phạm vi ảnh hưởng | Restore dữ liệu host từ điểm sạch |
| IAM/RBAC cho phép tạo Pod nguy hiểm | Ai có quyền deploy và thay chính sách? | Thu hẹp quyền và audit |

### 16.2. Trình tự IR

1. Chỉ định incident commander; cô lập quyền ghi tiếp theo theo runbook, không chờ tranh luận lỗi thuộc bộ phận nào.
2. Bảo tồn GitOps change, Pod UID, image digest, node, host file hashes, Kubernetes audit và runtime logs.
3. App/agent owner sửa manifest và chứng minh không cần hostPath RW.
4. Platform thiết lập PSA enforce/hostPath policy, kiểm tra permissions và đường đọc-ghi của node.
5. Security đánh giá exception, credential/session lộ và rủi ro lan sang workload khác.
6. Data/node owner khôi phục file sạch; kiểm thử các dịch vụ phụ thuộc và giám sát file integrity.
7. Chạy lại negative admission tests, kiểm chứng runtime trước khi đóng sự cố.

**Không đơn giản “lỗi app 50%, lỗi hạ tầng 50%”**. Có ít nhất **hai control failures** có owner riêng: manifest yêu cầu quyền sai và admission không từ chối. Mỗi finding cần action, deadline, evidence và kiểm tra không tái diễn.

## 17. Managed Kubernetes và shared responsibility

Một cluster có control plane managed không tự động có worker nodes, CNI, CSI, IAM và ứng dụng được nhà cung cấp bảo vệ thay chủ sở hữu cluster.

| Hạng mục | Self-managed | Managed control plane | Autopilot/serverless nodes |
|---|---|---|---|
| Control plane patch | Tổ chức | Vendor thường quản | Vendor thường quản |
| Node OS/kernel | Tổ chức | Tùy node group và hình thức quản lý | Vendor có thể quản nhiều hơn |
| Kubelet/CRI | Tổ chức | Tùy managed node images/upgrade contract | Vendor thường quản nhiều hơn |
| CNI/NetworkPolicy | Platform | Chia sẻ theo plugin/provider | Tùy giới hạn dịch vụ |
| CSI/storage | Platform và vendor storage | Chia sẻ | Chia sẻ theo SLA |
| IAM/ServiceAccount | Tổ chức | Tổ chức | Tổ chức |
| Image CVEs, SBOM, signing | App/Release | App/Release | App/Release |
| PodSpec, secrets, app data | Tổ chức | Tổ chức | Tổ chức |
| Incident evidence | Tổ chức | Tổ chức + vendor hỗ trợ | Tổ chức + vendor hỗ trợ |

Bảng là **định hướng**, không phải hợp đồng của một sản phẩm cụ thể. Phải đọc shared-responsibility model của EKS/GKE/AKS/managed platform thực tế. Ví dụ cluster managed control plane nhưng có node pool tự quản vẫn yêu cầu tổ chức chủ động nâng cấp node image.

**Câu hỏi kiểm chứng:** ai vá runtime/kernel; node có thời hạn cập nhật gì; ai cấu hình PSA và CNI; backup etcd khác backup app data thế nào; có lấy được host audit logs không; ai có quyền cô lập/reprovision node; ai chịu RPO/RTO dữ liệu?

## 18. Ngoại lệ phải hẹp, có owner và hết hạn

Một agent thu thập log đôi khi cần đọc host logs. Không vì thế cho phép `privileged`, mount toàn bộ rootfs hoặc runtime socket trong mọi namespace.

```yaml
# MẪU HỒ SƠ NGOẠI LỆ, không phải policy có thể apply vào Kubernetes.
exception:
  id: EXC-LOG-042
  workload: node-log-collector
  namespace: system-observability
  serviceAccount: log-collector
  allowedHostPath:
    path: /var/log/approved-service
    readOnly: true
  privileged: false
  reason: "Read approved node log files"
  requestedBy: platform-observability
  riskOwner: security-owner
  expiresAt: "2027-03-01"
  evidence:
    - signed-change-review
    - runtime-mount-verification
    - admission-negative-test
```

Cần thêm node pool scope, quyền UID/GID/ACL và định kỳ review theo môi trường thật. **Hồ sơ này không thực thi bảo mật** cho đến khi được tích hợp vào admission/policy engine và quy trình duyệt hỗ trợ.

App/agent owner chứng minh nhu cầu; Platform xác minh host path và quyền; Security phê duyệt rủi ro; change approver duyệt; operator rà và gỡ ngoại lệ hết hạn. Ngoại lệ không nên cấp wildcard cho mọi Pod.

## 19. Nghiệm thu: cấu hình PASS không đồng nghĩa runtime PASS

| Lớp | Kiểm tra cấu hình | Kiểm tra hiệu lực |
|---|---|---|
| Image/build | Dockerfile, scan, SBOM, signer policy | Digest/provenance verification, vulnerability gate |
| Registry | Publisher roles, immutable tag policy | Audit push/pull, deny untrusted publisher |
| Admission | PSA enforce, signature policy | Positive + negative server-side admission tests |
| Container runtime | runAsNonRoot, caps, seccomp, rootfs readonly | Process UID/GID, CapEff, NoNewPrivs, mount flags |
| CNI/network | Egress policy, DNS/proxy config | Traffic allow/deny trên CNI thật, không chỉ API object |
| Storage | hostPath restrictions, PVC/CSI encryption | Write-deny test an toàn, ACL và restore rehearsal |
| IAM | RBAC, cloud workload role, key policies | Authorization tests và cloud audit |
| Node | Kubelet/CRI/kernel patch baseline | Node inventory, advisory match, runtime health |
| Monitoring | Logs/events rules, SIEM pipeline | Synthetic detection, ingest latency và on-call |
| Recovery | RPO/RTO và runbook | Backup integrity, restore/drill và app validation |

Một release production nên đạt **cả artifact gate, workload gate, platform gate, end-to-end runtime gate và recovery readiness**. Không dùng một kết quả scan image để thay evidence của NetworkPolicy, node patch hoặc PVC recovery.

## 20. Checklist phân định trách nhiệm trước production

Dùng checklist này trong kiến trúc review hoặc bàn giao ứng dụng lên Kubernetes. Không coi một ô được đánh dấu là bằng chứng nếu chưa có tài liệu hoặc phép thử tương ứng.

- [ ] Mỗi kiểm soát từ source/build, registry, admission, Pod, CRI, kernel, CNI, CSI đến IAM/cloud có owner, accountable và người nghiệm thu.
- [ ] Có RACI được duyệt, không ghi “mọi người cùng chịu trách nhiệm” cho mọi hành động.
- [ ] Developer/Release quản Dockerfile, dependencies, SBOM, provenance, image digest và lỗ hổng trong image.
- [ ] Platform quản runtime/node image/kernel patches, kubelet/CRI compatibility và upgrade canary.
- [ ] Registry publisher permissions, signature verification trust roots và admission gate có owner rõ.
- [ ] PodSpec được review cả init/sidecar/ephemeral containers; không cấp privileged/hostPath không cần.
- [ ] Pod Security Admission chạy đúng chế độ **enforce**, có positive/negative tests.
- [ ] Nếu có image policy riêng, đã test deny untrusted signer/unsigned digest và có audit kết quả.
- [ ] Process thực được kiểm tra UID/GID, supplementary groups, CapEff, NoNewPrivs theo khả năng runtime.
- [ ] Seccomp/AppArmor/SELinux, rootfs readonly, capabilities và mounts được xác minh tại runtime.
- [ ] Runtime/containerd/CRI-O/Docker socket không lộ cho workload thường; exception có kiểm soát.
- [ ] App mô tả egress/ingress cần thiết; Platform/CNI đã test allow/deny trên datapath.
- [ ] HostNetwork/link-local/metadata service và các ngoại lệ CNI được đánh giá, không dựa riêng NetworkPolicy YAML.
- [ ] Workload identity được tách khỏi node role; Kubernetes RBAC và cloud IAM tuân thủ least privilege.
- [ ] Secrets không nằm trong image, repo, command line/log hay ticket; có quy trình rotate/revoke.
- [ ] PVC/CSI/hostPath có ACL, encryption, backup, restore plan và data owner.
- [ ] Có tài liệu RPO/RTO riêng cho dữ liệu ứng dụng; backup infrastructure chưa thay application restore.
- [ ] Logs từ app, registry, Kubernetes, CNI/CSI, node và cloud IAM có retention và quyền đọc hợp lý.
- [ ] Incident có người điều phối, kênh escalation và quyền cô lập theo từng lớp.
- [ ] Quy trình patch node/kernel khác quy trình rebuild image; cả hai có change management.
- [ ] Managed Kubernetes shared responsibility đã đối chiếu đúng dịch vụ/kiểu node đang dùng.
- [ ] Ngoại lệ được giới hạn namespace/ServiceAccount/node/path/action, có owner, expiry, audit và cơ chế revoke.
- [ ] Không có control gap giữa “App đã khai báo” và “Platform đã thực thi”; có evidence hai phía.
- [ ] Release gate yêu cầu artifact, workload, platform, runtime và recovery cùng PASS.

### 20.1. Mẫu ghi nhận quyết định bàn giao

```text
Workload: <deployment / namespace>
Environment: <cluster / node pool / region>
Image digest: sha256:<approved digest>
App owner / release owner: <team>
Platform owner: <team>
Security / IAM owner: <team>
Data owner: <team>
Provider responsibility reference: <document + version>

Artifact/SBOM/signature gate: PASS/FAIL + evidence
Pod Security Admission: PASS/FAIL + negative test
Pod runtime verification: PASS/FAIL + UID/GID/caps evidence
CNI/egress enforcement: PASS/FAIL + network test
RBAC/workload IAM: PASS/FAIL + policy audit
Storage/backups/RPO/RTO: PASS/FAIL + restore test
Node CRI/kernel baseline: PASS/FAIL + inventory
Monitoring/IR handoff: PASS/FAIL + on-call

Exceptions: <scope, owner, approval, expiry>
Residual risks: <owner, mitigation, due date>
Decision: APPROVE / BLOCK / CONDITIONAL
Approved at UTC: <timestamp>
```

Không đưa credential hoặc dữ liệu nhạy cảm vào biên bản. Nếu có `CONDITIONAL`, phải nói rõ vì sao ngoại lệ được chấp nhận, ai chịu rủi ro và điều kiện hết hạn.

## 21. Những nhầm lẫn phổ biến

**“Mọi lỗi xảy ra trong Pod là lỗi của Developer.”** Sai. Kubelet/CRI, CNI, CSI, kernel, cloud IAM hoặc admission có thể là nguyên nhân; App là chủ sản phẩm nhưng không mặc nhiên có quyền sửa node.

**“Mọi file bị sửa trên host đều là lỗi của Platform.”** Không đầy đủ. PodSpec có thể yêu cầu hostPath RW; App phải bỏ yêu cầu sai và Platform phải enforce/khôi phục host.

**“Security là người thực hiện toàn bộ hardening.”** Sai. Security đặt baseline, quản rủi ro, policy và điều phối; App/Platform cần thực thi phần có khả năng kiểm soát.

**“Image được ký và scan PASS thì workload an toàn.”** Chưa đủ. Privileged, hostPath, IAM hoặc CNI cấu hình sai vẫn nguy hiểm.

**“Namespace là sandbox mạnh như một máy ảo riêng.”** Không. Namespace scope API/resource, không tự tạo isolation mạng/kernel/storage tuyệt đối.

**“RBAC kiểm soát quyền đọc file PVC trong container.”** Không trực tiếp. RBAC là Kubernetes API authorization; filesystem phụ thuộc UID/GID, ACL, mount, CSI và kernel.

**“NetworkPolicy được API nhận tức CNI chặn lưu lượng.”** Không. Phải kiểm chứng CNI hỗ trợ, policy selection và traffic thực, kể cả ngoại lệ link-local/node.

**“Managed cluster tức vendor vá mọi node và chịu trách nhiệm image CVEs.”** Không. Cần xem node mode/SLA; workload và image thường do tổ chức quản.

**“runAsNonRoot bảo đảm không có quyền đặc biệt.”** Không. Process có thể có capabilities khác, supplementary groups hoặc host mounts; phải kiểm thực tế.

**“readOnlyRootFilesystem làm mọi volume read-only.”** Không. hostPath/PVC/emptyDir có mount flags riêng.

**“Runtime socket gắn read-only là API read-only.”** Sai. Unix socket có thể nhận các phương thức quản trị nếu client đủ quyền.

**“Rebuild image đã vá được kernel/CRI CVE.”** Sai. Node image/runtime phải được vá hoặc reprovision theo runbook.

**“Một ticket có nhiều người được CC tức đã có Accountable.”** Không. Cần người được quyền quyết định, deadline và bằng chứng nghiệm thu cụ thể.

**“Chỉ cần chạy thử một Pod healthy là cả cluster an toàn.”** Không. Cần test policy negative, CNI/CSI, node pools, admission, IAM và hồi phục.

## 22. Câu hỏi tự kiểm tra và đáp án

1. Vì sao nên phân chia trách nhiệm theo người khai báo, thực thi, kiểm chứng thay vì vị trí file?
2. Ai sửa dependency CVE trong image?
3. Ai xử lý kernel/CRI vulnerability trên worker node?
4. Developer khai báo `runAsNonRoot`; thành phần nào thực thi UID thực tế?
5. Vì sao chữ ký image không thay Pod Security Admission?
6. `PodSecurityAdmission warn` có chặn Pod vi phạm Restricted không?
7. Vì sao Node `Ready=True` chưa chứng minh workload security PASS?
8. Nếu NetworkPolicy đã được tạo nhưng egress vẫn mở, đội nào cần xem xét?
9. Vì sao namespace không tự ngăn traffic sang namespace khác?
10. ServiceAccount RBAC và cloud IAM workload role khác nhau ở đâu?
11. UID 10001 có tự ngăn SSRF không?
12. Khi hostPath RW xuất hiện trong Pod, các vai trò nào cần tham gia?
13. Root filesystem read-only có làm mount hostPath RW tự trở thành RO không?
14. Mount Docker/containerd socket `:ro` có đảm bảo chỉ được inspect không?
15. Nếu backup hạ tầng đạt SLO nhưng dữ liệu ứng dụng không khôi phục được, ai chịu trách nhiệm?
16. Tại sao App và Platform đều cần negative test cho admission?
17. Nếu server-side dry-run của Pod privileged được chấp nhận, cần kiểm tra gì?
18. Khi image scanner báo package CVE và runtime node cũng có CVE, nên xử lý chung thế nào?
19. Với managed cluster, nghĩa vụ nào thường vẫn thuộc người sở hữu workload?
20. Exception cho hostPath nên có những giới hạn và dữ liệu quản trị nào?
21. Khi điều tra incident, nên liên kết những định danh nào?
22. Có thể kết luận credential đã lộ chỉ vì một Pod cố gọi cloud metadata không?
23. Nếu app đã sửa URL validation nhưng CNI vẫn không enforce, có được đóng SSRF finding không?
24. Điều kiện để công nhận release đạt bảo mật end-to-end là gì?

**Gợi ý đáp án:**

1. Khai báo và enforcement nằm ở các nhóm khác nhau; cần trách nhiệm có thể hành động và đo.
2. App/Release, phối hợp Security và base-image owner.
3. Platform/Node SRE hoặc vendor theo hợp đồng quản lý node.
4. Kubelet/CRI/OCI runtime/Linux kernel theo cấu hình.
5. Chữ ký kiểm artifact; admission kiểm Pod policy và quyền deployment.
6. Không, warn đưa ra cảnh báo, khác enforce.
7. Node còn có app CVE, IAM, CNI, CSI, privileged/hostPath và cấu hình sai.
8. Platform/CNI owner, phối hợp App (flow policy) và Security.
9. Namespace không tự là firewall; cần CNI segmentation và runtime controls.
10. Một loại cấp quyền Kubernetes API, một loại quyền cloud resource/API.
11. Không; mạng egress và chính sách fetcher quyết định request.
12. App/agent owner, Platform/node, Security và data owner nếu host bị ảnh hưởng.
13. Không; mount riêng có quyền riêng.
14. Không; filesystem mount RO không giới hạn phương thức API trên socket.
15. App/data owner xác định/kiểm nghiệp vụ RPO/RTO, Platform/Storage vận hành phục hồi; tìm gap giữa hai bên.
16. Một phía sửa PodSpec, một phía phải chứng minh enforcement không cho bypass.
17. PSA enablement, labels, exemptions, version, policy engine và admission scope.
18. Song song rebuild image và patch node/runtime, phối hợp deadline/risk/security.
19. Image, PodSpec, RBAC/IAM và data protection theo shared-responsibility.
20. Exact path, namespace/SA/node, access mode, owner, approval, expiry, audit, test.
21. Pod UID, image digest, nodeName, namespace, ServiceAccount/role, request ID, timestamp UTC.
22. Chưa; cần evidence về response, credential/session use và cloud audit.
23. Chưa hoàn toàn nếu risk model đòi egress enforcement; phải chứng minh cả hai lớp.
24. Artifact, workload, platform, runtime, network/storage/IAM và recovery controls cùng PASS.

## 23. Tài liệu tham khảo chính thức

Các nguồn để đối chiếu chính sách theo phiên bản Kubernetes/cloud/runtime được sử dụng:

- [Kubernetes — Cluster Architecture](https://kubernetes.io/docs/concepts/architecture/) — Control plane, kubelet, node responsibilities.
- [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — CRI/kubelet boundary.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Enforce/warn/audit và namespace labels.
- [Kubernetes — Configure Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — Runtime UID/GID/caps/seccomp.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Isolation semantics và CNI.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Kubernetes API authorization.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Workload identities trong cluster.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — hostPath, emptyDir, PVC.
- [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit/forensics.
- [Docker — Build Best Practices](https://docs.docker.com/build/building/best-practices/) — Image build hygiene.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Image digests và OCI artifacts.
- [Sigstore](https://docs.sigstore.dev/) — Image signing, identity và provenance.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — Hardening nhiều lớp.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — Application Container Security Guide.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes) — Audit security baseline theo phiên bản.
- [AWS Shared Responsibility Model](https://aws.amazon.com/compliance/shared-responsibility-model/) — Trách nhiệm giữa khách hàng và cloud provider.
- [Azure Shared Responsibility](https://learn.microsoft.com/en-us/azure/security/fundamentals/shared-responsibility) — Phạm vi quản lý trong Azure.
- [Google Cloud Shared Responsibility](https://cloud.google.com/architecture/framework/security/shared-responsibility-shared-fate) — Shared responsibility/shared fate.

**Ghi nhớ:** Bảo mật container không kết thúc ở image và bảo mật hạ tầng không chỉ bắt đầu khi Pod được schedule. **App sở hữu nhu cầu và artifact; Platform vận hành lớp thực thi; Security/IAM xác định giới hạn và kiểm chứng; vendor cung cấp phần managed theo hợp đồng.** Trách nhiệm rõ nghĩa là **mọi kiểm soát có owner, mọi điểm giao có evidence và mọi sự cố có runbook xuyên lớp**, không phải đẩy lỗi qua lại giữa các nhóm.