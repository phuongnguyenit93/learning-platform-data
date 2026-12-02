# Khai báo build context và đường dẫn Dockerfile trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Xây dựng image  
> **Bài học:** Khai báo build context và đường dẫn Dockerfile

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích Docker **build context** là gì và vì sao nó quyết định tệp nào có thể được đưa vào image.
2. Khai báo `build: ./app` và dạng đầy đủ `build.context`/`build.dockerfile` trong một service của `compose.yaml`.
3. Phân biệt đường dẫn tương đối của **context**, **Dockerfile** và nguồn của lệnh **`COPY`/`ADD`**.
4. Tổ chức dự án một hoặc nhiều service có Dockerfile ở những vị trí khác nhau mà vẫn dễ tái tạo.
5. Sử dụng `.dockerignore`, cache và các lệnh `docker compose build`, `docker compose up --build`, `docker compose config` để kiểm tra quá trình build.
6. Chẩn đoán các lỗi như Dockerfile không tìm thấy, file nằm ngoài context, cache khiến thay đổi chưa xuất hiện, và nhầm giữa biến build-time với runtime.

## 1. Tại sao Docker Compose cần `build`?

Docker Compose quản lý ứng dụng nhiều container. Một stack có thể gồm:

- `api`: mã nguồn của nhóm, cần **build image riêng**.
- `db`: PostgreSQL dùng một image có sẵn.
- `worker`: chương trình xử lý nền, cũng có thể cần build.
- `proxy`: reverse proxy dùng image sẵn hoặc image có cấu hình riêng.

Mỗi service có thể khai báo `image` để dùng image đã tồn tại hoặc `build` để chỉ cho Compose cách tạo image từ mã nguồn và Dockerfile. Compose điều phối các service, network, volume, biến môi trường, secret và healthcheck; phần `build` cung cấp **image chạy ứng dụng** trước khi container được tạo.

Ví dụ:

~~~yaml
services:
  api:
    build: ./api
    ports:
      - "127.0.0.1:8080:3000"

  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
~~~

Ở đây, Compose cần build image của `api` từ thư mục `./api`, còn service `db` sử dụng image `postgres:17-alpine` từ registry hoặc cache cục bộ.

### Phân biệt bốn đối tượng

| Đối tượng | Chức năng | Ví dụ |
| --- | --- | --- |
| **Build context** | Tập file và thư mục có thể cung cấp cho quá trình build | `./api` |
| **Dockerfile** | Công thức tạo image, gồm `FROM`, `WORKDIR`, `COPY`, `RUN`, `CMD`... | `./api/Dockerfile` |
| **Image** | Kết quả build, chứa filesystem và metadata để chạy chương trình | `compose-build-lab-api:dev` |
| **Container** | Thực thể được chạy từ image, có network, volume và env riêng | Container service `api` |

**Build không phải chạy container.** Lệnh `docker compose build` chuẩn bị image; `docker compose up` tạo và vận hành container. Việc build thành công chưa chứng minh API kết nối database, secret được cấp đúng hoặc healthcheck báo healthy.

## 2. Build context là gì?

**Build context** là nguồn nội dung mà Docker builder được phép đọc để thực hiện build, thường là một thư mục trong máy chứa source code. Khi gặp:

~~~dockerfile
COPY package.json ./
COPY src/ ./src/
~~~

builder tìm `package.json` và `src/` **từ gốc build context**, chứ không mặc nhiên từ thư mục chứa Dockerfile.

Ví dụ:

~~~text
compose-build-lab/
├── compose.yaml
└── api/
    ├── Dockerfile
    ├── package.json
    └── src/
        └── server.js
~~~

Nếu Compose khai báo:

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

thì gốc context là `compose-build-lab/api`. Tại bước `COPY package.json ./`, builder lấy file `compose-build-lab/api/package.json`; với `COPY src/ ./src/`, builder lấy thư mục `compose-build-lab/api/src`.

### Tại sao lựa chọn context quan trọng?

1. **Đúng nội dung:** `COPY` chỉ lấy được những file thuộc context hoặc một nguồn build được cho phép khác.
2. **Hiệu năng:** context quá lớn khiến builder phải xử lý nhiều dữ liệu không cần thiết, dù BuildKit có các tối ưu về truyền dữ liệu.
3. **Bảo vệ thông tin:** file bí mật không nên nằm trong context nếu không phục vụ build; `.dockerignore` giúp loại các file không cần thiết khỏi context.
4. **Cache:** thay đổi các file nằm trong những nguồn của lệnh `COPY`/`RUN` có thể khiến các bước build liên quan phải thực hiện lại.
5. **Khả năng tái tạo:** nhóm và CI cần thấy cùng cấu trúc nguồn và tệp khóa dependency để tạo image nhất quán.

**Không chọn context là cả repository chỉ vì Dockerfile nằm ở thư mục gốc.** Hãy chọn phạm vi file mà từng image thực sự cần, sau đó đặt Dockerfile phù hợp với phạm vi ấy.

## 3. Cú pháp `build` dạng ngắn và dạng đầy đủ

### 3.1. Dạng ngắn

~~~yaml
services:
  api:
    build: ./api
~~~

Đường dẫn `./api` là build context. Builder sẽ sử dụng Dockerfile mặc định của context, thường là file tên `Dockerfile` ở gốc `./api`.

Dạng ngắn phù hợp khi Dockerfile nằm ngay ở gốc context và không cần thêm tùy chọn build.

### 3.2. Dạng đầy đủ

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

Đây là một cách diễn đạt tương ứng với ví dụ ngắn nếu `./api/Dockerfile` là file mặc định. Dạng đầy đủ cho phép chọn Dockerfile khác và khai báo các tùy chọn build:

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile.dev
      args:
        APP_MODE: development
      target: runtime
~~~

Đoạn trên chỉ mang tính **minh họa cấu trúc**: file `Dockerfile.dev` phải tồn tại, Dockerfile phải có stage tên `runtime` nếu dùng `target: runtime`, và `APP_MODE` chỉ có tác dụng khi Dockerfile sử dụng `ARG APP_MODE`.

### So sánh

| Khai báo | Gốc context | Dockerfile được chọn |
| --- | --- | --- |
| `build: .` | Thư mục project | `Dockerfile` mặc định trong context |
| `build: ./api` | `./api` | `./api/Dockerfile` |
| `build: { context: ./api, dockerfile: Dockerfile.dev }` | `./api` | `./api/Dockerfile.dev` |
| `build: { context: ., dockerfile: docker/api.Dockerfile }` | Thư mục project | `./docker/api.Dockerfile` |
| `build: { context: ./api, dockerfile: ../docker/api.Dockerfile }` | `./api` | File `docker/api.Dockerfile` bên cạnh thư mục `api` theo đường dẫn tương đối từ context |

**Quy tắc quan trọng:** `context` (với đường dẫn thư mục tương đối) được Compose phân giải theo **thư mục cơ sở của project/Compose file**; còn `dockerfile` được phân giải **tương đối với build context**. Không lấy thư mục chứa Dockerfile làm gốc của các nguồn `COPY`.

Trong cấu hình nhiều file `-f`, các đường dẫn tương đối thông thường được phân giải dựa theo **file Compose đầu tiên**, trừ khi có thay đổi thích hợp qua `--project-directory`. Vì vậy khi ghép file override, cần xem kết quả `docker compose config` trước khi build.

## 4. Đường dẫn `context`, `dockerfile` và `COPY`: ba hệ quy chiếu

Giả sử repo như sau:

~~~text
my-project/
├── compose.yaml
├── docker/
│   └── api.Dockerfile
├── api/
│   ├── package.json
│   └── server.js
└── secrets/
    └── db_password.txt
~~~

### Trường hợp A: context nằm ở thư mục `api`

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: ../docker/api.Dockerfile
~~~

Lúc này:

- Compose lấy context từ `my-project/api`.
- Compose tìm Dockerfile theo đường dẫn `../docker/api.Dockerfile` **tính từ `my-project/api`**.
- Một lệnh trong Dockerfile như `COPY package.json ./` lấy `my-project/api/package.json`.
- Một lệnh `COPY ../secrets/db_password.txt ...` là sai hướng: nội dung `../secrets` nằm ngoài context và không được builder truy cập như nguồn `COPY` thông thường.

Tệp Dockerfile **có thể nằm ngoài context**, nếu toolchain chấp nhận đường dẫn Dockerfile mà bạn chỉ định. Nhưng điều đó **không mở rộng** phạm vi `COPY`. Đây là bẫy thường gặp nhất khi chuyển Dockerfile sang thư mục dùng chung.

### Trường hợp B: context là toàn repo

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: docker/api.Dockerfile
~~~

Giờ gốc của nguồn `COPY` là `my-project`. Muốn sao chép `api/package.json` vào image, Dockerfile phải viết:

~~~dockerfile
WORKDIR /app
COPY api/package.json ./
COPY api/server.js ./
~~~

Nếu trước đó Dockerfile dùng `COPY package.json ./`, lệnh này **không còn đúng** vì builder sẽ tìm file ở gốc repo. Trong trường hợp B, thư mục `secrets` cũng có thể nằm trong context trừ khi được loại trừ qua `.dockerignore`; tuy nhiên không nên `COPY` secret vào image.

### Trường hợp C: Dockerfile nằm ngay trong context

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

Dockerfile ở `api/Dockerfile`. Có thể dùng:

~~~dockerfile
WORKDIR /app
COPY package.json ./
COPY server.js ./
~~~

Đây thường là lựa chọn dễ bảo trì nhất cho service độc lập có đầy đủ source nằm trong `api`.

### Một sơ đồ để ghi nhớ

~~~mermaid
flowchart TB
    C["Compose file trong project"] -->|"build.context: ./api"| B["Gốc build context: api/"]
    C -->|"build.dockerfile: ../docker/api.Dockerfile"| D["Đường dẫn Dockerfile: docker/api.Dockerfile"]
    D -->|"COPY package.json ."| B
    B --> P["api/package.json"]
    B --> S["api/server.js"]
    X["secrets/ bên ngoài context"] -.->|"Không thể COPY trực tiếp bằng ../"| D
~~~

Trong sơ đồ, mũi tên `COPY` chỉ ý nghĩa tìm tệp nguồn: builder dùng **gốc context**, bất kể Dockerfile nằm ở đâu.

## 5. `.dockerignore`: kiểm soát file đi vào context

Tạo file `.dockerignore` ở **gốc build context** để loại những nội dung không cần đưa vào quá trình build.

Ví dụ nếu context là `./api`, đặt `api/.dockerignore`:

~~~dockerignore
node_modules
npm-debug.log
.git
.env
*.pem
secrets/
dist/
coverage/
~~~

Các mẫu trong `.dockerignore` được dùng để loại file khỏi context, giúp tránh sao chép dữ liệu phát triển hoặc secret không cần thiết và giảm chi phí xử lý context.

**Phải đặt đúng chỗ:** Nếu context là `./api`, file `.dockerignore` ở thư mục gốc repo không phải file mặc định điều khiển context `./api`. Nếu context là `.`, file `.dockerignore` ở gốc repo sẽ được áp dụng.

Docker cũng hỗ trợ quy tắc ignore riêng theo Dockerfile trong những cấu hình phù hợp, với tên dạng `Dockerfile.dev.dockerignore` đặt cạnh Dockerfile; không cần tính năng này cho ví dụ cơ bản. Hãy nắm quy tắc context trước.

### `.dockerignore` khác `.gitignore`

| File | Bộ phận sử dụng | Mục đích |
| --- | --- | --- |
| `.gitignore` | Git | Tránh theo dõi/commit file vào repository |
| `.dockerignore` | Docker builder | Tránh đưa file vào build context |
| `compose.yaml` | Compose | Khai báo service và cách build/chạy container |

Một file đã nằm trong `.gitignore` **không tự động** bị loại khỏi Docker build context. Hãy quản lý cả hai nơi theo nhu cầu. Ngược lại, loại file khỏi context không có nghĩa file đó được bảo vệ hay mã hóa trên host.

### Đừng đưa secret vào image

Nếu Dockerfile có:

~~~dockerfile
COPY .env /app/.env
~~~

mật khẩu và token trong `.env` có thể nằm trong layer của image và bị lộ khi chia sẻ image. Đối với secrets dùng lúc chạy, hãy cấp qua Compose `secrets` hoặc cơ chế secret của môi trường. Với bí mật **cần thiết trong lúc build**, phải dùng cơ chế build secrets/SSH mount phù hợp của builder thay vì `ARG` hay `COPY`.

## 6. Thực hành đầy đủ: build API và chạy cùng PostgreSQL

Ví dụ này minh họa cách Compose build **một service từ source** và chạy cùng một service dùng **image có sẵn**. API Node.js truy vấn PostgreSQL để chứng minh image được build có thể tham gia network Compose, nhận secret runtime và đáp ứng healthcheck.

### 6.1. Cấu trúc project

~~~text
compose-build-lab/
├── compose.yaml
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── package.json
│   └── server.js
└── secrets/
    └── db_password.txt
~~~

Để tránh giữ mật khẩu trong Git, tạo `.gitignore` ở gốc:

~~~gitignore
secrets/
.env
~~~

Tạo secret dành riêng cho môi trường demo.

**Bash/Zsh:**

~~~bash
mkdir -p compose-build-lab/api compose-build-lab/secrets
cd compose-build-lab
printf '%s' 'local-demo-change-me' > secrets/db_password.txt
~~~

**PowerShell:**

~~~powershell
New-Item -ItemType Directory -Force -Path compose-build-lab\api | Out-Null
New-Item -ItemType Directory -Force -Path compose-build-lab\secrets | Out-Null
Set-Location compose-build-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-demo-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Đây là mật khẩu minh họa để chạy cục bộ. Không dùng lại cho hệ thống thật và không commit file secret.

### 6.2. `compose.yaml`

~~~yaml
name: compose_build_lab

services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: compose-build-lab-api:dev
    ports:
      - "127.0.0.1:8080:3000"
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_USER: app
      DB_NAME: appdb
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "require('node:http').get('http://127.0.0.1:3000/health', r => process.exit(r.statusCode === 200 ? 0 : 1)).on('error', () => process.exit(1))"
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 15s

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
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
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Đọc các phần liên quan tới bài:

- `build.context: ./api`: chỉ cấp nội dung `api/` cho quá trình build image API.
- `build.dockerfile: Dockerfile`: tìm `api/Dockerfile`, tính từ context.
- `image: compose-build-lab-api:dev`: tên/tag image kết quả mà Compose có thể sử dụng cho service. Khi kết hợp `build` và `image`, hành vi pull/build còn phụ thuộc `pull_policy` và lệnh gọi; dùng `docker compose build api` để chủ động build từ source.
- `db.image: postgres:17-alpine`: PostgreSQL được chạy từ image có sẵn, không cần Dockerfile trong project.
- `ports`: API công bố cổng 8080 trên loopback host, còn container lắng nghe cổng 3000.
- `DB_HOST: db`: API truy cập database qua tên service trong network `backend`; `localhost` bên trong API không phải PostgreSQL.
- `secrets`: mật khẩu được cấp dưới dạng tệp runtime tại `/run/secrets/db_password` cho cả API và database.
- `depends_on` với `service_healthy`: Compose đợi healthcheck DB báo healthy trước khi khởi tạo API, nhưng ứng dụng vẫn phải xử lý sự cố DB sau khi đã chạy.
- `db_data`: named volume giữ dữ liệu PostgreSQL khi container được tạo lại.

### 6.3. `api/Dockerfile`

~~~dockerfile
FROM node:22-alpine

WORKDIR /app

COPY package.json ./
RUN npm install --omit=dev --no-audit --no-fund

COPY server.js ./

USER node
EXPOSE 3000

CMD ["node", "server.js"]
~~~

Trong Dockerfile:

1. `FROM` chọn base image Node.js.
2. `WORKDIR /app` xác định thư mục làm việc bên trong image.
3. `COPY package.json ./` sao chép từ **gốc build context `api/`** vào `/app`.
4. `RUN npm install` cài dependency tại build-time.
5. `COPY server.js ./` đưa mã nguồn vào image.
6. `USER node` chạy tiến trình bằng tài khoản không phải root.
7. `EXPOSE 3000` là metadata về cổng mà ứng dụng dự kiến lắng nghe; **không tự publish cổng** ra máy host.
8. `CMD` là lệnh mặc định khi container được chạy.

Dockerfile tách `COPY package.json` và `COPY server.js` để bước cài dependency có cơ hội tái sử dụng cache khi mã ứng dụng thay đổi nhưng dependency chưa đổi.

**Để tái tạo dependency chính xác trong dự án thật**, hãy commit `package-lock.json` và dùng `COPY package*.json ./` kết hợp `RUN npm ci --omit=dev`. Ví dụ nhập môn này dùng `npm install` để có thể chạy chỉ với các file đã liệt kê.

### 6.4. `api/package.json`

~~~json
{
  "name": "compose-build-lab-api",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "start": "node server.js"
  },
  "dependencies": {
    "pg": "8.13.1"
  }
}
~~~

Thư viện `pg` cung cấp PostgreSQL client cho Node.js. Tất cả dependency này được cài **trong quá trình build image**, không cần cài Node.js trực tiếp trên máy host để chạy API.

### 6.5. `api/server.js`

~~~javascript
const fs = require('node:fs');
const http = require('node:http');
const { Pool } = require('pg');

const pool = new Pool({
  host: process.env.DB_HOST,
  port: Number(process.env.DB_PORT || 5432),
  user: process.env.DB_USER,
  database: process.env.DB_NAME,
  password: fs.readFileSync(process.env.DB_PASSWORD_FILE, 'utf8').trim(),
  connectionTimeoutMillis: 3000
});

const server = http.createServer(async (req, res) => {
  try {
    if (req.url === '/health') {
      await pool.query('SELECT 1');
      res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8' });
      res.end('ok');
      return;
    }

    if (req.url === '/') {
      const result = await pool.query('SELECT NOW() AS db_time');
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({
        service: 'api',
        db_time: result.rows[0].db_time
      }));
      return;
    }

    res.writeHead(404);
    res.end('Not found');
  } catch (error) {
    console.error('Database error:', error.message);
    res.writeHead(503);
    res.end('Database unavailable');
  }
});

server.listen(3000, '0.0.0.0', () => {
  console.log('API listening on :3000');
});

process.on('SIGTERM', () => {
  server.close(() => {
    pool.end().then(() => process.exit(0)).catch(() => process.exit(1));
  });
});
~~~

Đoạn API này có hai endpoint:

- `/` truy vấn `SELECT NOW()` trong PostgreSQL và trả JSON.
- `/health` truy vấn `SELECT 1` rồi trả `ok` nếu database hoạt động; nếu truy vấn lỗi, trả HTTP 503.

Nhờ vậy, sau khi build image từ `api/`, ta kiểm tra được **code + dependency + kết nối service + secret runtime** trong một stack.

### 6.6. `api/.dockerignore`

~~~dockerignore
node_modules
npm-debug.log
.env
secrets/
coverage/
dist/
.git
~~~

Vì context là `./api`, file này điều khiển những thứ bị loại trong thư mục `api/`. Thư mục `secrets/` ở **gốc project** vốn đã nằm ngoài context, nên không được gửi cho builder ngay từ đầu. Dòng `secrets/` trong `api/.dockerignore` giúp ngăn việc vô tình thêm một thư mục secrets **bên trong api/** vào context sau này.

### 6.7. Build và chạy

Trong thư mục `compose-build-lab`:

~~~bash
docker compose config --quiet
docker compose build api
docker compose up -d
docker compose ps
docker compose logs --tail=50 api
~~~

Giải thích:

- `config --quiet` kiểm tra cấu hình Compose đọc được; lệnh này **không chạy Dockerfile**.
- `build api` chủ động build image của service `api` từ source, sử dụng `context` và `dockerfile` đã khai báo.
- `up -d` tạo và khởi động cả `api` và `db`. Service `db` dùng image có sẵn; `api` chạy từ image đã build.
- `ps` cho biết trạng thái container và healthcheck.
- `logs` hỗ trợ chẩn đoán lỗi build đã qua nhưng ứng dụng chưa chạy đúng.

Để buộc Compose build lại các service có `build` trong một lệnh khi khởi chạy:

~~~bash
docker compose up -d --build
~~~

Khi sửa `server.js`, cần **build lại image** vì ví dụ dùng `COPY` tại build-time, không bind mount source code. Chỉ khởi động lại container chưa chắc đưa code mới vào image cũ.

Kiểm tra từ host:

~~~bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
~~~

Ví dụ JSON trả về từ `/`:

~~~json
{
  "service": "api",
  "db_time": "2026-11-30T09:00:00.000Z"
}
~~~

Thời điểm `db_time` là dữ liệu PostgreSQL trả về lúc truy vấn nên thay đổi theo thời gian.

Dọn container và network sau bài:

~~~bash
docker compose down
~~~

`down` mặc định **giữ named volume** `db_data`. Không dùng `down -v` khi còn cần dữ liệu; tùy chọn đó có thể xóa named volume của project.

## 7. Cấu trúc nhiều image: build context riêng cho từng service

Trong repo nhiều thành phần, mỗi service có thể có context và Dockerfile riêng:

~~~text
workspace/
├── compose.yaml
├── services/
│   ├── api/
│   │   ├── Dockerfile
│   │   └── ...
│   └── worker/
│       ├── Dockerfile
│       └── ...
└── docker/
    └── proxy.Dockerfile
~~~

~~~yaml
services:
  api:
    build:
      context: ./services/api
      dockerfile: Dockerfile

  worker:
    build:
      context: ./services/worker
      dockerfile: Dockerfile

  proxy:
    build:
      context: .
      dockerfile: docker/proxy.Dockerfile
~~~

- `api` chỉ thấy file trong `services/api` thông qua context của nó.
- `worker` chỉ thấy file trong `services/worker`.
- `proxy` có context là cả repo; các lệnh `COPY` trong `docker/proxy.Dockerfile` phải dùng đường dẫn **tính từ root workspace**, chẳng hạn `COPY docker/nginx.conf ...` nếu file đó thực sự tồn tại.

**Lưu ý:** snippet này mô tả vị trí build, không phải một stack thực thi hoàn chỉnh: các Dockerfile và file nguồn phải tồn tại. Các service có thể thêm `networks`, `volumes`, `environment`, `secrets` và `healthcheck` theo nhu cầu.

### Khi nhiều service cần thư viện chung

Nếu `api` và `worker` cùng dùng thư viện ở `packages/common`, bạn cần chọn chiến lược rõ ràng:

1. Dùng context ở cấp repo để cả hai image có thể truy cập `packages/common`; viết `COPY` theo đường dẫn từ repo và dùng `.dockerignore` phù hợp.
2. Đóng gói thư viện chung thành package/dependency có phiên bản rồi cài trong mỗi image.
3. Trong môi trường builder hỗ trợ, cân nhắc **additional build contexts** có tên rõ ràng, thay vì mở rộng toàn bộ context chính.

Không sử dụng `COPY ../packages/common ...` để vượt ra khỏi context: đó không phải đường tắt hợp lệ. Khi context chung là cả repo, bạn cần cẩn thận tránh đưa dữ liệu của những service khác và secret vào quá trình build.

### Chọn context theo nhu cầu

| Tình huống | Context phù hợp | Lý do |
| --- | --- | --- |
| API độc lập trong `api/` | `./api` | Phạm vi nhỏ, dễ hiểu, dễ cache |
| Worker độc lập trong `worker/` | `./worker` | Tránh gửi mã không liên quan |
| Image cần file chung ở repo | `.` hoặc nguồn context bổ sung | Cho phép Dockerfile truy cập đúng tập file cần thiết |
| Dockerfile đặt trong `docker/`, source trong `api/` | `./api` và `dockerfile: ../docker/api.Dockerfile` | Có thể quản lý Dockerfile tập trung mà không mở context toàn repo |
| Source chỉ tồn tại ngoài máy builder | Git/remote context nếu workflow hỗ trợ | Cần xác định rõ version/commit để tái tạo |

Không có một context tốt nhất cho mọi dự án. Tiêu chí là **đủ file cần thiết, ít file thừa, rõ đường dẫn và dễ tái tạo**.

## 8. `image` kết hợp `build`: tên image, chính sách pull và build

Một service có thể khai báo đồng thời:

~~~yaml
services:
  api:
    image: example-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

- `build` mô tả **cách tạo image từ source**.
- `image` cung cấp **tên/tag image** cho service khi build và chạy.
- Việc Compose có pull image hay build phụ thuộc lệnh và `pull_policy`. Đừng giả định chỉ cần có `build` thì mọi lần `up` đều tự build lại source mới.

Các thao tác chủ động:

~~~bash
docker compose build api
docker compose up -d api
~~~

hoặc:

~~~bash
docker compose up -d --build api
~~~

Nếu cần cập nhật base image khi build, có thể dùng:

~~~bash
docker compose build --pull api
~~~

Tùy chọn `--pull` yêu cầu builder cố gắng lấy các base image mới hơn theo tag; việc dùng image tag không đổi vẫn có thể nhận nội dung khác nếu tag được cập nhật. Để build nghiêm ngặt và kiểm soát supply chain, có thể pin base image theo digest đã được kiểm thử.

### Không nhầm `build.args` với biến runtime

~~~yaml
services:
  api:
    build:
      context: ./api
      args:
        APP_VERSION: "1.2.3"
    environment:
      APP_ENV: development
~~~

- `args` truyền tham số cho Dockerfile `ARG APP_VERSION` lúc **build image**.
- `environment` cấp biến cho tiến trình trong container lúc **runtime**.

Nếu Dockerfile không tham chiếu `ARG APP_VERSION`, build arg không làm thay đổi hành vi của image. Nếu ứng dụng cần `APP_VERSION` khi chạy, cần thiết kế cách chuyển nó thành image metadata hoặc biến runtime có chủ đích.

**Không truyền mật khẩu hay access token qua `build.args`.** Giá trị có thể bị ghi lại trong metadata hoặc dấu vết build. Dùng build secrets với BuildKit cho secret chỉ cần trong lúc build; dùng Compose runtime secrets cho secret chỉ cần trong container đang chạy.

## 9. Build cache, dependency và tái tạo kết quả

Khi chạy `docker compose build`, builder có thể dùng cache của các bước trước để không làm lại toàn bộ. Thứ tự lệnh trong Dockerfile ảnh hưởng mức độ tái sử dụng cache.

Ví dụ Node.js:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json ./
RUN npm install --omit=dev --no-audit --no-fund

COPY server.js ./
CMD ["node", "server.js"]
~~~

- Thay `server.js` thường chỉ khiến các bước sau lệnh `COPY server.js` phải cập nhật.
- Thay `package.json` có thể khiến bước cài dependencies chạy lại.
- Thay base image `node:22-alpine` hoặc ép pull image mới có thể ảnh hưởng nhiều lớp cache hơn.

Với dự án có lockfile, khuyến nghị:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY server.js ./
USER node
CMD ["node", "server.js"]
~~~

`npm ci` sử dụng lockfile để cài đặt dependency nhất quán hơn. File `package-lock.json` phải tồn tại trong context; nếu không, bước `COPY` thất bại.

### Khi nào dùng `--no-cache`?

~~~bash
docker compose build --no-cache api
~~~

Lệnh này yêu cầu không dùng cache build cho `api`, hữu ích khi điều tra lỗi do cache. Nhưng nó không tự sửa lỗi path, cũng không tự bảo đảm dùng base image mới nhất. Nếu cần kiểm tra cập nhật base image, cân nhắc `--pull` cùng các kiểm soát phiên bản phù hợp.

### Build context và tính tái tạo trong CI

Đối với pipeline kiểm thử tích hợp:

- Commit `compose.yaml`, Dockerfile và dependency lockfile vào Git.
- Pin phiên bản image, hoặc digest khi cần mức tái tạo cao.
- Dùng `.dockerignore` để ngăn dữ liệu thừa và file nhạy cảm trong context.
- Chọn tên project riêng khi chạy nhiều stack cùng Engine; tách host port hoặc dùng mạng nội bộ.
- Đảm bảo secret được cung cấp qua CI secrets, không đi vào image.
- Chạy `docker compose config --quiet`, build image rồi kiểm thử service/healthcheck thật. Build thành công không thay cho test tích hợp.

## 10. Kiểm tra đúng đường dẫn trước khi build

### 10.1. `docker compose config` kiểm tra cấu hình

~~~bash
docker compose config --quiet
docker compose config
~~~

`config --quiet` phát hiện nhiều lỗi về cấu trúc Compose và nội suy biến. `config` hiển thị cấu hình được Compose chuẩn hóa, giúp quan sát `build.context` và `build.dockerfile` mà Compose đọc. Lưu ý đầu ra có thể chứa các giá trị cấu hình nhạy cảm nếu dự án đặt chúng trực tiếp trong environment.

**Giới hạn:** `config` không nhất thiết kiểm tra mọi file `COPY`, nội dung Dockerfile hay việc registry có thể truy cập. Cần chạy build thật để phát hiện những lỗi ở giai đoạn builder.

### 10.2. Build từng service và quan sát log

~~~bash
docker compose build api
docker compose build --progress=plain api
~~~

Tùy chọn `--progress=plain` (khi được builder hỗ trợ) giúp hiện log theo bước rõ hơn để xác định lệnh `COPY` hoặc `RUN` nào đang thất bại. Nếu Compose/plugin của bạn không nhận tùy chọn, dùng `docker compose build api` và xem output mặc định.

Các thông tin hữu ích:

| Dấu hiệu trong log | Gợi ý điều tra |
| --- | --- |
| Không tìm thấy Dockerfile | Kiểm tra `dockerfile` tương đối với `context` |
| `COPY ... not found` | Tìm file theo **gốc context**, kiểm tra `.dockerignore` |
| Build context quá lớn | Context có quá nhiều file; cần thu nhỏ hoặc điều chỉnh `.dockerignore` |
| `RUN npm ci` thất bại | Lockfile không tồn tại/không khớp hoặc lỗi mạng/dependency |
| Pull base image thất bại | Tag, registry, DNS, proxy hoặc quyền truy cập registry |
| Code đổi nhưng container chưa đổi | Image chưa build lại hoặc container vẫn dùng image cũ |

### 10.3. Xác định project và Docker context

~~~bash
docker context show
docker compose config --services
docker compose ps
~~~

Docker context quyết định Engine hiện hành. Nếu CLI kết nối đến Engine từ xa, file source của **local build context** được Compose/builder xử lý và truyền theo cơ chế build, còn bind mount lúc runtime lại chịu các ràng buộc của Engine nơi container chạy. Không nên lấy kết quả `ls` trên laptop để kết luận một đường dẫn runtime bind mount có trên máy Engine từ xa.

## 11. Những lỗi phổ biến về `context` và `dockerfile`

| Lỗi / triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `failed to read dockerfile` / `no such file or directory` | `dockerfile` trỏ sai, tưởng đường dẫn tương đối từ `compose.yaml` | Tính đường dẫn Dockerfile **từ context**, xác nhận file có thật |
| `COPY ... not found` hoặc `failed to calculate checksum` | File không nằm trong context hoặc bị `.dockerignore` loại | Kiểm tra gốc context, đường dẫn `COPY` và quy tắc ignore |
| `COPY ../shared ...` không hoạt động | Cố lấy file nằm ngoài context | Chuyển context lên phạm vi thích hợp hoặc dùng cơ chế additional context hợp lệ |
| Build gửi quá nhiều dữ liệu | Dùng `context: .` cho cả repo có log, artifact, dependency | Thu nhỏ context và thêm `.dockerignore` |
| Chuyển context từ `./api` sang `.` làm build lỗi | Các lệnh `COPY` vẫn dùng đường dẫn cũ | Viết lại nguồn `COPY` theo **context mới** |
| Có `Dockerfile.dev` nhưng builder vẫn dùng `Dockerfile` | Chưa khai báo `dockerfile: Dockerfile.dev` | Chọn Dockerfile rõ ràng trong long syntax |
| `npm ci` báo thiếu lockfile | Chưa có `package-lock.json` hoặc ignore nhầm | Tạo/commit lockfile, đảm bảo nằm trong context |
| Thay source nhưng API vẫn cũ | Container chạy image chưa build lại hoặc không mount code | Dùng `docker compose up -d --build`; kiểm tra image và service |
| API build được nhưng không kết nối DB | Lỗi runtime: hostname, secret, healthcheck, network | Kiểm tra `docker compose logs`, `ps`, `DB_HOST: db` và secret |
| Build arg không xuất hiện trong container | `ARG` chỉ có hiệu lực build-time | Khai báo runtime `environment` hoặc thiết kế chuyển giá trị có chủ đích |
| Image chứa file nhạy cảm | Secret nằm trong context và bị `COPY` vào image | Bỏ khỏi build context, sửa Dockerfile, cấp secret đúng giai đoạn; không chỉ xóa secret ở layer sau |
| Hai stack build/chạy cùng lúc xung đột | Cùng project name/tag/host port hoặc dùng cache/output chung | Đặt tên project/tag rõ ràng và phân bổ cổng riêng; quản lý build CI có kiểm soát |

### Quy trình chẩn đoán ngắn

~~~text
Xác định file Compose thực sự được dùng
                 │
                 ▼
docker compose config --quiet
                 │
                 ▼
Kiểm tra context từ project và Dockerfile từ context
                 │
                 ▼
Soát đường dẫn COPY/ADD + .dockerignore
                 │
                 ▼
docker compose build api
                 │
                 ▼
docker compose up -d + ps + logs + healthcheck
~~~

Trong bước đầu, nếu dùng nhiều file `-f`, hãy xét thứ tự merge và cơ sở đường dẫn, không tự suy từ vị trí của file override. Khi builder báo lỗi, xác định lỗi thuộc **context/Dockerfile**, **dependency**, hay **runtime**, rồi sửa đúng lớp.

## 12. Câu hỏi tự kiểm tra và bài tập thực hành

**Bài 1 — Đường dẫn từ context.** Với cấu trúc:

~~~text
repo/
├── compose.yaml
├── docker/
│   └── Api.Dockerfile
└── src/
    ├── package.json
    └── server.js
~~~

Viết `build.context` và `build.dockerfile` sao cho context là `./src` và Dockerfile ở `./docker/Api.Dockerfile`. Giải thích vì sao trong Dockerfile, `COPY package.json ./` đúng, còn `COPY src/package.json ./` sai cho context này.

**Bài 2 — Đổi context.** Chuyển context từ `./src` sang `.` trong cùng repo. Cần đổi lệnh `COPY package.json ./` thành lệnh nào để vẫn lấy đúng file? Thư mục nào lúc này có nguy cơ bị đưa vào build context nhiều hơn?

**Bài 3 — Phân biệt build và runtime.** Giải thích sự khác nhau giữa:

~~~yaml
services:
  api:
    build:
      context: ./api
      args:
        APP_MODE: development
    environment:
      APP_MODE: development
~~~

Tham số nào có mặt trong bước Dockerfile `ARG APP_MODE`? Biến nào được tiến trình trong container nhận tại runtime?

**Bài 4 — Chẩn đoán `COPY`.** `api/.dockerignore` có dòng `package-lock.json`, còn Dockerfile dùng `COPY package.json package-lock.json ./`. Vì sao build thất bại dù file lock có trên disk? Sửa ở đâu?

**Bài 5 — Tạo stack thực tế.** Tạo đủ các file ở mục 6, chạy `docker compose config --quiet`, `build api` và `up -d`. Gọi `/health`, rồi đổi giá trị `service` trong `server.js`, build lại để kiểm tra thay đổi xuất hiện.

**Bài 6 — Nhiều service.** Với repo gồm `services/api` và `services/worker`, hãy viết cấu hình `build` riêng cho mỗi service. Giải thích tại sao không nên để cả hai vô tình dùng cùng một context quá lớn.

**Bài 7 — Dockerfile ngoài context.** Đặt Dockerfile của API ở `docker/api.Dockerfile`, vẫn giữ `context: ./api`. Cấu hình `dockerfile` là gì? File `COPY package.json` được lấy ở đâu? Vì sao Dockerfile ngoài context không có nghĩa `COPY ../secrets/...` được phép?

**Bài 8 — Quy trình CI.** Hãy thiết kế các bước kiểm tra cho service build từ source: xác thực Compose YAML, build image, khởi động API + PostgreSQL, chờ healthcheck, gọi endpoint và dọn stack. Nêu cách giữ secret ngoài image và volume database không bị xóa nhầm.

**Tiêu chí hoàn thành:** Bạn xác định được gốc build context và đường dẫn Dockerfile trong ít nhất hai cấu trúc repo, giải thích đúng nguồn `COPY`, viết `build` dạng ngắn/dài, sử dụng `.dockerignore`, chủ động build image và phân biệt lỗi build-time với lỗi runtime trong Compose.

## Kết luận

`build.context` quyết định **file nào builder có thể nhìn thấy**, `build.dockerfile` quyết định **bản hướng dẫn build nào được dùng**, còn `COPY`/`ADD` lấy nguồn theo **gốc context**. Phân biệt ba hệ quy chiếu này giúp tránh phần lớn lỗi “file not found” và giữ image gọn, có thể tái tạo. Trong một stack Docker Compose, xây dựng image đúng chỉ là bước đầu: sau đó service vẫn phải được chạy với network, volume, biến môi trường, secrets và healthcheck thích hợp. Kết hợp cấu trúc thư mục rõ ràng, ignore file, lệnh build và kiểm tra runtime là nền tảng để dựng môi trường phát triển hoặc kiểm thử tích hợp đáng tin cậy.
