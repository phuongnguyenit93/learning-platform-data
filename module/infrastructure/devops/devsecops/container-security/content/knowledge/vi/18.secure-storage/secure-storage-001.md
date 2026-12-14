# Phân biệt writable layer, volume, bind mount và tmpfs

> **Chương:** Lưu trữ an toàn  
> **Bài học:** Phân biệt writable layer, volume, bind mount và tmpfs  
> **Phạm vi:** `DEVSECOPS_CONTAINER_SECURITY` — bảo vệ container từ xây dựng image, quét lỗ hổng, tạo SBOM và bảo vệ registry đến giới hạn đặc quyền, quản lý bí mật và giám sát runtime. Bài học này tập trung vào **dữ liệu được ghi ở đâu, ai đọc được, tồn tại bao lâu và được xóa/khôi phục như thế nào** khi chạy container.

## 1. Vì sao chọn cách lưu trữ cũng là một quyết định bảo mật?

Một container có thể chạy với UID không phải root, `capabilities.drop: ["ALL"]` và image được ký. Nhưng nếu container mount thư mục chứa SSH key của host hoặc có quyền ghi lên volume dữ liệu sản xuất, việc chiếm được tiến trình ứng dụng vẫn có thể dẫn tới đánh cắp dữ liệu hay thay đổi dữ liệu quan trọng.

Ngược lại, đặt mật khẩu vào một file dưới `/tmp` trong writable layer không biến nó thành bí mật an toàn: file có thể lọt vào công cụ debug, bản chụp filesystem, quy trình `docker commit`, log hoặc bản sao lưu cấp host. Chọn `tmpfs` giảm một số đường ghi xuống thiết bị lưu trữ nhưng không tự tạo mã hóa hoặc đảm bảo xóa sạch trong mọi tình huống.

**Bốn câu hỏi cần hỏi cho mỗi đường dẫn mà ứng dụng đọc/ghi:**

1. **Nơi lưu:** byte dữ liệu nằm ở writable layer, Docker volume, đường dẫn host do bind mount, hay filesystem `tmpfs` trong memory?
2. **Vòng đời:** file còn khi process dừng, container bị xóa, Pod được tạo lại, node chết hoặc PVC bị xóa không?
3. **Phạm vi truy cập:** user/container/Pod/node nào có quyền đọc và thay đổi file đó?
4. **Biện pháp bảo vệ:** cần read-only, quyền file, mã hóa, backup, restore, quota, audit hay giới hạn thời gian tồn tại?

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích image layers chỉ đọc và **container writable layer**, cơ chế copy-on-write, whiteout và tính tạm thời của lớp ghi.
- Phân biệt **Docker named/anonymous volumes**, **bind mounts** và **tmpfs** về vị trí, chia sẻ, vòng đời và trách nhiệm vận hành.
- Ánh xạ chính xác các khái niệm sang Kubernetes: writable rootfs của container, `emptyDir` mặc định, `emptyDir.medium: Memory`, `hostPath` và PVC/CSI.
- Nhận diện rủi ro mount host socket, thay đổi file host, lưu secret trong layer hoặc để một volume không được bảo vệ.
- Sử dụng cấu hình `--read-only`, `--mount ... readonly`, `--tmpfs` và `readOnlyRootFilesystem` phù hợp.
- Chạy hai lab Docker/Kubernetes để kiểm tra chỗ nào ghi được, dữ liệu nào còn sau khi tạo lại container/Pod và dữ liệu nào không còn.
- Xây dựng chính sách lưu trữ tối thiểu cho file cấu hình, secret, cache, trạng thái nghiệp vụ và backup.

**Môi trường:** Linux containers trên Docker Engine hoặc Kubernetes với Linux node. Windows container có mô hình filesystem và tính năng mount khác; không áp dụng nguyên xi lệnh `tmpfs` của Linux.

## 2. Bức tranh tổng thể: image layers, lớp ghi và các mount

Image container gồm các lớp filesystem chỉ đọc cộng metadata/config. Runtime cung cấp một lớp filesystem có thể ghi cho từng container; các mount được gắn lên đường dẫn cụ thể bên trong namespace filesystem của container.

```mermaid
flowchart TB
  I["Image: các layer chỉ đọc"] --> U["Union filesystem / rootfs container"]
  W["Writable layer riêng của container"] --> U
  U --> P["Process thấy /app, /tmp, /data, /run"]
  V["Docker-managed volume"] --> D["/data (mount đè đường dẫn)"]
  B["Thư mục host được chỉ định"] --> H["/host (bind mount)"]
  T["Linux tmpfs trong memory"] --> R["/run/private (tmpfs)"]
  P --> D
  P --> H
  P --> R
```

**Một đường dẫn đã được mount có thể che khuất nội dung vốn có của image tại đường dẫn đó.** Ví dụ image có file `/data/default.json`, nhưng khi gắn một bind mount vào `/data`, container nhìn thấy nội dung của thư mục host thay vì file trong image. Hành vi mount còn có đặc điểm riêng với **Docker volume rỗng** được khởi tạo từ nội dung image (phân tích ở mục 5).

### 2.1. Bảng phân biệt nhanh

| Cơ chế | Vị trí dữ liệu điển hình | Tồn tại sau khi container bị xóa? | Chia sẻ giữa container? | Kiểm soát chính |
| --- | --- | --- | --- | --- |
| **Writable layer** | Backend storage của container runtime, lớp riêng của container | **Không nên kỳ vọng**; lớp bị loại khi container bị xóa | Không trực tiếp là kho chia sẻ giữa container | Rootfs read-only, tránh ghi dữ liệu cần giữ |
| **Docker volume** | Storage do Docker/volume driver quản lý, có thể local hoặc remote | **Có thể có**; named volume thường tồn tại độc lập | Có thể mount vào nhiều container theo cấu hình/driver | Quyền mount, ownership, backup, driver, mã hóa |
| **Bind mount** | Đường dẫn cụ thể của host hoặc filesystem host nhìn thấy | **Có** vì dữ liệu thuộc đường dẫn host | Có thể, nếu các container được mount cùng path | Chọn path, quyền host, `readonly`, SELinux/LSM |
| **tmpfs** | Memory-backed filesystem do kernel Linux quản lý | **Không** sau khi mount/container kết thúc | Không phải volume bền vững để các container độc lập tự chia sẻ | Size limit, RAM/swap, file mode, quyền tiến trình |
| **Kubernetes `emptyDir` mặc định** | Ephemeral storage thuộc node, trong phạm vi Pod | Không sau khi Pod bị xóa; **có thể còn khi container restart trong cùng Pod** | Các container **trong Pod** cùng mount volume đó | Volume size, ephemeral-storage, quyền file, node pressure |
| **Kubernetes `emptyDir.medium: Memory`** | tmpfs do kubelet gắn cho Pod | Không sau khi Pod bị xóa; còn qua container restart của cùng Pod | Các container trong Pod | RAM, giới hạn memory, sizeLimit, quyền file |
| **Kubernetes PVC/CSI volume** | Backend do StorageClass/CSI provider cấp | Tùy PVC/PV/reclaim policy và backend, thường dùng để giữ dữ liệu | Tùy access mode và driver | Storage permissions, encryption, snapshot, backup/restore |
| **Kubernetes `hostPath`** | File/thư mục cụ thể của node | Có trên node đó | Có thể giữa Pods được cấp mount tương ứng | Admission, hạn chế hostPath, node trust boundary |

Đừng suy luận rằng một kỹ thuật lưu “vào RAM” là tự động an toàn, hoặc một kỹ thuật “dùng volume” là tự động bền vững. Cần xét khả năng node hỏng, backup, storage driver và quyền truy cập thực tế.

## 3. Writable layer: có thể ghi nhưng không phải persistent storage

### 3.1. Copy-on-write hoạt động ra sao?

Với một storage driver như OverlayFS/overlay2, container thường nhìn thấy **merged view** của các lớp image chỉ đọc (lower) và lớp có thể ghi (upper). Khi ghi một file chỉ có ở lower, hệ thống có thể **copy-up** sang upper rồi sửa bản copy. Khi xóa file xuất phát từ image, hệ thống dùng dấu đánh dấu (whiteout) để ẩn file khỏi merged view.

```text
Image lower layers (immutable):
  /app/server
  /etc/default.conf
  /data/seed.txt

Container A writable layer:
  /etc/default.conf      <- bản copy đã sửa
  /tmp/session.log       <- file mới
  [whiteout /data/seed.txt] <- ẩn file của image

Container B writable layer:
  (độc lập với container A)
```

**Các hệ quả bảo mật và vận hành:**

- Hai container tạo từ cùng image **không chia sẻ writable layer** như một kho chung. Ghi vào `/tmp` của container A không làm file đó tự xuất hiện trong container B.
- Restart **cùng đối tượng container Docker** có thể giữ lớp ghi vì container chưa bị xóa; nhưng xóa rồi tạo container mới không khôi phục lớp đó. Không coi restart và recreate là một thao tác.
- Trong Kubernetes, container bị runtime tạo lại có thể có filesystem lớp ghi mới dù Pod vẫn là Pod đó; **không dùng rootfs để lưu state cần sống qua container restart**.
- File xóa hoặc thay đổi trong merged filesystem **không loại byte bí mật khỏi các lower image layers đã phát hành**. Nếu secret từng được `COPY` vào image, phải coi image/registry/cache là đã chứa secret.
- Copy-up các file lớn có thể gây áp lực dung lượng và I/O; nhiều thao tác ghi sinh ra container ephemeral storage ngoài dự kiến.
- Không bảo đảm một hệ thống backup của Docker volume sẽ backup cả writable layer; đây là hai cơ chế khác nhau.

### 3.2. Writable layer phù hợp cho gì?

Những dữ liệu **có thể mất khi container được thay thế** và không chứa bí mật quan trọng: file tạm không đáng kể, một số cache tái tạo được hoặc output debug cực ngắn. Tuy nhiên chính sách production thường an toàn và dễ kiểm soát hơn khi bật **read-only root filesystem** rồi dành riêng các mount writable được giới hạn cho những đường dẫn thật sự cần.

**Không nên để trong writable layer:** cơ sở dữ liệu chính, file upload cần giữ, khóa riêng dài hạn, trạng thái phiên cần bền, bằng chứng kiểm toán duy nhất hoặc bản backup duy nhất.

### 3.3. `docker commit` không phải công cụ backup ứng dụng

Một số người dùng `docker commit` để “lưu lại dữ liệu” của container. Cách này gây rủi ro:

- Có thể đưa dữ liệu tạm, token/secret hoặc file không mong muốn vào một image mới.
- Không tạo backup có tính nhất quán cho database đang ghi.
- Các mount Docker volume/bind mount **không được đưa vào** image commit theo semantics thông thường; do đó dễ bỏ sót dữ liệu quan trọng.
- Không đáp ứng chính sách source provenance, image signing và reproducibility của DevSecOps.

Hãy build image bằng pipeline kiểm soát đầu vào, và backup state từ storage/backend phù hợp.

## 4. Docker volume: dữ liệu do storage subsystem quản lý

Docker volume tách dữ liệu khỏi vòng đời container. Với **local volume driver**, dữ liệu thường nằm dưới Docker data root (ví dụ `/var/lib/docker/volumes/...` trên Linux thông thường); driver khác có thể dùng NFS, cloud hoặc storage chuyên dụng. Đường dẫn thực tế phải lấy từ cấu hình/driver thay vì hard-code hay truy cập trực tiếp vào nội bộ Docker data root.

### 4.1. Named volume và anonymous volume

- **Named volume:** có tên rõ, chẳng hạn `orders-db-data`. Container bị xóa không mặc định xóa named volume; có thể mount lại vào container khác, snapshot và quản trị theo lifecycle riêng.
- **Anonymous volume:** Docker tạo với tên/ID tự động. Vẫn có thể tồn tại nếu container bị xóa theo một số quy trình; khi chạy `docker run --rm`, anonymous volumes gắn với container thường được dọn theo semantics của lệnh đó. Không nên dựa vào tên ngẫu nhiên để quản lý bản ghi dữ liệu quan trọng.
- **Bind mount không phải Docker volume:** mount host path bằng Docker CLI không biến dữ liệu của host thành một named volume.

Ví dụ:

```bash
docker volume create orders-db-data

docker run --rm \
  --mount type=volume,source=orders-db-data,target=/var/lib/app \
  alpine:3.21 sh -c 'echo "training-data" > /var/lib/app/example.txt'

docker run --rm \
  --mount type=volume,source=orders-db-data,target=/var/lib/app,readonly \
  alpine:3.21 cat /var/lib/app/example.txt
```

**Kỳ vọng:** lần chạy sau đọc lại `training-data` mặc dù container trước đã bị xóa. Đó là persistence của **named volume**, không phải của writable layer. Đây là ví dụ học tập; không tạo volume tên chung trên daemon sản xuất hoặc runner chia sẻ mà chưa kiểm tra ownership.

### 4.2. Điều ít người để ý: khởi tạo volume từ image

Khi một **volume rỗng** được mount lên một thư mục **đã có dữ liệu trong filesystem image**, Docker có thể sao chép nội dung tồn tại sẵn tại đường dẫn đó vào volume khi khởi tạo. Điều này khác với bind mount: bind mount thường **che khuất** file vốn có ở đường dẫn đích.

Để tránh vô tình sao chép dữ liệu từ image vào một volume rỗng, Docker hỗ trợ tùy chọn **`volume-nocopy`**:

```bash
docker run --rm \
  --mount type=volume,source=orders-db-data,target=/var/lib/app,volume-nocopy \
  alpine:3.21 ls -la /var/lib/app
```

Tùy chọn này có ý nghĩa khi volume mới/rỗng; không xóa dữ liệu đã tồn tại trong volume. **Đừng đưa secret vào image dù dự kiến nó sẽ bị mount che đi**: nội dung vẫn có thể ở image layer, registry và cache build.

### 4.3. Giới hạn volume

- Volume có thể được ghi đồng thời bởi nhiều container nếu cùng được mount và driver cho phép; điều đó **không bảo đảm** an toàn dữ liệu khi nhiều writers hoặc cùng SQLite/file DB.
- Container cần đúng UID/GID hoặc permissions cho mount; `root` trong container, user namespace và driver ảnh hưởng quyền thực tế.
- Named volume tồn tại lâu cũng có nghĩa dữ liệu nhạy cảm có thể tiếp tục tồn tại sau khi container không còn chạy.
- Docker volume mặc định **không tạo backup, encryption, access audit hay replication tự động** cho mọi loại storage. Tính năng phụ thuộc backend và chính sách vận hành.
- `docker volume prune` có thể xóa volume không còn được tham chiếu bởi container theo điều kiện của phiên bản lệnh; không chạy trên môi trường có state quan trọng nếu chưa xem kỹ tác động.

## 5. Bind mount: truy cập trực tiếp đường dẫn host

Bind mount ánh xạ một file/thư mục có sẵn của **host mà Docker daemon nhìn thấy** vào container. Nó rất hữu ích để đưa source code trong môi trường phát triển vào container, nhưng là một ranh giới tin cậy cần được kiểm soát chặt.

Ví dụ chỉ đọc:

```bash
docker run --rm \
  --mount type=bind,source=/srv/app-public-config,target=/etc/app/config,readonly \
  alpine:3.21 ls -la /etc/app/config
```

Điều kiện: đường dẫn `/srv/app-public-config` **đã tồn tại** trên host Docker được phép thao tác. `readonly` chặn ghi qua mount theo cơ chế kernel/runtime tương ứng, **không** chặn container đọc dữ liệu nhạy cảm nếu người cấu hình trỏ nhầm đến thư mục secret.

### 5.1. Điểm khác volume

| Câu hỏi | Docker volume | Bind mount |
| --- | --- | --- |
| Ai chọn vị trí physical path? | Docker/driver | Người cấu hình chỉ rõ host path |
| Có phụ thuộc bố cục thư mục host? | Thường ít hơn với local volume/driver | Rất rõ; thiếu hoặc sai đường dẫn gây lỗi/cấp quyền nhầm |
| Dữ liệu có thể nằm ngoài Docker data root? | Có, tùy driver | Có, đúng nơi host path trỏ tới |
| Cơ chế mount có thể che khuất file image? | Có, với semantics riêng của empty volume | Có, thường không tự copy dữ liệu image vào host |
| Đối tượng cần bảo vệ | Volume, driver/backend và người có quyền mount | Host path, symlink, ownership và mọi process trên host |

Với Docker CLI, **`--mount type=bind` thường yêu cầu source path tồn tại**; cú pháp ngắn `-v host:container` có thể tự tạo thư mục host còn thiếu trong một số trường hợp, dẫn đến typo khó phát hiện. Với path quan trọng, ưu tiên cấu hình rõ và kiểm tra source thực tế.

### 5.2. Rủi ro hostPath và Docker socket

Tránh mount các đối tượng sau vào workload không đáng tin:

- `/var/run/docker.sock` hoặc Unix socket của container runtime.
- Thư mục chứa SSH key, cloud credentials, kubelet certificates hoặc service account secrets của node.
- `/etc`, `/root`, `/proc`, `/sys`, thiết bị block và thư mục hệ thống nhạy cảm.
- Host path cho phép container sửa script, binary hoặc cấu hình mà host/root/service khác sẽ tin dùng.

**Mount socket Docker thường trao quyền điều khiển Docker daemon rất rộng**, có thể tương đương quyền cao trên host tùy cấu hình. `readOnly: true` với Unix socket không phải cách cô lập quyền API đáng tin: process vẫn có thể kết nối tới socket và gửi request. Vì vậy không được coi việc mount Docker socket read-only là biện pháp khắc phục đầy đủ.

### 5.3. Bind mount read-only vẫn cần kiểm tra

- Read-only tránh một số thay đổi **qua mount đó**, nhưng không giúp nếu dữ liệu host được mount vốn không được phép đọc.
- Nếu container có đường truy cập khác đến cùng dữ liệu, chính sách read-only tại một mount không bảo vệ đường kia.
- Symlink, mount propagation, user namespace và bind mounts lồng nhau có thể ảnh hưởng phạm vi truy cập; cần kiểm tra đường dẫn thật và cách runtime/kernel áp dụng mount.
- Trên host dùng SELinux, Docker có tùy chọn nhãn như `:z` hoặc `:Z` cho bind mounts trong những tình huống cụ thể; **không thay nhãn bừa** trên thư mục hệ thống hay dữ liệu chia sẻ.
- Đối với production, cấp thư mục hẹp, chỉ đọc khi có thể, ownership rõ ràng và tránh mount host path rộng chỉ để lấy một file cấu hình.

## 6. tmpfs: filesystem trong memory, không phải “kho bí mật tự an toàn”

Linux `tmpfs` là filesystem memory-backed do kernel quản lý. Khi container dùng Docker `--tmpfs`, mount thường tồn tại cùng vòng đời container và **không trở thành Docker named volume**. Khác với disk-backed volume, dữ liệu không nhằm tồn tại sau khi mount bị tháo hoặc container bị xóa.

Ví dụ:

```bash
docker run --rm \
  --read-only \
  --tmpfs /run/app:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  alpine:3.21 sh -c '
    printf "temporary\n" > /run/app/cache.txt
    cat /run/app/cache.txt
  '
```

**Kỳ vọng:** file ghi/đọc được trong container, nhưng không tồn tại trong một container mới với tmpfs mới. `--read-only` chặn ghi vào root filesystem; tmpfs được mount riêng vẫn ghi được nếu permissions cho phép.

### 6.1. Những hiểu nhầm cần tránh

1. **Không đồng nghĩa “mã hóa”**: tmpfs không tự mã hóa nội dung ở memory.
2. **Không bảo đảm không bao giờ ghi ra thiết bị**: tùy cấu hình kernel/host, nội dung memory-backed có thể liên quan tới swap hoặc các cơ chế dump/snapshot. Nếu yêu cầu không lưu ra disk, cần kiểm soát host swap/dumps và threat model.
3. **Không ngăn process khác trong cùng vùng tin cậy đọc file** nếu permission/mount cho phép; cần UID/GID, file mode và tách container phù hợp.
4. **Không phù hợp cho dữ liệu cần phục hồi** sau khi container/Pod bị xóa.
5. **Không miễn phí tài nguyên**: dữ liệu chiếm memory và có thể góp phần gây memory pressure/OOM hoặc ảnh hưởng scheduler/eviction, tùy hệ điều hành và cgroup.
6. **Không thay secret manager**: cert/password cần có nguồn cấp, TTL, rotation, audit và revocation riêng.

### 6.2. Khi nào dùng tmpfs?

- Token/khóa ngắn hạn **đã được cấp đúng danh tính** và cần một file tạm cho ứng dụng cũ, với permissions hạn chế.
- Socket hoặc file trạng thái ngắn hạn của process.
- Thư mục `/run`, cache cực ngắn hoặc file tạm có thể mất hoàn toàn.

Vẫn nên giữ **size limit**, permissions đủ hẹp, mount flags `nosuid/nodev/noexec` nếu ứng dụng tương thích, và không xuất nội dung secret qua logs/traces.

## 7. Quy tắc lựa chọn theo loại dữ liệu

| Dữ liệu | Lựa chọn nên cân nhắc | Điều cần tránh |
| --- | --- | --- |
| Binary, thư viện, file cấu hình bất biến | Image đã xác minh, rootfs chỉ đọc | Ghi đè binary trong writable layer |
| Config thông thường từ deployment | ConfigMap/volume chỉ đọc hoặc cấu hình runtime phù hợp | Bind mount cả thư mục host nhạy cảm |
| Secret ngắn hạn | Secret projection, CSI/secret agent hoặc tmpfs riêng có cấp danh tính đúng | Bake vào image, log, Dockerfile, ConfigMap |
| Cache tái tạo được | `emptyDir`/tmpfs có quota hoặc cache backend riêng | Cho cache chiếm hết ephemeral-storage hoặc RAM |
| Database/queue state | PVC/CSI hoặc dịch vụ lưu trữ được quản lý, backup nhất quán | Rootfs/writable layer/emptyDir nếu yêu cầu persistence |
| File upload cần giữ | Object storage hoặc PVC có backup/HA theo yêu cầu | Lưu dưới `/tmp` và kỳ vọng Pod restart còn |
| Debug/traces tạm | stdout/central logging, volume hạn chế TTL | Lưu token/secret và để volume vô thời hạn |
| Host config thật sự cần đọc | Bind mount/hostPath **nhỏ nhất, read-only, qua review** | Mount `/etc`, `/var/run` hoặc Docker socket rộng |
| Dữ liệu cần chia sẻ nhiều Pods | Dịch vụ mạng/object storage hoặc CSI hỗ trợ access mode và consistency | Dùng `emptyDir` tưởng có thể chia sẻ xuyên Pods |

**Không có lựa chọn nào “tốt nhất” cho mọi dữ liệu.** Nhu cầu giữ được sau Pod/node/cluster failure, latency, concurrency, chính sách mã hóa và mức tin cậy của workload quyết định giải pháp.

## 8. Lab A — Quan sát cả bốn loại storage bằng Docker

**Mục tiêu:** tạo dữ liệu giả không nhạy cảm trong writable layer, named volume, bind mount chỉ đọc và tmpfs; xóa container; so xem dữ liệu nào còn. Sau đó bật read-only rootfs, bỏ capabilities và kiểm thử quyền ghi.

**Điều kiện:** Docker Engine chạy Linux containers, quyền gọi Docker CLI, Bash và khả năng pull image `alpine:3.21`. Chạy trên **máy/VM lab riêng**, không trên host sản xuất hoặc runner chia sẻ. Các biến bên dưới phải được dùng **trong cùng phiên Bash** để tránh xóa nhầm tài nguyên của người khác.

### Bước 1 — Chuẩn bị named volume và host directory riêng

```bash
set -eu

LAB_HOST="$(mktemp -d /tmp/secure-storage-lab.XXXXXX)"
LAB_VOL="secure-storage-lab-$(date +%s)-$$"

printf 'public config for training\n' > "$LAB_HOST/host-note.txt"
docker volume create "$LAB_VOL"

printf 'Lab host dir: %s\nLab volume: %s\n' "$LAB_HOST" "$LAB_VOL"
```

`LAB_HOST` là thư mục host **được tạo riêng cho lab**, không trỏ vào root filesystem hoặc thư mục chứa bí mật. Không chạy bài thực hành nếu không xác minh được đường dẫn này.

### Bước 2 — Ghi vào writable layer, volume và tmpfs; đọc bind mount

```bash
docker run --rm \
  --mount "type=volume,source=$LAB_VOL,target=/data" \
  --mount "type=bind,source=$LAB_HOST,target=/host,readonly" \
  --tmpfs /run/session:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  alpine:3.21 sh -c '
    printf "upper only\n" > /tmp/upper-marker
    printf "volume survives\n" > /data/volume-marker
    printf "memory only\n" > /run/session/memory-marker
    cat /host/host-note.txt
    for p in /tmp/upper-marker /data/volume-marker /run/session/memory-marker; do
      test -f "$p" || exit 1
      printf "FOUND %s\n" "$p"
    done
  '
```

**Điều cần quan sát:**

- `/tmp/upper-marker` là file mới trong rootfs writable layer của container.
- `/data/volume-marker` nằm trong named volume được Docker quản lý.
- `/run/session/memory-marker` nằm trong tmpfs của **container này**.
- `/host/host-note.txt` là file có trên host và được nhìn thấy qua bind mount read-only.

Trong lab A bước này, process mặc định chạy dưới UID do image cấu hình, thường là root cho Alpine demo. Đây **không** phải baseline production; bài lab chỉ kiểm tra vị trí và vòng đời dữ liệu, sau đó mới chạy test quyền tối thiểu ở bước 4.

### Bước 3 — Tạo container mới và so sánh dữ liệu còn hay mất

```bash
docker run --rm \
  --mount "type=volume,source=$LAB_VOL,target=/data" \
  --mount "type=bind,source=$LAB_HOST,target=/host,readonly" \
  --tmpfs /run/session:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  alpine:3.21 sh -c '
    test ! -e /tmp/upper-marker && echo "PASS: writable layer cu khong con"
    test -f /data/volume-marker && echo "PASS: named volume con du lieu"
    test ! -e /run/session/memory-marker && echo "PASS: tmpfs moi rong"
    test -f /host/host-note.txt && echo "PASS: bind mount van doc duoc"
  '
```

**Kỳ vọng:** bốn phép kiểm tra đều PASS. Đây là phép so với **một container mới sau khi container cũ được xóa bởi `--rm`**. Nếu chỉ `docker stop` rồi `docker start` cùng container, writable layer có thể vẫn còn; điều đó không biến nó thành storage bền vững.

Lưu ý: các lệnh `test ... && echo` riêng lẻ trong shell có thể không làm cả command thất bại nếu test đầu không đạt; để xác nhận nghiêm ngặt, ghi nhận **từng dòng PASS** hoặc gộp bằng `set -e` và biểu thức bắt buộc. Ví dụ có thể chạy lại với đoạn assert sau:

```bash
docker run --rm \
  --mount "type=volume,source=$LAB_VOL,target=/data" \
  --tmpfs /run/session:rw,size=16m \
  alpine:3.21 sh -ec '
    test ! -e /tmp/upper-marker
    test -f /data/volume-marker
    test ! -e /run/session/memory-marker
    echo "PASS: expected persistence semantics"
  '
```

### Bước 4 — Chạy non-root + rootfs read-only + các mount có quyền tối thiểu

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --mount "type=volume,source=$LAB_VOL,target=/data,readonly" \
  --mount "type=bind,source=$LAB_HOST,target=/host,readonly" \
  --tmpfs /run/session:rw,nosuid,nodev,noexec,size=16m,mode=1777 \
  alpine:3.21 sh -ec '
    id
    test -r /data/volume-marker
    test -r /host/host-note.txt
    if (printf "bad\n" > /tmp/must-fail 2>/dev/null); then
      echo "FAIL: wrote to read-only rootfs"; exit 1
    fi
    if (printf "bad\n" > /data/must-fail 2>/dev/null); then
      echo "FAIL: wrote to read-only volume"; exit 1
    fi
    if (printf "bad\n" > /host/must-fail 2>/dev/null); then
      echo "FAIL: wrote to read-only bind mount"; exit 1
    fi
    printf "good\n" > /run/session/allowed
    test -f /run/session/allowed
    echo "PASS: rootfs, volume and bind are RO; tmpfs writable"
  '
```

**Kỳ vọng:** rootfs, named volume và bind mount không ghi được; tmpfs vẫn cho UID 10001 ghi nhờ mode lab đã chọn. Vì named volume được tạo trong lab với file thường có quyền đọc cho mọi user, non-root có thể đọc marker; nếu khác, xem permission thực tế và sửa bằng quy trình chuẩn chứ không bật privileged.

**Giới hạn của phép thử:** Không chứng minh host đã bật encryption hoặc backup; không chứng minh mọi process khác không đọc được file. Kiểm thử này chỉ cho thấy cơ chế ghi/đọc được cấp trong một container cụ thể.

### Bước 5 — Quan sát Docker quản lý volume thế nào

```bash
docker volume inspect "$LAB_VOL" \
  --format 'Name={{.Name}} Driver={{.Driver}} Mountpoint={{.Mountpoint}}'

docker volume ls --filter "name=$LAB_VOL"
```

Không cần mở trực tiếp thư mục nội bộ Docker volume trong `/var/lib/docker`, nhất là trên host nhiều người dùng. Các driver remote có semantics khác. **Không** dùng `docker volume prune`, `docker system prune` hay xóa storage backend để dọn lab.

### Bước 6 — Dọn đúng tài nguyên đã tạo

Chỉ thực hiện khi đã kiểm tra giá trị của hai biến:

```bash
printf 'Deleting lab volume=%s hostdir=%s\n' "$LAB_VOL" "$LAB_HOST"

case "$LAB_VOL" in
  secure-storage-lab-*) docker volume rm "$LAB_VOL" ;;
  *) echo "Refuse: wrong lab volume"; exit 1 ;;
esac

case "$LAB_HOST" in
  /tmp/secure-storage-lab.*)
    rm -- "$LAB_HOST/host-note.txt"
    rmdir -- "$LAB_HOST"
    ;;
  *) echo "Refuse: wrong lab host dir"; exit 1 ;;
esac
```

Nếu `docker volume rm` báo volume đang sử dụng, dừng và xác định container nào vẫn mount nó; không ép xóa các container không thuộc lab.

## 9. Kubernetes: không ánh xạ một-một tên Docker sang tên volume trong Pod

Kubernetes sử dụng các API và vòng đời khác Docker CLI. Một số đối chiếu hữu ích:

| Bối cảnh Docker | Kubernetes gần tương đương | Khác biệt quan trọng |
| --- | --- | --- |
| Container writable layer | Writable rootfs của từng container do CRI quản lý | Không lưu state qua container recreation; kubelet có thể tính vào ephemeral storage |
| Named Docker volume | PVC → PV/CSI volume cho dữ liệu cần giữ | PVC gắn với cluster/namespace, StorageClass, reclaim policy và backend |
| Bind mount host path | `hostPath` | Rủi ro node filesystem rất cao; Pod Security Restricted cấm hostPath |
| Docker tmpfs | `emptyDir.medium: Memory` | Thuộc **vòng đời Pod**, dùng chung giữa container trong Pod; có memory accounting |
| Thư mục tạm dạng disk | `emptyDir: {}` | Thuộc Pod và node ephemeral storage; khác PVC |
| Docker read-only rootfs | `securityContext.readOnlyRootFilesystem: true` | Chỉ root filesystem container, không tự đặt mọi volume là RO |
| Docker mount `readonly` | `volumeMounts[].readOnly: true` | Quyền ghi còn tùy các mounts khác, driver và OS |

**Không mặc định `emptyDir` giống Docker named volume**: cả disk-backed `emptyDir` và memory-backed `emptyDir` đều được dọn khi **Pod bị xóa**, nhưng dữ liệu có thể tồn tại qua việc container trong Pod restart. Việc reschedule sang Pod khác không giữ dữ liệu đó.

### 9.1. VolumeMount và volume khác nhau

Kubernetes định nghĩa nguồn storage ở `spec.volumes` và gắn nó vào từng container ở `containers[].volumeMounts`. Cùng một volume của Pod có thể mount vào nhiều container trong Pod; nếu chỉ một container cần secret hoặc dữ liệu, **không mount vào các container còn lại**.

`readOnlyRootFilesystem: true` không ngăn ghi vào một `emptyDir` hay PVC được mount read-write. Muốn một mount chỉ đọc, đặt `readOnly: true` tại mount của container tương ứng và kiểm chứng hành vi. Mount read-only **không bảo vệ bí mật khỏi bị đọc** bởi process có quyền.

## 10. Kubernetes `emptyDir`: disk hoặc tmpfs theo vòng đời Pod

`emptyDir` được tạo khi Pod được gán lên node, ban đầu rỗng, và bị xóa khi Pod không còn tồn tại trên node theo vòng đời quản lý kubelet.

Hai kiểu:

```yaml
volumes:
  - name: disk-cache
    emptyDir:
      sizeLimit: 64Mi
  - name: memory-cache
    emptyDir:
      medium: Memory
      sizeLimit: 24Mi
```

**Disk-backed emptyDir:**

- Dùng storage tạm của node; dữ liệu có thể nằm trên filesystem của node và chịu chính sách eviction theo tài nguyên.
- Dữ liệu trong `emptyDir` mặc định cùng container writable layer và logs có thể góp phần vào **ephemeral-storage usage** của Pod.
- `sizeLimit` là một giới hạn cho volume, không thay thế giới hạn `ephemeral-storage`/node capacity hoặc kiểm soát quota toàn cluster.
- Node mất hoặc Pod bị xóa thì không có bảo đảm phục hồi dữ liệu.

**Memory-backed emptyDir:**

- Kubelet mount `tmpfs`; file trong đó tính vào **memory usage** của container đang ghi theo cơ chế kernel/cgroup.
- `sizeLimit` giúp giới hạn filesystem nhưng không tự bảo đảm tổng dùng memory của Pod nằm trong hạn mức; container có thể OOM khi vượt memory limit.
- Dữ liệu còn trong cùng Pod qua việc container restart, nhưng không tồn tại sau khi Pod bị xóa và tạo lại.
- Nó không tự mã hóa, không tự rotate secret và có thể chịu tác động của swap/dump tùy cấu hình host.

### 10.1. Khi nào dùng emptyDir?

| Nhu cầu | Ưu tiên | Lý do |
| --- | --- | --- |
| Cache web nhỏ, có thể tạo lại | Disk emptyDir có quota | Không cần PVC, tránh ghi rootfs |
| File tạm rất nhỏ, TTL ngắn | Memory emptyDir có sizeLimit | Giảm phụ thuộc vào disk-backed filesystem |
| File trao đổi giữa app và sidecar **cùng Pod** | emptyDir, quyền file hạn chế | Chia sẻ dưới cùng vòng đời Pod |
| Database phải tồn tại qua Pod replacement | **Không dùng emptyDir** | Phải có PVC/managed DB |
| Secret ứng dụng | Projected Secret/CSI/agent; có thể dùng memory volume phụ trợ khi cần | EmptyDir không tự có security model của secret store |

## 11. Lab B — Read-only rootfs với disk emptyDir và memory emptyDir

**Mục tiêu:** dùng một Pod Linux non-root với rootfs chỉ đọc, hai volume tạm riêng; quan sát quyền ghi và xác nhận khi **Pod bị xóa rồi tạo lại**, cả hai vùng `emptyDir` đều mất dữ liệu.

**Điều kiện:** cluster Kubernetes thử nghiệm có Linux node, quyền tạo namespace/Pod, DNS/registry cho image `busybox:1.36.1`. Có thể cần quản trị viên cấp quyền namespace; không sửa hoặc xóa namespace sản xuất.

### Bước 1 — Tạo namespace lab và Pod

Lưu manifest vào file `secure-storage-lab.yaml` **trên môi trường thực hành của người học**:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: secure-storage-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
---
apiVersion: v1
kind: Pod
metadata:
  name: storage-probe
  namespace: secure-storage-lab
  labels:
    app: storage-probe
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
    - name: probe
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          memory: 16Mi
          ephemeral-storage: 16Mi
        limits:
          memory: 128Mi
          ephemeral-storage: 256Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: disk-work
          mountPath: /work/disk
        - name: memory-work
          mountPath: /work/ram
  volumes:
    - name: disk-work
      emptyDir:
        sizeLimit: 64Mi
    - name: memory-work
      emptyDir:
        medium: Memory
        sizeLimit: 24Mi
```

Trong nhiều triển khai Linux, `fsGroup: 10001` giúp process non-root ghi vào `emptyDir` theo group ownership; chi tiết quyền thực tế phụ thuộc loại volume, kubelet và runtime. Không giải quyết lỗi bằng `privileged: true` hay `chmod 777` không kiểm soát. Với Pod Security Restricted, các trường NNP, non-root, seccomp và drop capabilities được đặt tường minh.

### Bước 2 — Áp dụng và kiểm tra trạng thái

```bash
kubectl apply -f secure-storage-lab.yaml

kubectl -n secure-storage-lab wait \
  --for=condition=Ready pod/storage-probe --timeout=120s

kubectl -n secure-storage-lab get pod storage-probe -o wide
```

Nếu Pod không Ready, dùng `kubectl describe pod` để phân biệt lỗi image pull, admission, volume mount, tài nguyên hoặc quyền file. Không kết luận là lỗi securityContext khi chưa có bằng chứng.

### Bước 3 — Thử ghi đúng hai volume và chặn rootfs

```bash
kubectl -n secure-storage-lab exec storage-probe -c probe -- sh -ec '
  id
  printf "disk marker\n" > /work/disk/disk-marker
  printf "memory marker\n" > /work/ram/ram-marker
  test -f /work/disk/disk-marker
  test -f /work/ram/ram-marker

  if (printf "must fail\n" > /tmp/rootfs-marker 2>/dev/null); then
    echo "FAIL: root filesystem writable"; exit 1
  fi
  echo "PASS: both emptyDir volumes writable, rootfs read-only"
'
```

**Kỳ vọng:** ghi được vào cả hai emptyDir, nhưng không thể ghi file lên `/tmp` của rootfs vì chưa mount writable volume tại đó. Với ứng dụng thực tế cần `/tmp` writable, có thể gắn một emptyDir giới hạn vào `/tmp` thay vì tắt `readOnlyRootFilesystem`.

Nếu `/work/disk` hoặc `/work/ram` không ghi được, kiểm tra ownership/permission volume, `fsGroup` và các admission mutations thay vì chuyển cả container sang root.

### Bước 4 — Đọc dữ liệu và trạng thái hệ thống

```bash
kubectl -n secure-storage-lab exec storage-probe -c probe -- sh -ec '
  cat /work/disk/disk-marker
  cat /work/ram/ram-marker
  grep -E "^(Cap(Prm|Eff|Bnd)|NoNewPrivs):" /proc/1/status
'

kubectl -n secure-storage-lab get pod storage-probe \
  -o jsonpath='{.spec.volumes[*].name}{"\n"}'
```

**Kỳ vọng:** hai marker tồn tại trước khi xóa Pod; `CapEff` được giảm theo `drop: ALL` và `NoNewPrivs: 1` theo runtime Linux hỗ trợ. Không dùng `df -h` đơn lẻ để chứng minh `emptyDir.medium: Memory` có bảo đảm không ghi swap.

### Bước 5 — Xóa Pod, tạo Pod mới cùng tên, kiểm tra dữ liệu đã mất

```bash
kubectl -n secure-storage-lab delete pod storage-probe \
  --wait=true

kubectl apply -f secure-storage-lab.yaml

kubectl -n secure-storage-lab wait \
  --for=condition=Ready pod/storage-probe --timeout=120s

kubectl -n secure-storage-lab exec storage-probe -c probe -- sh -ec '
  test ! -e /work/disk/disk-marker
  test ! -e /work/ram/ram-marker
  echo "PASS: both emptyDir volumes reset for a new Pod"
'
```

**Đây là Pod mới**, cho dù tên hiển thị giống Pod cũ. Nếu chỉ container restart **bên trong cùng Pod**, emptyDir có thể vẫn còn; hai tình huống này cần phân biệt chính xác khi thiết kế lưu trữ ứng dụng.

### Bước 6 — Dọn lab

```bash
kubectl -n secure-storage-lab delete pod storage-probe \
  --ignore-not-found

# Chỉ xóa namespace nếu do chính bạn tạo và không có
# tài nguyên khác dùng chung:
# kubectl delete namespace secure-storage-lab
```

Lưu biên bản kết quả PASS/FAIL, **không** lưu nội dung secret vào bằng chứng học tập. Bài lab không chạy thử PV/PVC trên storage sản xuất.

## 12. PVC/CSI: lưu dữ liệu cần tồn tại sau Pod replacement

Trong Kubernetes, một **PersistentVolumeClaim (PVC)** yêu cầu tài nguyên lưu trữ; hệ thống có thể cấp PersistentVolume (PV) qua StorageClass và CSI driver. Ứng dụng mount PVC giống một volume, nhưng **vòng đời của backend** không nhất thiết trùng vòng đời Pod.

Ví dụ yêu cầu PVC cho bài lab độc lập, chỉ dùng nếu cluster có StorageClass tương thích và quota cho phép:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data
  namespace: secure-storage-lab
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
```

**Lưu ý quan trọng:**

- `ReadWriteOnce (RWO)` là access mode storage thường cho một **node** mount read-write, **không phải** bảo đảm chỉ một Pod truy cập; có thể có nhiều Pods trên cùng node tùy driver.
- `ReadWriteOncePod (RWOP)` giới hạn một Pod cho các CSI volume hỗ trợ và phiên bản phù hợp; vẫn cần kiểm soát quyền trong Pod.
- Access mode không tự là ACL/authorization nghiệp vụ và không thay filesystem permissions.
- `PersistentVolume.reclaimPolicy` quyết định hành vi khi PVC bị xóa: thường là `Delete` hoặc `Retain` tùy PV/StorageClass. **Delete** có thể dẫn đến xóa storage backend; **Retain** yêu cầu quy trình quản lý/xóa dữ liệu còn lại.
- Dù Pod bị xóa và PVC còn, dữ liệu vẫn có thể không sẵn sàng nếu node/zone/driver/backend hỏng. Cần backup/snapshot/replication theo RPO/RTO.
- “Persistent” không tự có **mã hóa at rest** hoặc **mã hóa in transit**; kiểm tra StorageClass, CSI driver, KMS key/permissions và network protocol.
- Volume filesystem có thể cần `fsGroup` hoặc init permission handling; không cấp quyền toàn namespace hay mount host rộng chỉ để xử lý UID.

### 12.1. StorageClass và đối tượng lưu giữ dữ liệu

```text
Pod (có thể được tạo lại)
    |
    └─ PVC trong namespace
          |
          └─ PV
                |
                └─ CSI / block / file / cloud backend
                      ├─ ACL / filesystem permission
                      ├─ Encryption & KMS
                      ├─ Snapshot / backup
                      └─ Reclaim policy
```

Chọn backend theo độ bền và consistency cần thiết: database không chỉ cần “PVC còn” mà còn cần filesystem hỗ trợ, backup nhất quán ở tầng ứng dụng, replication/restore và thử DR. Đối với nhiều ứng dụng web stateless, object storage hoặc database được quản lý có thể thích hợp hơn volume dùng chung giữa Pods.

## 13. hostPath trong Kubernetes: bind mount với ranh giới host

Ví dụ sau **chỉ để đọc và phân tích rủi ro**, không phải manifest khuyến nghị áp dụng:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: risky-host-access
spec:
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:REPLACE_WITH_DIGEST
      volumeMounts:
        - name: host-config
          mountPath: /host
          readOnly: true
  volumes:
    - name: host-config
      hostPath:
        path: /etc
        type: Directory
```

Mặc dù mount read-only, container vẫn có thể đọc nhiều file cấu hình nhạy cảm của node nếu quyền cho phép. Cấu hình này còn **vi phạm Kubernetes Pod Security Standards Restricted**. Không triển khai ví dụ vào cluster thật.

### 13.1. Những điều hostPath không bảo đảm

- Không có cùng dữ liệu trên mọi node; Pod reschedule sang node khác có thể thấy nội dung khác hoặc đường dẫn không tồn tại.
- Không có snapshot, encryption, backup hoặc access audit mặc định.
- File host bị ứng dụng sửa nếu mount read-write và quyền kernel cho phép; hệ quả có thể lan sang Pod khác hoặc host.
- Một hostPath read-only vẫn có thể làm lộ host credentials; việc chỉ đọc không đồng nghĩa cách ly.
- Kubelet/CSI/system agents có nhu cầu đặc biệt có thể dùng hostPath, nhưng phải có namespace/node pool riêng, admission exceptions theo phê duyệt và theo dõi.

**Ưu tiên:** ConfigMap/Secret projection cho cấu hình, PVC/CSI cho dữ liệu, Workload Identity cho API thay vì mount cloud credential của node. Tránh hostPath với ứng dụng thông thường.

## 14. Storage là một phần của mô hình bí mật và quyền truy cập

Một file bí mật có ít nhất ba bề mặt bảo vệ:

1. **Nguồn cấp và kiểm soát:** ai có quyền đọc secret từ vault/Secret API/identity provider?
2. **Đường phân phối:** qua API, môi trường, Kubernetes Secret volume, CSI hoặc tmpfs/agent.
3. **Trạng thái lúc dùng:** process memory, file được mount, logs/traces, crash dump, swap, snapshot và backup.

### 14.1. Kubernetes Secret không đồng nhất với tmpfs tự tạo

Kubernetes Secret lưu trong Kubernetes API và có thể tồn tại trong etcd. Kubelet thường dùng **tmpfs trên Linux node** cho các Secret volumes được project vào Pod, nhằm tránh lưu Secret volume ở storage không bay hơi trên node trong điều kiện triển khai thông thường.

Nhưng:

- Không tự bảo đảm mã hóa dữ liệu **trong etcd** nếu cluster chưa bật encryption at rest phù hợp.
- Người có quyền `get/list/watch secrets` qua API có thể truy cập dữ liệu; phải hạn chế RBAC và audit.
- Secret mount có thể bị đọc bởi mọi process/container được cấp mount và quyền file tương ứng.
- Thay đổi Secret có thể được phản ánh vào mounted files sau một độ trễ; mount bằng `subPath` không nhận cập nhật tự động theo cơ chế thông thường.
- Ứng dụng có thể tiếp tục giữ dữ liệu cũ trong memory hoặc connection pool dù file đã đổi.
- Cần kiểm soát backup, snapshot, log, memory dump, revoke/rotation và nguồn cấp secret.

**`emptyDir.medium: Memory` chỉ là một filesystem tạm.** Nó không tự có quyền truy cập, vòng đời versioning và rotation của Kubernetes Secret hoặc external secret store.

### 14.2. Docker tmpfs để giữ credential ngắn hạn

Nếu một ứng dụng bắt buộc đọc credential qua file, có thể gắn tmpfs vào đường dẫn riêng, cho agent hoặc entrypoint có quyền thấp ghi vào đó và giới hạn file mode. Nhưng vẫn cần:

- Nhận credential bằng workload identity hoặc kênh bảo vệ, không bằng cách hard-code trong Dockerfile/CLI command line.
- Cấp UID/GID đúng, không dùng `mode=1777` của lab cho thư mục chứa credential sản xuất.
- Chỉ mount cho container thật sự cần đọc; tách sidecars và quyền host.
- Có TTL/rotation, xử lý reload, theo dõi OOM/swap/dumps.
- Không dùng cùng một key dài hạn cho mọi container/namespace.

Một password tĩnh tồn tại nhiều tháng vẫn là **password tĩnh**, dù file bản sao được đặt trong tmpfs trong 10 phút.

## 15. Read-only root filesystem và volume permission là hai lớp riêng

Trong Kubernetes, baseline cho một ứng dụng stateless Linux:

```yaml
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
      image: registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_DIGEST
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: writable-cache
          mountPath: /run/cache
        - name: public-config
          mountPath: /etc/orders/config
          readOnly: true
  volumes:
    - name: writable-cache
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
    - name: public-config
      configMap:
        name: orders-public-config
```

**Đây là trích đoạn minh họa**, cần ghép vào Pod/Deployment hoàn chỉnh với ConfigMap tồn tại, app image digest hợp lệ, resources/limits, probes và permissions phù hợp. Nếu app cần ghi vào `/tmp` hoặc `/var/log`, hãy liệt kê rõ và mount vùng tạm thích hợp, không tắt rootfs read-only cho toàn bộ container.

### 15.1. Những điều cần xác minh trên process

- `id` và UID/GID thực tế.
- `/proc/1/status` cho `CapEff`, `CapBnd` và `NoNewPrivs`.
- `mount` hoặc `/proc/self/mountinfo` để thấy nguồn mount, flags RO/RW và mount types.
- Dùng lệnh ghi **trên file thử không nhạy cảm** để chứng minh path mong đợi bị chặn hoặc cho phép.
- Kiểm tra app thực sự hoạt động khi bị hạn chế; tránh tạo quyền ngoại lệ rộng chỉ vì một thư mục cache chưa được mount.

**Không tin vào YAML tĩnh nếu admission controller, CSI driver hay image startup process thay đổi hành vi.** Đọc spec được API server chấp nhận và quan sát trạng thái process thực tế.

## 16. Giới hạn tài nguyên, quota và khả năng chống DoS

Dữ liệu có thể gây lỗi dịch vụ ngay cả khi không chứa secret.

| Vùng lưu | Áp lực chính | Điều nên giám sát |
| --- | --- | --- |
| Writable layer container | Node local/ephemeral storage | Dung lượng rootfs, inode, I/O, log và eviction |
| Disk `emptyDir` | Node ephemeral storage | Volume usage, Pod ephemeral-storage, node pressure |
| Memory `emptyDir` / tmpfs | Memory của Pod/container và cgroup | Memory usage, OOMKilled, kernel swap config |
| Docker named volume local | Dung lượng device/driver backend | Capacity/quota, inode, lỗi I/O và backup |
| Bind mount host | Filesystem host cụ thể | Disk fill, host file integrity, access audit |
| PVC/CSI | Backend storage, quota, IOPS, network | PV fullness, latency, snapshot/backup và availability |

### 16.1. `sizeLimit` không thay thế `resources.limits`

Đặt `emptyDir.sizeLimit: 24Mi` không bảo đảm app chỉ dùng 24 MiB RAM tổng cộng. Một Pod có thể chứa app memory, tmpfs file data, page cache và nhiều container. Ngược lại, limit memory quá thấp có thể khiến process bị OOMKill khi ghi tmpfs trước khi đạt `sizeLimit`.

Với disk emptyDir, cần cấu hình giới hạn ephemeral storage phù hợp và lưu ý cách kubelet đo dữ liệu, logs và writable layers phụ thuộc node filesystem layout. Đừng dựa vào một dòng `df -h` ở trong container để suy ra toàn bộ quota/node capacity.

### 16.2. Phòng chống đổ đầy storage

- Chặn upload không giới hạn, giới hạn số lượng file và kích thước cache.
- Dùng streaming/object storage cho nội dung lớn, không giữ cả payload trong tmpfs.
- Ghi log stdout/stderr với chính sách xoay vòng/tập trung; tránh ghi file log khổng lồ trong rootfs.
- Đặt memory/ephemeral-storage requests/limits và cảnh báo theo SLO.
- Kiểm thử điều kiện đầy disk, OOM, node pressure và khôi phục; không dùng secret thật trong dữ liệu thử.
- Thống nhất ai có trách nhiệm dọn state trong named volume/PVC sau khi service bị gỡ.

## 17. Backup, restore, encryption và xóa dữ liệu đúng cách

### 17.1. “Dữ liệu còn” khác “dữ liệu được backup”

Một named volume hoặc PVC có thể còn sau khi container/Pod bị xóa, nhưng vẫn có thể mất dữ liệu do hỏng node/disk, lỗi người vận hành, ransomware, storage driver hoặc sai thao tác reclaim. Cần:

1. **Phân loại dữ liệu**: stateless cache, quan trọng nghiệp vụ, secret, chứng cứ điều tra.
2. **RPO/RTO** và loại consistency cần thiết: crash-consistent, filesystem-consistent hay application-consistent (đặc biệt database).
3. **Backup/snapshot** đúng backend; hiểu object versioning, replica lag, khóa mã hóa và IAM.
4. **Thử restore** vào môi trường tách biệt, đối chiếu dữ liệu và quyền truy cập; không chỉ nhìn “backup job succeeded”.
5. **Retention và xóa theo chính sách**: cả bản gốc, snapshot, backup, bản sao DR và log.
6. **Audit người thực hiện** thao tác xóa/restore/thay policy, giới hạn quyền để CI/build job không có quyền xóa toàn bộ storage.

### 17.2. Xóa file không đồng nghĩa xóa mọi bản sao

- Xóa file ở writable layer có thể chỉ tạo whiteout nếu file gốc nằm trong image layer; byte trong image/registry vẫn tồn tại.
- Xóa file ở volume có thể không xóa bản backup/snapshot/replica.
- Xóa PVC với reclaim `Delete` có thể xóa storage backend, nhưng **không bảo đảm** xóa mã hóa mọi bản sao và snapshot.
- Bỏ mount tmpfs kết thúc đường truy cập vào dữ liệu nhưng không nên tự nhận là cryptographic erasure trong mọi cấu hình swap/memory dump.
- Nếu **secret bị lộ**, phải revoke/rotate credential và điều tra nơi phát tán; thao tác `rm` chỉ là một phần của xử lý sự cố.

### 17.3. Mã hóa at rest và in transit

| Lớp | Câu hỏi cần kiểm tra |
| --- | --- |
| Disk/volume local | Filesystem/device có mã hóa và quản lý khóa như thế nào? |
| PV/CSI backend | StorageClass có bật encryption, đúng KMS key/role/region không? |
| NFS/SMB/file volume | Network mount có mã hóa và xác thực peer không? |
| Object storage | Bucket encryption, access policy, versioning và lifecycle ra sao? |
| Backup/snapshot | Có mã hóa riêng, phân quyền phục hồi và audit không? |
| Kubernetes Secret | API/etcd encryption và RBAC thế nào, ai truy cập được mounted files? |

**Gắn volume không tự động tạo TLS hoặc mã hóa.** Những câu hỏi này phải được trả lời bằng tài liệu cấu hình backend và kết quả kiểm chứng, không dựa vào tên `secure-volume`.

## 18. Bài tập tình huống

### Tình huống A — Lưu ảnh upload vào `/tmp/uploads`

Một Pod web triển khai trên Kubernetes ghi file upload vào `/tmp/uploads` của rootfs và được scale từ một Pod thành ba Pod.

**Đánh giá:** File không chia sẻ giữa Pods, dễ mất khi container được tạo lại và có thể đổ đầy ephemeral storage. Với upload cần giữ, ưu tiên object storage hoặc PVC/backend thiết kế phù hợp; dùng emptyDir tạm cho quá trình upload có TTL/quota rồi chuyển sang durable storage.

### Tình huống B — Mount `/var/run/docker.sock:ro` để “chỉ xem container”

Một CI container không cần docker daemon API đầy đủ nhưng mount Docker socket của host ở chế độ read-only.

**Đánh giá:** Read-only mount không biến Unix socket thành API read-only. Giao tiếp với daemon vẫn có thể thực hiện qua socket nếu process được phép kết nối. Cần tránh mount socket hoặc thay bằng builder cô lập/API proxy áp quyền tối thiểu đã review.

### Tình huống C — Dùng memory emptyDir cho database production

Đội triển khai đặt data directory của database vào `emptyDir.medium: Memory` vì muốn tốc độ cao, nhưng database phải sống sau Pod replacement.

**Đánh giá:** Sai vòng đời. Memory emptyDir mất khi Pod bị xóa; còn đẩy dữ liệu vào memory và tăng rủi ro OOM. Cần PVC/managed database với replication và backup/restore được kiểm chứng.

### Tình huống D — “Xóa secret khỏi image” bằng `RUN rm`

Dockerfile sử dụng `COPY prod.key /tmp/prod.key`, chạy build, sau đó `RUN rm /tmp/prod.key`. Team tuyên bố image cuối không có secret.

**Đánh giá:** Secret có thể vẫn nằm trong lower layer/cache đã phát hành; xóa ở layer sau không xóa byte ở layer trước. Cần rotate secret, sửa pipeline dùng secret mounts, rebuild sạch và xử lý image/registry/cache theo quy trình.

### Tình huống E — Có PVC thì chắc chắn an toàn

Một StatefulSet dùng PVC động, không biết StorageClass, quyền KMS, reclaim policy hay lịch backup. Reviewer chấp thuận vì “PVC tồn tại lâu”.

**Đánh giá:** Chưa đủ. PVC nói về yêu cầu storage và lifecycle, không tự chứng minh encryption, HA, backup, RPO/RTO hoặc quyền filesystem.

### Tình huống F — ConfigMap chứa password

Password database được đặt trong ConfigMap gắn read-only và vì vậy được coi là secret an toàn.

**Đánh giá:** Không đúng. ConfigMap không phải kho secret; read-only mount chỉ hạn chế sửa qua mount, không thay quyền truy cập giá trị. Dùng Secret/external secret store được phân quyền, rotate credential và không phát tán vào log.

### Tình huống G — tmpfs nên có thể lưu mọi thứ

Ứng dụng ghi 2 GiB cache vào tmpfs trên Pod giới hạn 512 MiB RAM, sau đó OOM.

**Đánh giá:** Memory tmpfs tiêu thụ tài nguyên thật. Đặt sizeLimit/memory limits dựa vào workload, tránh cache quá lớn trong RAM, monitor OOM và dùng disk-backed/cache backend khi thích hợp.

### Tình huống H — Delete Pod rồi tự tin dữ liệu đã bị xóa

Một Pod có Secret volume, PVC, memory emptyDir và file upload ở writable layer. Team xóa Pod và kết luận mọi dữ liệu đã được xóa.

**Đánh giá:** Sai với PVC/backups và có thể sai với dữ liệu đã xuất hiện ở log/memory/cache/node. Cần inventory từng nơi lưu, scope quyền và các bản sao; dùng quy trình revoke/retention/delete phù hợp.

## 19. Mẫu runbook chọn storage trước khi triển khai

Một quy trình review thực tiễn:

1. **Inventory đường dẫn**: với mỗi thư mục app ghi, ghi rõ nội dung, kích thước dự kiến, owner và TTL.
2. **Định nghĩa vòng đời**: cần tồn tại qua process/container restart, Pod replacement, node outage hay cluster disaster?
3. **Xác định trust boundary**: ai có quyền mount, đọc, sửa, snapshot, xóa và restore?
4. **Chọn primitive**:
   - ephemeral nhỏ, không nhạy cảm: disk emptyDir/cache có quota;
   - temporary memory: memory emptyDir/tmpfs có size/memory limit;
   - state cần giữ: PVC/CSI hoặc managed storage;
   - config tĩnh: image/ConfigMap mount chỉ đọc;
   - secret: workload identity + secret store/projection, kiểm tra phân quyền;
   - host data: tránh bind/hostPath nếu có lựa chọn khác.
5. **Giảm quyền ghi**: read-only rootfs, drop capabilities, NNP, non-root UID; chỉ mount RW path cần thiết.
6. **Kiểm tra runtime thực tế**: Pod spec, mount flags, file mode, UID, quota, lỗi ghi/đọc và negative tests.
7. **Thiết lập backup/restore**: nếu state tồn tại dài hạn, kiểm tra encryption, RPO/RTO, retention và reclaim.
8. **Đặt metrics/cảnh báo**: capacity, inode, I/O, RAM, ephemeral storage, OOM, backup failure.
9. **Quản lý thay đổi**: StorageClass/CSI upgrades, volume expansion, node pool migration, key rotation, app version changes.
10. **Diễn tập xóa/khôi phục**: mọi thao tác phải ở lab/replica được phê duyệt, không dùng state sản xuất làm vật thử.

### 19.1. Ma trận quyết định một trang

| Câu hỏi | Nếu **có** | Nếu **không** |
| --- | --- | --- |
| Dữ liệu phải sống sau Pod replacement? | PVC/managed DB/object storage | emptyDir/tmpfs có thể phù hợp |
| Dữ liệu là secret? | Secret manager, hạn chế mount/quyền, rotate | ConfigMap/ordinary volume nếu thích hợp |
| Dữ liệu cần nhiều Pods truy cập? | Backend/CSI hỗ trợ chia sẻ và concurrency | Có thể dùng emptyDir trong một Pod |
| Dữ liệu chỉ là file cache nhỏ? | Disk/memory emptyDir với quota | Xem state retention/backup |
| Container có cần sửa rootfs? | Xem có thể tách writable directory ra volume không | Bật read-only rootfs |
| Có yêu cầu hostPath? | Review an ninh, node scope, admission exception | Không mount host filesystem |
| Phải phục hồi sau node/zone failure? | Backup/replication/DR tests | Tài nguyên ephemeral có thể chấp nhận |

## 20. Checklist đưa lên production

### Phân loại và lựa chọn

- [ ] Mọi thư mục được ứng dụng ghi đã được phân loại (cache, state, secret, log, upload).
- [ ] Không lưu dữ liệu bền vững quan trọng trong container writable layer hoặc emptyDir.
- [ ] Named volume/PVC có owner, quota, vòng đời và quy trình deprovision rõ ràng.
- [ ] Không coi `hostPath` là PVC; hạn chế hostPath bằng admission/policy và review.
- [ ] Không dùng tmpfs cho cache quá lớn hoặc dữ liệu cần giữ sau Pod replacement.
- [ ] Hiểu sự khác nhau giữa Docker container restart, recreate, và Kubernetes container restart/Pod recreation.
- [ ] Có kiểm tra copy-up/whiteout và hiểu xóa file image không xóa secret khỏi lower layer.

### Quyền và cô lập

- [ ] Rootfs read-only ở workload tương thích; writable mounts chỉ ở path cần thiết.
- [ ] Pod/container chạy non-root, drop capabilities, bật no_new_privs và seccomp phù hợp.
- [ ] Bind mounts/volumes read-only khi không cần ghi; mount Secret chỉ vào container cần dùng.
- [ ] Không mount Docker/CRI socket hoặc host credentials vào workload thông thường.
- [ ] UID/GID, fsGroup, file mode, SELinux/LSM và CSI mount policy được kiểm tra thực tế.
- [ ] Đã thử negative test đối với các đường dẫn không được phép ghi/đọc.
- [ ] Kubernetes Restricted admission thực thi theo namespace; không chỉ ghi nhãn cảnh báo.

### Dữ liệu và vòng đời

- [ ] Có memory/ephemeral-storage requests/limits và emptyDir sizeLimit phù hợp.
- [ ] Storage backend, mã hóa, KMS, quyền truy cập và audit được kiểm chứng.
- [ ] Backup/snapshot/replica và **restore test** đạt RPO/RTO yêu cầu.
- [ ] PVC/PV reclaim policy được ghi nhận trước khi xóa namespace/ứng dụng.
- [ ] Có kế hoạch xóa dữ liệu ở volume, snapshots, backups, node cache, logs theo retention.
- [ ] Secret không xuất hiện trong image layer, CI cache, Dockerfile, logs hoặc ConfigMap.
- [ ] Xử lý sự cố lộ secret bao gồm revoke/rotate, không chỉ xóa file.
- [ ] Monitoring dung lượng, inode, OOM, PVC mount failures và backup failures đã bật.

## 21. Câu hỏi tự kiểm tra

1. Vì sao file được sửa trong container writable layer không trở thành dữ liệu mới của image gốc?
2. Khi chạy `docker rm` một container, named volume có mặc định bị xóa theo không?
3. Hai container dùng cùng image có tự chia sẻ file ghi ở `/tmp` không?
4. Khác nhau cơ bản giữa named volume và bind mount về việc ai chỉ định đường dẫn lưu trữ?
5. Vì sao mount Docker socket ở chế độ read-only vẫn có thể nguy hiểm?
6. tmpfs có phải luôn là vùng lưu trữ “không bao giờ chạm disk” và tự động mã hóa không?
7. Kubernetes disk `emptyDir` còn dữ liệu khi container restart trong cùng Pod không? Khi Pod bị xóa?
8. `ReadWriteOnce` của PVC có phải một ACL cấm mọi Pod khác truy cập không?
9. `readOnlyRootFilesystem: true` có tự khiến mọi volume mount trở thành read-only không?
10. Vì sao xóa secret ở một Dockerfile layer sau không chắc loại được secret ở image?
11. Một Pod dùng memory emptyDir bị OOM; cần kiểm tra những giới hạn nào?
12. Nếu PVC có reclaim `Retain`, ai chịu trách nhiệm dọn dữ liệu cũ theo chính sách?

**Gợi ý:** (1) writable layer riêng theo container; (2) không, named volume có lifecycle độc lập; (3) không; (4) Docker/driver so với host path do người cấu hình chỉ định; (5) socket là kênh gọi API runtime; (6) không, cần xét swap/dumps và không có mã hóa mặc định; (7) thường có qua container restart, mất khi Pod bị xóa; (8) không; (9) không; (10) byte vẫn nằm trong lower layer/cache; (11) memory limit, tmpfs sizeLimit, app memory và node pressure; (12) quy trình quản lý PV/backend theo owner/StorageClass/reclaim plan.

## 22. Tài liệu để đối chiếu khi triển khai

- [Docker: Storage overview](https://docs.docker.com/engine/storage/) — container writable layer, storage driver, volumes và bind mounts.
- [Docker: Volumes](https://docs.docker.com/engine/storage/volumes/) — named/anonymous volumes, propagation, `volume-nocopy` và vòng đời.
- [Docker: Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — host paths, quyền mount, read-only và giới hạn.
- [Docker: tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/) — Linux tmpfs, memory và khả năng liên quan tới swap.
- [Kubernetes: Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — emptyDir, hostPath, projected volumes và volumeMounts.
- [Kubernetes: Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PVC/PV, access modes, reclaim policies.
- [Kubernetes: Local ephemeral storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage) — requests/limits và eviction.
- [Kubernetes: Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — non-root UID, fsGroup, readOnlyRootFilesystem.
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — mức Restricted và các giới hạn hostPath.
- [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Secret volume, quyền API, rotation và tác động lưu trữ.

Cơ chế cụ thể thay đổi theo Docker/CRI, kernel, StorageClass, CSI driver và hệ điều hành. Khi triển khai thật cần kiểm tra tài liệu **đúng phiên bản** và hành vi trên node/backend đang dùng.

## 23. Ghi nhớ

**Writable layer** là phần có thể ghi riêng của container, tiện cho dữ liệu tạm nhưng không bảo đảm bền. **Docker volume** tách state khỏi container và cần quản lý owner/backup/encryption. **Bind mount** đưa đường dẫn host vào container nên có rủi ro vượt ranh giới host, kể cả khi chỉ đọc. **tmpfs** là vùng memory-backed thích hợp cho file tạm nhỏ nhưng không tự mã hóa, không bền và chịu giới hạn RAM/swap. Trong Kubernetes, hãy tách rõ **emptyDir theo vòng đời Pod**, **PVC/CSI cho dữ liệu cần giữ** và **hostPath là ngoại lệ nhạy cảm**. Kết hợp lựa chọn storage với rootfs read-only, non-root, permission, secret management, quota, backup/restore và kiểm thử vòng đời để bảo vệ dữ liệu khi container bị lỗi, bị thay thế hoặc bị xâm nhập.
