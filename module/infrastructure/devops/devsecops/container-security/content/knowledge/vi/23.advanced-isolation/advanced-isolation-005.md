# Node riêng, taint, toleration và giới hạn của lập lịch

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Xây dựng tư duy bảo mật container xuyên suốt quá trình build, phân phối và chạy workload: image design, vulnerability scanning, SBOM, registry, Linux privileges, secrets, Pod/Kubernetes policies, runtime monitoring và ứng phó sự cố.  
> **Chương:** Cách ly nâng cao.  
> **Chủ đề:** Dành node hoặc node pool riêng cho workload nhạy cảm; kết hợp `taints`, `tolerations`, `nodeSelector` và `nodeAffinity`; hiểu đầy đủ **giới hạn bảo mật của Kubernetes scheduling**.  
> **Môi trường minh họa:** Kubernetes cluster nhiều node pools, namespaces `team-a`, `team-b`, `security-lab`; node labels và registry `example.invalid` chỉ là ví dụ. Lệnh ghi trạng thái node, tạo Pod/Namespace hay scale node pool **chỉ dùng trong cluster lab được cho phép**. Không áp taint vào node production, node control-plane hoặc node chạy workloads quan trọng để thử nghiệm.

## 1. Tình huống mở đầu: Toleration không tạo vùng an toàn

Một tổ chức chạy hai loại workload: API thông thường và bộ xử lý dữ liệu tài chính có quyền truy cập dữ liệu nhạy cảm. Platform team dành một node pool riêng cho bộ xử lý, gắn taint:

```text
sensitive=true:NoSchedule
```

Deployment tài chính có toleration tương ứng. Nhóm vận hành kết luận rằng “chỉ các Pod tài chính mới có thể vào node pool nhạy cảm”.

Kết luận đó chưa đúng. Một developer của nhóm thông thường, nếu có quyền tạo Pod đủ rộng và không có policy chặn, có thể khai **toleration giống hệt**. Toleration không chứng thực danh tính tenant hay chủ sở hữu workload; nó chỉ nói scheduler rằng Pod được phép **chịu** một taint. Hơn nữa, toleration không buộc Pod tài chính phải chạy trên node nhạy cảm: nếu không có `nodeAffinity` hoặc `nodeSelector` ràng buộc, Pod có thể được đặt ở node khác.

Những sự cố có thể xuất hiện:

1. Pod dữ liệu nhạy cảm được phép chạy ở node pool không đủ kiểm soát.
2. Pod không đáng tin biết taint key/value và thêm toleration để chạy cùng node pool.
3. Một cluster administrator hoặc kubelet có quyền đặc biệt tác động đến việc gán node.
4. Một node đã bị xâm nhập có thể quan sát hoặc can thiệp vào workload của những Pod trên node tùy mức compromise.
5. Taint `NoExecute` được thêm hoặc xóa thiếu kế hoạch, gây eviction và outage.
6. Autoscaler không thêm đúng node pool hoặc thiếu labels/taints, khiến Pods Pending.

**Câu hỏi chính:** Dùng node riêng để giảm nguy cơ, nhưng phải cần những lớp nào ngoài scheduling để bảo vệ thực sự?

## 2. Kết quả học tập và tiêu chí nghiệm thu

Sau bài học, người học có thể:

- Phân biệt node isolation, node pool, tenant isolation, security boundary và placement preference.
- Giải thích filter/score trong Kubernetes scheduler và sự khác biệt giữa placement với runtime enforcement.
- Phân biệt ba hiệu ứng taint: `NoSchedule`, `PreferNoSchedule` và `NoExecute`.
- Viết `tolerations` chính xác; nhận diện wildcard/`Exists` và effect bị bỏ trống.
- Kết hợp `taints` để đẩy Pod không phù hợp ra và `nodeAffinity` để kéo workload được phép vào node đã duyệt.
- Hiểu `nodeSelector`, required/preferred node affinity, `IgnoredDuringExecution` và các giới hạn khi labels thay đổi.
- Xác định rủi ro khi labels có thể bị kubelet/người dùng không đáng tin thay đổi; thiết kế trusted isolation labels.
- Phân tích `spec.nodeName`, DaemonSets, static Pods, custom schedulers và các đường không qua scheduler mặc định.
- Hiểu taints về node conditions, `tolerationSeconds`, eviction và tác động của node failure.
- Đánh giá topology spread, pod anti-affinity, taints và autoscaler với các mục tiêu availability, compliance và isolation khác nhau.
- Viết manifest Pods/Deployments/Namespaces minh họa dành node riêng và quy tắc admission bảo vệ.
- Thiết kế threat model cho nhóm tài chính, GPU workload, ML inference, secret-bearing apps và untrusted build jobs.
- Tạo test matrix cho positive/negative placement, bypass simulation, upgrades, DR và node scale-out.
- Thiết kế runbook thay đổi taints/labels, incident response khi phát hiện Pod sai node và checklist kiểm chứng.

### 2.1. Phạm vi không được hứa quá

Node riêng là một **lớp giảm chia sẻ hạ tầng**. Nó không chứng minh ứng dụng không chứa CVE, không thay image signing/provenance, không tự hạn Linux capabilities, không thay RBAC, không tự mã hóa dữ liệu và không thay một cơ chế sandbox/hypervisor thực sự.

## 3. Threat model: muốn cách ly khỏi ai?

Trước khi chọn node pool, phải xác định đối thủ và ranh giới tin cậy:

| Đối thủ/sự cố | Mục tiêu hoặc đường tấn công | Scheduling hỗ trợ được gì? | Còn cần gì? |
|---|---|---|---|
| Pod tenant khác bị RCE | Khai thác kernel/host chung | Giảm co-location theo node | Kernel patch, seccomp/LSM, sandbox, runtime detection |
| Developer tenant khác | Tạo Pod tự khai toleration và nodeSelector | Taints đơn lẻ **không ngăn** | RBAC, admission policy, trusted identity |
| Compromised kubelet/node | Đọc memory/runtime/volumes, tác động workload node | Không bảo vệ Pod khỏi node đã compromise | Node attestation/patch, key isolation, dedicated infrastructure |
| Người dùng có quyền patch Node | Đổi labels/taints để thu hút Pods | Cơ chế scheduling dựa metadata | Node authorizer/NodeRestriction, RBAC, audit |
| System DaemonSet | Chạy trên nhiều node, có host mounts | DaemonSet có semantics riêng | System component ownership, image trust, policy |
| Availability incident | Node failure khiến Pod Pending hoặc bị evict | Spread/affinity/autoscaling hỗ trợ | PDB, capacity planning, DR |
| Supply-chain compromise | Push image sai hoặc container độc hại | Không đánh giá image | Signature, SBOM, admission, registry IAM |

### 3.1. Ba mục tiêu dễ nhầm

- **Placement isolation:** Pod A thường không được xếp lên node pool B.
- **Privilege isolation:** Pod A không thể đọc host resources/secrets của Pod B.
- **Failure isolation:** Sự cố node của một nhóm không làm gián đoạn nhóm khác.

Taints, affinity và topology chủ yếu giải quyết **placement**, gián tiếp giúp failure blast radius. Privilege isolation phải đến từ các lớp Kubernetes, Linux, node, IAM, storage và network khác.

### 3.2. Câu hỏi phải trả lời trước khi kiến trúc

1. “Node riêng” có nghĩa một node dành cho một Pod, một service, một namespace hay cả team?
2. Pod từ tenant khác có thể tự tạo toleration/nodeAffinity không?
3. Người nào được quản lý node labels/taints, NodePools/NodeClasses, machine autoscaling?
4. Nếu kubelet hoặc cloud admin bị chiếm, các bí mật đang có trên node bị ảnh hưởng đến đâu?
5. Workload có đang dùng hostNetwork, hostPath, runtime socket hoặc node IAM role không?
6. Có bắt buộc tài nguyên/dữ liệu nằm trên phần cứng hoặc region cụ thể không?
7. Nếu không còn node hợp lệ, Pod phải Pending hay được phép chạy ở pool khác?
8. Incident response thu hồi node access/rotate credentials và rebuild bằng cách nào?

## 4. Kubernetes scheduler quyết định vị trí ra sao?

Trong luồng phổ biến, người dùng/controller tạo Pod chưa được gán node. Scheduler xem các nodes khả dụng, loại những node không đáp ứng điều kiện bắt buộc và chọn node phù hợp theo scoring/plugins. Kubelet ở node được gán mới thực hiện pull image và chạy containers.

```mermaid
flowchart LR
    Request["Pod API request"]
    Admit["Authentication / RBAC / admission"]
    Queue["Unscheduled Pod"]
    Filter["Scheduler filters: affinity, taints, resources, constraints"]
    Score["Score eligible nodes and select"]
    Bind["Bind Pod to node"]
    Kubelet["Kubelet + CRI start containers"]
    Observe["Observe actual node / runtime"]
    Request --> Admit --> Queue --> Filter --> Score --> Bind --> Kubelet --> Observe
```

### 4.1. Admission và scheduler là hai ranh giới khác nhau

Admission quyết định PodSpec có được chấp nhận, theo danh tính/ngữ cảnh và các policies. Scheduler dựa vào PodSpec đã được chấp nhận và metadata node để tìm vị trí. **Một Pod đã được API chấp nhận không bảo đảm nó sẽ được lập lịch hoặc runtime chạy thành công.**

### 4.2. Filter khác Score

- **Filter/required constraint:** node không đáp ứng thì không phải candidate.
- **Score/preference:** node được ưu tiên, nhưng vẫn có thể chọn node khác nếu không có điều kiện bắt buộc chặn.
- **Preemption:** trong một số trường hợp scheduler có thể giải quyết thiếu capacity theo priority/preemption; đây không phải cách vượt các required constraints hợp lệ.
- **Bind:** gắn Pod vào node; scheduler không chạy tiến trình ứng dụng.

### 4.3. Sau scheduling, vị trí không được kiểm lại liên tục theo mọi ràng buộc

Nhiều scheduling rules như required node affinity kiểu `IgnoredDuringExecution` quyết định ở thời điểm đặt Pod; đổi label node sau khi Pod đã chạy không tự đẩy Pod ra. Đừng coi placement rule là runtime monitor hoặc eviction policy.

## 5. Dành node riêng: nhiều lớp phải phối hợp

Một kiến trúc cho workload nhạy cảm thường có:

```mermaid
flowchart TD
    N["Dedicated node pool"]
    L["Trusted node labels"]
    T["Taint prevents ordinary pods"]
    A["Required node affinity attracts sensitive workload"]
    P["Admission limits who may use affinity/tolerations"]
    R["RBAC restricts Node/Namespace mutations"]
    H["Pod Security + node/runtime hardening"]
    M["Audit actual placement and node changes"]
    N --> L --> T
    L --> A
    T --> P
    A --> P
    P --> R --> H --> M
```

**Không thiếu một nửa của cặp chính:** Taint nói ai *có thể bị loại*; nodeAffinity/nodeSelector nói workload *phải tới pool nào*. Và cả hai cần policy quyết định **ai được phép yêu cầu** những trường đó.

### 5.1. Dedicated node pool có thể có nhiều cách triển khai

- Nodes riêng theo team hoặc project.
- Nodes riêng theo security tier (sensitive vs general).
- Nodes riêng cho untrusted CI builds.
- Nodes riêng cho GPU/hardware workloads.
- Nodes riêng cho platform agents có host privileges.
- Nodes riêng theo zone/region hoặc compliance boundary.

Lưu ý: GPU node pool cũng có thể chứa private model weights hoặc credentials; đừng chỉ bảo vệ nhóm “production finance”.

### 5.2. Node riêng khác cluster riêng

Một dedicated node pool vẫn có thể chia sẻ Kubernetes API server, etcd, network infrastructure, admission controllers, cluster admins, cloud IAM và container registry. Nếu threat model yêu cầu ngăn control-plane/admin cross-tenant, có thể cần **cluster/account/region riêng** hoặc hardware isolation mạnh hơn.

### 5.3. Ranh giới node là ranh giới có điều kiện

Tại cùng node, Pods thường chia sẻ kernel/runtime và node identity. Khi tách pool, giảm khả năng một compromised app tenant khác cùng node, nhưng vẫn phụ thuộc kubelet, kernel, CNI, CSI, host security và roles của operator.

## 6. Taint là gì? Key, value và effect

Một taint có cú pháp thường gặp:

```text
<key>=<value>:<effect>
workload-class=sensitive:NoSchedule
maintenance=true:NoExecute
gpu=true:PreferNoSchedule
```

Node có thể có nhiều taints. Scheduler kiểm những taints không được Pod toleration tương ứng; semantics khác nhau theo effect.

### 6.1. `NoSchedule`

Taint `NoSchedule` ngăn scheduler mặc định đặt **Pod mới không tolerates** lên node. Nó **không** tự evict những Pods đã chạy trước khi thêm taint.

**Dùng khi:** ngăn Pods thông thường vào pool dành riêng, trong khi cần giữ workloads hiện hữu để chuyển đổi từ từ.

### 6.2. `PreferNoSchedule`

Đây là một *soft rule*: scheduler sẽ cố tránh node cho Pods không tolerates, nhưng có thể vẫn đặt chúng ở đó khi cần dựa trên các scoring constraints khác. Không dùng `PreferNoSchedule` làm security boundary.

**Dùng khi:** preference/cost optimization, capacity shaping hoặc migration ít rủi ro hơn.

### 6.3. `NoExecute`

Taint `NoExecute` ảnh hưởng cả scheduling Pods mới và **eviction** đối với các Pods đã chạy nhưng không tolerates, tùy các điều kiện liên quan. Với toleration khớp taint, Pod có thể tiếp tục chạy; với `tolerationSeconds`, Pod có thể chỉ chịu trong một khoảng thời gian.

**Dùng khi:** cần cơ chế đẩy workloads không còn được phép khỏi node, nhưng phải thận trọng với availability/PDB/node conditions và thực thi eviction cụ thể.

### 6.4. Bảng so sánh hiệu ứng

| Effect | Pod mới không tolerates | Pod đang chạy không tolerates | Tính chất |
|---|---|---|---|
| `NoSchedule` | Scheduler tránh/không xếp lên | Không tự evict | Hard scheduling constraint |
| `PreferNoSchedule` | Scheduler cố tránh | Không tự evict | Soft preference |
| `NoExecute` | Không cho scheduling thông thường | Có cơ chế taint-based eviction | Scheduling + execution-time effect |

`NoSchedule`/`PreferNoSchedule` không phải chính sách quá trình chạy. Với `NoExecute`, cách eviction của cluster có thể liên quan taint eviction controller, node lifecycle controller và các cấu hình Kubernetes version; kiểm thực tế.

## 7. Toleration là gì? Permission để chịu taint, không là lệnh đặt Pod

Một Pod muốn được scheduler đặt vào node có taint `workload-class=sensitive:NoSchedule` có thể khai:

```yaml
tolerations:
  - key: "workload-class"
    operator: "Equal"
    value: "sensitive"
    effect: "NoSchedule"
```

Cấu hình đó chỉ **cho phép** Pod không bị loại bởi *taint tương ứng*. Không yêu cầu scheduler chọn node sensitive, không chứng minh caller có quyền security tier và không gỡ các constraints khác như resources, node affinity hoặc pod affinity.

### 7.1. Khớp taint có ý nghĩa gì?

- `key`: khóa taint.
- `operator: Equal`: so khớp khóa và giá trị.
- `operator: Exists`: phù hợp với key bất kể value; không nên dùng rộng nếu không cần.
- `effect`: nếu khai, chỉ tương ứng effect đó; nếu bỏ trống có thể match mọi effect cùng key.
- `value`: dùng với Equal theo syntax.

### 7.2. Không tự động “cấp quyền” vì có toleration

Scheduler không truy vấn một external IAM service để xác thực rằng `spec.tolerations` được viết bởi finance team. Nếu ai có quyền tạo Pod thì có thể gửi trường toleration bất kỳ, trừ khi admission/authorization policy hạn.

### 7.3. Nhiều taints, nhiều tolerations

Pod cần chịu **mọi taint chưa được toleration** theo effect tương ứng để được placed. Một toleration khớp một taint không xóa các taints khác. Kubernetes xử lý bằng cách lọc các taints đã được toleration trước khi áp effect của phần còn lại.

### 7.4. Những tolerations vô tình quá rộng

```yaml
# KHÔNG dùng cho Pods ứng dụng mặc định: rất rộng.
tolerations:
  - operator: "Exists"
```

Với key/effect bỏ trống, biểu thức này có thể tolerates rất nhiều taints, làm mất ý nghĩa cách ly các pools và các taints về node conditions. Không copy mẫu này từ Helm chart mà chưa review.

## 8. Matrix matching: đúng key/value/effect mới có ích

Giả sử node có:

```text
workload-class=sensitive:NoSchedule
capacity=reserved:PreferNoSchedule
maintenance=true:NoExecute
```

| Toleration của Pod | Match điều gì? | Lưu ý |
|---|---|---|
| Equal key `workload-class` value `sensitive` effect `NoSchedule` | Taint sensitive | Chưa match maintenance NoExecute |
| Equal key `workload-class` value `general` | Không match sensitive | Không được scheduler đặt do taint NoSchedule |
| Exists key `workload-class` effect `NoSchedule` | Mọi value của key đó ở NoSchedule | Rộng hơn Equal |
| Equal key `workload-class` value `sensitive` effect rỗng | Mọi effect của key đó | Có thể match effect tương lai |
| Exists với key rỗng, effect rỗng | Wildcard rộng | Không dùng cho app tùy tiện |
| Equal `maintenance=true` effect `NoExecute`, `tolerationSeconds: 120` | Chịu maintenance NoExecute có hạn | Còn các taints khác phải xét |

### 8.1. `Exists` hợp lệ không đồng nghĩa nên dùng

`Exists` hữu ích khi nhiều value được phép theo mục đích cụ thể, nhưng làm acceptance surface rộng và khó audit. Với strict tenant isolation, ưu tiên key/value/effect chính xác và admission allowlist.

### 8.2. Effect không khai

Không khai effect trong toleration có thể match taint cùng key/value với các effects khác nhau. Điều đó có thể vô tình cho phép Pod chịu `NoExecute` trong tương lai. Review chart defaults và test negative case.

## 9. `nodeSelector`, nodeAffinity và toleration bổ sung nhau

`nodeSelector` là ràng buộc đơn giản bằng các nhãn của Node. `nodeAffinity` hỗ trợ biểu thức linh hoạt hơn và có dạng bắt buộc/ưu tiên.

### 9.1. `nodeSelector`

```yaml
nodeSelector:
  nodepool.example.invalid/class: "sensitive"
```

Scheduler mặc định chỉ chọn nodes có label tương ứng. Nhưng nếu label có thể bị sửa bởi actor không tin cậy, nó không phải identity/attestation của node. Và `nodeSelector` **không** ngăn Pods khác chọn node này.

### 9.2. NodeAffinity bắt buộc

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: nodepool.example.invalid/class
              operator: In
              values: ["sensitive"]
```

Required affinity bắt buộc node phù hợp **khi scheduling thông thường**. `IgnoredDuringExecution` nói rằng nếu label node đổi sau đó, Pod đang chạy không tự bị evict chỉ vì node affinity không còn đúng.

### 9.3. NodeAffinity ưu tiên

```yaml
affinity:
  nodeAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        preference:
          matchExpressions:
            - key: nodepool.example.invalid/class
              operator: In
              values: ["sensitive"]
```

Đây là preference; nó **không** đảm bảo sensitive workload luôn ở sensitive pool. Nếu muốn yêu cầu không chạy trên general nodes, dùng required affinity/selector và kiểm admission.

### 9.4. Cặp “repel + attract”

- **Repel:** Taint trên node `workload-class=sensitive:NoSchedule` đẩy Pods thiếu toleration.
- **Attract/Require:** Sensitive Pod dùng required nodeAffinity với trusted label `nodepool.example.invalid/class=sensitive`.
- **Authorize:** Admission chỉ cho service identities đã duyệt dùng cả hai trường.
- **Verify:** Monitor actual `spec.nodeName` và node identity/labels, không dừng ở YAML expected.

## 10. Manifest Pod nhạy cảm: hai ràng buộc cùng tồn tại

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: finance-worker-lab
  namespace: security-lab
spec:
  serviceAccountName: finance-runtime
  tolerations:
    - key: "workload-class"
      operator: "Equal"
      value: "sensitive"
      effect: "NoSchedule"
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: nodepool.example.invalid/class
                operator: In
                values:
                  - sensitive
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: registry.example.invalid/finance/worker@sha256:<approved-digest>
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Không apply nguyên văn:** registry, image digest, ServiceAccount và trusted label là placeholders; chỉ dùng node pool/namespace lab được cấp quyền, thay image bằng approved digest đã verify. Pod còn có các yêu cầu ứng dụng, volumes, resources, secret/access controls và RuntimeClass tùy threat model.

### 10.1. Phân tích hai mặt

Pod **chỉ** đặt toleration có thể chạy trên general node vì không có yêu cầu node label. Pod **chỉ** đặt nodeAffinity sensitive có thể được đặt trên sensitive node nếu taint không chặn; nhưng các Pods khác không bị đẩy ra. Thiết kế đúng kết hợp cả hai và policy kiểm quyền sử dụng.

### 10.2. PSS Restricted ở đây là bổ trợ

`runAsNonRoot`, seccomp và drop ALL giảm attack surface nếu app bị khai thác; chúng **không** kiểm đúng node pool. Placement và runtime privilege là hai kiểm soát riêng.

### 10.3. Nếu cluster không có node phù hợp

Pod sẽ Pending/Unschedulable thay vì tự động chuyển sang general nodes khi có required constraints và taint requirements. Đây là hành vi tốt cho isolation nhưng có rủi ro availability: cần capacity, autoscaler và DR plan cho pool tương ứng.
## 11. Trusted node labels: ai được gắn nhãn “nhạy cảm”?

Required nodeAffinity chỉ đáng tin khi label dùng cho quyết định được cấp bởi actor đáng tin và không bị kubelet/tenant không đáng tin giả mạo.

### 11.1. Vì sao label bình thường có thể không đủ?

Node labels là metadata. Nếu một principal có quyền `patch nodes` hoặc một kubelet bị chiếm có thể tự thay các labels được phép, scheduler có thể tin một Node đã bị gắn nhãn `sensitive` dù phần cứng/host hardening không đáp ứng yêu cầu. Đây là rủi ro **node impersonation hoặc label spoofing**, không phải lỗi của phép so khớp affinity.

### 11.2. Node authorizer và NodeRestriction

Kubernetes cung cấp **Node authorizer** cùng **NodeRestriction admission plugin** để giới hạn những thao tác kubelet được thực hiện, bao gồm các nhãn node bị bảo vệ. Một mẫu trusted label được tài liệu Kubernetes dùng cho node isolation có dạng:

```text
example.com.node-restriction.kubernetes.io/sensitive=true
```

Đây là một **nhãn ví dụ** với qualified name/prefix bảo vệ theo NodeRestriction; không đủ chỉ copy chuỗi tên. Cần xác minh Node authorizer và NodeRestriction được bật, labels do platform admins hoặc trusted provisioning controllers thiết lập và identity kubelet không thể tùy ý sửa chúng.

### 11.3. Phân biệt trusted identity và tên label “đẹp”

Một label `security-tier=restricted` do bất kỳ tenant nào có quyền patch Node tạo ra không đạt trust boundary. Ngược lại, dùng một label với protected prefix cũng chưa đủ nếu platform automation, cloud operator hoặc cluster-admin bị compromise.

### 11.4. Provisioning cần có bằng chứng

Với node nhạy cảm, platform team nên giữ inventory: instance/VM identity, node pool, zone, OS/AMI image, bootstrap config, patch baseline, runtime config, attestation khi có, taints và trusted labels. Label gắn sau khi node được kiểm ở provisioning pipeline, không phải một chuỗi tùy ý được workload yêu cầu.

## 12. Quyền thay taints và labels là quyền có tác động bảo mật

Node taints và labels không tự bảo vệ khỏi actor đủ quyền sửa chúng. Cần kiểm:

| Đối tượng | Quyền nhạy cảm | Rủi ro |
|---|---|---|
| Node resources | `patch`, `update` nodes | Gỡ taints, thêm labels cho node sai |
| Pod resources | `create`, `update` workload templates | Thêm toleration/affinity để chọn pool |
| Binding resources | `create pods/binding` hoặc cơ chế tương đương | Có thể tác động gán node ngoài scheduling thông thường |
| DaemonSets | `create/patch daemonsets` | Tạo node-wide workloads; DaemonSet có tolerations đặc biệt |
| Namespace | `patch` namespaces | Hạ policy/giới hạn workload nếu không bảo vệ |
| Admission policy | `patch/update` webhook/policy bindings | Nới authorization cho node pools |
| Cloud node pool/IAM | Quản lý NodeGroup/NodePool, instance roles | Thêm nodes/đổi IAM/taints/labels ở nguồn |
| Node host | SSH/SSM, kubelet, CRI socket | Vượt phạm vi API scheduling |

### 12.1. RBAC không đủ để xác thực workload thuộc tenant nào

RBAC có thể hạn `create pods` theo namespace, nhưng nó không mặc định giới hạn trường `spec.tolerations[]` theo người gọi hoặc business owner. Muốn chỉ workloads được duyệt sử dụng sensitive pool, cần admission policy/webhook hoặc workflow đặt resource ở nơi chỉ actor trusted triển khai được.

### 12.2. Audit thay đổi metadata node

Ghi identity, request time, Node name/UID, old/new labels, old/new taints, change ticket và downstream effect. Một node mất taint hoặc bị gắn nhầm trusted label có thể thay đổi cả quyết định scheduling tương lai.

### 12.3. Không dùng label/toleration như secret

Keys/values trong taints/labels không phải credential. Người có thể xem node metadata hoặc manifest có thể biết `sensitive=true`; cấu trúc này phải an toàn **ngay cả khi attacker biết giá trị**. Secret hóa key/value không thay admission authorization.

## 13. Các đường bỏ qua kỳ vọng của scheduler

Một số đường triển khai không đi qua luồng chọn node mặc định, nên cần threat model riêng.

### 13.1. `spec.nodeName`: trực tiếp chỉ định node

Một Pod có `spec.nodeName` có thể bypass Kubernetes scheduler mặc định. Khi Pod được gán trực tiếp, các taints `NoSchedule` và `PreferNoSchedule` không được scheduler mặc định dùng để chặn việc chọn node; `NoExecute` vẫn có thể gây eviction nếu Pod không tolerates.

```yaml
# KHÔNG APPLY: minh họa rủi ro bỏ qua scheduler mặc định.
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-direct-node-binding
  namespace: security-lab
spec:
  nodeName: sensitive-node-01
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
```

Hạn ai được tạo Pods chỉ định `nodeName` và dùng validating admission để từ chối hoặc kiểm có ủy quyền đặc biệt. Không dùng quy tắc “chỉ cần taint, mọi Pod chắc chắn không vào node đó”.

### 13.2. Static Pods

Kubelet có thể quản lý **static Pods** từ manifest đặt trên node theo cơ chế node-level. Chúng không được scheduler thông thường chọn node vì đã gắn với kubelet cụ thể. Taints không phải access control cho người có quyền chỉnh static Pod files. Bảo vệ host filesystem, kubelet config và node administration.

### 13.3. Custom scheduler và các API permissions khác

Kubernetes hỗ trợ `spec.schedulerName` và các scheduler profiles/extensions. Một scheduler tùy chỉnh hoặc actor có quyền bind Pods cần tuân theo chính sách lựa chọn node; không mặc định mọi extension đều áp dụng cùng plugins như default scheduler. Kiểm authentication/RBAC, scheduler profiles, admission và effective Node bindings.

### 13.4. Kết luận đường vượt qua

**Taint là logic lập lịch, không phải kiểm soát host admission của kubelet độc lập cho mọi Pod.** Kiểm cả quyền trực tiếp chỉ định node, static Pods, DaemonSets, scheduler extensions và node administrators.

## 14. DaemonSet: vì sao Pod hệ thống có thể xuất hiện trên node tainted?

DaemonSet dùng để chạy agent gần như mỗi node đủ điều kiện, ví dụ CNI, CSI, log/metrics/telemetry. Kubernetes DaemonSet controller tạo Pods theo điều kiện riêng; một số tolerations được thêm tự động cho các taints về node conditions, và đối với một số cấu hình có thêm các tolerations phù hợp để đảm bảo agents hoạt động.

### 14.1. Không suy “mọi DaemonSet tự chịu mọi custom taint”

DaemonSet Pods **không mặc nhiên tolerates mọi custom key/value**. Với taint riêng `workload-class=sensitive:NoSchedule`, kiểm manifest DaemonSet và tolerations cụ thể; đồng thời kiểm admission và scheduler behavior đúng Kubernetes version.

### 14.2. DaemonSet cần review security đặc biệt

Một agent có hostPath/privileged cùng capabilities mạnh có thể tiếp cận secrets và resources của nhiều Pods trên node. Dù thuộc namespace platform, nó vẫn có thể là cầu nối từ một pool sang pool khác nếu DaemonSet trải trên toàn cluster.

### 14.3. Tách agents theo trust tiers khi cần

- Đặt nodeSelector/affinity cho DaemonSet vào node pool đúng.
- Cấp ServiceAccount RBAC tối thiểu.
- Pin image digest và kiểm signer/provenance.
- Review hostPath mounts, runtime socket, privileged, hostNetwork.
- Kiểm CNI/CSI/metrics endpoints và network egress.
- Hạn ai có quyền update DaemonSet templates.
- Audit actual DaemonSet placement và custom tolerations.

### 14.4. System agents có thể là lý do dùng node/cluster riêng

Nếu threat model cho rằng một cluster-wide privileged DaemonSet không được tin cậy trên sensitive pool, taint thôi không giải quyết; cần cấu hình DaemonSet scope hoặc tách cluster/agent trust boundary.

## 15. Node conditions và taints mặc định của Kubernetes

Kubernetes có thể dùng các taints gắn với node conditions như `node.kubernetes.io/not-ready`, `node.kubernetes.io/unreachable`, `node.kubernetes.io/memory-pressure`, `node.kubernetes.io/disk-pressure`, `node.kubernetes.io/pid-pressure`, `node.kubernetes.io/network-unavailable` hoặc `node.kubernetes.io/unschedulable` theo node state, controller, version và effect cụ thể.

### 15.1. Không dùng custom sensitive taint thay cho node health

Taints `NoSchedule` cho security pool và condition taints phục vụ các mục đích khác nhau. Khi một node NotReady, Pod có toleration sensitive không tự vô hiệu cơ chế eviction của condition taints. Pod cần chịu những taints tương ứng nếu muốn hành vi đặc biệt.

### 15.2. Tolerations mặc định cho NotReady/Unreachable

Trên nhiều Kubernetes clusters, Pods thông thường được bổ sung tolerations `NoExecute` cho `node.kubernetes.io/not-ready` và `node.kubernetes.io/unreachable` với `tolerationSeconds` khoảng 300 giây, trừ khi explicit config/controller behavior thay đổi. Đây là mặc định có thể cấu hình và phụ thuộc cluster; không xem “300 giây” là bảo đảm tuyệt đối của mọi cài đặt.

### 15.3. Network partition và eviction

Khi control plane không liên lạc node, Node condition và NoExecute taints có thể xuất hiện. Một Pod có thể bị đánh dấu cần eviction ở control plane, nhưng node mất kết nối chưa chắc dừng process ngay. Việc này quan trọng với split-brain, stateful workloads và credential revocation; cần thiết kế fencing/lease/health checks.

### 15.4. Ưu tiên kiểm node health trước khi đụng custom taint

Một Pod Pending có thể do `MemoryPressure`/`DiskPressure`, không phải do sensitive taint. Gỡ custom security taint để “fix Pending” có thể mở sai node pool mà vẫn không giải quyết underlying condition.

## 16. `NoExecute` và `tolerationSeconds`: timebox không giống quyền vĩnh viễn

Một toleration cho phép Pod ở lại một thời gian nhất định sau khi taint `NoExecute` xuất hiện:

```yaml
tolerations:
  - key: "maintenance"
    operator: "Equal"
    value: "true"
    effect: "NoExecute"
    tolerationSeconds: 120
```

Nếu taint vẫn còn sau thời gian đó, hệ thống có thể evict Pod theo taint-based eviction semantics. Nếu không đặt `tolerationSeconds` cho toleration khớp NoExecute, Pod có thể được phép chịu taint đó lâu dài theo thiết kế.

### 16.1. Không hiểu `tolerationSeconds` là TTL của Pod

Nó là khoảng chịu **một NoExecute taint phù hợp**; không tự hết hạn Pod hay xoá container khi không có taint tương ứng. Nó cũng không phải security session TTL hoặc ServiceAccount credential TTL.

### 16.2. Khi nào NoExecute là công cụ vận hành?

- Node maintenance cần dọn workloads theo nhóm.
- Node bị suy giảm điều kiện sức khỏe và controller cần evict Pods.
- Di chuyển workloads khỏi một pool đã bị thu hồi trust sau quy trình incident.
- Tác động dự kiến lên các Pods đã chạy cần được cân nhắc.

### 16.3. Rủi ro lớn

Thêm `NoExecute` sai key/value vào pool production có thể evict nhiều Pods cùng lúc. Với StatefulSets, databases, critical controllers và service backends, có thể gây outage, mất availability và khởi động lại không đúng capacity. Thử nghiệm dry-run bằng policy simulator, canary node hoặc lab; không thêm trực tiếp để kiểm “cho biết”.

## 17. Taints có áp hồi tố không? Phân biệt theo effect

Tình huống: một node đang chạy 8 Pods. Operator thêm `workload-class=sensitive:NoSchedule`.

- Các Pods hiện hữu **không tự bị evict chỉ vì NoSchedule**.
- Pods mới không tolerates bị scheduler mặc định tránh node đó.
- Pods đã chạy có thể tiếp tục tồn tại cho tới khi bị rescheduled/restarted/evicted bởi nguyên nhân khác.

Nếu thay bằng `NoExecute`, các Pods không tolerates có thể chịu cơ chế eviction; độ trễ và xử lý thực tế phụ thuộc controllers, node state và cấu hình.

### 17.1. Không tuyên bố “node đã sạch” sau khi thêm NoSchedule

Một node được taint để dành cho sensitive workload có thể vẫn đang chạy Pods general từ trước. Trước khi nhận workload nhạy cảm, cần **inventory actual Pods, drain/recreate theo kế hoạch** và xác nhận node empty/approved co-residents. Đừng chỉ nhìn Node spec taints.

### 17.2. `IgnoredDuringExecution` có cùng vấn đề “existing Pods”

Nếu trusted label của node đổi từ `sensitive` sang `general`, Pods có required node affinity kiểu IgnoredDuringExecution có thể vẫn chạy trên node đó. Cần reconcile placement và dùng migration/node decommission runbook. Không nhầm với effect NoExecute.

### 17.3. Khi nào cần drain?

`kubectl drain` giúp eviction có quản trị khi chuẩn bị bảo trì/migration; nhưng có thể gặp PodDisruptionBudget, DaemonSets, static Pods hoặc local data và không phải một security eviction guarantee. Cần plan riêng cho StatefulSets, data replication và filesystem integrity. Không chạy drain trên node production chỉ để thử bài.

## 18. PodDisruptionBudget (PDB) không tự bảo đảm cô lập hay không outage

PDB mô tả mức khả dụng tối thiểu/giới hạn disruptions cho **một số voluntary eviction flows**; nó không thay node placement, admission authorization, host security và không ngăn mọi sự kiện như node failure, pressure hoặc taint-related eviction tùy cơ chế.

### 18.1. Dùng PDB đúng chỗ

- Hạn mức pod eviction chủ động khi drain và một số thao tác bảo trì.
- Phối hợp rolling update, replica count và topology spread.
- Lập kế hoạch số replicas tối thiểu trên nhiều nodes/zones.

### 18.2. Trường hợp PDB không giải cứu được

Nếu chỉ có một node sensitive và node đó chết, PDB không tạo ra node mới. Nếu ứng dụng có required affinity bắt buộc sensitive pool nhưng pool hết capacity, Pods vẫn Pending dù có PDB. Nếu một NoExecute policy gây eviction không tuân đầy đủ kỳ vọng PDB ở workflow cụ thể, vẫn có thể bị gián đoạn.

### 18.3. Không dùng `NoExecute` để “ép PDB làm việc”

Để bảo trì có kiểm soát, ưu tiên cordon/drain theo runbook và kiểm PDB, controller/node behavior. Chỉ dùng NoExecute khi hiểu tác động và có capacity replacement.

## 19. Topology spread và pod anti-affinity: availability khác security isolation

Một hệ thống có thể cần replicas trải đều theo node/zone để giảm single point of failure, đồng thời chỉ cho chạy trong node pool nhạy cảm. Hai mục tiêu này cần phối hợp.

### 19.1. Topology spread

`topologySpreadConstraints` có thể hạn skew giữa các topology domains như `topology.kubernetes.io/zone` hoặc `kubernetes.io/hostname`. Tùy `whenUnsatisfiable` (ví dụ `DoNotSchedule` hoặc `ScheduleAnyway`), đây là hard/soft scheduling behavior. Nó không xác minh tenant identity.

### 19.2. Pod anti-affinity

`podAntiAffinity` có thể tránh xếp các Pods có labels tương ứng lên cùng node/zone, giúp giảm tương tác hoặc failure correlation. Nhưng nó phụ thuộc labels Pod, các namespaces được xét và plugin semantics; không thay Pod Security hoặc node trust.

### 19.3. Dùng chung với required node affinity

Ví dụ: cả hai replicas **phải** nằm trong sensitive pool và **nên** ở hai nodes/zones khác nhau. Nếu sensitive pool chỉ có một node và hard anti-affinity cấm co-location, replica thứ hai sẽ Pending. Điều này có thể đúng về policy nhưng ảnh hưởng availability; cần capacity planning.

### 19.4. Không coi topology labels là chứng thực vật lý

Zone/region labels giúp scheduler hiểu topology nhưng không tự chứng minh dữ liệu đang được mã hóa, đạt compliance hoặc không vượt region ở backend storage/network. Với yêu cầu data residency nghiêm ngặt, cần cloud region restrictions, storage policies và evidence khác.

## 20. Dedicated node pool và cloud IAM/host identity

Một node pool riêng vẫn thường có node IAM role, instance metadata, kubelet credentials, registry pull identity và CSI/CNI agents. Các quyền đó có thể ảnh hưởng tất cả Pods trên node.

### 20.1. Node IAM role thường là shared authority

Nếu node role có quyền đọc bucket chứa dữ liệu tài chính và Pods general vẫn có thể chạy trên node đó, cần xét khả năng workload có thể tiếp cận metadata/credentials qua network hoặc host compromise. Không dùng taint như biện pháp duy nhất bảo vệ node credentials; bật workload identity, bảo vệ metadata endpoints, giới hạn node IAM và node OS hardening.

### 20.2. Node filesystem/cache có dữ liệu

Container layers, runtime logs, image pull credentials, mounted volumes và kubelet state có thể tồn tại trên host. Dành node cho một trust tier giảm co-location, nhưng vẫn phải bảo vệ disk encryption, local storage cleanup, kubelet/CRI sockets và lifecycle khi decommission nodes.

### 20.3. Privileged agents là một đường cross-tenant

Một DaemonSet đặc quyền có thể chạy trên general và sensitive pools; nếu bị compromise, nó có thể tiếp cận cả hai nhóm node. Taints có thể hạn *placement*, nhưng security posture của agent và cloud IAM là yếu tố quyết định.

### 20.4. Khi nào cần cluster/account riêng?

Nếu không thể chấp nhận cluster-admin chung, system agents chung, shared control plane hoặc node IAM trust, cần đánh giá separate clusters/accounts, sandboxed runtime hoặc dedicated hardware. Dedicated node pool **không** hứa tách biệt khỏi các actors có quyền quản lý cluster.
## 21. Cluster Autoscaler, Karpenter và node pool elasticity

Dedicated pool không hữu ích nếu lúc cần scheduler không có node đủ điều kiện. Kubernetes Cluster Autoscaler hoặc node provisioning systems như Karpenter có thể bổ sung capacity theo Pods Pending, nhưng chúng có cơ chế/phiên bản/provider-specific logic riêng.

### 21.1. Autoscaler không tạo phép màu

Một Pod có required nodeAffinity chỉ nhận nodes `sensitive` và tolerates taint sensitive; nếu node pool template không có trusted label/taint tương ứng, autoscaler có thể không chọn đúng pool hoặc tạo node không match yêu cầu. Cần cấu hình cả nguồn provisioning, node registration và kubelet bootstrap.

### 21.2. Điều kiện cần kiểm

| Tầng | Vấn đề | Dấu hiệu |
|---|---|---|
| Node group template | Không khai trusted labels/taints | Autoscaler không biết pool match |
| Cloud quota | Không tạo được instance | Pending kéo dài, provisioning error |
| Instance capacity | Zone/instance type hết capacity | Thất bại scale-out |
| Bootstrap | Node mới thiếu CNI/CSI/labels | Node NotReady hoặc Pod Unschedulable |
| Admission | Pod không qua Pod Security/ImagePolicy | Không tới scheduler |
| Pod affinity | Required constraints quá chặt | Không có eligible node |
| Tolerations | Thiếu/nhầm effect | Untolerated taint |
| Resources | GPU, CPU, memory, ephemeral storage thiếu | Insufficient resources |
| Topology spread | Không đủ zones/domains | DoNotSchedule Pending |
| Data locality | PVC zone/node binding khác | Volume node affinity conflict |

### 21.3. Test thật với node mới

Một Pod thành công trên node cũ không chứng minh node pool có thể scale-out. Test dùng node mới chưa có image cache (theo kế hoạch lab/staging), kiểm đúng node labels/taints, registry credentials, security profiles, workload identities và storage/network paths.

### 21.4. Không tự hạ isolation khi thiếu capacity

Đổi required node affinity thành preferred hoặc bỏ taint để “cho chạy” có thể đưa workload nhạy cảm sang general pool. Với security requirements cứng, trạng thái **Pending** có thể là fail-safe; cần capacity buffer, standby zone hoặc DR pool **cũng thỏa kiểm soát**, không dùng fallback không đáng tin.

## 22. Dedicated pool và chiến lược high availability

Dành riêng một node cho mọi workload nhạy cảm có thể giảm co-location, nhưng tạo single point of failure nếu node duy nhất hỏng.

### 22.1. Ba bài toán phải cân bằng

- **Confidentiality/isolation:** không chạy trên general pool.
- **Availability:** còn nodes/zones hợp lệ khi sự cố.
- **Capacity/cost:** đủ tài nguyên mà không giữ thừa quá nhiều.

Một thiết kế tốt có nhiều sensitive nodes cùng được cấp trusted labels và taints, spread replicas trong pool, giới hạn node resources và có monitoring/scale-out.

### 22.2. Ví dụ topology spread trong pool nhạy cảm

```yaml
# Fragment nằm trong Pod spec; dùng cùng required nodeAffinity đã phê duyệt.
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: finance-worker
```

Bản này yêu cầu các điều kiện Kubernetes topology spread tương ứng, có thể khiến Pod Pending khi không đủ eligible domains. Phải kết hợp với correct Pod labels, pool capacity và autoscaler; **không** tự bảo đảm các Pod chạy ở đúng pool nếu thiếu required node affinity.

### 22.3. PDB và replica scheduling

Một Deployment có 3 replicas, PDB và topology spread giúp giảm tác động một số disruptions, nhưng không có ý nghĩa khi mọi nodes sensitive cùng nằm ở một failure zone. Cần review topology thật, storage replication và data residency.

### 22.4. Thay đổi maintenance theo đợt

Không thêm `NoExecute` lên cả pool hoặc drain hàng loạt. Chia node canary, giữ capacity, kiểm critical Pods và SLO. Nếu đây là pool sensitive, recovery nodes cũng phải có trust labels được xác minh và host hardening.

## 23. Runbook khi muốn gắn taint và đưa node vào pool nhạy cảm

### 23.1. Trước khi thay đổi

1. Xác định Node/NodePool ID, owner, cloud instance ID và cluster context.
2. Kiểm signed/approved node image, kubelet/runtime versions, kernel patch và security profiles.
3. Đánh giá node đang có Pods nào, volumes/Secrets/agents gì.
4. Xác định source-of-truth labels/taints ở provisioning controller.
5. Xác minh cluster RBAC, Node authorizer/NodeRestriction và admission.
6. Chọn taint effect `NoSchedule` hoặc `NoExecute` đúng mục tiêu.
7. Xác định required affinity và admission rules của workloads.
8. Kiểm autoscaler/new node, quota và zone capacity.
9. Chuẩn bị backup capacity, PDB/drain workflow và rollback.
10. Ghi change ticket và phương án kiểm actual placement.

### 23.2. Cần “làm sạch” co-resident Pods

Nếu node đang có Pod general, chỉ thêm `NoSchedule` không buộc chúng rời đi. Chuyển node vào sensitive pool phải có kế hoạch drain/recreate, xác minh không còn workload không được duyệt, scrub local data khi cần và kiểm host integrity trước khi nhận sensitive Pods.

### 23.3. Lệnh quản trị minh họa trong lab

```bash
# CHỈ chạy trên node lab dùng một lần, đã được phê duyệt.
# Tên node là ví dụ; không nhắm vào node production.
kubectl taint nodes lab-node-1 \
  workload-class=sensitive:NoSchedule

kubectl get node lab-node-1 \
  -o jsonpath='{.spec.taints}{"\n"}'

# Chỉ label node lab theo quy trình platform, không tự coi nhãn này trusted.
kubectl label node lab-node-1 \
  nodepool.example.invalid/class=sensitive --overwrite
```

Đây là **lệnh thay đổi tài nguyên cluster**; chỉ chạy khi operator có quyền và đã biết tác động tới workloads. Lệnh `kubectl taint` với key đã tồn tại có thể báo conflict tùy cú pháp; dùng declarative NodePool config/source-of-truth khi vận hành thật.

### 23.4. Không biến thao tác thủ công thành policy bền vững

Nếu node provisioning controller tái tạo node mà không có taint/label, cấu hình thủ công có thể biến mất. Lưu labels/taints trong template được review và kiểm actual nodes mới.

### 23.5. Rollback không đơn giản là gỡ taint

Nếu Pod nhạy cảm đã chạy, gỡ taint sẽ cho Pod general vào node về sau. Khi downgrade pool, drain sensitive workloads theo change control, dọn data/credentials, xét node image rebuild, rồi mới mở pool. Không dùng gỡ taint làm phương án chữa thiếu capacity mặc định.

## 24. Kết hợp Pod Security Standards và RuntimeClass để giảm host risk

Node placement và Pod privilege là hai lớp bổ sung. Trên sensitive pool, chỉ đặt Pod đúng nơi chưa đủ; nếu Pod chạy privileged hoặc mount runtime socket, nó vẫn có thể ảnh hưởng node.

### 24.1. Những trường Pod cần review

- `securityContext.privileged`, `allowPrivilegeEscalation` và Linux capabilities.
- `hostNetwork`, `hostPID`, `hostIPC`.
- `hostPath`, kubelet/containerd/Docker socket mounts.
- `runAsNonRoot`, `runAsUser`, seccomp, AppArmor/SELinux.
- ServiceAccount token, Kubernetes RBAC và Secret volumes.
- `automountServiceAccountToken`, cloud metadata/network egress.
- Init containers, sidecars, ephemeral debug containers.
- Image registry, digest, signer, SBOM/scan và provenance.

### 24.2. PSS Restricted không xác minh node placement

PodSecurityAdmission có thể enforce Restricted trong namespace, nhưng không mặc định biết Pod phải ở node `sensitive`. Admission riêng phải xác thực toleration/affinity và node selectors. Ngược lại, NodeAffinity đúng cũng không làm Pod tự thành Restricted.

### 24.3. RuntimeClass sandbox có thể bổ trợ

Sandbox runtimes (ví dụ gVisor/Kata khi được cluster hỗ trợ) có thể giúp cô lập kernel hoặc giảm rủi ro chia sẻ host, nhưng không tự thay chính sách image source, Secrets RBAC hoặc node identity. `RuntimeClass` cũng có thể có scheduling configuration; kiểm tương tác với NodeAffinity/taints và quotas đúng version.

### 24.4. Khi threat model mạnh hơn node pool

Nếu tenant không tin cậy có thể khai thác cùng control plane/system agents/cluster-admin, hãy cân nhắc separate clusters/accounts, sandboxed VM isolation hoặc dedicated hardware theo risk assessment. Node riêng là cơ chế quản trị rủi ro, không phải cam kết đa tenant an toàn tuyệt đối.

## 25. Admission policy: chỉ workload được duyệt mới được dùng sensitive pool

Một policy an toàn nên dựa vào **identity/namespace/service account** và PodSpec; không dựa vào việc “kẻ khác sẽ không biết taint key”.

### 25.1. Intent của policy

```yaml
# POLICY INTENT PSEUDOCODE — KHÔNG PHẢI schema Kubernetes/Gatekeeper/Kyverno hợp lệ.
sensitive_pool_admission:
  allowed_sources:
    namespaces: ["finance-prod"]
    serviceAccounts: ["finance-runtime"]
    deploymentControllers: ["approved-gitops"]
  requires:
    toleration:
      key: workload-class
      value: sensitive
      effect: NoSchedule
    requiredNodeAffinity:
      key: example.com.node-restriction.kubernetes.io/sensitive
      value: "true"
    imageDigestPinned: true
    podSecurity: restricted
  deny:
    - unauthorized_toleration
    - unauthorized_sensitive_node_label_selector
    - nodeName_for_untrusted_workloads
    - unreviewed_schedulerName
    - privileged_host_mounts
  audit:
    - actor
    - namespace
    - pod_uid
    - selected_node
    - change_ticket
```

Đây là **mô tả yêu cầu**, không apply trực tiếp. Khi chọn ValidatingAdmissionPolicy/webhook/Gatekeeper/Kyverno, phải dùng schema và capabilities đúng version; cần test cả caller identity, ServiceAccount semantics và controller mutation.

### 25.2. Bảo vệ cả Pod và controller templates

Một actor có thể sửa Deployment, Job, StatefulSet, DaemonSet hoặc CronJob để controller tạo Pods chứa toleration mới. Nếu policy chỉ kiểm Pod do người dùng trực tiếp tạo, cần hiểu controller identity, admission chain và quyết định allow/deny trên Pod create lẫn template updates để không có bypass.

### 25.3. Protect `nodeName` và custom scheduler paths

Nên có rule cấm hoặc hạn `spec.nodeName` với untrusted users/PodSpec và kiểm `schedulerName`, cùng RBAC trên Pod bindings. Không để một caller “lách scheduler” làm admission checks vô nghĩa.

### 25.4. Admission không tự biết host đã an toàn

Ngay cả policy so đúng trusted label, việc node đạt security baseline cần được cấp bởi node provisioning/hardening workflow đáng tin và được đối chiếu runtime. Admission phải dựa trên inventory/labels có nguồn tin cậy; không coi một user-supplied label là proof.
## 26. So sánh controls trong kiến trúc node dành riêng

| Control | Cấm người khác vào pool? | Buộc app vào pool? | Bảo vệ sau khi app chạy? |
|---|---|---|---|
| Node taint NoSchedule | Đối với Pods không tolerates qua scheduler | Không | Không |
| Toleration Equal | Không, chỉ cho Pod chịu taint | Không | Không |
| Required nodeAffinity | Không cấm Pod khác | Có tại scheduling khi node label đúng | Không tự evict khi label đổi |
| Preferred nodeAffinity | Không | Không đảm bảo | Không |
| `NoExecute` taint | Tác động scheduling và eviction cho non-tolerating Pods | Không | Có cơ chế eviction giới hạn, không thay host security |
| Admission giới hạn Pod tolerations/affinity | Có thể cấm unauthorized workload yêu cầu | Có thể bắt buộc đúng spec | Không tự giám sát node compromised |
| Trusted labels + NodeRestriction | Giúp bảo vệ node metadata chống kubelet spoofing phù hợp cấu hình | Hỗ trợ quyết định node đúng | Không tự bảo vệ khỏi cluster admin/host compromise |
| PSS Restricted | Không quyết định node | Không | Hạn privilege ở Pod runtime |
| Node IAM/host hardening | Không trực tiếp placement | Không | Giảm blast radius của compromise |
| Runtime sandbox/VM isolation | Không trực tiếp placement | Phụ thuộc RuntimeClass/scheduling | Có thể tăng isolation tùy implementation |
| NetworkPolicy/identity | Không placement | Không | Hạn traffic/API access |
| Runtime telemetry | Không | Không | Phát hiện hành vi/placement drift |

**Không có một dòng nào một mình là “security boundary hoàn chỉnh”.** Chọn lớp theo threat model và xác minh bằng tests.

## 27. Scheduler constraints và quyền ưu tiên: tránh nhầm vận hành với bảo mật

Kubernetes có nhiều trường scheduling trông tương tự nhưng tạo kết quả khác:

### 27.1. `priorityClassName`

Priority class giúp scheduler xét mức ưu tiên/preemption theo cluster configuration. Nó không xác thực tenant identity và không cấp phép Pod dùng sensitive node. Một Pod được ưu tiên cao vẫn phải đáp ứng required nodeAffinity và taints qua scheduler mặc định.

### 27.2. Resource requests

`resources.requests.cpu/memory` có thể ảnh hưởng scheduling capacity. Đặt requests quá thấp có thể làm node overcommit và DoS; đặt quá cao làm Pending. Resource requests không tạo security isolation khỏi Pod khác cùng node.

### 27.3. Pod affinity/anti-affinity

Pod anti-affinity có thể tránh co-locate các Pods với labels được chọn. Nếu rule là `preferred` thì không bảo đảm, nếu `required` thì có thể gây Pending khi không có domain hợp lệ. Nó không khóa user có quyền tạo Pod khác nếu không có admission.

### 27.4. Taints được cộng dồn

Node có `workload-class=sensitive:NoSchedule` nhưng cũng có `node.kubernetes.io/memory-pressure:NoSchedule` có thể vẫn không đủ điều kiện cho Pod finance nếu Pod không tolerates taint pressure hoặc thiếu resources. Đừng coi chỉ taint sensitive đã đảm bảo scheduling thành công.

## 28. Quan sát vị trí thực tế: expected vs actual

Mục tiêu audit không phải chỉ thấy `spec.tolerations`. Cần biết Pod đã ở node nào, node đó có còn thuộc trusted pool không, và có Pods trái phép cùng node không.

### 28.1. Các trường cần quan sát

- Pod UID, namespace, ownerRef, ServiceAccount, image digest.
- `spec.nodeName`, `spec.schedulerName` và Pod conditions.
- `spec.tolerations`, required/preferred nodeAffinity và nodeSelector.
- Node labels/taints, Node UID, cluster/zone/node pool identity.
- Node condition `Ready`, `MemoryPressure`, `DiskPressure`.
- Controller/Helm/CI source commit, admission policy decision.
- RuntimeClass, PodSecurity context và Secret/volume usage metadata.
- Thời điểm node/pod mutations, assignment/eviction và replacement.

### 28.2. Lệnh read-only cho cluster được phép

```bash
kubectl -n security-lab get pods -o wide
kubectl get nodes --show-labels
kubectl get nodes -o custom-columns=NAME:.metadata.name,TAINTS:.spec.taints
kubectl -n security-lab get pod finance-worker-lab \
  -o jsonpath='{.spec.nodeName}{"\n"}'
```

`kubectl get nodes --show-labels` có thể dài và chứa thông tin hạ tầng; không đăng public mà không redaction. Đừng chạy `kubectl get secret -o yaml` để kiểm node isolation.

### 28.3. Cần đối chiếu actual placement

Nếu Pod có required node affinity sensitive nhưng node label bị đổi, Pod có thể vẫn chạy do `IgnoredDuringExecution`. Alert khi actual node không đáp ứng current trusted label/identity hoặc node có unapproved co-residents, kể cả khi Pod hiện không Pending.

### 28.4. Audit Node patches và Pod bindings

Kết hợp Kubernetes API audit cho Nodes, Pods, bindings, Namespace/GitOps changes và cloud node-pool events. Một Pod chuyển pool vì đợt upgrade có thể hợp lệ; cần ticket/owner để phân biệt drift với tấn công.

## 29. Ma trận kiểm thử placement và security authorization

| Test | Input | Kỳ vọng |
|---|---|---|
| 1 | General Pod, không toleration, sensitive node NoSchedule | Scheduler không chọn sensitive node |
| 2 | Finance Pod có toleration sensitive nhưng không affinity | Có thể chạy node general → **không đạt strict placement** |
| 3 | Finance Pod required affinity sensitive nhưng không toleration | Sensitive node có taint → Pending |
| 4 | Finance Pod có cả hai, có capacity | Chọn sensitive node hợp lệ |
| 5 | Tenant B tự thêm toleration sensitive | Admission DENY khi không được duyệt |
| 6 | Tenant B tự thêm required affinity sensitive | Admission DENY hoặc thiếu quyền dùng pool |
| 7 | Untrusted Pod khai `spec.nodeName` sensitive node | Admission DENY; không chỉ dựa scheduler |
| 8 | NoSchedule được thêm sau khi general Pod đang chạy | General Pod có thể còn trên node → cần migration |
| 9 | NoExecute taint và Pod không tolerates | Eviction behavior theo configuration |
| 10 | Affinity label node bị đổi sau khi Pod chạy | Pod có thể không tự evict; detect drift |
| 11 | DaemonSet platform agent có toleration/affinity | Chỉ nodes được duyệt, RBAC/image trusted |
| 12 | Sensitive pool hết capacity | Pod Pending, không chạy ở general pool |
| 13 | Autoscaler tạo node mới | Node có trusted label, taint, profiles và IAM đúng |
| 14 | Node NotReady/Unreachable | TolerationSeconds/eviction theo policy được đo |
| 15 | Pod image chưa cache | Auth, signature, registry/mirror và runtime đều hoạt động |
| 16 | Node bị compromise | Runbook cô lập/rebuild/rotate; không tin taint khôi phục host |

### 29.1. Negative test phải phân biệt nguyên nhân

Nếu Pod không chạy vì image tag không tồn tại hoặc cluster hết CPU, đó không chứng minh sensitive taint/admission đã từ chối. Để test security gate cần ghi rõ policy/field/actor và evidence tương ứng.

### 29.2. Đừng test trên production sensitive node

Một test tạo Pod đặc quyền, ép `nodeName` hoặc thêm `NoExecute` có thể ảnh hưởng node thật. Dùng disposable node pool/namespace, test policy simulator hoặc review manifest offline. Không gỡ NoSchedule rồi restore mà không kiểm những Pods được tạo trong khoảng trống.

## 30. Troubleshooting: Pod Pending, scheduler không đặt đúng node

Khi Pod Pending, nhiều nguyên nhân có thể cùng tồn tại. Không tự sửa bằng wildcard toleration.

| Triệu chứng/event | Nguyên nhân có thể | Hướng kiểm an toàn |
|---|---|---|
| `untolerated taint` | Thiếu key/value/effect chính xác | Node taints và Pod tolerations |
| `node(s) didn't match Pod's node affinity/selector` | Labels không khớp hoặc trusted node thiếu | Node identity/labels; Pod required rules |
| `Insufficient cpu/memory` | Không đủ capacity | Requests và node allocatable |
| `node(s) were unschedulable` | Cordon/node state | Node spec.unschedulable và maintenance |
| Volume node affinity conflict | PV zone/node constraints | PVC/PV/StorageClass topology |
| Pod topology spread constraints | Thiếu eligible domains | topologyKey, skew, label selectors |
| `NoExecute` eviction | Pod không tolerates hoặc hết tolerationSeconds | Taints/effects, audit eviction |
| Node `NotReady`/`Unreachable` | Kubelet/network issue | Node health/conditions |
| ImagePullBackOff sau bind | Registry credential/transport issue | Pod events, CRI, registry IAM |
| PodSecurity Forbidden | API admission trước scheduler | PSA/admission errors |
| Autoscaler không tạo node | Node template/quota/capacity | Autoscaler/provisioner events |
| General Pod vào sensitive pool bất thường | Wildcard toleration, nodeName hoặc label drift | Audit PodSpec/admission/bind path |
| Finance Pod chạy trên general node | Có toleration nhưng thiếu required affinity | Pod template và actual node |
| DaemonSet ở node nhạy cảm | Special tolerations/host agent scope | DaemonSet template/controller |

### 30.1. Cách đọc sự kiện

```bash
kubectl -n security-lab describe pod finance-worker-lab
kubectl -n security-lab get events \
  --sort-by=.metadata.creationTimestamp
kubectl get node lab-sensitive-1 \
  -o jsonpath='{.spec.taints}{"\n"}{.metadata.labels}{"\n"}'
```

Các lệnh là read-only nếu đã có quyền. `describe`/annotations có thể chứa nội dung nội bộ; không paste vào ticket công khai khi chưa redaction.

### 30.2. Các bước chẩn đoán

1. Pod đã được API accepted hay bị RBAC/admission deny?
2. Pod có `spec.nodeName` chưa, do scheduler hay direct assignment?
3. Required node affinity/selector dùng label nào, node nào thật sự match?
4. Có taint nào chưa được toleration?
5. Node conditions, scheduling disabled, CPU/memory/GPU và zone có phù hợp?
6. Autoscaler/NodePool có thể provision đúng template không?
7. Có PVC topology/anti-affinity/spread constraint cản trở?
8. Nếu đã bind, lỗi ở image pull, runtime hoặc application chứ không phải scheduler?
9. Sau sửa, có làm yếu isolation policy không? Kiểm admission/RBAC.
10. Ghi final Pod→Node mapping và regression test.

### 30.3. Sửa đúng lỗi, không gỡ ranh giới

Nếu sensitive Pod Pending vì không có sensitive nodes, tạo/khôi phục approved capacity. Không bỏ required affinity để workload chạy trên node general. Nếu general Pod bị NoSchedule, không thêm toleration sensitive để chạy cho nhanh; dùng general pool tương ứng.
## 31. Quy trình thiết kế node isolation theo lớp kiểm soát

### 31.1. Bước 1 — Chọn security objective rõ ràng

Ví dụ: “Pods tài chính được xử lý customer secrets chỉ được thực thi trên nodes do platform provision, có disk encryption, runtime profile, approved CNI/CSI và node IAM scope dành riêng.” Không đặt mục tiêu mơ hồ “finance dùng node riêng cho an toàn hơn”.

### 31.2. Bước 2 — Xác định actor được tin

- Ai được thay NodePool/NodeClass/template, taint và trusted labels?
- Ai được deploy Pod/Deployment/DaemonSet và sửa schedulerName/nodeName?
- Ai được dùng admission exemptions, RoleBindings và ServiceAccounts?
- Ai được SSH/SSM vào node, đọc CRI socket và cloud node metadata?
- Ai được thay CNI/CSI/monitoring agents và host image?
- Ai cấp, rotate, revoke các secrets nằm trên node?
- Ai có khả năng thay nguồn kiểm chứng trust labels?

Nếu nhiều người không đáng tin có quyền sửa các yếu tố đó, taint và affinity không thể cung cấp isolation như kỳ vọng.

### 31.3. Bước 3 — Định nghĩa policy

1. Provisioning cấp trusted label và ghi lại bằng chứng node identity.
2. Node pool có NoSchedule taint cho sensitive workloads.
3. Sensitive Pod dùng required nodeAffinity và toleration **hẹp**.
4. Admission từ chối untrusted Pod yêu cầu sensitive toleration/affinity/nodeName.
5. PSS Restricted, image signature/digest, secrets/workload identity và NetworkPolicy vẫn được enforce riêng.
6. Node runtime/kernel/agents/metadata IAM được harden.
7. Audit node mutations, bindings, actual Pod placement và exceptions.
8. Autoscaler và DR cung cấp approved nodes có cấu hình đồng nhất.

### 31.4. Bước 4 — Kiểm failure và bypass

Phải thử Pod thiếu toleration, thiếu affinity, wrong tenant khai toleration, nodeName, custom scheduler, DaemonSet, NoExecute eviction, taint change, trusted label drift, autoscaler node mới và node compromise tabletop.

### 31.5. Bước 5 — Quyết định có cần pool riêng đủ hay không

Nếu không thể chấp nhận shared control plane, platform admins, privileged agents hoặc cloud account, cân nhắc separate clusters/accounts, dedicated hardware hoặc sandboxed runtimes theo risk assessment. Không gọi taint là cơ chế bảo vệ tuyệt đối khỏi actor ở node hoặc control plane.

## 32. Phát hiện và ứng phó khi Pod nằm sai node

### 32.1. Tín hiệu phát hiện

- Sensitive Pod đang chạy trên Node thiếu trusted label hoặc node identity sai.
- Một general Pod có mặt trong sensitive pool không nằm trong allowlist.
- Node taint hoặc label bị đổi/gỡ ngoài change window.
- Pod mới dùng wildcard toleration, nodeName hoặc custom scheduler.
- DaemonSet đặc quyền mới chạy trên sensitive nodes.
- NodePool scale-out tạo node có IAM/profile/labels khác.
- Node labels thay nhưng existing Pods không được migrate.
- Registry/CSI/host agent logs cho thấy truy cập dữ liệu cross-tier.

### 32.2. Điều tra

1. Ghi Pod UID, owner, ServiceAccount, image digest và actual node.
2. Kiểm node UID/instance ID, condition, current/prior labels và taints.
3. Đọc Pod tolerations, affinity, nodeName, schedulerName và controller template.
4. Kiểm API audit cho Node patches, Pod create/bind, GitOps, admission decisions.
5. Kiểm DaemonSets, kubelet/static Pod manifests và node administrator actions.
6. Xác định credential, PVC, secrets, network endpoints và node cache đã bị tiếp xúc.
7. Phân biệt placement defect, capacity fallback, configuration drift và compromise.

### 32.3. Containment và recovery

Nếu nghi host compromise, cô lập node/credential/network theo incident process và preserve evidence trước khi xóa; redeploy đúng approved image digest vào nodes đã kiểm trusted profile, rotate exposed credentials, rebuild node khi cần, kiểm co-residents, khôi phục admission/NodePool source-of-truth, rồi chạy lại negative placement tests.

**Không** chỉ thêm NoSchedule và kết luận node đã sạch: Pods cũ có thể vẫn tồn tại. Không đổi required affinity thành preferred nhằm giữ replica count khi security boundary bị vi phạm.

## 33. Case study 1 — Có toleration nhưng workload chạy ở node general

**Bối cảnh:** Finance Deployment có toleration `workload-class=sensitive:NoSchedule` nhưng không có required nodeAffinity. General pool nhiều CPU; sensitive pool đang bận.

### 33.1. Vì sao xảy ra?

Toleration chỉ bỏ đi một lý do loại sensitive node, không bắt scheduler phải chọn node đó. Nếu general node thỏa constraints, scheduler có thể đặt finance Pod lên general node mà không có lỗi.

### 33.2. Rủi ro

Pod chứa dữ liệu nhạy cảm có thể tiếp xúc với general node IAM/runtime/agents; cơ chế compliance dựa vào node pool bị phá. Không có admission denial nếu PodSpec không bị policy cấm.

### 33.3. Khắc phục

- Bổ sung required nodeAffinity/selector tới trusted label.
- Kiểm NodeRestriction/Node authorizer và nguồn cấp labels.
- Migration Pods đã chạy sai nơi; kiểm secrets và node data exposure.
- Admission yêu cầu finance service identity luôn dùng đúng affinity.
- Test khi sensitive pool hết capacity: Pod **Pending** thay vì chạy ở general.
- Alert actual Pod→Node mismatch, không chỉ cấu hình template.

**Bài học:** Toleration không đồng nghĩa “chỉ được chạy tại pool này”.

## 34. Case study 2 — Tenant không tin cậy tự thêm toleration

**Bối cảnh:** Một developer được tạo Pods trong namespace chung, đọc Node taints và copy toleration + node selector sensitive vào workload do họ kiểm soát.

### 34.1. Điểm đứt

Scheduler không mặc định xác thực vai trò tài chính của actor qua `spec.tolerations`. Key/value taint cũng không phải secret; một Pod được admission cho phép với constraints hợp lệ có thể chọn sensitive pool.

### 34.2. Nguy cơ

- Pod tenant khác co-locate với data-bearing workloads.
- Pod khai thác Linux/kernel/runtime/shared GPU hoặc agent host.
- Network egress/metadata/IAM có thể tạo cross-tier exposure.
- Dùng quá mức CPU/memory làm giảm availability.
- Node taint không ngăn host/runtime attacker sau khi Pod chạy.

### 34.3. Biện pháp

1. Admission whitelist identities/SA/namespaces được sử dụng sensitive tolerations.
2. Hạn quyền create Pod/patch controllers ở namespaces nhạy cảm.
3. Bảo vệ required node affinity, nodeName và custom scheduler routes.
4. Dùng trusted labels và actual placement monitoring.
5. Enforce PSS Restricted, node IAM scope, egress controls và runtime hardening.
6. Di chuyển Pod sai pool, điều tra host/data access và rotate khi cần.

**Bài học:** Không có admission authorization, taint là cơ chế điều phối chứ không phải ranh giới truy cập xác thực.
## 35. Case study 3 — `spec.nodeName` đi vòng scheduler

**Bối cảnh:** Actor có quyền tạo Pod khai `spec.nodeName: sensitive-node-01`. Pool có NoSchedule taint nhưng Pod không tolerates.

### 35.1. Điểm đứt

Khi Pod được gán trực tiếp node, default scheduler không thực hiện bước lọc NoSchedule/PreferNoSchedule cho Pod đó. Taint `NoExecute` có thể gây eviction nếu thiếu toleration, nhưng không phải cơ chế admission xác thực quyền sử dụng sensitive pool.

### 35.2. Hành động

1. Admission cấm/hạn `spec.nodeName` cho untrusted workloads.
2. Kiểm quyền `pods/binding` và custom scheduler identities.
3. Audit người gửi Pod, GitOps controller, Node ID và request path.
4. Test policy bằng schema/offline simulator hoặc sandbox, không gửi Pod bypass đến production.
5. Bảo vệ node-level static Pod files và kubelet authorization.
6. Kiểm pod actual placement thay vì dựa scheduler events đơn thuần.

**Bài học:** Không phải mọi Pod đều đi qua scheduler mặc định; node taint không tự bảo vệ mọi con đường điều khiển node.

## 36. Case study 4 — `NoExecute` làm gián đoạn toàn bộ node pool

**Bối cảnh:** Operator muốn bảo trì nodes sensitive nhưng automation thêm `maintenance=true:NoExecute` lên toàn pool thay vì xử lý từng node.

### 36.1. Tác động

Pods không có toleration phù hợp bị eviction theo cơ chế cụm; StatefulSets có thể mất quorum, controllers không có replacement capacity và autoscaler không tạo node kịp. Pods với `tolerationSeconds` khác nhau dừng theo thời điểm khác nhau, làm sự cố khó dự đoán.

### 36.2. Chương trình phòng ngừa

- Dùng canary node và capacity buffer.
- Kiểm PDB, StatefulSet quorum, PV topology, dependency ordering.
- Dùng `NoSchedule` nếu chỉ cần ngăn Pods mới.
- Xem cordon/drain theo maintenance runbook.
- Chỉ thêm NoExecute theo mục đích đã được kiểm thử.
- Alert những thay đổi NoExecute hàng loạt, đặc biệt ngoài change window.
- Có phương án rollback theo từng node và service SLO.

### 36.3. Khôi phục

Preserve audit/evidence, xác định Pods mất availability, khôi phục approved nodes, kiểm data integrity và actual placement. **Chỉ gỡ taint không tự hồi phục data, credentials hoặc quorum.**

## 37. Case study 5 — DaemonSet đặc quyền phá phân tách node tiers

**Bối cảnh:** Một log-agent DaemonSet có hostPath, node IAM và quyền truy cập runtime logs chạy trên cả general/sensitive nodes. Publisher image của agent bị compromise.

### 37.1. Vì sao dedicated pool chưa đủ?

Taint có thể tránh co-location của general application Pods, nhưng agent được phép vào host của cả hai pools và có thể đọc file/logs/credentials tùy mount permissions. Nó là đường chia sẻ tin cậy ở lớp host mà mô hình chỉ xem taints đã bỏ sót.

### 37.2. Kiểm tra

- Ai có quyền patch DaemonSet image/SA/tolerations?
- DaemonSet có wildcard tolerations hoặc auto-added node condition tolerations?
- Node selectors/affinity có giới hạn agent theo tier không?
- Agent cần hostPath/privileged thật hay có API ít quyền hơn?
- Image digest/signer/provenance được kiểm và pinned không?
- IAM/network destinations có cấp truy cập dữ liệu nhạy cảm của cả tiers không?
- Có runtime telemetry về host files, sockets và exfiltration không?

### 37.3. Khắc phục

Tách agents theo node trust tier khi thích hợp, scoped node IAM, no unnecessary host mounts, protected release pipeline, audit DaemonSet changes và incident recovery có khả năng cô lập/reimage pool sensitive.

**Bài học:** Với workload đặc biệt, quyền trên node và system agent có thể quan trọng hơn bản thân taint.
## 38. Lab A — Kiểm node taints, labels và actual Pod placement (read-only)

> **Môi trường:** cluster training có quyền đọc Nodes và namespace `security-lab`. Không sửa Node, không in Secrets.

### 38.1. Mục tiêu

Nhận diện sự khác nhau giữa node có label `sensitive`, node có taint `NoSchedule` và Pod thực sự được scheduler gán node nào.

### 38.2. Lệnh kiểm

```bash
kubectl get nodes -o wide
kubectl get nodes \
  -o custom-columns=NODE:.metadata.name,TAINTS:.spec.taints

kubectl get nodes \
  -L nodepool.example.invalid/class

kubectl -n security-lab get pods -o wide

kubectl -n security-lab get pod finance-worker-lab \
  -o jsonpath='{.spec.nodeName}{"\n"}'
```

Nếu namespace/Pod không tồn tại, lệnh trả NotFound; không tự tạo ngoài quyền được cấp. Không tin một label custom là trusted nếu chưa xác nhận NodeRestriction/platform provisioning.

### 38.3. Câu hỏi

1. Node nào có `NoSchedule` sensitive taint?
2. Node nào có label sensitive? Hai tập đó có đồng nhất không?
3. Có Pod general nào đang chạy trên sensitive node?
4. Finance Pod có required affinity hay chỉ toleration?
5. Có node condition taints khác không?
6. Ai chịu trách nhiệm phát hiện Pod nằm sai tier?

### 38.4. Đáp án và tiêu chí PASS

Node label mô tả thuộc tính, taint hạn việc đặt Pod, `spec.nodeName` là vị trí đã được gán. Kết luận đúng phải đối chiếu cả ba và trusted node identity. Nếu node label/taint không khớp, báo cấu hình drift, không sửa vội bằng việc gỡ taint.

## 39. Lab B — Tính matching của taint và toleration bằng bảng

> **Loại lab:** phân tích offline, không kết nối cluster.

### 39.1. Giả lập node

```text
Node S:
  workload-class=sensitive:NoSchedule
  maintenance=true:NoExecute
Node G:
  (không có taints riêng)
```

### 39.2. Các Pod

| Pod | Tolerations | Affinity/selector | Dự đoán |
|---|---|---|---|
| P1 | Không | Không | Không eligible trên S do NoSchedule/NoExecute |
| P2 | Equal sensitive/NoSchedule | Không | Vẫn không chịu maintenance NoExecute |
| P3 | Equal sensitive/NoSchedule; Equal maintenance/NoExecute | Không | Có thể eligible trên S, nhưng cũng có thể chọn G |
| P4 | Như P3 | Required label S | Eligible S nếu đủ điều kiện khác |
| P5 | Exists key sensitive/NoSchedule | Required label S | Không chịu maintenance NoExecute nếu chưa bổ sung |
| P6 | Exists key rỗng/effect rỗng | Không | Quá rộng, có thể chịu nhiều taints |

### 39.3. Bài tập

- Giải thích tại sao P2 không chạy được trên S dù có sensitive toleration.
- Giải thích P3 có thể chạy G.
- Giải thích vì sao wildcard toleration không nên cấp cho app thường.
- Nếu Node G bị thêm `memory-pressure:NoSchedule`, P3 có đủ điều kiện không?
- Chọn cấu hình tối thiểu cho P4, xem có cần chịu `maintenance` thật không.

### 39.4. Đáp án

Taints được xét độc lập, thiếu toleration cho NoExecute là trở ngại. Toleration không thu hẹp node candidates thành pool S. Cần required affinity. `Exists` rất rộng có thể làm mất khả năng phân biệt các loại taints; với node health nên giữ behavior an toàn theo profile cụ thể. Không tự thêm toleration maintenance chỉ để qua test.

## 40. Lab C — Tìm lỗi trong ba PodSpec fragments

> **Loại lab:** static review, không apply manifest.

### 40.1. Fragment 1: toleration nhưng không affinity

```yaml
spec:
  tolerations:
    - key: workload-class
      operator: Equal
      value: sensitive
      effect: NoSchedule
```

**Lỗi:** Cho phép chịu sensitive taint, nhưng Pod vẫn có thể chạy trên general nodes.

### 40.2. Fragment 2: required affinity nhưng thiếu toleration

```yaml
spec:
  nodeSelector:
    nodepool.example.invalid/class: sensitive
```

**Lỗi:** Buộc chọn node có label sensitive, nhưng NoSchedule taint sensitive vẫn có thể ngăn scheduler đặt Pod.

### 40.3. Fragment 3: có cả hai nhưng label không trusted

```yaml
spec:
  tolerations:
    - key: workload-class
      operator: Equal
      value: sensitive
      effect: NoSchedule
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: security-tier
                operator: In
                values: ["sensitive"]
```

**Lỗi tiềm tàng:** Label `security-tier` có thể do actor không đáng tin gắn; thiếu xác minh Node authorizer/NodeRestriction/platform ownership.

### 40.4. Nhiệm vụ

1. Sửa fragment 1 bằng required nodeAffinity.
2. Sửa fragment 2 bằng toleration hẹp.
3. Sửa fragment 3 dùng trusted label source đã được xác nhận.
4. Thêm admission policy intent hạn ai được dùng taint/label này.
5. Giải thích tại sao PSS Restricted vẫn cần thiết nhưng không thay scheduling.

### 40.5. Đáp án

Để đảm bảo placement, bắt buộc cả repel và require cùng trusted node metadata; để đảm bảo authorization, admission kiểm danh tính caller/workload. Một trường YAML đơn lẻ không đủ.

## 41. Lab D — Kiểm manifest nhạy cảm bằng server-side dry-run

> **Môi trường:** chỉ cluster `security-lab` được ủy quyền; file Pod sample dùng image digest hợp lệ, SA approved và tồn tại; **không tự tạo node/taint production**.

### 41.1. Chuẩn bị

- Platform team đã tạo một node lab có taint `workload-class=sensitive:NoSchedule` và trusted label phù hợp.
- Namespace và ServiceAccount lab tồn tại.
- Pod template đã pin approved image digest.
- Admission cho phép chính identity lab dùng sensitive pool.

### 41.2. Mẫu PodSpec

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: finance-sandbox
  namespace: security-lab
spec:
  serviceAccountName: finance-runtime
  tolerations:
    - key: workload-class
      operator: Equal
      value: sensitive
      effect: NoSchedule
  nodeSelector:
    nodepool.example.invalid/class: sensitive
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/finance/sandbox@sha256:<approved-digest>
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

`nodepool.example.invalid/class` ở đây là label **lab**, không phải nhãn chứng thực an ninh. Trong production phải thay bằng trusted label thật. Digest placeholder phải thay bằng image digest hợp lệ.

### 41.3. Kiểm an toàn

```bash
# Dùng file đã được tạo riêng trong workspace lab, không dùng production secrets.
kubectl apply --dry-run=server -f finance-sandbox.yaml

kubectl auth can-i create pods -n security-lab
kubectl -n security-lab get pods -o wide
```

Server-side dry-run kiểm API validation/admission liên quan, **không thực hiện scheduler binding hoặc image pull thật**. Để kiểm placement thực tế phải tạo Pod sau approval trong disposable lab và quan sát actual `spec.nodeName`.

### 41.4. Kết quả mong đợi

- PodSpec thỏa schema/admission chính sách của môi trường lab.
- Node selector và toleration được chấp nhận nếu identity được duyệt.
- Không thể tuyên bố Pod chắc chắn ở sensitive node chỉ vì dry-run PASS.
- Khi được tạo thật trong lab, Pod vào node phù hợp và có security context đúng; nếu Pending, đọc scheduler event.

### 41.5. Kiểm cleanup

Xóa Pod lab theo quyền sở hữu đã cấp, giữ audit nếu phục vụ lab review. Không sửa node production để thực hiện bài.

## 42. Lab E — Negative test: tenant không được duyệt tự sử dụng sensitive pool

> **Loại lab:** phân tích policy-as-code hoặc admission test trong sandbox. Không gửi bypass request lên production node.

### 42.1. Tình huống

Identity `team-b-deployer` có quyền tạo Pods trong namespace `team-b`, nhưng không được phép sử dụng sensitive node pool. Pod của actor khai:

```yaml
# PSEUDOSPEC CHO LAB NEGATIVE: không deploy production.
spec:
  tolerations:
    - key: workload-class
      operator: Equal
      value: sensitive
      effect: NoSchedule
  nodeSelector:
    nodepool.example.invalid/class: sensitive
```

### 42.2. Nhiệm vụ

1. Chỉ ra tại sao scheduler không xác minh tenant identity từ toleration.
2. Viết policy intent: deny sensitive toleration/nodeSelector nếu namespace/SA không nằm trong allowlist.
3. Thiết kế kiểm template trong Deployment, Job và trực tiếp Pod.
4. Kiểm `spec.nodeName`/`schedulerName` có guardrail không.
5. Chỉ dùng mock admission evaluator hoặc sandbox được cấp phép.
6. Ghi auth actor, policy ID, Pod UID (nếu tạo) và deny reason.

### 42.3. Đáp án

Đúng kỳ vọng là **admission DENY theo tenant authorization**, không phải đơn giản Pod Pending vì thiếu resource. Nếu request bị từ chối do malformed YAML, chưa chứng minh policy isolation hoạt động. Nếu mock policy DENY nhưng live admission không áp, production vẫn có gap cần xử lý.

### 42.4. Negative matrix bổ sung

| Identity | Toleration/affinity | Expected |
|---|---|---|
| Finance SA approved | Exact sensitive | ALLOW |
| Finance SA approved | Required general pool | DENY hoặc remediation |
| Team B untrusted | Exact sensitive | DENY |
| Team B untrusted | Wildcard Exists | DENY |
| Team B untrusted | `nodeName` sensitive | DENY |
| System DaemonSet approved | Reviewed exception | ALLOW + audit |
## 43. Lab F — Phân biệt NoSchedule và NoExecute trên Pod đang chạy

> **Loại lab:** mô phỏng bằng bảng/state machine. **Không** thêm NoExecute vào node production; không bắt buộc thay taint thật.

### 43.1. Trạng thái ban đầu

```text
Node lab-s1:
  trusted pool = sensitive
  currently hosts:
    P1 = finance pod, tolerates workload-class=sensitive:NoSchedule
    P2 = legacy general pod, no sensitive toleration
    P3 = maintenance helper, tolerates maintenance=true:NoExecute for 60s
Time T0: no custom taints
```

### 43.2. Bài tập A: thêm `workload-class=sensitive:NoSchedule`

- P1, P2, P3 đang chạy sẽ thế nào?
- Pod general mới không có toleration có vào node không?
- Taint có tự làm sạch P2 khỏi node không?
- Khi nào nên drain Node trước khi nhận sensitive data?

**Đáp án:** NoSchedule không tự evict existing Pods; general Pod mới bị default scheduler loại khỏi node; cần kế hoạch di chuyển P2 và kiểm actual co-residents.

### 43.3. Bài tập B: thêm `maintenance=true:NoExecute`

- P3 có thể chịu taint này bao lâu?
- P1/P2 có toleration tương ứng không?
- Khi NoExecute vẫn còn sau 60 giây, điều gì có thể xảy ra với P3?
- Hệ thống có đảm bảo một Pod bị “evicted” trên control plane đã ngừng chạy ngay khi node mất mạng không?

**Đáp án:** P3 có `tolerationSeconds: 60` cho taint khớp; thời gian không là Pod TTL tuyệt đối. Các Pod không tolerates có thể bị evict theo taint-based eviction; node partition có thể tạo độ trễ giữa control-plane view và process thực.

### 43.4. Báo cáo

Mô tả tác động SLO, safe maintenance sequence, approved capacity replacement và events/telemetry cần kiểm. Không thử NoExecute trên nodes shared để “xem chuyện gì xảy ra”.

## 44. Lab G — Bypass review: `nodeName`, static Pod và custom scheduler

> **Loại lab:** tabletop threat modeling, không thực thi bypass.

### 44.1. Đề bài

Một team tin rằng `sensitive=true:NoSchedule` ngăn mọi Pod vào node finance. Kẻ tấn công có thể tạo Pod với `spec.nodeName`, hoặc có quyền host-level sửa static Pod manifest.

### 44.2. Nhiệm vụ

1. Vẽ đường thông thường: API → admission → scheduler filter → bind → kubelet.
2. Đánh dấu đường bỏ qua default scheduler khi `nodeName` được set.
3. Mô tả vì sao `NoExecute` không thay một admission authorization policy.
4. Liệt kê quyền `pods/binding` và custom scheduler needs to review.
5. Liệt kê host/static Pod protections cần thiết.
6. Đề xuất một admission rule cấm untrusted Pod có `nodeName`.
7. Xác định audit events/Node/POD actual placement để phát hiện.
8. Giải thích tại sao label, taint không nên chứa secrets.

### 44.3. Kết quả mong đợi

Không được gọi NoSchedule là hard node isolation boundary. Kết quả tốt bao gồm protection của API admission, Node authorizer/NodeRestriction, host access, runtime telemetry, node selectors và monitoring.

### 44.4. Câu hỏi mở rộng

Một Pod với `schedulerName` khác có thể bypass policy không? **Đáp án:** phụ thuộc scheduler implementation và API authorization; cần review scheduler profiles/identity cùng admission. Không mặc định mọi custom scheduler đều an toàn hoặc đều bypass.

## 45. Lab H — Review DaemonSet platform agent trên sensitive node pool

> **Loại lab:** đọc manifest DaemonSet đã được platform cung cấp hoặc dữ liệu giả lập; không patch DaemonSet production.

### 45.1. Ma trận đánh giá

| Hạng mục | Câu hỏi |
|---|---|
| Owner | Platform team nào chịu trách nhiệm và approval? |
| Image | Có pinned digest, signer/provenance được tin? |
| Node scope | Required affinity/selector vào pool nào? |
| Tolerations | Có wildcard/`Exists` quá rộng hay custom sensitive tolerance? |
| SecurityContext | Privileged, hostPID, hostNetwork, capabilities, seccomp? |
| Host mounts | Chỉ đúng đường dẫn cần thiết, readOnly khi phù hợp? |
| Node/runtime socket | Có access quản trị container runtime/host? |
| ServiceAccount | RBAC và secrets được hạn không? |
| Cloud IAM | Agent có đọc dữ liệu của tenant khác không? |
| Telemetry | Có alert truy cập host files, runtime API, egress? |
| Updates | Ai được patch image/Node selectors? |
| Exception | Scope/owner/expiry và risk acceptance? |

### 45.2. Ví dụ lệnh read-only trong cluster lab

```bash
kubectl -n platform-lab get daemonsets
kubectl -n platform-lab describe daemonset log-agent
kubectl -n platform-lab get pods -o wide
```

Không paste `describe` output nguyên vẹn nếu có annotations nhạy cảm. Nếu namespace không tồn tại, thực hiện review trên manifest mẫu đã được cung cấp.

### 45.3. Bài tập

- Chỉ ra 3 quyền không cần thiết có thể bỏ.
- Xác định system agent có thể vượt từ general sang sensitive pool không.
- Đề xuất nodes và namespaces riêng cho agents nếu threat model yêu cầu.
- Thiết kế alert khi một DaemonSet image hoặc toleration thay đổi.
- Ghi test rằng general agent không xuất hiện trên sensitive nodes nếu không được duyệt.

### 45.4. Đáp án

DaemonSet automatic tolerations chỉ áp cho các điều kiện cụ thể, không là wildcard cho mọi custom taint. Nhưng một agent được phép đặt trên sensitive node có thể có host access nguy hiểm; phải review toàn bộ permissions.

## 46. Lab I — Autoscaler và workload Pending khi sensitive pool hết capacity

> **Loại lab:** mô phỏng planning hoặc staging test có phê duyệt, không scale production pool.

### 46.1. Dữ liệu tình huống

```text
Node pool sensitive:
  2 nodes, each 4 allocatable CPU
  trusted label = sensitive
  taint = workload-class=sensitive:NoSchedule
Pod finance-worker:
  requests.cpu = 2
  replicas desired = 6
  required affinity sensitive
  exact sensitive toleration
General pool:
  many free CPUs, but no sensitive labels
```

### 46.2. Nhiệm vụ

1. Đánh giá có bao nhiêu replicas có thể chạy nếu bỏ qua overhead/Pods khác.
2. Vì sao general pool dư capacity không nên được sử dụng?
3. Autoscaler cần NodePool template thế nào để scale thêm sensitive nodes?
4. Nếu cloud quota/instance type không cấp được node mới, trạng thái Pods nào phù hợp?
5. Thêm topologySpreadConstraints `DoNotSchedule` có thể làm Pending như thế nào?
6. Kiểm node IAM, trusted labels, CNI/CSI, image pull credentials trên nodes mới.
7. Đề xuất DR pool cùng compliance constraints, không mở fallback general.

### 46.3. Đáp án

Hai nodes có tổng 8 CPU allocatable nên tối đa khoảng 4 Pods requests 2 CPU nếu không có overhead/constraints khác; desired 6 cần thêm ít nhất 4 CPU allocatable và đủ topology. Số Pods chạy thực tế có thể nhỏ hơn vì resources đã dùng, topology và system agents. Nếu sensitive nodes thiếu và không scale được, **Pending là kết quả bảo toàn placement requirement**.

### 46.4. Bảng kiểm readiness

| Kiểm chứng | Trạng thái |
|---|---|
| Autoscaler tạo đúng sensitive node pool | PASS / FAIL / UNKNOWN |
| Trusted labels và taints đúng khi node Ready | PASS / FAIL / UNKNOWN |
| Node IAM role tối thiểu | PASS / FAIL / UNKNOWN |
| Approved registry/image digest pull thành công | PASS / FAIL / UNKNOWN |
| Required affinity có hiệu lực | PASS / FAIL / UNKNOWN |
| Replica spread/availability đạt | PASS / FAIL / UNKNOWN |
| General fallback không xảy ra | PASS / FAIL / UNKNOWN |

## 47. Lab J — Tabletop: phát hiện Pod trái phép trên sensitive node

> **Loại lab:** diễn tập incident dựa trên events giả lập; không tạo Pod bypass hay phá node.

### 47.1. Sự kiện

Audit cho thấy lúc 02:15 một Pod của team B xuất hiện trên node `finance-s1`. Node taint `workload-class=sensitive:NoSchedule` vẫn tồn tại. Pod không có toleration sensitive nhưng có `spec.nodeName=finance-s1` và được tạo bởi một identity dịch vụ cũ.

### 47.2. Nhiệm vụ nhóm

1. Phân biệt Pod do scheduler đặt hay direct assignment.
2. Kiểm policy/admission có từ chối `nodeName` không.
3. Xác định người/automation sở hữu service identity cũ.
4. Kiểm Pod UID, image digest, ServiceAccount, host mounts, node/CRI access.
5. Kiểm có secrets/volumes/network endpoints nào bị tiếp xúc.
6. Preserve API audit/Node/Pod/registry/runtime evidence.
7. Cô lập Pod/node theo severity mà không xóa forensic evidence.
8. Thu hồi identity và sửa RBAC/admission/scheduler bypass.
9. Kiểm tenant B có dùng wildcard toleration hoặc custom scheduler không.
10. Re-run placement negative tests và autoscaler/new node tests.
11. Lập postmortem, owner, deadline và long-term controls.

### 47.3. Không kết luận nhầm

Pod xuất hiện trên node NoSchedule **không tự chứng minh taint sai**; đường direct `nodeName` có thể bỏ qua scheduling filter. Nhưng cũng không suy chắc raw secrets đã bị đọc; cần đánh giá thực tế privileged access, network, volumes và logs.

### 47.4. Đầu ra

Một incident report tốt có actor, node/Pod identity, policy gap, scope of access, actual data at risk, containment actions, credentials rotated, placement controls repaired và evidence-based validation. Không chỉ viết “đã gỡ Pod trái phép” rồi đóng sự cố.
## 48. Những ngộ nhận thường gặp về node isolation

| Ngộ nhận | Sự thật cần kiểm |
|---|---|
| “Taint là quyền truy cập được bảo vệ như password.” | Key/value không phải secret; Pod có thể khai toleration nếu không có admission policy hạn. |
| “Toleration sensitive buộc Pod tới node sensitive.” | Toleration chỉ cho phép chịu taint; cần required node affinity/selector. |
| “Có nodeSelector sensitive sẽ chặn Pods khác vào node.” | Nó ràng buộc Pod đó, không cấm workloads khác chọn node. |
| “PreferNoSchedule đảm bảo Pod không vào node.” | Đây là preference, không phải hard constraint. |
| “NoSchedule đuổi mọi Pod cũ khỏi node.” | NoSchedule không tự evict existing Pods. |
| “NoExecute chỉ ảnh hưởng Pod tạo mới.” | NoExecute có cơ chế taint-based eviction cho Pods đang chạy không tolerates. |
| “tolerationSeconds là tuổi thọ tối đa của Pod.” | Nó là khoảng chịu NoExecute taint phù hợp, không phải Pod TTL. |
| “Bỏ effect ở toleration luôn an toàn.” | Có thể khớp cả effect không dự kiến, kể cả NoExecute. |
| “Exists giống Equal.” | Exists thường rộng hơn, bỏ qua value; wildcard có thể match nhiều taints. |
| “Pod có toleration chắc chắn được schedule.” | Vẫn cần đủ CPU/memory, affinity, zone, storage, node Ready và các taints khác. |
| “Node label sensitive là bằng chứng phần cứng đã tin cậy.” | Phụ thuộc ai có thể sửa label, NodeRestriction và provisioning evidence. |
| “Mọi node label đều được kubelet bảo vệ khỏi sửa.” | NodeRestriction chỉ giới hạn những labels/operations theo policy cụ thể; cần kiểm cluster config. |
| “NodeRestriction không cần Node authorizer.” | Mô hình node isolation dựa vào cả authorization/admission cấu hình đúng. |
| “Taint ngăn Pod gán trực tiếp bằng nodeName.” | nodeName có thể bypass default scheduler và NoSchedule/PreferNoSchedule filtering. |
| “Taints kiểm static Pods.” | Static Pods được kubelet node-level quản lý, không qua scheduler default. |
| “DaemonSet tự tolerates mọi custom taint.” | Chỉ có một số tolerations được tự thêm; custom taints cần kiểm cụ thể. |
| “Required node affinity luôn tự evict Pod khi node label đổi.” | `IgnoredDuringExecution` không tự evict chỉ vì label đổi. |
| “Pod anti-affinity là hard security isolation.” | Phụ thuộc required/preferred, labels và permissions; không ngăn host compromise. |
| “Topology spread bảo đảm compliance/data residency.” | Chỉ hỗ trợ placement theo labels; storage/region/IAM phải kiểm riêng. |
| “Resource requests tạo bảo mật giữa tenants.” | Chúng hỗ trợ scheduling/availability, không ngăn kernel escape/data theft. |
| “Pool sensitive hết capacity thì nên chạy tạm general.” | Có thể phá trust boundary; cần approved capacity hoặc DR pool tương đương. |
| “Autoscaler luôn tạo node đúng taint/label.” | Phụ thuộc NodePool templates, discovery, cloud quota, bootstrap và provider. |
| “PDB giữ mọi Pod khỏi bị evict.” | PDB không bảo đảm trước mọi node failure/NoExecute/outage. |
| “Một node tainted đã sạch Pods general.” | Pods cũ vẫn có thể ở đó; cần inventory/migration. |
| “PodSecurity Restricted buộc Pod chạy trên node nhạy cảm.” | PSS kiểm privileges/Pod settings, không xác minh required node pool. |
| “Node riêng tự bảo vệ khỏi cluster admin hoặc compromised kubelet.” | Không; cần admin trust separation, host security, sandbox/cluster isolation khi cần. |
| “Image đã ký là đủ an toàn cho node.” | Signatures/provenance khác runtime privileges, secrets/host/data isolation. |
| “Gỡ taint rồi gắn lại không có rủi ro.” | Pod khác có thể vào node trong thời gian đó và vẫn tồn tại sau khi gắn lại. |
| “NoExecute là cách thử bảo mật không gây gián đoạn.” | Có thể evict nhiều Pods và phá StatefulSet quorum. |
| “Chỉ cần xem Pod manifest, không cần actual node.” | Cần kiểm `spec.nodeName`, trusted node identity, co-residents và drift. |

## 49. Checklist kiến trúc, cấu hình và kiểm chứng

### Threat model và ownership

- [ ] Mục tiêu isolation nêu rõ tenant, dữ liệu, cluster/pool và adversary.
- [ ] Phân biệt placement, privilege và failure isolation.
- [ ] Đã xác định khi nào node pool không đủ, phải tách cluster/account/hardware.
- [ ] Có owner cho Nodes, NodePool templates, trusted labels, taints và admission.
- [ ] Cluster admins, kubelets, node IAM và privileged agents được đánh giá như trusted actors.
- [ ] Có tiêu chí xác minh node security baseline, OS/kernel/runtime profile và disk encryption.

### Trusted node metadata

- [ ] Taint `NoSchedule` được quản lý ở node provisioning source-of-truth.
- [ ] Trusted labels không do untrusted kubelet/tenant sửa được.
- [ ] Node authorizer và NodeRestriction được xác nhận đúng cấu hình khi sử dụng protected labels.
- [ ] Node IAM, node identities và NodePool permissions có least privilege.
- [ ] Audit Node label/taint changes và nguồn cấp node.
- [ ] Nodes mới sau scale-out có labels/taints/profiles/IAM tương đồng.
- [ ] Không coi label hoặc taint key/value là bí mật.

### Workload placement

- [ ] Sensitive Pods có required nodeAffinity/nodeSelector tới trusted pool.
- [ ] Sensitive Pods có toleration hẹp đúng key/value/effect.
- [ ] Không có wildcard `Exists` không cần thiết.
- [ ] `PreferNoSchedule` không được dùng làm hard security gate.
- [ ] General workloads không được quyền dùng sensitive toleration/affinity.
- [ ] Admission/CI chặn unauthorized `nodeName` và scheduler bypass.
- [ ] DaemonSets có node scope, tolerations, image trust và host rights phù hợp.
- [ ] Init/sidecar/ephemeral/debug workloads được review tương đương main app.
- [ ] Topology spread và anti-affinity phục vụ HA nhưng không được gọi là security auth.
- [ ] Namespace/workload identities và ServiceAccounts phù hợp trust tier.

### Runtime và dữ liệu

- [ ] PSS Restricted hoặc tương đương được enforce cho app workloads phù hợp.
- [ ] Không có unnecessary privileged, hostPath, hostNetwork, hostPID hoặc runtime socket.
- [ ] Linux capabilities, seccomp, AppArmor/SELinux và non-root được kiểm.
- [ ] Node host OS/kernel/container runtime được patch và audit.
- [ ] Secret mounts, PVC/CSI backend, disk/local cache và metadata access được kiểm.
- [ ] Workload identity và node IAM được scope theo tài nguyên thực sự cần.
- [ ] Image digest, signer, provenance, SBOM và vulnerability gates được enforce riêng.
- [ ] NetworkPolicy/egress và API/database authorization có thiết kế riêng.
- [ ] Runtime telemetry phát hiện unexpected co-location hoặc node compromise.

### Availability và vận hành

- [ ] Dedicated pool có đủ nodes/zones/capacity buffer.
- [ ] Autoscaler/provider hỗ trợ trusted taint/label topology.
- [ ] Scale-out, cold pull và node replacement được test.
- [ ] StatefulSets, PVC topology, PDB và rollback được review.
- [ ] NoExecute changes cần approval và canary test.
- [ ] Không thêm/loại NoSchedule trên production một cách thủ công để chữa Pending.
- [ ] Có kế hoạch xử lý existing Pods khi chuyển node thành sensitive tier.
- [ ] Không fallback tự động sensitive workload sang general pool khi thiếu capacity.
- [ ] DR pool có cùng security baseline và dữ liệu đúng vùng.

### Kiểm thử và ứng phó

- [ ] Test missing toleration, missing affinity, wrong pool, wildcard và wrong effect.
- [ ] Negative admission tests với untrusted SA/namespace được chạy trong sandbox.
- [ ] Test `nodeName` bypass trong policy simulator, không chạy trên production node.
- [ ] Test DaemonSet exemptions và custom scheduler governance.
- [ ] Test node label change và `IgnoredDuringExecution` drift detection.
- [ ] Test Node NotReady/Unreachable và tolerationSeconds theo môi trường lab.
- [ ] Quan sát Pod UID → Node UID/instance ID thực sau rollout.
- [ ] Audit Node patches, Pod binding và PodSpec updates có owner.
- [ ] Incident runbook gồm preserve evidence, isolate, rotate credentials, rebuild nodes.
- [ ] Có postmortem và continuous policy regression tests.

## 50. Mẫu hồ sơ đánh giá node isolation

```text
NODE-ISOLATION-REVIEW-ID:
Service and data classification:
Owner / approver:
Threat model and adversary:
Cluster / cloud account / region:
Tenant(s) allowed:
Dedicated node pool / NodePool template ID:
Node image / OS / kernel / container runtime:
Trusted label key/value:
Trusted label issuer and NodeRestriction proof:
Required node affinity / nodeSelector:
Taint key/value/effect:
Allowed exact toleration key/value/effect:
Forbidden wildcard/Exists tolerations:
Allowed namespaces / ServiceAccounts:
Admission policy ID/version:
nodeName / schedulerName / binding controls:
Node IAM and metadata protections:
PSS/PSA level and OS profile:
RuntimeClass / sandbox security:
CNI/CSI/DaemonSets and host mounts:
NetworkPolicy and workload identity:
Secrets/PVC/local disk/data residency assessment:
Approved image digest/signature/SBOM/scan:
Capacity per node/zone and autoscaler:
StatefulSet/PDB/topology spread plan:
Positive placement test:
Negative placement tests:
Direct-binding/bypass test (simulated):
Actual Pod UID / Node UID / NodePool identity:
Existing Pod co-resident inventory:
Node replacement / disaster recovery test:
Audit/logs and monitoring references:
Exception IDs with owner and expiry:
GO / HOLD / BLOCK / INCIDENT:
Rationale and follow-up:
```

### 50.1. Không lưu dữ liệu nhạy cảm trong hồ sơ

Lưu thông tin metadata/references, không copy Kubernetes Secret data, API tokens, cloud credentials, private keys hoặc toàn bộ host memory/debug dumps. Đối với findings có dữ liệu nhạy cảm, để evidence ở kho chuyên dụng có ACL/retention phù hợp.

### 50.2. Tiêu chí GO/HOLD

- **GO:** trusted label/taint sources được kiểm, Pod requirements enforced, admission deny paths test PASS, actual placement và cold-path/new-node readiness PASS, không có unreviewed critical co-residents.
- **HOLD:** thiếu evidence về node security baseline, thiếu test nodeName/DaemonSet, còn wildcard toleration hoặc autoscaler template sai.
- **BLOCK/INCIDENT:** phát hiện Pod tenant khác trên sensitive node trái phép, node identity bị nghi compromise hoặc privileged agent không đáng tin; xử lý theo incident plan thay vì promote deployment.

## 51. Câu hỏi tự đánh giá kèm đáp án

**Câu 1.** `NoSchedule` có evict Pods đang chạy không?  
**Đáp án:** Không tự evict; chủ yếu ngăn scheduling Pods mới không tolerates.

**Câu 2.** `PreferNoSchedule` có phải hard security isolation không?  
**Đáp án:** Không. Đó là preference có thể bị vượt bởi các cân nhắc scheduling.

**Câu 3.** `NoExecute` khác NoSchedule thế nào?  
**Đáp án:** Nó còn có cơ chế eviction cho existing Pods không chịu taint, ngoài việc cản scheduling thông thường.

**Câu 4.** Toleration sensitive có tự buộc Pod tới sensitive pool?  
**Đáp án:** Không; cần required node affinity hoặc selector.

**Câu 5.** NodeSelector có ngăn Pod tenant khác chạy trên cùng node không?  
**Đáp án:** Không; nó chỉ ảnh hưởng Pod khai selector đó.

**Câu 6.** `Exists` có điểm gì nguy hiểm so với Equal?  
**Đáp án:** Có thể match mọi value của key; wildcard key/effect rộng làm mất phân vùng nhiều taints.

**Câu 7.** Bỏ effect trong toleration có tác dụng gì?  
**Đáp án:** Có thể match mọi effect của key/value, tăng phạm vi so với ý định ban đầu.

**Câu 8.** Vì sao label sensitive không tự là bằng chứng node tin cậy?  
**Đáp án:** Phải kiểm ai được sửa node labels và nguồn node provisioning/NodeRestriction.

**Câu 9.** Vì sao dùng Node authorizer/NodeRestriction?  
**Đáp án:** Giúp hạn kubelet sửa các node labels/operations bảo vệ trong mô hình node isolation.

**Câu 10.** `requiredDuringSchedulingIgnoredDuringExecution` có evict Pod khi label node đổi không?  
**Đáp án:** Không tự evict vì label change; phải monitor và xử lý drift.

**Câu 11.** `spec.nodeName` có bypass default scheduler taints không?  
**Đáp án:** Có thể bypass việc filter `NoSchedule`/`PreferNoSchedule`; `NoExecute` vẫn có thể dẫn tới eviction.

**Câu 12.** Static Pod có đi qua default scheduler không?  
**Đáp án:** Không; nó được kubelet quản lý trên node theo manifest node-level.

**Câu 13.** DaemonSet có mặc nhiên tolerates mọi custom taint không?  
**Đáp án:** Không; có automatic tolerations cho các taints cụ thể, custom key/value cần kiểm manifest và cluster behavior.

**Câu 14.** Một Pod Pending vì required affinity sensitive nhưng pool hết capacity nên làm gì?  
**Đáp án:** Cấp approved sensitive capacity hoặc DR node tương đương; không bỏ required affinity để chạy general.

**Câu 15.** PDB có bảo đảm 100% không bị outage khi NoExecute không?  
**Đáp án:** Không. PDB không kiểm soát mọi eviction, node failure hoặc capacity.

**Câu 16.** `tolerationSeconds` có nghĩa Pod chỉ được sống bấy nhiêu giây?  
**Đáp án:** Không; thời gian chịu taint NoExecute khớp, không là Pod TTL chung.

**Câu 17.** PSS Restricted tự ngăn Pod chạy sai node pool không?  
**Đáp án:** Không; PSS nhắm vào Pod security settings, placement phải có affinity/admission riêng.

**Câu 18.** Vì sao cần audit privileged DaemonSets trên sensitive nodes?  
**Đáp án:** Chúng có thể có host-level privileges và trở thành cầu nối giữa các trust tiers.

**Câu 19.** Điều gì chứng minh placement isolation thực đã đạt?  
**Đáp án:** Positive/negative admission tests, trusted Node identity/labels, taints/affinity đúng, actual Pod→Node mappings, absence of unapproved co-residents và cold-path recovery tests.

**Câu 20.** Khi node bị compromise, thêm taint và sửa Pod là đủ chưa?  
**Đáp án:** Không; cần isolate, preserve evidence, rotate credentials, assess host data và rebuild/reimage khi cần.

## 52. Thuật ngữ trọng tâm

- **Node:** máy/VM chạy kubelet và workloads.
- **Node pool/node group:** tập nodes cùng quy trình provisioning, cấu hình hoặc mục đích.
- **Taint:** metadata trên Node đẩy Pods không tolerates khỏi vị trí/eviction theo effect.
- **Toleration:** điều kiện Pod chấp nhận taint; không phải lệnh chỉ định node.
- **NoSchedule:** hard scheduling filter cho Pod mới không tolerates.
- **PreferNoSchedule:** soft scheduling preference.
- **NoExecute:** taint có thể gây eviction existing Pods không chịu taint.
- **tolerationSeconds:** thời gian chịu NoExecute taint khớp.
- **nodeSelector:** ràng buộc Pod chỉ vào node có labels khớp.
- **nodeAffinity:** ràng buộc/chấm điểm node theo biểu thức labels.
- **requiredDuringSchedulingIgnoredDuringExecution:** bắt buộc lúc schedule, không tự evict khi label đổi.
- **preferredDuringSchedulingIgnoredDuringExecution:** sở thích lúc schedule, không bảo đảm.
- **Trusted node label:** label do actor/hệ provisioning đáng tin cấp, được bảo vệ theo policy.
- **Node authorizer:** cơ chế Kubernetes authorization cho Node/kubelet identities.
- **NodeRestriction:** admission plugin giới hạn kubelet một số thao tác/labels.
- **Admission policy:** kiểm yêu cầu PodSpec/actor trước khi resource được chấp nhận.
- **nodeName:** Pod field gán trực tiếp node, có thể bypass default scheduler filtering.
- **schedulerName:** Pod field chỉ scheduler thực hiện placement khi chưa gán node.
- **Static Pod:** Pod được kubelet quản lý từ node-local manifest.
- **DaemonSet:** controller chạy agent trên các nodes đủ điều kiện.
- **PodSecurity Standards:** chuẩn cấu hình quyền/hardening Pod.
- **RuntimeClass:** định cấu hình lựa chọn runtime handler.
- **Pod anti-affinity:** quy tắc tránh hoặc yêu cầu co-location theo labels Pods.
- **Topology spread:** phân bố replicas theo topology domains.
- **PodDisruptionBudget:** ràng buộc hỗ trợ availability với một số voluntary evictions.
- **Cluster Autoscaler/Node provisioner:** automation bổ sung/giảm node capacity.
- **Cordon/Drain:** thao tác hạn scheduling và di chuyển Pods khi bảo trì.
- **CRI:** Container Runtime Interface.
- **Kubelet:** agent quản lý Pods tại node.
- **Node IAM:** quyền node/instance để gọi cloud/registry/storage services.
- **Blast radius:** phạm vi ảnh hưởng khi hệ thống hoặc credential bị compromise.
- **Placement drift:** vị trí Pod thực tế lệch policy/metadata mong đợi.
- **Co-residency:** nhiều workloads cùng nằm trên một node.
- **JIT/break-glass:** quy trình cấp quyền khẩn cấp theo scope/timebox.
- **Defense in depth:** nhiều lớp kiểm soát bảo mật độc lập.

## 53. Tài liệu chính thức và nguồn kỹ thuật

Đối chiếu tài liệu với Kubernetes/CRI/cloud autoscaler version thực tế:

- Kubernetes — Taints and Tolerations: https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/
- Kubernetes — Assigning Pods to Nodes: https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/
- Kubernetes — Scheduling, Preemption and Eviction: https://kubernetes.io/docs/concepts/scheduling-eviction/
- Kubernetes — Pod Topology Spread Constraints: https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/
- Kubernetes — Assign Pods to Nodes using Node Affinity: https://kubernetes.io/docs/tasks/configure-pod-container/assign-pods-nodes-using-node-affinity/
- Kubernetes — Nodes: https://kubernetes.io/docs/concepts/architecture/nodes/
- Kubernetes — Node Status: https://kubernetes.io/docs/reference/node/node-status/
- Kubernetes — Node-pressure Eviction: https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/
- Kubernetes — Node Authorization: https://kubernetes.io/docs/reference/access-authn-authz/node/
- Kubernetes — Admission Controllers / NodeRestriction: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Static Pods: https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/
- Kubernetes — DaemonSet: https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/
- Kubernetes — PodDisruptionBudget: https://kubernetes.io/docs/tasks/run-application/configure-pdb/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — RuntimeClass: https://kubernetes.io/docs/concepts/containers/runtime-class/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Audit: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes Autoscaler project: https://github.com/kubernetes/autoscaler
- Karpenter documentation: https://karpenter.sh/docs/
- Kubernetes — NetworkPolicy: https://kubernetes.io/docs/concepts/services-networking/network-policies/

**Cảnh báo phiên bản:** Taints gắn với node conditions, tolerationSeconds defaults, DaemonSet auto-tolerations, scheduler plugins, RuntimeClass scheduling, NodeRestriction protected label prefixes và autoscaler/disruption behavior có thể phụ thuộc cluster/version/provider. Trước khi production hóa, kiểm tài liệu đúng release, admission configuration, node provisioning source-of-truth và tạo test case trong sandbox.

## 54. Tổng kết: Node riêng cần được bảo vệ bằng danh tính và kiểm chứng thực tế

Taints, tolerations và node affinity là nền tảng giúp đặt workload đúng nơi. Nhưng **giới hạn của scheduling** là một trong những điều quan trọng nhất người vận hành DevSecOps cần hiểu: scheduler chủ yếu xử lý **việc đặt Pod**, không tự bảo vệ ứng dụng khỏi malicious node, cluster admin, compromised DaemonSet, Secret lộ hoặc đường API gán node trực tiếp.

Tám nguyên tắc cần ghi nhớ:

1. **Hai mặt của placement:** taint NoSchedule hạn Pods không phù hợp; required affinity buộc sensitive Pods vào node pool đã duyệt.
2. **Toleration không xác thực tenant:** key/value không phải password; admission phải quyết định ai được dùng sensitive node.
3. **Tin đúng node metadata:** dùng trusted node labels được bảo vệ bởi Node authorizer/NodeRestriction và provisioning workflow đã kiểm.
4. **Không nhầm effect:** PreferNoSchedule là soft; NoSchedule không evict existing Pods; NoExecute có thể ảnh hưởng Pods đang chạy.
5. **Đóng các đường vòng:** nodeName, static Pods, custom schedulers, DaemonSets, RBAC/Pod binding và node administrators cần threat modeling.
6. **Giữ availability trong ranh giới:** autoscaler, approved DR pool, topology spread, capacity và stateful recovery; không fallback general khi sensitive pool thiếu node.
7. **Thực thi nhiều lớp:** PSS Restricted, runtime isolation, IAM, image signing/SBOM, secrets, network/storage controls và privileged agent governance.
8. **Đo vị trí thực:** kiểm Pod UID → Node UID/identity, co-residents, Node changes, admission decisions và negative tests; xử lý drift theo runbook.

**Thông điệp cốt lõi:** Node riêng không an toàn chỉ vì có một taint. An toàn đòi hỏi đồng thời **node được xác thực, workload được ủy quyền, taint và affinity đúng, mọi đường gán node được kiểm soát, runtime/node đã harden và các tình huống lỗi/khôi phục được kiểm thử**. Nếu một actor có thể tự thêm toleration, sửa trusted label hoặc bypass scheduler, “cách ly bằng lập lịch” có thể chỉ còn là một quy ước vận hành, không phải ranh giới tin cậy đáng dựa vào.









