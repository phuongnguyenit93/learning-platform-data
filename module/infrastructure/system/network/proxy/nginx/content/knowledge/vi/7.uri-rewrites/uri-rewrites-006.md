# Bảo toàn, thay thế và loại bỏ chuỗi truy vấn khi đổi URI

## 1. Bối cảnh và mục tiêu

Một request HTTP thường gồm **đường dẫn** (path) và **chuỗi truy vấn** (query string). Chẳng hạn:

~~~http
GET /legacy/products/42?lang=vi&page=2 HTTP/1.1
Host: app.example.test
~~~

Ở đây:

- Đường dẫn là `/legacy/products/42`.
- Chuỗi truy vấn là `lang=vi&page=2`, nằm sau dấu hỏi `?`.
- Dấu `&` phân tách các cặp tham số theo cách biểu diễn phổ biến; thứ tự, việc lặp tên tham số và phần trăm mã hóa có thể mang ý nghĩa đối với ứng dụng.

Khi Nginx đổi URI từ `/legacy/products/42` thành `/products/42`, hệ thống cần một quyết định cụ thể: **giữ** `lang=vi&page=2`, **ghi đè** bằng chuỗi truy vấn mới hay **xóa** hoàn toàn? Chọn sai có thể làm mất bộ lọc tìm kiếm, khiến cache sinh nhiều biến thể vô ích, thay đổi định tuyến backend hoặc đưa token nhạy cảm sang nơi không dự định.

Bài học thuộc chương **URI và rewrite** của mô-đun **NETWORK_PROXY_NGINX**. Nginx có thể là web server, reverse proxy, điểm kết thúc TLS/HTTPS trước các backend và bộ cân bằng tải qua `upstream`. Việc sửa path và query có thể nằm trong `server`, `location`, trước `proxy_pass`, khi redirect từ virtual host cũ sang mới hoặc khi phục vụ các tuyến cache, WebSocket và gRPC.

Sau bài học, người học có thể:

1. Phân biệt `$request_uri`, `$uri`, `$args`, `$is_args` và cách chúng thay đổi trong xử lý request.
2. Viết `rewrite` để giữ query gốc, thêm tham số mới, thay hoàn toàn query hoặc xóa query.
3. Viết `return` cho HTTP redirect với chính sách query rõ ràng, hiểu khác biệt so với `rewrite`.
4. Phân biệt thay đổi **nội bộ** của Nginx với phản hồi chuyển hướng **3xx** mà client nhìn thấy.
5. Phối hợp URI rewrite với `proxy_pass` và kiểm thử request thực tế, tránh lỗi bảo mật và cache.

## 2. Tách request thành path và query trước khi viết luật

URI trong request thường có dạng:

~~~text
/legacy/products/42?lang=vi&page=2
└────────────────┘ └──────────────┘
       path          query string
~~~

Query string **không bao gồm dấu `?` mở đầu** khi truy cập thông qua biến `$args` của Nginx. Với URI trên:

~~~text
$request_uri = /legacy/products/42?lang=vi&page=2
$uri         = /legacy/products/42
$args        = lang=vi&page=2
$is_args     = ?
~~~

Giả sử một request khác là `/legacy/products/42` không có query:

~~~text
$request_uri = /legacy/products/42
$uri         = /legacy/products/42
$args        = (chuỗi rỗng)
$is_args     = (chuỗi rỗng)
~~~

Bảng tổng hợp các biến:

| Biến | Giá trị/ý nghĩa | Khi nào dùng |
|---|---|---|
| `$request_uri` | Request URI **gốc**, gồm path và query như client gửi | Giữ nguyên URL gốc khi chuyển sang hostname khác; ghi log kiểm tra |
| `$uri` | Path **hiện tại** được Nginx chuẩn hóa và có thể bị đổi sau rewrite/internal redirect; không bao gồm query | Tạo đích từ đường dẫn đã xử lý, kiểm tra path |
| `$document_uri` | Biến tương đương `$uri` | Một số cấu hình hiện có dùng tên này |
| `$args` | Query string **hiện tại**, không có dấu `?`; có thể đổi trong quá trình xử lý | Thêm query hiện hành vào URL đích, logging có kiểm soát |
| `$query_string` | Tương đương `$args` | Dạng tên khác, thường xuất hiện trong cấu hình PHP |
| `$is_args` | Dấu `?` nếu query hiện tại khác rỗng; nếu không là chuỗi rỗng | Ghép URL mà không tạo `?` thừa |
| `$arg_page` | Giá trị của một tham số có tên `page` trong query theo cách Nginx phân tích | Điều kiện hoặc chính sách đơn giản; cần lưu ý lặp tham số và encoding |

Ví dụ ghép đường dẫn cố định với query hiện hành:

~~~nginx
return 302 /products/42$is_args$args;
~~~

Nó tạo `/products/42?lang=vi&page=2` khi query có nội dung và `/products/42` khi query rỗng.

**Chú ý quan trọng:** `$request_uri` giữ URI gốc trong quá trình xử lý request, kể cả khi Nginx đã rewrite nội bộ. Ngược lại, `$uri` và `$args` phản ánh trạng thái đang được xử lý tại thời điểm dùng. Điều này đặc biệt quan trọng nếu một request trải qua nhiều luật rewrite trước khi trả redirect hoặc tới backend.

### 2.1. Tại sao không chỉ nối `$uri?$args`?

Biểu thức sau:

~~~nginx
return 302 /new/$uri?$args;
~~~

có thể tạo path ghép không đúng (vì `$uri` đã bắt đầu bằng `/`) hoặc dấu `?` thừa khi query rỗng. Nếu chỉ muốn giữ query hiện tại trên một đích cố định, sử dụng:

~~~nginx
return 302 /new$is_args$args;
~~~

Nếu muốn giữ nguyên cả path và query gốc khi đổi hostname, dùng:

~~~nginx
return 301 https://canonical.example.test$request_uri;
~~~

Với redirect này, nguồn và đích phải được thiết kế sao cho **không chuyển qua lại gây vòng lặp**; domain đích phải phục vụ HTTPS hợp lệ.

## 3. Hai kiểu đổi URI: rewrite nội bộ và redirect tới client

### 3.1. Rewrite nội bộ

Ví dụ:

~~~nginx
location = /old {
    rewrite ^/old$ /new last;
}
~~~

Với `GET /old?lang=vi`:

~~~text
Client gọi:          /old?lang=vi
Nginx rewrite:       /new?lang=vi
Client vẫn nhìn URL: /old?lang=vi
Location mới:        (không có header Location do luật này)
~~~

`last` dừng đợt xử lý rewrite hiện tại và yêu cầu Nginx tìm lại `location` cho URI mới. Client không được thông báo thay đổi URL; request vẫn là một request trong Nginx.

### 3.2. Redirect bên ngoài

Ví dụ:

~~~nginx
location = /old {
    return 301 /new$is_args$args;
}
~~~

Nginx trả cho client:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new?lang=vi
~~~

Client có thể gửi **request thứ hai** đến `/new?lang=vi` nếu theo redirect. Tùy cấu hình, Nginx có thể tạo URL tuyệt đối trong header `Location` thay vì giữ dạng tương đối; điểm cần quan sát là host, path và query thực tế được trả.

| Thuộc tính | Rewrite nội bộ | Redirect HTTP |
|---|---|---|
| Client có nhìn thấy URL mới không? | Không | Có, qua header `Location` |
| Có bắt buộc client gửi request thứ hai không? | Không | Nếu muốn đến đích, client phải theo redirect |
| Dùng `rewrite ... last` / `break` | Có | Không phải cách chính; dùng `return` hoặc `rewrite ... redirect/permanent` |
| Có nguy cơ thay đổi method khi client theo redirect? | Không vì không có redirect bên ngoài | Có thể, tùy 301/302/307/308 và client |
| Thích hợp cho | Đổi route nội bộ, giữ public URL ổn định | Đổi canonical URL, đổi hostname, HTTPS, di chuyển URL công khai |

Từ đây trở đi, hãy phân biệt rõ **“query mà Nginx gửi tới backend”** và **“query trên URL mà browser được yêu cầu truy cập tiếp”**.

## 4. Cơ chế query của chỉ thị rewrite

Cú pháp thường dùng:

~~~nginx
rewrite regex replacement [flag];
~~~

Ví dụ `regex` khớp URI, `replacement` là đường dẫn mới và `flag` có thể là `last`, `break`, `redirect` hoặc `permanent`. Các flag có nghĩa khác nhau: `last` tìm lại location, `break` ngừng rewrite trong ngữ cảnh hiện tại, `redirect` phát chuyển hướng tạm thời (302), `permanent` phát chuyển hướng vĩnh viễn (301).

Khi `replacement` chứa chuỗi truy vấn mới, Nginx có quy tắc rất dễ bỏ sót: **query gốc thường được nối thêm vào query mới**, trừ khi dùng dấu `?` cuối replacement để chủ động ngăn nối.

### 4.1. Giữ nguyên query gốc

~~~nginx
rewrite ^/old/(.*)$ /new/$1 last;
~~~

Request:

~~~text
/old/item-42?lang=vi&page=2
~~~

Sau rewrite nội bộ:

~~~text
/new/item-42?lang=vi&page=2
~~~

`replacement` không chứa dấu hỏi nên query hiện có được giữ. Phần `$1` là capture từ đường dẫn khớp biểu thức chính quy, không phải biến query. Cần thận trọng với ký tự encoded và những mẫu regex quá rộng khi xây URI từ capture.

### 4.2. Thêm tham số mới và vẫn giữ query gốc

~~~nginx
rewrite ^/old/(.*)$ /new/$1?source=legacy last;
~~~

Request:

~~~text
/old/item-42?lang=vi&page=2
~~~

Sau rewrite nội bộ:

~~~text
/new/item-42?source=legacy&lang=vi&page=2
~~~

Nginx coi `source=legacy` là query mới trong replacement, **sau đó nối** query trước đó vào. Điều này có thể hữu ích khi muốn ghi nhận nguồn migration mà vẫn giữ phân trang/ngôn ngữ.

Nhưng nếu query gốc đã có `source=other`, đích có thể chứa **hai tham số `source`**. Mỗi backend/framework có cách xử lý tham số lặp riêng, vì vậy việc nối tự động cần được kiểm soát, đặc biệt với tham số phân quyền, bộ lọc hoặc cache key.

### 4.3. Thay toàn bộ query bằng tham số mới

Đặt thêm dấu `?` **ở cuối replacement**:

~~~nginx
rewrite ^/old/(.*)$ /new/$1?source=legacy? last;
~~~

Kết quả với request cũ:

~~~text
/old/item-42?lang=vi&page=2
          |
          v
/new/item-42?source=legacy
~~~

Dấu hỏi thứ nhất mở query `source=legacy`. **Dấu hỏi cuối** là cú pháp đặc biệt của chỉ thị `rewrite` để **ngăn việc nối query cũ**; nó không phải một tham số tên rỗng mà bạn cần gửi tới backend.

Đây là mẫu dùng khi muốn **ghi đè** query cũ, chẳng hạn endpoint mới chỉ chấp nhận tham số mới và không được giữ các tham số của URL cũ.

### 4.4. Xóa toàn bộ query

Để giữ path đã đổi nhưng bỏ hoàn toàn query:

~~~nginx
rewrite ^/old/(.*)$ /new/$1? last;
~~~

Ví dụ:

~~~text
/old/item-42?session=demo&lang=vi
          |
          v
/new/item-42
~~~

Dấu hỏi ở cuối replacement **không tạo query rỗng cần được giữ lại**; nó báo Nginx bỏ query hiện có. Dùng mẫu này khi không muốn mang token cũ hoặc tham số không còn hợp lệ sang endpoint mới.

### 4.5. Ma trận dự đoán kết quả

Giả sử client gửi `GET /old/book?id=7&lang=vi`, các luật dưới đều là **phương án riêng biệt**, không đặt đồng thời trong cùng route:

| Luật rewrite | URI nội bộ sau rewrite |
|---|---|
| `rewrite ^/old/(.*)$ /new/$1 last;` | `/new/book?id=7&lang=vi` |
| `rewrite ^/old/(.*)$ /new/$1?source=migration last;` | `/new/book?source=migration&id=7&lang=vi` |
| `rewrite ^/old/(.*)$ /new/$1?source=migration? last;` | `/new/book?source=migration` |
| `rewrite ^/old/(.*)$ /new/$1? last;` | `/new/book` |

Ba thao tác có ý nghĩa khác nhau:

1. **Bảo toàn:** không đặt query mới trong replacement.
2. **Bổ sung:** đặt query mới, để Nginx tự nối query cũ.
3. **Ghi đè hoặc loại bỏ:** đặt dấu `?` cuối replacement để ngăn nối query cũ.

Một lỗi phổ biến là tưởng `?source=migration` luôn **thay** query hiện có. Trên `rewrite`, nếu không có dấu `?` cuối, nó thường **bổ sung** và có thể gây duplicate key.

## 5. Với return, query phải được viết một cách tường minh

`return` được dùng phổ biến cho redirect cố định và trả response ngắn. Khác với `rewrite`, **`return` không có quy tắc tự nối query cũ vào replacement theo cùng cách**. URL trong `return` phải tự chứa query mà bạn muốn phát tới client.

Giả sử client truy cập:

~~~text
/old?lang=vi&page=2
~~~

Các câu lệnh sau là những lựa chọn độc lập:

| Mục tiêu | Lệnh | `Location` dự kiến |
|---|---|---|
| Giữ query trên path mới | `return 302 /new$is_args$args;` | `/new?lang=vi&page=2` |
| Đặt query mới, bỏ query cũ | `return 302 /new?source=migration;` | `/new?source=migration` |
| Xóa query hoàn toàn | `return 302 /new;` | `/new` |
| Giữ nguyên path/query gốc, đổi hostname | `return 301 https://canonical.example.test$request_uri;` | `https://canonical.example.test/old?lang=vi&page=2` |

Lưu ý: ở dòng cuối, đường dẫn vẫn là `/old` vì `$request_uri` chứa **cả URI gốc**. Nếu muốn đổi **vừa hostname vừa path**, phải tạo path mới và ghép phần query phù hợp, ví dụ:

~~~nginx
location = /old {
    return 301 https://canonical.example.test/new$is_args$args;
}
~~~

Nếu query đã bị rewrite nội bộ trước đó, `$args` là query **hiện tại**; `$request_uri` vẫn là URI **ban đầu**. Không nên trộn hai biến mà không xác định thời điểm chúng được đánh giá.

### 5.1. Khi query rỗng và khi query chứa ký tự đặc biệt

Ví dụ:

~~~nginx
return 302 /search$is_args$args;
~~~

Với `/go` không có query, kết quả là `/search`. Với `/go?q=nginx%20proxy&sort=asc`, kết quả có thể là `/search?q=nginx%20proxy&sort=asc` mà không cần tự thêm `?`.

Nếu tự viết `/search?$args`, URL sẽ có dấu `?` ngay cả khi query trống. Phần lớn client xử lý dấu hỏi rỗng theo cách dự đoán được, nhưng dùng `$is_args$args` rõ ý hơn và giảm khác biệt không cần thiết trong cache/log.

Không tự giải mã rồi ghép lại query theo cách cắt chuỗi đơn giản, vì `%26` (ký tự `&` đã percent-encode), `%3F`, dấu cộng, ký tự Unicode và tham số lặp có thể gây khác biệt ngữ nghĩa.

## 6. Ví dụ cấu hình độc lập: cùng một backend, bốn chính sách rewrite

Đây là cấu hình đầy đủ dùng cho phòng lab. Nginx nghe cổng `8080`, backend HTTP dự kiến chạy ở `127.0.0.1:9000` và có chức năng trả/log đường dẫn, query của request để người học kiểm tra.

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream demo_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name rewrite.example.test;

        # 1. Giữ query nguyên trạng.
        location = /keep {
            rewrite ^/keep$ /target last;
        }

        # 2. Bổ sung source=nginx, giữ query gốc.
        location = /append {
            rewrite ^/append$ /target?source=nginx last;
        }

        # 3. Chỉ giữ query mới; loại query gốc.
        location = /replace {
            rewrite ^/replace$ /target?source=nginx? last;
        }

        # 4. Xóa query cũ.
        location = /drop {
            rewrite ^/drop$ /target? last;
        }

        # Những lựa chọn redirect bên ngoài để đối chiếu.
        location = /redirect-keep {
            return 302 /target$is_args$args;
        }

        location = /redirect-replace {
            return 302 /target?source=nginx;
        }

        location = /redirect-drop {
            return 302 /target;
        }

        # Mọi rewrite "last" phía trên tìm lại location này.
        location = /target {
            proxy_pass http://demo_backend;
            proxy_set_header Host $host;

            # Header chỉ phục vụ quan sát trong môi trường học tập.
            proxy_set_header X-Lab-Original-URI $request_uri;
            proxy_set_header X-Lab-Current-URI $uri;
            proxy_set_header X-Lab-Current-Args $args;
        }

        location / {
            return 404;
        }
    }
}
~~~

Giải thích:

- `location =` đảm bảo route khớp **chính xác**, tránh vô tình áp dụng cho `/keep-extra` hoặc `/replace-now`.
- Mỗi `rewrite ... last` thay đổi URI **nội bộ** và yêu cầu chọn lại location; ở đây location cuối là `= /target`.
- Trong `location = /target`, `proxy_pass http://demo_backend;` **không có phần URI**, nên backend nhận path hiện hành của request (trong ví dụ là `/target`) và query sau rewrite.
- Các `return 302` chỉ gửi `Location` cho client; request đầu tiên **không tự đi qua backend**. Client phải theo redirect nếu muốn tới `/target`.
- Các header `X-Lab-*` là công cụ quan sát ở staging. Có thể làm lộ URI/query gốc chứa token hoặc dữ liệu riêng tư nên **loại bỏ trước khi đưa vào production**.

### 6.1. Bảng kết quả dự kiến

Với các request đến cổng 8080:

| Request ban đầu | Hành vi Nginx | URI backend nhận hoặc Location |
|---|---|---|
| `/keep?tag=a` | Rewrite nội bộ | Backend: `/target?tag=a` |
| `/append?tag=a` | Rewrite nội bộ | Backend: `/target?source=nginx&tag=a` |
| `/replace?tag=a` | Rewrite nội bộ | Backend: `/target?source=nginx` |
| `/drop?tag=a` | Rewrite nội bộ | Backend: `/target` |
| `/redirect-keep?tag=a` | HTTP 302 | `Location: /target?tag=a` |
| `/redirect-replace?tag=a` | HTTP 302 | `Location: /target?source=nginx` |
| `/redirect-drop?tag=a` | HTTP 302 | `Location: /target` |

Đây là kết quả **định tuyến/URI**, không phải cam kết response status của backend. Nếu backend ở cổng 9000 không chạy, các request rewrite nội bộ có thể nhận 502 dù Nginx đã rewrite đúng. Ngược lại, request trả redirect 302 ở Nginx có thể thành công mà không cần backend hoạt động.

### 6.2. Kiểm tra bằng curl

Sau khi lắp file cấu hình đúng ngữ cảnh, kiểm tra cú pháp:

~~~bash
nginx -t
nginx -T
~~~

Nếu Nginx quản lý bằng systemd và đã hoàn tất rà soát cấu hình:

~~~bash
sudo systemctl reload nginx
~~~

Thử từng chính sách, giữ đúng Host để chọn virtual host:

~~~bash
curl -i -H 'Host: rewrite.example.test' \
  'http://127.0.0.1:8080/keep?tag=a'

curl -i -H 'Host: rewrite.example.test' \
  'http://127.0.0.1:8080/append?tag=a'

curl -i -H 'Host: rewrite.example.test' \
  'http://127.0.0.1:8080/replace?tag=a'

curl -i -H 'Host: rewrite.example.test' \
  'http://127.0.0.1:8080/drop?tag=a'
~~~

Đối với `return`, không cần backend để kiểm tra header `Location`:

~~~bash
curl -i -H 'Host: rewrite.example.test' \
  'http://127.0.0.1:8080/redirect-keep?tag=a'

curl -i -H 'Host: rewrite.example.test' \
  'http://127.0.0.1:8080/redirect-replace?tag=a'

curl -i -H 'Host: rewrite.example.test' \
  'http://127.0.0.1:8080/redirect-drop?tag=a'
~~~

Mặc định `curl` không theo redirect nếu không thêm `-L`. Việc này rất hữu ích: người học nhìn được status và `Location` của request đầu tiên. Chỉ bật `-L` khi muốn kiểm tra cả chuỗi chuyển hướng; đặt `--max-redirs` để tránh vòng lặp.

Các output mẫu sau chỉ minh họa path/query được giữ; Nginx có thể tạo `Location` tuyệt đối dựa vào cấu hình `absolute_redirect`, `server_name_in_redirect` và `port_in_redirect`.

## 7. Rewrite, proxy_pass và việc đổi URI trước khi tới backend

### 7.1. Dấu / cuối proxy_pass thay path nhưng không mặc nhiên xóa query

Giả sử:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
~~~

Client gọi `/api/users?active=1`. Trong trường hợp prefix location thông thường không có rewrite, Nginx thay prefix `/api/` bằng `/` và chuyển:

~~~text
Public URL: /api/users?active=1
Backend:    /users?active=1
~~~

Dấu `/` cuối URL `proxy_pass` quyết định **cách thay phần path**, không có nghĩa phải bỏ query. Đừng nhầm điều này với dấu hỏi `?` trong replacement của `rewrite`.

Nếu:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

thì proxy không có phần URI; trong trường hợp đơn giản, backend nhận `/api/users?active=1`.

### 7.2. Rewrite thay query rồi proxy

Ví dụ:

~~~nginx
location /catalog/ {
    rewrite ^/catalog/(.*)$ /items/$1?view=compact? break;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Client gọi:

~~~text
/catalog/book?sort=price&page=2
~~~

Luật `rewrite` đổi URI nội bộ và **ghi đè** query:

~~~text
/items/book?view=compact
~~~

`break` dừng xử lý các luật rewrite tại context hiện tại và tiếp tục xử lý request trong location đang dùng; `proxy_pass` ở đây **không chứa phần URI** nên backend nhận URI đã đổi. Đây là một cách rõ ràng để kiểm soát cả path và query trước khi proxy.

**Khác biệt `last`/`break`:**

- `last`: tìm lại location với URI mới. Nếu location khác có rewrite tiếp, có thể xảy ra chuỗi rewrite hoặc vòng lặp.
- `break`: giữ location xử lý hiện tại, không chọn lại location chỉ vì rewrite vừa diễn ra; thích hợp khi muốn tiếp tục thực thi `proxy_pass` của location này.

Khi URI đã thay bằng `rewrite ... break`, phối hợp `proxy_pass` **có phần URI** có những quy tắc đặc biệt: phần URI của `proxy_pass` có thể bị bỏ qua để sử dụng URI đã được rewrite. Tránh dựa vào cách ghép prefix thông thường trong tình huống ấy; nếu chủ đích đã đổi path bằng rewrite, dùng `proxy_pass` không kèm URI và kiểm tra URI thực tế ở backend.

### 7.3. Dùng return khi đích là URL công khai mới

Để chuyển URL cũ sang site HTTPS mới và giữ query:

~~~nginx
location = /old-search {
    return 301 https://www.example.test/search$is_args$args;
}
~~~

Để chuyển nhưng **bỏ query**:

~~~nginx
location = /old-search {
    return 301 https://www.example.test/search;
}
~~~

Để chỉ giữ một query mới:

~~~nginx
location = /old-search {
    return 301 https://www.example.test/search?source=legacy;
}
~~~

Các khối trên là **ba lựa chọn độc lập**; không khai báo ba `location = /old-search` cùng trong một `server`.

Với HTTPS, hostname đích phải có DNS và chứng chỉ hợp lệ. Nếu chuyển host hoặc ép HTTPS ở Nginx nằm sau CDN/load balancer kết thúc TLS, cần hiểu đường đi request để tránh vòng lặp redirect ở edge và origin.

## 8. try_files, internal redirect và chuỗi truy vấn

Bên cạnh `rewrite`, Nginx có thể đổi URI **nội bộ** bằng `try_files`, `index`, `error_page` hoặc một số module. Ví dụ phổ biến khi ứng dụng dùng front controller:

~~~nginx
location / {
    try_files $uri $uri/ /index.php?$query_string;
}
~~~

Ở đây Nginx thử file/thư mục từ URI trước; nếu không tồn tại, nó chuyển nội bộ sang `/index.php` và truyền query hiện có bằng `$query_string`. Khi đã chuyển, ứng dụng có thể dùng query đó để phục vụ nội dung.

Một dạng có query mới:

~~~nginx
location / {
    try_files $uri $uri/ /index.php?route=default&$args;
}
~~~

Dạng này chỉ phù hợp nếu backend hiểu `route=default` và bạn chấp nhận nối query hiện có. Không nên coi chuỗi query ở đích `try_files` có cùng quy tắc dấu `?` đặc biệt của `rewrite`; **mỗi directive có cú pháp và cơ chế riêng**.

Các đoạn trên chỉ mô tả fallback; hệ thống PHP thật cần cấu hình FastCGI đúng và kiểm soát file thực thi. Đừng đưa mọi request tới PHP chỉ dựa vào ví dụ rút gọn, đặc biệt khi có yêu cầu bảo mật upload hoặc directory traversal.

## 9. Truy vấn là dữ liệu ứng dụng, không chỉ là đoạn chuỗi

### 9.1. Tham số lặp và thứ tự tham số

Ví dụ:

~~~text
/search?tag=nginx&tag=proxy&sort=desc
~~~

Ứng dụng A có thể coi hai `tag` là danh sách; ứng dụng B chỉ lấy tag đầu/cuối; bộ lọc WAF và bộ nhớ đệm có thể sử dụng cách diễn giải khác. Khi rewrite:

~~~nginx
rewrite ^/legacy-search$ /search?tag=nginx last;
~~~

request `/legacy-search?tag=proxy` có thể thành `/search?tag=nginx&tag=proxy`. Đây là duplicate key thực sự. Hãy quy định cụ thể:

- Có cho phép một tham số xuất hiện nhiều lần không?
- Nếu không, chọn giá trị nào và ở **tầng nào** xử lý?
- Cache key có phân biệt thứ tự/giá trị lặp không?
- Backend và các tầng xác thực, WAF, CDN có cùng cách diễn giải không?

Nếu cần chuẩn hóa phức tạp, thường nên thực hiện ở ứng dụng hoặc một tầng xử lý URL có parser phù hợp, thay vì cố làm toàn bộ bằng các luật regex ghép chuỗi trong Nginx.

### 9.2. Percent encoding, dấu cộng và query rỗng

Các URL sau có thể khác nhau theo cách diễn giải:

~~~text
/search?q=a+b
/search?q=a%20b
/search?q=a%2Bb
/search?q=a%26b
~~~

Dấu cộng có thể đại diện cho khoảng trắng trong cách xử lý form URL encoded; `%2B` biểu thị dấu cộng theo percent encoding. `%26` là ký tự `&` nằm **trong giá trị tham số**, không phải dấu ngăn cặp tham số. Nếu tự tách query bằng phép cắt chuỗi hoặc giải mã không nhất quán, route và chữ ký có thể thay đổi.

`$args` cung cấp chuỗi truy vấn ở dạng hiện tại trong Nginx; nó **không thay thế một bộ phân tích cú pháp, xác thực và mã hóa URL đầy đủ**.

### 9.3. Xóa query để bảo vệ dữ liệu: đúng mục đích, đúng chỗ

Khi chuyển từ URL cũ chứa `token` sang endpoint công khai, có thể muốn bỏ query:

~~~nginx
location = /legacy-callback {
    return 302 /login;
}
~~~

Điều này ngăn token cũ xuất hiện trong URL đích `/login`; tuy nhiên token có thể **đã có trong request đầu**, log phía Nginx, CDN hoặc Referrer theo điều kiện cụ thể. Xóa query bằng redirect không có nghĩa dữ liệu đó chưa bao giờ được ghi nhận.

Nên thiết kế token trong header/cookie phù hợp hoặc dùng luồng xác thực chuyên dụng khi có thể, cấu hình logging có chủ đích và giới hạn thời gian sống của thông tin nhạy cảm.

### 9.4. Tránh open redirect và host injection

Không dựng URL redirect từ host do client tùy ý cung cấp khi có một tên miền chuẩn cố định:

~~~nginx
# Không nên dùng nếu mục tiêu là chuyển về một host cố định.
return 301 https://$http_host$request_uri;
~~~

Nếu Host header bị kiểm soát hoặc không được lọc đúng, phản hồi có thể chuyển hướng đến hostname không mong muốn. Khi muốn canonicalize, dùng hostname cố định đã xác minh:

~~~nginx
return 301 https://app.example.test$request_uri;
~~~

Mọi luật chuyển hướng còn cần xem vòng lặp: nếu host đích cũng chuyển ngược lại host nguồn, client có thể không bao giờ tới nội dung.

## 10. Tác động tới HTTP method, HTTPS, cache, WebSocket và gRPC

### 10.1. Redirect 301/302 khác rewrite nội bộ đối với POST

`rewrite ... last` hoặc `break` tiếp tục xử lý **cùng một request** trong Nginx; không tự tạo request GET mới ở client. Ngược lại, `return 301` hoặc `return 302` có thể khiến một số client chuyển POST thành GET khi theo redirect.

| Mã redirect | Ngữ nghĩa | Ảnh hưởng tới POST/body |
|---|---|---|
| 301 | Permanent | Một số client đổi POST sang GET |
| 302 | Temporary | Một số client đổi POST sang GET |
| 307 | Temporary | Yêu cầu bảo toàn method và body theo ngữ nghĩa chuẩn |
| 308 | Permanent | Yêu cầu bảo toàn method và body theo ngữ nghĩa chuẩn |

Với API có POST/PUT, đừng mặc định client sẽ tự theo 301/302 mà vẫn giữ payload. Nếu thật sự cần redirect có bảo toàn method, đánh giá 307/308 với client được hỗ trợ; thường đơn giản hơn là cập nhật URL client đến endpoint đúng.

### 10.2. Cache key và query

Giả sử hai request:

~~~text
/items?sort=asc
/items?sort=desc
~~~

Nếu `sort` ảnh hưởng nội dung mà Nginx xóa query trước khi proxy hoặc cache dùng key không phân biệt `sort`, người dùng có thể nhận sai dữ liệu. Ngược lại, giữ các tham số marketing không ảnh hưởng nội dung trong cache key có thể làm giảm hit ratio và tăng dung lượng.

Cần đánh giá đồng thời:

- Query nào ảnh hưởng nội dung backend trả?
- `proxy_cache_key` sử dụng URI/query nào, trước hay sau rewrite?
- Có thông tin cá nhân, session hoặc xác thực nào được cache không?
- CDN và Nginx có cùng chính sách normalize query không?

Trong Nginx, một cấu hình cache key thường gặp dùng `$request_uri` nên bao gồm query gốc, trong khi `$uri$is_args$args` diễn đạt URI và query **hiện tại**. Không nên đổi cache key mà không kiểm thử HIT/MISS, phân vùng người dùng và tính tương thích với response header.

### 10.3. WebSocket và gRPC

WebSocket có handshake và kết nối hai chiều; gRPC có cấu trúc path/phương thức cùng cơ chế HTTP/2 riêng. Một redirect ngoài 301/302 do luật rewrite có thể khiến client không kết nối thành công, ngay cả khi browser GET thông thường hoạt động.

Nếu Nginx làm reverse proxy cho WebSocket/gRPC:

- Ưu tiên cấu hình client gọi trực tiếp đúng path và hostname.
- Dùng rewrite nội bộ hoặc quy tắc định tuyến hỗ trợ giao thức khi cần, nhưng phải kiểm tra method, header, path và timeout.
- Không mặc định việc thêm/xóa query là vô hại với xác thực, routing, tracing hoặc request metadata.
- Với `grpc_pass`, xác minh gRPC method path và status/trailers bằng client gRPC thực thay vì chỉ dùng `curl -I`.

### 10.4. TLS termination và X-Forwarded-Proto

Nếu Nginx đứng sau CDN chấm dứt TLS, Nginx có thể nhìn thấy `$scheme=http` dù client bên ngoài dùng HTTPS. Khi tạo URL redirect, không nên suy luận public scheme chỉ từ `$scheme` nếu topology có nhiều proxy. Đặt quy tắc redirect ở edge hoặc dùng thông tin được truyền qua ranh giới tin cậy rõ ràng. Không tự động tin `X-Forwarded-Proto` từ client bên ngoài.

## 11. Quan sát, chẩn đoán và kiểm thử có hệ thống

### 11.1. Log path và query có kiểm soát

Trong môi trường thử nghiệm, có thể quan sát trước/sau rewrite:

~~~nginx
http {
    log_format uri_lab
        'method=$request_method raw="$request_uri" '
        'current_uri="$uri" args="$args" '
        'status=$status upstream="$upstream_addr" '
        'location="$sent_http_location" rt=$request_time';

    access_log /var/log/nginx/uri-lab.log uri_lab;

    # Khai báo server hoặc include các tệp server tại đây.
}
~~~

Đây là **mẫu cấu trúc** để bổ sung vào `http` hiện có, không chèn `http` lồng vào `http`. Nginx ghi giá trị biến khi log được tạo; `$uri`/`$args` có thể phản ánh trạng thái sau rewrite, còn `$request_uri` vẫn là URI gốc.

**Không sao chép log format chi tiết này nguyên trạng ra production** nếu query có token, email, dữ liệu riêng tư hoặc tham số xác thực. Chỉ thu thập dữ liệu cần thiết, bảo vệ quyền truy cập và giới hạn lưu trữ log.

### 11.2. Kiểm thử theo ma trận

| Nhóm test | Request mẫu | Kết quả cần quan sát |
|---|---|---|
| Không có query | `/keep` | Backend `/target`, không có `?` bất ngờ |
| Giữ query | `/keep?x=1&y=2` | Backend `/target?x=1&y=2` |
| Thêm query | `/append?x=1` | Backend `/target?source=nginx&x=1` |
| Tham số lặp | `/append?source=user` | Backend có thể nhận hai `source` |
| Ghi đè query | `/replace?x=1` | Backend chỉ nhận `source=nginx` |
| Bỏ query | `/drop?x=1` | Backend `/target` |
| Redirect có giữ query | `/redirect-keep?x=1` | HTTP 302, header `Location` chứa `x=1` |
| Redirect bỏ query | `/redirect-drop?x=1` | HTTP 302, `Location` không còn `x=1` |
| Query đã encode | `/keep?q=a%26b` | Backend nhận query biểu diễn phù hợp |
| POST | `POST /redirect-keep?x=1` | Xem client có theo redirect, method/body có bị đổi không |

### 11.3. Khi nginx -t thành công nhưng route sai

`nginx -t` kiểm tra cú pháp, không mô phỏng nội dung backend nhận. Khi thấy lỗi 404/502 hoặc dữ liệu tìm kiếm sai, chẩn đoán theo thứ tự:

1. Chạy `nginx -T` để xác định đúng `server`, `location` và tất cả luật `rewrite`/`return` được nạp; lưu ý đầu ra có thể chứa secret.
2. Gửi request đại diện, không bật `curl -L` ở lần đầu nếu đang điều tra redirect.
3. Đối chiếu `$request_uri` (gốc), `$uri`/`$args` (hiện tại), status và `Location`.
4. Nếu có proxy, xem log backend hoặc endpoint echo để xác định method, path và query **thực sự nhận được**.
5. Kiểm tra cache, auth, rate limit và CDN có làm thay đổi hành vi hay không.
6. Nếu có nhiều rewrite, xem `last`/`break` và thứ tự match của location để phát hiện vòng lặp hoặc ghi đè query ngoài dự kiến.

Trong staging, có thể cân nhắc bật `rewrite_log on;` cùng mức `notice` của `error_log` để quan sát hoạt động rewrite. Chỉ bật có mục tiêu, vì log chi tiết làm tăng dữ liệu và có thể ghi URI nhạy cảm.

### 11.4. Bảng lỗi và hướng sửa

| Hiện tượng | Khả năng | Cách xử lý |
|---|---|---|
| Tham số xuất hiện hai lần | `rewrite` có query mới nhưng không có `?` cuối | Dùng `?` cuối replacement nếu muốn ghi đè |
| Query biến mất | `rewrite ...?` hoặc `return` không ghép `$args` | Chọn chính sách giữ query và sửa rule |
| URL mới có `?` thừa | Ghép `?$args` khi query rỗng | Dùng `$is_args$args` |
| Redirect về đúng host nhưng path cũ | Dùng `$request_uri` khi cần path mới | Ghép path đích cố định + query mong muốn |
| Backend nhận path khác | Dấu `/` của `proxy_pass`, `rewrite`, `last`/`break` | Theo dõi path ở backend và config hiệu lực |
| Request rơi vào location lạ | Prefix/regex/location matching | Dùng `nginx -T` và request path cụ thể |
| Query thay đổi sau internal redirect | Có nhiều pha rewrite hoặc directive khác làm đổi args | Ghi log biến hiện tại và đọc chuỗi xử lý |
| GET chạy nhưng POST lỗi | Client không theo redirect hoặc đổi method | Thử 307/308 hoặc sửa URL client |
| Cache trả dữ liệu sai | Cache key không phản ánh query ảnh hưởng nội dung | Kiểm thử các biến thể query và auth |
| Kết quả sau deploy khác staging | Khác binary/module, CDN, TLS, config include | Đối chiếu môi trường và tiến trình reload |

## 12. Bài tập ứng dụng

### Bài 1 — Giữ query khi đổi đường dẫn

Client gửi `GET /v1/orders?id=10&lang=vi`. Yêu cầu đổi nội bộ sang `/v2/orders?id=10&lang=vi`, không trả 3xx cho client.

**Gợi ý đáp án:**

~~~nginx
rewrite ^/v1/orders$ /v2/orders last;
~~~

Vì replacement không có query mới, query cũ được giữ. Cần có location/backend thích hợp xử lý `/v2/orders`.

### Bài 2 — Bổ sung source và nhận diện duplicate

Client gửi `/old?q=nginx&source=mobile`, rule:

~~~nginx
rewrite ^/old$ /search?source=migration last;
~~~

**Câu hỏi:** query cuối cùng là gì và có rủi ro nào?

**Gợi ý đáp án:** `source=migration&q=nginx&source=mobile`, có hai `source`. Backend có thể hiểu khác nhau tùy parser. Nếu yêu cầu source luôn là migration, dùng dấu `?` cuối replacement và cân nhắc cách giữ lại từng tham số cần thiết ở tầng ứng dụng.

### Bài 3 — Thay toàn bộ query và loại bỏ query

Từ `/legacy/list?page=3&sort=price`, viết hai luật riêng:

1. Sang `/items?view=compact`.
2. Sang `/items` không còn query.

**Gợi ý đáp án:**

~~~nginx
# Phương án 1
rewrite ^/legacy/list$ /items?view=compact? last;

# Phương án 2, dùng thay phương án 1
rewrite ^/legacy/list$ /items? last;
~~~

Đây là hai phương án **loại trừ nhau**; không ghép cùng route. Dấu hỏi cuối replacement quyết định bỏ query gốc.

### Bài 4 — Giữ query trong redirect 301

Người dùng gọi `http://old.example.test/docs/intro?lang=vi`; muốn chuyển tới `https://new.example.test/guide/intro?lang=vi` và trả 301.

**Gợi ý:**

~~~nginx
location = /docs/intro {
    return 301 https://new.example.test/guide/intro$is_args$args;
}
~~~

DNS/TLS của hostname đích cần hoạt động, còn HTTPS ở hostname nguồn (nếu có request HTTPS tới nguồn) cũng cần chứng chỉ phù hợp trước khi trả redirect.

### Bài 5 — Kiểm tra rewrite đi cùng proxy_pass

Cấu hình:

~~~nginx
location /catalog/ {
    rewrite ^/catalog/(.*)$ /items/$1?view=grid? break;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Request `GET /catalog/42?sort=new` sẽ được backend nhận với path và query nào?

**Gợi ý đáp án:** `/items/42?view=grid` trong trường hợp thông thường. `?` cuối đã bỏ `sort=new`; `break` giữ xử lý trong location đang có `proxy_pass`. Nếu backend cần `sort`, phải thiết kế quy tắc khác.

### Bài 6 — Phân tích hai biến query

Trong một chuỗi rewrite, `/old?x=1` được đổi nội bộ thành `/new?y=2`. Một location về sau dùng:

~~~nginx
return 302 https://canonical.example.test$request_uri;
~~~

**Câu hỏi:** `Location` có query `x=1` hay `y=2`?

**Gợi ý đáp án:** `$request_uri` dùng URI gốc, vì vậy URL chứa `/old?x=1`. Nếu muốn URL chuẩn từ URI/query hiện tại, cần tạo URL từ `$uri$is_args$args` hoặc path đích cố định và những biến tương ứng.

### Bài 7 — Thiết kế chính sách API

Một API cũ chấp nhận `/v1/submit?token=...` bằng POST; API mới nhận token qua header và không muốn query được chuyển tiếp. Đề xuất phương án xử lý tại reverse proxy.

**Gợi ý:** Không tự động dùng `301` để chuyển POST và mang query sang host mới. Ưu tiên cập nhật client gọi thẳng endpoint mới, chuyển token sang cơ chế xác thực được backend hỗ trợ và hạn chế log token. Nếu cần chuyển route nội bộ, dùng rewrite xóa query theo chủ đích, đảm bảo backend nhận thông tin xác thực qua kênh mới, thử method/body, chính sách truy cập, cache và logging trước khi triển khai.

## 13. Ghi nhớ

- URI gồm **path** và **query**. `$request_uri` là URI gốc, trong khi `$uri` và `$args` cho biết trạng thái URI/query hiện tại sau các bước xử lý.
- Trong `rewrite`, replacement không có query mới thường **giữ query gốc**; nếu replacement có query mới, query cũ **được nối tiếp** trừ khi replacement kết thúc bằng dấu `?`.
- `rewrite ... /new?fixed=1? last;` **ghi đè query** thành `fixed=1`; `rewrite ... /new? last;` **xóa query**.
- Trong `return`, muốn giữ query cần **ghi rõ** `$is_args$args` hoặc dùng `$request_uri` khi muốn giữ nguyên cả path/query gốc; không chờ Nginx tự nối query cũ.
- `last` tìm lại location, `break` giữ location hiện tại, còn `return`/redirect 3xx làm client gửi request mới nếu theo redirect.
- `proxy_pass` có phần URI thay path theo quy tắc riêng; đừng nhầm dấu `/` ở `proxy_pass` với dấu `?` ở `rewrite`.
- Query có thể chứa dữ liệu nhạy cảm, duplicate key và giá trị đã percent-encode. Phải thống nhất giữa proxy, cache, backend, xác thực và logging.
- Luôn kiểm tra `nginx -t` rồi thử các ca có/không query, query lặp, POST, redirect và URI backend thực nhận; **cú pháp hợp lệ không chứng minh kết quả rewrite đúng**.

Thiết kế rewrite tốt bắt đầu từ bảng ánh xạ **URI trước → URI sau → chính sách query**. Khi từng trường hợp được viết rõ và kiểm chứng bằng request thật, việc đổi route cho virtual host, reverse proxy và backend sẽ dễ vận hành hơn, hạn chế mất tham số hoặc rò rỉ dữ liệu không chủ đích.
