# Bind mount và khả năng sửa dữ liệu trên host

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Lưu trữ an toàn  
> **Trọng tâm:** Hiểu cơ chế chia sẻ filesystem giữa container và host, nguy cơ thay đổi hoặc đọc dữ liệu bên ngoài image, cách kiểm soát Docker bind mount và Kubernetes `hostPath`, và cách kiểm tra quyền thực tế bằng bằng chứng thay vì chỉ đọc cấu hình.

## 1. Mục tiêu học tập và tình huống thực tế

Sau bài học, người học có thể:

1. Giải thích **bind mount** là gì, phân biệt với image layer, Docker named volume, Kubernetes `emptyDir` và PVC.
2. Mô tả chính xác vì sao thao tác ghi từ tiến trình container vào bind mount **có thể sửa trực tiếp tệp trên host**, kể cả khi image không thay đổi.
3. Đọc và cấu hình các tùy chọn `--mount type=bind`, `-v`, `readonly`/`ro`, `volumeMounts.readOnly` và `hostPath`.
4. Đánh giá UID/GID, POSIX mode, ACL, SELinux, user namespace/rootless và các yếu tố ảnh hưởng quyền đọc/ghi thực tế.
5. Nhận diện nguy cơ khi mount Docker/container-runtime socket, thư mục hệ thống, source code, key, cấu hình host hoặc dữ liệu dùng chung.
6. Viết chính sách hạn chế `hostPath`, tách quyền cho sidecar/init container, kiểm tra mount trong runtime và điều tra thay đổi dữ liệu trên host.
7. Thực hành các bài lab cách ly, **không thao tác trên host production**, chứng minh sự khác nhau giữa bind mount đọc-ghi và chỉ đọc, đồng thời đưa ra checklist phát hành an toàn.

**Tình huống:** Một dịch vụ container dùng Docker Compose để phân tích báo cáo. Nhóm triển khai bind mount `/srv/reports` của host vào `/data` trong container, vì ứng dụng cần đọc file đầu vào. Mount mặc định cho phép ghi; một lỗi xử lý tên file khiến ứng dụng ghi đè tệp trong thư mục chia sẻ. Image vẫn giữ nguyên digest, container được xóa rồi tạo lại, nhưng file trên **host đã bị sửa**, ảnh hưởng đến ứng dụng khác và bản sao lưu.

Để sửa nhanh, nhóm bật `readOnlyRootFilesystem: true` trong Kubernetes nhưng vẫn để `hostPath` mount đọc-ghi. Sự cố tiếp tục: root filesystem chỉ đọc không mặc nhiên làm **các volume mount** thành chỉ đọc. Bài học này giúp tách bạch hai ranh giới ấy và xác minh bằng hành vi thực tế.

Trong module DevSecOps bảo mật container, bảo vệ lưu trữ kết nối với quản lý secrets, giới hạn quyền Linux, image signing, SBOM, registry, chính sách Pod/Kubernetes và ứng phó sự cố. **Một image có chữ ký hợp lệ vẫn có thể làm hỏng host nếu được cấp mount nguy hiểm.**

## 2. Bind mount: cơ chế và ranh giới tin cậy

### 2.1. Định nghĩa

**Bind mount** gắn một đường dẫn đã có trong filesystem của host (file hoặc thư mục) vào một đường dẫn khác trong filesystem mà tiến trình container nhìn thấy. Dữ liệu nguồn **không được sao chép vào image layer**. Cùng một đối tượng filesystem có thể được truy cập thông qua đường dẫn trên host và đường dẫn trong container, tùy quyền và cách mount.

Ví dụ:

```text
Host:       /srv/reports/today.csv
                      │
Docker: --mount type=bind,src=/srv/reports,dst=/data
                      │
Container:  /data/today.csv
```

Nếu mount có quyền ghi và tiến trình container có quyền POSIX/ACL phù hợp, thao tác sửa `/data/today.csv` có thể làm thay đổi ngay file `/srv/reports/today.csv`. Thay container hoặc rebuild image **không khôi phục** nội dung gốc của file host.

### 2.2. Sơ đồ ranh giới filesystem

```mermaid
flowchart LR
  A["Host filesystem: /srv/reports"] <--> B["Bind mount: /data"]
  B <--> C["Container process: UID/GID + permissions"]
  D["Image layers: root filesystem"] --> E["Container rootfs"]
  E --> C
  F["Host backups / other processes"] <--> A
  C --> G{"Mount và quyền thực tế"}
  G -- "rw + permitted" --> H["Host data có thể bị sửa"]
  G -- "ro hoặc deny" --> I["Ghi bị từ chối qua mount đó"]
```

Lưu ý: chế độ **read-only trên một mount** không thay đổi bản chất dữ liệu nguồn. Tiến trình host hoặc một container khác có mount đọc-ghi vẫn có thể thay đổi file; container đọc dữ liệu đó có thể quan sát phiên bản mới.

### 2.3. Điểm khác với các hình thức lưu trữ

| Cơ chế | Nguồn dữ liệu | Điều cần biết về bảo mật |
|---|---|---|
| **Container writable layer** | Layer ghi riêng của container | Thay đổi thường mất khi container bị xóa; có thể chứa dữ liệu nhạy cảm tạm thời |
| **Docker bind mount** | File/thư mục cụ thể của host hoặc máy chạy Docker daemon | Thao tác ghi hợp lệ có thể sửa dữ liệu host; cấu hình `ro` riêng |
| **Docker named volume** | Dữ liệu do Docker volume driver quản lý | Có thể sống lâu hơn container, nhưng thường không trỏ trực tiếp path tùy ý của host |
| **Docker tmpfs** | Bộ nhớ tạm trong môi trường chạy | Không lưu nội dung ổn định như file host; có giới hạn và vẫn cần quản lý secrets |
| **Kubernetes `emptyDir`** | Vùng lưu theo vòng đời Pod trên node | Chia sẻ giữa container trong Pod; xóa khi Pod bị loại bỏ, không phải backup bền |
| **Kubernetes `hostPath`** | Đường dẫn trên node chạy Pod | Rủi ro host giống bind mount; có thêm nguy cơ đa node và admission |
| **PVC + CSI** | Persistent storage theo driver/storage class | Có thể tạo tách biệt host path, hỗ trợ access mode/snapshot/permission tùy driver |

**Không nhầm “named volume” với “không thể ảnh hưởng host”.** Dữ liệu volume vẫn được lưu ở đâu đó, có thể dùng chung, bị sửa/xóa hoặc bị lộ nếu quyền Docker/storage quá rộng. Điểm khác là bind mount cho phép chỉ trực tiếp tới một đường dẫn host hiện có, dễ chạm dữ liệu hệ thống ngoài ý định.

### 2.4. Một bind mount che khuất dữ liệu đã nằm trong image

Giả sử image có file `/app/config.yaml`. Khi mount một thư mục host lên `/app`, nội dung `/app` trong image bị **che khỏi góc nhìn container ở đường dẫn đó**, không phải bị xóa khỏi image layer. Nếu thư mục host thiếu file cần thiết, ứng dụng có thể báo lỗi dù image ban đầu có file.

Rủi ro bổ sung: mount host vào đường dẫn chứa binary, thư viện hoặc config mà ứng dụng tin cậy có thể thay đổi **hành vi khi chạy** mà không cần build lại image. Image digest vẫn bất biến nhưng nguồn dữ liệu hoặc file thực thi được sử dụng từ mount có thể đã đổi.

## 3. Mặc định đọc-ghi và các tùy chọn Docker

### 3.1. Cú pháp `--mount`

Ví dụ minh họa; các đường dẫn nguồn phải do người vận hành sở hữu và đã kiểm tra:

```bash
docker run --rm \
  --mount "type=bind,src=/path/on/host,dst=/data" \
  alpine:3.23 \
  sh -c 'ls -la /data'
```

Với Docker bind mount thông thường, nếu không chỉ định `readonly` thì mount **đọc-ghi theo mặc định**, nhưng điều đó không bảo đảm tiến trình được ghi: quyền Linux, mount, SELinux và các lớp khác vẫn có thể từ chối.

Dùng mount chỉ đọc:

```bash
docker run --rm \
  --mount "type=bind,src=/path/on/host,dst=/data,readonly" \
  alpine:3.23 \
  sh -c 'ls -la /data'
```

### 3.2. Cú pháp `-v`/`--volume`

```bash
# Đọc-ghi theo mặc định khi permission cho phép:
docker run --rm -v "/path/on/host:/data" alpine:3.23 ls /data

# Chỉ đọc qua mount này:
docker run --rm -v "/path/on/host:/data:ro" alpine:3.23 ls /data
```

Điểm khác quan trọng: với bind mount, `-v` có thể **tự tạo thư mục nguồn nếu đường dẫn nguồn chưa tồn tại** (dễ che lỗi gõ path), còn `--mount type=bind` thông thường báo lỗi nếu source không tồn tại, trừ những tùy chọn có hỗ trợ tạo source trong phiên bản phù hợp. Trong production, nên kiểm tra path đã có, loại file/dir mong muốn, owner, symlink và tính bất biến trước khi chạy container.

Không gắn `/`, `/etc`, `/root`, thư mục kubelet, thư mục credential hay runtime socket chỉ để thử cú pháp. Bài lab sau sử dụng **thư mục ngẫu nhiên được tạo riêng**.

### 3.3. Read-only ở mount khác root filesystem read-only

| Cấu hình | Phạm vi | Không bảo đảm |
|---|---|---|
| Docker `--read-only` | Root filesystem image trong container | Mọi bind mount/named volume đều chỉ đọc |
| Docker `--mount ...,readonly` | Một bind mount cụ thể | Các mount khác, host hoặc container khác không sửa file |
| Docker `-v source:target:ro` | Một bind mount cụ thể | Nguồn không đổi từ phía host |
| Kubernetes `readOnlyRootFilesystem: true` | Root filesystem của container | `hostPath`/PVC/`emptyDir` tự chuyển sang read-only |
| Kubernetes `volumeMounts[].readOnly: true` | Mount tương ứng trong container đó | Container khác trong Pod không có mount đọc-ghi |
| App dùng `O_RDONLY` khi mở file | Một thao tác mở file | Ứng dụng/process khác không dùng quyền ghi |

**Quy tắc:** nếu dữ liệu host chỉ là input, khai báo mount **read-only ngay tại volumeMount**; nếu container cần ghi, chọn một thư mục/volume riêng đã được thiết kế cho output. Root filesystem read-only là lớp bổ sung.

### 3.4. Bind propagation và nested mount

Một mount có thể chịu thiết lập **mount propagation** (private/shared/slave và các biến thể recursive). Docker thường dùng chế độ cách ly phù hợp cho bind mount thông thường; Kubernetes cũng có `mountPropagation` và các yêu cầu cấp quyền tùy chế độ.

**Không bật propagation rộng nếu không có nhu cầu chuyên biệt.** Cho phép mount tạo bên trong container phản ánh về host có thể mở rộng ảnh hưởng ngoài việc sửa file. Các công cụ đặc biệt như storage daemon, CSI hoặc node agents có thể cần propagation; chúng phải được kiểm duyệt riêng, không dùng cho ứng dụng nghiệp vụ thường.

Hành vi recursive read-only cho nested mounts phụ thuộc kernel và runtime. Không kết luận “mount ngoài read-only nên mọi submount chắc chắn read-only” khi chưa kiểm chứng bằng runtime thực tế và tài liệu phiên bản đang dùng.

## 4. Quyền thực tế: UID/GID, ACL, SELinux và namespace

### 4.1. Kernel kiểm tra quyền theo ID số

Bind mount không đổi ownership của file host theo cách có thể suy đoán từ tên user trong container. Tiến trình thường bị kiểm tra theo **UID, GID, supplementary groups và ACL/mode** của filesystem. Ví dụ:

```text
Host source:  /srv/reports       owner=1000:1000  mode=0700
Container:    UID=10001          GID=10001
Bind mount:   /data             mode=rw

=> Tiến trình UID 10001 thường không ghi được /data trên Linux POSIX
   nếu không có ACL/mapping/quyền đặc biệt khác.
```

Mount đánh dấu `rw` chỉ nói **không có giới hạn read-only từ mount đó**; nó không tự bỏ kiểm tra permission của filesystem.

### 4.2. Các yếu tố có thể đổi kết quả

- **User namespaces/userns-remap:** UID 0 trong container có thể ánh xạ thành UID không phải 0 trên host; số nhìn thấy khác nhau giữa hai namespace.
- **Rootless container runtime:** daemon chạy không cần root host, nhưng quyền host file vẫn cần xác minh; không tự bảo đảm mọi bind mount an toàn.
- **Docker Desktop:** file sharing qua VM hoặc backend hệ điều hành có semantics UID/ACL khác Linux native.
- **Supplementary groups:** GID phụ có thể khiến process được đọc/ghi file thuộc nhóm đó.
- **ACL:** có thể cấp quyền khác so với bit mode `rwx` hiển thị đơn giản.
- **SELinux/AppArmor:** bảo vệ bắt buộc có thể từ chối dù UID/mode cho phép.
- **NFS/remote filesystem:** root squash, server ACL, permission mapping và mount options ảnh hưởng quyền.
- **Host filesystem read-only:** mount cấp trên hoặc backend storage có thể làm mọi ghi thất bại.
- **Capabilities:** quyền đặc biệt có thể vượt một số kiểm tra theo policy/kernel.

### 4.3. Tại sao `chmod 777` và `chown -R` nguy hiểm?

Giải quyết lỗi `Permission denied` bằng `chmod -R 777 /host/shared` có thể mở quyền ghi cho user/container khác trên host. Dùng `chown -R` vào source path đang chia sẻ có thể đổi ownership của dữ liệu thuộc dịch vụ khác hoặc ảnh hưởng backup/agent.

Cách sửa ưu tiên:

1. Dùng mount chỉ đọc nếu ứng dụng không cần ghi.
2. Tách output thành volume/dir riêng với quyền owner/group hẹp.
3. Chọn UID/GID phù hợp bằng `USER` hoặc `runAsUser/runAsGroup`.
4. Cấp quyền bằng ACL hoặc group đã được thiết kế, **không world-writable**.
5. Kiểm tra các chính sách SELinux/CSI và mapping trước khi sửa owner.
6. Nếu phải di chuyển dữ liệu/đổi permission, đánh giá phạm vi, snapshot/backup, downtime và ứng dụng khác.

### 4.4. Đặc biệt cẩn trọng với relabel SELinux

Trên hệ có SELinux, Docker cung cấp một số tùy chọn relabel bind volume như `:z` hoặc `:Z` trong cú pháp `-v`. Relabel có thể thay đổi nhãn bảo mật **trên file host**, không chỉ metadata trong container. Không thử relabel thư mục hệ thống hoặc dữ liệu dùng chung. Chỉ áp dụng trong thư mục lab hoặc tài nguyên đã được administrator phê duyệt và biết rõ tác động.

## 5. Mô hình đe dọa cho bind mount và hostPath

### 5.1. Những đường dẫn có mức rủi ro cao

| Loại đường dẫn | Rủi ro khi mount vào container | Hướng kiểm soát |
|---|---|---|
| Source code/workspace CI | Sửa mã, artifact hoặc cấu hình trước build; ảnh hưởng tính toàn vẹn | Dùng checkout read-only cho job không build; workspace riêng |
| Thư mục cấu hình host | Sửa cấu hình hệ thống, agent, service | Không mount nếu không cần; cấu hình qua API được phân quyền |
| Thư mục SSH/certificate/secrets | Đọc private key/token, rò thông tin nhạy cảm | Dùng secret store/mount tối thiểu; không gắn thư mục gốc |
| Log trên host | Đọc log có PII/credential, xóa/sửa dấu vết | Log collector ít quyền, append-only/agent được kiểm soát |
| Thư mục container runtime/kubelet | Tác động container, node và các workload khác | Hạn chế tuyệt đối cho ứng dụng thường; policy cho system agents |
| Socket Docker/containerd | Truy cập API quản lý container/host | Không cấp cho app không tin cậy; dùng API proxy có quyền hẹp nếu bắt buộc |
| Dữ liệu backup/snapshot | Sửa/xóa bản sao phục hồi hoặc che dấu ransomware | Tách miền quyền; backup immutable/offline khi phù hợp |
| Persistent data dùng chung | Ghi đè file của dịch vụ/tenant khác | Tách volume, ACL, unique UID/GID và kiểm toán |
| Paths thực thi/binary/config trong app | Thay hành vi ứng dụng không qua rebuild | Read-only và allowlist file được mount |

### 5.2. Read-only socket mount không biến API thành read-only

Một sai lầm nguy hiểm:

```text
-v /var/run/docker.sock:/var/run/docker.sock:ro
```

Đây **không phải một thiết kế an toàn để chỉ đọc Docker API**. Read-only mount tác động lên filesystem view, còn một tiến trình có quyền kết nối tới Unix socket vẫn có thể gửi các request API có tác dụng **tạo/sửa/xóa** tài nguyên Docker tùy phân quyền daemon. Socket hoặc endpoint quản lý container có thể tương đương đặc quyền host.

**Không dùng socket mount, kể cả `:ro`, trong bài lab.** Trong CI nếu cần build image, ưu tiên kiến trúc build tách biệt, identity và API có phạm vi cụ thể thay vì mount toàn bộ daemon socket vào workload không tin cậy.

### 5.3. Tấn công không nhất thiết cần UID 0

Một tiến trình UID 10001 có thể sửa file host nếu:

- Directory hoặc file host thuộc chính UID 10001.
- Group/ACL cho phép ghi.
- Mount `rw` và filesystem cho phép thao tác.
- Có khả năng ghi vào data thuộc tenant khác do chia sẻ GID hoặc thiết lập permission rộng.

Do đó **non-root không thay thế read-only mount, tách dữ liệu và admission policy**. Chữ ký image, scanner CVE và read-only root filesystem cũng không thay quyền hostPath.

## 6. Sửa dữ liệu trên host khác với sửa image như thế nào?

| Tiêu chí | Image layer | Writable container layer | Bind mount đọc-ghi |
|---|---|---|---|
| Dữ liệu tồn tại ở đâu? | Registry và layer content-addressed | Storage runtime cho container | Nguồn filesystem host/VM |
| Sửa file làm image digest đổi? | Không thể sửa image đã phát hành tại chỗ | Không | Không |
| Container bị xóa thì thay đổi mất? | Image không bị sửa | Thường mất theo lifecycle container | **Thường vẫn còn trên host** |
| Ứng dụng khác có thể thấy thay đổi? | Chỉ khi dùng image khác | Thường không trực tiếp | Có, nếu cùng nguồn dữ liệu |
| Chính sách giảm rủi ro | Image signing, build provenance | Read-only rootfs, ephemeral layout | Mount read-only, permissions, tách nguồn, backups/audit |
| Cần khôi phục thế nào? | Redeploy image được tin | Recreate container | Restore/sửa **dữ liệu host** và kiểm tra integrity |

**Tình huống:** một chương trình ghi đè file host chứa cấu hình. Rebuild image ứng dụng có chữ ký giống trước vẫn không đưa file host về trạng thái cũ. Kiểm soát chuỗi cung ứng và kiểm soát lưu trữ là **hai phạm vi khác nhau**.

## 7. Docker Compose: một cấu hình nguy hiểm và bản khắc phục

### 7.1. Mẫu dễ bị lạm dụng

```yaml
# MINH HỌA RỦI RO - không triển khai production.
services:
  report-viewer:
    image: example.invalid/report-viewer:demo
    volumes:
      - /srv/reports:/data
```

Mặc định mount có thể **đọc-ghi**. Nếu ứng dụng chỉ cần đọc báo cáo, đây là quyền dư thừa. Tag có thể thay đổi; cấu hình không nêu UID/GID, seccomp, capability, source path kiểm soát hoặc thư mục output riêng.

### 7.2. Mẫu giảm đặc quyền

```yaml
# CẤU HÌNH THAM KHẢO; điều chỉnh image/digest, UID và paths thật.
services:
  report-viewer:
    image: registry.example.invalid/report-viewer@sha256:<approved-digest>
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    volumes:
      - type: bind
        source: /srv/reports/input
        target: /data/input
        read_only: true
      - type: volume
        source: report-output
        target: /data/output
    tmpfs:
      - /tmp

volumes:
  report-output: {}
```

Đây là **mẫu cấu hình**: digest placeholder không chạy được; ứng dụng phải hỗ trợ rootfs chỉ đọc và có permission phù hợp với `report-output`. Named volume có thể cần khởi tạo ownership cho UID 10001 theo runtime/driver. Muốn bảo vệ output bền vững, phải có backup/ACL/retention riêng, không dựa vào việc dùng volume thay bind.

### 7.3. Khi nào buộc phải mount đọc-ghi?

Một số workload như local file watcher, backup agent, media processor hoặc build job cần ghi dữ liệu lưu lâu. Khi ấy:

- Chỉ mount **thư mục hẹp** dành riêng cho workload, không mount thư mục cha chứa nhiều project.
- Không cho runtime socket/host root được gắn cùng workload.
- Chạy UID/GID riêng, dùng ACL/mode phù hợp, giới hạn loại file/action ở cấp ứng dụng.
- Áp quota/resource limits, retention, snapshots và điều tra thay đổi.
- Cân nhắc API/CSI/mạng storage thay vì direct hostPath khi có lựa chọn.
- Chỉ chấp nhận read-write sau review và có owner kiểm soát.

## 8. Kubernetes hostPath: ranh giới giữa Pod và node

### 8.1. `hostPath` là gì?

Kubernetes `hostPath` mount một file hoặc directory **từ node nơi Pod chạy** vào container. Nó giống bind mount về ảnh hưởng lên filesystem, nhưng thêm một số đặc thù:

- File path thuộc **node thực thi Pod**, không phải máy đang chạy `kubectl`.
- Pod được scheduler đặt sang node khác có thể thấy **dữ liệu khác** hoặc path không tồn tại.
- Kubelet/storage/runtime quản lý mount; quyền vẫn phụ thuộc host filesystem và security context.
- Nếu một Pod có quyền ghi hostPath, nội dung node có thể bị thay đổi vượt vòng đời Pod.
- Bất kỳ container nào mount cùng hostPath với quyền phù hợp có thể đọc/ghi dữ liệu host, kể cả sidecar hoặc init container.

### 8.2. Manifest rủi ro

```yaml
# MINH HỌA RỦI RO - không triển khai.
apiVersion: v1
kind: Pod
metadata:
  name: risky-pod
spec:
  containers:
    - name: app
      image: example.invalid/myapp:demo
      volumeMounts:
        - name: host-data
          mountPath: /data
  volumes:
    - name: host-data
      hostPath:
        path: /srv/shared
        type: Directory
```

Vì `volumeMounts.readOnly` không khai báo, mount có thể được **đọc-ghi theo mặc định**, nếu quyền khác cho phép. `hostPath.type: Directory` chỉ đòi hỏi nguồn là một thư mục tồn tại; **không phải chính sách chỉ đọc**.

### 8.3. Biến thể chỉ đọc để hiểu cấu hình

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: readonly-reference
  namespace: lab-only
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: alpine:3.23
      command: ["/bin/sh", "-c", "cat /host-data/sample.txt; exec sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: data
          mountPath: /host-data
          readOnly: true
  volumes:
    - name: data
      hostPath:
        path: /tmp/owned-hostpath-lab
        type: Directory
```

Đây là ví dụ **chỉ dành cho node/namespace lab đã chuẩn bị**, không áp dụng vào production. `readOnly: true` hạn chế ghi **qua mount này**; không ngăn host hoặc Pod khác đổi nội dung. Với ứng dụng thực, nên **thay hostPath bằng ConfigMap, Secret, `emptyDir` hoặc PVC/CSI** phù hợp hơn.

### 8.4. Các giá trị `hostPath.type`

| Loại | Ý nghĩa chính | Lưu ý bảo mật |
|---|---|---|
| `Directory` | Source phải là thư mục có sẵn | Không tự cấp quyền ghi hoặc bảo vệ khỏi path nhạy cảm |
| `DirectoryOrCreate` | Tạo thư mục trên node nếu chưa tồn tại | Có thể làm phát sinh state trên host; kiểm tra owner/mode ban đầu |
| `File` | Source phải là file có sẵn | Một file config/secret nhạy cảm vẫn nguy hiểm |
| `FileOrCreate` | Tạo file trên node nếu chưa tồn tại | Không tạo thư mục cha; phải kiểm tra đường dẫn |
| `Socket` | Source là Unix domain socket | Có thể mở API host/runtime nguy hiểm |
| `CharDevice` / `BlockDevice` | Source là thiết bị host | Tăng phạm vi tiếp xúc thiết bị, cần đặc quyền/policy phù hợp |
| `Unset` | Không kiểm tra type theo dạng đã khai báo | Khó đảm bảo đường dẫn đúng kỳ vọng |

Với `DirectoryOrCreate` hoặc `FileOrCreate`, dữ liệu host có thể được tạo ngoài ý định. Trong môi trường thật, phải xem **ai có quyền tạo Pod với hostPath**, ai kiểm soát path và liệu policy có chặn symlink/subPath/host file system sensitive paths không.

### 8.5. `fsGroup` không tự giải quyết mọi hostPath

Kubernetes `fsGroup` có tác dụng trên một số loại volume/driver, nhưng **không nên giả định `hostPath` tự động đổi owner/permission giống PVC có CSI hỗ trợ**. Một hostPath owner root:root mode 0700 thường vẫn không ghi được đối với UID 10001 nếu không có quyền phù hợp.

Không dùng init container root với `chown -R` toàn bộ hostPath như giải pháp mặc định. Điều đó có thể gây sửa quyền host ngoài phạm vi và tạo thêm bề mặt tấn công. Nếu một workload bắt buộc ghi hostPath, cần chuẩn bị thư mục hẹp từ phía node theo quy trình được kiểm soát, có ACL/UID mapping/backup và rollback.

## 9. Tại sao một Pod có hostPath có thể nguy hiểm dù không privileged?

### 9.1. Quyền file và quyền node khác nhau

Pod không privileged và UID khác 0 vẫn có thể sửa một host directory nếu chủ sở hữu/GID/ACL/mode cho phép. Ngược lại, việc không thể sửa một file cụ thể không chứng minh toàn bộ hostPath an toàn: các file khác trong cùng thư mục có thể có quyền mở hơn; cấu hình có thể thay đổi giữa node.

### 9.2. Một số tổ hợp nguy hiểm

- `hostPath` trỏ vào runtime socket, dù mount chỉ đọc.
- `hostPath` chứa file cấu hình được daemon host hoặc node agent tự động nạp.
- HostPath đọc-ghi trỏ thư mục log có thể xóa/ghi lại dấu vết.
- `hostNetwork` + `hostPath` + `privileged` kết hợp có thể làm mất nhiều lớp cách ly.
- Sidecar log agent chạy UID0, mount read-write cùng dữ liệu dù app chính đã non-root.
- Init container dùng quyền rộng để `chown -R` hoặc sửa config trước khi app khởi động.
- `mountPropagation: Bidirectional` trong agent đặc quyền khi không kiểm soát chặt.
- Thư mục `subPath` hoặc path được sinh từ đầu vào không tin cậy mà admission chỉ kiểm chuỗi prefix.

Đừng sử dụng `hostPath` như cơ chế cung cấp secret, Docker daemon quyền rộng hoặc sửa cấu hình node cho ứng dụng nghiệp vụ.

### 9.3. Read-only không giải quyết rủi ro đọc dữ liệu

Mount đọc-only vẫn cho phép đọc **mọi file mà tiến trình được phép đọc** trong phạm vi path. Nếu path chứa private key, thông tin cá nhân, log chứa token hoặc cấu hình nhạy cảm, chỉ đọc không bảo đảm bí mật. Cần **tránh mount dữ liệu nhạy cảm**, chọn path tối thiểu và kiểm soát UID/GID/ACL.

## 10. Chính sách Kubernetes ngăn hostPath không cần thiết

### 10.1. Pod Security Standards

Ở các mức Pod Security Standards, **Baseline** và **Restricted** không cho phép sử dụng `hostPath` theo kiểm soát volume được định nghĩa cho chúng. Các workload hệ thống cần hostPath có thể thuộc namespace/cơ chế exception riêng; không dùng exception rộng cho mọi ứng dụng.

Lưu ý: Pod Security Admission hoạt động theo cấu hình/nhãn namespace và chế độ **enforce/audit/warn**. Nếu cluster chỉ bật `warn` hoặc `audit`, manifest vi phạm có thể vẫn được tạo. Cần xác minh policy đang ở **enforce** nơi cần ngăn việc mount.

### 10.2. Policy-as-code với yêu cầu tối thiểu

```yaml
# PSEUDOCODE POLICY - KHÔNG phải Kyverno/Gatekeeper manifest thực thi.
hostFilesystemPolicy:
  default:
    allowHostPath: false
  exceptions:
    - namespace: system-agents
      serviceAccount: approved-node-collector
      allowedPaths:
        - exact: /var/log/approved-app
          readOnly: true
      require:
        - reviewedWorkloadIdentity
        - dedicatedNodePool
        - noPrivilegedUnlessExplicitlyApproved
  deny:
    - containerRuntimeSockets
    - hostRootFilesystemMount
    - unreviewedMountPropagation
  audit:
    - podUid
    - node
    - path
    - volumeMountReadOnly
    - actor
```

Đây là **ý tưởng chính sách**, không có tác dụng nếu dán vào Kubernetes. Khi triển khai với Kyverno, Gatekeeper, CEL hoặc engine khác phải dùng schema được hỗ trợ, unit/integration test, xét các loại workload/controller và cách xử lý exceptions. Kiểm tra path exact/realpath/symlink và loại mount trong điều kiện thực tế, không dùng regex prefix quá rộng như `/var/log.*` mà không đánh giá subpaths.

### 10.3. Kiểm tra nhiều container và template

Một Pod có `containers`, `initContainers` và `ephemeralContainers`; mỗi container có `volumeMounts` riêng, nơi `readOnly` có thể khác nhau. Trong Deployment/CronJob, khối PodSpec nằm trong template; phải kiểm tra cả **mẫu sẽ tạo Pod mới**, không chỉ Pod hiện tại.

**Ví dụ:** cùng một volume `hostPath` được mount `readOnly: true` vào app nhưng mount đọc-ghi vào sidecar. Kết luận “Pod chỉ đọc host” là **sai**. Chính sách phải kiểm từng đường dẫn mount của từng container, đồng thời xác định những container nào được phép sử dụng `hostPath`.

## 11. Kiểm tra mount ở runtime thay vì chỉ tin manifest

### 11.1. Những mức bằng chứng cần đối chiếu

| Mức | Nguồn | Trả lời câu hỏi |
|---|---|---|
| **Image config** | `docker image inspect`, Dockerfile | Image có khai báo user/rootfs thế nào? |
| **Container spec** | `docker inspect`, Compose config | Host source, container destination và `RW` được cấu hình ra sao? |
| **Kubernetes PodSpec** | `volumes.hostPath` và từng `volumeMounts` | Có mount host path? Container nào đọc-ghi? |
| **Mount table thực tế** | `/proc/self/mountinfo`, `findmnt`, runtime mount inspection | Kernel đang trình bày mount nào và flags nào? |
| **File permission** | `stat`, ACL và SELinux label | UID/GID của process có được thao tác trên path không? |
| **Functional probe an toàn** | Test trong directory riêng có kiểm soát | Ghi có thực sự thay đổi file host? |
| **Audit/telemetry** | Host file integrity/audit logs, container event, CI/runbook | Ai, từ container/node nào, đã sửa cái gì và khi nào? |

Không nên chỉ nhìn `readOnlyRootFilesystem: true` rồi kết luận host path an toàn. Phải kiểm tra **flags mount của chính hostPath** và quyền của **từng tiến trình**.

### 11.2. Docker: xem cấu hình thực tế

Với container đã được tạo có tên `secure-bind-lab`:

```bash
docker inspect secure-bind-lab \
  --format '{{range .Mounts}}{{.Type}} {{.Source}} => {{.Destination}} RW={{.RW}}{{println}}{{end}}'

docker inspect secure-bind-lab \
  --format 'User={{.Config.User}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'
```

Đầu ra `RW=true` là dấu hiệu mount được cấu hình đọc-ghi; không tự chứng minh UID của ứng dụng có quyền ghi. `RW=false` chỉ chứng minh phạm vi bind mount được runtime cấu hình read-only.

Khi có quyền debug trong container lab:

```bash
id
grep -E '^(Uid|Gid|Groups|CapEff|NoNewPrivs):' /proc/self/status
cat /proc/self/mountinfo
stat -c '%a %u:%g %n' /data
```

**Lưu ý:** `/proc/self/mountinfo` có nhiều dòng và là ảnh chụp của mount namespace của process đang đọc. Dùng `findmnt -T /data` trên môi trường có util-linux nếu muốn tóm tắt; không phải image distroless nào cũng có công cụ này. Khi cần đánh giá process ứng dụng khác shell debug, kiểm tra đúng PID/mount namespace của nó.

### 11.3. Kubernetes: kiểm tra Pod đang chạy

```bash
ns="payments"
pod="api-abc123"

kubectl -n "$ns" get pod "$pod" -o json \
  | jq '{
      node: .spec.nodeName,
      podSecurityContext: .spec.securityContext,
      hostVolumes: [(.spec.volumes // [])[]
        | select(.hostPath != null)
        | {name, hostPath}],
      containerMounts: [(.spec.containers // [])[]
        | {name, securityContext, volumeMounts}],
      initContainerMounts: [(.spec.initContainers // [])[]
        | {name, securityContext, volumeMounts}]
    }'
```

Thay namespace và pod bằng giá trị thực được phép truy cập. Lệnh **chỉ đọc** đối tượng API. Nếu Pod nằm trên node khác, path `hostPath` là path của **node đó** chứ không phải máy quản trị.

Để điều tra chính xác cần kiểm tra cả `ephemeralContainers` nếu có, và kiểm tra các controller template tạo Pod mới. API PodSpec chỉ mô tả mong muốn; mount table trên process/runtime có thể bổ sung bằng chứng về enforcement.

### 11.4. Kiểm tra khả năng ghi đúng phạm vi

Một thử nghiệm an toàn phải:

1. Dùng path **được tạo riêng và có thể dọn**, không chứa secrets hay file production.
2. Tạo một file mẫu trước khi mount và ghi checksum/owner/mode.
3. Chạy container bằng UID/GID đã chọn.
4. Thử sửa đúng **file lab**, kiểm tra thay đổi từ host.
5. Thử lại qua mount read-only và yêu cầu thao tác bị từ chối.
6. Kiểm tra liệu có đường mount khác cấp quyền ghi vào cùng nguồn không.
7. Ghi kết quả, dọn đúng tài nguyên do bài lab tạo.

**Không thực hiện thử `touch`/`rm`/`chmod` với `/etc`, `/var/lib/kubelet`, runtime socket, thư mục backup hay dữ liệu người dùng thật.**

## 12. Thực hành A — Docker bind mount có thể sửa ngay file host

**Mục tiêu:** quan sát trực tiếp sự khác nhau giữa image filesystem và bind source trên host. Bài lab chỉ dùng một thư mục tạm và một file giả do người học tạo; không dùng production mount.

**Điều kiện:** máy lab có Docker CLI/Engine, Bash, image Alpine được phép pull. Trên Linux native không có userns mapping phức tạp, bài kiểm tra dùng host UID/GID thường có kết quả rõ. Docker Desktop/rootless có thể có khác biệt; nếu vậy ghi nhận thay vì mở rộng quyền toàn host.

### 12.1. Tạo source trên host

```bash
set -euo pipefail
umask 077

lab_dir="$(mktemp -d)"
printf 'ORIGINAL_HOST_CONTENT\n' > "$lab_dir/report.txt"

printf 'Source: %s\n' "$lab_dir"
stat -c '%a %u:%g %n' "$lab_dir" "$lab_dir/report.txt"
sha256sum "$lab_dir/report.txt"
```

Kỳ vọng thư mục tạm có quyền hẹp và file `report.txt` chứa nội dung mẫu. Các lệnh không yêu cầu `sudo` hoặc thay đổi dữ liệu hệ thống.

### 12.2. Mount đọc-ghi và thay đổi file từ container

```bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --mount "type=bind,src=$lab_dir,dst=/data" \
  alpine:3.23 \
  sh -c 'id; printf "CHANGED_BY_CONTAINER\n" > /data/report.txt'

cat "$lab_dir/report.txt"
sha256sum "$lab_dir/report.txt"
```

**Kỳ vọng trên môi trường Linux phù hợp:** file host hiển thị `CHANGED_BY_CONTAINER` và checksum khác ban đầu. Không có thao tác rebuild/push image nào. Tiến trình có thể không phải root nhưng vẫn sửa file vì UID/GID nguồn khớp và mount đọc-ghi.

Nếu lệnh thất bại với `Permission denied`, kiểm tra UID mapping, share permission, SELinux, rootless settings và path; không dùng `chmod 777` hoặc `--privileged` để ép bài lab PASS.

### 12.3. Root filesystem chỉ đọc **không** khiến bind mount chỉ đọc

```bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --read-only \
  --mount "type=bind,src=$lab_dir,dst=/data" \
  alpine:3.23 \
  sh -c 'printf "WRITTEN_WITH_READONLY_ROOTFS\n" > /data/report.txt'

cat "$lab_dir/report.txt"
```

Kỳ vọng file host đổi lần nữa, dù container có `--read-only`. Lý do: root filesystem của image chỉ đọc, nhưng `/data` là một **bind mount riêng đang đọc-ghi**. Đây là lỗi thiết kế cần được nhận ra trong review bảo mật.

### 12.4. Đổi mount sang read-only và thử ghi

```bash
if docker run --rm \
     --user "$(id -u):$(id -g)" \
     --cap-drop=ALL \
     --security-opt no-new-privileges \
     --read-only \
     --mount "type=bind,src=$lab_dir,dst=/data,readonly" \
     alpine:3.23 \
     sh -c 'printf "SHOULD_NOT_WRITE\n" > /data/report.txt'; then
  echo "FAIL: a read-only bind mount accepted a write"
else
  echo "PASS: write denied by the read-only bind mount"
fi

cat "$lab_dir/report.txt"
```

**Kỳ vọng:** PASS và nội dung file host vẫn là `WRITTEN_WITH_READONLY_ROOTFS` từ bước 12.3. Nếu kết quả khác, xem log lỗi và cấu hình Docker; đừng chỉ kiểm tra exit code mà bỏ qua nội dung.

Đọc dữ liệu vẫn được phép nếu mode/ACL cho phép. Read-only mount không che dữ liệu nhạy cảm; chỉ hạn chế ghi qua đường mount đó.

### 12.5. Dọn lab

```bash
test -n "$lab_dir" && test -d "$lab_dir"
test -f "$lab_dir/report.txt"
rm -r -- "$lab_dir"
```

Chỉ xóa directory do `mktemp -d` tạo. Không chạy `docker system prune` và không dùng dữ liệu thật. Bài lab dùng `--rm` nên container của từng lần chạy được Docker loại bỏ khi kết thúc.

### 12.6. Tiêu chí PASS

| Kiểm tra | PASS khi | Kết luận |
|---|---|---|
| Source path tách biệt | `mktemp -d` đã tạo path hẹp, không có file thật | Lab không ảnh hưởng production |
| RW mount | Container sửa được file mẫu, host thấy nội dung mới | Có khả năng sửa host |
| UID/GID | `id` thể hiện identity được dùng và quyền phù hợp | Non-root không đồng nghĩa read-only |
| Read-only rootfs | Vẫn ghi vào bind RW | `--read-only` không bảo vệ bind mount riêng |
| Read-only bind | Ghi bị từ chối, file host không đổi | Mount đã giới hạn ghi qua đường đó |
| Cleanup | Directory lab được xóa | Không bỏ lại dữ liệu thử |

## 13. Thực hành B — Kiểm tra cấu hình Docker và quyền mà không sửa dữ liệu thật

**Mục tiêu:** xem metadata mount trước khi cho phép workload khởi động. Không mount socket, thư mục hệ thống hoặc dữ liệu nhạy cảm.

### 13.1. Tạo container chỉ đọc để kiểm tra

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"
printf 'LAB_INPUT_ONLY\n' > "$lab_dir/input.txt"

docker create \
  --name secure-bind-lab \
  --user "$(id -u):$(id -g)" \
  --read-only \
  --mount "type=bind,src=$lab_dir,dst=/data,readonly" \
  alpine:3.23 \
  sleep 30

docker inspect secure-bind-lab \
  --format '{{range .Mounts}}{{.Type}} {{.Source}} -> {{.Destination}} RW={{.RW}}{{println}}{{end}}'

docker inspect secure-bind-lab \
  --format 'User={{.Config.User}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'
```

Kỳ vọng mount type `bind`, destination `/data`, `RW=false`, rootfs readonly. Vì dùng `docker create`, container **chưa được khởi chạy**; đây là bài kiểm tra cấu hình. Tên container phải chưa bị workload khác dùng; nếu có, dừng để đổi tên lab chứ không `docker rm -f` container của người khác.

### 13.2. Phân biệt `RW=false` và toàn bộ quyền an toàn

Ngay cả khi `RW=false`:

- Dữ liệu nhạy cảm vẫn có thể bị đọc.
- File host có thể bị người khác sửa trong lúc container chạy.
- Container khác có thể mount cùng source dưới dạng RW.
- Socket/thiết bị mount read-only vẫn có thể tạo đường truy cập API nguy hiểm.
- Root filesystem của image có thể chứa bí mật/build artifacts hoặc capabilities không mong muốn.

Vì vậy một admission check chỉ `RW=false` là **chưa đủ**; phải xét **source path, loại source, chủ thể, danh tính và mục đích sử dụng**.

### 13.3. Dọn lab

```bash
docker rm secure-bind-lab
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

Không xóa container cùng tên nếu không chắc đó là container lab do mình tạo.

## 14. Thực hành C — HostPath trên cụm Kubernetes dùng riêng

**Mục tiêu:** chứng minh thao tác ghi qua `hostPath` có thể tồn tại trên node sau khi container bị thay, và một container khác mount cùng source với `readOnly: true` không được ghi qua mount đó.

**An toàn bắt buộc:** chỉ dùng một cụm **kind một node, dùng riêng để học** hoặc một cluster lab cô lập với đường dẫn node đã được người quản trị phê duyệt. Không làm trên production/staging dùng chung. Bài lab yêu cầu có quyền tạo `hostPath`; nhiều cluster thực thi Pod Security Baseline/Restricted sẽ **từ chối đúng thiết kế**. Không tắt policy trên cluster dùng chung để ép bài PASS.

### 14.1. Chuẩn bị path trên node kind lab

Giả sử node container của kind có tên `kind-control-plane` (tên thực tế tùy cấu hình; kiểm tra trước). Việc chạy lệnh bên dưới **tác động lên filesystem của node container kind**, không phải tự động lên máy quản trị chạy `kubectl`.

```bash
kubectl get nodes -o wide

# Chỉ chạy khi kind-control-plane là node của cluster lab do bạn sở hữu.
docker exec kind-control-plane sh -c '
  mkdir -p /tmp/secure-bind-hostpath-lab
  chown 10001:10001 /tmp/secure-bind-hostpath-lab
  chmod 0700 /tmp/secure-bind-hostpath-lab
'

kubectl create namespace secure-bind-lab
```

Directory riêng chỉ phục vụ lab. Dùng `chown` vào **đúng** `/tmp/secure-bind-hostpath-lab` trong kind node đã sở hữu; không sửa path host của cluster khác. Nếu một instance kind hiện có dùng tên node khác hoặc có chính sách admission từ chối hostPath, thay đổi môi trường **lab** thay vì nới policy production.

### 14.2. Pod writer: hostPath đọc-ghi có giới hạn

Lưu vào `hostpath-writer.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hostpath-writer
  namespace: secure-bind-lab
spec:
  nodeName: kind-control-plane
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: alpine:3.23
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          printf 'WRITTEN_BY_LAB_POD\n' > /host/demo.txt
          exec sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: lab-host-directory
          mountPath: /host
          readOnly: false  # Chỉ dùng trong cluster kind lab riêng
  volumes:
    - name: lab-host-directory
      hostPath:
        path: /tmp/secure-bind-hostpath-lab
        type: Directory
```

Manifest sử dụng non-root và rootfs chỉ đọc, nhưng **hostPath là RW**. Chính điều đó làm host node có thể bị sửa, không cần Pod privileged. Nếu kind cluster thực thi chính sách chống hostPath, Pod bị reject là tín hiệu bảo vệ **PASS** của chính sách, không phải lý do tắt bảo mật.

### 14.3. Apply rồi kiểm tra file trên node

```bash
kubectl apply --dry-run=client -f hostpath-writer.yaml
kubectl apply -f hostpath-writer.yaml
kubectl -n secure-bind-lab wait \
  --for=condition=Ready pod/hostpath-writer --timeout=120s

kubectl -n secure-bind-lab logs hostpath-writer -c writer

docker exec kind-control-plane \
  sh -c 'cat /tmp/secure-bind-hostpath-lab/demo.txt'
```

Kỳ vọng node kind hiển thị `WRITTEN_BY_LAB_POD`. File nằm trong filesystem node kind và **không phụ thuộc** image digest. Xóa Pod sau khi đã quan sát, file có thể vẫn còn nếu không có cơ chế cleanup riêng.

Nếu Pod không chạy, xem Kubernetes events, security policy và path ownership. Không sửa bằng `privileged: true` hoặc mount toàn bộ rootfs của node.

### 14.4. Pod reader: cùng path nhưng mount read-only

Lưu vào `hostpath-reader.yaml` sau khi writer đã tạo file:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hostpath-reader
  namespace: secure-bind-lab
spec:
  nodeName: kind-control-plane
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: reader
      image: alpine:3.23
      command: ["/bin/sh", "-c"]
      args:
        - |
          set -eu
          cat /host/demo.txt
          if touch /host/should-not-exist.txt; then
            echo 'FAIL: read-only hostPath allowed write'
          else
            echo 'PASS: write denied on read-only hostPath'
          fi
          exec sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: lab-host-directory
          mountPath: /host
          readOnly: true
  volumes:
    - name: lab-host-directory
      hostPath:
        path: /tmp/secure-bind-hostpath-lab
        type: Directory
```

```bash
kubectl apply -f hostpath-reader.yaml
kubectl -n secure-bind-lab wait \
  --for=condition=Ready pod/hostpath-reader --timeout=120s
kubectl -n secure-bind-lab logs hostpath-reader -c reader

docker exec kind-control-plane sh -c '
  test ! -e /tmp/secure-bind-hostpath-lab/should-not-exist.txt
  echo "PASS: node file was not created"
'
```

Kỳ vọng có `PASS: write denied`. Nếu `hostpath-reader` bị từ chối bởi Pod Security Admission, ghi kết quả deny và audit lý do; không hạ policy chỉ vì muốn kiểm thử.

### 14.5. Dọn Pod rồi xác nhận file host tồn tại độc lập

```bash
kubectl -n secure-bind-lab delete pod \
  hostpath-writer hostpath-reader --ignore-not-found

# Quan sát: file do Pod ghi vẫn tồn tại trên kind node.
docker exec kind-control-plane sh -c '
  cat /tmp/secure-bind-hostpath-lab/demo.txt
'
```

Sau khi xác nhận, dọn **chỉ directory lab trên kind node do bạn tạo**:

```bash
docker exec kind-control-plane sh -c '
  rm -f /tmp/secure-bind-hostpath-lab/demo.txt
  rm -f /tmp/secure-bind-hostpath-lab/should-not-exist.txt
  rmdir /tmp/secure-bind-hostpath-lab
'

# Chỉ xóa namespace nếu không có tài nguyên của người khác.
# kubectl delete namespace secure-bind-lab
```

Không dùng lệnh xóa đệ quy vào path node không thuộc lab. Nếu thư mục chứa file khác do ai đó tạo, `rmdir` nên thất bại để bạn điều tra ownership thay vì xóa bừa bãi.

### 14.6. Ma trận nghiệm thu lab C

| Kỳ vọng | Bằng chứng |
|---|---|
| Pod chạy non-root và rootfs chỉ đọc | Pod spec, log hoặc status process |
| Writer mount RW vào path riêng của node kind | `volumeMounts.readOnly: false`, event/runtime |
| Writer tạo file trên host node | `docker exec kind-control-plane cat ...` |
| Reader mount RO không ghi được | Log và không xuất hiện file thử mới |
| Xóa Pod không tự xóa file node | File còn tồn tại trước cleanup |
| Tác động chỉ trong lab | Đúng kind node, namespace và directory riêng |
| Cluster bị policy từ chối hostPath | Ghi kết quả bảo vệ, không sửa policy production |

## 15. Thực hành D — Audit hostPath trên cluster bằng lệnh chỉ đọc

**Mục tiêu:** lập danh sách các Pod đang sử dụng hostPath, phân biệt container nào có mount read-write. Bài tập chỉ dùng Kubernetes API quyền đọc, không yêu cầu truy cập node filesystem.

### 15.1. Inventory hostPath volumes

```bash
kubectl get pods -A -o json | jq -r '
  .items[] as $p
  | ($p.spec.volumes // [])[]
  | select(.hostPath != null)
  | [
      $p.metadata.namespace,
      $p.metadata.name,
      $p.spec.nodeName,
      .name,
      .hostPath.path,
      (.hostPath.type // "Unset")
    ]
  | @tsv
'
```

Đây là bản kê Pod **hiện hữu**. Nó không bao phủ Deployment/DaemonSet/CronJob template chưa tạo Pod, manifest trong GitOps hay static Pod ngoài phạm vi API bạn được phép xem. Đừng suy “không thấy hostPath” nghĩa toàn cluster không còn cấu hình nguy hiểm.

### 15.2. Inventory từng container mount cùng volume

```bash
kubectl get pods -A -o json | jq -r '
  .items[] as $p
  | ($p.spec.volumes // [])[]
  | select(.hostPath != null) as $v
  | (
      ($p.spec.containers // [])
      + ($p.spec.initContainers // [])
      + ($p.spec.ephemeralContainers // [])
    )[]
  | . as $c
  | ($c.volumeMounts // [])[]
  | select(.name == $v.name)
  | [
      $p.metadata.namespace,
      $p.metadata.name,
      $c.name,
      $v.hostPath.path,
      .mountPath,
      (.readOnly // false)
    ]
  | @tsv
'
```

Cột cuối là **readOnly tại mount của container**, không phải property duy nhất của hostPath volume. Khi thấy `false`, cần review: liệu ghi có thật sự cần, ai phê duyệt, UID/GID có thể ghi gì, và có cách dùng volume/collector ít quyền hơn không?

Nếu quyền Kubernetes RBAC không cho đọc toàn cluster, thu thập trong namespace được phép; không xin quyền admin chỉ để chạy lab. Output có thể chứa host path nhạy cảm, cần bảo vệ như thông tin cấu hình nội bộ.

### 15.3. Các tiêu chí review

- Có mount `/` hoặc directory cha bao trùm nhiều file hệ thống không?
- Có runtime socket hoặc socket Kubernetes/containerd/Docker không?
- Path có thuộc secrets, backup, logs, kubelet config, SSH keys không?
- Có container khác mount RW trong khi app chính mount RO không?
- `hostPath.type` là `DirectoryOrCreate` hoặc `FileOrCreate` tạo state mới trên node không?
- Có `mountPropagation` khác giá trị an toàn mặc định không?
- HostPath có được ràng buộc node/pool, service account và lifecycle hẹp không?
- Có tương ứng một policy exception được review, owner và expiry không?
- Container nào chạy UID0, privileged hoặc có capability mở rộng?
- File integrity và audit sự thay đổi trên host có hoạt động không?

## 16. Xử lý sự cố khi nghi container đã sửa dữ liệu host

### 16.1. Dấu hiệu cần điều tra

- File host bị đổi hash, owner/mode, mtime hoặc nội dung ngoài change window.
- Host service bị restart, báo cấu hình hỏng hoặc thiếu file sau Pod rollout.
- CI pipeline đọc source/workspace bị sửa, artifact không khớp provenance.
- Lượng file mới/xóa tăng bất thường ở directory dùng chung.
- Pod/container được thêm hostPath mới hoặc đổi `readOnly: true` sang `false`.
- Agent bảo mật hoặc audit logs bị thiếu, file log bị xoá hoặc đổi permission.

Các dấu hiệu trên không tự chứng minh tấn công. Có thể là lỗi ứng dụng/maintenance hợp lệ; cần đối chiếu thời điểm, source container, user ID, audit và bằng chứng file.

### 16.2. Runbook có phân vai

| Giai đoạn | Hành động | Tiêu chí hoàn thành |
|---|---|---|
| **Triage** | Xác định Pod UID, container ID, image digest, node, mount path, actor, thời gian | Incident record và danh sách tài sản |
| **Containment** | Ngừng tác vụ ghi nguy hiểm, khóa job/deployment có nguy cơ, hạn chế policy/credential | Không còn write path trái phép |
| **Evidence** | Bảo tồn Kubernetes audit, container logs, host audit, file metadata/hash, snapshot | Dấu thời gian, checksum và quyền truy cập evidence |
| **Impact analysis** | Rà dữ liệu bị sửa, ứng dụng host khác, backup, CI và secrets | Phạm vi affected và thời điểm nghi vấn |
| **Eradication** | Sửa Pod/Compose, gỡ mount dư thừa, giảm quyền và vá lỗi ứng dụng | Policy-as-code/test chứng minh bị chặn |
| **Recovery** | Khôi phục file từ backup sạch hoặc regenerate, xác minh owner/mode/ACL | File integrity, ứng dụng hoạt động |
| **Follow-up** | Giám sát thay đổi tương tự, review exceptions, hậu kiểm | Owner, deadline, bài học và tests |

### 16.3. Điều quan trọng khi bảo tồn bằng chứng

- Tránh chạy `docker rm -f`, garbage collection, `chmod -R` hoặc xóa thư mục ngay khi chưa xác định điều gì cần giữ.
- Chụp snapshot filesystem hoặc sao lưu bản chứng cứ theo quy trình, giữ checksum và quyền truy cập hạn chế.
- Thu thập Pod/container ID, image digest, node, volumeSource, mount flags, process UID/GID, timeline và CI release.
- Không copy private key, Secret, token hay file nhạy cảm nguyên văn vào ticket/log thông thường.
- Xác minh trạng thái backup trước khi restore; bản backup sau thời điểm bị sửa có thể đã chứa dữ liệu độc hại.

### 16.4. Khôi phục image **không** đồng nghĩa khôi phục host

Nếu source host đã bị đổi, chỉ redeploy image sạch không đủ. Phải:

1. Xác định file và trạng thái tốt gần nhất.
2. So sánh checksum, metadata, cấu hình và quyền thực thi của file host.
3. Chọn backup/snapshot sạch theo rủi ro, xem xét file đang được ứng dụng khác sử dụng.
4. Restore có kế hoạch và kiểm thử dịch vụ phụ thuộc.
5. Kiểm tra mount path/rbac/admission đã bị khóa quyền nguy hiểm trước khi cho workload hoạt động lại.
6. Theo dõi host file integrity để phát hiện sửa tiếp diễn.

## 17. Tình huống phân tích — Log collector và socket host

**Bối cảnh:** Một DaemonSet `node-log-agent` cần đọc một directory log trên node, nên cấu hình `hostPath` tới `/var/log`. Trong cùng Pod, nhóm còn mount một runtime socket để “tìm metadata container”. Log agent chạy với UID 0, và `/var/log` được mount RW nhằm sửa permission khi lỗi. Một bản cập nhật image được ký hợp lệ nhưng code có lỗi đọc/ghi file ngoài ý muốn.

### 17.1. Các câu hỏi

1. Vì sao image được ký không loại bỏ nguy cơ sửa file host?
2. `readOnlyRootFilesystem: true` có bảo vệ `/var/log` hostPath đang RW không?
3. Chuyển runtime socket sang `readOnly: true` có biến API daemon thành chỉ đọc không?
4. Nếu collector chỉ cần đọc log, cấu hình nào nên thay đổi trước?
5. Khi host logging bị lỗi sau rollout, cần xác minh gì trên node?
6. Nếu một agent hệ thống thật sự cần hostPath, tổ chức nên quản lý exception ra sao?

### 17.2. Gợi ý phân tích

- **(1)** Chữ ký chứng minh nguồn/tính toàn vẹn của image theo policy, không giới hạn hành động runtime được cấp qua hostPath.
- **(2)** Không. Phải khai báo `volumeMounts.readOnly: true` ở đúng container và kiểm tra mount thực.
- **(3)** Không. Read-only filesystem mount của Unix socket không đảm bảo các API mutating của daemon bị từ chối.
- **(4)** Chỉ mount đường dẫn log tối thiểu dưới dạng RO, tránh quyền UID0 nếu không cần, dùng agent/API logging có quyền hẹp thay vì daemon socket.
- **(5)** Xem file integrity, mtime/owner/mode, Pod/node, mount flags và audit; xác định khả năng file bị xóa/sửa hoặc rotation hợp lệ.
- **(6)** Exception phải có owner, service account, path exact, node scope, mode, review/expiry, audit và negative tests.

## 18. Checklist trước khi phát hành workload có mount

- [ ] Xác định rõ nguồn dữ liệu: image layer, Docker bind mount, named volume, `emptyDir`, PVC/CSI hay Kubernetes hostPath.
- [ ] Mỗi bind source/hostPath có mục đích nghiệp vụ, owner, phạm vi và nguồn đáng tin.
- [ ] Không mount host root, runtime socket, secrets, thư mục kubelet, admin config, backup hoặc SSH key vào app thông thường.
- [ ] Nếu ứng dụng chỉ đọc, đặt `readonly`/`:ro` hoặc `volumeMounts.readOnly: true`.
- [ ] Xác nhận `readOnlyRootFilesystem` không bị nhầm với chế độ read-only của volume.
- [ ] Tách output sang volume/directory riêng có owner/group/ACL hẹp.
- [ ] Ghi nhận UID/GID, supplementary groups, capabilities, userns/rootless mapping và SELinux/AppArmor.
- [ ] Không sử dụng `chmod -R 777` hoặc `chown -R` bừa bãi trên dữ liệu host.
- [ ] Trong Docker, source path đã tồn tại đúng loại; xem xét khác biệt `-v` và `--mount`.
- [ ] Không dùng `:z`/`:Z` hoặc relabel filesystem host khi chưa đánh giá.
- [ ] Với Kubernetes, hạn chế `hostPath` bằng Pod Security Admission và policy engine phù hợp.
- [ ] Admission trên namespace production ở chế độ **enforce** nếu cần chặn; không chỉ `warn/audit`.
- [ ] Cấm privilege, host namespace, mountPropagation rộng trừ exception được phê duyệt.
- [ ] Đánh giá từng container, init container và ephemeral container với `volumeMounts.readOnly`.
- [ ] Rà cả Deployment/DaemonSet/StatefulSet/Job/CronJob template và Pod đang chạy.
- [ ] Cẩn trọng `subPath`, symlink, path prefix và node khác nhau.
- [ ] Có backup/snapshot, file integrity monitoring và thời gian lưu audit.
- [ ] Chạy positive/negative tests trên thư mục lab, không thử ghi dữ liệu production.
- [ ] Kiểm chứng owner/mode/mount flags và process identity **tại runtime**.
- [ ] Ghi kết quả, owner, ngày review và quy trình response/restore.

## 19. Các hiểu lầm phổ biến và cách sửa

**“Container có filesystem riêng nên không sửa được host.”** Sai khi dùng bind mount/hostPath có quyền ghi; namespace không tự làm tách dữ liệu mount.

**“Dockerfile USER non-root là đủ.”** Không. UID/GID số có thể khớp owner host hoặc thuộc nhóm được ghi; phải xét permission thực tế.

**“readOnlyRootFilesystem bảo vệ mọi volume.”** Không. Volume/bind mount có `readOnly` riêng.

**“Docker daemon socket gắn :ro là an toàn.”** Sai. Kết nối Unix socket có thể vẫn gọi các lệnh API thay đổi host/container.

**“Read-only hostPath không còn rủi ro.”** Nó có thể làm lộ dữ liệu nhạy cảm và host/Pod khác vẫn có thể đổi nguồn; không mount thứ không cần.

**“Xóa Pod thì mọi file nó tạo sẽ biến mất.”** Không với hostPath/bind hoặc volume bền vững; file host có thể còn lại.

**“fsGroup sẽ chown mọi hostPath tự động.”** Không có bảo đảm như vậy; hành vi phụ thuộc volume type/driver và policy.

**“Kubernetes RBAC đã bảo vệ file trên node.”** RBAC kiểm soát Kubernetes API; quyền Unix/hostPath còn phụ thuộc host filesystem, Pod config và admission.

**“Mount một file đơn lẻ luôn an toàn hơn mount thư mục.”** Phạm vi có thể nhỏ hơn, nhưng nếu file là secret/config/socket quan trọng vẫn rất nguy hiểm.

**“Có backup nên một Pod RW không sao.”** Backup có thể không sạch, RPO/RTO không đạt hoặc bị xoá bởi cùng quyền; prevention và isolation vẫn cần.

**“Policy không báo lỗi thì hostPath đã bị chặn.”** Kiểm tra chế độ enforce, scope namespace, exceptions và thử manifest bị từ chối trong cluster lab.

## 20. Câu hỏi tự kiểm tra và đáp án

1. Bind mount khác writable container layer ở điểm nào?
2. Docker `--mount type=bind` không có `readonly` có nghĩa gì?
3. Nếu mount RW nhưng UID ứng dụng không có quyền file, có chắc ghi được không?
4. Vì sao `--read-only` không chặn ghi vào bind mount RW?
5. Vì sao file host còn sau khi container bị xóa?
6. `-v` và `--mount type=bind` có thể khác nhau thế nào khi source không tồn tại?
7. Rootless/userns remapping ảnh hưởng nhận định UID/GID ra sao?
8. Điều gì nguy hiểm khi mount runtime socket, kể cả RO?
9. `hostPath` tham chiếu filesystem của máy `kubectl` hay node Pod?
10. Tại sao kiểm tra một app container chưa đủ với Pod có sidecar?
11. Pod Security Baseline/Restricted xử lý `hostPath` theo nguyên tắc nào?
12. Vì sao `hostPath.type: DirectoryOrCreate` cần review?
13. Một image ký hợp lệ có thể sửa file host không?
14. Negative test nào chứng minh mount chỉ đọc?
15. Nếu nghi container sửa file host, tại sao cần backup integrity và timeline?
16. Vì sao `fsGroup` không phải phương án chung sửa mọi hostPath?
17. Khi nào cần thay hostPath bằng `emptyDir` hoặc PVC/CSI?
18. Tại sao mode RO không ngăn leak nội dung secret?
19. Sự khác nhau giữa manifest policy và actual mount table?
20. Một policy hostPath exception có những trường quản trị nào?

**Đáp án gợi ý:** (1) Bind trỏ host source, thay đổi tồn tại độc lập container; (2) thường RW, còn quyền ghi phụ thuộc kiểm tra khác; (3) không; (4) rootfs và bind mount là những mount khác nhau; (5) file nằm trên host; (6) `-v` có thể tạo source dir, `--mount` mặc định báo lỗi; (7) ID host/container có thể được ánh xạ khác; (8) API daemon vẫn có thể thực hiện thay đổi; (9) node đang chạy Pod; (10) sidecar/init có securityContext và mount flags riêng; (11) chặn hostPath trong baseline/restricted theo policy; (12) tạo filesystem state trên node; (13) có nếu mount và permission cho phép; (14) ghi vào đúng path lab phải thất bại và host file giữ nguyên; (15) để xác định phạm vi/tính toàn vẹn và chọn restore point sạch; (16) hostPath/driver không bảo đảm chuyển ownership tự động; (17) khi không cần direct node path; (18) RO vẫn cho đọc; (19) manifest là ý định còn mount table là trạng thái runtime; (20) owner, path, service account, namespace, node, access mode, thời hạn và audit.

## 21. Tài liệu tham khảo

Các liên kết chính thức để kiểm tra semantics theo phiên bản Docker/Kubernetes đang dùng:

- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — Cú pháp `--mount`/`-v`, source path, read-only, bind propagation và SELinux relabel.
- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/) — Named volume, lifecycle và khác biệt với bind mount.
- [Docker — Run reference](https://docs.docker.com/reference/cli/docker/container/run/) — `--user`, `--read-only` và các biện pháp hardening.
- [Docker Compose — Volumes](https://docs.docker.com/reference/compose-file/services/#volumes) — Bind, read-only và long syntax của Compose.
- [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/) — Nguyên tắc rootless daemon/user namespaces.
- [Kubernetes — Volumes / hostPath](https://kubernetes.io/docs/concepts/storage/volumes/#hostpath) — hostPath types và rủi ro node filesystem.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Policy Baseline/Restricted và `hostPath`.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Chế độ enforce/audit/warn.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, capabilities và filesystem permissions.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — Volume lifecycle, access modes và CSI.
- [Linux man-pages — mount(8)](https://man7.org/linux/man-pages/man8/mount.8.html) — Linux mounts và propagation.
- [Linux man-pages — permissions(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html) — Quyền truy cập đường dẫn và filesystem.

**Ghi nhớ:** **Bind mount và Kubernetes hostPath nối dữ liệu host vào container.** Khi mount đọc-ghi và quyền Linux cho phép, ứng dụng có thể sửa dữ liệu node/host **mà không thay đổi image digest**. Kiểm soát tốt cần **tránh hostPath không cần thiết, chỉ mount phạm vi tối thiểu, đặt read-only đúng volume, quản lý UID/GID/ACL, cấm socket nhạy cảm, test enforcement và duy trì khả năng phát hiện/khôi phục file host**. Không dùng trạng thái image, tên user hay `readOnlyRootFilesystem` làm bằng chứng duy nhất cho an toàn lưu trữ.
