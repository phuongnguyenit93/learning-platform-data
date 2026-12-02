# Thiết lập working_dir, user và init theo nhu cầu tiến trình

## 1. Ba thuộc tính điều khiển cách một service chạy

Trong **Docker Compose**, service không chỉ định nghĩa image, cổng, network hay volume. Mỗi service còn có thể điều chỉnh **ngữ cảnh thực thi** của tiến trình bên trong container:

- `working_dir`: tiến trình bắt đầu làm việc ở **thư mục nào trong container**.
- `user`: tiến trình chạy với **danh tính người dùng/nhóm nào trong container**.
- `init`: Docker có đặt một **tiến trình init nhỏ làm PID 1** để chuyển tiếp tín hiệu và thu gom tiến trình con đã kết thúc hay không.

Ba thuộc tính này nằm **trực tiếp dưới từng service** trong `compose.yaml`:

```yaml
services:
  worker:
    image: alpine:3.21
    working_dir: /tmp
    user: "10001:10001"
    init: true
    command: ["sleep", "3600"]
```

Chúng phục vụ các nhu cầu khác nhau. `working_dir` giải quyết đường dẫn tương đối, `user` giải quyết quyền của tiến trình, còn `init` giúp quản lý vòng đời của cây tiến trình. **Chúng không thay thế nhau:** đổi thư mục không cấp quyền ghi; chạy non-root không tự sửa ownership của volume; bật init không biến một ứng dụng thành service có healthcheck hoặc cơ chế retry.

Trong chương **Khai báo service** của module **DEVOPS_DOCKER_COMPOSE**, bài này giúp bạn lựa chọn ba giá trị phù hợp khi xây dựng stack nhiều container có service, network, volume, biến môi trường, healthcheck và secrets. Những quyết định tưởng nhỏ này ảnh hưởng trực tiếp tới khả năng tái tạo môi trường phát triển/kiểm thử, dữ liệu bền vững và việc dừng ứng dụng sạch sẽ.

### Mục tiêu sau bài học

Bạn cần có khả năng:

1. Giải thích thứ tự kế thừa và ghi đè giữa Dockerfile, image và Compose đối với thư mục làm việc và user.
2. Chọn `working_dir` phù hợp cho ứng dụng sử dụng đường dẫn tương đối.
3. Chọn `user` không có quyền thừa, đồng thời chuẩn bị quyền cho bind mount, named volume, file cấu hình và secrets.
4. Hiểu PID 1, tín hiệu dừng, zombie process và trường hợp nên bật `init: true`.
5. Xác minh hành vi thực tế bằng `docker compose config`, `exec`, `logs` và công cụ quan sát tiến trình.

## 2. Vị trí trong Compose Specification và sự khác nhau với Dockerfile

Dockerfile mô tả **cách tạo image và các giá trị mặc định được đóng gói trong image**. Compose mô tả **cách chạy container của một service**; một vài trường trong Compose có thể ghi đè những giá trị mặc định từ image.

| Nhu cầu | Trong Dockerfile | Trong Compose | Ý nghĩa |
|---|---|---|---|
| Thư mục làm việc | `WORKDIR /app` | `working_dir: /workspace` | Compose ghi đè thư mục làm việc mặc định khi chạy container. |
| Danh tính tiến trình | `USER app` | `user: "10001:10001"` | Compose ghi đè user/group mặc định của image. |
| Lệnh chạy chính | `CMD ["python", "app.py"]` | `command: ["python", "app.py"]` | Compose có thể ghi đè lệnh mặc định. |
| Điểm vào tiến trình | `ENTRYPOINT [...]` | `entrypoint: [...]` | Thay đổi cách tiến trình chính được khởi tạo. |
| Init nhỏ làm PID 1 | Không phải chỉ thị Dockerfile tương ứng trực tiếp | `init: true` | Yêu cầu runtime gắn init vào cây tiến trình của container. |

Ví dụ một image có Dockerfile:

```dockerfile
FROM python:3.12-slim
WORKDIR /opt/app
USER 10001:10001
CMD ["python", "-m", "http.server", "8000"]
```

Nếu service chỉ khai báo:

```yaml
services:
  demo:
    build: .
```

tiến trình mặc định kế thừa `WORKDIR /opt/app` và `USER 10001:10001` từ image. Nếu Compose thêm `working_dir: /tmp` và `user: "20000:20000"`, các giá trị đó áp dụng cho **container của service** nhưng **không sửa lại các lớp image**.

Ngược lại, việc thêm `working_dir` vào Compose không làm các lệnh `RUN` hay `COPY` trong Dockerfile đổi đường dẫn build. Để cấu hình công đoạn build, sử dụng các chỉ thị Dockerfile thích hợp.

Một cách đọc đúng:

```mermaid
flowchart TD
    Dockerfile["Dockerfile<br/>WORKDIR, USER, CMD, ENTRYPOINT"]
    Image["Image chứa các giá trị mặc định"]
    Compose["services.worker<br/>working_dir, user, init"]
    Engine["Docker Engine tạo container"]
    PID["PID 1: init nhỏ nếu bật init"]
    App["Tiến trình chính chạy với<br/>cwd và UID/GID đã chọn"]
    Dockerfile --> Image
    Image --> Engine
    Compose --> Engine
    Engine --> PID
    PID --> App
```

Nếu không bật init, tiến trình được image/Compose khởi chạy có thể trực tiếp mang PID 1 trong namespace PID của container. Sơ đồ trên minh họa trường hợp `init: true`.

## 3. `working_dir`: thư mục hiện hành của tiến trình

### 3.1. Cú pháp và tác dụng

```yaml
services:
  api:
    image: python:3.12-slim
    working_dir: /app
    command: ["python", "main.py"]
```

`working_dir: /app` đặt **current working directory (cwd)** cho tiến trình trong container. Khi Python mở `main.py` theo đường dẫn tương đối, nó tìm trong `/app`, không phải thư mục chứa `compose.yaml` trên host.

Docker có thể tạo thư mục làm việc nếu nó chưa tồn tại khi container được tạo; nhưng **việc thư mục tồn tại không bảo đảm user chạy ứng dụng có quyền ghi vào thư mục đó**. Trên Linux, quyền ghi vẫn phụ thuộc owner, group, mode và cơ chế mount.

### 3.2. Phân biệt bốn loại đường dẫn thường bị nhầm

Giả sử cấu trúc dự án:

```text
inventory/
├── compose.yaml
└── api/
    ├── Dockerfile
    └── main.py
```

Một service có:

```yaml
services:
  api:
    build:
      context: ./api
    working_dir: /app
    volumes:
      - ./api:/app
    command: ["python", "main.py"]
```

| Đường dẫn | Thuộc phạm vi | Ý nghĩa |
|---|---|---|
| `./api` trong `build.context` | Máy/thư mục nguồn phía build | Build context dùng để đọc Dockerfile và tài nguyên build. |
| `./api` ở phần đầu `volumes` | Thư mục nguồn bind mount | Thư mục dự án được mount từ phía host/runtime; với remote Engine phải kiểm tra giới hạn đường dẫn. |
| `/app` trong `volumes` | Filesystem container | Điểm mount nơi source xuất hiện trong container. |
| `/app` trong `working_dir` | Filesystem container | Nơi tiến trình bắt đầu thực thi; không tự mount source code vào đây. |
| `main.py` trong `command` | Đường dẫn tương đối trong container | Được giải quyết dựa trên cwd `/app`. |

Nếu bỏ `volumes` và image cũng không có `/app/main.py`, đặt `working_dir: /app` **không làm xuất hiện tệp main.py**. Image phải chứa tệp thông qua Dockerfile hoặc bạn phải mount nó vào container.

### 3.3. Khi nào nên ghi đè WORKDIR từ image?

- Một image đa dụng chạy nhiều tác vụ tại các thư mục khác nhau, chẳng hạn lệnh kiểm thử ở `/workspace/tests`.
- Một service cần chạy script theo đường dẫn tương đối từ thư mục đã mount.
- Một container dùng cùng image nhưng mỗi service thao tác trên một thư mục riêng.
- Một công cụ CLI trong container luôn phải chạy từ root của workspace.

Nếu image ứng dụng đã khai báo `WORKDIR` phù hợp, thường có thể **để Compose kế thừa**. Việc tùy tiện ghi đè thư mục có thể làm hỏng đường dẫn tương đối của script, config hoặc entrypoint mà image dựa vào.

### 3.4. Kiểm tra working directory thật

```bash
docker compose config --quiet
docker compose up -d
docker compose exec api pwd
docker compose exec api sh -c 'pwd; ls -la'
```

Các lệnh `exec` trên giả định service `api` đang chạy và image có `pwd`/`sh`. Image tối giản hoặc distroless có thể không chứa shell; khi đó dùng công cụ có sẵn trong image, hoặc kiểm tra metadata container qua Docker.

Bạn cũng có thể dùng tùy chọn `-w` cho **một lệnh exec cụ thể**, không làm thay đổi cấu hình service:

```bash
docker compose exec -w /tmp api pwd
```

Lệnh này cho biết cwd của **lệnh exec**, không có nghĩa tiến trình chính đã đổi cwd từ `/app` sang `/tmp`.

## 4. `user`: danh tính chạy của tiến trình

### 4.1. Cú pháp và cách kế thừa

```yaml
services:
  api:
    image: python:3.12-slim
    user: "10001:10001"
```

`user` ghi đè danh tính mặc định do image xác định qua `USER`. Trên Linux containers, các hình thức thường dùng gồm:

```yaml
services:
  by_name:
    image: some-image-with-app-user
    user: app

  by_uid:
    image: alpine:3.21
    user: "10001"

  by_uid_gid:
    image: alpine:3.21
    user: "10001:10001"
```

Đoạn trên là ví dụ **cú pháp**, không phải stack ba service cần chạy chung. Với `user: app`, user tên `app` phải tồn tại trong cơ sở dữ liệu user của image/container. Với UID/GID dạng số, kernel sử dụng ID số; ứng dụng yêu cầu lookup tên user, thư mục home hoặc shell login có thể gặp vấn đề nếu image không chứa bản ghi `/etc/passwd` phù hợp.

Một image có thể đã cấu hình user không phải root. Nếu không đặt `user` trong Compose, hãy kiểm tra image đó trước khi quyết định ghi đè.

### 4.2. Vì sao thường chọn non-root?

Chạy ứng dụng với UID không phải 0 giúp giảm quyền hạn của tiến trình bên trong container so với chạy bằng root, nhất là khi ứng dụng bị khai thác hoặc vô tình sửa nhầm tệp hệ thống trong container. Tuy vậy, **`user` không phải ranh giới bảo mật đầy đủ**: quyền thật còn phụ thuộc Docker daemon, host mounts, capabilities, namespace mapping, network và chính sách triển khai.

Những giá trị cần cân nhắc:

| Cấu hình | Hành vi | Cân nhắc |
|---|---|---|
| Không đặt `user` | Kế thừa `USER` từ image; nếu image không khai báo thì thường là root | Kiểm tra cấu hình image, đừng mặc định mọi image đều chạy root. |
| `user: app` | Dùng tài khoản tên `app` trong image | Cần user tồn tại và có quyền thư mục. |
| `user: "10001:10001"` | Chạy dưới UID 10001, GID 10001 | Phù hợp môi trường kiểm soát bằng numeric ID; kiểm tra volume/secret và ứng dụng có cần lookup user. |
| `user: "0:0"` | Chạy root trong container | Chỉ dùng khi có nhu cầu hợp lệ; có thể tạo file root-owned trên bind mount. |

Trên Linux, UID/GID trong container được dùng trong việc kiểm tra quyền của filesystem; nhưng trong Docker Desktop, rootless Docker hoặc user namespace mapping, cách ánh xạ với host có thêm lớp ảo hóa. Vì thế không nên suy ra chắc chắn quyền file trên host chỉ từ con số `id -u` trong container.

### 4.3. Tương tác với bind mount và named volume

Xét cấu hình:

```yaml
services:
  worker:
    image: alpine:3.21
    user: "10001:10001"
    working_dir: /work
    volumes:
      - ./project:/work
    command: ["sleep", "3600"]
```

Nếu `./project` trên host không cho UID/GID tương ứng ghi, tiến trình có thể đọc được tệp nhưng khi tạo file sẽ gặp `Permission denied`. `working_dir: /work` chỉ chọn cwd; **nó không thực hiện `chmod` hoặc `chown`**.

Với named volume, cũng cần kiểm tra owner/mode tại đường dẫn mount. Volume mới, volume đã tồn tại hoặc mount được khởi tạo từ filesystem của image có thể cho kết quả quyền khác nhau; không được giả định rằng `user: "10001:10001"` sẽ tự động có quyền ghi.

Những cách xử lý tùy tình huống:

1. **Chuẩn bị ownership trong image** nếu đường dẫn thuộc image và bạn kiểm soát Dockerfile: tạo thư mục, cấp quyền cần thiết, rồi mới `USER` non-root.
2. **Chuẩn bị quyền thư mục host** một cách có kiểm soát trước khi bind mount; đối chiếu UID/GID, quyền nhóm và nền tảng đang chạy.
3. **Dùng shared group** trong những tình huống nhiều service cần cùng truy cập dữ liệu; có thể cân nhắc `group_add` và ownership/group permissions.
4. **Khởi tạo volume bằng thao tác quản trị riêng** khi thật sự cần; tránh sửa quyền bằng `chmod -R 777` hoặc luôn chạy ứng dụng dưới root.
5. **Giảm phạm vi ghi:** nếu container chỉ đọc source/config, dùng mount `:ro` và cấp một thư mục ghi riêng cho logs, cache hoặc dữ liệu ứng dụng.

Ví dụ image chuẩn bị sẵn quyền cho UID 10001:

```dockerfile
FROM python:3.12-slim

RUN groupadd --gid 10001 appgroup \
    && useradd --uid 10001 --gid 10001 --create-home appuser \
    && mkdir -p /opt/app /var/lib/myapp \
    && chown -R 10001:10001 /opt/app /var/lib/myapp

WORKDIR /opt/app
COPY --chown=10001:10001 app.py ./app.py
USER 10001:10001
CMD ["python", "app.py"]
```

Ví dụ này minh họa **mẫu cấu hình Dockerfile**, giả định `app.py` đã tồn tại và có logic ứng dụng. `RUN` chuẩn bị thư mục trong lúc build; `USER` thiết lập mặc định runtime. Khi mount một bind mount hoặc volume bên ngoài lên `/opt/app` hoặc `/var/lib/myapp`, quyền của nội dung được mount vẫn cần kiểm tra riêng.

### 4.4. UID/GID theo môi trường phát triển

Trên một số máy Linux, người dùng muốn tệp do container tạo trên bind mount có ownership phù hợp với user của host. Có thể nội suy UID/GID từ môi trường:

```yaml
services:
  dev:
    image: alpine:3.21
    working_dir: /workspace
    user: "${APP_UID:-10001}:${APP_GID:-10001}"
    volumes:
      - ./workspace:/workspace
    command: ["sleep", "3600"]
```

Trên Bash, người dùng có thể tự đặt:

```bash
export APP_UID="$(id -u)"
export APP_GID="$(id -g)"
docker compose config --quiet
docker compose up -d
```

Hoặc khai báo `APP_UID`/`APP_GID` trong tệp cấu hình phát triển cục bộ. Đây là **biến phục vụ nội suy Compose**, không nhất thiết trở thành biến môi trường bên trong container. Không dùng mặc định này để khẳng định nó sẽ hoạt động hệt nhau trên Windows, macOS, rootless hoặc remote Docker Engine.

Nếu thư mục trên host không tồn tại, người vận hành nên tạo và kiểm soát quyền của nó **trước khi chạy**. Việc runtime tự tạo thư mục mount có thể để lại ownership không mong muốn.

### 4.5. Tác động đến secrets, config và healthcheck

- **Secrets/configs:** service chạy non-root cần quyền đọc các file được mount vào container, ví dụ `/run/secrets/db_password`. Docker Compose có các tùy chọn quyền file trong cú pháp dài của secrets/configs, nhưng mức hỗ trợ thay đổi theo loại nguồn và nền tảng. Với nguồn secret là file local được mount, đừng giả định mọi tùy chọn đổi UID/GID đều được áp dụng như mong đợi; hãy xác minh quyền truy cập thực tế.
- **Healthcheck:** nếu healthcheck cần đọc file, chạy chương trình hoặc kết nối tài nguyên bị giới hạn quyền, việc đổi user của service có thể khiến healthcheck thất bại. Kiểm tra bằng `docker compose ps` và `docker inspect` rồi xử lý quyền cụ thể.
- **Cổng mạng:** ứng dụng chạy non-root có thể bị hạn chế bind cổng thấp trong một số cấu hình Linux; nên cân nhắc để ứng dụng lắng nghe cổng không đặc quyền như 8080 bên trong container, sau đó dùng `ports` để publish cổng host theo nhu cầu.
- **Khởi tạo dữ liệu:** các image database có entrypoint cần quyền thực hiện thao tác khởi tạo/đổi ownership trước khi hạ quyền. Ghi đè `user` một cách mù quáng có thể làm startup thất bại. Đọc hướng dẫn của image, nhất là PostgreSQL, MySQL và các image có bước khởi tạo.

Lưu ý thêm: mật khẩu trong `environment` không tự được bảo vệ bởi `user`. Hãy quản lý secrets theo cách phù hợp, tránh đưa secret vào Dockerfile, Git hay output kiểm tra cấu hình được chia sẻ.

## 5. `init`: quản lý PID 1, signal và tiến trình con

### 5.1. PID 1 trong container có gì đặc biệt?

Trong một Linux container, tiến trình có **PID 1** trong PID namespace đóng vai trò đầu mối quản lý một số tín hiệu và tiến trình con. Khác với nhiều tiến trình thông thường, hành vi xử lý mặc định của một số tín hiệu ở PID 1 có quy tắc đặc biệt; ứng dụng không được lập trình xử lý tín hiệu có thể không dừng như mong đợi.

Một vấn đề khác là **zombie process**: tiến trình con đã kết thúc nhưng thông tin trạng thái của nó vẫn chờ tiến trình cha gọi `wait()` để thu hồi. Nếu tiến trình cha thoát và tiến trình con được nhận làm con nuôi, PID 1 cần thực hiện việc thu gom thích hợp. Những ứng dụng tạo nhiều subprocess có thể phát sinh vấn đề này nếu PID 1 không xử lý.

### 5.2. Bật init cho một service

```yaml
services:
  worker:
    image: alpine:3.21
    init: true
    command: ["sleep", "3600"]
```

Khi `init: true`, runtime đặt một **init nhỏ** làm PID 1 của container. Với Docker Engine thông thường, cơ chế này dựa trên `docker-init`/Tini. Init giúp:

- Chuyển tiếp tín hiệu dừng tới tiến trình con chính.
- Thu gom (reap) các tiến trình con đã kết thúc và được nhận làm con nuôi, tránh tích lũy zombie.
- Cải thiện vòng đời tiến trình khi container chạy công cụ CLI, worker hoặc ứng dụng tự sinh các subprocess.

Sơ đồ khái niệm:

```mermaid
flowchart TD
    Stop["docker compose stop<br/>Docker Engine gửi SIGTERM"]
    Init["PID 1: docker-init / Tini"]
    App["PID 2: tiến trình ứng dụng"]
    Child["Tiến trình con của ứng dụng"]
    Reap["Thu gom tiến trình con đã kết thúc"]
    Stop --> Init
    Init -->|"Forward signal"| App
    App --> Child
    Child -->|"Exit; khi được nhận làm con nuôi"| Reap
    Init --> Reap
```

PID cụ thể của ứng dụng không nhất thiết luôn là 2; sơ đồ chỉ minh họa vai trò PID 1 và cây tiến trình.

### 5.3. `init: true` không tự sửa mọi lỗi dừng ứng dụng

Init **không** thay cho:

- Handler `SIGTERM` và logic shutdown sạch của chính ứng dụng.
- Việc truyền tín hiệu đúng trong script entrypoint nhiều lớp.
- `healthcheck` và `depends_on` để kiểm soát readiness/dependency.
- Chính sách `restart` khi tiến trình thoát.
- Cơ chế chạy migration, bootstrap database hoặc các init container chuyên biệt của hệ thống điều phối.

Đặc biệt, nếu `command` dùng shell wrapper:

```yaml
services:
  bad_example:
    image: alpine:3.21
    init: true
    command: ["sh", "-c", "sleep 3600"]
```

init thường chuyển tín hiệu tới **shell trực tiếp**, nhưng shell không phải lúc nào cũng chuyển tiếp tín hiệu đầy đủ tới tiến trình `sleep` con. Có thể cải thiện bằng `exec` trong shell:

```yaml
services:
  better_example:
    image: alpine:3.21
    init: true
    command: ["sh", "-c", "exec sleep 3600"]
```

Hoặc sử dụng trực tiếp **exec form** dạng danh sách nếu không cần xử lý shell:

```yaml
services:
  best_for_simple_case:
    image: alpine:3.21
    init: true
    command: ["sleep", "3600"]
```

Đây là ba **biến thể minh họa**, không phải lời khuyên phải chạy ba service cùng lúc. Khi ứng dụng thực có entrypoint script, nên dùng `exec "$@"` sau bước chuẩn bị để tiến trình ứng dụng thay thế shell wrapper nếu phù hợp.

### 5.4. Tín hiệu dừng và thời gian graceful shutdown

```yaml
services:
  api:
    image: your-api-image:stable
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 20s
```

Ví dụ giả định image `your-api-image:stable` đã tồn tại và ứng dụng bên trong có handler dừng thích hợp.

Khi gọi `docker compose stop api` hoặc `docker compose down`, Engine yêu cầu container dừng. Với cấu hình thường dùng, tín hiệu `SIGTERM` được gửi trước, ứng dụng có thời gian giải phóng tài nguyên; sau khoảng grace period, runtime có thể buộc kết thúc nếu tiến trình vẫn chưa dừng.

- `stop_signal` chọn tín hiệu yêu cầu dừng; mặc định thường là SIGTERM nếu image không đặt `STOPSIGNAL` khác.
- `stop_grace_period` quyết định thời gian chờ ứng dụng dừng trước khi bị kết thúc cưỡng bức.
- `init: true` giúp tín hiệu đi tới tiến trình con chính; ứng dụng vẫn phải xử lý shutdown, đóng kết nối và flush dữ liệu nếu cần.
- Trường hợp host mất điện, runtime crash hoặc tiến trình bị `SIGKILL`, không có bảo đảm shutdown handler được chạy.

Dùng grace period đủ cho việc đang xử lý, nhưng đừng coi kéo dài thời gian chờ là giải pháp cho tiến trình chặn vô hạn hoặc không nhận signal.

### 5.5. Khi nào cần init, khi nào có thể không cần?

| Loại workload | Cân nhắc `init: true` | Vì sao |
|---|---|---|
| Worker dùng Python `subprocess`, Node.js `child_process`, công cụ biên dịch | Thường có ích | Dễ có cây tiến trình và tiến trình con cần thu gom. |
| Dev container chạy script/shell/tooling | Thường có ích | Shell và các công cụ gọi thêm child process; cần stop ổn định. |
| Ứng dụng server có handler signal, không sinh nhiều process | Tùy thiết kế | Có thể chạy trực tiếp; init nhỏ vẫn là lựa chọn hợp lý nếu muốn PID 1 quản lý chuẩn. |
| Image đã có init/supervisor riêng được thiết kế đúng | Cần kiểm tra trước | Thêm init có thể dư thừa; phải hiểu process tree và cách forward signal. |
| Tác vụ chạy một lần rồi thoát | Tùy việc có tạo subprocess hay không | Init không biến tác vụ ngắn hạn thành service dài hạn. |

Không nên bật `privileged: true` hoặc chạy root chỉ để giải quyết lỗi PID 1. Hai chủ đề này độc lập.

## 6. Bài thực hành tối giản: kiểm chứng cả ba thuộc tính

Bài lab dưới đây dùng image Alpine có sẵn, **không cần viết Dockerfile**, không cần database và không mở cổng ra host. Nhờ đó bạn có thể trực tiếp kiểm tra cwd, UID/GID và PID 1 trước khi áp dụng vào stack API–DB thật.

### 6.1. Tạo compose.yaml

Trong một thư mục trống dành cho bài lab, tạo `compose.yaml`:

```yaml
name: process-lab

services:
  worker:
    image: alpine:3.21
    working_dir: /tmp
    user: "10001:10001"
    init: true
    command: ["sleep", "3600"]
```

Lý do chọn cấu hình này:

- `/tmp` đã tồn tại trong image Alpine và được phép ghi cho các user thông thường (với điều kiện quyền image không bị thay đổi).
- `10001:10001` minh họa UID/GID dạng số, không đòi hỏi tài khoản tên `app` có sẵn trong image.
- `sleep 3600` giữ service hoạt động đủ lâu để kiểm tra bằng `exec`.
- `init: true` cho phép quan sát init làm PID 1 thay vì đặt `sleep` trực tiếp làm PID 1.

### 6.2. Kiểm tra và chạy

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose up -d
docker compose ps
```

`docker compose config --quiet` kiểm tra cấu hình Compose trước khi tạo container; nó chưa kiểm chứng quyền filesystem hay vòng đời tiến trình thực tế. `docker compose up -d` mới yêu cầu Docker Engine tạo và chạy service.

### 6.3. Quan sát working_dir và user thực tế

```bash
docker compose exec worker pwd
docker compose exec worker id
docker compose exec worker sh -c 'pwd; id; ls -ld /tmp'
```

Kết quả dự kiến có các ý chính:

```text
/tmp
uid=10001 gid=10001 ...
```

Tên group/user có thể không được hiển thị vì UID/GID không có bản ghi tên trong image. Điều này không làm UID/GID số trở nên không hợp lệ.

Kiểm tra quyền ghi thực tế tại `/tmp`:

```bash
docker compose exec worker sh -c 'touch /tmp/compose-permission-test && rm /tmp/compose-permission-test && echo write-ok'
```

Nếu thành công, bạn thấy `write-ok`. Kết quả chứng minh **user đang chạy có quyền ghi tại đúng thư mục đó**, không chứng minh user sẽ ghi được ở mọi volume hay đường dẫn khác.

### 6.4. Quan sát cây tiến trình và init

```bash
docker compose exec worker ps
```

Trên Linux container dùng Docker Engine thông thường, danh sách process sẽ cho thấy một tiến trình init nhỏ mang PID 1 và tiến trình `sleep` là con của nó. Tên hoặc đường dẫn init có thể khác nhau theo platform/daemon; điều cần xác nhận là **vai trò PID 1 và tiến trình ứng dụng**, không phải khớp cứng chuỗi tên.

Dừng service:

```bash
docker compose stop worker
docker compose ps -a
```

Sau đó tạo lại trạng thái chạy và thu dọn:

```bash
docker compose up -d
docker compose down
```

Vì ví dụ không khai báo volume, không có dữ liệu database hay named volume cần bảo vệ. Trong stack thực tế, `down` có thể xóa container và network nhưng không xóa named volume theo mặc định; `down -v` có thể xóa dữ liệu trong named volume.

### 6.5. Bài kiểm tra từng thay đổi

Thử sửa riêng từng thuộc tính trong `compose.yaml` rồi chạy `docker compose up -d --force-recreate` để áp dụng cấu hình mới:

| Thay đổi | Điều nên quan sát |
|---|---|
| `working_dir: /` | `docker compose exec worker pwd` chuyển sang `/`. |
| `user: "0:0"` | `id` cho thấy UID/GID 0; không dùng root làm cấu hình lâu dài chỉ để lab. |
| `init: false` | `ps` có thể thấy tiến trình ứng dụng giữ PID 1 trực tiếp; khác cơ chế forward signal/reap. |

Sau mỗi lần thử, trả tệp về cấu hình gốc rồi chạy lại `up -d --force-recreate` nếu muốn so sánh. `--force-recreate` là lựa chọn có chủ đích để bắt buộc tạo lại container; tránh dùng trong stack giữ trạng thái trên filesystem container chưa được persist.

## 7. Áp dụng vào stack thực tế có API, volume và secrets

Một ứng dụng web có thể có API, database và worker xử lý việc nền. Không nhất thiết áp dụng cùng cấu hình `user`/`working_dir`/`init` cho tất cả service.

Ví dụ **mẫu thiết kế**, yêu cầu bạn tự cung cấp các image, Dockerfile và nguồn secret phù hợp:

```yaml
services:
  api:
    build: ./api
    working_dir: /app
    user: "10001:10001"
    init: true
    command: ["python", "app.py"]
    ports:
      - "127.0.0.1:8080:8000"
    volumes:
      - api_data:/var/lib/api
    secrets:
      - api_token
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  api_data: {}
  db_data: {}

secrets:
  api_token:
    file: ./secrets/api_token.txt
  db_password:
    file: ./secrets/db_password.txt
```

**Các điều kiện để mẫu có thể vận hành:**

1. Image build cho `api` phải có `/app/app.py`, Python cùng các thư viện cần thiết; tài khoản 10001 cần đọc được mã và ghi được `/var/lib/api` nếu ứng dụng lưu dữ liệu.
2. API phải biết đọc `/run/secrets/api_token`, vì khai báo `secrets` không tự đẩy giá trị vào biến môi trường hoặc cấu hình ứng dụng.
3. Không nên ép `user` của image PostgreSQL thành UID bất kỳ: entrypoint của image có quy trình chuẩn bị thư mục dữ liệu và thường tự quản lý user; việc ghi đè có thể làm khởi tạo database lỗi.
4. `depends_on: condition: service_healthy` chỉ làm tốt hơn bước chờ startup; API/worker vẫn phải xử lý mất kết nối DB về sau.
5. Named volumes bảo vệ dữ liệu khỏi vòng đời container thông thường, nhưng `working_dir` và `user` không tự cấp quyền thích hợp cho volume mới hay đã tồn tại.
6. Các file trong `./secrets` phải được cấp nguồn an toàn và không commit. File-based Compose secrets phù hợp nhiều bài lab, song không tự thay thế secret manager ở môi trường triển khai nhạy cảm.

**Không coi đoạn YAML này là stack chạy ngay:** ví dụ nhấn mạnh cách đặt các thuộc tính runtime cho API bên cạnh database, healthcheck và secrets; bạn phải bổ sung source/image, đường dẫn và quyền file theo ứng dụng thực.

### Vì sao không đặt `user` hoặc `init` ở root?

Sai:

```yaml
services:
  api:
    image: alpine:3.21

user: "10001:10001"
init: true
working_dir: /tmp
```

Ba khóa này là **thuộc tính cấu hình container/service**, không phải section cấp cao được áp dụng tự động cho mọi service.

Đúng:

```yaml
services:
  api:
    image: alpine:3.21
    working_dir: /tmp
    user: "10001:10001"
    init: true
    command: ["sleep", "3600"]
```

Nếu có nhiều service, cấu hình từng service riêng để đáp ứng quyền và quy trình chạy của image tương ứng.

## 8. Chẩn đoán khi container khởi động nhưng hoạt động sai

| Triệu chứng | Nguyên nhân có thể | Kiểm tra / hướng xử lý |
|---|---|---|
| `python: can't open file 'app.py'` | `working_dir` sai; mã chưa được COPY/mount vào image/container | `docker compose exec api pwd`; kiểm tra file trong container; Dockerfile `WORKDIR` và `COPY`. |
| `Permission denied` khi tạo log/cache/data | UID/GID không có quyền tại đường dẫn; volume/bind mount ownership không phù hợp | `docker compose exec api id`; kiểm tra `ls -ld` tại mount; sửa quyền nguồn/image theo nguyên nhân. |
| Tài khoản tên `app` không tồn tại | `user: app` nhưng image không có user `app` | Kiểm tra image; tạo user ở Dockerfile hoặc dùng UID/GID hợp lệ và chuẩn bị môi trường tương ứng. |
| Bind mount tạo file owner lạ trên host | UID/GID và user namespace mapping khác kỳ vọng | Kiểm tra UID/GID host/container, cơ chế Docker Desktop/rootless/remote và quyền mount. |
| App nhận tín hiệu dừng muộn / không thoát | PID 1 không xử lý signal; shell wrapper không forward; app không có shutdown handler | Dùng exec form, `exec` trong script, `init: true` và xử lý SIGTERM trong app. |
| Có nhiều zombie process | Tiến trình cha không `wait()`; cây subprocess không có reaper phù hợp | Quan sát `ps`, rà soát subprocess, cân nhắc `init: true`. |
| Healthcheck báo unhealthy sau khi đổi `user` | Script healthcheck không đọc được file hoặc thực thi thiếu quyền | Kiểm tra healthcheck, `id`, filesystem/secret, network và log lỗi. |
| Container bị kill sau thời gian dừng | App không thoát trước grace period | Kiểm tra `SIGTERM`, tiến trình con, `stop_grace_period` và log trước khi dừng. |

Một chuỗi lệnh điều tra an toàn trên stack đang chạy:

```bash
docker compose config --quiet
docker compose ps
docker compose logs --tail=100 api
docker compose exec api pwd
docker compose exec api id
docker compose exec api ps
```

Các lệnh `exec` yêu cầu container còn chạy và có công cụ tương ứng. Với container đã thoát, hãy dùng `docker compose ps -a`, `docker compose logs` và `docker inspect` để xem cấu hình, exit code và nguyên nhân có thể.

Để đối chiếu người dùng, cwd và init ở **metadata container**, có thể lấy ID từ:

```bash
docker compose ps -q api
```

rồi dùng `docker inspect <container-id>` để xem các thuộc tính liên quan. Không cần giả định tên container được Compose sinh ra giống nhau ở mọi phiên bản.

## 9. Checklist chọn cấu hình phù hợp

Trước khi quyết định thêm hoặc sửa ba trường trong một service, hãy tự hỏi:

1. **Thư mục chạy:** ứng dụng có cần đường dẫn tương đối không? Dockerfile `WORKDIR` đã đủ chưa? Code/config có thực sự tồn tại tại đường dẫn đó trong container không?
2. **Danh tính:** image đã đặt `USER` gì? Có thể chạy non-root mà không phá vỡ startup/entrypoint không? Có yêu cầu lookup username/home directory không?
3. **Quyền dữ liệu:** những đường dẫn nào cần ghi? Bind mount, named volume, cache, log, tmpfs và file secret hiện có owner/mode phù hợp chưa?
4. **Vòng đời:** tiến trình chính có sinh subprocess, xử lý SIGTERM và đợi child process đúng cách không? Bật `init: true` có giải quyết nhu cầu reaping/forwarding không?
5. **Dừng sạch:** `stop_grace_period` có phù hợp thời gian xử lý việc đang chạy và đóng kết nối không?
6. **Phụ thuộc:** service có cần `depends_on` và `healthcheck` không? Có cần retry khi database/network lỗi sau startup không?
7. **Kiểm chứng:** đã chạy `docker compose config --quiet` và kiểm tra thực tế bằng `exec`, `logs` hoặc `inspect` trên **đúng Docker Engine/context** chưa?

## 10. Bài tập tự kiểm tra

### Câu 1 — Phân biệt build và runtime

Dockerfile có `WORKDIR /opt/app`. Compose lại có `working_dir: /workspace`. Khi chạy `docker compose exec api pwd` trên service đã khởi động thành công, cwd mặc định dự kiến là gì? Các lệnh `RUN` của Dockerfile có tự chuyển sang `/workspace` không?

**Đáp án:** Cwd runtime mặc định là `/workspace`. Các lệnh `RUN` trong giai đoạn build vẫn dùng ngữ cảnh Dockerfile, không bị `working_dir` của Compose thay đổi.

### Câu 2 — Quyền ghi volume

Container chạy `user: "10001:10001"` và mount một thư mục host vào `/data`. Ứng dụng báo `Permission denied` khi tạo `/data/out.log`. Thêm `working_dir: /data` có sửa được không?

**Đáp án:** Không. `working_dir` chỉ đặt cwd. Cần kiểm tra quyền sở hữu/mode hoặc cơ chế mount trên host/container, đảm bảo UID/GID tiến trình được phép ghi hoặc điều chỉnh thiết kế storage hợp lệ.

### Câu 3 — Vai trò của init

Service có `init: true` và `command: ["sh", "-c", "sleep 3600"]`. Tại sao việc dừng vẫn có thể không theo mong đợi? Có cách viết nào tốt hơn nếu không cần shell?

**Đáp án:** Init forward tín hiệu đến shell, nhưng shell có thể không forward tín hiệu tới `sleep` con. Có thể dùng `command: ["sleep", "3600"]` trực tiếp, hoặc thêm `exec` nếu cần wrapper shell. Ứng dụng thực phải có cơ chế xử lý SIGTERM phù hợp.

### Câu 4 — Khác biệt giữa UID và tên user

Vì sao `user: "10001:10001"` có thể chạy được trong Alpine dù `id` không hiển thị username, còn `user: app` có thể thất bại?

**Đáp án:** UID/GID là danh tính số mà Linux kernel dùng để kiểm tra quyền; tên `app` phải được giải quyết thành user có tồn tại trong image/container. Một số ứng dụng vẫn cần thông tin user/home dù UID số chạy được.

### Câu 5 — Chọn thuộc tính theo tình huống

Một worker xử lý file trong `/workspace`, tạo nhiều subprocess và chỉ được phép ghi vào volume `/data`. Hãy đề xuất ba trường và một bước chuẩn bị quan trọng.

**Gợi ý đáp án:**

```yaml
services:
  worker:
    image: your-worker-image:stable
    working_dir: /workspace
    user: "10001:10001"
    init: true
    volumes:
      - worker_data:/data

volumes:
  worker_data: {}
```

Cần chuẩn bị trong image/môi trường để UID/GID tương ứng **đọc được nội dung `/workspace` và ghi được `/data`**. `init` hỗ trợ reaping/forward signal nhưng worker vẫn phải xử lý shutdown và phụ thuộc theo thiết kế.

---

## Tài liệu tham khảo

- [Docker Docs — Compose container specification: `working_dir`, `user`, `init`](https://docs.docker.com/reference/compose-file/container-spec/)
- [Docker Docs — Dockerfile reference: `WORKDIR`, `USER`, `ENTRYPOINT`, `CMD`](https://docs.docker.com/reference/dockerfile/)
- [Docker Docs — Running containers: users and working directory](https://docs.docker.com/engine/containers/run/)
- [Docker Docs — `docker container run`: `--init` and signal handling](https://docs.docker.com/reference/cli/docker/container/run/)

**Ghi nhớ:** `working_dir` quyết định **chạy ở đâu**, `user` quyết định **chạy với quyền nào**, còn `init` giúp tiến trình trong container **nhận tín hiệu và được thu gom đúng cách**. Chọn ba thuộc tính theo yêu cầu của từng service; kiểm tra chúng cùng Dockerfile, volume, secrets, healthcheck và hành vi thực tế trước khi đưa một stack Docker Compose vào môi trường phát triển hoặc kiểm thử tích hợp.
