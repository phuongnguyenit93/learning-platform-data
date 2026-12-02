# Bind mount liên kết đường dẫn máy chủ với đường dẫn trong container

## Mục tiêu và bối cảnh

Trong chương **Bind mount và tmpfs** thuộc module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, người học cần hiểu vì sao ứng dụng trong container có thể đọc hoặc ghi một tệp nằm ngoài image và writable layer của container. Một trong những cách làm phổ biến nhất là **bind mount**: gắn một đường dẫn cụ thể của máy chạy Docker vào một đường dẫn trong filesystem mà tiến trình container nhìn thấy.

Kiến thức này liên hệ trực tiếp với Docker Engine, Dockerfile, image/container, Compose, quản lý dữ liệu, bảo mật và chẩn đoán triển khai. Bind mount rất hữu ích trong phát triển (đồng bộ mã nguồn), khi đọc file cấu hình hay khi tích hợp thư mục host. Tuy nhiên, nó cũng có thể làm lộ dữ liệu host, che khuất file bên trong image và khiến deployment không hoạt động khi chuyển sang máy khác.

Sau bài học, bạn có thể:

1. Diễn giải chính xác mối quan hệ giữa **source trên máy chủ Docker** và **target bên trong container**.
2. Dùng `docker run --mount type=bind,...` hoặc `docker run -v host:container[:options]` đúng cú pháp và biết khác biệt khi source không tồn tại.
3. Kiểm chứng thay đổi tệp **hai chiều** giữa host và container, hiểu vòng đời dữ liệu sau khi dừng/xóa container.
4. Giải thích hiện tượng bind mount **che nội dung image** tại mount target và phân biệt nó với việc xóa file.
5. Phân biệt bind mount, Docker-managed volume, writable layer và `tmpfs`; chọn đúng loại storage cho workload.
6. Thiết kế mount tối thiểu quyền với `readonly`/`:ro`, quản lý UID/GID và tránh gắn nhầm thư mục nhạy cảm hoặc Docker socket.
7. Định nghĩa bind mount trong Compose, hiểu ràng buộc đường dẫn tương đối, Docker Desktop và Docker daemon ở xa.
8. Chẩn đoán lỗi source path, quyền truy cập, source là file/thư mục, SELinux và trạng thái mount thực tế bằng `docker inspect`.

> **Nguyên tắc:** Bind mount không “chép thư mục host vào image”. Nó làm một đường dẫn trên **host của Docker daemon** xuất hiện tại một vị trí trong **container**. Khi mount cho phép ghi, thay đổi tại vị trí đó có thể trực tiếp sửa dữ liệu host.

## 1. Bind mount là gì?

Giả sử máy Linux chạy Docker có thư mục `/home/dev/site` chứa:

```text
/home/dev/site/
├── index.html
└── assets/
    └── logo.svg
```

Bạn chạy:

```bash
docker run --rm \
  --mount type=bind,source=/home/dev/site,target=/usr/share/site,readonly \
  alpine:3.22 ls -la /usr/share/site
```

Trong container, `/usr/share/site` là **mount target**. Các tệp mà tiến trình nhìn thấy tại đó đến từ **host source** `/home/dev/site`. Vì mount có tùy chọn `readonly`, tiến trình không thể ghi qua mount này theo quyền mount đã áp dụng.

```mermaid
flowchart LR
    H["Docker daemon host<br/>/home/dev/site<br/>index.html, assets/"] -->|"Bind mount"| T["Container filesystem<br/>/usr/share/site"]
    T --> P["Tiến trình trong container<br/>đọc index.html"]
    P -. "Ghi khi mount rw<br/>và quyền cho phép" .-> H
    I["Image layers / writable layer"] -. "Nội dung tại target bị che<br/>trong lúc mount" .-> T
```

Nếu bỏ `readonly` và quyền file cho phép, container có thể tạo, sửa hoặc xóa file trong `/usr/share/site`; host sẽ thấy kết quả ở `/home/dev/site`. Host sửa file cũng làm container thấy nội dung mới khi đọc lại. Đây là **cùng dữ liệu được truy cập qua hai đường dẫn**, không phải một cơ chế sync một chiều.

### 1.1. Bốn thành phần cần xác định

| Thành phần | Ví dụ | Câu hỏi |
| --- | --- | --- |
| **Source** | `/home/dev/site` | Đường dẫn nào trên host chứa dữ liệu? |
| **Target / destination** | `/usr/share/site` | Container nhìn thấy dữ liệu ở đâu? |
| **Mode** | `rw` hoặc `readonly` | Container có được ghi qua mount không? |
| **Docker daemon** | Docker Engine Linux/VM/host ở xa | Source thực sự nằm trên máy nào? |

Nhầm **CLI client** với **Docker daemon** là nguyên nhân lỗi khó nhận ra: nếu bạn điều khiển một Docker daemon từ xa, đường dẫn bind source được diễn giải ở **máy chủ daemon**, không phải tự động ở máy gõ CLI.

### 1.2. Bind mount không phải image layer hay Docker volume

Trong Docker, image layers được dùng để tạo root filesystem; container thường có writable layer riêng; còn bind mount thay thế góc nhìn của container tại một đường dẫn bằng dữ liệu host.

| Cơ chế | Nguồn dữ liệu | Khi container bị xóa | Mức phụ thuộc host |
| --- | --- | --- | --- |
| **Image layer** | Artifact image từ build/registry | Image vẫn có thể tồn tại | Phụ thuộc image reference/digest, không phụ thuộc đường dẫn dữ liệu host cố định |
| **Container writable layer** | Lớp ghi riêng của container | Thường bị xóa theo container | Docker Engine quản lý |
| **Bind mount** | Đường dẫn file/thư mục của host | Dữ liệu nguồn trên host vẫn tồn tại | **Cao**, phụ thuộc đường dẫn, quyền, filesystem host |
| **Named volume** | Storage do Docker volume driver quản lý | Thường tồn tại độc lập tới khi bị xóa | Ít gắn với đường dẫn ứng dụng trên host, nhưng backend vẫn có ràng buộc |
| **`tmpfs`** | Filesystem tạm trên Linux | Không tồn tại sau khi mount bị hủy | Dữ liệu không bền vững, tốn tài nguyên bộ nhớ/swap theo nền tảng |

Không có lựa chọn “tốt nhất” cho mọi dữ liệu. Bind mount thuận tiện để chỉnh file trực tiếp trên host; named volume thường phù hợp cho dữ liệu ứng dụng cần Docker quản lý vòng đời; `tmpfs` phù hợp file tạm không cần lưu; image layer phù hợp artifact bất biến.

## 2. Cú pháp `--mount` và `-v` / `--volume`

Docker CLI hỗ trợ hai cách cấu hình bind mount khi tạo container.

### 2.1. `--mount type=bind`: khai báo rõ từng thuộc tính

```bash
docker run --rm \
  --mount type=bind,source=/home/dev/site,target=/usr/share/site \
  alpine:3.22 ls /usr/share/site
```

Cú pháp tổng quát:

```text
--mount type=bind,source=<absolute-host-path>,target=<absolute-container-path>[,readonly]
```

Trong đó `source` có thể viết ngắn thành `src`, `target` thành `dst` hoặc `destination`. `readonly` tương đương `ro`. Nếu không ghi `readonly`, bind mount **mặc định cho phép ghi ở cấp mount**, nhưng quyền filesystem vẫn có thể chặn thao tác.

Với Docker Engine Linux, source nên là đường dẫn tuyệt đối đã tồn tại trên host daemon. `--mount type=bind` **thường báo lỗi nếu source không tồn tại**, thay vì âm thầm tạo một thư mục mới. Đây là điểm có lợi cho triển khai nghiêm ngặt.

### 2.2. `-v` / `--volume`: dạng rút gọn

```bash
docker run --rm \
  -v /home/dev/site:/usr/share/site:ro \
  alpine:3.22 ls /usr/share/site
```

Cú pháp:

```text
-v <absolute-host-path>:<absolute-container-path>[:options]
```

`-v /home/dev/site:/usr/share/site:ro` là bind mount vì phần source là **đường dẫn host tuyệt đối**. Trong khi đó `-v site-data:/usr/share/site` là **named volume** có tên `site-data`, không phải bind mount tới thư mục `site-data` của host.

**Khác biệt quan trọng khi source bị thiếu:**

- Với `--mount type=bind,source=/path/missing,target=/data`, Docker thông thường báo lỗi vì bind source không tồn tại.
- Với `-v /path/missing:/data`, Docker có thể **tự tạo thư mục host `/path/missing`**. Một lỗi gõ đường dẫn có thể âm thầm tạo thư mục rỗng, làm ứng dụng nhìn thấy dữ liệu trống ở mount target.
- Các tính năng mới, tùy phiên bản, có thể cung cấp cách chủ động yêu cầu tạo source ngay với `--mount`; không nên giả định `--mount` tự tạo thư mục nếu không được cấu hình.

Vì vậy trong script kiểm soát dữ liệu, ưu tiên `--mount` cộng bước **kiểm tra đường dẫn tồn tại và đúng loại** trước khi chạy.

### 2.3. Mount một file hay cả thư mục?

Bind mount có thể lấy **một file** hoặc **một thư mục** làm source. Loại của source và target phải tương thích. Ví dụ file cấu hình:

```bash
docker run --rm \
  --mount type=bind,source=/home/dev/app-config.yaml,target=/etc/myapp/config.yaml,readonly \
  alpine:3.22 cat /etc/myapp/config.yaml
```

Ví dụ chỉ hoạt động khi file host tồn tại, target path hợp lệ trong container và các thư mục cha thích hợp có sẵn. Khi mount một file host nhưng chỉ định target là thư mục hoặc ngược lại, thường gặp lỗi kiểu `not a directory`. Với `-v`, một file source bị gõ sai thành đường dẫn **không tồn tại** có thể bị tạo thành **thư mục**, dẫn tới lỗi target loại không khớp.

Đừng cố giải quyết bằng cách thay tên file trong container khi chưa kiểm tra source trên host. Hãy kiểm tra:

```bash
test -f /home/dev/app-config.yaml
test -d /home/dev/site
```

Các lệnh `test` này dành cho shell trên đúng host Linux chứa source; nếu Docker daemon ở xa, phải kiểm tra trên host daemon.

### 2.4. Bảng so sánh cú pháp

| Ý định | `--mount` | `-v` |
| --- | --- | --- |
| Bind thư mục có quyền ghi | `type=bind,source=/host/src,target=/app/src` | `/host/src:/app/src` |
| Bind chỉ đọc | `type=bind,source=/host/cfg,target=/app/cfg,readonly` | `/host/cfg:/app/cfg:ro` |
| Bind file | `type=bind,source=/host/a.txt,target=/app/a.txt` | `/host/a.txt:/app/a.txt` |
| Named volume (không phải bind) | `type=volume,source=appdata,target=/data` | `appdata:/data` |
| Source không tồn tại | Thường báo lỗi | Có thể tạo thư mục host |
| Tùy chọn propagation/recursion | Có các trường bind-specific theo hỗ trợ của Engine | Một số tùy chọn hậu tố, không hoàn toàn tương đương |

Tránh gắn một đường dẫn có dấu phẩy hoặc dấu hai chấm trực tiếp vào chuỗi option phức tạp mà chưa kiểm tra cách CLI parse; trên Windows/Docker Desktop cần dùng path syntax phù hợp shell và cơ chế file sharing.

## 3. Hành vi thực tế: đọc/ghi hai chiều và vòng đời dữ liệu

Bind mount **không tự tạo bản sao** file nguồn. Khi ứng dụng mở `/workspace/data/message.txt` trong container, thao tác đi đến dữ liệu ở đường dẫn source đã mount.

### 3.1. Thay đổi từ host xuất hiện trong container

Nếu host ghi file:

```bash
printf 'host-version-1\n' > /home/dev/site/message.txt
```

và container có bind mount `/home/dev/site` vào `/workspace/data`, tiến trình đọc `/workspace/data/message.txt` sẽ thấy nội dung tương ứng. Khi host cập nhật file và container mở đọc lại, nó có thể nhận nội dung mới mà không cần build lại image.

Điều này rất tiện trong phát triển, nhưng ứng dụng có thể cache file, giữ file descriptor cũ hoặc chỉ đọc cấu hình khi khởi động. **Việc filesystem phản ánh dữ liệu mới không bảo đảm tiến trình tự reload cấu hình.**

### 3.2. Thay đổi từ container xuất hiện trên host

Với mount read-write và quyền phù hợp:

```bash
docker run --rm \
  --mount type=bind,source=/home/dev/site,target=/workspace/data \
  alpine:3.22 \
  sh -c 'printf "from-container\n" > /workspace/data/message.txt'
```

Host sẽ thấy `/home/dev/site/message.txt` chứa nội dung mới. Khi container xóa file trong mount, file trên host cũng có thể bị xóa; **đó không phải việc chỉ xóa file tạm của container**.

### 3.3. Dừng hay xóa container không xóa thư mục source

`docker stop` làm container dừng, `docker rm` bỏ container và writable layer của nó, còn thư mục/file **source của bind mount vẫn nằm trên host**. Docker không mặc nhiên xóa thư mục `/home/dev/site` chỉ vì container đã bị xóa.

Ngược lại, nếu host xóa hoặc thay đổi source, container có thể gặp lỗi khi đọc file hoặc nhận dữ liệu khác; hậu quả cụ thể tùy loại mount, file descriptor đang mở và filesystem host. Bind mount **không phải cơ chế backup** và không sao chép dữ liệu sang host khác khi recreate.

### 3.4. Một source, nhiều container: lưu ý thao tác đồng thời

Hai container có thể cùng mount `/home/dev/site` với mode `rw`. Cả hai truy cập **cùng dữ liệu host**, không nhận hai bản sao độc lập. Nếu chúng ghi cùng file, có thể xảy ra race condition, mất cập nhật hoặc dữ liệu không nhất quán. Docker không tự cung cấp khóa giao dịch hoặc cơ chế đồng bộ ứng dụng cho bind mount.

Đối với database và dữ liệu giao dịch, chỉ dùng storage và mô hình truy cập được database hỗ trợ; không chia sẻ file database tùy tiện giữa nhiều container chỉ vì có thể bind cùng source.

## 4. Bind mount che khuất nội dung image tại điểm gắn

Giả sử Dockerfile tạo sẵn `/app/data/default.txt` trong image:

```dockerfile
FROM alpine:3.22
RUN mkdir -p /app/data \
    && printf 'default-from-image\n' > /app/data/default.txt
CMD ["sh"]
```

Khi chạy image **không mount**, container thấy file `default.txt`. Nhưng nếu bind một thư mục host rỗng vào **chính `/app/data`**, thư mục host trở thành nội dung mà container nhìn thấy ở vị trí đó. `default.txt` trong image bị **che khuất (obscured)**, không phải bị xóa khỏi image layer.

```mermaid
flowchart TB
    I["Image filesystem<br/>/app/data/default.txt"] --> M["Container view: /app/data"]
    H["Host directory: /srv/appdata<br/>ban đầu rỗng"] -->|"Bind mount /srv/appdata:/app/data"| M
    M --> V["Trong container:<br/>không thấy default.txt"]
    I -. "File gốc vẫn nằm trong image" .-> V
```

Nếu bỏ mount bằng cách **tạo một container mới** từ cùng image nhưng không gắn source lên `/app/data`, file gốc xuất hiện lại trong góc nhìn container. Mount của container đã tạo không phải cấu hình có thể bỏ/đổi tùy ý bằng một lệnh `docker exec`; thường phải tạo lại container với cấu hình mount mới.

### 4.1. Bind mount và copy dữ liệu khởi tạo khác Docker volume

Khi Docker gắn một **Docker-managed volume rỗng** lên đường dẫn trong image có sẵn dữ liệu, Docker thường **copy dữ liệu đó vào volume mới** theo cơ chế volume population (trừ khi dùng `volume-nocopy`). **Bind mount không tự thực hiện bước copy nội dung image sang source host.**

| Nguồn mount ở `/app/data` | Source ban đầu rỗng | Container nhìn thấy |
| --- | --- | --- |
| Không mount | Không áp dụng | File `default.txt` từ image |
| Bind thư mục host rỗng | Có | Thư mục host rỗng; file image bị che |
| Named volume mới rỗng | Có | Thường được copy file `default.txt` từ image |
| Named volume với `volume-nocopy` | Có | Volume rỗng; file image bị che |
| Bind thư mục host đã có `custom.txt` | Không | `custom.txt` từ host, không tự hiện file image |

Vì vậy khi một ứng dụng “mất” file cấu hình sau khi bật bind mount, việc đầu tiên là kiểm tra **target có che thư mục chứa file gốc không**. Không xóa image hoặc volume để chữa khi chưa biết nguồn dữ liệu.

### 4.2. Không xem mount là cơ chế đồng bộ một lần

Bind mount thường phản ánh dữ liệu nguồn tại điểm gắn trong thời gian container chạy. Nó không tự import dữ liệu từ image sang host và cũng không tự tạo bản backup. Với **bind mount một file**, nếu host cập nhật bằng cách ghi file tạm rồi **rename thay file cũ**, mount có thể vẫn trỏ đến đối tượng cũ (inode/đối tượng được mount) thay vì theo tên đường dẫn mới; hành vi tùy filesystem/OS. Nếu ứng dụng cần hot-reload file được thay kiểu atomic rename, hãy kiểm tra kỹ cơ chế mount và cách ứng dụng theo dõi file; mount cả thư mục trong trường hợp thích hợp.

## 5. Bài thực hành A — Kiểm chứng bind mount hai chiều

**Yêu cầu:** Docker Engine đang chạy Linux containers, CLI được phép kết nối đến **local** Docker daemon, có quyền tạo thư mục trong workspace thử nghiệm, tải được `alpine:3.22` nếu image chưa có. Các lệnh sau dành cho Bash trên host Linux. Trong Docker Desktop, phải dùng đường dẫn file-sharing phù hợp; không sao chép nguyên cú pháp Bash sang PowerShell.

**Quy tắc an toàn:** Chỉ tạo thư mục mới `bm01-host` bên trong thư mục thực hành đang sở hữu. Không sử dụng `/`, `/etc`, `/home` của người khác hoặc thư mục chứa dữ liệu quan trọng làm source. Nếu thư mục `bm01-host` đã tồn tại và có dữ liệu, **đừng ghi đè**; tạo tên lab riêng trước khi chạy.

### 5.1. Chuẩn bị source trên host

```bash
# Chạy từ thư mục làm bài; xác nhận Docker context đúng host.
docker context show
docker version

mkdir -p ./bm01-host
printf 'version=host-1\n' > ./bm01-host/state.txt
test -d ./bm01-host
test -f ./bm01-host/state.txt
cat ./bm01-host/state.txt
```

`./bm01-host` là đường dẫn tương đối của shell. Với Docker CLI Bash, `"$(pwd)/bm01-host"` tạo một đường dẫn tuyệt đối để truyền vào `--mount`:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/bm01-host,target=/data" \
  alpine:3.22 \
  sh -c 'cat /data/state.txt'
```

Kỳ vọng in `version=host-1`. Docker không copy file vào image; container đọc file từ bind mount tại `/data`.

### 5.2. Ghi từ container và xem ngay trên host

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/bm01-host,target=/data" \
  alpine:3.22 \
  sh -c 'printf "version=container-2\n" > /data/state.txt; \
         printf "new-file\n" > /data/created.txt; \
         ls -la /data'

# Kiểm tra ở phía host sau khi container --rm đã bị xóa:
cat ./bm01-host/state.txt
cat ./bm01-host/created.txt
```

Kỳ vọng `state.txt` thành `version=container-2`, `created.txt` chứa `new-file`. Việc xóa container bằng `--rm` không xóa hai file từ thư mục host.

### 5.3. Giữ container chạy rồi sửa file từ host

```bash
docker run -d --name bm01-live \
  --mount "type=bind,source=$(pwd)/bm01-host,target=/data" \
  alpine:3.22 sleep 600

docker exec bm01-live cat /data/state.txt
printf 'version=host-3\n' > ./bm01-host/state.txt
docker exec bm01-live cat /data/state.txt
```

Kỳ vọng lần đọc thứ hai trong container cho ra `version=host-3`. Ta vừa chứng minh dữ liệu **hai chiều**: ghi từ container ảnh hưởng host (bước 5.2), và ghi từ host ảnh hưởng container (bước 5.3).

### 5.4. Kiểm tra mount được Docker Engine ghi nhận

```bash
docker inspect bm01-live \
  --format '{{json .Mounts}}'

docker inspect bm01-live \
  --format '{{range .Mounts}}{{.Type}} {{.Source}} -> {{.Destination}} RW={{.RW}}{{println}}{{end}}'
```

Đối với bài lab này, kết quả mong đợi có `Type=bind`, `Destination=/data`, `RW=true`, còn `Source` trỏ đến thư mục `bm01-host` trên host daemon. Đây là **bằng chứng tốt hơn** suy luận từ lệnh `ls` bên trong container.

### 5.5. Dừng và xóa container, dữ liệu host vẫn tồn tại

```bash
docker stop bm01-live
docker rm bm01-live

test -f ./bm01-host/state.txt
test -f ./bm01-host/created.txt
cat ./bm01-host/state.txt
```

Lệnh `docker rm` chỉ xóa container demo, **không** tự xóa source `./bm01-host`. Chỉ xóa thư mục lab khi bạn đã kiểm tra chính xác đường dẫn và không cần dữ liệu nữa:

```bash
# Chỉ áp dụng với đúng thư mục demo đã tạo, KHÔNG chạy trên path khác.
ls -la ./bm01-host
# rm -r -- ./bm01-host
```

Để tránh thao tác xóa không thể khôi phục, dòng `rm` được để ở dạng **comment**, không bắt người học thực hiện.

## 6. Bài thực hành B — Chế độ chỉ đọc và giới hạn quyền

### 6.1. Gắn source `readonly`

Vẫn sử dụng `./bm01-host` từ mục 5:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/bm01-host,target=/data,readonly" \
  alpine:3.22 \
  sh -c 'cat /data/state.txt; \
         if printf "blocked\n" > /data/forbidden.txt; then \
           echo "UNEXPECTED: write succeeded"; \
         else \
           echo "EXPECTED: write denied"; \
         fi'
```

Kỳ vọng có thể **đọc** file, còn thao tác tạo `forbidden.txt` **thất bại** vì mount read-only. Shell có thể in `Read-only file system`. Mã thoát của cả lệnh có thể vẫn thành công do nhánh `else` chủ động xử lý lỗi; thông điệp `EXPECTED` mới là bằng chứng trong bài.

Dạng `-v` tương đương về ý định:

```bash
docker run --rm \
  -v "$(pwd)/bm01-host:/data:ro" \
  alpine:3.22 ls /data
```

Khi dùng `readonly`, cần xem quyền **của mount thực tế** qua `.Mounts[].RW`. Đừng nhầm tùy chọn mount chỉ đọc với `docker run --read-only`, vì `--read-only` đặt **root filesystem** của container ở chế độ chỉ đọc, không bắt buộc tất cả bind mounts đã gắn đều read-only.

### 6.2. Từ chối ghi không có nghĩa được bảo vệ tuyệt đối

Nếu container có một bind mount read-only vào `/data` nhưng lại có một bind mount read-write khác vào cùng khu vực host qua đường dẫn khác, hoặc được cấp quyền truy cập Docker socket/host đầy đủ, tiến trình có thể còn các con đường khác để sửa dữ liệu. `readonly` chỉ là **một ràng buộc truy cập qua mount cụ thể**.

Đối với ứng dụng chỉ cần đọc cấu hình, nên mount file cấu hình bằng `:ro`, dùng user không đặc quyền và không gắn nguyên thư mục chứa thêm private key hoặc secret không cần thiết.

### 6.3. Kiểm tra source không tồn tại

Để quan sát lỗi mà không đụng dữ liệu thật, chọn đường dẫn **không tồn tại** trong thư mục lab:

```bash
if [ -e ./bm01-host/absent-source ]; then
  echo 'Skip: đường dẫn đã tồn tại, hãy chọn tên khác'
else
  docker run --rm \
    --mount "type=bind,source=$(pwd)/bm01-host/absent-source,target=/missing" \
    alpine:3.22 true
fi
```

Với `--mount type=bind` như trên, Docker dự kiến báo lỗi kiểu `bind source path does not exist`. Điều này giúp phát hiện path typo. **Không** đổi sang `-v` chỉ để bỏ lỗi, vì `-v` có thể tự tạo thư mục host trống và che mất nguyên nhân ban đầu.

## 7. Bài thực hành C — Bind mount có thể che nội dung image

### 7.1. Tạo một image với file mặc định

Tạo thư mục `bm01-image/`, bên trong có file `Dockerfile`:

```dockerfile
FROM alpine:3.22
RUN mkdir -p /app/data \
    && printf 'seed-from-image\n' > /app/data/default.txt
CMD ["sleep", "600"]
```

Ở thư mục cha:

```bash
docker build -t local/bm01-image:1.0 ./bm01-image

# Không mount: file tồn tại trong image.
docker run --rm local/bm01-image:1.0 \
  cat /app/data/default.txt
```

Kỳ vọng `seed-from-image`.

### 7.2. Bind một thư mục host rỗng vào cùng đường dẫn

```bash
mkdir -p ./bm01-empty-host
test -d ./bm01-empty-host

docker run --rm \
  --mount "type=bind,source=$(pwd)/bm01-empty-host,target=/app/data" \
  local/bm01-image:1.0 \
  sh -c 'if [ -e /app/data/default.txt ]; then \
           echo "unexpected-file"; \
         else \
           echo "image-file-is-obscured"; \
         fi'
```

Kỳ vọng `image-file-is-obscured`. **File không bị xóa khỏi image**: thử lại không mount thì vẫn thấy `default.txt`. Nếu source host không thực sự rỗng hoặc đã chứa một file trùng tên, kết quả có thể khác; chỉ dùng thư mục lab mới.

### 7.3. Kiểm tra file gốc vẫn nằm trong image

```bash
docker run --rm local/bm01-image:1.0 cat /app/data/default.txt
docker image inspect local/bm01-image:1.0 --format '{{.Id}}'
```

Đây là khác biệt thiết yếu giữa **file bị che bởi mount** và **file bị xóa khỏi image layer**. Sau bài thực hành, chỉ xóa image test khi chắc chắn không còn container nào cần nó:

```bash
docker image rm local/bm01-image:1.0
```

Thư mục `bm01-empty-host` nếu có dữ liệu cần được kiểm kê và dọn theo cùng quy tắc an toàn của phần 5.

## 8. Đường dẫn thuộc host nào? Docker context, remote daemon và Docker Desktop

### 8.1. Docker CLI không nhất thiết chạy trên host chứa dữ liệu

Docker CLI gửi lệnh tới Docker daemon theo Docker context/endpoint. Nếu daemon ở `server-b` còn CLI ở `laptop-a`:

```mermaid
flowchart LR
    A["Laptop A<br/>Docker CLI<br/>/home/alice/project"] -->|"Docker API / context"| B["Server B<br/>Docker daemon"]
    B --> C["Bind source trên Server B:<br/>/srv/project"]
    C --> D["Container trên Server B:<br/>/app/project"]
    A -. "Thư mục laptop không tự<br/>được đồng bộ tới server" .-> C
```

Đường dẫn `source=/srv/project` được Docker daemon xử lý trên **server-b**. `source="$(pwd)/project"` lại được **shell của laptop-a** mở rộng trước khi gửi cho daemon; nếu server-b không có đường dẫn tương ứng, Docker sẽ báo lỗi hoặc gắn nhầm một đường dẫn trùng tên trên server.

Trước khi chạy:

```bash
docker context show
docker context ls
docker info --format '{{.Name}} / {{.OSType}}'
```

Nếu context trỏ tới Docker daemon ở xa, xác minh source path **trên chính daemon host** hoặc chuyển sang phương án triển khai có storage/volume phù hợp. Đừng dùng đường dẫn local khi chưa xác minh host đích. Cũng đừng dùng bind mount để “tải source code qua mạng”: đó không phải cơ chế copy build context hoặc đồng bộ file.

### 8.2. Docker Desktop: daemon nằm trong Linux VM

Trên macOS/Windows, Docker Desktop thường chạy Linux Docker Engine trong một VM và cung cấp cơ chế **file sharing** để gắn đường dẫn của máy người dùng vào Linux containers. Vì thế:

- Bind mount từ thư mục host vẫn có thể hoạt động dù daemon thực tế chạy trong Linux VM.
- Source phải nằm trong vùng được Docker Desktop cho phép chia sẻ, và cú pháp path phụ thuộc terminal (PowerShell, CMD, WSL, Bash).
- Hiệu năng truy cập rất nhiều file nhỏ có thể khác filesystem Linux native; có thể xem xét named volumes cho cache/dependency hoặc dữ liệu database nếu phù hợp.
- Nếu thấy `Mounts denied`, `permission denied` hoặc dữ liệu không phản ánh như mong đợi, kiểm tra cấu hình file sharing, WSL integration, quyền file và context hiện tại.

Ví dụ Bash/WSL `$(pwd)` không phải cú pháp giống PowerShell. Với PowerShell có thể cần dùng cú pháp như:

```powershell
$source = (Get-Location).Path
docker run --rm --mount "type=bind,source=$source,target=/workspace,readonly" alpine:3.22 ls /workspace
```

Ví dụ phụ thuộc shell/path và Docker Desktop đã được cấu hình chia sẻ đường dẫn đó; không được xem nó là lệnh chung cho mọi Windows host. Với Linux containers chạy dưới WSL 2, nơi lưu mã nguồn (filesystem Linux hay filesystem Windows) cũng ảnh hưởng hiệu năng I/O và file change notifications.

### 8.3. Bind mount kém linh hoạt khi đổi host

Giả sử Compose ở máy A mount `/srv/app/config` nhưng máy B chưa tạo thư mục này. Khi chuyển container sang B, image không mang theo `/srv/app/config`. Container có thể không chạy được hoặc dùng thư mục rỗng nếu cấu hình cho phép Docker tự tạo source.

Vì vậy một deployment dùng bind mount cần tài liệu rõ:

1. Host nào phải có source path?
2. Ai tạo source path và đặt ownership/permission?
3. Dữ liệu ban đầu đến từ đâu?
4. Backup/restore sẽ làm gì khi node/ổ đĩa hỏng?
5. Chính sách SELinux/AppArmor hoặc mount read-only có tác động gì?
6. Có phương án rollback nếu source chứa schema/config khác phiên bản image?

Với cụm nhiều host cần scheduling linh hoạt, có thể cân nhắc volume driver/storage tập trung, object storage, external database hoặc cơ chế phân phối config/secret phù hợp, thay vì phụ thuộc cùng một đường dẫn host ở mọi node.

## 9. Khai báo bind mount trong Docker Compose

Compose giúp mô tả nguồn dữ liệu phục vụ từng service. Nó **không biến bind mount thành volume được Docker quản lý**; source vẫn là đường dẫn của host thực thi workload.

### 9.1. Short syntax và long syntax

Ví dụ `compose.yaml` nằm trong thư mục dự án, đã có `./bm01-host`:

```yaml
services:
  inspect-data:
    image: alpine:3.22
    command: ["sh", "-c", "cat /workspace/data/state.txt && sleep 600"]
    volumes:
      - ./bm01-host:/workspace/data:ro
```

Ở đây `./bm01-host` là **đường dẫn tương đối của host**, còn `/workspace/data` là **đường dẫn tuyệt đối trong container**. Dạng `:ro` chặn ghi qua mount. Compose thường giải quyết relative bind source theo thư mục của file Compose chính/đường dẫn cơ sở của project theo quy tắc Compose; nếu dùng nhiều `-f` hoặc `--project-directory`, phải kiểm tra kết quả cấu hình thay vì giả định theo working directory hiện tại.

Tương đương bằng long syntax có thể ghi rõ hơn:

```yaml
services:
  inspect-data:
    image: alpine:3.22
    command: ["sh", "-c", "cat /workspace/data/state.txt && sleep 600"]
    volumes:
      - type: bind
        source: ./bm01-host
        target: /workspace/data
        read_only: true
        bind:
          create_host_path: false
```

`create_host_path: false` giúp tránh hành vi tự tạo thư mục source ngoài ý muốn trong các triển khai Compose hỗ trợ trường này. Short syntax có hành vi tạo path khi thiếu để tương thích ngược; vì thế long syntax hữu ích hơn nếu pipeline cần **thất bại sớm khi thiếu dữ liệu**.

### 9.2. Kiểm tra cấu hình trước khi tạo container

```bash
docker compose config
docker compose up -d
docker compose ps

# Chỉ dùng khi service đang chạy:
docker compose exec inspect-data ls -la /workspace/data
```

`docker compose config` cho thấy cấu hình đã được nội suy/chuẩn hóa, hữu ích để phát hiện host path sai. Sau khi chạy, dùng ID container thực tế để kiểm tra `.Mounts`:

```bash
cid="$(docker compose ps -q inspect-data)"
if [ -n "$cid" ]; then
  docker inspect "$cid" --format '{{json .Mounts}}'
fi
```

Khi finished lab, dừng service:

```bash
docker compose down
```

Lệnh `down` không tự xóa file trong bind source `./bm01-host`; **không** dùng `down -v` như biện pháp dọn thư mục bind host, vì `-v` có phạm vi liên quan Docker volumes, không phải chức năng xóa source bind mount.

### 9.3. `volumes:` ở service không đồng nghĩa named volumes

Trong Compose:

```yaml
services:
  app:
    image: alpine:3.22
    volumes:
      - ./src:/app/src:ro    # bind mount
      - appdata:/app/data    # named volume

volumes:
  appdata: {}
```

`./src` chỉ tới một thư mục host; `appdata` là **tên volume**. Chúng được khai báo trong cùng trường `services.*.volumes` nhưng có cách lưu trữ và vòng đời khác nhau. Đừng nhầm `docker compose down -v` (có thể xóa named/anonymous volumes) với việc Docker tự dọn thư mục `./src`.

### 9.4. Bind mount khi dùng Compose với remote platform

Đường dẫn tương đối phù hợp nhất với deployment trên máy local và Compose có thể kiểm tra project directory. Một số môi trường triển khai lên backend không-local có hạn chế với relative host paths và có thể từ chối chúng. Khi chạy với Docker context ở xa, source vẫn phải tồn tại trên **host daemon**; kiểm tra `docker compose config`, adapter/version và host thực tế.

Đối với production, không nên coi `./config` trong Git repository là bằng chứng rằng tất cả deploy nodes có cùng nội dung file đó. CI/CD phải có bước chuyển/gắn cấu hình và xác minh quyền truy cập riêng.

## 10. Bảo mật bind mounts: giới hạn dữ liệu host có thể bị sửa

Bind mount **mở một cửa sổ truy cập** từ container vào filesystem host. Tùy permission/mode, process bên trong có thể đọc, thay đổi, xóa hoặc tạo file ở source host. Ngay cả khi process trong container không phải root, quyền còn phụ thuộc UID/GID, user namespaces, Linux capabilities và các chính sách bảo mật của host.

### 10.1. Nguyên tắc least privilege

- Chỉ gắn **đúng file/thư mục** ứng dụng cần, thay vì mount `/`, `/etc`, thư mục home hoặc cả workspace nhạy cảm.
- Dùng `readonly`/`:ro` cho config, chứng thư public, dữ liệu tham chiếu và mã nguồn không cần sửa.
- Chạy bằng user không đặc quyền khi phù hợp; giới hạn Linux capabilities, tránh `--privileged`.
- Không mount **Docker socket** `/var/run/docker.sock` vào container không đáng tin; việc điều khiển rootful Docker daemon có thể tương đương quyền rất cao trên host.
- Kiểm soát UID/GID, ACL, SELinux/AppArmor và quyền trên thư mục cha, thay vì mặc định `chmod 777`.
- Không để file secret private trong cùng thư mục bind được gắn rộng cho ứng dụng chỉ cần một file config.
- Không dùng bind mount làm phương thức chia sẻ dữ liệu giữa các workload có mức tin cậy khác nhau mà không có isolation rõ ràng.

### 10.2. `:ro` khác với root filesystem `--read-only`

```bash
# Bind mount read-only, root filesystem có thể vẫn ghi ở nơi khác.
docker run --rm \
  --mount "type=bind,source=$(pwd)/bm01-host,target=/data,readonly" \
  alpine:3.22 cat /data/state.txt

# Root filesystem read-only, nhưng bind mount vẫn có thể RW nếu cho phép.
docker run --rm --read-only \
  --mount "type=bind,source=$(pwd)/bm01-host,target=/data" \
  alpine:3.22 sh -c 'echo from-ro-rootfs > /data/rw-check.txt'
```

Lệnh thứ hai tạo **một file thật trên host** `bm01-host/rw-check.txt` khi quyền cho phép, dù root filesystem của container là read-only. Chỉ dùng với thư mục demo của bài. Nếu muốn rootfs và bind data đều chỉ đọc, dùng `--read-only` **và** `readonly` trên mount tương ứng; sau đó cấp vùng ghi cụ thể (`tmpfs` hoặc volume) khi ứng dụng cần.

### 10.3. UID/GID và host permissions

Ví dụ host có thư mục `/srv/private-data` thuộc `root:root`, mode `0700`. Container chạy UID `10001` và bind mount source này vào `/data` có thể **không đọc được**, dù mount `rw`. Thêm `:rw` không tạo quyền Linux filesystem.

Ngược lại, container chạy root mặc định trên rootful daemon có thể có khả năng thay đổi nhiều file host nằm trong bind source, tùy security settings. Không dựa vào giả định rằng container root luôn hoàn toàn bị cô lập khỏi host.

Lệnh kiểm tra khi được phép:

```bash
# Trên host Linux:
stat -c '%u:%g %a %n' ./bm01-host

# Trong container dùng Alpine:
docker run --rm \
  --mount "type=bind,source=$(pwd)/bm01-host,target=/data,readonly" \
  --user 10001:10001 alpine:3.22 \
  sh -c 'id; ls -ld /data; ls -la /data'
```

`--user` quyết định credentials của process, **không tự chown source host**. Nếu dùng rootless Docker hoặc `userns-remap`, UID/GID trong container có thể được ánh xạ thành UID/GID **khác** trên host; phải kiểm tra cơ chế mapping hiện hành.

### 10.4. SELinux và `:z`, `:Z` trên host có SELinux

Trên Linux dùng SELinux enforcing, bind mount có thể bị từ chối dù Unix mode/UID/GID có vẻ đúng. Docker hỗ trợ tùy chọn relabel cho bind mounts bằng dạng `-v`:

```text
-v /host/path:/container/path:z   # nhãn cho dữ liệu dùng chung theo policy
-v /host/path:/container/path:Z   # nhãn riêng cho một container theo policy
```

**Cảnh báo:** Relabel có thể **thay đổi SELinux labels của file/thư mục trên host** và ảnh hưởng dịch vụ khác. Không áp dụng `:z` hoặc `:Z` cho đường dẫn hệ thống như `/home`, `/usr`, `/etc` hoặc source dùng chung chưa được đánh giá. Chi tiết hỗ trợ và hành vi khác nhau theo OS, Docker Engine/Compose/Swarm và cách khai báo mount; kiểm tra tài liệu nền tảng và policy trước khi dùng.

Trên host không bật SELinux, lỗi `Permission denied` thường phải được tìm ở UID/GID, ACL, mount read-only hoặc AppArmor/cơ chế security khác, thay vì áp dụng relabel không cần thiết.

### 10.5. Đường dẫn nhạy cảm, symlinks và trust boundary

Khi CI nhận một đường dẫn source được cấu thành từ biến người dùng nhập hoặc file cấu hình không tin cậy, phải kiểm tra đường dẫn đã được chuẩn hóa/resolved và nằm trong thư mục cho phép. Nếu source trỏ qua symlink tới thư mục khác, hệ thống có thể gắn dữ liệu ngoài dự định. Không cho phép người dùng tùy ý chọn một thư mục host bất kỳ để mount vào container có quyền ghi.

Một container chỉ cần cấu hình `/etc/myapp/config.yaml` không nên được cấp cả `/etc` của host. Một build cần đọc mã nguồn dự án không nên được mount toàn bộ `$HOME`, nơi có SSH keys và Docker credentials. Bind mount read-write của workspace trong hệ thống CI xử lý PR không tin cậy có thể cho phép mã build sửa file trên runner; cần dùng runner/isolation phù hợp.

## 11. Những tùy chọn nâng cao: mount propagation và recursive mounts

Trong sử dụng thông thường, mount một file/thư mục là đủ. Trên Linux, có thêm những tính năng liên quan tới **mount được tạo ở bên trong source hoặc container**. Chúng hữu ích với hệ thống quản lý mount chuyên biệt nhưng có thể tăng phức tạp và phạm vi truy cập host.

### 11.1. Bind propagation

Docker hỗ trợ các chế độ propagation cho bind mounts ở những môi trường Linux phù hợp, ví dụ `rprivate`, `private`, `rshared`, `shared`, `rslave`, `slave`. Ý tưởng chính:

- **Private/rprivate:** những sự kiện gắn mount ở một phía không tự được truyền sang phía còn lại theo nhóm propagation liên quan.
- **Shared/rshared:** các sự kiện mount có thể lan truyền hai chiều theo quy tắc shared mount tree của Linux.
- **Slave/rslave:** các sự kiện mount có thể truyền từ master sang slave nhưng không ngược lại.

Mặc định Docker bind mount thường dùng `rprivate`. Không cần thay đổi propagation để đọc/ghi file bình thường. Chỉ cân nhắc chế độ khác khi ứng dụng thực sự vận hành **mount points lồng nhau**, có quyền kernel cần thiết và đã đánh giá hậu quả.

```text
--mount type=bind,source=/host/path,target=/container/path,bind-propagation=rprivate
```

Ví dụ trên mô tả tùy chọn, **không phải hướng dẫn bật shared mount**. Propagation phụ thuộc trạng thái mount tree của host và khả năng hỗ trợ của Docker/Linux; các file-sharing mechanisms của Docker Desktop thường không hoạt động như native bind propagation.

### 11.2. Recursive read-only

Khi bind source chứa **các submounts**, một mount cha read-only không phải lúc nào cũng áp dụng chính xác tới tất cả submounts trong mọi cấu hình/kernel. Docker Engine có các tùy chọn `bind-recursive` ở những phiên bản hỗ trợ; khả năng áp đặt recursive readonly phụ thuộc kernel (Linux 5.12+ cho cơ chế tương ứng).

Với dữ liệu nhạy cảm, không nên chỉ nhìn `RW=false` của mount cha rồi kết luận mọi submount bên dưới đã được bảo vệ như nhau. Nếu ứng dụng cần chặn ghi trên toàn bộ cây phức tạp, hãy kiểm tra kernel, Docker Engine, mount table trong container và thử thao tác ghi có kiểm soát.

**Nguyên tắc cho người mới:** Không dùng `--privileged`, `rshared`, recursive bind hoặc mount namespace phức tạp chỉ để chữa lỗi không thấy file. Phần lớn use cases chỉ cần source tồn tại, target đúng, mode phù hợp.

## 12. Chẩn đoán lỗi bind mount có hệ thống

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `invalid mount config for type "bind": bind source path does not exist` | Source sai, chưa tạo hoặc nằm trên **máy CLI** chứ không phải daemon host | `docker context show`, xác minh source trên host daemon |
| `not a directory` / `is a directory` | Mount file lên thư mục hoặc ngược lại; `-v` tạo nhầm directory khi thiếu file source | Kiểm tra loại file/thư mục của source, target và Dockerfile |
| Container không thấy file vốn có trong image | Bind mount che directory ở target | `docker inspect ... .Mounts`, thử container mới không mount |
| Mount trống dù host có dữ liệu | Sai host/context, sai source hoặc đường dẫn khác nhau | Inspect `.Mounts[].Source`, kiểm tra daemon host |
| File trên host bị thay đổi ngoài dự định | Mount `rw` cho phép container ghi/xóa | Kiểm kê source, chuyển `readonly` nếu chỉ cần đọc |
| `Read-only file system` khi ghi | Bind `ro`, rootfs `--read-only` hoặc mount nested readonly | Kiểm tra `.Mounts[].RW`, `ReadonlyRootfs`, mount table |
| `Permission denied` dù `RW=true` | UID/GID, ACL, SELinux/AppArmor, user namespaces | Kiểm tra credentials và permissions ở cả hai phía |
| App xem file cũ sau khi host thay config | Ứng dụng cache file, mount file bị thay bằng atomic rename | Kiểm tra refresh/reload và mount file so với mount directory |
| Host dùng Windows có lỗi `Mounts denied` | Docker Desktop file sharing/path permission | Kiểm tra share settings, WSL, shell và container mode |
| Compose tạo ra directory rỗng bất ngờ | Short syntax hoặc `-v` tự tạo source sai | Dùng long syntax `create_host_path: false`, preflight `test -d` |
| `docker diff` không hiển thị file mới trong bind | Dữ liệu nằm ngoài writable layer của container | Kiểm tra `.Mounts`, đọc trực tiếp source host |
| Container A ghi, container B không thấy | Hai container mount source khác nhau hoặc có cache ứng dụng | So sánh `.Mounts`, path resolved và cache |
| Build/run giống nhau nhưng môi trường khác hành vi | Remote daemon, Docker Desktop, UID mapping, mount policy khác | So sánh Docker context, OS, Engine, user namespace, mounts |
| `No space left on device` trong bind | Filesystem host chứa source hết dung lượng/inode/quota | `df -h`, `df -i`, metrics host và quota |
| File host bị đổi owner bất ngờ | Container có quyền chown trên bind source, userns/rootless mapping | Audit tiến trình, kiểm tra UID/GID và giới hạn quyền |

### 12.1. Quy trình đọc trạng thái trước khi sửa

```bash
# 1. CLI đang kết nối tới Docker daemon nào?
docker context show
docker version
docker info --format '{{.Name}} / {{.OSType}}'

# 2. Container và mount thực tế:
docker ps -a
docker inspect <container-id> --format '{{json .Mounts}}'

# 3. Cấu hình root filesystem có read-only không?
docker inspect <container-id> \
  --format 'ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'

# 4. Log ứng dụng:
docker logs --tail 100 <container-id>
```

`<container-id>` là placeholder, phải thay bằng ID/tên thật. Nếu container không thể khởi động vì bind source không tồn tại thì **chưa có container được tạo** để inspect; lúc đó phải kiểm tra lệnh `docker run`, Compose config và đường dẫn host trước.

Trong `.Mounts`, tập trung vào `Type`, `Source`, `Destination`, `RW` và nếu có `Propagation`. Với named volume, `Type=volume`; với bind mount, `Type=bind`. Dữ liệu trong `.Mounts` là **bằng chứng cấu hình runtime** đáng tin hơn việc dựa vào tên thư mục trong Dockerfile.

### 12.2. Sơ đồ xác định nguyên nhân

```mermaid
flowchart TD
    A["Ứng dụng không đọc/ghi đúng file"] --> B["Kiểm tra Docker context,<br/>host daemon"]
    B --> C["docker inspect .Mounts"]
    C --> D{"Type, Source, Destination<br/>có đúng?"}
    D -- "Không" --> E["Sửa host path, Compose,<br/>target và loại source"]
    D -- "Có" --> F{"File bị che hay<br/>không tồn tại trên host?"}
    F -- "Có" --> G["Kiểm tra image defaults,<br/>dữ liệu host và mount target"]
    F -- "Không" --> H{"RW / mode / UID:GID<br/>có cho phép?"}
    H -- "Không" --> I["Kiểm tra ro, ACL,<br/>SELinux/userns"]
    H -- "Có" --> J["Kiểm tra application cache,<br/>reload và concurrent access"]
    E --> K["Thử lại với source lab<br/>và ghi nhận bằng chứng"]
    G --> K
    I --> K
    J --> K
```

Không “khắc phục” bằng `chmod 777` trên host, `--privileged` hay xóa image/volume khi chưa xác định nguyên nhân. Những thao tác đó vừa nguy hiểm vừa có thể che giấu path typo.

### 12.3. Phân biệt dữ liệu từ bind mount với dữ liệu upper layer

```bash
docker diff <container-id>
docker inspect <container-id> --format '{{json .Mounts}}'
docker system df -v
```

`docker diff` liệt kê thay đổi trong writable layer của container, **không phải nhật ký đầy đủ các file đã đổi trong bind source**. `docker system df` cũng không thay thế phép đo dung lượng/inode của filesystem host chứa bind mount. Nếu host path tăng nhanh do log hoặc upload, cần đo host filesystem và cấu hình log retention/quota riêng.

## 13. Chọn bind mount, volume hay tmpfs trong tình huống thực tế

| Trường hợp | Khuyến nghị cân nhắc | Lý do / giới hạn |
| --- | --- | --- |
| Phát triển: chỉnh source trên IDE host, hot reload trong container | **Bind mount** thư mục source | Cho phép host/editor và container cùng thấy file; có thể cần loại trừ `node_modules`/cache |
| Cấp một file config tĩnh cho container | **Bind mount read-only** file/directory hẹp | Không đưa config đặc thù môi trường vào image; kiểm tra reload semantics |
| Database bền vững chạy trên một Docker host | **Named volume** hoặc backend storage phù hợp | Tách dữ liệu khỏi lifecycle container, dễ biểu đạt nguồn hơn đường dẫn tùy ý |
| File upload phải dùng lâu dài và có backup host chuyên dụng | Bind mount hoặc volume, tùy yêu cầu | Cả hai đều cần backup, quyền và capacity planning; bind phụ thuộc host path |
| Thư mục cache có thể bỏ khi chạy thử | Writable layer, volume hoặc `tmpfs` tùy kích thước/chi phí | Không lưu cache quan trọng trên tmpfs khi cần bền vững |
| Token/secret file tạm tại runtime | Secret management hoặc file mount read-only có phạm vi hẹp | Không coi bind mount tự mã hóa; ưu tiên secrets framework phù hợp |
| File tạm không cần lưu | **`tmpfs`** nếu runtime hỗ trợ và tài nguyên phù hợp | Dữ liệu biến mất khi mount kết thúc, tiêu thụ RAM/swap theo nền tảng |
| CI build context | Truyền build context + BuildKit mounts khi phù hợp | Bind runtime không phải phương pháp chuẩn để import source vào image |
| Multi-host scheduling không có storage chia sẻ | Tránh bind path cứng nếu cần portability | Một đường dẫn trên host A không tự tồn tại trên host B |

### 13.1. Dockerfile `VOLUME` không thể chọn host path

Một Dockerfile có:

```dockerfile
VOLUME ["/app/data"]
```

chỉ khai báo điểm lưu dữ liệu trong image, **không** thể ghi `VOLUME /srv/host:/app/data` để bắt buộc người khác gắn đường dẫn host. Người tạo container có thể dùng bind mount:

```bash
docker run --rm \
  --mount type=bind,source=/srv/host,target=/app/data \
  some-image:tag
```

`some-image:tag` là placeholder, và `/srv/host` phải tồn tại trên đúng daemon host. Image khai báo `VOLUME` có thể khiến Docker tự tạo anonymous volume khi không có mount tương ứng, nhưng khi chỉ định bind source vào đúng target, đó là **bind mount được yêu cầu tại runtime**, không phải anonymous volume mặc định.

### 13.2. `tmpfs` là một cơ chế khác

```bash
docker run --rm \
  --tmpfs /tmp:rw,nosuid,size=16m \
  alpine:3.22 \
  sh -c 'printf "temporary\n" > /tmp/demo.txt; cat /tmp/demo.txt'
```

Ở đây dữ liệu thuộc `tmpfs`, không phải file trên host path được chỉ định như bind mount. Dữ liệu `tmpfs` không được giữ lại khi container/mount kết thúc và có thể chịu ảnh hưởng giới hạn bộ nhớ/swap. `tmpfs` không phải lựa chọn cho file cần tồn tại sau recreate hoặc sau sự cố mất điện.

### 13.3. Ghi rõ hợp đồng mount của ứng dụng

Khi công bố một Docker image, nên tài liệu hóa:

- Đường dẫn **bên trong container** nào cần mount.
- Nội dung kỳ vọng là file hay directory; dữ liệu mẫu có được tạo sẵn trong image không.
- Tác vụ ứng dụng cần `ro` hay `rw`; UID/GID runtime và mode cần thiết.
- Nếu source vắng mặt, container nên **fail fast** hay tự khởi tạo có kiểm soát.
- Dữ liệu nào phải backup, ai kiểm tra restore và chính sách retention.
- Những path nào không được gắn (Docker socket, host root, private credentials).

Đây là hợp đồng giao tiếp giữa tác giả image và người triển khai Compose/CI/production, giúp tránh phụ thuộc vào thay đổi thủ công bên trong container.

## 14. Bài tập vận dụng và tiêu chí đánh giá

### Bài tập A — Đọc đúng source và target

Một máy Linux có thư mục `/srv/website` chứa `index.html`. Người vận hành chạy:

```bash
docker run -d --name demo-web \
  --mount type=bind,source=/srv/website,target=/usr/share/nginx/html,readonly \
  nginx:alpine
```

Hãy trả lời:

1. Đường dẫn nào là **host source**, đường dẫn nào là **container target**?
2. Container có thể sửa `index.html` qua mount này không?
3. Khi host cập nhật nội dung `index.html`, một HTTP request mới có nhất thiết nhìn thấy bản mới không? Nêu ảnh hưởng của cache/ứng dụng.
4. Dừng/xóa `demo-web` có xóa `/srv/website` không?
5. Nếu image Nginx chứa file mặc định tại `/usr/share/nginx/html`, bind mount sẽ tác động gì đến các file đó?

**Đối chiếu:** Source là `/srv/website`; target là `/usr/share/nginx/html`; `readonly` chặn ghi qua mount, host data còn sau khi xóa container. Nội dung image tại target bị che. Một request mới thường đọc nội dung từ mount, nhưng HTTP cache, cấu hình ứng dụng và file update semantics có thể làm kết quả quan sát khác kỳ vọng.

### Bài tập B — Phát hiện lỗi gõ path

Một service dự kiến đọc `/srv/config/app.yaml` trên host. Lệnh thực tế:

```bash
docker run --rm \
  -v /srv/confgi:/etc/myapp \
  alpine:3.22 ls -la /etc/myapp
```

Hãy giải thích vì sao path typo `confgi` có thể tạo thư mục host rỗng, khiến ứng dụng nhìn thấy dữ liệu sai. Viết lại bằng `--mount type=bind` với source thật `/srv/config`, target `/etc/myapp`, `readonly`, đồng thời kiểm tra `test -f /srv/config/app.yaml` trước khi chạy.

### Bài tập C — Bind mount khác named volume

Cho hai lệnh:

```bash
docker run --rm -v /srv/data:/data alpine:3.22 ls /data
docker run --rm -v appdata:/data alpine:3.22 ls /data
```

Hãy chỉ ra loại mount ở mỗi lệnh. Trong trường hợp thứ hai, tại sao không được kết luận Docker đang mount thư mục `./appdata` ở current working directory? Khi Docker quản lý volume và image có file mẫu ở `/data`, khả năng khởi tạo nội dung volume rỗng khác gì bind mount?

### Bài tập D — Bảo mật cấu hình và source code

Ứng dụng chỉ cần đọc `/etc/service/config.yaml`, nhưng người vận hành định cấp:

```text
-v /:/host:rw
```

Hãy đề xuất cấu hình ít quyền hơn, bao gồm mount một file cấu hình cụ thể ở chế độ read-only, user runtime không đặc quyền, và giải thích vì sao **mount Docker socket** hoặc cả thư mục `$HOME` là rủi ro. Nêu tình huống SELinux có thể ảnh hưởng quyền dù mode file cho phép, và tại sao không nên dùng `:Z` với thư mục hệ thống tùy tiện.

### Bài tập E — Docker Compose và remote daemon

Compose:

```yaml
services:
  worker:
    image: alpine:3.22
    command: ["sleep", "600"]
    volumes:
      - ./reports:/workspace/reports
```

Trên laptop đã có `./reports`, nhưng Docker context trỏ tới daemon ở server khác. Hãy phân tích:

1. `./reports` được Compose giải quyết theo đường dẫn cơ sở nào?
2. Source có tự được gửi từ laptop sang server không?
3. Dữ liệu nào xuất hiện ở container nếu server có thư mục trùng đường dẫn nhưng khác nội dung?
4. Cần thay đổi thiết kế thế nào nếu service phải được chạy linh hoạt trên nhiều host?

### Bài tập F — Chẩn đoán `Permission denied`

Một process container chạy UID/GID `10001:10001` và có bind mount read-write `/srv/secure` tới `/data`. Host directory thuộc UID/GID `0:0`, mode `0700`; ứng dụng báo `Permission denied`.

Hãy phân biệt quyền **của mount** (`RW=true`) với quyền **của filesystem** (`0700`), đề xuất bước kiểm tra UID mapping/ACL/SELinux, và giải thích vì sao `--read-only` hoặc đổi tag image không tự cấp quyền host.

### Bảng tự đánh giá

| Tiêu chí | Bằng chứng hoàn thành |
| --- | --- |
| Hiểu bind mount | Mô tả đúng source host → target container, không gọi là copy/sync |
| Biết dùng CLI | Dùng được `--mount type=bind` và `-v`, phân biệt source không tồn tại |
| Hiểu tính hai chiều | Kiểm chứng thay đổi từ host và từ container |
| Hiểu vòng đời | Biết xóa container không tự xóa dữ liệu host |
| Hiểu image obscuring | Biết bind vào thư mục image làm file gốc tạm bị che |
| Hiểu storage khác nhau | Phân biệt bind, named volume, writable layer, tmpfs |
| Hiểu Compose | Xem `docker compose config`, long syntax và `create_host_path` |
| Hiểu host daemon | Phân biệt local CLI, remote daemon và Docker Desktop |
| Có khả năng bảo mật | Dùng `ro`, user non-root, giới hạn source, không gắn Docker socket bừa bãi |
| Biết chẩn đoán | Dựa vào `.Mounts`, UID/GID, target, host path và logs |

## 15. Kết luận

**Bind mount nối một đường dẫn cụ thể của Docker daemon host với một đường dẫn trong container.** Với quyền thích hợp, file được đọc và ghi hai chiều tại cùng vùng dữ liệu. Khi container bị xóa, source host không tự biến mất; nhưng bind mount cũng **không** tự cung cấp backup, replication hay bảo đảm source tồn tại trên host khác.

Điểm cần kiểm tra trước khi triển khai là **source ở đâu, target che nội dung nào trong image, mode `ro/rw` ra sao, process có UID/GID nào, và Docker daemon thực sự chạy trên máy nào**. Dạng `--mount type=bind` giúp mô tả rõ ràng và thường báo lỗi khi source thiếu; dạng `-v` tiện hơn nhưng có nguy cơ âm thầm tạo thư mục host rỗng nếu gõ sai source.

Trong phát triển, bind mount rất phù hợp cho mã nguồn và file cấu hình; trong production, cần cân nhắc portability, backup, security isolation và tính bền vững khi chọn bind mount, named volume hay storage bên ngoài. Với dữ liệu chỉ cần đọc, luôn xem xét cấp mount read-only và phạm vi đường dẫn nhỏ nhất.

## Tài liệu tham khảo

- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): khái niệm, cú pháp `--mount`/`-v`, bind source, readonly, mount obscuring, propagation và SELinux.
- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): root filesystem, writable layer và các loại storage container.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): Docker-managed volumes, volume population, anonymous/named volumes và vòng đời.
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): file tạm, hạn chế nền tảng và tài nguyên bộ nhớ.
- [Docker Docs — `docker container run`](https://docs.docker.com/reference/cli/docker/container/run/): cú pháp bind mount, `--read-only`, `--user`, các tùy chọn runtime.
- [Docker Docs — `docker container inspect`](https://docs.docker.com/reference/cli/docker/container/inspect/): đọc `.Mounts`, cấu hình runtime và thực trạng container.
- [Docker Docs — Compose file `volumes` (services)](https://docs.docker.com/reference/compose-file/services/#volumes): short/long syntax, `type: bind`, `read_only` và `create_host_path`.
- [Docker Docs — Compose file reference](https://docs.docker.com/reference/compose-file/): đường dẫn tương đối, cú pháp và khả năng tương thích.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): xác định Docker daemon khi làm việc local/remote.
- [Docker Docs — Docker Desktop file sharing](https://docs.docker.com/security/for-admins/hardened-desktop/settings-management/settings-reference/#file-sharing): các giới hạn và cấu hình chia sẻ file với Docker Desktop.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/) và [User namespace remapping](https://docs.docker.com/engine/security/userns-remap/): quyền user và ánh xạ UID/GID container ↔ host.
