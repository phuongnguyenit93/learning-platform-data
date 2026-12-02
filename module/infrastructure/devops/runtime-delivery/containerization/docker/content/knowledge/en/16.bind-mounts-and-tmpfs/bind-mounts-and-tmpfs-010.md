# Chọn cơ chế lưu theo vòng đời, hiệu năng và yêu cầu di chuyển

## 1. Câu hỏi đúng không phải “mount nào nhanh nhất?”

Trong Docker, ứng dụng có thể ghi dữ liệu vào **writable layer** của container, **named volume**, **bind mount**, **tmpfs** hoặc một hệ thống lưu trữ nằm ngoài host. Những cơ chế này không thể thay thế nhau trong mọi tình huống.

Ví dụ một hệ thống API có thể cần đồng thời:

- Mã nguồn và cấu hình được developer chỉnh ngay trên máy host.
- Database có dữ liệu phải còn sau khi nâng cấp image hoặc thay container.
- Vùng xử lý file tạm cần I/O nhanh nhưng có thể mất khi container dừng.
- File upload phải sẵn có khi chuyển dịch vụ sang host khác.
- Secrets không được đưa vào image hoặc ghi vào thư mục công khai.

Nếu dùng một bind mount cho mọi thứ, hệ thống sẽ gắn chặt vào đường dẫn của host. Nếu dùng tmpfs cho database, dữ liệu có thể mất khi container kết thúc. Nếu chỉ dùng named volume `local` rồi chuyển sang máy khác, dữ liệu **không tự đi theo**. Nếu ghi mọi file vào writable layer, xóa container sẽ xóa dữ liệu thuộc lớp ghi đó.

Vì vậy cần chọn theo **ba trục chính**:

1. **Vòng đời:** dữ liệu cần tồn tại bao lâu — trong một tiến trình, một container, nhiều lần tạo lại container hay qua sự cố host?
2. **Hiệu năng:** kiểu I/O nào quan trọng — độ trễ, IOPS, throughput, dung lượng, số lượng file, tính nhất quán hay giới hạn RAM?
3. **Di chuyển:** dữ liệu cần dùng trên một host, sang host khác theo kế hoạch hay đồng thời bởi nhiều node?

Đồng thời phải kiểm tra **bảo mật, quyền, backup và khả năng khôi phục**. Không có một mount type đáp ứng tối ưu mọi yêu cầu.

```mermaid
flowchart TD
    A["Dữ liệu ứng dụng cần ghi"] --> B{"Cần giữ sau khi xóa container?"}
    B -->|"Không"| C{"Nhạy với độ trễ và đủ nhỏ để giữ trong RAM?"}
    C -->|"Có"| T["tmpfs, giới hạn dung lượng và memory"]
    C -->|"Không"| W["Writable layer hoặc vùng tạm có quản lý"]
    B -->|"Có"| D{"Có cần thay host hoặc chia sẻ nhiều node?"}
    D -->|"Không"| E{"Muốn Docker quản lý vùng lưu?"}
    E -->|"Có"| V["Named volume + backup"]
    E -->|"Không"| M["Bind mount + quản lý host path"]
    D -->|"Có"| F["Backup/restore, replication, remote/shared storage"]
```

Sơ đồ là **điểm bắt đầu lựa chọn**, không phải quy tắc tuyệt đối: một database nhỏ vẫn cần consistency dù nằm trên một host; tmpfs có thể sử dụng swap; và remote filesystem chỉ an toàn nếu ứng dụng hỗ trợ semantics chia sẻ tương ứng.

## 2. Năm nơi dữ liệu có thể nằm

### 2.1. Writable layer của container

Khi chạy image, Docker cung cấp lớp filesystem có thể ghi ở phía trên các lớp chỉ đọc của image. Ứng dụng ghi vào đường dẫn không bị mount đè thì dữ liệu thuộc lớp ghi container.

```bash
docker run --rm alpine:3.20 sh -c \
  'echo ephemeral > /tmp/test.txt; cat /tmp/test.txt'
```

Trong lần chạy trên, file `/tmp/test.txt` chỉ thuộc container đó. Vì có `--rm`, container bị xóa khi lệnh kết thúc, và dữ liệu lớp ghi cũng không còn. Nếu **chỉ dừng rồi khởi động lại cùng container**, writable layer thông thường vẫn tồn tại; phải phân biệt `docker stop/start` với `docker rm` và tạo container mới.

Phù hợp cho thay đổi tạm nhỏ, không cần giữ lâu dài. Không nên dùng writable layer làm nơi lưu dữ liệu chính của database hay file upload cần phục hồi.

### 2.2. Named volume

Named volume là tài nguyên lưu trữ do Docker Engine/volume driver quản lý:

```bash
docker volume create lab-persistent
docker run --rm \
  --mount type=volume,source=lab-persistent,target=/data \
  alpine:3.20 \
  sh -c 'echo durable > /data/note.txt'
```

Container đã bị xóa, nhưng named volume thông thường vẫn tồn tại. Khi tạo container mới mount cùng volume từ **cùng Docker Engine**, ứng dụng tiếp tục đọc được file.

Driver `local` mặc định gắn với backend của một Docker host; **không tự replicate** sang host khác. Độ bền qua `docker rm` không đồng nghĩa backup, high availability hoặc lưu trữ phân tán.

### 2.3. Bind mount

Bind mount gắn một **file hoặc thư mục cụ thể trên host Docker daemon** vào container:

```bash
# Ví dụ trên Linux, giả định thư mục có sẵn trên host daemon:
docker run --rm \
  --mount type=bind,source=/srv/app-data,target=/data \
  alpine:3.20 ls -la /data
```

Đây là giải pháp phù hợp để xem/sửa mã nguồn lúc phát triển, đưa cấu hình đã quản lý trên host vào container hoặc kết nối với một thư mục ngoài Docker. Nhưng container phụ thuộc trực tiếp vào **sự tồn tại, quyền và nội dung** của đường dẫn host.

Trên Docker Desktop, Docker Engine cho Linux container thường chạy trong VM, có cơ chế chia sẻ file với Windows/macOS host. Với **remote Docker context**, `/srv/app-data` là đường dẫn phía **máy chạy daemon**, không phải máy đang gõ lệnh Docker.

### 2.4. tmpfs mount

Tmpfs là filesystem tạm của Linux dựa vào bộ nhớ và cơ chế quản lý bộ nhớ của kernel:

```bash
docker run --rm \
  --mount type=tmpfs,target=/run/work,tmpfs-size=67108864 \
  alpine:3.20 \
  sh -c 'printf "temp\n" > /run/work/message.txt; cat /run/work/message.txt'
```

Vùng này hữu ích cho file tạm, intermediate results và dữ liệu không cần giữ sau khi container kết thúc. Dữ liệu không nằm trong image layer hoặc named volume. Khi mount tmpfs mới ở container khác, nội dung cũ không còn.

**Không khẳng định tuyệt đối “tmpfs không bao giờ chạm đĩa”**: Linux có thể đưa trang tmpfs vào swap nếu hệ thống bật swap; hành vi còn tùy cấu hình kernel/container. Tmpfs **tiêu thụ bộ nhớ**, có thể gây áp lực bộ nhớ, OOM hoặc thất bại khi vượt giới hạn. Nó không phải lựa chọn mặc định cho dữ liệu bền vững hoặc secret cần bảo đảm chống ghi xuống disk.

### 2.5. Storage ngoài host

Để dữ liệu còn khi host bị mất hoặc workload chạy ở node khác, cần giải pháp như backup/restore, replication của database, remote/shared volume driver, block storage được quản lý hoặc object storage qua API.

Đây không chỉ là “thêm một kiểu `-v`”: backend phải bảo đảm **khả năng truy cập từ node mới, consistency, locking, quota, bảo mật, latency và recovery**. Ví dụ object storage rất phù hợp cho file upload lớn nhưng không hoạt động như một filesystem POSIX tùy ý nếu ứng dụng chưa được thiết kế theo API/semantics tương ứng.

## 3. Bảng quyết định nhanh theo vòng đời và khả năng di chuyển

| Cơ chế | Qua `stop/start` cùng container | Qua xóa và tạo lại container | Qua hỏng/chuyển host | Trường hợp nên dùng |
|---|---|---|---|---|
| Writable layer | Thường còn | **Không**, khi container cũ bị xóa | Không tự chuyển | Scratch nhỏ gắn với container |
| Named volume `local` | Còn | **Có**, khi volume chưa bị xóa và dùng lại đúng tên | **Không tự chuyển**; cần backup/restore hoặc backend khác | Database/số liệu stateful trên một host |
| Bind mount | Còn nếu dữ liệu host còn | Có, nếu tạo lại đúng host path | Không tự chuyển; phải chuyển dữ liệu host hoặc gắn lại shared filesystem | Source code dev, file cấu hình và thư mục host quản lý |
| Tmpfs | Chỉ còn trong vòng đời mount/container đang hoạt động; đừng dựa vào restart để giữ | **Không** | Không | File tạm, dữ liệu trung gian có thể tạo lại |
| Shared/remote storage có cấu hình đúng | Theo backend | Theo backend | Có thể, nếu backend/mount được thiết kế để chuyển node | Dịch vụ nhiều node hoặc cần failover |

Các cột “Có” **không có nghĩa dữ liệu an toàn trước lỗi ổ đĩa, xóa nhầm hoặc corruption**. Named volume có thể bị xóa bằng `docker volume rm` hoặc một số lệnh dọn dẹp; bind mount phụ thuộc lifecycle của filesystem host. Backup và phục hồi là trách nhiệm riêng.

### 3.1. Bảng đánh đổi về hiệu năng

| Cơ chế | Đặc tính thường gặp | Chi phí/giới hạn cần đánh giá |
|---|---|---|
| Writable layer | Có cơ chế filesystem nhiều lớp; tiện và không cần cấu hình | Overlay/CoW có thể gây chi phí ghi hoặc copy-up trong tình huống nhất định |
| Named volume `local` | Truy cập filesystem lưu trữ được Docker quản lý, phù hợp ghi lâu dài | Phụ thuộc loại ổ đĩa, filesystem, IOPS/quota, snapshot và host |
| Bind mount | Có thể I/O trực tiếp qua filesystem host trên Linux | Docker Desktop có thể thêm overhead chia sẻ file; quyền và đường dẫn host |
| Tmpfs | Truy cập từ RAM, có thể giảm độ trễ và ghi disk cho dữ liệu tạm | Giới hạn RAM, swap, áp lực memory và dữ liệu không bền |
| Storage qua mạng | Cho phép tách dữ liệu khỏi node chạy container | Latency, băng thông, độ khả dụng mạng, consistency, giá và giới hạn backend |

Không thể khẳng định “bind mount luôn nhanh hơn volume” hay “tmpfs luôn nhanh nhất cho mọi workload”. Kết quả còn tùy số file, pattern read/write, random/sequential I/O, page cache, host OS, filesystem, Docker Desktop VM, cgroups, network và cách ứng dụng đồng bộ dữ liệu.

## 4. Vòng đời phải được mô tả bằng sự kiện cụ thể

Một yêu cầu “dữ liệu phải bền vững” chưa đủ để chọn lưu trữ. Hãy đặt câu hỏi theo sự kiện:

1. **Ứng dụng/process kết thúc:** dữ liệu có cần giữ không?
2. **Container bị stop rồi start:** dữ liệu có cần giữ không?
3. **Container bị remove và recreate:** dữ liệu có cần giữ không?
4. **Image hoặc phiên bản ứng dụng thay đổi:** dữ liệu và schema có cần nâng cấp không?
5. **Docker Engine hoặc host khởi động lại:** dữ liệu có phải còn và có mount lại được không?
6. **Host hỏng hoàn toàn:** RPO/RTO của dữ liệu là bao nhiêu?
7. **Ứng dụng chạy thêm node:** cần chia sẻ, nhân bản hay phân vùng dữ liệu?

```mermaid
flowchart LR
    I["Image: chỉ đọc, phiên bản ứng dụng"] --> C["Container: writable layer"]
    C -->|"rm"| X["Writable layer bị loại bỏ"]
    C -->|"mount"| V["Named volume / bind host path"]
    V -->|"recreate cùng host"| C2["Container mới đọc lại dữ liệu"]
    V -->|"chuyển host"| M["Cần kế hoạch chuyển dữ liệu"]
    C -->|"tmpfs"| T["Dữ liệu chỉ sống với mount tạm"]
```

**Lưu ý về `--rm`:** cờ này xóa container khi kết thúc. Named volume được chỉ định bằng tên thường không bị xóa cùng container. Anonymous volume có thể được Docker xóa theo `--rm` và cơ chế lifecycle tương ứng. Vì vậy nên dùng **named volume** cho dữ liệu mà người vận hành phải tìm lại và quản lý rõ ràng.

## 5. Đọc đúng ngữ nghĩa mount và vị trí dữ liệu

Hai cú pháp chính trên Docker CLI:

```bash
docker run --mount type=volume,source=app-data,target=/data IMAGE
docker run --mount type=bind,source=/srv/app-data,target=/data IMAGE
docker run --mount type=tmpfs,target=/run/cache,tmpfs-size=67108864 IMAGE
```

| Thuộc tính | `type=volume` | `type=bind` | `type=tmpfs` |
|---|---|---|---|
| `source` | Tên volume hoặc nguồn theo driver | Đường dẫn host tuyệt đối/đường dẫn được daemon nhận | Không cần nguồn host |
| `target` | Đường dẫn trong container | Đường dẫn trong container | Đường dẫn trong container |
| Quản lý dữ liệu | Docker Engine/volume driver | Chủ sở hữu filesystem host | Kernel/runtime, tạm theo mount |
| Quan sát | `docker volume ls/inspect` và `docker inspect` | `docker inspect` và filesystem host | `docker inspect`, cấu hình runtime/mount |
| Quyền chỉ đọc | Có thể dùng `readonly` | Có thể dùng `readonly` | Tùy options, thường tạo vùng tạm cần ghi |

### 5.1. Cú pháp `-v` ngắn và giới hạn

```bash
docker run --rm -v app-data:/data alpine:3.20 ls /data
docker run --rm -v /srv/app-data:/data:ro alpine:3.20 ls /data
```

Ở lệnh đầu, `app-data` là tên volume; ở lệnh sau `/srv/app-data` là đường dẫn host cho bind mount. Dạng ngắn `-v` có thể **tự tạo thư mục nguồn host khi thiếu** trong một số tình huống bind mount, làm che lỗi gõ sai đường dẫn. Với `--mount type=bind`, nguồn thông thường phải tồn tại trước, nên dễ phát hiện sai cấu hình hơn.

Đối với tmpfs, Docker có `--tmpfs /run/cache:rw,size=64m` trên môi trường hỗ trợ; `--mount type=tmpfs` rõ ràng hơn khi muốn thống nhất cách đọc cấu hình.

### 5.2. Dữ liệu trong image có thể bị che bởi mount

Giả sử image có `/app/default-config.yml`. Nếu bind mount thư mục host vào `/app`, các tệp ở `/app` trong image **bị che** khi container chạy. Tmpfs mount cũng có thể che nội dung ở đường dẫn target.

Với **volume mới rỗng**, Docker có thể *populate* nội dung từ thư mục target của image vào volume khi mount lần đầu, trừ khi tắt bằng tùy chọn `volume-nocopy`. Volume đã có dữ liệu thì nội dung của nó che thư mục target của image.

Điều này quan trọng khi:

- Cập nhật image mới nhưng ứng dụng vẫn đọc cấu hình cũ trong volume.
- Dùng bind mount thư mục host đang trống và tưởng các file trong image bị xóa.
- Mount tmpfs vào đúng thư mục chứa tệp runtime cần thiết rồi gặp lỗi không tìm thấy file.
- Dockerfile khai báo `VOLUME` hoặc Compose tạo anonymous volume mà không dự kiến trước.

Luôn kiểm tra **source**, **target** và nội dung tồn tại sau mount thay vì chỉ xem lệnh `docker run` thành công.

## 6. Hiệu năng: nhìn vào workload, không chỉ tên mount

### 6.1. Hiểu chi phí copy-on-write

Với storage driver kiểu overlay/CoW, container writable layer hoạt động dựa trên filesystem nhiều lớp. Khi ghi đè một tệp vốn chỉ có ở image layer bên dưới, runtime có thể phải thực hiện *copy-up* vào lớp có thể ghi. Điều này gây overhead với một số workload ghi/ghi lại file lớn hoặc nhiều metadata.

Named volume và bind mount không ghi dữ liệu ứng dụng qua writable layer ở đường dẫn được mount, nên phù hợp hơn cho các luồng ghi có vòng đời dài. Tuy nhiên chúng vẫn phải chịu giới hạn của **filesystem và thiết bị lưu trữ thực tế**. Việc chuyển dữ liệu ra volume không tự làm SSD chậm thành nhanh.

### 6.2. Docker Desktop và hiệu năng bind mount

Khi Linux container chạy trong Docker Desktop trên macOS/Windows, một số bind mount từ thư mục của host phải đi qua cơ chế chia sẻ file giữa hệ điều hành host và Linux VM. Những workload có **hàng nghìn file nhỏ và thao tác metadata liên tục** có thể chậm hơn khi cùng file tree nằm trong volume do Linux VM quản lý.

Ví dụ phát triển Node.js:

- Bind mount mã nguồn để editor trên host và ứng dụng trong container cùng nhìn thấy thay đổi.
- Đặt thư mục cài package hoặc cache phát sinh nhiều file vào named volume khi phù hợp, thay vì buộc mọi I/O phụ thuộc host-file sharing.
- Kiểm tra tính đúng đắn của hot reload/file watchers, quyền và mục tiêu phát triển trước khi tối ưu.

Đây là **hướng đo đạc**, không phải quy tắc bắt buộc cho tất cả phiên bản Docker Desktop hoặc hệ điều hành.

### 6.3. Tmpfs nhanh vì dùng bộ nhớ, nhưng có giá

Tmpfs có thể rất phù hợp với file tạm nhỏ bị ghi/xóa nhiều lần. Tuy nhiên:

- Dữ liệu chiếm **RAM/page cache** và có thể ảnh hưởng memory accounting/limits của container.
- Nếu bị giới hạn `tmpfs-size`, ghi quá dung lượng có thể gặp `No space left on device`, dù filesystem disk trên host còn chỗ.
- Khi container hoặc host chịu áp lực bộ nhớ, có thể xảy ra OOM hoặc swap tùy cấu hình.
- Tmpfs không phù hợp với file cần giữ sau khi container bị thay thế.
- Ghi vào tmpfs không bảo đảm dữ liệu bí mật chưa từng được ghi ra swap/backup của môi trường host.

Ví dụ giới hạn khoảng 64 MiB:

```bash
docker run --rm \
  --memory 256m \
  --mount type=tmpfs,target=/run/cache,tmpfs-size=67108864 \
  alpine:3.20 \
  sh -c 'df -h /run/cache; mount | grep /run/cache'
```

`--memory` và `tmpfs-size` không thay thế nhau: một giới hạn tài nguyên của container (tùy kernel/cgroup), một giới hạn dung lượng của mount. Các giá trị này chỉ để minh họa và cần được đo theo workload thực.

### 6.4. Kiểm thử hiệu năng có ý nghĩa

Đừng chỉ chạy `dd` một lần rồi kết luận. Một phép thử nên ghi nhận:

| Câu hỏi | Dữ liệu cần đo |
|---|---|
| Ứng dụng đọc/ghi loại file nào? | Kích thước file, số lượng file, random/sequential I/O |
| I/O bị nghẽn ở đâu? | Throughput, IOPS, latency p95/p99, CPU, memory, filesystem |
| Dữ liệu có cần `fsync`/durability không? | Độ trễ khi đồng bộ đĩa và hành vi khi crash |
| Hệ thống chạy ở đâu? | Linux native, Docker Desktop VM, remote host, network storage |
| Có chịu tải đồng thời không? | Số readers/writers, lock contention và consistency |
| Giới hạn dữ liệu là gì? | Disk quota, tmpfs-size, memory limit, network bandwidth |

Với công cụ benchmark chuyên dụng như `fio` hoặc test nghiệp vụ, cần chuẩn hóa dataset, số lần chạy, trạng thái cache, đồng thời không thử nghiệm phá hoại trên data volume production. **Kết quả workload mới quyết định lựa chọn lưu trữ**, không phải một phép đo tổng quát duy nhất.

## 7. Thực hành: so sánh vòng đời ba loại mount và writable layer

Đây là lab tự chứa sử dụng `alpine:3.20`, không cần viết Dockerfile và không sử dụng dữ liệu thật. Các lệnh dành cho **POSIX shell trên Linux/macOS với Docker Engine cục bộ**; đối với PowerShell, Docker Desktop hoặc daemon từ xa, cần điều chỉnh cú pháp tạo thư mục và đường dẫn bind mount.

Chuẩn bị ở một thư mục bài tập không chứa dữ liệu sản xuất:

```bash
mkdir -p storage-lab-host
docker volume create storage-lab-volume
docker volume inspect storage-lab-volume
```

Nếu `storage-lab-volume` đã tồn tại và chứa dữ liệu không rõ chủ sở hữu, **dừng lab và chọn tên mới**, không xóa hoặc ghi đè.

### 7.1. Writable layer: chỉ gắn với container

```bash
docker run --rm alpine:3.20 \
  sh -c 'printf "layer-only\n" > /tmp/layer-note.txt; cat /tmp/layer-note.txt'

docker run --rm alpine:3.20 \
  sh -c 'test ! -e /tmp/layer-note.txt && echo "new container: file absent"'
```

Container thứ nhất được xóa sau khi hoàn thành; container thứ hai bắt đầu với lớp ghi mới, vì vậy không thấy `layer-note.txt`. Nếu **stop/start lại cùng container chưa xóa**, dữ liệu ở writable layer có thể còn. Thí nghiệm chỉ chứng minh dữ liệu writable layer **không tự chuyển sang container mới**.

### 7.2. Named volume: dữ liệu vẫn còn sau khi xóa container

```bash
docker run --rm \
  --mount type=volume,source=storage-lab-volume,target=/data \
  alpine:3.20 \
  sh -c 'printf "volume-record\n" > /data/note.txt'

docker run --rm \
  --mount type=volume,source=storage-lab-volume,target=/data,readonly \
  alpine:3.20 \
  cat /data/note.txt
```

Kết quả lần đọc thứ hai dự kiến là `volume-record`. Docker tạo **container mới** nhưng gắn cùng named volume. Không dùng `docker image ls` để tìm dữ liệu này: nó thuộc volume, không thuộc image layer.

### 7.3. Bind mount: dữ liệu nằm trong thư mục host

```bash
# source là đường dẫn có thật trên host Docker daemon.
docker run --rm \
  --mount "type=bind,source=$(pwd)/storage-lab-host,target=/work" \
  alpine:3.20 \
  sh -c 'printf "host-record\n" > /work/note.txt'

cat storage-lab-host/note.txt
```

Trên Linux với Engine cục bộ và quyền phù hợp, file host sẽ có nội dung `host-record`. Với Docker Desktop, thư mục phải được chia sẻ/cho phép mount; với remote daemon, `$(pwd)` của CLI có thể **không tồn tại trên máy daemon**, nên lệnh có thể thất bại hoặc dùng sai nguồn. Hãy chọn đường dẫn hợp lệ trên **host thực sự chạy Docker daemon** khi dùng remote context.

Bind mount cho phép host và container cùng truy cập file, nhưng cũng tạo khả năng container **sửa dữ liệu host** nếu mount ở chế độ ghi. Khi chỉ đọc, dùng `readonly`.

### 7.4. Tmpfs: dữ liệu không qua container mới

```bash
docker run --rm \
  --mount type=tmpfs,target=/run/work,tmpfs-size=67108864 \
  alpine:3.20 \
  sh -c 'printf "transient\n" > /run/work/note.txt; cat /run/work/note.txt'

docker run --rm \
  --mount type=tmpfs,target=/run/work,tmpfs-size=67108864 \
  alpine:3.20 \
  sh -c 'test ! -e /run/work/note.txt && echo "new tmpfs: file absent"'
```

Lần chạy thứ hai tạo một mount tmpfs riêng, không có file của container trước. Nếu ứng dụng cần dữ liệu sau restart/recreate, tmpfs không phải phương án đúng.

### 7.5. So sánh kết quả và kiểm tra Mounts

| Nơi ghi thử | Container mới có tự thấy dữ liệu cũ? | Vị trí tồn tại |
|---|---|---|
| `/tmp/layer-note.txt` trong writable layer | Không | Lớp ghi container cũ đã xóa |
| `/data/note.txt` trên named volume | Có, khi mount lại đúng volume | Backend của Docker Engine |
| `/work/note.txt` trên bind mount | Có, khi mount lại cùng host path | Thư mục host |
| `/run/work/note.txt` trên tmpfs | Không | Mount tmpfs của container đã kết thúc |

Muốn xem Docker thực sự gắn gì vào container, tạo một container lab tạm còn đang chạy:

```bash
docker run -d --name storage-lab-inspect \
  --mount type=volume,source=storage-lab-volume,target=/data \
  --mount "type=bind,source=$(pwd)/storage-lab-host,target=/host-data,readonly" \
  --mount type=tmpfs,target=/run/work,tmpfs-size=67108864 \
  alpine:3.20 sleep 600

docker inspect storage-lab-inspect --format '{{json .Mounts}}'
docker inspect storage-lab-inspect --format '{{json .HostConfig}}'
docker volume inspect storage-lab-volume

docker stop storage-lab-inspect
docker rm storage-lab-inspect
```

`.Mounts` cho biết các mount mà daemon báo cáo, đặc biệt Type/Source/Destination/RW đối với volume và bind mount. Tùy hình thức khai báo/phiên bản Engine, cấu hình tmpfs có thể nằm trong dữ liệu cấu hình host hoặc metadata mount thích hợp. `docker volume inspect` **chỉ cung cấp metadata của Docker volume**, không phải danh sách mọi bind/tmpfs mount.

### 7.6. Dọn lab không làm mất dữ liệu thật

Sau khi xác nhận đây đúng là volume thử nghiệm và không còn container tham chiếu:

```bash
docker volume inspect storage-lab-volume
docker ps -a --filter volume=storage-lab-volume

# Có thể làm mất dữ liệu bên trong named volume:
docker volume rm storage-lab-volume
```

Thư mục `storage-lab-host` và file `note.txt` là **dữ liệu host**; lệnh `docker volume rm` không xóa chúng. Chỉ xóa thủ công sau khi kiểm tra đường dẫn, owner và nội dung. Không đưa `docker volume prune`, `docker system prune` hoặc lệnh xóa đệ quy vào bước dọn mặc định trên máy có thể chứa dữ liệu quan trọng.

## 8. Docker Compose: kết hợp nhiều cơ chế trong một service

Ví dụ một ứng dụng cần giữ dữ liệu nghiệp vụ, đọc cấu hình từ host và dùng cache tạm:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: volume
        source: app_data
        target: /data
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
    tmpfs:
      - /run/cache:size=64m

volumes:
  app_data:
    labels:
      purpose: "persistent"
```

Đây là ví dụ cấu hình mount, không phải một ứng dụng sử dụng các thư mục đã khai báo. Trước khi chạy, thư mục `./config` phải tồn tại và có nội dung hợp lệ. `./config` được Compose phân giải theo quy tắc đường dẫn của project/Compose file; với remote deployment cần bảo đảm host daemon truy cập được đường dẫn thực.

Phân tích:

- `app_data` là named volume do Compose quản lý theo tên project trừ khi cấu hình tên khác; thích hợp cho dữ liệu cần giữ khi container được recreate.
- `./config` là bind mount read-only để container đọc cấu hình do host quản lý; cần chuẩn bị thư mục và quyền host.
- `/run/cache` là tmpfs giới hạn kích thước; dữ liệu có thể bị bỏ khi container được thay.

Về vòng đời, `docker compose down` thông thường **giữ named volume khai báo**; `docker compose down --volumes` có thể xóa volume dự án. Bind mount vẫn là dữ liệu host và tmpfs không tồn tại lâu dài. Không chạy `down --volumes` trên dự án có dữ liệu thật khi chưa kiểm tra backup/retention.

### 8.1. Một mẫu Compose cho môi trường phát triển

```yaml
services:
  web:
    image: node:24-alpine
    working_dir: /workspace
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - type: bind
        source: ./src
        target: /workspace/src
      - type: volume
        source: deps_cache
        target: /workspace/node_modules

volumes:
  deps_cache:
```

`./src` dành cho hot reload/chỉnh source trên host; `deps_cache` giúp lưu dependency tách khỏi host-file tree nếu workload phù hợp. Nếu dự án cần đồng bộ nội dung dependency thực tế, phải có bước cài package/kiểm tra lockfile trong môi trường container; **volume rỗng tự nó không cài Node modules**. Ví dụ không có tác vụ ứng dụng thực, chỉ minh họa cách phân chia mount.

## 9. Bảo mật: đường dẫn host, secrets và đặc quyền

### 9.1. Bind mount có thể cấp quyền sửa host

Nếu container có quyền ghi và bạn mount một thư mục nhạy cảm của host, tiến trình trong container có thể sửa các file được cung cấp. Mount `/var/run/docker.sock` còn có thể cho tiến trình trong container quyền điều khiển Docker daemon, thường dẫn đến mức đặc quyền rất cao trên host. **Không mount Docker socket vào ứng dụng không tin cậy**.

Nguyên tắc:

- Chỉ mount **đường dẫn cần thiết**, không mount cả `/` hoặc thư mục chứa nhiều dữ liệu ngoài phạm vi.
- Dùng `readonly` đối với code/config không cần thay đổi.
- Chạy ứng dụng bằng user ít đặc quyền, cân nhắc user namespaces/rootless, SELinux/AppArmor và giới hạn capabilities.
- Không tự ý thêm `--privileged` để giải quyết lỗi permissions.
- Giữ riêng quyền truy cập storage, secret và Docker daemon.

Một bind mount `readonly` giảm khả năng ghi **qua mount đó**, không chứng minh dữ liệu host an toàn trước mọi container hoặc tác nhân khác có quyền truy cập.

### 9.2. Tmpfs có thể hỗ trợ bảo vệ dữ liệu tạm nhưng không thay secret manager

Tmpfs phù hợp với dữ liệu trung gian mà ứng dụng không muốn ghi lâu dài vào image/volume. Tuy nhiên:

- Linux có thể swap trang tmpfs tùy cấu hình; không coi tmpfs là bảo đảm tuyệt đối “secret không bao giờ vào disk”.
- Nội dung trong tmpfs vẫn có thể bị tiến trình/nhà quản trị có quyền đọc khi container hoạt động.
- Lệnh `docker inspect`/log hoặc command-line arguments vẫn có thể làm lộ secret nếu bạn truyền giá trị không an toàn.
- Secret cần cấp qua cơ chế quản lý secrets có ACL, rotation, audit và vòng đời rõ ràng; tmpfs chỉ có thể là một phần của thiết kế.

Với BuildKit, `RUN --mount=type=secret` là cơ chế **build-time secret**, khác với mount tmpfs cho container đang chạy. Đừng trộn hai khái niệm.

### 9.3. Quyền UID/GID và khác biệt host

Dữ liệu trong bind mount/named volume có UID/GID và permission. Một container chạy `USER 10001:10001` có thể không ghi được volume tạo bởi root hoặc thư mục host không cho phép:

```bash
docker run --rm \
  --user 10001:10001 \
  --mount type=volume,source=storage-lab-volume,target=/data \
  alpine:3.20 sh -c 'id; ls -ldn /data'
```

Lệnh trên chỉ kiểm tra metadata, giả định volume lab còn tồn tại. Không dùng `chmod -R 777` hoặc tự thay ownership toàn thư mục host như cách chữa mặc định; cần xác định UID/GID của ứng dụng, mapping khi rootless/userns và quyền backend trước khi điều chỉnh có kiểm soát.

## 10. Khi phải chuyển workload sang host khác

Đây là tiêu chí thường bị bỏ sót nhất khi chọn mount.

| Cơ chế ở host A | Đem cùng image/Compose sang host B sẽ ra sao? | Cách xử lý |
|---|---|---|
| Writable layer | Container mới không có lớp ghi cũ | Không để dữ liệu quan trọng ở writable layer |
| Named volume với driver `local` mặc định | B có thể tạo volume cùng tên **nhưng khác dữ liệu** | Sao lưu/khôi phục, replication, shared/remote driver |
| Bind mount `/srv/data` | Trỏ tới `/srv/data` **trên B**, có thể thiếu hoặc khác dữ liệu | Chuyển file, chuẩn bị host path và quyền, hoặc chuyển sang storage ngoài host |
| Tmpfs | B tạo vùng tmpfs mới, rỗng | Thiết kế ứng dụng tạo lại dữ liệu tạm |
| External/shared storage | B có thể truy cập cùng dataset **nếu** backend, quyền, mount và consistency cho phép | Kiểm tra attach/detach, locking, network, failover và backup |

**Không nhầm Docker image với dữ liệu mount.** `docker save`/`docker load` hoặc push/pull image qua registry không tự mang theo nội dung của named volume hay bind mount. `docker commit` cũng không lưu các nội dung volume đã mount vào image commit.

### 10.1. Di chuyển named volume bằng bản sao có kiểm soát

Ví dụ tổng quát cho dữ liệu file **đã ngừng được ghi**, không dùng với database đang hoạt động:

```bash
# Trên host A, có volume tên app_data và thư mục backup-out đã tạo.
docker run --rm \
  --mount type=volume,source=app_data,target=/from,readonly \
  --mount "type=bind,source=$(pwd)/backup-out,target=/backup" \
  alpine:3.20 \
  tar -cf /backup/app-data.tar -C /from .

sha256sum backup-out/app-data.tar
```

Sau khi chuyển archive qua kênh đáng tin cậy đến host B và xác minh checksum:

```bash
# Trên host B: chỉ thực hiện với một volume mới, trống và được phép ghi.
docker volume create app_data
docker run --rm \
  --mount type=volume,source=app_data,target=/to \
  --mount "type=bind,source=$(pwd)/backup-out,target=/backup,readonly" \
  alpine:3.20 \
  tar -xf /backup/app-data.tar -C /to
```

Giả định `backup-out` tồn tại và được chia sẻ đúng với daemon mỗi host; không chạy với volume đã có dữ liệu cần giữ. Archive dạng tar thông thường không mặc nhiên đáp ứng toàn bộ yêu cầu ACL/xattr, ownership mapping hoặc snapshot nhất quán cho database.

Với PostgreSQL/MySQL/Redis hay dịch vụ có nhiều file cập nhật đồng thời, ưu tiên **backup/replication native của ứng dụng** và kiểm thử restore. Không chạy tar trực tiếp trên data directory đang ghi rồi mặc định bản sao hợp lệ.

### 10.2. Chuyển bind mount

Bind mount có thể được di chuyển bằng cơ chế quản lý file/host như snapshot, rsync hoặc dịch vụ cấu hình, nhưng phải:

1. Xác nhận đúng nguồn `source` trên host A và đường dẫn đích trên host B.
2. Phân loại file config, artifact bất biến, dữ liệu user và secrets (mỗi loại có quy trình khác).
3. Chốt ghi hoặc đồng bộ theo ứng dụng; bảo toàn quyền, symlink, metadata cần thiết.
4. Kiểm tra checksum và nội dung sau chuyển, không chỉ kiểm tra path tồn tại.
5. Khởi động container B, xác nhận bind mount vào đúng `target` rồi mới chuyển traffic.

Một đường dẫn `/srv/app-data` tồn tại trên cả hai host **không có nghĩa dữ liệu đồng nhất**. Nếu bind mount thực ra trỏ tới NFS hoặc network filesystem, cần hiểu chính xác backend và các giới hạn của nó trước khi lên kế hoạch failover.

### 10.3. Chia sẻ dữ liệu giữa nhiều writer

Nhiều container có thể mount cùng named volume hoặc cùng bind path, nhưng **khả năng truy cập chung không tự tạo consistency**. Hai tiến trình cùng ghi dữ liệu database vào một directory có thể làm hỏng dữ liệu nếu database không hỗ trợ mô hình multi-writer. Storage dùng chung vẫn cần locking, fencing, leader election/replication và chính sách recovery của ứng dụng.

## 11. Ma trận lựa chọn theo tình huống thực tế

| Tình huống | Lựa chọn khởi đầu | Vì sao | Điều phải bổ sung |
|---|---|---|---|
| Developer sửa source và muốn hot reload | **Bind mount** source từ host | Editor và container thấy cùng file | Quyền, file watcher, hiệu năng Docker Desktop |
| Cấu hình read-only do host quản lý | **Bind mount readonly** | Dễ audit/thay cấu hình từ host | Quản lý secret riêng, rollout cấu hình |
| File tạm nhỏ, xử lý nhiều lần, có thể tạo lại | **Tmpfs** | Tránh ghi disk cho dữ liệu trung gian | Giới hạn tmpfs/RAM, tránh rò secret và OOM |
| Cache tạm lớn, chấp nhận mất khi xóa container | Writable layer hoặc volume tạm tùy workload | Không cần độ bền dài hạn | Quota, tránh image bloat và disk full |
| Database trên một host | **Named volume** hoặc storage chuyên dụng | Tách dữ liệu khỏi lifecycle container | Backup nhất quán, giám sát, phục hồi |
| Database cần failover sang host khác | **DB replication/managed storage** | Local volume không tự chuyển host | RPO/RTO, fencing, consistency, runbook |
| File upload cần truy cập từ nhiều replica | **Object storage/shared service** nếu ứng dụng hỗ trợ | Giảm phụ thuộc vào host đơn lẻ | IAM, consistency, retention, CDN nếu cần |
| Bộ test cần scratch riêng mỗi lần chạy | **Tmpfs** hoặc writable layer | Tự hủy cùng test/container | Giới hạn RAM, không dùng cho báo cáo cần lưu |
| Build artifact cần xuất về workspace host | **Bind mount** hoặc Buildx output exporter | Bàn giao file cho host/CI | Quyền, checksum, path và cache |
| Dữ liệu cần khôi phục sang host mới nhưng chưa cần HA | **Named volume + backup/restore** | Quản lý local đơn giản | Sao lưu ngoài host, test restore, downtime |
| Nhiều node cùng đọc dữ liệu bất biến | Shared filesystem hoặc object storage phù hợp | Có một nguồn dữ liệu chung | Caching, permissions, consistency |

Đây là **đề xuất ban đầu**, không phải quyết định đã đo hiệu năng. Chọn phương án cuối bằng cách viết rõ RPO/RTO, throughput, IOPS, số lượng writer, dung lượng và giới hạn bảo mật của chính dịch vụ.

## 12. Cây quyết định theo các câu hỏi của kiến trúc sư

Một checklist ngắn giúp thống nhất giữa developer, DevOps và vận hành:

1. **Dữ liệu có thể tạo lại hoàn toàn không?** Nếu có và nhỏ, cân nhắc tmpfs; nếu không, tránh tmpfs/writable layer.
2. **Có cần tồn tại khi container bị recreate không?** Nếu có, dùng volume, bind mount hoặc dịch vụ ngoài host.
3. **Ai làm chủ dữ liệu?** Docker Engine, cấu hình host, hệ DB hay storage platform? Điều này quyết định backup/permission.
4. **Cần dùng lại trên host mới không?** Nếu có, phải có một cơ chế di chuyển/replication; tên volume/path không đủ.
5. **Có nhiều writer đồng thời không?** Nếu có, cần kiểm soát consistency/locking ở tầng ứng dụng/storage.
6. **Dữ liệu có nhạy cảm không?** Nếu có, xem xét cách mount, quyền, disk encryption, swap, logs và backup.
7. **Hiệu năng bị giới hạn bởi tài nguyên nào?** RAM, SSD, filesystem, host sharing hay mạng? Đo trên môi trường đích.
8. **Dữ liệu có được kiểm thử restore không?** Nếu chưa, chưa thể coi là giải pháp bền vững đáng tin cậy.

Một phương án tốt có thể kết hợp các cơ chế: **image chứa application code, bind mount read-only chứa cấu hình, named volume chứa state, tmpfs chứa scratch, object store chứa user uploads và DB replication bảo vệ dữ liệu giao dịch**. Không cần buộc mọi loại file vào một cơ chế duy nhất.

## 13. Những lỗi vận hành hay gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Xóa container xong mất dữ liệu | Ghi vào writable layer hoặc tmpfs | Xem `docker inspect .Mounts` và đường dẫn ứng dụng ghi |
| Named volume còn nhưng host mới không thấy dữ liệu | Local volume thuộc Engine A, B có volume khác | `docker context show`, `docker volume inspect` từng Engine; backup/restore |
| Dùng `-v` nhưng thấy thư mục host trống mới | Gõ sai bind source; Docker tự tạo host directory | Kiểm tra source; dùng `--mount type=bind` để dễ phát hiện thiếu path |
| Container không thấy file đã có trong image | Bind/tmpfs/volume đang che đường dẫn | Kiểm tra mount target và nội dung source |
| Cập nhật image nhưng file cấu hình vẫn cũ | Named volume chứa bản cũ và che nội dung image | Thiết kế migration/config rollout, không mong copy-up tự cập nhật |
| Tmpfs báo `No space left on device` | Vượt `tmpfs-size` | Kiểm tra `df` trong container và workload; không tăng size mù quáng |
| Container bị OOM khi dùng tmpfs | Dữ liệu tạm chiếm tài nguyên memory/swap | Theo dõi memory, tmpfs usage và cgroup limits |
| Bind mount chậm trên Docker Desktop | File sharing qua host/VM hoặc nhiều metadata operations | Benchmark, chuyển dependency cache vào volume nếu hợp lý |
| `Permission denied` trên volume | UID/GID/SELinux/mode/driver sai | Kiểm tra owner, mount mode, namespace và policy |
| Container vô tình sửa file host | Bind mount writeable rộng quá mức | Thu hẹp path, mount readonly và giảm đặc quyền |
| `docker volume ls` không thấy dữ liệu bind/tmpfs | Hai loại này không phải named volume | Dùng `docker inspect CONTAINER` và kiểm tra host/runtime |
| App đa node có state khác nhau | Mỗi node dùng local volume hoặc bind path riêng | Shared backend/replication và cơ chế đồng bộ |
| Hai instance cùng ghi làm corrupt dữ liệu | Nhầm shared mount với multi-writer safe storage | Thiết kế locking, single-writer/replication theo phần mềm |
| Sao lưu tar khi database đang chạy rồi restore lỗi | Backup không nhất quán | Dùng database-native backup hoặc snapshot coordination |
| `docker compose down --volumes` làm mất dữ liệu | Xóa volume project | Khôi phục backup nếu có; phân quyền và rà lệnh trước thao tác |

### 13.1. Bộ lệnh quan sát có tính chẩn đoán

```bash
docker context show
docker info --format 'Engine={{.Name}} Root={{.DockerRootDir}}'
docker volume ls
docker volume inspect storage-lab-volume

# Thay TEN_CONTAINER bằng tên/ID container thật còn tồn tại.
docker inspect TEN_CONTAINER --format '{{json .Mounts}}'
docker inspect TEN_CONTAINER --format '{{json .HostConfig}}'
docker inspect TEN_CONTAINER --format 'Status={{.State.Status}}'

docker system df -v
```

Các lệnh được nêu để **quan sát**; không tự sửa dữ liệu. `docker system df -v` có thể không phản ánh đầy đủ mức sử dụng của storage từ xa qua plugin hoặc một số backend đặc biệt. Với tmpfs, cần đo memory/mount; với bind mount, đo filesystem host; với remote storage, dùng công cụ giám sát riêng của nhà cung cấp.

## 14. Runbook chọn và chuyển cơ chế lưu trữ

Giả sử nhóm chuyển dịch vụ từ một Docker host đơn lẻ sang hai host có cân bằng tải. Trước khi copy file hoặc sửa Compose:

| Pha | Cần làm | Bằng chứng |
|---|---|---|
| Khảo sát | Liệt kê mount của từng container và nơi ứng dụng ghi dữ liệu | `docker inspect .Mounts`, volume/host path |
| Phân loại | Đánh dấu persistent, ephemeral, secret, generated, cache | Bảng phân loại data directory |
| Xác định SLA | RPO/RTO, số writer, throughput, IOPS, target host/platform | Yêu cầu được chủ sở hữu dịch vụ xác nhận |
| Chọn đích | Volume local + backup, external storage hoặc application replication | Thiết kế mount/backend/consistency |
| Chuẩn bị | Quyền, dung lượng, image digest, thư mục/mount, network | Kiểm tra khả năng mount và ghi ở môi trường test |
| Đồng bộ dữ liệu | Backup nhất quán hoặc replication theo ứng dụng | Snapshot/backup ID, checksum, replication lag |
| Kiểm thử | Startup, đọc/ghi, hiệu năng, phục hồi, logging | Smoke/integration test và bằng chứng restore |
| Cutover | Chốt writer, chuyển traffic, theo dõi lỗi | Change log, thời điểm cutover, dashboard |
| Rollback/retention | Có kế hoạch bảo vệ dữ liệu phát sinh sau cutover, chưa xóa nguồn sớm | Runbook rollback và lịch giữ backup |

**Bảo đảm chỉ một nguồn sự thật cho dữ liệu ghi.** Nếu host A và B cùng nhận request ghi vào hai bản dữ liệu local không đồng bộ, hệ thống có thể split-brain; việc chuyển ngược chỉ bằng đổi DNS là không an toàn.

## 15. Câu hỏi tự kiểm tra

1. Khi xóa container, dữ liệu trong writable layer, named volume `local`, bind mount và tmpfs khác nhau thế nào?
2. Vì sao named volume có thể tồn tại sau `docker rm` nhưng không tự xuất hiện trên Docker host khác?
3. `docker run --mount type=bind` trỏ đến đường dẫn của máy chạy Docker CLI hay máy chạy daemon? Điều gì đổi khi dùng remote context?
4. Vì sao đặt tên `mydata` cho volume trên hai host không tạo ra shared storage?
5. Tmpfs có thể dùng swap không? Vì sao nó không phải bằng chứng “secret không thể nằm trên disk”?
6. Vượt `tmpfs-size` khác gì vượt giới hạn `--memory` của container?
7. Khi nào bind mount thích hợp hơn named volume trong quá trình phát triển? Điều gì có thể khiến bind mount chậm trên Docker Desktop?
8. Nếu mount thư mục host trống vào `/app`, các file `/app` vốn có trong image sẽ như thế nào?
9. Nếu mount named volume đã có dữ liệu vào `/app`, cập nhật image có tự cập nhật các file cũ bên trong volume không?
10. Một server database cần dữ liệu bền qua host failure: chỉ dùng `local` volume có đủ không? Có những cách thiết kế thay thế nào?
11. Vì sao nhiều container cùng có quyền ghi một volume không tự bảo đảm consistency?
12. Khi sao lưu volume bằng tar, vì sao phải chốt ghi hoặc dùng cơ chế backup chuyên dụng nếu dữ liệu thuộc database?
13. Có thể dùng `docker volume ls` để tìm mọi bind mount và tmpfs của container không? Lệnh nào cho biết cấu hình mount của container?
14. Trước khi dùng `docker volume prune` hoặc `docker compose down --volumes`, cần xác minh điều gì?
15. Khi lựa chọn cơ chế lưu cho file uploads, logs, cache, secrets và database, tại sao không nên áp dụng một cơ chế cho tất cả?

### Gợi ý đối chiếu

- **Câu 1–4:** Writable layer theo container; named volume/bind giữ dữ liệu trên backend tương ứng; tmpfs tạm. Tên local không tạo replication; host daemon mới quyết định bind path.
- **Câu 5–7:** Tmpfs dùng tài nguyên memory và có thể swap; giới hạn dung lượng mount khác memory budget. Bind thuận tiện cho source dev, nhưng cần đo file sharing.
- **Câu 8–9:** Mount có thể che file image; volume mới rỗng có hành vi populate, volume đã có dữ liệu không tự nhận file mới từ image.
- **Câu 10–12:** Local volume không tự cung cấp HA; cần backup, replication hoặc shared backend đúng semantics. Multi-writer và backup nóng cần consistency.
- **Câu 13–15:** `docker inspect` cho thấy cấu hình mount, còn `docker volume ls` chỉ liệt kê volume; trước khi xóa cần xác định owner, backup và phạm vi; mỗi loại dữ liệu cần chiến lược riêng.

**Kết luận:** Chọn bind mount, tmpfs hay named volume không nên dựa vào cú pháp ngắn nhất. Hãy bắt đầu từ **vòng đời dữ liệu**, đo **hiệu năng của workload thật** và xác định **cách chuyển/khôi phục trên host khác**. Bind mount kết nối trực tiếp với filesystem host, tmpfs dành cho dữ liệu tạm có kiểm soát RAM, named volume tách state khỏi vòng đời container; còn tính sẵn sàng liên host đòi hỏi một giải pháp storage/replication và runbook riêng. Khi phân loại đúng dữ liệu và kiểm chứng backup, quyền cùng semantics truy cập, hệ thống Docker sẽ dễ phát triển, triển khai và vận hành an toàn hơn.
