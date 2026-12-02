# Phân biệt chế độ phát triển có gắn mã nguồn với image triển khai

## 1. Cùng một ứng dụng, hai cách đưa mã vào container

Khi container hóa ứng dụng, một câu hỏi nền tảng là: **container nhận mã nguồn từ đâu?** Trong quá trình phát triển, lập trình viên thường muốn sửa file ở IDE và thấy ứng dụng cập nhật ngay, không phải build lại image sau mỗi thay đổi. Khi triển khai, hệ thống lại cần một artifact được xây dựng, kiểm thử, version hóa và phát hành theo quy trình; source code trên máy người triển khai **không nên vô tình thay đổi hành vi của ứng dụng đang chạy**.

Hai mô hình thường gặp:

- **Chế độ phát triển có gắn mã nguồn (development bind mount):** Mã nằm trên filesystem của máy phát triển, được gắn vào container tại runtime qua **bind mount**. Ứng dụng hoặc công cụ watcher/hot reload có thể đọc thay đổi từ host. Image thường đóng vai trò môi trường runtime + công cụ phát triển.
- **Image triển khai (deployment image):** Mã ứng dụng/artifact đã được đưa **vào image trong giai đoạn build** bằng `COPY`/`ADD` hoặc lấy từ một build stage. Container được tạo từ image cụ thể; sửa source ngoài host **không tự sửa** filesystem image. Để thay version mã, cần build/publish image mới và thay container theo quy trình triển khai.

Sự khác biệt không phải “dev dùng Docker còn production không dùng Docker”; **cả hai đều chạy Docker**. Khác biệt nằm ở **nguồn cung cấp mã**, **thời điểm thay đổi có hiệu lực**, **khả năng tái lập** và **mức ràng buộc vào máy chủ**.

```mermaid
flowchart LR
    subgraph Dev["Phát triển: bind source"]
        HostCode["Host filesystem\nsrc/server.js"] -->|bind mount tại runtime| DevContainer["Dev container\nnode --watch"]
        DevContainer --> App1["Ứng dụng dev"]
    end
    subgraph Deploy["Triển khai: mã được đóng gói"]
        Source["Source + Dockerfile"] -->|docker build| Image["Image có mã\nvà runtime"]
        Image -->|push/pull hoặc local run| DeployContainer["Deploy container\nnode src/server.js"]
        DeployContainer --> App2["Ứng dụng deploy"]
    end
```

Trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, chủ đề này kết nối Docker Engine, Dockerfile, BuildKit, image layers, volumes, networking và Compose. Hiểu đúng sẽ giúp bạn tối ưu vòng lặp phát triển, tránh deploy phụ thuộc vào source directory trên host, kiểm soát artifact/image provenance và chẩn đoán lỗi khi một mount vô tình che khuất mã đã build.

### 1.1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Giải thích sự khác biệt giữa **bind-mount source at runtime** và **COPY source into image at build time**.
2. Biết khi nào source thay đổi có hiệu lực ngay, khi nào cần reload/restart hoặc rebuild/recreate.
3. Phân biệt **hot reload**, **file sync**, **image rebuild**, **container restart** và **container recreate**.
4. Viết Dockerfile để tạo một image triển khai chứa ứng dụng và Compose file cho development có bind mount.
5. Tự chạy lab cùng một HTTP service trong hai chế độ, chứng minh bằng HTTP response, `docker inspect` và build logs.
6. Tránh bind mount vô tình che `node_modules`, compiled output hay cấu hình có sẵn trong image.
7. Xử lý các lỗi permissions, đồng bộ file, file watcher, build cache, project path và remote Docker Engine.
8. Thiết kế workflow phát triển–CI–deployment tách bạch, có kiểm soát secrets, dữ liệu bền vững, image tags/digests và rollback.

> **Phạm vi:** Ví dụ dùng Docker Engine với Linux containers, Docker Compose v2, Node.js 22 để có file watcher built-in và shell POSIX. Node.js chỉ đóng vai trò ví dụ dễ chạy; nguyên tắc tương tự cho Java/Spring Boot, Go, Python, .NET hoặc frontend bundlers. Không thực thi lệnh Docker trên host khi soạn bài; các bước dưới đây dành cho môi trường lab được phép.

## 2. So sánh hai mô hình bằng các thuộc tính vận hành

| Thuộc tính | Development: gắn mã nguồn | Deployment: chạy image đã đóng gói |
| --- | --- | --- |
| Nguồn mã ứng dụng ở runtime | File/directory **trên host** qua bind mount | File/compiled artifact **bên trong image** |
| Thời điểm đưa mã vào container | Lúc tạo container, qua `volumes`/`mounts` | Lúc `docker build` hoặc BuildKit build |
| Sửa file trên máy phát triển | Container thường nhìn thấy file mới; app cần reload để nhận | Không ảnh hưởng code trong image đã build |
| Cần build lại sau mỗi edit? | Thường **không**, nếu chỉ sửa file được bind và watcher hỗ trợ | **Có** để tạo release artifact mới |
| Khả năng tái lập | Phụ thuộc trạng thái source trên host, watcher và runtime | Cao hơn khi image digest, config, architecture và dependencies được cố định |
| Chia sẻ qua registry | Không thể push bind mount như một phần image | Image có thể tag/push/pull qua registry |
| Điểm nhạy bảo mật | Host file access, source/secrets exposure qua mount, dev tools | Artifact provenance, vulnerability scanning, runtime privileges |
| Mức phụ thuộc host filesystem | Cao: đường dẫn, permissions, tốc độ file sharing | Thường thấp với **mã ứng dụng**; volumes vẫn dùng cho dữ liệu |
| Runtime command | Watch/reload/dev server, debugger theo nhu cầu | Foreground server hoặc compiled binary ổn định |
| Debug | Mã từ IDE gắn trực tiếp; loop thay đổi nhanh | Bám vào image build, log/trace/metrics; thay code qua release mới |
| Phù hợp | Máy cá nhân, devcontainer, một số integration test | CI release, staging, production, môi trường yêu cầu kiểm soát artifacts |

**Không phải mọi môi trường production đều bất biến tuyệt đối.** Container triển khai vẫn có thể dùng volumes cho dữ liệu, certificates, logs, config hoặc cache; biến môi trường/secrets cũng thay đổi theo deployment. Điểm cốt lõi ở đây là **mã ứng dụng được phát hành như một phần của image**, không phụ thuộc một thư mục source có thể thay tùy ý trên host.

### 2.1. Một thay đổi source đi theo đường nào?

**Với bind mount:**

```text
Sửa src/server.js trên host
  -> Docker bind mount làm nội dung mới xuất hiện tại /app/src/server.js
  -> file watcher phát hiện thay đổi (nếu có)
  -> watcher restart/reload process/module
  -> request mới có thể trả phiên bản mã mới
```

**Với deployment image:**

```text
Sửa src/server.js trong repository
  -> docker build / CI build lại artifact
  -> build mới có image ID/digest tương ứng
  -> push/pull hoặc chọn image mới
  -> recreate/rollout container từ image mới
  -> request tới instance mới chạy mã mới
```

Điều thường bị nhầm: **file bên trong bind mount thay đổi** chưa chắc application code đã được nạp lại. Một process Node/Python/Java có thể giữ mã cũ trong memory cho tới khi watcher reload, JVM hỗ trợ hotswap hoặc process được restart. `docker compose restart` cũng **không build image mới**, nhưng khi source được bind, restart có thể khiến process đọc lại file mới.

### 2.2. Bind mount không phải một image layer

Một mount hoạt động trong **filesystem view của container đang chạy**. Nó không thay image trên đĩa và không tạo ra một layer image mới. Nếu chạy:

```bash
docker image inspect myapp:dev
docker inspect --format '{{json .Mounts}}' TEN_CONTAINER_ID
```

thì `docker image inspect` mô tả image metadata, còn `.Mounts` thuộc container instance. Mã file host qua bind mount không tự được gửi lên registry khi `docker push myapp:dev`.

Ngược lại, `COPY src/ /app/src/` trong Dockerfile đưa content vào build output. `docker image history` có thể giúp quan sát các build steps, nhưng để kiểm chứng mã thực tế nên đối chiếu build inputs, image digest/SBOM/provenance và chạy smoke test, không suy chỉ từ chuỗi history.

### 2.3. “Không bind source” không có nghĩa “không mount gì cả”

Một deployment image có thể vẫn cần:

- Named volume tại `/var/lib/app` cho database, uploads hoặc state.
- File secrets tại `/run/secrets` từ secret manager/Compose secrets.
- Bind mount **chỉ đọc** cho một file cấu hình được quản trị nếu kiến trúc yêu cầu.
- Tmpfs tại `/tmp` cho file tạm.
- Network ports, env vars, logging, resource limits và healthchecks.

Đừng gộp “source code” với “dữ liệu cần lưu”. **Không bake database data, private keys hoặc file upload người dùng vào image chỉ vì image triển khai cần độc lập source.**

## 3. Development bind mount: file được nhìn thấy thế nào?

### 3.1. Bind thư mục source bằng Docker CLI

Ví dụ container chạy Node.js, source trên máy phát triển ở `./src` và được mount vào `/app/src`:

```bash
# Chỉ minh họa cú pháp; phải có ./src/server.js để chạy được.
docker run --rm \
  --name dev-sample \
  --mount type=bind,src="$PWD/src",dst=/app/src,readonly \
  -w /app \
  -p 127.0.0.1:18086:8080 \
  node:22-alpine \
  node --watch src/server.js
```

Ý nghĩa:

- `--mount type=bind`: yêu cầu Docker gắn filesystem path của **Docker host**.
- `src="$PWD/src"`: source directory trên host trong shell POSIX.
- `dst=/app/src`: path mà process **bên trong container** đọc.
- `readonly`: process trong container không thể ghi ngược qua mount; người dùng host vẫn sửa file từ IDE được.
- `node --watch`: Node watcher được yêu cầu restart/reload process khi file được theo dõi thay đổi; khả năng bắt filesystem events phụ thuộc môi trường.
- `-p 127.0.0.1:18086:8080`: publish từ host IPv4 loopback tới container port 8080, **không liên quan trực tiếp tới source mount**.

Đây là **mẫu lệnh minh họa**, lab hoàn chỉnh dùng Compose ở các mục sau. Trên PowerShell/Windows, cách viết đường dẫn host khác và Docker Desktop có cơ chế chia sẻ folder/VM riêng. Với Docker daemon **remote**, `src` phải giải quyết được trên daemon host; không tự gửi source laptop sang server remote như `docker build` gửi build context.

### 3.2. Host và container nhìn cùng một cây file, nhưng quyền khác nhau

Từ host:

```text
project/
  src/
    server.js
```

Từ container có mount `./src:/app/src`:

```text
/app/
  src/
    server.js
```

Đọc nội dung file qua bind mount có thể gần như tức thì, nhưng thay đổi trên Docker Desktop qua file sharing/VM có thể có độ trễ hoặc cơ chế filesystem events khác native Linux. Một watcher không bắt thay đổi **không có nghĩa Docker đã copy mã vào image**; cần kiểm tra mount, process watcher và file contents.

**Quyền thực thi:** Container user khác user trên host. Bind mount có thể bị `Permission denied` hoặc làm file do container tạo bị root-owned trên host. Trong development nên cân nhắc UID/GID mapping, container user không phải root và quyền filesystem phù hợp. Tránh giải pháp `chmod -R 777`, `privileged` hoặc mount cả thư mục cá nhân để “sửa nhanh”.

### 3.3. Bind source có thể che khuất file đã COPY sẵn trong image

Nếu Dockerfile đã có:

```dockerfile
WORKDIR /app
COPY src/ ./src/
```

nhưng bạn khởi chạy container với:

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - "./src:/app/src"
```

thì trong container **nội dung từ host `./src` che đường dẫn `/app/src` có sẵn trong image**. Không có phép merge “image source + host source” tự động.

Hệ quả:

- Image build đã có `/app/src/server.js` bản A, host `./src/server.js` bản B → process nhìn bản B khi mount có hiệu lực.
- Host source thiếu file được image COPY → process có thể lỗi `MODULE_NOT_FOUND`/`FileNotFoundError`.
- Mount nhầm thư mục project con vào path runtime → app đang chạy mã không giống artifact đã test.
- Dùng `docker image inspect` để “kiểm tra mã đang chạy” có thể gây nhầm nếu runtime có bind mount source.

Khi debugging, luôn kiểm tra **đường dẫn mà process thực sự đọc**, `docker inspect .Mounts` và lệnh chạy hiện tại.

### 3.4. Vì sao mount nguyên repository thường gây lỗi `node_modules`?

Một ứng dụng Node.js có `node_modules` được cài **bên trong image**:

```dockerfile
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
```

Nếu Compose bind **toàn bộ source root**:

```yaml
services:
  app:
    build: .
    volumes:
      - ".:/app"
```

thì mount `.:/app` **che cả `/app/node_modules`** vốn đã cài trong image. Nếu host không có `node_modules`, ứng dụng lỗi thiếu module. Nếu host có modules từ macOS/Windows, native binaries có thể không tương thích Linux container.

Các chiến lược đúng tùy stack:

1. **Chỉ mount thư mục cần sửa**, ví dụ `./src:/app/src:ro`, để `/app/node_modules` của image không bị che.
2. Nếu bắt buộc mount root, quản lý `node_modules` bằng một named/anonymous volume riêng tại `/app/node_modules` và **cài dependencies trong đúng môi trường container**. Cẩn thận chuyện volume cũ giữ dependency stale khi lockfile đổi.
3. Với công cụ hỗ trợ, dùng Compose `develop.watch` để sync riêng source files và rebuild khi lockfile/Dockerfile đổi; tránh bind rộng trong trường hợp không cần.
4. Thiết kế Dockerfile dev riêng nếu cần compiler/debugger/hot-reload stack khác release.

Không nên dùng `npm install` không kiểm soát trên host rồi copy node_modules đó sang Linux deployment image. Ưu tiên lockfile và install bước build phù hợp với OS/CPU architecture.

### 3.5. Named volume dành cho state, không thay thế image phát hành

Với dev local, một named volume có thể giữ dữ liệu của database khi container recreate, trong khi source vẫn bind từ host. Với deployment, named volume vẫn có thể được dùng **như trước**. Hai cơ chế độc lập:

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - "./src:/app/src:ro"   # Development source
      - "app-data:/var/lib/app" # Persistent state

volumes:
  app-data:
```

Ví dụ này chỉ minh họa mounts, không phải production service chạy được nguyên văn. Đừng vô ý xóa `app-data` bằng `docker compose down -v` khi chỉ muốn cập nhật source/image.

## 4. Image triển khai: đóng gói artifact trước khi chạy

### 4.1. Image là kết quả build, không phải source folder được gắn vào runtime

Dockerfile có thể đóng gói source:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY src/ ./src/
EXPOSE 8080
CMD ["node", "src/server.js"]
```

Khi thực hiện:

```bash
docker build -t local/hello-web:1.0 .
```

Docker/BuildKit đọc **build context** theo `.dockerignore`, thực hiện `COPY` để tạo image. Container từ image ấy chạy mã đã được đưa vào image tại thời điểm build. Sau khi build, việc sửa `./src/server.js` **trên host** không làm `local/hello-web:1.0` tự thay đổi.

Để dùng code mới: build lại image, gắn tag/digest phù hợp, áp dụng deploy/recreate theo pipeline. Lưu ý tag như `:1.0` có thể bị ghi đè và là tên mutable; **image digest** giúp chỉ đến nội dung cụ thể hơn.

Một image tham chiếu bằng registry digest có dạng `registry.example.com/team/app@sha256:REPLACE_WITH_REAL_DIGEST` (chỉ là placeholder). Registry manifest/index digest dùng để pin nội dung được phân phối; giá trị `docker image inspect .Id` là image ID/config digest cục bộ và không nên mặc định bằng manifest digest (đặc biệt với multi-platform images). Khi phát hành phải lấy digest thật từ build/push/registry output, không tự suy từ tên tag.

### 4.2. Workflow release điển hình

```mermaid
flowchart LR
    Git["Source commit + lockfile"] --> CI["Build & test\nDockerfile / BuildKit"]
    CI --> Image["Versioned image\nmanifest / digest"]
    Image --> Registry["Container registry"]
    Registry --> Deploy["Deploy by digest\nhoặc tag có governance"]
    Deploy --> Runtime["Container chạy\nimmutable app artifact"]
    Runtime --> Observe["Smoke test,\nlogs, metrics"]
```

Các bước nên có:

- Build từ source commit được chỉ định và dependency versions được khóa.
- Kiểm thử đơn vị/tích hợp, kiểm tra container startup, port/healthcheck.
- Quản trị base image updates, scan vulnerabilities, SBOM và provenance/signed artifacts khi tổ chức yêu cầu.
- Tag theo release/commit và lưu manifest digest của image thực sự được triển khai.
- Không mount thư mục source của developer vào deployment container.
- Quản trị secrets/config/runtime resources ở deployment environment.
- Xác minh rollout và có khả năng rollback về một image digest đã biết.

**Không đánh đồng `docker commit` container dev thành quy trình đóng gói chuẩn.** Một container đã chạy với bind mount không tự đưa nội dung mount vào image commit; việc snapshot tùy biến cũng làm mất tính tái lập source/Dockerfile. Release nên đi qua build pipeline.

### 4.3. `COPY` và BuildKit cache

Khi Dockerfile viết:

```dockerfile
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
```

BuildKit có thể tận dụng cache của bước cài dependency nếu lockfile không thay, trong khi code changes chỉ invalidates layer `COPY src` và các bước sau. Đặt thứ tự `COPY` đúng giúp build lại nhanh hơn.

Ngược lại, bind mount source ở runtime **không tạo build cache layer** mỗi lần edit. Đây là hai cơ chế tối ưu khác nhau:

- **Dev loop:** tránh build lại khi sửa file.
- **Release build:** dùng cache để build image mới nhanh hơn nhưng vẫn ra artifact có mã đã thay đổi.

### 4.4. Build context và `.dockerignore` là ranh giới bảo mật

`docker build .` có thể gửi context gồm nhiều file lên builder. Không để credentials, private keys, cache nặng, local `node_modules`, Git history không cần thiết hoặc dữ liệu người dùng vô tình đi vào build context/image.

Ví dụ `.dockerignore`:

```dockerignore
.git
.env
.env.*
node_modules
coverage
dist
tmp
*.pem
*.key
```

Đây là danh sách minh họa; cần cân nhắc `dist` nếu build process thực sự dùng artifact precompiled từ host. Đừng vì muốn build nhanh mà loại bỏ file cần build. Với secrets trong build, dùng BuildKit secret mounts theo workflow được phê duyệt thay vì `ARG`/`ENV`/`COPY` chứa credentials.

### 4.5. Không mang dev server và debug tooling sang release nếu không cần

Trong development, watcher, debugger, test runner, source maps và live reload có thể rất hữu ích. Image triển khai nên:

- Chạy **production command**, không bật `--watch`/hot reload không cần thiết.
- Chỉ chứa runtime và dependencies cần thiết; multi-stage build phù hợp với app có bước compile.
- Chạy process chính ở foreground và xử lý signals/graceful shutdown.
- Sử dụng non-root user, giới hạn capabilities, mount filesystem read-only khi khả thi.
- Không công bố debug port hoặc mount Docker socket.
- Tách secrets khỏi image, không đóng gói `.env` với token thật.
- Có healthcheck/metrics/logging thích hợp và được kiểm thử ở tài nguyên giới hạn.

Image deploy **không phải luôn nhỏ nhất có thể bằng mọi giá**: cần cân bằng bảo mật, khả năng debug vận hành, tương thích runtime và hiệu năng. Mục tiêu là image được kiểm soát, tái lập, không phụ thuộc máy phát triển.

## 5. Lab chuẩn bị: cùng một ứng dụng HTTP cho cả hai chế độ

Để so sánh công bằng, sử dụng **cùng một file source** với hai cấu hình runtime. Không cần cài NPM packages, database, extension native hay compiler. Mục tiêu là nhìn rõ **nguồn mã đang chạy**, không phải hiệu năng Node.js.

### 5.1. Điều kiện và cấu trúc thư mục

Điều kiện lab:

- Docker Engine được phép sử dụng, Linux containers, Compose v2 (`docker compose`).
- Có thể pull `node:22-alpine` hoặc image đã được tổ chức cho phép.
- Host ports `18086` và `18087` chưa có service khác dùng; nếu đã chiếm, đổi thành port lab trống.
- Dùng một thư mục lab **mới**, không phải repository production hay nơi chứa secrets.
- Có `curl` hoặc HTTP client tương đương trên Docker host/desktop host được hỗ trợ.
- Không chạy trên production host. Docker daemon từ xa có semantics của host paths/localhost khác Docker Desktop/local Engine.

```text
source-vs-image-lab/
├── src/
│   └── server.js
├── Dockerfile
├── .dockerignore
├── compose.dev.yaml
└── compose.deploy.yaml
```

Trên shell POSIX, nếu thư mục chưa tồn tại:

```bash
mkdir -p source-vs-image-lab/src
cd source-vs-image-lab
```

Tạo năm file theo nội dung dưới đây. Nếu thư mục đã chứa dữ liệu, chọn tên khác thay vì ghi đè. Các đoạn code là **mẫu để người học tự tạo trên host lab**, không phải nội dung đã được worker chạy.

### 5.2. File `src/server.js`

```javascript
"use strict";

const http = require("node:http");

const CODE_VERSION = "code-v1";
const APP_MODE = process.env.APP_MODE || "unspecified";
const PORT = Number(process.env.PORT || "8080");

const server = http.createServer((req, res) => {
  const path = req.url || "/";
  const status = path === "/" || path === "/health" ? 200 : 404;
  const body =
    path === "/health"
      ? { status: "ok" }
      : path === "/"
        ? { codeVersion: CODE_VERSION, mode: APP_MODE }
        : { error: "not found" };

  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
  });
  res.end(JSON.stringify(body) + "\n");

  console.log(
    JSON.stringify({
      event: "request",
      path,
      status,
      codeVersion: CODE_VERSION,
      mode: APP_MODE,
    }),
  );
});

server.listen(PORT, "0.0.0.0", () => {
  console.log(
    JSON.stringify({
      event: "listening",
      port: PORT,
      codeVersion: CODE_VERSION,
      mode: APP_MODE,
    }),
  );
});

process.on("SIGTERM", () => {
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(1), 5000).unref();
});
```

Ứng dụng:

- `GET /` trả JSON gồm `codeVersion` và `mode`.
- `GET /health` trả `{"status":"ok"}` cho healthcheck.
- Mọi request ghi một dòng log JSON lên stdout, không có credentials.
- `CODE_VERSION` **nằm trong mã nguồn**, chủ ý dùng để thử thay đổi file từ `"code-v1"` sang `"code-v2"`.
- `APP_MODE` được **đọc từ môi trường runtime**, dùng để phân biệt dev/deploy mà không thay source.
- Listener `0.0.0.0:8080` nằm **trong container**; Compose sẽ publish riêng host ports.
- Handler không đọc request body, không lưu file, không gọi dịch vụ bên ngoài và không có authentication. Vì vậy lab chỉ publish loopback, không dùng như API production.

### 5.3. File `Dockerfile` cho image triển khai

```dockerfile
FROM node:22-alpine

WORKDIR /app

# Sao chép source vào image; container deploy không cần bind source.
COPY --chown=node:node src/ ./src/

ENV NODE_ENV=production
USER node

EXPOSE 8080
CMD ["node", "src/server.js"]
```

Với app không có dependency từ NPM, image chỉ cần runtime Node và source. Các app thật cần dùng lockfile, `npm ci` và multi-stage build khi có bước transpile/compile; đây sẽ được thảo luận ở phần sau.

Ý nghĩa từng lệnh:

- `FROM`: base image chứa Node runtime; trong CI release cần pin/tracking base digest và cập nhật bảo mật theo policy.
- `WORKDIR`: đặt working directory trong image.
- `COPY --chown=node:node`: đưa mã vào image **ngay khi build**, gán owner phù hợp cho user Node; không gắn live source.
- `ENV NODE_ENV=production`: default runtime config của image; Compose có thể override biến runtime không nhạy cảm.
- `USER node`: process không chạy root.
- `EXPOSE 8080`: metadata mô tả container port; không tự publish host port.
- `CMD`: chạy production mode bình thường, **không có `--watch`**.

### 5.4. File `.dockerignore`

```dockerignore
.git
.env
.env.*
node_modules
coverage
test-results
.vscode
.idea
*.pem
*.key
```

File này giúp tránh gửi dữ liệu cục bộ không cần thiết vào build context. Nó **không** tự áp dụng quy tắc ignore cho bind mount runtime; nếu trong dev bạn bind cả root repository, những file host bị .dockerignore loại khỏi build vẫn có thể hiện diện trong container qua mount.

Đừng đặt thông tin bí mật trực tiếp vào Dockerfile `ARG`/`ENV`/`COPY`. Với build cần truy cập private registry/dependencies, dùng BuildKit secrets và cơ chế xác thực được cấp phép. Image deploy phải được scan/test trước khi publish.

### 5.5. Hai biến quan sát để chứng minh khác biệt

Bài lab cố tình dùng hai tín hiệu độc lập:

| Tín hiệu | Nguồn | Mong đợi |
| --- | --- | --- |
| `codeVersion` | Hằng `CODE_VERSION` **trong file source** | Dev đổi khi watcher nạp lại; deploy không đổi tới khi build image mới |
| `mode` | Biến `APP_MODE` **trong Compose environment** | Dev trả `development`, deploy trả `production` |

Như vậy, nếu chỉ khác `mode` nhưng `codeVersion` giống nhau, đó là thay đổi cấu hình môi trường chứ **chưa phải chứng cứ source code khác**. Nếu đổi `codeVersion` ở host, đối chiếu hai URLs sẽ cho biết code được lấy từ bind mount hay image.

## 6. Compose cho development: gắn source và bật watcher

### 6.1. File `compose.dev.yaml`

```yaml
name: source-bind-dev-lab

services:
  app:
    image: node:22-alpine
    user: node
    working_dir: /app
    command: ["node", "--watch", "src/server.js"]
    init: true

    environment:
      APP_MODE: "development"
      PORT: "8080"

    ports:
      - "127.0.0.1:18086:8080"

    volumes:
      - type: bind
        source: ./src
        target: /app/src
        read_only: true
        bind:
          create_host_path: false
```

Đọc từng trường:

1. `image: node:22-alpine` chỉ là môi trường **runtime phát triển**; **không có bước `COPY src`** trong Compose dev này.
2. `working_dir: /app` là directory khi process bắt đầu.
3. `command: ["node", "--watch", "src/server.js"]` yêu cầu Node watcher để restart process khi nguồn file liên quan thay đổi.
4. `user: node` giảm rủi ro process trong container có quyền root. Code chỉ cần đọc nên dùng `read_only: true` cho bind mount.
5. `volumes[].source: ./src` là thư mục source từ host; `target: /app/src` là nơi app trong container đọc.
6. `ports` bind IPv4 loopback trên Docker host; từ container khác cùng network cần dùng service name + **container port**.
7. `init: true` hỗ trợ signal forwarding và reaping process, nhất là khi watch mode có child process.
8. `APP_MODE` khác deployment là cấu hình process; **không xác định nguồn source**.

Cấu hình này là chế độ dev. Đừng đổi image deployment thành `node:22-alpine` + bind source trên production chỉ để tránh build image.

### 6.2. Kiểm tra rồi chạy service development

```bash
docker compose -f compose.dev.yaml config

docker compose -f compose.dev.yaml up -d

docker compose -f compose.dev.yaml ps
docker compose -f compose.dev.yaml logs --tail=30 app
```

Kết quả mong đợi: process Node chạy với `--watch` và in log `listening`. Khi được phép pull image lần đầu, thời gian start có thể dài hơn.

Kiểm tra trên Docker host tương ứng:

```bash
curl --fail --silent --show-error http://127.0.0.1:18086/
```

Kết quả JSON dự kiến:

```json
{"codeVersion":"code-v1","mode":"development"}
```

**Quan trọng:** Với remote Docker Engine, bind source cần tồn tại trên **daemon host**. Khi dùng Docker Desktop, thư mục được chia sẻ qua cơ chế host–VM riêng; filesystem notifications có thể khác Linux host trực tiếp. Nếu `node --watch` không nhận thay đổi, kiểm tra file mount và watcher trước khi kết luận source được copy vào image.

### 6.3. Inspect chứng minh có bind mount mã nguồn

Lấy ID:

```bash
docker compose -f compose.dev.yaml ps -q app
```

Dùng ID đó với:

```bash
docker inspect --format '{{json .Mounts}}' TEN_DEV_CONTAINER_ID

docker inspect --format \
  'image={{.Image}} cmd={{json .Config.Cmd}}' \
  TEN_DEV_CONTAINER_ID
```

Trong `.Mounts`, mong đợi có mount với:

- `Type: bind`.
- `Source` trỏ thư mục `src` trên Docker host (path có thể được nền tảng ánh xạ).
- `Destination: /app/src`.
- `RW: false` vì khai báo `read_only: true`.

`.Config.Cmd` cần thể hiện `node --watch src/server.js`. Kiểm tra **source mount** là bằng chứng quan trọng nhất rằng dev process nhìn mã từ host, không phải code được copy trong image dev.

### 6.4. Sửa source khi dev service đang chạy

Trong IDE trên host, mở `src/server.js` và sửa **chính xác**:

```javascript
const CODE_VERSION = "code-v1";
```

thành:

```javascript
const CODE_VERSION = "code-v2";
```

Lưu file. Nếu watcher phát hiện thay đổi, Node sẽ restart process ứng dụng; log có thể chứa thông báo restart và dòng `listening` với `code-v2`.

```bash
docker compose -f compose.dev.yaml logs --follow --tail=15 app
```

Lệnh `logs --follow` là một luồng theo dõi; dùng `Ctrl+C` để thoát **chỉ lệnh log**, không dừng service. Trong terminal khác:

```bash
curl --fail --silent --show-error http://127.0.0.1:18086/
```

Nếu file watcher đã reload, output:

```json
{"codeVersion":"code-v2","mode":"development"}
```

**Nếu chưa đổi:** Chờ watcher, kiểm tra source file thật trong container và watcher output. Trên nền tảng không chuyển filesystem events đáng tin, có thể restart process/container dev có chủ đích:

```bash
docker compose -f compose.dev.yaml restart app
```

Sau restart, process đọc lại **file đang được bind** từ host, nên `codeVersion` có thể cập nhật mà không phải build image. Đây là fallback xác minh, **không chứng minh watcher tự hoạt động**. Hot reload của framework có thể có semantics khác `node --watch` (restart process, hot module replacement, class redefinition, v.v.).

### 6.5. Vì sao không dùng `docker compose up --build` cho mỗi edit?

Trong Compose dev này không có `build:`; image `node:22-alpine` chỉ chứa Node runtime. Nói “build lại app khi sửa source” không có ý nghĩa nếu code **không được COPY vào image ấy**. Docker build image Node official sẽ không tự cập nhật thư mục trên host.

Nếu cần cài dependency/tool mới, cập nhật base runtime hoặc thay Dockerfile dev, khi đó bước build phù hợp có thể cần thiết. Nhưng **chỉ sửa `src/server.js`** trong lab thì watcher/restart process là đủ.

## 7. Compose cho triển khai: chạy image chứa mã

### 7.1. File `compose.deploy.yaml`

```yaml
name: source-bind-deploy-lab

services:
  app:
    build:
      context: .
      dockerfile: Dockerfile

    # Trong lab build locally; release thật nên dùng tag bất biến/digest.
    image: local/source-bind-demo:1.0
    init: true

    environment:
      APP_MODE: "production"
      PORT: "8080"

    ports:
      - "127.0.0.1:18087:8080"

    # Code nằm trong image. Không mount ./src vào /app/src.
    read_only: true
    tmpfs:
      - /tmp

    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:8080/health').then(r => { if (!r.ok) process.exit(1); }).catch(() => process.exit(1));"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s
```

Đây là cấu hình **lab mô phỏng triển khai**, không phải cấu hình production hoàn chỉnh. Nó build image locally để người học thấy sự khác biệt. Trong CI/CD thật, production host thường **pull image đã build/test/publish** từ registry, thay vì tự build tùy ý tại lúc triển khai.

Các điểm then chốt:

- `build.context: .` và `Dockerfile` làm Compose tạo image có `COPY src/`.
- `image: local/source-bind-demo:1.0` đặt tên/tag cho artifact local. Tag trong lab cố tình dùng lại để dễ thử; release thật cần chiến lược version/digest bất biến.
- **Không có `volumes` gắn `./src`**. Code đang chạy ở `/app/src/server.js` là bản trong image.
- `read_only: true` làm root filesystem của container read-only; `tmpfs: /tmp` dành cho file tạm nếu cần.
- Dockerfile `USER node` nên process chạy non-root.
- `command` mặc định từ Dockerfile là `node src/server.js`, **không bật watch mode**.
- `healthcheck` dùng Node có sẵn trong image để gọi HTTP cổng **nội bộ** 8080; nó không dùng host port 18087 và không thay performance test.

### 7.2. Build, chạy và kiểm tra image

Trước khi build, nếu đã hoàn thành mục 6.4 thì source host hiện có `code-v2`. Để minh họa mốc khác nhau rõ ràng, hãy **tạm đưa `CODE_VERSION` về `"code-v1"`** trước khi build image lần đầu. Lab sẽ sửa thành `code-v2` lần nữa ở mục 8.

```bash
docker compose -f compose.deploy.yaml config

docker compose -f compose.deploy.yaml up -d --build

docker compose -f compose.deploy.yaml ps

docker compose -f compose.deploy.yaml logs --tail=30 app
```

Ở lab này, Compose build image (thường dùng BuildKit) rồi tạo deploy container. Kiểm tra từ đúng Docker host:

```bash
curl --fail --silent --show-error http://127.0.0.1:18087/
```

Kỳ vọng sau khi source đã về `code-v1`:

```json
{"codeVersion":"code-v1","mode":"production"}
```

Đối chiếu với dev port 18086. Hai Compose projects có tên riêng và host ports riêng nên có thể chạy cùng lúc trên một Docker host nếu đủ resources.

### 7.3. Kiểm tra image ID, container ID và mount configuration

```bash
docker image inspect --format '{{.Id}}' \
  local/source-bind-demo:1.0

docker compose -f compose.deploy.yaml ps -q app
```

Với container ID thật:

```bash
docker inspect --format \
  'image={{.Image}} cmd={{json .Config.Cmd}}' \
  TEN_DEPLOY_CONTAINER_ID

docker inspect --format '{{json .Mounts}}' \
  TEN_DEPLOY_CONTAINER_ID
```

Trong deploy instance:

- `.Image` là ID image mà container được tạo từ đó.
- `.Config.Cmd` thường cho thấy `["node","src/server.js"]`, không có `--watch`.
- `.Mounts` **không có bind source** trỏ `./src` hoặc `/app/src`. Có thể có tmpfs mount hoặc mount khác tùy cấu hình.
- `docker image inspect` cho ID của image tag **tại thời điểm tra cứu**; nếu sau đó tag bị cập nhật, container cũ vẫn có thể tham chiếu ID cũ.

Đừng chỉ so tag `:1.0` vì tag là pointer có thể di chuyển; để xác minh release, lưu đúng image digest/id và deployment record.

### 7.4. Đừng chạy cả dev và deploy trên cùng một source tree mà quên state

Trong lab, dev source là live host file, deploy image được build từ source tại một thời điểm. Sau khi sửa host file để phục vụ dev, **deploy container không đổi** nếu chưa rebuild. Nhưng nếu bạn chạy `up -d --build` lại cho deploy, image có thể được build từ file mới và deployment thay đổi — đây chính là điều lab cần kiểm nghiệm.

Trong dự án thật, nên tách rõ dev source workspace và immutable build context trong CI (theo commit/tag), không để deployment vô tình lấy những file chưa commit từ laptop của một người. Sử dụng image digest để ghi nhận artifact được phê duyệt.

## 8. Thí nghiệm quyết định: thay source nhưng không thay deployment image

### 8.1. Đặt baseline đồng nhất

Để thử đúng một biến, trước hết xác nhận file `src/server.js` trên host đang có:

```javascript
const CODE_VERSION = "code-v1";
```

Sau đó chạy/cập nhật cả hai project theo hướng dẫn của mục 6 và mục 7, để chúng đều trả `code-v1`. Dùng `docker compose -f compose.dev.yaml restart app` nếu watcher đang có vấn đề.

```bash
curl --fail --silent --show-error http://127.0.0.1:18086/
curl --fail --silent --show-error http://127.0.0.1:18087/
```

Kỳ vọng baseline:

| Endpoint | `codeVersion` | `mode` |
| --- | --- | --- |
| Dev `127.0.0.1:18086` | `code-v1` | `development` |
| Deploy `127.0.0.1:18087` | `code-v1` | `production` |

Nếu không giống, kiểm tra file mã, image đã build, lệnh start, mount và Docker context. Không tiếp tục thí nghiệm nếu baseline chưa được xác định.

### 8.2. Chỉ sửa source trên host

Sửa `src/server.js` từ `code-v1` thành `code-v2` **một lần**, lưu file; **không chạy build, không recreate deploy container**.

Trong dev, watcher có thể restart process. Nếu watcher không nhận events, restart **chỉ dev container** để xác nhận bản source được mount:

```bash
docker compose -f compose.dev.yaml restart app
```

Quan sát:

```bash
curl --fail --silent --show-error http://127.0.0.1:18086/
curl --fail --silent --show-error http://127.0.0.1:18087/
```

Kỳ vọng:

| Endpoint | `codeVersion` sau khi host sửa file | Nguyên nhân |
| --- | --- | --- |
| Dev `127.0.0.1:18086` | **`code-v2`** | App đọc source được bind từ host |
| Deploy `127.0.0.1:18087` | **`code-v1`** | Container tiếp tục chạy code từ image build trước |

Đây là bằng chứng trực tiếp của sự khác biệt. Nếu deploy cũng đổi thành `code-v2` mà bạn **chưa** build/recreate, hãy kiểm tra xem deploy container có bind mount source ngoài ý muốn hoặc bạn đang gọi sai URL/project/host.

### 8.3. Restart deploy container: code có đổi không?

```bash
docker compose -f compose.deploy.yaml restart app

curl --fail --silent --show-error http://127.0.0.1:18087/
```

Kết quả vẫn nên là `code-v1`, vì `restart` chỉ chạy lại process từ **filesystem image cũ**; nó không nạp source host mới khi không có bind mount. Đây là điểm người học cần kiểm chứng: **restart không tương đương rebuild**.

### 8.4. Build lại image và thay deploy container

Khi muốn deploy `code-v2`:

```bash
docker compose -f compose.deploy.yaml \
  up -d --build --force-recreate

docker compose -f compose.deploy.yaml ps

curl --fail --silent --show-error http://127.0.0.1:18087/
```

Kỳ vọng:

```json
{"codeVersion":"code-v2","mode":"production"}
```

Các cờ trong lab:

- `--build`: thực hiện build image theo Compose configuration trước/up.
- `--force-recreate`: buộc thay container để chạy image/config mới.
- Trong môi trường thật, không nên dùng force-recreate vô căn cứ vì có thể gián đoạn request; triển khai cần rolling/canary/health gate/rollback phù hợp.
- Việc image tag `:1.0` trong lab được ghi đè **không phải** cách version hóa release được khuyến nghị.

### 8.5. Ma trận chứng cứ sau bốn thao tác

| Hành động | Dev source bind | Deploy image cũ |
| --- | --- | --- |
| Sửa file host nhưng không reload process | File trong container đổi; process **có thể** chưa nhận | Không đổi |
| Watcher phát hiện/restart dev process | Chạy mã host mới | Không đổi |
| `docker compose ... restart app` của deploy | Không liên quan | Chạy lại mã từ image **cũ** |
| Build image mới nhưng chưa replace deploy container | Không liên quan | Container **đang chạy** vẫn dùng image ID trước đó |
| Recreate deploy container từ image mới | Không liên quan | Chạy code mới được đóng gói |

Để kiểm tra chính xác, ghi **container ID và image ID trước/sau**. Việc tag mới trỏ image ID mới không làm container đã tạo tự chuyển sang image mới.

### 8.6. Dọn hai project lab đúng phạm vi

```bash
docker compose -f compose.dev.yaml down

docker compose -f compose.deploy.yaml down
```

Hai lệnh chỉ nhắm đến hai projects có `name:` riêng trong bài. **Không chạy `down -v` hoặc `docker system prune`**. Image local vẫn có thể tồn tại để bạn thử lại; việc xóa image cần kiểm tra nó không còn được container khác sử dụng.

Không xóa thư mục source thật của ứng dụng. Source `src/server.js` được sửa thành `code-v2` là kết quả học tập, không phải file generated cần xóa cưỡng bức.

## 9. Bind mount, hot reload, Compose Watch và rebuild khác nhau thế nào?

Những cụm từ “đồng bộ mã”, “hot reload”, “restart” và “build lại Docker” không đồng nghĩa. Chúng hoạt động tại **những tầng khác nhau**:

| Cơ chế | Kết quả thật sự | Có tạo image mới? |
| --- | --- | --- |
| Bind mount `./src:/app/src` | File trên host hiện diện tại runtime path trong container | Không |
| File watcher, HMR, `node --watch` | Process/module được nạp lại khi phát hiện file thay đổi | Không |
| Compose `develop.watch` với `sync` | Chuyển thay đổi từ host đến filesystem container có chọn lọc | Không nhất thiết |
| `docker build` / BuildKit | Xây image/layers từ build context và Dockerfile | Có |
| `docker compose restart` | Khởi động lại process trong **container hiện tại** | Không |
| `docker compose up --force-recreate` | Thay container object từ image/config đã chọn | Không tự đảm bảo image vừa build |

### 9.1. Hot reload là tính năng của runtime/framework

Bind mount **chỉ đưa file vào filesystem view của container**. Process phải có cơ chế đọc lại file, hoặc một watcher restart process. Một số workflow phổ biến:

| Stack | Công cụ dev | Hình thức image triển khai |
| --- | --- | --- |
| Node.js | `node --watch`, Vite HMR, nodemon | Node server/build `dist` đã test |
| Python | Uvicorn `--reload`, Flask reloader | Server ASGI/WSGI không bật reload |
| Java/Spring Boot | DevTools, IDE hotswap, watcher compiler | JAR/classes build bởi CI |
| Go | File watcher compile lại binary | Binary được build cho OS/arch đích |
| .NET | `dotnet watch` | Output từ `dotnet publish` trong runtime image |
| Frontend | Vite/Webpack dev server | Static bundle được build trước |

Không dùng dev server/watch mode như một biện pháp triển khai production mặc định: chúng thường có file watchers, quyền debug hoặc tài nguyên không cần thiết.

### 9.2. Compose Watch là một lựa chọn khác bind mount

Một số Docker Compose v2 có `develop.watch`, ví dụ **mẫu kiến trúc**:

```yaml
services:
  app:
    build: .
    command: ["node", "--watch", "src/server.js"]
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
        - action: rebuild
          path: ./Dockerfile
```

Khi Compose version có hỗ trợ, workflow có thể dùng:

```bash
docker compose up --watch
```

**Ví dụ không chạy độc lập nguyên văn** vì còn cần Dockerfile/source, quyền ghi vào `/app/src` và config đầy đủ. `sync` ghi vào filesystem container; không nên dùng đè lên `read_only: true` ở target chưa có chỗ ghi, hoặc kết hợp tùy tiện với bind mount cùng path.

Compose Watch có thể hỗ trợ sync/rebuild/sync+restart tùy phiên bản. Kiểm tra `docker compose version` và `docker compose watch --help` trước khi chọn tính năng. Cả bind mount và watch đều là **công cụ development**, không thay thế bước tạo image release.

### 9.3. Khi watcher không bắt thay đổi

1. Kiểm tra `docker inspect .Mounts`: có mount source đúng host path không?
2. Kiểm tra file không nhạy cảm `/app/src/server.js` trong container: nội dung đã thành `code-v2` chưa?
3. Đọc `docker compose -f compose.dev.yaml logs app`: watcher có log restart không?
4. Gọi đúng host port, tắt client/browser caching nếu đang nhìn nội dung cũ.
5. Restart **chỉ dev process/container** để xem file bind có được nạp lại không.
6. Nếu bind file thay đổi nhưng watcher không phát hiện, xem polling hoặc Compose Watch; cần cân nhắc CPU/VM file sharing.

Đừng nâng quyền Docker hoặc tắt security policy chỉ để fix file watcher.

### 9.4. Nếu source phải compile thì bind file không đủ

Với TypeScript/Java/.NET/Go, source có thể khác **compiled artifact** mà process thực thi. Nếu process chạy `dist/server.js` nhưng bạn chỉ bind `src/server.ts`, file `dist` không tự cập nhật. Cần compiler watcher tạo lại output trong dev. Image triển khai phải nhận **artifact đã compile và test**; không mong runtime production tự biến source thành binary.

## 10. Dependencies và ranh giới build-time so với runtime

### 10.1. Thay lockfile thường cần cài dependency, không chỉ hot reload

Một app Node.js thực tế có `package.json` và `package-lock.json`. Ví dụ **Dockerfile minh họa cho app có npm build script**, không phải Dockerfile của lab không-dependency:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY --from=build /app/dist ./dist
USER node
CMD ["node", "dist/server.js"]
```

Khi thay `src`, cần biên dịch lại output; khi thay lockfile cần cài dependencies mới. Nếu bind toàn bộ root repository vào `/app` có thể **che `/app/node_modules`** đã build, gây lỗi hoặc làm Node đọc host modules khác OS. Giải pháp: mount chỉ `src`, hoặc quản trị node_modules volume và install deps trong container; không dựa vào host-installed native modules.

### 10.2. Tách image dev target và runtime target

Một Dockerfile nhiều stage có thể thiết kế targets:

- `development`: toolchain, compiler, debugger, dependencies cho watch.
- `build`: biên dịch/test output.
- `runtime`: chỉ runtime và artifacts cần thiết, user non-root.

Compose dev dùng `build.target: development` và bind source, CI dùng `target: runtime` để tạo image phát hành. Mục tiêu không phải “mọi công ty cần hai Dockerfiles”, mà là **không ép production image chứa toàn bộ dev tooling nếu không cần**.

### 10.3. Cẩn thận khi merge Compose overrides

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

Compose có quy tắc merge cho mappings và sequences. Đừng giả định file thứ hai **xóa hoàn toàn** bind mounts/ports của file đầu. Ví dụ nguy hiểm: base file có `volumes: ["./src:/app/src"]`, deploy override chỉ đổi `image: release`, kết quả cuối cùng vẫn còn mount source.

**Bắt buộc kiểm tra** `docker compose config` sau merge, rồi `docker inspect .Mounts` trên container đã chạy. Lab dùng hai file độc lập để tránh nhầm merge rules.

### 10.4. BuildKit cache và image digest có mục đích riêng

BuildKit có thể reuse layer `RUN npm ci` khi lockfile không đổi, giảm thời gian build release. Nhưng build cache không phải application runtime cache, không làm source host tự chuyển vào deploy image và không chứng minh artifact mới chứa đúng code.

Nếu code deployment bất ngờ cũ, kiểm tra `COPY` path, `.dockerignore`, build context, target stage, tag/digest, build cache và container image ID. `--no-cache` chỉ là công cụ chẩn đoán trong trường hợp phù hợp, **không phải cách sửa thường trực** cho Dockerfile sai.

### 10.5. Artifact release phải gắn với revision

Hồ sơ release cần ít nhất:

| Nhóm | Bằng chứng |
| --- | --- |
| Source | Git commit/tag, build context, tình trạng source đã commit |
| Dependency | Lockfile version/hash, runtime package manager version |
| Dockerfile | Build target, base image digest và build args không nhạy cảm |
| Artifact | Image ID/manifest digest, registry path và platform |
| Kiểm thử | Unit/integration/container smoke tests |
| Governance | Scan/SBOM/provenance hoặc chữ ký nếu yêu cầu |
| Deploy | Image digest thật, config revision, rollout và rollback record |

Tag `:1.0` trong lab có thể bị ghi đè để tiện so sánh; production nên phát hành **version mới/digest mới**, không tái sử dụng tag làm mất bằng chứng.

## 11. Mã nguồn, cấu hình, secrets và state là bốn vòng đời riêng

| Loại | Dev phù hợp | Deploy phù hợp |
| --- | --- | --- |
| Source code | Bind/sync/watch | COPY/build artifact vào image |
| Compiled outputs | Watcher tạo lại trong dev | CI build và COPY từ build stage |
| Runtime libraries | Cài trong dev container/volume theo lockfile | Đóng gói trong image |
| Non-secret config | `environment`, `env_file` | Runtime config đã review |
| Credentials | Dev secrets tối thiểu | Secret manager/Compose secrets, rotation |
| Persistent user data | Named volumes | Volumes/managed storage + backup |
| Scratch/cache | Writable layer/tmpfs trong giới hạn | Tmpfs/cache tách source |
| Logs | Console, Compose logs | Collector + retention/masking |

### 11.1. Deployment vẫn có thể dùng volume cho dữ liệu

```yaml
services:
  app:
    image: registry.example.com/team/app:RELEASE_TAG
    volumes:
      - app-data:/var/lib/app
    environment:
      APP_MODE: "production"

volumes:
  app-data:
```

Image reference ở ví dụ là placeholder, không chạy nguyên văn. **Không bind `./src`** nhưng vẫn dùng named volume cho **state**. Nếu app ghi database/uploads vào writable container layer thay vì volume/storage bền vững, recreate có thể mất dữ liệu. Đừng nhầm dữ liệu bền vững với code được version hóa.

### 11.2. Thay ENV không phải thay mã nguồn

Thay `APP_MODE` ở Compose là thay **runtime configuration**. Biến môi trường được cấp cho container/process lúc start; thay file Compose thường cần recreate để hiệu lực, không chỉ `restart`. Thay `COPY`/Dockerfile hoặc source build-time thì cần build lại image để đóng gói artifact mới.

Secrets không nên vào image qua `ARG`/`ENV`/`COPY`. Với runtime secrets, dùng file store/manager được phê duyệt, kiểm soát permissions và rotation. Không publish `docker inspect .Config.Env` nguyên vẹn khi có credentials.

### 11.3. Root filesystem read-only không loại bỏ nhu cầu lưu tạm

Trong Compose deploy lab, `read_only: true` đặt container root filesystem read-only; `tmpfs: /tmp` dành cho scratch khi ứng dụng cần. Nếu app cố ghi cache/log/upload vào `/app/src`, có thể lỗi `EROFS`. Nên:

- Ghi logs ra stdout/stderr.
- Dùng tmpfs cho dữ liệu tạm.
- Mount state volume tại thư mục nghiệp vụ riêng, với ownership phù hợp.
- Chạy non-root và giới hạn quyền filesystem.
- Không để app tự patch source code ở runtime.

Read-only **bind mount** trong dev khác read-only **container rootfs** trong deploy. Dùng đúng trường cho từng mục đích.

## 12. Bảo mật và tính tái lập khi chuyển dev → deployment

### 12.1. Source bind mount làm tăng bề mặt truy cập host

Một bind mount writable cho phép process trong container **ghi trực tiếp vào đường dẫn host tương ứng**. Nếu container bị khai thác, source/config trên host có thể bị sửa. Bind read-only giảm nguy cơ ghi qua mount nhưng **vẫn có thể để lộ dữ liệu nhạy cảm được mount**.

Biện pháp:

1. Chỉ mount thư mục/tệp tối thiểu cần thiết; tránh toàn bộ home directory.
2. Dùng `read_only: true` cho source khi không cần container ghi.
3. Không mount `~/.ssh`, `~/.aws`, private keys hoặc `/var/run/docker.sock` vào app container thông thường.
4. Chạy non-root, kiểm tra UID/GID/SELinux và quyền truy cập file host.
5. Nhớ `.dockerignore` bảo vệ **build context**, không loại file khỏi bind mount runtime.
6. Không dùng `privileged` hoặc `chmod -R 777` để chữa vấn đề watcher/permissions.

### 12.2. Production bind source có thể làm sai artifact đã kiểm thử

Ví dụ **cấu hình rủi ro**:

```yaml
services:
  api:
    image: registry.example.com/team/api:2.4.0
    volumes:
      - "/srv/source/api:/app:rw"
```

Nếu `/srv/source/api` che mã đã có trong image, ứng dụng thực thi **file host**, không còn bảo đảm trùng artifact được scan/test ở CI. Một thay đổi host ngoài pipeline có thể làm mã deploy khác không qua build; server khác thiếu source path khiến deployment hỏng; container có thể ghi sửa code host khi mount writable.

Đổi `:rw` thành `:ro` giúp giảm quyền ghi nhưng **không biến source host thành immutable image artifact**. Hãy loại source bind khỏi production và chỉ mount config/secrets/state được quản trị.

### 12.3. Harden image deployment theo nhu cầu

- Image có source/artifact từ commit được kiểm chứng; pin/tag theo policy.
- Multi-stage và production dependencies; tránh dev/debug tools nếu không cần.
- Non-root user, process foreground, xử lý SIGTERM/graceful shutdown.
- Không publish debugger/admin ports, chỉ mở host/network endpoints cần thiết.
- Secrets không bake vào image, quyền mount/runtime ít nhất.
- Rootfs read-only khi tương thích, tmpfs/volumes cho write paths.
- Healthcheck, SLO observability, CPU/memory limits và alerts.
- Kiểm soát supply chain: base updates, SBOM, scanning/provenance/signing khi cần.
- Registry có policy push/pull/retention; rollback bằng image digest thực.

Không có bind mount source **không tự chứng minh** deployment an toàn hoặc tái lập tuyệt đối: host kernel, platform, env config, dependencies bên ngoài và persistent data vẫn ảnh hưởng behavior.

## 13. Chẩn đoán sai khác giữa dev bind source và deployment image

Một ứng dụng “chạy trên máy dev nhưng lỗi khi deploy” không nhất thiết do Docker Engine. Nó có thể dùng **mã khác, dependencies khác, command khác, network khác hoặc state khác** giữa hai chế độ. Hãy điều tra theo thứ tự: **đúng project/container → source image hay mount → process/command → dependencies/config → network/storage → ứng dụng**.

### 13.1. Bảng triệu chứng và cách xác minh

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra và xử lý |
| --- | --- | --- |
| Sửa `src/server.js`, dev response không đổi | Watcher không bắt events, file chưa được bind, app vẫn giữ module cũ | `docker inspect .Mounts`; kiểm tra file container; logs watcher; restart dev process |
| Sửa source, dev đổi nhưng deploy vẫn cũ | **Đúng theo thiết kế image**: source host không thay image | Build image mới, recreate/rollout từ artifact mới |
| Build lại image nhưng deploy response vẫn cũ | Container còn chạy image ID cũ, sai Compose project/tag/build target | So `docker image inspect .Id` và `docker inspect .Image`; kiểm tra rollout |
| `docker compose restart` deploy không cập nhật mã | Restart không rebuild image | Build artifact mới rồi replace container |
| `docker compose up --force-recreate` vẫn chạy code cũ | Tạo container từ image cũ, chưa rebuild/pull image mới | Xem `image:`/`build:`, build hoặc pull đúng artifact |
| Image đã COPY file nhưng dev container không thấy | Bind mount tại cùng target **che file image** | `docker inspect .Mounts`, kiểm tra `Source`/`Destination` |
| Mount toàn bộ root repo, lỗi `Cannot find module` | `/app/node_modules` trong image bị che | Chỉ bind `src`; cài dependencies trong container/volume riêng |
| Dev trên macOS/Windows chạy, deploy Linux lỗi native module | Copy/mount `node_modules` hoặc binary build cho OS/arch khác | Build dependencies/binaries cho target Linux/platform trong CI |
| `ENOENT` / file-not-found ở dev | Bind source path typo, file chưa tồn tại hoặc target sai | `docker compose config`, host path, `Mounts` và process working directory |
| Bind file hóa thành directory | Short syntax tạo path thiếu thành directory trong một số trường hợp | Kiểm tra file source; dùng long syntax `create_host_path: false` khi hỗ trợ |
| `Permission denied` khi dev ghi file | UID/GID/SELinux, mount `read_only` hoặc host FS permissions | Kiểm tra owner/policy; chỉ cấp đúng quyền cần |
| `EROFS: read-only file system` ở deploy | App muốn ghi vào rootfs của image read-only | Tách scratch/tmpfs và persistent volume, log stdout |
| Dev watcher dùng nhiều CPU | Polling liên tục hoặc file watcher theo dõi quá nhiều files | Thu hẹp watch paths, ignore artifacts, giảm polling |
| Dev thấy file cũ trên Docker Desktop | File sharing/notification delay, watcher không nhận inode changes | Kiểm tra nội dung từ container, polling/Compose Watch, restart khi cần |
| Compose `config` trông đúng nhưng container có bind source bất ngờ | Compose merge overrides còn `volumes` từ base | `docker compose -f ... config` cuối cùng + `docker inspect .Mounts` |
| Docker CLI dùng remote daemon, bind path không tìm thấy | Source bind được xử lý trên **daemon host**, không tự gửi từ laptop | Kiểm tra Docker context và host path; dùng dev workflow phù hợp |
| Dev HTTP mở được, deploy không mở được | Sai host port, app chỉ listen 127.0.0.1 trong container, health/startup | `docker compose ps`/`port`/logs, listener address |
| `APP_MODE` đổi mà response chưa đổi | Environment process chưa được recreate hoặc app không đọc config | `docker compose config`, apply/recreate, xem value không nhạy cảm |
| Source đổi nhưng trình duyệt vẫn hiện bản cũ | Browser/CDN/service worker cache hoặc request nhầm port | Kiểm tra `curl` trực tiếp, headers/cache, project/host |
| `docker push` image dev nhưng server không có source mới | Source bind không được đóng gói vào image được push | Build release image chứa source qua COPY, push/pull digest |
| Release dùng đúng digest nhưng vẫn khác behavior | Config/secrets/volume/kernel/arch/dependency ngoài khác | So runtime configuration và external dependencies |
| File upload biến mất sau deployment recreate | Ghi trong writable container layer, không có persistent storage | Kiểm tra mount target, volume/backup policy |
| Không thể revert code chỉ bằng restart | Image mới đã thay image cũ, restart dùng instance hiện tại | Redeploy artifact digest trước đó, kiểm tra data migration tương thích |
| `COPY src` không đưa file vào image | Sai build context, `.dockerignore`, Dockerfile stage hoặc đường dẫn | Kiểm tra context, Dockerfile và build logs; xây artifact đúng |
| Watcher restart làm mất request đang xử lý | Dev watch có restart semantics, chưa có graceful shutdown | Phù hợp dev; production tránh watcher, có shutdown/rollout policy |

### 13.2. Runbook kiểm tra mã **đang được chạy**

**Bước 1 — Xác minh context và service.**

```bash
docker context ls
docker compose -f compose.dev.yaml ps
docker compose -f compose.deploy.yaml ps
```

**Bước 2 — Ghi container ID và image ID.**

```bash
docker compose -f compose.dev.yaml ps -q app
docker compose -f compose.deploy.yaml ps -q app

docker image inspect --format '{{.Id}}' \
  local/source-bind-demo:1.0
```

**Bước 3 — Inspect nguồn mã tại runtime.** Với ID tương ứng:

```bash
docker inspect --format \
  'image={{.Image}} command={{json .Config.Cmd}}' \
  TEN_CONTAINER_ID

docker inspect --format \
  '{{json .Mounts}}' TEN_CONTAINER_ID
```

- Dev có `Type=bind`, `Destination=/app/src`, command `node --watch`.
- Deploy **không có source bind**, command `node src/server.js`.
- Nếu deploy có bind source ngoài mong đợi, **đây là lỗi kiến trúc deployment** cần sửa theo quy trình.

**Bước 4 — So HTTP output và logs.**

```bash
curl --fail --silent --show-error http://127.0.0.1:18086/
curl --fail --silent --show-error http://127.0.0.1:18087/

docker compose -f compose.dev.yaml logs --tail=50 app
docker compose -f compose.deploy.yaml logs --tail=50 app
```

**Bước 5 — Chỉ khi đã rõ nguyên nhân, chọn hành động thích hợp.** Nếu lỗi watcher, sửa watcher. Nếu image thiếu mã, rebuild/release. Nếu environment sai, recreate với env đúng. Nếu volume permissions sai, sửa owner/mount. Không dùng `docker system prune` hay `down -v` để “làm mới” mù quáng.

### 13.3. Phân biệt “container tạo lại” với “image đổi”

Có hai trục độc lập:

| Image được chọn | Container hiện tại | Nhận xét |
| --- | --- | --- |
| Image ID cũ | Container ID cũ | Đang chạy phiên bản cũ |
| Image ID cũ | Container ID mới | Recreate nhưng **mã không đổi** |
| Image ID mới | Container ID cũ | Tag/image mới đã có nhưng instance **chưa rollout** |
| Image ID mới | Container ID mới | Mã mới có thể chạy, cần smoke test xác nhận |

Khi một image tag được gắn lại cho image ID mới, container cũ vẫn tham chiếu image ID mà nó được tạo từ đó. Vì vậy **tag string giống nhau không chứng minh hai container chạy cùng bytes** nếu tag đã thay đổi qua thời gian. Ghi digest và container ID thực tế.

## 14. Bài tập tình huống và câu hỏi ôn tập

### 14.1. Tình huống A — Dev chỉnh mã, request cập nhật ngay

Compose dev mount `./src:/app/src:ro` và chạy `node --watch src/server.js`. Khi sửa một hàm HTTP, request tiếp theo trả dữ liệu mới.

**Yêu cầu:** Chỉ rõ bước nào do bind mount, bước nào do Node watcher. Nếu tắt watcher, file thay đổi có còn thấy trong container không? Ứng dụng có bắt buộc tự chạy mã mới không?

### 14.2. Tình huống B — Deploy vẫn chạy mã cũ sau khi host sửa source

Deployment chạy image `app:1.0` đã build từ source `v1`, **không mount source**. Người vận hành sửa file host từ `v1` thành `v2` rồi chạy `docker compose restart app`.

**Yêu cầu:** Giải thích vì sao response vẫn `v1`. Đề xuất workflow build image mới, lưu digest, rollout/recreate và smoke test theo SLO.

### 14.3. Tình huống C — Source bind che dependency

Image Node đã `npm ci` trong `/app/node_modules`. Compose dev gắn `.:/app`; sau khi chạy, `Cannot find module`.

**Yêu cầu:** Chỉ ra vì sao file bị che; so sánh giải pháp bind chỉ `./src` với giải pháp quản lý `node_modules` bằng volume riêng. Khi lockfile đổi, quy trình update dependencies nên như thế nào?

### 14.4. Tình huống D — Image deploy có checksum đúng nhưng app khác nhau

Image có cùng digest ở staging và production. Production đọc `APP_MODE`, DB URL và secrets khác, data volume có schema cũ, đồng thời host kernel khác.

**Yêu cầu:** Vì sao cùng image digest **không bảo đảm mọi request cho cùng kết quả**? Phân biệt artifact reproducibility với runtime configuration, data migration và dependency readiness.

### 14.5. Tình huống E — Bind mount trong file override bị sót vào production

Base Compose có `volumes: ["./src:/app/src"]`. File deployment override image tag và ports nhưng không remove mount source. `docker compose config` cuối cùng vẫn thấy bind.

**Yêu cầu:** Xác định rủi ro khi source host che release image. Đề xuất tách Compose dev/deploy hoặc thay cấu hình base để production không có source bind; bắt buộc kiểm tra `docker inspect .Mounts`.

### 14.6. Tình huống F — Application compile source thành dist

App TypeScript nhận file mới ở `/app/src` nhưng process Node chạy `/app/dist/server.js`; watcher chỉ nhìn `src` nhưng không compile.

**Yêu cầu:** Cần thêm bước build/watch compiler nào? Tại sao sửa source không làm output tự thay đổi? Với deploy, artifact nào nên được copy vào runtime image?

### 14.7. Tình huống G — Container production báo read-only filesystem

API cố ghi file upload vào `/app/uploads` trong image rootfs `read_only: true`, gặp `EROFS`.

**Yêu cầu:** Làm sao phân loại uploads là state, không phải source? Chọn volume/object storage và quyền UID/GID nào? Có nên bỏ read-only rootfs chỉ để làm request thành công mà không kiểm tra thiết kế data?

### 14.8. Tình huống H — Remote Docker Engine và dev bind path

CLI từ laptop kết nối Docker daemon trên server. `./src` trên laptop có file, nhưng bind source bên daemon host không tồn tại.

**Yêu cầu:** Giải thích khác biệt giữa Docker build context được CLI gửi cho builder và source path của runtime bind mount. Có nên mở mount quyền cao trên server để “thấy thư mục laptop” không? Nêu workflow devremote/CI thích hợp.

### 14.9. Tình huống I — Rollback bằng tag nhưng mã không quay về

Release pipeline ghi đè tag `app:latest` mỗi lần publish. Sau sự cố, người vận hành redeploy cùng tag `latest` và nghĩ rằng đã trở về phiên bản trước.

**Yêu cầu:** Vì sao tag mutable không phải version pin đáng tin? Sử dụng image digest hoặc tag immutable thế nào để rollback đúng artifact? Cần kiểm tra data/schema migration compatibility ra sao?

### 14.10. Câu hỏi tự kiểm tra

1. Bind mount source khác `COPY` trong Dockerfile ở **thời điểm** và **địa điểm** đưa code vào container thế nào?
2. Sửa file host có tự thay đổi một image đã build không?
3. Vì sao `docker push` một image dev **không** bao gồm source từ bind mount?
4. File watcher/hot reload có phải chức năng tự động của Docker bind mount không?
5. `node --watch` và HMR frontend có thể khác nhau về cách áp dụng thay đổi như thế nào?
6. Dùng `docker compose restart` trên deploy container có build lại image không?
7. `docker compose up -d --build --force-recreate` trong lab thay đổi những gì?
8. Khi nào container mới vẫn chạy code cũ dù đã recreate?
9. Vì sao phải so **image ID/digest** chứ không chỉ image tag?
10. `docker inspect .Mounts` giúp kiểm chứng nguồn code tại runtime như thế nào?
11. Bind `.:/app` có thể gây lỗi `node_modules` ra sao?
12. Lockfile đổi có thể chỉ cần hot reload source hay phải cài lại dependencies?
13. `.dockerignore` ngăn một file khỏi build context có tự ngăn file đó qua bind mount không?
14. Vì sao `read_only: true` cho mount khác `read_only: true` cho root filesystem?
15. Cần làm gì khi app deploy muốn ghi vào `/app/src`?
16. Vì sao named volume cho database không mâu thuẫn với deployment image bất biến?
17. `APP_MODE` là dữ liệu build-time hay runtime trong lab?
18. Vì sao một deployment không nên dùng dev watcher/debug mode mặc định?
19. Compose Watch `sync` khác bind mount và `rebuild` ở đâu?
20. Khi bind source qua Docker Desktop, vì sao watcher có thể không nhận file events?
21. Trong remote Docker context, bind source được đọc từ filesystem của máy nào?
22. Khi build image, code có thể không xuất hiện vì `.dockerignore` hoặc build context sai như thế nào?
23. Vì sao không nên bake secrets/private keys vào release image?
24. Một source bind writable làm tăng rủi ro gì cho host workspace?
25. Tại sao một deployment image còn cần healthcheck, metrics, secrets và volumes riêng?
26. Multi-stage build giảm bề mặt runtime như thế nào?
27. Vì sao rollback code có thể còn cần xem migration tương thích với database state?
28. Khi cùng một digest chạy khác nhau giữa môi trường, cần kiểm tra những biến nào?

## 15. Checklist phân biệt dev source mount với image triển khai

### 15.1. Chế độ phát triển

- [ ] Đúng Docker context, Compose project và thư mục source.
- [ ] `docker compose config` cho thấy đúng `volumes` source→target.
- [ ] Source host thật sự tồn tại và daemon có quyền truy cập.
- [ ] `docker inspect .Mounts` hiển thị `Type=bind` ở code path mong đợi.
- [ ] Mount source chỉ đọc khi không cần process ghi vào host.
- [ ] User/UID/GID/SELinux permissions cho phép đọc mã mà không cần `privileged`.
- [ ] Watcher/dev server được bật rõ ràng và chỉ dùng trong môi trường dev.
- [ ] File thay đổi được container nhìn thấy, watcher/reload thực sự chạy.
- [ ] Không bind nhầm toàn repo che dependencies, binaries hoặc config image.
- [ ] Dependency install/build output có vòng đời rõ, không copy host native modules sang image Linux.
- [ ] Ports debug/dev chỉ bind loopback và có policy nếu cần truy cập từ xa.
- [ ] Không mount Docker socket, private SSH keys hoặc credentials không cần thiết.

### 15.2. Image triển khai

- [ ] Dockerfile `COPY` hoặc copy build artifacts từ đúng source revision/CI build.
- [ ] `.dockerignore` loại file không cần và secrets khỏi build context.
- [ ] Dependencies được cài theo lockfile và target OS/architecture tương thích.
- [ ] Build/push có record image ID/digest, provenance/SBOM/scan khi yêu cầu.
- [ ] Deployment tham chiếu artifact được phê duyệt; không phụ thuộc source folder laptop/server.
- [ ] `docker compose config` không có bind mount source ở deploy service.
- [ ] `docker inspect .Mounts` thực tế xác nhận không có bind source.
- [ ] `.Config.Cmd` thể hiện production command, không bật `--watch`/debugger.
- [ ] Process chạy non-root, filesystem write paths và volumes được thiết kế.
- [ ] Config/secrets được cung cấp qua runtime mechanism riêng, không bake vào image.
- [ ] Ports, network, healthcheck, resource limits, logs và startup được kiểm chứng.
- [ ] Khi thay source, build artifact mới và rollout/recreate container từ image mới.
- [ ] Có smoke/integration tests, monitoring/alerts và rollback theo image digest.
- [ ] Named volumes/database state được bảo toàn, có backup và migration policy.

### 15.3. Bảng quyết định cuối cùng

| Có thay đổi gì? | Ở development | Ở deployment |
| --- | --- | --- |
| File source thuần mà runtime đọc trực tiếp | Bind/sync + reload/restart process khi cần | Build image mới rồi rollout |
| Source cần compiler/transpiler | Compile/watch artifacts | CI build artifact, image mới |
| Lockfile/dependencies | Install/build dev dependencies phù hợp | Build image mới có dependencies mới |
| Dockerfile/base image | Rebuild dev image/target nếu được dùng | Build/test/publish image mới |
| Runtime environment variables | Apply/recreate theo config | Apply/recreate theo release/config governance |
| Config bind file | Reload/restart app tùy cơ chế | Update config có kiểm soát, không đổi source artifact |
| Dữ liệu trong named volume | Tùy data workflow | Backup/migrate/retention, không bake vào image |
| Host published port | Recreate container khi đổi bindings | Triển khai endpoint mới theo policy |
| File watcher không bắt events | Kiểm tra bind, polling/Compose Watch, restart dev | Không bật watcher như cách deploy |

**Ghi nhớ:** Development ưu tiên vòng lặp ngắn: **source trên host → bind/sync → watcher/reload → ứng dụng dev**. Triển khai ưu tiên artifact được kiểm soát: **source commit → build/test → image digest → rollout container mới**. Bind mount không tự tạo image layer; `COPY` vào image không tự theo dõi file host sau build; `restart` không thay thế `rebuild`. Hãy dùng `docker inspect .Mounts`, image ID/digest và kết quả HTTP smoke test để xác minh **mã đang chạy thật sự đến từ đâu**, đồng thời tách state/secrets khỏi code để có deployment an toàn và tái lập.
