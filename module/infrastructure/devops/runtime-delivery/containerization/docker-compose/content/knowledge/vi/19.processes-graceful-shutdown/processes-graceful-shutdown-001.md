# Hiểu vai trò PID 1 và cách tiến trình nhận tín hiệu trong container

Trong chương **Tiến trình và dừng an toàn** của module **DEVOPS_DOCKER_COMPOSE**, không chỉ cần biết cách `docker compose up -d` đưa nhiều service lên trạng thái chạy, mà còn cần biết **điều gì xảy ra với ứng dụng khi dừng, khởi động lại hoặc tạo lại container**. Nếu tiến trình không nhận hoặc không xử lý tín hiệu dừng đúng cách, API có thể cắt ngang request, worker bỏ dở tác vụ, bộ đệm chưa được flush và quá trình cập nhật bị kéo dài cho tới lúc Docker buộc phải kết thúc container.

Trung tâm của vấn đề là **PID 1 trong container**: tiến trình có định danh số 1 trong PID namespace của container, nhận tín hiệu dừng từ Docker, đồng thời có trách nhiệm đặc biệt trong việc quản lý các tiến trình con nếu nó đóng vai trò init. Bài học tập trung vào cách tín hiệu đến PID 1, sự khác nhau giữa **exec form và shell wrapper**, và cách thiết kế **graceful shutdown** bằng `stop_signal`, `stop_grace_period` và, khi cần, `init: true` trong Compose.

Sau bài học, bạn sẽ có thể:

- Giải thích **PID 1 là ai** trong một container và vì sao hành vi xử lý signal khác với tiến trình thông thường.
- Phân biệt `SIGTERM` (cơ hội dọn dẹp) với `SIGKILL` (buộc kết thúc, không thể bắt).
- Dùng `exec` để tiến trình ứng dụng nhận signal trực tiếp, tránh shell wrapper làm thất lạc tín hiệu.
- Hiểu vai trò của **tiny init** khi khai báo `init: true` và vấn đề **zombie process**.
- Thực hành dừng một Node.js HTTP server đang xử lý request và quan sát thời gian drain.
- Chọn timeout dừng phù hợp, chẩn đoán log/exit code, bảo vệ volume, secrets và các service phụ thuộc trong stack.

## 1. PID 1 trong container là gì?

Linux gán một **PID** (Process ID) cho mỗi tiến trình. Container dùng PID namespace thường có một tiến trình được nhìn thấy là **PID 1 bên trong namespace đó**. Đây thường là tiến trình chính do Docker khởi động từ image/Compose; với `init: true`, một init nhỏ có thể giữ PID 1 và ứng dụng nằm ở PID khác.

Ví dụ hai trường hợp:

```mermaid
flowchart LR
    subgraph A["Container A: chạy ứng dụng trực tiếp"]
        APP["PID 1: node server.js"]
        CHILD["PID khác: tiến trình con nếu có"]
        APP --> CHILD
    end
    subgraph B["Container B: init: true"]
        INIT["PID 1: tiny init"]
        APP2["PID 2 hoặc PID khác: ứng dụng"]
        CHILD2["Tiến trình con"]
        INIT --> APP2
        APP2 --> CHILD2
    end
    D["Docker stop"] -->|"Signal tới PID 1"| APP
    D -->|"Signal tới PID 1"| INIT
    INIT -->|"Forward signal"| APP2
```

**PID bên trong container không nhất thiết bằng PID nhìn thấy trên Docker host.** Cùng một tiến trình có thể mang các PID khác nhau khi nhìn từ các namespace. Vì vậy, dùng `docker compose top SERVICE` để xem tiến trình từ host không nhất thiết hiển thị `1`; cần quan sát `ps` hoặc `/proc/1` **bên trong container** khi muốn xác định PID 1 của namespace.

### Tại sao PID 1 đặc biệt?

Trong Linux, PID 1 là tiến trình init của PID namespace, có một số ngữ nghĩa đặc biệt:

1. **Nhận tín hiệu điều khiển vòng đời từ Docker.** Với cơ chế dừng thông thường, Docker gửi tín hiệu dừng được cấu hình tới tiến trình chính/PID 1 của container, chứ không tự gửi trực tiếp tới mọi tiến trình con.
2. **Quy tắc tín hiệu mặc định có khác biệt.** Trên Linux, tiến trình ở vị trí init có thể không bị kết thúc bởi một số tín hiệu có hành động mặc định là terminate khi nó không cài handler tương ứng. Vì vậy, không nên dựa vào giả định “SIGTERM chắc chắn giết được PID 1 ngay cả khi ứng dụng không xử lý tín hiệu”.
3. **Thu gom tiến trình con đã kết thúc.** Khi tiến trình con thoát, cha phải gọi `wait`/`waitpid` tương ứng để thu hồi trạng thái kết thúc. Init trong PID namespace cũng cần xử lý các tiến trình mồ côi được nhận làm con và tránh tích lũy **zombie**.

Điểm số 2 không đồng nghĩa **PID 1 miễn nhiễm với mọi signal**: `SIGKILL` vẫn có tác dụng cưỡng bức và các tiến trình có handler phù hợp có thể xử lý `SIGTERM`. Bài học hướng đến cách thiết kế có chủ đích, không dựa vào sự may rủi của signal mặc định.

## 2. Docker dừng container theo trình tự nào?

Trong quy trình bình thường như `docker compose stop web`, Docker không bắt đầu bằng việc cắt điện tiến trình. Thay vào đó, nó cho ứng dụng một **khoảng thời gian dừng an toàn**:

1. Compose/Engine yêu cầu dừng service/container.
2. Docker gửi **stop signal** tới tiến trình chính của container, thường là `SIGTERM` nếu image/service không cấu hình tín hiệu khác.
3. Ứng dụng hoặc init nhỏ xử lý/chuyển tiếp tín hiệu: ngừng nhận request mới, hoàn tất tác vụ đang xử lý, flush dữ liệu và đóng tài nguyên nếu được lập trình phù hợp.
4. Docker đợi trong **grace period**. Nếu tiến trình vẫn chưa kết thúc khi hết hạn, Engine có thể gửi **`SIGKILL`** để buộc dừng.
5. Container kết thúc; lệnh `stop` giữ đối tượng container để có thể `start` lại, còn `down` tiếp tục xóa container/network thuộc project.

```mermaid
sequenceDiagram
    participant CLI as docker compose stop
    participant Engine as Docker Engine
    participant PID1 as PID 1 / init
    participant App as Ứng dụng hoặc request
    CLI->>Engine: Yêu cầu stop container
    Engine->>PID1: SIGTERM (hoặc stop_signal)
    PID1->>App: Xử lý hoặc chuyển tiếp signal
    App->>App: Ngừng nhận việc mới, drain, flush, đóng
    alt Thoát trong grace period
        App-->>Engine: Tiến trình chính kết thúc
        Engine-->>CLI: Stop hoàn tất
    else Quá thời hạn
        Engine->>PID1: SIGKILL
        Engine-->>CLI: Container bị buộc kết thúc
    end
```

**`SIGTERM` không phải lệnh bảo đảm hoàn tất dọn dẹp.** Nó chỉ là tín hiệu cho ứng dụng có cơ hội xử lý. Nếu ứng dụng không có handler, bỏ qua signal, bị kẹt, hoặc drain lâu hơn thời hạn thì vẫn có thể bị cưỡng bức kết thúc.

### So sánh các tín hiệu thường gặp

| Tín hiệu | Mục đích thông dụng | Điểm cần nhớ |
|---|---|---|
| `SIGTERM` | Đề nghị tiến trình kết thúc; ứng dụng có thể bắt tín hiệu để dọn dẹp. | Thường là stop signal mặc định, nhưng cần handler/forwarding thích hợp. |
| `SIGINT` | Tín hiệu ngắt, thường liên quan Ctrl+C ở terminal. | Ứng dụng có thể xử lý tương tự SIGTERM; đường gửi và ngữ cảnh khác nhau. |
| `SIGHUP` | Có thể được ứng dụng dùng cho reload cấu hình hoặc tín hiệu khác. | Ý nghĩa do ứng dụng định nghĩa; không phải mọi image đều dùng để reload. |
| `SIGKILL` | Buộc tiến trình kết thúc ngay. | **Không thể bắt, chặn hay dọn dẹp trong handler**; không dùng như thao tác shutdown mặc định. |

Một số image có chỉ thị Dockerfile `STOPSIGNAL` chọn tín hiệu khác. Compose cho phép điều chỉnh bằng `stop_signal`; hãy hiểu tiến trình ứng dụng hỗ trợ tín hiệu nào trước khi thay.

## 3. Exec form và shell wrapper quyết định ai nhận tín hiệu

Đây là nguồn lỗi phổ biến nhất khi ứng dụng “không graceful” trong container.

### 3.1. Chạy tiến trình trực tiếp — phương án ưu tiên

Trong Dockerfile, dạng exec:

```dockerfile
ENTRYPOINT ["node", "server.js"]
```

Hoặc trực tiếp bằng Compose:

```yaml
services:
  web:
    image: node:22-alpine
    working_dir: /app
    entrypoint: ["node", "server.js"]
```

Khi không thêm một tiến trình init bên ngoài, `node` trở thành **PID 1 trong container**. Docker gửi stop signal tới chính Node; nếu code có handler `SIGTERM`, ứng dụng có thể đóng HTTP server và đợi request đang chạy.

**Lưu ý:** Dockerfile `ENTRYPOINT`/`CMD`, Compose `entrypoint`/`command` tương tác với nhau. `entrypoint` của Compose có thể ghi đè entrypoint từ image. Không suy đoán PID 1 chỉ bằng tên image; hãy kiểm tra process tree và cấu hình hiệu lực.

### 3.2. Shell wrapper không có exec — một rủi ro

Ví dụ không nên dùng như mặc định:

```yaml
services:
  web:
    image: node:22-alpine
    working_dir: /app
    entrypoint:
      - /bin/sh
      - -c
      - "node server.js & wait"
```

Cấu hình này cố tình tạo **shell làm PID 1**, chạy Node như tiến trình con và đợi nó. Khi Docker gửi `SIGTERM`, tín hiệu đến **shell PID 1**. Shell không nhất thiết chuyển tiếp tín hiệu đó tới Node; hệ quả có thể là Node không chạy handler của mình, tiến trình con còn sống cho tới khi container bị cưỡng bức kết thúc hoặc hành vi shutdown không như mong đợi.

Không nên khẳng định mọi shell script đều làm hỏng forwarding: hành vi tùy shell, script, `trap`, cách chạy child và nền tảng. Nhưng **một wrapper không xử lý signal đúng là rủi ro thực tế**, nhất là khi người viết script chỉ gọi `sh -c` mà không biết ai giữ PID 1.

### 3.3. Dùng exec để thay shell bằng ứng dụng

Nếu cần shell để chuẩn bị biến hoặc kiểm tra vài điều kiện rồi chạy ứng dụng, hãy dùng `exec`:

```yaml
services:
  web:
    image: node:22-alpine
    working_dir: /app
    entrypoint:
      - /bin/sh
      - -c
      - "exec node server.js"
```

`exec` **thay thế tiến trình shell hiện tại bằng Node** mà không tạo thêm lớp shell cha cho tiến trình ứng dụng. Nếu shell trước đó là PID 1, Node tiếp quản PID 1 và nhận stop signal trực tiếp.

Nếu script phải khởi chạy **nhiều child** và phối hợp dừng chúng, chỉ thêm `exec` vào một chỗ không đủ; cần thiết kế signal forwarding, `trap`, `wait` và cleanup cụ thể, hoặc dùng process supervisor phù hợp.

### 3.4. Đừng đánh đồng command chuỗi của Compose với shell form Dockerfile

Trong Dockerfile, `CMD node server.js` hoặc `ENTRYPOINT node server.js` dạng shell có hành vi khởi chạy qua shell. Nhưng với **Compose `command` dạng chuỗi**, không nên mặc định Compose tự cấp `/bin/sh -c` như shell form Dockerfile; nếu cần chức năng shell (pipe, redirect, thay biến), hãy gọi shell tường minh:

```yaml
command: ["/bin/sh", "-c", "exec node server.js"]
```

Khi ứng dụng có entrypoint riêng, cách `command` được truyền vào entrypoint cũng cần xem xét. Quy tắc an toàn là xác minh tiến trình đang chạy, không chỉ suy từ việc YAML trông giống một câu lệnh shell.

## 4. Khi nào cần init: true?

Một ứng dụng chính có thể tự nhận `SIGTERM` nhưng **không xử lý tốt các tiến trình con hoặc zombie**. Trên hệ Linux, tiến trình con đã kết thúc mà cha không thu hồi trạng thái của nó có thể xuất hiện trạng thái **zombie**. Nếu tiến trình con mồ côi được PID 1 nhận nuôi mà PID 1 không reap, zombie có thể tồn tại.

Compose hỗ trợ:

```yaml
services:
  worker:
    image: node:22-alpine
    init: true
    entrypoint: ["node", "worker.js"]
```

Với `init: true`, Docker chạy một **tiny init** làm PID 1; ứng dụng Node trở thành tiến trình con. Tiny init có nhiệm vụ **chuyển tiếp tín hiệu thích hợp** tới tiến trình ứng dụng và **thu gom tiến trình con đã kết thúc** trong những tình huống nó được giao quản lý.

```mermaid
flowchart TB
    E["Docker Engine: stop signal"] --> I["PID 1: tiny init"]
    I -->|"forward signal"| A["Ứng dụng Node, PID khác 1"]
    A --> B["Tiến trình con do ứng dụng tạo"]
    B -.->|"Khi exit: trạng thái cần reap"| A
    I -->|"Reap những child/orphan phù hợp"| Z["Tránh tích lũy zombie"]
```

**`init: true` không tự làm ứng dụng graceful.** Nó chỉ cung cấp lớp init/forwarding/reaping. Nếu app không có handler, không ngừng nhận việc mới hoặc không thể flush dữ liệu trong thời hạn, tiny init cũng không viết thay logic nghiệp vụ. Nếu chương trình chủ động quản lý nhiều child, vẫn cần kiểm tra ai có nhiệm vụ dừng từng child và đợi chúng.

### Phân biệt ba mô hình

| Mô hình | PID 1 trong container | Signal dừng đi tới đâu trước? | Cần chú ý |
|---|---|---|---|
| `entrypoint: ["node","server.js"]`, không init | Node | Node trực tiếp | App phải xử lý SIGTERM; app/supervisor chịu trách nhiệm các child liên quan. |
| `entrypoint: ["/bin/sh","-c","node server.js & wait"]` | Shell | Shell | Shell có thể không forward; Node có thể không nhận SIGTERM. |
| `init: true` và entrypoint Node | Tiny init | Tiny init rồi forward tới Node | Tiny init giúp reaping/forwarding; Node vẫn phải graceful. |

Không nên tự động thêm init vào mọi service mà bỏ qua việc quan sát thực tế: nhiều image đã có entrypoint/supervisor riêng; sự phối hợp giữa hai lớp giám sát cần được hiểu rõ.

## 5. Lab: HTTP server nhận SIGTERM và drain request

Ta dựng một stack có:

- **`web`**: Node.js HTTP server với handler `SIGTERM`/`SIGINT`, có một endpoint `/slow` cố tình trả lời sau 7 giây để quan sát việc dừng an toàn.
- **`cache`**: Redis lưu AOF lên named volume và có healthcheck; dùng để phân biệt shutdown tiến trình với tính bền vững dữ liệu.
- **`probe`**: Alpine chạy nền, cùng network với `web` để kiểm tra HTTP bằng tên service.
- **`app_net`**: network nội bộ của Compose; web còn publish cổng chỉ trên loopback của host.

Lab dùng **bind mount chỉ đọc** để đưa code server vào container, nhằm tránh phải tạo Dockerfile cho ví dụ. Đây là cách thuận tiện cho dev/test; khi đóng gói production, nên build code vào image theo quy trình phiên bản phù hợp.

### 5.1. Tạo file server.js

Tạo cấu trúc:

```text
pid1-lab/
├── compose.yaml
└── app/
    └── server.js
```

Nội dung `app/server.js`:

```javascript
const http = require("node:http");

const port = Number(process.env.PORT || 3000);
let stopping = false;
let active = 0;

const server = http.createServer((req, res) => {
  if (req.url === "/health") {
    res.writeHead(stopping ? 503 : 200, { "Content-Type": "text/plain" });
    res.end(stopping ? "stopping\n" : "ok\n");
    return;
  }

  if (stopping) {
    res.writeHead(503, { "Content-Type": "text/plain" });
    res.end("shutting down\n");
    return;
  }

  active += 1;
  res.on("finish", () => {
    active -= 1;
    console.log("[request] finished; active=" + active);
  });

  if (req.url === "/slow") {
    setTimeout(() => {
      res.writeHead(200, { "Content-Type": "text/plain" });
      res.end("slow request complete\n");
    }, 7000);
    return;
  }

  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("hello from node\n");
});

server.listen(port, "0.0.0.0", () => {
  console.log("[startup] pid=" + process.pid + "; port=" + port);
});

function gracefulShutdown(signal) {
  if (stopping) return;
  stopping = true;
  console.log("[shutdown] received " + signal + "; active=" + active);
  server.close((err) => {
    if (err) {
      console.error("[shutdown] close failed:", err);
      process.exitCode = 1;
      return;
    }
    console.log("[shutdown] HTTP server closed after draining");
    process.exitCode = 0;
  });

  setTimeout(() => {
    console.error("[shutdown] application deadline exceeded");
    process.exit(1);
  }, 12000).unref();
}

process.on("SIGTERM", () => gracefulShutdown("SIGTERM"));
process.on("SIGINT", () => gracefulShutdown("SIGINT"));
```

**Cách hoạt động:**

1. Khi server start, Node in PID để quan sát. Trong cấu hình direct entrypoint bên dưới và không có tiny init, con số bên trong namespace thường là **1**.
2. `GET /health` trả 200 khi server chấp nhận phục vụ và trả 503 khi đã bắt đầu shutdown.
3. `GET /slow` giữ một request trong khoảng **7 giây** trước khi trả 200.
4. Khi nhận `SIGTERM`, handler bật cờ `stopping` để không chấp nhận công việc mới, rồi gọi `server.close(...)`. Callback được gọi sau khi server không còn các kết nối/request thuộc phạm vi cần đóng theo ngữ nghĩa HTTP server của Node.
5. Watchdog **12 giây** là giới hạn riêng của ứng dụng: nếu drain không kết thúc, ứng dụng chủ động thoát lỗi. Đây là cơ chế khác với `stop_grace_period` của Docker.
6. `res.on("finish")` được dùng để ghi log số request hoàn tất trong lab. Trong hệ thống thật cần theo dõi thêm kết nối bị hủy, timeout và log theo request ID; counter đơn giản không phải hệ thống giám sát toàn diện.

Đoạn code không dùng dữ liệu thật, database password hoặc token. Với request nghiệp vụ có ghi dữ liệu, graceful shutdown còn phải xử lý transaction, flush queue, lock, checkpoint và tính idempotent theo công nghệ cụ thể.

### 5.2. Khai báo compose.yaml

```yaml
name: pid1-lab

services:
  web:
    image: node:22-alpine
    working_dir: /app
    entrypoint: ["node", "server.js"]
    environment:
      PORT: "3000"
      CACHE_HOST: cache
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:8097:3000"
    stop_signal: SIGTERM
    stop_grace_period: 15s
    healthcheck:
      test: ["CMD", "node", "-e", "require('node:http').get('http://127.0.0.1:3000/health', r => process.exit(r.statusCode === 200 ? 0 : 1)).on('error', () => process.exit(1))"]
      interval: 5s
      timeout: 3s
      retries: 8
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
      retries: 8
    networks:
      - app_net

  probe:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 60; done"]
    depends_on:
      web:
        condition: service_healthy
    networks:
      - app_net

volumes:
  redis_data:

networks:
  app_net:
```

Các dòng quan trọng:

| Trường | Ý nghĩa |
|---|---|
| `entrypoint: ["node", "server.js"]` | Gọi Node trực tiếp, tránh thêm shell wrapper không cần thiết. Với `init` không bật, Node là PID 1 trong container. |
| `stop_signal: SIGTERM` | Chỉ rõ tín hiệu Compose/Docker dùng khi dừng container. |
| `stop_grace_period: 15s` | Cho Node tối đa khoảng 15 giây để dọn dẹp sau stop signal trước khi bị cưỡng bức kết thúc. |
| Watchdog `12s` trong code | App tự giới hạn thời gian drain **ngắn hơn** Docker grace period, giúp ghi lỗi và thoát có kiểm soát nếu bị kẹt. |
| `healthcheck` của web | Node process riêng kiểm tra `/health`; không dùng host port 8097 cho healthcheck nội bộ. |
| `depends_on: service_healthy` của probe | Hỗ trợ probe chỉ start sau khi web healthy lúc khởi động; không giải quyết shutdown hoặc tự reconnect sau đó. |
| `redis_data:/data` | Named volume lưu dữ liệu Redis, tách khỏi vòng đời container. |
| `CACHE_HOST: cache` | Minh họa cách dùng tên service trên Docker network; server mẫu **chưa thực hiện kết nối Redis**. |
| Bind `./app:/app` read-only | Mount mã nguồn từ host, tránh ghi mã vào container; không phải volume lưu dữ liệu bền vững. |

Cấu hình Redis không publish port và dùng cho môi trường **lab cô lập**. Với ứng dụng thật, phải bổ sung authentication, secrets và giới hạn quyền; không mở Redis ra Internet chỉ để kiểm tra signal.

### 5.3. Chạy stack và kiểm tra tiến trình

Tại thư mục `pid1-lab`:

```bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps --all
docker compose logs --tail=30 web
```

Đợi web báo healthy, rồi kiểm tra HTTP trên **Docker host**:

```bash
curl -i http://127.0.0.1:8097/
curl -i http://127.0.0.1:8097/health
```

Từ **container probe** trên network Compose:

```bash
docker compose exec probe wget -qO- http://web:3000/
```

Cổng `8097` là cổng host, còn cổng `3000` là cổng container. Mạng Compose dùng tên service `web`; **không hard-code IP container**.

Quan sát PID:

```bash
docker compose exec web ps
docker compose exec web sh -c 'cat /proc/1/comm'
docker compose top web
```

Khi không bật `init: true`, `/proc/1/comm` thường là `node`. `docker compose top` cho bạn danh sách tiến trình từ phía host, nơi PID hiển thị có thể khác PID namespace của container. Đừng nhầm PID của chính lệnh `docker compose exec` (một tiến trình mới) với PID 1.

### 5.4. Kiểm chứng graceful shutdown với request đang xử lý

Mở **hai terminal** tại cùng thư mục lab.

Ở **terminal A**, gọi endpoint trả lời chậm:

```bash
curl -v http://127.0.0.1:8097/slow
```

Trong lúc lệnh curl còn chờ khoảng 7 giây, chuyển ngay sang **terminal B**:

```bash
docker compose stop web
```

Nếu thao tác đủ nhanh, diễn biến mong đợi là:

1. Docker gửi `SIGTERM` tới **Node PID 1**.
2. Log Node có `[shutdown] received SIGTERM; active=1` (số `active` có thể khác nếu request chưa đến hoặc đã hoàn tất).
3. Node ngừng chấp nhận request mới và đợi request `/slow` kết thúc.
4. Terminal A nhận `slow request complete` nếu thời gian drain nằm trong grace period và kết nối không bị tác nhân khác ngắt.
5. Log có `[shutdown] HTTP server closed after draining`; container chuyển sang exited.

Quan sát log:

```bash
docker compose logs --timestamps --tail=100 web
docker compose ps --all
```

Do đây là thí nghiệm phụ thuộc thời điểm, **không cam kết** mọi lần thử đều có `active=1` hoặc curl thành công: nếu bấm `stop` quá muộn, request đã xong; nếu quá sớm, request chưa vào handler. Thực hành lại bằng `docker compose start web` và đợi HTTP healthy nếu cần.

Nếu tiến trình còn chạy quá `15s`, Docker có thể gửi `SIGKILL`. Lúc đó ứng dụng không thể tiếp tục dọn dẹp hoặc ghi thêm log trong handler; các request đang dang dở có thể thất bại. Đó là lý do phải chọn grace period dựa trên thời gian xử lý công việc thật.

### 5.5. Khởi động lại và xác nhận healthcheck

Sau `docker compose stop web`:

```bash
docker compose start web
docker compose ps --all
docker compose logs --tail=50 web
```

`start` chạy lại **container hiện có** với cấu hình đã tạo trước đó. Nếu đã sửa `compose.yaml` (đổi mount, entrypoint, biến môi trường hoặc grace period), hãy dùng `docker compose up -d` để Compose đối chiếu và tạo lại container khi cần; `restart` hay `start` không thay thế thao tác áp dụng toàn bộ cấu hình mới.

## 6. Thí nghiệm so sánh shell wrapper và exec

Bạn có thể điều chỉnh **duy nhất entrypoint của service web** trong `compose.yaml` để thấy đường truyền signal thay đổi.

### Trường hợp A — Shell wrapper giữ PID 1

```yaml
services:
  web:
    # Giữ các trường còn lại của lab.
    entrypoint: ["/bin/sh", "-c", "node server.js & wait"]
```

Đoạn trên **chỉ là phần cần thay**, không phải file Compose hoàn chỉnh. Sau khi thay và áp dụng trong môi trường lab:

```bash
docker compose up -d --force-recreate web
docker compose exec web sh -c 'cat /proc/1/comm'
docker compose exec web ps
```

PID 1 giờ thường là `sh`, còn Node là tiến trình con. Khi gọi `docker compose stop web`, tín hiệu được gửi tới shell. **Shell script này không có logic forward rõ ràng** để chuyển `SIGTERM` tới Node; hành vi dừng có thể khác bản chạy Node trực tiếp. Đừng quy mọi kết quả thành một quy tắc tuyệt đối cho mọi loại shell; mục tiêu là **xác định ai giữ PID 1 và ai nhận signal**.

Không thực hiện thí nghiệm này với database chứa dữ liệu quan trọng hoặc worker có tác vụ thật đang chạy.

### Trường hợp B — Dùng exec để thay thế shell

Sửa thành:

```yaml
services:
  web:
    # Giữ các trường còn lại của lab.
    entrypoint: ["/bin/sh", "-c", "exec node server.js"]
```

Áp dụng lại:

```bash
docker compose up -d --force-recreate web
docker compose exec web sh -c 'cat /proc/1/comm'
```

Dù ban đầu có `/bin/sh -c`, lệnh `exec` thay shell bằng Node, vì vậy Node lại thường là PID 1 và nhận `SIGTERM` trực tiếp. Đây là kỹ thuật cốt lõi khi viết entrypoint script: **kết thúc script bằng `exec "$@"` hoặc exec ứng dụng chính** nếu không cần shell tồn tại để giám sát các tiến trình con.

### Trường hợp C — Bật tiny init

Khôi phục entrypoint trực tiếp và thêm `init: true`:

```yaml
services:
  web:
    # Giữ các trường còn lại của lab.
    init: true
    entrypoint: ["node", "server.js"]
```

Sau `docker compose up -d --force-recreate web`, `/proc/1/comm` thường là tên tiến trình init nhỏ thay vì `node`; Node là child được init quản lý. Tiny init nhận stop signal từ Docker rồi forward tới Node. Node vẫn cần handler để drain request.

**Khác biệt quan trọng:** Với `init: true`, nhận định “Node phải là PID 1 để shutdown đúng” không còn chính xác. Điều cần thiết là **tín hiệu phải đến ứng dụng**, app có handler phù hợp và các child được thu gom. Tiny init có thể đảm nhiệm đường truyền/reaping.

## 7. stop_signal, stop_grace_period và các lệnh vòng đời

### stop_signal

```yaml
services:
  worker:
    image: alpine:3.20
    stop_signal: SIGTERM
```

Trường này điều chỉnh **tín hiệu dừng** Docker gửi cho container khi thực hiện shutdown bình thường. Nhiều image mặc định dùng `SIGTERM`, nhưng Dockerfile có thể khai báo `STOPSIGNAL` khác; Compose `stop_signal` cho phép đặt riêng theo service.

**Không đổi sang `SIGKILL` để sửa ứng dụng “dừng chậm”** nếu còn cần dọn dẹp. `SIGKILL` bỏ qua handler, ngăn ứng dụng flush và có thể làm hỏng tính nhất quán của tác vụ ghi dữ liệu.

### stop_grace_period

```yaml
services:
  worker:
    image: alpine:3.20
    stop_grace_period: 30s
```

`stop_grace_period` là thời gian cho phép từ lúc gửi stop signal tới khi Docker buộc kết thúc tiến trình còn sống. Với nhiều cấu hình Docker Compose, mặc định thường khoảng **10 giây** nếu không đặt tường minh; nếu việc drain có thời lượng đặc biệt, nên khai báo rõ và kiểm thử trong đúng môi trường.

Dạng duration có thể dùng số giây/phút như `15s` hoặc `1m30s` theo cú pháp Compose hỗ trợ. Tránh đặt grace period cực dài mà không có giới hạn ứng dụng: khi ứng dụng bị deadlock, việc deploy/teardown sẽ bị trì hoãn.

### So sánh thao tác

| Thao tác | Cách ứng dụng được dừng | Tác động thường gặp |
|---|---|---|
| `docker compose stop web` | Gửi stop signal, chờ grace period rồi buộc kết thúc nếu cần. | Container vẫn tồn tại, có thể `start` lại. |
| `docker compose restart web` | Dừng rồi khởi động lại container hiện có. | Có thể làm gián đoạn request; không đảm bảo cập nhật cấu hình Compose mới. |
| `docker compose down` | Dừng container theo quy trình rồi xóa container/network do Compose quản lý. | Named volume thường vẫn được giữ nếu không thêm `--volumes`. |
| `docker compose up -d --force-recreate web` | Khi thay container, cần dừng container cũ rồi tạo mới. | Signal/graceful shutdown cần được cân nhắc để tránh cắt request. |
| `docker compose kill web` | Gửi tín hiệu kill tới container (mặc định thường là `SIGKILL`). | **Không phải graceful shutdown** theo mặc định; chỉ dùng khi thật sự cần cưỡng bức. |

`docker compose stop` có tùy chọn timeout cho một lần gọi trên các CLI hỗ trợ (xem `docker compose stop --help`). Trong CI, nếu chọn timeout khác với `stop_grace_period` của service, cần hiểu mức ưu tiên của lệnh và không cho rằng hai giá trị luôn giống nhau.

**Grace period không bảo đảm không mất dữ liệu.** Nó chỉ cho thời gian để ứng dụng chủ động hoàn thành các bước như đóng HTTP listener, flush queue, commit/rollback transaction, đóng kết nối và giải phóng lock.

## 8. SIGTERM khác healthcheck và restart policy

Một service có thể vừa có healthcheck vừa có restart policy, nhưng các cơ chế giải quyết các câu hỏi khác nhau:

| Cơ chế | Câu hỏi nó giải quyết | Giới hạn |
|---|---|---|
| `healthcheck` | Ứng dụng có đạt phép thử kỹ thuật đã định nghĩa không? | Không tự gửi SIGTERM hoặc restart khi chuyển sang unhealthy. |
| `depends_on: condition: service_healthy` | Service phụ thuộc có cần chờ dependency healthy lúc startup không? | Không kiểm soát việc drain hay phục hồi sau khi đã chạy. |
| `restart: unless-stopped` | Engine có tự khởi động lại khi tiến trình chính kết thúc theo chính sách không? | Không tự restart chỉ vì healthcheck báo unhealthy. |
| `stop_signal` | Docker gửi tín hiệu gì khi dừng service? | Không tự cài handler trong code ứng dụng. |
| `stop_grace_period` | Engine chờ bao lâu trước khi buộc kết thúc? | Không tự làm tác vụ chạy xong hoặc giữ giao dịch nhất quán. |
| `init: true` | Có dùng tiny init để forward signal/reap tiến trình con? | Không tự viết logic graceful shutdown cho ứng dụng. |

Nếu healthcheck thất bại vì ứng dụng thiếu secret, không có quyền volume hoặc không kết nối được database, giải pháp không phải tăng thời gian dừng hay thay `SIGTERM` thành `SIGKILL`. Cần chẩn đoán đúng nguyên nhân ở runtime.

### Thứ tự dừng giữa các service phụ thuộc

Khi service `api` phụ thuộc `db` bằng `depends_on`, Compose thường khởi động `db` trước `api` và dừng/xóa `api` trước `db` theo đồ thị phụ thuộc. Điều đó tạo cơ hội để API hoàn thành tác vụ khi DB vẫn còn sống.

Nhưng đây **không** phải cam kết rằng mọi hệ thống ngoài Docker, socket hay request nghiệp vụ sẽ duy trì trong cả giai đoạn dừng. Một ứng dụng vẫn phải tự triển khai graceful drain, timeout và xử lý mất kết nối.

## 9. Redis, volume và độ bền dữ liệu khi dừng container

Trong lab `pid1-lab`, Redis có named volume `redis_data` và bật AOF. Có thể ghi:

```bash
docker compose exec cache redis-cli SET lesson:pid1 retained
docker compose exec cache redis-cli GET lesson:pid1
```

Sau đó dừng riêng Redis rồi khởi động lại:

```bash
docker compose stop cache
docker compose start cache
docker compose exec cache redis-cli GET lesson:pid1
```

Khi Redis xử lý tín hiệu dừng bình thường, ghi AOF và volume hoạt động đúng, dữ liệu thường được giữ. Tương tự, `docker compose down` không xóa named volume mặc định; sau `up -d` Redis có thể đọc lại dữ liệu từ volume.

**Không dùng `docker compose kill cache` hoặc `down --volumes` như thao tác dọn dẹp thường quy.** Buộc kết thúc có thể ngắt một công việc đang ghi, còn `--volumes` có thể xóa dữ liệu bền vững. Trong hệ thống thật còn cần backup, recovery, quản lý transaction và kiểm thử phục hồi — graceful shutdown không thay thế các bảo đảm đó.

### Bảo mật và secrets trong quy trình shutdown

Trong stack nhiều container, tiến trình có thể cần credential để flush dữ liệu đến database/message broker. Những credential nên được quản lý qua secret/config phù hợp, không in ra log `SIGTERM` handler. Khi log dừng, ưu tiên ghi timestamp, loại signal, số request/tác vụ còn hoạt động và mã lỗi **không kèm nội dung nhạy cảm**.

Nếu một worker cần commit tác vụ vào hệ thống ngoài, cần xem xét điều gì xảy ra khi credential bị rotate hoặc dependency mất kết nối trong lúc shutdown. Grace period chỉ là cửa sổ thời gian, không bảo đảm hệ thống ngoài luôn khả dụng.

## 10. Chẩn đoán khi container dừng chậm hoặc không dừng an toàn

### Bộ lệnh cơ bản

```bash
docker compose config --quiet
docker compose ps --all
docker compose logs --timestamps --tail=100 web
docker compose exec web ps
docker compose exec web sh -c 'cat /proc/1/comm'
docker compose top web
```

**Nếu container đã dừng**, `docker compose exec web` không thể chạy. Khi đó dùng `docker compose ps --all`, `logs web` và kiểm tra cấu hình `entrypoint`/`command`; không dùng lỗi exec của một container đã exited để kết luận application shutdown sai.

Với container còn chạy, `/proc/1/comm` giúp xem tên tiến trình PID 1; không thay thế việc xem đầy đủ command line và cây tiến trình. Với ứng dụng có child, `ps` có thể cho biết cha-con; output giữa image Alpine, Debian và Docker Desktop có thể khác nhau.

### Bảng phân tích triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `docker compose stop` phải đợi hết grace period | PID 1 không xử lý tín hiệu, wrapper không forward, tiến trình kẹt hoặc drain lâu. | Xem `/proc/1`, entrypoint và log `SIGTERM`; đo thời lượng request/tác vụ thực tế. |
| Không thấy log `received SIGTERM` của Node | Signal đến shell/tiny init sai cách hoặc app không cài handler. | Xem process tree, cấu hình `entrypoint` và `init`; thử direct exec trong lab. |
| Request `/slow` bị cắt ngang | Grace period quá ngắn, app không drain hoặc client/proxy timeout. | So thời gian request, watchdog của app, stop grace, proxy/client timeout. |
| Service chuyển `unhealthy` lúc shutdown | Healthcheck vẫn chạy trong lúc app không còn phục vụ request mới. | Phân biệt đây là quá trình dừng có chủ đích hay lỗi runtime; thiết kế readiness phù hợp. |
| PID 1 là `sh` dù tưởng chạy Node trực tiếp | Entrypoint/script còn shell wrapper. | Dùng exec form/`exec` hoặc init/supervisor có forwarding rõ ràng. |
| Có nhiều process `<defunct>` | Child đã thoát nhưng cha/init chưa reap. | Kiểm tra ứng dụng thu hồi child và cân nhắc `init: true`. |
| Dùng `restart` nhưng entrypoint mới không có hiệu lực | Container cũ được restart, chưa recreate theo YAML mới. | Dùng `docker compose up -d` để áp dụng cấu hình mới. |
| Redis mất dữ liệu sau cleanup | Đã xóa volume, mount sai, AOF chưa cấu hình hoặc ghi chưa hoàn tất. | Kiểm tra `volumes`, `down --volumes`, cơ chế ghi dữ liệu và backup. |
| Service cứ restart liên tục | Process exit do lỗi hoặc restart policy, không nhất thiết do healthcheck. | Xem exit code, log khởi động/dừng và restart policy. |

### Phân biệt exit code và tín hiệu

Khi tiến trình bị kết thúc bằng tín hiệu, một số shell/công cụ có thể biểu diễn trạng thái bằng quy ước **128 + số tín hiệu** (ví dụ 143 cho SIGTERM, 137 cho SIGKILL). Đây là **quy ước thường gặp**, không phải cách duy nhất để kết luận nguyên nhân trong mọi image/runtime. Container còn có thể có exit code do ứng dụng chủ động trả về.

Hãy đối chiếu **log handler, trạng thái Docker và thời điểm stop**. Đừng kết luận “exit 137 chắc chắn là Docker tự kill do grace period” vì các tình huống khác như OOM kill cũng có thể dẫn đến mã 137.

### Giải quyết theo thứ tự

1. **Xác định đúng project và service:** kiểm tra Docker context, cấu hình Compose và tên service trước khi dừng.
2. **Kiểm tra PID 1 và cây tiến trình:** ứng dụng đang trực tiếp là PID 1, shell wrapper, hay tiny init?
3. **Kiểm tra signal:** Compose đang dùng `stop_signal` nào; handler ứng dụng có ghi nhận không?
4. **Đo drain:** request/job lớn nhất kéo dài bao lâu; có giới hạn/timeout riêng ở ứng dụng không?
5. **Kiểm tra grace period:** timeout Docker có đủ nhưng không quá dài để chờ khi ứng dụng kẹt?
6. **Đọc log/healthcheck/exit code:** có lỗi quyền ghi, secret, volume, broker hoặc database ở lúc flush không?
7. **Thử lại trong lab có kiểm soát:** đừng dùng dữ liệu sản xuất để thử `SIGKILL` hay thay entrypoint tùy tiện.

## 11. Checklist thiết kế graceful shutdown cho stack nhiều service

| Khía cạnh | Câu hỏi thực tế | Ví dụ biện pháp |
|---|---|---|
| **PID 1** | Tiến trình nào thật sự nhận stop signal? | Exec form hoặc tiny init forwarding rõ ràng. |
| **Signal handler** | App có phản ứng với SIGTERM/SIGINT không? | Bắt signal và gọi shutdown logic một lần, tránh handler chạy lặp. |
| **Nhận việc mới** | Khi dừng, app có tiếp tục nhận request/job không? | Đánh dấu readiness false, ngừng nhận kết nối/request mới, ngừng lấy job. |
| **Drain công việc cũ** | Task đang xử lý cần bao lâu? | Chờ request hoàn tất, commit/rollback hợp lý, giới hạn thời gian. |
| **Tiến trình con** | App có spawn subprocess và reap zombie không? | `wait`/process supervision hoặc `init: true`. |
| **Grace period** | Docker chờ đủ lâu để app drain chưa? | `stop_grace_period: 15s` hoặc giá trị dựa trên SLO và workload. |
| **Dependency** | Database/queue còn truy cập được khi app flush không? | Thứ tự stop, retry có giới hạn, idempotency, cơ chế lưu trữ bền vững. |
| **Bảo mật** | Log shutdown có lộ secret hoặc dữ liệu người dùng không? | Ghi event/metric, không in token hoặc payload nhạy cảm. |
| **Kiểm thử** | Có chứng cứ ứng dụng nhận SIGTERM và drain thành công? | Request chậm, `docker compose stop`, quan sát log, thử crash case trong lab. |

**Đặc biệt với worker xử lý message queue:** ứng dụng nên dừng nhận công việc mới, chờ/ack đúng các message đã xử lý hoặc để broker phát lại theo chính sách, kiểm soát tác vụ có tính idempotent. Một handler chỉ in “shutdown” rồi thoát ngay **không** đạt mục tiêu graceful shutdown.

## 12. Bài thực hành tự kiểm tra

**Bài 1 — Nhận diện PID 1.** Với service `web` dùng `entrypoint: ["node","server.js"]` và không bật `init`, tiến trình nào thường là PID 1? Vì sao PID mà bạn thấy trong `docker compose top web` có thể khác?

**Bài 2 — Tín hiệu dừng.** Trình bày luồng từ `docker compose stop web` qua stop signal, grace period rồi `SIGKILL` nếu cần. Ứng dụng có thể bắt `SIGKILL` để lưu dữ liệu lần cuối không?

**Bài 3 — Shell wrapper.** So sánh `entrypoint: ["/bin/sh","-c","node server.js & wait"]` với `entrypoint: ["/bin/sh","-c","exec node server.js"]`. Ai giữ PID 1 và vì sao cách thứ nhất có nguy cơ làm Node không nhận SIGTERM?

**Bài 4 — Thực nghiệm HTTP.** Chạy lab và gọi `/slow` từ terminal A, sau đó dừng web từ terminal B. Những dòng log nào cho thấy server đã nhận `SIGTERM` và chờ request đang xử lý? Điều gì xảy ra nếu stop sau khi request đã xong?

**Bài 5 — Chọn thời gian chờ.** App có request hợp lệ chạy 20 giây nhưng `stop_grace_period` chỉ 5 giây. Rủi ro là gì? Chọn timeout cần xem xét những yếu tố nào ngoài một giá trị `sleep` cố định?

**Bài 6 — Tiny init.** Khi thêm `init: true`, PID 1 thường thuộc về thành phần nào? Tiny init giúp những việc gì và tại sao không thể thay thế `server.close`/handler của app?

**Bài 7 — Zombie process.** Giải thích zombie khác orphan process như thế nào. Nếu app có nhiều child, ai cần gọi `wait`/thu hồi trạng thái và khi nào tiny init giúp ích?

**Bài 8 — Healthcheck và restart.** Container web đang running nhưng unhealthy. Restart policy `unless-stopped` có mặc định tự restart chỉ vì healthcheck thất bại không? Cần kiểm tra loại log nào?

**Bài 9 — Vòng đời và dữ liệu.** Ghi key Redis trong lab, dừng rồi start cache, sau đó `down` và `up -d`. Vì sao named volume hỗ trợ giữ dữ liệu và vì sao `down --volumes` không phải thao tác phù hợp khi bạn chỉ muốn thử signal?

**Bài 10 — Bảo mật.** Một worker định in nội dung token và payload của request ra log khi nhận SIGTERM để “debug”. Vì sao điều này nguy hiểm? Nên ghi lại những chỉ số hoặc thông tin không nhạy cảm nào?

**Bài 11 — Vận hành thực tế.** Khi cập nhật image của API và worker, hãy lập một checklist ngắn về ngừng nhận request/job, drain, dependency, grace period, backup và cách phát hiện shutdown buộc phải dùng SIGKILL.

### Dọn lab

Sau thực hành, khôi phục cấu hình entrypoint trực tiếp và `init` theo điều kiện muốn học; từ đúng thư mục `pid1-lab`:

```bash
docker compose down
```

`down` không xóa named volume theo mặc định, còn `app/server.js` trên host cũng không bị xóa. Chỉ xóa volume khi đã quyết định không cần dữ liệu kiểm thử và hiểu rõ phạm vi `--volumes`.

## 13. Ghi nhớ

- **PID 1 là điểm nhận tín hiệu dừng của container.** Một ứng dụng trực tiếp làm PID 1 cần xử lý signal và tiến trình con phù hợp; có tiny init thì signal được chuyển tiếp tới ứng dụng.
- **SIGTERM cho cơ hội dọn dẹp; SIGKILL không thể bắt.** Docker có thời gian chờ graceful trước khi cưỡng bức kết thúc container.
- **Dùng exec form hoặc `exec` khi phù hợp** để tránh shell wrapper làm thất lạc tín hiệu. Nếu cần nhiều child, thiết kế forwarding/reaping cụ thể hoặc dùng init/supervisor.
- **`stop_signal` và `stop_grace_period` là điều khiển ở lớp Docker/Compose**, không thay logic drain request, flush dữ liệu, xử lý queue/transaction của ứng dụng.
- **Graceful shutdown phải được kiểm chứng** bằng log, trạng thái, request chậm và dữ liệu sau restart; healthcheck, restart policy, secrets và named volume phục vụ những phần khác của vòng đời stack.
