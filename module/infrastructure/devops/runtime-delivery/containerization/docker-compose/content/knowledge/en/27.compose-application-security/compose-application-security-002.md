# Sử dụng filesystem chỉ đọc và vùng ghi tạm khi ứng dụng cho phép

## 1. Vì sao một ứng dụng Compose nên hạn chế ghi lên root filesystem?

Trong Docker Compose, một container thường có **writable layer** nằm trên image read-only. Khi ứng dụng chạy, nó có thể ghi file tạm, cache, log, PID file hoặc dữ liệu khác vào writable layer này nếu quyền Unix cho phép. Cơ chế đó thuận tiện nhưng cũng có nhược điểm:

- Một lỗi ứng dụng có thể ghi nhầm file ngoài thư mục dự kiến, làm container khó chẩn đoán hoặc làm đầy dung lượng.
- Kẻ tấn công kiểm soát được tiến trình có thể thử ghi thêm tệp vào những vị trí mà user/process có quyền.
- Cấu hình khởi chạy có thể dựa vào các file được ghi thủ công trong container, khiến lần recreate sau không thể tái tạo trạng thái.
- Nhóm vận hành dễ nhầm dữ liệu trong writable layer với dữ liệu đã được bảo vệ bởi named volume/backup.

**Read-only root filesystem** là một biện pháp hardening hữu ích: giới hạn khả năng ghi vào **root filesystem của container**, còn những nơi cần ghi phải được khai báo **tường minh**. Với ứng dụng có phần lớn mã nguồn, executable và cấu hình là bất biến trong một lần chạy, việc này giảm bề mặt bị sửa đổi và giúp phát hiện sớm những hành vi ghi tệp không đúng thiết kế.

Nhưng cấu hình:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
```

**không có nghĩa container sẽ hoạt động được ngay**. Ứng dụng có thể cần `/tmp` cho file tạm, `/run` cho PID/socket, một thư mục cache, hoặc volume chứa dữ liệu cần giữ. Nếu không thiết kế các đường dẫn này, ứng dụng có thể lỗi `Read-only file system`, crash khi khởi động hoặc trả HTTP 500 ở một request cụ thể.

Bài **“Sử dụng filesystem chỉ đọc và vùng ghi tạm khi ứng dụng cho phép”** thuộc chương **Bảo mật ứng dụng Compose**, module **DEVOPS_DOCKER_COMPOSE**. Module này tập trung xây dựng stack nhiều container có service, network, volume, biến môi trường, healthcheck, secrets và dữ liệu bền vững; bài này hướng dẫn cách **hạn chế quyền ghi mà vẫn giữ ứng dụng hoạt động đúng** ở môi trường phát triển, kiểm thử tích hợp và vận hành trên một máy chủ.

**Sau bài học, bạn có thể:**

1. Giải thích tác dụng và giới hạn của `read_only: true` ở **cấp service**.
2. Phân biệt root filesystem chỉ đọc với **bind mount read-only**, named volume, tmpfs và Docker logs.
3. Phân loại đường dẫn ứng dụng thành **không cần ghi**, **ghi tạm có thể mất** và **ghi bền vững**.
4. Khai báo vùng ghi tạm `type: tmpfs` với giới hạn kích thước, hiểu quyền ghi của non-root user.
5. Chạy một lab có hai service Python: rootfs read-only với tmpfs và bản đối chứng writable rootfs.
6. Kiểm chứng rootfs từ chối ghi, tmpfs cho phép ghi, dữ liệu tmpfs mất khi recreate, và healthcheck vẫn chạy.
7. Phát hiện các lỗi permission, mount bị che, startup script muốn sửa `/etc`, cache không đặt đúng chỗ, hoặc volume chứa dữ liệu bị gắn nhầm.
8. Kết hợp nguyên tắc này với non-root user, secrets, cổng mạng giới hạn và CI test thay vì xem nó là một lớp bảo mật tuyệt đối.

> **Phạm vi và an toàn:** Lab chỉ dùng file và container thử nghiệm trong một Compose project riêng, không xóa volume production. `read_only: true` giúp giảm quyền ghi nhưng **không thay thế kiểm soát quyền Docker daemon, cập nhật image, quản lý secrets, phân quyền ứng dụng hoặc backup**.

## 2. Phân biệt bốn nơi có thể ghi dữ liệu

Trước khi sửa YAML, cần hiểu chính xác dữ liệu nằm ở đâu:

| Nơi ghi | Ai quản lý và vòng đời | Khi đặt `read_only: true` ở service? | Dùng khi |
| --- | --- | --- | --- |
| **Writable layer của container** | Gắn với container; thường mất khi container bị xóa/recreate | Bị chặn ghi qua root filesystem | Không nên làm nơi chứa state cần giữ |
| **Named volume** | Docker Engine quản lý riêng; có thể giữ qua recreate/down thông thường | **Vẫn có thể ghi** nếu mount RW và quyền cho phép | Database, uploads, state cần bền vững |
| **Bind mount** | Trỏ vào host path; ảnh hưởng trực tiếp host filesystem | **Vẫn có thể ghi** nếu mount RW; `:ro` mới chặn ghi qua mount | File cấu hình hoặc source cần chia sẻ với host |
| **tmpfs mount** | Filesystem tạm dựa trên bộ nhớ của host; mất khi container dừng | **Vẫn ghi được** nếu tmpfs mount writable | PID/socket, scratch files, cache có thể tái tạo |

Ngoài ra, stdout/stderr do Docker logging driver xử lý thường **không cần ứng dụng mở một file log bên trong rootfs**. Điều này cho phép ghi log qua `print` hoặc logger hướng ra stdout/stderr ngay cả khi rootfs chỉ đọc.

### 2.1. Root filesystem chỉ đọc không đồng nghĩa container không thể ghi ở đâu cả

Ví dụ:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    volumes:
      - app_data:/var/lib/app
      - type: tmpfs
        target: /tmp
        tmpfs:
          size: 16777216

volumes:
  app_data:
```

Trong mô hình này:

- Ứng dụng **không được ghi** file vào `/usr` hoặc `/etc` thuộc root filesystem nếu không có writable mount tại đó.
- `/tmp` có tmpfs nên có thể ghi dữ liệu tạm nếu filesystem mode/quyền phù hợp.
- `/var/lib/app` gắn named volume; ứng dụng có thể ghi dữ liệu bền vững khi mount RW và UID/GID có quyền.

**Quan trọng:** `read_only: true` **không tự làm named volume/bind mount thành read-only**. Nếu mount host path `/var/run/docker.sock` hoặc thư mục nhạy cảm với quyền ghi, rootfs chỉ đọc vẫn không loại bỏ rủi ro thao tác qua mount đó. Tránh mount Docker socket hoặc host path nhạy cảm cho ứng dụng thông thường.

### 2.2. Sơ đồ đường ghi

```mermaid
flowchart TD
    P["Tiến trình ứng dụng trong container"] --> R{"Đường dẫn cần ghi?"}
    R -->|"/app, /etc, /usr trong rootfs"| F["read_only: true → ghi thất bại"]
    R -->|"/tmp gắn tmpfs"| T["Được ghi nếu quyền phù hợp<br/>Mất dữ liệu khi container dừng"]
    R -->|"/data gắn named volume RW"| V["Được ghi nếu quyền phù hợp<br/>Dữ liệu tồn tại ngoài container"]
    R -->|"/config gắn bind RO"| B["Bị chặn ghi qua bind mount"]
    R -->|"/host-path gắn bind RW"| H["Có thể thay đổi file trên host<br/>Cần đánh giá rủi ro"]
```

**Không đánh giá bảo mật chỉ từ một cờ YAML.** Phải xem cả các mount, quyền người dùng, các capability, network, secrets và thực tế container có đang chạy đúng cấu hình đã khai báo không.

## 3. `read_only: true` ở service có tác dụng gì?

### 3.1. Cú pháp đúng trong Compose

```yaml
services:
  web:
    image: example/web:1.0
    read_only: true
```

Đây là **thuộc tính của service container**. Docker Engine thiết lập root filesystem cho container ở trạng thái chỉ đọc, trong khi những filesystem mount độc lập vẫn tuân theo thuộc tính của riêng mount.

Khi ứng dụng thử:

```sh
printf 'changed\n' > /app/unexpected.txt
```

ở một đường dẫn thuộc root filesystem không có writable mount, hệ điều hành thường trả lỗi kiểu:

```text
Read-only file system
```

Trên Linux, errno thường là `EROFS` (mã `30`). Tuy vậy, một lệnh có thể trả `EACCES` (permission denied) trước hoặc trong ngữ cảnh khác nếu quyền Unix, ACL, mount mode và đường dẫn không cho phép thao tác. Trong lab, chúng ta sẽ cố ý làm thư mục `/app` thuộc về non-root user trước, để dễ phân biệt **rootfs read-only** với **thư mục chỉ sai ownership**.

### 3.2. Nó không có nghĩa image được mã hóa hay không thể bị thay ở host

`read_only: true` không:

- Bảo vệ Docker daemon khỏi người đã có quyền quản trị host.
- Ngăn người dùng có quyền pull/replace image rồi recreate container.
- Ngăn app gửi dữ liệu ra mạng nếu network policy cho phép.
- Ngăn ghi vào các volume, bind mounts hoặc tmpfs được khai báo writable.
- Bảo đảm secrets không lọt vào log, core dump, memory hoặc môi trường tiến trình.
- Ngăn mọi hình thức thực thi mã độc trong tiến trình đã bị xâm nhập.

Đó là **một lớp giảm rủi ro**, không phải ranh giới bảo mật tuyệt đối giữa application và host.

### 3.3. Container phải được áp dụng lại khi thay YAML

Nếu service đang chạy với rootfs writable, bạn sửa `compose.yaml` thành `read_only: true` rồi gọi:

```bash
docker compose restart web
```

thì lệnh restart thông thường **không tạo lại cấu hình container** để áp thuộc tính mới. Cần dùng `docker compose up -d` với đúng bộ file/env/project để Compose hội tụ và recreate service khi cấu hình thay đổi.

Sau đó xác minh thông qua:

```bash
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' <container-id>
```

`<container-id>` là placeholder; trong lab ta sẽ lấy container ID qua `docker compose ps -q` thay vì tự đoán tên.

## 4. Phân biệt service `read_only` và mount `read_only`

Hai cấu hình sau có phạm vi khác nhau:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
```

```yaml
services:
  api:
    image: example/api:1.0
    volumes:
      - type: bind
        source: ./config/app.yaml
        target: /etc/myapp/app.yaml
        read_only: true
        bind:
          create_host_path: false
```

| Khai báo | Phạm vi tác dụng | Giới hạn |
| --- | --- | --- |
| `services.api.read_only: true` | Root filesystem của **toàn container** | Mount writable độc lập vẫn ghi được |
| `volumes[].read_only: true` | Chỉ **mount tương ứng** | Các đường khác trong rootfs vẫn có thể ghi |
| Bind short syntax `./config:/config:ro` | Mount host path read-only theo cú pháp ngắn | Không tự đặt rootfs read-only; cần kiểm tra host source path |
| `type: tmpfs` tại `/tmp` | Cấp một filesystem tạm riêng tại target | Không tự khiến toàn rootfs read-only |

Để harden một ứng dụng, bạn có thể **kết hợp** service-level rootfs read-only, bind mount config read-only và tmpfs cho scratch. Không cần chọn một trong ba theo kiểu loại trừ.

**Lưu ý về bind source:** Với mount dạng ngắn, khi host source không tồn tại, Docker Compose có thể tạo nhầm thư mục host. Với file cấu hình bắt buộc có sẵn, long syntax và `create_host_path: false` giúp tránh auto-create. `config` cho biết đường dẫn sau resolve nhưng không khẳng định file tồn tại, đúng kiểu và có quyền đọc trên Docker daemon host.

## 5. Thiết kế theo nhu cầu ghi của ứng dụng, không theo tên thư mục

Trước khi bật rootfs read-only, lập bản đồ mọi thao tác ghi trong runtime.

| Đường dẫn thường gặp | Ứng dụng có thể ghi gì? | Giải pháp nên cân nhắc |
| --- | --- | --- |
| `/tmp` | Tệp tạm, intermediate files | tmpfs giới hạn size nếu dữ liệu mất được |
| `/run` hoặc `/var/run` | PID, Unix socket, runtime metadata | tmpfs đúng target, quyền và lifetime |
| `/var/cache/app` | Cache được tái tạo | tmpfs hoặc volume riêng, tùy dung lượng và nhu cầu tái sử dụng |
| `/var/log/app` | Log file | Ưu tiên stdout/stderr; nếu bắt buộc file thì mount phù hợp |
| `/app/uploads` | File khách hàng tải lên | Named volume/object storage; **không** tmpfs nếu cần bền vững |
| `/var/lib/postgresql/data` | Database cluster, WAL, state | Named volume hoặc storage chuyên dụng; backup/migration |
| `/etc/app` | Cấu hình runtime | Giữ RO; cấu hình thay đổi qua deploy/recreate hoặc cơ chế quản lý riêng |
| `/app`, `/usr/local/lib` | Code và binary của ứng dụng | Giữ rootfs read-only; thay bằng image mới khi release |
| `~/.cache` | Cache library/tool | Đổi `XDG_CACHE_HOME`, `HOME` hoặc cấp vùng tạm được kiểm soát |

**Không cấp một writable volume bao phủ `/app` hoặc `/etc` chỉ để “hết lỗi”.** Làm vậy có thể che các file image, nới quyền ghi quá mức và đánh mất lợi ích của rootfs read-only.

### 5.1. Ba nhóm dữ liệu cần tách

1. **Bất biến trong một phiên chạy:** chương trình, thư viện, cấu hình version hóa, static asset. Đưa vào image hoặc config/secret mount read-only.
2. **Tạm thời, có thể mất:** file tải về tạm, socket, PID, cache tái tạo được. Dùng tmpfs hoặc đường ghi tạm khác với lifetime được thiết kế.
3. **Bền vững:** database, upload, queue state cần giữ. Dùng named volume/bind storage có backup và ownership phù hợp, không chuyển sang tmpfs chỉ để chạy được read-only.

Đừng dùng `tmpfs` làm nơi chứa file database hoặc dữ liệu giao dịch nếu bạn không chủ động muốn chúng mất khi container dừng.

### 5.2. Có lúc ứng dụng không phù hợp để bật read-only ngay

Một số image thực hiện bước init: tạo config dưới `/etc`, chown thư mục, cài plugin, giải nén gói vào `/app`, sửa file chứng chỉ, hoặc tạo SQLite DB ngay cạnh executable. Nếu entrypoint **bắt buộc ghi lên rootfs**, chỉ bật `read_only: true` có thể làm startup fail.

Những hướng xử lý tốt hơn:

- Sửa image ở build time để tạo file/config/permission sẵn, thay vì sửa ở runtime.
- Chuyển config động sang mount read-only hoặc cơ chế template ở build/deploy time.
- Chuyển file tạm/cache sang một tmpfs đúng đích.
- Chuyển dữ liệu cần giữ sang named volume hoặc storage ngoài container.
- Nếu ứng dụng thật sự không hỗ trợ, **không ép bật** rồi bỏ qua lỗi; ghi nhận giới hạn và ưu tiên hardening khác cho đến khi có bản nâng cấp.

## 6. Tmpfs trong Compose: chỗ ghi được phép nhưng không bền vững

### 6.1. Long syntax để kiểm soát vùng ghi tạm

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    volumes:
      - type: tmpfs
        target: /tmp
        tmpfs:
          size: 16777216
```

Trong đó:

- `type: tmpfs`: mount filesystem tạm do runtime quản lý, không cần host source path.
- `target: /tmp`: đường dẫn trong container sẽ chứa filesystem tạm.
- `size: 16777216`: giới hạn kích thước khoảng **16 MiB** cho tmpfs (đơn vị byte).
- Không có `source` host hoặc volume name; tmpfs không phải một named volume.

Bạn cũng có thể thấy service-level shorthand:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    tmpfs:
      - /tmp
      - /run
```

Hai dạng nhằm cấp vùng tạm có thể ghi. Chọn một dạng rõ ràng cho từng mount; không khai báo trùng target vừa trong `tmpfs:` vừa trong `volumes:` nếu không có lý do có thể kiểm chứng.

### 6.2. Tmpfs “ở RAM” nhưng không đồng nghĩa vô hạn hoặc tuyệt đối bí mật

Tmpfs sử dụng bộ nhớ của host và có thể chịu tác động của swap/cgroup theo hệ thống, không phải một kho lưu trữ mã hóa tự động. Khi thiết kế:

- Ước lượng dung lượng cực đại, đặt `tmpfs.size` để tránh một service dùng vùng ghi tạm vô hạn.
- Cân nhắc RAM thực, memory limit của container và nguy cơ OOM.
- Không cho phép request tạo file tạm tùy ý không quota, không cleanup.
- Với nội dung nhạy cảm, tmpfs giảm rủi ro lưu trên một volume bền vững nhưng không bảo đảm chống đọc qua process privileges, crash dump, swap hoặc log.
- Khuyến nghị xóa file tạm sau khi xử lý; không dựa duy nhất vào việc container dừng.

Nếu workload cần ghi nhiều GB hay dữ liệu phải khôi phục sau restart, tmpfs thường không phải lựa chọn phù hợp.

### 6.3. Quyền ghi của tmpfs và UID/GID

Một container chạy với `user: "10001:10001"` vẫn cần quyền ghi vào mount target. Với `/tmp`, mode thường là `1777` theo quy tắc tmpfs phù hợp. Khi cần chọn mode, Compose long syntax có thể dùng:

```yaml
volumes:
  - type: tmpfs
    target: /tmp
    tmpfs:
      size: 16777216
      mode: 1777
```

`1777` ở đây là permission mode kiểu Unix: mọi user có thể tạo file, sticky bit hạn chế một user xóa file của user khác trong thư mục chung. **Không** có nghĩa file trong `/tmp` được tự động mã hóa hoặc không thể bị đọc nếu permission của file cho phép.

Khi mount tmpfs tại `/run/app` cho một non-root user, đừng giả định directory mặc định cho phép ghi. Có thể cần thiết kế target/mode/ownership, user phù hợp hoặc một startup init có kiểm soát. Tránh dùng `chmod -R 777` lên cả container như cách giải quyết permission.

### 6.4. Restart, stop, recreate và mất dữ liệu

Tmpfs là dữ liệu tạm gắn với vòng đời container/mount. Khi container dừng, tmpfs mount bị gỡ và **dữ liệu không được bảo toàn như named volume**. Khi container được tạo lại, không có lý do để kỳ vọng file ghi trong tmpfs cũ còn tồn tại.

Do đó:

- Với cache/PID/scratch → dữ liệu mất thường là **hành vi chấp nhận được**.
- Với file upload chưa xử lý, database/WAL hoặc job checkpoint cần resume → mất dữ liệu có thể là **sự cố thiết kế**.
- Không sử dụng `docker compose restart` rồi suy đoán “writable file vẫn phải còn”; hãy kiểm tra lại yêu cầu lifetime và đối chiếu với hành vi runtime.

## 7. Thiết kế lab: một rootfs RO, một đối chứng RW

Lab dùng cùng một Python HTTP app và hai service:

| Service | Profile | Rootfs | Vùng ghi | Host port | Mục đích |
| --- | --- | --- | --- | --- | --- |
| `api` | Mặc định | `read_only: true` | tmpfs `/tmp`, tối đa 16 MiB | `127.0.0.1:8099` | Kiểm chứng ghi `/app` bị chặn, `/tmp` được phép |
| `api-rw` | `compare` | `read_only: false` | Writable layer thông thường | `127.0.0.1:8100` | Đối chứng: cùng user có thể ghi `/app` khi rootfs writable |

Hai service dùng **user non-root UID/GID 10001** và image cùng source. Dockerfile làm `/app` thuộc user 10001 ở **build time**. Nhờ vậy, nếu ghi vào `/app` thất bại ở service RO, chúng ta không nhầm nguyên nhân chỉ là owner root.

### 7.1. Kết quả sẽ kiểm chứng

```text
POST http://127.0.0.1:8099/app
→ APP_WRITE_FAIL errno=30       (rootfs RO, EROFS điển hình)

POST http://127.0.0.1:8099/tmp
→ TMP_WRITE_OK                  (tmpfs writable)

GET http://127.0.0.1:8099/tmp
→ TMP_VALUE=ephemeral-marker

Recreate api, rồi GET /tmp
→ TMP_MISSING                   (tmpfs không bền vững)

POST http://127.0.0.1:8100/app
→ APP_WRITE_OK                  (đối chứng RW)
```

Đây là kết quả kỳ vọng trên Docker Engine Linux với quyền/mount hoạt động đúng; khác biệt chi tiết errno hay thời điểm readiness có thể phụ thuộc hệ thống. **Không dùng kết quả của lab để khẳng định mọi ứng dụng đều tương thích rootfs read-only**.

### 7.2. Yêu cầu môi trường

- Docker Engine và Docker Compose V2 hoạt động với Linux containers.
- Có thể tải image `python:3.12-alpine`.
- Host port `8099` và `8100` trên loopback chưa bị dùng.
- Tạo thư mục mới `ro-tmpfs-lab/`, không đặt cạnh hoặc trong thư mục dữ liệu database cần giữ.
- Chọn project name `ro-tmpfs-lab` chỉ khi chắc chắn chưa có project thật cùng tên trên Docker Engine đó.
- Có `curl` hoặc `curl.exe` trên host để gọi HTTP.

Trong môi trường dùng remote Docker daemon, host ports/mounts thuộc **Docker host của Engine**, không nhất thiết là máy có CLI; khi cần quan sát, xác nhận `docker context show`.

### 7.3. Cây thư mục

```text
ro-tmpfs-lab/
├── Dockerfile
├── app.py
└── compose.yaml
```

Không cần file secret, database hay named volume trong lab chính. Phần 13 sẽ chỉ ra cách mở rộng khi một ứng dụng thật cần persistent data.

## 8. Viết Python HTTP app có cả thử nghiệm ghi và healthcheck

Tạo file `app.py`:

```python
import os
import signal
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT_MARKER = Path("/app/root-check.txt")
TMP_MARKER = Path("/tmp/tmp-check.txt")


class Handler(BaseHTTPRequestHandler):
    def reply(self, text: str, status: int = 200):
        body = (text + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/healthz":
            # Healthcheck không ghi bất kỳ file nào.
            self.reply("healthy")
        elif self.path == "/":
            self.reply(
                f"mode={os.environ.get('LAB_MODE', 'unknown')}; "
                f"uid={os.geteuid()}"
            )
        elif self.path == "/tmp":
            if TMP_MARKER.exists():
                self.reply("TMP_VALUE=" + TMP_MARKER.read_text().strip())
            else:
                self.reply("TMP_MISSING")
        else:
            self.reply("NOT_FOUND", 404)

    def do_POST(self):
        if self.path == "/app":
            try:
                ROOT_MARKER.write_text("root-marker\n", encoding="utf-8")
                self.reply("APP_WRITE_OK")
            except OSError as exc:
                self.reply(f"APP_WRITE_FAIL errno={exc.errno}")
        elif self.path == "/tmp":
            try:
                TMP_MARKER.write_text("ephemeral-marker\n", encoding="utf-8")
                self.reply("TMP_WRITE_OK")
            except OSError as exc:
                self.reply(f"TMP_WRITE_FAIL errno={exc.errno}")
        else:
            self.reply("NOT_FOUND", 404)


server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)


def handle_term(_signum, _frame):
    # shutdown() phải chạy từ một thread khác serve_forever().
    threading.Thread(target=server.shutdown, daemon=True).start()


signal.signal(signal.SIGTERM, handle_term)
print("API starting", flush=True)
try:
    server.serve_forever()
finally:
    server.server_close()
    print("API stopped", flush=True)
```

**Vì sao code được thiết kế như vậy?**

1. `GET /healthz` không tạo file nên vẫn chạy trên rootfs read-only. Healthcheck không nên tự phụ thuộc quyền ghi vào vùng cấm.
2. `POST /app` thử ghi một file cố định vào `/app`, thuộc root filesystem. Nó không nhận đường dẫn do client cung cấp, tránh tạo API tùy ý ghi file.
3. `POST /tmp` và `GET /tmp` chứng minh tmpfs có thể ghi và đọc file tạm.
4. `GET /` trả `UID` và mode để phân biệt đối chứng; không in credentials hoặc thông tin nhạy cảm.
5. Handler bắt `OSError` và trả mã errno dưới dạng text minh họa. Trong API production, lỗi filesystem cần được phân loại, log có kiểm soát và không để lộ thông tin host path cho client.
6. `SIGTERM` yêu cầu HTTP server dừng theo một cơ chế đơn giản, không phải quy trình drain/transaction đầy đủ của ứng dụng production.

**Lưu ý:** Việc bắt exception trong `do_POST` giúp lab tiếp tục phục vụ request sau khi thử ghi thất bại. Một ứng dụng thật không nên bỏ qua lỗi ghi quan trọng chỉ để trông “healthy”.

## 9. Dockerfile: chuẩn bị quyền ở build time, không ghi vào rootfs lúc khởi động

Tạo file `Dockerfile`:

```dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py /app/app.py

# Cho UID 10001 quyền ghi /app NẾU rootfs writable.
# Điều này giúp phân biệt permission Unix với read_only rootfs.
RUN chown -R 10001:10001 /app

USER 10001:10001
EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
```

Giải thích:

- `RUN chown` chạy **khi build**, trước khi container rootfs được đặt read-only. Nó không phải script startup phải sửa owner mỗi lần container chạy.
- `USER 10001:10001` tránh chạy ứng dụng mặc định bằng root. Rootfs RO và non-root là **hai lớp khác nhau**: một lớp hạn chế nơi ghi, lớp kia hạn chế quyền của tiến trình.
- `PYTHONDONTWRITEBYTECODE=1` giúp tránh Python tạo `__pycache__`/`.pyc` không cần thiết ở các thư mục import; điều này thuận lợi cho image chạy read-only.
- `PYTHONUNBUFFERED=1` đưa log ra stdout nhanh, thay vì yêu cầu ghi log file vào rootfs.
- `/app` đã được chown cho UID 10001 để service `api-rw` có thể ghi file thử nghiệm. Khi `api` có rootfs RO, quyền owner **không vượt qua được** read-only mount.
- Cách làm này không biến image thành ứng dụng production đã harden toàn diện; cần quét image, pin version/digest, cập nhật runtime và giới hạn network/privileges.

## 10. `compose.yaml`: rootfs RO + tmpfs và service đối chứng

Tạo file `compose.yaml`:

```yaml
services:
  api:
    build:
      context: .
    read_only: true
    user: "10001:10001"
    environment:
      LAB_MODE: read-only
    ports:
      - "127.0.0.1:8099:8000"
    volumes:
      - type: tmpfs
        target: /tmp
        tmpfs:
          size: 16777216
          mode: 1777
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import urllib.request
          urllib.request.urlopen(
              "http://127.0.0.1:8000/healthz", timeout=2
          ).close()
      interval: 3s
      timeout: 3s
      retries: 5
      start_period: 3s
    stop_grace_period: 10s
    restart: "no"

  api-rw:
    profiles: ["compare"]
    build:
      context: .
    read_only: false
    user: "10001:10001"
    environment:
      LAB_MODE: writable-compare
    ports:
      - "127.0.0.1:8100:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import urllib.request
          urllib.request.urlopen(
              "http://127.0.0.1:8000/healthz", timeout=2
          ).close()
      interval: 3s
      timeout: 3s
      retries: 5
      start_period: 3s
    stop_grace_period: 10s
    restart: "no"
```

**Giải thích từng nhóm:**

- `read_only: true` chỉ đặt ở `api`. Service `api-rw` được bật **riêng bằng profile `compare`**, không được tạo khi `up api` mặc định.
- `user: "10001:10001"` trùng với Dockerfile; không bắt ứng dụng chạy root để ghi file tạm.
- `/tmp` ở `api` có tmpfs tối đa 16 MiB, mode kiểu Unix `1777`; file ghi ở đây không nằm trong writable layer của container.
- Hai HTTP host ports đều bind trên `127.0.0.1` để giới hạn truy cập từ Docker host; không publish `0.0.0.0` chỉ để hoàn thành bài lab.
- Healthcheck gọi `127.0.0.1:8000/healthz` **từ bên trong container**, không sử dụng host port 8099/8100.
- `stop_grace_period: 10s` cấp thời gian để Python xử lý SIGTERM; nó không biến tmpfs thành storage bền vững.
- `restart: "no"` giúp lỗi dễ quan sát khi thực hành. Một service production có thể dùng policy khác, nhưng restart policy không tự sửa lỗi quyền ghi.

**Vì sao không gắn tmpfs ở `api-rw`?** Service này là đối chứng giúp chứng minh cùng user và cùng Dockerfile có thể ghi vào `/app` nếu rootfs writable. Nó không phải cấu hình được đề xuất cho môi trường thực.

### 10.1. Lưu ý về YAML mode

`tmpfs.mode` là permission mode trong khái niệm Unix. Khi kiểm tra tính tương thích phiên bản Compose, dùng:

```bash
docker compose version
docker compose -p ro-tmpfs-lab config --quiet
docker compose -p ro-tmpfs-lab config
```

Nếu Compose trên máy không hiểu field `tmpfs.mode`, kiểm tra phiên bản/Compose spec trước khi sửa. Đừng âm thầm bỏ toàn bộ mount `/tmp` rồi coi việc rootfs RO chạy lỗi là “ứng dụng không thể hardened”. Có thể chọn cấu hình tmpfs được phiên bản hiện tại hỗ trợ, rồi **xác minh quyền ghi thật**.

## 11. Lab A — tạo service rootfs read-only và đọc metadata

### 11.1. Kiểm tra mô hình cuối

Trong thư mục `ro-tmpfs-lab`:

```bash
docker compose version
docker context show

docker compose -p ro-tmpfs-lab config --quiet
docker compose -p ro-tmpfs-lab config
```

Trong output của `config`, kiểm tra:

1. `services.api.read_only` là `true`.
2. `services.api.user` là `10001:10001`.
3. Có mount `type: tmpfs`, `target: /tmp`, `size: 16777216`.
4. `ports` chỉ publish `127.0.0.1:8099` tới container port 8000.
5. `api-rw` thuộc profile `compare`, không được chọn khi chỉ chạy `api`.

`config` chỉ kiểm tra model, **chưa chứng minh** Docker Engine áp được mount hoặc ứng dụng có quyền ghi.

### 11.2. Build và chạy

```bash
docker compose -p ro-tmpfs-lab up -d --build --wait api

docker compose -p ro-tmpfs-lab ps
docker compose -p ro-tmpfs-lab logs --tail=30 api

curl -fsS http://127.0.0.1:8099/healthz
curl -fsS http://127.0.0.1:8099/
```

Kết quả thường thấy:

```text
healthy
mode=read-only; uid=10001
```

Với Windows PowerShell, dùng `curl.exe -fsS ...` để tránh alias `curl`. Khi Compose version chưa hỗ trợ `--wait`, dùng `up -d --build api`, sau đó `ps` và `logs` cho đến khi healthcheck đạt.

Nếu `api` crash lúc startup, trước tiên đọc `logs` và kiểm tra quyền/mount, không tự động bỏ `read_only: true` để che nguyên nhân.

### 11.3. Kiểm tra rootfs và mounts từ Docker Engine

Bash/zsh:

```bash
cid="$(docker compose -p ro-tmpfs-lab ps -q api)"
printf 'container=%s\n' "$cid"

docker inspect --format \
  'rootfs_readonly={{.HostConfig.ReadonlyRootfs}}' "$cid"

docker inspect --format '{{json .Mounts}}' "$cid"
docker inspect --format 'user={{.Config.User}}' "$cid"
```

PowerShell:

```powershell
$cid = docker compose -p ro-tmpfs-lab ps -q api
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' $cid
docker inspect --format '{{json .Mounts}}' $cid
docker inspect --format '{{.Config.User}}' $cid
```

Đọc kết quả:

- `HostConfig.ReadonlyRootfs=true`: Docker Engine đã ghi nhận cấu hình rootfs chỉ đọc cho container hiện tại.
- Trong `.Mounts` có entry liên quan `Destination=/tmp` và `Type=tmpfs` theo cách Engine hiển thị mount.
- User container là `10001:10001`.

**Không lấy `docker compose config` thay cho `inspect`** nếu mục tiêu là biết container **đang chạy** có rootfs RO chưa. Có thể YAML đã đổi nhưng container cũ chưa được recreate.

## 12. Lab B — ghi vào rootfs thất bại, ghi vào tmpfs thành công

### 12.1. Thử ghi vào `/app`

```bash
curl -sS -X POST http://127.0.0.1:8099/app
```

Kết quả dự kiến:

```text
APP_WRITE_FAIL errno=30
```

Giải thích:

- Dockerfile đã `chown /app` cho user 10001.
- Tiến trình Python đang chạy bằng user 10001.
- Nhưng `read_only: true` làm root filesystem không writable, nên thao tác tạo `/app/root-check.txt` không được phép.

Nếu nhận errno khác hoặc `APP_WRITE_OK`, phải kiểm tra:

1. Container có thật sự dùng `read_only: true` trong `docker inspect`?
2. Có writable mount nào phủ lên `/app` không?
3. Có đang gọi nhầm service `api-rw`/port 8100 không?
4. File/đường dẫn/permission đã được thiết kế như lab chưa?

Một đường dẫn RO bị EROFS là tín hiệu hardening đang hoạt động, **không phải lý do để thử chạy ứng dụng bằng UID 0**. Root cũng không làm cho một rootfs read-only tự trở thành writable theo kiểu thông thường.

### 12.2. Thử ghi vào `/tmp`

```bash
curl -sS -X POST http://127.0.0.1:8099/tmp
curl -fsS http://127.0.0.1:8099/tmp
```

Kết quả:

```text
TMP_WRITE_OK
TMP_VALUE=ephemeral-marker
```

Tại sao ghi được?

- `/tmp` là **một mount tmpfs riêng**, không phải writable layer của rootfs.
- Mount có mode/permission cho UID 10001 tạo file.
- File `tmp-check.txt` chỉ tồn tại trong vùng tạm của container khi đang chạy.

### 12.3. Xem file thực tế trong container

```bash
docker compose -p ro-tmpfs-lab exec -T api \
  sh -c 'id; ls -ld /app /tmp; ls -l /tmp/tmp-check.txt'

docker compose -p ro-tmpfs-lab exec -T api \
  cat /tmp/tmp-check.txt
```

Bạn sẽ thấy process có UID/GID 10001, thư mục `/tmp` writable theo mode mount và nội dung `ephemeral-marker`.

Nếu muốn xác minh một thao tác ghi bị chặn ở shell, **chỉ thực hiện trên container lab**:

```bash
docker compose -p ro-tmpfs-lab exec -T api \
  sh -c 'printf "test\n" > /app/from-shell.txt'
```

Lệnh cuối được **kỳ vọng thất bại** và trả exit code nonzero; đây là negative test. Không dùng một pipeline CI coi mọi lệnh phải thành công rồi vô tình biến kết quả mong đợi thành thất bại của toàn bộ bài test mà không phân loại.

### 12.4. Vì sao healthcheck không cần file tạm?

Healthcheck của lab chạy Python `-c` và yêu cầu `GET /healthz`, không mở một file write ở `/app`. Nó chứng minh app đáp ứng HTTP. Nếu healthcheck của ứng dụng thật tạo file cache hoặc tệp điều khiển ngay trên rootfs, container có thể chạy nhưng healthcheck lại `unhealthy`; cần kiểm tra **cả hành vi của probe**, không chỉ process chính.

**Đừng hiểu `healthy` là mọi chức năng đều đúng.** Ở lab, `POST /app` thất bại là điều **mong muốn**, còn `GET /healthz` vẫn trả thành công. Với ứng dụng có nhiệm vụ ghi bền vững, cần test nghiệp vụ theo đường ghi hợp lệ thay vì chỉ tin health.

## 13. Lab C — dữ liệu tạm mất sau recreate

### 13.1. Ghi marker rồi lưu container ID

```bash
curl -sS -X POST http://127.0.0.1:8099/tmp
curl -fsS http://127.0.0.1:8099/tmp

docker compose -p ro-tmpfs-lab ps -q api
```

Ghi lại container ID được in ra nếu muốn so sánh trực quan.

### 13.2. Recreate **chỉ** service của project lab

```bash
docker compose -p ro-tmpfs-lab \
  up -d --no-build --force-recreate --wait api

docker compose -p ro-tmpfs-lab ps -q api
curl -fsS http://127.0.0.1:8099/tmp
```

Kết quả mong đợi của GET:

```text
TMP_MISSING
```

Container ID sau `--force-recreate` thường khác ID trước. File `/tmp/tmp-check.txt` **không được chuyển sang container mới**, vì tmpfs không phải named volume.

Nếu sau recreate vẫn thấy marker:

- Kiểm tra request đang đến đúng host port 8099 và đúng service.
- Kiểm tra `.Mounts` có thực sự là tmpfs, không bị cấu hình khác thay bằng named volume/bind mount.
- Kiểm tra container đã recreate thành công hay chỉ restart lỗi rồi tiếp tục chạy container cũ.

### 13.3. Restart cũng không phải nơi để dựa vào persistence

Một số bạn nghĩ: “restart chỉ là dừng/mở tiến trình nên file tạm phải còn”. Với tmpfs, dữ liệu được thiết kế không bền qua vòng đời stop/mount. **Ngay cả khi container ID không đổi sau một lệnh restart**, không được thiết kế nghiệp vụ dựa vào sự hiện diện của file tmpfs từ phiên chạy trước.

Để test rõ ràng và không phụ thuộc những khác biệt về thời điểm, bài dùng `--force-recreate`. Với dữ liệu cần giữ, hãy chọn persistent volume/storage riêng ngay từ đầu.

## 14. Lab D — so sánh với rootfs writable nhưng cùng user

### 14.1. Chạy đối chứng theo profile riêng

```bash
docker compose -p ro-tmpfs-lab --profile compare \
  up -d --build --wait api-rw

docker compose -p ro-tmpfs-lab --profile compare ps
curl -fsS http://127.0.0.1:8100/
```

Response dự kiến:

```text
mode=writable-compare; uid=10001
```

### 14.2. Thử đúng đường dẫn ghi ở `/app`

```bash
curl -sS -X POST http://127.0.0.1:8100/app
```

Kết quả thường là:

```text
APP_WRITE_OK
```

Tại sao khác?

- Service `api-rw` dùng cùng Dockerfile; `/app` đã thuộc về UID 10001.
- `api-rw` **không** đặt rootfs read-only.
- Vì vậy non-root user có thể ghi file trong vùng của chính mình trên writable layer.

**Kết luận kỹ thuật:** Non-root user và rootfs read-only là hai cơ chế bổ trợ. Non-root hạn chế quyền người dùng; rootfs RO hạn chế khả năng sửa những đường dẫn thuộc root filesystem ngay cả khi user có quyền Unix trên chúng.

### 14.3. Vì sao đây không phải lời khuyên bật writable rootfs ở production?

Service `api-rw` chỉ dùng để chứng minh đối chứng. Khi ứng dụng thực cần ghi một directory cụ thể, hãy **khai báo một mount nhỏ đúng mục đích**, không mở lại toàn rootfs chỉ vì một lỗi ở `/tmp` hoặc `/run`.

Sau khi quan sát đủ, có thể dừng riêng service đối chứng:

```bash
docker compose -p ro-tmpfs-lab --profile compare stop api-rw
```

Đừng nhầm lệnh `stop` với `down`; `stop` giữ container để có thể inspect trạng thái, còn `down` sẽ xóa các container của project theo phạm vi lệnh.

## 15. Dữ liệu bền vững cần mount khác, không đặt vào tmpfs

Một ứng dụng thực có thể cần đồng thời:

- Rootfs bất biến.
- `/tmp` hoặc `/run/app` để viết tạm.
- `/var/lib/app` để lưu trạng thái cần giữ.
- File config/secrets chỉ đọc.

Mô hình:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    user: "10001:10001"
    volumes:
      - type: tmpfs
        target: /tmp
        tmpfs:
          size: 16777216

      - type: volume
        source: app_data
        target: /var/lib/app

      - type: bind
        source: ./config/app.yaml
        target: /etc/app/app.yaml
        read_only: true
        bind:
          create_host_path: false

volumes:
  app_data:
```

Đây là **mẫu kiến trúc**, không phải file chạy độc lập: `example/api:1.0` chỉ minh họa tên image. Để chạy thật còn cần image hợp lệ, file `./config/app.yaml` tồn tại, quyền trên volume phù hợp và ứng dụng dùng các đường dẫn ấy.

### 15.1. Phân biệt ba quyền trên ba mount

| Mount | Tác dụng |
| --- | --- |
| `/tmp` kiểu tmpfs | Ghi tạm được, mất khi container dừng/recreate |
| `/var/lib/app` kiểu named volume | Có khả năng lưu bền vững qua recreate/down thông thường; cần backup |
| `/etc/app/app.yaml` kiểu bind RO | Ứng dụng có thể đọc config từ host nhưng không ghi trở lại qua mount |

Nếu named volume được mount read-write, `read_only: true` ở service **không khóa nó**. Với dữ liệu bền vững, đó là hành vi có chủ đích; nhưng phải quản lý quyền, backup, migration và cấu hình đường dẫn chính xác.

### 15.2. Named volume và quyền non-root

Đừng giả định user `10001:10001` tự động có quyền ghi vào mọi named volume mới. Directory trong volume có thể do root sở hữu, hoặc có ownership kế thừa/được copy-up tùy cách image và Engine tạo mount.

Hướng xử lý:

- Thiết kế image với directory đích và owner phù hợp trước khi tạo volume mới.
- Với volume đã có dữ liệu, kiểm tra owner/permission thực tế **trước khi đổi user**; không chown đệ quy một database volume tùy tiện.
- Dùng init job có quyền và phạm vi hạn chế nếu cần thay ownership, rồi bỏ quyền đó khi app chạy.
- Đảm bảo UID/GID trùng với user app; không dùng `chmod -R 777` hoặc chạy mọi service bằng root chỉ để pass test.

**Rootfs read-only không thay thế phân quyền volume.** Một database cần ghi WAL/data phải được phép ghi đúng nơi, trong khi source code và config vẫn read-only.

### 15.3. Một số đường dẫn không phù hợp để “chuyển sang tmpfs cho nhanh”

- `/var/lib/postgresql/data`: cluster và WAL cần storage bền, backup, recovery.
- `/data/uploads`: dữ liệu người dùng cần giữ sau deployment.
- `/app/migrations`: script migration nên được version hóa và thực thi có kiểm soát, không ghi tùy ý.
- `/var/lib/app/checkpoints`: checkpoint phục vụ resume không nên mất do restart.
- Directory chứa private key cần bảo vệ: tmpfs có thể giảm lưu trên disk, nhưng **không tự xử lý rotation và quyền đọc**.

Quyết định storage phải dựa vào **semantics của dữ liệu** (mất được hay không), không dựa vào việc một test rootfs RO đang lỗi.

## 16. Read-only rootfs, secrets, environment và logs

### 16.1. File secrets không đồng nhất với tmpfs

Compose có cú pháp:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

Secret có thể được mount vào container dưới `/run/secrets/...` theo cơ chế Compose/runtime. Nhưng **không giả định mọi secret trong local Docker Compose tự được đặt trên tmpfs**, hoặc mọi secret chỉ cần có `read_only: true` là được bảo vệ hoàn toàn. Nguồn file, quyền Docker daemon, runtime backend và tính năng của môi trường có thể khác nhau.

Nguyên tắc:

- Không bake token/mật khẩu thật vào Dockerfile, layer image hoặc Git.
- Không in giá trị secret ra logs/healthcheck/output của `docker compose config`.
- Hạn chế service nào được mount secret và process nào có quyền đọc.
- Dùng secret rotation và cơ chế cập nhật ứng dụng phù hợp; một ứng dụng chỉ đọc secret khi startup có thể cần restart/recreate để nhận thay đổi.

### 16.2. Environment cũng có thể lộ qua inspect

`environment` tiện cho các giá trị không nhạy cảm, nhưng có thể hiện trong metadata của container hoặc thông tin cấu hình. `read_only: true` **không mã hóa** environment và không ngăn người có quyền Docker daemon đọc metadata.

Tránh:

```yaml
environment:
  DATABASE_PASSWORD: super-secret-password
```

và ưu tiên cơ chế secret được hỗ trợ cho thông tin nhạy cảm. Trong thực hành CI, chỉ dùng credential giả, không commit hay đưa secret vào artifact/log công khai.

### 16.3. Ghi log ra stdout/stderr

Một service rootfs RO có thể:

```python
print("request completed", flush=True)
```

Docker logging driver thu stdout/stderr theo cấu hình runtime. Bạn xem:

```bash
docker compose -p ro-tmpfs-lab logs --timestamps --tail=50 api
```

Không nhất thiết phải tạo `/var/log/app.log` trong container. Nếu một thư viện mặc định ghi file log, hãy cấu hình chuyển sang stdout/stderr, hoặc nếu bắt buộc giữ file, dùng đúng storage/retention và bảo vệ nội dung log.

**Giới hạn:** Logs có thể được lưu trên host bởi Docker logging driver; việc rootfs RO **không làm Docker logs biến mất hoặc trở thành bí mật**. Cần rotation, retention và kiểm soát truy cập độc lập.

### 16.4. Lỗi bảo mật vẫn có thể xảy ra với rootfs RO

Ví dụ một app đã bị xâm nhập có network access và một writable data volume vẫn có thể:

- Đọc và gửi ra mạng dữ liệu mà process có quyền đọc.
- Sửa hoặc xóa file trong volume writable.
- Gửi request tới dịch vụ nội bộ nếu network policy cho phép.
- Ghi vào tmpfs và sử dụng vùng ghi tạm đó để xử lý nội dung độc hại.

Vì vậy hardening cần **defense in depth**: non-root, capabilities tối thiểu, image đáng tin, secrets ít quyền, mạng giới hạn, tài nguyên/timeout, audit và backup.

## 17. Các trường hợp ứng dụng và cách thích nghi

### 17.1. HTTP server cần cache và PID file

Một số web server hoặc reverse proxy muốn ghi vào `/var/cache/nginx`, `/var/run` hoặc `/run`. Nếu service rootfs RO và không có writable mount, entrypoint có thể báo lỗi ngay khi start.

Hướng xử lý theo ứng dụng:

1. Kiểm tra tài liệu image và log để biết **chính xác** đường dẫn cần ghi.
2. Xác nhận file đó là cache/PID tạm, hay thực chất là state phải giữ.
3. Nếu tạm, mount tmpfs tại target hẹp và cấp quyền phù hợp.
4. Nếu log, ưu tiên stdout/stderr.
5. Nếu entrypoint sửa cấu hình trong `/etc`, chuyển bước đó sang build time, config mount hoặc cơ chế sinh cấu hình an toàn.
6. Thử cả startup, request, healthcheck và graceful shutdown; không chỉ nhìn `ps`.

Ví dụ **cấu hình khung**, chỉ dùng sau khi xác nhận image phù hợp:

```yaml
services:
  proxy:
    image: example/proxy:1.0
    read_only: true
    volumes:
      - type: tmpfs
        target: /var/cache/proxy
        tmpfs:
          size: 33554432
      - type: tmpfs
        target: /run/proxy
        tmpfs:
          size: 1048576
```

Không mặc định rằng mọi bản Nginx/Redis/proxy đều dùng đúng hai đường dẫn trên. Tên image và path là **minh họa**; phải xem đường ghi thực của image chính thức/ứng dụng bạn đang dùng.

### 17.2. Python, Node.js và Java

| Runtime | Đường ghi tạm dễ phát sinh | Việc nên kiểm tra |
| --- | --- | --- |
| Python | `__pycache__`, `/tmp`, thư mục cache của package | `PYTHONDONTWRITEBYTECODE`, `TMPDIR`, thư viện tạo temp files |
| Node.js | npm cache, logs, pid, file upload tạm | Runtime và package manager có ghi khi start không? Đặt cache/scratch đúng nơi |
| Java | `java.io.tmpdir`, heap dump, JIT/cache/log tùy config | `-Djava.io.tmpdir`, heap dump path, keystore/truststore, quyền ghi |
| Web/proxy | PID/socket/cache, template config được sinh ở entrypoint | Có thể chuyển config ra build/deploy time không? |
| Database | Data files, WAL, transaction logs, sockets | **Không** chuyển data bền vững sang tmpfs; mount volume đúng quyền |

Đừng bật `read_only: true` rồi tự động mount RW cả `/app`. Một ứng dụng cần cache thường chỉ cần một **thư mục cache riêng**, hoặc có thể cấu hình tắt disk cache.

### 17.3. Kết hợp với healthcheck và graceful shutdown

Healthcheck có thể đánh dấu container `healthy` nhưng một endpoint xử lý upload vẫn lỗi vì thiếu writable path. Ngược lại, một app có thể chạy bình thường nhưng healthcheck viết file dưới `/tmp` rồi bị giới hạn size.

Hãy thiết kế:

- Healthcheck đo đúng điều kiện ứng dụng sẵn sàng, không gây side effect lớn.
- Runtime scratch path có quyền, dung lượng và cleanup phù hợp.
- `SIGTERM` handler không yêu cầu ghi vào nơi đã bị RO; nếu cần checkpoint bền vững, hãy dùng volume/storage thật.
- `stop_grace_period` đủ cho request/transaction thực tế, nhưng không kỳ vọng tmpfs bảo toàn dữ liệu sau stop.

Nếu một service có state quan trọng, viết checkpoint vào tmpfs trước khi exit rồi coi như đã lưu **không phải graceful shutdown an toàn**.

## 18. Bảo mật nhiều lớp trong Compose

Read-only rootfs đạt hiệu quả tốt nhất khi phối hợp với các biện pháp khác, **không lấy một biện pháp thay toàn bộ những biện pháp còn lại**.

| Kiểm soát | Tác dụng | Không giải quyết |
| --- | --- | --- |
| `read_only: true` | Ngăn ghi lên rootfs container | Writable mounts, network exfiltration, quyền Docker daemon |
| `user: "10001:10001"` | Không chạy process bằng UID 0 mặc định | Rootfs vẫn có thể writable ở thư mục user được phép |
| Bind mount `read_only: true` | Ngăn ghi qua một mount host cụ thể | Bảo vệ file khỏi process khác trên host |
| Tmpfs nhỏ cho scratch | Cấp vùng tạm có quota | Tính bền vững, bảo mật tuyệt đối, tránh đọc memory |
| `cap_drop: [ALL]` (khi app hỗ trợ) | Giảm Linux capabilities của process | Các quyền Unix còn lại hoặc lỗ hổng ứng dụng |
| `security_opt: ["no-new-privileges:true"]` | Hạn chế process giành thêm đặc quyền qua exec theo cơ chế Linux | Cấu hình mạng, data volume hoặc secrets |
| Chỉ publish loopback | Giới hạn trực tiếp host-interface exposure | Lỗ hổng API hoặc network nội bộ |
| Secrets/configs đúng mục đích | Giảm hard-code credentials, kiểm soát access | Rotation tự động trong mọi app hoặc log leak |
| Backup/versioned migration | Khả năng phục hồi dữ liệu bền | Ngăn sự cố phát sinh ngay từ đầu |

Ví dụ một service có thể bổ sung **nếu đã xác minh ứng dụng hoạt động với cấu hình đó**:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    volumes:
      - type: tmpfs
        target: /tmp
        tmpfs:
          size: 16777216
```

Với Linux containers, `cap_drop` và `no-new-privileges` hữu ích trong nhiều tình huống, nhưng có ứng dụng thực sự cần capability cụ thể. Không copy các tùy chọn mà không chạy startup/functional tests; ghi nhận nhu cầu cấp quyền tối thiểu và giải thích rõ ngoại lệ.

### 18.1. Secrets mount và tmpfs không cùng một khái niệm

Một secret file ở `/run/secrets` có mục đích **cung cấp dữ liệu bí mật cho container**; một tmpfs ở `/run` có mục đích **lưu dữ liệu tạm**. Không gắn tmpfs phủ lên cả `/run` một cách thiếu kiểm chứng rồi vô tình che mount secret hoặc socket mà runtime cung cấp.

Khi chọn target, dùng đường dẫn hẹp, ví dụ `/run/app` nếu ứng dụng cần lưu PID tại đó, và kiểm tra các đường dẫn khác không bị che. Với secrets, phải xem `docker inspect .Mounts` và tài liệu runtime để xác nhận hình thức mount thật.

### 18.2. Giới hạn mạng và cổng host

Một container rootfs RO có thể vẫn truy cập được dịch vụ nội bộ trên Compose network. Nếu ứng dụng không cần truy cập ra một mạng nào đó, hãy thiết kế network segmentation và access policy tương ứng. Đừng coi rootfs RO là cách ngăn data exfiltration.

Trong lab, cổng API chỉ publish trên loopback. Với production, quyết định host IP/port/reverse proxy/TLS/firewall phải dựa vào kiến trúc thật. `expose` không tương đương `ports`; nội bộ Compose service vẫn có thể kết nối bằng service name và container port.

### 18.3. Tránh writable bind mounts nhạy cảm

Đặc biệt nguy hiểm nếu một app được cấp mount RW vào:

- Docker socket.
- Directory chứa host credentials, SSH keys hoặc file cấu hình hệ thống.
- Docker daemon data root.
- Thư mục chứa code/config của service khác.

Ngay cả với `read_only: true`, các mount RW này có thể cho phép ảnh hưởng lớn đến host/ứng dụng khác. Ưu tiên không mount; nếu buộc phải đọc, dùng đúng file/path read-only, least privilege, audit và đánh giá rủi ro trước.

## 19. Chẩn đoán lỗi khi bật read-only rootfs

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra/sửa |
| --- | --- | --- |
| `Read-only file system` tại `/app` | App muốn ghi code/config vào rootfs | Chuyển bước ghi sang build time hoặc đường tạm/persistent có mục đích |
| `Permission denied` ở `/tmp` | Tmpfs mode/UID/GID không phù hợp, mount không đúng | Inspect `.Mounts`, `id`, `ls -ld /tmp`, mode/ownership |
| App start fail vì `/run/app.pid` | Chưa có writable runtime path | Cấp tmpfs đúng target, quyền cho user app |
| Healthcheck unhealthy nhưng process running | Probe ghi file trong vùng RO hoặc gọi sai URL | Inspect `.State.Health.Log` và log ứng dụng |
| App healthy nhưng upload thất bại | Upload path nằm trên rootfs RO | Đưa upload bền vững sang volume/object storage; test chức năng |
| HTTP trả `APP_WRITE_OK` dù mong rootfs RO | Gọi nhầm service, mount RW che `/app` hoặc container cũ | Kiểm tra port, `HostConfig.ReadonlyRootfs`, `.Mounts` và ID |
| `/tmp` hết dung lượng | Tmpfs size quá nhỏ hoặc ứng dụng không cleanup | Kiểm tra usage, loại file, giới hạn và policy cleanup |
| Container bị OOM sau tăng tmpfs | Tổng nhu cầu RAM cao, tmpfs dùng memory | Xem metrics, OOMKilled, workload; không tăng vô hạn |
| File tmpfs mất sau deploy | Container bị stop/recreate | Đây là behavior thiết kế; chuyển data cần giữ sang volume |
| App mất dữ liệu DB sau đổi mount | Nhầm source/target volume, dùng tmpfs cho data | Inspect mount source và backup, không xóa volume vội |
| App vẫn ghi rootfs sau sửa YAML | Chỉ `restart` container cũ, chưa áp read_only | `up -d` đúng bộ file, kiểm tra ID/inspect |
| Docker không mount được tmpfs | Compose/Engine không hỗ trợ option hoặc target sai | `config`, Engine logs, kiểm tra version/syntax |
| Init script cố chown dưới `/etc` | Image thiết kế sửa file lúc startup | Sửa image/build-time config, tránh chạy root để bypass |
| Python/Node tạo cache không cần thiết | Runtime package ghi file tạm ở đường RO | Chỉnh env/cache path, bỏ cache nếu phù hợp |
| Secret không xuất hiện | Mount target bị che hoặc source/permission sai | Kiểm tra secrets, mount order, file và app path |
| Log biến mất sau recreate | Log chỉ nằm trong container file thay vì stdout/volume | Dùng logging driver, thu logs tập trung hoặc persistent store |

### 19.1. Bộ lệnh điều tra có kiểm soát

```bash
# 1. Kiểm tra model cuối
docker compose -p ro-tmpfs-lab config --quiet
docker compose -p ro-tmpfs-lab config

# 2. Trạng thái và logs
docker compose -p ro-tmpfs-lab ps -a
docker compose -p ro-tmpfs-lab logs --timestamps --tail=100 api

# 3. Container đang dùng là container nào?
cid="$(docker compose -p ro-tmpfs-lab ps -q api)"
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' "$cid"
docker inspect --format '{{json .Mounts}}' "$cid"
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{end}}' "$cid"

# 4. User và quyền tại các đường dẫn
docker compose -p ro-tmpfs-lab exec -T api \
  sh -c 'id; ls -ld /app /tmp'

# 5. Thông tin Docker context/Compose version
docker context show
docker compose version
```

Nếu container không chạy, `exec` sẽ không thành công; đọc `ps -a` và `logs` trước khi recreate. Không dùng `down` quá sớm làm mất metadata container cần điều tra.

### 19.2. Kiểm tra cả dữ liệu, không chỉ syscall

Đối với những nơi được phép ghi, test nên xác minh:

- File được ghi **ở đúng mount** nào?
- Sau khi ghi, đọc lại có đúng giá trị không?
- Sau recreate, dữ liệu **nên mất** hay **nên còn**?
- User/process khác có truy cập được không theo thiết kế?
- Khi đạt quota size, app xử lý lỗi mà không crash loop hay mất dữ liệu quan trọng?
- Backup có bao phủ dữ liệu thực sự cần giữ không?

Ví dụ trong lab, `POST /tmp` và `GET /tmp` cho thấy tính writable; `--force-recreate` và `GET /tmp` xác nhận tính tạm. Nếu chỉ thử ghi thành công, bạn mới kiểm tra được **một nửa hợp đồng storage**.

## 20. Dùng kiểm thử tích hợp để ngăn cấu hình bị nới lỏng

### 20.1. Những invariant CI nên giữ

Một pipeline build image và dựng stack bằng Compose có thể kiểm tra:

1. `services.api.read_only` vẫn là `true` trong model.
2. `services.api.user` không phải root khi ứng dụng hỗ trợ chạy non-root.
3. Chỉ có những tmpfs/volume mounts được phê duyệt; không thêm host bind RW.
4. Không publish cổng ngoài phạm vi đã định.
5. Healthcheck đạt và endpoint chức năng trả đúng kết quả.
6. Negative test ghi vào rootfs bị chặn.
7. Positive test ghi vào tmpfs được cho phép.
8. Recreate làm file tạm biến mất, còn persistent state (nếu có) được giữ đúng semantics.

Với `docker compose config --format json`, một runner có `jq` có thể kiểm tra model, ví dụ:

```bash
docker compose -p ro-tmpfs-lab config --format json |
  jq -e '
    .services.api.read_only == true
    and .services.api.user == "10001:10001"
    and (.services.api.volumes | any(.type == "tmpfs" and .target == "/tmp"))
  '
```

Đây là một kiểm tra **bổ sung** khi có `jq`, không bắt buộc cho lab. Lệnh `config` kiểm tra model dự kiến; còn **runtime tests** giúp phát hiện mount không thực sự hoạt động hoặc container chưa recreate.

### 20.2. Test có chủ đích cho đường ghi bị chặn

Trong CI thật, không nên chỉ dùng một lệnh write fail rồi hiểu mã lỗi nonzero nghĩa là pipeline thất bại. Bạn muốn **đảo điều kiện**: rootfs write thành công mới là lỗi security test.

Ví dụ bash/zsh (sau khi `api` đã running/healthy):

```bash
root_result="$(curl -fsS -X POST http://127.0.0.1:8099/app)"
case "$root_result" in
  APP_WRITE_FAIL*) echo "PASS: rootfs blocked write" ;;
  *) echo "FAIL: rootfs unexpectedly writable" >&2; exit 1 ;;
esac

tmp_result="$(curl -fsS -X POST http://127.0.0.1:8099/tmp)"
test "$tmp_result" = "TMP_WRITE_OK" || {
  echo "FAIL: scratch tmpfs not writable" >&2
  exit 1
}

echo "PASS: temporary writes work"
```

Đây là script minh họa dành cho Linux/macOS shell, không phải command PowerShell. Trong CI chạy song song, thay host port cố định bằng một test runner cùng Compose network hoặc quản lý mapping cẩn thận để tránh tranh chấp host ports.

### 20.3. Đừng đặt mọi bài test vào một service có state cũ

CI nên dùng project name riêng, image từ commit có version, khởi tạo runtime sạch, chạy assertions rồi thu logs/exit code trước khi cleanup. Nếu test chỉ pass vì một file cache/scratch tồn tại từ lần chạy trước, bạn chưa chứng minh tính tái tạo.

Một chuỗi phù hợp:

```text
Build image từ source
       |
       v
Compose config validate: read_only/user/mounts
       |
       v
Up --wait: kiểm tra HTTP health
       |
       v
Negative test rootfs + positive test tmpfs
       |
       v
Recreate + kiểm tra scratch file mất
       |
       v
Lưu stdout/stderr, inspect, exit codes
       |
       v
Cleanup đúng project disposable
```

Không dùng `docker compose down --volumes` trên stack dev/production để “đảm bảo tmpfs sạch”; tmpfs vốn không phải named volume. Xóa volumes là một hành động riêng có thể làm mất dữ liệu bền vững.

## 21. Bài tập tự kiểm tra

### Câu 1. Rootfs chỉ đọc nhưng `/data` vẫn ghi được

Service có `read_only: true` và `volumes: ["app_data:/data"]`. Ứng dụng ghi thành công vào `/data`. Có mâu thuẫn không?

**Đáp án:** Không. Rootfs RO không tự làm named volume thành read-only. Mount `/data` có cơ chế và quyền ghi riêng; đây là cách hợp lý để giữ state bền vững trong khi code/config bất biến.

### Câu 2. Một mount `:ro` có khóa toàn container không?

Service không có `read_only: true`, nhưng gắn `./config:/etc/app:ro`. Ứng dụng thử ghi `/tmp/example.txt` và thành công. Vì sao?

**Đáp án:** `:ro` chỉ áp dụng cho mount `/etc/app`. Nó không khóa những đường khác của rootfs hoặc mount. Nếu muốn rootfs chỉ đọc, phải cấu hình `services.<service>.read_only: true` và cấp vùng ghi tạm theo nhu cầu.

### Câu 3. Cần giữ upload sau restart

Ứng dụng lưu file upload vào `/tmp/uploads` vì đây là nơi duy nhất ghi được. Sau recreate, upload mất. Nên tăng tmpfs size lên 1 GB không?

**Đáp án:** Tăng size không đổi **vòng đời** dữ liệu; vẫn mất khi container dừng/recreate. Upload cần bền vững phải đi vào named volume/object storage có backup và quyền phù hợp.

### Câu 4. Read-only rootfs làm web app crash

Log báo `EROFS: read-only file system, open '/run/app.pid'`. Nên tắt `read_only` ngay không?

**Đáp án:** Trước tiên xác minh PID file là dữ liệu tạm, chọn tmpfs mount đúng target/mode/ownership hoặc cấu hình app không cần file PID; thử nghiệm lại. Nếu image không hỗ trợ mà không thể sửa an toàn, ghi nhận giới hạn thay vì giữ một cấu hình broken.

### Câu 5. Non-root UID đã sở hữu `/app` nhưng vẫn không ghi được

Trong image, `/app` đã `chown 10001`. Container chạy `user: 10001:10001` với `read_only: true`. `touch /app/check` báo `Read-only file system`. Có phải chown thất bại?

**Đáp án:** Không. Ownership và rootfs mount mode là hai lớp khác nhau. User được quyền ghi theo Unix vẫn bị chặn bởi rootfs RO.

### Câu 6. Secret có mặc nhiên là tmpfs không?

Một service Compose local có `secrets: [api_token]`. Có được coi file đó chắc chắn nằm trên tmpfs chỉ vì nó ở `/run/secrets` không?

**Đáp án:** Không. Cơ chế file-backed secret khác nhau theo runtime/Compose context; phải hiểu cách mount và quản lý nguồn file, quyền daemon và secret rotation. Đường dẫn `/run` không tự chứng minh filesystem là tmpfs.

### Câu 7. Thay YAML rồi chỉ restart

Ban đầu container `read_only: false`; bạn sửa YAML thành `true`, gọi `docker compose restart` nhưng file `/app/new.txt` vẫn ghi được. Vì sao?

**Đáp án:** `restart` không recreate container để áp container configuration mới. Chạy `docker compose up -d` đúng bộ file/env/project và kiểm tra `HostConfig.ReadonlyRootfs` của container mới.

### Câu 8. Tmpfs mất, named volume còn

Service có tmpfs `/tmp` và named volume `/var/lib/app`. Sau recreate, hai đường dẫn nên có semantics nào?

**Đáp án:** File trong `/tmp` được xem là tạm và mất; named volume có thể tiếp tục chứa dữ liệu cũ nếu vẫn gắn cùng source và không bị xóa, với điều kiện quyền/storage hoạt động đúng.

### Câu 9. Healthcheck pass nhưng ghi dữ liệu thất bại

API trả `/healthz` thành công nhưng request lưu đơn hàng báo EROFS. Có thể coi read-only deployment đã hoàn tất không?

**Đáp án:** Không. Healthcheck chỉ đo endpoint đó; cần kiểm tra cả các đường ghi nghiệp vụ. Đơn hàng phải được ghi vào storage bền vững đúng semantics, không phải rootfs hoặc tmpfs chỉ vì healthcheck pass.

### Câu 10. Tmpfs size và áp lực bộ nhớ

Bạn nâng size tmpfs từ 16 MiB lên 4 GiB để tránh lỗi tệp tạm. Có rủi ro gì?

**Đáp án:** Dung lượng tạm lớn có thể tiêu thụ memory/swap đáng kể, tăng áp lực bộ nhớ và nguy cơ OOM. Cần ước tính workload, giới hạn tài nguyên, cleanup, giám sát và cân nhắc dùng storage khác khi dữ liệu lớn.

### Câu 11. Bind mount RW phá giả định bảo mật

Service đặt `read_only: true` nhưng mount `/var/run/docker.sock` với quyền cho app truy cập. Có thể nói container đã được cô lập an toàn khỏi host không?

**Đáp án:** Không. Truy cập Docker socket thường mang quyền rất mạnh đối với Docker Engine và host. Read-only rootfs không loại bỏ rủi ro từ một mount hoặc API đặc quyền như vậy.

### Câu 12. Vì sao cần profile đối chứng?

Service `api-rw` dùng cùng image và non-root UID với `api`, nhưng có `read_only: false`. `POST /app` thành công ở đối chứng. Điều này chứng minh gì?

**Đáp án:** Phần khác biệt của thử nghiệm là rootfs mount mode, không chỉ ownership của `/app`. Nó giúp chứng minh tác dụng của `read_only: true` bằng một phép thử có kiểm soát, không phải khuyến cáo dùng rootfs writable trong production.

## 22. Checklist triển khai rootfs read-only có kiểm chứng

- [ ] Tôi biết ứng dụng cần ghi **những đường dẫn nào** trong startup, request, healthcheck và shutdown.
- [ ] Tôi phân loại file bất biến, scratch/cache có thể mất, và dữ liệu phải giữ bền vững.
- [ ] `read_only: true` đặt **ở cấp service**, không nhầm với mount `read_only`.
- [ ] Tôi không xem rootfs RO là cách khóa writable volume/bind mount.
- [ ] Tôi dùng **tmpfs đúng target** và có giới hạn size/mode phù hợp với workload.
- [ ] Tôi kiểm tra quyền của non-root UID/GID trên từng tmpfs/volume cần ghi.
- [ ] Tôi không mount trùng target gây che khuất file ứng dụng, secret hoặc runtime socket.
- [ ] Code/binary/config được chuẩn bị ở build/deploy time, không yêu cầu sửa rootfs khi container start.
- [ ] Tôi cấu hình log ra stdout/stderr hoặc storage đã được kiểm soát.
- [ ] Tôi không dùng tmpfs cho database, upload hoặc checkpoint cần giữ sau recreate.
- [ ] Named volume bền vững có backup/restore, ownership và schema migration phù hợp.
- [ ] File config từ host chỉ mount read-only và source được kiểm tra tồn tại/đúng loại.
- [ ] Tôi tránh mount Docker socket/host path nhạy cảm cho app.
- [ ] Tôi kết hợp non-root user, capabilities tối thiểu, network hạn chế và quản lý secrets.
- [ ] Tôi kiểm tra đúng `docker compose config` với project/file/env hiện dùng.
- [ ] Tôi đã áp dụng model mới bằng `up` và kiểm chứng `HostConfig.ReadonlyRootfs` từ runtime.
- [ ] Tôi có negative test xác nhận rootfs **không ghi được** và positive test xác nhận tmpfs **ghi được**.
- [ ] Tôi kiểm tra tmpfs mất dữ liệu sau recreate và volume bền vững có semantics đúng.
- [ ] Healthcheck đạt nhưng vẫn chạy smoke/integration tests cho đường ghi thực.
- [ ] Tôi không in token, password hoặc dữ liệu nhạy cảm vào `config`/`inspect`/logs công khai.
- [ ] Tôi có quy trình thu log/inspect trước cleanup, không xóa volumes ngoài phạm vi được phép.

## 23. Dọn lab và kết luận

### 23.1. Dừng các container của project thử nghiệm

Sau khi đã hoàn thành phép thử và không còn cần inspect container:

```bash
docker compose -p ro-tmpfs-lab --profile compare ps -a
docker compose -p ro-tmpfs-lab --profile compare \
  logs --timestamps --tail=30

# Chỉ dừng/gỡ container và network thuộc project lab đã xác minh
docker compose -p ro-tmpfs-lab --profile compare down
```

Không thêm `--volumes` một cách vô thức. Lab chính không dùng named volume; với project thực hoặc nếu đã mở rộng theo ví dụ `app_data`, `down --volumes` có thể xóa dữ liệu bền vững.

File `app.py`, `Dockerfile` và `compose.yaml` trên host vẫn còn để có thể chạy lại. Tệp `/tmp/tmp-check.txt` trong tmpfs của container đã được gỡ **không được giữ lại** như file host.

### 23.2. Nhìn lại những điều lab đã và chưa chứng minh

| Bằng chứng | Kết luận hợp lệ |
| --- | --- |
| `HostConfig.ReadonlyRootfs=true` | Docker Engine đã cấu hình rootfs của container hiện tại ở chế độ RO |
| `POST /app` trả `APP_WRITE_FAIL` | Đường dẫn rootfs của lab đã bị chặn ghi |
| `POST /tmp` trả `TMP_WRITE_OK` | Tmpfs mount cho phép ghi tạm với UID của ứng dụng |
| `GET /tmp` trước recreate thấy marker | File tạm được ghi và đọc được khi container còn chạy |
| `GET /tmp` sau recreate trả `TMP_MISSING` | Dữ liệu tmpfs không được bảo toàn khi thay container |
| `api-rw` cùng UID ghi `/app` thành công | Rootfs RO thực sự tạo khác biệt so với writable layer |
| Healthcheck HTTP đạt | Endpoint `/healthz` phục vụ được; **chưa** chứng minh mọi nghiệp vụ đúng |

Lab **không chứng minh** một image production bất kỳ tương thích với rootfs RO, không chứng minh secret tuyệt đối an toàn và không chứng minh volume database có backup. Những điều đó cần đánh giá ứng dụng, runtime và quy trình vận hành thực tế.

**Ghi nhớ:** `read_only: true` làm **root filesystem của container** chỉ đọc; nó **không khóa** những mount writable độc lập. Ứng dụng vẫn có thể có `tmpfs` cho dữ liệu có thể mất như `/tmp`, và named volume cho dữ liệu bền vững nếu quyền cho phép. Thiết kế tốt là **chỉ mở đúng đường ghi cần thiết**: code/config bất biến, scratch tạm có giới hạn, state bền vững có backup và secrets được bảo vệ. Sau khi sửa Compose YAML, hãy áp dụng bằng `up` và đối chiếu **`docker inspect`, file thực trong container, negative/positive write tests, healthcheck và hành vi sau recreate** — không chỉ nhìn `config` hoặc một lần start thành công.
