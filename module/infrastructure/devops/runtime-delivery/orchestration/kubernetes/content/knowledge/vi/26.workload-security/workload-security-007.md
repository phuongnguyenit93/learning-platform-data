# Pod Security Admission với chế độ enforce, audit và warn

Một nhóm phát triển muốn giảm rủi ro container chiếm quyền trên node. Họ dự định áp dụng **Pod Security Standards (PSS)** mức **restricted** cho namespace sản xuất. Nhưng namespace đang có Deployment sử dụng image cũ chạy root và một DaemonSet gắn hostPath. Nếu chuyển thẳng sang restricted mà không kiểm tra, controller có thể tạo Deployment object nhưng **không tạo được Pod mới** vì admission từ chối. Việc dán nhãn namespace cũng **không tự xóa những Pod đang chạy**.

Kubernetes cung cấp **Pod Security Admission (PSA)** để đánh giá Pod và những workload templates liên quan theo các mức bảo mật chuẩn. PSA có **ba chế độ độc lập**: **enforce** từ chối Pod không tuân thủ; **audit** ghi nhận vi phạm trong audit events; **warn** trả cảnh báo cho người/công cụ gửi request. Nhờ đó platform team có thể **quan sát trước, sửa workload rồi mới nâng mức enforcement**, giảm nguy cơ gián đoạn.

Bài thuộc chương **Bảo mật workload** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Chủ đề kết nối Pod, Deployment/DaemonSet/Job, scheduling, Service, networking, volumes, RBAC và autoscaling; hướng tới triển khai, cập nhật, giám sát và xử lý sự cố theo **trạng thái mong muốn** và vận hành an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của PSA trong luồng Kubernetes API request và những giới hạn của nó.
- Phân biệt ba mức PSS: **privileged**, **baseline**, **restricted**; không nhầm mức PSS privileged với trường container **privileged: true**.
- Phân biệt **enforce**, **audit**, **warn** về kết quả, tín hiệu quan sát và khả năng chặn.
- Thiết lập sáu namespace labels gồm ba mode và ba **-version**.
- Hiểu lý do dùng **enforce=baseline**, **audit=restricted**, **warn=restricted** khi chuẩn bị nâng mức bảo mật.
- Phân biệt hành vi với Pod mới, Pod đã tồn tại và Deployment/Job/DaemonSet chứa Pod template.
- Viết **Pod manifest tuân thủ restricted trên Linux** bằng securityContext, capabilities và seccomp.
- Biết PSA **không mutate/default** các trường Pod còn thiếu.
- Phân biệt lỗi PSA với **RBAC Forbidden**, ResourceQuota, image policy, NetworkPolicy và lỗi scheduler/kubelet.
- Lập kế hoạch triển khai theo thứ tự **warn/audit trước enforce** có rollback và quan sát.
- Thực hành **server-side dry-run** với Pod không đạt baseline hoặc restricted mà **không thực sự tạo Pod đặc quyền**.
- Hiểu **namespace/user/RuntimeClass exemptions** cấp API server và rủi ro sử dụng.
- Áp dụng checklist kiểm tra Pod security khi CI/CD, GitOps hoặc controller tạo workload.

## 2. Vị trí Pod Security Admission trong API request

~~~mermaid
flowchart TD
    C["kubectl / GitOps / controller"] --> A["API Server: Authentication"]
    A --> Z{"Authorization / RBAC"}
    Z -->|Không cho phép| D["403 Forbidden theo RBAC"]
    Z -->|Cho phép| M["Admission chain"]
    M --> P{"Pod Security Admission"}
    P -->|Enforce vi phạm| E["Từ chối Pod"]
    P -->|Warn vi phạm| W["Trả Warning header"]
    P -->|Audit vi phạm| U["Gắn audit annotation"]
    W --> V["Các kiểm tra admission / validation khác"]
    U --> V
    P -->|Enforce đạt| V
    V --> S["API object và controllers"]
~~~

Sơ đồ là **mô hình khái niệm**, không mô tả chính xác thứ tự tất cả admission plugins. **Warn/audit không bảo đảm request được chấp nhận**, vì enforce hoặc policy khác vẫn có thể từ chối.

| Lớp | Câu hỏi | Dấu hiệu |
| --- | --- | --- |
| Authentication | Ai gửi request? | 401 khi credential không hợp lệ |
| Authorization/RBAC | Identity được create Pod trong namespace không? | 403 thiếu create pods |
| Pod Security Admission | Pod có tuân thủ PSS đang áp dụng không? | Enforce từ chối Pod chạy root |
| Admission khác | Có vi phạm quota, image/signature, policy tổ chức? | Validation/admission errors |
| Scheduler | Có node phù hợp với requests, taints, PVC topology? | FailedScheduling |
| Kubelet/CNI/CSI | Node có chạy được container, mount volume? | ImagePullBackOff, FailedMount |
| Ứng dụng | Process có chạy đúng, probes có đạt? | CrashLoopBackOff, NotReady |

**PSA kiểm tra cấu hình bảo mật của Pod, không scan image CVE, không tạo NetworkPolicy, không cấp RBAC và không kiểm soát CPU usage.**

### 2.1. Admission khác runtime

Một Pod có đủ requests.cpu/memory vẫn có thể bị PSA chặn nếu không có securityContext phù hợp. Một Pod tuân thủ restricted vẫn có thể Pending vì thiếu node, PVC không bind hoặc image không pull được. Không dùng một tín hiệu để kết luận nguyên nhân ở tầng khác.

### 2.2. PSA là API server admission plugin

PSA hoạt động khi API server có bật **PodSecurity admission plugin** với cấu hình và namespace labels thích hợp. Không cần thêm sidecar agent vào mỗi Pod. Tuy nhiên cluster tự quản và managed clusters có thể có defaults, exemptions và admission plugins khác nhau; phải kiểm tra cấu hình thật thay vì suy từ phiên bản Kubernetes.

## 3. Pod Security Standards: ba mức

**Pod Security Standards (PSS)** là các tập ràng buộc được Kubernetes xác định sẵn, được PSA sử dụng.

| Mức | Mục tiêu | Đặc điểm |
| --- | --- | --- |
| **privileged** | Không hạn chế theo PSS | Mức mở nhất, cần governance bằng lớp khác |
| **baseline** | Chặn các hình thức leo thang đặc quyền phổ biến | Hạn chế privileged containers, host namespaces, hostPath, host ports và một số cấu hình nhạy cảm |
| **restricted** | Hardening chặt hơn, xây trên baseline | Thêm yêu cầu non-root, seccomp, capabilities, privilege escalation và giới hạn volume types theo OS/version |

### 3.1. Privileged profile không tự tạo privileged container

Nhãn:

~~~yaml
pod-security.kubernetes.io/enforce: privileged
~~~

là **mức PSS không áp đặt kiểm tra bổ sung**. Nó không tự sửa Pod thành **securityContext.privileged: true**, không cấp hostPath, không vượt RBAC và không bỏ qua các admission policies khác. Không chọn mức privileged chỉ để né lỗi mà chưa đánh giá rủi ro workload.

### 3.2. Baseline

Baseline nhằm hạn chế các thực hành dễ dẫn tới node compromise:

- Container **privileged: true**.
- **hostNetwork**, **hostPID**, **hostIPC**.
- Sử dụng volume **hostPath**.
- Host ports không được phép theo policy.
- Một số Linux capabilities nguy hiểm.
- Các giá trị không an toàn của AppArmor, SELinux, seccomp, procMount và sysctls theo phiên bản chuẩn.

Baseline **không bắt buộc mọi ứng dụng chạy non-root**, nên một Pod tối giản có thể đạt baseline nhưng bị restricted cảnh báo.

### 3.3. Restricted

Restricted bổ sung những yêu cầu đáng chú ý cho Linux Pods:

- **runAsNonRoot: true** tại Pod/container scope phù hợp.
- **runAsUser**, nếu khai báo, không được bằng **0**.
- **allowPrivilegeEscalation: false** cho containers Linux.
- **capabilities.drop: ["ALL"]**; chỉ một số capabilities bổ sung được cho phép theo chuẩn, thường **NET_BIND_SERVICE**.
- **seccompProfile.type** phù hợp **RuntimeDefault** hoặc **Localhost**, không dùng **Unconfined**.
- Giới hạn loại volume được phép, ví dụ **configMap**, **secret**, **emptyDir**, **persistentVolumeClaim**, **projected**, **downwardAPI**, **csi** và những loại chuẩn hỗ trợ.
- Những hạn chế của baseline vẫn có hiệu lực.

**Quy tắc thay đổi theo Kubernetes minor version và OS container**. Các trường Linux không áp dụng giống hệt cho Windows Pods. Cần so bảng PSS của phiên bản cluster trước khi viết policy đa nền tảng.

### 3.4. Hardening tốt không đồng nghĩa requirement bắt buộc của restricted

Những thực hành sau thường hữu ích, nhưng **không phải điều kiện bắt buộc của PSS restricted**:

- **readOnlyRootFilesystem: true**.
- **automountServiceAccountToken: false** khi workload không cần Kubernetes API.
- Image scanning/signing và registry allowlist.
- NetworkPolicy/mTLS.
- CPU/memory requests/limits, liveness/readiness probes.

Phải phân biệt các lớp kiểm soát để không báo sai nguyên nhân khi Pod bị từ chối.

## 4. Enforce, audit và warn

PSA cho phép **mỗi chế độ sử dụng một mức PSS khác nhau**.

| Chế độ | Nếu cấu hình vi phạm | Quan sát | Vai trò |
| --- | --- | --- | --- |
| **enforce** | Chặn yêu cầu tạo/cập nhật Pod thuộc phạm vi enforcement | API client hoặc controller nhận lỗi | Phòng ngừa vi phạm mới |
| **audit** | Không tự từ chối chỉ vì audit mode | Vi phạm được đánh dấu trong audit event khi logging phù hợp | Tổng hợp mức độ tuân thủ |
| **warn** | Không tự từ chối chỉ vì warn mode | Client nhận cảnh báo (nếu hiển thị Warning header) | Giúp người triển khai sửa từ sớm |

### 4.1. enforce: rào cản bắt buộc

~~~yaml
pod-security.kubernetes.io/enforce: restricted
~~~

Pod không đạt restricted có thể bị admission từ chối khi tạo hoặc thực hiện những cập nhật bị policy kiểm tra. Controller không thể sửa lỗi chỉ bằng cách chờ node mới.

**Enforce không quét và xóa mọi Pod đang chạy**. Chính sách áp dụng cho các API requests liên quan chứ không thay thế cơ chế migration/rollout workload.

### 4.2. audit: ghi nhận qua audit pipeline

~~~yaml
pod-security.kubernetes.io/audit: restricted
~~~

PSA có thể gắn annotation vi phạm trong **audit events**. Kubernetes audit logs là một hệ thống khác **Kubernetes Event objects** hiển thị qua **kubectl get events**. Việc xem audit phụ thuộc audit policy/sink và quyền của security/platform team.

Audit mode **không chặn Pod**; Pod có thể vượt enforce baseline và vẫn bị audit restricted vì chưa đạt.

### 4.3. warn: cảnh báo tại thời điểm request

~~~yaml
pod-security.kubernetes.io/warn: restricted
~~~

Client có thể hiển thị thông báo tương tự:

~~~text
Warning: would violate PodSecurity "restricted:latest":
allowPrivilegeEscalation != false, unrestricted capabilities,
runAsNonRoot != true, seccompProfile
~~~

Đây là ví dụ minh họa, không phải log thật. Nội dung khác nhau theo version và trường vi phạm. **Warning không đồng nghĩa request thất bại**; cần tách kết quả nhận warning với enforce/validation.

### 4.4. Dùng nhiều mode cùng lúc

~~~yaml
pod-security.kubernetes.io/enforce: baseline
pod-security.kubernetes.io/audit: restricted
pod-security.kubernetes.io/warn: restricted
~~~

Tác dụng:

1. Pod phải đạt **baseline** để vượt enforce.
2. Workload chưa đạt **restricted** có thể tạo warning.
3. Audit pipeline có thể ghi nhận các vi phạm restricted.
4. Platform thống kê và sửa workload trước khi nâng enforce.

**Enforce, audit, warn là hành vi; privileged, baseline, restricted là tập tiêu chí.** Đó là hai trục cấu hình khác nhau.

## 5. Sáu nhãn namespace dùng cho PSA

Namespace labels có dạng:

~~~text
pod-security.kubernetes.io/<mode>
pod-security.kubernetes.io/<mode>-version
~~~

Ví dụ:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop-staging
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: latest
~~~

| Label | Chức năng |
| --- | --- |
| **pod-security.kubernetes.io/enforce** | PSS level bắt buộc |
| **pod-security.kubernetes.io/enforce-version** | PSS version khi enforce |
| **pod-security.kubernetes.io/audit** | PSS level ghi audit |
| **pod-security.kubernetes.io/audit-version** | PSS version khi audit |
| **pod-security.kubernetes.io/warn** | PSS level tạo warning |
| **pod-security.kubernetes.io/warn-version** | PSS version khi warn |

### 5.1. latest và phiên bản được pin

- **latest** dùng bộ PSS mới nhất mà API server hiện tại hỗ trợ. Kubernetes nâng minor version có thể làm tiêu chí thay đổi.
- **v1.N** trong tài liệu tượng trưng cho minor version thực, ví dụ **v1.30**, chứ không được copy nguyên giá trị v1.N.
- Với production, nên xem xét **pin phiên bản đã kiểm thử** và chủ động nâng sau khi xác minh tính tương thích.
- Có thể dùng warn/audit version mới để chuẩn bị migration, giữ enforce ở version đang hỗ trợ nếu được platform phê duyệt.

### 5.2. Namespace labels khác Pod annotation

Một annotation giả định:

~~~yaml
metadata:
  annotations:
    example.com/psa-exception: "true"
~~~

**không tạo miễn trừ PSA**. Exemptions của PSA nằm ở cấu hình admission plugin cấp API server; không được bật bằng annotation tùy ý do Pod tự khai báo.

### 5.3. Kiểm tra trước khi thay namespace

~~~bash
kubectl get namespace shop-staging --show-labels
kubectl get namespace shop-staging -o yaml
kubectl auth can-i patch namespaces
~~~

**patch namespaces là quyền nhạy cảm** vì có thể đổi enforcement cho nhiều workloads. Nếu không được cấp, phải nhờ platform team thay đổi qua source of truth, không tự yêu cầu cluster-admin để làm bài.

### 5.4. Namespace chưa có nhãn không chứng minh PSA tắt

Khi namespace không có nhãn PSA, API server có thể dùng **defaults** do quản trị viên cấu hình. Cluster có thể có exemptions hoặc admission policies khác. Không suy **không có labels = được phép mọi Pod**. Để biết thực tế, xem platform policy hoặc kiểm tra server-side admission trong namespace lab được phép.

## 6. Những trường securityContext quan trọng của restricted

PSA không cung cấp một trường chung kiểu **securityLevel: restricted** trong Pod. Thay vào đó, PodSpec phải có các field phù hợp với **Pod Security Standards**.

### 6.1. runAsNonRoot và runAsUser

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
~~~

- **runAsNonRoot: true** yêu cầu container không chạy dưới UID 0 theo cơ chế runtime/kubelet.
- **runAsUser: 10001** chỉ định UID non-root cụ thể trên Linux.
- Restricted yêu cầu biểu đạt đúng ý định non-root và không khai báo UID 0; đặt **runAsUser: 10001** là cách làm rõ, nhưng số 10001 **không phải giá trị bắt buộc của PSS**.
- Với image không xác định UID hoặc startup script cần root, Pod có thể qua API validation nhưng container không khởi động được do runtime xác minh user hoặc quyền filesystem.

**PSA admission chỉ kiểm tra Pod spec**, không đảm bảo image thực sự chạy thành công với UID vừa đặt. Phải kiểm thử image, writable directories và UID/GID ở runtime.

### 6.2. Pod scope và container scope

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
~~~

Một số field có thể nằm tại **Pod securityContext** và được container kế thừa nếu không override. Những field khác (như **allowPrivilegeEscalation** và **capabilities**) nằm ở **container securityContext**.

Nếu Pod có nhiều containers, phải đánh giá **tất cả containers có liên quan**, bao gồm init containers và ephemeral containers theo policy/version. Một sidecar yếu có thể khiến toàn Pod bị từ chối dù container chính đã hardened.

**Không đặt allowPrivilegeEscalation vào Pod-level securityContext rồi giả định policy đã đạt**; cần đúng schema của trường.

### 6.3. allowPrivilegeEscalation: false

~~~yaml
securityContext:
  allowPrivilegeEscalation: false
~~~

Trường này hạn chế đường tăng đặc quyền khi thực thi process trên Linux, liên quan cơ chế **no_new_privs**. Đây là một phần quan trọng của restricted.

**Không đồng nghĩa** container không thể bị tấn công qua ứng dụng hay kernel; đây chỉ là một lớp phòng vệ. Trường này cũng có tương tác với privileged containers hoặc CAP_SYS_ADMIN theo runtime, nhưng restricted không cho phép dùng các cấu hình đặc quyền đó để hợp thức hóa workload.

### 6.4. Linux capabilities

Ví dụ container phù hợp:

~~~yaml
securityContext:
  capabilities:
    drop:
      - ALL
~~~

Ví dụ nguy hiểm:

~~~yaml
securityContext:
  capabilities:
    add:
      - SYS_ADMIN
~~~

Restricted yêu cầu **drop ALL** và chỉ cho phép thêm lại một tập rất nhỏ theo PSS/version (thường **NET_BIND_SERVICE**). **SYS_ADMIN** không phù hợp restricted, và thường là một capability rủi ro cao.

Một ứng dụng Java chỉ lắng nghe port **8080** thường không cần thêm Linux capabilities. Trên môi trường yêu cầu bind privileged port, ưu tiên đổi port/Service mapping hoặc dùng khả năng được PSS cho phép theo security review, không chuyển cả container sang privileged.

### 6.5. seccompProfile

~~~yaml
securityContext:
  seccompProfile:
    type: RuntimeDefault
~~~

**RuntimeDefault** yêu cầu runtime sử dụng seccomp profile mặc định. Một cấu hình **Localhost** có thể được phép khi profile đã được platform cung cấp, nhưng đòi quản lý node-specific và kiểm thử.

~~~yaml
securityContext:
  seccompProfile:
    type: Unconfined
~~~

thường không phù hợp restricted. Một Pod không khai báo seccomp cũng có thể bị restricted từ chối theo phiên bản PSS áp dụng, ngay cả nếu kubelet có default seccomp riêng. **PSA không tự thêm seccompProfile vào PodSpec**.

### 6.6. Host namespaces

Những trường này tạo quyền truy cập rộng tới namespaces của node:

~~~yaml
spec:
  hostNetwork: true
  hostPID: true
  hostIPC: true
~~~

Baseline/restricted không cho phép bật các trường như trên theo các quy tắc hiện hành. Với ứng dụng HTTP Java bình thường, dùng **Service** và CNI networking; không cần hostNetwork hoặc hostPID.

**DaemonSet không mặc định phải dùng hostNetwork**. Nhưng một số DaemonSets cấp hệ thống, ví dụ network/plugin/security agents, có thể thực sự cần quyền nhạy cảm và phải do platform quản lý với exemption/namespace chính sách riêng.

### 6.7. hostPath và volume types

Một volume hostPath:

~~~yaml
volumes:
  - name: host-root
    hostPath:
      path: /
~~~

là ví dụ rủi ro cao: nó có thể expose filesystem của node vào container. **Không thực thi** mẫu này trong lab. Baseline và restricted hạn chế hostPath theo chuẩn.

Các loại volume dùng phổ biến và được restricted cho phép ở phiên bản phù hợp gồm **configMap, secret, emptyDir, persistentVolumeClaim, projected, downwardAPI, csi** và những nguồn được chính sách liệt kê. Cho phép **PVC** không đồng nghĩa Pod tự có quyền mount mọi PV, hay dữ liệu Secret an toàn khi người có quyền exec vào container.

### 6.8. readOnlyRootFilesystem và fsGroup

~~~yaml
spec:
  securityContext:
    fsGroup: 20001
  containers:
    - name: app
      securityContext:
        readOnlyRootFilesystem: true
~~~

Đây là **hardening/permission settings hữu ích**, nhưng **readOnlyRootFilesystem** và một giá trị **fsGroup** cụ thể không phải điều kiện bắt buộc của restricted.

Với image Java, read-only root filesystem có thể yêu cầu tạo **emptyDir** cho thư mục temp cần ghi; đồng thời phải cấu hình memory/disk usage của temp phù hợp. Không sửa bằng cách mount **hostPath** vào một namespace restricted.

## 7. Manifest Pod đạt restricted cho Linux

Ví dụ Pod thử nghiệm dùng BusyBox không cần Kubernetes API, không tạo Service/LoadBalancer, không có storage bền vững:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: psa-safe
  namespace: psa-lab
  labels:
    app.kubernetes.io/name: psa-safe
spec:
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: sleeper
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Restricted-compatible lab Pod started"
          while true; do sleep 30; done
      resources:
        requests:
          cpu: 20m
          memory: 24Mi
        limits:
          cpu: 100m
          memory: 96Mi
      securityContext:
        allowPrivilegeEscalation: false
        privileged: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
~~~

### 7.1. Những trường đáp ứng restricted

| Trường | Giá trị | Ý nghĩa |
| --- | --- | --- |
| **runAsNonRoot** | true | Ngăn UID root theo Pod security policy |
| **runAsUser** | 10001 | Chỉ rõ Linux UID không phải 0 |
| **seccompProfile.type** | RuntimeDefault | Dùng seccomp profile runtime |
| **allowPrivilegeEscalation** | false | Không cho process nâng đặc quyền theo cơ chế runtime |
| **capabilities.drop** | ALL | Bỏ Linux capabilities mặc định |
| **privileged** | false | Container không được yêu cầu privileged |
| **hostNetwork/hostPID/hostIPC** | Omitted/false | Không dùng host namespaces |
| **hostPath** | Không có | Không expose host filesystem |

### 7.2. Những trường hardening bổ sung, không phải yêu cầu PSS

- **automountServiceAccountToken: false** hạn chế token tự động vì Pod không cần gọi API.
- **readOnlyRootFilesystem: true** hạn chế việc ghi image filesystem.
- **requests/limits** giúp scheduler và runtime, không phải điều kiện PSA restricted.
- **kubernetes.io/os: linux** giữ ví dụ đúng nền tảng đã kiểm thử, tránh suy áp dụng tự động cho Windows.

**Mẫu này không chứng minh image đã được scan, tag cố định an toàn hoặc đáp ứng mọi admission policy của tổ chức.** Production nên pin image digest, có nguồn image được phê duyệt, probes và resource/security review riêng.

### 7.3. Mẫu Pod có nhiều containers

Nếu thêm init container hoặc sidecar:

~~~yaml
initContainers:
  - name: init
    image: busybox:1.36
    command: ["sh", "-c", "echo init"]
    securityContext:
      allowPrivilegeEscalation: false
      capabilities:
        drop: ["ALL"]
containers:
  - name: app
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    securityContext:
      allowPrivilegeEscalation: false
      capabilities:
        drop: ["ALL"]
~~~

Cả hai có thể kế thừa runAsNonRoot/seccomp từ Pod scope, nhưng mỗi container vẫn cần những trường riêng ở container scope. Nếu initContainer thiếu **allowPrivilegeEscalation: false** hoặc **drop ALL**, restricted có thể báo vi phạm cho **toàn Pod**.

Đoạn YAML chỉ minh họa trường **Pod.spec**; không phải Pod hoàn chỉnh để apply. Khi dùng ephemeral debug containers, phải xem policy và API path riêng, không mặc định có thể tạo container đặc quyền trong namespace restricted.

## 8. Deployment, Job và controller: enforce tác động khi nào?

Đây là một nguồn nhầm lẫn lớn: **enforce** chủ yếu áp trên **Pods** thực sự được tạo/cập nhật, không có nghĩa mọi resource **Deployment/Job** với template sai đều bị API server từ chối ngay lúc tạo.

~~~mermaid
sequenceDiagram
    participant U as CI/CD hoặc kubectl
    participant API as API Server
    participant CTRL as Deployment controller
    participant PSA as Pod Security Admission
    participant K as Kubelet
    U->>API: Create Deployment có Pod template sai
    API-->>U: Có thể nhận Deployment (warn/audit template)
    CTRL->>API: Create ReplicaSet và Pod
    API->>PSA: Đánh giá Pod theo enforce
    PSA-->>CTRL: Reject Pod nếu không đạt
    Note over CTRL,K: Deployment tồn tại nhưng không có Pod Ready
    CTRL->>API: Retry/reconcile cho đến khi spec/policy được sửa
~~~

### 8.1. Vì sao Deployment có thể tồn tại nhưng Pods không tạo được?

Giả sử namespace enforce=restricted, Deployment Pod template thiếu seccomp và allowPrivilegeEscalation. **Deployment object có thể được chấp nhận**, nhưng ReplicaSet controller khi tạo Pod nhận thông báo **violates PodSecurity**. Hậu quả:

- Deployment desired replicas không đạt.
- ReplicaSet có Events **FailedCreate** hoặc thông báo admission rejection.
- Không có Pod mới để scheduler đặt.
- HPA có thể tiếp tục tăng desired replicas nhưng vẫn không giải quyết được thiếu quyền Pod spec.
- Service/EndpointSlice không có backend Ready mới.

**Không tăng node autoscaler hoặc requests** để sửa lỗi thuộc admission.

### 8.2. warn/audit cũng hữu ích trên workload templates

PSA có thể kiểm tra những **workload objects chứa Pod template** để cung cấp **warn/audit**, giúp CI/CD phát hiện spec sai trước khi controller tạo Pods thật. Enforce không được hiểu là tương đương từ chối mọi Deployment object.

Chi tiết hỗ trợ các loại workload template, API versions và cách hiển thị Warning có thể phụ thuộc implementation. Cần kiểm tra **Pod admission kết quả cuối**, nhất là với custom controllers/CRDs có template riêng mà PSA không nhận diện được theo cách giống built-in workloads.

### 8.3. Job/CronJob và DaemonSet

- **Job:** controller tạo Pod; nếu Pod bị enforce từ chối, Job không đạt completions dù Job object đã có thể tạo.
- **CronJob:** tạo Job theo lịch, sau đó Job tạo Pod; mỗi lần mới vẫn chịu policy tại thời điểm tương ứng.
- **DaemonSet:** controller tạo Pod trên những node phù hợp, nhưng Pod có thể bị PSA chặn nếu dùng hostNetwork/hostPath hoặc privilege không được phép.
- **StatefulSet:** tạo Pod có identity ổn định; restricted rejection có thể làm rollout/scale bị kẹt và ảnh hưởng service stateful.
- **Deployment:** rollout strategy, maxSurge/maxUnavailable và readiness chịu ảnh hưởng khi Pods mới bị từ chối.

**Đừng để một policy migration làm toàn bộ rollout kẹt** rồi xử lý bằng force delete Pods cũ. Hãy sửa Pod templates theo desired state hoặc rollback namespace policy qua quy trình có phê duyệt.

## 9. Pod đã tồn tại và việc đổi labels namespace

PSA không phải một controller liên tục quét rồi evict Pods vi phạm. Nếu Pod đang chạy trước khi enforce bị nâng:

~~~text
T0: namespace enforce=baseline
T1: Pod-legacy được tạo, phù hợp baseline nhưng chưa đạt restricted
T2: namespace enforce đổi thành restricted
T3: Pod-legacy có thể tiếp tục chạy
T4: ReplicaSet tạo Pod-legacy-thay-thế
T5: Pod thay thế bị từ chối nếu spec chưa đạt restricted
~~~

### 9.1. Không thấy Pod bị xóa không có nghĩa policy vô hiệu

Một Pod hiện hữu tiếp tục Running sau khi gắn enforce=restricted có thể là hành vi kỳ vọng. Enforcement ảnh hưởng **Pod mới và những cập nhật thuộc phạm vi kiểm tra**, không tự xóa hoặc sửa tất cả Pods cũ.

Đổi nhãn enforce namespace có thể phát sinh warnings khi cluster kiểm tra Pods đang tồn tại, nhưng nó **không tự chứng minh sẽ xóa/evict** chúng.

### 9.2. Pod update semantics có ngoại lệ

Không nên khẳng định **mọi** update Pod sai restricted đều bị chặn như tạo Pod mới. Kubernetes PSA có những quy tắc xử lý cập nhật, bao gồm **một số metadata-only updates** nhằm không làm Pod đang chạy bị kẹt vô ích. Những trường security-sensitive khi thay đổi được kiểm tra theo policy/version.

Nếu ứng dụng cần sửa Pod template, cách đúng là **sửa controller template** rồi rollout Pod mới. Đừng dựa vào việc edit một trường trên Pod cũ để né enforce.

### 9.3. Cập nhật labels namespace là thay đổi ảnh hưởng nhiều workloads

Một thao tác:

~~~bash
kubectl label namespace production \
  pod-security.kubernetes.io/enforce=restricted --overwrite
~~~

là ví dụ **thay đổi rất nhạy cảm**, không phải lệnh dành cho lab. Chỉ chạy qua quy trình review/approval/rollout trong production. Một Namespace dùng bởi nhiều teams có thể chứa workloads không đồng nhất; nâng enforce đột ngột có thể làm **system components hoặc controllers** không tạo lại Pods được.

### 9.4. Chiến lược chuyển từng namespace

Thay vì cập nhật tất cả namespaces cùng lúc, có thể:

1. Kiểm kê workload và danh sách owners.
2. Gắn **warn/audit restricted**, giữ enforce hiện tại.
3. Sửa manifests và thử dry-run ở staging.
4. Chọn một namespace canary ít ảnh hưởng.
5. Theo dõi Warning/audit và ReplicaSet FailedCreate.
6. Nâng enforce restricted ở namespace đã đạt.
7. Tiếp tục theo nhóm namespaces sau khi có số liệu và rollback.
8. Pin version theo chính sách đã kiểm thử để tránh bất ngờ khi Kubernetes upgrade.

**Đơn vị rollout chủ yếu là namespace**, không phải một Pod annotation cá nhân.

## 10. Quan sát warn và audit đúng cách

Một chiến dịch nâng cấp chính sách sẽ thất bại nếu team chỉ gắn **audit=restricted** rồi không thu thập hoặc phân loại những vi phạm được ghi nhận.

### 10.1. Warning trả về cho client

Ví dụ một client gửi Pod spec không đủ restricted vào namespace có **warn=restricted** nhưng **enforce=baseline**. Client có thể hiển thị:

~~~text
Warning: would violate PodSecurity "restricted:latest":
allowPrivilegeEscalation != false,
unrestricted capabilities,
runAsNonRoot != true,
seccompProfile
pod/legacy-demo created
~~~

Hai dòng kết quả không mâu thuẫn:

- **Warning** báo Pod không đạt mục tiêu restricted.
- **Created** cho biết request vượt enforce hiện tại và các validation/admission khác.
- Điều kiện **chạy thành công** sau create vẫn phụ thuộc scheduler, image, storage và runtime.

Một hệ thống GitOps có thể ghi warnings trong controller logs hoặc API responses thay vì hiển thị trực tiếp trên terminal. Cần xác minh logging của controller đang chạy.

### 10.2. Audit annotation và audit events

PSA ở chế độ audit có thể bổ sung metadata kiểu **pod-security.kubernetes.io/audit-violations** trong sự kiện audit tương ứng, theo phiên bản và admission behavior. Không suy rằng annotation xuất hiện trên **Pod.metadata.annotations** của object đang chạy.

Audit pipeline gồm:

~~~mermaid
flowchart LR
    API["API Server Admission"] --> PSA["PSA audit restricted"]
    PSA --> EVT["API audit event + annotations"]
    EVT --> SINK["Audit log backend / collector"]
    SINK --> DASH["Security dashboard"]
    DASH --> TEAM["Owner remediation + reporting"]
~~~

Muốn báo cáo vi phạm có giá trị, cần biết:

- Audit policy của API server có ghi các request/metadata liên quan không?
- Audit sink đang hoạt động và giữ logs đủ lâu không?
- Có quyền truy cập audit backend theo chính sách dữ liệu không?
- Có lọc theo **namespace**, **workload owner**, **kind**, **security violation** và **version** không?
- Có tính trùng lặp khi controller retry tạo Pod hay không?
- Có loại trừ những namespaces/system identities được **exempt** không?

**kubectl get events** không phải giao diện tra cứu đầy đủ API audit log. Pod/ReplicaSet Events hữu ích khi enforce chặn, còn audit mode cần hệ thống audit của platform.

### 10.3. Chỉ số nên theo dõi

| Chỉ số | Ý nghĩa | Dấu hiệu cần chú ý |
| --- | --- | --- |
| Số workload templates bị warn restricted | Mức độ chưa tương thích trước enforcement | Có xu hướng giảm dần theo từng release không? |
| Audit violations theo namespace | Phân bố nợ bảo mật | Namespace nào còn nhiều violations? |
| Pod create bị PSA deny | Tác động enforcement thật | Có tăng đột biến sau khi đổi label không? |
| ReplicaSet FailedCreate | Deployment template bị chặn | AvailableReplicas có giảm không? |
| Thời gian phục hồi sau policy rollout | Khả năng xử lý sự cố | Có vượt SLO ứng dụng không? |
| Tỷ lệ Pod templates có securityContext phù hợp | Độ trưởng thành manifests | Init/sidecars có bị bỏ quên không? |
| Số exemptions | Bề mặt bỏ qua kiểm soát | Có quá nhiều ngoại lệ kéo dài không? |

Không chỉ đếm **vi phạm theo số Pod**: một Deployment có 50 replicas cùng lỗi tạo 50 occurrences, trong khi nguyên nhân cần sửa là **một Pod template**. Nên tổng hợp theo owner và template version.

### 10.4. Cảnh báo không phản ánh toàn bộ rủi ro runtime

Một Pod không có warning restricted **không chứng minh ứng dụng không chứa CVEs, image được ký, network cô lập hoặc token an toàn**. Điều này chỉ nói về tập fields được PSS kiểm tra ở API admission và version tương ứng.

Đừng dùng PSA compliance làm chỉ số duy nhất để kết luận hệ thống đã đạt security baseline toàn diện.

## 11. Exemptions: ai được bỏ qua PSA và tại sao nguy hiểm?

PSA hỗ trợ các **exemptions ở cấp API server admission configuration**; không phải người sở hữu Pod tự thêm một annotation để bỏ qua kiểm tra.

Các loại exemptions chủ yếu:

- **Namespace exemption**: mọi requests thuộc namespace được miễn có thể bỏ qua enforcement/audit/warn tương ứng.
- **Username exemption**: requests từ danh tính được liệt kê được miễn theo cấu hình; rất nhạy cảm nếu định danh đó có quyền tạo Pods ở nhiều nơi.
- **RuntimeClass exemption**: Pods sử dụng RuntimeClass name được miễn theo cấu hình.

**Exemptions thường bỏ qua toàn bộ các hành vi PSA tương ứng**, không phải “chỉ bỏ qua một điều kiện allowPrivilegeEscalation” của restricted. Vì vậy ngoại lệ quá rộng có thể tạo khoảng trống đáng kể.

### 11.1. Cấu hình admission do platform quản lý

Ví dụ **minh họa cấu trúc**, tuyệt đối không coi là cấu hình production khuyến nghị:

~~~yaml
apiVersion: pod-security.admission.config.k8s.io/v1
kind: PodSecurityConfiguration
defaults:
  enforce: "baseline"
  enforce-version: "latest"
  audit: "restricted"
  audit-version: "latest"
  warn: "restricted"
  warn-version: "latest"
exemptions:
  usernames: []
  runtimeClasses: []
  namespaces: []
~~~

Đây **không phải ConfigMap để namespace owner apply**. Cấu hình PodSecurityConfiguration được sử dụng bởi API server/plugin theo cơ chế triển khai cluster. Quyền thay plugin/flags/admission config thuộc **cluster/platform administrators**.

Trong managed Kubernetes, người dùng ứng dụng có thể không truy cập hoặc thay trực tiếp cấu hình plugin. Cần xác minh từ platform policy.

### 11.2. Namespace hệ thống và DaemonSet hạ tầng

Một số pods hệ thống thực sự cần quyền không phù hợp restricted (ví dụ CNI agent có host networking, CSI node plugin cần host mounts hoặc security agent cần quan sát host). Có thể cần platform-specific exceptions và namespace separation.

Nhưng:

- **Không mặc định miễn toàn bộ kube-system** nếu chưa có security review.
- Không chuyển workload ứng dụng sang namespace “được miễn” để né chính sách.
- Không gắn privileged namespace cho đa số team chỉ vì một daemon có hostPath.
- Nếu một workload đặc biệt cần quyền nhạy cảm, cân nhắc **namespace chuyên dụng**, giới hạn ai được create Pods trong namespace đó và các lớp bù trừ (RBAC, NetworkPolicy, node isolation, audit).

### 11.3. RuntimeClass không phải quyền mặc định của ứng dụng

RuntimeClass có thể được dùng để chọn một runtime sandbox khác, và PSA exemption theo RuntimeClass là một tính năng cấp plugin. Nhưng:

- Không phải mọi cluster có RuntimeClass exemption.
- Không tự đặt **runtimeClassName** vào Pod để bypass enforcement.
- Người có quyền create Pods cùng khả năng chọn RuntimeClass được miễn có thể tăng rủi ro nếu không có admission/authorization bổ sung.
- Cần quản lý allowlist RuntimeClass và node/runtime security thật sự.

### 11.4. Đánh giá ngoại lệ trước khi chấp nhận

Với mỗi ngoại lệ, cần ghi rõ:

1. Workload/owner nào cần?
2. Vi phạm PSS cụ thể là gì?
3. Có cách sửa image/securityContext để đạt restricted không?
4. Nếu cần hostPath/hostNetwork, phạm vi tối thiểu là gì?
5. Tại sao baseline hoặc namespace riêng phù hợp hơn một exemption rộng?
6. Tài khoản nào được create/patch Pod trong namespace ngoại lệ?
7. Có node isolation, policy, audit và giới hạn egress không?
8. Ngoại lệ có ngày hết hiệu lực và lịch review không?
9. Nếu một credential bị lộ, mức độ tác động tới node/cluster là bao nhiêu?

**Exemption là quyết định quản trị bảo mật**, không phải giải pháp tạm thời không cần ghi nhận.

## 12. PSA so với PodSecurityPolicy và các admission policies khác

### 12.1. PodSecurityPolicy cũ đã bị loại bỏ

**PodSecurityPolicy (PSP)** là cơ chế cũ, được loại bỏ khỏi Kubernetes từ phiên bản **v1.25**. **PSA/PSS** cung cấp một hướng thay thế tiêu chuẩn để áp mức Pod security theo namespace nhưng **không phải bản chuyển đổi một-một** cho mọi PSP tùy biến.

Những môi trường từng dùng PSP có thể cần:

- Map các mục tiêu PSP sang **baseline/restricted**.
- Thêm **ValidatingAdmissionPolicy**, Kyverno, Gatekeeper hoặc một admission framework được platform chấp nhận cho các yêu cầu tùy biến.
- Kiểm tra mutate/defaults mà PSP hoặc webhook cũ từng bổ sung.
- Đánh giá workload nào thực sự cần ngoại lệ.
- Kiểm thử upgrades trước khi loại bỏ controller/policy cũ.

**Không copy một PSP manifest cũ sang PSA và kỳ vọng có đầy đủ defaults, custom hostPath allowlist hoặc serviceAccount-specific rules giống trước.**

### 12.2. PSA không mutate Pod

Nếu restricted yêu cầu một trường như:

~~~yaml
securityContext:
  allowPrivilegeEscalation: false
~~~

PSA **không tự thêm trường còn thiếu** vào Pod. Nó đánh giá spec hiện tại sau các bước mutation/validation trong admission chain theo cấu hình và từ chối nếu không đáp ứng.

Muốn mặc định hóa securityContext, cần sửa Pod template/source manifest hoặc dùng **mutating admission policy** được platform phê duyệt. Nhưng dùng mutation không thay trách nhiệm người phát triển hiểu Pod đang chạy dưới quyền nào.

### 12.3. PSA khác RBAC

RBAC kiểm tra **identity có quyền tạo Pod không**. PSA kiểm tra **Pod spec có đạt PSS không**. Cả hai cần đạt:

~~~text
User có create pods = yes
Pod không đạt enforce restricted = admission deny

User có create pods = no
Pod đạt restricted = authorization deny
~~~

Không cấp **cluster-admin** để sửa Pod không đạt restricted. Cluster-admin có thể được phép thao tác nhiều API resources, nhưng request không được miễn PSA chỉ vì account cao quyền nếu không có exemption tương ứng.

### 12.4. PSA khác ResourceQuota/LimitRange

**ResourceQuota** kiểm soát quotas cho Pods/requests/storage và các objects; **LimitRange** áp default/min/max cho tài nguyên trong namespace. Chúng có thể làm Pod bị từ chối hoặc thay resource fields qua admission nhưng không thay thế các kiểm tra privilege của PSA.

Pod chạy non-root mà vượt ResourceQuota vẫn có thể bị từ chối. Pod đủ CPU quota mà bật hostNetwork vẫn có thể bị baseline/restricted từ chối.

### 12.5. PSA khác NetworkPolicy, image security và runtime sandbox

| Kiểm soát | Trách nhiệm chính |
| --- | --- |
| **PSA/PSS** | Kiểm tra PodSpec theo levels chuẩn |
| **RBAC** | Ai được gọi API resource/verb nào |
| **NetworkPolicy** | Kiểm soát traffic theo CNI implementation và policy |
| **Image signing/scanning** | Nguồn gốc image, lỗ hổng và supply chain |
| **Admission policy tùy biến** | Kiểm tra image registry, labels, volumes, custom constraints... |
| **Seccomp/AppArmor/SELinux** | Cơ chế cô lập và giảm quyền ở node runtime |
| **RuntimeClass/sandbox** | Chọn runtime và ranh giới thực thi theo nền tảng |
| **Secret encryption/RBAC** | Bảo vệ credential tại API layer và lifecycle |
| **ServiceAccount controls** | Danh tính Pod khi gọi Kubernetes API |
| **Audit/monitoring** | Theo dõi hành động và phục vụ điều tra |

PSA là **một lớp** trong defense in depth, không phải điều kiện duy nhất bảo đảm workload an toàn.

## 13. Lập kế hoạch migration trước khi bật enforce restricted

### 13.1. Kiểm kê toàn bộ workload tạo Pods

Cần xem:

- Deployment, StatefulSet, DaemonSet Pod templates.
- Job và CronJob templates.
- Standalone Pods và debug Pods.
- Helm charts/Kustomize overlays có ảnh hưởng securityContext.
- Operator/controller tự tạo Pods, including CRDs liên quan.
- Init containers, sidecars, ephemeral debugging flows.
- Những system workloads cần host mounts, host namespace hoặc capabilities.
- Các workload Java cũ cần root để cài package hoặc ghi vào thư mục image.

Cần có owner và version cho từng Pod template; không chỉ xem một Pod hiện tại.

### 13.2. Bắt đầu với warn/audit

Một phương án:

~~~yaml
pod-security.kubernetes.io/enforce: baseline
pod-security.kubernetes.io/audit: restricted
pod-security.kubernetes.io/warn: restricted
~~~

Giữ mức chặn đủ để loại các rủi ro baseline, đồng thời phát hiện vi phạm restricted trước. Đo violations theo namespace, loại template và owner.

Nếu cluster đang thực sự enforce=privileged hoặc chưa bật mức nào, **việc đổi thẳng sang baseline** cũng có thể chặn Pods đang tạo; cần kiểm tra trước ngay cả khi baseline nhẹ hơn restricted.

### 13.3. Sửa Pod templates ở nguồn

Khi warning báo thiếu **runAsNonRoot**, **allowPrivilegeEscalation**, **drop ALL**, **seccomp**, nên sửa:

- Helm **values.yaml** hoặc chart template.
- Kustomize patches/base.
- Deployment/DaemonSet/Job manifests.
- Operator/custom resource Pod template fields, nếu operator cho phép.
- Dockerfile/image USER và paths mà process ghi.
- Container startup scripts và file ownership.

Không patch trực tiếp một Pod do ReplicaSet tạo rồi hy vọng controller giữ thay đổi. **Pod template và image** là nguồn desired state.

### 13.4. Kiểm thử runtime sau khi sửa securityContext

Một Pod có thể vượt restricted nhưng Java app vẫn thất bại:

- **Permission denied** khi ghi /tmp, /var/cache hoặc log files.
- Image entrypoint cần root để chown thư mục.
- Bind cổng thấp hoặc sử dụng capability không được phép.
- Seccomp RuntimeDefault chặn syscall đặc biệt.
- PersistentVolume ownership/fsGroup khác kỳ vọng.
- Một initContainer cũ vẫn chạy root hoặc cần hostPath.
- Debug/ephemeral container không được tạo sau khi policy thay.

Cần kiểm tra **application logs, readiness, storage permissions, volume mounts, network và probes**. Không kết luận policy an toàn cho production chỉ vì API server cho tạo Pod.

### 13.5. Nâng enforce qua canary namespace

Một checklist chuyển đổi:

~~~text
Audit/Warn restricted có dữ liệu
  -> owner sửa tất cả Pod templates
  -> server-side dry-run ở staging
  -> chạy thử workload thực, kiểm tra readiness và securityContext
  -> chọn namespace canary
  -> enforce restricted trên namespace canary
  -> theo dõi FailedCreate/Pod readiness/SLO
  -> mở rộng sang namespaces khác
  -> pin version, giám sát upgrade compatibility
~~~

Phải có rollback plan cho namespace labels và manifests, đồng thời **không lạm dụng rollback xuống privileged**. Nếu việc nâng policy làm app không phục vụ, ưu tiên sửa đúng template hoặc rollback release, cân nhắc hạ enforcement trong thời gian ngắn chỉ khi được security/platform owner phê duyệt.

### 13.6. Kết hợp nâng Kubernetes version

Khi Kubernetes cluster nâng minor version, **latest** có thể đánh giá PSS mới. Với namespace production:

- Kiểm kê version labels.
- Chạy warn/audit theo version sắp dùng trong staging khi cluster hỗ trợ.
- Xác minh rules theo OS, đặc biệt Windows vs Linux.
- Thử tất cả container types và rollout scenarios.
- Pin version có chủ đích, ghi lịch nâng policy.
- Sau upgrade, chạy regression tests cho Pods được phép và Pods phải bị chặn.

**Version pin không phải giấy phép bỏ qua lỗi bảo mật dài hạn**. Nó giúp làm thay đổi có kiểm soát, còn roadmap phải cập nhật theo tiêu chuẩn tổ chức.

## 14. Lab an toàn: minh họa enforce, audit, warn

Lab sử dụng **một namespace riêng tên psa-lab** và ba Pod manifests để so sánh:

1. **psa-baseline-only.yaml**: không khai báo những trường restricted yêu cầu, nhưng không dùng privileged, hostPath hoặc host namespaces. Chỉ thử **server-side dry-run**, không chạy Pod.
2. **psa-privileged-denied.yaml**: có một container yêu cầu **privileged: true**, bị baseline hoặc restricted chặn. Chỉ thử **server-side dry-run**, tuyệt đối **không apply thật**.
3. **psa-safe.yaml**: Pod Linux có securityContext phù hợp restricted. Có thể **apply thật trong namespace lab** nếu được phép, rồi kiểm tra trạng thái và dọn sạch.

Mục tiêu:

~~~mermaid
flowchart TD
    LAB["Namespace psa-lab"] --> BASE["enforce baseline"]
    BASE --> WARN["warn restricted"]
    BASE --> AUD["audit restricted"]
    WARN --> DRY1["Dry-run Pod baseline-only: có thể warning"]
    BASE --> DRY2["Dry-run privileged: phải bị từ chối"]
    BASE --> HARD["Pod restricted-compatible: được xét bình thường"]
    HARD --> UPG["Nâng enforce restricted trong lab"]
    UPG --> DRY3["Dry-run baseline-only: bị từ chối"]
    UPG --> APP["Apply Pod an toàn và quan sát"]
    APP --> CLEAN["Cleanup lab"]
~~~

**Không tạo Pod privileged thật, không chỉnh namespace production, không tắt admission plugin và không cần cloud infrastructure privileges.**

### 14.1. Điều kiện thực hành

- Cluster **lab/staging** được cấp phép và context đã xác minh.
- Có quyền tạo namespace riêng hoặc namespace thử nghiệm thực sự thuộc quyền của bạn.
- Có quyền **patch namespace labels** được platform cho phép; đây là cluster-scoped permission, không mặc định ai cũng có.
- Cluster đã bật PSA theo nền tảng hỗ trợ, và không có **exemption** khiến namespace lab bỏ qua kiểm tra.
- Có một Linux node đủ capacity để chạy BusyBox image cho Pod an toàn (nếu chọn phần tạo Pod).
- Các lệnh **server dry-run** được API server/admission hỗ trợ; output có thể bị ảnh hưởng bởi webhooks khác.
- Không dùng credentials thật, host mounts, external Services, LoadBalancer hoặc PVC.

**Giới hạn:** nếu không có quyền quản lý namespaces hoặc PSA không bật, **dừng ở việc phân tích manifest**, không tự cài admission controller hoặc cấp cluster-admin.

### 14.2. Bước 1 — Kiểm tra context và quyền

~~~bash
kubectl config current-context

kubectl auth can-i create namespaces
kubectl auth can-i patch namespaces
kubectl auth can-i create pods -n default
kubectl get nodes -l kubernetes.io/os=linux -o wide
~~~

Kết quả **can-i create pods -n default** chỉ là phép thử sơ bộ quyền user; nó **không** chứng minh bạn có quyền tạo Pods trong namespace lab sắp tạo. Sau khi tạo namespace cần hỏi lại đúng namespace.

Nếu không có quyền tạo/patch namespace, nhờ platform cấp một namespace lab đã được gắn policy theo đúng kế hoạch. **Không đổi nhãn namespace đang chứa workloads thật để thử PSA.**

### 14.3. Bước 2 — Lưu psa-namespace.yaml

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: psa-lab
  labels:
    app.kubernetes.io/part-of: psa-training
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: latest
~~~

Đây là **namespace chỉ dành cho bài học**, không phải manifest production. Nếu psa-lab đã tồn tại và không thuộc quyền bạn, không dùng **kubectl apply** ghi đè nhãn sẵn có; chọn namespace được cấp khác và sửa đồng bộ namespace trong ba Pod manifests.

Chạy nếu đã có phê duyệt:

~~~bash
kubectl apply --dry-run=server -f psa-namespace.yaml
kubectl apply -f psa-namespace.yaml

kubectl get namespace psa-lab --show-labels
kubectl auth can-i create pods -n psa-lab
kubectl auth can-i get pods -n psa-lab
~~~

Tại thời điểm này, namespace:

~~~text
enforce=baseline
audit=restricted
warn=restricted
~~~

Vì vậy **Pod đạt baseline nhưng chưa đạt restricted** có thể được admission cho qua nhưng phát cảnh báo; Pod bật privileged sẽ bị baseline chặn.

### 14.4. Bước 3 — Lưu psa-baseline-only.yaml

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: psa-baseline-only
  namespace: psa-lab
spec:
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  containers:
    - name: sleeper
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 20m
          memory: 24Mi
        limits:
          cpu: 100m
          memory: 96Mi
~~~

**Pod này chỉ dành cho dry-run.** Nó không bật hostNetwork/hostPath/privileged, nhưng thiếu các cấu hình restricted quan trọng:

- **runAsNonRoot: true**.
- **seccompProfile.type: RuntimeDefault** hoặc lựa chọn hợp lệ.
- **allowPrivilegeEscalation: false**.
- **capabilities.drop: ["ALL"]**.

Vì enforce=baseline, policy có thể chấp nhận spec này ở mức baseline, nhưng **warn=restricted** có thể báo thiếu trường. Các admission policies khác có thể từ chối thêm; không suy kết quả giống nhau trên mọi cluster.

Chạy **chỉ server dry-run**:

~~~bash
kubectl apply --dry-run=server -f psa-baseline-only.yaml
~~~

Không chạy **kubectl apply -f psa-baseline-only.yaml** trong lab này. Việc chạy Pod không tuân thủ không cần thiết để quan sát PSA warn.

### 14.5. Bước 4 — Lưu psa-privileged-denied.yaml

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: psa-privileged-denied
  namespace: psa-lab
spec:
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  containers:
    - name: sleeper
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
      resources:
        requests:
          cpu: 20m
          memory: 24Mi
        limits:
          cpu: 100m
          memory: 96Mi
~~~

**Tuyệt đối không triển khai Pod này thật.** Mục tiêu là kiểm chứng API server từ chối ngay trên **dry-run**, nên container privileged **không được tạo và không chạy trên node**.

~~~bash
# Chỉ chạy server dry-run, KHÔNG chạy apply thật:
kubectl apply --dry-run=server -f psa-privileged-denied.yaml
~~~

Kỳ vọng khi PSA hoạt động và không có exemption:

~~~text
Error from server (Forbidden):
pods "psa-privileged-denied" is forbidden:
violates PodSecurity "baseline:latest": privileged ...
~~~

Câu chữ là ví dụ. Đây là **kết quả thất bại có chủ đích** của dry-run. Nếu request được chấp nhận bất ngờ, **không apply thật**; kiểm tra namespace labels, PSA defaults/exemptions, cluster/admission version và thông tin do platform cung cấp.

### 14.6. Bước 5 — Lưu psa-safe.yaml

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: psa-safe
  namespace: psa-lab
  labels:
    app.kubernetes.io/name: psa-safe
spec:
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: sleeper
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "PSA lab: restricted-compliant container"
          while true; do sleep 30; done
      resources:
        requests:
          cpu: 20m
          memory: 24Mi
        limits:
          cpu: 100m
          memory: 96Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
~~~

Manifest **chạy non-root**, không mount token, không thêm capabilities, seccomp RuntimeDefault. Pod chỉ in một dòng logs không nhạy cảm.

Lưu ý **readOnlyRootFilesystem: true** và **automountServiceAccountToken: false** là hardening bổ sung, không phải điều kiện PSS restricted. Cấu hình này không cần Service, network ingress, hostPath hay cluster-admin.

### 14.7. Bước 6 — Dry-run Pod đạt restricted

~~~bash
kubectl apply --dry-run=server -f psa-safe.yaml
~~~

Nếu dry-run thành công mà không có warning restricted, có nghĩa **PodSpec thỏa những kiểm tra được thực thi đối với request này**. Nó **không chứng minh app/runtime sẽ chạy**, image đủ an toàn hoặc namespace không có policies khác.

Nếu dry-run bị từ chối, đọc **violation names cụ thể**. Không bỏ hết securityContext để đạt thành công; sửa đúng trường hoặc kiểm tra liệu một webhook/platform policy đang áp tiêu chí bổ sung.

### 14.8. Bước 7 — Nâng enforce trong namespace lab

Sau các dry-runs, **chỉ trong namespace lab thuộc quyền sở hữu**:

~~~bash
kubectl label namespace psa-lab \
  pod-security.kubernetes.io/enforce=restricted --overwrite

kubectl get namespace psa-lab --show-labels
~~~

Kỳ vọng:

~~~text
enforce=restricted
audit=restricted
warn=restricted
~~~

Không đổi các version labels trong lúc so kết quả để tránh xuất hiện thêm biến số.

Thử lại Pod baseline-only:

~~~bash
kubectl apply --dry-run=server -f psa-baseline-only.yaml
~~~

Lúc này, nếu cluster thực thi đúng và không có exemptions, Pod thiếu non-root/seccomp/capability restrictions sẽ bị **enforce=restricted từ chối**. Điều đó minh họa sự khác biệt giữa **warn** và **enforce**: cùng manifest nhưng chính sách chặn đã tăng.

### 14.9. Bước 8 — Chỉ tạo Pod an toàn

Nếu có quyền, namespace riêng và image được phép:

~~~bash
kubectl apply -f psa-safe.yaml

kubectl -n psa-lab wait --for=condition=Ready \
  pod/psa-safe --timeout=180s

kubectl -n psa-lab get pod psa-safe -o wide
kubectl -n psa-lab describe pod psa-safe
kubectl -n psa-lab logs pod/psa-safe --tail=20
~~~

Kết quả mong đợi:

~~~text
PSA lab: restricted-compliant container
~~~

Nếu Pod Pending do CPU, taints hoặc image pull, đó không phải bằng chứng PSA từ chối. Nếu API **apply** đã thành công, kiểm tra **Pod Events** để phân biệt scheduling/runtime errors. Không giảm mức enforce chỉ để chữa ImagePullBackOff.

### 14.10. Bước 9 — Kiểm tra Pod spec thực

~~~bash
kubectl -n psa-lab get pod psa-safe \
  -o jsonpath='{.spec.securityContext}{"\n"}'

kubectl -n psa-lab get pod psa-safe \
  -o jsonpath='{.spec.containers[0].securityContext}{"\n"}'
~~~

So runAsNonRoot, seccomp, allowPrivilegeEscalation, capabilities. Không cần exec hoặc in Secret để xác minh. Một container image không có shell vẫn có thể kiểm tra PodSpec qua API.

### 14.11. Bước 10 — Cleanup không ảnh hưởng tài nguyên khác

~~~bash
kubectl -n psa-lab delete pod psa-safe --ignore-not-found
kubectl -n psa-lab get pods
~~~

Nếu namespace **psa-lab** do bạn tạo riêng, không có tài nguyên khác của người dùng/nhóm khác và được phép xóa:

~~~bash
kubectl delete namespace psa-lab
~~~

**Xóa namespace có thể kéo theo xóa mọi resources bên trong**. Chỉ thực hiện nếu đã kiểm tra ownership. Đừng xóa namespace production hoặc hạ mức enforce chỉ để dọn Pod.

### 14.12. Điều lab chứng minh và không chứng minh

| Quan sát | Chứng minh được | Chưa chứng minh được |
| --- | --- | --- |
| Baseline-only dry-run thành công có warning | Enforce baseline cho phép, warn restricted phát tín hiệu | Workload an toàn theo mọi tiêu chí |
| Privileged dry-run bị từ chối | Enforce đang chặn một mẫu cấu hình nguy hiểm | Cluster không có mọi hình thức privilege escalation |
| Baseline-only dry-run bị từ chối sau nâng enforce | Restricted enforcement có tác dụng đối với request | Mọi Pods cũ đã bị diệt |
| psa-safe API apply thành công | Admission chấp nhận PodSpec | Runtime/image/network hoàn toàn an toàn |
| psa-safe Running/Ready | Pod có thể schedule và chạy ở node trong lab | App production có thể chạy non-root |
| Namespace label được thay | API nhận thay đổi chính sách namespace | Tất cả namespace khác cũng có chính sách đó |
| Không thấy audit qua kubectl get events | Không thể kết luận audit mode tắt | API audit logs cần pipeline khác |

**Tuyệt đối không cần chạy Pod privileged thật hoặc phá node để hiểu PSA.**

## 15. Runbook xử lý Pod bị PSA từ chối

Khi một Deployment không có Pods mới, đừng chỉ kiểm tra Node CPU/memory hoặc HPA. Hãy xác định **request bị chặn tại API server hay Pod đã được tạo rồi mới thất bại ở runtime**.

~~~mermaid
flowchart TD
    A["Workload không Ready"] --> B{"Pod object đã được tạo?"}
    B -->|Chưa| C["Xem ReplicaSet/Job/DaemonSet events"]
    C --> D{"Có thông báo violates PodSecurity?"}
    D -->|Có| E["Đọc namespace PSA labels + violation"]
    D -->|Không| F["RBAC, quota, admission, controller spec"]
    E --> G["Sửa Pod template theo PSS level/version"]
    G --> H["Server dry-run và rollout canary"]
    B -->|Có| I{"Pod được schedule?"}
    I -->|Không| J["FailedScheduling / affinity / requests / PVC"]
    I -->|Có| K["Image pull, CNI, CSI, runtime, app"]
    H --> L["Theo dõi Ready, SLO, audit/warn"]
~~~

### 15.1. Bước 1 — Xác định lỗi tại tầng nào

~~~bash
kubectl -n production get deployments,replicasets,pods -o wide
kubectl -n production describe deployment <deployment-name>
kubectl -n production describe replicaset <replicaset-name>
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Nếu Controller nhận từ chối khi tạo Pod, **có thể không tồn tại Pod object** để bạn chạy **kubectl describe pod**. Khi đó xem **ReplicaSet Events**, Job/DaemonSet/StatefulSet controller events và logs theo quyền được cấp.

Một Event ví dụ:

~~~text
Warning  FailedCreate  replicaset-controller
Error creating: pods "checkout-..." is forbidden:
violates PodSecurity "restricted:latest": ...
~~~

Đây là văn bản minh họa; actual reason, controller name và chi tiết error phụ thuộc version.

### 15.2. Bước 2 — Đọc chính sách namespace

~~~bash
kubectl get namespace production --show-labels

kubectl get namespace production \
  -o jsonpath='{.metadata.labels}{"\n"}'
~~~

Xác định đủ sáu nhãn:

- enforce level và enforce-version.
- audit level và audit-version.
- warn level và warn-version.

Nếu không có labels, hỏi platform team về **PSA defaults/exemptions**. Không cho rằng lack of labels nghĩa policy không chặn.

### 15.3. Bước 3 — Tìm Pod template source

~~~bash
kubectl -n production get deployment <deployment-name> -o yaml
kubectl -n production get replicaset <replicaset-name> -o yaml
~~~

Các tình huống quan trọng:

- Deployment template được sửa nhưng ReplicaSet mới chưa được tạo?
- Một **initContainer** thiếu securityContext trong khi app container đã đúng?
- Helm/GitOps đã ghi đè cấu hình ở overlay production?
- Sidecar được admission webhook inject sau khi bạn chạy local validation?
- Operator có tự sinh Pod template khác với object người dùng chỉnh?
- Có container dùng **hostPath** hoặc **hostNetwork** bắt buộc?
- Image mới có chạy được với non-root UID, seccomp, capabilities đã drop không?

Không chỉnh Pod đã bị chặn (nó có thể chưa tồn tại). **Sửa nguồn template**, áp dụng đúng pipeline và xác minh ReplicaSet/Pod mới.

### 15.4. Bước 4 — So field vi phạm với PSS

| Vi phạm báo bởi admission | Nguyên nhân có thể | Sửa an toàn |
| --- | --- | --- |
| **allowPrivilegeEscalation != false** | Container thiếu/đặt true | Đặt false tại container securityContext |
| **unrestricted capabilities** | Chưa drop ALL | Drop ALL, tránh add không được phép |
| **runAsNonRoot != true** | Pod/container không yêu cầu non-root | Bổ sung runAsNonRoot true, kiểm tra image |
| **runAsUser=0** | Image/workload yêu cầu UID root hoặc YAML đặt 0 | Sửa image/UID và ownership |
| **seccompProfile** | Không khai báo hoặc Unconfined | Đặt RuntimeDefault hoặc profile hợp lệ |
| **privileged** | Container yêu cầu privileged=true | Thiết kế lại workload để bỏ đặc quyền |
| **hostNetwork/hostPID/hostIPC** | Chia sẻ host namespaces | Dùng CNI/Service hoặc tách thành system component được review |
| **hostPath** | Mount filesystem của node | Dùng emptyDir, PVC, CSI volume phù hợp hoặc exception có kiểm soát |
| **hostPort** | Tác động trực tiếp port node | Dùng Service/Ingress/Gateway nếu phù hợp |
| **unsafe sysctls** | Cần kernel setting không được chuẩn cho phép | Sửa ứng dụng hoặc xử lý ngoại lệ theo platform |
| **procMount Unmasked** | Mở rộng khả năng truy cập proc | Dùng procMount mặc định |
| **AppArmor/SELinux options** | Profile/options không phù hợp PSS | Dùng profile được platform phê duyệt |
| **multiple containers** | Init/sidecar không đạt PSS | Kiểm tra từng container trong Pod template |

**Không xóa các field securityContext chỉ để admission bớt báo lỗi.** Nếu thiếu field bắt buộc, PSA sẽ không tự điền và vấn đề có thể tăng lên.

### 15.5. Bước 5 — Kiểm tra server dry-run trước khi rollout

Nếu manifest được quản lý trong repository của tổ chức, dùng API dry-run theo môi trường được phép:

~~~bash
kubectl apply --dry-run=server -f <approved-manifest.yaml>
~~~

Dry-run giúp kiểm tra admission theo context/namespace/cluster ở thời điểm request. Nhưng:

- Không chứng minh Pod chạy non-root thành công.
- Không pull image hoặc mount volume thật.
- Một số webhook có cấu hình side effects và chính sách dry-run riêng.
- Thay đổi namespace labels/version giữa dry-run và apply có thể làm kết quả đổi.
- Không thay thế kiểm thử Deployment/Job controller tạo Pods sau đó.

**Mọi thay đổi phải qua GitOps/CI/CD source of truth khi workload do controller quản lý.**

### 15.6. Bước 6 — Kiểm tra Pod đã tạo nhưng không chạy

Nếu Pod object đã tồn tại:

~~~bash
kubectl -n production get pod <pod-name> -o wide
kubectl -n production describe pod <pod-name>
kubectl -n production logs pod/<pod-name> -c <container-name> --tail=100
~~~

Phân loại:

- **Create bị admission deny:** Pod chưa được tạo, không có Node name.
- **FailedScheduling:** Pod đã tạo nhưng chưa chọn node.
- **CreateContainerConfigError/permission errors:** Pod đã qua admission, runtime còn vấn đề.
- **ImagePullBackOff:** registry/image.
- **FailedMount:** Secret/PVC/CSI.
- **CrashLoopBackOff:** ứng dụng/entrypoint.
- **Readiness failed:** HTTP/TCP/exec probes, dependencies, warm-up.

**Không chuyển enforce xuống privileged** chỉ vì một image non-root đang báo permission denied; hãy sửa image/writable paths.

### 15.7. Bước 7 — Escalation đúng owner

Khi cần hỗ trợ, gửi cho platform/security:

~~~text
Cluster / environment:
Namespace và 6 PSA labels:
Workload type/name:
Pod template image/version:
Thời điểm lỗi:
Exact Pod admission violation / warning:
Controller event, nếu Pod chưa tồn tại:
API request/CLI operation:
Quy tắc PSS level/version cần đạt:
Init/sidecars/hostPath/hostNetwork liên quan:
Kết quả server dry-run staging:
Mức độ ảnh hưởng SLO / replicas Ready:
Phương án sửa template / rollback:
~~~

Không chia Secrets, SA tokens, Kubeconfig hoặc dump toàn bộ Pod environment chứa credentials vào tickets không an toàn.

## 16. Bảng xử lý sự cố thường gặp

| Triệu chứng | Khả năng chính | Hướng kiểm tra |
| --- | --- | --- |
| Deployment được tạo, không có Pod Ready | Controller không tạo được Pods do enforce | ReplicaSet FailedCreate, namespace labels |
| Pod privileged dry-run được chấp nhận bất ngờ | PSA tắt/defaults khác/exemption | Xác minh plugin, namespace và policy |
| Pod baseline-only có warning nhưng được tạo | enforce baseline, warn restricted | Kiểm tra đúng phân biệt mode |
| Pod baseline-only bị deny sau đổi namespace | enforce restricted | Expected nếu chưa hardened |
| Không thấy warning trong GitOps log | Controller/client không hiển thị Warning header | API response/audit/controller logging |
| kubectl get events không có vi phạm audit | Audit API khác Kubernetes Events | Audit sink/policy cấp cluster |
| Pod đang chạy sau đổi enforce | Không có retroactive eviction | Kiểm tra Pod mới khi rollout |
| Một initContainer gây vi phạm restricted | Init container thiếu securityContext | Review tất cả containers |
| Thêm sidecar làm Pod không tạo được | Sidecar template thiếu fields | Sửa sidecar image/template/injector |
| 403 cannot create pods | RBAC chưa cho create pods | Role/RoleBinding, user identity |
| 403 violates PodSecurity | Admission PSS enforcement | Namespace label, Pod spec |
| Pod chạy dưới non-root nhưng Permission denied | Image/filesystem quyền không phù hợp | UID/GID, PVC/emptyDir, writable paths |
| Pod chạy rồi CrashLoopBackOff | Startup/entrypoint cần quyền root hoặc lỗi app | Logs/probes/image design |
| seccompProfile báo vi phạm | Missing hoặc Unconfined | RuntimeDefault/Localhost theo policy |
| Drop ALL làm app không bind port thấp | Capability/port binding | Dùng unprivileged port, review NET_BIND_SERVICE |
| Root filesystem read-only làm /tmp không ghi được | Hardening bổ sung của image | emptyDir phù hợp, không dùng hostPath |
| DaemonSet bị chặn hostNetwork/hostPath | Hạ tầng cần quyền đặc biệt | Platform namespace/exception design |
| Job không tạo Pod | Job controller nhận admission reject | Job Events và template |
| Pods mới bị chặn sau Kubernetes upgrade | PSA latest thay policy semantics | Version labels, PSS change log |
| Production enforce label bị thay trái ý | Người có patch namespaces | RBAC/audit/admission governance |
| App namespace không label vẫn bị deny | PSA default enforcement | API server config hoặc managed platform policy |
| HPA desired tăng nhưng Pod count không tăng | Controller Pod creates bị PSA chặn | ReplicaSet events, không chỉ Node autoscaler |
| Container có privileged=false vẫn bị reject | Thiếu các trường restricted khác | Đọc toàn bộ violation list |
| Trường securityContext đặt sai scope | Cấu trúc PodSpec không hợp lệ/không đạt | Pod vs container-level fields |
| Pod đạt PSA nhưng image có lỗ hổng | PSA không scan image | Supply chain vulnerability scanning |
| NetworkPolicy không có hiệu lực | CNI/policy khác | CNI implementation và network rules |
| Pod đạt restricted nhưng quá quyền API | RBAC/ServiceAccount/token | RoleBindings, automount policy |
| Một namespace cần một DaemonSet đặc biệt | Phân tách workload và exception chưa chuẩn | Dedicated namespace, security review |
| RuntimeClass exempt làm policy bị bỏ qua | API server exemption | Exemption inventory và access controls |
| Nhiều Pods bị báo vi phạm lặp lại | Controller retry từ cùng template | Gom theo owner/template version |
| Version pin cũ quá lâu | Security policy drift | Schedule migration theo minor version |

### 16.1. Không đưa các thao tác sau vào runbook mặc định

- Không dùng **kubectl label namespace production ... enforce=privileged** như cách chữa lỗi nhanh không phê duyệt.
- Không tắt **PodSecurity admission plugin** ở API server chỉ để một chart cũ triển khai.
- Không thêm một exemption cho **toàn bộ usernames** hoặc một RuntimeClass tự do để né restricted.
- Không gắn **hostPath: /** vào Pod lab hoặc chạy privileged container thật để “xác minh deny”.
- Không cấp cluster-admin cho application CI/CD nhằm chữa lỗi **violates PodSecurity**.
- Không xóa hàng loạt Pods đang Running khi nâng policy; Pods mới có thể bị chặn và gây outage.
- Không bỏ seccomp/capability restrictions chỉ vì image chưa tương thích.
- Không coi **warn/audit** là đủ bảo vệ production nếu **enforce** vẫn mở rộng.
- Không dùng **PDB/HPA/node autoscaler** để giải quyết một Pod bị chặn bởi admission.

## 17. Tích hợp PSA với ứng dụng Java

### 17.1. Những điểm khó khi Java container chuyển sang non-root

Một image Java cũ có thể:

- Dùng root trong Dockerfile/entrypoint để tạo thư mục và chown.
- Ghi logs vào **/var/log/app** trong image thay vì stdout/stderr.
- Dùng **/tmp**, cache, heap dumps hoặc JFR files tại một path không ghi được dưới UID 10001.
- Đọc certificate/truststore ở vị trí chỉ root đọc được.
- Kết nối tới privileged ports hoặc cần capabilities đặc biệt.
- Mount PVC với ownership không phù hợp UID/GID.
- Có init container chạy root để copy/permission-fix files.

Chuyển sang restricted phải xem cả **image build**, **Pod securityContext**, **filesystem/mounts** và **Java runtime flags**, không chỉ thêm ba dòng YAML.

### 17.2. Thiết kế writable paths rõ ràng

Ví dụ một container Java đọc image root filesystem nhưng cần temp cache:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: temp
      emptyDir:
        sizeLimit: 256Mi
  containers:
    - name: api
      image: registry.example.invalid/checkout-api:1.2.0
      env:
        - name: JAVA_TOOL_OPTIONS
          value: "-Djava.io.tmpdir=/work/tmp"
      volumeMounts:
        - name: temp
          mountPath: /work/tmp
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

Đây là đoạn **Pod.spec minh họa**. Image URI là placeholder; không apply trực tiếp. Trong runtime thật, ownership/mode của emptyDir phải được kiểm chứng để UID 10001 ghi được; có thể cần Pod **fsGroup**, phù hợp với storage semantics.

Lưu ý:

- **emptyDir** là một trong các loại volume PSS restricted cho phép.
- **emptyDir.sizeLimit** giới hạn không gian tạm theo cơ chế của kubelet/storage, nhưng không thay limit về memory hoặc ephemeral-storage theo Pod và node.
- **readOnlyRootFilesystem** là hardening bổ sung, không phải điều kiện restricted.
- Không dùng hostPath mount chỉ để có thư mục ghi.
- Đừng tạo heap dumps ở volume chứa Secret/token hoặc nơi dễ lộ dữ liệu nhạy cảm.

### 17.3. Đọc logs qua stdout/stderr

Đưa log ứng dụng ra **stdout/stderr** giảm nhu cầu ghi file vào image root filesystem và tận dụng logging của platform. Nhưng **logs vẫn có thể chứa dữ liệu nhạy cảm**; cần redaction, retention, RBAC **pods/log** và logging backend policy.

### 17.4. Non-root và readiness

Một Pod có thể qua PSA nhưng không Ready vì app không tạo được temp file, không mở cert, hoặc database client thất bại. Kiểm tra:

1. Container status/exit code.
2. Logs và stack traces đã được redacted.
3. UID/GID, file modes, PVC/ConfigMap/Secret ownership.
4. Java temporary directory path, trust store, JVM memory.
5. Probe endpoint và dependencies.
6. Startup/termination behavior dưới securityContext mới.

**Lỗi ở JVM không đồng nghĩa cần hạ PSA**. Sửa image/path hoặc triển khai một volume writable hợp lệ.

## 18. Những workload đặc biệt cần kế hoạch riêng

### 18.1. CNI/CSI/monitoring DaemonSets

Các system-level DaemonSets đôi khi cần host namespaces, hostPath hoặc capabilities để vận hành node. Chúng có thể không đạt restricted. Chuyển cả namespace hạ tầng sang enforce restricted mà không có thiết kế riêng có thể khiến node plugin không được tạo lại, dẫn tới lỗi networking/storage trên toàn cluster.

Hướng tiếp cận:

- Giữ system components trong namespace và ownership do platform quản lý.
- Review quyền tối thiểu, mục đích từng host mount/capability.
- Dùng exemptions hoặc policy level riêng khi thật sự cần, với kiểm soát RBAC và audit.
- Không để ứng dụng tenant tự deploy vào namespace system có policy lỏng.

### 18.2. CI/CD và Jobs dùng build tools

Một Job build image có thể đòi quyền node/container runtime đặc biệt; trong khi một Job compile Java bình thường có thể chạy non-root với emptyDir. Không cấp privileged chỉ vì workflow có tên “build”.

Đánh giá các phương án builder không cần privileged/daemonless/sandboxed đã được security team cho phép. Nếu cần quyền đặc biệt, cô lập namespace, node pools và image supply chain.

### 18.3. StatefulSet/PVC

Restricted không cấm **persistentVolumeClaim**, nhưng UID non-root có thể không ghi được dữ liệu do ownership cũ, đặc biệt khi migrate database stateful. Cần backup/restore, kiểm tra fsGroup, CSI volume mount group behavior và recovery trước khi rollout securityContext.

Không tự **chown -R** trên một PVC database lớn trong production mà không có kế hoạch downtime/backup; thay đổi ownership đệ quy có thể kéo dài, gây contention hoặc sai ACLs.

### 18.4. HPA, Cluster Autoscaler và policy failure

Một workload có Pod template không đạt enforce không được chữa bằng cách tăng số replicas hoặc thêm nodes. Đầu tiên sửa **admission failure**; chỉ sau khi Pod được tạo hợp lệ mới xét scheduler/resource constraints.

Trong hệ thống HPA, việc tăng replicas liên tục khi Pod tạo thất bại có thể làm **desiredReplicas cao nhưng availableReplicas thấp**, gây hiểu nhầm là thiếu capacity. Hãy xem ReplicaSet FailedCreate trước khi tăng node autoscaling limits.

### 18.5. Debug ephemeral containers

Ephemeral containers được thêm qua **pods/ephemeralcontainers** subresource với RBAC riêng. Trong namespace restricted, debug container cũng phải đáp ứng những policy rules áp dụng; không thể coi “ephemeral” là miễn trừ bảo mật.

Một số phiên bản/điều kiện Pod update có xử lý riêng. Cần kiểm tra API version/platform và chỉ dùng image debug được duyệt, không tự bật privileged/host namespace để xem process của workload.

## 19. Phiên bản Kubernetes, hệ điều hành và khả năng tương thích

PSA/PSS không nên được mô tả như một tập kiểm tra bất biến qua mọi Kubernetes releases.

### 19.1. PSS theo minor version

Các chính sách **baseline/restricted** được định nghĩa trong Kubernetes documentation theo phiên bản. Khi cluster nâng cấp, đặc biệt nếu namespace dùng **-version: latest**, những trường hoặc giá trị được kiểm tra có thể thay đổi.

Ví dụ hai namespaces:

~~~yaml
# Namespace A: policy theo bản PSS cố định đã được thử nghiệm
pod-security.kubernetes.io/enforce: restricted
pod-security.kubernetes.io/enforce-version: v1.30

# Namespace B: policy theo phiên bản mới nhất API server hỗ trợ
pod-security.kubernetes.io/enforce: restricted
pod-security.kubernetes.io/enforce-version: latest
~~~

Đây là **hai đoạn labels**, không phải manifest để apply độc lập. Không mặc định cluster bất kỳ đều hỗ trợ mọi version cũ; cần xác minh minor versions mà API server phục vụ.

**Điều quan trọng:** pin version giảm rủi ro **policy tự thay đổi do cluster upgrade**, nhưng không cản việc image/CSI/CNI/runtime thay đổi hành vi hoặc rủi ro từ CVE mới.

### 19.2. Windows Pods có tiêu chí khác Linux

PSS restricted có những kiểm soát Linux-specific. Kể từ các phiên bản hỗ trợ phân biệt theo **Pod.spec.os.name**, một số kiểm tra như seccomp, capabilities, privilege escalation có xử lý khác khi Pod được khai báo Windows.

Với Pod Windows, không copy mù quáng:

~~~yaml
securityContext:
  seccompProfile:
    type: RuntimeDefault
~~~

từ ví dụ Linux. Kiểm tra bảng PSS dành cho phiên bản cluster và Windows runtime support. Những kiểm soát Windows-specific như **hostProcess** cũng có thể bị PSS hạn chế.

**Không dán label privileged cho toàn namespace đa hệ điều hành chỉ vì chưa biết cấu hình Windows**; nên tách namespace/chính sách theo platform và kiểm thử.

### 19.3. Admission plugin và managed clusters

Các môi trường tự quản hoặc managed Kubernetes có thể khác nhau ở:

- PodSecurity admission plugin enabled/disabled và cấu hình defaults.
- Exempt namespaces/users/RuntimeClasses.
- Admission webhooks hoặc policies bổ sung.
- Audit policy/sink và khả năng thấy warning từ controller.
- Kubernetes minor version, PSS version labels, image/runtime.
- Enforcement ở namespace dùng chung với system addons.

Không suy chỉ từ Kubernetes version rằng **namespace X chắc chắn chặn Pod Y**; phải đối chiếu namespace labels, plugin configuration/exemptions và kiểm tra trên môi trường thử nghiệm.

## 20. Bảo mật theo nhiều lớp: điều PSA không làm

### 20.1. PSA không cấp RBAC

Một Pod đạt restricted vẫn có thể dùng ServiceAccount có quyền đọc nhiều Secrets, patch Deployments hoặc request tokens nếu bindings đã cấp. Ngược lại, một Pod có RBAC tối thiểu vẫn có thể bị restricted từ chối vì thiếu securityContext.

Kiểm tra riêng:

~~~bash
kubectl -n production get serviceaccount <sa-name>
kubectl -n production get rolebindings,roles
kubectl auth can-i get secrets -n production
~~~

Lệnh **kubectl auth can-i** không dùng **--as** thì kiểm tra danh tính hiện tại của người chạy, **không tự kiểm tra ServiceAccount trong Pod**. Kiểm tra identity khác cần impersonation permission hoặc một access review có thẩm quyền.

### 20.2. PSA không kiểm soát network egress

Restricted không tạo NetworkPolicy, không chặn truy cập internet hay database, không cấp mTLS. Muốn giới hạn egress:

- Định nghĩa NetworkPolicy theo CNI được triển khai.
- Kiểm tra namespace/service selectors.
- Đảm bảo DNS và các endpoints bắt buộc vẫn được phép.
- Dùng TLS và service identity thực.
- Bổ sung cloud firewall/egress gateway khi mô hình yêu cầu.

**NetworkPolicy chỉ có hiệu lực đúng nếu plugin dataplane hỗ trợ triển khai policy**. Không suy một namespace enforce=restricted đã được network isolation.

### 20.3. PSA không bảo đảm Secret an toàn trong runtime

Pod đạt restricted vẫn có thể mount Secret, projected serviceAccountToken và config files. Người có quyền exec/debug vào container hoặc code bị compromise vẫn có thể đọc dữ liệu trong phạm vi quyền filesystem.

Cần:

- RBAC/namespace separation cho Secret và Pod creation.
- Không in secrets vào logs/traces.
- Encryption at rest/secret manager/rotation.
- Không cho sidecar không cần thiết mount token/Secret.
- Token audience, TTL, ServiceAccount RBAC tối thiểu.
- Kiểm soát quyền exec/port-forward/ephemeralcontainers.

### 20.4. PSA không validate image provenance

Một Pod dùng image chứa lỗ hổng vẫn có thể qua PSA nếu PodSpec đạt restricted. Thêm:

- Image registry allowlist.
- Pin digest và signed provenance khi policy yêu cầu.
- Vulnerability scanning/SBOM.
- Runtime monitoring.
- Admission policy về image/security patches.
- Patching Dockerfile và dependencies Java.

### 20.5. PSA không thay thế backup hoặc isolation ở storage

Restricted cho phép một số volume types như **PVC**. Nhưng nó không ngăn:

- Xóa nhầm tệp trong PVC.
- Database corruption do hai writers.
- Pod không đọc được dữ liệu sau khi chạy non-root.
- Storage backend mất dữ liệu.
- CSI driver thiếu quyền hoặc mount sai.

Với stateful workloads, phải có backup/restore, CSI/PV topology, read/write permissions và application recovery riêng.

## 21. Tích hợp kiểm tra PSA vào CI/CD và GitOps

### 21.1. Validate trong pipeline trước khi rollout

Một pipeline có thể thực hiện:

~~~text
Pull Request / Helm values / Kustomize overlays
  -> Render tất cả Pod templates
  -> Kiểm tra fields restricted theo version mục tiêu
  -> Server-side dry-run trong staging có PSA labels phù hợp
  -> Review warnings
  -> Deploy canary và quan sát readiness
  -> Approve production rollout
  -> Kiểm tra ReplicaSet/Job Events và SLO
~~~

Nếu source là Helm chart, cần render các Pod templates mà chart thực sự tạo với **values của từng environment**, không chỉ lint file Deployment base. Sidecar injectors và controllers có thể thêm containers vào lúc admission; kiểm tra deployment trên cluster vẫn cần thiết.

### 21.2. Warnings là tín hiệu, không phải test pass/fail phổ quát

Ví dụ staging dùng:

~~~text
enforce=baseline
warn=restricted
audit=restricted
~~~

Server dry-run của Pod legacy có thể thành công về exit code **nhưng hiển thị warning**. Nếu CI/CD muốn chặn merge do chưa đạt restricted, phải có **quy tắc đánh giá warning hoặc policy validation riêng** được kiểm thử, không suy exit code 0 nghĩa compliant.

Khi pipeline đẩy tới production **enforce=restricted**, những Pod specs còn warnings có thể bị từ chối tại bước controller tạo Pod. Cần kiểm soát consistency của namespace labels/version giữa các môi trường.

### 21.3. GitOps quản lý namespace labels

Khi platform quản lý namespace labels qua GitOps:

- Thay labels bằng pull request có người review.
- Ghi scope namespaces/teams, version và lý do tăng mức policy.
- Chạy báo cáo violations hiện tại.
- Thử ở môi trường canary.
- Phê duyệt cửa sổ rollout nếu có Pod churn.
- Giám sát sự cố và có commit rollback được review.
- Tránh patch namespace bằng tay gây **configuration drift** hoặc bị reconciler đảo ngược.

**Nhãn namespace là một phần của desired state**; không nên để hai controllers sở hữu cùng labels mà không có ranh giới rõ.

### 21.4. Đừng quên charts do bên thứ ba quản lý

Một Helm chart của vendor có thể tự tạo:

- initContainer chạy root để set permissions.
- hostPath logs directory.
- DaemonSet dùng hostNetwork hoặc hostPID.
- PodSecurityContext bị ghi đè bởi values.
- Post-install/upgrade Job không đạt restricted.
- Ephemeral debug behavior cần quyền riêng.

Nâng policy có thể làm **Helm release có resources tạo thành công nhưng hooks/Pods fail**. Đọc toàn bộ rendered manifests, release status, controller Events và owner của vendor chart.

### 21.5. Regression test theo modes

Một bộ tests hiệu quả cần gồm:

| Trường hợp | enforce=baseline | warn=restricted | enforce=restricted |
| --- | --- | --- | --- |
| Pod Linux đã hardened đúng | Cho phép theo PSA | Không có restricted warning | Cho phép theo PSA |
| Pod thiếu seccomp/drop ALL/non-root | Có thể cho phép | Cảnh báo | Từ chối |
| Pod có privileged=true | Từ chối | Cảnh báo theo policy | Từ chối |
| Pod dùng hostPath | Từ chối | Cảnh báo theo policy | Từ chối |
| Pod đã tồn tại trước nâng policy | Không bị tự xóa | Có thể có đánh giá khi update | Không tự evict chỉ vì nhãn đổi |
| Deployment template thiếu fields | Deployment có thể được nhận | Warn/audit template nếu hỗ trợ | Pod mới do controller tạo bị chặn |
| Pod dùng ServiceAccount quá quyền | PSA không đánh giá RBAC | Không tự cảnh báo quyền API | Vẫn có thể qua PSA nếu spec đạt |

Mọi kết quả là **kỳ vọng theo policy semantics**, không thay thế thực thi test trên cluster có thể có admission plugins và exemptions khác.

## 22. Mô phỏng sự cố sau một policy rollout

Giả sử namespace **payments** được nâng:

~~~text
Trước:
  enforce=baseline
  audit=restricted
  warn=restricted

Sau:
  enforce=restricted

Deployment payment-api:
  replicas=4
  Pod template cũ:
    runAsNonRoot: unset
    seccompProfile: unset
    capabilities.drop: unset
~~~

### 22.1. Timeline sự cố

~~~text
09:00: Platform thay namespace enforce sang restricted
09:10: CI/CD rollout payment-api image mới
09:11: API Server nhận Deployment spec
09:12: ReplicaSet controller cố tạo Pods mới
09:12: Pod create bị deny do restricted violations
09:13: Deployment availableReplicas không hội tụ
09:15: On-call thấy Service có ít endpoints Ready
~~~

Các thời điểm chỉ minh họa. Kubernetes có thể tạo/reconcile theo nhịp khác và Deployment có thể vẫn giữ Pods cũ.

### 22.2. Cách phản ứng hợp lý

1. Ghi lại **namespace labels và version** đã được đổi.
2. Đọc **ReplicaSet FailedCreate/PodSecurity violations**, không chỉ nhìn Pod Pending.
3. Xác định **Pod template** đang được deploy, bao gồm sidecars/init.
4. Kiểm tra warning/audit restricted từ trước, xem vấn đề đã biết nhưng chưa được sửa.
5. Sửa securityContext trong source manifests hoặc rollback ứng dụng sang phiên bản đã tuân thủ.
6. Server dry-run trong namespace staging tương ứng.
7. Rollout canary, kiểm tra Ready/SLO.
8. Nếu mức độ ảnh hưởng nghiêm trọng và cần hạ enforce tạm, yêu cầu platform/security approval, có thời hạn và audit.
9. Rà soát quy trình chuyển policy để không lặp lại.

**Không mặc định xóa Pods cũ ngay**: chúng có thể là những replicas cuối cùng còn Ready trong khi Pods mới bị chặn. Không dùng node autoscaling để giải quyết admission failure.

### 22.3. Sau sự cố

Thực hiện postmortem về:

- Vì sao warn/audit restricted chưa được xử lý trước khi enforce?
- Có thiếu rendered manifests của initContainer/sidecar hoặc hook Jobs không?
- CI/CD có coi warning như thành công tuyệt đối không?
- Namespace labels/version có được kiểm soát qua GitOps?
- Có cảnh báo ReplicaSet FailedCreate/PSA rejection không?
- Có quy trình canary namespace và rollback rõ không?
- Ứng dụng Java đã sẵn sàng non-root, seccomp và filesystem permissions chưa?

**Thành công phải được đo ở ứng dụng Ready và SLO, không chỉ ở việc nhãn restricted đã xuất hiện.**

## 23. Checklist áp dụng Pod Security Admission an toàn

### Xác nhận nền tảng và chính sách

- [ ] Cluster/API server đang dùng Kubernetes version nào và **PodSecurity admission plugin** có được bật không?
- [ ] Pod Security Standards của phiên bản đó có những yêu cầu khác biệt nào?
- [ ] Đã biết **defaults** khi namespace thiếu PSA labels chưa?
- [ ] Có namespace/user/RuntimeClass **exemptions** nào cần kiểm kê?
- [ ] Có admission webhook, image policy, ResourceQuota, LimitRange hay policy engine khác đang áp dụng không?
- [ ] Ai có quyền **patch namespaces** và ai phê duyệt thay PSA labels?
- [ ] Namespace có owner và danh sách workloads rõ ràng không?
- [ ] Version labels đang dùng **latest** hay minor version đã kiểm thử?
- [ ] Chính sách Windows/Linux và RuntimeClass đã được phân tích riêng chưa?

### Thiết kế ba chế độ

- [ ] **enforce** phản ánh mức tối thiểu hiện có thể áp dụng mà không gây downtime ngoài dự kiến?
- [ ] Đã đặt **warn=restricted** để người triển khai thấy lỗi sớm?
- [ ] Đã đặt **audit=restricted** và xác minh audit sink thực sự ghi được events?
- [ ] Có dashboard hoặc report violation theo namespace/owner/template không?
- [ ] Có kế hoạch sửa violations trước khi nâng enforce không?
- [ ] Có kế hoạch canary namespace và rollback labels có phê duyệt không?
- [ ] Đã kiểm thử việc thay **-version** trong giai đoạn Kubernetes upgrade chưa?
- [ ] Không nhầm warning-only với enforcement thực tế?

### Kiểm tra tất cả Pod templates

- [ ] Đã kiểm tra Deployment, StatefulSet, Job, CronJob, DaemonSet và standalone Pods?
- [ ] Mọi **containers**, **initContainers** và debug/ephemeral container workflows được xét?
- [ ] Đã đặt **runAsNonRoot: true** và loại UID 0 ở nơi restricted yêu cầu?
- [ ] Đã đặt **allowPrivilegeEscalation: false** đúng container scope?
- [ ] Đã cấu hình **capabilities.drop: ["ALL"]** và không thêm capabilities trái policy?
- [ ] **seccompProfile** phù hợp RuntimeDefault/Localhost, không Unconfined?
- [ ] Không dùng privileged, hostNetwork/hostPID/hostIPC và hostPath ngoài chính sách?
- [ ] Đã kiểm tra hostPorts, sysctls, procMount, SELinux/AppArmor theo version?
- [ ] Những volume types được chọn có hợp lệ với restricted?
- [ ] Không nhầm **readOnlyRootFilesystem** với yêu cầu restricted bắt buộc?
- [ ] Không nhầm **automountServiceAccountToken=false** với việc đã giải quyết RBAC/Secret safety?

### Kiểm tra runtime và khả năng phục vụ

- [ ] Image Dockerfile/entrypoint chạy non-root mà không cần chown lúc startup?
- [ ] Java app có writable paths hợp lệ cho **/tmp**, cache, logs và heap dumps?
- [ ] PersistentVolume/ConfigMap/Secret file permissions phù hợp UID/GID/fsgroup?
- [ ] Có đủ requests/limits, storage và node capacity, độc lập với PSA?
- [ ] Readiness/startup probes phản ánh ứng dụng thật sự có thể phục vụ?
- [ ] Có security review khi cần bind port thấp hoặc quyền node đặc biệt?
- [ ] Có audit/log redaction để không lộ Secret/token?
- [ ] Có backup/restore nếu thay ownership trên stateful PVC?

### CI/CD, rollout và xử lý sự cố

- [ ] Manifests/Helm overlays được render theo values của đúng môi trường?
- [ ] Có **kubectl apply --dry-run=server** trước áp dụng?
- [ ] CI/CD ghi nhận và phân loại Warning headers?
- [ ] Không coi Deployment object được tạo là bằng chứng Pods đã qua enforce?
- [ ] Có theo dõi **ReplicaSet FailedCreate** hoặc Job controller failures?
- [ ] Có giám sát SLO sau policy rollout và alert khi Ready replicas giảm?
- [ ] GitOps/source of truth quản lý namespace labels và Pod templates?
- [ ] Có quyền quay về bản phát hành Pod template compliant trước đó?
- [ ] Không force delete Pods đang phục vụ cuối cùng hoặc tắt PSA không phê duyệt?
- [ ] Runbook có phân biệt PSA denial với RBAC, quota, scheduler và kubelet errors?
- [ ] Exemptions, nếu có, có owner, hạn dùng và bù trừ bảo mật?
- [ ] Đã kiểm tra cả positive test (Pod compliant được tạo) và negative test (Pod privileged bị chặn) bằng dry-run an toàn?

## 24. Những nhầm lẫn phổ biến cần tránh

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “PSA là một sidecar phải cài vào Pod” | PSA là admission plugin ở API server |
| “PSS và PSA là cùng một khái niệm” | PSS là mức chuẩn; PSA là cơ chế đánh giá/thực thi |
| “privileged level bật privileged cho mọi container” | PSS privileged là mức không hạn chế theo chuẩn, không tự sửa spec |
| “baseline giống restricted” | Restricted bổ sung non-root, seccomp, capabilities, privilege escalation và các điều kiện khác |
| “enforce, warn, audit là ba mức độ bảo mật” | Chúng là ba hành vi; mức là privileged/baseline/restricted |
| “warn restricted sẽ chặn Pod” | Warn chỉ tạo cảnh báo, không tự từ chối |
| “audit restricted có nghĩa get events sẽ thấy tất cả vi phạm” | Audit API server khác Kubernetes Event objects |
| “enforce=baseline thì audit không thể restricted” | Các chế độ có thể dùng các mức riêng |
| “latest nghĩa dùng chính sách không bao giờ thay đổi” | Latest có thể thay theo API server upgrade |
| “v1.N là literal hợp lệ trong namespace label” | Phải dùng minor version thật được hỗ trợ |
| “PSA không có nhãn nghĩa hoàn toàn tắt” | API server có thể dùng plugin defaults |
| “annotation trên Pod có thể yêu cầu PSA exception” | Exemptions được cấu hình cấp API server |
| “một exemption chỉ bỏ qua một rule riêng” | Exemptions PSA có thể bỏ qua toàn cơ chế kiểm tra cho request tương ứng |
| “kube-system luôn phải exempt hoàn toàn” | Tùy platform, cần security review và phân tách system workloads |
| “PSA có thể tự thêm runAsNonRoot khi thiếu” | PSA validate, không mutate/default các field |
| “readOnlyRootFilesystem là bắt buộc ở restricted” | Đây là hardening hữu ích nhưng không phải PSS restricted requirement |
| “automountServiceAccountToken=false là PSS restricted rule” | Đó là kiểm soát credential bổ sung |
| “CPU requests/limits quyết định restricted pass” | PSS kiểm tra Pod security fields, không phải resource scheduling |
| “chỉ đặt securityContext cho container chính là đủ” | Init containers/sidecars cũng được xét |
| “runAsNonRoot=true luôn làm Java app chạy” | Còn image USER, permissions, writable paths, truststore |
| “drop ALL làm Kubernetes tự cấp NET_BIND_SERVICE” | Capability bổ sung phải rõ và được policy cho phép |
| “RuntimeDefault seccomp làm ứng dụng không thể bị khai thác” | Chỉ là một lớp hardening |
| “restricted cấm tất cả volumes” | Restricted cho phép nhiều loại volume an toàn hơn, như PVC/emptyDir/projected |
| “PSA cũng tự tạo NetworkPolicy” | Networking isolation là cơ chế khác |
| “restricted đảm bảo images không có CVE” | Cần image scanning/signing và supply chain policy |
| “Pod đạt restricted đồng nghĩa ServiceAccount không có quyền rộng” | RBAC là lớp khác |
| “RBAC create pods cho phép bỏ qua PSA” | Authorization thành công vẫn chịu admission |
| “cluster-admin luôn tự động được exempt PSA” | Chỉ theo exemptions được cấu hình, không suy từ quyền RBAC |
| “Deployment tạo thành công nghĩa mọi Pods đã hợp lệ” | Controller tạo Pods sau và có thể bị enforce từ chối |
| “Job object được tạo thì Job Pod sẽ chạy” | Job controller Pod creation có thể bị deny |
| “PSA sẽ tự xóa mọi Pods cũ khi tăng enforce” | Không có retroactive eviction như vậy |
| “Pod cũ Running nghĩa policy restricted không hoạt động” | Enforcement ảnh hưởng requests mới, không tự xóa Pod cũ |
| “Tăng HPA replicas sửa lỗi PodSecurity” | Cần sửa template/admission violation |
| “Thêm node sửa lỗi PodSecurity” | Node capacity chỉ liên quan scheduling sau admission |
| “Một warning trong CI nghĩa lệnh apply phải fail” | Warning và exit status không nhất thiết tương đương |
| “Có quyền sửa namespace thì có thể đổi enforce tùy ý” | Cần governance, approval và audit vì ảnh hưởng nhiều workloads |
| “Bỏ hostPath trong YAML nhưng dùng PVC là chắc chắn dữ liệu an toàn” | Storage backend, file permissions, backups còn là vấn đề riêng |
| “PSP có thể dùng y nguyên trên Kubernetes mới” | PSP đã bị loại bỏ từ v1.25; cần migration |
| “PSS restricted áp mọi field Linux lên Windows như nhau” | Có khác biệt theo OS/phiên bản |
| “Pod safe dry-run thành công nghĩa runtime chắc chắn Ready” | Dry-run không chạy image, CNI, CSI, JVM |
| “Tắt PSA là cách nhanh nhất sửa chart cũ” | Làm mất kiểm soát cho nhiều workloads; sửa template và policy có review |
| “Một Pod không warning bảo đảm đạt toàn bộ bảo mật tổ chức” | PSS chỉ một tập controls; cần defense in depth |

## 25. Câu hỏi tự kiểm tra

1. **Pod Security Standards** khác **Pod Security Admission** như thế nào?
2. Ba mức PSS là gì? Mức **privileged** có tự bật **securityContext.privileged** không?
3. Ba chế độ PSA **enforce**, **audit**, **warn** có hành vi gì khi Pod vi phạm?
4. Vì sao có thể cấu hình cùng lúc **enforce=baseline**, **warn=restricted**, **audit=restricted**?
5. Sáu namespace labels của PSA gồm những nhãn nào?
6. **enforce-version: latest** khác **enforce-version: v1.30** như thế nào?
7. Vì sao nâng Kubernetes minor version cần kiểm tra PSS labels/version?
8. Khi namespace không có PSA labels, có chắc không có chính sách nào không? Vì sao?
9. PSA và RBAC hoạt động ở những tầng nào của API server?
10. PSA có mutate Pod để tự thêm securityContext phù hợp không?
11. Vì sao **runAsNonRoot: true** chưa bảo đảm image Java chạy thành công?
12. **runAsUser: 0** có phù hợp restricted Linux không?
13. Vai trò của **allowPrivilegeEscalation: false** là gì?
14. Vì sao restricted yêu cầu **drop ALL** Linux capabilities?
15. Capability nào thường được phép bổ sung lại theo restricted và cần review thêm?
16. Seccomp **RuntimeDefault**, **Localhost**, **Unconfined** khác nhau thế nào trong PSS?
17. Vì sao đặt **readOnlyRootFilesystem: true** là hữu ích nhưng không phải điều kiện restricted?
18. Có cần **automountServiceAccountToken: false** mới đạt PSS restricted không?
19. Những trường **hostNetwork/hostPID/hostIPC** tạo rủi ro nào?
20. Vì sao **hostPath** thường không đạt baseline/restricted?
21. **emptyDir**, **PVC** và **projected volume** có thể dùng với restricted không? Có nghĩa storage tự an toàn không?
22. Nếu container chính đã hardened nhưng initContainer không drop ALL, chuyện gì có thể xảy ra?
23. Vì sao một Deployment object có thể được tạo thành công nhưng không tạo được Pod mới?
24. Bạn sẽ tìm sự kiện **FailedCreate** ở tài nguyên nào nếu Pod chưa tồn tại?
25. Policy warning trên Deployment template và enforce trên Pod thực tế khác nhau ra sao?
26. Một Job hoặc CronJob có thể bị ảnh hưởng PSA vào thời điểm nào?
27. Nếu enforce tăng từ baseline lên restricted, Pod đang chạy có bị xóa tự động không?
28. Tại sao Pod được tạo thay thế có thể bị chặn dù Pod cũ vẫn Running?
29. Audit violation có mặc định xuất hiện trong **kubectl get events** không?
30. Vì sao warning có thể xuất hiện cùng thông báo **created**?
31. Ba nhóm exemption PSA gồm những gì và ai có quyền cấu hình?
32. Vì sao không nên dùng một Pod annotation để tự miễn trừ?
33. Vì sao RuntimeClass exemption cần được giới hạn chặt chẽ?
34. PodSecurityPolicy cũ còn là API chuẩn trên Kubernetes v1.25 trở lên không?
35. Với Java image cần ghi **/tmp**, làm sao duy trì root filesystem read-only mà vẫn chạy được?
36. Khi thấy lỗi **Forbidden: violates PodSecurity**, có nên cấp cluster-admin không?
37. Nếu Pod đạt PSA nhưng FailedScheduling, cần xem những điều kiện nào?
38. Nếu Pod qua PSA nhưng CrashLoopBackOff vì Permission denied, cần điều tra gì?
39. Trong lab, vì sao Pod privileged chỉ được thử bằng **server-side dry-run**?
40. Vì sao baseline-only dry-run có thể warning nhưng không bị chặn?
41. Sau khi nâng enforce restricted trong namespace lab, kết quả của cùng baseline-only Pod thay đổi thế nào?
42. Vì sao **PSA compliant** không đồng nghĩa NetworkPolicy, Secret RBAC và image scanning đều đạt?
43. Với HPA, vì sao availableReplicas thấp do PSA không được chữa bằng node autoscaling?
44. Pipeline CI/CD nên xử lý warnings như thế nào trước khi enforce strict ở production?
45. Khi đổi namespace PSA labels, cần những bước canary/rollback/audit nào?
46. Tại sao phải kiểm tra **Windows vs Linux** theo policy version?
47. Khi gặp vi phạm trong namespace hệ thống, vì sao cần namespace isolation/exemption review riêng?
48. Những điều gì cần gửi security/platform team khi PSA deny một Pod?
49. Vì sao phiên bản PSS được pin giúp giảm rủi ro rollout nhưng không thay security updates?
50. Những phương pháp nào giúp kiểm chứng cả Pod phải **được phép** và Pod phải **bị từ chối** mà không tạo workload nguy hiểm thật?

**Ghi nhớ:** **Pod Security Admission đánh giá PodSpec theo Pod Security Standards**, với ba mức **privileged, baseline, restricted** và ba hành vi **enforce, audit, warn**. **Enforce chặn Pod không tuân thủ; warn báo trước cho người triển khai; audit hỗ trợ quan sát có hệ thống**, và mỗi chế độ có thể dùng level/version riêng qua **namespace labels**. Enforce **không tự xóa Pods cũ** và **không nhất thiết từ chối Deployment object trước khi controller tạo Pod**. Một Pod muốn đạt **restricted Linux** phải cấu hình non-root, privilege escalation, capabilities, seccomp và volumes đúng chuẩn; PSA **không tự sửa manifest** hoặc thay RBAC, NetworkPolicy, image scanning, storage safety. Hãy **warn/audit trước, sửa Pod templates, thử server dry-run, rollout canary, theo dõi FailedCreate/Ready/SLO rồi mới nâng enforce**. Ngoại lệ phải do platform/security review, không chạy Pod privileged thật chỉ để thử chính sách.

