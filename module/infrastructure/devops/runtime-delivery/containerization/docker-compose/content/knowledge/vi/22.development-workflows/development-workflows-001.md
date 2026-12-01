# Kết hợp mã nguồn trên host với runtime trong container

Trong chương **Quy trình phát triển**, Docker Compose giúp lập trình viên giữ **mã nguồn ở máy host** — nơi có IDE, Git, trình soạn thảo và các công cụ quen thuộc — trong khi chạy **runtime cùng dependency trong container**. Đây là một cách tạo môi trường phát triển gần giống nhau giữa các máy: người học sửa file trên host, service trong Compose dùng nội dung đã sửa, còn phiên bản runtime, database, network và cấu hình khởi động được khai báo tập trung.

Ví dụ, dự án Node.js có thể dùng Node 22 trong container mà không yêu cầu cài Node 22 trực tiếp trên laptop. File `src/server.mjs` vẫn nằm trên host và được mount vào container; khi sửa code, tiến trình `node --watch` có thể tự khởi động lại để áp dụng thay đổi. Cùng stack đó có PostgreSQL chạy trong service riêng, dùng named volume cho dữ liệu, secret file cho password và healthcheck để kiểm tra khả năng phục vụ.

Cách làm này chỉ hiệu quả khi hiểu rõ **ranh giới host/container**. Bind mount có thể che nội dung đã được đóng gói trong image; quyền ghi và sự kiện thay đổi file phụ thuộc nền tảng; `localhost` của container không phải `localhost` của host; sửa mã nguồn khác với đổi environment hoặc dependency. Bài này xây dựng một workflow thực hành, chỉ ra lệnh kiểm chứng và cách chọn giữa **bind mount, live reload, Compose Watch và image rebuild**.

## 1. Mô hình: biên tập ở host, thực thi ở container

Hãy phân vai rõ:

| Thành phần | Nơi hoạt động | Công dụng |
| --- | --- | --- |
| IDE, Git và file `src/server.mjs` | Máy host | Sửa mã, review diff, commit, quản lý lịch sử. |
| Docker Compose CLI | Nơi chạy lệnh quản lý project | Đọc cấu hình, yêu cầu Docker Engine tạo/điều chỉnh service. |
| Docker Engine | Linux host, VM của Docker Desktop hoặc máy từ xa | Quản lý container, network, mount và volume. |
| Runtime `node` | Container `api` | Chạy code ứng dụng bằng phiên bản đã chọn trong image. |
| PostgreSQL | Container `db` | Cung cấp dịch vụ dữ liệu cho API qua Docker network. |
| Named volume `db_data` | Lưu trữ do Engine quản lý | Giữ dữ liệu DB qua vòng đời container. |
| Bind mount `./src:/workspace/src` | Liên kết host source với đường dẫn trong container | Cho container thấy bản code đang được sửa trên host. |
| Browser/curl trên host | Máy host | Truy cập API qua cổng được publish của Compose. |

~~~mermaid
flowchart LR
    subgraph Host["Máy phát triển / host"]
        IDE["IDE + Git<br/>./src/server.mjs"]
        Browser["Browser / curl<br/>127.0.0.1:8080"]
    end
    subgraph Engine["Docker Engine / Linux containers"]
        subgraph Network["Compose network backend"]
            API["api<br/>Node.js runtime<br/>/workspace/src/server.mjs"]
            DB["db<br/>PostgreSQL :5432"]
            TEST["tests<br/>Node.js smoke test"]
        end
        VOL[("Named volume<br/>db_data")]
    end
    IDE -->|"Bind mount code"| API
    Browser -->|"Host port 8080 → container 3000"| API
    API -->|"db:5432 (DNS service)"| DB
    TEST -->|"http://api:3000"| API
    DB --> VOL
~~~

Câu chốt: **mã nguồn và môi trường thực thi là hai lớp độc lập nhưng được kết nối có chủ đích**. Chỉnh `src/server.mjs` trên host có thể làm ứng dụng trong container thấy nội dung mới; nhưng chỉ chỉnh file source không tự thay đổi phiên bản Node, thư viện cài trong image, biến môi trường đã gắn cho container hoặc cấu hình `ports`/`networks`.

### Ba loại thay đổi cần phân biệt

1. **Sửa file nguồn được bind mount:** dữ liệu file mới có thể xuất hiện ngay trong container; tiến trình cần *reload* hoặc được file watcher khởi động lại để chạy code mới.
2. **Sửa image/runtime/dependency:** thường phải cài/build lại image và dùng `docker compose up -d --build` để áp dụng container mới. Một bind mount mã nguồn không thay nội dung đã cài trong image.
3. **Sửa `compose.yaml`, environment, ports hoặc mounts:** chạy lại `docker compose up -d` (có thể recreate container); `docker compose restart` không áp dụng một cách chắc chắn các thay đổi cấu hình khi tạo container.

## 2. Bind mount là cầu nối host source với runtime

Cú pháp Compose ngắn thường thấy:

~~~yaml
services:
  api:
    image: node:22-alpine
    working_dir: /workspace
    volumes:
      - "./src:/workspace/src:ro"
    command: ["node", "--watch", "src/server.mjs"]
~~~

Phân tích `./src:/workspace/src:ro`:

- `./src`: **thư mục source trên host** (trong ngữ cảnh project/đường dẫn file Compose).
- `/workspace/src`: **đích bên trong container**.
- `:ro`: container có quyền đọc qua mount; không ghi vào source host qua mount ấy. Host vẫn có thể sửa code bằng IDE.
- `command`: runtime Node chạy file tại đích mount; `--watch` giúp tự restart tiến trình ứng dụng khi phát hiện thay đổi theo khả năng watcher/nền tảng.

Dạng dài rõ ý hơn:

~~~yaml
volumes:
  - type: bind
    source: ./src
    target: /workspace/src
    read_only: true
~~~

**Quan trọng:** `read_only: true` giới hạn chiều **container ghi ra source mount**, không ngăn IDE trên host ghi file. Tuy nhiên, việc host sửa file có được watcher phát hiện ngay không còn phụ thuộc filesystem sharing và runtime watcher.

### Bind mount có thể che file trong image

Giả sử image đã có `/workspace/src/server.mjs` vì Dockerfile dùng `COPY`. Khi bind mount host `./src` lên đúng `/workspace/src`, nội dung thư mục từ image tại đó sẽ **bị che bởi filesystem của mount** trong thời gian container sử dụng mount.

Hệ quả:

- Nếu `./src` trên host thiếu `server.mjs`, container không “tự rơi về file trong image”; chạy ứng dụng có thể lỗi `MODULE_NOT_FOUND`/`ENOENT`.
- Nếu host có bản code khác version đã build, container **chạy bản host mount**, không nhất thiết bản đã được đóng gói.
- Nếu bind cả root project (`./:/workspace`), các thư mục trong image dưới `/workspace` có thể bị che, kể cả thư viện cài trong `node_modules`. Do đó thường nên **mount đúng thư mục source**, giữ dependency trong image hoặc volume riêng với quy trình cài đặt rõ ràng.

### Bind mount không phải image build

| Thao tác | Thay đổi code runtime khi nào? | Có cài dependency mới? |
| --- | --- | --- |
| Sửa `./src/server.mjs` khi đang bind mount | File mới xuất hiện trong container; cần reload/watch để chạy | Không. |
| `docker compose restart api` | Restart tiến trình trong container hiện có, đọc lại file mount | Không tự rebuild image. |
| `docker compose up -d api` | Áp dụng cấu hình service, có thể recreate nếu cần | Không tự cài thư viện mới khi image không đổi. |
| `docker compose up -d --build api` | Build lại service có `build:` rồi áp dụng | Có thể, nếu Dockerfile xây dependency từ package manifest/lockfile. |
| `docker compose build api` | Chỉ build image cho service có `build:` | Có thể, nhưng không tự thay container đang chạy. |
| `docker compose watch` / `up --watch` | Đồng bộ/rebuild theo quy tắc `develop.watch` nếu hỗ trợ | Phụ thuộc hành động `sync`/`rebuild` đã khai báo. |

Không nên dùng `docker compose down --volumes` để “cập nhật code”: lệnh này có thể xóa database và dữ liệu bền vững; việc chỉnh source không đòi xóa named volume.

## 3. Mục tiêu của workflow phát triển có thể tái tạo

Một workflow tốt không chỉ là “mở được trang web”. Nó nên đạt các tiêu chí:

- **Runtime nhất quán:** phiên bản ngôn ngữ/công cụ có thể xác định qua image hoặc Dockerfile; tránh phụ thuộc package cài ngẫu nhiên trên host.
- **Chu kỳ phản hồi ngắn:** sửa code và kiểm tra thay đổi mà không cần build lại cả stack cho mỗi dòng sửa.
- **Dữ liệu có vòng đời rõ:** source ở host, file tạm ở nơi phù hợp, database trong named volume; biết lệnh nào có thể xóa dữ liệu.
- **Truy cập tối thiểu:** API dev chỉ publish qua host loopback; database không publish port nếu chỉ API/tests cần truy cập.
- **Biến và secret tách biệt:** biến không nhạy cảm ở `environment`/`.env` khi phù hợp; password DB từ secret file riêng, không commit lên Git.
- **Kiểm tra dependency:** PostgreSQL có healthcheck; API dùng tên service `db` thay vì `localhost`.
- **Phép thử chạy trong cùng network:** service test có thể gọi `api:3000` và tái tạo ở CI.
- **Dễ dọn dẹp:** `down` dừng/xóa container/network theo project nhưng giữ named volume trừ khi được yêu cầu xóa.
- **Không dùng cấu hình dev làm production một cách máy móc:** source mount, watcher, debug flag và port dev cần được tách khỏi image triển khai thực.

Bài thực hành sau hiện thực các tiêu chí này bằng Node.js standard library để tránh phải cài package bên ngoài. PostgreSQL là dependency để minh họa network, secrets và dữ liệu bền vững; API chỉ thử TCP tới DB, **không thực hiện SQL hay xác thực database**.

## 4. Lab hoàn chỉnh: chỉnh code ở host, Node chạy trong container

### 4.1. Điều kiện và cấu trúc project

Cần Docker Engine/Docker Desktop chạy **Linux containers** và Docker Compose CLI v2; môi trường có thể kéo image `node:22-alpine` và `postgres:16-alpine`. Khi không có network tới registry hoặc image chưa được cache, bước `up` sẽ cần giải quyết yêu cầu pull trước.

Tạo thư mục lab:

~~~text
host-code-runtime-lab/
├── compose.yaml
├── .env
├── src/
│   └── server.mjs
├── tests/
│   └── smoke.mjs
└── secrets/
    └── db_password.txt
~~~

Tạo các thư mục `src`, `tests` và `secrets` **trước khi khởi động**. Đường dẫn bind mount phải trỏ tới nguồn có thật; nếu source thiếu, một số cú pháp/implementation có thể tạo một thư mục host ngoài ý muốn hoặc báo lỗi, gây khó hiểu khi Node không tìm thấy file.

File `.env`:

~~~dotenv
WEB_PORT=8080
~~~

Biến `WEB_PORT` phục vụ **nội suy Compose** ở mục `ports`. Nó không tự xuất hiện trong environment container; muốn truyền một giá trị vào ứng dụng cần khai báo nó ở `services.api.environment` hoặc cơ chế tương ứng.

File `secrets/db_password.txt`: tạo một **mật khẩu phát triển riêng đủ mạnh trên một dòng** bằng công cụ quản lý bí mật hoặc trình soạn thảo. Không tái sử dụng credential thật. Không commit file: thêm `secrets/` vào `.gitignore` hoặc cơ chế ignore tương đương của repository. Không in mật khẩu lên màn hình khi debug.

### 4.2. Server Node.js

Nội dung `src/server.mjs`:

~~~javascript
import http from "node:http";
import net from "node:net";

const CODE_VERSION = "source-v1"; // Sẽ sửa trên host để thử reload.
const host = process.env.HOST ?? "0.0.0.0";
const port = Number(process.env.PORT ?? "3000");
const dbHost = process.env.DB_HOST ?? "db";
const dbPort = Number(process.env.DB_PORT ?? "5432");
const greeting = process.env.APP_GREETING ?? "Hello from Compose";

function tcpReachable(address, targetPort, timeoutMs = 1500) {
  return new Promise((resolve) => {
    const socket = net.createConnection({
      host: address,
      port: targetPort,
    });
    let finished = false;

    function settle(result) {
      if (finished) return;
      finished = true;
      socket.destroy();
      resolve(result);
    }

    socket.setTimeout(timeoutMs, () => settle(false));
    socket.once("connect", () => settle(true));
    socket.once("error", () => settle(false));
  });
}

function sendJson(res, status, value) {
  const body = JSON.stringify(value);
  res.writeHead(status, {
    "Content-Type": "application/json",
    "Content-Length": Buffer.byteLength(body),
  });
  res.end(body);
}

const server = http.createServer(async (req, res) => {
  const pathname = new URL(req.url ?? "/", "http://local.test").pathname;

  if (req.method !== "GET") {
    sendJson(res, 405, { error: "method_not_allowed" });
    return;
  }

  if (pathname !== "/" && pathname !== "/health") {
    sendJson(res, 404, { error: "not_found" });
    return;
  }

  const reachable = await tcpReachable(dbHost, dbPort);
  if (pathname === "/health") {
    sendJson(res, reachable ? 200 : 503, {
      status: reachable ? "ok" : "db_unreachable",
    });
    return;
  }

  sendJson(res, reachable ? 200 : 503, {
    greeting,
    code_version: CODE_VERSION,
    node_version: process.version,
    db_host: dbHost,
    db_tcp_reachable: reachable,
  });
});

server.listen(port, host, () => {
  console.log(
    `api listening on ` + host + ":" + port +
    " code_version=" + CODE_VERSION
  );
});
~~~

Lệnh log dùng cách nối chuỗi để đoạn ví dụ chạy trực tiếp; ứng dụng chỉ in thông tin không nhạy cảm. Trong project thật, tránh log token/password hoặc toàn bộ object `process.env`.

Ý nghĩa:

- `CODE_VERSION` nằm trong **source file trên host**, để chứng minh rằng sửa mã sẽ tác động đến runtime đang chạy trong container.
- `APP_GREETING`, `DB_HOST` và `DB_PORT` lấy từ **environment khi container được tạo**; sửa file source không tự cập nhật environment container.
- `node_version` là phiên bản Node thực sự **trong container**, không phải phiên bản Node trên host.
- `dbHost=db` dùng tên service Compose trên network chung.
- `/health` trả 200 khi mở TCP tới PostgreSQL được; đây chỉ là **TCP reachability**, không kiểm tra username/password hay SQL migration.
- Server bind `0.0.0.0:3000` bên trong container để host publishing và container tests kết nối được. Nó **không** đồng nghĩa API được publish trên mọi địa chỉ host.

### 4.3. Phép thử chạy trong container

Nội dung `tests/smoke.mjs`:

~~~javascript
import assert from "node:assert/strict";

const apiUrl = process.env.API_URL ?? "http://api:3000";
const expectedVersion =
  process.env.EXPECTED_CODE_VERSION ?? "source-v1";

const response = await fetch(apiUrl + "/");
assert.equal(response.status, 200, "API must return HTTP 200");

const body = await response.json();
assert.equal(body.code_version, expectedVersion);
assert.equal(body.db_host, "db");
assert.equal(body.db_tcp_reachable, true);
assert.ok(body.node_version.startsWith("v22."));
assert.equal(typeof body.greeting, "string");

const health = await fetch(apiUrl + "/health");
assert.equal(health.status, 200);

console.log("smoke test passed: " + body.code_version);
~~~

Phép thử này chạy trong container `tests` và gọi `http://api:3000` **qua Docker network**. Từ host, hostname `api` không mặc định là DNS được phân giải; host dùng cổng đã publish, ví dụ `http://127.0.0.1:8080`.

### 4.4. `compose.yaml` hoàn chỉnh

~~~yaml
name: host-code-runtime-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "app"
      POSTGRES_DB: "appdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  api:
    image: node:22-alpine
    init: true
    user: "node"
    working_dir: /workspace
    command: ["node", "--watch", "src/server.mjs"]
    environment:
      HOST: "0.0.0.0"
      PORT: "3000"
      DB_HOST: "db"
      DB_PORT: "5432"
      APP_GREETING: "Hello from Compose"
    volumes:
      - type: bind
        source: ./src
        target: /workspace/src
        read_only: true
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:3000"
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
        - "fetch('http://127.0.0.1:3000/health').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  tests:
    image: node:22-alpine
    profiles:
      - test
    user: "node"
    working_dir: /workspace
    command: ["node", "tests/smoke.mjs"]
    environment:
      API_URL: "http://api:3000"
      EXPECTED_CODE_VERSION: "source-v1"
    volumes:
      - type: bind
        source: ./tests
        target: /workspace/tests
        read_only: true
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy
    restart: "no"

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Tại sao đây là workflow host-source/container-runtime?**

| Khai báo | Hành vi |
| --- | --- |
| `api.image: node:22-alpine` | Cố định dòng runtime Node ở môi trường container, không cần cài Node trên host. |
| `api.working_dir: /workspace` | Giữ đường dẫn chạy chương trình nhất quán. |
| `api.volumes: ./src → /workspace/src` | Source được sửa ở host và đọc từ container. |
| `read_only: true` | Tránh process trong container tự sửa code trên host qua mount. |
| `node --watch src/server.mjs` | Theo dõi thay đổi source được hỗ trợ để restart tiến trình Node, không rebuild image. |
| `user: node` | Chạy API bằng user không đặc quyền có sẵn trong image; cần quyền **đọc** trên bind source. |
| `init: true` | Hỗ trợ tín hiệu và quản lý child process của runtime watcher theo cơ chế Docker. |
| `db` + `db_data` | PostgreSQL chạy tách biệt, dữ liệu cần giữ trong named volume. |
| `db_password` | File mật khẩu riêng cấp cho DB; API và tests không được cấp secret này. |
| `api.healthcheck` | Kiểm tra HTTP và TCP tới DB; không tự reload code hoặc sửa dependency. |
| `tests.profiles: [test]` | Không chạy service test khi phát triển thường ngày; chỉ chạy khi được yêu cầu. |
| `backend` | API, DB và tests liên lạc bằng DNS service, không cần publish cổng DB. |

Trong healthcheck PostgreSQL, `$$POSTGRES_USER` và `$$POSTGRES_DB` escape ký tự `$` để **shell trong container** mở rộng biến sau khi Compose nội suy. Dòng `POSTGRES_PASSWORD_FILE` chứa **đường dẫn file**, không đưa mật khẩu trực tiếp vào environment của container DB.

## 5. Preflight: kiểm tra cấu hình trước khi dựng stack

Trong thư mục gốc lab, xác nhận file đã tồn tại:

~~~text
src/server.mjs
tests/smoke.mjs
secrets/db_password.txt
compose.yaml
.env
~~~

Đặc biệt, `./src` và `./tests` phải là thư mục có các file đã khai báo; secret là file tồn tại và không rỗng. Đối với shell POSIX:

~~~bash
test -f ./src/server.mjs
test -f ./tests/smoke.mjs
test -s ./secrets/db_password.txt
docker compose version
docker compose config -q
docker compose config
~~~

Với shell tương tác, mỗi lệnh `test` thất bại chỉ trả exit code khác 0, **không tự chặn lệnh sau** nếu bạn tiếp tục chạy; để tự động hóa, hãy dùng script với `set -e` hoặc kiểm tra mã lỗi từng bước. `docker compose config -q` kiểm tra mô hình, nhưng **không chứng minh** host bind mount có quyền đọc phù hợp với UID trong container hoặc PostgreSQL sẽ khởi tạo thành công.

Cũng kiểm tra `docker context show` nếu máy có nhiều Docker context hoặc kết nối đến Engine từ xa. Với **remote Engine**, nguồn bind mount phải khả dụng ở **máy chạy Engine**, không phải đương nhiên đọc được từ filesystem máy đang gõ lệnh. Docker Desktop có cơ chế chia sẻ filesystem đặc thù; kiểm tra môi trường thực trước khi kết luận thư mục source sẽ mount như ý.

### Khởi động

~~~bash
docker compose up -d --wait db api
docker compose ps -a
docker compose logs --tail=50 db
docker compose logs --tail=50 api
~~~

`up -d --wait` chờ các service running hoặc healthy theo các healthcheck hiện có trên phiên bản Compose hỗ trợ. Nếu Compose CLI cũ không có `--wait`, dùng `docker compose up -d db api` và đọc `ps`/`logs`. Lần chạy đầu có thể phải pull image và khởi tạo database, nên trạng thái healthy không nhất thiết xuất hiện ngay.

Điều kiện dự kiến:

- `db` healthy và chỉ có cổng `5432` **bên trong Docker network**, không publish ra host.
- `api` healthy khi HTTP server mở cổng container `3000` và TCP tới PostgreSQL được.
- `tests` **không tự chạy** vì có profile `test` và chưa được yêu cầu.
- Named volume `host-code-runtime-lab_db_data` có thể được tạo cho dữ liệu DB.

Nếu cần đổi host port vì `8080` đang bị chiếm, sửa `WEB_PORT=8081` trong `.env` rồi chạy `docker compose up -d api` để áp dụng port mapping mới. Cổng container vẫn là `3000`, hostname service vẫn là `api`.

## 6. Xác nhận runtime Node đang đọc source trên host

Trên máy host:

~~~bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
docker compose port api 3000
~~~

Với `WEB_PORT=8080`, `GET /` dự kiến trả JSON tương tự:

~~~json
{
  "greeting": "Hello from Compose",
  "code_version": "source-v1",
  "node_version": "v22.x.x",
  "db_host": "db",
  "db_tcp_reachable": true
}
~~~

Giá trị `v22.x.x` chỉ biểu diễn ví dụ; runtime trả phiên bản cụ thể của image Node đang chạy.

Bên trong container API:

~~~bash
docker compose exec api node --version
docker compose exec api sh -c 'id; pwd; ls -ln /workspace/src'
docker compose exec api sh -c 'grep "source-v1" /workspace/src/server.mjs'
docker compose exec api printenv DB_HOST
~~~

Lệnh kiểm tra chứng minh ba điều khác nhau:

1. `node --version` phản ánh **runtime trong container**, không phải công cụ Node trên host.
2. `/workspace/src/server.mjs` là file mà container đọc qua **bind mount**.
3. `DB_HOST=db` là environment runtime, còn `db` chỉ có ý nghĩa service DNS từ container cùng network.

Không cần cài Node trên host để chạy `docker compose exec api node --version`, vì lệnh `node` được thực thi **bên trong container**.

### Xem mount thực thay vì đoán

~~~bash
docker compose ps -q api
~~~

Lấy container ID thật, rồi:

~~~bash
docker container inspect <API_CONTAINER_ID>
~~~

Trong `Mounts`, tìm `Type: bind`, `Source` trỏ đến source thật mà Engine nhìn thấy, `Destination: /workspace/src` và `RW: false`. Nếu `Source` không phải thư mục dự tính, kiểm tra đường dẫn tương đối, Docker context và cơ chế file sharing của Desktop.

`<API_CONTAINER_ID>` chỉ là chỗ giữ chỗ: cần thay bằng ID thực do `ps -q` in ra. Không dùng `docker inspect` để công khai toàn bộ environment của service thật nếu nó có thông tin nhạy cảm.

## 7. Sửa code trên host và xem Node tự reload

Thực hiện trong editor trên **host**:

~~~javascript
// src/server.mjs — đổi đúng dòng sau
const CODE_VERSION = "source-v2";
~~~

Lưu file và theo dõi log:

~~~bash
docker compose logs -f api
~~~

Nếu watcher nhận sự kiện thay đổi thành công, Node watch mode sẽ khởi động lại tiến trình chạy source. Log có thể cho biết tiến trình được restart và server lại listening với `code_version=source-v2`. Bấm Ctrl+C để **dừng theo dõi log**, không dừng container đang chạy.

Xác nhận từ host:

~~~bash
curl http://127.0.0.1:8080/
docker compose ps -q api
~~~

Kết quả `GET /` dự kiến đổi `code_version` thành `source-v2`, trong khi **container ID không cần đổi**. Node watch khởi động lại tiến trình ứng dụng trong container, không phải Compose tạo lại container hay build lại image.

**Cần phân biệt ba tình huống:**

| Quan sát | Giải thích |
| --- | --- |
| File trong container đã có `source-v2` và HTTP cũng trả `source-v2` | Bind mount và watcher đều hoạt động. |
| File trong container là `source-v2` nhưng HTTP vẫn trả `source-v1` | Bind mount hoạt động, nhưng watcher chưa reload; cần kiểm tra watcher hoặc restart tiến trình. |
| File trong container vẫn là `source-v1` | Bind source sai đường dẫn, file host chưa lưu, file sharing/remote Engine không đồng bộ hoặc container cũ không có mount mong muốn. |

### Khi watcher không nhận thay đổi file

Trên một số hệ thống Docker Desktop, VM/file sharing, filesystem mạng hoặc editor thay file theo cách đặc biệt, các **filesystem events** có thể không tới watcher đúng như trên native Linux. Khi đó:

1. Xác minh nội dung file đã đổi **bên trong container** bằng `docker compose exec api grep ...`.
2. Kiểm tra log watcher và phiên bản Node đang chạy.
3. Có thể dùng `docker compose restart api` để **đọc lại source bind** trong lab khi sự kiện watch không ổn định.
4. Với framework hỗ trợ polling, cấu hình đúng tùy chọn polling của framework, cân nhắc CPU/IO do polling tạo ra.
5. Khi cần đồng bộ file ổn định hơn trên hệ thống có bind-mount events hạn chế, cân nhắc **Compose Watch** với `develop.watch` theo khả năng CLI/runtime.

Đừng mặc định `docker compose up --build` cho mỗi lần save file: nếu source đã bind và watcher hoạt động, rebuild thường không cần. Ngược lại, nếu source nằm **trong image**, thay file host không tự ảnh hưởng image nếu không có bind/sync.

## 8. Chạy integration smoke test trong cùng Docker network

Trong project lab:

~~~bash
docker compose --profile test run --rm tests
~~~

Compose tạo container tác vụ `tests`, mount `./tests`, cho nó tham gia network `backend` rồi chạy Node `tests/smoke.mjs`. Test dùng địa chỉ `http://api:3000`, không phải `http://localhost:3000` — vì `localhost` trong container test là **chính container test**, không phải API.

Khi source vẫn là `source-v1` và API/DB healthy, test dự kiến in:

~~~text
smoke test passed: source-v1
~~~

Sau khi đã sửa `CODE_VERSION` thành `source-v2`, bản test mặc định sẽ **cố ý thất bại** do `EXPECTED_CODE_VERSION` vẫn là `source-v1`. Đây là dấu hiệu quan trọng: test đang xác nhận **đúng phiên bản code**. Có thể chạy:

~~~bash
docker compose --profile test run --rm -e EXPECTED_CODE_VERSION=source-v2 tests
~~~

Dự kiến:

~~~text
smoke test passed: source-v2
~~~

Khi test thất bại, `docker compose run` thường trả exit code khác 0; một pipeline CI nên coi đó là lỗi, không nuốt lỗi bằng `|| true` hoặc tương đương.

**Giới hạn test:** đây là kiểm thử HTTP và TCP dependency, **chưa phải kiểm thử câu lệnh SQL** hay chứng minh secret PostgreSQL đúng cho một client. Để kiểm thử DB integration thật, cần client/driver, migration và credential được cấp qua cơ chế thích hợp, không copy secret vào mã test.

### Vì sao dùng profile cho test?

Service test không cần chạy lâu dài ở chế độ phát triển. Với `profiles: [test]`, khi gọi `docker compose up -d` thông thường, Compose không khởi động test container; khi cần, `--profile test run --rm tests` tạo tác vụ ngắn rồi loại bỏ container sau khi kết thúc.

Mô hình này có lợi trong CI hoặc chạy smoke test sau thay đổi, nhưng nhớ rằng `depends_on`/healthcheck chỉ là **điều kiện hỗ trợ khởi động**; chính test phải xác thực hành vi nghiệp vụ.

## 9. Mã nguồn, dependency và dữ liệu runtime không nên trộn vào một mount

Với Node/Python/Java, việc bind toàn bộ repository vào thư mục làm việc container có thể che dependency hoặc artifact được build sẵn trong image.

### Trường hợp Node có `node_modules`

Một Dockerfile phổ biến:

~~~dockerfile
FROM node:22-alpine

WORKDIR /workspace
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/

CMD ["node", "src/server.mjs"]
~~~

Sau đó nếu Compose dùng:

~~~yaml
volumes:
  - "./:/workspace"
~~~

toàn bộ `/workspace` bị che bởi thư mục host. Thư mục `node_modules` mà `npm ci` tạo trong image ở `/workspace/node_modules` có thể **không nhìn thấy**, dẫn tới `Cannot find package` khi runtime cần dependency.

Một giải pháp thường dễ kiểm soát hơn là **chỉ bind source**:

~~~yaml
volumes:
  - "./src:/workspace/src:ro"
~~~

Khi đó `node_modules` trong image vẫn ở `/workspace/node_modules`. Nếu dự án cần sửa cả file template/config trên host, hãy mount thêm **đúng thư mục tương ứng**, tránh bind toàn bộ workspace mà không hiểu tác động.

### Khi nào cần một volume riêng cho dependency?

Một số workflow dùng:

~~~yaml
volumes:
  - "./:/workspace"
  - "node_modules_cache:/workspace/node_modules"

# Top-level:
volumes:
  node_modules_cache: {}
~~~

Đây chỉ là **phương án minh họa**, không phải cấu hình bắt buộc của lab; không tự thêm vào `compose.yaml` chính. Nó tách thư mục dependency trong container khỏi thư mục host, nhưng tạo thêm vấn đề **đồng bộ version của dependency**: named volume cũ có thể giữ `node_modules` từ lần cài đặt trước, ngay cả khi image mới có thư viện khác. Muốn dùng, phải có quy trình cài/migrate dependency vào volume và kiểm tra lockfile, không kỳ vọng Docker tự làm mọi việc.

**Nguyên tắc an toàn cho người mới:** nếu có thể, dùng Dockerfile cài dependency theo lockfile, bind **chỉ** source cần chỉnh và rebuild khi manifest/lockfile thay đổi. Không tự đưa `node_modules` của host (có thể được build cho hệ điều hành/kiến trúc khác) vào Linux container.

### Bảng quyết định thay đổi

| Thay đổi | Cần gì? | Vì sao? |
| --- | --- | --- |
| Sửa `server.mjs` đang bind, watcher hoạt động | Lưu file, quan sát reload và chạy test | Runtime đọc source mới qua mount. |
| Sửa `server.mjs` nhưng watcher không hoạt động | Restart process/container hoặc cấu hình watcher | Bind chỉ đồng bộ byte của file, không bắt chương trình reload. |
| Thay `package.json`/`package-lock.json` và Dockerfile cài deps | Build lại image rồi áp dụng container | Các gói cài trong image phải khớp lockfile. |
| Thay `Dockerfile` hoặc phiên bản Node base | Build/pull image thích hợp, recreate service | Runtime không đổi chỉ vì source mount cập nhật. |
| Thay `WEB_PORT` trong `.env` | `docker compose up -d api` | Host port là cấu hình container, cần áp dụng mapping mới. |
| Thay `APP_GREETING` trong `environment` | `docker compose up -d api` để áp dụng container mới | Environment được cấp khi container tạo, watcher không nạp lại Compose. |
| Thay file secret của DB | Quy trình rotation/restart/recreate có kiểm soát theo image | PostgreSQL với data volume cũ không tự đổi password SQL. |
| Thay schema/migration DB | Migration/rollback theo ứng dụng và backup | Volume giữ dữ liệu, thay code không tự áp schema. |

## 10. Bind mount và Compose Watch là hai cơ chế khác nhau

Docker Compose hỗ trợ workflow khác với bind mount ở các phiên bản có tính năng **Compose Watch**: khai báo `develop.watch` để đồng bộ file vào container hoặc rebuild image khi một nhóm file thay đổi.

Ví dụ **mang tính phương án độc lập** (không ghép trực tiếp vào lab chính đã bind cùng target):

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    working_dir: /workspace
    command: ["node", "--watch", "src/server.mjs"]
    develop:
      watch:
        - action: sync
          path: ./src
          target: /workspace/src
        - action: rebuild
          path: ./package-lock.json
~~~

Ý nghĩa:

- `sync`: Compose Watch quan sát thư mục `./src` trên host và **đồng bộ thay đổi vào target trong container**.
- `rebuild`: khi lockfile thay đổi, yêu cầu build lại image và cập nhật service theo cơ chế tính năng.
- `node --watch` bên trong container vẫn chịu trách nhiệm **restart tiến trình khi file được cập nhật**; sync file không tự bảo đảm framework reload.
- `develop.watch` **không đồng nghĩa** một bind mount liên tục; nó là workflow theo sự kiện được Compose quản lý.

Để ví dụ `develop.watch` chạy thực, Dockerfile phải **copy source và dependency vào image**, service phải build được, và target cần có quyền ghi cho cơ chế sync. Cần Compose version/implementation hỗ trợ action tương ứng, khả năng chạy được trên Engine đích và file watcher tương thích; `action: rebuild` chỉ có ý nghĩa nếu service có `build:` phù hợp.

Một Dockerfile minh họa đi kèm phương án Watch cho ứng dụng Node không có package ngoài:

~~~dockerfile
FROM node:22-alpine
WORKDIR /workspace
COPY src/ ./src/
CMD ["node", "--watch", "src/server.mjs"]
~~~

Ở phương án này, mặc định nên **không mount bind `./src` vào cùng `/workspace/src`** khi dùng `sync`, vì hai cơ chế cùng quản lý target sẽ gây hành vi khó hiểu hoặc không được hỗ trợ.

Lệnh phổ biến khi Compose đã hỗ trợ Watch:

~~~bash
docker compose up --watch
~~~

hoặc chạy service trước rồi theo dõi:

~~~bash
docker compose watch
~~~

**Không dùng cú pháp trên như lệnh thay thế ngay cho lab chính nếu chưa tạo Dockerfile và cấu hình Watch riêng.** Trong lab chính, watcher là **Node `--watch`** và source đến từ **bind mount**. Với Watch, việc đồng bộ/rebuild phụ thuộc `develop.watch` và phiên bản Compose đang chạy.

### Khi nào chọn cách nào?

| Cách | Phù hợp khi | Đánh đổi |
| --- | --- | --- |
| Bind source + runtime watch | Docker Engine/host file sharing hoạt động tốt; cần edit-run nhanh | Event file từ bind mount có thể không ổn định trên một số nền tảng. |
| Bind source + restart thủ công | Dự án nhỏ hoặc không có watcher | Mỗi lần sửa phải restart tiến trình/container. |
| Compose Watch `sync` | Cần cơ chế đồng bộ theo sự kiện được Compose quản lý | Cần phiên bản hỗ trợ, quyền sync và cấu hình action/path chính xác. |
| Compose Watch `rebuild` | Manifest, dependency hoặc artifact cần image mới | Build có chi phí, không nhanh như chỉ reload process. |
| Build image + chạy không bind | Kiểm thử release, staging, production, môi trường cần bất biến | Chu kỳ sửa code chậm hơn nhưng dễ đối soát version image. |

## 11. Vấn đề quyền và hiệu năng khi mount source

Trên Linux Engine, container đọc/ghi file bind mount thông qua filesystem host với cơ chế quyền và ánh xạ user namespace liên quan. Với `user: "node"` trong lab, source cần **đọc được** bởi UID/GID mà image dùng cho user `node`.

Lệnh kiểm tra:

~~~bash
docker compose exec api sh -c 'id; ls -ldn /workspace/src'
docker compose exec api sh -c 'ls -ln /workspace/src/server.mjs'
docker compose exec api sh -c 'test -r /workspace/src/server.mjs && echo readable'
~~~

Nếu ứng dụng cần ghi file cache hoặc artifact, không chuyển tất cả source mount thành `rw` mà không suy nghĩ. Nên:

1. Xác định **đường dẫn thật sự cần ghi**.
2. Đặt nó vào named volume, tmpfs hoặc thư mục host chuyên dụng theo vòng đời dữ liệu.
3. Cấp UID/GID, group permissions và ACL ở phạm vi tối thiểu.
4. Không dùng `chmod -R 777` hoặc chạy app root như phương án mặc định.
5. Kiểm tra read/write bằng chính user của ứng dụng sau khi mount.

### Linux, macOS, Windows và remote Engine

- **Linux Engine trực tiếp:** bind mount bám sát quyền và đường dẫn host; UID/GID số thường quan trọng.
- **Docker Desktop trên macOS/Windows:** source đi qua lớp file sharing với Linux VM; watcher và hiệu năng có thể khác native Linux. File trong repository lớn có thể khiến thao tác I/O nhiều và độ trễ cao.
- **Windows path, newline và case-sensitivity:** đường dẫn, chữ hoa/chữ thường và CRLF của script có thể gây lỗi khi vào Linux container; chuẩn hóa tên file và line ending theo nhu cầu.
- **Remote Engine:** bind source path thuộc filesystem của **host chạy daemon**, không mặc định là thư mục local của máy điều khiển. Trong trường hợp này, cân nhắc clone/build source ở remote, dùng Compose Watch sync hoặc image build/push phù hợp.
- **Rootless/user namespace/SELinux:** quyền host và policy có thể chặn mount hoặc đọc/ghi dù `ls -l` trông phù hợp; chẩn đoán theo nền tảng, không áp một công thức chown cho mọi máy.

### Hiệu năng và thư mục nhiều file

Bind mount nguyên repository lớn có thể làm watcher quét hàng chục nghìn file, đặc biệt với `node_modules`, cache, build output hoặc Git metadata. Mount ít thư mục cần thiết; tránh watch thư mục generated output tạo vòng lặp reload; cấu hình ignore ở watcher/Compose Watch theo hỗ trợ; và đo hiệu năng thực thay vì coi mọi máy giống nhau.

## 12. Config, secret, network và data volume trong workflow dev

Dù source ở host, các thành phần còn lại vẫn cần tổ chức có chủ đích.

### Environment và source code đổi theo vòng đời khác nhau

Giả sử đổi:

~~~yaml
environment:
  APP_GREETING: "Hello from changed Compose env"
~~~

Lưu file `compose.yaml` không tự sửa environment của container đang chạy. Node `--watch` chỉ theo dõi source/module, **không quản lý việc Compose thay environment**. Cần:

~~~bash
docker compose config
docker compose up -d api
curl http://127.0.0.1:8080/
~~~

Nếu Compose nhận thấy thay đổi cấu hình tạo container, nó sẽ recreate để cấp environment mới. Trường hợp không chắc, đọc `docker compose exec api printenv APP_GREETING` và `docker compose ps -q api`.

### Container gọi database qua tên service

Từ API, hostname PostgreSQL là `db` vì hai service tham gia network `backend`. Không đặt `DB_HOST=localhost` để gọi DB container khác. Port `5432` ở đây là **port container**, không phải host port.

Vì DB không khai báo `ports`, host không truy cập trực tiếp DB qua `localhost:5432` chỉ bằng YAML lab. Đây là lựa chọn giảm bề mặt truy cập khi API/tests mới là client thực sự của DB.

### Secret và named volume không phải một phần source code hot reload

- `secrets/db_password.txt` là **file nguồn secret** ở project/host. Compose cấp file đó cho service `db`; API không được cấp secret.
- `db_data` là **named volume** cho dữ liệu PostgreSQL. Nó có thể tồn tại qua `docker compose down` và `up`. Nếu đổi cấu hình/source API, không cần xóa DB volume.
- Thay file password không tự thay password user đã lưu trong PostgreSQL sau khi data directory được khởi tạo. Rotation cần quy trình quản trị DB và cập nhật client phù hợp.
- Không để IDE/hot reload tự log secret hoặc copy secret vào bundle/source/image.

Một môi trường dev tiện lợi không nên trở thành lý do bỏ xác thực, lưu credential thật trong Git, hoặc publish database ra host mà không có nhu cầu.

## 13. Workflow hằng ngày: sửa → quan sát → test → dọn

Một vòng làm việc ngắn có thể diễn ra như sau:

~~~mermaid
flowchart TD
    E["Mở project trên host và kiểm tra Compose config"]
    U["docker compose up -d --wait db api"]
    S["Sửa file ./src/server.mjs trong IDE"]
    R["Node --watch phát hiện và reload trong container"]
    C["curl / hoặc /health từ host"]
    T["docker compose --profile test run --rm tests"]
    D{"Kết quả đúng?"}
    F["Đọc logs, kiểm tra bind, DNS, runtime"]
    N["Commit code và test"]
    X["docker compose down (giữ volume)"]
    E --> U --> S --> R --> C --> T --> D
    D -->|"Không"| F --> S
    D -->|"Có"| N --> X
~~~

Lệnh tham khảo theo thứ tự:

~~~bash
docker compose config -q
docker compose up -d --wait db api
docker compose ps -a
docker compose logs -f api
~~~

Sau khi lưu code và dừng theo dõi log bằng Ctrl+C:

~~~bash
curl http://127.0.0.1:8080/
docker compose --profile test run --rm tests
docker compose down
~~~

Với biến thể đã đổi `CODE_VERSION` sang `source-v2`, truyền `EXPECTED_CODE_VERSION=source-v2` cho test như mục 8. Tập lệnh trên minh họa quy trình; không nên chạy lệnh test với kỳ vọng `source-v1` nếu source đã đổi sang `v2`.

**Không sử dụng `down --volumes` để kết thúc mỗi phiên phát triển** nếu muốn giữ dữ liệu DB. Nếu cần reset database cho bài thực hành, phải chấp nhận thao tác xóa dữ liệu của project lab và kiểm tra đúng project/volume trước khi dùng lệnh phá hủy.

### Các lệnh vận hành theo mục tiêu

| Mục tiêu | Lệnh phù hợp | Lưu ý |
| --- | --- | --- |
| Xem mô hình Compose sau nội suy | `docker compose config` | Không chứng minh watcher đã reload. |
| Khởi động API và DB | `docker compose up -d --wait db api` | Cần file secret và source đúng trước đó. |
| Quan sát log reload | `docker compose logs -f api` | Ctrl+C chỉ ngừng follow log. |
| Chạy lệnh trong runtime container | `docker compose exec api node --version` | Không cần cài Node trên host. |
| Chạy test ngắn rồi dọn container test | `docker compose --profile test run --rm tests` | Test dùng `api:3000`, không dùng localhost. |
| Áp dụng thay đổi environment/ports | `docker compose up -d api` | Có thể recreate service, xem `ps`/`inspect`. |
| Dừng mà giữ container | `docker compose stop api` | Có thể `start api` lại. |
| Gỡ stack nhưng giữ DB volume | `docker compose down` | Named volume mặc định vẫn còn. |
| Xóa cả volume lab có chủ đích | `docker compose down --volumes` | **Mất dữ liệu**; không dùng mặc định. |

## 14. Tách môi trường phát triển và image triển khai

Bind mount là công cụ phát triển, không phải hợp đồng triển khai production. Với release, thông thường cần image tự chứa code đã được kiểm thử:

~~~dockerfile
FROM node:22-alpine

WORKDIR /workspace
COPY src/ ./src/
USER node
EXPOSE 3000

CMD ["node", "src/server.mjs"]
~~~

Đây là Dockerfile tối giản cho ứng dụng không có package ngoài, minh họa **đóng gói source vào image**. Một project có package dependencies cần `COPY package.json package-lock.json` và `npm ci` ở bước phù hợp, đồng thời xác nhận quyền file/user. Dùng build/push/tag digest theo quy trình CI; không dùng trực tiếp image dev có bind host source để bảo đảm bản phát hành có thể tái tạo.

Trong thực tế, có thể giữ cấu hình chung ở `compose.yaml` và cấu hình chỉ dành cho dev ở `compose.dev.yaml`, ví dụ:

~~~yaml
services:
  api:
    volumes:
      - "./src:/workspace/src:ro"
    command: ["node", "--watch", "src/server.mjs"]
    ports:
      - "127.0.0.1:8080:3000"
~~~

Đoạn này là **minh họa override dành cho dev**, không phải file bổ sung phải ghép với lab chính (lab đã có bind mount và port). Với Compose merge, port/mount/environment có quy tắc ghép riêng; đừng kỳ vọng một file production chỉ bỏ key dev thì key ấy tự biến mất nếu nằm ở file nền. Thiết kế **base tối thiểu + dev override + prod override** tách biệt ngay từ đầu để tránh mang watcher, bind source và debug env sang production.

### Khác biệt reproducibility giữa dev và release

- **Dev:** code chủ động thay đổi trên host, container runtime có thể reload, dữ liệu DB có thể giữ giữa nhiều lần chạy để thử nghiệm.
- **CI integration:** test chạy với source/revision đã xác định, image/runtime và DB fixture rõ ràng, container test có exit code, dọn dữ liệu test theo chính sách.
- **Release/prod:** code và dependency được đóng gói, version image rõ; không phụ thuộc thư mục code trên laptop developer hoặc hot reload.

Không nên lấy tính tiện của bind mount để đánh đổi tính lặp lại của pipeline. Một tập test chỉ chạy được trên máy có source mount nhưng không chạy được với image đã build là tín hiệu cần bổ sung bước build+test image.

## 15. Chẩn đoán khi source ở host không khớp runtime

Quy trình gỡ lỗi nên đi từ **source → mount → runtime process → network → service dependencies**.

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 api
docker compose logs --tail=100 db
docker compose exec api sh -c 'id; pwd; ls -ln /workspace/src'
docker compose exec api node --version
docker compose port api 3000
~~~

| Triệu chứng | Nguyên nhân hay gặp | Cách xác minh và xử lý |
| --- | --- | --- |
| Host sửa `server.mjs` nhưng API vẫn trả `source-v1` | Watcher không nhận sự kiện hoặc source file khác | `exec grep` xem file trong container trước; xem log watch, restart có kiểm soát. |
| File container vẫn là bản cũ | Bind sai `source`/`target`, remote daemon, host chưa lưu | `docker compose config` và `docker inspect Mounts`; kiểm tra Docker context. |
| Node báo `Cannot find module` | Thiếu file bind, sai working_dir hoặc mount toàn workspace che file của image | Xem `pwd`, `ls`, cấu hình mount; bind source chọn lọc. |
| Có file nhưng báo `Permission denied` | User `node` không đọc được source hoặc thư mục cha | `id`, `ls -ldn`, ACL/host mapping; cấp quyền tối thiểu. |
| Container ghi file rồi host thấy file thuộc root | Service chạy root với bind mount `rw` | Cấu hình UID/GID và quyền phù hợp; tránh ghi artifacts vào source khi không cần. |
| Watcher ăn CPU cao | Quét thư mục lớn hoặc polling quá rộng | Chỉ watch/source mount đúng thư mục, ignore generated output. |
| Host `curl localhost:3000` không được | Nhầm port container `3000` với host port `8080` | `docker compose port api 3000` và xem `ports`. |
| Tests gọi `localhost:3000` và thất bại | Localhost của tests không phải API | Dùng `http://api:3000` trên network chung. |
| API không phân giải được `db` | Hai service không chung network hoặc DB không chạy | `config`, `ps`, network inspect; xem `DB_HOST`. |
| API healthcheck báo unhealthy | DB chưa sẵn sàng, Node chưa lắng nghe hoặc TCP không được | Xem log DB/API, healthcheck, DNS và cổng 5432. |
| Sửa `APP_GREETING` nhưng response không đổi | Environment cũ của container chưa được recreate | Chạy `up -d api` và `exec printenv APP_GREETING`. |
| Thêm package nhưng Node không import được | Dependency chưa cài vào image/volume | Cập nhật Dockerfile/lockfile, build image và recreate. |
| `docker compose up --build` không làm gì với source | Service chỉ dùng `image: node:22-alpine`, không có `build:` | Bind source và watcher là cơ chế lab; build chỉ dùng cho service có Dockerfile. |
| PostgreSQL đổi password source nhưng không nhận password mới | Data volume cũ đã khởi tạo user | Rotation password qua DB, không xóa volume. |
| Bind mount chạy trên Linux nhưng không sync trên Desktop | File sharing/event delivery khác nhau | Kiểm tra mount content, xem Watch/polling và phiên bản Engine. |
| Cổng `8080` không bind được | Port host đã bị chiếm | Đổi `WEB_PORT` rồi `up -d api`; không tự publish `0.0.0.0`. |
| App hoạt động nhưng test mặc định fail sau code đổi v2 | `EXPECTED_CODE_VERSION` vẫn là `source-v1` | Truyền kỳ vọng v2 hoặc cập nhật test có chủ đích. |
| Sau `down` dữ liệu DB vẫn còn | Named volume tồn tại như thiết kế | Xác minh tên volume; chỉ xóa khi thực sự cần reset lab. |

### Ba phép thử khoanh lỗi nhanh

**Một — mount:** nội dung `/workspace/src/server.mjs` bên trong container có giống file vừa sửa trên host không? Nếu không, watcher không phải nghi phạm đầu tiên; kiểm tra bind source/path/daemon.

**Hai — runtime:** nếu file trong container đúng, process Node có restart và đang đọc đúng file không? Kiểm tra `command`, `working_dir`, logs và Node `--watch`.

**Ba — giao tiếp:** nếu API trả source đúng nhưng healthcheck lỗi, xem network và PostgreSQL. Chạy app trong container không đồng nghĩa DB luôn healthy hoặc DNS `db` luôn phân giải được.

## 16. Bài tập thực hành

**Bài 1 — Vẽ ranh giới.** Hãy xác định nơi đặt IDE/Git, file `server.mjs`, Docker Engine, Node runtime, DB và named volume trong lab. Phân tích hai đường request: browser host → API và container tests → API.

**Bài 2 — Dựng lab.** Tạo đúng file `compose.yaml`, `src/server.mjs`, `tests/smoke.mjs` và secret file. Chạy `docker compose config -q`, `up -d --wait db api`, rồi đọc log và gọi `GET /`. Ghi nhận Node version trả về.

**Bài 3 — Bind mount read-only.** Tại sao `./src:/workspace/src:ro` vẫn cho phép lập trình viên sửa code trong IDE host? Lệnh nào chứng minh mount đang có `RW: false`? Vì sao nên hạn chế container ghi source?

**Bài 4 — Hot reload.** Đổi `CODE_VERSION` từ `source-v1` sang `source-v2` trên host. Theo dõi log và HTTP response. Nếu file trong container đã v2 nhưng response vẫn v1, bạn kiểm tra gì trước khi rebuild image?

**Bài 5 — Test trong network.** Chạy `docker compose --profile test run --rm tests`. Vì sao test dùng `api:3000` thay vì `localhost:8080`? Sau khi sửa source v2, làm thế nào đổi kỳ vọng của test bằng `-e`?

**Bài 6 — Source khác runtime.** Giả sử laptop có Node 24 nhưng container dùng `node:22-alpine`. Lệnh nào cho biết runtime thật? IDE có nhất thiết cần Node 22 trên host để sửa file và chạy Compose hay không?

**Bài 7 — Bind che dependency.** Một Dockerfile chạy `npm ci` vào `/workspace/node_modules`, nhưng Compose bind toàn repository vào `/workspace`. Tại sao container có thể thiếu thư viện? Hãy thiết kế cách chỉ mount `src` hoặc quản lý `node_modules` riêng.

**Bài 8 — Đổi environment.** Thay `APP_GREETING` trong Compose nhưng không sửa source. Vì sao Node watch có thể không cập nhật giá trị? Lệnh nào áp dụng thay đổi và cách kiểm tra bằng `printenv`?

**Bài 9 — Đổi cổng host.** Đặt `WEB_PORT=8081`. So host port, container port và hostname `api` trên network. Vì sao tests vẫn có thể dùng `api:3000` mà không đổi?

**Bài 10 — Database và secrets.** PostgreSQL chỉ chạy trên `backend`, password được cấp qua `POSTGRES_PASSWORD_FILE` và named volume chứa dữ liệu. Vì sao API không cần host publish cổng 5432? Tại sao không đưa password vào `server.mjs`?

**Bài 11 — Compose Watch.** So cơ chế bind mount + Node `--watch` với `develop.watch` action `sync`/`rebuild`. Vì sao không nên cấu hình đồng thời sync và bind mount tại cùng target mà không có thiết kế rõ?

**Bài 12 — Quyền và đa nền tảng.** Service chạy user `node` nhưng bind source trên Linux host thuộc root mode `700`. Lỗi có thể xuất hiện gì? Trên Docker Desktop Windows/macOS, giả định UID/GID và file events có thể khác như thế nào?

**Bài 13 — CI và production.** Hãy đề xuất workflow: sửa source trên host → smoke test container → build image đóng gói source → test image → publish release. Vì sao production không nên phụ thuộc bind mount từ laptop?

**Bài 14 — Sự cố stale runtime.** `docker compose config` đúng, file mount đúng, nhưng code runtime vẫn cũ. Hãy viết trình tự 5 bước để phân biệt watcher, command, working_dir, container ID và image build.

**Bài 15 — Dữ liệu bền vững.** Sau `docker compose down` rồi `up` lại, PostgreSQL còn dữ liệu cũ nhưng source vẫn ở host. Điều này có đúng không? `down --volumes` có rủi ro gì nếu dự án chứa dữ liệu quan trọng?

**Tiêu chí đạt:** bạn biết phối hợp source trên host với runtime/container dependency; kiểm tra bind mount và Node version thực, làm hot reload đúng tầng, chạy smoke test qua service DNS, tránh che dependency trong image, áp dụng riêng code/env/image changes, kiểm soát quyền và platform differences, đồng thời bảo vệ secret và dữ liệu bền vững.

## Ghi nhớ

**Workflow phát triển với Docker Compose nên tách rõ “sửa source ở host” khỏi “chạy runtime và dependency trong container”.** Bind mount đưa file host tới đường dẫn container, nhưng file mới chỉ được **thực thi** khi chương trình reload/restart; `node --watch` hoặc Compose Watch hỗ trợ chu kỳ sửa nhanh tùy nền tảng. Mã nguồn không thay phiên bản runtime hay environment khi tạo container. Khi thêm dependency, đổi Dockerfile hoặc cấu hình Compose, cần build/recreate thích hợp; khi test container gọi service khác, dùng **tên service và cổng nội bộ**, không dùng localhost của container. Giữ database trong named volume, secret ngoài source code, chỉ publish cổng cần thiết qua host và không mang bind mount/hot reload của môi trường phát triển sang production một cách vô thức.
