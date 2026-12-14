# Dữ liệu còn lại sau khi container hoặc volume bị xóa

Một container chạy xong và biến mất khỏi danh sách `docker ps -a` **không có nghĩa mọi byte dữ liệu nó từng xử lý đã biến mất**. Dữ liệu có thể nằm trong named volume, bind mount, writable layer, image layer, cache build, log tập trung, bản sao lưu, snapshot hoặc thiết bị lưu trữ bên dưới. Tương tự, xóa một Kubernetes Pod, PVC hoặc cả namespace chưa chắc xóa được các bản sao đã tạo trước đó, và việc cloud volume không còn xuất hiện trong API không đồng nghĩa thiết bị vật lý đã được làm sạch theo yêu cầu.

Trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**, người học xây dựng tư duy bảo mật xuyên suốt **build → phân phối → chạy workload**: tạo image an toàn, quét lỗ hổng, SBOM, registry, giới hạn đặc quyền Linux, quản lý secrets, chính sách Pod/Kubernetes, bảo vệ runtime, giám sát và ứng phó sự cố. Bài thuộc chương **Lưu trữ an toàn** tập trung vào **data remanence** — hiện tượng dữ liệu vẫn còn ở một hoặc nhiều lớp lưu trữ sau hành động xóa ở lớp ứng dụng/orchestrator.

**Thông điệp quan trọng:** Cần phân biệt ba mức cam kết:

1. **Không còn hiển thị qua đối tượng logic:** container, file, volume, PVC hoặc snapshot không còn trong danh sách được truy vấn.
2. **Không còn truy cập được bởi chủ thể trái phép:** mọi đường tham chiếu, bản sao, backup, credential và quyền truy cập liên quan đã được xử lý.
3. **Đã làm sạch dữ liệu theo yêu cầu bảo mật:** có phương án sanitization/crypto-erasure thích hợp với loại thiết bị, driver và chính sách vòng đời, kèm bằng chứng kiểm chứng.

Xóa đối tượng bằng `docker rm`, `docker volume rm` hoặc `kubectl delete pvc` có thể giúp đạt mức thứ nhất, nhưng **không tự chứng minh** mức thứ hai hoặc thứ ba.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt dữ liệu trong **image layer**, **container writable layer**, **named/anonymous volume**, **bind mount**, **tmpfs**, **Kubernetes emptyDir**, **PVC/PV**, **CSI snapshot** và **backup**.
2. Giải thích vòng đời dữ liệu sau `docker rm`, `docker volume rm`, xóa Pod/PVC/PV, xóa snapshot hoặc thay đổi chính sách reclaim.
3. Nhận diện các bản sao còn lại trong logs, crash dumps, build cache, snapshot, object storage, replica và hệ thống quan sát.
4. Phân biệt **logical deletion**, **garbage collection**, **device sanitization**, **encryption at rest** và **cryptographic erase**.
5. Xây dựng kiểm soát giảm dữ liệu tồn dư bằng phân loại dữ liệu, vòng đời lưu giữ, mã hóa, RBAC, audit và xác minh trên từng backend.
6. Làm lab Docker chỉ dùng marker giả để thấy named volume tồn tại sau khi container biến mất, và lab Kubernetes xác nhận khác biệt giữa container restart, xóa Pod và `emptyDir`.
7. Đọc cấu hình StorageClass/PV/snapshot **không phá hủy** để đánh giá rủi ro dữ liệu sau khi PVC bị xóa và lập checklist xử lý an toàn.

## 1. Vì sao dữ liệu còn lại là vấn đề bảo mật?

Hãy xét dịch vụ xử lý hóa đơn. Ứng dụng nhận dữ liệu khách hàng, ghi file tạm, xuất kết quả vào volume, đồng thời in một phần request ra log. Khi container bị xóa vì sự cố, các dữ liệu sau vẫn có thể tồn tại:

- File trong **named volume** do container trước ghi; container khác có đủ quyền có thể mount lại.
- File trong **bind mount** trên máy host; xóa container không tác động đến thư mục host.
- Docker image chứa secret đã vô tình được `COPY` vào một layer, dù layer sau đã dùng `RUN rm`.
- Bản **PV snapshot** hoặc cloud disk snapshot tạo trước khi xóa volume.
- Bản **backup/object storage** do đội vận hành tạo; có lịch retention khác.
- **Centralized logs** hay artifact CI/CD chứa payload, token hoặc đường dẫn file nhạy cảm.
- Byte cũ trong block device, SSD flash translation layer, phân vùng copy-on-write hay bản sao lưu ở tầng storage, dù file đã bị unlink.

Hậu quả gồm: lộ dữ liệu cá nhân hoặc khóa truy cập, vi phạm yêu cầu retention/xóa dữ liệu, dữ liệu khách hàng cũ lọt vào workload mới khi tái sử dụng volume, hoặc rò rỉ qua bản sao mà người vận hành tưởng đã bị xóa.

Đây là vấn đề **bảo mật dữ liệu**, không chỉ là việc “ổ đĩa đã được giải phóng bao nhiêu GB”.

### Từ khóa cần tách biệt

| Khái niệm | Ý nghĩa | Cần cảnh giác |
| --- | --- | --- |
| **Logical delete** | Xóa tên tham chiếu/metadata hoặc tài nguyên khỏi API | Byte trên thiết bị, snapshot/backup vẫn có thể còn |
| **Unlink** | Xóa tên file trong filesystem | Process đang mở file descriptor có thể còn truy cập nội dung tới khi đóng |
| **Garbage collection (GC)** | Thu gom object/blob không còn tham chiếu | Không tương đương xóa an toàn trên thiết bị |
| **TRIM/discard** | Thông báo block không còn dùng cho thiết bị/backend | Không phải bảo đảm sanitization hay chống forensic trên mọi SSD |
| **Sanitization** | Làm cho dữ liệu không thể khôi phục theo tiêu chuẩn/rủi ro đã chọn | Cần quy trình, khả năng backend, chứng cứ và kiểm tra |
| **Cryptographic erase** | Làm dữ liệu mã hóa không thể đọc bằng cách hủy khóa cần thiết | Chỉ hiệu quả khi mã hóa đúng, khóa được tách biệt và không còn bản sao/khóa thay thế |
| **Retention** | Thời gian hệ thống cần giữ bản sao dữ liệu | Xóa quá sớm gây mất bằng chứng/vi phạm quy định; quá lâu tăng rủi ro |

## 2. Bản đồ nơi dữ liệu có thể còn tồn tại

```mermaid
flowchart TD
    A["Source / CI / build"] --> B["Image layer và build cache"]
    B --> C["Container runtime"]
    C --> D["Writable layer"]
    C --> E["Named / anonymous volume"]
    C --> F["Bind mount hoặc tmpfs"]
    C --> G["Stdout / stderr / log driver"]
    E --> H["PV / CSI backend / node storage"]
    H --> I["Volume snapshots / replicas"]
    H --> J["Backup / object storage"]
    G --> K["Central logging / SIEM"]
    D --> L["Filesystem / block reuse"]
    F --> M["Host path hoặc RAM / swap"]
```

Một tác vụ xóa ở **nút C** (container) không tự kích hoạt việc xóa dữ liệu ở các nút B, E, G, I, J hay K. Ngay cả khi storage backend thu hồi block, còn phải xét hạ tầng mã hóa, vòng đời snapshot/backup và thiết bị lưu trữ vật lý.

| Vị trí | Thường tồn tại tới khi nào? | Xóa container có xóa không? |
| --- | --- | --- |
| Image layers trong registry/local image store | Đến khi xóa tham chiếu và cơ chế GC/prune thực thi | **Không**; image tách biệt khỏi container |
| Build cache | Đến khi cache hết hạn/bị dọn theo policy | **Không**; có thể gồm layer/artifact trung gian |
| Container writable layer | Gắn với container, thường bị tháo khi container bị xóa | **Xóa về mặt logic** theo runtime, không chứng minh byte vật lý đã được làm sạch |
| Docker named volume | Độc lập với container; tồn tại đến khi bị xóa rõ ràng | **Không** |
| Docker anonymous volume | Docker tạo tên ngẫu nhiên; quy tắc loại bỏ phụ thuộc chế độ `--rm`/`-v` | **Không nên giả định tự biến mất** trong mọi quy trình |
| Docker bind mount | Thư mục/file tồn tại trên host | **Không** |
| Docker tmpfs mount | Memory-backed filesystem theo lifetime mount/container | Sau khi mount mất, vẫn cần xét swap, memory dumps và hạ tầng host |
| Kubernetes `emptyDir` | Suốt vòng đời Pod, qua restart container trong cùng Pod | Restart container: **không**; xóa Pod: kubelet dọn dữ liệu logic |
| Kubernetes PVC/PV | Quản lý độc lập với Pod; theo reclaim policy/backend | **Không**, xóa Pod không mặc định xóa PVC |
| CSI VolumeSnapshot, cloud snapshot, backup | Theo đối tượng snapshot, deletionPolicy, retention và backend | **Không** |
| Centralized logs / SIEM | Theo retention, archive, legal hold | **Không** |

### Một ví dụ “xóa nhưng còn dữ liệu”

```text
docker run --name api -v invoices-data:/var/lib/app ...
docker rm -f api
docker volume inspect invoices-data           # volume có thể vẫn còn
docker run --rm -v invoices-data:/data ...     # container khác có thể thấy dữ liệu cũ
```

Các dòng trên là **mô hình minh họa**, không phải lệnh yêu cầu thực hiện trên dữ liệu thật. Phần lab bên dưới sẽ dùng volume riêng và chuỗi marker giả.

## 3. Xóa container khác với xóa dữ liệu trong image

### 3.1 Writable layer: mất tham chiếu logic, không có chứng nhận sanitization

Hầu hết runtime container sử dụng cơ chế copy-on-write (ví dụ overlayfs) cho **writable layer** của từng container. Dữ liệu ghi vào filesystem của container mà không nằm trên volume/bind mount thường nằm ở lớp ghi này. Khi xóa container, runtime có thể tháo bỏ lớp ghi và giải phóng tài nguyên.

Tuy nhiên:

- Filesystem/SSD có thể giữ **byte cũ** cho đến khi block bị dùng lại hoặc xử lý discard theo backend.
- Snapshot ở tầng VM/host/block storage có thể đã ghi nhận nội dung trước thời điểm xóa.
- Dữ liệu còn trong file descriptor đang mở có thể chưa được giải phóng cho tới khi process thực sự kết thúc.
- Docker Desktop/remote daemon: lớp ghi thuộc **host/VM nơi Docker Engine chạy**, không nhất thiết nằm trên máy dùng Docker CLI.

Vì vậy, tuy người dùng không thể mount lại writable layer đã xóa qua Docker API bình thường, **không nên khẳng định xóa container là “secure erase”**.

### 3.2 Xóa file trong Dockerfile không xóa byte khỏi layer cũ

Ví dụ **không an toàn**:

```dockerfile
# MINH HỌA LỖI — KHÔNG DÙNG CHO SECRET THẬT
FROM alpine:3.23
COPY demo-token.txt /tmp/demo-token.txt
RUN rm -f /tmp/demo-token.txt
CMD ["sh"]
```

`COPY` tạo layer chứa file; `RUN rm` tạo thay đổi ở layer sau, có thể che file trong filesystem cuối nhưng **không xóa nội dung layer trước**. Tương tự, secret đưa qua `ARG`, `ENV`, lệnh shell hoặc build log có thể xuất hiện trong metadata/cache/provenance tùy cách build.

**Cách tốt hơn:** secret cần tại build time nên được cấp qua BuildKit `--secret` và mount tạm `RUN --mount=type=secret`; secret runtime dùng cơ chế secret store/CSI hoặc Kubernetes Secret với controls phù hợp. Không sao chép secret vào image, không ghi ra build args/layers, không in secret vào log.

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23
RUN --mount=type=secret,id=demo,target=/run/secrets/demo \
    test -s /run/secrets/demo && \
    printf '%s\n' 'Secret was present during build (value not printed)'
CMD ["sh"]
```

Secret mount giảm nguy cơ ghi giá trị vào image layer, **không bảo vệ nếu lệnh build tự copy/in nội dung secret ra layer/log hoặc đẩy nó vào network**. Cần review công cụ build và credential handling.

### 3.3 Image store, cache và registry

`docker image rm` loại bỏ tham chiếu image cục bộ (tùy các tag/container còn tham chiếu); `docker builder prune` hoặc lệnh dọn cache có thể thu hồi cache không còn dùng; registry có cơ chế xóa manifest/tag và garbage collection riêng. **Không** đồng nhất việc “tag biến mất” với “toàn bộ layer blob đã được xóa khỏi registry, mirror và backup”.

Việc truy tìm dữ liệu tồn dư phải bao gồm **local image cache, remote registry, mirror, build cache, CI artifact và backup**. Đừng dùng `docker system prune -a --volumes` như biện pháp “làm sạch” vì nó có thể xóa tài nguyên mà workload khác đang cần nhưng vẫn không bảo đảm sanitize ở tầng block.

## 4. Docker volumes: lifetime và sự khác biệt giữa loại mount

| Mount | Bản chất | Tác động khi xóa container | Điều cần bảo vệ |
| --- | --- | --- | --- |
| Named volume | Do Docker quản lý, có tên ổn định | Vẫn tồn tại và có thể tái sử dụng | ACL host, quyền mount lại, mã hóa và retention |
| Anonymous volume | Docker tạo tên ngẫu nhiên | Có thể bị dọn nếu xóa theo chế độ phù hợp, hoặc tồn tại mồ côi | Inventory volume không còn container dùng, policy cleanup |
| Bind mount | Đường dẫn host gắn vào container | File trên host không bị xóa cùng container | Quyền filesystem host, path review, mount read-only |
| tmpfs mount | Dữ liệu đặt trên memory-backed filesystem | Thường mất sau khi mount/container kết thúc | Swap/dump, node memory, process privileges |
| Image layer | Dữ liệu từ image | Không phụ thuộc xóa container | Registry/cache/bản sao, build hygiene |
| Container writable layer | Dữ liệu theo container cụ thể | Thường được loại khỏi namespace quản trị khi container xóa | Storage backend, snapshots, remanence vật lý |

### Phân biệt các lệnh Docker

- `docker stop CONTAINER`: dừng tiến trình; container và writable layer vẫn còn.
- `docker rm CONTAINER`: xóa đối tượng container và writable layer logic; **named volume không bị xóa**.
- `docker rm -v CONTAINER`: có thể loại bỏ anonymous volumes gắn với container; **named volumes thường không bị xóa**.
- `docker run --rm ...`: tự xóa container khi thoát; anonymous volumes gắn với nó có quy tắc dọn tương ứng, nhưng **named volume giữ nguyên**.
- `docker volume rm VOLUME`: xóa đối tượng volume chỉ khi không còn container tham chiếu; hậu quả ở backend phụ thuộc driver và loại storage, **không chứng nhận sanitization**.
- `docker compose down -v`: có thể xóa named volumes khai báo trong Compose và anonymous volumes của dự án, nhưng volume khai báo `external: true` không thuộc phạm vi dọn. Chỉ áp dụng khi đã hiểu chính xác dữ liệu bị ảnh hưởng.

**Không suy ra rằng volume “không còn được dùng” là “không chứa dữ liệu nhạy cảm”**: ngược lại, volume mồ côi có thể là nơi lưu giữ dữ liệu production lâu hơn dự kiến.

### Tác động của quyền trên Docker host

Người có quyền truy cập Docker daemon mạnh có thể tạo container mới và mount một named volume hợp lệ. Nhóm `docker` trên Linux thường có quyền rất rộng trên host. Vì vậy các lớp quan trọng gồm:

- Giới hạn ai có thể gọi Docker API và ai có thể sửa Compose stack/volume definitions.
- Không mount Docker socket vào container ứng dụng; không dùng `privileged` khi không cần.
- Giới hạn UID/GID, mount `readOnly` cho đường chỉ đọc, phân vùng workload và host khác trust domain.
- Mã hóa volume/storage theo classification, quản lý khóa riêng và luân chuyển quyền.
- Có audit volume attach/detach, access và delete theo khả năng backend.

## 5. Kubernetes: container, Pod, PVC và PV có vòng đời khác nhau

### 5.1 `emptyDir`: dọn theo Pod, không theo container

`emptyDir` được cấp khi Pod được gán node, **tồn tại trong vòng đời Pod**, dùng chung giữa các container trong Pod nếu được mount. Nếu một container crash rồi được restart **trong cùng Pod**, dữ liệu `emptyDir` vẫn tồn tại. Khi Pod thực sự bị xóa khỏi node, kubelet dọn dữ liệu logic của `emptyDir`.

`emptyDir.medium: Memory` dùng tmpfs, thường tính vào memory usage; `emptyDir` mặc định dùng filesystem trên node. **Cả hai đều không phải cam kết xóa vật lý không thể khôi phục**; xét swap, node snapshots, crash dumps và chính sách sanitization của hạ tầng.

### 5.2 PVC/PV: xóa Pod không xóa volume

PVC là yêu cầu lưu trữ của workload; PV đại diện tài nguyên lưu trữ gắn với cluster; backend thực tế có thể là cloud block volume, NFS, Ceph, SAN hoặc CSI driver riêng.

```mermaid
flowchart TD
    A["Pod"] --> B["PersistentVolumeClaim (PVC)"]
    B --> C["PersistentVolume (PV)"]
    C --> D["StorageClass / CSI driver"]
    D --> E["Storage backend"]
    E --> F["Snapshots / replicas / backups"]
    A -. "Xóa Pod" .-> G["PVC/PV thường vẫn còn"]
    B -. "Xóa PVC" .-> H{"PV reclaimPolicy?"}
    H -- "Retain" --> I["PV Released; dữ liệu/backend giữ lại"]
    H -- "Delete" --> J["Driver yêu cầu xóa volume backend"]
    J --> K["Chưa chứng minh snapshot/backup hoặc sanitize"]
```

Thao tác xóa PVC chỉ có thể hoàn tất khi không còn những cơ chế bảo vệ và Pod dùng claim theo điều kiện của Kubernetes/storage; các finalizers giúp tránh xóa nhầm tài nguyên đang sử dụng. **Không dùng `--force`/xóa finalizer thủ công để vượt bảo vệ dữ liệu**, trừ quy trình sự cố đã được quản trị cho phép.

### 5.3 `persistentVolumeReclaimPolicy: Retain` và `Delete`

| Reclaim policy | Sau khi PVC bị xóa | Rủi ro và trách nhiệm |
| --- | --- | --- |
| `Retain` | PV và backend thường được giữ lại cho admin xử lý/reclaim thủ công; PV có thể chuyển trạng thái `Released` | Dữ liệu cũ vẫn ở đó; cần xác minh chủ sở hữu, quyền, xử lý/xóa phù hợp trước tái sử dụng |
| `Delete` | Kubernetes/CSI provisioner yêu cầu xóa PV và storage asset backend theo driver | Không tự suy ra đã sanitize vật lý hoặc xóa snapshot, replica và backup độc lập |

**Cần đọc cấu hình PV thực tế**, không chỉ StorageClass hiện tại: PV đã provision có thể có reclaimPolicy riêng, và chính sách có thể được sửa bởi admin. Một StorageClass mới dùng `Delete` không làm thay đổi tự động ý nghĩa của mọi PV đã tồn tại.

Khi dùng `Retain` để bảo toàn bằng chứng điều tra, phải ghi rõ người chịu trách nhiệm bảo vệ, ai có quyền attach, thời hạn lưu giữ và khi nào sanitization được phép. **Không** để PV `Released` treo vô thời hạn với dữ liệu nhạy cảm.

### 5.4 Snapshot và bản sao lưu là các đối tượng độc lập

CSI VolumeSnapshot thường có:

1. `VolumeSnapshot` — đối tượng namespace yêu cầu hoặc tham chiếu snapshot.
2. `VolumeSnapshotContent` — đối tượng mức cluster liên kết với snapshot backend.
3. `VolumeSnapshotClass` — khai báo driver và `deletionPolicy` của snapshot content.

`deletionPolicy: Delete` hoặc `Retain` ở **VolumeSnapshotContent/VolumeSnapshotClass** điều khiển việc xử lý snapshot backend theo driver; **khác** với `persistentVolumeReclaimPolicy` của PV. Xóa PVC không mặc nhiên xóa VolumeSnapshot, cloud backup hay snapshot tạo ngoài CSI.

Snapshot có thể là **incremental/copy-on-write**, phụ thuộc block cũ hoặc chuỗi snapshot trước đó. Một bản backup lên object storage còn có versioning, cross-region replication và legal hold. Vì vậy, với yêu cầu xóa dữ liệu, phải kiểm kê **mọi bản sao** và quy tắc retention riêng của chúng.

## 6. Dữ liệu tồn dư ngoài volume: log, metrics, crash dump và backup

| Nơi ghi nhận | Ví dụ dữ liệu nhạy cảm | Cách giảm rủi ro |
| --- | --- | --- |
| Container stdout/stderr | Request body, token trong debug log | Không log secret/payload nhạy cảm; lọc/redact trước khi gửi |
| Node log files/journald | Log từ kubelet, runtime, systemd | Quyền file, rotation, retention, mã hóa/host access |
| Central logging/SIEM | Bản sao log sau khi Pod xóa | Access control, retention, tìm/xóa có kiểm soát theo policy |
| Crash/core dumps | Bộ nhớ process có token/khóa | Kiểm soát core dump, quyền truy cập, retention và mã hóa |
| Tracing/APM | URL, headers, SQL parameters | Mask dữ liệu, sampling và phân quyền truy cập |
| Database backup/replica | Bảng/record đã bị xóa trên hệ thống chính | Retention, PITR/WAL/binlog, quyền backup và quy trình xóa dữ liệu |
| Image registry/build cache | Secret được COPY vào layer hoặc metadata build | BuildKit secret mounts, scan history/metadata, lifecycle cache |
| Storage snapshot/mirror | Byte của volume ở thời điểm trước | Snapshot inventory, encryption, lifecycle và review ngoại lệ |

Kubernetes Secret mã hóa trong etcd (nếu encryption at rest được cấu hình) **không mã hóa tất cả PVC**. Secret mount qua tmpfs hoặc CSI có lifecycle khác với ứng dụng tự ghi secret ra disk/log. Không nên nghĩ rằng “đã dùng Secret object” là mọi bản sao của giá trị secret được tự động xóa sau khi Pod kết thúc.

Nếu secret đã bị đưa vào image, log hoặc backup, hành động phù hợp thường bao gồm **thu hồi/rotate secret**, tìm và xử lý các bản sao, thay đổi pipeline để ngăn tái diễn và cập nhật bằng chứng kiểm soát. Chỉ xóa container không loại bỏ rủi ro credential cũ vẫn có thể dùng.

## 7. Mã hóa và xóa dữ liệu: đảm bảo nào là thực chất?

### 7.1 Encryption at rest hữu ích, nhưng chưa giải quyết mọi bản sao

Mã hóa storage backend giúp giảm khả năng đọc dữ liệu khi mất thiết bị hoặc truy cập trái phép ở lớp block, **nếu** khóa được quản lý an toàn. Nhưng:

- Process có quyền mount volume và dùng khóa giải mã vẫn đọc được dữ liệu.
- Bản snapshot/backup có thể được mã hóa bằng khóa **khác**, hoặc được sao chép sang nơi có policy khác.
- Một khóa dùng chung cho nhiều volume có thể **không thể hủy để xóa một tenant** mà không ảnh hưởng tenant khác.
- Key rotation không nhất thiết hủy ngay mọi phiên bản khóa cũ/bản backup khóa.
- Việc xóa API key/application secret khác với hủy khóa mã hóa dữ liệu ở storage.

### 7.2 Cryptographic erase cần các điều kiện tiền đề

**Cryptographic erase** có thể là phương án phù hợp khi dữ liệu luôn được mã hóa bằng thuật toán và key management đúng yêu cầu, và **tất cả khóa cần để giải mã những bản mã liên quan đã thực sự bị hủy/không thể khôi phục** theo chính sách.

Cần xác minh:

1. Dữ liệu được mã hóa trước khi ghi lên thiết bị; không có plaintext swap/dump/temp file ngoài phạm vi.
2. Khóa mã hóa dữ liệu (DEK) đủ tách biệt cho đối tượng/tenant cần xóa.
3. Key encryption keys, backup của keys, escrow và cached keys không còn khôi phục được bản mã.
4. Snapshot/backup/replica nào dùng cùng DEK hay khóa khác; có bản plaintext ở pipeline nào không.
5. Có bằng chứng xóa và xác nhận nhà cung cấp/thiết bị hỗ trợ phương thức được quy định.

Hủy khóa dùng chung có thể làm mất dữ liệu của hệ thống khác; phải có **quy trình thay đổi và phê duyệt** trước khi crypto-erase. Không dùng `rm` hoặc `shred` một cách máy móc làm “xóa an toàn” trên SSD, thin provisioning, snapshots, CoW filesystem hay storage phân tán, vì copy và remapping có thể làm byte cũ tồn tại.

### 7.3 Media sanitization theo chính sách tổ chức

Khi phải loại bỏ thiết bị hoặc trả tài nguyên cho tenant khác, lựa chọn có thể gồm **clear, purge hoặc destroy** theo hướng dẫn sanitization phù hợp với loại thiết bị và mức nhạy cảm. Các thủ tục này do đội lưu trữ/bảo mật có thẩm quyền thực hiện, có record kiểm chứng và yêu cầu nhà cung cấp khi dùng managed storage.

**Không thực hành trực tiếp** thao tác ghi đè block device, wipe disk, `shred` hay hủy khóa thật trong khóa học. Các lệnh đó có thể gây mất dữ liệu ngoài phạm vi và không đảm bảo hiệu quả trên mọi nền tảng.

## 8. Lab A — Chứng minh named volume còn dữ liệu sau khi container biến mất

Lab chỉ dùng một marker giả `LAB_FAKE_MARKER_NO_SECRET_2026`, không dùng token thật. Mục tiêu: phân biệt vòng đời **container** và **named volume**, rồi xác minh việc xóa volume **ở lớp Docker API**. Lab **không** chứng minh byte đã được sanitize ở thiết bị.

### 8.1 Điều kiện và kiểm tra an toàn

Cần Docker Engine/CLI hoạt động trên máy thử nghiệm, shell Bash (Linux/macOS/WSL) và quyền tải image `alpine:3.23`. Mở thư mục lab riêng nếu muốn giữ ghi chép. Đặt tên volume rõ ràng và **không ghi đè một volume có sẵn**:

```bash
set -euo pipefail
VOL="secure-storage-009-lab"

if docker volume inspect "$VOL" >/dev/null 2>&1; then
  printf 'STOP: volume %s already exists; do not overwrite data\n' "$VOL" >&2
  exit 1
fi

docker volume create "$VOL"
docker volume inspect "$VOL" --format '{{.Name}} {{.Driver}} {{.Mountpoint}}'
```

`Mountpoint` có thể trỏ đến đường dẫn quản lý bởi Docker daemon (hoặc Linux VM nếu Docker Desktop). **Không** cần truy cập/xóa trực tiếp đường dẫn đó; mọi thao tác lab đi qua Docker API.

### 8.2 Ghi marker giả vào volume qua container ngắn hạn

```bash
docker run --rm \
  --mount "type=volume,src=$VOL,dst=/data" \
  alpine:3.23 sh -c \
  'printf "%s\n" "LAB_FAKE_MARKER_NO_SECRET_2026" > /data/marker.txt; cat /data/marker.txt'

# Container lab đã thoát và --rm đã xóa container.
docker volume inspect "$VOL" --format '{{.Name}}'
```

**Kết quả mong đợi:** marker được in; container đã bị xóa khi dừng; volume **vẫn tồn tại** vì đây là named volume.

### 8.3 Dùng container mới để đọc cùng dữ liệu

```bash
docker run --rm \
  --mount "type=volume,src=$VOL,dst=/data,readonly" \
  alpine:3.23 sh -c '
    test -f /data/marker.txt &&
    test "$(cat /data/marker.txt)" = "LAB_FAKE_MARKER_NO_SECRET_2026" &&
    printf "%s\n" "PASS: data survived deletion of the first container"
  '
```

**Ý nghĩa bảo mật:** Nếu attacker/nhân sự khác có quyền Docker đủ rộng để mount lại volume, họ có thể đọc dữ liệu còn lại tùy quyền filesystem bên trong. **Không** lấy bước này làm phương pháp kiểm tra dữ liệu production: chỉ dùng marker giả do chính lab tạo ra.

### 8.4 Xóa đúng volume lab và kiểm chứng ở lớp đối tượng

```bash
# Chỉ xóa volume tên cố định mà lab vừa tạo và không container nào còn dùng.
test "$VOL" = "secure-storage-009-lab"
docker volume rm "$VOL"

if docker volume inspect "$VOL" >/dev/null 2>&1; then
  printf '%s\n' 'FAIL: lab volume still exists' >&2
  exit 1
else
  printf '%s\n' 'PASS: volume object no longer exists in Docker'
fi
```

**Kết quả PASS chỉ chứng minh** Docker daemon không còn thấy volume object theo tên đã kiểm tra. Nó **không chứng minh** các block vật lý, snapshot VM, driver backend, logs hoặc backup đã được sanitize. Nếu lệnh xóa volume thất bại do “in use”, kiểm tra container đang dùng; không dùng `docker system prune --volumes` hoặc xóa toàn bộ dữ liệu Docker.

### 8.5 Bài học từ lab A

| Thao tác | Marker còn đọc được từ volume? | Bài học |
| --- | --- | --- |
| Ghi marker qua container đầu | Có | Data nằm trong named volume |
| Container đầu thoát với `--rm` | Có, bằng container thứ hai | Vòng đời container khác volume |
| Container thứ hai mount read-only | Có | Tách quyền đọc/ghi; volume có thể được tái sử dụng |
| `docker volume rm` thành công | Không còn mount volume bằng tên đó qua Docker API | Xóa logic, chưa phải chứng nhận sanitization |

## 9. Lab B — Bind mount: xóa container không xóa file host

Lab chỉ tạo một **thư mục tạm mới trên host thử nghiệm**, dùng marker giả rồi dọn file đã tạo. Không mount thư mục thật chứa mã nguồn, secrets, home directory hoặc dữ liệu dịch vụ.

```bash
set -euo pipefail

# mktemp tạo đường dẫn riêng; cần Bash và hệ thống có /tmp.
LAB_DIR="$(mktemp -d "${TMPDIR:-/tmp}/secure-storage-bind.XXXXXXXX")"
printf 'Lab directory: %s\n' "$LAB_DIR"

docker run --rm \
  --mount "type=bind,src=$LAB_DIR,dst=/data" \
  alpine:3.23 sh -c \
  'printf "%s\n" "LAB_BIND_FAKE_DATA" > /data/marker.txt'

# Container đã biến mất, nhưng file trong host bind mount còn đó.
test "$(cat "$LAB_DIR/marker.txt")" = "LAB_BIND_FAKE_DATA"
printf '%s\n' 'PASS: host file survived container deletion'

# Chỉ dọn đúng file và thư mục lab do mktemp tạo.
case "$LAB_DIR" in
  "${TMPDIR:-/tmp}"/secure-storage-bind.*) ;;
  *) printf '%s\n' 'Unexpected lab directory; refusing cleanup' >&2; exit 1 ;;
esac
rm -f -- "$LAB_DIR/marker.txt"
rmdir -- "$LAB_DIR"
printf '%s\n' 'PASS: lab host directory removed'
```

**Lưu ý:** Khi chạy Docker với daemon từ xa, `src=$LAB_DIR` được giải quyết trên **máy chạy daemon**, không nhất thiết là máy client chứa thư mục do `mktemp` tạo. Vì vậy lab chỉ phù hợp khi Docker daemon chạy **ngay trên Linux host thử nghiệm** và bind mount thực sự tham chiếu đường dẫn vừa tạo. Với Docker Desktop cần xem quy tắc file-sharing của VM; nếu không rõ đường dẫn, **không chạy** ví dụ này.

Xóa file tạm với `rm` chỉ giúp dọn **đối tượng logic** của lab, không phải chứng nhận xóa byte vật lý. Đó cũng chính là vấn đề mà bài học muốn minh họa.

## 10. Lab C — Kubernetes emptyDir: restart container khác xóa Pod

Lab sử dụng namespace độc lập, một Pod với `emptyDir` và marker giả. Không tạo PVC/PV, không tác động StorageClass hoặc backend production. Yêu cầu: `kubectl`, cluster thử nghiệm với quyền tạo namespace/Pod, image `busybox:1.36.1` có thể pull được. Nếu cluster có admission policy riêng về registry/Pod Security, sử dụng image đã được tổ chức phê duyệt thay vì nới lỏng bảo vệ.

### 10.1 Tạo Pod thử nghiệm

```bash
kubectl create namespace secure-storage-lab
```

Trong thư mục **lab cá nhân**, lưu `pod-emptydir.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: storage-demo
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 32Mi
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: scratch
          mountPath: /scratch
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Triển khai, xác minh Pod Ready và ghi marker:

Trường `fsGroup: 10001` giúp tiến trình non-root có quyền nhóm phù hợp trên volume `emptyDir` do kubelet quản lý; nếu cluster/storage plugin áp dụng quyền khác, hãy xác minh cách gán quyền mount thay vì chạy workload ở chế độ privileged.

```bash
NS="secure-storage-lab"
kubectl apply -n "$NS" -f pod-emptydir.yaml
kubectl wait -n "$NS" \
  --for=condition=Ready pod/storage-demo --timeout=120s

kubectl exec -n "$NS" storage-demo -- \
  sh -c 'printf "%s\n" "LAB_EMPTYDIR_FAKE_MARKER" > /scratch/marker.txt'

kubectl exec -n "$NS" storage-demo -- \
  sh -c 'test "$(cat /scratch/marker.txt)" = "LAB_EMPTYDIR_FAKE_MARKER"'
```

### 10.2 Kiểm tra dữ liệu sau khi tiến trình container restart

Trong môi trường lab **chỉ với Pod do bạn tạo**, có thể dùng `kubectl exec` gửi tín hiệu làm process PID 1 trong container thoát; kubelet sẽ restart container theo `restartPolicy: Always` mặc định, còn Pod vẫn là **cùng UID**.

```bash
BEFORE_UID="$(kubectl get pod storage-demo -n "$NS" -o jsonpath='{.metadata.uid}')"
BEFORE_RESTARTS="$(kubectl get pod storage-demo -n "$NS" -o jsonpath='{.status.containerStatuses[0].restartCount}')"

# Chỉ tác động container lab; kubectl exec có thể trả lỗi khi PID 1 thoát.
kubectl exec -n "$NS" storage-demo -- sh -c 'kill -TERM 1' || true

# Container restart bất đồng bộ; chờ cho restartCount tăng, không chỉ Pod Ready.
RESTARTED=false
for attempt in 1 2 3 4 5 6 7 8 9 10; do
  NOW="$(kubectl get pod storage-demo -n "$NS" -o jsonpath='{.status.containerStatuses[0].restartCount}')"
  if [ "$NOW" -gt "$BEFORE_RESTARTS" ]; then
    RESTARTED=true
    break
  fi
  sleep 2
done
test "$RESTARTED" = true
kubectl wait -n "$NS" \
  --for=condition=Ready pod/storage-demo --timeout=120s

AFTER_UID="$(kubectl get pod storage-demo -n "$NS" -o jsonpath='{.metadata.uid}')"
test "$BEFORE_UID" = "$AFTER_UID"
kubectl exec -n "$NS" storage-demo -- \
  sh -c 'test "$(cat /scratch/marker.txt)" = "LAB_EMPTYDIR_FAKE_MARKER"'
printf '%s\n' 'PASS: emptyDir survived container restart within the same Pod'
```

**Chú ý:** Cách buộc restart có thể thay đổi tùy image, signal handling hoặc security policy. Nếu `kill` bị từ chối hoặc restart count không tăng, ghi `INCONCLUSIVE`, **không** làm động tác mạnh trên Pod khác. Cần xác nhận restart thực sự diễn ra; chỉ việc Pod UID không đổi chưa đủ.

### 10.3 Xóa Pod rồi tạo lại: dữ liệu logic của emptyDir mới

```bash
kubectl delete pod storage-demo -n "$NS" --wait=true
kubectl apply -n "$NS" -f pod-emptydir.yaml
kubectl wait -n "$NS" \
  --for=condition=Ready pod/storage-demo --timeout=120s

NEW_UID="$(kubectl get pod storage-demo -n "$NS" -o jsonpath='{.metadata.uid}')"
test "$NEW_UID" != "$BEFORE_UID"

if kubectl exec -n "$NS" storage-demo -- test -e /scratch/marker.txt; then
  printf '%s\n' 'FAIL: marker unexpectedly exists in fresh emptyDir' >&2
  exit 1
else
  printf '%s\n' 'PASS: fresh Pod has no old emptyDir marker'
fi
```

**Ý nghĩa:** Pod mới có UID khác và được cấp `emptyDir` mới, không còn truy cập marker cũ qua mount. **Không** suy ra kubelet/node/backend đã sanitize mọi byte cũ trên ổ đĩa. Cần đối chiếu cách kubelet dọn thư mục, chính sách node storage và hạ tầng đĩa nếu có yêu cầu bảo mật cao.

### 10.4 Dọn namespace lab

```bash
# Chỉ xóa namespace nếu bạn là người tạo và không có workload của ai khác.
kubectl delete namespace secure-storage-lab
```

Không dùng `kubectl delete pvc -A`, xóa PV hoặc xóa StorageClass như một phần lab. Cấu hình CSI/PV sẽ được kiểm toán ở phần tiếp theo bằng lệnh **chỉ đọc**.

## 11. Lab D — Kiểm toán PVC/PV/snapshot mà không xóa dữ liệu

Bài này phù hợp cluster thử nghiệm hoặc môi trường có quyền **read-only** đối với storage objects. Không thực hiện thao tác xóa PVC/PV/snapshot thật và không xem nội dung file của khách hàng.

### 11.1 Kiểm tra StorageClass và PV reclaimPolicy

```bash
kubectl get storageclass \
  -o custom-columns=NAME:.metadata.name,PROVISIONER:.provisioner,RECLAIM:.reclaimPolicy

kubectl get pv \
  -o custom-columns=NAME:.metadata.name,STATUS:.status.phase,RECLAIM:.spec.persistentVolumeReclaimPolicy,CLASS:.spec.storageClassName,CLAIM:.spec.claimRef.name

kubectl get pvc --all-namespaces -o wide
```

**Cách đọc:**

- `PV.spec.persistentVolumeReclaimPolicy` là giá trị reclaim đang áp dụng cho PV.
- `StorageClass.reclaimPolicy` cho biết cấu hình thường áp dụng khi provision volume mới từ StorageClass đó.
- PV trạng thái `Released` với `Retain` có thể vẫn mang dữ liệu cũ; không cố attach để đọc nếu chưa được phê duyệt.
- Một PV `Delete` có thể được driver xóa backend bất đồng bộ; cần audit CSI/cloud để xác nhận kết quả.

Các cột hoặc quyền truy cập có thể khác nhau theo bản Kubernetes/plugin; nếu lệnh trả lỗi RBAC, ghi “không đủ quyền kiểm toán” thay vì tự cấp thêm quyền.

### 11.2 Kiểm tra snapshot khi CSI hỗ trợ

```bash
# Chỉ chạy khi cluster cài Snapshot CRDs/controller.
kubectl get volumesnapshotclass
kubectl get volumesnapshot -A
kubectl get volumesnapshotcontent
```

Nếu API trả “resource type not found”, snapshot CRD có thể chưa được cài; điều đó **không chứng minh không có snapshot ở cloud provider, backup tool hoặc storage backend**. Nếu API có đối tượng, tìm `VolumeSnapshotClass.deletionPolicy`, trạng thái readyToUse, nguồn snapshot, chủ sở hữu, retention và bản sao ngoài CSI.

### 11.3 Ma trận đánh giá an toàn từ metadata

| Kết quả kiểm toán | Giải thích | Việc cần làm |
| --- | --- | --- |
| PV `Retain` / `Released` | Storage backend có thể giữ data cũ chờ xử lý | Gán owner, giới hạn access và kế hoạch reclaim/sanitization |
| PV `Delete`, PVC đã xóa | Có yêu cầu xóa tài nguyên backend | Xác minh CSI/cloud audit; không suy ra sanitization |
| VolumeSnapshotClass `Retain` | Snapshot content/backend có thể giữ khi snapshot object bị xóa | Kiểm kê snapshot còn lại và retention |
| Backup độc lập còn tồn tại | Chính sách snapshot/PVC không quản backup | Theo dõi catalog, expiry, legal hold, encryption và quyền |
| Không thể đọc metadata | Thiếu RBAC hoặc API | Xin báo cáo từ storage admin, không suy đoán “không có dữ liệu” |

Phần kiểm toán này dùng metadata và chính sách. **Không cố mount PVC của dịch vụ khác để xem file** và không dùng “thử đọc” dữ liệu thật làm kiểm chứng bảo mật.

## 12. Quy trình xóa dữ liệu có kiểm soát từ đầu đến cuối

Một quy trình đúng nên tách thành các checkpoint và có người chịu trách nhiệm từng tầng.

```mermaid
flowchart TD
    A["Yêu cầu xóa / hết retention"] --> B["Xác định chủ sở hữu, phạm vi dữ liệu"]
    B --> C{"Có legal hold / yêu cầu bảo toàn?"}
    C -- "Có" --> H["Giữ bằng quyền hạn chế + audit"]
    C -- "Không" --> D["Kiểm kê live data + volumes + snapshots + backup + logs"]
    D --> E["Ngừng ghi mới / cô lập workload khi phù hợp"]
    E --> F["Xóa đối tượng logic theo runbook đã duyệt"]
    F --> G["Sanitization hoặc crypto-erase theo backend"]
    G --> I["Xác minh không còn access path, bản sao phải xóa"]
    I --> J["Ghi record xóa + giám sát trễ đồng bộ"]
```

### Bước A — Xác định yêu cầu nghiệp vụ và pháp lý

Ghi rõ dữ liệu nào, owner, classification (công khai/nội bộ/nhạy cảm), lý do xóa, thời gian đáp ứng, retention và legal hold. Cấm “xóa sạch” dữ liệu cần bảo toàn cho điều tra hoặc backup vận hành nếu chưa được phê duyệt.

### Bước B — Kiểm kê mọi bản sao và vòng đời

Thống kê:

- Runtime: container/Pod, writable layer, `emptyDir`, tmpfs.
- Storage: Docker volumes/bind mounts, Kubernetes PVC/PV, CSI driver, cloud disk.
- Replication/snapshot: volume snapshots, backups/PITR, mirror, database replicas.
- Chuỗi cung ứng: image layer/cache, CI artifacts, log build, registry.
- Quan sát: stdout/stderr, tracing, metrics labels, logs tập trung và archive.

Đánh dấu nơi lưu trữ nào không do chính team ứng dụng kiểm soát để phối hợp storage/security/backup owner.

### Bước C — Cô lập việc ghi và quyền truy cập

Tạm ngừng quá trình sinh dữ liệu mới ở phạm vi được duyệt (job, consumer, uploader), xử lý client retry/buffer, giới hạn access, thu hồi credential liên quan khi có rủi ro. Mọi thay đổi trên production phải có runbook, rollback và ghi nhận.

### Bước D — Loại bỏ đối tượng ở từng tầng

Dùng API quản trị đúng backend, đúng object ID và đúng quyền. Khi xóa Docker volume hoặc PVC, xác nhận không còn workload sử dụng. Với PV `Retain` và snapshot `Retain`, cần bước xử lý riêng bởi admin; không mặc định xóa object là xóa data.

### Bước E — Sanitization/crypto-erase và bản sao

Chọn phương án theo mức nhạy cảm và tính năng của backend, như encryption + key lifecycle hoặc sanitization từ nhà cung cấp. Kiểm kê snapshot/backup/replica từng vùng và điều kiện retention. Không chạy lệnh wipe thủ công trên shared storage/cloud block device.

### Bước F — Kiểm chứng và lập bằng chứng

Bằng chứng gồm:

- Danh sách ID tài nguyên và thời điểm trước/sau xử lý, không chứa dữ liệu khách hàng.
- Kết quả xóa logic (404/not found ở API hoặc backend audit) và tài nguyên phụ thuộc.
- Snapshot/backup catalog, trạng thái lifecycle, ngày hết retention, legal hold.
- Chứng cứ cryptographic erase/sanitization từ KMS, storage controller hoặc provider nếu áp dụng.
- Người duyệt, người thực hiện, exception, kết quả kiểm tra và việc cần theo dõi tiếp.

Một lệnh `kubectl get pvc` trả “NotFound” chỉ là **một bằng chứng nhỏ**: nó chưa đáp ứng mục tiêu “không còn bản sao phục hồi”.

## 13. Các tình huống thường gặp và quyết định phù hợp

| Tình huống | Phân tích đúng | Hướng xử lý |
| --- | --- | --- |
| “Đã xóa Pod, dữ liệu DB vẫn còn” | PVC/PV sống độc lập với Pod | Kiểm tra claim, reclaim policy, backup; đừng xóa DB thật để thử |
| “Docker volume còn sau khi xóa container” | Named volume không gắn lifetime container | Inventory, owner, retention và quyền mount |
| “Xóa file secret trong Dockerfile là đủ” | Layer cũ có thể chứa secret | Rebuild không chứa secret, rotate secret, xử lý image/cache/registry cũ |
| “PVC biến mất nên cloud disk đã sạch” | `Delete` là thao tác yêu cầu backend, chưa là sanitization | Xác nhận CSI/cloud audit, snapshot/backup và storage sanitization |
| “Snapshot của PVC bị xóa sẽ tự biến mất” | Snapshot có lifecycle/deletionPolicy riêng | Kiểm kê CSI và cloud snapshots, retention/hold |
| “Đã xóa volume nhưng dữ liệu vẫn có trong SIEM” | Log tập trung lưu bản sao độc lập | Giảm ghi log nhạy cảm, xử lý retention/yêu cầu xóa tại SIEM |
| “Chạy `shred` trên SSD thì chắc chắn xóa sạch” | SSD wear leveling, CoW, snapshots làm ghi đè không chắc đến mọi copy | Dùng quy trình sanitization/crypto-erase có chứng nhận |
| “Volume được mã hóa nên không cần kiểm soát quyền” | Workload có khóa vẫn đọc được volume | RBAC, IAM, key access, audit và tách tenant |
| “Xóa encryption key là xóa mọi dữ liệu” | Backup/escrow/khóa chung và plaintext copies có thể còn | Kiểm kê mọi khóa/bản sao, phê duyệt crypto-erase |
| “Container restart làm `emptyDir` trống” | `emptyDir` theo Pod, không theo container restart | Thiết kế secret/temp-file lifecycle theo Pod và dọn khi cần |
| “PV `Retain` được gắn cho tenant mới luôn an toàn” | Backend có thể giữ dữ liệu tenant trước | Reclaim và xử lý sanitization trước cấp lại |
| “Không thấy volumesnapshot CRD tức không có backup” | Snapshot có thể nằm ngoài Kubernetes | Kiểm tra backup catalog, cloud API và storage provider |

## 14. Ví dụ runbook xử lý credential lộ vào volume và log

Giả sử dịch vụ nhận credential đối tác rồi vô tình ghi nó vào `/var/lib/app/cache` (mapped volume) và in một phần giá trị trong stdout. Container đã bị xóa sau sự cố.

1. **Dừng phát sinh bản sao mới:** tắt đoạn code/logging lỗi theo quy trình, triển khai bản sửa đã kiểm chứng.
2. **Thu hồi/rotate credential:** coi token đã bị lộ, phối hợp chủ hệ thống đối tác; không đợi dọn storage xong mới rotate.
3. **Định danh volume:** truy từ manifest/deployment, Docker volume name hoặc PVC/PV ID; kiểm kê snapshot/backup; giới hạn quyền mount/attach.
4. **Định danh log:** kiểm tra log driver, node logs, shipper, SIEM retention, export và quyền truy cập; không đưa token nguyên văn vào ticket.
5. **Bảo toàn chứng cứ nếu cần:** xác định legal hold/forensic requirement, tách quyền đọc, ghi chain-of-custody; không tự xóa dữ liệu đang bị yêu cầu điều tra.
6. **Xử lý tất cả bản sao:** xóa logic và sanitization theo chính sách từng backend, có xác nhận từ storage/backup owner.
7. **Xác minh:** đảm bảo token cũ không còn hiệu lực, truy cập volume theo đường cũ đã bị chặn, snapshot/backup/retention được xử lý hoặc ghi exception.
8. **Ngăn tái diễn:** không ghi secret ra disk/log, dùng secret manager, đặt quyền runtime tối thiểu, kiểm soát volume lifecycle và log redaction.

**Đừng đánh giá hoàn tất chỉ bằng sự vắng mặt của container/PVC**. Tình huống này có hai nguồn dữ liệu (volume và log), có thể thêm snapshot/backup, nên phải xử lý hai nhánh và mọi bản sao phụ.

## 15. Checklist lưu trữ an toàn và vòng đời dữ liệu

- [ ] Có inventory rõ dữ liệu nằm ở image, cache, writable layer, named/anonymous volume, bind mount, `emptyDir`, PVC/PV, CSI backend và logs.
- [ ] Biết ai là owner/tenant của mỗi volume, classification, retention, legal hold và thời điểm được phép xóa.
- [ ] Container/Pod không ghi secrets vào image, `ARG`/`ENV`, build log hoặc filesystem khi có phương án secret mount/manager phù hợp.
- [ ] Docker daemon/API được phân quyền, hạn chế container tự mount volume hoặc bind path nhạy cảm; không mount Docker socket vào workload thường.
- [ ] Không nhầm `docker rm` với xóa named volume; có quy trình kiểm kê và xử lý orphaned volumes.
- [ ] Với bind mounts, biết chính xác đường dẫn host và cơ chế backup/snapshot ảnh hưởng đến nó.
- [ ] Dữ liệu nhạy cảm trên writable layer/`emptyDir`/tmpfs được thiết kế với lifetime thích hợp; xét swap, core dump và node snapshots.
- [ ] Có policy cho `persistentVolumeReclaimPolicy` và kiểm tra **PV thực tế**, không chỉ StorageClass mặc định.
- [ ] PV `Retain` có owner, ACL, thời hạn giải quyết và thủ tục xử lý trước khi dùng lại cho tenant khác.
- [ ] `VolumeSnapshotClass.deletionPolicy`, cloud snapshots, backup catalog, object versioning/replication và legal holds được kiểm kê riêng.
- [ ] Dữ liệu at rest được mã hóa theo yêu cầu; key lifecycle và phương án crypto-erase được review, tránh khóa chung không thể thu hồi từng tenant.
- [ ] Có quy trình sanitization phù hợp với HDD/SSD/cloud/shared storage, không dựa vào `rm`/`shred` đơn thuần.
- [ ] Có retention và redaction cho container stdout, node logs, tracing, SIEM, CI logs và crash dumps.
- [ ] Xóa PVC/volume không được dùng làm test phá hủy trên production; lab chỉ dùng marker giả và namespace/volume riêng.
- [ ] Báo cáo xóa phân biệt “object no longer found”, “no unauthorized access path” và “sanitization attested”.
- [ ] Có kiểm chứng qua backend audit, key management, snapshot catalog và quy trình theo dõi tác vụ xóa bất đồng bộ.
- [ ] Nếu phát hiện credential lộ, có runbook thu hồi/rotate và xử lý toàn bộ bản sao.

## 16. Câu hỏi tự kiểm tra

1. Vì sao `docker rm -f` không làm mất dữ liệu của một named volume?
2. Trong Dockerfile, tại sao `COPY secret` rồi `RUN rm secret` không bảo đảm image không chứa secret?
3. Sự khác biệt giữa container writable layer, image layer và bind mount là gì?
4. `docker volume rm` trả thành công chứng minh điều gì và **không** chứng minh điều gì?
5. Trong Kubernetes, khi container restart trong cùng Pod, dữ liệu `emptyDir` có mất không? Khi Pod mới có UID khác thì sao?
6. Xóa Pod có tác động mặc định như thế nào tới PVC/PV mà Pod đang mount?
7. PV reclaimPolicy `Delete` khác `Retain` ra sao? Vì sao `Delete` không đồng nghĩa secure erase?
8. `VolumeSnapshotClass.deletionPolicy` điều khiển đối tượng nào và khác gì với PV reclaimPolicy?
9. Vì sao xóa PVC hoặc VolumeSnapshot trong Kubernetes chưa chắc xóa được cloud backup?
10. Khi nào cryptographic erase hợp lý và vì sao nó nguy hiểm với key dùng chung?
11. Vì sao `shred` không phải phương pháp bảo đảm với SSD, CoW filesystem hoặc snapshot?
12. Nếu secret bị ghi vào volume và SIEM, bạn sẽ xử lý những bản sao nào, theo thứ tự nào?
13. Bạn sẽ lưu những bằng chứng gì để chứng minh dữ liệu đã được xóa **theo yêu cầu chính sách**, thay vì chỉ “không còn thấy trong UI”?
14. Những bài lab nào chỉ chứng minh **lifetime đối tượng logic**, không kiểm chứng sanitization vật lý?

## Tài liệu tham khảo

- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/): vòng đời Docker volumes, named/anonymous volumes và xóa.
- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): dữ liệu host và phạm vi mount.
- [Docker — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): memory-backed filesystem và các lưu ý.
- [Docker — Storage drivers](https://docs.docker.com/engine/storage/drivers/): writable layer, copy-on-write và image layers.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): dùng secret mounts thay vì ghi secrets vào image/build arguments.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): `emptyDir` và các kiểu volume.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC, reclaim policy `Retain`/`Delete` và lifecycle.
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/): VolumeSnapshot/Content/Class và deletionPolicy.
- [NIST — Media Sanitization](https://csrc.nist.gov/projects/media-sanitization): nguyên tắc đánh giá phương pháp xóa dữ liệu theo loại phương tiện.

**Ghi nhớ:** Container biến mất **không đồng nghĩa dữ liệu biến mất**. Named volume, bind mount, PV, snapshot, backup, log, image layer và thiết bị vật lý có vòng đời khác nhau. Với dữ liệu nhạy cảm, hãy phân loại, kiểm kê bản sao, kiểm soát quyền và mã hóa, xóa đúng đối tượng theo chính sách, chọn sanitization phù hợp và ghi bằng chứng độc lập. Đừng gọi một lệnh xóa logic là “xóa an toàn” khi chưa kiểm chứng toàn bộ đường tồn dư.
