# Phân biệt `$host`, `$http_host` và `$server_name` trong Nginx

## 1. Một request, ba biến tên miền

Nginx có thể phục vụ nhiều website và API qua cùng địa chỉ IP và cùng cổng. Khi cấu hình virtual host, reverse proxy, redirect HTTPS hoặc log, ba biến rất dễ bị dùng lẫn là **`$host`**, **`$http_host`** và **`$server_name`**.

Hãy tưởng tượng một client gửi:

~~~http
GET /api/users HTTP/1.1
Host: shop.example.test:8080
~~~

Request đi vào một khối Nginx khai báo:

~~~nginx
server {
    listen 8080;
    server_name shop.example.test www.shop.example.test;
    # ...
}
~~~

Trong tình huống HTTP/1.1 thông thường này:

| Biến | Giá trị điển hình | Nguồn dữ liệu |
| --- | --- | --- |
| `$host` | `shop.example.test` | Hostname Nginx xác định từ request, có quy tắc fallback |
| `$http_host` | `shop.example.test:8080` | Giá trị trường header HTTP `Host` mà client gửi |
| `$server_name` | `shop.example.test` | Tên server cấu hình mà Nginx dùng cho request |

Ba giá trị trông giống nhau vì request khớp tên miền chính. Khi client gọi alias, thêm port, không gửi Host hoặc gửi tên miền lạ, chúng có thể khác hẳn.

Đây là kiến thức cốt lõi trong phần **Virtual host** của module `NETWORK_PROXY_NGINX`. Việc chọn đúng biến ảnh hưởng trực tiếp đến `proxy_set_header`, xử lý tên miền tại backend, redirect HTTPS, CDN/proxy nhiều tầng, TLS, kiểm soát truy cập và khả năng chẩn đoán bằng log.

**Mục tiêu học tập:** sau bài này, người học có thể giải thích chính xác nguồn của từng biến, dự đoán giá trị trong những request điển hình, chọn biến phù hợp khi proxy hoặc redirect và tự kiểm chứng bằng `curl` cùng access log.

## 2. Cách Nginx chọn virtual host trước khi tính các biến

Một kết nối HTTP đến Nginx trước hết được phân loại theo địa chỉ IP và cổng mà server lắng nghe. Trong các khối `server` phù hợp với địa chỉ/cổng đó, Nginx dùng tên server lấy từ request để chọn virtual host. Nếu không tìm được tên phù hợp, nó dùng **default server** cho cặp địa chỉ/cổng tương ứng.

~~~mermaid
flowchart TD
    A["Client kết nối tới IP:port"] --> B["Nhóm server có listen phù hợp"]
    B --> C{"Có tên miền trong request<br/>khớp server_name?"}
    C -->|Có| D["Chọn server phù hợp"]
    C -->|Không| E["Chọn default_server<br/>của IP:port đó"]
    D --> F["Xử lý location, proxy và response"]
    E --> F
~~~

Trong HTTP/1.x, Nginx có thể xác định tên server từ request line ở dạng absolute-form hoặc từ header `Host`. Vì vậy lựa chọn virtual host không thể được mô tả đơn giản là "Nginx luôn nhìn `$http_host` rồi so với `server_name`". Với HTTP/2 hoặc HTTP/3, tên authority còn liên quan tới pseudo-header `:authority` và các quy tắc giao thức tương ứng.

Ví dụ:

~~~nginx
server {
    listen 80 default_server;
    server_name fallback.example.test;
    return 200 "default virtual host\n";
}

server {
    listen 80;
    server_name app.example.test www.app.example.test;
    return 200 "application virtual host\n";
}
~~~

- `Host: app.example.test` hoặc `Host: www.app.example.test` thường chọn server thứ hai.
- `Host: unknown.example.test` không khớp tên nào nên chọn server thứ nhất.
- `default_server` được khai báo trên `listen`, gắn với địa chỉ/cổng chứ không phải một tên miền cụ thể. Nếu không khai báo, một server của nhóm sẽ là mặc định theo quy tắc Nginx.
- `server_name _;` thường được dùng như tên placeholder trong default server, nhưng dấu `_` **không phải wildcard đặc biệt**. Cơ chế bắt request không khớp đến từ `default_server`, không phải từ ký tự `_`.

Chỉ sau khi xác định server phù hợp, Nginx mới áp dụng phần lớn cấu hình xử lý location/upstream cho request. Ta cần tách **tên mà client yêu cầu** khỏi **tên của server đã được chọn**.

## 3. `$http_host`: giá trị header Host từ request

`$http_host` thuộc nhóm biến `$http_*` dùng để đọc header HTTP request. Phần `host` chỉ tên header `Host`.

~~~http
GET /products HTTP/1.1
Host: Store.Example.Test:8080
~~~

Với HTTP/1.1 thông thường, `$http_host` biểu diễn giá trị nhận trong trường `Host`, bao gồm phần `:8080` nếu client gửi. Nó phản ánh dữ liệu từ phía client và có thể giữ cách viết hoa/thường của giá trị header; **không nên coi là một hostname đã được chuẩn hóa để dùng trực tiếp trong URL hoặc chính sách an toàn**.

Khi request HTTP/1.0 không có header `Host`, `$http_host` có thể là chuỗi rỗng. Trong các giao thức hoặc hình thức request khác, đặc biệt liên quan đến authority của HTTP/2/HTTP/3, cần kiểm tra hành vi trên bản Nginx thực tế thay vì suy diễn rằng mọi pseudo-header đều được phản ánh hệt như một dòng `Host` HTTP/1.1.

Các đặc điểm cần nhớ:

1. Giá trị lấy từ **thông tin request do client gửi**, không lấy từ `server_name` được khai báo.
2. Trong các trường hợp thông thường, chuỗi có thể bao gồm **port** như `example.test:8443`.
3. Nếu không có header tương ứng, giá trị có thể rỗng; biến không tự thay bằng tên virtual host.
4. Client có thể gửi Host không khớp tên miền mà ứng dụng mong đợi. Nginx có thể từ chối header sai cú pháp, nhưng việc chấp nhận cú pháp không chứng minh Host thuộc danh sách tên miền được tin cậy.

**Khi nào dùng?** Chỉ nên chuyển `$http_host` tới backend khi backend thực sự cần giá trị Host được cung cấp (chẳng hạn cần giữ port công khai) **và** hạ tầng có quy tắc xác nhận Host/authority phù hợp.

## 4. `$host`: hostname có thứ tự ưu tiên và giá trị dự phòng

Theo cách Nginx định nghĩa biến `$host`, hostname được tìm **theo thứ tự**:

1. Tên host từ **request line**, nếu request line chứa tên đó (ví dụ HTTP/1.x absolute-form).
2. Nếu không có ở request line, tên host từ header **`Host`**.
3. Nếu vẫn không có, tên server mà Nginx xác định là phù hợp với request (fallback).

Trong trường hợp request HTTP thông dụng có `GET /path HTTP/1.1` và `Host: app.example.test:8080`, `$host` thường là `app.example.test`: **không chứa port**. Nginx xử lý hostname cho mục đích định tuyến và so khớp; không nên mặc định giá trị `$host` giữ nguyên từng ký tự giống `$http_host`.

### Vì sao `$host` hữu ích cho reverse proxy?

Ví dụ backend cần biết tên miền phía trước:

~~~nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Nếu client yêu cầu `app.example.test:8080`, backend thường nhận header:

~~~http
Host: app.example.test
~~~

Không có `:8080` vì ta chọn `$host`. Cách này phù hợp khi backend cần hostname để tìm route hoặc sinh URL mà không cần port công khai. Nếu ứng dụng **cần giữ port**, chuyển `$http_host` sau khi kiểm soát tên miền có thể phù hợp hơn.

`$host` có fallback khi Host vắng mặt, nhưng **không phải biến xác thực nguồn gốc request**. Giá trị này vẫn có thể đến từ hostname do client cung cấp. Dùng `$host` trực tiếp để tạo redirect, link đặt lại mật khẩu hoặc đường dẫn tuyệt đối mà không kiểm soát domain có thể gây lỗi an toàn.

### Ví dụ request line chứa tên host

Trong HTTP/1.1, phần lớn trình duyệt gửi request target dạng origin-form:

~~~http
GET /products HTTP/1.1
Host: app.example.test
~~~

Một proxy hoặc client đặc biệt có thể dùng request line absolute-form:

~~~http
GET http://app.example.test:8080/products HTTP/1.1
Host: alias.example.test
~~~

Trong trường hợp được Nginx chấp nhận và xử lý theo quy tắc này, `$host` ưu tiên hostname trong request line (`app.example.test`), còn `$http_host` phản ánh header (`alias.example.test`). Đây là tình huống cho thấy `$host` không đơn giản là "`$http_host` bỏ phần port". Request target dạng absolute-form có các yêu cầu HTTP riêng và không nên cố tạo hostname mâu thuẫn trong vận hành thông thường; ví dụ chủ yếu nhằm lý giải thứ tự ưu tiên.

## 5. `$server_name`: tên được cấu hình của virtual host đã nhận request

`$server_name` là **tên của Nginx server đã tiếp nhận request**, xuất phát từ cấu hình virtual host được chọn. Với một khối `server` khai báo nhiều tên, biến này thường phản ánh tên chính trong khai báo (trong ví dụ đơn giản là tên xuất hiện đầu tiên), chứ không tự đổi theo từng alias mà client dùng.

~~~nginx
server {
    listen 8080;
    server_name app.example.test alias.example.test;

    location / {
        return 200 "server=$server_name host=$host\n";
    }
}
~~~

Khi client gửi `Host: alias.example.test`, hai giá trị điển hình:

~~~text
$host        = alias.example.test
$server_name = app.example.test
~~~

Điều đó không có nghĩa alias chưa khớp: cả hai hostname chọn cùng server block, nhưng `$server_name` đại diện cho tên cấu hình của block ấy.

Khi server được chọn theo cơ chế fallback `default_server`, `$server_name` vẫn mô tả server đã được chọn. Ví dụ default server có `server_name fallback.example.test;` thì request có `Host: unknown.example.test` có thể cho:

~~~text
$http_host   = unknown.example.test
$host        = unknown.example.test
$server_name = fallback.example.test
~~~

Vì vậy **`$server_name` không phải bằng chứng client đã gửi một Host hợp lệ**. Một request với Host lạ vẫn có thể rơi vào default server. Hơn nữa, wildcard hoặc regex trong `server_name` có những quy tắc riêng; không nên coi `$server_name` là một URL công khai chuẩn trong mọi cấu hình phức tạp.

**Khi nào dùng?** Biến này hữu ích để gắn nhãn virtual host được chọn trong log, phân biệt các block cấu hình và trong một số chính sách cần biết server logic nào đang xử lý request. Nếu mục tiêu là hostname công khai cố định, một literal hoặc ánh xạ allowlist rõ ràng thường dễ kiểm soát hơn.

## 6. Bảng so sánh các tình huống điển hình

Giả sử Nginx có đúng hai server cùng lắng nghe `127.0.0.1:8088`:

~~~nginx
server {
    listen 127.0.0.1:8088 default_server;
    server_name fallback.example.test;
    # ...
}

server {
    listen 127.0.0.1:8088;
    server_name app.example.test alias.example.test;
    # ...
}
~~~

Với request line origin-form (chẳng hạn `GET /inspect HTTP/1.1`), không có rewrite đặc biệt:

| Tình huống | `$http_host` | `$host` | `$server_name` |
| --- | --- | --- | --- |
| `Host: app.example.test` | `app.example.test` | `app.example.test` | `app.example.test` |
| `Host: alias.example.test:8088` | `alias.example.test:8088` | `alias.example.test` | `app.example.test` |
| `Host: unknown.example.test` | `unknown.example.test` | `unknown.example.test` | `fallback.example.test` |
| HTTP/1.0, không có `Host` | Rỗng | `fallback.example.test` | `fallback.example.test` |
| `Host: fallback.example.test:8088` | `fallback.example.test:8088` | `fallback.example.test` | `fallback.example.test` |

Các giá trị trong bảng giả định đúng server block, giao thức và header đã nêu. Nếu dùng HTTP/2, proxy phía trước thay Host, request line absolute-form hoặc `server_name` wildcard/regex, phải xét ngữ cảnh cụ thể.

### Điều gì xảy ra khi request không có Host?

HTTP/1.1 yêu cầu xác định Host/authority theo các quy tắc giao thức và Nginx có thể trả `400 Bad Request` nếu request thiếu thông tin bắt buộc hoặc malformed. Để quan sát fallback theo cách có kiểm soát, hãy dùng **HTTP/1.0 không có header Host** trong lab. Đừng diễn giải bảng như lời đảm bảo rằng request HTTP/1.1 sai chuẩn sẽ luôn được xử lý bình thường.

### Khi nào giá trị rỗng gây vấn đề?

`$http_host` rỗng có thể gây sự cố khi dùng:

~~~nginx
proxy_set_header Host $http_host;
~~~

Trong Nginx, một `proxy_set_header` có giá trị rỗng sẽ khiến header đó không được chuyển tới upstream. Một backend HTTP/1.1 hoặc framework yêu cầu Host có thể từ chối request. Dùng `$host` thường cung cấp fallback hữu ích hơn, nhưng vẫn phải quyết định chính sách domain rõ ràng.

## 7. Bài lab tái hiện ba biến bằng cấu hình Nginx

Lab dưới đây dùng cổng `8088` trên loopback, không cần sửa DNS công khai hay có backend. Đặt các khối `server` sau trong **context `http`** của môi trường Nginx thử nghiệm đã hoạt động. Không thêm chúng vào một khối `server` khác.

~~~nginx
# Trong http:
log_format host_probe
    'status=$status request="$request" '
    'host="$host" http_host="$http_host" server_name="$server_name"';

server {
    listen 127.0.0.1:8088 default_server;
    server_name fallback.example.test;
    access_log logs/host-probe.log host_probe;

    location = /inspect {
        default_type text/plain;
        return 200 "host=$host\nhttp_host=$http_host\nserver_name=$server_name\n";
    }
}

server {
    listen 127.0.0.1:8088;
    server_name app.example.test alias.example.test;
    access_log logs/host-probe.log host_probe;

    location = /inspect {
        default_type text/plain;
        return 200 "host=$host\nhttp_host=$http_host\nserver_name=$server_name\n";
    }
}
~~~

`log_format` phải nằm trong `http`; `server` là các khối cùng cấp trong `http`. Đường dẫn log `logs/host-probe.log` mang tính minh họa và phụ thuộc prefix Nginx: phải có quyền ghi và thư mục tương ứng tồn tại. Có thể thay bằng đường dẫn tuyệt đối tới thư mục log trong môi trường thử nghiệm.

Kiểm tra cú pháp:

~~~bash
sudo nginx -t
~~~

Khi kiểm tra thành công, áp dụng cấu hình theo cơ chế của môi trường thử nghiệm (chẳng hạn `sudo systemctl reload nginx` nếu hệ thống quản lý Nginx bằng systemd). Lệnh áp dụng phải tác động đến đúng tiến trình Nginx và không chiếm cổng của dịch vụ khác.

### Thử 1 — Tên miền chính

~~~bash
curl -si \
  -H 'Host: app.example.test' \
  http://127.0.0.1:8088/inspect
~~~

Phần body dự kiến:

~~~text
host=app.example.test
http_host=app.example.test
server_name=app.example.test
~~~

### Thử 2 — Alias kèm port

~~~bash
curl -si \
  -H 'Host: alias.example.test:8088' \
  http://127.0.0.1:8088/inspect
~~~

Phần body dự kiến:

~~~text
host=alias.example.test
http_host=alias.example.test:8088
server_name=app.example.test
~~~

Thử nghiệm này phân biệt được **port trong Host header** và **tên chính trong cấu hình server**.

### Thử 3 — Host không khớp virtual host

~~~bash
curl -si \
  -H 'Host: unknown.example.test' \
  http://127.0.0.1:8088/inspect
~~~

Phần body dự kiến:

~~~text
host=unknown.example.test
http_host=unknown.example.test
server_name=fallback.example.test
~~~

Đây là ví dụ quan trọng cho vận hành: nếu thấy `$server_name=fallback.example.test` trong access log, chưa chắc client đã gọi `fallback.example.test`. Có thể client đã gửi một Host hoàn toàn khác và được default server xử lý.

### Thử 4 — HTTP/1.0 không có Host

~~~bash
curl --http1.0 -si \
  -H 'Host:' \
  http://127.0.0.1:8088/inspect
~~~

`-H 'Host:'` yêu cầu curl không gửi header Host trong phép thử này. Phần body dự kiến:

~~~text
host=fallback.example.test
http_host=
server_name=fallback.example.test
~~~

Từ đó thấy `$host` vẫn có giá trị fallback trong khi `$http_host` trống.

### Thử 5 — Dùng tên miền trong URL mà không sửa DNS

~~~bash
curl -si \
  --resolve app.example.test:8088:127.0.0.1 \
  http://app.example.test:8088/inspect
~~~

`--resolve` giúp curl kết nối tới IP chỉ định nhưng vẫn gửi tên miền và port phù hợp trong HTTP request. Trong lab này, `$http_host` thường là `app.example.test:8088`, `$host` là `app.example.test` và `$server_name` là `app.example.test`.

Sau mỗi lần thử, đối chiếu response với access log để xác nhận đúng server được chọn và trường `Host` đi vào Nginx.

## 8. Chọn biến khi làm reverse proxy

Giả sử API chạy tại `127.0.0.1:9000` và chỉ muốn nhận request đi qua virtual host công khai `app.example.test`.

### Phương án A — Chuyển hostname yêu cầu, không giữ port

~~~nginx
server {
    listen 8088;
    server_name app.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Phù hợp khi backend cần hostname và không phụ thuộc port mà client dùng. Nhưng `$host` vẫn phản ánh dữ liệu client trong một số trường hợp; cấu hình server và mặc định xử lý Host lạ cần được kiểm soát.

### Phương án B — Giữ Host header cùng port

~~~nginx
location /api/ {
    proxy_set_header Host $http_host;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Phù hợp khi ứng dụng cần port được công bố ra ngoài, chẳng hạn `app.example.test:8088`. Đánh đổi là `$http_host` phụ thuộc trực tiếp vào header được gửi, có thể rỗng, và không được chuẩn hóa thành hostname thuần. Cần chính sách host hợp lệ trước khi dùng.

### Phương án C — Đặt Host cố định cho backend

~~~nginx
location /api/ {
    proxy_set_header Host app.example.test;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Phù hợp khi upstream yêu cầu một hostname cố định, không phụ thuộc client đã truy cập qua tên miền nào. Cách này rõ ràng cho ứng dụng có một tên miền chuẩn, nhưng sẽ không phản ánh chính xác tên miền người dùng khi cùng backend phục vụ nhiều tenant hoặc nhiều host hợp lệ.

### Phương án D — Dùng tên của virtual host được chọn

~~~nginx
location /api/ {
    proxy_set_header Host $server_name;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Ở ví dụ có `server_name app.example.test alias.example.test;`, Host gửi đi có thể là `app.example.test` dù client gọi alias. Đây là lựa chọn có chủ đích khi muốn dùng danh tính cấu hình của server thay vì tên client yêu cầu. Tuy nhiên, với wildcard, regex và default server, đừng mặc định `$server_name` luôn là hostname canonical mà hệ thống cần dùng.

| Yêu cầu từ backend | Lựa chọn thường gặp | Lưu ý |
| --- | --- | --- |
| Cần hostname request, không cần port | `$host` | Kiểm soát allowlist domain |
| Cần giữ cả port client gửi | `$http_host` | Có thể rỗng hoặc mang giá trị ngoài mong đợi |
| Chỉ chấp nhận một hostname backend cố định | Literal `app.example.test` | Dễ xác định, không phục vụ nhiều tên động |
| Muốn chuyển tên virtual host trong Nginx | `$server_name` | Có thể khác alias client gọi |

**Chú ý khi kế thừa:** nếu đã đặt nhiều `proxy_set_header` ở `server`, việc khai báo một `proxy_set_header` trong `location` khiến các giá trị tùy chỉnh của cùng directive ở cấp cha không được tự động kế thừa vào location đó. Hãy đặt toàn bộ header cần thiết ở cùng cấp hoặc dùng snippet `include` phù hợp.

## 9. Tạo URL redirect: trường hợp dễ phát sinh lỗi

Xét cấu hình:

~~~nginx
server {
    listen 80 default_server;
    server_name app.example.test;

    return 308 https://$host$request_uri;
}
~~~

Nhiều người dùng `$host` vì nghĩ nó luôn bằng `app.example.test`. Thực tế, khi request có `Host: other.example.test` và rơi vào default server, `$host` có thể là `other.example.test`. Nginx khi đó tạo Location dẫn tới hostname do client đưa vào. Hậu quả có thể là redirect ngoài ý muốn, hoặc rủi ro Host-header poisoning trong những luồng nhạy cảm.

Nếu ứng dụng chỉ có một hostname chính thức, **dùng literal canonical**:

~~~nginx
server {
    listen 80;
    server_name app.example.test www.app.example.test;
    return 308 https://app.example.test$request_uri;
}

server {
    listen 80 default_server;
    server_name _;
    return 444;
}
~~~

`444` là mã hành vi riêng của Nginx, đóng kết nối mà không gửi phản hồi HTTP; chỉ dùng khi chính sách vận hành phù hợp. Trong bài tập này, nó minh họa tách request hợp lệ khỏi Host không được mong đợi. Cấu hình HTTPS thực tế còn cần server trên 443, chứng chỉ và chính sách TLS phù hợp.

Với ứng dụng **đa tenant** chấp nhận nhiều domain động, không thể gắn cứng một domain cho mọi request. Hệ thống nên có một tập hostname được đăng ký, được xác minh và ánh xạ tenant rõ ràng. Tránh dùng Host tùy ý để tạo URL xác thực, email khôi phục mật khẩu hay redirect.

## 10. HTTPS, SNI và nhiều tầng proxy

Tên miền trong HTTP Host **khác với** tên miền được client gửi qua SNI (Server Name Indication) ở quá trình bắt tay TLS. Với Nginx có hỗ trợ SSL, biến `$ssl_server_name` có thể phản ánh tên được client gửi trong SNI khi có.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx HTTPS
    participant B as Backend
    C->>N: TLS handshake (SNI: app.example.test)
    N-->>C: Chứng chỉ TLS phù hợp
    C->>N: GET /api (Host hoặc :authority)
    Note over N: Chọn HTTP virtual host và location
    N->>B: HTTP request, Host theo proxy_set_header
    B-->>N: HTTP response
    N-->>C: Response qua TLS
~~~

Có những trường hợp SNI, HTTP Host/authority và tên server cấu hình không trùng nhau. Quá trình lựa chọn chứng chỉ xảy ra trong bắt tay TLS, trước khi Nginx nhận đầy đủ request HTTP. Vì vậy:

- `$host` không phải biến chứa SNI.
- `$server_name` mô tả server HTTP được chọn và không nhất thiết bằng tên client đưa vào SNI.
- `$http_host` phản ánh trường Host theo xử lý request, không đồng nghĩa với SNI.
- Với các server HTTPS, việc xác minh certificate/vhost cần xét `listen 443 ssl`, SNI và chính sách của Nginx; không chỉ nhìn một biến tên miền sau khi request đã vào location.

Nếu Nginx đứng sau CDN hoặc một load balancer đã kết thúc TLS, Nginx có thể chỉ nhận HTTP từ tầng trước. Khi đó `$scheme` ở Nginx có thể là `http` dù người dùng truy cập `https://` công khai. Bên cạnh Host, các header như `X-Forwarded-Host`, `X-Forwarded-Proto` và `X-Forwarded-For` cần có mô hình proxy tin cậy. **Không lấy header do client bất kỳ gửi làm nguồn sự thật cho hostname, scheme hay IP gốc**.

## 11. Ghi log để phát hiện nhầm lẫn virtual host

Khi xử lý lỗi redirect sai domain hoặc backend nhận Host bất thường, log cả tên client yêu cầu và tên server cấu hình rất hữu ích.

Ví dụ trong context `http`:

~~~nginx
log_format vhost_trace
    '$remote_addr "$request" status=$status '
    'host="$host" http_host="$http_host" server_name="$server_name" '
    'upstream="$upstream_addr" upstream_status="$upstream_status"';

server {
    listen 80;
    server_name app.example.test alias.example.test;

    access_log /var/log/nginx/vhost-trace.log vhost_trace;

    location / {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Ví dụ các tín hiệu:

| Log cho thấy | Có thể suy luận | Bước kiểm tra |
| --- | --- | --- |
| `host=alias.example.test`, `server_name=app.example.test` | Client gọi alias, request đi đúng server có nhiều tên | Kiểm tra danh sách alias và upstream Host |
| `host=unknown.example.test`, `server_name=fallback.example.test` | Request đi vào default server | Kiểm tra `listen default_server`, Host client và chính sách xử lý tên lạ |
| `http_host=app.example.test:8088`, `host=app.example.test` | Host header có port, `$host` không có port | Xem backend có yêu cầu giữ port không |
| `http_host=""`, `host=fallback.example.test` | Có thể là request không gửi Host nhưng Nginx có fallback | Kiểm tra protocol, request line và test tái hiện |
| `upstream_status=502` cùng Host hợp lệ | Lỗi có thể nằm ở backend/kết nối/giao thức, không riêng biến hostname | Đọc error log và thử upstream trực tiếp |

Log có thể chứa Host do client cung cấp; tránh chuyển những chuỗi chưa kiểm soát vào hệ thống downstream có định dạng nhạy cảm, và tuân thủ chính sách log. Khi cần kiểm tra chính xác thông tin client gửi, có thể kết hợp access log, `curl -v` và log bên backend.

### Kiểm tra nhanh bằng lệnh

~~~bash
# Phiên bản, module và tùy chọn build
nginx -V 2>&1

# Cấu hình đang được Nginx đọc, gồm các file include
sudo nginx -T

# Kiểm tra syntax trước khi reload
sudo nginx -t
~~~

Các lệnh chỉ có ý nghĩa đối với binary/config tương ứng; nếu Nginx khởi chạy bằng tham số `-p` hoặc `-c` riêng, cần dùng đúng tham số đó khi kiểm tra. Đầu ra `nginx -T` có thể chứa thông tin nội bộ nên không chia sẻ nguyên văn nếu chưa xem xét.

## 12. Những hiểu nhầm cần tránh

1. **“`$host` luôn bằng `$http_host`.”** Sai khi Host có port, header vắng mặt hoặc request line chứa hostname.
2. **“`$server_name` là Host client đã gửi.”** Không đúng; đây là tên server cấu hình đã được chọn. Alias hoặc default server có thể tạo khác biệt.
3. **“Request vào default server thì `$host` tự đổi thành tên default.”** Chỉ đúng trong trường hợp phải fallback vì request không có nguồn hostname thích hợp. Nếu client gửi Host lạ nhưng hợp lệ, `$host` thường vẫn giữ hostname đó.
4. **“Có `server_name _;` nghĩa là wildcard khớp mọi domain.”** Sai; `_` chỉ là tên placeholder thông thường. `default_server` trên `listen` quyết định server mặc định.
5. **“`$host` đã được Nginx kiểm tra nên dùng vào URL tùy ý sẽ an toàn.”** Sai; Nginx xử lý cú pháp hostname nhưng không thay thế chính sách cho phép domain của ứng dụng.
6. **“Giữ `Host` là đủ cho HTTPS.”** Không đủ; SNI, certificate, scheme phía ngoài và các proxy tin cậy là những thông tin khác.
7. **“`nginx -t` PASS nghĩa là backend sẽ nhận Host đúng.”** `nginx -t` kiểm tra cấu hình, không xác thực business routing hoặc kỳ vọng của backend. Phải thử request thật.

## 13. Bài tập ứng dụng

### Bài 1 — Dự đoán giá trị biến

Cho cấu hình:

~~~nginx
server {
    listen 8080 default_server;
    server_name default.example.test;
}

server {
    listen 8080;
    server_name api.example.test api-alt.example.test;
}
~~~

Hãy điền `$host`, `$http_host` và `$server_name` cho từng request với request line dạng origin-form:

1. `Host: api.example.test`.
2. `Host: api-alt.example.test:8080`.
3. `Host: not-registered.example.test`.
4. HTTP/1.0 không có `Host`.

**Gợi ý đáp án:**

| Trường hợp | `$host` | `$http_host` | `$server_name` |
| --- | --- | --- | --- |
| 1 | `api.example.test` | `api.example.test` | `api.example.test` |
| 2 | `api-alt.example.test` | `api-alt.example.test:8080` | `api.example.test` |
| 3 | `not-registered.example.test` | `not-registered.example.test` | `default.example.test` |
| 4 | `default.example.test` | Rỗng | `default.example.test` |

### Bài 2 — Chọn Host cho upstream

Một backend sinh URL tuyệt đối cho người dùng truy cập qua `http://app.example.test:8088`. Bạn cấu hình:

~~~nginx
proxy_set_header Host $host;
~~~

Hãy trả lời: backend có nhận port `8088` trong `Host` không? Nếu cần giữ port, bạn chọn cách nào, và cần kiểm tra điều kiện gì?

**Đáp án:** với request thông thường, `$host` là `app.example.test`, nên backend không nhận phần `:8088`. Có thể dùng `proxy_set_header Host $http_host;` khi thật sự cần giữ giá trị Host nguyên đầu vào, đồng thời kiểm tra Host có thuộc danh sách domain/port được chấp nhận, có thể rỗng hay không, và các proxy phía trước có đang thay đổi header hay không. Một giải pháp khác là định nghĩa hostname/port công khai bằng cấu hình ứng dụng nếu dịch vụ chỉ có một origin chính thức.

### Bài 3 — Tìm lỗi redirect

Giả sử default server dùng:

~~~nginx
server {
    listen 80 default_server;
    server_name app.example.test;
    return 301 https://$host$request_uri;
}
~~~

Nếu client gửi `Host: unexpected.example.test`, Location có thể dẫn tới `https://unexpected.example.test/...`. Hãy sửa để chỉ redirect những hostname được hỗ trợ tới `https://app.example.test`, còn hostname lạ đi vào default server với xử lý riêng.

**Đáp án:** tạo `server` dành cho `app.example.test` (và alias hợp lệ nếu có), dùng `return 308 https://app.example.test$request_uri;`; đặt `default_server` riêng để từ chối hoặc xử lý tên lạ theo chính sách. Không dùng biến `$host` chưa kiểm soát làm domain đích redirect.

### Bài 4 — Kiểm chứng thực tế

Trong môi trường lab, dùng cấu hình `/inspect` ở mục 7 và chạy bốn phép thử `curl`. Với từng request, ghi lại response, dòng access log và server block được chọn. Đối chiếu các giá trị này với bảng dự đoán. Sau đó thay `proxy_set_header Host $host;` thành `Host $http_host;` trên **một backend thử nghiệm**, xem sự khác biệt khi client đưa port vào Host. Không cần sửa cấu hình production để thực hiện bài tập.

## 14. Cách chọn biến đúng trong vận hành

Trước khi viết một directive sử dụng tên miền, hãy trả lời: ta cần **hostname mà client yêu cầu**, **giá trị Host header kể cả port**, hay **tên của server block Nginx đã xử lý**? Nếu cần hostname của request và cơ chế fallback, cân nhắc `$host`. Nếu cần Host header có port, cân nhắc `$http_host` và kiểm soát đầu vào. Nếu cần nhãn của virtual host đang phục vụ, dùng `$server_name`. Nếu cần hostname canonical cho redirect hoặc nội dung bảo mật, cân nhắc dùng literal hoặc ánh xạ danh sách domain đáng tin.

Khi xảy ra lỗi, lần theo đường đi **request target / Host / authority → `listen` và `server_name` được chọn → giá trị ba biến → `proxy_set_header`/redirect → backend hoặc response → access/error log**. Cách phân tích này giúp giải thích vì sao cùng một cấu hình Nginx có thể phục vụ nhiều tên miền, nhưng vẫn đưa nhầm Host hoặc tạo redirect sai khi một giá trị bị hiểu nhầm.
