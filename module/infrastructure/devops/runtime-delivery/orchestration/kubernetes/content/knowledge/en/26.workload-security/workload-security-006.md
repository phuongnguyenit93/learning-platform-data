# Pod Security Standards với mức Privileged, Baseline và Restricted

## Mục tiêu học tập

Một Pod chạy được không đồng nghĩa với Pod đó **đủ an toàn để chạy trong cluster dùng chung**. Container có thể yêu cầu quyền root, mở rộng Linux capabilities, truy cập filesystem của node hoặc chạy trong namespace của host. Những cấu hình này đôi khi cần thiết cho các thành phần hạ tầng, nhưng thường không cần thiết cho một API, một worker hoặc một batch job thông thường.

Kubernetes công bố **Pod Security Standards (PSS)** với ba mức chính: **Privileged**, **Baseline** và **Restricted**. Chúng là những cấu hình chính sách theo cấp độ để giảm rủi ro từ Pod; cơ chế **Pod Security Admission (PSA)** có thể dùng các chuẩn đó để kiểm tra Pod khi tạo hoặc cập nhật thông qua Kubernetes API.

Bài thuộc chương **Bảo mật workload** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Từ Pod, Deployment và Service đến networking, volume, scheduling, RBAC và autoscaling, mục tiêu là triển khai/giám sát/khắc phục sự cố theo trạng thái mong muốn mà **không mở đặc quyền vô cớ**.

Sau bài học, bạn có thể:

1. Phân biệt **chuẩn PSS** với **cơ chế admission PSA**, RBAC, runtime sandbox và NetworkPolicy.
2. Giải thích trade-off của **Privileged**, **Baseline**, **Restricted** và chọn chính sách theo loại workload.
3. Đọc các kiểm soát quan trọng: `privileged`, `hostNetwork`/`hostPID`/`hostIPC`, `hostPath`, `capabilities`, `allowPrivilegeEscalation`, `runAsNonRoot`, `seccompProfile`, `procMount`, SELinux/AppArmor và volume types.
4. Cấu hình các nhãn namespace `pod-security.kubernetes.io/enforce`, `audit`, `warn` và những nhãn `*-version`.
5. Phân biệt một request **bị từ chối**, một **cảnh báo phía client** và một **audit annotation**.
6. Viết Pod/Deployment đáp ứng các yêu cầu Restricted thường gặp, biết giới hạn khi chuyển đổi image cũ hoặc workload hệ thống.
7. Thực hành an toàn: dùng namespace lab, server-side dry-run và manifest có chủ đích không phù hợp để đọc lỗi, **không thay admission policy cluster-wide**.
8. Lập kế hoạch migrate theo mức **warn/audit → remediate → enforce**, có inventory, rollback và kiểm tra controller tạo Pod.

## 1. PSS là gì và nó kiểm soát rủi ro nào?

### 1.1. Ba mức chuẩn hóa theo ý định sử dụng

| Mức PSS | Triết lý | Workload thường gặp | Kỳ vọng |
|---|---|---|---|
| **Privileged** | Không đặt hạn chế Pod ở tầng **PSS** | Một số tác vụ quản trị hệ thống cần đặc quyền, node agent được quản trị chặt | Không được coi là “an toàn mặc định”; các kiểm soát khác vẫn có thể áp dụng. |
| **Baseline** | Chặn những kỹ thuật **leo thang đặc quyền đã biết** trong khi giữ tương thích cho nhiều ứng dụng | Workload thông thường chưa thể đáp ứng đầy đủ Restricted | Giảm các đặc quyền nguy hiểm, nhưng **chưa bắt buộc non-root hay drop toàn bộ capabilities**. |
| **Restricted** | Dựa trên Baseline, siết chặt thêm theo best practices hardening | API/worker/batch job được thiết kế chạy ít đặc quyền | Yêu cầu chặt hơn về non-root, privilege escalation, seccomp và Linux capabilities. |

Ba mức có tính chất **chồng lên nhau về yêu cầu**: Restricted bao gồm những hạn chế của Baseline rồi bổ sung kiểm soát khác. Privileged là mức không giới hạn theo PSS, **không** có nghĩa mọi Pod được cấp quyền quản trị Kubernetes hoặc được runtime cho phép mọi thao tác.

### 1.2. PSS đặt ra chuẩn, PSA là bộ kiểm tra

~~~mermaid
flowchart LR
    User["Developer / controller<br/>gửi Pod qua API"]
    Auth["Authentication + Authorization<br/>RBAC và authorizers"]
    PSA["Pod Security Admission<br/>đọc nhãn namespace"]
    Rules["Pod Security Standards<br/>Privileged / Baseline / Restricted"]
    Admit["Các bước validation/admission khác"]
    Store["API object và controller"]
    Node["Scheduler / kubelet / runtime"]
    User --> Auth --> PSA
    Rules --> PSA
    PSA --> Admit --> Store --> Node
~~~

Sơ đồ chỉ minh họa khái niệm; thứ tự chi tiết trong chuỗi admission, validation và các webhook có thể phụ thuộc cấu hình API server. Điểm cần nhớ: **PSS không tự chạy một daemon scan Pod**, còn PSA là **một admission controller** dùng các chuẩn đó khi xử lý những request thích hợp.

Ví dụ:

- PSS Baseline quy định container không nên chạy với `securityContext.privileged: true`.
- PSA ở chế độ `enforce=baseline` có thể **từ chối tạo Pod** chứa container privileged.
- Nếu namespace chỉ đặt `warn=baseline`, API request có thể **được chấp nhận**, kèm lời cảnh báo cho client.
- Một hệ thống khác (Kyverno, Gatekeeper, policy engine được tổ chức chọn) cũng có thể tham chiếu cùng chuẩn nhưng có cách thực thi, exceptions và reporting riêng.

### 1.3. Không nhầm PSS với PSP

**PodSecurityPolicy (PSP)** là cơ chế cũ đã bị loại khỏi Kubernetes từ v1.25. **Pod Security Admission** là cơ chế built-in thay thế phổ biến để thực thi các mức PSS qua namespace policy, nhưng **không phải bản sao đầy đủ tính năng PSP**.

PSA không cung cấp mọi dạng logic chính sách có điều kiện như “chỉ image registry X”, “chỉ cho phép path Y”, “đặt default resource limits”, “chặn một label cụ thể”, hoặc kiểm tra image signature. Những nhu cầu này có thể cần admission policy và công cụ bổ sung.

### 1.4. PSS là một lớp defense in depth

Một Pod Restricted vẫn có thể bị khai thác lỗ hổng ứng dụng, lộ Secret hoặc gửi dữ liệu ra ngoài mạng nếu các lớp khác chưa chặn.

| Lớp | Đối tượng bảo vệ | Không thay thế cho |
|---|---|---|
| **RBAC** | Danh tính được phép gọi Kubernetes API | Quyền process trong container và syscalls. |
| **PSS/PSA** | Cấu hình Pod được phép tại admission | Runtime monitoring, image vulnerabilities, network policy. |
| **SecurityContext** | User, capabilities, seccomp, privilege và filesystem của container | Lệnh khai báo không được admission/runtime hỗ trợ. |
| **NetworkPolicy / egress control** | Luồng network giữa Pods và endpoints theo CNI | Filesystem/capabilities hoặc bảo mật API credentials. |
| **Image provenance/scanning** | Chuỗi cung ứng và lỗ hổng image | Phạm vi đặc quyền khi chạy. |
| **Secrets/workload identity** | Credential lifecycle và quyền truy cập hệ thống ngoài | Quyền root/host mount và lateral movement. |
| **Node hardening/runtime sandbox** | Kernel, kubelet, runtime và host isolation | Quyền API và cấu hình ứng dụng. |

**Nguyên tắc:** chọn mức PSS theo risk profile, rồi kết hợp RBAC tối thiểu, image đáng tin cậy, NetworkPolicy, Secret management, audit và giám sát runtime.

## 2. So sánh chi tiết ba mức

### 2.1. Bảng quyết định nhanh

| Khả năng / yêu cầu | Privileged | Baseline | Restricted |
|---|---|---|---|
| Cho phép container `privileged: true` theo PSS | Có | **Không** | **Không** |
| Cho phép `hostNetwork`, `hostPID`, `hostIPC` | Có | **Không** | **Không** |
| Cho phép mount `hostPath` | Có | **Không** | **Không** |
| Có thể chạy process UID 0? | Có | Có thể | **Yêu cầu chạy non-root** theo chính sách |
| `allowPrivilegeEscalation: true` trên Linux | Có | Có thể trong một số cấu hình | **Không** |
| `seccompProfile.type: Unconfined` trên Linux | Có | **Không** | **Không** |
| Có thể không khai báo seccomp trên Linux | Có | Thường có thể | **Cần RuntimeDefault hoặc Localhost** |
| Linux capabilities đặc quyền cao | Cho phép theo PSS | Giới hạn theo allowlist Baseline | **Drop ALL**; chỉ có ngoại lệ add `NET_BIND_SERVICE` |
| HostPort tùy ý | Có | **PSA Baseline** không cho `hostPort` khác 0; một policy engine tùy biến có thể có allowlist riêng | Kế thừa Baseline |
| Volume kiểu filesystem node `hostPath` | Có | **Không** | **Không** |
| Volume `emptyDir`, PVC, ConfigMap/Secret | Có | Có thể | Có trong tập volume được phép |

**Lưu ý phiên bản:** bảng khái quát các yêu cầu trọng tâm. PSS còn điều chỉnh các cấu hình như host process (Windows), AppArmor, SELinux, `procMount`, unsafe sysctls và một số trường được bổ sung theo phiên bản. Phải kiểm tra **chuẩn cho Kubernetes minor version** mà namespace đã pin; không tự coi bảng này là toàn bộ policy engine.

### 2.2. Mức Privileged: không giới hạn theo PSS, không đồng nghĩa nên dùng

Với mức `privileged`, Pod Security Standards **không đặt ra các kiểm soát hạn chế** đối với Pod. Mục tiêu là cho phép các workloads hạ tầng cần truy cập host hoặc tính năng kernel đặc thù trong một phạm vi được quản trị.

Ví dụ use case có thể cần xem xét:

- CNI/CSI agent cần truy cập thành phần host hoặc mạng.
- Node-level observability/debug agent có yêu cầu `hostPID`/mount host được phê duyệt.
- Thành phần hạ tầng cấp cluster không tương thích với Baseline/Restricted theo hướng dẫn vendor.

Điều **không** được suy ra:

- Không phải mọi DaemonSet đều cần toàn bộ privilege.
- Không phải cứ chạy trong `kube-system` là Pod tự được bảo vệ.
- Không phải vì một hệ thống cài `enforce=privileged` thì Pod lập tức chạy root/có mọi capability; đó là **không chặn bởi PSS**.
- Không phải mức Privileged tự bỏ qua RBAC, admission webhooks khác, runtime security, node policy hoặc cloud IAM.

Nếu workload thật cần privilege, phải **cô lập namespace, node pool nếu phù hợp, kiểm soát ServiceAccount, kiểm soát image và audit**. Không dùng mức này cho namespace ứng dụng thông thường để giải quyết tạm lỗi.

### 2.3. Mức Baseline: giảm khả năng thoát sandbox

Baseline chặn những cấu hình được xem là rủi ro đặc quyền cao nhưng vẫn giữ tương thích với nhiều image cũ:

- Không cho container/ephemeral container/init container chạy `privileged: true`.
- Không cho bật `hostNetwork`/`hostPID`/`hostIPC`.
- Không cho `hostPath` truy cập filesystem host.
- Hạn chế `hostPort`, Windows `hostProcess` và Linux capabilities không nằm trong tập cho phép.
- Chặn `seccompProfile.type: Unconfined` và AppArmor Unconfined trong các điều kiện hệ điều hành/phiên bản áp dụng.
- Hạn chế `procMount` khác `Default`, một số trường SELinux không hợp lệ và **unsafe sysctls**.

Điểm **Baseline chưa bảo đảm**:

- Container có thể chạy bằng UID 0 (root trong container) nếu các kiểm soát khác cho phép.
- Container có thể có một số capabilities mặc định mà Restricted yêu cầu loại bỏ.
- Có thể chưa khai báo một seccomp profile cụ thể trong Pod spec.
- Baseline không bắt buộc `readOnlyRootFilesystem: true` hoặc egress policies.

Do đó Baseline phù hợp làm **bước giảm rủi ro đầu tiên** với workload chưa được tối ưu theo non-root, không phải trạng thái an toàn cuối cho mọi ứng dụng.

### 2.4. Mức Restricted: tối thiểu hóa quyền của container

Restricted kế thừa Baseline và bổ sung các yêu cầu quan trọng, nhất là trên Linux:

1. **Chạy non-root:** `runAsNonRoot: true` ở Pod/container scope hợp lệ; không khai báo `runAsUser: 0`.
2. **Không cho privilege escalation:** `allowPrivilegeEscalation: false` tại mỗi container áp dụng.
3. **Drop Linux capabilities:** `capabilities.drop: ["ALL"]`; nếu cần, chỉ cho thêm `NET_BIND_SERVICE` theo chuẩn.
4. **Seccomp bắt buộc:** `seccompProfile.type: RuntimeDefault` hoặc `Localhost` (trên Pod hoặc các container theo phạm vi hợp lệ).
5. **Volume types được giới hạn:** cho phép các volume tạm và persistent theo tập được liệt kê như `configMap`, `secret`, `projected`, `downwardAPI`, `emptyDir`, `persistentVolumeClaim`, `csi`, `ephemeral`; không cho `hostPath` và một số nguồn volume khác không nằm trong tập cho phép.
6. Những ràng buộc Baseline về host namespace, privileged, unsafe sysctls, AppArmor/SELinux và host ports vẫn áp dụng.

**Không có yêu cầu mặc định nào của PSS Restricted buộc phải đặt `readOnlyRootFilesystem: true`.** Đây là biện pháp hardening rất tốt khi ứng dụng hỗ trợ, nhưng **không thuộc điều kiện bắt buộc của PSS Restricted**. Tương tự, PSS không yêu cầu một mức CPU/memory requests/limits cụ thể hoặc image scanning.

### 2.5. Các kiểm tra thay đổi theo hệ điều hành

PSS có những quy tắc áp dụng riêng cho **Linux**. Với Kubernetes version hỗ trợ trường `spec.os.name` và các điều kiện tương ứng, một số checks như capabilities, seccomp, privilege escalation có khác biệt cho Windows Pod.

Không áp nguyên manifest Linux (`runAsUser`, `seccompProfile`, Linux capabilities) sang Windows Pod rồi coi nó là hướng dẫn hợp lệ. Với Windows workloads, phải xem chính sách PSS theo **Kubernetes minor version**, `spec.os.name: windows` và Windows HostProcess/runtime semantics.

### 2.6. Một mức bảo mật không phải một “điểm số”

Một Pod chạy non-root nhưng mount `hostPath: /` là rủi ro khác hẳn một Pod root trong filesystem cô lập. Baseline và Restricted là **tập luật cần đáp ứng toàn bộ**, không phải “đạt 8/10 checks thì gần đủ”.

Ví dụ một Pod đặt `runAsNonRoot: true`, `seccompProfile: RuntimeDefault` nhưng để `privileged: true` **vẫn vi phạm cả Baseline và Restricted**. Admission sẽ xét những trường không phù hợp và có thể trả về nhiều lỗi cùng lúc.

## 3. Pod Security Admission: enforce, audit và warn

### 3.1. Ba chế độ có ý nghĩa khác nhau

PSA cho phép cấu hình **mỗi chế độ độc lập** thông qua namespace labels:

| Mode | Tác động chính | Ai nhìn thấy? | Có chặn Pod không? |
|---|---|---|---|
| `enforce` | Từ chối những thao tác Pod không đạt PSS level tương ứng khi rule áp dụng | Người gửi request nhận API error/Forbidden | **Có** |
| `audit` | Gắn thông tin audit về vi phạm lên sự kiện audit API server | Người có quyền đọc/audit logs, dashboard bảo mật | **Không tự chặn** |
| `warn` | Trả HTTP warning headers để client như kubectl hiển thị cảnh báo | Người/CI chạy lệnh tạo/cập nhật | **Không tự chặn** |

Một namespace có thể chọn `enforce=baseline` để chặn những lỗi nguy hiểm phổ biến, đồng thời `warn=restricted` và `audit=restricted` để đo số workload còn phải cải thiện trước khi bắt buộc Restricted.

**Điều quan trọng:** cùng một Pod có thể được `enforce=baseline` cho phép, nhưng vẫn có warning Restricted. Điều đó **không phải lỗi mâu thuẫn**; hai mức kiểm tra được dùng với hai mục đích khác nhau.

### 3.2. Bộ nhãn namespace

Các nhãn được PSA nhận diện:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: workload-security-lab
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: latest
~~~

Tên labels là một phần Kubernetes PSA API; giá trị mode level có thể là `privileged`, `baseline` hoặc `restricted`.

`latest` khiến mức kiểm tra dựa trên phiên bản PSS mới nhất mà API server đang hỗ trợ. Đối với production và GitOps cần khả năng **lặp lại kết quả** qua cluster upgrade, nên cân nhắc **pin một phiên bản minor cụ thể được cluster hỗ trợ** (ví dụ `v1.35` **chỉ nếu** cụm thực tế hỗ trợ), rồi nâng version sau khi thử trong staging.

**Đừng cố pin một phiên bản tùy ý chỉ vì bài viết sử dụng nó.** Kiểm tra Kubernetes server version, PSS versioned documentation và tính tương thích trước khi thay label.

### 3.3. Phạm vi namespace và các tác động phụ

PSA built-in xác định mức qua **labels của namespace nơi Pod được tạo**. Nó không dùng nhãn `app=web` để đặt mức bảo mật khác nhau cho từng Deployment trong cùng namespace.

Vì vậy:

- Nếu ứng dụng thường và node agent privileged ở cùng namespace, khó áp Restricted chung mà không làm gián đoạn một trong hai nhóm. Nên **tách namespace** theo đặc tính bảo mật.
- Nếu cần ngoại lệ theo ServiceAccount, label hoặc image, PSA thuần namespace labels không phải công cụ policy tùy biến đầy đủ. Cần thiết kế namespace boundary hoặc policy engine phù hợp.
- Namespace nhạy cảm không nên trao quyền tùy ý đổi nhãn PSA cho nhóm triển khai ứng dụng. Đổi `enforce=restricted` thành `enforce=privileged` có thể vô hiệu hóa lớp bảo vệ quan trọng.
- Những labels trên Namespace có thể chịu admission/RBAC riêng của tổ chức; không cho phép app team tự giảm chính sách nhằm bỏ qua lỗi.

### 3.4. Khi thay enforce trên namespace đang có Pod

Thay nhãn `enforce` từ Baseline sang Restricted **không tự động evict Pod đang chạy** chỉ vì Pod cũ không đạt chuẩn mới. Nhưng các yêu cầu tạo Pod **sau đó** (ví dụ rollout, reschedule, HPA scale-out, node drain dẫn đến tạo Pod mới) có thể bị từ chối.

Hệ quả vận hành rất đáng chú ý:

~~~mermaid
sequenceDiagram
    participant Admin as Platform admin
    participant NS as Namespace
    participant DC as Deployment controller
    participant API as API server + PSA
    participant Pods as Pod hiện hữu
    Admin->>NS: Chuyển enforce lên Restricted
    Note over Pods: Pod cũ có thể tiếp tục Running
    DC->>API: Tạo Pod mới sau rollout/scale-out
    API-->>DC: Từ chối nếu Pod template vi phạm
    Note over DC,Pods: Deployment không đạt replicas mong muốn
~~~

Vì vậy, không áp chế độ enforce chặt hơn lên namespace production khi chưa inventory **mọi workload có thể được tạo lại**, bao gồm Job/CronJob, DaemonSet, StatefulSet, init/sidecar/ephemeral containers và những controller/Operator tự sinh Pod.

### 3.5. Controller workload và Pod admission không hoàn toàn giống nhau

Việc `kubectl apply deployment.yaml` thành công **không phải bằng chứng** ReplicaSet sẽ tạo được Pod. PSA có thể phát cảnh báo khi đánh giá Pod template của một số workload controllers, nhưng **chính yêu cầu tạo Pod** mới là chỗ enforce từ chối Pod không phù hợp.

Ví dụ:

~~~text
kubectl apply -f deployment.yaml
  deployment.apps/api configured

kubectl rollout status deployment/api
  chưa đủ replicas / timeout

kubectl describe replicaset ...
  Warning FailedCreate: pods ... violates PodSecurity "restricted:latest"
~~~

Đây là mẫu tình huống, không phải một thông báo lỗi nguyên văn bắt buộc trên mọi cluster. Khi Debug, đọc **ReplicaSet/DaemonSet/Job events** và tình trạng desired/ready, không chỉ xem exit code của lệnh apply Deployment.

### 3.6. PSA exemptions không phải labels để bật/tắt dễ dàng

Pod Security Admission có cấu hình **exemptions** dành cho một số namespace, runtimeClass hoặc user/identity được API server quản trị. Đó là **cấu hình admission cấp cluster**, không phải một trường `metadata.labels` app team tự thêm vào Pod.

Các exemptions có thể khiến Pod bỏ qua những kiểm tra PSA theo cơ chế tương ứng. Quản trị viên cần kiểm kê/phê duyệt, audit và giới hạn phạm vi sử dụng; nếu một namespace được exempt quá rộng, nhãn Restricted không còn là bằng chứng độc lập rằng mọi Pod được xét bởi PSA.

Không đề nghị chỉnh API server admission config hoặc exemption chỉ để sửa lỗi một Deployment. Ưu tiên **sửa Pod spec**, dùng image có khả năng non-root hoặc tách workload hệ thống có yêu cầu đặc quyền thực.

## 4. Các trường PodSpec quan trọng theo PSS

### 4.1. Container scope: app, init và ephemeral container

PSA kiểm tra các container slots phù hợp:

- `spec.containers[]`: container ứng dụng.
- `spec.initContainers[]`: init containers, bao gồm một số cơ chế sidecar init theo Kubernetes version.
- `spec.ephemeralContainers[]`: container debug được bổ sung vào Pod qua API được hỗ trợ.

Một Pod có app container Restricted-compatible nhưng **init container chạy privileged** vẫn không đạt Baseline/Restricted. Một ephemeral debug container không được bỏ qua PSS chỉ vì mục đích “debug tạm”.

### 4.2. Privileged container

~~~yaml
# KHÔNG APPLY: minh họa cấu hình nguy hiểm
securityContext:
  privileged: true
~~~

`privileged: true` mở rộng đặc quyền container đáng kể và có thể bỏ qua các biện pháp kernel/runtime confinement trong nhiều môi trường. Baseline và Restricted cấm trường này được bật.

**Không** chuyển một workload sang namespace `enforce=privileged` chỉ vì image cần ghi log vào `/var/log`. Hãy sửa đường ghi, mount volume đúng quyền, chạy non-root hoặc thay image được hỗ trợ.

### 4.3. Host namespaces và host networking

~~~yaml
# KHÔNG APPLY trong namespace Baseline/Restricted
spec:
  hostNetwork: true
  hostPID: true
  hostIPC: true
~~~

Các cấu hình này tăng khả năng quan sát/tương tác trực tiếp với namespace của node. Với ứng dụng thông thường, truy cập mạng qua **Pod network và Service** thường đủ.

Nếu một agent thật sự cần host PID/network (ví dụ node profiler), hãy phân loại là workload hạ tầng có quyền đặc thù, tổ chức quản lý nó ở namespace/node pool phù hợp và giữ nguyên tắc tối thiểu hóa từng đặc quyền.

### 4.4. HostPath volume

~~~yaml
# KHÔNG APPLY: mount filesystem của node
volumes:
  - name: host-root
    hostPath:
      path: /
      type: Directory
~~~

`hostPath` cho phép Pod thấy filesystem node ở đường dẫn được chỉ định, phụ thuộc mount permissions và container privileges. PSS Baseline và Restricted không cho loại volume này.

Nếu ứng dụng cần lưu dữ liệu:

- Dùng PVC/StorageClass cho dữ liệu cần bền vững.
- Dùng `emptyDir` cho scratch data trong vòng đời Pod.
- Dùng ConfigMap/Secret/projected volume đúng mục đích.
- Không thay `hostPath` bằng cơ chế đặc quyền khác để tiếp tục truy cập root filesystem của node.

### 4.5. Linux capabilities

Linux chia một phần quyền root thành **capabilities**. Mặc định container runtime/image có thể cấp một số capability; Restricted yêu cầu drop toàn bộ, chỉ cho phép thêm `NET_BIND_SERVICE` theo chuẩn.

~~~yaml
securityContext:
  capabilities:
    drop: ["ALL"]
    # Nếu thật sự phải bind cổng đặc quyền trên Linux:
    # add: ["NET_BIND_SERVICE"]
~~~

Một số ứng dụng cũ dựa vào `NET_ADMIN` hoặc `SYS_ADMIN` sẽ không phù hợp Baseline/Restricted. Phải xác định nhu cầu thực, thiết kế lại đường thực thi hoặc đưa thành workload hạ tầng được quản lý, **không dùng wildcard capabilities**.

Khi app nghe cổng HTTP 8080 bên trong container, thường **không cần `NET_BIND_SERVICE`**. Service có thể expose port 80/443 và chuyển tới `targetPort: 8080` mà container không cần quyền bind cổng thấp.

### 4.6. Privilege escalation và non-root

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
  containers:
    - name: app
      image: busybox:1.36
      securityContext:
        allowPrivilegeEscalation: false
~~~

`runAsNonRoot: true` là yêu cầu tránh chạy process với quyền root; `runAsUser: 10001` giúp lựa chọn UID cụ thể nếu image/runtime hỗ trợ. Trường `allowPrivilegeEscalation: false` ràng buộc việc tăng đặc quyền (liên quan kernel no-new-privileges trong môi trường Linux thích hợp).

**Không nhầm hai trường:**

- Pod có `runAsNonRoot: true` nhưng một container `runAsUser: 0` vẫn vi phạm Restricted.
- Một Pod chỉ đặt `allowPrivilegeEscalation: false` **chưa có nghĩa** process đã non-root.
- Baseline vẫn có thể cho Pod chạy root; Restricted đòi chạy non-root.
- Trên một số image, container entrypoint tự yêu cầu root để `chown` hoặc ghi vào hệ thống file: cần sửa image/permission, không tự bỏ yêu cầu bảo mật nếu mục tiêu là Restricted.

### 4.7. Seccomp profile

~~~yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
~~~

Trên Linux, `RuntimeDefault` dùng profile do container runtime cung cấp để giảm tập syscalls được phép. `Localhost` cho phép tham chiếu profile cài trên node theo cơ chế hỗ trợ; nó đòi vận hành profile đúng trên những node có thể schedule Pod.

Phân biệt:

- Baseline chặn đặt rõ `Unconfined`, nhưng có thể không yêu cầu khai báo seccomp trong Pod spec.
- Restricted yêu cầu profile `RuntimeDefault` hoặc `Localhost` với scope hợp lệ.
- Kubelet/runtime có thể có **seccomp defaulting** riêng; tuy nhiên nếu manifest thiếu field mà PSS Restricted yêu cầu, đừng mặc định việc runtime dùng một default profile sẽ làm API manifest đạt Restricted.

Một syscall bị từ chối do seccomp có thể khiến ứng dụng lỗi ở runtime **sau khi** Pod được admission chấp nhận. Việc đạt PSS không chứng minh app đã tương thích với profile; phải chạy integration tests.

### 4.8. AppArmor, SELinux, procMount và sysctls

Ngoài các trường nổi bật, PSS có các kiểm soát khác:

| Nhóm | Mục đích bảo vệ | Lỗi thường gặp |
|---|---|---|
| **AppArmor** | Áp profile confinement ở node hỗ trợ AppArmor; ngăn cố tình chọn `Unconfined` tại những mức không cho phép | Runtime/node không có profile hoặc annotation/field không phù hợp Kubernetes version. |
| **SELinux** | Giới hạn label/type và khả năng tương tác của process/file | File volume có label không tương thích, hoặc spec tự khai báo type bị cấm. |
| **`procMount`** | Tránh tùy chỉnh cách mount `/proc` để làm lộ host/runtime information | Yêu cầu `Unmasked` trái policy. |
| **Sysctls** | Chỉ cho một số `safe sysctls` theo chính sách/version | App/DaemonSet đặt kernel parameter unsafe. |
| **HostPort** | Tránh chiếm port trên host và làm tăng độ phức tạp routing | App dùng `hostPort: 80` thay vì Service/Ingress. |
| **Windows HostProcess** | Hạn chế workload chạy với khả năng host-level trên Windows | Không tương thích với Baseline/Restricted khi bị cấm. |

Không tự suy danh sách đầy đủ các sysctls/SELinux types từ ví dụ ngắn. Chúng có thể thay đổi theo **versioned PSS policy**, nên phải so với tài liệu Kubernetes của phiên bản được chọn.

## 5. Viết Pod tương thích Restricted

### 5.1. Một manifest mẫu có chủ đích rõ ràng

Ví dụ bên dưới minh họa Pod Linux non-root sử dụng `emptyDir`, không cần token Kubernetes API và có các trường Restricted thường gặp:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: restricted-worker
  namespace: workload-security-lab
  labels:
    app: restricted-worker
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          set -eu
          id
          echo "ready" > /work/state.txt
          cat /work/state.txt
          sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 32Mi
~~~

Các điểm cần đọc kỹ:

- **Không có** `hostPID`, `hostIPC`, `hostNetwork`, `hostPath`, `hostPort` hay container privileged.
- `runAsNonRoot: true` và `runAsUser: 10001` tránh chạy UID 0.
- `seccompProfile.type: RuntimeDefault` ở Pod-level áp dụng khi container không override.
- `allowPrivilegeEscalation: false` và `capabilities.drop: ["ALL"]` nằm ở container-level.
- `readOnlyRootFilesystem: true` là **hardening bổ sung**, không phải điều kiện bắt buộc của PSS Restricted.
- `emptyDir` là một volume type Restricted cho phép; `fsGroup` hỗ trợ tình huống file cần writable directory theo khả năng filesystem/kubelet.
- `automountServiceAccountToken: false` giảm việc cấp API credentials khi Pod không cần gọi API; đây cũng là **hardening bổ sung**.
- CPU/memory requests/limits hỗ trợ scheduling và vận hành; PSS Restricted **không** yêu cầu giá trị tài nguyên cụ thể.

**Kết quả admission ≠ kết quả runtime:** manifest có thể đạt Restricted nhưng image không hỗ trợ UID non-root, volume không ghi được hoặc runtime/node không cung cấp profile mà container mong đợi. Phải thử khởi động, quyền file, readiness và workload thật.

### 5.2. Vì sao không đặt mọi securityContext ở Pod-level?

Một số trường chỉ nằm ở container:

~~~yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
  readOnlyRootFilesystem: true
~~~

Trong khi những trường như `runAsNonRoot`, `runAsUser` và `seccompProfile` có thể dùng ở Pod-level với cơ chế override phù hợp. `fsGroup` là trường **Pod-level**, thường dùng cho quyền group của volume.

Với Pod có nhiều containers, cấu hình một app container đúng chưa đủ nếu **sidecar/init/ephemeral container** thiếu trường Restricted bắt buộc. Nên có template/helper dùng chung cho container securityContext, nhưng phải kiểm tra output YAML đã render thay vì mặc định mọi chart thừa kế Pod-level hoàn toàn.

### 5.3. Bản triển khai dạng Deployment

Một Deployment dùng template tương tự:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: restricted-api
  namespace: workload-security-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: restricted-api
  template:
    metadata:
      labels:
        app: restricted-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: busybox:1.36
          command: ["sh", "-c", "echo started; sleep 3600"]
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
~~~

Đây là **mẫu minh họa Pod template**, chưa có HTTP server/readiness probe; không dùng làm Deployment phục vụ production chỉ vì nó đạt Restricted. Cần thực hiện startup/readiness/liveness, Service, observability và security testing phù hợp ứng dụng.

**Điểm đặc biệt khi scale/rollout:** HPA hoặc Deployment tạo thêm Pod từ template này. Nếu template vi phạm PSS ở namespace đang `enforce=restricted`, Pod mới bị từ chối dù tài nguyên Deployment/HorizontalPodAutoscaler vẫn tồn tại.

### 5.4. Các trường không bắt buộc nhưng thường nên có

| Biện pháp | Lợi ích | Có bắt buộc bởi PSS Restricted? |
|---|---|---|
| `readOnlyRootFilesystem: true` | Ngăn container ghi vào root filesystem image | **Không** |
| `automountServiceAccountToken: false` khi không cần API | Giảm rủi ro lộ Kubernetes credentials | **Không** |
| Pin image digest | Tăng tính lặp lại của supply chain | **Không** |
| Image signing/attestation policy | Chỉ cho chạy image đã được tin cậy | **Không** |
| CPU/memory requests và limits | Giảm thiếu capacity và resource abuse | **Không** |
| NetworkPolicy ingress/egress | Giới hạn kết nối mạng theo CNI support | **Không** |
| ResourceQuota/LimitRange | Quản lý tổng tài nguyên namespace | **Không** |
| ServiceAccount RBAC tối thiểu | Giới hạn Kubernetes API access | **Không** |
| Pod annotations cho logging/tracing | Quan sát hệ thống | **Không** |
| Runtime detection/audit | Phát hiện hành vi bất thường sau admission | **Không** |

Đạt PSS Restricted là một điều kiện có ích, nhưng không phải chứng nhận an toàn toàn diện hoặc chuẩn compliance đầy đủ.

### 5.5. Ví dụ Baseline cho phép nhưng Restricted không cho

~~~yaml
# CHỈ DÙNG SERVER DRY-RUN trong lab, không tạo workload thật.
apiVersion: v1
kind: Pod
metadata:
  name: baseline-only-demo
  namespace: workload-security-lab
spec:
  restartPolicy: Never
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "echo baseline-only"]
      securityContext:
        runAsUser: 0
~~~

Pod này không khai báo privileged/hostPath/host namespaces hoặc seccomp Unconfined. Với **Baseline thông thường**, nó có thể được chấp nhận; nhưng nó **không đạt Restricted** vì có `runAsUser: 0`, thiếu yêu cầu non-root và còn thiếu các cấu hình container/seccomp Restricted.

Nó chỉ có tác dụng **đối chiếu chính sách**. Không dùng làm giải pháp production nếu mục tiêu tổ chức là Restricted.

### 5.6. Ví dụ vi phạm ngay cả Baseline

~~~yaml
# CHỈ ĐỂ MINH HỌA — không apply; cấu hình không nên có trong app Pod.
apiVersion: v1
kind: Pod
metadata:
  name: host-access-anti-pattern
  namespace: workload-security-lab
spec:
  hostNetwork: true
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
~~~

Cả `hostNetwork: true` lẫn `privileged: true` đều không đạt Baseline và Restricted. **Không tạo manifest này trong cluster**, kể cả namespace lab nếu không có lý do đặc thù, vì bài học chỉ cần hiểu policy qua ví dụ.

### 5.7. Chỉ thêm quyền bind cổng thấp khi có nhu cầu thật

Một container non-root nghe cổng `8080` có thể được truy cập qua Service `port: 80`, `targetPort: 8080`; không cần khả năng bind cổng thấp trong container.

~~~yaml
ports:
  - name: http
    containerPort: 8080
~~~

Nếu ứng dụng thực sự phải bind cổng dưới 1024 theo môi trường Linux/kernel và chính sách áp dụng, Restricted cho phép ngoại lệ add `NET_BIND_SERVICE`, nhưng hãy xác minh nhu cầu và runtime thực tế. Không cấp lại `NET_RAW`/`SYS_ADMIN` chỉ vì một thao tác bind port gặp lỗi.

## 6. Những rào cản khi chuyển một ứng dụng thực sang Restricted

### 6.1. Image/entrypoint cần root

Một image có `USER root` và entrypoint kiểu:

~~~text
chown -R app:app /var/lib/app
su app -c "start-server"
~~~

nếu bị buộc khởi động trực tiếp dưới UID non-root có thể thất bại ngay ở bước chown, ngay cả khi chính tiến trình server cuối cùng chạy non-root.

Hướng điều chỉnh:

1. Dùng image đã thiết kế hỗ trợ non-root và đường dẫn file rõ ràng.
2. Tạo sẵn thư mục/file đúng UID/GID trong image build nếu không cần thay quyền PVC.
3. Với PVC có dữ liệu thật, chuẩn hóa ownership/`fsGroup`/storage server ACL theo runbook dữ liệu riêng; không tự `chmod -R 777`.
4. Dùng `emptyDir` cho những thư mục cần ghi tạm trên root filesystem đã khóa.
5. Test image với UID thực trên cluster/staging trước rollout.

Nếu một database/operator có yêu cầu UID data directory chặt, việc thêm `runAsNonRoot` và `fsGroup` chưa bảo đảm tương thích. Cần quy trình migration có backup và rollback dữ liệu.

### 6.2. Ứng dụng ghi vào root filesystem

Đặt `readOnlyRootFilesystem: true` có thể làm app báo `Read-only file system` vì ghi vào:

- `/tmp`, `/var/cache`, `/var/run` hoặc thư mục pid/socket.
- Đường dẫn log/cache mặc định của web server.
- Thư mục được image tạo từ build nhưng runtime cần cập nhật.

Cần thay config path và mount riêng một `emptyDir`/PVC phù hợp cho những đường cần ghi. Không gỡ `readOnlyRootFilesystem` chỉ vì app không được kiểm tra cấu trúc path.

**Nhắc lại:** read-only root filesystem **không bắt buộc trong Restricted**, nhưng là biện pháp hardening tốt; nên thử riêng để tách lỗi PSS admission với lỗi app ở runtime.

### 6.3. Init container hoặc sidecar phá chuẩn

~~~yaml
# ANTI-PATTERN — chỉ một init container đã làm Pod không đạt Restricted
initContainers:
  - name: permissions
    image: busybox:1.36
    securityContext:
      runAsUser: 0
      allowPrivilegeEscalation: true
~~~

Không chữa bằng cách tạo một namespace Privileged chung cho ứng dụng và init container. Thay bằng:

- Storage provisioner tạo đúng quyền ban đầu.
- Image build/CI thiết lập quyền cho dữ liệu bundled.
- `fsGroup`, SELinux/ACL/CSI policy theo backend và ứng dụng.
- Công việc migration riêng do platform quản trị, với dữ liệu được backup và không tạo lỗ hổng trong runtime serving Pod.

Sidecar service mesh, log collector, certificate refresher hoặc debugger cũng phải được xem cùng Pod. Nếu vendor sidecar đòi capabilities bị cấm, cần đánh giá version/alternative/architecture, không mặc định ngoại lệ cho cả namespace.

### 6.4. Những thứ đạt Restricted nhưng có thể vẫn nguy hiểm

Một Pod có thể qua PSA Restricted nhưng:

- Dùng image có lỗ hổng hoặc chạy mã không đáng tin.
- Tự động mount ServiceAccount token có quyền `cluster-admin` do RBAC cấu hình sai.
- Truy cập một Secret quá rộng hoặc gửi credential qua network vì thiếu egress controls.
- Mount PVC chứa dữ liệu nhạy cảm với ACL không đúng.
- Không đặt CPU/memory limits và làm cạn node resources.
- Chạy code độc hại trong giới hạn quyền non-root vẫn gây rủi ro cho ứng dụng.
- Bị khai thác qua HTTP/authentication/business logic.

Do đó **Restricted giảm bề mặt tấn công của Pod**, không thay threat modeling, supply-chain security, API authorization hoặc bảo vệ ứng dụng.

## 7. Lab an toàn: Baseline + cảnh báo Restricted → enforce Restricted

### 7.1. Phạm vi và nguyên tắc thử nghiệm

Mục tiêu lab:

1. Tạo một namespace **riêng** và gắn `enforce=baseline`, `warn=restricted`, `audit=restricted`.
2. Dùng `kubectl apply --dry-run=server` để kiểm tra một Pod **Baseline-compatible nhưng vi phạm Restricted**; nhìn warning mà **không tạo Pod đó**.
3. Chuyển namespace lab sang `enforce=restricted`.
4. Thử lại manifest cũ bằng **server dry-run** để thấy API từ chối.
5. Tạo một Pod Restricted-compatible, kiểm tra Running và securityContext thực.
6. Dọn namespace lab chỉ khi chắc chắn do mình sở hữu.

**Không tạo Pod privileged/hostPath** và không đổi nhãn của namespace dùng chung. Lab không cần PVC, Node debug, ClusterRoleBinding, cloud IAM hoặc quyền chỉnh API server config.

Điều kiện:

- Một cluster học tập (kind/minikube/staging được phép), kubeconfig/context đúng.
- Quyền tạo namespace, gắn label namespace, tạo Pod và xem Events.
- Pod Security Admission hoạt động theo cấu hình cluster và không có exemptions khiến test mất ý nghĩa.
- Image `busybox:1.36` pull được; Pod Security Admission và admission policies khác cho phép image này.
- Có CPU/memory capacity và không có Restrictive LimitRange/NetworkPolicy ngoài dự tính.

Nếu không được quyền quản lý namespace riêng, **không tự ý chạy trên namespace production**. Có thể đọc YAML, thực hành validation offline theo môi trường tổ chức cho phép hoặc nhờ platform cấp namespace lab đã cô lập và phê duyệt.

### Bước 1 — Xác định context và quyền

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Chỉ khi đúng cluster test và có quyền:

~~~bash
kubectl create namespace workload-security-lab
kubectl auth can-i update namespaces
kubectl auth can-i create pods -n workload-security-lab
kubectl get namespace workload-security-lab --show-labels
~~~

Nếu không có `update namespaces`, đừng yêu cầu `cluster-admin` chỉ vì bài lab; nhờ platform quản trị namespace. `kubectl auth can-i` chỉ phản ánh authorization, **không tự xác nhận admission labels sẽ được phép thay** (có thể có webhooks/policy khác).

### Bước 2 — Thiết lập Baseline enforce, Restricted warn và audit

Chỉ đổi nhãn của namespace `workload-security-lab` vừa tạo:

~~~bash
kubectl label namespace workload-security-lab \
  pod-security.kubernetes.io/enforce=baseline \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/warn-version=latest \
  pod-security.kubernetes.io/audit=restricted \
  pod-security.kubernetes.io/audit-version=latest \
  --overwrite

kubectl get namespace workload-security-lab --show-labels
~~~

`--overwrite` cho phép chỉnh các labels đã có. Trong **namespace lab riêng**, điều này phù hợp để luyện tập. Với production, không tự chạy `--overwrite` để nâng/hạ policy khi chưa inventory workloads và được phê duyệt.

Chế độ hiện tại:

~~~text
enforce = baseline
warn    = restricted
audit   = restricted

Pod Baseline được phép về mặt PSA enforce.
Pod vi phạm Restricted có thể phát warning/audit thông tin.
Pod vi phạm Baseline bị từ chối.
~~~

### Bước 3 — Xem manifest chỉ đạt Baseline

Lưu thành `baseline-only.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: baseline-only-demo
  namespace: workload-security-lab
spec:
  restartPolicy: Never
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "echo baseline-only"]
      securityContext:
        runAsUser: 0
~~~

**Chỉ kiểm thử ở chế độ server dry-run, không tạo Pod thật:**

~~~bash
kubectl apply --dry-run=server -f baseline-only.yaml
~~~

Với PSA hoạt động như mô tả và không có lớp policy khác chặn:

- `enforce=baseline` **không chặn** vì root process không bị Baseline cấm chỉ bởi UID 0.
- `warn=restricted` hiển thị các thiếu sót Restricted như non-root, `allowPrivilegeEscalation`, drop capabilities, seccomp profile.
- `audit=restricted` có thể ghi annotations/sự kiện audit nếu API server audit được cấu hình; không mặc định học viên có quyền đọc audit logs.

Kết quả khác dự kiến có thể do PSA exemptions, một webhook bổ sung, Kubernetes version, client hiển thị warning, hoặc default namespace policy được cấu hình riêng. Ghi lại **nguyên văn cảnh báo**, không kết luận chỉ từ exit code 0.

### Bước 4 — Nâng mức enforce trong namespace **lab**

Chỉ thực hiện trên namespace do bạn vừa tạo:

~~~bash
kubectl label namespace workload-security-lab \
  pod-security.kubernetes.io/enforce=restricted \
  --overwrite

kubectl get namespace workload-security-lab --show-labels
~~~

Namespace vẫn giữ `warn=restricted` và `audit=restricted`. Từ thời điểm thay đổi, các thao tác Pod thuộc diện enforcement phải đáp ứng Restricted theo version đã gắn.

Thử lại **chỉ server dry-run**:

~~~bash
kubectl apply --dry-run=server -f baseline-only.yaml
~~~

**Kỳ vọng:** API từ chối Pod, thông báo nêu vi phạm mức `restricted:latest` (nội dung exact khác theo version). Ví dụ về logic thông báo:

~~~text
pods "baseline-only-demo" is forbidden:
violates PodSecurity "restricted:latest":
runAsNonRoot != true; runAsUser=0;
allowPrivilegeEscalation not false;
capabilities missing drop=ALL;
seccompProfile not configured
~~~

Đây là **mẫu diễn giải**, không phải thông báo nguyên văn chắc chắn phải xuất hiện. Một số versions báo danh sách field khác; đọc output API server của cluster đang học.

**Lưu ý:** dùng `--dry-run=client` ở đây sẽ không gửi request tới admission ở API server và **không chứng minh** Pod được PSA cho phép. Phải dùng `--dry-run=server` khi kiểm tra chính sách thực.

### Bước 5 — Khai báo Pod Restricted-compatible

Lưu thành `restricted.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: restricted-worker
  namespace: workload-security-lab
  labels:
    app: restricted-worker
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          set -eu
          id
          echo "restricted pod running" > /work/check.txt
          cat /work/check.txt
          sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
      volumeMounts:
        - name: scratch
          mountPath: /work
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 32Mi
~~~

Đây là Pod test không cần ServiceAccount API token, không có NetworkPolicy/Service, không dùng host mounts và không có dữ liệu thật. Container chỉ ghi file giả vào `emptyDir` trong Pod.

### Bước 6 — Dry-run, tạo Pod và đọc trạng thái

~~~bash
kubectl apply --dry-run=server -f restricted.yaml
kubectl apply -f restricted.yaml

kubectl -n workload-security-lab get pods -o wide
kubectl -n workload-security-lab wait \
  --for=condition=Ready pod/restricted-worker --timeout=120s

kubectl -n workload-security-lab describe pod restricted-worker
kubectl -n workload-security-lab logs pod/restricted-worker
~~~

**Kỳ vọng:** Pod được chấp nhận và chạy khi image pull, permission mount và runtime profile được hỗ trợ. Log cho thấy UID non-root và file giả được tạo thành công.

Trường hợp vẫn không chạy:

- `ImagePullBackOff`: registry/image/network.
- `CreateContainerConfigError`: securityContext/image/runtime không tương thích.
- `Permission denied` khi ghi `/work`: quyền filesystem và `fsGroup`/runtime; khác lỗi PSA admission.
- `FailedScheduling`: thiếu CPU/memory, taints/affinity/quota.
- `FailedCreatePodSandBox`/seccomp errors: node/runtime profile và controller logs.

**Không gỡ các trường Restricted để Pod chạy trên production.** Ghi dấu vết, dùng image/runtime được phép hoặc yêu cầu platform hỗ trợ trong lab.

### Bước 7 — Kiểm tra PodSpec thực tế và test đọc/ghi

~~~bash
kubectl -n workload-security-lab get pod restricted-worker -o yaml

kubectl -n workload-security-lab exec restricted-worker -c worker -- id

kubectl -n workload-security-lab exec restricted-worker -c worker -- \
  cat /work/check.txt
~~~

Xác minh:

- `spec.securityContext.runAsNonRoot` là `true`.
- `spec.securityContext.seccompProfile.type` là `RuntimeDefault`.
- `containers[].securityContext.allowPrivilegeEscalation` là `false`.
- `containers[].securityContext.capabilities.drop` chứa `ALL`.
- Pod không dùng `hostPath`/host namespaces/privileged.
- UID thực không phải 0, dữ liệu giả ghi được.

`kubectl get pod -o yaml` cho biết trường cấu hình đã lưu; `id` và app logs cho biết **một phần** hành vi runtime. Cần thêm quan sát runtime/security testing khi triển khai workload thật.

### Bước 8 — Phân biệt bài lab policy với bảo mật ứng dụng thực

Đối với Pod demo, tiêu chí đạt:

| Kiểm tra | Kết quả cần quan sát |
|---|---|
| Baseline enforce + Restricted warn | Pod `baseline-only-demo` **server dry-run có warning**, không được tạo. |
| Restricted enforce | Cùng Pod đó bị **server dry-run từ chối**. |
| Pod Restricted-compatible | Server dry-run qua, Pod được tạo khi hạ tầng phù hợp. |
| Non-root thực tế | `id -u`/log phản ánh UID khác 0. |
| Không privilege escalation | Field `allowPrivilegeEscalation=false` có trên container. |
| No extra Linux caps | `capabilities.drop=["ALL"]`. |
| Seccomp | `RuntimeDefault` có trong PodSpec. |
| Scratch volume | App ghi file giả vào `emptyDir` mà không mount host filesystem. |

**Không suy ra** Pod đã production-ready: image provenance, network isolation, RBAC, Secret scope, app authentication, liveness/readiness và DDoS protections vẫn phải được kiểm tra riêng.

### Bước 9 — Dọn dẹp chính xác

~~~bash
kubectl config current-context
kubectl -n workload-security-lab get pod
kubectl get namespace workload-security-lab --show-labels
~~~

Chỉ khi namespace `workload-security-lab` **do bạn tạo riêng**, không chứa tài nguyên/dữ liệu của người khác:

~~~bash
kubectl delete namespace workload-security-lab
~~~

Nếu dùng namespace lab được tổ chức cấp **có nhiều người dùng**, chỉ xóa đúng `restricted-worker` do mình tạo, theo quy trình; **không xóa namespace hoặc thay đổi nhãn policy của cả nhóm**.

Không xóa PSA webhook, không sửa API server admission config, không xóa SecurityContextConstraints hoặc các policy engine khác của tổ chức chỉ để dọn bài lab.

## 8. Kế hoạch chuyển workload hiện hữu sang Baseline hoặc Restricted

### 8.1. Không “bật Restricted cho toàn cluster” trong một bước

Một cluster đang chạy có thể có:

- Namespace ứng dụng với Pod template chưa khai báo seccomp hoặc non-root.
- Init container chạy root để `chown` PVC.
- Node agents/CSI/CNI components cần host mounts và đặc quyền.
- CRDs/Operators tạo Pods có PodSpecs khác manifest mà app team nhìn thấy.
- CronJobs ít chạy, đến kỳ kế tiếp mới tạo Pod và bị PSA từ chối.
- HPA tăng replica khi tải cao, nhưng Pod mới không được tạo sau khi đổi policy.
- Debug workflows dùng ephemeral containers với securityContext không phù hợp.

Nếu chỉ dán `enforce=restricted` lên namespace mà không inventory, hệ thống có thể trông khỏe trong nhiều giờ vì **Pod đang chạy vẫn tồn tại**, rồi thất bại lúc rollout, node failure hoặc scale-out.

### 8.2. Một kế hoạch sáu giai đoạn

~~~mermaid
flowchart LR
    A["1. Inventory<br/>Pod templates và owners"]
    B["2. Quan sát<br/>warn/audit"]
    C["3. Remediate<br/>images/volumes/securityContext"]
    D["4. Canary<br/>namespace + controller rollout"]
    E["5. Enforce<br/>pin phiên bản policy"]
    F["6. Monitor<br/>admission + SLO"]
    A --> B --> C --> D --> E --> F
~~~

| Giai đoạn | Hoạt động | Điều kiện qua cổng |
|---|---|---|
| **Inventory** | Liệt kê Pod workloads và owner, policy hiện tại, các exceptions | Biết tất cả namespace và ai sở hữu mỗi Pod template. |
| **Warn/audit** | Giữ enforce phù hợp mức hiện tại, dùng `warn/audit=restricted` | Có thống kê những Pod template/request vi phạm, audit pipeline hoạt động. |
| **Remediate** | Chuyển image sang non-root, bỏ hostPath/privileged, chuẩn hóa seccomp/capabilities | Staging Pod được tạo và ứng dụng pass functional/security tests. |
| **Canary** | Áp Restricted ở namespace hoặc tenant thí điểm, test rollout/restart/Job/HPA | Không có FailedCreate, SLO/availability giữ ổn định. |
| **Enforce** | Nâng `enforce` theo change window, pin PSS minor version | Có rollback và on-call, không còn vi phạm đã biết. |
| **Monitor** | Theo dõi failures, audit, version upgrades, runtime behavior | Không còn lỗi admission lặp hoặc permission regressions; có review định kỳ. |

Không chỉ dùng một lần `kubectl get pods --all-namespaces` để inventory, vì nó **không cho thấy Pod đã bị xóa**, lịch CronJob sắp tới, hay template của Deployment/StatefulSet chưa tạo Pods mới.

### 8.3. Inventory đúng controller

Một số lệnh **chỉ đọc**, dùng khi người thực hiện có quyền phù hợp:

~~~bash
kubectl get namespaces --show-labels

# Chỉ trong namespace được cấp quyền:
kubectl -n TEN_NAMESPACE get pod,deploy,statefulset,daemonset,job,cronjob
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o yaml
kubectl -n TEN_NAMESPACE get cronjob TEN_CRONJOB -o yaml
~~~

Lưu ý:

- Deployment/StatefulSet/DaemonSet chứa Pod template tại `spec.template.spec`.
- CronJob thường chứa Pod template sâu hơn ở `spec.jobTemplate.spec.template.spec`.
- Operator/Helm/GitOps có thể render thêm init/sidecar containers hoặc Pod template động.
- Một số webhook mutation có thể **chèn sidecar** vào Pod trước khi PSA đánh giá; cần kiểm tra behavior trong cluster staging thực.
- HPA/scheduler không quyết định securityContext, nhưng tạo/recreate Pod có thể làm vi phạm hiện ra đúng lúc tăng tải.

Nếu không có quyền đọc mọi namespace, yêu cầu các team owner xuất inventory theo phạm vi của họ. Không tự tăng RBAC để quét cluster.

### 8.4. Lập ma trận vi phạm và cách xử lý

| Vi phạm | Tầng phụ thuộc | Cách khắc phục ưu tiên |
|---|---|---|
| `privileged: true` | App/sidecar/hạ tầng | Xác minh nhu cầu; loại bỏ, thay image/driver; nếu cần, tách namespace hạ tầng có review. |
| `hostNetwork/hostPID/hostIPC` | PodSpec, app networking/node agent | Dùng Pod network/Service; tách node agent thật khỏi app thông thường. |
| `hostPath` | Local storage/host integration | PVC, ConfigMap, Secret, emptyDir hoặc giải pháp CSI phù hợp. |
| `runAsUser: 0` | Image/entrypoint, file owner | Chuyển image non-root, chuẩn hóa UID/GID/PVC trước khi rollout. |
| Thiếu `runAsNonRoot` | Pod/container securityContext | Đặt true sau khi image đã tương thích; kiểm tra overrides. |
| Thiếu `capabilities.drop: ALL` | Container securityContext | Drop ALL, thêm `NET_BIND_SERVICE` chỉ nếu cần và được phép. |
| `allowPrivilegeEscalation: true`/unset | Container securityContext | Đặt false khi ứng dụng không phụ thuộc setuid/capability elevation. |
| Thiếu `seccompProfile` | Pod/container securityContext | Dùng RuntimeDefault, test syscalls thực. |
| Dùng `Unconfined` | Runtime/application requirements | Đánh giá mục đích, thay với RuntimeDefault/Localhost profile phù hợp. |
| Init container root chown PVC | Storage image/driver | Provision quyền trước, `fsGroup`/ACL đúng; migration có backup. |
| Một container trong Pod vi phạm | Helm template/webhook/sidecar | Kiểm tra **mọi** container slot, không chỉ app container. |
| Namespace chứa app thường + agent privileged | Phân chia security domain | Tách namespace và policy theo owner/trust boundary. |

### 8.5. Pin version để tránh thay đổi bất ngờ khi nâng Kubernetes

Một lộ trình thực tế:

~~~text
Cluster version hiện đang hỗ trợ PSS v1.X

Staging:
  warn-version: latest
  audit-version: latest
  enforce-version: v1.X (phiên bản đã được chấp thuận)

Production:
  enforce-version: v1.X
  warn-version: latest (để thấy thay đổi sắp tới)
  audit-version: latest

Sau khi kiểm thử phiên bản mới:
  tăng enforce-version theo change control
~~~

`v1.X` là **placeholder**, phải thay bằng Kubernetes minor version mà server thực sự hỗ trợ. Không copy nguyên làm YAML production. Việc pin bảo đảm ý định review tương ứng với một phiên bản PSS cụ thể; nó **không đóng băng** các admission webhooks/authorization/runtime security khác.

### 8.6. Rollback phải có ranh giới bảo mật

Khi rollout bắt đầu bị `FailedCreate` vì Restricted:

1. **Dừng tăng thay đổi**; xem Pod template thực và lý do vi phạm.
2. Thử sửa manifest/image và khôi phục desired replicas trước.
3. Chỉ cân nhắc hạ `enforce` trong một phạm vi được phê duyệt nếu đó là tình huống availability khẩn cấp và security owner chấp nhận rủi ro.
4. Không hạ từ Restricted về Privileged cho namespace chứa nhiều workload theo phản ứng tự phát.
5. Ghi sự cố, thời hạn ngoại lệ và kế hoạch khôi phục Restricted.

Rollback một label `enforce` **không tự khôi phục Pod** đã bị từ chối trong mọi trường hợp. Controller thường tiếp tục reconcile/tạo Pods, nhưng phải kiểm tra trạng thái ReplicaSet/Job/Deployment và application health; một Job đã Failed có thể cần xử lý riêng theo retry policy.

### 8.7. Khi nào nên tách namespace?

Tách namespace là lựa chọn tốt khi:

- Một số Pod bắt buộc host-level access do chức năng node agent.
- Các đội ứng dụng có yêu cầu kiểm soát khác nhau.
- Cần giới hạn ai được thay PSA labels và ai được bind privileged ServiceAccounts.
- Muốn nâng Restricted cho workload thường mà không ảnh hưởng những hạ tầng không tương thích.

Namespace không phải một boundary cách ly tuyệt đối như VM, nhưng nó là **đơn vị chính sách PSA**. Kết hợp RBAC, NetworkPolicy, quotas, node pools và tenancy controls cho những mức độ tin cậy khác nhau.

## 9. Runbook: phân biệt lỗi Pod Security Admission với lỗi runtime

### 9.1. Nhóm lỗi xảy ra lúc nào?

| Thời điểm | Biểu hiện | Tầng điều tra đầu tiên |
|---|---|---|
| `kubectl apply pod` bị từ chối | `Forbidden` hoặc `violates PodSecurity` | Admission PSA/nhãn namespace/PodSpec. |
| `kubectl apply deployment` thành công, không có Pod mới | ReplicaSet Events `FailedCreate` | Pod admission + controller. |
| Pod đã tạo, không schedule được | `Pending`/`FailedScheduling` | Scheduler, resources, taints, topology. |
| Pod `ContainerCreating` kéo dài | `FailedMount`/runtime errors | CSI/volume setup, seccomp/AppArmor/SELinux runtime support. |
| Pod Running rồi `CrashLoopBackOff` | App logs, exec permissions, file path, UID/GID | Image compatibility, start command, volume ownership. |
| Pod Running nhưng không Ready | Readiness failure | App health/network/dependencies, không nhất thiết PSS. |
| Request bị 403 trong app hoặc Kubernetes API | HTTP auth/RBAC | Khác với Pod creation rejected bởi PSA. |

PSA là admission control ở **API request path**; nó không liên tục quét process trong container rồi kill khi process vi phạm một lệnh syscall. Một Pod bị OOMKilled, `Permission denied` hay `Read-only file system` sau khi chạy thường cần xem **runtime và ứng dụng**, không phải chỉ đổi nhãn namespace.

### 9.2. Lệnh quan sát đúng phạm vi

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pod,deploy,replicaset,daemonset,job,cronjob
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
kubectl -n TEN_NAMESPACE describe deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE describe replicaset TEN_REPLICASET
kubectl get namespace TEN_NAMESPACE --show-labels
~~~

Nếu Pod được tạo:

~~~bash
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE logs TEN_POD -c TEN_CONTAINER
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
~~~

Không đăng toàn bộ Pod YAML/logs lên ticket công khai nếu chứa environment variables, configuration hoặc thông tin nhạy cảm. Nếu thiếu quyền đọc Namespace/ReplicaSet, nhờ team owner hoặc platform cung cấp evidence theo RBAC.

### 9.3. Đọc lời báo lỗi PSA

Ví dụ:

~~~text
Error from server (Forbidden):
pods "legacy-app" is forbidden:
violates PodSecurity "restricted:latest":
allowPrivilegeEscalation != false,
unrestricted capabilities,
runAsNonRoot != true,
seccompProfile ...
~~~

Phương pháp xử lý:

1. Xác định namespace và cặp `enforce`/`enforce-version` thực.
2. Lấy **PodSpec đã render** (Helm/Operator/sidecar injection), tìm mọi container/init/ephemeral.
3. Đối chiếu từng trường trong message với bảng PSS ở phiên bản đang dùng.
4. Sửa bằng cách **giảm đặc quyền** và kiểm thử image/storage, không đổi policy để che lỗi.
5. Server-side dry-run lại, rồi thử create Pod trong namespace lab/staging.
6. Khi Pod được tạo, kiểm tra startup, logs, readiness và workload behavior.

Một message có thể liệt kê nhiều vi phạm. Sửa chỉ một field chưa chắc đủ; đối chiếu lại toàn bộ yêu cầu Restricted.

### 9.4. Trường hợp `Forbidden` không phải PSA

Ví dụ:

~~~text
User "system:serviceaccount:apps:deployer" cannot create resource "pods"
in API group "" in the namespace "apps"
~~~

Đây là dấu hiệu cần kiểm tra **authorization/RBAC**, không tự động kết luận do PSS.

Ngược lại:

~~~text
admission webhook "policy.example.test" denied the request:
image registry is not approved
~~~

Lỗi này đến từ **admission policy khác**, dù Pod có thể đáp ứng Restricted. Một yêu cầu có thể bị nhiều lớp từ chối; xác định thông báo đúng để không làm suy yếu một kiểm soát không liên quan.

### 9.5. Những sai lầm khi xem `warn` và `audit`

- `warn` trả cảnh báo tới client khi có request phù hợp. Nó **không** phát một bảng dashboard tự động nếu không có quy trình thu thập.
- `audit` thêm thông tin vào audit flow, nhưng **khả năng lưu/đọc audit logs** phụ thuộc cấu hình API server và backend logging.
- Chỉ có `warn/audit=restricted` không có nghĩa Pod bị từ chối; chỉ `enforce` tương ứng mới chặn theo PSA.
- Namespace `enforce=privileged` vẫn có thể bị chặn bởi webhook khác và vẫn có thể phát `warn=restricted` nếu nhãn cảnh báo được cấu hình.
- Không nhìn thấy warning chưa chứng minh Pod an toàn: client có thể không hiện warnings, API server exemptions có thể áp dụng, hoặc request không nằm trong kiểm tra đang quan sát.

### 9.6. Tách lỗi admission và lệnh chạy thật

~~~mermaid
flowchart TD
    Start["Pod không chạy / không được tạo"]
    Exists{"Pod object có tồn tại?"}
    Admission["Xem API error, owner Events<br/>PodSecurity vs RBAC vs webhook"]
    Running{"Pod được schedule<br/>và containers Running?"}
    Runtime["Xem Pod Events, kubelet,<br/>image/volume/seccomp errors"]
    Ready{"Pod Ready và<br/>app response đúng?"}
    App["Xem UID/GID, filesystem,<br/>logs, probes, dependencies"]
    Done["Đánh giá security + SLO<br/>và ghi lại thay đổi"]
    Start --> Exists
    Exists -->|"Không"| Admission
    Exists -->|"Có"| Running
    Running -->|"Không"| Runtime
    Running -->|"Có"| Ready
    Ready -->|"Không"| App
    Ready -->|"Có"| Done
~~~

Nếu Pod object không tồn tại, `kubectl logs` trên tên Pod không thể cung cấp log: phải xem **error từ request** hoặc **Events của owner controller**. Đây là một điểm chẩn đoán rất thường gặp khi bật `enforce=restricted` lên Deployment đang chạy.

## 10. Bảng khắc phục các lỗi PSS thường gặp

| Dấu hiệu | Đọc theo PSS | Hướng khắc phục an toàn |
|---|---|---|
| `privileged != false` | Baseline/Restricted không cho container privileged | Gỡ đặc quyền, thay image/tool nếu có thể; workload hạ tầng phải được xét riêng. |
| `host namespaces`/`hostNetwork` bị chặn | Pod muốn dùng network/PID/IPC host | Dùng Pod network/Service; tách node agent cần host access. |
| `hostPath volumes` không được phép | Pod muốn mount filesystem node | Thay bằng PVC, `emptyDir`, ConfigMap/Secret hoặc CSI được phép. |
| `allowPrivilegeEscalation != false` | Restricted yêu cầu false trên container Linux | Thêm `allowPrivilegeEscalation: false`, test setuid/app behavior. |
| `unrestricted capabilities` | Restricted yêu cầu drop ALL | Đặt `capabilities.drop: ["ALL"]`, chỉ `NET_BIND_SERVICE` nếu cần. |
| `runAsNonRoot != true` | Pod/container chưa yêu cầu non-root | Đặt `runAsNonRoot: true` và xác minh image chạy không cần UID0. |
| `runAsUser=0` | Restricted không cho khai báo UID0 | Sửa image/user/volume permissions; không chỉ bỏ trường để che root mặc định. |
| `seccompProfile` không hợp lệ | Restricted đòi RuntimeDefault hoặc Localhost | Cấu hình profile hợp lệ, kiểm tra node/runtime. |
| `seccompProfile.type: Unconfined` | Baseline/Restricted chặn | Thay bằng RuntimeDefault/Localhost sau kiểm thử syscalls. |
| `hostPort` bị từ chối | Tranh port trên node hoặc hostPort không trong allowlist | Dùng Service/Ingress/Gateway và `containerPort` bình thường. |
| `procMount: Unmasked` | Không đáp ứng Baseline | Dùng mặc định; nếu agent đặc thù cần khác, review hạ tầng. |
| Unsafe sysctl | PSS chặn sysctl không an toàn theo version | Đưa điều chỉnh node-wide sang vận hành node đã phê duyệt; tránh Pod tùy chỉnh kernel. |
| AppArmor/SELinux field không hợp lệ | Linux security profile/label trái policy | Dùng type/profile được hỗ trợ, test trên node đúng OS. |
| `HostProcess` trên Windows bị chặn | Quyền host-level trái Baseline/Restricted | Xem Windows PSS version và tách workload agent có ngoại lệ quản trị. |
| Init container vi phạm dù app container đạt | Policy xét nhiều container slots | Chuẩn hóa image/entrypoint/securityContext cho init và sidecar. |
| Debug ephemeral container bị từ chối | Debug container cũng phải tuân các ràng buộc áp dụng | Dùng debug image và context tương thích; không nâng namespace privilege. |
| Pod cũ Running nhưng rollout mới bị FailedCreate | Mức enforce đổi, Pod template chưa tương thích | Xem ReplicaSet Events, sửa template rồi rollout có giám sát. |
| Pod qua PSA nhưng `Permission denied` | Filesystem UID/GID/volume, không phải admission | Kiểm tra `id`, ownership, fsGroup, PVC/CSI backend và mount. |
| Pod qua PSA nhưng `Operation not permitted` khi syscall | Seccomp/capabilities/runtime thiếu yêu cầu ứng dụng | Thu thập logs, profile/denial và thay thiết kế theo quyền tối thiểu. |
| Pod qua PSA nhưng `Read-only file system` | `readOnlyRootFilesystem` hoặc volume RO | Tách writable paths và mounts đúng chức năng, không sửa PSS policy. |
| Namespace có `warn=restricted` nhưng không thấy cảnh báo | Request không phù hợp, client không hiển thị, policy/exemption, version | Kiểm tra labels, API response, audit và PSA setup theo quyền. |
| PSA `enforce=restricted` nhưng Pod trái chuẩn vẫn chạy | Pod đã có từ trước, exemptions, request scope hoặc policy khác | Kiểm tra UID thời điểm tạo, admission config và policy ownership; không kết luận chỉ từ Pod Running. |

### 10.1. Sửa đúng trường thay vì nới level

Ví dụ Pod bị từ chối vì thiếu drop capabilities:

~~~yaml
# Trích đoạn trong containers[].securityContext
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
~~~

Đây là một chỉnh sửa **hẹp**, dễ review và không ảnh hưởng security policy của toàn namespace. Nhưng nếu image thực sự đòi một capability bị Restricted cấm, không được thêm nó bằng cách lén bỏ `drop: ["ALL"]`. Cần sửa thiết kế app/sidecar hoặc phân loại nó thành workload hạ tầng ngoại lệ thật.

### 10.2. Sửa volume đúng cách

Nếu một ứng dụng vốn mount host filesystem:

~~~yaml
# Anti-pattern
volumes:
  - name: app-data
    hostPath:
      path: /srv/application-data
~~~

Đối với dữ liệu bền vững, dùng một PVC được storage team quản trị:

~~~yaml
volumes:
  - name: app-data
    persistentVolumeClaim:
      claimName: application-data
~~~

**PVC không tự bảo đảm** access mode, permissions, data migration hoặc backup. Chuyển từ hostPath sang PVC là **di chuyển dữ liệu** thật, cần plan copy/consistency, backup, rollback và test owner UID/GID. Không chỉ đổi hai dòng YAML rồi mặc định file đã đi theo.

### 10.3. Sửa privileged/hostNetwork cho ứng dụng HTTP

Một ứng dụng web chỉ cần lắng nghe cổng `8080` và nhận request qua Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: sample-web
  namespace: workload-security-lab
spec:
  type: ClusterIP
  selector:
    app: sample-web
  ports:
    - port: 80
      targetPort: 8080
      protocol: TCP
~~~

Đây là **minh họa Service**, không phải một tài nguyên được áp dụng trong lab đã hoàn thành. Nó cho thấy ứng dụng có thể dùng Pod networking bình thường; không phải bật `hostNetwork: true` hoặc `hostPort: 80` chỉ để phục vụ port 80 trong cluster.

### 10.4. Quyền file PVC và Restricted là hai lớp khác nhau

Pod `runAsUser: 10001` có thể được PSA Restricted chấp nhận nhưng ứng dụng không ghi được PVC root-owned `0700`. Khi đó:

- Sửa UID/GID/mode/ACL đúng theo ứng dụng và storage driver.
- Dùng `fsGroup` khi filesystem/CSI hỗ trợ và app chấp nhận group access.
- Với dữ liệu đã tồn tại, cần backup/migration theo quy trình.
- Không bật lại root hoặc `privileged: true` chỉ vì `chown` bị `Operation not permitted`.

Đặc biệt NFS `root_squash` có thể khiến init container root cũng **không chown được** share; cần phối hợp storage server owner, không tắt root-squash bừa bãi.

### 10.5. Không dùng lỗi admission làm bằng chứng đã có lỗ hổng runtime

Một manifest vi phạm Restricted là **rủi ro cấu hình** cần sửa, nhưng không chứng minh Pod đã khai thác kernel hoặc chiếm quyền host. Ngược lại, manifest đạt Restricted cũng không chứng minh image sạch lỗ hổng. Báo cáo security nên phân biệt **policy violation**, **runtime denial**, **vulnerability finding** và **confirmed incident**.

## 11. Thiết kế chính sách theo loại workload

### 11.1. Phân loại workload thay vì áp một mức máy móc

| Nhóm workload | Mức nên hướng tới | Điều kiện để quyết định |
|---|---|---|
| API/HTTP backend stateless | **Restricted** | Image non-root, không host access, seccomp compatible, writable paths rõ. |
| Worker đọc queue | **Restricted** | Có graceful shutdown, fsGroup/volumes đúng, không cần Linux capabilities nguy hiểm. |
| CronJob/Job batch | **Restricted** nếu có thể | Init image, task filesystem, API credentials và tạo Pod theo lịch đã được test. |
| StatefulSet database | **Restricted** nếu image/operator hỗ trợ | UID data, PVC/CSI, fsGroup, replication và backup; không thay quyền dữ liệu tùy tiện. |
| Proxy/Ingress/Gateway dataplane | **Restricted hoặc Baseline** tùy implementation | Port binding, capabilities, bind mounts, vendor docs và conformance thực. |
| Service mesh sidecar | Theo mức chung của Pod | Sidecar phải cùng đáp ứng policy; xem injection và image version. |
| Monitoring agent chỉ lấy metrics app | **Restricted** nếu không cần host access | Service/API metrics, RBAC và network reachability. |
| CNI/CSI/node agent cần host access | **Ngoại lệ có quản trị**, có thể cần Privileged | Tài liệu vendor, hostPath/namespaces, RBAC, node pool và audit. |
| Interactive debug cấp node | **Tác vụ ngoại lệ giới hạn thời gian** | RBAC impersonation/exec, approval, môi trường cô lập và logging. |

Không phải cứ thuộc nhóm “database” hoặc “Ingress” thì bắt buộc mức Baseline/Privileged. Mục tiêu vẫn là **ít đặc quyền nhất mà workload vận hành đúng**, dựa trên image/version và storage/network thật.

### 11.2. Namespace là ranh giới quản trị PSA

Một tổ chức có thể sắp xếp:

~~~text
namespace apps-prod
  enforce=restricted
  app deployments, workers, jobs

namespace apps-legacy
  enforce=baseline
  warn/audit=restricted
  danh sách ngoại lệ có owner và ngày hết hạn

namespace node-agents
  privileged policy được platform kiểm soát đặc biệt
  chỉ có daemonsets đã review, RBAC/namespace labels chặt
~~~

Đây là mô hình **quản trị tham khảo**, không phải yêu cầu Kubernetes mọi cluster phải có ba namespace trên. Mức `privileged` ở namespace agent tăng bề mặt tấn công; phải kiểm soát ai có quyền tạo Pod/đổi labels/đổi ServiceAccount và các cơ chế tương ứng.

### 11.3. Tránh để app team tự hạ level

Nếu một người có thể:

1. Tạo Pod trong namespace ứng dụng;
2. Tự chỉnh `pod-security.kubernetes.io/enforce` của namespace từ Restricted sang Privileged;
3. Tạo Pod mới với `hostPath: /`;

thì PSS enforce không còn là bảo vệ đáng tin cậy trước người đó. Nên phân quyền **namespace metadata** cho platform hoặc cơ chế kiểm soát đã được phê duyệt và audit thay đổi nhãn.

Việc giới hạn `update namespaces` bằng RBAC có thể cần bổ sung admission/policy nếu nhiều hệ thống được phép chỉnh các field khác của Namespace. RBAC chuẩn không phân quyền theo từng label key; không giả định có thể “cho sửa labels khác nhưng không sửa nhãn PSA” chỉ bằng một rule RBAC đơn giản.

### 11.4. Exemption có thời hạn, không phải mặc định

Với một node agent thực sự cần các khả năng ngoài Restricted:

- Ghi rõ owner, business justification và phiên bản image.
- Đánh giá host access nào thực sự cần, giảm quyền dư.
- Giới hạn namespace/runtimeClass/user exemptions ở mức thấp nhất có thể.
- Kiểm tra ServiceAccount RBAC, image provenance, Pod spec và node pool exposure.
- Có audit/logging và quy trình xem xét lại ngoại lệ sau upgrade.
- Xác định ngày review hoặc thời hạn bỏ ngoại lệ nếu phần mềm mới hỗ trợ quyền thấp hơn.

**Không chuyển toàn bộ `kube-system` hoặc tất cả ServiceAccounts thành exempt** nếu chỉ một workload đòi host access. Exemptions bị quản trị ở API server có thể bỏ qua PSA kiểm tra, vì vậy cần defense-in-depth chặt hơn.

### 11.5. Pod Security Admission và policy engines có thể phối hợp

Trong cluster nhiều tenant, PSA giúp đặt một **baseline rõ ràng theo namespace**, còn policy engine bổ sung có thể kiểm tra:

- Image registry allowlist, digest, signature/attestation.
- Bắt buộc requests/limits/ResourceQuota.
- Cấm dùng `latest` tag hoặc yêu cầu chart annotations.
- Restrict allowed PVC/StorageClass/CSI drivers.
- Ràng buộc Hostname/network/egress/Secret references.
- Ngoại lệ theo namespace, ServiceAccount hoặc label với governance phù hợp.

Phải có **một thiết kế rõ ai là nguồn chính sách nào**: nếu cùng field bị kiểm tra bởi PSA và webhook khác với điều kiện khác nhau, thông báo lỗi khó hiểu và change review phức tạp. Cần phân biệt từng lớp khi debug.

### 11.6. Chọn level phải đi với threat model

Các câu hỏi cần trả lời:

1. Workload chạy code của ai? Có nhận plugin/script hoặc payload chưa tin cậy không?
2. Nếu container bị chiếm quyền, kẻ tấn công có thể truy cập API token, PVC, Secret hay network nào?
3. Có cần host access thật không, hay chỉ cần dữ liệu/metric cung cấp qua API?
4. Có cần network egress tới Internet hoặc cloud metadata endpoint không?
5. Node chứa workloads thuộc nhiều tenant khác nhau không?
6. Có điều kiện audit/compliance yêu cầu chạy non-root, seccomp, rootfs read-only hay image signature ngoài PSS không?

Một namespace Restricted nhưng ServiceAccount có quyền xem Secrets toàn cluster và network egress không giới hạn **vẫn có thể là rủi ro rất lớn** khi ứng dụng bị khai thác. PSS là lớp bảo vệ, không phải toàn bộ mô hình phân quyền.

## 12. Kiểm chứng PSS trong CI/CD và quản trị thay đổi

### 12.1. Không chỉ lint YAML

Một manifest có cú pháp YAML hợp lệ, API version tồn tại và Helm render thành công **chưa có nghĩa** Pod đạt PSS của namespace đích.

Pipeline nên kiểm tra:

1. **Static lint**: YAML schema, tài nguyên chuẩn, Pod SecurityContext và container slots.
2. **Render**: Helm/Kustomize/operator output, biến môi trường và injection behavior.
3. **Policy check**: so rules của **mức/phiên bản PSS mục tiêu**.
4. **Server-side dry-run trong staging**: API server thật, PSA labels, các admission webhooks thực tế.
5. **Tạo workload test**: kiểm chứng Pod được tạo và app chạy khỏe với image/runtime/CSI thật.
6. **Rollout/failure test**: recreate Pod, canary, HPA scale, CronJob schedule, node failover trong môi trường được phép.

Một công cụ lint offline chỉ chứng minh một subset policy dựa trên phiên bản rule đã cấu hình. Nó không thay được runtime compatibility hay admission configuration thực.

### 12.2. Quy trình kiểm tra manifest trước apply

~~~bash
# Dùng đúng kubeconfig/context staging được cấp.
kubectl config current-context
kubectl get namespace TEN_NAMESPACE --show-labels

# Kiểm tra Pod trực tiếp đối với PSA enforce của namespace.
kubectl apply --dry-run=server -f pod.yaml

# Xem trước thay đổi với quyền/namespace hợp lệ.
kubectl diff -f pod.yaml
~~~

`kubectl diff` có thể trả exit code 1 khi có thay đổi được phát hiện; phân biệt với lỗi API. Server dry-run **không** tạo Pod thực hoặc kiểm chứng image pull/SELinux runtime/PVC file permissions. Nếu namespace không có PSA labels và API server dùng policy mặc định khác, phải hiểu policy thực trước khi diễn giải kết quả.

Với Deployment/DaemonSet/Job:

- Validate Pod template với công cụ hiểu PSS đúng version.
- Nếu API server cho phép tạo Deployment nhưng Pod bị chặn, quan sát **controller events** và kiểm thử Pod thực trong staging.
- Không áp một chart vào production chỉ vì `helm template` không báo lỗi.
- Chú ý templates có sidecar injection hoặc biến khác nhau giữa staging/production.

### 12.3. Các chỉ số và tín hiệu giám sát

| Nhóm tín hiệu | Dữ liệu cần ghi | Lý do |
|---|---|---|
| PSA violations theo mode | Warn/audit/enforce counts và policy versions | Biết tiến độ nâng Restricted và phát hiện regressions. |
| Pod admission failures | API audit/errors, ReplicaSet `FailedCreate`, Job failures | Không bỏ sót workload bị block trước khi có Pod. |
| Workload availability | Desired/Ready/Available replicas, SLO, 5xx | Pod bị từ chối có làm thiếu capacity không? |
| Runtime security denials | Seccomp/AppArmor/SELinux denials, container exits | Pod đạt PSS nhưng process có hoạt động đúng không? |
| Image/volume failures | ImagePullBackOff, FailedMount, Permission denied | Phân biệt vận hành với admission policy. |
| Namespace label drift | Ai thay `enforce`/`warn`/`audit`, tại thời điểm nào? | Ngăn policy bị hạ trái phép. |
| Exception inventory | Namespace/identity/owner/lý do/phiên bản/ngày review | Tránh exemptions tồn tại vô hạn. |

Không cần tạo công cụ giám sát mới chỉ để chạy lab; đây là các mục cần có trong hệ thống vận hành/quan sát production do platform team quản trị.

### 12.4. Bảng đánh giá trước và sau nâng Restricted

| Kiểm tra | Trước thay đổi | Sau thay đổi | Gate |
|---|---|---|---|
| Pod templates vi phạm Restricted | Có/không, nguyên nhân | Không còn ở nhóm được nâng | Không vi phạm ngoài ngoại lệ có approval. |
| Pod creation qua staging | Kết quả server dry-run | Pod được tạo | Không có `violates PodSecurity`. |
| Init/sidecar compatibility | Image, UID, capabilities | Đã thử | Không còn crash do quyền mới. |
| PVC/data permissions | Owner/mode/ACL, CSI driver | Ghi/đọc/khôi phục được | Không mất dữ liệu. |
| Rollout/HPA scale-out | Desired vs Ready | Hồi phục được sau tạo Pod mới | Đạt SLO. |
| Job/CronJob | Pod từ Job được chấp nhận | Hoàn tất công việc | Không lỗi ở lần chạy tiếp theo. |
| Namespace labels/version | Baseline/Warn | Restricted/phiên bản pin | GitOps owner và audit chính xác. |
| Security posture | Trước khi siết | Không cấp quyền mới để “lách” | RBAC/host access không mở rộng. |

**Không chốt migration chỉ vì Pod cũ vẫn Running.** Một trong những test quan trọng nhất là **tạo lại Pod từ controller** trong môi trường test, vì enforce xử lý các request mới.

### 12.5. Một thay đổi có thể gây lỗi dây chuyền

Ví dụ một API dùng Deployment `replicas=3` và HPA:

~~~mermaid
flowchart LR
    Policy["Nâng enforce lên Restricted"]
    Old["3 Pod cũ vẫn Running"]
    Scale["HPA scale 3 -> 6"]
    RS["ReplicaSet tạo 3 Pod mới"]
    Deny["PSA từ chối nếu template vi phạm"]
    SLO["Không thêm backend;<br/>latency/errors tăng"]
    Policy --> Old
    Old --> Scale --> RS --> Deny --> SLO
~~~

HPA có thể tiếp tục đề xuất tăng replica dù Pod admission không đạt. Lúc đó tăng `maxReplicas` không giải quyết vì **mỗi Pod mới đều có cùng template lỗi**. Cần sửa securityContext/image hoặc xử lý theo incident/change-control.

### 12.6. Chứng cứ tối thiểu cho một thay đổi policy

Trong ticket/thay đổi hạ tầng, ghi:

~~~text
Namespace + owner + Kubernetes server version:
PSS level, enforce/audit/warn, các version labels:
Workload controller và manifest revision/image digest:
Danh sách violations trước thay đổi:
Kết quả server dry-run + staging Pod create:
Runtime tests: UID/GID, fs permissions, seccomp, readiness:
Rollout/Job/HPA regression tests:
Exception requests và phê duyệt:
Rollback path + on-call:
SLO/availability sau triển khai:
~~~

Tránh đính kèm Secret values, API tokens hoặc raw audit logs có thông tin nhạy cảm. Có thể lưu mã request, trạng thái kiểm tra và link tới hệ thống kiểm soát truy cập nội bộ.

## 13. Checklist áp dụng ba mức PSS an toàn

### 13.1. Trước khi chọn level

- [ ] Xác định namespace, owner và yêu cầu bảo mật của workload.
- [ ] Phân loại workload app bình thường hay node-level/cluster infrastructure.
- [ ] Không coi Privileged là mức mặc định chỉ vì nó giúp mọi Pod tạo được.
- [ ] Ưu tiên Restricted cho workload ứng dụng nếu image/driver hỗ trợ.
- [ ] Dùng Baseline như bước chuyển tiếp có kế hoạch, không phải chứng nhận bảo mật toàn diện.
- [ ] Biết PSS version tương ứng với Kubernetes server minor và chính sách namespace.
- [ ] Đã kiểm tra admission controller PSA có chạy, exemptions nào áp dụng và có policy engine bổ sung không.

### 13.2. Khi viết Pod manifest

- [ ] Không dùng `privileged: true`, `hostNetwork`, `hostPID`, `hostIPC` cho Pod cần Baseline/Restricted.
- [ ] Không dùng `hostPath` ở Baseline/Restricted; đã chọn volume phù hợp.
- [ ] Container không thêm Linux capabilities bị cấm.
- [ ] Với Restricted Linux, `capabilities.drop: ["ALL"]` ở mọi container cần xét.
- [ ] Với Restricted Linux, `allowPrivilegeEscalation: false` ở từng container.
- [ ] `runAsNonRoot: true` hợp lệ ở Pod/container; không để container `runAsUser: 0`.
- [ ] `seccompProfile` hợp lệ RuntimeDefault hoặc Localhost với Restricted Linux.
- [ ] Không dùng AppArmor Unconfined/unsafe sysctls hoặc `procMount` trái PSS version.
- [ ] Cân nhắc `readOnlyRootFilesystem: true` riêng với app compatibility; biết nó là hardening bổ sung.
- [ ] Chỉ mount ServiceAccount token khi Pod cần Kubernetes API và RBAC cho phép.
- [ ] Xác minh từng init, sidecar và ephemeral container, không chỉ container đầu tiên.
- [ ] Có resource requests/limits, namespace quota và NetworkPolicy theo chính sách bổ sung.

### 13.3. Khi cấu hình namespace

- [ ] Hiểu rõ `enforce`, `warn` và `audit` khác nhau.
- [ ] Đã chọn `enforce-version`/`warn-version`/`audit-version` phù hợp và có review khi cluster upgrade.
- [ ] Đã bật warn/audit để khảo sát trước khi enforce Restricted trên namespace có workload.
- [ ] Namespace có tài nguyên khác người dùng không? Nếu có, không tự đổi labels.
- [ ] Chỉ người/phần mềm quản trị được phép giảm mức PSS namespace.
- [ ] Exemptions có owner, lý do và phạm vi tối thiểu.
- [ ] Không tạo ClusterRoleBinding/privileged namespace chỉ để sửa một lỗi cấu hình Pod.

### 13.4. Khi kiểm chứng rollout

- [ ] Đã dry-run Pod thật trên API server staging với namespace labels giống mục tiêu.
- [ ] Đã kiểm tra controller Pod template và sidecar injection trong render cuối.
- [ ] Đã test tạo Pod mới chứ không chỉ nhìn Pod cũ Running.
- [ ] Đã kiểm tra ReplicaSet/Job/CronJob Events để tìm `FailedCreate`.
- [ ] Pod mới chạy non-root thực, volume permissions và writable paths hợp lệ.
- [ ] Seccomp/capabilities không khiến app startup hoặc health check thất bại.
- [ ] Rollout/HPA scale-out vẫn đạt Ready replicas và SLO.
- [ ] Có rollback/exception được security owner duyệt nếu sự cố xảy ra.

### 13.5. Khi vận hành lâu dài

- [ ] Theo dõi changes ở namespace PSA labels và Cluster admission config.
- [ ] Audit policy violations và những trường hợp bị từ chối tạo Pod.
- [ ] Rà soát image/Helm chart upgrades có thay securityContext/volumes không.
- [ ] Kiểm tra CronJobs/Operators ít hoạt động có tạo Pod sau policy upgrade không.
- [ ] Tránh tự cấp quyền host/privileged để debug khi có lựa chọn ít quyền hơn.
- [ ] Kết hợp PSS với RBAC, NetworkPolicy, image provenance, Secret management và runtime monitoring.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “PSS là một controller chạy liên tục để kill Pod.” | PSS là tập chuẩn; PSA kiểm tra tại admission với request phù hợp. |
| “Bật `enforce=restricted` sẽ tự evict mọi Pod cũ không đạt.” | Existing Pods không tự bị evict chỉ do thay nhãn; Pod mới sau rollout/scale-out có thể bị chặn. |
| “Chỉ có Baseline/Restricted mới là chuẩn PSS.” | PSS có **ba mức**, gồm Privileged không đặt hạn chế Pod của PSS. |
| “Privileged PSS có nghĩa container được chạy privileged.” | Mức policy không ngăn theo PSS, nhưng container chỉ privileged nếu spec/runtime cho phép và các lớp khác không chặn. |
| “Baseline cấm chạy root.” | Baseline giảm cấu hình leo thang quyền nguy hiểm nhưng chưa bắt buộc non-root. |
| “Restricted chỉ là Baseline cộng `runAsNonRoot`.” | Restricted còn thêm seccomp, privilege escalation, capabilities và volume restrictions. |
| “`readOnlyRootFilesystem: true` là điều kiện bắt buộc của Restricted.” | Không; đây là hardening bổ sung. |
| “Restricted yêu cầu image được scan và signed.” | Không; cần supply-chain policy khác. |
| “Chỉ cần `runAsUser: 10001` là đạt Restricted.” | Cần `runAsNonRoot`, seccomp, privilege escalation, drop caps và những quy tắc khác. |
| “`runAsNonRoot: true` chứng minh app chắc chắn chạy được.” | Image/entrypoint/PVC có thể không tương thích; phải test runtime. |
| “Drop ALL capabilities có nghĩa không dùng được Service port 80.” | Pod app có thể nghe 8080, Service expose 80; không nhất thiết cần bind cổng thấp. |
| “Container app đáp ứng Restricted là đủ.” | Init/sidecar/ephemeral container cũng phải tuân các kiểm soát áp dụng. |
| “Pod có `emptyDir` không đạt Restricted.” | `emptyDir` là một volume type được Restricted cho phép. |
| “PVC được phép nên `hostPath` cũng được phép.” | PVC và hostPath khác nhau; hostPath bị Baseline/Restricted cấm. |
| “Baseline cho `seccomp: Unconfined` vì chưa bắt buộc seccomp.” | Baseline chặn **Unconfined được khai báo**, dù thường không buộc khai báo profile. |
| “Restricted trên Windows áp y hệt Linux.” | Một số kiểm soát phụ thuộc `spec.os.name` và phiên bản PSS. |
| “`warn=restricted` sẽ từ chối Pod.” | `warn` phát cảnh báo; `enforce` mới có cơ chế chặn. |
| “`audit=restricted` làm `kubectl` hiện warning.” | `audit` phục vụ audit events; `warn` mới dành cho client warning. |
| “`enforce=baseline` và `warn=restricted` là cấu hình mâu thuẫn.” | Đây là cách hợp lệ để chặn Baseline violations và đo tiến độ hướng tới Restricted. |
| “`latest` bảo đảm hành vi không đổi qua cluster upgrade.” | `latest` theo phiên bản policy mới nhất được API server hỗ trợ; pin version phù hợp giúp ổn định. |
| “`kubectl apply --dry-run=client` đã kiểm tra PSA.” | Client dry-run không chạy admission server; cần server dry-run và test thật. |
| “Deployment `apply` thành công thì Pods đều đạt PSS.” | Controller Pod creation có thể bị PSA từ chối và sinh `FailedCreate` Events. |
| “Namespace có `enforce=restricted` thì mọi Pod chắc chắn được PSA kiểm tra.” | Cần xét cấu hình exemptions, controller/API behavior và quyền thay labels. |
| “PSA giống hệt PSP đã bị loại bỏ.” | PSA thực thi các mức PSS, không có mọi tính năng policy tùy biến của PSP. |
| “Pod Restricted không thể lộ Secret hoặc gửi dữ liệu ra ngoài.” | RBAC, Secret scope, NetworkPolicy và ứng dụng vẫn cần bảo vệ. |
| “Pod đã được admission chấp nhận mà lỗi syscall thì phải hạ policy.” | Có thể là seccomp/runtime compatibility; cần phân tích đúng syscall và thiết kế ít quyền. |
| “RoleBinding/ServiceAccount `cluster-admin` không quan trọng nếu Pod Restricted.” | Credentials/API rights vẫn có thể tạo rủi ro nghiêm trọng dù process non-root. |
| “Muốn debug node phải gắn `hostPath: /` cho Pod app.” | Node debug là tác vụ đặc quyền đặc thù, cần owner, approval và cơ chế cô lập riêng. |
| “Không có warning nghĩa Pod đạt Restricted.” | Có thể client không hiện, exemption, policy khác, request không được kiểm tra như giả định. |
| “Một Pod vi phạm Restricted chắc chắn đã gây sự cố bảo mật.” | Vi phạm chính sách là finding cấu hình; không tự chứng minh runtime exploitation. |

## 15. Câu hỏi tự kiểm tra

1. Ba mức Pod Security Standards là gì và lý do có mức Privileged?
2. Một Pod có `privileged: true` trong namespace `enforce=baseline` sẽ được xử lý như thế nào nếu PSA đang áp dụng?
3. Điểm khác nhau cơ bản giữa PSS và PSA là gì?
4. Vì sao `runAsNonRoot: true` và `allowPrivilegeEscalation: false` không phải cùng một kiểm soát?
5. Một Pod chạy UID 0 nhưng không hostPath, hostNetwork hoặc privileged có thể đạt Baseline không? Có đạt Restricted không?
6. Tại sao Restricted yêu cầu drop `ALL` Linux capabilities, và ngoại lệ `NET_BIND_SERVICE` dùng để làm gì?
7. Với API nghe cổng 8080, có cần thêm `NET_BIND_SERVICE` chỉ vì Service expose port 80 không?
8. Baseline và Restricted khác nhau thế nào về `seccompProfile`?
9. Vì sao một init container `privileged: true` có thể làm cả Pod vi phạm Baseline dù app container không privileged?
10. `hostPath` có khác gì `emptyDir` và PVC về rủi ro bảo mật?
11. `readOnlyRootFilesystem: true` có bắt buộc trong Restricted không? Vì sao vẫn nên xem xét?
12. Các trường Pod-level và container-level `securityContext` nên được chia như thế nào?
13. Với Windows Pod, tại sao không thể áp rập khuôn mọi Linux-only rule?
14. `enforce`, `audit`, `warn` hoạt động khác nhau ở điểm nào?
15. Một namespace `enforce=baseline, warn=restricted` có thể chấp nhận Pod root và vẫn phát warning không?
16. Tại sao nên cân nhắc pin `enforce-version` ở production thay vì luôn dùng `latest`?
17. Vì sao `kubectl apply --dry-run=client` không xác minh được PSA thực?
18. Deployment vừa apply thành công nhưng không có Pod nào mới. Những Events/status nào nên kiểm tra?
19. Khi nâng `enforce` lên Restricted, Pod đang chạy từ trước sẽ bị evict tự động không?
20. Một HPA tăng desired replica nhưng Pods mới bị `FailedCreate` bởi PSA. Tại sao tăng `maxReplicas` không giải quyết được?
21. Pod Restricted chạy non-root nhưng không ghi được vào PVC. Nguyên nhân có thể nằm ở đâu?
22. `warn` có thể hiển thị warning ở client dù `enforce` cho phép request không? Cho ví dụ.
23. Vì sao sửa tất cả namespace bằng `enforce=restricted` trong một thao tác có thể làm hỏng CronJobs ít chạy?
24. Khi workload cần host filesystem thật, tại sao nên tách namespace và review exception thay vì hạ mức toàn bộ namespace ứng dụng?
25. Trong trường hợp nào API server PSA exemptions có thể khiến việc nhìn namespace label không đủ để kết luận Pod đã được kiểm tra?
26. Nếu Pod đạt PSS nhưng ServiceAccount có quyền xem tất cả Secrets và không có egress policy, điều gì vẫn đáng lo?
27. Vì sao một policy engine bổ sung có thể từ chối Pod dù PSS Restricted chấp nhận nó?
28. Khi di chuyển ứng dụng từ hostPath sang PVC, những bước về dữ liệu/permissions nào phải kiểm thử?
29. Một lỗi `Forbidden` do thiếu RBAC khác lỗi `violates PodSecurity` như thế nào?
30. Hãy đề xuất thứ tự inventory → warn/audit → remediate → canary → enforce → monitoring cho một nhóm API production có SLO nghiêm ngặt.

## 16. Tài liệu tham khảo và giới hạn theo phiên bản

Các nguồn chính thức của Kubernetes để đối chiếu thông số của phiên bản đang sử dụng:

1. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): ba mức Privileged, Baseline, Restricted và danh sách các trường được phép theo version.
2. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): cơ chế built-in, nhãn namespace, enforce/audit/warn và version policy.
3. [Kubernetes — Enforce Pod Security Standards with Namespace Labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/): hướng dẫn label và kiểm thử trên namespace.
4. [Kubernetes — Apply Pod Security Standards at the Cluster Level](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-admission-controller/): PSA defaults/exemptions khi quản trị cluster.
5. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): user/group, capabilities, privilege escalation, seccomp và filesystem.
6. [Kubernetes — Seccomp Tutorial](https://kubernetes.io/docs/tutorials/security/seccomp/): RuntimeDefault/Localhost profiles, behavior và cách thử an toàn.
7. [Kubernetes — Pod Security Admission Exemptions](https://kubernetes.io/docs/concepts/security/pod-security-admission/#exemptions): ý nghĩa namespace/runtimeClass/user exemptions.
8. [Kubernetes — Pod Security Standards and Admission migration](https://kubernetes.io/docs/tasks/configure-pod-container/migrate-from-psp/): kế hoạch chuyển từ PSP và lưu ý khi thay policy.
9. [Kubernetes — Pod Security Standards reference source](https://github.com/kubernetes/website/blob/main/content/en/docs/concepts/security/pod-security-standards.md): nội dung chuẩn được duy trì theo tài liệu dự án.
10. [Kubernetes — RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/): quyền tối thiểu cho API và ServiceAccount.
11. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): kiểm soát traffic bổ sung khi CNI hỗ trợ.
12. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): bằng chứng về request/admission và người thao tác.

**Phạm vi:** các ví dụ tập trung **Linux workloads** và API `pod-security.kubernetes.io/*` của Pod Security Admission. Một số checks (Windows HostProcess, Linux seccomp/AppArmor/SELinux/procMount/sysctls), defaults và exemptions phụ thuộc Kubernetes minor, node OS, container runtime và admission configuration. Nếu tổ chức dùng OpenShift SCC hoặc admission engine khác, cần đối chiếu **cơ chế thực thi thực tế**; không áp dụng trực tiếp các giả định về PSA labels cho mọi nền tảng.

**Ghi nhớ:** **Privileged** không đặt hạn chế theo PSS, **Baseline** chặn nhiều cấu hình leo thang đặc quyền phổ biến, còn **Restricted** bổ sung non-root, no privilege escalation, seccomp và drop capabilities. **PSS mô tả tiêu chuẩn; PSA thực thi thông qua namespace labels**: `enforce` từ chối, `warn` cảnh báo, `audit` ghi vết. Đừng bật Restricted cho workload production chỉ vì các Pod hiện hữu vẫn Running: hãy đo vi phạm, sửa image/PodSpec/volumes, thử **Pod creation sau rollout**, xác minh SLO và giữ đúng ranh giới bảo mật của namespace.
