# DNS lỗi thời sau khi thay container hoặc triển khai upstream

## 1. Nhận diện lỗi DNS lỗi thời

Sau khi triển khai phiên bản ứng dụng mới, thay container hoặc scale backend, Nginx có thể tiếp tục gửi request tới IP cũ dù container mới đã chạy. Một biểu hiện khác là request lúc thành công lúc thất bại: có proxy node kết nối được backend mới, node khác vẫn dùng địa chỉ cũ. Những tình huống này thường liên quan tới DNS cache, thời điểm phân giải hostname hoặc kết nối upstream còn được giữ lại.

Container có thể nhận IP mới sau khi bị recreate. Tên service thường giữ nguyên, nhưng địa chỉ DNS trả về thay đổi. Nếu Nginx chỉ phân giải hostname khi nạp cấu hình, worker có thể tiếp tục dùng IP cũ cho tới lần reload thích hợp. Nếu Nginx phân giải động nhưng dùng resolver sai, TTL quá dài hoặc DNS server trả dữ liệu cũ, vấn đề vẫn tiếp diễn.

Cần phân biệt bốn tình huống:

1. **DNS record đã đổi nhưng cache còn cũ:** resolver trung gian, OS, runtime hoặc Nginx còn giữ câu trả lời cũ.
2. **Nginx không phân giải lại hostname:** hostname trong upstream tĩnh thường được phân giải khi cấu hình được nạp; DNS đổi không tự cập nhật địa chỉ đã nạp.
3. **DNS đã đúng nhưng kết nối cũ còn tồn tại:** upstream keepalive hoặc kết nối dài vẫn gắn với backend cũ cho tới khi được đóng.
4. **Tên service hoặc DNS zone sai:** container không cùng network, namespace/FQDN sai, split-horizon DNS hoặc resolver không truy vấn đúng zone.

Không nên mặc định flush toàn bộ cache là giải pháp. Trước tiên xác định lớp nào đang giữ địa chỉ cũ, so sánh câu trả lời DNS tại từng lớp và xác minh Nginx đang kết nối tới IP nào.

```mermaid
flowchart TD
    A["Backend được recreate / rollout"]
    B["IP hoặc endpoint thay đổi"]
    C["DNS / service discovery cập nhật"]
    D{"Resolver cache còn cũ?"}
    E{"Nginx giữ IP từ lần load config?"}
    F{"Kết nối upstream cũ còn mở?"}
    G["Kiểm tra DNS, config, socket và log"]
    H["Cập nhật resolver hoặc upstream"]
    I["Drain / reload có kiểm soát"]
    J["Xác minh request tới backend mới"]
    A --> B --> C --> D
    D -->|Có| G
    D -->|Không| E
    E -->|Có| G
    E -->|Không| F
    F -->|Có| G
    F -->|Không| J
    G --> H --> I --> J
```

Bài thuộc chương **Khắc phục sự cố** của module **NETWORK_PROXY_NGINX**. Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

**Mục tiêu học tập:**

- Giải thích vì sao IP container/backend thay đổi nhưng Nginx vẫn kết nối tới địa chỉ cũ.
- Phân biệt DNS authoritative, recursive resolver, OS cache, container DNS và Nginx resolver.
- Hiểu TTL, negative caching, search domain và split-horizon DNS.
- Phân biệt upstream hostname tĩnh với cơ chế phân giải động của Nginx.
- Cấu hình resolver và upstream động đúng với phiên bản Nginx.
- Chọn DNS service discovery phù hợp với Docker Compose và Kubernetes.
- Phân biệt DNS cache với upstream keepalive và kết nối dài.
- Triển khai thay đổi DNS/upstream theo quy trình có kiểm chứng và rollback.

## 2. DNS và các lớp cache

Khi Nginx gọi backend bằng hostname, câu trả lời có thể đi qua nhiều lớp. TTL của DNS record chỉ là một phần trong hành vi tổng thể; từng resolver và ứng dụng có thể có cache hoặc chính sách riêng.

### Đường đi của truy vấn

```text
Nginx / application
       |
       v
Local resolver / container DNS
       |
       v
Recursive DNS resolver
       |
       v
Authoritative DNS server
       |
       v
A / AAAA / CNAME response
```

Trong môi trường container, đường đi phụ thuộc runtime và network mode. Docker trên user-defined bridge thường cung cấp embedded DNS cho container; Kubernetes Pod thường dùng DNS service của cluster; VM có thể dùng systemd-resolved hoặc recursive resolver của tổ chức.

### TTL là gì?

TTL (Time To Live) cho biết một DNS response có thể được cache trong bao lâu trước khi resolver cần truy vấn lại. Record có TTL 30 giây cho phép resolver dùng response đó trong thời gian cache còn hiệu lực. TTL thấp giúp thay đổi địa chỉ được nhìn thấy sớm hơn, nhưng có thể làm tăng số truy vấn DNS.

TTL không bảo đảm mọi client đổi địa chỉ đúng sau chính xác số giây đó vì:
- Resolver có thể áp dụng min/max TTL riêng.
- Ứng dụng có thể tự cache hostname lâu hơn TTL.
- Nginx có cơ chế resolve riêng tùy cách khai báo upstream.
- Connection pool có thể giữ socket đã mở tới IP cũ.
- Client có thể cache địa chỉ hoặc giữ HTTP connection lâu dài.
- DNS negative response cũng có thể được cache.

Không giảm TTL ngay trước thời điểm đổi IP rồi kỳ vọng resolver đã cache record cũ sẽ quên ngay. TTL mới chỉ ảnh hưởng câu trả lời được cache sau khi resolver nhận record mới; cache cũ vẫn phải hết hạn theo TTL đã nhận trước đó.

### Positive cache và negative cache

- **Positive cache:** resolver lưu địa chỉ trả về như A/AAAA record.
- **Negative cache:** resolver lưu kết quả không tồn tại như NXDOMAIN hoặc NODATA trong một khoảng thời gian theo DNS negative caching policy.

Nếu vừa tạo hostname mới nhưng resolver vẫn trả NXDOMAIN, có thể resolver đã cache câu trả lời âm trước đó. Kiểm tra SOA và negative TTL tại DNS provider/resolver; đừng chỉ kiểm tra record mới ở giao diện authoritative DNS.

### CNAME và nhiều tầng resolver

Hostname có thể trỏ qua một hoặc nhiều CNAME trước khi tới A/AAAA. Mỗi record trong chain có TTL riêng. Resolver có thể đã cập nhật CNAME nhưng địa chỉ đích cuối vẫn được cache, hoặc ngược lại. Khi điều tra, xem toàn bộ chain và record type thay vì chỉ nhìn một địa chỉ cuối.

### Split-horizon DNS

Một hostname có thể trả địa chỉ khác nhau tùy resolver/network:
- Resolver nội bộ trả private IP.
- Resolver public trả public load balancer IP.
- Resolver trong Kubernetes trả ClusterIP hoặc Pod IP.
- Máy laptop qua VPN dùng DNS view khác máy chạy Nginx.

Vì vậy, truy vấn DNS từ laptop không chứng minh Nginx container cũng nhận cùng kết quả. Hãy truy vấn từ đúng network namespace/container và resolver mà process Nginx sử dụng.

## 3. Nginx phân giải hostname upstream khi nào?

Cần phân biệt upstream hostname tĩnh với upstream có cơ chế resolve động. Đây là nguyên nhân quan trọng khi container backend được recreate nhưng Nginx vẫn dùng IP cũ.

### Upstream hostname tĩnh

Ví dụ:

```nginx
http {
    upstream app_backend {
        server app:8080;
    }

    server {
        listen 8080;
        location / {
            proxy_pass http://app_backend;
        }
    }
}
```

Với hostname thông thường trong upstream, Nginx phân giải hostname khi nạp cấu hình. Nếu DNS trả IP container tại thời điểm đó, địa chỉ này có thể tiếp tục được sử dụng sau khi container được thay bằng IP mới. DNS record đổi không tự động sửa cấu hình upstream đã nạp.

Các cách khôi phục:
- Reload Nginx sau khi xác nhận DNS đã trả IP mới.
- Dùng cơ chế upstream dynamic resolve được phiên bản hỗ trợ.
- Dùng địa chỉ ổn định ở giữa như Docker service VIP, Kubernetes ClusterIP hoặc load balancer.
- Thiết kế deployment để backend cũ vẫn phục vụ trong giai đoạn chuyển tiếp.

Không restart Nginx chỉ theo phản xạ. Trước tiên xác nhận service discovery đã cập nhật và reload sẽ nạp đúng địa chỉ.

### proxy_pass với hostname literal

Ví dụ:

```nginx
location / {
    proxy_pass http://app:8080;
}
```

Khi hostname trong proxy_pass là literal và không dùng biến, Nginx xử lý hostname trong quá trình nạp cấu hình tương tự upstream tĩnh. Directive resolver không tự làm mọi hostname literal được phân giải liên tục.

### proxy_pass dùng biến và resolver

Nếu host trong proxy_pass được cung cấp qua biến, Nginx cần resolver để phân giải hostname lúc xử lý request:

```nginx
http {
    resolver 127.0.0.11 valid=10s ipv6=off;
    resolver_timeout 2s;

    server {
        listen 8080;

        location / {
            set $backend app:8080;
            proxy_pass http://$backend;
        }
    }
}
```

Trong ví dụ Docker, 127.0.0.11 là embedded DNS thường dùng trên user-defined network. Chỉ dùng địa chỉ này khi kiểm tra trong đúng môi trường Docker có resolver đó. Trong Kubernetes hoặc VM, thay bằng DNS resolver thực tế.

Ý nghĩa:
- resolver chỉ định DNS server Nginx sẽ hỏi.
- valid=10s đặt thời hạn cache response của Nginx thành 10 giây, ghi đè TTL DNS theo cấu hình này.
- resolver_timeout 2s giới hạn thời gian Nginx chờ resolver.
- ipv6=off tắt truy vấn AAAA khi môi trường chỉ cần IPv4; bỏ tùy chọn này nếu backend có IPv6.

Dùng biến có ảnh hưởng tới cách Nginx xử lý URI trong proxy_pass. Với proxy_pass chứa biến, URI có thể được truyền theo quy tắc khác với proxy_pass literal. Kiểm tra path/query trong lab, nhất là khi thay /api/ bằng backend variable.

### Upstream resolve động

Ở các phiên bản Nginx hỗ trợ tham số resolve trong upstream server, có thể khai báo:

```nginx
http {
    resolver 10.0.0.53 valid=10s ipv6=off;
    resolver_timeout 2s;

    upstream app_backend {
        zone app_backend 64k;
        server app.internal.example:8080 resolve;
    }

    server {
        listen 8080;
        location / {
            proxy_pass http://app_backend;
        }
    }
}
```

Cấu hình này cần:
- Resolver reachable từ Nginx.
- Shared memory zone cho upstream.
- Phiên bản hỗ trợ resolve cho upstream server.
- DNS record có thể trả nhiều địa chỉ nếu muốn Nginx cập nhật tập peer.

Tham số resolve cho upstream server có trong NGINX Plus từ trước; từ **NGINX Open Source 1.27.3**, tính năng này cũng được đưa vào bản mã nguồn mở. Với bản cũ hơn, không giả định cấu hình trên hoạt động; dùng biến trong proxy_pass với resolver, nâng cấp phiên bản hoặc dùng endpoint ổn định.

### Chọn cách nào?

| Cách cấu hình | Thời điểm phân giải | Khi DNS đổi |
| --- | --- | --- |
| server app:8080 trong upstream tĩnh | Khi nạp cấu hình | Thường cần reload hoặc chuyển sang cơ chế động |
| proxy_pass http://app:8080 literal | Khi nạp cấu hình | Không tự cập nhật liên tục |
| proxy_pass http://$backend với resolver | Khi xử lý request, theo cache resolver | Resolve lại khi cache hết hạn |
| server app.internal:8080 resolve trong upstream | Định kỳ qua resolver theo TTL/valid | Cập nhật peer theo cơ chế dynamic resolve |
| Stable Service VIP / LB IP | DNS phân giải tới địa chỉ ổn định | Backend endpoint thay đổi phía sau VIP |

## 4. Kiểm tra DNS từ đúng môi trường

Để xác định cache nằm ở đâu, truy vấn từ chính nơi Nginx chạy. Truy vấn từ laptop hoặc host không đủ nếu container có resolver riêng.

### Trên Linux host

```bash
cat /etc/resolv.conf
getent ahosts app.internal.example
dig app.internal.example A
dig app.internal.example AAAA
dig +noall +answer app.internal.example A
```

- getent dùng cơ chế name service của hệ điều hành, có thể áp dụng /etc/hosts, NSS và resolver config.
- dig hỏi DNS theo resolver được cấu hình, không nhất thiết phản ánh mọi lớp cache của application.
- So sánh getent với dig giúp nhận diện khác biệt giữa NSS/hosts và DNS response.

### Xem resolver systemd

Trên host dùng systemd-resolved:

```bash
resolvectl status
resolvectl query app.internal.example
resolvectl statistics
```

Có thể flush cache cục bộ sau khi xác định resolver đang giữ câu trả lời cũ:

```bash
sudo resolvectl flush-caches
```

Lệnh này chỉ xóa cache của systemd-resolved trên host hiện tại. Nó không xóa cache của DNS recursive server, Docker embedded DNS, Nginx hoặc ứng dụng riêng. Nếu /etc/resolv.conf không trỏ tới systemd-resolved, lệnh có thể không liên quan tới đường truy vấn của service.

### Trong Docker container

Kiểm tra:

```bash
docker exec nginx-container cat /etc/resolv.conf
docker exec nginx-container getent hosts app
docker exec nginx-container nslookup app 127.0.0.11
```

Trong user-defined bridge network, Docker thường cung cấp DNS embedded tại 127.0.0.11 và phân giải service/container name trong network. Đọc /etc/resolv.conf trong container thay vì hardcode địa chỉ resolver nếu network mode khác.

Kiểm tra hai container có cùng network không:

```bash
docker inspect nginx-container
docker inspect app-container
docker network inspect app-network
```

Tên service chỉ được phân giải trong network mà các container cùng tham gia. Nếu Nginx container không ở cùng network với app, DNS có thể trả NXDOMAIN hoặc không phân giải được tên đó.

### Trong Kubernetes Pod

Kiểm tra từ Pod đang chạy Nginx:

```bash
kubectl exec -n app-space deploy/nginx -- cat /etc/resolv.conf
kubectl exec -n app-space deploy/nginx -- getent hosts app-service
kubectl exec -n app-space deploy/nginx -- nslookup app-service.app-space.svc.cluster.local
```

Tên Service dạng đầy đủ thường có dạng:

```text
<service>.<namespace>.svc.<cluster-domain>
```

Cluster domain mặc định thường là cluster.local, nhưng có thể được tùy chỉnh. Dùng FQDN khi Nginx ở namespace khác để tránh search domain phân giải nhầm.

Kiểm tra Service và EndpointSlice:

```bash
kubectl get svc app-service -n app-space -o wide
kubectl get endpointslice -n app-space -l kubernetes.io/service-name=app-service
kubectl get pods -n app-space -o wide
```

Với Service bình thường, DNS thường trả ClusterIP ổn định; EndpointSlice thay đổi khi Pod được thay thế. Nếu Nginx gọi ClusterIP, kube-proxy hoặc dataplane tương đương sẽ chuyển traffic tới endpoint hiện tại. Với headless Service (clusterIP: None), DNS có thể trả trực tiếp Pod IP; Nginx cần cập nhật tập địa chỉ theo TTL/resolve policy.

## 5. Docker Compose và DNS sau khi recreate container

Docker Compose cấp tên DNS theo service trên network. Tên service thường ổn định qua lần recreate, còn IP container có thể đổi.

Ví dụ:

```yaml
services:
  nginx:
    image: nginx:stable
    ports:
      - "8080:80"
    networks:
      - app-net

  app:
    image: example/app:1.0
    expose:
      - "8080"
    networks:
      - app-net

networks:
  app-net:
```

Nginx có thể gọi app:8080 nếu hai service cùng network. Khi app được recreate, Docker cập nhật mapping service name tới địa chỉ container mới. Tuy nhiên, Nginx upstream hostname tĩnh có thể vẫn giữ địa chỉ đã resolve lúc nạp cấu hình.

### Quy trình sau khi recreate app

1. Kiểm tra app container mới đã healthy và tham gia đúng network.
2. Truy vấn app từ bên trong Nginx container.
3. Xác minh IP mới khác IP cũ nếu container thực sự được cấp lại địa chỉ.
4. Xác định Nginx đang dùng upstream tĩnh hay dynamic resolver.
5. Nếu dùng upstream tĩnh, reload Nginx sau khi DNS trả đúng IP mới hoặc chuyển sang cơ chế resolve động.
6. Gửi request và đối chiếu upstream_addr trong access log.
7. Theo dõi lỗi kết nối tới IP cũ và drain kết nối cũ nếu cần.

Không dùng IP container làm cấu hình lâu dài trong Compose. Tên service là endpoint discovery ổn định hơn, miễn là Nginx có cơ chế phân giải lại phù hợp.

## 6. Kubernetes Service, EndpointSlice và headless Service

Kubernetes có hai mô hình DNS thường gặp khi Nginx proxy tới workload.

### Service có ClusterIP

Service thông thường có địa chỉ ClusterIP ổn định trong vòng đời Service. Pod backend có thể được thay thế và EndpointSlice cập nhật danh sách địa chỉ; Nginx vẫn gửi tới ClusterIP và dataplane Kubernetes chọn Pod endpoint hiện tại.

```text
Nginx Pod
   |
   v
app-service.app-space.svc.cluster.local
   |
   v
ClusterIP ổn định
   |
   v
Service dataplane
   |--------|--------|
   v        v        v
 Pod A    Pod B    Pod C
```

Đây thường là lựa chọn đơn giản khi Nginx chỉ cần endpoint ổn định và không cần tự quản lý từng Pod IP.

Nếu Service bị xóa rồi tạo lại, ClusterIP có thể thay đổi. Cần kiểm tra object Service và DNS response sau thao tác đó. Không nhầm rollout Deployment (Pod thay đổi, Service giữ nguyên) với recreate Service.

### Headless Service

Headless Service có clusterIP: None; DNS trả tập địa chỉ Pod endpoint thay vì một ClusterIP. Mô hình này hữu ích cho service discovery trực tiếp, nhưng Nginx phải theo dõi thay đổi địa chỉ và xử lý peer cũ.

Ví dụ manifest tối giản:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: app-headless
  namespace: app-space
spec:
  clusterIP: None
  selector:
    app: app
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

Truy vấn:

```bash
kubectl exec -n app-space deploy/nginx -- nslookup app-headless.app-space.svc.cluster.local
```

Khi Pod thay đổi, DNS answer của headless Service cũng thay đổi. Nginx cần dynamic resolve hoặc cơ chế cập nhật upstream tương ứng; nếu chỉ nạp một IP vào upstream tĩnh, có thể tiếp tục dùng địa chỉ cũ.

### Search domain và namespace

Trong Pod, /etc/resolv.conf thường có search suffix và options ndots. Tên ngắn như app-service được thử với search suffix theo cấu hình. Một hostname ngắn có thể resolve nhầm service cùng tên ở namespace khác hoặc phát sinh nhiều truy vấn.

Để rõ ràng, dùng FQDN:

```text
app-service.app-space.svc.cluster.local
```

Thay cluster.local bằng cluster domain thực tế. Nếu Service ở namespace app-space còn Nginx ở namespace khác, không chỉ dựa vào short name.

## 7. TTL, negative caching và thời điểm triển khai

DNS thay đổi không có nghĩa tất cả client cùng nhìn thấy địa chỉ mới ngay lập tức.

### Lập kế hoạch TTL trước khi chuyển backend

Ví dụ muốn đổi endpoint từ IP cũ sang IP mới:

1. Trước cửa sổ thay đổi, giảm TTL của record tại authoritative DNS nếu có thể.
2. Chờ ít nhất TTL cũ đã được công bố trước đó để resolver cache cũ hết hạn.
3. Chuẩn bị backend mới và health check trước khi chuyển traffic.
4. Cập nhật DNS hoặc service discovery.
5. Kiểm tra response từ nhiều resolver và đúng network của Nginx.
6. Giữ backend cũ hoạt động trong thời gian chuyển tiếp lớn hơn cache/connection lifetime dự kiến.
7. Chỉ dừng backend cũ sau khi metric xác nhận không còn request/connection hợp lệ tới nó.

Nếu record cũ có TTL 3600 giây, giảm TTL hôm nay không làm mọi resolver đang cache record cũ hết hạn sau 30 giây. Chúng có thể giữ response theo TTL 3600 đã nhận trước đó.

### NXDOMAIN sau khi tạo service mới

Khi tên mới chưa tồn tại, recursive resolver có thể cache NXDOMAIN theo negative caching TTL. Nếu vừa tạo Service/container name nhưng Nginx vẫn không phân giải được:
- Kiểm tra record/service đã được tạo đúng zone/namespace chưa.
- Kiểm tra resolver mà Nginx đang hỏi.
- Xem negative TTL/SOA và đợi cache hết hạn.
- Tránh liên tục restart toàn bộ proxy nếu resolver cache vẫn trả NXDOMAIN.

Một số service discovery chỉ công bố endpoint đã Ready. Xác minh readiness của backend, EndpointSlice và DNS policy thay vì chỉ kiểm tra Pod đang Running.

### Overlap giữa backend cũ và mới

Để tránh gián đoạn, triển khai backend mới trước, chờ health check thành công rồi mới chuyển endpoint. Giữ backend cũ phục vụ trong thời gian:
- DNS TTL/cache cũ có thể còn hiệu lực.
- Nginx resolver cache có thể còn địa chỉ cũ.
- Connection keepalive hoặc request đang chạy chưa kết thúc.
- Client có thể retry tới endpoint cũ trong một khoảng thời gian.

Đây là nguyên tắc overlap/drain. Xóa container cũ ngay sau khi tạo container mới có thể làm proxy còn giữ IP cũ trả 502/504.

## 8. Upstream keepalive và kết nối cũ không phải DNS cache

Một lỗi thường bị nhầm là DNS đã cập nhật nhưng Nginx vẫn thấy request tới backend cũ. Nguyên nhân có thể là socket đã mở trước khi địa chỉ DNS thay đổi.

### DNS cache và socket là hai trạng thái khác nhau

- DNS cache quyết định địa chỉ nào được dùng khi cần tạo kết nối mới.
- TCP connection đã thiết lập tiếp tục dùng IP/port cũ cho tới khi đóng hoặc lỗi.
- Upstream keepalive có thể giữ connection idle để tái sử dụng.
- WebSocket, gRPC stream và kết nối dài có thể tồn tại lâu hơn DNS TTL.

DNS TTL hết hạn không tự đóng TCP socket đang mở. Tương tự, reload DNS resolver không bảo đảm mọi connection cũ biến mất ngay.

### Kiểm tra connection tới backend

Trên Nginx host/container:

```bash
ss -tnp
ss -tnp dst 10.0.2.15
```

Thay IP ví dụ bằng backend cũ. Nếu công cụ trong container không có, kiểm tra từ host/network namespace có quyền quan sát socket.

Đối chiếu access log với upstream_addr, upstream_status, upstream_connect_time và upstream_response_time:

```nginx
log_format upstream_debug
    '$remote_addr $host "$request" $status '
    'upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'connect=$upstream_connect_time '
    'response=$upstream_response_time';

access_log /var/log/nginx/upstream-debug.log upstream_debug;
```

Các biến này giúp biết request được chuyển tới địa chỉ nào và kết nối mất bao lâu. Bảo đảm log format không làm lộ dữ liệu nhạy cảm; bật log debug chỉ trong thời gian điều tra có kiểm soát.

### Drain connection trước khi xóa backend

Khi triển khai:
- Đánh dấu backend cũ không nhận kết nối mới nếu LB/service discovery hỗ trợ.
- Chờ request đang chạy và kết nối dài hoàn tất theo drain timeout.
- Theo dõi active connections và upstream address trong log.
- Sau thời hạn đã định, đóng/loại backend cũ theo chính sách.
- Client WebSocket/gRPC cần reconnect/retry phù hợp nếu connection bị đóng.

Không giảm keepalive_timeout toàn cục hoặc restart Nginx tùy tiện để xử lý một endpoint stale; chọn cách drain phù hợp với workload.

## 9. Cấu hình Nginx dynamic DNS an toàn

Có hai mẫu thường dùng. Chọn theo phiên bản, topology và cách muốn quản lý peer.

### Mẫu A: proxy_pass dùng biến

```nginx
http {
    resolver 10.96.0.10 valid=15s ipv6=off;
    resolver_timeout 2s;

    server {
        listen 8080;
        server_name proxy.internal;

        location /api/ {
            set $backend app-service.app-space.svc.cluster.local:8080;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_pass http://$backend;
        }
    }
}
```

Thay 10.96.0.10 bằng DNS resolver thực tế của cluster. Ví dụ giả định Nginx Pod truy vấn được resolver đó. Với Docker, có thể cần 127.0.0.11 nếu embedded DNS đang hoạt động.

Lưu ý về URI: khi proxy_pass chứa biến, Nginx có thể gửi URI theo giá trị proxy_pass và quy tắc xử lý URI của directive. Nếu cần giữ nguyên path /api/..., hãy kiểm thử request URI cụ thể bằng access log/backend log và điều chỉnh cấu hình. Không áp dụng mẫu này mà không xác minh path/query.

### Mẫu B: upstream server resolve

Với NGINX Open Source 1.27.3 trở lên hoặc NGINX Plus có hỗ trợ:

```nginx
http {
    resolver 10.96.0.10 valid=15s ipv6=off;
    resolver_timeout 2s;

    upstream app_pool {
        zone app_pool 64k;
        server app-service.app-space.svc.cluster.local:8080 resolve;
        keepalive 32;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_pass http://app_pool;
        }
    }
}
```

zone chia sẻ trạng thái upstream giữa worker và cần thiết cho dynamic resolve. keepalive giữ pool connection idle cho mỗi worker; nó không phải giới hạn tổng số connection tới upstream. Khi DNS đổi, connection đang mở vẫn có vòng đời riêng.

Nếu binary cũ không hỗ trợ resolve trong upstream server, nginx -t có thể báo tham số không hợp lệ. Xác minh nginx -v và tài liệu đúng phiên bản trước khi triển khai.

### Chọn TTL và resolver_timeout

- TTL ngắn giúp cập nhật endpoint nhanh hơn nhưng làm tăng DNS query.
- TTL quá dài kéo dài thời gian dùng địa chỉ cũ.
- TTL quá ngắn trong DNS không ổn định có thể làm tăng tải resolver và gây lỗi khi resolver quá tải.
- resolver_timeout cần đủ cho network latency nhưng không để request chờ DNS quá lâu.
- Chỉ khai báo resolver tin cậy, reachable và có redundancy theo thiết kế hạ tầng.
- Nếu cần IPv6, không tắt AAAA query bằng ipv6=off.

Không dùng public resolver cho private service name nếu DNS zone nội bộ không được công bố ra Internet. Dùng resolver trong network/cluster có quyền phân giải zone cần thiết.

## 10. Chẩn đoán bằng log và công cụ DNS

Một chẩn đoán tốt cần so sánh ba dữ liệu: DNS answer, địa chỉ upstream Nginx thực sự dùng và trạng thái backend.

### Truy vấn nhiều resolver

```bash
dig @10.0.0.53 app.internal.example A
dig @10.0.0.54 app.internal.example A
dig @10.0.0.53 app.internal.example AAAA
```

Thay địa chỉ resolver bằng DNS server thực tế. Nếu hai resolver trả kết quả khác nhau, xem cache, replication/forwarding, view và thời điểm cập nhật zone.

Kiểm tra authoritative server:

```bash
dig app.internal.example NS
dig @ns1.example.net app.internal.example A
```

Xác định authoritative nameserver thực tế. So sánh authoritative response với recursive response để biết record đã cập nhật ở nguồn hay chỉ một cache trung gian còn cũ.

### Kiểm tra từ Nginx runtime

Nếu dùng container:

```bash
docker exec nginx-container getent hosts app
docker exec nginx-container cat /etc/resolv.conf
```

Nếu Nginx dùng resolver nội bộ của mình, getent không nhất thiết phản ánh đúng cache nội bộ Nginx. Kết hợp với log upstream_addr và kiểm tra Nginx config.

Với Kubernetes:

```bash
kubectl exec -n app-space deploy/nginx -- nslookup app-service.app-space.svc.cluster.local
kubectl get endpointslice -n app-space -l kubernetes.io/service-name=app-service -o wide
kubectl get pods -n app-space -o wide
```

Nếu DNS trả ClusterIP đúng nhưng EndpointSlice rỗng, điều tra selector/labels/readiness của Service. Nếu EndpointSlice đúng nhưng Nginx kết nối IP cũ, xác định Nginx đang dùng ClusterIP hay Pod IP trực tiếp.

### Kiểm tra upstream thực tế

Tạm thời thêm log format chứa upstream_addr và upstream_status. Gửi request có request ID rồi tìm cùng ID ở:
- Nginx access/error log.
- Backend access/application log.
- Load balancer/service mesh log nếu có.

Nếu upstream_addr vẫn là IP cũ dù DNS trong container trả IP mới, nghi ngờ upstream static hoặc Nginx resolver cache. Nếu upstream_addr là IP mới nhưng request vẫn thất bại, điều tra route, firewall, port, readiness hoặc backend process.

### Các mã lỗi thường gặp

| Triệu chứng | Hướng điều tra |
| --- | --- |
| host not found in upstream lúc nginx -t/start | DNS không phân giải được lúc load, hostname sai hoặc resolver chưa sẵn sàng |
| no resolver defined to resolve | proxy_pass dùng hostname qua biến nhưng thiếu resolver |
| could not be resolved | Resolver timeout, NXDOMAIN, network hoặc DNS zone |
| connect() failed (111: Connection refused) | IP/port có thể đúng nhưng backend không listen hoặc endpoint chưa Ready |
| connect() failed (113: No route to host) | Network route/firewall hoặc endpoint không reachable |
| upstream timed out | Backend chậm, network drop, stale endpoint hoặc timeout không phù hợp |
| Request đi tới IP cũ | Upstream tĩnh, resolver cache hoặc socket keepalive cũ |
| Request lúc được lúc lỗi | Nhiều resolver/peer khác nhau, endpoint chưa healthy hoặc DNS trả nhiều địa chỉ |
| NXDOMAIN sau khi tạo service | Sai namespace/zone, negative cache hoặc service chưa được publish |
| DNS đúng nhưng 502 vẫn tiếp diễn | Kiểm tra upstream_addr, connection reuse, readiness và log |

## 11. Lab: thay container backend và quan sát DNS

Lab minh họa bằng Docker Compose. Thực hiện trong môi trường local/staging, không dùng IP ví dụ trong production.

### Bước 1 — tạo hai service cùng network

Tạo Compose file với Nginx và một backend HTTP đơn giản. Image backend ở ví dụ là minh họa; chọn image có sẵn và được phép dùng trong môi trường lab.

```yaml
services:
  nginx:
    image: nginx:1.27
    ports:
      - "8080:80"
    volumes:
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
    networks: [app-net]

  app:
    image: hashicorp/http-echo:1.0.0
    command: ["-listen=:8080", "-text=backend-v1"]
    networks: [app-net]

networks:
  app-net:
```

Nginx cần cấu hình proxy tới app:8080. Đảm bảo hai service cùng network; Nginx image tối giản có thể không cài sẵn getent hoặc nslookup, khi đó dùng debug container trong cùng network.

Tạo file nginx.conf cạnh Compose file để bắt đầu với upstream hostname tĩnh:

```nginx
server {
    listen 80;

    location / {
        proxy_pass http://app:8080;
    }
}
```

### Bước 2 — xác minh DNS và IP ban đầu

```bash
docker compose up -d
docker compose ps
docker compose exec nginx cat /etc/resolv.conf
docker compose exec nginx getent hosts app
```

Ghi lại IP mà service name app phân giải. Gửi request qua Nginx và xác nhận response từ backend v1.

### Bước 3 — quan sát IP sau khi recreate

```bash
docker compose up -d --force-recreate app
docker compose ps
docker compose exec nginx getent hosts app
```

Nếu IP thay đổi, DNS service name đang trỏ tới container mới. Nếu IP tình cờ được tái sử dụng, kiểm tra container ID và backend response; không kết luận DNS không cập nhật chỉ dựa vào IP.

### Bước 4 — so sánh Nginx upstream

Thử cấu hình upstream tĩnh và quan sát upstream_addr. Nếu Nginx vẫn dùng IP cũ, reload sau khi kiểm tra DNS mới hoặc chuyển sang dynamic resolver. So sánh response sau reload.

Không dùng docker compose restart nginx như bước mặc định; restart có thể che nguyên nhân và gây gián đoạn. Mục tiêu là chứng minh cơ chế resolve mà Nginx đang sử dụng.

### Bước 5 — kiểm tra dynamic resolver

Trong nhánh lab riêng, thay nội dung file nginx.conf bằng cấu hình dynamic resolver:

```nginx
resolver 127.0.0.11 valid=5s ipv6=off;
resolver_timeout 2s;

server {
    listen 80;

    location / {
        set $backend app:8080;
        proxy_pass http://$backend;
    }
}
```

Kiểm tra cấu hình trong container rồi reload Nginx để nạp bản mới:

```bash
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
```

Gửi request trước và sau khi recreate app. Theo dõi upstream_addr để xác nhận Nginx sử dụng địa chỉ mới sau khi resolver cache hết hạn.

### Bước 6 — dọn lab

```bash
docker compose down
```

Chỉ chạy lệnh trong đúng thư mục Compose của lab. Nếu dùng tài nguyên shared, xác nhận project name để không xóa container/network của ứng dụng khác.

## 12. Bảng xử lý và khôi phục

| Nguyên nhân | Cách xử lý | Xác minh sau sửa |
| --- | --- | --- |
| Resolver cache còn IP cũ | Đợi TTL hoặc flush đúng lớp cache sau khi xác nhận record mới | Query lại từ đúng resolver và network |
| Nginx upstream hostname tĩnh | Reload sau khi DNS cập nhật hoặc chuyển sang dynamic resolve | upstream_addr trỏ tới IP mới |
| Thiếu resolver khi proxy_pass dùng biến | Khai báo resolver reachable và resolver_timeout | nginx -t, request thực tế và error log |
| Nginx version không hỗ trợ upstream resolve | Nâng cấp phù hợp hoặc dùng mẫu variable proxy_pass | Kiểm tra nginx -v và nginx -t |
| Docker container khác network | Đưa service vào cùng user-defined network hoặc sửa service discovery | getent hosts trong Nginx container |
| Kubernetes sai namespace/FQDN | Dùng Service FQDN đúng namespace và cluster domain | nslookup từ Pod |
| Headless Service trả Pod IP mới | Bật dynamic resolve hoặc dùng ClusterIP Service nếu phù hợp | So sánh DNS answer, EndpointSlice và upstream_addr |
| NXDOMAIN bị cache | Xác nhận service/record tồn tại, chờ negative TTL hoặc xử lý cache đúng resolver | Query authoritative và recursive |
| Backend mới chưa Ready | Sửa readiness/selector/health và giữ backend cũ trong chuyển tiếp | EndpointSlice/health check có endpoint healthy |
| Connection keepalive còn tới IP cũ | Drain connection và đợi request/session kết thúc | Socket và log không còn backend cũ |
| DNS split-horizon | Dùng resolver đúng network và DNS view | So sánh response từ Pod/host/recursive resolver |
| DNS có cả A/AAAA nhưng một family lỗi | Kiểm tra route/firewall/listener IPv4/IPv6 hoặc điều chỉnh query policy | Test riêng IPv4 và IPv6 |

### Trình tự khoanh vùng nhanh

1. Ghi hostname, port, IP backend cũ và thời điểm triển khai.
2. Truy vấn A/AAAA từ authoritative DNS và recursive resolver.
3. Truy vấn lại từ đúng container/Pod chạy Nginx.
4. Kiểm tra /etc/resolv.conf, search domain, network và namespace.
5. Xác định upstream là hostname tĩnh, proxy_pass literal hay dynamic resolve.
6. Kiểm tra phiên bản Nginx và resolver/valid/resolve đang dùng.
7. Xem upstream_addr và socket để phân biệt DNS cache với connection cũ.
8. Kiểm tra Service/EndpointSlice/readiness hoặc Docker network.
9. Cập nhật resolver/upstream, reload/drain theo kế hoạch.
10. Xác nhận request mới tới backend mới, error rate giảm và backend cũ không còn traffic.

## 13. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1.** Vì sao container backend có IP mới nhưng Nginx vẫn kết nối tới IP cũ?

*Gợi ý:* Nginx có thể đã phân giải hostname lúc nạp upstream tĩnh và giữ địa chỉ đó; DNS record đổi không tự thay địa chỉ đã nạp.

**Bài 2.** TTL 30 giây có nghĩa mọi client chắc chắn đổi IP sau 30 giây không?

*Gợi ý:* Không. Resolver có min/max TTL, application cache, Nginx cache và connection đã mở có vòng đời riêng.

**Bài 3.** getent hosts và dig có thể trả kết quả khác nhau vì sao?

*Gợi ý:* getent đi qua NSS và có thể dùng /etc/hosts; dig truy vấn DNS resolver, do đó hai lệnh quan sát các đường phân giải khác nhau.

**Bài 4.** Khi nào resolver trong Nginx được dùng cho hostname trong proxy_pass?

*Gợi ý:* Khi hostname được phân giải động, ví dụ proxy_pass dùng biến; hostname literal không tự được refresh liên tục chỉ vì đã khai báo resolver.

**Bài 5.** valid=10s trong resolver có tác dụng gì?

*Gợi ý:* Ghi đè thời gian cache response DNS trong Nginx thành 10 giây.

**Bài 6.** Upstream server app:8080 khác server app:8080 resolve thế nào?

*Gợi ý:* Cách đầu thường phân giải khi load config; cách sau dùng dynamic resolve khi phiên bản hỗ trợ, cần resolver và shared-memory zone.

**Bài 7.** NGINX Open Source từ phiên bản nào hỗ trợ resolve cho upstream server?

*Gợi ý:* Từ 1.27.3; trước đó tính năng này có trong NGINX Plus.

**Bài 8.** Docker Compose service name có ổn định khi recreate container không?

*Gợi ý:* Tên service thường giữ nguyên trong network; IP container có thể đổi. Nginx vẫn cần cơ chế cập nhật DNS/upstream.

**Bài 9.** Kubernetes Service ClusterIP khác headless Service thế nào?

*Gợi ý:* Service thường trả ClusterIP ổn định và dataplane chọn Pod endpoint; headless Service trả địa chỉ endpoint trực tiếp qua DNS.

**Bài 10.** Vì sao DNS đã trả IP mới nhưng request vẫn tới IP cũ?

*Gợi ý:* Nginx có thể tái sử dụng TCP keepalive hoặc kết nối dài đã mở tới backend cũ.

**Bài 11.** Negative caching gây lỗi gì sau khi tạo service mới?

*Gợi ý:* Resolver có thể còn cache NXDOMAIN từ trước khi service tồn tại, khiến tên mới chưa resolve được ngay.

**Bài 12.** Nên xóa container cũ ngay khi container mới healthy không?

*Gợi ý:* Không nếu proxy còn cache IP hoặc có connection/request đang chạy. Giữ overlap, drain và chỉ xóa sau khi không còn traffic hợp lệ.

**Bài 13.** Vì sao truy vấn DNS từ laptop không đủ để xác nhận Nginx Pod phân giải đúng?

*Gợi ý:* Pod có resolver, namespace, search domain và DNS view khác máy laptop.

**Bài 14.** Cần xem biến log nào để biết Nginx kết nối backend IP nào?

*Gợi ý:* upstream_addr, kết hợp upstream_status và thời gian connect/response.

## 14. Checklist triển khai và kết luận

- [ ] Ghi hostname, record type, IP cũ/mới, TTL và thời điểm triển khai.
- [ ] Kiểm tra authoritative và recursive DNS response.
- [ ] Kiểm tra DNS từ đúng host/container/Pod chạy Nginx.
- [ ] Đối chiếu /etc/resolv.conf, NSS, search domain và split-horizon view.
- [ ] Xác định upstream hostname tĩnh hay dynamic resolve.
- [ ] Xác minh Nginx version trước khi dùng tham số upstream resolve.
- [ ] Khai báo resolver tin cậy, reachable và TTL phù hợp.
- [ ] Kiểm tra Docker network/service name hoặc Kubernetes Service/EndpointSlice.
- [ ] Phân biệt ClusterIP Service với headless Service trả Pod IP.
- [ ] Xem upstream_addr để xác nhận IP thực tế Nginx dùng.
- [ ] Kiểm tra keepalive và kết nối dài trước khi kết luận DNS cache còn cũ.
- [ ] Giữ backend cũ trong giai đoạn overlap; drain trước khi loại bỏ.
- [ ] Reload/reconfigure Nginx theo cách phù hợp sau khi kiểm tra cấu hình.
- [ ] Xác minh request mới tới backend mới, health/error rate và log.
- [ ] Lưu phương án rollback DNS/upstream và chỉ kết thúc chuyển đổi khi không còn traffic tới backend cũ.

**Kết luận:** DNS lỗi thời sau khi thay container hoặc triển khai upstream thường là kết quả của nhiều lớp trạng thái: resolver cache, cách Nginx nạp hostname, service discovery và connection upstream đang mở. Hãy truy vấn từ đúng môi trường, xác định Nginx đang dùng upstream tĩnh hay dynamic resolve, kiểm tra IP thực tế qua upstream_addr và tách biệt DNS cache với socket keepalive. Triển khai backend mới trước, giữ endpoint cũ trong thời gian overlap, drain có kiểm soát và chỉ loại bỏ backend cũ sau khi đã xác minh traffic chuyển hoàn toàn.

### Tài liệu tham khảo chính thức

- [NGINX — ngx_http_core_module: resolver](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver): DNS resolver, valid và resolver timeout.
- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream server, dynamic resolve, zone và keepalive.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_pass và cách xử lý URI/biến.
- [Docker — Networking overview](https://docs.docker.com/engine/network/): user-defined network và service/container name resolution.
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/): service discovery và IP thay đổi khi recreate container.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): Service DNS, Pod DNS và headless Service.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): danh sách endpoint của Service.
- [RFC 2308 — Negative Caching of DNS Queries](https://www.rfc-editor.org/rfc/rfc2308): negative caching cho NXDOMAIN/NODATA.
