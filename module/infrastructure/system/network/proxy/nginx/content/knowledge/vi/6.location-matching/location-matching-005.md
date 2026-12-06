# Thuật toán lựa chọn location và ảnh hưởng của thứ tự khai báo

Khi Nginx nhận một HTTP request, nó cần biết phải **phục vụ file, chuyển tiếp tới backend, chặn truy cập hay áp dụng chính sách nào**. Những quyết định này thường được đặt trong các khối **location**. Một server block có thể chứa nhiều location khớp cùng một URI, nhưng Nginx không đơn giản sử dụng location được khai báo đầu tiên, cũng không luôn chọn khối có đường dẫn dài nhất.

Điều cốt lõi là hiểu **thuật toán chọn location**: location chính xác (**=**) được ưu tiên tuyệt đối; Nginx ghi nhớ **prefix dài nhất**; dấu **^~** trên prefix được chọn có thể bỏ qua bước tìm regex; nếu không, Nginx thử các location regex (**~**, **~***) theo **thứ tự khai báo**; cuối cùng quay về prefix đã ghi nhớ nếu không có regex phù hợp.

Bài học nằm trong chương **Location** của module **NETWORK_PROXY_NGINX**. Hiểu đúng thuật toán này giúp bạn cấu hình virtual host, reverse proxy, upstream, file tĩnh, cache, TLS/HTTPS ở tầng HTTP, kiểm soát truy cập, rate limit, WebSocket hoặc gRPC mà không để một regex ngoài ý muốn dẫn request vào nhánh xử lý sai. Bạn sẽ tự dự đoán kết quả với từng URI, chạy cấu hình thí nghiệm, quan sát response, và chẩn đoán những lỗi 404, 403 hoặc 502 do chọn nhầm location.

## 1. Location được chọn trong phạm vi nào?

Trước khi chọn location, Nginx đã xác định **server block** cho request dựa trên địa chỉ/cổng listen, tên TLS SNI khi có HTTPS, và tên HTTP Host/:authority. Các location chỉ được xét **trong server block xử lý request**. Việc có location /api/ ở server block khác không khiến request tự chuyển sang virtual host đó.

~~~mermaid
flowchart TD
    C["HTTP request"] --> V["Chọn server block theo listen và tên host"]
    V --> U["Chuẩn hóa URI dùng để so khớp"]
    U --> L["Tìm location phù hợp"]
    L --> A{"Chỉ thị bên trong location"}
    A -->|"root / alias / try_files"| F["File tĩnh hoặc chuyển nội bộ"]
    A -->|"proxy_pass / grpc_pass"| B["Backend / gRPC service"]
    A -->|"return / deny / limit"| R["Trả response hoặc chặn"]
    B --> E["Response từ upstream"]
    F --> E
    R --> E
~~~

Ví dụ, hai request có cùng URI nhưng Host khác nhau có thể được xử lý bởi hai server block:

~~~http
GET /api/orders HTTP/1.1
Host: shop.example.test
~~~

~~~http
GET /api/orders HTTP/1.1
Host: admin.example.test
~~~

Trong mỗi server block, **location dùng URI để chọn nhánh xử lý**. Nó không chọn theo tên miền, phương thức GET/POST, query string hoặc header Accept, trừ khi cấu hình kết hợp thêm các chỉ thị khác. Các yếu tố ấy vẫn có thể ảnh hưởng hành vi **sau khi** location đã được chọn.

## 2. Cú pháp và ý nghĩa của từng loại location

Cú pháp cơ bản:

~~~nginx
location [modifier] uri {
    # Chỉ thị xử lý request
}
~~~

Trong Nginx, modifier quyết định **cách so khớp** và **ưu tiên**:

| Khai báo | Loại | Điều kiện khớp | Vai trò trong thuật toán |
| --- | --- | --- | --- |
| **location = /health** | Exact | URI phải bằng /health | Chọn ngay nếu khớp, không xét prefix/regex nữa |
| **location /api/** | Prefix thường | URI bắt đầu bằng /api/ | Ứng viên; Nginx giữ prefix phù hợp dài nhất |
| **location ^~ /assets/** | Prefix có ^~ | URI bắt đầu bằng /assets/ | Nếu đây là prefix **dài nhất**, bỏ qua regex và dùng prefix này |
| **location ~ \.php$** | Regex phân biệt hoa/thường | URI khớp biểu thức chính quy | Được thử lần lượt theo thứ tự khai báo nếu thuật toán đến bước regex |
| **location ~* \.(png\|jpg)$** | Regex không phân biệt hoa/thường | URI khớp regex không phân biệt chữ hoa | Cùng thứ tự ưu tiên với ~ |
| **location /** | Prefix tổng quát | URI bắt đầu bằng / | Thường là phương án dự phòng khi không có kết quả ưu tiên hơn |
| **location @backend** | Named location | Không chọn bằng URL client | Chỉ dùng làm đích chuyển xử lý nội bộ như try_files hoặc error_page |

**Ví dụ dễ nhớ:**

~~~nginx
location = /health       { return 200 "exact\n"; }
location /api/           { return 200 "api prefix\n"; }
location ^~ /assets/     { return 200 "assets prefix\n"; }
location ~ \.php$        { return 200 "php regex\n"; }
location ~* \.(css|js)$  { return 200 "static regex\n"; }
location /               { return 200 "fallback\n"; }
~~~

Các khối trên là ví dụ đặt **bên trong một server block**. Chúng chỉ mô phỏng cách chọn nhánh bằng return; khi vận hành thật, phần thân có thể chứa proxy_pass, root, try_files, auth_basic, allow/deny, limit_req hoặc chính sách cache.

Ba lưu ý:

1. **location = /api** không tương đương **location /api/**. Dấu **=** yêu cầu trùng URI, còn prefix **/api/** yêu cầu phần đầu của URI có dấu slash sau api.
2. **~** và **~*** đều là regex; **~*** chỉ khác ở việc không phân biệt chữ hoa/thường, không phải một mức ưu tiên mới.
3. **^~** không có nghĩa “luôn thắng tất cả”; nó chỉ chặn việc kiểm tra regex khi chính location **^~** đó là prefix phù hợp dài nhất trong bước tìm prefix.

## 3. Thuật toán chọn location theo từng bước

Giả sử xét các location ngang cấp trong cùng server block; khi có location lồng nhau, cần xét thêm phạm vi và cách tìm ở từng cấp. Với cấu trúc thông dụng không lồng nhau, quy trình là:

1. **Tìm exact:** Nếu URI khớp location **=**, chọn ngay và kết thúc việc tìm location.
2. **Tìm prefix:** So sánh các location prefix, ghi nhớ **prefix khớp dài nhất**. Việc đặt prefix trước hay sau trong file không làm nó ưu tiên hơn prefix dài hơn.
3. **Kiểm tra ^~:** Nếu prefix dài nhất có modifier **^~**, dùng nó và **không thử các regex** ở phạm vi tìm kiếm thông thường đó.
4. **Thử regex theo thứ tự khai báo:** Nếu prefix dài nhất không phải ^~, thử lần lượt các regex **~** và **~***. Chọn **regex đầu tiên khớp**; không tìm regex “dài nhất” hoặc “cụ thể nhất”.
5. **Fallback về prefix:** Nếu không regex nào khớp, chọn prefix dài nhất đã ghi nhớ.

~~~mermaid
flowchart TD
    A["URI của request sau chuẩn hóa"] --> B{"Có location = khớp?"}
    B -->|"Có"| X["Dùng exact location"]
    B -->|"Không"| P["Tìm prefix khớp dài nhất, ghi nhớ"]
    P --> C{"Prefix dài nhất có ^~?"}
    C -->|"Có"| Y["Dùng prefix ^~, bỏ qua regex"]
    C -->|"Không"| G["Thử location regex theo thứ tự khai báo"]
    G --> D{"Có regex khớp?"}
    D -->|"Có"| Z["Dùng regex khớp đầu tiên"]
    D -->|"Không"| W["Dùng prefix dài nhất đã ghi nhớ"]
~~~

**Điểm dễ nhầm:** Nginx không chạy qua các location trong file rồi chọn “khối đầu tiên khớp”. Với prefix, độ dài phần khớp mới là tiêu chí. Với regex, **thứ tự khai báo** mới là tiêu chí giữa những regex phù hợp. Exact thắng ngay; ^~ có tác dụng tại bước kiểm tra prefix dài nhất.

Ví dụ:

~~~nginx
location /               { return 200 "root\n"; }
location /api/           { return 200 "api\n"; }
location /api/internal/  { return 200 "internal\n"; }
~~~

Với **/api/internal/users**, Nginx chọn prefix **/api/internal/**, bất kể nó xuất hiện trước hay sau /api/ trong file. Với **/api/products**, chọn /api/. Với **/contact**, chọn /. Đây là quy tắc **prefix dài nhất**.

## 4. Thứ tự khai báo khi nào quan trọng?

### 4.1. Đảo thứ tự các prefix không làm đổi kết quả

Hai bố cục sau vẫn chọn **/api/private/** cho request **/api/private/orders**, miễn là chúng cùng thuộc server block và cấu hình hợp lệ:

~~~nginx
# Bố cục A
location /api/         { return 200 "public\n"; }
location /api/private/ { return 200 "private\n"; }

# Bố cục B minh họa: hoán đổi thứ tự trong cùng server,
# dùng thay thế bố cục A chứ không đặt đồng thời.
location /api/private/ { return 200 "private\n"; }
location /api/         { return 200 "public\n"; }
~~~

Các location bị lặp ở ví dụ này **chỉ để so sánh hai phương án**, không phải bốn khai báo để dán chung vào một server block. Trong một cấu hình chạy thật, chỉ giữ **một** phiên bản.

### 4.2. Đảo thứ tự regex có thể đổi kết quả

Giả sử một URI khớp đồng thời regex tên API và regex tệp JSON:

~~~nginx
# Phương án A — hai regex đặt trong cùng server block.
location ~ \.json$ {
    return 200 "regex-json\n";
}
location ~ ^/api/ {
    return 200 "regex-api\n";
}
~~~

Với **/api/orders.json**, regex **\.json$** khớp trước nên kết quả là **regex-json**. Nếu đảo lại:

~~~nginx
# Phương án B — sử dụng thay thế phương án A.
location ~ ^/api/ {
    return 200 "regex-api\n";
}
location ~ \.json$ {
    return 200 "regex-json\n";
}
~~~

Cùng request **/api/orders.json** bây giờ vào **regex-api**. Regex được đặt trước sẽ thắng khi **cả hai đều khớp**. Không có quy tắc tự động ưu tiên regex “đặc hiệu” hay biểu thức dài hơn.

### 4.3. Regex có thể thắng prefix thường dù được viết trước hay sau

~~~nginx
location /api/ {
    return 200 "prefix-api\n";
}
location ~* \.js$ {
    return 200 "regex-js\n";
}
~~~

Với **/api/app.js**, prefix **/api/** khớp, nhưng vì không có ^~, Nginx vẫn thử regex; **\.js$** khớp nên chọn **regex-js**. Đặt regex phía trên prefix không làm thay đổi kết quả này. Nếu mục tiêu là mọi URI /api/ đều phải đi backend, cần thiết kế rule để regex không giành request đó, ví dụ dùng prefix **^~ /api/** trong một cấu trúc không có prefix dài hơn can thiệp.

### 4.4. ^~ chỉ có hiệu lực khi là prefix dài nhất

~~~nginx
location ^~ /assets/ {
    return 200 "assets\n";
}
location /assets/previews/ {
    return 200 "previews\n";
}
location ~* \.js$ {
    return 200 "regex-js\n";
}
~~~

- **/assets/main.js**: prefix dài nhất là **^~ /assets/** nên dùng **assets**, không thử regex.
- **/assets/previews/photo.jpg**: prefix dài nhất là **/assets/previews/**; regex \.js$ không khớp nên dùng **previews**.
- **/assets/previews/app.js**: prefix dài nhất là **/assets/previews/** **không có ^~**, vì vậy regex \.js$ vẫn được thử và chọn **regex-js**.

Không thể kết luận rằng “cứ có một ^~ khớp thì mọi regex bị bỏ qua”. Phải tìm **prefix dài nhất** trước. Khi dùng location lồng nhau, còn có các quy tắc xét regex tại từng mức cấu hình, vì vậy nên vẽ hoặc kiểm tra chính cấu trúc đầy đủ thay vì áp dụng máy móc ví dụ ngang cấp.

## 5. Ví dụ thực nghiệm: dự đoán location cho từng URI

Cấu hình sau tạo một server chỉ nghe trên **127.0.0.1:8088**, không phụ thuộc DNS, chứng chỉ hoặc backend. Mỗi location trả về tên của nó, giúp quan sát thuật toán chính xác. Đặt phần dưới vào một file được include **bên trong ngữ cảnh http** của Nginx trên máy thử nghiệm; không đặt một khối http mới nếu file đã được include trong http.

~~~nginx
server {
    listen 127.0.0.1:8088 default_server;
    server_name _;
    default_type text/plain;

    location = /health {
        return 200 "match=exact-health\n";
    }

    location ^~ /assets/ {
        return 200 "match=assets-prefix\n";
    }

    location /api/ {
        return 200 "match=api-prefix\n";
    }

    # Regex 1: được thử trước regex 2 nếu đến bước regex.
    location ~* \.(css|js)$ {
        return 200 "match=regex-static\n";
    }

    # Regex 2: chỉ được chọn khi regex 1 không khớp.
    location ~ ^/api/v[0-9]+/ {
        return 200 "match=regex-api-version\n";
    }

    location / {
        return 200 "match=fallback\n";
    }
}
~~~

Sau khi đưa cấu hình vào môi trường thử nghiệm, kiểm tra rồi reload theo công cụ quản lý phù hợp:

~~~bash
sudo nginx -t
sudo nginx -s reload

curl -sS http://127.0.0.1:8088/health
curl -sS http://127.0.0.1:8088/assets/app.js
curl -sS http://127.0.0.1:8088/api/users
curl -sS http://127.0.0.1:8088/api/v2/users
curl -sS http://127.0.0.1:8088/api/v2/main.js
curl -sS http://127.0.0.1:8088/contact
~~~

Nếu Nginx đang được systemd quản lý và service unit hỗ trợ reload, có thể dùng **systemctl reload nginx** thay vì gửi tín hiệu trực tiếp. Không cần gọi đồng thời hai kiểu reload cho một thay đổi. Những URL trên chỉ hoạt động khi server block thử nghiệm thực sự đang chạy và cổng 8088 không bị chiếm.

| URI client yêu cầu | Location được chọn | Lý do |
| --- | --- | --- |
| **/health** | exact-health | Exact **= /health** thắng ngay |
| **/health?check=1** | exact-health | Query string không tham gia so khớp location |
| **/assets/app.js** | assets-prefix | Prefix dài nhất **^~ /assets/** chặn regex .js |
| **/api/users** | api-prefix | Prefix /api/ khớp, hai regex không khớp |
| **/api/v2/users** | regex-api-version | Regex 1 không khớp; regex 2 khớp |
| **/api/v2/main.js** | regex-static | Cả hai regex khớp, regex 1 khai báo trước |
| **/api/health.js** | regex-static | Prefix /api/ bị regex .js vượt qua |
| **/style.css** | regex-static | Regex 1 khớp, prefix chỉ là / |
| **/contact** | fallback | Không có exact/regex hay prefix đặc hiệu |
| **/api** | fallback | Prefix **/api/** không khớp với **/api** |

Các kết quả trên phù hợp với cấu hình **không lồng nhau** đang dùng để thử. Nếu thêm rewrite hoặc try_files gây chuyển hướng nội bộ, thuật toán có thể được chạy lại với URI mới.

Để chứng minh **thứ tự regex**, hoán đổi vị trí hai khối regex trong file lab, chạy **nginx -t** rồi reload. Gọi lại **/api/v2/main.js**: trước khi hoán đổi nó nhận **regex-static**, sau khi hoán đổi nó nhận **regex-api-version**. Các request chỉ khớp một regex sẽ giữ nguyên kết quả.

## 6. URI nào thực sự được so khớp?

Nginx chọn location dựa trên **URI đã chuẩn hóa**, không đơn thuần dựa vào toàn bộ URL hiển thị trong trình duyệt. Trong quá trình chuẩn hóa, Nginx có thể:

- Giải mã các chuỗi **%XX** trong đường dẫn.
- Giải quyết các thành phần **.** và **..** trong đường dẫn.
- Gộp nhiều dấu slash liền nhau nếu **merge_slashes on** (mặc định); khi tắt merge_slashes, kết quả so khớp có thể khác.

Ví dụ, request **/api/orders?sort=desc&page=2** vẫn được so khớp location theo đường dẫn **/api/orders**; phần **?sort=desc&page=2** là query string. Tương tự, mã hóa URL và dấu chấm đường dẫn phải được hiểu theo cách Nginx chuẩn hóa URI trước khi so khớp.

| Biến / khái niệm | Ý nghĩa khi gỡ lỗi |
| --- | --- |
| **$request_uri** | URI gốc của request, gồm query string; hữu ích để quan sát request client đã gửi |
| **$uri** | URI hiện tại đã chuẩn hóa của Nginx, có thể thay đổi sau rewrite/internal redirect |
| **$args** | Query string hiện tại |
| **$request** | Dòng request HTTP (thường chứa phương thức, URI, phiên bản) |

Không dùng **$request_uri** để tự dự đoán prefix/regex mà bỏ qua quá trình chuẩn hóa. Khi kiểm thử những đường dẫn mã hóa như **%2e**, cần xem lại xử lý an toàn ở proxy và backend vì hai tầng có thể chuẩn hóa khác nhau. Tránh đưa các chuỗi mã hóa bất thường vào quy tắc kiểm soát truy cập mà chưa kiểm tra thực tế.

### Phân biệt URI, path và phương thức HTTP

Nginx không chọn một location riêng chỉ vì request là **POST** thay vì **GET** khi cả hai có cùng URI; các chỉ thị bên trong location có thể xử lý chúng khác nhau. Tương tự, **Host** chọn server block, rồi thuật toán location mới được áp dụng.

Trong môi trường Linux thông thường, location prefix so khớp đường dẫn có phân biệt chữ hoa/chữ thường; **~*** tạo regex không phân biệt hoa/thường. Một số nền tảng có khác biệt ở việc so khớp prefix, vì vậy nếu cấu hình phụ thuộc case, hãy kiểm tra hệ điều hành và hành vi Nginx thực tế.

## 7. location và reverse proxy: đừng để regex đưa request sang sai backend

Đây là một lỗi thực tế khi cấu hình Nginx làm reverse proxy cho API:

~~~nginx
upstream api_backend {
    server 127.0.0.1:9000;
}

server {
    listen 127.0.0.1:8089;
    server_name _;

    location /api/ {
        proxy_pass http://api_backend;
    }

    location ~* \.(css|js|json)$ {
        root /srv/www;
        expires 1h;
    }
}
~~~

Các URI **/api/orders** và **/api/orders.json** không nhất thiết vào cùng nhánh. **/api/orders** đi tới API backend, nhưng **/api/orders.json** bị regex tệp tĩnh nhận lấy, khiến Nginx tìm file **/srv/www/api/orders.json** và có thể trả 404. Lỗi nằm ở việc **chọn location**, không nhất thiết do backend thiếu route.

Nếu yêu cầu kiến trúc là **mọi đường dẫn bắt đầu bằng /api/ đều đi API**, có thể sửa:

~~~nginx
location ^~ /api/ {
    proxy_pass http://api_backend;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
}

location ~* \.(css|js|json)$ {
    root /srv/www;
    expires 1h;
}
~~~

Trong cấu trúc hai location ngang cấp như trên, **^~ /api/** là prefix dài nhất cho URI /api/orders.json, nên regex tệp tĩnh không được kiểm tra. Tuy nhiên, nếu bổ sung một prefix **dài hơn** như **location /api/special/** mà không có ^~, hãy xét lại thuật toán: prefix dài hơn sẽ là ứng viên, và regex có thể được thử.

### 7.1. Dấu slash cuối location và proxy_pass là hai chuyện khác nhau

~~~nginx
location /api/ {
    proxy_pass http://api_backend;
}
# /api/orders -> backend nhận /api/orders

location /api/ {
    proxy_pass http://api_backend/;
}
# /api/orders -> backend nhận /orders
~~~

Hai phiên bản trên **phải được dùng thay thế nhau**, không khai báo trùng location trong một server block. Trong prefix location thông thường, khi proxy_pass có phần URI **/**, phần prefix /api/ đã khớp được thay bằng /. Nếu không có URI trong proxy_pass, Nginx thường chuyển URI yêu cầu theo cơ chế proxy_pass không có URI; rewrite có thể làm thay đổi URI được chuyển.

Ngoài ra, Nginx có hành vi **redirect thêm dấu slash** trong trường hợp một prefix location kết thúc bằng **/** được xử lý bởi proxy_pass (hoặc một số chỉ thị upstream tương tự) và client yêu cầu đúng prefix **không có dấu slash**. Ví dụ **/api** có thể được chuyển hướng **301** sang **/api/**. Nếu muốn xử lý /api theo cách khác, khai báo exact location riêng:

~~~nginx
location = /api {
    return 301 /api/;
}

location /api/ {
    proxy_pass http://api_backend;
}
~~~

Đây là hành vi liên quan đến location và upstream, không phải quy tắc “prefix /api/ khớp /api” trong thuật toán so khớp; bản thân **/api/** không có prefix match với **/api**.

### 7.2. Regex location và proxy_pass

Trong regex location, Nginx không có prefix cố định để thay thế phần URI một cách tổng quát. Khi sử dụng proxy_pass trong regex location, thông thường phải dùng **proxy_pass không kèm phần URI**, ví dụ:

~~~nginx
location ~ ^/api/v[0-9]+/ {
    proxy_pass http://api_backend;
}
~~~

Không tùy ý viết **proxy_pass http://api_backend/** với URI **/** trong regex location: Nginx có hạn chế về việc xác định phần URI cần thay thế và có thể từ chối cấu hình. Nếu cần biến đổi đường dẫn, hãy thiết kế rewrite và cách chuyển request rõ ràng rồi kiểm thử URI backend thực nhận.

## 8. try_files, rewrite và internal redirect có thể làm chọn location lần nữa

Một HTTP request không nhất thiết chỉ trải qua đúng **một** lần tìm location. Một số chỉ thị có thể tạo **internal redirect** sang URI mới, khiến Nginx chạy lại việc chọn location.

### 8.1. try_files và fallback của SPA

~~~nginx
server {
    listen 127.0.0.1:8090;
    root /srv/spa;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location ~ \.html$ {
        add_header X-Handler "regex-html" always;
        try_files $uri =404;
    }
}
~~~

Với **/dashboard** nếu không có tệp/thư mục tương ứng, try_files chuyển xử lý nội bộ đến **/index.html**. URI mới kết thúc bằng **.html**, vì vậy Nginx có thể chọn lại **location ~ \.html$** khi thực hiện internal redirect. Nếu file /srv/spa/index.html tồn tại, response được phục vụ nhưng header **X-Handler: regex-html** có thể cho thấy nhánh cuối cùng đã thay đổi.

Điều này giải thích vì sao một cấu hình trông như “request vào location /” đôi khi lại chịu chính sách ở regex location sau đó. Nếu dùng fallback SPA kết hợp cache, auth hoặc header riêng, phải xét cả vị trí được chọn sau internal redirect.

### 8.2. Named location là đích nội bộ

~~~nginx
upstream app_backend {
    server 127.0.0.1:9000;
}

server {
    listen 127.0.0.1:8091;
    root /srv/site;

    location / {
        try_files $uri @app;
    }

    location @app {
        proxy_pass http://app_backend;
    }
}
~~~

Một request trực tiếp tới **/@app** không tự chọn **location @app**. Nginx chỉ chuyển đến **named location** này từ xử lý nội bộ (ở đây là try_files khi tệp không tồn tại). Named location cũng có các hạn chế riêng về chỉ thị dùng bên trong, ví dụ URI part của proxy_pass.

### 8.3. rewrite với last và break

Đối với chỉ thị **rewrite** trong cấu hình rewrite module:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location /new/ {
    return 200 "new-location\n";
}
~~~

**last** yêu cầu tìm lại location với URI sau rewrite, nên **/old/product** có thể được xử lý trong **/new/**. Còn **break** dừng vòng rewrite hiện tại nhưng **không khởi động lại việc tìm location ngay bằng chính rewrite đó**; các bước xử lý sau sẽ tiếp tục trong ngữ cảnh hiện tại, tùy chỉ thị khác.

**error_page**, **index** và một số module khác cũng có thể tạo internal redirect. Khi debug, cần hỏi cả **“location đầu tiên là gì?”** và **“sau rewrite/try_files, request có được đưa sang URI hoặc named location khác không?”**. Cấu hình rewrite sai có thể gây lặp internal redirect; Nginx giới hạn số lần chuyển nội bộ để tránh vòng lặp vô hạn.

## 9. root, alias và security phụ thuộc vào location được chọn

Sau khi đã xác định location, chỉ thị **root** và **alias** quyết định cách ánh xạ URI vào filesystem:

~~~nginx
location /assets/ {
    root /srv/www;
}
# /assets/app.js -> /srv/www/assets/app.js

location /media/ {
    alias /srv/uploads/;
}
# /media/image.jpg -> /srv/uploads/image.jpg
~~~

Đây là hai phiên bản location khác nhau, có thể đặt cùng server block. Với **root**, URI được nối vào đường dẫn root; với **alias**, phần prefix location được thay bằng đường dẫn alias. Một cấu hình location không như mong muốn có thể làm file bị tìm ở sai thư mục; đó là lý do cần phân biệt lỗi so khớp với lỗi ánh xạ tệp.

### 9.1. Một regex có thể vượt qua prefix kiểm soát truy cập

Giả sử:

~~~nginx
server {
    listen 127.0.0.1:8092;
    root /srv/www;

    location /private/ {
        deny all;
    }

    location ~ \.txt$ {
        try_files $uri =404;
    }
}
~~~

Với **/private/notes.txt**, prefix /private/ khớp nhưng không có ^~, regex **\.txt$** được thử và khớp. Request có thể đi vào regex location, nơi **không đặt deny all**. Nếu tệp tồn tại và không có chính sách bảo vệ bổ sung, Nginx có thể phục vụ nội dung ngoài dự định. Chỉ nhìn thấy **deny all** trong location /private/ là chưa đủ để chứng minh mọi đường dẫn con đều bị chặn.

Một cách sửa rõ ràng cho mô hình không lồng nhau:

~~~nginx
location ^~ /private/ {
    deny all;
}

location ~ \.txt$ {
    try_files $uri =404;
}
~~~

Bây giờ **^~ /private/** là prefix dài nhất cho **/private/notes.txt**, regex bị bỏ qua và rule chặn có hiệu lực. Nếu cấu hình có các prefix dài hơn, location lồng nhau hoặc internal redirect, vẫn phải kiểm tra đường đi đầy đủ để bảo đảm không có nhánh nào bỏ qua chính sách. Bảo vệ tài nguyên nghiệp vụ còn cần xác thực, phân quyền tại backend và bảo vệ filesystem.

### 9.2. Auth, cache và rate limit có thể áp dụng sai vị trí

Tương tự, nếu **location /admin/** đặt auth_basic nhưng có regex **~ \.json$** đứng ngoài và nhận **/admin/report.json**, request có thể đi vào location thiếu kiểm soát. Nếu **location /api/** đặt limit_req nhưng regex tệp tĩnh thắng request **/api/data.js**, API có thể né quy tắc giới hạn mong muốn. Nếu regex tĩnh bật cache cho URI dữ liệu cá nhân hóa, response có thể bị lưu theo chính sách không phù hợp.

Vì thế, **location matching là một phần của ranh giới bảo mật và vận hành**, không chỉ là vấn đề chọn route đẹp. Nên kiểm tra các URL nhạy cảm với đủ loại hậu tố như .js, .json, .txt, tên viết hoa và đường dẫn có encoding; phân quyền dữ liệu trong backend vẫn phải được bảo đảm độc lập với Nginx.

## 10. Cách chẩn đoán location đang được chọn

Nginx **không có một biến chuẩn tên $location** tự động chứa nhãn location khớp. Muốn xác định nhánh nào nhận request, cách dễ nhất trong lab là đặt **return** khác nhau như ví dụ phần 5 hoặc thêm header khác nhau cho từng location:

~~~nginx
location ^~ /api/ {
    add_header X-Lab-Location "api-prefix" always;
    proxy_pass http://api_backend;
}

location ~* \.(css|js)$ {
    add_header X-Lab-Location "regex-static" always;
    root /srv/www;
}
~~~

Trong môi trường thử nghiệm, xem header:

~~~bash
curl -i http://127.0.0.1:8089/api/orders
curl -i http://127.0.0.1:8089/api/app.js
~~~

Nhớ rằng khi dùng **return 200** để thử location thì backend, upstream và filesystem không được gọi. Khi chuyển sang cấu hình thật, phải kiểm tra thêm status, body, header và log của backend. Header X-Lab-Location chỉ dùng phục vụ chẩn đoán; bỏ khỏi môi trường production khi không cần công khai cấu trúc định tuyến.

Các cách kiểm tra khác:

1. **nginx -t** để kiểm tra cú pháp và file được tham chiếu trước khi áp dụng.
2. **nginx -T** để xem toàn bộ cấu hình cùng thứ tự regex sau khi include; chú ý đầu ra có thể chứa thông tin nhạy cảm.
3. **curl -i** để so sánh URI có hoặc không có slash, query string, hậu tố .json/.js, và đường dẫn có ký tự hoa.
4. **Access log / error log** để xác định request đi tới upstream nào, status và lỗi mở file; các biến như **$uri**, **$request_uri**, **$upstream_addr**, **$upstream_status** có ích.
5. **Error log mức debug** chỉ khi bản build hỗ trợ và thật sự cần, trên môi trường kiểm soát; log debug có thể rất lớn và chứa thông tin nhạy cảm.

Ví dụ:

~~~nginx
# Đặt trong ngữ cảnh http để ghi thêm thông tin vận hành.
log_format routing '$request request_uri="$request_uri" uri="$uri" '
                   'status=$status upstream="$upstream_addr" '
                   'upstream_status="$upstream_status"';
access_log /var/log/nginx/routing.log routing;
~~~

**$uri** có thể là URI sau rewrite hoặc internal redirect; **$request_uri** thường phản ánh URI gốc client gửi. Nếu hai giá trị khác nhau, cần điều tra bước chuyển hướng nội bộ trước khi kết luận regex hay prefix chọn nhầm từ request ban đầu.

## 11. Các lỗi thường gặp và nguồn gốc thực sự

| Triệu chứng | Khả năng xuất phát từ matching | Nơi cần kiểm tra |
| --- | --- | --- |
| API trả 404 dù backend có route | Regex tệp tĩnh bắt /api/*.json trước prefix /api/ | Thử URI không có hậu tố, ghi dấu nhánh bằng header |
| Một đường dẫn private bị đọc được | Regex khác vượt qua prefix deny/auth | Kiểm tra ^~, regex và các internal redirect |
| /api đi tới fallback nhưng /api/ vào backend | Prefix /api/ không khớp /api; có thể có redirect tự động riêng khi proxy_pass | Kiểm tra exact location và slash |
| Thêm regex mới làm hành vi URI cũ đổi | Regex mới được đặt trước regex đang dùng | Xem thứ tự regex qua nginx -T |
| Di chuyển một prefix trong file nhưng không thay đổi kết quả | Prefix dài nhất vẫn thắng, độc lập thứ tự file | Xem độ dài các prefix phù hợp |
| Tệp ảnh 404 dù file tồn tại | Request vào location khác, root/alias ánh xạ sai | So sánh $uri, root/alias và đường dẫn trên đĩa |
| Một request SPA nhận header của location .html | try_files chuyển nội bộ sang /index.html, so khớp lại | Xem fallback và log URI |
| Một route trả 502 còn route tương tự không | Request được proxy tới upstream khác vì location khác | Kiểm tra proxy_pass, upstream_addr và log backend |
| GET được nhưng POST bị chặn | Không nhất thiết do location; có thể limit_except, auth, upstream hoặc logic ứng dụng | So sánh method và các chỉ thị trong location đã chọn |
| Đường dẫn mã hóa hoạt động khác dự tính | URI Nginx được chuẩn hóa trước khi so khớp | Xem $request_uri, $uri, merge_slashes và log |

Một quy trình điều tra thực tế: xác định **đúng server block**; ghi lại **URI client gửi** và **URI hiện tại của Nginx**; đánh dấu các location exact/prefix/regex có thể khớp; chạy thuật toán bằng tay; kiểm tra **rewrite/internal redirect**; sau đó mới điều tra **upstream** hoặc **filesystem**.

## 12. Bài tập suy luận trước khi chạy Nginx

Xét các location cùng cấp trong một server block:

~~~nginx
location = /api/status      { return 200 "exact\n"; }
location ^~ /admin/         { return 200 "admin\n"; }
location /api/              { return 200 "api\n"; }
location /api/v2/           { return 200 "api-v2\n"; }
location ~* \.(js|css)$     { return 200 "static\n"; }
location ~ ^/api/v[0-9]+/   { return 200 "version-regex\n"; }
location /                  { return 200 "fallback\n"; }
~~~

Hãy dự đoán các URI sau **trước khi xem đáp án**:

| URI | Kết quả mong đợi | Vì sao? |
| --- | --- | --- |
| /api/status | exact | Exact được chọn ngay |
| /api/status?verbose=1 | exact | Query string không thay đổi location |
| /api/users | api | Prefix /api/ dài nhất; regex không khớp |
| /api/v2/users | version-regex | Prefix /api/v2/ dài nhất nhưng không có ^~, regex thứ hai khớp |
| /api/v2/app.js | static | Regex thứ nhất khớp trước regex version |
| /admin/app.js | admin | Prefix dài nhất ^~ /admin/ chặn regex |
| /api | fallback | /api/ không khớp /api trong ví dụ dùng return |
| /products/main.css | static | Regex css khớp |
| /contact | fallback | Chỉ có prefix / |

**Thử thay đổi 1:** Đổi **location /api/v2/** thành **location ^~ /api/v2/**. Khi đó **/api/v2/users** và **/api/v2/app.js** đều chọn **api-v2**, vì đây là prefix dài nhất và có ^~.

**Thử thay đổi 2:** Giữ cấu hình ban đầu, nhưng chuyển regex **~ ^/api/v[0-9]+/** lên trước regex tệp tĩnh. Với **/api/v2/app.js**, kết quả đổi thành **version-regex**. Các URI **/admin/app.js** vẫn dùng **admin** vì ^~ bỏ qua toàn bộ bước thử regex.

**Thử thay đổi 3:** Thêm prefix **location /admin/reports/** bình thường. Với **/admin/reports/app.js**, prefix dài nhất lúc này là **/admin/reports/** không có ^~, nên regex static có thể thắng dù vẫn tồn tại **^~ /admin/**.

Các bài thử trên thể hiện ba quy luật riêng: **độ dài prefix**, **modifier của prefix dài nhất**, và **thứ tự regex**. Không được rút gọn cả ba thành “khối nào viết trước thắng”.

## 13. Câu hỏi tự kiểm tra

1. Exact **location = /health** khác gì so với prefix **location /health** khi nhận **/healthcheck**?
2. Trong các prefix **/**, **/api/** và **/api/v2/**, request **/api/v2/orders** chọn ứng viên prefix nào?
3. Vì sao **location /api/** có thể bị **location ~ \.json$** vượt qua?
4. **^~** có chặn mọi regex nếu một prefix dài hơn nhưng không có ^~ cũng khớp không?
5. Giữa hai regex đều khớp URI, Nginx chọn theo độ dài biểu thức hay thứ tự khai báo?
6. **~*** khác **~** như thế nào?
7. Vì sao **/health?detail=1** vẫn khớp exact **/health**?
8. Phân biệt **$request_uri** và **$uri** khi request đi qua rewrite/try_files.
9. **location @backend** có thể được client chọn trực tiếp bằng URL hay không?
10. Vì sao **proxy_pass http://backend/** có thể đưa backend nhận đường dẫn khác **proxy_pass http://backend**?
11. Tại sao một prefix chứa **deny all** vẫn có nguy cơ bị bỏ qua bởi regex khác?
12. Nếu một route SPA sau fallback nhận header của regex .html, bước nào đã khiến location được chọn lại?

Để thiết kế location đáng tin cậy, hãy xác định **server block**, **URI sau chuẩn hóa**, **exact**, **prefix khớp dài nhất**, **^~** và **thứ tự regex** trước khi quyết định request vào đâu. Sau đó kiểm tra cả rewrite/internal redirect và các chính sách proxy, cache, auth, rate limit, logging áp dụng ở location cuối cùng. Làm chủ thuật toán này giúp bạn giải thích được những thay đổi hành vi do cấu hình Nginx, thay vì phải đoán khi một API hoặc tệp tĩnh bất ngờ trả 404, 403 hoặc 502.
