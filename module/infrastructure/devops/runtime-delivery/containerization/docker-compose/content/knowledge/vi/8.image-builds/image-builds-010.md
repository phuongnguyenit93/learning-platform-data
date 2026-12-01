# Kiểm tra nền tảng build và khả năng tái hiện giữa máy phát triển với CI

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Xây dựng image  
> **Bài học:** Kiểm tra nền tảng build và khả năng tái hiện giữa máy phát triển với CI

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **kiến trúc máy chạy Docker Engine**, **nền tảng của builder**, **nền tảng image đích** và **nền tảng container lúc chạy**.
2. Đọc và sử dụng đúng `platform` ở cấp service, `build.platforms` trong Compose, cùng các lệnh `docker buildx` để kiểm tra khả năng build `linux/amd64`, `linux/arm64`.
3. Kiểm tra image thực sự chứa đúng biến thể kiến trúc mong muốn và phát hiện lỗi `exec format error`, image không hỗ trợ kiến trúc hoặc builder chưa có khả năng build đa nền tảng.
4. Tạo một stack phát triển/kiểm thử nhỏ có cấu hình nền tảng minh bạch và quan sát kết quả build từ máy cá nhân.
5. Xác định những đầu vào cần khóa để build có thể tái hiện trên CI: source, Dockerfile, base image, dependency, build args, toolchain và cấu hình Compose.
6. Thiết kế quy trình kiểm tra local/CI có thể chứng minh **đúng kiến trúc, đúng cấu hình và chạy được**, đồng thời hiểu vì sao các kiểm tra này chưa tự bảo đảm image giống nhau từng byte.

## 1. Vì sao laptop chạy được nhưng CI lại lỗi?

Một nhóm phát triển Docker Compose có thể gặp tình huống sau:

- Laptop của lập trình viên dùng CPU **ARM64**; runner CI dùng CPU **AMD64**.
- Service API được build từ Dockerfile và chạy tốt trên laptop, nhưng trên CI báo `exec format error`.
- Một image base có tag giống nhau trên cả hai máy nhưng Docker tự chọn **biến thể kiến trúc khác nhau**.
- Builder trên laptop có hỗ trợ giả lập kiến trúc khác, trong khi builder mặc định của runner CI không có.
- CI build thành công nhưng sử dụng dependency mới hơn vì image tag hoặc package registry đã thay đổi.
- Tệp `compose.yaml` giống nhau nhưng biến môi trường, Docker context hoặc secret khiến kết quả chạy khác.

Vấn đề có ít nhất **hai chiều độc lập**:

1. **Tương thích nền tảng:** image và chương trình bên trong có chạy được trên CPU/hệ điều hành của môi trường đích không?
2. **Khả năng tái hiện:** với cùng mã nguồn và cấu hình đầu vào, các lần build có cho ra cùng hành vi, dependency và, nếu cần, cùng digest image hay không?

Docker Compose giải quyết phần khai báo stack, còn Docker Engine, BuildKit/Buildx, image registry và môi trường CI quyết định cách build/chạy. Phải kiểm tra từng lớp.

## 2. Phân biệt bốn loại nền tảng

Khi nói "platform" trong hệ sinh thái Docker, hãy xác định chính xác đối tượng:

| Đối tượng | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Host chạy Docker Engine | Linux trên CPU x86-64 | Máy hoặc VM nơi Docker daemon/container runtime chạy |
| Buildx builder | Builder hỗ trợ `linux/amd64,linux/arm64` | Công cụ thực hiện build, có thể là BuildKit container hoặc driver khác |
| Image đích | `linux/arm64` | Hệ điều hành và kiến trúc mà image được tạo cho |
| Container khi chạy | Service API chạy biến thể `linux/amd64` | Image variant được chọn cho container/runtime |

Nền tảng Docker thường được ghi là `OS/ARCH` hoặc `OS/ARCH/VARIANT`:

- `linux/amd64`: Linux, kiến trúc AMD64/x86-64.
- `linux/arm64`: Linux, kiến trúc ARM 64-bit.
- `linux/arm/v7`: Linux, ARM 32-bit với biến thể v7; không phải ARM64.
- `windows/amd64`: Windows container, không tương đương Linux container trên cùng CPU.

**AMD64 không đồng nghĩa chỉ dùng trên CPU AMD:** CPU Intel x86-64 và AMD x86-64 đều thường dùng nền tảng `linux/amd64`. CPU Apple Silicon sử dụng kiến trúc ARM64, nhưng Docker Desktop có thể dùng lớp ảo hóa và cơ chế giả lập để chạy một số image AMD64.

Không nhầm **nền tảng của image** với giá trị mà ngôn ngữ lập trình báo:

| Docker image platform | `process.arch` của Node.js | `GOARCH` của Go |
| --- | --- | --- |
| `linux/amd64` | `x64` | `amd64` |
| `linux/arm64` | `arm64` | `arm64` |

Nếu Node.js in `x64`, điều đó tương ứng với `amd64` trong tên platform của Docker; đây không phải dấu hiệu bất nhất.

### Những gì Compose không thể tự làm

Compose có thể yêu cầu một nền tảng, nhưng **không tạo ra bộ giả lập, driver hay binary tương thích** từ không khí. Muốn build/chạy image khác kiến trúc với host, builder/runtime phải có cơ chế thực thi phù hợp hoặc có khả năng cross-compile. Muốn chạy GPU, phải có tích hợp driver/runtime tương ứng; `platform` không giải quyết GPU.

## 3. Kiểm tra máy phát triển và runner CI trước khi build

Hãy thu thập thông tin trên **cả hai môi trường**, rồi so sánh.

### 3.1. Xác nhận Docker Engine và Compose CLI

~~~bash
docker version
docker info
docker compose version
docker context show
~~~

- `docker version` hiển thị phiên bản CLI và Engine nếu kết nối được.
- `docker info` hiển thị thông tin Engine đang được sử dụng, gồm hệ điều hành và kiến trúc của daemon.
- `docker compose version` kiểm tra Compose plugin được cài đặt và cho biết phiên bản.
- `docker context show` xác định context hiện hành; CLI có thể trỏ đến Engine ở một máy khác.

Với output có cấu trúc gọn hơn:

~~~bash
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

Kết quả có thể có dạng gần với `linux/x86_64` hoặc `linux/aarch64` tùy cách Engine báo kiến trúc. **Không dùng chuỗi này như cách duy nhất kết luận image đích**, vì builder có thể hỗ trợ nhiều nền tảng và có thể nằm trên một máy khác.

### 3.2. Kiểm tra Buildx và builder thực tế

~~~bash
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

- `buildx version` xác nhận công cụ Buildx có mặt.
- `buildx ls` liệt kê builder và danh sách platform mà mỗi builder công bố có thể xử lý; dấu `*` thường chỉ builder đang được chọn.
- `buildx inspect --bootstrap` hiển thị thông tin builder hiện hành và kích hoạt/kiểm tra builder nếu cần; giá trị `Platforms` thể hiện các nền tảng builder công bố hỗ trợ.

**Khả năng được công bố không bảo đảm mọi bản build đều thành công.** Base image phải có variant phù hợp, các bước `RUN` phải thực thi được, toolchain phải cross-compile đúng và runner phải có đủ tài nguyên. Trên runner CI dùng chung, một builder Docker container có thể không được phép khởi tạo hoặc thiếu cơ chế giả lập.

Không tự động chạy các script cài giả lập dùng `--privileged` trên máy công ty hoặc runner chia sẻ. Nếu cần build đa kiến trúc, nên dùng runner được quản trị cấu hình sẵn, runner native theo từng kiến trúc hoặc môi trường Buildx được cấp quyền phù hợp.

### 3.3. Ghi lại kết quả so sánh

| Câu hỏi | Máy phát triển | CI |
| --- | --- | --- |
| Docker Engine đang kết nối tới host nào? | Ghi Docker context và Engine | Ghi Docker context và Engine |
| Engine là OS/ARCH nào? | Kết quả `docker info` | Kết quả `docker info` |
| Compose và Buildx phiên bản nào? | Kết quả CLI | Kết quả CLI |
| Builder hỗ trợ nền tảng nào? | `docker buildx inspect` | `docker buildx inspect` |
| Cần image đích nào? | Ví dụ `linux/arm64` | Ví dụ `linux/amd64` |
| Base image có variant tương ứng? | Xác minh registry manifest | Xác minh registry manifest |

Nếu hai môi trường khác CPU mà pipeline vẫn cần cùng chức năng, **hai image theo kiến trúc khác nhau có thể là kết quả đúng**. Không nên kỳ vọng hai image leaf digest giống nhau chỉ vì chúng được build từ cùng một commit.

## 4. Hai trường Compose dễ nhầm: `platform` và `build.platforms`

### 4.1. `platform` ở cấp service: chọn nền tảng chạy

~~~yaml
services:
  api:
    image: node:22-alpine
    platform: linux/amd64
~~~

`platform` ở cấp service xác định platform mà Compose yêu cầu khi chọn image, build theo nhu cầu service và tạo container. Trong ví dụ, service `api` yêu cầu `linux/amd64`.

Điều này hữu ích khi:

- Cần chạy đúng biến thể đã kiểm thử trên một host có nhiều kiến trúc khả dụng.
- Muốn tái hiện lỗi chỉ xảy ra với một kiến trúc.
- Base image có nhiều biến thể và muốn lựa chọn rõ ràng trong môi trường triển khai.

Nếu host ARM64 không hỗ trợ chạy/giả lập AMD64, khai báo đó **không đủ** để container hoạt động. Nếu host AMD64 chạy image ARM64 mà chưa có hỗ trợ thực thi, cũng có thể gặp lỗi tương tự.

### 4.2. `build.platforms`: chọn một hoặc nhiều nền tảng **để build**

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
      platforms:
        - linux/amd64
        - linux/arm64
    image: registry.example.com/team/api:demo
~~~

`build.platforms` yêu cầu builder tạo các biến thể image cho những platform liệt kê, **nếu builder và image nguồn hỗ trợ**. Nó không tự chứng minh cả hai biến thể đã được build hoặc đã được push thành công.

Khi dùng nhiều platform:

- Cần builder hỗ trợ multi-platform, qua runner native, giả lập được cấu hình hoặc cross-compile.
- Nếu image có output là manifest list/image index nhiều nền tảng, **registry** thường là nơi phù hợp để lưu và phân phối kết quả.
- Một số builder driver hoặc cấu hình local image store không thể nạp toàn bộ kết quả multi-platform bằng cách tải vào Docker image store cũ; cần chọn output/push phù hợp.
- Service có `platform` thì platform đó phải tương thích với danh sách `build.platforms`; không khai báo service yêu cầu `linux/arm64` trong khi cấu hình build chỉ tạo `linux/amd64`.

### 4.3. Ví dụ build một platform trong local

~~~yaml
services:
  api:
    image: local-api:dev
    platform: "${TARGET_PLATFORM:?Set TARGET_PLATFORM}"
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

Với `.env`:

~~~dotenv
TARGET_PLATFORM=linux/amd64
~~~

Compose lựa chọn platform từ môi trường. Trên máy ARM64, có thể đổi thành `linux/arm64` và kiểm tra bản build tương ứng. **Đừng coi thay biến là đủ để vượt giới hạn builder hoặc runtime**.

Để việc phát hành nhiều kiến trúc rõ ràng, nên tách **cấu hình build/publish multi-platform** khỏi cấu hình chạy dev một platform. Phần thực hành sau trình bày hai tình huống riêng.

### Sơ đồ quan hệ

~~~mermaid
flowchart TD
    C["compose.yaml"] --> S["services.api.platform<br/>Nền tảng khi chạy service"]
    C --> B["services.api.build.platforms<br/>Nền tảng image cần build"]
    B --> X["Buildx / BuildKit"]
    X --> I["Image linux/amd64"]
    X --> J["Image linux/arm64"]
    I --> R["Registry image index / manifest list"]
    J --> R
    R --> H1["Engine AMD64 chọn amd64"]
    R --> H2["Engine ARM64 chọn arm64"]
    S -.-> H1
    S -.-> H2
~~~

Sơ đồ mô tả trường hợp publish image đa nền tảng thành công. Nó không có nghĩa mọi `docker compose build` sẽ tự push image hoặc tạo index nếu chưa cấu hình output phù hợp.

## 5. Kiểm tra nền tảng của image: local image khác registry index

Một tag image có thể biểu thị:

1. **Một image chỉ dành cho một platform**, ví dụ `linux/amd64`.
2. **Một image index/manifest list** tham chiếu đến các manifest image riêng cho nhiều platform.

Registry có thể lưu index để client tự chọn biến thể khi pull. Vì vậy **cùng một tag** trên máy AMD64 và ARM64 không có nghĩa cùng root filesystem hay cùng machine code.

### 5.1. Xem platform của image đã có ở Docker image store

~~~bash
docker image inspect node:22-alpine --format '{{.Os}}/{{.Architecture}}'
~~~

Lệnh này chỉ hoạt động khi image tham chiếu có thể inspect từ local image store theo cách Engine hỗ trợ; nếu image chưa có thì cần pull. Với image đa nền tảng hoặc image store hiện đại, cách tham chiếu/inspect local có thể khác tùy phiên bản Docker. Hãy ghi nhận output thực tế thay vì suy ra platform từ tên tag.

Sau khi chạy container, kiểm tra từ trong service còn đáng tin hơn cho mục đích xác nhận runtime:

~~~bash
docker compose exec api node -p "process.platform + '/' + process.arch"
~~~

Với Node.js, `linux/x64` tương ứng với Docker `linux/amd64`; `linux/arm64` tương ứng với Docker `linux/arm64`.

### 5.2. Xem các platform được registry công bố

Sau khi một image được push lên registry và có quyền truy cập:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:demo
~~~

Lệnh này kiểm tra manifest/index **trên registry**, không tự tạo image đa nền tảng. Thay địa chỉ minh họa bằng image thực tế. Tìm danh sách `Platform` và xác nhận có đủ `linux/amd64`, `linux/arm64` theo yêu cầu phát hành.

Đừng kết luận “build hai kiến trúc thành công” chỉ từ `docker image inspect` trên một máy hoặc từ việc container local khởi động: đó có thể chỉ là **một biến thể**.

### 5.3. Digest của image và index

- **Tag** như `api:dev` là tên có thể thay đổi trỏ đến image/manifest khác.
- **Digest của manifest từng platform** định danh một biến thể cụ thể.
- **Digest của index đa nền tảng** định danh cấu trúc tham chiếu đến các manifest thuộc nhiều platform.

Với yêu cầu tái tạo nghiêm ngặt, có thể pin base image bằng digest đã xác minh, nhưng cần biết digest đó là **index đa nền tảng** hay **manifest đơn platform**. Pin một manifest dành riêng AMD64 sẽ không tự tạo khả năng chạy ARM64.

## 6. Thực hành: stack Node.js + PostgreSQL có nền tảng tường minh

Bài thực hành dùng một API Node.js chỉ phụ thuộc module chuẩn của Node, build từ Dockerfile, chạy cùng PostgreSQL và có healthcheck. API trả ra OS/ARCH của tiến trình để bạn đối chiếu với `TARGET_PLATFORM` đã chọn. API kiểm tra **khả năng kết nối TCP** đến cổng database, vì vậy không cần cài dependency npm cho mục tiêu quan sát kiến trúc.

> Phép thử TCP không kiểm tra thông tin đăng nhập hoặc truy vấn SQL. Healthcheck của PostgreSQL dùng `pg_isready` giúp khởi tạo theo thứ tự; kiểm thử tích hợp thực sự cần thêm xác thực/truy vấn SQL để kiểm tra chức năng database.

### 6.1. Chuẩn bị thư mục

~~~text
platform-lab/
├── compose.yaml
├── .env
├── .env.example
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── server.js
└── secrets/
    └── db_password.txt
~~~

Bắt đầu từ thư mục chứa project. Ví dụ trên Bash/Zsh:

~~~bash
mkdir -p platform-lab/api platform-lab/secrets
cd platform-lab
printf '%s' 'dev-only-password-change-me' > secrets/db_password.txt
~~~

Trên PowerShell:

~~~powershell
New-Item -ItemType Directory -Force -Path platform-lab\api | Out-Null
New-Item -ItemType Directory -Force -Path platform-lab\secrets | Out-Null
Set-Location platform-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'dev-only-password-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Mật khẩu chỉ phục vụ bài demo trên máy cục bộ. Nội dung `.gitignore`:

~~~gitignore
.env
secrets/
~~~

Nội dung `.env.example`:

~~~dotenv
# Chọn đúng một platform được builder/runtime của bạn hỗ trợ.
TARGET_PLATFORM=linux/amd64
~~~

Sao chép `.env.example` thành `.env` rồi thay `TARGET_PLATFORM` theo mục tiêu kiểm thử:

~~~bash
cp .env.example .env
~~~

Trên PowerShell, dùng `Copy-Item .env.example .env`. Với máy Apple Silicon/ARM64 và image Node hỗ trợ ARM64, có thể chọn `TARGET_PLATFORM=linux/arm64` để ưu tiên thực thi native. Nếu cố dùng `linux/amd64` trên ARM64, cần kiểm tra khả năng giả lập trong môi trường Docker hiện tại.

### 6.2. Nội dung `compose.yaml`

~~~yaml
name: platform_lab

services:
  api:
    image: platform-lab-api:dev
    platform: "${TARGET_PLATFORM:?Set TARGET_PLATFORM in .env}"
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:3000"
    networks:
      - backend
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "require('node:http').get('http://127.0.0.1:3000/health', r => process.exit(r.statusCode === 200 ? 0 : 1)).on('error', () => process.exit(1))"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - dbdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

networks:
  backend: {}

volumes:
  dbdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Những chỗ quan trọng:

- `api.platform` chọn platform cho service API, theo `.env`. Đây là yếu tố cần đo trên cả laptop và CI.
- `api.build.context`/`dockerfile` chọn source và công thức image; dù OS/ARCH khác nhau, cùng source và Dockerfile vẫn có thể dùng nếu base image hỗ trợ.
- `api.image` đặt tên/tag local cho image được build; tag `dev` không phải một cam kết bất biến.
- `db` dùng image PostgreSQL có sẵn. Vì không đặt `platform` riêng, Engine thường chọn biến thể phù hợp với môi trường chạy từ image đa kiến trúc.
- `backend` cho API kết nối database bằng hostname `db` và cổng nội bộ 5432.
- `dbdata` lưu dữ liệu PostgreSQL qua vòng đời container.
- Secret cấp mật khẩu cho DB tại `/run/secrets/db_password`; file nguồn không được copy vào image.
- `depends_on` chờ healthcheck DB healthy khi khởi tạo API, nhưng không thay thế xử lý mất kết nối ở runtime.

Trong ví dụ, việc API build ARM64 nhưng database chạy AMD64 (hoặc ngược lại) vẫn có thể giao tiếp qua TCP nếu **cả hai container thực thi được trên Engine**. Network Compose không yêu cầu mọi service phải có cùng kiến trúc CPU.

### 6.3. Nội dung `api/Dockerfile`

~~~dockerfile
FROM node:22-alpine

WORKDIR /app
COPY server.js ./

USER node
EXPOSE 3000
CMD ["node", "server.js"]
~~~

Base image `node:22-alpine` cung cấp các biến thể nền tảng phổ biến, nhưng vẫn phải xác minh manifest cụ thể của tag đang dùng nếu muốn build multi-platform. Docker chọn base image theo platform của quá trình build; không cần tự tạo binary ARM64/AMD64 cho file JavaScript thuần trong bài.

Tuy nhiên, tag `node:22-alpine` có thể được cập nhật. Với yêu cầu tái hiện nghiêm ngặt, pin digest index thích hợp và rà soát phiên bản Node cùng package hệ điều hành.

### 6.4. Nội dung `api/server.js`

~~~javascript
const http = require('node:http');
const net = require('node:net');

const dbHost = process.env.DB_HOST || 'db';
const dbPort = Number(process.env.DB_PORT || 5432);

function canReachDatabase() {
  return new Promise((resolve) => {
    const socket = net.connect({ host: dbHost, port: dbPort });

    socket.setTimeout(2000);
    socket.once('connect', () => {
      socket.destroy();
      resolve(true);
    });
    socket.once('timeout', () => {
      socket.destroy();
      resolve(false);
    });
    socket.once('error', () => {
      socket.destroy();
      resolve(false);
    });
  });
}

const server = http.createServer(async (req, res) => {
  if (req.url !== '/' && req.url !== '/health') {
    res.writeHead(404);
    res.end('Not found');
    return;
  }

  const dbTcpReachable = await canReachDatabase();
  res.writeHead(dbTcpReachable ? 200 : 503, {
    'Content-Type': 'application/json'
  });
  res.end(JSON.stringify({
    service: 'api',
    os: process.platform,
    arch: process.arch,
    dbTcpReachable
  }));
});

server.listen(3000, '0.0.0.0', () => {
  console.log('API listening on port 3000');
});

process.on('SIGTERM', () => {
  server.close(() => process.exit(0));
});
~~~

Khi API truy cập được cổng PostgreSQL, kết quả mẫu có thể là:

~~~json
{
  "service": "api",
  "os": "linux",
  "arch": "x64",
  "dbTcpReachable": true
}
~~~

Kết quả `arch: x64` là cách Node.js gọi kiến trúc tương ứng Docker `amd64`. Nếu build/chạy biến thể ARM64, kết quả kỳ vọng là `arch: arm64`. Đừng suy diễn về kiến trúc máy host từ kết quả này: đó là kiến trúc **tiến trình Node đang chạy**, có thể được giả lập.

### 6.5. Nội dung `api/.dockerignore`

~~~dockerignore
node_modules
.git
.env
secrets
*.log
coverage
~~~

Các mẫu loại dữ liệu không cần thiết khỏi **build context `./api`**. Secret của database vốn nằm ở `./secrets` ngoài context này, nên không được builder nhận từ thư mục API. Không dùng `COPY` để nhúng mật khẩu vào image; cấp secret lúc chạy như ví dụ Compose.

### 6.6. Kiểm tra và chạy trên máy cá nhân

~~~bash
docker compose config --quiet
docker compose config --services
docker compose build api
docker compose up -d
docker compose ps
~~~

- `config --quiet` kiểm tra cấu hình và biến nội suy; nó không kiểm chứng image/CPU.
- `build api` chủ động build API theo `platform` đã chọn.
- `up -d` tạo container; `db` được tạo và kiểm tra health trước khi `api` được tạo.
- `ps` giúp xem tình trạng healthy/running.

Kiểm tra nền tảng của image local:

~~~bash
docker image inspect platform-lab-api:dev --format '{{.Os}}/{{.Architecture}}'
~~~

Sau đó đối chiếu nền tảng thực thi bên trong API:

~~~bash
docker compose exec api node -p "process.platform + '/' + process.arch"
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
~~~

Trong môi trường có Compose phiên bản hỗ trợ, có thể đợi healthcheck với `docker compose up -d --wait`. Ở phiên bản khác, quan sát `docker compose ps` và kiểm tra endpoint cho đến khi service sẵn sàng; không mặc định cho rằng chạy `up -d` đồng nghĩa ứng dụng đã nhận request.

**Điều cần ghi lại:**

| Dữ liệu | Cách lấy |
| --- | --- |
| Giá trị mục tiêu | `TARGET_PLATFORM` trong `.env` / `docker compose config` |
| Nền tảng của image local | `docker image inspect ... --format` |
| Nền tảng tiến trình bên trong container | `node -p "process.platform + '/' + process.arch"` |
| Khả năng kết nối TCP trong stack | GET `/health` trả 200 và `dbTcpReachable: true` |
| Trạng thái database | `docker compose ps`, `docker compose logs db` |

Nếu `TARGET_PLATFORM=linux/arm64` mà bên trong Node báo `linux/x64`, cần xác định image container đang chạy có được tạo lại hay không, tag nào được dùng, có override platform nào khác và builder đã chọn đúng platform chưa.

### 6.7. Đổi platform để thử khác biệt

Chỉ đổi `TARGET_PLATFORM` sang nền tảng **builder và runtime hỗ trợ**. Sau đó chủ động build và tạo lại API:

~~~bash
docker compose config --quiet
docker compose build api
docker compose up -d --force-recreate api
docker compose exec api node -p "process.platform + '/' + process.arch"
~~~

Khi chuyển giữa hai kiến trúc và dùng cùng tag local `platform-lab-api:dev`, Docker image store và builder có thể thay đổi cách lưu hoặc chọn variant. Để so sánh có kiểm soát, có thể dùng **tag tách biệt theo kiến trúc** hoặc push một index đa nền tảng lên registry; đừng mặc định một tag local chứa cả hai biến thể.

Bài này là thử nghiệm runtime trên máy có Docker Engine sẵn sàng. Nếu nền tảng khác CPU host không thực thi được, bạn có thể thấy `exec format error` hoặc builder báo unsupported platform. Đây là thông tin cần ghi nhận, không phải dấu hiệu nên bật `privileged` cho service.

Dọn stack sau thực hành:

~~~bash
docker compose down
~~~

Lệnh `down` giữ named volume `dbdata` theo mặc định. Chỉ dùng `down -v` khi chủ động muốn xóa dữ liệu thử nghiệm; đừng dùng với dữ liệu database cần giữ.

## 7. Build đa nền tảng để phát hành một tag cho AMD64 và ARM64

Bài thực hành ở mục 6 chọn **một platform khi chạy local**. Khi muốn phát hành **một tag image hỗ trợ hai nền tảng**, hãy cấu hình một bước build/publish riêng.

### 7.1. Ví dụ file override dùng cho phát hành

Giữ `compose.yaml` của bài thực hành, tạo thêm file `compose.publish.yaml` khi áp dụng trong một dự án thực:

~~~yaml
services:
  api:
    image: "registry.example.com/team/platform-lab-api:${IMAGE_TAG:?Set IMAGE_TAG}"
    build:
      context: ./api
      dockerfile: Dockerfile
      platforms:
        - linux/amd64
        - linux/arm64
~~~

Ở đây `registry.example.com/team/platform-lab-api` chỉ là **địa chỉ minh họa**; thay bằng registry và repository mà dự án được phép push. `IMAGE_TAG` nên lấy từ một định danh phiên bản hoặc commit nhất quán của CI.

Đặt biến như sau trước khi chạy (ví dụ nội suy Compose qua `.env` hoặc môi trường pipeline):

~~~dotenv
TARGET_PLATFORM=linux/amd64
IMAGE_TAG=dev-test-001
~~~

Giữ `TARGET_PLATFORM` thuộc một trong hai nền tảng mà `build.platforms` khai báo vì file Compose cơ sở vẫn có trường `api.platform`. Nếu muốn chạy service sau khi publish trên host ARM64, thay `TARGET_PLATFORM=linux/arm64` khi triển khai.

### 7.2. Kiểm tra rồi build/push

Trên runner hoặc máy phát hành có builder hỗ trợ hai platform và đã đăng nhập registry theo quy trình cho phép:

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
docker compose -f compose.yaml -f compose.publish.yaml config --quiet
docker compose -f compose.yaml -f compose.publish.yaml build --push api
~~~

**Yêu cầu để thành công:**

- Docker Compose/Buildx được cài phiên bản hỗ trợ `build.platforms` và output multi-platform.
- Builder có khả năng xử lý `linux/amd64` và `linux/arm64`. Có thể dùng các runner native tương ứng, giả lập đã cấu hình hoặc cross-compile.
- Image base và các dependency có sẵn cho những platform yêu cầu.
- Docker registry và quyền xác thực phù hợp để push kết quả.
- Việc build không phụ thuộc lén vào file/secret chỉ tồn tại trên laptop.

Khi push thành công, xác minh tag trên registry:

~~~bash
docker buildx imagetools inspect registry.example.com/team/platform-lab-api:dev-test-001
~~~

Tìm cả `linux/amd64` và `linux/arm64` trong phần manifests/platforms. Nếu thiếu một platform, xem lại cấu hình build, khả năng builder và output đã push; đừng chỉ kiểm tra một container local.

**Không ép cài QEMU/binfmt với quyền privileged trên runner dùng chung** để giải quyết lỗi mà chưa biết chính sách môi trường. Một pipeline production có thể sử dụng builder và runner đã được quản trị chuẩn bị trước hoặc tách job build theo kiến trúc, sau đó tổng hợp manifest đúng cách.

### 7.3. Build bằng emulation khác gì build native?

| Chiến lược | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Native AMD64 và native ARM64 | Bước `RUN` chạy trên CPU kiến trúc thật, thường nhanh/đáng tin cậy | Cần runner hoặc node build cho từng nền tảng |
| Emulation (ví dụ QEMU) | Có thể build biến thể khác trên một host khi được cấu hình đúng | Thường chậm hơn, có thể gặp incompatibility ở một số phần mềm/syscall |
| Cross-compilation | Biên dịch binary đích từ toolchain chạy trên kiến trúc khác | Cần toolchain hỗ trợ; dependency native/CGO có thể phức tạp |
| Builder nhiều node | Phân phối các platform sang node phù hợp | Phức tạp về quản trị, cache và khả năng phối hợp |

Trong bài Node.js thuần, JavaScript nguồn giống nhau; base image và Node runtime theo kiến trúc. Nếu service có native add-on hoặc binary biên dịch trong lúc build, kiểm tra từng dependency theo platform, không giả định mọi package hỗ trợ ARM64.

## 8. Dockerfile và build args: `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETARCH`

BuildKit cung cấp các build args tự động giúp Dockerfile nhận biết platform của builder và image đích, chẳng hạn `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS`, `TARGETARCH` và `TARGETVARIANT`.

### 8.1. In thông tin platform trong Dockerfile

Ví dụ minh họa khi cần debug:

~~~dockerfile
FROM alpine:3.21

ARG TARGETPLATFORM
ARG BUILDPLATFORM
ARG TARGETOS
ARG TARGETARCH

RUN echo "build=${BUILDPLATFORM} target=${TARGETPLATFORM} os=${TARGETOS} arch=${TARGETARCH}"
~~~

Để dùng automatic args trong lệnh `RUN` của một build stage, cần khai báo lại `ARG` tương ứng **trong stage đó** như trên. Những biến này thể hiện **ý định của builder**, không thay thế việc inspect image hoặc chạy thử binary.

### 8.2. Mẫu cross-compile có ý thức về platform

Với dự án Go đã có module và mã nguồn phù hợp:

~~~dockerfile
FROM --platform=$BUILDPLATFORM golang:1.23-alpine AS build
WORKDIR /src
COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/app ./cmd/app

FROM alpine:3.21
COPY --from=build /out/app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
~~~

Đây là **mẫu minh họa**; muốn chạy thật cần dự án Go có `go.mod` và package `./cmd/app`. Dùng `--platform=$BUILDPLATFORM` cho stage biên dịch để chạy compiler trên kiến trúc builder, trong khi `GOOS`/`GOARCH` tạo binary đích. Stage cuối lấy base image theo platform đích mặc định nếu không ghi đè. Với binary cần CGO, thư viện native hay libc, chiến lược cross-compile phải thiết kế kỹ hơn.

**Không dùng `FROM --platform=linux/amd64` cố định ở mọi stage** rồi kỳ vọng tự có image ARM64 chỉ nhờ `build.platforms`. Platform của từng stage và output binary phải nhất quán.

### 8.3. Không đưa secret qua build args

`ARG APP_VERSION` hoặc `ARG TARGETARCH` phù hợp để truyền thông tin build không nhạy cảm. `ARG TOKEN=...` hoặc `--build-arg PASSWORD=...` không phải cách an toàn để truyền thông tin bí mật vì giá trị có thể lọt vào dấu vết build. Hãy sử dụng BuildKit secret/SSH mounts khi build cần xác thực, và Compose `secrets` ở runtime cho dữ liệu chỉ cần khi container chạy.

## 9. “Tái hiện được” là tái hiện điều gì?

Có ít nhất ba mức cần phân biệt:

| Mức | Tiêu chí | Ví dụ kiểm tra |
| --- | --- | --- |
| **Chức năng tương đương** | Ứng dụng chạy, healthcheck và các request chính cho kết quả mong đợi | `docker compose up`, `curl`, test tích hợp |
| **Cùng dependency và cấu hình** | Source, phiên bản base image, package, build args và platform đã được kiểm soát | Commit SHA, lockfile, pinned digest, `config` |
| **Trùng byte/digest** | Image/layers/metadata có cùng checksum trong điều kiện build xác định | So sánh digest ở cùng platform/output, kiểm soát timestamp/provenance |

Chỉ cùng `compose.yaml` **chưa đủ** đảm bảo ba mức này. Ví dụ, `FROM node:22-alpine` có thể đổi nội dung khi upstream cập nhật tag. Lệnh `RUN apk add ...` hoặc `npm install` không có lockfile có thể chọn gói khác theo thời gian.

Một lần build ARM64 và một lần AMD64 có thể cho ứng dụng chạy cùng logic, nhưng khác machine code, base layers và image digest. Điều này là **bình thường**.

### 9.1. Những đầu vào cần ghi nhận

| Đầu vào | Rủi ro nếu không kiểm soát | Cách quản lý |
| --- | --- | --- |
| Mã nguồn | Hai máy build commit khác nhau | Ghi commit SHA và kiểm tra working tree |
| Dockerfile và context | Đường dẫn/ignore khác, file nguồn khác | Commit Dockerfile, `.dockerignore`; dùng cùng context |
| Base image | Tag mutable có thể trỏ tới image mới | Pin digest phù hợp, rà soát chính sách cập nhật |
| Dependency | Package mới hoặc lockfile không đồng nhất | Commit lockfile, dùng install chế độ locked/ci |
| Builder/toolchain | Phiên bản Docker/Buildx/SDK khác | Ghi versions, chuẩn hóa runner và toolchain |
| Platform | Laptop ARM64, CI AMD64 | Chọn `platform`/`build.platforms` tường minh |
| Build args | Giá trị build-time khác nhau | Cấp biến có chủ đích, in fingerprint không nhạy cảm |
| Network/registry | Build phụ thuộc nội dung remote thay đổi | Pin nguồn, mirror/registry được quản lý nếu cần |
| Timestamp/metadata | Artifact nhúng thời gian build hoặc build path | Chuẩn hóa timestamp, metadata và các bước đóng gói khi cần reproducibility byte-level |
| Secret | Khác credential hoặc vô tình chép secret vào image | Quản lý theo môi trường; không đưa vào source/image |
| Dữ liệu runtime | Volume DB ở máy dev còn dữ liệu cũ | Seed và reset test data rõ ràng ở CI |

### 9.2. Các thao tác giúp tăng tính tái hiện

- **Pin image:** tag cụ thể giúp dễ đọc; digest giúp xác định nội dung chính xác hơn. Với multi-platform, hiểu quan hệ giữa index digest và manifest từng nền tảng.
- **Lock dependencies:** với Node.js dùng `package-lock.json` và `npm ci`; với Python, Java hay Go có cơ chế pin riêng. Tránh tải “bản mới nhất” mà không có kiểm soát.
- **Kiểm soát build context:** dùng `.dockerignore` để loại log, artifact, cache hoặc file phát sinh khác giữa laptop/CI.
- **Chuẩn hóa builder:** ghi phiên bản Buildx/BuildKit và compiler; thay đổi toolchain có thể làm output khác dù source giống nhau.
- **Cô lập dữ liệu test:** đặt Compose project name riêng cho CI job; bảo đảm named volume không tái dùng dữ liệu từ job cũ.
- **Tách secrets:** dùng secrets của CI và cấp lúc build/runtime theo đúng cơ chế, không lưu trong image.
- **Kiểm tra kết quả:** xác nhận image platform, chạy healthcheck và integration tests, kiểm tra digest nếu quy trình yêu cầu mức tái hiện byte-level.

### 9.3. Cache không phải bằng chứng tái hiện

Build cache giúp tăng tốc. Nhưng một build “cache hit” có thể che đi việc một bước cài dependency sẽ chọn nội dung mới nếu chạy lại. Ngược lại, `--no-cache` không đảm bảo kết quả trùng byte; nó chỉ buộc thực thi lại những bước có thể được cache.

Để điều tra thay đổi nguồn, có thể thử:

~~~bash
docker compose build --no-cache api
~~~

Nếu cần cập nhật base image theo tag đang dùng:

~~~bash
docker compose build --pull api
~~~

Hai tùy chọn phục vụ mục tiêu khác nhau. Khi yêu cầu tái hiện nghiêm ngặt, **pin nguồn và dependency** quan trọng hơn việc luôn xóa cache.

## 10. Đưa các kiểm tra vào pipeline CI

Một pipeline kiểm thử tích hợp nên tách rõ **kiểm tra môi trường**, **build**, **khởi tạo stack**, **kiểm thử hành vi** và **dọn dữ liệu**.

### 10.1. Quy trình đề xuất

1. Checkout đúng commit và xác nhận Docker Engine, Compose, Buildx trên runner.
2. Chọn platform đích của job, chẳng hạn `linux/amd64` cho runner AMD64 và `linux/arm64` cho runner ARM64.
3. Ghi ra log không nhạy cảm: commit, Docker/Compose/Buildx version, Docker context và builder platforms.
4. Cấp `.env` cùng secret demo/CI bằng cơ chế secret của pipeline.
5. Chạy `docker compose config --quiet` để phát hiện lỗi nội suy/cấu trúc.
6. Build API, kiểm tra image OS/ARCH, rồi chạy stack.
7. Chờ healthcheck, gọi endpoint thực tế và kiểm tra kết quả báo platform/kiến trúc.
8. Thu thập log khi thất bại, sau đó dọn project cô lập.

### 10.2. Ví dụ trình tự lệnh cho một CI job Linux

Đây là **khung lệnh minh họa**, giả sử CI đã checkout repo, cấp biến `TARGET_PLATFORM`/`CI_JOB_ID`, chuẩn bị file secret, cấu hình Docker và đặt lệnh tại thư mục dự án:

~~~bash
docker compose version
docker buildx version
docker buildx ls
docker info --format '{{.OSType}}/{{.Architecture}}'

docker compose -p "platform_ci_${CI_JOB_ID}" config --quiet
docker compose -p "platform_ci_${CI_JOB_ID}" build api
docker compose -p "platform_ci_${CI_JOB_ID}" up -d --wait
docker compose -p "platform_ci_${CI_JOB_ID}" ps

curl -fsS http://127.0.0.1:8080/health
~~~

`docker compose up --wait` cần phiên bản Compose hỗ trợ; nếu phiên bản runner không có tùy chọn này, thực hiện cơ chế đợi/health polling có giới hạn của CI. Trong bài demo, API publish cố định cổng 8080 nên **không phù hợp cho nhiều job chạy đồng thời trên cùng một Engine** nếu không thay cổng/thiết kế lại. Để chạy CI song song, có thể không publish cổng host và gọi API qua một container test chung network, hoặc cấp cổng host riêng cho từng job.

Việc đặt `-p` tạo namespace project riêng cho container, network và named volume. Tuy nhiên, **tag image `platform-lab-api:dev` vẫn là tên dùng chung trên cùng Engine**, không tự có namespace theo project nếu trường `image` khai báo cố định. Với runner chia sẻ, dùng tag riêng theo commit/job hoặc builder/cache được tách phù hợp để tránh job ghi đè image tag của nhau.

### 10.3. Mô hình hai job native theo kiến trúc

| CI job | Runner | `TARGET_PLATFORM` | Kết quả cần xác nhận |
| --- | --- | --- | --- |
| `test-amd64` | Linux AMD64 | `linux/amd64` | Image báo `linux/amd64`, API Node báo `linux/x64` |
| `test-arm64` | Linux ARM64 | `linux/arm64` | Image báo `linux/arm64`, API Node báo `linux/arm64` |

Mỗi job có thể chạy cùng bộ test. Đối với phát hành một image tag đa nền tảng, có thể sử dụng builder nhiều node hoặc quy trình tổng hợp các manifest sau khi từng kiến trúc được build, tùy hệ thống CI.

### 10.4. Dọn dẹp có kiểm soát

Ở môi trường **test cô lập và dữ liệu hoàn toàn dùng một lần**, pipeline có thể sử dụng bước cleanup riêng để xóa project, network và cả volume test sau khi thu thập đủ thông tin. Tuy nhiên, hãy xác nhận tên project và Docker context trước khi dọn; không dùng lệnh xóa volume với môi trường chứa dữ liệu cần giữ.

Với dữ liệu dev hoặc database dùng lâu dài, `docker compose down` thông thường giữ named volume. Không dùng `down -v` để sửa lỗi build vì thao tác đó xử lý dữ liệu runtime, không giải quyết Dockerfile, platform hoặc cache.

## 11. Các lỗi thường gặp và cách xác định nguyên nhân

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `exec format error` | Binary hoặc image không tương thích CPU/OS đang thực thi | Inspect image platform, builder target và cấu hình `platform`; build đúng kiến trúc hoặc dùng runtime tương thích |
| `no match for platform in manifest` | Registry image không cung cấp variant được yêu cầu | Kiểm tra manifest với `docker buildx imagetools inspect`; chọn image hỗ trợ platform hoặc đổi chiến lược |
| Builder chỉ báo `linux/amd64` | Builder chưa có khả năng build ARM64 | Kiểm tra `docker buildx ls`, runner native, emulation đã cấu hình và driver |
| Multi-platform build không load được vào local store | Image store/driver không nhận output đa nền tảng | Dùng builder/output phù hợp và push index lên registry khi phát hành |
| Image `linux/arm64` nhưng API báo `x64` | Có thể đang chạy container/image cũ hoặc đọc nhầm platform | Kiểm tra `docker compose ps`, recreate và inspect đúng image/container |
| Build ở laptop được nhưng CI thiếu file | Build context, `.dockerignore` hoặc file không commit vào Git | So sánh commit/source/context và lệnh `COPY` |
| Dependency khác giữa dev và CI | Thiếu lockfile, tag image thay đổi, registry package có phiên bản khác | Pin image/digest và dependency, thống nhất install mode |
| `COPY ... not found` | File ngoài build context hoặc bị ignore | Kiểm tra `build.context` và `.dockerignore`; không cố dùng `../` để vượt context |
| Lệnh `RUN` cross-arch thất bại | Builder không chạy được binary đích hoặc toolchain không cross-compile được | Dùng native runner, emulation phù hợp hoặc stage cross-compile đúng |
| Build image đúng kiến trúc nhưng container lỗi DB | Lỗi runtime ở network, secret, DB readiness hoặc dữ liệu | Kiểm tra `docker compose logs`, `ps`, healthcheck và hostname `db` |
| CI job khác nhau xung đột cổng | Cùng bind một host port dù khác project name | Chọn cổng host riêng hoặc test hoàn toàn trên network nội bộ |
| CI chạy code cũ | Tag image dùng chung bị ghi đè hoặc container chưa recreate | Tag theo commit/job, kiểm tra ID/digest và tạo lại service |
| Local/CI cho digest khác dù cùng source | Khác platform, base, timestamps, build metadata hoặc toolchain | So sánh đầu vào, cùng platform và quy tắc reproducible build trước khi kết luận lỗi |

### Một quy trình điều tra dễ áp dụng

~~~text
docker context show + docker info
                  │
                  ▼
docker buildx ls / inspect
                  │
                  ▼
docker compose config --quiet
                  │
                  ▼
Kiểm tra platform / build.platforms / FROM / COPY
                  │
                  ▼
docker compose build api
                  │
                  ▼
docker image inspect + manifest registry (nếu đã push)
                  │
                  ▼
docker compose up + ps + logs + integration test
~~~

Đừng xử lý sự cố thuộc registry manifest bằng cách thay network Compose; cũng đừng xử lý lỗi `DB_HOST`/secret bằng cách bật emulation. Mỗi triệu chứng thuộc một lớp khác nhau.

## 12. Checklist đánh giá khả năng tái hiện

Trước khi chấp nhận rằng một stack Docker Compose có thể tái hiện giữa laptop và CI, hãy kiểm tra:

| Câu hỏi | Bằng chứng nên lưu |
| --- | --- |
| Source code và Dockerfile đúng commit chưa? | Commit SHA, trạng thái repository và tệp build liên quan |
| Context có đủ đúng file không? | `build.context`, `.dockerignore`, danh sách nguồn `COPY` |
| Base image có bất biến không? | Digest/index digest đã xác minh hoặc chính sách tag cụ thể |
| Dependency có khóa phiên bản không? | Lockfile và lệnh cài đặt deterministic |
| Builder/toolchain đã được ghi nhận? | Docker/Compose/Buildx và compiler version |
| Platform đích đã khai báo? | `platform` và `build.platforms` nếu có |
| Registry manifest đúng platform? | `docker buildx imagetools inspect` sau push |
| Container đang chạy đúng kiến trúc? | `docker image inspect`, lệnh runtime trong container |
| Cấu hình runtime và secret đã cấp đúng? | `docker compose config` và health/test thực tế; không in giá trị secret |
| Dữ liệu test có bị lẫn với lần trước không? | Project name, volume lifecycle, seed/reset plan |
| Cần trùng byte/digest hay chỉ tương đương chức năng? | Tiêu chí chấp nhận được thống nhất trước khi so sánh |

Checklist này giúp xác định một kết luận cụ thể: **image đúng nền tảng**, **stack chạy được trên CI**, hay **output có khả năng tái tạo chặt chẽ**. Ba kết luận có mức yêu cầu chứng cứ khác nhau.

## 13. Câu hỏi tự kiểm tra và bài tập

**Bài 1 — Đọc đúng nền tảng.** Máy ARM64 chạy Docker Desktop, nhưng container Node báo `process.arch === "x64"`. Điều này chứng minh điều gì về tiến trình đang chạy? Có thể suy ra CPU host là AMD64 không? Hãy chỉ ra lệnh kiểm tra Engine, builder và container riêng.

**Bài 2 — Phân biệt hai khóa.** Cho cấu hình:

~~~yaml
services:
  api:
    platform: linux/amd64
    build:
      context: ./api
      platforms:
        - linux/amd64
        - linux/arm64
~~~

Giải thích ý nghĩa của `platform` và `build.platforms`. Có thể dùng cấu hình này để build một image index đa nền tảng không? Điều kiện gì cần kiểm tra ở builder và output?

**Bài 3 — Manifest không phù hợp.** Một image registry chỉ chứa `linux/amd64`, trong khi service yêu cầu `linux/arm64`. Dự đoán loại lỗi, chỉ ra cách xem manifest và hai lựa chọn khắc phục có căn cứ.

**Bài 4 — Truy vết local/CI.** Build stack ở mục 6 trên một host AMD64 rồi trên runner ARM64. Thu thập `docker info`, `docker buildx inspect`, `docker image inspect` và kết quả `/`. Lập bảng đối chiếu nền tảng đích và `process.arch`. Khi nào hai image có thể khác digest nhưng vẫn là kết quả đúng?

**Bài 5 — Cùng source, khác dependency.** Dockerfile dùng `FROM node:22-alpine` và `RUN npm install` không có lockfile. Nêu ít nhất ba nguyên nhân khiến image build lại sau một tháng khác image cũ; đề xuất thay đổi để tăng khả năng tái hiện.

**Bài 6 — Chiến lược CI.** Thiết kế hai job test cho `linux/amd64` và `linux/arm64`. Chỉ rõ cách đặt `TARGET_PLATFORM`, xác nhận platform, chạy healthcheck và tránh xung đột project/cổng trên Engine chia sẻ.

**Bài 7 — Cross-compile.** Trong mẫu Go ở mục 8, giải thích vì sao stage compile dùng `FROM --platform=$BUILDPLATFORM` còn compiler dùng `GOOS`/`GOARCH` từ target. Điều gì có thể xảy ra nếu Dockerfile hard-code `FROM --platform=linux/amd64` cho mọi stage?

**Bài 8 — Phát hành multi-platform.** Viết một file override khai báo `build.platforms` cho cả AMD64 và ARM64, đặt `image` theo một tag CI. Nêu các bước cần xác nhận trước khi push và dùng lệnh gì để kiểm tra registry có đủ hai variants.

**Tiêu chí hoàn thành:** Bạn phân biệt được host/builder/image/container platform; kiểm tra được Buildx và nền tảng image; build và chạy được stack phù hợp trên môi trường sẵn có; nêu rõ những đầu vào cần khóa để CI tái hiện cùng hành vi; và biết rằng “chạy giống nhau” khác với “digest image giống nhau”.

## Kết luận

Docker Compose cho phép khai báo **service platform** và **build platforms**, nhưng kết quả đúng còn phụ thuộc Docker Engine, BuildKit/Buildx, base image, runtime và cấu hình CI. Một build đáng tin cậy cần trả lời được: *nó được build từ nguồn nào, trên builder nào, cho kiến trúc nào, bằng dependency nào và đã được kiểm chứng ra sao?* Khi khóa những đầu vào quan trọng, kiểm tra manifest/kiến trúc thực tế, chạy healthcheck và kiểm thử tích hợp, nhóm phát triển có thể vận hành stack nhiều container trên laptop và CI theo cách có thể giải thích, lặp lại và xử lý sự cố có cơ sở.
