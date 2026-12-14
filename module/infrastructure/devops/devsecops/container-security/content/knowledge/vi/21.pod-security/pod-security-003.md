# AllowPrivilegeEscalation và capabilities của container

> **Chương:** Bảo vệ Pod  
> **Bài học:** AllowPrivilegeEscalation và capabilities của container  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — xây dựng tư duy bảo mật container xuyên suốt build, phân phối image, quét lỗ hổng/SBOM, registry, secrets, chính sách Pod/Kubernetes, giới hạn đặc quyền Linux, giám sát runtime và ứng phó sự cố.

## 1. Vì sao một container non-root vẫn cần giới hạn privilege escalation và capabilities?

Một Pod có thể khai báo `runAsNonRoot: true`, nhưng điều đó **chưa đủ để kết luận tiến trình không thể nhận thêm quyền**. Một executable có bit setuid, setgid, file capabilities hoặc một capability đã được cấp rộng có thể làm thay đổi phạm vi đặc quyền của process. Ngược lại, đặt `allowPrivilegeEscalation: false` không tự xóa những capabilities đã được runtime cấp khi container bắt đầu.

Ví dụ, một ứng dụng chạy UID 10001, được cấp `CAP_CHOWN` để thay đổi ownership một file tạm. Nếu container bật `allowPrivilegeEscalation: false`, Linux vẫn có thể giữ `CAP_CHOWN` đã được cấp tường minh; process dùng capability đó theo quyền hiện có. Cờ `no_new_privs` ngăn process tăng thêm quyền thông qua một số cơ chế của `execve()` như setuid/setgid và file capabilities. Nó **không thu hồi quyền đang có**.

Vì vậy, cần trả lời hai câu hỏi riêng:

- **Privilege escalation:** process có thể nhận thêm quyền khi chạy executable hoặc chuyển trạng thái không?
- **Capabilities:** process hiện được cấp những quyền đặc biệt nào của kernel?

Mục tiêu là giảm quyền ngay từ lúc khởi chạy, sau đó ngăn các cơ chế tự nâng quyền khi process gọi executable khác.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích Linux capabilities thay cho mô hình đặc quyền root nguyên khối và phân biệt các capability sets.
2. Giải thích `no_new_privs`, setuid/setgid, file capabilities và ý nghĩa của `allowPrivilegeEscalation`.
3. Phân biệt `runAsNonRoot`, `privileged`, capabilities và privilege escalation.
4. Thiết kế `securityContext` cho container theo nguyên tắc drop ALL, chỉ add capability cần thiết.
5. So sánh Docker flags với Kubernetes Pod/container securityContext.
6. Hiểu Pod Security Standards Baseline và Restricted giới hạn capabilities khác nhau thế nào.
7. Thực hành kiểm chứng `NoNewPrivs`, `CapEff` và hành vi `CAP_CHOWN` với cả Docker lẫn Kubernetes.
8. Điều tra lỗi `Operation not permitted` và phát hiện cấu hình đặc quyền nguy hiểm trong image, Pod và runtime.
9. Xây checklist admission, CI image review, runtime monitoring và ứng phó khi container có quyền vượt dự kiến.

**Điều kiện:** hiểu UID/GID, Linux filesystem permissions, Docker image/container, Pod/Deployment, namespace và `kubectl`. Các lab dùng máy/cluster Linux thử nghiệm, image BusyBox/Alpine và dữ liệu giả; không cần privileged container hoặc quyền root trên node sản xuất.

## 2. Root, non-root và quyền kernel: ba khái niệm không được đánh đồng

Linux process có UID/GID, supplementary groups, capabilities, namespace context, LSM profile, seccomp filter và các giới hạn khác. UID 0 (root) là danh tính đặc biệt, nhưng nhiều thao tác đặc quyền trong kernel được kiểm soát qua **capabilities**.

| Cấu hình | Ý nghĩa | Không tự bảo đảm điều gì? |
| --- | --- | --- |
| `runAsNonRoot: true` | Yêu cầu container chạy bằng user khác UID 0 | Không tự drop capabilities, không cấm đọc Secret được mount |
| `runAsUser: 10001` | Chỉ định UID của process trong container | Không chứng minh host UID mapping hoặc mọi file đều không thể đọc |
| `capabilities.drop: ["ALL"]` | Yêu cầu runtime loại bỏ các Linux capabilities mặc định khỏi container | Không thay file permissions, seccomp, LSM hoặc RBAC |
| `capabilities.add: ["CHOWN"]` | Cấp capability cụ thể để process thực hiện hành động tương ứng | Không tự giới hạn capability vào một file/path cụ thể |
| `allowPrivilegeEscalation: false` | Đặt Linux `no_new_privs` cho process container theo semantics Kubernetes | Không thu hồi capabilities đã được cấp; không thay drop ALL |
| `privileged: false` | Không chạy container ở chế độ privileged | Không tự cấu hình mọi capability về rỗng |
| `readOnlyRootFilesystem: true` | Root filesystem của container chỉ đọc | Volume mount vẫn có thể writable |
| Seccomp/SELinux/AppArmor | Hạn chế syscall hoặc thao tác truy cập | Không thay thế least-privilege capabilities |

**Nguyên tắc:** một workload an toàn cần nhiều lớp cùng lúc. Chạy non-root, drop capabilities, cấm privilege escalation, seccomp/LSM và giới hạn mount/filesystem/network là các kiểm soát bổ sung.

## 3. Linux capabilities là gì?

Linux capabilities chia một phần quyền đặc biệt thành những quyền nhỏ hơn, cho phép process có thể làm một số thao tác mà không cần chạy toàn bộ dưới root.

| Capability | Quyền tiêu biểu | Rủi ro nếu cấp cho ứng dụng không cần |
| --- | --- | --- |
| `CAP_CHOWN` | Thay đổi owner/group của file theo giới hạn kernel | Có thể thay ownership để mở rộng khả năng truy cập file |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số kiểm tra discretionary file permissions | Đọc/ghi file mà UID/GID thông thường không được phép |
| `CAP_FOWNER` | Bỏ qua một số kiểm tra ownership trên thao tác file | Vượt qua một số hạn chế liên quan chủ sở hữu |
| `CAP_NET_BIND_SERVICE` | Bind vào cổng thấp hơn ngưỡng unprivileged port | Có thể mở cổng đặc quyền theo network namespace |
| `CAP_NET_ADMIN` | Thay đổi cấu hình mạng, interface, route và firewall trong phạm vi áp dụng | Can thiệp dataplane hoặc chính sách mạng của workload |
| `CAP_NET_RAW` | Tạo raw/packet sockets | Quét mạng, tạo packet thô hoặc một số kiểu spoofing |
| `CAP_SETUID` / `CAP_SETGID` | Thay UID/GID process theo điều kiện kernel | Chuyển danh tính trong container và mở đường tới tài khoản khác |
| `CAP_SETPCAP` | Thay đổi một số capability sets | Có thể thao tác quyền của process nếu các điều kiện khác cho phép |
| `CAP_SYS_PTRACE` | Tracing/kiểm tra process khác trong phạm vi cho phép | Đọc memory hoặc can thiệp process khác |
| `CAP_SYS_ADMIN` | Một tập lớn thao tác quản trị kernel/filesystem/namespace | Capability rất rộng, có thể làm suy yếu mạnh ranh giới container |
| `CAP_SYS_MODULE` | Nạp/gỡ kernel modules | Tác động kernel của host nếu ranh giới namespace không ngăn được |
| `CAP_MKNOD` | Tạo special files/device nodes trong phạm vi cho phép | Tạo thiết bị không cần thiết hoặc mở đường tiếp cận host devices nếu kết hợp cấu hình khác |

Tên trong Kubernetes và Docker thường viết **không có tiền tố `CAP_`**, ví dụ `CHOWN`, `NET_BIND_SERVICE`, `SYS_ADMIN`. Trong output Linux, capability thường được hiển thị với tên `CAP_CHOWN`.

### 3.1. Capability không phải ACL theo từng file

Nếu cấp `CAP_CHOWN` cho process, capability cho phép hành động chown trong phạm vi kernel cho phép; nó không tự giới hạn process chỉ đổi owner của `/work/cache.txt`. Muốn hạn chế phạm vi dữ liệu còn cần UID/GID, directory permissions, mount flags, namespaces, LSM và thiết kế ứng dụng.

Tương tự, `CAP_NET_ADMIN` không có nghĩa “chỉ được cấu hình interface eth0 của app”. Phạm vi hiệu lực phụ thuộc network namespace và runtime. Đừng dùng capability như một chính sách phân quyền theo tài nguyên nghiệp vụ.

### 3.2. Capability không đồng nghĩa quyền host không giới hạn

Container chạy trong user/network/mount namespaces và runtime có thể giới hạn capabilities vào user namespace riêng. Tác động cụ thể phụ thuộc kernel, user namespaces, rootless mode, runtime và cấu hình host. Tuy nhiên, capability nguy hiểm vẫn mở rộng đáng kể attack surface và cần được review như một ngoại lệ đặc biệt.

## 4. Năm capability sets của Linux process

Linux lưu nhiều tập capabilities cho từng thread/process. Có thể quan sát trong `/proc/<pid>/status`:

| Field | Tên | Ý nghĩa khái quát |
| --- | --- | --- |
| `CapInh` | Inheritable | Capability có thể được kế thừa qua các quy tắc execve khi điều kiện phù hợp |
| `CapPrm` | Permitted | Tập capability process được phép đưa vào effective theo quy tắc kernel |
| `CapEff` | Effective | Tập capability hiện được kernel dùng để kiểm tra nhiều thao tác đặc quyền |
| `CapBnd` | Bounding | Giới hạn capability có thể đạt được qua một số chuyển đổi execve |
| `CapAmb` | Ambient | Capability có thể được giữ qua execve của executable không privileged trong các điều kiện Linux quy định |

**Đừng chỉ nhìn `CapEff` rồi kết luận toàn bộ quyền đã bị loại bỏ.** `CapPrm`, `CapBnd`, `CapInh` và `CapAmb` giúp hiểu các quyền có thể xuất hiện qua chuyển đổi process.

Ví dụ quan sát:

```bash
grep -E '^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):' /proc/self/status
```

Giá trị capabilities được biểu diễn dạng hex. Dùng công cụ như `capsh --decode=<hex-value>` (gói libcap) hoặc `getpcaps <pid>` để giải mã khi có sẵn. Không tự giả định mọi image đều chứa `capsh` hay `getpcaps`.

### 4.1. Effective và permitted

- Một capability có trong `CapPrm` nghĩa process có thể làm nó effective theo các quy tắc kernel.
- Capability trong `CapEff` đang có hiệu lực để kernel xét nhiều thao tác.
- Một process có thể giữ capability permitted nhưng chưa effective; trạng thái và chuyển đổi cần xem đầy đủ.
- Runtime thường cấu hình các sets khi tạo container; không nên dựa vào một binary hoặc script tự điều chỉnh capabilities sau khi khởi chạy.

### 4.2. Bounding và file capabilities

File executable có thể mang extended attribute capabilities (file capabilities), ví dụ:

```bash
getcap /usr/bin/some-tool
```

Khi process chạy executable, Linux áp dụng quy tắc file capabilities và process capability sets để tính quyền mới. Nếu image vô tình chứa file capability, một binary có thể nhận quyền mà reviewer không nhìn thấy từ Pod YAML đơn thuần.

Trong CI, có thể kiểm tra:

```bash
getcap -r / 2>/dev/null
find / -xdev -type f -perm /6000 -print 2>/dev/null
```

Lệnh quét toàn filesystem có thể tốn thời gian và phụ thuộc image/tools; chạy trong build/test stage phù hợp, không coi kết quả là bằng chứng duy nhất. File setuid/setgid và file capabilities phải có lý do, owner và review.

## 5. `allowPrivilegeEscalation` và `no_new_privs`

### 5.1. Ý nghĩa của `no_new_privs`

Linux flag `no_new_privs` được đặt trên process và không thể bị unset. Khi flag này bật, process không thể nhận thêm privilege thông qua những chuyển đổi đặc quyền khi gọi `execve()`, ví dụ:

- Set-user-ID và set-group-ID bits trên executable không tạo quyền tăng thêm như bình thường.
- File capabilities không cấp thêm quyền qua đường execve như khi flag chưa bật.
- Những chuyển đổi privilege liên quan execve bị giới hạn theo semantics của Linux.

Kubernetes field:

```yaml
securityContext:
  allowPrivilegeEscalation: false
```

được ánh xạ tới Linux `no_new_privs` cho process trong container. Đây là **cờ ngăn tăng thêm quyền qua execve**, không phải công tắc thu hồi tất cả capability.

### 5.2. Ví dụ phân biệt hai cơ chế

Giả sử container được khởi chạy với:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
    add: ["CHOWN"]
```

Kết quả kỳ vọng:

- Process chạy UID 10001.
- `NoNewPrivs: 1`.
- Process vẫn có `CAP_CHOWN` đã được runtime cấp tường minh.
- Process không thể dựa vào executable setuid/file capabilities để nhận thêm quyền qua execve.

Đây là một ví dụ quan trọng: **APE=false và capability add có thể cùng tồn tại**. Nếu workload không cần `CHOWN`, không nên add nó chỉ vì nó xuất hiện trong ví dụ.

### 5.3. Khi nào Kubernetes buộc APE có hiệu lực true?

Trong Kubernetes, `allowPrivilegeEscalation` luôn có hiệu lực true khi container chạy `privileged: true` hoặc có `CAP_SYS_ADMIN`. Vì vậy không thể coi đặt `allowPrivilegeEscalation: false` là cách vô hiệu hóa tác động của `privileged` hay `SYS_ADMIN`.

Nếu không khai báo rõ, không dựa vào default để suy luận chính sách production. Hãy đặt `false` tường minh và xác minh PodSpec cuối cùng cùng runtime state.

### 5.4. APE=false không làm gì?

Nó không:

- Xóa capability đã cấp từ lúc tạo container.
- Biến UID 0 thành UID không phải root.
- Chặn process đọc file mà UID/GID/permissions hiện tại cho phép.
- Chặn đọc Secret volume, biến môi trường hoặc memory đã được process truy cập.
- Chặn mọi syscall nguy hiểm hoặc lỗi kernel.
- Chặn network egress, API authorization hoặc thao tác ứng dụng.
- Thay thế seccomp, AppArmor, SELinux, cgroups hay NetworkPolicy.

**Kết hợp đúng:** drop capability không cần; bật APE=false; chạy non-root; dùng seccomp/LSM; giới hạn mount và filesystem; kiểm soát network/API.

## 6. Setuid/setgid và file capabilities: các nguồn tăng quyền qua execve

### 6.1. Setuid/setgid bit

Một executable có bit setuid có thể chạy với effective UID của owner file (thường là root) nếu filesystem/kernel và các điều kiện liên quan cho phép. Setgid có thể thay effective GID tương tự.

Ví dụ xem các file có setuid/setgid:

```bash
find /usr /bin /sbin -xdev -type f -perm /6000 -print 2>/dev/null
```

Không phải file setuid nào cũng là lỗ hổng; một số tool hệ thống cần nó. Nhưng trong container app tối giản, file setuid không có lý do nên được loại bỏ hoặc giải trình rõ.

### 6.2. File capabilities

File capabilities gắn một hoặc nhiều capability vào executable qua extended attributes. Ví dụ minh họa trong môi trường lab:

```bash
getcap /usr/bin/ping
```

Nếu một executable được gắn `cap_net_raw=ep`, process có thể nhận `CAP_NET_RAW` khi chạy nó theo quy tắc Linux. Khi `no_new_privs` đã bật, đường cấp thêm quyền thông qua file capabilities bị ngăn.

### 6.3. Điều kiện cần xem cùng nhau

- UID/GID và supplementary groups của process.
- `CapPrm/CapEff/CapBnd/CapInh/CapAmb`.
- File owner, mode bits và extended attributes.
- `no_new_privs`.
- User namespace/rootless mode và mount flags.
- Seccomp/LSM policy, kernel version và runtime.

Đừng chỉ xóa shell hoặc đổi Dockerfile `USER` rồi kết luận không còn privilege escalation. Image vẫn có thể chứa binary setuid, file capabilities hoặc app khai thác một capability đã được cấp.

## 7. Những capabilities nguy hiểm cần review kỹ

### 7.1. `CAP_SYS_ADMIN`

Đây là capability rất rộng, thường bị ví như “nhiều quyền quản trị gộp lại”. Nó bao trùm nhiều thao tác mount, namespace và các hoạt động kernel khác. Tác động cụ thể tùy kernel/user namespace/runtime, nhưng cấp `SYS_ADMIN` cho ứng dụng thông thường làm suy yếu đáng kể mô hình container.

Kubernetes cũng coi việc có `CAP_SYS_ADMIN` là trường hợp APE luôn true. Không cố kết hợp `allowPrivilegeEscalation: false` để “làm cho SYS_ADMIN an toàn”.

### 7.2. `CAP_NET_ADMIN` và `CAP_NET_RAW`

- `NET_ADMIN` có thể thay đổi cấu hình network interface, route, firewall trong phạm vi được cấp.
- `NET_RAW` cho phép raw/packet sockets; nhiều ứng dụng web/API không cần.
- Không dùng hai capability này chỉ vì app “cần network”. Hầu hết ứng dụng client/server thông thường không cần chúng.

### 7.3. `CAP_DAC_OVERRIDE`, `CAP_SYS_PTRACE` và `CAP_SETUID`

- `DAC_OVERRIDE` có thể bỏ qua một số file permission checks.
- `SYS_PTRACE` có thể mở rộng khả năng quan sát/can thiệp process khác.
- `SETUID`/`SETGID` cho phép thay đổi UID/GID trong phạm vi kernel quy định.

Chúng đặc biệt nhạy cảm khi container có nhiều process, mount dữ liệu hoặc chứa credential. Hãy hỏi **tại sao app cần capability này**, không chấp nhận lý do “để cho chạy”.

### 7.4. `CAP_NET_BIND_SERVICE`

Capability này cho phép bind cổng thấp hơn ngưỡng unprivileged port của network namespace. Một số cluster/OS đặt `net.ipv4.ip_unprivileged_port_start` thấp tới 0; khi đó process non-root có thể bind port 80 mà không cần capability. Trước khi add, kiểm tra sysctl/runtime behavior; cân nhắc dùng port cao như 8080 và để Service/ingress ánh xạ cổng bên ngoài.

**Không add NET_BIND_SERVICE theo thói quen** nếu app không cần.

## 8. Kubernetes SecurityContext: đặt quyền ở đúng cấp

Kubernetes có hai vị trí securityContext quan trọng:

- **Pod-level `spec.securityContext`:** các thuộc tính áp dụng mặc định/ở cấp Pod như `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup`, `seccompProfile`.
- **Container-level `containers[].securityContext`:** thuộc tính riêng của container như `allowPrivilegeEscalation`, `privileged`, `capabilities`, `readOnlyRootFilesystem` và có thể override một số thuộc tính ở Pod level.

**Capabilities và allowPrivilegeEscalation được cấu hình tại container level**, không đặt trong Pod-level securityContext.

Ví dụ baseline cho ứng dụng không cần capability đặc biệt:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: shop
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
```

Đây là mẫu minh họa; thay digest bằng digest thật đã kiểm chứng và bổ sung resources, probes, volumes, policy theo ứng dụng. `readOnlyRootFilesystem` là hardening hữu ích nhưng không phải điều kiện bắt buộc của Pod Security Standards Restricted.

### 8.1. Vì sao nên drop ALL trước khi add?

Runtime có thể có default capability set. Set mặc định phụ thuộc implementation và phiên bản; không dựa vào danh sách mặc định của một môi trường rồi giả định cluster khác giống hệt.

Mẫu least-privilege:

```yaml
capabilities:
  drop: ["ALL"]
  add:
    - CHOWN
```

Cách này thể hiện rõ **baseline không có capability**, sau đó chỉ thêm capability có lý do. Nếu workload không cần CHOWN, chỉ giữ:

```yaml
capabilities:
  drop: ["ALL"]
```

### 8.2. Mỗi container cần cấu hình riêng

Trong Pod có app, sidecar, init container và ephemeral debug container, không giả định một container có securityContext thì mọi container khác tự có cùng quyền. Review từng container:

- App container.
- Init containers (có thể chạy trước app và truy cập cùng volumes).
- Sidecars (log, proxy, secrets agent).
- Ephemeral containers được thêm trong lúc debug theo policy cluster.

Không cấp capability cho toàn bộ Pod bằng cách sửa nhầm cấp YAML; capability là thuộc tính container-level.

## 9. Docker: ánh xạ các kiểm soát tương ứng

Docker cung cấp các flags thường dùng:

| Mục đích | Docker flag | Ý nghĩa |
| --- | --- | --- |
| Drop mọi capabilities | `--cap-drop=ALL` | Loại bỏ capability mặc định |
| Add một capability | `--cap-add=CHOWN` | Cấp đúng capability được yêu cầu |
| Cấm privilege gain qua execve | `--security-opt no-new-privileges=true` | Đặt no_new_privs |
| Chạy non-root | `--user 10001:10001` | Chỉ định UID/GID |
| Rootfs read-only | `--read-only` | Chỉ cho ghi vào mounts writable được cấp |
| Giới hạn memory/CPU | `--memory`, `--cpus` | Hạn chế tài nguyên |
| Không dùng privileged mode | Không dùng `--privileged` | Tránh cấp rộng capabilities/devices/host access |

Ví dụ:

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges=true \
  --read-only \
  --tmpfs /work:rw,nosuid,nodev,noexec,size=8m,mode=1777 \
  alpine:3.21 sh -ec '
    id
    grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status
    echo "temporary data" > /work/demo.txt
    test -s /work/demo.txt
  '
```

**Kỳ vọng:** process non-root, rootfs chỉ đọc, capabilities được drop và `NoNewPrivs: 1`; file tạm ghi được trong tmpfs. Không cần `--privileged`.

### 9.1. Dockerfile cũng cần least privilege

Ví dụ image app:

```dockerfile
FROM alpine:3.21

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app

WORKDIR /app
COPY --chown=10001:10001 server /app/server

USER 10001:10001
ENTRYPOINT ["/app/server"]
```

Dockerfile `USER` thiết lập user mặc định cho image; runtime vẫn có thể override nếu người triển khai có quyền. Cần kết hợp Docker run/Compose/Kubernetes securityContext và policy admission. Dockerfile không tự thiết lập toàn bộ seccomp, capabilities và APE cho mọi runtime.

## 10. Pod Security Standards: Baseline và Restricted

Pod Security Admission thực thi Pod Security Standards theo namespace labels. Hai mức quan trọng:

| Mức | Capability policy khái quát | Khi dùng |
| --- | --- | --- |
| **Baseline** | Chặn capabilities ngoài allowlist; cho phép một số capability phổ biến, trong đó có CHOWN | Workload cần mức nền tảng, vẫn phải review quyền còn lại |
| **Restricted** | Yêu cầu drop ALL; chỉ cho phép add `NET_BIND_SERVICE` trong phạm vi quy định | Baseline chặt cho workload ứng dụng Linux thông thường |

Restricted cũng yêu cầu `allowPrivilegeEscalation: false` và seccomp profile phù hợp; các yêu cầu khác về non-root/host namespaces cũng áp dụng. Xem Pod Security Standards theo phiên bản cluster đang chạy.

### 10.1. Restricted không có nghĩa mọi hành vi đã an toàn

- Restricted không thay thế RBAC, Secret access control, network egress policy hoặc app authorization.
- Restricted không mặc định bắt buộc `readOnlyRootFilesystem: true`.
- Restricted không tự kiểm tra CVE, SBOM, image signature hoặc provenance.
- Một workload hợp lệ theo Restricted vẫn có thể có bug ứng dụng và xử lý dữ liệu nhạy cảm sai.
- Người có quyền root trên node vẫn ở ranh giới tin cậy mạnh hơn Pod.

### 10.2. Ngoại lệ phải có owner và thời hạn

Nếu một workload hệ thống thật sự cần capability ngoài Restricted, không hạ toàn namespace thành Privileged chỉ để chạy nó. Tách namespace/node pool và áp ngoại lệ admission hẹp theo workload, image digest, service account, owner và thời hạn; audit việc sử dụng ngoại lệ.

## 11. Lab A — Docker: chứng minh APE/no_new_privs không xóa capability đã cấp

**Mục tiêu:** tạo một file trong tmpfs, thay ownership bằng `CAP_CHOWN` khi capability được cấp rõ ràng, sau đó chạy lại không có capability và thấy thao tác bị từ chối. Cả hai lần đều bật no_new_privs.

**Điều kiện:** Docker Engine chạy Linux containers trên máy/VM lab, Bash và image `alpine:3.21`. Dùng daemon thử nghiệm được cấp phép; không chạy trên host production. `CAP_CHOWN` chỉ thao tác file trong tmpfs của container lab.

### Bước 1 — Cấp CHOWN duy nhất và bật no-new-privileges

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --cap-add=CHOWN \
  --security-opt no-new-privileges=true \
  --read-only \
  --tmpfs /work:rw,nosuid,nodev,noexec,size=8m,mode=1777 \
  alpine:3.21 sh -ec '
    id
    grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status
    touch /work/marker
    chown 10002:10002 /work/marker
    ls -ln /work/marker
    echo "PASS: explicitly granted CHOWN works with no_new_privs"
  '
```

**Kỳ vọng:**

- Process chạy UID/GID 10001.
- `NoNewPrivs: 1`.
- Capability set có `CAP_CHOWN` theo cấu hình runtime; thường `CapEff` không bằng 0.
- `chown 10002:10002` thành công trong tmpfs.
- Root filesystem vẫn chỉ đọc; không có capability khác được yêu cầu.

Nếu lệnh chown bị từ chối, xem runtime/user namespace, capability set thực tế và kernel. Không tăng lên `--privileged` để làm test qua.

### Bước 2 — Drop ALL, không add capability

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges=true \
  --read-only \
  --tmpfs /work:rw,nosuid,nodev,noexec,size=8m,mode=1777 \
  alpine:3.21 sh -ec '
    id
    grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status
    touch /work/marker
    if chown 10002:10002 /work/marker 2>/dev/null; then
      echo "FAIL: CHOWN succeeded without capability"; exit 1
    fi
    echo "PASS: chown denied after dropping all capabilities"
  '
```

**Kỳ vọng:** `NoNewPrivs: 1`, các capability sets hiệu lực phù hợp với drop ALL và `chown` thất bại với permission error. Hai bước cho thấy:

- APE/no_new_privs được bật trong cả hai trường hợp.
- Lần đầu thao tác thành công vì CHOWN đã được runtime cấp trước khi process chạy.
- Lần hai thao tác thất bại vì không có capability đó và UID thường không sở hữu quyền đổi owner tùy ý.

### Bước 3 — Đọc kết quả đúng cách

| Quan sát | Kết luận |
| --- | --- |
| NNP=1, CapEff có CHOWN, chown thành công | APE=false không xóa capability được cấp |
| NNP=1, CapEff=0, chown thất bại | Drop ALL đã loại quyền CHOWN |
| Cả hai đều rootfs RO | Mount tmpfs riêng vẫn writable |
| Không dùng privileged | Không cần cấp toàn bộ quyền để thực hành một capability |

Kết quả capability set phụ thuộc runtime/kernel. Nếu cần giải mã, dùng `capsh --decode` với hex từ `CapEff` trên máy có libcap; đừng copy giá trị Secret hoặc dữ liệu ứng dụng vào báo cáo.

## 12. Lab B — Kubernetes: CHOWN được cấp có kiểm soát trong namespace Baseline

**Mục tiêu:** tạo hai Pods non-root trong namespace Pod Security Baseline: một Pod có `CAP_CHOWN` được add tường minh, Pod còn lại drop ALL. Kiểm tra `NoNewPrivs`, `CapEff` và hành vi file. Sau đó thử thêm capability không được phép trong Baseline và thử Pod CHOWN trong namespace Restricted bằng server-side dry-run.

**Điều kiện:** cluster Kubernetes thử nghiệm với Linux node, `kubectl`, quyền tạo namespace/Pod. Image `busybox:1.36.1` cần pull được. Không sửa namespace người khác hoặc dùng cluster production.

### Bước 1 — Tạo namespace Baseline

```bash
kubectl create namespace pod-capability-lab

kubectl label namespace pod-capability-lab \
  pod-security.kubernetes.io/enforce=baseline \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace pod-capability-lab --show-labels
```

Baseline cho phép `CHOWN` trong allowlist của PSS Baseline. Label `warn/audit=restricted` chỉ cảnh báo/ghi nhận các vi phạm Restricted, không tự chặn chúng. Enforcement ở đây là Baseline.

### Bước 2 — Pod có CHOWN nhưng APE=false

Lưu thành `chown-enabled.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: chown-enabled
  namespace: pod-capability-lab
  labels:
    app: chown-enabled
spec:
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
          add: ["CHOWN"]
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 16Mi
```

Áp dụng và đợi Pod Ready:

```bash
kubectl apply --dry-run=server -f chown-enabled.yaml
kubectl apply -f chown-enabled.yaml

kubectl -n pod-capability-lab wait \
  --for=condition=Ready pod/chown-enabled --timeout=120s
```

Nếu bị từ chối ở Baseline, kiểm tra version Pod Security Standards và danh sách capability allowlist của cluster. Không hạ enforcement để ép lệnh thành công.

### Bước 3 — Kiểm tra capability và NNP từ process

```bash
kubectl -n pod-capability-lab exec chown-enabled -c test -- sh -ec '
  id
  grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status
  touch /work/marker
  chown 10002:10002 /work/marker
  ls -ln /work/marker
  echo "PASS: CHOWN works while NoNewPrivs is enabled"
'
```

**Kỳ vọng:** process UID 10001, `NoNewPrivs: 1`, có capability CHOWN trong effective/permitted set và chown file trong emptyDir thành công. `fsGroup` giúp group permission cho volume; quyền thực tế phụ thuộc kubelet/runtime/volume plugin, vì vậy kiểm tra thay vì giả định.

### Bước 4 — Pod drop ALL, không add CHOWN

Lưu thành `chown-dropped.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: chown-dropped
  namespace: pod-capability-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 16Mi
```

```bash
kubectl apply --dry-run=server -f chown-dropped.yaml
kubectl apply -f chown-dropped.yaml

kubectl -n pod-capability-lab wait \
  --for=condition=Ready pod/chown-dropped --timeout=120s
```

Kiểm tra âm:

```bash
kubectl -n pod-capability-lab exec chown-dropped -c test -- sh -ec '
  id
  grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status
  touch /work/marker
  if chown 10002:10002 /work/marker 2>/dev/null; then
    echo "FAIL: CHOWN unexpectedly succeeded"; exit 1
  fi
  echo "PASS: CHOWN denied after drop ALL"
'
```

**Kỳ vọng:** NNP vẫn bằng 1, effective capability không còn CHOWN và lệnh chown bị từ chối.

### Bước 5 — Negative test: capability nguy hiểm bị Baseline chặn

Tạo file `sys-admin-denied.yaml` với Pod có `capabilities.add: ["SYS_ADMIN"]` trong cùng namespace Baseline; giữ các trường non-root/NNP/seccomp phù hợp:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sys-admin-denied
  namespace: pod-capability-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sleep", "600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
          add: ["SYS_ADMIN"]
```

Chỉ thử admission, không tạo Pod:

```bash
kubectl apply --dry-run=server -f sys-admin-denied.yaml
```

**Kỳ vọng:** Pod Security Baseline từ chối capability SYS_ADMIN vì nằm ngoài allowlist. Nếu không bị từ chối, kiểm tra namespace label, exemption và admission config; không chạy apply thật cho Pod negative.

### Bước 6 — Restricted chỉ cho phép thêm NET_BIND_SERVICE

Tạo namespace Restricted riêng:

```bash
kubectl create namespace pod-restricted-lab

kubectl label namespace pod-restricted-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest
```

Tạo một bản sao của `chown-enabled.yaml` nhưng đổi namespace thành `pod-restricted-lab`; giữ `drop: ["ALL"]`, `add: ["CHOWN"]` và các yêu cầu Restricted khác. Chạy:

```bash
kubectl apply --dry-run=server -f restricted-chown-denied.yaml
```

**Kỳ vọng:** admission từ chối vì Restricted chỉ cho phép add `NET_BIND_SERVICE` trong policy hiện hành. Nếu ứng dụng cần CHOWN thực sự, phải đánh giá ngoại lệ/namespace Baseline riêng với owner và lý do; không hạ toàn cluster xuống Privileged.

### Bước 7 — Kiểm tra PodSpec cuối cùng

```bash
kubectl -n pod-capability-lab get pod chown-enabled \
  -o jsonpath='{.spec.containers[0].securityContext.allowPrivilegeEscalation}{"\n"}{.spec.containers[0].securityContext.capabilities.drop}{"\n"}{.spec.containers[0].securityContext.capabilities.add}{"\n"}'
```

**Kỳ vọng:** `false`, `["ALL"]` và `["CHOWN"]`. Đây là cấu hình đã được API server lưu; đối chiếu thêm với `/proc/self/status` để xác minh trạng thái process thực tế.

### Bước 8 — Dọn đúng namespace lab

```bash
kubectl -n pod-capability-lab delete pod \
  chown-enabled chown-dropped --ignore-not-found

# Chỉ xóa namespace do bạn tạo sau khi xác nhận không có
# tài nguyên khác đang dùng:
# kubectl delete namespace pod-capability-lab
# kubectl delete namespace pod-restricted-lab
```

Không xóa namespace chung hoặc Pod không thuộc lab. Negative test dùng server-side dry-run nên không tạo Pod SYS_ADMIN.

## 13. Pod Security Restricted và các ngoại lệ capability

Restricted yêu cầu:

- `allowPrivilegeEscalation: false` cho mọi container theo policy.
- `capabilities.drop: ["ALL"]`.
- Chỉ được add `NET_BIND_SERVICE` trong danh sách cho phép.
- Seccomp profile được đặt theo yêu cầu Restricted.
- Non-root và các giới hạn host/namespace theo chuẩn.

Baseline cho phép một danh sách capability hẹp hơn Privileged nhưng rộng hơn Restricted. Cụ thể allowlist thay đổi theo chuẩn/version được chọn; CHOWN là một capability được phép ở Baseline trong Pod Security Standards hiện hành. **Pin enforcement version** trong production thay vì dựa mù vào `latest`, và kiểm tra tài liệu đúng Kubernetes version.

### 13.1. Ngoại lệ không được biến thành lối tắt

Nếu một workload legacy cần capability:

1. Xác định syscall/hành động chính xác cần capability.
2. Kiểm tra có thể thay bằng port cao, init step hoặc thiết kế ứng dụng khác không.
3. Chỉ cấp capability cụ thể, không cấp privileged.
4. Giới hạn namespace, ServiceAccount, image digest và node pool.
5. Ghi owner, lý do, thời hạn và phương án bỏ ngoại lệ.
6. Monitor hành vi runtime liên quan và kiểm thử sau mỗi lần nâng image/runtime.
7. Xem lại khi application/library thay đổi.

Không thêm `SYS_ADMIN` vì “Docker-in-Docker cần nó” mà không phân tích builder isolation; ưu tiên builder service riêng hoặc môi trường sandbox chuyên biệt.

## 14. Capability và các kiểm soát Linux khác

| Kiểm soát | Giảm rủi ro gì? | Có thay capabilities không? |
| --- | --- | --- |
| User/GID, supplementary groups | Hạn chế quyền file và danh tính process | Không |
| `no_new_privs` | Ngăn privilege gain qua execve | Không |
| Seccomp | Giới hạn syscall có thể gọi | Không |
| AppArmor/SELinux | Giới hạn thao tác file/process/network theo MAC policy | Không |
| Namespaces | Tách namespace và một số quyền/tài nguyên được nhìn thấy | Không |
| cgroups | Giới hạn CPU, memory, pids và resource usage | Không |
| Read-only rootfs | Ngăn sửa root filesystem | Không |
| NetworkPolicy | Giới hạn kết nối L3/L4 theo CNI hỗ trợ | Không |
| RBAC | Kiểm soát quyền gọi Kubernetes API | Không |
| Image signature/SBOM/scan | Kiểm soát nguồn gốc/thành phần artifact | Không |

Các lớp này tương hỗ. Ví dụ `CAP_NET_ADMIN` có thể làm thay đổi cấu hình mạng trong namespace; NetworkPolicy có thể vẫn enforce tại dataplane theo CNI, nhưng không nên giả định mọi tổ hợp đều an toàn nếu app được phép điều khiển interface/route. Cần kiểm thử cụ thể.

## 15. Lỗi thường gặp khi bật APE=false hoặc drop capabilities

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `Operation not permitted` khi chown | Không có CAP_CHOWN; UID không sở hữu quyền | Xác định có thật sự cần chown runtime; sửa ownership lúc build hoặc dùng volume ownership phù hợp |
| App không bind được port 80 | Không có NET_BIND_SERVICE và port threshold yêu cầu capability | Dùng port cao hoặc đánh giá add NET_BIND_SERVICE theo policy |
| Tool không mở raw socket | Thiếu NET_RAW | Xem có thể bỏ tính năng hoặc dùng service chuyên trách; không add bừa |
| Process không thay UID/GID | Thiếu SETUID/SETGID hoặc no_new_privs ngăn setuid executable | Sửa thiết kế chạy đúng UID từ đầu, không thêm quyền chỉ để giữ legacy flow |
| Init container lỗi permission volume | UID/GID/fsGroup không phù hợp | Điều chỉnh ownership/permissions ở storage/init design; tránh root/privileged toàn bộ |
| Chương trình setuid chạy nhưng không có quyền | APE=false đặt no_new_privs | Thay bằng process chạy đúng identity và capability tối thiểu |
| Pod bị admission từ chối | Capability ngoài allowlist của PSS | Đọc thông báo, đánh giá thay thế/ngoại lệ hẹp |
| CapEff khác kỳ vọng | Runtime defaults, capability add/drop, namespace hoặc mutation | Xem PodSpec cuối và process `/proc/self/status` |
| App chạy được trong Docker nhưng không chạy ở K8s Restricted | Docker cấp capability khác hoặc policy K8s chặt hơn | Chuẩn hóa securityContext và kiểm thử trên cluster đích |
| NNP=1 nhưng app vẫn thực hiện thao tác nhạy cảm | Process đã có capability/UID/file permission từ trước | Drop quyền hiện có, không chỉ bật APE=false |

**Không sửa lỗi bằng `privileged: true`, `--privileged` hoặc `CAP_SYS_ADMIN` nếu chưa chứng minh nhu cầu và ranh giới bị ảnh hưởng.**

## 16. Image build và supply chain: ngăn file privilege ngoài ý muốn

Capabilities có thể xuất hiện từ filesystem image, không chỉ từ Pod YAML. Trong quy trình DevSecOps:

- Dùng base image tối giản, chỉ cài package cần thiết.
- Tạo user/group không phải root và `USER` rõ trong Dockerfile.
- Không dùng `chmod u+s` hoặc `setcap` nếu không có yêu cầu được review.
- Kiểm tra file setuid/setgid và file capabilities sau build; xem cả metadata/xattrs mà công cụ scan hỗ trợ.
- Không chạy build step với quyền cao hơn cần thiết; tách builder khỏi runtime workload.
- Scan CVE, secret, SBOM và provenance; ký image và pin digest.
- Kiểm soát admission để workload không dùng image không được duyệt.
- Theo dõi thay đổi capability/ownership giữa image versions.

Ví dụ kiểm tra ở CI trong image test stage:

```bash
find / -xdev -type f -perm /6000 -print 2>/dev/null || true
getcap -r / 2>/dev/null || true
```

Đây là kiểm tra phát hiện, không phải chính sách hoàn chỉnh. Một số filesystem/proc paths hoặc file hệ thống có thể không đọc được; cần allowlist có lý do và review kết quả. Đừng bỏ qua file capability chỉ vì scan CVE báo không có lỗ hổng.

### 16.1. File capability trong image có thể gây bất ngờ

Image layer có thể giữ extended attributes theo hỗ trợ của filesystem/build tool. Khi chạy, runtime còn xét capability bounding set, user namespace và no_new_privs. Hãy kiểm tra **image artifact thực tế** bằng tool hỗ trợ, không chỉ đọc Dockerfile.

## 17. Runtime monitoring: phát hiện privilege drift

Nên theo dõi:

- Pod/container được tạo với `privileged: true`.
- `allowPrivilegeEscalation` không false hoặc thiếu theo policy.
- Capabilities add khác allowlist, đặc biệt SYS_ADMIN, SYS_MODULE, SYS_PTRACE, NET_ADMIN, DAC_OVERRIDE.
- Pod có host namespaces, hostPath hoặc runtime socket.
- Process trong container có UID 0 ngoài baseline, capability sets thay đổi hoặc executable setuid/file capability bất thường.
- Lệnh/shell/process spawn không thuộc hành vi ứng dụng; các hành vi mount, ptrace, raw socket hoặc kernel module operations đáng ngờ.
- Admission exemptions, namespace labels hoặc policy bị hạ.
- Image digest thay đổi hoặc runtime process không khớp image/Deployment mong muốn.

Runtime detection có thể dùng audit, eBPF/EDR, Falco hoặc nền tảng tương đương. Sensor thường cần quyền host cao; chỉ triển khai sensor đã được review, giới hạn quyền và bảo vệ logs. Không bật privileged DaemonSet không kiểm soát chỉ để giám sát capabilities.

## 18. Quy trình review capability trước khi cấp

Với mỗi capability được yêu cầu, trả lời:

1. Ứng dụng thực hiện thao tác kernel nào cần quyền này?
2. Có thể xử lý ở build/init step hoặc sidecar chuyên trách thay vì app runtime không?
3. Có thể dùng port cao, file ownership chuẩn hoặc API thay cho capability không?
4. Capability có bị giới hạn trong namespace/user namespace phù hợp không?
5. App có thực sự cần capability trong toàn bộ vòng đời không?
6. Có thể chạy với `allowPrivilegeEscalation: false` và drop mọi quyền khác không?
7. Pod Security Baseline/Restricted có cho phép không? Nếu không, ngoại lệ nằm ở đâu và ai phê duyệt?
8. Có test positive/negative và quan sát `CapEff/CapBnd/NoNewPrivs` không?
9. Có monitor hành vi sử dụng capability và owner chịu trách nhiệm không?
10. Khi workload/image/runtime thay đổi, ai review lại?

### 18.1. Ma trận quyết định

| Nhu cầu | Ưu tiên | Ngoại lệ chỉ khi |
| --- | --- | --- |
| Ghi file cache | UID/GID + writable volume đúng ownership | Không dùng CHOWN nếu có thể tạo đúng ownership từ đầu |
| Bind cổng HTTP | Port cao + Service mapping | Cần port thấp thật và kiểm tra sysctl, có thể dùng NET_BIND_SERVICE |
| Thay ownership file lúc startup | Chuẩn bị ownership lúc build/volume setup | CHOWN được cấp hẹp và thời gian chạy ngắn |
| Thay đổi network interface | Service/network operator riêng | NET_ADMIN có lý do rõ, namespace/policy kiểm soát |
| Debug process khác | Debug workflow có kiểm soát | SYS_PTRACE chỉ trong môi trường/time window đặc biệt |
| Quản trị mount/namespace | Thiết kế node/runtime plugin chuyên trách | SYS_ADMIN cần isolation mạnh và review cấp cao |
| Nạp kernel module | Node management ngoài Pod | Không cấp SYS_MODULE cho app container |

## 19. Incident response khi container có capability vượt dự kiến

1. **Khoanh vùng workload:** namespace, Pod, container, node, image digest, service account và thời điểm tạo.
2. **Ghi nhận trạng thái:** PodSpec sau admission, runtime securityContext, process UID/GID và capability sets; bảo vệ bằng chứng, không chạy thêm lệnh gây thay đổi.
3. **Cô lập theo mức rủi ro:** chặn egress hoặc scale/cordon theo runbook; không tự xóa Pod nếu cần giữ forensic evidence.
4. **Đánh giá capability:** capability nào được cấp, process có dùng syscall/hành động tương ứng không, có privileged/hostPath/socket/host namespace không.
5. **Kiểm tra node:** nếu có SYS_ADMIN, runtime socket hoặc dấu hiệu host compromise, mở rộng điều tra sang các workload cùng node.
6. **Thu hồi đường cấp quyền:** sửa deployment/admission/RoleBinding, chặn image digest hoặc capability policy không hợp lệ.
7. **Rotate secrets:** nếu process có thể đọc credential, coi credential liên quan có khả năng bị lộ; revoke/rotate ở provider.
8. **Rebuild/redeploy:** dùng image đã kiểm chứng, securityContext tối thiểu, node sạch nếu cần.
9. **Kiểm thử:** admission deny capability không được phép, positive test capability tối thiểu, NNP và runtime state phù hợp.
10. **Cập nhật baseline:** thêm policy/scan và owner review để tránh tái diễn.

Không kết luận sự cố đã xử lý chỉ vì đã đặt `allowPrivilegeEscalation: false`. Cần xác minh capability hiện có đã bị loại bỏ và credential có thể truy cập đã được bảo vệ.

## 20. Checklist đưa workload lên production

### SecurityContext

- [ ] Container chạy non-root bằng UID/GID được xác định rõ.
- [ ] `allowPrivilegeEscalation: false` được đặt tường minh cho từng container.
- [ ] `capabilities.drop: ["ALL"]` được áp dụng.
- [ ] Mỗi capability add có lý do kỹ thuật, owner, phê duyệt và thời hạn review.
- [ ] Không có `privileged: true` hoặc `CAP_SYS_ADMIN` cho app thông thường.
- [ ] Init containers, sidecars và debug/ephemeral containers được kiểm tra riêng.
- [ ] Seccomp RuntimeDefault hoặc profile đã review được áp dụng.
- [ ] Read-only root filesystem và writable mounts tối thiểu được cấu hình khi phù hợp.

### Policy và runtime

- [ ] Namespace enforce Pod Security Baseline/Restricted theo mục tiêu và phiên bản được pin.
- [ ] Admission policy kiểm tra capability additions, privileged và ngoại lệ.
- [ ] PodSpec sau admission được đọc lại và so với manifest mong muốn.
- [ ] Runtime process state có bằng chứng từ `/proc/self/status` hoặc công cụ phù hợp.
- [ ] `CapEff`, `CapPrm`, `CapBnd`, `CapAmb` và `NoNewPrivs` được hiểu đúng.
- [ ] Docker daemon/CRI socket không mount vào app container.
- [ ] Runtime/kernel/LSM/seccomp được vá và monitor.
- [ ] NetworkPolicy và app authz được xét độc lập với capabilities.

### Image và vận hành

- [ ] Image chạy USER non-root, không có setuid/file capabilities ngoài allowlist.
- [ ] SBOM, CVE scan, secret scan, provenance và image signature được kiểm tra.
- [ ] Deploy pin image digest đã xác minh.
- [ ] CI phát hiện `chmod u+s`/`setcap` hoặc thay đổi file capabilities ngoài dự kiến.
- [ ] Có positive/negative tests cho capability cần dùng và capability bị cấm.
- [ ] Có cảnh báo privileged, capability drift, UID 0 và process bất thường.
- [ ] Runbook xử lý node compromise và credential exposure có sẵn.

## 21. Câu hỏi tự kiểm tra

1. `allowPrivilegeEscalation: false` ánh xạ tới cờ Linux nào?
2. Vì sao APE=false không tự loại bỏ `CAP_CHOWN` được cấp khi tạo container?
3. `runAsNonRoot: true` có đồng nghĩa `CapEff=0` không?
4. Khác biệt giữa `CapPrm` và `CapEff` là gì?
5. Tại sao nên drop ALL trước khi add một capability?
6. Vì sao `CAP_SYS_ADMIN` là ngoại lệ rủi ro cao?
7. Restricted cho phép add capability nào theo Pod Security Standards hiện hành?
8. Baseline và Restricted khác nhau ra sao đối với CHOWN?
9. Vì sao Docker `--cap-add=CHOWN` không thay thế `--security-opt no-new-privileges=true`?
10. `readOnlyRootFilesystem: true` có làm volume mount trở thành read-only không?
11. Vì sao container chạy non-root vẫn có thể bind cổng thấp khi sysctl cho phép?
12. Những file nào cần kiểm tra để phát hiện setuid/setgid và file capabilities trong image?
13. Tại sao capability là thuộc tính container-level chứ không phải một quyền chung tự áp dụng cho mọi container trong Pod?
14. Nếu Pod bị admission từ chối khi add CHOWN trong Restricted, có nên hạ toàn namespace xuống Privileged không?
15. Khi runtime state khác Pod YAML, cần kiểm tra những thành phần nào?

**Gợi ý đáp án:** (1) `no_new_privs`; (2) NNP ngăn privilege gain qua execve, không thu hồi quyền đã cấp; (3) không; (4) permitted là tập được phép dùng, effective là tập đang có hiệu lực; (5) giảm bề mặt quyền mặc định; (6) rất nhiều thao tác quản trị kernel; (7) NET_BIND_SERVICE; (8) Baseline allow CHOWN trong allowlist, Restricted chỉ cho NET_BIND_SERVICE; (9) capability đã cấp và ngăn privilege gain là hai việc khác nhau; (10) không; (11) unprivileged port threshold có thể được hạ; (12) setuid/setgid bits và extended file capabilities; (13) mỗi process/container có cấu hình runtime riêng; (14) không; (15) admission mutation, runtime/OCI, kernel, user namespace và securityContext cuối cùng.

## 22. Tài liệu tham khảo

- [Kubernetes: Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, capabilities, seccomp và allowPrivilegeEscalation.
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted và capability allowlists.
- [Kubernetes: Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — namespace labels enforce/warn/audit.
- [Docker: Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/) — `--cap-add`, `--cap-drop`, privileged mode và security options.
- [Linux man-pages: capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) — capability sets và từng capability.
- [Linux man-pages: execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html) — setuid/file capability semantics và `no_new_privs`.
- [Linux kernel: No New Privileges Flag](https://docs.kernel.org/userspace-api/no_new_privs.html) — hành vi và giới hạn của NNP.
- [Linux kernel: Seccomp filter](https://docs.kernel.org/userspace-api/seccomp_filter.html) — syscall filtering bổ trợ.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — cách runtime mô tả process, namespaces, capabilities và mounts.

Tên capability, policy allowlist và hành vi runtime phải được đối chiếu theo kernel, Kubernetes version, CRI implementation và image đang chạy. Lab minh họa cơ chế; không thay thế review trên cluster thực tế.

## 23. Ghi nhớ

**Capabilities quyết định process đang có những quyền kernel đặc biệt nào; `allowPrivilegeEscalation: false` ngăn process nhận thêm privilege qua execve, nhưng không thu hồi quyền đã cấp.** Vì vậy, cấu hình an toàn bắt đầu bằng non-root, drop ALL, chỉ add capability thật sự cần và bật APE=false. Kết hợp Pod Security Standards, seccomp/LSM, filesystem/network restrictions, kiểm tra file setuid/file capabilities trong image và giám sát runtime. Bằng chứng cần đối chiếu cả PodSpec sau admission lẫn `CapEff`/`CapBnd`/`NoNewPrivs` của process. Đừng dùng privileged hoặc SYS_ADMIN để chữa lỗi permission; hãy tìm đúng thao tác cần quyền và thu hẹp nó đến mức nhỏ nhất.
