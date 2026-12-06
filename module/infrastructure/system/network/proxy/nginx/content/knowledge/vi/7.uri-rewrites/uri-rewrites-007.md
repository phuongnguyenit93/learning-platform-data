# Dùng map để ánh xạ giá trị và giảm cấu hình điều kiện rải rác trong Nginx

## 1. Vấn đề: nhiều điều kiện nhỏ khiến cấu hình khó quản lý

Trong module **NETWORK_PROXY_NGINX**, Nginx đóng vai trò web server và reverse proxy, phục vụ virtual host, location, upstream và cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Những tình huống ấy thường cần suy ra **một giá trị mới từ một giá trị đã có**: phân loại HTTP method, chọn nhãn site theo hostname, xác định header Connection khi nâng cấp WebSocket, hoặc quyết định có bỏ qua cache khi request mang thông tin người dùng.

Nếu cùng một điều kiện được viết riêng trong nhiều khối server/location, cấu hình dễ lệch nhau khi bảo trì. Chỉ thị **map** giúp tập trung phép ánh xạ vào một chỗ, rồi dùng biến kết quả ở những chỉ thị và ngữ cảnh hỗ trợ biến Nginx.

Thay vì lặp lại ý tưởng “nếu method là POST/PUT/PATCH/DELETE thì đánh dấu write” ở nhiều location, ta định nghĩa:

~~~nginx
http {
    map $request_method $method_class {
        default other;
        GET     read;
        HEAD    read;
        POST    write;
        PUT     write;
        PATCH   write;
        DELETE  write;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_set_header X-Method-Class $method_class;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Biến **$request_method** có sẵn trong Nginx. Biến **$method_class** do map tạo ra: GET hoặc HEAD thành **read**, POST/PUT/PATCH/DELETE thành **write**, phương thức khác thành **other**. Backend nhận header phân loại mà cấu hình location không cần chứa một chuỗi điều kiện cho từng method.

**Map tạo ra một giá trị, không tự thi hành hành động.** Nó không tự chuyển request sang location khác, chặn truy cập, redirect hay proxy tới backend. Những hành động ấy do chỉ thị sử dụng biến kết quả thực hiện.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Viết đúng cú pháp **map** và đặt nó vào ngữ cảnh **http**.
- Hiểu biến đầu vào, biến kết quả, **default**, chuỗi khớp chính xác, hostname mask và regex.
- Dự đoán quy tắc ưu tiên khi nhiều nhánh cùng khớp.
- Dùng map với WebSocket, proxy header, logging, redirect và kiểm soát cache.
- Phân biệt map với **rewrite**, **set**, **if** và biến môi trường tiến trình.
- Thiết kế cấu hình rõ ràng, kiểm thử bằng **nginx -t**, **nginx -T**, **curl** và log.

## 2. Cú pháp và ngữ cảnh của map

Dạng cơ bản:

~~~nginx
http {
    map <giá_trị_đầu_vào> <biến_kết_quả> {
        default <giá_trị_mặc_định>;
        <mẫu_1> <giá_trị_1>;
        <mẫu_2> <giá_trị_2>;
    }
}
~~~

Dấu ngoặc nhọn tạo khối ánh xạ; mỗi dòng ánh xạ kết thúc bằng dấu chấm phẩy. Trong cấu hình thực tế, tên đầu vào thường là một biến Nginx như **$host**, **$http_upgrade**, **$request_method** hoặc **$uri**. Biến kết quả là tên biến mới, chẳng hạn **$connection_upgrade**, **$method_class** hay **$route_label**.

Một ví dụ đầy đủ, có thể dùng độc lập trong phần HTTP:

~~~nginx
http {
    map $host $site_group {
        default           "unknown";
        api.example.test  "api";
        docs.example.test "documentation";
    }

    server {
        listen 8080;
        server_name api.example.test docs.example.test;

        location = /health {
            default_type text/plain;
            return 200 "site=$site_group\n";
        }
    }
}
~~~

Nếu client gửi Host **api.example.test**, response cho **/health** có nội dung **site=api**. Nếu Host là **docs.example.test**, biến trả **documentation**. Giá trị không khớp dòng nào nhận **unknown**.

### 2.1. map thuộc ngữ cảnh http

Cây cấu hình liên quan:

~~~mermaid
flowchart TB
    MAIN["main"]
    HTTP["http"]
    MAP["map $host $site_group<br/>định nghĩa phép ánh xạ"]
    UP["upstream app_pool"]
    SERVER["server<br/>virtual host"]
    LOCATION["location /api/<br/>sử dụng $site_group"]
    MAIN --> HTTP
    HTTP --> MAP
    HTTP --> UP
    HTTP --> SERVER
    SERVER --> LOCATION
~~~

**map chỉ được khai báo trực tiếp trong http**. Không đưa nguyên khối map vào server hay location:

~~~nginx
http {
    server {
        listen 8080;

        location / {
            # SAI: map không được khai báo trong location.
            # map $host $site_group { ... }
            return 200 "ok";
        }
    }
}
~~~

Ngược lại, **biến kết quả** có thể được tham chiếu ở những nơi **chỉ thị đích cho phép sử dụng biến**, chẳng hạn **proxy_set_header**, **add_header**, **log_format** hoặc một số điều kiện **if** phù hợp. Việc đã khai báo map không có nghĩa mọi chỉ thị của Nginx đều hỗ trợ biến động.

### 2.2. Một biến đầu vào có thể là biểu thức ghép

Map có thể dùng nhiều giá trị nguồn bằng cách ghép chúng thành chuỗi đầu vào:

~~~nginx
http {
    map "$request_method:$uri" $request_group {
        default                  other;
        "GET:/health"            health_read;
        "POST:/api/orders"       create_order;
    }
}
~~~

Với **GET /health**, biểu thức đầu vào là **GET:/health**, vì thế kết quả là **health_read**. Cách ghép này phù hợp khi có vài tổ hợp rõ ràng. Nếu bảng trạng thái theo nhiều chiều phát triển quá lớn, hãy cân nhắc định tuyến bằng server/location hoặc xử lý logic nghiệp vụ ở ứng dụng thay vì cố mã hóa mọi trường hợp trong map.

**Lưu ý:** map không so khớp riêng từng biến đầu vào theo kiểu nhiều cột. Nó so khớp **một chuỗi đầu vào cuối cùng** được tạo từ các thành phần của biểu thức nguồn.

## 3. Quy tắc khớp của map

Map không hoạt động hoàn toàn giống một chuỗi lệnh if/else theo thứ tự từ trên xuống. Các dạng mẫu có độ ưu tiên riêng.

### 3.1. Giá trị chính xác và default

~~~nginx
http {
    map $request_method $method_action {
        default other;
        GET     fetch;
        POST    create;
        DELETE  remove;
    }
}
~~~

Kết quả:

| Đầu vào **$request_method** | Kết quả **$method_action** |
| --- | --- |
| GET | fetch |
| POST | create |
| DELETE | remove |
| PATCH | other |
| OPTIONS | other |

**default** là nhánh dự phòng cho giá trị không khớp mẫu nào. Nếu không khai báo **default**, kết quả mặc định là chuỗi rỗng. Dù có thể dựa vào hành vi đó, nên khai báo rõ **default** với những bảng có ý nghĩa vận hành quan trọng.

Khi so khớp chuỗi thông thường, map không phân biệt chữ hoa/chữ thường. Với regex, **~** phân biệt và **~*** không phân biệt chữ hoa/chữ thường.

### 3.2. Khớp hostname với hostnames

Khi nguồn là tên host, map hỗ trợ **hostnames** cùng cú pháp mặt nạ tên miền:

~~~nginx
http {
    map $host $site_kind {
        hostnames;

        default            other;
        api.example.test   api;
        .example.test      portal;
        ~*^partner[0-9]+\.example\.test$ partner;
    }
}
~~~

Khi có **hostnames**, dạng **.example.test** có thể đại diện cả **example.test** và những subdomain tương ứng. Mẫu chính xác **api.example.test** vẫn được ưu tiên cho host đó. Regex dùng **~*** cho phép không phân biệt chữ hoa/chữ thường khi cần.

Với chính ví dụ trên, **partner3.example.test** cũng khớp **.example.test** nên được gán **portal**, chưa đi đến regex **partner**. Đây là hệ quả của độ ưu tiên hostname mask cao hơn regex; muốn phân loại partner riêng, phải thiết kế lại các mẫu hoặc dùng một bước ánh xạ khác.

Map hỗ trợ các mẫu hostname có dấu **\*** ở đầu hoặc cuối theo cú pháp hợp lệ. Không nên nhầm dấu **\*** của hostname mask với regex. Khi muốn so khớp phức tạp như số thứ tự hoặc một chuỗi bất kỳ, dùng regex và kiểm tra thật kỹ phạm vi khớp.

### 3.3. Thứ tự ưu tiên khi nhiều mẫu cùng khớp

Với các kiểu mẫu được hỗ trợ, thứ tự ưu tiên là:

1. **Chuỗi khớp chính xác** (không tính hoa/thường).
2. **Hostname mask bắt đầu bằng dấu \*** dài nhất, ví dụ **\*.example.test**.
3. **Hostname mask kết thúc bằng dấu \*** dài nhất, ví dụ **mail.\***.
4. **Regex đầu tiên khớp theo thứ tự xuất hiện** trong map.
5. **default** nếu không có mẫu nào khớp.

Vì thế, thứ tự dòng thường không quyết định giữa chuỗi chính xác và regex, nhưng **có ý nghĩa giữa các regex**.

~~~nginx
http {
    map $http_user_agent $client_family {
        default unknown;
        ~*mobile mobile;
        ~*android android;
    }
}
~~~

Nếu User-Agent chứa cả **Android** và **Mobile**, regex **mobile** được xét trước và kết quả là **mobile**. Nếu muốn ưu tiên Android, đưa dòng **~*android** lên trước. User-Agent do client cung cấp có thể giả mạo; phép phân loại này dùng cho ghi log hoặc tối ưu giao diện, không phải bằng chứng xác thực danh tính client.

### 3.4. Tên mẫu đặc biệt và chuỗi rỗng

Một số ví dụ:

~~~nginx
http {
    map $http_upgrade $upgrade_mode {
        default upgrade;
        ""      close;
    }

    map $request_method $method_kind {
        default unknown;
        GET     read;
    }
}
~~~

Mẫu **""** biểu diễn chuỗi đầu vào rỗng, hữu ích khi header không tồn tại. Các tên từ khóa đặc biệt như **default**, **hostnames**, **include** hoặc **volatile** có ý nghĩa cấu hình; nếu muốn dùng chính chúng như một chuỗi khóa cần cân nhắc cú pháp escape bằng dấu gạch chéo ngược theo quy tắc của map.

## 4. Map được đánh giá khi nào?

**Biến do map tạo thường được đánh giá khi thực sự được tham chiếu**, thay vì Nginx chạy toàn bộ map một lần cho mọi request ngay khi request vừa đến. Nginx có thể lưu kết quả đánh giá biến theo cách mà module quản lý biến hỗ trợ.

Điều này giúp một hệ thống có nhiều biến map vẫn dễ quản lý: những map không được sử dụng cho một request nhất định thường không tạo chi phí xử lý tương ứng.

~~~nginx
http {
    map $request_method $method_class {
        default other;
        GET     read;
        POST    write;
    }

    server {
        listen 8080;

        location = /health {
            # Không sử dụng $method_class.
            return 200 "ok";
        }

        location /api/ {
            # Biến được yêu cầu khi tạo header.
            proxy_set_header X-Method-Class $method_class;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Biến Nginx có thể thay đổi trong vòng đời request, ví dụ **$uri** sau rewrite. Nếu map phụ thuộc một biến có thể đổi và phải được đánh giá nhiều lần khi nguồn thay đổi, cần hiểu hành vi cache giá trị của biến map.

**volatile** là một tham số của map làm biến kết quả không được cache theo cơ chế biến; nó chỉ nên dùng khi có nhu cầu thực sự và đã hiểu các giai đoạn xử lý:

~~~nginx
http {
    map $uri $uri_bucket {
        volatile;
        default       other;
        ~^/api/       api;
        ~^/assets/    assets;
    }
}
~~~

Ví dụ này chỉ minh họa cú pháp: không cần thêm volatile vào mọi map. Nếu giá trị chỉ cần một lần theo request, cách khai báo mặc định thường đủ. Không xem volatile là cách tự động khiến map theo dõi mọi thay đổi của request trong mọi module; việc sử dụng biến vẫn phụ thuộc thời điểm các chỉ thị đánh giá nó.

## 5. Map khác set, rewrite và if thế nào?

| Cơ chế | Mục đích chính | Ngữ cảnh thường dùng | Kết quả |
| --- | --- | --- | --- |
| **map** | Ánh xạ một chuỗi nguồn thành một biến Nginx mới | **http** | Giá trị để các chỉ thị khác tham chiếu |
| **set** | Gán giá trị vào biến trong quá trình xử lý rewrite | **server**, **location**, **if** hợp lệ | Biến được gán tại giai đoạn thực thi tương ứng |
| **rewrite** | Thay URI theo regex; có thể khiến chọn location lại | **server**, **location**, một số **if** | URI hiện tại thay đổi |
| **if** | Kiểm tra điều kiện và thực thi chỉ thị được phép trong context if | **server**, **location** | Hành động tùy điều kiện, chịu giới hạn directive/module |
| **return** | Trả status, nội dung hoặc redirect | **server**, **location**, **if** hợp lệ | Kết thúc request bằng response |

Map **không thay thế hoàn toàn if**: nếu cần “khi giá trị bằng X thì redirect”, map có thể tính **đích redirect** và một **if chứa return** thực hiện hành động. Lợi ích là logic ánh xạ được viết một lần, còn điều kiện cuối đơn giản và dễ kiểm thử hơn.

Ví dụ các khối if dài lặp ở nhiều location thường khó bảo trì, đặc biệt khi kết hợp rewrite và những chỉ thị chỉ hợp lệ trong từng ngữ cảnh. Tuy nhiên, không nên coi mọi if đều sai: **if + return** là một mẫu đơn giản và hợp lệ khi đặt đúng nơi. Quan trọng là xác định **cần tính giá trị** hay **cần thay đổi luồng xử lý request**.

Khi yêu cầu định tuyến quá phức tạp hoặc có nhiều điều kiện nghiệp vụ, hãy cân nhắc chia server/location rõ ràng hoặc xử lý ở backend. Map phù hợp nhất cho bảng ánh xạ dữ liệu.

## 6. Ví dụ 1: WebSocket không cần lặp điều kiện theo header

Một request WebSocket dùng cơ chế nâng cấp HTTP/1.1 thường gửi header **Upgrade: websocket**. Khi proxy qua Nginx, header **Connection** và **Upgrade** cần được cấu hình đúng.

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ""      close;
    }

    upstream ws_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name ws.example.test;

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_read_timeout 3600s;

            proxy_pass http://ws_backend;
        }
    }
}
~~~

Giải thích:

- **$http_upgrade** lấy giá trị header Upgrade từ request của client.
- Nếu client gửi Upgrade, **$connection_upgrade** thành **upgrade**.
- Nếu không có Upgrade, đầu vào rỗng và kết quả là **close**.
- Location chỉ tham chiếu **$connection_upgrade**, không cần tự kiểm tra header bằng nhiều nhánh if.

Đây là mẫu thông dụng, nhưng không có nghĩa cứ có header Upgrade là backend chắc chắn sẽ thiết lập WebSocket. Backend phải hỗ trợ handshake, đường dẫn phải khớp và các proxy khác trong chuỗi cần truyền header thích hợp. Với các luồng WebSocket dài, timeout và cơ chế kết nối lại cũng cần được thiết kế.

Map này không có tác dụng tự động nâng cấp gRPC. gRPC chủ yếu chạy trên HTTP/2 và thường dùng **grpc_pass** với cấu hình HTTP/2 phù hợp; WebSocket và gRPC là hai tình huống giao thức khác nhau.

## 7. Ví dụ 2: Phân loại request để thống nhất header và logging

Một lớp proxy trước API có thể cần gắn nhãn request theo method để backend và hệ thống quan sát thống nhất cách gọi:

~~~nginx
http {
    map $request_method $method_class {
        default other;
        GET     read;
        HEAD    read;
        POST    write;
        PUT     write;
        PATCH   write;
        DELETE  write;
    }

    log_format gateway
        '$remote_addr "$request" $status '
        'class=$method_class upstream=$upstream_addr '
        'request_time=$request_time';

    upstream api_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;
        server_name api.example.test;
        access_log /var/log/nginx/api-access.log gateway;

        location /v1/ {
            proxy_set_header Host $host;
            proxy_set_header X-Method-Class $method_class;
            proxy_pass http://api_pool;
        }

        location /v2/ {
            proxy_set_header Host $host;
            proxy_set_header X-Method-Class $method_class;
            proxy_pass http://api_pool;
        }
    }
}
~~~

Đối với cả hai location, mọi thay đổi cách phân loại method chỉ cần sửa trong **một map**. Biến kết quả có thể được sử dụng ở **nhiều chỉ thị** như **log_format** và **proxy_set_header**.

**Lưu ý:** X-Method-Class chỉ là nhãn quan sát/hỗ trợ phía backend. Không dựa riêng vào nhãn tự đặt để quyết định quyền truy cập; backend phải tự thực thi xác thực, phân quyền và tính đúng đắn của HTTP method.

## 8. Ví dụ 3: Tập trung ánh xạ đường dẫn redirect

Giả sử website đổi route từ **/old/** sang **/new/** và cần giữ query string. Có thể dùng map tính đích chuyển hướng từ **$uri**:

~~~nginx
http {
    map $uri $redirect_target {
        default          "";
        ~^/old/(.+)$     /new/$1;
    }

    server {
        listen 8080;
        server_name site.example.test;

        # Chỉ thực hiện return khi đã tính được đích hợp lệ.
        if ($redirect_target != "") {
            return 308 $redirect_target$is_args$args;
        }

        location / {
            root /srv/www;
            try_files $uri $uri/ =404;
        }
    }
}
~~~

Khi **GET /old/guide?lang=vi**:

1. **$uri** là **/old/guide**; regex của map khớp và lấy **guide** làm capture.
2. **$redirect_target** trở thành **/new/guide**.
3. Điều kiện tại server trả redirect **308** với Location **/new/guide?lang=vi**.
4. Trình duyệt thực hiện request mới tới URI mới, nếu client hỗ trợ và tuân theo redirect.

Với **/about**, map trả chuỗi rỗng và if không redirect; location **/** xử lý bình thường.

Đây là ví dụ minh họa **một điểm kiểm tra điều kiện và một bảng ánh xạ tập trung**. Với chỉ một đường dẫn cố định, **location = /old { return 308 ...; }** có thể đơn giản hơn. Map phù hợp khi cần một bảng giá trị được dùng lại hoặc có nhiều đường dẫn có quy tắc rõ ràng.

### 8.1. Cẩn thận với query và URI đã rewrite

- **$uri** không chứa query, còn **$args** chứa query hiện tại.
- **$is_args** là dấu **?** khi args hiện tại không rỗng.
- **$request_uri** giữ URI gốc, còn **$uri** có thể đổi sau internal redirect.
- Regex map có thể xuất capture như **$1** hoặc biến capture có tên, nhưng cần kiểm tra thời điểm đánh giá khi cấu hình còn nhiều phép rewrite và regex khác.

Map không thay thế thuật toán chọn location. Khi URI đã được rewrite bằng **last**, Nginx có thể chọn lại location; map phụ thuộc **$uri** có thể cho kết quả khác nếu được đánh giá ở thời điểm khác. Đừng dùng một map để “giả lập” toàn bộ vòng đời rewrite mà không kiểm thử.

## 9. Ví dụ 4: Bỏ qua cache với request có Authorization hoặc Cookie

Với public API, một số response có thể được cache tại Nginx. Tuy nhiên request mang **Authorization** hoặc **Cookie** có thể phụ thuộc tài khoản; nếu áp dụng cache sai cách, dữ liệu giữa người dùng có thể bị trộn.

Ta định nghĩa hai map riêng để tạo cờ bỏ qua cache:

~~~nginx
http {
    map $http_authorization $skip_auth_cache {
        default 1;
        ""      0;
    }

    map $http_cookie $skip_cookie_cache {
        default 1;
        ""      0;
    }

    proxy_cache_path /var/cache/nginx/public
        levels=1:2 keys_zone=public_api:10m
        max_size=100m inactive=10m;

    upstream catalog_backend {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;

        location /public/catalog/ {
            proxy_cache public_api;
            proxy_cache_valid 200 1m;

            # Không lấy object từ cache và không lưu response mới
            # nếu request mang Authorization hoặc Cookie.
            proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
            proxy_no_cache     $skip_auth_cache $skip_cookie_cache;

            proxy_set_header Host $host;
            proxy_pass http://catalog_backend;
        }
    }
}
~~~

Hai chỉ thị có nhiệm vụ khác nhau:

| Chỉ thị | Tác động |
| --- | --- |
| **proxy_cache_bypass** | Không dùng response đã có trong cache nếu điều kiện đúng. |
| **proxy_no_cache** | Không lưu response mới vào cache nếu điều kiện đúng. |

Điều kiện đúng khi giá trị tương ứng không rỗng và không bằng **0**. Vì vậy **1** nghĩa là bỏ qua, **0** nghĩa là không kích hoạt điều kiện này.

**Đây chỉ là mẫu minh họa chính sách cache, chưa đủ cho mọi hệ thống.** Trước khi cache production, phải bảo đảm endpoint thực sự công khai và kiểm tra **Cache-Control**, **Set-Cookie**, các header tạo biến thể, phương thức HTTP, khóa cache, xử lý lỗi và quyền truy cập thư mục cache. Một request không có Authorization/Cookie vẫn có thể phụ thuộc header, IP, ngôn ngữ hoặc trạng thái khác. Không cache dữ liệu riêng tư chỉ dựa vào hai cờ trên.

Nếu cấu hình cần giới hạn lưu lượng, **limit_req_zone** có thể khai báo vùng chung và **limit_req** áp dụng tại server/location. Đừng giả định một map có thể sinh ra tùy ý tên vùng cho mọi chỉ thị: cú pháp và hỗ trợ biến của từng module có giới hạn.

## 10. Cấu hình kết hợp: một map dùng ở nhiều vị trí

Ví dụ đầy đủ sau minh họa Nginx ở cổng HTTP 8080 đứng trước hai backend ứng dụng. Giả định có backend tại **127.0.0.1:3001**, **127.0.0.1:3002**, thư mục log phù hợp và Nginx có module HTTP proxy. Cấu hình chỉ dùng môi trường lab; HTTPS thật cần thêm **listen 443 ssl**, chứng chỉ và khóa TLS hợp lệ.

~~~nginx
# main
worker_processes auto;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 2048;
}

http {
    # Các map chỉ khai báo một lần tại http.
    map $request_method $method_class {
        default other;
        GET     read;
        HEAD    read;
        POST    write;
        PUT     write;
        PATCH   write;
        DELETE  write;
    }

    map $http_upgrade $connection_upgrade {
        default upgrade;
        ""      close;
    }

    map $host $site_label {
        default             unknown;
        gateway.example.test gateway;
    }

    log_format lab
        '$remote_addr host=$host "$request" $status '
        'method_class=$method_class site=$site_label '
        'upgrade=$connection_upgrade upstream=$upstream_addr '
        'upstream_time=$upstream_response_time';

    upstream app_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;
        server_name gateway.example.test;
        access_log /var/log/nginx/access.log lab;

        location = /health {
            default_type text/plain;
            return 200 "ok";
        }

        # Endpoint chỉ dùng trong lab để thấy biến map.
        location = /debug-map {
            default_type text/plain;
            add_header X-Method-Class $method_class always;
            add_header X-Site-Label $site_label always;
            return 200 "map";
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Method-Class $method_class;
            proxy_set_header X-Site-Label $site_label;

            proxy_pass http://app_pool;
        }

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_read_timeout 3600s;

            proxy_pass http://app_pool;
        }
    }
}
~~~

Đường đi của một request API:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant W as Nginx worker
    participant M as Biến map
    participant B as Backend 3001 hoặc 3002
    C->>W: POST /api/orders
    Note over W: Chọn server và location /api/
    W->>M: Đọc $method_class từ map
    M-->>W: write
    W->>B: Proxy request, X-Method-Class: write
    B-->>W: HTTP response
    Note over W: access_log ghi class=write
    W-->>C: HTTP response
~~~

Trong thực tế, map không phải một dịch vụ độc lập nhận request. Nhánh “Biến map” trong sơ đồ chỉ mô tả bước Nginx đánh giá biến cấu hình. Các worker vẫn trực tiếp làm việc với backend.

### Thử bằng curl

~~~bash
# Kiểm tra cú pháp trước khi nạp cấu hình.
sudo nginx -t

# GET: X-Method-Class sẽ là read.
curl -i -H 'Host: gateway.example.test' \
    http://127.0.0.1:8080/debug-map

# POST: X-Method-Class sẽ là write.
curl -i -X POST -H 'Host: gateway.example.test' \
    http://127.0.0.1:8080/debug-map

# Quan sát API nếu backend đang chạy.
curl -i -H 'Host: gateway.example.test' \
    http://127.0.0.1:8080/api/health
~~~

Lưu ý **/debug-map** là endpoint kiểm thử, cần bỏ hoặc giới hạn truy cập trước khi đưa hệ thống vào production. Trong cấu hình trên, GET và POST đến **/debug-map** đều do Nginx trả 200; khác biệt nằm ở header **X-Method-Class**. Để biết backend có nhận header hay không, xem log ở backend hoặc tạo endpoint phản hồi thông tin header trong môi trường kiểm thử.

## 11. Kiểm tra, mở rộng và tối ưu map

### 11.1. Luôn kiểm tra cấu hình cuối

~~~bash
# Kiểm tra cú pháp và khả năng tải cấu hình.
sudo nginx -t

# Hiển thị cấu hình Nginx sau include.
sudo nginx -T

# Chỉ reload sau khi nginx -t thành công.
sudo nginx -s reload
~~~

Một bản cài Nginx có thể dùng service manager hoặc đường dẫn khác. **nginx -T** có thể in ra dữ liệu cấu hình nhạy cảm; cần rà soát trước khi chia sẻ.

Map có thể nằm trong tệp được chèn bằng include miễn là tệp đó được include **trong http**:

~~~nginx
http {
    include /etc/nginx/maps/*.conf;
    include /etc/nginx/conf.d/*.conf;
}
~~~

Nếu một tệp map được include ở cấp main hoặc bên trong server, Nginx sẽ báo lỗi chỉ thị không được phép tại ngữ cảnh đó. **Tên thư mục không quyết định ngữ cảnh; vị trí include quyết định.**

### 11.2. Đưa bảng ánh xạ lớn ra tệp riêng

Khi bảng ánh xạ rất dài, có thể dùng **include** ngay trong khối map:

~~~nginx
http {
    map $host $site_label {
        default unknown;
        include /etc/nginx/maps/site-labels.map;
    }
}
~~~

Tệp **site-labels.map** lúc này chứa các dòng ánh xạ, chẳng hạn:

~~~nginx
api.example.test api;
docs.example.test docs;
~~~

Nội dung đó không được bọc lại bằng một khối **map** khác. Tách file giúp nhóm vận hành quản lý bảng hostname, nhãn site hoặc chính sách theo nguồn dữ liệu rõ ràng. Tuy nhiên file được include vẫn cần tồn tại và hợp lệ lúc Nginx nạp cấu hình.

### 11.3. Kích thước bảng và hash

Với nhiều tên khóa, Nginx dùng cấu trúc hash tối ưu để tìm giá trị map. Trong một số trường hợp Nginx có thể báo lỗi không xây dựng được hash hoặc gợi ý điều chỉnh:

- **map_hash_bucket_size**: kích thước bucket của hash.
- **map_hash_max_size**: giới hạn cấu trúc hash.

Hai chỉ thị thuộc **http**. Chỉ điều chỉnh khi **nginx -t** hoặc kết quả đo đạc cho thấy cần thiết. Đừng tăng chúng theo cảm tính chỉ vì có nhiều dòng map; kiểm tra giá trị mặc định, phân bố key và chỉ dẫn trong thông báo lỗi.

### 11.4. Biến Nginx khác biến môi trường

Map dùng **biến Nginx**, không đọc thẳng một biến môi trường từ shell chỉ vì tên bắt đầu bằng dấu **$**. Ví dụ:

~~~nginx
map $host $site_label {
    default unknown;
    api.example.test api;
}
~~~

**$host** phản ánh tên host của request theo ngữ nghĩa Nginx. **$site_label** là biến do map tạo. Không cần biến environment **HOST** hay **SITE_LABEL** của tiến trình. Chỉ thị **env** ở main dùng giữ/đặt environment cho tiến trình và các module hỗ trợ; nó không tự tạo một biến HTTP cùng tên.

## 12. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh hoặc sửa |
| --- | --- | --- |
| **"map" directive is not allowed here** | Đặt map trong server/location hoặc include sai cấp | Đưa map trực tiếp vào http, kiểm tra vị trí include. |
| **unknown variable** khi dùng kết quả map | Sai tên biến, chưa tải file chứa map hoặc nhầm environment với Nginx variable | Kiểm tra tên và thứ tự include qua **nginx -T**. |
| Giá trị luôn là default | Nguồn không có giá trị mong đợi, sai hostname hoặc pattern | Log biến nguồn và biến kết quả; thử nhiều input. |
| Một regex không bao giờ được chọn | Regex khác trước đó đã khớp, hoặc có exact/hostname mask ưu tiên cao hơn | Kiểm tra thứ tự ưu tiên và thứ tự các regex. |
| WebSocket không upgrade được | Map Connection/Upgrade chưa được dùng ở location, backend hoặc proxy HTTP chưa phù hợp | Kiểm tra header, **proxy_http_version**, backend và timeout. |
| Backend luôn nhận nhãn sai | Map dựa trên biến khác với thông tin muốn phân loại | Kiểm tra **$host** so với **$http_host**, method, header và real IP. |
| Redirect sai query | Ghép URI/query không đúng hoặc rewrite trước khi map được đọc | Kiểm tra **$uri**, **$request_uri**, **$args** và Location header. |
| Cache trả dữ liệu sai tài khoản | Chính sách cache chưa phân biệt request riêng tư/biến thể | Kiểm tra bypass, no_cache, key, header, Cookie và Authorization. |
| Sau reload map chưa đổi | File include sai đường dẫn, chưa reload đúng instance hoặc cấu hình cũ vẫn chạy | Xem **nginx -T**, PID/instance và kết quả **nginx -t**. |
| **could not build map_hash** | Kích thước hash không phù hợp | Xem lỗi cụ thể và chỉnh **map_hash_bucket_size**/**map_hash_max_size** khi cần. |

Khi cần quan sát giá trị map, có thể thêm vào một **log_format** ở http, ví dụ:

~~~nginx
http {
    map $request_method $method_class {
        default other;
        GET read;
        POST write;
    }

    log_format map_debug
        'request="$request" method=$request_method '
        'mapped=$method_class host=$host status=$status';

    server {
        listen 8080;
        access_log /var/log/nginx/map-debug.log map_debug;

        location = /health {
            return 200 "ok";
        }
    }
}
~~~

Chỉ giữ các trường log thật sự cần. Không đưa token, Authorization, session cookie hoặc dữ liệu cá nhân vào log chỉ để kiểm tra map. Nếu Nginx chạy trong container, log có thể được chuyển sang stdout/stderr thay vì đường dẫn file.

## 13. Bài tập thực hành

### Bài 1. Phân loại request theo HTTP method

Định nghĩa map **$method_class** với kết quả:

| Method | Nhãn |
| --- | --- |
| GET, HEAD | read |
| POST, PUT, PATCH, DELETE | write |
| Những method khác | other |

Đưa nhãn vào header **X-Method-Class** khi request đi qua **/api/**. Tạo một endpoint lab trả nhãn qua response header để kiểm tra GET, POST và OPTIONS. Xác nhận không cần thay đổi nhiều location khi bổ sung một method mới.

### Bài 2. Phân loại site theo hostname

Giả sử **api.example.test**, **docs.example.test** và **shop.example.test** đều đi vào cùng một Nginx. Tạo map từ **$host** sang **api**, **docs**, **shop**, các host khác thành **unknown**. Dùng kết quả trong access log và một proxy header. Kiểm thử bằng **curl -H 'Host: ...'**; giải thích sự khác nhau giữa chọn virtual host và đánh giá map.

### Bài 3. Dự đoán thứ tự khớp

Cho map sau:

~~~nginx
map $host $site_kind {
    hostnames;
    default unknown;
    .example.test portal;
    api.example.test api;
    ~^partner[0-9]+\.example\.test$ partner;
}
~~~

Hãy dự đoán kết quả khi nguồn là **api.example.test**, **docs.example.test**, **example.test**, **partner3.example.test** và **unknown.test**. Giải thích ưu tiên giữa exact, hostname mask, regex và default. Nếu muốn **partner3.example.test** nhận nhãn **partner** thay vì **portal**, bạn cần thay đổi kiểu hoặc phạm vi mẫu nào?

### Bài 4. Bảo vệ cache của public endpoint

Tạo hai map dùng **$http_authorization** và **$http_cookie** để xác định request có chứa thông tin người dùng. Trong một location public API, áp dụng cả **proxy_cache_bypass** và **proxy_no_cache**. Thử request có và không có Authorization/Cookie, đồng thời giải thích vì sao hai map chưa đủ chứng minh mọi response đều an toàn để cache.

### Câu hỏi kiểm tra hiểu biết

1. Vì sao **map** phải khai báo trong **http** nhưng biến kết quả có thể dùng ở **location**?
2. Nếu không có nhánh **default** và không có mẫu khớp, kết quả map là gì?
3. Vì sao hai regex cùng khớp một User-Agent có thể tạo kết quả phụ thuộc thứ tự dòng?
4. **map** có tự redirect, chặn request hoặc chọn backend không?
5. Khi nào **if + return** vẫn là mẫu thích hợp bên cạnh map?
6. Vì sao **proxy_cache_bypass** và **proxy_no_cache** cần được xem xét đồng thời?
7. Một map rất dài có làm Nginx tự động chạy toàn bộ các điều kiện cho mọi request không?
8. Tại sao không nên dùng header User-Agent do client gửi làm bằng chứng để cấp quyền?

## 14. Kiến thức cần ghi nhớ

- **map** khai báo tại **http** để biến đổi một chuỗi đầu vào thành **biến Nginx kết quả**; biến đó được dùng tại các chỉ thị hỗ trợ biến.
- Map cung cấp **dữ liệu**, không tự làm redirect, rewrite, chặn request hay proxy. Nó giúp tập trung logic ánh xạ thay vì lặp điều kiện trong nhiều server/location.
- Thứ tự ưu tiên phổ biến: **exact → hostname mask bắt đầu bằng \* dài nhất → hostname mask kết thúc bằng \* dài nhất → regex khớp đầu tiên → default**.
- Map thường được **đánh giá khi biến kết quả được sử dụng**. Có thể dùng **volatile** cho trường hợp đặc biệt; phần lớn map thông thường không cần.
- Những ứng dụng hữu ích gồm **WebSocket Upgrade/Connection**, phân loại header/log, xác định đích redirect và tạo cờ **cache bypass**. Với dữ liệu bảo mật, vẫn cần chính sách truy cập và cache đầy đủ.
- Khi có lỗi, kiểm tra **ngữ cảnh http**, **nguồn đầu vào**, **thứ tự pattern**, **nơi biến kết quả được dùng** và **cấu hình Nginx thực tế** trước khi reload.
