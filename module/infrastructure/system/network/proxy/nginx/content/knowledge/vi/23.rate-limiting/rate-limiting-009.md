# Miễn trừ luồng cần thiết mà không tạo đường vượt giới hạn

## 1. Vì sao cần ngoại lệ trong rate limiting?

Nginx rate limiting giúp bảo vệ backend khỏi lưu lượng tăng đột biến, bot gửi request dồn dập hoặc client sử dụng API vượt mức dự kiến. Tuy nhiên, một số luồng vận hành cần được xử lý ổn định ngay cả khi giới hạn theo client đang hoạt động:

- Health check từ load balancer hoặc hệ thống giám sát cần kiểm tra trạng thái dịch vụ theo chu kỳ ngắn.
- Probe nội bộ cần gọi endpoint readiness/liveness để quyết định đưa instance vào hoặc rút instance khỏi pool.
- Một số callback hoặc webhook nội bộ có tần suất đã biết và cần một quota riêng.
- Endpoint quản trị/diagnostic chỉ dành cho mạng vận hành có thể cần chính sách khác với API public.

Nếu miễn trừ quá rộng, chính ngoại lệ có thể trở thành đường vượt giới hạn: client Internet giả mạo header, dùng User-Agent giống health checker, gọi một path công khai hoặc lợi dụng proxy trung gian để được miễn rate limit. Nếu không miễn trừ, health check có thể bị trả 429/503 khi traffic tăng, làm load balancer đánh dấu backend không khỏe và loại bỏ node đang hoạt động.

Bài này tập trung vào cách miễn trừ có điều kiện và có thể kiểm chứng. Nguyên tắc là xác định đúng luồng cần miễn, xác thực nguồn gửi bằng trust boundary, giới hạn phạm vi URI/method, và tiếp tục áp dụng những quota khác nếu hệ thống còn cần bảo vệ tổng thể.

```mermaid
flowchart TD
    R["Request đến Nginx"]
    I["Xác định client IP và request path/method"]
    E{"Có khớp điều kiện miễn trừ<br/>đã xác thực?"}
    K["Dùng key rate-limit bình thường"]
    X["Key rỗng cho zone được miễn"]
    L["Đánh giá các limit_req zone"]
    A{"Có vượt quota còn áp dụng?"}
    P["Cho request đi tiếp"]
    D["Từ chối theo limit_req_status"]
    R --> I --> E
    E -->|Không| K --> L
    E -->|Có| X --> L
    L --> A
    A -->|Không| P
    A -->|Có| D
```

Bài thuộc chương **Giới hạn lưu lượng** của module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

**Mục tiêu học tập:**

- Giải thích cách Nginx dùng leaky bucket để giới hạn request rate.
- Phân biệt miễn trừ một rate-limit zone với tắt toàn bộ cơ chế bảo vệ.
- Dùng key rỗng có điều kiện để không tính request vào một zone.
- Kết hợp method, URI và IP nguồn tin cậy để giới hạn ngoại lệ.
- Hiểu kế thừa của limit_req và các zone khác vẫn có thể áp dụng.
- Kiểm thử request được miễn, request gần giống nhưng không được miễn, và request vượt quota.

## 2. Cơ chế rate limiting trong Nginx

Module `ngx_http_limit_req_module` triển khai thuật toán leaky bucket. Directive `limit_req_zone` khai báo vùng trạng thái dùng chung (shared memory zone) và tốc độ cho phép; directive `limit_req` áp dụng zone vào request ở context phù hợp.

Ví dụ cơ bản:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;

    server {
        location /api/ {
            limit_req zone=per_ip burst=20 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
```

- `$binary_remote_addr` là key nhận diện client IP ở dạng nhị phân, gọn hơn dạng text.
- `zone=per_ip:10m` đặt tên zone và dung lượng shared memory.
- `rate=10r/s` đặt tốc độ trung bình 10 request mỗi giây cho mỗi key.
- `burst=20` cho phép một lượng request vượt nhịp tức thời được xếp vào burst.
- `nodelay` cho phép các request trong burst được chuyển tiếp ngay thay vì bị trì hoãn theo nhịp rò của bucket.

`burst` không phải miễn trừ. Khi hết phần burst cho phép, request tiếp theo vẫn bị từ chối. `nodelay` cũng không tắt rate limiting; nó chỉ thay đổi cách xử lý request nằm trong burst. Không dùng tăng burst vô hạn để xử lý health check hoặc traffic nền.

Mặc định, request vượt giới hạn bị trả status 503. Có thể đặt status khác, thường là 429 Too Many Requests cho API:

```nginx
limit_req_status 429;
```

Status code cần thống nhất với client, gateway và hệ thống quan sát. Một số health checker có thể xem mọi status khác 2xx là unhealthy; vì vậy endpoint health check phải có policy riêng phù hợp, không nên chỉ thay status để che lỗi rate limit.

## 3. Điều kiện quan trọng: key rỗng không được tính vào zone

Một tính năng hữu ích của `limit_req_zone` là request có giá trị key rỗng không được tính vào zone đó. Ta có thể dùng `map` để tạo key:

- Request bình thường nhận key là `$binary_remote_addr` và chịu rate limit.
- Request đã được xác định là luồng cần miễn nhận key rỗng.
- Nginx không tạo/cập nhật trạng thái rate limit cho key rỗng trong zone đó.

Ví dụ chỉ miễn chính xác URI health check:

```nginx
http {
    map $uri $limit_req_key {
        default   $binary_remote_addr;
        /healthz  "";
    }

    limit_req_zone $limit_req_key zone=api_per_ip:10m rate=10r/s;

    server {
        location / {
            limit_req zone=api_per_ip burst=20 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
```

Trong ví dụ này, `/healthz` không được tính vào zone `api_per_ip`; các URI khác vẫn được tính theo client IP.

### Phạm vi miễn trừ phải chính xác

`$uri` là URI đã chuẩn hóa, không chứa query string. Vì vậy `/healthz?probe=1` vẫn có `$uri` bằng `/healthz` và được miễn trong ví dụ. Nếu chỉ muốn miễn một method cụ thể, phải đưa method vào điều kiện map. Nếu endpoint có path gần giống như `/healthz/details`, nó không khớp exact key `/healthz` và vẫn bị giới hạn.

Không nên dùng regex rộng kiểu `~*health` hoặc miễn toàn bộ `/internal/` nếu các đường dẫn đó còn chứa API nghiệp vụ. Chỉ miễn endpoint probe tối thiểu, trả trạng thái ngắn gọn, không thực hiện truy vấn nặng và không tiết lộ thông tin nội bộ.

### Key rỗng chỉ miễn một zone

Nếu một request đồng thời chịu nhiều zone, key rỗng trong một zone chỉ loại request khỏi zone đó. Các zone khác vẫn hoạt động nếu key của chúng không rỗng. Đây là cách giữ quota tổng thể trong khi không để health check làm tiêu hao quota theo client.

## 4. Miễn health check chỉ từ IP probe tin cậy

Miễn mọi request tới `/healthz` có thể hợp lý nếu endpoint public thực sự cần công khai, nhưng thường health check chỉ nên được miễn cho nguồn probe đã xác định. Kết hợp IP nguồn, HTTP method và URI để tạo điều kiện chặt hơn.

```nginx
http {
    geo $remote_addr $is_trusted_probe {
        default 0;
        10.20.30.0/24       1;
        2001:db8:1200::/48  1;
    }

    map "$request_method:$is_trusted_probe:$uri" $limit_req_key {
        default $binary_remote_addr;
        "~^(GET|HEAD):1:/healthz$" "";
    }

    limit_req_zone $limit_req_key zone=api_per_ip:10m rate=10r/s;

    server {
        listen 8080;

        location / {
            limit_req zone=api_per_ip burst=20 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
```

Kết quả:

- GET hoặc HEAD tới đúng `/healthz` từ CIDR probe được miễn zone `api_per_ip`.
- POST tới `/healthz` vẫn bị tính quota.
- GET tới `/healthz/details` vẫn bị tính quota.
- Request từ IP ngoài các CIDR probe vẫn bị tính quota dù gửi đúng URI và method.
- Những request còn lại dùng `$binary_remote_addr` làm key.

CIDR trong ví dụ là dải dành cho tài liệu; thay bằng địa chỉ nguồn probe đã được xác minh. Nếu chỉ có một máy giám sát, ưu tiên một IP /32 hoặc /128 thay vì cấp cả subnet rộng. Duy trì danh sách này như cấu hình hạ tầng có kiểm soát thay vì nhận địa chỉ miễn trừ từ header do client tự gửi.

`geo` và `map` đặt trong `http` context. `limit_req_zone` cũng đặt trong `http`; `limit_req` đặt tại `http`, `server` hoặc `location`.

## 5. Không dùng header hoặc User-Agent do client tự chọn làm bằng chứng tin cậy

Một lỗi phổ biến là miễn rate limit dựa trên header tùy chỉnh:

```nginx
# Không an toàn nếu header này có thể do client Internet tự gửi.
map $http_x_health_check $limit_req_key {
    default "";
}
```

Client có thể tự thêm header đó bằng curl hoặc script. Nếu Nginx coi header là bằng chứng đủ để miễn, mọi người đều có thể tự mở đường bypass.

User-Agent cũng không phải cơ chế xác thực. Chuỗi `kube-probe/1.28`, `ELB-HealthChecker/2.0` hoặc tên monitoring agent có thể bị giả mạo. Chỉ dùng User-Agent làm tín hiệu phụ trong log/chẩn đoán, không làm điều kiện tin cậy duy nhất.

Nếu bắt buộc dựa vào header do load balancer gửi, phải bảo đảm:

- Listener nhận header chỉ truy cập được từ load balancer tin cậy bằng firewall/security group.
- Load balancer xóa header cùng tên do client gửi và tự ghi giá trị của nó.
- Nginx chỉ nhận traffic từ các peer đã xác minh.
- Có kiểm thử chứng minh client Internet không thể gửi trực tiếp header đó tới Nginx.

IP/CIDR nguồn trên đường kết nối được kiểm soát thường dễ kiểm chứng hơn. Nếu Nginx đứng sau proxy, phải hiểu chính xác địa chỉ mà Nginx đang dùng trước khi tạo allowlist.

## 6. Nginx sau load balancer: xác định đúng địa chỉ nguồn

Khi client kết nối qua load balancer, peer TCP mà Nginx nhìn thấy có thể là IP của load balancer. Nếu dùng `$remote_addr` trực tiếp, nhiều client khác nhau có thể bị gộp vào một key. Nếu miễn IP load balancer, có nguy cơ miễn tất cả request đi qua nó.

Có thể dùng Real IP module để lấy địa chỉ client từ một proxy đã tin cậy:

```nginx
http {
    set_real_ip_from 10.0.0.10;
    set_real_ip_from 10.0.0.11;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    geo $remote_addr $is_trusted_probe {
        default 0;
        10.20.30.15/32 1;
        2001:db8:1200::15/128 1;
    }

    map "$request_method:$is_trusted_probe:$uri" $limit_req_key {
        default $binary_remote_addr;
        "~^(GET|HEAD):1:/healthz$" "";
    }

    limit_req_zone $limit_req_key zone=api_per_ip:10m rate=10r/s;
}
```

Chỉ khai báo địa chỉ proxy thực sự thuộc quyền kiểm soát. Không dùng `set_real_ip_from 0.0.0.0/0;` hoặc tin mọi nguồn Internet. Proxy biên phải ghi đè/làm sạch X-Forwarded-For do client gửi để chuỗi địa chỉ không thể bị giả mạo.

Sau khi Real IP module xử lý, `$remote_addr` là địa chỉ client hiệu lực; `$realip_remote_addr` giữ địa chỉ peer ban đầu trước khi thay đổi. Nếu policy cần miễn một health checker chạy trực tiếp trên load balancer, hãy xác định nó xuất hiện ở biến nào trong kiến trúc thật. Không giả định địa chỉ trong header luôn là địa chỉ probe.

Real IP module không có trong mọi bản build; kiểm tra `nginx -V` và package trước khi sử dụng. Với PROXY protocol, listener và proxy phải được cấu hình đồng bộ; không bật listener nhận PROXY header trên cổng mở trực tiếp cho Internet.

## 7. Giữ một quota tổng thể trong khi miễn quota theo client

Một hệ thống có thể cần hai lớp giới hạn:

- Quota theo client IP để một client không chiếm hết tài nguyên API.
- Quota tổng theo virtual host hoặc nhóm dịch vụ để backend vẫn được bảo vệ khi có nhiều client đồng thời.

Ví dụ, health check được miễn quota theo IP nhưng vẫn bị tính vào quota tổng của server:

```nginx
http {
    geo $remote_addr $is_trusted_probe {
        default 0;
        10.20.30.15/32 1;
    }

    map "$request_method:$is_trusted_probe:$uri" $per_ip_key {
        default $binary_remote_addr;
        "~^(GET|HEAD):1:/healthz$" "";
    }

    limit_req_zone $per_ip_key zone=per_ip:10m rate=10r/s;
    limit_req_zone $server_name zone=per_server:10m rate=1000r/s;

    server {
        server_name api.example.test;

        location / {
            limit_req zone=per_ip burst=20 nodelay;
            limit_req zone=per_server burst=200;
            proxy_pass http://api_backend;
        }
    }
}
```

Trong ví dụ, request probe không tiêu hao trạng thái của zone `per_ip` vì key rỗng, nhưng vẫn dùng key `$server_name` trong zone `per_server`. Nhờ vậy một luồng probe không thể tạo vô hạn tải mà không chịu bất kỳ giới hạn tổng nào.

Nếu yêu cầu vận hành là probe phải được miễn cả quota tổng, cần thiết kế một zone riêng cho tổng lưu lượng không tính probe hoặc tách luồng probe sang virtual host/listener riêng được firewall giới hạn. Không xóa mọi giới hạn bằng cách miễn một key chung cho mọi request.

Các `limit_req` được khai báo tại cùng context có thể áp dụng đồng thời nhiều zone. Kiểm tra log và `$limit_req_status` để biết zone nào đã trì hoãn/từ chối request.

## 8. Kế thừa limit_req và ngoại lệ theo location

`limit_req` được kế thừa từ context cha nếu và chỉ nếu context hiện tại không khai báo bất kỳ directive `limit_req` nào. Điều này tạo ra một điểm dễ nhầm:

```nginx
server {
    limit_req zone=per_ip burst=20;

    location / {
        proxy_pass http://api_backend;
    }

    location /healthz {
        # Không khai limit_req ở đây không có nghĩa là miễn.
        proxy_pass http://health_backend;
    }
}
```

Location `/healthz` vẫn kế thừa rate limit từ server. Bỏ dòng `limit_req` khỏi location con không phải cách tắt giới hạn được khai báo ở cha.

Nếu location con khai một directive `limit_req` khác, các directive ở cấp cha không còn được kế thừa tại location đó. Điều này có thể vô tình bỏ mất quota quan trọng khác. Ví dụ:

```nginx
server {
    limit_req zone=per_ip burst=20;
    limit_req zone=per_server burst=200;

    location /healthz {
        limit_req zone=health_zone burst=5;
    }
}
```

Location này chỉ dùng các directive limit_req được khai báo ở chính nó; hai zone cấp server không được tự động ghép vào. Đây không phải một cách miễn an toàn nếu health_zone không được cấu hình chặt chẽ.

Với policy phức tạp, thường dễ kiểm soát hơn khi đặt các zone cần áp dụng tại một context chung và dùng key rỗng có điều kiện cho đúng zone cần miễn. Nếu dùng location riêng, hãy viết lại đầy đủ tất cả quota phải giữ và kiểm thử đường đi của URI sau rewrite/internal redirect.

## 9. Miễn trừ theo path có thể tạo lỗ hổng như thế nào?

Một quy tắc như:

```nginx
map $uri $limit_req_key {
    default   $binary_remote_addr;
    /api/health "";
}
```

sẽ miễn mọi client gọi đúng URI đó. Nếu endpoint có thể thực hiện truy vấn nặng, trả dữ liệu chi tiết hoặc bị gọi từ Internet, kẻ tấn công có thể tập trung traffic vào path được miễn.

Cần đánh giá:

- Endpoint có thật sự nhẹ và chỉ trả trạng thái tối thiểu không?
- Nó có bị public qua CDN, ingress hoặc virtual host khác không?
- Có cần chỉ miễn GET/HEAD thay vì mọi method không?
- Có cần giới hạn theo IP probe tin cậy không?
- Có cần quota tổng riêng để bảo vệ backend không?
- Có thể truy cập trực tiếp backend bỏ qua Nginx hay không?

Nếu chỉ cần load balancer kiểm tra backend, một health endpoint riêng chỉ mở trên mạng private thường an toàn hơn miễn path health check public. Tách listener/virtual host cho probe giúp áp dụng firewall và quota riêng, nhưng phải giữ các đường mạng và routing thực tế được giới hạn.

## 10. Dry run, logging và quan sát trạng thái rate limit

Trước khi triển khai policy miễn trừ, có thể chạy rate limiting ở chế độ dry run để quan sát request nào lẽ ra bị trì hoãn/từ chối mà không thực sự chặn chúng:

```nginx
limit_req_dry_run on;
limit_req_log_level notice;
limit_req_status 429;
```

`limit_req_dry_run on` cho phép Nginx ghi nhận trạng thái vượt giới hạn nhưng không từ chối request. Chỉ dùng trong giai đoạn đo/đánh giá; khi policy đã được kiểm chứng, đặt dry run off để giới hạn có hiệu lực.

`limit_req_dry_run` được bổ sung từ Nginx 1.17.1. Biến `$limit_req_status` được bổ sung từ Nginx 1.17.6; với bản cũ hơn, bỏ biến này khỏi log format hoặc nâng cấp Nginx trước khi dùng.

Có thể log trạng thái bằng biến `$limit_req_status` (có trong các phiên bản Nginx hỗ trợ biến này):

```nginx
log_format rate_audit
    '$remote_addr "$request" status=$status '
    'limit_req=$limit_req_status';

access_log /var/log/nginx/rate-audit.log rate_audit;
```

Các giá trị thường gặp của `$limit_req_status`:

| Giá trị | Ý nghĩa |
| --- | --- |
| `PASSED` | Request được xử lý mà không vượt trạng thái giới hạn |
| `DELAYED` | Request vượt nhịp nhưng được trì hoãn theo cấu hình |
| `REJECTED` | Request bị từ chối do vượt giới hạn |
| `DELAYED_DRY_RUN` | Lẽ ra bị trì hoãn nhưng dry run không trì hoãn thật |
| `REJECTED_DRY_RUN` | Lẽ ra bị từ chối nhưng dry run chỉ ghi nhận |

Không phải mọi bản Nginx cũ đều có biến này; kiểm tra version/module trước khi đưa vào log format. Log cần phân biệt URI health check, nguồn probe, status và kết quả từng zone nếu cần điều tra. Tránh log credential, Authorization header hoặc token.

## 11. Lab: miễn health check nội bộ nhưng vẫn giới hạn API

Lab này mô phỏng một API backend và một health probe. Chỉ GET/HEAD tới đúng /healthz từ một IP probe tin cậy được miễn zone theo client. Mọi request khác vẫn chịu quota theo IP; toàn bộ request vẫn chịu quota tổng của virtual host.

### Bước 1 — chuẩn bị backend thử nghiệm

Có thể dùng backend hiện có hoặc một HTTP server thử nghiệm lắng nghe trên 127.0.0.1:9200. Backend nên có:
- GET /healthz trả 200 OK với body ngắn là ok.
- GET /api/items trả dữ liệu giả và ghi nhận số request.
- Các method/path khác trả response đơn giản để quan sát.

Không đặt endpoint lab public và không dùng dữ liệu thật.

### Bước 2 — cấu hình Nginx

Đặt map, geo và limit_req_zone trong http context. Thêm server thử nghiệm:

```nginx
http {
    geo $remote_addr $is_trusted_probe {
        default 0;
        127.0.0.1/32 1;
        ::1/128 1;
    }

    map "$request_method:$is_trusted_probe:$uri" $per_ip_key {
        default $binary_remote_addr;
        "~^(GET|HEAD):1:/healthz$" "";
    }

    limit_req_zone $per_ip_key zone=api_per_ip:10m rate=2r/s;
    limit_req_zone $server_name zone=api_per_server:10m rate=20r/s;

    server {
        listen 127.0.0.1:8089;
        listen [::1]:8089;
        server_name rate-limit-lab;

        limit_req_status 429;
        limit_req zone=api_per_ip burst=3 nodelay;
        limit_req zone=api_per_server burst=10 nodelay;

        location / {
            proxy_pass http://127.0.0.1:9200;
        }
    }
}
```

Nếu file cấu hình chính đã có http {}, chỉ thêm directive vào context hiện tại; không tạo khối http thứ hai. Nếu dùng listener localhost, probe test từ chính máy đó sẽ có source 127.0.0.1 hoặc ::1; nếu thử từ container khác, thay bằng IP nguồn thực tế của probe. Không thêm cả dải rộng để làm lab dễ chạy.

### Bước 3 — kiểm tra và reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
```

Đảm bảo backend đang nghe port 9200 và Nginx kết nối được tới backend. Nếu không dùng systemd, dùng cơ chế reload phù hợp với môi trường.

### Bước 4 — xác minh health check được miễn quota theo IP

Gửi nhiều request health check:

```bash
for i in 1 2 3 4 5 6; do
    curl -i http://127.0.0.1:8089/healthz
done
curl -i 'http://[::1]:8089/healthz'
```

Các request này không tiêu hao zone api_per_ip vì key rỗng. Chúng vẫn chịu zone api_per_server, vì zone tổng dùng $server_name. Nếu vượt quota tổng, request vẫn có thể nhận 429.

### Bước 5 — xác minh API vẫn bị giới hạn

Gửi burst tới API:

```bash
for i in 1 2 3 4 5 6 7 8; do
    curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8089/api/items
done
```

Với rate 2r/s và burst 3 nodelay, một số request đầu có thể được chấp nhận; request vượt burst sẽ nhận 429. Kết quả chính xác phụ thuộc thời điểm gửi, trạng thái zone và các request khác trong cùng zone.

### Bước 6 — xác minh không miễn method/path gần giống

Thử POST tới health endpoint và GET tới path con:

```bash
curl -i -X POST http://127.0.0.1:8089/healthz
curl -i http://127.0.0.1:8089/healthz/details
```

Hai request này không khớp điều kiện miễn (method không phải GET/HEAD hoặc URI không exact), nên vẫn bị tính vào zone api_per_ip.

### Bước 7 — xác minh nguồn không tin cậy không được miễn

Trong lab localhost, cả request từ 127.0.0.1 và ::1 được xem là probe tin cậy để thuận tiện kiểm tra. Để chứng minh điều kiện nguồn, chạy Nginx trong môi trường staging có ít nhất một địa chỉ nguồn không thuộc CIDR probe, hoặc tạm bỏ địa chỉ loopback khỏi geo rồi gửi request từ host khác. Không giả lập IP bằng cách thêm X-Forwarded-For nếu chưa cấu hình Real IP và trust proxy đúng cách.

### Bước 8 — hoàn nguyên và xác nhận

- Chuyển limit_req_dry_run về off nếu đã bật trong giai đoạn quan sát.
- Xóa server/listener thử nghiệm nếu không còn cần.
- Xóa backend giả và cache/log lab nếu đã tạo.
- Chạy nginx -t trước khi reload cấu hình đã hoàn nguyên.
- Xác nhận health check production và quota API đều hoạt động theo policy dự kiến.

## 12. Chẩn đoán lỗi miễn trừ rate limit

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Health check vẫn nhận 429 | Key map không rỗng, method/path không khớp, hoặc quota tổng vẫn áp dụng | Log $limit_req_status, kiểm tra từng zone và giá trị map |
| Mọi request đều được miễn | Map trả chuỗi rỗng cho default hoặc regex quá rộng | Đặt default là $binary_remote_addr; dùng exact URI/method/IP |
| Client giả mạo header để được miễn | Header do client tự gửi được dùng làm trust signal | Bỏ header khỏi điều kiện; xác thực peer hoặc chỉ tin proxy đã làm sạch header |
| Mọi client qua LB đều được miễn | Nginx chỉ thấy IP LB và map miễn IP đó | Cấu hình Real IP đúng trust boundary hoặc tách health listener riêng |
| Health check được miễn per-IP nhưng vẫn 429 | Một zone khác (ví dụ quota tổng) vẫn đếm request | Kiểm tra mọi limit_req đang áp dụng; quyết định rõ zone nào cần miễn |
| Location /healthz vẫn chịu rate limit server | limit_req ở server được kế thừa | Dùng key rỗng có điều kiện hoặc khai đầy đủ policy ở context con |
| Thêm limit_req trong location làm mất quota khác | Location có directive riêng nên không kế thừa các limit_req từ cha | Khai lại tất cả zone cần áp dụng tại location |
| POST /healthz được miễn ngoài dự kiến | Map chỉ dựa vào URI, không xét method | Kết hợp $request_method với URI trong map |
| /healthz/details cũng được miễn | Regex/prefix match quá rộng | Dùng exact map key hoặc regex có neo ^ và $ |
| Rate limit không chia sẻ giữa workers | Các request dùng zone khác nhau hoặc cấu hình zone bị tách | Kiểm tra tên zone, shared memory và cấu hình đã nạp |
| Dry run vẫn cho request đi qua | Đây là hành vi mong đợi khi dry run bật | Chuyển limit_req_dry_run off sau khi đo và kiểm chứng |
| Không thấy $limit_req_status | Nginx version không hỗ trợ biến hoặc log format chưa dùng | Kiểm tra version và khai báo log format trong http |
| Probe làm tăng quota tổng | Zone tổng vẫn tính key $server_name | Xác nhận đây là policy dự kiến; nếu không, tạo policy tổng riêng cho probe |
| nginx -t báo unknown directive | Module limit_req không được build hoặc directive sai context | Kiểm tra nginx -V, module package và vị trí cấu hình |

### Trình tự khoanh vùng

1. Xác định tất cả zone và directive limit_req áp dụng cho request.
2. Ghi nhận method, URI chuẩn hóa, $remote_addr và peer ban đầu nếu có Real IP.
3. Kiểm tra map/geo cho đúng request; xác nhận default key không rỗng.
4. Kiểm tra zone nào nhận key rỗng và zone nào vẫn tính request.
5. Kiểm tra kế thừa limit_req giữa http/server/location.
6. Dùng dry run và $limit_req_status để quan sát trước khi bật chặn.
7. Chạy nginx -t, reload và thử lại cả request hợp lệ lẫn request giả mạo.

## 13. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1.** Một request có key rỗng trong limit_req_zone sẽ được xử lý thế nào?

*Gợi ý:* Request không được tính vào trạng thái của zone đó; nó vẫn có thể chịu các zone hoặc cơ chế bảo vệ khác.

**Bài 2.** Vì sao không nên dùng X-Health-Check: true do client gửi làm điều kiện miễn?

*Gợi ý:* Client có thể tự thêm header, nên nó không chứng minh nguồn gửi là probe tin cậy.

**Bài 3.** burst=20 nodelay có phải miễn rate limit không?

*Gợi ý:* Không. Burst chỉ cho phép một lượng request vượt nhịp tức thời; vượt burst vẫn bị từ chối.

**Bài 4.** Vì sao miễn đúng /healthz an toàn hơn miễn toàn bộ /health bằng regex rộng?

*Gợi ý:* Exact URI thu hẹp phạm vi và tránh miễn nhầm các endpoint con có chức năng nghiệp vụ.

**Bài 5.** Nếu miễn GET /healthz, POST /healthz có bị tính quota không?

*Gợi ý:* Có, nếu map kết hợp method và chỉ đánh dấu GET/HEAD là key rỗng.

**Bài 6.** Một probe IP tin cậy qua load balancer nhưng $remote_addr là IP client. Cần xem gì?

*Gợi ý:* Kiểm tra Real IP module, trusted proxy, header đã được làm sạch và địa chỉ hiệu lực mà geo/map thực sự đánh giá.

**Bài 7.** Tại sao nên giữ quota tổng khi miễn quota theo IP?

*Gợi ý:* Một probe hoặc nhiều probe không nên tạo tải không giới hạn lên backend; quota tổng vẫn bảo vệ capacity chung.

**Bài 8.** Nếu location con không khai limit_req, nó có kế thừa rate limit ở server không?

*Gợi ý:* Có. Directive được kế thừa khi context con không khai báo bất kỳ limit_req nào.

**Bài 9.** Nếu location con khai một limit_req riêng, các zone của server có tự động giữ lại không?

*Gợi ý:* Không. Khi location khai directive riêng, nó thay tập directive kế thừa; phải khai lại các zone cần giữ.

**Bài 10.** limit_req_dry_run on có trả 429 cho request vượt quota không?

*Gợi ý:* Không từ chối thật; nó ghi nhận trạng thái giả lập để quan sát policy trước khi bật enforcement.

**Bài 11.** Vì sao User-Agent không phải bằng chứng tin cậy của health checker?

*Gợi ý:* Bất kỳ client nào cũng có thể đặt User-Agent giống probe.

**Bài 12.** Probe được miễn zone per-IP nhưng vẫn nhận 429. Nguyên nhân nào cần kiểm tra trước?

*Gợi ý:* Có thể zone per-server hoặc zone khác vẫn áp dụng; xem mọi directive và $limit_req_status.

## 14. Checklist triển khai và kết luận

- [ ] Liệt kê rõ luồng cần miễn: probe nào, endpoint nào, method nào và vì sao.
- [ ] Dùng key rỗng có điều kiện để bỏ request khỏi đúng limit_req_zone cần miễn.
- [ ] Giữ default key là $binary_remote_addr hoặc key quota dự kiến cho mọi request còn lại.
- [ ] Ưu tiên exact URI và GET/HEAD; không miễn path rộng hoặc regex mơ hồ.
- [ ] Chỉ tin nguồn probe trong CIDR đã xác minh; nếu qua proxy, cấu hình Real IP đúng trust boundary.
- [ ] Không dùng header hoặc User-Agent do client tự chọn làm bằng chứng miễn trừ duy nhất.
- [ ] Kiểm tra các zone khác; key rỗng trong một zone không miễn các zone còn lại.
- [ ] Giữ quota tổng nếu cần bảo vệ capacity backend.
- [ ] Hiểu limit_req kế thừa; location con không khai directive vẫn nhận cấu hình từ cha.
- [ ] Nếu location khai limit_req riêng, khai lại mọi zone cần duy trì.
- [ ] Dùng dry run và $limit_req_status để đo trước khi bật enforcement.
- [ ] Kiểm thử request được miễn, sai method, path gần giống, nguồn không tin cậy và burst vượt quota.
- [ ] Chạy nginx -t, reload và theo dõi log sau triển khai.

**Kết luận:** Miễn trừ rate limit an toàn cần được xác định bằng nhiều điều kiện có thể kiểm chứng: nguồn probe tin cậy, method phù hợp và URI chính xác. Với Nginx, map có thể trả key rỗng để request không bị tính vào một limit_req_zone; các zone khác vẫn tiếp tục bảo vệ hệ thống. Không dùng header hoặc User-Agent do client tự chọn làm bằng chứng tin cậy, không nhầm burst/nodelay với miễn trừ, và nhớ rằng limit_req ở location có quy tắc kế thừa riêng. Hãy quan sát bằng dry run và log trạng thái, thử cả các request gần giống nhưng không được miễn, rồi mới bật enforcement.

### Tài liệu tham khảo chính thức

- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): limit_req_zone, key rỗng, limit_req, burst, dry run và trạng thái.
- [NGINX — ngx_http_map_module](https://nginx.org/en/docs/http/ngx_http_map_module.html): tạo biến điều kiện bằng map.
- [NGINX — ngx_http_geo_module](https://nginx.org/en/docs/http/ngx_http_geo_module.html): phân loại địa chỉ IPv4/IPv6.
- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): xác định client IP sau trusted proxy.
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): log_format, access_log và biến quan sát.
