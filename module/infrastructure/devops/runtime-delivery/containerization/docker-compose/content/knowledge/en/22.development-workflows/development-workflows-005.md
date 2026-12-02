# Loại trừ thư mục phụ thuộc, tệp sinh và dữ liệu nhạy cảm khỏi theo dõi

Trong chương **Quy trình phát triển** của module **DEVOPS_DOCKER_COMPOSE**, một vòng lặp phát triển hiệu quả thường có dạng: sửa mã trên host, Docker Compose nhận biết thay đổi, đồng bộ mã nguồn vào container hoặc rebuild/restart đúng service, sau đó lập trình viên kiểm tra kết quả. Tính năng **Compose Develop Watch** hỗ trợ workflow này qua khai báo `develop.watch` và lệnh `docker compose watch` hoặc `docker compose up --watch` ở những phiên bản CLI có hỗ trợ.

Nhưng **không phải tệp nào trong dự án cũng nên được theo dõi hoặc đồng bộ**. Thư mục phụ thuộc `node_modules` có thể chứa hàng chục nghìn file và binary theo hệ điều hành; `dist`, `coverage`, `tmp` và log là các tệp sinh ra; `.env`, khóa riêng tư và thư mục `secrets` có thể chứa thông tin nhạy cảm. Nếu coi tất cả chúng như mã nguồn, watcher có thể tạo vòng lặp đồng bộ, làm tăng tải CPU/I/O, đẩy file không tương thích vào container và vô tình đưa bí mật vào filesystem nơi không nên có.

Trọng tâm của bài là sử dụng **`develop.watch.ignore`** để loại trừ đúng những đường dẫn đó, đồng thời hiểu vì sao **`.gitignore`, `.dockerignore` và danh sách ignore của Compose Watch là ba lớp khác nhau**. Bạn sẽ dựng một stack thực hành Node.js + Redis có network, volume, environment và healthcheck, quan sát khi sửa file được theo dõi và khi sửa file bị bỏ qua, rồi xây dựng checklist an toàn cho máy cá nhân và CI.

## 1. "Theo dõi" ở đây nghĩa là gì?

Trong một repository phát triển, từ “theo dõi” có ít nhất ba nghĩa dễ nhầm:

1. **Compose Watch:** quan sát thay đổi của file trên host để thực hiện hành động như đồng bộ file, restart hoặc rebuild container.
2. **Git tracking:** quyết định file nào được đưa vào lịch sử phiên bản qua `git add`/`commit`.
3. **Docker build context:** quyết định file nào được gửi vào bộ build và có thể dùng bởi các chỉ thị như `COPY` trong Dockerfile.

Ba cơ chế phục vụ các bước khác nhau của quy trình, nên **không có một file ignore duy nhất bảo vệ mọi bước**.

| Cơ chế | Vị trí cấu hình | Chặn điều gì? | Không tự chặn điều gì? |
|---|---|---|---|
| **Compose Watch** | `develop.watch[].ignore` dưới service | File/đường dẫn bị loại khỏi hành động theo dõi **của rule đó**. | Git commit, Docker build context, bind mount được khai báo riêng, file do app chủ động đọc. |
| **Git** | `.gitignore` và index Git | File **chưa được track** bị bỏ qua khi Git xét file mới. | File đã được Git track từ trước; watch sync và build context. |
| **Docker build** | `.dockerignore` trong build context (hoặc cơ chế ignore tương ứng) | File bị loại khỏi dữ liệu gửi vào builder theo quy tắc build. | File đã được Git track, Compose Watch và bind mount runtime. |
| **Filesystem permission / secrets** | Quyền, secret store, `secrets:` của Compose | Giới hạn hoặc điều phối quyền truy cập dữ liệu nhạy cảm. | Không thay thế việc kiểm tra file có bị đưa vào image, log hay Git từ đường khác hay không. |

**Ví dụ:** Thêm `api/node_modules/` vào `.gitignore` giúp Git không gợi ý commit thư mục này nếu nó chưa được track. Nhưng rule Compose Watch `path: ./api` vẫn có thể theo dõi nó **nếu không có cấu hình loại trừ phù hợp**. Và Docker build có thể vẫn gửi thư mục đó vào context nếu `.dockerignore` không loại bỏ.

### Tại sao một thư mục phải được loại trừ ở nhiều lớp?

```mermaid
flowchart TB
    HOST["api/ trên máy phát triển"]
    HOST --> G["Git: .gitignore"]
    HOST --> B["Docker build: .dockerignore"]
    HOST --> W["Compose Develop Watch: ignore"]
    G --> HIST["Lịch sử source code / commit"]
    B --> IMG["Build context → image"]
    W --> ACT["Sự kiện sync / restart / rebuild"]
    X["node_modules, dist, logs, .env, secrets"] -.->|"Cần chính sách riêng ở từng lớp"| G
    X -.->|"Cần chính sách riêng ở từng lớp"| B
    X -.->|"Cần chính sách riêng ở từng lớp"| W
```

Sơ đồ chỉ mô tả các lớp kiểm soát. **Ignore không phải cơ chế an toàn tuyệt đối**: ứng dụng vẫn có thể đọc secret từ file mà bạn cố ý mount; một script có thể copy secret ra thư mục được theo dõi; và file đã được commit có thể vẫn nằm trong lịch sử Git. Cần kiểm tra cả quyền truy cập, nơi lưu bí mật và hành vi của pipeline.

## 2. Cấu trúc một rule Compose Watch

Ví dụ tập trung vào mã nguồn Node.js:

```yaml
services:
  api:
    build:
      context: ./api
    develop:
      watch:
        - action: sync
          path: ./api
          target: /app
          ignore:
            - node_modules/
            - dist/
            - coverage/
            - .env
            - .env.*
            - secrets/
            - "*.log"
```

Giải thích từng phần:

- `develop.watch` là danh sách các **rule theo dõi** của service `api`.
- `action: sync` yêu cầu đồng bộ những thay đổi phù hợp từ đường dẫn host sang target trong container.
- `path: ./api` là **đường dẫn nguồn trên host** được theo dõi; không phải một đường dẫn bên trong container.
- `target: /app` là **đường dẫn đích trong filesystem container** cho hành động sync.
- `ignore` liệt kê file/thư mục **không nên được đồng bộ theo rule này**.
- Một rule `action: rebuild` theo dõi thay đổi Dockerfile hoặc file khai báo dependencies để build lại image/container thay vì chỉ copy file.

### Ignore được hiểu tương đối với path của từng rule

Đây là chi tiết quan trọng nhất. Với:

```yaml
path: ./api
ignore:
  - node_modules/
  - dist/
  - .env
```

`node_modules/` nghĩa là thư mục tương ứng **bên dưới `./api`**, ví dụ `./api/node_modules`, chứ không phải `./node_modules` ở cấp gốc repository. Nếu đổi rule thành `path: ./api/src` thì các mẫu ignore lại được xét **tương đối với `./api/src`**. Một thư mục `api/node_modules` nằm ngoài `api/src` sẽ không nằm trong phạm vi theo dõi ngay từ đầu.

Các pattern ignore dùng ngữ nghĩa tương tự cú pháp `.dockerignore`; dấu `/` ở cuối làm rõ ý định loại trừ thư mục. Với file nằm sâu nhiều cấp, có thể dùng glob phù hợp như `**/*.log` hoặc `**/*.pem`, nhưng cần kiểm tra cách CLI đang dùng diễn giải pattern, đặc biệt khi dùng ký tự đại diện. Không nên dựa vào một pattern mơ hồ để bảo vệ toàn bộ secret.

**Một rule ignore chỉ áp dụng cho rule đó.** Nếu service có rule khác theo dõi `./api` hoặc một thư mục cha, cần kiểm tra riêng danh sách ignore của rule thứ hai. Đừng cho rằng loại trừ một nơi sẽ tự động loại trừ mọi hành động `rebuild`/`sync` khác.

## 3. Những loại file nên loại trừ và những loại file cần giữ

### 3.1. Thư mục dependencies được cài cục bộ

Ví dụ thường gặp:

- Node.js: `node_modules/`.
- Python: `.venv/`, `venv/`, `__pycache__/`.
- Java/Gradle: `.gradle/`, `build/` (cần phân biệt cache và artifact build).
- Java/Maven: `target/` chứa kết quả build.
- Frontend: cache của bundler và package manager như `.next/cache/` hoặc `.cache/`.

Lý do loại trừ:

1. **Rất nhiều file:** một thao tác `npm install` có thể phát sinh hàng nghìn sự kiện filesystem.
2. **Khác nền tảng:** dependency chứa native binary trên macOS/Windows có thể không tương thích Linux trong container.
3. **Tạo vòng lặp:** container hoặc công cụ build ghi lại output, watcher thấy thay đổi rồi sync/restart liên tục.
4. **Không phải source cần commit:** dependencies nên được tái tạo từ manifest và lockfile trong workflow được quản lý.

**Không loại trừ nhầm manifest và lockfile.** Với Node.js, `package.json` và `package-lock.json` thường cần theo dõi bằng Git và đưa vào build context để cài dependencies tái tạo được. Chúng có thể cần một **rule rebuild riêng** khi thay đổi, không đồng nghĩa được bỏ hoàn toàn khỏi cơ chế build.

### 3.2. Tệp sinh ra từ build/test/runtime

Ví dụ: `dist/`, `coverage/`, `tmp/`, `logs/`, `*.log`, `*.tsbuildinfo`, `.cache/`, report test hoặc file tạm của editor.

Nhiều artifact có thể tạo ra liên tục và không liên quan tới thay đổi source cần đồng bộ. Nếu watcher theo dõi chúng, mỗi lần chạy test hoặc build có thể kích hoạt rebuild/refresh không cần thiết.

**Phải xét vai trò thật của artifact:** nếu ứng dụng **chạy trực tiếp từ `dist`**, việc bỏ qua `dist` mà không có rule build tương ứng sẽ khiến container dùng bản cũ. Lúc đó nên thiết kế `source change → rebuild application` hoặc pipeline build rõ ràng, thay vì chỉ thêm `dist/` vào ignore rồi hy vọng app tự cập nhật.

### 3.3. Dữ liệu nhạy cảm

Các ví dụ phổ biến:

- `.env`, `.env.local`, `.env.production` chứa mật khẩu/token.
- `secrets/` hoặc file `credentials.json`, `*.pem`, `*.key`.
- Private key, chứng chỉ chưa được phép chia sẻ, kubeconfig, cloud credential.
- File cấu hình có chứa connection string với password, session dump hay data export thực.

Cần **vừa loại khỏi Watch, vừa khỏi build context và Git**, đồng thời bảo vệ bằng permission, secret store/`secrets:` và tránh lộ qua log. Đặc biệt, một ignore pattern không tự mã hóa bí mật và không xóa bản copy đã bị đưa vào image, container hoặc Git từ trước.

### 3.4. Bảng quyết định

| Đường dẫn ví dụ | Compose Watch | Git | Docker build context |
|---|---|---|---|
| `api/server.js` | **Theo dõi** để sync/restart khi sửa source. | Track. | Đưa vào image. |
| `api/package.json` | **Rebuild** nếu thay manifest; không chỉ sync. | Track. | Đưa vào image. |
| `api/package-lock.json` nếu dự án có | Thường rebuild khi thay lockfile. | Track. | Đưa vào image để cài đúng phiên bản. |
| `api/node_modules/` | Ignore. | Ignore nếu chưa track. | Ignore, cài trong image khi cần. |
| `api/dist/` của workflow chạy source | Ignore nếu không phải runtime input. | Thường ignore. | Thường ignore; điều chỉnh nếu image cần dist. |
| `api/coverage/`, `api/logs/` | Ignore. | Ignore. | Ignore. |
| `api/.env`, `api/secrets/` | Ignore. | Ignore; giữ secret ngoài Git. | Ignore; không COPY bí mật vào image. |
| `api/.env.example` không có secret | Có thể không cần sync. | **Track** làm mẫu cấu hình. | Tùy image, thường không cần COPY. |
| `api/Dockerfile` | Trigger **rebuild**, không sync vào `/app`. | Track. | Dùng làm chỉ dẫn build. |

## 4. Lab chạy được: Compose Watch cho Node.js + Redis

Ta dựng một project nhỏ có:

- **`api`**: HTTP server Node.js, mã nguồn nằm trong `api/server.js` trên host. Compose Watch đồng bộ mã, restart API khi sửa source và rebuild khi thay Dockerfile/package manifest.
- **`cache`**: Redis có healthcheck `PING` và named volume `redis_data`. Dữ liệu của nó không nằm trong cây source được theo dõi.
- **`inspector`**: container tùy chọn để kiểm tra kết nối Redis theo tên service khi bật profile `debug`.
- **`app_net`**: network chung; host chỉ publish HTTP của API trên loopback.

Lab dùng Node core modules, **không cài package ngoài**, để làm rõ sự khác biệt giữa mã nguồn cần watch và thư mục dependencies giả định của dự án thực. Phần mở rộng sau sẽ bàn cách làm khi có `npm ci` hoặc build pipeline thực.

### 4.1. Tạo cấu trúc thư mục

```text
compose-watch-lab/
├── compose.yaml
├── .gitignore
└── api/
    ├── Dockerfile
    ├── .dockerignore
    ├── package.json
    └── server.js
```

Các thư mục như `api/node_modules`, `api/dist`, `api/coverage` hoặc `api/.env` **không bắt buộc tồn tại** để chạy lab. Bạn có thể tạo file/directory giả an toàn ở bước kiểm chứng ignore, nhưng **không tạo secret thật** chỉ để thực hành.

File `api/package.json`:

```json
{
  "name": "compose-watch-lab",
  "version": "1.0.0",
  "private": true,
  "type": "commonjs",
  "scripts": {
    "start": "node server.js"
  }
}
```

File `api/server.js`:

```javascript
const http = require("node:http");

const port = Number(process.env.PORT || "3000");
const message = "Phiên bản A";

const server = http.createServer((request, response) => {
  if (request.url === "/health") {
    response.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" });
    response.end("ok\n");
    return;
  }

  response.writeHead(200, { "Content-Type": "text/plain; charset=utf-8" });
  response.end(
    "mode=" + (process.env.APP_MODE || "dev") +
    "; message=" + message + "\n"
  );
});

server.listen(port, "0.0.0.0", () => {
  console.log("[startup] HTTP listening on " + port);
});

process.on("SIGTERM", () => {
  console.log("[shutdown] received SIGTERM");
  server.close(() => process.exit(0));
});
```

Bạn sẽ sửa chuỗi `"Phiên bản A"` thành `"Phiên bản B"` ở phần thực hành; không sửa build image trực tiếp. Endpoint `/health` giúp Compose healthcheck nhận biết Node đang trả HTTP.

File `api/Dockerfile`:

```dockerfile
FROM node:22-alpine

WORKDIR /app
RUN chown node:node /app

COPY --chown=node:node package.json server.js ./

USER node
EXPOSE 3000
CMD ["node", "server.js"]
```

Ở đây target `/app` được cấp quyền ghi cho user `node`, để hành động sync của Compose Watch có thể tạo/cập nhật file dưới target. Watch cần quyền truy cập và các tiện ích filesystem thích hợp trong image; nếu chuyển sang image cực kỳ tối giản hoặc chạy user không có quyền ghi, sync có thể thất bại dù YAML hợp lệ.

Không cần `npm install` vì server mẫu chỉ dùng Node built-in modules. Trong dự án thật, bước cài dependencies nên dựa trên manifest/lockfile và được quản lý riêng trong quá trình build.

### 4.2. File .dockerignore: loại khỏi build context

File `api/.dockerignore`:

```dockerignore
node_modules
dist
coverage
tmp
logs
.cache
.env
.env.*
secrets
**/*.log
**/*.pem
**/*.key
.git
```

Build context của service sẽ là `./api`, nên các pattern trong file `api/.dockerignore` áp dụng cho nội dung của **context đó**. File này giúp tránh gửi dependency host, file sinh và bí mật vào builder khi không cần.

**Lưu ý:** File `.dockerignore` **không quyết định Git có track file hay không**. Nó cũng không phải lý do để bỏ hẳn `develop.watch.ignore`: mục tiêu của Compose Watch là xử lý sự kiện/đồng bộ khi phát triển, còn Docker build xử lý dữ liệu gửi tới builder.

### 4.3. File compose.yaml với các rule Watch

Đặt file sau tại gốc `compose-watch-lab`:

```yaml
name: compose-watch-lab

services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    ports:
      - "127.0.0.1:${API_PORT:-8099}:3000"
    environment:
      PORT: "3000"
      APP_MODE: development
      REDIS_HOST: cache
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:3000/health').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
      interval: 5s
      timeout: 3s
      retries: 10
    develop:
      watch:
        - action: sync+restart
          path: ./api
          target: /app
          ignore:
            - node_modules/
            - dist/
            - coverage/
            - tmp/
            - logs/
            - .cache/
            - .git/
            - .env
            - .env.*
            - secrets/
            - "**/*.log"
            - "**/*.pem"
            - "**/*.key"
            - Dockerfile
            - .dockerignore
            - package.json
        - action: rebuild
          path: ./api/Dockerfile
        - action: rebuild
          path: ./api/package.json
        - action: rebuild
          path: ./api/.dockerignore
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  inspector:
    image: redis:7-alpine
    profiles: ["debug"]
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    depends_on:
      cache:
        condition: service_healthy
    networks:
      - app_net

volumes:
  redis_data:

networks:
  app_net:
```

Những điểm quan trọng:

| Cấu hình | Mục đích |
|---|---|
| `develop.watch[0].action: sync+restart` | Với file source không bị ignore, đồng bộ sang `/app` rồi restart container API để Node đọc code mới. |
| `path: ./api`, `target: /app` | Chọn cây file host và vị trí runtime trong container. |
| `ignore: node_modules/, dist/, ...` | Tránh đồng bộ dependencies, output sinh, log, secret và một số file chỉ dành cho build. |
| `action: rebuild` cho Dockerfile/package.json/.dockerignore | Thay file quyết định nội dung image thì build lại thay vì chỉ copy vào `/app`. |
| `REDIS_HOST: cache` | Ví dụ một cấu hình service DNS nội bộ; server Node mẫu **chưa kết nối Redis**. |
| `redis_data:/data` | Dữ liệu Redis được giữ trong named volume và **không nằm trong watch path `./api`**. |
| `healthcheck` | Kiểm tra API HTTP và Redis PING khi stack vận hành. |
| `inspector.profiles: ["debug"]` | Không tự start mặc định; có thể bật để kiểm tra Redis bằng client có sẵn. |

**Về phiên bản:** `develop.watch`, hành động `sync+restart` và các tùy chọn liên quan có mức hỗ trợ khác nhau giữa các bản Compose CLI. Trước khi chạy, kiểm tra `docker compose version` và `docker compose watch --help`. Nếu CLI không nhận `sync+restart`, xem phần phương án thay thế; đừng tự sửa YAML để tạo cờ không tồn tại.

**Về bảo mật:** `REDIS_HOST` chỉ là tên host nội bộ, không phải password. Redis trong lab không publish cổng và không có authentication, nên chỉ phù hợp môi trường thực hành cô lập. Khi có secrets thật, cần lưu/cấp chúng bằng cơ chế riêng, không đưa vào `./api` chỉ vì watcher đã có danh sách ignore.

### 4.4. Thêm .gitignore cho repository

Tại gốc `compose-watch-lab`, file `.gitignore` có thể là:

```gitignore
# Dependency và output cục bộ.
api/node_modules/
api/dist/
api/coverage/
api/tmp/
api/logs/
api/.cache/
*.log

# Bí mật, cấu hình riêng máy, khóa riêng.
.env
.env.*
!.env.example
api/.env
api/.env.*
!api/.env.example
api/secrets/
*.pem
*.key
```

File này dành cho **Git**, không phải Compose Watch. Các file như `api/package.json`, `api/server.js`, `api/Dockerfile` và `api/.dockerignore` **vẫn nên được version hóa**. Trong một dự án thực có lockfile, thông thường cũng nên track lockfile để môi trường cài đúng dependency, không đưa nó vào danh sách Git ignore.

Các dấu `!` trong ví dụ cho phép giữ những file mẫu như `.env.example` nếu chúng không chứa secret. **Không đặt mật khẩu thật vào file mẫu** chỉ vì file đó được Git track.

## 5. Kiểm tra CLI và bắt đầu theo dõi

### 5.1. Kiểm tra Compose đã hiểu cấu hình chưa

Tại thư mục `compose-watch-lab`:

```bash
docker compose version
docker compose watch --help
docker compose config --quiet
docker compose config --services
```

`docker compose config --quiet` xác nhận Compose phân tích cấu hình, nhưng **không chứng minh** sync thật thành công, ignore pattern phù hợp hay filesystem có quyền ghi. Nếu CLI báo không hỗ trợ `develop` hoặc `sync+restart`, cần nâng cấp phù hợp hoặc dùng phương án ở mục 10.

Trong một môi trường có biến nhạy cảm, **không đăng nguyên output `docker compose config` lên log công khai**: nó có thể hiển thị giá trị đã nội suy. Bài lab chỉ dùng các biến không nhạy cảm.

### 5.2. Dựng stack ở nền

```bash
docker compose up --build -d
docker compose ps --all
docker compose logs --tail=50 api
```

Kiểm tra API từ Docker host:

```bash
curl http://127.0.0.1:8099/
curl http://127.0.0.1:8099/health
```

Kết quả dự kiến khi server healthy:

```text
mode=development; message=Phiên bản A
ok
```

Hai lệnh `curl` được chạy riêng nên mỗi lệnh in một phần kết quả tương ứng. Nếu host port 8099 đã bị chiếm, đặt `API_PORT` sang một cổng trống rồi dùng `docker compose up -d` để áp dụng. Từ container cùng network, địa chỉ dịch vụ là `api:3000`, không phải host port 8099.

### 5.3. Bật Compose Watch

Trong **terminal thứ hai** và cùng thư mục project, chạy:

```bash
docker compose watch
```

Giữ lệnh này đang chạy để nhận sự kiện thay đổi file. Một lựa chọn khác, khi CLI hỗ trợ, là chạy `docker compose up --build --watch` để khởi động và theo dõi trong cùng một terminal; cách đó khác với `up -d` rồi `watch` ở hai terminal.

Khi đã chạy `docker compose up --build -d`, lệnh `docker compose watch` theo dõi project đang hoạt động. Hành động `sync+restart` chỉ áp dụng khi Watch đang chạy: **chỉ có `develop.watch` trong YAML không đủ để tự đồng bộ file nếu không bật Watch**.

Kết thúc chế độ Watch bằng Ctrl+C trong terminal đang theo dõi. Khi stack được khởi chạy riêng ở nền, việc thoát lệnh Watch **không nên được coi là dọn toàn bộ project**; sau đó dùng `docker compose down` khi thực sự muốn tháo stack.

## 6. Chứng minh file được theo dõi sẽ được cập nhật

Khi Compose Watch đang chạy, mở `api/server.js` trên host và sửa:

```javascript
const message = "Phiên bản B";
```

Lưu file rồi quan sát terminal Watch và log:

```bash
docker compose logs --tail=50 api
curl http://127.0.0.1:8099/
```

Với action `sync+restart` hoạt động đúng:

1. Compose Watch nhận sự kiện thay đổi `server.js` dưới `path: ./api`.
2. File không khớp ignore rule, nên được đồng bộ vào `/app`.
3. Container `api` được restart để Node chạy lại mã mới.
4. Response HTTP sau khi API ready sẽ có `message=Phiên bản B`.
5. Cache Redis và named volume không phải rebuild/restart chỉ vì source API đổi.

Nếu gọi HTTP đúng lúc restart, bạn có thể gặp lỗi kết nối ngắn; hãy đợi healthcheck và thử lại. **Compose Watch không bảo đảm zero downtime** và không thay thế graceful shutdown/retry khi ứng dụng cần liên tục phục vụ.

Có thể xác nhận nội dung trong container:

```bash
docker compose exec api cat /app/server.js
docker compose ps --all
```

Nếu server vẫn báo phiên bản A, hãy kiểm tra Watch còn chạy không, CLI có hiểu action `sync+restart` không, source `./api/server.js` có nằm trong path và target `/app` có quyền ghi không. Đừng vội sửa DNS hoặc xóa Redis volume.

## 7. Chứng minh thư mục dependencies, output và secret bị bỏ qua

### 7.1. Tạo file sinh **không nhạy cảm** để thử

Giữ Watch đang chạy. Trong thư mục `compose-watch-lab`, tạo một vài đường dẫn thử nghiệm **chỉ chứa văn bản vô hại**:

```text
api/
├── node_modules/
│   └── fake-package.txt
├── dist/
│   └── generated.txt
├── coverage/
│   └── summary.txt
├── logs/
│   └── server.log
└── secrets/
    └── fake-test-only.txt
```

Các file này chỉ là dữ liệu minh họa. Không tạo mật khẩu thật hoặc sao chép token production vào `api/secrets` để chứng minh ignore hoạt động.

Trong terminal Watch, việc tạo/sửa chúng **không nên kích hoạt `sync+restart` cho rule đồng bộ source**, bởi `node_modules/`, `dist/`, `coverage/`, `logs/`, `secrets/` đều được ignore. Hãy quan sát log Watch và xem Node có bị restart không.

Để kiểm tra sâu hơn trên container:

```bash
docker compose exec api ls -la /app
```

Trong lab sạch và chưa có những file này trong image, các thư mục test bị ignore thường **không được sync sang `/app`**. Nếu vẫn thấy chúng, có thể chúng đã nằm sẵn trong image/container từ một lần build trước, được một rule khác sync, hoặc ứng dụng tự tạo ra chúng. **Ignore chỉ chặn hành động Watch tương ứng; nó không xóa file cũ khỏi container một cách mặc định.**

### 7.2. Kiểm tra file .env và khóa mà không dùng secret thật

Bạn có thể tạo file `api/.env` chỉ chứa dòng giả không nhạy cảm như `FAKE_VALUE=example`, rồi kiểm tra watcher không đồng bộ nó. Nhưng tránh để một file có tên `.env` với dữ liệu nhạy cảm trong thư mục được Watch theo dõi ngay từ đầu; ignore là một lớp giảm rủi ro, không phải nơi lưu bí mật đáng tin cậy.

Với file sâu hơn như `api/config/dev.key` hoặc `api/keys/private.pem`, pattern `**/*.key`/`**/*.pem` có ý định loại trừ cả file nested. Nếu CLI/version/OS xử lý pattern khác điều bạn dự đoán, hãy cập nhật ignore cụ thể và kiểm thử bằng file giả trước khi sử dụng workflow với dữ liệu thực.

**Cần nhớ:** Nếu bạn thêm `api/.env` vào Git từ trước, `.gitignore` mới **không tự xóa file khỏi lịch sử Git**. Nếu secret thật đã từng được commit hoặc đưa vào image, phải xử lý lộ bí mật, rotation và làm sạch lịch sử/repository theo quy trình riêng — không coi việc thêm một dòng ignore là đã khắc phục sự cố.

### 7.3. Thay Dockerfile/package.json: dùng rebuild thay vì sync

Sửa một dòng hợp lệ trong `api/Dockerfile`, chẳng hạn thêm một `LABEL` mô tả lab (hoặc sửa metadata không ảnh hưởng ứng dụng), rồi quan sát Watch:

```dockerfile
LABEL org.example.purpose="compose-watch-lab"
```

Dòng này phải được **chèn vào Dockerfile hợp lệ**, không thay toàn bộ nội dung file. Rule `action: rebuild` cho `./api/Dockerfile` sẽ yêu cầu build lại image và recreate service theo cách Compose Watch hỗ trợ.

Tương tự, khi đổi `api/package.json`, rule rebuild riêng có ý nghĩa hơn sync đơn thuần: trong dự án thật, dependency manifest thay đổi có thể cần chạy lại quá trình cài package khi build.

**Ví dụ hiện tại không có dependencies ngoài**, nên thay `package.json` không làm xuất hiện thư viện mới. Với dự án dùng `npm ci`, cần chuẩn bị lockfile, Dockerfile và rule rebuild phù hợp. Không đưa `node_modules` của host vào container để thay cho một bước cài dependency trong image.

## 8. Phân biệt .dockerignore, .gitignore và develop.watch.ignore

Ba file/rule có thể chứa các pattern trông giống nhau, nhưng **không cùng điểm áp dụng**.

### .gitignore: bảo vệ repository và giảm nhiễu git status

```bash
git status --short
git check-ignore -v api/node_modules/fake-package.txt
git check-ignore -v api/dist/generated.txt
```

Các lệnh trên **chỉ để người học chạy trong một repository Git thực tế**; lab không yêu cầu phải `git init`. `git check-ignore -v` giúp biết quy tắc nào khiến file chưa track bị ignore.

Nếu một file đã được Git track, thêm nó vào `.gitignore` **không tự bỏ track**. Cần quy trình gỡ khỏi Git index, xử lý lịch sử và bảo vệ/đổi credential nếu từng có secret. Không xóa bừa nội dung thư mục source để “sửa” tracking.

### .dockerignore: hạn chế build context

```bash
docker compose build api
```

File `api/.dockerignore` loại trừ dependencies/output/secret khỏi context khi build `api`. Nhưng nếu image chứa file nhạy cảm từ bước khác, từ base image hoặc được copy/chèn bằng script khác, `.dockerignore` không xóa nó một cách thần kỳ.

Với Dockerfile chỉ `COPY package.json server.js ./` như lab, phạm vi copy đã hẹp. `.dockerignore` vẫn có ích như lớp bảo vệ khi Dockerfile được mở rộng bằng `COPY . .` ở tương lai.

### develop.watch.ignore: giảm sự kiện và đồng bộ runtime

Compose Watch quan sát thay đổi ở `path` rồi thực hiện `action` đối với các file không bị ignore. Cơ chế này hoạt động khi Watch đang chạy, **không phụ thuộc việc file có được Git track hay không**.

Ba câu hỏi kiểm tra tốt là:

1. “File này có nên xuất hiện trong **commit** không?” → xem `.gitignore` và Git index.
2. “File này có nên được gửi vào **image build context** không?” → xem `.dockerignore` và Dockerfile.
3. “Sửa file này có nên kích hoạt **sync/restart/rebuild trong dev** không?” → xem `develop.watch.path`, `ignore` và `action`.

**Đừng dùng một cơ chế để thay nhiệm vụ của hai cơ chế còn lại.**

## 9. An toàn dữ liệu: secrets, logs, mounts và volume

### Watch ignore không phải security boundary

Các pattern `.env`, `secrets/`, `**/*.pem` chỉ hạn chế file được Compose Watch xử lý trong rule tương ứng. Chúng **không ngăn** một container truy cập secret nếu bạn cố ý cấp bằng bind mount, không mã hóa secret trong repository và không xóa nội dung từng bị lộ qua log.

Với hệ thống có mật khẩu database, API token hoặc private key:

- Cấp secret qua `secrets:`, secret store hoặc cơ chế quản lý phù hợp với môi trường.
- Để file nguồn chứa secret ở vị trí được bảo vệ, tránh đặt bên trong cây source được đồng bộ nếu không có nhu cầu.
- Giới hạn quyền truy cập và tránh in secret qua log, `printenv`, `docker compose config` hoặc healthcheck output.
- Không dùng dữ liệu production để thử nghiệm ignore/watch.
- Nếu một secret bị commit hoặc push, xem đó là sự cố cần **thu hồi/rotate credential** và xử lý lịch sử phù hợp.

### Watch không thay named volume cho dữ liệu bền vững

Trong lab, Redis lưu AOF vào named volume `redis_data`, không phải vào `./api/data`. Vì vậy, thay `server.js` không kéo theo việc sync database file, và `docker compose down` mặc định không xóa volume.

Kiểm tra dữ liệu:

```bash
docker compose exec cache redis-cli SET lesson:watch retained
docker compose exec cache redis-cli GET lesson:watch
docker compose down
docker compose up -d
docker compose exec cache redis-cli GET lesson:watch
```

Khi Redis ghi AOF và dừng bình thường, key thường tồn tại sau recreate. **Không dùng `down --volumes` để xử lý file watcher không hoạt động**, vì lệnh này có thể xóa dữ liệu của service khác trong stack.

### Nếu dùng bind mount thay Watch?

Ví dụ:

```yaml
services:
  api:
    volumes:
      - "./api:/app"
```

Bind mount cho container truy cập trực tiếp source trên host. Nó có những đặc điểm và vấn đề khác Compose Watch:

- File trên host được mount vào target, **không đi qua `develop.watch.ignore`** như hành động sync.
- Thư mục `node_modules` hoặc `.env` vẫn có thể nhìn thấy trong container thông qua mount nếu chúng nằm dưới source và target tương ứng.
- Bind mount có thể che file/dependencies đã có sẵn trong image, gây lỗi permission hoặc file watching trên Docker Desktop.
- Với ứng dụng cần hot reload, phải cấu hình watcher của chính framework/process nếu chỉ dùng bind mount.

**Không nên vô tư khai báo bind mount cả `./api:/app` và Compose Watch sync lên chính `/app`** trong cùng một workflow: hai cơ chế chồng lên nhau gây khó hiểu về nguồn file, quyền ghi và cơ chế restart. Hãy chọn một phương án chính và thiết kế ngoại lệ có chủ đích.

## 10. Phương án khi Compose CLI chưa hỗ trợ Watch hoặc sync+restart

Kiểm tra công cụ trước:

```bash
docker compose version
docker compose watch --help
docker compose config --quiet
```

Nếu `docker compose watch` chưa được hỗ trợ, có thể vẫn phát triển bằng:

1. **Bind mount** thư mục source (kèm giới hạn quyền và tránh mount secret/dependencies không cần thiết), sử dụng công cụ hot reload bên trong container; hoặc
2. **Build lại có chủ đích** khi sửa code rồi `docker compose up -d --build`, chấp nhận chậm hơn nhưng có thể tái tạo; hoặc
3. Nâng cấp Compose CLI theo chính sách môi trường, sau khi kiểm tra tương thích của `develop.watch` và các action.

Nếu CLI có `watch` và `action: sync` nhưng không hỗ trợ `sync+restart`, một biến thể có thể dùng:

```yaml
services:
  api:
    # Giữ phần build/environment của service thật.
    develop:
      watch:
        - action: sync
          path: ./api
          target: /app
          ignore:
            - node_modules/
            - dist/
            - .env
            - secrets/
```

**Nhưng `sync` đơn thuần không tự restart Node process trong lab**, vì code Node đang được load vào bộ nhớ khi tiến trình start. Nếu dùng `sync`, cần chạy ứng dụng với cơ chế hot reload phù hợp (ví dụ `node --watch server.js` khi Node/CLI/nền tảng hỗ trợ) hoặc restart có chủ đích. Đừng mặc định một file đã được sync nghĩa là server đã thực thi bản code mới.

Với các công nghệ biên dịch như TypeScript, Java, Go hoặc Rust, `sync` source có thể không đủ: cần action rebuild, công cụ compile-watch hoặc quy trình build phù hợp với runtime artifact.

## 11. Điều gì xảy ra trên Docker Desktop và môi trường CI?

### Docker Desktop/macOS/Windows

File events có thể đi qua filesystem chia sẻ giữa hệ điều hành host và Linux VM. Một số editor dùng **atomic replace**, một số công cụ build ghi rất nhiều file, và filesystem Windows có quy tắc đường dẫn/quyền khác Linux. Điều đó có thể làm watcher nhận nhiều sự kiện, nhận trễ hoặc sync thất bại.

Bộ kiểm tra nên theo thứ tự:

1. Xác định Docker context/Engine đúng.
2. Xác nhận đường dẫn `path` thực sự chứa file đang sửa.
3. Xác nhận `ignore` không vô tình loại cả source cần sync.
4. Xem terminal `docker compose watch` và log ứng dụng.
5. Kiểm tra quyền ghi `target` theo user đang chạy trong container.
6. Dùng endpoint HTTP/healthcheck để xác nhận code mới thực sự chạy.

Không tăng quyền toàn hệ thống hoặc dùng `chmod 777` chỉ để “làm watcher chạy”; cần biết lỗi đến từ path, permission hay khả năng của CLI.

### CI: thường không cần chạy Watch liên tục

Compose Watch hướng tới vòng lặp phát triển tương tác. Trong CI, nguồn code được checkout theo commit và quá trình build/test nên **có điểm bắt đầu/kết thúc rõ ràng**, không dựa vào watcher liên tục chờ file thay đổi.

Một chuỗi CI thường là:

```bash
docker compose -p ci-watch-example config --quiet
docker compose -p ci-watch-example up -d --build
docker compose -p ci-watch-example ps --all

# Chạy kiểm thử nghiệp vụ ở đây, với timeout và healthcheck phù hợp.

# Cleanup phải được CI gọi cả khi test thất bại.
docker compose -p ci-watch-example down
```

Đây là mẫu quy trình, không tự bảo đảm `down` sẽ chạy nếu runner dừng sau một lệnh lỗi; cần đặt cleanup vào `finally`/`after_script` của CI. Dùng project name riêng theo job, tránh xung đột cổng host và không để workspace chứa secret lẫn với source được copy vào image.

**Watch ignore không phải thay thế cho security scanning, build reproducibility hoặc kiểm tra artifact của CI.** Các file sinh trong pipeline và credential phải được quản lý theo vòng đời của pipeline và chính sách tổ chức.

## 12. Bảng xử lý sự cố theo triệu chứng

| Hiện tượng | Nguyên nhân có thể | Bước kiểm tra |
|---|---|---|
| `docker compose watch` báo lệnh không tồn tại | Phiên bản CLI chưa hỗ trợ. | `docker compose version`, `watch --help`; dùng phương án fallback. |
| `config` báo action không hợp lệ | CLI/spec chưa hỗ trợ `sync+restart` hoặc YAML đặt sai. | Kiểm tra phiên bản, thụt lề `develop.watch` và action phù hợp. |
| Sửa `server.js` nhưng HTTP vẫn hiện phiên bản A | Watch chưa chạy; file bị ignore; sync lỗi; app chưa restart. | Terminal Watch, `exec api cat /app/server.js`, log startup, healthcheck. |
| Sửa `api/node_modules` làm API restart liên tục | Ignore thiếu, sai rule hoặc phạm vi `path` khác dự đoán. | Kiểm tra `watch[].ignore` **trên từng rule**, đường dẫn tương đối và event log. |
| Thay `package.json` nhưng dependency không cập nhật | Chỉ sync manifest, không rebuild/cài package trong image. | Thêm rule rebuild và Dockerfile cài dependency từ manifest/lockfile. |
| Sync thất bại với `permission denied` | User container không được ghi target hoặc image thiếu tiện ích filesystem cần thiết. | Kiểm tra UID/GID, quyền target và image; không chạy privileged tùy tiện. |
| App không có file dù Watch log báo sync | Target sai, mount khác che target, process đọc path khác. | `docker compose exec api ls /app`, cấu hình `working_dir`, bind mount và log. |
| File `.env` xuất hiện trong container | Một rule khác theo dõi nó, bind mount đưa vào, Dockerfile COPY hoặc đã tồn tại trước đó. | Đối chiếu cả Watch, mount, Dockerfile/.dockerignore và trạng thái container cũ. |
| Git vẫn thấy file secret đã ignore | File từng được track; `.gitignore` không tự untrack. | Kiểm tra Git index, thu hồi credential nếu đã lộ, xử lý theo quy trình bảo mật. |
| CPU/I/O tăng sau khi chạy test | Watch theo dõi output sinh liên tục hoặc node_modules. | Ignore `coverage`/`dist`/`tmp` và xem event log. |
| Trên macOS/Windows, watcher chậm hoặc không nhận file | File sharing/atomic replace/đặc thù filesystem. | So đường dẫn host–container, sự kiện Watch, Docker Desktop và log. |
| Redis mất dữ liệu sau khi xử lý lỗi Watch | Xóa nhầm named volume hoặc đổi project name. | `docker compose ps`, `volumes`, kiểm tra `down --volumes` và backup. |

### Bộ lệnh chẩn đoán trong lab

```bash
docker compose version
docker compose watch --help
docker compose config --quiet
docker compose ps --all
docker compose logs --tail=100 api
docker compose exec api ls -la /app
docker compose exec api cat /app/server.js
docker compose exec cache redis-cli PING
docker context show
```

Nếu container `api` chưa start, `docker compose exec api ...` sẽ thất bại. Trước tiên kiểm tra output từ `up --build -d`, Dockerfile, quyền image, healthcheck và terminal Watch; không dùng một lỗi `exec` làm bằng chứng chắc chắn rằng ignore sai.

## 13. Checklist thiết kế Watch cho một dự án thật

Trước khi đưa `develop.watch` vào project, hãy trả lời các câu hỏi:

| Nhóm | Câu hỏi | Quy tắc thực hành |
|---|---|---|
| **Phạm vi** | `path` có quá rộng không? | Chọn cây source nhỏ nhất có ích; tránh theo dõi cả repository nếu chỉ cần `api/src`. |
| **Dependencies** | Thư mục dependency trên host có đi vào container không? | Ignore `node_modules`/`.venv`; cài lại dependencies đúng OS/runtime trong image. |
| **Generated files** | Build/test có tạo output liên tục? | Ignore cache/log/report không dùng làm input; chọn rebuild khi artifact cần thiết. |
| **Secrets** | Có `.env`, key, credential hoặc dump nhạy cảm trong phạm vi path? | Tránh lưu dưới watch path, ignore nhiều lớp và cấp qua secret store phù hợp. |
| **Action** | Thay file cần sync, restart hay rebuild? | Source runtime → sync/restart; Dockerfile/manifest → rebuild. |
| **Target** | Container user có quyền ghi không? | Thiết kế `WORKDIR`, `USER`, quyền thư mục và công cụ filesystem. |
| **Git** | Những file không nên commit có bị Git bỏ qua? | `.gitignore` và kiểm tra index; không bỏ lockfile cần thiết. |
| **Build** | Builder có nhận file nhạy cảm/output không? | `.dockerignore`, COPY có chọn lọc và review image build. |
| **Runtime data** | Database/cache có bị watch nhầm không? | Dùng named volume riêng; không theo dõi thư mục dữ liệu đang ghi. |
| **Quan sát** | Làm sao biết action đúng? | Watch log, app log, `exec`, healthcheck và endpoint kiểm thử. |
| **CI** | Workflow này chạy tương tác hay tự động? | CI nên build/test có timeout và cleanup, thường không giữ Watch chạy liên tục. |

Một cấu hình tốt không phải cấu hình có **càng nhiều pattern ignore càng tốt**. Nó là cấu hình mô tả đúng **file nào là source, file nào là artifact, file nào là secret, thay đổi nào cần sync và thay đổi nào cần rebuild**.

## 14. Bài thực hành và câu hỏi tự kiểm tra

**Bài 1 — Ba lớp ignore.** Giải thích khác nhau giữa `develop.watch.ignore`, `.dockerignore` và `.gitignore`. Nếu chỉ thêm `node_modules` vào `.gitignore`, Compose Watch có tự bỏ qua mọi thay đổi trong thư mục đó không?

**Bài 2 — Cơ sở của ignore.** Với `path: ./api` và `ignore: [node_modules/, dist/]`, những đường dẫn nào được loại trừ? Nếu chuyển path thành `./api/src`, ý nghĩa của pattern thay đổi ra sao?

**Bài 3 — Source được sync.** Trong lab, sửa `"Phiên bản A"` thành `"Phiên bản B"` và giữ Watch chạy. Bạn mong đợi hành động nào? Những lệnh nào giúp chứng minh file đã đến container **và** Node đã chạy bản mới?

**Bài 4 — File sinh bị bỏ qua.** Tạo `api/dist/generated.txt` và `api/coverage/summary.txt` với nội dung giả. Vì sao hai file không nên làm API restart? Nếu ứng dụng thật chạy trực tiếp từ `dist`, bạn phải thiết kế lại action như thế nào?

**Bài 5 — Dependencies theo hệ điều hành.** Một developer dùng macOS có `api/node_modules` chứa native binary. Vì sao sync cả thư mục sang Linux container có thể lỗi? Cách sử dụng manifest/lockfile và build image giúp tránh điều này ra sao?

**Bài 6 — Secret mẫu.** Một bạn lưu API token thật ở `api/.env.local` và tin rằng rule ignore đã bảo vệ tuyệt đối. Những con đường nào khác vẫn có thể làm lộ token? Bạn nên đặt/cấp secret như thế nào?

**Bài 7 — Thay manifest.** Vì sao thay `package.json` thường nên dùng `action: rebuild` chứ không chỉ `sync`? Lockfile cần được đưa vào nhóm ignore Git hay được kiểm soát phiên bản?

**Bài 8 — Khác biệt bind mount.** Nếu khai báo thêm `./api:/app` trong `volumes`, liệu `develop.watch.ignore` có ngăn container nhìn thấy `api/.env` thông qua bind mount không? Vì sao nên tránh chồng hai cơ chế lên cùng target?

**Bài 9 — Container permission.** Watch báo permission denied khi sync `server.js` vào `/app`. Kiểm tra ai đang chạy trong container, quyền của target và Dockerfile như thế nào? Vì sao không nên dùng `privileged` để chữa nhanh?

**Bài 10 — Chẩn đoán file cũ.** Watch log có vẻ không còn sync một thư mục bị ignore, nhưng file đó vẫn có trong container. Hãy nêu các khả năng về file đã nằm trong image, được sync trước đó hoặc do ứng dụng sinh ra.

**Bài 11 — Dữ liệu Redis.** Ghi key vào Redis, sửa `server.js`, sau đó `down`/`up -d`. Vì sao key vẫn có thể còn trên named volume? Điều gì xảy ra nếu vô tình dùng `down --volumes`?

**Bài 12 — Chọn phạm vi Watch.** Một monorepo có frontend, backend, tài liệu, các cache khổng lồ và secrets. Bạn sẽ tổ chức `path`, `ignore`, `action` theo từng service như thế nào để tránh build lại tất cả khi chỉ sửa tài liệu?

**Bài 13 — Quy trình CI.** Vì sao CI thường nên dùng `up --build -d` và integration test có timeout thay vì giữ `docker compose watch` liên tục? Cần bảo vệ project name, secrets, log và cleanup ra sao?

**Bài 14 — Khả năng CLI.** Nếu Compose CLI nhận `sync` nhưng không nhận `sync+restart`, hãy đề xuất workflow thay thế bảo đảm Node nạp mã mới. Bạn cần kiểm tra những khả năng nào trước khi tự động hóa?

### Dọn lab an toàn

Dừng lệnh `docker compose watch` trong terminal theo dõi bằng Ctrl+C, sau đó tại đúng thư mục `compose-watch-lab`:

```bash
docker compose down
```

Lệnh `down` mặc định xóa container/network thuộc project nhưng **giữ named volume `redis_data`**. Các file source và file giả thử ignore trên host không bị xóa bởi Compose; quản lý chúng theo quy trình Git/filesystem thông thường. **Chỉ xóa volume khi chắc chắn không cần dữ liệu**, không dùng `down --volumes` làm biện pháp xử lý watcher.

## 15. Ghi nhớ

- **`develop.watch.ignore` là bộ lọc file cho từng rule Compose Watch**, tương đối với `path` của rule đó; nó không tự thay `.gitignore` hay `.dockerignore`.
- **Loại trừ dependencies, output, cache, log và secrets** khỏi sync không cần thiết: `node_modules/`, `dist/`, `coverage/`, `tmp/`, `.env*` và file khóa nhạy cảm. Kiểm tra phạm vi glob và rule trùng lặp.
- **Chọn action theo loại thay đổi:** file source có thể `sync`/`sync+restart`; Dockerfile hoặc manifest dependency thường cần `rebuild`. Ignore generated artifact chỉ khi app không cần nó làm runtime input.
- **Watch ignore không phải cơ chế bảo mật hoàn chỉnh.** Cần Git ignore, build ignore, quyền truy cập, secret store và tránh mount/log dữ liệu nhạy cảm.
- **Watch dành cho vòng lặp phát triển; CI và dữ liệu bền vững có nhu cầu khác.** Dùng healthcheck, network, named volume, timeout và cleanup đúng phạm vi, không sync database file hay xóa volume để sửa lỗi Watch.
