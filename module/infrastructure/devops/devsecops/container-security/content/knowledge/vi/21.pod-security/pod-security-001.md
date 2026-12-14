# SecurityContext ở cấp Pod và container

> **Chương:** Bảo vệ Pod  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Một container có thể chạy từ image đã được quét CVE, có SBOM, ký và pull từ registry đáng tin nhưng vẫn gây rủi ro nếu process chạy bằng root, có Linux capabilities dư thừa, được phép nâng quyền, ghi tùy ý vào root filesystem hoặc dùng host resources. Kubernetes **SecurityContext** cho phép định nghĩa một phần thuộc tính bảo mật ở cấp Pod và từng container để giảm đặc quyền khi workload chạy.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt `PodSecurityContext` và `Container.securityContext`; biết trường nào áp dụng ở Pod, trường nào chỉ cấu hình được ở container.
2. Giải thích cơ chế kế thừa và ghi đè của `runAsUser`, `runAsGroup`, `runAsNonRoot`, `seccompProfile` và các trường có cùng tên ở hai cấp.
3. Cấu hình UID/GID không phải root, `fsGroup`, supplementary groups và quyền volume theo nguyên tắc tối thiểu.
4. Dùng `capabilities.drop: ["ALL"]`, chỉ thêm capability thật sự cần, `allowPrivilegeEscalation: false` và `privileged: false`.
5. Phân biệt `readOnlyRootFilesystem` với quyền ghi của volume; thiết kế vùng tạm riêng và có quota.
6. Áp dụng seccomp, AppArmor, SELinux, safe sysctls và các tùy chọn phù hợp với hệ điều hành/container runtime.
7. Kết hợp SecurityContext với Pod Security Admission, RBAC, admission policy, NetworkPolicy, secrets và node hardening.
8. Thực hành bằng Docker và Kubernetes sandbox, kiểm tra cả hành vi được phép lẫn hành vi bị từ chối, rồi giải thích giới hạn của từng phép thử.

**Phạm vi:** Ví dụ tập trung Linux containers trên Kubernetes. Một số trường phụ thuộc phiên bản Kubernetes, kernel, container runtime, CNI/CSI hoặc chính sách của nhà cung cấp. Trước khi áp dụng, kiểm tra API version và tài liệu của cluster đang vận hành. Không dùng các manifest thử nghiệm trên production.

## 1. SecurityContext giải quyết vấn đề gì?

Container không phải một máy ảo có kernel riêng. Trên Linux, process trong container dùng kernel của node và được giới hạn bằng namespaces, cgroups, capabilities, seccomp, LSM (AppArmor/SELinux), mount flags và cấu hình runtime. Nếu workload nhận quá nhiều quyền, lỗi ứng dụng hoặc RCE có thể mở rộng thành:

- Đọc/sửa dữ liệu ngoài nhu cầu, kể cả file trong volume gắn vào Pod.
- Tạo process con với quyền cao hơn hoặc khai thác Linux capability dư thừa.
- Truy cập host namespace, thiết bị hoặc đường dẫn hệ thống khi kết hợp với cấu hình nguy hiểm.
- Ghi đè binary/configuration, cài persistence hoặc gây đầy filesystem.
- Gọi syscall không cần thiết làm tăng bề mặt khai thác kernel.

SecurityContext giúp **giới hạn quyền của process và cách container nhìn thấy filesystem/kernel**. Nó là một lớp của defense in depth, không tự xác minh image, cấp danh tính ứng dụng, chặn lưu lượng mạng hay bảo vệ mọi tài nguyên host.

~~~mermaid
flowchart TB
    P["Pod spec"] --> PS["PodSecurityContext<br/>UID/GID, fsGroup,<br/>seccomp, sysctls"]
    P --> C1["Container A securityContext"]
    P --> C2["Container B securityContext"]
    PS --> E["Effective runtime settings"]
    C1 --> E
    C2 --> E
    E --> L["Linux process identity<br/>capabilities / LSM / seccomp"]
    E --> M["Rootfs + volume mounts<br/>RO/RW + ownership"]
    L --> R["Giảm quyền khi runtime"]
    M --> R
    A["Pod Security Admission<br/>RBAC / admission policy"] --> P
~~~

## 2. Hai cấp cấu hình: Pod và container

Kubernetes có hai vị trí cấu hình:

- `spec.securityContext`: **PodSecurityContext**, đặt mặc định chung cho các container trong Pod đối với những trường hỗ trợ ở cấp Pod.
- `spec.containers[].securityContext`: **ContainerSecurityContext**, cấu hình cho từng container; một số trường chỉ có ở cấp container.

Một Pod có thể gồm application container, sidecar và init container. Cần xem toàn bộ các container đó; hardening container chính nhưng để sidecar chạy privileged hoặc mount host path vẫn tạo rủi ro.

### 2.1. Những trường thường gặp

| Trường | Pod level | Container level | Ý nghĩa |
| --- | --- | --- | --- |
| `runAsUser` | Có | Có | UID process |
| `runAsGroup` | Có | Có | Primary GID process |
| `runAsNonRoot` | Có | Có | Yêu cầu process không chạy UID 0 |
| `seLinuxOptions` | Có | Có | SELinux process/file label theo môi trường |
| `seccompProfile` | Có | Có | Profile syscall; cấu hình container có thể ghi đè Pod |
| `appArmorProfile` | Tùy API/phiên bản hỗ trợ | Có ở các phiên bản hỗ trợ | Profile AppArmor |
| `fsGroup` | Có | Không | Group bổ sung và quyền volume theo hỗ trợ của volume/driver |
| `supplementalGroups` | Có | Không | GID bổ sung cho process trong Pod |
| `fsGroupChangePolicy` | Có | Không | Điều khiển thời điểm xử lý quyền volume trong các trường hợp hỗ trợ |
| `sysctls` | Có | Không | Kernel parameters được phép theo chính sách node/cluster |
| `capabilities` | Không | Có | Linux capabilities thêm/bớt |
| `privileged` | Không | Có | Chế độ đặc quyền rộng |
| `allowPrivilegeEscalation` | Không | Có | Kiểm soát khả năng nâng quyền qua exec |
| `readOnlyRootFilesystem` | Không | Có | Root filesystem của container chỉ đọc |
| `procMount` | Không | Có | Cách mount `/proc`; tránh cấu hình không che chắn |
| `windowsOptions` | Có | Có | Một số thuộc tính identity cho Windows containers |

Danh sách field và mức hỗ trợ có thể thay đổi theo phiên bản Kubernetes. Dùng schema/API discovery và tài liệu phiên bản cluster thực tế thay vì giả định mọi field có mặt ở mọi bản phát hành.

### 2.2. Kế thừa và ghi đè

Khi một trường tồn tại ở cả Pod và container, cấu hình container có thể **ghi đè** giá trị Pod cho container đó. Các trường chỉ có ở Pod như `fsGroup` không thể được thay riêng cho một container qua `containers[].securityContext`.

Ví dụ: Pod đặt `runAsUser: 10001`; container A không đặt `runAsUser` nên dùng mặc định đó; container B đặt `runAsUser: 10002` thì process của B chạy bằng UID 10002. Đây là lý do cần kiểm tra **effective configuration của từng container**, không chỉ đọc `spec.securityContext`.

**Lưu ý về policy:** Nếu Pod-level `runAsNonRoot: true` là yêu cầu bắt buộc, không để container override thành `false` mà không có ngoại lệ được duyệt. Admission policy phải kiểm tất cả container, initContainer và ephemeralContainer theo yêu cầu tổ chức.

## 3. Chạy process bằng non-root: runAsNonRoot, runAsUser và runAsGroup

### 3.1. Vì sao UID 0 trong container vẫn nguy hiểm?

Root trong container thường không đồng nghĩa root không giới hạn trên host nhờ namespaces và capability restrictions, nhưng UID 0 vẫn có quyền rộng bên trong container và có thể khai thác cấu hình sai như privileged, hostPath, host namespace, runtime socket hoặc kernel vulnerability. Không nên coi “container root bị giới hạn” là lý do để chạy mọi ứng dụng bằng root.

Thiết kế image nên có user không phải root và khai báo UID/GID ổn định:

~~~dockerfile
FROM busybox:1.36

# Chỉ minh họa UID/GID; image thực tế cần được pin digest,
# scan, SBOM và verify theo release policy.
USER 10001:20001
WORKDIR /app
COPY --chown=10001:20001 ./app /app/
ENTRYPOINT ["/app/server"]
~~~

Kubernetes nên khai rõ:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 20001
~~~

- `runAsUser`: UID chính của process trong container.
- `runAsGroup`: GID chính của process.
- `runAsNonRoot: true`: yêu cầu runtime/kubelet không chạy process bằng UID 0. Nếu image khai user root hoặc UID không thể xác định theo quy tắc runtime, container có thể bị từ chối khởi chạy.

Đặt UID/GID số rõ ràng giúp dự đoán quyền file trên volume và giảm phụ thuộc vào user name trong `/etc/passwd`. Tuy nhiên cần đảm bảo thư mục ứng dụng, file cấu hình và volume có owner/group phù hợp.

### 3.2. Không nhầm USER trong image với runtime policy

Dockerfile `USER` là mặc định của image. Runtime hoặc Kubernetes có thể cấu hình user khác. Khi cần bảo đảm ở cấp cluster, hãy enforce bằng admission/Pod policy và kiểm tra runtime, không chỉ dựa vào Dockerfile.

### 3.3. Supplementary groups và fsGroup

`fsGroup` là thuộc tính Pod-level. Nó có thể bổ sung group cho process và ảnh hưởng cách Kubernetes xử lý quyền trên volume được hỗ trợ. `supplementalGroups` thêm các GID khác để process truy cập tài nguyên theo group.

Ví dụ:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 20001
    fsGroup: 30001
    supplementalGroups:
      - 30002
~~~

Không suy rằng mọi CSI/NFS/PVC đều tự `chown` dữ liệu thành `fsGroup`. Hành vi phụ thuộc loại volume và driver; `fsGroupChangePolicy` cũng không điều khiển mọi backend. Kiểm `id`, `stat`, ACL và thử read/write trên sandbox trước khi áp cho dữ liệu thật.

## 4. Linux capabilities: bỏ hết trước, chỉ thêm điều thực sự cần

Linux capabilities chia nhỏ một số quyền vốn gắn với root. Container không cần toàn bộ capabilities chỉ để chạy một HTTP server trên port cao. Cấu hình phổ biến:

~~~yaml
securityContext:
  capabilities:
    drop:
      - ALL
~~~

Nếu ứng dụng có nhu cầu đã xác minh, có thể thêm **một capability cụ thể**:

~~~yaml
securityContext:
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
~~~

`NET_BIND_SERVICE` có thể cần trong một số cấu hình để bind port đặc quyền dưới 1024; ứng dụng nghe port cao thường không cần. Kernel/container runtime và cấu hình `ip_unprivileged_port_start` có thể ảnh hưởng nhu cầu thực tế, nên đo thay vì thêm theo thói quen.

### 4.1. Những capability cần xem xét đặc biệt

| Capability | Rủi ro tổng quát | Hướng xử lý |
| --- | --- | --- |
| `SYS_ADMIN` | Rất rộng, liên quan nhiều thao tác quản trị kernel/mount/namespace | Tránh cấp cho app; xem lại kiến trúc |
| `NET_ADMIN` | Thay đổi cấu hình mạng trong namespace | Chỉ cấp cho network agent được duyệt |
| `SYS_PTRACE` | Quan sát/điều khiển process khác trong phạm vi cho phép | Không cấp cho ứng dụng thường |
| `DAC_OVERRIDE` | Bỏ qua một số kiểm tra discretionary file permissions | Sửa owner/group/mode đúng cách |
| `CHOWN` | Thay owner/group file trong phạm vi quyền | Provision dữ liệu đúng owner thay vì cấp rộng |
| `NET_BIND_SERVICE` | Bind port đặc quyền theo điều kiện hệ thống | Chỉ thêm nếu ứng dụng thực sự cần |

`drop: ["ALL"]` là baseline tốt; không tự động thêm capability vì một lỗi startup. Điều tra syscall/permission cụ thể, thử trong sandbox và ghi lý do ngoại lệ.

## 5. Ngăn nâng quyền: privileged và allowPrivilegeEscalation

### 5.1. privileged: true mở bề mặt host rất lớn

Container privileged được cấp quyền đặc biệt rộng, thường có gần như toàn bộ Linux capabilities và khả năng tiếp cận thiết bị/host resources cao hơn. Nó làm suy yếu nhiều cơ chế cô lập. Một Pod privileged bị chiếm có thể trở thành đường tấn công node và các workload đồng trú.

Ứng dụng thông thường nên:

~~~yaml
securityContext:
  privileged: false
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
~~~

`privileged: false` là mặc định theo API trong nhiều trường hợp, nhưng ghi rõ trong policy/template có thể giúp reviewer nhìn thấy ý định. Không dùng privileged để chữa lỗi permission hoặc truy cập volume.

### 5.2. allowPrivilegeEscalation: false

Trường này điều khiển `no_new_privs` cho process trên Linux, hạn khả năng process con tăng quyền qua cơ chế như setuid/setgid binaries hoặc file capabilities. Đây là một bảo vệ quan trọng cho app non-root.

Kubernetes ghi nhận có các trường hợp `allowPrivilegeEscalation` **luôn có hiệu lực như true**, ví dụ container privileged hoặc có `CAP_SYS_ADMIN`; vì vậy chỉ đặt false mà vẫn cấp privileged/capability nguy hiểm là mâu thuẫn. Hãy giảm quyền ở mọi lớp.

### 5.3. Không dùng host namespace để né lỗi container

Các tùy chọn như `hostPID`, `hostIPC`, `hostNetwork`, `hostPath` và mount runtime socket không thuộc SecurityContext thuần túy nhưng ảnh hưởng mạnh đến ranh giới host. Pod Security Standards và admission policy cần kiểm cả các trường này. Đặc quyền host phải là ngoại lệ hạ tầng có owner, phạm vi và thời hạn, không phải cấu hình mặc định của app.

## 6. Seccomp: giới hạn syscall mà container có thể gọi

Seccomp-BPF cho phép runtime giới hạn syscall của process. Kubernetes hỗ trợ `seccompProfile` ở Pod hoặc container level trong các phiên bản hiện đại:

~~~yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
~~~

`RuntimeDefault` yêu cầu dùng profile mặc định do container runtime cung cấp. Profile cụ thể có thể khác giữa container runtimes/phiên bản; không giả định mọi node có cùng syscall allowlist.

Các loại thường gặp:

| Type | Ý nghĩa | Khi dùng |
| --- | --- | --- |
| `RuntimeDefault` | Profile mặc định của runtime | Baseline được khuyến nghị cho workload thông thường |
| `Localhost` | Profile do node quản lý tại đường dẫn cấu hình | Khi cần profile riêng đã được kiểm thử và phân phối đồng nhất |
| `Unconfined` | Không áp seccomp profile theo cơ chế này | Tránh cho ứng dụng thông thường; cần ngoại lệ có phê duyệt |

### 6.1. Pod-level và container-level profile

Pod có thể đặt profile chung; một container có thể cấu hình riêng nếu API/phiên bản hỗ trợ. Khi cần profile riêng cho sidecar hoặc init container, kiểm cấu hình của **từng container** và policy admission.

Không tự viết seccomp profile bằng cách deny hàng loạt syscall khi chưa quan sát ứng dụng. Profile quá chặt có thể làm app crash hoặc gây lỗi khó chẩn đoán. Quy trình đúng là inventory syscall trong môi trường test, xác định nhu cầu, xây profile, chạy regression tests và rollout có canary.

### 6.2. Seccomp không thay LSM và capabilities

Seccomp kiểm syscall; Linux capabilities giới hạn quyền kernel; AppArmor/SELinux áp MAC policy theo profile/label. Ba lớp bổ sung nhau. Không tuyên bố `RuntimeDefault` chặn mọi exploit kernel hoặc mọi syscall nguy hiểm.

## 7. AppArmor và SELinux: kiểm soát truy cập bắt buộc

### 7.1. AppArmor

AppArmor giới hạn hành vi process theo profile, ví dụ file paths được truy cập, capabilities và các thao tác hệ thống. Nếu node/runtime hỗ trợ và profile được nạp đúng, có thể chọn `RuntimeDefault` hoặc profile `Localhost` theo API/phiên bản Kubernetes.

Ví dụ minh họa trường container trong các cluster hỗ trợ:

~~~yaml
securityContext:
  appArmorProfile:
    type: RuntimeDefault
~~~

Không copy profile Localhost khi node chưa có file profile tương ứng. Nếu profile không được load hoặc runtime không hỗ trợ, policy có thể không tạo ra hiệu quả như mong đợi; kiểm node/runtime và audit logs.

### 7.2. SELinux

SELinux gắn security labels cho process và file, kiểm soát quyền ngoài mode POSIX. `seLinuxOptions` có thể cấu hình user, role, type và level trong môi trường hỗ trợ:

~~~yaml
securityContext:
  seLinuxOptions:
    # Giá trị chỉ là ví dụ cú pháp, không phải label dùng chung:
    level: "s0:c123,c456"
~~~

Không tự đặt category/level tùy ý trong production. Label phải tương thích policy node, storage backend và cách runtime phân bổ MCS categories. Một lỗi `Permission denied` có thể đến từ SELinux dù UID/GID/mode trông hợp lệ.

### 7.3. Kiểm tra khi dùng LSM

- Xác minh kernel và runtime có bật AppArmor/SELinux.
- Xác minh profile/label thực sự được áp cho process.
- Xem audit denials ở node theo quyền được cấp.
- Thử cả hành vi được phép và bị từ chối.
- Không tắt LSM toàn node để chữa một lỗi volume hoặc startup.

## 8. Root filesystem chỉ đọc và volume ghi có kiểm soát

### 8.1. readOnlyRootFilesystem không khóa mọi volume

`readOnlyRootFilesystem: true` đặt root filesystem của **một container** ở chế độ chỉ đọc. Nó không tự làm các volume được mount riêng thành RO. Nếu container cần ghi log/cache/tmp, hãy mount một vùng ghi cụ thể, có owner/quota phù hợp:

~~~yaml
containers:
  - name: app
    securityContext:
      readOnlyRootFilesystem: true
    volumeMounts:
      - name: scratch
        mountPath: /tmp
        readOnly: false
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 64Mi
~~~

Trong môi trường thật, thêm resource requests/limits phù hợp cho memory và ephemeral storage. `emptyDir` có vòng đời gắn với Pod; Pod bị xóa/recreate có thể mất dữ liệu. Không dùng nó cho dữ liệu nghiệp vụ cần bền vững.

### 8.2. Phân loại vùng dữ liệu

| Loại dữ liệu | Cách xử lý thường phù hợp | Kiểm soát cần xét |
| --- | --- | --- |
| Binary và application code | Image layer, rootfs RO | Image digest, signature, ownership |
| Cấu hình không bí mật | ConfigMap/volume RO | Integrity, update/reload |
| Secrets/certificates | Secret/CSI/projected volume RO | RBAC, rotation, encryption, không log |
| Cache và file tạm | `emptyDir` hoặc `tmpfs` | Quota, UID/GID, cleanup |
| Dữ liệu bền vững | PVC/CSI theo nhu cầu | Access mode, ACL, encryption, backup |
| Logs | stdout/stderr hoặc volume riêng theo thiết kế | Retention, access, tránh chứa secret |

Không mount volume RW đè lên thư mục chứa binary/config chỉ để ứng dụng có thể ghi. Tách đường writable khỏi đường executable giúp giảm khả năng attacker thay code được process đặc quyền khác sử dụng.

### 8.3. Mount flags và quyền filesystem là hai lớp khác nhau

`volumeMounts[].readOnly: true` chặn ghi qua mount đó từ container tương ứng. POSIX owner/group/mode, ACL, SELinux và quyền backend vẫn quyết định ai được đọc dữ liệu. Một Pod khác có RW mount tới cùng backend có thể sửa dữ liệu mà container RO vẫn đọc. Vì vậy cần kiểm **tất cả writer**, không chỉ Pod hiện tại.

## 9. Sysctls và các trường SecurityContext khác

### 9.1. Sysctls ở Pod level

`spec.securityContext.sysctls` cho phép đặt một số kernel parameters trong phạm vi namespace phù hợp. Kubernetes phân biệt **safe sysctls** và **unsafe sysctls**; tập được phép phụ thuộc phiên bản, kernel, cấu hình kubelet và chính sách cluster.

~~~yaml
spec:
  securityContext:
    sysctls:
      - name: net.ipv4.ip_unprivileged_port_start
        value: "1024"
~~~

Đây là ví dụ cú pháp; không phải giá trị tối ưu cho mọi workload. Trước khi thêm sysctl:

1. Xác định ứng dụng cần thay đổi gì và tác động tới Pod/network namespace.
2. Kiểm tra sysctl đó được Kubernetes/runtime coi là safe hay cần allowlist node.
3. Kiểm admission policy và cấu hình kubelet của node pool.
4. Kiểm tác động tới các Pod cùng node nếu sysctl không được cô lập như kỳ vọng.
5. Thử trên sandbox và ghi lại rollback.

Không dùng sysctl để né hạn chế capability hoặc sửa cấu hình node toàn cục từ Pod.

### 9.2. procMount

`procMount` điều khiển cách mount `/proc` trong container. Cấu hình `Unmasked` có thể làm lộ thêm nội dung/proc paths và giảm bảo vệ; workload thông thường nên dùng mặc định. Chỉ cân nhắc thay đổi cho workload hạ tầng đặc biệt, có đánh giá rủi ro và policy rõ.

### 9.3. Windows containers

Một số trường như `windowsOptions` và `runAsUserName` có ý nghĩa cho Windows containers; các khái niệm Linux UID/GID, capabilities, seccomp và SELinux không áp dụng trực tiếp. Windows HostProcess containers có quyền host rất nhạy cảm và cần kiểm soát riêng. Không sao chép manifest hardening Linux sang Windows mà không kiểm API/runtime và Pod Security policy tương ứng.

### 9.4. RuntimeClass và các sandbox runtime

`runtimeClassName` thuộc PodSpec, không phải SecurityContext. Nó chọn runtime handler đã được cấu hình trên node, ví dụ sandbox runtime phù hợp. RuntimeClass có thể bổ sung isolation, nhưng cần admission, node compatibility, storage/network integration và kiểm tra runtime thực tế. Chỉ đặt một tên RuntimeClass không tự cài đặt sandbox.

## 10. Manifest mẫu: Pod non-root với hai container và vùng ghi riêng

Ví dụ dưới đây cho thấy Pod-level defaults và container-level settings. Nó là manifest học tập; image tag cần được thay bằng digest đã phê duyệt trước khi dùng ở môi trường thật.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: secure-context-demo
  namespace: security-sandbox
  labels:
    app: secure-context-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 20001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-ec"]
      args:
        - |
          id
          printf 'app data\n' > /work/app.txt
          sleep 3600
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /work
          readOnly: false
        - name: settings
          mountPath: /config
          readOnly: true
    - name: observer
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        runAsUser: 10002
        runAsGroup: 20002
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /shared
          readOnly: true
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
    - name: settings
      configMap:
        name: secure-context-settings
        defaultMode: 0444
~~~

### 10.1. Cách đọc manifest

- Pod đặt `runAsNonRoot`, UID/GID mặc định và seccomp `RuntimeDefault`.
- Container `app` kế thừa Pod UID/GID vì không override; rootfs RO, drop tất cả capabilities, ghi chỉ vào `/work`.
- Container `observer` override UID/GID của riêng nó, nhưng vẫn kế thừa Pod-level `runAsNonRoot` và seccomp nếu không có override tương ứng. Nó mount cùng scratch volume ở chế độ RO.
- `fsGroup` là Pod-level; hành vi ownership volume phụ thuộc loại volume/runtime.
- `automountServiceAccountToken: false` phù hợp vì demo không cần gọi Kubernetes API.
- `settings` là ConfigMap placeholder; cần tạo trước khi apply manifest. ConfigMap không chứa secrets.

**Cảnh báo:** Hai container trong cùng Pod chia sẻ Pod network namespace và có thể chia sẻ volume. Mount RO ở observer không ngăn app ghi; observer có thể đọc file mà app tạo nếu filesystem permissions cho phép. SecurityContext không thay thế authorization ở cấp ứng dụng hay phân tách tenant.

### 10.2. Điều gì cần thay trước production?

1. Pin image theo digest, xác minh chữ ký, provenance và SBOM; không dùng tag mutable làm bằng chứng release.
2. Thay namespace/config và xác nhận owner/GID, file mode thực tế.
3. Thêm resource requests/limits, probes, NetworkPolicy, logging và monitoring.
4. Bật Pod Security Admission hoặc admission policy phù hợp; kiểm tất cả init/sidecar containers.
5. Chỉ thêm token/Secret/CSI mount nếu workload cần; giới hạn principal và rotation.
6. Kiểm tương thích seccomp/LSM với node image và runtime.

## 11. Pod Security Admission: enforce baseline ở cấp namespace

SecurityContext là cấu hình của Pod/container; **Pod Security Standards (PSS)** định nghĩa tập yêu cầu bảo mật ở các mức `Privileged`, `Baseline` và `Restricted`; **Pod Security Admission (PSA)** là admission controller áp các chuẩn này theo namespace.

| Level | Mục đích | Ví dụ |
| --- | --- | --- |
| `privileged` | Không áp hạn chế PSS | Namespace hạ tầng/ngoại lệ được quản trị |
| `baseline` | Chặn một số cấu hình nguy hiểm phổ biến | Không privileged, hạn host namespaces/capabilities nhất định |
| `restricted` | Hardening nghiêm hơn cho workload ứng dụng | Non-root, seccomp, drop capabilities, không privilege escalation |

### 11.1. Gắn nhãn namespace

~~~bash
kubectl label namespace security-sandbox \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted
~~~

Đây là lệnh thay đổi namespace label, **chỉ chạy trên namespace sandbox do bạn sở hữu**. Production cần rollout có đánh giá tác động, phiên bản policy được pin khi phù hợp và quy trình exception. `enforce` từ chối Pod không phù hợp; `warn` trả cảnh báo cho người tạo; `audit` ghi vi phạm vào audit annotations theo cơ chế PSA.

### 11.2. PSA không thay thế admission policy của tổ chức

PSS/PSA có phạm vi chuẩn hóa, không bao phủ mọi yêu cầu như:

- UID/GID cụ thể theo từng ứng dụng;
- Chỉ cho phép một tập node pools hoặc RuntimeClass;
- Bắt buộc image digest/chữ ký/provenance;
- Cấm một ServiceAccount cụ thể hoặc bắt buộc workload identity;
- Kiểm tra PVC/CSI, volume owner, data classification;
- Kiểm soát NetworkPolicy egress, cloud IAM hoặc secret access.

Có thể cần ValidatingAdmissionPolicy, Kyverno, Gatekeeper hoặc webhook phù hợp để enforce yêu cầu bổ sung. Kiểm phiên bản, failure policy và quyền sửa policy/namespace labels.

### 11.3. RBAC và quyền thay đổi policy

Người tạo Pod không nên tự được quyền hạ namespace từ `restricted` xuống `privileged`, xóa label PSA hoặc sửa admission webhook. Giới hạn quyền `patch/update namespaces`, quản trị policy và các ngoại lệ. Audit mọi thay đổi, có owner và thời hạn.

## 12. Lab A — Docker: non-root, rootfs RO và capability tối thiểu

**Mục tiêu:** Tạo một container chỉ chạy UID/GID không phải root, bỏ toàn bộ Linux capabilities, bật no-new-privileges, khóa root filesystem và chỉ cho phép ghi vào `/tmp` tạm thời.

**Điều kiện:** Docker Engine trên Linux sandbox, Bash/WSL/Linux/macOS với Docker CLI tương thích, được phép pull `busybox:1.36`. Docker Desktop/rootless/userns-remap có thể thay đổi quyền file host; lab không dùng host bind mount. Không chạy trên daemon production hoặc container của người khác.

### Bước 1. Kiểm tra Docker daemon và tên container

~~~bash
docker version
docker info

if docker inspect pod-security-context-lab >/dev/null 2>&1; then
  echo "STOP: container name already exists; choose a new lab name" >&2
  exit 1
fi
~~~

### Bước 2. Tạo container với cấu hình hạn chế

~~~bash
docker create \
  --name pod-security-context-lab \
  --user 10001:20001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges=true \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,mode=1770,uid=10001,gid=20001,size=16m \
  busybox:1.36 sh -ec '
    echo "process identity:"
    id
    test "$(id -u)" = "10001"

    echo "writable scratch:"
    printf "temporary data\n" > /tmp/lab.txt
    test -s /tmp/lab.txt

    echo "read-only rootfs negative test:"
    if touch /etc/should-not-exist 2>/dev/null; then
      echo "FAIL: root filesystem accepted a write" >&2
      exit 1
    else
      echo "PASS: root filesystem is read-only"
    fi
  '
~~~

`docker create` chỉ tạo cấu hình container, chưa chạy process. `--tmpfs` tạo vùng tạm trong memory với giới hạn; `--cap-drop ALL` bỏ capabilities; `--security-opt no-new-privileges=true` hạn nâng quyền. Docker Engine thường áp seccomp profile mặc định nếu không cấu hình profile khác; xác minh theo runtime/daemon, không suy từ lệnh này rằng seccomp đã bị tắt hay profile giống nhau trên mọi máy.

### Bước 3. Kiểm tra cấu hình đã tạo

~~~bash
docker inspect pod-security-context-lab \
  --format 'User={{.Config.User}} ReadOnlyRootfs={{.HostConfig.ReadonlyRootfs}} CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}} Tmpfs={{json .HostConfig.Tmpfs}}'
~~~

**Kỳ vọng:** user `10001:20001`, rootfs RO, CapDrop chứa `ALL`, no-new-privileges và tmpfs tại `/tmp`. Nếu inspect cho thấy khác, dừng và tìm hiểu engine/version thay vì giả định đã bật.

### Bước 4. Chạy positive và negative tests

~~~bash
docker start -a pod-security-context-lab
EXIT_CODE=$?

if [ "$EXIT_CODE" -ne 0 ]; then
  echo "FAIL: container command failed; inspect runtime output" >&2
  exit "$EXIT_CODE"
fi
~~~

**Kỳ vọng:** Process UID 10001; ghi vào `/tmp/lab.txt` thành công; ghi vào `/etc` bị từ chối. Nếu container dừng vì thiếu image, lỗi tmpfs option hoặc policy daemon, đó không phải bằng chứng negative test thành công.

### Bước 5. Dọn container lab

~~~bash
docker rm pod-security-context-lab
~~~

Lệnh chỉ xóa container tên riêng do bài lab tạo. Không dùng `docker container prune` hoặc `docker system prune`. Dữ liệu tmpfs mất khi container bị xóa.

## 13. Lab B — Kubernetes: Pod defaults, container override và PSA Restricted

**Mục tiêu:** Trên cluster `kind` riêng:

- Áp namespace PSA `restricted`.
- Dùng Pod-level defaults cho UID/GID, non-root, fsGroup và seccomp.
- Để container `app` kế thừa UID/GID; container `observer` override UID/GID riêng.
- Chỉ cho `app` ghi volume; `observer` mount RO; cả hai rootfs RO và drop capabilities.
- Thử một Pod privileged và xác minh PSA từ chối ở server-side dry-run.

**Điều kiện:** Docker/engine tương thích `kind`, `kubectl`, Bash/WSL/Linux/macOS và quyền tải node/image. Cluster tên `pod-sec-context-lab` phải chưa tồn tại; không tác động cluster khác.

### Bước 1. Tạo cluster tạm

~~~bash
set -euo pipefail
LAB_CLUSTER="pod-sec-context-lab"
CTX="kind-$LAB_CLUSTER"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: cluster already exists; use another name" >&2
  exit 1
fi

kind create cluster --name "$LAB_CLUSTER"
kubectl --context "$CTX" get nodes -o wide
~~~

Tất cả lệnh Kubernetes trong lab phải giữ `--context "$CTX"`. Kiểm lại cluster context trước khi apply; không dùng current context mặc định vì `kind create cluster` có thể thay kubeconfig current context.

### Bước 2. Tạo namespace bật PSA Restricted

~~~bash
cat > namespace.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: pod-security-lab
  labels:
    owner: pod-security-context-lab
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
YAML

kubectl --context "$CTX" apply -f namespace.yaml
kubectl --context "$CTX" get namespace pod-security-lab --show-labels
~~~

Namespace này chỉ thuộc cluster kind vừa tạo. PSA Restricted có thể từ chối Pod vi phạm trước khi scheduler đặt Pod lên node; không dùng namespace production để thử negative manifests.

### Bước 3. Tạo Pod có hai container

~~~bash
cat > secure-pod.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: secure-context-demo
  namespace: pod-security-lab
  labels:
    app: secure-context-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 20001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-ec"]
      args:
        - |
          id
          printf 'app data\n' > /work/app.txt
          sleep 3600
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /work
          readOnly: false
    - name: observer
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        runAsUser: 10002
        runAsGroup: 20002
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /shared
          readOnly: true
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 32Mi
YAML

kubectl --context "$CTX" apply --dry-run=server -f secure-pod.yaml
kubectl --context "$CTX" apply -f secure-pod.yaml
kubectl --context "$CTX" -n pod-security-lab wait \
  --for=condition=Ready pod/secure-context-demo --timeout=180s
~~~

**Kỳ vọng:** PSA chấp nhận Pod. Container `app` kế thừa UID/GID `10001:20001`; `observer` dùng UID/GID `10002:20002`. Pod-level `runAsNonRoot` và seccomp được kế thừa vì container không override. Cả hai rootfs RO; chỉ app mount volume RW.

Nếu Pod bị từ chối, đọc thông báo PSA; nếu Pending/ContainerCreating, đọc Events/logs để phân biệt policy với image pull hoặc runtime. Không tắt PSA để ép lab chạy.

### Bước 4. Kiểm effective identity và mount behavior

~~~bash
kubectl --context "$CTX" -n pod-security-lab exec secure-context-demo \
  -c app -- id

kubectl --context "$CTX" -n pod-security-lab exec secure-context-demo \
  -c observer -- id

kubectl --context "$CTX" -n pod-security-lab exec secure-context-demo \
  -c app -- sh -ec '
    test -s /work/app.txt
    if touch /etc/blocked 2>/dev/null; then
      echo "FAIL: app rootfs writable" >&2
      exit 1
    fi
    echo "PASS: app writes scratch only"
  '

kubectl --context "$CTX" -n pod-security-lab exec secure-context-demo \
  -c observer -- sh -ec '
    test -s /shared/app.txt
    if touch /shared/observer-write 2>/dev/null; then
      echo "FAIL: observer mount unexpectedly writable" >&2
      exit 1
    fi
    if touch /etc/blocked 2>/dev/null; then
      echo "FAIL: observer rootfs writable" >&2
      exit 1
    fi
    echo "PASS: observer reads shared file but cannot write either mount"
  '
~~~

**Kỳ vọng:** UID/GID khác nhau theo container; observer đọc được file do app tạo nếu volume group/mode cho phép, nhưng không ghi được qua mount RO; rootfs của cả hai container không ghi được. Nếu observer không đọc được file, kiểm ownership/mode/`fsGroup` và runtime trước khi kết luận mount RO hoạt động.

### Bước 5. Negative test: PSA từ chối privileged container

~~~bash
cat > forbidden-pod.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-privileged
  namespace: pod-security-lab
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: true
YAML

if kubectl --context "$CTX" apply --dry-run=server -f forbidden-pod.yaml; then
  echo "FAIL: PSA accepted privileged Pod" >&2
  exit 1
else
  echo "PASS: PSA rejected privileged Pod"
fi
~~~

Dry-run server gửi request tới API server nhưng không tạo Pod. **Kết quả từ chối phải nêu rõ PSA/policy violation**; lỗi kết nối, RBAC hoặc sai context không phải PASS. Nếu cluster kind/API version không bật PSA như kỳ vọng, kiểm version và namespace labels trước khi đánh giá.

### Bước 6. Kiểm manifest và dọn cluster

~~~bash
kubectl --context "$CTX" -n pod-security-lab get pod secure-context-demo -o yaml
kubectl --context "$CTX" -n pod-security-lab describe pod secure-context-demo

# Chỉ xóa cluster kind do bài lab này tạo.
kind delete cluster --name pod-sec-context-lab
~~~

Không chạy `kubectl delete pods --all -A` hoặc xóa namespace trên cluster dùng chung.

## 14. Đọc lỗi SecurityContext và chẩn đoán đúng lớp

### 14.1. Các triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần xem |
| --- | --- | --- |
| Pod bị PSA từ chối | privileged, root, thiếu seccomp, allowPrivilegeEscalation, capability hoặc host settings vi phạm level | API response, warning/audit annotation, namespace labels |
| Container không start với runAsNonRoot | Image khai UID 0 hoặc user không thể xác minh | Pod Events, image metadata, Dockerfile USER |
| App nhận EACCES khi ghi | UID/GID, mode, ACL, fsGroup, SELinux hoặc CSI/NFS | `id`, `stat`, mount info, driver logs |
| App nhận EROFS | Rootfs hoặc volume mount RO | `mountinfo`, PodSpec `readOnlyRootFilesystem`, `volumeMounts.readOnly` |
| Process không bind được port | Không có capability cần thiết hoặc port policy/kernel setting | App error, UID/capabilities, port configuration |
| App lỗi sau khi bật seccomp | Syscall cần thiết bị profile chặn | Runtime logs, seccomp audit, syscall trace trong sandbox |
| AppArmor/SELinux denial | Profile/label không cho thao tác | Audit logs ở node, profile và file labels |
| Init container fail nhưng app container an toàn | Init container có securityContext hoặc mount khác | Kiểm toàn bộ `initContainers`, events và logs |
| Container sidecar có quyền cao | Policy chỉ kiểm container chính | PodSpec tất cả containers, admission evaluation |
| Pod start chậm khi dùng fsGroup | Runtime/kubelet xử lý ownership volume lớn | Events, CSI docs, volume metadata, mount timing |

### 14.2. Kiểm tra danh tính process trong container

~~~bash
id
cat /proc/self/status | grep -E '^(Uid|Gid|Groups|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):'
~~~

Lệnh này cho biết UID/GID, supplementary groups, capability masks, `NoNewPrivs` và trạng thái seccomp của **process hiện tại** trên Linux. Không cần in toàn bộ environment vì có thể chứa secrets. Một container tối giản có thể không có `grep`; dùng debug image được phê duyệt hoặc công cụ runtime theo quy trình.

### 14.3. Kiểm mount và quyền file

~~~bash
grep -E ' /($|tmp|work|config)( |/)' /proc/self/mountinfo
stat -c 'mode=%a uid=%u gid=%g path=%n' / /tmp /work /config 2>/dev/null || true
~~~

`mountinfo` phản ánh mount namespace của process. `stat` phản ánh owner/mode nhìn thấy từ container; nó không cho biết đầy đủ ACL, SELinux label hoặc backend IAM. Khi cần, dùng `getfacl`/`ls -Z` và audit log trên node theo quyền được cấp.

### 14.4. Kiểm cấu hình Pod và từng container

~~~bash
NS="security-sandbox"
POD="example-app"

kubectl get pod -n "$NS" "$POD" -o yaml
kubectl describe pod -n "$NS" "$POD"

# Kiểm các container và securityContext trong Pod.
kubectl get pod -n "$NS" "$POD" -o json |
  jq '{
    podSecurityContext: .spec.securityContext,
    containers: [
      .spec.containers[] |
      {name, securityContext, volumeMounts}
    ],
    initContainers: [
      .spec.initContainers[]? |
      {name, securityContext, volumeMounts}
    ],
    ephemeralContainers: [
      .spec.ephemeralContainers[]? |
      {name, securityContext, volumeMounts}
    ]
  }'
~~~

Lệnh chỉ đọc API object. Đối chiếu Pod template trong Deployment/Job với Pod đang chạy vì admission mutation, rollout và controller có thể tạo cấu hình khác với manifest mà người vận hành đang xem.

### 14.5. Quy trình điều tra không làm yếu bảo vệ

1. Xác định lỗi xảy ra ở **admission**, **scheduling**, **container startup** hay **process runtime**.
2. Đọc API response, Pod Events và logs của đúng container; không chỉ nhìn trạng thái Pod tổng thể.
3. So sánh Pod-level và container-level SecurityContext để tìm override.
4. Kiểm UID/GID, capabilities, `NoNewPrivs`, seccomp/LSM và mount flags ở runtime.
5. Kiểm owner/mode/ACL/SELinux/CSI nếu lỗi liên quan volume.
6. Thử một thay đổi tối thiểu trong sandbox; giữ nguyên negative tests.
7. Chỉ xin exception có owner, lý do, phạm vi và hạn nếu ứng dụng thật sự cần một quyền bổ sung.

Không chữa lỗi bằng cách chuyển app sang root, bật privileged, thêm `SYS_ADMIN`, tắt seccomp/LSM toàn node hoặc đặt volume `0777`.

## 15. CI/CD và admission: kiểm mọi container, không chỉ Pod-level defaults

### 15.1. Các kiểm tra nên tự động hóa

- `runAsNonRoot: true` được yêu cầu ở Pod hoặc container theo policy; không có container override trái phép.
- UID/GID số được khai báo hoặc image user đã được xác minh; không chạy UID 0.
- `allowPrivilegeEscalation: false` và `capabilities.drop: ["ALL"]`; chỉ cho phép capability ngoại lệ đã duyệt.
- `privileged` không được bật; hostPID/hostIPC/hostNetwork/hostPath và runtime socket được kiểm riêng.
- `seccompProfile` là `RuntimeDefault` hoặc `Localhost` đã phê duyệt; tránh `Unconfined`.
- AppArmor/SELinux profile được kiểm theo node OS/runtime; không khai profile không tồn tại.
- `readOnlyRootFilesystem: true` cho workload phù hợp; writable volumes có mục đích, quota và owner.
- Kiểm `containers`, `initContainers` và `ephemeralContainers`, không bỏ sót sidecar.
- Namespace enforce PSA phù hợp; người deploy không có quyền hạ level hoặc xóa label.
- Image được pin digest, scan, có SBOM và chữ ký/provenance; SecurityContext không thay thế supply-chain verification.

### 15.2. Pseudocode policy (không phải manifest có thể apply)

~~~text
FOR each Pod:
  REQUIRE approved namespace security level
  REQUIRE pod runAsNonRoot = true
  REQUIRE pod seccomp profile = RuntimeDefault or approved Localhost

  FOR each container, initContainer, ephemeralContainer:
    REQUIRE privileged != true
    REQUIRE allowPrivilegeEscalation = false
    REQUIRE capabilities.drop includes ALL
    REQUIRE runAsNonRoot != false
    DENY unapproved capability additions
    REQUIRE readOnlyRootFilesystem = true unless approved exception
    REVIEW writable volume mounts and host resources

  DENY host namespaces, unapproved hostPath and runtime sockets
  REQUIRE image digest/signature policy
  AUDIT policy exceptions with owner and expiry
~~~

Đây là logic review. Cú pháp và khả năng truy cập `ephemeralContainers`/field phụ thuộc admission engine/API version. Pod Security Admission áp PSS; các yêu cầu riêng như bắt buộc rootfs RO hoặc UID cụ thể cần policy bổ sung.

### 15.3. Kiểm tra policy và exception

Một exception tốt cần có:

- Workload owner và service owner;
- Quyền cụ thể cần thêm, syscall/operation hoặc volume path cần thiết;
- Lý do không thể dùng thiết kế ít quyền hơn;
- Phạm vi container/namespace/node pool, không cấp toàn cluster;
- Thời hạn và người phê duyệt;
- Test chứng minh quyền không thể mở rộng ngoài nhu cầu;
- Kế hoạch bỏ exception sau khi ứng dụng được sửa.

Không dùng exception rộng như `privileged=true` cho toàn namespace chỉ vì một DaemonSet cần quyền host. Tách namespace, node pool và service account cho thành phần hạ tầng đặc biệt.

## 16. Checklist nghiệm thu SecurityContext

| Hạng mục | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| Pod identity | `runAsNonRoot` và UID/GID theo policy | PodSpec + `id` trong runtime |
| Container override | Không có container/init/ephemeral container hạ quyền trái phép | Manifest render + API object |
| Capabilities | Drop ALL; additions có lý do | PodSpec + `/proc/self/status` |
| Privilege escalation | `allowPrivilegeEscalation: false` | PodSpec + `NoNewPrivs` |
| Privileged | Không bật cho ứng dụng thông thường | Admission test |
| Seccomp | RuntimeDefault hoặc profile Localhost được duyệt | PodSpec + runtime/node evidence |
| AppArmor/SELinux | Profile/label được hỗ trợ và đang enforce | Node audit/profile state |
| Root filesystem | RO với workload phù hợp | PodSpec + negative write test |
| Volume mounts | RW chỉ ở đường cần thiết; owner/quota đúng | Mount inventory + positive/negative tests |
| fsGroup | Group phù hợp và driver hỗ trợ | `id`, `stat`, CSI documentation |
| Sysctls | Chỉ sysctl an toàn/được allowlist | PodSpec + node policy |
| Host access | Không unapproved host namespace/path/socket | Admission and PodSpec review |
| PSA | Namespace enforce level phù hợp, label được bảo vệ | Namespace labels + denied test |
| RBAC | Developer không tự hạ policy/namespace labels | `kubectl auth can-i` + audit |
| Image | Digest, scan, SBOM, signature/provenance | Release gate evidence |
| Runtime visibility | Có audit process/capability/LSM/volume denials | Logs/alerts/runbook |
| Exception | Có owner, phạm vi, thời hạn và review | Approval record |

**Tiêu chí hoàn thành:** Người học giải thích được Pod defaults và container override; chứng minh process non-root, capability set tối thiểu, no-new-privileges, rootfs RO và volume mount đúng; nhận biết PSA từ chối cấu hình privileged; biết SecurityContext không thay RBAC, NetworkPolicy, IAM, image verification hoặc node hardening.

## 17. Câu hỏi tự đánh giá

**Câu 1.** Pod-level `runAsUser: 10001`, container-level `runAsUser: 10002`. Process trong container đó chạy UID nào?

**Câu 2.** `fsGroup` có thể đặt trong `containers[].securityContext` không? Vì sao?

**Câu 3.** `runAsNonRoot: true` có tự thay Dockerfile USER hoặc cấp quyền ghi volume không?

**Câu 4.** Vì sao nên drop ALL capabilities trước khi thêm một capability riêng?

**Câu 5.** `allowPrivilegeEscalation: false` có thể được tin là false khi container privileged hoặc có `CAP_SYS_ADMIN` không?

**Câu 6.** `readOnlyRootFilesystem: true` có làm PVC mount RW thành read-only không?

**Câu 7.** `seccompProfile: RuntimeDefault` có bảo đảm syscall allowlist giống nhau trên mọi container runtime không?

**Câu 8.** Pod Security Admission Restricted có bắt buộc root filesystem RO không?

**Câu 9.** Một sidecar chạy privileged trong Pod có thể làm mất ý nghĩa hardening của container app như thế nào?

**Câu 10.** Nếu app không ghi được `/work`, cần kiểm những lớp nào trước khi thêm `CHOWN` hoặc `DAC_OVERRIDE`?

**Câu 11.** Một Pod có `automountServiceAccountToken: false` nhưng có explicit projected token volume. Nó có token không?

**Câu 12.** Có nên tắt SELinux/AppArmor trên toàn node để một container khởi động được không?

**Câu 13.** `sysctls` được cấu hình ở cấp nào và tại sao không nên tự thêm unsafe sysctl?

**Câu 14.** Vì sao cần kiểm initContainers và ephemeralContainers trong policy?

### Đáp án gợi ý

1. UID 10002 vì container-level value ghi đè Pod-level value cho container đó.
2. Không. `fsGroup` là PodSecurityContext field và ảnh hưởng group/volume ở phạm vi Pod.
3. Không. Nó yêu cầu process không chạy UID 0; quyền ghi còn phụ thuộc volume mount, owner/group/ACL và driver.
4. Để loại bỏ quyền không cần thiết và chỉ cấp capability tối thiểu có lý do.
5. Không. Privileged hoặc `CAP_SYS_ADMIN` có thể làm `allowPrivilegeEscalation` có hiệu lực như true.
6. Không. Nó khóa rootfs; volume RW vẫn có thể ghi trừ khi mount đó được đặt RO hoặc quyền filesystem chặn.
7. Không. Profile RuntimeDefault do runtime cung cấp và có thể khác theo runtime/phiên bản.
8. Không. Rootfs RO là hardening được khuyến nghị, nhưng không phải yêu cầu chung của PSS Restricted.
9. Sidecar privileged chia sẻ Pod network/volumes tùy cấu hình và có thể tiếp cận host resources; policy phải kiểm mọi container.
10. Kiểm UID/GID, mode/ACL, mount RO/RW, fsGroup/CSI, SELinux và volume owner trước.
11. Có thể có. `automountServiceAccountToken: false` tắt auto mount; explicit projected volume vẫn cấp token.
12. Không. Điều tra denial và điều chỉnh profile/label cụ thể trong sandbox.
13. Pod-level. Unsafe sysctl có thể ảnh hưởng host hoặc node policy và chỉ được phép khi cluster cho phép rõ ràng.
14. Chúng cũng là container workloads trong Pod và có thể nhận quyền/mount nguy hiểm nếu bị bỏ sót.

## 18. Tài liệu tham khảo

- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): Pod/container fields, UID/GID, fsGroup, capabilities và seccomp.
- [Kubernetes API — SecurityContext](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/pod-v1/#security-context): schema và phạm vi field theo API.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Privileged, Baseline, Restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce, warn, audit và namespace labels.
- [Kubernetes — Linux Kernel Security Constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): seccomp, AppArmor và SELinux.
- [Kubernetes — Safe and Unsafe Sysctls](https://kubernetes.io/docs/tasks/administer-cluster/sysctl-cluster/): phạm vi sysctls và allowlist.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): emptyDir, projected volumes và quyền mount.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): token mount và danh tính workload.
- [Docker — Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/): user, capabilities và security options.
- [Docker — Run containers as a non-root user](https://docs.docker.com/engine/containers/run/#user): process identity.
- [Docker — Read-only containers](https://docs.docker.com/reference/cli/docker/container/run/): `--read-only`, tmpfs và runtime flags.
- [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): Linux capabilities.
- [Linux man-pages — seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): syscall filtering.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): cluster sandbox dùng trong lab.

**Điểm cốt lõi:** SecurityContext đặt **quyền thực thi cho process ở đúng phạm vi**: Pod-level defaults giúp nhất quán, container-level overrides chỉ dùng khi có lý do. Hãy chạy non-root, drop capabilities, chặn privilege escalation, dùng seccomp/LSM phù hợp, đặt rootfs RO và chỉ mở writable volumes cần thiết. Sau đó kiểm chứng **effective runtime settings**, kết hợp PSA/admission và RBAC, rồi duy trì image verification, network/storage controls và monitoring. Không coi một field SecurityContext đơn lẻ là bảo đảm an toàn cho toàn bộ Pod hoặc node.


