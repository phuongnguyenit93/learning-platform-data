# Phân biệt URI, đường dẫn, chuỗi truy vấn và tài nguyên được phục vụ

## 1. Vì sao cần phân biệt bốn khái niệm?

Khi một client gửi yêu cầu đến Nginx, địa chỉ người dùng nhìn thấy, phần đường dẫn Nginx dùng để chọn **location**, chuỗi tham số sau dấu hỏi và đối tượng cuối cùng được phục vụ là những khái niệm có quan hệ nhưng **không đồng nhất**. Nhầm lẫn chúng thường dẫn đến lỗi chọn nhầm location, đọc sai tệp, chuyển tiếp sai API path, tạo khóa cache không phù hợp hoặc xử lý sai tham số truy vấn.

Trong module **NETWORK_PROXY_NGINX**, việc phân biệt những khái niệm này đặc biệt quan trọng khi cấu hình Nginx làm web server hoặc reverse proxy, kết hợp virtual host, location, upstream, cân bằng tải, TLS/HTTPS và các chức năng mở rộng như cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

Xét URL mà người dùng mở trong trình duyệt:

~~~text
https://shop.example.test:443/catalog/items/42?lang=vi&view=full#details
~~~

Một yêu cầu HTTP/1.1 điển hình đến Nginx có thể được biểu diễn như sau:

~~~http
GET /catalog/items/42?lang=vi&view=full HTTP/1.1
Host: shop.example.test
Accept: application/json
~~~

Các phần cần nhận ra:

| Thành phần | Giá trị trong ví dụ | Vai trò |
| --- | --- | --- |
| Scheme | **https** | Chỉ giao thức truy cập, ở đây là HTTPS. |
| Host và port | **shop.example.test:443** | Xác định điểm đích và góp phần chọn virtual host trên Nginx. |
| URI path (đường dẫn URI) | **/catalog/items/42** | Được dùng để so khớp location và có thể ánh xạ đến tệp hoặc route backend. |
| Query string | **lang=vi&view=full** | Dữ liệu bổ sung cho xử lý request; không trực tiếp tham gia chọn location. |
| Fragment | **details** | Được trình duyệt dùng ở phía client; thông thường không được gửi trong request HTTP đến Nginx. |
| Tài nguyên phục vụ | Chưa xác định chỉ từ URL | Có thể là tệp, phản hồi API, nội dung cache, redirect hoặc lỗi. |

**Điểm cốt lõi:** client yêu cầu một **URI**, còn Nginx dựa trên cấu hình và trạng thái thực tế để quyết định cách xử lý. Không thể lấy đường dẫn URI rồi mặc định coi đó là đường dẫn tuyệt đối của một tệp trên máy chủ.

### Kết quả học tập

Sau bài học, bạn có thể:

- Phân biệt URL/URI, URI path, query string, đường dẫn tệp và tài nguyên được phục vụ.
- Sử dụng đúng các biến **$request_uri**, **$uri**, **$args**, **$arg_name** và **$request_filename**.
- Giải thích vì sao query string không quyết định việc chọn location nhưng vẫn ảnh hưởng nội dung trả về.
- Xác định đường dẫn tệp với **root**, **alias**, **index** và **try_files**.
- Dự đoán URI gửi đến upstream với hai dạng **proxy_pass** có và không có phần URI.
- Chẩn đoán request sai route, sai tệp, 404, redirect, lỗi backend hoặc cache key không phù hợp.

## 2. Định nghĩa: URI, URL, path, query và tài nguyên

### 2.1. URL và URI là gì?

**URI** (*Uniform Resource Identifier*) là chuỗi dùng để định danh một tài nguyên theo cú pháp URI. **URL** (*Uniform Resource Locator*) là dạng định danh có thông tin định vị để truy cập tài nguyên, chẳng hạn URL HTTP/HTTPS.

Ví dụ:

~~~text
URL đầy đủ:
https://files.example.test:443/reports/2026/summary.pdf?download=1#page=2

Scheme:          https
Authority:       files.example.test:443
Path:            /reports/2026/summary.pdf
Query:           download=1
Fragment:        page=2
~~~

Trong request HTTP thông thường đến web server, client gửi phần **đường dẫn + query** làm request target ở dạng origin-form:

~~~http
GET /reports/2026/summary.pdf?download=1 HTTP/1.1
Host: files.example.test
~~~

Nginx không chọn location theo nguyên chuỗi URL đầy đủ trong thanh địa chỉ. Nó chọn **virtual host** dựa trên socket lắng nghe và thông tin tên host thích hợp, rồi xử lý **URI path** để chọn location. Trong HTTP/2/HTTP/3, các thành phần được biểu diễn bằng pseudo-header thay cho request line HTTP/1.1, nhưng sự phân biệt path và query vẫn áp dụng.

**Fragment** như **#page=2** thường không đi đến Nginx; nó được trình duyệt hoặc ứng dụng client sử dụng. Vì vậy bạn không thể dựa vào location hay access log mặc định để xử lý fragment phía client.

### 2.2. URI path không phải đường dẫn hệ thống tệp

So sánh ba chuỗi:

~~~text
URI path client yêu cầu:
  /images/logo.png

Đường dẫn tệp nếu dùng root /srv/www:
  /srv/www/images/logo.png

Đường dẫn tệp nếu dùng alias /srv/shared-images/ tại location /images/:
  /srv/shared-images/logo.png
~~~

Cả hai cấu hình đều có thể tiếp nhận **cùng URI path /images/logo.png** nhưng dẫn đến **hai tệp khác nhau**. Nếu location dùng **proxy_pass**, nó có thể không đọc tệp cục bộ nào cả mà chuyển request tới backend.

Từ “đường dẫn” dễ gây nhầm vì có ít nhất ba loại:

1. **Đường dẫn URI**: phần path trong request, chẳng hạn **/images/logo.png**.
2. **Đường dẫn hệ thống tệp**: vị trí trên ổ đĩa máy chạy Nginx, chẳng hạn **/srv/www/images/logo.png**.
3. **Đường dẫn phía upstream**: path backend nhận được sau khi Nginx chuyển tiếp, có thể là **/api/users** hoặc **/users** tùy **proxy_pass** và rewrite.

### 2.3. Query string là gì?

Query là phần sau dấu **?** trong URL/request target:

~~~text
/products?category=books&sort=price
         |-------------------------|
                   query

URI path: /products
Query:    category=books&sort=price
~~~

Trong nhiều ứng dụng, query được diễn giải như các tham số **key=value** ngăn cách bằng **&**. Đây là cách sử dụng phổ biến, nhưng bản thân query là một chuỗi; việc phân tích thành tham số cụ thể phụ thuộc ứng dụng hoặc module.

Hai request:

~~~http
GET /products?category=books HTTP/1.1
Host: shop.example.test
~~~

~~~http
GET /products?category=games HTTP/1.1
Host: shop.example.test
~~~

có **cùng URI path /products** nên thường chọn cùng location; tuy nhiên, backend có thể trả về hai danh sách sản phẩm khác nhau.

### 2.4. “Tài nguyên được phục vụ” có thể là những gì?

Một URI không nhất thiết đại diện cho một file trên ổ đĩa Nginx:

| Cách xử lý | Ví dụ | Nguồn của response |
| --- | --- | --- |
| File tĩnh | **/assets/app.js** | Tệp do **root** hoặc **alias** ánh xạ. |
| Trang chỉ mục | **/docs/** | Có thể phục vụ **index.html** từ thư mục phù hợp. |
| API động | **/api/users?limit=10** | Backend HTTP xử lý rồi trả JSON. |
| gRPC | Một method gRPC qua HTTP/2 | Backend gRPC được chọn bởi **grpc_pass**. |
| WebSocket | **/ws/chat** sau handshake nâng cấp | Kết nối ứng dụng chạy qua reverse proxy. |
| Phản hồi trực tiếp | **/health** | Nginx dùng **return** để trả nội dung/trạng thái. |
| Redirect | **/old** | Nginx trả **301/302/308** cùng Location header. |
| Cache hit | **/api/catalog** | Nginx có thể trả bản phản hồi từ cache. |
| Lỗi | **/missing** | Nginx trả 404/403/502/504 hoặc error page theo cấu hình. |

**Tài nguyên được phục vụ** là kết quả của quá trình giải quyết request; nó không được xác định chỉ bằng cách nối URL path với thư mục trên máy.

## 3. Các bước Nginx xử lý request

~~~mermaid
flowchart TD
    A["Client gửi request<br/>Host, path và query"]
    B["Chọn virtual host<br/>listen và tên host"]
    C["Chuẩn hóa URI path<br/>để so khớp location"]
    D["Chọn location phù hợp"]
    E{"Location xử lý bằng gì?"}
    F["root / alias / try_files<br/>tìm file hoặc thư mục"]
    G["proxy_pass / grpc_pass<br/>chuyển tiếp upstream"]
    H["return / rewrite / error_page<br/>trả ngay hoặc chuyển xử lý"]
    I["Trả response, ghi log"]
    A --> B --> C --> D --> E
    E --> F --> I
    E --> G --> I
    E --> H
    H -->|response trực tiếp| I
    H -->|internal redirect| D
~~~

Đây là sơ đồ khái niệm. Một request có thể trải qua nhiều lần chọn location khi có **internal redirect** (chuyển hướng nội bộ), chẳng hạn vì **rewrite**, **try_files**, **index** hoặc **error_page**. Việc chọn location ban đầu chưa chắc là nơi response cuối cùng được tạo ra.

Các tầng quyết định có nhiệm vụ khác nhau:

- **Virtual host:** chọn nhóm cấu hình server bằng địa chỉ/cổng, Host và các cơ chế liên quan như SNI khi dùng TLS.
- **Location:** phân loại **URI path** và chọn quy tắc xử lý.
- **Query:** chuyển tiếp sang ứng dụng hoặc được tham khảo qua biến Nginx; tự nó không đổi thứ tự chọn location.
- **Handler:** truy xuất file, phục vụ cache, gọi upstream, trả ngay response hoặc redirect.
- **Response:** nội dung, status và header thực sự được client nhận.

## 4. Các biến Nginx giúp nhìn thấy sự khác biệt

Nginx cung cấp các biến liên quan trực tiếp đến request URI:

| Biến | Chứa gì? | Điểm cần nhớ |
| --- | --- | --- |
| **$request_uri** | URI yêu cầu ban đầu, gồm path và query, ở dạng Nginx nhận được | Giữ URI gốc; có thể khác **$uri** sau xử lý nội bộ. |
| **$uri** | URI path hiện tại đã được Nginx chuẩn hóa | Không chứa query; có thể đổi khi rewrite/internal redirect. |
| **$document_uri** | Giá trị tương đương **$uri** | Tên khác cho URI hiện tại. |
| **$args** | Query string hiện tại, không kèm dấu **?** | Có thể thay đổi nếu cấu hình viết lại tham số. |
| **$query_string** | Tương đương **$args** | Dùng khi cần tham chiếu query hiện tại. |
| **$arg_name** | Giá trị của tham số truy vấn tên **name**, nếu có | Ví dụ **$arg_lang**, **$arg_page**. |
| **$is_args** | Dấu **?** nếu query string hiện tại không rỗng, ngược lại là chuỗi rỗng | Hữu ích khi ghép URI và query trong một số chỉ thị. |
| **$request_filename** | Đường dẫn hệ thống tệp Nginx tính cho request từ **root/alias** và URI hiện tại | Không có nghĩa response nhất định đến từ file đó, đặc biệt khi proxy. |
| **$document_root** | Giá trị root hoặc alias đang áp dụng cho request | Không phải URI path từ client. |

Ví dụ request:

~~~http
GET /products/list?lang=vi&page=2 HTTP/1.1
Host: shop.example.test
~~~

Trước khi rewrite hoặc internal redirect (và giả sử không có khác biệt do chuẩn hóa path), các biến tương ứng:

~~~text
$request_uri   = /products/list?lang=vi&page=2
$uri           = /products/list
$args          = lang=vi&page=2
$arg_lang      = vi
$arg_page      = 2
$is_args       = ?
~~~

**$request_uri** giúp chẩn đoán chuỗi yêu cầu ban đầu; **$uri** dùng để hiểu đường dẫn đang được xử lý; **$args** biểu diễn query hiện tại. Một request có thể giữ nguyên **$request_uri** trong khi **$uri** thay đổi sau rewrite.

Chú ý: **$arg_name** là cách viết quy ước trong tài liệu cho một biến có tên cụ thể; muốn đọc tham số **lang** thì dùng **$arg_lang**, không viết nguyên **$arg_name** với kỳ vọng Nginx tự chọn tham số.

### Ví dụ ghi log để quan sát

~~~nginx
http {
    log_format uri_debug
        'host="$host" request_uri="$request_uri" '
        'uri="$uri" args="$args" status=$status '
        'filename="$request_filename" upstream="$upstream_addr"';

    access_log /var/log/nginx/uri-debug.log uri_debug;

    server {
        listen 8080;
        server_name debug.example.test;

        location = /inspect {
            default_type text/plain;
            return 200 "uri=$uri\nargs=$args\nrequest_uri=$request_uri\n";
        }
    }
}
~~~

Gửi thử:

~~~bash
curl -i -H 'Host: debug.example.test' \
  'http://127.0.0.1:8080/inspect?lang=vi&page=2'
~~~

Location **= /inspect** vẫn được chọn dù request có query string. Giá trị biến được trả về phản ánh request đang xử lý. Endpoint trả thông tin request chỉ nên dùng trong môi trường thử nghiệm; không nên công khai tùy tiện các biến/headers có thể chứa thông tin riêng tư.

## 5. Nginx chuẩn hóa URI path trước khi chọn location

Nginx thực hiện so khớp location dựa trên **URI path đã chuẩn hóa**, thay vì chỉ so khớp nguyên xi tất cả ký tự của **$request_uri**.

Các bước chuẩn hóa liên quan gồm:

- Giải mã một số ký tự có biểu diễn phần trăm **%XX** trong URI.
- Giải quyết những thành phần đường dẫn **.** và **..** theo quy tắc URI.
- Gộp các dấu **/** liên tiếp nếu **merge_slashes** đang bật (mặc định thường bật).

Ví dụ để hình dung:

~~~text
Path trong request:       /docs/./guides/../intro.html
Path chuẩn hóa:           /docs/intro.html

Path trong request:       /api//v1/users
Khi merge_slashes on:    /api/v1/users
~~~

Hai chuỗi path ban đầu nhìn khác nhau có thể được Nginx xử lý thành cùng URI path chuẩn hóa. Điều này quan trọng với regex location, cơ chế phân quyền và ánh xạ tệp. Không nên xây dựng quy tắc bảo mật chỉ bằng cách tìm chuỗi thô trong URL mà bỏ qua chuẩn hóa.

**Query string không tham gia chọn location.** Request **/catalog?id=1** và **/catalog?id=2** có cùng path **/catalog**. Dù vậy, các giá trị query có thể dẫn đến phản hồi khác nhau khi được xử lý bởi Nginx hoặc backend.

Nếu cần kiểm tra chính xác các trường hợp dấu gạch chéo và mã hóa path, hãy dùng công cụ gửi request có thể giữ nguyên đường dẫn. Ví dụ **curl --path-as-is** ngăn curl tự chuẩn hóa một số thành phần path trước khi gửi:

~~~bash
curl --path-as-is -i \
  'http://127.0.0.1:8080/docs/./guides/../intro.html'
~~~

Chỉ nên thử trên môi trường kiểm thử của bạn. Kết quả cuối cùng còn chịu ảnh hưởng cấu hình Nginx và hệ thống tệp.

## 6. Chọn location bằng path, không bằng query

Dưới đây là một server minh họa các loại location:

~~~nginx
server {
    listen 8080;
    server_name routes.example.test;

    location = /health {
        return 200 "health";
    }

    location ^~ /assets/ {
        return 200 "asset path";
    }

    location /api/ {
        return 200 "api path";
    }

    location ~* \.png$ {
        return 200 "image path";
    }

    location / {
        return 200 "default path";
    }
}
~~~

Nginx chọn location ở cùng mức theo thứ tự cơ bản:

1. Nếu tồn tại **exact match** bằng **=**, dùng ngay.
2. Nếu không, tìm **prefix dài nhất** khớp path.
3. Nếu prefix dài nhất có **^~**, dùng prefix đó mà không xét regex ở mức này.
4. Nếu không, thử các location regex theo thứ tự khai báo; regex khớp đầu tiên được dùng.
5. Nếu không regex nào khớp, dùng prefix dài nhất.

Đối chiếu:

| Request target | Path dùng chọn location | Location thắng | Vì sao? |
| --- | --- | --- | --- |
| **/health?verbose=1** | **/health** | **= /health** | Exact match vẫn đúng khi có query. |
| **/assets/logo.png?v=2** | **/assets/logo.png** | **^~ /assets/** | Prefix ưu tiên, bỏ qua regex ảnh. |
| **/api/users?role=admin** | **/api/users** | **/api/** | Prefix dài nhất; query không thay location. |
| **/api/avatar.png?size=64** | **/api/avatar.png** | **~* \.png$** | Regex ảnh khớp và /api/ không dùng ^~. |
| **/unknown?x=1** | **/unknown** | **/** | Prefix dự phòng. |

Đây là thuật toán cho các location cùng mức. Nginx cũng hỗ trợ location lồng nhau có giới hạn và named location như **@backend** để chuyển hướng nội bộ, có quy tắc bổ sung. Không cần sử dụng các tính năng đó để hiểu khác biệt giữa path và query.

### Trường hợp dễ nhầm: /api và /api/

**location /api/** chỉ khớp URI path có prefix **/api/**, không phải mọi chuỗi bắt đầu bằng **/api** như **/apix**. Đặc biệt, với một số chỉ thị chuyển tiếp như **proxy_pass** trong location prefix kết thúc bằng dấu **/**, Nginx có thể tự redirect request **/api** sang **/api/** bằng status 301. Nếu cần xử lý riêng **/api**, hãy khai báo exact location rõ ràng:

~~~nginx
location = /api {
    return 301 /api/;
}

location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
~~~

Cách viết explicit giúp người đọc cấu hình hiểu kỳ vọng và thuận tiện kiểm thử.

## 7. root và alias: cùng URI path, đường dẫn tệp khác nhau

Khi Nginx phục vụ nội dung tĩnh, location có thể dùng **root** hoặc **alias** để ánh xạ URI path sang đường dẫn trên ổ đĩa.

### 7.1. root: nối root với toàn bộ URI path

~~~nginx
server {
    listen 8080;
    server_name files.example.test;

    root /srv/www;

    location /docs/ {
        try_files $uri $uri/ =404;
    }
}
~~~

Với request:

~~~text
GET /docs/guide.pdf?download=1
~~~

Nginx dùng path **/docs/guide.pdf** để tìm file:

~~~text
root:             /srv/www
URI path:         /docs/guide.pdf
File dự kiến:     /srv/www/docs/guide.pdf
Query:            download=1
~~~

**Query không được ghép vào tên tệp**. Nginx không tìm tệp tên **guide.pdf?download=1**. Query có thể ảnh hưởng response qua những quy tắc khác, nhưng trong ví dụ **root + try_files** này nó không đổi vị trí tệp được tra cứu.

Nếu tệp không tồn tại, **try_files** kết thúc bằng **=404**. Nếu path khớp thư mục và có xử lý index, phản hồi có thể là trang chỉ mục; nếu không có index và danh sách thư mục không được phép, có thể nhận 403. Không nên giả định mọi URI kết thúc bằng **/** đều là một file.

### 7.2. alias: thay phần prefix location bằng đường dẫn khác

~~~nginx
server {
    listen 8080;
    server_name files.example.test;

    location /downloads/ {
        alias /srv/release-files/;
    }
}
~~~

Với request **/downloads/manual.pdf?lang=vi**:

~~~text
Prefix location:  /downloads/
alias:            /srv/release-files/
Phần còn lại:     manual.pdf
File dự kiến:     /srv/release-files/manual.pdf
Query:            lang=vi
~~~

**alias** thay prefix URI path được khớp bởi location, trong khi **root** ghép cả URI path vào thư mục root. Đây là nguồn gốc của nhiều lỗi 404 khi di chuyển thư mục dữ liệu nhưng quên thay cách ánh xạ.

| Cấu hình | Request path | Đường dẫn tệp Nginx tính |
| --- | --- | --- |
| **location /images/ { root /srv/www; }** | /images/logo.png | /srv/www/images/logo.png |
| **location /images/ { alias /srv/shared/; }** | /images/logo.png | /srv/shared/logo.png |
| **location /reports/ { root /data; }** | /reports/2026.pdf | /data/reports/2026.pdf |
| **location /reports/ { alias /data/archive/; }** | /reports/2026.pdf | /data/archive/2026.pdf |

Với prefix location kết thúc bằng **/**, hãy đặt **alias** dạng thư mục cũng kết thúc bằng **/** như ví dụ để tránh ghép path ngoài ý muốn. Khi dùng **alias** trong regex location, cần tuân theo các quy tắc riêng về capture. Không đưa đường dẫn alias từ input tùy ý của client.

### 7.3. index và try_files có thể đổi URI đang xử lý

~~~nginx
server {
    listen 8080;
    root /srv/site;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
~~~

Request **/docs/** có thể đọc **/srv/site/docs/index.html** nếu thư mục và file index tồn tại. Việc chọn tệp index có thể dẫn đến **internal redirect** sang URI **/docs/index.html**, từ đó Nginx có thể tìm location lại. Khi không có index phù hợp và không cho liệt kê thư mục, response thường là 403.

Một mẫu thường dùng cho Single Page Application:

~~~nginx
server {
    listen 8080;
    root /srv/spa;

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

Khi **/dashboard/settings** không tương ứng với tệp/thư mục tồn tại, Nginx có thể chuyển nội bộ sang **/index.html** để phục vụ file của SPA. Client vẫn có thể nhìn thấy URL **/dashboard/settings** trên thanh địa chỉ vì đây là **internal redirect**, không phải HTTP 301/302 gửi cho trình duyệt.

Cấu hình mẫu cần bổ sung tùy ứng dụng: nếu không có file index, nếu có location riêng cho **/index.html**, hoặc nếu frontend/router xử lý khác, kết quả cũng khác.

## 8. Reverse proxy: URI client gọi có thể khác URI backend nhận

Khi dùng **proxy_pass**, “tài nguyên được phục vụ” có thể do backend quyết định, còn Nginx chủ yếu chọn backend, chuyển tiếp request và trả response.

Xét nhóm upstream và hai location:

~~~nginx
http {
    upstream api_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;
        server_name api.example.test;

        # A: proxy_pass KHÔNG chứa phần URI ở cuối.
        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://api_pool;
        }

        # B: proxy_pass CÓ phần URI "/" ở cuối.
        location /gateway/ {
            proxy_set_header Host $host;
            proxy_pass http://api_pool/;
        }
    }
}
~~~

So sánh với các request thông thường, không có rewrite hoặc proxy_pass chứa biến:

| URI client yêu cầu | Location | Cách proxy_pass | URI backend thường nhận |
| --- | --- | --- | --- |
| **/api/users?active=1** | /api/ | Không có URI cuối | **/api/users?active=1** |
| **/api/orders/7** | /api/ | Không có URI cuối | **/api/orders/7** |
| **/gateway/users?active=1** | /gateway/ | Có URI **/** | **/users?active=1** |
| **/gateway/orders/7** | /gateway/ | Có URI **/** | **/orders/7** |

Với **proxy_pass http://api_pool;**, Nginx thường chuyển URI yêu cầu ban đầu nếu URI chưa bị thay đổi. Với **proxy_pass http://api_pool/;** trong prefix location, Nginx thay phần URI chuẩn hóa khớp location bằng **/**, nên **/gateway/users** thành **/users**. Query ban đầu được giữ trong các tình huống điển hình ở bảng.

Đây là lý do một API ứng dụng chỉ định route **/users** có thể trả 404 nếu Nginx gửi **/api/users** do cấu hình proxy_pass thiếu dấu **/** cuối, hoặc ngược lại. Hai kiểu đều hợp lệ; lựa chọn đúng phụ thuộc route backend.

**Lưu ý về các ngoại lệ:** khi có rewrite, biến trong **proxy_pass**, regex location hoặc named location, quy tắc URI chuyển tiếp có thể khác. Với những cấu hình ấy, cần tra cách xử lý phù hợp và kiểm thử request thực tế, thay vì suy luận chỉ từ dấu **/**.

### Ví dụ lỗi thường gặp

Backend khai báo route **GET /users** nhưng Nginx được cấu hình:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
~~~

Client gọi **GET /api/users** thì backend có thể nhận **GET /api/users**, không khớp route. Nếu mục tiêu là bỏ prefix **/api/**, có thể sửa:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000/;
}
~~~

Trường hợp này giúp phân biệt **URI công khai**, **URI nội bộ tại backend** và **route tài nguyên mà ứng dụng thật sự cung cấp**.

## 9. Rewrite và internal redirect: $request_uri khác $uri

**rewrite** có thể thay đổi URI đang được Nginx xử lý. Ví dụ:

~~~nginx
server {
    listen 8080;
    root /srv/www;

    location /legacy/ {
        rewrite ^/legacy/(.*)$ /new/$1 last;
    }

    location /new/ {
        try_files $uri =404;
    }
}
~~~

Client gọi:

~~~http
GET /legacy/help.html?lang=vi HTTP/1.1
Host: docs.example.test
~~~

Diễn biến thông thường:

1. Nginx nhận **$request_uri = /legacy/help.html?lang=vi**.
2. Chọn location **/legacy/** theo path.
3. **rewrite ... last** đổi URI đang xử lý thành **/new/help.html** và khởi động lại quá trình chọn location.
4. Location **/new/** được chọn.
5. Với **root /srv/www**, đường dẫn tệp dự kiến là **/srv/www/new/help.html**.
6. Query **lang=vi** thường được giữ lại nếu rewrite không chỉ định query mới hoặc yêu cầu bỏ query.

Sau rewrite, **$uri** có thể là **/new/help.html**, nhưng **$request_uri** vẫn ghi nhận URI client gửi ban đầu. Phân biệt này rất hữu ích khi đọc log để xác định request đã được xử lý qua những bước nào.

**rewrite ... last** thường bắt đầu lượt tìm location mới; **rewrite ... break** tiếp tục xử lý trong location hiện tại theo các quy tắc của rewrite module. Chọn nhầm cờ có thể khiến Nginx dùng bộ quy tắc file/proxy ngoài dự kiến.

Ví dụ khác với **try_files**:

~~~nginx
server {
    listen 8080;
    root /srv/www;

    location / {
        try_files $uri @application;
    }

    location @application {
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Nếu không có tệp vật lý khớp **$uri**, Nginx chuyển nội bộ đến named location **@application**. Trình duyệt không hề yêu cầu URL chứa **@application**: đây là tên điểm xử lý nội bộ trong cấu hình, không phải phần URI client gửi.

## 10. Query string ảnh hưởng tài nguyên như thế nào?

Query string **không quyết định location**, nhưng có thể ảnh hưởng trực tiếp đến kết quả trả về:

| Request | Location được chọn | Tài nguyên/response có thể khác thế nào? |
| --- | --- | --- |
| **/search?q=nginx** | /search | Backend tìm kiếm từ khóa nginx. |
| **/search?q=linux** | /search | Backend tìm kiếm từ khóa linux. |
| **/products?sort=price** | /products | Backend sắp xếp theo giá. |
| **/products?sort=created_at** | /products | Backend sắp theo thời gian tạo. |
| **/assets/app.js?v=1** | /assets/ | Thường đọc cùng file app.js, nhưng cache/CDN có thể xử lý query khác nhau. |
| **/assets/app.js?v=2** | /assets/ | Cùng file vật lý nếu không có quy tắc khác; có thể là một cache key khác. |

Đối với reverse proxy, query thường được chuyển tiếp theo URI backend nhận, trừ khi Nginx được cấu hình thay hoặc bỏ query. Đối với file tĩnh, query không mặc nhiên là một phần của tên tệp. Tuy vậy, ứng dụng, Nginx cache và các lớp CDN có thể coi hai URL có query khác nhau là hai đối tượng cache khác nhau.

Nginx cung cấp **$arg_q**, **$arg_page** và các biến **$arg_ten_tham_so** để truy xuất tham số ở cấp cấu hình khi cần. Một ví dụ ghi log trong môi trường thử nghiệm:

~~~nginx
http {
    log_format search_debug
        'path="$uri" q="$arg_q" args="$args" status=$status';

    server {
        listen 8080;
        access_log /var/log/nginx/search-debug.log search_debug;

        location = /search {
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Không mặc nhiên ghi mọi query lên hệ thống log lâu dài. Query có thể chứa thông tin riêng tư, session token hoặc giá trị nhạy cảm; cần thiết kế logging theo chính sách dữ liệu của hệ thống.

### Query và cache key

Cache HTTP cần một **cache key** phản ánh những yếu tố làm thay đổi nội dung response. Ví dụ, nếu một API dùng tham số **lang** để chọn ngôn ngữ, cache chung cho mọi query có thể dẫn đến trả nhầm ngôn ngữ.

Khi dùng **proxy_cache**, cần hiểu key mặc định và mọi cấu hình **proxy_cache_key** tùy chỉnh; trong nhiều cấu hình tiêu chuẩn, key xét URI của request gồm query. Nếu tự tạo key chỉ từ **$uri**, các request **/products?lang=vi** và **/products?lang=en** có thể dùng cùng key dù response khác nhau. Ngoài query, các yếu tố như authentication, cookie, header và chính sách bypass cache cũng cần được xem xét.

Chỉ áp dụng cache cho dữ liệu phù hợp; không để phản hồi riêng tư của người dùng rò rỉ sang người khác vì key hoặc policy quá rộng.

## 11. Bài thực hành tổng hợp

Giả sử máy Nginx có cấu trúc file:

~~~text
/srv/www/
└── docs/
    └── guide.html

/srv/releases/
└── app.zip
~~~

Backend HTTP đang nghe tại **127.0.0.1:3000** và hỗ trợ route **/users**.

Cấu hình thử nghiệm:

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format route_debug
        'request="$request" request_uri="$request_uri" '
        'uri="$uri" args="$args" upstream="$upstream_addr" '
        'status=$status';

    server {
        listen 8080;
        server_name lab.example.test;

        root /srv/www;
        access_log /var/log/nginx/route-debug.log route_debug;

        location = /health {
            default_type text/plain;
            return 200 "ok";
        }

        location /docs/ {
            try_files $uri =404;
        }

        location /downloads/ {
            alias /srv/releases/;
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://127.0.0.1:3000/;
        }

        location / {
            return 404;
        }
    }
}
~~~

### 11.1. Dự đoán kết quả trước khi thử

| Request target | Location | Đích xử lý | Tình huống mong đợi |
| --- | --- | --- | --- |
| **/health?details=1** | = /health | Nginx trực tiếp | HTTP 200, nội dung **ok**. |
| **/docs/guide.html?lang=vi** | /docs/ | /srv/www/docs/guide.html | Trả file nếu tồn tại và có quyền đọc. |
| **/docs/missing.html?lang=vi** | /docs/ | /srv/www/docs/missing.html | 404 do **try_files**. |
| **/downloads/app.zip?mirror=1** | /downloads/ | /srv/releases/app.zip | Trả file qua alias nếu tồn tại. |
| **/api/users?active=1** | /api/ | Backend /users?active=1 | Backend trả response tương ứng. |
| **/unknown?x=1** | / | Nginx trực tiếp | HTTP 404. |

Lưu ý bảng giả định backend và các tệp được mô tả tồn tại, Nginx đã nạp thành công cấu hình, không có location khác hay rule access bổ sung. Backend vẫn có thể tự trả lỗi hoặc dữ liệu khác.

### 11.2. Kiểm thử bằng curl

~~~bash
# Kiểm tra cú pháp trước khi áp dụng thay đổi.
sudo nginx -t

# Gửi request qua cùng IP nhưng với Host phù hợp.
curl -i -H 'Host: lab.example.test' \
  'http://127.0.0.1:8080/health?details=1'

curl -i -H 'Host: lab.example.test' \
  'http://127.0.0.1:8080/docs/guide.html?lang=vi'

curl -i -H 'Host: lab.example.test' \
  'http://127.0.0.1:8080/downloads/app.zip?mirror=1'

curl -i -H 'Host: lab.example.test' \
  'http://127.0.0.1:8080/api/users?active=1'
~~~

Với các request đã chạy, đọc access log để đối chiếu **$request_uri**, **$uri**, **$args** và **$upstream_addr**. Ở đường dẫn tĩnh, upstream thường không có giá trị; ở API, upstream cho biết backend đã được dùng.

Để kiểm tra mapping khi không có backend hoặc file, có thể tạm thời chỉ thử các request **/health** và **/unknown**; các nhánh còn lại cần được dựng đúng tài nguyên trong môi trường lab.

### 11.3. Bài tập tự giải thích

1. Vì sao **/health?details=1** vẫn đi vào location **= /health**?
2. Nếu thay **alias /srv/releases/** bằng **root /srv/releases**, request **/downloads/app.zip** sẽ được ánh xạ thành đường dẫn nào?
3. Vì sao query **?lang=vi** không trở thành phần tên file **guide.html**?
4. Nếu đổi **proxy_pass http://127.0.0.1:3000/** thành **proxy_pass http://127.0.0.1:3000**, backend sẽ nhận URI nào cho **/api/users?active=1**?
5. Sau **rewrite ... last**, vì sao **$uri** và **$request_uri** có thể khác nhau?
6. Nếu trang cache phụ thuộc **lang**, điều gì xảy ra khi tự đặt cache key chỉ bằng **$uri**?
7. Vì sao status 404 từ Nginx có thể có nguyên nhân khác với status 404 từ backend?

## 12. Chẩn đoán lỗi thực tế

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh |
| --- | --- | --- |
| URI có query khác nhau nhưng luôn chọn cùng location | Location so khớp **path**, không so khớp query | So **$uri** và **$args** trong log. |
| File tồn tại nhưng Nginx trả 404 | Nhầm **root** và **alias** hoặc đường dẫn tệp khác dự kiến | Đối chiếu mapping với **$request_filename**, quyền file và error log. |
| Truy cập thư mục nhận 403 | Không có index phù hợp và không cho directory listing; cũng có thể do quyền | Kiểm tra **index**, file hiện có, quyền thư mục và error log. |
| API trả 404 dù backend đang chạy | Nginx chuyển URI có hoặc thiếu prefix ngoài kỳ vọng | So sánh hai dạng **proxy_pass**; quan sát request tại backend. |
| **/api** bị redirect đến **/api/** | Hành vi thêm slash với prefix location chuyển tiếp kết thúc bằng **/** | Xem cấu hình location, status và Location header. |
| Request được xử lý bởi location khác dự kiến | Regex, **^~**, exact match, URI chuẩn hóa hoặc internal redirect | Đọc toàn bộ location trong server và thử từng request. |
| Sau rewrite, log hiển thị URI khác request gốc | **$uri** đã thay đổi trong khi **$request_uri** giữ nguyên | Ghi đồng thời cả hai biến. |
| Cache trả nhầm biến thể theo query | Cache key hoặc chính sách cache chưa xét tham số ảnh hưởng response | Kiểm tra **proxy_cache_key**, bypass và cache headers. |
| 502/504 ở đường dẫn API | Backend không sẵn sàng, sai giao thức/cổng hoặc timeout | Xem **$upstream_addr**, **$upstream_status**, error log và kiểm tra backend trực tiếp. |
| Request có **#fragment** nhưng log không ghi fragment | Fragment chỉ được xử lý ở client, không gửi trong request HTTP thông thường | Xem request thật trong công cụ mạng của trình duyệt. |

Lệnh hữu ích cho môi trường đã cài Nginx:

~~~bash
# In cấu hình thực tế và những phần include.
sudo nginx -T

# Kiểm tra cú pháp và một số điều kiện tải cấu hình.
sudo nginx -t

# Quan sát lỗi và đường đi request (đường dẫn tùy cài đặt).
sudo tail -f /var/log/nginx/error.log
sudo tail -f /var/log/nginx/route-debug.log
~~~

**nginx -T** có thể hiển thị dữ liệu cấu hình nhạy cảm; chỉ chia sẻ bản xuất đã được rà soát. Nginx chạy trong container có thể ghi log ra stdout/stderr thay vì file. Không cần bật log toàn bộ query nhạy cảm ở môi trường production chỉ để chẩn đoán một lỗi.

## 13. Những nguyên tắc cần ghi nhớ

- **URI path** dùng để chọn location; **query string** không tham gia thuật toán so khớp location nhưng có thể thay đổi response của ứng dụng hoặc cách cache.
- **$request_uri** biểu diễn URI yêu cầu gốc (path và query); **$uri** là URI path hiện tại đã xử lý/chuẩn hóa; **$args** là query hiện tại.
- **Đường dẫn URI không phải đường dẫn hệ thống tệp.** Với **root**, Nginx ghép root cùng URI path; với **alias**, Nginx thay prefix location bằng đường dẫn alias.
- **Tài nguyên được phục vụ không nhất thiết là file**: nó có thể đến từ backend, cache, response trực tiếp, redirect hoặc error handler.
- **proxy_pass** có hoặc không có phần URI ở cuối có thể khiến backend nhận path khác nhau. Hãy kiểm tra rõ prefix route mà backend mong đợi.
- **rewrite**, **try_files**, **index** và **error_page** có thể gây chuyển hướng nội bộ và thay đổi location/URI hiện tại mà URL trên trình duyệt không đổi.
- Khi có sự cố, hãy lần lượt kiểm tra **Host → path thực tế → location được chọn → URI sau rewrite → mapping file hoặc upstream → status/log**.
