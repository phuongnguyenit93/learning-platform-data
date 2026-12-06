# DNS nội bộ container, tên dịch vụ và địa chỉ thay đổi khi triển khai

## 1. Bài toán: tên dịch vụ không đổi nhưng container đã có IP mới

Một reverse proxy Nginx được triển khai cùng ứng dụng API trong môi trường container. Ban đầu:

~~~text
Client -> Nginx -> api (172.20.0.5:8080)
~~~

Sau khi triển khai bản API mới, container cũ bị thay thế. Tên dịch vụ `api` vẫn tồn tại trong hệ thống điều phối, nhưng container mới có địa chỉ `172.20.0.9`:

~~~text
Trước deploy: api -> 172.20.0.5
Sau deploy:   api -> 172.20.0.9
~~~

Ứng dụng mới có thể hoàn toàn khỏe mạnh, nhưng Nginx vẫn gặp lỗi `502 Bad Gateway` khi tiếp tục mở kết nối tới địa chỉ cũ. Người vận hành nhìn thấy `proxy_pass http://api:8080;` và thắc mắc: **Nginx dùng tên `api`, sao lại không tự tìm IP mới?**

Để trả lời, cần phân biệt ba cơ chế:

1. **Service discovery:** nền tảng container công bố tên dịch vụ và những địa chỉ đang phục vụ tên đó.
2. **DNS resolution:** Nginx hoặc hệ điều hành tra tên để nhận địa chỉ IP.
3. **Vòng đời địa chỉ trong Nginx:** thời điểm Nginx phân giải tên, thời gian giữ kết quả và cơ chế cập nhật địa chỉ khi DNS thay đổi.

Trong module **NETWORK_PROXY_NGINX**, hiểu cơ chế này giúp vận hành reverse proxy trước các backend liên tục restart, scale và rollout, đồng thời hỗ trợ cấu hình `upstream`, cân bằng tải, TLS/HTTPS, WebSocket, gRPC, caching, logging và chẩn đoán lỗi.

**Mục tiêu học tập:** sau bài này, người học có thể giải thích DNS nội bộ container, phân biệt tên service với IP container, cấu hình Nginx phù hợp với môi trường DNS động, biết khi nào cần `resolver`, `resolve` hoặc reload, và kiểm tra sự cố DNS/upstream mà không nhầm với lỗi ứng dụng.

## 2. Những khái niệm dễ nhầm

| Khái niệm | Vai trò | Có ổn định sau triển khai không? |
| --- | --- | --- |
| Tên dịch vụ, ví dụ `api` | Định danh logic trong một phạm vi mạng/namespace | Thường ổn định nếu service còn tồn tại |
| Container ID | Định danh một instance container cụ thể | Thường thay khi tạo container mới |
| IP container/pod | Địa chỉ mạng gắn với instance | Có thể đổi khi restart, replace hoặc reschedule |
| DNS A/AAAA record | Ánh xạ tên sang địa chỉ IPv4/IPv6 | Có thể đổi theo trạng thái service và cách mạng hoạt động |
| DNS TTL | Khoảng thời gian kết quả có thể được cache theo chính sách | Có thể ngắn hoặc dài, tùy DNS và resolver |
| Nginx `upstream` | Nhóm backend dùng để chọn kết nối | Tên nhóm có thể ổn định; danh sách peer phải được quản lý |
| Nginx `resolver` | DNS resolver dùng cho các cơ chế phân giải runtime được hỗ trợ | Không tự bật cập nhật mọi tên đã khai báo tĩnh |
| Kubernetes `Service` thường | Tên DNS và IP ảo (ClusterIP) điều phối tới pod endpoint | IP ảo thường ổn định trong vòng đời Service; pod IP thay đổi |
| Kubernetes headless Service | Tên DNS trả về IP endpoint/pod thay vì IP ảo | Danh sách IP có thể thay khi pod được thay thế |

**Tên logic khác IP vật lý.** Đó là lý do không nên viết cứng IP container trong cấu hình production khi môi trường có thể tái tạo container.

### Nhìn từ phía Nginx

~~~mermaid
flowchart LR
    C["Client"] --> N["Nginx reverse proxy"]
    N -->|"Tra DNS khi cơ chế cho phép"| D["DNS nội bộ"]
    D -->|"api -> IP hiện hành"| N
    N -->|"HTTP tới IP được chọn"| A["Container API"]
    A -->|"Có thể bị thay thế"| B["Container API mới, IP mới"]
~~~

Nginx không hỏi DNS cho **mọi request** chỉ vì cấu hình có tên miền. Cách tra và cập nhật phụ thuộc vào dạng `proxy_pass`, cấu hình `upstream`, phiên bản Nginx và các bộ cache DNS liên quan.

## 3. DNS nội bộ trong Docker: tên dịch vụ hoạt động thế nào?

### 3.1. DNS tồn tại trong phạm vi mạng

Trong Docker sử dụng **user-defined network** (bao gồm mạng do Docker Compose tạo), container có thể phân giải tên container hoặc network alias phù hợp trong phạm vi mạng chung. Docker thường cung cấp DNS nội bộ qua địa chỉ **`127.0.0.11` từ bên trong container** trên các mạng loại này.

Điều này dẫn tới các nguyên tắc:

- Nếu Nginx và API cùng tham gia một user-defined Docker network, Nginx thường có thể gọi API theo tên dịch vụ/alias phù hợp.
- Nếu hai container nằm ở những mạng cô lập không có mạng chung, tên có thể không phân giải được và kết nối cũng không có đường đi.
- `127.0.0.11` là địa chỉ resolver theo ngữ cảnh **bên trong container Docker**, không phải máy chủ DNS phổ quát cho mọi hệ điều hành, Kubernetes hay máy host.
- `127.0.0.1` trong container Nginx là loopback của **chính container Nginx**, không phải container API hay máy host.

Ví dụ `proxy_pass http://127.0.0.1:8080;` chỉ hợp lý nếu backend lắng nghe trong **cùng network namespace**, hoặc có cấu hình mạng đặc biệt. Với hai container thông thường riêng biệt, cần dùng tên service hoặc địa chỉ mà Nginx thực sự có thể kết nối.

### 3.2. Docker Compose: sử dụng tên service, không buộc vào IP

Ví dụ minh họa `compose.yaml`:

~~~yaml
services:
  gateway:
    image: nginx:stable
    ports:
      - "8088:8088"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      - api
    networks:
      - appnet

  api:
    image: example/demo-api:1.0
    expose:
      - "8080"
    networks:
      - appnet

networks:
  appnet: {}
~~~

**Đây là ví dụ kiến trúc, không phải dự án có sẵn để chạy ngay:** image `example/demo-api:1.0` chỉ là placeholder; `nginx.conf` phải được người học tạo đúng context, còn ứng dụng phải lắng nghe trên cổng 8080. Hai service cùng ở `appnet`, nên trong container `gateway`, tên `api` có thể được phân giải bởi DNS nội bộ của mạng.

Địa chỉ `8088` là cổng HTTP mà Nginx dự kiến lắng nghe. Dòng `expose` mô tả cổng ứng dụng nội bộ, không phải điều kiện bắt buộc để container cùng mạng kết nối với nhau: điều cần thiết là backend thực sự lắng nghe địa chỉ/giao diện phù hợp.

Một cấu hình Nginx cơ bản, đặt bên trong context `http`:

~~~nginx
server {
    listen 8088;
    server_name app.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://api:8080;
    }
}
~~~

**Điều đúng:** tên `api` giúp tránh viết cứng IP.

**Điều chưa đủ:** dạng `proxy_pass http://api:8080;` trực tiếp như trên thường được Nginx phân giải khi đọc/nạp cấu hình theo cơ chế tĩnh. Nếu IP của `api` đổi sau đó, Nginx không nhất thiết tự cập nhật địa chỉ đã nạp.

### 3.3. `depends_on` có giải quyết lỗi DNS và readiness không?

`depends_on` trong Compose hỗ trợ quản lý thứ tự tạo/khởi động hoặc phụ thuộc theo cấu hình; nó **không mặc định đảm bảo API đã sẵn sàng nhận HTTP request**. API có thể vừa khởi động, chưa mở cổng hoặc chưa kết nối database xong.

Ngay cả khi Compose chờ API đạt một health condition được khai báo, đó cũng không thay thế **cơ chế Nginx cập nhật địa chỉ DNS về sau** khi API được thay thế lần nữa.

Phải giải quyết độc lập:

1. DNS tên service có trả IP phù hợp không?
2. Nginx có cập nhật kết quả khi DNS đổi không?
3. Backend ở IP mới có sẵn sàng nhận request không?

## 4. Vì sao IP container đổi sau deploy?

Container thường là instance có thể bị thay thế:

~~~mermaid
sequenceDiagram
    participant O as Orchestrator/Compose
    participant D as DNS nội bộ
    participant N as Nginx
    participant A as API cũ
    participant B as API mới
    Note over D,A: Trước deploy: api -> 172.20.0.5
    N->>A: Request tới 172.20.0.5
    O->>B: Tạo container mới
    O->>A: Dừng/xóa container cũ
    O->>D: Cập nhật bản ghi api -> 172.20.0.9
    Note over N: Nếu lưu IP tĩnh, Nginx có thể vẫn dùng .5
    N->>A: Kết nối tới IP cũ
    Note over N,A: Kết nối lỗi: có thể 502
    N->>D: Re-resolve nếu cơ chế DNS động được cấu hình
    D-->>N: 172.20.0.9
    N->>B: Request mới tới IP mới
~~~

Sơ đồ đơn giản hóa thứ tự rollout và DNS; trong thực tế các bước có thể chồng lấn. Không phải mọi lần restart đều đổi IP, nhưng **không có cơ sở coi IP của container là định danh vĩnh viễn**.

Nếu dùng nhiều replica cùng service name, DNS có thể trả nhiều địa chỉ tùy nền tảng. Việc Nginx nhận được nhiều A records không đảm bảo ứng dụng nào cũng có cùng dữ liệu, đúng version hoặc đáp ứng health check; đó là yêu cầu riêng của kiến trúc backend.

## 5. Vấn đề cốt lõi trong Nginx: phân giải lúc nạp cấu hình hay lúc chạy?

### 5.1. Tên upstream khai báo tĩnh

~~~nginx
upstream api_pool {
    server api:8080;
}

server {
    listen 8088;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://api_pool;
    }
}
~~~

Hai tên ở ví dụ này có vai trò khác nhau:

- `api_pool` là **tên logic upstream do Nginx đặt**.
- `api` trong `server api:8080;` là **tên backend cần được phân giải thành địa chỉ mạng**.

Nếu dùng `server api:8080;` không có cơ chế phân giải lại động, DNS thường được tra khi Nginx nạp cấu hình. Khi container API đổi IP, Nginx có thể tiếp tục dùng địa chỉ cũ cho đến khi cấu hình được nạp lại hoặc có cơ chế cập nhật được cấu hình.

**Quan trọng:** chỉ thêm dòng `resolver 127.0.0.11;` vào `http` mà vẫn để mọi upstream server ở chế độ tĩnh không đồng nghĩa Nginx tự làm mới DNS cho những tên đó.

### 5.2. Tên trực tiếp trong `proxy_pass`

~~~nginx
location /api/ {
    proxy_pass http://api:8080;
}
~~~

Đây là cấu hình dễ đọc, nhưng khi dùng hostname **cố định** trong `proxy_pass`, Nginx thường xác định địa chỉ trong lúc đọc cấu hình. Không nên suy rằng mỗi request sẽ có một truy vấn DNS mới.

Nếu tên backend chưa thể phân giải tại thời điểm cấu hình được nạp, Nginx có thể báo lỗi như `host not found in upstream` và không khởi động/reload được như mong muốn. Đây là lỗi **phân giải tên**, khác với lỗi `connection refused` khi đã có IP nhưng ứng dụng chưa lắng nghe.

### 5.3. Ba chiến lược xử lý IP động

| Chiến lược | Cơ chế | Trường hợp phù hợp | Lưu ý |
| --- | --- | --- | --- |
| Tên tĩnh + reload Nginx | Cấu hình nạp lại, phân giải lại hostname | Môi trường deploy có quy trình reload an toàn | Phải chủ động tổ chức reload sau khi DNS/membership thay đổi |
| `proxy_pass` có biến + `resolver` | Runtime resolver tra hostname qua cơ chế có biến | Muốn tránh giữ IP cũ ở cấu hình tĩnh | Quy tắc URI và TLS với biến cần kiểm tra; không lấy đích từ client |
| `upstream server ... resolve` + `zone` + `resolver` | Nginx giám sát thay đổi địa chỉ DNS của thành viên upstream | Muốn nhóm upstream được cập nhật theo DNS | Phụ thuộc phiên bản/bản build; cần kiểm tra khả năng hỗ trợ |

Các cách này **không bảo đảm zero downtime** nếu upstream mới chưa ready, resolver không truy cập được DNS hoặc mọi endpoint đều hỏng.

## 6. Cách 1: tên tĩnh và reload theo quy trình triển khai

Một cách đơn giản là giữ tên service, song đảm bảo deploy controller hoặc quy trình vận hành **reload Nginx có kiểm soát** khi DNS/backend thay đổi:

~~~nginx
upstream api_pool {
    server api:8080;
}

server {
    listen 8088;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://api_pool;
    }
}
~~~

Quy trình suy nghĩ:

1. Tạo backend mới, đảm bảo DNS của service phân giải đúng trong **mạng mà Nginx đang ở**.
2. Đảm bảo ứng dụng mới đủ readiness, không chỉ có container đang ở trạng thái running.
3. Kiểm tra `nginx -t` với đúng binary/prefix/config.
4. Reload Nginx an toàn để tạo worker mới với cấu hình và địa chỉ được nạp lại.
5. Quan sát kết nối cũ, status 5xx, thời gian upstream và log ứng dụng.

Trong hệ thống Linux có systemd có thể dùng `systemctl reload nginx` cho đúng service. Trong container, cách gửi tín hiệu reload cho Nginx master phụ thuộc entrypoint và hệ thống điều phối; phải tránh reload nhầm Nginx khác.

**Ưu điểm:** ít directive, dễ hiểu, có thể phù hợp với image/bản Nginx cũ.

**Hạn chế:** cần tự động hóa tại thời điểm đúng; nếu backend được thay thế giữa hai lần reload, Nginx có thể giữ IP cũ. Reload cũng không tự chữa DNS đang lỗi hoặc một ứng dụng chưa ready.

## 7. Cách 2: runtime resolver với `proxy_pass` có biến

Một dạng cấu hình cho Nginx **trong container Docker user-defined network**:

~~~nginx
server {
    listen 8088;
    server_name app.example.test;

    # DNS nội bộ Docker, ví dụ này chỉ phù hợp trong container
    # có resolver 127.0.0.11.
    resolver 127.0.0.11 valid=10s ipv6=off;
    resolver_timeout 3s;

    location /api/ {
        # Đích được cấu hình cố định, không lấy từ query/header client.
        set $api_backend "api:8080";

        proxy_set_header Host $host;
        proxy_pass http://$api_backend;
    }
}
~~~

Trong ví dụ, `proxy_pass` có biến khiến Nginx sử dụng cơ chế phân giải hostname ở runtime khi đích không khớp một upstream group đã đặt tên. `resolver` cung cấp máy chủ DNS cho cơ chế này; Nginx có thể lưu kết quả và làm mới theo thời gian sống đã cấu hình.

**Các chi tiết quan trọng:**

- `127.0.0.11` là ví dụ đúng **bên trong container Docker trên mạng hỗ trợ embedded DNS**, không dùng nguyên xi cho Nginx chạy trên host hoặc pod Kubernetes.
- `valid=10s` chỉ định khoảng thời gian Nginx coi kết quả DNS là hợp lệ cho resolver này, ghi đè thời gian cache theo TTL mặc định. Nó **không bảo đảm** quá 10 giây là mọi request đã chuyển sang backend mới.
- `resolver_timeout 3s` giới hạn thời gian đợi DNS trong phạm vi giải quyết tên theo cơ chế này; không phải timeout kết nối TCP tới backend.
- `ipv6=off` chỉ nên dùng khi mạng lab chỉ có IPv4 và chưa hỗ trợ IPv6; mạng dual-stack cần đánh giá lại.
- URL `proxy_pass http://$api_backend;` **không chỉ rõ một URI thay thế**. Khi sử dụng biến và muốn strip/add prefix hoặc rewrite URI, phải kiểm tra riêng ngữ nghĩa `proxy_pass` và URI thực nhận của backend.

Nếu một upstream group trùng tên với giá trị biến, Nginx có thể ưu tiên nhóm upstream đã khai báo; do đó ví dụ dùng hostname service `api` riêng và **không khai báo upstream group cùng tên**. Điều đó giúp kiểm tra chính xác hành vi runtime DNS.

### Lựa chọn URI cần được quyết định rõ

Khi client gọi `GET /api/users?page=2`, backend có thể được thiết kế để nhận:

- `/api/users?page=2`: giữ nguyên tiền tố `/api/`.
- `/users?page=2`: bỏ tiền tố public `/api/`.

Với một prefix location tĩnh thông thường, `proxy_pass http://api:8080;` và `proxy_pass http://api:8080/;` có quy tắc khác nhau. Khi đưa **biến** vào `proxy_pass`, Nginx có những quy tắc đặc biệt về phần URI; không nên thêm dấu `/` cuối theo trực giác.

Nếu cần một URI cụ thể với dạng biến, có thể xây URI theo một hợp đồng đã kiểm thử, nhưng phải xem xét chuẩn hóa URI, query string và trường hợp URL được mã hóa. Không dùng `$request_uri` hay URI do client cung cấp làm **hostname/đích mạng**.

### Hiệu năng và tính đúng đắn

`resolver` không có nghĩa mỗi request đều gửi một DNS query: Nginx có cache kết quả theo TTL/`valid`. Giảm `valid` quá thấp tăng tần suất tra DNS, tải DNS và sự nhạy cảm với sự cố resolver; tăng quá dài khiến IP cũ có thể bị giữ lâu hơn. Cần chọn dựa trên vòng đời triển khai, TTL, khả năng DNS và độ trễ chấp nhận được.

Kể cả khi IP đã cập nhật, các kết nối đã thiết lập tới backend cũ không tự biến thành kết nối tới backend mới. Kết nối keepalive hoặc response streaming cần được xử lý theo vòng đời kết nối riêng.

## 8. Cách 3: thành viên `upstream` có `resolve`

Với phiên bản Nginx hỗ trợ cơ chế này, có thể cấu hình backend **theo tên** nhưng để danh sách địa chỉ của peer được cập nhật khi DNS đổi:

~~~nginx
# Đặt trong http.
upstream api_pool {
    zone api_pool 64k;

    resolver 127.0.0.11 valid=10s ipv6=off;
    resolver_timeout 3s;
    server api:8080 resolve;
}

server {
    listen 8088;
    server_name app.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://api_pool;
    }
}
~~~

Giải thích:

1. `upstream api_pool` tạo một nhóm logic được `proxy_pass` tham chiếu.
2. `zone api_pool 64k;` tạo vùng nhớ chia sẻ cho trạng thái nhóm; đây là yêu cầu quan trọng khi muốn danh sách địa chỉ backend thay đổi động trong kiểu cấu hình này.
3. `server api:8080 resolve;` yêu cầu theo dõi thay đổi địa chỉ gắn với tên backend.
4. `resolver` xác định DNS có thể truy vấn từ đúng môi trường đang chạy Nginx.
5. Các request HTTP tới `/api/` được gửi tới địa chỉ thành viên hiện hành của nhóm.

**Điều kiện phiên bản đặc biệt quan trọng:** tính năng `resolve` cho thành viên HTTP upstream từng thuộc chức năng thương mại và đã được hỗ trợ trong Nginx Open Source từ dòng **1.27.3**. Khả năng sử dụng cũng có thể khác theo bản phân phối, build hoặc gói vận hành. Trước khi dùng ví dụ, hãy kiểm tra Nginx thực tế bằng `nginx -V`, `nginx -t` và tài liệu đúng phiên bản. Các bản cũ có thể báo không hiểu `resolve`, hoặc không cho phép `resolver` ở context `upstream`.

Không tự kết luận rằng mọi image gắn nhãn `nginx:stable` đều có đúng tính năng mong muốn: tag image có thể đổi, môi trường có package riêng và bạn cần xác minh binary đang chạy.

### Khi nào nhóm upstream động có lợi?

So với việc khai báo hostname bằng biến trong `proxy_pass`, kiểu `upstream ... resolve` giữ được cấu trúc nhóm đích, phục vụ việc cấu hình cân bằng tải, metadata về peer và chính sách lỗi theo những tính năng được hỗ trợ. Nó hữu ích khi nhiều location dùng chung một backend group mà membership dựa vào DNS có thể đổi.

Tuy nhiên:

- DNS không tự chứng minh một peer đang **healthy** về nghiệp vụ.
- Nginx cần thời gian nhận và áp dụng bản ghi mới; TTL/resolver quyết định một phần khoảng này.
- Một DNS A record có nhiều địa chỉ không bảo đảm mọi replica phục vụ cùng API hoặc có dữ liệu nhất quán.
- Không thể dùng một cấu hình hỗ trợ dynamic DNS để thay cho readiness, retry và chính sách triển khai backend.

## 9. Kubernetes: Service DNS khác địa chỉ pod

### 9.1. Service thông thường (ClusterIP)

Trong Kubernetes, một Service thường có DNS name và một địa chỉ ClusterIP ảo. Ví dụ:

~~~text
api.backend.svc.cluster.local -> 10.96.32.17  (ví dụ ClusterIP)

Pod A -> 10.244.1.12
Pod B -> 10.244.3.20
~~~

Các IP chỉ là minh họa, không phải giá trị mặc định của cụm Kubernetes. Nginx trong cluster kết nối tới **ClusterIP** của Service; dataplane Kubernetes lựa chọn các endpoint pod theo cơ chế của cluster.

Khi Pod A được thay bằng Pod C có IP khác, **ClusterIP của Service có thể vẫn giữ nguyên**. Trong trường hợp này, Nginx không nhất thiết phải phân giải lại service DNS chỉ vì IP pod đổi; cập nhật endpoint thường được thực hiện bởi hệ thống điều phối mạng của Kubernetes.

Sơ đồ:

~~~mermaid
flowchart LR
    N["Nginx pod"] -->|"api.backend.svc.cluster.local"| S["Service ClusterIP"]
    S --> E1["API Pod A"]
    S --> E2["API Pod B"]
    E2 -.-> E3["Pod B được thay bằng Pod C"]
    S -.->|"Danh sách endpoints thay đổi"| E3
~~~

Vì vậy, câu "Kubernetes pod đổi IP thì Nginx bắt buộc phải bật `resolve`" là **quá tổng quát**. Nếu Nginx gọi ClusterIP của Service bình thường, nhiều thay đổi pod được che bởi Service và hệ thống mạng.

### 9.2. Service headless

Với một **headless Service** (`clusterIP: None`), DNS thường trả về địa chỉ các endpoint/pod đủ điều kiện, thay vì một ClusterIP chung:

~~~text
api-headless.backend.svc.cluster.local
    -> 10.244.1.12
    -> 10.244.3.20
~~~

Khi pod thay đổi, tập IP do DNS công bố có thể thay. Nếu Nginx dùng dạng headless này và giữ kết quả DNS tĩnh quá lâu, nó có nguy cơ tiếp tục gọi pod cũ; cần áp dụng chiến lược phân giải lại thích hợp.

**Lưu ý về readiness:** Kubernetes có cơ chế quản lý endpoints theo trạng thái của pod và Service; không nên coi mọi record DNS là bảo đảm endpoint thực hiện nghiệp vụ thành công. Các tham số như `publishNotReadyAddresses` và cách triển khai Service có thể thay đổi tập địa chỉ được công bố.

### 9.3. Tên trong cùng namespace và khác namespace

Ví dụ Nginx nằm trong namespace `frontend`, API nằm trong namespace `backend`:

~~~text
api.backend.svc.cluster.local
~~~

Tên ngắn `api` thường dựa vào search domains trong cùng namespace của pod; Nginx ở namespace khác không nên mặc định tên `api` sẽ tìm đúng service mong muốn. Dùng FQDN phù hợp giúp tránh phụ thuộc vào search path khó quan sát.

Hậu tố `cluster.local` là cấu hình phổ biến nhưng **không được đảm bảo cho mọi cluster**: domain cluster có thể khác. Kiểm tra thông tin DNS thực tế của môi trường trước khi sao chép FQDN.

### 9.4. Chọn địa chỉ DNS resolver trong Kubernetes

Trong pod Kubernetes, DNS resolver thường được cấu hình qua `/etc/resolv.conf`, với nameserver là IP của dịch vụ DNS cluster (hoặc cơ chế DNS cục bộ phù hợp).

Ví dụ minh họa, **không dán nguyên IP nếu chưa kiểm tra môi trường**:

~~~nginx
# Chỉ ví dụ: 10.96.0.10 phải là IP DNS thực tế của cluster.
resolver 10.96.0.10 valid=10s ipv6=off;
resolver_timeout 3s;
~~~

Không dùng `127.0.0.11` của Docker embedded DNS làm mặc định cho một pod Kubernetes. Nếu sử dụng NodeLocal DNSCache, custom DNS hoặc chính sách mạng khác, resolver phù hợp cũng có thể khác.

## 10. So sánh Docker Compose, Kubernetes ClusterIP và headless Service

| Môi trường | Tên backend ví dụ | DNS thường trả về | Khi backend instance thay đổi |
| --- | --- | --- | --- |
| Docker Compose user-defined network | `api` | IP container/nhóm replica của service trong network | IP có thể đổi; Nginx cần xử lý khi kết quả DNS cũ không còn đúng |
| Kubernetes Service thường | `api.backend.svc.cluster.local` | ClusterIP ảo của Service | Pod IP có thể đổi mà ClusterIP vẫn giữ, dataplane điều phối endpoints |
| Kubernetes headless Service | `api-headless.backend.svc.cluster.local` | IP endpoint/pod | DNS answer có thể thay theo danh sách pod; Nginx có thể cần cập nhật |
| IP backend viết cứng | `10.20.1.10` | Không tra DNS | Khi IP đổi, cấu hình phải được sửa/triển khai lại |

**Không có một câu trả lời "luôn dùng `resolver 127.0.0.11`" đúng cho cả ba môi trường.** Trước hết phải biết Nginx đang chạy ở đâu, backend name được DNS nào quản lý và DNS name đó đại diện cho IP container hay địa chỉ dịch vụ ổn định.

## 11. DNS TTL, `valid` và các khoảng gián đoạn

DNS resolver có thể cache kết quả theo TTL do DNS server công bố. Khi dùng directive `resolver`, Nginx có thể lấy thời gian sống từ DNS hoặc được cấu hình `valid` để thay khoảng cache theo nhu cầu:

~~~nginx
resolver 127.0.0.11 valid=5s ipv6=off;
resolver_timeout 2s;
~~~

Nếu ứng dụng tạo container mới ở giây thứ 0 nhưng Nginx đang giữ kết quả DNS cũ trong cache, các request có thể tiếp tục dùng IP cũ trong một khoảng thời gian. Sau khi cache hết hiệu lực, Nginx phải hỏi resolver được cấu hình; nếu DNS trả IP mới và backend đã sẵn sàng, request mới có thể đến đúng đích.

**Mô hình đơn giản:**

~~~text
T0: DNS api -> IP-A; Nginx cache IP-A
T1: Deploy thay API; DNS api -> IP-B
T2: Nginx còn dùng IP-A cho một số request
T3: Kết quả DNS hết hạn, Nginx hỏi lại
T4: Nginx nhận IP-B và mở kết nối mới
~~~

Đây chỉ là mô hình khái niệm. Thời điểm thực tế còn liên quan đến thời gian resolver làm mới bản ghi, DNS cache nhiều cấp, số worker, kết nối đã mở, loại lỗi và cách rollout.

### Chọn giá trị `valid` theo trade-off

| Lựa chọn | Lợi thế | Rủi ro/chi phí |
| --- | --- | --- |
| Khoảng cache ngắn | Cập nhật IP sau deploy sớm hơn | Tăng số truy vấn DNS, nhạy hơn với sự cố DNS |
| Khoảng cache dài | Giảm truy vấn DNS | Có thể giữ IP cũ lâu sau thay đổi |
| Phụ thuộc TTL do DNS cung cấp | Tôn trọng chính sách discovery của nền tảng | TTL không phải lúc nào phù hợp yêu cầu failover cụ thể |

`valid=5s` không phải cam kết failover trong đúng 5 giây; **DNS chỉ trả lời tên → địa chỉ**, còn backend readiness và timeout kết nối quyết định liệu request thực sự thành công.

## 12. Tên service ổn định không giải quyết health check và cân bằng tải

### 12.1. DNS answer có thể bao gồm backend chưa sẵn sàng

Trong môi trường không cập nhật DNS cùng readiness hoặc có độ trễ trạng thái, DNS có thể trả một địa chỉ mà ứng dụng tại đó chưa lắng nghe. Nginx có thể kết nối lỗi hoặc timeout, dù đã phân giải tên mới chính xác.

Ngược lại, Nginx có thể còn dùng một kết nối keepalive tới backend cũ trong lúc deploy. Khi backend đóng kết nối hoặc bị xóa, request đó có thể cần thử sang một thành viên khác theo cấu hình.

Một danh sách kiểm tra nên tách:

1. **Tên có phân giải được không?**
2. **IP đó có thể kết nối được không?**
3. **Ứng dụng đã sẵn sàng xử lý route chưa?**
4. **Response có đáp ứng hợp đồng ứng dụng không?**

### 12.2. Một tên DNS trả nhiều địa chỉ

Nếu tên dịch vụ trả nhiều A records, một số cách cấu hình Nginx có thể tạo nhiều địa chỉ backend để lựa chọn. Tuy nhiên, danh sách địa chỉ DNS không giống một hệ thống health check hoặc cơ chế cân bằng tải theo năng lực CPU.

Đừng mặc định rằng DNS trả ba IP thì sẽ phân phối đúng 1/3 request tới mỗi IP; còn thuật toán Nginx, keepalive, cache, lỗi thụ động và cách triển khai DNS có thể ảnh hưởng.

### 12.3. Phụ thuộc vào dữ liệu và phiên

Cho dù Nginx chuyển đúng từ IP-A sang IP-B, người dùng vẫn có thể bị đăng xuất nếu session chỉ được lưu trong RAM của IP-A. Cơ chế DNS không tự chuyển session, database transaction hoặc trạng thái WebSocket sang backend khác.

Ứng dụng cần thiết kế shared session store hoặc cơ chế stateless phù hợp, lưu trữ và transaction đúng, và quy tắc retry/idempotency cho những thao tác có tác dụng phụ.

## 13. HTTPS tới upstream động: tên DNS và tên chứng chỉ

Một lỗi dễ bỏ qua: Nginx kết nối đúng IP backend mới nhưng HTTPS upstream thất bại vì **tên dùng kiểm tra chứng chỉ** không phù hợp.

Ví dụ muốn proxy HTTPS tới `api.internal.example`:

~~~nginx
# Ví dụ trong location thuộc http server. Backend phải có TLS thật.
location /api/ {
    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/backend-ca.pem;

    proxy_pass https://api.internal.example:8443;
}
~~~

Điều cần nhớ:

- DNS trả địa chỉ để **kết nối**; tên chứng chỉ dùng để **xác minh danh tính** dịch vụ, không thể suy từ IP mới.
- `proxy_ssl_server_name on` bật gửi SNI cho kết nối HTTPS upstream trong cơ chế Nginx hỗ trợ.
- `proxy_ssl_name` có thể đặt tên mong muốn cho việc xác minh/SNI, cần phù hợp chứng chỉ thật.
- `proxy_ssl_verify on` chỉ có ý nghĩa khi có nguồn CA tin cậy và chuỗi chứng chỉ backend hợp lệ.
- Việc dùng hostname tĩnh trong `proxy_pass` vẫn cần một chiến lược cập nhật DNS nếu IP có thể đổi.

**Không tắt kiểm tra chứng chỉ để chữa lỗi DNS**. Nếu certificate không khớp hostname, phải sửa mô hình tên hoặc phát hành đúng chứng chỉ. Nếu backend chỉ hỗ trợ HTTP, không thể đổi `http://` thành `https://` mà không thiết lập TLS ở backend.

Khi `proxy_pass` có biến, cần đặc biệt kiểm tra giá trị `proxy_ssl_name`, header `Host` và việc lựa chọn URI. Một lỗi cấu hình ở đây có thể gây 502 dù DNS đã phân giải thành công.

## 14. Bảo mật: không biến DNS runtime thành proxy mở

Việc dùng biến trong `proxy_pass` là công cụ hữu ích, nhưng cũng có rủi ro nếu hostname hoặc scheme được lấy trực tiếp từ client:

~~~nginx
# KHÔNG dùng làm cấu hình production:
location /fetch/ {
    proxy_pass http://$arg_target;
}
~~~

Ví dụ xấu cho phép client đưa một giá trị query string ảnh hưởng tới đích mạng của proxy. Điều này có thể tạo rủi ro **Server-Side Request Forgery (SSRF)**, truy cập mạng nội bộ hoặc dịch vụ metadata nếu không được kiểm soát.

Khi muốn DNS động:

- Dùng hostname backend **được cấu hình cố định**, không lấy tự do từ `Host`, query string hoặc header của client.
- Chỉ định DNS resolver đáng tin, phù hợp network namespace và chính sách mạng.
- Giới hạn egress tới những dịch vụ thực sự cần kết nối.
- Xác thực TLS upstream khi dùng HTTPS.
- Xem `X-Forwarded-For` và `X-Forwarded-Proto` là dữ liệu cần chính sách tin cậy, không phải bằng chứng xác thực tự thân.
- Không công khai toàn bộ `nginx -T`, địa chỉ nội bộ, token hoặc cookie trong log bên ngoài.

DNS nội bộ thường có phạm vi truy cập hạn chế, nhưng việc một tên phân giải được **không có nghĩa backend đó đáng tin hoặc được phép nhận dữ liệu nhạy cảm**.

## 15. Chẩn đoán từng lớp: DNS, TCP, HTTP hay ứng dụng?

### 15.1. Các lỗi và hướng xử lý

| Dấu hiệu | Nguyên nhân khả dĩ | Kiểm tra đầu tiên |
| --- | --- | --- |
| `host not found in upstream` khi `nginx -t`/startup | Tên backend không phân giải ở thời điểm nạp cấu hình tĩnh | DNS và network scope tại môi trường chạy Nginx |
| `no resolver defined to resolve` | Cấu hình runtime cần resolver nhưng chưa khai báo phù hợp | `resolver` theo đúng context và loại đích |
| `could not be resolved` / DNS timeout | Resolver không trả lời, tên sai hoặc không có bản ghi phù hợp | IP DNS, search domain, DNS policy và quyền truy cập UDP/TCP DNS |
| DNS trả IP cũ sau deploy | Cache TTL, DNS record chưa cập nhật, Nginx dùng dạng tĩnh | TTL/`valid`, kiểu `proxy_pass`, `resolve`, reload |
| DNS trả IP mới nhưng `connection refused` | Ứng dụng chưa lắng nghe đúng cổng/giao diện | Backend readiness, port và bind address |
| DNS đúng nhưng `upstream timed out` | Backend chậm/không phản hồi, firewall hoặc mạng bị chặn | `proxy_connect_timeout`, `proxy_read_timeout`, backend logs |
| Nginx trả 502 ngay sau rolling deploy | IP cũ, socket cũ, backend chưa ready hoặc TLS upstream | Error log, upstream addr và log rollout |
| Nginx vẫn trả 200 cho `/edge-health` | Chỉ liveness Nginx còn khỏe | Readiness của API và synthetic end-to-end check |
| Chỉ một route trả 404 | URI backend không đúng hoặc route không có | Dấu `/` của `proxy_pass`, app router |
| DNS trả nhiều IP nhưng một replica lỗi | Một replica chưa ready hoặc sai phiên bản | Từng endpoint, log và membership upstream |
| HTTPS tới backend lỗi dù TCP kết nối được | SNI/CA/cert name sai | `proxy_ssl_server_name`, `proxy_ssl_name`, trust store |

**Phân loại sự cố trước khi sửa cấu hình:** `NXDOMAIN`/không phân giải tên khác với `connection refused`/TCP, khác với TLS handshake, và khác với backend trả HTTP 500. Chúng có cách sửa khác nhau.

### 15.2. Kiểm tra DNS từ đúng namespace

Khi Nginx chạy trong Docker Compose, hãy truy vấn **từ container Nginx**, không chỉ từ máy host:

~~~bash
# Các lệnh chạy ở máy có Docker Compose, phục vụ môi trường lab:
docker compose exec gateway getent hosts api

# Nếu container có nslookup:
docker compose exec gateway nslookup api

# Xem đầu ra resolver của container nếu được phép:
docker compose exec gateway cat /etc/resolv.conf
~~~

`getent` và `nslookup` có thể không được cài trong image Nginx tối giản; khi đó dùng một container chẩn đoán được phép tham gia **cùng mạng** hoặc công cụ thích hợp. Không suy rằng thiếu lệnh `nslookup` nghĩa là DNS của Docker hỏng.

Ví dụ Kubernetes:

~~~bash
# Những lệnh này cần kubeconfig và quyền đọc tương ứng:
kubectl get svc -n backend api -o wide
kubectl get endpointslices -n backend \
  -l kubernetes.io/service-name=api

# Nếu image có getent:
kubectl exec -n frontend deploy/nginx -- \
  getent hosts api.backend.svc.cluster.local
~~~

Giá trị namespace, deployment và tên service là minh họa. Kubernetes service DNS hoạt động **bên trong mạng và DNS cluster**, nên kiểm tra từ pod Nginx thường có ý nghĩa hơn kiểm tra từ laptop không kết nối vào cluster.

### 15.3. Kiểm tra Nginx thật sự dùng cấu hình nào

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

Nếu Nginx chạy trong container với prefix/config riêng, phải thực hiện kiểm tra **bên trong đúng container** hoặc dùng chính xác tham số `-p`/`-c`. Đừng kiểm tra nhầm binary của host rồi kết luận container production hỗ trợ `resolve`.

Khi đọc `nginx -T`, tập trung tìm:

1. Nginx đang dùng `proxy_pass` hostname tĩnh, biến hay upstream group?
2. Upstream member có `resolve` và `zone` không, phiên bản có hỗ trợ không?
3. `resolver` đang trỏ tới DNS của đúng môi trường hay không?
4. Địa chỉ backend và port đúng service đang được triển khai không?
5. Có rewrite URI, HTTP/TLS, timeout hoặc policy retry nào làm request thất bại sau khi phân giải không?

`nginx -T` có thể chứa địa chỉ nội bộ và thông tin nhạy cảm; bảo vệ kết quả khi chia sẻ cho người khác.

### 15.4. Log địa chỉ upstream thực sự được sử dụng

Trong context `http`:

~~~nginx
log_format dns_trace
    'rid=$request_id "$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'response="$upstream_response_time" '
    'request_time=$request_time';
~~~

Trong `server`:

~~~nginx
access_log /var/log/nginx/dns-trace.log dns_trace;
error_log /var/log/nginx/dns-error.log warn;
~~~

`$upstream_addr` giúp thấy Nginx đã liên hệ IP/port nào; có thể có nhiều giá trị nếu request được thử tới nhiều backend. `$upstream_status` và các thời gian upstream giúp phân biệt retry, timeout và response ứng dụng.

Nếu DNS trả IP-B nhưng log `$upstream_addr` vẫn cho thấy IP-A sau deploy, hãy điều tra **cơ chế cache/phân giải tên của Nginx**, không chỉ kiểm tra DNS bằng `nslookup`.

Ngược lại, nếu log cho thấy IP-B nhưng Nginx nhận 502, cần xem lỗi kết nối, TLS, cổng backend hoặc readiness — có thể vấn đề **không còn nằm ở DNS**.

## 16. Phòng lỗi khi rolling deploy và scale

Một quy trình vận hành hợp lý:

1. **Ổn định tên:** sử dụng tên service thay vì IP container/pod. Xác định rõ service DNS được công bố trong mạng/namespace nào.
2. **Đảm bảo backend mới ready:** ứng dụng phải mở cổng, nạp config, kết nối phụ thuộc cần thiết và có readiness probe phù hợp.
3. **Giữ backend cũ khi còn request:** nếu cần, có giai đoạn drain và graceful shutdown để hạn chế reset kết nối đang mở.
4. **Cập nhật discovery:** DNS/Service endpoints công bố đích mới, DNS cache và Nginx được thiết kế theo vòng đời đó.
5. **Điều khiển retries có giới hạn:** không lặp POST với tác dụng phụ một cách tùy tiện; dùng idempotency và trạng thái nghiệp vụ phù hợp.
6. **Quan sát khi deploy:** 502/504, kết nối tới IP cũ, DNS errors, p95 latency và tỷ lệ retry.
7. **Khả năng quay lui:** nếu bản mới lỗi ứng dụng, rollback image/config và đảm bảo service discovery phản ánh đúng backend còn khỏe.

Đối với WebSocket, SSE và gRPC streaming, kết nối đang mở với container cũ **không tự chuyển** sang container mới khi DNS đổi. Cần hỗ trợ reconnect, khôi phục session/offset hoặc replay ở ứng dụng.

### Không nhầm "DNS sẵn sàng" với "zero-downtime deployment"

Ngay cả khi Nginx luôn có IP đúng, các lần rollout vẫn có thể tạo khoảng gián đoạn nếu:

- Không có đủ replica dự phòng.
- Backend mới chưa đạt readiness nhưng đã nhận lưu lượng.
- Pod cũ bị kill khi vẫn giữ kết nối dài.
- Database schema giữa phiên bản cũ/mới không tương thích.
- Session chỉ lưu trong RAM của container cũ.
- DNS resolver hoặc kube-proxy/network dataplane gặp sự cố.

DNS động là **một thành phần** của tính sẵn sàng, không phải phương án HA hoàn chỉnh.

## 17. Bài tập dự đoán và thiết kế

### Bài 1 — Vì sao tên service không cứu được Nginx?

Docker Compose có `gateway` và `api` trong cùng network. Nginx dùng:

~~~nginx
location /api/ {
    proxy_pass http://api:8080;
}
~~~

Sau khi replace container API, DNS từ `gateway` trả IP mới nhưng access log Nginx vẫn ghi IP cũ.

**Hỏi:** DNS có hỏng không? Hướng xử lý nào phù hợp?

**Đáp án gợi ý:** DNS hiện có thể hoạt động đúng; vấn đề là Nginx đã phân giải hostname theo cấu hình tĩnh và còn giữ địa chỉ trước deploy. Có thể reload Nginx có kiểm soát, hoặc thiết kế runtime resolver bằng biến, hoặc upstream member `resolve` khi bản Nginx hỗ trợ. Đảm bảo backend mới đã ready và xem `$upstream_addr` sau thay đổi.

### Bài 2 — Tìm lỗi khi dùng IP loopback

Nginx và API là hai container riêng trên cùng Docker network; API lắng nghe cổng 8080. Nginx khai báo:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:8080;
}
~~~

**Đáp án:** `127.0.0.1` ở đây trỏ về **container Nginx** chứ không trỏ tới API. Dùng tên service/alias (ví dụ `api:8080`) trong mạng chung, sau đó quyết định cơ chế re-resolution phù hợp.

### Bài 3 — ClusterIP và pod IP

Trong Kubernetes:

~~~text
api.backend.svc.cluster.local -> ClusterIP 10.96.32.17
Pod API-A: 10.244.1.12 -> bị thay
Pod API-C: 10.244.5.24 -> mới
~~~

Nginx vẫn gửi request tới `10.96.32.17`.

**Hỏi:** có nhất thiết phải thay DNS hoặc reload Nginx khi pod đổi không?

**Đáp án:** không nhất thiết. Với Kubernetes Service thường, ClusterIP có thể giữ nguyên trong vòng đời Service và hệ thống điều phối cập nhật endpoints tới các pod đang đủ điều kiện. Cần kiểm tra readiness và cách dataplane thực tế thay vì mặc định IP pod đổi là lỗi DNS Nginx.

### Bài 4 — Headless Service thay endpoint

Một headless Service trả DNS gồm hai IP pod. Trong rollout, cả hai IP đổi nhưng Nginx giữ địa chỉ cũ.

**Đáp án:** khi DNS trả trực tiếp endpoint/pod IP, Nginx cần cơ chế cập nhật địa chỉ từ DNS hoặc quy trình reload phù hợp. Với bản Nginx hỗ trợ, có thể dùng `upstream` với `zone`, `resolver`, `resolve`; hoặc giải pháp runtime resolver khi dùng `proxy_pass` có biến. Ngoài ra cần endpoint readiness và retry hữu hạn.

### Bài 5 — Chọn đúng DNS server

Một cấu hình Nginx trong Docker Compose có:

~~~nginx
resolver 127.0.0.11 valid=10s;
~~~

Sau đó Nginx được chuyển thành một pod Kubernetes, DNS cluster thực tế dùng một IP khác. Người vận hành giữ nguyên dòng trên.

**Đáp án:** đây là lỗi giả định môi trường. `127.0.0.11` là một địa chỉ đặc thù của Docker embedded DNS trong điều kiện phù hợp, không phải DNS chung cho Kubernetes. Phải xác định DNS resolver mà pod được cấu hình sử dụng, rồi cập nhật `resolver` đúng và kiểm tra khả năng truy vấn.

### Bài 6 — Sự cố xảy ra tại DNS hay backend?

Đọc ba tình huống:

| Triệu chứng | Nhận định ban đầu |
| --- | --- |
| `no resolver defined to resolve api` | Thiếu `resolver` cho cơ chế phân giải runtime đang dùng |
| `connect() failed (Connection refused)` tới IP API mới | DNS có thể đã phân giải; backend hoặc port chưa lắng nghe |
| `upstream timed out` khi đọc response header | Đã có chặng upstream nhưng ứng dụng/mạng không trả response trong timeout |

**Câu hỏi:** tại sao không nên sửa cả ba bằng cách đổi `valid=1s`?

**Đáp án:** vì chỉ tình huống DNS/caching mới liên quan trực tiếp tới độ mới của kết quả tên. Resolver thiếu không được sửa bằng việc đổi TTL; cổng chưa lắng nghe và ứng dụng chậm cũng không được chữa bằng truy vấn DNS thường xuyên hơn.

### Bài 7 — Thiết kế tên upstream an toàn

Một gateway có tham số `?backend=host:port` và người lập trình muốn đặt `proxy_pass http://$arg_backend;` để tiện thử nhiều backend.

**Đáp án:** không nên mở tính năng này cho client vì có nguy cơ proxy tới đích nội bộ không được cho phép (SSRF). Tên đích cần được chọn từ danh sách cấu hình tin cậy hoặc backend pool được quản lý. DNS động không cho phép biến `proxy_pass` thành proxy mở.

### Bài 8 — Phân biệt DNS và tính sẵn sàng nghiệp vụ

Sau khi triển khai, DNS trả IP container mới, kết nối TCP thành công, endpoint `/health` trả 200, nhưng `POST /orders` thường xuyên trả 500.

**Đáp án:** tầng phân giải tên và kết nối có thể đã hoạt động. Phải kiểm tra application logs, database, migration, quyền và các phụ thuộc của route `/orders`. Tăng DNS TTL hoặc đổi resolver không giải quyết được lỗi nghiệp vụ.

## 18. Checklist triển khai và tổng kết

Trước khi triển khai một reverse proxy Nginx trước backend có IP thay đổi, hãy lần lượt xác minh:

1. **Phạm vi DNS:** container/pod Nginx có cùng network, namespace hoặc đường DNS hợp lệ với service không?
2. **Địa chỉ thực tế:** DNS trả IP container, pod IP, hay ClusterIP dịch vụ ổn định?
3. **Kiểu cấu hình Nginx:** hostname được phân giải lúc load hay runtime? `resolver` đang có tác dụng với cơ chế đó không?
4. **Tương thích phiên bản:** có hỗ trợ `upstream ... resolve` và `resolver` trong context được dùng không?
5. **TTL và cache:** mất bao lâu Nginx có thể cập nhật địa chỉ, kết nối keepalive cũ xử lý ra sao?
6. **Readiness:** backend mới đã thực sự xử lý được mọi route chưa, và backend cũ được drain an toàn chưa?
7. **An toàn:** đích proxy được cấu hình cố định, DNS đáng tin, TLS backend xác minh đúng tên và không lộ mạng nội bộ?
8. **Quan sát:** `$upstream_addr`, DNS/TCP/TLS errors, response status và trạng thái rollout có được nối bằng request ID không?

**Bài học quan trọng nhất:** tên dịch vụ ổn định giúp ứng dụng không phải phụ thuộc vào IP container, nhưng **Nginx chỉ theo kịp địa chỉ mới khi cơ chế phân giải DNS và vòng đời backend được thiết kế đúng**. Với Docker Compose, IP của replica có thể thay theo deploy; với Kubernetes Service thường, ClusterIP có thể che giấu thay đổi pod; với headless Service, DNS có thể trả trực tiếp những IP thường xuyên thay đổi. Phải hiểu nền tảng mạng trước, sau đó chọn cách reload hoặc re-resolution tương thích với Nginx hiện chạy và xác minh bằng log từ đúng container/pod.
