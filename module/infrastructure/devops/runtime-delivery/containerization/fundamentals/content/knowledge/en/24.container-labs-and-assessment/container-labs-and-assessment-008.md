# Lab dựng stack Compose với healthcheck và retry dependency

Trong lab này, người học xây dựng một stack gồm API Node.js và PostgreSQL bằng Docker Compose. Compose kiểm tra trạng thái health của PostgreSQL trước khi khởi động API; ứng dụng có retry khi dependency chưa sẵn sàng và reconnect khi database bị restart trong lúc hệ thống đang chạy.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói ứng dụng qua image, kết nối service qua network, lưu dữ liệu bằng volume và quản lý vòng đời triển khai. Lab kết hợp các nội dung này với healthcheck, timeout, exponential backoff, jitter và khả năng tự phục hồi.

## 1. Mục tiêu và kiến trúc

Sau khi hoàn thành, người học có thể dựng nhiều service bằng Compose, dùng service name làm hostname, lưu database bằng named volume, cấu hình healthcheck, viết retry có deadline và kiểm chứng reconnect sau khi dependency restart.

Stack gồm:

- **db:** PostgreSQL 16, volume db_data và healthcheck bằng pg_isready.
- **api:** Node.js API, kết nối hostname db trên cổng 5432, healthcheck gọi /ready.

~~~mermaid
flowchart TD
    C[Client host] -->|127.0.0.1:8080| A[API container]
    A -->|db:5432 qua Compose network| D[PostgreSQL container]
    D --> V[(db_data volume)]
    A --> H[Healthcheck /ready]
    D --> P[Healthcheck pg_isready]
~~~

Compose tạo network mặc định cho project. Hai container phân giải service name db qua DNS nội bộ. Client trên host chỉ truy cập API; database không publish cổng ra host.

API cung cấp ba endpoint:

| Endpoint | Kết quả |
|---|---|
| /live | Process HTTP còn phản hồi |
| /ready | HTTP 200 khi API kết nối DB; HTTP 503 khi chưa sẵn sàng |
| /db-time | Truy vấn SELECT NOW() và trả thời gian từ database |

## 2. Chuẩn bị thư mục

Tạo thư mục làm việc:

~~~text
compose-health-retry-lab/
├── compose.yaml
├── Dockerfile
├── package.json
└── server.js
~~~

Kiểm tra Docker Engine và Compose plugin:

~~~bash
docker version
docker compose version
docker info
~~~

Docker daemon phải đang hoạt động. Các lệnh trong bài dùng Docker Compose v2.

Tạo file package.json:

~~~json
{
  "name": "compose-health-retry-lab",
  "version": "1.0.0",
  "private": true,
  "description": "Compose dependency healthcheck and retry lab",
  "scripts": {
    "start": "node server.js"
  },
  "dependencies": {
    "pg": "8.13.1"
  }
}
~~~

Package pg là PostgreSQL client cho Node.js. Phiên bản được pin trực tiếp để lab có kết quả nhất quán hơn. Trong dự án thật, tạo và commit package-lock.json rồi dùng npm ci để khóa toàn bộ dependency tree.

## 3. Viết ứng dụng Node.js

Tạo file server.js:

~~~javascript
const http = require("node:http");
const { Pool } = require("pg");

const HOST = process.env.HOST || "0.0.0.0";
const PORT = Number(process.env.PORT || 8080);

const pool = new Pool({
  host: process.env.DB_HOST || "db",
  port: Number(process.env.DB_PORT || 5432),
  database: process.env.DB_NAME || "appdb",
  user: process.env.DB_USER || "app",
  password: process.env.DB_PASSWORD || "lab-only-password",
  max: 5,
  connectionTimeoutMillis: 2000,
  idleTimeoutMillis: 30000
});

const transientPgCodes = new Set(["57P01", "57P02", "57P03", "53300"]);
const networkCodes = new Set([
  "ECONNREFUSED", "ETIMEDOUT", "ECONNRESET",
  "EHOSTUNREACH", "ENETUNREACH"
]);

let ready = false;
let shuttingDown = false;
let reconnectPromise = null;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function isTransient(error) {
  const code = error && error.code;
  if (typeof code !== "string") return false;
  return code.startsWith("08") ||
    transientPgCodes.has(code) ||
    networkCodes.has(code);
}

function backoffDelay(attempt) {
  const ceiling = Math.min(5000, 250 * (2 ** Math.min(attempt, 5)));
  return Math.floor(Math.random() * ceiling);
}

async function probeDatabase() {
  const client = await pool.connect();
  try {
    await client.query("SELECT 1");
  } finally {
    client.release();
  }
}

async function waitForDatabase() {
  const timeoutMs = Number(process.env.STARTUP_TIMEOUT_MS || 60000);
  const deadline = Date.now() + timeoutMs;
  let attempt = 0;
  let lastError;

  while (!shuttingDown) {
    try {
      await probeDatabase();
      ready = true;
      console.log("database connection ready");
      return;
    } catch (error) {
      lastError = error;
      if (!isTransient(error)) throw error;
      const remaining = deadline - Date.now();
      if (remaining <= 0) break;

      const delay = Math.min(backoffDelay(attempt), remaining);
      attempt += 1;
      console.warn(
        "database unavailable; startup retry " + attempt +
        " in " + delay + "ms (" + (error.code || error.name) + ")"
      );
      await sleep(delay);
    }
  }

  throw new Error(
    "database did not become ready within " + timeoutMs +
    "ms; last error=" + (lastError?.code || lastError?.name || "unknown")
  );
}

function reconnectDatabase() {
  if (shuttingDown) return Promise.resolve();
  if (reconnectPromise) return reconnectPromise;

  reconnectPromise = (async () => {
    let attempt = 0;
    while (!shuttingDown) {
      try {
        await probeDatabase();
        ready = true;
        console.log("database connection restored");
        return;
      } catch (error) {
        ready = false;
        if (!isTransient(error)) {
          console.error(
            "database reconnect stopped for non-transient error (" +
            (error.code || error.name) + ")"
          );
          return;
        }

        const delay = backoffDelay(attempt);
        attempt += 1;
        console.warn(
          "database unavailable; reconnect attempt " + attempt +
          " in " + delay + "ms (" + (error.code || error.name) + ")"
        );
        await sleep(delay);
      }
    }
  })().finally(() => {
    reconnectPromise = null;
  });

  return reconnectPromise;
}

pool.on("error", (error) => {
  ready = false;
  console.error("idle database client error (" + (error.code || error.name) + ")");
  void reconnectDatabase();
});

function send(res, status, body) {
  res.writeHead(status, { "content-type": "application/json" });
  res.end(JSON.stringify(body));
}

async function handleRequest(req, res) {
  if (req.url === "/live") {
    return send(res, 200, { status: "alive" });
  }

  if (req.url === "/ready") {
    return ready
      ? send(res, 200, { status: "ready" })
      : send(res, 503, { status: "not-ready" });
  }

  if (req.url === "/db-time") {
    if (!ready) {
      void reconnectDatabase();
      return send(res, 503, { error: "database is not ready" });
    }

    try {
      const result = await pool.query("SELECT NOW() AS database_time");
      return send(res, 200, { databaseTime: result.rows[0].database_time });
    } catch (error) {
      ready = false;
      console.error("database query failed (" + (error.code || error.name) + ")");
      void reconnectDatabase();
      return send(res, 503, { error: "database temporarily unavailable" });
    }
  }

  return send(res, 404, { error: "not found" });
}

const server = http.createServer((req, res) => {
  void handleRequest(req, res).catch((error) => {
    console.error("request handler failed (" + error.name + ")");
    if (!res.headersSent) send(res, 500, { error: "internal error" });
    else res.destroy();
  });
});

async function shutdown(signal) {
  if (shuttingDown) return;
  shuttingDown = true;
  ready = false;
  console.log("received " + signal + "; stopping HTTP server");

  const forceExit = setTimeout(() => process.exit(1), 25000);
  forceExit.unref();

  server.close(async () => {
    await pool.end();
    clearTimeout(forceExit);
    process.exit(0);
  });
}

process.once("SIGTERM", () => void shutdown("SIGTERM"));
process.once("SIGINT", () => void shutdown("SIGINT"));

async function main() {
  try {
    await waitForDatabase();
    server.listen(PORT, HOST, () => {
      console.log("API listening on " + HOST + ":" + PORT);
    });
  } catch (error) {
    await pool.end().catch(() => {});
    throw error;
  }
}

main().catch((error) => {
  console.error("startup failed: " + error.message);
  process.exitCode = 1;
});
~~~

Các điểm cần chú ý:

- connectionTimeoutMillis giới hạn thời gian thiết lập connection.
- waitForDatabase có deadline tổng 60 giây, không chờ vô hạn.
- isTransient chỉ retry lỗi kết nối/khởi động tạm thời đã nhận diện. Lỗi authentication hoặc cấu hình sai cần được xử lý thay vì retry mù quáng.
- backoffDelay tăng trần thời gian chờ và thêm jitter ngẫu nhiên để giảm việc nhiều replica kết nối đồng thời.
- reconnectDatabase chỉ tạo một reconnect loop tại một thời điểm.
- /ready phản ánh trạng thái kết nối database; /live chỉ phản ánh HTTP process.
- Khi truy vấn thất bại, API trả 503, đánh dấu chưa sẵn sàng và bắt đầu reconnect.
- SIGTERM/SIGINT làm API ngừng nhận request mới và đóng pool trước khi thoát.

Đây là mã lab minh họa. Ứng dụng production cần phân loại đầy đủ lỗi theo driver, giới hạn retry budget, quản lý idempotency cho request có side effect và phát telemetry phù hợp.

## 4. Tạo Dockerfile

Tạo file Dockerfile:

~~~dockerfile
FROM node:22-alpine

WORKDIR /app

COPY package.json ./
RUN npm install --omit=dev --no-audit --no-fund

COPY --chown=node:node server.js ./

ENV HOST=0.0.0.0
ENV PORT=8080

USER node

EXPOSE 8080

CMD ["node", "server.js"]
~~~

Image chỉ chứa runtime Node.js, package pg và mã ứng dụng. Process chạy bằng user node, không chạy bằng root. Cổng 8080 được mở trong container; việc publish ra host được cấu hình trong Compose.

## 5. Viết file Compose

Tạo file compose.yaml:

~~~yaml
name: compose-health-retry-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-lab-only-password}
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test:
        - CMD-SHELL
        - pg_isready -U "$${POSTGRES_USER}" -d "$${POSTGRES_DB}"
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    restart: unless-stopped

  api:
    build: .
    environment:
      HOST: "0.0.0.0"
      PORT: "8080"
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: appdb
      DB_USER: app
      DB_PASSWORD: ${POSTGRES_PASSWORD:-lab-only-password}
      STARTUP_TIMEOUT_MS: "60000"
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:8080"
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:8080/ready').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 15s
    restart: on-failure:5
    stop_grace_period: 30s
    init: true

volumes:
  db_data:
~~~

Giải thích:

| Cấu hình | Vai trò |
|---|---|
| depends_on + service_healthy | Compose chờ healthcheck của DB đạt trước khi tạo/start API trong luồng up thông thường |
| pg_isready | Kiểm tra PostgreSQL có chấp nhận kết nối hay chưa |
| STARTUP_TIMEOUT_MS | Giới hạn tổng thời gian API chờ DB khi khởi động |
| restart: on-failure:5 | Cho phép Docker thử khởi động lại process API tối đa 5 lần khi process thoát lỗi |
| API healthcheck | Kiểm tra endpoint readiness từ bên trong container |
| 127.0.0.1:8080:8080 | Chỉ publish API trên loopback host cho lab cục bộ |
| db_data | Giữ dữ liệu PostgreSQL qua vòng đời container |

Healthcheck API dùng fetch có sẵn trong Node.js 22 nên không cần cài curl. Nếu đổi sang image runtime khác, hãy bảo đảm công cụ healthcheck tồn tại trong image.

Password mặc định chỉ dành cho lab cục bộ. Có thể đặt giá trị khác qua biến môi trường POSTGRES_PASSWORD. Không commit password thật vào repository; môi trường production nên dùng secret manager hoặc cơ chế secrets được nền tảng hỗ trợ.

## 6. Kiểm tra cấu hình và khởi động

Compose phân giải biến môi trường và kiểm tra cấu trúc YAML:

~~~bash
docker compose config
~~~

Kiểm tra hai service db/api, điều kiện service_healthy, healthcheck, port publish và named volume db_data.

Build API image và tạo stack:

~~~bash
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 db api
~~~

Kết quả mong đợi:

- db chuyển sang healthy.
- API log database connection ready.
- API log API listening on 0.0.0.0:8080.
- api chuyển sang healthy.

Health status có thể cần vài chu kỳ probe mới chuyển từ starting sang healthy. Không kết luận lỗi chỉ vì trạng thái starting xuất hiện ngay sau khi container được tạo.

## 7. Gọi thử endpoint

Trên Linux/macOS:

~~~bash
curl -i http://127.0.0.1:8080/live
curl -i http://127.0.0.1:8080/ready
curl -i http://127.0.0.1:8080/db-time
~~~

Trên Windows PowerShell, dùng curl.exe để tránh alias:

~~~powershell
curl.exe -i http://127.0.0.1:8080/live
curl.exe -i http://127.0.0.1:8080/ready
curl.exe -i http://127.0.0.1:8080/db-time
~~~

Kết quả mong đợi:

- /live trả 200 với status alive.
- /ready trả 200 với status ready.
- /db-time trả 200 cùng giá trị thời gian từ PostgreSQL.

Database không được publish cổng ra host. API truy cập database bằng hostname db và cổng nội bộ 5432 thông qua Compose network.

## 8. Quan sát health status

Xem trạng thái:

~~~bash
docker compose ps
~~~

Xem health status chi tiết:

~~~bash
docker inspect \
  --format '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' \
  "$(docker compose ps -q db)"
~~~

Với API:

~~~bash
docker inspect \
  --format '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' \
  "$(docker compose ps -q api)"
~~~

Các lệnh command substitution trên dùng Bash/POSIX shell. Trong PowerShell có thể lấy ID trước:

~~~powershell
$dbId = docker compose ps -q db
docker inspect --format '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' $dbId
~~~

Xem log healthcheck:

~~~bash
docker inspect \
  --format '{{json .State.Health.Log}}' \
  "$(docker compose ps -q api)"
~~~

Nếu API unhealthy, kiểm tra log ứng dụng, DB health, DNS/service name, credentials và thời gian timeout trước khi thay đổi.

## 9. Thử startup dependency retry

Trong luồng thông thường, Compose chờ DB healthy nhờ depends_on. Để quan sát retry của ứng dụng, cố ý bỏ qua bước start dependency trong một lần chạy lab.

Dừng API và DB:

~~~bash
docker compose stop api db
~~~

Tạo lại API mà không tự khởi động DB:

~~~bash
docker compose up -d --no-deps --force-recreate api
~~~

Tùy chọn --no-deps chỉ dùng để mô phỏng dependency chưa sẵn sàng. API bắt đầu gọi PostgreSQL, nhận lỗi kết nối transient và ghi log retry với thời gian chờ tăng dần có jitter.

Theo dõi log:

~~~bash
docker compose logs -f api
~~~

Trong terminal khác, khởi động DB trước khi startup deadline 60 giây kết thúc:

~~~bash
docker compose start db
~~~

Sau khi PostgreSQL sẵn sàng, vòng retry của API có thể kết nối thành công và API bắt đầu listen. Kiểm tra:

~~~bash
docker compose ps
curl -i http://127.0.0.1:8080/ready
~~~

Nếu để DB dừng quá 60 giây, API sẽ thoát với lỗi startup deadline. Restart policy on-failure:5 cho phép Docker thử lại process, nhưng lỗi cấu hình vĩnh viễn như password sai vẫn cần được sửa thay vì dựa vào restart.

## 10. Thử Compose healthcheck dependency

Khởi động lại stack theo luồng bình thường:

~~~bash
docker compose down
docker compose up --build -d
~~~

Quan sát thứ tự:

1. Compose tạo DB container.
2. DB healthcheck chạy pg_isready theo interval.
3. DB đạt healthy.
4. Compose mới tiếp tục khởi động API.
5. API kiểm tra kết nối của chính nó và mở HTTP listener.
6. API healthcheck gọi /ready.

depends_on với service_healthy chỉ điều phối startup của Compose. Nó không tự giám sát và khởi động lại API mỗi khi DB mất kết nối sau đó. Ứng dụng vẫn cần runtime reconnect.

## 11. Thử reconnect khi DB restart trong runtime

Đảm bảo cả hai service đang healthy. Sau đó restart riêng DB:

~~~bash
docker compose restart db
~~~

Ngay sau khi DB dừng, gọi endpoint truy vấn:

~~~bash
curl -i http://127.0.0.1:8080/db-time
~~~

Request có thể nhận HTTP 503 vì socket cũ bị đóng hoặc DB chưa nhận kết nối. API đánh dấu ready=false, bắt đầu reconnect loop và healthcheck /ready sẽ trả 503 trong thời gian phục hồi.

Theo dõi:

~~~bash
docker compose logs --since=2m api db
docker compose ps
~~~

Khi PostgreSQL hoạt động lại:

~~~bash
curl -i http://127.0.0.1:8080/ready
curl -i http://127.0.0.1:8080/db-time
~~~

Kết quả mong đợi là API tự khôi phục kết nối và trả 200 mà không cần recreate container API. Thời gian phục hồi phụ thuộc thời gian PostgreSQL restart, connection timeout và backoff.

## 12. Thử lỗi cấu hình không được retry như lỗi mạng

Retry chỉ phù hợp với lỗi transient. Thử đặt password API sai trong file Compose:

~~~yaml
DB_PASSWORD: wrong-lab-password
~~~

Recreate API:

~~~bash
docker compose up -d --force-recreate api
docker compose logs --tail=100 api
~~~

PostgreSQL từ chối authentication. Lỗi này không thuộc nhóm lỗi kết nối tạm thời mà code lab cho phép retry; API thoát với lỗi startup thay vì chờ 60 giây.

Khôi phục password đúng rồi recreate API. Lưu ý PostgreSQL image chỉ dùng POSTGRES_PASSWORD để khởi tạo database khi data directory còn trống. Đổi biến môi trường sau khi volume đã được tạo không tự đổi password của role trong database hiện hữu. Với lab đã khởi tạo, cần đặt lại password bằng SQL hoặc dùng volume mới nếu dữ liệu có thể bỏ.

## 13. Phân biệt liveness và readiness

Khi DB dừng, API process vẫn có thể phản hồi HTTP:

~~~bash
curl -i http://127.0.0.1:8080/live
curl -i http://127.0.0.1:8080/ready
~~~

Kết quả dự kiến:

| Endpoint | Khi DB mất kết nối |
|---|---|
| /live | 200, process HTTP vẫn sống |
| /ready | 503, API chưa thể xử lý request cần DB |
| /db-time | 503 cho tới khi DB reconnect |

Sự phân biệt này giúp tránh restart process chỉ vì dependency tạm thời mất kết nối. Docker Engine lưu health status nhưng không tự động áp dụng mọi hành vi routing hoặc restart khi readiness thay đổi.

## 14. Thử giới hạn startup timeout

Trong compose.yaml, giảm giá trị:

~~~yaml
STARTUP_TIMEOUT_MS: "10000"
~~~

Dừng DB rồi tạo lại API bằng --no-deps. Ứng dụng chỉ chờ tối đa khoảng 10 giây cho startup connection. Khi deadline hết, process thoát lỗi.

Khôi phục giá trị 60000 sau thử nghiệm. Timeout cần đủ cho thời gian khởi tạo bình thường nhưng vẫn hữu hạn để pipeline phát hiện dependency không thể sẵn sàng.

Không chọn timeout chỉ dựa trên một lần chạy trên máy cá nhân. Môi trường production cần đo startup duration và đặt budget theo SLO cùng thời gian phục hồi của dependency.

## 15. Kiểm tra graceful shutdown

Compose gửi SIGTERM khi dừng container, sau đó chờ hết stop_grace_period trước khi cưỡng bức kết thúc process nếu cần.

Thử:

~~~bash
docker compose stop api
docker compose logs --tail=30 api
~~~

Log mong đợi có dòng received SIGTERM; stopping HTTP server. API ngừng nhận request mới, chờ server đóng và gọi pool.end() để giải phóng connection.

Khởi động lại:

~~~bash
docker compose start api
~~~

Ứng dụng chạy lại startup check, thiết lập pool mới và trở lại healthy sau khi DB sẵn sàng.

## 16. Bảo toàn dữ liệu PostgreSQL

Dữ liệu nằm trong named volume db_data, không nằm trong writable layer của container DB. Kiểm tra volume:

~~~bash
docker volume ls
docker volume inspect compose-health-retry-lab_db_data
~~~

Tên volume thực tế được Compose tạo từ project name và volume key; kiểm tra bằng docker volume ls nếu project name đã được tùy chỉnh.

Dừng stack mà giữ volume:

~~~bash
docker compose down
~~~

docker compose down mặc định giữ named volume. Không thêm -v nếu cần giữ dữ liệu PostgreSQL.

Khởi động lại:

~~~bash
docker compose up -d
~~~

Database dùng lại volume và dữ liệu đã ghi. Chỉ xóa volume trong môi trường lab khi đã xác nhận không cần dữ liệu:

~~~bash
docker compose down -v
~~~

Lệnh cuối xóa named volume của project và làm mất dữ liệu lab. Không chạy trong môi trường có dữ liệu cần giữ.

## 17. Thu thập bằng chứng sau lab

Lưu lại kết quả sau mỗi giai đoạn:

~~~bash
docker compose ps
docker compose logs --since=10m api db
docker compose config
docker network ls
docker volume ls
~~~

Có thể ghi vào báo cáo lab:

| Giai đoạn | Bằng chứng cần có |
|---|---|
| Startup bình thường | DB và API healthy, endpoint trả 200 |
| Startup retry | Log attempt, delay và thời điểm DB phục hồi |
| DB restart runtime | API trả 503 tạm thời rồi trở lại 200 |
| Permanent error | Authentication sai không bị retry như lỗi mạng |
| Readiness/liveness | /live và /ready có kết quả khác nhau khi DB down |
| Graceful shutdown | Log SIGTERM và pool được đóng |
| Volume persistence | Dữ liệu vẫn tồn tại sau compose down và up |

Không đưa password hoặc connection string có secret vào báo cáo/log chia sẻ.

## 18. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| API không start | DB chưa healthy hoặc credentials sai | docker compose ps, log DB và API |
| DB healthcheck unhealthy | Sai user/database hoặc PostgreSQL chưa hoàn tất startup | pg_isready, health log và environment |
| API báo ECONNREFUSED | DB chưa listen hoặc hostname/port sai | DB_HOST=db, DB_PORT=5432, DB health |
| API báo authentication failed | User/password không khớp database đã khởi tạo | Kiểm tra role và volume state |
| /live 200 nhưng /ready 503 | Process sống nhưng DB chưa kết nối | API reconnect log và DB status |
| API không tự reconnect | Lỗi không được phân loại transient hoặc pool không tạo connection mới | Log error code và hàm isTransient |
| Compose không chờ DB healthy | depends_on thiếu condition service_healthy hoặc cấu hình khác file đang chạy | docker compose config |
| Healthcheck API lỗi | Endpoint sai hoặc Node process không phản hồi | Inspect health log và API log |
| Port 8080 đã được dùng | Host port conflict | Đổi host port, ví dụ 127.0.0.1:8081:8080 |
| Dữ liệu mất sau cleanup | Volume bị xóa bằng down -v hoặc prune | Kiểm tra volume inventory và lệnh đã chạy |

Khi gặp lỗi, kiểm tra theo thứ tự: Compose config, container status, healthcheck log, application log, DNS/network, credentials và volume. Tránh sửa nhiều cấu hình cùng lúc vì sẽ khó xác định nguyên nhân.

## 19. Câu hỏi tự đánh giá

1. Vì sao trạng thái running của PostgreSQL chưa đủ để API bắt đầu nhận request?
2. depends_on dạng ngắn khác gì condition service_healthy?
3. Healthcheck DB kiểm tra điều gì và không chứng minh điều gì?
4. Vì sao API cần startup deadline dù Compose đã chờ DB healthy?
5. Exponential backoff và jitter giải quyết vấn đề nào?
6. Vì sao lỗi password sai không nên retry như ECONNREFUSED?
7. Khi database restart trong runtime, API cần làm gì với connection pool?
8. /live và /ready khác nhau như thế nào?
9. Vì sao docker compose down giữ volume còn docker compose down -v xóa volume?
10. Restart policy có tự restart container chỉ vì health status chuyển unhealthy không?

## 20. Tiêu chí hoàn thành lab

- [ ] docker compose config chạy thành công.
- [ ] Stack có hai service API và PostgreSQL.
- [ ] Database dùng named volume.
- [ ] Database healthcheck chuyển sang healthy.
- [ ] Compose chờ DB healthy trước khi start API trong luồng thông thường.
- [ ] API kết nối DB qua service name db.
- [ ] /live, /ready và /db-time trả kết quả đúng.
- [ ] Startup retry có deadline, backoff và jitter.
- [ ] Runtime DB restart làm readiness chuyển 503 rồi phục hồi.
- [ ] Authentication error không bị retry như lỗi mạng transient.
- [ ] API xử lý SIGTERM và đóng pool.
- [ ] Dữ liệu còn sau docker compose down và docker compose up.
- [ ] Người học giải thích được vai trò và giới hạn của healthcheck, depends_on và restart policy.

## 21. Dọn stack sau khi hoàn thành

Dừng và xóa container cùng network do Compose quản lý:

~~~bash
docker compose down
~~~

Named volume db_data được giữ để có thể chạy lại lab. Nếu muốn xóa toàn bộ dữ liệu lab sau khi đã xác nhận:

~~~bash
docker compose down -v
~~~

Kiểm tra resource:

~~~bash
docker compose ps -a
docker network ls
docker volume ls
~~~

Chỉ xóa volume của lab khi chắc chắn không cần dữ liệu. Không chạy docker system prune --volumes trên Docker host dùng chung để dọn một bài lab đơn lẻ.

## 22. Ghi nhớ

- Compose depends_on với service_healthy điều phối startup dựa trên healthcheck của dependency.
- Healthcheck là probe định kỳ; trạng thái healthy không bảo đảm mọi truy vấn nghiệp vụ đều thành công.
- Ứng dụng vẫn cần timeout và retry vì dependency có thể lỗi sau startup.
- Retry transient error nên có deadline, exponential backoff và jitter.
- Authentication/configuration error cần fail fast và được sửa đúng nguyên nhân.
- Runtime reconnect cần loại bỏ connection lỗi và tạo connection mới.
- Readiness phản ánh khả năng nhận request; liveness phản ánh process còn phản hồi.
- Restart policy xử lý process exit, không thay thế healthcheck hoặc reconnect.
- Service name của Compose ổn định hơn việc hard-code container IP.
- Named volume giữ dữ liệu qua vòng đời container; down -v xóa volume.

Lab hoàn thành khi người học có thể quan sát toàn bộ vòng đời dependency: Compose chờ database sẵn sàng, API tự retry khi kết nối chưa thành công, readiness phản ánh tình trạng kết nối, và ứng dụng tự reconnect sau khi database restart. Những bằng chứng này cho thấy healthcheck, startup dependency và retry runtime là các lớp phối hợp để stack phục hồi có kiểm soát.
