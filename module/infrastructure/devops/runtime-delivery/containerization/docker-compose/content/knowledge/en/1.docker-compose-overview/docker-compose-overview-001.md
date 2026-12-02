# Docker Compose là gì và giải quyết bài toán ứng dụng nhiều container như thế nào

> **Học phần:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Tổng quan Docker Compose

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một ứng dụng gồm API, cơ sở dữ liệu và các thành phần phụ trợ cần cơ chế phối hợp nhiều container.
2. Phân biệt **image, container, service, project, network, volume** trong Docker Compose.
3. Đọc và viết tệp `compose.yaml` khai báo service, mạng, lưu trữ, biến môi trường, secret và healthcheck.
4. Dựng, quan sát, dừng và tái tạo một stack phát triển/kiểm thử bằng các lệnh `docker compose`.
5. Xác định nguyên nhân của một số lỗi phổ biến: sai địa chỉ kết nối, service chưa sẵn sàng, xung đột cổng, thiếu biến môi trường và mất dữ liệu.

## 1. Vì sao chạy từng container riêng lẻ trở nên bất tiện?

Một ứng dụng web hiện đại hiếm khi chỉ là một tiến trình. Ví dụ, API nhận yêu cầu HTTP, PostgreSQL lưu dữ liệu, Redis có thể làm cache, còn một reverse proxy tiếp nhận lưu lượng từ trình duyệt.

Khi chỉ dùng `docker run`, người vận hành phải tự nhớ từng lệnh với nhiều tùy chọn: image nào, cổng nào mở ra máy chủ, tên mạng, biến môi trường, volume nào cần gắn, thứ tự khởi động và cách kiểm tra tình trạng sẵn sàng. Một số lệnh chạy được trên máy của người viết nhưng khó lặp lại nguyên vẹn trên máy đồng đội hoặc trong CI.

| Vấn đề khi chạy từng container | Cách Compose hỗ trợ |
| --- | --- |
| Mỗi thành phần có lệnh chạy và tham số khác nhau | Khai báo các thành phần dưới `services` trong một tệp YAML |
| Thành phần phải tìm được nhau | Tạo mạng chung và phân giải tên service bằng DNS nội bộ |
| Dữ liệu database biến mất khi xóa container | Gắn **named volume** vào thư mục dữ liệu |
| API khởi động trước khi database sẵn sàng | Kết hợp `depends_on` với `healthcheck` để chờ trạng thái ban đầu |
| Cấu hình khác nhau giữa các môi trường | Dùng biến môi trường, tham số nội suy và tệp cấu hình theo môi trường |
| Khó dựng và dọn cả hệ thống | Dùng lệnh `docker compose up`, `ps`, `logs`, `exec`, `down` |

**Docker Compose** giải quyết vấn đề này bằng cách mô tả một **ứng dụng nhiều container** dưới dạng cấu hình khai báo. Bạn mô tả trạng thái mong muốn của các service; Docker Compose đọc cấu hình và tạo/quản lý container, mạng, volume tương ứng thông qua Docker Engine.

Compose phù hợp đặc biệt với **môi trường phát triển**, **kiểm thử tích hợp**, bản demo và một số triển khai đơn giản trên một máy chủ. Nó không tự cung cấp cơ chế điều phối nhiều máy, tự chuyển vùng hoặc đảm bảo tính sẵn sàng cao như các hệ thống orchestration chuyên dụng.

## 2. Các khái niệm cốt lõi

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Image** | Khuôn mẫu chứa chương trình, thư viện và cấu hình nền | `postgres:17-alpine` |
| **Container** | Một thực thể đang chạy (hoặc đã dừng) từ image | Container PostgreSQL do Compose tạo |
| **Service** | Định nghĩa cách chạy một loại thành phần; có thể có một hoặc nhiều container | `api`, `db` |
| **Project** | Nhóm tài nguyên của một ứng dụng Compose, giúp tách các stack | `compose-demo` |
| **Network** | Không gian kết nối và phân giải tên giữa container | `backend` |
| **Volume** | Vùng lưu trữ độc lập với vòng đời container | `pgdata` |
| **Secret** | Dữ liệu nhạy cảm được cấp cho container theo đường dẫn tệp | `/run/secrets/db_password` |
| **Healthcheck** | Phép kiểm tra container có đang phục vụ đúng chức năng cần thiết hay không | `pg_isready`, `GET /health` |

Một service có thể được tạo từ image sẵn có bằng `image:` hoặc build image từ mã nguồn bằng `build:`. Compose thường dùng một tệp `compose.yaml` (cũng hỗ trợ tên `compose.yml`) ở thư mục dự án.

### Docker Compose khác Docker Engine thế nào?

Docker Engine thực sự tạo và chạy container. Docker Compose là công cụ cấu hình và phối hợp **nhiều tài nguyên Docker** thành một ứng dụng. Trong CLI hiện đại, cú pháp chính là **`docker compose`** (có dấu cách); `docker-compose` là cách gọi công cụ độc lập đời cũ thường gặp trong tài liệu cũ.

### Mạng nội bộ và cổng xuất bản

Nếu `api` và `db` cùng thuộc mạng `backend`, API kết nối PostgreSQL bằng hostname `db` và cổng **5432 bên trong mạng Docker**. Tên `db` được Docker phân giải, không cần biết IP container.

`localhost` bên trong container API lại chỉ **chính container API**, không trỏ tới PostgreSQL. Cấu hình `ports: ["127.0.0.1:8080:3000"]` ánh xạ cổng 8080 của máy host vào cổng 3000 của API; nó không thay đổi cổng API phải dùng khi liên lạc nội bộ. Database không cần khai báo `ports` nếu chỉ API trong cùng mạng truy cập nó.

## 3. Minh họa luồng chạy

Sơ đồ dưới thể hiện stack hai service: một API trả lời HTTP và một PostgreSQL lưu dữ liệu.

~~~mermaid
flowchart LR
    U["Trình duyệt / curl"] -->|"localhost:8080"| A["Service api<br/>Container Node.js :3000"]
    A -->|"DNS db, TCP 5432"| D["Service db<br/>Container PostgreSQL :5432"]
    D --- V[("Named volume pgdata")]
    S["Tệp secret cục bộ"] -.-> A
    S -.-> D
    subgraph B["Mạng Compose: backend"]
      A
      D
    end
~~~

- **Trình duyệt** chỉ truy cập API qua cổng được publish trên host.
- **API** truy cập database bằng tên service `db` trong mạng chung.
- **PostgreSQL** ghi dữ liệu vào volume `pgdata`, nhờ đó việc thay container không tự động xóa dữ liệu.
- **Secret** được Compose gắn dưới dạng tệp để ứng dụng đọc lúc chạy; người viết cấu hình không cần đưa mật khẩu vào lệnh chạy container.

## 4. Thực hành: dựng API + PostgreSQL bằng Compose

Ví dụ bên dưới dùng Node.js và thư viện `pg` để truy vấn PostgreSQL. Nó minh họa trực tiếp việc kết nối service, chờ database sẵn sàng, sử dụng secret, giữ dữ liệu và kiểm tra sức khỏe ứng dụng.

**Điều kiện:** máy đã cài Docker Engine và Docker Compose plugin (Docker Desktop thường bao gồm chúng). Kiểm tra:

~~~bash
docker version
docker compose version
~~~

Tạo một thư mục `compose-demo` với các tệp:

~~~text
compose-demo/
├── compose.yaml
├── Dockerfile
├── package.json
├── server.js
├── .dockerignore
└── secrets/
    └── db_password.txt
~~~

### 4.1. Khai báo `compose.yaml`

~~~yaml
services:
  api:
    build:
      context: .
    ports:
      - "127.0.0.1:8080:3000"
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_USER: ${DB_USER:-app}
      DB_NAME: ${DB_NAME:-appdb}
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend
    restart: unless-stopped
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
      POSTGRES_USER: ${DB_USER:-app}
      POSTGRES_DB: ${DB_NAME:-appdb}
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - backend
    restart: unless-stopped
    healthcheck:
      test: ['CMD-SHELL', 'pg_isready -U "$${POSTGRES_USER}" -d "$${POSTGRES_DB}"']
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

networks:
  backend: {}

volumes:
  pgdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Đọc cấu hình theo chiều **service → kết nối → trạng thái**:

- `api.build.context: .` yêu cầu build image API từ `Dockerfile` trong thư mục hiện tại.
- `ports` chỉ công bố API trên địa chỉ loopback của máy host; PostgreSQL không được công bố ra host.
- `DB_HOST: db` dựa vào DNS service trong mạng `backend`.
- `${DB_USER:-app}` và `${DB_NAME:-appdb}` là phép **nội suy của Compose**: lấy giá trị từ môi trường shell hoặc tệp `.env`; nếu chưa có thì dùng giá trị mặc định sau `:-`.
- `secrets` cho cả API và database quyền đọc cùng tệp `/run/secrets/db_password`. PostgreSQL hỗ trợ `POSTGRES_PASSWORD_FILE`; API sẽ tự đọc `DB_PASSWORD_FILE`.
- `depends_on.db.condition: service_healthy` chờ healthcheck của `db` báo healthy **trước khi khởi tạo API**.
- `healthcheck` API gửi yêu cầu tới `/health` và chỉ thành công khi API truy vấn được database.
- `pgdata:/var/lib/postgresql/data` giữ dữ liệu PostgreSQL trong named volume. Phần bên trái là tên volume; phần bên phải là đường dẫn bên trong container.
- `restart: unless-stopped` xử lý trường hợp tiến trình container thoát; **healthcheck báo unhealthy không tự động khiến Docker khởi động lại container**.

### 4.2. Tạo image và mã nguồn API

`Dockerfile`:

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

`package.json`:

~~~json
{
  "name": "compose-demo-api",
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

`server.js`:

~~~javascript
const fs = require('node:fs');
const http = require('node:http');
const { Pool } = require('pg');

const pool = new Pool({
  host: process.env.DB_HOST || 'db',
  port: Number(process.env.DB_PORT || 5432),
  user: process.env.DB_USER || 'app',
  database: process.env.DB_NAME || 'appdb',
  password: fs.readFileSync(process.env.DB_PASSWORD_FILE, 'utf8').trim(),
  connectionTimeoutMillis: 2000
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
      res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' });
      res.end(JSON.stringify({
        service: 'api',
        db_time: result.rows[0].db_time
      }));
      return;
    }

    res.writeHead(404);
    res.end('Not found');
  } catch (error) {
    console.error('Database request failed:', error.message);
    res.writeHead(503);
    res.end('Database unavailable');
  }
});

server.listen(3000, '0.0.0.0', () => {
  console.log('API listening on port 3000');
});

process.on('SIGTERM', () => {
  server.close(() => {
    pool.end().then(() => process.exit(0)).catch(() => process.exit(1));
  });
});
~~~

`.dockerignore`:

~~~text
node_modules
.git
.env
secrets
~~~

Tệp `.dockerignore` tránh đưa các dữ liệu không cần thiết, đặc biệt thư mục secret, vào **build context**. Dockerfile cài dependency khi build để máy host không cần cài Node.js.

**Tạo secret cho môi trường demo.** Trên Bash (Linux/macOS hoặc môi trường tương thích):

~~~bash
mkdir -p secrets
printf 'dev-only-change-me' > secrets/db_password.txt
~~~

Trên PowerShell:

~~~powershell
New-Item -ItemType Directory -Force secrets | Out-Null
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'dev-only-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Mật khẩu ở đây chỉ dùng cho bài thực hành cục bộ. Hãy thêm `secrets/` vào `.gitignore` trong dự án thật và sử dụng cơ chế cấp phát secret được quản lý phù hợp với môi trường triển khai. **Compose secret lấy từ tệp cục bộ không tự mã hóa tệp nguồn.**

### 4.3. Kiểm tra và khởi động stack

Chạy các lệnh từ thư mục `compose-demo`:

~~~bash
docker compose config --quiet
docker compose up --build -d
docker compose ps
docker compose logs -f api
~~~

- `config --quiet` kiểm tra cấu hình Compose có phân tích được hay không; nó không chứng minh ứng dụng chạy đúng.
- `up --build -d` build image API nếu cần, tạo các tài nguyên và chạy stack ở chế độ nền.
- `ps` hiển thị container, cổng publish, trạng thái và thông tin health.
- `logs -f api` theo dõi log của API; nhấn Ctrl+C chỉ ngừng theo dõi log, không dừng container.

Mở `http://localhost:8080/` trong trình duyệt hoặc dùng:

~~~bash
curl http://localhost:8080/
curl http://localhost:8080/health
~~~

Kết quả mẫu của `/` có dạng:

~~~json
{
  "service": "api",
  "db_time": "2026-11-30T09:00:00.000Z"
}
~~~

Giá trị `db_time` là thời điểm trả về từ PostgreSQL nên mỗi lần gọi có thể khác nhau. Endpoint `/health` trả về `ok` khi kết nối tới database hoạt động.

### 4.4. Quan sát từ bên trong container

~~~bash
docker compose exec api node -e "console.log(process.env.DB_HOST)"
docker compose exec db pg_isready -U app -d appdb
docker compose logs --tail=50 db
~~~

Lệnh đầu tiên in `db`, xác nhận API dùng tên service làm hostname. Lệnh thứ hai kiểm tra PostgreSQL có nhận kết nối trong container DB; nếu bạn đổi `DB_USER`/`DB_NAME`, hãy thay `app`/`appdb` tương ứng.

### 4.5. Kiểm chứng dữ liệu bền vững

Tạo một bảng và thêm dữ liệu trực tiếp qua PostgreSQL:

~~~bash
docker compose exec db psql -U app -d appdb -c "CREATE TABLE IF NOT EXISTS demo (id integer PRIMARY KEY, note text);"
docker compose exec db psql -U app -d appdb -c "INSERT INTO demo (id, note) VALUES (1, 'persisted') ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note;"
docker compose down
docker compose up -d
docker compose exec db psql -U app -d appdb -c "SELECT * FROM demo;"
~~~

Sau `down` và `up`, dòng `(1, persisted)` vẫn còn vì `pgdata` được giữ lại. Ở đây `down` xóa container và network do project tạo, **không xóa named volume theo mặc định**.

**Cẩn thận:** `docker compose down -v` còn xóa các named volume của project. Chỉ dùng lệnh này khi thực sự muốn xóa dữ liệu bài thực hành; đừng dùng nó cho database cần giữ lại.

## 5. Compose xử lý phụ thuộc như thế nào?

Có ba mức cần phân biệt:

1. **Container được tạo/khởi động:** `depends_on` dạng ngắn chỉ thiết lập quan hệ thứ tự, không đảm bảo thành phần phụ thuộc đã nhận được kết nối.
2. **Service sẵn sàng lúc ban đầu:** `depends_on` với `condition: service_healthy` chờ healthcheck báo thành công trước khi Compose tạo service phụ thuộc.
3. **Service vẫn hoạt động sau khi hệ thống chạy:** database có thể mất kết nối bất cứ lúc nào do restart hoặc lỗi mạng. Ứng dụng phải xử lý timeout, reconnect/retry hợp lý và lỗi nghiệp vụ; `depends_on` không thay thế các cơ chế đó.

Healthcheck cần phản ánh **khả năng phục vụ thực sự**. Ví dụ, một kiểm tra HTTP luôn trả 200 chưa đủ nếu API cần database để xử lý yêu cầu. Trong bản demo, `/health` thực hiện `SELECT 1` nên khi database không truy cập được, endpoint trả 503. Với hệ thống lớn, thường tách **liveness** (tiến trình còn hoạt động) khỏi **readiness** (có thể nhận yêu cầu) để tránh khởi động lại tiến trình do lỗi phụ thuộc tạm thời.

Compose cũng không tự tạo schema, chạy migration hay rollback database. Các bước đó cần được quản lý riêng bằng script, job hoặc pipeline.

## 6. Biến môi trường, secret, network và volume: các ranh giới cần nhớ

### 6.1. `.env` không giống `environment`

Một tệp `.env` nằm cạnh `compose.yaml` có thể chứa:

~~~dotenv
DB_USER=app
DB_NAME=appdb
~~~

Compose dùng các giá trị này để thay thế biểu thức như `${DB_USER:-app}` khi đọc YAML. Chỉ các biến được khai báo trong `environment` (hoặc `env_file`) mới được đưa vào môi trường tiến trình trong container. Việc biến xuất hiện trong `.env` **không có nghĩa** mọi container tự nhận biến đó.

`env_file` là cách tiện để đưa nhiều biến vào container, nhưng cũng **không phải kho secret bảo mật**. Trong bài này, mật khẩu được đọc từ tệp secret thay vì truyền trực tiếp qua `environment`.

### 6.2. Volume khác bind mount

- **Named volume** (`pgdata:/var/lib/postgresql/data`): Docker quản lý vị trí lưu trữ, thích hợp cho dữ liệu database cần tồn tại sau khi tạo lại container.
- **Bind mount** (`./src:/app/src`): ánh xạ một thư mục cụ thể trên máy host vào container, tiện cho phát triển và hot reload.
- **Dữ liệu bên trong filesystem container**: có thể mất khi xóa container; không nên đặt dữ liệu quan trọng ở đó.

Volume giúp dữ liệu bền vững khi thay container trên **cùng môi trường Docker**, nhưng không tự đồng bộ sang máy khác và **không thay thế backup**.

### 6.3. Network không đồng nghĩa publish port

Các service cùng mạng Compose thường có thể gọi nhau bằng tên service dù không có `ports`. `ports` chỉ cần khi cần nhận kết nối **từ bên ngoài container/network đó**, chẳng hạn từ máy host. Hạn chế publish cổng database giúp giảm bề mặt truy cập không cần thiết.

Nếu ứng dụng có nhiều nhóm thành phần, có thể khai báo mạng riêng như `frontend` và `backend`, sau đó chỉ gắn service vào những mạng cần thiết. Không nên coi network nội bộ là cơ chế phân quyền hoàn chỉnh; vẫn cần xác thực, quản lý secret và kiểm soát kết nối ở các lớp phù hợp.

### 6.4. Một stack có thể được tái tạo đến mức nào?

Tệp YAML lưu lại **cách ghép các service**, không tự đóng băng mọi dependency. Để kết quả đồng nhất giữa máy cá nhân và CI:

- Commit `compose.yaml`, Dockerfile, mã nguồn và **lockfile dependency** vào Git; không commit secret thật.
- Dùng phiên bản image cụ thể; với yêu cầu tái lập nghiêm ngặt, pin cả image digest.
- Tách cấu hình theo môi trường và kiểm tra giá trị được Compose nội suy trước khi chạy.
- Dùng project name khác nhau (ví dụ `docker compose -p integration_123 ...`) để các lượt kiểm thử không dùng chung container, network và named volume theo project.
- Thiết kế dữ liệu khởi tạo, migration và bước dọn dữ liệu test rõ ràng. Nếu dùng lại volume cũ thì kết quả test có thể phụ thuộc trạng thái từ lần trước.

Trong ví dụ tối giản, Dockerfile chạy `npm install` nên dependency gián tiếp còn có thể thay đổi khi build lại. Với pipeline thực tế, tạo và commit `package-lock.json`, thay bước cài đặt thành `npm ci --omit=dev` để giảm sai khác giữa các lần build.

## 7. Bộ lệnh Compose thường dùng

| Lệnh | Khi nào dùng |
| --- | --- |
| `docker compose config` | Xem cấu hình sau khi hợp nhất/nội suy biến; lưu ý đầu ra có thể lộ giá trị cấu hình nhạy cảm |
| `docker compose up -d --build` | Dựng hoặc cập nhật stack ở chế độ nền |
| `docker compose ps` | Xem service và trạng thái container |
| `docker compose logs -f --tail=100 api` | Theo dõi 100 dòng log gần nhất của API |
| `docker compose exec api sh` | Vào shell của container API đang chạy |
| `docker compose run --rm api ...` | Chạy lệnh một lần trong một container mới theo cấu hình service |
| `docker compose restart api` | Khởi động lại container của API |
| `docker compose stop` / `start` | Dừng / chạy lại container hiện có |
| `docker compose down` | Dỡ container và network của stack, giữ named volume mặc định |
| `docker compose down -v` | Dỡ stack và **xóa cả named volume**, làm mất dữ liệu trong đó |

Khi sử dụng nhiều tệp Compose, có thể chỉ định thứ tự bằng `-f compose.yaml -f compose.dev.yaml`; tệp phía sau ghi đè hoặc bổ sung cấu hình theo quy tắc merge của Compose. Hãy kiểm tra kết quả cuối bằng `docker compose config`.

## 8. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân đáng kiểm tra | Cách kiểm tra/xử lý |
| --- | --- | --- |
| `port is already allocated` | Cổng 8080 trên máy host đang được dùng | Kiểm tra tiến trình đang chiếm cổng hoặc đổi phần bên trái trong `ports`, ví dụ `127.0.0.1:8081:3000` |
| API không kết nối được DB | Dùng `localhost` thay cho `db`; sai tên service, cổng hoặc network | Kiểm tra `DB_HOST`, danh sách `networks`, log API/DB và `docker compose ps` |
| Container DB đã chạy nhưng API lỗi | PostgreSQL đang khởi tạo hoặc healthcheck chưa thành công | Kiểm tra `docker compose logs db` và `docker compose ps`; đảm bảo `depends_on.condition: service_healthy` |
| `password authentication failed` | Mật khẩu không khớp; volume chứa database được tạo với mật khẩu cũ | Kiểm tra secret và thông tin khởi tạo. Đổi `POSTGRES_PASSWORD_FILE` sau khi database đã khởi tạo **không tự đổi mật khẩu role hiện có** |
| Biến môi trường không có giá trị mong đợi | Nhầm biến dùng cho nội suy YAML với biến truyền vào container | Xem `docker compose config` và `docker compose exec api env`; tránh công khai giá trị nhạy cảm |
| Thay image nhưng dữ liệu DB không thay đổi | Named volume vẫn chứa trạng thái cũ | Xác định có cần migration hoặc reset dữ liệu test không; không vội xóa volume |
| Sửa mã nguồn nhưng API chưa đổi | Image được build từ mã cũ | Chạy `docker compose up -d --build`; cân nhắc bind mount và chế độ watch khi phát triển |
| API báo `unhealthy` nhưng container vẫn chạy | Healthcheck thất bại; trạng thái unhealthy không đồng nghĩa container tự restart | Gọi endpoint health, xem log và kiểm tra phụ thuộc; điều chỉnh kiểm tra/khắc phục nguyên nhân gốc |

**Quy trình chẩn đoán ngắn:** bắt đầu với `docker compose config --quiet`, tiếp theo `docker compose ps`, `docker compose logs --tail=100 <service>`, rồi `docker compose exec <service> ...` để kiểm tra bên trong container. Cách này giúp xác định lỗi thuộc cấu hình, quá trình khởi động, mạng hay logic ứng dụng.

## 9. Câu hỏi tự kiểm tra và bài tập thực hành

1. Nếu API chạy trong container và database thuộc service `db`, vì sao chuỗi kết nối `localhost:5432` thường sai? Hãy nêu hostname đúng.
2. Vì sao `depends_on` không đảm bảo ứng dụng không bao giờ gặp lỗi kết nối sau khi đã khởi động?
3. Điều gì xảy ra với dữ liệu PostgreSQL khi chạy `docker compose down`? Điều gì khác đi nếu thêm `-v`?
4. Hãy đổi cổng công bố API từ 8080 sang 8081 **mà không đổi cổng bên trong container**, sau đó gọi endpoint `/health` để xác nhận.
5. Hãy chủ động dừng service `db` trong môi trường demo, quan sát HTTP 503 từ API; khởi động lại `db` và kiểm tra khả năng phục hồi. Giải thích vì sao ứng dụng vẫn cần xử lý lỗi dù đã có healthcheck.

**Tiêu chí hoàn thành:** bạn giải thích được vai trò từng service, chạy được `docker compose up -d --build`, truy cập API từ máy host, chỉ ra cách API kết nối DB qua tên service, xác nhận dữ liệu tồn tại sau `down`/`up` và biết khi nào tuyệt đối không dùng `down -v`.

## Kết luận

Docker Compose biến các lệnh khởi tạo container rời rạc thành một **mô tả chung có thể lưu phiên bản và tái sử dụng** cho toàn bộ stack. Giá trị chính không chỉ ở việc chạy nhiều container bằng một lệnh, mà còn ở khả năng mô tả **quan hệ giữa các service, mạng nội bộ, dữ liệu bền vững, cấu hình và điều kiện sẵn sàng**. Dùng các cơ chế này đúng cách giúp môi trường phát triển và kiểm thử tích hợp nhất quán hơn, đồng thời tạo nền tảng để chẩn đoán sự cố có hệ thống.
