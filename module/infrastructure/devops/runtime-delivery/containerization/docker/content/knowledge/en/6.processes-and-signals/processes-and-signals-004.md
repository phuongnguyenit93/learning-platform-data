# Dừng mềm với SIGTERM và thời điểm chuyển sang kết thúc cưỡng bức

Khi một container đang phục vụ HTTP request, xử lý thông điệp hàng đợi hoặc ghi dữ liệu, dừng tiến trình ngay lập tức có thể làm mất công việc đang thực hiện. Docker cung cấp cơ chế **dừng mềm (graceful shutdown)**: báo cho tiến trình chính biết rằng nó cần thoát, cho ứng dụng một khoảng thời gian để hoàn tất việc cần thiết, rồi mới **kết thúc cưỡng bức** nếu hết thời hạn mà container vẫn chạy.

Trong Linux container, tín hiệu dừng mềm mặc định của `docker stop` thường là **SIGTERM**; khi thời gian chờ kết thúc, Docker có thể gửi **SIGKILL**. Hiểu đúng hai giai đoạn này giúp xây dựng ứng dụng xử lý tín hiệu đúng cách, tránh rollout/rollback bị treo, giảm lỗi khi triển khai Docker Compose và chẩn đoán các lần container kết thúc bất thường. Bài học thuộc phần **Tiến trình và tín hiệu** của Docker, kết nối với cách đóng gói bằng Dockerfile, cách chạy container, giới hạn tài nguyên, mạng, volume và vận hành ứng dụng.

Sau bài này, bạn có thể:

- Phân biệt SIGTERM, SIGINT và SIGKILL, cùng tác động đến tiến trình chính (PID 1) trong container.
- Mô tả trình tự `docker stop`, cách xác định grace period và thời điểm Docker chuyển sang buộc dừng.
- Cấu hình `STOPSIGNAL`, `--stop-signal`, `--stop-timeout` và `docker stop --time` đúng tình huống.
- Viết một HTTP service xử lý SIGTERM: ngừng nhận yêu cầu mới, chờ yêu cầu đang chạy và đóng tài nguyên.
- Dùng `stop_signal`, `stop_grace_period` và `init` trong Docker Compose.
- Dựa vào log, trạng thái, exit code và số liệu tài nguyên để phân biệt dừng bình thường, bị ép dừng và OOM.

## 1. Tín hiệu Linux và tiến trình chính của container

Một container Linux thường có một tiến trình chính được gọi là **PID 1 bên trong PID namespace của container**. Lệnh `CMD`/`ENTRYPOINT` trong image (hoặc command tại lúc chạy) quyết định chương trình nào làm tiến trình chính. Docker quản lý vòng đời container dựa trên tiến trình đó: khi nó kết thúc, container cũng kết thúc.

| Tín hiệu | Ý nghĩa thường gặp | Tiến trình có thể bắt/xử lý? | Khi nào gặp trong Docker? |
| --- | --- | --- | --- |
| **SIGTERM (15)** | Yêu cầu kết thúc có kiểm soát | Có | Mặc định khi `docker stop` gửi tín hiệu đầu tiên trên Linux |
| **SIGINT (2)** | Yêu cầu ngắt, thường liên quan `Ctrl+C` | Có | Chương trình gắn terminal hoặc công cụ điều khiển gửi tín hiệu |
| **SIGKILL (9)** | Buộc kernel kết thúc tiến trình | **Không** thể bắt, bỏ qua hay trì hoãn | Khi quá hạn dừng mềm, hoặc bị kill cưỡng bức |
| **SIGHUP (1)** | Thông báo hangup; một số ứng dụng dùng để reload | Có | Chỉ khi ứng dụng, operator hoặc công cụ gửi; hành vi phụ thuộc chương trình |

Số tín hiệu trong bảng là giá trị thông dụng trên Linux. Docker có thể được cấu hình dùng tín hiệu dừng **khác SIGTERM**, vì vậy khi phân tích lỗi phải kiểm tra cấu hình image và container.

**Điểm đặc biệt của PID 1:** trên Linux, tiến trình PID 1 có quy tắc xử lý tín hiệu khác tiến trình thông thường; không nên giả định handler mặc định sẽ kết thúc nó như mong muốn. Một ứng dụng làm PID 1 cần xử lý tín hiệu dừng rõ ràng, hoặc sử dụng init nhỏ để chuyển tiếp tín hiệu và thu gom tiến trình con. Docker gửi tín hiệu dừng đến tiến trình chính của container; nếu PID 1 là shell wrapper không chuyển tiếp tín hiệu cho ứng dụng bên dưới, ứng dụng có thể không nhận được SIGTERM.

~~~mermaid
flowchart LR
    A["Docker Engine"] -->|"Tín hiệu stop"| B["PID 1 trong container"]
    B --> C{"PID 1 là gì?"}
    C -->|"Ứng dụng"| D["Handler SIGTERM của ứng dụng"]
    C -->|"Shell / init"| E["Phải chuyển tiếp tín hiệu"]
    E --> D
    D --> F["Ngừng nhận việc mới"]
    F --> G["Hoàn tất việc đang chạy"]
    G --> H["Đóng tài nguyên và thoát"]
~~~

## 2. Điều gì xảy ra khi gọi `docker stop`?

Trên Linux, quy trình điển hình:

1. Người vận hành gọi `docker stop CONTAINER`, hoặc công cụ triển khai yêu cầu dừng container.
2. Docker Engine gửi **stop signal** được cấu hình đến tiến trình chính. Nếu không ghi đè, tín hiệu mặc định là SIGTERM.
3. Docker **chờ** cho tiến trình chính kết thúc, tối đa trong một khoảng **grace period**.
4. Nếu tiến trình thoát trước hạn, container chuyển sang `Exited` mà không cần SIGKILL.
5. Nếu hết hạn mà container vẫn chạy, Docker buộc dừng bằng SIGKILL. Khi SIGKILL đến, ứng dụng không còn cơ hội chạy mã cleanup.

~~~mermaid
sequenceDiagram
    participant O as Người vận hành / CI
    participant D as Docker Engine
    participant P as PID 1 trong container
    O->>D: docker stop --time 20 my-api
    D->>P: Gửi SIGTERM (hoặc stop signal đã cấu hình)
    Note over D,P: Bắt đầu đếm thời gian chờ tối đa
    P->>P: Ngừng nhận việc, hoàn tất request, đóng kết nối
    alt PID 1 thoát trước hạn
        P-->>D: Tiến trình kết thúc
        D-->>O: Dừng hoàn tất
    else Quá 20 giây mà vẫn chạy
        D->>P: SIGKILL
        Note over P: Không thể bắt SIGKILL để cleanup
        D-->>O: Container bị buộc dừng
    end
~~~

Trên Docker Engine chạy Linux, thời gian chờ mặc định thường là **10 giây**; với Windows containers, giá trị và cơ chế tín hiệu khác. Trong bài này ta dùng Linux container. Thời gian chờ có thể được chỉnh bằng tùy chọn của lệnh dừng, cấu hình khi tạo container hoặc công cụ điều phối. Hãy kiểm tra cấu hình thực tế của runtime thay vì chỉ dựa vào giá trị mặc định.

| Thời điểm | Tình huống | Kết quả |
| --- | --- | --- |
| Ngay khi gọi `stop` | PID 1 nhận stop signal | Ứng dụng nên khởi động quá trình shutdown |
| Trong grace period | Ứng dụng kết thúc tất cả công việc đúng hạn | Thoát bình thường, tránh SIGKILL |
| Hết grace period | PID 1 vẫn hoạt động | Docker gửi SIGKILL để buộc kết thúc |
| Sau khi dừng | Container vẫn tồn tại nếu không dùng `--rm` | Có thể xem `docker inspect`, `docker logs` và exit code |

Không nên hiểu grace period là Docker bảo đảm mọi request đều hoàn thành. Nó chỉ là **khoảng thời gian tối đa được chờ** trước khi cưỡng bức. Việc đóng kết nối, quyết định chấp nhận yêu cầu mới, commit giao dịch hay xác nhận thông điệp phải do ứng dụng và hệ thống điều phối thực hiện.

## 3. Cấu hình tín hiệu dừng và thời gian chờ

### 3.1. `docker stop --time`

Lệnh:

~~~bash
docker stop --time 20 my-api
~~~

Yêu cầu Docker chờ tối đa **20 giây** sau khi gửi tín hiệu dừng trước khi chuyển sang SIGKILL nếu cần. Cách viết rút gọn thường dùng:

~~~bash
docker stop -t 20 my-api
~~~

Giá trị này áp dụng cho **lần dừng đang thực hiện**, không sửa mã nguồn và không thay đổi image. Giá trị lớn hơn có thể phù hợp với service xử lý request dài; giá trị quá nhỏ dễ cắt ngang công việc. Một số bản CLI hỗ trợ `-1` để chờ vô hạn, nhưng nên tránh vô hạn trong hệ thống tự động vì có thể khiến rollout bị treo không giới hạn.

### 3.2. `docker run --stop-timeout`

Nếu thường xuyên cần cùng một grace period khi dừng container, đặt tại lúc tạo:

~~~bash
docker run -d \
  --name my-api \
  --stop-timeout 30 \
  my-image:1
~~~

Khi dừng mà không chỉ định thời gian khác, Docker sử dụng cấu hình timeout thích hợp của container. Cờ này là **thiết lập của container**; không giống với `--time` truyền vào một lời gọi `docker stop`.

### 3.3. `STOPSIGNAL` và `--stop-signal`

Dockerfile có thể ghi stop signal mặc định vào **metadata của image**:

~~~dockerfile
STOPSIGNAL SIGTERM
~~~

Khi chạy, có thể ghi đè bằng:

~~~bash
docker run -d --name my-api --stop-signal SIGTERM my-image:1
~~~

Ví dụ trên ghi đè bằng cùng SIGTERM nên chỉ minh họa cú pháp; không cần khai báo lại nếu image đã cấu hình đúng. Một số phần mềm có quy ước tín hiệu riêng: chỉ thay thành SIGQUIT, SIGINT hay tín hiệu khác khi tài liệu của **đúng ứng dụng** yêu cầu. Không tùy tiện thay SIGTERM bằng SIGKILL, vì như vậy sẽ bỏ qua cơ hội dọn dẹp mềm.

**Thứ tự điều khiển:** Dockerfile `STOPSIGNAL` định nghĩa mặc định của image; `--stop-signal` ở lúc tạo container có thể ghi đè; `docker stop --time` điều chỉnh **thời gian chờ** chứ không thay tín hiệu.

### 3.4. Dừng mềm khác với kill ngay

~~~bash
docker stop my-api
docker kill my-api
docker kill --signal SIGTERM my-api
~~~

Ba lệnh này có ý nghĩa khác nhau:

- `docker stop` gửi stop signal và **đợi**, rồi chuyển sang buộc dừng khi quá hạn.
- `docker kill` không có tham số `--signal` mặc định gửi SIGKILL ngay, không đợi graceful shutdown.
- `docker kill --signal SIGTERM` gửi SIGTERM nhưng **không** tự cung cấp trình tự chờ rồi SIGKILL như `docker stop`. Nó hữu ích khi chủ đích là gửi tín hiệu và giám sát kết quả bằng cơ chế khác.

Các lệnh trong khối trên là minh họa cú pháp; chỉ gọi trên container thử nghiệm do bạn kiểm soát và chọn **một cách dừng phù hợp**, không chạy lần lượt cả ba khi container đã dừng.

## 4. PID 1, shell form và vấn đề tín hiệu không đến ứng dụng

Một nguyên nhân phổ biến khiến Docker buộc phải SIGKILL là **PID 1 không chuyển tiếp SIGTERM**. Điều này thường xảy ra khi ứng dụng được khởi động thông qua shell wrapper không dùng `exec`.

### 4.1. Exec form được ưu tiên cho ứng dụng chính

~~~dockerfile
# Exec form: node là chương trình chính của container.
CMD ["node", "server.js"]
~~~

So với:

~~~dockerfile
# Shell form: thường chạy qua /bin/sh -c.
CMD node server.js
~~~

Ở shell form, shell có thể là PID 1 còn ứng dụng là tiến trình con. Nếu shell không chuyển tiếp tín hiệu, Node.js có thể không nhận SIGTERM. Một số shell hoặc tình huống có tối ưu thay thế tiến trình, nhưng không nên dựa vào hành vi này để bảo đảm dừng mềm.

Nếu cần entrypoint script để chuẩn bị cấu hình trước khi chạy ứng dụng, hãy kết thúc bằng `exec`:

~~~sh
#!/bin/sh
set -eu

# Các bước khởi tạo ngắn, cần thiết.
exec node /app/server.js
~~~

`exec` thay thế tiến trình shell bằng ứng dụng, giữ ứng dụng ở vị trí tiến trình chính và giúp nó nhận tín hiệu trực tiếp. Nếu cần chạy nhiều tiến trình con, người viết entrypoint còn phải xử lý chuyển tiếp tín hiệu và thu gom zombie process; có thể dùng `docker run --init` hoặc `init: true` của Compose khi phù hợp.

### 4.2. Tại sao `--init` hữu ích?

~~~bash
docker run -d --init --name my-api my-image:1
~~~

Tùy chọn `--init` đặt một init process nhỏ làm PID 1 để chuyển tiếp tín hiệu đến ứng dụng và thu gom tiến trình con kết thúc. Nó cải thiện một số vấn đề quản lý tiến trình, nhưng **không thay thế handler graceful shutdown** của chính ứng dụng. Nếu ứng dụng nhận SIGTERM mà vẫn không chịu thoát, init không thể tự hoàn tất giao dịch hoặc request thay ứng dụng.

Ngoài ra, container chạy một ứng dụng chính đơn giản thường không cần một process manager phức tạp; cách tốt nhất là chương trình chính có xử lý tín hiệu rõ ràng.

## 5. Ví dụ thực hành: Node.js HTTP server thoát mềm

Ta xây dựng một ứng dụng nhỏ có request chậm, minh họa việc SIGTERM yêu cầu ngừng nhận kết nối mới và **chờ request đang xử lý hoàn thành**. Ví dụ không cần thư viện ngoài và phù hợp để kiểm tra Docker Engine/Compose trên Linux, Windows qua Docker Desktop hoặc macOS.

Cấu trúc thư mục:

~~~text
signal-demo/
├── Dockerfile
└── server.js
~~~

`server.js`:

~~~javascript
const http = require('node:http');

let draining = false;

const server = http.createServer((req, res) => {
  if (req.url === '/readyz') {
    res.writeHead(draining ? 503 : 200, { 'content-type': 'text/plain' });
    res.end(draining ? 'draining\n' : 'ready\n');
    return;
  }

  if (req.url === '/slow') {
    console.log('Started /slow request');
    setTimeout(() => {
      res.writeHead(200, { 'content-type': 'text/plain' });
      res.end('slow request completed\n');
      console.log('Finished /slow request');
    }, 6000);
    return;
  }

  res.writeHead(200, { 'content-type': 'text/plain' });
  res.end('hello\n');
});

server.listen(3000, '0.0.0.0', () => {
  console.log('HTTP server is listening on :3000');
});

function shutdown(signalName) {
  if (draining) return; // Không chạy quá trình đóng nhiều lần.
  draining = true;
  console.log('Received ' + signalName + '; stop accepting new requests');

  // Node.js ngừng chấp nhận kết nối mới và chờ các request đang hoạt động.
  server.close((error) => {
    if (error) {
      console.error('Error while closing HTTP server:', error);
      process.exitCode = 1;
      return;
    }
    console.log('HTTP server closed cleanly');
    process.exitCode = 0;
  });
}

process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGINT', () => shutdown('SIGINT'));
~~~

Trong ví dụ, endpoint `/readyz` trả về HTTP 200 khi còn sẵn sàng; biến `draining` chuyển sang `true` lúc bắt đầu shutdown. `server.close` ngừng nhận **kết nối mới** và chờ request đang hoạt động hoàn thành, cho đến khi chương trình có thể kết thúc. Nếu ứng dụng có database, message broker, file hoặc tiến trình phụ, cần dừng nhận công việc và đóng các tài nguyên đó theo thứ tự phù hợp. Ví dụ này chỉ mô phỏng một HTTP server tối giản.

`Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine

WORKDIR /app
COPY server.js .
ENV NODE_ENV=production
USER node
EXPOSE 3000
STOPSIGNAL SIGTERM

CMD ["node", "server.js"]
~~~

Image Node chính thức có tài khoản `node`; `USER node` giúp ứng dụng chạy không phải root. File `server.js` được copy vào thư mục ứng dụng và chỉ cần quyền đọc. Nếu đổi base image hoặc yêu cầu ghi dữ liệu, cần xác minh người dùng, thư mục và quyền tương ứng.

Build image:

~~~bash
docker build -t signal-demo:1 .
~~~

BuildKit xử lý Dockerfile và tạo image; chưa có container nào đang chạy. Sau đó tạo container với thời gian chờ 20 giây. Trong các khối lệnh dưới đây, dấu `\` cuối dòng là ký hiệu nối dòng của Bash/zsh/WSL; với PowerShell, hãy gộp các dòng thành **một lệnh** hoặc dùng ký hiệu nối dòng phù hợp của PowerShell:

~~~bash
docker run -d \
  --name signal-demo \
  --stop-timeout 20 \
  -p 127.0.0.1:8085:3000 \
  signal-demo:1
docker ps --filter name=signal-demo
docker logs --tail 20 signal-demo
~~~

Trong trình duyệt trên máy host, mở `http://127.0.0.1:8085/readyz` để kiểm tra trạng thái. Nếu dùng Terminal với curl:

~~~bash
curl http://127.0.0.1:8085/readyz
~~~

Trên **Windows PowerShell 5.1**, `curl` có thể là alias của `Invoke-WebRequest`; nếu cần cú pháp curl thực, dùng `curl.exe`. Các cổng phía host và container độc lập: ví dụ này ánh xạ cổng `8085` của host vào cổng `3000` trong container, đồng thời giới hạn truy cập ở loopback.

### 5.1. Quan sát một lần dừng mềm thành công

Từ terminal host:

~~~bash
docker stop signal-demo
docker logs signal-demo
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' signal-demo
docker rm signal-demo
~~~

Nếu không có request chậm đang hoạt động, handler nhận SIGTERM và đóng HTTP server khá nhanh. Log dự kiến có các dòng tương tự `Received SIGTERM` và `HTTP server closed cleanly`. Trạng thái sẽ là `exited`; ví dụ này đặt mã thoát về `0` khi hoàn thành bình thường. Hãy xem mã thoát thực thay vì đoán chỉ từ kết quả của lệnh `docker stop`.

### 5.2. Quan sát SIGKILL khi quá thời gian chờ

Làm lại với container tên khác và grace period ngắn hơn request `/slow`:

~~~bash
docker run -d \
  --name signal-force \
  --stop-timeout 2 \
  -p 127.0.0.1:8085:3000 \
  signal-demo:1
~~~

Mở **terminal A**, gọi một request kéo dài khoảng sáu giây:

~~~bash
curl -N http://127.0.0.1:8085/slow
~~~

Ngay khi thấy log `Started /slow request` trong `docker logs`, từ **terminal B** (trước khi request kết thúc), gọi:

~~~bash
docker stop --time 2 signal-force
docker logs signal-force
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' signal-force
docker rm signal-force
~~~

Nếu request vẫn đang xử lý lúc SIGTERM đến, `server.close` phải chờ request đó. Sau khoảng hai giây, Docker gửi SIGKILL vì tiến trình chưa thoát; request có thể bị ngắt và log thường **không có** dòng `HTTP server closed cleanly`. Trong Linux, mã thoát **137** thường gắn với SIGKILL (128 + 9), nhưng mã 137 **không tự chứng minh** nguyên nhân là timeout của Docker: OOM kill hay thao tác kill khác cũng có thể tạo kết quả tương tự. Kiểm tra thêm trường `OOMKilled` và log liên quan.

Đây là thí nghiệm phụ thuộc thời điểm: nếu request đã kết thúc trước lúc gọi `stop`, lần dừng có thể thành công. Lặp lại trên container thử nghiệm nếu cần; không dùng grace period hai giây cho workload production chỉ để tái tạo lỗi. Với PowerShell dùng `curl.exe -N` nếu cần.

### 5.3. Dừng mềm request chậm với thời hạn đủ dài

Nếu bắt đầu request `/slow`, rồi gọi `docker stop --time 15` khi request vẫn đang xử lý, tiến trình có thể chờ request hoàn thành và thoát sạch trước mốc 15 giây. Điều này cho thấy chọn grace period cần xét **thời gian xử lý in-flight thực tế**, không chỉ thời gian khởi động ứng dụng.

Ngoài deadline của Docker, ứng dụng cũng nên có giới hạn nội bộ cho request, kết nối database, công việc nền và shutdown. Nếu không có timeout, một request treo có thể giữ tiến trình mãi cho đến lúc bị SIGKILL.

## 6. Thiết kế graceful shutdown cho ứng dụng thực tế

Khi nhận SIGTERM, một dịch vụ thường cần làm nhiều việc hơn là gọi `process.exit(0)`:

1. **Chuyển sang trạng thái draining:** ngừng thông báo sẵn sàng nhận request hoặc công việc mới. Trong hệ thống có load balancer/orchestrator, cần tính thời gian cập nhật readiness và thời gian chuyển hướng traffic.
2. **Ngừng nhận công việc mới:** đóng listener HTTP, dừng poll hàng đợi, ngừng lấy job mới từ scheduler; tránh tạo thêm request/job sau khi bắt đầu shutdown.
3. **Hoàn thành hoặc bàn giao công việc đang chạy:** chờ các request có thể kết thúc, commit giao dịch cần thiết, xác nhận thông điệp **sau khi** xử lý thành công; với việc quá dài cần có cơ chế retry/idempotency.
4. **Đóng tài nguyên:** flush dữ liệu cần thiết, hoàn tất log/metric nếu có thời gian, đóng kết nối database, queue, socket và dọn tiến trình con.
5. **Thoát có mã phù hợp:** quá trình hoàn tất bình thường có thể trả 0; lỗi shutdown nội bộ cần được ghi nhận và trả mã thất bại phù hợp.

~~~mermaid
flowchart TD
    A["Nhận SIGTERM"] --> B["Đặt trạng thái draining"]
    B --> C["Ngừng nhận request/job mới"]
    C --> D{"Còn công việc đang chạy?"}
    D -->|Có| E["Chờ có timeout, hoàn thành/bàn giao"]
    E --> D
    D -->|Không| F["Đóng DB, queue, socket"]
    F --> G["Tiến trình tự thoát"]
    E -.->|"Grace period của Docker hết"| H["SIGKILL: bị buộc dừng"]
~~~

### 6.1. Lập ngân sách thời gian dừng

Ví dụ dịch vụ có ngân sách dừng **30 giây**, một cách phân chia giả định:

| Công đoạn | Dự trù tối đa | Ghi chú |
| --- | ---: | --- |
| Chuyển readiness, ngừng lấy công việc mới | 3 giây | Phụ thuộc hệ thống phân phối lưu lượng |
| Hoàn tất/bàn giao request và job | 20 giây | Giới hạn theo SLA và thiết kế retry |
| Đóng kết nối, flush log/metric | 4 giây | Không chờ vô hạn vào dịch vụ ngoại vi |
| Dự phòng | 3 giây | Tránh tiến trình bị kill sát deadline |
| **Tổng** | **30 giây** | Phải khớp hoặc nhỏ hơn grace period hiệu dụng |

Các con số chỉ để minh họa phương pháp thiết kế. Nếu một tác vụ có thể mất vài phút, tăng grace period đến vài phút chưa chắc là lựa chọn tốt: hãy cân nhắc checkpoint, idempotent processing, trả lại message chưa xử lý, phân nhỏ job và cơ chế phục hồi khi tiến trình bị ngắt.

### 6.2. Không đảm bảo cleanup trước SIGKILL

SIGKILL không chạy handler, `finally` hay lệnh cleanup của ứng dụng. Mất điện, kernel OOM kill, host reboot hoặc crash cũng có thể khiến shutdown mềm không xảy ra. Vì vậy:

- Giao dịch dữ liệu cần tính nguyên tử hoặc có cơ chế khôi phục.
- Job cần có trạng thái và khả năng chạy lại an toàn.
- Message queue cần chiến lược ack/retry phù hợp; không xác nhận hoàn tất trước khi công việc thật sự xong.
- File hoặc volume cần cơ chế đồng bộ dữ liệu và backup; `docker stop` không thay thế backup.

Mục tiêu của graceful shutdown là **giảm xác suất mất công việc và giảm gián đoạn**, không thể bảo đảm mọi tình huống dừng đều an toàn tuyệt đối.

## 7. Docker Compose: cấu hình tín hiệu và thời gian dừng

Compose biểu diễn phần lớn cấu hình runtime trong một YAML file. Ví dụ `compose.yaml` cho image đã build:

~~~yaml
services:
  api:
    image: signal-demo:1
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 20s
    ports:
      - "127.0.0.1:8085:3000"
~~~

Chạy:

~~~bash
docker compose up -d
docker compose ps
docker compose stop
docker compose logs --tail 50 api
docker compose down
~~~

Trong cấu hình:

- `stop_signal: SIGTERM` yêu cầu gửi SIGTERM khi dừng service. Nếu không khai báo, Docker thường dùng signal từ image hoặc mặc định.
- `stop_grace_period: 20s` cấp thời gian chờ tối đa trước khi buộc kết thúc; giá trị có thể được ghi đè trong một số lệnh CLI và cơ chế điều phối.
- `init: true` dùng init nhỏ để chuyển tiếp tín hiệu và thu gom tiến trình con; ứng dụng vẫn phải biết dừng mềm.
- `ports` chỉ phục vụ kết nối, không quyết định tín hiệu hoặc grace period.

`docker compose stop` dừng nhưng giữ container đã tạo, có thể quan sát lại bằng `docker compose ps -a` hoặc khởi động bằng `docker compose start`. `docker compose down` dừng và xóa container/network do project tạo; khi cần điều tra exit code, lấy thông tin bằng `docker inspect` hoặc log **trước** bước xóa.

Nếu muốn điều chỉnh thời gian chờ cho riêng lệnh dừng, Compose cung cấp tùy chọn `--timeout` (hoặc `-t`) trên lệnh `docker compose stop`. Nên thống nhất cấu hình ở `stop_grace_period` để các máy phát triển, CI và môi trường triển khai có cùng kỳ vọng.

**Compose không phải hệ thống điều phối đa node.** Trong môi trường có Kubernetes, Swarm hoặc nền tảng triển khai khác, chuỗi ngừng nhận traffic, tín hiệu và termination grace period có những thiết lập riêng. Phải kiểm tra thời hạn tổng thể của nền tảng, vì một giá trị dài trong image hoặc Compose không thể vượt qua deadline mà hệ thống điều phối khác áp đặt.

## 8. Những trường hợp dễ nhầm lẫn

### 8.1. `docker stop` không giống `docker pause`

`docker pause` tạm dừng tiến trình trong container bằng cơ chế đóng băng thích hợp, không phát tín hiệu graceful shutdown thông thường. Container có thể được `docker unpause` để chạy tiếp; ứng dụng không có cơ hội thực hiện quy trình dừng mềm chỉ vì bị pause. `docker stop` yêu cầu tiến trình kết thúc, vì vậy lifecycle khác.

### 8.2. `docker restart` cũng cần thời gian dừng

Restart bao gồm giai đoạn dừng rồi bắt đầu lại container. Nếu ứng dụng không xử lý SIGTERM đúng, thao tác restart có thể chờ đến timeout rồi buộc kill, sau đó mới khởi động lại. Khi nâng cấp hoặc rollback, hành vi này ảnh hưởng tới khoảng gián đoạn dịch vụ.

### 8.3. `Ctrl+C`, `docker attach` và `docker logs -f`

- Trong phiên tương tác/attach, `Ctrl+C` có thể gửi SIGINT đến chương trình, tùy TTY và cách Docker CLI chuyển tiếp tín hiệu.
- Khi theo dõi bằng `docker logs -f`, `Ctrl+C` thường chỉ dừng công cụ theo dõi log; container vẫn chạy.
- Gửi `docker stop` từ terminal khác là yêu cầu dừng chủ động qua Docker Engine, không phụ thuộc phiên đang attach.

Chỉ dựa vào việc terminal đóng không đủ để kết luận ứng dụng đã hoàn tất shutdown. Hãy quan sát trạng thái container và log.

### 8.4. Restart policy không giải quyết graceful shutdown

`--restart unless-stopped` hoặc cấu hình restart trong Compose giúp container được khởi động lại theo chính sách nếu có điều kiện phù hợp. Nó **không** làm handler SIGTERM đúng hơn, không hoàn thành giao dịch thay ứng dụng và không đảm bảo thoát sạch khi timeout. Cần thiết kế cả xử lý tín hiệu và chính sách restart.

## 9. Chẩn đoán container bị buộc dừng

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Dừng mất đúng khoảng timeout rồi container không còn trong `docker ps` | PID 1 có thể không thoát sau stop signal; container đã chuyển `Exited` | Kiểm tra `docker ps -a`, handler, entrypoint, shell form và tiến trình con |
| Log không có dòng `Received SIGTERM` | Tín hiệu không đến ứng dụng, handler chưa được đăng ký hoặc process chết trước đó | Xem `CMD`/`ENTRYPOINT`, `STOPSIGNAL`, cấu hình runtime và log |
| Có `Received SIGTERM` nhưng không có `closed cleanly` | Công việc hoặc kết nối đang chạy chưa kết thúc | Xác định request dài, queue consumer, DB, timeout nội bộ; tăng ngân sách hợp lý |
| Exit code là `137` | Thường do SIGKILL, có thể bởi timeout hoặc OOM | Kiểm tra `OOMKilled`, metric, log host và hoạt động dừng |
| Exit code là `143` | Thường do tiến trình thoát vì SIGTERM theo quy ước 128 + 15 | Đọc handler và log; mã thoát còn phụ thuộc cách ứng dụng kết thúc |
| `docker stop` trả về thành công nhưng application exit code khác 0 | Lệnh Docker đã dừng được container, tiến trình có thể vẫn kết thúc lỗi | Dùng `docker inspect` xem `ExitCode` và log |
| Container liên tục restart dù đã xử lý SIGTERM | Crash, lỗi cấu hình hoặc restart policy | Xem mã thoát thực, log và chính sách restart |
| Chạy local ổn nhưng production bị SIGKILL | Grace period của môi trường triển khai khác hoặc tải thực tế lớn hơn | So sánh timeout trong Engine/Compose/orchestrator, thời gian xử lý request và health check |
| Dữ liệu bị mất sau khi stop | Ghi dữ liệu chưa an toàn, nằm trong lớp ghi container hoặc thiếu flush | Kiểm tra transaction, durable storage, volume và backup/restore |

Các lệnh quan sát:

~~~bash
docker ps -a
docker logs --timestamps --tail 100 signal-demo
docker inspect --format '{{.State.Status}}' signal-demo
docker inspect --format '{{.State.ExitCode}}' signal-demo
docker inspect --format '{{.State.OOMKilled}}' signal-demo
docker image inspect --format '{{.Config.StopSignal}}' signal-demo:1
docker stats
~~~

Những lệnh có `signal-demo` chỉ hoạt động nếu container hoặc image tương ứng **còn tồn tại**. Container chạy với `--rm` bị xóa ngay sau khi thoát; với Compose, `down` có thể xóa container cần điều tra. Khi làm bài thực hành, hãy giữ container đến lúc đọc xong `inspect` và log, sau đó mới `rm`.

Nếu Docker Engine và hệ thống điều phối có log sự kiện, kết hợp thời điểm gửi SIGTERM, thời điểm ngừng readiness, lượng request đang chạy, thời điểm container exit và chỉ số memory. Tránh kết luận mọi exit code 137 đều do grace period; OOM có thể phát sinh vì memory limit, mức sử dụng RAM hoặc sự cố khác.

## 10. Bài thực hành và tiêu chí hoàn thành

### Bài A: Xem stop signal và timeout

1. Tạo `server.js` và `Dockerfile` như phần 5, build image `signal-demo:1`.
2. Chạy container `signal-demo` với `--stop-timeout 20`, rồi kiểm tra endpoint `/readyz`.
3. Gọi `docker stop`, đọc log và exit code. Giải thích vì sao tiến trình thoát trước hạn và không cần SIGKILL.
4. Sửa Dockerfile sang **shell form** chỉ trong nhánh thử nghiệm, quan sát PID 1 và kết quả nhận SIGTERM. Sau đó đưa về exec form.

### Bài B: Tạo tình huống quá hạn

1. Chạy `signal-force` với `--stop-timeout 2`.
2. Bắt đầu `/slow` ở một terminal, gọi `docker stop --time 2` từ terminal khác khi request đang chạy.
3. Đọc log, mã thoát và `OOMKilled`; phân biệt SIGKILL do quá hạn với OOM kill.
4. Chạy lại với grace period dài hơn request, so sánh khả năng hoàn thành xử lý.

### Bài C: Dừng bằng Compose

1. Tạo `compose.yaml` chứa `stop_signal: SIGTERM` và `stop_grace_period: 20s`.
2. Chạy `docker compose up -d` rồi `docker compose stop`. Xem log của service.
3. Thay đổi ngân sách giả định của ứng dụng: nếu một request dài 25 giây, nêu những điều cần sửa ở HTTP timeout, grace period, load balancer và thiết kế retry.
4. Giải thích vai trò của `init: true` và lý do nó không thay thế xử lý SIGTERM trong ứng dụng.

**Tiêu chí đạt:** bạn mô tả được thứ tự `stop signal → grace period → SIGKILL`, hiểu PID 1 và shell form, cấu hình thời gian chờ bằng CLI hoặc Compose, thử được một shutdown sạch và một shutdown bị ép, đồng thời biết dùng log/exit code/`OOMKilled` để phân tích nguyên nhân. Những kỹ năng này giúp vận hành Docker an toàn hơn khi dừng, khởi động lại, cập nhật image và triển khai dịch vụ.

### Tài liệu tham khảo

- [Docker CLI: docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/)
- [Docker CLI: docker container kill](https://docs.docker.com/reference/cli/docker/container/kill/)
- [Docker CLI: docker container run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Dockerfile reference: STOPSIGNAL, CMD và ENTRYPOINT](https://docs.docker.com/reference/dockerfile/)
- [Docker Compose file: stop_signal và stop_grace_period](https://docs.docker.com/reference/compose-file/services/)
- [Docker: Multi-service container và init process](https://docs.docker.com/engine/containers/multi-service_container/)
- [Node.js HTTP server.close](https://nodejs.org/api/http.html#serverclosecallback)
