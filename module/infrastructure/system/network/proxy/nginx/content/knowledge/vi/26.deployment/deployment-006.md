# Reload an toàn, kết nối đang hoạt động và thời hạn dừng worker

## 1. Vì sao reload cần giữ kết nối đang hoạt động?

Nginx thường phục vụ nhiều request đồng thời trên một nhóm worker process. Khi thay đổi cấu hình, người vận hành cần đưa cấu hình mới vào hiệu lực mà không làm gián đoạn các request đang xử lý, upload/download, WebSocket hoặc gRPC stream.

Nginx hỗ trợ **graceful reload**: master process đọc cấu hình mới, kiểm tra cấu hình, khởi chạy worker mới và yêu cầu worker cũ ngừng nhận kết nối mới. Worker cũ tiếp tục xử lý các kết nối hiện tại rồi thoát khi hoàn tất. Trong thời gian chuyển tiếp, worker mới phục vụ kết nối mới trong khi worker cũ drain các kết nối còn lại.

Điều này giúp reload cấu hình mà không cần dừng toàn bộ dịch vụ. Tuy nhiên, graceful không có nghĩa mọi kết nối sẽ sống mãi hoặc không bao giờ bị đóng. Nếu có kết nối kéo dài vô hạn, worker cũ có thể tồn tại rất lâu; nếu đặt thời hạn dừng, Nginx có thể đóng kết nối còn mở khi hết thời gian đó.

Các khái niệm cần phân biệt:

- **Reload:** áp dụng cấu hình mới trong khi master vẫn chạy và các worker cũ hoàn tất công việc đang làm.
- **Graceful shutdown:** ngừng nhận công việc mới và chờ công việc hiện tại kết thúc trước khi process thoát.
- **Worker shutdown timeout:** giới hạn thời gian chờ worker cũ thoát; hết hạn thì Nginx cố đóng các kết nối còn mở.
- **Restart/stop:** dừng instance rồi khởi động lại hoặc kết thúc service; cách gửi signal và thời gian chờ quyết định mức gián đoạn.
- **Binary upgrade:** thay executable Nginx; có quy trình signal riêng, không đồng nghĩa với reload cấu hình.

```mermaid
sequenceDiagram
    participant O as Operator
    participant M as Nginx master
    participant W1 as Worker cũ
    participant W2 as Worker mới
    participant C as Client
    O->>M: HUP / nginx -s reload
    M->>M: Đọc và kiểm tra cấu hình mới
    alt Cấu hình hợp lệ
        M->>W2: Khởi chạy worker mới
        M->>W1: Yêu cầu graceful shutdown
        C->>W2: Kết nối/request mới
        W2-->>C: Phục vụ request mới
        W1-->>C: Hoàn tất kết nối đang xử lý
        W1->>M: Worker cũ thoát
    else Cấu hình không hợp lệ
        M->>M: Giữ cấu hình và worker hiện tại
    end
```

Bài thuộc chương **Triển khai** của module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

**Mục tiêu học tập:**

- Mô tả vai trò của master process và worker process trong graceful reload.
- Thực hiện reload an toàn bằng `nginx -t` và `nginx -s reload` hoặc systemd.
- Giải thích cách worker cũ ngừng nhận kết nối mới nhưng tiếp tục phục vụ kết nối hiện tại.
- Cấu hình và lựa chọn `worker_shutdown_timeout` dựa trên thời gian drain thực tế.
- Phân biệt timeout của worker với timeout của client, upstream và keepalive.
- Xử lý kết nối dài như WebSocket, gRPC, HTTP/2 và streaming.
- Xác minh worker cũ đã thoát, phát hiện reload lỗi và lập kế hoạch rollback.

## 2. Mô hình master và worker process

Trong mô hình process thông thường, Nginx có một master process và một hoặc nhiều worker process:

- **Master process** đọc cấu hình, mở listener/log file, quản lý worker và xử lý signal điều khiển.
- **Worker process** nhận kết nối, xử lý request và thực hiện proxy tới upstream.
- Có thể cấu hình số worker bằng `worker_processes`; giá trị `auto` để Nginx chọn dựa trên số CPU khả dụng.

Ví dụ:

```nginx
worker_processes auto;
worker_shutdown_timeout 60s;

events {
    worker_connections 4096;
}
```

`worker_shutdown_timeout` đặt trong main context, cùng cấp với `worker_processes`, không đặt bên trong `events`, `http` hoặc `server`.

`worker_connections` là giới hạn số kết nối đồng thời mà mỗi worker có thể mở, không phải số request/giây. Một kết nối client và một kết nối upstream đều tiêu tốn connection slot; kết nối keepalive, WebSocket và các phiên proxy kéo dài cũng sử dụng tài nguyên worker.

Master thường chạy với quyền cần thiết để bind cổng đặc quyền và mở file; worker chạy với user/group được cấu hình qua `user`. Worker cũ và worker mới có thể cùng tồn tại trong thời gian graceful reload. Vì vậy, trong một khoảng ngắn, tổng số process và connection có thể cao hơn trạng thái ổn định.

### Vì sao master không bị thay thế khi reload cấu hình?

Reload cấu hình không cần dừng master. Master giữ PID và tiếp tục quản lý worker; nó tạo thế hệ worker mới dựa trên cấu hình mới rồi thu hồi worker cũ sau khi các kết nối hoàn tất. Đây là lý do reload thường ít gián đoạn hơn restart toàn bộ service.

Nếu cấu hình mới không hợp lệ hoặc Nginx không thể áp dụng, master giữ cấu hình đang chạy và tiếp tục dùng worker hiện tại. Vì vậy, `nginx -t` trước reload là bước xác minh quan trọng, nhưng vẫn cần kiểm tra log sau reload để phát hiện lỗi lúc mở socket, certificate hoặc resource.

## 3. Quy trình graceful reload

Trên Linux, lệnh điều khiển thường dùng:

```bash
sudo nginx -t
sudo nginx -T
sudo nginx -s reload
```

- `nginx -t` kiểm tra cú pháp và khả năng mở các file cấu hình cần thiết.
- `nginx -T` in toàn bộ cấu hình đã nạp cùng các file include để rà soát server block, upstream và directive.
- `nginx -s reload` gửi HUP tới master process theo PID file mà Nginx đang sử dụng.

Với systemd:

```bash
sudo nginx -t
sudo systemctl reload nginx
sudo systemctl status nginx
```

`systemctl reload nginx` phụ thuộc vào unit file của hệ điều hành. Phần lớn package Nginx cấu hình lệnh reload để gửi HUP tới master, nhưng hãy xác minh service unit của môi trường thay vì mặc định cho rằng mọi unit đều giống nhau.

### Điều gì xảy ra khi nhận HUP?

1. Master nhận signal HUP.
2. Master đọc cấu hình mới và thử mở log/listener cần thiết.
3. Nếu cấu hình hợp lệ, master khởi chạy worker mới.
4. Worker cũ được yêu cầu graceful shutdown.
5. Worker mới nhận kết nối mới.
6. Worker cũ tiếp tục xử lý kết nối đang hoạt động; khi không còn việc cần giữ, worker thoát.
7. Nếu cấu hình mới không áp dụng được, master ghi lỗi và tiếp tục dùng cấu hình cũ.

Một reload thành công không có nghĩa tất cả worker cũ đã thoát ngay. Cần quan sát process và log trong một khoảng thời gian đủ dài để xác nhận drain hoàn tất.

### Nếu cấu hình mới lỗi thì sao?

Nginx có thể từ chối áp dụng cấu hình mới và tiếp tục phục vụ bằng cấu hình cũ. Ví dụ thường gặp là lỗi cú pháp, certificate/key không mở được, port mới đã bị process khác chiếm hoặc file include không tồn tại.

Sau một lần reload thất bại:

- Xem error log và journal.
- Kiểm tra cấu hình đang chạy và file vừa thay đổi.
- Sửa lỗi, chạy lại `nginx -t`.
- Chỉ reload lại khi test thành công.
- Xác minh worker mới đã được tạo và request đi theo cấu hình mong muốn.

Không xóa worker cũ bằng tay chỉ vì thấy chúng còn tồn tại sau reload; chúng có thể vẫn đang phục vụ kết nối hợp lệ.

## 4. Vòng đời worker cũ trong graceful shutdown

Khi master yêu cầu worker cũ dừng:

- Worker ngừng nhận kết nối mới trên listener.
- Các request/kết nối đang xử lý được tiếp tục phục vụ.
- Khi công việc hoàn tất, worker đóng tài nguyên và thoát.
- Worker mới đã sẵn sàng nhận kết nối mới trong cùng instance.

Có thể hình dung trạng thái process:

| Trạng thái | Worker cũ | Worker mới |
| --- | --- | --- |
| Trước reload | Nhận và xử lý kết nối | Chưa tồn tại |
| Ngay sau reload | Graceful shutdown, drain kết nối cũ | Khởi động và nhận kết nối mới |
| Trong thời gian drain | Tiếp tục phục vụ request/connection hiện tại | Phục vụ traffic mới |
| Sau khi drain xong | Thoát | Tiếp tục hoạt động |

Worker cũ không chuyển socket đang mở sang worker mới. Kết nối đã được worker cũ nhận vẫn gắn với worker đó cho tới khi kết thúc hoặc bị đóng. Vì vậy, một kết nối dài có thể giữ worker cũ sống lâu hơn thời gian xử lý request HTTP thông thường.

### Keepalive và request đang hoạt động

HTTP keepalive tái sử dụng kết nối TCP cho nhiều request tuần tự. Trong quá trình graceful shutdown, worker cũ cần kết thúc các kết nối đang xử lý và có thể đóng các kết nối idle để hoàn tất shutdown. Client có thể mở kết nối mới tới worker mới và tiếp tục request theo cơ chế reconnect/retry của client.

`keepalive_timeout` điều khiển thời gian chờ trên kết nối keepalive idle. Nó không phải thời hạn tổng để worker cũ thoát và không giới hạn thời gian của một request đang chạy.

## 5. worker_shutdown_timeout: giới hạn thời gian drain

Directive:

```nginx
worker_shutdown_timeout 60s;
```

Cấu hình trong main context. Nó đặt thời hạn graceful shutdown cho worker process. Khi thời gian hết, Nginx cố đóng các kết nối đang mở để thúc đẩy worker thoát.

- Nếu không cấu hình timeout, worker có thể tiếp tục chờ cho tới khi các kết nối liên quan kết thúc.
- Nếu đặt timeout ngắn, worker thoát nhanh hơn nhưng request hoặc session kéo dài có thể bị ngắt.
- Nếu đặt timeout dài, cơ hội hoàn tất request tăng lên nhưng worker cũ có thể tồn tại lâu, giữ connection và memory.
- Directive này giới hạn thời gian shutdown của worker, không phải giới hạn thời gian xử lý của mọi request trong trạng thái bình thường.

`worker_shutdown_timeout` được hỗ trợ từ Nginx 1.11.11. Kiểm tra version/package đang triển khai trước khi thêm directive. Nếu binary quá cũ, `nginx -t` có thể báo unknown directive.

### Chọn timeout như thế nào?

Không có một giá trị phù hợp cho mọi hệ thống. Cần xét:

- Thời gian p99 của request HTTP dài nhất cần hoàn tất.
- Thời gian upload/download lớn.
- Thời gian drain của WebSocket/gRPC/SSE.
- Chính sách retry/reconnect của client.
- Thời gian termination grace period của systemd/container orchestrator.
- Mức chấp nhận được về số kết nối bị đóng khi deploy.

Ví dụ:

```nginx
worker_shutdown_timeout 2m;
```

Giá trị `2m` có nghĩa worker cũ được tối đa khoảng hai phút để graceful shutdown; nó không đảm bảo mọi request kéo dài hơn hai phút hoàn tất. Hết thời hạn, các kết nối còn lại có thể bị đóng.

### Không nhầm với các timeout khác

| Directive | Tác dụng | Có thay thế worker_shutdown_timeout không? |
| --- | --- | --- |
| `worker_shutdown_timeout` | Giới hạn thời gian graceful shutdown của worker | — |
| `keepalive_timeout` | Thời gian chờ trên kết nối HTTP keepalive idle | Không |
| `client_body_timeout` | Khoảng chờ giữa các lần đọc body từ client | Không |
| `send_timeout` | Khoảng chờ giữa các lần ghi response tới client | Không |
| `proxy_connect_timeout` | Thời gian thiết lập kết nối tới upstream | Không |
| `proxy_send_timeout` | Khoảng chờ giữa các lần ghi request tới upstream | Không |
| `proxy_read_timeout` | Khoảng chờ giữa các lần đọc response từ upstream | Không |
| `grpc_read_timeout` | Khoảng chờ giữa các lần đọc response từ gRPC upstream | Không |

Các timeout đọc/ghi thường đo khoảng thời gian giữa hai thao tác I/O liên tiếp, không nhất thiết là tổng thời gian tối đa của toàn bộ request. Ví dụ `proxy_read_timeout 60s` không có nghĩa response phải hoàn tất trong 60 giây nếu upstream vẫn gửi dữ liệu đều đặn.

## 6. Kết nối dài: WebSocket, gRPC, SSE và HTTP/2

Kết nối dài làm graceful shutdown phức tạp hơn vì chúng có thể tồn tại lâu sau khi reload.

### WebSocket

WebSocket thường giữ một TCP connection mở sau HTTP Upgrade. Worker cũ đang giữ connection tiếp tục quản lý nó; worker mới không thể nhận lại socket đó.

Ví dụ proxy WebSocket:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream websocket_backend {
    server 10.0.1.11:8080;
    server 10.0.1.12:8080;
}

server {
    location /ws/ {
        proxy_pass http://websocket_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 75s;
    }
}
```

`proxy_read_timeout` là khoảng thời gian tối đa giữa hai lần đọc dữ liệu từ upstream trong cấu hình proxy; nếu upstream không gửi dữ liệu trong khoảng đó, kết nối có thể bị đóng. WebSocket server thường gửi ping frame định kỳ để giữ kết nối sống qua các timeout ở giữa.

Trong thời gian reload, WebSocket cũ có thể tiếp tục chạy cho tới khi client/server đóng, hoặc tới khi `worker_shutdown_timeout` hết hạn. Ứng dụng nên hỗ trợ reconnect, resume session hoặc tái đồng bộ trạng thái sau khi kết nối bị đóng.

### gRPC và streaming HTTP/2

gRPC unary request thường kết thúc nhanh; gRPC streaming có thể giữ connection/stream lâu. HTTP/2 multiplex nhiều stream trên một connection TCP. Khi worker cũ đang giữ connection HTTP/2, các stream hiện tại có thể kéo dài thời gian drain.

Không nên đặt `worker_shutdown_timeout` ngắn hơn thời gian tối đa mà hệ thống chấp nhận cho stream nếu không có cơ chế reconnect/resume. Với gRPC, client nên có retry policy phù hợp, deadline rõ ràng và logic khôi phục stream khi bị ngắt.

### Server-Sent Events và download/upload dài

SSE thường giữ response mở trong thời gian dài. Download lớn và upload chậm cũng có thể giữ worker cũ bận. Đánh giá thời lượng thực tế theo p95/p99 và chính sách sản phẩm; nếu không thể chờ vô hạn, đặt giới hạn ở tầng ứng dụng và thiết kế client xử lý reconnect hoặc tiếp tục tải.

### Drain theo lớp

Nếu Nginx đứng sau một load balancer khác, có thể phối hợp drain instance ở load balancer trước khi dừng hẳn Nginx. Nhưng reload cấu hình Nginx thường không yêu cầu rút instance khỏi pool vì master và listener vẫn tiếp tục phục vụ traffic qua worker mới. Chỉ drain ở lớp ngoài khi cần stop/restart instance, thay binary, thay địa chỉ hoặc thực hiện bảo trì có nguy cơ làm mất kết nối.

## 7. Signals: reload, graceful stop và fast stop

Các signal điều khiển Nginx có mục đích khác nhau:

| Signal | Tác dụng |
| --- | --- |
| `HUP` | Master đọc lại cấu hình và khởi động worker mới; worker cũ graceful shutdown |
| `QUIT` | Master/worker thực hiện graceful shutdown |
| `TERM` hoặc `INT` | Fast shutdown; dừng nhanh các process |
| `USR1` | Mở lại log file (reopen logs), thường dùng sau log rotation |
| `USR2` | Bắt đầu quy trình nâng cấp binary trực tiếp |
| `WINCH` | Master yêu cầu worker graceful shutdown; thường là một bước trong binary upgrade |

Các lệnh thường dùng:

```bash
sudo nginx -s reload
sudo nginx -s quit
```

`nginx -s reload` gửi HUP; `nginx -s quit` gửi QUIT tới master theo PID file. Không dùng `kill -9` hoặc TERM như cách reload thông thường. TERM/INT có thể cắt ngắn thời gian hoàn tất request và tạo lỗi cho client.

`USR2` là quy trình nâng cấp executable có quản lý master cũ/mới và PID file `.oldbin`; không thực hiện như một phần của reload cấu hình thông thường. Khi nâng binary, đọc quy trình upgrade tương ứng với phiên bản Nginx đang dùng.

## 8. Reload an toàn với systemd

Một quy trình triển khai cấu hình trên máy Linux có systemd:

### Bước 1 — chuẩn bị thay đổi

- Lưu bản cấu hình hiện tại hoặc quản lý cấu hình bằng version control.
- Chỉ thay file cần thiết.
- Kiểm tra đường dẫn certificate, key, include, upstream và quyền đọc file.
- Xác định thay đổi có ảnh hưởng listener/cổng hay không.

### Bước 2 — kiểm tra cấu hình

```bash
sudo nginx -t
sudo nginx -T
```

Đọc output của `nginx -t`; không reload nếu test thất bại. Dùng `nginx -T` để rà nội dung thực tế sau khi include, tránh bỏ sót file cấu hình con.

### Bước 3 — reload

```bash
sudo systemctl reload nginx
```

Kiểm tra exit status của lệnh. Nếu systemd báo reload không thành công, xem journal và error log.

### Bước 4 — xác minh worker mới

```bash
sudo systemctl status nginx
ps -eo pid,ppid,stat,etime,cmd | grep '[n]ginx'
sudo journalctl -u nginx --since '-5 min' --no-pager
```

Thông thường master PID giữ nguyên, worker PID mới xuất hiện và worker cũ có trạng thái graceful shutdown trong lúc drain. Khi worker cũ thoát, chỉ còn worker thuộc thế hệ mới. Output cụ thể phụ thuộc nền tảng và cách đóng gói Nginx.

### Bước 5 — kiểm tra request thực tế

```bash
curl -sS -D - http://127.0.0.1/healthz -o /dev/null
curl -sS -D - https://app.example.test/ -o /dev/null
```

Kiểm tra response code, error rate, upstream status và log. Nếu có canary/health endpoint, xác minh cả virtual host và backend chịu ảnh hưởng bởi thay đổi.

### Bước 6 — rollback khi cần

Nếu cấu hình mới tạo lỗi ứng dụng hoặc upstream:

1. Khôi phục file cấu hình phiên bản trước từ source of truth.
2. Chạy `nginx -t`.
3. Gửi reload lần nữa để tạo worker theo cấu hình đã khôi phục.
4. Xác minh request, certificate, upstream và log.
5. Ghi lại nguyên nhân và thay đổi gây lỗi.

Nếu lần reload trước bị từ chối, cấu hình cũ thường vẫn đang chạy; tuy nhiên, cần xác nhận bằng log và kiểm thử thực tế trước khi kết luận.

## 9. Theo dõi worker cũ và kết nối còn mở

Có thể dùng process list để quan sát master và worker:

```bash
ps -o pid,ppid,stat,etime,cmd -C nginx
```

- Master process thường có command `nginx: master process`.
- Worker mới thường có command `nginx: worker process`.
- Worker cũ trong graceful shutdown có thể hiển thị trạng thái như `worker process is shutting down` tùy bản build/log/process title.
- Khi drain xong, PID worker cũ biến mất.

Xem error log:

```text
signal 1 (SIGHUP) received, reconfiguring
start worker processes
start worker process 12345
gracefully shutting down
worker process 12345 exited
```

Đây là các thông điệp minh họa; nội dung và mức log phụ thuộc version/build. Dùng timestamp và PID để liên hệ sự kiện reload với worker tương ứng.

### stub_status

Endpoint `stub_status` cho biết số connection và request tổng quan:

`ngx_http_stub_status_module` không được build mặc định trong mọi binary. Kiểm tra `nginx -V 2>&1` và cờ `--with-http_stub_status_module`; nếu module không có, directive `stub_status` sẽ không được nhận diện.

```nginx
server {
    listen 127.0.0.1:8088;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
```

Các số liệu Active/Reading/Writing/Waiting hữu ích để xem tải tổng thể, nhưng `stub_status` không cho biết chính xác connection nào thuộc worker cũ hay thời gian drain còn lại. Cần kết hợp process list, error log và metric ở load balancer/application.

Không mở endpoint status công khai; giới hạn bằng loopback hoặc mạng quản trị và ACL phù hợp.

### Connection socket và worker

Có thể dùng `ss` để xem socket đang hoạt động:

```bash
sudo ss -tanp
```

Lọc theo cổng listener hoặc backend để điều tra. Tuy nhiên, socket có thể hiển thị process owner khác nhau tùy hệ điều hành, quyền và cơ chế chia sẻ listener; đừng suy ra toàn bộ trạng thái request chỉ từ một lệnh `ss`.

## 10. Reload trong Docker và Kubernetes

### Docker

Trong container, Nginx master thường là PID 1. Có thể gửi HUP tới master để reload:

```bash
docker kill --signal=HUP nginx-container
```

Tên container chỉ là ví dụ. Xác minh PID 1 thực sự là Nginx master hoặc entrypoint chuyển tiếp signal đúng cách. Nếu entrypoint là shell không `exec` Nginx, signal có thể không tới master như mong đợi.

`docker stop` mặc định gửi SIGTERM trước, sau đó chờ grace period rồi mới gửi SIGKILL nếu container chưa dừng. SIGTERM có semantics fast shutdown trong Nginx. Nếu cần graceful stop, cấu hình stop signal là SIGQUIT hoặc dùng lifecycle hook gửi `nginx -s quit`, đồng thời đặt stop timeout đủ dài để Nginx drain. Thử nghiệm trên image/runtime thực tế vì entrypoint và stop signal có thể khác nhau.

### Kubernetes

Khi Pod bị terminate, kubelet chạy lifecycle hook (nếu có), gửi signal dừng tới process trong container và chờ `terminationGracePeriodSeconds`; hết thời hạn, container có thể bị SIGKILL.

Một quy trình an toàn cần phối hợp:

- Readiness probe chuyển Pod khỏi endpoint nhận traffic mới trước khi dừng process.
- `preStop` hook có thể chờ quá trình loại Pod khỏi EndpointSlice/load balancer hoặc gửi QUIT tới Nginx nếu cần graceful stop.
- `terminationGracePeriodSeconds` phải đủ cho thời gian propagation/drain cộng thời gian worker shutdown dự kiến.
- Ứng dụng phải xử lý reconnect đối với WebSocket, gRPC stream và request có thể bị ngắt.
- Không đặt `worker_shutdown_timeout` dài hơn grace period của orchestrator nếu kỳ vọng worker hoàn tất trước khi container bị SIGKILL.

Readiness false không tự động chứng minh mọi proxy/load balancer đã ngừng gửi traffic ngay lập tức; propagation có độ trễ. Đo và cấu hình khoảng chờ phù hợp với ingress, service mesh và cloud load balancer thực tế.

### Phân biệt reload với Pod replacement

Reload trong cùng container giữ master process và listener hiện tại; Pod replacement có thể dừng toàn bộ container và tạo instance mới. Không áp dụng cùng một giả định cho hai tình huống. Với rollout, cần kiểm tra readiness, termination grace, replica capacity và khả năng reconnect của client.

## 11. Lab: quan sát graceful reload và worker_shutdown_timeout

Lab sau dùng một Nginx local để quan sát PID worker trước và sau reload. Thực hiện trong máy lab/staging, không chạy lệnh dừng trên Nginx production khi chưa có kế hoạch.

### Bước 1 — ghi nhận cấu hình và PID

```bash
sudo nginx -T
cat /run/nginx.pid
ps -o pid,ppid,stat,etime,cmd -C nginx
```

Đường dẫn PID file có thể khác tùy package; kiểm tra directive `pid` trong cấu hình thực tế.

### Bước 2 — đặt timeout cho worker cũ

Trong main context:

```nginx
worker_processes auto;
worker_shutdown_timeout 45s;
```

Kiểm tra cấu hình:

```bash
sudo nginx -t
```

### Bước 3 — tạo request đủ dài để quan sát

Dùng endpoint thử nghiệm hoặc backend staging tạo response chậm hơn bình thường. Không dùng `sleep` trong ứng dụng production hoặc tạo tải lớn. Mở một request bằng client có timeout đủ dài để quan sát nó trong lúc reload.

Có thể dùng endpoint download thử nghiệm hoặc một route test trả response theo từng chunk. Ghi lại request ID và thời điểm bắt đầu.

### Bước 4 — reload

```bash
sudo nginx -s reload
ps -o pid,ppid,stat,etime,cmd -C nginx
```

Quan sát:
- Master PID giữ nguyên.
- Worker mới xuất hiện.
- Worker cũ chuyển sang trạng thái graceful shutdown.
- Request đã được worker cũ nhận có cơ hội hoàn tất.
- Request mới được worker mới tiếp nhận.

### Bước 5 — thử kết nối kéo dài

Nếu lab có WebSocket hoặc SSE, mở một session, reload Nginx và theo dõi session đó. Khi `worker_shutdown_timeout` hết hạn, session vẫn chưa kết thúc có thể bị đóng. Xác minh client có reconnect được và ứng dụng có phục hồi state đúng không.

### Bước 6 — so sánh timeout

Lặp lại trong lab với thời hạn khác nhau, ví dụ 15 giây và 90 giây. Ghi lại:
- Thời gian worker cũ thoát.
- Số request hoàn tất.
- Số kết nối bị đóng.
- Số lần client reconnect.
- Error/timeout rate tại backend.

Không kết luận timeout tối ưu chỉ từ một lần chạy. Dùng workload gần production và số liệu p95/p99.

### Bước 7 — hoàn nguyên

Khôi phục cấu hình lab ban đầu, chạy `nginx -t`, reload và xác minh worker cũ đã thoát. Xóa endpoint thử nghiệm và log không còn cần thiết.

## 12. Chẩn đoán lỗi reload và worker không thoát

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `nginx -t` thất bại | Lỗi cú pháp, include, certificate hoặc quyền file | Đọc lỗi cụ thể; sửa rồi test lại trước reload |
| `systemctl reload` thành công nhưng worker cũ còn | Worker đang drain request hoặc kết nối dài | Xem process title, error log, WebSocket/gRPC và thời gian worker tồn tại |
| Worker cũ tồn tại rất lâu | Session dài, keepalive/stream chưa kết thúc hoặc không đặt shutdown timeout | Đo connection lifetime; cân nhắc worker_shutdown_timeout và reconnect |
| Kết nối bị đóng ngay sau reload | Dùng restart/TERM thay HUP hoặc timeout quá ngắn | Kiểm tra signal, unit file và timeout |
| Request mới vẫn chạy cấu hình cũ | Reload thất bại hoặc đang gửi signal tới PID sai | Xem master PID, error log, nginx -T và service unit |
| Master PID thay đổi ngoài dự kiến | Đã restart service, thay binary hoặc có nhiều instance | Kiểm tra systemd/container process tree và PID file |
| WebSocket bị ngắt sau một khoảng cố định | worker_shutdown_timeout, proxy_read_timeout hoặc idle timeout | Đối chiếu thời điểm đóng với từng timeout; kiểm tra ping frame |
| gRPC stream bị reset | Worker cũ hết thời hạn drain hoặc timeout/deadline ở client/proxy | Kiểm tra worker_shutdown_timeout, grpc timeouts và retry/resume |
| Container bị SIGKILL trước khi drain xong | Stop/termination grace ngắn hơn thời gian drain | Tăng grace period hoặc giảm timeout; kiểm tra signal/entrypoint |
| Pod vẫn nhận traffic khi đang terminate | Readiness/EndpointSlice/load balancer propagation chưa hoàn tất | Kiểm tra preStop, readiness và thời gian propagation |
| `unknown directive worker_shutdown_timeout` | Nginx version cũ hơn 1.11.11 hoặc binary/package khác | Kiểm tra nginx -v, nginx -V và package |
| Worker mới không khởi chạy | Cấu hình mới hoặc resource/listener không thể áp dụng | Kiểm tra error log; Nginx thường giữ worker/config cũ khi reconfigure thất bại |
| `stub_status` vẫn báo active connections | Metric là tổng thể Nginx, không riêng worker cũ | Kết hợp process list, log và metric backend |
| Log không thấy worker cũ thoát | Log level/path hoặc process đã thoát nhanh | Kiểm tra journal, error_log và PID trước/sau reload |

### Trình tự khoanh vùng

1. Xác định đây là reload cấu hình, restart service hay container/Pod termination.
2. Xác nhận master PID và signal thực sự được gửi.
3. Chạy `nginx -t` và kiểm tra cấu hình đã nạp bằng `nginx -T`.
4. So sánh PID worker trước/sau và đọc error log theo timestamp.
5. Xác định loại kết nối đang giữ worker cũ: HTTP request, keepalive, WebSocket, gRPC, SSE hoặc stream.
6. Đối chiếu `worker_shutdown_timeout` với timeout I/O, client deadline và grace period của orchestrator.
7. Kiểm tra reconnect/retry và backend health sau khi kết nối bị đóng.
8. Điều chỉnh một tham số, reload lại trong staging và xác minh bằng số liệu.

## 13. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1.** Khi master nhận HUP, Nginx làm gì với worker cũ?

*Gợi ý:* Khởi chạy worker mới và yêu cầu worker cũ graceful shutdown; worker cũ tiếp tục xử lý kết nối hiện tại rồi thoát.

**Bài 2.** Reload có làm thay đổi master PID không?

*Gợi ý:* Thông thường không. Master tiếp tục chạy và quản lý thế hệ worker mới.

**Bài 3.** Nếu `nginx -t` thất bại, có nên reload không?

*Gợi ý:* Không. Sửa cấu hình và test lại trước; nếu reconfigure thất bại, Nginx thường giữ cấu hình đang chạy.

**Bài 4.** `worker_shutdown_timeout 60s` có nghĩa mọi request bị giới hạn 60 giây không?

*Gợi ý:* Không. Đây là thời hạn graceful shutdown của worker; request bình thường không tự bị giới hạn 60 giây bởi directive này.

**Bài 5.** `keepalive_timeout` có thay thế `worker_shutdown_timeout` không?

*Gợi ý:* Không. Nó điều khiển thời gian chờ trên kết nối keepalive idle, không đặt thời hạn drain worker.

**Bài 6.** Vì sao WebSocket có thể giữ worker cũ sống lâu?

*Gợi ý:* WebSocket giữ TCP connection mở; worker cũ tiếp tục sở hữu connection cho tới khi nó đóng hoặc shutdown timeout hết hạn.

**Bài 7.** Nên làm gì để client không mất state khi WebSocket bị đóng lúc deploy?

*Gợi ý:* Thiết kế reconnect, resume token/session và đồng bộ lại trạng thái sau khi kết nối mới được thiết lập.

**Bài 8.** `proxy_read_timeout 60s` có phải tổng thời gian tối đa của response không?

*Gợi ý:* Không. Nó giới hạn khoảng thời gian giữa các lần đọc từ upstream; dữ liệu tiếp tục tới có thể giữ request lâu hơn.

**Bài 9.** Khác biệt giữa QUIT và TERM trong Nginx là gì?

*Gợi ý:* QUIT graceful shutdown; TERM/INT fast shutdown.

**Bài 10.** `stub_status` có cho biết chính xác worker cũ còn bao nhiêu kết nối không?

*Gợi ý:* Không. Đây là metric tổng quan; dùng process list, log và metric ở các lớp khác để điều tra.

**Bài 11.** Vì sao Docker/Kubernetes cần grace period đủ dài?

*Gợi ý:* Runtime/orchestrator có thể gửi SIGKILL khi hết thời hạn; nếu ngắn hơn thời gian drain, kết nối sẽ bị cắt trước khi worker hoàn tất.

**Bài 12.** Reload cấu hình có bắt buộc rút Nginx khỏi load balancer bên ngoài không?

*Gợi ý:* Thông thường không vì listener và master vẫn hoạt động, worker mới nhận traffic. Drain ở lớp ngoài khi stop/restart hoặc bảo trì cần loại instance khỏi pool.

## 14. Checklist triển khai và kết luận

- [ ] Xác định thao tác là reload cấu hình, graceful stop, fast stop hay binary upgrade.
- [ ] Kiểm tra `nginx -t` trước mỗi reload và rà `nginx -T` khi thay đổi phức tạp.
- [ ] Gửi HUP qua `nginx -s reload` hoặc systemd unit đã xác minh.
- [ ] Xác nhận master PID giữ nguyên và worker mới được tạo.
- [ ] Theo dõi worker cũ tới khi thoát; không xóa process bằng tay khi nó còn drain hợp lệ.
- [ ] Chọn `worker_shutdown_timeout` theo p95/p99, upload/download và session dài.
- [ ] Hiểu rằng timeout hết hạn có thể đóng kết nối đang hoạt động.
- [ ] Phân biệt `keepalive_timeout`, `proxy_read_timeout`, `send_timeout` và `worker_shutdown_timeout`.
- [ ] Thiết kế reconnect/resume cho WebSocket, gRPC stream, SSE và HTTP/2.
- [ ] Với Docker/Kubernetes, đồng bộ signal, entrypoint, readiness, preStop và termination grace period.
- [ ] Dùng process list, error log, journal và metric để xác minh drain.
- [ ] Có rollback cấu hình đã biết tốt và kiểm tra request thực tế sau reload.

**Kết luận:** Graceful reload của Nginx cho phép master nạp cấu hình mới và khởi chạy worker mới trong khi worker cũ ngừng nhận kết nối mới, tiếp tục phục vụ kết nối đang hoạt động rồi thoát. `worker_shutdown_timeout` đặt giới hạn cho thời gian drain; khi hết hạn, các kết nối còn lại có thể bị đóng. Vì vậy, chọn timeout cần dựa trên request dài, WebSocket/gRPC/HTTP/2, upload/download và khả năng reconnect của client. Luôn test cấu hình trước reload, xác minh worker cũ đã thoát và phối hợp signal cùng termination grace period khi triển khai qua systemd, Docker hoặc Kubernetes.

### Tài liệu tham khảo chính thức

- [NGINX — Controlling nginx](https://nginx.org/en/docs/control.html): signal HUP, QUIT, TERM, USR1, USR2 và WINCH.
- [NGINX — Core functionality](https://nginx.org/en/docs/ngx_core_module.html): `worker_processes` và `worker_shutdown_timeout`.
- [NGINX — Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html): master/worker process và reload cấu hình.
- [NGINX — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): keepalive, send/client timeout và HTTP core behavior.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy timeouts và WebSocket proxying.
- [NGINX — ngx_http_v2_module](https://nginx.org/en/docs/http/ngx_http_v2_module.html): HTTP/2 support.
- [Docker — Stop containers](https://docs.docker.com/reference/cli/docker/container/stop/): stop signal, grace period và SIGKILL.
- [Kubernetes — Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): termination, preStop và terminationGracePeriodSeconds.
