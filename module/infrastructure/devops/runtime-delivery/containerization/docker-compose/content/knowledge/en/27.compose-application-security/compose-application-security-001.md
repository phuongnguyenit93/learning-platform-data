# Chạy tiến trình bằng người dùng phù hợp và hạn chế quyền root

## 1. Vì sao tiến trình trong container không nên mặc định chạy root?

Một ứng dụng nhiều container được khai báo bằng **Docker Compose** thường có API, reverse proxy, database, Redis, worker, healthcheck, biến môi trường, mạng nội bộ, secrets và các volume chứa dữ liệu cần giữ lại. Trong quá trình phát triển, có thể mọi thứ chạy ổn khi API chạy với UID `0` (root) bên trong container. Điều đó **không có nghĩa** đây là lựa chọn an toàn cho môi trường chia sẻ hoặc production.

Ví dụ một lỗi trong API cho phép kẻ tấn công thực thi câu lệnh hoặc ghi tệp. Nếu API chạy root và có quyền ghi vào thư mục chứa cấu hình, tệp bind mount hoặc thư mục dữ liệu, tác động có thể lớn hơn đáng kể so với một tiến trình không có quyền đó. Nếu container còn được cấp `privileged: true`, mount Docker socket hoặc mount thư mục host nhạy cảm, mức độ nguy hiểm tăng lên nữa.

**Nguyên tắc least privilege (đặc quyền tối thiểu)** yêu cầu mỗi service và tiến trình chỉ có **quyền thực sự cần** để hoàn thành nhiệm vụ. Với ứng dụng HTTP bình thường, điều đó thường gồm:

- Chạy bằng một **UID/GID không phải 0**.
- Chỉ có quyền đọc mã nguồn/cấu hình, và chỉ có quyền ghi tại các thư mục dữ liệu cần thiết.
- Không mặc định có các Linux capabilities không sử dụng.
- Không được tùy ý nâng quyền qua executable kiểu setuid.
- Không dùng container đặc quyền cao, host namespace hoặc Docker socket khi không cần.
- Dùng secrets, volumes và network có phạm vi truy cập rõ ràng.

Bài thuộc chương **Bảo mật ứng dụng Compose** của module **DEVOPS_DOCKER_COMPOSE**. Bạn sẽ học cách dùng `USER` trong Dockerfile và `user` trong Compose, phân biệt root bên trong container với Docker Engine rootless, xử lý quyền UID/GID trên bind mount và named volume, rồi thực hành một stack Python API + Redis bằng **non-root runtime, root filesystem read-only, tmpfs và các giới hạn quyền**.

> **Nhận định cần giữ:** chạy non-root là **một lớp phòng vệ**, không biến container thành sandbox tuyệt đối. Người có quyền điều khiển Docker daemon/Engine vẫn có quyền thực hiện những thao tác rất mạnh; phải bảo vệ quyền truy cập Engine độc lập với user trong container.

## 2. Phân biệt root bên trong container, root trên host và rootless Docker

### 2.1. Ba lớp quyền khác nhau

| Khái niệm | Ai/đâu? | Thông thường tác động tới |
|---|---|---|
| `root` trong container | Tiến trình có UID `0` trong không gian user của container | Quyền process và file trong container, capabilities được cấp, quyền trên mount |
| Tài khoản host chạy Docker daemon | Tiến trình `dockerd` trên Docker host | Tạo container, network, volume, mount, cấp quyền cho container |
| Docker rootless mode | Daemon **và** containers chạy trong user namespace dưới tài khoản host không phải root | Giảm rủi ro liên quan daemon/runtime có đặc quyền host |
| `userns-remap` | Remap UID trong container sang UID không đặc quyền trên host; daemon vẫn chạy với quyền root | Giảm quyền của container UID `0` đối với host theo cơ chế mapping |

Một container có `USER 10001` **không có nghĩa Docker daemon đã trở thành rootless**. Ngược lại, bật rootless Engine **không tự thay thế** yêu cầu chạy ứng dụng bằng user phù hợp trong container.

### 2.2. UID 0 không đồng nghĩa mọi quyền host, nhưng vẫn không nên tùy tiện dùng

Linux container thông thường được cách ly bằng namespaces, cgroups, chính sách capabilities/seccomp và filesystem. Vì vậy “root trong container = chắc chắn root toàn bộ host” là cách mô tả quá đơn giản.

Tuy nhiên, root trong container vẫn có thể có nhiều khả năng không cần thiết và có thể thao tác file bind mount theo **các quyền hiệu lực và mapping UID/GID**. Một cấu hình mount/privileged sai có thể làm hậu quả vượt khỏi container.

Các biện pháp giảm quyền cần dùng **đồng thời** chứ không coi một khóa YAML là đủ:

```mermaid
flowchart TD
    App["Ứng dụng / API"]
    User["USER không phải UID 0"]
    FS["Chỉ ghi đúng thư mục<br/>read_only + tmpfs/volume"]
    Cap["cap_drop và<br/>no-new-privileges"]
    Network["Network/ports tối thiểu"]
    Secret["Secrets theo service<br/>không in credential"]
    Engine["Bảo vệ quyền Docker Engine<br/>rootless/userns khi phù hợp"]
    App --> User
    App --> FS
    App --> Cap
    App --> Network
    App --> Secret
    App --> Engine
```

**Mỗi tầng có giới hạn riêng:** `cap_drop` không làm file secret trở nên vô hình; `read_only: true` không ngăn ghi lên volume có quyền write; `USER` không vô hiệu quyền của người đã sở hữu Docker socket.

## 3. Cách Docker chọn user chạy chương trình

### 3.1. Nếu không chỉ định, nhiều image chạy dưới root

Trong Linux container, tiến trình mặc định thường chạy dưới root (UID `0`) nếu image không cấu hình `USER` khác. Nhưng **không được mặc định mọi image đều root**: nhiều official image dùng entrypoint ban đầu có quyền root rồi chuyển sang user riêng, hoặc khai báo `USER` không phải root.

Xem cấu hình **image**, không suy từ tên:

```bash
docker image inspect python:3.12-alpine \
  --format '{{json .Config.User}}'
```

Kết quả có thể là chuỗi rỗng, `root`, một username hoặc một UID; chuỗi rỗng trong image Linux thường có nghĩa default runtime user là root.

Sau khi có container:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .Config.User}}'
```

Và xem **user thực sự bên trong**:

```bash
docker compose exec api id
docker compose exec api python -c "import os; print('uid=',os.getuid(),'gid=',os.getgid())"
```

`.Config.User` cho biết cấu hình lúc tạo container; `id` cho thấy UID/GID của tiến trình được thực thi. Nếu entrypoint tự `su`/`gosu`/`su-exec` sang user khác thì **PID 1 và các process con có thể không đồng nhất** với user trong metadata. Khi cần, kiểm tra cây process bằng công cụ có trong image.

### 3.2. USER trong Dockerfile: mặc định an toàn được đóng vào image

```dockerfile
FROM python:3.12-alpine

RUN addgroup -S -g 10001 app \
    && adduser -S -D -u 10001 -G app app

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
```

Ý nghĩa:

1. `RUN` tạo một user/group riêng **khi build image**.
2. `COPY --chown` bảo đảm app đọc được những file được cấp quyền theo mục đích.
3. `USER 10001:10001` đặt user/group mặc định cho các chỉ thị chạy sau nó và tiến trình runtime.
4. `CMD` dùng dạng exec-list, không cần shell wrapper trung gian để khởi động ứng dụng.
5. Server lắng nghe cổng **8000** bên trong container, không bắt buộc process có quyền bind một privileged port.

**Lưu ý Dockerfile:** `USER` còn ảnh hưởng tới các lệnh `RUN` sau nó. Nếu cần cài OS package bằng root khi build, hãy thực hiện trước khi chuyển sang non-root. Đừng bật lại `USER root` ở cuối Dockerfile chỉ vì một bước build chưa được sắp xếp tốt.

### 3.3. user trong Compose: ghi đè user mặc định của image

```yaml
services:
  api:
    build: .
    user: "10001:10001"
```

`services.api.user` đặt user cho tiến trình service khi tạo container, **ghi đè** `USER` mặc định của image. Dùng dạng numeric dễ kiểm tra UID/GID trong môi trường nhiều image. Dạng username như `user: app` cũng hợp lệ nếu image có user đó.

**Không coi việc ghi đè là vô hại:** nếu image cần một entrypoint root để `chown` volume, tạo thư mục runtime hoặc drop quyền đúng cách, ép `user: "10001:10001"` ngay từ đầu có thể khiến entrypoint **thất bại**.

### 3.4. Thứ tự ưu tiên cần nhớ

| Nơi cấu hình | Ví dụ | Tác động |
|---|---|---|
| Dockerfile | `USER 10001:10001` | Mặc định của image cho runtime |
| Compose service | `user: "10001:10001"` | Ghi đè USER của image khi tạo service container |
| Lệnh one-off/debug | `docker compose run --user 0 api ...` | Ghi đè user cho **lần chạy đó** nếu người gọi có quyền Engine |
| Entrypoint bên trong | `su-exec app ...` hoặc cơ chế tương tự | Có thể đổi user thực tế của child process |
| Docker Engine rootless/userns | Cấu hình daemon | Mapping quyền host/container, **không đồng nghĩa** thay user của app |

Nếu quyền Docker Engine không được kiểm soát, một người vẫn có thể chạy container mới bằng user khác. `user: "10001"` là **mặc định vận hành và lớp giảm thiểu**, không phải chính sách ACL chống lại Docker administrator.

## 4. Chọn UID/GID và xử lý quyền file

### 4.1. UID/GID số là yếu tố quyết định trên Linux

Linux filesystem quyết định quyền bằng **numeric UID/GID** và mode/ACL; tên `app` là cách diễn giải theo `/etc/passwd` và `/etc/group` trong container.

Ví dụ:

```text
Container:
  app -> UID 10001 / GID 10001
  app.py -> owner 10001:10001, mode 0644

Process:
  UID 10001, GID 10001 -> đọc app.py được
  UID 0 trong cùng container -> có thể có thêm quyền, tùy mount/capabilities
```

Kiểm tra:

```bash
docker compose exec api id
docker compose exec api ls -ln /app/app.py
```

`ls` phải có trong image để chạy lệnh thứ hai. Với image distroless, hãy dùng phương pháp ứng dụng hoặc Docker inspect phù hợp thay vì giả định có shell/`ls`.

### 4.2. Quyền thực thi, quyền đọc và quyền ghi là ba việc khác nhau

| Tình huống | Quyền cần thiết |
|---|---|
| Python đọc script `/app/app.py` | Read trên file, execute/traverse trên thư mục cha |
| Chạy binary `/app/server` | Execute trên binary và traverse đường dẫn |
| Ghi upload vào `/data/uploads` | Write và execute/traverse trên thư mục đích |
| Đọc secret `/run/secrets/db_password` | Read file theo UID/GID/group/ACL thực tế |
| Tạo file tạm `/tmp/cache.tmp` | Write/traverse trên mount `/tmp` |
| Bind cổng 8000 | Không mặc định cần quyền root chỉ để bind cổng cao |

Nếu một chương trình `permission denied` sau khi chuyển sang non-root, không nên quay lại `user: root` ngay lập tức. Hãy xác định **file nào/operation nào** thiếu quyền và cấp đúng quyền nhỏ nhất.

### 4.3. Bind mount sử dụng quyền của nguồn host

Ví dụ:

```yaml
volumes:
  - type: bind
    source: ./config
    target: /app/config
    read_only: true
    bind:
      create_host_path: false
```

`read_only: true` bảo vệ hướng ghi từ container vào mount, nhưng **không tự cấp quyền đọc** cho UID 10001. Nếu host file `./config/app.yml` chỉ readable bởi host UID khác và môi trường không map quyền thích hợp, app non-root có thể vẫn bị từ chối đọc.

Trên Linux host native, UID/GID của file host thường có liên hệ trực tiếp với identity bên trong container nếu không dùng user namespace remapping. Docker Desktop và Rootless mode có cơ chế chia sẻ/mapping quyền khác, cần kiểm tra thực tế thay vì đoán từ một con số ở máy phát triển.

**Không chữa lỗi bằng** `chmod -R 777 ./config`. Cách đó cấp quyền rộng vượt nhu cầu. Phương án tốt hơn là file source có quyền đọc cho đúng user/group, ACL khi phù hợp, hoặc đóng config không nhạy cảm vào image.

### 4.4. Named volume cũng cần ownership phù hợp

```yaml
services:
  api:
    user: "10001:10001"
    volumes:
      - app_data:/data

volumes:
  app_data: {}
```

Named volume tồn tại độc lập với writable layer container. Tuy nhiên non-root **không mặc nhiên ghi được** vào mọi volume mới/đã tồn tại. Quyền thực tế phụ thuộc ownership/mode tại mount, dữ liệu được copy-up lần đầu, image, volume driver, user namespace và lịch sử volume.

Với image tự build, có thể tạo/chown thư mục mong muốn **trước khi chuyển USER**:

```dockerfile
RUN mkdir -p /data && chown 10001:10001 /data
USER 10001:10001
```

Cách này thường giúp trường hợp volume mới/được khởi tạo từ nội dung image, nhưng **không sửa quyền của một volume cũ** đã có ownership khác. Nếu cần điều chỉnh dữ liệu có thật, phải kiểm tra backup và thực hiện migration quyền có kiểm soát, **không tự xóa volume**.

### 4.5. group_add khi cần dùng nhóm file chung

Một số image cần quyền đọc file thuộc nhóm chuyên biệt. Compose có thể thêm nhóm:

```yaml
services:
  api:
    image: your-api-image:approved
    user: "10001:10001"
    group_add:
      - "20001"
```

Điều này chỉ có ích khi file/mount thực sự cho **GID 20001** quyền cần thiết. Thêm group chỉ để “thử cho hết lỗi” có thể vô tình cấp quyền vào nhiều file khác cùng group.

Với rootless Engine hoặc `userns-remap`, numeric UID/GID bên trong và trên host có thể được ánh xạ khác nhau. Đừng tự áp dụng một lệnh `chown -R 10001:10001` vào thư mục host production khi chưa biết daemon mode, ACL và tác động tới dữ liệu.

## 5. Bảo vệ hệ thống với nhiều lớp giới hạn quyền

### 5.1. cap_drop: bớt Linux capabilities không cần

Quyền Linux root có thể được chia thành **capabilities** như `NET_ADMIN`, `SYS_ADMIN` và `NET_BIND_SERVICE`. Docker mặc định cấp một tập capabilities hạn chế; với API đơn giản, có thể tiếp tục loại bỏ chúng.

```yaml
services:
  api:
    image: your-api-image:approved
    user: "10001:10001"
    cap_drop:
      - ALL
```

`cap_drop: [ALL]` hữu ích khi process chỉ xử lý HTTP thông thường trên cổng cao, kết nối network outbound và đọc/ghi file đã được cấp phép. Nhưng **không phải mọi workload đều chạy được** với tập capabilities rỗng; test hành vi thực trước khi áp dụng.

Nếu thật sự cần một capability cụ thể, đánh giá yêu cầu rồi dùng `cap_add` một cách **hạn chế**:

```yaml
services:
  specialized:
    image: reviewed-image:tag
    cap_drop:
      - ALL
    cap_add:
      - NET_BIND_SERVICE
```

Đây là **mẫu khái niệm**, không phải mặc định nên dùng cho API. Với ứng dụng web, cách an toàn hơn thường là **listen port 8000 trong container** và để Docker publish host port mong muốn, tránh phải xin quyền bind privileged port bên trong. Quy tắc privileged port phụ thuộc kernel/sysctl của môi trường, nên không khẳng định mọi Linux container luôn cần `NET_BIND_SERVICE` khi bind dưới 1024.

**Không dùng** `cap_add: [SYS_ADMIN]` như biện pháp chữa lỗi permission thông thường. `SYS_ADMIN` rất rộng và không phù hợp cho web app thông dụng.

### 5.2. no-new-privileges chống việc tăng quyền lúc exec

```yaml
services:
  api:
    security_opt:
      - no-new-privileges:true
```

Trên Linux, tùy chọn này yêu cầu process không thể đạt thêm đặc quyền qua một số cơ chế thực thi chương trình như setuid/file capabilities. Nó **không** xóa quyền file đã có, không tự bật rootless daemon, và không biến một process được chạy sẵn là root thành non-root.

Nên kết hợp `no-new-privileges` với `USER` non-root và `cap_drop` khi ứng dụng cho phép.

### 5.3. read_only: true bảo vệ root filesystem

```yaml
services:
  api:
    read_only: true
```

`read_only: true` làm filesystem gốc của container ở chế độ **chỉ đọc**. Khi process bị khai thác, việc sửa trực tiếp script/config thuộc root filesystem sẽ khó hơn. Nhưng:

- Nó không cấm process ghi vào **volume hoặc tmpfs được mount riêng và có quyền write**.
- Ứng dụng cần ghi cache/temp/log file có thể báo lỗi nếu không cấp vùng ghi phù hợp.
- Nó không thay thế bảo vệ database, secrets, network hay Docker Engine.
- Nếu một service cần sửa file tại thư mục rootfs, nên thiết kế lại nơi đặt dữ liệu thay vì tắt read-only ngay.

### 5.4. tmpfs cho những thư mục phải ghi tạm

Một API non-root cần tạo file tạm nhưng không cần giữ dữ liệu đó qua restart có thể dùng:

```yaml
services:
  api:
    read_only: true
    tmpfs:
      - /tmp:mode=700,uid=10001,gid=10001,size=16m
```

`tmpfs` là mount tạm thời, có thể ghi theo quyền đã đặt, dữ liệu **không tồn tại bền vững** sau khi container bị dừng/xóa. Với lab Linux:

- `uid=10001,gid=10001` đặt owner phù hợp với tiến trình non-root.
- `mode=700` chỉ cho owner có quyền thông thường trong thư mục.
- `size=16m` giới hạn kích thước mount tạm cho ví dụ.
- Nếu app còn cần `/run`, cache hay Unix socket ở nơi khác, hãy đánh giá và mở **đúng** đường dẫn cần thiết, không tắt `read_only` toàn bộ để chữa mọi lỗi.

Trên môi trường/container runtime khác nhau, cần xác minh cụ thể những tùy chọn mount hỗ trợ. Không dùng tmpfs cho dữ liệu cần backup hoặc tồn tại sau recreate.

### 5.5. pids_limit và resource constraints

```yaml
services:
  api:
    pids_limit: 128
    mem_limit: 128m
    cpus: 0.50
```

Chúng giúp giới hạn ảnh hưởng của process fork không kiểm soát hoặc tiêu thụ tài nguyên quá mức theo khả năng Engine. Đây **không phải** biện pháp thay thế non-root; giới hạn quá thấp cũng có thể làm ứng dụng/healthcheck thất bại.

Khi scale `api=3`, các giới hạn thường áp dụng **cho từng container**. Cần tính tổng tài nguyên của nhóm, không coi `mem_limit` của một container là ngân sách cho cả service.

### 5.6. privileged: true và Docker socket là những rủi ro lớn

Tránh với web app:

```yaml
services:
  api:
    image: your-api-image:approved
    privileged: true                 # Phản ví dụ
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock  # Phản ví dụ
```

`privileged: true` mở rất nhiều khả năng đặc quyền cho container. Mount Docker socket có thể cho tiến trình quyền điều khiển Docker Engine, bao gồm tạo container và gắn filesystem host tùy quyền daemon.

**Chạy API non-root nhưng cấp Docker socket vẫn có thể là cấu hình nguy hiểm.** UID khác 0 trong container không tự tạo một ranh giới bảo mật mạnh khi process có quyền truy cập một API quản trị mạnh.

Cũng nên tránh tùy tiện:

- `network_mode: host` và `pid: host` khi không cần.
- `devices` cho thiết bị host nhạy cảm.
- Bind mount `/` hoặc thư mục hệ thống host vào container.
- `security_opt: ["seccomp=unconfined"]` hoặc tắt AppArmor/SELinux mà không có đánh giá rủi ro.
- `userns_mode: host` chỉ để vượt qua lỗi ownership, vì có thể làm thay đổi đặc tính cô lập user namespace.
- Gắn Docker Engine API socket vào container CI/test không đáng tin.

## 6. Chọn user phù hợp theo từng service, không áp dụng đồng loạt

Một Compose stack có thể gồm nhiều image với kỳ vọng khác nhau.

| Loại service | Mẫu chọn user | Điểm cần kiểm tra |
|---|---|---|
| API tự build bằng Python/Node/Go | Dùng `USER` non-root rõ ràng trong Dockerfile, Compose `user` nếu cần kiểm soát thêm | Port, owner mã, thư mục temp/upload, healthcheck |
| Worker/queue consumer | Non-root là mục tiêu bình thường | Đọc secret, ghi checkpoint/volume, ngừng job an toàn |
| Nginx/Apache official image | Image có thể có mô hình master/worker riêng, hoặc biến thể unprivileged | Port, PID file, cache/temp path, config; đừng ép UID bất kỳ |
| PostgreSQL/Redis official image | Tôn trọng entrypoint và user/permission setup của image | Named volume, chown lúc init, quyền data directory |
| Migration job | User/tool phù hợp, DB credential riêng có quyền DDL cần thiết | Không cho API runtime quyền DDL rộng |
| Debug container | Chạy user ít quyền và cấp capability tối thiểu | Không mount Docker socket/host root, không đọc secrets vô cớ |

**Đừng** đặt một anchor YAML `user: "10001:10001"` rồi áp vào tất cả service. Một PostgreSQL image cần khởi tạo/chown data directory khác với một Python API chỉ đọc source code. Thử đổi user ở các service có state phải được thực hiện có kế hoạch và kiểm chứng file ownership.

### 6.1. Image cần quyền root lúc init nhưng app không cần root lúc phục vụ

Có những image dùng entrypoint ban đầu có quyền cao hơn để tạo thư mục, chỉnh ownership hoặc bind vào cổng đặc biệt, rồi chuyển xuống một user chuyên dụng trước khi chạy daemon. Trong trường hợp đó, đặt `user` không phải root tại Compose có thể làm hỏng bước init.

Hai hướng hợp lý:

1. Chọn biến thể **unprivileged image** được cung cấp và kiểm thử bởi nhà phát hành.
2. Tạo **custom Dockerfile/entrypoint** phân chia setup build-time hoặc init-time có kiểm soát, sau đó chạy process chính non-root.

Không tự coi container cần root vô thời hạn chỉ vì một script init từng dùng `chown`.

### 6.2. Healthcheck cũng phải chạy được với quyền hiện hành

Một healthcheck dạng:

```yaml
healthcheck:
  test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).close()"]
```

sử dụng chương trình có trong image và quyền của môi trường container. Nếu probe cần đọc một file secret chỉ root có quyền hoặc cố ghi log vào `/var/log` khi rootfs read-only, container có thể bị đánh dấu `unhealthy` **mặc dù API vẫn phục vụ được một số request**.

Hãy thiết kế probe **read-only và nhẹ**, kiểm tra đúng endpoint/cổng container; không chạy lệnh `chmod`/`chown` hoặc migration trong healthcheck để “sửa” permission.

## 7. Secrets: non-root phải đọc được nhưng không được cấp quá rộng

### 7.1. Secret được cấp theo service

```yaml
services:
  api:
    image: your-api-image:approved
    user: "10001:10001"
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
```

Compose gắn secret vào container được cấp quyền, thường tại `/run/secrets/api_token` trên Linux. Những service khác không tự có file đó chỉ vì ở cùng network hoặc cùng project.

**Không in nội dung secret** qua HTTP endpoint, `docker compose logs`, healthcheck output hay lệnh debug chụp cấu hình. `docker compose config` không nên được xem là lệnh an toàn tuyệt đối để đăng output lên hệ thống công cộng khi cấu hình có biến nhạy cảm được nội suy.

### 7.2. Bẫy file-backed secrets khi chạy non-root

Compose Specification có cú pháp `uid`, `gid` và `mode` cho secret long syntax. Nhưng theo Docker Docs, khi secret có nguồn `file:` trong Docker Compose local, nó được cấp bằng **bind mount**; việc remap `uid`/`gid`/`mode` có thể **không được thực hiện**, đặc biệt không thể dựa vào những khóa đó để chữa quyền của source file.

Ví dụ dễ gây kỳ vọng sai:

```yaml
services:
  api:
    image: your-api-image:approved
    user: "10001:10001"
    secrets:
      - source: api_token
        uid: "10001"
        gid: "10001"
        mode: 0400

secrets:
  api_token:
    file: ./secrets/api_token.txt
```

**Đừng khẳng định** file trong container chắc chắn thành owner 10001/mode 0400 chỉ nhờ đoạn trên. Hãy kiểm tra permission thực và bảo vệ file nguồn ở host/secret source phù hợp.

Khi app non-root báo `PermissionError` đọc secret, giải pháp là chọn cơ chế cấp secret và UID/GID/ACL phù hợp trong môi trường thực. Không sửa thành `chmod 777` cho password thật và cũng không nhét password trực tiếp vào `environment` chỉ để bỏ qua cơ chế file.

### 7.3. Secret từ biến môi trường là một khả năng Compose riêng

Docker Compose còn có source secret từ biến môi trường host, tùy phiên bản/runtime:

```yaml
secrets:
  api_token:
    environment: DEMO_TOKEN
```

Tài liệu Docker lưu ý khả năng triển khai `uid`/`gid`/`mode` của long syntax có khác biệt giữa secret từ `environment` và `file` trong local Compose. Đây là lý do cần kiểm tra bản Compose, hành vi runtime và quyền người dùng thực tế.

Không mặc định biến host này an toàn trong mọi runner: nó có thể lộ qua shell history, log, crash report hoặc hệ quản lý CI nếu xử lý sai. Với hệ thống production, dùng secret manager và cơ chế cấp phát phù hợp hơn.

## 8. Lab tự chứa: Python API chạy UID 10001 với quyền giới hạn

Lab minh họa một Compose stack hai service:

- **api**: Python HTTP server **non-root**, root filesystem read-only, chỉ có tmpfs để ghi file tạm; cap_drop ALL và no-new-privileges; đọc config bind mount read-only và secret file.
- **cache**: Redis official image có named volume để duy trì dữ liệu; **không ép Redis dùng user 10001** vì image có cơ chế quyền riêng.
- Chỉ API publish host port trên **loopback** `127.0.0.1:18080`; Redis chỉ kết nối qua network nội bộ.
- Healthcheck API kiểm tra readiness có truy cập được config, secret, Redis và tmpfs mà **không lộ secret**.

**Mục tiêu đo được:** PID 1 và lệnh `id` hiển thị UID/GID 10001, API trả HTTP 200, Python ghi được file tạm `/tmp`, **không ghi được vào `/app`**, config bind mount chỉ đọc, API đọc được demo secret, Redis có thể hoạt động dưới quyền phù hợp với image.

Đây là lab **Linux containers** trên Engine thử nghiệm, không dùng trên production. Cần Docker Compose V2/Engine hỗ trợ các trường bảo mật được dùng; trên runtime khác, phải kiểm tra hành vi cụ thể.

### 8.1. Chuẩn bị cấu trúc thư mục

Tạo workspace thực hành riêng:

```text
nonroot-compose-lab/
├── compose.yaml
├── Dockerfile
├── app.py
├── .dockerignore
├── config/
│   └── message.txt
└── secrets/
    └── demo_token.txt
```

Trên Bash/Zsh:

```bash
mkdir -p config secrets
printf 'demo config\n' > config/message.txt
printf '%s' 'token-for-lab-only' > secrets/demo_token.txt
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path config, secrets
Set-Content -Path config/message.txt -Value 'demo config' -Encoding Ascii
Set-Content -Path secrets/demo_token.txt -Value 'token-for-lab-only' -NoNewline -Encoding Ascii
```

**Không dùng token thật.** Nếu bạn đưa lab vào Git repository, bảo đảm tệp `secrets/demo_token.txt` bị ignore và không được đẩy lên remote. Trên Linux host thông thường, file demo được tạo với quyền đọc cho UID 10001 theo mount nếu `umask` mặc định cho phép; một môi trường dùng ACL nghiêm ngặt có thể cần cấp quyền đọc đúng cách. Bước kiểm tra sau sẽ giúp phát hiện khác biệt.

Nội dung `.dockerignore`:

```dockerignore
.git
__pycache__/
*.pyc
secrets/
.env
```

Không sao chép secret vào image. Tệp config có thể được bind mount read-only trong lab; Dockerfile chỉ copy `app.py`.

### 8.2. Dockerfile: tạo user từ lúc build

```dockerfile
FROM python:3.12-alpine

RUN addgroup -S -g 10001 app \
    && adduser -S -D -u 10001 -G app app

WORKDIR /app

COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001

EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
```

Điểm cần chú ý:

- Việc tạo user/group diễn ra khi build; app không cần gọi `adduser` khi container start.
- `COPY --chown` xác định owner ngay trong image.
- `USER` chuyển tiến trình mặc định sang UID/GID 10001.
- Cổng `8000` tránh phụ thuộc đặc quyền listen port thấp trong nhiều môi trường.
- Image Python Alpine đã có `python`, cho phép viết healthcheck bằng thư viện chuẩn mà không cài curl.
- Không cài package bằng root ở runtime.

### 8.3. app.py: chỉ công bố kết quả kiểm tra, không in secret

```python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

CONFIG_PATH = Path("/app/config/message.txt")
SECRET_PATH = Path("/run/secrets/demo_token")
TEMP_PATH = Path("/tmp/lab-status.txt")


def redis_ping():
    with socket.create_connection(("cache", 6379), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        data = conn.recv(64)
        if not data.startswith(b"+PONG"):
            raise RuntimeError("unexpected redis response")


def verify_access():
    # Chỉ kiểm tra khả năng đọc, không trả nội dung token.
    config_message = CONFIG_PATH.read_text(encoding="utf-8").strip()
    secret_present = bool(SECRET_PATH.read_bytes())

    # Tmpfs được phép ghi dù root filesystem là read-only.
    TEMP_PATH.write_text("runtime-ok\n", encoding="utf-8")
    temp_ok = TEMP_PATH.read_text(encoding="utf-8").strip() == "runtime-ok"

    redis_ping()

    return {
        "uid": os.getuid(),
        "gid": os.getgid(),
        "config": config_message,
        "secret_readable": secret_present,
        "tmp_writable": temp_ok,
        "cache": "PONG",
    }


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = (json.dumps(payload) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/live":
            self.respond(200, {"alive": True})
            return

        if self.path not in ("/ready", "/whoami"):
            self.respond(404, {"error": "not_found"})
            return

        try:
            result = verify_access()
        except (OSError, RuntimeError) as exc:
            print(
                "[ACCESS] check failed: " + type(exc).__name__,
                flush=True,
            )
            self.respond(503, {"ready": False})
            return

        if self.path == "/ready":
            self.respond(200, {"ready": True})
        else:
            self.respond(200, result)


print("[START] non-root app on :8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Vì sao mã này phù hợp cho bài bảo mật?**

- `os.getuid()` và `os.getgid()` chứng minh tiến trình thực sự không là UID 0.
- Config được đọc từ bind mount **read-only**.
- Secret chỉ được kiểm tra **đã đọc được hay chưa**; nội dung token không xuất hiện trong HTTP response/log.
- File trong `/tmp` có thể được ghi nhờ tmpfs dành riêng cho UID 10001.
- Redis được kiểm tra qua tên service `cache` trong Docker network, không cần publish cổng Redis.
- `/live` nhẹ, khác `/ready`: khi secret/config/Redis/tmpfs không sẵn sàng, readiness trả 503.
- Đây chỉ là demo: endpoint `/whoami` để xem UID/GID không nên công bố rộng trong production; hệ thật cần giới hạn thông tin chẩn đoán và có monitoring thích hợp.

### 8.4. compose.yaml: khóa quyền ở nhiều lớp

```yaml
name: nonroot-compose-lab

services:
  cache:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  api:
    build:
      context: .
    user: "10001:10001"
    init: true

    # Giảm quyền runtime.
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    pids_limit: 128
    mem_limit: 128m

    # Chỉ /tmp được ghi; rootfs và config đều chỉ đọc.
    tmpfs:
      - /tmp:mode=700,uid=10001,gid=10001,size=16m
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
        bind:
          create_host_path: false

    # Secret cấp riêng cho API.
    secrets:
      - demo_token

    ports:
      - "127.0.0.1:18080:8000"

    depends_on:
      cache:
        condition: service_healthy

    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=3).close()"
      interval: 5s
      timeout: 4s
      retries: 3
      start_period: 10s

volumes:
  cache_data: {}

secrets:
  demo_token:
    file: ./secrets/demo_token.txt
```

Phân tích theo mục đích:

| Khai báo | Ý nghĩa chính |
|---|---|
| `user: "10001:10001"` | Ghi đè USER image để tránh API chạy UID 0 |
| `cap_drop: [ALL]` | Bỏ Linux capabilities không dùng cho API HTTP đơn giản |
| `security_opt: no-new-privileges:true` | Hạn chế cơ hội đạt thêm đặc quyền khi thực thi chương trình |
| `read_only: true` | Root filesystem của API chỉ đọc |
| `tmpfs /tmp` | Cho UID/GID 10001 một vùng ghi tạm, giới hạn kích thước |
| `config` bind read-only | App đọc config, không sửa nguồn host từ container |
| `secrets: [demo_token]` | Cấp secret demo cho API, không cấp cho Redis |
| `ports 127.0.0.1:18080:8000` | Chỉ publish API trên loopback của Docker host |
| `depends_on cache: service_healthy` | Đợi Redis khỏe lúc startup, không bảo đảm mãi mãi |
| `cache_data` | Dữ liệu Redis riêng, không xóa khi chỉ rebuild API |
| `mem_limit`, `pids_limit` | Giới hạn tác động tài nguyên theo container |
| `init: true` | Hỗ trợ forwarding signals/reaping child processes, **không** tự giảm quyền root |

**Không ép `cache` dùng user API.** Redis image có entrypoint và quy tắc quyền riêng đối với `/data`. Đây là ví dụ cho nguyên tắc chọn user **theo từng service** thay vì dùng một anchor chung cho cả stack.

### 8.5. Preflight: đúng Engine, đúng model, đúng dữ liệu demo

Trong thư mục `nonroot-compose-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 90
docker compose ps
```

`--wait` và `--wait-timeout` phụ thuộc phiên bản Compose. Nếu CLI chưa hỗ trợ, dùng `docker compose up -d --build` rồi quan sát `docker compose ps` và health log.

Nếu API không healthy, kiểm tra:

```bash
docker compose logs --tail=100 api
docker compose logs --tail=80 cache
```

**Lỗi secret file không đọc được** là một tình huống xác minh hữu ích, không phải lý do để chuyển API trở lại root ngay. Hãy xem permission của nguồn secret và mapping UID/GID theo runtime.

### 8.6. Xác minh tiến trình non-root và cấu hình container

```bash
docker compose exec api id
docker compose exec api python -c "import os; print('uid=',os.getuid(),'gid=',os.getgid())"
```

Dự kiến:

```text
uid=10001(app) gid=10001(app) ...
uid= 10001 gid= 10001
```

Dòng đầu tùy công cụ `id` trong image và danh sách supplementary groups; điều quan trọng là **UID/GID số không phải 0**.

Xem metadata của container với Bash/Zsh:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format 'User={{.Config.User}} ReadOnly={{.HostConfig.ReadonlyRootfs}}'
docker inspect "$(docker compose ps -q api)" \
  --format 'CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}'
```

Kỳ vọng `User` là `10001:10001`, `ReadOnly=true` và metadata phản ánh `ALL`/`no-new-privileges` theo khả năng Engine. Giá trị JSON có thể khác về chữ hoa/thường/cách chuẩn hóa; cần đọc ý nghĩa chứ không so sánh cứng chuỗi.

Trên PowerShell:

```powershell
$id = docker compose ps -q api
docker inspect $id --format 'User={{.Config.User}} ReadOnly={{.HostConfig.ReadonlyRootfs}}'
```

### 8.7. Gọi HTTP và kiểm tra quyền đọc các nguồn

Nếu Docker Engine là local và cổng loopback được publish về máy đang thực hành:

```bash
curl -i http://127.0.0.1:18080/live
curl -i http://127.0.0.1:18080/ready
curl -i http://127.0.0.1:18080/whoami
```

Một phản hồi minh họa của `/whoami`:

```json
{
  "uid": 10001,
  "gid": 10001,
  "config": "demo config",
  "secret_readable": true,
  "tmp_writable": true,
  "cache": "PONG"
}
```

Đây là **kết quả kỳ vọng**, không phải số liệu đo thật. Nếu `ready=false`, xem log và kiểm tra quyền file, tmpfs mount, Redis health. **Không** in nội dung token để debug.

Với remote Docker context, cổng `127.0.0.1:18080` thuộc **Docker host từ xa**; có thể thử endpoint từ bên trong API:

```bash
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/whoami', timeout=4).read().decode().strip())"
```

### 8.8. Kiểm chứng root filesystem không thể ghi

Lệnh sau **được kỳ vọng thất bại** vì `/app` thuộc root filesystem read-only:

```bash
docker compose exec -T api python -c "from pathlib import Path; Path('/app/should-not-exist.txt').write_text('test')"
```

Kết quả thường là Python traceback với `OSError: [Errno 30] Read-only file system` (loại errno có thể khác tùy mount/permission). **Đây là pass cho mục tiêu giới hạn ghi**, không phải lý do tắt `read_only`.

Ngược lại, test ghi vùng tạm:

```bash
docker compose exec -T api python -c "from pathlib import Path; p=Path('/tmp/ok.txt'); p.write_text('ok'); print(p.read_text())"
```

Dự kiến in:

```text
ok
```

Kiểm chứng config mount read-only:

```bash
docker compose exec -T api python -c "from pathlib import Path; Path('/app/config/message.txt').write_text('tampered')"
```

Lệnh **phải thất bại** với quyền read-only. Kiểm tra lại file `config/message.txt` trên host; nội dung demo ban đầu không được phép thay đổi bởi request ghi từ container.

**Giới hạn cần nhớ:** ngay cả khi rootfs read-only, tiến trình vẫn có thể ghi vào `/tmp` hoặc một volume writable được cấp. Đó là hành vi thiết kế, không phải bypass mặc định.

### 8.9. Quan sát secret có đọc được mà không lộ nội dung

Để xem metadata file secret (không xem giá trị):

```bash
docker compose exec api python -c "from pathlib import Path; p=Path('/run/secrets/demo_token'); s=p.stat(); print('uid',s.st_uid,'gid',s.st_gid,'mode',oct(s.st_mode & 0o777))"
```

Sau đó chỉ kiểm tra đọc file thành công:

```bash
docker compose exec api python -c "from pathlib import Path; print('secret_readable',bool(Path('/run/secrets/demo_token').read_bytes()))"
```

Không gọi `cat /run/secrets/demo_token` trong log CI hoặc hội thoại hỗ trợ. Nếu file mode quá hạn chế với UID 10001, điều chỉnh chính sách **file nguồn/secret mechanism** hợp lệ, không ép application chạy root chỉ vì một tệp.

Ở Docker Compose file-backed secrets, hãy nhớ thuộc tính `uid/gid/mode` trên secret long syntax có thể không remap như kỳ vọng. Với token thật, yêu cầu secret source có kiểm soát, file permissions/ACL đúng và cơ chế rotation riêng.

### 8.10. Kiểm tra health và dữ liệu Redis

```bash
docker compose ps
docker compose logs --tail=50 cache
docker compose exec cache redis-cli ping
```

Dự kiến Redis trả:

```text
PONG
```

Redis có named volume `cache_data` và không cần share quyền ghi với UID 10001 của API. Non-root API chỉ truy cập Redis qua **network protocol**, không mount raw Redis data directory.

Nếu Redis dừng sau startup, API `/ready` có thể về 503 và healthcheck trở thành unhealthy, nhưng Docker **không tự restart API chỉ vì unhealthy**. Đây là một phân biệt giữa **permission confinement**, **service health** và **application retry**.

### 8.11. Dọn dẹp an toàn

```bash
docker compose down
```

`down` thường dừng/xóa container và network, **giữ named volume** `cache_data`. Nếu đổi Compose project name hoặc Docker context, có thể thấy volume khác; không coi đó là việc non-root làm mất dữ liệu.

Lệnh sau **không dùng nếu cần giữ dữ liệu**:

```bash
docker compose down -v
```

`down -v` có thể xóa named volume. Không dùng nó để sửa lỗi UID/GID, secret không đọc được hoặc healthcheck thất bại.

## 9. Những tình huống thường phải điều chỉnh khi bỏ quyền root

### 9.1. API cần ghi upload hoặc log

Nếu ứng dụng cần ghi upload bền vững, `tmpfs /tmp` không phù hợp. Hãy cấp một mount dữ liệu cụ thể:

```yaml
services:
  api:
    user: "10001:10001"
    read_only: true
    volumes:
      - uploads:/app/uploads

volumes:
  uploads: {}
```

Đây là mẫu cấu trúc, cần kiểm chứng owner/mode `/app/uploads` trong image và volume thật. Đừng để app ghi file upload vào `/app` rồi tắt rootfs read-only cho toàn bộ container.

Với log, ưu tiên ghi **stdout/stderr** để Docker logging driver thu nhận. Không tạo thư mục log writable rộng nếu không thật sự cần.

### 9.2. Service dùng Nginx chính thức không tự chạy với UID 10001

Có một số image Nginx/Apache khởi động entrypoint hoặc master process với kỳ vọng quyền cụ thể để tạo PID file, cache/temp directory hoặc bind cổng. Ép user UID10001 có thể tạo:

```text
permission denied: /var/cache/nginx
permission denied: /run/nginx.pid
bind() to 0.0.0.0:80 failed
```

Hướng xử lý là chọn **unprivileged image** hoặc cấu hình Nginx port 8080, PID/temp path có quyền phù hợp, và chỉ cấp đúng thư mục ghi cần thiết. Không thêm `privileged: true` hoặc `cap_add: SYS_ADMIN` như giải pháp thuận tiện.

### 9.3. PostgreSQL/Redis báo permission denied ở volume

Khi image database có init script điều chỉnh ownership, đặt `user: 10001` ở Compose có thể khiến nó không `chown` được PGDATA hoặc thư mục AOF. Điều tra:

1. User/entrypoint mặc định của **đúng image tag**.
2. Owner/mode dữ liệu trong volume, có database thật hay chưa.
3. Docker Engine chạy rootless/userns-remap hay không.
4. Cấu hình volume driver và bind mount source.
5. Phương án khởi tạo quyền một lần được vendor/tool hỗ trợ.

Đừng xóa named volume để che lỗi. Database có dữ liệu cần backup và migration ownership cẩn thận; không chạy `chown -R` mù quáng trên hệ thống production.

### 9.4. Healthcheck thất bại sau khi bật read_only

Một ứng dụng có thể chạy được nhưng healthcheck dùng shell script ghi `/tmp`, `/var/run` hoặc `/var/log`, rồi báo `permission denied`. Hãy sửa probe để không có side effect hoặc cấp tmpfs **đúng đường dẫn thật sự cần**.

Không nên chạy healthcheck như root nếu server non-root chỉ để khiến một check sai hết lỗi. Tín hiệu readiness nên phản ánh khả năng phục vụ **với đúng quyền app sử dụng**.

### 9.5. File secret trên host có mode 0600

Một file-backed secret thuộc host user khác và mode `0600` có thể không được UID 10001 đọc qua mount. Không thể suy từ `mode: 0440` trong Compose rằng quyền file bind mount sẽ tự đổi đúng ý.

Hướng xử lý: chọn secret source/scope phù hợp, áp dụng ACL hoặc quyền nhóm có kiểm soát, hoặc dùng cơ chế Compose khác được phiên bản hỗ trợ. **Không cấp world-write**, không đổi app thành root như giải pháp mặc định, không log giá trị secret khi thử.

### 9.6. Docker rootless có quyền file khác Docker rootful

Trong rootless mode, mapping UID/GID giữa host và container không giống rootful Engine. Chẳng hạn, container UID 0 có thể ánh xạ tới UID người chạy daemon rootless trên host, còn non-root container UID ánh xạ vào subordinate UID range.

Do đó, một bind mount đọc được khi app dùng UID 0 trong rootless container có thể **không đọc được** khi đổi sang UID 10001. Kiểm tra `docker context show`, daemon security options, tài liệu mapping UID/GID và ACL của host. Không tự giải quyết bằng `userns_mode: host` hoặc cấp quyền rộng cho mọi người.

## 10. Bảng chẩn đoán quyền và bảo mật

| Triệu chứng | Giả thuyết đầu tiên | Cách kiểm tra/khắc phục |
|---|---|---|
| `id` báo `uid=0(root)` | Dockerfile thiếu USER, hoặc Compose/entrypoint ghi đè | Xem Dockerfile, `services.user`, `docker inspect .Config.User`, process thực |
| File code không đọc được sau đổi user | `COPY` owner/mode sai hoặc thư mục cha thiếu execute | Dùng `COPY --chown`, kiểm tra UID/GID/mode |
| App không tạo được file trong `/app` | Root filesystem `read_only: true` | Chỉ cấp writable path có mục đích qua tmpfs/volume |
| `/tmp` không ghi được | Tmpfs chưa mount, UID/GID/mode sai | Kiểm tra `tmpfs`, user runtime và mount |
| Bind config báo `PermissionError` | Source host chỉ đọc được với UID/GID khác | Kiểm tra ACL/mapping, cấp read cho đúng user/group |
| Secret file không đọc được | File-backed secret bind mount không remap UID/mode như kỳ vọng | Xem metadata file trong container, nguồn secret, ACL |
| API chạy root vì host port 80 | Nhầm host published port với container listener | Listen 8000 trong container; publish 80/8080 theo khả năng host |
| Thêm `cap_drop: ALL` làm app lỗi | App cần capability thật hoặc helper phụ thuộc quyền | Điều tra syscall/capability, chỉ `cap_add` mục cần đã phê duyệt |
| `no-new-privileges` chặn helper setuid | Helper đang dựa vào privilege escalation | Thiết kế lại quy trình; không tắt option vô điều kiện |
| Nginx không tạo PID/cache file | Path rootfs read-only/UID không có quyền | Chuyển PID/temp path phù hợp hoặc dùng image unprivileged |
| PostgreSQL không init được volume | Image entrypoint cần ownership đúng | Giữ entrypoint/user vendor phù hợp, sửa volume có kế hoạch |
| Rootless bind mount sai ownership | UID/GID mapping khác rootful | Kiểm tra Rootless/userns mapping và host ACL |
| Healthcheck báo unhealthy sau hardening | Probe thiếu quyền hoặc ghi file không cần thiết | Đọc `State.Health.Log`, sửa probe theo quyền thực |
| CPU/RAM ổn nhưng process fork quá nhiều | Chưa có giới hạn PIDs hoặc giới hạn quá cao | `pids_limit`, monitoring và cấu hình ứng dụng |
| Đã dùng `USER` non-root nhưng container có Docker socket | Một API quản trị mạnh đã được cấp qua mount | Loại bỏ socket; phân quyền Engine; không coi USER là sandbox đủ |
| `docker compose config` hợp lệ nhưng app vẫn lỗi | Compose validate cú pháp, không test quyền/mount runtime | Chạy lab, inspect, exec, endpoint và healthcheck thật |
| `down -v` khiến DB trống | Named volume bị xóa | Khôi phục backup; không dùng -v khi sửa permission |

### 10.1. Lệnh quan sát ít phá dữ liệu

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 api
docker compose logs --tail=80 cache
docker compose exec api id
```

Kiểm tra health log bằng Bash/Zsh:

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .State.Health}}'
```

Nếu container không được tạo vì lỗi mount/secrets, `docker compose ps -q api` có thể rỗng; trước hết đọc output `docker compose up` và `ps -a`, không chạy inspect với ID rỗng.

### 10.2. Cách điều tra theo từng lớp

```mermaid
flowchart TD
    Fail["App non-root lỗi"]
    User{"Process thực sự<br/>UID/GID nào?"}
    Image["Dockerfile USER,<br/>Compose user, entrypoint"]
    Path{"Lỗi ở path nào?"}
    Owner["Đọc/ghi/traverse,<br/>UID/GID, ACL, mount"]
    Type{"Loại mount?"}
    Bind["Bind: kiểm tra source host<br/>và userns mapping"]
    Volume["Volume: owner dữ liệu<br/>không xóa volume"]
    Tmp["tmpfs: uid/gid/mode"]
    Rootfs["Rootfs read_only:<br/>chọn writable path"]
    Cap{"Báo Operation not permitted<br/>hay lỗi capability?"}
    Limit["Kiểm tra cap_drop,<br/>seccomp, no-new-privileges"]
    Done["Cấp quyền tối thiểu,<br/>test lại đúng nghiệp vụ"]
    Fail --> User
    User -->|"Sai"| Image
    User -->|"Đúng"| Path
    Path --> Owner --> Type
    Type -->|"bind"| Bind --> Cap
    Type -->|"named volume"| Volume --> Cap
    Type -->|"tmpfs"| Tmp --> Cap
    Type -->|"rootfs"| Rootfs --> Cap
    Cap -->|"Có"| Limit --> Done
    Cap -->|"Không"| Done
```

Bắt đầu từ **lỗi thực tế**, không cấp quyền rộng bằng thử-sai. Phân biệt `EACCES` do mode/ACL, `EROFS` do read-only filesystem, `EPERM` do capability/security policy và `ENOENT` do path chưa tồn tại.

## 11. Checklist trước khi bật non-root và giới hạn root trong Compose

1. **Biết image đang chạy là gì**: tag/digest, Dockerfile `USER`, entrypoint và runtime user thật.
2. **Chọn UID/GID non-root rõ ràng** cho API/worker tự quản lý; tránh UID 0 nếu không cần.
3. **Đặt quyền file từ lúc build** bằng `COPY --chown` hoặc `RUN chown` tại path cần thiết, không chuyển root ở runtime.
4. **Không ép cùng UID cho mọi service**, nhất là PostgreSQL, Redis, Nginx có entrypoint setup riêng.
5. **Phân biệt Dockerfile USER và Compose user**; Compose có thể ghi đè default image.
6. **Kiểm tra bind mount host ACL/mapping** trước khi chỉnh quyền; rootless/userns có khác biệt.
7. **Giữ rootfs chỉ đọc khi ứng dụng hỗ trợ**; tách thư mục writable sang tmpfs hoặc volume có phạm vi.
8. **Chỉ cấp Linux capabilities cần thiết**; thử `cap_drop: [ALL]` cho HTTP app đơn giản, không cho `SYS_ADMIN` bừa bãi.
9. **Bật `no-new-privileges` khi tương thích** để hạn chế privilege escalation.
10. **Không dùng `privileged: true`**, host PID, Docker socket hay mount host root cho API thông thường.
11. **Giữ cổng container không đặc quyền** như 8000; host port mapping xử lý riêng.
12. **Cấp secrets theo service** và xác minh quyền file thật khi chạy non-root.
13. **Không log secret**, không gắn credential vào Dockerfile hoặc đưa lên repository.
14. **Healthcheck chạy được dưới quyền ứng dụng**; không sửa ownership trong probe.
15. **Giới hạn CPU/RAM/PIDs hợp lý**, nhưng đo ảnh hưởng hiệu năng và startup thực tế.
16. **Kiểm chứng hành vi runtime**: `id`, inspect, test đọc config/secret, test ghi tmpfs và từ chối ghi rootfs.
17. **Không làm mất dữ liệu** bằng `down -v` hoặc chown hàng loạt volume có dữ liệu thật.
18. **Kiểm tra Docker context và quyền Engine**; non-root app không thay việc bảo vệ daemon/host.
19. **Đối với release**, thử image và Compose hardening đúng environment, không suy từ `config --quiet` là đủ.
20. **Có kế hoạch rollback cấu hình** và logging quan sát nếu một quyền bị bỏ gây lỗi nghiệp vụ.

## 12. Bài tập tự kiểm tra

### Câu 1 — Dockerfile đã USER, Compose có cần user không?

Dockerfile cuối có `USER 10001:10001`, nhưng Compose service không khai báo `user`. App có nhất thiết chạy root không?

**Đáp án:** Không. Dockerfile `USER` là default runtime của image; nếu không bị ghi đè bởi Compose/CLI hoặc entrypoint, app sẽ chạy UID/GID 10001. Compose `user` hữu ích khi cần kiểm soát/ghi đè rõ ràng, nhưng không phải điều kiện duy nhất để chạy non-root.

### Câu 2 — Compose user ghi đè image

Image có `USER 10001:10001`. Compose khai báo `user: "0:0"`. PID 1 được chạy với user nào theo container config?

**Đáp án:** Compose `user: "0:0"` ghi đè USER mặc định của image lúc tạo container. Sau đó entrypoint có thể tự đổi user, nên cần quan sát process thực tế; khai báo trên là bước làm **mất mục tiêu non-root**.

### Câu 3 — Bind mount ro có tự cấp quyền đọc không?

App chạy UID10001, bind mount `./config:/app/config:ro`; host file chỉ readable bởi UID khác. `ro` có bảo đảm app đọc được không?

**Đáp án:** Không. `ro` chỉ chặn ghi qua mount; quyền đọc vẫn tuân theo mode/ACL/UID mapping. Cần cấp read/traverse cho identity thực tế, không dùng `chmod 777`.

### Câu 4 — chmod 777 có phải giải pháp tốt không?

API non-root không tạo được file trong named volume. Bạn định chạy `chmod -R 777` trên volume data production. Cách này có nên dùng không?

**Đáp án:** Không. Nó cấp quyền rộng và có thể gây rủi ro dữ liệu. Kiểm tra owner/mode/mapping, tạo thư mục với đúng UID/GID hoặc migration quyền được kiểm soát và có backup.

### Câu 5 — Root filesystem read-only nhưng /tmp vẫn ghi được

Compose có `read_only: true` và `tmpfs: ["/tmp:mode=700,uid=10001,gid=10001"]`. App ghi được vào `/tmp` có nghĩa read_only thất bại không?

**Đáp án:** Không. `read_only` áp dụng cho root filesystem; tmpfs là mount riêng được cấp phép write. Đó chính là cách tách vùng ghi tối thiểu.

### Câu 6 — Cap_drop ALL cho API

Một API Python chỉ bind cổng 8000, đọc config, ghi tmpfs và gọi Redis bằng TCP. Có nên thử `cap_drop: [ALL]` không?

**Đáp án:** Có thể. Những thao tác đó thường không cần Linux capabilities đặc biệt; cần chạy thử thực tế. Không dùng cách này như cam kết mọi image/driver đều tương thích.

### Câu 7 — no-new-privileges có thay UID 0 không?

Service chạy `user: "0:0"` nhưng có `security_opt: ["no-new-privileges:true"]`. App đã trở thành non-root chưa?

**Đáp án:** Chưa. `no-new-privileges` hạn chế đạt thêm đặc quyền khi exec; nó không thay UID của process đã được khởi động bằng root. Cần chọn `USER`/`user` phù hợp.

### Câu 8 — Vì sao không ép PostgreSQL chạy UID10001?

Bạn dùng image PostgreSQL official có named volume, sau đó gắn `user: "10001:10001"` vì API cũng dùng số này. DB báo không thể khởi tạo PGDATA. Bài học là gì?

**Đáp án:** Mỗi image có yêu cầu entrypoint/ownership riêng. Không áp dụng một UID chung toàn stack; cần theo tài liệu image và kiểm tra dữ liệu/volume, không xóa database.

### Câu 9 — Secret mode trên local Compose

Một file-backed secret được khai báo `mode: 0400` và `uid: "10001"`. Có thể chắc chắn Compose đã remap owner/mode cho non-root không?

**Đáp án:** Không. Local Compose cấp file-backed secret bằng bind mount; tài liệu nêu các tùy chọn `uid/gid/mode` có hạn chế khi source là file. Cần kiểm tra metadata/permission thực và chọn cơ chế cấp secret phù hợp.

### Câu 10 — Rootless Docker khác Dockerfile USER

Bạn đặt `USER 10001` trong image API. Docker Engine đã tự trở thành rootless daemon chưa?

**Đáp án:** Chưa. Dockerfile USER chỉ chọn identity của process trong container. Rootless mode là cấu hình riêng của Docker daemon và user namespace; chúng có thể bổ trợ nhau.

### Câu 11 — Vì sao không mount Docker socket dù API non-root?

API chạy UID10001 nhưng được cấp `/var/run/docker.sock` và quyền đọc/ghi socket đó. Đây có phải app đã an toàn vì không chạy root không?

**Đáp án:** Không. Socket có thể cấp quyền điều khiển Docker Engine, là khả năng rất mạnh. Cần loại bỏ mount hoặc thiết kế một proxy/API bị giới hạn đúng quyền, đồng thời quản lý quyền Engine.

### Câu 12 — Port nào nên listen trong container?

API cần phục vụ host ở port 80. Có cần chạy Python bằng root bên trong container để bind port 80 không?

**Đáp án:** Không bắt buộc. API có thể listen cổng cao như `8000` trong container, rồi dùng Compose `ports: ["80:8000"]` nếu host/daemon cho phép publish; phải bảo vệ cổng host và kiểm tra chính sách môi trường.

### Câu 13 — Một healthcheck bị EROFS

Sau khi bật `read_only: true`, healthcheck shell script thử ghi `/var/log/probe.log` nên thất bại. Phản ứng đúng?

**Đáp án:** Sửa probe để kiểm tra readiness mà không ghi file, hoặc cấp vùng writable tối thiểu khi thực sự cần. Không đổi healthcheck sang root hay tắt read_only vô điều kiện.

### Câu 14 — Tăng replica, quyền có chia sẻ tự động không?

Service API chạy UID10001 và có một named volume `app_data:/data`. Scale `api=3`. Có tự bảo đảm ba process ghi đồng thời an toàn vào volume không?

**Đáp án:** Không. UID/GID giúp kiểm soát quyền đọc/ghi; nó không cung cấp transaction, locking hay concurrent filesystem semantics. Dữ liệu dùng chung cần thiết kế đồng bộ phù hợp.

### Câu 15 — Khi nào phải xem thêm user namespace mapping?

App UID10001 đọc được bind mount trên Engine rootful nhưng gặp PermissionError trên Docker rootless. Có thể kết luận Docker Compose tự đổi `USER` không?

**Đáp án:** Không. Cần kiểm tra UID/GID mapping ở rootless/userns-remap và file ACL của host. Compose user có thể giữ nguyên trong container trong khi quyền host mount khác đi.

---

## Tài liệu tham khảo

- [Docker Docs — Building best practices: USER và UID/GID](https://docs.docker.com/build/building/best-practices/)
- [Docker Docs — Dockerfile USER instruction](https://docs.docker.com/reference/dockerfile/#user)
- [Docker Docs — Container specification: user, cap_drop, read_only, tmpfs, security_opt](https://docs.docker.com/reference/compose-file/container-spec/)
- [Docker Docs — Services: các thuộc tính Compose được hỗ trợ](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Running containers: user và filesystem](https://docs.docker.com/engine/containers/run/)
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/)
- [Docker Docs — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/)
- [Docker Docs — Rootless UID/GID mapping](https://docs.docker.com/engine/security/rootless/uid-gid-mapping/)
- [Docker Docs — Docker Engine security và daemon attack surface](https://docs.docker.com/engine/security/)
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Docs — Manage secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Compose secrets: file source và environment source](https://docs.docker.com/reference/compose-file/secrets/)

**Ghi nhớ:** với service API/worker bình thường, hãy đặt **non-root UID/GID** từ Dockerfile `USER` và, khi cần, Compose `user`; chuẩn bị file ownership đúng từ lúc build, chỉ cấp writable path tối thiểu qua tmpfs/volume, giảm Linux capabilities, bật `no-new-privileges` và tránh `privileged`/Docker socket. Kiểm tra quyền thật của **bind mount, named volume và file-backed secrets**, đặc biệt khi dùng Docker rootless hoặc user namespace remapping. Đừng đổi mọi image database sang cùng UID, đừng chữa PermissionError bằng `chmod 777` và đừng xóa volume để sửa quyền. Một cấu hình bảo mật tốt phải được **đo bằng UID thực tế, quyền file, kết quả healthcheck và các thao tác ghi bị từ chối**, không chỉ là YAML hợp lệ.
