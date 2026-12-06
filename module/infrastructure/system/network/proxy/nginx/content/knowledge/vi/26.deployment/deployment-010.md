# Readiness, liveness và thứ tự khởi động giữa proxy với ứng dụng

Nginx có thể khởi động thành công trong khi ứng dụng phía sau vẫn đang tải cấu hình, kết nối cơ sở dữ liệu hoặc làm nóng cache. Ngược lại, ứng dụng có thể vẫn khỏe nhưng Nginx chưa nạp được cấu hình mới hoặc chưa mở cổng phục vụ. Nếu chỉ kiểm tra tiến trình đang chạy, hệ thống có thể đưa traffic vào một thành phần chưa sẵn sàng; nếu dùng một health check quá sâu cho mọi mục đích, một sự cố phụ thuộc có thể khiến container liên tục bị khởi động lại.

Để vận hành ổn định, cần phân biệt **liveness** (tiến trình còn hoạt động), **readiness** (đã đủ điều kiện nhận traffic) và **startup** (đang trong giai đoạn khởi động). Đồng thời, phải hiểu thứ tự khởi động của systemd, Docker Compose hoặc Kubernetes chỉ giải quyết một phần bài toán. Nginx cần biết backend ở đâu và xử lý thế nào khi backend chưa sẵn sàng; load balancer hoặc orchestrator cần biết instance nào có thể nhận traffic.

Bài học này xây dựng mô hình health check theo từng lớp, cách tạo endpoint kiểm tra phù hợp, cách phối hợp thứ tự khởi động và cách xử lý backend chưa sẵn sàng khi Nginx làm reverse proxy.

## 1. Ba khái niệm health check

### 1.1. Liveness: tiến trình có còn hoạt động?

Liveness trả lời câu hỏi: **thành phần có còn chạy và có khả năng tiến triển không?**

Với Nginx, một phép kiểm tra liveness cơ bản có thể gửi HTTP request tới listener nội bộ và yêu cầu Nginx trả response tĩnh. Nếu Nginx không nhận kết nối hoặc không trả lời trong thời gian quy định, probe có thể đánh dấu tiến trình không khỏe.

Liveness không nên phụ thuộc vào database, Redis hoặc một backend bên ngoài nếu lỗi của các dependency đó không có nghĩa tiến trình Nginx đã bị treo. Nếu backend mất kết nối và liveness của Nginx cũng thất bại, orchestrator có thể liên tục restart Nginx dù restart không sửa được backend. Việc restart hàng loạt còn làm tăng tải và khiến sự cố lan rộng.

Với ứng dụng, endpoint liveness nên kiểm tra các điều kiện nội bộ cần thiết để process tiếp tục hoạt động, ví dụ event loop còn xử lý được hoặc worker không rơi vào trạng thái deadlock. Không nên gọi mọi dependency quan trọng từ liveness.

### 1.2. Readiness: có thể nhận traffic chưa?

Readiness trả lời câu hỏi: **thành phần đã sẵn sàng phục vụ loại request được giao chưa?**

Một ứng dụng có thể có process đang chạy nhưng chưa sẵn sàng vì:

- Chưa hoàn tất migration hoặc nạp cấu hình.
- Chưa mở listener HTTP.
- Chưa tạo connection pool tới dependency bắt buộc.
- Chưa nạp model, rule hoặc dữ liệu cần thiết.
- Đang ở chế độ drain để chuẩn bị dừng hoặc triển khai phiên bản mới.

Khi readiness thất bại, load balancer hoặc orchestrator nên ngừng gửi traffic mới tới instance đó. Tiến trình vẫn tiếp tục chạy để hoàn tất khởi động hoặc phục hồi.

Với Nginx, readiness có thể cần xác nhận Nginx đã mở listener và nạp cấu hình dự kiến. Nếu một Nginx instance chỉ có một backend cục bộ bắt buộc, readiness của toàn dịch vụ có thể cần xét trạng thái backend đó. Nếu Nginx phân phối traffic tới nhiều backend độc lập, một backend lỗi không nhất thiết làm toàn bộ Nginx mất readiness; các peer khỏe vẫn có thể phục vụ.

### 1.3. Startup: ứng dụng có đang khởi động hợp lệ không?

Startup probe bảo vệ ứng dụng có thời gian khởi động dài. Nó cho phép ứng dụng hoàn tất khởi tạo trong một khoảng thời gian được xác định trước khi liveness và readiness bắt đầu có hiệu lực.

Ví dụ, một ứng dụng cần 90 giây để nạp dữ liệu có thể bị liveness probe đánh dấu lỗi nếu probe bắt đầu quá sớm. Startup probe dành đủ thời gian cho giai đoạn đó. Sau khi startup thành công, hệ thống mới bắt đầu đánh giá liveness và readiness theo chu kỳ bình thường.

Startup không phải trạng thái khỏe lâu dài. Nếu startup không thành công trong ngân sách thời gian đã đặt, orchestrator có thể restart container theo chính sách.

### 1.4. So sánh ba loại probe

| Loại | Câu hỏi | Khi thất bại | Phạm vi kiểm tra phù hợp |
|---|---|---|---|
| Liveness | Process có còn hoạt động? | Có thể restart container/process | Tình trạng nội bộ của process |
| Readiness | Instance có thể nhận traffic? | Tạm ngừng gửi traffic tới instance | Listener, cấu hình và điều kiện phục vụ cần thiết |
| Startup | Khởi tạo đã hoàn tất chưa? | Restart nếu vượt ngân sách khởi động | Điều kiện kết thúc giai đoạn startup |

Không dùng một endpoint duy nhất cho cả ba nếu mỗi loại cần phản ứng khác nhau. Một endpoint /health chung thường không nói rõ lỗi cần restart process hay chỉ cần tạm rút instance khỏi load balancer.

## 2. Health check theo từng lớp trong kiến trúc Nginx

Một kiến trúc reverse proxy có ít nhất ba lớp cần quan sát riêng:

1. **Nginx process:** master/worker còn hoạt động và có thể nhận kết nối.
2. **Application instance:** backend đã khởi tạo và có thể phục vụ request.
3. **End-to-end service:** request từ client đi qua DNS, TLS, Nginx, backend và dependency cần thiết.

Sơ đồ:

~~~mermaid
flowchart TD
    C[Client hoặc Load Balancer] --> N[Nginx]
    N --> A1[Application instance A]
    N --> A2[Application instance B]
    A1 --> D[(Database / Dependency)]
    A2 --> D
    P1[Liveness probe] --> N
    P2[Readiness probe] --> N
    P3[Application readiness] --> A1
    P3 --> A2
    P4[Synthetic end-to-end check] --> C
~~~

### 2.1. Kiểm tra Nginx process

Một endpoint tĩnh do Nginx tự trả lời có thể xác nhận listener và worker đang xử lý HTTP request. Nó không gọi backend nên vẫn thành công khi ứng dụng tạm thời không sẵn sàng.

Ví dụ:

~~~nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /nginx-live {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    location = /nginx-ready {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    location / {
        return 404;
    }
}
~~~

Hai endpoint đang có cùng hành vi vì ví dụ này chỉ kiểm tra Nginx có thể trả response. Trong môi trường thật, readiness có thể được bổ sung điều kiện về release đã activate hoặc trạng thái cấu hình do hệ thống triển khai cung cấp. Không tạo một endpoint readiness luôn trả 200 rồi coi đó là bằng chứng mọi route và backend đều hoạt động.

Với máy chủ Linux độc lập, listener kiểm tra có thể chỉ bind loopback như ví dụ. Nếu probe chạy từ container khác hoặc từ Kubernetes kubelet, cần dùng địa chỉ mà probe thực sự có thể truy cập. Đặc biệt, Kubernetes HTTP probe thường gửi request tới Pod IP; listener chỉ bind 127.0.0.1 sẽ không nhận được request đó. Có thể bind một cổng nội bộ trên Pod interface, không khai báo cổng này trong Service công khai và giới hạn truy cập bằng NetworkPolicy hoặc firewall phù hợp.

### 2.2. Kiểm tra application readiness trực tiếp

Ứng dụng nên cung cấp endpoint readiness riêng, ví dụ /readyz. Endpoint này có thể xác nhận:

- Listener HTTP đã hoạt động.
- Cấu hình ứng dụng đã được nạp.
- Các connection pool bắt buộc đã sẵn sàng.
- Các dependency thiết yếu cho request đang phục vụ có thể truy cập.
- Ứng dụng không ở chế độ drain hoặc shutdown.

Nếu ứng dụng chỉ cần database cho một số tính năng không thiết yếu, cần cân nhắc chính sách. Đưa database vào readiness có thể khiến toàn bộ ứng dụng bị rút khỏi traffic khi database chập chờn, kể cả các route không cần database vẫn hoạt động. Readiness nên phản ánh khả năng phục vụ các request mà instance được giao, không phải mọi dependency tùy chọn.

Ví dụ response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":"ready"}
~~~

Khi ứng dụng chưa sẵn sàng, trả status không thành công như 503:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"status":"starting"}
~~~

Không trả 200 chỉ vì process đã mở cổng. Nếu readiness cần kiểm tra dependency, hãy đặt timeout ngắn, giới hạn số lần kiểm tra và tránh để probe tự tạo tải lớn lên dependency.

### 2.3. Kiểm tra end-to-end

Một synthetic check từ bên ngoài có thể gọi hostname thật qua DNS, TLS, Nginx và backend. Nó xác nhận luồng người dùng thực tế, nhưng không nên được dùng làm liveness probe cho từng container.

Ví dụ:

~~~bash
curl -fsS https://app.example.com/health/synthetic
~~~

Endpoint synthetic nên kiểm tra một hành vi đại diện và có kiểm soát. Không thực hiện giao dịch thật, gửi email, tạo đơn hàng hoặc ghi dữ liệu mỗi lần probe. Có thể dùng một request chỉ đọc hoặc một giao dịch thử nghiệm có thể dọn dẹp an toàn.

Nếu synthetic check thất bại, có thể cần điều tra DNS, certificate, load balancer, Nginx, backend hoặc dependency. Nó cho biết người dùng có thể đang bị ảnh hưởng nhưng không tự xác định lớp gây lỗi.

## 3. Nginx xử lý backend chưa sẵn sàng như thế nào?

Nginx không tự động biết ứng dụng đã hoàn tất khởi động chỉ vì upstream được khai báo trong cấu hình. Nếu backend chưa listen hoặc từ chối kết nối, Nginx có thể trả 502. Nếu backend nhận kết nối nhưng không phản hồi đúng thời gian, Nginx có thể trả 504.

Cần phân biệt **health check của ứng dụng** với **cơ chế chọn peer upstream**.

### 3.1. Passive health checks trong NGINX Open Source

NGINX Open Source có thể theo dõi lỗi phát sinh trong các request thật và tạm xem một peer là không khả dụng dựa trên **max_fails** và **fail_timeout**.

Ví dụ:

~~~nginx
upstream app_backend {
    server 10.0.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:8080 max_fails=2 fail_timeout=10s;
}

server {
    listen 8080;
    server_name app.internal;

    location / {
        proxy_pass http://app_backend;
        proxy_connect_timeout 2s;
        proxy_read_timeout 15s;
        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
    }
}
~~~

- **max_fails=2** quy định số lần thử không thành công trong khoảng fail_timeout trước khi peer bị xem là không khả dụng.
- **fail_timeout=10s** vừa xác định khoảng thời gian đếm lỗi vừa là khoảng thời gian peer được xem là không khả dụng sau khi đạt ngưỡng.
- **proxy_next_upstream** xác định các điều kiện Nginx có thể thử peer khác.
- **proxy_next_upstream_tries** giới hạn số lần thử peer.

Các giá trị chỉ là ví dụ. Cần chọn theo latency và đặc tính của backend. Mặc định của max_fails thường là 1 và fail_timeout là 10 giây. Nếu upstream group chỉ có một server, các tham số max_fails và fail_timeout không có tác dụng loại peer đó khỏi group.

Đây là **passive health checking**: Nginx học từ lỗi của traffic thật. Nó không gửi probe định kỳ tới mọi backend để xác nhận readiness trước khi nhận request. Nếu backend vừa khởi động lại, một số request đầu có thể thất bại trước khi trạng thái peer được cập nhật.

Cần đặc biệt thận trọng với retry. Nginx không mặc định gửi lại request không idempotent như POST sau khi request đã được gửi tới upstream, trừ khi cấu hình cho phép rõ bằng tham số **non_idempotent**. Không bật retry tùy tiện vì backend có thể đã thực hiện tác vụ nhưng response bị mất; gửi lại có thể tạo giao dịch trùng lặp.

### 3.2. Active health checks trong NGINX Plus

NGINX Plus hỗ trợ active health checks qua directive **health_check** trong context phù hợp. Nginx có thể gửi request kiểm tra tới peer theo chu kỳ và đánh dấu peer không khỏe theo kết quả probe.

Ví dụ minh họa:

~~~nginx
upstream app_backend {
    zone app_backend 64k;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

server {
    listen 8080;

    location / {
        proxy_pass http://app_backend;
        health_check uri=/readyz interval=5s fails=2 passes=2;
    }
}
~~~

Ví dụ này dành cho NGINX Plus; directive health_check không có trong NGINX Open Source mặc định. Cần kiểm tra cú pháp và các tham số được hỗ trợ theo phiên bản NGINX Plus. Endpoint /readyz ở backend phải phản ánh khả năng phục vụ thực tế và không thực hiện tác vụ gây side effect.

Active health check giúp phát hiện peer lỗi ngay cả khi không có client request đi qua peer đó. Tuy nhiên, nó vẫn cần timeout, interval và ngưỡng fail/pass phù hợp. Probe quá dày có thể tạo tải; probe quá thưa làm phát hiện lỗi chậm. Một endpoint health check trả 200 nhưng không kiểm tra điều kiện phục vụ cần thiết sẽ tạo false positive.

### 3.3. Health check không thay thế readiness của orchestrator

Nginx Plus có thể đánh dấu peer upstream không khỏe, nhưng điều đó không tự động cập nhật trạng thái Pod hoặc container ở Kubernetes. Ngược lại, Kubernetes readiness có thể rút Pod khỏi Service endpoints, trong khi Nginx sử dụng DNS hoặc danh sách peer tĩnh có thể chưa cập nhật địa chỉ.

Cần xác định một nguồn sự thật cho service discovery:

- Kubernetes Service/DNS hoặc endpoint discovery.
- DNS động và resolver phù hợp.
- Danh sách peer được cập nhật qua control plane.
- NGINX Plus API hoặc hệ thống quản lý upstream.
- Load balancer bên ngoài có health check riêng.

Không để các lớp cùng quản lý peer theo những danh sách không đồng bộ. Kiểm tra DNS TTL, thời gian cache DNS và cách Nginx cập nhật địa chỉ upstream theo phiên bản đang dùng.

## 4. Thứ tự khởi động trên máy chủ dùng systemd

Trên một máy Linux, systemd có thể điều phối service ứng dụng và Nginx. Tuy nhiên, cần hiểu rõ **thứ tự start** khác với **readiness của ứng dụng**.

### 4.1. After và Wants không phải health check

Ví dụ drop-in cho Nginx:

~~~ini
[Unit]
Wants=network-online.target app.service
After=network-online.target app.service
~~~

- **Wants=** yêu cầu systemd kéo các unit được chỉ định vào cùng transaction khởi động.
- **After=** sắp xếp thứ tự: Nginx được start sau khi các unit được liệt kê đã đi tới trạng thái start job hoàn tất.
- network-online.target chỉ hữu ích khi hệ thống có dịch vụ wait-online tương ứng được bật và cấu hình đúng.

Nếu app service dùng **Type=simple**, systemd thường xem service đã bắt đầu ngay sau khi process được tạo. Điều này không chứng minh app đã mở listener hoặc kết nối database xong. Nếu app hỗ trợ **Type=notify** và gửi **READY=1** qua sd_notify sau khi hoàn tất khởi tạo, systemd có thể biết thời điểm app thực sự sẵn sàng.

Ví dụ service ứng dụng hỗ trợ notify:

~~~ini
[Unit]
Description=Application backend
After=network.target

[Service]
Type=notify
NotifyAccess=main
ExecStart=/opt/app/bin/server
TimeoutStartSec=120
Restart=on-failure

[Install]
WantedBy=multi-user.target
~~~

Ứng dụng phải thực sự gửi thông báo READY=1; chỉ khai báo Type=notify mà ứng dụng không gửi notify sẽ khiến service không hoàn tất giai đoạn startup đúng cách.

### 4.2. Khi nào dùng Requires?

Nếu Nginx chỉ có ý nghĩa khi app service cùng máy phải hoạt động, có thể dùng:

~~~ini
[Unit]
Requires=app.service
After=app.service
~~~

**Requires=** tạo dependency mạnh hơn Wants=. Nó có thể làm Nginx không khởi động nếu app service không thể được kích hoạt và có thể gắn vòng đời hai service chặt hơn tùy quan hệ stop/restart. Chỉ dùng khi đó là chính sách mong muốn.

Nếu Nginx cần khởi động để phục vụ static content, health endpoint hoặc trả trang bảo trì trong khi backend chưa hoạt động, không nên tạo dependency cứng khiến Nginx không thể chạy. Trong trường hợp này, để Nginx start độc lập, readiness của dịch vụ tổng thể được quản lý ở load balancer hoặc hệ thống giám sát.

### 4.3. Kiểm tra unit và thứ tự thực tế

Các lệnh hữu ích:

~~~bash
systemctl cat nginx
systemctl cat app.service
systemctl show nginx -p After -p Wants -p Requires
systemctl status nginx app.service
journalctl -u nginx -u app.service -b
~~~

systemctl cat cho biết unit chính và drop-in. systemctl show giúp xem dependency đã được systemd nạp. journalctl cho phép đối chiếu thời gian khởi động của hai service.

Không dùng **sleep 30** như một readiness check. Thời gian cố định có thể quá ngắn khi máy bận và quá dài khi app khởi động nhanh. Nếu cần chờ readiness, dùng Type=notify, một readiness gate có timeout rõ ràng hoặc để load balancer chỉ gửi traffic sau khi probe thành công.

## 5. Thứ tự khởi động với Docker Compose

Docker Compose có thể dùng **healthcheck** để xác định trạng thái healthy của service và **depends_on** dạng dài với điều kiện **service_healthy** để chờ dependency đạt trạng thái đó trước khi khởi động service phụ thuộc.

Ví dụ:

~~~yaml
services:
  app:
    image: example/app:1.4.0
    expose:
      - "8080"
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://127.0.0.1:8080/readyz"]
      interval: 5s
      timeout: 2s
      retries: 12
      start_period: 20s

  nginx:
    image: nginx:stable
    ports:
      - "80:80"
    depends_on:
      app:
        condition: service_healthy
~~~

Trong ví dụ:

- Health check chạy bên trong container app và gọi loopback của chính container đó.
- Compose đợi app đạt trạng thái healthy trước khi khởi động container Nginx phụ thuộc.
- Nginx có thể dùng DNS/service name app:8080 trên mạng Compose để proxy tới app.

Lệnh curl phải tồn tại trong image app. Nếu image tối giản không có curl, dùng công cụ health check có sẵn hoặc một binary nhỏ chuyên dụng. Không giả định host có curl nghĩa là container cũng có.

depends_on dạng ngắn chủ yếu bảo đảm thứ tự khởi động, không đợi ứng dụng healthy. Điều kiện service_healthy cần healthcheck được khai báo và được hỗ trợ bởi phiên bản Compose đang dùng. Không giả định mọi chế độ triển khai khác, chẳng hạn Swarm stack, có cùng hành vi với Docker Compose.

Compose kiểm tra trạng thái lúc khởi động không thay thế giám sát liên tục. Nếu app trở nên unhealthy sau khi Nginx đã chạy, Nginx vẫn có thể tiếp tục nhận request và trả lỗi upstream. Cần có monitoring, restart policy phù hợp và readiness/load balancing cho toàn dịch vụ.

## 6. Readiness và liveness trong Kubernetes

Kubernetes cung cấp ba loại probe cho container:

- **startupProbe:** cho phép ứng dụng có thời gian khởi động.
- **readinessProbe:** quyết định container/Pod có sẵn sàng nhận traffic qua Service hay không.
- **livenessProbe:** xác định container có cần được restart hay không.

### 6.1. Ví dụ Pod gồm Nginx sidecar và application

Ví dụ sau minh họa một Pod có Nginx và ứng dụng chạy trong hai container. Nginx proxy tới app qua loopback vì hai container cùng chia sẻ network namespace của Pod.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: app-with-nginx
  labels:
    app: app-with-nginx
spec:
  containers:
    - name: nginx
      image: nginx:stable
      ports:
        - name: http
          containerPort: 80
        - name: probe
          containerPort: 8081
      readinessProbe:
        httpGet:
          path: /nginx-ready
          port: probe
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 2
      livenessProbe:
        httpGet:
          path: /nginx-live
          port: probe
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3

    - name: app
      image: example/app:1.4.0
      ports:
        - name: app-http
          containerPort: 8080
      startupProbe:
        httpGet:
          path: /startupz
          port: app-http
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 24
      readinessProbe:
        httpGet:
          path: /readyz
          port: app-http
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 2
        successThreshold: 2
      livenessProbe:
        httpGet:
          path: /livez
          port: app-http
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
~~~

Trong cấu hình này:

- Nginx readiness chỉ kiểm tra listener nội bộ và khả năng trả response.
- App startup probe cho phép khoảng 120 giây theo chu kỳ và failure threshold đã đặt, chưa tính các yếu tố scheduling/timeout.
- App readiness kiểm tra ứng dụng có thể phục vụ traffic.
- App liveness chỉ kiểm tra process có còn hoạt động.

Một Pod chỉ được xem là Ready khi các container bắt buộc trong Pod đều Ready. Khi app chưa ready, Pod không được Service chọn làm endpoint phục vụ traffic mới. Liveness của Nginx vẫn có thể thành công trong lúc app chưa ready; điều này giúp tránh restart Nginx không cần thiết.

### 6.2. Listener probe phải truy cập được từ kubelet

Kubernetes HTTP probe gửi request tới địa chỉ Pod và cổng đã khai báo. Nếu Nginx health listener chỉ bind 127.0.0.1:8081, kubelet thường không thể truy cập qua Pod IP.

Ví dụ server block cho probe:

~~~nginx
server {
    listen 8081;
    server_name _;

    location = /nginx-live {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    location = /nginx-ready {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    location / {
        return 404;
    }
}
~~~

Cổng 8081 không cần khai báo trong Kubernetes Service công khai. Có thể giới hạn truy cập bằng NetworkPolicy phù hợp với cách triển khai và nguồn probe của cluster. Không giả định HTTP probe từ kubelet có source IP là 127.0.0.1.

Nếu dùng exec probe chạy bên trong container, lệnh có thể gọi loopback, nhưng image cần có công cụ kiểm tra. Lựa chọn HTTP probe hay exec probe phải phù hợp với image, network và chính sách bảo mật.

### 6.3. Thiết kế ngưỡng và thời gian probe

Các trường thường dùng:

| Trường | Ý nghĩa |
|---|---|
| initialDelaySeconds | Thời gian chờ trước lần probe đầu tiên khi không có startup probe |
| periodSeconds | Khoảng thời gian giữa các lần probe |
| timeoutSeconds | Thời gian tối đa chờ một lần probe |
| failureThreshold | Số lần thất bại liên tiếp trước khi coi probe thất bại |
| successThreshold | Số lần thành công liên tiếp để khôi phục trạng thái; readiness có thể dùng giá trị lớn hơn 1 |

Nếu có startup probe, liveness và readiness probe chưa được chạy cho tới khi startup probe thành công. Ngân sách khởi động gần đúng có thể ước lượng bằng failureThreshold nhân periodSeconds; timeout và thời điểm bắt đầu thực tế cũng ảnh hưởng thời gian tổng.

Chọn thông số theo dữ liệu khởi động thực tế:

- periodSeconds không nên quá ngắn nếu endpoint health check tốn tài nguyên.
- timeoutSeconds cần đủ cho thời gian phản hồi bình thường, nhưng không nên kéo dài vô hạn.
- failureThreshold cần chịu được dao động ngắn mà vẫn phát hiện lỗi trong thời gian chấp nhận được.
- successThreshold lớn hơn 1 cho readiness giúp tránh đưa instance trở lại traffic chỉ sau một lần probe thành công thoáng qua.
- Startup budget phải đủ cho cold start, tải dữ liệu và thời gian phục hồi bình thường.

Liveness và startup probe thường dùng successThreshold: 1; readiness có thể đặt cao hơn. Không sao chép thông số từ ứng dụng khác nếu thời gian khởi động và hành vi của service khác nhau.

## 7. Tránh health check gây sự cố dây chuyền

### 7.1. Không đưa mọi dependency vào liveness

Giả sử Nginx và ứng dụng đang chạy, nhưng database tạm thời không phản hồi. Nếu liveness của app gọi database và thất bại, Kubernetes có thể restart app liên tục. Nhiều replica cùng restart sẽ làm mất connection pool, tăng tải khởi tạo và khiến database càng khó phục hồi.

Hãy phân chia:

- **Liveness:** kiểm tra process có thể tiếp tục hoạt động.
- **Readiness:** kiểm tra các điều kiện thiết yếu để nhận traffic.
- **Dependency monitoring:** theo dõi database, queue, cache và dịch vụ bên ngoài riêng.
- **Synthetic check:** kiểm tra luồng người dùng qua nhiều lớp.

Nếu database là bắt buộc cho mọi request của service, readiness có thể phản ánh trạng thái đó. Nhưng khi dependency chập chờn, nên có timeout và circuit breaker ở ứng dụng để giảm tải thay vì liên tục restart.

### 7.2. Không để probe tự tạo tải lớn

Một endpoint health check không nên thực hiện truy vấn nặng, gọi nhiều dịch vụ hoặc tải toàn bộ dữ liệu. Với tần suất probe cao và nhiều replica, các phép kiểm tra này có thể trở thành nguồn tải đáng kể.

Thiết kế tốt thường dùng:

- Kiểm tra listener hoặc trạng thái nội bộ nhanh.
- Kiểm tra dependency quan trọng bằng thao tác nhẹ và timeout ngắn.
- Cache kết quả kiểm tra dependency trong một khoảng ngắn nếu phù hợp.
- Tách kiểm tra sâu phục vụ monitoring khỏi probe dùng để restart.
- Không ghi access log cho probe tần suất cao nếu không cần, nhưng giữ metric hoặc log riêng để theo dõi probe.

### 7.3. Tránh vòng lặp phụ thuộc

Một số thiết kế tạo ra vòng lặp:

1. Nginx readiness gọi /readyz qua chính Nginx.
2. /readyz lại được proxy tới backend.
3. Backend readiness gọi một endpoint đi qua Nginx.
4. Probe chỉ thành công nếu mọi thành phần cùng thành công, nhưng không biết thành phần nào cần khởi động trước.

Hãy gọi trực tiếp endpoint của lớp cần kiểm tra. Nginx probe kiểm tra Nginx; app probe kiểm tra app; synthetic check kiểm tra toàn luồng. Tránh dùng một route public qua proxy làm liveness cho tất cả container.

## 8. Điều gì xảy ra khi ứng dụng khởi động chậm hoặc backend mất kết nối?

| Tình huống | Liveness | Readiness | Hành động phù hợp |
|---|---|---|---|
| App đang nạp dữ liệu lần đầu | Chưa đánh giá cho tới khi startup probe thành công | Chưa ready | Cho startup đủ thời gian; không gửi traffic sớm |
| App process chạy nhưng DB bắt buộc chưa sẵn sàng | Thường vẫn thành công nếu process khỏe | Có thể thất bại theo chính sách phục vụ | Giữ instance khỏi traffic; theo dõi DB riêng |
| Một peer upstream lỗi nhưng peer khác khỏe | Nginx vẫn sống | Nginx có thể vẫn ready | Đánh dấu peer lỗi và tiếp tục phục vụ qua peer khỏe |
| Tất cả backend đều lỗi | Nginx vẫn có thể sống | Có thể cần rút Nginx khỏi traffic nếu không phục vụ được route bắt buộc | Cảnh báo upstream; readiness theo chính sách dịch vụ |
| Nginx worker bị treo | Có thể thất bại | Thất bại | Restart hoặc khôi phục Nginx theo supervisor |
| Cấu hình mới sai nhưng Nginx reload bị từ chối | Process cũ có thể vẫn sống | Endpoint tĩnh có thể vẫn thành công | Pipeline phải kiểm tra config/release; không dựa riêng probe |
| Client bên ngoài không tới được do DNS hoặc load balancer lỗi | Probe nội bộ có thể thành công | Probe nội bộ có thể thành công | Synthetic check và monitoring ở lớp ngoài |

Một điểm quan trọng: Nginx có thể từ chối reload cấu hình mới nhưng tiếp tục chạy cấu hình cũ. Khi đó endpoint liveness và readiness tĩnh vẫn trả 200. Để xác minh đúng release, pipeline cần kiểm tra nginx -t, kết quả reload, release marker hoặc thông tin deployment ngoài probe đơn giản.

### 8.1. Khi tất cả upstream đều chưa sẵn sàng

Nếu Nginx được khởi động trước app, các request đến trong khoảng thời gian backend chưa listen có thể nhận 502. Có thể giảm ảnh hưởng bằng cách:

- Chưa đưa Nginx vào load balancer cho tới khi app readiness thành công.
- Cho app tự cung cấp readiness endpoint.
- Dùng upstream service discovery thay vì hard-code địa chỉ thay đổi liên tục.
- Dùng active health check nếu edition hỗ trợ và cần phát hiện peer chủ động.
- Dùng trang bảo trì hoặc response có kiểm soát cho route cần thiết.
- Cấu hình timeout hợp lý để không giữ request quá lâu khi backend chưa sẵn sàng.

Không dùng proxy_next_upstream để retry vô hạn. Retry phải có giới hạn và cân nhắc tính idempotent của request.

## 9. Quy trình khởi động và shutdown có kiểm soát

Một quy trình khởi động thường gồm:

1. Hệ điều hành khởi tạo network và mount cần thiết.
2. Secret/certificate và cấu hình được cung cấp.
3. Ứng dụng khởi động và hoàn tất startup.
4. Ứng dụng báo readiness thành công.
5. Nginx khởi động hoặc được phép nhận traffic.
6. Load balancer/orchestrator đưa instance vào pool.
7. Monitoring theo dõi lỗi, latency và dependency.

Nếu Nginx cần chạy độc lập để phục vụ nhiều backend, có thể khởi động Nginx trước nhưng giữ instance ngoài pool traffic cho tới khi các điều kiện readiness cần thiết đạt yêu cầu.

### 9.1. Shutdown và connection draining

Khi triển khai hoặc dừng service, thứ tự cũng quan trọng:

1. Đánh dấu instance không còn nhận traffic mới bằng readiness hoặc load balancer control plane.
2. Chờ load balancer ngừng gửi request mới và drain kết nối theo timeout đã định.
3. Gửi tín hiệu graceful shutdown/reload phù hợp cho Nginx.
4. Cho worker xử lý request đang tồn tại trong giới hạn thời gian.
5. Dừng ứng dụng sau khi Nginx không còn cần backend cho request đang xử lý.
6. Xác nhận process đã thoát và không còn request bị cắt ngoài dự kiến.

Nginx có cơ chế graceful shutdown worker khi nhận tín hiệu phù hợp; thời gian drain cần phối hợp với timeout ở load balancer, client và ứng dụng. Với WebSocket hoặc kết nối streaming dài, drain có thể cần chính sách riêng vì kết nối không kết thúc nhanh như HTTP request thông thường.

### 9.2. Timeout phải nhất quán giữa các lớp

Ví dụ, nếu load balancer đóng kết nối sau 30 giây nhưng ứng dụng có thể cần 60 giây để hoàn tất request, client có thể mất response dù backend vẫn đang làm việc. Nếu orchestrator chỉ chờ 5 giây trước khi kill container, worker đang drain có thể bị dừng sớm.

Lập bảng timeout:

| Lớp | Tham số cần xem |
|---|---|
| Client | Request timeout, retry policy |
| External load balancer | Idle timeout, connection draining |
| Nginx | proxy_connect_timeout, proxy_send_timeout, proxy_read_timeout, graceful shutdown |
| Application | Request deadline, shutdown grace period |
| Orchestrator | terminationGracePeriodSeconds, readiness transition |

Chọn thứ tự timeout dựa trên thời gian xử lý tối đa được phép và hành vi giao thức. Không tăng mọi timeout cùng lúc vì điều đó có thể giữ kết nối và tài nguyên quá lâu.

## 10. Chẩn đoán lỗi readiness, liveness và startup

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Container restart liên tục khi DB lỗi | Liveness phụ thuộc DB | Tách liveness khỏi dependency và xem probe event |
| Pod Running nhưng không Ready | App readiness thất bại hoặc một container sidecar chưa ready | Xem từng container condition và endpoint readiness |
| Nginx trả 502 ngay sau khi khởi động | Backend chưa listen hoặc service discovery chưa cập nhật | Kiểm tra app startup, DNS, upstream và error log |
| Nginx liveness thành công nhưng API lỗi | Probe chỉ kiểm tra response tĩnh của Nginx | Kiểm tra app readiness và synthetic route riêng |
| Kubernetes probe timeout | Listener bind sai interface, port/path sai hoặc endpoint quá chậm | Thử từ Pod IP và kiểm tra probe events |
| Compose khởi động Nginx trước app | Dùng depends_on dạng ngắn hoặc app chưa có healthcheck | Dùng condition service_healthy và xác nhận Compose version |
| systemd After nhưng app vẫn chưa sẵn sàng | App dùng Type=simple và process chưa hoàn tất startup | Dùng Type=notify hoặc readiness gate có timeout |
| Nginx Plus loại peer khỏe | Health URI không phù hợp, timeout hoặc ngưỡng quá nhạy | Kiểm tra API peer state, health check log và endpoint |
| Nginx OSS vẫn gửi request tới backend lỗi | Passive health chưa có đủ request lỗi hoặc chỉ có một peer | Kiểm tra max_fails, fail_timeout và giới hạn của upstream group |
| Reload lỗi nhưng readiness vẫn 200 | Probe chỉ kiểm tra process, worker cũ vẫn phục vụ | Kiểm tra nginx -t, reload result và release ID |

### 10.1. Các lệnh kiểm tra

Kiểm tra Nginx:

~~~bash
sudo nginx -t
sudo systemctl status nginx
sudo journalctl -u nginx -b --no-pager
curl -i http://127.0.0.1:8081/nginx-live
curl -i http://127.0.0.1:8081/nginx-ready
~~~

Kiểm tra backend trực tiếp từ host:

~~~bash
curl -i --max-time 2 http://127.0.0.1:8080/readyz
~~~

Thay địa chỉ và port bằng listener thực tế. Nếu backend chạy trong container, kiểm tra từ network namespace phù hợp; loopback của host không nhất thiết là loopback của container.

Kiểm tra Kubernetes:

~~~bash
kubectl get pods
kubectl describe pod app-with-nginx
kubectl get endpointslices
kubectl logs app-with-nginx -c nginx
kubectl logs app-with-nginx -c app
~~~

describe pod hiển thị probe event, trạng thái container và lý do restart. EndpointSlice giúp xác định Pod nào đang được Service chọn. Nếu Pod Running nhưng không Ready, kiểm tra readiness của từng container và endpoint tương ứng.

Kiểm tra Docker Compose:

~~~bash
docker compose ps
docker inspect --format '{{json .State.Health}}' CONTAINER_NAME
docker compose logs app nginx
~~~

Thay CONTAINER_NAME bằng tên container thực tế. Xem health status và log của app trước khi điều tra Nginx.

## 11. Bài thực hành: điều phối Nginx và ứng dụng khởi động đúng thứ tự

**Tình huống:** Một máy chủ chạy Nginx reverse proxy và ứng dụng web. Ứng dụng cần thời gian khởi động để nạp cấu hình và tạo connection pool. Trong thời gian đó, Nginx không nên được đưa vào load balancer như một instance đã sẵn sàng. Khi ứng dụng gặp lỗi tạm thời, hệ thống không được restart Nginx liên tục.

**Thực hiện:**

1. Xác định process nào cần liveness, thành phần nào cần readiness và ứng dụng cần bao lâu để startup.
2. Tạo endpoint /livez trong ứng dụng chỉ kiểm tra trạng thái process.
3. Tạo endpoint /readyz kiểm tra các điều kiện tối thiểu để nhận traffic; trả 503 khi chưa sẵn sàng.
4. Cấu hình Nginx có listener kiểm tra nội bộ /nginx-live và /nginx-ready, không đưa listener này vào public Service.
5. Cấu hình upstream tới app; xác định timeout, passive failure và retry phù hợp với tính idempotent của request.
6. Nếu dùng systemd, kiểm tra After, Wants, Requires và Type của app service. Chỉ dùng Type=notify nếu app thực sự gửi READY=1.
7. Nếu dùng Docker Compose, cấu hình healthcheck cho app và depends_on.condition: service_healthy cho Nginx.
8. Nếu dùng Kubernetes, cấu hình startupProbe, readinessProbe và livenessProbe riêng; xác nhận probe có thể truy cập đúng interface và port.
9. Khởi động Nginx trước khi app sẵn sàng trong staging; quan sát status 502 và xác nhận load balancer chưa gửi traffic người dùng tới instance.
10. Cho app hoàn tất startup; xác nhận readiness thành công và instance được đưa vào pool.
11. Tạm dừng database hoặc backend thử nghiệm; xác nhận liveness vẫn thành công nếu process còn hoạt động, trong khi readiness phản ánh đúng chính sách phục vụ.
12. Khôi phục dependency; xác nhận readiness trở lại và traffic được đưa vào bình thường.
13. Dừng hoặc restart app có kiểm soát; kiểm tra Nginx xử lý kết nối hiện tại, log và drain.
14. Ghi lại probe interval, timeout, failure threshold, startup budget và các điều kiện readiness đã chọn.

Ví dụ endpoint nội bộ Nginx:

~~~nginx
server {
    listen 8081;
    server_name _;

    location = /nginx-live {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    location = /nginx-ready {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }
}
~~~

Ví dụ cấu hình upstream cho hai backend:

~~~nginx
upstream app_backend {
    server 10.0.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:8080 max_fails=2 fail_timeout=10s;
}

server {
    listen 80;
    server_name app.example.com;

    location / {
        proxy_pass http://app_backend;
        proxy_connect_timeout 2s;
        proxy_read_timeout 15s;
        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
    }
}
~~~

Hai cấu hình trên chỉ là ví dụ. Trong Kubernetes, listener probe phải bind trên địa chỉ Pod có thể được kubelet truy cập; trong môi trường host có thể chỉ bind loopback. Cấu hình readiness cần phù hợp kiến trúc và không được hiểu nhầm response tĩnh của Nginx là bằng chứng backend đã sẵn sàng.

**Tiêu chí hoàn thành:**

- Phân biệt được startup, liveness và readiness.
- Tạo được endpoint riêng cho Nginx và ứng dụng.
- Giải thích được vì sao liveness không nên phụ thuộc mọi backend.
- Cấu hình được thứ tự khởi động phù hợp với systemd hoặc Compose/Kubernetes.
- Giải thích được sự khác nhau giữa ordering và readiness.
- Phân biệt passive health checks của NGINX Open Source với active health checks của NGINX Plus.
- Chọn được timeout và ngưỡng probe theo thời gian khởi động thực tế.
- Kiểm tra được hành vi khi backend chưa sẵn sàng và khi dependency phục hồi.
- Có kế hoạch drain và shutdown để hạn chế request bị cắt.

## 12. Câu hỏi tự kiểm tra

1. Liveness khác readiness ở hành động mà hệ thống thực hiện khi probe thất bại như thế nào?
2. Vì sao startup probe hữu ích với ứng dụng khởi động chậm?
3. Vì sao liveness của Nginx không nên thất bại chỉ vì một backend tạm thời mất kết nối?
4. Một endpoint readiness của ứng dụng nên kiểm tra những điều kiện nào?
5. Vì sao response tĩnh 200 từ Nginx không chứng minh backend đã sẵn sàng?
6. After= trong systemd có bảo đảm app đã sẵn sàng nhận request không?
7. Type=notify cần điều kiện gì để systemd biết app đã hoàn tất startup?
8. Docker Compose depends_on dạng ngắn khác condition: service_healthy như thế nào?
9. Kubernetes xử lý traffic tới Pod khi readiness thất bại ra sao?
10. NGINX Open Source passive health check phát hiện peer lỗi bằng cách nào?
11. Vì sao retry request POST có thể gây side effect trùng lặp?
12. Khi nào nên dùng synthetic end-to-end check thay vì liveness probe?
13. Vì sao phải phối hợp readiness, connection draining và termination grace period khi shutdown?

Readiness, liveness và startup mô tả ba trạng thái khác nhau của một service. Hãy kiểm tra từng lớp theo đúng mục tiêu, để Nginx có thể tiếp tục hoạt động khi backend tạm thời lỗi, ứng dụng chỉ nhận traffic sau khi thực sự sẵn sàng và orchestrator chỉ restart process khi process không còn khả năng phục hồi. Kết hợp health endpoint, thứ tự khởi động, upstream failure handling và connection draining để triển khai proxy cùng ứng dụng một cách có kiểm soát.
