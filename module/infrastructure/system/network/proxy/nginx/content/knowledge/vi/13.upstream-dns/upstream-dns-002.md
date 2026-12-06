# Thời điểm phân giải tên miền trong từng cách khai báo upstream

## 1. Câu hỏi trọng tâm: Nginx hỏi DNS lúc nào?

Trong chương **DNS của upstream** thuộc module **NETWORK_PROXY_NGINX**, một reverse proxy có thể gửi HTTP request đến backend bằng địa chỉ IP hoặc tên miền. Cấu hình trông rất giống nhau nhưng **thời điểm Nginx phân giải tên miền có thể khác hoàn toàn**:

```nginx
# Ví dụ A: địa chỉ upstream khai báo tĩnh
upstream app_pool {
    server backend.lab.test:3101;
}

# Ví dụ B: hostname cố định trong proxy_pass
location /static/ {
    proxy_pass http://backend.lab.test:3101;
}

# Ví dụ C: hostname chứa trong biến
location /runtime/ {
    set $target_host backend.lab.test;
    proxy_pass http://$target_host:3101$request_uri;
}

# Ví dụ D: upstream giám sát thay đổi bản ghi DNS
# (chỉ khi phiên bản Nginx hỗ trợ)
upstream dynamic_pool {
    zone dynamic_pool 64k;
    resolver 127.0.0.11 valid=10s;
    server backend.lab.test:3101 resolve;
}
```

Bốn đoạn trên minh họa **những cách cấu hình độc lập**. Chúng không được đặt lẫn vào một file mà không xét ngữ cảnh `http`, `server`, `location` hoặc điều kiện version. Ví dụ tên `backend.lab.test` chỉ dành cho lab: muốn thử cần cấu hình DNS hoặc hosts thích hợp.

Điều người học cần trả lời được không chỉ là “Nginx dùng DNS hay không”, mà còn:

- Tên miền được phân giải **khi khởi động/reload**, **khi xử lý request**, hay được **theo dõi/cập nhật tự động**?
- Bộ phân giải nào được dùng: hệ thống (OS) hay DNS resolver do Nginx cấu hình?
- IP cũ có được giữ lại khi bản ghi DNS thay đổi không? Trong bao lâu?
- Khi DNS không trả lời, lỗi xảy ra lúc `nginx -t`/khởi động hay lúc nhận request?
- Thêm `resolver` có đủ để làm một hostname khai báo tĩnh tự cập nhật không?

Hiểu những điểm này giúp hệ thống Nginx làm web server và reverse proxy vận hành ổn định cùng virtual host, `location`, upstream/cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi khi IP backend thay đổi trong Docker, Kubernetes hoặc mạng dịch vụ.

## 2. Phân biệt bốn nguồn địa chỉ upstream

Trước tiên phân loại đích của kết nối Nginx:

| Cách khai báo | Nginx có cần phân giải DNS? | Điểm mấu chốt |
| --- | --- | --- |
| `proxy_pass http://127.0.0.1:3101;` | Không | IP literal; kết nối đúng IP đã khai báo |
| `proxy_pass http://unix:/run/app.sock:;` | Không | Unix socket trên cùng máy, không phải DNS |
| `proxy_pass http://backend.lab.test:3101;` | Có, theo cách tĩnh | Tên literal thường được giải khi nạp cấu hình |
| `upstream pool { server backend.lab.test:3101; }` | Có, theo cách tĩnh nếu không dùng `resolve` | IP được lấy khi cấu hình được nạp |
| `proxy_pass http://$target_host:3101;` | Có thể cần DNS lúc chạy | Hostname trong biến dùng resolver runtime nếu không trùng tên upstream group |
| `server backend.lab.test:3101 resolve;` trong upstream | Có, có giám sát đổi địa chỉ | Cần `zone` và DNS resolver; kiểm tra phiên bản hỗ trợ |

Một chuỗi trông giống tên miền có thể được Nginx xử lý như **tên upstream group**, không nhất thiết là tên cần truy vấn DNS. Vì vậy hãy xem cả cấu hình `upstream`, không chỉ `proxy_pass`.

Ví dụ:

```nginx
upstream backend_cluster {
    server 127.0.0.1:3101;
    server 127.0.0.1:3102;
}

server {
    listen 127.0.0.1:18080;

    location / {
        proxy_pass http://backend_cluster;
    }
}
```

Ở đây `backend_cluster` là **tên nhóm upstream do Nginx định nghĩa**, không phải một hostname Nginx phải truy DNS. Hai `server` bên trong nhóm là IP literal nên không có bước DNS.

## 3. Tên literal trong proxy_pass: thường phân giải lúc nạp cấu hình

Xét:

```nginx
server {
    listen 127.0.0.1:18091;
    server_name fixed.lab.test;

    location / {
        proxy_pass http://backend.lab.test:3101;
        proxy_set_header Host $host;
    }
}
```

Nếu Nginx không tìm thấy upstream group phù hợp với tên, hostname **literal** `backend.lab.test` thường được phân giải qua cơ chế tra cứu tên hệ thống **khi Nginx nạp cấu hình**, tức lúc khởi động hoặc reload. Trường hợp phổ biến là kết quả DNS/hosts xác định IP backend trong cấu hình upstream đang hoạt động.

Dòng thời gian:

```text
T0   Hệ thống phân giải backend.lab.test -> 10.10.0.11
     nginx -t / start / reload: tải cấu hình, lấy địa chỉ

T1   Client gửi GET /orders
     Nginx kết nối 10.10.0.11

T2   Bản ghi DNS được đổi thành 10.10.0.12
     Nginx vẫn dùng địa chỉ đã nạp từ T0

T3   Nginx được reload thành công
     Nạp lại cấu hình và tra cứu tên lại theo hệ thống
     Các request mới có thể dùng 10.10.0.12
```

**Điểm cần nhớ:** Không nên giả định rằng chỉ vì DNS có TTL ngắn mà Nginx tự cập nhật IP trên một `proxy_pass` chứa hostname literal. TTL của DNS và thời điểm Nginx nạp lại cấu hình là hai chuyện khác nhau.

### 3.1. Điều gì xảy ra nếu tên không phân giải được?

Cấu hình tĩnh có thể làm `nginx -t` hoặc quá trình nạp cấu hình báo lỗi như:

```text
host not found in upstream "backend.lab.test"
```

Nếu tình huống này xảy ra, cần kiểm tra DNS/hosts của **môi trường đang chạy Nginx** trước khi cố reload. Với một cấu hình đã chạy ổn, reload lỗi không có nghĩa cấu hình mới đã được áp dụng.

Vì hệ thống phân giải tên dùng ở bước này khác với DNS resolver runtime của Nginx, việc thêm:

```nginx
resolver 127.0.0.11 valid=10s;
```

vào một `server` hoặc `http` **không tự biến** hostname literal trong `proxy_pass` thành cấu hình cập nhật IP động. Muốn runtime DNS cần dùng một cơ chế phù hợp như host biến hoặc `resolve` trong upstream có hỗ trợ.

### 3.2. Nhiều bản ghi A hoặc AAAA lúc nạp

Nếu DNS trả về nhiều địa chỉ cho cùng hostname, Nginx có thể thiết lập nhiều địa chỉ upstream tại thời điểm cấu hình được nạp. Việc chọn IP phụ thuộc dạng khai báo và cơ chế lựa chọn upstream. Nhưng danh sách địa chỉ đó vẫn có thể **cũ đi** khi các bản ghi A/AAAA thay đổi.

Không nhầm “có nhiều IP được chọn luân phiên” với “có cơ chế kiểm tra DNS liên tục”.

## 4. Tên hostname trong upstream server: tĩnh nếu không có resolve

Một cách phổ biến là định nghĩa rõ nhóm backend:

```nginx
upstream api_pool {
    server api-a.service.test:8080 weight=2;
    server api-b.service.test:8080 weight=1;
}

server {
    listen 127.0.0.1:18092;
    server_name api.lab.test;

    location / {
        proxy_pass http://api_pool;
        proxy_set_header Host $host;
    }
}
```

Có **hai tầng tên**:

1. `api_pool` là tên logic của nhóm Nginx; không dùng DNS để tra tên này.
2. `api-a.service.test` và `api-b.service.test` là hostnames trong các dòng `server`, cần phân giải thành địa chỉ IP.

Nếu không bật chức năng theo dõi DNS bằng `resolve`, các hostname của dòng `server` thường được giải khi Nginx nạp cấu hình và **không tự thay đổi IP theo TTL trong khi master/workers tiếp tục chạy cấu hình cũ**.

| Sự kiện | Nhóm upstream tĩnh |
| --- | --- |
| Khởi động Nginx và hostname hợp lệ | Lấy địa chỉ DNS để tạo peer |
| DNS cập nhật IP backend | Peer đang hoạt động có thể vẫn giữ IP cũ |
| Chạy `nginx -t` | Kiểm tra cấu hình ở một tiến trình kiểm tra; **chưa reload** workers |
| Reload Nginx thành công | Cấu hình mới được nạp, tên được phân giải lại |
| Rollout container làm IP thay đổi | Có nguy cơ kết nối vào IP cũ nếu không refresh bằng cơ chế phù hợp |

Nginx reload theo cách graceful: worker cũ có thể còn xử lý những kết nối/request đã nhận trong lúc worker mới dùng cấu hình được nạp lại. Vì vậy không thể kỳ vọng chuyển đổi IP là một thời điểm duy nhất tuyệt đối cho mọi kết nối đang tồn tại.

### 4.1. Không dùng reload liên tục như một bộ DNS watcher không kiểm soát

Có thể có hệ thống vận hành chủ động reload khi backend thay đổi, nhưng phải thiết kế cơ chế nhận sự kiện, kiểm tra `nginx -t`, giảm nguy cơ reload quá dày, giám sát lỗi và giữ kết nối đang xử lý. Reload không thành công không nên được xem như cập nhật thành công.

Nếu backend đổi IP thường xuyên, hãy cân nhắc runtime DNS hoặc service discovery thay vì dựa hoàn toàn vào chu kỳ reload tùy ý.

## 5. Biến trong proxy_pass: DNS runtime với resolver

Điểm khác biệt quan trọng:

```nginx
server {
    listen 127.0.0.1:18093;
    server_name runtime.lab.test;

    resolver 127.0.0.11 valid=10s ipv6=off;
    resolver_timeout 2s;

    location / {
        set $target_host backend.lab.test;

        proxy_pass http://$target_host:3101$request_uri;
        proxy_set_header Host $host;
    }
}
```

Đây là ví dụ **cho Nginx chạy bên trong Docker network có embedded DNS ở `127.0.0.11`**, không phải mẫu chung cho Nginx chạy trực tiếp trên host. Hãy thay địa chỉ resolver bằng DNS thực sự truy cập được **từ chính môi trường Nginx**.

Khi `proxy_pass` có biến dùng làm hostname:

1. Nginx đánh giá biến trong lúc xử lý request.
2. Nếu kết quả hostname khớp một upstream group đã định nghĩa thì Nginx có thể dùng nhóm đó.
3. Nếu không phải tên nhóm, Nginx dùng DNS resolver cấu hình để lấy IP runtime.
4. Kết quả DNS có thể được **cache theo TTL/`valid`**, vì vậy **không đồng nghĩa một DNS query mới cho mỗi request**.
5. Khi bản ghi hết hiệu lực theo cơ chế cache và cần phân giải lại, request sau có thể dùng IP mới.

### 5.1. Không có resolver thì sao?

Nếu hostname biến cần phân giải mà Nginx không biết DNS server runtime, request thường lỗi và error log có thể có:

```text
no resolver defined to resolve backend.lab.test
```

Đây là lỗi **khi xử lý request**, khác với `host not found in upstream` lúc nạp một hostname literal. Nó là dấu hiệu bạn đã chọn cách dùng biến nhưng chưa thiết lập resolver thích hợp.

Nếu có resolver nhưng DNS trả NXDOMAIN, timeout hoặc không liên lạc được DNS server, request cũng có thể nhận **502 Bad Gateway** cùng thông tin phân giải tên trong error log. Đó không nhất thiết là lỗi HTTP 502 do chính backend phát ra.

### 5.2. Vai trò của valid và TTL

Ví dụ:

```nginx
resolver 127.0.0.11 valid=10s ipv6=off;
resolver_timeout 2s;
```

- `resolver 127.0.0.11`: địa chỉ DNS server mà Nginx runtime sẽ hỏi.
- `valid=10s`: quy định thời gian Nginx coi kết quả DNS là hợp lệ, **ghi đè TTL trả về theo cơ chế của resolver**.
- `ipv6=off`: chỉ gửi truy vấn IPv4 khi lab/backend không hỗ trợ IPv6; không phải tùy chọn nên bật bừa bãi cho mọi môi trường.
- `resolver_timeout 2s`: thời gian chờ cho quá trình DNS resolution.

Nếu không chỉ định `valid`, thời gian cache thông thường dựa vào TTL DNS. Với `valid`, chọn thời gian cân bằng giữa cập nhật IP nhanh và tải DNS.

**Không khẳng định cứ đúng mỗi 10 giây Nginx sẽ truy vấn DNS một lần.** Thời điểm hỏi lại tùy cache hết hạn, request thực sự cần phân giải và cách hoạt động của resolver. Nginx cũng có thể cache kết quả trong khoảng hợp lệ, thay vì hỏi DNS trên mọi request.

### 5.3. Cẩn thận với URI khi proxy_pass có biến

Khi dùng biến trong `proxy_pass`, việc truyền URI có những quy tắc riêng; không bê nguyên quy tắc thay tiền tố của `proxy_pass http://host/;` vào mọi trường hợp.

Trong ví dụ:

```nginx
set $target_host backend.lab.test;
proxy_pass http://$target_host:3101$request_uri;
```

`$request_uri` biểu diễn URI nguyên gốc của client gồm cả query string, ví dụ `/orders?id=7`. Nó bảo đảm request lên backend giữ nguyên đường dẫn/query từ phía client theo chủ ý lab.

Nếu URI đã được `rewrite` nội bộ, `$request_uri` có thể không phải URI đã được viết lại. Khi cần đường dẫn sau rewrite, hãy xem `$uri`, `$is_args` và `$args` một cách nhất quán. Tránh ghép query string hai lần.

### 5.4. Không lấy hostname từ client nếu chưa kiểm soát

Ví dụ **nguy hiểm**:

```nginx
# KHÔNG SỬ DỤNG: client tự chọn server Nginx sẽ truy cập.
set $target_host $arg_target;
proxy_pass http://$target_host:8080;
```

Nó có thể dẫn tới **SSRF, truy cập IP nội bộ và lạm dụng Nginx thành open proxy**. Khi sử dụng biến, chỉ chọn hostname từ **allowlist tin cậy** hoặc ánh xạ cố định đã được kiểm soát, không chuyển trực tiếp `Host`, query hoặc header do client điều khiển thành đích mạng.

## 6. Theo dõi thay đổi DNS trong upstream bằng resolve

Với phiên bản Nginx có hỗ trợ `resolve` trong dòng `upstream server`, bạn có thể yêu cầu Nginx **giám sát thay đổi địa chỉ IP của hostname và cập nhật peer mà không reload**.

Ví dụ:

```nginx
upstream dynamic_pool {
    zone dynamic_pool 64k;

    resolver 127.0.0.11 valid=10s ipv6=off;

    server backend.lab.test:3101 resolve;
}

server {
    listen 127.0.0.1:18094;
    server_name watched.lab.test;

    location / {
        proxy_pass http://dynamic_pool;
        proxy_set_header Host $host;
    }
}
```

**Điều kiện áp dụng:**

1. Nhóm `upstream` phải đặt trong **shared memory zone** bằng `zone` để có thể cập nhật trạng thái/địa chỉ.
2. Phải có DNS resolver cho nhóm, ví dụ `resolver` được khai báo trong ngữ cảnh `upstream` ở phiên bản hỗ trợ.
3. Dòng `server` phải có tham số **`resolve`**.
4. Tên hostname phải được DNS trả lời hợp lệ, server/backend phải lắng nghe đúng cổng và mạng phải cho phép Nginx kết nối.
5. **Kiểm tra phiên bản/edition**: tham số `resolve` và resolver trong upstream được hỗ trợ trong **NGINX Open Source từ 1.27.3**; ở các phiên bản Open Source cũ hơn chúng có thể không có (trước đó tính năng gắn với bản thương mại). Không copy nguyên cấu hình sang máy cũ mà không kiểm tra.

Kiểm tra version:

```bash
nginx -v
nginx -V
sudo nginx -t
```

Nếu parser báo `invalid parameter "resolve"` hoặc `"resolver" directive is not allowed here`, đây có thể là vấn đề hỗ trợ cú pháp của bản cài, **không phải lỗi DNS TTL**. Không tự sửa bằng cách bỏ `zone` trong khi vẫn giữ `resolve`.

### 6.1. Khi nào upstream resolve hỏi DNS?

Khi Nginx khởi tạo nhóm và trong quá trình hoạt động, cơ chế resolver của upstream có thể làm mới danh sách peer theo kết quả DNS/TTL/`valid` mà không cần reload. Điều cần nhấn mạnh là:

- Không cố định danh sách IP từ lần nạp cấu hình như khai báo `server hostname` không có `resolve`.
- DNS được sử dụng **để cập nhật tập địa chỉ của peer**, không cần đặt hostname vào biến ở mỗi `proxy_pass`.
- Một `proxy_pass http://dynamic_pool;` vẫn tham chiếu **tên group**, nên thông tin IP thay đổi diễn ra ở nhóm upstream, không phải qua tên group từ DNS.
- Những request đang xử lý hoặc kết nối keepalive đã thiết lập có thể còn dùng IP cũ một thời gian. Việc cập nhật DNS không tự ngắt mọi kết nối đang sống.

### 6.2. Lựa chọn giữa biến và resolve

| Tiêu chí | `proxy_pass` dùng biến | `upstream server ... resolve` |
| --- | --- | --- |
| DNS runtime | Khi hostname biến cần tra và cache hết hạn | Theo cơ chế theo dõi/cập nhật peer trong upstream |
| Cần `resolver` | Có, khi hostname không phải upstream group | Có, trong upstream ở version hỗ trợ |
| Cần `zone` | Không nhất thiết | Có cho peer tự cập nhật |
| Tính năng nhóm upstream | Cần thiết kế riêng nếu muốn weight/least_conn/backup | Làm việc trực tiếp trong upstream group |
| URI trong `proxy_pass` | Cần chú ý quy tắc riêng khi có biến | Thông thường như proxy đến tên group |
| Giới hạn version | Runtime resolver đã có từ lâu | `resolve` upstream cần kiểm tra version/edition |
| Use case | Chọn host từ tập tin cậy theo request | Danh sách IP của backend thay đổi theo DNS |

## 7. Bảng so sánh thời điểm phân giải: ghi nhớ trong một trang

| Cấu hình Nginx | Lúc tên được phân giải | Có tự cập nhật IP khi DNS đổi? | Điều kiện |
| --- | --- | --- | --- |
| `server 10.0.0.11:8080;` | Không có DNS | Không áp dụng | Địa chỉ IP literal |
| `proxy_pass http://10.0.0.11:8080;` | Không có DNS | Không áp dụng | Địa chỉ IP literal |
| `proxy_pass http://api.example.test:8080;` | Nạp cấu hình (start/reload) | Thường **không** | Host literal, không dùng biến |
| `upstream p { server api.example.test:8080; }` | Nạp cấu hình (start/reload) | **Không**, nếu không có `resolve` | Nhóm upstream tĩnh |
| `proxy_pass http://p;` với `upstream p {...}` | Tên `p` là group, không cần DNS | Theo cách peer trong group hoạt động | Xem từng dòng `server` |
| `proxy_pass http://$host_var:8080;` | Lúc runtime cần hostname; kết quả được cache | **Có thể**, khi cache DNS hết hạn và Nginx hỏi lại | DNS resolver đã cấu hình; host từ nguồn tin cậy |
| `upstream p { ... server api.example.test:8080 resolve; }` | Resolver upstream khởi tạo/theo dõi thay đổi | **Có**, theo TTL/`valid` | `zone`, `resolver`, phiên bản hỗ trợ |

Cần nhớ: **DNS TTL, kết nối keepalive và quá trình Nginx reload là ba đồng hồ khác nhau.** Một DNS response đã hết hạn không buộc kết nối TCP đang hoạt động phải đóng ngay; reload cũng có thể để worker cũ hoàn tất kết nối đã tiếp nhận.

## 8. Lab minh họa với hai địa chỉ loopback

Lab được thiết kế để người học nhìn thấy backend **đổi IP nhưng cùng cổng**. Có hai nhóm thao tác: thử hostname tĩnh qua OS, và thử DNS runtime qua một resolver có thể đổi bản ghi. Không chạy trên máy production.

### 8.1. Backend HTTP mẫu ở hai IP

Trong VM Linux, các địa chỉ trong dải `127.0.0.0/8` thường là loopback. Ta dùng `127.0.0.2:3101` và `127.0.0.3:3101` để mô phỏng hai IP khác nhau:

```text
Backend A: 127.0.0.2:3101
Backend B: 127.0.0.3:3101
Nginx:    127.0.0.1:18091, 18093, 18094
```

Nếu môi trường không cho bind các địa chỉ đó, có thể thay bằng hai container hoặc IP loopback đã được cấu hình; phải sửa đồng bộ ví dụ.

Tạo file `backends.js` trong thư mục lab:

```javascript
const http = require("node:http");

for (const [ip, id] of [
  ["127.0.0.2", "A"],
  ["127.0.0.3", "B"]
]) {
  const server = http.createServer((req, res) => {
    res.writeHead(200, {
      "Content-Type": "text/plain; charset=utf-8",
      "X-Backend-ID": id
    });
    res.end("backend=" + id + " ip=" + ip +
            " method=" + req.method + " uri=" + req.url + "\n");
  });
  server.listen(3101, ip, () => {
    console.log(id + " at http://" + ip + ":3101");
  });
}
```

Chạy:

```bash
node backends.js
```

Kiểm tra từng backend trực tiếp:

```bash
curl --noproxy '*' -i http://127.0.0.2:3101/health
curl --noproxy '*' -i http://127.0.0.3:3101/health
```

Hai response đều 200 nhưng có `X-Backend-ID: A` và `X-Backend-ID: B` khác nhau. Nếu không gọi trực tiếp được, chưa chuyển sang kiểm thử DNS/Nginx.

### 8.2. Trình kiểm tra DNS của hệ điều hành

Với một hostname tĩnh, trình phân giải hệ thống có thể đọc file hosts và DNS theo chính sách của máy/container.

Trên **VM lab riêng**, chuẩn bị đúng một ánh xạ do bạn quản lý:

```text
127.0.0.2  backend.lab.test
```

Nếu dùng `/etc/hosts`, hãy chỉnh qua công cụ quản trị phù hợp, không append nhiều dòng mâu thuẫn hoặc thay file hệ thống trên máy production. Sao lưu cấu hình cũ trước khi đổi và khôi phục sau lab.

Xác minh bằng:

```bash
getent ahostsv4 backend.lab.test
```

Kết quả mong đợi chứa `127.0.0.2`. **getent kiểm tra phân giải tên theo hệ điều hành**, không kiểm tra trực tiếp cache DNS runtime của Nginx.

### 8.3. Server Nginx dùng hostname tĩnh

Giả sử file lab được include từ `http`:

```nginx
upstream static_dns_pool {
    server backend.lab.test:3101;
}

server {
    listen 127.0.0.1:18091;
    server_name static.lab.test;

    location / {
        proxy_pass http://static_dns_pool;
        proxy_set_header Host $host;
    }
}
```

Sau `nginx -t` và reload, gọi:

```bash
curl --noproxy '*' -i \
  --resolve 'static.lab.test:18091:127.0.0.1' \
  http://static.lab.test:18091/health
```

Kỳ vọng request đến backend A. Nếu sau đó thay bản ghi hosts/DNS của **hệ điều hành** để `backend.lab.test` trỏ sang `127.0.0.3` nhưng **chưa reload Nginx**, Nginx đang chạy vẫn có thể dùng A. Khi reload thành công, Nginx mới nạp lại tên và request mới có thể vào B.

**Không nhầm bước này với runtime resolver:** dù có dùng một DNS server bên ngoài, `/etc/hosts` thường không được chính Nginx runtime resolver hỏi. Vì vậy muốn test dynamic DNS phải có một DNS server thực sự trả bản ghi thay đổi.

## 9. Lab DNS runtime bằng resolver ở cổng riêng

Để thử DNS mà không chỉnh DNS toàn máy, có thể chạy một DNS server nhỏ **chỉ trong VM lab**. Ví dụ dưới đây dùng Node.js trả bản ghi A cho đúng tên `backend.lab.test` qua UDP cổng **5353**. Cổng 5353 được chọn để không cần đặc quyền bind cổng 53; đặt thử trên `127.0.0.1`.

Đây là **DNS stub tối giản cho học tập**, không phải DNS server hoàn chỉnh (không có TCP fallback, EDNS đầy đủ, cơ chế chống lạm dụng hoặc chính sách bảo mật production).

Tạo file `dns-lab.js`:

```javascript
const dgram = require("node:dgram");
const server = dgram.createSocket("udp4");

let currentIp = "127.0.0.2";

server.on("message", (packet, remote) => {
  if (packet.length < 17) return;
  if (packet.readUInt16BE(4) !== 1) return; // 1 câu hỏi

  // Đọc tên DNS không nén trong question.
  let pos = 12;
  const labels = [];
  while (pos < packet.length) {
    const len = packet[pos++];
    if (len === 0) break;
    if (len > 63 || pos + len > packet.length) return;
    labels.push(packet.toString("ascii", pos, pos + len));
    pos += len;
  }
  if (pos + 4 > packet.length) return;

  const qtype = packet.readUInt16BE(pos);
  const qclass = packet.readUInt16BE(pos + 2);
  const name = labels.join(".").toLowerCase();
  const ok = name === "backend.lab.test" && qtype === 1 && qclass === 1;

  const header = Buffer.alloc(12);
  packet.copy(header, 0, 0, 2);       // DNS transaction ID
  header.writeUInt16BE(ok ? 0x8180 : 0x8183, 2);
  header.writeUInt16BE(1, 4);        // QDCOUNT
  header.writeUInt16BE(ok ? 1 : 0, 6); // ANCOUNT

  const question = packet.subarray(12, pos + 4);
  const octets = currentIp.split(".").map(Number);

  // Trả A record, TTL 2 giây.
  const answer = ok ? Buffer.from([
    0xc0, 0x0c, 0x00, 0x01, 0x00, 0x01,
    0x00, 0x00, 0x00, 0x02, 0x00, 0x04,
    ...octets
  ]) : Buffer.alloc(0);

  const response = Buffer.concat([header, question, answer]);
  server.send(response, remote.port, remote.address);
});

server.bind(5353, "127.0.0.1", () => {
  console.log("DNS lab 127.0.0.1:5353, backend.lab.test -> " + currentIp);
  console.log("Gõ 2 hoặc 3 rồi Enter để đổi IP bản ghi.");
});

process.stdin.setEncoding("utf8");
process.stdin.on("data", (line) => {
  const digit = line.trim();
  if (digit !== "2" && digit !== "3") return;
  currentIp = "127.0.0." + digit;
  console.log("DNS backend.lab.test -> " + currentIp);
});
```

Chạy trong terminal riêng:

```bash
node dns-lab.js
```

Nếu có `dig`, thử trực tiếp stub:

```bash
dig @127.0.0.1 -p 5353 backend.lab.test A +short
```

Ban đầu mong đợi `127.0.0.2`. Gõ `3` rồi Enter trong terminal của DNS stub, lệnh `dig` tiếp theo trả `127.0.0.3`. Gõ `2` để khôi phục. Điều này chỉ chứng minh DNS server lab đổi bản ghi; chưa chứng minh Nginx đã dùng IP mới.

**Giới hạn:** DNS stub chỉ nhận truy vấn A trực tiếp; do đó những cấu hình Nginx dùng nó phải đặt `ipv6=off` để không đòi AAAA, và chỉ trỏ tới hostname đã định nghĩa.

### 9.1. Cấu hình Nginx dùng biến và runtime resolver

Trong cấu hình Nginx **trên cùng VM** với DNS stub:

```nginx
server {
    listen 127.0.0.1:18093;
    server_name runtime.lab.test;

    resolver 127.0.0.1:5353 valid=2s ipv6=off;
    resolver_timeout 2s;

    location / {
        set $target_host backend.lab.test;
        proxy_pass http://$target_host:3101$request_uri;
        proxy_set_header Host $host;
    }
}
```

Sau `nginx -t` và reload:

```bash
curl --noproxy '*' -i \
  --resolve 'runtime.lab.test:18093:127.0.0.1' \
  http://runtime.lab.test:18093/check?id=1
```

Kỳ vọng ban đầu nhận `X-Backend-ID: A`.

Trong terminal DNS stub, gõ `3`. Sau khi cache DNS runtime hết hạn (ví dụ chờ hơn 2 giây), gọi lại cùng URL. Kỳ vọng backend B trả `X-Backend-ID: B` **mà không cần reload Nginx**.

Nếu kết quả chưa đổi, kiểm tra xem `dig` đã nhận IP mới, cấu hình `resolver` đúng cổng, thời gian cache đã hết, request có thật sự đến location này và Nginx có đang giữ kết nối upstream không.

### 9.2. Cấu hình upstream resolve với DNS stub

**Chỉ thực hiện trên phiên bản/edition có hỗ trợ `server ... resolve`**, chẳng hạn NGINX Open Source 1.27.3 trở lên:

```nginx
upstream watched_pool {
    zone watched_pool 64k;
    resolver 127.0.0.1:5353 valid=2s ipv6=off;

    server backend.lab.test:3101 resolve;
}

server {
    listen 127.0.0.1:18094;
    server_name watched.lab.test;

    location / {
        proxy_pass http://watched_pool;
        proxy_set_header Host $host;
    }
}
```

Sau `nginx -t`/reload, dùng:

```bash
curl --noproxy '*' -i \
  --resolve 'watched.lab.test:18094:127.0.0.1' \
  http://watched.lab.test:18094/check?id=1
```

Đổi DNS stub từ IP `127.0.0.2` sang `127.0.0.3`, chờ kết quả DNS cũ hết hiệu lực rồi gọi lại. Khi cơ chế theo dõi tên hoạt động, backend được chọn có thể đổi từ A sang B mà không reload.

**Lưu ý về phép thử:** DNS refresh và thay đổi peer là bất đồng bộ; không kết luận thất bại chỉ từ một request ở đúng ranh giới 2 giây. Thử nhiều lần sau TTL và xem log.

### 9.3. So sánh các phương án bằng cùng một hostname

| Thao tác | Static upstream không resolve | Runtime proxy_pass có biến | Upstream server resolve |
| --- | --- | --- | --- |
| DNS stub đổi A từ .2 sang .3 | Không ảnh hưởng nếu static đang giữ IP từ hosts/OS | Có thể dùng .3 khi runtime cache hết hạn | Có thể cập nhật peer thành .3 |
| Không reload Nginx | Thường vẫn vào IP đã nạp | Có thể cập nhật | Có thể cập nhật |
| Reload Nginx nhưng OS hosts vẫn .2 | Tiếp tục lấy .2 từ OS | Runtime vẫn hỏi DNS stub | Resolver upstream vẫn hỏi DNS stub |
| DNS server mất kết nối | Địa chỉ tĩnh cũ có thể vẫn được dùng | Lookup mới có thể lỗi | Không thể làm mới peer; hành vi peer hiện có tùy trạng thái/cache |
| Cần `resolver` Nginx | Không, khi tên literal đã được OS phân giải | Có | Có |
| Cần `zone` upstream | Không cho cấu hình tĩnh đơn giản | Không nhất thiết | Có |

Bảng làm rõ điểm rất dễ bị nhầm: **OS hosts và DNS stub ở cổng 5353 là hai nguồn tên khác nhau**. Nếu OS hosts vẫn chứa `127.0.0.2 backend.lab.test`, reload static upstream vẫn lấy .2 ngay cả khi DNS stub đã đổi .3. Đây là phép thử phân biệt nguồn phân giải và thời điểm phân giải.

## 10. DNS cache, keepalive và quá trình thay IP

Một tên miền có thể đã trả IP mới nhưng kết nối TCP cũ vẫn đang tồn tại.

```text
DNS:   backend.lab.test -> 10.10.0.11  (lúc đầu)
       backend.lab.test -> 10.10.0.12  (sau TTL)

Nginx: cache DNS hết hạn / cập nhật peer
TCP:   kết nối keepalive cũ tới 10.10.0.11 có thể còn tồn tại
```

**Đừng đồng nhất**:

- **DNS TTL/`valid`:** thời gian Nginx coi thông tin phân giải là hợp lệ.
- **Upstream keepalive:** thời gian và số kết nối idle được giữ để tái sử dụng.
- **Thời lượng request:** thời gian một request đã bắt đầu và đang nhận response.
- **Graceful reload:** worker cũ có thể tiếp tục hoàn tất request đang xử lý trong khi worker mới dùng cấu hình mới.

Nếu muốn chuyển traffic khỏi một backend đã bị thu hồi IP, DNS cập nhật chỉ là một phần của quy trình. Orchestrator còn phải quản lý readiness, drain kết nối, health và khả năng backend cũ tiếp tục phục vụ trong giai đoạn chuyển tiếp.

### 10.1. DNS round robin không phải health check

Một hostname có thể trả nhiều A/AAAA records. Nginx có thể sử dụng nhiều địa chỉ và phân phối kết nối theo cơ chế tương ứng, nhưng **DNS trả IP không đảm bảo IP đó đang khỏe**.

Nếu một địa chỉ không kết nối được, các chính sách như `proxy_next_upstream`, `max_fails` và `fail_timeout` mới quyết định xử lý lỗi/failover theo phạm vi tương ứng. Ngược lại, backend vẫn có thể trả 500 dù DNS hoàn toàn bình thường.

### 10.2. Kết quả DNS âm và lỗi thoáng qua

- **NXDOMAIN:** DNS báo tên không tồn tại.
- **SERVFAIL:** DNS không thể hoàn tất phân giải.
- **DNS timeout:** không có response kịp thời.
- **Không có route tới DNS:** Nginx không truy cập được resolver.
- **Tên trả IPv6 nhưng backend không nghe IPv6:** DNS đúng nhưng kết nối upstream không thành công.

Cần phân biệt lỗi DNS với lỗi TCP và lỗi HTTP của backend. DNS có thể có cơ chế cache kết quả theo resolver; khi phục hồi cần kiểm tra thời gian còn hiệu lực và đường đi tra cứu thực tế.

## 11. Docker, Kubernetes và dịch vụ có địa chỉ thay đổi

### 11.1. Docker

Trong các mạng Docker phù hợp, DNS nội bộ thường được cung cấp tại `127.0.0.11` **bên trong container**. Một cấu hình như:

```nginx
resolver 127.0.0.11 valid=10s;
```

có thể đúng khi Nginx **chạy trong container ở mạng đó** và Docker DNS đã hoạt động. Nó không mặc định đúng cho Nginx đang chạy trên host Linux, hay cho mọi container/mạng khác.

Nếu backend container được tạo lại và nhận IP khác, một hostname literal được Nginx giải khi startup có thể bị cũ. Runtime resolver hoặc `server ... resolve` (nếu hỗ trợ) có thể cập nhật peer mà không phải reload.

### 11.2. Kubernetes

Trong Kubernetes, một Service DNS thông thường có thể phân giải tới **ClusterIP ổn định**; phía sau, Kubernetes điều hướng traffic tới Pod. Đối với trường hợp đó, DNS không nhất thiết thay theo từng Pod rollout.

Một **headless Service** có thể trả danh sách IP của các endpoint/Pod và thay đổi khi Pod được thêm/xóa. Khi muốn Nginx theo dõi các IP này, cơ chế DNS runtime hoặc dynamic upstream có thể phù hợp. Tuy nhiên:

- Nginx phải dùng **DNS server truy cập được bên trong Pod/namespace**.
- Tên Service, search domain và hành vi DNS phụ thuộc cấu hình cụm.
- DNS record thay đổi không tương đương health/readiness hoàn hảo.
- Việc cập nhật endpoint, keepalive và connection draining vẫn cần tính đến.

Không copy địa chỉ `127.0.0.11` của Docker sang Kubernetes theo thói quen. Xác nhận DNS server thật trong môi trường đang chạy Nginx.

### 11.3. Hạ tầng có DNS load balancing

Nếu một domain public trả nhiều IP và có TTL ngắn, Nginx proxy literal có thể vẫn giữ tập IP của lần nạp cấu hình. Nếu yêu cầu failover dựa trên DNS thay đổi liên tục, cần chọn một cơ chế dynamic phù hợp và đo hành vi thực tế. DNS không tự bảo đảm session stickiness, health, retry hay tính nhất quán dữ liệu giữa các replica.

## 12. DNS cho HTTPS upstream và vấn đề SNI

Trong HTTP proxy, DNS quyết định IP kết nối. Với **HTTPS upstream**, ngoài IP còn phải xác định danh tính TLS của backend.

Ví dụ khi Nginx được phép truy cập backend qua HTTPS:

```nginx
server {
    listen 127.0.0.1:18095;
    server_name secure-gateway.lab.test;

    resolver 127.0.0.11 valid=10s;

    location / {
        set $backend_host api.service.test;

        proxy_pass https://$backend_host:443$request_uri;

        proxy_ssl_server_name on;
        proxy_ssl_name $backend_host;

        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /path/to/trusted-ca.pem;

        proxy_set_header Host $backend_host;
    }
}
```

Đây là **mẫu giải thích**, không phải cấu hình có thể chạy ngay: cần DNS, backend HTTPS và CA trust thật. Ý nghĩa:

- `proxy_pass https://...`: kết nối TLS tới upstream.
- `proxy_ssl_server_name on;`: bật gửi SNI khi kết nối upstream.
- `proxy_ssl_name $backend_host;`: chỉ định tên dùng cho SNI/xác minh chứng chỉ.
- `proxy_ssl_verify on;` cùng `proxy_ssl_trusted_certificate`: yêu cầu Nginx xác minh chứng chỉ backend bằng CA tin cậy.

Việc DNS trả IP mới không chứng minh IP đó đúng danh tính TLS. Nếu certificate không khớp hostname hoặc CA không tin cậy, kết nối HTTPS phải bị coi là không hợp lệ theo chính sách xác minh. Không tắt verification chỉ để “sửa DNS”.

## 13. Chẩn đoán lỗi theo giai đoạn

| Triệu chứng | Giai đoạn xảy ra | Cách kiểm tra |
| --- | --- | --- |
| `host not found in upstream` khi `nginx -t` | Hostname tĩnh không phân giải được lúc nạp cấu hình | OS DNS/hosts từ môi trường Nginx |
| `no resolver defined to resolve ...` khi có request | Host biến cần DNS runtime nhưng thiếu `resolver` | `proxy_pass` có biến và `resolver` hiệu lực |
| 502 kèm `could not be resolved` | Runtime DNS không trả kết quả hợp lệ | DNS server, hostname, TTL, NXDOMAIN, log |
| Sau DNS đổi Nginx vẫn dùng IP cũ | Dùng khai báo tĩnh hoặc cache TTL/keepalive còn hiệu lực | Kiểu khai báo, reload, `valid`, log upstream |
| `invalid parameter "resolve"` | Version/edition không hỗ trợ cú pháp | `nginx -v`, tài liệu của bản cài |
| `"resolver" directive is not allowed here` | Ngữ cảnh không hợp lệ hoặc version không hỗ trợ | `nginx -T`, ngữ cảnh `resolver` và version |
| DNS đổi nhưng request vẫn vào Pod cũ | Keepalive, cache, Service abstraction hoặc request đang chạy | DNS, TCP, upstream log, readiness |
| 502 `connect() failed` | DNS có thể đúng nhưng TCP không kết nối được | IP/port thực, firewall, backend listener |
| 504 upstream timed out | Kết nối/response chậm sau khi đã chọn upstream | `proxy_connect_timeout`, `proxy_read_timeout` và backend |
| HTTPS upstream lỗi chứng chỉ | TLS identity không hợp lệ | CA, SNI, `proxy_ssl_name`, cert SAN |
| Có nhiều địa chỉ nhưng backend lỗi xen kẽ | Một số peer khỏe, một số không | DNS A/AAAA, active health, log upstream |
| Nginx container không tìm được host | DNS server/namespace hoặc network sai | Resolver từ container, hostname và Docker/K8s network |

### 13.1. Kiểm tra thông tin từ hệ điều hành và DNS server

```bash
nginx -v
sudo nginx -t
sudo nginx -T

# Tra cứu theo resolver của hệ điều hành.
getent ahostsv4 backend.lab.test

# Nếu có dig và resolver riêng.
dig @127.0.0.1 -p 5353 backend.lab.test A +short
```

**Không đồng nhất output:** `getent` có thể đọc `/etc/hosts`, còn `dig @server` gửi truy vấn đến DNS server chỉ định. Runtime resolver của Nginx thường không tham chiếu `/etc/hosts` giống như OS name lookup.

### 13.2. Log để biết Nginx thật sự kết nối IP nào

Định nghĩa trong ngữ cảnh `http`:

```nginx
log_format dns_lab
    'host=$host request="$request" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time"';
```

Trong `server` lab:

```nginx
access_log /var/log/nginx/dns-lab-access.log dns_lab;
```

Các biến:

- `$upstream_addr`: địa chỉ/địa chỉ đã kết nối hoặc cố thử.
- `$upstream_status`: mã response từ các attempt nếu có.
- `$upstream_response_time`: thời gian nhận response phía upstream.
- `$status`: mã cuối client nhận.

Lệnh đọc log:

```bash
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/dns-lab-access.log
```

Khi đổi DNS, **ghi lại thời điểm** và `$upstream_addr` trước/sau sẽ thuyết phục hơn chỉ nhìn HTTP 200. Một backend có thể luôn trả 200 dù Nginx còn trỏ vào IP cũ.

Đường dẫn log khác nhau theo bản cài/container. Lệnh `nginx -T` có thể in thông tin nhạy cảm, cần kiểm duyệt trước khi chia sẻ.

## 14. An toàn và vận hành DNS cho reverse proxy

Các rủi ro thực tế:

1. **Resolver không đáng tin:** dùng DNS server ngoài không phù hợp có thể làm lộ tên dịch vụ nội bộ hoặc trả IP sai. Chọn DNS được quản lý và kiểm soát trong hạ tầng.
2. **SSRF qua hostname biến:** không cho người dùng nhập hostname tùy ý để Nginx proxy tới localhost, metadata service, private network hoặc host nội bộ.
3. **Bản ghi thay đổi bất ngờ:** cần theo dõi nguồn cập nhật, TTL, địa chỉ hợp lệ và hậu quả khi backend chưa sẵn sàng.
4. **Không có health check:** DNS chỉ cung cấp địa chỉ; hệ thống cần readiness/health/retry đúng nhu cầu.
5. **IPv6 không nhất quán:** nếu resolver trả AAAA nhưng ứng dụng không nghe IPv6, kết nối có thể lỗi; đừng tùy tiện vô hiệu IPv6 nếu môi trường đang dùng dual-stack.
6. **DNS cache quá dài:** làm chậm quá trình chuyển traffic khỏi IP lỗi; cache quá ngắn lại tăng tải DNS. Đo nhu cầu thực tế.
7. **Đa replica Nginx:** mỗi instance có cache/resolver và thời điểm cập nhật khác nhau; không giả định cập nhật đồng thời toàn cụm.
8. **Chứng chỉ HTTPS backend:** cần xác minh SNI, hostname và CA, không chỉ IP từ DNS.
9. **Reload không được kiểm soát:** luôn `nginx -t` trước khi reload, theo dõi workers/kết nối đang xử lý và lỗi sau thay đổi.
10. **Lạm dụng public DNS cho tên nội bộ:** trong Docker/Kubernetes ưu tiên DNS của hệ thống quản lý dịch vụ theo thiết kế mạng.

Khi môi trường yêu cầu độ tin cậy cao, ghi lại runbook: ai sở hữu tên miền, TTL hiện tại, nguồn DNS của Nginx, cơ chế cập nhật peer, cách quan sát IP đã kết nối và phương án rollback.

## 15. Bài tập vận dụng

### Bài 1 — Phân loại thời điểm phân giải

Cho các đoạn cấu hình:

```nginx
# A
proxy_pass http://10.0.0.11:8080;

# B
proxy_pass http://api.service.test:8080;

# C
set $backend api.service.test;
proxy_pass http://$backend:8080$request_uri;

# D (bên trong upstream có zone và resolver)
server api.service.test:8080 resolve;
```

Xác định cho từng đoạn: có dùng DNS hay không, DNS xảy ra ở giai đoạn nào, có tự cập nhật IP không, điều kiện hỗ trợ và cách xác minh.

### Bài 2 — DNS đổi nhưng Nginx không đổi

Cấu hình upstream tĩnh dùng `backend.lab.test`. Lúc khởi động OS resolver trả `127.0.0.2`, sau đó được đổi thành `127.0.0.3`.

1. Trước reload, dự đoán IP Nginx còn sử dụng.
2. Chạy `getent` và đối chiếu với `$upstream_addr`.
3. Sau khi `nginx -t` và reload thành công, dự đoán địa chỉ cho request mới.
4. Giải thích vì sao có thể còn các kết nối đang xử lý theo cấu hình cũ trong quá trình graceful reload.

### Bài 3 — Runtime resolver và TTL

Dùng DNS stub và Nginx `proxy_pass` có biến trong lab. Đổi bản ghi A từ .2 sang .3, đo số giây cần để request mới chuyển backend. Giải thích vì sao `valid=2s` không có nghĩa mỗi request đều phát DNS query.

### Bài 4 — Upstream resolve theo version

Trên máy Nginx hỗ trợ, cấu hình `zone`, `resolver` và `server ... resolve`. Kiểm thử đổi IP bằng DNS stub. Nếu bản cài không hỗ trợ, lưu lại phiên bản, lỗi từ `nginx -t` và đề xuất phương án tương thích như runtime variable hoặc reload có quản lý.

### Bài 5 — Chẩn đoán lỗi theo thời điểm

Giả sử Nginx đang chạy bình thường, DNS bị lỗi trong 15 giây.

- Vì sao cấu hình hostname tĩnh đã nạp có thể tiếp tục kết nối IP cũ?
- Vì sao một request dùng hostname biến có thể trả 502 khi cache DNS hết hiệu lực?
- `resolver_timeout` giúp gì và không giúp gì?
- Tại sao chỉ tăng `proxy_read_timeout` không trực tiếp chữa DNS NXDOMAIN?

### Bài 6 — Thiết kế cho Docker/Kubernetes

So sánh: Nginx trong Docker network dùng DNS service name và Nginx trong Kubernetes proxy tới ClusterIP Service hoặc headless Service. Với mỗi mô hình, quyết định có cần dynamic re-resolution không, lấy resolver address từ đâu, ai chịu trách nhiệm health, và cách tránh kết nối IP đã bị thu hồi.

### Tiêu chí nghiệm thu

- Phân biệt hostname literal, upstream group name, hostname trong biến và `server ... resolve`.
- Nêu rõ việc phân giải khi start/reload khác runtime caching theo DNS TTL/`valid`.
- Không cho rằng thêm `resolver` tự động làm mọi `proxy_pass` literal cập nhật IP.
- Biết điều kiện `zone`, `resolver` và version đối với dynamic upstream resolve.
- Kiểm chứng IP thật qua `$upstream_addr` thay vì chỉ dựa trên HTTP status.
- Hiểu khác biệt giữa OS hosts lookup và Nginx DNS resolver.
- Diễn giải tác động của keepalive, DNS TTL, readiness và graceful reload.
- Nhận diện nguy cơ SSRF, DNS tin cậy và xác minh TLS khi backend đổi IP.

## 16. Tài liệu tham khảo

- [NGINX HTTP Proxy Module — proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): URL upstream, biến và quy tắc URI.
- [NGINX HTTP Upstream Module — server](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#server): tên peer và tham số `resolve`.
- [NGINX HTTP Upstream Module — zone](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#zone): shared memory phục vụ upstream động.
- [NGINX HTTP Upstream Module — resolver](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#resolver): DNS resolver trong upstream có hỗ trợ.
- [NGINX HTTP Core Module — resolver](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver): DNS runtime trong ngữ cảnh `http`, `server` và `location`.
- [NGINX HTTP Core Module — resolver_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver_timeout): thời gian chờ giải DNS.
- [NGINX HTTP Proxy Module — proxy_ssl_server_name](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_server_name): SNI cho HTTPS upstream.
- [NGINX HTTP Log Module](https://nginx.org/en/docs/http/ngx_http_log_module.html): log request và upstream để theo dõi địa chỉ đã kết nối.
- [curl manual](https://curl.se/docs/manpage.html): `--resolve`, `-i` và `-v` để kiểm chứng kết nối.
