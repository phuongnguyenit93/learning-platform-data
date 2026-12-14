# Quyền sở hữu cùng quyền truy cập dữ liệu gắn vào container

> **Chương:** Lưu trữ an toàn  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Bảo mật container bao gồm image, CVE/SBOM, registry, secrets, quyền Linux, chính sách Pod/Kubernetes và giám sát runtime. Khi container được gắn thư mục hoặc volume chứa dữ liệu, **quyền thực sự của tiến trình đối với dữ liệu** không chỉ phụ thuộc vào Dockerfile hay image digest. Nó còn phụ thuộc UID/GID, quyền trên filesystem, cơ chế mount, storage driver, RBAC/IAM và cách một volume được chia sẻ.

## Mục tiêu học tập

Sau khi hoàn thành bài này, người học có thể:

1. Giải thích Linux **UID/GID**, owner/group/other, quyền file và thư mục, ACL, `umask`, setgid và vì sao tên user giống nhau ở hai container không đủ để bảo đảm quyền giống nhau.
2. Phân biệt **image root filesystem**, Docker bind mount, named volume, `tmpfs`, Kubernetes `emptyDir`, PVC, ConfigMap/Secret projected volume và cơ chế `readOnly` ở từng mount.
3. Thiết kế quyền tối thiểu cho container **non-root** khi truy cập dữ liệu gắn từ host hoặc storage; tránh `chmod 777`, hostPath, privileged container và các initContainer sửa quyền quá rộng.
4. Cấu hình đúng `runAsUser`, `runAsGroup`, `fsGroup`, `supplementalGroups`, `volumeMounts.readOnly`; nêu giới hạn với CSI/NFS và access modes của PVC.
5. Thực hành trên **Docker sandbox** và **Kubernetes namespace sandbox**: xác minh được phép ghi khi chủ sở hữu phù hợp, thất bại khi khác UID/GID và thất bại khi mount ở chế độ chỉ đọc.
6. Lập ma trận truy cập, quan sát lỗi `EACCES`/`EROFS`, kiểm tài nguyên đang chạy và xử lý sự cố rò rỉ/chỉnh sửa dữ liệu qua volume.

**Quy ước:** Các đường dẫn `/srv/app/data`, `/work` và image `busybox:1.36` chỉ dùng minh họa. Lab không dùng database/secret thật và **không thao tác trên production**. Các chỉ số UID/GID giả định như `10001`, `20001` là số minh họa, không phải quy tắc phân bổ bắt buộc của Kubernetes.

## 1. Tại sao mount dữ liệu là một ranh giới bảo mật?

Một container chạy bằng image đã quét và xác minh chữ ký vẫn có thể được gắn một volume lưu:

- Hồ sơ khách hàng, dữ liệu thanh toán, tài liệu tải lên hoặc file cơ sở dữ liệu.
- Cache, file tạm, UNIX socket, thư mục logs.
- Chứng thư TLS, cấu hình dịch vụ hoặc Secret Kubernetes.
- Directory dùng chung cho nhiều container/Pod, hoặc thư mục trên host.

Nếu tiến trình có quyền ghi rộng hơn nhu cầu, lỗ hổng RCE trong một container có thể dẫn tới sửa dữ liệu, xóa dữ liệu, đặt file độc hại vào nơi container khác sẽ đọc, hoặc gây từ chối dịch vụ bằng cách lấp đầy volume. Nếu mount từ host có quyền quá rộng, tác động có thể vượt khỏi container và làm ảnh hưởng node.

~~~mermaid
flowchart LR
    A["Lỗ hổng / credential bị lộ<br/>trong container A"] --> P["UID/GID + capabilities<br/>của tiến trình"]
    P --> V{"Mount path nào<br/>truy cập được?"}
    V -->|"RW"| D["PVC / bind mount<br/>dữ liệu chia sẻ"]
    V -->|"RO"| R["Config/Secret<br/>chỉ đọc trong mount"]
    D --> B["Container B dùng chung dữ liệu"]
    D --> H["Host hoặc backend storage"]
    R -.->|"Vẫn có thể đọc / rò rỉ"| E["Exfiltration"]
~~~

**Nguyên tắc:** Không chỉ hỏi “container có thể mount volume không?”, mà phải hỏi **ai** trong container được đọc/ghi/xóa **đường dẫn nào**, volume đó nối đến dữ liệu ở đâu và **các workload khác** có thể tiếp tục sửa dữ liệu đó không.

### 1.1. Bốn lớp kiểm soát khác nhau

| Lớp | Đối tượng quản lý | Ví dụ |
| --- | --- | --- |
| **Linux identity và filesystem** | UID/GID, mode, ACL, mount flags, SELinux/AppArmor | `10001:20001`, `0640`, `0750`, mount `ro` |
| **Container runtime** | Process user, bind/named volumes, user namespaces, rootfs mount | `docker run --user`, `--mount ...readonly` |
| **Kubernetes/storage** | Pod securityContext, volumeMount, PVC/PV, CSI, StorageClass | `fsGroup`, `readOnly`, `ReadWriteOncePod` |
| **Quản trị dữ liệu** | IAM/RBAC, encryption, backup, audit, retention, ứng phó sự cố | Quyền tạo Pod, StorageClass/CSI, snapshot và restore |

Một lớp **không thay thế** cho tất cả lớp còn lại. PVC `ReadWriteOnce` không đồng nghĩa chỉ một process có quyền ghi; `readOnlyRootFilesystem: true` không làm volume writable trở thành chỉ đọc; mode POSIX cho phép không có nghĩa SELinux cũng cho phép.

## 2. UID/GID và quyền file của Linux: hiểu theo số, không theo tên

### 2.1. Ai là chủ sở hữu?

Linux xác định owner/group bằng các **ID số**. User name như `app`, `www-data` hoặc `postgres` là phép ánh xạ tiện cho người đọc trong `/etc/passwd`/`/etc/group`; hai image có thể đặt **cùng tên cho UID khác nhau** hoặc **khác tên cho cùng UID**.

Ví dụ:

~~~text
HOST:      /srv/app/data/report.json   UID=10001 GID=20001  mode=0640
CONTAINER A: process 'app'             UID=10001 GID=20001
CONTAINER B: process 'worker'          UID=10002 GID=20001
CONTAINER C: process 'app'             UID=30001 GID=30001
~~~

Với cách map UID/GID 1:1 ở môi trường Linux thông thường:

- Container A là **owner** nên có quyền đọc/ghi file `0640`.
- Container B chỉ có **group-read**, **không** có group-write với `0640`; nó cũng cần quyền đi qua (execute/search) ở mọi thư mục cha.
- Container C không tự có quyền chỉ vì tên user là `app`.

Khi bật **user namespace remapping** hoặc Docker rootless mode, UID/GID trong container có thể được ánh xạ thành ID khác trên host. Do đó cần đối chiếu ánh xạ thực tế, không suy “UID 10001 trong container = UID 10001 trên host” cho mọi engine.

### 2.2. Cách đọc mode

~~~text
-rw-r-----   1 10001 20001  ... report.json    (0640)
drwxr-x---   2 10001 20001  ... /srv/app/data  (0750)
       │└── other: ---
       └── owner/group: rw- / r--
~~~

| Bit | File | Directory |
| --- | --- | --- |
| `r` | Đọc nội dung file | Liệt kê các tên trong thư mục |
| `w` | Sửa nội dung file khi đủ điều kiện | Tạo/xóa/đổi tên entry trong thư mục nếu đủ quyền truy cập |
| `x` | Thực thi file (theo điều kiện của hệ thống) | Đi xuyên qua/search directory để truy cập entry |

**Khác biệt quan trọng:** Quyền **xóa/đổi tên file** thông thường phụ thuộc vào **directory chứa file** (quyền write + execute và sticky bit, nếu có), không chỉ mode của chính file. Vì thế một process có thể không sửa nội dung file nhưng vẫn xóa được nó nếu directory cho phép.

Thư mục `0700` chỉ owner vào được; `0750` cho nhóm đọc và đi qua nhưng không ghi; `0777` mở quyền rộng và thường không phù hợp cho dữ liệu nhạy cảm.

### 2.3. `umask`, setgid, ACL và sticky bit

- **`umask`:** điều chỉnh quyền mặc định khi file/thư mục mới được tạo. Ví dụ umask `0027` thường tạo file `0640` (nếu app yêu cầu `0666`) và thư mục `0750` (nếu app yêu cầu `0777`).
- **Setgid trên directory (`2xxx`):** có thể giúp file/thư mục mới kế thừa group của directory chung trên filesystem hỗ trợ; không tự cho phép group-write nếu mode/ACL/umask không phù hợp.
- **POSIX ACL:** có thể cấp quyền cụ thể cho user/group bên cạnh mode truyền thống; đọc `getfacl` nếu filesystem hỗ trợ. ACL mặc định trên directory có thể ảnh hưởng file mới.
- **Sticky bit trên directory (ví dụ `1777`):** hạn quyền xóa/đổi tên file của user khác trong thư mục ghi chung, nhưng không biến thư mục thành nơi phù hợp để lưu secrets.

### 2.4. Effective identity và các nhóm bổ sung

Khi kiểm tra runtime, `id` và `/proc/self/status` cho biết UID/GID và supplementary groups của tiến trình. Quyền group có thể đến từ `runAsGroup`/`fsGroup`/`supplementalGroups` hoặc từ group membership của image theo hành vi runtime; không chỉ đọc tên `USER` trong Dockerfile.

**Đừng dùng `chmod -R 777` như cách khắc phục mặc định.** Nó làm tăng bề mặt sửa dữ liệu cho mọi tài khoản có thể đi tới volume và không sửa được lỗi mount `ro`, SELinux denial hoặc CSI driver.

## 3. Docker: bind mount, named volume và tmpfs khác nhau thế nào?

### 3.1. Bind mount: chia sẻ đúng đường dẫn host

Ví dụ:

~~~bash
docker run --rm \
  --user 10001:20001 \
  --mount type=bind,src=/srv/app/data,dst=/data,readonly \
  busybox:1.36 sh -c 'ls -l /data'
~~~

Đây là cấu trúc minh họa: host path `/srv/app/data` phải tồn tại và được cấp quyền. `readonly` làm mount **chỉ đọc từ container này**, nhưng không ngăn process trên host hoặc container khác có mount writable sửa dữ liệu nguồn.

**Rủi ro nổi bật:** gắn nhầm host path nhạy cảm, ví dụ `/`, `/var/run/docker.sock`, thư mục credential cloud/SSH, hay thư mục dữ liệu của ứng dụng khác. Mount writable tới đường host có thể cho tiến trình container sửa dữ liệu host trong phạm vi quyền của nó và cấu hình runtime.

### 3.2. Named volume: Docker quản lý nơi lưu

~~~bash
# Ví dụ cấu trúc, chỉ tạo volume trong môi trường thử nghiệm được phép:
docker volume create demo-app-data

docker run --rm \
  --mount type=volume,src=demo-app-data,dst=/data \
  busybox:1.36 sh -c 'ls -ld /data'
~~~

Named volume giúp Docker quản lý vòng đời/đường lưu dữ liệu (hoặc driver cung cấp backend khác), nhưng **không tự mã hóa hay kiểm soát quyền mạnh hơn** bind mount. Owner/group/mode của dữ liệu vẫn quan trọng, và chính sách quản trị Docker daemon/volume driver quyết định ai có thể mount cùng volume.

### 3.3. Tmpfs: lưu tạm trong RAM

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,mode=1777,size=16m \
  --user 10001:10001 \
  busybox:1.36 sh -c 'echo temporary >/tmp/test.txt'
~~~

`tmpfs` không phải lưu trữ dữ liệu bền vững; dữ liệu mất khi container/Pod bị xóa theo loại volume. Không đặt dữ liệu nghiệp vụ, khóa ký hoặc database WAL vào RAM tạm không có backup. Hạn dung lượng để tránh DoS.

### 3.4. Root filesystem read-only và volume read-only là hai cờ khác nhau

| Cờ | Vùng ảnh hưởng | Điều không tự làm |
| --- | --- | --- |
| Docker `--read-only` | Root filesystem của container | Không khóa các mount writable riêng |
| Bind/volume `readonly` hoặc `:ro` | Chính mount đó trong container | Không bảo vệ dữ liệu nguồn khỏi writer ở nơi khác |
| Docker Compose `read_only: true` | Root filesystem của service | Không cấm mọi write tới `volumes` có RW |
| Compose `volumes: ["./config:/config:ro"]` | Mount chỉ đọc | Không ngăn host owner sửa file sau khi container khởi động |

### 3.5. SELinux, user namespaces và Docker Desktop

- **SELinux** có nhãn bảo mật (MAC) bên cạnh POSIX mode/ACL. Trên Docker hỗ trợ SELinux, tùy chọn bind mount `:z`/`:Z` có thể relabel host path để chia sẻ/riêng tư; **không chạy relabel trên thư mục hệ thống hoặc dữ liệu chung chưa phê duyệt** vì có thể phá quyền truy cập của dịch vụ khác.
- **AppArmor** và seccomp là lớp kiểm soát bổ sung, không thay chủ sở hữu file.
- **Rootless/userns-remap** có ánh xạ UID/GID riêng; cách xử lý bind mount và ownership có thể khác với rootful Docker Linux.
- **Docker Desktop** chạy qua VM/file-sharing layer nên UID/GID nhìn thấy trong container có thể không phản ánh chính xác chủ sở hữu thực của file trên Windows/macOS. Lab POSIX chuẩn đáng tin nhất trên host Linux native; ghi nhận khác biệt nếu dùng Desktop.

## 4. Kubernetes: ai quyết định quyền truy cập một volume?

### 4.1. Cấu hình identity ở Pod và container

| Trường | Cấp cấu hình | Tác dụng |
| --- | --- | --- |
| `runAsUser` | Pod hoặc container securityContext | UID tiến trình (container override Pod nếu được đặt) |
| `runAsGroup` | Pod hoặc container securityContext | Primary GID của tiến trình |
| `runAsNonRoot` | Pod hoặc container securityContext | Yêu cầu không chạy root theo điều kiện kiểm tra runtime |
| `fsGroup` | **Pod** securityContext | Nhóm bổ sung và yêu cầu xử lý quyền volume với loại volume/driver hỗ trợ |
| `supplementalGroups` | **Pod** securityContext | Bổ sung các GID cần để truy cập tài nguyên được kiểm soát |
| `fsGroupChangePolicy` | **Pod** securityContext | Kiểm soát thời điểm kubelet thay đổi quyền với volume áp dụng; không dùng được cho mọi loại |
| `volumeMounts[].readOnly` | **Từng container** | Chỉ đọc tại mount đó trong container |
| `readOnlyRootFilesystem` | **Từng container** securityContext | Chỉ đọc rootfs, không tự khóa mọi volume mount |

Ví dụ:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /work
          readOnly: false
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
~~~

Đoạn YAML là trích từ PodSpec, không phải manifest hoàn chỉnh. `fsGroup: 20001` **không có nghĩa** mọi file trên mọi CSI/NFS/PVC được tự động chown thành group này. Hành vi phụ thuộc loại volume, plugin và hỗ trợ từ CSI driver.

### 4.2. Vì sao fsGroup không phải “chìa khóa vạn năng”?

Kubernetes có thể áp dụng group ownership/quyền cần thiết cho các volume hỗ trợ. `fsGroupChangePolicy: OnRootMismatch` có thể tránh quét/chỉnh quyền nếu root directory đã đáp ứng điều kiện; `Always` yêu cầu kiểm/chỉnh theo chính sách, nhưng thao tác đệ quy trên volume lớn có thể kéo dài thời gian mount. Không phải mọi volume đều tuân cơ chế đó.

Với CSI, driver có thể khai báo `fsGroupPolicy` hoặc thực hiện quyền mount thay kubelet. Một số CSI driver dùng quyền mount được ủy quyền, nên `fsGroupChangePolicy` của Pod có thể không điều khiển bước chown như tưởng tượng. Với NFS có `root_squash`, thao tác root từ node/container có thể không sửa owner theo mong muốn.

**Cách đúng:** Đọc tài liệu storage driver đang dùng, kiểm effective UID/GID trong Pod, `stat` của mount, thử read/write trên sandbox, và lưu kết quả. Nếu không phù hợp, điều chỉnh cấu hình backend/volume provisioning có kiểm soát; không mặc định dùng initContainer root chạy `chown -R` mọi lần start.

### 4.3. Volume accessModes không tương đương file permissions

| PVC accessMode | Ý nghĩa chính | Ngộ nhận cần tránh |
| --- | --- | --- |
| `ReadWriteOnce (RWO)` | Volume mount read-write bởi **một node** tại một thời điểm theo cơ chế backend | Không phải “một Pod duy nhất”: nhiều Pod trên cùng node có thể cùng dùng |
| `ReadOnlyMany (ROX)` | Volume được mount read-only bởi nhiều node nếu backend hỗ trợ | Không thay thế kiểm tra dữ liệu và IAM/ACL |
| `ReadWriteMany (RWX)` | Volume được mount read-write bởi nhiều node nếu backend hỗ trợ | Không tự ngăn Pod A ghi vào dữ liệu của Pod B |
| `ReadWriteOncePod (RWOP)` | Hạn volume mount read-write ở **một Pod trong cluster** với driver/phiên bản hỗ trợ | Không mặc định là mã hóa hoặc kiểm soát người dùng bên trong Pod |

AccessMode được dùng cho ràng buộc gắn/mount ở cấp Kubernetes/storage; nó **không** là policy file-level. Một PVC RWX dùng chung có thể cần thêm POSIX ACL, nhóm GID riêng, ứng dụng phân vùng dữ liệu hoặc storage hỗ trợ quota/ACL mạnh.

### 4.4. ConfigMap/Secret/projected volume và hostPath

- ConfigMap/Secret/projected volume thường được mount **read-only** để ứng dụng đọc dữ liệu; vẫn cần hạn RBAC đọc Secret, tránh in nội dung Secret trong `kubectl describe`, logs hoặc debug.
- `volumeMounts.readOnly: true` khóa thao tác ghi từ container tại mount; **không ngăn** controller/kubelet cập nhật nội dung projected volume theo cơ chế của Kubernetes, hay writer khác sửa backend.
- Khi mount ConfigMap/Secret bằng `subPath`, ứng dụng có thể không nhận cập nhật tự động theo cách mount thông thường. Cần kế hoạch reload/rotation phù hợp.
- `hostPath` gắn file/thư mục node vào Pod, có thể làm mất cô lập; tránh với workload thông thường. Nếu đặc biệt cần hostPath, phải chỉ rõ path, `type`, read-only, PodSecurity/admission và quyền host, không cấp mount tới `/` hoặc container runtime socket.

## 5. Quyền truy cập đúng phải tính cả nhiều container và nhiều writer

### 5.1. Read-only là thuộc tính của mount, không phải lời hứa toàn hệ thống

Nếu Pod A mount PVC `/data` với `readOnly: true`, Pod A không ghi được qua mount đó. Nhưng nếu Pod B có quyền mount RW cùng backend, Pod B vẫn có thể thay bytes mà Pod A sẽ đọc. Một image không thay đổi nhưng **data được mount có thể thay đổi** trong khi tiến trình chạy.

Điều này đặc biệt quan trọng với:

- Shared library/config do một sidecar cập nhật.
- Thư mục uploads nơi nhiều service xử lý file.
- Volume chứa script, template hoặc plugin được ứng dụng thực thi/parse.
- Shared logs hoặc socket mà container khác có thể tác động.

**Thực hành tốt:** Tách data và executable, không cho writer ít tin cậy tạo file ở nơi ứng dụng có quyền cao sẽ thực thi; xác thực format/ownership của dữ liệu và cân nhắc chữ ký/hash cho content quan trọng.

### 5.2. Directory ownership có thể quan trọng hơn mode của file

Ví dụ giả định thư mục `/data/shared` có mode `0770` group `20001`. Nếu hai container thuộc group này, cả hai có thể xóa/đổi tên các file ở đó theo quyền directory, kể cả file có mode `0440`. Sticky bit có thể giới hạn một số thao tác xóa/rename, nhưng không thay thế phân quyền thư mục riêng.

**Gợi ý thiết kế:** Mỗi service/tenant có directory riêng `0750`/`0700` hoặc ACL rõ ràng; chỉ cấp group-write trong thư mục trao đổi được review. Dùng `umask 0027` và các nhóm số ổn định; thử create/read/update/delete theo vai trò.

### 5.3. Quyền Linux root và các ngoại lệ

UID 0 và capabilities như `CAP_DAC_OVERRIDE` có thể vượt một số kiểm soát DAC. User namespace remapping, rootless, SELinux/AppArmor, mount read-only, seccomp và quyền backend có thể thay đổi kết quả; **đừng dựa vào mode 0600 để bảo vệ dữ liệu khỏi container privileged hoặc host admin**.

Để giảm tác động sau compromise: chạy non-root, `allowPrivilegeEscalation: false`, drop capabilities, seccomp RuntimeDefault, rootfs read-only và chỉ mount volume cần thiết.

## 6. Thiết kế ma trận quyền trước khi triển khai

| Tài nguyên | Ai cần đọc? | Ai cần ghi? | Hình thức đề xuất | Kiểm chứng |
| --- | --- | --- | --- | --- |
| Cấu hình tĩnh | API/worker | Release pipeline ngoài runtime | ConfigMap hoặc image RO | Write trong Pod phải fail |
| Chứng thư/Secret | Tiến trình được cấp quyền | Secret manager/controller được phê duyệt | Projected volume RO + Secret RBAC | Pod khác không mount/đọc được |
| File tạm | Một process | Chính process đó | `emptyDir`/tmpfs có quota, `0700` nếu có thể | Đúng UID được ghi, process khác bị hạn |
| Cache tái tạo | Worker chỉ định | Worker chỉ định | Volume riêng/quota + cleanup | Không chiếm dung lượng vô hạn |
| Dữ liệu nghiệp vụ | App có nghiệp vụ | App ghi có kiểm soát | PVC/CSI có backup, encryption, ACL | Test read/write + restore |
| File export cho downstream | Consumer | Producer | Folder exchange, group/ACL và kiểm nội dung | Consumer read, ghi ngược bị chặn |
| Dữ liệu host | Workload đặc biệt đã duyệt | Thường không cho container ghi | Tránh hostPath, RO khi bất khả kháng | Kiểm host access, Pod Security |

Ma trận phải bao gồm **read, create, update, rename, delete, list directory** và quyền xuất dữ liệu qua API, không chỉ nhị phân `read/write`. Một user có thể không sửa file cũ nhưng vẫn tạo file mới độc hại trong directory ghi được.

## 7. Chuỗi kiểm tra quyền truy cập: từ PodSpec tới filesystem thực

~~~mermaid
flowchart TB
    A["Pod / Docker config"] --> B["Process UID/GID<br/>và supplementary groups"]
    B --> C["Volume type + mount flags<br/>rw/ro, path, subPath"]
    C --> D["Filesystem owner/mode<br/>POSIX ACL + umask"]
    D --> E["MAC/driver/backend<br/>SELinux, CSI, NFS, IAM"]
    E --> F{"Test thực tế<br/>read/create/write/delete"}
    F -->|PASS expected| G["Chứng cứ cấu hình<br/>+ audit"]
    F -->|FAIL unexpected| H["Điều tra EACCES/EROFS<br/>mà không chmod 777"]
~~~

### 7.1. Lệnh quan sát trên Linux host/container

~~~bash
# Không in nội dung dữ liệu nhạy cảm; chỉ xem metadata.
id
ls -ldn /data /data/work 2>/dev/null || true
stat -c 'mode=%a owner=%u group=%g path=%n' /data 2>/dev/null || true
grep ' /data ' /proc/self/mountinfo || true
~~~

Trong một image tối giản có thể không có `stat`, `getfacl` hay shell; khi đó dùng debug container **được cấp quyền** hoặc quan sát tại node theo quy trình. `getfacl`/`ls -Z` cần công cụ và filesystem tương ứng. Hạn chế hiển thị tên file hoặc metadata nhạy cảm ra hệ thống công khai.

### 7.2. Phân biệt nhóm lỗi phổ biến

| Lỗi/quan sát | Gợi ý nguyên nhân | Hướng điều tra |
| --- | --- | --- |
| `Permission denied` / `EACCES` | UID/GID, mode, ACL, SELinux, CSI/backend IAM | So process identity, ownership, ACL, mount và audit |
| `Read-only file system` / `EROFS` | Mount `ro` hoặc rootfs chỉ đọc | Xem `mountinfo`, `volumeMounts.readOnly`, Docker `readonly` |
| `No space left on device` / `ENOSPC` | PVC/emptyDir/tmpfs đầy, quota/inode | Xem usage, requests/limits, filesystem quota và cleanup |
| `Operation not permitted` / `EPERM` | Capability, MAC, filesystem operations, backend | Xem audit SELinux/AppArmor, mount flags, identity |
| File tạo được nhưng container khác không đọc | Group/mode/umask, ACL, userns, khác backend | Test quyền truy cập trên cả hai container |
| Pod khởi động lâu vì `fsGroup` | Chỉnh ownership đệ quy trên volume lớn | Xem loại driver, fsGroupChangePolicy, sự kiện mount |
| `chown` thất bại trên NFS | `root_squash` hoặc quyền server/backend | Cấu hình ownership phía server theo quy trình |

**Kỹ năng quan trọng:** Đọc cả cấu hình **và** thực nghiệm với đúng UID/GID của tiến trình. Một Pod ở trạng thái Running chưa chứng minh nó có quyền đúng với toàn bộ luồng đọc/ghi hoặc không thể sửa dữ liệu ngoài scope.

## 8. Lab A — Docker bind mount: owner đúng, owner sai, rồi mount chỉ đọc

**Mục tiêu:** Kiểm chứng ba trạng thái trên **cùng một thư mục thử nghiệm**:

1. Tiến trình chạy bằng UID/GID chủ sở hữu ghi được vào bind mount RW.
2. Tiến trình khác UID/GID không có quyền đọc/ghi theo mode của directory.
3. Tiến trình có UID/GID đúng vẫn không ghi được qua bind mount RO.

**Điều kiện:** Docker Engine dùng **Linux containers trên host Linux native**, Bash, `busybox:1.36` và quyền chạy Docker sandbox. Docker Desktop, rootless hoặc `userns-remap` có thể thay đổi cách quyền host được ánh xạ; **ghi nhận sự khác biệt chứ không tắt bảo vệ host**. Không chạy lab trên đường dẫn dữ liệu thật.

### Bước 1. Tạo thư mục host riêng, kiểm owner

~~~bash
set -euo pipefail

# Tránh chạy bằng root để thử đúng DAC của process không đặc quyền.
test "$(id -u)" -ne 0 || {
  echo "Dùng tài khoản host không phải root cho lab này" >&2
  exit 1
}

LAB_DIR="$(mktemp -d "$HOME/bind-ownership-lab.XXXXXX")"
mkdir -m 0750 "$LAB_DIR/data"
umask 0027
printf '%s\n' "SAMPLE_DATA_ONLY" > "$LAB_DIR/data/report.txt"
chmod 0640 "$LAB_DIR/data/report.txt"

HOST_UID="$(id -u)"
HOST_GID="$(id -g)"

printf 'LAB_DIR=%s\nHOST_UID=%s HOST_GID=%s\n' \
  "$LAB_DIR" "$HOST_UID" "$HOST_GID"
stat -c 'mode=%a uid=%u gid=%g path=%n' \
  "$LAB_DIR/data" "$LAB_DIR/data/report.txt"
~~~

**Kỳ vọng:** Directory `0750` và file `0640` được sở hữu bởi chính tài khoản host vừa tạo. Tạo thư mục bằng `mktemp -d` tránh dùng một đường host phổ thông đã có dữ liệu. Không chép API key, credentials hoặc file nhạy cảm vào thư mục bài tập.

### Bước 2. Process có đúng UID/GID được phép đọc và ghi

~~~bash
docker run --rm \
  --user "$HOST_UID:$HOST_GID" \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount "type=bind,src=$LAB_DIR/data,dst=/data" \
  busybox:1.36 sh -ec '
    id
    test "$(cat /data/report.txt)" = "SAMPLE_DATA_ONLY"
    printf "%s\n" "NEW_DATA" > /data/new.txt
    test "$(cat /data/new.txt)" = "NEW_DATA"
    echo "PASS: matching UID/GID can read and write RW mount"
  '

# Quan sát file mới trên host, không thay chủ sở hữu nó:
stat -c 'mode=%a uid=%u gid=%g path=%n' "$LAB_DIR/data/new.txt"
~~~

**Kỳ vọng:** `PASS` và file `new.txt` xuất hiện trên host; UID/GID của file thường phản ánh identity tiến trình theo ánh xạ Linux đang dùng. Nếu là Docker Desktop/userns-remap, quyền có thể không tương ứng 1:1; phân tích theo engine thay vì chạy `chmod 777` để che lỗi.

### Bước 3. Process khác UID/GID bị chặn bởi quyền directory

~~~bash
# UID/GID giả khác owner; không có group membership của host.
if docker run --rm \
  --user 25001:25001 \
  --cap-drop ALL \
  --mount "type=bind,src=$LAB_DIR/data,dst=/data" \
  busybox:1.36 sh -c 'cat /data/report.txt' \
  >/dev/null 2>&1; then
  echo "FAIL: unrelated UID/GID read private data" >&2
  exit 1
else
  echo "PASS: unrelated UID/GID cannot read directory contents"
fi
~~~

**Kỳ vọng trên Linux native theo điều kiện lab:** `PASS` vì mode `0750` của directory và `0640` của file không cấp quyền cho “other”. Nếu một hệ thống ánh xạ UID 25001 đặc biệt hoặc có ACL mở thêm, phải kiểm `stat/getfacl` và cấu hình user namespace. **Test thất bại do container không khởi động hoặc image không pull được không phải PASS về quyền**; kiểm nguyên nhân và thử lại trên môi trường hợp lệ.

### Bước 4. Ngay cả owner cũng không ghi qua mount RO

~~~bash
docker run --rm \
  --user "$HOST_UID:$HOST_GID" \
  --cap-drop ALL \
  --mount "type=bind,src=$LAB_DIR/data,dst=/data,readonly" \
  busybox:1.36 sh -ec '
    test "$(cat /data/report.txt)" = "SAMPLE_DATA_ONLY"
    if touch /data/should-not-exist 2>/dev/null; then
      echo "FAIL: write allowed on read-only mount" >&2
      exit 1
    fi
    grep " /data " /proc/self/mountinfo || true
    echo "PASS: owner can read but cannot write RO mount"
  '
~~~

**Kỳ vọng:** `PASS`; mount RO chặn ghi ngay cả với owner. Nhớ rằng cùng đường host có thể được một container **khác** mount RW. Vì vậy mount RO là bảo vệ tại **một mount**, không tạo “object storage bất biến”.

### Bước 5. Dọn thư mục đúng phạm vi

Khi hoàn thành, ghi lại đường `LAB_DIR` và kiểm trong đó chỉ có `data/report.txt`, `data/new.txt` do bạn tạo. Sau khi tự xác nhận, có thể xóa **chính xác thư mục lab đó** theo quy trình local. Không dùng `docker system prune`, `chown -R` hoặc `chmod -R` trên host path không thuộc lab.

### Giải thích thêm

- Nếu `docker run --user 10001` nhưng dữ liệu host thuộc UID 1000, tiến trình có thể nhận `Permission denied`; đây không phải lỗi Dockerfile mà là mapping ownership.
- Nếu đổi từ RW sang RO khiến app crash, phải phân loại dữ liệu chỉ đọc và dữ liệu cần ghi: chuyển file tạm sang vùng riêng, không mở RW cả thư mục chứa secrets/config.
- Nếu attacker sửa file qua một container có mount RW, container khác dùng RO vẫn có thể đọc **nội dung bị thay đổi**. Kiểm soát integrity phải xét tất cả writers.

## 9. Lab B — Kubernetes: fsGroup, emptyDir và ConfigMap chỉ đọc

**Mục tiêu:** Trong Pod sandbox có:

- Tiến trình ứng dụng chạy UID/GID `10001:10001`.
- `fsGroup: 20001` giúp truy cập volume `emptyDir` với backend hỗ trợ.
- `/work` được phép ghi; `/config` từ ConfigMap được mount read-only.
- Root filesystem vẫn read-only và container không chạy privileged.

**Yêu cầu:** `kubectl`, cluster thử nghiệm có PodSecurity/admission tương thích, quyền tạo/đọc/xóa Pod và ConfigMap ở namespace sandbox do bạn sở hữu. Không chạy trong production; không đưa Secret hoặc credential thật vào file bài tập.

### Bước 1. Kiểm context và quyền

~~~bash
NS="secure-storage-sandbox"
kubectl config current-context
kubectl auth can-i create pods -n "$NS"
kubectl auth can-i create configmaps -n "$NS"
kubectl auth can-i get pods -n "$NS"
~~~

**Dừng lab** nếu context không đúng cluster sandbox, namespace chưa được cấp, hoặc đã có tài nguyên tên `volume-permission-demo`/`demo-readonly-config` thuộc người khác. Không tự tạo/đổi namespace production để chạy thử.

### Bước 2. Tạo manifest không chứa bí mật

~~~bash
mkdir -p "$HOME/secure-storage-k8s-lab"
cd "$HOME/secure-storage-k8s-lab"

cat > volume-demo.yaml <<'YAML'
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-readonly-config
  namespace: secure-storage-sandbox
data:
  mode.txt: "READ_ONLY_CONFIG"
---
apiVersion: v1
kind: Pod
metadata:
  name: volume-permission-demo
  namespace: secure-storage-sandbox
  labels:
    app: volume-permission-demo
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          id
          printf 'DATA_FROM_APP\n' > /work/result.txt
          cat /config/mode.txt
          cat /work/result.txt
          sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 32Mi
          ephemeral-storage: 16Mi
        limits:
          memory: 128Mi
          ephemeral-storage: 96Mi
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
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 32Mi
    - name: settings
      configMap:
        name: demo-readonly-config
        defaultMode: 0444
YAML

kubectl apply --dry-run=client -f volume-demo.yaml
~~~

**Giải thích cấu hình:**

- `fsGroup` nằm ở **Pod securityContext**, không phải container securityContext.
- `readOnlyRootFilesystem` và `volumeMounts.readOnly` nằm ở **container**.
- `defaultMode: 0444` làm file ConfigMap có thể đọc theo mode phù hợp, nhưng không có nghĩa mọi người trên host được đọc Secret: đây là ConfigMap **không có dữ liệu bí mật**.
- Chỉ mount `/work` RW. Không mount `/etc`, `/app` hay hostPath RW.
- Dùng `emptyDir` cho file tạm, **không** cho dữ liệu nghiệp vụ cần bền vững khi Pod bị xóa.

### Bước 3. Chỉ apply trong sandbox được cấp phép

~~~bash
kubectl apply -f volume-demo.yaml
kubectl wait -n "$NS" --for=condition=Ready \
  pod/volume-permission-demo --timeout=120s
kubectl logs -n "$NS" volume-permission-demo
~~~

**Kỳ vọng:** `id` hiển thị UID `10001` và group bổ sung `20001`, logs có `READ_ONLY_CONFIG` và `DATA_FROM_APP`. Nếu không Ready, dùng `kubectl describe pod` và `kubectl logs`. Pod có thể fail nếu policy, image pull, file mode, storage plugin hoặc runtime không phù hợp; không tự tắt bảo mật để chạy bằng được.

### Bước 4. Thử write cho đúng/sai đường

~~~bash
kubectl exec -n "$NS" volume-permission-demo -c app -- sh -ec '
  id
  test "$(cat /config/mode.txt)" = "READ_ONLY_CONFIG"
  test "$(cat /work/result.txt)" = "DATA_FROM_APP"
  echo "SECOND_WRITE" > /work/second.txt

  if touch /config/forbidden.txt 2>/dev/null; then
    echo "FAIL: config mount unexpectedly writable" >&2
    exit 1
  fi

  if touch /etc/should-not-write 2>/dev/null; then
    echo "FAIL: root filesystem unexpectedly writable" >&2
    exit 1
  fi

  echo "PASS: /work RW, /config RO, rootfs RO"
'
~~~

**Kỳ vọng:** PASS. Kiểm tra này dùng cả positive và negative cases; chỉ thử chặn ghi mà không xác minh app ghi được đúng chỗ có thể nhầm Pod bị lỗi storage với Pod được bảo vệ.

### Bước 5. Đọc metadata để đối chiếu runtime với PodSpec

~~~bash
kubectl get pod -n "$NS" volume-permission-demo -o json |
  jq -r '
    . as $p |
    "podUID=" + ($p.spec.securityContext.runAsUser|tostring),
    "podGID=" + ($p.spec.securityContext.runAsGroup|tostring),
    "fsGroup=" + ($p.spec.securityContext.fsGroup|tostring),
    (
      $p.spec.containers[] |
      "container=" + .name +
      " rootfsRO=" + (.securityContext.readOnlyRootFilesystem|tostring),
      (
        .volumeMounts[]? |
        "mount=" + .mountPath +
        " ro=" + ((.readOnly // false)|tostring)
      )
    )
  '

# Kiểm ownership/mode thực tế bên trong volume:
kubectl exec -n "$NS" volume-permission-demo -c app -- \
  sh -c 'id; ls -ldn /work /config; ls -ln /work'
~~~

**Điều cần ghi:** `runAsUser`, `fsGroup`, RW/RO theo từng mount và `ls -ldn`. Nếu group owner chưa như kỳ vọng, không kết luận ngay fsGroup không hoạt động: kiểm `emptyDir`, mount permissions, CNI/CSI không liên quan, kubelet và việc áp permission thực tế.

### Bước 6. Dọn đúng tài nguyên lab

~~~bash
# Chỉ xóa hai đối tượng do bạn vừa tạo và đã xác nhận sở hữu.
kubectl delete -f volume-demo.yaml
~~~

Khi Pod bị xóa, `emptyDir` bị xóa theo. Không dùng `kubectl delete pods --all` hay xóa namespace chung; không dùng YAML mẫu này để thử file Secret thật.

## 10. Lab C — Docker named volume: tách owner ghi và nhóm chỉ đọc

**Mục tiêu:** Thực hành phân tách vai trò **producer** và **consumer** trên volume độc lập. Một lần thiết lập owner/group bằng root **chỉ trong named volume của lab**, sau đó mọi process đều chạy non-root.

**Điều kiện:** Docker Engine sandbox. Volume `perm-share-lab` phải chưa tồn tại; **không chạy** nếu đó là volume của workload khác. Không mount host path hoặc chứa dữ liệu thật.

### Bước 1. Tạo named volume mới

~~~bash
if docker volume inspect perm-share-lab >/dev/null 2>&1; then
  echo "STOP: volume perm-share-lab da ton tai; khong ghi de" >&2
  exit 1
fi

docker volume create perm-share-lab

# Chỉ setup ownership cho thư mục MỚI trong named volume lab.
# Không dùng lệnh này với PVC, hostPath hay volume có dữ liệu thật.
docker run --rm --user 0:0 \
  --mount type=volume,src=perm-share-lab,dst=/data \
  busybox:1.36 sh -ec '
    mkdir -p /data/share
    chown 10001:20001 /data/share
    chmod 2750 /data/share
    ls -ldn /data/share
  '
~~~

**Ý nghĩa:** `2750` có setgid trên directory: owner `10001` có quyền ghi; group `20001` chỉ có read/traverse, không có group-write. **Lệnh chown từ UID 0 chỉ xuất hiện tại setup volume trắng của lab**, tuyệt đối không sao chép lệnh `chown -R` lên PVC chung/production.

### Bước 2. Producer được phép tạo dữ liệu

~~~bash
docker run --rm \
  --user 10001:20001 \
  --cap-drop ALL \
  --mount type=volume,src=perm-share-lab,dst=/data \
  busybox:1.36 sh -ec '
    umask 0027
    echo "SAMPLE_REPORT" > /data/share/report.txt
    ls -ln /data/share/report.txt
    echo "PASS: producer wrote report"
  '
~~~

**Kỳ vọng:** `report.txt` có mode tương đương `0640` và group phù hợp theo setgid/umask, tùy filesystem. Vì producer sở hữu directory, việc tạo file được phép.

### Bước 3. Consumer cùng group chỉ được đọc

~~~bash
docker run --rm \
  --user 10002:20001 \
  --cap-drop ALL \
  --mount type=volume,src=perm-share-lab,dst=/data,readonly \
  busybox:1.36 sh -ec '
    test "$(cat /data/share/report.txt)" = "SAMPLE_REPORT"
    if touch /data/share/consumer-file 2>/dev/null; then
      echo "FAIL: consumer wrote shared directory" >&2
      exit 1
    fi
    echo "PASS: same group may read, RO mount prevents writes"
  '
~~~

**Điểm quan trọng:** Thử consumer đang dùng **mount read-only** nên việc ghi bị chặn bởi cả mode directory (group không có `w`) **và** cờ mount. Để phân biệt hai lớp, thử chỉ trên sandbox một lần nữa với **mount RW** nhưng `--user 10002:20001`; write vẫn phải fail vì `/data/share` là `2750`, miễn filesystem/mapping hỗ trợ đúng. Với quyền đọc, group `20001` và `0640` cho phép đọc file.

### Bước 4. Tài khoản khác group không được đọc

~~~bash
if docker run --rm \
  --user 10003:30003 \
  --cap-drop ALL \
  --mount type=volume,src=perm-share-lab,dst=/data,readonly \
  busybox:1.36 sh -c 'cat /data/share/report.txt' \
  >/dev/null 2>&1; then
  echo "FAIL: unrelated GID read restricted data" >&2
  exit 1
else
  echo "PASS: unrelated GID denied by directory/file DAC"
fi
~~~

**Kỳ vọng:** PASS. Nếu kết quả khác, kiểm owner/mode, ACL, user namespace và quyền root/capabilities; không đổi thành `0777`.

### Bước 5. Dọn named volume lab

~~~bash
# Chỉ xóa volume do riêng bài lab tạo; không dùng volume prune.
docker volume rm perm-share-lab
~~~

Đảm bảo không còn container đang sử dụng volume, và xác nhận dữ liệu chỉ là thử nghiệm. Không xóa volume production để minh họa `Retain/Delete`.

### Kết luận của ba lab

| Phép thử | Mức bảo vệ được xác minh | Không được kết luận quá mức |
| --- | --- | --- |
| Bind mount, owner đúng | DAC cho phép identity phù hợp ghi | Không nói gì về container khác có quyền đặc biệt |
| Bind mount, owner sai | DAC từ chối identity khác trên host Linux phù hợp | Không chứng minh dữ liệu mã hóa hoặc không rò qua API |
| Bind mount `readonly` | Mount ro chặn ghi từ container đó | Không chứng minh writer khác không sửa backend |
| Pod `fsGroup` + emptyDir | Group/volume runtime phù hợp giúp non-root ghi | Không bảo đảm mọi CSI/NFS áp dụng như emptyDir |
| ConfigMap RO | Container không ghi vào config mount | Không ngăn quản trị viên cập nhật ConfigMap |
| Producer/consumer named volume | Chủ thể ghi, nhóm đọc và outsider bị hạn | Không thay cho kiểm soát Docker daemon và volume driver |

## 11. PVC, CSI và dữ liệu bền vững: tránh coi mode mount là quyền sở hữu toàn diện

### 11.1. Trước khi chọn storage, xác định các yêu cầu

Một ứng dụng có dữ liệu bền vững cần trả lời:

1. **Ai tạo và ai sở hữu dữ liệu?** Một workload hay nhiều Pod/tenant cùng đọc/ghi?
2. **Có cần ghi đồng thời không?** Một writer, nhiều readers, hay nhiều writers với locking/transaction?
3. **Dữ liệu tồn tại bao lâu?** Qua container restart, Pod replacement, node failure, cluster disaster hay cả sau khi xóa PVC?
4. **Dữ liệu nhạy cảm tới đâu?** Có cần encryption at rest, encryption in transit, key rotation, data locality và audit truy cập?
5. **Ai có quyền gắn volume?** RBAC tạo Pod, quyền dùng PVC trong namespace, StorageClass/CSI policy, cloud IAM, share credentials?
6. **Điều kiện khôi phục là gì?** Backup/snapshot, restore test, tính nhất quán filesystem, recovery point và yêu cầu xóa an toàn.

Chọn PVC RWX chỉ vì “dễ chia sẻ” có thể vô tình mở khả năng ghi đồng thời và làm lộ dữ liệu giữa Pod. Ngược lại, dùng `emptyDir` cho dữ liệu cần tồn tại sau khi Pod bị xóa là lỗi kiến trúc, không phải lỗi chmod.

### 11.2. PVC read-only mount trong workload

Ví dụ **trích từ PodSpec**, không được apply nguyên xi vì `approved-reports-pvc` là placeholder:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
  containers:
    - name: reports-viewer
      image: registry.example.invalid/team/reports@sha256:<APPROVED_DIGEST>
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
      volumeMounts:
        - name: reports
          mountPath: /reports
          readOnly: true
  volumes:
    - name: reports
      persistentVolumeClaim:
        claimName: approved-reports-pvc
        readOnly: true
~~~

Hai vị trí **độc lập về mục đích**:

- `volumeMounts[].readOnly: true` yêu cầu mount chỉ đọc đối với container này.
- `persistentVolumeClaim.readOnly: true` yêu cầu sử dụng PVC dưới dạng chỉ đọc tại Pod volume source.

Trong hệ thống thật, verify cả **PodSpec** và **mount flags thực tế**, cùng hành vi driver. Một Pod khác có RW mount và quyền phù hợp vẫn có thể thay dữ liệu gốc nếu storage cho phép; cần quản trị các writer và dữ liệu có integrity yêu cầu.

### 11.3. Tương quan giữa Kubernetes accessMode và phân quyền dữ liệu

Giả sử PVC được tạo với `ReadWriteOnce` và backend hỗ trợ một node writer. Điều đó **không** tự ngăn hai Pod **trên cùng node** ghi vào cùng filesystem. Nếu cần chặn mount RW của nhiều Pod, cân nhắc `ReadWriteOncePod` khi CSI và Kubernetes version hỗ trợ; dù vậy, nhiều container trong **cùng Pod** vẫn có thể chia sẻ dữ liệu theo các mount được khai báo.

Trên RWX, truy cập từ các Pod ở nhiều node thường phụ thuộc quyền server-side filesystem như NFS/CephFS/SMB hoặc dịch vụ tương đương, không chỉ UID nhìn thấy trên một node. Linux POSIX ACL, user mapping, NFS export policy và backend IAM có thể quyết định kết quả.

### 11.4. Chính sách lifecycle và xóa dữ liệu

Khi xóa PVC, số phận của volume/backend có thể phụ thuộc vào **PersistentVolume reclaimPolicy** (ví dụ `Delete` hoặc `Retain`), trạng thái PV và cơ chế CSI/cloud provider. `Retain` giữ tài nguyên để xử lý thủ công; điều này có thể làm **dữ liệu vẫn còn tồn tại** sau khi ứng dụng bị xóa. `Delete` có thể xóa tài nguyên backend theo driver, nhưng chưa chắc tự xóa backup/snapshot ở tất cả nơi.

**Quản trị đúng:** lưu metadata classification, owner, retention, encryption key, cleanup procedure và bản ghi xác minh xóa; không suy từ thao tác `kubectl delete pvc` rằng dữ liệu đã bị xóa an toàn.

### 11.5. Lệnh kiểm tra đọc-only cho PVC và PV

~~~bash
NS="secure-storage-sandbox"

# Kiểm tra claim, mode, StorageClass và trạng thái; không đọc data.
kubectl get pvc -n "$NS" -o wide

# Nếu có RBAC cluster-scope, chỉ quan sát PV/StorageClass:
kubectl get pv
kubectl get storageclass

# Chi tiết claim đã được chọn; đổi placeholder bằng tên thật:
kubectl describe pvc -n "$NS" APPROVED_PVC_NAME
~~~

**Không suy từ `STATUS=Bound`** rằng file access, encryption và backup đều an toàn. Bound chỉ cho biết claim đã được đáp ứng theo hệ thống storage; quyền trong filesystem phải thử riêng với workload owner được phép.

## 12. Bí mật, dữ liệu có cấu trúc và đường tấn công qua writable mount

### 12.1. Secret volume đọc được vẫn có thể bị đánh cắp

Một Secret được mount `readOnly: true` làm container không thể ghi file đó, nhưng process có quyền đọc vẫn có thể:

- Đọc credential/CA private key cần cho ứng dụng và gửi ra ngoài qua network.
- In nhầm secret vào log, exception hoặc crash dump.
- Copy dữ liệu ra một volume writable, egress hoặc API khác.

Do đó Secrets phải được quản lý **riêng**: namespace/service account tối thiểu, authN/authZ, rotation, encryption at rest nếu cần, network egress và runtime monitoring. Không dùng ConfigMap để chứa bí mật chỉ vì muốn file dễ đọc.

### 12.2. Symlink, đường ghi và dữ liệu không tin cậy

Nếu container có quyền tạo file trong directory dùng chung, nó có thể để lại tên file nguy hiểm, symlink, file có quyền quá rộng hoặc payload mà process khác sẽ parse/extract. Hệ thống hiện đại có nhiều cơ chế giảm rủi ro symlink/race trong mount, nhưng **không** dựa vào đó để coi thư mục trao đổi là nguồn tin cậy.

Thực hành phòng ngừa:

- Không thực thi script/plugin từ directory mà user hoặc container ít tin cậy được quyền ghi.
- Với thao tác đọc file do bên khác tạo, kiểm canonical path, file type, owner, size, parser limits và escape ngoài thư mục.
- Không cho một container ghi vào thư mục chứa cấu hình/binary mà container đặc quyền hơn sẽ sử dụng.
- Cân nhắc mount `nosuid,nodev,noexec` trên vùng scratch khi runtime/storage hỗ trợ và ứng dụng không cần thực thi; **không** coi `noexec` là sandbox tuyệt đối.
- Dùng `subPath` có chủ ý, tránh giả định cập nhật Secret/ConfigMap luôn phản ánh qua subPath mount.

### 12.3. Phân tách dữ liệu theo tenant và workload

Một PVC RWX duy nhất cấp cho nhiều tenant dưới path `/data/all-tenants` dễ dẫn đến lateral data access nếu quyền được đặt theo group chung. Mô hình mạnh hơn là tách PVC hoặc storage namespaces/directories theo tenant, quyền backend riêng và service account/IAM phù hợp. Phải thực nghiệm xem Pod tenant A có thể đọc/ghi dữ liệu tenant B không; **phủ định là phép thử bảo mật quan trọng**.

## 13. Vận hành: khi quyền file làm ứng dụng crash hoặc ghi sai dữ liệu

### 13.1. Tình huống: ứng dụng non-root không thể ghi PVC

**Triệu chứng:** App chạy UID `10001`, mount `/data`, nhận `Permission denied`.

**Quy trình đúng:**

1. Đọc PodSpec: UID/GID, `fsGroup`, `volumeMounts.readOnly`, type PVC, StorageClass.
2. `kubectl exec ... -- id` và `ls -ldn /data` (chỉ metadata) để biết effective identity và owner/mode.
3. Kiểm volume backend, CSI driver, NFS/root_squash, SELinux policy hoặc ACL.
4. Xác nhận **writer nào** cần quyền; nếu app chỉ cần đọc, mount RO thay vì nới quyền write.
5. Điều chỉnh nhóm/mode/ACL **ở đúng đường dẫn**, ưu tiên provisioning/mount options đã phê duyệt, thử lại với UID thật.
6. Kiểm sidecar, backup job, snapshot, performance và các Pod khác trước khi thay quyền trên volume chung.

**Tránh:** đổi Pod sang root, privileged, thêm `CAP_DAC_OVERRIDE` hoặc chạy `chown -R 777`. `chown` nhận owner/group, còn `chmod` mới thay mode; cả hai đều có thể phá dữ liệu/chính sách khi dùng đệ quy không kiểm soát.

### 13.2. Tình huống: initContainer root chown hàng triệu file

Một team dùng initContainer root chạy `chown -R` toàn bộ PVC mỗi lần Pod khởi động để giải quyết quyền non-root. Điều này có thể:

- Kéo dài thời gian start, làm chậm rollout và tăng I/O mạnh.
- Thay owner file của workload/tenant khác trên shared volume.
- Thất bại trên NFS có root_squash hoặc storage backend không hỗ trợ chown như mong muốn.
- Khiến container phụ thuộc quyền root rộng hơn cần thiết.

**Cách cải thiện:** thiết kế ownership từ lúc provision volume, dùng `fsGroup` khi phù hợp, đánh giá `fsGroupChangePolicy: OnRootMismatch` với driver hỗ trợ, chia PVC theo ứng dụng/tenant, và kiểm readiness/rollout dưới tải thực tế.

### 13.3. Tình huống: Pod A mount RO nhưng thấy dữ liệu thay đổi

RO chỉ cấm **Pod A ghi qua mount đó**; Pod B hoặc quản trị viên backend có thể thay dữ liệu. Điều tra tất cả mount writers, ACL và audit storage; nếu dữ liệu phải bất biến, phát hành artifact theo digest hoặc dùng object versioning/immutability/WORM theo yêu cầu nghiệp vụ thay vì chỉ dựa vào RO mount.

### 13.4. Tình huống: quota đầy hoặc file đột ngột biến mất

`ENOSPC` có thể do `emptyDir`/PVC quota, inode, ephemeral-storage hoặc backend limit. File mất có thể do Pod bị thay và `emptyDir` bị xóa, ứng dụng khác xóa entry trong shared directory hoặc storage lifecycle. Phải kiểm metrics/events, file retention và yêu cầu durability; **không** bỏ quota vô thời hạn để tránh lỗi.

## 14. CI/CD, admission policy và kiểm soát thay đổi storage

### 14.1. Những điều cần kiểm trước khi deploy

1. **Image và runtime identity:** image theo digest đã quét/ký, không chứa private key; Dockerfile đặt USER non-root và Kubernetes có `runAsNonRoot`/UID/GID phù hợp.
2. **Volume inventory:** với mỗi `volumeMount`, ghi type, mountPath, `readOnly`, chủ sở hữu và nhu cầu ghi. Chặn hostPath ngoài allowlist.
3. **Rootfs:** container chính và init containers có `readOnlyRootFilesystem` theo policy; writable mount chỉ ở đường cần thiết.
4. **Quyền:** tránh runAsUser 0, privileged, thêm capabilities để vượt DAC; mọi ngoại lệ phải có owner/hạn.
5. **Data classification:** Secret/config dùng RO mounts, dữ liệu bền vững dùng PVC/CSI và backup, scratch có quota.
6. **Shared storage:** PVC RWX hoặc host bind phải có tách tenant, owner/group/mode/ACL và tests chứng minh Pod không được phép **không đọc/ghi**.
7. **PVC/CSI semantics:** hiểu RWO/RWOP/RWX, NFS/SELinux, fsGroup/CSI behavior, reclaim policy, encryption và snapshot.
8. **Negative tests:** sai UID/GID bị từ chối, mount RO ghi thất bại, đúng UID được ghi đúng directory, Pod không có quyền không mount được dữ liệu nhạy cảm.

### 14.2. Audit volumeMounts bằng lệnh chỉ đọc

~~~bash
NS="secure-storage-sandbox"

kubectl get pods -n "$NS" -o json |
  jq -r '
    .items[] as $pod
    | ($pod.spec.containers[]?) as $container
    | ($container.volumeMounts[]?) as $mnt
    | (
        [
          $pod.spec.volumes[]?
          | select(.name == $mnt.name)
          | if .hostPath then "hostPath"
            elif .persistentVolumeClaim then "PVC"
            elif .secret then "Secret"
            elif .configMap then "ConfigMap"
            elif .emptyDir then "emptyDir"
            else "other"
            end
        ] | first // "unknown"
      ) as $kind
    | [
        $pod.metadata.name,
        $container.name,
        $mnt.name,
        $mnt.mountPath,
        (if $mnt.readOnly == true then "RO" else "RW" end),
        $kind
      ] | @tsv
  '
~~~

**Cách đọc:** Báo cáo gắn từng mount với container và volume type. Với `hostPath RW`, `PVC RWX RW`, Secret/ConfigMap mount thiếu RO rõ ràng hoặc mount đè lên `/app`/`/etc`, cần review theo policy. Không tự kết luận một mount là lỗ hổng chỉ vì có RW: DB phải có nơi ghi, nhưng quyền ghi cần được giới hạn và có bằng chứng.

**Giới hạn của lệnh:** Chỉ liệt kê `spec.containers`, chưa gồm `initContainers` và `ephemeralContainers`. Audit hoàn chỉnh phải kiểm các loại container phù hợp, namespace, desired Deployments, Jobs/CronJobs, storage backend và control plane, không chỉ các Pod đang chạy.

### 14.3. Phác thảo admission policy

~~~text
FOR each container/initContainer:
  REQUIRE runAsNonRoot and least-privilege securityContext
  REQUIRE root filesystem read-only unless approved exception
  FOR each mount:
    IF mount is Secret/ConfigMap -> REQUIRE readOnly policy
    IF mount is hostPath -> DENY except tightly approved cases
    IF mount is writable -> REQUIRE approved directory and volume type
    CHECK no writable mount over application code/config

FOR each PVC/workload:
  CHECK data classification, writer scope, approved StorageClass
  CHECK access mode and tenant separation
  CHECK ownership/access evidence and review date

IF policy cannot establish required checks:
  DENY production admission under the declared fail-closed policy
~~~

Đây là **pseudocode**, không phải Kyverno/Gatekeeper/ValidatingAdmissionPolicy syntax có thể copy chạy nguyên xi. Kubernetes admission thông thường không thể xác minh mọi POSIX ACL và backend IAM chỉ từ Pod YAML; cần thêm inventory storage và test runtime. Dùng sandbox/audit phase theo khả năng của policy engine trước khi bật enforcement trên production.

## 15. Khi nghi volume bị truy cập hoặc sửa trái phép

**Dấu hiệu:** container ít tin cậy tạo file lạ trong shared mount, dữ liệu thay đổi ngoài release, xuất hiện process đọc Secret không thuộc luồng nghiệp vụ, bất thường I/O/PVC hoặc hostPath writable không được phê duyệt.

1. **Triage và giữ bằng chứng:** ghi Pod/namespace/node, image digest, container UID/GID, mounts, PV/PVC/storage backend, thời gian và file metadata. Không chạy lệnh phá chứng cứ như `rm -rf`/`chown -R`.
2. **Khoanh vùng quyền:** liệt kê toàn bộ Pod/containers mount cùng PVC/host path; phân tích RO/RW, supplementary groups, ACL, service accounts, RBAC, CSI/IAM và các writer ngoài cluster.
3. **Giảm thiểu:** theo incident playbook, cô lập workload, chặn mount/egress, revoke secrets hoặc khóa actor có quyền sửa storage; bảo vệ availability và bằng chứng forensic.
4. **Đo tác động:** xác định các file bị đọc/đổi/xóa, bản backup/snapshot, dữ liệu bị exfil qua mạng, khả năng sửa binary/config mà container khác dùng.
5. **Phục hồi:** dùng snapshot/backup sạch, dữ liệu/version đã kiểm, image theo digest đáng tin; kiểm integrity nghiệp vụ và nhóm sở hữu trước rollout.
6. **Khắc phục gốc:** giảm quyền, tách volume/tenant, ngăn hostPath, sửa fsGroup/ACL, IAM, storage encryption, policy và giám sát runtime.
7. **Đóng sự cố:** có bằng chứng các writer ngoài scope bị chặn, dữ liệu khôi phục đúng, secrets đã rotate khi cần, và test âm tính/lặp lại đạt.

**Quan trọng:** Đổi owner hoặc mount thành RO sau khi compromise không tự khôi phục dữ liệu đã bị sửa và không thu hồi credential đã bị đọc. Bảo vệ storage phải kết hợp log/audit, backup và kế hoạch ứng phó.

## 16. Checklist nghiệm thu

| Nhóm kiểm tra | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| Workload identity | Đúng UID/GID, không root/privileged theo policy | `id`, PodSpec, Docker inspect |
| Owner/group | File/dir có numeric owner/group phù hợp | `stat -c`, `ls -ln`, backend ACL |
| Permission bits | `0600/0640/0700/0750` hoặc mode có lý do rõ | `stat`, ACL, umask |
| Đường mount | Không ghi đè code/config bằng volume RW | Mount inventory và review |
| Bind mount | Host path cụ thể, không chứa Docker socket/secrets hệ thống | Compose/CLI + kiểm host |
| Named volume | Owner, creator, users và lifecycle đã được quản trị | Docker volume inventory/driver |
| Rootfs/RO | Rootfs RO; config/secret mount RO | Runtime mountinfo và negative test |
| Quyền container khác | Sai UID/GID và tenant khác không đọc/ghi | Negative tests thực tế |
| Kubernetes group | fsGroup phù hợp, kiểm sự hỗ trợ CSI/NFS | PodSpec, CSI docs, runtime stat |
| PVC access | Chọn RWO/RWOP/RWX theo nhu cầu thực, không suy thành ACL | PVC/PV/CSI evidence |
| Bảo vệ secrets | Secret RBAC/IAM, RO mount, không log giá trị | Security review, secrets rotation |
| Chia sẻ dữ liệu | Producer/consumer phân vai, không để RW rộng | Flow/permission matrix |
| Quota & durability | Scratch có sizeLimit; dữ liệu bền có backup | Resource metrics, restore test |
| Xóa dữ liệu | PVC reclaim policy, snapshot/retention được xét | Lifecycle/cleanup records |
| CI/admission | HostPath/privileged/open mounts bị phát hiện | Policy tests, admission logs |
| Theo dõi sự cố | Phát hiện truy cập/mount bất thường, có owner | Alerts, runbook, audit logs |

**Tiêu chí thực hành đạt:** Lab A cho thấy owner đúng ghi được, khác UID/GID bị từ chối, RO mount chặn owner; Lab B cho thấy app non-root ghi `emptyDir` còn ConfigMap/rootfs chỉ đọc; Lab C tách producer ghi, consumer chỉ đọc và outsider bị chặn. Người học phải giải thích được **vì sao** từng test pass/fail và giới hạn áp dụng với storage driver thực tế.

## 17. Câu hỏi tự đánh giá

**Câu 1.** Hai image đều có user tên `app`. Có chắc chúng có cùng quyền trên bind mount của host không?

**Câu 2.** Một file có mode `0440` nhưng directory chứa có mode `0770`. Một user cùng group có thể xóa file không?

**Câu 3.** Docker `--read-only` có tự chặn mọi write vào named volume đã mount RW không?

**Câu 4.** Pod `runAsUser=10001` nhưng không ghi được PVC. Có nên chạy root hoặc `chmod 777` ngay không?

**Câu 5.** `fsGroup=20001` có bảo đảm mọi volume NFS/CSI tự động chown thành group 20001 không?

**Câu 6.** PVC `ReadWriteOnce` có giới hạn duy nhất một Pod được ghi không?

**Câu 7.** Khi nào `ReadWriteOncePod` là lựa chọn cần cân nhắc?

**Câu 8.** Một Pod mount PVC read-only; Pod khác có RW mount vào cùng backend. Dữ liệu Pod đầu đọc có thể thay đổi không?

**Câu 9.** `volumeMounts[].readOnly=true` có làm Secret an toàn trước nguy cơ rò rỉ ra network không?

**Câu 10.** Một initContainer root chạy `chown -R` trên volume RWX lớn có rủi ro gì?

**Câu 11.** Vì sao `Permission denied` chưa đủ để xác định chỉ sai mode POSIX?

**Câu 12.** Sau khi xóa PVC, có được kết luận mọi bản sao dữ liệu trên cloud và snapshot đã bị xóa an toàn không?

**Câu 13.** Một container bị xâm nhập có quyền tạo file ở thư mục script mà container đặc quyền khác sử dụng. Biện pháp ưu tiên?

**Câu 14.** Vì sao kiểm `docker run --user 10001` trên Docker Desktop có thể khác host Linux native?

### Đáp án gợi ý

1. **Không.** UID/GID số mới là danh tính DAC, có thể khác giữa image và user namespace.
2. **Có thể.** Quyền xóa/rename chịu ảnh hưởng quyền write+execute trên directory và sticky bit/các kiểm soát khác, không chỉ file mode.
3. **Không.** Rootfs RO và mount RO là hai cấu hình khác nhau.
4. **Không.** Kiểm UID/GID/mode/ACL/mount/SELinux/CSI/NFS rồi cấp quyền hẹp đúng nơi.
5. **Không.** Hành vi fsGroup phụ thuộc loại volume và CSI driver, NFS/root_squash, khả năng delegation.
6. **Không.** RWO chủ yếu giới hạn mount theo node, nhiều Pod cùng node có thể dùng tùy backend.
7. Khi cần giới hạn một Pod mount RW vào volume trong cluster và backend CSI/version hỗ trợ.
8. **Có.** RO chỉ ngăn ghi qua mount của Pod đầu; writer khác vẫn có thể thay backend.
9. **Không.** RO không chặn process đã được cấp quyền đọc Secret và exfiltrate.
10. Chậm start/rollout, ghi I/O lớn, đổi owner của tenant khác và có thể fail trên NFS.
11. SELinux/AppArmor, ACL, driver/IAM, user namespaces và các permissions trên directory cha cũng có thể gây lỗi.
12. **Không.** Cần kiểm reclaimPolicy, snapshots, backups, bản sao và quy trình xóa của driver/provider.
13. Tách storage, gỡ quyền ghi vào executable/config path, kiểm dữ liệu, triển khai least privilege và đánh giá compromise.
14. Docker Desktop dùng VM/file sharing và ánh xạ quyền khác Linux native; phải kiểm engine và backend.

## 18. Tài liệu tham khảo

- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): `readonly`, quyền truy cập host path và rủi ro bind.
- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/): named volume, mounting và lifecycle.
- [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/): Docker daemon/container trong user namespace không đặc quyền.
- [Docker — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/): ánh xạ UID/GID container với host.
- [Docker — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): file tạm, mount options và vòng đời.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): runAsUser, runAsGroup, fsGroup và filesystem quyền.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): emptyDir, ConfigMap, Secret, PVC, hostPath và mount flags.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC, accessModes, lifecycle và reclaim policies.
- [Kubernetes — CSI Volume fsGroup Support](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/#delegating-volume-permission-and-ownership-change-to-csi-driver): điều kiện quản lý fsGroup theo CSI driver.
- [Kubernetes — StorageClasses](https://kubernetes.io/docs/concepts/storage/storage-classes/): provisioning, reclaim và đặc tính storage.
- [Kubernetes — Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): secrets, giới hạn quyền và mã hóa.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): giới hạn privileged/hostPath/capabilities và hardening Pod.
- [Linux man-pages — chmod(1)](https://man7.org/linux/man-pages/man1/chmod.1.html), [stat(1)](https://man7.org/linux/man-pages/man1/stat.1.html), [credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html): mode, file metadata và identity tiến trình.

**Điểm cốt lõi:** “Được mount volume” không đồng nghĩa “được truy cập an toàn”. Muốn bảo vệ dữ liệu gắn vào container, hãy xác định **đúng số UID/GID và nhóm bổ sung**, phân quyền **file lẫn directory**, chọn **đúng loại volume và mức RO/RW**, hiểu **backend CSI/NFS/user namespace**, tách producer/consumer và giới hạn writer. Sau đó phải **kiểm chứng bằng phép thử cho phép và từ chối trong runtime thực tế**, đồng thời bảo vệ secrets, backup, lifecycle và khả năng ứng phó khi dữ liệu bị thay đổi trái phép.


