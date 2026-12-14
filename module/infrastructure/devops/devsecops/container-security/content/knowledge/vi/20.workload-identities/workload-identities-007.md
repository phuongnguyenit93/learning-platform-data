# Đường nâng quyền qua tạo Pod hoặc sửa workload

Trong Kubernetes, quyền `get secrets` hoặc `create rolebindings` không phải những quyền duy nhất cần đề phòng. Một danh tính **không được đọc Secret trực tiếp** vẫn có thể gián tiếp tiếp cận dữ liệu hoặc quyền của danh tính khác nếu nó được **tạo Pod**, **thay đổi Pod template của Deployment/Job** hoặc sử dụng các subresource tương tác với container, và cluster không có chính sách giới hạn cách dùng những quyền đó. Vì vậy, đánh giá `kubectl auth can-i get secrets` trả `no` **chưa đủ** để kết luận danh tính không thể khiến một workload đọc Secret.

Trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**, người học bảo vệ container từ thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry cho tới quyền Linux, secrets, policy Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Chương **Danh tính workload** này tập trung vào một đường nâng quyền quan trọng: **quyền điều khiển vòng đời workload có thể trở thành quyền sử dụng danh tính và tài nguyên của workload**.

Bài học chỉ sử dụng tình huống kiểm thử, manifest và dữ liệu **giả**, không hướng dẫn trích xuất credential thật hoặc lợi dụng cluster của bên khác. Mục tiêu là hiểu cơ chế để **thiết kế, kiểm chứng và chặn** đường nâng quyền trước khi đưa workload vào production.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt Kubernetes API caller identity, Pod ServiceAccount, cloud workload identity, node identity và quyền Linux trong container.
2. Vẽ đường gián tiếp từ `create pods`, `patch/update deployments`, `create jobs` hoặc quyền vào container tới **quyền của ServiceAccount, Secret, volume và node**.
3. Giải thích vì sao RBAC `get secrets: no` không ngăn hoàn toàn việc một chủ thể có quyền tạo Pod truy cập Secret cùng namespace qua mount nếu chính sách tạo Pod không hạn chế.
4. Phân biệt quyền tạo Pod, sửa Pod template, `pods/exec`, `pods/ephemeralcontainers` và quyền sửa Role/RoleBinding.
5. Thiết kế giảm thiểu bằng namespace boundary, RBAC tối thiểu, service account riêng, admission policy, PSA, image trust, network egress và monitoring.
6. Thực hành **audit chỉ đọc**, **RBAC + ServiceAccount với dữ liệu giả**, **server-side dry-run dương/âm** mà không thu thập credential thật.
7. Lập ma trận kiểm chứng và runbook xử lý sự cố khi có Pod bị tạo/sửa trái phép hoặc workload identity bị lạm dụng.

## 1. Threat model: điều gì là quyền và điều gì là danh tính?

Các tầng liên quan không nên bị đánh đồng:

| Thành phần | Vai trò | Điều cần kiểm soát |
| --- | --- | --- |
| **API caller** | Nhân sự, CI/CD, GitOps hoặc controller gửi yêu cầu tới Kubernetes API | Authentication, RBAC, audit và phạm vi quyền thay đổi workload |
| **Kubernetes ServiceAccount (SA)** | Danh tính dùng bởi Pod khi tương tác Kubernetes API; có thể được liên kết cloud workload identity | RoleBindings/ClusterRoleBindings, token mount và audience, quan hệ tin cậy |
| **Pod spec** | Chọn image, command, ServiceAccount, Secret references, volumes, security context | Quyền tạo/sửa; admission trên Pod và controller templates |
| **Linux identity trong container** | UID/GID, capabilities, seccomp, LSM | Ngăn lợi dụng kernel/host; không quyết định Kubernetes RBAC |
| **Node/cloud identity** | IAM role/managed identity của node hoặc các credential trên host | Quyền node, metadata endpoint, CSI/CNI/runtime sockets |
| **Cloud workload identity** | Quyền cloud API được liên kết với ServiceAccount và token/federation | IAM trust conditions, audience, service-account bindings, cloud permissions |

**Cùng một Pod** có thể chạy user Linux không phải root nhưng ServiceAccount lại có quyền Kubernetes quá rộng; ngược lại một tiến trình root trong container không mặc nhiên có `cluster-admin`. `allowPrivilegeEscalation: false` kiểm soát một cơ chế tăng quyền Linux ở process, **không** chặn việc API caller chọn ServiceAccount có quyền Kubernetes mạnh.

```mermaid
flowchart TD
    U["CI / user bị chiếm quyền"] --> R{"Có create Pod / sửa workload?"}
    R -- "Có" --> P["Pod mới hoặc Pod từ controller template"]
    P --> SA["ServiceAccount đã được chọn"]
    SA --> K["Kubernetes API quyền theo RBAC"]
    SA --> C["Cloud workload identity nếu được liên kết"]
    P --> S["Secret/PVC cùng namespace được tham chiếu"]
    P --> H["Host resources nếu admission cho phép"]
    R -- "Không" --> D["Không có đường này; kiểm tra quyền khác"]
    G["RBAC + admission + PSA + IAM + runtime"] -. "Giảm hoặc chặn từng nhánh" .-> P
```

Sơ đồ mô tả các nhánh **có điều kiện**, không khẳng định có `create pods` là tự động chiếm node, cloud account hay mọi Secret trong toàn cluster. Khả năng thực tế phụ thuộc namespace, ServiceAccount/Secret có sẵn, Pod spec được admission chấp nhận, runtime, network, cloud trust và các policy.

### Định nghĩa “nâng quyền gián tiếp”

Một tài khoản có tập quyền trực tiếp `A` nhưng được thay đổi workload chạy bằng danh tính `B` có tập quyền rộng hơn. Nếu không có rào chắn, tài khoản A có thể **khiến workload thực hiện hành động dưới danh tính B**, dù A không có quyền RBAC trực tiếp đó. Đây là vấn đề **delegation/confused deputy**, không nhất thiết là lỗi trong bộ máy RBAC.

Ví dụ phòng thủ: một bot CI chỉ cần triển khai image mới cho ứng dụng frontend, nhưng nó được `patch deployments` trong namespace chứa cả workload thanh toán và ServiceAccount có quyền đọc Secret. Nếu bot bị chiếm, việc sửa Pod template của workload nhạy cảm có thể tạo ra container chạy với quyền sẵn có của workload.

## 2. Những quyền cần coi là khả năng điều khiển workload

| RBAC resource / verb | Khả năng quan trọng | Vì sao cần review |
| --- | --- | --- |
| `pods: create` | Tạo Pod và chọn `spec.serviceAccountName`, image, command, volume/Secret refs | Có thể sử dụng quyền và dữ liệu của workload trong namespace nếu admission không giới hạn |
| `pods: update/patch` | Sửa một số trường Pod được API cho phép | Nhiều trường chính của Pod là bất biến; **không** tương đương sửa tùy ý mọi thứ |
| `deployments.apps: create/update/patch` | Tạo hoặc thay `spec.template`, gây rollout Pod mới | Có thể thay image/command/SA/volume của workload dưới danh tính sẵn có |
| `statefulsets.apps / daemonsets.apps: create/update/patch` | Sửa template workload có dữ liệu bền vững hoặc chạy theo node | Có thể ảnh hưởng storage, Pod identity hoặc phạm vi node lớn |
| `jobs.batch / cronjobs.batch: create/update/patch` | Tạo workload batch hoặc thay Job template lịch chạy tương lai | Có thể sử dụng SA, Secret và network của job |
| `pods/exec: create` | Thực thi tiến trình trong container đang chạy theo quyền tiến trình/runtime | Có thể tiếp cận file/mount/credential mà tiến trình có quyền; không cần quyền `get secrets` API |
| `pods/attach: create` | Tương tác stdin/stdout với tiến trình tương ứng nếu có | Có thể lộ đầu ra hoặc điều khiển tiến trình tương tác |
| `pods/portforward: create` | Thiết lập đường truy cập tới port workload qua API/kubelet | Cần review riêng; không đồng nhất với NetworkPolicy ingress bình thường |
| `pods/ephemeralcontainers: update/patch` | Thêm ephemeral debug container vào Pod theo API subresource | Có thể tăng khả năng quan sát Pod; còn chịu admission và hạn chế namespace/privilege |
| `pods/log: get` | Đọc output log Pod | Log có thể chứa token/PII nếu app ghi sai |
| `secrets: get/list/watch` | Đọc giá trị Secret trực tiếp qua API | Rủi ro trực tiếp; khác với việc **gián tiếp** đọc qua Pod |
| `serviceaccounts/token: create` | Yêu cầu TokenRequest cho SA theo quyền được cấp | Cấp credential qua API trực tiếp; khác đường tạo Pod |
| `roles/rolebindings/...: create/update` | Có thể thay quyền RBAC theo điều kiện bảo vệ | Kubernetes có kiểm tra nâng quyền `bind/escalate`; không thay thế review quyền điều khiển Pod |

**Chú ý:** Khả năng gọi subresource phụ thuộc RBAC cụ thể và chính sách cluster. Bảng nêu bề mặt cần xem, không khẳng định mọi quyền đều có sẵn cho người tạo Pod. Với `pods/exec` hoặc ephemeral containers, khả năng đọc file/can thiệp còn phụ thuộc container filesystem, process identity và ranh giới bảo mật khác.

### Không được bỏ sót controller

```mermaid
flowchart LR
    A["Được patch Deployment"] --> B["Đổi spec.template"]
    B --> C["Deployment controller tạo ReplicaSet mới"]
    C --> D["ReplicaSet tạo Pod mới"]
    D --> E["Pod chạy image/SA/volume theo template"]
    F["Admission tại API Pod CREATE"] -. "Có thể từ chối" .-> D
    G["Admission tại Deployment UPDATE"] -. "Có thể từ chối sớm" .-> B
```

Thay đổi Deployment có thể được API server **chấp nhận** nhưng Pod từ controller vẫn **bị từ chối khi tạo** bởi Pod Security Admission hoặc policy khác. Vì thế phải kiểm tra cả **template ở đối tượng controller** và **Pod thực tế/admission event**. Ở chiều ngược lại, chỉ lọc yêu cầu `pods/create` từ user không đủ nếu user còn sửa được Deployment/Job và controller có quyền tạo Pod thay họ.

## 3. Đường A — Tạo Pod và chọn ServiceAccount có quyền lớn hơn

Một Pod khai báo:

```yaml
spec:
  serviceAccountName: report-reader
```

Khi được tạo, Pod dùng ServiceAccount **trong cùng namespace** với Pod. Nếu Pod có thể lấy credential hợp lệ của SA (ví dụ token được project/mount khi cấu hình cho phép), tiến trình có thể gọi Kubernetes API theo **RBAC của SA**, không phải RBAC của người đã tạo Pod. Tính năng này là cơ sở bình thường của vận hành Kubernetes, nhưng cũng là đường nâng quyền nếu người tạo Pod không được kiểm soát quyền chọn SA.

Ví dụ tư duy:

| Danh tính | Quyền trực tiếp | Phạm vi rủi ro khi tạo Pod |
| --- | --- | --- |
| CI deployer | `create pods`, không `get secrets` | Có thể tạo workload tham chiếu Secret/SA cùng namespace nếu policy cho phép |
| SA ứng dụng thanh toán | Đọc một nhóm Secret/API trong namespace | Workload được gán SA này có thể được cấp quyền đó nếu có credential phù hợp |
| SA gắn cloud role | Quyền object storage hoặc database/cloud API | Pod có thể nhận credential cloud qua cơ chế federation nếu trust conditions khớp |

**Không thể** chỉ đặt `serviceAccountName` là SA thuộc namespace khác để dùng trực tiếp danh tính đó; ServiceAccount của Pod phải thuộc **cùng namespace**. Tuy nhiên SA cùng namespace có thể được gắn **ClusterRoleBinding** hoặc quyền cloud vượt phạm vi namespace, nên hậu quả vẫn có thể lan rộng.

### Cơ chế token và ngoại lệ cần hiểu

- Token ServiceAccount hiện đại thường được cấp dưới dạng **projected, bound, expiring token** theo cơ chế TokenRequest. Điều đó giảm tuổi thọ credential so với token tĩnh nhưng **không ngăn một Pod trái phép sử dụng token khi còn hiệu lực**.
- `automountServiceAccountToken: false` trên Pod/SA giúp không tự mount token Kubernetes API; Pod có thể cần cấp token khác theo cơ chế có chủ đích, và các tích hợp cloud workload identity có quy tắc token riêng.
- **Có token** khác với **có quyền**: Token được API server kiểm tra danh tính/audience/hạn; RBAC và cloud IAM quyết định hành động được phép.
- Token không được ghi vào logs, source, build args, image layers hoặc volume bền vững; bảo vệ cả memory/dump và egress.

Không nên coi `runAsNonRoot`, `readOnlyRootFilesystem` hoặc `drop: ["ALL"]` là biện pháp ngăn đường lựa chọn SA: chúng giảm bề mặt Linux nhưng không thay quy tắc ai được **tạo Pod dùng danh tính nào**.

## 4. Đường B — Tham chiếu Secret hoặc dữ liệu qua Pod dù không có get secrets

Khi được phép tạo Pod trong namespace, người tạo có thể khai báo container tham chiếu một Secret **cùng namespace** như `volumes[].secret.secretName` hoặc `env[].valueFrom.secretKeyRef`. Kubelet có thể cấp nội dung Secret cho Pod theo cơ chế bình thường mà **API caller tạo Pod không cần trực tiếp gọi `get secrets`**. Nếu người tạo Pod còn kiểm soát image/command, họ có thể làm ứng dụng xử lý dữ liệu này theo ý họ.

Đây là một đường **truy cập gián tiếp**, không phải cách đề xuất lấy Secret. Bài thực hành sẽ **không tạo Secret thật, không mount credential và không in nội dung nhạy cảm**.

| Đường tham chiếu | Dữ liệu nào có thể tới workload | Kiểm soát cần có |
| --- | --- | --- |
| `volumes[].secret.secretName` | File trong secret volume | Admission allowlist Secret/SA/volume, tách namespace và quyền tạo Pod |
| `env[].valueFrom.secretKeyRef` | Giá trị secret thành biến môi trường process | Hạn chế tạo/sửa Pod template và log/dump; cân nhắc secret manager |
| `imagePullSecrets` | Credential registry để kubelet pull image theo cơ chế nội bộ | Quyền khai báo pull secret, registry allowlist; không suy ra credential hiển thị trực tiếp cho process |
| `persistentVolumeClaim.claimName` | Dữ liệu trên PVC mount được vào Pod nếu điều kiện storage cho phép | Tách workload/namespace, quyền attach/mount, admission và data ownership |
| `hostPath` hoặc runtime socket | Tài nguyên host nếu Pod được phép mount | PSA Baseline/Restricted, policy admission, quyền node và runtime hardening |

Pod Security Admission `Restricted` giới hạn các kiểu volume và một số quyền host nhưng **không tự thực hiện chính sách rằng nhóm A chỉ được mount Secret tên X hoặc dùng SA tên Y**. Muốn chặn đường đọc gián tiếp qua Secret/SA cần bảo vệ quyền deploy và dùng admission rules/namespace boundary cụ thể.

### Phòng thủ theo trust boundary

**Không đặt một ServiceAccount có quyền cao và các Secret nhạy cảm cạnh các workload do người dùng không tin cậy được tạo.** Với multi-tenant hoặc CI có thể bị chiếm, namespace riêng có quy tắc deploy riêng, runtime class, network/egress và secret access cụ thể sẽ giảm các đường lạm dụng hơn là chỉ cấm `get secrets` trực tiếp.

## 5. Đường C — Sửa workload controller hoặc tương tác với Pod đang chạy

Kẻ có quyền `update/patch deployments` có thể tác động gián tiếp tới Pod theo nhiều cách:

1. **Thay image hoặc command** của container đang dùng một SA có quyền lớn, rồi chờ rollout.
2. **Thêm container phụ** vào Pod template, có thể chia sẻ network namespace và một số volume nếu được mount phù hợp.
3. **Thay `serviceAccountName` trong Pod template** để Pod mới dùng SA khác, nếu không bị admission chặn.
4. **Thêm volume/volumeMount** tham chiếu Secret/PVC trong cùng namespace.
5. **Đổi cấu hình log, egress hoặc endpoint** để dữ liệu đi theo đường không dự kiến.

Trong nhiều trường hợp, **không cần sửa Pod đang chạy**: hầu hết thuộc tính quan trọng của Pod là bất biến sau create. Thay Pod template của Deployment/StatefulSet/DaemonSet hoặc tạo Job mới khiến controller tạo **Pod mới** theo cấu hình thay đổi.

```yaml
# Chỉ là trích đoạn để review sự thay đổi Pod template;
# KHÔNG áp dụng lên workload thực trong bài học.
spec:
  template:
    spec:
      serviceAccountName: account-needs-review
      containers:
        - name: app
          image: registry.example.com/team/app@sha256:<digest-duoc-duyet>
```

Phải review **ai có quyền sửa controller**, ai được đổi image/digest, ai được chọn SA, admission có kiểm tra controller template không và sự kiện tạo Pod mới sau rollout. Kết hợp image signature/provenance, RBAC tối thiểu, GitOps approval và admission ở **cả controller lẫn Pod CREATE**.

### `pods/exec` và ephemeral container là đường riêng

Một identity có quyền `create pods/exec` có thể chạy process bên trong container có sẵn. Dù không sửa Deployment, nó có thể tương tác với môi trường process, volume hoặc file mà container đó có quyền đọc. Tương tự, quyền `update/patch pods/ephemeralcontainers` có thể thêm container debug nếu API/admission cho phép. Những quyền này phải được review **độc lập** với `create pods`, vì một tài khoản “chỉ hỗ trợ vận hành” vẫn có thể thao tác trên workload nhạy cảm.

Không đánh đồng ephemeral container với tự động có mount của container khác hoặc quyền node; phạm vi quan sát chịu giới hạn bởi namespace, process, filesystem, LSM và policy. Mọi debugging trong production nên dùng quy trình có owner, thời hạn, logging và danh tính được cấp phép.

## 6. RBAC và ranh giới của cơ chế chống nâng quyền

Kubernetes RBAC có những kiểm tra nhằm ngăn người dùng tự tạo `Role` có quyền vượt quyền của mình hoặc gắn `RoleBinding` tới role tùy ý khi thiếu quyền phù hợp, trừ trường hợp được cấp `escalate`/`bind`. **Nhưng** các rào chắn đó không đồng nghĩa quyền `create pods` hoặc `patch deployments` là vô hại.

Ví dụ người dùng không thể tạo `ClusterRoleBinding` cấp `cluster-admin` trực tiếp, nhưng có thể **điều khiển Pod dùng một SA vốn đã có quyền mạnh** nếu được quyền tạo/sửa workload và admission không giới hạn SA đó. Đây là hai đường kiểm soát khác nhau: **quyền sửa RBAC** và **quyền sử dụng danh tính của workload**.

| Bảo vệ | Giới hạn chính | Bài kiểm chứng thích hợp |
| --- | --- | --- |
| Kubernetes RBAC | Ai được gọi API verbs/resources/subresources | `kubectl auth can-i` theo danh tính và namespace |
| RBAC bind/escalate checks | Chống một số thao tác tự cấp quyền qua RBAC objects | Review quyền `bind`/`escalate` và `kubectl auth can-i`; lab không thử tạo binding trái phép |
| ServiceAccount token controls | Cách token được cấp, audience, thời hạn, automount | Manifest, TokenRequest policy, log/audit và token exposure review |
| Pod Security Admission (PSA) | Một tập yêu cầu security context/host/volume | Dry-run Pod bị deny do `hostPID` hoặc `privileged` |
| Validating admission policy/webhook | Ràng buộc Pod spec, SA/Secret/volume, image và controller | Positive/negative admission tests cụ thể |
| Cloud workload identity + IAM | Ai có quyền gọi cloud APIs, trust federation | Identity annotations/bindings, cloud IAM permissions và audit |
| NetworkPolicy/egress gateway | Đường kết nối mà workload có thể mở | Dataplane ALLOW/DENY + flow logs |

**Không thể giới hạn tên Pod được tạo chỉ bằng `resourceNames` trong một rule `create pods` của RBAC chuẩn** như thể đó là một allowlist Pod/ServiceAccount: CREATE authorization không có resource name theo cơ chế RBAC như các thao tác trên resource đã tồn tại. Dùng admission, namespace ownership và hệ thống triển khai được phân quyền để giới hạn Pod spec.

### Hai nhận định dễ sai

- “CI có `get secrets: no` nên không thể làm lộ Secret”: sai nếu CI vẫn có thể điều khiển workload được phép mount/đọc Secret.
- “Bật PSA Restricted là hết đường dùng SA quyền cao”: sai; Restricted kiểm soát nhiều thuộc tính Pod, **không phải chính sách phân quyền SA/Secret theo tên**.

## 7. Cloud workload identity: tác động vượt Kubernetes namespace

Nhà cung cấp có cơ chế liên kết danh tính Kubernetes với cloud IAM, ví dụ EKS IAM Roles for Service Accounts/Pod Identity, GKE Workload Identity Federation, Azure AKS Workload Identity. Tên và điều kiện cụ thể khác nhau theo chế độ/dịch vụ.

Thông thường có một chuỗi:

```mermaid
flowchart LR
    U["Người có quyền deploy"] --> P["Pod với SA cụ thể"]
    P --> T["Bound token / workload identity token"]
    T --> F["Federation / cloud identity endpoint"]
    F --> I["Cloud IAM role / managed identity"]
    I --> R["Storage, KMS, Queue, DB hoặc cloud APIs"]
    A["Trust policy + namespace/SA/audience"] -. "Xác thực ràng buộc" .-> F
```

Nếu workload identity có quyền cloud mạnh, việc **tạo Pod dùng đúng SA đó** hoặc **sửa template Pod đang dùng SA đó** có thể dẫn tới khả năng gọi cloud API dưới danh tính này, phụ thuộc thiết lập token/audience/trust. Vì vậy chỉ kiểm tra Kubernetes `RoleBinding` là chưa đủ.

**Kiểm soát theo cả hai phía:**

- Kubernetes: ai được tạo Pod/sửa controller trong namespace, ai được tham chiếu SA đó, Pod có cần token không, admission có chặn spec không.
- Cloud: trust policy gắn chính xác cluster/issuer, namespace/SA subject và audience; cloud role cấp đúng resource/action, không có wildcard quá rộng.
- Runtime: metadata endpoint/node role được bảo vệ, egress tới cloud API được kiểm soát, image đáng tin và logs không lộ credential.
- Governance: SA cao quyền không chia sẻ với job CI không đáng tin; tách namespace/cluster theo vùng tin cậy.

Đừng coi việc có annotation cloud role trên ServiceAccount là bằng chứng Pod chắc chắn đã lấy credential; và cũng đừng kết luận thiếu annotation thì mọi provider đều không thể cấp cloud identity qua cơ chế khác. Phải đối chiếu công nghệ identity đang được bật và cloud audit thực tế.

## 8. Mô hình kiểm soát phòng vệ nhiều lớp

### 8.1 Quy tắc số một: thu hẹp quyền tạo và sửa workload

Không cấp `create pods`, `update/patch deployments` hoặc `create jobs` trên namespace chứa SA/Secret nhạy cảm chỉ để “đơn giản hóa CI”. Tách developer namespace, CI runner namespace, namespace ứng dụng nhạy cảm và namespace platform system theo thực tế.

Một Role “deployer” được thiết kế an toàn cần:

1. Xác định resource cụ thể (Deployment nào, namespace nào), verb nào (`get`/`patch`/`update`).
2. Tránh cấp `create pods` nếu quy trình chỉ cần cập nhật version image qua hệ thống GitOps đã được review.
3. Nếu phải cho sửa Deployment, dùng admission để giới hạn template/image/SA/Secret/volume và giới hạn người có thể đổi chính policy.
4. Bảo vệ RBAC và label ownership, tránh tài khoản ít tin cậy tự đổi namespace labels để vượt policy.
5. Xác định quyền `pods/exec`, `pods/portforward`, `pods/attach`, `pods/ephemeralcontainers` riêng, có kiểm toán và giới hạn thời gian.

### 8.2 Tách ServiceAccount theo nhiệm vụ

- Không dùng một SA chung có `ClusterRoleBinding` rộng cho mọi ứng dụng.
- SA ứng dụng thông thường chỉ có Kubernetes API quyền thực sự cần; mặc định workload **không cần** truy cập API.
- Nếu không cần token, đặt `automountServiceAccountToken: false` và không đưa token thủ công vào Pod.
- Cấm hoặc review việc Pod dùng SA đặc biệt, Cloud IAM role và Secret mounts bằng validating admission.
- Tách quyền đọc Secret/KMS của workload thanh toán với quyền deploy UI/CI; tránh chung namespace nếu trust domain khác nhau.

### 8.3 Admission phải kiểm tra Pod và Pod templates

Pod được tạo trực tiếp hay do controller đều đi qua admission tại thời điểm API tạo Pod. Nhưng kiểm soát **ngay khi sửa controller template** giúp phát hiện sai sớm và tránh controller lặp lại lỗi khi tạo Pod. Vì thế policy engine nên phủ các đối tượng cần thiết như Pod, Deployment, StatefulSet, DaemonSet, Job và CronJob.

Các rule cần có:

- Chỉ cho workload nhất định dùng SA trong allowlist.
- Hạn chế Secret/PVC mounts và token projection theo nhóm workload.
- Chặn `privileged`, `hostPath`, host namespaces, host PID, runtime socket và Linux capabilities không cần.
- Quy định image registry/digest/signature và namespace owner.
- Cấm sửa security policy/exemptions hoặc service account annotation bởi danh tính không đáng tin.
- Áp dụng fail-closed khi quyết định bảo mật không thể được kiểm tra; thử rollout/rollback để tránh gián đoạn quy mô lớn.

### 8.4 PSA cần nhưng không đủ

PSA `Baseline` hoặc `Restricted` bảo vệ nhiều thuộc tính Pod khi `enforce` được bật. Tuy nhiên PSA **không** thay policy kiểm tra `serviceAccountName`, Secret name, cloud IAM binding hoặc image signer. Cần phối hợp admission chuyên biệt, RBAC, network, secret manager và inventory.

## 9. Bảng đối chiếu nguy cơ và kiểm chứng cần có

| Đường vào | Điều kiện khiến rủi ro xuất hiện | Biện pháp chặn chính | Kiểm thử |
| --- | --- | --- | --- |
| Tạo Pod với SA cao quyền | `create pods` + SA cùng namespace + token/trust hợp lệ | Giảm quyền tạo Pod, admission SA allowlist, tách namespace | Dry-run với SA được phép và SA bị cấm |
| Tạo Pod mount Secret | `create pods` + Secret cùng namespace + spec được chấp nhận | Secret segmentation, admission Secret refs, hạn chế deployer | Dry-run manifest tham chiếu **Secret giả** |
| Patch Deployment có SA/Secret | `patch deployments` + kiểm soát template | GitOps approval, admission ở controller và Pod | Diff template, dry-run, audit rollout |
| Exec vào Pod đã có secret | `create pods/exec` + process/mount có thể đọc | Không cấp exec thường xuyên, break-glass, audit | `kubectl auth can-i`; review log quyền |
| Ephemeral debug container | `update pods/ephemeralcontainers` + admission cho phép | Hạn chế debug permissions và runtime context | RBAC audit, admission testing |
| Tạo Pod privileged/hostPath | Namespace có thể tạo Pod và admission cho cấu hình host | PSA Restricted/Baseline và policy runtime | PSA negative dry-run |
| SA gắn cloud role quá rộng | Pod dùng SA/trust liên kết cloud IAM | Cloud trust/IAM minimum, tách workload | Cloud IAM review + logs và identity-policy test |
| Có quyền sửa admission policy | Có quyền quản lý webhook/VAP/namespace exemptions | Role separation, audit và bảo vệ policy controllers | Review grants, break-glass tests |

**Lưu ý:** Một vài hàng có thể đồng thời xảy ra. Ví dụ bot CI có `patch deployments`, sửa image của workload có SA cloud quyền cao, sau đó sử dụng đường egress thông thường. Đánh giá rủi ro phải nhìn **chuỗi quyền** chứ không chỉ từng Role rule.

## 10. Lab A — Kiểm tra quyền tạo/sửa workload mà không thay đổi cluster

**Mục tiêu:** phát hiện những identity có quyền điều khiển Pod hoặc controller dù không có `get secrets` trực tiếp. Các lệnh chỉ đọc hoặc gửi `SelfSubjectAccessReview` để đánh giá quyền; **không** đọc giá trị Secret, không in kubeconfig/token.

### 10.1 Điều kiện

- Có `kubectl` và quyền truy cập hợp lệ vào **cluster/namespace do bạn được phép kiểm toán**.
- Biết namespace, owner và giới hạn phạm vi kiểm tra. Không dùng danh tính admin để suy luận quyền của CI robot khác.
- Không cần chạy Pod debug, không tạo RoleBinding hoặc truy vấn dữ liệu khách hàng.

### 10.2 Kiểm tra identity hiện tại

```bash
# Không dùng kubectl config view --raw vì có thể in credential.
kubectl config current-context

# Chọn namespace hiện có được phép kiểm tra; ví dụ chạy sau khi dựng lab B.
NS="wi-escalation-lab"

kubectl auth can-i create pods -n "$NS"
kubectl auth can-i patch deployments.apps -n "$NS"
kubectl auth can-i update deployments.apps -n "$NS"
kubectl auth can-i create jobs.batch -n "$NS"
kubectl auth can-i create pods/exec -n "$NS"
kubectl auth can-i update pods/ephemeralcontainers -n "$NS"
kubectl auth can-i get secrets -n "$NS"
kubectl auth can-i create serviceaccounts/token -n "$NS"
```

**Cách đọc:** mỗi câu trả lời `yes` hoặc `no` tương ứng với quyền đang được đánh giá ở thời điểm gọi. `yes` ở `create pods` cùng `no` ở `get secrets` là **điểm cần review** chứ chưa chứng minh đã có đường trích xuất dữ liệu: phải kiểm tra Pod spec được phép, SA/Secret tồn tại, admission, runtime và egress. Một lệnh báo `Forbidden`/mất kết nối không phải `no` có cơ sở; ghi `INCONCLUSIVE`.

Nếu thực hiện lab A **trước** lab B, thay `NS` bằng namespace **đang tồn tại** và được cấp quyền kiểm toán; không tự tạo namespace hoặc sửa permission của người khác để chạy lệnh chỉ đọc.

Kiểm tra thêm quyền sửa controller Job/CronJob/StatefulSet/DaemonSet khi những resource này có trong phạm vi đội sở hữu. Người có quyền `patch deployments` chưa chắc có quyền `update deployments`; chúng là **verb khác nhau**.

### 10.3 Kiểm kê metadata workload và role binding

Với quyền `list` được cấp:

```bash
# Chỉ in tên và SA gắn vào template; không dump env hay secret values.
kubectl get deployments -n "$NS" \
  -o custom-columns=NAME:.metadata.name,SA:.spec.template.spec.serviceAccountName

kubectl get pods -n "$NS" \
  -o custom-columns=NAME:.metadata.name,SA:.spec.serviceAccountName,AUTOMOUNT:.spec.automountServiceAccountToken

kubectl get rolebindings -n "$NS"
kubectl get serviceaccounts -n "$NS"
```

Các cột có thể hiện `<none>` khi trường không được khai báo: Pod thường dùng SA `default` nếu không chỉ định, còn `automountServiceAccountToken` có thể được mặc định từ ServiceAccount/admission. **Không** coi `<none>` là “không có SA/token”. Để đánh giá Controller thực tế, kiểm tra thêm `Job`, `CronJob` và các templates theo quyền sở hữu; kết quả lệnh chỉ là snapshot.

**Bằng chứng lab A:** bảng ghi danh tính, namespace, từng verb, đối tượng được quyền điều khiển, SA gắn workload, policy bảo vệ và những điểm chưa xác minh. Không ghi credential hoặc nội dung `data` của Secret.

## 11. Lab B — Dùng ServiceAccount và ConfigMap GIẢ để mô phỏng lựa chọn danh tính

Lab này **không trích xuất token** và không chạy mã dưới một danh tính mạnh. Nó kiểm tra hai sự thật: một ServiceAccount có quyền khác SA còn lại và API có thể chấp nhận một Pod **tham chiếu SA được chọn** nếu không có policy bổ sung giới hạn tên SA. Việc chấp nhận manifest **không** chứng minh Pod đã nhận credential hay gọi API thành công.

### 11.1 Dựng namespace và hai ServiceAccount thấp quyền

**Yêu cầu:** cluster Kubernetes thử nghiệm có PSA; tài khoản được phép tạo namespace và Role/RoleBinding trong namespace do mình sở hữu. Không thay đổi namespace production. Nếu namespace đã tồn tại, dừng để xác minh chủ sở hữu trước khi dùng.

```bash
kubectl create namespace wi-escalation-lab
kubectl label namespace wi-escalation-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  --overwrite

NS="wi-escalation-lab"

# Tạo dữ liệu minh họa công khai, không phải Secret.
kubectl create configmap lab-config -n "$NS" \
  --from-literal=note=FAKE_LAB_CONFIG_NO_CREDENTIALS
```

Lưu `lab-identities.yaml` ở **thư mục bài thực hành của người học** (không ghi thêm file trong thư mục học liệu):

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-minimal
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: audit-reader
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: fake-configmap-reader
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["lab-config"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: audit-reader-get-fake-configmap
subjects:
  - kind: ServiceAccount
    name: audit-reader
    namespace: wi-escalation-lab
roleRef:
  kind: Role
  name: fake-configmap-reader
  apiGroup: rbac.authorization.k8s.io
```

```bash
kubectl apply -n "$NS" -f lab-identities.yaml
kubectl get serviceaccounts -n "$NS"
kubectl get rolebindings -n "$NS"
```

Hai SA đều có `automountServiceAccountToken: false` để ngăn tự động gắn Kubernetes API token vào container nếu sau này có ai tạo Pod thử nghiệm. Role chỉ có quyền `get` **một ConfigMap giả** trong đúng namespace, không có quyền đọc Secret và không có quyền cloud IAM được liên kết bởi lab.

### 11.2 Kiểm chứng RBAC ở mức danh tính giả lập

Nếu người làm lab có quyền **impersonate ServiceAccount** được quản trị cho phép:

```bash
AUDIT_SA="system:serviceaccount:wi-escalation-lab:audit-reader"
APP_SA="system:serviceaccount:wi-escalation-lab:app-minimal"

kubectl auth can-i get configmaps \
  --resource-name lab-config -n "$NS" --as="$AUDIT_SA"
kubectl auth can-i get configmaps \
  --resource-name lab-config -n "$NS" --as="$APP_SA"
kubectl auth can-i get secrets -n "$NS" --as="$AUDIT_SA"
kubectl auth can-i create pods -n "$NS" --as="$AUDIT_SA"
```

**Kỳ vọng trong lab không có binding ngoài dự kiến:**

| Identity | get `lab-config` | get Secret | create Pod |
| --- | --- | --- | --- |
| `audit-reader` | yes | no | no |
| `app-minimal` | no | no | no |

Đây là quyền **RBAC lý thuyết theo identity**, không cần token trong container. Nếu API báo `cannot impersonate` thì **lab quyền SA là INCONCLUSIVE**, không tự cấp quyền impersonation toàn cluster để chạy. Nếu kết quả khác, kiểm tra các RoleBinding/ClusterRoleBinding khác vì RBAC là phép hợp quyền, không tự ý sửa binding của người khác.

### 11.3 Dry-run Pod dùng hai SA — không chạy container

Lưu `pod-app-minimal.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lab-minimal
spec:
  serviceAccountName: app-minimal
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Lưu `pod-audit-reader.yaml` với cấu hình bảo mật tương tự nhưng tên Pod và SA khác:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lab-audit-reader
spec:
  serviceAccountName: audit-reader
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Chạy **server-side dry-run**, không tạo Pod thật:

```bash
kubectl apply --dry-run=server -n "$NS" -f pod-app-minimal.yaml
kubectl apply --dry-run=server -n "$NS" -f pod-audit-reader.yaml
```

**Cách diễn giải kết quả:**

- Nếu hai manifest được chấp nhận, admission hiện tại cho phép API caller chọn cả hai SA trong thử nghiệm. **Đây là dấu hiệu cần xét việc đặt SA allowlist**, chưa chứng minh đã lấy được quyền của `audit-reader`.
- Nếu manifest thứ hai bị từ chối bởi policy chuyên giới hạn SA, đó có thể là **bằng chứng kiểm soát tốt**; ghi policy/violation cụ thể.
- Nếu bị từ chối do thiếu `create pods`, image policy, YAML lỗi hoặc API connection thì **INCONCLUSIVE về SA allowlist**; không gán PASS.
- Bởi hai Pod cấu hình `automountServiceAccountToken: false`, không có token dùng để gọi API ở bước này. **Không** thêm cơ chế đọc/hiển thị token để chứng minh “nâng quyền”.

### 11.4 Kết luận của lab B

Role phân quyền `audit-reader` chỉ có `get` một ConfigMap giả, nhưng API caller có quyền tạo Pod có thể **yêu cầu Pod dùng tên SA đó** khi không có rào chắn cụ thể. Trong môi trường thật, hậu quả lớn hơn nếu SA có ClusterRoleBinding hoặc cloud role rộng và token được cấp. Vì vậy phải chặn/giới hạn khả năng **chọn SA, mount dữ liệu và sửa template** theo chính sách, chứ không dựa riêng vào kiểm tra `get secrets`.

## 12. Lab C — Dùng Pod Security Admission chặn một đường tới host

Lab này chứng minh một lớp phòng vệ **khác**: ngay cả khi tài khoản có thể tạo Pod, admission mức Restricted có thể từ chối cấu hình nguy hiểm như `hostPID: true`. PSA **không chặn theo tên SA**, nên không dùng kết quả lab này để kết luận đã ngăn đường dùng `audit-reader`.

### 12.1 Manifest phải bị từ chối

Lưu `pod-hostpid-denied.yaml` (chỉ trong namespace lab):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hostpid-denied
spec:
  hostPID: true
  serviceAccountName: app-minimal
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

```bash
set -euo pipefail
NS="wi-escalation-lab"

if kubectl apply --dry-run=server -n "$NS" \
     -f pod-hostpid-denied.yaml > psa-denial.txt 2>&1; then
  printf '%s\n' 'FAIL: hostPID Pod was admitted' >&2
  exit 1
elif grep -q 'violates PodSecurity' psa-denial.txt &&
     grep -Eq 'host namespaces|hostPID' psa-denial.txt; then
  printf '%s\n' 'PASS: PodSecurity denied hostPID'
else
  printf '%s\n' 'INCONCLUSIVE: failure not proven to be PodSecurity' >&2
  cat psa-denial.txt >&2
  exit 1
fi
```

**Kết quả mong đợi:** báo lỗi từ Pod Security Admission `restricted` về host namespace, không phải lỗi parser/RBAC/không kết nối được API. Kiểm tra dương từ `pod-app-minimal.yaml` ở lab B phải được chấp nhận (nếu cluster không có rule khác từ chối), để tránh kết luận mọi Pod đều bị chặn.

### 12.2 Bài học rút ra

PSA Restricted là lớp quan trọng để hạn chế host access. Nhưng một Pod **không dùng hostPID** vẫn có thể chọn một SA hoặc Secret không phù hợp nếu chưa có policy giới hạn chúng. Cần áp dụng **defense in depth**: quyền tạo/sửa workload + SA/Secret restrictions + Pod Security + cloud IAM/network controls.

### 12.3 Thu dọn namespace lab

Sau khi kiểm tra không có tài nguyên của người khác trong namespace do chính bạn tạo:

```bash
kubectl delete namespace wi-escalation-lab
```

Không áp dụng lệnh này trên namespace dùng chung. Các file manifest `.yaml` và `psa-denial.txt` ở đây là file **thực hành cục bộ**; tài liệu không yêu cầu tạo các file đó trong repository học liệu. Không đưa nội dung log có ID/IP nội bộ vào nơi công khai.

## 13. Ví dụ chính sách admission để chặn dùng ServiceAccount ngoài allowlist

**Ví dụ kiến trúc — không chạy trong lab mặc định:** Kubernetes `ValidatingAdmissionPolicy` với CEL có thể buộc Pod ở **namespace được gắn nhãn opt-in** chỉ dùng SA `app-minimal`. Tạo `ValidatingAdmissionPolicy` và `ValidatingAdmissionPolicyBinding` là thao tác **cấp cluster**; chỉ platform admin được phép mới nên thử trên cluster staging có rollback, sau khi xác nhận phiên bản Kubernetes và provider hỗ trợ.

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: require-app-minimal-sa
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE"]
        resources: ["pods"]
  validations:
    - expression: "has(object.spec.serviceAccountName) && object.spec.serviceAccountName == 'app-minimal'"
      message: "Pod must explicitly use ServiceAccount app-minimal"
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: require-app-minimal-sa-binding
spec:
  policyName: require-app-minimal-sa
  validationActions: [Deny]
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.com/sa-policy: "lab-only"
```

**Giải thích:**

- `matchConstraints` chọn yêu cầu **CREATE Pod**; binding chỉ chọn namespace có nhãn `security.example.com/sa-policy=lab-only`.
- Expression yêu cầu `serviceAccountName` hiện diện và bằng `app-minimal`; cố tình từ chối cả `default`. Hành vi defaulting của field và policy khác phải được thử trên cluster cụ thể.
- `failurePolicy: Fail` ưu tiên không cho qua khi không đánh giá được policy theo ngữ nghĩa Kubernetes tương ứng. Bảo vệ quyền sửa policy, binding và namespace label để tài khoản ít tin cậy không tự thay đổi vùng áp dụng.
- Một Pod `audit-reader` được thử ở lab B **có thể** bị chặn nếu platform admin áp dụng đúng policy và gắn nhãn namespace test; điều này **khác** với PSA Restricted.
- Policy trên chỉ ràng buộc **Pod CREATE**. Controller template của Deployment/Job có thể được API chấp nhận rồi mới bị chặn khi controller tạo Pod. Trong production nên thêm admission dành riêng cho **Deployment/StatefulSet/DaemonSet/Job/CronJob templates**, đồng thời kiểm tra các Pod creation paths thực tế.

Không gắn label `lab-only` bừa bãi lên namespace production, không thay đổi ValidatingAdmissionPolicy ở cluster chung để làm bài tập. Nếu hạ tầng không hỗ trợ API này, có thể sử dụng một policy engine được tổ chức phê duyệt (ví dụ Gatekeeper/Kyverno), với test tương đương và hành vi fail-closed đã được xác minh.

### Ma trận kiểm thử policy sau khi đã được admin cài trong staging

| Trường hợp | Kỳ vọng | Bằng chứng |
| --- | --- | --- |
| Pod `serviceAccountName: app-minimal` trong namespace opt-in | ALLOW nếu vượt các admission khác | Server dry-run chấp nhận |
| Pod `serviceAccountName: audit-reader` trong namespace opt-in | DENY | VAP rejection đúng tên policy/expression |
| Pod bỏ trống `serviceAccountName` trong namespace opt-in | DENY theo rule ví dụ | Rejection đúng policy, kiểm tra defaulting |
| Pod `hostPID: true` | DENY bởi PSA Restricted | Lỗi vi phạm PodSecurity |
| Controller template đổi sang SA cấm | DENY sớm nếu bổ sung controller policy; nếu không, Pod creation phải bị chặn | Admission logs + controller events |
| Tài khoản ít quyền cố sửa nhãn exemption/policy | DENY theo RBAC/admission | `kubectl auth can-i` và audit |

**Không dùng một test thành công làm kết luận toàn cluster đã an toàn.** Phải kiểm chứng từng namespace/team, các controller paths và các ngoại lệ, đồng thời bảo đảm policy không làm hỏng rollout hợp lệ.

## 14. Thiết kế CI/CD và GitOps để không biến deploy token thành quyền cao

Pipeline và GitOps controller thường cần tạo hoặc sửa workload. Nếu token của hệ thống CI bị lộ qua build log, third-party action, runner hoặc artifact, kẻ khác có thể dùng các quyền deploy đó. Phạm vi hậu quả phụ thuộc **RBAC của bot**, namespace triển khai, ServiceAccount của workload và admission.

### Mẫu phân tách nhiệm vụ

```mermaid
flowchart LR
    D["Developer PR"] --> R["Review + static policy checks"]
    R --> CI["CI build, scan, SBOM, sign image"]
    CI --> REG["Immutable registry artifact by digest"]
    REG --> G["GitOps controller có quyền deploy giới hạn"]
    G --> ADM["Admission verify image, SA và Pod security"]
    ADM --> POD["Pod chạy SA tối thiểu"]
    LOG["Audit + policy alerts"] -. "Theo dõi" .-> G
    LOG -. "Theo dõi" .-> ADM
```

Thay vì cấp một token `cluster-admin` cho CI, có thể chia trách nhiệm:

| Thành phần | Quyền nên được cấp | Tránh |
| --- | --- | --- |
| Build runner | Pull source, push image vào registry staging, tạo SBOM/attestation | Kubeconfig admin, cloud role production, đọc mọi Secret |
| Release approver | Phê duyệt artifact digest và manifest đã kiểm tra | Quyền tùy ý sửa admission policy hoặc rolebinding |
| GitOps controller | Chỉ cập nhật namespace/workloads do nó sở hữu; quyền theo resource | Quyền tạo Pod đặc quyền/SA ngoài allowlist, quyền cluster-wide không cần |
| Workload ServiceAccount | Truy cập đúng Kubernetes/cloud API cần cho ứng dụng | Dùng chung cloud owner role, đọc Secret không thuộc dịch vụ |
| Policy controller | Kiểm tra image/Pod templates, hạn chế ngoại lệ | Cho CI ít tin cậy được sửa policy/binding |
| Incident break-glass | Quyền tạm thời có phê duyệt, audit, hạn sử dụng | Credential admin không hết hạn trong repository |

### Kiểm chứng manifest thay vì chỉ kiểm tra Role

Một PR thay đổi Deployment có thể đổi `serviceAccountName` hoặc Secret references mà không thay bất kỳ RoleBinding nào. Vì vậy, ở cấp CI/GitOps cần kiểm tra sự thay đổi:

- `spec.template.spec.serviceAccountName` có khác allowlist không?
- `containers[].image`, `initContainers[].image` và command có được phép không, digest có xác minh?
- `volumes[].secret`, `projected`, `persistentVolumeClaim`, `hostPath` có vượt quyền không?
- `automountServiceAccountToken`, `securityContext`, capabilities và host namespaces có thay đổi không?
- `env[].valueFrom` có trỏ tới Secret khác không? Có xuất hiện giá trị Secret plaintext trong manifest/log không?
- Quyền cloud IAM cho SA, trust subject và audience có đổi theo annotation/identity binding không?

Các công cụ lint/schema chỉ phát hiện cấu trúc. Muốn chứng minh policy được thực thi phải chạy **negative admission tests trên staging** và xem controller rollout events khi workload mới được tạo.

### Kịch bản kiểm thử release gate

| Test ID | Hành vi | Kỳ vọng |
| --- | --- | --- |
| `SA-ALLOW` | Pod/Deployment được duyệt dùng SA ứng dụng đúng | ALLOW |
| `SA-DENY` | Pod dùng SA ngoài allowlist | DENY đúng admission rule |
| `SECRET-DENY` | Pod tham chiếu **Secret giả tên ngoài allowlist** | DENY, không cần tạo/đọc Secret thật |
| `IMAGE-DENY` | Image digest hoặc signer giả không được duyệt | DENY |
| `HOST-DENY` | Pod `hostPID: true` hoặc `hostPath` nhạy cảm | DENY bởi PSA/policy |
| `CONTROLLER-DENY` | Patch Deployment template đổi SA | DENY sớm hoặc Pod CREATE bị deny có bằng chứng |
| `RBAC-DENY` | Bot CI xin `get secrets` hoặc `create clusterrolebindings` | NO |
| `WORKLOAD-ALLOW` | Workload bình thường chạy với SA và luồng cần thiết | ALLOW, ứng dụng Ready |

**Fail closed:** khi không thực hiện được probe vì thiếu quyền, webhook lỗi hoặc policy engine không hoạt động, báo `INCONCLUSIVE`/`FAIL` theo tiêu chí tổ chức; không tự động bỏ kiểm soát để pipeline xanh.

## 15. Audit và phát hiện dấu hiệu lạm dụng quyền workload

### 15.1 Các log cần kết hợp

| Tín hiệu | Tìm gì? | Hạn chế |
| --- | --- | --- |
| Kubernetes API audit | `create pods`, `patch/update deployments`, `create jobs`, `pods/exec`, `pods/ephemeralcontainers`, `serviceaccounts/token` | Cần bật control-plane audit với mức độ/retention phù hợp |
| Admission logs | Pod bị chặn do SA/Secret/host privileges/image policy | Một deny ở policy khác không chứng minh rule cần thử đã hoạt động |
| GitOps/CI audit | Ai phê duyệt rollout, image digest, template thay đổi | Cần ánh xạ identity CI ↔ commit ↔ Kubernetes verb |
| Cloud IAM audit | Quyền cloud nào được SA/workload sử dụng, object nào được gọi | Không thay Kubernetes RBAC audit |
| CNI/egress flows | Pod có kết nối tới API lạ, metadata endpoint hoặc ngoài allowlist | Luồng bị NAT cần đối chiếu Pod identity theo CNI/gateway |
| Runtime signals | Process bất thường, mount host socket, execution ngoài dự kiến | Agent/managed runtime có giới hạn coverage |
| Secret manager / KMS audit | Truy cập bất thường vào secret/key | Cần biết secret nào đang được mount/đọc từ app |

Đối với sự kiện `patch deployments`, lưu **chủ thể API, namespace/name, verb, resourceVersion, request/response status, thời điểm và GitOps revision**, sau đó so sánh template trước/sau. Nếu audit chỉ báo tên resource mà không có nội dung patch vì chính sách giảm log, lấy thay đổi từ GitOps history hoặc bản sao cấu hình đáng tin; không nâng cấp log level bừa bãi làm rò Secret vào audit.

### 15.2 Những cảnh báo có giá trị

- Bot CI tạo Pod trực tiếp trong namespace mà quy trình bình thường chỉ sử dụng GitOps.
- Thay `serviceAccountName` từ `app-minimal` sang một SA có quyền cao, đặc biệt nếu cùng lúc thay image, command hoặc Secret mount.
- Đột ngột thêm `imagePullSecrets`, volume mount hoặc `hostPath` vào Pod template.
- Hành vi `pods/exec`/`ephemeralcontainers` trên workload có access secret mà không có ticket debug.
- SA không thường dùng Kubernetes API bắt đầu gọi `list secrets`, tạo Pod, thay RBAC hoặc gọi cloud API bất thường.
- Policy admission/namespace exemption hoặc RoleBinding bị sửa ngoài khung phê duyệt.
- Node/CNI logs cho thấy lưu lượng tới metadata endpoint hoặc external destination trái allowlist.

Không mặc định mọi hành vi debug hoặc rollout là tấn công; kiểm chứng theo identity, change ticket, git revision và business context. Tuy nhiên nên có **quy trình phản ứng khi hành vi chưa được phép** thay vì bỏ qua vì “đây là managed Kubernetes”.

## 16. Ứng phó sự cố: CI token bị lộ và xuất hiện Pod lạ

Giả sử CI bot có quyền sửa Deployment trong namespace chứa ứng dụng dùng cloud workload identity. Một thay đổi ngoài quy trình xuất hiện: image/command của Deployment bị thay, và lưu lượng outbound tăng.

### Chuỗi xử lý có chủ sở hữu

1. **Xác nhận và bảo toàn bằng chứng:** ghi cluster/namespace, resource UID, Pod UID, image digest, SA, RoleBindings, controller owner references, commit/GitOps revision, audit timestamps, cloud IAM/flow logs. Không in token vào ticket.
2. **Xác định quyền bị lạm dụng:** API caller nào thực hiện `patch/update`, quyền đến từ RoleBinding hay ClusterRoleBinding nào, policy/admission đã cho Pod được tạo ra sao.
3. **Khoanh vùng:** theo runbook, thu hồi token CI, dừng triển khai tiếp, giới hạn egress và cô lập workload có khả năng bị chiếm; cân nhắc tính sẵn sàng và yêu cầu lưu bằng chứng.
4. **Thu hồi credential và quyền:** rotate credential, xem SA projected token, cloud trust role, Secret/KMS access, node metadata exposure; xác định có đường sang namespace/cluster khác hay không.
5. **Phân tích lạm dụng dữ liệu:** tìm Pod creation, Secret/volume refs, `pods/exec`, cloud API calls và đích egress trong thời gian nghi vấn. Không truy cập dữ liệu thật ngoài quyền để “kiểm tra”.
6. **Khắc phục:** restore manifest từ source đã phê duyệt, rebuild/scan/ký image, đặt admission allowlist SA/Secret, giảm quyền CI, cải thiện GitOps approval.
7. **Tái kiểm chứng:** chạy test `SA-ALLOW/SA-DENY`, host privilege deny, RBAC permission checks và traffic tests; kiểm tra không có workload trái phép đang chạy.
8. **Postmortem:** ghi root cause, blast radius, quyền đã bị lạm dụng, thời hạn remediation, owner và quy tắc báo động tái diễn.

Không xóa ngay mọi Pod lạ nếu ảnh hưởng đến điều tra và không giữ nguyên chúng vô hạn nếu đang rò dữ liệu; quyết định cô lập, snapshot, thu thập log hay xóa phải theo incident commander và chính sách forensic. Nếu liên quan managed node/control plane hoặc cloud identity backend, mở case đúng phạm vi với nhà cung cấp; sửa Role/Pod là trách nhiệm vận hành của tổ chức.

### Giới hạn của việc chỉ rotate ServiceAccount token

Token bound có hạn sử dụng và vòng đời Pod, nhưng một incident có thể liên quan **cloud credentials tạm thời**, Secret tĩnh, image bị sửa hoặc IAM trust sai. Chỉ xóa Pod hoặc thay token không bảo đảm quyền đã được thu hồi ở mọi hệ thống. Phải rà soát cloud IAM sessions, credential đã được cấp, backup/log và các ứng dụng đã dùng dữ liệu.

## 17. Chẩn đoán kết quả không như kỳ vọng

| Hiện tượng | Giải thích có thể xảy ra | Cách kiểm chứng an toàn |
| --- | --- | --- |
| `kubectl auth can-i get secrets` báo `no` nhưng policy vẫn cảnh báo nguy cơ | Có `create pods` hoặc `patch deployments` | Kiểm tra Role, controller template và admission SA/Secret |
| Dry-run Pod dùng `audit-reader` được chấp nhận | Không có SA name allowlist đang áp dụng, hoặc namespace chưa chọn policy | Xem admission decision/namespace labels; chưa chứng minh dùng được token |
| Dry-run Pod dùng `audit-reader` bị từ chối | VAP/webhook, PSA hoặc lỗi RBAC khác | Đọc đúng tên rule/error, phân biệt `DENY` với `INCONCLUSIVE` |
| RoleBinding cấp `get` ConfigMap nhưng `can-i --as` báo Forbidden | Người kiểm tra không có `impersonate` | Nhờ operator kiểm chứng; không nới quyền toàn cluster |
| Có `automountServiceAccountToken: false` mà app vẫn được cloud credential | Tích hợp cloud identity có projected token riêng hoặc credential path khác | Kiểm tra thực tế provider/token configuration và IAM audit |
| Deployment update chấp nhận nhưng Pod mới không chạy | Pod CREATE bị admission deny, image pull lỗi hoặc scheduling lỗi | Xem Deployment/ReplicaSet events và Pod admission |
| Update trực tiếp Pod bị API từ chối | Phần lớn PodSpec là immutable sau create | Phân biệt sửa Pod trực tiếp với sửa Pod template/controller |
| PSA Restricted chạy nhưng Pod vẫn dùng SA đặc biệt | PSA không kiểm soát tên SA | Cài/test policy chuyên SA allowlist |
| Admission log thiếu trong sự cố | Audit/admission logging không bật, thiếu quyền hoặc retention hết | Cấu hình telemetry qua đội platform, không giả định không có sự kiện |
| Pod dùng SA cùng namespace nhưng có quyền cross-namespace/cloud | SA được gắn ClusterRoleBinding hoặc cloud trust | Audit rolebindings ở cluster và IAM role ngoài namespace |
| Thêm policy SA khiến mọi rollout lỗi | Rule quá chặt, default ServiceAccount khác, thiếu controller template coverage | Test staging, allowlist theo chủ service và rollback được review |

## 18. Checklist phòng ngừa đường nâng quyền qua workload

- [ ] Đã lập inventory mọi danh tính có `create pods`, `patch/update deployments`, Jobs/CronJobs và debug subresources.
- [ ] Quyền người dùng/CI/GitOps giới hạn theo namespace, resource và verbs; không dùng `cluster-admin` cho deploy bot.
- [ ] Đã kiểm tra **đường gián tiếp** dù `get secrets` trả `no`; không chỉ đọc Role rule trực tiếp.
- [ ] Namespace chứa SA/Secret/cloud role nhạy cảm không cho tài khoản ít tin cậy tạo/sửa workload tùy ý.
- [ ] SA có owner và mức quyền phù hợp, không dùng chung SA quyền cao cho các workload khác trust domain.
- [ ] Pod không cần Kubernetes API dùng `automountServiceAccountToken: false`; các token cần thiết có audience/thời hạn/rotation phù hợp.
- [ ] Có admission giới hạn `serviceAccountName` theo workload và namespace; test dương/âm với SA giả.
- [ ] Có policy giới hạn Secret/PVC/hostPath mounts, projected volumes, image registry/digest/chữ ký và các Pod template fields quan trọng.
- [ ] PSA `enforce=baseline/restricted` được bật ở namespace thích hợp, ngoại lệ có owner/hạn/audit; không nhầm với SA authorization.
- [ ] Admission bao phủ Pod creation do controller và, khi cần, Deployment/StatefulSet/DaemonSet/Job/CronJob template validation.
- [ ] Quyền `pods/exec`, `pods/attach`, `pods/portforward`, `pods/ephemeralcontainers` và `pods/log` được review độc lập.
- [ ] Cloud workload identity trust conditions khớp cluster/issuer/SA/namespace/audience; quyền cloud tài nguyên tối thiểu.
- [ ] Node/metadata endpoint, runtime socket và CNI/network egress được bảo vệ khỏi workload không đáng tin.
- [ ] RBAC role bindings, admission controllers, namespace policy labels và cloud IAM đều có audit và quyền thay đổi hạn chế.
- [ ] CI/CD không giữ kubeconfig hoặc cloud credentials dài hạn trong image/log/artifact; GitOps phê duyệt image digest và manifest diff.
- [ ] Test âm: SA không cho phép bị từ chối; hostPID/privileged bị từ chối; image/Secret refs trái chính sách bị từ chối.
- [ ] Test dương: workload đúng SA/image/policy deploy và thực thi nghiệp vụ bình thường; không gây outage khi siết policy.
- [ ] Các kết quả `Forbidden` do thiếu quyền, lỗi API hoặc webhook không rõ nguyên nhân được đánh dấu `INCONCLUSIVE`, không coi là PASS.
- [ ] Có cảnh báo bất thường khi sửa Pod template, tạo Pod trực tiếp, tạo ephemeral container và sử dụng cloud role.
- [ ] Có runbook cô lập workload, revoke CI/SA/cloud credentials, rà soát blast radius và phục hồi từ manifest/image đã xác minh.

## 19. Câu hỏi tự kiểm tra

1. Vì sao một tài khoản có `get secrets: no` vẫn cần được xem là rủi ro nếu nó có `create pods`?
2. `serviceAccountName` xác định danh tính nào? Nó có đồng nghĩa Linux UID trong container không?
3. Một Pod có thể chỉ định trực tiếp ServiceAccount ở namespace khác không? Vậy tại sao vẫn có thể có quyền cross-namespace?
4. Tại sao `automountServiceAccountToken: false` giảm rủi ro nhưng không tự thay thế admission SA allowlist?
5. Sự khác nhau giữa **tạo Pod trực tiếp** và **sửa Pod template của Deployment** là gì?
6. Vì sao policy chỉ kiểm tra `pods/create` nhưng bỏ qua template controller vẫn có thể tạo ra lỗi vận hành?
7. `pods/exec`, `pods/ephemeralcontainers` và `pods/log` có thể tạo các rủi ro gián tiếp nào?
8. Tại sao RBAC chặn tạo `ClusterRoleBinding` không đồng nghĩa đã chặn dùng SA có quyền mạnh?
9. Pod Security Admission Restricted chặn những kiểu rủi ro nào? Nó có chặn việc chọn tên SA hay tham chiếu Secret theo ứng dụng không?
10. Nếu có Role `get` một ConfigMap giả, lab `kubectl auth can-i --as` có chứng minh Pod đã nhận token và sử dụng quyền đó không?
11. Trong lab dry-run, kết quả `Forbidden: cannot impersonate` có ý nghĩa gì? Bạn có được ghi “SA không có quyền” không?
12. Khi SA được liên kết cloud workload identity, cần kiểm tra những ràng buộc trust nào ngoài Kubernetes RBAC?
13. Tại sao CI chỉ cần triển khai image nhưng được `patch deployments` vào namespace thanh toán có thể là một đường nâng quyền?
14. Muốn chặn Pod dùng SA ngoài allowlist, chính sách admission cần kiểm tra gì và ở những đối tượng nào?
15. Nếu một Deployment update được chấp nhận nhưng các Pod không được tạo vì policy, phải lấy evidence ở đâu?
16. Khi nghi CI token bị lộ, thứ tự hành động nào giúp ngăn lạm dụng và bảo toàn bằng chứng?

## Tài liệu tham khảo chính thức

- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/RoleBinding, quyền resources/subresources, `bind` và `escalate`.
- [Kubernetes — Using RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): ví dụ kiểm tra quyền và cơ chế cộng gộp.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): danh tính Pod và token behavior.
- [Kubernetes — ServiceAccount admin tasks](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/): projected tokens, TokenRequest và thiết lập SA.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret refs trong Pod, rủi ro quyền tạo Pod và phạm vi namespace.
- [Kubernetes — Secrets good practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): giới hạn quyền, tránh Secret exposure và phân vùng workload.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted và giới hạn host access.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): `enforce`, `warn`, `audit` và exceptions.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): expression CEL, policy/binding và validation actions.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): vòng đời và vị trí admission.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/): debug container và các giới hạn.
- [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): Kubernetes API audit trail.

**Ghi nhớ:** Trong Kubernetes, **quyền tạo Pod hoặc sửa workload chính là quyền định hình môi trường chạy và danh tính mà workload có thể dùng**. Một `get secrets: no` riêng lẻ không chứng minh ranh giới an toàn nếu còn đường tạo Pod mount Secret, chọn SA hoặc sửa controller template. Chặn nâng quyền phải kết hợp RBAC tối thiểu, SA/cloud IAM segmentation, admission trên Pod **và** controller templates, PSA, image trust, network controls và các kiểm thử có đối chứng. Kiểm tra trong namespace lab với dữ liệu giả, lưu bằng chứng và không truy cập credential thật.
