# Chuyển HTTP sang HTTPS và tránh vòng lặp qua nhiều proxy

Người dùng truy cập `https://app.example.test/account` nhưng trình duyệt liên tục nhận `301` hoặc `308` về **chính URL đó**, rồi hiện lỗi *too many redirects*. Bạn kiểm tra backend thấy kết nối đến từ HTTP nên tưởng chỉ cần thêm `return 301 https://...`. Thực tế, thêm redirect ở sai tầng có thể tạo vòng lặp ngay cả khi HTTPS ở phía người dùng hoạt động hoàn toàn đúng.

Nguyên nhân thường nằm ở chuỗi **client → CDN/load balancer → Nginx → backend**: TLS có thể đã kết thúc ở proxy phía trước, khiến Nginx hoặc ứng dụng ở sau nhìn thấy `http` trên kết nối nội bộ. Nếu tầng này hiểu nhầm HTTP nội bộ là HTTP công khai và liên tục yêu cầu “nâng cấp lên HTTPS”, browser quay lại cùng địa chỉ HTTPS nhưng đường đi bên trong không đổi.

Bài thuộc chương **TLS và HTTPS** của module **`NETWORK_PROXY_NGINX`**. Module hướng tới thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Trọng tâm ở đây là triển khai **chuyển hướng HTTP sang HTTPS** chính xác, tránh vòng lặp khi có nhiều proxy, và kiểm tra bằng phép đo từ client tới từng hop.

Kết thúc bài học, bạn có thể:

- Giải thích sự khác biệt giữa **HTTP/HTTPS công khai** và giao thức **mỗi chặng nội bộ**.
- Đặt `return 301` hoặc `return 308` tại **tầng thực sự biết giao thức client**; bảo toàn path và query.
- Nhận diện lỗi vòng lặp do TLS termination, HTTPS redirect ở origin, middleware ứng dụng và chế độ CDN.
- Thiết kế cách truyền `X-Forwarded-Proto`, `X-Forwarded-Host`, `Host` và port qua nhiều proxy **có ranh giới tin cậy**.
- Phân biệt redirect do Nginx phát với `Location` do upstream tạo; xử lý host/port/path công khai khi cần.
- Giải thích hành vi mã 301/302/307/308, HSTS, certificate, SNI, cache và thử thách ACME HTTP-01.
- Lập lab Nginx minh họa lỗi và cách sửa; kiểm thử HTTP/HTTPS bằng `curl` và log từng hop.

## 1. HTTPS của client không đồng nghĩa HTTPS ở mọi chặng

Một hệ thống có thể dùng kiến trúc:

```mermaid
flowchart LR
    C["Trình duyệt<br/>https://app.example.test"] -->|"HTTPS :443"| E["CDN / Edge<br/>TLS termination"]
    E -->|"HTTP :8080"| N["Nginx origin"]
    N -->|"HTTP :9000"| B["Backend API"]
```

Ở đây **client đã dùng HTTPS** vì kết nối từ browser đến edge được mã hóa và kiểm tra chứng chỉ. Nhưng Nginx origin nhận HTTP từ edge, và backend lại nhận HTTP từ Nginx origin.

| Chặng | Giao thức nhìn thấy trực tiếp | Địa chỉ đích ví dụ | Ai biết chắc client đã dùng HTTPS công khai? |
| --- | --- | --- | --- |
| Browser → edge | HTTPS | `app.example.test:443` | Browser và edge kết thúc TLS |
| Edge → origin | HTTP | `10.0.0.20:8080` | Edge biết; origin chỉ biết nếu nhận thông tin đáng tin |
| Origin → backend | HTTP | `10.0.0.30:9000` | Backend không tự biết, cần proxy truyền đúng |
| Browser khi nhận `Location` | URL mới do server trả | Có thể là `https://app.example.test/login` | Browser xử lý URL công khai, không biết port nội bộ |

**Điều kiện đủ để tạo vòng lặp:** edge nhận HTTPS nhưng luôn chuyển vào origin bằng HTTP, và origin luôn redirect bất kỳ request HTTP nào tới URL HTTPS công khai. Client mở lại HTTPS, edge lại gửi HTTP, origin lại redirect, cứ thế.

### 1.1. Giao thức của chặng nội bộ là một sự thật khác

Ở Nginx origin chỉ nhận HTTP qua port 8080:

```text
$scheme       = http
$https        = chuỗi rỗng
$server_port  = 8080
$ssl_server_name = thường rỗng vì không có TLS trực tiếp
```

Các giá trị này **không sai**. Chúng mô tả kết nối thực đến origin. Sai sót xảy ra khi ta lấy chúng làm bằng chứng giao thức/port mà người dùng bên ngoài đang sử dụng.

Khi thiết kế chuyển hướng, cần tách hai câu hỏi:

1. **Client công khai hiện truy cập bằng HTTP hay HTTPS?**
2. **Nginx hiện nhận request bằng HTTP hay HTTPS?**

Hai câu trả lời chỉ giống nhau khi Nginx đang trực tiếp nhận đúng kết nối công khai hoặc khi topology được thiết kế bảo toàn thông tin tương ứng.

## 2. Nơi thích hợp để chuyển HTTP sang HTTPS

Nguyên tắc ưu tiên: **đặt HTTP→HTTPS redirect tại entry point đầu tiên do bạn kiểm soát và biết chắc client dùng giao thức nào**, thường là CDN rule, edge load balancer hoặc Nginx trực tiếp lắng nghe public port 80 và 443.

```mermaid
flowchart TD
    A["Client gửi request"] --> B{"Entry point thấy gì?"}
    B -->|"HTTP công khai :80"| C["Trả 301/308 Location: https://canonical-host/..."]
    B -->|"HTTPS công khai :443"| D["Tiếp tục xử lý qua proxy"]
    D --> E["Origin/backend xử lý request<br/>không ép HTTPS lại vì HTTP nội bộ"]
```

Khi edge tự xử lý redirect:

- Origin không phải đoán giao thức công khai từ kết nối HTTP nội bộ.
- Không tạo thêm một lượt đi qua backend chỉ để redirect.
- Các request HTTPS đến origin đã vượt qua bước nâng cấp; origin không cần áp lại chính sách.
- Bạn có một tầng chính chịu trách nhiệm cho URL canonical và HTTPS, dễ chẩn đoán.

**Không nhất thiết mỗi proxy đều phải có quy tắc HTTP→HTTPS.** Nhiều tầng cùng cố enforce nhưng dùng các nguồn thông tin khác nhau sẽ dễ tạo vòng lặp hơn.

## 3. Cấu hình đơn giản: Nginx trực tiếp nhận HTTP và HTTPS

Khi một Nginx thực sự là public edge, có thể đặt hai `server`:

```nginx
# HTTP public: chỉ thực hiện chuyển hướng.
server {
    listen 80;
    server_name app.example.test;

    return 308 https://app.example.test$request_uri;
}

# HTTPS public: phục vụ nội dung hoặc chuyển tới ứng dụng.
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:9000;

        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

Đường dẫn certificate là ví dụ, không có sẵn trên mọi máy. Cần certificate bao phủ đúng hostname, private key được bảo vệ, cấu hình TLS/phương thức xác thực upstream phù hợp và mở đúng các cổng. Trong hệ thống thực tế, DNS và firewall phải dẫn tên `app.example.test` về edge.

### 3.1. Tại sao chọn `$request_uri`?

`$request_uri` giữ URI nguyên dạng mà Nginx nhận từ client, thường gồm **path và query string**.

```text
Client request:  http://app.example.test/docs?page=2
Location:        https://app.example.test/docs?page=2
```

Dùng `$uri` thay `$request_uri` một cách máy móc có thể bỏ query hoặc làm mất chi tiết URI gốc. Nếu chính sách của bạn phải thay path, sắp xếp query hay canonicalize URL, hãy viết rule riêng, không xem `$request_uri` là giải pháp cho mọi phép đổi URI.

### 3.2. Tại sao dùng hostname cố định?

```nginx
# Không chọn cách này nếu mọi hostname đều có thể đi vào server:
# return 308 https://$http_host$request_uri;
```

`$http_host` phản ánh header Host mà client gửi, có thể bao gồm port và giá trị không được phép. Kẻ gửi có thể khiến server phát `Location` tới hostname khác, hoặc vô tình mang cổng HTTP/nội bộ sang URL HTTPS. `$host` có xử lý/fallback nhưng cũng **không tự trở thành tên miền đã được xác thực**.

Dùng hostname canonical cố định cho một ứng dụng; khi cần nhiều domain hợp lệ, chọn domain đích qua allowlist và virtual host đã thiết kế. Không xây redirect từ `X-Forwarded-Host` do client tự khai.

### 3.3. Đừng thêm cổng nội bộ vào Location

```nginx
# Mẫu sai nếu ở origin nghe HTTP :8080:
# return 308 https://$host:$server_port$request_uri;
```

Nó có thể trả `https://app.example.test:8080/...`. Trong ví dụ public HTTPS chuẩn ở cổng 443, URL đúng thường **không ghi port**; nếu public dùng cổng HTTPS không mặc định, chỉ định **cổng public thực**, không lấy cổng listener nội bộ.

## 4. Cấu hình hai proxy: edge kết thúc TLS, origin chỉ nhận HTTP

Mô hình:

```text
Client HTTPS :443
      |
      v
Edge Nginx (10.0.0.10) --HTTP--> Origin Nginx (10.0.0.20:8080)
                                       |
                                       +--HTTP--> Backend (10.0.0.30:9000)

HTTP công khai :80 được edge redirect ngay, không gửi đến origin.
HTTPS công khai :443 được edge forward; origin không redirect lần nữa.
```

### 4.1. Edge Nginx: xác định scheme từ listener public

Cấu hình đặt trên **máy/instance edge**, không đặt trùng với cấu hình origin:

```nginx
server {
    listen 80;
    server_name app.example.test;

    return 308 https://app.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;

    location / {
        proxy_pass http://10.0.0.20:8080;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        # Giữ origin công khai đã được xác nhận tại edge.
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # CHỈ đúng với edge nhận TCP trực tiếp từ client.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Request-ID $request_id;
    }
}
```

Edge chỉ gửi request HTTPS public vào origin nên các giá trị `https` và `443` trong ví dụ này có căn cứ. Với một CDN khác phía trước edge, `$remote_addr` có thể là IP của CDN; phần IP client phải có thiết kế trusted proxies riêng, không lấy ví dụ này làm bộ khôi phục IP gốc dùng mọi topology.

Nếu edge đang ở trong mạng không tin cậy hoặc đường giữa edge và origin truyền thông tin nhạy cảm, cần cân nhắc **TLS/mTLS nội bộ**; HTTP nội bộ trong ví dụ chỉ minh họa cơ chế redirect và phải đặt trong miền mạng có kiểm soát.

### 4.2. Origin Nginx: phục vụ request, không ép HTTPS theo `$scheme`

Trên **instance origin**, listener HTTP nội bộ là chuyện bình thường:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    # KHÔNG đặt:
    # if ($scheme = http) {
    #     return 308 https://app.example.test$request_uri;
    # }

    location / {
        proxy_pass http://10.0.0.30:9000;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;

        # Chỉ hợp lệ khi origin bắt buộc đi qua edge tin cậy,
        # edge đã ghi đè XFP và ngăn truy cập trực tiếp.
        proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
        proxy_set_header X-Forwarded-Port $http_x_forwarded_port;
        proxy_set_header X-Request-ID $request_id;
    }
}
```

**Quan trọng về bảo mật:** chỉ chuyển tiếp `$http_x_forwarded_proto` nếu **edge đã chuẩn hóa header** và origin không cho client tự gọi vào listener này. Trong mô hình chỉ có HTTPS public, origin có thể thay bằng `proxy_set_header X-Forwarded-Proto https;` và `X-Forwarded-Port 443` cố định để giảm phụ thuộc header nhập vào.

Cần giới hạn đường vào origin bằng firewall/security group/network policy hoặc xác thực giữa các proxy. `server_name` và header Host **không phải** biện pháp xác thực kết nối từ edge.

### 4.3. Kết quả của cả hai loại request

| URL client gửi | Edge xử lý | Origin có được gọi? | Client nhận |
| --- | --- | --- | --- |
| `http://app.example.test/a` | Port 80 phát 308 | Không | `Location: https://app.example.test/a` |
| `http://app.example.test/a?q=1` | Port 80 phát 308 | Không | `Location: https://app.example.test/a?q=1` |
| `https://app.example.test/a` | Port 443 nhận TLS và proxy | Có | Response ứng dụng; **không tự redirect tới chính URL** |
| `https://app.example.test/login` | Port 443 nhận TLS và proxy | Có | Có thể là 200 hoặc 3xx do logic ứng dụng, không phải auto HTTP→HTTPS |
| `http://unknown.example.test/a` | Phụ thuộc default virtual host | Không nên mặc định chuyển theo Host tùy ý | Nên từ chối hoặc canonicalize bằng chính sách đã xác định |

## 5. Vì sao xuất hiện vòng lặp dù người dùng đang dùng HTTPS?

### 5.1. Vòng lặp loại A: origin kiểm tra HTTP nội bộ

Cấu hình **sai trong topology đã TLS offload**:

```nginx
server {
    listen 8080;

    if ($scheme = http) {
        return 301 https://app.example.test$request_uri;
    }

    location / {
        proxy_pass http://10.0.0.30:9000;
    }
}
```

Chuỗi thực tế:

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as Edge TLS
    participant O as Origin HTTP
    C->>E: GET https://app.example.test/a
    E->>O: GET /a qua HTTP
    O-->>E: 301 Location: https://app.example.test/a
    E-->>C: 301 Location: https://app.example.test/a
    C->>E: GET lại cùng URL HTTPS
    Note over C,O: Các bước lặp nếu origin luôn xét $scheme=http
```

**Cách sửa:** đặt chuyển HTTP→HTTPS ở edge thật sự nhìn thấy giao thức client. Origin không ép HTTPS chỉ vì nó nhận HTTP trong mạng nội bộ. Không nên sửa bằng cách “cài lại HTTPS trong browser” hay vô hiệu hóa kiểm tra certificate; nguyên nhân là chính sách ở sai tầng.

### 5.2. Vòng lặp loại B: CDN gọi origin bằng HTTP nhưng origin ép HTTPS

Giả sử client dùng HTTPS tới CDN nhưng chế độ kết nối **CDN→origin là HTTP**, trong khi origin luôn redirect HTTP sang HTTPS.

```text
Browser --HTTPS--> CDN --HTTP--> Origin
                              |
                              +--301 HTTPS public--> Browser
Browser --HTTPS--> CDN --HTTP--> Origin ... lặp
```

Một số nền tảng gọi kiểu triển khai này là chế độ HTTPS public nhưng dùng HTTP tới origin (thường được gọi là *Flexible SSL*). Nếu quyền quản lý hạ tầng cho phép, giải pháp tốt hơn thường là **CDN→origin cũng dùng HTTPS được xác thực**; hoặc để **CDN phát HTTP→HTTPS redirect tại edge** còn origin không áp lại trên chặng HTTP vốn phục vụ HTTPS public.

Không coi HTTP giữa các hệ thống qua mạng Internet là “an toàn vì trình duyệt thấy ổ khóa”. TLS chỉ bảo vệ những chặng nơi nó thực sự được thiết lập; hãy bảo vệ mọi chặng vượt qua ranh giới mạng không tin cậy.

### 5.3. Vòng lặp loại C: proxy trung gian làm mất scheme công khai

```text
Browser HTTPS → Edge HTTPS terminator → Middle Nginx HTTP → Backend HTTP
                      XFP=https               |
                                              +-- XFP bị đổi thành http
```

Ở middle Nginx:

```nginx
# Có thể sai khi middle chỉ nhìn thấy HTTP từ edge:
proxy_set_header X-Forwarded-Proto $scheme;
```

Vì `$scheme` của middle là `http`, backend nhận `X-Forwarded-Proto: http`, tưởng browser dùng HTTP rồi trả redirect HTTPS. Browser mở lại cùng URL, edge tiếp tục gửi HTTP nội bộ, backend tiếp tục phát redirect.

Nếu edge là nguồn tin cậy duy nhất, middle có thể **giữ và chuyển tiếp** header edge đã xác minh:

```nginx
# Chỉ dùng khi middle nhận request duy nhất từ edge tin cậy.
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
```

Nếu toàn bộ request công khai chỉ được nhận qua HTTPS edge, một giá trị `https` cố định trong middle cũng có thể đơn giản hơn. Cần đồng bộ với logic framework xử lý trusted proxies và không cho bypass middle.

### 5.4. Vòng lặp loại D: HTTP→HTTPS và HTTPS→HTTP trái nhau

Ví dụ:

- Edge rule: mọi HTTP phải chuyển thành HTTPS.
- Backend canonical URL cấu hình thành `http://app.example.test`, trả `302` từ HTTPS về HTTP.

Kết quả:

```text
http://app.example.test/a
  -> https://app.example.test/a   (edge)
  -> http://app.example.test/a    (backend)
  -> https://app.example.test/a   (edge)
  -> ...
```

**Cách sửa:** thống nhất public base URL của ứng dụng là HTTPS, cùng các cấu hình framework: trusted proxy scheme, canonical origin, redirect URL, callback/auth URL. Không thêm một quy tắc redirect mới để “cân bằng” hai quy tắc đang mâu thuẫn.

### 5.5. Vòng lặp loại E: hostname canonical đối nghịch

```text
https://www.example.test/a   -> https://example.test/a
https://example.test/a       -> https://www.example.test/a
```

Hai tầng có quan điểm khác nhau về **hostname chuẩn**. Dù scheme đều là HTTPS, client vẫn mắc vòng lặp. Hãy chọn một hostname canonical, cập nhật nhất quán rule ở CDN, edge, Nginx và backend. Với HTTPS, certificate phải hợp lệ **cho cả hostname đầu vào** trước khi trình duyệt có thể đọc Location.

### 5.6. Vòng lặp loại F: sai port công khai

Origin nghe `:8080` và dựng `https://app.example.test:8080/a`. Edge public chỉ nghe HTTPS :443. Client có thể kết nối lỗi, hoặc nếu cổng 8080 mở theo cách khác, bị đưa qua một luồng redirect không mong đợi.

**Cách sửa:** phân biệt `$server_port` của chặng hiện tại với **public port**. Không đưa cổng nội bộ vào URL client. Khi public HTTPS dùng cổng tùy chỉnh, sử dụng cổng đó có chủ đích và kiểm tra listener/certificate/forwarding tương ứng.

## 6. X-Forwarded-Proto: khi nào có thể sử dụng?

`X-Forwarded-Proto` là header HTTP phổ biến dùng để chuyển giao thức công khai qua proxy. Ví dụ edge đã kiểm tra TLS:

```http
Host: app.example.test
X-Forwarded-Proto: https
X-Forwarded-Host: app.example.test
X-Forwarded-Port: 443
```

Điều cần nhớ: **Nginx không tự coi header này là chứng cứ HTTPS**, và bản thân client có thể tự gửi nó.

### 6.1. Những giá trị Nginx thực sự cung cấp

| Biến/header | Nó mô tả gì? | Có đủ để xác định giao thức HTTPS public không? |
| --- | --- | --- |
| `$scheme` | `http` hoặc `https` của request tới **Nginx hiện tại** | Có nếu Nginx là edge thực, không nếu TLS kết thúc trước |
| `$https` | `on` khi kết nối SSL/TLS trực tiếp tới Nginx; rỗng nếu không | Không khi origin nhận HTTP từ edge |
| `$server_port` | Port listener hiện tại | Không khi public và internal port khác |
| `$ssl_server_name` | SNI trong TLS handshake trực tiếp tới Nginx | Có thể rỗng ở origin; SNI cũng không tự xác thực Host |
| `$host` | Host mà Nginx xác định từ request theo quy tắc của nó | Không chứa sự thật scheme; có thể chịu ảnh hưởng đầu vào |
| `$http_host` | Header Host mà Nginx nhận, có thể kèm port | Không đủ tin cậy để tự ghép Location |
| `$http_x_forwarded_proto` | Header XFP Nginx nhận được | Chỉ đáng tin nếu proxy trước đã chuẩn hóa và origin bị bảo vệ |
| `$http_x_forwarded_host` | Header XFH Nginx nhận được | Có thể bị client khai tùy ý nếu không lọc |
| `$request_uri` | URI mà Nginx nhận, thường gồm path và query | Hữu ích cho đích redirect; có thể đã bị một proxy trước rewrite |

Ngay cả khi `$http_x_forwarded_proto = https`, điều đó **không** làm `$scheme` tự chuyển từ `http` thành `https`. Nginx phân biệt rõ dữ liệu header và giao thức kết nối.

### 6.2. Vì sao không tin header từ bất kỳ client nào?

Client có thể tự gửi:

```bash
curl -i http://127.0.0.1:8080/ \
  -H 'Host: app.example.test' \
  -H 'X-Forwarded-Proto: https' \
  -H 'X-Forwarded-Host: attacker.example'
```

Lệnh trên **không tạo một kết nối TLS**, chỉ đính kèm chuỗi header. Nếu origin tin header do client tự khai, nó có thể:

- Nhầm HTTP thực thành HTTPS.
- Bỏ qua chính sách redirect hoặc middleware secure transport.
- Dựng URL tới hostname bên ngoài do người gửi chọn.
- Tạo link đăng nhập/khôi phục mật khẩu hoặc OAuth callback không đúng domain.
- Che dấu vấn đề đường vào origin bị bypass edge.

Chỉ cho phép đọc XFP/XFH với ngữ nghĩa đáng tin khi **đường kết nối phải qua ingress kiểm soát**, ingress **xóa/ghi đè** header giả, và backend/framework có cấu hình trusted proxy/host tương ứng.

### 6.3. Giữ một nguồn sự thật qua nhiều hop

Giả sử edge tiếp nhận HTTPS và set `X-Forwarded-Proto: https`. Mỗi proxy tiếp theo phải làm **một trong hai việc có chủ đích**:

- Chuyển tiếp giá trị đã được edge chuẩn hóa **trên kênh tin cậy**, không ghi đè bằng `$scheme` HTTP nội bộ.
- Hoặc tự đặt giá trị cố định `https` khi topology bảo đảm tất cả request public tới đó đều là HTTPS.

Không nối thêm mù quáng `https,http` hoặc lấy phần tử đầu/ cuối của một chuỗi forwarding khi chưa có hợp đồng rõ giữa các proxy. Header chuẩn `Forwarded` theo RFC 7239 có thể truyền `proto=`/`host=` nhưng cũng là dữ liệu HTTP cần kiểm soát; Nginx không tự dùng nó để sửa `$scheme`.

Đặc biệt, `proxy_set_header` có quy tắc **kế thừa theo nhóm**: thêm một `proxy_set_header` ở `location` có thể khiến các header cùng nhóm từ `server`/`http` không còn được kế thừa. Nếu XFP/Host bất ngờ sai sau một thay đổi nhỏ, kiểm tra **bộ header thực sự được gửi tới backend**.

## 7. Trường hợp đặc biệt: buộc origin quyết định redirect theo scheme công khai

Cách ưu tiên vẫn là **edge tự redirect HTTP**. Tuy nhiên, có hệ thống mà edge chỉ chuyển tiếp cả HTTP và HTTPS tới một origin, còn origin buộc phải quyết định redirect. Khi đó **không dùng `$scheme` origin**; chỉ cân nhắc forwarded scheme **được chứng thực bằng ranh giới mạng**.

Mô hình:

```text
HTTP public  :80 ──┐
                    ├─> Edge (ghi đè XFP bằng scheme thật) ─HTTP─> Origin
HTTPS public :443 ──┘
```

### 7.1. Edge chuyển tiếp hai giao thức và ghi đè scheme

**Chỉ dành cho topology bắt buộc để origin quyết định.** Trên edge trực tiếp lắng nghe public HTTP/HTTPS:

```nginx
server {
    listen 80;
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;

    location / {
        proxy_pass http://10.0.0.20:8080;

        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;

        # $scheme đáng tin ở EDGE vì edge trực tiếp nhận request.
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;
    }
}
```

Ở edge này, `$scheme` thực sự mô tả giao thức công khai. Nhưng nếu **edge lại đứng sau CDN có TLS offload**, `$scheme` có thể chỉ là HTTP giữa CDN→edge; phải dùng nguồn giao thức công khai do CDN đáng tin cung cấp, không sao chép mẫu một cách máy móc.

### 7.2. Origin chỉ cho giá trị forwarded hợp lệ

Tại Nginx origin (hạ tầng chỉ cho edge kết nối trực tiếp):

```nginx
# Đặt map trong http {}, không đặt trong server/location.
map $http_x_forwarded_proto $trusted_public_scheme {
    default "";
    http  http;
    https https;
}

server {
    listen 8080;
    server_name app.example.test;

    # Dùng if chỉ để return trong ngữ cảnh server này.
    if ($trusted_public_scheme = "") {
        return 400;
    }

    if ($trusted_public_scheme = http) {
        return 308 https://app.example.test$request_uri;
    }

    location / {
        proxy_pass http://10.0.0.30:9000;
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Proto $trusted_public_scheme;
    }
}
```

Khi request public HTTP tới edge, origin nhận `XFP=http` và trả redirect. Khi request public HTTPS, origin nhận `XFP=https` và xử lý bình thường: **không có vòng lặp**.

Tuy nhiên, `map` chỉ giới hạn **giá trị cú pháp** là `http` hoặc `https`, **không xác thực ai đã gửi nó**. An toàn thực tế vẫn phụ thuộc firewall/network policy hoặc xác thực edge→origin; origin không được công khai chấp nhận header do bất kỳ client nào gửi. Với hệ thống đơn giản, đặt redirect ở edge như mục 4 sẽ giảm rủi ro vận hành hơn.

### 7.3. Không dùng XFP không kiểm soát để ghép URL host

Mẫu sau vừa phức tạp vừa nguy hiểm:

```nginx
# KHÔNG dùng với forwarded header do client có thể gửi:
# return 308 $http_x_forwarded_proto://$http_x_forwarded_host$request_uri;
```

Nếu XFP nhận `javascript`, `ftp` hoặc XFH nhận hostname tấn công, bạn đã biến một input không tin cậy thành URL chuyển hướng. Giải pháp không phải regex “xóa vài ký tự lạ” mà là **origin public cố định/allowlist** và header chuẩn hóa ở edge.

## 8. Backend ứng dụng và framework cũng có thể tạo vòng lặp

Ngay cả khi cả hai Nginx đã cấu hình đúng, backend vẫn có thể tự phát redirect HTTP→HTTPS theo middleware:

```text
Client:          https://app.example.test/dashboard
Edge:            HTTPS, chuyển HTTP origin
Origin:          HTTP, chuyển HTTP backend
Backend thấy:    HTTP socket và không tin forwarded proto
Backend trả:     302/307 Location: https://app.example.test/dashboard
```

Cấu hình backend thường cần biết **public base URL** hoặc **trusted proxy headers**. Ví dụ tùy framework: proxy trust list, forwarded scheme, secure cookies, URL generator, redirect URI callback, danh sách trusted hosts.

### 8.1. Hướng xử lý ưu tiên

1. Xác định backend đang kiểm tra điều gì: socket TLS, `X-Forwarded-Proto`, header `Forwarded`, hay biến môi trường canonical URL?
2. Xác định proxy nào **tạo giá trị trusted**, proxy nào đang ghi đè lại.
3. Cấu hình backend **chỉ tin proxy cụ thể**, tránh tin forwarded headers từ mọi peer Internet.
4. Nếu backend cho phép, thiết lập public base URL thành `https://app.example.test` và kiểm tra redirect login/permission/cookie.
5. Tránh thêm `proxy_redirect` với regex rộng để che một hệ thống không thống nhất về scheme; trước tiên sửa nguồn tạo redirect.

Không có cấu hình framework chung cho tất cả Node.js, Java, PHP, Python và Go. Cần đọc contract/version cụ thể để xác định cơ chế `trust proxy`, cách chọn Host và cách xử lý secure cookies.

### 8.2. Các cookie cần kiểm tra

Sau khi chuyển HTTPS, cookie phiên thường cần chính sách phù hợp như `Secure`, `HttpOnly` và `SameSite` theo ứng dụng. Một backend chỉ thấy HTTP nội bộ có thể quyết định sai việc phát cookie `Secure` nếu không được cấu hình public scheme đúng.

Đây là ví dụ vì sao việc truyền `X-Forwarded-Proto` đáng tin quan trọng hơn chỉ sửa `Location` trên proxy. `proxy_redirect` không tự sửa mọi thuộc tính cookie; Nginx có các directive proxy cookie khác khi thực sự cần nhưng nguồn cấu hình tốt nhất thường là ứng dụng.

## 9. Chọn mã chuyển hướng 301, 302, 307 hay 308

`return` có thể phát URL chuyển hướng với một số mã 3xx:

| Mã | Tính lâu dài | HTTP method/body khi client follow | Khi cân nhắc |
| --- | --- | --- | --- |
| `301 Moved Permanently` | Lâu dài, có thể được cache | Lịch sử client có thể đổi POST thành GET | URL cũ → URL mới lâu dài; thận trọng với request không phải GET |
| `302 Found` | Tạm thời | Một số client đổi POST thành GET | Thử chính sách redirect trước khi cố định vĩnh viễn |
| `303 See Other` | Tạm chuyển sang resource khác | Thường dùng GET ở đích, đặc biệt sau POST | Luồng Post/Redirect/Get |
| `307 Temporary Redirect` | Tạm thời | **Giữ method và body** | Thử redirect HTTPS khi muốn bảo toàn method |
| `308 Permanent Redirect` | Lâu dài, có thể cache | **Giữ method và body** | Chính sách HTTP→HTTPS đã ổn định, muốn bảo toàn method |

Với một site chủ yếu GET/HEAD, `301` có thể đáp ứng yêu cầu redirect lâu dài. `308` giữ method/body rõ ràng hơn, hữu ích nếu muốn nâng cấp URL của request POST/PUT mà client vẫn gửi cùng method. Tuy vậy, việc **phát lại body qua redirect** có thể không thích hợp với upload lớn hoặc dữ liệu nhạy cảm; chính sách endpoint cần được đánh giá.

### 9.1. Vì sao nên thử bằng redirect tạm trước?

Các mã vĩnh viễn như 301/308 có thể được trình duyệt/CDN cache. Sau khi sửa cấu hình server, browser vẫn có thể tự dùng redirect cũ mà không hỏi server, khiến bạn tưởng lỗi chưa hết.

Quy trình thực tế:

- Khi thử, dùng 302 hoặc 307 trong môi trường kiểm thử với path/domain đại diện.
- Kiểm tra certificate, hostname canonical, query, POST và các rule upstream.
- Chỉ chuyển sang 301/308 khi chắc rằng policy vĩnh viễn đúng.
- Khi chẩn đoán lỗi đã triển khai, thử bằng `curl` từ client mới hoặc môi trường không giữ redirect cũ, đồng thời kiểm tra CDN cache.

Đừng dùng redirect vĩnh viễn để che một lỗi chưa hiểu, vì rollback ở client có thể không nhanh như rollback file Nginx.

### 9.2. Nginx phiên bản cũ

Tài liệu Nginx ghi nhận mã `308` chỉ được xử lý như redirect từ các phiên bản đã hỗ trợ tương ứng (từ 1.13.0). Trong môi trường bản rất cũ, kiểm tra `nginx -v` và tài liệu phiên bản trước khi dùng. Không lấy cấu hình hiện đại làm bảo đảm cho mọi binary đã được cài từ nhiều năm trước.

## 10. HSTS: nâng cấp ở trình duyệt, không phải quy tắc proxy thông thường

**HTTP Strict Transport Security (HSTS)** là chính sách được website khai báo qua HTTPS để browser ghi nhớ phải dùng HTTPS cho domain trong một khoảng thời gian.

Ví dụ ở **HTTPS public edge**:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;

    # Bắt đầu thử ở thời hạn ngắn trước khi áp policy lâu dài.
    add_header Strict-Transport-Security "max-age=300" always;

    location / {
        proxy_pass http://10.0.0.20:8080;
    }
}
```

Khi browser đã nhận header HSTS **qua HTTPS hợp lệ**, các lần điều hướng sau tới `http://app.example.test` có thể được browser tự nâng lên HTTPS **trước khi gửi HTTP request**. Điều này khác với việc server port 80 trả `301`/`308`.

### 10.1. HSTS không tự chữa vòng lặp ở origin

Nếu browser đã mở HTTPS, edge vẫn gửi HTTP vào origin và origin cứ trả 301 về HTTPS, **HSTS không sửa được topology sai đó**. Nó chỉ thay cách browser chọn scheme lúc bắt đầu một request.

Tương tự, gửi header `Strict-Transport-Security` trên HTTP không khiến browser tin header ấy; HSTS được chấp nhận theo điều kiện HTTPS hợp lệ.

### 10.2. Cẩn trọng với includeSubDomains và preload

Ví dụ chính sách mạnh hơn:

```nginx
# Chỉ sau khi kiểm tra mọi subdomain và quy trình vận hành:
add_header Strict-Transport-Security
    "max-age=31536000; includeSubDomains";
```

Nếu bật `includeSubDomains`, **mọi subdomain thuộc phạm vi chính sách** có thể phải hoạt động qua HTTPS. Điều này có thể ảnh hưởng các dịch vụ nội bộ, trang thử nghiệm hoặc subdomain cũ chưa có TLS.

HSTS preload là cam kết vận hành sâu hơn; không thêm `preload` hay đề nghị đăng ký danh sách preload khi chưa xác minh đầy đủ yêu cầu, khả năng duy trì HTTPS lâu dài và kế hoạch thay đổi domain. Gỡ HSTS/cached redirect có thể không tác động tức thì tới mọi client.

### 10.3. Quy tắc kế thừa add_header

`add_header` có các quy tắc kế thừa cần chú ý. Nếu một `location` tự đặt thêm `add_header`, trên các phiên bản/cấu hình liên quan, header HSTS khai báo ở `server` có thể **không được kế thừa** theo cách bạn nghĩ.

Kiểm tra `curl -D -` ở các route 200, 3xx, 4xx/5xx phù hợp và cấu hình thực sự nạp. `always` giúp header áp dụng với nhiều status hơn; nó không làm HTTP trở thành HTTPS và không sửa ranh giới TLS.

## 11. Certificate, SNI và hostname canonical

Đổi HTTP sang HTTPS chỉ hoàn tất khi trình duyệt có thể **thiết lập TLS hợp lệ ở URL đích**.

Ví dụ bạn chuyển:

```text
http://www.example.test/account
→ https://app.example.test/account
```

Cần đảm bảo:

- DNS công khai của `app.example.test` dẫn đến edge có listener HTTPS.
- Certificate ở edge hợp lệ cho `app.example.test`.
- Host trong URL và SNI được cấu hình đúng tại virtual host.
- Đường chuyển hướng HTTP→HTTPS không đưa port nội bộ vào URL.
- Nếu người dùng ban đầu đã dùng `https://www.example.test` và cần redirect sang `https://app.example.test`, **certificate của `www.example.test` cũng phải hợp lệ** để browser nhận được response redirect qua TLS.

**Redirect HTTPS không bỏ qua bước xác minh chứng chỉ của hostname đầu vào.** Trình duyệt không thể an toàn đọc 301 của một host HTTPS có certificate sai chỉ vì đích cuối có certificate đúng.

### 11.1. SNI và HTTP Host là hai dữ liệu khác nhau

`curl -H 'Host: app.example.test' https://127.0.0.1/` chỉ thay HTTP Host; nó **không nhất thiết tạo SNI của `app.example.test`**. Khi kiểm thử TLS virtual host, dùng hostname trong URL và `--resolve` hoặc DNS phù hợp để giữ SNI:

```bash
curl -v --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/
```

Certificate trong lab phải phù hợp tên hoặc bạn phải cung cấp CA nội bộ bằng `--cacert`. `-k` chỉ bỏ xác minh trong lab có chủ đích; **không** dùng kết quả của `-k` như bằng chứng HTTPS production an toàn.

### 11.2. TLS termination không đồng nghĩa mã hóa end-to-end

Nếu browser→CDN là HTTPS nhưng CDN→origin là HTTP, đường truyền đoạn sau vẫn không được TLS bảo vệ. Khi dữ liệu vượt qua mạng không tin cậy, nên triển khai HTTPS được xác thực hoặc mTLS giữa các proxy và backend theo kiến trúc phù hợp.

Đổi `X-Forwarded-Proto` thành `https` **không mã hóa** một kết nối HTTP nội bộ. Header chỉ mô tả scheme công khai mà proxy phía trước đã xác định.

## 12. ACME HTTP-01 và đường dẫn ngoại lệ trên port 80

Một số hệ thống dùng ACME HTTP-01 để chứng minh quyền kiểm soát domain và cấp/gia hạn certificate. Tùy CA và hạ tầng, cần cho phép token thử thách được phục vụ ở:

```text
http://app.example.test/.well-known/acme-challenge/<token>
```

Nếu mọi HTTP request đều bị redirect mà ACME client/CA không theo đúng đường mong muốn, certificate có thể không được gia hạn. Có thể tách location dành cho challenge tại edge:

```nginx
server {
    listen 80;
    server_name app.example.test;

    location ^~ /.well-known/acme-challenge/ {
        root /var/www/acme;
        default_type text/plain;
        try_files $uri =404;
    }

    location / {
        return 308 https://app.example.test$request_uri;
    }
}
```

Đây chỉ là một phương án cho **webroot HTTP-01** khi token thực sự nằm dưới `/var/www/acme/.well-known/acme-challenge/`. Certificate manager cũng có thể tự cấu hình challenge, hoặc hệ thống dùng DNS-01/ TLS-ALPN-01 theo hỗ trợ. Hãy kiểm tra cơ chế của công cụ cấp certificate đang dùng.

**Lỗi hay gặp:** đặt `return 308 ...;` trực tiếp ở cấp `server` và tưởng một `location` cho ACME luôn ghi đè nó. Các directive rewrite ở cấp `server` có thể được xử lý trước location selection; nếu cần ngoại lệ, đặt redirect trong `location /` như ví dụ và kiểm thử đường challenge thực tế.

### 12.1. Kiểm thử mà không cần đợi certificate hết hạn

```bash
curl -sS -D - -o /dev/null \
  http://app.example.test/.well-known/acme-challenge/test-token

curl -sS -D - -o /dev/null \
  http://app.example.test/login
```

Ở môi trường lab, URL challenge có thể trả 404 nếu file test không tồn tại; điều quan trọng là request **được xử lý bởi location challenge**, không bị redirect ngoài ý định. Khi thử thực tế phải đặt token đúng và chạy quy trình kiểm tra dry-run của certificate manager nếu được hỗ trợ.

## 13. Host, path, query và prefix khi redirect qua nhiều proxy

Một URL client có các phần:

```text
https://app.example.test:443/portal/orders?id=7
└scheme┘ └──hostname──┘└port┘ └──path───┘└query┘
```

Mục tiêu chuyển HTTP sang HTTPS thường là **chỉ thay scheme**, giữ host hợp lệ, path và query. Nhưng nhiều proxy có thể còn thay hostname canonical hoặc rewrite path prefix.

### 13.1. Path prefix có thể bị xóa trước khi đến origin

Giả sử client gọi `https://app.example.test/portal/dashboard` nhưng edge bỏ `/portal/` khi proxy tới origin. Khi origin nhận `/dashboard`, `$request_uri` của origin **không còn chứa prefix công khai**.

Nếu origin phát:

```nginx
# Ví dụ dễ sai sau khi edge đã bỏ prefix:
return 308 https://app.example.test$request_uri;
```

client có thể bị chuyển sang `https://app.example.test/dashboard` và mất `/portal/`. Đó là thêm một lý do nên đặt redirect scheme tại **edge trước khi rewrite path**, hoặc truyền/thiết kế public base path rõ ràng.

### 13.2. Giữ query phải có chủ đích

`$request_uri` có thể giữ cả query:

```text
/checkout?cart=123&coupon=SAVE
```

Tuy nhiên không phải mọi query đều nên được chuyển tiếp: URL có thể mang token đăng nhập, tracking, redirect target hay dữ liệu nhạy cảm. Nếu cần canonicalization khác với thay scheme đơn thuần, phải xác định chính sách query cho endpoint liên quan.

### 13.3. Không dựng Location từ Host chưa kiểm soát

Ví dụ:

```nginx
# Dễ dẫn đến open redirect trên default server:
# return 308 https://$http_x_forwarded_host$request_uri;
```

Kẻ gửi có thể tự khai `X-Forwarded-Host: attacker.example` ở một tầng không được chuẩn hóa. Dù đó là redirect từ HTTP sang HTTPS, domain đích vẫn do kẻ gửi kiểm soát.

Phương án an toàn:

- Với một site: dùng origin canonical **cố định**.
- Với nhiều tên hợp lệ: khai virtual host/`map` allowlist, có default server từ chối hostname lạ.
- Ở edge: chuẩn hóa `Host`/`X-Forwarded-Host` và không cho origin bypass.
- Ở backend: chỉ chấp nhận trusted hosts cho URL generator/callback/password reset.

### 13.4. Ví dụ redirect www sang hostname chuẩn

```nginx
# Ở HTTP edge:
server {
    listen 80;
    server_name www.example.test example.test;

    return 308 https://example.test$request_uri;
}

# Ở HTTPS edge, phải có certificate hợp lệ bao phủ
# cả www.example.test và example.test khi phục vụ cả hai.
server {
    listen 443 ssl;
    server_name www.example.test;

    ssl_certificate     /etc/nginx/certs/combined-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/combined-privkey.pem;

    return 308 https://example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name example.test;

    ssl_certificate     /etc/nginx/certs/combined-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/combined-privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host example.test;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

**Thống nhất canonical host ở mọi tầng**: CDN rule, edge Nginx, origin, backend app và link tuyệt đối. Nếu backend lại cố chuyển `example.test` về `www.example.test`, bạn sẽ có vòng lặp hostname dù TLS và scheme đều đúng.

## 14. Redirect do Nginx và do upstream phát là hai trường hợp khác nhau

### 14.1. Nginx phát Location trực tiếp

```nginx
location = /old {
    return 308 https://app.example.test/new;
}
```

Trong ví dụ này Nginx tự tạo response 308, không gọi upstream. `proxy_redirect` không phải công cụ sửa URL do chính `return` tạo. Muốn sửa, đổi biểu thức `return` và kiểm tra nó có đang chạy ở đúng hop không.

### 14.2. Backend trả Location sai vì không biết public origin

```http
HTTP/1.1 302 Found
Location: http://backend.internal:9000/login
```

Backend có thể tạo URL sai scheme/host sau khi TLS offload. **Ưu tiên sửa cấu hình public URL/trusted proxy tại backend**. Khi chưa thể sửa app, Nginx dùng `proxy_redirect` cụ thể trong `location` có `proxy_pass`:

```nginx
location / {
    proxy_pass http://backend.internal:9000;

    proxy_set_header Host app.example.test;
    proxy_set_header X-Forwarded-Proto https;

    # Chỉ sửa hostname nội bộ đã biết.
    proxy_redirect http://backend.internal:9000/
                   https://app.example.test/;
}
```

Quy tắc này có thể đổi:

```text
Upstream Location: http://backend.internal:9000/login
Client Location:   https://app.example.test/login
```

`proxy_redirect` làm việc với header `Location`/`Refresh` được upstream HTTP trả, **không sửa mọi URL trong HTML/JavaScript/JSON** và không giải quyết sai lệch quyền tin cậy của header forwarding. Nếu backend trả redirect về **chính URL HTTPS public**, sửa `proxy_redirect` không nên là giải pháp vòng lặp; cần tìm nguyên nhân vì sao app cứ phát redirect đó.

### 14.3. Relative Location không thay scheme

`Location: /login` thường giúp giữ **origin mà browser đang nhìn thấy**. Nếu browser đã ở `https://app.example.test/account`, nó sẽ mở `https://app.example.test/login`.

Nhưng nếu browser ban đầu đang ở `http://app.example.test/account`, relative Location vẫn đưa nó tới **HTTP** cùng origin. Do đó **relative redirect không thay thế HTTP→HTTPS redirect ở edge**. Nó hữu ích cho đổi path **sau khi đã ở HTTPS public**.

Nginx có `absolute_redirect off;` để phát Location tương đối trong những tình huống Nginx tạo redirect phù hợp, nhưng directive này **không tự đổi HTTP sang HTTPS**. Không dùng nó làm “bản vá” cho một chính sách nâng cấp scheme bị đặt sai tầng.

## 15. Lab tự chứa: mô phỏng vòng lặp và header qua ba tầng Nginx

Để tập trung vào logic, lab này dùng **HTTP trên loopback** để mô phỏng edge đã kết thúc HTTPS. Nó **không thực sự thiết lập TLS**; khi kiểm tra certificate/SNI phải dùng một edge HTTPS thật theo mục 4 và mục 16.

Bốn listener trong một Nginx instance lab:

- `127.0.0.1:18080` — mô phỏng HTTP public, phát redirect HTTPS.
- `127.0.0.1:18081` — mô phỏng **chặng bên trong edge sau khi HTTPS đã được kết thúc**, ghi `XFP=https` cho origin.
- `127.0.0.1:18082` — Nginx origin chỉ nhận HTTP nội bộ.
- `127.0.0.1:19090` — backend echo một số header.

**Chỉ dùng trên loopback** và trong một instance Nginx lab có port trống; không đặt chung với hệ thống production. Các khối `server` phải được đặt trong context `http`.

### 15.1. Backend echo để xem header mà app nhận

```nginx
server {
    listen 127.0.0.1:19090;
    server_name backend.lab;

    location / {
        default_type text/plain;

        return 200 "backend_scheme=$scheme\nhost=$host\nforwarded_proto=$http_x_forwarded_proto\nforwarded_host=$http_x_forwarded_host\npath=$request_uri\n";
    }
}
```

Backend chỉ thấy HTTP nội bộ nên `backend_scheme=http` là **kết quả đúng** của lab. Trường `forwarded_proto=https` mới là bằng chứng **được edge mô phỏng truyền theo hợp đồng** (và chỉ đáng tin vì lab định nghĩa đường vào).

### 15.2. Origin an toàn và một endpoint cố tình sai

```nginx
server {
    listen 127.0.0.1:18082;
    server_name app.example.test;

    # Lab cho thấy nguyên nhân gây loop. Không dùng rule này thật.
    location = /bad-redirect {
        return 308 https://app.example.test$request_uri;
    }

    location / {
        proxy_pass http://127.0.0.1:19090;

        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
        proxy_set_header X-Forwarded-Port $http_x_forwarded_port;
    }
}
```

Endpoint `/bad-redirect` cố tình phát redirect HTTPS **bất kể request bên ngoài đã HTTPS hay chưa**. Nếu gọi nó qua edge HTTPS thật và lặp, client sẽ luôn quay lại chính URL đó. Các endpoint khác không ép HTTPS theo `$scheme` nội bộ.

### 15.3. Edge HTTP redirect và edge HTTPS giả lập

```nginx
# Mô phỏng request HTTP công khai: chỉ redirect.
server {
    listen 127.0.0.1:18080;
    server_name app.example.test;

    return 308 https://app.example.test$request_uri;
}

# CHỈ MÔ PHỎNG đoạn sau TLS termination bằng HTTP loopback.
# Không phải listener HTTPS và không có certificate.
server {
    listen 127.0.0.1:18081;
    server_name app.example.test;

    location / {
        proxy_pass http://127.0.0.1:18082;

        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Port 443;
    }
}
```

Cấu hình có hostname `app.example.test` nhưng truy cập thử qua `127.0.0.1` bằng `curl -H Host`. Nginx lab **không cần DNS public**, vì client kết nối thẳng vào loopback.

### 15.4. Kiểm tra cú pháp và gửi request

```bash
sudo nginx -t
# Chỉ reload đúng instance lab sau khi test thành công:
sudo nginx -s reload
```

**Kiểm tra HTTP redirect:**

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:18080/start?x=1'
```

Kỳ vọng:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://app.example.test/start?x=1
```

**Kiểm tra chặng phía sau edge HTTPS đã mô phỏng:**

```bash
curl -i \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:18081/dashboard'
```

Body backend thường có dạng:

```text
backend_scheme=http
host=app.example.test
forwarded_proto=https
forwarded_host=app.example.test
path=/dashboard
```

Đây là minh chứng rằng **backend có thể nhận HTTP mà request public vẫn được mô tả là HTTPS** sau khi proxy đáng tin đã kết thúc TLS.

**Kiểm tra edge có ghi đè header giả:**

```bash
curl -i \
  -H 'Host: app.example.test' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example' \
  'http://127.0.0.1:18081/dashboard'
```

Kỳ vọng `forwarded_proto=https`, `forwarded_host=app.example.test` ở backend vì edge mô phỏng **ghi đè** giá trị client đưa vào, không chuyển nguyên header. Nếu kết quả khác, cần kiểm tra cấu hình đã nạp, HTTP proxy khác hoặc location xử lý request.

**Tái hiện rule sai:**

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:18081/bad-redirect'
```

Kỳ vọng nhận 308 tới `https://app.example.test/bad-redirect`. Trong lab này chưa có listener TLS, **không tự dùng `-L` để theo redirect tới Internet**. Nếu thay mô phỏng thành edge HTTPS thật, browser sẽ quay lại URL HTTPS mà origin vẫn phát cùng redirect: đó là vòng lặp.

### 15.5. Điều kiện kết luận lab

| Phép thử | Kết quả kỳ vọng | Điều được chứng minh |
| --- | --- | --- |
| `:18080/start?x=1` | 308 về HTTPS public, giữ query | HTTP public nên được nâng cấp tại edge |
| `:18081/dashboard` | 200, body backend thể hiện XFP=https | HTTP nội bộ không đồng nghĩa HTTP công khai |
| `:18081/dashboard` với XFP giả http | Backend vẫn thấy XFP=https | Edge đã ghi đè header không tin cậy |
| `:18081/bad-redirect` | 308 về chính path HTTPS public | Origin redirect vô điều kiện có thể tạo loop |
| Gọi origin `:18082` trực tiếp | Có thể bypass mô phỏng edge nếu truy cập được | Production phải bảo vệ origin bằng mạng/xác thực |
| Host khác nhưng edge luôn đặt Host cố định | Backend vẫn thấy canonical host | Header mang đến backend không phải Host tùy ý |

Lab không kiểm chứng certificate, TLS cipher, SNI, CDN rule thật hoặc framework application trust. Những phần đó cần được thử riêng theo topology triển khai.

## 16. Cách dùng curl quan sát chính xác chuỗi Location

### 16.1. Đọc header không tự follow

```bash
curl -sS -D - -o /dev/null \
  'http://app.example.test/account?view=short'
```

Xem `HTTP/1.1 301`/`308` và `Location`. Nếu client bị chuyển hướng, đừng chỉ đo status cuối; **Location của từng bước** mới giúp xác định tầng nào gây vòng lặp.

### 16.2. Theo dõi redirect với giới hạn

```bash
curl -v -L --max-redirs 6 \
  'http://app.example.test/account?view=short'
```

`-L` cho phép theo redirect; `--max-redirs` giúp dừng khi có loop. Với request có body hoặc authorization, **không tự động dùng `-L` lên endpoint giao dịch để thử lỗi** vì các method 307/308 có thể phát lại body. Dùng GET vô hại hoặc route lab.

Có thể dùng `curl -I` để đọc header HEAD, nhưng một ứng dụng có thể xử lý HEAD khác GET. Khi cần kiểm thử behavior của GET, dùng `curl -D - -o /dev/null` để gửi GET thật.

### 16.3. Thử đúng virtual host HTTPS/SNI mà không đổi DNS toàn hệ thống

```bash
# Khi edge HTTPS lab có certificate hợp lệ cho app.example.test:
curl -v --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/dashboard

# Khi muốn thử cả HTTP port 80 và HTTPS 443 trên loopback:
curl -v -L --max-redirs 6 \
  --resolve app.example.test:80:127.0.0.1 \
  --resolve app.example.test:443:127.0.0.1 \
  http://app.example.test/dashboard
```

`--resolve` giữ hostname `app.example.test` trong URL, vì vậy SNI và HTTP Host/authority đi theo hostname đó, chỉ thay IP kết nối cho phép thử. Nếu certificate do CA nội bộ cấp, dùng `--cacert` với CA tương ứng thay vì bỏ xác minh bằng `-k`.

### 16.4. Tách từng hop để tìm nơi phát redirect

Thực hiện trong mạng lab hoặc mạng quản trị được phép:

```bash
# Gọi trực tiếp Nginx origin qua HTTP nội bộ.
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  -H 'X-Forwarded-Proto: https' \
  http://10.0.0.20:8080/dashboard

# Khi cần thử edge thực qua HTTPS, giữ SNI và Host đúng:
curl -v https://app.example.test/dashboard
```

Lệnh nội bộ chỉ mô phỏng header mà edge phải gửi; **không chứng minh** origin đã được khóa đường truy cập hay TLS public đang hoạt động. Nếu gọi trực tiếp origin vẫn tạo 308 tới chính URL dù XFP=https đáng tin theo thiết kế, hãy tìm redirect ở Nginx origin/ứng dụng.

Không mở endpoint nội bộ chỉ để test từ Internet; dùng đường quản trị có kiểm soát.

## 17. Log hỗ trợ xác định ai đang phát redirect

Ở context `http` của Nginx có thể khai log chuyên cho chẩn đoán:

```nginx
log_format redirect_chain
    'time=$time_iso8601 request="$request" '
    'status=$status sent_location="$sent_http_location" '
    'scheme=$scheme https="$https" listen_port=$server_port '
    'host="$host" raw_host="$http_host" '
    'xfp="$http_x_forwarded_proto" '
    'xfh="$http_x_forwarded_host" xfport="$http_x_forwarded_port" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'upstream_location="$upstream_http_location" '
    'request_id="$request_id"';

access_log /var/log/nginx/redirect-chain.log redirect_chain;
```

| Trường | Câu hỏi giúp trả lời |
| --- | --- |
| `$scheme`, `$https`, `$server_port` | Nginx instance này thực sự nhìn thấy HTTP/TLS/cổng nào? |
| `$http_x_forwarded_proto` | Edge đã truyền scheme công khai gì, có bị ghi đè giữa các hop không? |
| `$host`, `$http_host`, `$http_x_forwarded_host` | Có Host/canonical hostname mâu thuẫn không? |
| `$status` | Nginx đang trả 200, 301/302/307/308 hay lỗi? |
| `$sent_http_location` | Nginx gửi URL chuyển hướng nào cho client ở chặng này? |
| `$upstream_addr` | Có thực sự gọi backend hay redirect ngay tại Nginx? |
| `$upstream_status` | Backend trả status gì, có nhiều attempt không? |
| `$upstream_http_location` | Backend đã tạo Location nào trước khi Nginx xử lý? |
| `$request_id` | Có thể đối chiếu những log thuộc cùng request khi được chuyển tiếp nhất quán |

Ví dụ log minh họa một origin sai:

```text
status=308 sent_location="https://app.example.test/a" scheme=http https="" listen_port=8080 host="app.example.test" xfp="https" upstream="-" upstream_location="-"
```

Ở đây `xfp=https` cho biết edge **đã nói request public dùng HTTPS**, nhưng origin vẫn trả 308 dù không có upstream. Một rule `return` tại origin đáng nghi hơn backend.

Ví dụ khác:

```text
status=302 sent_location="http://app.example.test/login" scheme=http listen_port=8080 host="app.example.test" xfp="https" upstream="10.0.0.30:9000" upstream_status="302" upstream_location="http://app.example.test/login"
```

Lần này backend phát Location HTTP, Nginx chuyển nguyên; cần kiểm tra public URL/trusted proxy ở ứng dụng. Đây là **lỗi redirect từ upstream**, không phải chính sách `return` HTTP→HTTPS của origin.

### 17.1. Cần đối chiếu log ở cả edge lẫn origin

Một request client có thể tạo hai dòng log Nginx ở hai hop. Nếu chỉ nhìn log origin sẽ thấy `scheme=http` và dễ kết luận nhầm client dùng HTTP. Nếu chỉ nhìn log edge sẽ thấy redirect cuối nhưng không biết backend đã phát gì.

Truyền request ID có kiểm soát qua các hop, log cả origin và edge, và đặt timestamp dễ đối chiếu. Nếu request ID client tự gửi được tin vô điều kiện, người dùng có thể gây trùng/mơ hồ trace; nên dùng ID do hệ thống tạo hoặc được chuẩn hóa ở ingress.

Tránh ghi cookie, bearer token, URL chứa tham số nhạy cảm trong log ngoài nhu cầu; cần bảo vệ quyền truy cập và thời hạn lưu trữ.

## 18. Bảng nhận diện lỗi thường gặp

| Triệu chứng | Khả năng nguyên nhân | Hướng sửa/kiểm tra |
| --- | --- | --- |
| Browser nhận 308 về chính URL HTTPS hiện tại liên tục | Origin nhìn `$scheme=http` sau TLS offload rồi ép HTTPS | Đặt redirect ở edge; origin không ép lại |
| CDN HTTPS client nhưng HTTP origin tạo loop | Chế độ CDN→origin HTTP, origin redirect mọi HTTP | Dùng TLS origin phù hợp hoặc redirect tại CDN edge, thống nhất policy |
| Backend luôn thấy XFP=http dù browser dùng HTTPS | Proxy trung gian ghi đè XFP bằng `$scheme` HTTP | Truyền nguồn XFP đáng tin từ edge, bảo vệ các hop |
| Redirect HTTP→HTTPS đúng nhưng backend lại đưa về HTTP | Base URL ứng dụng là HTTP hoặc không tin proxy scheme | Cấu hình public base URL HTTPS/trusted proxy |
| URL thay đổi qua lại giữa www và non-www | Canonical hostname ở các tầng mâu thuẫn | Chọn một hostname canonical trên toàn hệ thống |
| Location chứa `:8080` | Dùng `$server_port` nội bộ | Chỉ định port công khai đúng, không nối port nội bộ |
| Redirect mất `/portal/` | Proxy trước đã rewrite prefix; origin dùng URI sau rewrite | Redirect tại edge trước rewrite hoặc đồng bộ public base path |
| Location trỏ tới domain lạ | Ghép Host/XFH từ client không kiểm soát | Dùng canonical URL/allowlist, ghi đè header ở ingress |
| Thêm `proxy_redirect` nhưng vòng lặp `return` vẫn còn | `proxy_redirect` không sửa response do Nginx tự phát | Sửa directive `return` ở đúng hop |
| Backend trả 302 Location nội bộ | App không biết public URL, không có rule rewrite phù hợp | Sửa app hoặc `proxy_redirect` tường minh |
| HTTP-01 certificate renewal thất bại | Redirect chặn challenge hoặc sai webroot | Tách route challenge đúng và test CA/client |
| HTTPS ở alias hostname báo certificate error trước redirect | Certificate không bao phủ hostname đầu vào | Cấp cert phù hợp cho tên alias và canonical |
| Browser vẫn redirect sau khi sửa config | 301/308 hoặc HSTS/CDN cache đã được lưu | Thử client mới/curl, kiểm tra cache và HSTS |
| curl với `-H Host` thấy cert sai | HTTP Host đã đổi nhưng SNI vẫn khác | Dùng hostname URL + `--resolve` |
| Có HSTS nhưng vẫn loop | HSTS không sửa redirect origin/backend | Chẩn đoán 3xx ở từng tầng |
| HTTPS public nhưng chặng origin vẫn HTTP | TLS offload ở edge; chưa có TLS nội bộ | Đánh giá bảo vệ mạng/TLS origin riêng; header XFP không mã hóa kết nối |
| API POST bị chuyển method sau redirect | Dùng 301/302 với hành vi client khác nhau | Đánh giá 307/308 và rủi ro replay body |
| Cấu hình thêm `add_header` làm HSTS biến mất ở một route | Quy tắc kế thừa `add_header` | Đọc config hiệu lực và đo header trên từng route |
| HTTP đã được nâng nhưng HTTPS 443 timeout | DNS/firewall/listener/certificate hoặc load balancer | Kiểm tra TLS handshake, port, SNI và đường mạng |
| Gọi origin trực tiếp với XFP=https thay được policy | Origin có thể bị bypass và tin header giả | Bảo vệ ingress, xác thực trusted proxy/host |

## 19. Câu hỏi vận dụng có lời giải

**Câu 1.** Browser gọi `https://app.example.test/home`, edge TLS forward HTTP tới Nginx :8080. Nginx :8080 chạy `if ($scheme = http) { return 308 https://app.example.test$request_uri; }`. Điều gì xảy ra?

**Đáp án:** Nginx origin luôn thấy `$scheme=http` và trả 308 tới chính URL client đã mở. Browser lặp lại; cần đặt redirect ở edge hoặc dùng nguồn public scheme đáng tin khi không thể redirect tại edge.

**Câu 2.** Edge nhận HTTP :80 và HTTPS :443, chỉ muốn redirect HTTP. Cấu hình ngắn gọn nhất?

**Đáp án:** Trong virtual host `listen 80;`, dùng `return 308 https://app.example.test$request_uri;` với hostname canonical; virtual host HTTPS xử lý bình thường.

**Câu 3.** Nginx origin nghe port 8080, client dùng HTTPS :443. Vì sao không dùng `:$server_port` trong Location?

**Đáp án:** `$server_port` là cổng nội bộ Nginx đang phục vụ (8080), không phải cổng HTTPS công khai. URL đích phải chứa port public phù hợp, thường bỏ port với HTTPS 443.

**Câu 4.** Proxy trung gian nhận HTTP từ TLS edge và dùng `proxy_set_header X-Forwarded-Proto $scheme;`. Backend sẽ thấy gì?

**Đáp án:** Thường thấy `http` dù client đã dùng HTTPS public. Có thể khiến backend redirect về cùng HTTPS URL liên tục; cần chuyển tiếp scheme public đã được edge chuẩn hóa hoặc dùng giá trị cố định theo topology.

**Câu 5.** Client gửi `X-Forwarded-Proto: https` vào một listener HTTP origin trực tiếp. Đủ để chứng minh đã dùng HTTPS không?

**Đáp án:** Không. Đây chỉ là HTTP header có thể bị client giả mạo. Cần trusted ingress/edge và bảo vệ origin khỏi bypass.

**Câu 6.** Browser luân phiên giữa `http://app.example.test/a` và `https://app.example.test/a`. Những nơi nào cần kiểm tra?

**Đáp án:** CDN/edge HTTP→HTTPS rule và backend canonical URL/HTTPS middleware; có thể backend cấu hình public URL là HTTP khiến browser bị đưa ngược về HTTP.

**Câu 7.** Trình duyệt nhận 301 rồi vẫn áp 301 sau khi bạn sửa Nginx sang 302. Giải thích?

**Đáp án:** Browser/CDN có thể đã cache redirect vĩnh viễn. Dùng curl/client mới để đối chiếu response server; kiểm tra cache và HSTS (nếu có), không chỉ reload Nginx.

**Câu 8.** Client đã dùng HTTPS, origin trả `Location: /login`. Relative Location này có làm browser chuyển về HTTP nội bộ không?

**Đáp án:** Không. Browser giải `/login` theo origin của URL công khai hiện tại, ví dụ `https://app.example.test/login`. Nhưng relative Location không nâng cấp request bắt đầu từ HTTP.

**Câu 9.** Bạn muốn giữ POST và body khi chuyển HTTP sang HTTPS vĩnh viễn. 301 hay 308 thể hiện ngữ nghĩa rõ hơn?

**Đáp án:** 308 giữ method/body theo ngữ nghĩa redirect; vẫn cần xem bảo mật dữ liệu và khả năng client xử lý chuyển hướng. 301 có lịch sử client chuyển POST sang GET.

**Câu 10.** Nginx trả `301 Location: https://attacker.example/login` khi client tự đặt `Host: attacker.example`. Lỗi gì?

**Đáp án:** Open redirect/Host header poisoning do dựng Location từ host chưa kiểm soát. Dùng hostname canonical/allowlist và từ chối hostname không hợp lệ.

**Câu 11.** HSTS `max-age=31536000; includeSubDomains` có nên bật ngay nếu vài subdomain chưa hỗ trợ HTTPS không?

**Đáp án:** Không. Chính sách ảnh hưởng toàn bộ subdomain và được browser cache dài. Nên thử thời hạn ngắn, kiểm kê mọi subdomain, chuẩn bị TLS và kế hoạch rollback trước khi mở rộng.

**Câu 12.** `proxy_redirect` có sửa được vòng lặp do `return 308` ở Nginx origin không?

**Đáp án:** Không. `proxy_redirect` sửa một số Location/Refresh của HTTP upstream; `return` do Nginx tự tạo phải được sửa ngay tại Nginx phát response.

**Câu 13.** HTTPS trên `https://www.example.test` lỗi certificate, nhưng mục tiêu redirect là `https://example.test` có cert đúng. Browser có theo 301 được không?

**Đáp án:** Không nên trông đợi. TLS/certificate của hostname **đầu vào** phải hợp lệ trước khi browser có thể nhận HTTP redirect. Cấp chứng chỉ phù hợp cho alias.

**Câu 14.** Một request `http://app.example.test/.well-known/acme-challenge/token` bị redirect sang HTTPS và certificate renewal thất bại. Hướng xử lý?

**Đáp án:** Kiểm tra cách certificate manager/CA thực hiện HTTP-01, tách route challenge đúng webroot hoặc dùng cơ chế xác minh thích hợp; không đặt `return` ở server level nếu muốn location exception luôn được xét.

**Câu 15.** Backend trả `302 Location: http://backend.internal:9000/login` sau khi client đã đi qua HTTPS edge. Có thể sửa ở đâu?

**Đáp án:** Tốt nhất cấu hình backend public base URL/trusted proxy chính xác. Nếu là ứng dụng legacy, dùng `proxy_redirect` explicit cho response header trong location proxy phù hợp.

## 20. Checklist trước khi bật redirect HTTP→HTTPS trên production

1. **Vẽ từng hop:** browser → CDN → load balancer → edge Nginx → origin → backend; xác định giao thức thực trên mỗi chặng.
2. **Chọn một chủ sở hữu redirect:** ưu tiên entry point trực tiếp thấy HTTP/HTTPS public; không để nhiều tầng áp chính sách mâu thuẫn.
3. **Xác định canonical origin:** scheme HTTPS, hostname hợp lệ, public port, path prefix và query cần bảo toàn.
4. **Phân tách port 80/443:** HTTP port 80 phát 301/308; HTTPS listener xử lý bình thường, không redirect về chính URL.
5. **Không dùng `$scheme` origin để suy public scheme** khi TLS đã kết thúc ở proxy trước.
6. **Chuẩn hóa forwarded headers:** edge ghi đè XFP/XFH/Host/Port; các hop sau chỉ tin nguồn đã kiểm soát và không có đường bypass.
7. **Đồng bộ backend:** public base URL, trusted proxy/host, login callback, secure cookies và redirect logic.
8. **Chọn status có chủ đích:** thử 302/307 khi đang kiểm tra; chuyển 301/308 khi đã chắc chắn, xét POST/body và cache.
9. **Xác minh certificate/SNI:** cả canonical host lẫn alias HTTPS đầu vào đều cần TLS hợp lệ.
10. **Kiểm tra HSTS:** thử max-age ngắn; chỉ bật includeSubDomains/preload khi đã đáp ứng yêu cầu toàn domain.
11. **Kiểm tra cấp/gia hạn chứng chỉ:** ACME HTTP-01, location ngoại lệ hoặc DNS-01 theo công cụ vận hành.
12. **Thử từng loại URL:** HTTP→HTTPS, HTTPS không lặp, www/non-www, URI có query, path prefix, URL đăng nhập và upstream redirects.
13. **Dùng curl đúng cách:** `-D -`/`-v` cho từng Location, `-L --max-redirs` cho chain vô hại, `--resolve` để giữ SNI đúng trong lab.
14. **Log đúng hop:** `$scheme`, XFP, Host, `$sent_http_location`, `$upstream_http_location`, request ID và port.
15. **Bảo vệ origin và các kết nối nội bộ:** ingress firewall/network policy hoặc mTLS khi phù hợp, không để client gửi header giả vào origin.
16. **Kiểm tra rollback:** redirect vĩnh viễn, HSTS và CDN/browser cache có thể còn tác dụng sau khi đổi config; có kế hoạch quan sát và khắc phục.

**Kết luận:** chuyển HTTP sang HTTPS là quyết định thuộc về **giao thức mà client thực sự đã sử dụng ở ranh giới public**, không phải chỉ là câu hỏi Nginx origin nhận HTTP hay HTTPS. Khi có nhiều proxy, hãy thực hiện redirect ở edge biết scheme công khai, truyền forwarded headers qua các hop tin cậy, không dựng URL từ hostname do client tự khai và kiểm tra toàn bộ chuỗi `Location`. Cách tiếp cận này vừa tránh vòng lặp, vừa duy trì URL/certificate chính xác và giúp ứng dụng hoạt động an toàn khi TLS termination xảy ra trước backend.

## Tài liệu tham khảo

- [Nginx — ngx_http_rewrite_module: return](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#return)
- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [Nginx — ngx_http_core_module: variables, absolute_redirect](https://nginx.org/en/docs/http/ngx_http_core_module.html#absolute_redirect)
- [Nginx — ngx_http_proxy_module: proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)
- [Nginx — ngx_http_proxy_module: proxy_redirect](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_redirect)
- [Nginx — ngx_http_headers_module: add_header](https://nginx.org/en/docs/http/ngx_http_headers_module.html#add_header)
- [Nginx — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html)
- [RFC 9110 — HTTP Semantics: redirection và method](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797)
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239)
- [RFC 8555 — Automatic Certificate Management Environment (ACME)](https://www.rfc-editor.org/rfc/rfc8555)
