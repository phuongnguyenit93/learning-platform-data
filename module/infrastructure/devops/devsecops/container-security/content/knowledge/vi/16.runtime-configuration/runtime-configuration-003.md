# Loại bỏ capabilities và cấm nâng quyền

> **Chương:** Cấu hình runtime  
> **Bài học:** Loại bỏ capabilities và cấm nâng quyền  
> **Phạm vi:** `DEVSECOPS_CONTAINER_SECURITY` — bảo mật container trong chuỗi build, phân phối image và chạy workload. Bài này tập trung vào **quyền của tiến trình Linux tại runtime**, cách giới hạn Linux capabilities và ngăn tiến trình nhận thêm đặc quyền khi thực thi chương trình khác, đặc biệt trong Docker và Kubernetes.

## 1. Tại sao container cần ít quyền hơn mặc định?

Một image ứng dụng có thể đã được quét CVE, tạo SBOM, ký và lưu trong registry an toàn. Tuy nhiên, khi ứng dụng chạy, kẻ tấn công vẫn có thể khai thác lỗi trong process để thử đọc dữ liệu không được phép, thao tác mạng hoặc tương tác với kernel. Vì mọi container trên một node Linux dùng chung kernel của host, **quyền của tiến trình container** là một phần quan trọng của mô hình bảo vệ.

Một số workload chỉ cần mở cổng HTTP trên `8080` và đọc file cấu hình. Nó thường không cần các quyền như:

- Tạo raw network socket (liên quan `CAP_NET_RAW`).
- Đổi UID/GID tùy ý nhờ `CAP_SETUID` hoặc `CAP_SETGID`.
- Bỏ qua kiểm tra quyền file với `CAP_DAC_OVERRIDE`.
- Thao tác mount/namespaces rộng qua `CAP_SYS_ADMIN`.
- Dò xét tiến trình khác bằng `CAP_SYS_PTRACE` hoặc nạp kernel module.

**Nguyên tắc:** Bắt đầu với việc **loại bỏ toàn bộ capabilities**, chỉ thêm quyền thực sự cần và đã xác minh, đồng thời **cấm tiến trình nâng thêm đặc quyền khi `execve()`**. Trong Kubernetes, cặp cấu hình điển hình là:

```yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
```

Hai thiết lập trên **bổ trợ** nhau nhưng **không tương đương**. Xóa capabilities giảm quyền hiện có/khả năng cấp quyền của process; `allowPrivilegeEscalation: false` yêu cầu ngăn việc nhận thêm quyền qua thực thi chương trình theo cơ chế Linux `no_new_privs`.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao UID 0, Linux capabilities, `privileged` và `no_new_privs` là các khái niệm khác nhau.
2. Đọc được `CapInh`, `CapPrm`, `CapEff`, `CapBnd`, `CapAmb` và `NoNewPrivs` trong `/proc/<pid>/status`.
3. Cấu hình container Docker với `--cap-drop ALL` và `--security-opt no-new-privileges`.
4. Tạo Pod Kubernetes có `capabilities.drop: ["ALL"]`, `allowPrivilegeEscalation: false`, UID không phải root và seccomp thích hợp.
5. Đánh giá khi nào cần ngoại lệ `NET_BIND_SERVICE`; tránh cấp `SYS_ADMIN` hoặc `privileged` để chữa lỗi ứng dụng.
6. Kiểm thử bằng lệnh runtime, server-side admission và đối chiếu policy; xác định lỗi quyền thay vì tắt hàng loạt cơ chế bảo vệ.
7. Thiết kế checklist và cách triển khai rộng cho workload thật, kể cả init container, sidecar và CI build.

**Điều kiện thực hành:** biết Docker CLI, Pod, Deployment, ServiceAccount, `kubectl` cơ bản; có môi trường Docker/Kubernetes **thử nghiệm**. Các lệnh kiểm tra capability dùng **Linux container**; Windows container có mô hình bảo mật khác và không áp dụng trực tiếp các trường capabilities Linux.

## 2. Linux capabilities là gì?

Linux trước đây phân biệt thô “root được làm mọi thứ” và “non-root bị giới hạn”. Capabilities tách nhiều quyền đặc biệt của kernel thành các **đơn vị nhỏ hơn**, cho phép cấp hoặc bỏ từng quyền độc lập. Đây là cơ chế ở cấp **tiến trình/thread**; quyền thực tế còn tùy user namespace, kernel, LSM, seccomp và các cài đặt khác.

Ví dụ:

| Capability | Quyền điển hình | Vì sao app thông thường thường không cần |
| --- | --- | --- |
| `CAP_NET_BIND_SERVICE` | Bind cổng TCP/UDP được coi là đặc quyền, thường là cổng dưới 1024 | Web app có thể listen cổng 8080 và để Service/Ingress định tuyến |
| `CAP_NET_RAW` | Một số thao tác raw/packet socket | REST API thông thường chỉ dùng TCP/UDP socket |
| `CAP_CHOWN` | Đổi owner file theo cách yêu cầu privilege | Image nên có ownership đúng trước khi chạy |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số kiểm tra quyền đọc/ghi/thực thi của DAC | Nên cấp file permission tối thiểu, không bỏ kiểm tra |
| `CAP_FOWNER` | Bỏ qua một số kiểm tra yêu cầu tiến trình là chủ file | Tạo file với UID/GID phù hợp thay vì nới quyền |
| `CAP_SETUID`, `CAP_SETGID` | Thay đổi UID/GID theo phạm vi capability | Process ứng dụng thường nên chạy với UID/GID cố định |
| `CAP_KILL` | Gửi tín hiệu tới tiến trình ngoài các giới hạn owner thông thường | Container app không cần can thiệp process khác |
| `CAP_SYS_CHROOT` | Thực hiện một số thao tác `chroot` | Thường đã được runtime đóng gói filesystem |
| `CAP_SYS_PTRACE` | Kiểm tra/điều khiển process theo quyền rộng hơn | Dễ lộ memory, token hoặc secret của process khác |
| `CAP_SYS_ADMIN` | Tập chức năng quản trị rất rộng, bao gồm nhiều thao tác mount/namespace | Quyền rủi ro cao, không phù hợp app nghiệp vụ thông thường |
| `CAP_SYS_MODULE` | Nạp/gỡ kernel modules | Workload thông thường không được thay đổi kernel host |
| `CAP_SYS_TIME` | Thay đổi đồng hồ hệ thống trong phạm vi kernel cho phép | Ứng dụng có thể đọc giờ, không cần đặt giờ |
| `CAP_MKNOD` | Tạo special device files theo quyền được cấp | App không nên tạo device node |
| `CAP_SETPCAP` | Một số thao tác quản lý capability | Thường không cần nếu process không quản trị đặc quyền |

**Chú ý:** bảng là cách hiểu khái quát; quyền thực tế còn bị giới hạn bởi kernel version và namespace. Chẳng hạn khả năng mở cổng thấp có thể thay đổi nếu sysctl `net.ipv4.ip_unprivileged_port_start` được cấu hình khác mặc định. Không suy ra việc một lệnh chạy được là do có một capability cụ thể mà chưa đo điều kiện thực tế.

### 2.1. Những điều capabilities không giải quyết

- Không sửa lỗ hổng trong mã nguồn hoặc base image; vẫn cần scan, SBOM và kiểm soát image.
- Không thay thế user namespace, non-root UID, seccomp, AppArmor/SELinux, network policy hay giới hạn volume.
- Không tự ngăn dữ liệu bị đọc bởi process **đã có quyền** đọc file hoặc gọi API.
- Không tạo ranh giới bảo mật như VM: container vẫn cùng dùng kernel với host.
- Không bảo đảm sandbox an toàn nếu container được chạy `privileged`, chia sẻ namespace host, mount socket Docker/CRI hoặc được cấp quyền nguy hiểm khác.

## 3. Phân biệt root, capability và privileged mode

### 3.1. UID 0 không đồng nghĩa với “có mọi capability”

Trong container, một process có thể mang UID 0 nhưng tập capabilities đã bị xóa. Ngược lại, một process non-root có thể được cấp một capability nhất định tùy cách runtime cấu hình. Vì vậy phải quan sát **cả UID lẫn capability set**, không chỉ chạy `id`.

| Tình huống | Đánh giá |
| --- | --- |
| `runAsUser: 0`, capabilities mặc định | Thường có nhiều quyền hơn ứng dụng cần; còn phụ thuộc runtime |
| `runAsUser: 0`, `drop: ["ALL"]` | Hạn chế nhiều đặc quyền kernel nhưng UID 0 vẫn có thể thao tác file do root sở hữu trong phạm vi DAC |
| `runAsNonRoot: true` và `drop: ["ALL"]` | Phù hợp cho nhiều ứng dụng, giảm quyền UID và capability |
| `privileged: true` | Nới ranh giới an toàn đáng kể; không thể coi chính sách “drop ALL” là bảo vệ tương đương |
| Non-root nhưng mount host socket/runtime control API | Có thể vẫn điều khiển host qua API đó nếu được cấp quyền; UID thấp không bù được lỗ hổng kiến trúc |

**Không xây chính sách chỉ dựa trên “image không chạy root”.** Cần xem cả capabilities, NNP, volume mount, namespace, thiết bị, syscall profile và ServiceAccount/RBAC.

### 3.2. Vì sao privileged container là ngoại lệ nghiêm trọng?

`privileged: true` cho container khả năng truy cập rộng tới thiết bị và quyền kernel do runtime cung cấp, thường vượt xa nhu cầu của một ứng dụng HTTP, worker queue hoặc cron job. Kubernetes mô tả `allowPrivilegeEscalation` là **luôn có hiệu lực true** đối với container chạy privileged hoặc có `CAP_SYS_ADMIN`; không nên dựa vào cờ `allowPrivilegeEscalation: false` để “khóa lại” một workload đã có các quyền này.

**Quy tắc review:** Nếu một bản sửa lỗi đưa thêm `privileged: true` hoặc `CAP_SYS_ADMIN`, yêu cầu lý do kỹ thuật, đánh giá phạm vi host, threat model và lựa chọn giảm quyền khác trước khi chấp thuận. Không dùng hai quyền này như biện pháp gỡ lỗi mặc định.

## 4. Năm capability set và cách đọc trạng thái tiến trình

Linux quản lý nhiều tập capability; mỗi tập giải quyết một phần vòng đời quyền của process:

| Trường `/proc/<pid>/status` | Tên | Ý nghĩa khái quát |
| --- | --- | --- |
| `CapInh` | Inheritable | Capability có thể tham gia quy tắc kế thừa qua `execve()` |
| `CapPrm` | Permitted | Tập capability tối đa mà process hiện có thể kích hoạt theo quy tắc kernel |
| `CapEff` | Effective | Capability kernel kiểm tra khi process thực hiện thao tác đặc quyền |
| `CapBnd` | Bounding | Giới hạn khả năng nhận capability từ file qua `execve()`; rất quan trọng để không “lấy lại” quyền đã bỏ |
| `CapAmb` | Ambient | Tập có thể được mang qua `execve()` thông thường với các điều kiện kernel quy định |

Các tập được biểu diễn dưới dạng **bitmask thập lục phân**, không phải danh sách chuỗi. Không dùng mỗi `CapEff=0` để tuyên bố process vĩnh viễn không thể có capability: còn phải xem `CapPrm`, `CapBnd`, `CapAmb` và quy tắc `execve()`.

Lệnh quan sát trên Linux:

```sh
grep -E '^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):' /proc/self/status
```

Ví dụ **minh họa** khi đã drop toàn bộ capability và bật NNP:

```text
CapInh:  0000000000000000
CapPrm:  0000000000000000
CapEff:  0000000000000000
CapBnd:  0000000000000000
CapAmb:  0000000000000000
NoNewPrivs: 1
```

Giá trị trên là mục tiêu lab, **không phải cam kết mọi runtime và phiên bản kernel luôn hiển thị y hệt**. Khi đọc `/proc/self/status`, hãy lưu ý lệnh `grep` tự là một process; dùng `/proc/1/status` nếu muốn xem PID 1 của container. Với công cụ `capsh` hoặc `getpcaps`, có thể giải mã bitmask khi chúng đã được cài đặt trong môi trường lab; không cần thêm chúng vào image production chỉ để debug.

## 5. `no_new_privs` và `allowPrivilegeEscalation: false`

### 5.1. `no_new_privs` thực hiện điều gì?

Linux có cờ `no_new_privs` (NNP). Khi bật, quá trình `execve()` không được cấp quyền cao hơn so với trạng thái mà process được phép có nếu không có cơ chế nâng quyền thông qua file thực thi. Ví dụ:

- Chương trình có bit **setuid** không được dùng việc `execve()` để nhận đặc quyền UID mới mà NNP sẽ cấm.
- **File capabilities** không thể được dùng để nâng permitted capability qua `execve()` khi NNP chặn.
- Một số cơ chế bảo vệ khác sẽ không bị nới lỏng thông qua `execve()`.

NNP được kế thừa bởi các tiến trình con và không thể đơn giản tắt lại sau khi đã bật. Trong OCI/container runtime, cấu hình `noNewPrivileges` yêu cầu runtime bật cơ chế tương ứng ở kernel.

### 5.2. NNP **không** làm gì?

- **Không tự xóa capability process đã có.** Nếu app đang sở hữu một capability mạnh, `NoNewPrivs: 1` không khiến capability đó biến mất.
- **Không tự đổi UID 0 thành non-root.** UID hiện tại vẫn giữ nguyên.
- **Không ngăn lỗi logic, RCE, khai thác kernel, lộ secret hoặc gọi dịch vụ mạng** bằng các quyền vốn đã có.
- **Không thay thế seccomp hay LSM.** Nó chủ yếu giới hạn cơ chế **nhận thêm** quyền khi thực thi.
- **Không áp dụng như ranh giới bảo vệ cho privileged container.** Cần loại bỏ quyền gốc trước.

Bởi vậy, bộ ba phổ biến cho ứng dụng là **non-root UID + drop ALL + no_new_privs**. Bổ sung seccomp, read-only filesystem, network policy, admission và hạn chế ServiceAccount theo nhu cầu.

### 5.3. Ánh xạ giữa Docker và Kubernetes

| Mục tiêu | Docker CLI (Linux) | Kubernetes (Linux) |
| --- | --- | --- |
| Bỏ capability mặc định | `--cap-drop=ALL` | `securityContext.capabilities.drop: ["ALL"]` |
| Thêm một capability cần thiết | `--cap-add=NET_BIND_SERVICE` | `securityContext.capabilities.add: ["NET_BIND_SERVICE"]` |
| Cấm nâng quyền qua exec | `--security-opt no-new-privileges` | `securityContext.allowPrivilegeEscalation: false` |
| Chạy non-root | `--user 10001:10001` | `runAsNonRoot: true`, `runAsUser: 10001` |
| Root filesystem chỉ đọc | `--read-only` | `readOnlyRootFilesystem: true` |
| Seccomp | Mặc định hoặc profile do runtime hỗ trợ | `seccompProfile.type: RuntimeDefault` |

Trong Kubernetes, `capabilities` và `allowPrivilegeEscalation` đặt trong **securityContext của từng container**, không phải chỉ trong `spec.securityContext` của Pod. `runAsNonRoot`, UID/GID và `seccompProfile` có thể được cấu hình ở Pod level và/hoặc container level theo quy tắc ưu tiên.

## 6. Bộ baseline runtime đề xuất cho ứng dụng Linux

Đối với một dịch vụ web hoặc worker không cần quyền kernel đặc biệt:

1. **Chạy non-root**, UID/GID cố định và ownership filesystem đã thiết lập ở build hoặc volume.
2. **Drop tất cả capability:** không giữ ngầm các quyền mặc định của runtime.
3. **Bật NNP:** không cấp thêm quyền thông qua setuid/file capability khi exec.
4. **Seccomp RuntimeDefault:** giới hạn syscall theo profile mặc định runtime; không hiểu nhầm nó đồng nhất trên mọi node.
5. **Root filesystem chỉ đọc** nếu ứng dụng hỗ trợ; cấp volume/`emptyDir` cụ thể cho nơi thật sự cần ghi.
6. **Không privileged, không host namespaces, không mount container runtime socket hoặc hostPath nhạy cảm**.
7. **Không tự động mount token ServiceAccount** nếu app không dùng Kubernetes API.
8. **Tách quyền theo container:** app, sidecar, init container có nhu cầu khác nhau nhưng đều phải qua đánh giá.
9. **NetworkPolicy và resource limits** theo môi trường; các cơ chế này không thay thế việc hạ capability.
10. **Kiểm tra trong CI, admission và trên process thực**, không dừng ở YAML review.

### 6.1. Vì sao nên bỏ `NET_RAW`?

Một số runtime mặc định có thể cấp `NET_RAW`. Với ứng dụng HTTP thông thường, quyền tạo raw socket/packet socket thường không cần thiết. Việc giữ nó mở thêm bề mặt tương tác network stack. Tuy nhiên cần phân biệt khả năng của Linux trong user/network namespace và công cụ yêu cầu raw sockets: ví dụ một số kiểu ping hoặc network diagnosis. Không bật nó chỉ để “ping được”; ưu tiên cơ chế health check phù hợp TCP/HTTP hoặc công cụ quan sát tách quyền.

### 6.2. Vì sao nên bỏ `CHOWN`/`SETUID`/`DAC_OVERRIDE`?

Thay vì chạy container với quyền sửa ownership hoặc bỏ qua file permission, chuẩn bị filesystem bằng build pipeline: COPY với ownership phù hợp, cấp đường dẫn writable rõ ràng và cấu hình UID/GID nhất quán. Điều này cũng giảm khác biệt giữa image đã test và container chạy production.

## 7. Lab A — Kiểm tra capabilities và NNP bằng Docker

**Mục tiêu:** quan sát thay đổi từ cấu hình mặc định sang cấu hình giảm quyền; xác nhận flags ở kernel mà không cần thực hiện hành vi tấn công.

**Điều kiện:** Docker Engine chạy Linux containers trong máy/VM lab; có quyền gọi Docker; máy có thể pull `alpine:3.21`. Không chạy ví dụ trên host production hoặc Docker daemon chứa workload quan trọng. Tag image chỉ dùng để tiện lab; production phải xác minh nguồn và pin digest đã review.

### Bước 1 — Quan sát cấu hình Docker mặc định

```bash
docker run --rm alpine:3.21 sh -c \
  'id; grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/1/status'
```

**Ghi nhận:** UID của PID 1, `CapEff`, `CapBnd` và `NoNewPrivs`. Đừng ghi số hex từ ví dụ vào báo cáo như kết quả thật; giá trị thay đổi theo Docker, rootless/user namespace và daemon configuration.

**Kỳ vọng thường gặp:** container với image chạy mặc định UID 0 được runtime cấp một số capability; NNP có thể chưa bật. Nhưng nếu Docker daemon, security policy hoặc rootless mode đã đặt giới hạn chặt hơn, kết quả có thể khác.

### Bước 2 — Drop ALL và cấm nâng quyền

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --read-only \
  --pids-limit 128 \
  alpine:3.21 sh -c \
  'id; grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/1/status'
```

**Kỳ vọng trên Linux runtime hỗ trợ:** `id` cho UID/GID 10001; `NoNewPrivs: 1`; các tập capability trong ví dụ này bằng 0. Thực hiện lab trong môi trường được quyền thao tác; `--read-only` chỉ áp dụng root filesystem của container và không thay đổi việc đọc `/proc`.

**Kết luận:** Đây là chứng cứ **quan sát process**. Nó mạnh hơn việc chỉ nhìn cấu hình CLI nhưng không chứng minh image không có lỗ hổng hoặc kernel không thể bị khai thác.

### Bước 3 — Cô lập tác dụng của `cap-drop` và NNP

Thử thêm một lần chạy UID 0 nhưng vẫn drop ALL để hiểu sự khác biệt:

```bash
docker run --rm \
  --user 0:0 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  alpine:3.21 sh -c \
  'id; grep -E "^(Cap(Prm|Eff|Bnd)|NoNewPrivs):" /proc/1/status'
```

**Kỳ vọng:** UID vẫn là 0, nhưng `CapPrm`/`CapEff`/`CapBnd` bằng 0 và `NoNewPrivs: 1`. Đó là lý do **UID 0 không đồng nhất với tập capability**, dù vẫn nên tránh UID 0 cho ứng dụng.

### Bước 4 — Quan sát ngoại lệ `NET_BIND_SERVICE`

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --cap-add=NET_BIND_SERVICE \
  --security-opt no-new-privileges \
  alpine:3.21 sh -c \
  'id; grep -E "^(Cap(Prm|Eff|Bnd)|NoNewPrivs):" /proc/1/status'
```

So `CapBnd` với Bước 2. Capability `CAP_NET_BIND_SERVICE` có số thứ tự bit 10 (hex `0x400`); tùy UID, runtime, quy tắc exec và NNP, capability có thể xuất hiện ở bounding set nhưng **không nhất thiết ở effective set** của tiến trình non-root. Không kết luận rằng việc thêm `--cap-add` đã cho app thực quyền mà không kiểm tra `CapEff` và thử chức năng đúng nhu cầu.

**Kiểm tra tình huống thực:** một web app listen cổng `8080` thường không cần `NET_BIND_SERVICE`. Cách đó đơn giản và an toàn hơn cấp thêm capability cho cổng 80/443. Nếu môi trường cho non-root bind low port thông qua `net.ipv4.ip_unprivileged_port_start`, cũng không được suy ra capability cần thiết chỉ từ số cổng.

### Bước 5 — Tiêu chí PASS

| Phép kiểm tra | Kết quả cần ghi | PASS khi |
| --- | --- | --- |
| Baseline mặc định | UID, capability masks, NNP | Có dữ liệu thực tế để so |
| Drop ALL, non-root, NNP | UID=10001, `Cap*`, `NoNewPrivs` | Có thể xác nhận tập quyền đã giảm và NNP=1 |
| UID 0, drop ALL | UID=0, CapEff/CapBnd | Phân biệt root UID với capabilities |
| Ngoại lệ NET_BIND_SERVICE | CapBnd/CapEff và lý do cần ngoại lệ | Không cấp thêm quyền chỉ vì tên chức năng |
| Khả năng khởi động app | Kết quả chương trình trong container | Lệnh thử vẫn chạy dưới cấu hình giảm quyền |

**Dọn lab:** lệnh sử dụng `--rm` nên container sẽ bị xóa sau khi thoát; không chạy `docker system prune` vì có thể tác động image/volume khác.

## 8. Kubernetes: cấu hình `securityContext` an toàn

### 8.1. Pod level và container level

Một cấu hình hợp lệ có thể tách như sau:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: cap-locked
  namespace: cap-lab
  labels:
    app: cap-locked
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
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
```

Các trường quan trọng:

- `runAsNonRoot` yêu cầu không chạy process chính bằng UID 0; `runAsUser` chọn UID, `runAsGroup` chọn GID.
- `capabilities.drop` nằm dưới `containers[].securityContext`, áp dụng cho **container đó**; khi có init/sidecar cần kiểm soát từng container.
- `allowPrivilegeEscalation: false` yêu cầu không cấp thêm đặc quyền qua `execve()` (trên Linux tương ứng NNP).
- `seccompProfile: RuntimeDefault` yêu cầu profile default của CRI; không phải toàn bộ syscall đều bị chặn và nội dung có thể khác runtime.
- `readOnlyRootFilesystem: true` là biện pháp hỗ trợ để giới hạn ghi vào rootfs; app cần chỗ ghi thì cấp volume riêng phù hợp.
- `automountServiceAccountToken: false` không trực tiếp giảm capability, nhưng tránh mang token Kubernetes vào app không cần gọi API.
- `privileged: false` đặt rõ ý định, không đảm bảo an toàn nếu các quyền nhạy cảm khác vẫn được bật.

Image `busybox` và tag chỉ phục vụ lab; bản production nên dùng digest đã xác minh, image không chứa tool/debug không cần thiết, và đánh giá quyền ghi file của ứng dụng.

### 8.2. Pod Security Standards (PSS) — Restricted

Ở Linux Pod, mức **Restricted** của Kubernetes Pod Security Standards yêu cầu một số thiết lập phù hợp với bài học:

- Không cho phép container chạy `privileged`.
- `allowPrivilegeEscalation` cần là `false` đối với Linux containers.
- Mỗi container áp dụng `capabilities.drop: ["ALL"]`; capability được phép thêm rất hạn chế, điển hình chỉ `NET_BIND_SERVICE`.
- Yêu cầu non-root và một cấu hình seccomp được phép (thường `RuntimeDefault` hoặc `Localhost`).
- Thừa hưởng các giới hạn từ mức Baseline, gồm nhiều loại host namespace và volume nguy hiểm.

**Quan trọng:** PSS là tiêu chuẩn chính sách. Chỉ khi cluster thực sự bật Pod Security Admission hoặc admission engine tương đương ở namespace phù hợp thì cấu hình mới được thực thi ở thời điểm tạo Pod. Kiểm tra cả **enforce**, **audit** và **warn**: cảnh báo không đồng nghĩa đã chặn.

## 9. Lab B — Tạo Pod giảm quyền trong namespace Kubernetes riêng

**Mục tiêu:** triển khai Pod với drop ALL và NNP, kiểm tra process thực tế, sau đó thử một Pod vi phạm chính sách với **server-side dry-run** để xác nhận cơ chế admission.

**Điều kiện:** cluster lab có Linux node, quyền tạo namespace/Pod và khả năng pull image test. Không sửa nhãn Pod Security trên namespace dùng chung; tạo namespace lab mới nếu được phép.

### Bước 1 — Tạo namespace và policy minh họa

Lưu nội dung sau thành `cap-lab-namespace.yaml` **trên môi trường thực hành của người học**:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: cap-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Áp dụng:

```bash
kubectl apply -f cap-lab-namespace.yaml
kubectl get namespace cap-lab --show-labels
```

Nếu cluster thiếu quyền tạo namespace hoặc admission được cấu hình khác, nhờ quản trị cluster chuẩn bị **namespace thử nghiệm riêng** theo chính sách tương đương. Không dùng namespace production để thử thay đổi policy.

### Bước 2 — Tạo Pod đã giảm quyền

Lưu YAML từ **mục 8.1** vào file `cap-locked.yaml`, rồi áp dụng:

```bash
kubectl apply -f cap-locked.yaml

kubectl -n cap-lab wait --for=condition=Ready \
  pod/cap-locked --timeout=120s

kubectl -n cap-lab get pod cap-locked -o wide
```

**Kỳ vọng:** Pod có trạng thái `Ready` sau khi pull image; không cần grant `NET_RAW`, `SYS_ADMIN` hay privileged. Nếu image pull thất bại do mạng/registry, đó là vấn đề khác với capability security.

### Bước 3 — Kiểm tra cấu hình **được API server chấp nhận**

```bash
kubectl -n cap-lab get pod cap-locked \
  -o jsonpath='{.spec.containers[0].securityContext.capabilities.drop[0]}{"\n"}{.spec.containers[0].securityContext.allowPrivilegeEscalation}{"\n"}{.spec.securityContext.runAsUser}{"\n"}'
```

**Kỳ vọng:** lần lượt có `ALL`, `false`, `10001`. Đây là kiểm chứng manifest đã đi qua API/admission, chưa phải kết quả quan sát kernel.

### Bước 4 — Kiểm tra **quyền thực tế** trong Pod

```bash
kubectl -n cap-lab exec cap-locked -c app -- sh -c \
  'id; grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/1/status'
```

**Kỳ vọng:** UID/GID 10001; `NoNewPrivs: 1`; capability sets bằng 0 trong ví dụ này. Nếu giá trị khác, điều tra runtime, Pod đã được mutate bởi admission, cấu hình image, user namespace hoặc khả năng hỗ trợ của node. Không “sửa” bằng cách thêm `privileged: true`.

### Bước 5 — Negative test bằng server-side dry-run

Tạo `cap-negative.yaml` riêng; manifest giống Pod giảm quyền nhưng **cố ý bật `allowPrivilegeEscalation: true`**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: cap-negative
  namespace: cap-lab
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
        allowPrivilegeEscalation: true
        capabilities:
          drop: ["ALL"]
```

Chỉ chạy **dry-run phía server**, không yêu cầu tạo Pod không an toàn:

```bash
kubectl apply --dry-run=server -f cap-negative.yaml
```

Nếu namespace lab có Pod Security Admission ở chế độ `enforce=restricted`, kỳ vọng request bị **từ chối** vì cờ `allowPrivilegeEscalation: true`. Nếu vẫn được phép, phải kiểm tra admission controller, namespace labels, phiên bản, đường kiểm thử và khả năng có policy exemption; đừng tự kết luận cluster đang bảo vệ đúng chỉ vì YAML được cấu hình.

### Bước 6 — Dọn tài nguyên

```bash
kubectl -n cap-lab delete pod cap-locked --ignore-not-found

# Chỉ xóa namespace nếu do chính bài lab này tạo ra và
# bạn xác nhận không có tài nguyên khác đang được dùng:
# kubectl delete namespace cap-lab
```

Đừng chạy xóa hàng loạt hoặc xóa namespace dùng chung. Duy trì bản ghi kiểm chứng các tiêu chí PASS trong hệ thống học tập/CI thay vì chụp thông tin nhạy cảm của workload khác.

## 10. Thay đặc quyền bằng thay đổi kiến trúc ứng dụng

Mục tiêu tốt nhất là **không cần capability** ngay từ thiết kế. Một số tình huống:

| Yêu cầu được nêu | Cách ít quyền nên thử trước | Khi vẫn cần ngoại lệ |
| --- | --- | --- |
| “Ứng dụng phải listen cổng 80” | Cho app listen `8080`, Service/Ingress/Gateway xử lý cổng ngoài | Kiểm tra sysctl và nhu cầu thực; nếu buộc bind low port mới cân nhắc `NET_BIND_SERVICE` |
| “Process cần ghi `/var/log`” | Ghi log ra stdout/stderr; thu gom bằng agent | Nếu cần file, cấp volume có quyền phù hợp thay vì `CHOWN` rộng |
| “App không đọc được file config” | Sửa owner/group/mode trong image hoặc Secret volume | Không thêm `DAC_OVERRIDE` chỉ để bỏ qua kiểm tra |
| “Cần chown khi khởi động” | Dùng `COPY --chown` lúc build, `fsGroup`/volume ownership thích hợp | Chỉ ngoại lệ cho quá trình init đã kiểm soát, không mặc định cả app |
| “Cần chạy ping” | Dùng readiness HTTP/TCP, DNS hoặc telemetry thích hợp | Nếu thật sự cần raw ICMP, đánh giá quyền và môi trường kernel |
| “Cần inspect process khác” | Dùng metrics, logs, tracing có kiểm soát | Debug pod/công cụ chuyên dụng có phạm vi, không cấp `SYS_PTRACE` lâu dài cho app |
| “Cần mount filesystem từ trong Pod” | Cấu hình volume/CSI ở orchestration layer | Driver hoặc node-level component chuyên dụng với security review |
| “Cần điều khiển Docker daemon” | Dùng builder riêng cô lập hoặc API có quyền tối thiểu, không mount host socket | Đánh giá riêng vì socket Docker thường vượt xa rủi ro một capability |

### 10.1. Ví dụ Service định tuyến cổng cao

Ứng dụng chỉ listen `8080`; Service có thể phục vụ cổng `80` trong cluster và chuyển tới port 8080 của Pod:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: demo
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
```

**Lưu ý:** Service trên cổng 80 **không tự tạo TLS** hoặc expose ra Internet. Nếu cần HTTPS, cấu hình Gateway/Ingress/TLS hay app TLS phù hợp. Ví dụ chỉ minh họa cách tránh bind low port trong process container.

### 10.2. Ngoại lệ `NET_BIND_SERVICE` có điều kiện

Nếu yêu cầu thật sự cần capability này:

```yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
    add: ["NET_BIND_SERVICE"]
```

Cách này bám theo khả năng ngoại lệ hạn chế của PSS Restricted. Nhưng **thêm một capability không có nghĩa process non-root chắc chắn sở hữu nó ở `CapEff`**; phải kiểm tra thực thi và kernel settings. Nếu chỉ cần TCP high port, **không thêm**.

## 11. Quy trình tìm capability thật sự cần thiết

Khi một container không chạy được sau khi drop ALL, **không bật lại toàn bộ quyền**. Làm theo quy trình:

1. **Tái hiện ở môi trường lab** có image/digest, cấu hình và kernel/runtime tương đương production.
2. **Quan sát lỗi chính xác**: `Operation not permitted (EPERM)`, `Permission denied (EACCES)`, lỗi bind socket, file ownership, seccomp denial hoặc LSM audit.
3. **Xác định syscall/tài nguyên**, tránh suy đoán: file path, port, UID, capability sets, namespace, seccomp profile và AppArmor/SELinux.
4. **Đề xuất thay kiến trúc** trước khi đề xuất thêm quyền: đổi port, sửa image ownership, gắn volume, dùng sidecar phù hợp.
5. **Nếu bắt buộc thêm một capability**, chứng minh bằng test A/B và quan sát `CapEff/CapBnd`; ghi nhận phạm vi và review.
6. **Thử lại với NNP vẫn bật**, UID non-root, filesystem/volume tối thiểu và seccomp/LSM giữ nguyên.
7. **Ghi ngoại lệ có owner, lý do, thời hạn, biện pháp bù, kiểm thử âm và ngày đánh giá lại**.
8. **Triển khai qua policy-as-code** và có cảnh báo khi ngoài baseline hoặc phát sinh capability mới.

Ví dụ: lỗi `bind: permission denied` ở port 80 có thể do privilege port threshold, nhưng cũng có thể do network namespace, SELinux, container runtime hoặc app config. Cần quan sát `net.ipv4.ip_unprivileged_port_start` và tình trạng socket, không tự gán nguyên nhân `NET_BIND_SERVICE`.

### 11.1. Lưu ý về file capabilities và setuid binaries

Một file thực thi có setuid bit hoặc capability xattr có thể tạo quyền bổ sung khi được chạy ở môi trường cho phép. Cần:

- Kiểm tra file đặc quyền trong image build nếu threat model có yêu cầu.
- Không dựa vào việc bỏ UID root **một mình** để chặn đường setuid/file capability.
- Bật NNP để giới hạn nâng quyền khi exec và drop bounding capability set.
- Giảm số binary/utility trong image production; cân nhắc distroless cho ứng dụng phù hợp.
- Với volume writable không cần chạy file, có thể xem xét mount options và chính sách `noexec/nosuid` nếu môi trường hỗ trợ; đừng tuyên bố các cờ đó thay thế NNP.

Không cần tự tạo setuid binary trong cluster để chứng minh policy: quan sát `NoNewPrivs` và kiểm tra admission đủ cho lab cơ bản; thử nghiệm đặc thù về setuid chỉ thực hiện trong máy ảo cô lập có phép thử và giám sát thích hợp.

## 12. Cấu hình trong Deployment và các container phụ

Một Deployment có thể có **nhiều container**: app chính, sidecar log/mesh, init container và đôi khi ephemeral container khi debug. Trường `securityContext` đặt trên app chính **không mặc nhiên áp dụng** cho các container khác.

Ví dụ trích đoạn Deployment (chỉ minh họa các trường trọng tâm; cần image digest thực và volume/ports phù hợp khi triển khai):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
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
          ports:
            - containerPort: 8080
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 256Mi
```

**Trước khi dùng thật:** thay placeholder digest bằng digest OCI hợp lệ đã được kiểm chứng chữ ký/provenance; xác nhận image có thể chạy non-root và không cần ghi lên rootfs; bổ sung probes, volume và cấu hình ứng dụng phù hợp. `containerPort` chỉ là metadata khai báo port, không mở socket hay tạo quyền bind.

### 12.1. Init container

Init container có thể cần chuẩn bị file, nhưng không nên mặc nhiên được cấp `privileged` hoặc `CHOWN`. Nếu cần sửa owner volume, xem xét cơ chế ownership của storage, `fsGroup`, CSI driver và thiết kế image. Nếu ngoại lệ không tránh được, tách công việc init ngắn hạn, giới hạn namespace/mount, giám sát và kiểm tra policy riêng — không mặc định chuyển quyền init sang container app.

### 12.2. Sidecar và debug container

Sidecar do mesh hoặc agent inject có thể có securityContext khác. Chính sách cần bao phủ container được thêm qua admission/mutation, không chỉ YAML trước khi apply. Ephemeral containers để debug cũng cần chịu chính sách và RBAC phù hợp; không dùng quyền debug như đường vòng nâng quyền runtime.

### 12.3. PSS không thay toàn bộ security review

Namespace đạt Restricted không tự chứng minh image được ký, secret được cấp đúng, network egress an toàn hoặc host không có lỗ hổng kernel. Đặt PSS cạnh image verification, SBOM/vulnerability scans, workload identity, registry policy và runtime monitoring.

## 13. Kiểm thử chính sách trong CI và admission

### 13.1. Static review

Một pipeline kiểm tra manifest hoặc Helm/Kustomize output nên tìm:

- Container Linux có `allowPrivilegeEscalation: false`.
- Từng app/init/ephemeral container có `capabilities.drop: ["ALL"]`.
- Không có capability add ngoài allowlist; xem ngoại lệ `NET_BIND_SERVICE`.
- Không đặt `privileged: true` hoặc `CAP_SYS_ADMIN`.
- Có `runAsNonRoot: true` và seccomp profile phù hợp.
- Các trường securityContext được đặt **đúng cấp**; không ngộ nhận Pod-level capabilities.
- Cấu hình được kiểm tra **sau** Helm template và admission mutation nếu muốn biết trạng thái thực.

Kiểm tra static có thể dùng Policy-as-Code (Kyverno, OPA/Gatekeeper, Conftest hoặc công cụ phù hợp) với **schema và phiên bản** đang triển khai. Không dùng regex đơn giản làm nguồn sự thật duy nhất cho YAML đã merge/patch nhiều lớp.

### 13.2. Admission test

Trên cluster test có namespace Restricted:

```bash
kubectl apply --dry-run=server -f cap-locked.yaml
kubectl apply --dry-run=server -f cap-negative.yaml
```

**Kỳ vọng:** manifest baseline được chấp nhận; manifest bật escalation bị từ chối. Nếu kết quả khác, xem PodSecurity label, API version, exception, config default và các admission policy khác.

### 13.3. Runtime check

Sau khi Pod chạy, quan sát `/proc/1/status`, UID và đối chiếu Pod spec được server trả về. Test cả tác vụ nghiệp vụ (health/readiness, file IO cần thiết, network connectivity) để chắc ứng dụng còn hoạt động. Không đánh đổi bằng việc tự cấp quyền rộng khi gặp một lỗi đơn lẻ.

### 13.4. Mức độ bao phủ

Đưa cả CronJob, Job, StatefulSet, DaemonSet, pod được operator tạo và init/sidecar vào inventory. Nếu có ngoại lệ cho system agent thật sự cần quyền cao, cô lập theo namespace/node/pool và đánh giá riêng, không áp dụng ngoại lệ cho tất cả workloads.

## 14. Liên hệ với seccomp, AppArmor/SELinux và user namespaces

Các cơ chế này giải quyết **những lớp khác nhau** của cùng một rủi ro:

| Cơ chế | Kiểm soát chính | Ví dụ |
| --- | --- | --- |
| Linux capabilities | Quyền đặc biệt mà kernel kiểm tra | Bỏ `NET_RAW`, `SYS_ADMIN` |
| `no_new_privs` | Không nhận thêm đặc quyền qua `execve()` | Không lợi dụng setuid/file capability để lên quyền |
| Seccomp | Giới hạn syscall theo profile | Chặn nhóm syscall nguy hiểm theo profile |
| AppArmor / SELinux | Chính sách truy cập file, process, socket và hành vi khác | Cô lập phạm vi tài nguyên process |
| User namespaces | Ánh xạ UID/GID container với host | Container root có thể không tương đương host root |
| Root filesystem read-only | Hạn chế ghi lên filesystem image | Không ghi vào `/etc` hoặc `/usr` trong runtime |
| NetworkPolicy | Kiểm soát kết nối mạng theo CNI/policy | Hạn chế egress tới dịch vụ cần thiết |
| Kubernetes RBAC | Quyền gọi API server | Không cho workload tùy ý đọc Secrets hoặc tạo Pods |

**Không cộng cơ học:** Có `seccompProfile: RuntimeDefault` không có nghĩa có thể giữ `CAP_SYS_ADMIN`; có user namespace không có nghĩa mount host socket là an toàn; drop all không có nghĩa ứng dụng không thể truy cập Internet hoặc đọc file secret vốn đã mount vào Pod.

### 14.1. Kernel và runtime version ảnh hưởng ra sao?

Capabilities mới có thể xuất hiện ở kernel mới, profile mặc định của container runtime có thể thay đổi và các cơ chế hỗ trợ user namespace khác nhau. Do đó chính sách phải vừa **ổn định về ý định** (drop all, thêm allowlist nhỏ), vừa **có bài test runtime thực tế** trên các nhóm node/CRI được sử dụng.

## 15. Bảng chẩn đoán lỗi sau khi giảm quyền

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý theo thứ tự an toàn |
| --- | --- | --- |
| Không bind cổng thấp | Thiếu quyền cổng đặc quyền hoặc cấu hình sysctl | Chuyển sang cổng 8080; chỉ khi bắt buộc mới xem `NET_BIND_SERVICE` |
| `Permission denied` khi ghi file | UID/GID, file mode, read-only rootfs hoặc volume permission | Sửa ownership từ image/volume, thêm volume writable tối thiểu |
| App phụ thuộc `chown` runtime | Quyền CHOWN bị drop; thiết kế image chưa chuẩn | Thiết lập owner khi build hoặc storage; tránh cấp CHOWN cho app |
| Tool network chẩn đoán không chạy | Có thể cần raw socket/capability hoặc syscall bị chặn | Thay bằng kiểm tra HTTP/TCP/DNS có quyền thấp hơn |
| `Operation not permitted` khi thao tác kernel | Capability thiếu, seccomp/LSM deny hoặc namespace không cho phép | Xem syscall/audit, thiết kế lại tác vụ, không cấp `SYS_ADMIN` ngay |
| Pod bị Admission từ chối | `allowPrivilegeEscalation` chưa false, thiếu drop ALL, non-root hoặc seccomp | Đọc nguyên văn lý do admission, sửa đúng container và policy |
| Sidecar tạo Pod bị chặn | Sidecar inject có quyền khác app | Sửa template/injector hoặc chọn sidecar ít quyền, không tắt PSS chung |
| `NoNewPrivs: 0` dù YAML ghi false | Pod chạy privileged/CAP_SYS_ADMIN, runtime/OS hoặc mutation khác dự kiến | Kiểm tra config cuối, node, CRI; coi là **không đạt** cho app |
| `CapEff: 0` nhưng vẫn có sự cố | Bug logic/RCE có thể dùng quyền thông thường, secret/egress chưa hạn chế | Bổ sung network/secret controls, scan, patch và runtime monitoring |
| `NET_BIND_SERVICE` đã add nhưng app vẫn không bind | Non-root effective set, port policy, socket collision, SELinux/namespace | Quan sát CapEff, syscall/port, cân nhắc cổng cao |

### 15.1. Không nhầm `EPERM` và `EACCES`

Cùng thông báo “permission denied” có thể đến từ nhiều lớp: Unix DAC, NNP, capability, seccomp, LSM, read-only mount, Kubernetes RBAC hoặc cloud IAM. Muốn sửa đúng cần chỉ rõ **thao tác, syscall/file/API nào bị từ chối**. Việc bật `privileged` không phải một bước debug có thể chấp nhận trong production.

## 16. Các kịch bản thực tế

### Kịch bản A — Container chạy root nhưng drop ALL

Một Deployment khai báo `runAsUser: 0`, `capabilities.drop: ["ALL"]` và `allowPrivilegeEscalation: false`. Reviewer nhận xét rằng đã đạt nguyên tắc “non-root”.

**Đánh giá:** Sai. Process vẫn có UID 0 dù quyền capability đã giảm. Cần kiểm tra khả năng chuyển ứng dụng sang non-root, ownership image/volume và policy PSS Restricted.

### Kịch bản B — Giữ `NET_RAW` chỉ để ping health check

App có readiness HTTP nhưng Dockerfile chứa script ping host. Đội phát triển đề xuất `capabilities.add: ["NET_RAW"]`.

**Đánh giá:** Khảo sát cách health check: TCP connect, DNS query, HTTP status hoặc metrics phù hợp hơn. Chỉ giữ quyền thực sự cần và có test chứng minh; không coi việc ping hoạt động là tiêu chí bảo mật.

### Kịch bản C — `allowPrivilegeEscalation: false` cùng `privileged: true`

Một DaemonSet yêu cầu privileged và đồng thời ghi false ở trường escalation. Reviewer tin rằng NNP đã khóa nguy cơ.

**Đánh giá:** Không thể coi thiết lập này là hợp lệ tương đương baseline. Privileged và CAP_SYS_ADMIN có ngữ nghĩa đặc biệt; phải xem lại thiết kế và quan sát runtime. DaemonSet hệ thống có thể cần ngoại lệ riêng nhưng phải cô lập và có kiểm soát.

### Kịch bản D — Thiếu capability sau khi chuyển sang non-root

Ứng dụng từng listen port 80 khi chạy root, nay chạy UID 10001 và báo lỗi bind. Đội phát triển đề xuất quay lại UID 0.

**Đánh giá:** Thử đổi app listen `8080` và chuyển port bằng Service/Ingress. Nếu có ràng buộc bắt buộc, kiểm tra sysctl và ngoại lệ `NET_BIND_SERVICE` có thể hỗ trợ; không mặc định quay lại root.

### Kịch bản E — Main container an toàn, sidecar được inject nguy hiểm

Template Deployment đặt drop ALL và NNP cho app, nhưng admission injector thêm sidecar có `CAP_SYS_ADMIN`.

**Đánh giá:** Trạng thái Pod cuối phải được kiểm tra sau mutation. Áp dụng policy trên **mọi container**, gồm init/sidecar, với ngoại lệ được review rõ ràng.

### Kịch bản F — File setuid trong image

Một image chứa utility setuid do base image cung cấp dù app không dùng. Workload chỉ thiết lập non-root, không bật NNP.

**Đánh giá:** Có thể còn đường nâng quyền qua `execve()` nếu các điều kiện kernel cho phép. Bật NNP, drop capabilities, giảm binary và kiểm tra image; không tự kết luận mọi file setuid đều khai thác được.

## 17. Runtime monitoring và ứng phó sự cố

Giảm quyền không loại bỏ nhu cầu quan sát. Các tín hiệu nên kiểm tra:

- Pod hoặc container mới được tạo với `privileged: true`, `allowPrivilegeEscalation: true` hoặc `CAP_SYS_ADMIN`, `CAP_NET_RAW` ngoài allowlist.
- Workload có capability set thực tế khác cấu hình kỳ vọng, hoặc `NoNewPrivs: 0` sau một đợt rollout.
- Process bất thường cố gọi thao tác mount, namespace, raw socket, ptrace hoặc ghi vào đường dẫn hệ thống; ý nghĩa tùy runtime/audit sensor.
- Thay đổi bất thường trong Pod spec, admission exceptions, ServiceAccount RBAC hoặc quyền registry.
- Lỗi runtime `EPERM`/seccomp/LSM tăng đột biến sau khi áp policy mới.

**Đường xử lý sự cố minh họa:**

1. Xác định image digest, Pod UID, namespace, node, thời điểm và securityContext thực tế.
2. Đối chiếu thay đổi deployment, admission mutation, CI build và các quyền đặc biệt được thêm.
3. Nếu có dấu hiệu chiếm quyền, cô lập workload và giảm egress theo runbook; bảo vệ chứng cứ, không tự xóa log.
4. Thu hồi/xoay vòng token và secret mà process có thể đọc; capability drop không bảo đảm secret còn an toàn sau RCE.
5. Thay image/rollout cấu hình an toàn, kiểm tra runtime Cap sets và NNP.
6. Bổ sung test regression/policy để tránh lặp lại ngoại lệ không được duyệt.

**Không khẳng định “tấn công thất bại” chỉ vì gặp EPERM một lần**; kẻ tấn công có thể còn nhiều thao tác bằng quyền thông thường. Kết hợp hành vi runtime, network, identity, image provenance và audit.

## 18. Checklist đưa ứng dụng vào production

### Phạm vi và cấu hình

- [ ] Workload Linux không yêu cầu kernel capability đặc biệt; lý do ngoại lệ được ghi chép.
- [ ] Tất cả container (app, init, sidecar) có `capabilities.drop: ["ALL"]`.
- [ ] `capabilities.add` rỗng theo mặc định; ngoại lệ `NET_BIND_SERVICE` có owner và test, không thêm `SYS_ADMIN` tùy tiện.
- [ ] `allowPrivilegeEscalation: false` đặt ở đúng securityContext **của từng container**.
- [ ] `privileged: false`; không mount host runtime socket hoặc host filesystem nhạy cảm.
- [ ] `runAsNonRoot: true`, UID/GID cụ thể và filesystem ownership phù hợp.
- [ ] Có seccomp profile, kiểm soát AppArmor/SELinux nếu môi trường hỗ trợ.
- [ ] Root filesystem read-only nếu ứng dụng tương thích; chỗ ghi được cấp volume riêng.
- [ ] Không tự mount ServiceAccount token nếu app không cần Kubernetes API.
- [ ] Các workload hệ thống cần ngoại lệ được tách namespace/node/risk review.

### Thử nghiệm và thực thi

- [ ] CI kiểm tra manifest/rendered chart, init/sidecar và quyền added.
- [ ] Namespace production có admission enforcement rõ ràng, không chỉ warning.
- [ ] Đã thử negative test cho `allowPrivilegeEscalation: true` và `privileged`.
- [ ] Đã đọc `/proc/1/status` để xác minh `CapPrm/CapEff/CapBnd` và `NoNewPrivs`.
- [ ] Đã xác minh app khởi động, health check, network, file IO và tác vụ nền dưới quyền mới.
- [ ] Test thực hiện trên node/container runtime đại diện cho production.
- [ ] Không bật `privileged` hoặc quyền nguy hiểm để xử lý lỗi không rõ nguồn.
- [ ] Image được pin digest, quét, ký/xác minh provenance theo chính sách cung ứng.

### Vận hành

- [ ] Ngoại lệ có phạm vi nhỏ, lý do, người phê duyệt và thời hạn đánh giá lại.
- [ ] Có cảnh báo khi workload xuất hiện capability hoặc NNP lệch baseline.
- [ ] Có quy trình khắc phục khi admission bị bypass, container bị mutate hoặc process có quyền bất thường.
- [ ] Có kế hoạch rollback cấu hình *có kiểm soát*, không tắt bảo vệ toàn namespace để rollback.
- [ ] Có kiểm toán quyền ServiceAccount, secret mounts, egress và node security bên cạnh capability policy.

## 19. Câu hỏi tự kiểm tra

1. Tại sao `runAsUser: 10001` một mình không bảo đảm container có quyền tối thiểu?
2. `CapEff` và `CapBnd` khác nhau như thế nào khi đánh giá process có thể nhận thêm quyền?
3. `allowPrivilegeEscalation: false` thường ánh xạ sang cơ chế kernel nào trên Linux?
4. Nếu app đã giữ `CAP_SYS_ADMIN`, NNP có tự xóa capability đó không?
5. Khi muốn cho web app nhận traffic bên ngoài ở port 80, có nhất thiết container phải bind port 80 không?
6. Vì sao thêm `NET_BIND_SERVICE` vào bounding set không đủ kết luận non-root process có quyền bind low port?
7. Trong Kubernetes, khai báo `capabilities.drop` ở Pod-level `spec.securityContext` có đúng schema không?
8. Khi app lỗi `EPERM` sau khi drop ALL, nên kiểm tra gì trước khi thêm một capability?
9. Vì sao Pod Security Restricted không đồng nghĩa image không chứa lỗ hổng?
10. Vì sao chỉ nhìn manifest trước admission có thể bỏ sót sidecar bị cấp quyền nguy hiểm?

**Gợi ý:** (1) còn capabilities, file, secret/namespace/API và syscall; (2) quyền effective hiện dùng so với giới hạn quyền có thể nhận; (3) `no_new_privs`; (4) không; (5) không, dùng Service/Ingress chuyển tới 8080; (6) còn UID/runtime/exec/kernel; (7) không, phải ở container securityContext; (8) syscall, DAC, seccomp, LSM, volume và thay thiết kế; (9) đây là lớp cấu hình runtime, không thay quét/patch; (10) mutation thêm container sau khi review bản gốc.

## 20. Tài liệu đối chiếu khi triển khai

- [Kubernetes: Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — ý nghĩa securityContext, capabilities, allowPrivilegeEscalation, NNP, seccomp.
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — yêu cầu Baseline/Restricted và danh sách capability được phép.
- [Kubernetes: Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — enforce, audit, warn và namespace labels.
- [Linux man-pages: capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) — capability sets và các quyền Linux.
- [Linux kernel: no_new_privs](https://www.kernel.org/doc/html/latest/userspace-api/no_new_privs.html) — nguyên tắc không nâng quyền qua exec.
- [Docker: docker container run](https://docs.docker.com/reference/cli/docker/container/run/) — `--cap-add`, `--cap-drop`, `--security-opt` và `--user`.

Phiên bản Kubernetes, CRI, Docker và Linux kernel thay đổi cách triển khai chi tiết. Khi đưa policy vào môi trường thật, đối chiếu tài liệu của **phiên bản đang chạy** và kết quả runtime trên node tương ứng.

## 21. Ghi nhớ

**Đặt quyền tối thiểu tại runtime là một lớp bảo vệ thiết yếu sau khi image đã được build và xác minh.** Hãy bắt đầu từ **non-root + `capabilities.drop: ["ALL"]` + `allowPrivilegeEscalation: false`**, dùng seccomp và filesystem permission phù hợp. Đừng dùng `privileged` hoặc `CAP_SYS_ADMIN` để “chữa” những lỗi có thể giải quyết bằng cổng cao hơn, ownership đúng hay volume thích hợp. Đánh giá trên cả Pod spec **sau admission** và trạng thái process thật (`Cap*`, `NoNewPrivs`), duy trì negative test và quản lý ngoại lệ chặt chẽ. Khi kết hợp với bảo mật image, secrets, registry, Kubernetes policy và runtime monitoring, các thiết lập này giảm phạm vi thiệt hại nếu một container bị khai thác.
