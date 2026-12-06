# Ảnh hưởng của dấu gạch chéo cuối đường dẫn

## 1. Vì sao một dấu “/” có thể làm thay đổi kết quả?

Trong Nginx, `/api` và `/api/` trông gần giống nhau, nhưng là **hai đường dẫn khác nhau**. Dấu gạch chéo ở cuối ảnh hưởng trực tiếp tới cách Nginx chọn khối `location`, cách `proxy_pass` tạo URI gửi tới backend, cách ánh xạ tệp tĩnh bằng `root`/`alias` và cả việc phát phản hồi chuyển hướng 301.

Ví dụ, người dùng gửi một trong hai request:

~~~http
GET /api HTTP/1.1
Host: app.example.test
~~~

~~~http
GET /api/ HTTP/1.1
Host: app.example.test
~~~

Nginx có thể:

- Xử lý trực tiếp cả hai, nhưng ở **hai location khác nhau**.
- Tự trả **301** từ `/api` đến `/api/` trong một số cấu hình proxy.
- Chuyển `/api/users` thành `/users` khi proxy sang backend, hoặc giữ nguyên `/api/users`.
- Tìm tệp trong hai thư mục khác nhau khi dùng `root` và `alias`.

Bài thuộc chương **Location** trong mô-đun **NETWORK_PROXY_NGINX**. Các tình huống được đặt trong bối cảnh dùng Nginx làm web server và reverse proxy cho các virtual host, upstream, cân bằng tải và TLS/HTTPS; bài cũng liên hệ đến cache, WebSocket, gRPC, quyền truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi.

Sau bài học, người đọc cần:

1. Phân biệt URI có dấu `/` cuối với URI không có dấu `/` và cách khớp tiền tố.
2. Giải thích khi nào Nginx tự chuyển hướng từ `/api` sang `/api/`.
3. Dự đoán URI thực tế đi tới backend khi `proxy_pass` có hoặc không có phần URI.
4. Tính đúng đường dẫn tệp khi dùng `root` và `alias`.
5. Chọn cách xử lý endpoint chính xác, tránh chuyển hướng lặp và không vô tình đổi phương thức request.
6. Tự kiểm chứng bằng `nginx -t`, `nginx -T`, `curl` và log.

## 2. Phân biệt dấu gạch chéo trong URI, location và proxy_pass

Xét ba chuỗi đều chứa dấu `/` nhưng mang ý nghĩa khác nhau:

| Vị trí dấu `/` | Ví dụ | Tác động chính |
|---|---|---|
| **Ở cuối URI client gửi** | `GET /api/` so với `GET /api` | Hai URI khác nhau; ảnh hưởng location matching và route backend |
| **Ở cuối tên location** | `location /api/` so với `location /api` | Thay đổi tập URI khớp theo tiền tố |
| **Ở cuối URL trong proxy_pass** | `proxy_pass http://backend/;` so với `proxy_pass http://backend;` | Thay đổi việc Nginx thay tiền tố URI trước khi gửi upstream |

Ký tự cuối của **URL trong `proxy_pass`** đặc biệt dễ nhầm. `http://backend` không có phần URI; `http://backend/` có phần URI là `/`. Hai lệnh khác nhau về thuật toán tạo URI upstream, dù cùng gửi tới server `backend`.

Ngoài ra, hostname và cổng của `proxy_pass` không nên nhầm với đường dẫn. Trong:

~~~nginx
proxy_pass http://api_backend:9000/;
~~~

`api_backend` là tên host, `9000` là cổng, và dấu `/` sau cổng chính là phần URI đích.

## 3. Dấu gạch chéo cuối trong location prefix

### 3.1. `location /api` khớp rộng hơn nhiều người tưởng

Khi không dùng `=` hay biểu thức chính quy, một `location` như sau thường là **prefix location**:

~~~nginx
location /api {
    return 200 "matched /api\n";
}
~~~

Chuỗi `/api` là tiền tố của tất cả URI bắt đầu bằng những ký tự đó. Vì vậy nó có thể khớp cả:

- `/api`
- `/api/`
- `/api/users`
- `/apiv2`
- `/api-v2`

Việc `/apiv2` khớp không phải lỗi parser. Prefix matching so sánh chuỗi ký tự; nó **không tự coi `/` là ranh giới của một “thư mục”**.

Điều này có thể gây sự cố nghiêm trọng nếu bạn dùng:

~~~nginx
location /admin {
    # Quy tắc định tuyến hoặc kiểm soát truy cập
}
~~~

và tưởng rằng nó chỉ áp dụng cho `/admin` cùng các đường dẫn con. Nó cũng có thể khớp `/administrator`. Nếu muốn xác định đúng hai nhóm `/admin` và `/admin/...`, nên tách exact match và prefix có dấu `/` cuối.

### 3.2. `location /api/` khớp đường dẫn con

~~~nginx
location /api/ {
    return 200 "matched /api/\n";
}
~~~

Prefix `/api/` khớp:

- `/api/`
- `/api/users`
- `/api/v1/orders`

Nó **không phải tiền tố của** `/api`, `/apiv2` hoặc `/api-v2`.

Nếu có cả hai:

~~~nginx
location = /api {
    return 200 "exact /api\n";
}

location /api/ {
    return 200 "prefix /api/\n";
}
~~~

thì `/api` được xử lý bởi exact location, còn `/api/` và mọi URI con được xử lý bởi prefix location. Đây là mô hình tường minh, dễ đoán khi cần quản lý cả endpoint gốc và subtree.

### 3.3. Các quy tắc lựa chọn location cần nhớ

Quy trình chọn `location` của Nginx có các bước và ngoại lệ. Đối với trường hợp thông dụng:

1. `location = /api` là **exact match** và được chọn ngay khi URI khớp chính xác.
2. Nginx tìm **prefix location dài nhất** trong các ứng viên có thể khớp.
3. Nếu prefix dài nhất có `^~`, Nginx không tiếp tục thử regex ở cấp cấu hình đó.
4. Nếu không bị ngăn theo cơ chế trên, Nginx xét các `location ~` và `location ~*` theo thứ tự khai báo; regex khớp có thể được ưu tiên trước prefix đã nhớ.
5. Nếu không có regex phù hợp, Nginx dùng prefix dài nhất đã tìm được.

Ví dụ:

~~~nginx
location /api/ {
    return 200 "prefix\n";
}

location ~ \.json$ {
    return 200 "regex json\n";
}
~~~

Request `/api/users.json` có thể đi vào **regex location** dù `/api/` cũng khớp. Nếu muốn bảo toàn subtree khỏi các regex cấp này:

~~~nginx
location ^~ /api/ {
    return 200 "api subtree\n";
}
~~~

`^~` không thay đổi chuyện dấu `/` cuối: nó chỉ ảnh hưởng đến bước so khớp regex sau khi đã tìm được prefix phù hợp.

> **Giới hạn của ví dụ:** Khi có các location lồng nhau hoặc cấu trúc rewrite phức tạp, cần xét đầy đủ quy tắc theo ngữ cảnh Nginx đang chạy. Không nên suy luận mọi trường hợp chỉ bằng thứ tự xuất hiện của các khối trong file.

### 3.4. Bảng kiểm tra trực quan

Giả sử chỉ xem mức độ **khớp chuỗi** của hai prefix, chưa xét exact/regex, rewrite và auto redirect:

| URI | `location /api` | `location /api/` |
|---|:---:|:---:|
| `/api` | Có | Không |
| `/api/` | Có | Có |
| `/api/users` | Có | Có |
| `/api/v1/users` | Có | Có |
| `/apiv2` | Có | Không |
| `/api-v2` | Có | Không |
| `/API/` | Không | Không |

Location prefix thông thường có phân biệt chữ hoa/chữ thường trên các hệ điều hành phổ biến như Linux; có những khác biệt theo nền tảng khi đối chiếu đường dẫn. Trong môi trường học tập Linux, hãy coi `/API` và `/api` là hai URI khác nhau trừ khi có cấu hình biến đổi rõ ràng.

## 4. Vì sao /api đôi khi tự động chuyển sang /api/ với mã 301?

### 4.1. Trường hợp proxy có auto redirect

Nginx có **quy tắc đặc biệt**: khi một prefix location **kết thúc bằng `/`** và request được xử lý bằng một trong các chỉ thị kiểu upstream như `proxy_pass`, `fastcgi_pass`, `uwsgi_pass`, `scgi_pass`, `memcached_pass` hoặc `grpc_pass`, request tới đúng prefix đó nhưng **thiếu dấu `/` cuối** có thể nhận phản hồi **301** để thêm dấu `/`.

Ví dụ:

~~~nginx
events {}

http {
    server {
        listen 8080;
        server_name api.example.test;

        location /api/ {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

Với cấu hình này, khi request tới `/api`, Nginx thường phát redirect đến `/api/` theo cơ chế riêng của prefix location dùng `proxy_pass`; request `/api/` thì đi tới backend. Chuyển hướng xảy ra tại Nginx, **không cần backend trả 301**.

Trong nhiều trường hợp, câu trả lời dạng:

~~~http
HTTP/1.1 301 Moved Permanently
Location: http://api.example.test:8080/api/
~~~

Đây là ví dụ về hình thức phản hồi; URL tuyệt đối hay tương đối, scheme, hostname và port còn chịu tác động của chỉ thị như `absolute_redirect`, `server_name_in_redirect`, `port_in_redirect` và môi trường proxy.

Cần phân biệt:

- **Request `/api` với location `/api/` + `proxy_pass`**: có quy tắc chuyển hướng đặc biệt như mô tả.
- **Request `/api` với location `/api/` chỉ dùng `return` hoặc serve static**: không nên mặc định cùng cơ chế auto 301; kết quả phụ thuộc các location và module khác.
- **Request `/api/`**: đã có dấu slash, không cần chuyển hướng chỉ để bổ sung dấu này.

Nếu một thư mục vật lý được phục vụ qua static/index module, cũng có thể có chuyển hướng liên quan tên thư mục; đó là một **đường xử lý khác**. Đừng coi mọi phản hồi 301 có thêm dấu `/` là do cùng một cơ chế.

### 4.2. Tại sao auto 301 có thể gây lỗi API?

Trình duyệt thường theo redirect cho GET; nhưng client gọi API bằng POST, PUT hoặc gRPC/WebSocket có thể không tự theo redirect hoặc xử lý phương thức khác kỳ vọng.

Ví dụ:

~~~http
POST /api HTTP/1.1
Content-Type: application/json

{"name":"Lan"}
~~~

Nếu Nginx trả **301 /api/**, một số client có thể đổi POST thành GET khi theo chuyển hướng. Request body có thể bị bỏ, và backend không nhận đúng thao tác.

Do đó, **đừng xem auto 301 là cơ chế chuẩn hóa an toàn cho mọi loại request**. Với endpoint API có phương thức không phải GET, hãy quyết định rõ:

- Trả 308 để biểu thị redirect vĩnh viễn, giữ nguyên phương thức và body theo tiêu chuẩn, đồng thời kiểm tra client có theo redirect hay không.
- Xử lý `/api` như một endpoint riêng nếu đây là route hợp lệ.
- Trả 404 hoặc phản hồi API có chủ đích nếu route thiếu slash không hợp lệ.
- Đảm bảo client gọi trực tiếp đúng URL, nhất là WebSocket và gRPC.

### 4.3. Ghi đè bằng exact location

Nếu muốn chủ động thay auto redirect bằng 308:

~~~nginx
location = /api {
    return 308 /api/$is_args$args;
}

location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

`$is_args` có giá trị `?` nếu query string hiện tại khác rỗng, ngược lại là chuỗi rỗng. `$args` chứa query string. Vì vậy:

- `/api` → `/api/`
- `/api?lang=vi` → `/api/?lang=vi`

Dùng `return 308` cần bản Nginx hỗ trợ mã đó và chính sách client phù hợp. Việc client theo redirect không được bảo đảm. Nếu muốn bỏ query hoặc chuyển về host HTTPS chính, thay đích rõ ràng theo thiết kế, chẳng hạn dùng URL tuyệt đối đáng tin cậy.

Một biến thể xử lý trực tiếp cả `/api` và `/api/` mà không redirect là:

~~~nginx
location = /api {
    proxy_pass http://127.0.0.1:9000;
}

location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

Ở đây backend cần có route tương ứng (hoặc Nginx cần biến đổi URI theo quy tắc nhất quán). **Hai location sẽ không tự biến `/api` thành `/api/` ở backend** khi dùng `proxy_pass` không có phần URI.

## 5. Dấu / trong proxy_pass: giữ hay thay đường dẫn upstream

### 5.1. Trường hợp giữ nguyên prefix

Giả sử:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

URL `http://127.0.0.1:9000` **không có phần URI**. Trong cấu hình đơn giản không rewrite, Nginx thường gửi upstream URI theo đúng URI client yêu cầu:

~~~text
Client:   GET /api/users?active=1
Nginx:    location /api/
Backend:  GET /api/users?active=1
~~~

Phù hợp khi backend được thiết kế có router bắt đầu bằng `/api/`.

### 5.2. Trường hợp bỏ prefix

Thêm `/` cuối vào URL trong `proxy_pass`:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
~~~

Lúc này URL có **URI đích là `/`**. Với một prefix location thông thường, Nginx thay phần URI khớp `/api/` bằng `/`:

~~~text
Client:   GET /api/users?active=1
Prefix:       /api/
Thay bằng:    /
Backend:  GET /users?active=1
~~~

Đây là cách phổ biến để public API chạy dưới `/api/` trong khi backend chỉ có router `/users`.

### 5.3. Trường hợp thay bằng prefix mới

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/v1/;
}
~~~

Khi client gọi `/api/users`, URI upstream thành `/v1/users`. Quy tắc là **thay đúng phần prefix được khớp bằng phần URI trong proxy_pass**; phần đuôi phía sau prefix được giữ.

Ngược lại, nếu quên dấu `/` ở cuối URI thay thế:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/v1;
}
~~~

thì với `/api/users`, kết quả có thể là **`/v1users`**. Đây là lỗi ghép chuỗi rất điển hình và thường **không bị `nginx -t` phát hiện**, vì cú pháp hoàn toàn hợp lệ.

### 5.4. Bảng so sánh bốn cấu hình

Các tình huống dưới giả định prefix location `/api/` khớp `/api/users?id=7`, không có rewrite, không dùng biến/regex trong `proxy_pass`:

| Chỉ thị proxy_pass | URI mà backend nhận | Ý nghĩa |
|---|---|---|
| `http://backend` | `/api/users?id=7` | Giữ prefix public |
| `http://backend/` | `/users?id=7` | Bỏ `/api/` |
| `http://backend/v1/` | `/v1/users?id=7` | Đổi `/api/` thành `/v1/` |
| `http://backend/v1` | `/v1users?id=7` | Thiếu dấu `/`; dễ sai route |

**Giới hạn quan trọng:** Đây là quy tắc của prefix location trong trường hợp thông thường. Khi có `rewrite ... break` thay URI trong location, dùng biến trong `proxy_pass`, regex/named location hoặc các hình thức thay đổi URI khác, cách Nginx tạo URI upstream có ngoại lệ. Đừng áp dụng bảng trên máy móc vào tất cả cấu hình. Khi không thể xác định phần URI của location cần thay, tài liệu Nginx cũng yêu cầu không đưa phần URI theo cách thông thường vào `proxy_pass` ở một số ngữ cảnh regex/named location.

### 5.5. Đừng dùng location /api một cách tùy tiện để sửa lỗi proxy_pass

Ví dụ gây khó đoán:

~~~nginx
location /api {
    proxy_pass http://127.0.0.1:9000/;
}
~~~

Prefix chỉ là `/api`, vì vậy `/api/users` có **phần dư là `/users`**. Thay prefix bằng `/` có thể tạo URI có dấu slash kép ở chỗ ghép, đồng thời location này nhận cả `/apiv2`. Các bước chuẩn hóa URI của Nginx hoặc xử lý ở backend có thể che khuất lỗi, khiến việc kiểm tra riêng một request không đủ.

Mô hình nên ưu tiên khi cần ánh xạ subtree:

~~~nginx
location = /api {
    return 308 /api/$is_args$args;
}

location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
~~~

Giờ prefix và phần thay thế đều kết thúc bằng `/`. Cấu hình rõ ràng hơn và không bắt nhầm `/api-v2`.

## 6. Ví dụ đầy đủ: public /api/ nhưng backend phục vụ ở /

Dưới đây là một tệp Nginx độc lập cho môi trường Linux thực hành. Backend HTTP chạy ở `127.0.0.1:9000`; khi triển khai thật cần đảm bảo backend đã chạy, tên host, port và network đúng thực tế.

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream api_backend {
        server 127.0.0.1:9000;
        keepalive 16;
    }

    server {
        listen 8080;
        server_name app.example.test;

        # Chỉ xử lý đúng /api; tránh 301 tự động cho POST.
        location = /api {
            return 308 /api/$is_args$args;
        }

        # Public /api/users -> backend /users.
        location /api/ {
            proxy_pass http://api_backend/;

            proxy_http_version 1.1;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }

        # Tránh để /api-v2 rơi vào route /api.
        location / {
            return 404;
        }
    }
}
~~~

Với ví dụ này:

| Request | Xử lý dự kiến |
|---|---|
| `GET /api` | 308 tới `/api/` |
| `GET /api?x=1` | 308 tới `/api/?x=1` |
| `GET /api/` | Proxy sang backend URI `/` |
| `GET /api/users` | Proxy sang backend URI `/users` |
| `GET /api/users?x=1` | Proxy sang backend URI `/users?x=1` |
| `GET /api-v2` | 404 theo location fallback |
| `GET /apix` | 404 theo location fallback |

Kết quả 200/404/500 của các request được proxy thực sự phụ thuộc backend. Bảng chỉ dự đoán **location được chọn, redirect và URI upstream**. Trong thực tế, việc trả 308 có thể không thích hợp cho một số client API; có thể đổi cách xử lý exact location hoặc cập nhật client để gửi URL chuẩn ngay từ đầu.

Chú ý `Host` và `X-Forwarded-Proto`: nếu Nginx nằm sau load balancer TLS termination, `$scheme` có thể là `http` dù browser truy cập HTTPS. Hãy thiết kế nguồn tin cậy của forwarded headers theo topology thực tế, tránh để backend tự tạo redirect HTTPS lặp lại vì nhận sai scheme.

## 7. root và alias: dấu / thay đổi đường dẫn file thế nào?

Phần này liên quan trường hợp Nginx trực tiếp phục vụ tệp tĩnh, tài liệu hoặc SPA.

### 7.1. root giữ nguyên phần URI trong đường dẫn tệp

~~~nginx
location /docs/ {
    root /srv/site;
}
~~~

Một request `/docs/intro.pdf` được ánh xạ đến:

~~~text
root        = /srv/site
URI         = /docs/intro.pdf
Đường tệp   = /srv/site/docs/intro.pdf
~~~

Với `root`, Nginx ghép đường dẫn root với URI phù hợp. Không được cho rằng prefix `/docs/` sẽ bị xóa.

### 7.2. alias thay phần prefix location

~~~nginx
location /docs/ {
    alias /srv/documents/;
}
~~~

Request `/docs/intro.pdf` được ánh xạ thành:

~~~text
location    = /docs/
alias       = /srv/documents/
Phần dư URI = intro.pdf
Đường tệp   = /srv/documents/intro.pdf
~~~

Vì alias thay prefix, **nếu location kết thúc bằng `/` thì thư mục alias thông thường cũng nên kết thúc bằng `/`**. Quên slash phía sau alias có thể làm chuỗi tên tệp bị ghép sai, ví dụ thành `/srv/documentsintro.pdf`.

Trường hợp regex location dùng `alias` có yêu cầu riêng về capture và thay thế; không áp dụng cách ghép prefix đơn giản của ví dụ trên cho mọi regex location.

### 7.3. Bảng so sánh root và alias

Với cùng request `GET /media/photo.png`:

| Cấu hình | Đường dẫn Nginx tìm |
|---|---|
| `location /media/ { root /var/www; }` | `/var/www/media/photo.png` |
| `location /media/ { alias /mnt/images/; }` | `/mnt/images/photo.png` |
| `location /media/ { alias /mnt/images; }` | Có nguy cơ ghép thành `/mnt/imagesphoto.png` |

Trong cấu hình thật, `try_files`, rewrite, chỉ thị index, quyền truy cập và layout filesystem có thể ảnh hưởng đến kết quả cuối. Đừng chỉ đổi `root` thành `alias` để sửa lỗi 404 mà không tính lại đường dẫn tệp.

### 7.4. Khi request thiếu slash cuối ở đường dẫn thư mục

Giả sử có:

~~~nginx
location /docs/ {
    root /srv/site;
    index index.html;
}
~~~

URI `/docs` **không khớp prefix `/docs/`**. Nó có thể được xử lý bằng một location khác hoặc cơ chế phục vụ static mặc định. Nếu request trỏ tới thư mục thực trên disk, Nginx/static module có thể chuyển tới URL có slash; nhưng **không thể suy ra chỉ bằng cấu hình `location /docs/` rằng luôn có redirect giống proxy_pass**.

Nếu chủ đích là mọi client dùng `/docs/`, khai báo tường minh:

~~~nginx
location = /docs {
    return 301 /docs/$is_args$args;
}

location /docs/ {
    root /srv/site;
    index index.html;
    try_files $uri $uri/ =404;
}
~~~

`try_files` kiểm tra sự tồn tại của file/thư mục theo quy tắc hiện hành; khi một thư mục có index, có thể có chuyển hướng nội bộ tới tệp index. Vì vậy cần thử đồng thời `/docs`, `/docs/`, `/docs/intro.pdf`, các đường dẫn không tồn tại và permission của worker.

## 8. URI gốc, URI chuẩn hóa và dấu slash kép

### 8.1. Client gửi gì và Nginx dùng gì để chọn location?

Nginx chọn location dựa trên URI đã được xử lý/chuẩn hóa theo các quy tắc của engine (trong đó có xử lý percent-encoding ở mức cần thiết, loại bỏ các thành phần đường dẫn đặc biệt và có thể nén các slash liền nhau theo `merge_slashes`). Hai biến thường cần phân biệt:

| Biến | Mô tả |
|---|---|
| `$request_uri` | URI gốc của request bao gồm query string, ví dụ `/api//users?x=1` |
| `$uri` | URI hiện tại đã được Nginx chuẩn hóa hoặc thay đổi trong xử lý; không gồm query string |
| `$args` | Query string hiện tại, không có dấu `?` |
| `$is_args` | Dấu `?` khi query string khác rỗng, nếu không là chuỗi rỗng |

Cấu hình mặc định thông thường có `merge_slashes on;`, giúp nén nhiều dấu `/` liền nhau **khi chuẩn hóa URI để xử lý**. Điều này không có nghĩa `$request_uri` tự thay đổi thành chuỗi đã nén. Nếu ứng dụng backend phân biệt `/a//b` và `/a/b`, cần kiểm tra đường đi proxy và cơ chế URI thực tế thay vì suy luận từ location match.

### 8.2. Dấu slash đôi không phải lúc nào cũng được xử lý giống nhau

Ví dụ:

~~~text
GET /api//users?x=1
~~~

Nginx có thể dùng URI đã nén slash để chọn location, nhưng khi `proxy_pass` không có phần URI và không có xử lý thay đổi URI, upstream có thể nhận URI ở dạng client gửi. Với `proxy_pass` có phần URI, phép thay thế prefix diễn ra theo URI đã chuẩn hóa. Chi tiết phụ thuộc vào cách Nginx đang xử lý request, rewrite và phiên bản.

Điểm thực hành là kiểm thử rõ ràng những request với:

- `/api` và `/api/`;
- `/api//users`;
- `/api/../admin` hoặc các dạng encoded path khi chính sách bảo mật yêu cầu;
- `/api/users?x=1`.

Không dùng kết quả của một lệnh `curl` đơn lẻ để khẳng định mọi backend hoặc mọi client sẽ chuẩn hóa URL giống nhau. Với `curl`, tùy chọn `--path-as-is` hữu ích để thử các URI đặc biệt mà công cụ có thể tự chuẩn hóa trước khi gửi.

## 9. Kiểm thử hành vi bằng nginx và curl

### 9.1. Kiểm tra cấu hình trước khi áp dụng

~~~bash
sudo nginx -t
sudo nginx -T
~~~

- `nginx -t` kiểm tra cú pháp và các tệp tham chiếu cần thiết của cấu hình.
- `nginx -T` in nội dung các tệp cấu hình được đọc, hữu ích khi cần tìm nhiều `location`, regex hoặc `proxy_pass` nằm trong các file `include` khác nhau.

Hai lệnh **không mô phỏng toàn bộ request**, không chứng minh backend đã chạy và không xác nhận URI cuối cùng mà ứng dụng thực sự nhận. Sau khi kiểm tra, reload theo cách quản lý Nginx tại môi trường của bạn, ví dụ:

~~~bash
sudo systemctl reload nginx
~~~

Sau đó xem trạng thái service và log nếu có lỗi. Những câu lệnh này chỉ là hướng dẫn thao tác trên hệ thống Linux dùng systemd, không ngụ ý mọi máy đều có quyền hoặc dùng cùng tên service.

### 9.2. Gửi request tới đúng virtual host

Giả sử cấu hình nghe cổng 8080 trên máy đang test. Gửi header Host để chọn đúng `server`:

~~~bash
curl -i -H 'Host: app.example.test' \
  'http://127.0.0.1:8080/api'

curl -i -H 'Host: app.example.test' \
  'http://127.0.0.1:8080/api/?x=1'

curl -i -H 'Host: app.example.test' \
  'http://127.0.0.1:8080/api/users?x=1'

curl -i -H 'Host: app.example.test' \
  'http://127.0.0.1:8080/api-v2'
~~~

Lệnh đầu sẽ giúp xem 308 và `Location` theo cấu hình ví dụ ở mục 6. Những lệnh được proxy cần backend thật chạy; nếu backend chưa sẵn sàng có thể trả 502, nhưng đó **không đồng nghĩa** location không được chọn.

Để xem redirect đầu tiên, tránh dùng `-L` ở lần thử đầu. Sau khi xác nhận `Location` đúng, mới dùng `curl -L` trong bài kiểm tra chuỗi redirect để phát hiện vòng lặp.

### 9.3. Kiểm tra phương thức POST và query

~~~bash
curl -i -X POST \
  -H 'Host: app.example.test' \
  -H 'Content-Type: application/json' \
  --data '{"name":"Lan"}' \
  'http://127.0.0.1:8080/api?source=lab'
~~~

Nếu exact location trả 308, response dự kiến là redirect đến `/api/?source=lab`. Lệnh trên **chưa tự chứng minh body đi tới backend**. Để kiểm tra redirect với POST trên client hỗ trợ, phải cấu hình client theo redirect và xem backend log đã nhận đúng method/body hay chưa. Với POST có tác động ghi dữ liệu, thực hiện trên môi trường staging hoặc backend mô phỏng thích hợp để tránh lặp thao tác.

### 9.4. Thử slash kép và đường dẫn đặc biệt

~~~bash
curl --path-as-is -i \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:8080/api//users?x=1'
~~~

So sánh phản hồi/log với `/api/users?x=1`. Nếu backend có endpoint echo path, dùng nó để biết thực sự đã nhận URI nào. Nếu không có endpoint như vậy, quan sát log backend hoặc tạo service thử nghiệm có log request path.

### 9.5. Ghi log để đối chiếu URI và response

Một log format cho môi trường thử nghiệm:

~~~nginx
http {
    log_format route_debug
        'host=$host raw="$request_uri" normalized="$uri" '
        'status=$status upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'location="$sent_http_location" rt=$request_time';

    access_log /var/log/nginx/route-debug.log route_debug;

    # Chèn server/upstream tại đây hoặc include đúng tệp tương ứng.
}
~~~

**Không chèn khối `http` thứ hai vào trong `http` sẵn có**; ví dụ chỉ minh họa vị trí đặt `log_format` và `access_log`.

- `raw` cho biết URI client gửi.
- `normalized` cho biết giá trị hiện tại của `$uri` khi ghi log; giá trị này có thể bị thay đổi bởi rewrite/internal redirect.
- `upstream` cho biết địa chỉ backend nếu có proxy.
- `location` ở đây là **header `Location` gửi ra** khi redirect, không phải tên khối `location` đã chọn.

Nginx không tự cung cấp biến log chuẩn để in tên khối location khớp theo cách đơn giản. Muốn phân biệt các route trong staging, có thể tạm đặt header đánh dấu trong những location cụ thể hoặc dùng log ở backend. Không nên để lộ tên route nội bộ qua header debug ở production nếu không cần.

## 10. Ảnh hưởng tới TLS, WebSocket, gRPC, cache và kiểm soát truy cập

### 10.1. TLS/HTTPS và canonical URL

Dấu slash cuối thuộc **URI path**, không phải hostname. Nếu proxy ép HTTPS/host chuẩn, thiết kế redirect có thể đồng thời đổi scheme, host và bổ sung slash:

~~~nginx
location = /api {
    return 308 https://api.example.test/api/$is_args$args;
}
~~~

Nhưng khi Nginx nằm sau CDN/load balancer kết thúc TLS, hãy kiểm tra topology trước khi ép HTTPS ở origin. Nếu edge tiếp tục gửi HTTP tới origin và origin luôn ép redirect vô điều kiện, có thể xảy ra vòng lặp. Dùng host đích cố định hoặc nguồn tin cậy được xác minh; tránh ghép phản hồi redirect từ host do client tùy ý gửi.

### 10.2. WebSocket

Client WebSocket thường cần bắt tay HTTP Upgrade với URL đúng. Một 301/308 bất ngờ từ `/ws` tới `/ws/` có thể không được thư viện tự theo. Nên thống nhất URL client gọi và location đang dùng, chẳng hạn `/ws/`, và cấu hình các header Upgrade/Connection cũng như timeout theo yêu cầu backend. Một số client WebSocket dùng đường dẫn không có slash cuối; khi đó có thể hỗ trợ exact `/ws` mà không redirect hoặc chỉnh URL tại client.

### 10.3. gRPC

Nginx có thể chuyển tiếp gRPC qua `grpc_pass`. Dấu slash cuối trong prefix location cũng liên quan tới tình huống 301 tự động khi thiếu slash. Tuy nhiên, gRPC client không nên được kỳ vọng xử lý 301 như browser. URL gRPC và path phương thức có cấu trúc riêng, nên cần thiết kế route và xác minh request thực tế, thay vì thêm slash một cách cơ học vào đường dẫn RPC.

### 10.4. Cache, rate limit và access control

Nếu `/api` được xử lý bởi exact location còn `/api/` đi vào prefix location, **các chỉ thị cấu hình theo từng location có thể khác nhau**:

- `proxy_cache` và cache key có thể chỉ được áp dụng trong prefix location.
- `limit_req`/`limit_conn` có thể có ngữ cảnh hoặc mức kế thừa khác nhau.
- `allow`/`deny`, `auth_basic`, `auth_request` có thể không áp dụng giống nhau ở exact và prefix location.
- Một request bị redirect ở Nginx không phải lúc nào cũng tới backend hoặc dùng cùng logging/metrics như request được proxy.

Khi phân tách exact và prefix, cần kiểm tra toàn bộ chính sách áp dụng cho cả hai; không được vô tình cho `/api` bỏ qua kiểm soát truy cập dự kiến của `/api/`. Nếu muốn trả 308 và không xử lý dữ liệu, hãy đánh giá liệu redirect ban đầu có cần auth/rate limit riêng và tránh tiết lộ thông tin nội bộ.

Với cache, nếu `proxy_pass` bỏ prefix `/api/` nhưng `proxy_cache_key` lại dùng `$request_uri`, hai request đến cùng endpoint backend có thể tạo cache key khác nhau tùy public path. Đó có thể là đúng hoặc sai theo chính sách; cần thử HIT/MISS và phân vùng nội dung xác thực thật kỹ.

## 11. Những lỗi thường gặp và cách tìm nguyên nhân

| Hiện tượng | Nguyên nhân có khả năng | Hướng kiểm tra |
|---|---|---|
| `/api/users` hoạt động nhưng `/api` trả 301 | Auto redirect của prefix `location /api/` dùng `proxy_pass` | Xem `Location`, đặt exact location nếu cần |
| `/api-v2` đi nhầm backend của `/api` | Prefix `location /api` khớp quá rộng | Chuyển thành `location /api/` và xử lý `= /api` riêng |
| Backend nhận `/users` thay vì `/api/users` | Có dấu `/` sau host trong `proxy_pass` | Xem đúng dòng `proxy_pass` trong `nginx -T` |
| Backend nhận `/v1users` | Thiếu slash cuối ở `proxy_pass http://backend/v1;` | Dùng `/v1/` khi muốn ghép subtree |
| Backend nhận đường dẫn có `//` | Prefix và URI thay thế ghép không tương thích hoặc client gửi slash kép | Xem prefix, `merge_slashes`, request gốc và path upstream |
| `/docs/file.pdf` trả 404 | `root` và `alias` ánh xạ đến đường dẫn khác nhau | Tính đường dẫn thật, kiểm tra permission |
| `/docs` không hoạt động nhưng `/docs/` hoạt động | Không có exact handler, static location không khớp `/docs` | Thêm exact location hoặc chính sách canonical hợp lệ |
| `POST /api` thất bại trong khi `POST /api/` chạy | Client không theo 301 hoặc đổi method | Gọi trực tiếp URI đúng, cân nhắc 308/route riêng |
| Request JSON rơi vào route regex | `location ~ \.json$` được ưu tiên trước prefix thường | Dùng `^~` nếu quy tắc định tuyến cho phép |
| Cache hoặc auth khác nhau giữa hai URL | Exact/prefix có cấu hình policy khác nhau | Kiểm tra inheritance và mọi location liên quan |
| `nginx -t` thành công nhưng route sai | Cấu hình hợp lệ về cú pháp nhưng sai URI mapping | Dùng `curl`, log upstream và kiểm thử theo ma trận |

Nếu thấy 301 từ `/api` nhưng không có lệnh `return 301` nào trong file, hãy nhớ **cơ chế auto redirect của prefix location có proxy_pass**. Nếu thấy 404 ở backend, so sánh ngay URL public và URI backend thực sự nhận để phân biệt lỗi chọn location với lỗi ghép `proxy_pass`.

## 12. Bài tập thực hành và đáp án gợi ý

### Bài 1 — Khớp prefix

Cho:

~~~nginx
location /admin {
    return 200 "A";
}

location /admin/ {
    return 200 "B";
}

location = /admin {
    return 200 "C";
}
~~~

Hãy xác định kết quả cho `/admin`, `/admin/`, `/admin/users` và `/administrator`, giả sử không có regex location can thiệp.

**Đáp án gợi ý:**

- `/admin` → exact location trả `C`.
- `/admin/` và `/admin/users` → prefix `/admin/` dài hơn, trả `B`.
- `/administrator` → prefix `/admin`, trả `A`. Điều này cho thấy `location /admin` có thể quá rộng nếu dùng cho kiểm soát truy cập.

### Bài 2 — Dự đoán URI upstream

Cho hai phương án:

~~~nginx
location /catalog/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

~~~nginx
location /catalog/ {
    proxy_pass http://127.0.0.1:9000/;
}
~~~

Client gọi `GET /catalog/items?page=2`. Backend nhận URI nào?

**Đáp án gợi ý:** Phương án một gửi `/catalog/items?page=2`, phương án hai gửi `/items?page=2` trong trường hợp đơn giản không rewrite. Hai đoạn là hai phương án riêng, không được khai báo trùng nhau trong cùng server.

### Bài 3 — Nhận diện lỗi slash trong URI thay thế

~~~nginx
location /old/ {
    proxy_pass http://127.0.0.1:9000/new;
}
~~~

Client gọi `/old/data`. Đường dẫn có thể đi tới backend là gì?

**Đáp án gợi ý:** `/newdata`, do `/new` thay thế `/old/` và phần còn lại là `data`. Nếu muốn `/new/data` thì cấu hình thành `proxy_pass http://127.0.0.1:9000/new/;`.

### Bài 4 — Chọn cách xử lý POST

Client gửi `POST /orders` nhưng Nginx có `location /orders/` sử dụng `proxy_pass`, gây 301 đến `/orders/`. Có nên chỉ dựa vào redirect hay không?

**Đáp án gợi ý:** Không nên mặc định client API sẽ theo 301 và giữ method/body. Có thể cập nhật URL client; xử lý `= /orders` riêng; hoặc trả 308 khi thực sự muốn redirect vĩnh viễn và có thử nghiệm tương thích. Cần đảm bảo cả hai route không cho phép thực hiện nghiệp vụ ngoài ý muốn hai lần.

### Bài 5 — Tính đường dẫn file

Với `GET /download/manual.pdf`, hãy tính đường dẫn thực trong hai phương án:

~~~nginx
location /download/ {
    root /srv/www;
}
~~~

~~~nginx
location /download/ {
    alias /srv/files/;
}
~~~

**Đáp án gợi ý:** `/srv/www/download/manual.pdf` ở phương án root; `/srv/files/manual.pdf` ở phương án alias.

### Bài 6 — Thiết kế bảng kiểm thử

Hệ thống có public prefix `/api/` nhưng backend chỉ phục vụ `/users` và `/health`, cần giữ POST body, bật TLS, cache cho GET công khai và rate limit cho API.

**Yêu cầu:** Đề xuất ít nhất sáu URI/method phải thử và giải thích cần kiểm tra ở đâu.

**Gợi ý:** Thử `GET /api`, `GET /api/`, `GET /api/users?active=1`, `POST /api/users`, `GET /api-v2`, `GET /api//health`, `GET /API/health` và đường HTTPS cùng hostname/SNI. Quan sát status/Location, URI/method ở backend, cache HIT/MISS, chính sách rate limit, access log và error log. Kiểm tra query string, quyền truy cập và loop từ proxy/app nếu có redirect.

## 13. Tổng kết kỹ thuật

- **`/api` và `/api/` khác nhau**; prefix `location /api` còn bắt cả `/apiv2`, trong khi `location /api/` xác định rõ subtree.
- **Prefix location kết thúc bằng `/` và dùng các chỉ thị upstream như `proxy_pass` có quy tắc tự redirect 301** khi URI thiếu slash. Xử lý exact location nếu cần kiểm soát trạng thái redirect hoặc phương thức HTTP.
- **`proxy_pass http://backend;` giữ prefix** trong tình huống thông dụng; **`proxy_pass http://backend/;` thay prefix location bằng `/`**. Dấu `/` ở phần URI đích phải được thiết kế cẩn thận.
- **`root` ghép root với URI**, còn **`alias` thay prefix location bằng đường dẫn alias**. Trong cấu hình alias prefix kết thúc `/`, alias directory cũng nên kết thúc `/`.
- **Location matching, chuẩn hóa URI, regex, rewrite và proxy_pass** là các bước liên quan nhưng không giống nhau; khi route sai, cần quan sát cả URL public lẫn URI upstream.
- **Với WebSocket, gRPC và API có POST/PUT**, không mặc định mọi client xử lý redirect giống browser. Với cache và kiểm soát truy cập, exact và prefix location phải được rà soát cùng nhau.
- **`nginx -t` chỉ kiểm tra cấu hình; `curl` và log xác nhận hành vi**. Luôn thử đường dẫn có/không slash, query string, method khác GET và những tên gần giống prefix.

Thực hành an toàn nhất là viết rõ route và mapping của từng đường dẫn, kiểm thử bằng request đại diện, rồi mới reload cấu hình trên hệ thống phục vụ thật. Một dấu gạch chéo đúng chỗ giúp tránh lỗi 301 ngoài ý muốn, 404/502 ở backend và khác biệt bảo mật giữa các endpoint.
