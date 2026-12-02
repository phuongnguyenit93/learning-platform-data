# Chạy ứng dụng bằng người dùng không phải root

## 1. Vì sao ứng dụng trong container không nên mặc định chạy với UID 0?

Container giúp đóng gói ứng dụng và cô lập nhiều tài nguyên bằng các cơ chế Linux như namespaces, cgroups và các lớp giới hạn quyền. Nhưng **container không phải ranh giới bảo mật tuyệt đối**; các container Linux thông thường vẫn chia sẻ kernel với môi trường Linux đang chạy Docker Engine.

Nếu process ứng dụng chạy dưới **root (UID 0) trong container**, nó có thể có nhiều quyền hơn mức nghiệp vụ cần. Khi ứng dụng có lỗ hổng thực thi lệnh, đọc/ghi file hoặc tải mã độc, kẻ tấn công có thể tận dụng chính quyền của process đó để làm thêm nhiều việc.

Một ví dụ rủi ro:

- Web API chỉ cần đọc mã nguồn, mở TCP port 8080 và ghi file tạm.
- Image không khai báo `USER` nên process chạy dưới UID 0.
- API bị khai thác một lỗ hổng ghi file, trong khi container có một bind mount cho phép ghi vào thư mục host.
- Kẻ tấn công có thể sửa những file mà UID/capabilities và cơ chế mount hiện tại cho phép, thay vì chỉ những file thực sự cần cho API.

**Nguyên tắc least privilege:** chọn một UID/GID không phải root cho tiến trình ứng dụng và cấp quyền chỉ trên tài nguyên cần thiết. Không nên dùng quyền root cho việc nghe port, đọc config, gửi HTTP request, chạy worker hay xử lý dữ liệu thông thường nếu không thật sự cần.

```mermaid
flowchart LR
    D["Docker image / Dockerfile"] --> U["USER 10001:10001"]
    U --> P["Ứng dụng chạy non-root"]
    P --> A["Đọc code / config được phép"]
    P --> T["Ghi vùng dữ liệu được cấp quyền"]
    P -. "Không có quyền ghi mặc định" .-> S["Các file/hệ thống ngoài phạm vi cấp quyền"]
    K["Các lớp phòng vệ khác"] --> P
    K --> C["Capabilities / seccomp / MAC / read-only / network"]
```

Điểm cần nhớ: **chạy non-root giảm tác động khi ứng dụng bị xâm nhập, nhưng không tự làm container an toàn hoàn toàn**. Nếu người dùng non-root vẫn có quyền truy cập Docker socket, secret nhạy cảm hoặc thư mục host quan trọng, nguy cơ vẫn cao. Tương tự, lỗ hổng kernel hoặc cấu hình `--privileged` có thể phá vỡ giả định cô lập.

**Mục tiêu bài học:** hiểu UID/GID, ý nghĩa `USER` trong Dockerfile và `user` trong Compose; tạo một web service thật sự chạy UID 10001; kiểm chứng bằng `id` và `docker inspect`; cấu hình filesystem chỉ đọc và volume; xử lý lỗi permission; phân biệt non-root runtime với rootless Docker, user namespace và các lớp hardening khác.

## 2. Root trong container, root trên host và Docker daemon: ba đối tượng khác nhau

Không phải mọi chỗ xuất hiện chữ “root” trong Docker đều chỉ cùng một thành phần.

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **User của tiến trình trong container** | Ứng dụng hiện chạy với UID/GID nào? | `USER 10001:10001` |
| **Docker daemon** | Docker Engine được chạy bởi user/quyền nào trên host Linux? | Rootful daemon hoặc rootless daemon |
| **User namespace mapping** | UID bên trong container được ánh xạ tới UID nào ở phía host? | User namespace remapping |
| **Người có quyền điều khiển Docker Engine** | Ai có thể yêu cầu tạo container, gắn mount, thay user, quản lý image? | Người có quyền truy cập Docker API/socket |

### 2.1. UID 0 trong container không tự có toàn quyền host, nhưng vẫn nguy hiểm

Container thường có namespace, danh sách Linux capabilities hạn chế, seccomp profile và các cơ chế bảo vệ khác. Vì vậy nói “root trong container chắc chắn có toàn quyền root trên host” là **quá đơn giản và không chính xác trong mọi cấu hình**.

Tuy nhiên, trên Docker Engine Linux chạy rootful, nếu không dùng user namespace remapping thì UID 0 của container có thể tương ứng UID 0 khi thực hiện một số thao tác liên quan tới file host được bind mount. Quyền thực còn phụ thuộc filesystem, mount options, capabilities, LSM và chính sách kernel.

Những cấu hình như `--privileged`, cấp thêm capabilities nguy hiểm, gắn các thiết bị host hoặc mount Docker socket có thể mở rộng rủi ro đáng kể. **Không được dùng việc “đã ở trong container” làm lý do để bỏ least privilege.**

### 2.2. Non-root application không đồng nghĩa rootless Docker

- **Non-root application:** process ứng dụng bên trong container chạy UID khác 0. Đây là trọng tâm của bài.
- **Rootless Docker:** Docker daemon và containers được vận hành trong cơ chế rootless, giảm đặc quyền daemon trên host theo khả năng nền tảng.
- **User namespace remapping:** cơ chế ánh xạ UID/GID bên trong container sang UID/GID khác trên host để giảm tác động từ user namespace.

Ba cơ chế có thể **bổ trợ** nhau nhưng không thay thế lẫn nhau. Một rootless Docker daemon vẫn có thể chạy process UID 0 **bên trong user namespace container**; ngược lại, một container chạy UID 10001 vẫn có thể được tạo bởi rootful daemon.

### 2.3. Kiểm tra user thực tế, không chỉ xem tên image

```bash
# Docker context và Engine hiện tại.
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'

# Ví dụ đọc user mặc định của image đã tồn tại cục bộ.
docker image inspect TEN_IMAGE \
  --format 'ImageUser={{.Config.User}}'

# Ví dụ đọc user cấu hình khi container đã được tạo.
docker inspect TEN_CONTAINER \
  --format 'ContainerUser={{.Config.User}}'
```

Các chuỗi `TEN_IMAGE`/`TEN_CONTAINER` là placeholder. `.Config.User` rỗng thường có nghĩa image/container không chỉ định user và process chính mặc định chạy với UID 0 trong kiểu container Linux thông thường. Nhưng **inspect chỉ cho biết cấu hình**, còn `id` hoặc `/proc/1/status` giúp xem định danh thực của process.

## 3. Linux UID/GID và quyền file bên trong container

Trong Linux, kernel dùng **UID** và **GID** để quyết định nhiều quyền truy cập filesystem và process. Tên như `app` hay `www-data` chủ yếu được ánh xạ qua `/etc/passwd`/`/etc/group` hoặc hệ thống định danh liên quan; **chính UID/GID là yếu tố quan trọng khi xét quyền file**.

Ví dụ:

```text
drwxr-xr-x  app(10001):app(10001)  /app
-rw-r--r--  app(10001):app(10001)  /app/server.py
drwx------  root(0):root(0)        /private
```

Một process UID 10001 thường có thể đọc `/app/server.py` nhưng không thể đọc `/private` nếu không có quyền/ACL hoặc cơ chế đặc biệt cho phép.

### 3.1. Owner, group, mode và ACL đều có ý nghĩa

Quyền truy cập bị ảnh hưởng bởi:

- Owner UID và owner GID.
- Mode bits `rwx` cho owner, group và others.
- Supplementary groups của process.
- ACL, filesystem backend, mount read-only/noexec/nosuid và các chính sách MAC.
- User namespace mapping khi tương tác với dữ liệu từ host.

Đừng nghĩ việc đổi user thành `app` sẽ tự làm ứng dụng có quyền ghi thư mục `/var/log`, `/etc` hoặc thư mục dữ liệu đã có owner là root. **Quyền phải được thiết kế trước**, không sửa bằng cách mở toàn bộ file thành world-writable.

### 3.2. UID/GID cố định giúp cấu hình có thể dự đoán

Một user có UID/GID rõ ràng như `10001:10001` giúp dễ viết `USER`, `COPY --chown`, `user:` trong Compose và khai báo quyền trên filesystem.

Tuy nhiên **UID cố định không tự khớp quyền với mọi host**. Ví dụ thư mục bind mount trên Linux có owner UID 1000 và mode 0700; process UID 10001 sẽ không thể ghi chỉ vì Dockerfile đã chọn một số UID đẹp. Cần thỏa thuận ownership/ACL hoặc cơ chế id-mapped mount được hỗ trợ.

### 3.3. Không tồn tại user name vẫn có thể chạy bằng numeric UID

Docker hỗ trợ user dưới dạng số:

```bash
# Ví dụ chạy một lệnh ít đặc quyền, chỉ dùng trên môi trường được phép.
docker run --rm --user 10001:10001 alpine:3.20 id
```

Lệnh có thể cho thấy UID/GID dạng số ngay cả khi `/etc/passwd` của image không có tên tương ứng. Điều này đủ cho nhiều binary, nhưng **một số phần mềm cần user name, HOME, thư mục home hoặc hệ thống tra cứu danh tính**; nếu gặp lỗi, phải xử lý rõ ràng thay vì chuyển toàn bộ ứng dụng về root.

## 4. Cơ chế chọn user: Dockerfile `USER`, Docker run `--user`, Compose `user`

### 4.1. `USER` trong Dockerfile

```dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app

USER 10001:10001
CMD ["id"]
```

`USER` đặt user mặc định cho các lệnh `RUN` tiếp theo trong cùng build stage và cho process khi container chạy từ image, trừ khi runtime override.

Vì lệnh `RUN adduser` cần quyền quản trị filesystem trong quá trình build, ta thực hiện **trước** `USER`. Điều này không mâu thuẫn mục tiêu: **image build có thể cần một số bước root, nhưng tiến trình ứng dụng runtime không cần root**.

### 4.2. `--user` lúc chạy container

```bash
# Ghi đè image user cho container cụ thể.
docker run --rm --user 10001:10001 alpine:3.20 id
```

`--user`/`-u` có thể ghi đè `USER` được lưu trong image. Điều đó hữu ích khi kiểm thử hoặc tích hợp với hạ tầng có chính sách UID riêng, nhưng **chạy với UID bất kỳ chưa chắc ứng dụng vẫn hoạt động** nếu filesystem, HOME hoặc runtime libraries chỉ phù hợp với user cố định.

### 4.3. `user` trong Docker Compose

```yaml
services:
  api:
    image: example/api:1
    user: "10001:10001"
```

Trường `user` chọn user chạy **process của service container** và ghi đè user mặc định từ image. Viết số trong dấu nháy để tránh khác biệt diễn giải YAML.

Với image đã khai báo `USER 10001:10001`, Compose **không bắt buộc** thêm `user`. Nhưng service-level user có thể làm ý định triển khai rõ ràng hơn khi tổ chức quản lý các image từ nhiều nguồn.

Thứ tự ưu tiên thực hành:

```text
Dockerfile USER: user mặc định trong image
        |
        +-- docker run --user / -u (nếu có): ghi đè lúc tạo container
        |
        +-- Compose services.<service>.user (nếu có): ghi đè lúc tạo container
```

Chúng không làm Docker daemon chuyển từ rootful sang rootless. Và người có quyền điều khiển daemon vẫn có thể tạo container khác với user/capabilities/mount khác, vì vậy cần **bảo vệ Docker API và quyền operator**.

### 4.4. Kiểm tra cả image và container

```bash
docker image inspect TEN_IMAGE --format '{{.Config.User}}'
docker inspect TEN_CONTAINER --format '{{.Config.User}}'
docker exec TEN_CONTAINER id
```

Kết hợp ba kết quả để biết default image, cấu hình container và identity của process được tạo qua `exec`. Lưu ý `docker exec` có thể dùng user override riêng; để kiểm tra PID 1 thật cần xem `/proc/1/status` hoặc công cụ process phù hợp.

## 5. Dockerfile non-root chuẩn: đặt quyền trước khi chuyển USER

Một Dockerfile dễ bảo trì thường tuân theo các bước:

1. Chọn base image được quản lý và cập nhật.
2. Cài gói/cấu hình cần quyền root ở **build time**, không cần giữ root ở runtime.
3. Tạo user/group cho ứng dụng hoặc chọn UID/GID số.
4. Tạo đúng các thư mục application và dữ liệu cần thiết; điều chỉnh owner/mode với phạm vi nhỏ nhất.
5. `COPY --chown` code/asset thuộc user phù hợp nếu cần.
6. Đặt `USER` **trước lệnh CMD/ENTRYPOINT** để process chạy non-root.
7. Chạy server trên port không đòi đặc quyền và chỉ ghi vào các đường dẫn được cấp phép.

Ví dụ thiết kế:

```dockerfile
FROM python:3.13-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV HOME=/tmp

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app \
 && mkdir -p /app \
 && chown 10001:10001 /app

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
EXPOSE 8080
CMD ["python", "-u", "/app/app.py"]
```

Ở đây:

- `addgroup`/`adduser` có cú pháp của Alpine/BusyBox vì image nền là `python:3.13-alpine`. Với Debian/Ubuntu, lệnh tạo user có thể khác.
- `COPY --chown` đặt owner khi copy vào image; tránh cần `chown -R` toàn bộ filesystem với layer lớn.
- `ENV HOME=/tmp` giúp một số thư viện có đường dẫn home có thể ghi khi `/tmp` được cấp quyền phù hợp.
- `PYTHONDONTWRITEBYTECODE=1` giảm nhu cầu ghi file bytecode Python vào thư mục code khi filesystem bị làm read-only.
- `USER 10001:10001` là lựa chọn runtime; `EXPOSE 8080` chỉ là metadata, không tự mở host port.
- `CMD` dạng exec giúp process Python là tiến trình chính, nhận signal thuận tiện hơn so với giữ shell trung gian.

**Không có một UID 10001 “được bảo đảm an toàn” trong mọi môi trường.** Đây là ví dụ về UID không phải root; tổ chức có thể dùng dải UID, policy hoặc runtime mapping riêng.

### 5.1. Không cần `chmod 777` để ứng dụng chạy được

Ví dụ một thư mục cache thật sự cần ghi:

```dockerfile
RUN mkdir -p /var/cache/myapp \
 && chown 10001:10001 /var/cache/myapp \
 && chmod 0700 /var/cache/myapp
```

Chỉ áp dụng đoạn này khi đường dẫn đó thực sự cần thiết và sau khi user đã được tạo. Cấp đúng owner/permission giúp một tiến trình khác trong container không tự có quyền đọc/ghi cache.

**Tránh**:

```dockerfile
# Không nên dùng như cách chữa lỗi permission tổng quát:
# RUN chmod -R 777 /app /var /etc
```

Quyền world-writable mở rộng bề mặt tác động nếu tiến trình bị khai thác. Tương tự, không `chown -R` cả mount dữ liệu production mỗi lần container start chỉ để tránh thiết kế ownership rõ ràng.

### 5.2. Multi-stage build và runtime non-root

Trong một Dockerfile nhiều stage, mỗi stage có phạm vi `FROM`/`USER` riêng. User được cấu hình cho build stage **không tự áp dụng** sang final stage sau một lệnh `FROM` mới:

```dockerfile
FROM golang:1.26-alpine AS build
WORKDIR /src
# Build source ở stage này (minh họa).
# RUN go build -o /out/server ./cmd/server

FROM alpine:3.20
RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app
# COPY --from=build /out/server /usr/local/bin/server
USER 10001:10001
# ENTRYPOINT ["/usr/local/bin/server"]
```

Đây là ví dụ cấu trúc, không thể build thành ứng dụng hoàn chỉnh vì các lệnh build/copy đã được comment. Bài học là **phải xác nhận user của final image**, không suy từ những stage trung gian.

Với distroless hoặc `scratch`, có thể không có shell hay lệnh `id` và có thể không có bản ghi `/etc/passwd`. Numeric `USER` vẫn có thể dùng, nhưng cần đảm bảo binary, quyền file, chứng chỉ CA, thư mục tạm và các yêu cầu runtime phù hợp.

## 6. Lab tự chứa: HTTP server chạy UID 10001, filesystem chỉ đọc

Ta sẽ xây một Python HTTP server nhỏ, đóng gói vào image có `USER 10001:10001` và chạy bằng Compose. Bài thực hành dùng toàn bộ thư viện chuẩn Python, không cần database hoặc package bên thứ ba.

Các kiểm chứng cần đạt:

1. Docker image lưu user mặc định `10001:10001`.
2. Process Python của service chạy với UID/GID 10001 chứ không phải root.
3. HTTP server lắng nghe **container port 8080**, host truy cập qua `127.0.0.1:8088`.
4. Ghi vào `/app` thất bại khi bật `read_only: true`.
5. `/tmp` vẫn ghi được vì cấu hình **tmpfs** dành riêng cho dữ liệu tạm.
6. Capabilities không cần thiết được loại bỏ và `no-new-privileges` được cấu hình như các lớp phòng vệ bổ sung.

**Điều kiện:** có Docker Engine, plugin `docker compose`, quyền pull `python:3.13-alpine` nếu chưa có ở local. Sử dụng Docker context/lab riêng; không thao tác trên container hoặc volume production. Các lệnh dưới đây chủ yếu dành cho Linux/macOS POSIX shell; trên Windows PowerShell có cú pháp quoting/command substitution khác.

### 6.1. Tạo ba file mẫu

```text
nonroot-lab/
├── Dockerfile
├── app.py
└── compose.yaml
```

Không cần thêm `requirements.txt` vì ứng dụng chỉ dùng Python standard library.

### 6.2. File `app.py`

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            status, message = 200, "healthy\n"
        elif self.path == "/":
            status = 200
            message = (
                f"hello from uid={os.geteuid()} "
                f"gid={os.getegid()}\n"
            )
        else:
            status, message = 404, "not found\n"

        payload = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


print(
    f"Starting server with euid={os.geteuid()}, "
    f"egid={os.getegid()}",
    flush=True,
)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Endpoint `/` hiển thị UID/GID **chỉ để học và quan sát**. Với ứng dụng thật, tránh lộ thông tin nội bộ không cần thiết qua endpoint công cộng. `/health` dùng để kiểm tra HTTP server có hoạt động, chưa phải readiness probe phức tạp cho hệ thống có dependency.

Server bind `0.0.0.0` **bên trong container** để nhận traffic qua interface Docker; Compose sẽ giới hạn host port ở loopback `127.0.0.1`.

### 6.3. File `Dockerfile`

```dockerfile
FROM python:3.13-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV HOME=/tmp

RUN addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app app \
 && mkdir -p /app \
 && chown 10001:10001 /app

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
EXPOSE 8080
CMD ["python", "-u", "/app/app.py"]
```

Các điểm cần soi:

- Build-time `RUN` tạo user/group và cấu trúc thư mục trước khi chuyển USER.
- Source `app.py` được copy với owner 10001, không cần quyền ghi lúc runtime để chạy Python.
- Image mặc định chạy process với UID/GID 10001.
- Port ứng dụng `8080` không cần dùng root để bind trong mô hình Linux container thông thường.
- Các biến `PYTHONDONTWRITEBYTECODE` và `HOME` giúp ứng dụng phù hợp với filesystem chỉ đọc/tạm trong lab.

Tag `python:3.13-alpine` dùng để dễ tái hiện bài học. Với production, pin image digest được kiểm duyệt và cập nhật có kiểm soát; không coi một tag thay đổi theo thời gian là bằng chứng build tái lập hoàn toàn.

### 6.4. File `compose.yaml`

```yaml
name: nonroot-lab

services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: nonroot-lab-web:local
    ports:
      - "127.0.0.1:8088:8080"
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2).close()"
      interval: 5s
      timeout: 3s
      start_period: 5s
      retries: 3
    restart: "no"
```

Ở đây **không cần `user:`** vì image đã chứa `USER 10001:10001`; thêm `user: "10001:10001"` sẽ là một cách khai báo lại cùng ý định ở deployment. Không dùng `privileged: true` hoặc mount Docker socket.

| Khai báo | Lý do | Giới hạn cần nhớ |
|---|---|---|
| `build` | Tạo image từ Dockerfile của lab | Build vẫn cần quyền ghi trong quá trình tạo layer |
| `ports` | Chỉ publish HTTP lên loopback host | Không thay authentication khi dùng trong môi trường thật |
| `read_only: true` | Root filesystem của container không được ghi như bình thường | Không tự khóa named volume/bind mount riêng |
| `tmpfs: ["/tmp"]` | Cung cấp vùng ghi tạm trong memory/mount riêng | Dữ liệu mất khi container dừng/xóa; cần quản lý kích thước |
| `cap_drop: [ALL]` | Bỏ Linux capabilities được Docker cấp mặc định | Không loại bỏ toàn bộ rủi ro, và một số workload thật có thể cần capability tối thiểu |
| `no-new-privileges:true` | Ngăn process tăng privilege qua các kiểu execve privilege gain được kernel hỗ trợ | Không thay user, quyền truy cập Docker daemon hay MAC policy |
| `healthcheck` | Kiểm tra chính process HTTP bên trong container | Không đồng nghĩa app nghiệp vụ phức tạp hoàn toàn healthy |
| `restart: "no"` | Không tự restart lab nếu process kết thúc | Với production cần policy theo loại service |

**Lưu ý:** `read_only` áp dụng cho writable layer của root filesystem container; volume và tmpfs được mount riêng có quyền ghi theo cấu hình riêng. Do đó `read_only: true` không có nghĩa mọi đường dẫn trong container đều phải read-only.

### 6.5. Kiểm tra Docker context và Compose config

Từ thư mục `nonroot-lab`:

```bash
docker context show
docker compose version
docker compose config
docker compose config --services
```

Kiểm tra project `nonroot-lab` và host port `8088` chưa được ứng dụng khác sử dụng. Nếu đang có cùng tên project/container/image của người khác, hãy chọn tên lab riêng; **không xóa tài nguyên có sẵn chỉ để giải phóng tên**.

### 6.6. Build, chạy và kiểm tra HTTP

```bash
docker compose build
docker compose up -d
docker compose ps -a
docker compose logs --tail=30 web

# Với Docker Engine cục bộ hoặc Docker Desktop trên máy đang dùng:
curl http://127.0.0.1:8088/
curl http://127.0.0.1:8088/health
```

Kết quả mong đợi:

```text
hello from uid=10001 gid=10001
healthy
```

Trạng thái health có thể xuất hiện là `starting` ngay sau `up` vì probe cần thời gian chạy; sau đó thành `healthy` nếu endpoint đáp ứng. HTTP success chứng minh server trả lời; **không tự chứng minh các lớp hardening đã được áp dụng**, vì vậy cần đọc image/container metadata ở bước tiếp theo.

Nếu Docker CLI dùng **remote Docker context**, `127.0.0.1:8088` trên laptop không tự trỏ đến host port của server remote. Phải kiểm tra ở máy chạy Engine hoặc qua endpoint/tunnel được phép.

### 6.7. Kiểm tra danh tính UID/GID của process

```bash
docker image inspect nonroot-lab-web:local \
  --format 'ImageUser={{.Config.User}}'

docker compose exec -T web id

docker compose exec -T web python -c \
  'import os; print("euid=", os.geteuid(), "egid=", os.getegid())'

docker compose exec -T web sh -c \
  'grep -E "^(Uid|Gid|CapEff|NoNewPrivs):" /proc/1/status'
```

Giá trị `uid=10001`/`gid=10001` là kết quả mong đợi. `/proc/1/status` giúp đọc thông tin của **process PID 1** trong container; các dòng `Uid`, `Gid`, `CapEff`, `NoNewPrivs` phản ánh trạng thái kernel của process theo khả năng môi trường.

Việc `CapEff` không có capability hiệu lực trong lab minh họa chính sách drop capabilities. Nhưng **không nên dùng một dòng proc status làm kiểm toán bảo mật hoàn chỉnh**, vì privilege còn phụ thuộc mount, seccomp, LSM, user namespace và quyền Docker API.

### 6.8. Đọc cấu hình runtime bằng `docker inspect`

```bash
# POSIX shell; PowerShell có thể lấy ID trước rồi inspect.
docker inspect "$(docker compose ps -q web)" \
  --format 'User={{.Config.User}} ReadOnly={{.HostConfig.ReadonlyRootfs}}'

docker inspect "$(docker compose ps -q web)" \
  --format 'CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}'

docker inspect "$(docker compose ps -q web)" \
  --format '{{json .Mounts}}'
```

Kỳ vọng: `User=10001:10001`, `ReadOnly=true`, có `ALL` trong danh sách capabilities bị drop và có tùy chọn `no-new-privileges` theo Docker Engine/runtime. Nếu field inspect khác định dạng hoặc bị thiếu, đối chiếu `docker compose config`, `docker info` và phiên bản Engine thay vì tự suy từ bảng tham chiếu.

### 6.9. Thử ghi file đúng và sai chỗ

Vùng tạm được phép ghi:

```bash
docker compose exec -T web sh -c \
  'printf "tmp-ok\n" > /tmp/nonroot-check && cat /tmp/nonroot-check'
```

Output kỳ vọng:

```text
tmp-ok
```

Thử ghi vào filesystem image bị khóa:

```bash
# Thất bại là đúng yêu cầu của bài.
docker compose exec -T web sh -c \
  'touch /app/should-fail'
```

Lệnh thứ hai dự kiến báo `Read-only file system` hoặc `Permission denied` và trả mã thoát khác 0. Đừng “sửa” bằng cách bỏ `USER` hoặc bật `privileged`. Phân biệt nguyên nhân **filesystem read-only** với nguyên nhân **UID/GID không được quyền ghi** bằng cách đọc mount mode và owner thực.

### 6.10. Dọn đúng project

```bash
docker compose ps -a
docker compose down
```

`down` dừng/xóa container và project network theo quy tắc Compose, **không xóa ba file lab trên host** và không mặc định xóa image đã build. Không cần dùng `docker system prune`, `docker volume prune` hoặc lệnh xóa hàng loạt khác.

## 7. File và thư mục: sửa permission tại thời điểm build hay runtime?

Quyết định dựa trên **nguồn gốc của dữ liệu**:

| Dữ liệu nằm ở đâu? | Nơi cấu hình quyền phù hợp | Điều cần tránh |
|---|---|---|
| Code/asset được `COPY` vào image | `COPY --chown`, `RUN install`/`chown` trong Dockerfile | `chmod 777` toàn bộ image hoặc chuyển lại root lúc runtime |
| Cache/temp ephemeral | Tạo thư mục và cấp ownership hoặc dùng `tmpfs` | Giữ dữ liệu tạm quan trọng mà không có giới hạn/lifecycle |
| Named volume được Docker tạo mới | Thiết kế volume path, entrypoint provisioning có kiểm soát | Giả định mọi volume luôn sẵn writable cho UID cố định |
| Named volume đã có dữ liệu | Migration/maintenance job được phê duyệt; backup trước | Tự `chown -R` database state khi app start |
| Bind mount từ Linux host | Owner UID/GID/ACL của host, mount mode, user namespace mapping | Chạy `chmod -R 777` trên cây thư mục host |
| Docker Desktop file sharing | Quyền OS host, VM mapping và chính sách chia sẻ | Suy luận mọi UID/GID hoạt động giống Linux native |
| Secret/config mount | Quyền đọc tối thiểu theo cơ chế secret/config đang dùng | Đưa secret vào image hoặc in ra log |

### 7.1. Tại sao `COPY --chown` chưa đủ cho một bind mount?

Ví dụ image có `/app/data` với owner 10001. Khi runtime dùng:

```yaml
services:
  worker:
    image: example/worker:1
    user: "10001:10001"
    volumes:
      - type: bind
        source: ./data
        target: /app/data
```

thì bind mount **che nội dung và metadata đường dẫn `/app/data` bên trong image** bằng nội dung và ownership của thư mục source trên host theo cách runtime/backend gắn mount. Quyền đã thiết lập bằng `COPY --chown` hoặc `RUN chown` trong image **không tự sửa quyền host source**.

Với Linux native, cần xem:

```bash
# Chỉ đọc để kiểm tra file source ở thư mục lab trên Linux host.
ls -ldn ./data

# Đọc từ container đang chạy có mount phù hợp:
docker compose exec -T worker id
docker compose exec -T worker ls -ldn /app/data
```

Ví dụ trong bảng là snippet, không phải một service có thể chạy nguyên văn vì image `example/worker:1` chưa được cung cấp. Lệnh `exec` chỉ chạy sau khi có container thực tương ứng. Nếu chủ sở hữu và mode không phù hợp, hãy dùng ACL hoặc quyền group/owner đúng với hệ thống, không mở world-writable.

### 7.2. Named volume và cơ chế copy-up ban đầu

Khi gắn một **named volume rỗng** vào đường dẫn image đã có dữ liệu, Docker với driver/cấu hình thông thường có thể **copy nội dung ban đầu** từ image sang volume, trừ khi tắt copy-up (ví dụ tùy chọn volume `nocopy` khi được hỗ trợ).

Tuy nhiên một volume **đã tồn tại** không tự nhận lại quyền mới chỉ vì bạn đổi `USER`, `COPY --chown` hoặc owner của thư mục trong image. Bởi vậy không được lấy việc “volume mới trên laptop chạy được” làm bằng chứng “volume production cũ sẽ ghi được”.

Để kiểm chứng quyền, kiểm tra trực tiếp:

```bash
docker volume inspect TEN_VOLUME
docker inspect TEN_CONTAINER --format '{{json .Mounts}}'
docker exec TEN_CONTAINER id
docker exec TEN_CONTAINER ls -ldn /duong-dan-du-lieu
```

Thay các placeholder bằng resource thực và không dùng `docker exec` trên container đã dừng.

### 7.3. Lab phụ: chuẩn bị một named volume riêng cho UID 10001

Nếu muốn hiểu rõ ownership mà không chạm dữ liệu thật, có thể tạo một volume hoàn toàn mới:

```bash
# Chỉ dùng nếu tên nonroot-perm-lab chưa thuộc người khác.
docker volume create nonroot-perm-lab

# Maintenance container cấp quyền cho đúng thư mục root của volume lab.
docker run --rm \
  --mount type=volume,source=nonroot-perm-lab,target=/data \
  alpine:3.20 \
  sh -c 'chown 10001:10001 /data && chmod 0700 /data'

# Runtime container không root ghi được vì ownership đã phù hợp.
docker run --rm --user 10001:10001 \
  --mount type=volume,source=nonroot-perm-lab,target=/data \
  alpine:3.20 \
  sh -c 'printf "uid10001-ok\n" > /data/check.txt && cat /data/check.txt'
```

Output kỳ vọng:

```text
uid10001-ok
```

Container dùng để **provision volume lab** ở bước đầu chạy với user mặc định của image Alpine (thường là root), trong khi **runtime workload** ở bước hai luôn `--user 10001:10001`. Đây là mô hình hợp lý khi cần tách provisioning/migration đặc quyền khỏi tiến trình phục vụ ứng dụng.

Với **volume production đã có dữ liệu**, không sao chép bừa lệnh `chown`/`chmod` vào cây thư mục nhạy cảm; cần biết backend, snapshot/backup, chính sách ownership, ACL và tác động tới database.

Dọn đúng volume lab sau khi các container dùng nó đã dừng/xóa:

```bash
docker volume inspect nonroot-perm-lab

# Chỉ khi xác nhận volume thuộc lab và không cần dữ liệu:
# docker volume rm nonroot-perm-lab
```

### 7.4. Không phải mọi lỗi “Permission denied” đều do UID

Quyền ghi còn có thể bị ngăn bởi:

- Mount đã được khai báo `read_only: true` hoặc `:ro`.
- Container đang dùng `read_only: true` cho root filesystem.
- Filesystem hết chỗ trống/inodes hoặc bị chuyển thành read-only sau lỗi I/O.
- SELinux/AppArmor hoặc chính sách sandbox khác.
- Mount backend/NFS root-squash, file sharing của Docker Desktop hoặc user namespace mappings.
- Thư mục cha thiếu quyền search/execute, ACL không phù hợp.

Đổi UID mà không kiểm tra những nguyên nhân này có thể làm mất thời gian và tạo rủi ro bảo mật không cần thiết.

## 8. Chạy non-root và vấn đề cổng mạng đặc quyền

Một lý do phổ biến khiến nhiều Dockerfile giữ root là ứng dụng muốn nghe HTTP cổng 80 hoặc HTTPS cổng 443. Trên Linux truyền thống, bind TCP/UDP port thấp hơn ngưỡng đặc quyền thường liên quan tới quyền hoặc capability `CAP_NET_BIND_SERVICE`.

Tuy nhiên, **không nên khẳng định mọi non-root container đều không thể bind port 80**. Linux có tham số như `net.ipv4.ip_unprivileged_port_start`; Docker Engine/runtime có thể cấu hình ngưỡng cổng không đặc quyền bên trong network namespace container. Điều kiện thực tế còn phụ thuộc capability và security policy.

Giải pháp đơn giản, dễ dự đoán là cho ứng dụng nghe **cổng nội bộ cao** và map ra host port phù hợp:

```yaml
services:
  web:
    image: example/web:1
    user: "10001:10001"
    ports:
      - "127.0.0.1:8088:8080"
```

Ở đây:

- Process non-root nghe **container port 8080**.
- Docker Engine/port forwarding xử lý việc publish sang **host port 8088**.
- Một reverse proxy hoặc ingress riêng có thể nhận HTTP/HTTPS tại 80/443 và chuyển tiếp vào service nội bộ.

Khi bắt buộc process bên trong container nghe cổng thấp, hãy đánh giá chính sách network/capability phù hợp, tránh chuyển cả process sang root chỉ để bind một cổng. Đừng cấp `--privileged` hoặc hàng loạt capabilities chỉ vì không hiểu một lỗi bind permission.

**Lưu ý:** trên rootless Docker, việc publish **host port thấp** còn có giới hạn riêng ở phía daemon/rootless networking. Việc application dùng UID non-root và việc host mở port đặc quyền là hai lớp tách biệt, cần kiểm tra cả hai.

## 9. User namespace mapping và Docker rootless không thay thế `USER`

### 9.1. Một sơ đồ về danh tính

```mermaid
flowchart TB
    subgraph A["Non-root app trong rootful Docker Engine"]
      A1["Ứng dụng UID 10001 trong container"] --> A2["Quyền kernel/file theo namespace và mount"]
      A3["Rootful Docker daemon trên host"] --> A4["Quyền quản lý Docker API"]
    end
    subgraph B["Rootless Docker / user namespaces"]
      B1["UID trong container"] --> B2["Ánh xạ UID/GID phía host"]
      B3["Daemon chạy không phải root theo rootless mode"] --> B4["Phạm vi đặc quyền host bị hạn chế hơn"]
    end
```

Trong mô hình rootful Docker thông thường, nếu container chạy UID 10001, tác động của tiến trình lên file host được bind mount liên quan tới UID/GID, namespace, permissions và policy. Với **user namespace remapping**, UID 10001 trong container có thể được ánh xạ sang một UID khác phía host; vì vậy cách chỉnh owner bind mount phải dựa trên mapping **thực**, không chỉ số nhìn thấy bên trong container.

**Rootless Docker** vận hành daemon và các container theo một mô hình giảm quyền host so với rootful daemon. Nhưng rootless mode không tự làm app process thành UID 10001. Bạn vẫn có thể thấy UID 0 trong container (được ánh xạ/giới hạn ở phía host theo user namespace), trong khi mục tiêu phòng vệ tại application layer là **không cấp root cho app nếu không cần**.

### 9.2. Khi nào nên cân nhắc nhiều lớp cùng lúc?

| Lớp bảo vệ | Câu hỏi nó giải quyết | Có thay thế `USER` non-root không? |
|---|---|---|
| `USER 10001:10001` | Ứng dụng có cần toàn quyền root trong container? | Đây là lớp cốt lõi của bài |
| Rootless daemon | Docker Engine cần những đặc quyền host nào? | **Không**; vẫn phải xét quyền ứng dụng |
| User namespace remapping | UID trong container tương ứng UID nào trên host? | **Không**; bổ trợ khi có rủi ro host file |
| `cap_drop` | Process còn những Linux capabilities nào? | **Không**; hạn chế quyền kernel đặc biệt |
| `no-new-privileges` | Process có thể tăng quyền qua exec hay không? | **Không**; không đổi user hiện tại |
| Read-only filesystem | App được phép thay đổi những vùng filesystem nào? | **Không**; cần xác định nơi được phép ghi |
| seccomp/AppArmor/SELinux | Syscall và hành vi được kernel/LSM cho phép ở mức nào? | **Không**; hỗ trợ phòng vệ nhiều lớp |
| Bảo vệ Docker socket/API | Ai có quyền yêu cầu Docker tạo container đặc quyền? | **Không**; đây là ranh giới quản trị trọng yếu |

Việc kết hợp các lớp nên theo threat model và khả năng tương thích, không phải chỉ thêm mọi option vào một file YAML rồi giả định ứng dụng chắc chắn an toàn.

### 9.3. Docker Desktop và hệ điều hành host

Trên Docker Desktop chạy Linux containers, ứng dụng chạy trong môi trường Linux/VM được Desktop quản lý. Quyền UID/GID trong container và quyền truy cập filesystem macOS/Windows được kết nối qua cơ chế chia sẻ file/ảo hóa tương ứng.

Vì vậy một bind mount có thể **hành xử khác** so với Linux native về UID/GID, ACL, ownership hiển thị hoặc latency. Khi gặp lỗi non-root không ghi được, cần xác định:

1. Docker context và Docker Engine thực đang ở đâu?
2. File source ở filesystem nào: Linux host, WSL2 filesystem, Windows NTFS hay macOS?
3. Đường dẫn bind mount có đang read-only hoặc bị cơ chế chia sẻ từ chối?
4. Process thật dùng UID/GID và supplementary groups nào?
5. Có SELinux/AppArmor hoặc user namespace mapping ảnh hưởng không?

Không tự động áp dụng `chown -R` từ một hướng dẫn Linux native lên cây dữ liệu Windows/macOS của người dùng.

## 10. Defense in depth: non-root phải đi cùng giới hạn đặc quyền

### 10.1. Loại bỏ Linux capabilities không dùng

Linux capabilities chia nhỏ một phần quyền đặc biệt vốn gắn với UID 0. Docker có thể cấp một tập capabilities mặc định cho container theo runtime và phiên bản Engine. Khi process web chỉ cần đọc file và mở HTTP trên cổng cao, thường không cần thêm capabilities.

```yaml
services:
  web:
    image: example/web:1
    user: "10001:10001"
    cap_drop:
      - ALL
```

Một số workload đặc thù thật sự cần capability nào đó; nếu đã chứng minh nhu cầu, cấp **tối thiểu** theo tài liệu và kiểm chứng. Không dùng `cap_add: [ALL]` hay `privileged: true` để chữa lỗi permission mà chưa xác định nguyên nhân.

### 10.2. Bật no-new-privileges khi phù hợp

```yaml
services:
  web:
    image: example/web:1
    security_opt:
      - no-new-privileges:true
```

Trên Linux, `no_new_privs` là một thuộc tính kernel hạn chế việc process thu được đặc quyền mới trong các kiểu thực thi chương trình, ví dụ qua setuid/file capabilities theo ngữ nghĩa được kernel hỗ trợ.

**Nó không tự drop những quyền đang có, không tự thay UID và không ngăn operator có quyền Docker API tạo container khác.** Một chương trình còn quyền đọc secret vẫn có thể đọc secret khi bật no-new-privileges.

### 10.3. Root filesystem chỉ đọc và vùng ghi có mục đích

```yaml
services:
  web:
    image: example/web:1
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp
```

Thiết kế:

- Image chứa code và runtime libraries, **không cần ghi** trong quá trình phục vụ.
- `/tmp` dành cho dữ liệu tạm, mất khi container dừng; cần kiểm soát dung lượng và nội dung.
- Với dữ liệu bền vững, mount volume ở đường dẫn rõ ràng và cấp quyền theo UID/GID cần thiết.
- Tránh ghi secrets, token hoặc dữ liệu cá nhân vào file tạm khi không có chính sách bảo vệ.

Một số ứng dụng còn cần `/run`, `/var/tmp` hoặc thư mục cache. **Đừng mở ghi cả filesystem chỉ để tránh cấu hình đường dẫn**; hãy kiểm tra yêu cầu từng thư viện và cấp đúng vùng ghi.

### 10.4. Giữ security profile và network controls

Ngoài non-root:

- Không tắt seccomp/LSM mặc định nếu không có lý do được đánh giá.
- Giới hạn mount host, thiết bị và Docker socket.
- Không publish cổng database/management ra mọi interface nếu không cần.
- Cấp quyền file/secret tối thiểu và có cơ chế xoay vòng credential.
- Kiểm soát outbound/egress theo threat model và môi trường chạy.
- Giới hạn memory, CPU, PIDs và xử lý signal để giảm tác động của lỗi/DoS.

Một web API chạy UID 10001 nhưng có quyền đọc một token cloud quản trị toàn tổ chức vẫn là mục tiêu có tác động rất lớn. **Ít đặc quyền ở OS layer phải đi cùng ít đặc quyền ở application/credential layer.**

### 10.5. Tại sao không nên mount Docker socket vào service?

`/var/run/docker.sock` hoặc Docker API endpoint cho phép điều khiển Docker Engine. Trên rootful daemon, quyền điều khiển Docker thường tương đương một khả năng quản trị host rất mạnh vì có thể yêu cầu tạo container, mount file host và thay đổi đặc quyền runtime.

Vì vậy:

- Không mount Docker socket vào web API, CI job hoặc container không đáng tin chỉ vì “cần xem container”.
- Không coi non-root process là an toàn nếu nó vẫn có quyền kết nối tới socket/API tương đương.
- Nếu bắt buộc có automation quản trị Docker, dùng kiến trúc phân quyền, service identity và kiểm soát thao tác riêng, không cấp toàn quyền daemon bừa bãi.

Ở rootless daemon, phạm vi quyền host có thể nhỏ hơn rootful daemon, nhưng quyền Docker API vẫn cho phép điều khiển rộng các containers/resources mà daemon quản lý; vẫn phải bảo vệ.

## 11. Các tình huống thực tế khi chuyển từ root sang non-root

### 11.1. Ứng dụng Node.js cần ghi cache/build artifacts

Trường hợp thường gặp: Dockerfile trước đây copy code vào `/app` rồi chạy `npm start` dưới root. Khi chuyển sang non-root, thư viện cố ghi file tại `/app/.cache` và nhận `EACCES`.

Hướng xử lý:

1. Xác định có cần tạo cache **tại runtime** hay có thể build asset sẵn vào image.
2. Nếu chỉ cần cache tạm, cấu hình cache directory sang vùng ghi có hạn mức như `/tmp/app-cache`.
3. Nếu cần dữ liệu bền, dùng một volume riêng với owner/mode đúng.
4. Nếu chỉ cần đọc mã nguồn, giữ `/app` read-only.

Không nên `chmod -R 777 /app` hoặc chuyển Dockerfile về `USER root` cho toàn bộ process.

### 11.2. Java cần ghi `/tmp` và tạo heap dump khi lỗi

Một ứng dụng Java có thể chạy non-root nhưng:

- Cần file tạm hoặc native library extraction.
- Cần nơi ghi heap dump khi OOM.
- Cần đường dẫn log/GC log theo JVM flags.

Thiết kế `tmpfs /tmp` cho dữ liệu tạm; nếu heap dump phải giữ để điều tra, gắn **volume riêng có quyền ghi** và kiểm soát dữ liệu nhạy cảm/retention. Không cố lưu heap dump trên filesystem read-only rồi khẳng định JVM không hỗ trợ non-root.

### 11.3. Python/PHP ứng dụng ghi vào thư mục source

Các framework có thể tạo compiled templates, caches, sessions, uploads. Chuyển sang non-root và root filesystem read-only sẽ khiến các đường dẫn mặc định gây lỗi.

Giải pháp là **phân loại dữ liệu**:

| Loại dữ liệu | Nơi phù hợp |
|---|---|
| Source/binary đã build | Image layer, chỉ đọc |
| Temporary files | Tmpfs hoặc thư mục tạm có giới hạn |
| File upload cần giữ | Named volume/object storage có quy trình backup |
| Session state | Backend phù hợp theo kiến trúc, không gắn với lifecycle container nếu cần HA |
| Application logs | Ưu tiên stdout/stderr và log collector, hạn chế file log local |
| TLS credentials/secret | Cơ chế cấp secret an toàn, quyền đọc tối thiểu |

### 11.4. Database images cần quyền ownership chính xác

Nhiều database images chính thức có entrypoint dùng root một phần thời gian để sửa quyền volume, rồi **hạ quyền** xuống user database trước khi chạy process chính. Một số image có thiết kế khác.

Không ép `user: "10001:10001"` vào image stateful chưa nghiên cứu entrypoint mà kỳ vọng volume initialization vẫn hoạt động. Cần:

- Xem tài liệu user/UID và cách init của image đang sử dụng.
- Kiểm tra owner/mode của data directory và cách volume được cấp phát.
- Xác định thời điểm migration/chown nào là bắt buộc và ai được phép thực hiện.
- Xác minh process database thật sự chạy non-root ở steady state, không chỉ nhìn user của shell entrypoint.
- Kiểm thử restart, restore backup và permission sau khi recreate container.

Nguyên tắc là **runtime ứng dụng ít đặc quyền**, không phải thêm một dòng `USER` mà bỏ qua lifecycle dữ liệu của sản phẩm.

## 12. Quan sát và xác minh chính sách non-root trong CI/CD

### 12.1. Ba lớp kiểm tra

| Lớp | Kiểm tra | Ví dụ |
|---|---|---|
| **Image** | Default user của final image | `docker image inspect ... .Config.User` |
| **Container** | User, read-only rootfs, mount, capabilities và security options | `docker inspect` |
| **Process thực** | Effective UID/GID, process chính, quyền file và khả năng hoạt động | `id`, `/proc/1/status`, smoke test |

Chỉ xem Dockerfile không đủ: Compose `user` hoặc `docker run --user` có thể override image default. Chỉ xem `docker inspect .Config.User` cũng chưa đủ nếu app có helper process thay UID/GID hoặc tự khởi chạy subprocess với quyền khác.

### 12.2. Bộ lệnh kiểm chứng dùng được trong lab

```bash
# Trong thư mục nonroot-lab có Compose file từ phần 6:
docker compose config
docker compose ps -a
docker image inspect nonroot-lab-web:local \
  --format 'User={{.Config.User}}'

docker compose exec -T web id
docker compose exec -T web sh -c \
  'grep -E "^(Uid|Gid|CapEff|NoNewPrivs):" /proc/1/status'

docker inspect "$(docker compose ps -q web)" \
  --format 'User={{.Config.User}} ReadOnly={{.HostConfig.ReadonlyRootfs}}'

docker compose logs --tail=50 web
```

Nếu image là distroless/`scratch` không có shell và lệnh `id`, đừng kết luận “không kiểm tra được nên không chạy non-root”. Có thể kiểm tra image metadata, process status qua công cụ được hạ tầng hỗ trợ hoặc dùng một image debug tách biệt đúng phạm vi quyền. **Không cần đưa shell và package manager vào final image chỉ vì muốn gõ `id` trong production.**

### 12.3. Gợi ý kiểm soát trong pipeline

Một policy phát hành có thể yêu cầu:

1. Final image khai báo UID non-root rõ ràng hoặc runtime manifest ép non-root có kiểm chứng.
2. Không dùng `privileged` hay mount Docker socket tùy tiện.
3. Có kiểm thử smoke test chạy đúng user runtime, không chỉ build thành công.
4. Các directory được ghi có chủ đích, root filesystem chỉ đọc nếu ứng dụng hỗ trợ.
5. Không có secret nhạy cảm trong image layers, logs hoặc build arguments.
6. Các thư viện/base image được kiểm tra và cập nhật lỗ hổng theo quy trình.
7. Việc deploy không override `USER` trở lại 0 do một cấu hình Compose hoặc pipeline khác.

Security scanning một mình **không chứng minh** process non-root chạy ổn; cần thử cả hành vi thực, mount permissions, kết nối mạng và đặc quyền còn lại.

## 13. Troubleshooting: lỗi khi chuyển sang user không phải root

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và xử lý |
|---|---|---|
| `Permission denied` khi mở file trong `/app` | Code/asset có mode/owner không đọc được | `id`, `ls -ln`, `COPY --chown`/mode phù hợp |
| `EACCES` khi ghi `/var/log/app.log` | Thư mục root-owned hoặc rootfs read-only | Ưu tiên stdout/stderr; cấp volume/path riêng nếu cần |
| `Read-only file system` khi tạo cache | Compose bật `read_only: true` | Chuyển cache sang tmpfs/volume được cấp phép |
| `/tmp` không ghi được | Không có tmpfs hoặc mount mode/permission không phù hợp | Kiểm tra `.Mounts`, filesystem và ownership |
| Container lỗi khi bind port 80 | Privileged port threshold/capability/policy | Ưu tiên container port 8080 + host publish; chỉ cấp capability tối thiểu khi thật sự cần |
| `USER app` báo unknown user | Chưa tạo account hoặc stage runtime không có account đó | Tạo user đúng image hoặc dùng numeric UID có kiểm chứng |
| `whoami` lỗi nhưng `id` vẫn có UID số | Numeric UID không có tên trong `/etc/passwd` | Cấp passwd entry khi ứng dụng cần, không mặc định chạy root |
| Build `RUN apk add` sau `USER` bị denied | Build steps đang chạy non-root | Cài package ở build time trước `USER`, không hạ quyền cho bước cần provisioning |
| Final image vẫn chạy root dù builder stage có USER | Multi-stage `FROM` mở stage mới | Đặt `USER` trên final stage |
| Dockerfile có `USER 10001` nhưng container chạy UID 0 | `--user 0`/Compose `user: root` override | Kiểm tra runtime manifest và `.Config.User` |
| Bind mount `./uploads` không ghi được | Host UID/GID/ACL/mapping không khớp | Kiểm tra quyền host và container; sửa owner/group/ACL đúng phạm vi |
| Docker Desktop bind mount khác Linux host | File-sharing/VM/user mapping khác | Đối chiếu host OS, Docker context, share permissions |
| Named volume mới ghi được nhưng volume cũ denied | Ownership dữ liệu cũ không đổi theo Dockerfile | Kiểm tra volume thực, backup và maintenance migration |
| `chown` trên mount báo Operation not permitted | Rootless/userns/NFS/root-squash/driver policy | Xác minh backend và mapping; không dùng `privileged` để bỏ qua |
| `cap_drop: [ALL]` làm một tính năng mất quyền | Ứng dụng thật cần capability đặc biệt | Xác định syscall/quyền cần, cấp tối thiểu có review |
| `no-new-privileges` làm helper setuid không hoạt động | Helper dựa vào privilege gain | Thiết kế helper không cần escalation hoặc tách maintenance job |
| Healthcheck luôn unhealthy | Probe cần ghi vào vị trí bị khóa, gọi sai port hoặc thiếu binary | Kiểm tra probe và runtime image; thiết kế probe nhẹ, không nâng quyền |
| Container chạy non-root nhưng bị truy cập Docker socket | Socket được mount và permission cho phép | Bỏ socket; bảo vệ Docker API và identity |
| Log báo lỗi mà process không thoát | Ứng dụng nuốt lỗi permission, tiếp tục unhealthy | Thêm readiness, logging có ngữ cảnh, fail fast cho config lỗi |
| Dữ liệu được ghi nhưng mất sau recreate | Ghi vào writable layer/tmpfs thay vì volume bền vững | Xác định lifecycle; dùng volume/object store khi cần |
| Process non-root vẫn nhìn thấy secret không cần thiết | Secret mount/env cấp quyền quá rộng | Thu hẹp secret distribution, scope và permission |

### 13.1. Quy trình xác minh lỗi theo tầng

```mermaid
flowchart TD
    A["Ứng dụng non-root báo lỗi"] --> B{"Runtime UID/GID đúng?"}
    B -->|"Không"| C["Kiểm tra Dockerfile USER / Compose user / --user"]
    B -->|"Có"| D{"Target path thuộc mount nào?"}
    D -->|"Image rootfs"| E["read_only? owner/mode? build COPY --chown?"]
    D -->|"Bind mount"| F["Host UID/GID/ACL, Desktop sharing, userns"]
    D -->|"Named volume"| G["Volume cũ, owner/mode, storage driver"]
    E --> H{"App thật sự cần ghi?"}
    F --> H
    G --> H
    H -->|"Không"| I["Bỏ hành vi ghi hoặc chuyển artifact sang build"]
    H -->|"Có"| J["Tạo vùng ghi tối thiểu, kiểm tra persistence"]
    J --> K["Giữ USER non-root; smoke test"]
```

Đừng xử lý tất cả lỗi bằng cách đổi `user: "0:0"` rồi dừng ở đó. Cách ấy có thể che sai lệch ownership hoặc volume mapping và làm mất lớp phòng vệ trong môi trường thật.

## 14. Tình huống triển khai thực tế: API non-root, dữ liệu có owner khác

Giả sử hệ thống có:

- Một API Python triển khai bằng Compose, chạy UID 10001.
- Thư mục mã nguồn đã được copy vào image, chỉ cần đọc.
- Named volume `orders_uploads` chứa file upload từ phiên bản cũ vốn chạy root.
- Ứng dụng mới cần ghi thêm file upload nhưng không thể ghi vào volume cũ.

Một phương án sửa đúng **không phải** đổi API trở lại UID 0. Quy trình an toàn:

1. **Khóa phạm vi và backup:** xác định Docker context, volume thật, service đang sử dụng, khả năng backup/rollback.
2. **Đo quyền thực:** đọc UID/GID process, mount path, owner/mode/ACL của thư mục upload trên volume, lỗi syscall cụ thể.
3. **Xác định định danh mục tiêu:** UID/GID runtime chính thức của API và nhóm nào được phép ghi.
4. **Lập kế hoạch migration:** dựa trên driver/storage và ứng dụng để sửa owner/ACL, có bảo toàn dữ liệu và thời gian downtime thích hợp.
5. **Thực hiện bằng maintenance job có kiểm soát:** tách thao tác provisioning đặc quyền khỏi process API runtime; không chown lặp mỗi lần start.
6. **Kiểm thử:** API UID 10001 đọc/ghi file thử đúng đường dẫn; đảm bảo không ghi được các thư mục không liên quan.
7. **Deploy:** xác minh image `USER`, Compose `user` (nếu có), mounts, read-only filesystem và healthcheck.
8. **Hậu kiểm:** đo tỷ lệ lỗi permission, file ownership mới tạo, backup/restore và các hoạt động đặc quyền còn lại.

Nếu volume đang được database hoặc dịch vụ khác sử dụng, phải tham khảo contract sản phẩm và việc ghi đồng thời trước khi chỉnh owner. **Chạy một lệnh `chown -R` không có backup trên volume production có thể gây downtime hoặc thay đổi quyền ngoài ý muốn.**

### 14.1. Vì sao giữ default USER trong image vẫn hữu ích?

Đặt `USER` ở final Dockerfile stage thể hiện **mặc định an toàn của image**. Khi image được chạy ngoài Compose, người vận hành không cần nhớ thêm `--user` mới tránh chạy root. Manifest deployment vẫn phải được kiểm tra vì có thể override.

Đây là nguyên tắc quan trọng trong bảo mật chuỗi cung ứng: image nên có default runtime ít đặc quyền, trong khi hạ tầng thực thi tiếp tục áp đặt policy về capabilities, filesystem, network và secret.

## 15. Checklist hardening trước khi đưa non-root container lên production

1. Xác định **quyền thấp nhất** để process làm việc; tránh giữ UID 0 theo mặc định.
2. Chọn UID/GID rõ ràng, có thể dự đoán và tương thích user namespace/runtime policy.
3. Tạo account và đặt ownership trong build stage **trước `USER`**, khi thực sự cần.
4. Đặt `USER` trong **final image stage**, không chỉ một builder stage.
5. Kiểm tra `--user`/Compose `user` không override về root.
6. Ưu tiên port nội bộ cao (như 8080) rồi publish/ingress theo thiết kế.
7. Tách source/binary (read-only) khỏi cache, temp và persistent data.
8. Cấp owner/mode hoặc ACL đúng đường dẫn; không dùng `chmod 777` tổng quát.
9. Xác minh quyền trên **bind mount và named volume đã tồn tại**, không chỉ trên image layer.
10. Cân nhắc root filesystem read-only, tmpfs có hạn mức và volume ghi riêng.
11. Drop capabilities không dùng, bật no-new-privileges khi tương thích.
12. Giữ seccomp/MAC policy và tránh `privileged`/thiết bị host/Docker socket.
13. Chỉ cấp secrets, network access và host mounts cần cho nghiệp vụ.
14. Đánh giá rootless Docker hoặc user namespace remapping để giảm rủi ro ở mức daemon/host.
15. Xác định khác biệt quyền file trên Linux native, Docker Desktop và remote Engine.
16. Kiểm thử smoke test, health/readiness, signal shutdown và khôi phục dữ liệu sau recreate.
17. Đo bằng `docker image inspect`, `docker inspect`, `id` và thử ghi đường dẫn được phép/bị chặn.
18. Giữ build/image scanning, pin base image, cập nhật lỗ hổng và SBOM/provenance khi tổ chức yêu cầu.
19. Viết runbook permission migration có backup/rollback, không đưa chown root vào startup vô hạn.
20. Kiểm tra CI/CD và deployment admission policy để ngăn vô tình quay lại root ở phiên bản tiếp theo.

## 16. Câu hỏi tự kiểm tra

1. Vì sao Docker container không phải ranh giới bảo mật tuyệt đối, dù dùng namespaces?
2. `USER 10001:10001` giải quyết vấn đề gì khi tiến trình API bị khai thác?
3. Non-root process, rootless Docker daemon và user namespace remapping khác nhau thế nào?
4. Có phải UID 0 trong container luôn có mọi quyền root trên host không? Vì sao câu trả lời cần điều kiện?
5. `USER` có ảnh hưởng đến các `RUN` tiếp theo trong cùng Dockerfile build stage không?
6. Trong multi-stage build, `USER` ở builder stage có tự áp dụng sang final stage không?
7. Sự khác nhau giữa `USER`, `docker run --user` và Compose `services.web.user` là gì?
8. Vì sao dùng UID dạng số có thể chạy được ngay cả khi không có tên user trong `/etc/passwd`?
9. Lợi ích và giới hạn của `COPY --chown=10001:10001` là gì?
10. Tại sao bind mount host có thể làm mất hiệu lực ownership đã thiết lập trong image?
11. Vì sao named volume cũ có thể không ghi được dù image mới đã sửa `chown`?
12. Khi app non-root không bind được port 80, có thể giải quyết thế nào mà không đổi toàn bộ process về root?
13. `EXPOSE 8080` có tự publish host port không?
14. `read_only: true` có làm mọi đường dẫn volume/tmpfs tự read-only không?
15. Trong lab, vì sao ghi `/tmp/nonroot-check` thành công còn ghi `/app/should-fail` thất bại?
16. `cap_drop: [ALL]` và `no-new-privileges:true` có tác dụng giống `USER` không?
17. Vì sao cấp Docker socket cho một container non-root vẫn có thể là rủi ro nghiêm trọng?
18. Làm sao xác minh user của **process PID 1** chứ không chỉ metadata image?
19. Có thể dùng `chmod -R 777` để giải quyết mọi lỗi permission một cách an toàn không?
20. Với PostgreSQL có volume cũ, tại sao không nên ép user tùy ý nếu entrypoint có logic ownership riêng?
21. Rootless Docker có làm UID 0 bên trong container biến thành UID 10001 không?
22. Tại sao một image distroless không có lệnh `id` vẫn có thể chạy non-root?
23. Khi deploy lên Docker Desktop hoặc máy có userns-remap, quyền bind mount có thể khác Linux native như thế nào?
24. Nếu container chạy UID 10001 nhưng đọc được admin cloud token, tác động an ninh đã thực sự nhỏ chưa?
25. Khi phát hiện lỗi permission trên volume production, quy trình an toàn hơn việc chuyển về root gồm những bước gì?

### Gợi ý đối chiếu

- **Câu 1–4:** Container chia sẻ kernel Linux; non-root giảm quyền process. Rootless daemon và userns xử lý các ranh giới khác, không đồng nghĩa UID ứng dụng non-root.
- **Câu 5–8:** `USER` thay default user cho build/runtime theo stage; runtime có thể override; numeric UID vẫn có hiệu lực ở kernel dù thiếu passwd entry.
- **Câu 9–11:** `COPY --chown` đặt owner trong image. Bind mount che metadata image; volume cũ giữ dữ liệu/ownership riêng.
- **Câu 12–15:** Chọn container port cao và publish/ingress. EXPOSE chỉ là metadata. Rootfs read-only vẫn cho phép mount tmpfs/volume ghi theo cấu hình.
- **Câu 16–19:** Capabilities/no-new-privileges là các lớp phòng vệ khác. Docker socket có quyền quản trị rộng; kiểm tra PID 1 thực và cấp quyền hẹp, không chmod 777.
- **Câu 20–23:** Database image cần đúng entrypoint/ownership; rootless không tự đổi user app. Distroless thiếu công cụ nhưng numeric UID vẫn được; bind permissions phụ thuộc host/backend.
- **Câu 24–25:** Ít quyền OS chưa đủ nếu credential quá mạnh. Production cần backup, kiểm tra mount/UID, migration riêng, smoke test và rollback.

**Kết luận:** Chạy ứng dụng bằng user không phải root là một thay đổi nhỏ trong cấu hình nhưng có giá trị lớn về **least privilege**. Cần đặt `USER` trong final image hoặc user runtime tương ứng, cấp đúng UID/GID và quyền trên code, tmpfs, bind mount, volume; đồng thời kiểm chứng process thực sự không phải UID 0. Đây chỉ là **một lớp** trong bảo mật container: rootless Docker, user namespaces, capabilities, no-new-privileges, seccomp, filesystem chỉ đọc, bảo vệ Docker API và kiểm soát secrets vẫn rất quan trọng. Khi kết hợp đầy đủ với quy trình build, Compose và vận hành, nhóm phát triển có thể giảm tác động của lỗ hổng mà không phải đánh đổi tính ổn định ứng dụng bằng những cách cấp quyền quá rộng.
