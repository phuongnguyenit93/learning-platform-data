# Chọn thư mục làm việc và thư mục gốc chỉ đọc

Một container có thể khởi động đúng nhưng vẫn báo `No such file or directory`, ghi dữ liệu vào sai nơi hoặc thất bại với `Read-only file system`. Hai cấu hình thường liên quan đến những lỗi này là **thư mục làm việc (working directory)** và **hệ thống tệp gốc chỉ đọc (read-only root filesystem)**. Chúng giải quyết hai câu hỏi khác nhau: tiến trình bắt đầu làm việc ở đường dẫn nào và tiến trình được phép ghi vào những vị trí nào.

Bài thuộc chương **Cấu hình chạy** trong mô-đun Docker. Người học sẽ dùng Dockerfile, Docker Engine và Docker Compose để thiết lập đường dẫn làm việc, khóa phần hệ thống tệp gốc của container, cấp vùng ghi đúng mục đích và chẩn đoán các lỗi thường gặp khi triển khai. Các ví dụ thực hành dùng **Linux container**; với Windows container, cần kiểm tra khả năng hỗ trợ từng tùy chọn theo nền tảng.

## 1. Ba khái niệm cần phân biệt trước khi cấu hình

| Khái niệm | Ý nghĩa | Cấu hình tiêu biểu | Có quyết định khả năng ghi file không? |
| --- | --- | --- | --- |
| **Working directory (CWD)** | Thư mục hiện hành của tiến trình; các đường dẫn tương đối được giải quyết từ đây | Dockerfile `WORKDIR`, `docker run -w`, Compose `working_dir` | **Không.** Chọn CWD không khóa quyền ghi |
| **Root filesystem** | Hệ thống tệp mà container nhìn thấy từ `/`, được tạo từ image layer và các lớp/mount khi chạy | `docker run --read-only`, Compose `read_only: true` | **Có.** Chỉ cho phép đọc trên root filesystem của container |
| **Mount (volume, bind, tmpfs)** | Một hệ thống tệp/vùng lưu trữ được gắn vào một đường dẫn trong container | `--mount`, `--tmpfs`, Compose `volumes`/`tmpfs` | **Có, theo quyền của mount.** Có thể cấu hình ghi hoặc chỉ đọc độc lập |

Ví dụ, một dịch vụ có thể chạy với:

- Working directory: `/app`.
- Root filesystem: chỉ đọc.
- Volume `/data`: cho phép ghi kết quả cần giữ lại.
- Tmpfs `/tmp`: cho phép ghi tệp tạm rồi bỏ khi container dừng.

Mô hình này thường hữu ích với dịch vụ có mã nguồn và dependency được đóng gói sẵn trong image, nhưng vẫn cần ghi dữ liệu phát sinh ở những vị trí đã xác định.

```mermaid
flowchart TB
    A["Image: /app và các thư viện"] --> R["Container root filesystem / (chỉ đọc)"]
    R --> B["/app (working directory, chỉ đọc)"]
    R --> C["/etc (cấu hình trong image, chỉ đọc)"]
    V["Named volume: dữ liệu bền vững"] --> D["/data (mount cho phép ghi)"]
    T["Tmpfs: dữ liệu tạm"] --> E["/tmp (mount cho phép ghi)"]
    P["Tiến trình ứng dụng"] --> B
    P --> D
    P --> E
```

**Phạm vi của `--read-only`:** tùy chọn này làm root filesystem của container chỉ đọc, nhưng **không tự chuyển mọi mount thành chỉ đọc**. Một volume hoặc bind mount được gắn ở chế độ ghi vẫn có thể ghi. Ngược lại, thay working directory không tạo ra vùng ghi mới.

## 2. Thư mục làm việc là gì?

Mỗi tiến trình có một **current working directory (CWD)**. Khi ứng dụng mở đường dẫn tương đối như `./config.yml` hoặc `logs/output.txt`, hệ điều hành giải quyết đường dẫn dựa trên CWD. Các đường dẫn tuyệt đối như `/data/result.json` được giải quyết từ root filesystem, không phụ thuộc CWD.

Giả sử container có cấu trúc:

```text
/
├── app/
│   ├── server.sh
│   └── config.yml
├── data/
└── tmp/
```

Nếu CWD là `/app`, lệnh `cat config.yml` đọc `/app/config.yml`. Nếu CWD là `/`, cùng lệnh đó tìm `/config.yml` và có thể thất bại. Trong cả hai trường hợp, lệnh `cat /app/config.yml` vẫn chỉ đúng một file.

Lệnh `pwd` in thư mục hiện hành:

```bash
docker run --rm -w /etc alpine:3.21 sh -c 'pwd; ls -ld .'
```

Kết quả dòng `pwd` là `/etc`. Ví dụ này đặt CWD bằng lệnh chạy container; nó không yêu cầu thay đổi image hay Dockerfile.

### 2.1. `WORKDIR` trong Dockerfile

Dockerfile có chỉ thị `WORKDIR` để đặt thư mục làm việc cho các chỉ thị tiếp theo, bao gồm `RUN`, `CMD`, `ENTRYPOINT`, `COPY` và `ADD` khi đường dẫn đích có liên quan. Giá trị `WORKDIR` cũng được ghi vào cấu hình image làm CWD mặc định khi tạo container.

```dockerfile
FROM alpine:3.21

WORKDIR /app
COPY config.yml ./config.yml
RUN pwd && ls -l ./config.yml
CMD ["sh", "-c", "pwd; cat ./config.yml"]
```

Khi build, `COPY` đặt file vào `/app/config.yml`, `RUN` chạy với CWD `/app`, và khi chạy container, lệnh trong `CMD` cũng có CWD mặc định là `/app`.

**Lưu ý quan trọng:**

- Nếu đường dẫn trong `WORKDIR` chưa tồn tại, Dockerfile builder sẽ tạo nó trong image.
- `WORKDIR` có thể dùng đường dẫn tương đối; khi đó nó được giải quyết dựa trên `WORKDIR` trước đó. Ví dụ `WORKDIR /srv` rồi `WORKDIR api` tạo CWD cuối `/srv/api`.
- Nên ưu tiên đường dẫn **tuyệt đối**, chẳng hạn `WORKDIR /app`, để tránh phụ thuộc vào base image.
- `RUN cd /app` chỉ đổi thư mục trong quá trình thực thi lệnh shell đó; không thay thế được `WORKDIR` cho các chỉ thị Dockerfile hoặc container tiếp theo.
- `WORKDIR` không phải `chroot` và không giới hạn tiến trình chỉ truy cập thư mục đã chọn. Ứng dụng vẫn có thể dùng đường dẫn tuyệt đối khác nếu filesystem và quyền cho phép.

Ví dụ dễ nhầm:

```dockerfile
FROM alpine:3.21
WORKDIR /srv
WORKDIR api
CMD ["pwd"]
```

Lệnh `pwd` lúc chạy in `/srv/api`. Nếu muốn chắc chắn từ đầu, viết luôn `WORKDIR /srv/api`.

### 2.2. Ghi đè lúc chạy bằng `-w` hoặc `--workdir`

Không cần rebuild image nếu chỉ muốn đổi CWD tại thời điểm khởi tạo container:

```bash
docker run --rm -w /tmp alpine:3.21 pwd
docker run --rm --workdir /etc alpine:3.21 pwd
```

Tùy chọn `-w` của `docker run` **ghi đè working directory mặc định trong image cho container được tạo**. Nếu chỉ định một thư mục chưa tồn tại, Docker có thể tạo thư mục đó khi tạo container; tuy nhiên khi dùng root filesystem chỉ đọc, tốt nhất **chuẩn bị sẵn đường dẫn trong image** hoặc gắn mount hợp lệ, tránh phụ thuộc vào khả năng tạo mới ở thời điểm chạy.

Thứ tự cấu hình dễ nhớ:

| Tình huống | CWD dùng cho tiến trình chính |
| --- | --- |
| Dockerfile có `WORKDIR /app`, không ghi đè | `/app` |
| Dockerfile có `WORKDIR /app`, chạy với `-w /opt/run` | `/opt/run` |
| Compose khai báo `working_dir: /workspace` | `/workspace`, ghi đè giá trị từ image |
| `docker exec -w /data ...` | `/data` **chỉ với tiến trình được chạy bởi lệnh exec đó** |

Khi chạy `docker exec`, việc chọn một CWD riêng cho lệnh kiểm tra **không sửa** CWD của tiến trình chính đã hoạt động bên trong container.

### 2.3. CWD trong container khác thư mục trên host

Nếu đứng tại `C:\projects\api` trên Windows hoặc `/home/user/api` trên Linux rồi chạy `docker run -w /app ...`, tiến trình trong container vẫn bắt đầu tại `/app`. Tùy chọn `-w` **không tự mount thư mục làm việc trên host** vào container.

Muốn truy cập mã nguồn trên host, cần mount được khai báo riêng:

```bash
# Ví dụ trên Linux; thay /absolute/path/to/project bằng đường dẫn có thật.
docker run --rm \
  --mount type=bind,src=/absolute/path/to/project,dst=/workspace,readonly \
  --workdir /workspace \
  alpine:3.21 sh -c 'pwd; ls -la'
```

Ở đây mount đưa nội dung thư mục host vào `/workspace`, còn `--workdir` chỉ chọn `/workspace` làm CWD. `readonly` của mount giúp tránh việc container ghi ngược vào thư mục nguồn; nó **khác** với root filesystem chỉ đọc.

## 3. Root filesystem của container hình thành như thế nào?

Docker image thường gồm các layer không bị sửa trực tiếp khi chạy. Theo mặc định, Docker Engine tạo thêm một **writable container layer** ở phía trên image layers, nhờ đó ứng dụng có thể tạo, sửa hoặc xóa file bên trong filesystem của container.

```mermaid
flowchart TB
    I["Image layers (read-only)"] --> U["Union filesystem trong container"]
    W["Writable container layer (mặc định)"] --> U
    U --> P["Tiến trình nhìn thấy cây thư mục /"]
    M["Mounts: volume / bind / tmpfs"] --> P
```

Ví dụ, nếu tiến trình ghi `/app/runtime.log` mà không có mount tại `/app`, dữ liệu thường được lưu trong writable layer của container. Khi container bị **xóa và tạo lại**, dữ liệu này không tự chuyển sang container mới. `docker stop` rồi `docker start` trên **cùng đối tượng container** lại là một vòng đời khác: writable layer vẫn còn nếu container chưa bị xóa.

Điều này tạo ra hai hệ quả:

1. Image không bị sửa chỉ vì container ghi file vào writable layer.
2. Writable layer không phải nơi phù hợp cho dữ liệu cần sống qua việc tạo lại container. Nên chuyển dữ liệu lâu dài sang volume hoặc hệ thống lưu trữ thích hợp.

### 3.1. Bật root filesystem chỉ đọc

Docker CLI cung cấp tùy chọn:

```bash
docker run --rm --read-only alpine:3.21 \
  sh -c 'cat /etc/os-release >/dev/null; echo "read ok"'
```

Lệnh đọc file có sẵn trong image và in `read ok`. Nếu thử tạo file trong một thư mục thuộc root filesystem:

```bash
docker run --rm --read-only alpine:3.21 \
  sh -c 'echo hello > /etc/new-config.txt'
```

Lệnh được dự kiến **thất bại** với thông báo tương tự `Read-only file system` và exit code khác `0`. Việc thất bại là mục đích của ví dụ, không phải lỗi cài Docker.

Tùy chọn `--read-only` hạn chế ghi lên **root filesystem** của container; nó không khóa cổng mạng, không thay đổi CWD và không mặc nhiên cấm mọi system call hoặc mount riêng. Vì vậy đây là một biện pháp **giảm khả năng sửa file hệ thống khi chạy**, cần kết hợp với các kiểm soát khác.

### 3.2. Vì sao ứng dụng có thể lỗi dù chỉ phục vụ HTTP?

Nhiều ứng dụng hoặc thư viện ghi dữ liệu mà người phát triển không để ý:

| Đường dẫn thường gặp | Mục đích | Nếu root filesystem chỉ đọc |
| --- | --- | --- |
| `/tmp` | File tạm, socket tạm, giải nén | Cần mount ghi riêng nếu ứng dụng tạo file |
| `/run` hoặc `/var/run` | PID file, socket, thông tin runtime | Có thể cần tmpfs hoặc cấu hình đổi vị trí |
| `/var/cache/...` | Cache, dữ liệu biên dịch tạm | Cần tách thành vùng ghi hoặc bỏ cơ chế cache |
| `/var/log/...` | File log ứng dụng | Có thể chuyển sang stdout/stderr hoặc volume |
| `/app/uploads` | File người dùng tải lên | Cần volume/object storage, quyền ghi và thiết kế dữ liệu |
| `/home/...` | Thư mục home của tiến trình, cache thư viện | Cần chuẩn bị quyền và vùng ghi hoặc thay cấu hình |

Không nên khắc phục bằng cách tắt `--read-only` ngay khi thấy lỗi. Trước tiên xác định **đúng vị trí và mục đích ghi**: file tạm, file lưu bền, cache hay tệp cấu hình. Chọn loại mount phù hợp với vòng đời dữ liệu.

## 4. Cho phép ghi ở vị trí được kiểm soát: tmpfs, volume, bind mount

| Cơ chế | Đặc tính dữ liệu | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| **Tmpfs** | Tạm thời, không tồn tại sau khi container dừng; trên Linux dùng bộ nhớ và có thể liên quan swap | `/tmp`, `/run` | Giới hạn dung lượng, tránh ghi dữ liệu cần giữ |
| **Named volume** | Tồn tại độc lập với một phiên chạy container đến khi bị xóa | `/data` | Quản lý backup, phân quyền, vòng đời và dung lượng |
| **Bind mount** | Dùng thư mục/file cụ thể từ host | `/config`, thư mục log | Phụ thuộc cấu trúc host; có thể vô tình cấp quyền sửa file host nếu RW |

### 4.1. Tmpfs cho dữ liệu tạm

Trên Linux Docker Engine, dùng `--tmpfs`:

```bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  alpine:3.21 \
  sh -c 'echo temporary > /tmp/example.txt; cat /tmp/example.txt'
```

Root filesystem vẫn chỉ đọc; riêng `/tmp` là tmpfs có thể ghi. Tùy chọn `noexec` hạn chế thực thi file trực tiếp từ mount, `nosuid` hạn chế hiệu lực setuid/setgid ở đó; chúng chỉ phù hợp khi ứng dụng **không cần** các hành vi bị chặn. `size=16m` đặt giới hạn dung lượng cho tmpfs ví dụ.

Tmpfs là **lưu trữ tạm**: dữ liệu không được dùng làm kho bền vững. Khi container kết thúc và tmpfs bị tháo, file tạm không còn. Với Docker Desktop, tmpfs ở Linux container thuộc môi trường Linux của Docker, không phải một thư mục độc lập trên filesystem Windows/macOS.

### 4.2. Named volume cho dữ liệu cần tồn tại

Volume cho phép dữ liệu ở `/data` tồn tại qua việc **xóa container và tạo lại container mới** nếu gắn lại đúng volume.

```bash
docker volume create runtime-data-lab

docker run --rm \
  --read-only \
  --mount type=volume,src=runtime-data-lab,dst=/data \
  alpine:3.21 sh -c 'echo persistent > /data/result.txt'

docker run --rm \
  --mount type=volume,src=runtime-data-lab,dst=/data \
  alpine:3.21 cat /data/result.txt
```

Lệnh cuối in `persistent`. Dù container đầu đã bị xóa bởi `--rm`, volume vẫn tồn tại. **`--read-only` không biến volume ghi thành chỉ đọc**.

Volume cũng có thể được gắn ở chế độ chỉ đọc:

```bash
docker run --rm \
  --mount type=volume,src=runtime-data-lab,dst=/data,readonly \
  alpine:3.21 cat /data/result.txt
```

Nếu container truy cập cùng volume với quyền ghi, cần thiết kế quyền truy cập, khóa và đồng bộ dữ liệu phù hợp; root filesystem chỉ đọc không ngăn xung đột ghi trên volume.

### 4.3. Bind mount chỉ đọc để cấp cấu hình

Khi ứng dụng cần đọc file cấu hình nằm trên host:

```bash
# Thay /absolute/path/to/config bằng thư mục có thật trên Linux host.
docker run --rm \
  --read-only \
  --mount type=bind,src=/absolute/path/to/config,dst=/config,readonly \
  alpine:3.21 ls -la /config
```

Lúc này **cả root filesystem và bind mount `/config` đều chỉ đọc** theo cấu hình ví dụ. Tuy vậy, bind mount được khai báo **mặc định có thể ghi** nếu không chỉ định `readonly`/`ro`; cần kiểm tra từng mount khi dữ liệu nguồn quan trọng.

Nếu yêu cầu giữ bí mật thông tin cấu hình, bind mount chỉ đọc chỉ giải quyết **quyền ghi**, không tự mã hóa, ẩn nội dung với tiến trình đã có quyền đọc hay thay thế secret management.

## 5. Thực hành tích hợp: CWD cố định, root chỉ đọc, dữ liệu vẫn ghi được

Phòng lab này đi từ cấu hình mặc định đến cấu hình có vùng ghi riêng. Tạo một thư mục làm việc trên máy phát triển chứa hai file `Dockerfile` và `run.sh` dưới đây. Chạy các lệnh từ thư mục đó với Docker Engine có thể dùng Linux image Alpine.

### Bước 1. Tạo image có CWD `/app`

File `Dockerfile`:

```dockerfile
FROM alpine:3.21

WORKDIR /app
RUN mkdir -p /data
COPY run.sh ./run.sh
CMD ["sh", "./run.sh"]
```

File `run.sh`:

```sh
#!/bin/sh
set -eu

printf 'CWD=%s\n' "$PWD"
printf 'created-at=%s\n' "$(date +%s)" > /data/result.txt
printf 'cache\n' > /tmp/cache.txt
cat /data/result.txt
```

Build image:

```bash
docker build -t runtime-config-lab:1.0 .
```

Dockerfile tạo sẵn `/app` và `/data`. Trong image, script dùng hai đường dẫn **tuyệt đối** để ghi dữ liệu: `/data/result.txt` (kết quả lâu dài) và `/tmp/cache.txt` (dữ liệu tạm).

### Bước 2. Chạy mặc định

```bash
docker run --rm runtime-config-lab:1.0
```

Kết quả mong đợi gồm `CWD=/app` và một dòng `created-at=...`. Lệnh thành công vì root filesystem mặc định có writable layer cho container.

**Nhưng** sau khi container kết thúc, `--rm` xóa nó cùng writable layer của nó. Nếu chạy lại, file `/data/result.txt` được tạo trong **container mới**; không có dữ liệu liên tục giữa hai phiên.

### Bước 3. Bật `--read-only` và quan sát lỗi

```bash
docker run --rm --read-only runtime-config-lab:1.0
```

Ứng dụng sẽ in `CWD=/app`, rồi thất bại khi cố ghi `/data/result.txt` vào root filesystem chỉ đọc. Vì script sử dụng `set -e`, nó dừng trước bước ghi `/tmp/cache.txt`. Đây là hành vi **dự kiến** để chứng minh phạm vi của `--read-only`.

Nếu chỉ đổi working directory:

```bash
docker run --rm --read-only -w /tmp runtime-config-lab:1.0
```

Lệnh này sẽ **thất bại trước bước ghi dữ liệu**, vì `CMD ["sh", "./run.sh"]` dùng đường dẫn tương đối, còn script chỉ có tại `/app/run.sh` chứ không có trong `/tmp`. Đây là một lỗi độc lập phát sinh do đổi CWD. Với image cố định như trong lab, **không nên** ghi đè CWD bừa bãi. Nếu muốn thay CWD để thử và vẫn thực thi script, có thể chạy với đường dẫn script tuyệt đối:

```bash
docker run --rm --read-only -w /tmp \
  runtime-config-lab:1.0 sh /app/run.sh
```

Lệnh này sẽ tìm được script, nhưng thao tác ghi `/data` vẫn lỗi vì root filesystem chỉ đọc. CWD và quyền ghi là hai vấn đề riêng.

### Bước 4. Thêm volume và tmpfs để chạy thành công

```bash
docker volume create runtime-config-lab-data

docker run --rm \
  --read-only \
  --workdir /app \
  --mount type=volume,src=runtime-config-lab-data,dst=/data \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  runtime-config-lab:1.0
```

Kết quả mong đợi là ứng dụng in `CWD=/app` và timestamp mà không còn lỗi ghi. Vì:

- `/app` chứa mã nguồn/script sẵn trong image và chỉ cần đọc.
- `/data` là mount volume **cho phép ghi**, dùng để giữ kết quả.
- `/tmp` là tmpfs **cho phép ghi**, dành cho dữ liệu tạm.
- Phần còn lại của root filesystem vẫn chỉ đọc.

Xem kết quả còn lưu trong volume sau khi container đầu đã xóa:

```bash
docker run --rm \
  --mount type=volume,src=runtime-config-lab-data,dst=/data,readonly \
  alpine:3.21 cat /data/result.txt
```

### Bước 5. Xem cấu hình thực tế của container đang chạy

Script trong lab kết thúc rất nhanh, nên tạo một container khác có tiến trình `sleep` để có thời gian `inspect`:

```bash
docker run -d --name runtime-config-debug \
  --read-only \
  --workdir /app \
  --mount type=volume,src=runtime-config-lab-data,dst=/data \
  --tmpfs /tmp:rw,size=16m \
  runtime-config-lab:1.0 sleep 600

docker inspect --format \
  'workdir={{.Config.WorkingDir}} readOnlyRoot={{.HostConfig.ReadonlyRootfs}}' \
  runtime-config-debug

docker inspect --format '{{json .Mounts}}' runtime-config-debug
docker exec -w /data runtime-config-debug pwd
```

Kết quả mong đợi:

- `workdir=/app`.
- `readOnlyRoot=true`.
- `docker exec -w /data ... pwd` in `/data`, nhưng **chỉ đối với tiến trình exec**.
- Trường `Mounts` mô tả mount được Docker inspect báo cáo; cấu hình tmpfs còn xem được trong `HostConfig` hoặc output inspect toàn bộ.

Sau khi kiểm tra, dọn dẹp **đúng đối tượng tạo trong lab**:

```bash
docker rm -f runtime-config-debug
docker volume rm runtime-config-lab-data
```

Lệnh `docker volume rm` xóa dữ liệu trong volume phòng lab. Chỉ chạy khi không còn cần giữ kết quả và volume không còn được container nào sử dụng. Image `runtime-config-lab:1.0` có thể giữ lại để thực hành tiếp; nếu muốn dọn, kiểm tra container liên quan trước khi dùng `docker image rm runtime-config-lab:1.0`.

## 6. Cấu hình tương đương trong Docker Compose

Khi cấu hình nhiều service, Compose giúp khai báo cùng ý tưởng dưới dạng YAML:

```yaml
services:
  app:
    build: .
    image: runtime-config-lab:1.0
    working_dir: /app
    read_only: true
    tmpfs:
      - /tmp:size=16m,mode=1777
    volumes:
      - type: volume
        source: app-data
        target: /data

volumes:
  app-data:
```

Lưu file thành `compose.yaml` cạnh `Dockerfile` và `run.sh` rồi chạy:

```bash
docker compose run --rm --build app
docker compose ps --all
```

`working_dir: /app` đặt CWD của tiến trình trong service, `read_only: true` đặt root filesystem chỉ đọc, `tmpfs` cung cấp vùng ghi tạm tại `/tmp`, còn volume `app-data` cung cấp vùng ghi bền tại `/data`. Do script kết thúc nhanh, `docker compose run --rm` phù hợp với bài lab một lần thực thi.

| Docker CLI | Docker Compose | Công dụng |
| --- | --- | --- |
| `docker run -w /app` | `working_dir: /app` | Chọn CWD khi chạy |
| `docker run --read-only` | `read_only: true` | Root filesystem chỉ đọc |
| `--tmpfs /tmp:...` | `tmpfs:` | Mount thư mục tạm |
| `--mount type=volume,...` | `volumes:` | Mount vùng dữ liệu |
| `--mount type=bind,...,readonly` | `volumes` long syntax `read_only: true` trên mount | Chỉ đọc **một mount**, không phải cả root |

Trong Compose, cấu hình tương ứng với bind mount chỉ đọc có thể viết:

```yaml
services:
  app:
    image: alpine:3.21
    working_dir: /config
    read_only: true
    volumes:
      - type: bind
        source: /absolute/path/to/config
        target: /config
        read_only: true
    command: ["sh", "-c", "pwd; ls -la"]
```

Ví dụ bind mount yêu cầu đường dẫn `source` tồn tại và thích hợp với hệ điều hành host. Nếu sử dụng Windows/macOS qua Docker Desktop, quy tắc ánh xạ đường dẫn host có thể khác nhau. Không dùng nguyên đường dẫn Linux minh họa nếu host không có nó.

**Dọn dữ liệu Compose:** lệnh `docker compose down -v` có thể xóa **named volumes** do Compose quản lý và dữ liệu của chúng. Chỉ dùng khi chủ đích dọn phòng lab; trong môi trường có dữ liệu thật, phải có quy trình backup và quản lý volume riêng.

## 7. Thứ tự ưu tiên và quan hệ giữa các cấu hình

| Mức cấu hình | Đặt CWD | Đặt quyền ghi root filesystem | Ghi chú |
| --- | --- | --- | --- |
| **Image** | `WORKDIR /app` | Không có cơ chế Dockerfile tương đương để bắt buộc root chỉ đọc khi chạy | `WORKDIR` tạo giá trị mặc định và ảnh hưởng quá trình build |
| **Docker CLI khi tạo container** | `docker run -w /run` | `docker run --read-only` | Ghi đè CWD từ image và quyết định chế độ root filesystem cho container |
| **Compose service** | `working_dir: /run` | `read_only: true` | Là cấu hình tạo container tương ứng cho service |
| **Tiến trình exec bổ sung** | `docker exec -w /data` | Không thay đổi chế độ read-only root của container | CWD riêng cho lệnh exec, mount và quyền vẫn theo container |

Có ba điểm cần ghi nhớ:

1. `WORKDIR` không đồng nghĩa với `VOLUME`. Nó chọn thư mục, không tự gắn vùng lưu trữ.
2. `-w` và `working_dir` không phải tính năng kiểm soát quyền. Chúng chỉ ảnh hưởng CWD; quyền ghi phụ thuộc filesystem, mount và user.
3. `--read-only` không làm dữ liệu trên volume biến mất hay được mã hóa. Volume/bind mount là tài nguyên riêng với quyền và vòng đời riêng.

### Vì sao Dockerfile không đủ để bắt buộc `--read-only`?

Dockerfile mô tả cách tạo image và metadata như `WORKDIR`. Chế độ root filesystem chỉ đọc là **chính sách khởi tạo container do runtime/orchestrator áp dụng**. Một image có thể được chạy lần này với `--read-only`, lần sau không có cờ đó. Muốn thống nhất giữa các môi trường cần quy định chính sách trong Compose, hệ thống điều phối, pipeline triển khai hoặc chính sách kiểm soát nền tảng.

Khi chạy Kubernetes, thuộc tính tương ứng thường được khai báo tại `securityContext.readOnlyRootFilesystem: true` cho container Linux, kết hợp volume hoặc `emptyDir` cho đường dẫn cần ghi:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: readonly-example
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "pwd; echo ok >/tmp/probe.txt; sleep 3600"]
      workingDir: /tmp
      securityContext:
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
```

Manifest cho thấy CWD (`workingDir`), root filesystem chỉ đọc và vùng ghi tạm là **ba trường khác nhau**. `emptyDir` với `medium: Memory` cho phép sử dụng một vùng nhớ tạm có vòng đời gắn với Pod; không phải volume dữ liệu bền vững. Ví dụ là minh họa mối liên hệ cấu hình, không yêu cầu phải học Kubernetes để vận hành Docker Engine.

## 8. Quyền người dùng và read-only root filesystem

Chọn root filesystem chỉ đọc là một bước làm giảm khả năng tiến trình sửa file trong hệ thống. Nhưng nếu ứng dụng chạy bằng `root` và gắn bind mount host ở chế độ ghi, nó vẫn có thể sửa dữ liệu host mà mount cho phép. Ngược lại, một tiến trình **không phải root** có thể bị `Permission denied` khi ghi vào volume, ngay cả khi mount có quyền ghi.

Phân biệt ba kiểu lỗi:

| Thông báo | Giải thích thường gặp | Việc cần kiểm tra |
| --- | --- | --- |
| `Read-only file system` | Filesystem hoặc mount được gắn chế độ chỉ đọc | `--read-only`, `read_only`, quyền mount |
| `Permission denied` | Quyền UID/GID, mode, ACL hoặc chính sách bảo mật không cho phép | User trong container, chủ sở hữu path, permissions/ACL và LSM |
| `No such file or directory` | Đường dẫn tương đối được giải quyết sai, file bị mount che, hoặc file/loader không tồn tại | CWD, command, `WORKDIR`, nội dung image và mount |

Đối với môi trường sản xuất, thường nên chạy tiến trình bằng user không có đặc quyền, cấp quyền ghi **đúng** những volume cần thiết và giới hạn mount. Chẳng hạn, nếu image sử dụng `USER 10001:10001`, thư mục dữ liệu phải có quyền phù hợp cho UID/GID đó. Không nên sửa bằng cách cho quyền `777` tràn lan hoặc chạy container đặc quyền chỉ để vượt lỗi filesystem.

Các kỹ thuật hỗ trợ bảo mật khác như giới hạn Linux capabilities, seccomp, AppArmor/SELinux, bỏ quyền leo thang, quản lý secrets và giới hạn tài nguyên là những **lớp kiểm soát bổ sung**; root filesystem chỉ đọc không thay thế chúng.

## 9. Chẩn đoán vấn đề khi triển khai

### Bước 1. Xác định container và working directory hiệu lực

```bash
docker ps -a
docker inspect --format '{{.Config.WorkingDir}}' CONTAINER
docker image inspect --format '{{.Config.WorkingDir}}' IMAGE
```

Thay `CONTAINER` và `IMAGE` bằng tên/ID thực tế. Nếu giá trị khác nhau, container có thể được tạo với override từ Docker CLI hoặc Compose. Đường dẫn mặc định của image không phải lúc nào cũng là đường dẫn mà container đang dùng.

### Bước 2. Xem root filesystem có thực sự chỉ đọc không

```bash
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' CONTAINER
```

`true` cho thấy Docker HostConfig của container bật root filesystem chỉ đọc. Nếu bạn mong đợi `true` nhưng nhận `false`, kiểm tra tham số `docker run`, file Compose hiệu lực và quy trình đã tạo container (có thể container cũ chưa được tái tạo sau khi đổi cấu hình).

### Bước 3. Xem các mount và vùng dữ liệu

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER
docker volume ls
docker volume inspect VOLUME
```

Trường `Mounts` giúp đối chiếu `Destination`, `Type`, `Source` và `RW` cho các mount được báo cáo. Riêng tmpfs có thể xem trong cấu hình host container và kiểm tra bên trong container đang chạy khi cần. Một mount tại `/app` cũng có thể **che nội dung `/app` vốn có trong image**, dẫn đến lỗi thiếu file mặc dù Dockerfile đã `COPY` thành công.

### Bước 4. Xác định đường dẫn gây lỗi

```bash
docker logs CONTAINER

# Nếu container đang chạy:
docker exec CONTAINER pwd
docker exec CONTAINER sh -c 'id; ls -ld /app /tmp /data'
```

Không phải mọi image đều có `sh` hoặc các lệnh `id`, `ls`; ví dụ image tối giản/distroless có thể không chứa shell. Khi đó cần dùng khả năng quan sát từ nền tảng, log, metadata image hoặc một môi trường debug được phép.

Nếu ứng dụng ghi đường dẫn tương đối như `./logs/app.log`, hãy kiểm tra **CWD** trước. Nếu ghi `/tmp/file` mà lỗi `Read-only file system`, kiểm tra xem `/tmp` đã có tmpfs/mount ghi chưa. Nếu có volume nhưng lỗi `Permission denied`, kiểm tra user và quyền trên volume thay vì bỏ tùy chọn `--read-only`.

### Bảng tình huống thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Container báo không tìm được `./run.sh` sau khi đổi `-w` | `CMD` dùng đường dẫn tương đối phụ thuộc CWD | Đặt `WORKDIR` đúng, gọi script bằng đường dẫn tuyệt đối |
| Ứng dụng báo `Read-only file system: /tmp/...` | Root chỉ đọc nhưng ứng dụng cần file tạm | Mount tmpfs vào `/tmp` với quyền/tùy chọn phù hợp |
| Ghi `/data/result.txt` lỗi dù đã bật `--read-only` đúng chủ đích | Không có mount ghi tại `/data` | Gắn volume hoặc storage thích hợp, kiểm tra mount |
| Ghi vào volume báo `Permission denied` | UID/GID hoặc ACL của mount không phù hợp | Kiểm tra/chỉnh quyền đúng user ứng dụng |
| Tệp mới biến mất khi container được tạo lại | Ghi vào writable layer hoặc tmpfs | Chuyển dữ liệu cần giữ sang volume/storage bền vững |
| `COPY` đã thêm file nhưng khi chạy không thấy | Bind/volume mount che thư mục có file | Kiểm tra đích mount, chuyển vị trí mount hoặc bố trí lại image |
| Compose khai báo `read_only: true` nhưng inspect hiện `false` | Container đang chạy được tạo từ cấu hình cũ hoặc khác project | Xác minh context/project, `docker compose config`, tạo lại container có kiểm soát |
| Ứng dụng cần ghi file log dưới `/var/log` | App ghi file trực tiếp vào root chỉ đọc | Cấu hình log stdout/stderr hoặc gắn vùng dữ liệu phù hợp |
| Startup lỗi ở `/run` do cần socket/PID file | Chưa có vùng runtime ghi được | Cân nhắc tmpfs `/run` và xác định quyền đúng |

### Lưu ý về thứ tự mount và dữ liệu trong image

Nếu image có file `/app/config.yml`, nhưng bạn bind mount một thư mục host **trống** vào `/app`, container nhìn thấy nội dung mount thay vì nội dung thư mục trong image ở vị trí đó. Kết quả có thể là `config.yml` biến mất khỏi góc nhìn container. Đây là hành vi mount che thư mục gốc, không phải Dockerfile đã xóa file.

Để tránh, nên tách rõ:

- `/app`: mã nguồn/runtime đã đóng gói, chủ yếu chỉ đọc.
- `/config`: cấu hình được inject qua mount/secret.
- `/data`: dữ liệu cần lưu bền.
- `/tmp` hoặc `/run`: trạng thái tạm, có giới hạn.

Như vậy, việc đổi CWD, thay mount hoặc khởi tạo lại container ít có nguy cơ làm mất đường dẫn quan trọng.

## 10. Thiết kế cấu hình phù hợp với vòng đời ứng dụng

Không có một bộ đường dẫn mặc định phù hợp với mọi ứng dụng. Khi thiết kế Dockerfile và runtime configuration, xác định:

1. **Ứng dụng cần đọc từ đâu?** Đóng gói binary, thư viện, asset trong image hoặc cấp qua mount chỉ đọc; cố định `WORKDIR` bằng đường dẫn tuyệt đối.
2. **Ứng dụng thực sự cần ghi ở đâu?** Liệt kê file tạm, cache, output, log và socket; hạn chế số vị trí cần ghi.
3. **Dữ liệu phải sống bao lâu?** Tmpfs cho dữ liệu tạm; volume hoặc dịch vụ lưu trữ ngoài cho dữ liệu cần giữ lâu dài.
4. **Ai có quyền ghi?** Chọn user không đặc quyền và thiết lập ownership/permission trên mount phù hợp.
5. **Có thể áp dụng root filesystem chỉ đọc không?** Kiểm thử với `--read-only` và chỉ thêm mount ghi khi có nhu cầu xác thực.
6. **Triển khai có được khai báo nhất quán không?** Đưa `working_dir`, `read_only`, `tmpfs` và `volumes` vào Compose hoặc hệ thống điều phối thay vì trông chờ thao tác thủ công.

Ví dụ một HTTP API stateless thường có cấu hình:

| Đường dẫn | Nhu cầu | Phương án điển hình |
| --- | --- | --- |
| `/app` | Đọc binary/code và asset | Nội dung image, root filesystem chỉ đọc |
| `/config` | Đọc cấu hình khi chạy | Secret/config mount chỉ đọc |
| `/tmp` | File tạm trong xử lý request | Tmpfs giới hạn dung lượng |
| `/data` | Nếu có dữ liệu bền vững cục bộ | Volume với backup, quyền truy cập được kiểm soát |
| stdout/stderr | Nhật ký ứng dụng | Ghi trực tiếp ra console để runtime thu log |

Khi ứng dụng dựa vào local state quá nhiều, cần xem xét thiết kế lại hoặc chọn loại lưu trữ phù hợp; thêm nhiều vùng ghi chỉ để vượt qua `--read-only` có thể che mất vấn đề thiết kế vòng đời dữ liệu.

## 11. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Một image khai báo `WORKDIR /app`. Bạn chạy `docker run -w /srv image pwd`. Đường dẫn được in là gì? Lệnh đó có thay đổi Dockerfile không?

**Câu 2.** Đặt `-w /tmp` có đồng nghĩa `/tmp` được phép ghi khi đã bật `--read-only` không? Vì sao?

**Câu 3.** Container chạy với `--read-only` nhưng vẫn ghi được `/data/out.json`. Điều kiện nào khiến điều đó hợp lệ?

**Câu 4.** Bạn dùng `--rm` và lưu kết quả vào `/app/result.json` nhưng không gắn mount. Kết quả còn tồn tại sau khi container bị xóa không? Nếu muốn giữ, cần làm gì?

**Câu 5.** Một ứng dụng ghi `./cache/app.tmp` và báo file không tồn tại sau khi đổi `working_dir` trong Compose. Bạn kiểm tra gì trước?

**Câu 6.** Sau khi gắn thư mục host vào `/app`, file `/app/start.sh` được `COPY` trong Dockerfile không còn nhìn thấy. Nguyên nhân nào khả dĩ?

**Câu 7.** Hãy đề xuất cấu hình cho một service chỉ cần đọc `/app`, dùng file tạm `/tmp` và ghi dữ liệu cần giữ ở `/data`. Nêu ý nghĩa của `WORKDIR`, `--read-only`, tmpfs và volume.

**Câu 8.** Vì sao root filesystem chỉ đọc chưa đủ để bảo vệ dữ liệu quan trọng nếu container vẫn có bind mount tới thư mục host ở chế độ ghi?

### Gợi ý đáp án

1. `/srv`. Tùy chọn `-w` ghi đè CWD của **container được tạo**, không sửa Dockerfile/image gốc.
2. Không. `-w` chỉ chọn CWD; muốn ghi vào `/tmp` khi root chỉ đọc cần tmpfs hoặc mount ghi phù hợp.
3. `/data` có volume, bind mount hoặc loại mount khác đang cho phép ghi; `--read-only` không vô hiệu hóa mount ghi.
4. Không, vì writable layer của container bị xóa theo container. Gắn một volume hoặc lưu vào hệ thống lưu trữ ngoài tùy yêu cầu.
5. Kiểm tra CWD hiệu lực, đường dẫn tương đối, vị trí script và mount có che thư mục hoặc thiếu quyền không.
6. Mount tại `/app` che nội dung ở cùng vị trí có sẵn trong image.
7. Đặt `WORKDIR /app`; chạy `--read-only`; mount tmpfs ở `/tmp` và volume ở `/data`, cùng user/quyền tương ứng.
8. Bind mount ghi cung cấp một đường ghi tới dữ liệu bên ngoài root filesystem; quyền sửa trên mount vẫn do cấu hình mount, user và chính sách host quyết định.

## Tài liệu tham khảo

- [Dockerfile reference — `WORKDIR`](https://docs.docker.com/reference/dockerfile/#workdir): hành vi chỉ thị `WORKDIR` và đường dẫn tương đối.
- [Docker CLI — `docker run`](https://docs.docker.com/reference/cli/docker/container/run/): tùy chọn `--workdir` và `--read-only`.
- [Docker — Tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): cơ chế tmpfs, giới hạn và các tùy chọn hỗ trợ.
- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/): dữ liệu bền vững và vòng đời volume.
- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): mount đường dẫn host, chế độ chỉ đọc và giới hạn.
- [Docker Compose file reference — Services](https://docs.docker.com/reference/compose-file/services/): các trường `working_dir`, `read_only`, `tmpfs` và `volumes`.

Khi chọn cấu hình chạy, cần **tách quyết định về vị trí làm việc khỏi quyết định về quyền ghi**. `WORKDIR`/`-w`/`working_dir` xác định nơi giải quyết đường dẫn tương đối; `--read-only`/`read_only` khóa root filesystem; mount cấp quyền ghi hoặc chỉ đọc ở những đường dẫn có mục đích rõ ràng. Thiết kế đúng ba lớp này giúp container dễ tái tạo, giảm khả năng sửa file ngoài ý muốn và giúp tìm nguyên nhân lỗi triển khai nhanh hơn.
