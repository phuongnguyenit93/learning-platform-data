# Rút lưu lượng, dừng có kiểm soát và quay lui khi triển khai lỗi

Trong module **NETWORK_PROXY_NGINX**, Nginx thường đứng ở tuyến đầu nhận kết nối từ client và chuyển request tới các backend. Khi cập nhật ứng dụng, cấu hình hoặc chính Nginx, việc thay phiên bản cần được phối hợp với vòng đời kết nối. Nếu dừng instance quá sớm, request đang xử lý có thể bị ngắt, WebSocket/gRPC streaming bị đóng đột ngột và client nhận lỗi 502/503/504.

Một deployment an toàn thường có ba hoạt động liên tiếp: **rút instance khỏi luồng nhận traffic mới, drain các request/connection đang chạy, rồi mới dừng hoặc thay phiên bản**. Khi phát hiện lỗi sau rollout, cần có đường quay lui rõ ràng để chuyển traffic về phiên bản đã biết tốt và xác minh lại dịch vụ.

Nginx có nhiều cơ chế shutdown khác nhau. **Reload** nạp cấu hình mới và cho worker cũ hoàn tất request đang xử lý; **graceful quit** dừng Nginx sau khi drain worker; **fast stop** kết thúc nhanh và có thể cắt request đang chạy. Những tín hiệu này không thể dùng thay thế cho nhau. Thời gian drain cần tính theo loại traffic, timeout, kết nối dài hạn và giới hạn của nền tảng triển khai.

Bài học tập trung vào **rút lưu lượng, dừng có kiểm soát và quay lui khi triển khai lỗi**, gồm readiness, load balancer drain, Nginx reload/quit, worker shutdown timeout, rolling/blue-green/canary deployment, kiểm tra health, rollback cấu hình và ứng dụng, cùng các lưu ý về database migration. Nội dung gắn với Nginx reverse proxy, upstream, TLS/HTTPS, WebSocket, gRPC, logging và vận hành production.

Sau bài này, bạn có thể:

- Phân biệt drain traffic, graceful reload, graceful shutdown và fast shutdown.
- Rút một Nginx/backend instance khỏi load balancer trước khi dừng.
- Hiểu readiness và liveness trong quy trình rollout.
- Dùng đúng tín hiệu Nginx: reload, quit, stop và reopen.
- Giải thích vai trò của worker_shutdown_timeout và giới hạn của thời gian drain.
- Xử lý HTTP keepalive, HTTP/2, WebSocket và gRPC streaming khi rollout.
- Triển khai rolling update, blue-green và canary theo từng bước.
- Thay upstream an toàn và giữ phiên bản cũ để rollback.
- Thiết kế health check và tiêu chí quyết định rollback.
- Phối hợp shutdown ứng dụng, connection pool và background jobs.
- Tránh rollback ứng dụng làm sai lệch database schema hoặc dữ liệu.
- Dựng lab blue/green để quan sát request mới và request đang chạy qua graceful reload.

## 1. Vì sao cần drain trước khi dừng?

### 1.1. Dừng instance có thể làm mất request đang xử lý

Một Nginx hoặc backend instance có thể đang phục vụ:

- HTTP request tải file lớn.
- Request API đang chờ database.
- Upload/download streaming.
- WebSocket giữ kết nối lâu.
- gRPC streaming hoặc long polling.
- Request nội bộ cần hoàn tất trước khi trả response.

Nếu process bị dừng cưỡng bức, client có thể thấy connection reset, 502, 503 hoặc 504. Backend có thể đã thực hiện một phần thao tác trước khi kết nối bị cắt; client retry không đúng cách có thể gây thao tác trùng.

### 1.2. Drain là gì?

Drain là quá trình ngừng nhận công việc mới trên một instance nhưng cho phép công việc đã nhận hoàn tất trong một khoảng thời gian được kiểm soát.

Một trình tự điển hình:

1. Đánh dấu instance không còn sẵn sàng nhận traffic mới.
2. Load balancer/service discovery ngừng chọn instance đó cho kết nối/request mới.
3. Chờ các request và connection đang hoạt động giảm về mức an toàn.
4. Gửi tín hiệu graceful shutdown tới process.
5. Chờ process thoát trong termination grace period.
6. Nếu vượt thời hạn, áp dụng chính sách force termination đã định.
7. Xác nhận instance đã dừng và traffic không còn được gửi tới nó.

Drain không đảm bảo mọi connection đều kết thúc tự nhiên. Kết nối dài hạn có thể cần reconnect, session resume hoặc thông báo đóng theo giao thức.

### 1.3. Drain ở lớp nào?

Có thể phải drain ở nhiều lớp:

| Lớp | Hành động |
|---|---|
| External load balancer | Đánh dấu target draining/disabled hoặc bỏ target khỏi pool |
| Kubernetes Service | Readiness probe chuyển sang fail để Pod bị loại khỏi endpoint phục vụ |
| Nginx upstream | Chuyển traffic khỏi backend cũ bằng cấu hình mới hoặc cơ chế quản lý upstream |
| Nginx process | Graceful reload hoặc graceful quit để worker cũ hoàn tất request |
| Application backend | Ngừng nhận request mới, hoàn tất request/job đang chạy và đóng connection |
| Database/queue | Đảm bảo transaction và message processing hoàn tất hoặc có thể retry an toàn |

Không phải mọi kiến trúc đều cần mọi lớp. Xác định instance nào đang bị thay và thành phần nào chịu trách nhiệm chọn nó.

### 1.4. Readiness khác liveness

- **Readiness** trả lời: instance có nên nhận traffic mới không?
- **Liveness** trả lời: process có còn sống và cần được khởi động lại khi bị treo không?

Một instance đang drain có thể vẫn sống và hoàn tất request cũ nhưng readiness phải báo không sẵn sàng. Không dùng liveness để báo drain; nếu liveness fail, orchestrator có thể kill process ngay khi request còn đang chạy.

### 1.5. Đặt mục tiêu thời gian

Thời gian drain phụ thuộc:

- Thời gian request dài nhất được phép.
- HTTP keepalive và connection reuse.
- WebSocket/gRPC stream.
- Upload/download.
- Queue/background task.
- Timeout của load balancer/orchestrator.
- Worker shutdown timeout.
- Mức độ chấp nhận reconnect của client.

Không đặt thời gian drain tùy ý. Đo thời lượng thực tế, xác định request dài nhất có giới hạn và thiết kế deadline nhất quán giữa các lớp.

## 2. Nginx: reload, graceful quit và fast stop

Nginx sử dụng master process quản lý worker processes. Master nhận signal rồi điều khiển worker theo hành vi tương ứng.

### 2.1. Các thao tác thường dùng

| Lệnh | Signal/hành vi | Mục đích |
|---|---|---|
| `nginx -s reload` | HUP | Nạp cấu hình mới và thay worker generation |
| `nginx -s quit` | QUIT | Graceful shutdown toàn bộ Nginx |
| `nginx -s stop` | TERM | Fast shutdown |
| `nginx -s reopen` | USR1 | Mở lại log file sau rotation |

Có thể gửi signal trực tiếp tới master PID, nhưng trong vận hành thường dùng lệnh Nginx với đúng config/prefix hoặc service manager đã cấu hình.

### 2.2. Graceful reload

Khi nhận HUP/reload, master process:

1. Kiểm tra cú pháp và thử áp dụng cấu hình mới.
2. Nếu cấu hình hợp lệ, mở log/listener/file cần thiết.
3. Tạo worker processes mới.
4. Yêu cầu worker cũ graceful shutdown.
5. Worker cũ ngừng nhận connection mới và tiếp tục xử lý connection đang hoạt động.
6. Khi hoàn tất, worker cũ thoát.

Nếu cấu hình mới không thể áp dụng, master giữ cấu hình cũ và tiếp tục phục vụ. Dù vậy, pipeline vẫn cần kiểm tra exit code, error log và health endpoint; không chỉ dựa vào việc command reload đã chạy.

### 2.3. Graceful quit

`nginx -s quit` yêu cầu Nginx shutdown một cách graceful. Master yêu cầu worker dừng nhận kết nối mới, hoàn tất các request/connection đang xử lý rồi thoát.

Dùng graceful quit khi cần dừng hẳn một instance sau khi traffic đã được rút khỏi nó.

### 2.4. Fast stop

`nginx -s stop` yêu cầu fast shutdown. TERM/INT có thể làm process kết thúc nhanh và cắt các request đang hoạt động.

Dùng fast stop khi cần kết thúc khẩn cấp theo quy trình sự cố hoặc khi đã chấp nhận gián đoạn. Không dùng nó làm mặc định cho deployment cần zero/minimal downtime.

### 2.5. Reload không phải shutdown

Reload thay worker generation trong cùng Nginx master. Instance tiếp tục phục vụ bằng worker mới. Quit dừng toàn bộ Nginx instance.

Một rollout có thể dùng reload khi chỉ thay cấu hình/upstream/certificate. Khi thay binary hoặc container image, thường cần tạo instance mới, chuyển traffic, drain instance cũ rồi dừng nó.

### 2.6. Kiểm tra trước reload

```bash
nginx -t
nginx -s reload
```

Trong production, dùng đúng binary/config/prefix của service:

```bash
nginx -t -c /etc/nginx/nginx.conf
nginx -s reload -c /etc/nginx/nginx.conf
```

Nếu service dùng custom prefix hoặc PID path, cung cấp đúng tham số tương ứng. Không chạy lệnh từ PATH một cách mù quáng trên host có nhiều Nginx instance.

## 3. Worker shutdown timeout và kết nối dài hạn

### 3.1. worker_shutdown_timeout

Directive `worker_shutdown_timeout` đặt thời gian tối đa Nginx chờ worker graceful shutdown:

```nginx
worker_shutdown_timeout 45s;
```

Directive nằm trong context **main**. Khi thời hạn hết, Nginx cố đóng các connection còn mở để hoàn tất shutdown.

Giá trị này là giới hạn cho thời gian drain worker. Nó không phải thời gian chờ health check và không đảm bảo mọi application transaction đã commit thành công.

### 3.2. Chọn timeout theo request

Nếu timeout quá ngắn:

- Upload đang chạy có thể bị ngắt.
- API request chậm có thể không hoàn tất.
- WebSocket/gRPC stream bị đóng.
- Client có thể retry và tạo tải đột biến.

Nếu timeout quá dài:

- Rollout kéo dài.
- Pod/instance cũ giữ tài nguyên.
- Orchestrator có thể hết termination grace period và kill process.
- Deployment bị chặn bởi worker cũ chưa thoát.

Đặt timeout dựa trên SLA và giới hạn request/stream. Nếu một stream có thể tồn tại vô hạn, cần chính sách reconnect/close rõ ràng thay vì chờ vô hạn.

### 3.3. keepalive_timeout không phải drain timeout

`keepalive_timeout` điều khiển thời gian giữ kết nối HTTP keepalive nhàn rỗi giữa các request. Nó không đặt giới hạn tổng thời gian của request đang chạy và không thay thế worker_shutdown_timeout.

### 3.4. Timeout upstream

Một số directive liên quan:

```nginx
location /api/ {
    proxy_connect_timeout 3s;
    proxy_send_timeout 30s;
    proxy_read_timeout 60s;
    proxy_pass http://api_backend;
}
```

- `proxy_connect_timeout` giới hạn thời gian thiết lập kết nối tới upstream.
- `proxy_send_timeout` là khoảng thời gian giữa hai lần ghi liên tiếp tới upstream.
- `proxy_read_timeout` là khoảng thời gian giữa hai lần đọc liên tiếp từ upstream.

`proxy_read_timeout` không phải deadline tổng của toàn bộ response. Một backend vẫn có thể giữ connection lâu nếu tiếp tục gửi dữ liệu trong giới hạn giữa các lần đọc.

### 3.5. WebSocket và gRPC

WebSocket và gRPC streaming có thể sống lâu hơn HTTP request thông thường. Khi drain:

- Dừng đưa connection mới tới instance cũ.
- Quy định client reconnect tới instance mới.
- Với WebSocket, ứng dụng có thể gửi thông báo shutdown/close frame trước khi kết thúc.
- Với gRPC, hỗ trợ deadline, retry an toàn và reconnect theo semantics của RPC.
- Không giả định reload sẽ tự migrate một connection đang mở sang worker mới.

Nếu worker_shutdown_timeout hết, các connection còn lại có thể bị đóng. Hãy kiểm thử hành vi client thực tế.

## 4. Rút backend khỏi Nginx upstream

Nginx có thể là reverse proxy duy nhất hoặc load balancer giữa nhiều backend. Khi thay một backend, cần ngừng chọn backend cũ trước khi dừng process.

### 4.1. Nginx Open Source: thay cấu hình upstream

Ví dụ ban đầu:

```nginx
upstream app_backend {
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
}
```

Nếu thay backend thứ nhất bằng instance mới:

```nginx
upstream app_backend {
    server 10.20.0.21:8080;
    server 10.20.0.12:8080;
}
```

Sau khi config test và reload, worker mới dùng upstream list mới. Worker cũ vẫn có thể hoàn tất request đã nhận theo config cũ. Chỉ dừng backend cũ sau khi worker cũ và connection tới backend cũ đã drain đủ.

### 4.2. Tham số down

Có thể đánh dấu server không được chọn:

```nginx
upstream app_backend {
    server 10.20.0.11:8080 down;
    server 10.20.0.12:8080;
}
```

`down` đánh dấu server không hoạt động trong cấu hình upstream. Đây là thay đổi cấu hình tĩnh, cần test và reload. Nếu tất cả server đều down hoặc không còn server khả dụng, request sẽ không được phục vụ.

### 4.3. Không dừng backend trước khi bỏ khỏi pool

Nếu backend process bị dừng khi Nginx vẫn chọn nó, request mới có thể nhận 502 hoặc connection refused. Thứ tự đúng là:

1. Đưa backend mới vào trạng thái healthy.
2. Chuyển hoặc giảm traffic tới backend cũ.
3. Reload/cập nhật load balancer.
4. Xác minh request mới không còn tới backend cũ.
5. Drain request đang chạy.
6. Dừng backend cũ.

### 4.4. Passive health checks

NGINX Open Source có cơ chế passive failure handling qua các tham số như `max_fails` và `fail_timeout`:

```nginx
upstream app_backend {
    server 10.20.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=3 fail_timeout=10s;
}
```

Cơ chế này dựa trên lỗi phát sinh từ traffic thật; nó không tương đương active health check định kỳ. Hãy kiểm tra behavior theo loại upstream và số lượng server.

### 4.5. NGINX Plus

NGINX Plus cung cấp các khả năng bổ sung như active health checks, API quản lý upstream động và slow start theo cấu hình/release. Những tính năng này không nên được giả định có trong NGINX Open Source.

Dù dùng Plus, vẫn cần readiness/drain policy ở application và orchestrator. Health check chỉ cho biết trạng thái theo probe; nó không tự bảo đảm connection dài hạn đã kết thúc.

## 5. Rút Nginx instance khỏi external load balancer

Nếu Nginx nằm sau một external load balancer, hãy drain Nginx ở lớp load balancer trước khi gửi quit tới process.

### 5.1. Quy trình tổng quát

1. Đặt target vào trạng thái draining hoặc bỏ target khỏi pool theo API/load balancer.
2. Chờ propagation và deregistration delay theo behavior của provider.
3. Xác nhận không còn connection mới được gửi tới target.
4. Chờ connection đang hoạt động giảm hoặc hết deadline.
5. Gửi graceful quit cho Nginx.
6. Chờ master process thoát.
7. Xác nhận target không còn healthy/registered.
8. Sau đó mới xóa instance hoặc giải phóng tài nguyên.

### 5.2. Không chỉ dựa vào số connection bằng 0

Một số load balancer giữ connection pool tới Nginx hoặc có keepalive. Connection count có thể không về zero ngay dù không còn request mới. Ngược lại, một request đang xử lý có thể tạo workload quan trọng dù connection count thấp.

Dùng nhiều tín hiệu: request rate, active requests nếu có metric, connection state, upstream activity, log và thời gian deregistration.

### 5.3. External LB có thể đóng connection

Behavior drain khác nhau giữa provider. Có LB cho connection hiện tại hoàn tất, có LB đóng connection sau deregistration timeout, có LB hỗ trợ connection draining riêng cho HTTP/2 hoặc WebSocket.

Đọc đúng tài liệu provider và kiểm thử với protocol thực tế. Không giả định mọi LB đều giữ WebSocket/gRPC vô thời hạn.

## 6. Rolling deployment

Rolling deployment thay instance theo từng nhóm nhỏ trong khi các instance còn lại tiếp tục phục vụ.

### 6.1. Trình tự

1. Chọn một instance để thay.
2. Đảm bảo capacity còn lại đủ nhận traffic.
3. Rút instance cũ khỏi traffic.
4. Chờ drain.
5. Dừng instance cũ.
6. Khởi động phiên bản mới.
7. Chờ readiness/health check thành công.
8. Đưa instance mới vào pool.
9. Quan sát error rate/latency.
10. Tiếp tục instance kế tiếp.

### 6.2. Capacity khi rollout

Nếu chạy 4 replicas và mỗi replica chịu tối đa 100 request/s, không nên giả định 3 replica luôn đủ khi một replica bị drain. Tính headroom cho peak traffic, retry và deploy đồng thời.

Khi rollout song song quá nhiều instance, hệ thống có thể thiếu capacity và tạo 502/503 dù phiên bản mới không có bug.

### 6.3. Kubernetes rolling update

Ví dụ:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-edge
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: nginx-edge
  template:
    metadata:
      labels:
        app: nginx-edge
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: nginx
          image: registry.example.test/nginx-edge:1.4.2
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 1
```

Ví dụ chỉ minh họa strategy và readiness. Readiness endpoint phải phản ánh trạng thái có nhận traffic được hay không. Nếu Nginx phục vụ traffic trên 443 nhưng health endpoint ở 8080, cấu hình listener/sidecar phù hợp.

### 6.4. preStop và termination grace

Kubernetes chạy preStop hook trước khi gửi termination signal. Thời gian hook cũng tính vào terminationGracePeriodSeconds.

Một mẫu hook có thể:

- Cho EndpointSlice/load balancer thời gian cập nhật.
- Yêu cầu Nginx graceful quit.
- Chờ master process thoát.
- Đảm bảo thời gian tổng không vượt grace period.

Ví dụ cần điều chỉnh PID path, config path và worker timeout theo image:

```yaml
spec:
  terminationGracePeriodSeconds: 70
  containers:
    - name: nginx
      lifecycle:
        preStop:
          exec:
            command:
              - /bin/sh
              - -c
              - |
                sleep 5
                nginx -s quit
                while kill -0 "$(cat /var/run/nginx.pid)" 2>/dev/null; do
                  sleep 1
                done
```

Đây là mẫu tham khảo, không phải cấu hình copy nguyên trạng cho mọi image. PID path phải đúng; nếu PID file bị đặt ở nơi khác, cập nhật command. Thời gian sleep cần dựa trên độ trễ propagation của cluster. Nếu hook lỗi hoặc timeout, kubelet vẫn tiếp tục termination theo grace period và có thể kill process.

### 6.5. SIGTERM và Nginx container

Nginx xử lý TERM/INT theo hướng fast shutdown. Runtime/orchestrator có thể gửi TERM khi dừng container. Cần xác định rõ signal mà nền tảng gửi và cách image/entrypoint xử lý. Không giả định STOPSIGNAL trong image được mọi orchestrator áp dụng giống nhau.

Có thể dùng wrapper process để bắt TERM, gửi QUIT tới Nginx master và chờ worker drain, hoặc dùng preStop hook có kiểm soát. Kiểm tra behavior của container runtime thực tế.

### 6.6. Readiness không tự drain connection

Readiness false thường loại Pod khỏi endpoint cho traffic mới. Nó không tự đóng connection đang tồn tại tới Pod. Cần phối hợp endpoint propagation, LB deregistration, Nginx graceful shutdown và app drain.

## 7. Blue-green deployment

Blue-green duy trì hai môi trường/nhóm phiên bản:

- **Blue:** phiên bản hiện tại đang phục vụ.
- **Green:** phiên bản mới được dựng và kiểm tra riêng.

### 7.1. Quy trình

1. Giữ blue phục vụ production.
2. Dựng green với image/config mới.
3. Chạy readiness, smoke test và kiểm tra TLS/upstream.
4. Chuyển một phần hoặc toàn bộ traffic sang green.
5. Quan sát metrics và logs.
6. Nếu đạt, giữ green làm active.
7. Giữ blue sẵn sàng trong thời gian rollback.
8. Khi hết cửa sổ rollback, drain và dừng blue.

### 7.2. Chuyển traffic bằng Nginx upstream

Trước:

```nginx
upstream app_backend {
    server 127.0.0.1:19081;
}
```

Sau:

```nginx
upstream app_backend {
    server 127.0.0.1:19082;
}
```

Chạy nginx -t rồi reload. Worker mới chuyển request mới sang green. Worker cũ có thể hoàn tất request đã nhận với blue. Đừng dừng blue ngay sau reload; chờ drain và xác minh.

### 7.3. Rollback blue-green

Nếu green lỗi:

1. Đưa upstream hoặc load balancer selector về blue.
2. Chạy config/manifest validation.
3. Reload hoặc rollout cấu hình quay lui.
4. Kiểm tra request mới đi tới blue.
5. Theo dõi error rate và latency.
6. Giữ green để điều tra sau khi đã rút khỏi traffic.

Rollback cần nhanh nhưng không nên bỏ qua validation. Một upstream name trỏ sai hoặc blue đã bị dừng thì đổi cấu hình không khôi phục được service.

### 7.4. Giới hạn blue-green

Blue-green cần capacity đủ chạy song song hai phiên bản và có thể cần dữ liệu/database tương thích. Nếu green đã ghi dữ liệu theo schema mới mà blue không đọc được, chuyển traffic về blue có thể gây lỗi dữ liệu.

Thiết kế migration theo backward-compatible expand/contract trước khi triển khai.

## 8. Canary deployment

Canary đưa phiên bản mới tới một phần traffic trước khi tăng tỷ lệ.

### 8.1. Weight-based routing

Nginx upstream có thể cấu hình weight:

```nginx
upstream app_backend {
    server 127.0.0.1:19081 weight=90;
    server 127.0.0.1:19082 weight=10;
}
```

Tỷ lệ weight là tương đối trong thuật toán phân phối request, không bảo đảm chính xác 90/10 trong một mẫu nhỏ. Keepalive, long-lived connections, session affinity và retry có thể làm phân bổ thực tế khác dự kiến.

### 8.2. Canary theo cohort

Có thể chọn nhóm user/tenant được đưa tới canary qua gateway hoặc routing layer có identity đáng tin cậy. Không tin header canary do client tự gửi nếu nó cho phép người dùng tự chọn phiên bản.

Giữ cohort ổn định giúp so sánh metrics giữa phiên bản. Không để một user liên tục đổi backend giữa các request nếu session state yêu cầu affinity.

### 8.3. Tăng traffic từng bước

Ví dụ rollout:

| Giai đoạn | Canary share | Điều kiện tiếp tục |
|---|---:|---|
| Smoke | Internal only | Health và basic flows PASS |
| Canary 1 | 1% | Không tăng lỗi nghiêm trọng |
| Canary 2 | 5% | Latency/error rate trong ngưỡng |
| Canary 3 | 25% | Business metrics ổn định |
| Rollout | 50% rồi 100% | Không có regression đáng kể |

Tỷ lệ và thời gian chỉ là ví dụ. Chọn theo traffic volume, rủi ro, khả năng rollback và độ trễ xuất hiện lỗi.

### 8.4. Slow start

NGINX Plus có tính năng slow start trong một số cấu hình upstream để tăng dần tỷ trọng traffic tới backend mới sau khi backend trở lại trạng thái available. Không giả định tính năng này có trong NGINX Open Source. Với OSS, có thể tăng weight theo từng bước qua cấu hình/reload hoặc dùng load balancer/orchestrator hỗ trợ.

## 9. Health check và tiêu chí rollback

### 9.1. Health check phải kiểm tra đúng điều cần thiết

Một endpoint readiness tốt xác nhận instance có thể phục vụ request, ví dụ:

- Process đã khởi động.
- Cấu hình đã nạp.
- Dependency bắt buộc sẵn sàng.
- Application worker có thể nhận request.
- Backend chưa ở trạng thái drain.

Không làm readiness phụ thuộc mọi dependency không thiết yếu nếu một lỗi phụ có thể loại toàn bộ fleet.

### 9.2. Liveness không nên phụ thuộc dependency chập chờn

Nếu liveness kiểm tra database hoặc external API, một sự cố dependency có thể khiến orchestrator restart toàn bộ Pod liên tục. Điều này làm sự cố lan rộng. Liveness chủ yếu kiểm tra process có bị kẹt/hỏng không; readiness kiểm tra khả năng phục vụ.

### 9.3. Smoke test

Sau khi green ready:

- Kiểm tra TLS certificate và hostname.
- Gọi endpoint health.
- Gọi một API read-only quan trọng.
- Kiểm tra upstream status/latency.
- Kiểm tra authentication/authorization.
- Kiểm tra log không có lỗi startup.
- Kiểm tra request ID/correlation.

Smoke test nên có dữ liệu test và không tạo side effect khó rollback.

### 9.4. Chọn metric rollback

Theo dõi:

- HTTP 5xx rate.
- 502/503/504 từ Nginx.
- p95/p99 request latency.
- Upstream connect/header/response time.
- Connection reset và TLS handshake errors.
- CPU/memory/restart count.
- Queue depth và saturation.
- Tỷ lệ business transaction thất bại.
- Error rate theo version/route/cohort.

Ví dụ policy minh họa: rollback nếu 5xx tăng vượt ngưỡng đã định trong nhiều cửa sổ liên tiếp hoặc p95 tăng đáng kể so với baseline. Không dùng một ngưỡng chung cho mọi API; xác định SLO và baseline trước rollout.

### 9.5. Deployment marker

Ghi version/build ID/deployment ID vào log hoặc metric. Khi lỗi tăng, có thể xác định thời điểm traffic bắt đầu vào version mới. Không đưa secret hoặc PII vào deployment metadata.

## 10. Rollback cấu hình Nginx

### 10.1. Lưu generation cấu hình

Mỗi deployment nên tạo artifact/config version rõ ràng. Không sửa trực tiếp file production mà không lưu bản đã biết tốt.

Ví dụ:

```text
releases/
  nginx-2026-12-01/
    nginx.conf
  nginx-2026-12-06/
    nginx.conf
current -> releases/nginx-2026-12-06
```

Symlink/current release là một cách tổ chức; cần bảo đảm Nginx mở đúng file và include paths nằm trong generation tương ứng.

### 10.2. Validation trước switch

1. Render cấu hình từ template/values.
2. Kiểm tra secret path và certificate.
3. Chạy nginx -t với config mới.
4. Kiểm tra diff.
5. Chuyển current pointer.
6. Reload Nginx.
7. Kiểm tra health/log/traffic.

### 10.3. Quay lui config

Nếu cấu hình mới gây lỗi:

1. Chuyển pointer về generation trước.
2. Chạy nginx -t.
3. Reload.
4. Xác minh request mới đi theo upstream/config cũ.
5. Kiểm tra worker cũ đã thoát và không còn instance lỗi phục vụ.

Nếu reload config mới thất bại, Nginx thường tiếp tục dùng config cũ. Tuy nhiên, pipeline vẫn phải kiểm tra kết quả và không đánh dấu deploy thành công.

### 10.4. Config rollback khác app rollback

Nginx config có thể trỏ sang backend khác nhưng không tự khôi phục binary/data của backend. Ứng dụng và proxy config cần có release ID và rollback plan tương ứng.

## 11. Rollback ứng dụng và database

### 11.1. App rollback

Giữ image/artifact cũ bất biến, được định danh bằng tag không thay đổi hoặc digest. Khi rollback, triển khai đúng artifact đã biết tốt, không build lại từ source hiện tại rồi hy vọng tạo ra cùng binary.

### 11.2. Database migration

Rollback app không có nghĩa database có thể rollback schema. Ví dụ phiên bản mới thêm cột hoặc đổi kiểu dữ liệu; phiên bản cũ có thể không hiểu schema mới.

Dùng mô hình expand/contract:

1. **Expand:** thêm cột/bảng/index tương thích với code cũ.
2. Deploy code mới có thể đọc/ghi schema cũ và mới theo kế hoạch.
3. Backfill dữ liệu và kiểm tra.
4. Chuyển traffic hoàn toàn sang code mới.
5. Sau cửa sổ rollback, **contract:** xóa field cũ hoặc constraint cũ trong một release riêng.

Tránh migration destructive ngay trong cùng deployment đầu tiên nếu cần khả năng rollback nhanh.

### 11.3. Data write sau rollout

Nếu version mới đã ghi dữ liệu theo semantics mới, app cũ có thể đọc sai dù schema vẫn tương thích. Cần backward-compatible data format, feature flag hoặc compensating action cho dữ liệu nghiệp vụ.

### 11.4. Queue và background jobs

Khi drain worker ứng dụng:

- Ngừng nhận message mới hoặc pause consumer.
- Hoàn tất message đang xử lý.
- Ack chỉ sau khi commit thành công.
- Đảm bảo retry/idempotency nếu process bị kill.
- Đóng connection pool.
- Không bỏ dở job không thể resume.

Nginx graceful shutdown không quản lý queue consumer hoặc background worker của ứng dụng.

## 12. Graceful shutdown của backend

Backend cần có lifecycle riêng. Nginx có thể ngừng gửi request mới, nhưng application server vẫn phải hoàn tất request đã nhận.

Một trình tự ứng dụng:

1. Chuyển readiness sang false.
2. Ngừng accept connection mới.
3. Hoàn tất request đang chạy tới deadline.
4. Từ chối hoặc chuyển công việc mới theo policy.
5. Đóng database/cache/message broker connections.
6. Flush telemetry/logs.
7. Thoát process.

Nếu backend dùng connection keepalive từ Nginx, cần kiểm tra cách server xử lý idle connection và connection reuse khi drain. Đừng dừng listener ngay lập tức nếu request đang được xử lý qua keepalive.

### 12.1. Idempotency và retry

Nginx có thể retry một số request trong các điều kiện cấu hình. Tuy nhiên, retry một POST đã thực hiện side effect có thể tạo thao tác trùng nếu backend đã commit nhưng response bị mất.

Chỉ cho retry method/request có semantics an toàn hoặc dùng idempotency key ở application. Không xem proxy_next_upstream là giải pháp tự động an toàn cho mọi request.

### 12.2. Client behavior

Client cần timeout, retry/backoff và xử lý reconnect hợp lý. Nếu nhiều client reconnect cùng lúc sau drain, có thể tạo thundering herd. Dùng jitter/backoff và giữ capacity cho reconnect wave.

## 13. Các timeout phải thống nhất

| Thành phần | Timeout/deadline | Ý nghĩa |
|---|---|---|
| Client | Request deadline | Client chờ tối đa bao lâu |
| External LB | Deregistration/drain timeout | Giữ target trong thời gian drain |
| Nginx | proxy_read_timeout | Khoảng cách giữa lần đọc upstream |
| Nginx | worker_shutdown_timeout | Thời gian tối đa worker graceful shutdown |
| Kubernetes | terminationGracePeriodSeconds | Thời gian trước force kill |
| Application | Graceful shutdown timeout | Thời gian app chờ request/job |
| Database | Statement/transaction timeout | Giới hạn xử lý transaction |
| Queue | Visibility/lease timeout | Thời gian giữ message/job |

Các giá trị phải tương thích. Nếu LB force-close sau 30 giây nhưng Nginx worker chờ 60 giây, request vẫn có thể bị cắt từ phía LB. Nếu Kubernetes grace period 20 giây nhưng worker shutdown timeout 60 giây, kubelet có thể kill container trước khi Nginx hoàn tất.

Một cấu hình tham khảo có thể là:

- Request deadline tối đa: 25 giây.
- LB deregistration delay: 35 giây.
- Nginx worker shutdown timeout: 40 giây.
- Application shutdown deadline: 35 giây.
- Kubernetes termination grace: 50 giây.

Các con số chỉ minh họa cho request ngắn. WebSocket/gRPC streaming cần policy riêng hoặc reconnect/close trước deadline.

## 14. Lab: blue-green, graceful reload và rollback với Nginx

Lab chạy hai backend Python trên hai port, một Nginx reverse proxy ở phía trước. Ban đầu Nginx chuyển request tới blue. Sau đó đổi upstream sang green và reload. Request đang chạy được worker cũ hoàn tất với blue; request mới đi tới green. Cuối cùng quay lui về blue.

**Yêu cầu:** Linux lab có Nginx, Python 3 và curl. Dùng loopback: blue 19081, green 19082, Nginx 18082. File nằm trong /tmp/nginx-drain-lab. Không dùng PID/config/log path của Nginx production.

### 14.1. Tạo thư mục

```bash
mkdir -p /tmp/nginx-drain-lab/logs
```

### 14.2. Tạo backend Python

Lưu file /tmp/nginx-drain-lab/app.py:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
import os
import sys
import time
import json

VERSION = sys.argv[1]
PORT = int(sys.argv[2])

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlsplit(self.path)

        if parsed.path == "/health":
            self.reply(200, {"status": "ready", "version": VERSION})
            return

        if parsed.path == "/version":
            self.reply(200, {"version": VERSION})
            return

        if parsed.path == "/work":
            query = parse_qs(parsed.query)
            try:
                delay = float(query.get("seconds", ["5"])[0])
            except ValueError:
                self.reply(400, {"error": "invalid_seconds"})
                return

            delay = max(0, min(delay, 20))
            time.sleep(delay)
            self.reply(200, {
                "version": VERSION,
                "completed_after_seconds": delay
            })
            return

        self.reply(404, {"error": "not_found", "version": VERSION})

    def reply(self, status, value):
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("version=%s method=%s path=%s" %
              (VERSION, self.command, urlsplit(self.path).path),
              flush=True)

server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
print("backend %s listening on 127.0.0.1:%s" % (VERSION, PORT), flush=True)
server.serve_forever()
```

### 14.3. Chạy blue và green

Mở terminal A:

```bash
python3 /tmp/nginx-drain-lab/app.py blue 19081
```

Mở terminal B:

```bash
python3 /tmp/nginx-drain-lab/app.py green 19082
```

Hai backend chỉ bind loopback và có endpoint /health, /version, /work.

### 14.4. Cấu hình Nginx ban đầu trỏ tới blue

Lưu file /tmp/nginx-drain-lab/nginx.conf:

```nginx
worker_processes 1;
pid /tmp/nginx-drain-lab/nginx.pid;
error_log /tmp/nginx-drain-lab/logs/error.log notice;
worker_shutdown_timeout 30s;

events {
    worker_connections 512;
}

http {
    log_format drain_lab
        '$time_iso8601 request="$request" '
        'status=$status upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time';

    access_log /tmp/nginx-drain-lab/logs/access.log drain_lab;

    upstream app_backend {
        server 127.0.0.1:19081;
    }

    server {
        listen 127.0.0.1:18082;
        server_name drain-lab.local;

        location / {
            proxy_connect_timeout 2s;
            proxy_read_timeout 30s;
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://app_backend;
        }
    }
}
```

### 14.5. Test và start Nginx lab

```bash
nginx -t \
  -c /tmp/nginx-drain-lab/nginx.conf \
  -p /tmp/nginx-drain-lab/
```

Nếu config hợp lệ:

```bash
nginx \
  -c /tmp/nginx-drain-lab/nginx.conf \
  -p /tmp/nginx-drain-lab/
```

### 14.6. Xác nhận blue đang phục vụ

```bash
curl -sS http://127.0.0.1:18082/version
```

Kết quả mong đợi:

```json
{"version": "blue"}
```

### 14.7. Bắt đầu request dài trên blue

Mở terminal C:

```bash
curl -sS \
  'http://127.0.0.1:18082/work?seconds=10' \
  -o /tmp/nginx-drain-lab/inflight.json &
```

Request mất khoảng 10 giây. Đợi request đã bắt đầu và quan sát log blue trước khi chuyển upstream.

### 14.8. Chuyển upstream sang green

Sửa file nginx.conf: đổi dòng server trong upstream:

```nginx
upstream app_backend {
    server 127.0.0.1:19082;
}
```

Sau đó test và reload:

```bash
nginx -t \
  -c /tmp/nginx-drain-lab/nginx.conf \
  -p /tmp/nginx-drain-lab/ &&
nginx -s reload \
  -c /tmp/nginx-drain-lab/nginx.conf \
  -p /tmp/nginx-drain-lab/
```

### 14.9. Kiểm tra request mới

```bash
curl -sS http://127.0.0.1:18082/version
```

Kết quả mong đợi là version green. Worker mới sử dụng upstream config mới.

### 14.10. Kiểm tra request cũ đã drain

Chờ request dài hoàn tất rồi đọc file:

```bash
cat /tmp/nginx-drain-lab/inflight.json
```

Kết quả mong đợi là version blue. Request bắt đầu trước reload được worker cũ hoàn tất với upstream cũ. Xem terminal blue để xác nhận request đã kết thúc.

### 14.11. Quay lui về blue

Nếu green có lỗi, sửa upstream trở lại:

```nginx
upstream app_backend {
    server 127.0.0.1:19081;
}
```

Test và reload:

```bash
nginx -t \
  -c /tmp/nginx-drain-lab/nginx.conf \
  -p /tmp/nginx-drain-lab/ &&
nginx -s reload \
  -c /tmp/nginx-drain-lab/nginx.conf \
  -p /tmp/nginx-drain-lab/
```

Kiểm tra:

```bash
curl -sS http://127.0.0.1:18082/version
```

Kết quả mong đợi là blue. Đây là rollback cấu hình upstream; backend green vẫn chạy để điều tra.

### 14.12. Quan sát log

```bash
tail -n 30 /tmp/nginx-drain-lab/logs/access.log
```

Đối chiếu upstream address/status và request time. Xác nhận request trước reload đi tới blue và request sau reload đi tới green/blue tùy trạng thái cấu hình.

### 14.13. Graceful quit Nginx

Khi không còn cần proxy:

```bash
nginx -s quit \
  -c /tmp/nginx-drain-lab/nginx.conf \
  -p /tmp/nginx-drain-lab/
```

Graceful quit cho worker hoàn tất request đang xử lý trong giới hạn shutdown timeout. Dừng hai Python backend bằng Ctrl+C ở terminal A và B sau khi Nginx đã thoát.

Không dùng nginx -s stop để mô phỏng graceful shutdown.

## 15. Chẩn đoán lỗi trong drain và rollback

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Client nhận 502 khi rollout | Backend cũ dừng trước khi rút traffic | LB target state, upstream config, app shutdown order |
| Client nhận 503 | Không còn upstream healthy hoặc Nginx không có backend khả dụng | Health, upstream list, readiness |
| Client nhận 504 | Request vượt timeout hoặc backend drain quá sớm | proxy_read_timeout, app deadline, drain window |
| Request đang chạy bị reset | Fast stop/TERM hoặc worker timeout quá ngắn | Signal, worker_shutdown_timeout, runtime grace |
| Nginx reload thất bại | Config mới sai hoặc file không đọc được | nginx -t, error log, config path |
| Nginx vẫn gửi request tới backend cũ | Reload nhầm instance hoặc worker cũ còn connection | Master PID, worker generation, upstream logs |
| Worker cũ không thoát | WebSocket/gRPC/long request còn mở | Active connections, worker_shutdown_timeout |
| Pod bị SIGKILL | terminationGracePeriodSeconds quá ngắn | Kubelet events, preStop duration, worker timeout |
| Readiness false nhưng request vẫn tới Pod | LB/EndpointSlice propagation hoặc connection đã tồn tại | Endpoint state, target drain behavior |
| Rollback không khôi phục được app | Image cũ đã bị xóa hoặc DB không tương thích | Artifact digest, migration plan, data compatibility |
| Canary error rate không rõ | Không tách metric theo version/cohort | Deployment marker, labels, request metadata |
| Retry gây thao tác trùng | POST side effect bị retry sau response loss | Idempotency key, retry policy, app logs |
| WebSocket bị đóng | Connection dài hạn không được drain/reconnect đúng | Close frame, client reconnect, timeout |
| Green health nhưng API lỗi | Readiness probe quá nông | Smoke test, dependency, auth, business path |
| Nhiều instance cùng restart | Liveness phụ thuộc dependency hoặc rollout quá rộng | Probe design, maxUnavailable, capacity |
| Log thiếu request cuối | Buffer/collector flush hoặc process bị kill | Flush interval, shutdown, collector durability |

### 15.1. Kiểm tra signal và PID

```bash
ps -ef | grep '[n]ginx'
cat /run/nginx.pid
```

Đường dẫn PID tùy package/config. Xác minh master process đúng instance trước khi gửi signal.

### 15.2. Kiểm tra upstream và health

```bash
nginx -T
nginx -t
curl -fsS http://127.0.0.1:19081/health
curl -fsS http://127.0.0.1:19082/health
```

Không chạy config test trên một instance khác với instance định reload. Kiểm tra port và health trực tiếp trước khi đưa backend vào pool.

### 15.3. Kiểm tra worker cũ

Sau reload, worker cũ có thể còn sống trong lúc drain. Quan sát process list và error/access log. Nếu worker cũ kéo dài bất thường, tìm connection dài hạn hoặc request không có deadline.

Không kill worker cũ ngay chỉ vì thấy process còn tồn tại; xác định connection nào đang giữ worker và deadline của nó.

### 15.4. Kiểm tra rollback

Sau khi quay lui, xác minh:

- Request mới tới đúng version cũ.
- Status/latency trở về baseline.
- Không còn traffic mới tới version lỗi.
- Worker/instance cũ và mới ở trạng thái mong đợi.
- Database và queue không có dữ liệu ở trạng thái không tương thích.

## 16. Bài tập vận dụng có đáp án

### Bài 1. Drain là gì?

Drain có nghĩa kill process ngay sau khi bỏ instance khỏi load balancer không?

**Đáp án:** Không. Drain ngừng nhận công việc mới nhưng cho request/connection đang chạy hoàn tất trong thời gian được kiểm soát; sau đó mới shutdown.

### Bài 2. Readiness và liveness

Khi instance đang drain, probe nào nên báo không sẵn sàng?

**Đáp án:** Readiness. Liveness vẫn nên báo process còn hoạt động nếu process chưa bị hỏng.

### Bài 3. Reload

nginx -s reload có dừng toàn bộ Nginx instance không?

**Đáp án:** Không. Master nạp config và tạo worker mới; worker cũ graceful shutdown sau khi hoàn tất connection đang xử lý.

### Bài 4. Quit và stop

Khác biệt giữa nginx -s quit và nginx -s stop?

**Đáp án:** quit graceful shutdown; stop fast shutdown, có thể cắt request đang hoạt động.

### Bài 5. worker_shutdown_timeout

Directive này giải quyết vấn đề gì?

**Đáp án:** Giới hạn thời gian worker graceful shutdown. Khi hết hạn, Nginx cố đóng connection còn mở để hoàn tất shutdown.

### Bài 6. keepalive_timeout

keepalive_timeout có thay thế worker_shutdown_timeout không?

**Đáp án:** Không. Nó điều khiển idle HTTP keepalive connection, không đặt deadline cho worker drain hoặc request đang chạy.

### Bài 7. Backend drain

Vì sao cần bỏ backend khỏi upstream pool trước khi dừng process?

**Đáp án:** Để request mới không tiếp tục được gửi tới backend đã dừng và nhận 502/connection refused.

### Bài 8. Upstream down

Tham số down có tự động khởi động backend khác không?

**Đáp án:** Không. Nó đánh dấu server đó không được chọn. Cần còn backend khả dụng hoặc thay đổi upstream phù hợp.

### Bài 9. Passive health check

max_fails/fail_timeout có phải active health check không?

**Đáp án:** Không. Đây là passive failure handling dựa trên lỗi quan sát từ request thực tế.

### Bài 10. WebSocket

Một WebSocket đang mở có tự chuyển sang worker mới sau Nginx reload không?

**Đáp án:** Không. Connection hiện tại tiếp tục ở worker cũ hoặc bị đóng khi timeout; client/application cần reconnect/resume.

### Bài 11. Kubernetes readiness

Readiness false có tự đóng connection đang tồn tại tới Pod không?

**Đáp án:** Không. Nó loại Pod khỏi endpoint cho traffic mới sau propagation; connection hiện tại cần drain riêng.

### Bài 12. Termination grace

Vì sao terminationGracePeriodSeconds phải dài hơn thời gian drain dự kiến?

**Đáp án:** Để preStop, worker shutdown và app cleanup hoàn tất trước khi kubelet force kill container.

### Bài 13. Blue-green

Điều gì cần giữ để rollback nhanh sau khi chuyển sang green?

**Đáp án:** Blue còn chạy hoặc có thể khởi động nhanh, artifact/config cũ còn sẵn và database/data vẫn tương thích.

### Bài 14. Canary

Weight 90/10 có bảo đảm chính xác 90% request tới blue và 10% tới green trong mọi khoảng thời gian không?

**Đáp án:** Không. Đây là tỷ trọng tương đối; mẫu nhỏ, keepalive, affinity và retry làm phân bổ thực tế khác đi.

### Bài 15. Rollback database

Có thể luôn rollback database migration cùng lúc rollback app không?

**Đáp án:** Không. Migration destructive hoặc dữ liệu đã ghi theo schema mới có thể không tương thích. Dùng expand/contract và backward-compatible migration.

### Bài 16. Retry POST

Vì sao retry POST sau connection reset có thể gây thao tác trùng?

**Đáp án:** Backend có thể đã commit side effect nhưng response bị mất. Dùng idempotency key và retry policy theo semantics.

### Bài 17. Health check

Endpoint trả 200 có chứng minh toàn bộ API hoạt động không?

**Đáp án:** Không. Readiness/smoke test cần kiểm tra dependency và business path thiết yếu, không chỉ process còn sống.

### Bài 18. Rollback config

Sau khi đổi upstream về blue và reload, đã đủ để kết luận rollback thành công chưa?

**Đáp án:** Chưa. Cần xác minh request mới tới blue, error rate/latency ổn định và traffic đã rời green.

## 17. Checklist rút traffic, shutdown và rollback

### Trước rollout

- [ ] Artifact/image cũ và mới được định danh bất biến.
- [ ] Green/new instance đã được dựng trước khi rút blue/old.
- [ ] Readiness và smoke test phản ánh khả năng phục vụ thực tế.
- [ ] Capacity còn lại đủ nhận traffic khi drain.
- [ ] Request deadline và timeout giữa client/LB/Nginx/app đã được thống nhất.
- [ ] WebSocket/gRPC/streaming có reconnect/close policy.
- [ ] Database migration tương thích với cả phiên bản cũ và mới.
- [ ] Có deployment marker và dashboard theo version.

### Drain

- [ ] Đã rút target khỏi load balancer hoặc endpoint pool.
- [ ] Đã chờ propagation/deregistration delay.
- [ ] Không còn request mới tới instance đang drain.
- [ ] Đã quan sát active request/connection và upstream logs.
- [ ] Backend ngừng nhận việc mới nhưng hoàn tất request/job đang chạy.
- [ ] Queue consumer và transaction có shutdown policy.
- [ ] Không dừng backend trước khi Nginx/LB ngừng chọn nó.

### Nginx shutdown/reload

- [ ] Phân biệt reload, quit, stop và reopen.
- [ ] Chạy nginx -t với đúng config/binary trước reload.
- [ ] worker_shutdown_timeout phù hợp request/stream deadline.
- [ ] keepalive_timeout không bị nhầm là drain timeout.
- [ ] Container/orchestrator signal behavior đã được kiểm tra.
- [ ] Kubernetes preStop và terminationGracePeriodSeconds đủ thời gian.
- [ ] Đã xác minh worker cũ thoát sau khi drain.
- [ ] Không kill worker cũ khi chưa hiểu connection còn mở.

### Rollback

- [ ] Có cấu hình/upstream generation trước đó.
- [ ] Có image/artifact digest cũ.
- [ ] Có lệnh hoặc quy trình chuyển traffic về version cũ.
- [ ] Rollback config được validate và reload.
- [ ] Đã xác minh request mới tới version cũ.
- [ ] Đã kiểm tra database/data compatibility.
- [ ] Có ngưỡng rollback theo SLO/error rate/latency.
- [ ] Giữ version lỗi ngoài traffic để điều tra.
- [ ] Chỉ xóa version cũ sau khi hết cửa sổ rollback.

### Sau rollout

- [ ] Error rate và latency trở lại baseline.
- [ ] Không còn traffic ngoài dự kiến tới instance cũ.
- [ ] Request ID/log/metrics xác định được version phục vụ.
- [ ] Background jobs, queue và database connections đã đóng sạch.
- [ ] Có ghi nhận kết quả, nguyên nhân và bài học vận hành.

## 18. Tổng kết

Rút lưu lượng, graceful shutdown và rollback là một quy trình liên tục. Trước khi dừng một instance, hãy loại nó khỏi đường nhận traffic mới, chờ load balancer/orchestrator cập nhật, drain request/connection đang hoạt động rồi mới gửi tín hiệu shutdown. Readiness điều khiển khả năng nhận traffic mới; liveness phản ánh process còn hoạt động. Hai probe này không thay thế nhau.

Với Nginx, **reload** tạo worker generation mới và cho worker cũ hoàn tất connection hiện tại; **quit** dừng toàn bộ instance một cách graceful; **stop** là fast shutdown. worker_shutdown_timeout đặt giới hạn cho thời gian worker drain, còn keepalive_timeout chỉ điều khiển kết nối HTTP nhàn rỗi. WebSocket/gRPC streaming cần deadline, close/reconnect và thời gian drain được thiết kế riêng.

Rolling, blue-green và canary đều cần health check, capacity, metrics theo version và rollback path đã thử. Khi rollback, chuyển traffic về artifact/config cũ và xác minh bằng request thực tế. Database migration phải backward-compatible trong cửa sổ rollback; không thể mặc định khôi phục code là đủ để khôi phục dữ liệu.

Một deployment chỉ nên được coi là ổn định sau khi request mới đi tới version mong muốn, request cũ đã drain, error rate/latency đạt mục tiêu và instance cũ được dừng có kiểm soát. Giữ log, request ID, deployment marker và artifact cũ giúp điều tra và quay lui nhanh khi có regression.

## Tài liệu tham khảo

- [NGINX — Controlling nginx](https://nginx.org/en/docs/control.html)
- [NGINX — Core functionality: worker_shutdown_timeout](https://nginx.org/en/docs/ngx_core_module.html#worker_shutdown_timeout)
- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX — NGINX Plus health checks](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-health-check/)
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — Deployments and rolling updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Docker — Stop containers](https://docs.docker.com/reference/cli/docker/container/stop/)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
