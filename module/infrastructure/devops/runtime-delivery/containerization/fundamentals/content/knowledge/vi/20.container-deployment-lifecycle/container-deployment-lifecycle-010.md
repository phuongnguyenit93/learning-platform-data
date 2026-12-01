# Thay thế phiên bản trên một host và nhận diện khoảng gián đoạn dịch vụ

Trong chương **Vòng đời triển khai và cập nhật ứng dụng an toàn**, bài học này giải thích cách thay một phiên bản ứng dụng bằng phiên bản mới trên cùng một máy chủ và cách xác định khoảng thời gian dịch vụ không đáp ứng yêu cầu. Trên một host, giới hạn về cổng, CPU, RAM, storage và số instance khiến chiến lược thay thế ảnh hưởng trực tiếp đến downtime. Cần phân biệt thay container theo kiểu dừng trước rồi chạy mới với cách chạy song song hai phiên bản và chuyển traffic qua reverse proxy.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi cập nhật trên một host, mục tiêu là kiểm soát thời điểm ngừng nhận traffic, giữ dữ liệu cần thiết, xác minh phiên bản mới và có đường quay lui rõ ràng.

## 1. Thế nào là thay thế phiên bản trên một host?

Thay thế phiên bản là đưa một image/configuration mới vào hoạt động trên host đang chạy phiên bản cũ. Quy trình thường bao gồm:

1. Chuẩn bị image và cấu hình phiên bản mới.
2. Kiểm tra tài nguyên, port, network, volume và dependency.
3. Dừng hoặc rút phiên bản cũ khỏi traffic theo chiến lược đã chọn.
4. Tạo và khởi động container mới.
5. Chờ ứng dụng sẵn sàng, kiểm tra request và dependency.
6. Chuyển traffic hoàn toàn sang phiên bản mới.
7. Giữ khả năng rollback và chỉ dọn phiên bản cũ khi đã xác nhận ổn định.

Trên một host, các container dùng chung kernel và cạnh tranh tài nguyên của cùng máy. Chạy song song phiên bản cũ và mới có thể giảm khoảng gián đoạn, nhưng cần thêm RAM/CPU, port hoặc network routing riêng và dữ liệu phải tương thích với cả hai phiên bản.

## 2. Nhận diện downtime bằng một mốc đo rõ ràng

Downtime của dịch vụ là khoảng thời gian mà một client đại diện không thể hoàn tất thao tác quan trọng theo hợp đồng dịch vụ. Container có thể đang `Up` nhưng API trả lỗi; ngược lại, container cũ đã dừng nhưng reverse proxy vẫn có thể phục vụ request qua phiên bản mới. Vì vậy, không dùng riêng trạng thái container để đo downtime.

Với một phép kiểm tra định kỳ, có thể định nghĩa:

- `t_last_success`: thời điểm cuối cùng client nhận được response thành công từ phiên bản đang phục vụ.
- `t_first_success`: thời điểm đầu tiên client nhận được response thành công ổn định từ phiên bản mới sau khi thay thế.
- `observed_gap = t_first_success - t_last_success`.

Đây là khoảng gián đoạn quan sát được từ client. Nếu probe chạy mỗi 1 giây, độ chính xác của hai mốc bị giới hạn bởi chu kỳ kiểm tra và timeout. Nên đo từ nhiều góc nhìn: health/readiness endpoint, request nghiệp vụ tổng hợp, log reverse proxy và metric lỗi/latency.

### 2.1. Các khoảng thời gian tạo nên downtime

Với quy trình stop-first, khoảng gián đoạn có thể gồm:

```text
T_gap ≈ T_stop_old + T_create_start_new + T_ready_new + T_route
```

Đây là mô hình ước lượng khi các bước diễn ra tuần tự và không có instance dự phòng. Trong thực tế, một số bước có thể được chuẩn bị trước hoặc chồng lấn; cần đo thay vì coi công thức là SLA cố định.

| Thành phần | Nội dung | Cách giảm thời gian |
|---|---|---|
| Dừng phiên bản cũ | Ngừng nhận request, drain và kết thúc process | Graceful shutdown, timeout phù hợp |
| Tạo/khởi động phiên bản mới | Create container, mount, network và start process | Pull image trước, chuẩn bị config/volume, giảm startup work |
| Chờ readiness | App warm-up, kết nối dependency, nạp dữ liệu | Tối ưu startup, health check đúng mục đích |
| Chuyển traffic | Proxy/load balancer cập nhật upstream | Dùng routing switch nhanh, kiểm tra cấu hình trước |
| Client recovery | Retry request an toàn sau lỗi tạm thời | Timeout, retry có backoff và idempotency |

### 2.2. Planned downtime và failed deployment

Planned downtime là khoảng gián đoạn được dự kiến và thông báo trong kế hoạch bảo trì. Failed deployment là tình huống phiên bản mới không đạt readiness hoặc lỗi sau khi nhận traffic, buộc operator phải rollback/forward-fix. Cả hai đều ảnh hưởng availability nhưng cần được ghi nhận riêng để phân tích nguyên nhân.

## 3. Stop-first: dừng phiên bản cũ rồi chạy phiên bản mới

Đây là chiến lược đơn giản thường gặp khi một service trên host chỉ có một container và một host port cố định.

```mermaid
flowchart TD
    OLD[Phiên bản cũ đang phục vụ]
    DRAIN[Ngừng nhận request mới / drain]
    STOP[Dừng và xóa container cũ]
    NEW[Create và start container mới]
    READY[Kiểm tra readiness]
    ROUTE[Cho phép traffic]
    OLD --> DRAIN --> STOP --> NEW --> READY --> ROUTE
```

Ví dụ Docker CLI:

```bash
docker pull registry.example.com/orders-api:1.5.0
docker stop --time 30 orders-api
docker rm orders-api
docker run -d \
  --name orders-api \
  --restart unless-stopped \
  -p 127.0.0.1:8080:8080 \
  --env-file ./config/orders-api.env \
  --mount type=volume,src=orders-data,dst=/var/lib/orders \
  registry.example.com/orders-api:1.5.0
```

Image được pull trước để không phải chờ tải trong lúc service đã dừng. Container cũ được dừng với grace period 30 giây; sau đó container mới được tạo với cùng port và volume. Lệnh này minh họa workflow, cần xác nhận volume và cấu hình cũ trước khi thực hiện trên hệ thống có dữ liệu.

### 3.1. Ưu điểm và giới hạn

Ưu điểm:

- Dễ triển khai và dễ hiểu.
- Chỉ cần một host port cho service.
- Không cần chạy đồng thời hai phiên bản ứng dụng.
- Tiêu thụ ít tài nguyên hơn phương án blue-green.

Giới hạn:

- Có khoảng trống giữa lúc container cũ dừng và container mới sẵn sàng.
- Request đang xử lý có thể bị lỗi nếu không drain hoặc client không retry.
- Nếu image mới không start được, downtime kéo dài cho đến khi rollback xong.
- Không thể kiểm tra phiên bản mới qua traffic thật trước khi dừng phiên bản cũ nếu không có endpoint/port riêng.

Stop-first phù hợp với ứng dụng nội bộ chấp nhận maintenance window, workload ít traffic hoặc dịch vụ có client retry tốt. Nó không phải lựa chọn phù hợp khi yêu cầu availability cao và không có phương án dự phòng.

## 4. Graceful shutdown và connection draining

Dừng container không nên đồng nghĩa kết thúc process ngay lập tức. Runtime gửi tín hiệu dừng (thường là SIGTERM) và chờ trong thời gian grace period trước khi buộc kết thúc process bằng SIGKILL nếu nó không thoát.

Ứng dụng nên xử lý shutdown theo trình tự:

1. Chuyển readiness sang not-ready hoặc deregister khỏi load balancer.
2. Ngừng nhận request/message mới.
3. Cho request đang xử lý hoàn tất trong giới hạn thời gian.
4. Đóng connection pool, consumer và tài nguyên nền.
5. Kết thúc process trước khi hết grace period.

Trong Compose:

```yaml
services:
  api:
    image: registry.example.com/orders-api:1.5.0
    stop_grace_period: 30s
```

`stop_grace_period` điều chỉnh thời gian Compose chờ container dừng trước khi buộc kết thúc. Giá trị cần lớn hơn thời gian drain hợp lý nhưng không quá dài khiến deploy bị treo khi process lỗi. Nếu ứng dụng không xử lý SIGTERM hoặc không có readiness signal, đặt grace period dài hơn không tự tạo ra graceful shutdown.

### 4.1. Connection draining ở reverse proxy

Reverse proxy/load balancer có thể ngừng gửi request mới đến upstream cũ trong khi chờ các kết nối đang mở hoàn tất. Cần cấu hình timeout và keep-alive phù hợp. Với WebSocket, streaming hoặc request dài, cần có chính sách giới hạn thời gian và xử lý reconnect ở client.

### 4.2. Worker và message consumer

Worker cần dừng nhận message mới, hoàn tất hoặc trả lại message đang xử lý theo semantics của broker, rồi đóng consumer. Nếu process bị kill giữa lúc xử lý, cần bảo đảm retry không tạo tác dụng phụ trùng lặp; idempotency và acknowledgment strategy rất quan trọng.

## 5. Port binding quyết định khả năng chạy song song

Hai container có thể cùng lắng nghe cổng `8080` bên trong network namespace riêng. Nhưng nếu cả hai cùng publish một host IP/port/protocol, chúng sẽ xung đột.

Ví dụ phiên bản cũ:

```bash
docker run -d --name api-old -p 127.0.0.1:8080:8080 example/orders-api:1.4.0
```

Phiên bản mới không thể đồng thời publish cùng binding `127.0.0.1:8080` trong lúc phiên bản cũ còn giữ nó. Có hai cách triển khai song song:

- Dùng host port khác cho phiên bản mới, ví dụ `127.0.0.1:8081:8080`, rồi chuyển reverse proxy sang cổng mới.
- Không publish port trực tiếp cho từng app container; đặt reverse proxy trên cùng user-defined network và chuyển upstream bằng service/container name.

Ví dụ hai cổng:

```bash
docker run -d --name api-blue -p 127.0.0.1:8080:8080 example/orders-api:1.4.0
docker run -d --name api-green -p 127.0.0.1:8081:8080 example/orders-api:1.5.0
```

Proxy có thể kiểm tra green qua cổng 8081 rồi đổi upstream từ 8080 sang 8081. Sau khi xác nhận traffic mới hoạt động, giữ blue trong khoảng rollback rồi mới dừng.

## 6. Blue-green trên một host

Blue-green giữ phiên bản đang phục vụ (blue) và tạo phiên bản mới (green) song song trên cùng host. Reverse proxy hoặc một lớp routing khác quyết định phiên bản nhận traffic.

```mermaid
flowchart TD
    CLIENT[Client]
    PROXY[Reverse proxy]
    BLUE[Blue: phiên bản hiện tại]
    GREEN[Green: phiên bản mới]
    CHECK[Health/readiness verification]
    SWITCH[Chuyển upstream sang green]
    CLIENT --> PROXY
    PROXY --> BLUE
    PROXY -. sau khi kiểm tra .-> GREEN
    GREEN --> CHECK --> SWITCH
    SWITCH --> PROXY
```

Các bước:

1. Giữ blue tiếp tục phục vụ.
2. Tạo green với image/config mới, port hoặc network endpoint riêng.
3. Chạy health check và smoke test trực tiếp trên green.
4. Kiểm tra kết nối dependency và khả năng tương thích dữ liệu.
5. Chuyển proxy/load balancer sang green.
6. Theo dõi lỗi, latency và business metrics.
7. Nếu có lỗi, chuyển proxy về blue.
8. Sau thời gian ổn định, dừng blue.

### 6.1. Ví dụ reverse proxy chuyển phiên bản

Giả sử proxy trên host nhận traffic tại cổng 80; blue và green lắng nghe cổng nội bộ 8080 trong hai container riêng. Proxy có thể dùng hai upstream riêng:

```nginx
upstream orders_api {
    server 127.0.0.1:8080;
}

server {
    listen 80;
    location / {
        proxy_pass http://orders_api;
    }
}
```

Trong thời gian kiểm tra green, proxy có thể được cấu hình riêng để gọi cổng 8081. Sau khi green ready, cập nhật upstream sang `127.0.0.1:8081` và reload proxy theo cách hỗ trợ graceful reload. Cần kiểm tra cấu hình trước khi reload và xác minh proxy đã sử dụng upstream mới.

Địa chỉ và cấu hình trên là ví dụ cho một host. Trong triển khai thực tế, có thể dùng Docker user-defined network để proxy truy cập service theo DNS thay vì publish từng app port ra host.

### 6.2. Blue-green không miễn phí

Trên một host, chạy đồng thời hai phiên bản tiêu thụ tài nguyên gần bằng tổng của cả hai. Nếu host chỉ đủ RAM cho một replica, green có thể bị OOM hoặc làm blue chậm đi trong lúc warm-up. Cần kiểm tra capacity trước khi chọn blue-green.

Blue-green cũng không tự bảo đảm rollback dữ liệu. Nếu green đã ghi schema hoặc dữ liệu không tương thích với blue, chuyển traffic lại blue có thể làm lỗi nặng hơn. Cần thiết kế migration tương thích ngược và quy tắc ghi dữ liệu trong giai đoạn song song.

## 7. Phân biệt downtime với thời gian kiểm tra phiên bản mới

Blue-green có thể tạo thời gian chuẩn bị green trong khi blue vẫn phục vụ. Thời gian này không phải downtime nếu blue vẫn xử lý thành công request. Khoảng downtime quan sát được chủ yếu xuất hiện nếu proxy reload gây gián đoạn, upstream mới chưa ready khi switch hoặc kết nối đang mở bị đóng.

| Giai đoạn | Blue nhận traffic? | Green nhận traffic? | Có tính là downtime? |
|---|---:|---:|---|
| Build/pull image mới | Có | Không | Không, nếu blue vẫn khỏe |
| Create/start green | Có | Chưa | Không, nếu blue tiếp tục phục vụ |
| Kiểm tra green | Có | Chỉ probe/smoke test | Không, nếu blue tiếp tục phục vụ client |
| Chuyển upstream | Có thể giảm dần | Bắt đầu nhận | Có thể có gap hoặc lỗi kết nối ngắn |
| Green phục vụ ổn định | Không cần | Có | Không |
| Dừng blue sau xác nhận | Không | Có | Không, nếu traffic đã chuyển hoàn toàn |

Không nên báo “zero downtime” chỉ vì có hai container chạy song song. Cần đo request thành công từ client, kiểm tra connection draining và xem xét các loại traffic dài hạn.

## 8. Cách đo khoảng gián đoạn

### 8.1. Synthetic request từ client

Có thể chạy probe định kỳ từ một máy bên ngoài host hoặc từ một client đại diện:

```bash
while true; do
  date -Is
  curl -sS -o /dev/null -w 'http=%{http_code} total=%{time_total}\n' \
    --max-time 2 http://app.example.test/health/ready || echo 'request_failed'
  sleep 1
done
```

Ghi lại thời điểm response cuối cùng thành công trước switch và thời điểm response đầu tiên thành công ổn định sau switch. Với probe một giây, số đo có sai số tối thiểu khoảng một chu kỳ cộng timeout; dùng tần suất cao hơn cần cân nhắc tải phát sinh.

### 8.2. Phân loại kết quả

Không chỉ tính request timeout là downtime. Cần thống nhất mã nào được coi là thành công:

- HTTP 2xx thường là thành công với endpoint kiểm tra.
- HTTP 3xx có thể là thành công hoặc lỗi tùy hợp đồng.
- HTTP 4xx thường phản ánh request/client/auth issue, không nhất thiết outage dịch vụ.
- HTTP 5xx thường là lỗi phục vụ từ ứng dụng/proxy.
- TCP reset, DNS failure và timeout là lỗi kết nối.

Đối với API nghiệp vụ, dùng một request tổng hợp có dữ liệu kiểm thử và xác nhận kết quả đúng, không chỉ kiểm tra HTTP 200 từ một static endpoint.

### 8.3. Đo theo log và metric

Đối chiếu:

- Reverse proxy access/error log để xác định upstream nào nhận request và response status.
- Application log để xem startup, readiness, dependency reconnect và shutdown.
- Metric request rate, error rate, latency percentile và active connections.
- Container event/start/stop timestamps.
- Health check transition và thời điểm route switch.

Đo từ client là nguồn quan sát quan trọng nhất cho trải nghiệm người dùng; log nội bộ giúp giải thích nguyên nhân và phân rã thời gian.

## 9. Compose trên một host: stop-first và blue-green

### 9.1. Stop-first với cùng service

Một Compose service đơn giản:

```yaml
services:
  api:
    image: registry.example.com/orders-api:1.5.0
    restart: unless-stopped
    stop_grace_period: 30s
    ports:
      - "127.0.0.1:8080:8080"
    volumes:
      - orders-data:/var/lib/orders

volumes:
  orders-data:
```

Sau khi cập nhật image/config:

```bash
docker compose config
docker compose pull api
docker compose up -d api
docker compose ps
```

Compose có thể dừng và recreate container cũ để áp dụng image/config mới. Với một replica và cùng host port, thường có khoảng trống giữa lúc container cũ dừng và container mới ready. Thời lượng phụ thuộc shutdown, startup và readiness.

### 9.2. Hai service blue/green trong cùng Compose project

Để chạy song song, có thể khai báo hai service riêng và chỉ publish port qua proxy:

```yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "80:80"
    volumes:
      - ./proxy/conf.d:/etc/nginx/conf.d:ro
    networks:
      - app-net

  api-blue:
    image: registry.example.com/orders-api:1.4.0
    networks:
      - app-net

  api-green:
    image: registry.example.com/orders-api:1.5.0
    networks:
      - app-net

networks:
  app-net:
    driver: bridge
```

Proxy truy cập `api-blue:8080` hoặc `api-green:8080` qua network nội bộ. Chỉ proxy publish cổng 80 ra host. Có thể khởi động green, kiểm tra endpoint nội bộ rồi cập nhật proxy upstream sang green.

Trong Compose, service name có thể được Docker DNS phân giải trên network chung. Khi cấu hình proxy, cần kiểm tra cách proxy resolve DNS và reload upstream; một số proxy resolve tên upstream khi khởi động/reload chứ không liên tục. Sau khi switch, theo dõi request và giữ blue để rollback.

### 9.3. Hai Compose project riêng

Có thể dùng project name riêng như `orders-blue` và `orders-green`, cùng kết nối vào một external network do operator tạo. Cách này tách vòng đời project nhưng cần quản lý tên network, DNS alias, volume và resource rõ ràng. Không để hai project cùng ghi một database schema hoặc file state nếu ứng dụng chưa hỗ trợ chạy song song.

## 10. Dữ liệu và migration trong thời gian hai phiên bản cùng tồn tại

Blue-green chỉ an toàn khi hai phiên bản có thể cùng tồn tại trong giới hạn dữ liệu và dependency.

### 10.1. Database schema compatibility

Nếu green yêu cầu schema mới, blue vẫn có thể đang chạy và ghi dữ liệu. Migration nên theo hướng expand/contract:

1. Thêm cột/bảng/index mới theo cách tương thích với code cũ.
2. Deploy code có thể đọc/ghi theo schema mở rộng.
3. Chuyển đổi dữ liệu hoặc backfill.
4. Chuyển traffic sang phiên bản mới.
5. Sau khi không còn code cũ, loại bỏ schema cũ ở release sau.

Không xóa hoặc đổi nghĩa cột mà blue vẫn đang sử dụng. Không chạy hai migration job đồng thời nếu chưa có lock/idempotency.

### 10.2. Shared volume và file state

Nếu blue và green mount cùng một named volume read-write, hai phiên bản có thể đồng thời sửa cùng file. Cần đánh giá locking, file format, atomic write và compatibility. Nếu không hỗ trợ multi-writer, chỉ một phiên bản được quyền ghi trong thời gian chuyển đổi.

### 10.3. Session và cache

Nếu session lưu trong memory của container, client chuyển từ blue sang green có thể mất session hoặc bị đăng xuất. Có thể dùng session store bên ngoài, token stateless hoặc sticky routing trong thời gian chuyển đổi. Cache key/schema cũng cần tương thích nếu hai phiên bản cùng sử dụng.

### 10.4. Message queue và scheduled jobs

Hai phiên bản cùng chạy có thể tạo hai consumer hoặc hai scheduler thực hiện cùng công việc. Dùng consumer group, leader election, distributed lock hoặc cơ chế idempotency phù hợp. Với job chỉ được chạy một lần, tách worker rollout khỏi web traffic switch.

## 11. Capacity và giới hạn của một host

Chạy song song blue và green cần đủ tài nguyên cho cả hai cùng lúc:

- RAM cho process, heap, native memory và page cache.
- CPU cho startup/warm-up trong khi blue vẫn phục vụ.
- Disk space cho image layers, writable layers, log và volume.
- Network bandwidth cho pull image và đồng thời phục vụ traffic.
- Host port hoặc network endpoint riêng cho từng phiên bản.
- Connection pool/database capacity cho số instance tăng tạm thời.

Nếu host không đủ RAM, green có thể bị OOM hoặc làm latency của blue tăng. Nếu database chỉ chịu được một pool kết nối, hai phiên bản cùng chạy có thể vượt connection limit. Cần tính tổng tài nguyên của cả hai phiên bản và daemon/proxy trước rollout.

Trên một host, blue-green giảm downtime nhưng không bảo vệ trước host failure. Nếu host mất điện, kernel panic hoặc storage hỏng, cả blue và green đều bị ảnh hưởng. High availability thực sự cần failure domain khác nhau, thường là nhiều host/zone.

## 12. Readiness, health check và chuyển traffic

Không chuyển traffic chỉ vì container mới ở trạng thái `Up`. Cần kiểm tra:

- Process đã khởi động và không thoát.
- Liveness cho biết ứng dụng còn tiến triển.
- Readiness cho biết instance nhận request mới được.
- Dependency bắt buộc có thể thực hiện thao tác cần thiết.
- Smoke test qua đúng đường network/proxy.
- Metric lỗi và latency trong ngưỡng chấp nhận.

Health check của Docker đánh dấu container healthy/unhealthy theo lệnh đã cấu hình, nhưng không tự quyết định proxy route. Operator hoặc orchestrator phải dùng tín hiệu readiness để điều khiển traffic. Không để probe readiness tạo tác động phụ như ghi dữ liệu thật hoặc gửi giao dịch.

### 12.1. Canary trên một host

Thay vì chuyển 100% traffic ngay, proxy có thể gửi một phần nhỏ request đến green nếu hỗ trợ weighted upstream. Theo dõi error rate, latency và business metric; tăng tỷ lệ khi ổn định. Canary cần kiểm soát session, dữ liệu và khả năng rollback.

### 12.2. Chuyển traffic và connection draining

Sau khi đổi upstream, kết nối mới có thể đi đến green trong khi kết nối cũ vẫn tồn tại trên blue. Đợi connection draining hoàn tất trước khi dừng blue. Với WebSocket hoặc streaming, có thể cần timeout drain riêng hoặc yêu cầu client reconnect.

## 13. Rollback và tiêu chí dừng phiên bản cũ

Không xóa blue ngay sau khi chuyển traffic. Giữ nó trong khoảng quan sát đủ để xác định lỗi phát sinh muộn, nhưng phải bảo đảm nó không tiếp tục nhận traffic ngoài dự kiến hoặc chạy worker/job gây tác động kép.

Rollback có thể gồm:

1. Ngừng route traffic mới đến green.
2. Chuyển upstream về blue.
3. Xác nhận request thành công và latency trở lại mức bình thường.
4. Xử lý request đang mở trên green theo chính sách drain.
5. Kiểm tra dữ liệu đã được green ghi có tương thích với blue không.
6. Dừng green sau khi bảo toàn log và thông tin điều tra.

Tiêu chí rollback cần được xác định trước, ví dụ:

- Readiness không đạt trong thời gian startup tối đa.
- Tỷ lệ 5xx vượt ngưỡng trong một cửa sổ quan sát.
- Latency p95/p99 vượt SLO.
- Lỗi kết nối dependency hoặc database tăng đột biến.
- Business check không đúng kết quả mong đợi.

Nếu green đã thực hiện migration phá vỡ tương thích, rollback code đơn thuần có thể không an toàn. Cần backup, forward-fix hoặc kế hoạch restore dữ liệu được kiểm thử.

## 14. So sánh các chiến lược trên một host

| Chiến lược | Cách hoạt động | Downtime dự kiến | Tài nguyên | Điều kiện quan trọng |
|---|---|---|---|---|
| Stop-first | Dừng cũ rồi start mới cùng port | Có gap trong shutdown/startup/readiness | Thấp hơn | Chấp nhận maintenance window, client retry |
| Start-first với port khác | Start mới trên port khác, kiểm tra rồi chuyển proxy | Có thể rất thấp; phụ thuộc proxy switch/drain | Cần chạy hai instance tạm thời | Có port/route riêng và proxy |
| Blue-green | Hai phiên bản cùng chạy, chuyển toàn bộ traffic | Có thể không có gap đáng kể ở layer HTTP nếu routing/drain tốt | Cao hơn, gần hai instance | Data/session compatibility và đủ capacity |
| Canary | Chuyển một phần traffic sang phiên bản mới rồi tăng dần | Thường tránh downtime nhưng có thể có lỗi một phần | Cao hơn trong giai đoạn overlap | Weighted routing và metric đủ tốt |
| Restart tại chỗ | Restart cùng container/image/config | Có gap trong lúc process restart | Thấp | Không thay image hoặc create-time config |

Không có một thời lượng downtime cố định cho từng chiến lược. Cần đo từ client và tính cả startup, readiness, proxy, connection draining, dependency và retry.

## 15. Thực hành: đo downtime stop-first và blue-green

Thực hiện trên máy lab, dùng ứng dụng thử nghiệm và không dùng database production.

### 15.1. Chuẩn bị ứng dụng có endpoint nhận diện version

Ứng dụng thử nghiệm nên có endpoint trả về version, ví dụ:

```json
{"service":"orders-api","version":"blue"}
```

Phiên bản mới trả `green`. Có thể dùng hai image build từ cùng ứng dụng nhưng khác biến môi trường `APP_VERSION`, miễn endpoint chỉ phản ánh giá trị đã cấu hình lúc start.

### 15.2. Đo stop-first

1. Chạy blue trên host port 18080.
2. Từ client, gọi readiness mỗi giây và lưu timestamp/status.
3. Pull image green trước.
4. Dừng và recreate container trên cùng host port.
5. Ghi thời điểm response cuối cùng thành công và response đầu tiên thành công ổn định.
6. Tính khoảng gián đoạn quan sát được và ghi lại error/timeout.

Không chỉ đo thời gian `docker compose up` trả về; lệnh có thể kết thúc trước khi ứng dụng sẵn sàng theo hợp đồng nghiệp vụ.

### 15.3. Đo blue-green

1. Giữ blue phục vụ trên host port hoặc upstream hiện tại.
2. Start green trên port khác hoặc network endpoint riêng.
3. Kiểm tra green bằng readiness và smoke test trực tiếp.
4. Chuyển reverse proxy sang green.
5. Tiếp tục gửi synthetic request để đo lỗi/latency trong thời điểm switch.
6. Giữ blue để có thể chuyển ngược nếu metric vượt ngưỡng.
7. Sau thời gian ổn định, drain và dừng blue.

So sánh `observed_gap`, số request lỗi, p95 latency và tài nguyên host giữa hai cách.

### 15.4. Kiểm tra dữ liệu

Nếu hai phiên bản dùng chung volume/database, xác minh cả hai có thể đọc dữ liệu trong giai đoạn overlap. Không để hai worker cùng xử lý một job nếu chưa có cơ chế tránh thực thi trùng.

## 16. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Downtime dài hơn thời gian recreate | Chưa tính readiness, dependency startup hoặc proxy route | Đo đến request thành công đầu tiên, phân rã từng giai đoạn |
| Container mới `Up` nhưng client vẫn lỗi | Ứng dụng chưa ready hoặc upstream chưa được cập nhật | Kiểm tra readiness và proxy config |
| Không thể chạy blue và green cùng lúc | Hai container publish cùng host IP/port/protocol | Dùng port khác hoặc network nội bộ qua proxy |
| Proxy chuyển sang green nhưng 502 | Green chưa ready, DNS/upstream sai hoặc port chưa listen | Probe green trực tiếp và xác minh proxy upstream |
| Request đang xử lý bị reset khi stop blue | Không drain connection hoặc grace period quá ngắn | Chuyển readiness trước, drain và tăng timeout phù hợp |
| Blue và green ghi dữ liệu xung đột | Schema/file format hoặc job behavior không tương thích | Expand/contract, single-writer, lock và idempotency |
| Green làm host thiếu RAM | Không đủ capacity cho hai instance cùng chạy | Đo headroom, giới hạn resource hoặc chọn stop-first/host khác |
| Rollback code nhưng lỗi database | Migration đã phá vỡ tương thích ngược | Backup, migration tương thích và forward-fix/restore plan |
| Báo zero downtime nhưng người dùng vẫn lỗi | Chỉ kiểm tra container/proxy, không đo request nghiệp vụ | Dùng synthetic transaction và metric từ client |
| Blue vẫn chạy job sau khi traffic đã chuyển | Worker/scheduler không được tách khỏi web traffic | Tắt scheduler cũ, leader election hoặc rollout worker riêng |

## 17. Checklist thay phiên bản trên một host

**Trước triển khai**

- Ghi nhận image digest, config version và phiên bản đang chạy.
- Xác định downtime tối đa được chấp nhận.
- Kiểm tra host port, network, volume và resource capacity.
- Pull image mới trước nếu dùng stop-first.
- Xác minh health/readiness endpoint và smoke test.
- Backup dữ liệu và đánh giá schema compatibility.
- Xác định rollback trigger và thời gian giữ phiên bản cũ.

**Trong triển khai**

- Chuyển readiness/not-ready và drain nếu có proxy.
- Dừng phiên bản cũ theo grace period hoặc giữ blue trong blue-green.
- Start phiên bản mới trên port/endpoint riêng khi cần chạy song song.
- Chờ readiness và kiểm tra dependency.
- Chuyển traffic có kiểm soát.
- Theo dõi error rate, latency, logs và resource usage.

**Sau triển khai**

- Đo khoảng gián đoạn thực tế từ client.
- Xác nhận request nghiệp vụ thành công.
- Kiểm tra dữ liệu và background worker không chạy trùng.
- Giữ image/config cũ cho rollback theo retention policy.
- Chỉ dừng phiên bản cũ sau khi connection drain và thời gian quan sát hoàn tất.
- Ghi nhận thời gian, lỗi, quyết định và kết quả rollout.

## 18. Kết luận

Trên một host, stop-first đơn giản nhưng thường tạo khoảng gián đoạn giữa lúc phiên bản cũ dừng và phiên bản mới sẵn sàng. Blue-green hoặc start-first qua port/network riêng cho phép chuẩn bị và kiểm tra phiên bản mới trong khi bản cũ tiếp tục phục vụ, sau đó chuyển traffic qua reverse proxy. Cách này có thể giảm downtime đáng kể nhưng cần thêm tài nguyên và bảo đảm dữ liệu, session, worker cùng dependency tương thích trong giai đoạn chạy song song.

Downtime cần được đo từ góc nhìn client, dựa trên thời điểm request thành công cuối cùng trước thay thế và request thành công đầu tiên ổn định sau thay thế. Kết hợp graceful shutdown, readiness, connection draining, port routing, metric và rollback criteria giúp nhận diện chính xác khoảng gián đoạn và chọn chiến lược triển khai phù hợp với giới hạn của một host.
