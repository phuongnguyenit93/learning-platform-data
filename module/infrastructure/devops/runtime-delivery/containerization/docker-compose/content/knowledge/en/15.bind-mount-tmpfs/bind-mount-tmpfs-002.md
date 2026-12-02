# Gắn mã nguồn hoặc tệp cấu hình từ host vào container

Trong chương **Bind mount và tmpfs** của module **DEVOPS_DOCKER_COMPOSE**, một nhu cầu phổ biến là sửa mã nguồn hoặc tệp cấu hình trên máy phát triển rồi để container sử dụng nội dung vừa sửa, thay vì phải build lại image sau mỗi lần thay đổi. **Bind mount** cho phép Docker gắn một đường dẫn file/thư mục từ **host** vào một đường dẫn trong filesystem của container.

Bind mount đặc biệt hữu ích cho stack phát triển, thử nghiệm tích hợp gồm nhiều service, network, environment và healthcheck. Nhưng vì container truy cập trực tiếp một phần filesystem host, người vận hành phải hiểu rõ **source, target, quyền ghi, cách giải quyết đường dẫn và chuyện mount có thể che khuất file nằm sẵn trong image**. Bài học này tập trung vào gắn **mã nguồn hoặc file cấu hình**, đồng thời phân biệt trường hợp nên dùng **named volume, tmpfs, configs và secrets**.

## 1. Hai đầu của bind mount: source trên host, target trong container

Ví dụ ngắn:

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - "./site:/usr/share/nginx/html:ro"
```

Docker gắn thư mục `./site` trên host vào thư mục `/usr/share/nginx/html` bên trong container Nginx. Cờ `:ro` cho biết container chỉ được **đọc** đường dẫn đó qua mount; người dùng host vẫn có thể chỉnh sửa nội dung của `./site`.

```mermaid
flowchart LR
    subgraph H["Docker host / project directory"]
        S["./site/"]
        C["./nginx/default.conf"]
    end
    subgraph D["web container: Nginx"]
        T["/usr/share/nginx/html/"]
        U["/etc/nginx/conf.d/default.conf"]
        N["Nginx"]
    end
    S -->|"bind / read-only"| T
    C -->|"bind / read-only"| U
    T --> N
    U --> N
    V[("Docker named volume cache_data")] --> R["Redis container: /data"]
```

Đừng nhầm **bind mount** với **COPY trong Dockerfile**:

| Phương pháp | Cơ chế | Khi nào phù hợp? |
|---|---|---|
| `COPY ./src /app` | Đưa nội dung vào **image lúc build**. | Image phát hành, artefact cần đóng gói và gắn phiên bản. |
| Bind `./src:/app` | Container nhìn thấy file từ đường dẫn host. | Phát triển, xem/sửa mã nguồn nhanh, thay file cấu hình trong lab. |
| Named volume `db_data:/var/lib/postgresql/data` | Docker quản lý dữ liệu theo volume riêng. | Database, cache hoặc dữ liệu cần giữ qua recreate. |
| tmpfs `/run/work` | Lưu trữ tạm trong bộ nhớ theo hỗ trợ nền tảng. | Dữ liệu làm việc không cần bền vững. |

Bind mount **không tạo một bản sao độc lập** trong container. Sửa file bên ngoài có thể được phản ánh tại target; ngược lại, nếu mount có quyền ghi thì tiến trình trong container cũng có thể sửa file trên host. Việc `docker compose down` xóa container/network **không xóa thư mục source** được bind từ host.

## 2. Cú pháp ngắn và cú pháp dài trong Compose

### 2.1. Cú pháp ngắn

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - "./site:/usr/share/nginx/html:ro"
      - "./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro"
```

Dạng này có cấu trúc phổ biến:

```text
HOST_PATH:CONTAINER_PATH[:OPTIONS]
```

Trong ví dụ:

- `./site` là **thư mục nguồn** trên host.
- `./nginx/default.conf` là **file nguồn** trên host.
- Hai đường dẫn bắt đầu bằng `./` để Compose nhận biết đây là đường dẫn tương đối trên host, không phải tên named volume.
- `:ro` yêu cầu gắn chỉ đọc. Nếu không có, bind mount thường có khả năng ghi theo quyền filesystem của host/container.

**Bẫy của cú pháp ngắn:** để tương thích với hành vi cũ, Compose có thể **tạo một thư mục nguồn còn thiếu** trên host. Nếu bạn gõ sai tên file cấu hình, một thư mục có tên đó có thể được tạo rồi khiến mount file vào target báo lỗi `not a directory` hoặc khiến ứng dụng không thấy file cần thiết.

### 2.2. Cú pháp dài giúp phát hiện thiếu nguồn

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
```

| Trường | Ý nghĩa |
|---|---|
| `type: bind` | Source là đường dẫn host, không phải named volume. |
| `source` | File/thư mục trên host phải được tìm thấy đúng đường dẫn. |
| `target` | Đường dẫn tuyệt đối trong container mà tiến trình sử dụng. |
| `read_only: true` | Hạn chế việc ghi qua mount từ container; không cấm người dùng host sửa file. |
| `bind.create_host_path: false` | Không tự tạo thư mục source nếu đường dẫn chưa tồn tại. |

Đối với **một file cấu hình**, cú pháp dài với `create_host_path: false` rất hữu ích: lỗi thiếu file được báo thay vì tự sinh ra thư mục sai. Cần chuẩn bị trước đúng kiểu dữ liệu **file** hoặc **thư mục**, vì mount một thư mục lên target file thường gây lỗi.

## 3. Lab hoàn chỉnh: Nginx đọc HTML và cấu hình từ host

Ta dựng hai service:

- `web`: Nginx sử dụng hai bind mount chỉ đọc — một thư mục HTML và một file cấu hình.
- `cache`: Redis sử dụng **named volume** bền vững để bạn đối chiếu với bind mount.
- Cả hai nằm trên network `app_net` do Compose tạo. Nginx trong lab không trực tiếp gọi Redis; đây là hai service để quan sát hai kiểu lưu trữ độc lập.

### 3.1. Chuẩn bị các file trên host

Tạo cấu trúc:

```text
bind-lab/
├── compose.yaml
├── site/
│   └── index.html
└── nginx/
    └── default.conf
```

Nội dung `site/index.html`:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Bind mount lab</title>
  </head>
  <body>
    <h1>Trang HTML lấy từ thư mục site trên host</h1>
    <p>Sửa dòng này, rồi tải lại trang để quan sát.</p>
  </body>
</html>
```

Nội dung `nginx/default.conf`:

```nginx
server {
    listen 80;
    server_name _;
    root /usr/share/nginx/html;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }

    location = /health {
        default_type text/plain;
        return 200 "ok\n";
    }
}
```

Biến Nginx `$uri` ở **bên trong file bind mount** không phải biểu thức được Compose nội suy trong YAML. Vì vậy, giữ `$uri` nguyên văn; không cần viết `$$uri` trong file này. Compose chỉ xử lý **giá trị cấu hình mà nó đọc**, không tự nội suy nội dung từng file được bind vào container.

### 3.2. Viết compose.yaml

```yaml
name: bind-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8095}:80"
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

volumes:
  cache_data:

networks:
  app_net:
```

Cách đọc cấu hình:

1. `name: bind-lab` định danh project, hỗ trợ phân biệt tài nguyên của stack.
2. `web` có **hai bind mount**; đường dẫn `./site` và `./nginx/default.conf` phải tồn tại trước khi chạy vì đã đặt `create_host_path: false`.
3. `read_only: true` thích hợp khi web server chỉ cần đọc HTML và cấu hình, không cần sửa file host.
4. `127.0.0.1:8095:80` theo mặc định cho phép truy cập Nginx qua **cổng 8095 trên Docker host**, trong khi cổng container vẫn là 80. `WEB_PORT` là biến nội suy phía Compose.
5. `cache_data:/data` là **named volume**, không phải đường dẫn `./cache_data` trên host; Redis ghi AOF vào đây.
6. `app_net` là network cho các service. Bind mount và network giải quyết **hai mục tiêu khác nhau**: dữ liệu file và kết nối mạng.
7. Healthcheck `web` gọi HTTP **trong container** qua cổng 80, không phải host port 8095; healthcheck Redis gọi `redis-cli PING`.

### 3.3. Khởi chạy và xác minh file được mount

Từ chính thư mục `bind-lab`:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose up -d
docker compose ps --all
```

Nếu thiếu file `./nginx/default.conf` hoặc thư mục `./site`, Docker có thể từ chối tạo container do `create_host_path: false`. Đừng đổi target theo suy đoán; hãy tạo **đúng file/thư mục source** trên host.

Từ Docker host:

```bash
curl -i http://127.0.0.1:8095/
curl -i http://127.0.0.1:8095/health
```

Bạn sẽ thấy HTML từ `site/index.html` và `HTTP 200` ở `/health` khi Nginx chạy bình thường. Nếu cổng host 8095 bị chiếm, chọn giá trị `WEB_PORT` khác rồi dùng `docker compose up -d` để áp dụng port mapping mới.

Từ bên trong container:

```bash
docker compose exec web ls -l /usr/share/nginx/html
docker compose exec web cat /usr/share/nginx/html/index.html
docker compose exec web cat /etc/nginx/conf.d/default.conf
docker compose exec web nginx -t
```

`nginx -t` kiểm tra cú pháp cấu hình Nginx. Lệnh `cat` cho thấy **nội dung mà container thực sự đọc**, rất hữu ích khi bạn nghi ngờ mount nhầm đường dẫn.

### 3.4. Sửa HTML mà không build lại image

Mở `site/index.html` trên host, đổi phần nội dung thành:

```html
<h1>Trang đã được sửa trực tiếp trên host!</h1>
```

Tải lại `http://127.0.0.1:8095/`. Nginx thường đọc HTML từ bind mount ở yêu cầu mới, nên bạn thấy thay đổi mà **không cần `docker compose build`** hay tạo container mới.

Nếu kết quả chưa đổi, kiểm tra cache trình duyệt, file bạn đã sửa và file Nginx nhìn thấy:

```bash
docker compose exec web cat /usr/share/nginx/html/index.html
```

**Chú ý:** một ứng dụng có thể load source/config vào bộ nhớ một lần, nên không phải mọi sửa đổi đều được áp dụng tự động. File được cập nhật qua mount là một việc; tiến trình ứng dụng **nạp lại file** hay không là một việc khác.

### 3.5. Sửa Nginx config và reload có kiểm soát

Thay đổi nội dung trả về của endpoint `/health` trong file `nginx/default.conf` trên host, chẳng hạn sửa thông điệp `ok` thành `ready`, nhưng giữ cấu hình hợp lệ. Tiếp theo:

```bash
docker compose exec web nginx -t
docker compose exec web nginx -s reload
curl -i http://127.0.0.1:8095/health
```

**Mount không tự gửi tín hiệu reload**. Bạn phải kiểm tra cú pháp rồi yêu cầu Nginx đọc lại cấu hình. Trong ứng dụng production, thay đổi cần quy trình kiểm tra và triển khai có kiểm soát.

Một số editor ghi file mới và **đổi tên đè lên file cũ theo kiểu atomic**. Với **bind mount một file riêng lẻ**, mount có thể tiếp tục tham chiếu file cũ; khi đó thay đổi trông như không xuất hiện trong container. Nếu gặp tình huống này, kiểm tra nội dung bằng `cat` từ container, cân nhắc mount một thư mục cấu hình phù hợp hoặc tạo lại container. Không mặc định mọi editor/hệ điều hành xử lý file replacement giống nhau.

### 3.6. Redis minh họa dữ liệu bền vững tách khỏi bind mount

Ghi và đọc một key:

```bash
docker compose exec cache redis-cli SET lesson:mount retained
docker compose exec cache redis-cli GET lesson:mount
```

Tháo rồi dựng lại stack:

```bash
docker compose down
docker compose up -d
docker compose exec cache redis-cli GET lesson:mount
```

Vì `cache` dùng AOF lưu vào named volume `cache_data`, key thường vẫn còn sau một lần dừng bình thường. Thư mục `./site` và file `./nginx/default.conf` cũng vẫn có trên host — nhưng **đó là hai kiểu lưu trữ khác nhau**.

**Không thêm `--volumes` vào `docker compose down` nếu muốn giữ Redis data.** Việc xóa named volume không cần thiết để làm mới source code hoặc reload file cấu hình.

## 4. Bind mount mã nguồn để phát triển: ví dụ Node.js

Đối với mã nguồn đang được chỉnh sửa liên tục, bind mount thường giảm đáng kể số lần phải build lại image. Ví dụ sau **độc lập với stack Nginx** ở mục 3: tạo một thư mục project khác, không ghép hai file `compose.yaml` vào cùng một thư mục.

Tạo cấu trúc:

```text
node-source-lab/
├── compose.yaml
└── app/
    ├── server.js
    └── message.txt
```

File `app/server.js` dùng Node.js built-in modules, không cần cài package ngoài:

```javascript
const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");

const port = Number(process.env.PORT || 3000);

http.createServer((request, response) => {
  const message = fs.readFileSync(path.join(__dirname, "message.txt"), "utf8");
  response.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" });
  response.end(message);
}).listen(port, "0.0.0.0", () => {
  console.log("Node app listening on " + port);
});
```

File `app/message.txt`:

```text
Xin chào từ source code nằm trên host.
```

File `compose.yaml`:

```yaml
name: node-source-lab

services:
  app:
    image: node:22-alpine
    working_dir: /workspace
    command: ["node", "--watch", "server.js"]
    environment:
      NODE_ENV: development
      PORT: "3000"
    volumes:
      - type: bind
        source: ./app
        target: /workspace
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:8096:3000"
```

Từ thư mục `node-source-lab`:

```bash
docker compose config --quiet
docker compose up -d
docker compose logs --tail=30 app
curl http://127.0.0.1:8096/
```

Sửa `app/message.txt` trên host rồi gọi lại URL. Vì mã Node đọc file ở **mỗi request**, nội dung mới xuất hiện ngay cả khi không restart server. Khi sửa `app/server.js`, tùy chọn Node `--watch` có thể khởi động lại tiến trình khi phát hiện thay đổi code.

Trong một số môi trường Docker Desktop, filesystem chia sẻ hoặc editor ghi file theo cơ chế đặc biệt khiến watcher không nhận sự kiện đúng kỳ vọng. Khi đó, kiểm tra log và cơ chế theo dõi file hoặc điều chỉnh cấu hình dev; không kết luận bind mount hỏng chỉ vì hot reload chưa chạy.

**Vì sao ứng dụng lắng nghe `0.0.0.0` trong container?** Với mạng bridge thông thường, listener chỉ bind `127.0.0.1` **bên trong container** không phải địa chỉ thích hợp để Docker port publishing chuyển tiếp kết nối từ host. Đồng thời, bạn vẫn chỉ publish ra `127.0.0.1:8096` **trên host** để giới hạn phạm vi truy cập từ bên ngoài.

Dừng lab khi xong:

```bash
docker compose down
```

Hai file `app/server.js` và `app/message.txt` không bị lệnh này xóa khỏi host.

### Nếu dự án Node có node_modules?

Mount cả thư mục source lên `/workspace` có thể **che mất `/workspace/node_modules` được cài sẵn trong image**. Với dự án có dependencies, thường cần một cách tổ chức khác: một volume cho dependencies, thư mục working directory khác hoặc quy trình build/cài package tương ứng.

Ví dụ **minh họa cấu trúc**, không phải stack hoàn chỉnh để chạy khi chưa có Dockerfile và package metadata:

```yaml
services:
  app:
    build: .
    volumes:
      - ./app:/workspace
      - node_modules:/workspace/node_modules

volumes:
  node_modules:
```

Named volume `node_modules` không phải một bind mount tới `./node_modules`. Nội dung và cách khởi tạo volume phải phù hợp với quy trình cài package; không được cho rằng chỉ khai báo volume đã tự chạy `npm ci`. Mục tiêu là giữ code host nhìn thấy trong container mà không che mất dependencies cần thiết.

## 5. Bind mount có thể che khuất file nằm sẵn trong image

Giả sử image đã có nội dung:

```text
/usr/share/nginx/html/index.html   (trang mặc định trong image)
```

Khi bind mount thư mục `./site` lên `/usr/share/nginx/html`, các file gốc ở target **bị che khuất trong thời gian mount tồn tại**. Container đọc nội dung của `./site`, ngay cả khi thư mục source này rỗng.

Đây là lý do một số lỗi tưởng như “image thiếu file” thực ra là do mount:

- Mount nhầm thư mục source rỗng lên web root, làm trang mặc định của image không còn hiển thị.
- Mount một thư mục cấu hình lên target mà image vốn có nhiều file cần thiết; các file đó bị che.
- Bind source code lên cùng thư mục chứa dependencies đã build vào image, khiến ứng dụng không tìm thấy thư viện.
- Đổi đường dẫn mount trong `compose.yaml` nhưng chỉ chạy `docker compose restart`, container cũ vẫn dùng cấu hình mount được tạo trước đó.

**Bind mount không xóa nội dung gốc của image**. Nó chỉ che phần filesystem đó khi mount còn hiệu lực. Một container mới không có mount tương ứng lại nhìn thấy file ban đầu. Vì thế, cần cân nhắc phạm vi target: mount một file khi chỉ cần thay một file, mount cả thư mục khi thật sự chủ động thay toàn bộ nội dung thư mục.

## 6. Đường dẫn tương đối, Docker Desktop và remote Engine

### 6.1. Source thuộc host, không thuộc working_dir container

```yaml
services:
  app:
    image: alpine:3.20
    working_dir: /workspace
    volumes:
      - "./src:/workspace:ro"
```

`./src` là đường dẫn ở **phía host**, không phải một đường dẫn tương đối theo `working_dir: /workspace`. Với một file Compose đơn, đường dẫn tương đối thông thường được phân giải theo thư mục dự án/file Compose. Nếu dùng nhiều file `-f`, đường dẫn được giải quyết theo quy tắc file Compose đầu tiên/project directory; `--project-directory` cũng có thể ảnh hưởng.

Có thể xem cấu hình hiệu lực bằng:

```bash
docker compose config --quiet
docker compose config
```

`docker compose config` có thể cho thấy đường dẫn đã chuẩn hóa. Tránh đăng output đầy đủ nếu stack có environment chứa mật khẩu hoặc token.

### 6.2. Máy đang chạy Compose CLI chưa chắc là máy chứa source

Bind mount được Docker Engine tạo trên **host nơi daemon hoạt động**. Trên Linux local, đó thường là chính máy phát triển. Trên Docker Desktop Windows/macOS, Docker Desktop có cơ chế chia sẻ file host vào Linux VM; hiệu năng và quyền truy cập có thể phụ thuộc cấu hình chia sẻ.

Khi `docker context` hoặc `DOCKER_HOST` trỏ tới **Docker Engine ở xa**, một thư mục `./src` có trên laptop **không tự xuất hiện** trên remote host. Nếu daemon không nhìn thấy nguồn, bind mount có thể thất bại dù file tồn tại trên máy gọi CLI.

```bash
docker context show
docker context ls
```

Hãy xác nhận **Engine nào đang nhận lệnh, source nằm trên filesystem nào và có được daemon truy cập hay không**. Đường dẫn tuyệt đối kiểu `/Users/example/project` hoặc `C:\project` có thể không tồn tại trên máy chạy CI/Engine khác, làm stack kém tính di động.

### 6.3. File, thư mục, symlink và quyền sở hữu

Khi một tiến trình container có quyền ghi vào bind mount, file tạo ra trên Linux có thể mang UID/GID của tiến trình container; điều này đôi khi làm editor/Git trên host gặp `Permission denied`. Với tệp cấu hình, cách đơn giản là **mount chỉ đọc**. Với thư mục cần ghi, phải thiết kế quyền rõ ràng thay vì cấp `chmod 777` hoặc cho container `privileged` theo thói quen.

Một số điều cần kiểm tra:

- Source file có đúng là **file**, source directory có đúng là **thư mục**?
- Đường dẫn source có chứa symlink trỏ tới vị trí mà daemon không được phép truy cập?
- UID/GID, permission và chính sách SELinux/AppArmor của host có ảnh hưởng thao tác đọc/ghi không?
- Container có thực sự cần ghi vào source không? Nếu không, đặt `read_only: true`.
- Editor có thay file bằng thao tác rename atomic làm một **single-file bind mount** không quan sát nội dung mới không?

Trên host dùng SELinux, có các cơ chế xử lý nhãn bảo mật của bind mount tùy nền tảng; đừng tự ý thay đổi chính sách host toàn cục chỉ để làm một lab chạy được.

**Bind mount chỉ đọc không làm source trên host trở thành bất biến.** Chủ host vẫn có thể sửa file và thay đổi sẽ được tiến trình đọc file mới nhìn thấy khi cơ chế mount/editor cho phép.

## 7. Chọn bind mount, volume, tmpfs, configs hay secrets?

| Mục đích | Cơ chế phù hợp | Lý do |
|---|---|---|
| Sửa source code bằng editor host và chạy trong container | **Bind mount** | Tối ưu vòng lặp phát triển; nguồn file minh bạch với người viết code. |
| Đưa một file Nginx/ứng dụng không nhạy cảm vào container | **Bind mount read-only** hoặc **Compose configs** | Có thể kiểm soát file nguồn, quyền đọc và quy trình reload. |
| Dữ liệu PostgreSQL/Redis cần giữ sau recreate | **Named volume** | Dữ liệu độc lập với lifecycle container/source code. |
| Dữ liệu tính toán tạm, không cần tồn tại sau khi container dừng | **tmpfs** | Lưu tạm theo hỗ trợ của Engine, không phải phương án lưu trữ bền vững. |
| Password, token, private key | **Compose secrets** hoặc secret store phù hợp | Tránh đặt bí mật trong image/config công khai; quản lý quyền truy cập riêng. |
| Artefact sản phẩm đưa lên staging/production | **Build/COPY vào image** | Image ít phụ thuộc vào đường dẫn của máy phát triển, dễ phân phối theo digest/tag. |

Ví dụ tmpfs tạm thời:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    tmpfs:
      - /run/work
```

File trong `/run/work` không được kỳ vọng tồn tại sau khi container dừng hoặc bị xóa. **tmpfs không phải cách đồng bộ source code từ host**.

### Secrets không phải một file public tùy ý

Ở lab Nginx, `default.conf` không chứa dữ liệu nhạy cảm. Nếu cấu hình thật chứa password, API key hoặc private key, không nên đưa nó vào web root, image công khai hoặc commit lên Git. Có thể dùng `secrets:` trong Compose để cấp file cho container, kiểm soát đường dẫn và quyền truy cập. Lưu ý với Compose local, secrets backed by file **không tự mã hóa file nguồn trên host**; vẫn cần cơ chế lưu trữ, permission và quy trình rotation phù hợp.

Tương tự, `configs:` là cơ chế khai báo tệp cấu hình; khi dùng nguồn file local, bạn vẫn phải quan tâm đến file nguồn trên host, nội dung nhạy cảm và việc ứng dụng có cần reload.

## 8. Chẩn đoán các lỗi bind mount phổ biến

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| `not a directory` hoặc `is a directory` khi tạo container | Source là thư mục nhưng target là file hoặc ngược lại; short syntax từng tạo nhầm thư mục. | Kiểm tra đúng kiểu file/thư mục, dùng `create_host_path: false` để tránh tạo nhầm. |
| “bind source path does not exist” | Source chưa tạo, đường dẫn tương đối sai hoặc Engine không nhìn thấy file. | Kiểm tra vị trí file Compose, Docker context và source thật trên host. |
| Trang Nginx vẫn là trang mặc định | Mount không áp vào target dự định, chỉnh nhầm file hoặc browser cache. | Xem `docker compose config`, `docker compose exec web cat ...` và refresh. |
| Web mất file nằm trong image sau khi mount | Bind mount che khuất file gốc tại target. | Thu hẹp mount tới file/thư mục cần thiết, thiết kế đường dẫn phù hợp. |
| Sửa Nginx config nhưng kết quả không đổi | Chưa reload, editor atomic replace hoặc file mount vẫn trỏ nội dung cũ. | `nginx -t`, `nginx -s reload`, kiểm tra `cat` và recreate nếu phù hợp. |
| `Permission denied` / `Read-only file system` | Quyền host/UID-GID, security label hoặc mount read-only. | Chỉ cấp quyền ghi khi thực sự cần; không chmod/chạy privileged tùy tiện. |
| Source code không tự hot reload | App thiếu watcher, filesystem chia sẻ không truyền file events như dự kiến. | Kiểm tra log, config watcher và thay đổi file có tới container không. |
| Chỉ lỗi trên máy CI/remote Engine | Đường dẫn source không tồn tại ở host thực chạy Docker. | Chuẩn bị source trên đúng host, tránh đường dẫn tuyệt đối gắn với một laptop. |
| Ứng dụng Node thiếu package | `./app:/workspace` che khuất `node_modules` trong image. | Thiết kế volume riêng hoặc thay đường dẫn build/runtime. |

Bộ lệnh chẩn đoán `bind-lab`:

```bash
docker compose config --quiet
docker compose ps --all
docker compose logs --tail=100 web
docker compose exec web ls -l /usr/share/nginx/html
docker compose exec web cat /usr/share/nginx/html/index.html
docker compose exec web nginx -t
docker context show
```

**Nếu container chưa tạo được**, `docker compose exec` chưa thể chạy. Lúc đó, trước tiên kiểm tra source path trên host và thông báo lỗi ở `docker compose up -d`.

Quy trình xử lý từng tầng: (1) xác định Docker Engine và project, (2) xác minh source path và kiểu file, (3) xem target/permission/read-only, (4) so nội dung host với nội dung container, (5) kiểm tra watcher/reload, (6) đọc log và healthcheck sau cập nhật.

## 9. Bài thực hành tự kiểm tra

**Bài 1 — Đọc cấu hình:** Trong `bind-lab`, nêu rõ hai source trên host, hai target trong container và một named volume. Vì sao `cache_data` không phải thư mục `./cache_data`?

**Bài 2 — Thay HTML:** Khởi động lab, gọi `http://127.0.0.1:8095/`, sửa `site/index.html` trên host rồi tải lại. Có phải chạy `docker compose build` không? Nếu không thấy nội dung mới, cần đối chiếu gì?

**Bài 3 — File config và quyền:** Vì sao chọn `read_only: true` và `bind.create_host_path: false` cho `nginx/default.conf`? Dự đoán lỗi khi source chưa tồn tại hoặc đang là một thư mục.

**Bài 4 — Reload cấu hình:** Sửa endpoint `/health` trong file host. Phân biệt ba việc: container đọc được nội dung mới, Nginx config hợp lệ và Nginx đã áp dụng config. Nêu lệnh cho từng bước.

**Bài 5 — Mã nguồn Node:** Chạy `node-source-lab`, sửa `message.txt` rồi thử lại URL. Vì sao nội dung mới có thể xuất hiện ngay? Nếu sửa `server.js` mà ứng dụng không tự reload, bạn sẽ kiểm tra điều gì?

**Bài 6 — File trong image bị che:** Khi image có sẵn `/workspace/node_modules` nhưng bạn bind `./app:/workspace`, điều gì xảy ra? Đề xuất một cách tổ chức dependencies và nêu điều kiện để cách đó chạy được.

**Bài 7 — Remote Engine:** Một người chạy Compose trên laptop nhưng daemon ở máy chủ khác, rồi nhận lỗi thiếu `./site`. Hãy giải thích source phải tồn tại ở đâu và kiểm tra `docker context` như thế nào.

**Bài 8 — Chọn loại lưu trữ:** Chọn một trong bind, named volume, tmpfs cho: (a) source dev, (b) data PostgreSQL cần giữ, (c) file tạm của worker. Giải thích vòng đời và tác động của `docker compose down`.

**Bài 9 — Bảo mật:** Nếu file cấu hình chứa token được mount vào web root Nginx, rủi ro là gì? Vì sao read-only chưa đủ để bảo vệ token khỏi bị ứng dụng phục vụ ra bên ngoài?

### Dọn tài nguyên

Dùng `docker compose down` trong **đúng thư mục từng lab**. Lệnh này không xóa file source/config trên host và giữ named volume theo mặc định. Chỉ cân nhắc `down --volumes` khi đã chắc chắn không cần dữ liệu Redis và hiểu rõ phạm vi volume bị xóa.

## 10. Ghi nhớ

- **Bind mount gắn source host vào target container**; nó không copy mã nguồn vào image. Sử dụng `./src:/app` hoặc cú pháp dài `type: bind`.
- **Với mã nguồn/file cấu hình chỉ đọc**, dùng `read_only: true` và `bind.create_host_path: false` để giảm rủi ro ghi nhầm hoặc tạo đường dẫn sai.
- **File thay đổi qua mount không đồng nghĩa tiến trình tự reload**; HTML tĩnh có thể cập nhật ngay, code/config có thể cần watcher, reload hoặc recreate.
- **Mount có thể che khuất nội dung image tại target**; đặc biệt chú ý thư mục dependencies và những thư mục cấu hình có sẵn.
- **Bind source thuộc filesystem của Docker host/Engine**; kiểm tra đường dẫn, quyền truy cập, Docker Desktop và remote context.
- **Dùng đúng loại lưu trữ:** bind cho source/config dev, named volume cho dữ liệu bền vững, tmpfs cho dữ liệu tạm, secrets cho dữ liệu nhạy cảm và image được build để phát hành.
