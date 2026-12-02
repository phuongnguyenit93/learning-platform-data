# Sử dụng chế độ chỉ đọc cho dữ liệu không cần sửa từ container trong Docker Compose

Một ứng dụng nhiều container thường phải **đọc** cấu hình, chứng chỉ công khai, mẫu HTML, file JSON hoặc dữ liệu tham chiếu, nhưng **không cần sửa** chúng. Nếu mount mặc định cho phép ghi, một lỗi lập trình, script khởi động hoặc tiến trình bị xâm nhập có thể vô tình ghi đè những dữ liệu này trên máy host hay trong Docker volume. Docker Compose cho phép cấp quyền **chỉ đọc (read-only)** cho từng mount, qua đó thu hẹp những nơi tiến trình trong container được phép ghi.

Ngược lại, nhiều ứng dụng vẫn cần một số đường dẫn **ghi tạm** để tạo socket, PID file, cache hoặc dữ liệu trung gian. Khi cấu hình cả filesystem container là chỉ đọc, `tmpfs` có thể cung cấp một nơi ghi tạm không cần lưu qua lần tạo lại container. Điều quan trọng là phân biệt đúng **mount read-only**, **root filesystem read-only** và **tmpfs có thể ghi**, thay vì coi cả ba là một cơ chế.

Bài học thuộc chương **Bind mount và tmpfs** của module **DEVOPS_DOCKER_COMPOSE**. Các ví dụ hướng tới stack phát triển và kiểm thử tích hợp có thể tái tạo: service đọc tài nguyên tĩnh từ host, service kiểm tra mount, có healthcheck, network, port cục bộ, và những lưu ý khi kết hợp volume bền vững hay secrets.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao bind mount **mặc định có thể ghi** và khi nào cần thêm `:ro` hoặc `read_only: true`.
2. Viết cú pháp Compose ngắn và đầy đủ cho **bind mount chỉ đọc** và **named volume chỉ đọc**.
3. Phân biệt `services.<name>.read_only: true` với `services.<name>.volumes[*].read_only: true`.
4. Dùng `tmpfs` để cấp vùng ghi tạm cho ứng dụng có root filesystem chỉ đọc, và hiểu giới hạn vòng đời của dữ liệu trong vùng này.
5. Đọc output kiểm tra mount, tái hiện thao tác ghi bị từ chối, rồi xác minh ứng dụng vẫn đọc được file.
6. Nhận biết các giới hạn bảo mật: mount read-only **không mã hóa file**, **không ngăn host sửa file**, cũng **không biến file thành secret**.
7. Chọn kết hợp mount, named volume, tmpfs, network, healthcheck và secrets phù hợp với môi trường phát triển/CI.

## 2. Read-only bảo vệ điều gì, ở phạm vi nào?

Giả sử một service được cấu hình:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - "./config:/app/config:ro"
```

Bên trong container, `/app/config` chứa dữ liệu từ thư mục `./config` trên host. Hậu tố `:ro` nói rằng tiến trình **không được ghi qua mount này**. Nó vẫn có thể **đọc** file nếu quyền trên file cho phép.

Tách ba phạm vi:

| Phạm vi | Cấu hình thường dùng | Hành vi chính |
| --- | --- | --- |
| **Một mount cụ thể** | `./config:/app/config:ro` hoặc `volumes[*].read_only: true` | Không cho tiến trình container ghi qua **mount đó** |
| **Lớp root filesystem của container** | `services.app.read_only: true` | Không cho ghi vào filesystem gốc của container; các mount riêng vẫn có quyền theo cấu hình của chúng |
| **Một vùng ghi tạm bằng tmpfs** | `tmpfs: ["/tmp"]` | Cung cấp mount trong bộ nhớ, thường **có thể ghi** và không bền vững qua việc gỡ/tạo lại container |

**Phân biệt then chốt:** `read_only: true` nằm **ở cấp service** không tự biến mọi volume/bind mount thành read-only. Ngược lại, `:ro` chỉ áp dụng cho đường dẫn mount tương ứng; nó **không** làm tất cả các đường dẫn khác trong container trở thành chỉ đọc.

### 2.1. Tác động lên dữ liệu nguồn

Với bind mount `./config:/app/config:ro`:

- Container **đọc** các file nguồn ở `./config` khi có quyền đọc.
- Ghi qua `/app/config` từ container bị từ chối bởi đặc tính read-only của mount.
- Người dùng hoặc tiến trình **trên host** có đủ quyền vẫn có thể sửa file trong `./config`.
- Sau khi host sửa file, chương trình trong container có thể thấy nội dung mới khi đọc lại; **ứng dụng có tự reload cấu hình hay không** là vấn đề riêng.
- File host vẫn tồn tại khi container bị dừng/xóa; `docker compose down` không xóa thư mục host được bind mount.

Với named volume `assets:/mnt/assets:ro`, điều tương tự đúng **cho mount của container đọc**. Một container **khác** có thể mount chính volume đó ở chế độ ghi nếu được cấu hình và có quyền thích hợp; `:ro` không khóa volume vĩnh viễn ở mọi nơi.

### 2.2. “Chỉ đọc” không đồng nghĩa bí mật hoặc bất biến tuyệt đối

Read-only chủ yếu giúp ngăn thao tác ghi **qua mount trong container**; nó không tự cung cấp:

- **Tính bí mật:** file vẫn có thể được đọc, gửi qua network hoặc đưa vào log nếu ứng dụng/tiến trình có quyền.
- **Tính bất biến trên host:** người có quyền ở host vẫn có thể thay đổi nội dung.
- **Bảo vệ khỏi người quản trị Docker:** người có đặc quyền daemon/host thường có quyền thao tác rộng hơn mount của một container.
- **Backup/restore:** một thư mục được mount chỉ đọc vẫn có thể bị xóa hoặc hỏng ở nguồn lưu trữ.
- **Quản lý secrets:** mật khẩu, private key và token cần kênh cấp phát, phân quyền và rotation phù hợp; `:ro` chỉ là một lớp kiểm soát bổ sung.

## 3. Cú pháp ngắn với hậu tố :ro

Trong `services.<service>.volumes`, dạng ngắn cho bind mount:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - "./settings:/etc/myapp:ro"
```

Các thành phần trong `"./settings:/etc/myapp:ro"`:

| Thành phần | Nghĩa |
| --- | --- |
| `./settings` | **Source**: thư mục trên host, tính tương đối với thư mục file Compose trong cách dùng thông thường |
| `/etc/myapp` | **Target**: nơi xuất hiện bên trong container |
| `ro` | **Mount option**: chỉ đọc |
| `rw` (khi dùng tường minh) | Cho phép ghi, và thường là mặc định nếu không đặt `:ro` |

Dạng ngắn cho **named volume** chỉ đọc:

```yaml
services:
  consumer:
    image: alpine:3.20
    volumes:
      - "reference_data:/mnt/reference:ro"

volumes:
  reference_data:
```

Dấu khác biệt dễ thấy là **source**:

- `./settings` hoặc đường dẫn tuyệt đối trên host → **bind mount**.
- `reference_data` → **named volume** được khai ở top-level.
- Chỉ viết `/mnt/reference` không có source name → **anonymous volume**, không phải “đường dẫn host”.

**Khuyến nghị:** đặt chuỗi mount có dấu `:` trong dấu nháy để dễ đọc và tránh lỗi YAML. Tránh nhầm `:ro` với quyền Unix `chmod 444`: một cơ chế nằm ở **mount**, cơ chế còn lại nằm ở **quyền file**, không tương đương trong mọi tình huống.

### 3.1. Khi nào không dùng :ro?

Nếu ứng dụng thực sự phải ghi dữ liệu vào đường dẫn đó, ví dụ PostgreSQL cần cập nhật `/var/lib/postgresql/data`, thì mount read-only ở đó sẽ khiến database lỗi. Đừng thêm `:ro` đại trà lên mọi volume.

Thường dùng read-only cho **input** và read-write cho **state**:

```yaml
services:
  processor:
    image: example/processor:1.0
    volumes:
      - "./rules:/app/rules:ro"
      - "results:/app/results"

volumes:
  results:
```

Đây là ví dụ **minh họa phân tách dữ liệu**, image `example/processor:1.0` không phải image được bảo đảm tồn tại. Quy tắc `rules` được cấp read-only; kết quả được ghi vào named volume `results`.

## 4. Cú pháp đầy đủ: read_only và tùy chọn bind

Long syntax rõ ràng hơn khi cấu hình cần được người khác duy trì hoặc bạn muốn tránh tạo nhầm đường dẫn host:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - type: bind
        source: ./settings
        target: /etc/myapp
        read_only: true
        bind:
          create_host_path: false
```

Ý nghĩa:

| Trường | Vai trò |
| --- | --- |
| `type: bind` | Chọn mount từ một **đường dẫn của host** |
| `source: ./settings` | Thư mục/file nguồn |
| `target: /etc/myapp` | Đường dẫn trong container |
| `read_only: true` | Chế độ chỉ đọc cho **mount này** |
| `bind.create_host_path: false` | Yêu cầu Compose **không tự tạo source path** chỉ vì đường dẫn chưa tồn tại |

Tùy chọn `create_host_path: false` hữu ích cho cấu hình đầu vào. Khi dùng short syntax, Compose duy trì hành vi tương thích có thể **tạo thư mục host nếu đường dẫn không tồn tại**. Điều đó dễ khiến ứng dụng chạy với một thư mục rỗng thay vì thất bại rõ ràng vì thiếu file cấu hình.

**Giới hạn:** việc thực thi tùy chọn có thể khác ở phiên bản Compose cũ; hãy dùng Docker Compose plugin phù hợp và kiểm tra thông báo `docker compose config`. Với môi trường production/CI, quy trình triển khai vẫn nên **xác nhận file/directory nguồn đã tồn tại trước**.

### 4.1. Long syntax cho named volume chỉ đọc

```yaml
services:
  reader:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - type: volume
        source: assets
        target: /mnt/assets
        read_only: true

volumes:
  assets:
```

Khai báo này tương đương về mục đích với `assets:/mnt/assets:ro`. Mount vẫn có dữ liệu từ Docker volume `assets`, nhưng **container `reader`** không được ghi qua mount đó.

Điểm dễ bỏ sót: một named volume trống **không tự có dữ liệu tham chiếu** chỉ vì bạn mount read-only. Bạn phải có cơ chế tạo dữ liệu phù hợp trước, ví dụ một job chuẩn bị kết quả, quy trình provisioning hoặc image/mount với hành vi khởi tạo được kiểm soát. Không nên dùng “reader chỉ đọc” làm nơi sinh dữ liệu lần đầu.

### 4.2. Một volume, hai quyền mount ở hai service

```yaml
services:
  generator:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - shared_data:/output

  reader:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    volumes:
      - shared_data:/input:ro

volumes:
  shared_data:
```

- `generator` có thể ghi kết quả vào `/output` (nếu quyền file cho phép).
- `reader` có thể đọc kết quả ở `/input` nhưng không ghi qua mount này.
- `:ro` là **thuộc tính của mount của reader**, không phải khóa toàn cục đối với `shared_data`.
- Hai service vẫn cần phối hợp việc ghi/đọc: reader có thể thấy file đang được writer cập nhật, tùy cách ứng dụng ghi file. Read-only **không tự tạo snapshot nhất quán**.

Trong trường hợp yêu cầu kết quả bất biến cho một lần kiểm thử, cân nhắc tạo dữ liệu phiên bản hóa và chỉ cho reader dùng bản đã hoàn thành, thay vì đọc đồng thời file đang thay đổi.

## 5. read_only ở cấp service: khóa root filesystem của container

Ngoài thuộc tính của một mount, Compose có cấu hình **tại cấp service**:

```yaml
services:
  tool:
    image: alpine:3.20
    read_only: true
    command: ["sh", "-c", "while true; do sleep 3600; done"]
```

`read_only: true` ở đây yêu cầu Docker tạo container với **root filesystem ở chế độ chỉ đọc**. Những thao tác ghi vào các đường dẫn thuộc root filesystem của container có thể bị từ chối.

Điều này hữu ích nếu chương trình chỉ cần chạy code và đọc dữ liệu, không phải ghi vào image layer. Nó cũng có thể phát hiện các write paths ngoài dự kiến trong quá trình kiểm thử.

**Nhưng hai cấp read-only khác nhau:**

```yaml
services:
  tool:
    image: alpine:3.20
    read_only: true
    volumes:
      - "./input:/app/input:ro"
      - "state:/app/state"
    tmpfs:
      - /tmp
    command: ["sh", "-c", "while true; do sleep 3600; done"]

volumes:
  state:
```

Đoạn ví dụ này có:

- Root filesystem của container **chỉ đọc**.
- Bind mount `/app/input` **chỉ đọc**.
- Named volume `/app/state` **vẫn có thể ghi** theo quyền mount và quyền file.
- Tmpfs `/tmp` **có thể ghi tạm** cho tiến trình.

Vì vậy, muốn bảo vệ file nào, phải kiểm tra **đúng mount đó**, không suy ra từ một cờ read-only ở nơi khác.

### 5.1. Tại sao root filesystem chỉ đọc có thể làm ứng dụng lỗi?

Không phải image nào cũng chạy ngay được với `read_only: true`. Một số tiến trình cần ghi:

- `/tmp` để tạo file tạm.
- `/run` hoặc đường dẫn tương ứng để tạo Unix socket/PID file.
- Cache package, cache framework hoặc file phiên làm việc.
- `/var/log` nếu ứng dụng ghi log thành file thay vì stdout/stderr.
- Một thư mục upload, tạo báo cáo hoặc cơ sở dữ liệu nằm trong container.

Nếu bật `read_only: true` mà không cấp vùng ghi cần thiết, service có thể báo `Read-only file system`, crash-loop hoặc healthcheck thất bại. **Không giải quyết bằng cách tắt hết read-only ngay lập tức**; trước tiên xác định những đường dẫn nào thực sự cần ghi và cấp mount có phạm vi vừa đủ.

Với log container, ưu tiên ghi vào **stdout/stderr** nếu ứng dụng hỗ trợ, để `docker compose logs` thu thập log mà không cần viết file log trong image layer. Đừng in secrets, token hoặc thông tin xác thực vào log.

## 6. tmpfs: chỗ ghi tạm có chủ đích, không phải dữ liệu bền vững

`tmpfs` là một filesystem tạm trên bộ nhớ của máy Docker host (trong môi trường Docker Desktop, có thể nằm trong Linux VM mà Docker sử dụng). Nó khác với bind mount và named volume: mục tiêu thường là **dữ liệu không cần tồn tại sau khi container bị gỡ hoặc tạo lại**.

Cấu hình Compose đơn giản:

```yaml
services:
  worker:
    image: alpine:3.20
    read_only: true
    tmpfs:
      - /tmp
    command: ["sh", "-c", "while true; do sleep 3600; done"]
```

Ở ví dụ:

- `/tmp` là một mount **ghi tạm**.
- Những đường dẫn khác trên root filesystem chỉ đọc vẫn bị giới hạn bởi `read_only: true`.
- Dữ liệu trong `/tmp` **không phải nơi lưu bền vững**; khi container bị gỡ/tạo lại, nội dung tạm không được khôi phục như named volume.
- Dữ liệu tmpfs tiêu thụ tài nguyên bộ nhớ và trong một số điều kiện có thể liên quan đến swap/cơ chế quản lý bộ nhớ của hệ thống. Không coi tmpfs là nơi bảo quản secrets bất khả truy xuất.

### 6.1. tmpfs không phải phương án thay thế :ro

Đừng hiểu rằng mount `tmpfs: /tmp` “làm tất cả dữ liệu an toàn vì được lưu trong RAM”. Tmpfs thường **cho phép ghi** và dành cho scratch space. Trong khi đó `:ro` **cấm ghi qua mount** và phù hợp với tài liệu tham chiếu.

| Bạn cần | Cấu hình thường phù hợp | Vì sao |
| --- | --- | --- |
| Đọc file cấu hình từ host, không muốn container sửa | Bind mount `:ro` | Nội dung nguồn có sẵn, không cần ghi |
| Chia sẻ artifact cho service chỉ đọc | Named volume mount `:ro` ở reader | Reader không thay được artifact qua mount của mình |
| Chạy app hạn chế ghi vào image filesystem | `read_only: true` ở service | Chặn ghi vào root filesystem |
| App vẫn cần file tạm | `tmpfs: ["/tmp"]` | Tạo vùng ghi riêng, không bền vững |
| PostgreSQL cần lưu dữ liệu qua lần chạy | Named volume **có thể ghi** | Data directory cần persist và nhận cập nhật |
| Token, private key cần cấp cho container | Compose secrets/secret manager + phân quyền | Dữ liệu nhạy cảm cần cơ chế quản lý riêng, không chỉ mount read-only |

### 6.2. Cẩn trọng về đường dẫn

Đừng mount tmpfs đè lên một thư mục chứa dữ liệu cần giữ. Mount mới có thể **che khuất** file sẵn có ở cùng đường dẫn bên trong container. Nếu ứng dụng cần file cấu hình ở `/tmp/my.conf` từ image nhưng lại gắn tmpfs vào `/tmp`, file đó có thể không còn nhìn thấy qua đường dẫn cũ.

Trong hệ thống thực, cần kiểm tra image dùng những write paths nào trước khi chọn tmpfs. Cũng nên giới hạn kích thước tmpfs theo tài nguyên và nhu cầu bằng tùy chọn được Docker/Compose hỗ trợ ở phiên bản triển khai, tránh ứng dụng ghi tạm không kiểm soát làm cạn bộ nhớ.

## 7. Bài thực hành: web chỉ đọc dữ liệu host, inspector có tmpfs ghi tạm

Lab dùng **hai service**:

- `web`: Nginx đọc trang HTML từ thư mục `./site` qua **bind mount long syntax read-only**. Nginx không được phép sửa nội dung site qua mount.
- `inspector`: Alpine dùng **short syntax `:ro`** để đọc cùng thư mục ở `/mnt/site`; cả root filesystem của container là chỉ đọc, nhưng có **tmpfs `/tmp`** để tạo file tạm.
- Một network mặc định của Compose cho phép dùng tên service; `web` được publish chỉ trên loopback máy host. Healthcheck kiểm tra Nginx trước khi inspector khởi động.

### 7.1. Chuẩn bị thư mục và file dữ liệu

Tạo cấu trúc:

```text
readonly-mount-lab/
├── compose.yaml
└── site/
    └── index.html
```

**Tệp `site/index.html`** (dữ liệu giả, không chứa secrets):

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Read-only Compose lab</title>
</head>
<body>
  <h1>Read-only site v1</h1>
</body>
</html>
```

Lưu file trước khi chạy Compose. Nguồn của bind mount phải là **thư mục `site` đã tồn tại**. Việc tạo và chỉnh file này được người vận hành thực hiện **trên host**, không phải trong container.

### 7.2. Tệp compose.yaml hoàn chỉnh

```yaml
name: readonly-mount-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10

  inspector:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    read_only: true
    tmpfs:
      - /tmp
    volumes:
      - "./site:/mnt/site:ro"
    depends_on:
      web:
        condition: service_healthy
```

**Vì sao lab có chủ ý này hoạt động?**

1. `web` mount `./site` lên đúng thư mục nội dung tĩnh của image Nginx.
2. `read_only: true` **bên trong entry `volumes` của web** chỉ khóa mount `/usr/share/nginx/html`; root filesystem của `web` vẫn ở chế độ mặc định vì Nginx có thể cần một số write paths khác.
3. `inspector` có `read_only: true` **ở cấp service**, nên root filesystem của inspector không ghi được.
4. `./site:/mnt/site:ro` khóa riêng mount file nguồn trong inspector.
5. `tmpfs: ["/tmp"]` cho inspector một vùng ghi tạm để kiểm tra.
6. `depends_on` chờ `web` healthy; nó **không tạo quyền file** và không thay các tùy chọn read-only.
7. Hai service dùng network mặc định của project; `inspector` có thể gọi `http://web:80/` qua tên service. Nó không cần cổng host `8080`.

Tệp này không cần `volumes:` ở cấp cao nhất vì lab không khai named volume; hai mount `site` đều là bind mount.

### 7.3. Kiểm tra cấu hình và chạy stack

Trong thư mục `readonly-mount-lab`:

```bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps
```

Quan sát `web` healthy và `inspector` running. Nếu cổng host `8080` đã được dùng, thay **host port** ở `ports`, ví dụ `"127.0.0.1:8081:80"`, nhưng giữ target `80`.

Kiểm tra từ **máy host**:

```bash
curl -fsS http://127.0.0.1:8080/
```

Với PowerShell mà `curl` là alias, có thể dùng `curl.exe -fsS http://127.0.0.1:8080/`. Nếu đã đổi host port, sửa URL cho khớp. Đầu ra HTML sẽ có dòng `Read-only site v1`.

Kiểm tra từ **container inspector**:

```bash
docker compose exec inspector wget -q -O - http://web:80/
```

Dù inspector không có `ports`, nó truy cập được Nginx vì cùng network và Nginx lắng nghe cổng **container `80`**.

### 7.4. Thử đọc và thử ghi vào bind mount read-only

Đọc một file:

```bash
docker compose exec inspector cat /mnt/site/index.html
```

Thao tác này thành công nếu file có quyền đọc. Sau đó **chủ động thử một thao tác dự kiến thất bại**:

```bash
docker compose exec inspector sh -c 'echo should-fail > /mnt/site/created-from-container.txt'
```

Kết quả mong đợi là exit code khác 0, thường kèm thông báo dạng `Read-only file system`. Lệnh này chứng minh container **không được ghi qua bind mount**. Nếu bạn tự động hóa bài tập, hãy ghi nhận đây là **thất bại dự kiến**, không cần “sửa” bằng cách gỡ `:ro`.

Kiểm tra trực tiếp đối với web (container thường chạy với quyền đủ lớn trong lab):

```bash
docker compose exec web sh -c 'echo should-fail > /usr/share/nginx/html/another.txt'
```

Lệnh cũng được kỳ vọng thất bại do **mount `/usr/share/nginx/html` ở chế độ chỉ đọc**. Việc tiến trình có thể chạy bằng root trong container **không tự vượt qua read-only mount** của kernel.

### 7.5. Root filesystem chỉ đọc nhưng tmpfs ghi được

Thử ghi vào một đường dẫn không thuộc tmpfs hay volume riêng:

```bash
docker compose exec inspector sh -c 'echo should-fail > /etc/not-allowed.txt'
```

Kết quả mong đợi là thất bại do `read_only: true` cấp service.

Tiếp tục ghi vào `/tmp`:

```bash
docker compose exec inspector sh -c 'printf "temporary-data\n" > /tmp/probe.txt && cat /tmp/probe.txt'
```

Kết quả kỳ vọng:

```text
temporary-data
```

Vì `/tmp` là một tmpfs mount riêng, tiến trình có thể ghi vào đó dù root filesystem phía dưới ở chế độ chỉ đọc.

Bây giờ **tạo lại** container inspector:

```bash
docker compose up -d --force-recreate inspector
docker compose exec inspector sh -c 'if test -f /tmp/probe.txt; then echo "unexpected-old-tmpfs-data"; else echo "tmpfs-starts-fresh"; fi'
```

Kết quả kỳ vọng:

```text
tmpfs-starts-fresh
```

Điều này minh họa tmpfs **không dùng để duy trì dữ liệu qua việc gỡ và tạo lại container**. Nếu ứng dụng cần dữ liệu bền vững, hãy dùng named volume hoặc giải pháp lưu trữ phù hợp.

### 7.6. Host vẫn có thể cập nhật dữ liệu dù container chỉ đọc

Trên **máy host**, mở `site/index.html` bằng trình soạn thảo và đổi:

```html
<h1>Read-only site v1</h1>
```

thành:

```html
<h1>Read-only site v2</h1>
```

Lưu file **trên host**, không sửa bên trong container. Sau đó kiểm tra lại:

```bash
curl -fsS http://127.0.0.1:8080/
docker compose exec inspector cat /mnt/site/index.html
```

Kết quả thường hiển thị `Read-only site v2` vì bind mount trỏ đến dữ liệu từ host. Nếu trình duyệt tiếp tục hiển thị nội dung cũ, hãy loại trừ cache trình duyệt/proxy và kiểm tra trực tiếp file từ inspector.

**Bài học rút ra:** `:ro` ngăn container ghi **lên source qua mount**, nhưng không ngăn host sửa file. Một ứng dụng chỉ tải cấu hình khi startup có thể cần reload/restart để đọc giá trị mới; đó là hành vi của ứng dụng, không phải Compose tự reload.

### 7.7. Kiểm tra thuộc tính mount qua docker inspect

Lấy ID container từ Compose:

```bash
docker compose ps -q web
docker compose ps -q inspector
```

Sao chép ID thật vào các chỗ giữ chỗ bên dưới; **không nhập nguyên ký hiệu dấu nhọn**:

```bash
docker inspect <WEB_CONTAINER_ID> --format '{{range .Mounts}}{{println .Type .Destination .RW}}{{end}}'
docker inspect <INSPECTOR_CONTAINER_ID> --format '{{range .Mounts}}{{println .Type .Destination .RW}}{{end}}'
docker inspect <INSPECTOR_CONTAINER_ID> --format '{{.HostConfig.ReadonlyRootfs}}'
```

Bạn có thể thấy những dòng tương đương:

```text
bind /usr/share/nginx/html false
bind /mnt/site false
true
```

Đây là **kết quả minh họa**, không phải ba dòng liên tiếp từ cùng một lệnh. Thuộc tính `.RW = false` thể hiện mount không cho ghi; `.HostConfig.ReadonlyRootfs = true` thể hiện root filesystem của inspector được đặt read-only.

Đừng chỉ kiểm tra một trường rồi kết luận tất cả dữ liệu đã được bảo vệ. Mỗi mount có quyền riêng, và nội dung trong tmpfs là writable theo cấu hình. Trên môi trường có secrets thật, tránh đăng toàn bộ `docker inspect` vào log công khai vì thông tin cấu hình container có thể chứa đường dẫn, biến môi trường hoặc metadata nhạy cảm.

### 7.8. Dọn lab

```bash
docker compose down
```

Thư mục `site` và `index.html` trên host **vẫn tồn tại**. Lab không sử dụng named volume, và tmpfs của container đã bị xóa không phải nơi backup.

Với stack thực tế có database và named volume, **không dùng `docker compose down -v` chỉ để “reset quyền mount”**: cờ `-v` có thể xóa dữ liệu bền vững của project.

## 8. Dùng read-only trong các tình huống thực tế

### 8.1. Mount cấu hình dịch vụ từ host

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - "./config:/etc/app:ro"
```

Đây là ví dụ minh họa, image `example/app:1.0` không phải tên image được xác nhận có trên registry. Nếu app chỉ cần đọc `/etc/app/settings.yaml` khi khởi động, read-only giúp ngăn app ghi ngược vào thư mục `./config`.

Chú ý: nếu app cần sửa file cấu hình, cách thiết kế tốt hơn thường là tách **cấu hình đầu vào** khỏi **trạng thái được tạo khi chạy**, thay vì bật `rw` cho toàn bộ thư mục cấu hình.

### 8.2. Static assets cho Nginx hoặc reverse proxy

Nginx chỉ phục vụ HTML/CSS/JS có thể nhận một thư mục static assets mount read-only:

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - "./public:/usr/share/nginx/html:ro"
```

Nếu assets cần cố định chính xác theo release, cân nhắc **đóng gói vào image đã version hóa** thay vì bind mount thư mục đang bị sửa trên host. Read-only mount **không bảo đảm mọi host có cùng nội dung**: hai máy có thư mục `./public` khác nhau sẽ cho kết quả khác nhau dù `compose.yaml` giống hệt.

### 8.3. Service đọc bản xuất dữ liệu từ named volume

Một job sinh báo cáo ghi named volume `reports`; web service khác chỉ đọc báo cáo:

```yaml
services:
  reporter:
    image: example/reporter:1.0
    volumes:
      - reports:/out

  viewer:
    image: example/viewer:1.0
    volumes:
      - reports:/srv/reports:ro

volumes:
  reports:
```

Các image `example/...` chỉ minh họa ý định. Với bài kiểm thử tích hợp, có thể bổ sung job hoàn thành thành công trước viewer, nhưng **thứ tự khởi động không thay thế đồng bộ dữ liệu** nếu reporter vẫn đang ghi file.

### 8.4. Database, tmpfs và dữ liệu lâu dài

Đừng mount read-only data directory PostgreSQL nếu database cần cập nhật dữ liệu. Chọn named volume có quyền ghi thích hợp:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: only-for-local-training
      POSTGRES_DB: demo
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

Mật khẩu trong ví dụ chỉ là chuỗi giả cho học tập; **không hard-code mật khẩu thật** vào Compose. Khi vận hành, tách credential sang Compose secrets/secret manager và đặt healthcheck phù hợp.

Một số ứng dụng DB có thể dùng tmpfs cho dữ liệu trung gian, nhưng **không** đặt data directory bền vững lên tmpfs trừ khi cố ý xây môi trường disposable để test và chấp nhận mất dữ liệu sau vòng đời container.

### 8.5. Đọc secret với quyền hạn hẹp

Đối với credential, mount read-only giúp giảm khả năng container sửa file, nhưng vẫn **không ngăn việc đọc/exfiltrate**. Nếu cần token/mật khẩu từ file, cân nhắc:

```yaml
services:
  app:
    image: example/app:1.0
    secrets:
      - app_token

secrets:
  app_token:
    file: ./secrets/app_token.txt
```

Đây là ví dụ về **cách khai báo secret theo file**, không phải lab runnable vì image app giả định và chưa có file secret thực. Ứng dụng phải được thiết kế đọc đường dẫn như `/run/secrets/app_token`. Hãy kiểm soát quyền file trên host, không commit file secret vào Git, không in secret vào log, và có kế hoạch thu hồi/rotation. Trong Compose cục bộ, file-based secrets vẫn dựa vào cơ chế mount/quyền host, không phải lớp bảo mật tuyệt đối trước người quản trị Docker.

## 9. Lựa chọn theo mục đích: bảng quyết định

| Loại dữ liệu / nhu cầu | Mount hoặc cấu hình nên cân nhắc | Không nên dùng |
| --- | --- | --- |
| File cấu hình YAML/JSON cố định trên host | Bind mount `:ro` hoặc long `read_only: true` | Bind mặc định `rw` nếu app không cần ghi |
| Static HTML, templates, assets | Bind `:ro` hoặc đóng gói image | Cho web server ghi tùy ý vào source |
| Artifact do một job tạo để service khác tiêu thụ | Writer ghi named volume; reader gắn `:ro` | Giả định `:ro` ngăn writer khác sửa |
| Ứng dụng không cần ghi vào image filesystem | Service `read_only: true` | Cho root filesystem ghi rộng rãi theo thói quen |
| Scratch files của ứng dụng read-only-rootfs | Tmpfs `/tmp` (giới hạn kích thước khi phù hợp) | Named volume nếu chỉ muốn dữ liệu tạm không cần giữ |
| PostgreSQL/Redis có yêu cầu lưu bền vững | Named volume **rw**, backup đúng cách | Mount data directory `:ro` hoặc dùng tmpfs vô ý |
| Token và private key | Secrets manager/Compose secrets, phân quyền/rotation | Coi `:ro` là cơ chế quản lý secrets hoàn chỉnh |
| Source code cần hot reload trên host | Bind mount; chọn `:ro` nếu app chỉ đọc source | Bật `rw` không cần thiết cho code không được container sửa |
| CI tích hợp cần cấu hình đầu vào bất biến trong job | Image version hóa hoặc bind `:ro` tới dữ liệu test xác định | Dùng thư mục host thay đổi không kiểm soát và mong kết quả tái tạo |

**Lời khuyên:** áp dụng nguyên tắc **quyền ghi tối thiểu**. Hãy bắt đầu với mount read-only nếu dữ liệu chỉ là đầu vào; chỉ chuyển sang writable khi bạn có thể giải thích rõ ai ghi, ghi gì, vòng đời ra sao và có cần dữ liệu tồn tại về sau không.

## 10. Lỗi thường gặp và chẩn đoán

| Hiện tượng | Khả năng nguyên nhân | Cách giải quyết |
| --- | --- | --- |
| `Read-only file system` khi app ghi cấu hình | Đường dẫn đã gắn `:ro`, app vẫn cố ghi | Tách output/state sang mount writable; không bỏ `:ro` nếu đó là dữ liệu đầu vào |
| Nginx crash sau khi thêm `read_only: true` ở cấp service | Nginx cần ghi cache/PID/socket vào rootfs | Xác định write paths và cấp tmpfs/volume riêng phù hợp; hoặc chỉ đặt site bind `:ro` |
| File host không thấy trong container | Source path sai hoặc thư mục chưa tồn tại | Kiểm tra vị trí `compose.yaml`, path tương đối, `config` và bind mount; dùng `create_host_path: false` để bắt lỗi thiếu source |
| Tệp cấu hình biến thành thư mục rỗng | Short bind có thể tạo host path dạng directory khi thiếu | Tạo đúng file/dir nguồn trước; dùng long syntax và `bind.create_host_path: false` |
| File source đổi trên host nhưng app vẫn đọc giá trị cũ | App chỉ đọc cấu hình lúc startup hoặc có cache | Reload/restart app theo tài liệu của nó, kiểm tra file đã mount |
| Container không thể ghi `/tmp` khi rootfs readonly | Chưa cấp tmpfs hoặc quyền/mode không phù hợp | Thêm tmpfs `/tmp` và kiểm tra quyền, giới hạn tài nguyên |
| Mount `:ro` nhưng app vẫn có thể sửa dữ liệu khác | Các mount/path khác vẫn `rw` | Kiểm tra **từng mount** và rootfs, thu hẹp các write paths |
| Container đọc được secret dù file `:ro` | Read-only chỉ ngăn ghi, không ngăn đọc | Giới hạn service được cấp quyền, secret store, không log và hạn chế egress |
| Test chạy trên máy A nhưng lỗi quyền trên máy B | Host filesystem permission, UID/GID hoặc nền tảng khác nhau | Kiểm tra quyền đọc/ghi phù hợp, tránh `chmod 777` tùy tiện |
| Tmpfs biến mất sau recreate | Dữ liệu tạm không được thiết kế tồn tại lâu | Chuyển dữ liệu cần giữ sang named volume |
| Thêm volume `:ro` mà muốn app tạo file lần đầu | Không có quyền ghi trên mount đó | Chuẩn bị dữ liệu trước bằng job writer/provisioning rồi mount read-only cho reader |
| HTTP từ host lỗi nhưng app chạy | Không liên quan trực tiếp đến `:ro`: có thể sai port, network hoặc healthcheck | Dùng `docker compose ps`, `logs` và kiểm tra cổng, tên service |
| Docker Compose báo mount config không hợp lệ | Sai cấp YAML hoặc thiếu trường `type/source/target` | Dùng `docker compose config --quiet`, so sánh short/long syntax |
| Thêm `read_only: true` mà DB không chạy | Data directory DB cần ghi | Giữ named volume data **writable**, bảo vệ những input khác bằng `:ro` |
| File trong image “biến mất” sau khi mount | Mount che nội dung cũ ở target path | Kiểm tra source/target; không gắn mount đè nhầm đường dẫn bắt buộc của image |

### 10.1. Quy trình kiểm tra từng tầng

1. **Cấu hình Compose:** kiểm tra `docker compose config --quiet`; với môi trường không có secret thật, xem `docker compose config` để đối chiếu `volumes`, `read_only`, `tmpfs`.
2. **Trạng thái:** `docker compose ps -a` để biết service chạy hay exit.
3. **Log:** `docker compose logs --tail=50 SERVICE` để tìm `Read-only file system`, `Permission denied` hoặc lỗi khởi động.
4. **Mount thực tế:** dùng `docker inspect` đúng container, đối chiếu `.Mounts[*].RW` và `.HostConfig.ReadonlyRootfs`.
5. **Kiểm tra hành vi:** đọc file input, thử ghi **một file thử nghiệm không nhạy cảm** ở đích đã chọn và kiểm tra exit code.
6. **Ứng dụng:** nếu quyền mount đúng nhưng app lỗi, kiểm tra đường dẫn file, user UID/GID, cú pháp config và cơ chế reload.
7. **Bảo mật:** rà soát container có quyền đọc secret nào, bind path có quá rộng không, người dùng Docker host có quyền gì.

**Cẩn trọng với lệnh debug:** `docker compose config` và `docker inspect` có thể chứa đường dẫn và biến môi trường nhạy cảm. Không sao chép toàn bộ output của hệ thống thật vào issue, chat công khai hoặc CI log.

## 11. Lưu ý triển khai trên nhiều môi trường

### 11.1. Đường dẫn host và khả năng tái tạo

Bind mount phụ thuộc dữ liệu thật trên **host chạy Docker daemon**. Nếu laptop A có `./site/index.html` khác laptop B, hai container có thể phục vụ nội dung khác nhau dù dùng cùng image và `compose.yaml`.

Để test có thể tái tạo:

- Version hóa **dữ liệu không nhạy cảm** cần thiết cho bài test hoặc đóng gói vào image.
- Dùng long syntax `create_host_path: false` để phát hiện thiếu thư mục nguồn thay vì tự tạo rỗng.
- Dùng `:ro` để ngăn container tự sửa fixture đầu vào và gây ảnh hưởng lần test sau.
- Giữ tách biệt thư mục đầu vào, thư mục output và nơi chứa secrets.
- Xác nhận đường dẫn tương đối theo vị trí file Compose và cách gọi `-f`/project directory của hệ thống CI.

Với Docker Desktop, mount có thể đi qua VM/chức năng chia sẻ thư mục của nền tảng; hiệu năng và quyền truy cập có thể khác native Linux. Không suy đoán chỉ từ ví dụ Linux rằng UID/GID và hành vi filesystem sẽ giống trên mọi hệ điều hành.

### 11.2. Tương tác với healthcheck và dependency

Một service có thể dùng `depends_on: condition: service_healthy` để chờ ứng dụng khác sẵn sàng, nhưng quan hệ này **không sửa** quyền mount. Nếu chương trình fail vì thiếu quyền ghi, healthcheck cũng có thể fail liên tiếp.

Không đưa token/password vào lệnh healthcheck hoặc log khi đang kiểm tra quyền mount. Nếu cần xác minh chương trình load được file config, hãy kiểm tra endpoint trạng thái hoặc hành vi không nhạy cảm, không in nội dung file bí mật.

### 11.3. Khi nào cần thay vì chỉ mount read-only?

Một ứng dụng thực sự có yêu cầu **filesystem bất biến tuyệt đối, sandbox hoặc cô lập mạnh** sẽ cần nhiều lớp kiểm soát hơn `:ro`: container user không đặc quyền, bỏ capabilities không cần thiết, không mount Docker socket, giới hạn network/egress, chính sách AppArmor/SELinux/seccomp phù hợp, secrets management, và kiểm soát quyền truy cập host/daemon. Read-only mount là một phần của **least privilege**, không phải biên giới bảo mật duy nhất.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Dạng `./config:/etc/app:ro` ngăn ai ghi vào thư mục cấu hình?

**Đáp án:** Nó ngăn tiến trình trong container ghi **qua mount `/etc/app`**. Người có quyền trên host vẫn có thể sửa `./config`; nó cũng không ngăn app ghi sang một đường dẫn khác đang writable.

**Câu 2.** Hãy viết long syntax tương đương với `"./site:/usr/share/nginx/html:ro"`.

**Đáp án:**

```yaml
volumes:
  - type: bind
    source: ./site
    target: /usr/share/nginx/html
    read_only: true
```

Có thể bổ sung `bind.create_host_path: false` nếu muốn tránh Compose tạo nhầm source path khi chưa tồn tại.

**Câu 3.** `read_only: true` ở cấp service có khiến named volume `data:/data` tự chuyển thành read-only không?

**Đáp án:** Không. Nó đặt root filesystem của container ở chế độ chỉ đọc; quyền ghi của từng volume/mount được cấu hình riêng. Muốn hạn chế mount `/data`, thêm `:ro` hoặc `volumes[*].read_only: true`.

**Câu 4.** Vì sao một app có rootfs read-only vẫn tạo được file `/tmp/file.txt` khi có `tmpfs: ["/tmp"]`?

**Đáp án:** Vì `/tmp` là một mount tmpfs writable riêng, không thuộc lớp rootfs read-only phía dưới. Dữ liệu này mang tính tạm thời, không dùng để lưu bền vững.

**Câu 5.** Có nên mount `pgdata:/var/lib/postgresql/data:ro` cho PostgreSQL đang hoạt động không?

**Đáp án:** Không. PostgreSQL cần ghi dữ liệu, WAL và metadata trong data directory. Dùng named volume writable cho data; áp dụng read-only cho những file đầu vào riêng thực sự không cần sửa.

**Câu 6.** Nếu service `writer` gắn named volume `shared:/output` với quyền ghi còn `reader` gắn `shared:/input:ro`, writer có ghi được không?

**Đáp án:** Có, nếu quyền file cho phép. `:ro` chỉ ràng buộc mount của `reader`, không khóa Docker volume toàn cục.

**Câu 7.** File host `./config/settings.yaml` bị sửa từ editor khi container đang chạy với `:ro`. Container có thể thấy bản mới không?

**Đáp án:** Có thể, vì read-only hạn chế **container ghi lên nguồn**, không ngăn host thay đổi nguồn. Chương trình có đọc lại hay cache nội dung còn phụ thuộc cơ chế reload của ứng dụng.

**Câu 8.** Tại sao nên dùng `bind.create_host_path: false` cho một thư mục cấu hình bắt buộc?

**Đáp án:** Để thiếu source path trở thành lỗi có thể phát hiện thay vì Compose vô tình tạo một thư mục rỗng (hành vi tương thích thường gặp ở short syntax), dẫn tới app chạy thiếu cấu hình.

**Câu 9.** Có thể dùng `tmpfs` để lưu vĩnh viễn báo cáo được tạo sau mỗi đợt chạy CI không?

**Đáp án:** Không. Tmpfs là dữ liệu tạm gắn với vòng đời container. Cần xuất artifact sang vị trí bền vững hoặc named volume/host storage theo yêu cầu.

**Câu 10.** Vì sao không thể coi `:ro` trên file token là bảo vệ token hoàn chỉnh?

**Đáp án:** Vì tiến trình được phép đọc vẫn có thể gửi hoặc in token ra ngoài; người có quyền host/daemon cũng có thể truy cập dữ liệu. Cần secrets management, phân quyền và kiểm soát log/network tương ứng.

## 13. Ghi nhớ

- **Nếu container chỉ cần đọc, mount dữ liệu đầu vào dưới dạng read-only.** Short syntax dùng `:ro`; long syntax dùng `read_only: true` **trên entry mount**.
- **Chế độ chỉ đọc có nhiều cấp.** `services.app.read_only: true` đặt root filesystem ở chế độ chỉ đọc, nhưng không tự khóa mọi mount khác.
- **Tmpfs dành cho ghi tạm**, không phải cách tạo dữ liệu bền vững. Nó đặc biệt hữu ích khi ứng dụng rootfs read-only vẫn cần `/tmp`.
- **Bind mount trỏ tới dữ liệu host.** `:ro` ngăn container ghi qua mount, nhưng host vẫn có thể cập nhật file; cần kiểm soát tính tái tạo của dữ liệu.
- **Named volume có thể cấp quyền khác nhau cho từng service.** Một writer có thể ghi, một reader dùng `:ro` để chỉ đọc.
- **Dữ liệu bền vững khác dữ liệu đầu vào và dữ liệu tạm.** Database cần writable named volume và backup; cấu hình chỉ đọc, scratch tmpfs, secrets có cơ chế cấp phát riêng.
- **Xác minh bằng hành vi và metadata:** `config`, `ps`, `logs`, `docker inspect ... .RW` và `ReadonlyRootfs`; không suy ra rằng service chạy được là mọi quyền mount đều đúng.
- **Read-only là một lớp giảm quyền ghi, không phải bảo mật tuyệt đối.** Không dùng nó thay thế xác thực, secrets manager, phân quyền host hoặc kiểm soát egress.

### Tài liệu chính thức để tham khảo thêm

- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/)
- [Docker Docs — Compose services: volumes](https://docs.docker.com/reference/compose-file/services/#volumes)
- [Docker Docs — Compose services: read_only](https://docs.docker.com/reference/compose-file/services/#read_only)
- [Docker Docs — Compose services: tmpfs](https://docs.docker.com/reference/compose-file/services/#tmpfs)
- [Docker Docs — Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)

Khi tách rõ **dữ liệu chỉ đọc**, **trạng thái cần ghi bền vững** và **nơi ghi tạm**, bạn có thể cấp đúng quyền cho từng service Docker Compose, giảm nguy cơ container sửa nhầm dữ liệu nguồn và vẫn giữ được khả năng chạy, kiểm thử và xử lý lỗi của ứng dụng.
