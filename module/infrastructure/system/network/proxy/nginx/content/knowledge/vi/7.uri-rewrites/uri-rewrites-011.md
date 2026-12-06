# Xây dựng URL chuyển hướng đúng khi Nginx đứng sau proxy khác

Một ứng dụng có thể xuất hiện trước người dùng ở địa chỉ `https://app.example.test` nhưng Nginx ở phía sau lại chỉ nhận request qua `http://10.20.0.15:8080`. Nếu cấu hình redirect dựa vào `$scheme`, `$server_port` hoặc hostname nội bộ, người dùng có thể bị chuyển sang URL `http://app.example.test:8080/login`, đi vào vòng lặp HTTPS, hoặc nhìn thấy tên máy không thể truy cập từ Internet.

Bài này thuộc chương **URI và rewrite** của module **`NETWORK_PROXY_NGINX`**. Module hướng tới thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Chủ đề tập trung vào việc tạo **HTTP redirect có URL bên ngoài chính xác** khi tồn tại một hoặc nhiều proxy phía trước Nginx.

Sau bài học, bạn có thể:

- Phân biệt **URL công khai mà trình duyệt thấy** với **địa chỉ và giao thức của từng chặng nội bộ**.
- Giải thích ý nghĩa và giới hạn của `$scheme`, `$host`, `$http_host`, `$server_port`, `$http_x_forwarded_proto`, `$http_x_forwarded_host` và `$http_x_forwarded_port`.
- Chọn cách phát redirect phù hợp: **URL tuyệt đối cố định**, **đường dẫn tương đối**, hay **URL được dựng từ allowlist**.
- Phân biệt redirect do Nginx tạo bằng `return`/`rewrite` với redirect do backend trả qua header `Location`, và dùng `proxy_redirect` khi cần.
- Ngăn lỗi vòng lặp HTTPS, lộ hostname nội bộ, mất path prefix và open redirect do header bị giả mạo.
- Xây dựng phép thử cho các status 301, 302, 307, 308 bằng `curl` và log ở cả edge, Nginx và backend.

## 1. Tại sao Nginx lại thấy URL khác trình duyệt?

Xét kiến trúc điển hình:

```mermaid
flowchart LR
    C["Trình duyệt<br/>https://app.example.test/account"] -->|"HTTPS :443"| E["CDN / load balancer / edge proxy<br/>kết thúc TLS"]
    E -->|"HTTP :8080<br/>Host + X-Forwarded-*"| N["Nginx nội bộ<br/>reverse proxy / rewrite"]
    N -->|"HTTP :9000"| B["Backend ứng dụng"]
    N -. "HTTP 3xx + Location" .-> E
    E -. "Chuyển phản hồi cho client" .-> C
```

Một request đi từ trình duyệt qua nhiều chặng. Mỗi chặng có thể có thông tin giao thức và cổng khác nhau:

| Thuộc tính | Trình duyệt → edge | Edge → Nginx nội bộ | Nginx → backend |
| --- | --- | --- | --- |
| Giao thức ví dụ | HTTPS | HTTP | HTTP |
| Địa chỉ đích ví dụ | `app.example.test:443` | `10.20.0.15:8080` | `10.20.0.30:9000` |
| TLS được xử lý ở đâu? | Edge | Không có TLS ở chặng này | Không có TLS ở chặng này |
| URL mà người dùng cần thấy | `https://app.example.test/...` | Không phải địa chỉ công khai | Không phải địa chỉ công khai |
| Nguồn dữ liệu về chặng trước | URL client và TLS | `Host`, các header chuyển tiếp do edge đặt | Các header Nginx gửi tới backend |

Khi Nginx nội bộ thực sự nhận HTTP ở cổng 8080:

- `$scheme` thường là `http`, vì đây là giao thức **trực tiếp của request vào Nginx**, dù bên ngoài đang là HTTPS.
- `$server_port` thường là `8080` hoặc cổng mà socket Nginx tiếp nhận, không nhất thiết là cổng public.
- `$host` có thể vẫn là `app.example.test` nếu edge đã chuyển tiếp Host phù hợp, nhưng giá trị này không tự nói lên **scheme** hoặc **port công khai**.
- `$http_x_forwarded_proto` chỉ là giá trị của header `X-Forwarded-Proto` mà Nginx nhận; bản thân nó **không được Nginx xác thực như một bằng chứng về TLS của người dùng**.

Vì vậy, đoạn cấu hình sau rất dễ sai nếu đặt ở Nginx phía sau TLS terminator:

```nginx
# Ví dụ SAI khi Nginx nội bộ chỉ nhận HTTP.
location = /legacy {
    return 301 $scheme://$host:$server_port/new;
}
```

Nó có thể trả:

```http
HTTP/1.1 301 Moved Permanently
Location: http://app.example.test:8080/new
```

Đây là URL có thể không truy cập được từ Internet, đồng thời làm rò rỉ cổng nội bộ. Giải pháp bắt đầu từ việc xác định **nguồn sự thật của origin công khai**.

## 2. Phân biệt ba thành phần của URL chuyển hướng

URL tuyệt đối thường có dạng:

```text
scheme://host[:port]/path?query
   │      │      │       │      └─ Tham số truy vấn
   │      │      │       └──────── Đường dẫn người dùng muốn đến
   │      │      └──────────────── Port công khai nếu không dùng cổng mặc định
   │      └─────────────────────── Host công khai đã được xác nhận
   └────────────────────────────── Giao thức công khai, thường là https
```

Để tạo URL đúng, bạn cần quyết định cả **origin** (`scheme://host[:port]`) lẫn **path/query**. Thay đổi một thành phần không tự sửa những thành phần còn lại.

Ví dụ một ứng dụng đang dùng:

```text
Origin công khai: https://app.example.test
URL ban đầu:     https://app.example.test/old?next=/dashboard
URL đích:        https://app.example.test/new?next=/dashboard
Chặng nội bộ:    http://10.20.0.15:8080
```

Những lỗi phổ biến:

- **Sai scheme:** redirect về `http://` do lấy `$scheme` ở Nginx nội bộ.
- **Sai host:** redirect về `backend.internal` hoặc tên trong `proxy_pass`.
- **Sai port:** thêm `:8080` do lấy `$server_port` từ kết nối nội bộ.
- **Sai path:** mất hoặc nhân đôi tiền tố `/portal/` sau khi một proxy rewrite URI.
- **Sai query:** làm rơi tham số quan trọng hoặc vô tình chuyển tiếp query không nên giữ.
- **Sai độ tin cậy:** dùng header do client có thể tự khai báo để dựng hostname đích.

## 3. Những biến Nginx thường gây nhầm lẫn

| Biến / header | Nó phản ánh điều gì? | Có tự đủ tin cậy để dựng URL public? |
| --- | --- | --- |
| `$scheme` | `http` hoặc `https` của **chặng kết nối trực tiếp đến Nginx** | Không, nếu TLS đã kết thúc ở proxy phía trước |
| `$host` | Host hiệu lực theo cách Nginx xác định từ request line, Host và tên server phù hợp | Chỉ khi hostname đã được giới hạn/kiểm soát; không mang đủ scheme/port |
| `$http_host` | Giá trị header `Host` mà Nginx nhận, có thể gồm cổng | Không nên đưa thẳng vào redirect nếu chưa kiểm soát |
| `$server_name` | Tên server cấu hình tương ứng với request | Không bảo đảm là domain public chính xác cho mọi alias |
| `$server_port` | Cổng Nginx đang phục vụ chặng hiện tại | Không, khi Nginx nghe 8080 nhưng người dùng vào 443 |
| `$request_uri` | URI gốc client gửi tới Nginx, gồm query string | Hữu ích để giữ path/query **ở chặng Nginx thấy**; có thể đã bị proxy trước thay URI |
| `$uri` | URI hiện tại đã chuẩn hóa, có thể thay sau rewrite/internal redirect | Không giữ nguyên query và có thể khác URI ban đầu |
| `$args` | Chuỗi query hiện tại, không có dấu `?` | Cần dùng `$is_args` nếu tự ghép query tùy trường hợp |
| `$http_x_forwarded_proto` | Header `X-Forwarded-Proto` Nginx nhận được | Chỉ đáng tin theo chính sách ingress và mạng |
| `$http_x_forwarded_host` | Header `X-Forwarded-Host` Nginx nhận được | Có thể bị giả mạo nếu proxy đầu vào không đặt lại/kiểm tra |
| `$http_x_forwarded_port` | Header `X-Forwarded-Port` Nginx nhận được | Phụ thuộc proxy đứng trước; không phải biến cổng tự xác minh |
| `$ssl_server_name` | Tên SNI của **TLS handshake trực tiếp đến Nginx**, nếu có | Có thể rỗng khi TLS chấm dứt trước Nginx |

Các giá trị `$http_x_forwarded_*` là **biến đọc trực tiếp từ HTTP header**. Nginx không tự chuyển `$scheme` thành `https` chỉ vì request có `X-Forwarded-Proto: https`.

Có thể gặp header `Forwarded` chuẩn hóa theo RFC 7239, ví dụ `Forwarded: for=...;proto=https;host=app.example.test`. Đây cũng là dữ liệu HTTP header: Nginx không mặc nhiên dùng nó để sửa `$scheme` hay `$host`. Cần xác định proxy nào tạo header, chuẩn giá trị và cách ứng dụng/đường xử lý tiêu thụ chúng.

## 4. Chọn chiến lược redirect trước khi viết rewrite

Khi bạn quản lý origin public, có ba cách thường dùng.

| Chiến lược | Ví dụ `Location` | Phù hợp khi nào? | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| **URL tuyệt đối cố định** | `https://app.example.test/login` | Một hostname public cố định, redirect xuyên domain hoặc canonical URL | Phải thay đúng domain môi trường; không nối host lấy tùy ý từ client |
| **Relative Location** | `/login` | Redirect **cùng origin** không muốn lệ thuộc TLS/port nội bộ | Phải thật sự trả Location tương đối; path prefix public phải đúng |
| **Origin từ allowlist** | `https://docs.example.test/login` hoặc `https://app.example.test/login` | Một server hợp lệ phục vụ nhiều hostname public được cấp phép | Cần mapping hostname đáng tin và không cho host lạ đi vào URL đích |

Khi chỉ có **một hostname public**, URL tuyệt đối cố định thường dễ chẩn đoán nhất. Nếu redirect chỉ đổi path và không đổi origin, **relative Location** tránh cần tính lại scheme/host/port. Khi nhiều tên miền hợp lệ dùng chung Nginx, có thể dùng `map` whitelist hostname.

Đừng chọn chiến lược chỉ dựa trên việc một biến Nginx trông có sẵn. Hãy bắt đầu từ **URL đích mà browser phải nhận** và ranh giới tin cậy của hệ thống.

## 5. Cách 1: trả URL tuyệt đối cố định

Giả sử TLS kết thúc tại edge, còn Nginx ở phía sau chỉ nghe HTTP. Nếu bạn biết chắc tên public là `app.example.test`:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location = /old-login {
        return 308 https://app.example.test/login;
    }

    location = /old-documentation {
        return 302 https://docs.example.test/;
    }
}
```

`return` với mã 3xx và URL đầy đủ sẽ trả phản hồi có `Location` theo URL bạn đã khai báo. Không cần tin `X-Forwarded-Proto`, `X-Forwarded-Host` hoặc `$server_port` để tạo origin.

Với chuyển hướng **toàn bộ path và query hiện tại** về cùng domain HTTPS từ một cổng HTTP public, có thể dùng:

```nginx
# Chỉ đặt tại HTTP edge lắng nghe cổng public 80;
# không áp dụng bừa trên Nginx nội bộ luôn nhận HTTP.
server {
    listen 80;
    server_name app.example.test;
    return 308 https://app.example.test$request_uri;
}
```

`$request_uri` giữ path và query mà **edge Nginx này nhận**. Ví dụ `/products?page=2` được ghép thành `https://app.example.test/products?page=2`. Dạng này phù hợp để chuyển HTTP công khai sang HTTPS, nhưng chỉ khi request đã đi vào **HTTP listener public**. Nếu một proxy trước Nginx đã kết thúc HTTPS rồi gửi tất cả yêu cầu bằng HTTP vào listener nội bộ, đặt redirect vô điều kiện ở đó có thể tạo **vòng lặp 308**.

### 5.1. Chọn mã redirect theo HTTP method và khả năng cache

| Trạng thái | Hành vi thường mong muốn | Điểm lưu ý |
| --- | --- | --- |
| `301 Moved Permanently` | URL đã chuyển lâu dài | Client có thể cache mạnh; lịch sử client có thể thay POST thành GET |
| `302 Found` | Chuyển hướng tạm thời | Một số client có thể chuyển POST thành GET |
| `307 Temporary Redirect` | Chuyển hướng tạm thời, **giữ method và body** | Cần cân nhắc chuyển tiếp body/authorization tới đích |
| `308 Permanent Redirect` | Chuyển hướng lâu dài, **giữ method và body** | Cũng có thể được cache; nên thử 302/307 trước khi khóa URL vĩnh viễn |

Nếu một endpoint đang nhận `POST`, `PUT` hoặc upload, chọn 301/302 hay 307/308 có thể ảnh hưởng trực tiếp đến request tiếp theo. Tránh phát redirect tới host khác khi request chứa thông tin bí mật hoặc header authorization mà chưa xem xét chính sách bảo mật và hành vi client.

### 5.2. Đổi path có và không giữ query

```nginx
# Đến đúng path mới, bỏ query cũ nếu không có phần query trong URL đích.
location = /old-login {
    return 302 https://app.example.test/login;
}

# Tạo URL mới với query đang có:
location = /legacy-search {
    return 302 https://app.example.test/search$is_args$args;
}
```

`$is_args` là `?` khi query hiện tại không rỗng và là chuỗi rỗng khi không có query; `$args` là phần query không có `?`. Ghép hai biến giúp không tạo dấu `?` thừa. Nếu muốn giữ **nguyên path lẫn query**, dùng `$request_uri` khi phù hợp.

Đừng tự động giữ mọi query: các tham số như token, redirect target, tracking và dữ liệu nhạy cảm có thể không phù hợp với URL mới. Khi URI đã bị edge rewrite, `$request_uri` ở Nginx nội bộ cũng chỉ là URI nó đã nhận ở chặng đó.

## 6. Cách 2: phát Location tương đối cho chuyển hướng cùng origin

Một chuyển hướng như `Location: /login` không ghi scheme, host hoặc port. Trình duyệt giải quyết nó theo origin của **URL public hiện tại**, ví dụ:

```text
URL client:       https://app.example.test/account
Location nhận:    /login
URL client mở:    https://app.example.test/login
```

Điều này rất phù hợp khi Nginx nằm sau TLS terminator và chỉ cần đổi đường dẫn trong **cùng origin**.

Nginx có directive `absolute_redirect` (trong HTTP core module). Mặc định, Nginx thường phát absolute redirect cho các redirect do Nginx tạo. Trên phiên bản hỗ trợ, đặt `absolute_redirect off;` để Nginx phát URL tương đối trong các tình huống thích hợp:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    absolute_redirect off;

    location = /signin-old {
        return 302 /signin;
    }

    location = /profile-old {
        return 307 /profile;
    }
}
```

Khi client từ `https://app.example.test/signin-old` nhận `Location: /signin`, trình duyệt không bị kéo về HTTP/cổng 8080 dù Nginx nội bộ chỉ nhận HTTP.

### 6.1. Giới hạn của relative redirect

- `/signin` là **đường dẫn tuyệt đối theo origin**; nó luôn bắt đầu từ root của domain public. Nếu ứng dụng được mount dưới `/portal/`, redirect đúng có thể phải là `/portal/signin`.
- Redirect **sang domain khác** cần URL tuyệt đối hoặc cách diễn đạt đích thích hợp; relative path không giúp chọn một hostname mới.
- `absolute_redirect off` chỉ điều chỉnh **redirect do Nginx tự tạo**; nó **không tự sửa** header `Location: http://backend.internal/...` do ứng dụng upstream trả về.
- Nếu Nginx còn tạo redirect tự động (ví dụ một số location có dấu `/` cuối), cần kiểm tra phản hồi thực tế sau khi thay đổi `absolute_redirect`.
- Mẫu này không sửa URL tuyệt đối xuất hiện bên trong HTML, JavaScript hay nội dung JSON do backend phát.

### 6.2. Vì sao chỉ đổi `server_name_in_redirect` hoặc `port_in_redirect` chưa đủ?

Nginx có các directive:

```nginx
server_name_in_redirect off;
port_in_redirect off;
```

Chúng điều khiển **cách Nginx xây dựng một số URL tuyệt đối do Nginx tự tạo**. `server_name_in_redirect` liên quan đến việc lấy tên từ `server_name` hay Host; `port_in_redirect` liên quan đến việc có thêm cổng hay không.

Chúng **không** tự biến `http` nội bộ thành `https` công khai. `port_in_redirect off` cũng **không gỡ** `:8080` nếu bạn đã **tự nối** `:$server_port` trong một biểu thức `return`. Nếu muốn tránh toàn bộ vấn đề scheme/host/port cho chuyển hướng cùng origin, hãy kiểm tra cách phát **relative Location**.

## 7. Cách 3: sử dụng allowlist khi có nhiều hostname công khai

Một reverse proxy có thể phục vụ `app.example.test` và `docs.example.test` trên cùng Nginx, nhưng vẫn cần tránh chuyển hướng đến hostname do người gọi tự khai.

Có thể tạo bảng ánh xạ `$host` → origin public **đã cho phép** tại context `http`:

```nginx
http {
    map $host $public_origin {
        default "";
        app.example.test  https://app.example.test;
        docs.example.test https://docs.example.test;
    }

    server {
        listen 8080;
        server_name app.example.test docs.example.test;

        # Ngăn hostname không thuộc allowlist sinh URL sai.
        # if chỉ dùng return tại server context như ví dụ này.
        if ($public_origin = "") {
            return 421;
        }

        location = /old {
            return 302 $public_origin/new;
        }
    }
}
```

Với hostname thuộc allowlist, redirect được dựng từ origin đã biết. Với tên lạ, `$public_origin` rỗng và server từ chối. Cách thiết kế này **hạn chế open redirect tới domain tùy ý**; không có nghĩa nó thay thế TLS, DNS, kiểm tra Host tại edge hoặc authentication.

Nếu ứng dụng chỉ có một domain công khai, đừng tạo mapping phức tạp khi một URL cố định đã đủ. Nếu ứng dụng thực sự có nhiều domain, thống nhất đâu là **canonical origin**: mọi alias chuyển sang một domain chính, hay giữ nguyên host trong một tập được phép.

### 7.1. Vì sao không dùng thẳng `$http_x_forwarded_host`?

Cấu hình sau nguy hiểm khi header có thể đến từ client:

```nginx
# Không sử dụng với header chưa được tin cậy.
location = /signin-old {
    return 302 https://$http_x_forwarded_host/signin;
}
```

Kẻ gửi request có thể đặt `X-Forwarded-Host: attacker.example`. Nếu proxy phía trước không xóa/ghi đè trường này, ứng dụng có thể trả:

```http
HTTP/1.1 302 Found
Location: https://attacker.example/signin
```

Đó là một dạng **open redirect**. Trường Host thông thường cũng phải được giới hạn; `$host` không trở thành an toàn chỉ vì Nginx cung cấp biến có tên ngắn. Cách an toàn phổ biến là sử dụng **origin cố định hoặc mapping hostname vào allowlist**, không đưa chuỗi hostname bất kỳ nhận từ Internet vào `Location`.

## 8. X-Forwarded-* cần được xử lý theo ranh giới tin cậy

Khi một proxy đáng tin cậy đứng ngay trước Nginx, các header chuyển tiếp có thể cung cấp thông tin về URL bên ngoài:

```text
Host: app.example.test
X-Forwarded-Proto: https
X-Forwarded-Host: app.example.test
X-Forwarded-Port: 443
X-Forwarded-For: 198.51.100.25
```

Các trường trên **không phải kết quả đo trực tiếp của Nginx nội bộ**. Chúng đáng tin ở mức tương ứng với chính sách của **proxy tạo/ghi đè** chúng và việc client có thể gửi request bỏ qua proxy đó hay không.

### 8.1. Edge phải chủ động chuẩn hóa header

Ví dụ ở **edge Nginx** thực sự tiếp nhận HTTPS và chuyển tiếp về origin nội bộ:

```nginx
# Ví dụ edge: TLS kết thúc tại Nginx này.
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;

    location / {
        proxy_pass http://10.20.0.15:8080;
        proxy_http_version 1.1;

        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Request-ID $request_id;
    }
}
```

Vì edge này **biết chắc** request đang ở HTTPS :443, nó ghi đè `X-Forwarded-Proto`/`Host`/`Port` bằng giá trị do chính nó xác định. Một client gửi sẵn `X-Forwarded-Proto: http` không được phép làm thay đổi thông tin scheme mà edge chuyển xuống Nginx nội bộ.

Các địa chỉ/certificate chỉ là ví dụ; trong hệ thống thật edge phải cấu hình TLS, `server_name`, firewall và proxy phù hợp. `X-Forwarded-For` dùng `$proxy_add_x_forwarded_for` có thể giữ phần chuỗi do client gửi trước đó, nên việc xác định địa chỉ client đáng tin phải tuân theo cấu hình trusted proxy/real IP riêng.

### 8.2. Nginx nội bộ không nên tự tin vào header nếu client có thể truy cập trực tiếp

Một Nginx origin nghe `0.0.0.0:8080` công khai có thể nhận request mang `X-Forwarded-Proto: https` giả mạo. Nếu dùng header đó để quyết định redirect, người gửi có thể thao túng logic hoặc tạo sai chính sách HTTPS.

Phải kết hợp:

- **Giới hạn đường vào:** cho phép kết nối Nginx origin chỉ từ edge/load balancer đáng tin qua mạng riêng, firewall hoặc listener loopback khi phù hợp.
- **Chuẩn hóa ở ingress:** proxy đầu tiên phải loại bỏ/ghi đè các header chuyển tiếp mà client có thể tự khai.
- **Kiểm tra giá trị:** nếu cần dùng `X-Forwarded-Proto`, chỉ chấp nhận những giá trị phù hợp như `http` hoặc `https` từ nguồn đã xác thực; xử lý giá trị thiếu hoặc sai rõ ràng.
- **Giới hạn hostname:** dùng canonical origin/allowlist thay vì dựng redirect từ `X-Forwarded-Host` chưa xác minh.
- **Không nhầm IP với scheme:** cấu hình `real_ip_header` hoặc `set_real_ip_from` giúp xác định IP client theo các proxy tin cậy, nhưng **không tự sửa `$scheme` thành HTTPS**.

### 8.3. Ví dụ tham khảo khi thực sự phải dùng forwarded scheme

Với **origin chỉ nhận lưu lượng từ edge đã được xác thực** và có nhiều scheme public được hỗ trợ, có thể tạo một biến scheme đã giới hạn:

```nginx
# Trong http {} của Nginx origin; chỉ có ý nghĩa khi edge
# đã ghi đè X-Forwarded-Proto và không thể bị bypass.
map $http_x_forwarded_proto $public_scheme {
    default "";
    http  http;
    https https;
}

server {
    listen 8080;
    server_name app.example.test;

    if ($public_scheme = "") {
        return 400;
    }

    location = /old {
        return 302 $public_scheme://app.example.test/new;
    }
}
```

Đây là ví dụ dành cho **một vùng mạng có ranh giới tin cậy rõ ràng**. Không sử dụng trực tiếp khi Nginx nhận header từ Internet. Nếu site bắt buộc HTTPS public, lựa chọn đơn giản và rõ hơn vẫn là `https://app.example.test/...` cố định.

Một chuỗi proxy có thể chứa nhiều giá trị forwarded được nối lại hoặc ghi đè. Đừng giả định `X-Forwarded-Proto` luôn là một token đơn, hoặc “giá trị đầu tiên” luôn đúng ở mọi hạ tầng. Hãy thống nhất giao ước tại **edge đáng tin cậy đầu tiên** và kiểm tra dữ liệu thực ở mỗi chặng.

## 9. Tình huống có hai lớp proxy: đừng ghi đè HTTPS thành HTTP

Ví dụ luồng:

```text
Client --HTTPS--> Edge Nginx --HTTP--> Nginx origin --HTTP--> Backend
                     XFP=https          XFP phải được giữ đúng
```

Tại edge:

```nginx
proxy_set_header X-Forwarded-Proto https;
proxy_set_header X-Forwarded-Host app.example.test;
proxy_set_header Host app.example.test;
```

Nếu Nginx origin ghi:

```nginx
# SAI với cấu trúc nhiều hop có TLS đã được kết thúc ở edge:
proxy_set_header X-Forwarded-Proto $scheme;
```

thì backend thường nhận `X-Forwarded-Proto: http`, bởi `$scheme` của **Nginx origin** là HTTP. Backend tin rằng client đang dùng HTTP và có thể phát redirect `https://...` lặp đi lặp lại, đặc biệt khi mọi request public HTTPS vẫn vào backend bằng HTTP.

Sau khi xác minh edge là nguồn duy nhất đáng tin của header và Nginx origin không thể bị truy cập bỏ qua edge, có thể giữ giá trị edge tạo:

```nginx
# Tại Nginx origin, trong location proxy tới backend:
proxy_set_header Host app.example.test;
proxy_set_header X-Forwarded-Host app.example.test;
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
proxy_set_header X-Forwarded-Port $http_x_forwarded_port;
```

Điều này giữ thông tin external origin xuyên qua chặng HTTP nội bộ. Với hệ thống chỉ có HTTPS public, có thể dùng giá trị cố định `https` và `443` để đơn giản hóa. Nếu hỗ trợ nhiều domain, thay giá trị host cố định bằng một phép ánh xạ allowlist phù hợp.

**Lưu ý kế thừa:** `proxy_set_header` có quy tắc kế thừa theo **nhóm**. Khi một `location` khai báo bất kỳ `proxy_set_header` nào, các khai báo cùng nhóm ở `http`/`server` có thể không còn được kế thừa. Phải đặt **đầy đủ bộ header upstream cần thiết** trong location hoặc include snippet đúng vị trí; nếu không, Host/X-Forwarded-\* có thể biến mất hoặc bị chuyển tiếp bằng giá trị gốc không đáng tin.

## 10. Phân biệt redirect do Nginx phát và redirect do backend phát

Đây là hai đường xử lý khác nhau:

```mermaid
flowchart TD
    A["Request vào Nginx nội bộ"] --> B{"Ai quyết định chuyển hướng?"}
    B -->|"return / rewrite redirect hoặc permanent"| C["Nginx tạo status 3xx + Location"]
    B -->|"proxy_pass đến ứng dụng"| D["Backend trả 3xx + Location"]
    D --> E["Nginx có thể biến đổi Location<br/>bằng proxy_redirect"]
    C --> F["Response qua edge tới client"]
    E --> F
```

### 10.1. `return` và `rewrite` tạo redirect tại Nginx

```nginx
# Trả URL tuyệt đối cố định từ Nginx:
location = /old {
    return 302 https://app.example.test/new;
}

# rewrite với cờ redirect tạo 302.
# Dùng URL absolute public để tránh lấy scheme nội bộ.
location /legacy/ {
    rewrite ^/legacy/(.*)$ https://app.example.test/docs/$1 redirect;
}
```

`rewrite ... permanent` tạo 301; `rewrite ... redirect` tạo 302 khi replacement tạo chuyển hướng ngoài phù hợp. Với replacement chứa query, quy tắc nối tham số cần được kiểm tra riêng: trong Nginx, khi replacement không quy định query mới, các tham số query gốc thường được giữ/nối trong quá trình rewrite; nếu replacement có query mới thì có thể được nối với query cũ trừ khi dùng cú pháp ngăn nối phù hợp.

Nếu chỉ định `rewrite ^ /new last;` hoặc `rewrite ... break;`, đó là **rewrite nội bộ** theo các cờ tương ứng, không đồng nghĩa client đã nhận HTTP 3xx. Muốn kiểm tra client thực sự bị chuyển hướng hay chỉ ứng dụng nội bộ được định tuyến lại, quan sát **HTTP status và `Location` thực tế**.

### 10.2. Backend cũng có thể tạo Location sai

Ứng dụng phía sau Nginx có thể phản hồi:

```http
HTTP/1.1 302 Found
Location: http://app-backend.internal:9000/login
```

Nếu phản hồi này được chuyển nguyên ra ngoài, browser có thể không truy cập được địa chỉ nội bộ. Có hai hướng xử lý:

1. **Ưu tiên cấu hình ứng dụng hiểu public origin:** thiết lập base URL/canonical URL, trusted proxy scheme/host/port và path prefix theo framework đang dùng, để backend tự phát `https://app.example.test/login` hoặc `/login` chính xác.
2. **Dùng `proxy_redirect` tại Nginx HTTP proxy** để biến đổi header `Location`/`Refresh` từ upstream theo quy tắc xác định, khi chưa thể sửa ứng dụng hoặc cần sửa một dạng redirect đã biết.

`proxy_redirect` là cơ chế riêng của **`ngx_http_proxy_module`** cho response header của upstream khi dùng `proxy_pass`. Nó không áp dụng tự động cho `return` do Nginx tạo.

### 10.3. Dùng `proxy_redirect` có chủ đích

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location / {
        proxy_pass http://app-backend.internal:9000;
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;

        # Chỉ thay các Location bắt đầu bằng URL nội bộ đã biết.
        proxy_redirect http://app-backend.internal:9000/ https://app.example.test/;
    }
}
```

Khi backend trả:

```http
Location: http://app-backend.internal:9000/login?next=/dashboard
```

Nginx có thể sửa thành:

```http
Location: https://app.example.test/login?next=/dashboard
```

Những redirect trỏ sang domain khác, vốn không khớp quy tắc `proxy_redirect` này, vẫn được giữ như upstream đã phát. Điều này tốt hơn một phép thay thế mù quáng mọi host, nhưng bạn vẫn cần kiểm tra chính sách redirect của ứng dụng.

Các lưu ý:

- `proxy_redirect` tác động các response header như `Location` và `Refresh`; nó **không sửa toàn bộ URL bên trong HTML, JavaScript, JSON hoặc response body**.
- `proxy_redirect` có hình thức `default` được suy ra từ `location` và `proxy_pass` trong những trường hợp hỗ trợ; nó **không tự hiểu** TLS terminator, public hostname hoặc path prefix phức tạp. Nếu cần origin public cố định, khai báo rule tường minh.
- `proxy_redirect default` không dùng được khi `proxy_pass` chứa biến theo giới hạn của directive; kiểm tra cấu hình thực tế và `nginx -t`.
- Header `Set-Cookie` có domain/path sai là vấn đề riêng; cân nhắc sửa ứng dụng, `proxy_cookie_domain` và `proxy_cookie_path` theo nhu cầu. Đừng mong `proxy_redirect` sửa cookie.
- Việc ứng dụng trả redirect tương đối `Location: /login` thường đã phù hợp khi public app chạy ở root của domain; không cần ép mọi Location qua `proxy_redirect` nếu không có lỗi.
- Với cache, chú ý response 301/308 hoặc 302/307 có thể bị cache theo quy tắc thích hợp; kiểm thử redirect sau khi chỉnh backend hoặc Nginx có thể bị ảnh hưởng bởi cache trung gian và browser.

## 11. Khi ứng dụng được mount dưới path prefix ngoài

Giả sử URL public:

```text
https://app.example.test/portal/login
```

nhưng edge bỏ tiền tố `/portal/` trước khi chuyển đến Nginx hoặc backend:

```text
Client request:       /portal/login
Nginx/backend nhận:   /login
Backend redirect:     Location: /signin
```

Nếu client nhận `Location: /signin`, browser đi tới **`https://app.example.test/signin`**, mất `/portal`. Ở đây **scheme và host đều đúng**, nhưng redirect vẫn sai vì path prefix không được bảo toàn.

Bảng kiểm tra:

| Lớp | Câu hỏi |
| --- | --- |
| Edge proxy | Có bỏ prefix `/portal/` khi chuyển tiếp không? Cách dùng `proxy_pass` có làm thay URI? |
| Nginx nội bộ | Dùng `$request_uri` của **chặng nào**? URI đã bị rewrite trước chưa? |
| Backend | Base path công khai được cấu hình là `/portal/` hay `/`? |
| Header forwarded | Có gửi `X-Forwarded-Prefix` hoặc header tương đương không, và ứng dụng có hỗ trợ/tin header này không? |
| Redirect | `Location` phải là `/portal/signin`, `https://app.example.test/portal/signin`, hay path khác? |

Header `X-Forwarded-Prefix` thường xuất hiện trong một số hệ sinh thái nhưng **không có cơ chế thống nhất tự động được mọi ứng dụng và mọi bản Nginx hiểu**. Không chỉ đặt header rồi mặc định backend sẽ sửa URL đúng.

Chiến lược tốt nhất là làm rõ **public base path** của ứng dụng, và quyết định đường nào chịu trách nhiệm thêm/bỏ prefix. Khi chỉ có một số redirect của backend sai, có thể cần các quy tắc `proxy_redirect` cụ thể đối với các `Location` đó. Khi backend tạo nhiều URL tuyệt đối trong nội dung trả về, cấu hình base URL tại ứng dụng thường đáng tin cậy hơn so với vá nhiều header ở proxy.

## 12. Vòng lặp HTTPS khi có TLS termination

Một lỗi rất thường gặp:

1. Client gọi `https://app.example.test/dashboard`.
2. Edge giải TLS rồi gửi HTTP đến Nginx origin.
3. Nginx origin hoặc backend thấy `$scheme = http`.
4. Nó cho rằng client cần chuyển sang HTTPS và trả `301 Location: https://app.example.test/dashboard`.
5. Browser mở lại **chính URL HTTPS ban đầu**, edge lại gửi HTTP vào trong.
6. Quá trình lặp cho tới khi browser báo quá nhiều redirect.

```mermaid
sequenceDiagram
    participant C as Client HTTPS
    participant E as Edge TLS
    participant N as Nginx nội bộ / Backend
    C->>E: GET https://app.example.test/dashboard
    E->>N: GET /dashboard qua HTTP
    N-->>E: 301 Location: https://app.example.test/dashboard
    E-->>C: 301 Location: https://app.example.test/dashboard
    C->>E: GET lại cùng URL HTTPS
    Note over C,N: Lặp nếu origin luôn xét scheme nội bộ
```

Cách sửa theo thứ tự:

- Đặt **HTTP → HTTPS redirect tại edge thực sự biết request đến bằng HTTP public**, nếu có quyền quản lý edge.
- Đừng đặt redirect HTTPS vô điều kiện tại Nginx origin **khi mọi request, kể cả HTTPS public, đều đến qua HTTP nội bộ**.
- Nếu origin/backend bắt buộc phân biệt scheme bên ngoài, dùng giá trị từ **proxy đã được xác thực, ghi đè header và giới hạn mạng**, hoặc cấu hình public origin HTTPS cố định nếu chỉ phục vụ HTTPS.
- Dùng `curl` xem từng status/Location, kiểm tra xem redirect dẫn tới **cùng URL** hay chuyển giữa hai hostname/port khác nhau.
- Kiểm tra các cơ chế redirect khác nhau: Nginx edge, Nginx origin, backend, CDN rule, HSTS và canonical domain. Một vòng lặp có thể do **hai lớp áp hai chính sách trái nhau**, không chỉ do `$scheme`.

Không sửa vòng lặp bằng cách xóa bừa mọi redirect hoặc vô hiệu TLS validation; phải xác định lớp nào phát `Location` và vì sao.

## 13. Cấu hình thực hành end-to-end: edge TLS và Nginx origin

Mô hình lab sau cho thấy trách nhiệm của từng lớp. Các snippet đặt ở **hai instance hoặc hai node có cấu hình Nginx riêng**; địa chỉ IP, certificate và backend là giá trị minh họa cần thay trước khi chạy.

### 13.1. Edge: chỉ ở đây biết TLS public

```nginx
# Trên edge Nginx.
server {
    listen 80;
    server_name app.example.test;

    # Redirect HTTP public sang HTTPS, giữ path + query.
    return 308 https://app.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;

    location / {
        proxy_pass http://10.20.0.15:8080;
        proxy_http_version 1.1;

        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Request-ID $request_id;
    }
}
```

Trong thực tế, edge cần giới hạn hostname/certificate và áp policy TLS phù hợp. Cấu hình mạng phải ngăn client truy cập origin trực tiếp nếu origin tin forwarded headers.

### 13.2. Origin: redirect không dựa vào `$scheme` nội bộ

```nginx
# Trên Nginx origin (được giới hạn chỉ nhận từ edge).
upstream app_backend {
    server 10.20.0.30:9000;
}

server {
    listen 8080;
    server_name app.example.test;

    # Redirect cùng origin: Location tương đối.
    absolute_redirect off;

    location = /old-login {
        return 302 /login;
    }

    # Trường hợp cần URL public tuyệt đối có thể đặt cố định.
    location = /old-account {
        return 308 https://app.example.test/account;
    }

    location / {
        proxy_pass http://app_backend;
        proxy_http_version 1.1;

        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Request-ID $request_id;

        # Chỉ dùng nếu backend thực sự tạo absolute redirect
        # với hostname nội bộ tương ứng.
        proxy_redirect http://10.20.0.30:9000/ https://app.example.test/;
    }
}
```

Giải thích:

- Request public `https://app.example.test/old-login` được origin xử lý qua HTTP nội bộ, nhưng response trả `Location: /login`. Browser tiếp tục ở HTTPS public.
- Request `/old-account` nhận `Location: https://app.example.test/account`; tên và scheme không lấy từ cổng nội bộ.
- Request qua `location /` đến backend được gửi Host và scheme public đã xác định. Nếu backend trả absolute `Location` trỏ đến `10.20.0.30:9000`, `proxy_redirect` tường minh có thể sửa.
- `X-Real-IP $remote_addr` tại origin phản ánh **peer trực tiếp là edge**, không tự là IP client gốc. `X-Forwarded-For` chứa chuỗi được truyền và nối thêm theo cách cấu hình. Muốn IP client đáng tin, cần chính sách real IP cho chuỗi proxy tương ứng.
- Ở ví dụ này origin nhận **duy nhất HTTPS public** từ edge. Nếu edge còn chuyển HTTP public vào origin, gán cứng `X-Forwarded-Proto https` ở origin sẽ che đi khác biệt đó. Phải thống nhất policy ingress trước.
- Backend có thể trả HTTP 3xx hợp lệ nhưng chứa host khác, `proxy_redirect` chỉ sửa URL khớp mẫu đã định nghĩa. Không nên thêm rule thay thế mọi domain tùy ý.

## 14. Đọc log để tìm lớp gây redirect sai

Nên ghi cả **thông tin request đến origin**, **header Location trả ra** và **header Location từ upstream** nếu có. Ví dụ trong context `http`:

```nginx
log_format redirect_trace
    'host="$host" raw_host="$http_host" '
    'scheme=$scheme listen_port=$server_port '
    'xfp="$http_x_forwarded_proto" xfhost="$http_x_forwarded_host" '
    'xfport="$http_x_forwarded_port" '
    'uri="$request_uri" status=$status '
    'sent_location="$sent_http_location" '
    'upstream="$upstream_addr" upstream_location="$upstream_http_location" '
    'request_time=$request_time';

access_log /var/log/nginx/redirect-trace.log redirect_trace;
```

Bảng ý nghĩa:

| Trường | Dùng để kiểm tra |
| --- | --- |
| `scheme` + `listen_port` | Nginx nhận HTTP/HTTPS và port nào **ở chặng nội bộ** |
| `xfp` + `xfhost` + `xfport` | Edge đã truyền thông tin public thế nào, có bị ghi đè/làm rỗng không |
| `uri` | URI origin thực sự nhận, gồm query |
| `status` | Nginx gửi 301/302/307/308 hay status khác |
| `sent_location` | URL đích **client thực sự thấy** ở chặng Nginx |
| `upstream_location` | URL mà backend đã trả (nếu có); giúp phát hiện `proxy_redirect` đã sửa |
| `upstream` | Có backend được gọi không; redirect do Nginx tự tạo thường không có upstream |

Ví dụ log minh họa:

```text
host="app.example.test" raw_host="app.example.test" scheme=http listen_port=8080 xfp="https" xfhost="app.example.test" xfport="443" uri="/old-login" status=302 sent_location="/login" upstream="-" upstream_location="-" request_time=0.001
host="app.example.test" raw_host="app.example.test" scheme=http listen_port=8080 xfp="https" xfhost="app.example.test" xfport="443" uri="/login" status=302 sent_location="https://app.example.test/login" upstream="10.20.0.30:9000" upstream_location="http://10.20.0.30:9000/login" request_time=0.013
```

Dòng một là Nginx tự chuyển hướng tương đối. Dòng hai cho thấy backend phát redirect về địa chỉ nội bộ nhưng Nginx có thể đã biến đổi sang URL public. Một dòng log không đủ để biết có vòng lặp hay không: cần nối **chuỗi request/response** từ client.

Các giá trị `Host`, `X-Forwarded-*` và URL có thể chứa dữ liệu do client đưa vào. Không log cookie, token hay query nhạy cảm ngoài nhu cầu cần thiết; giới hạn quyền đọc log và thời gian lưu giữ phù hợp.

## 15. Kiểm thử redirect đúng theo chặng

### 15.1. Kiểm tra cú pháp và file cấu hình hiệu lực

```bash
nginx -v
sudo nginx -t
sudo nginx -T
```

`nginx -T` giúp tìm tất cả `return`, `rewrite`, `absolute_redirect`, `server_name_in_redirect`, `port_in_redirect` và `proxy_redirect` trong các file được include. Nếu có nhiều Nginx instance, xác nhận đúng binary và file cấu hình đang phục vụ.

### 15.2. Kiểm tra redirect ở origin bằng Host và forwarded header của lab

Nếu origin thử nghiệm lắng nghe trên loopback `127.0.0.1:8080`:

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  -H 'X-Forwarded-Proto: https' \
  -H 'X-Forwarded-Host: app.example.test' \
  http://127.0.0.1:8080/old-login
```

Mục đích là đọc `HTTP/1.1 302` và `Location: /login` hoặc giá trị bạn đã cấu hình. Lệnh này mô phỏng request nội bộ; nó **không chứng minh** TLS ngoài Internet đang hoạt động, cũng không phải lý do để tin forwarded header do bất kỳ client nào gửi.

### 15.3. Kiểm tra qua edge, giữ SNI/Host đúng

Nếu edge HTTPS lab đang ở `127.0.0.1:443`:

```bash
curl -v \
  --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/old-login
```

Tên `app.example.test` trong URL quyết định hostname HTTPS/SNI và HTTP Host; `--resolve` chỉ thay địa chỉ IP đích cho thử nghiệm. Dùng certificate hợp lệ hoặc CA lab qua `--cacert` để kiểm tra TLS. `-k` chỉ phù hợp với lab khi chủ động bỏ kiểm tra certificate; không dùng trong kiểm chứng production.

Nếu muốn theo dõi toàn chuỗi redirect, dùng `-L` kèm giới hạn:

```bash
curl -v -L --max-redirs 5 \
  --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/old-login
```

Nếu chain đi qua domain khác hoặc hostname khác, cần thêm ánh xạ DNS/`--resolve` phù hợp cho điểm đến. Đừng chỉ nhìn status cuối; hãy đọc **từng status và Location trong chuỗi**.

### 15.4. Bảng ca kiểm thử nên có

| Tình huống | Request | Kết quả mong muốn |
| --- | --- | --- |
| Redirect cùng origin qua TLS edge | `https://app.example.test/old-login` | `302 Location: /login` hoặc `https://app.example.test/login` |
| Redirect HTTP public sang HTTPS | `http://app.example.test/dashboard?q=1` | `308 Location: https://app.example.test/dashboard?q=1` |
| Redirect cố định sang tài liệu | `/old-documentation` | `Location: https://docs.example.test/` |
| Request không có query | `/legacy-search` | Không sinh dấu `?` dư nếu dùng `$is_args$args` |
| Request có query | `/legacy-search?q=nginx` | Giữ query nếu chính sách URL yêu cầu |
| Host không có trong allowlist | `Host: attacker.example` | Không tạo `Location` tới hostname lạ; thường từ chối hoặc canonical host rõ ràng |
| Header forwarded bị giả mạo | `X-Forwarded-Host: attacker.example` | Redirect không đổi sang domain của attacker |
| Backend trả hostname nội bộ | `Location: http://10.20.0.30:9000/login` | `proxy_redirect` sửa đúng nếu đã cấu hình, hoặc backend tự trả public origin |
| URL public có path prefix | `/portal/login` | Redirect vẫn giữ `/portal/` nếu đó là base path công khai |
| Chuỗi redirect quá dài | Client chạy `curl -L --max-redirs 5` | Không lặp vô hạn cùng URL hoặc hai URL |
| POST cần giữ method | Request POST đến route đã di chuyển | Dùng 307/308 khi chính sách yêu cầu và client hỗ trợ; thử lại body/authorization cẩn thận |
| HTTPS với SNI và Host khác nhau | Hai tên công khai khác nhau | Không nhầm TLS certificate/virtual host, có policy từ chối phù hợp |

## 16. Các lỗi thường gặp và hướng chẩn đoán

| Triệu chứng | Khả năng nguyên nhân | Hướng sửa |
| --- | --- | --- |
| `Location: http://app.example.test/login` dù người dùng gọi HTTPS | Nginx origin dùng `$scheme` của chặng HTTP | Dùng relative redirect, origin HTTPS cố định, hoặc scheme đã được tin cậy từ edge |
| `Location: https://app.example.test:8080/login` | Tự nối `$server_port` nội bộ | Không dùng port nội bộ; cấu hình origin public chính xác |
| Browser báo quá nhiều redirect HTTPS | Origin luôn thấy HTTP và ép HTTPS lần nữa | Chuyển redirect HTTP→HTTPS ra edge; đồng bộ forwarded scheme/backend |
| `Location: http://backend.internal/...` | Backend trả URL nội bộ | Sửa base URL/trusted proxy ở backend; hoặc `proxy_redirect` cụ thể |
| `Location: https://attacker.example/login` | Dùng Host/X-Forwarded-Host chưa kiểm soát | Cố định origin hoặc whitelist, chuẩn hóa header ở edge |
| Header XFP thành `http` dù client dùng HTTPS | Proxy trung gian dùng `$scheme` chặng HTTP ghi đè `https` của edge | Giữ/chuẩn hóa giá trị đã được xác minh qua các hop |
| Redirect mất `/portal/` | Edge bỏ path prefix, backend không biết base path public | Đồng bộ prefix ở edge/backend, sửa Location phù hợp |
| `return 301 /login` trả URL tuyệt đối sai | Nginx tự dựng origin theo chặng nội bộ | Dùng `absolute_redirect off` cho relative Location hoặc URL public đầy đủ |
| Đã đặt `port_in_redirect off` nhưng vẫn thấy `:8080` | Cấu hình tự nối `:$server_port` hoặc upstream gửi Location | Xem nguồn Location; sửa biểu thức hoặc `proxy_redirect` |
| Đã đặt `proxy_redirect` nhưng URL trong HTML vẫn sai | `proxy_redirect` chỉ sửa response header phù hợp | Sửa cấu hình base URL ở ứng dụng; không kỳ vọng rewrite body |
| Backend redirect đúng nhưng cookie scope sai | `Domain`/`Path` trong Set-Cookie không đúng public origin | Sửa ứng dụng hoặc xem `proxy_cookie_domain`, `proxy_cookie_path` |
| `curl -H Host` với HTTPS nhận chứng chỉ sai | Host HTTP không đổi TLS SNI | Dùng hostname trong URL và `--resolve` để thử SNI/certificate |
| Cùng URL trả khác nhau theo môi trường | Mỗi môi trường có public host/port và chuỗi proxy khác | Quản lý cấu hình canonical origin theo môi trường; kiểm thử cả edge/origin |
| Redirect 301 còn tồn tại sau khi đã sửa | Browser/CDN có thể cache redirect cũ | Kiểm tra bằng client mới và cache trung gian; thử 302/307 trước khi áp redirect vĩnh viễn |

## 17. Tình huống vận dụng có đáp án

**Tình huống 1 — Sai giao thức**

Browser truy cập `https://app.example.test/reports`, Nginx origin nhận HTTP tại `:8080`. Một rule dùng `return 301 $scheme://$host/reports-new;`. Browser có thể nhận Location gì, và vì sao?

**Đáp án:** Có thể là `http://app.example.test/reports-new` vì `$scheme` là scheme của chặng trực tiếp đến origin. Nếu redirect cùng origin, dùng `absolute_redirect off; return 302 /reports-new;` hoặc cố định `https://app.example.test/reports-new`.

**Tình huống 2 — Sai cổng**

Nginx origin dùng `return 302 https://$host:$server_port/login;`. Edge public nghe 443, origin nghe 8080. Sai ở đâu?

**Đáp án:** `$server_port` phản ánh 8080 ở origin, không phải 443 public. Bỏ việc nối cổng nội bộ; dùng origin canonical `https://app.example.test`.

**Tình huống 3 — Vòng lặp**

Mọi HTTPS request public đi qua edge đến origin bằng HTTP. Origin có `if ($scheme = http) { return 301 https://app.example.test$request_uri; }`. Lỗi nào xảy ra?

**Đáp án:** Origin luôn thấy `$scheme=http`, kể cả khi trình duyệt đã gọi HTTPS, nên có thể redirect lặp lại chính URL. Chuyển HTTP→HTTPS redirect sang edge hoặc dùng thông tin scheme public đã được xác thực.

**Tình huống 4 — Header bị giả mạo**

Một site có `return 302 https://$http_x_forwarded_host/login;` và edge chuyển nguyên header X-Forwarded-Host từ Internet. Rủi ro gì?

**Đáp án:** Client có thể đặt hostname của mình trong header, khiến server phát open redirect tới domain tùy ý. Edge phải ghi đè/kiểm soát header và server nên dùng canonical origin hoặc hostname allowlist.

**Tình huống 5 — Backend phát Location nội bộ**

Backend trả `Location: http://app-backend.internal:9000/account`. Nginx proxy nguyên phản hồi ra public. Có thể sửa bằng gì?

**Đáp án:** Ưu tiên cấu hình backend dùng public base URL/trusted proxy. Khi cần, dùng `proxy_redirect http://app-backend.internal:9000/ https://app.example.test/;` trong location `proxy_pass` tương ứng rồi kiểm tra Location thực tế.

**Tình huống 6 — Relative path bị mất tiền tố**

Client gọi `https://app.example.test/portal/home` nhưng backend trả `Location: /login`. Ứng dụng được publish dưới `/portal/`. Client sẽ đi đâu?

**Đáp án:** Trình duyệt mở `https://app.example.test/login`, tức **mất `/portal`**. Cần backend biết public base path hoặc Nginx viết lại redirect phù hợp theo hợp đồng prefix.

**Tình huống 7 — Hai proxy làm mất scheme**

Edge HTTPS ghi `X-Forwarded-Proto: https`; Nginx origin dùng `proxy_set_header X-Forwarded-Proto $scheme;` khi gọi backend. Backend thấy gì?

**Đáp án:** Backend thường thấy `http` vì `$scheme` ở origin là HTTP. Khi origin chỉ nhận từ edge được tin cậy, có thể chuyển tiếp `$http_x_forwarded_proto` đã được xác minh hoặc cấu hình HTTPS public cố định.

**Tình huống 8 — Phân biệt Nginx và upstream redirect**

Log có `status=302`, `upstream_location="http://app-backend.internal:9000/login"` và `sent_location="https://app.example.test/login"`. Chuyện gì có thể đã xảy ra?

**Đáp án:** Backend đã phát redirect nội bộ; Nginx đã sửa response header (ví dụ qua `proxy_redirect`) rồi gửi Location public cho client. Điều này khác với `return 302` phát ngay từ Nginx mà không gọi upstream.

**Tình huống 9 — Giữ query**

Từ `/legacy-search?q=proxy&page=2` muốn chuyển sang `/search?q=proxy&page=2`. Cách ghép URL nào tránh mất query?

**Đáp án:** Có thể dùng `return 302 https://app.example.test/search$is_args$args;` nếu path đích cố định và chính sách yêu cầu giữ toàn bộ query; kiểm tra query hiện tại có bị rewrite trước không.

**Tình huống 10 — POST redirect**

Một form POST được chuyển sang endpoint mới và backend yêu cầu giữ method/body. Nên chọn gì?

**Đáp án:** Thông thường dùng `307` khi redirect tạm hoặc `308` khi redirect lâu dài, với điều kiện khách hàng hỗ trợ và chính sách chuyển dữ liệu/authorization sang URL đích được đánh giá. Không dựa vào 301/302 để bảo đảm bảo toàn method.

## 18. Checklist trước khi đưa rewrite/redirect vào production

1. **Viết URL đích công khai mong muốn:** chỉ rõ scheme, host, port, path và query cho từng nhóm request.
2. **Vẽ các hop:** xác định điểm kết thúc TLS, proxy nào ghi Host/forwarded headers, và Nginx/backend thực sự nhận gì.
3. **Chọn nơi phát redirect:** HTTP→HTTPS ở edge biết giao thức public; redirect logic ứng dụng ở app/Nginx phù hợp.
4. **Chọn kiểu Location:** origin cố định khi có một domain, relative Location cho cùng origin, allowlist khi nhiều domain.
5. **Kiểm tra ranh giới tin cậy:** không dựng Location từ Host/X-Forwarded-Host tùy ý; ngăn bypass origin; chỉ tin header do ingress đáng tin tạo.
6. **Tách Nginx redirect và upstream redirect:** phân biệt `return`/`rewrite` với `proxy_redirect`; cấu hình backend base URL nếu có thể.
7. **Kiểm tra path prefix và query:** đặc biệt khi `proxy_pass` thay URI, có rewrite hoặc ứng dụng mount dưới `/portal/`.
8. **Chọn mã trạng thái:** 302/307 khi thử nghiệm thay đổi, 301/308 khi đã chắc chắn chính sách vĩnh viễn; đánh giá POST, body, cache và authorization.
9. **Đo từ phía client:** `curl -D -`/`-v` kiểm tra từng Location, `--resolve` cho HTTPS/SNI, `-L --max-redirs` kiểm tra vòng lặp.
10. **Xác minh sau triển khai:** `nginx -t` trước reload, đọc log sent/upstream Location, thử hostname hợp lệ và không hợp lệ, kiểm tra cache của trình duyệt/CDN.

Chọn đúng một `location` chỉ mới quyết định handler nào chạy. Khi Nginx nằm sau proxy khác, **redirect đúng** còn phụ thuộc vào origin public, cách các proxy truyền thông tin, độ tin cậy của hostname, path prefix và nguồn tạo `Location`. Giữ được sự phân biệt giữa **URL trình duyệt thấy** và **địa chỉ từng kết nối nội bộ** sẽ giúp tránh vòng lặp HTTPS, sai cổng, lộ hostname backend và open redirect.

## Tài liệu tham khảo chính thức

- [Nginx — ngx_http_core_module: absolute_redirect, port_in_redirect, server_name_in_redirect](https://nginx.org/en/docs/http/ngx_http_core_module.html#absolute_redirect)
- [Nginx — ngx_http_rewrite_module: return và rewrite](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#return)
- [Nginx — ngx_http_proxy_module: proxy_redirect](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_redirect)
- [Nginx — ngx_http_proxy_module: proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)
- [Nginx — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
