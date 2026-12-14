# Pod Security Standards và các mức Privileged, Baseline, Restricted

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — bảo mật container xuyên suốt build, phân phối và vận hành workload: image design, scanning, SBOM, registry, Linux privileges, secrets, chính sách Pod/Kubernetes, runtime monitoring và incident response.  
> **Chương:** Kiểm soát triển khai.  
> **Trọng tâm:** Hiểu đúng **Pod Security Standards (PSS)** và cách sử dụng **Pod Security Admission (PSA)** để áp dụng các mức **Privileged, Baseline, Restricted** khi triển khai Kubernetes.  
> **Giới hạn:** Tất cả tên cluster, namespace, Pod và image trong ví dụ phục vụ học tập. Các lệnh thay đổi tài nguyên chỉ được thực hiện trên cluster/namespace lab mà người học được cấp quyền. Không thay nhãn của namespace production hoặc system namespace chỉ để thử policy.

## 1. Tình huống mở đầu: image đã quét nhưng Pod vẫn có thể truy cập host

Một nhóm vận hành đã xây dựng image tối giản, chạy vulnerability scanner và ký image theo digest. Tuy nhiên, một manifest Kubernetes vẫn khai báo:

```yaml
# VÍ DỤ CẤU HÌNH KHÔNG AN TOÀN — KHÔNG TRIỂN KHAI.
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-example
  namespace: training-pss
spec:
  hostPID: true
  containers:
    - name: app
      image: registry.example.invalid/demo/app@sha256:<approved-digest>
      securityContext:
        privileged: true
      volumeMounts:
        - name: host
          mountPath: /host
  volumes:
    - name: host
      hostPath:
        path: /
```

Dù image có thể đã ký và kiểm tra, Pod trên yêu cầu chia sẻ PID namespace với node, chạy container đặc quyền và mount host filesystem. Đây là các quyền **khi triển khai**, không được giải quyết chỉ bằng việc scan image.

**Pod Security Standards** cung cấp những tập điều kiện bảo mật có mức độ tăng dần; **Pod Security Admission** có thể kiểm tra Pod trước khi tạo để hạn các khai báo rủi ro này.

### 1.1. Câu hỏi cốt lõi

1. Privileged, Baseline và Restricted khác nhau ở điểm nào?
2. Vì sao Baseline chưa bảo đảm process chạy non-root?
3. Một Pod Restricted cần những trường `securityContext` nào?
4. Ai quyết định namespace nào dùng enforce, audit hoặc warn?
5. Nếu một Deployment được tạo nhưng Pod bị từ chối, điều đó có mâu thuẫn không?
6. Pod đã chạy có tự bị xóa khi namespace chuyển sang Restricted không?
7. Có thể dùng ngoại lệ cho hệ thống mạng/storage mà không mở quyền toàn cluster không?
8. PSS có thay image signature, Secrets RBAC, NetworkPolicy hoặc runtime detection không?

### 1.2. Thông điệp kỹ thuật

**PSS đặt chuẩn cấu hình Pod; PSA kiểm tra cấu hình ở thời điểm admission.** Hai cơ chế rất hữu ích nhưng không thay toàn bộ kiểm soát danh tính, chuỗi cung ứng, network, secrets và hành vi của process khi chạy.

## 2. Mục tiêu học tập và đầu ra cần kiểm chứng

Sau bài này, người học có thể:

- Phân biệt PSS (tiêu chuẩn), PSA (admission controller) và PodSecurityPolicy cũ.
- Giải thích chính xác mục đích của các mức Privileged, Baseline, Restricted.
- Chỉ ra các nhóm trường Pod bị giới hạn: host namespaces, hostPath, host ports, privilege escalation, Linux capabilities, seccomp, AppArmor, SELinux, sysctls và volumes.
- Viết Pod/Deployment thỏa Restricted cho workload Linux khi image thực sự hỗ trợ.
- Áp namespace labels cho `enforce`, `warn`, `audit` và pin version phù hợp.
- Dự đoán hành vi admission đối với Pod trực tiếp và controller-created Pods.
- Kiểm initContainers, ephemeralContainers và các cấu hình đa container.
- Phân tích cách áp dụng PSS trên Windows/Linux và các khác biệt theo policy version.
- Lập migration plan từ audit/warn sang enforce không gây outage ngoài dự kiến.
- Phân tích audit annotations, events và lỗi denied từ API server.
- Thiết kế exception/break-glass có thời hạn và bù đắp bằng các lớp bảo vệ khác.
- Thực hiện lab negative tests an toàn, readback và kiểm tra tác động rollout.

### 2.1. Điều kiện đạt

Bài làm được coi đạt khi người học có thể chỉ ra **policy level + mode + version** của namespace; nhận diện chính xác lý do Pod bị từ chối; sửa manifest mà không tắt toàn bộ kiểm soát; chứng minh một Pod hợp lệ và một Pod vi phạm được xử lý đúng; và nêu rõ các rủi ro mà PSS **không** giải quyết.

## 3. PSS, PSA và PodSecurityPolicy không giống nhau

| Khái niệm | Là gì? | Vai trò |
|---|---|---|
| **Pod Security Standards (PSS)** | Tập chuẩn cấu hình Pod với ba mức | Định nghĩa cấu hình nào được phép ở từng mức |
| **Pod Security Admission (PSA)** | Admission controller tích hợp của Kubernetes | Đánh giá Pod dựa vào PSS theo labels/config |
| **PodSecurityPolicy (PSP)** | API/cơ chế chính sách cũ, đã bị loại bỏ khỏi Kubernetes hiện đại | Không dùng để triển khai mới |
| **ValidatingAdmissionPolicy / webhook / policy engine** | Cơ chế mở rộng admission | Ràng buộc cụ thể hơn: image, workload, labels, owner, exception |
| **RBAC** | Phân quyền tài nguyên Kubernetes | Quyết định ai có thể tạo/sửa Pod, namespace, role, policy |
| **Runtime security** | Seccomp/LSM, telemetry, phát hiện hành vi | Giảm và phát hiện hành vi thực sau khi Pod chạy |

PSP đã bị loại bỏ khỏi Kubernetes từ phiên bản 1.25. Các cụm hiện đại thường sử dụng PSA cùng những policy engine khác khi cần tiêu chí linh hoạt hơn. Không copy lại một manifest PSP cũ rồi cho rằng nó được API server thực thi.

### 3.1. PSS là chuẩn, không phải Pod label

Không có một field đơn lẻ `securityStandard: restricted` bên trong PodSpec làm Pod tự an toàn. PSS mô tả **nhiều điều kiện** trên PodSpec. Cơ chế áp dụng có thể là PSA, validating policy/webhook hoặc policy engine hỗ trợ PSS.

### 3.2. PSA tập trung vào namespace

Trong cách cấu hình thông thường, mức PSS cho PSA được chọn bằng namespace labels (cho từng mode). Các exemptions được cấu hình ở admission controller theo cơ chế quản trị riêng, không phải nhãn user tự gán tùy tiện trên Pod.

### 3.3. Không phải “một bài kiểm tra duy nhất cho tất cả Kubernetes”

PSS có thay đổi theo Kubernetes version; operating system, runtime support và policy engine ảnh hưởng chi tiết. Vì vậy phải ghi lại **Kubernetes version**, **PSS policy version** và **mode** khi thiết kế/kiểm thử.

## 4. Ba mức Privileged, Baseline, Restricted: cùng hệ quy chiếu, khác mục tiêu

| Mức | Mục tiêu | Quyền được cho phép so với mức khác | Dành cho |
|---|---|---|---|
| **Privileged** | Không áp ràng buộc PSS | Có thể khai báo quyền rất cao nếu các cơ chế khác cho phép | System components cần host access đặc biệt; chỉ dùng có kiểm soát |
| **Baseline** | Chặn các cấu hình thường mở đường privilege escalation đã biết | Vẫn có thể cho root và một số cấu hình không đạt hardening nghiêm ngặt | Workload chuyển đổi ban đầu, tương thích rộng |
| **Restricted** | Theo các thực hành hardening Pod hiện hành | Bổ sung non-root, no privilege escalation, capability drop, seccomp và volume limits | Mặc định mục tiêu cho application workloads production |

### 4.1. Quan hệ mức độ

**Restricted ⊂ Baseline ⊂ Privileged** khi xét tập cấu hình được cho phép bởi PSS cùng policy version, có thể xem đây là mức siết chặt tăng dần. Cần phân biệt tên mức **Privileged** với field `securityContext.privileged: true`: chọn mức Privileged không có nghĩa mọi container tự động chạy privileged; chỉ là PSS không cấm cấu hình ấy.

### 4.2. Mức Privileged không phải môi trường được “miễn bảo mật”

Một namespace ở mức Privileged vẫn có thể bị kiểm soát bởi RBAC, admission webhooks, cloud IAM, image policy, NetworkPolicy, Linux/LSM và các hạn chế hạ tầng. Nhưng **PSS Privileged không ngăn Pod khai báo các trường đặc quyền**, nên không phù hợp làm mặc định cho ứng dụng.

### 4.3. Baseline là mức tối thiểu tương thích, không phải đích cuối cùng

Một Pod vượt Baseline có thể vẫn chạy root, không khai `allowPrivilegeEscalation: false` hoặc không drop tất cả Linux capabilities. Đó là lý do Baseline giúp giảm các cấu hình rõ ràng rủi ro nhưng không thay Restricted.

### 4.4. Restricted không chứng minh process không có lỗ hổng

Restricted kiểm cấu hình, không quét CVE, không xác thực người ký image, không biết logic của ứng dụng có injection hay không và không kiểm quyền business APIs. Restricted là một lớp trong defense-in-depth.

## 5. Mô hình đe dọa theo mức PSS

```mermaid
flowchart TD
    A["Pod manifest submitted"]
    B{"Effective PSS level?"}
    P["Privileged: no PSS restrictions"]
    L["Baseline: block known risky Pod settings"]
    R["Restricted: Baseline + strict hardening"]
    X["Other controls: RBAC, image trust, network, secrets, runtime"]
    A --> B
    B --> P
    B --> L
    B --> R
    P --> X
    L --> X
    R --> X
```

### 5.1. Các rủi ro PSS cố giảm

- Container đặc quyền có thể tiếp cận kernel/host resources vượt yêu cầu.
- Host namespaces làm suy yếu cách ly network/process/IPC.
- HostPath gắn filesystem node vào Pod.
- Linux capabilities mạnh, seccomp unconfined hoặc privilege escalation làm tăng phạm vi hành động process.
- Unsafely configured SELinux/AppArmor/sysctls/proc mount có thể giảm host isolation.
- Root process và volume types rộng làm tăng nguy cơ từ một RCE trong ứng dụng.

### 5.2. Các chủ thể cần bảo vệ

| Chủ thể | Tài nguyên rủi ro | Câu hỏi bảo mật |
|---|---|---|
| Application Pod | App data, Secret mounts, service tokens | Pod có quyền quá mức? |
| Kubelet/node | Host filesystem, kernel, other workloads | Có host namespace/hostPath/privileged? |
| Kubernetes API | PodSpec, secrets, RBAC | Ai được tạo/sửa Pod? |
| Cluster operator | CNI/CSI/monitoring/system components | Cần quyền đặc biệt đến mức nào? |
| Supply-chain publisher | Image registry/signature | Artifact có đúng nguồn đáng tin? |
| Tenant khác | Pods cùng node/namespace | Có đường vượt trust boundary? |

### 5.3. Không đánh đồng admission và isolation tuyệt đối

Một Pod thỏa Restricted vẫn chia sẻ kernel của node với các container khác (trừ khi dùng sandbox/runtime khác), vẫn có thể truy cập dịch vụ qua network theo policy và vẫn có thể đọc Secret được mount hợp lệ. PSS không biến container thành VM.

## 6. Nhóm kiểm soát cốt lõi theo ba mức

Bảng sau là **mô hình học tập**; danh sách trường/giá trị chính xác phải đối chiếu PSS của Kubernetes/PSS version đang dùng.

| Nhóm kiểm soát | Privileged | Baseline | Restricted |
|---|---|---|---|
| Host network/PID/IPC | PSS không chặn | Không cho dùng host namespaces | Giữ giới hạn Baseline |
| Privileged containers | PSS không chặn | Cấm `privileged: true` | Giữ giới hạn Baseline |
| HostPath volumes | PSS không chặn | Cấm trực tiếp | Giữ giới hạn Baseline + chỉ một số volume types |
| Host ports | PSS không chặn | Cấm hoặc chỉ allowlist theo engine; PSA tích hợp không có hostPort allowlist tùy ý | Giữ giới hạn Baseline |
| Linux capabilities | PSS không chặn | Chặn thêm capabilities ngoài tập cho phép | Bắt buộc drop `ALL`; chỉ cho add `NET_BIND_SERVICE` theo chính sách |
| Privilege escalation | PSS không chặn | Không luôn bắt buộc false | Bắt buộc `allowPrivilegeEscalation: false` với Linux |
| Running as non-root | PSS không chặn | Không bắt buộc | Bắt buộc non-root và không khai `runAsUser: 0` ở nơi áp dụng |
| Seccomp | PSS không chặn | Cấm `Unconfined` | Yêu cầu `RuntimeDefault` hoặc `Localhost` hợp lệ |
| AppArmor/SELinux | PSS không chặn | Không chấp nhận cấu hình ngoài tập an toàn | Kế thừa Baseline và điều kiện bổ sung theo version |
| Proc mount, sysctls | PSS không chặn | Hạn kiểu/giá trị nguy hiểm | Kế thừa Baseline |
| Volume types | PSS không chặn | Chặn hostPath | Restricted chỉ chấp nhận tập volume types cho phép |

### 6.1. Kiểm soát theo Pod và từng container

Nhiều điều kiện được áp dụng cho `spec.containers`, `spec.initContainers` và `spec.ephemeralContainers`. Một container ứng dụng đủ Restricted nhưng init container chạy privileged vẫn làm **toàn Pod** không đủ chuẩn.

### 6.2. Một vài field có thể không khai

PSS không đòi mọi field phải xuất hiện ở từng vị trí theo cùng cách: có thể dùng Pod-level `securityContext` thỏa quy tắc rồi container kế thừa, hoặc một số trường mặc định đã hợp lệ ở Baseline. Nhưng **đừng mặc định giá trị missing luôn hợp lệ** ở Restricted; đặc biệt non-root, seccomp và capability drop cần cấu hình rõ khi policy yêu cầu.

## 7. Baseline: host namespaces, privileged mode và host filesystem

### 7.1. Host namespaces

Các field `hostNetwork`, `hostPID`, `hostIPC` nếu bật có thể làm Pod chia sẻ không gian tên tương ứng với node. Baseline không chấp nhận các chế độ host namespace này.

```yaml
# MẪU THUỘC TÍNH TẠI POD LEVEL: hợp lệ về host namespace với Baseline/Restricted.
spec:
  hostNetwork: false
  hostPID: false
  hostIPC: false
```

Thường có thể bỏ các trường trên để dùng giá trị mặc định false. Việc set false chỉ giải quyết nhóm host namespaces, chưa đủ cho Restricted.

### 7.2. Privileged container

`securityContext.privileged: true` làm mất nhiều lớp cách ly container và có thể cấp quyền rất rộng lên host tùy runtime. Baseline và Restricted đều cấm.

```yaml
# Container securityContext không yêu cầu privileged.
securityContext:
  privileged: false
```

Giá trị false hoặc không khai thường thỏa kiểm soát này; Restricted vẫn yêu cầu thêm nhiều fields khác.

### 7.3. HostPath

Volume `hostPath` mount file/directory từ node vào container. Một mount `/var/run`, `/etc` hoặc `/` có thể làm lộ runtime socket, kubelet credentials hoặc host files. Baseline cấm hostPath **ở PodSpec**. Không hợp thức hóa hostPath bằng cách đổi `readOnly: true`; read-only mount vẫn có thể lộ thông tin nhạy cảm.

### 7.4. HostPort

`hostPort` công bố port container qua network node theo cách triển khai CNI/runtime. PSS Baseline có quy tắc hạn chế host ports; PSA tích hợp không cung cấp cấu hình allowlist hostPorts tùy ý như một policy engine. Thiết kế chung cho application Pods là **không khai hostPort**, dùng Service/Ingress/Gateway có authentication/network policy.

### 7.5. System components cần host privileges

CNI, CSI, kube-proxy, node-exporter hoặc host agents có thể có nhu cầu hostNetwork/hostPID/hostPath/privileged thật. Không đặt chúng chung namespace ứng dụng rồi chuyển cả namespace sang Privileged. Cần namespace/identity riêng, policy/exemption được review, runtime/node restrictions và audit.

## 8. Baseline: Linux capabilities và `procMount`

Linux capabilities chia quyền root truyền thống thành các đơn vị nhỏ, ví dụ `NET_BIND_SERVICE`. Tại Baseline, PSS giới hạn các capabilities có thể được **thêm vào**; không phải muốn add `SYS_ADMIN` hay `NET_ADMIN` là được.

### 8.1. Baseline không có nghĩa drop ALL

Một Pod Baseline có thể không đặt `capabilities.drop: ["ALL"]`. Vì vậy process có thể vẫn có default capabilities do runtime/security context cấp, trong phạm vi không vi phạm Baseline. Restricted siết thêm yêu cầu drop ALL và chỉ cho add `NET_BIND_SERVICE` theo điều kiện.

### 8.2. Ví dụ sai ở Baseline

```yaml
# VÍ DỤ MẪU VI PHẠM: không triển khai.
securityContext:
  capabilities:
    add:
      - SYS_ADMIN
```

`SYS_ADMIN` là capability rất mạnh, có thể mở rộng attack surface. Đừng chữa lỗi bằng cách chuyển namespace ứng dụng sang Privileged nếu chương trình chỉ cần một thao tác nhỏ; xem lại thiết kế application/runtime.

### 8.3. `procMount`

Tùy cách mount `/proc`, process có thể tiếp cận các thông tin/kernel interfaces khác nhau. Baseline yêu cầu giá trị `Default` hoặc cấu hình không khai theo version/policy; các chế độ unmasked không nên dùng cho application workloads.

### 8.4. Capability ở Pod vs container level

Capabilites thường nằm trong `containers[*].securityContext`. Với nhiều init/sidecar/ephemeral containers, phải đánh giá từng container. Đừng chỉ xem container đầu tiên khi làm policy review.

## 9. Baseline: seccomp, AppArmor, SELinux, sysctls

### 9.1. Seccomp tại Baseline

PSS Baseline không cho phép khai `seccompProfile.type: Unconfined` ở nơi policy áp dụng. Điều này **không nhất thiết yêu cầu** manifest phải khai `RuntimeDefault`; đó là yêu cầu của Restricted cho các trường hợp Linux tương ứng.

### 9.2. AppArmor

AppArmor có thể giới hạn filesystem/process behavior trên host hỗ trợ. PSS có quy tắc tránh explicit `Unconfined` và giới hạn cấu hình profile theo policy version. API field/annotation representation thay đổi giữa Kubernetes versions; chỉ dùng cấu hình phù hợp node support và tài liệu của cluster.

### 9.3. SELinux

PSS hạn SELinux user/role/type fields được phép; tập accepted types phụ thuộc policy version. Không tự đặt custom SELinux type hoặc chỉnh policy của node chỉ để một Pod qua admission nếu chưa có security review.

### 9.4. Sysctls

Một số sysctls là namespaced/safe theo policy version; các sysctls khác ảnh hưởng kernel/network host và không được Baseline cho phép. Không dùng `securityContext.sysctls` để yêu cầu các giá trị tùy ý; tham chiếu danh sách **allowed** của PSS/Kubernetes version thực tế.

### 9.5. Kernel/runtime compatibility

PSS đánh giá PodSpec, nhưng seccomp, AppArmor, SELinux còn cần kernel/runtime/node support. Một Pod vượt admission vẫn có thể fail lúc chạy nếu node không hỗ trợ profile `Localhost` hoặc policy tương ứng. Kiểm node image, OS, CRI và security profiles như một phần acceptance test.

## 10. Restricted bổ sung: non-root và privilege escalation

Restricted hướng tới giảm hậu quả khi một process ứng dụng bị RCE hoặc thư viện bị khai thác.

### 10.1. Non-root là yêu cầu cấu hình

Với Linux, Restricted yêu cầu chạy theo chế độ non-root (`runAsNonRoot: true`) tại Pod/container level theo quy tắc kế thừa và không khai `runAsUser: 0`. Ví dụ:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
```

`runAsUser: 10001` là lựa chọn mẫu, không phải UID chuẩn cho mọi image. Ứng dụng phải có file ownership, permissions và runtime assumptions tương thích.

### 10.2. Chỉ khai `runAsUser: 10001` có đủ không?

Không nhất thiết. Restricted kiểm `runAsNonRoot` và `runAsUser` theo điều kiện của PSS; một giá trị UID dương không tự thay mọi field. Cần kiểm spec hoàn chỉnh và policy version.

### 10.3. `allowPrivilegeEscalation: false`

Restricted yêu cầu field này cho Linux containers khi quy tắc áp dụng. Nó tương ứng với việc ngăn một số đường tăng đặc quyền (như setuid/setgid binary) qua `no_new_privs` trên Linux.

```yaml
securityContext:
  allowPrivilegeEscalation: false
```

Không hiểu nhầm là process không thể thực hiện bất kỳ thao tác có quyền nào: process vẫn có các permissions hợp pháp theo UID, group, capabilities, mounted credentials và network service identities.

### 10.4. Root trong image và root khi chạy

Image có thể dùng root trong build stage, nhưng Pod Restricted không được khởi chạy app process dưới UID 0 theo policy. Một image có `USER 0` hoặc yêu cầu ghi đường dẫn root-owned có thể cần xây lại/sửa ownership trước khi đáp ứng Restricted.

### 10.5. File writable và non-root

Một app có thể cần `emptyDir` cho cache hoặc PVC riêng; giới hạn UID/group/`fsGroup` và mount permissions thay vì chuyển cả container sang root. Cần test startup, probes, log writing và shutdown của workload.
## 11. Restricted bổ sung: drop capabilities và seccomp thực sự được khai báo

### 11.1. Bắt buộc drop `ALL` với Linux containers

Restricted yêu cầu các Linux containers drop tất cả capabilities và chỉ cho phép bổ sung `NET_BIND_SERVICE` nếu cần, theo policy version.

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
  allowPrivilegeEscalation: false
```

Một số services cần bind port thấp; trước khi add `NET_BIND_SERVICE`, cân nhắc chạy ứng dụng trên port không đặc quyền và để Kubernetes Service ánh xạ port bên ngoài.

### 11.2. Vì sao Baseline chấp nhận, Restricted từ chối?

Một container không khai `capabilities.drop` có thể qua Baseline nếu không thêm capability bị cấm. Nhưng Restricted yêu cầu rõ ràng việc drop `ALL`; đây là ví dụ giúp nhận biết “không làm điều nguy hiểm” khác “khai policy hardening đầy đủ”.

### 11.3. Seccomp ở Restricted

Một Linux Pod Restricted phải có seccomp profile hợp lệ như `RuntimeDefault` hoặc `Localhost` theo quy tắc kế thừa; không được khai `Unconfined` hoặc để thiếu ở các vị trí policy yêu cầu.

```yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
```

`Localhost` đòi profile phù hợp đã có trên node và được quản lý, không chỉ một chuỗi tên tự đặt. `RuntimeDefault` phụ thuộc default seccomp của runtime; cần theo dõi node/runtime versions và kiểm chức năng ứng dụng.

### 11.4. Container-level override có thể làm Pod vi phạm

Nếu Pod-level `securityContext.seccompProfile.type: RuntimeDefault` nhưng một init container khai `Unconfined`, Pod sẽ không thỏa Restricted. Kiểm ưu tiên cấu hình Pod/container và tất cả container kinds.

### 11.5. Các điều kiện Linux không áp theo cùng cách cho Windows

Một số quy tắc như Linux capabilities, `allowPrivilegeEscalation`, seccomp và runAsNonRoot không được áp giống nhau với Windows Pods khi policy version biết `spec.os.name`. Không mang nguyên một mẫu Linux vào Windows Pod và kết luận nó an toàn; dùng chính sách Windows + HostProcess controls thích hợp.

## 12. Restricted giới hạn volume types và tại sao PVC vẫn cần review

Restricted chỉ cho phép tập loại volumes được xác định trong PSS, thường gồm:

- `configMap`
- `csi`
- `downwardAPI`
- `emptyDir`
- `ephemeral`
- `persistentVolumeClaim`
- `projected`
- `secret`

**HostPath trực tiếp không nằm trong tập được phép.** Danh sách kiểm chính thức theo version được chọn.

### 12.1. CSI/PVC vẫn có thể mở đường tới dữ liệu nhạy cảm

PSS đánh giá `PodSpec`, không bảo đảm backend PVC/CSI driver chỉ cấp dữ liệu vô hại. Một volume PVC hợp lệ về loại vẫn có thể chứa application data nhạy cảm hoặc được back bởi storage có cấu hình yếu. Cần StorageClass policies, access modes, filesystem permissions và audit riêng.

### 12.2. Secret volume được phép không có nghĩa secret an toàn

`secret` là volume type hợp lệ ở Restricted, nhưng Pod vẫn có thể mount thông tin xác thực. PSS không kiểm ServiceAccount RBAC, ai được sử dụng Secret nào hay secret manager lifecycle. Dùng admission/RBAC/secret isolation cho các kiểm soát đó.

### 12.3. `emptyDir` và writable paths

Một root filesystem read-only vẫn có thể có `emptyDir` writable. Đây là cách hợp lý cấp scratch space cho ứng dụng non-root nếu permission đúng. Tuy nhiên **readOnlyRootFilesystem không phải yêu cầu bắt buộc của PSS Restricted**; đừng đưa nó vào danh sách bắt buộc khi giải thích PSS, dù là hardening hữu ích.

### 12.4. HostPath gián tiếp qua storage layer

Một Pod dùng PVC có thể được hỗ trợ bởi cấu hình PV/CSI với hệ quả host access tùy backend. PSS Restricted không tự kiểm mọi thông số PV/StorageClass hoặc policy của CSI controller. Ranh giới storage phải được quản trị riêng.

## 13. Init containers, sidecars và ephemeral containers phải tuân thủ cùng chuẩn

Một Pod không chỉ có `containers` thường. Một manifest có thể gồm:

- `initContainers` để setup/migrate dữ liệu;
- Sidecars (một số được biểu diễn bằng init containers có restart policy phù hợp, tùy Kubernetes version);
- `containers` chạy ứng dụng;
- `ephemeralContainers` được thêm khi debug.

### 13.1. Những tình huống dễ bỏ sót

| Thành phần | Vi phạm thường gặp | Cách sửa |
|---|---|---|
| Main app | `runAsUser: 0` | Chuyển image/runtime sang non-root |
| Init container | Chạy root để `chown` volume | Dùng FS permissions/`fsGroup`/init job có kiểm soát |
| Sidecar proxy | Thiếu `capabilities.drop: ["ALL"]` | Set securityContext riêng |
| Log shipper | Muốn mount `/var/log` hostPath | Dùng node agent/collection architecture riêng |
| Ephemeral debugger | Mặc định image chạy root | Approved debug image/profile non-root |
| CNI/CSI daemon | Dùng hostNetwork/privileged | Tách platform/system namespace, exception quản trị |
| Job migration | Localhost seccomp không có trên node | Chọn RuntimeDefault hoặc provision profile |

### 13.2. Không nới cả namespace vì một init container

Nếu init container cần root để sửa ownership khi start, tìm biện pháp bền vững: build image với đúng ownership, định cấu hình `fsGroup` khi khả thi, sửa PVC ownership qua admin migration có kiểm soát, hoặc dùng một workload vận hành riêng được phê duyệt. Nới Privileged cho mọi ứng dụng thường là quyết định quá mức.

### 13.3. Debug ephemeral container có thể bị PSA từ chối

Thêm `ephemeralContainers` là thao tác update Pod thông qua subresource và có thể bị admission kiểm theo PSS. Debug profile chạy root/privileged trên namespace Restricted có thể fail, dù Pod ban đầu đang chạy bình thường.

### 13.4. Không giả định ephemeral container có thể xóa khỏi Pod spec ngay

Ephemeral container có đặc tính lifecycle khác container thường. Nếu cần một phiên debug được đặc quyền, dùng sandbox/copy Pod hoặc quy trình incident approved; không tắt enforcement trên namespace production chỉ để chạy một công cụ chẩn đoán.

## 14. Linux và Windows Pods: policy phải hiểu hệ điều hành

PSS có sự khác biệt giữa Linux và Windows. Một số trường như Linux seccomp, Linux capabilities và privilege escalation không có cùng semantics trên Windows. Các policy version hiện đại có thể dựa `spec.os.name` để chỉ áp các kiểm soát Linux lên Linux Pods.

### 14.1. Ví dụ PodSpec OS rõ ràng

```yaml
spec:
  os:
    name: linux
```

Đây là fragment minh họa, không phải manifest đầy đủ. Không sửa `spec.os.name` sang `windows` để lách Linux checks rồi kỳ vọng Linux container sẽ chạy: kubelet/container runtime và admission còn có các điều kiện tương thích OS.

### 14.2. Windows HostProcess

Windows HostProcess containers có khả năng tương tác ở mức host. PSS có quy tắc hạn chế host process tùy policy version. Khi sử dụng Windows workloads, cần review cả host isolation, Windows identity, group/service accounts, runtime và node security policies.

### 14.3. Cross-platform policy version

Với cluster có Linux và Windows nodes, đừng dùng một Linux YAML checklist làm tiêu chí duy nhất. Ghi Kubernetes/PSS version và áp manifest/test tách theo OS, nhất là khi một phiên bản policy bổ sung quy tắc mới.

## 15. Mẫu Pod Linux thỏa Restricted cho ứng dụng đơn giản

Dưới đây là một manifest có các điều kiện cốt lõi mà Restricted thường yêu cầu. Nó **không chứng minh ứng dụng đã an toàn toàn diện**: image, runtime, secrets, network và API identity cần kiểm riêng.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: restricted-demo
  namespace: training-pss
  labels:
    app: restricted-demo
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
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
        privileged: false
        readOnlyRootFilesystem: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

### 15.1. Điều gì là PSS, điều gì là hardening bổ sung?

- `runAsNonRoot`, `runAsUser != 0`, `allowPrivilegeEscalation: false`, `drop: ALL` và seccomp hợp lệ là những phần đặc biệt quan trọng với Restricted.
- `readOnlyRootFilesystem: true` là **hardening bổ sung**, không phải điều kiện bắt buộc của PSS Restricted.
- `automountServiceAccountToken: false` là **bảo vệ credential/API identity**, không phải điều kiện PSS Restricted.
- `resources.requests/limits` giúp quản lý tài nguyên/DoS nhưng **không phải** PSS Restricted.
- Việc dùng một image được ghim bằng **digest** sẽ tốt hơn tag cho production; hình thức `pause:3.10` chỉ nhằm có ví dụ dễ đọc trong lab, không phải recommendation release image.
- Image `pause` phục vụ kiểm policy, không phải app doanh nghiệp. Hành vi startup và availability phụ thuộc cluster có truy cập registry hay cached image.

### 15.2. Khi app image không hỗ trợ non-root

Không bỏ `runAsNonRoot` để ép Pod qua admission. Sửa Dockerfile/image ownership/runtime paths, chạy pipeline scan, test functions và chỉ sau đó deploy. Một số images chứa setuid hoặc startup scripts giả định UID 0; cần xem lại thiết kế.

### 15.3. Đừng ghi thêm quyền “dự phòng”

Không khai `hostNetwork`, `hostPID`, `hostIPC`, `privileged`, `hostPath`, `NET_ADMIN` hoặc `SYS_ADMIN` nếu ứng dụng không có yêu cầu và phê duyệt. Càng ít capability, càng nhỏ blast radius khi RCE xảy ra.

## 16. Deployment Restricted: securityContext nằm đúng vị trí

Khi đưa hardening vào Deployment, securityContext áp ở **Pod template** thay vì metadata Deployment cấp trên.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: training-pss
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/approved/payments@sha256:<verified-image-digest>
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          volumeMounts:
            - name: scratch
              mountPath: /tmp
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
      volumes:
        - name: scratch
          emptyDir: {}
```

Digest placeholder phải được thay bằng digest thật đã kiểm signature/provenance; image phải hỗ trợ UID 10001, port 8080, no privilege escalation và writable `/tmp`. Không apply nguyên mẫu vào production. `emptyDir` được Restricted cho phép; cần giới hạn dung lượng và bảo mật nội dung theo policy.

### 16.1. Pod template không giống Deployment object

PSA `enforce` áp dụng trực tiếp khi Pod được tạo, còn việc tạo/sửa Deployment/ReplicaSet được xử lý khác (xem mục về controller admission). Vì vậy Deployment resource có thể tồn tại nhưng Pods bị controller tạo sau đó bị deny. Phải kiểm `Deployment.status`, ReplicaSet events và Pods, không dừng ở thông báo “kubectl apply succeeded”.

### 16.2. Sidecar phải đáp ứng từng container

Thêm sidecar rồi quên `allowPrivilegeEscalation: false` hoặc `drop ALL` là lỗi phổ biến. Dù main container đã thỏa, Pod có thể fail Restricted. Kiểm mọi `containers[]`, `initContainers[]` và ephemeral updates.

## 17. Namespace labels chọn mode và level cho PSA

PSA dùng labels theo mẫu:

```text
pod-security.kubernetes.io/enforce: restricted
pod-security.kubernetes.io/warn: restricted
pod-security.kubernetes.io/audit: restricted
pod-security.kubernetes.io/enforce-version: v1.34
pod-security.kubernetes.io/warn-version: v1.34
pod-security.kubernetes.io/audit-version: v1.34
```

Đây là ví dụ **pin policy version v1.34** để minh họa. Chỉ dùng khi API server hỗ trợ version đó; trong thực tế chọn phiên bản PSS tương thích với cụm, có migration/test plan. Giá trị `latest` có thể hữu ích trong lab nhưng thay đổi theo Kubernetes upgrade.

### 17.1. Ý nghĩa các labels

- `enforce`: từ chối thao tác tạo/sửa Pod vi phạm ở các điểm áp dụng.
- `warn`: gửi cảnh báo hướng về client/user cho các request được kiểm, giúp thấy vi phạm mà không tự block.
- `audit`: thêm audit annotations/records khi vi phạm theo policy và audit pipeline được cấu hình.
- `*-version`: chỉ định phiên bản của PSS được dùng cho mode tương ứng.

### 17.2. Ba mode có thể ở các mức khác nhau

Ví dụ trong migration: `enforce=baseline`, `warn=restricted`, `audit=restricted`. Workload không đáp ứng Restricted có thể còn được tạo nếu đạt Baseline, nhưng nhóm vận hành sẽ nhận warnings/audit data để remediation trước khi siết enforcement.

### 17.3. Đặt labels trực tiếp lên Namespace

```bash
# CHỈ thực hiện trên namespace lab đã tạo và được phép sửa.
kubectl label namespace training-pss \
  pod-security.kubernetes.io/enforce=baseline \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted \
  --overwrite
```

Lệnh minh họa dùng `latest` nếu không pin version tường minh; không áp vào `kube-system` hoặc namespace production. Nếu namespace chưa tồn tại, phải được tạo theo quy trình riêng; thay đổi label có thể tạo warning về Pods hiện hữu.

### 17.4. Không nhầm namespace labels với Pod labels

Đặt `pod-security.kubernetes.io/enforce=restricted` trên **Pod** không cấu hình PSA cho toàn namespace. PSA dùng các labels phù hợp ở **Namespace**; kiểm metadata của Namespace và admission configuration thực tế.

## 18. Enforce, Warn và Audit: ba đầu ra, ba mục đích

| Mode | Phản ứng khi Pod vi phạm | Dữ liệu phản hồi | Dùng cho |
|---|---|---|---|
| `enforce` | Từ chối request Pod vi phạm ở điểm áp dụng | API error/Forbidden với nội dung lý do | Ngăn cấu hình rủi ro xuất hiện |
| `warn` | Không tự deny chỉ vì warn | Warning response ở client hỗ trợ | Phản hồi sớm cho developer/operator |
| `audit` | Không tự deny chỉ vì audit | Audit annotations/events trong backend | Quan sát fleet và migration readiness |

### 18.1. Một request có thể có nhiều kết quả

Với `enforce=baseline` và `warn=restricted`, một Pod đạt Baseline nhưng fail Restricted có thể được tạo, kèm warning. Nếu Pod fail Baseline, enforce từ chối. Không dùng việc có warning làm bằng chứng Pod đã bị block.

### 18.2. Audit cần pipeline thật

Đặt `audit=restricted` không tự tạo dashboard hoặc bảo đảm log được giữ vô hạn. Cần audit policy/backend, storage, retention, quyền đọc và detector. Audit annotations chỉ hữu ích nếu hệ thống thu thập và giám sát chúng.

### 18.3. Warning có thể bị bỏ qua

Warnings hiển thị ở client phù hợp nhưng không phải hard gate. Build pipeline nên có static/admission testing và tiêu chí chặn theo stage. Đừng chuyển sang `enforce=restricted` trước khi đã kiểm dependencies và cập nhật manifests.

### 18.4. Ba mode là ba phép đánh giá độc lập

Mỗi mode có thể chỉ mức PSS và version khác. Release review phải ghi cả ba, không chỉ một nhãn `security=restricted` tùy ý.

## 19. PSA với Pod, Deployment và controllers: điểm dễ hiểu sai

### 19.1. Pod trực tiếp

Khi tạo/sửa Pod, PSA đánh giá PSS theo policy tương ứng; ở mode `enforce`, Pod không đáp ứng yêu cầu bị từ chối tại admission. Cần lưu ý update một số trường của Pod có thể chịu quy tắc riêng để không làm gián đoạn tài nguyên cũ không cần thiết; không suy mọi update đều được xử lý như một Pod create mới.

### 19.2. Deployment và controller Pod templates

PSA tích hợp thường áp `warn/audit` khi create/update workload controller như Deployment/DaemonSet/StatefulSet/Job templates, còn **`enforce` không nhất thiết block ngay object controller**. Controller về sau tạo Pods; đến lúc đó Pod create có thể bị deny.

Hệ quả quan trọng: `kubectl apply -f deployment.yaml` thành công **không** chứng minh replicas Running. Hãy xem Deployment rollout, ReplicaSet events và admission deny logs.

### 19.3. Existing Pods không tự bị xóa

Thay namespace từ Baseline lên Restricted không tự evict mọi Pod cũ chỉ vì chúng không đạt chuẩn. Nhưng khi Pod mới được tạo sau scale-out, reschedule, rollout hoặc node loss, enforce Restricted có thể block.

### 19.4. Controller reconciliation và availability

Một Deployment đã có Pods chạy từ trước có thể trông khỏe dù template hiện tại vi phạm. Khi sửa replica count hoặc rolling update, Pods mới bị deny làm rollout bị treo. Trước khi siết mode, test toàn bộ Pod templates và các init/ephemeral containers liên quan.

### 19.5. Server-side dry-run có ích nhưng không phải sản xuất

`kubectl apply --dry-run=server` đưa request qua nhiều phần admission nếu cấu hình hỗ trợ; nó giúp phát hiện một số errors mà không persist resource. Tuy nhiên cần test **Pod creation thực** trong namespace lab vì controller templates, webhook behavior, RBAC và image pull/runtime có thể khác.

## 20. Pin phiên bản PSS và tránh policy drift

PSS có thể bổ sung/đổi các hạn chế theo thời gian khi Kubernetes phát triển. Với `*-version=latest`, một cluster upgrade có thể thay semantics admission.

### 20.1. Hai chiến lược

| Chiến lược | Lợi ích | Chi phí/rủi ro |
|---|---|---|
| `latest` | Nhận cập nhật policy khi nâng Kubernetes | Có thể phát sinh warnings/denials sau upgrade |
| Pin `v1.N` | Policy behavior ổn định trong lúc migration | Phải chủ động test và cập nhật khi nâng version |

### 20.2. Ví dụ pin version trong lab

```bash
# CHỈ trên cluster hỗ trợ policy version v1.34, không dùng nếu chưa xác minh.
kubectl label namespace training-pss \
  pod-security.kubernetes.io/enforce-version=v1.34 \
  pod-security.kubernetes.io/warn-version=v1.34 \
  pod-security.kubernetes.io/audit-version=v1.34 \
  --overwrite
```

Đây chỉ là version minh họa, không phải lời khuyên mọi cluster dùng v1.34 vĩnh viễn. Kiểm version policy được API server hỗ trợ và lịch nâng cấp, audit/warn results theo target release.

### 20.3. Đừng pin không thời hạn

Pin quá cũ có thể bỏ qua cải tiến bảo mật của PSS mới. Dùng version pin để giảm thay đổi ngoài ý muốn, nhưng có owner và deadline nâng policy, không giữ sự yếu kém mãi mãi.

### 20.4. Ghi metadata release

Audit nên lưu: cluster version, mode levels, mode versions, namespace labels, workload/image digest, test evidence, exemptions và người phê duyệt. Nếu sau nâng cấp Pod bị deny, thông tin này giúp xác định thay đổi policy thay vì đoán image bị lỗi.

## 21. Migration từ Baseline sang Restricted theo giai đoạn

Đối với một tổ chức chưa áp Restricted, nên chuyển theo từng namespace, service tier và rollout window.

```mermaid
flowchart TD
    I["Inventory namespaces, workloads and current risks"]
    B["Enforce Baseline"]
    O["Warn+Audit Restricted, version pinned"]
    F["Fix images, init, sidecars, volumes, seccomp"]
    T["Test direct Pods and controller-created Pods"]
    G{"All required workloads pass? "}
    W["Owner exception or remediation ticket"]
    R["Enforce Restricted in target namespace"]
    M["Monitor rollouts, new nodes, debug flows"]
    I --> B --> O --> F --> T --> G
    G -->|"No"| W --> F
    G -->|"Yes"| R --> M
```

### 21.1. Giai đoạn 0 — Inventory

- Liệt kê namespaces, owner, cluster version và PSA labels/config.
- Liệt kê Deployments, StatefulSets, DaemonSets, Jobs/CronJobs và các Pod trực tiếp.
- Xác định init/sidecar/ephemeral debug requirements.
- Tìm hostNetwork, hostPID, hostIPC, hostPath, privileged, extra capabilities, sysctls.
- Kiểm Linux/Windows workloads, CNI/CSI/host agents.
- Phân loại images cần rebuild để non-root và writable paths.

### 21.2. Giai đoạn 1 — Baseline + quan sát Restricted

Bật `enforce=baseline` cho namespaces tương thích, `warn=restricted` và `audit=restricted`. Tránh đổi hàng loạt namespaces thiếu kiểm thử. Thu thập violations, assign owners và phân biệt critical workload với các tools debug.

### 21.3. Giai đoạn 2 — Remediation

Sửa manifests, Dockerfiles/image ownership, volumes, securityContext, sidecar charts, Helm templates, GitOps sources. Không bỏ probes, logs hoặc init tasks chỉ để pod “trông hợp lệ”. Test chức năng và quyền truy cập thật.

### 21.4. Giai đoạn 3 — Enforce có bảo vệ availability

- Preflight tất cả Pod templates và direct Pods.
- Test canary/rolling update trong namespace lab và staging.
- Đảm bảo image pull credentials, nodes/runtime và storage profiles hoạt động.
- Đặt rollback owner/window và runbook.
- Chuyển `enforce=restricted` khi chất lượng evidence đạt.
- Kiểm rollout/new Pod creation, audit deny, workload SLO và node replacement.

### 21.5. Giai đoạn 4 — Duy trì

Theo dõi violations sau mỗi thay đổi chart, image, Kubernetes version hoặc operator release. Re-test ephemeral debug flows, break-glass workflows và DR workloads; không coi một lần `kubectl apply` PASS là đủ.
## 22. Exemptions: trường hợp cần vượt PSS phải có biên giới rõ

PSA hỗ trợ exemptions trong **cấu hình admission của cluster**, chẳng hạn theo username, namespace hoặc RuntimeClass tùy API version/configuration. Đây là cơ chế đặc biệt cần quyền quản trị cluster, khác với việc đặt namespace label `enforce=privileged`.

### 22.1. Vì sao ngoại lệ nguy hiểm?

Một exemption rộng theo namespace hoặc identity có thể khiến nhiều workloads không được kiểm PSS, kể cả khi chúng không thực sự cần host access. Nếu external admission/monitoring không bù đắp, attacker có thể chọn đúng namespace/identity để tạo privileged Pod.

### 22.2. Quy trình ngoại lệ có quản trị

1. Chứng minh yêu cầu kỹ thuật cụ thể: CNI, CSI, node diagnostics hoặc một system daemon.
2. Chỉ định owner và asset/namespace/identity được ảnh hưởng.
3. Xác định điều kiện truy cập: loại Pod, image digest/signer, node pool, RuntimeClass, role.
4. Review host namespaces, volumes, capabilities và secrets có thể tiếp cận.
5. Dùng cấu hình exemption hẹp nhất; nếu có thể tách system namespace/node pool.
6. Áp logging, admission bổ sung, runtime telemetry và ticket với thời hạn review.
7. Revalidate sau mỗi cluster upgrade/operator release.
8. Thu hồi exemption khi không còn nhu cầu.

### 22.3. Không phải mọi ngoại lệ đều là `enforce=privileged`

Namespace label Privileged có thể cho phép toàn bộ Pods trong namespace vượt qua ràng buộc PSS. Cluster exemptions có semantics khác; chọn cách nào phải hiểu blast radius. Không cho development team tự đổi label namespace production hoặc tự cấu hình exemption.

### 22.4. Break-glass để debug

Một Pod debug privileged có thể cần trong incident nghiêm trọng. Kế hoạch nên có namespace/node pool chẩn đoán riêng, JIT permission, short session, identity cá nhân, audit và cleanup. Không hạ toàn namespace ứng dụng xuống Privileged trong nhiều giờ chỉ để dùng một công cụ debug.

## 23. RBAC và quyền đổi namespace labels: đường nâng quyền ngoài PodSpec

PSA namespace labels chỉ an toàn khi actor không được tùy ý đổi chúng.

### 23.1. Hành động cần hạn

- `update/patch namespaces`: có thể đổi `pod-security.kubernetes.io/enforce`.
- `create pods`/`update workload controllers`: có thể đặt PodSpec vi phạm nếu namespace enforcement yếu.
- `update/patch pods/ephemeralcontainers`: có thể thêm debug container.
- `impersonate`: dùng identity có quyền rộng hơn nếu bị cấp sai.
- `create/update rolebindings` hoặc cluster bindings: có thể làm rộng access.
- Node/SSH/runtime socket access: có thể vượt qua đường admission của API server.

### 23.2. Không cấp namespace patch bừa bãi

Nếu một developer có quyền `patch namespaces`, họ có thể chuyển `enforce=restricted` thành `privileged`, tạo Pod rồi khôi phục nhãn. Giới hạn quyền sửa Namespace cho platform admins/GitOps controller bảo vệ và audit mọi label changes. Cũng nên dùng policy engine bảo vệ nhãn khỏi unauthorized modifications nếu có.

### 23.3. RBAC không tự kiểm Pod securityContext

Một user có `create pods` có thể gửi cấu hình bất kỳ; PSA/admission quyết định spec nào được nhận. Ngược lại, PSA không xác minh user có quyền đọc Secret qua API hay tạo RoleBinding. Hai lớp độc lập và phải phối hợp.

### 23.4. ServiceAccount, imagePullSecrets và volume secrets

Restricted vẫn cho phép `secret` volume type, và không tự cấm `automountServiceAccountToken` hay giới hạn registry pull credential scopes. Người có quyền tạo Pod trong namespace có thể có đường gián tiếp mount Secret theo permissions/admission. Hạn SA usage, Secret references và application identity riêng.

## 24. PSS/PSA không bao phủ những kiểm soát nào?

| Kiểm soát | PSS/PSA tự đảm bảo? | Cần bổ sung |
|---|---|---|
| Image signed by approved identity | Không | Sigstore/Cosign, provenance admission |
| SBOM/CVE policy | Không | Scanner, attestation, remediation gates |
| Private registry allowlist và pull rights | Không | ImagePolicy, registry IAM/credential provider |
| Network egress/ingress | Không | NetworkPolicy, CNI enforcement, service auth |
| ServiceAccount RBAC | Không | Least privilege, token audience và rotate |
| Secrets readable/mountable | Không kiểm ownership/ACL | Secrets RBAC, admission, KMS |
| `readOnlyRootFilesystem` | Không bắt buộc ở Restricted | Hardening baseline riêng |
| CPU/memory limits | Không phải PSS | ResourceQuota, LimitRange, QoS review |
| Image digest pinning | Không | Release/admission policy |
| Runtime exploit detection | Không | eBPF/audit/process/network telemetry |
| Host kernel vulnerabilities | Không | Node patching, kernel security, isolation |
| External storage/PVC backend policy | Không | CSI/PV controls, access modes, encryption |
| Node admin/runtime socket | Không toàn diện | IAM/SSH/JIT/node isolation |
| Supply-chain CI/workflow trust | Không | Protected pipelines and provenance |
| Authorization đến database/API | Không | Workload identity và application authorization |

### 24.1. Cấu hình Restricted vẫn có thể cho phép traffic rộng

PSS không chặn Pod gửi traffic tới database, metadata endpoint hoặc internet. NetworkPolicy/CNI egress, TLS và API auth phải được cấu hình độc lập.

### 24.2. Một Secret volume hợp lệ vẫn chứa credentials

PSS Restricted coi `secret` là volume type được phép. Nó không giải quyết lộ data nếu application hoặc process attacker có quyền đọc file mount. Dùng Secret scoping, projected tokens, workload identity và audit.

### 24.3. Resource limits không phải Restricted

Không viết policy “PSS Restricted = resource limits required”. Có thể kết hợp LimitRange/ResourceQuota hoặc admission rules bổ sung, nhưng phân biệt chúng để debug đúng nguồn denial.

## 25. Tích hợp PSS vào CI/CD và GitOps

Mục tiêu là phát hiện manifest vi phạm **trước** khi Kubernetes production API server từ chối một Pod.

### 25.1. Các điểm kiểm

1. Lint Kubernetes schema/Helm charts/Kustomize rendering.
2. Chạy policy-as-code PSS profile tương ứng namespace và version.
3. Quét toàn bộ Pod templates: Deployments, StatefulSets, DaemonSets, Jobs/CronJobs.
4. Kiểm init/sidecar/debug container security contexts.
5. Chạy integration test với server-side dry-run trên test namespace.
6. Chạy canary rollout rồi xác minh Pods created/Ready, không chỉ controller applied.
7. Kiểm image identity, registry, SBOM, vulnerability policy và secrets separately.
8. Lưu evidence policy version, git commit, image digest, findings và owner.

### 25.2. Render Helm/Kustomize trước khi kiểm

Manifest gốc trong repository có thể chứa templates, defaults từ chart dependencies hoặc overlays; chính **rendered PodSpec** mới là đối tượng admission. Một chart có thể thêm init container hoặc securityContext khác khi deploy production values.

### 25.3. GitOps controller không mặc nhiên thay PSA

GitOps áp desired manifests và giám sát drift. Nó không tự tạo policy chống `privileged`/`hostPath` nếu không có admission/policy enforcement. Ngược lại, PSA có thể block Pods khiến GitOps reported sync status cần điều tra.

### 25.4. Chặn thay đổi namespace label

GitOps repo chứa Namespace manifests/labels có ảnh hưởng lớn. Protected branches, code review, approvals và audit cluster events cho mọi thay đổi `pod-security.kubernetes.io/*`. Không cho một PR ứng dụng được chuyển `enforce=restricted` thành `privileged`.

## 26. Các chế độ admission và lifecycle khi có lỗi

### 26.1. Pod bị deny

Khi `enforce` từ chối Pod, API server thường trả error mô tả vi phạm như `host namespaces`, `privileged`, `allowPrivilegeEscalation`, `capabilities` hoặc `seccompProfile` theo policy version. Đây là lỗi của **Pod security configuration**, không phải image pull hoặc readiness probe.

### 26.2. Controller được tạo nhưng Pods không xuất hiện

Nếu Deployment apply thành công nhưng ReplicaSet tạo Pod bị deny, có thể thấy `FailedCreate` events và replicas thiếu. Vì vậy lệnh `kubectl apply` exit 0 **chưa đủ**; cần `kubectl rollout status` và xem events của controller.

### 26.3. Pod tồn tại nhưng `CrashLoopBackOff`

Đây thường là lỗi runtime/app, không hẳn PSA. Sau khi sửa `runAsUser` sang non-root, process có thể không ghi file cache hoặc bind port thấp được. Phải xem logs/events/filesystem permissions và sửa image/config; không nới mode không cần thiết.

### 26.4. Pod `ImagePullBackOff`

PSS không kiểm registry credentials. Nếu image pull lỗi, kiểm `imagePullSecrets`, CA, repo, image digest, token và network. Đừng sửa bằng cách bật privileged hoặc bỏ seccomp.

### 26.5. Node không hỗ trợ profile seccomp

Một Pod có thể qua admission nhưng không chạy được nếu `Localhost` seccomp profile thiếu trên node. Giải bằng provision/rollout profiles hoặc dùng `RuntimeDefault` tương thích, kiểm node/runtime images.

### 26.6. Existing Pods và delayed failures

Một namespace siết policy có thể không ảnh hưởng Pods đang chạy ngay lập tức. Nhưng rolling updates, autoscaling, node replacement hoặc restart có thể bắt đầu tạo Pods mới bị deny. Theo dõi sớm và có rollback plan, không đợi outage rồi nới policy vô điều kiện.

## 27. Kiểm chứng namespace labels và PodSpec bằng lệnh chỉ đọc

Các lệnh dưới đây đọc metadata của namespace lab, **không đọc secrets**:

```bash
kubectl get namespace training-pss \
  --show-labels

kubectl get namespace training-pss \
  -o jsonpath='{.metadata.labels.pod-security\.kubernetes\.io/enforce}{"\n"}'
```

Với nhiều dấu chấm/gạch chéo trong label key, cú pháp JSONPath escape có thể khó đọc; có thể dùng `--show-labels` hoặc query tới `metadata.labels` trong công cụ đã kiểm. Không lấy output trống từ một chuỗi JSONPath sai để kết luận chưa có policy.

### 27.1. Quan sát controllers và Pods

```bash
kubectl -n training-pss get deployments,replicasets,pods

kubectl -n training-pss get events \
  --sort-by=.metadata.creationTimestamp

kubectl -n training-pss describe deployment payments-api
```

Một command `describe` có thể chứa annotations/events nhạy cảm tùy tổ chức; rà soát trước khi gửi output lên ticket/chat. Không in `Secret.data` hoặc projected tokens.

### 27.2. Ghi snapshot policy trước khi rollout

```bash
# Read-only: xem namespace labels liên quan ở mức tổng quan.
kubectl get namespaces \
  -L pod-security.kubernetes.io/enforce \
  -L pod-security.kubernetes.io/warn \
  -L pod-security.kubernetes.io/audit
```

Chỉ vận hành trên cluster có quyền đọc tương ứng. Một số managed clusters dùng defaults/exemptions từ admission configuration; namespace labels không nói hết toàn bộ effective configuration.

## 28. Phân tích lỗi từng lớp: authorization, admission, scheduling, runtime

```mermaid
flowchart TD
    Req["kubectl / controller asks for Pod"]
    Auth{"RBAC authorization allows request?"}
    PSA{"PSA and other admission checks pass?"}
    Store["Pod persisted in API"]
    Sched{"Scheduler can place Pod?"}
    Pull{"Runtime can pull image?"}
    Run{"Container starts and stays healthy?"}
    OK["Ready / continue monitoring"]
    Deny["Forbidden / policy violations"]
    Pause["Pending / Unschedulable"]
    Image["ErrImagePull / ImagePullBackOff"]
    Crash["CreateContainerError / CrashLoopBackOff"]
    Req --> Auth
    Auth -->|"No"| Deny
    Auth -->|"Yes"| PSA
    PSA -->|"No"| Deny
    PSA -->|"Yes"| Store --> Sched
    Sched -->|"No"| Pause
    Sched -->|"Yes"| Pull
    Pull -->|"No"| Image
    Pull -->|"Yes"| Run
    Run -->|"No"| Crash
    Run -->|"Yes"| OK
```

### 28.1. Debug theo thứ tự tránh bypass

1. `Forbidden` từ RBAC? Kiểm user/role/bindings.
2. `violates PodSecurity restricted`? Kiểm namespace modes/version và fields được nêu.
3. Scheduler Pending? Kiểm node selectors, taints, resource capacity, storage.
4. Image pull fail? Kiểm registry auth/network/digest, không đụng PSS.
5. Runtime startup fail? Kiểm UID/ownership, seccomp/LSM, writable paths, capabilities.
6. App health fail? Kiểm configuration/probes/dependencies.
7. Sửa đúng lớp, không hạ namespace về Privileged để “thử cho nhanh”.

### 28.2. Một request có thể bị nhiều admission kiểm

PSA chỉ là một phần admission chain; một validating policy/image policy webhook có thể từ chối Pod ngay cả khi nó thỏa PSS. Đọc nguồn error message và policy audit ID; không quy mọi denial cho PSA.

## 29. Policy drift khi thay phiên bản Kubernetes hoặc chart

### 29.1. Các nguồn drift

- Nâng Kubernetes làm thay đổi semantics của `latest` PSS.
- Container runtime cập nhật seccomp defaults hoặc AppArmor profiles.
- Chart dependency thêm init container chạy root.
- Operator upgrade bật hostNetwork/hostPath.
- Image mới thay `USER` hoặc file ownership.
- Một thay đổi Namespace label từ Baseline sang Restricted.
- Admission webhook thay allowed values.
- Windows/Linux scheduling làm khác field compatibility.

### 29.2. Cách kiểm soát

- Ghim PSS version cho giai đoạn migration có owner/deadline.
- Chạy test matrix với API server target version.
- Có audit/warn signals trước enforce.
- Đưa rendered manifests và policy tests vào CI.
- Kiểm workloads thực, không chỉ Helm templates.
- Lưu old/new policy versions, exception identities, image digests và rollout outcomes.

### 29.3. Hồi quy an ninh sau update

Nếu app không qua Restricted vì chart thêm `NET_ADMIN`, không đơn giản bỏ `allowPrivilegeEscalation: false` hay đổi policy sang Privileged. Review tính cần thiết của capability, tìm phương án network/sidecar/host agent được tách riêng và test lại.

## 30. HostPort, NodePort và hostNetwork không phải một

Trong thiết kế Kubernetes:

- `hostNetwork: true` cho Pod chia sẻ network namespace của host, bị Baseline/Restricted cấm.
- `hostPort` gắn container port qua host port, chịu PSS Baseline hostPort restriction.
- `containerPort` chỉ khai container-facing port metadata, **không tự mở host port**.
- `Service.spec.type: NodePort` là thuộc tính Service, không phải field `Pod.spec.hostPort`; PSS không trực tiếp cấm một Service NodePort chỉ vì đặt Restricted cho namespace.
- `Ingress/Gateway/LoadBalancer` kiểm traffic ở tầng resource/network khác.

### 30.1. Ví dụ không cần hostPort

```yaml
apiVersion: v1
kind: Service
metadata:
  name: payments-api
  namespace: training-pss
spec:
  selector:
    app: payments-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
  type: ClusterIP
```

Một Pod ứng dụng chạy port 8080 và Service chuyển traffic tới đó thường không cần hostNetwork hoặc hostPort. Cần NetworkPolicy và authentication phù hợp; ClusterIP không tự làm service an toàn nếu endpoint không có auth.

## 31. PSS với security agents, CNI/CSI và các dịch vụ nền tảng

Một số DaemonSets/Controllers hạ tầng thật sự cần host privileges.

### 31.1. Không đưa tất cả workloads vào một namespace ngoại lệ

Nếu CNI/CSI/monitoring agents cần quyền host, tách chúng vào namespaces chuyên biệt do platform team quản lý. Không dùng namespace ứng dụng `payments-prod` làm nơi chứa privileged node agents và thay đổi label của nó sang Privileged.

### 31.2. Kiểm phạm vi system component

- Có cần `hostNetwork` hay dùng Pod network được?
- Có cần `hostPath` toàn filesystem hay chỉ một path read-only?
- Có cần privileged hay đủ một capability/cgroup permission cụ thể?
- Có thể dùng node-level service thay cho Pod?
- Image, signer, registry và publisher có được kiểm?
- Runtime telemetry và node-level access có alert?
- Ai có quyền cập nhật DaemonSet image/config và Namespace labels?

### 31.3. Bổ sung bù trừ

Ngay cả khi một system component cần mức Privileged, vẫn hạn ServiceAccount RBAC, node selectors, network destinations, image digest, permissions của mounted paths, execution identity và audit. Privileged PSS không phải lý do bỏ mọi control khác.

## 32. Sandbox, user namespaces và RuntimeClass: bổ sung không thay PSS

### 32.1. RuntimeClass không tự là Restricted

`RuntimeClass` có thể chỉ cách runtime thực thi workload (sandboxed runtimes, cấu hình handler...). Nhưng PSS không mặc định gán `RuntimeClass=secure` là an toàn. Admission/RBAC và PSS level vẫn phải được kiểm; exemptions theo RuntimeClass là cơ chế quản trị cần review riêng.

### 32.2. User namespaces

User namespace mapping có thể làm root trong container không tương đương host root theo cách nhất định, nhưng không tự giải quyết unsafe host mounts, network access, registry trust hoặc Pod RBAC. Khi chạy PSS Restricted, không suy một tính năng runtime khác cho phép bỏ các constraints bắt buộc.

### 32.3. Sandbox runtimes

gVisor, Kata Containers hoặc sandbox giải pháp khác có thể tăng isolation (tùy thực thi), nhưng vẫn cần image provenance, Seccomp/LSM/runtime controls, và Pod policy đúng. Chúng không phải “nút tắt PSS”. Cần kiểm hỗ trợ host devices, CSI, performance và kernel interfaces.

### 32.4. Kernel thực vẫn cần bảo vệ

Ngay cả với Restricted, một kernel vulnerability hoặc node compromise có thể ảnh hưởng nhiều workloads. Patch kernel, giảm node access, runtime telemetry và incident response phải chạy song song.
## 33. Case study 1 — App image hợp lệ nhưng chart bật `hostNetwork`

**Bối cảnh:** Chart mới của payments-api khai `hostNetwork: true` để “sửa lỗi DNS” sau một rollout. Namespace đang `enforce=baseline`.

### 33.1. Phân tích

- Image signature, SBOM và vulnerability scan có thể vẫn PASS.
- Pod create sẽ vi phạm PSS Baseline do dùng host network namespace.
- Thay đổi không trực tiếp sửa DNS và có thể tạo va chạm ports, mở rộng khả năng truy cập host network.
- Deployment apply có thể thành công nhưng ReplicaSet tạo Pod không được do admission.

### 33.2. Hướng xử lý

1. Đọc đầy đủ thông báo denial/ReplicaSet events.
2. Xác định vì sao DNS resolution lỗi ở Pod network, kiểm CoreDNS/Service/DNSPolicy/CNI.
3. Bỏ `hostNetwork` nếu không thật cần.
4. Nếu một node agent cần hostNetwork, tách thành system workload/namespace được duyệt.
5. Test Pod tạo mới và application DNS, không chỉ lint/chart render.
6. Giữ `enforce=baseline/restricted` thay vì đổi Privileged để ép rollout.

**Bài học:** Image trust và Pod runtime configuration là hai lớp khác nhau; sửa lỗi ở đúng tầng.

## 34. Case study 2 — Init container chạy root để sửa quyền PVC

**Bối cảnh:** Ứng dụng chính chạy `runAsUser: 10001` nhưng init container chạy `runAsUser: 0` để `chown -R` trên volume.

### 34.1. Kết quả

- Baseline có thể chấp nhận một số cấu hình root nếu không vi phạm điều kiện Baseline khác.
- Restricted sẽ từ chối Pod có init container không đáp ứng non-root/capability/no escalation/seccomp requirements.
- Chỉ sửa main container không giúp vì init container cũng thuộc Pod.

### 34.2. Phương án remediation

- Đặt ownership đúng trong image build nếu path thuộc image.
- Xem `fsGroup`/StorageClass/CSI fsGroup policies nếu volume được hỗ trợ.
- Provision PVC/ownership qua controlled migration job có security review tách biệt.
- Thiết kế app ghi vào directory/volume có permissions phù hợp.
- Đảm bảo image build và runtime UID nhất quán.
- Test Pod startup và data access thật; không đổi cả namespace sang Privileged.

**Bài học:** Restricted áp cả init/sidecar/ephemeral containers; need-by-design quan trọng hơn “thêm root để chạy”.

## 35. Case study 3 — Namespace đã siết Restricted, Pods hiện hữu vẫn chạy

**Bối cảnh:** SRE đổi `enforce=baseline` sang `enforce=restricted` vào cuối ngày. 10 Pods cũ vẫn Running. Sáng hôm sau autoscaler tạo node mới, một Pod cũ không được tạo lại vì template thiếu seccomp profile.

### 35.1. Vì sao xảy ra?

PSA không tự evict các Pods tồn tại trước khi đổi level. Khi Pod phải được tạo lại bởi controller, request mới bị áp policy hiện hành. Runtime cache/Pods đang chạy làm che rủi ro triển khai.

### 35.2. Khắc phục

1. Kiểm Namespace labels và effective PSA settings.
2. Kiểm rendered Pod template từ Deployment/StatefulSet.
3. Bổ sung seccomp `RuntimeDefault`, non-root, drop ALL và các field thiếu.
4. Test dry-run, canary và rollout.
5. Giám sát `ReplicaSet FailedCreate` và readiness.
6. Tạo pre-upgrade/migration tests trước lần đổi policy tiếp theo.

**Bài học:** “Pod vẫn chạy” không chứng minh manifest hiện tại có thể được triển khai lại.

## 36. Case study 4 — Debug ephemeral container làm fail Restricted

**Bối cảnh:** On-call muốn debug image distroless nên chạy `kubectl debug` với profile cho phép root/privileged. Namespace ứng dụng đang Restricted.

### 36.1. Đánh giá

- Việc thêm ephemeral container có thể bị admission từ chối do non-root, capabilities, privilege escalation hoặc seccomp.
- Quyền RBAC `pods/ephemeralcontainers` không miễn kiểm tra PSS.
- Debug profile đặc quyền có thể được chấp nhận ở môi trường riêng nhưng không tự phù hợp namespace ứng dụng.

### 36.2. Cách xử lý

- Ưu tiên sanitized logs/metrics/traces.
- Dùng approved debug image chạy non-root, seccomp và drop ALL.
- Kiểm compatibility khi target process namespace.
- Nếu phải debug host-level, dùng JIT approved node debug workflow hoặc isolated namespace.
- Ghi incident ID, actor, image digest, Pod UID và session evidence.
- Sau debug kiểm runtime state, permissions và rotation secrets nếu có dấu hiệu lộ.

**Bài học:** Không nên tắt Restricted trên cả namespace vì tiện lợi của debugger.

## 37. Case study 5 — Team tự hạ label từ Restricted xuống Privileged

**Bối cảnh:** Một developer có quyền patch Namespace `team-prod`, đổi `pod-security.kubernetes.io/enforce` sang `privileged`, tạo Pod có hostPath, rồi đổi label về `restricted`.

### 37.1. Vì sao PSS đơn lẻ không đủ?

Tại thời điểm Pod được tạo, effective policy là Privileged nên PSS không ngăn cấu hình đặc quyền. Sau khi đổi label về Restricted, Pod tồn tại không tự bị đẩy ra. Nếu không có audit/monitoring, thay đổi có thể bị bỏ qua.

### 37.2. Kiểm soát

- Hạn RBAC patch/update Namespace.
- Protected GitOps/approval khi đổi PSA labels.
- Policy engine cảnh báo/chặn label downgrade trái phép.
- Audit events cho Namespace mutation và privileged Pod creation.
- Runtime reconcile tìm Pods vi phạm so với policy mong muốn.
- Incident runbook thu hồi quyền, preserve evidence, đánh giá host access.

**Bài học:** Phải bảo vệ **người được thay luật**, không chỉ áp luật lên Pod.

## 38. Lab A — Phân loại các manifest theo PSS level

> **Loại bài:** phân tích offline; không đụng cluster hoặc credentials.

### 38.1. Dữ liệu đề bài

Cho bốn Pod fragments sau (giả sử các phần khác hợp lệ):

| Case | Pod fragment | Baseline? | Restricted? |
|---|---|---|---|
| A | `hostNetwork: true` | ? | ? |
| B | `privileged: true` | ? | ? |
| C | `runAsNonRoot` không khai, nhưng không hostPath/privileged | ? | ? |
| D | Non-root true, seccomp RuntimeDefault, drop ALL, no escalation, allowed volumes | ? | ? |

### 38.2. Đáp án

- **A:** Fail Baseline và Restricted do host network.
- **B:** Fail Baseline và Restricted do privileged.
- **C:** Có thể đạt Baseline nếu thỏa **mọi điều kiện Baseline khác**, nhưng fail Restricted với Linux nếu non-root requirement không đáp ứng.
- **D:** Có thể đạt Restricted nếu toàn bộ Pod, init/sidecars, OS và trường khác cũng phù hợp. Những trường nêu không đủ chứng minh Pod chắc chắn PASS khi chưa xem toàn spec.

### 38.3. Câu hỏi nâng cao

Một Pod có main container hoàn toàn Restricted nhưng init container `runAsUser: 0`, kết quả? **Đáp án:** Pod không đạt Restricted vì kiểm soát áp cho tất cả container types liên quan.

## 39. Lab B — Quan sát cấu hình PSA của namespace (read-only)

> **Môi trường:** cluster lab hoặc namespace được cấp quyền đọc. Không patch namespace trong lab này.

```bash
kubectl get namespace training-pss --show-labels

kubectl get namespaces \
  -L pod-security.kubernetes.io/enforce \
  -L pod-security.kubernetes.io/warn \
  -L pod-security.kubernetes.io/audit

kubectl -n training-pss get pods,deployments,replicasets
```

### 39.1. Nhiệm vụ

1. Xác định `enforce`, `warn`, `audit` từ Namespace labels.
2. Đọc các `*-version` nếu có; xác định là `latest` hay `v1.N`.
3. So với Kubernetes server version và cluster admission config đã được owner xác nhận.
4. Xác định namespaces ứng dụng nào thiếu enforcement baseline.
5. Xác định system namespaces có Privileged/exemption và owner.
6. Ghi rủi ro của việc đổi Namespace labels khi user có quyền update.

### 39.2. Câu trả lời mong đợi

Namespace labels là một phần của effective PSA configuration, không tiết lộ toàn bộ default/exemptions của cluster. Không suy label không có nghĩa admission không hoạt động; cluster defaults có thể tồn tại. Không tự sửa labels production để “xác minh”.

## 40. Lab C — Namespace thử nghiệm Enforce Baseline, Warn Restricted

> **Môi trường:** một namespace **lab mới hoặc riêng**; yêu cầu quyền create/label namespace. Không thực hiện trên namespace production hoặc hệ thống.

### 40.1. Thiết lập an toàn

```bash
# Chạy nếu chưa có namespace và đã được cho phép.
kubectl create namespace training-pss

kubectl label namespace training-pss \
  pod-security.kubernetes.io/enforce=baseline \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted \
  --overwrite
```

Lệnh `create` có thể trả AlreadyExists nếu lab đã được chuẩn bị, không tự động xóa và tạo lại. Không đổi labels nếu namespace đang có workloads của người khác.

### 40.2. Thử Pod đạt Baseline nhưng chưa đạt Restricted

Dùng manifest `baseline-only.yaml` **chỉ dành cho lab**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: baseline-only
  namespace: training-pss
spec:
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      securityContext:
        privileged: false
```

Pod này tránh privileged và hostPath, nhưng không khai đủ `runAsNonRoot`, `allowPrivilegeEscalation: false`, `drop ALL` và seccomp cho Restricted Linux.

### 40.3. Server-side dry-run

```bash
kubectl apply --dry-run=server -f baseline-only.yaml
```

Quan sát warning về Restricted và whether request được accepted ở mode enforce Baseline. Kết quả phụ thuộc Kubernetes server version, cluster defaults, other webhooks và object state; **không kết luận có warning là đã block**.

### 40.4. Đáp án

- Enforce Baseline có thể cho phép một Pod chưa đáp ứng Restricted.
- Warn Restricted có thể xuất warnings.
- Audit Restricted tạo audit annotations khi backend hoạt động.
- Không được biến cảnh báo thành lý do nới `enforce`.
- Sau khi sửa securityContext đầy đủ, test lại và so difference.

## 41. Lab D — Negative test với host namespaces (không tạo Pod)

> **Loại lab:** server-side dry-run trong namespace được `enforce=baseline` hoặc `restricted`. Không tạo Pod đặc quyền trên node.

### 41.1. Manifest vi phạm có chủ đích

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-hostpid
  namespace: training-pss
spec:
  hostPID: true
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
```

### 41.2. Kiểm tra

```bash
kubectl apply --dry-run=server -f denied-hostpid.yaml
```

Expected: PSA `enforce=baseline` (hoặc Restricted) từ chối vì `hostPID: true`, nếu cluster đang chạy đúng admission/policy không có exemption làm bypass. Lệnh không persist Pod nếu server-side dry-run được hỗ trợ.

### 41.3. Đáp án và remediation

Đổi `hostPID: false` hoặc bỏ field nếu không có yêu cầu, sau đó bổ sung các controls Restricted cần thiết nếu target level là Restricted. Không chuyển namespace sang Privileged để “cho bài lab chạy được”.

### 41.4. Kiểm chứng âm phải thật sự đo admission

Nếu kubectl thất bại vì RBAC không cho create Pods, namespace không tồn tại hoặc webhook bên ngoài lỗi, chưa chứng minh PSA đã deny đúng field. Phải đọc **nguyên nhân cụ thể** của error.

## 42. Lab E — Negative test về capabilities và seccomp

### 42.1. Một Linux Pod chưa đạt Restricted

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-capability
  namespace: training-pss
spec:
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          add:
            - SYS_ADMIN
```

### 42.2. Yêu cầu

1. Xác định vì sao `SYS_ADMIN` bị từ chối trong Baseline và Restricted.
2. Nêu những trường Restricted còn thiếu.
3. So sánh `seccompProfile: Unconfined` với `RuntimeDefault`.
4. Sửa securityContext để có `drop: ["ALL"]` và bỏ `SYS_ADMIN`.
5. Đảm bảo app có thể chạy mà không cần các capabilities này.
6. Kiểm server-side dry-run khi namespace target là Restricted.

### 42.3. Đáp án

Restricted Linux cần drop ALL và chỉ allow-list capability additions theo PSS. `SYS_ADMIN` không thuộc tập cho phép. `RuntimeDefault` được phép, `Unconfined` không đáp ứng Baseline/Restricted. Chỉ sửa capability không bảo đảm Pod pass nếu còn vi phạm khác.

## 43. Lab F — Kiểm tra Pod Restricted với dry-run rồi rollout

> **Môi trường:** cluster lab với Namespace `training-pss` được đặt `enforce=restricted` sau khi đã kiểm workloads trong đó; không dùng namespace production.

### 43.1. Bước kiểm

1. Chuẩn bị một manifest Linux giống mục 15, chọn image chạy được non-root.
2. Kiểm tất cả init/app/sidecar containers có securityContext phù hợp.
3. Đặt `enforce=restricted` và pin/test PSS version phù hợp cluster.
4. Chạy server-side dry-run để phát hiện admission errors.
5. Với quyền lab được cấp, tạo Pod thật và chờ Running.
6. Quan sát Pod spec/conditions và events (không đọc secrets).
7. Nếu fail runtime, phân biệt từ chối admission với image pull hoặc filesystem permission.
8. Cleanup Pod lab khi đã lưu evidence cần thiết.

### 43.2. Mẫu lệnh quan sát

```bash
kubectl -n training-pss get pods -o wide

kubectl -n training-pss get events \
  --sort-by=.metadata.creationTimestamp

kubectl -n training-pss describe pod restricted-demo
```

### 43.3. Kết quả đạt

Pod được nhận qua Restricted và start thành công, không dùng host namespaces/hostPath/privileged; process non-root, no privilege escalation, drop ALL, RuntimeDefault seccomp và allowed volume types. Nếu Cluster không hỗ trợ runtime configuration, phải báo nguyên nhân thực, không tắt PSA.
## 44. Lab G — Kiểm Deployment/ReplicaSet khi controller apply thành công nhưng Pod bị deny

**Mục tiêu:** Phân biệt kết quả của Kubernetes controller object với kết quả tạo Pod.

### 44.1. Bối cảnh

Một Deployment `payments-api` trong namespace `training-pss` có Pod template thiếu `capabilities.drop: ["ALL"]`. Namespace enforce Restricted; người triển khai chỉ nhìn thông báo apply thành công.

### 44.2. Trình tự phân tích

1. Render manifest Deployment từ source/Helm/Kustomize (không sửa production).
2. Kiểm `spec.template.spec`, không chỉ Deployment metadata.
3. Kiểm init/app/sidecar security contexts.
4. Thử `kubectl apply --dry-run=server` và ghi warnings.
5. Nếu được phép trong lab, apply Deployment và quan sát ReplicaSet.
6. Xem `ReplicaSet FailedCreate`/PodSecurity denial events.
7. Bổ sung fields Restricted còn thiếu vào Pod template.
8. Apply bản sửa, xác minh Pods thực được tạo và Ready.
9. Ghi checksum image/manifest/policy version và thời điểm.

### 44.3. Lệnh chỉ đọc

```bash
kubectl -n training-pss get deployment payments-api
kubectl -n training-pss get replicasets
kubectl -n training-pss describe deployment payments-api
kubectl -n training-pss get events \
  --sort-by=.metadata.creationTimestamp
```

### 44.4. Đáp án

Một controller được API server chấp nhận không chứng minh Pod template thỏa enforce. PSA xử lý controller operations khác Pod creation; lỗi có thể được ghi khi ReplicaSet cố tạo Pods. Kết quả đạt là rollout hoàn chỉnh với Pods thực đáp ứng PSS, không chỉ Deployment tồn tại.

## 45. Lab H — Kiểm init container, sidecar và ephemeral debug

**Bối cảnh:** App chạy non-root nhưng init container cần sửa quyền volume, sidecar thiếu seccomp; on-call muốn debug image có shell.

### 45.1. Danh sách đánh giá

| Thành phần | Cần kiểm |
|---|---|
| Main container | Non-root, drop ALL, no escalation, seccomp |
| Init container | Non-root và cùng yêu cầu hardening |
| Sidecar | SecurityContext riêng, không kế thừa bừa từ main container |
| Ephemeral container | Debug image/profile có đạt PSS và policy không |
| Shared volumes | Allowed types, permissions, sensitive data |
| ServiceAccount | RBAC và token automount (ngoài PSS) |
| Image | Registry/signature/digest (ngoài PSS) |

### 45.2. Câu hỏi

1. Có nên để init container chạy root cho tiện và nới cả namespace sang Privileged?
2. Có thể dùng `fsGroup` và build image với ownership đúng thay không?
3. Vì sao một ephemeral debugger chạy root có thể bị PSA từ chối?
4. `kubectl debug` cho phép bypass PSS vì gọi subresource thay vì create Pod không?
5. Nếu cần host-level debugging, ai được approve và ở đâu?

### 45.3. Đáp án

Không nới namespace ứng dụng chỉ vì init/debug workload. Remediate ownership, chọn non-root debug image và test policy. Ephemeral container updates vẫn chịu kiểm soát liên quan; host-level debugging cần quy trình quyền cao riêng, JIT, audit và runtime isolation.

## 46. Lab I — Đánh giá tác động khi pin version và nâng Kubernetes

> **Loại lab:** phân tích, static policy testing hoặc cluster staging; không chỉnh version labels production.

### 46.1. Tình huống

Một namespace `enforce=restricted` dùng `enforce-version=v1.34`. Platform team dự kiến nâng Kubernetes và muốn chuyển sang PSS `latest`.

### 46.2. Nhiệm vụ

- Ghi cluster version hiện tại/target.
- Đọc các thay đổi PSS giữa pinned version và target.
- Kiểm tất cả rendered Pod templates, init/ephemeral debug flows.
- Bật `warn/audit` target policy trong staging để thu violations.
- Xác định riêng tác động với Linux và Windows workloads.
- Xác định owner và timeline remediation/exception.
- Test workload creation, rollout, autoscaling và node replacement.
- Chỉ cập nhật `enforce-version` sau acceptance tests và change approval.

### 46.3. Câu hỏi kiểm tra

- Vì sao giữ `latest` tiện nhưng dễ gây surprise sau upgrade?
- Vì sao pin version quá lâu làm bỏ lỡ cải tiến policy?
- Một Pod đã Running có phải chứng minh rollout mới không bị chặn?
- Nếu warning xuất hiện nhưng enforce vẫn cũ, workload đã bị block chưa?

### 46.4. Đáp án

`latest` theo PSS được cung cấp bởi control plane hiện tại; version pin giúp lặp lại hành vi nhưng cần migration định kỳ. Existing Pods không bảo đảm create mới. Warn là tín hiệu, không thay hard gate.

## 47. Lab J — Tabletop break-glass: agent hệ thống cần hostPath

**Bối cảnh:** Agent theo dõi node bị lỗi trong một cluster production. Vendor yêu cầu `hostPID`, `hostPath` và đôi khi privileged. Namespace mặc định của application đang Restricted.

### 47.1. Thiết kế quyết định

1. Xác minh có cần agent chạy trên host không, hay metrics/runtime APIs đủ?
2. Giới hạn image digest/signer/source của agent.
3. Đánh giá privileged, host namespaces, hostPath, required capabilities.
4. Tách namespace/system node pool và identity theo owner platform team.
5. Cấp JIT permissions theo incident/change approval.
6. Cấu hình audit và runtime monitoring cho workload đặc biệt.
7. Đặt network/Secret/RBAC restrictions độc lập PSS.
8. Ghi timebox, cleanup/review deadline.
9. Kiểm khả năng mất audit hoặc cluster restore khi exemptions còn tồn tại.
10. Chỉ deploy sau khi kiểm scope và phương án rollback.

### 47.2. Kịch bản lỗi

- Developer muốn patch production Namespace sang Privileged.
- Image agent dùng mutable tag và unsigned.
- RoleBinding cho phép mọi nhóm sửa namespace labels.
- Debug daemon mount node root filesystem read-write.
- Exemption được giữ vĩnh viễn sau incident.

### 47.3. Đáp án

Không cho phép thay label production một cách tùy tiện. Dùng privileged system workload/namespace riêng với những bù trừ cần thiết, chỉ khi kỹ thuật chứng minh phải có host privileges; audit và review expiry. PSS Privileged không thay trust/identity controls.

## 48. Troubleshooting: dấu hiệu, tầng lỗi và cách sửa đúng

| Triệu chứng | Tầng lỗi nhiều khả năng | Bước kiểm |
|---|---|---|
| `forbidden: violates PodSecurity "baseline"` | PSA enforce | Host namespaces/hostPath/privileged/capabilities |
| `forbidden: violates PodSecurity "restricted"` | PSA enforce | Non-root, seccomp, drop ALL, no escalation, volumes |
| Deployment apply PASS, không có Pods | Controller vs Pod admission | ReplicaSet `FailedCreate` events |
| Pod cũ Running, Pod mới không tạo | Policy siết sau khi Pod cũ chạy | Template và namespace labels/version |
| `Warning: would violate PodSecurity` | Warn mode | Xác định có enforce deny thật không |
| `CrashLoopBackOff` sau set non-root | Runtime/app permissions | Image USER, ownership, writable paths |
| `CreateContainerError` khi dùng seccomp Localhost | Runtime/node | Profile có trên node/CRI không |
| `ImagePullBackOff` | Registry/auth/network | imagePullSecrets, token, CA, digest |
| Pod Pending/Unschedulable | Scheduler/resources | Nodes, taints, selectors, quota |
| Debug ephemeral container bị deny | Subresource admission | Debug securityContext và policy |
| Namespace label bị sửa ngoài GitOps | RBAC/policy drift | Audit who changed, restore policy |
| Windows Pod fails Linux security fields | OS-specific config | PSS version, Windows compatibility |
| Audit policy có label nhưng không có dashboard | Audit backend | API audit configuration, retention, ingestion |
| `privileged: false` nhưng fail Restricted | Hardening chưa đủ | drop ALL, non-root, seccomp, no escalation |
| PVC volume hợp lệ nhưng lộ data | Storage/Secret authorization | PV/CSI policy, access modes, data ACL |

### 48.1. Cách diễn giải một lỗi Restricted

Ví dụ thông báo chứa `allowPrivilegeEscalation != false`, `unrestricted capabilities`, `runAsNonRoot != true` và `seccompProfile` không hợp lệ. Sửa đúng container bị nêu (main/init/ephemeral), xem Pod-level inheritance và kiểm lại toàn bộ manifest. Một trường được sửa chưa chắc hết các lỗi còn lại.

### 48.2. Không sửa lỗi admission bằng quyền admin

Đổi Namespace level sang Privileged có thể che lỗi, nhưng mở quyền cho **mọi Pod** trong namespace. Dùng sandbox/staging để điều tra và thiết kế exception với owner nếu cần; tránh bypass không thời hạn.

### 48.3. Không sửa lỗi app bằng “tắt seccomp”

Nếu process bị chặn syscall với seccomp, xác định syscall/profile và chức năng cần. Nếu có thể sửa ứng dụng hoặc sử dụng RuntimeDefault được hỗ trợ thì ưu tiên. Không đặt Unconfined hàng loạt khi Restricted từ chối.

### 48.4. Kết quả cần lưu

Ghi namespace policy/versions, manifest/image digest, user/controller, rejected fields, source của deny, remediation commit, server-side test và Pod rollout result. Không lưu raw secrets, API tokens hoặc customer data trong incident ticket.

## 49. Những ngộ nhận phải tránh

| Ngộ nhận | Hiểu đúng |
|---|---|
| “Privileged level tự chạy mọi container privileged.” | Nó chỉ không áp PSS restrictions; field container vẫn do spec quyết định. |
| “Baseline cấm mọi Pod chạy root.” | Baseline không bắt buộc non-root. |
| “Restricted là Pod không bao giờ bị tấn công.” | Nó hạn cấu hình quyền, không chứng minh image/app an toàn. |
| “PSS và PSA là một tài nguyên Kubernetes.” | PSS là chuẩn; PSA là admission controller áp chuẩn. |
| “PSP vẫn là cơ chế recommended mới.” | PSP đã bị loại bỏ từ Kubernetes v1.25. |
| “PSA enforce và warn đều block.” | Warn cảnh báo; enforce từ chối ở điểm áp dụng. |
| “Audit mode tự ghi terminal session.” | Nó tạo audit metadata/annotations, không ghi terminal stream. |
| “Đặt label enforce trên Pod là đủ.” | PSA thông thường chọn policy qua Namespace labels/default config. |
| “Enforce=Restricted bắt buộc mọi Pod cũ bị xóa.” | Existing Pods không tự bị evict. |
| “Deployment apply PASS nghĩa Pod chắc chắn PASS.” | Controller object có thể tồn tại nhưng Pod create bị deny. |
| “Chỉ cần sửa main container.” | Init/sidecar/ephemeral containers cũng được đánh giá. |
| “readOnlyRootFilesystem là PSS Restricted bắt buộc.” | Đây là hardening bổ sung, không phải tiêu chí bắt buộc của PSS Restricted. |
| “PVC hợp lệ thì storage backend chắc an toàn.” | PSS không kiểm toàn bộ PV/CSI backend permissions. |
| “Restricted cấm sử dụng Secret volume.” | Secret volume type được phép; data ACL vẫn cần kiểm. |
| “runAsUser=10001 đơn lẻ luôn đủ Restricted.” | Còn yêu cầu runAsNonRoot và các trường khác theo policy. |
| “Baseline yêu cầu drop ALL capabilities.” | Restricted thêm yêu cầu drop ALL. |
| “Seccomp Unconfined phù hợp Baseline.” | Baseline không cho phép explicit Unconfined ở nơi áp dụng. |
| “PSS tự kiểm image signatures và SBOM.” | Cần image/admission/supply-chain policies riêng. |
| “Kubernetes NetworkPolicy được PSS tự cấu hình.” | NetworkPolicy là control riêng. |
| “Pod chạy không được là do PSA.” | Còn scheduling, image pull, runtime, app/volume errors. |
| “Có thể hạ policy khi debug rồi bật lại mà không rủi ro.” | Pod tạo trong lúc policy yếu có thể tồn tại sau khi siết. |
| “Exemption theo namespace là ít quyền.” | Namespace rộng có thể chứa nhiều workloads; cần scope/owner/timebox. |
| “Pin v1.N là mãi an toàn.” | PSS mới có thể bổ sung các kiểm soát; cần migration định kỳ. |
| “latest không bao giờ thay đổi.” | Semantics có thể thay khi control plane được nâng cấp. |
| “Restricted và RuntimeClass sandbox là cùng một thứ.” | RuntimeClass và PSS là cơ chế riêng, có thể bổ sung nhau. |
| “Một container UID non-root không thể đọc Secret.” | Nó đọc được Secret mounts có quyền filesystem phù hợp. |

## 50. Checklist nghiệm thu cho PSS và PSA

### Namespace và governance

- [ ] Xác định đúng Namespace, owner, cluster version, OS và policy version.
- [ ] `enforce`, `warn`, `audit` được đặt theo kế hoạch và có owner.
- [ ] `*-version` được pin/test hoặc có kế hoạch `latest` với upgrade tests.
- [ ] RBAC đổi Namespace labels giới hạn cho platform admins/GitOps bảo vệ.
- [ ] Cluster defaults và exemptions đã được security review.
- [ ] System components cần host privileges tách khỏi namespaces ứng dụng.
- [ ] Exemptions có phạm vi, justification, audit, owner và kỳ review.
- [ ] Có audit pipeline cho label changes và denied Pod creates.

### Pod manifests

- [ ] Không dùng hostNetwork/hostPID/hostIPC ở Baseline/Restricted.
- [ ] Không có `securityContext.privileged: true`.
- [ ] Không mount hostPath trực tiếp trong app Pods.
- [ ] Không dùng hostPort nếu không có exception/policy được duyệt.
- [ ] Không add capabilities ngoài tập PSS cho phép.
- [ ] `procMount`, AppArmor, SELinux và sysctls đáp ứng policy version.
- [ ] Restricted Linux: `runAsNonRoot: true` và không `runAsUser: 0`.
- [ ] Restricted Linux: `allowPrivilegeEscalation: false`.
- [ ] Restricted Linux: `capabilities.drop: ["ALL"]`; additions hợp lệ nếu có.
- [ ] Restricted Linux: `seccompProfile.type: RuntimeDefault` hoặc Localhost được provision.
- [ ] Restricted volumes thuộc tập được phép.
- [ ] Main, init, sidecars và ephemeral container specs đều được kiểm.
- [ ] Linux/Windows policies và runtime support phù hợp.
- [ ] Application image hỗ trợ file ownership/permissions/port khi non-root.

### Kiểm soát bổ sung ngoài PSS

- [ ] Registry/image digest/signer/provenance/SBOM/vulnerability gate đã kiểm.
- [ ] Secret/ServiceAccount RBAC và workload identity ít quyền.
- [ ] No unapproved Docker/containerd socket, hostPath hoặc node access.
- [ ] NetworkPolicy/egress và service authentication được thiết kế riêng.
- [ ] `readOnlyRootFilesystem`, resource limits, probes và quotas theo workload cần.
- [ ] PV/CSI data access, secret mounts và storage encryption được review.
- [ ] Runtime monitoring và incident/break-glass playbooks đã có.

### Release/operations

- [ ] Rendered manifests/Helm values được test với PSS target.
- [ ] Server-side dry-run và negative tests có evidence, không chỉ lint.
- [ ] Deployment/ReplicaSet Pod creations được quan sát, rollout thật PASS.
- [ ] Existing Pods và khả năng reschedule/scale-out được xét.
- [ ] Có rollout window, owner, rollback và alerts khi FailedCreate.
- [ ] Cluster upgrade kiểm target PSS version trước thay labels.
- [ ] Debug/ephemeral container workflows hoạt động trong policy.
- [ ] Audit logs không ghi token/secrets không cần thiết.
- [ ] Review sau đợt chuyển Baseline → Restricted hoàn tất.

## 51. Câu hỏi tự đánh giá kèm đáp án

**Câu 1.** PSS khác PSA ở đâu?  
**Đáp án:** PSS định nghĩa mức chuẩn cấu hình Pod; PSA là admission controller áp các chuẩn theo Namespace/default/exemption configuration.

**Câu 2.** `Privileged` level có tự bật `securityContext.privileged: true` cho mọi container?  
**Đáp án:** Không; nó không áp các hạn chế PSS, nhưng PodSpec vẫn quyết định cấu hình container.

**Câu 3.** Baseline có bắt buộc chạy non-root không?  
**Đáp án:** Không. Restricted có yêu cầu non-root với Linux theo policy version.

**Câu 4.** Restricted yêu cầu gì về Linux capabilities?  
**Đáp án:** Drop ALL và chỉ cho phép additions được PSS định nghĩa (thường `NET_BIND_SERVICE`).

**Câu 5.** Baseline có chấp nhận explicit `seccompProfile: Unconfined` không?  
**Đáp án:** Không ở nơi kiểm soát áp dụng; Restricted còn yêu cầu RuntimeDefault hoặc Localhost hợp lệ.

**Câu 6.** `readOnlyRootFilesystem: true` có phải PSS Restricted bắt buộc?  
**Đáp án:** Không. Đó là hardening bổ sung hữu ích.

**Câu 7.** Volume `secret` có bị Restricted cấm không?  
**Đáp án:** Không; Secret volume là loại cho phép, nhưng quyền đọc dữ liệu phải kiểm riêng.

**Câu 8.** Một init container chạy root làm Pod Restricted thế nào?  
**Đáp án:** Có thể làm toàn Pod fail Restricted, dù main container đã non-root.

**Câu 9.** `enforce` khác `warn`?  
**Đáp án:** Enforce có thể từ chối Pod request vi phạm; warn cảnh báo nhưng không tự block chỉ vì warning.

**Câu 10.** `audit` có tự gửi cảnh báo SIEM không?  
**Đáp án:** Không; cần audit backend/collection/detectors phù hợp.

**Câu 11.** `enforce=restricted` trên namespace có xóa Pods cũ vi phạm không?  
**Đáp án:** Không tự evict; Pods mới khi rollout/reschedule mới bị kiểm theo admission hiện hành.

**Câu 12.** Tại sao Deployment apply thành công nhưng không Ready?  
**Đáp án:** Controller object được chấp nhận, nhưng ReplicaSet có thể bị PSA từ chối khi tạo Pod.

**Câu 13.** Một developer patch Namespace label sang Privileged có rủi ro gì?  
**Đáp án:** Có thể tạo Pod đặc quyền trong thời điểm policy yếu, và Pod có thể vẫn tồn tại sau khi label được đổi lại.

**Câu 14.** Dùng `latest` có lợi và rủi ro gì?  
**Đáp án:** Nhận policy mới khi upgrade nhưng có thể phát sinh deny ngoài dự kiến; cần warn/audit/testing.

**Câu 15.** Dùng pin `v1.N` có cần kế hoạch bảo trì không?  
**Đáp án:** Có; pin giữ semantics ổn định nhưng cần review/migration để không giữ chính sách quá cũ.

**Câu 16.** Pod Restricted có mặc nhiên được ký image và không chứa CVE?  
**Đáp án:** Không; image trust/vulnerability policy độc lập.

**Câu 17.** HostPath `readOnly: true` có đạt Baseline không?  
**Đáp án:** Không; Baseline cấm Pod hostPath trực tiếp dù mount read-only.

**Câu 18.** Linux Pod non-root có thể vẫn đọc Secret volume không?  
**Đáp án:** Có, nếu filesystem permissions và Secret mount cho phép.

**Câu 19.** Node không có Localhost seccomp profile có ảnh hưởng gì?  
**Đáp án:** Pod có thể không start dù admission hợp lệ; cần provision profile hoặc dùng RuntimeDefault khi phù hợp.

**Câu 20.** Test nghiệm thu tối thiểu trước chuyển Enforce Restricted?  
**Đáp án:** Rendered manifests full coverage, server-side tests, negative denied cases, successful Pod creation/rollout, runtime readiness, version/OS compatibility, owner/rollback và audit.

## 52. Thuật ngữ trọng tâm

- **PSS — Pod Security Standards:** chuẩn cấu hình Pod với Privileged/Baseline/Restricted.
- **PSA — Pod Security Admission:** admission controller tích hợp để áp PSS.
- **Privileged (level):** mức không áp hạn chế PSS; khác `privileged: true` của container.
- **Baseline:** mức giảm các cấu hình privilege escalation rõ ràng, giữ tương thích.
- **Restricted:** mức hardening chặt hơn, bổ sung non-root, seccomp và capabilities controls.
- **Enforce:** chế độ từ chối requests vi phạm tại điểm áp dụng.
- **Warn:** chế độ cảnh báo về vi phạm.
- **Audit:** chế độ đánh dấu violation trong audit events.
- **Policy version:** phiên bản quy tắc PSS dùng cho mỗi mode.
- **Admission:** kiểm soát request trước khi API resource được lưu/áp dụng.
- **PodSecurityPolicy (PSP):** cơ chế cũ đã bị loại bỏ từ v1.25.
- **securityContext:** phần cấu hình quyền/bảo mật ở Pod/container level.
- **runAsNonRoot:** yêu cầu container chạy không dùng UID 0.
- **allowPrivilegeEscalation:** field liên quan `no_new_privs` khi áp Linux.
- **Capabilities:** quyền đặc biệt của Linux process.
- **Seccomp:** cơ chế lọc Linux system calls.
- **AppArmor / SELinux:** mandatory access control.
- **hostNetwork/hostPID/hostIPC:** chia sẻ namespaces host.
- **hostPath:** volume mount đường dẫn filesystem node.
- **hostPort:** expose port của container qua host port.
- **RuntimeClass:** lựa chọn runtime handler/configuration.
- **PVC/CSI:** giao diện tài nguyên lưu trữ và driver.
- **Init container:** container chạy giai đoạn khởi tạo của Pod.
- **Ephemeral container:** container được thêm để debug vào Pod.
- **Deployment/ReplicaSet:** controllers tạo và quản lý Pods theo desired state.
- **RBAC:** Kubernetes authorization theo Roles/Bindings.
- **Policy drift:** hành vi policy/config thay đổi ngoài baseline mong đợi.
- **Break-glass:** truy cập hoặc ngoại lệ khẩn cấp có kiểm soát.
- **Defense in depth:** nhiều lớp bảo mật độc lập cùng giảm rủi ro.

## 53. Tài liệu kỹ thuật chính thức

Dùng tài liệu chính thức để đối chiếu từng Kubernetes/PSS version và môi trường triển khai:

- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Pod Security Admission: https://kubernetes.io/docs/concepts/security/pod-security-admission/
- Kubernetes — Enforce Pod Security Standards with Namespace Labels: https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/
- Kubernetes — Enforce Pod Security Standards with Admission Controller: https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-admission-controller/
- Kubernetes — Migrate from PodSecurityPolicy: https://kubernetes.io/docs/tasks/configure-pod-container/migrate-from-psp/
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Seccomp: https://kubernetes.io/docs/tutorials/security/seccomp/
- Kubernetes — AppArmor: https://kubernetes.io/docs/concepts/security/app-armor/
- Kubernetes — Ephemeral Containers: https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/
- Kubernetes — Debugging Running Pods: https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — Volumes: https://kubernetes.io/docs/concepts/storage/volumes/
- Kubernetes — Audit: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/

Các tiêu chí chi tiết như AppArmor, SELinux types, sysctls, HostPorts và OS-specific exceptions có thể thay đổi theo PSS version. Khi triển khai thật, đối chiếu bảng PSS đúng release Kubernetes, đọc admission config và thực hiện thử nghiệm trên cluster staging trước khi thay production policy.

## 54. Tổng kết: Restricted là nền tảng triển khai, không phải chứng nhận an toàn tuyệt đối

**Privileged** cho phép cấu hình Pod gần như không bị PSS hạn chế, nên chỉ phù hợp với system workloads có lý do rõ và quản trị quyền nghiêm ngặt. **Baseline** giảm các cấu hình quá nguy hiểm nhưng không bắt buộc toàn bộ best practices. **Restricted** đặt kỳ vọng cao hơn cho application Pods Linux: non-root, không privilege escalation, drop capabilities, seccomp hợp lệ, volume types hạn chế và kế thừa tất cả điều kiện Baseline.

Tám nguyên tắc cần nhớ:

1. **Phân biệt chuẩn và cơ chế:** PSS là bộ quy tắc, PSA là một cách thực thi.
2. **Chọn cấp phù hợp:** ứng dụng thường hướng tới Restricted; hệ thống cần host access phải tách riêng và review.
3. **Kiểm mọi container:** main, init, sidecar và ephemeral debug đều có thể làm Pod fail.
4. **Hiểu mode:** enforce từ chối, warn cảnh báo, audit hỗ trợ quan sát; mỗi mode có policy level/version riêng.
5. **Đừng nhầm controller apply với Pod create:** verify ReplicaSets, Pod conditions và rollout thực tế.
6. **Migration có kiểm chứng:** inventory, baseline enforcement, restricted warn/audit, remediation, canary rồi restricted enforcement.
7. **Bảo vệ người thay policy:** Namespace labels/exemptions là quyền quản trị nhạy cảm; cần RBAC, audit và approval.
8. **Kết hợp các lớp khác:** image signatures, SBOM/scan, registry access, Secrets RBAC, NetworkPolicy, node hardening và runtime monitoring vẫn cần thiết.

**Thông điệp cốt lõi:** Một Pod chỉ thật sự được kiểm soát khi tổ chức biết **mức PSS nào đang áp dụng, ở mode và phiên bản nào, PodSpec nào bị từ chối, ai có thể thay policy và liệu workload có thể được triển khai lại an toàn khi scale-out, rollout hoặc khôi phục sự cố**. PSS/PSA là hàng rào triển khai quan trọng, nhưng không thay cho quản lý danh tính, supply-chain security và giám sát runtime.





