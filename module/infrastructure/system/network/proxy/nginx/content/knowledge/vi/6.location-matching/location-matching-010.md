# Khác biệt giữa URI gốc, URI chuẩn hóa và URI sau chuyển xử lý trong Nginx

## 1. Vì sao một request có thể có nhiều URI?

Trong Nginx, URI mà client **gửi ban đầu**, URI được **chuẩn hóa để so khớp location** và URI **đang được xử lý sau rewrite hoặc chuyển hướng nội bộ** có thể khác nhau. Phân biệt ba trạng thái này giúp tránh cấu hình sai đường dẫn file, chuyển tiếp sai route API, tạo redirect vòng lặp hoặc áp dụng kiểm soát truy cập và cache không đúng nơi.

Đối với module **NETWORK_PROXY_NGINX**, kiến thức này là nền tảng khi thực hành web server, virtual host, location, upstream, cân bằng tải, reverse proxy, TLS/HTTPS và những trường hợp mở rộng như WebSocket, gRPC, cache, logging, rate limiting hay chẩn đoán lỗi trước backend.

Giả sử client yêu cầu:

~~~http
GET /old/../catalog//items/42?lang=vi&view=full HTTP/1.1
Host: shop.example.test
~~~

Có thể hình dung ba trạng thái:

| Trạng thái | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **URI gốc** | **/old/../catalog//items/42?lang=vi&view=full** | Request target mà Nginx đã nhận, gồm đường dẫn và query string. |
| **URI chuẩn hóa** | **/catalog/items/42** | Đường dẫn đã được Nginx chuẩn hóa, dùng trong quá trình so khớp location (giả sử **merge_slashes on**). |
| **URI sau chuyển xử lý** | Ví dụ **/products/42** | Đường dẫn hiện tại nếu cấu hình **rewrite**, **try_files** hoặc cơ chế chuyển hướng nội bộ đưa request sang URI khác. |

**Lưu ý:** ví dụ trên minh họa hành vi phía Nginx khi nhận đúng request target đó; trình duyệt, client hoặc proxy đứng trước có thể chuẩn hóa URL trước khi gửi. Bước thứ ba **chỉ xảy ra nếu cấu hình yêu cầu**. Không phải mọi request đều có rewrite hoặc internal redirect.

Sau bài học, bạn có thể giải thích **$request_uri** khác **$uri** ra sao, dự đoán location được chọn, kiểm soát query string và biết URI nào sẽ tới backend sau **proxy_pass**.

## 2. Từ URL đến các thành phần Nginx đọc

Xem URL đầy đủ:

~~~text
https://api.example.test:443/v1/../catalog//items?id=42&lang=vi#reviews
~~~

Các thành phần:

| Thành phần | Giá trị | Điểm cần nhớ |
| --- | --- | --- |
| Scheme | **https** | Liên quan đến giao thức client sử dụng. |
| Host và port | **api.example.test:443** | Góp phần lựa chọn virtual host cùng socket lắng nghe. |
| Path gốc | **/v1/../catalog//items** | Phần đường dẫn yêu cầu. |
| Query | **id=42&lang=vi** | Tham số yêu cầu; không trực tiếp tham gia so khớp location. |
| Fragment | **reviews** | Được xử lý ở phía client; thông thường không gửi đến Nginx trong HTTP request. |

Trong HTTP/1.1 origin-form, request line thường có **path và query**, không có scheme, host hay fragment:

~~~http
GET /v1/../catalog//items?id=42&lang=vi HTTP/1.1
Host: api.example.test
~~~

Với HTTP/2 hoặc HTTP/3, phần đường dẫn và query thường nằm trong pseudo-header **:path**. Cách truyền trên dây khác nhau nhưng các khái niệm URI gốc, chuẩn hóa và URI hiện tại vẫn có ý nghĩa khi Nginx xử lý.

**Query string không thuộc URI path dùng để chọn location.** Hai request **/catalog/items?id=42** và **/catalog/items?id=43** thường chọn cùng location, nhưng ứng dụng hoặc cache có thể trả về nội dung khác.

## 3. Ba trạng thái URI trong vòng đời request

~~~mermaid
flowchart TD
    A["Client gửi path + query"]
    B["Nginx nhận URI gốc<br/>$request_uri"]
    C["Nginx chuẩn hóa path<br/>$uri ban đầu"]
    D["Chọn virtual host và location"]
    E{"Cấu hình xử lý"}
    F["Không đổi URI<br/>file / proxy / return"]
    G["rewrite / try_files / index<br/>internal redirect"]
    H["URI hiện tại được cập nhật<br/>$uri mới"]
    I["Có thể chọn lại location"]
    J["Trả response hoặc chuyển upstream"]
    A --> B --> C --> D --> E
    E --> F --> J
    E --> G --> H --> I --> D
~~~

**Trạng thái 1 – URI gốc:** Nginx giữ thông tin request target ban đầu. Biến HTTP **$request_uri** mô tả URI yêu cầu ban đầu với các tham số. Trong các tình huống thông thường, rewrite nội bộ không làm thay đổi giá trị này.

**Trạng thái 2 – URI chuẩn hóa:** Nginx chuẩn hóa phần path để phục vụ các thao tác nội bộ, đặc biệt là chọn location. Biến **$uri** (còn có tên **$document_uri**) thể hiện đường dẫn URI *hiện tại* đã được xử lý; ở lần so khớp đầu nó thường tương ứng với đường dẫn đã chuẩn hóa.

**Trạng thái 3 – URI sau chuyển xử lý:** Sau **rewrite**, **try_files**, **index**, **error_page** hoặc những internal redirect khác, **$uri** có thể thay đổi. Một số kiểu chuyển hướng sẽ kích hoạt tìm location lại, một số tiếp tục trong location cũ. URI gửi đến backend có thể còn khác nữa, tùy **proxy_pass** và cấu hình.

Điểm cần phân biệt: **$request_uri** nói về request gốc; **$uri** nói về trạng thái URI hiện tại; **URI mà backend nhận** là kết quả của quy tắc chuyển tiếp. Không có một biến duy nhất luôn thay thế được cả ba ý nghĩa.

## 4. Các biến Nginx quan trọng

| Biến | Nội dung | Có thể thay đổi khi xử lý nội bộ? |
| --- | --- | --- |
| **$request_uri** | URI yêu cầu ban đầu, gồm path và query string. | Thông thường giữ nguyên. |
| **$uri** | URI path đang xử lý, đã chuẩn hóa. | Có thể đổi qua rewrite/internal redirect. |
| **$document_uri** | Tên khác của **$uri**. | Cùng hành vi với **$uri**. |
| **$args** | Query string hiện tại, không gồm dấu **?**. | Có thể đổi nếu cấu hình sửa query. |
| **$query_string** | Tương đương **$args**. | Cùng hành vi với **$args**. |
| **$arg_lang** | Giá trị tham số query tên **lang**, nếu có. | Phụ thuộc query hiện tại. |
| **$is_args** | Dấu **?** khi query hiện tại không rỗng, ngược lại là chuỗi rỗng. | Phụ thuộc query hiện tại. |
| **$request_filename** | Đường dẫn file Nginx tính từ URI hiện tại và root/alias đang áp dụng. | Có thể đổi khi URI/location/root đổi. |
| **$document_root** | Giá trị của root/alias đang áp dụng. | Phụ thuộc cấu hình location hiện tại. |
| **$upstream_addr** | Địa chỉ upstream thực tế được thử khi proxy tới backend. | Chỉ có ý nghĩa khi có hoạt động upstream. |

Giả sử Nginx nhận:

~~~http
GET /catalog/items?id=42&lang=vi HTTP/1.1
Host: api.example.test
~~~

Nếu chưa có rewrite/internal redirect nào làm thay đổi URI hoặc query, các giá trị thường là:

~~~text
$request_uri   /catalog/items?id=42&lang=vi
$uri           /catalog/items
$args          id=42&lang=vi
$arg_lang      vi
$is_args       ?
~~~

Khi rewrite path sang **/products/items** và giữ query:

~~~text
$request_uri   /catalog/items?id=42&lang=vi
$uri           /products/items
$args          id=42&lang=vi
~~~

Không được dùng **$request_uri** để suy ra location *hiện tại* nếu request đã có internal redirect. Ngược lại, nếu cần giữ nguyên URI do client gửi để truy vết, chỉ ghi **$uri** trong access log có thể làm mất bối cảnh ban đầu.

## 5. URI được chuẩn hóa thế nào?

Khi quyết định location, Nginx dùng URI path đã chuẩn hóa. Những thao tác có thể liên quan gồm:

1. Giải mã các chuỗi escape dạng **%XX** trong URI theo quy tắc xử lý.
2. Giải quyết các thành phần đường dẫn **.** và **..**.
3. Nén nhiều dấu **/** liên tiếp thành một dấu khi chỉ thị **merge_slashes** bật (thường là mặc định).

Một số ví dụ minh họa:

| Path Nginx nhận | Path sau chuẩn hóa thường dùng để chọn location | Điều kiện |
| --- | --- | --- |
| **/docs/./intro.html** | **/docs/intro.html** | Xử lý thành phần **.**. |
| **/docs/v1/../intro.html** | **/docs/intro.html** | Xử lý thành phần **..**. |
| **/api//v1///users** | **/api/v1/users** | **merge_slashes on**. |
| **/items/%41BC** | **/items/ABC** | Ký tự **%41** biểu diễn chữ **A**. |
| **/catalog/items?lang=vi** | **/catalog/items** | Query được tách khỏi path khi chọn location. |

Không phải mọi chuỗi mã hóa hoặc request target đều hợp lệ. Nginx có thể từ chối request lỗi cú pháp hoặc bất thường; không nên giả định mọi URL đều được biến đổi theo bảng. Kết quả còn phụ thuộc vào việc client/proxy đã xử lý đường dẫn trước khi Nginx nhận hay chưa.

### 5.1. Tại sao merge_slashes ảnh hưởng đến location?

~~~nginx
http {
    merge_slashes on;

    server {
        listen 8080;

        location /api/ {
            return 200 "api";
        }

        location / {
            return 200 "fallback";
        }
    }
}
~~~

Với **merge_slashes on**, request có path **/api//users** thường được chuẩn hóa thành **/api/users**, rồi khớp **location /api/**. Với các URL có nhiều dấu gạch chéo, đặc biệt khi các location bảo vệ đường dẫn hoặc chuyển tiếp đến backend, cần hiểu rõ quy tắc chuẩn hóa và kiểm tra hành vi thật.

Không nên tắt **merge_slashes** chỉ để “giữ nguyên URL” mà không xem xét ảnh hưởng đến routing, quyền truy cập và upstream. Những trường hợp muốn giữ request target nguyên văn cần thiết kế rõ ở nơi chuyển tiếp và kiểm thử.

### 5.2. Kiểm thử request path chính xác

Một số HTTP client tự loại bỏ **.** và **..** trước khi gửi. Để thử đường dẫn chưa được client chuẩn hóa trên môi trường lab, với curl có thể dùng:

~~~bash
curl --path-as-is -i \
  -H 'Host: demo.example.test' \
  'http://127.0.0.1:8080/docs/./v1/../intro.html'
~~~

**--path-as-is** giúp curl giữ các thành phần path mà nó có thể chuẩn hóa; đây không phải lệnh vô hiệu hóa chuẩn hóa của Nginx. Quan sát request thực tế và log để tránh kết luận từ URL hiển thị trên terminal.

## 6. Location được chọn theo URI path chuẩn hóa

Nginx chọn HTTP **server** từ địa chỉ/cổng lắng nghe và tên host, rồi chọn **location** theo URI path hiện tại. Thuật toán thông dụng ở cùng một mức location:

1. **location = /path** được ưu tiên ngay nếu khớp chính xác.
2. Nếu không, chọn **prefix dài nhất** khớp.
3. Nếu prefix dài nhất có **^~**, không xét regex cùng mức.
4. Nếu không, xét các location regex theo thứ tự khai báo; regex khớp đầu tiên được chọn.
5. Nếu không regex nào khớp, dùng prefix dài nhất.

Ví dụ:

~~~nginx
server {
    listen 8080;
    server_name demo.example.test;

    location = /health {
        return 200 "exact";
    }

    location ^~ /static/ {
        return 200 "static prefix";
    }

    location /api/ {
        return 200 "api prefix";
    }

    location ~* \.png$ {
        return 200 "image regex";
    }

    location / {
        return 200 "fallback";
    }
}
~~~

| Request target | URI path dùng so khớp | Location thắng | Vì sao |
| --- | --- | --- | --- |
| **/health?verbose=1** | /health | **= /health** | Query không tham gia lựa chọn. |
| **/static//logo.png** | /static/logo.png | **^~ /static/** | Đã chuẩn hóa, prefix ưu tiên. |
| **/api/users?page=2** | /api/users | **/api/** | Prefix dài nhất không bị regex khác ghi đè. |
| **/api/photo.png?size=64** | /api/photo.png | **~* \.png$** | Regex khớp và /api/ không có ^~. |
| **/docs/../health** | /health | **= /health** | Thành phần .. đã được xử lý. |

Bảng giả định **merge_slashes on** và các request được gửi nguyên trạng tới Nginx. Các cấu hình location lồng nhau hay named location có những quy tắc bổ sung; không cần chúng để thấy rằng location dựa trên **URI hiện tại đã chuẩn hóa**, không phải nguyên chuỗi **$request_uri**.

## 7. Rewrite thay đổi URI hiện tại và có thể chọn lại location

**rewrite** của module rewrite dùng biểu thức chính quy để thay đổi URI đang xử lý. Hai cờ được dùng phổ biến là:

- **last**: ngừng xử lý tập lệnh rewrite hiện tại và bắt đầu **một lượt tìm location mới** cho URI đã đổi.
- **break**: ngừng xử lý các chỉ thị rewrite thuộc tập hiện tại nhưng **tiếp tục ở cấu hình location đang xử lý**, không kích hoạt lượt tìm location mới chỉ vì cờ này.

### 7.1. rewrite ... last

~~~nginx
server {
    listen 8080;
    server_name demo.example.test;
    root /srv/www;

    location /legacy/ {
        rewrite ^/legacy/(.*)$ /docs/$1 last;
    }

    location /docs/ {
        try_files $uri =404;
    }
}
~~~

Client gửi:

~~~http
GET /legacy/guide.html?lang=vi HTTP/1.1
Host: demo.example.test
~~~

Diễn biến:

1. **$request_uri** giữ **/legacy/guide.html?lang=vi**.
2. **$uri** ban đầu là **/legacy/guide.html**; Nginx chọn location **/legacy/**.
3. Rewrite đổi URI path thành **/docs/guide.html**.
4. Cờ **last** yêu cầu Nginx chọn location lại; location **/docs/** được chọn.
5. Nếu file tồn tại và quyền hợp lệ, **try_files** cho phép phục vụ **/srv/www/docs/guide.html**.
6. Query **lang=vi** thường được giữ lại khi replacement của rewrite không có phần query mới và không yêu cầu bỏ query.

Sau đó:

~~~text
$request_uri = /legacy/guide.html?lang=vi
$uri         = /docs/guide.html
$args        = lang=vi
~~~

Dù client có thể vẫn nhìn thấy URL **/legacy/guide.html?lang=vi**, Nginx đang dùng path mới để tìm file. Đây là **chuyển hướng nội bộ**, khác với redirect 301/302 khiến client gửi request mới.

### 7.2. rewrite ... break

~~~nginx
http {
    upstream app_pool {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;
        server_name demo.example.test;

        location /public-api/ {
            rewrite ^/public-api/(.*)$ /internal/$1 break;

            proxy_set_header Host $host;
            proxy_pass http://app_pool;
        }
    }
}
~~~

Với request **/public-api/users?id=42**, URI hiện tại được đổi thành **/internal/users** nhưng Nginx vẫn tiếp tục xử lý trong location **/public-api/**. Khi **proxy_pass** không chứa phần URI và request URI đã được sửa đổi, Nginx chuyển URI đã thay đổi theo quy tắc proxy. Trong tình huống đơn giản này backend nhận đường dẫn **/internal/users?id=42**.

Nếu thay **break** bằng **last**, Nginx sẽ tìm location mới cho **/internal/users**; khi không có location phù hợp để proxy, request có thể đi nhánh xử lý khác và trả về 404. Đó là lý do lựa chọn **last/break** phải phụ thuộc cả cây location, không chỉ chuỗi thay thế.

### 7.3. Query string trong rewrite

Trong rewrite, replacement có thể chứa dấu **?**:

~~~nginx
location /search-old {
    # Thêm tham số mới. Thông thường query gốc vẫn được nối tiếp.
    rewrite ^/search-old$ /search?source=legacy last;
}
~~~

Client gọi **/search-old?q=nginx** thường tạo URI sau rewrite:

~~~text
Path hiện tại:   /search
Query hiện tại:  source=legacy&q=nginx
URI gốc:         /search-old?q=nginx
~~~

Nếu muốn **không nối query gốc**, đặt dấu **?** cuối replacement:

~~~nginx
location /search-clean {
    rewrite ^/search-clean$ /search?source=clean? last;
}
~~~

Lúc đó query sau rewrite là **source=clean** thay vì tự thêm query của request trước. Đây là cú pháp riêng của chỉ thị rewrite; không nên dùng quy tắc dấu hỏi này tùy tiện cho các chỉ thị khác.

**Điểm kiểm tra:** path và query là hai phần độc lập. Rewrite có thể thay đổi path, query hoặc cả hai, trong khi **$request_uri** vẫn ghi nhận request target ban đầu.

## 8. Chuyển hướng nội bộ từ try_files, index và error_page

Không chỉ **rewrite** mới có thể khiến URI hiện tại đổi và Nginx tìm lại location.

### 8.1. try_files: kiểm tra tệp, sau đó fallback

~~~nginx
server {
    listen 8080;
    root /srv/spa;

    location / {
        try_files $uri $uri/ /index.html?$args;
    }
}
~~~

Nếu client gửi **/dashboard/settings?theme=dark** mà không có file/thư mục tương ứng:

1. Nginx thử tìm tệp theo **$uri** và thư mục theo **$uri/** trong bối cảnh hiện tại.
2. Không tìm thấy, nó thực hiện internal redirect tới URI cuối **/index.html** với query tương ứng được ghi rõ **?$args**.
3. Nginx có thể chọn lại location cho **/index.html** rồi phục vụ **/srv/spa/index.html**.
4. Client vẫn thấy URL ban đầu; routing phía trình duyệt của SPA có thể đọc **/dashboard/settings** để hiển thị trang phù hợp.

Khi log được ghi cuối request, **$request_uri** có thể là **/dashboard/settings?theme=dark**, còn **$uri** có thể là **/index.html**. **try_files** không nhất thiết đổi URI nếu một ứng viên tệp tồn tại: điều quan trọng là phân biệt **tìm tệp trong context hiện tại** với **chuyển hướng tới URI cuối**.

### 8.2. index: đường dẫn thư mục dẫn tới file index

~~~nginx
server {
    listen 8080;
    root /srv/www;
    index index.html;

    location /docs/ {
        # Các chỉ thị xử lý thư mục và file.
    }
}
~~~

Với **GET /docs/**, nếu **/srv/www/docs/index.html** tồn tại, module index có thể tạo internal redirect đến **/docs/index.html**. URI sau đó có thể được so khớp location lại, nên một regex location cho **.html** hoặc location chính xác có thể tham gia xử lý request cuối cùng.

Không nên giả định **/docs/** và **/docs/index.html** luôn được xử lý bởi cùng một location hay cùng chính sách.

### 8.3. error_page: chuyển xử lý khi xuất hiện lỗi

~~~nginx
server {
    listen 8080;
    root /srv/www;

    error_page 404 /errors/not-found.html;

    location /files/ {
        try_files $uri =404;
    }

    location = /errors/not-found.html {
        internal;
    }
}
~~~

Khi **/files/missing.pdf** không tồn tại, Nginx có thể thực hiện internal redirect tới **/errors/not-found.html** để tạo nội dung lỗi. **$request_uri** vẫn biểu diễn URI gốc; **$uri** ở giai đoạn phục vụ error page có thể là URI trang lỗi.

Chỉ thị **internal** hạn chế việc client truy cập trực tiếp location này; nó vẫn cho phép chuyển hướng nội bộ từ error_page hoặc những cơ chế được hỗ trợ. Cấu hình error_page có thể thay đổi cách nội dung hoặc mã trạng thái được trả về tùy cú pháp; ở đây là ví dụ chuyển sang trang lỗi với status 404.

### 8.4. Named location: chuyển nhánh nhưng không đồng nghĩa thay URI path

~~~nginx
http {
    upstream app_pool {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;
        root /srv/www;

        location / {
            try_files $uri @app;
        }

        location @app {
            proxy_pass http://app_pool;
        }
    }
}
~~~

Khi file không tồn tại, **try_files** chuyển xử lý đến named location **@app**. **@app** là tên định tuyến **nội bộ của cấu hình**, không phải URI client gửi. Khác với chuyển hướng tới một URI mới như **/index.html**, chuyển đến named location thường giữ nguyên URI hiện tại và query; điều thay đổi là nhóm chỉ thị xử lý request.

Không dùng **proxy_pass** kèm phần URI thay thế trong named location vì Nginx không có prefix location thông thường để xác định phần cần thay. Ví dụ dùng **proxy_pass http://app_pool;** (không có URI phía sau) phù hợp với mục tiêu giữ request URI.

## 9. URI upstream nhận: một tầng khác với $uri

Nginx có thể chọn đúng location nhưng gửi đến backend một path khác client đã gọi, tùy **proxy_pass**.

~~~nginx
http {
    upstream api_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;

        # Không có phần URI cuối sau tên upstream.
        location /api/ {
            proxy_pass http://api_pool;
        }

        # Có URI "/" ở cuối.
        location /gateway/ {
            proxy_pass http://api_pool/;
        }
    }
}
~~~

Với các request không bị rewrite và location dạng prefix:

| Client gửi | Location | proxy_pass | Backend thường nhận |
| --- | --- | --- | --- |
| **/api/users?active=1** | /api/ | **http://api_pool** | **/api/users?active=1** |
| **/api/v1/orders/7** | /api/ | **http://api_pool** | **/api/v1/orders/7** |
| **/gateway/users?active=1** | /gateway/ | **http://api_pool/** | **/users?active=1** |
| **/gateway/v1/orders/7** | /gateway/ | **http://api_pool/** | **/v1/orders/7** |

**proxy_pass không có phần URI** thường chuyển request URI gốc nếu URI chưa bị sửa đổi. Nếu URI đã được rewrite/internal redirect đổi, Nginx có thể chuyển URI đã đổi dưới dạng chuẩn hóa.

**proxy_pass có phần URI** trong prefix location thay phần URI đã chuẩn hóa khớp location bằng phần URI ở đích proxy_pass. Vì vậy **/gateway/users** thường thành **/users** khi có dấu **/** cuối. Query string được giữ trong những trường hợp thông thường của bảng.

### Trường hợp URI được chuẩn hóa và URI upstream khác nhau

Giả sử client gửi request có path **/gateway//users?lang=vi**, Nginx đã bật **merge_slashes on** và dùng:

~~~nginx
location /gateway/ {
    proxy_pass http://api_pool/;
}
~~~

Nginx có thể so khớp path chuẩn hóa **/gateway/users**, rồi chuyển tiếp **/users?lang=vi** sang backend. Request gốc và đường dẫn backend nhận khác nhau vì **cả chuẩn hóa lẫn thay prefix của proxy_pass** đều đã diễn ra.

Không áp dụng suy luận ở bảng một cách máy móc khi dùng **regex location**, **named location**, **proxy_pass chứa biến** hoặc **rewrite ... break**. Một số trường hợp không được đặt phần URI vào proxy_pass; những trường hợp khác có quy tắc thay URI riêng. Khi backend báo 404, cần quan sát đường dẫn mà backend thật sự nhận trước khi sửa location.

### 9.1. Reverse proxy, WebSocket và gRPC

Nguyên tắc đường dẫn vẫn quan trọng ngoài HTTP API thông thường:

- **WebSocket:** request handshake ban đầu có một URI. Location và proxy_pass quyết định đích của handshake; sau khi nâng cấp kết nối, luồng dữ liệu không còn là chuỗi request HTTP bình thường để Nginx chọn location lại.
- **gRPC:** method được biểu diễn trong **:path** của HTTP/2, ví dụ **/package.Service/Method**. Sai cách chuyển tiếp/định tuyến có thể khiến backend không tìm thấy method, kể cả khi kết nối TLS/HTTP/2 hoạt động.
- **Cache:** nếu key dùng URI gốc, URI hiện tại hoặc URI đã chuyển tiếp một cách không phù hợp, những request đáng lẽ khác nhau có thể dùng chung cache object, hoặc cùng nội dung bị lưu thành nhiều entry.

Đừng mặc định các chỉ thị dành cho HTTP proxy có cách xử lý URI giống hoàn toàn với **grpc_pass**; hãy xem tài liệu module tương ứng khi thiết kế gRPC routing.

## 10. Truy vết bằng log: biết biến nào được đánh giá ở thời điểm nào

Một điểm dễ gây hiểu nhầm: **access log thường được ghi khi request hoàn tất**, nên giá trị **$uri** được ghi có thể đã là URI cuối cùng sau nhiều bước xử lý. Log không nhất thiết tự hiển thị từng bước trung gian.

Ví dụ cấu hình log minh họa:

~~~nginx
http {
    log_format uri_trace
        'host="$host" request="$request" '
        'request_uri="$request_uri" current_uri="$uri" '
        'args="$args" status=$status '
        'upstream="$upstream_addr" upstream_status="$upstream_status" '
        'request_time=$request_time upstream_time="$upstream_response_time"';

    access_log /var/log/nginx/uri-trace.log uri_trace;

    server {
        listen 8080;
        server_name trace.example.test;
        root /srv/www;

        location /old/ {
            rewrite ^/old/(.*)$ /new/$1 last;
        }

        location /new/ {
            try_files $uri =404;
        }
    }
}
~~~

Với **/old/guide.html?lang=vi**, một dòng log sau request có thể cho thấy:

~~~text
request_uri="/old/guide.html?lang=vi"
current_uri="/new/guide.html"
args="lang=vi"
~~~

Chỉ nhìn **current_uri** rất dễ tưởng client đã trực tiếp gọi **/new/guide.html**. Để tái hiện request gốc, cần ghi **$request_uri** hoặc **$request** cùng các thông tin phù hợp.

### 10.1. Lệnh kiểm tra trong môi trường lab

~~~bash
# Kiểm tra cú pháp và tài nguyên cấu hình trước khi reload.
sudo nginx -t

# Xem cấu hình thực sự được tải, gồm các tệp include.
sudo nginx -T

# Sau khi nginx -t thành công, thực hiện reload khi được phép.
sudo nginx -s reload

# Gửi URI để kiểm tra routing.
curl -i -H 'Host: trace.example.test' \
  'http://127.0.0.1:8080/old/guide.html?lang=vi'
~~~

**nginx -T** có thể hiển thị nội dung cấu hình nhạy cảm; chỉ chia sẻ đầu ra đã được rà soát. Các đường dẫn log, quyền sudo và công cụ quản lý dịch vụ khác nhau theo bản phân phối hoặc container.

Nếu cần quan sát quá trình rewrite ở mức chi tiết hơn, trong môi trường thử nghiệm có thể bật log của rewrite module và error log ở mức thích hợp:

~~~nginx
server {
    listen 8080;
    rewrite_log on;
    error_log /var/log/nginx/rewrite-debug.log notice;

    location /old/ {
        rewrite ^/old/(.*)$ /new/$1 last;
    }
}
~~~

Tắt log chi tiết sau khi chẩn đoán để giảm lượng log và tránh giữ thông tin request không cần thiết. Với hệ thống phức tạp, công cụ tracing/metrics ngoài Nginx và access log tại backend cũng giúp xác nhận URI cuối cùng.

## 11. Bảo mật và độ đúng khi URI bị đổi

Sai khác URI không chỉ tạo lỗi 404. Nó còn ảnh hưởng tới các cơ chế bảo mật và tính đúng đắn:

### 11.1. Quy tắc truy cập phải phù hợp với nơi xử lý cuối

Nếu một location dùng **rewrite ... last** sang location khác, request sẽ được xét lại theo cấu hình location được chọn sau đó. Không nên giả định các chỉ thị kiểm soát truy cập đặt ở location đầu vẫn bảo vệ tài nguyên được phục vụ tại location cuối.

Ví dụ cần xem xét:

~~~nginx
server {
    listen 8080;

    location /private-old/ {
        rewrite ^/private-old/(.*)$ /private/$1 last;
    }

    location /private/ {
        auth_basic "Restricted";
        auth_basic_user_file /etc/nginx/.htpasswd;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Trong ví dụ này, chính location **/private/** cần áp dụng bảo vệ phù hợp vì request đã chuyển tới đó. Khi thiết kế **allow/deny**, **auth_basic**, **limit_req**, **limit_conn**, cache và các điều kiện access, cần xét hành vi thực tế của chuỗi rewrite, internal redirect và lựa chọn location.

### 11.2. Tránh giả định path client gửi đã an toàn

Các dạng như **..**, dấu slash lặp lại hoặc ký tự **%XX** có thể khiến path sau chuẩn hóa khác chuỗi thô. Nếu một thành phần khác (backend, WAF, CDN) giải mã/chuẩn hóa theo cách không đồng nhất với Nginx, quy tắc định tuyến và quyền truy cập có thể bị hiểu khác nhau.

Khi phân quyền theo path, cần:

- Xác định URI nào được dùng làm căn cứ kiểm tra và ở lớp nào.
- Bảo đảm chính sách nhất quán giữa reverse proxy và ứng dụng.
- Kiểm thử các biến thể path được mã hóa, dấu slash và các request đi qua rewrite.
- Tránh tự ghép URI từ đầu vào client vào đường dẫn file mà không có quy tắc kiểm soát phù hợp.

### 11.3. Cache key phải phản ánh biến thể của response

Ví dụ request **/items?lang=vi** và **/items?lang=en** có thể chọn cùng location và cùng **$uri = /items**, nhưng trả nội dung theo ngôn ngữ khác. Nếu tự định nghĩa cache key chỉ từ **$uri**, hai request có thể dùng chung object cache không mong muốn.

Khi URI bị rewrite, cần xác định dùng URI gốc, URI sau rewrite hay một định danh logic khác làm cache key theo hành vi thực tế của endpoint. Kiểm tra luôn cookie, authorization, header tạo biến thể và các chính sách bypass/no-store liên quan để không lưu nhầm dữ liệu riêng tư.

## 12. Bài thực hành tổng hợp: theo dấu ba loại URI

Giả sử Nginx đứng trước một backend HTTP ở **127.0.0.1:3000**, phục vụ website và API. Cấu hình thử nghiệm sau đặt trong môi trường được phép thay đổi Nginx:

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format trace_uri
        'request_uri="$request_uri" uri="$uri" '
        'args="$args" upstream="$upstream_addr" status=$status';

    upstream app_pool {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;
        server_name lab.example.test;
        root /srv/lab;
        index index.html;
        access_log /var/log/nginx/trace-uri.log trace_uri;

        # Đổi đường dẫn và tìm location mới.
        location /old/ {
            rewrite ^/old/(.*)$ /docs/$1 last;
        }

        # Đọc tệp trong thư mục docs nếu tồn tại.
        location /docs/ {
            try_files $uri =404;
        }

        # Chuyển hướng tới URI mới khi không có file.
        location /app/ {
            try_files $uri /index.html?$args;
        }

        # Bỏ prefix /api/ trước khi gửi backend.
        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://app_pool/;
        }

        # Dùng location chính xác, không phụ thuộc query.
        location = /health {
            default_type text/plain;
            return 200 "ok";
        }
    }
}
~~~

Giả định **/srv/lab/docs/guide.html** và **/srv/lab/index.html** tồn tại, không có quy tắc location khác ghi đè. Xét kết quả:

| Request gốc | URI path đầu tiên | URI sau xử lý / đích dự kiến | Nguồn response |
| --- | --- | --- | --- |
| **/health?detail=1** | /health | /health | Nginx trả **ok** trực tiếp. |
| **/old/guide.html?lang=vi** | /old/guide.html | **/docs/guide.html** | File **/srv/lab/docs/guide.html** nếu có. |
| **/app/dashboard?theme=dark** | /app/dashboard | **/index.html** | File **/srv/lab/index.html** nếu fallback thành công. |
| **/api/users?active=1** | /api/users | Backend nhận **/users?active=1** | Backend HTTP. |
| **/docs/guide.html?v=2** | /docs/guide.html | /docs/guide.html | File tĩnh trực tiếp. |
| **/docs/missing.html** | /docs/missing.html | Không có file; kết thúc bằng **404** | Nginx trả lỗi. |

Ở request API, URI backend nhận khác URI hiện tại tại Nginx do cách viết **proxy_pass**; bản thân Nginx không nhất thiết cần rewrite để thay prefix. Với các request file, query không trở thành một phần tên tệp.

### 12.1. Kiểm thử

~~~bash
sudo nginx -t

curl -i -H 'Host: lab.example.test' \
  'http://127.0.0.1:8080/health?detail=1'

curl -i -H 'Host: lab.example.test' \
  'http://127.0.0.1:8080/old/guide.html?lang=vi'

curl -i -H 'Host: lab.example.test' \
  'http://127.0.0.1:8080/app/dashboard?theme=dark'

curl -i -H 'Host: lab.example.test' \
  'http://127.0.0.1:8080/api/users?active=1'
~~~

Đối chiếu access log sau khi các request hoàn tất. Nếu một kết quả khác dự đoán, trước tiên kiểm tra **nginx -T** để xác nhận toàn bộ cấu hình, sau đó phân biệt sai location, tệp không tồn tại, quyền truy cập hoặc backend tự trả lỗi. Với gói cài đặt dùng stdout/stderr thay vì file log, hãy đọc log theo cơ chế của hệ thống vận hành.

### 12.2. Câu hỏi tự kiểm tra

1. Vì sao **$request_uri** không luôn bằng **$uri** ngay cả khi chưa rewrite?
2. Vì sao **/health?detail=1** vẫn khớp **location = /health**?
3. Sau **rewrite ... last**, Nginx sẽ tìm lại location trong trường hợp nào?
4. **rewrite ... break** khác **last** thế nào khi location đang có **proxy_pass**?
5. Vì sao **try_files $uri /index.html?$args** có thể khiến **$uri** ở access log là **/index.html**?
6. Khi dùng **proxy_pass http://app_pool/** ở **location /api/**, backend nhận path gì cho **/api/users?active=1**?
7. Khi chuyển đến **location @app**, tên **@app** có trở thành URI client nhìn thấy không?
8. Nếu cache key chỉ chứa **$uri**, request khác nhau ở query có thể gặp vấn đề gì?
9. Nếu rewrite đưa request từ một location có ACL sang location khác, chính sách kiểm soát truy cập nào phải được xem lại?

## 13. Tình huống lỗi thường gặp

| Triệu chứng | Khả năng liên quan URI | Cách xác minh |
| --- | --- | --- |
| Client gọi **/old/** nhưng log ghi **/new/** | **$uri** đã đổi sau rewrite hoặc internal redirect. | Log đồng thời **$request_uri** và **$uri**. |
| Request sai location dù URL trông giống nhau | URI chuẩn hóa khác URI thô, hoặc regex/prefix ưu tiên khác dự kiến. | Kiểm tra **merge_slashes**, regex, exact match và request thật. |
| Backend trả 404 cho **/api/users** | Sai cách giữ/bỏ prefix URI tại **proxy_pass**. | Xem upstream access log và hai dạng proxy_pass có/không có URI. |
| SPA luôn trả index.html | **try_files** fallback đang áp dụng cho nhiều path hơn mong đợi. | Kiểm tra ứng viên file và location chính xác/ưu tiên. |
| Có vòng lặp internal redirect, trả 500 | Rewrite hoặc fallback dẫn lại URI/location cũ liên tiếp. | Xem error log và chuỗi rewrite/try_files/error_page. |
| Query bị nhân đôi hoặc mất | Replacement rewrite thêm/bỏ query ngoài dự kiến. | Xem phần **?** ở rewrite và giá trị **$args**. |
| Quy tắc auth/rate limit không chạy như kỳ vọng | Internal redirect chuyển sang context khác. | Kiểm tra các phase/module và chính sách ở location xử lý cuối. |
| Cache trả sai biến thể nội dung | Key bỏ qua query/header hoặc dùng URI sai giai đoạn. | Kiểm tra cache key, bypass, header và URI thực tế. |
| Tệp báo 404/403 dù path đúng trên máy | **root/alias** hoặc quyền file khác kỳ vọng. | So **$request_filename**, log lỗi và đường dẫn trên ổ đĩa. |
| Thấy URI khác nhau qua Nginx và backend | Nginx đã chuẩn hóa, rewrite hoặc proxy_pass thay prefix. | Ghi request target ở cả proxy và backend để đối chiếu. |

Nginx giới hạn số lần internal redirect để tránh các vòng lặp vô hạn; khi vượt giới hạn, request có thể kết thúc bằng HTTP 500 và error log báo dấu hiệu chu trình chuyển hướng. Không nên tìm cách nâng giới hạn để che một cấu hình rewrite vòng lặp; cần sửa logic chuyển xử lý.

## 14. Kiến thức cần ghi nhớ

- **URI gốc** mô tả request target client đã gửi; **$request_uri** giữ đường dẫn và query ban đầu trong quá trình xử lý thông thường.
- **URI chuẩn hóa** là URI path đã qua giải mã/chuẩn hóa thích hợp để Nginx chọn location. **$uri** biểu diễn URI hiện tại và không chứa query.
- **URI sau chuyển xử lý** có thể được tạo bởi **rewrite**, **try_files**, **index** hoặc **error_page**; **last** và **break** khác nhau ở việc tìm location lại.
- **$args** là query hiện tại; query không tham gia chọn location nhưng có thể ảnh hưởng backend, cache key và nội dung response.
- **URI backend nhận** còn phụ thuộc vào **proxy_pass**, có hoặc không có phần URI, cùng những bước rewrite đã diễn ra.
- Để chẩn đoán, lần theo **request gốc → path chuẩn hóa → location ban đầu → rewrite/internal redirect → location cuối → tệp/upstream → response và log**.
