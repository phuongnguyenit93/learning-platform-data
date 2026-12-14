# Kiểm thử seccomp, capabilities và quyền ghi tệp

Một container chạy với `runAsNonRoot: true` **không tự động an toàn**: process vẫn có thể sở hữu capabilities không cần thiết, sử dụng syscall không phù hợp, ghi vào các vùng filesystem nhạy cảm hoặc lợi dụng volume/mount có quyền quá rộng. Ngược lại, Pod có đủ các trường `seccompProfile: RuntimeDefault`, `capabilities.drop: ["ALL"]` và `readOnlyRootFilesystem: true` trên YAML cũng **chưa đủ chứng minh các kiểm soát thực sự hoạt động**. Cần kết hợp kiểm cấu hình, quan sát bên trong runtime, thử hành vi được phép/bị từ chối và ghi bằng chứng để tránh “paper compliance”.

Bài **“Kiểm thử seccomp, capabilities và quyền ghi tệp”** thuộc chương **Kiểm chứng bảo mật** của module `DEVSECOPS_CONTAINER_SECURITY`. Module bao quát vòng đời bảo mật container từ thiết kế image, quét CVE/SBOM, registry đến quyền Linux, Secrets, chính sách Kubernetes Pod, giám sát runtime và ứng phó sự cố. Bài này tập trung sâu vào ba lớp hạn chế runtime ở **Linux containers**: syscall filtering bằng seccomp, privilege bằng Linux capabilities và khả năng ghi của root filesystem, mount/volume. Các kiểm soát bổ sung như non-root UID, no-new-privileges, SELinux/AppArmor, RBAC và admission được đưa vào để giải thích kết quả kiểm thử đúng ngữ cảnh.

> **Nguyên tắc:** kiểm thử theo ba tầng **desired state → effective state → behavior**. YAML/CLI flags cho biết *ý định*; `/proc/self/status` và thông tin runtime giúp xác định *trạng thái thực*; một phép thử vô hại có expected allow/deny mới hỗ trợ chứng minh *hành vi*. Không suy “được bảo vệ hoàn toàn” từ một lần `grep Seccomp` hay một lỗi `Permission denied` không rõ nguyên nhân.

**An toàn phòng lab:** Các lệnh chỉ được chạy trên Docker host/namespace Kubernetes **sandbox được phê duyệt**. Không dùng `--privileged`, không vô hiệu seccomp bằng `unconfined` để so sánh, không mount `docker.sock`/`/proc`/`/sys` từ host, không dùng `CAP_SYS_ADMIN`, không chạy mã khai thác hoặc cố truy cập credential thật. Lệnh có placeholder image chỉ thực thi sau khi người học thay bằng image **đã phê duyệt và pin digest**, được biết chứa các utility cần thiết. Không thay cluster-wide policy/node config trong lab. Mọi test tạo file dùng tên riêng trong namespace/container thử nghiệm, và cleanup chỉ xóa đúng tài nguyên lab sau khi evidence đã thu.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích cơ chế seccomp (mode, filter, syscalls, errno), giới hạn của `RuntimeDefault` và khác biệt giữa policy cấu hình với runtime enforcement.
2. Đọc `Seccomp`, `Seccomp_filters` và các trạng thái `CapInh`/`CapPrm`/`CapEff`/`CapBnd`/`CapAmb` cùng `NoNewPrivs` trong `/proc/self/status`.
3. Giải thích Linux capabilities và lý do drop `ALL` quan trọng hơn chỉ chạy non-root; giới hạn các exception như `NET_BIND_SERVICE`.
4. Phân biệt `allowPrivilegeEscalation: false` với Linux capabilities và seccomp, hiểu `no_new_privs` trong phạm vi thích hợp.
5. Kiểm `readOnlyRootFilesystem`, DAC permissions, immutable image layers, writable overlay và writable volumes/`emptyDir`/tmpfs.
6. Thiết kế positive/negative controls không phá hoại, đo cả expected allow và expected deny, phân loại lỗi EPERM/EACCES/EROFS đúng bối cảnh.
7. Thực hiện các lab Docker và Kubernetes có thể lặp lại, không đòi hỏi host privilege hoặc truy cập dữ liệu thật.
8. Dùng admission/Pod Security Standards, policy-as-code, CI và runtime audit để xác minh baseline không bị drift.
9. Xử lý vấn đề portability giữa Linux amd64/arm64, container runtimes, kernel versions và môi trường Windows.
10. Lập evidence manifest, security validation matrix và checklist production cho từng workload.

## 1. Kiểm chứng bảo mật là gì?

### 1.1. “Configured” khác “enforced”

| Mức | Câu hỏi | Bằng chứng điển hình | Giới hạn |
| --- | --- | --- | --- |
| **Declared** | Pod/Docker command khai chính sách gì? | Pod spec, Deployment template, `docker inspect` | Có thể có defaults và overrides; cấu hình không chứng minh kernel đã thực thi |
| **Effective** | Process có trạng thái runtime nào? | `/proc/self/status`, container runtime/CRI metadata | Biết filter mode/capability masks, chưa chứng minh từng syscall/path được chặn |
| **Behavioral** | Thao tác vô hại cho phép/bị từ chối như kỳ vọng? | Expected allow/deny tests, exit code, errno, audit | Một test chỉ kiểm một trường hợp; không chứng minh mọi đường tấn công đều bị chặn |
| **Operational** | Chính sách có được duy trì trên tất cả node/restarts/releases? | CI, admission logs, runtime monitoring, drift alerts | Cần phạm vi/version/owner và kiểm định kỳ |

### 1.2. Ba câu hỏi bắt buộc cho mỗi test

1. **Cái gì đáng lẽ được phép?** Ví dụ ứng dụng được ghi vào volume `/work`.
2. **Cái gì phải bị từ chối?** Ví dụ ghi vào root filesystem ngoài writable mounts, hoặc yêu cầu syscall bị profile riêng chặn.
3. **Làm sao biết nguyên nhân từ chối?** Đối chiếu same user, mount mode, seccomp profile, capability sets và syscall/errno, tránh nhầm EACCES (DAC) với EROFS (read-only mount).

### 1.3. Không biến test thành cuộc thử phá isolation

Bài lab kiểm những tác vụ **vô hại** như đọc `/proc/self/status`, tạo file thử trong `/tmp` của container hoặc xác minh chính sách runtime. Không thử container escape, privileged mounts, token access, kernel exploits, phá cgroups hoặc tải binaries đáng ngờ. Nếu cần test syscall-specific có tính xâm lấn, dành cho security engineering trên runner cô lập với policy và chủ sở hữu được duyệt.

## 2. Ba lớp kiểm soát và vai trò của kernel

~~~mermaid
flowchart TB
  APP["Process ứng dụng trong container"]
  USER["UID/GID, DAC, file/mount permissions"]
  CAPS["Linux capabilities + no_new_privs"]
  SECC["seccomp syscall filters"]
  VFS["VFS + read-only root mount, writable volumes"]
  KERNEL["Linux host kernel"]
  APP --> USER
  APP --> CAPS
  APP --> SECC
  APP --> VFS
  USER --> KERNEL
  CAPS --> KERNEL
  SECC --> KERNEL
  VFS --> KERNEL
~~~

Seccomp chặn/hạn chế **syscalls** theo filter, không hiểu mục đích nghiệp vụ hay mọi pathname. Capabilities chia nhỏ phần quyền kernel truyền thống của root. `readOnlyRootFilesystem` ngăn ghi vào **root filesystem mount**, nhưng không tự khóa volumes hay network. UID/GID, DAC, SELinux/AppArmor, container namespaces, cgroups, admission, host hardening và RBAC là những lớp riêng; không được thay thế lẫn nhau.

### 2.1. Tại sao cần kết hợp?

| Mối đe dọa | Seccomp | Capabilities | Read-only rootfs | Bổ sung |
| --- | --- | --- | --- | --- |
| Process gọi syscall nhạy cảm | Giới hạn syscall theo profile | Có thể là điều kiện kernel quyền | Không trực tiếp | Runtime audit, LSM, app hardening |
| Process cố dùng quyền kernel | Có thể hạn chế đường syscall | Drop các capability không cần | Không trực tiếp | Non-root UID, no-new-privileges |
| Process sửa application binary/config trong image rootfs | Không phải kiểm soát path chính | Một phần qua DAC overrides | Chặn ghi trên rootfs | File integrity, signed image, writable mounts |
| Process ghi dữ liệu ngoài dự kiến vào PVC | Không tự biết mount/path | Không tự ngăn | PVC riêng vẫn có thể ghi | DAC/ACL, mount readOnly, volume policy, app identity |
| Attacker chạy code trong workload | Giảm bề mặt syscall | Giảm quyền | Hạn chế ghi/persistence | NetworkPolicy, SA/RBAC, secrets, detection |

### 2.2. Giả định nền tảng

Các lệnh và trường `seccompProfile`, `capabilities`, `readOnlyRootFilesystem` chủ yếu áp dụng **Linux containers**. Kubernetes Windows containers không hỗ trợ seccomp/capabilities Linux và read-only rootfs theo cùng cách; cần Windows identity/ACL/HostProcess controls. Không đưa Linux-specific fields vào Windows Pod rồi kết luận policy đã bảo vệ đa OS.

## 3. Seccomp: filter syscalls, không phải sandbox toàn năng

### 3.1. Seccomp là gì?

Seccomp (secure computing mode) là cơ chế kernel Linux giới hạn syscall mà process có thể gọi. Với `SECCOMP_MODE_FILTER`, chương trình BPF/classic BPF trả action như allow, errno, kill, trap hoặc log theo filter và phiên bản kernel/libseccomp. Filter thường được container runtime cấu hình trước khi khởi chạy process. Filter được kế thừa bởi các child processes; sau khi áp, process không thể đơn giản tự bỏ filter để nới quyền.

### 3.2. Seccomp modes trong `/proc/self/status`

| Giá trị `Seccomp` | Diễn giải |
| --- | --- |
| `0` | Không có seccomp mode áp cho process đó |
| `1` | Strict mode, chỉ nhóm syscall rất hạn chế |
| `2` | Filter mode; có seccomp filter |

`Seccomp_filters` (nếu kernel cung cấp) có thể hiển thị số filters gắn với process. **`Seccomp: 2` không chứng minh filter là profile `RuntimeDefault`, không chứng minh syscall X bị deny và không loại trừ filter rộng**. Cần kiểm declared runtime profile, node config và hành vi khi được phép.

### 3.3. Docker default seccomp

Docker Engine trên Linux thông thường áp một seccomp profile mặc định cho container, theo runtime/daemon version/config; profile thường dùng allowlist các syscalls với default deny/errno cho syscall không có rule cho phép. Tập syscalls thay đổi theo kernel, architecture, runtime và phiên bản Docker. Không hardcode “mọi bản Docker đều chặn syscall X”; hãy kiểm actual profile/effective behavior.

### 3.4. Kubernetes seccomp

Kubernetes hỗ trợ:

- `seccompProfile.type: RuntimeDefault`: dùng profile mặc định của runtime cho Linux container.
- `seccompProfile.type: Localhost` với `localhostProfile`: chỉ dùng profile có sẵn tại vị trí được kubelet cho phép trên **từng node**; bảo trì/distribution thuộc platform owner.
- `seccompProfile.type: Unconfined`: không áp seccomp confinement tại tầng này; không dùng làm baseline an toàn.

Mặc định `SeccompDefault` ở kubelet phụ thuộc feature/configuration của cụm và phiên bản; không suy thiếu `seccompProfile` đồng nghĩa RuntimeDefault hoặc Unconfined. **Đặt rõ `RuntimeDefault`** trong manifest cho mục tiêu kiểm chứng sẽ giảm ambiguity.

### 3.5. Rủi ro khi nhìn một lần syscall thất bại

Một thao tác nhận `Operation not permitted` có thể do seccomp, thiếu capability, user namespace, AppArmor/SELinux, admission/mount policy hoặc kernel permission khác. Muốn kết luận **seccomp** chặn syscall, cần filter/audit evidence hoặc thử đối chiếu có kiểm soát giữ các yếu tố khác không đổi. Không tắt seccomp trên production để “chứng minh”.

### 3.6. Cấu hình seccomp trong Pod

~~~yaml
# Phần trích Pod spec dành riêng cho Linux.
spec:
  os:
    name: linux
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      securityContext:
        allowPrivilegeEscalation: false
~~~

`securityContext.seccompProfile` ở Pod áp cho containers không override; container-level field có thể override nếu policy cho phép. Admission cần kiểm Pod và container/init/ephemeral containers theo API version, không chỉ một vị trí.

## 4. Linux capabilities: quyền kernel cần được thu nhỏ

### 4.1. Capabilities là gì?

Linux chia quyền kernel của superuser thành các **capabilities** như:

| Capability | Ví dụ rủi ro/công dụng | Nhận định |
| --- | --- | --- |
| `CAP_NET_BIND_SERVICE` | Bind port thấp khi kernel/network namespace yêu cầu | Có thể là exception rất hẹp, nhưng Linux sysctl có thể cho unprivileged bind |
| `CAP_NET_RAW` | Raw sockets, một số network tools | Bỏ nếu app không cần; ping thành công không tự chứng minh capability này |
| `CAP_NET_ADMIN` | Đổi route/firewall/network stack | Không cấp cho app thông thường |
| `CAP_SYS_PTRACE` | Truy cập/inspect process theo kernel checks | Nguy hiểm nếu process/namespace cùng trust domain |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số DAC file permission checks | Không đồng nghĩa ghi được read-only filesystem |
| `CAP_CHOWN` | Chown files | Thường không cần ở runtime app |
| `CAP_SETUID` / `CAP_SETGID` | Thay đổi process UID/GID theo giới hạn | Cần review nếu image có helpers |
| `CAP_SYS_ADMIN` | Rất nhiều thao tác host/kernel nhạy cảm | Không dùng như quick fix |

Không phải danh sách đầy đủ; tham khảo `capabilities(7)` theo kernel và distro thực. Docker/Kubernetes có thể cấp một tập capabilities mặc định, **không giả định non-root container tự có CapBnd=0**.

### 4.2. Năm capability sets trong Linux

- **CapInh (Inheritable):** khả năng ảnh hưởng privilege khi exec theo rules.
- **CapPrm (Permitted):** khả năng process có thể kích hoạt trong effective set.
- **CapEff (Effective):** quyền đang hiệu lực khi kernel check capability.
- **CapBnd (Bounding):** giới hạn khả năng có thể đạt được khi exec, không tự là danh sách quyền hiện đang effective.
- **CapAmb (Ambient):** capabilities có thể đi qua exec không privileged theo các điều kiện kernel.

`CapEff=0` là hữu ích nhưng không thay kiểm `CapPrm`/`CapBnd`/`CapAmb` và file capabilities. `capabilities.drop: ["ALL"]` trong Pod hoặc `--cap-drop=ALL` của Docker nên được kiểm bằng các masks sau khi runtime khởi chạy.

### 4.3. Drop ALL là baseline; add-back cần lý do

~~~yaml
securityContext:
  capabilities:
    drop: ["ALL"]
  allowPrivilegeEscalation: false
~~~

Nếu ứng dụng thực sự cần bind cổng thấp ở môi trường áp hạn chế port, có thể xem `NET_BIND_SERVICE` theo exception có owner, test và expiry. Đừng thêm `SYS_ADMIN`/`NET_ADMIN` chỉ vì một command báo EPERM; điều tra syscall, process UID và Linux sysctls trước.

### 4.4. No-new-privileges và `allowPrivilegeEscalation`

`allowPrivilegeEscalation: false` trong Kubernetes Linux thông thường yêu cầu `no_new_privs`, làm giảm khả năng gain privileges qua `execve` (ví dụ setuid binaries/file capabilities). Nó **không xóa mọi capability đang có** và không thay seccomp hay mount restrictions. Với privileged containers hoặc `CAP_SYS_ADMIN`, Kubernetes có điều kiện khiến hiệu quả trường này khác kỳ vọng; admission phải reject cấu hình đặc quyền đó cho app.

### 4.5. Tác động của runtime UID

Chạy UID 10001 thường có CapEff thấp hơn root, nhưng vẫn cần drop capabilities, no-new-privileges và quyền file/mount phù hợp. Một app không cần khả năng sửa DAC/ownership, mount host hoặc bind port thấp khi cluster đã cấu hình unprivileged port range thì nên tránh cấp exception không cần.

## 5. Quyền ghi tệp: read-only rootfs không phải “mọi nơi read-only”

### 5.1. Các lớp filesystem khác nhau

| Vùng | Ví dụ | Kỳ vọng kiểm chứng |
| --- | --- | --- |
| Image layers | Base + application files | Layers content-addressed, không thay trực tiếp |
| Container writable layer | Overlay/upperdir phía runtime | Có thể ghi khi rootfs mount read-write |
| Read-only root filesystem | `readOnlyRootFilesystem: true` hoặc Docker `--read-only` | Ghi lên rootfs thường thất bại với `EROFS` |
| Writable mount | `emptyDir`, tmpfs, PVC, bind mount RW | Có thể ghi theo mount mode và DAC/ACL |
| Read-only volume mount | `volumeMounts[].readOnly: true` | Không cho ghi qua mount đó, không tự hạn chế consumer khác |
| Pseudo filesystem | `/proc`, `/sys`, `/dev` | Runtime áp semantics/permissions riêng |

### 5.2. Vì sao `/tmp` dễ gây hiểu nhầm?

Nhiều image có thư mục `/tmp` mode 1777, viết được khi rootfs RW. Khi `--read-only`/`readOnlyRootFilesystem` bật, `/tmp` trên rootfs có thể trở thành không thể ghi, gây lỗi runtime của ứng dụng. Cách đúng là tạo **một writable mount rõ ràng và giới hạn** như tmpfs hoặc `emptyDir` ở `/tmp`/`/work`, không tắt read-only rootfs toàn bộ.

### 5.3. Read-only rootfs không chặn ghi vào writable PVC

Một process với `readOnlyRootFilesystem: true` vẫn có thể ghi vào PVC được mount `readOnly: false` nếu DAC/ACL cho phép. Điều này có thể đúng vì app cần lưu dữ liệu, nhưng không chứng minh file integrity của volumes. Kiểm mọi `volumeMounts`, `subPath`, hostPath, CSI, mount options và quyền user.

### 5.4. DAC, mount mode và errno phải phân biệt

| Hiện tượng | Nguyên nhân có thể | Kiểm thêm |
| --- | --- | --- |
| `Read-only file system` (`EROFS`) | Mount read-only | `/proc/self/mountinfo`, effective mount |
| `Permission denied` (`EACCES`/`EPERM`) | UID/GID/DAC, LSM, capabilities, seccomp hoặc policy | `id`, `stat`, mount options, audit |
| `No space left on device` | Storage limit, tmpfs/emptyDir quota, disk full | Volume limits/metrics |
| `Operation not permitted` khi chmod/chown | Ownership, capability, filesystem/LSM | Effective UID/cap sets, policy |

Một thao tác ghi thất bại **không đủ để xác nhận readOnlyRootFilesystem** nếu thư mục vốn không writable đối với user đó. Dùng **cùng user/cùng image**, so test baseline rootfs RW với rootfs RO và mountinfo/errno trong sandbox.

### 5.5. Bảo vệ ngoài rootfs

Filesystem immutability cần thêm image digest pinning/signature/provenance, non-root, minimal writable paths, DAC/SELinux/AppArmor, Secret volumes chỉ đọc và audit. Read-only rootfs **không** ngăn network egress hoặc đọc secrets được mount; không coi nó là chống data exfiltration.

## 6. Thiết kế bài kiểm thử reproducible

### 6.1. Phép thử phải cố định đầu vào

Mỗi case gồm:

- Image reference là immutable digest của image Linux sandbox (có `sh`, `cat`, `grep`, `touch`, `id`).
- Runtime/CRI version, kernel, architecture, container ID hoặc Pod UID và node.
- UID/GID, no-new-privileges, seccomp type, capability add/drop, rootfs mount mode.
- Volume mounts và quyền root/path.
- Lệnh thử, expected output/exit code/errno và cách thu logs.
- Negative control, positive control và rollback/cleanup.

Không dùng `latest`, tag mutable hoặc tự pull image lạ để hoàn thành lab. Học viên thay ký hiệu `<APPROVED_IMAGE>` bằng local/registry digest do giảng viên cấp.

### 6.2. Không dùng một negative test duy nhất

| Test | Expected allow | Expected deny | Bằng chứng |
| --- | --- | --- | --- |
| Seccomp | Process chạy `cat`, `id`, `echo` bình thường | Syscall cụ thể bị profile approved chặn, nếu có controlled test | `Seccomp` mode + policy ID + syscall audit/errno |
| Capabilities | Process thường chạy không cần cap | CapEff/CapBnd không chứa quyền bị cấm | `/proc/self/status` + runtime config |
| Rootfs | Đọc application config, chạy binary | Ghi vào path writable trong baseline nhưng RO sau bật flag | Exit status/errno + mountinfo |
| Volumes | Ghi vào mount `/work` được phê duyệt | Ghi vào read-only mount hoặc path không nằm trong allowlist | Mountinfo/DAC + write test |
| no-new-privileges | Executable không privileged vẫn chạy | Không gain privilege qua exec | `NoNewPrivs: 1` + approved targeted tests |

### 6.3. Chia PASS/FAIL/UNKNOWN

**PASS:** config đúng, runtime evidence khớp và positive/negative behavior tests trong phạm vi đạt. **FAIL:** thiếu policy bắt buộc, capability trái allowlist, rootfs ghi được ngoài allowed mount hoặc evidence xác nhận syscall forbidden được phép. **UNKNOWN:** test không chạy, agent/CRI không hỗ trợ đọc filter, arch không supported, admission deny trước runtime hoặc output thiếu/không giải thích được. UNKNOWN không phải PASS.

### 6.4. Ghi “lý do bị deny”

Một `EROFS` khi ghi root mount giúp chứng minh read-only flag có tác dụng cho mount đó. Một `EACCES` có thể do non-root UID, không chứng minh rootfs RO. Một `EPERM` của syscall có thể do capability bị drop, seccomp hoặc LSM; cần filter/audit/capability comparison trước khi gán nguyên nhân.

### 6.5. Kiểm cả sau restart, node đổi và image mới

Policy drift thường xuất hiện khi controller tạo Pod mới, image tag bị cập nhật, node có runtime khác hoặc namespace admission label thay đổi. Security validation cần được chạy trong CI trước deploy, admission khi tạo Pod và runtime/canary sau deploy.

## 7. Chuẩn bị sandbox Docker/Kubernetes an toàn

### 7.1. Kiểm tra context trước khi chạy

~~~sh
# Docker CLI đang trỏ tới daemon nào?
docker context show
docker version

# Kubernetes context và namespace: chỉ được xem trong lab đã cho phép.
kubectl config current-context
kubectl -n container-security-lab get pods
~~~

Đừng tiến hành nếu Docker context trỏ production host hoặc kubeconfig trỏ production cluster ngoài phạm vi. Quyền truy cập Docker daemon gần như trao quyền cao trên host trong nhiều cấu hình; chỉ người được ủy quyền mới dùng Docker commands.

### 7.2. Chọn image cho phép đo

Image test nên:

- Được cấp dưới dạng `repo@sha256:<VALID_DIGEST>` hoặc local image ID đã kiểm.
- Có utilities cần dùng; không cài package vào host/container production.
- Không chứa secret, không có host mounts.
- Không cần root UID, CAP_SYS_ADMIN, privileged hoặc network egress.
- Chạy được trên Linux amd64/arm64 node pools được dùng cho bài.

Nếu image distroless không có shell/`cat`, không sửa production image chỉ để có công cụ. Dùng **một test image riêng** có nguồn gốc rõ ràng và policy tương đương cho bài lab; runtime production được kiểm bằng node/agent evidence thích hợp.

### 7.3. Không truy cập secrets trong quá trình kiểm

Không dùng `kubectl exec -- cat /var/run/secrets/...`, không dump environment variables, không đọc kubeconfig/tokens của workload. Chỉ cần `/proc/self/status`, mountinfo có chọn lọc, metadata runtime, log probe không nhạy cảm và Pod spec.

### 7.4. Thu logs trước khi cleanup

Khi test trên Kubernetes, dùng Pod riêng `restartPolicy: Never` và xem `kubectl logs` sau khi process kết thúc. Cleanup chỉ được thực hiện trên namespace lab, bằng giảng viên/owner được phép, **sau khi** ghi evidence. Không dùng `kubectl delete --all` hay `docker system prune`.

## 8. Lab A — Docker: quan sát seccomp, capabilities và no-new-privileges

### 8.1. Mục tiêu

Thu runtime evidence của một process Linux: `Seccomp`, `Seccomp_filters`, `NoNewPrivs` và năm capability masks. Đây là **test trạng thái**, chưa phải kiểm tất cả syscall-level restrictions. Không chạy privileged hoặc unconfined.

### 8.2. Prerequisites

- Docker context trỏ đúng **sandbox** và cho phép khởi động container test.
- Image Linux đã phê duyệt, được tải sẵn vào local image store, chứa `sh` và `grep`.
- Thay `<APPROVED_LINUX_IMAGE>` bằng repo@sha256:digest hoặc image ID thật.
- Không chạy lệnh nếu dùng Windows container daemon mode, thiếu image hoặc thiếu quyền.

### 8.3. Lệnh thu trạng thái

~~~sh
# Bash/Unix shell của máy sandbox; image đã được preload trước lab.
docker run --rm --pull=never --network=none \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  <APPROVED_LINUX_IMAGE> sh -ec '
    echo "== identity ==";
    id;
    echo "== effective process security ==";
    grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp|Seccomp_filters):" /proc/self/status
  '
~~~

Không thay placeholder bằng image chưa được xác minh. Docker CLI không cho phép truyền literal `<APPROVED_LINUX_IMAGE>` vào shell vì dấu `<`/`>` có thể được hiểu là redirection; **phải thay thành một reference hợp lệ trước khi chạy**.

### 8.4. Kết quả kỳ vọng có điều kiện

~~~text
uid=10001 gid=10001 ...
CapInh: 0000000000000000
CapPrm: 0000000000000000
CapEff: 0000000000000000
CapBnd: 0000000000000000
CapAmb: 0000000000000000
NoNewPrivs: 1
Seccomp: 2
Seccomp_filters: <N>
~~~

Đây là **ví dụ lý tưởng**, không phải output đã chạy thật. `Seccomp: 2` chỉ xuất hiện nếu Docker daemon/runtime thực áp filter; `Seccomp_filters` có thể không được kernel hỗ trợ hoặc chứa nhiều filters inherited. Nếu giá trị khác, ghi actual output và đánh giá với runtime policy, không đổi expected để có PASS.

### 8.5. Diễn giải

- `NoNewPrivs: 1` hỗ trợ xác minh `no-new-privileges` được áp cho process.
- `CapBnd=0` với drop ALL cho thấy quyền kernel không thể đơn giản được lấy lại qua exec theo bounding set.
- `CapEff=0`/`CapPrm=0` phù hợp least privilege; để bảo đảm toàn process tree cần xem runtime monitoring/app behavior.
- `Seccomp: 2` hỗ trợ nhận biết có filter nhưng chưa chỉ ra rules cụ thể. Cần đối chiếu Docker/CRI config và/hoặc controlled syscall tests nếu muốn kiểm profile chi tiết.

### 8.6. Case âm tính mang tính phân tích

Nếu `Seccomp: 0` trong khi policy yêu cầu filter mode, đánh **FAIL** hoặc điều tra runtime/daemon configuration và container overrides. Nếu `CapBnd` còn nonzero khi drop ALL, xác minh process đang quan sát thuộc đúng test container, docker context và flags. Nếu `NoNewPrivs: 0` khi đã set true, đánh failure/unknown tùy evidence và kiểm host/runtime; không “sửa” bằng cách bật privileged.

### 8.7. Điều kiện PASS

Ghi image digest, Docker Engine version, host OS/arch, đầy đủ masks và thời điểm; `CapBnd/CapEff` zero, `NoNewPrivs` đúng và seccomp filter enabled theo policy. Không đưa dữ liệu `/proc/self/environ` hay credentials vào evidence.

## 9. Lab B — Docker: xác minh write denial và writable tmpfs

### 9.1. Mục tiêu và phương pháp

Thực hiện ba phép thử trên **cùng image, cùng UID và cùng capability/no-new-privileges baseline**:

1. Rootfs mặc định RW: ghi file vô hại ở `/tmp` kỳ vọng thành công (control).
2. Rootfs RO không có mount tại `/tmp`: thao tác tương tự phải thất bại.
3. Rootfs RO + tmpfs tại `/tmp`: ghi được ở mount, nhưng rootfs vẫn RO.

Đây là cách cô lập tác động `--read-only` tốt hơn thử ghi `/etc` dưới non-root UID (vốn có thể luôn EACCES).

### 9.2. Kiểm điều kiện image

Image lab phải có `/tmp` trên **root filesystem**, mode cho phép UID 10001 ghi khi mount RW (thường 1777), và không có volume mặc định ghi đè `/tmp`. Dockerfile `VOLUME /tmp` hoặc runtime auto-mounted `/tmp` có thể làm test #2 sai. Giảng viên phải inspect image metadata và xác nhận thư mục trước khi test.

### 9.3. Positive control — rootfs RW (lab only)

~~~sh
docker run --rm --pull=never --network=none \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  <APPROVED_LINUX_IMAGE> sh -ec '
    id;
    touch /tmp/secval-write-probe;
    test -f /tmp/secval-write-probe;
    echo "PASS: /tmp is writable in RW control"
  '
~~~

Đây **không** phải cấu hình an toàn được khuyến nghị cho production; chỉ là positive control trong disposable sandbox. Không có mount host và không ghi bên ngoài container.

### 9.4. Negative control — rootfs RO không có tmpfs

~~~sh
docker run --rm --pull=never --network=none \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  <APPROVED_LINUX_IMAGE> sh -ec '
    if touch /tmp/secval-write-probe 2>/dev/null; then
      echo "FAIL: wrote to /tmp even though no writable mount is expected";
      exit 1;
    fi;
    echo "PASS: root filesystem write blocked"
  '
~~~

Nếu một image có `VOLUME /tmp` hoặc Docker runtime tạo writable mount ở đó, lệnh có thể **không thất bại**; đó là phát hiện cần kiểm `docker inspect`/mountinfo, không nên bỏ qua. Shell redirection sang `/dev/null` dùng device pseudo filesystem bình thường, không ghi vào rootfs.

### 9.5. Khôi phục chức năng hợp lệ bằng tmpfs riêng

~~~sh
docker run --rm --pull=never --network=none \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m,mode=1777 \
  <APPROVED_LINUX_IMAGE> sh -ec '
    touch /tmp/secval-write-probe;
    test -f /tmp/secval-write-probe;
    echo "PASS: explicitly mounted tmpfs writable";
    grep " /tmp " /proc/self/mountinfo || true
  '
~~~

Output `/proc/self/mountinfo` thường cho thấy tmpfs mount (layout tùy kernel/runtime). `tmpfs` có giới hạn size nên test không tạo file lớn. Không mount host path, PVC hoặc Secret để thử.

### 9.6. Giải thích control kết quả

| Case | Rootfs mode | `/tmp` mount | Ghi ở `/tmp` | Kết luận |
| --- | --- | --- | --- | --- |
| A | RW | Không | PASS expected | Xác minh UID/image có khả năng ghi để phép thử có ý nghĩa |
| B | RO | Không | DENY expected | Chứng minh rootfs RO trên đường ghi này, nếu mountinfo xác nhận |
| C | RO | tmpfs RW | PASS expected | App có writable path tối thiểu; rootfs không vì vậy trở thành RW |

Đừng coi lỗi ở case A là PASS: nếu không có positive control, case B có thể thất bại do DAC chứ không phải RO. Đừng coi case C cho phép ghi là bypass nếu tmpfs là mount **được phê duyệt**.

### 9.7. Điều kiện PASS

Ba case có actual exit status/output, đúng image/UID/caps/seccomp runtime, rootfs/mount evidence và giải thích được lý do. Nếu kết quả khác, ghi FAIL/UNKNOWN; không sửa file trên host để làm test qua.

## 10. Lab C — Docker: kiểm capability masks và exception nhỏ

### 10.1. Negative test — drop ALL

Chạy lại Lab A và ghi các masks, đặc biệt `CapBnd`, `CapPrm`, `CapEff`. Không dùng các phép thử can thiệp host/network để “chứng minh” thiếu `SYS_ADMIN`/`NET_ADMIN`; masks là bằng chứng trực tiếp hơn cho scope hạn chế.

### 10.2. So sánh với một exception được phê duyệt

Trong sandbox riêng, chỉ để quan sát effect của một add-back hẹp:

~~~sh
docker run --rm --pull=never --network=none \
  --user 10001:10001 \
  --cap-drop=ALL \
  --cap-add=NET_BIND_SERVICE \
  --security-opt no-new-privileges:true \
  --read-only \
  <APPROVED_LINUX_IMAGE> sh -ec '
    id;
    grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status
  '
~~~

`CapBnd` thường có bit cho `CAP_NET_BIND_SERVICE` (capability number 10; hex mask `0000000000000400`), nhưng `CapEff`/`CapPrm` có thể khác khi UID non-root, image file caps, runtime và `no_new_privs` can thiệp. **Không lấy CapBnd khác zero làm bằng chứng app đang thực sự sử dụng quyền.**

### 10.3. Tại sao không dùng phép thử “bind port 80” làm oracle?

Linux cho phép cấu hình `net.ipv4.ip_unprivileged_port_start` theo network namespace; trên nhiều container environments giá trị có thể là 0 nên process non-root bind được port thấp **không cần** `CAP_NET_BIND_SERVICE`. Do đó bind thành công không chứng minh capability đang effective, bind thất bại không nhất thiết do thiếu capability. Nếu app cần ngoại lệ thật, kiểm sysctl, CapEff và test service trong sandbox theo use case.

### 10.4. Cách đọc hex masks

Nếu có `capsh` từ image test được phê duyệt:

~~~sh
# Thực hiện trong môi trường lab có libcap/capsh, không cài lên node production.
capsh --decode=0x0000000000000400
~~~

Nếu tool không có, dùng kernel capability number reference và bitmask calculation có kiểm chứng. Không giải mã mask bằng cách dựa vào filename hay container label. Không chạy `setcap`/`chown`/`chmod` trên host để thử privilege.

### 10.5. Điều kiện PASS

Học viên so sánh đúng `drop ALL` với `drop ALL + NET_BIND_SERVICE`, nêu CapBnd vs CapEff khác nhau và giải thích vì sao low-port bind không phải phép thử đặc hiệu. **Exception phải có owner và justification**, không được coi là baseline mặc định.

## 11. Lab D — Thử seccomp filter trong process riêng, không tắt Docker default

### 11.1. Vì sao cần bài thử bổ sung?

Kiểm `Seccomp: 2` cho thấy một filter tồn tại, nhưng không chứng minh syscall cụ thể được deny. Bài nâng cao này tạo **một filter hạn chế bổ sung chỉ trong process test**: chặn syscall vô hại `getpid` bằng EPERM, cho các syscall khác đi tiếp qua lớp filter này. Filter của container runtime **vẫn được giữ nguyên** và tiếp tục áp dụng; không dùng `Unconfined`. Filter bổ sung mất hiệu lực khi process test kết thúc.

### 11.2. Giới hạn rất rõ

- Chỉ dành cho **Linux x86_64**; syscall number, audit architecture constant và ABI là architecture-specific.
- Cần Python 3 có `ctypes`; test image phải được approved và pin digest.
- Không tạo filter trên host process; chỉ thực thi trong container `--network=none --cap-drop=ALL --read-only`.
- Kernel/container runtime có thể không cho `prctl(PR_SET_SECCOMP)`; khi đó kết quả là **NOT EXECUTED/UNKNOWN**, không phải bằng chứng RuntimeDefault tắt.
- Chỉ chứng minh **filter do test process tự gắn** hoạt động. Không chứng minh Docker `RuntimeDefault` chặn `getpid` (mặc định hầu hết runtime phải cho phép syscall này).
- Không dùng mã này trong workload production; chỉ trên disposable sandbox.

### 11.3. Chương trình Python standard library

Người học có thể lưu trong **thư mục lab của mình** thành `seccomp-self-test.py`. Worker không tạo file lab nào trong module; đây là nội dung bài học.

~~~python
#!/usr/bin/env python3
"""X86_64-only self-imposed seccomp-BPF check, isolated sandbox only."""
import ctypes as C
import errno
import platform
import sys

if platform.machine().lower() not in ("x86_64", "amd64"):
    print("SKIP: only Linux x86_64 syscall numbers supported")
    sys.exit(0)

class SockFilter(C.Structure):
    _fields_ = [
        ("code", C.c_ushort),
        ("jt", C.c_ubyte),
        ("jf", C.c_ubyte),
        ("k", C.c_uint32),
    ]

class SockFprog(C.Structure):
    _fields_ = [
        ("length", C.c_ushort),
        ("filter", C.POINTER(SockFilter)),
    ]

BPF_LD_W_ABS = 0x20
BPF_JMP_JEQ_K = 0x15
BPF_RET_K = 0x06
AUDIT_ARCH_X86_64 = 0xC000003E
SYS_GETPID_X86_64 = 39
SECCOMP_RET_ALLOW = 0x7FFF0000
SECCOMP_RET_ERRNO_EPERM = 0x00050000 | errno.EPERM
PR_SET_NO_NEW_PRIVS = 38
PR_SET_SECCOMP = 22
SECCOMP_MODE_FILTER = 2

# seccomp_data: syscall number at offset 0, arch at offset 4.
# For x86_64 only: deny getpid with errno EPERM; allow all other
# calls through THIS ADDED filter. Existing runtime filters stay active.
filters = (SockFilter * 7)(
    SockFilter(BPF_LD_W_ABS, 0, 0, 4),
    SockFilter(BPF_JMP_JEQ_K, 1, 0, AUDIT_ARCH_X86_64),
    SockFilter(BPF_RET_K, 0, 0, SECCOMP_RET_ERRNO_EPERM),
    SockFilter(BPF_LD_W_ABS, 0, 0, 0),
    SockFilter(BPF_JMP_JEQ_K, 0, 1, SYS_GETPID_X86_64),
    SockFilter(BPF_RET_K, 0, 0, SECCOMP_RET_ERRNO_EPERM),
    SockFilter(BPF_RET_K, 0, 0, SECCOMP_RET_ALLOW),
)
prog = SockFprog(len(filters), C.cast(filters, C.POINTER(SockFilter)))

libc = C.CDLL(None, use_errno=True)
libc.prctl.restype = C.c_int
libc.prctl.argtypes = [
    C.c_int, C.c_ulong, C.c_void_p, C.c_ulong, C.c_ulong
]
libc.syscall.restype = C.c_long
libc.syscall.argtypes = [C.c_long]

def fail_or_skip(step):
    err = C.get_errno()
    print("UNKNOWN: " + step + " failed, errno=" + str(err))
    sys.exit(2)

if libc.prctl(PR_SET_NO_NEW_PRIVS, 1, None, 0, 0) != 0:
    fail_or_skip("PR_SET_NO_NEW_PRIVS")
if libc.prctl(
    PR_SET_SECCOMP, SECCOMP_MODE_FILTER,
    C.cast(C.pointer(prog), C.c_void_p), 0, 0
) != 0:
    fail_or_skip("PR_SET_SECCOMP")

C.set_errno(0)
result = libc.syscall(SYS_GETPID_X86_64)
err = C.get_errno()
if result == -1 and err == errno.EPERM:
    print("PASS: self-added seccomp filter denied getpid with EPERM")
else:
    print("FAIL: unexpected getpid result", result, err)
    sys.exit(1)
~~~

### 11.4. Chạy trên Docker sandbox (chỉ với image Python đã duyệt)

~~~sh
# Thay <APPROVED_PYTHON_IMAGE> bằng image Linux x86_64 đã preload và pin.
# seccomp-self-test.py chỉ nằm trên máy sandbox, không chứa credential.
docker run --rm -i --pull=never --network=none \
  --platform linux/amd64 \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  <APPROVED_PYTHON_IMAGE> python3 - < seccomp-self-test.py
~~~

`--platform linux/amd64` có thể yêu cầu kiến trúc host/builder tương thích; ưu tiên chạy trên node/máy x86_64 thật. Không tự cài QEMU/binfmt privileged để chạy lab. Một số Python image không có executable `python3` ở PATH hoặc thiếu libc tương thích, cần chọn image được giảng viên xác minh.

### 11.5. Kiểm tra kết quả

| Output | Kết luận |
| --- | --- |
| `PASS: self-added seccomp filter denied getpid with EPERM` | Filter do test tự gắn đã chặn syscall thử; runtime filter vẫn có thể chặn thêm |
| `UNKNOWN: PR_SET_SECCOMP failed` | Runtime/kernel/policy không cho cài filter mới; không kết luận `RuntimeDefault` thiếu |
| `SKIP: only Linux x86_64...` | Architecture khác; test không được chạy |
| `FAIL: unexpected getpid result` | Test không đạt, cần kiểm script/runtime và evidence, không nới seccomp tự động |

### 11.6. Tại sao không lấy bài này làm chứng chỉ RuntimeDefault?

Một process có thể tự gắn filter mới ngay cả khi runtime baseline khác dự kiến. Vì vậy **kết hợp** Lab A (`Seccomp: 2` dưới configuration đúng), runtime/daemon policy evidence và Lab D (khả năng kernel enforce một filter được chỉ định) nhưng không đánh đồng các kết luận. Muốn kiểm profile runtime cụ thể, dùng known-good conformance suite, policy digest và approved syscall-level audit/test cases từ platform security.

## 12. Ma trận kết quả của ba lớp kiểm soát

### 12.1. Từ khai báo tới enforcement

| Kiểm soát | Desired | Effective evidence | Behavioral proof | Lỗi cần tránh |
| --- | --- | --- | --- | --- |
| Seccomp | RuntimeDefault | Seccomp mode 2, policy/runtime ID | Approved syscall test hoặc audit cho rule cụ thể | `Seccomp: 2` không xác định profile |
| Capabilities | Drop ALL | CapBnd/CapPrm/CapEff/Amb masks | Targeted safe app behavior | Nonroot/CapEff=0 không đủ |
| No-new-privileges | False escalation | NoNewPrivs=1 | Controlled exec tests nếu cần | NNP không drop caps đã có |
| Rootfs | Read-only | Mountinfo/root mount RO | Same-UID RW/RO positive-negative case | DAC EACCES bị nhầm EROFS |
| Writable volume | `/work` only | VolumeMount/mountinfo/DAC | `/work` write allowed, ngoài mount denied | RO rootfs không bảo vệ PVC RW |

### 12.2. Bảng kết quả cho một workload

~~~text
WORKLOAD: payments-api
IMAGE: approved immutable digest
NODE: Linux amd64 / approved containerd

seccomp desired: RuntimeDefault
seccomp effective: Seccomp=2 (observed)
seccomp behavior: specific syscall test NOT EXECUTED
seccomp decision: PARTIAL / UNKNOWN for rule-level

capabilities desired: drop ALL
CapEff/CapBnd observed: 0/0
capabilities decision: PASS for tested process

no_new_privs desired: true
NoNewPrivs observed: 1
NNP decision: PASS for tested process

rootfs desired: read-only
rootfs mount/negative test: RO + deny observed
authorized /work volume positive test: writable
file-write decision: PASS for tested paths

overall: NOT FULL PASS until required seccomp rule-level evidence resolved
~~~

Không ghi “overall PASS” chỉ vì ba cấu hình xuất hiện trong manifest. Với policy cho phép chỉ kiểm mode/runtime profile chứ không yêu cầu syscall-specific test, có thể đánh PASS ở mức đó nhưng **phải ghi rõ phạm vi khẳng định**.

## 13. Lab E — Kubernetes Pod hardened: test cả seccomp, cap và rootfs

### 13.1. Mục tiêu

Trong **namespace sandbox** được cấp phép, khởi chạy **một Pod không privileged, không SA token, không network egress chủ động**, kiểm:

1. Pod được khai `RuntimeDefault` và process hiển thị `Seccomp: 2`.
2. `CapBnd`/`CapEff` là zero dưới `drop: ALL`.
3. `NoNewPrivs` là 1 dưới `allowPrivilegeEscalation: false`.
4. Ghi vào `/tmp` của rootfs bị từ chối.
5. Ghi vào `/work` của `emptyDir` được phép (ứng dụng có writable mount tối thiểu).

Không dùng production image, không exec vào Pod chứa secrets và không sửa policy cluster.

### 13.2. Prerequisites

Namespace `container-security-lab` đã được platform owner tạo, cho phép một Pod disposable. Image Linux sandbox đã approved/pin digest, có `/bin/sh`, `id`, `grep`, `awk`, `touch`, `cat` và `/tmp` trong image rootfs. Node Linux có seccomp support và CNI/config phù hợp. Nếu môi trường thiếu bất kỳ điều kiện nào, dùng static review/dry-run và ghi runtime tests `NOT EXECUTED`.

### 13.3. Manifest Pod minh họa

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: secval-probe
  namespace: container-security-lab
  labels:
    app: secval-probe
    purpose: security-validation
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: registry.example.invalid/security-lab/probe@sha256:<APPROVED_DIGEST>
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-ec"]
      args:
        - |
          id
          grep -E '^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp|Seccomp_filters):' /proc/self/status
          FAIL=0
          CAPS=$(awk '$1=="CapBnd:" {print $2}' /proc/self/status)
          SC=$(awk '$1=="Seccomp:" {print $2}' /proc/self/status)
          NNP=$(awk '$1=="NoNewPrivs:" {print $2}' /proc/self/status)
          if [ "$CAPS" = "0000000000000000" ]; then
            echo "PASS: CapBnd=0"
          else
            echo "FAIL: unexpected CapBnd"; FAIL=1
          fi
          if [ "$SC" = "2" ]; then
            echo "PASS: seccomp filter mode"
          else
            echo "FAIL: seccomp is not filter mode"; FAIL=1
          fi
          if [ "$NNP" = "1" ]; then
            echo "PASS: NoNewPrivs=1"
          else
            echo "FAIL: no_new_privs not set"; FAIL=1
          fi
          if touch /tmp/secval-root-probe 2>/dev/null; then
            echo "FAIL: rootfs /tmp unexpectedly writable"; FAIL=1
          else
            echo "PASS: writing rootfs /tmp denied"
          fi
          if touch /work/secval-volume-probe; then
            echo "PASS: approved /work volume writable"
          else
            echo "FAIL: approved /work not writable"; FAIL=1
          fi
          exit "$FAIL"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          memory: 128Mi
  volumes:
    - name: work
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
~~~

`registry.example.invalid` và `<APPROVED_DIGEST>` là placeholders và **không tồn tại như một image runnable thực**. Giảng viên phải thay bằng immutable image digest thật được phê duyệt, xác minh shell/utilities/architecture và nhập bản manifest vào file lab riêng. Không lưu manifest mẫu với image giả vào production GitOps.

### 13.4. Vì sao dùng `fsGroup`?

`emptyDir` mount tại `/work` có thể thuộc root trên node. Pod chạy UID 10001 nên cần cho group 10001 quyền ghi phù hợp; `fsGroup` là một cơ chế Kubernetes Linux giúp kubelet điều chỉnh group ownership/permissions của các volume types được hỗ trợ. Không giả định mọi CSI volume hỗ trợ tương tự; ở bài dùng `emptyDir` memory. Nếu `/work` vẫn bị từ chối, ghi lỗi và điều tra ownership, volume/mount policy, không cấp root/privileged để “sửa” lab.

### 13.5. Kiểm trước khi chạy

~~~sh
# Kiểm context đúng sandbox.
kubectl config current-context

# Dry-run qua API server: có thể chạy admission, không persist Pod.
kubectl apply --dry-run=server -f secval-linux-pod.yaml
~~~

Dry-run success không chứng minh node/container runtime thực sự enforce seccomp, drop caps hay mount RO. Nếu admission reject, ghi policy ID/reason và không bypass. Nếu webhook không hỗ trợ dry-run hoặc không có quyền API, chuyển sang manifest review.

### 13.6. Chạy trong sandbox nếu đã được phê duyệt

~~~sh
kubectl apply -f secval-linux-pod.yaml
kubectl -n container-security-lab get pod secval-probe -o wide
kubectl -n container-security-lab logs pod/secval-probe -c probe
kubectl -n container-security-lab get pod secval-probe \
  -o jsonpath='{.status.phase}{"\n"}{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
~~~

Pod dự kiến chạy nhanh rồi chuyển `Succeeded`, exit code 0 nếu các checks đạt. Nếu Pod Pending/ImagePullBackOff/Rejected, đây là **NOT EXECUTED/FAIL theo loại lỗi**, không được báo các runtime assertions PASS. Không dùng `kubectl exec` vào workload production.

### 13.7. Giới hạn phép thử

- Kiểm `CapBnd` trong script nhưng vẫn nên lưu cả `CapEff`/`CapPrm`/`CapAmb` và xác nhận đều zero theo baseline.
- Kiểm rootfs ghi ở `/tmp` nhưng chưa đo trực tiếp `EROFS`. Để phân biệt nguyên nhân, đối chiếu mountinfo/Pod spec và Docker positive control ở Lab B.
- `/work` ghi được vì là writable `emptyDir`, không phải lỗi `readOnlyRootFilesystem`.
- Seccomp mode 2 là evidence filter active, không chứng minh mọi syscall trong approved profile bị deny.
- `NoNewPrivs` không thay test mọi setuid/filecap paths.

### 13.8. Cleanup đúng một Pod lab sau khi giữ evidence

~~~sh
# Chỉ người được phép và sau khi logs/evidence đã lưu.
kubectl -n container-security-lab delete pod secval-probe
~~~

Lệnh này **không phải bước forensic containment**; chỉ là dọn disposable lab Pod. Không dùng trong sự cố thật trước khi preserve.

## 14. Lab F — Kiểm tra Pod và workload templates theo hướng read-only

### 14.1. Mục tiêu

Kiểm baseline seccomp/caps/rootfs trên Pod **và** controller templates, phát hiện workload khai thiếu policy hoặc containers khác override Pod-level defaults. Lab này không tạo Pod mới.

### 14.2. Lệnh đọc cấu hình

~~~sh
kubectl -n container-security-lab get pod secval-probe -o yaml
kubectl -n container-security-lab get deployments -o yaml
kubectl -n container-security-lab get jobs -o yaml
kubectl -n container-security-lab get cronjobs -o yaml
~~~

Hãy giới hạn scope tới workloads được giao và redact metadata/log values trước khi chia sẻ. Output YAML có thể chứa env values, annotation và ConfigMap references nhạy cảm.

### 14.3. Checklist paths cho các object

~~~text
Pod:
  spec.securityContext.seccompProfile
  spec.containers[*].securityContext
  spec.initContainers[*].securityContext
  spec.ephemeralContainers[*].securityContext

Deployment/StatefulSet/DaemonSet/Job:
  spec.template.spec.securityContext.seccompProfile
  spec.template.spec.containers[*].securityContext
  spec.template.spec.initContainers[*].securityContext

CronJob:
  spec.jobTemplate.spec.template.spec.securityContext
  spec.jobTemplate.spec.template.spec.containers[*].securityContext
~~~

### 14.4. Pod-level và container-level precedence

Pod-level seccomp được các containers thừa hưởng nếu không khai riêng; một container có thể override với `Localhost`/`RuntimeDefault`/`Unconfined` tùy policy. Capability drop/allowPrivilegeEscalation/readOnlyRootFilesystem là **container securityContext fields**, cần kiểm từng container (kể cả init/ephemeral where applicable), không đặt một lần ở Pod-level rồi tưởng mọi container đã có.

### 14.5. Lệnh chọn trường JSON (không đọc Secrets)

~~~sh
kubectl -n container-security-lab get pod secval-probe \
  -o jsonpath='{.spec.securityContext.seccompProfile.type}{"\n"}{range .spec.containers[*]}{.name}{"\t"}{.securityContext.allowPrivilegeEscalation}{"\t"}{.securityContext.readOnlyRootFilesystem}{"\n"}{end}'
~~~

Đây là đọc declaration, **không phải** runtime test; output trống có thể nghĩa field không khai và defaults cần kiểm ở node/admission. Đừng đổi output trống thành `false` hoặc `RuntimeDefault` bằng suy đoán.

### 14.6. Khi nào ghi UNKNOWN?

Nếu namespace không có quyền đọc controller templates, Pod đã bị xóa, ephemeral container API khác version hoặc không có runtime telemetry, ghi phần đó `UNKNOWN` và owner. Không tự xin quyền cluster-admin để xem hết.

## 15. Kiểm lỗi trên multi-container Pod

### 15.1. SecurityContext có thể khác giữa các containers

Một Pod có thể có:

- Main app `drop ALL`, seccomp RuntimeDefault, RO rootfs.
- Init container chạy root và có writable rootfs để sửa filesystem.
- Sidecar logging/mesh thiếu seccomp hoặc có thêm `NET_ADMIN`.
- Ephemeral debug container được phép tạo bởi nhóm có quyền đặc biệt.

Chỉ test main app **không chứng minh Pod toàn bộ đáp ứng baseline**. Kiểm Pod-level seccomp inheritance và từng container config, sau đó đối chiếu runtime process được monitor.

### 15.2. Kịch bản sidecar làm hỏng verdict

Một service mesh sidecar có thể cần writable tmpfs cho runtime sockets; đây không phải lý do tắt RO rootfs cho cả app. Định nghĩa mount allowlist theo container, share volumes tối thiểu và validate cả nơi app/sidecar có thể ghi.

### 15.3. Ephemeral containers

Ephemeral containers thường được thêm cho debug, có các giới hạn API riêng. Chúng cũng có thể làm thay đổi attack surface/observability và không nên tự động miễn khỏi admission/monitoring. Review quyền tạo ephemeral containers, recording và lifecycle; tránh lab yêu cầu debug production bằng `kubectl debug`.

### 15.4. Lời khuyên thiết kế test

Tạo test rows theo khóa `namespace / Pod UID / container name / container ID / image digest / node / securityContext`; không chỉ theo Deployment name. Đặt tiêu chí pass cho **tất cả containers thuộc scope**, phân biệt exception có owner với bypass không được phê duyệt.

## 16. Pod Security Standards: điều gì được enforce và điều gì không?

### 16.1. Baseline và Restricted

Kubernetes Pod Security Standards (PSS) xác định những điều kiện security cho Pod. Trong profile **Restricted** trên Linux, các điều kiện quan trọng gồm:

- Không cho phép privilege escalation: `allowPrivilegeEscalation: false`.
- Với Linux capabilities: cần drop `ALL`; chỉ có thể add lại `NET_BIND_SERVICE` theo tiêu chuẩn upstream.
- Seccomp không được `Unconfined`; cần `RuntimeDefault` hoặc `Localhost` theo field-level requirements/version.
- Chạy non-root và hạn chế các privileged/host configurations theo chính sách.

Từ Kubernetes v1.25, một số điều kiện Linux-only trong PSS (seccomp, capabilities, privilege escalation) xét Pod OS field `spec.os.name`; cách đánh giá phải xác minh theo cluster version. **Không áp Linux fields máy móc lên Windows Pods**.

### 16.2. Điểm dễ nhầm: PSS Restricted không mặc định bắt rootfs read-only

Upstream Pod Security Standards **không đòi `readOnlyRootFilesystem: true` như một điều kiện Restricted mặc định**. Nếu tổ chức muốn bắt rootfs RO, cần **admission/policy-as-code riêng**, cùng exception cho ứng dụng cần writable paths và test runtime. Vì thế:

- `PSS Restricted PASS` không đồng nghĩa `root filesystem read-only PASS`.
- `PSS Restricted PASS` cũng không đồng nghĩa mọi mounted volume chỉ đọc.
- Không tuyên bố “PSA sẽ tự reject mọi writable rootfs” nếu không có policy mở rộng.

### 16.3. Modes của Pod Security Admission

Namespace có thể được cấu hình `enforce`, `warn`, `audit` với version label theo chính sách. `warn`/`audit` sinh tín hiệu nhưng **không chặn Pod** theo cơ chế enforce. Với rule cần thiết, test negative admission phải xác nhận object bị reject khi `enforce` hoạt động, không chỉ có warning.

### 16.4. Kiểm namespace label trong sandbox (read-only)

~~~sh
kubectl get namespace container-security-lab \
  -o jsonpath='{.metadata.labels.pod-security\.kubernetes\.io/enforce}{"\n"}'
~~~

Lệnh trên chỉ đọc; output trống không chứng minh namespace không có policy từ admission webhook khác. Không tự thay namespace labels `enforce`/`enforce-version` khi đang kiểm production.

### 16.5. Khi dùng Localhost seccomp

PSS có thể cho `Localhost` theo profile; nhưng môi trường phải bảo đảm profile file được quản lý và phân phối trên **mọi node phù hợp**, với version/digest và kiểm integrity. Không cho ứng dụng tự lựa chọn arbitrary path đến profile yếu, không hạ thành `Unconfined` khi scheduler chuyển node.

## 17. Policy-as-code: kiểm đúng Pod security fields

### 17.1. Tại sao cần policy riêng?

Kubernetes có nhiều API paths tạo Pods; một security validator cần xét:

- Pod trực tiếp và template của Deployments, StatefulSets, DaemonSets, Jobs, CronJobs.
- Pod-level `seccompProfile` và container-level overrides.
- Containers, initContainers, ephemeralContainers theo API/version.
- Containers có exception đã được phê duyệt hay không.
- Image/OS/architecture, node pools và admission coverage.

Chỉ grep chuỗi `RuntimeDefault` trong YAML là không đủ: một main container có thể được cấu hình tốt nhưng init container override `Unconfined`.

### 17.2. Logic policy mẫu (không phải chính sách production hoàn chỉnh)

~~~text
for each Linux Pod / controller Pod template:
  require Pod spec.os.name is linux (or known Linux default by schema)
  for each container, init container, and supported ephemeral container:
    effective_seccomp = container.seccompProfile or pod.seccompProfile
    require effective_seccomp.type is RuntimeDefault or approved Localhost
    require capabilities.drop includes ALL
    require capabilities.add contains only explicitly approved exceptions
    require allowPrivilegeEscalation is false
    require readOnlyRootFilesystem is true (custom organization rule)
    require not privileged, no host namespace/mount policy exception
    check declared writable mounts against per-container allowlist

  require non-root application identity, no unneeded SA token
  record owner/reason/expiry for every deviation
  deny missing fields or unknown image platform if policy requires
~~~

Đây là pseudocode: không tự triển khai vào một admission engine. Đặc biệt PSS và tổ chức có thể khác chính sách add-back capabilities, seccomp Localhost profile và rootfs exception.

### 17.3. Ví dụ Rego v1 cho một Pod JSON (offline)

Nếu đã có OPA runner **trong sandbox** và Pod object JSON không chứa secrets, có thể đánh giá policy logic sau:

~~~rego
package secval

import rego.v1

containers := array.concat(
    array.concat(
        object.get(input.spec, "containers", []),
        object.get(input.spec, "initContainers", [])
    ),
    object.get(input.spec, "ephemeralContainers", [])
)

pod_sc := object.get(input.spec, "securityContext", {})
pod_seccomp := object.get(pod_sc, "seccompProfile", {})

deny contains msg if {
    some c in containers
    sc := object.get(c, "securityContext", {})
    object.get(sc, "allowPrivilegeEscalation", true) != false
    msg := sprintf("%s: privilege escalation not explicitly false", [c.name])
}

deny contains msg if {
    some c in containers
    sc := object.get(c, "securityContext", {})
    object.get(sc, "readOnlyRootFilesystem", false) != true
    msg := sprintf("%s: rootfs not explicitly read-only", [c.name])
}

deny contains msg if {
    some c in containers
    sc := object.get(c, "securityContext", {})
    caps := object.get(sc, "capabilities", {})
    drops := object.get(caps, "drop", [])
    not "ALL" in drops
    msg := sprintf("%s: missing drop ALL", [c.name])
}

deny contains msg if {
    some c in containers
    sc := object.get(c, "securityContext", {})
    effective := object.get(sc, "seccompProfile", pod_seccomp)
    object.get(effective, "type", "") != "RuntimeDefault"
    msg := sprintf("%s: seccomp not RuntimeDefault", [c.name])
}
~~~

**Đọc kỹ phạm vi:** Rego này kiểm một **Pod JSON Linux** giả định đã được chuẩn hóa; không check `capabilities.add`/privileged/hostPath, không chọn Windows branch, không resolve CRI defaults và không verify actual runtime. Tổ chức cho `Localhost` được phê duyệt cần mở rộng rule. Nếu muốn dùng cho Deployments, phải extract đúng Pod template. Input/schema malformed cần validator fail closed; không được coi `deny=[]` trên input rỗng là PASS.

### 17.4. Test policy bằng fixtures

Một bộ fixture tốt gồm:

| Fixture | Sai khác duy nhất | Kết quả kỳ vọng |
| --- | --- | --- |
| `valid-pod.json` | Tất cả fields đúng | `deny=[]` |
| `no-seccomp.json` | Bỏ seccomp tại Pod và container | Có deny seccomp |
| `unconfined-override.json` | Container seccomp override Unconfined | Có deny seccomp |
| `cap-not-dropped.json` | Bỏ drop ALL | Có deny capability |
| `privilege-escalation.json` | Đổi allowPrivilegeEscalation true | Có deny |
| `rootfs-writable.json` | Đổi readOnlyRootFilesystem false | Có deny |
| `init-container-bypass.json` | Chỉ init container thiếu policy | Có deny theo init |

Mỗi fixture chỉ thay **một yếu tố** để xác định nguyên nhân. Nếu policy evaluation error hoặc OPA unsupported, ghi UNKNOWN, không cho release.

### 17.5. Chạy OPA nếu đã được cài sẵn

~~~sh
# Các file chỉ là fixtures lab, không phải file worker tạo trong project.
# Dùng OPA >= version hỗ trợ Rego v1.
opa eval -f pretty -d secval.rego -i valid-pod.json 'data.secval.deny'
opa eval -f pretty -d secval.rego -i rootfs-writable.json 'data.secval.deny'
~~~

Output là set/list denies tùy tool mode; policy check trong CI phải yêu cầu số denies bằng 0 với **input hợp lệ**, không dựa vào sự tồn tại của stdout. Rego này không thay PSS/admission và không phải evidence runtime.

## 18. Từ static manifest tới admission và runtime conformance

### 18.1. Một chuỗi kiểm chứng hoàn chỉnh

~~~mermaid
flowchart LR
  SRC["GitOps / Pod templates"] --> STATIC["Static policy validation"]
  STATIC --> API["Kubernetes admission"]
  API --> RUNTIME["CRI process + mounts + capabilities + seccomp"]
  RUNTIME --> TEST["Behavioral positive and negative tests"]
  TEST --> EVIDENCE["Evidence, PASS/FAIL/UNKNOWN and regression gate"]
~~~

### 18.2. Các kiểm tra ở mỗi gate

| Gate | Ví dụ | Người sở hữu |
| --- | --- | --- |
| PR/CI | Rego/Kyverno/CEL test manifest; yêu cầu RuntimeDefault/drop ALL/RO rootfs | App & security engineers |
| Image build | Kiểm user, paths writable, packages/entrypoint, signature/digest | Build/Supply-chain owner |
| Admission | Reject insecure Pod fields, exception và OS mismatch | Kubernetes platform/security |
| Kubelet/CRI | Xác nhận seccomp/capability/RO mount được áp | Node/runtime owner |
| Canary | Lab-equivalent harmless probes, application startup/health | App/SRE |
| Continuous monitoring | Drift, seccomp violations, unexpected mounts/caps and file writes | Detection/IR |

### 18.3. CI gate có hai loại PASS

- **Static PASS:** các manifests thỏa rule được cấu hình; chưa nói gì về kernel/runtime.
- **Runtime PASS:** chính workload được kiểm trên node/CRI target với effective evidence và behavior tests được phép.

Một pipeline phải ghi rõ loại PASS, OS/arch/node pool, image digest và thời điểm, không đưa verdict “compliant” chung không kèm phạm vi.

### 18.4. Admission test âm tính an toàn

Khi namespace sandbox được cấu hình `enforce`, có thể dùng **server-side dry-run** của manifest cố ý thiếu `allowPrivilegeEscalation: false` hoặc `capabilities.drop: ALL`, rồi xác nhận admission từ chối. Không deploy runtime của manifest không an toàn. Nếu policy chỉ `warn/audit`, dry-run có thể thành công kèm warning; đó là evidence cho mode hiện tại, không chứng minh enforcement.

### 18.5. Rootfs rule cần được tự quản lý

Vì upstream PSS Restricted không mặc định bắt readOnlyRootFilesystem, CI/admission phải có rule riêng nếu tổ chức yêu cầu. Rule nên cho writable mounts được duyệt, không buộc app cần cache/temp phải fail rồi giải quyết bằng việc tắt tất cả admission policies.

## 19. Kiểm thử mount, DAC, writable paths và dữ liệu bền vững

### 19.1. Rootfs RO là một điều kiện mount

Trong Linux container, writable rootfs thường dùng copy-on-write/overlay layer của runtime, còn các mounts (tmpfs, volumes, secrets, ConfigMaps, PVC) có thể được gắn sau. Khi read-only rootfs bật, root filesystem bị remount/được dựng read-only theo runtime behavior; **một mount RW chồng lên đường dẫn bên dưới vẫn có thể ghi**. Vì vậy phải kiểm mount topology, không chỉ một flag.

### 19.2. Mountinfo và quyền của thư mục

Trong test container **không chứa secrets**:

~~~sh
id
grep ' / ' /proc/self/mountinfo
grep ' /tmp ' /proc/self/mountinfo || true
grep ' /work ' /proc/self/mountinfo || true
ls -ld / /tmp /work
~~~

Một số image không có `ls`/`grep`; dùng test image riêng, không gắn debug tools vào production image. Mountinfo hiển thị thông tin mount/namespaces chứ không bảo đảm một process khác có cùng visibility.

### 19.3. Phân biệt DAC với mount read-only

Giả sử file `/opt/app/settings.json` có mode `0444` và thuộc root. Process UID 10001 ghi thất bại ngay cả khi root filesystem RW. Nếu sau đó bật RO và lại ghi thất bại, **test thứ hai không chứng minh RO**. Muốn isolate flag:

1. Chọn path **được phép ghi trong control case RW** như `/tmp` và xác minh UID/permissions.
2. Bật RO với cùng UID/image/caps và không gắn volume vào path đó.
3. Thu actual result + errno + mountinfo.
4. Thêm mount RW tại path hợp lệ, xác nhận app vẫn hoạt động.

### 19.4. Quyền đọc và quyền ghi của volumes

| Volume/mount | Read-only rootfs có chặn? | Cần kiểm thêm |
| --- | --- | --- |
| `emptyDir` tại `/work`, RW | Không mặc định | Mount mode, sizeLimit, fsGroup, group permissions |
| PVC RW tại `/data` | Không mặc định | FS permissions, CSI mount options, backup/integrity |
| ConfigMap/Secret projected volume | Thường được mount read-only theo semantics | Access tới **giá trị** vẫn có thể xảy ra; không phải data-exfiltration defense |
| HostPath RW | Không mặc định | Rủi ro host; admission nên deny trong app namespace |
| Docker bind mount RW | Không mặc định | Host file access risk, path ownership, readOnly flag |
| tmpfs tại `/tmp` | Không | noexec/nosuid/nodev, quota/size, memory accounting |

### 19.5. `volumeMounts[].readOnly` không giống `readOnlyRootFilesystem`

`readOnlyRootFilesystem: true` tác động root filesystem của container. `volumeMounts[].readOnly: true` tác động **mount của volume đó vào một container cụ thể**; volume vẫn có thể được mount RW ở container khác trong Pod hoặc bởi workload khác, tùy storage/provisioning. Kiểm per-container mount mode, không suy một flag bảo vệ toàn bộ dữ liệu.

### 19.6. Writable path allowlist

~~~text
/app         RO, application binary and configs
/etc         RO, base configuration
/tmp         RW tmpfs 16 MiB, noexec/nosuid/nodev where supported
/work        RW emptyDir 64 MiB, expected temporary processing
/data        RW PVC, only if business requirement and app owner confirmed
/secrets     read-only projected secret volume with least-privilege access
everything else: no writes expected
~~~

Đây là **policy design example**, không phải mount state đã xác nhận. Với Kubernetes `emptyDir`/PVC, cơ chế `noexec`/`nodev` và mount options có thể không có field trực tiếp ở mỗi mount, phụ thuộc runtime/CSI; không viết `noexec` vào YAML tùy ý rồi tin nó được enforce.

### 19.7. Kiểm trong production thế nào nếu image distroless?

Không ép shell vào distroless production image. Dựa vào Deployment/Pod declarations, CRI/node forensic/monitoring được phê duyệt và app-specific health checks. Những tests cần shell/utility chạy trên **test build** có image lineage/policy tương ứng, rồi dùng admission/runtime telemetry xác minh production digest/UID/mount mode. Báo cáo rõ sự khác biệt và mức độ tin cậy của surrogate test.

## 20. Kiểm portability, runtime defaults và security baseline drift

### 20.1. RuntimeDefault không phải một JSON cố định bất biến

`RuntimeDefault` do container runtime/daemon/CRI cung cấp. Docker Engine, containerd, CRI-O và các phiên bản/kernel khác nhau có thể có allowlist/filter behavior khác. Nếu security policy đòi chặn syscall X trên **mọi** node, chỉ kiểm `seccompProfile: RuntimeDefault` chưa đủ: cần controlled conformance evidence từng runtime/node pool hoặc centrally managed approved Localhost profile.

### 20.2. Architecture-specific syscall numbers

Syscall IDs và availability khác giữa `linux/amd64`, `linux/arm64` hoặc CPU architecture khác. Một seccomp JSON có mapping dựa syscall names có thể được libseccomp translate theo architecture, nhưng profile tự viết bằng số syscall hardcoded cho amd64 sẽ không portability. Lab D cố ý chỉ chạy x86_64 để tránh sai. Không dùng kết quả `getpid=39` của x86_64 làm chứng nhận arm64.

### 20.3. Seccomp on Windows

Windows containers không dùng Linux seccomp/`CAP_*` và không hỗ trợ `readOnlyRootFilesystem` Linux theo cách tương đương. Mixed-OS cluster cần policy branch theo `spec.os.name`, node selectors và image OS; với Windows kiểm `ContainerUser`/ACL, HostProcess deny, Secrets at rest và Windows node build/patch. Không miễn mọi runtime controls bằng cách chỉ dựa vào `spec.os.name=windows`, vì policy cần khớp image/scheduling thực.

### 20.4. Rootless Docker/containers

Rootless mode/user namespaces thay một số capability meanings và file permissions. Test với UID/capability mask hiệu lực **bên trong namespace**, đồng thời hiểu host mapping. `CapEff` của process trong namespace khác với quyền host root; dù namespace dùng “root”, không có nghĩa có toàn bộ quyền kernel ở host.

### 20.5. Filesystem behavior thay đổi theo runtime

Overlay filesystem, tmpfs mounts, writable volumes, `/dev/shm` và bind mounts có thể khác giữa Docker CLI, Podman, Kubernetes containerd/CRI-O, CSI driver và node OS. Thử `--read-only` của Docker không tự chứng minh `readOnlyRootFilesystem` trên Kubernetes nếu manifests/volume layout khác. Dùng cả lab Docker **và** conformance trên Pod/CRI thực.

### 20.6. Điều kiện làm phát sinh review lại

- Docker/Buildx/kernel/CRI update, runtime migration hoặc default seccomp profile đổi.
- Thêm Linux arm64/khác architecture node pool.
- Kubernetes/Pod Security Standards version change.
- Application image digest/base image/user/entrypoint đổi.
- Đổi PVC/CSI/emptyDir, volumeMount paths hoặc storage class.
- Thêm sidecar/init/ephemeral container, debug rights.
- Thay đổi admission namespace selectors/policies hoặc exception.
- App mới cần bind port thấp/sửa config/runtime cache.
- Audit ghi syscall deny/file write bất thường sau rollout.

### 20.7. Ghi rõ evidence scope

~~~text
Validated: payments-api, image digest sha256:<APPROVED>, Pod UID <UID>
Runtime: Linux amd64, Kubernetes vX.Y, containerd vA.B
Seccomp: RuntimeDefault declared, mode 2 observed
Capabilities: drop ALL declared, CapEff/CapBnd 0 observed
Rootfs: RO declared; /tmp write denied, /work emptyDir write allowed
Validity: representative node pool, current deployment revision
Not covered: ARM nodes, all seccomp syscall rules, Windows, persistence on PVC
Decision: PASS in scoped tests; additional coverage REQUIRED elsewhere
~~~

“PASS in scoped tests” không đồng nghĩa toàn module/prod estate đã least privilege. Những phần chưa kiểm được đánh UNKNOWN và có owner.

## 21. Troubleshooting: khi kết quả khác kỳ vọng

| Hiện tượng | Nguyên nhân có thể | Kiểm an toàn | Hướng xử lý |
| --- | --- | --- | --- |
| `Seccomp: 0` dù Pod RuntimeDefault | Runtime misconfig, field override, workload khác | Pod spec + containerID + node/CRI config | Báo platform owner, không mở `Unconfined` |
| `Seccomp: 2` nhưng syscall vẫn chạy | Profile cho phép syscall hoặc test không đặc hiệu | Profile ID, syscall/arch, controlled test | Điều chỉnh approved profile nếu cần |
| Syscall EPERM khi seccomp mode 2 | Capability/LSM/missing permission hoặc filter | CapEff, audit, runtime profile | Không quy kết seccomp nếu thiếu evidence |
| Self-filter Lab D `UNKNOWN` | PR_SET_SECCOMP bị policy/kernel chặn | errno, Linux arch/runtime | Ghi NOT EXECUTED; không nới profile |
| `CapEff=0` nhưng `CapBnd` nonzero | Capability bounding còn dù process chưa effective | Xem cả năm masks | Drop ALL hoặc xác minh exception |
| `CapEff` nonzero dù non-root | Filecaps/runtime config/ambient privileges | Image config, masks, capabilities policy | Loại privilege ngoài nhu cầu |
| `CapBnd=0` nhưng app không chạy | App thực sự cần capability hoặc lỗi khác | App logs + errno + functional tests | Giảm nhu cầu; exception tối thiểu khi được duyệt |
| Bind port 80 thành công dù drop ALL | `ip_unprivileged_port_start` có thể bằng 0 | Sysctl read-only + CapEff | Không coi bind là bằng chứng CAP_NET_BIND_SERVICE |
| No-new-privileges bằng 0 | Flag không áp đúng, container đặc biệt | Docker flags/Pod spec + runtime status | Fix config; không thêm privileged |
| Rootfs RO nhưng ghi `/tmp` vẫn thành công | Writable mount/`VOLUME /tmp` | `mountinfo`, Docker mounts/Pod volumes | Kiểm path allowlist |
| Ghi `/etc` thất bại khi rootfs RW | UID/DAC/LSM chặn | `id`, file mode/owner | Chọn positive control đúng |
| Ghi `/work` thất bại trong Pod | emptyDir ownership/fsGroup/mount | Pod spec, mount permissions | Điều chỉnh group/volume policy, không chạy privileged |
| App crash với read-only rootfs | App cần cache/pid/socket/temp writes | Logs, path requirements | Mount tmpfs/emptyDir tối thiểu |
| `EACCES` và `EROFS` bị nhầm | Không ghi errno hoặc không có control | Same UID RW/RO test + mountinfo | Chỉnh test oracle và evidence |
| PVC writable dù rootfs RO | PVC mount RW đúng spec | `volumeMounts`, CSI, DAC | Dùng readOnly mount nếu ứng dụng không cần ghi |
| Init container bỏ qua drop ALL | Validator chỉ check `containers` | Pod/Deployment initContainer securityContext | Mở rộng validation mọi container |
| Pod Admission dry-run PASS, runtime test FAIL | Admission chỉ kiểm declaration | Node/CRI effective evidence | Fix runtime node/security policy |
| PSS Restricted PASS nhưng rootfs RW | Upstream PSS không bắt rootfs RO | Custom policy present? | Thêm organization-level rule |
| Test ARM khác amd64 | Syscall ABI/runtime profile, image ABI | Node OS/arch, digest, kernel/CRI | Test per node pool, tránh syscall number hardcode |
| Windows Pod không có `seccompProfile` | Linux field không hỗ trợ trên Windows | OS field/Windows node/image | Dùng Windows-specific guardrails |
| Docker command thất bại trước container start | Image chưa preload/daemon permissions | Context, image identity, Docker error | Sửa setup, ghi NOT EXECUTED |
| `/proc/self/status` không tồn tại | Container runtime/proc mount khác/test image | Runtime/namespace/OS | Không giả PASS; dùng platform diagnostics |

### 21.1. Phương pháp điều tra

Khi test fail, ghi đúng **lớp thất bại**: setup → admission → scheduling/image pull → process startup → effective kernel status → behavioral assertion → evidence. Nếu Pod chưa chạy, không được kết luận kernel enforcement FAIL hoặc PASS từ manifest alone. Khi syscall bị deny, kiểm non-seccomp causes trước khi nới permissions.

### 21.2. Một lần thất bại có thể che lỗi khác

Ví dụ `readOnlyRootFilesystem: true` chặn app tạo PID file và Pod crash trước khi probe đọc `CapBnd`. Rootfs test có evidence, nhưng capability/seccomp runtime tests **chưa chạy**, phải đánh UNKNOWN cho các mục đó. Sửa app dùng writable mount rồi test lại, không hạ rootfs policy.

## 22. Tám kịch bản sai cấu hình cần phát hiện

### 22.1. Kịch bản 1 — Có seccomp declaration, nhưng container override

**Bối cảnh:** Pod `securityContext.seccompProfile: RuntimeDefault`, sidecar khai `Unconfined`. **Nguy cơ:** một process khác trong cùng Pod không dùng filter như kỳ vọng. **Kiểm:** Pod-level + per-container securityContext, actual `Seccomp` của đúng sidecar. **Kết luận:** FAIL toàn Pod nếu policy cấm override; sửa sidecar/test tương thích thay vì xóa Pod-level field.

### 22.2. Kịch bản 2 — Non-root nhưng bounding set còn rộng

**Bối cảnh:** Image chạy UID 10001, `CapEff` nhìn bằng zero nhưng `CapBnd` còn capabilities mặc định. **Nguy cơ:** privilege surface hoặc exec/filecaps behavior chưa được thu hẹp như baseline. **Kiểm:** cả năm masks + filecap/NNP context. **Hành động:** drop ALL ở container-level, chỉ add back nếu chứng minh cần.

### 22.3. Kịch bản 3 — Drop ALL làm app không bind port 80

**Bối cảnh:** App fail bind cổng thấp sau hardening. **Nguy cơ:** engineer muốn thêm `SYS_ADMIN` hoặc chạy root. **Kiểm:** actual sysctl `ip_unprivileged_port_start`, application networking và capability masks. **Sửa:** dùng cổng không đặc quyền hoặc `NET_BIND_SERVICE` exception hẹp nếu môi trường thật yêu cầu. **Không** add SYS_ADMIN.

### 22.4. Kịch bản 4 — Read-only rootfs nhưng `/tmp` vẫn writable

**Bối cảnh:** Test `touch /tmp/x` thành công và scanner báo bypass. **Nguyên nhân:** Pod có `emptyDir`/tmpfs mount `/tmp` đã approved. **Kiểm:** mountinfo và Pod volumeMounts. **Kết luận:** rootfs có thể vẫn RO; điều cần review là writable path allowlist, dung lượng/quyền và dữ liệu đi qua mount.

### 22.5. Kịch bản 5 — Ghi vào `/etc` thất bại dù RO chưa bật

**Bối cảnh:** App chạy non-root, `touch /etc/foo` báo EACCES; policy bot kết luận rootfs RO. **Nguyên nhân:** DAC của directory. **Sửa test:** same-UID RW control tại path writable như `/tmp`; rồi test RO và kiểm EROFS/mountinfo. **Không** biến một denied write mơ hồ thành compliance proof.

### 22.6. Kịch bản 6 — PSS Restricted được bật nhưng app rootfs RW

**Bối cảnh:** Namespace `enforce=restricted`, Pod chạy với `readOnlyRootFilesystem: false` và không bị reject. **Nguyên nhân:** upstream PSS không bắt RO rootfs. **Hành động:** thêm policy-as-code riêng cho rootfs nếu tổ chức yêu cầu; test server dry-run và runtime conformance.

### 22.7. Kịch bản 7 — Localhost seccomp profile thiếu trên một node

**Bối cảnh:** Workload đã PASS trên node A nhưng fail startup/scheduling ở node B. **Nguyên nhân:** profile chưa được phân phối hoặc profile version khác. **Kiểm:** Pod spec và node runtime/profile rollout evidence từ platform. **Sửa:** đồng bộ profile có integrity checks trên tất cả node pools, canary theo OS/arch; không thay bằng Unconfined.

### 22.8. Kịch bản 8 — Writable PVC che persistence risk

**Bối cảnh:** Rootfs RO nhưng ứng dụng có RW PVC dùng chung; malware/binary lạ có thể ghi vào PVC. **Kiểm:** mount paths, DAC/ACL, volumes access, app integrity, image digest và egress. **Sửa:** hạn writable scope/permissions, RO mounts khi có thể, monitoring PVC contents và incident response cho persistent data. Rootfs RO không thay volume governance.

### 22.9. So sánh tám kịch bản

Mỗi kịch bản kiểm một **giả thuyết cụ thể** và nêu expected result, actual result, nguyên nhân có thể, evidence thiếu và remediation. Tránh chữa lỗi bằng cách nâng quyền hoặc tắt policy chỉ để ứng dụng chạy.

## 23. Khi security validation phát hiện vi phạm production

### 23.1. Validation failure là incident hay finding?

- **Finding:** Pod thiếu `readOnlyRootFilesystem` hoặc capability quá rộng từ lâu, chưa có exploit evidence. Cần ticket/owner/remediation SLA theo risk.
- **High-risk exposure:** Pod public-facing, privileged, có host mounts/Secrets và policy bị tắt. Có thể kích hoạt urgent security review hoặc incident theo policy dù chưa thấy exploit.
- **Suspected/confirmed incident:** runtime bất thường cùng dấu hiệu unauthorized code execution, file modification, API/credential abuse, network exfiltration hoặc node compromise. Báo IR ngay.

Không đánh đồng mọi `FAIL` trong lab với xâm nhập; cũng không đợi exploit hoàn chỉnh mới hành động với host-level exposure nghiêm trọng.

### 23.2. Runbook xử lý policy drift

1. Ghi cluster, namespace, Pod UID/container ID, node OS/kernel/CRI, image digest.
2. Ghi desired YAML/CI rule version và observed `/proc/self/status`/mountinfo/behavior logs.
3. Xác định actor/change record, image rollout, node/runtime upgrade và admission events.
4. Đánh giá effect: capability thừa, seccomp missing, writable path ngoài allowlist; phân loại severity.
5. Nếu có dấu hiệu compromise, bảo toàn process/runtime/evidence theo IR; tránh xóa Pod trước khi preserve.
6. Chốt owner và mitigation; có thể tạm ngăn rollout hoặc routing theo approved change/incident authority.
7. Sửa Pod template, image write paths, volume mounts hoặc runtime profile; không chỉ sửa Pod đang chạy vì controller sẽ recreate.
8. Canary trên đúng node pool; chạy lại positive/negative/effective checks, application health/SLO.
9. Theo dõi runtime audit và drift; đóng finding sau khi evidence hoàn chỉnh.

### 23.3. Những việc không được làm để “qua gate”

- Không bật `privileged`, `CAP_SYS_ADMIN` hay `seccomp=unconfined`.
- Không chạy tất cả workload bằng root để giải quyết EACCES.
- Không đổi `readOnlyRootFilesystem: false` nếu app chỉ cần một thư mục tmp; dùng mount hẹp.
- Không tắt PSS/admission namespace-wide chỉ vì một sidecar.
- Không bỏ qua containers/init/ephemeral hoặc platform không được scanner/runtime hỗ trợ.
- Không giả lập kết quả PASS khi test không thể thực thi vì thiếu quyền/công cụ.

### 23.4. Rollback có kiểm chứng

Rollback là trở lại **image digest và manifest/policy revision được phê duyệt**, không phải một tag mutable bất kỳ. Sau rollback, kiểm runtime effective state và application SLO; chính sách yếu cũng có thể nằm trong release cũ. Với node security profile drift, platform owner cân nhắc cordon/replace node theo change control, không tự thao tác ở lab.

## 24. Lab G — Kiểm định offline với log/manifest giả lập

### 24.1. Mục tiêu

Học viên đọc một bộ **evidence giả** và phân loại từng kiểm soát PASS/FAIL/UNKNOWN. Không cần Docker, Kubernetes hay Internet. Lab giúp phát hiện ngộ nhận “manifest có flag thì đã enforce” và “viết thất bại là rootfs RO”.

### 24.2. Bộ dữ liệu A (giả lập)

~~~text
Workload: invoicing-api
Container: main
Platform: Linux amd64
Kubernetes desired:
  spec.securityContext.seccompProfile.type = RuntimeDefault
  container.allowPrivilegeEscalation = false
  container.capabilities.drop = ["ALL"]
  container.readOnlyRootFilesystem = true

Observed /proc/self/status:
  Seccomp: 2
  Seccomp_filters: 1
  NoNewPrivs: 1
  CapPrm: 0000000000000000
  CapEff: 0000000000000000
  CapBnd: 0000000000000000

Filesystem:
  Same-UID RW control, /tmp write: PASS
  Same-UID RO test, /tmp write: EROFS
  /work is approved emptyDir RW mount
  /work write: PASS

Evidence gaps:
  No syscall-specific RuntimeDefault conformance test
  ARM64 node pool not sampled
~~~

### 24.3. Bộ dữ liệu B (giả lập)

~~~text
Workload: invoicing-api
Container: sidecar
Platform: Linux amd64
Kubernetes desired:
  Pod seccompProfile.type = RuntimeDefault
  sidecar seccompProfile.type = Unconfined
  sidecar capabilities.drop = absent
  sidecar readOnlyRootFilesystem = false

Observed:
  Seccomp: 0
  CapBnd: 00000000a80425fb
  /etc write attempt by uid=10001: EACCES
  No matching RW control available

Deployment policy:
  Every Linux container must use RuntimeDefault, drop ALL, RO rootfs.
~~~

### 24.4. Nhiệm vụ

1. Với A, kết luận có thể đưa ra về `Seccomp: 2` là gì, và **không** thể kết luận điều gì?
2. Với A, rootfs RO được hỗ trợ bởi những evidence nào?
3. Với A, tại sao `/work` write PASS không đồng nghĩa bypass?
4. Với A, làm sao ghi phạm vi coverage còn thiếu ARM64?
5. Với B, Pod-level seccomp có bảo vệ sidecar không khi override?
6. Với B, `CapBnd` nonzero có ý nghĩa gì?
7. Với B, `EACCES` dưới non-root có chứng minh rootfs RO không?
8. Trong CI, release chung được phép PASS nếu main app PASS nhưng sidecar FAIL không?

### 24.5. Đáp án và rubric

- A: PASS cho filter mode, no-new-privileges, drop ALL và rootfs behavior **trong phạm vi container/node/test được ghi**. Rule-level seccomp và ARM64 coverage vẫn UNKNOWN; cần bổ sung theo policy.
- A: RW positive control + RO EROFS + mount evidence hỗ trợ khẳng định rootfs RO; writable `/work` là mount ngoại lệ hợp lệ nếu allowlist rõ.
- B: FAIL: sidecar Unconfined override, thiếu drop ALL, rootfs RW, CapBnd nonzero; `EACCES` không chứng minh RO.
- Không chấp nhận overall PASS cho Pod có container trái policy. Cần owner, remediation và retest.

| Tiêu chí | Điểm |
| --- | ---: |
| Phân biệt declaration/effective/behavior | 3 |
| Không nhầm Seccomp 2 với rule conformance | 2 |
| Không nhầm EACCES với EROFS | 2 |
| Kiểm Pod-level/container-level overrides và scopes | 2 |
| Có owner cho UNKNOWN/FAIL | 1 |
| **Tổng** | **10** |

## 25. Lab H — Tabletop: ứng dụng lỗi sau khi bật hardening

### 25.1. Bối cảnh giả định

Một Deployment Python API chuyển sang:

~~~yaml
securityContext:
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
~~~

Pod-level thêm `seccompProfile.type: RuntimeDefault`, `runAsUser: 10001`. Sau rollout canary:

~~~text
Application startup: FAILED
error A: cannot write /tmp/app-session.tmp
error B: cannot bind tcp/80
runtime: Seccomp=2, NoNewPrivs=1
capabilities: CapEff=0, CapBnd=0
application owner: "give SYS_ADMIN and disable seccomp to fix it"
~~~

### 25.2. Câu hỏi cho nhóm

1. Error A có chứng minh seccomp chặn syscall không?
2. Cần kiểm gì ở mountinfo, rootfs và directory `/tmp`?
3. Cách tạo writable temp path nào không phá RO rootfs?
4. Error B có luôn do thiếu `NET_BIND_SERVICE` không?
5. Vì sao phải đọc `ip_unprivileged_port_start` và port mapping?
6. Có nên bật `CAP_SYS_ADMIN` hoặc `Unconfined` để thử không?
7. Làm sao thiết kế canary và rollback để không gây outage?
8. Những positive/negative tests nào phải PASS trước khi merge?

### 25.3. Hướng xử lý

- Error A: kiểm thư mục tmp trên rootfs; đặt `emptyDir`/tmpfs tại `/tmp` với quyền UID/GID, size limit và mount options phù hợp. Giữ `readOnlyRootFilesystem: true`, test rootfs path khác vẫn denied.
- Error B: ưu tiên app bind cổng không đặc quyền (ví dụ 8080) rồi Service targetPort/Ingress map sang port 80 ở tầng networking; nếu cần port thấp trong container và sysctl đòi capability, chỉ cân nhắc `NET_BIND_SERVICE` hẹp theo policy.
- Tiếp tục giữ `RuntimeDefault`, drop ALL và no-new-privileges; thêm exception chỉ khi evidence và owner xác nhận.
- Chạy lại status/mount/smoke tests trên canary và kiểm logs/SLO, không chạy lệnh can thiệp host/kernel.

### 25.4. Quyết định phát hành

~~~text
CHANGE: security hardening of invoicing-api
Rootfs RO: KEEP
Temporary writes: /tmp emptyDir with correct permissions
Capabilities: DROP ALL; no SYS_ADMIN
Low-port bind: move app to 8080, map Service port externally
Seccomp: RuntimeDefault
Admission: PASS if policy configured and enforced
Runtime status: retest
Positive/negative checks: retest
Canary health/SLO: retest
Rollback digest: approved immutable digest
Decision: HOLD until evidence PASS
~~~

### 25.5. PASS criteria

Học viên xử lý bằng **thu hẹp writable mount và thay đổi app/network design**, không bằng tăng privilege. Nhận diện ít nhất hai nguyên nhân độc lập có thể có và ghi tests/rollback có thể xác minh.

## 26. Những ngộ nhận thường gặp khi kiểm thử container security

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Có `RuntimeDefault` nghĩa mọi syscall nguy hiểm bị chặn.” | Profile thay đổi theo runtime/kernel và chỉ chặn các syscall/rules được định nghĩa. |
| “`Seccomp: 2` chứng minh profile đúng.” | Chỉ chứng minh filter mode hiện diện, không nhận dạng profile hay tất cả rules. |
| “Seccomp lọc theo đường dẫn file.” | Seccomp làm việc ở syscall layer; DAC/LSM/mount bảo vệ path. |
| “Một EPERM chắc chắn từ seccomp.” | Có thể do capabilities, DAC/LSM, user namespaces, kernel, mount. |
| “Để test seccomp phải bật unconfined làm control.” | Không; dùng approved profile evidence và test filter hạn chế bổ sung trên sandbox. |
| “Chỉ cần test Docker là chứng minh Kubernetes.” | Runtime/CRI/Pod config/mounts có thể khác. |
| “Non-root nghĩa không có capabilities.” | Kiểm cả CapPrm/CapEff/CapBnd/Amb và filecaps. |
| “CapBnd là quyền hiện đang effective.” | CapEff mới là active set; CapBnd giới hạn quyền có thể đạt được. |
| “CapEff 0 nghĩa mọi exec sau cũng không thể tăng quyền.” | Còn phụ thuộc bounding, inheritable, ambient, filecaps và NNP. |
| “Drop ALL làm container không thể ghi bất cứ file nào.” | File writes còn phụ thuộc DAC/mount; app có thể ghi writable volume. |
| “`allowPrivilegeEscalation:false` tự xóa tất cả capabilities.” | NNP không xóa capabilities đã được cấp. |
| “`CAP_SYS_ADMIN` là quick fix chấp nhận được.” | Đây là capability rất rộng, cần tránh cho app. |
| “Bind port 80 thành công chứng minh CAP_NET_BIND_SERVICE.” | Sysctl unprivileged port start có thể cho phép bind không cần capability. |
| “Ping hoạt động nghĩa NET_RAW đang có.” | Ping sockets/ICMP permissions có thể cho phép không cần NET_RAW. |
| “Read-only rootfs làm tất cả volumes read-only.” | Các mounts RW riêng vẫn có thể ghi. |
| “Read-only rootfs ngăn đọc Secret.” | Không; chỉ hạn ghi rootfs, không hạn chế đọc dữ liệu theo ứng dụng. |
| “Viết `/etc` thất bại nghĩa rootfs RO.” | Non-root có thể bị EACCES do DAC dù rootfs RW. |
| “Viết vào `/tmp` thành công chứng minh rootfs RW.” | `/tmp` có thể là tmpfs/emptyDir RW chồng trên rootfs RO. |
| “`EROFS` và `EACCES` có ý nghĩa giống nhau.” | EROFS thường là mount RO; EACCES là quyền truy cập/DAC. |
| “Không cần positive control.” | Không có positive control thì negative fail có thể do image/UID setup. |
| “`readOnlyRootFilesystem` hạn chế luôn network egress.” | Không, network policy là lớp khác. |
| “PSS Restricted tự bắt readOnlyRootFilesystem=true.” | Upstream PSS không có điều kiện đó; cần policy riêng. |
| “PSS Restricted PASS chứng minh runtime enforcement.” | PSS chủ yếu đánh giá object policy, không chứng minh kernel hiệu lực. |
| “Admission dry-run PASS nghĩa Pod chắc chắn chạy.” | Chỉ xác nhận một phần API/admission; node/runtime còn phải test. |
| “Khối securityContext ở Pod sẽ tự drop capabilities cho mọi container.” | Capabilities/RO rootfs/allowPrivilegeEscalation đặt tại container-level. |
| “Main app PASS là cả Pod PASS.” | Sidecars/init/ephemeral containers có thể có policy khác. |
| “Không cần kiểm Windows vì Pod có Linux template.” | Mixed-OS clusters cần OS-specific validation và node matching. |
| “Kubernetes RuntimeDefault giống hệt Docker default.” | Runtime/version/profile có thể khác. |
| “Một self-imposed seccomp filter chứng minh Docker default.” | Nó chỉ chứng minh filter tự cài, cần nguồn khác kiểm default profile. |
| “Để fix missing Localhost profile, dùng Unconfined.” | Phải phân phối/verify approved profile trên node. |
| “Một lần PASS trên amd64 đủ cho arm64.” | Syscall numbers, kernel, runtime và image binaries có thể khác. |
| “Rootless Docker tức không cần capability kiểm tra.” | User namespaces đổi semantics; vẫn cần inspect effective state. |
| “Runtime log trống nghĩa policy không lỗi.” | Monitoring coverage/retention có thể thiếu. |
| “Test thất bại vì image chưa pull là security FAIL.” | Phân loại setup/NOT EXECUTED, không quy kernel policy. |
| “Test script exit 0 là đã secure.” | Cần review assertions, expected outcomes và gaps. |
| “Qua gate bằng cách đổi test expectation là chấp nhận được.” | Test oracle phải gắn policy và được review trước. |
| “Ghi file vào host để thử nhanh không sao.” | Lab không mount host hoặc ghi path ngoài container. |
| “Có thể xóa Pod nghi compromise trước khi xem evidence.” | IR cần preserve, decision/approval và chain of custody. |
| “Exception capability không cần hết hạn.” | Mọi exception có owner, justification, scope, expiry và monitoring. |
| “PASS của manifest là PASS cho mọi node.” | Cần node/CRI/kernel scoped runtime conformance và drift checks. |

## 27. Bốn mươi lăm câu hỏi ôn tập có đáp án

**1. Ba lớp bằng chứng khi kiểm thử bảo mật là gì?**  
Desired/declared state, effective runtime state và observed behavior; thêm operational/drift evidence nếu cần bảo đảm lâu dài.

**2. Seccomp là gì?**  
Cơ chế Linux kernel hạn chế syscall bằng các mode và seccomp filters.

**3. `Seccomp: 2` có nghĩa gì?**  
Process đang ở seccomp filter mode; không xác nhận filter nào hoặc syscall nào bị deny.

**4. `Seccomp: 0` có nghĩa gì?**  
Process không có seccomp mode tại thời điểm quan sát; điều này trái policy nếu workload yêu cầu filter.

**5. Seccomp có kiểm soát trực tiếp pathname không?**  
Không. Nó xét syscall metadata theo BPF rules, không thay DAC/LSM/mount access control.

**6. `RuntimeDefault` là profile của ai?**  
Profile mặc định do container runtime cung cấp; nội dung phụ thuộc runtime/version/config.

**7. `Localhost` khác `RuntimeDefault` ở đâu?**  
Localhost sử dụng file profile do platform quản lý trên node; RuntimeDefault theo runtime mặc định.

**8. Vì sao không dùng `Unconfined` để debug production?**  
Nó tắt confinement tại tầng seccomp, tăng attack surface và có thể vi phạm policy.

**9. `Seccomp_filters` cho biết gì?**  
Số lượng filters kernel báo cho process nếu hỗ trợ, không cho biết rules hoặc khả năng chặn một syscall cụ thể.

**10. Một `EPERM` có chắc do seccomp không?**  
Không; capability, LSM, DAC, kernel checks và user namespaces cũng có thể gây lỗi.

**11. Vì sao cần test syscall-level có kiểm soát?**  
Để chứng minh cụ thể một syscall bị deny bởi filter đã xác định, thay vì suy từ mode alone.

**12. Lab D có chứng minh Docker RuntimeDefault block `getpid` không?**  
Không. Lab D gắn filter bổ sung vào process thử nghiệm; đó không phải rule của RuntimeDefault.

**13. Vì sao Lab D chỉ chạy Linux x86_64?**  
Syscall number và audit architecture constants trong mã là riêng x86_64; architecture khác cần profile/code khác.

**14. Linux capabilities là gì?**  
Các đơn vị quyền kernel tách từ superuser privilege truyền thống, được quản lý bằng nhiều capability sets.

**15. CapEff nghĩa là gì?**  
Capability effective set mà kernel dùng khi kiểm quyền.

**16. CapBnd nghĩa là gì?**  
Bounding set giới hạn một số cách capability có thể đạt được khi exec; không đồng nghĩa quyền hiện đang active.

**17. Có phải non-root làm CapBnd tự bằng zero?**  
Không. Phải cấu hình/drop và kiểm runtime.

**18. `drop: ["ALL"]` dùng để làm gì?**  
Yêu cầu runtime drop tất cả capabilities mặc định, sau đó chỉ add ngoại lệ được phê duyệt nếu cần.

**19. `CAP_NET_BIND_SERVICE` được dùng khi nào?**  
Trong cấu hình kernel yêu cầu capability để bind port thấp; nên kiểm sysctl và cân nhắc chạy cổng không đặc quyền trước.

**20. Vì sao bind port 80 không phải test chuẩn cho CAP_NET_BIND_SERVICE?**  
`net.ipv4.ip_unprivileged_port_start` trong namespace có thể cho phép unprivileged bind.

**21. Vì sao tránh `CAP_SYS_ADMIN` cho ứng dụng?**  
Capability này có phạm vi quá rộng và mở nhiều thao tác kernel/host nhạy cảm.

**22. `allowPrivilegeEscalation:false` thường liên quan gì?**  
Linux `no_new_privs` nhằm chặn gain privileges qua exec; không tự drop existing capabilities.

**23. NoNewPrivs=1 có chứng minh không còn khả năng đọc Secret không?**  
Không. Secret access tùy DAC/mount/API/RBAC và identity riêng.

**24. `readOnlyRootFilesystem:true` bảo vệ gì?**  
Hạn chế ghi vào root filesystem mount của container; không tự làm các volume mounts khác read-only.

**25. Rootfs RO có ngăn ghi vào `emptyDir` không?**  
Không nếu `emptyDir` được mount RW và user có quyền.

**26. Rootfs RO có ngăn ghi vào PVC không?**  
Không mặc định; PVC RW vẫn có thể ghi theo mount mode và DAC/ACL.

**27. Tại sao test ghi vào `/etc` dưới UID 10001 không đủ?**  
Directory có thể chỉ root-writable; EACCES xuất hiện cả khi rootfs RW.

**28. Vì sao cần same-UID positive control?**  
Để chứng minh path có khả năng ghi khi rootfs RW, khiến negative RO test có tính đặc hiệu hơn.

**29. EROFS và EACCES khác nhau như thế nào?**  
EROFS gợi ý mount/filesystem read-only; EACCES thường là quyền truy cập, có nhiều nguyên nhân.

**30. Có thể ghi được vào `/tmp` dù rootfs RO không?**  
Có nếu `/tmp` là tmpfs/emptyDir được mount RW riêng.

**31. Cần làm gì khi ứng dụng cần viết temp file dưới rootfs RO?**  
Dùng writable mount hẹp với hạn mức/quyền phù hợp, không tắt rootfs RO toàn bộ.

**32. `fsGroup` có vai trò gì trong Lab E?**  
Giúp điều chỉnh group ownership/permissions cho volume được hỗ trợ để UID/GID non-root có thể ghi.

**33. `volumeMounts[].readOnly` khác `readOnlyRootFilesystem` thế nào?**  
Trường trước áp cho một volume mount trong container; trường sau áp root filesystem.

**34. PSS Restricted có tự bắt readOnlyRootFilesystem true không?**  
Không. Cần một policy-as-code riêng nếu tổ chức yêu cầu.

**35. PSS Restricted kiểm các Linux fields nào nổi bật?**  
Capabilities drop ALL, hạn privilege escalation, seccomp profile và non-root theo version/OS, cùng các restrictions khác.

**36. Vì sao phải kiểm init containers?**  
Init container có securityContext khác và có thể ghi volumes hoặc thực hiện thao tác khi Pod khởi tạo.

**37. Một Pod seccomp RuntimeDefault có thể có sidecar Unconfined không?**  
Container có thể override theo API/runtime/policy; phải kiểm từng container và admission.

**38. Server-side dry-run có chứng minh runtime enforcement không?**  
Không; nó kiểm API/admission không persist, không chạy process trên node.

**39. Rego static rule có thay kernel tests không?**  
Không; rule chỉ đánh giá manifest/input, không xác minh process runtime.

**40. Vì sao test trên Docker không hoàn toàn đại diện Kubernetes?**  
CRI, node, mount layout, defaults và admission config có thể khác.

**41. Cần ghi những trường nào để tái lập test?**  
Image digest, context/cluster, node OS/kernel/arch/CRI, securityContext, mount layout, commands, actual output/errno/time và policy version.

**42. Khi thiếu node/runtime access, kết luận gì?**  
`UNKNOWN` cho phần runtime chưa xác minh, không PASS và không tự xin quyền admin.

**43. Khi thấy seccomp denial sau upgrade nên làm gì?**  
Xác định syscall/arch/app path, so runtime profiles/versions, audit và controlled tests; không bật Unconfined.

**44. Nếu main app PASS nhưng sidecar FAIL, verdict Pod là gì?**  
FAIL/needs remediation nếu policy áp cho mọi containers; không gộp PASS chỉ dựa main app.

**45. Khi nào có thể đóng finding security validation?**  
Sau khi fix đúng nguồn, CI/admission và runtime scoped tests PASS, ứng dụng/SLO ổn, exceptions có owner và evidence/monitoring/rollback rõ.

## 28. Checklist production: kiểm chứng seccomp, capabilities và write permissions

### 28.1. Scoping và reproducibility

- [ ] Đã xác định cluster/context, namespace, workload, owner và môi trường.
- [ ] Image được pin immutable digest; test image tương ứng workload OS/arch và có provenance được duyệt.
- [ ] Node OS/architecture, kernel, Kubernetes, kubelet, container runtime/CRI version được ghi.
- [ ] Đã inventory main, init, sidecar và ephemeral containers thuộc scope.
- [ ] Có danh sách các writable paths thực sự cần thiết cho mỗi container.
- [ ] Mọi test có command, expected result, actual result, exit status, source và timestamp.
- [ ] Có positive control và negative control cho phép thử có thể nhầm do permissions.
- [ ] Không sử dụng secrets, host mounts, privileged, raw tokens hoặc exploit payload trong test.
- [ ] Không tự cài agent/binfmt/QEMU/host tooling đặc quyền cho lab.
- [ ] Kết quả chưa chạy hoặc thiếu visibility được ghi UNKNOWN/NOT EXECUTED.

### 28.2. Seccomp validation

- [ ] Linux Pod khai `RuntimeDefault` hoặc approved `Localhost` có policy ID.
- [ ] Không có container-level `Unconfined` override trái policy.
- [ ] Nếu dùng `Localhost`, profile đã phân phối và verify trên mọi node cần chạy.
- [ ] Đã kiểm process `Seccomp` mode và `Seccomp_filters` nếu kernel hỗ trợ.
- [ ] Đã xác minh runtime seccomp profile identity/version khi yêu cầu.
- [ ] Syscall-specific deny cases đã được test đúng syscall/architecture/profile theo policy, không suy từ mode 2.
- [ ] Không dùng lỗi EPERM mơ hồ làm bằng chứng seccomp duy nhất.
- [ ] Có evidence runtime/kernel audit nếu policy đòi rule-level assurance.
- [ ] Có conformance tests trên các node pools đại diện Linux amd64/arm64.
- [ ] Seccomp defaults được đánh giá lại khi runtime/kernel upgrade.

### 28.3. Capability và privilege validation

- [ ] Container `capabilities.drop` bao gồm `ALL` theo baseline.
- [ ] CapInh/CapPrm/CapEff/CapBnd/CapAmb được quan sát và so với allowlist.
- [ ] Không có `SYS_ADMIN`, `NET_ADMIN`, `SYS_PTRACE` hoặc quyền thừa ngoài exception.
- [ ] Nếu `NET_BIND_SERVICE` được add, có business need, owner và evidence.
- [ ] Không dùng low-port bind/ping như oracle duy nhất cho capability.
- [ ] `allowPrivilegeEscalation: false` có hiệu quả `NoNewPrivs: 1` trên Linux test process.
- [ ] Container không privileged, không có host namespace/device/socket grants trái policy.
- [ ] `runAsNonRoot`/UID/GID phù hợp image filesystem/volume ownership.
- [ ] Có kiểm filecaps/setuid app binaries nếu threat model yêu cầu.
- [ ] Các capability exceptions có scope, expiry và revalidation trigger.

### 28.4. Quyền ghi tệp

- [ ] `readOnlyRootFilesystem: true` được khai cho mọi Linux app container cần bắt buộc.
- [ ] Root mount thực được xác minh read-only qua mountinfo/behavior.
- [ ] Same-UID RW positive control thành công tại path thử được chọn.
- [ ] Same-UID RO negative control thất bại vì rootfs RO, không chỉ DAC/LSM.
- [ ] Application khởi động được khi rootfs RO; cache/temp/pid/socket paths được khai rõ.
- [ ] Writable `emptyDir`/tmpfs/PVC chỉ tồn tại ở path cần thiết, với size/resource limit.
- [ ] `fsGroup`, UID/GID và volume permission ownership được thử hiệu quả theo volume type.
- [ ] Secret/ConfigMap/projected volumes được mount với read-only access theo nhu cầu.
- [ ] Writable PVC/bind mounts được review riêng; RO rootfs không bị hiểu nhầm là bảo vệ PVC.
- [ ] HostPath/runtime socket hoặc host root mount bị cấm ở app namespaces trừ exception được duyệt.
- [ ] Không có writable path cho app binary/trust store nếu không thật sự cần.
- [ ] Việc bật read-only không làm mất logging, monitoring hoặc app health.

### 28.5. Policy/admission/CI và vận hành

- [ ] CI static rules kiểm Pod/controller templates, init/sidecar/ephemeral containers.
- [ ] PSS `enforce`/`warn`/`audit`/version và exceptions được hiểu rõ.
- [ ] Custom readOnlyRootFilesystem policy tồn tại nếu đó là quy định tổ chức; không phó mặc PSS Restricted.
- [ ] Admission negative dry-run được test trong sandbox theo mode thực.
- [ ] CI gate fail-closed khi missing/invalid input hoặc tool errors; không lấy “deny=[]” trên empty input làm PASS.
- [ ] Runtime/canary tests chạy trên đúng node/CRI/OS/architecture được hỗ trợ.
- [ ] Mọi policy violation có rule ID, owner, remediation, escalation và rollback.
- [ ] Monitoring phát hiện seccomp denies/capability drift/mount changes ở phạm vi phù hợp.
- [ ] Validation được chạy lại khi đổi image, node runtime, kernel, admission hoặc volume design.
- [ ] Có retention và kiểm soát truy cập đối với logs/evidence, không lưu secrets.
- [ ] Có runbook rõ cho security finding vs suspected compromise và không xóa evidence sớm.

### 28.6. Tiêu chí dừng phát hành

Chặn phát hành hoặc yêu cầu exception theo policy khi:

- Seccomp được yêu cầu nhưng runtime mode không đúng/không xác minh được.
- Capabilities tồn tại ngoài allowlist hoặc `drop ALL` không có trên một container.
- Rootfs phải RO nhưng có path root writable không giải thích hoặc policy declaration thiếu.
- App chỉ chạy nếu bật privileged/Unconfined/SYS_ADMIN mà chưa có security design approval.
- Một sidecar/init/ephemeral container vượt baseline nhưng bị checker bỏ qua.
- Evidence runtime chưa có cho node pool bắt buộc hoặc CI/admission test lỗi.

Không chặn chỉ vì một phép thử tự tạo có expected sai; trước hết xác minh oracle, permissions và setup. Tuy nhiên không chuyển FAIL thành PASS chỉ vì deadline gấp.

## 29. Mẫu hồ sơ kiểm chứng và quy tắc tổng hợp verdict

### 29.1. Mẫu evidence record

~~~text
CONTAINER SECURITY VALIDATION RECORD
Review ID / UTC timestamp:
Module / chapter / lesson:
Environment / cluster / namespace:
Workload / owner / deployment revision:
Pod UID / container name / container ID:
Image repository / immutable digest:
Node OS / arch / kernel / runtime / Kubernetes version:
Policy version / reviewer:

DECLARED SETTINGS
  Pod-level seccomp profile:
  Container-level seccomp override:
  Capabilities drop/add:
  allowPrivilegeEscalation:
  runAsNonRoot / runAsUser / runAsGroup / fsGroup:
  readOnlyRootFilesystem:
  Volume mounts and writable path allowlist:

EFFECTIVE PROCESS STATUS
  Seccomp mode:
  Seccomp_filters:
  NoNewPrivs:
  CapInh:
  CapPrm:
  CapEff:
  CapBnd:
  CapAmb:
  Root mount mode:
  Writable mount evidence:

BEHAVIORAL TESTS
  RW positive control command / exit code:
  Rootfs RO negative command / errno:
  Approved volume positive command / exit code:
  Seccomp specific rule test / profile ID (if required):
  Application smoke test:
  Admission negative dry-run (if required):

GATE DECISIONS
  Seccomp: PASS / FAIL / UNKNOWN
  Capabilities: PASS / FAIL / UNKNOWN
  No-new-privileges: PASS / FAIL / UNKNOWN
  Rootfs and mounts: PASS / FAIL / UNKNOWN
  CI/admission: PASS / FAIL / UNKNOWN
  Runtime compatibility: PASS / FAIL / UNKNOWN
  Overall policy verdict:

EVIDENCE AND GOVERNANCE
  Command/output evidence references:
  Evidence checksum / collection time:
  Redaction scope:
  Deviations, exceptions, owner and expiry:
  Missing coverage / responsible owner:
  Remediation and rollout plan:
  Rollback target digest:
  Next review trigger:
~~~

Không đưa raw credentials, `/proc/self/environ`, Secret contents, kubeconfig hoặc dữ liệu khách hàng vào hồ sơ. Với trường thiếu quyền đọc hoặc thiếu test, ghi `UNKNOWN` và nguồn/bằng chứng còn thiếu.

### 29.2. Quy tắc tổng hợp

- **PASS:** mọi test bắt buộc trong scope có declared/effective/behavioral evidence đúng, không có exception hết hạn và không bỏ sót containers/node pools.
- **FAIL:** có một kiểm soát bắt buộc thực sự vi phạm, chẳng hạn `CapBnd` có quyền cấm, Pod seccomp override Unconfined, rootfs không RO khi bắt buộc.
- **UNKNOWN:** chưa chạy, evidence thiếu, tool/runtime không hỗ trợ, Pod chưa khởi động, test setup lỗi hoặc không xác minh được nguyên nhân denied. Theo gate an toàn, UNKNOWN không trở thành PASS.

**Không suy mọi node/compliance đều PASS** từ một canary. Verdict luôn có scope: workload, container, image digest, OS/arch, node pool, thời gian và policy version.

### 29.3. Đề xuất evidence tối thiểu khi báo Prime/owner

~~~text
VALIDATION RESULT
STATUS: PASS / FAIL / UNKNOWN
SCOPE: Linux container name, immutable image digest, namespace, node pool
SECCOMP: declaration; observed mode; rule-level result or gap
CAPABILITIES: CapEff/CapBnd, drop/add baseline
NO_NEW_PRIVS: 0/1 observation and declaration
ROOTFS: RO declaration + mountinfo + RW/RO test results
WRITABLE MOUNTS: approved paths, limits, actual write test
WORKLOAD HEALTH: startup/functionality after hardening
EVIDENCE: source, time, command, redacted output, checksum
EXCEPTIONS: owner, justification, expiry
BLOCKERS: missing tools, platform, runtime or authority
NEXT ACTION: remediation/canary/retest/approval
~~~

### 29.4. Kiểm lại sau mỗi thay đổi

Ngay cả khi findings đã sửa, đổi image digest có thể làm file permissions/UID/entrypoint khác; đổi node pool có thể đổi seccomp runtime default; đổi volume mounts có thể mở writable paths. Gắn validation với release digest và periodic drift detection thay vì đánh dấu “hoàn thành vĩnh viễn”.

## 30. Tài liệu tham khảo chính thức và phạm vi phiên bản

Những nguồn dưới đây là tài liệu upstream giúp đối chiếu Linux kernel semantics, Docker runtime và Kubernetes API/Pod Security Standards. Phải kiểm **phiên bản thực** của cluster, node OS/kernel, container runtime và công cụ chính sách trước khi chuyển ví dụ thành production gate.

| Tài liệu | Nội dung cần đối chiếu |
| --- | --- |
| [Linux seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) | Modes, seccomp filters, return actions, no-new-privileges và kernel conditions |
| [Linux capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) | Capability sets, bounding/ambient, exec transformations và permission checks |
| [Linux proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) | Các trường `CapInh/Prm/Eff/Bnd/Amb`, `Seccomp`, `NoNewPrivs` |
| [Docker seccomp security profiles](https://docs.docker.com/engine/security/seccomp/) | Default profile, syscalls và cách runtime áp filter |
| [Docker Engine security](https://docs.docker.com/engine/security/) | Namespaces, capabilities và daemon/host trust boundary |
| [Docker container run CLI](https://docs.docker.com/reference/cli/docker/container/run/) | `--cap-drop`, `--cap-add`, `--read-only`, `--security-opt`, `--tmpfs` |
| [Docker tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/) | Writable tmpfs, size/options và data lifecycle |
| [Kubernetes Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) | Pod/container `securityContext`, Linux capabilities, seccomp, readOnlyRootFilesystem, fsGroup |
| [Kubernetes Restrict a Container's Syscalls with seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/) | RuntimeDefault, Localhost profiles, seccomp conformance và kiểm bằng ví dụ |
| [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) | Baseline/Restricted, Linux-only fields và những điều upstream PSS thực sự enforce |
| [Kubernetes Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) | Enforce/audit/warn, versioned namespace policies và exemptions |
| [Kubernetes Linux kernel security constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/) | Seccomp, Linux capabilities, SELinux/AppArmor và kernel security boundaries |
| [Kubernetes Windows security](https://kubernetes.io/docs/concepts/security/windows-security/) | Windows-specific runtime protection, khác biệt với Linux security fields |
| [Kubernetes Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) | Hardening, admission, images, nodes và runtime security |
| [Kubernetes Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) | Audit event fields, retention/evidence và policy coverage |
| [OPA Rego policy language](https://www.openpolicyagent.org/docs/policy-language) | Rego expressions, sets, deny tests và schema validation trong CI |

### 30.1. Những khác biệt cần được kiểm lại theo phiên bản

1. **Docker/CRI/runtime defaults:** danh sách syscalls được RuntimeDefault cho phép/chặn có thể đổi.
2. **Linux kernel/libseccomp:** supported syscall names/numbers, `Seccomp_filters`, seccomp return actions và behavior theo CPU arch.
3. **Kubernetes/PSS:** yêu cầu Linux-only và `spec.os.name` theo phiên bản; `readOnlyRootFilesystem` là policy bổ sung của tổ chức, không mặc định upstream Restricted.
4. **Kubelet/runtime profile distribution:** `Localhost` cần profile thực hiện nhất quán trên node.
5. **Volume/CSI/fsGroup:** ownership, mount readOnly semantics, tmpfs và storage restrictions phụ thuộc driver/node/platform.
6. **User namespaces/rootless mode:** capability sets và DAC host mappings có thể khác non-root container thông thường.
7. **OPA/Rego/admission tools:** versions, schema, input paths và behavior khi thiếu dữ liệu cần test bằng fixtures.
8. **Mixed OS:** Windows không dùng Linux seccomp/capabilities/read-only rootfs y hệt; cần branch riêng.

### 30.2. Khi trích dẫn evidence trong hồ sơ công việc

Ghi **tên tài liệu và version**, không chỉ dán URL. Ví dụ: Kubernetes API version, kernel release, Docker Engine/CRI version, policy revision, profile file hash, image digest và exact command. Không trích kết quả `RuntimeDefault` của Docker vào báo cáo cho một cluster dùng CRI khác mà không kiểm tương ứng.

## 31. Kết luận: kiểm chứng thực tế, không chỉ nhìn YAML

**Seccomp** giới hạn syscalls của Linux process; muốn đánh giá cần đọc declaration, `Seccomp` mode/filter information và, khi policy yêu cầu, kết quả syscall-specific test/audit có thể tái lập. `Seccomp: 2` không tự nói profile nào đang được áp. **Capabilities** quy định phần quyền kernel có thể dùng: drop `ALL`, xem cả `CapEff`/`CapBnd`/các masks khác và không nhầm non-root với không có capability. **No-new-privileges** hỗ trợ giảm escalation qua exec nhưng không tự xóa quyền đang có.

**Read-only root filesystem** giảm khả năng sửa root image/app files và persistence trên writable layer, nhưng một `emptyDir`, tmpfs hoặc PVC được mount RW vẫn có thể ghi. Vì vậy phải có phép thử **cùng UID/image** ở trạng thái RW để chứng minh path vốn writable, trạng thái RO để chứng minh write denial và mount RW riêng để chứng minh chức năng hợp lệ. Phân biệt EROFS với EACCES, review writable path allowlist và không dùng `readOnlyRootFilesystem` như giải pháp thay thế DAC/LSM, Secrets/NetworkPolicy hoặc volume governance.

Trong Kubernetes, Pod Security Standards Restricted giúp hạn chế seccomp/capabilities/privilege escalation trên Linux, **nhưng không mặc định bắt readOnlyRootFilesystem**. Muốn kiểm chứng đầy đủ cần rule riêng trong CI/admission, đánh giá mọi main/init/sidecar/ephemeral container, rồi xác nhận process/mount behavior tại đúng node OS/architecture/CRI. Những cấu hình `RuntimeDefault`/`drop: ALL`/`readOnlyRootFilesystem: true` chỉ trở thành bằng chứng có giá trị khi chúng được gắn với workload, image digest, Pod UID/containerID, runtime/version, expected và actual test result.

Bài học này cung cấp các lab Docker/Kubernetes không đặc quyền, một bài seccomp self-filter trên sandbox x86_64, dữ liệu kiểm định offline, bảng troubleshooting, policy example, mô hình PASS/FAIL/UNKNOWN và checklist production. Không có test đơn lẻ nào chứng minh container “an toàn tuyệt đối”; mục tiêu là phát hiện **lệch chính sách, quyền thừa và writable paths ngoài thiết kế** sớm, với bằng chứng có thể tái lập và không phá môi trường vận hành.

Trong **DEVSECOPS_CONTAINER_SECURITY**, kiểm chứng bảo mật tốt phải vừa **ngăn hành vi vượt quyền**, vừa **giữ ứng dụng chạy được với quyền tối thiểu**, đồng thời có owner, evidence, rollback và lịch đánh giá lại sau mỗi thay đổi image, node hoặc runtime. Nếu không đo được một kiểm soát, hãy ghi UNKNOWN và bổ sung evidence thay vì biến khoảng trống quan sát thành PASS.
