# Bind mount cho mã nguồn phát triển và cấu hình ứng dụng

Trong quá trình phát triển, lập trình viên thường muốn **sửa mã trên máy cá nhân và xem kết quả ngay trong container** mà không phải build image sau mỗi lần lưu file. Ở một trường hợp khác, ứng dụng cần đọc file cấu hình do người vận hành cung cấp mà không muốn đóng cứng cấu hình vào image. **Bind mount** là cơ chế Docker phù hợp cho cả hai nhu cầu, nhưng quyền đọc/ghi, đường dẫn nguồn và vòng đời của mount phải được thiết kế khác nhau.

Bài học thuộc chương **Bind mount và tmpfs** của mô-đun Docker, gắn với kiến thức về image, container, BuildKit, Docker Compose và vận hành an toàn. Trọng tâm là **bind mount ở thời điểm chạy container**: chia sẻ mã nguồn trong development, mount file cấu hình chỉ đọc, tránh che mất file trong image, bảo vệ dữ liệu host và chẩn đoán lỗi trên Docker Engine/Docker Desktop. Volume và tmpfs được đối chiếu để lựa chọn đúng loại lưu trữ, không dùng thay cho bind mount một cách máy móc.

Sau bài này, bạn có thể tạo một môi trường Node.js + Nginx bằng Compose, sửa mã nguồn và quan sát hot reload, cấp file Nginx bằng bind mount chỉ đọc, kiểm tra mount thực tế qua `docker inspect`, giải thích lỗi “file tồn tại trên host nhưng container không thấy”, và chọn mô hình riêng cho development và production.

## 1. Bản chất của bind mount: đường dẫn host được đưa vào container

**Bind mount** gắn một **file hoặc thư mục có sẵn trên máy chạy Docker daemon** vào một đường dẫn trong filesystem của container. Khi tiến trình container đọc đường dẫn đích, nó đọc dữ liệu ở nguồn host được mount, không đọc một bản sao mà Docker tự tạo trong image.

Ví dụ trên Linux host:

```bash
docker run --rm \
  --mount type=bind,source="$(pwd)/src",target=/workspace/src \
  alpine:3.23 ls -la /workspace/src
```

Lệnh này chỉ chạy thành công khi thư mục `src` có tồn tại, Docker daemon truy cập được nó và bạn có quyền dùng bind mount. Đường dẫn `/workspace/src` là **đích bên trong container**, không phải đường dẫn thư mục làm việc hiện tại trên host.

```mermaid
flowchart LR
    H["Host: ./app/server.js"] <-->|Bind mount rw| C["Container: /workspace/server.js"]
    EDIT["Editor trên host"] --> H
    C --> PROCESS["Node.js đọc source ở runtime"]
    IMG["Image: /workspace/server.js (nếu có)"] -.->|Bị mount che| C
    CFG["Host: ./config/default.conf"] -->|Bind mount read-only| NGINX["Nginx: /etc/nginx/conf.d/default.conf"]
```

Một số thuộc tính cốt lõi:

| Thuộc tính | Hành vi của bind mount |
| --- | --- |
| **Nguồn dữ liệu** | Đường dẫn file/thư mục phía host của Docker daemon |
| **Đường dẫn đích** | File/thư mục bên trong container, cần là đường dẫn tuyệt đối |
| **Quyền ghi mặc định** | Thường **đọc/ghi** khi không chỉ định `ro`/`readonly` |
| **Ghi trong container** | Có thể sửa trực tiếp dữ liệu nguồn trên host nếu mount đọc/ghi và quyền cho phép |
| **Ghi trên host** | Container nhìn thấy thay đổi theo cơ chế filesystem/file sharing; ứng dụng có tự reload hay không là chuyện riêng |
| **Gắn lên thư mục có dữ liệu của image** | Dữ liệu image ở điểm mount bị **che khuất**, không được tự hợp nhất |
| **Khi xóa container** | File/thư mục host vẫn tồn tại; xóa container **không xóa** nguồn bind mount |
| **Khả năng di chuyển** | Phụ thuộc đường dẫn, hệ điều hành và quyền truy cập trên máy chạy daemon |

**Quan trọng:** bind mount **không có cơ chế “copy-up nội dung image vào thư mục host”** như trường hợp Docker volume rỗng. Nếu thư mục host rỗng được mount lên `/app` có sẵn code trong image, ứng dụng có thể không còn thấy code đó.

## 2. Chọn loại mount theo mục đích

Bind mount thường là lựa chọn tốt khi **con người hoặc công cụ bên ngoài container** cần quản lý cùng file; Docker named volume thường tốt hơn cho dữ liệu do ứng dụng quản lý; tmpfs dùng cho dữ liệu tạm thời không cần duy trì lâu dài.

| Nhu cầu | Nên cân nhắc | Vì sao |
| --- | --- | --- |
| Sửa mã nguồn bằng editor trên host, chạy ứng dụng trong container | **Bind mount thư mục source** | Thay đổi file nhìn thấy ở cả hai phía |
| Đọc cấu hình Nginx hoặc ứng dụng từ file trên host | **Bind mount file `read_only`** | Cấu hình nằm ngoài image, container không được sửa file cấu hình thông thường |
| Lưu database, uploads, state bền vững | **Named volume** hoặc dịch vụ lưu trữ phù hợp | Có vòng đời độc lập với source tree và thường dễ quản lý/backup hơn |
| Cache phiên làm việc hoặc file tạm không cần giữ | **Tmpfs** hoặc vùng cache thiết kế riêng | Tránh ghi vào writable layer khi chỉ cần dữ liệu tạm |
| Chuyển bí mật vào ứng dụng | **Secret manager / Compose secrets / nền tảng tương đương** | Quản lý quyền và vòng đời secret rõ hơn bind mount tùy tiện |
| Đưa artifact/code vào image dùng production | **Dockerfile `COPY` / multi-stage build** | Image có thể tái tạo và triển khai trên nhiều host |
| Chỉ cần source trong một bước build | **BuildKit `RUN --mount=type=bind`** | Bind mount ở build khác hoàn toàn runtime mount |

Không nên quyết định chỉ theo tiêu chí “mount nào chạy nhanh hơn”. Dữ liệu do ai sở hữu, ai có quyền sửa, tồn tại bao lâu, có cần backup và có phải di chuyển sang host khác không mới là các câu hỏi thiết kế chính.

### Bind mount có phải volume không?

Trong ngôn ngữ Docker CLI và Compose, `volumes` đôi khi là tên trường chung để khai báo nhiều loại mount. Nhưng **bind mount không phải named volume**:

- Bind mount có nguồn là **đường dẫn host**.
- Named volume có tên tài nguyên và vùng lưu trữ do Docker/volume driver quản lý.
- Tmpfs không có host source path theo kiểu bind và có vòng đời tạm.

Khi kiểm tra `docker inspect`, nên đọc `Mounts[].Type` thay vì dựa vào tên trường `volumes` trong Compose để suy đoán loại lưu trữ.

## 3. Cú pháp `docker run --mount` và `-v`

Docker hỗ trợ hai cú pháp bind mount tại runtime.

### 3.1. `--mount`: cú pháp tường minh

```bash
docker run --rm \
  --mount type=bind,source="$(pwd)/app",target=/workspace \
  -w /workspace \
  node:24-alpine node --version
```

Trong lệnh:

- `type=bind` xác định loại mount.
- `source` (hoặc `src`) là đường dẫn nguồn trên **host của daemon**.
- `target` (hoặc `dst`, `destination`) là đường dẫn **trong container**.
- `-w /workspace` đặt working directory của **tiến trình**, không tạo bind mount.
- `--rm` chỉ xóa container khi thoát; thư mục `./app` trên host không bị xóa.

Ở ví dụ, nguồn `$(pwd)/app` cần tồn tại. Dùng đường dẫn tuyệt đối trong script giúp dễ nhận biết chính xác vị trí, dù những phiên bản Docker hiện đại còn hỗ trợ một số dạng đường dẫn tương đối.

Đặt chỉ đọc:

```bash
docker run --rm \
  --mount type=bind,source="$(pwd)/config",target=/etc/myapp,readonly \
  alpine:3.23 ls -la /etc/myapp
```

Đây là một mount **thư mục**. File cấu hình riêng lẻ cũng có thể được gắn bằng cách chỉ rõ file nguồn và file đích. Source/target phải tương thích về kiểu đường dẫn.

### 3.2. `-v`/`--volume`: cú pháp ngắn

```bash
docker run --rm \
  -v "$(pwd)/app:/workspace:rw" \
  node:24-alpine node --version

docker run --rm \
  -v "$(pwd)/config/default.conf:/etc/example.conf:ro" \
  alpine:3.23 cat /etc/example.conf
```

Đối với `-v`, chuỗi có dạng `host-path:container-path[:options]`. Các ký hiệu `ro`/`rw` chỉ áp dụng quyền trên mount. Việc host có cho user của container đọc/ghi file hay không còn phụ thuộc quyền filesystem và chính sách bảo mật.

**Khác biệt nguy hiểm khi source bị gõ sai:**

| Tình huống | `--mount type=bind` mặc định | `-v` bind mount |
| --- | --- | --- |
| Source host **không tồn tại** | Thường báo lỗi `bind source path does not exist` | Có thể **tự tạo thư mục** host ở vị trí đó |
| Nguồn dự định là **file cấu hình** nhưng bị sai tên | Lỗi sớm, dễ phát hiện | Có thể tạo **thư mục** thay vì file rồi dẫn tới lỗi file-vs-directory |
| Source tồn tại, quyền cho phép | Mount theo cấu hình | Mount theo cấu hình |

Docker Engine có tùy chọn `bind-create-src` để yêu cầu tạo source thư mục một cách có chủ đích với `--mount`; **không cần bật nó khi bạn muốn bảo đảm file cấu hình đã tồn tại**.

### 3.3. Docker Compose dạng ngắn và dạng dài

```yaml
services:
  app:
    image: node:24-alpine
    volumes:
      # Dạng ngắn: bind một thư mục source cho phát triển.
      - ./app:/workspace:rw
      # Dạng ngắn: file cấu hình chỉ đọc.
      - ./config/app.yml:/etc/myapp/app.yml:ro
```

Trong dự án phát triển nghiêm túc, **dạng dài** giúp phân biệt mount type và kiểm soát việc tạo đường dẫn:

```yaml
services:
  app:
    image: node:24-alpine
    volumes:
      - type: bind
        source: ./app
        target: /workspace
        bind:
          create_host_path: false
      - type: bind
        source: ./config/app.yml
        target: /etc/myapp/app.yml
        read_only: true
        bind:
          create_host_path: false
```

`bind.create_host_path: false` giúp lỗi xảy ra sớm khi source bị thiếu, thay vì vô tình tạo một thư mục host trống. `read_only: true` thể hiện ý định rằng container **chỉ được đọc cấu hình**.

Ví dụ trên là **minh họa cú pháp**, chưa phải ứng dụng có thể chạy hoàn chỉnh: cả `./app` và `./config/app.yml` phải tồn tại và image phải có chương trình phù hợp. Phần lab tiếp theo cung cấp toàn bộ file cần thiết.

## 4. Lab 1 — Phát triển Node.js với source bind mount

Ta tạo một HTTP server không cần package ngoài Node.js, giúp tập trung vào **bind mount và hot reload**. Khi sửa `server.js` trên host, tiến trình trong container sử dụng phiên bản file đang được mount. `node --watch` giúp ứng dụng restart khi nhận sự kiện file thay đổi.

**Yêu cầu:** Docker Engine chạy Linux container, Docker Compose v2, quyền tải image Node.js và Nginx; có một editor hoặc terminal để sửa file. Ví dụ lệnh dùng Bash/POSIX shell; trên PowerShell có thể tạo file bằng editor và chạy các lệnh `docker compose` y hệt.

### Bước 1. Tạo cấu trúc thư mục

```text
bind-config-lab/
├── compose.yaml
├── app/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── server.js
└── config/
    └── default.conf
```

Tạo trước cả hai thư mục `app/` và `config/`. Nhờ vậy khi dùng `create_host_path: false`, Compose sẽ không cần tạo bất kỳ source path nào thay bạn.

### Bước 2. Tạo file `app/server.js`

```javascript
const http = require("node:http");

// Đổi dev-v1 thành dev-v2 để kiểm tra hot reload.
const version = "dev-v1";

const server = http.createServer((req, res) => {
  res.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" });
  if (req.url === "/healthz") {
    res.end("ok\n");
    return;
  }
  res.end("source from bind mount: " + version + "\n");
});

server.listen(3000, "0.0.0.0", () => {
  console.log("server listening on :3000");
});

process.on("SIGTERM", () => {
  server.close(() => process.exit(0));
});
```

Server nghe trên `0.0.0.0:3000` **bên trong container**, để service Nginx trong cùng mạng Compose truy cập. Phần `healthz` dùng cho kiểm tra cơ bản; ví dụ chưa thêm production healthcheck, authentication, rate limiting hoặc logging chuyên biệt.

### Bước 3. Tạo Dockerfile cho ứng dụng

File `app/Dockerfile`:

```dockerfile
FROM node:24-alpine

WORKDIR /workspace
COPY server.js ./

EXPOSE 3000
CMD ["node", "server.js"]
```

Dockerfile sao chép `server.js` để image **tự chạy được khi không có bind mount**. Nhưng trong môi trường phát triển, ta sẽ mount `./app` lên `/workspace`; file được mount **che file đã `COPY` vào image** tại cùng đường dẫn.

File `app/.dockerignore`:

```dockerignore
node_modules
.git
.env
.env.*
*.log
coverage
dist
```

`.dockerignore` loại file không cần trong build context, **không kiểm soát nội dung runtime bind mount**. Dù `node_modules` bị ignore khi build, nếu nó tồn tại trong `./app` trên host và mount cả thư mục, container vẫn có thể thấy nó tại `/workspace/node_modules`. Đây là hai phạm vi khác nhau.

### Bước 4. Chạy container bằng bind mount trực tiếp

Từ thư mục `bind-config-lab`:

```bash
docker run --rm \
  --name ps006-node-cli \
  --mount type=bind,source="$(pwd)/app",target=/workspace \
  -w /workspace \
  -p 127.0.0.1:18081:3000 \
  node:24-alpine node --watch server.js
```

Ở một terminal khác:

```bash
curl http://127.0.0.1:18081/
curl http://127.0.0.1:18081/healthz
```

Kết quả dự kiến:

```text
source from bind mount: dev-v1
ok
```

Thử sửa hằng `version` trong `app/server.js` thành `"dev-v2"` trên máy phát triển, lưu file rồi gọi lại endpoint. Khi sự kiện filesystem được truyền đúng, `node --watch` restart ứng dụng và bạn sẽ thấy `dev-v2`.

**Giới hạn quan trọng:** khả năng nhận **filesystem events** qua bind mount còn phụ thuộc OS, Docker Desktop, file sharing, editor và công cụ watch. File mới có thể đã xuất hiện trong container nhưng watcher không tự restart. Nếu chưa thấy v2, hãy kiểm tra nội dung file qua container và restart tiến trình/container một cách có kiểm soát; đừng vội kết luận bind mount không hoạt động.

Dừng bài lab trực tiếp bằng `Ctrl+C` ở terminal chạy `docker run`. Với `--rm`, container được xóa khi kết thúc; mã nguồn trên host không bị xóa.

## 5. Lab 2 — Cấp cấu hình Nginx bằng file bind mount chỉ đọc

Ứng dụng thường cần file cấu hình có thể khác nhau theo môi trường, ví dụ Nginx reverse proxy. Thay vì build một image mới chỉ để đổi route proxy, ta đưa **file cấu hình riêng lẻ trên host** vào container.

### Bước 1. Tạo file `config/default.conf`

```nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://app:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

File này dành cho **container Nginx chạy chung mạng với Compose service `app`** ở Lab 3. Tên `app` là DNS name do Compose cung cấp cho service, không phải hostname có thể được giải quyết từ bất kỳ container nào ngoài project.

Khi mount lên `/etc/nginx/conf.d/default.conf`, file host sẽ **che file cấu hình mặc định** do image Nginx cung cấp ở đúng đường dẫn đó. Những file khác trong `/etc/nginx` không bị che nếu ta chỉ mount một file.

### Bước 2. Hiểu sự khác nhau giữa mount file và mount thư mục

| Lựa chọn | Đường dẫn nguồn | Đường dẫn trong container | Tác động |
| --- | --- | --- | --- |
| **File → file** | `./config/default.conf` | `/etc/nginx/conf.d/default.conf` | Chỉ thay nội dung cấu hình mặc định ở file đó |
| **Thư mục → thư mục** | `./config` | `/etc/nginx/conf.d` | **Che toàn bộ** nội dung có sẵn trong thư mục `conf.d` |
| **File → thư mục** hoặc ngược lại | Không khớp kiểu | Không khớp kiểu | Có thể lỗi `not a directory`/`is a directory` khi mount |

Với file cấu hình cần sửa đúng một file, **mount file → file** thường ít gây tác động ngoài ý muốn hơn mount cả thư mục. Tuy nhiên, editor có thể **ghi file mới rồi rename thay thế file cũ** khi Save; với single-file bind mount, container có thể tiếp tục nhìn thấy inode/file cũ hoặc gặp lỗi ghi/rename trên host, tùy nền tảng. Khi cần cập nhật cấu hình, cách chắc chắn là **kiểm tra nội dung mount và tái tạo container để thiết lập mount mới**.

### Bước 3. Không tự thêm secret vào file cấu hình

File `default.conf` trong lab chứa routing thông thường và **không chứa mật khẩu/token**. Nếu ứng dụng cần khóa TLS, password hay API token, không nên đưa chúng bừa vào repository hoặc mount cả thư mục nhạy cảm. Hãy dùng Compose secrets, secret manager hay cơ chế cấp secret của nền tảng, đồng thời đặt quyền file phù hợp.

`read_only: true` bảo vệ file host khỏi việc tiến trình container ghi trực tiếp qua mount; nó **không mã hóa nội dung**, không ngăn tiến trình được phép đọc file và không bảo vệ file host khỏi thay đổi được thực hiện bởi editor/admin trên host.

## 6. Lab 3 — Kết hợp Node.js và Nginx trong Docker Compose

Ta ghép hai lab thành một môi trường phát triển:

- Service `app` bind **thư mục mã nguồn** ở chế độ đọc/ghi, dùng `node --watch`.
- Service `web` bind **một file cấu hình Nginx** ở chế độ chỉ đọc.
- Chỉ Nginx xuất bản cổng HTTP ra loopback của host, ứng dụng Node trao đổi qua mạng nội bộ Compose.

### Bước 1. Tạo `compose.yaml`

```yaml
name: bind-config-lab

services:
  app:
    build:
      context: ./app
    working_dir: /workspace
    command: ["node", "--watch", "server.js"]
    environment:
      NODE_ENV: development
    volumes:
      - type: bind
        source: ./app
        target: /workspace
        bind:
          create_host_path: false

  web:
    image: nginx:1.28-alpine
    depends_on:
      - app
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - type: bind
        source: ./config/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
```

**Giải thích các thiết lập:**

| Trường | Vai trò |
| --- | --- |
| `build.context: ./app` | Build image Node từ `app/Dockerfile` |
| `working_dir: /workspace` | Đặt working directory của tiến trình Node |
| `command: ["node", "--watch", "server.js"]` | Ghi đè CMD để bật watcher cho development |
| `source: ./app`, `target: /workspace` | Source code trên host xuất hiện trong container |
| `source: ./config/default.conf` | Mount đúng file cấu hình Nginx, không phải toàn thư mục |
| `read_only: true` | Nginx không được phép sửa file cấu hình qua mount trong điều kiện thông thường |
| `create_host_path: false` | Báo lỗi sớm nếu source không tồn tại |
| `127.0.0.1:18080:80` | Chỉ publish cổng Nginx trên loopback host cho lab local |

Với Compose chạy trên local Docker runtime, đường dẫn `./app` và `./config/default.conf` được giải quyết tương đối với **thư mục Compose file**. Với nhiều file `-f` hoặc mô hình non-local deployment, quy tắc path cần được kiểm tra theo Compose version/cách gộp file; không coi mọi máy có cùng đường dẫn tuyệt đối.

### Bước 2. Kiểm tra cấu hình trước khi chạy

```bash
docker compose version
docker compose config
docker compose build
```

`docker compose config` giúp xem cấu hình Compose đã được hợp nhất và các đường dẫn; nó **không tự chứng minh file bên trong container có thể đọc được** hoặc watcher hoạt động. Lệnh `build` dùng Dockerfile; source bind mount được gắn ở thời điểm **tạo container**, không có mặt trong bước `RUN` của Dockerfile.

### Bước 3. Khởi động và kiểm thử

```bash
docker compose up -d
docker compose ps
docker compose logs --tail 50 app
docker compose logs --tail 50 web
```

Gọi endpoint qua Nginx:

```bash
curl http://127.0.0.1:18080/
curl http://127.0.0.1:18080/healthz
```

Đầu ra dự kiến:

```text
source from bind mount: dev-v1
ok
```

Nếu `web` khởi động trước khi `app` thực sự sẵn sàng, yêu cầu đầu tiên có thể lỗi (ví dụ HTTP 502), sau đó thành công. `depends_on` dạng ngắn chỉ điều phối thứ tự start cơ bản, **không phải readiness check**. Muốn điều phối chắc chắn hơn, bổ sung healthcheck và `depends_on.condition: service_healthy` khi phù hợp.

### Bước 4. Sửa mã mà không build image lại

Đổi `version` trong `app/server.js` thành `"dev-v2"` và lưu file. Xem:

```bash
docker compose exec app cat /workspace/server.js
docker compose logs --tail 30 app
curl http://127.0.0.1:18080/
```

Nếu watcher nhận sự kiện, bạn sẽ thấy `dev-v2` mà **không cần `docker compose build`**. Nếu nội dung ở `/workspace/server.js` đã là v2 nhưng HTTP vẫn trả v1, vấn đề có thể là **watcher hoặc tiến trình chưa reload**, không phải mount mất file. Hãy thử:

```bash
docker compose restart app
curl http://127.0.0.1:18080/
```

`restart` làm tiến trình đọc lại file được mount nhưng **không build lại image** và không tự áp mọi thay đổi cấu hình Compose vừa sửa. Để áp thay đổi mount/port/environment trong Compose, thường phải **recreate** container.

### Bước 5. Kiểm tra mount thực tế

```bash
docker compose ps -q app
docker compose ps -q web

# Thay CONTAINER_ID_APP/WEB bằng ID thực từ hai lệnh trên:
docker inspect --format '{{json .Mounts}}' CONTAINER_ID_APP
docker inspect --format '{{json .Mounts}}' CONTAINER_ID_WEB
```

Ở container `app`, mong đợi một entry `Type: "bind"`, `Destination: "/workspace"`, `RW: true`. Ở container `web`, entry cấu hình có `Destination: "/etc/nginx/conf.d/default.conf"` và `RW: false`. Đừng dựa vào `docker compose config` một mình; `docker inspect` cho thấy **mount của container thực tế đang chạy**.

### Bước 6. Xác minh cấu hình chỉ đọc

```bash
docker compose exec web nginx -t

# Lệnh cố ý thử ghi vào file mount (được kỳ vọng THẤT BẠI):
docker compose exec web sh -c \
  'echo "# unwanted" >> /etc/nginx/conf.d/default.conf'
```

Lệnh thử ghi được kỳ vọng báo `Read-only file system` hoặc `Permission denied`. Đây là kết quả đúng. Không tự bật quyền ghi chỉ để làm lệnh thử trên thành công.

### Bước 7. Cập nhật file Nginx

Để thay đổi proxy, sửa `config/default.conf` trên host. Trước khi áp dụng trong ứng dụng thật, kiểm tra cú pháp và cách Nginx reload. Với **single-file bind mount**, editor có thể thực hiện thao tác thay thế file bằng rename, nên việc chỉ chạy `nginx -s reload` không bảo đảm container đọc đúng file host mới.

Cách dễ dự đoán trong lab:

```bash
# Tái tạo riêng Nginx để thiết lập mount đến file hiện tại.
docker compose up -d --no-deps --force-recreate web

# Kiểm tra cú pháp sau khi mount và trạng thái:
docker compose exec web nginx -t
docker compose logs --tail 50 web
```

Nếu file cấu hình sai, Nginx có thể không khởi động; trước khi sửa hãy kiểm tra nội dung file host rồi chạy lại. Trên production, cần chiến lược validate cấu hình **trước khi thay container**, healthcheck và rollback; `--force-recreate` của lab không tự tạo triển khai không gián đoạn.

### Bước 8. Dọn lab

```bash
# Chạy từ đúng thư mục bind-config-lab.
docker compose down
```

Lệnh này xóa các container/network do Compose project tạo, **không xóa thư mục `app/` và `config/` trên host**. Bài lab không sử dụng named volume nên không cần `down -v`. Giữ lại source/config để làm bài tập tiếp theo nếu muốn.

## 7. Read-only configuration: an toàn hơn nhưng không bất biến tuyệt đối

Đối với file cấu hình trên host, nên mặc định cân nhắc mount **chỉ đọc**:

```bash
docker run --rm \
  --mount type=bind,source="$(pwd)/config/default.conf",target=/tmp/default.conf,readonly \
  alpine:3.23 cat /tmp/default.conf
```

Ví dụ chỉ đọc file, không chạy Nginx. Nó minh họa rằng `readonly` ngăn container ghi **qua mount**, không ngăn host thay đổi file.

### Đọc/ghi, quyền filesystem và quyền ứng dụng

| Cơ chế | Có tác dụng gì? | Không giải quyết gì? |
| --- | --- | --- |
| `read_only: true` trên bind | Ngăn ghi vào mount trong container theo chính sách mount | Không ngăn host/admin sửa file, không mã hóa |
| `USER` không đặc quyền | Giảm quyền của tiến trình trong container | Không đảm bảo mọi file bind đều đúng UID/GID |
| Quyền file host, ACL, SELinux/AppArmor | Quyết định tiến trình có được đọc/ghi theo luật OS | Không tự bảo vệ source khỏi lỗi deploy/gắn sai đường dẫn |
| `read_only: true` cho root filesystem Compose | Hạn chế ghi vào **root filesystem** của container | Không tự đặt mọi bind/volume thành chỉ đọc |
| Secret manager/Compose secrets | Cấp và quản lý dữ liệu nhạy cảm có chủ đích | Vẫn phải bảo vệ process, log và quyền của secret consumer |

Nếu Nginx đọc cấu hình bình thường nhưng không ghi được, `read_only: true` đang phát huy tác dụng. Nếu ứng dụng khác yêu cầu **tự sinh hoặc sửa file cấu hình**, hãy tách dữ liệu **chỉ đọc** khỏi thư mục **state/cache ghi được** thay vì mở quyền cho cả thư mục chứa bí mật.

### Config và secret không giống nhau

- **Config**: dữ liệu thông thường như route, timeout, feature setting, template không nhạy cảm.
- **Secret**: password, token, private key, credential; cần quy trình bảo vệ và rotation.

Trong Compose, `configs` và `secrets` giúp khai báo tài nguyên được cấp cho service một cách rõ ràng. Với Docker Compose cục bộ, một số thực thi có thể dùng bind mount phía dưới để hiện thực các tính năng đó; **không suy ra tự động có mã hóa, rotation hoặc mọi hành vi giống Docker Swarm/Kubernetes**. Với production, lựa chọn nguồn quản lý secrets phụ thuộc nền tảng và chính sách tổ chức.

## 8. Bind mount dễ che dữ liệu có sẵn trong image

Giả sử Dockerfile chứa:

```dockerfile
FROM node:24-alpine
WORKDIR /workspace
COPY server.js ./server.js
CMD ["node", "server.js"]
```

Nếu gắn một **thư mục host rỗng** vào `/workspace`, file `/workspace/server.js` từ image không xuất hiện dưới mount. Đây là hành vi đúng của Linux mount, không phải Docker đã xóa file trong image.

```text
Image filesystem:
  /workspace/server.js    <- file đã COPY khi build

Host ./empty/
  (trống)

Container khi ./empty bind vào /workspace:
  /workspace/             <- nhìn thấy thư mục host trống
  /workspace/server.js    <- không nhìn thấy file image lúc mount
```

**Khắc phục:** xác định đường dẫn nào thật sự cần bind, ưu tiên **mount thư mục con** khi ứng dụng không cần thay thế toàn bộ workspace, hoặc giữ source ở image cho môi trường production. Nếu cần đọc nội dung image gốc, tạo một container khác **không có bind mount đó**; không cố gắng `umount` thủ công trong container đang chạy.

### Volume rỗng không có cùng hành vi ban đầu

Docker named volume **rỗng** khi gắn vào thư mục đã có dữ liệu trong image có thể được **populate nội dung image** theo cơ chế mặc định; bind mount **không sao chép**. Đừng dùng một bind mount host rỗng rồi chờ Docker tự tạo file mẫu.

### File config có thể bị thay bằng thư mục

Sai sót phổ biến:

```yaml
services:
  web:
    image: nginx:1.28-alpine
    volumes:
      # Nếu ./config/default.conf KHÔNG tồn tại,
      # dạng ngắn có thể tạo một THƯ MỤC trên host:
      - ./config/default.conf:/etc/nginx/conf.d/default.conf:ro
```

Lúc đó container có thể lỗi kiểu `not a directory` khi mount, hoặc Nginx không đọc được file. Sửa bằng cách **tạo file source đúng kiểu trước** và chọn dạng dài với `bind.create_host_path: false`. Không sửa bằng cách cấp `privileged` hoặc tự động xóa thư mục host khi chưa xác minh đó là dữ liệu gì.

## 9. Node.js có dependency: tránh ghi đè `node_modules`

Lab 1 dùng Node core modules nên không có `node_modules`. Với ứng dụng thật, thư viện Node có thể chứa binary native và phụ thuộc OS/CPU. Khi bind cả `./app:/workspace`, thư mục `node_modules` từ image có thể bị **che** bởi thư mục host, và thư viện cài trên macOS/Windows có thể không chạy trong Linux container.

### Mẫu cấu hình khi ứng dụng cần npm packages

Giả sử `app/package.json` và `app/package-lock.json` tồn tại và hợp lệ. Dockerfile:

```dockerfile
FROM node:24-alpine
WORKDIR /workspace
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
CMD ["npm", "run", "dev"]
```

Compose cho development:

```yaml
services:
  app:
    build: ./app
    working_dir: /workspace
    volumes:
      - type: bind
        source: ./app
        target: /workspace
        bind:
          create_host_path: false
      - type: volume
        source: app-node-modules
        target: /workspace/node_modules
    command: ["npm", "run", "dev"]

volumes:
  app-node-modules:
```

**Điểm chính:**

- `/workspace` hiển thị code từ host.
- `/workspace/node_modules` là **mount volume riêng**, thay thế vùng tương ứng của bind source và chứa dependency được cài trong môi trường container.
- Nếu volume mới và rỗng, Docker có thể populate thư mục `node_modules` từ image theo quy tắc volume. Nhưng đừng dựa vào copy-up để quản lý nâng cấp dependency.
- Khi `package-lock.json` đổi, **volume cũ không tự đồng bộ** package mới từ image. Cần chạy `npm ci` trong môi trường container với quyền và filesystem phù hợp, hoặc chủ động tái tạo volume dev sau khi xác nhận không chứa dữ liệu quan trọng.

Ví dụ cập nhật dependency cho volume dev hiện có:

```bash
# Chỉ dùng cho dự án đã khai báo package.json/lockfile thật.
docker compose exec app npm ci
```

Lệnh này cài dependency vào `/workspace/node_modules` trên volume đang gắn; tránh cài package Linux trực tiếp lên source host. Mỗi package manager cần đường dẫn cache và quy tắc install riêng; với Python venv, Go module hoặc Java Maven/Gradle không nên sao chép nguyên mẫu `node_modules`.

**Đừng dùng `docker compose down -v` trên project có dữ liệu quan trọng chỉ để “sửa dependency”.** Lệnh đó có thể xóa toàn bộ named volume do project quản lý, không chỉ volume packages.

## 10. Đường dẫn host, Docker Desktop và remote Docker daemon

Bind mount tạo phụ thuộc **vào máy thực thi Docker daemon**, không đơn giản vào máy đang chạy lệnh CLI.

### 10.1. Linux Docker Engine

Trên Linux, daemon và CLI thường cùng host nên `source="$(pwd)/app"` có thể trỏ đúng thư mục vừa tạo. Nhưng nếu `docker context` đang trỏ tới **daemon ở máy khác**, source path phải tồn tại trên **máy daemon**, không phải laptop của người dùng.

```bash
docker context show
docker info --format '{{.OperatingSystem}}'
```

Hai lệnh giúp nhận biết context/daemon đang dùng; đừng truyền bí mật hoặc lệnh mount nhạy cảm cho daemon không thuộc quyền quản lý của bạn.

### 10.2. Docker Desktop trên Windows/macOS

Docker Desktop chạy Linux daemon trong một VM/backend và cung cấp cơ chế **chia sẻ đường dẫn host** để bind mount từ Windows/macOS vào Linux container. Vì vậy:

- Đường dẫn, phân biệt chữ hoa/chữ thường, symlink và quyền file có thể khác Linux native.
- Tốc độ đọc nhiều file nhỏ và tín hiệu file-change có thể khác, ảnh hưởng hot reload.
- Nếu file nằm ngoài vùng được chia sẻ/cho phép, mount có thể lỗi quyền hoặc file sharing.
- Không mặc định đường dẫn nguồn trong `docker inspect .Mounts` giống hệt đường dẫn hiển thị trong Explorer/Finder.

Với dự án lớn, cân nhắc bố trí workspace ở filesystem thích hợp cho Docker Desktop/WSL2 và dùng các tính năng đồng bộ file được phiên bản Desktop hỗ trợ nếu thật sự cần. **Không bỏ qua việc kiểm tra mã nguồn có được đồng bộ đúng không** chỉ vì image build thành công.

### 10.3. Relative paths trong Compose

Compose dạng local có thể hiểu `./app` tương đối với thư mục chứa Compose file, nhưng với **remote deployment** relative bind paths có thể bị từ chối hoặc không phù hợp. Khi mang project sang host khác, cần chuẩn hóa vị trí source/biến cấu hình và đảm bảo host đích có file tương ứng.

**Không hardcode đường dẫn cá nhân** như `C:\Users\alice\...` hoặc `/home/alice/...` trong file Compose dùng chung, trừ khi đó là ràng buộc hạ tầng đã được thiết kế rõ.

## 11. Quyền sở hữu, user namespace và SELinux

Bind mount không tự điều chỉnh UID/GID để khớp với container. Trên Linux, tiến trình trong container được kiểm tra quyền truy cập đối với inode của host theo mapping user namespace và chính sách bảo mật tương ứng.

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra |
| --- | --- | --- |
| Editor host sửa được nhưng app container không ghi được | User của container không có quyền ghi đường dẫn host | `id` bên trong container, owner/mode/ACL trên host |
| App tạo file rồi host không sửa/xóa được | Process container dùng UID/GID không phù hợp với user host | `ls -ln` trên host và `id` trong container |
| Có quyền Unix nhưng vẫn `Permission denied` | SELinux/AppArmor, rootless/userns, filesystem sharing | Daemon logs, security policy và context |
| Mount `ro` nhưng app muốn tạo cache trong đó | Đặt cache chung với thư mục config/source readonly | Tách thư mục cache hoặc dùng volume/tmpfs phù hợp |
| Bind hoạt động ở laptop nhưng không ở CI | Source path/permissions khác trên CI runner | Kiểm tra build/deploy context và UID/GID |

### Không giải quyết bằng `chmod -R 777`

Chỉnh toàn bộ source về chế độ world-writable hoặc chạy container `--privileged` để vượt lỗi quyền là rủi ro và hiếm khi cần thiết. Hãy ưu tiên:

1. Chọn UID/GID phù hợp khi chạy container development, hoặc thiết kế quyền nhóm/ACL rõ ràng.
2. Đặt riêng thư mục đầu ra mà ứng dụng cần ghi.
3. Mount file cấu hình chỉ đọc và mount nơi lưu dữ liệu theo quyền tối thiểu.
4. Kiểm tra rootless mode, user namespace remapping và chính sách host nếu có.

Trên những host dùng SELinux, tùy chọn `:z` hoặc `:Z` với một số cách khai báo bind mount có thể relabel dữ liệu host cho mục đích chia sẻ/private. **Việc relabel thay đổi metadata bảo mật trên host** và có thể gây tác động nghiêm trọng nếu áp dụng trên thư mục hệ thống hoặc home rộng. Không thêm `:Z` vào `/home`, `/usr` hoặc workspace không hiểu rõ chính sách; tra tài liệu Docker và quản trị viên hệ thống trước khi dùng.

## 12. Bind mount, tmpfs và root filesystem chỉ đọc

Tên chương có cả tmpfs vì đây cũng là lựa chọn lưu dữ liệu ngoài writable layer, nhưng **không nên dùng tmpfs để thay bind mount source code**.

### So sánh tại runtime

| Đặc điểm | Bind mount | Named volume | Tmpfs |
| --- | --- | --- | --- |
| Nguồn | File/thư mục host | Docker/volume driver | Vùng lưu trữ tạm do kernel quản lý |
| Đọc/chỉnh cùng file bằng editor host | **Có**, nếu đường dẫn được chia sẻ | Không trực tiếp như bind, cần công cụ phù hợp | Không phải mục đích |
| Dữ liệu có thể tồn tại khi container bị xóa | **Có**, file host không bị xóa | **Có**, nếu không xóa volume | **Không** sau khi tmpfs bị tháo |
| Có thể mount readonly | **Có** | **Có** | Theo khả năng tùy chọn mount |
| Copy dữ liệu image vào nguồn lúc gắn | **Không** | Có thể copy-up khi volume rỗng | **Không** |
| Dùng cho | Development source, config file, host-specific data | Database/uploads/state | Scratch/session/cache tạm |

### Ví dụ tmpfs cho dữ liệu tạm

```bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,size=32m,mode=1777 \
  alpine:3.23 sh -c 'echo temporary > /tmp/test.txt; cat /tmp/test.txt'
```

Ở đây root filesystem được yêu cầu chỉ đọc, nhưng tiến trình vẫn ghi vào `/tmp` là tmpfs được cấp riêng. File tạm **không còn sau khi container dừng**, không được đưa về thư mục host. Tmpfs sử dụng tài nguyên bộ nhớ và **được tính vào memory cgroup**; dung lượng cấu hình không làm tăng hạn mức RAM của container, dữ liệu có thể bị swap theo cấu hình host. Vì vậy không tuyên bố tmpfs bảo đảm bí mật không bao giờ chạm đĩa vật lý.

### Ví dụ Compose kết hợp bind và tmpfs

```yaml
services:
  worker:
    image: alpine:3.23
    command: ["sh", "-c", "cat /etc/myapp/app.conf; echo ok > /tmp/status; sleep 30"]
    read_only: true
    volumes:
      - type: bind
        source: ./config/app.conf
        target: /etc/myapp/app.conf
        read_only: true
        bind:
          create_host_path: false
    tmpfs:
      - /tmp:rw,size=32m,mode=1777
```

Đây là ví dụ **độc lập** với lab Nginx, cần tự tạo file `./config/app.conf` trước khi chạy. Trong production, tmpfs cũng phải xét quyền thư mục, ứng dụng có cần file ở `/run`, `/var/cache` hay không và giới hạn tài nguyên.

## 13. BuildKit bind mount không phải runtime bind mount

Đừng nhầm các cú pháp:

```dockerfile
# Tạm mount source chỉ trong một RUN của quá trình BUILD:
RUN --mount=type=bind,source=.,target=/src,readonly \
    sh -c 'ls /src'
```

với:

```bash
# Bind source khi TẠO/RUN container:
docker run --rm \
  --mount type=bind,source="$(pwd)/app",target=/workspace \
  node:24-alpine node --version
```

| Khía cạnh | BuildKit `RUN --mount=type=bind` | Docker runtime `--mount type=bind` |
| --- | --- | --- |
| Mục đích | Cấp input cho **một bước build** | Chia sẻ file host với **container chạy** |
| Vòng đời | Chỉ trong một `RUN` | Theo vòng đời mount của container |
| Source | Build context/stage/image/named context theo cấu hình BuildKit | Đường dẫn trên daemon host, hoặc host file sharing của Desktop |
| Quyền ghi mặc định | **Chỉ đọc**, `rw` ghi tạm không được lưu lại | Thường **đọc/ghi** |
| Dữ liệu thay đổi ở source | Không tự ghi lại host theo cơ chế `rw` của build | Có thể ghi trực tiếp vào host khi mount `rw` |
| Artifact được giữ | Chỉ output ghi **ngoài** build mount và được đưa vào stage | Host data tồn tại độc lập với image |

Trong Dockerfile, `COPY` là cách đưa file cần thiết vào image; `RUN --mount=type=bind` là cách mượn input tạm. Trong Compose, `volumes` của service áp dụng khi chạy container, **không tự xuất hiện trong Dockerfile `RUN`**.

## 14. Cấu hình development khác production

Bind mount source code giúp tăng tốc phát triển nhưng có thể gây rủi ro nếu sao chép nguyên cấu hình vào môi trường production:

- Container phụ thuộc một **đường dẫn cụ thể trên host**; đổi node/host có thể không tìm thấy source.
- Mã ứng dụng có thể thay đổi ngoài quy trình build và kiểm thử image.
- Mount đọc/ghi có thể cho tiến trình container thay đổi repository của host.
- Hot reload/watch mode không phải cấu hình tối ưu cho tài nguyên và ổn định production.
- File cấu hình trên host có thể không được quản lý version/backup rõ ràng.

### Tách file Compose development

Một cách tổ chức:

```text
project/
├── compose.yaml          # cấu hình chạy mặc định
├── compose.dev.yaml      # chỉ các mount/hot reload phục vụ dev
├── app/
└── config/
```

Ví dụ cấu hình phát triển trong file `compose.dev.yaml`:

```yaml
services:
  app:
    command: ["node", "--watch", "server.js"]
    volumes:
      - type: bind
        source: ./app
        target: /workspace
        bind:
          create_host_path: false
```

Chạy bằng các file được chỉ định rõ:

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --build
```

Đây là **mẫu tách override**, không thể chạy riêng nếu `compose.yaml` chưa khai báo service/build/image. Các mount trùng `target` và quy tắc gộp Compose cần được kiểm tra bằng `docker compose -f ... config`.

Ở production, ưu tiên build và phát hành image đã kiểm thử theo digest/tag kiểm soát; config không bí mật có thể cấp qua giải pháp cấu hình của nền tảng, còn secrets được quản lý riêng. Bind mount production chỉ sử dụng khi **host filesystem là một phụ thuộc đã được chủ động thiết kế, kiểm soát quyền và backup**.

## 15. Quy trình xử lý lỗi khi container không thấy mã/cấu hình

Điều tra từ ngoài vào trong:

1. **Đúng Docker daemon/context chưa?** `docker context show`, xác định Docker Desktop/local/remote.
2. **Source host có tồn tại và đúng kiểu không?** Phân biệt file với thư mục; xem `pwd`, `ls -l`.
3. **Compose giải quyết đường dẫn ra sao?** `docker compose config`, đặc biệt `source` và project directory.
4. **Container thực tế đang mount gì?** `docker inspect --format '{{json .Mounts}}' CONTAINER`.
5. **Mount có che file trong image không?** So sánh với container khác chạy từ image không gắn mount.
6. **Quyền và cơ chế file sharing thế nào?** UID/GID, SELinux, Docker Desktop, rootless.
7. **File đã thay đổi nhưng app chưa reload?** Kiểm tra watcher, signal, cache của ứng dụng.
8. **Cấu hình chỉ đọc nhưng app cố ghi?** Tách nơi ghi cần thiết ra volume/tmpfs, đừng mở `rw` không có kiểm soát.

### Lệnh kiểm tra nhanh

```bash
docker context show
docker compose config
docker compose ps
docker compose logs --tail 80 app
docker compose logs --tail 80 web

# Thay ID cụ thể theo kết quả docker compose ps -q:
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

Nếu container đã dừng, `docker exec` không hoạt động; vẫn có thể dùng `docker inspect` và log. Với file config có bí mật, tránh sao chép toàn bộ nội dung vào log/ticket chỉ để kiểm tra mount.

### Bảng sự cố

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| `bind source path does not exist` | Source thiếu, sai context host/daemon hoặc file bị đổi tên | Tạo/kiểm tra đúng file ở phía daemon, không tạo thư mục giả |
| `not a directory` khi mount Nginx config | Source file bị tạo nhầm thành thư mục do `-v`/Compose short syntax | Kiểm tra kiểu path, dùng long syntax + `create_host_path: false` |
| Source host đúng nhưng container không thấy | Mount sai `target`, sai Compose project/context hoặc chưa recreate | Đọc `.Mounts`, xác nhận source/destination và recreate đúng service |
| Container không thấy code đã `COPY` trong image | Bind mount lên thư mục cha đã **che** file image | Mount source đúng nơi hoặc chạy image không mount để đối chiếu |
| Sửa source nhưng HTTP vẫn phiên bản cũ | Watcher không nhận file events hoặc app chưa restart | So sánh file trong container, restart/reload có kiểm soát |
| Sau khi sửa file config, Nginx vẫn đọc nội dung cũ | File-level mount có thể giữ inode cũ; service chưa reload | Kiểm tra file đang mount, recreate rồi validate `nginx -t` |
| Nginx `403`/permission denied đọc file | Quyền host, SELinux, user container hoặc file sharing | Kiểm tra UID/GID, ACL, policy và quyền read |
| App ghi file vào source host ngoài ý muốn | Bind mặc định `rw` | Phân quyền nhỏ nhất, dùng `read_only` cho config, tách output |
| Dev build tốt, production thiếu code | Dockerfile không `COPY` mã mà chỉ dựa bind mount dev | Build image tự chứa artifact runtime và kiểm thử không mount |
| `node_modules` không đúng hoặc không tồn tại | Bind source che dependency trong image | Dùng volume riêng, cài npm trong container và cập nhật theo lockfile |
| `Permission denied` tạo file trong project | UID/GID, ACL, read_only mount, rootless/userns | Xem `id`/`ls -l`/`Mounts[].RW`, sửa quyền có chủ đích |
| Remote daemon không thấy thư mục laptop | Bind source nằm trên host của daemon | Đưa mã vào image/registry hoặc chuẩn bị filesystem trên daemon |
| Config lộ trong log/ticket | Dùng `cat` hoặc copy file config chứa secret | Chỉ đọc metadata/redact, chuyển secret sang cơ chế riêng |
| `--read-only` vẫn thấy file được ghi vào mount | Root filesystem chỉ đọc **không** làm mọi bind/volume thành readonly | Đặt riêng `read_only: true` cho mount cần bảo vệ |
| Tmpfs hết chỗ hoặc container OOM | Giới hạn size/memory, cache tạm tăng nhanh | Đo `docker stats`, giới hạn size/usage, sửa vòng đời file tạm |

## 16. Checklist trước khi đưa bind mount vào dự án

- **File nào thực sự cần chia sẻ?** Mount file cụ thể khi chỉ cần cấu hình, thư mục source khi phục vụ development.
- **Ai được phép ghi?** Source dev có thể `rw`; config/CA thường `ro`.
- **Source đã tồn tại chưa?** Dùng `create_host_path: false` cho Compose long syntax khi muốn fail fast.
- **Có che file quan trọng của image không?** Kiểm tra target, đặc biệt `/app` và `/etc/nginx/conf.d`.
- **Image có tự chạy nếu không bind source không?** Kiểm tra bằng `docker run` không mount.
- **Hot reload có phụ thuộc filesystem events không?** Kiểm thử trên Docker Desktop/WSL/CI tương ứng.
- **Dependency native có khác OS/CPU không?** Không trộn `node_modules`/venv của host với Linux container.
- **File có chứa secret không?** Tránh đưa vào repository hoặc bind rộng; dùng cơ chế secrets thích hợp.
- **Có cần state bền vững không?** Dùng named volume/storage, không mặc định đặt database trong source host.
- **Có cần file tạm không?** Dùng tmpfs/volume theo yêu cầu dung lượng và bảo mật.
- **Có chạy remote daemon hoặc nhiều host không?** Tránh đường dẫn cá nhân; chuẩn hóa artifact/config deployment.
- **Đã kiểm tra `docker inspect .Mounts` chưa?** Đừng chỉ tin vào YAML.
- **Có quy trình đổi config và rollback không?** Validate trước khi recreate/reload; ghi lại phiên bản config.
- **Có kế hoạch cleanup không xóa dữ liệu host?** `docker compose down` không xóa bind source; không dùng prune/xóa host tùy tiện.

## 17. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Bind mount khác Docker named volume ở nguồn dữ liệu và vòng đời như thế nào?

**Câu 2.** Khi bind thư mục host rỗng lên `/workspace`, vì sao file đã `COPY` trong image có thể biến mất khỏi góc nhìn của container?

**Câu 3.** `docker run --mount type=bind,src=...,dst=...` khác `-v src:dst` như thế nào khi source host không tồn tại?

**Câu 4.** Trong Compose, ý nghĩa của `read_only: true` và `bind.create_host_path: false` là gì?

**Câu 5.** Vì sao nên mount `default.conf` theo kiểu **file → file** thay vì mount cả `/etc/nginx/conf.d` trong ví dụ Nginx?

**Câu 6.** Chỉnh `server.js` trên host đã thay đổi nội dung mà `docker compose exec app cat` đọc được, nhưng endpoint vẫn trả v1. Nguyên nhân và bước kiểm tra tiếp theo?

**Câu 7.** Vì sao file Nginx được host editor lưu lại có thể chưa được container đọc bản mới qua single-file bind mount?

**Câu 8.** Tại sao `.dockerignore` không đủ để ngăn thư mục `node_modules` trên host xuất hiện qua runtime bind mount?

**Câu 9.** Một container có `read_only: true` ở cấp service nhưng vẫn ghi được vào named volume. Có mâu thuẫn không?

**Câu 10.** Chương trình cần ghi file tạm không cần lưu lại, nhưng root filesystem của container chỉ đọc. Bạn có thể dùng mount gì và cần chú ý giới hạn nào?

**Câu 11.** CLI chạy trên laptop, Docker context trỏ đến daemon máy khác. Vì sao bind thư mục laptop có thể lỗi?

**Câu 12.** Trong CI/CD, tại sao không nên chạy image production chỉ bằng cách bind mount source từ checkout?

**Câu 13.** Một container không ghi được vào file host dù bind `rw`. Kể ba nguyên nhân ngoài tùy chọn mount.

**Câu 14.** Nếu cấu hình có password, có nên đưa trực tiếp vào `./config/default.conf` và commit Git rồi mount `ro`? Vì sao?

**Câu 15.** Hãy thiết kế cấu hình development cho ứng dụng Node có dependency, source từ host nhưng `node_modules` trong Linux container.

### Gợi ý đáp án

1. Bind dùng file/thư mục từ daemon host; named volume do Docker/driver quản lý. Xóa container không tự xóa nguồn bind hoặc named volume.
2. Linux mount **che** đường dẫn image bên dưới, không hợp nhất dữ liệu.
3. `--mount` mặc định báo lỗi khi source thiếu; `-v` có thể tạo thư mục host rỗng.
4. `read_only` ngăn container ghi qua mount; `create_host_path: false` tránh tạo nhầm source khi không tồn tại.
5. Chỉ thay đúng file cần cấu hình; mount cả thư mục có thể che những config khác trong image.
6. File sharing đã hoạt động, nhưng watcher/app có thể chưa reload. Xem log, restart app có kiểm soát và gọi lại endpoint.
7. Editor có thể dùng atomic replace/rename, khiến single-file bind mount tiếp tục trỏ tới file/inode cũ; cần kiểm tra mount và recreate/reload phù hợp.
8. `.dockerignore` ảnh hưởng build context/`COPY`; bind mount runtime lấy file host trực tiếp và không áp dụng ignore rules đó.
9. Không. Root filesystem và từng mount có quyền độc lập; phải đặt `read_only` trên mount nếu muốn mount chỉ đọc.
10. Dùng tmpfs, giới hạn `size` và memory cgroup; dữ liệu mất khi tháo mount, có thể bị swap tùy host.
11. Bind source gắn từ **host của daemon**, không phải tự lấy thư mục của máy chạy CLI.
12. Image cần có code/artifact đã kiểm thử, có thể tái tạo và chạy trên nhiều node; bind source checkout không bảo đảm điều đó.
13. UID/GID/ACL, SELinux/AppArmor, rootless/user namespace, Docker Desktop file sharing hoặc filesystem permission của host.
14. Không. `ro` không mã hóa hay bảo vệ secret khỏi repo/log; cần secret manager/Compose secrets và quyền truy cập phù hợp.
15. Bind `./app:/workspace`, gắn **named volume riêng tại `/workspace/node_modules`**, cài dependency từ lockfile **bên trong container**, cập nhật volume khi lockfile đổi.

## Tài liệu tham khảo chính thức

- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): cơ chế gắn file/thư mục host, `ro`, `-v` so với `--mount`, che nội dung image, SELinux và Docker Desktop.
- [Docker Docs — Compose container specification, volumes](https://docs.docker.com/reference/compose-file/container-spec/#volumes): dạng ngắn/dài, `type: bind`, `read_only` và `bind.create_host_path`.
- [Docker Docs — Tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): dữ liệu tạm, giới hạn bộ nhớ, `--tmpfs` và vòng đời mount.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): so sánh named volume với bind và hành vi population.
- [Docker Docs — Develop your app with Compose](https://docs.docker.com/compose/how-tos/): công cụ phát triển, cấu hình service, build và runtime.
- [Docker Docs — Compose Watch](https://docs.docker.com/compose/how-tos/file-watch/): lựa chọn đồng bộ/rebuild theo thay đổi file khi bind mount và watcher không đủ.
- [Docker Docs — Compose configs](https://docs.docker.com/reference/compose-file/configs/): cách cấp dữ liệu cấu hình cho services.
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/): phân phối secret có kiểm soát.
- [Docker Docs — Build cache and bind mounts](https://docs.docker.com/build/cache/optimize/): bind mount trong bước build, **khác** runtime bind.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `WORKDIR`, `COPY`, `CMD` và ảnh hưởng tới image.

**Điểm cần nhớ:** dùng **bind mount đọc/ghi cho source trong development** khi cần chỉnh sửa trực tiếp từ host; dùng **bind mount chỉ đọc cho file cấu hình không bí mật** khi muốn cấp cấu hình ở runtime. Luôn kiểm tra đúng source/target, quyền host và `docker inspect .Mounts`; nhớ rằng mount **che dữ liệu image** và file watcher không phải bản thân mount. Với production, ưu tiên image tự chứa, cấu hình/secrets được quản lý có chủ đích, và named volume hoặc tmpfs cho những loại dữ liệu tương ứng.
