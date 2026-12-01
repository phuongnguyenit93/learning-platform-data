# Phối hợp kiểm tra sức khỏe với dừng mềm và thay thế phiên bản

Một ứng dụng vừa được Docker khởi động, tiến trình chính vẫn còn chạy, nhưng kết nối database chưa sẵn sàng và API trả lỗi. Vài phút sau, đội vận hành phát hành phiên bản mới. Docker gửi tín hiệu dừng cho container cũ; ứng dụng thoát ngay, làm những request đang xử lý bị ngắt. Phiên bản mới có thể đã ở trạng thái `running` nhưng vẫn chưa thực sự nhận được lưu lượng. Kết quả là **có downtime hoặc mất request dù cả hai thao tác khởi động và thay image đều báo thành công**.

Bài học thuộc chương **Sức khỏe và khởi động** của module Docker về Docker Engine, Dockerfile, BuildKit, Compose, mạng, volume, tối ưu vận hành và bảo mật. Chủ đề là **phối hợp kiểm tra sức khỏe (healthcheck), dừng mềm (graceful shutdown) và thay thế phiên bản** sao cho việc phát hành có điều kiện rõ ràng: bản mới được kiểm chứng trước khi nhận lưu lượng, bản cũ ngừng nhận request mới nhưng hoàn tất công việc đang xử lý, và hệ thống biết khi nào nên rollback.

Quan trọng: **Docker HEALTHCHECK không tự tạo quy trình zero-downtime deployment**. Nó chỉ cung cấp tín hiệu tình trạng container. Muốn thay phiên bản êm, còn cần ứng dụng xử lý tín hiệu, đủ thời gian dừng, thành phần định tuyến lưu lượng biết trạng thái readiness và quy trình rollout/rollback phù hợp. Docker Compose đáp ứng một phần vòng đời ứng dụng, nhưng không tự là bộ điều phối rolling update bảo đảm không gián đoạn.

## 1. Ba giai đoạn cần phối hợp

Một lần phát hành thường có ba bài toán khác nhau:

| Giai đoạn | Câu hỏi cần trả lời | Cơ chế liên quan |
|---|---|---|
| **Startup** | Tiến trình đã khởi động xong và sẵn sàng nhận request chưa? | `HEALTHCHECK`, startup grace, dependency readiness |
| **Running** | Ứng dụng vẫn có thể phục vụ công việc có ý nghĩa không? | Readiness endpoint, health status, monitoring/alerting |
| **Shutdown / replacement** | Bản cũ dừng nhận request mới và xử lý xong request đang chạy chưa? Bản mới đã đủ điều kiện nhận lưu lượng chưa? | `SIGTERM`, drain, stop timeout, reverse proxy/load balancer, rollout/rollback |

~~~mermaid
flowchart LR
    B["Build + test image v2"] --> S["Tạo container v2"]
    S --> ST["starting<br/>khởi tạo ứng dụng"]
    ST --> READY{"Readiness đạt?"}
    READY -->|"Chưa"| WAIT["Chờ / xem logs / lỗi"]
    WAIT --> READY
    READY -->|"Có"| ROUTE["Chuyển lưu lượng mới sang v2"]
    ROUTE --> DRAIN["v1: readiness false<br/>ngừng nhận request mới"]
    DRAIN --> STOP["SIGTERM + drain<br/>hoàn thành in-flight"]
    STOP --> END["v1 kết thúc, v2 phục vụ"]
    READY -.->|"Không đạt, quá hạn"| ROLLBACK["Giữ v1 phục vụ<br/>khắc phục hoặc rollback"]
~~~

Sơ đồ biểu diễn **quy trình mong muốn**, không mô tả hành vi mặc định mà Docker CLI tự làm. Để bước `ROUTE` xảy ra, cần có proxy, load balancer, service discovery hoặc orchestrator **được cấu hình để nhận biết instance đã sẵn sàng**.

### 1.1. Running không đồng nghĩa healthy, healthy không đồng nghĩa sẵn sàng tuyệt đối

Một container có thể có tiến trình PID 1 sống nhưng không nghe cổng, hoặc ứng dụng chưa nạp cấu hình. Docker báo trạng thái `running` chỉ xác nhận tiến trình chính còn hoạt động.

Docker còn có trạng thái health khi image/container khai báo `HEALTHCHECK`:

- `starting`: healthcheck chưa thành công hoặc vẫn đang trong giai đoạn xác định tình trạng.
- `healthy`: lần kiểm tra gần nhất cho thấy ứng dụng đáp ứng điều kiện của probe.
- `unhealthy`: đủ số lần kiểm tra thất bại theo cấu hình.

**Không có HEALTHCHECK** thì Docker không tự đặt mọi container là `healthy`: trong `docker ps` thường chỉ có trạng thái chạy, không có hậu tố health.

Cần phân biệt **trạng thái Docker đã đo** với **khả năng thực của người dùng**. Một probe chỉ kiểm tra tiến trình trả HTTP 200 có thể bỏ sót nhiều lỗi nghiệp vụ; một probe quá sâu lại có thể báo unhealthy vì dịch vụ phụ tạm chậm dù ứng dụng vẫn xử lý được một phần request.

## 2. Healthcheck, liveness, readiness và startup probe không giống nhau

### 2.1. Liveness: ứng dụng còn sống có ý nghĩa không?

**Liveness** trả lời “tiến trình có bị treo hoặc không thể tiếp tục phục vụ nếu cứ để nguyên không?”. Endpoint ví dụ `/health/live` chỉ kiểm tra vòng xử lý chính còn phản hồi. Đừng đưa một dependency không thiết yếu vào liveness, vì một lần lỗi mạng tới dependency có thể kéo theo hàng loạt restart không cần thiết trong hệ thống điều phối.

Một probe liveness tốt:

- Nhanh, chi phí thấp, giới hạn thời gian rõ ràng.
- Không gây thay đổi dữ liệu hoặc gọi các thao tác phá hoại.
- Không phụ thuộc một dịch vụ bên ngoài trừ khi có lý do thiết kế thật sự.
- Không trả nội dung nhạy cảm về cấu hình hoặc dữ liệu người dùng.

### 2.2. Readiness: ứng dụng có nên nhận request mới không?

**Readiness** trả lời “instance này đã có thể nhận lưu lượng chưa?”. Ví dụ `/health/ready` trả:

- HTTP `503` khi đang khởi tạo, chưa hoàn thành migration cần thiết hoặc đang drain.
- HTTP `200` khi đã có điều kiện tối thiểu để phục vụ theo contract của ứng dụng.

Readiness có thể tính đến các dependency **thực sự bắt buộc** để phục vụ request. Nhưng không nên làm probe nặng (quét bảng lớn, truy vấn tốn kém, ghi dữ liệu) hoặc buộc toàn bộ dependency phụ phải hoàn hảo để tránh mất khả năng phục vụ không cần thiết.

### 2.3. Startup: cho khởi động chậm đủ thời gian

Ứng dụng Java, database hoặc service phải tải model/cache có thể mất nhiều thời gian trước khi readiness thành công. Giai đoạn khởi động cần được xem riêng, tránh chuyển trạng thái unhealthy quá sớm.

Docker Engine có **`HEALTHCHECK --start-period`**: thời gian ân hạn dành cho các lần kiểm tra thất bại lúc startup. Nó **không làm chậm việc thực thi probe đến hết thời gian đó**. Một lần kiểm tra thành công trong start period có thể đánh dấu container healthy ngay, và sau đó lỗi tiếp theo có thể được tính vào số lần thất bại.

Một số phiên bản Engine hỗ trợ thêm `--start-interval` để đặt nhịp kiểm tra riêng ở giai đoạn startup. Chỉ sử dụng khi Dockerfile syntax/Engine của môi trường thực hỗ trợ; bài lab dùng các tùy chọn phổ biến để dễ chạy.

### 2.4. Docker có ba probe riêng như Kubernetes không?

**Không theo cùng cơ chế.** Docker Engine có một chỉ thị **`HEALTHCHECK` cho image/container**. Nếu muốn phân biệt liveness, readiness và startup như các tín hiệu riêng, ứng dụng có thể cung cấp **nhiều endpoint**, nhưng Docker chỉ chạy probe được cấu hình và ghi một trạng thái health. Trong bài lab, Docker healthcheck sẽ kiểm tra **readiness**; endpoint liveness có thể được monitoring hoặc orchestrator khác dùng riêng.

Đừng áp đặt cách hiểu “`unhealthy` nghĩa là phải kill/restart ngay” cho Docker thuần. Chính sách phục hồi cần được thiết kế tách biệt.

## 3. Docker HEALTHCHECK: cách cấu hình và diễn giải

Ví dụ trong Dockerfile khi image có công cụ kiểm tra HTTP phù hợp:

~~~dockerfile
HEALTHCHECK --interval=5s --timeout=2s \
            --start-period=15s --retries=3 \
  CMD ["node", "/app/healthcheck.js"]
~~~

Các trường quan trọng:

| Tùy chọn | Ý nghĩa | Sai lầm dễ gặp |
|---|---|---|
| `--interval=5s` | Khoảng chạy các lượt probe theo cơ chế Docker | Nghĩ probe chạy liên tục hoặc là SLA |
| `--timeout=2s` | Lượt probe vượt thời gian bị coi là thất bại | Đặt quá thấp so với tình trạng tải thực |
| `--retries=3` | Số lần thất bại liên tiếp cần thiết để đánh dấu unhealthy | Nghĩ healthcheck là một restart policy |
| `--start-period=15s` | Ân hạn cho lỗi trong giai đoạn startup | Nghĩ Docker **không chạy probe** trong 15 giây đầu |
| `--start-interval=...` (khi hỗ trợ) | Chu kỳ probe riêng cho giai đoạn startup | Copy vào Engine cũ không hỗ trợ rồi Docker build lỗi |
| `CMD [...]` | Chương trình probe chạy **bên trong container** | Dùng `curl` mà image không cài `curl` |

**Exit code healthcheck:** `0` là thành công; `1` thường biểu thị không đạt; `2` được Docker dành riêng, không nên dùng làm trạng thái tùy ý của probe. Với HTTP healthcheck, script phải tự ánh xạ HTTP status/timeout/error sang exit code tương ứng. Một lệnh chỉ gọi HTTP mà luôn thoát 0 dù nhận `503` là probe sai.

### 3.1. Healthcheck chạy ở đâu?

Docker thực thi probe như một tiến trình trong môi trường container, cùng network namespace và filesystem liên quan của container. Vì thế:

- Gọi `http://127.0.0.1:8080/health/ready` từ healthcheck là kết nối tới **loopback của chính container**, không phải host.
- Không cần `-p` để healthcheck truy cập service đang listen ở cổng nội bộ.
- Công cụ probe (`node`, `curl`, `wget` hoặc binary kiểm tra tự viết) phải **tồn tại trong runtime image** và có quyền thực thi.
- Probe có thể tiêu thụ CPU/RAM, tạo request và log; chạy quá thường xuyên hoặc quá nặng sẽ tác động workload.
- Thời gian phản hồi cần nằm dưới timeout và còn đáp ứng khi service ở mức tải dự kiến.

### 3.2. Docker lưu kết quả ở đâu?

~~~bash
docker ps
docker inspect CONTAINER_NAME --format '{{json .State.Health}}'
docker inspect CONTAINER_NAME --format '{{json .Config.Healthcheck}}'
~~~

Thay `CONTAINER_NAME` bằng container thực có khai báo healthcheck. Trường `.State.Health` có thể gồm `Status`, `FailingStreak` và các bản ghi probe gần đây với thời gian, exit code và output được giữ lại một phần.

**Không in password/token vào stdout/stderr của healthcheck.** Output của probe có thể được lưu trong metadata Docker và nhìn thấy qua `docker inspect` đối với người có quyền quản lý Engine.

### 3.3. Unhealthy có tự làm Docker restart container không?

**Không theo mặc định.** Trong Docker Engine thuần:

- Container có thể `running (unhealthy)` và tiếp tục chạy.
- `restart: always` hoặc `--restart=unless-stopped` thường xử lý **container thoát**, không tự khởi động lại chỉ vì health status chuyển thành unhealthy.
- Docker Compose `depends_on: condition: service_healthy` có thể chờ dependency healthy khi khởi động service phụ thuộc; nó **không liên tục giám sát để tự dừng/đổi phiên bản toàn bộ hệ thống khi health suy giảm**.

Một orchestrator hoặc bộ giám sát riêng có thể dùng tín hiệu health để thực hiện hành động khác, nhưng đó là **chính sách ngoài bản thân HEALTHCHECK**.

## 4. Graceful shutdown: từ SIGTERM đến kết thúc tiến trình

### 4.1. Docker stop không bắt đầu bằng SIGKILL ngay lập tức

Với container đang chạy, lệnh:

~~~bash
docker stop --time 25 CONTAINER_NAME
~~~

thường yêu cầu Docker gửi **stop signal** đã cấu hình cho tiến trình chính, mặc định là `SIGTERM` trên Linux. Docker sau đó chờ tối đa thời gian được cấu hình (ví dụ 25 giây) để tiến trình tự thoát. Nếu vẫn không kết thúc, Engine có thể **ép dừng bằng SIGKILL**.

Signal có thể được khai báo ở Dockerfile bằng `STOPSIGNAL` hoặc chỉ định lúc chạy bằng cấu hình Docker tương ứng. Dù dùng signal nào, ứng dụng phải xử lý đúng. Trên Windows containers và các nền tảng khác, semantics có thể khác; lab này dành cho Linux containers.

### 4.2. Một quy trình dừng mềm có ý nghĩa gì?

Khi nhận SIGTERM, ứng dụng nên:

1. **Đánh dấu readiness=false** càng sớm càng tốt, để thành phần điều phối/ngõ vào ngừng gửi công việc mới.
2. Cho routing/load balancer đủ thời gian **cập nhật danh sách endpoint**, nếu kiến trúc có cơ chế đó.
3. **Ngừng chấp nhận request/connection mới** vào tiến trình.
4. **Hoàn thành hoặc hủy có kiểm soát** request đang xử lý, flush/commit trong giới hạn thời gian.
5. Đóng queue consumer, connection pool, worker, socket và tài nguyên.
6. Thoát với exit code hợp lý trước khi Docker hết stop timeout.

~~~mermaid
sequenceDiagram
    participant LB as Proxy / Router
    participant OLD as Container v1
    participant DOCKER as Docker Engine
    participant CLIENT as Client đang có request
    OLD-->>LB: Readiness=false (khi drain)
    LB->>LB: Không gửi request mới sang v1
    CLIENT->>OLD: Request đang xử lý hoàn thành
    DOCKER->>OLD: SIGTERM
    OLD->>OLD: Ngừng nhận mới, đợi in-flight
    OLD-->>DOCKER: Thoát sạch trước deadline
    Note over DOCKER,OLD: Nếu quá timeout: SIGKILL
~~~

Sơ đồ diễn giải những bước cần **phối hợp**. Docker không tự thông báo readiness=false cho mọi proxy và cũng không bảo đảm LB ngừng gửi traffic trước khi SIGTERM chỉ vì image có `HEALTHCHECK`. Thứ tự drain/routing có thể được orchestrator quản lý hoặc cần cơ chế ứng dụng hạ tầng tự triển khai.

### 4.3. PID 1 và exec form

Dockerfile nên dùng **exec form** để tránh một shell trung gian nuốt signal:

~~~dockerfile
# Nên dùng khi app là tiến trình chính
CMD ["node", "app.js"]

# Dễ gây sai lệch xử lý tín hiệu nếu không dùng exec đúng cách
CMD node app.js
~~~

Với shell form, Docker thường chạy `/bin/sh -c ...` làm tiến trình chính; shell có thể không chuyển tiếp signal cho child như mong muốn. Khi cần script khởi động, kết thúc script bằng `exec your-program`, xử lý trap/wait phù hợp.

Ứng dụng làm PID 1 trong container còn phải xét việc xử lý process con/zombie. Docker `--init` hoặc Compose `init: true` có thể giúp truyền tín hiệu/thu gom tiến trình con, nhưng **không thay thế logic shutdown của app**.

### 4.4. Stop timeout chọn thế nào?

Không chọn timeout theo cảm tính:

| Loại công việc | Điều cần đo | Thái độ thiết kế |
|---|---|---|
| HTTP request ngắn | Request latency p99, keep-alive và connection draining | Dừng nhận mới, đợi request đang hoạt động |
| Job/queue worker | Thời gian xử lý một job, ACK/retry/idempotency | Ngừng lấy job mới; hoàn tất hoặc bàn giao công việc |
| Database | Transaction, checkpoint, flush và recovery | Dùng signal/quy trình dừng chính thức của DBMS |
| Streaming/WebSocket | Kết nối dài, reconnect của client | Có giao thức thông báo/đóng có kiểm soát |
| Java API | Request latency, GC, thread pool, JVM shutdown hooks | Cấu hình framework shutdown, tránh ép SIGKILL quá sớm |

**Stop timeout phải đủ cho drain thực tế nhưng vẫn hữu hạn.** Nếu một request có thể chạy vô hạn, cần deadline và xử lý lỗi chủ động. Kéo timeout lên rất lớn không thay thế một quy trình drain tốt.

## 5. Ví dụ thực hành: một API Node.js không cần dependency bên ngoài

Để thấy rõ cả readiness và shutdown, ta tạo một HTTP server nhỏ dùng **thư viện chuẩn Node.js**. Server:

- Khởi động, đợi vài giây để mô phỏng chuẩn bị tài nguyên.
- Cung cấp `/health/live` và `/health/ready`.
- Cung cấp `/version` để nhận diện artifact thực sự đang phục vụ.
- Cung cấp `/work` mô phỏng một request dài.
- Khi nhận SIGTERM: chuyển readiness sang false, dành thời gian ngắn để upstream ngừng route, ngừng chấp nhận connection mới và đợi request đang chạy, nhưng có deadline để không treo vô hạn.

### 5.1. Cấu trúc lab

~~~text
graceful-health-lab/
├── Dockerfile
├── .dockerignore
├── app.js
├── healthcheck.js
└── compose.yaml          # Tạo ở mục 10
~~~

**Lưu ý an toàn:** thư mục lab và tên image/container sử dụng riêng cho bài. Không chạy lệnh stop/rm trên service production có cùng tên. Các endpoint chỉ phục vụ học tập, không có xác thực hoặc dữ liệu nhạy cảm; chỉ publish ra loopback host.

### 5.2. Nội dung `app.js`

~~~javascript
'use strict';

const http = require('node:http');

const port = Number(process.env.PORT || 8080);
const version = process.env.APP_VERSION || 'dev';
const startupMs = Number(process.env.APP_STARTUP_MS || 4000);

let ready = false;
let stopping = false;
let activeRequests = 0;

const server = http.createServer((req, res) => {
  const pathname = new URL(req.url, 'http://localhost').pathname;

  const respond = (status, text) => {
    res.writeHead(status, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end(text + '\n');
  };

  if (pathname === '/health/live') {
    return respond(200, 'alive');
  }

  if (pathname === '/health/ready') {
    return respond(ready && !stopping ? 200 : 503,
                   ready && !stopping ? 'ready' : 'not-ready');
  }

  if (!ready || stopping) {
    return respond(503, 'draining-or-starting');
  }

  if (pathname === '/version') {
    return respond(200, version);
  }

  if (pathname === '/work') {
    activeRequests += 1;
    res.on('close', () => {
      activeRequests = Math.max(0, activeRequests - 1);
    });

    // Mô phỏng công việc 6 giây, không gọi API bên ngoài.
    setTimeout(() => {
      if (!res.destroyed && !res.writableEnded) {
        respond(200, 'work-complete-' + version);
      }
    }, 6000);
    return;
  }

  return respond(404, 'not-found');
});

server.listen(port, '0.0.0.0', () => {
  console.log('listening port=' + port + ' version=' + version);
});

setTimeout(() => {
  ready = true;
  console.log('ready version=' + version);
}, startupMs);

function shutdown(signal) {
  if (stopping) return;
  stopping = true;
  ready = false;

  console.log('signal=' + signal + ' readiness=false active=' + activeRequests);

  // Demo: cho upstream 2 giây để nhận tín hiệu drain.
  // Không phải cơ chế bảo đảm rằng một proxy thật đã cập nhật.
  setTimeout(() => {
    server.close(() => {
      console.log('graceful-exit active=' + activeRequests);
      process.exit(0);
    });

    // Deadline riêng của app, nhỏ hơn Docker stop timeout ở lab.
    setTimeout(() => {
      console.error('drain-deadline-exceeded active=' + activeRequests);
      process.exit(1);
    }, 18000).unref();
  }, 2000);
}

process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGINT', () => shutdown('SIGINT'));
~~~

Cách hoạt động:

- Trong vài giây đầu, `/health/live` trả 200 vì server đang chạy, nhưng `/health/ready` trả 503 vì chưa hoàn thành startup.
- Khi timer startup hoàn thành, readiness trở thành true; `/version` và `/work` mới phục vụ.
- `/work` mô phỏng request 6 giây, đủ để quan sát in-flight request trong quá trình dừng.
- Khi nhận SIGTERM, ứng dụng đặt `stopping=true` và readiness=false; sau 2 giây, gọi `server.close`. Trên Node.js hiện đại, `server.close` ngừng nhận kết nối mới và đợi những request đang hoạt động kết thúc theo cơ chế của HTTP server.
- App đặt deadline bổ sung 18 giây sau khi bắt đầu đóng server; Docker stop timeout lab là 25 giây, giúp có giới hạn rõ. Đây là **giá trị demo**, phải đo và điều chỉnh khi triển khai thật.
- Không dùng `process.exit(0)` ngay tại đầu signal handler: làm thế sẽ giết request đang xử lý.

**Giới hạn của lab:** `ready=false` chỉ có ích nếu thành phần định tuyến **thực sự thăm dò và tôn trọng readiness**. Việc in log không tự khiến proxy bên ngoài bỏ route. Giả lập startup và drain ở đây giúp hiểu cơ chế, không chứng minh zero-downtime production.

### 5.3. Healthcheck script `healthcheck.js`

~~~javascript
'use strict';

const http = require('node:http');

const req = http.get('http://127.0.0.1:8080/health/ready', (res) => {
  res.resume();
  process.exit(res.statusCode === 200 ? 0 : 1);
});

req.setTimeout(1500, () => {
  req.destroy(new Error('healthcheck timeout'));
});

req.on('error', () => {
  process.exit(1);
});
~~~

Script có chủ đích:

- Kết nối bằng `127.0.0.1` **bên trong container**, không cần publish port.
- Yêu cầu **HTTP 200** mới trả exit code 0; `503` dẫn đến exit code 1.
- Giới hạn thời gian chờ để tránh probe treo lâu.
- Không chứa username/password, không log response body và không cần cài `curl` vào image runtime.

Không coi `/health/ready` là endpoint bảo mật. Nếu publish ra Internet, cần chính sách hạn chế lộ thông tin; health endpoint công khai quá nhiều metadata có thể giúp đối tượng xấu suy đoán kiến trúc và trạng thái hệ thống.

### 5.4. Dockerfile hoàn chỉnh

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine

WORKDIR /app
ARG APP_VERSION=1.0.0
ENV APP_VERSION=$APP_VERSION
ENV PORT=8080
ENV APP_STARTUP_MS=4000

COPY --chown=node:node app.js healthcheck.js ./

USER node
EXPOSE 8080
STOPSIGNAL SIGTERM

HEALTHCHECK --interval=5s --timeout=2s \
            --start-period=10s --retries=3 \
    CMD ["node", "/app/healthcheck.js"]

CMD ["node", "app.js"]
~~~

Image dùng **exec-form CMD** nên Node là tiến trình chính/PID 1 trong cấu hình thông thường. `STOPSIGNAL SIGTERM` định nghĩa tín hiệu dừng. `USER node` hạn chế quyền runtime; demo chỉ cần đọc file trong `/app` và mở cổng 8080.

`ARG APP_VERSION` được dùng cho **phiên bản không nhạy cảm**. Không dùng `ARG` để đưa password/token vào image; nếu BuildKit cần bí mật trong lúc build, phải dùng secret mount đúng cách.

### 5.5. `.dockerignore`

~~~text
.git/
node_modules/
npm-debug.log*
.env
.env.*
*.log
tmp/
~~~

Vì ứng dụng không có dependency ngoài nên Dockerfile chỉ copy đúng hai file JavaScript. Cách này giúp tránh đưa dữ liệu không liên quan và secret của thư mục local vào image.

## 6. Lab A — Build, theo dõi starting → healthy và kiểm tra endpoint

Đứng trong thư mục `graceful-health-lab`.

### 6.1. Build image v1

~~~bash
docker build --progress=plain \
  --build-arg APP_VERSION=1.0.0 \
  -t graceful-lab:1.0.0 .
~~~

Image kết quả có healthcheck và shutdown handling. Khi build xong, Docker **chưa chạy container**; `docker image inspect` giúp xác minh metadata:

~~~bash
docker image inspect graceful-lab:1.0.0 \
  --format '{{json .Config.Healthcheck}}'

docker image inspect graceful-lab:1.0.0 \
  --format '{{json .Config.StopSignal}}'
~~~

### 6.2. Chạy với stop timeout rõ ràng

~~~bash
docker run -d \
  --name graceful-v1 \
  --stop-timeout=25 \
  -p 127.0.0.1:18080:8080 \
  graceful-lab:1.0.0
~~~

Lệnh `-p 127.0.0.1:18080:8080` chỉ publish cổng qua IPv4 loopback host, phù hợp bài lab. Nó không được thiết kế để phục vụ người dùng qua mạng công cộng.

### 6.3. Quan sát health status

Ngay sau khi tạo:

~~~bash
docker ps --filter name=graceful-v1
docker inspect graceful-v1 --format '{{json .State.Health}}'
docker logs --tail 20 graceful-v1
~~~

Trong thời gian đầu, health có thể là `starting`; sau khi ứng dụng sẵn sàng và lượt probe thành công, trạng thái chuyển thành `healthy`. Timing thực tế tùy scheduler và thời gian tải image, nên không yêu cầu luôn quan sát đủ mọi trạng thái bằng mắt.

Nếu cần theo dõi liên tục trong một terminal chẩn đoán, có thể dùng:

~~~bash
docker events \
  --filter container=graceful-v1 \
  --filter event=health_status
~~~

Lệnh `docker events` theo dõi sự kiện cho đến khi bạn dừng bằng Ctrl+C; nó **không thay đổi container**. Nếu công cụ/phiên bản không hiển thị filter như mong muốn, tiếp tục quan sát qua inspect.

### 6.4. Gọi HTTP endpoint

~~~bash
curl -i http://127.0.0.1:18080/health/live
curl -i http://127.0.0.1:18080/health/ready
curl -i http://127.0.0.1:18080/version
~~~

Trên PowerShell, nếu `curl` trỏ tới alias, dùng `curl.exe`. Kết quả dự kiến sau khi container sẵn sàng:

~~~text
GET /health/live  -> HTTP 200, alive
GET /health/ready -> HTTP 200, ready
GET /version      -> HTTP 200, 1.0.0
~~~

Đây là **kết quả diễn giải**, không phải raw output chính xác của `curl -i` (thực tế có status line, headers và body).

### 6.5. Đọc log của Docker healthcheck

~~~bash
docker inspect graceful-v1 \
  --format '{{json .State.Health.Log}}'
~~~

Output chứa các lần probe gần nhất và exit code. Khi ứng dụng khởi tạo chậm, một vài lần probe có thể trả 503, nhưng trong thời gian `--start-period` các failure này có cách tính riêng. Khi một lượt thành công, health trở thành healthy.

Không sao chép toàn bộ health log của container production chứa thông tin nhạy cảm vào ticket công khai.

## 7. Lab B — Quan sát dừng mềm và in-flight request

### 7.1. Mở hai terminal

**Terminal A:** khi `graceful-v1` đã healthy, gửi một request kéo dài khoảng 6 giây:

~~~bash
curl -v http://127.0.0.1:18080/work
~~~

**Terminal B:** sau khi thấy request đã bắt đầu nhưng **trước khi nó hoàn thành**, chạy:

~~~bash
docker stop --time 25 graceful-v1
docker logs --tail 30 graceful-v1
~~~

Đừng cố chạy đồng thời theo kiểu xóa container hoặc ép `docker kill`; mục tiêu là quan sát signal dừng mềm.

Trong điều kiện bình thường, các log có thể cho thấy:

~~~text
signal=SIGTERM readiness=false active=1
graceful-exit active=0
~~~

Và Terminal A có cơ hội nhận `work-complete-1.0.0` trước khi container kết thúc. **Không cam kết tuyệt đối** vì Docker host port forwarding, client timeout hoặc thành phần proxy có thể đóng connection trong lúc container dừng; lab nhằm chứng minh ứng dụng **có cơ chế chờ in-flight**, chứ không mô phỏng đầy đủ một LB production.

### 7.2. Điều gì xảy ra nếu request quá dài?

Ứng dụng demo tự giới hạn thời gian drain và Docker có stop timeout 25 giây. Nếu request/connection không kết thúc trước deadline, app có thể thoát khác 0 hoặc Docker áp dụng SIGKILL.

Trong production, cần xác định:

- Request latency p95/p99 và request tối đa.
- Thời gian để load balancer bỏ một endpoint khỏi danh sách phục vụ.
- Timeout ở client, ingress/proxy, ứng dụng và Docker/orchestrator.
- Công việc nào có thể retry an toàn và idempotent.
- Cách xử lý WebSocket/streaming/queue job dài hạn.

**Tăng timeout không tạo sự bảo đảm về không mất request.** Thiết kế ứng dụng cần biết cách hủy/bàn giao và xác nhận công việc.

### 7.3. So sánh SIGTERM và SIGKILL

~~~bash
# SIGTERM kèm thời gian chờ: ứng dụng có cơ hội xử lý
docker stop --time 25 graceful-v1

# Chỉ để hiểu khái niệm: kill trực tiếp sẽ không chạy graceful handler
# KHÔNG áp dụng lên service đang xử lý dữ liệu thật.
docker kill --signal=SIGKILL CONTAINER_NAME
~~~

Lệnh thứ hai được ghi như **minh họa**, không phải bước cần thực thi trong lab; thay placeholder bằng container riêng nếu thật sự cần thử ở môi trường cho phép.

Sau khi stop, container vẫn tồn tại để inspect:

~~~bash
docker inspect graceful-v1 \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}}'
~~~

Lệnh stop không xóa image hoặc named volume. Việc container thoát sạch không có nghĩa một database ngoài container đã commit mọi thao tác; cần thiết kế transaction/ack đúng mức.

## 8. Health status không phải một chính sách tự chữa lỗi

### 8.1. Container unhealthy nhưng vẫn running

Giả sử `/health/ready` trả 503 liên tục đủ số lần. Docker có thể đánh dấu container `unhealthy`, trong khi tiến trình PID 1 vẫn chạy.

~~~bash
docker ps --format 'table {{.Names}}\t{{.Status}}'
docker inspect CONTAINER_NAME \
  --format '{{json .State.Health}}'
~~~

Đừng suy rằng Docker sẽ tự restart. Nếu ứng dụng tiếp tục chạy nhưng kẹt logic, cấu hình `--restart=always` không nhất thiết có tác dụng cho health failure vì restart policy chủ yếu xử lý **process/container exit**.

### 8.2. Tại sao không nên “restart nếu unhealthy” bằng mọi giá?

Một probe readiness phụ thuộc database có thể trả 503 khi database đang upgrade. Nếu cả trăm container restart chỉ vì cùng dependency bị chậm, sự cố có thể tệ hơn:

- Tăng lưu lượng reconnect và cold-start.
- Làm mất cache, tăng CPU/MEM.
- Làm mất in-flight request hoặc công việc chưa commit.
- Gây vòng lặp restart dù lỗi nằm ở dependency bên ngoài.

Tách biệt các chính sách:

- **Readiness:** bỏ instance khỏi nơi nhận traffic khi cần.
- **Liveness:** cân nhắc restart khi tiến trình thật sự không thể hồi phục.
- **Startup:** cho khởi động chậm đủ thời gian, tránh đánh lỗi quá sớm.
- **Restart/repair:** quyết định của orchestrator/quy trình vận hành, không phải tự động suy từ một HTTP status.

Docker HEALTHCHECK đơn lẻ không thể thực thi trọn ba chính sách trên; cần chọn nghĩa của probe và thiết kế hệ thống dùng tín hiệu đó.

### 8.3. False positive và false negative

**False positive:** probe trả 200 nhưng đường nghiệp vụ chính không hoạt động, ví dụ trả `ok` cố định mà không kiểm tra service sẵn sàng.

**False negative:** probe quá nhạy, ví dụ một dependency không thiết yếu timeout trong 1 giây làm app bị đánh unhealthy dù phần lớn request có thể được phục vụ.

Cần chọn timeout, interval, retries và nội dung kiểm tra dựa trên **service-level objective**, số liệu thực và đặc tính dependency. Tránh kiểm tra vòng lặp vô hạn hoặc thực hiện truy vấn đắt đỏ mỗi 1 giây.

## 9. Thay phiên bản: image mới không làm container cũ tự đổi

### 9.1. Quy trình v1 → v2 có những bước độc lập

1. Build/test image v2 (tốt hơn nếu có CI và scan).
2. Push v2 lên registry với version rõ, ghi digest.
3. Pull/tạo container mới từ v2 trên môi trường đích.
4. Chờ readiness thực và kiểm tra health, version, log.
5. Cho router/proxy gửi request mới tới v2.
6. Đánh dấu v1 draining, ngừng gửi request mới tới v1.
7. Gửi stop signal đến v1, đợi in-flight và thời gian cleanup.
8. Giữ artifact/metadata để rollback khi cần, kiểm tra metric sau rollout.

Một số bước có thể được orchestrator tự động hóa, nhưng **`docker pull`, `docker restart` và `docker compose up` không tự bảo đảm tất cả**.

### 9.2. Tag, digest và khả năng rollback

Tag `api:latest` có thể bị gán lại vào một image mới, nên:

- Dùng tag version bất biến theo chính sách release, ví dụ `api:2.0.0`.
- Ghi lại digest image thực sự phát hành/triển khai.
- Theo dõi commit, test report, SBOM/scanning và cấu hình runtime đi kèm.
- Không xem việc `docker image ls` có tag v2 là bằng chứng container đang chạy v2.
- Giữ v1 hoặc phiên bản rollback được kiểm chứng đủ lâu.

Thay image không tự nâng cấp dữ liệu trong volume/database. Khi schema migration không tương thích ngược, rollback binary có thể không đủ; phải thiết kế migration/rollback độc lập và cân nhắc backup.

### 9.3. Readiness trước chuyển route và graceful stop sau chuyển route

~~~mermaid
sequenceDiagram
    participant CI as CI / Registry
    participant ROUTER as Reverse proxy / LB
    participant V1 as Container v1
    participant V2 as Container v2
    CI->>V2: Deploy image v2
    V2->>V2: Startup, readiness=503
    ROUTER->>V1: Request mới vẫn đến v1
    V2->>V2: Ready, probe trả 200
    ROUTER->>V2: Bắt đầu chuyển traffic
    ROUTER->>V1: Ngừng gửi request mới
    V1->>V1: Drain in-flight
    V1->>V1: SIGTERM, cleanup có deadline
    Note over V1,V2: V1 kết thúc; v2 đã được kiểm chứng
~~~

Trong triển khai tốt, **routing/draining và stop signal có thể cần thứ tự cụ thể**, và readiness polling có độ trễ. Đừng đặt một khoảng sleep tùy ý rồi khẳng định đã có zero downtime; proxy phải thực sự có khả năng nhận biết instance sẵn sàng và duy trì routing an toàn.

## 10. Lab C — Chạy song song v1 và v2 để quan sát thay phiên bản

Bài lab dùng **hai container và hai port loopback host khác nhau**. Nó không tự chuyển lưu lượng của một URL production; bạn sẽ xác minh cả hai phiên bản trước khi quyết định thay thế.

### 10.1. Build image v2

~~~bash
docker build --progress=plain \
  --build-arg APP_VERSION=2.0.0 \
  -t graceful-lab:2.0.0 .
~~~

Image v1 vẫn tồn tại với tag `graceful-lab:1.0.0`. Không ghi đè cùng một tag rồi gọi đó là cơ chế rollout.

### 10.2. Tạo v2 mà không chiếm cổng của v1

~~~bash
docker run -d \
  --name graceful-v2 \
  --stop-timeout=25 \
  -p 127.0.0.1:18081:8080 \
  graceful-lab:2.0.0
~~~

Hai container dùng cùng cổng **8080 bên trong** nhưng publish ra **18080** (v1) và **18081** (v2) trên host; không xung đột port.

Nếu `graceful-v1` đã được stop trong Lab B, có thể start lại:

~~~bash
docker start graceful-v1
~~~

Chỉ chạy khi container v1 do lab tạo vẫn còn tồn tại. Nếu đã xóa, có thể tạo lại bằng lệnh ở mục 6.2; không dùng lại tên của container không thuộc lab.

### 10.3. Chờ v2 healthy và kiểm tra version

~~~bash
docker ps --filter name=graceful-
docker inspect graceful-v2 --format '{{json .State.Health}}'
curl http://127.0.0.1:18080/version
curl http://127.0.0.1:18081/version
~~~

Khi cả hai ready, kết quả từ endpoint `/version` lần lượt phải là `1.0.0` và `2.0.0`. Nếu v2 `unhealthy`, **không chuyển traffic và không xóa v1**; xem log, probe và lỗi dependency.

Bạn cũng có thể kiểm tra health với lệnh:

~~~bash
docker inspect graceful-v2 \
  --format 'status={{.State.Status}} health={{.State.Health.Status}}'
~~~

Kết quả `running, healthy` chỉ chứng minh điều kiện probe v2 đang đạt; nên tiếp tục test nghiệp vụ, metrics và cấu hình phụ thuộc.

### 10.4. Điều gì còn thiếu để đạt zero downtime?

Trong lab, client đang gọi trực tiếp `localhost:18080`. Dù v2 healthy tại `localhost:18081`, request gửi đến 18080 **không tự chuyển** sang 18081. Bạn cần:

- Một **reverse proxy/load balancer** có địa chỉ truy cập ổn định của client.
- Hai upstream v1/v2 hoặc cơ chế service discovery hỗ trợ route.
- Cấu hình ngừng route tới v1 và bắt đầu route tới v2 **sau khi xác nhận readiness**.
- Cơ chế giữ các kết nối in-flight ở v1 đến khi hoàn thành, sau đó stop v1.
- Theo dõi lỗi, latency và khả năng rollback.

~~~mermaid
flowchart LR
    USER["Client<br/>URL ổn định"] --> LB["Reverse proxy / Router"]
    LB -->|"Trước cutover"| V1["v1:18080<br/>healthy"]
    LB -->|"Sau khi v2 ready"| V2["v2:18081<br/>healthy"]
    V1 -.->|"drain, graceful stop"| OFF["Ngừng v1"]
~~~

**Không được tuyên bố lệnh Docker trong lab này tự triển khai không gián đoạn.** Nó chỉ chứng minh cách **chuẩn bị hai version song song, quan sát health/version và dừng bản cũ có kiểm soát**. Hạ tầng chuyển route chưa được xây trong lab.

### 10.5. Dừng và dọn đúng tài nguyên

Khi đã kết thúc thực hành:

~~~bash
docker stop --time 25 graceful-v1 graceful-v2
docker rm graceful-v1 graceful-v2
~~~

Nếu container đã stop từ trước, Docker có thể thông báo container không chạy; kiểm tra `docker ps -a`. Hai tag image vẫn được giữ cho các bài kiểm tra khác; nếu cần xóa, chỉ xóa đúng tag demo sau khi xác minh không còn container phụ thuộc.

## 11. Docker Compose: phụ thuộc healthy, stop_grace_period và thay image

### 11.1. Compose có thể đợi dependency healthy trước khi khởi động service khác

Ví dụ `compose.yaml` trong thư mục lab, **sau khi dọn container CLI** ở mục 10 để tránh port 18080 bị chiếm:

~~~yaml
services:
  api:
    image: graceful-lab:1.0.0
    ports:
      - "127.0.0.1:18080:8080"
    stop_signal: SIGTERM
    stop_grace_period: 25s
    healthcheck:
      test: ["CMD", "node", "/app/healthcheck.js"]
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 10s
    init: true

  smoke:
    image: node:22-alpine
    depends_on:
      api:
        condition: service_healthy
    command:
      - node
      - -e
      - >-
        const http=require('node:http');
        http.get('http://api:8080/health/ready',res=>{
          console.log('health-response',res.statusCode);
          res.resume();
          process.exitCode=res.statusCode===200?0:1;
        }).on('error',()=>{process.exitCode=1;});
~~~

Ý nghĩa:

- `healthcheck` của service có thể override chỉ thị healthcheck từ image. Ở đây hai nơi dùng chung script.
- `depends_on: condition: service_healthy` yêu cầu Compose **đợi dependency api healthy** khi khởi động service phụ thuộc theo cơ chế hỗ trợ.
- `stop_signal` và `stop_grace_period` quyết định cách Compose/Engine gửi stop và thời gian chờ.
- `init: true` dùng tiến trình init nhỏ để forward signal/thu gom tiến trình con; Node vẫn cần xử lý SIGTERM của riêng nó.
- `smoke` gọi `http://api:8080` qua DNS nội bộ Compose network, không cần đi qua cổng host 18080.
- HTTP probe trong image/Compose gọi loopback riêng của `api`, còn smoke đi qua network service name.

Chạy:

~~~bash
docker compose config
docker compose up -d api
docker compose ps
docker compose run --rm smoke
docker compose logs --tail 30 api
~~~

Kết quả mong đợi smoke in `health-response 200` nếu API đã healthy và vẫn ready. Nếu API healthy nhưng sập ngay sau đó, smoke vẫn có thể thất bại: **đây không phải giao dịch nguyên tử giữa kiểm tra và request**.

### 11.2. `depends_on: service_healthy` có làm service luôn sẵn sàng không?

Không. Nó là **điều kiện khi Compose khởi tạo dependency**, không phải một bộ giám sát liên tục để:

- Tự chuyển traffic sang replica khác khi api unhealthy.
- Tự restart một container đang running nhưng unhealthy.
- Tự triển khai phiên bản mới.
- Tự rollback image sau khi health xuống.

Nếu API unhealthy về sau, bạn cần monitoring, routing policy, quy trình can thiệp hoặc orchestrator có khả năng phù hợp.

### 11.3. Compose restart policy khác healthcheck

Có thể thêm:

~~~yaml
restart: unless-stopped
~~~

vào service để kiểm soát trường hợp container **exit**. Nhưng nếu PID 1 vẫn chạy và probe trả 503, restart policy đó **không phải bộ xử lý unhealthy tự động**. Một container restart liên tục cũng có thể cần startup grace hợp lý để không đánh sai health.

### 11.4. `docker compose up -d --build` có zero downtime không?

**Không bảo đảm.** Với service Compose một replica, khi image/tag/config thay đổi, Compose có thể **stop và recreate container cũ**, dẫn đến khoảng gián đoạn trước khi instance mới healthy.

Kể cả dùng:

~~~bash
docker compose up -d --build
docker compose ps
~~~

lệnh hoàn thành cũng không tự chứng minh client không gặp lỗi trong lúc thay. Trên phiên bản Compose hỗ trợ, `docker compose up --wait` có thể **đợi service running/healthy trước khi trả kết quả**, nhưng nó không tự triển khai blue-green routing hay bảo vệ mọi request đang chạy.

Muốn triển khai không gián đoạn cần kiến trúc có nhiều instance, routing readiness-aware, connection draining và thứ tự rollout thích hợp. Nếu nhiều replica cùng publish một host port cố định, sẽ có xung đột; thường phải đặt proxy/ingress trước các replica trong network nội bộ thay vì publish cùng port trên mọi container.

### 11.5. Áp dụng stop_grace_period khi thay service

Khi Compose tái tạo service, `stop_grace_period: 25s` giúp Docker cho app thời gian dừng mềm, nhưng **không tự bảo đảm bản mới đã healthy trước khi bản cũ bị stop**. Đây là hai yêu cầu khác nhau:

1. Stop timeout đủ cho v1 drain.
2. Routing/start-first/readiness bảo đảm v2 nhận traffic đúng lúc.

Nếu chỉ cấu hình mục 1, hệ thống vẫn có thể downtime trong khoảng v2 khởi tạo. Nếu chỉ cấu hình mục 2, request đang xử lý ở v1 vẫn có thể bị cắt nếu stop quá gấp.

## 12. Blue-green, rolling update và rollback

### 12.1. Blue-green deployment

**Blue-green** duy trì hai môi trường/version song song:

- Blue (v1) đang phục vụ.
- Green (v2) được khởi động, kiểm tra readiness, test smoke.
- Router chuyển traffic sang Green.
- Blue được drain và dừng sau khi xác minh ổn định.
- Nếu Green có lỗi, route có thể quay lại Blue **nếu Blue vẫn còn chạy và dữ liệu vẫn tương thích**.

Trong Docker Compose, có thể dùng hai project/service khác nhau và một reverse proxy đứng trước. Nhưng **Compose không tự điều khiển cutover không gián đoạn** nếu không có cơ chế proxy/automation riêng. Phải quản lý DNS/network aliases, cổng, health và cấu hình endpoint rõ ràng.

### 12.2. Rolling update

**Rolling update** thay từng replica hoặc nhóm replica theo đợt, giữ đủ capacity đang phục vụ khi phiên bản mới lên. Nó thường yêu cầu orchestrator có khái niệm replica, readiness, routing, update strategy và rollback.

Ví dụ ý tưởng trong **Docker Swarm** (không phải Compose local):

~~~yaml
deploy:
  replicas: 3
  update_config:
    parallelism: 1
    delay: 5s
    order: start-first
    failure_action: rollback
  rollback_config:
    parallelism: 1
    order: stop-first
~~~

Đây là **đoạn cấu hình minh họa cho deployment có scheduler phù hợp**, không phải `compose.yaml` runnable độc lập. `start-first` cần đủ tài nguyên để chạy replica mới đồng thời với replica cũ; một cấu hình published port theo host mode hoặc tài nguyên bị giới hạn có thể ngăn chạy song song. Hành vi rollout dựa trên health/failure còn phụ thuộc Swarm, cấu hình monitor, khả năng nhận lưu lượng và image.

**Không lấy một vài dòng update_config làm bằng chứng mọi request sẽ không gián đoạn**. Thực tế cần load balancer, readiness, signal handling, capacity headroom và test rollout dưới tải.

### 12.3. Rollback có điều kiện

Trước khi phát hành, nên lưu:

| Dữ liệu | Vì sao cần? |
|---|---|
| Image tag **và digest** của v1/v2 | Xác định artifact được triển khai, tránh tag mutable |
| Cấu hình Docker/Compose phiên bản tương ứng | Rollback image nhưng cấu hình mới có thể không tương thích |
| Migration database/schema | Binary v1 có thể không chạy với schema/data v2 |
| Health/latency/error baseline | Biết khi nào v2 tốt hơn hoặc xấu đi |
| Log, metrics, trace và release ID | Điều tra lỗi, kiểm chứng cutover |
| Quy trình chuyển route ngược | Giảm thời gian khôi phục nếu v2 lỗi |

**Rollback không phải lúc nào cũng chỉ là pull image cũ**. Khi migration ghi dữ liệu mới hoặc thay đổi external dependency không tương thích, cần thiết kế expand/contract schema, feature flag, backup/restore hoặc phương án khác.

## 13. Healthcheck với dependency và thứ tự startup

### 13.1. Vì sao `depends_on` kiểu đơn giản chưa đủ?

Trong Compose, viết:

~~~yaml
services:
  web:
    depends_on:
      - db
  db:
    image: postgres:17
~~~

thường giúp Compose **khởi tạo db trước web** theo thứ tự service. Nhưng chỉ vì process database đã được tạo/chạy không đồng nghĩa database đã sẵn sàng kết nối, đã áp dụng schema hoặc đã đạt yêu cầu ứng dụng.

Nếu cần chờ health:

~~~yaml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_USER: example
      POSTGRES_PASSWORD: example-only-not-production
      POSTGRES_DB: app
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U example -d app"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

  web:
    image: YOUR_WEB_IMAGE
    depends_on:
      db:
        condition: service_healthy
~~~

Đây là **mẫu minh họa cấu trúc Compose**, không phải cấu hình production: mật khẩu mẫu chỉ dùng trong lab, và `YOUR_WEB_IMAGE` phải thay bằng image thật. Không lưu mật khẩu production trong YAML; dùng cơ chế secrets và quản lý credential phù hợp.

**Giới hạn của `pg_isready`:** công cụ xác minh PostgreSQL chấp nhận kết nối theo cách kiểm tra của nó, **không chứng minh schema/migration, account privilege hay query nghiệp vụ đều sẵn sàng**. Một app thật cần startup logic và retry/backoff cho dependency, không phụ thuộc hoàn toàn vào một lần Compose gate.

### 13.2. Healthcheck không thay thế retry

Mạng, DNS, database và các dependency có thể biến động sau khi Compose đã khởi động. Nếu app chỉ thử kết nối DB một lần rồi thoát khi thất bại, `depends_on: service_healthy` vẫn không loại bỏ mọi race condition hoặc lỗi runtime.

Thực hành tốt:

1. Áp dụng retry/backoff có giới hạn trong ứng dụng với dependency tạm mất.
2. Đặt readiness=false khi không thể phục vụ request quan trọng.
3. Tránh đưa dependency không cần thiết vào liveness để giảm restart storm.
4. Đặt timeout phù hợp để probe không treo.
5. Theo dõi dependency error rate, latency và queue length riêng.

### 13.3. Migration và readiness

Nếu một bản phát hành phải chạy database migration trước khi phục vụ, cần xác định:

- Migration chạy ở job/bước triển khai riêng hay trong mọi replica?
- Có được phép chạy đồng thời nhiều migration không?
- Schema mới có tương thích với v1 trong giai đoạn blue-green không?
- Nếu migration thất bại, readiness phải thế nào và rollback có khả thi không?

Không nên để tất cả replica tự động thực hiện migration phá tương thích trong quá trình startup chỉ vì healthcheck đang báo chưa ready. Cần quản lý thứ tự và khóa migration rõ ràng.

## 14. Quan sát, giám sát và chẩn đoán sự cố

### 14.1. Lệnh quan sát mức Docker

~~~bash
docker ps -a
docker inspect CONTAINER_NAME \
  --format '{{json .State.Health}}'
docker logs --tail 100 CONTAINER_NAME
docker inspect CONTAINER_NAME \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}}'
docker events --filter container=CONTAINER_NAME
~~~

Các lệnh dùng placeholder `CONTAINER_NAME` và `docker events` là dạng theo dõi liên tục; dừng bằng Ctrl+C. Nếu container đã bị `--rm` xóa, không còn metadata inspect để đọc; với vấn đề cần chẩn đoán, giữ container hoặc thu log/metrics trước khi dọn.

### 14.2. Bảng triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có khả năng | Cách xác minh/khắc phục |
|---|---|---|
| Container `running` nhưng request lỗi | App chưa ready, listener sai port/interface hoặc dependency lỗi | Health endpoint, logs, DNS/network, readiness |
| Container `starting` lâu | Startup mất nhiều thời gian, probe lỗi, `start-period` chưa phù hợp | Health logs, startup metrics, tool probe có tồn tại không |
| `unhealthy` nhưng không restart | HEALTHCHECK không tự restart; process còn sống | Phân biệt health status với restart policy, xem logs |
| Probe luôn exit 0 dù HTTP 503 | Script không kiểm tra status hoặc che lỗi bằng `|| true` | Thử exit code, xử lý HTTP status rõ |
| Probe báo `curl: not found` | Image tối giản không có `curl` | Dùng binary có sẵn hoặc copy script probe thích hợp |
| Probe trỏ `localhost` sai dịch vụ | Loopback là của container đang probe | Dùng endpoint nội bộ đúng; với dependency khác dùng service DNS |
| Start period 10s nhưng vẫn unhealthy quá sớm | Startup lâu, probe healthy rồi fail lại, interval/retries nhỏ | Đo startup thực, hiểu cách start-period tính failure |
| Compose web chạy trước DB ready | `depends_on` chỉ chờ started hoặc DB healthcheck không đúng | `condition: service_healthy` và retry/backoff trong app |
| Docker stop làm mất request | App thoát ngay, signal không đến app, timeout quá ngắn | Exec-form ENTRYPOINT/CMD, SIGTERM handler, drain, stop grace |
| Container phải SIGKILL mới thoát | Kẹt request/child process, shutdown hook treo hoặc timeout thấp | Logs, in-flight, request deadline, test SIGTERM |
| Đã pull image v2 nhưng chạy mã v1 | Container cũ không tự đổi image | Image ID/digest, recreate container, kiểm tra `/version` |
| Compose up mới có downtime | Stop/recreate trước khi v2 ready hoặc 1 replica không có router | Blue-green/rolling với readiness-aware router và headroom |
| v2 healthy nhưng chưa nhận traffic | Proxy chưa chuyển route, port/public ingress khác | Kiểm tra upstream mapping, LB config, service discovery |
| Chuyển traffic rồi v2 lỗi | Smoke quá nông, dependency hoặc schema không tương thích | Canary/metrics, test nghiệp vụ, rollback và DB compatibility |
| Healthcheck làm CPU cao | Probe quá nặng hoặc interval quá ngắn | Profile probe, giảm chi phí/tần suất hợp lý |
| Healthcheck output lộ bí mật | Script in credential/response nhạy cảm | Loại bỏ nội dung nhạy cảm, thu hồi credential nếu đã lộ |
| Stop timeout 25s nhưng job 60s | Deadline không tương thích thời gian tác vụ | Retry/checkpoint, drain theo job, điều chỉnh policy có đo đạc |

### 14.3. Điều tra theo từng tầng

1. **Artifact đúng chưa?** Image ID/digest, Dockerfile `HEALTHCHECK` và `STOPSIGNAL`, version endpoint.
2. **Container có chạy không?** `.State.Status`, PID 1, exit code và Docker logs.
3. **Probe thực thi được không?** Binary tồn tại, URL đúng container namespace, timeout và HTTP status mapping.
4. **App ready hay chỉ alive?** Phân biệt `/health/live` và `/health/ready`; xem dependency.
5. **Compose/orchestrator có đợi readiness không?** `depends_on`/health behavior, thời điểm tạo service, routing.
6. **Trước shutdown, traffic đã được drain chưa?** Router còn gửi request mới không, có connection dài không?
7. **Signal có đến đúng process không?** Exec form, shell wrapper, init, STOPSIGNAL và stop_grace_period.
8. **App có thoát đúng deadline không?** In-flight, queue, transaction, thread pool, log graceful-exit.
9. **Release v2 đang được truy cập thật chưa?** Inspect image ID, endpoint `/version`, LB upstream và metrics.
10. **Có điều kiện rollback không?** Artifact v1, config, schema compatibility, dữ liệu volume và kế hoạch chuyển route.

### 14.4. Healthcheck là tín hiệu, không phải bằng chứng toàn bộ hệ thống an toàn

Một healthcheck đúng vẫn không thay thế:

- Unit/integration test trong CI.
- Kiểm tra dependency/image và supply chain từ registry.
- Metrics/tracing và cảnh báo dựa trên trải nghiệm người dùng.
- Backup dữ liệu trong volume, migration database có kiểm soát.
- Kiểm tra quy mô tải, graceful shutdown under load và rollback rehearsal.
- Bảo vệ endpoint bằng network/firewall/TLS/auth thích hợp.

**Healthy** là một tín hiệu đủ cụ thể cho mục đích probe, không phải chứng chỉ “ứng dụng không có lỗi”.

## 15. Checklist phát hành có healthcheck và graceful shutdown

Trước khi cho v2 nhận traffic, kiểm tra:

- [ ] Image v2 được build/test, định danh tag/digest rõ và có thể rollback.
- [ ] `HEALTHCHECK` có trong runtime image hoặc Compose, executable thực sự tồn tại.
- [ ] Probe phân biệt HTTP 200 với 503, có timeout và exit code đúng.
- [ ] `start-period`/`interval`/`retries` được đo từ thời gian startup thực.
- [ ] Readiness chỉ true khi instance thật sự đủ điều kiện phục vụ.
- [ ] PID 1 nhận stop signal; app xử lý SIGTERM và có deadline.
- [ ] Stop timeout đủ cho drain trong điều kiện tải dự kiến.
- [ ] Router/orchestrator biết khi nào thêm v2 và loại v1 khỏi upstream.
- [ ] Có đủ capacity để chạy hai phiên bản song song trong lúc rollout khi cần.
- [ ] Không có xung đột published ports, network names hoặc volume access.
- [ ] Database schema/migration tương thích với kế hoạch rollback.
- [ ] Đã kiểm tra in-flight requests, job queue và kết nối dài hạn.
- [ ] Metrics, health, lỗi HTTP và latency được theo dõi sau cutover.
- [ ] Không để credential hoặc dữ liệu nhạy cảm trong healthcheck output/log.
- [ ] Có quy trình xử lý khi v2 unhealthy và không chuyển traffic.

Các mục này mô tả một **mục tiêu vận hành**; không có lệnh Docker đơn lẻ đáp ứng tất cả.

## 16. Bài tập tình huống và câu hỏi tự đánh giá

**Tình huống:** hệ thống Java API có endpoint `/health` luôn trả 200 sau khi web server mở cổng, nhưng ứng dụng cần thêm 20 giây để kết nối database và nạp dữ liệu. Dockerfile đặt `HEALTHCHECK --interval=5s --retries=2`, không có start period. CI phát hành v2 bằng `docker compose up -d --build` với một replica; v1 bị dừng ngay và request người dùng mất khoảng 15 giây. Khi dừng v1, shell script entrypoint không chuyển SIGTERM cho JVM; Docker phải dùng SIGKILL. Đội vận hành muốn loại bỏ gián đoạn mà không đổi dữ liệu database.

### 16.1. Nhiệm vụ thực hành

| Bước | Minh chứng cần thu thập | Câu hỏi cần giải thích |
|---|---|---|
| 1 | Vẽ flow startup → ready → serving → draining → stopped | `running` khác `healthy`/`ready` ra sao? |
| 2 | Thiết kế `/health/live` và `/health/ready` | Vì sao một endpoint chỉ trả 200 không đủ? |
| 3 | Cấu hình `--start-period`, timeout và retries | Ân hạn khởi động khác delay probe thế nào? |
| 4 | Viết health script có exit code đúng | Vì sao HTTP 503 phải dẫn tới probe failure? |
| 5 | Chạy Lab A và inspect `.State.Health` | Đọc `starting`/`healthy`/`unhealthy` thế nào? |
| 6 | Gửi request `/work` rồi chạy `docker stop --time 25` | Dừng mềm cần xử lý in-flight và deadline ra sao? |
| 7 | So sánh exec-form CMD với shell-form | Vì sao PID 1 và signal forwarding ảnh hưởng graceful shutdown? |
| 8 | Dùng Compose `depends_on: service_healthy` | Nó giúp gì và **không** tự làm gì khi dependency unhealthy? |
| 9 | Chạy v1 và v2 song song ở hai port host | Vì sao v2 healthy chưa có nghĩa traffic đã chuyển? |
| 10 | Thiết kế blue-green/rolling có router và rollback | Khi nào stop v1, và ảnh hưởng schema/volume là gì? |

### 16.2. Câu hỏi tự kiểm tra

- **Container đang `running` có nhất thiết sẵn sàng phục vụ không?** Không; PID 1 có thể còn sống khi dependency/endpoint chưa ready.
- **Docker HEALTHCHECK có tự restart container `unhealthy` không?** Không theo mặc định; nó ghi health status, không tự là restart controller.
- **`--start-period=20s` có hoãn mọi probe trong 20 giây không?** Không; nó tạo ân hạn cho lỗi khi startup, probe vẫn có thể chạy.
- **Probe trả HTTP 503 nhưng exit code 0 thì Docker thấy gì?** Docker coi lượt probe **thành công**; script đang ánh xạ health sai.
- **`depends_on: condition: service_healthy` có liên tục loại dependency khỏi route không?** Không; đó là cơ chế gate lúc khởi động của Compose, không phải LB.
- **Docker gửi signal nào trước `docker stop` trên Linux?** Thông thường SIGTERM hoặc stop signal cấu hình, sau timeout có thể SIGKILL.
- **Tại sao nên dùng exec form CMD/ENTRYPOINT?** Để app nhận tín hiệu trực tiếp, tránh shell trung gian không forward signal đúng.
- **`stop_grace_period: 25s` có đảm bảo zero downtime không?** Không; nó chỉ cho app thời gian dừng, cần v2 ready và routing phù hợp.
- **Chạy v2 tại port 18081 có tự thay thế v1 tại 18080 không?** Không; client/router phải được chuyển route.
- **`docker compose up -d --build` một replica có đảm bảo start-first không?** Không; có thể stop/recreate và gây downtime.
- **Vì sao readiness=false cần xuất hiện trước drain?** Để upstream có tín hiệu ngừng gửi request mới, nếu hạ tầng thực sự tôn trọng nó.
- **Vì sao rollback image chưa chắc đủ?** Database/schema, feature flag, config và dữ liệu có thể không tương thích với v1.
- **Healthcheck quá nặng có gây vấn đề không?** Có; nó có thể gây tải phụ, false negative và tăng áp lực tài nguyên.
- **Nên làm gì khi v2 không đạt readiness?** Giữ v1 phục vụ nếu có thể, xem logs/metrics, không chuyển traffic, khắc phục hoặc rollback có kiểm soát.

**Kết luận:** Một phiên bản Docker chỉ thật sự được thay thế an toàn khi **có healthcheck đo điều kiện phục vụ phù hợp, thành phần định tuyến tôn trọng readiness, ứng dụng xử lý stop signal và drain request trong deadline, và kế hoạch rollout/rollback kiểm soát được image lẫn dữ liệu**. Dockerfile cung cấp probe và signal, Docker Engine thực thi trạng thái/stop, Compose hỗ trợ phụ thuộc và vòng đời service, còn việc chuyển traffic không gián đoạn cần hệ thống điều phối hoặc reverse proxy được thiết kế riêng. Phối hợp đúng những lớp này giúp giảm lỗi lúc startup, tránh cắt ngang công việc khi dừng mềm và phát hành phiên bản mới có khả năng kiểm chứng.
