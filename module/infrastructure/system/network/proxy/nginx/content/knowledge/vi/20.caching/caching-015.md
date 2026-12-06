# Kiểm tra nguy cơ cache poisoning, lẫn tên miền và lẫn người dùng

Proxy cache của Nginx lưu response từ upstream để phục vụ những request sau nhanh hơn. Cache hoạt động đúng khi mọi request cùng cache key đều có thể nhận cùng một response trong suốt thời gian lưu. Nếu response thực tế còn phụ thuộc vào Host, tenant, cookie, Authorization, forwarded headers hoặc một tham số khác nhưng cache key không phân biệt đầu vào đó, cache có thể trả nội dung sai đối tượng. Kẻ tấn công có thể khai thác sự không khớp này để làm nhiễm cache, khiến người dùng khác nhận link, redirect, nội dung hoặc dữ liệu không dành cho họ.

Bài học thuộc chương **Bộ nhớ đệm** của module **NETWORK_PROXY_NGINX**. Bạn sẽ kiểm tra cache key và các đầu vào làm thay đổi response, cô lập virtual host, xử lý Host và forwarded headers theo allowlist, phân biệt dữ liệu công khai với dữ liệu theo người dùng, rồi kiểm thử các tình huống poisoning và cache collision.

Sau bài học, bạn có thể:
- Giải thích cache poisoning và cache collision trong reverse proxy.
- Phân tích cache key mặc định của Nginx và xác định khi nào thiếu Host hoặc biến thể request.
- Phân biệt `$host`, `$http_host`, `$server_name` và `$proxy_host`.
- Phát hiện đầu vào không nằm trong cache key nhưng lại ảnh hưởng response.
- Chuẩn hóa Host và forwarded headers bằng allowlist trước khi chuyển tới backend.
- Nhận diện nguy cơ lẫn tenant, user, scheme, path, query và HTTP method.
- Thiết kế cache key nhất quán với cách backend xử lý request.
- Xây dựng test matrix chứng minh response không bị trộn giữa domain hoặc danh tính khác nhau.

## 1. Cache poisoning và cache collision là gì?

### 1.1. Cache collision

Cache collision xảy ra khi hai request có ý nghĩa khác nhau nhưng tạo ra cùng cache key. Ví dụ, hai domain cùng proxy tới một upstream group và cùng URI:

~~~http
GET /offers HTTP/1.1
Host: shop-a.example.test
~~~

~~~http
GET /offers HTTP/1.1
Host: shop-b.example.test
~~~

Nếu response của hai domain khác nhau nhưng cache key chỉ dựa trên scheme, upstream host và URI, hai response có thể dùng chung một cache entry. Người dùng truy cập shop B có thể nhận trang shop A.

### 1.2. Cache poisoning

Cache poisoning là tình huống một request có thể làm cache lưu nội dung không an toàn hoặc không đúng ngữ cảnh, rồi request của người khác nhận lại nội dung đó. Đầu vào gây nhiễm thường là một header, query parameter, path hoặc host mà backend dùng để tạo response, trong khi cache key không đại diện cho đầu vào đó.

Ví dụ, backend dùng `X-Forwarded-Host` để tạo absolute link:

~~~http
GET /reset-password HTTP/1.1
Host: app.example.test
X-Forwarded-Host: attacker.example
~~~

Nếu Nginx chuyển tiếp header do client tự cung cấp và backend tạo link theo header đó, response có thể chứa link trỏ tới domain do attacker kiểm soát. Nếu response được cache dưới key chỉ có domain chuẩn và URI, người dùng khác có thể nhận link bị đầu độc.

### 1.3. Cache poisoning khác với cache deception

- **Poisoning:** attacker khiến cache lưu response bị thao túng, sau đó người khác nhận nội dung đó.
- **Deception:** attacker khiến một URL chứa dữ liệu vốn không công khai bị hiểu nhầm là tài nguyên có thể cache, ví dụ đường dẫn tài khoản trông giống file tĩnh.
- **Collision:** hai request khác nhau cùng ánh xạ tới một cache key; collision có thể là nguyên nhân dẫn tới poisoning hoặc rò dữ liệu.

Cả ba đều liên quan tới việc cache và ứng dụng không thống nhất về URL, header, danh tính hoặc phạm vi response. Không nên bật cache chỉ vì endpoint trả HTTP 200 hoặc có phần mở rộng giống file tĩnh.

### 1.4. Điều kiện cốt lõi

Với mọi cache entry, phải bảo đảm:

1. Cache key phân biệt tất cả đầu vào có thể làm thay đổi response; hoặc
2. Những đầu vào không được đưa vào key đã bị chuẩn hóa/loại bỏ và không còn ảnh hưởng response; hoặc
3. Request/response phụ thuộc danh tính được bypass hoặc không lưu trong shared cache.

Nếu không chứng minh được một trong các điều kiện này, hãy tắt cache ở endpoint đó cho tới khi hợp đồng response rõ ràng.

## 2. Hiểu cache key mặc định của Nginx

### 2.1. Thành phần mặc định

Khi dùng `proxy_cache`, cache key mặc định của Nginx là:

~~~nginx
$scheme$proxy_host$request_uri
~~~

Ý nghĩa:
- `$scheme`: scheme request như `http` hoặc `https`.
- `$proxy_host`: tên host và port của proxy_pass/upstream target theo cấu hình.
- `$request_uri`: URI request gốc, gồm path và query string.

Điểm dễ bỏ sót: `$proxy_host` mô tả đích proxy, không phải hostname mà người dùng gửi tới virtual host. Nếu nhiều domain cùng proxy tới một upstream name và dùng chung cache zone, cache key mặc định có thể không tách nội dung theo domain bên ngoài.

Ví dụ, hai server block cùng dùng `proxy_pass http://catalog_backend;` và cùng URI `/offers` có thể có cùng các thành phần key mặc định dù mỗi domain cần trả branding hoặc nội dung khác nhau.

### 2.2. Khi nào cần thêm hostname client?

Nếu response phụ thuộc domain public mà người dùng truy cập, cache key phải có hostname đã được xác thực/chuẩn hóa. Ví dụ:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

Cách này tách response theo scheme, host và URI. Tuy nhiên, `$host` vẫn xuất phát từ thông tin request khi Nginx xác định host; phải kiểm soát virtual host và từ chối Host không được phép. Không thêm host tùy tiện vào key rồi cho rằng đã giải quyết toàn bộ poisoning.

### 2.3. Vì sao không dùng $http_host một cách máy móc?

- `$http_host` phản ánh Host header request và có thể chứa port hoặc giá trị do client gửi.
- `$host` là giá trị host Nginx suy ra từ request line/Host header, với fallback theo server name; thường phù hợp hơn cho routing/key sau khi đã xác thực host.
- `$server_name` là tên server được cấu hình cho server block đang xử lý; nó hữu ích khi muốn canonicalize alias về một virtual host, nhưng có thể không đại diện đúng từng hostname nếu một server block phục vụ nhiều alias.
- `$proxy_host` là hostname/port của upstream target, không phải public hostname client truy cập.

Không có biến nào tự xác thực domain. Allowlist server_name/default server và canonical host map mới xác định domain nào được chấp nhận.

### 2.4. Cache key phải phản ánh nội dung, không phải mọi header

Không đưa mọi request header vào key. Việc đó tạo quá nhiều cache variant, giảm hit ratio và có thể đưa dữ liệu nhạy cảm vào cache path hoặc log. Chỉ đưa vào key các chiều dữ liệu đã được xác định là ảnh hưởng response, chẳng hạn:
- Scheme nếu HTTP và HTTPS tạo nội dung hoặc redirect khác nhau.
- Canonical host nếu nhiều domain có nội dung khác nhau.
- URI cùng query string nếu query ảnh hưởng kết quả.
- Locale hoặc phiên bản API nếu đó là nội dung công khai có thể cache theo từng biến thể đã kiểm soát.

Với Authorization, session cookie, tenant identity hoặc quyền truy cập, lựa chọn an toàn mặc định là bypass lookup và không lưu response, như bài học loại trừ request đăng nhập đã trình bày.

## 3. Lẫn tên miền giữa các virtual host

### 3.1. Ví dụ hai domain dùng chung upstream

~~~nginx
proxy_cache_path /var/cache/nginx/shared
    keys_zone=shared_cache:50m
    max_size=1g
    inactive=30m;

upstream catalog_backend {
    server 10.70.0.21:8080;
}

server {
    listen 443 ssl;
    server_name shop-a.example.test shop-b.example.test;

    location / {
        proxy_pass http://catalog_backend;
        proxy_cache shared_cache;
        proxy_cache_valid 200 5m;
    }
}
~~~

Ví dụ này cho thấy cùng một server block phục vụ hai alias và cùng upstream. Nếu ứng dụng dùng Host để chọn thương hiệu hoặc tenant, hai domain có thể trả nội dung khác nhau. Cache key mặc định có thể không tách chúng vì upstream target giống nhau.

### 3.2. Tách cache theo canonical host

Dùng `map` trong context `http` để ánh xạ domain được phép về tên canonical:

~~~nginx
http {
    map $host $canonical_cache_host {
        default "";
        shop-a.example.test shop-a.example.test;
        shop-b.example.test shop-b.example.test;
        www.shop-a.example.test shop-a.example.test;
    }
}
~~~

Sau đó dùng biến canonical trong cache key:

~~~nginx
proxy_cache_key "$scheme|$canonical_cache_host|$request_uri";
~~~

Cách này tách response theo scheme, host và URI. Hai alias của cùng một site có thể dùng chung canonical host nếu chúng thực sự phục vụ cùng nội dung. Hai tenant khác nhau phải có canonical value khác nhau.

### 3.3. Từ chối Host không được phép

Map trả chuỗi rỗng với Host không nằm trong allowlist. Trong server block, có thể từ chối request không có canonical host:

~~~nginx
if ($canonical_cache_host = "") {
    return 444;
}
~~~

Chỉ dùng `if` để `return` trong ví dụ này. Cần đồng thời cấu hình default server cho listener để xử lý hostname không khớp `server_name`; không để request không xác định rơi vào một virtual host có cache. Với HTTPS, default server cũng cần cấu hình TLS phù hợp để xử lý handshake và request theo chính sách triển khai.

Một cách tổ chức khác là có server block riêng với `listen ... default_server` và `server_name _;` để đóng kết nối hoặc trả lỗi cho Host không được nhận. `server_name _;` chỉ là tên không đặc biệt; vai trò default đến từ tham số `default_server` trên listen.

### 3.4. Dùng host canonical cho cả key và upstream

Nếu backend chọn tenant bằng Host, cần gửi giá trị đã xác thực thay vì chuyển tiếp một Host tùy ý:

~~~nginx
proxy_set_header Host $canonical_cache_host;
proxy_set_header X-Forwarded-Host $canonical_cache_host;
~~~

Khi backend tạo URL tuyệt đối hoặc redirect, Host/forwarded host mà nó nhận phải là domain hợp lệ. Cùng một canonical host nên được dùng nhất quán trong cache key và upstream request. Nếu cache key dùng domain A nhưng backend xử lý theo domain B, hoặc ngược lại, vẫn có thể tạo collision.

Không canonicalize hai domain khác nhau thành một giá trị chỉ vì chúng cùng trỏ tới một IP. Chỉ gộp alias khi nội dung, quyền, cookie và chính sách tenant giống nhau.

## 4. Forwarded headers và đầu vào không nằm trong cache key

### 4.1. Vì sao forwarded headers nguy hiểm?

Backend hoặc framework có thể dùng các header sau để tạo URL, redirect, cookie hoặc nội dung:

- `X-Forwarded-Host`
- `X-Forwarded-Proto`
- `X-Forwarded-Port`
- `Forwarded`
- `X-Forwarded-Prefix`
- `X-Original-URL`
- `X-Rewrite-URL`

Nếu client tự gửi một header mà Nginx chuyển nguyên vẹn tới backend, backend có thể tin một giá trị không đáng tin. Nếu response phụ thuộc header đó nhưng cache key không đại diện cho đầu vào đó, attacker có thể tạo response khác thường rồi khiến người dùng khác nhận response đó.

Ví dụ, backend dùng `X-Forwarded-Proto` để tạo redirect `https://...` hoặc `http://...`. Nếu proxy chuyển tiếp giá trị do client kiểm soát, response có thể có scheme sai. Tương tự, `X-Forwarded-Prefix` có thể làm URL asset hoặc callback được sinh ra với path do attacker chọn.

### 4.2. Ghi đè header bằng giá trị Nginx đã xác định

Với public virtual host có canonical host, cấu hình proxy có thể đặt lại các header:

~~~nginx
proxy_set_header Host              $canonical_cache_host;
proxy_set_header X-Forwarded-Host  $canonical_cache_host;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-Port  $server_port;
proxy_set_header X-Forwarded-For   $remote_addr;
proxy_set_header Forwarded         "";
proxy_set_header X-Original-URL    "";
proxy_set_header X-Rewrite-URL     "";
~~~

Các header không cần thiết được xóa khỏi request gửi upstream bằng giá trị rỗng. Chỉ giữ header mà backend thực sự cần và tạo chúng từ thông tin do proxy tin cậy xác định.

Ở edge nhận request trực tiếp từ client, ví dụ này đặt `X-Forwarded-For` bằng `$remote_addr` để không giữ chuỗi giả mạo do client gửi. Nếu Nginx nằm sau load balancer, chỉ cấu hình real IP module với các proxy CIDR đáng tin; sau khi xác định đúng client address, chuyển giá trị đã xử lý tới backend. Không lấy phần tử tùy ý trong X-Forwarded-For làm client identity.

### 4.3. Không tin forwarded header từ Internet

Không dùng `$http_x_forwarded_host`, `$http_x_forwarded_proto` hoặc `$http_forwarded` làm nguồn sự thật trong cache key hay upstream routing nếu request đến trực tiếp từ client. Những header này chỉ đáng tin khi chúng được một proxy trước đó kiểm soát, proxy đó được xác định trong trust boundary và Nginx xác minh request thực sự đến từ proxy đó.

Nếu có load balancer/CDN phía trước, xác định chính xác header nào nó ghi đè, header nào nó append, dải địa chỉ nào được tin và cách xử lý request đi vòng qua CDN. Không coi tên header là bằng chứng về nguồn gốc.

### 4.4. Unkeyed input

Một **unkeyed input** là đầu vào ảnh hưởng response nhưng không được biểu diễn trong cache key hoặc cache variant. Ví dụ:
- Host/forwarded host dùng tạo absolute URL.
- Header locale làm thay đổi ngôn ngữ response.
- Header chọn tenant hoặc phiên bản API.
- Header Origin làm thay đổi nội dung hoặc CORS response.
- Query parameter bị backend dùng nhưng cache key đã loại bỏ.
- Cookie hoặc identity làm thay đổi dữ liệu tài khoản.

Khi phát hiện unkeyed input, đừng vội thêm toàn bộ giá trị vào key. Xác định xem response đó có nên cache không. Với identity, cookie phiên và quyền truy cập, bypass/no-cache thường an toàn hơn. Với locale hoặc biến thể công khai có tập giá trị hữu hạn, có thể canonicalize và đưa biến thể vào key nếu đã kiểm thử.

## 5. Query string, path và method phải nhất quán

### 5.1. Giữ query string trong cache key

`$request_uri` bao gồm path và query string. Nếu tự viết key bằng `$uri` mà bỏ qua args, hai request có thể va chạm:

~~~http
GET /search?q=nginx HTTP/1.1
~~~

~~~http
GET /search?q=apache HTTP/1.1
~~~

Nếu backend trả kết quả khác nhau nhưng key chỉ dùng `$uri`, request thứ hai có thể nhận kết quả tìm kiếm của request thứ nhất.

Ví dụ key giữ nguyên query:

~~~nginx
proxy_cache_key "$scheme|$canonical_cache_host|$request_uri";
~~~

Nếu cần loại bỏ một số query parameter theo hợp đồng cache, hãy chứng minh backend cũng bỏ qua chúng và thứ tự/duplicate parameter được xử lý nhất quán. Không loại bỏ query chỉ để tăng hit ratio khi chưa biết ứng dụng dùng chúng ra sao.

### 5.2. Query normalization và parameter pollution

Hai URI có thể được backend xử lý tương đương hoặc khác nhau tùy framework:

~~~text
/search?a=1&b=2
/search?b=2&a=1
/search?a=1&a=2
/search?a=2
~~~

Không tự sắp xếp hoặc gộp query parameter trong cache key nếu upstream vẫn phân biệt thứ tự hoặc giá trị lặp. Ngược lại, nếu proxy canonicalize nhưng backend không canonicalize giống vậy, có thể tạo cache poisoning.

Cần kiểm tra:
- Query parameter có phân biệt thứ tự không?
- Tham số lặp được xử lý theo giá trị đầu, cuối hay toàn bộ?
- Encoding `%2F`, `%2e`, dấu `+` và ký tự Unicode được decode ở lớp nào?
- Backend có bỏ qua tham số không biết hay vẫn dùng chúng?
- Cache và backend có cùng quy tắc canonicalization không?

### 5.3. Path normalization

Nginx có biến `$uri` đã được chuẩn hóa trong quá trình xử lý, trong khi `$request_uri` giữ URI request ban đầu gồm args. Path chứa dấu slash lặp, dot segment hoặc percent-encoding có thể được chuẩn hóa khác giữa proxy và backend.

Không trộn một path canonical ở cache key với một path khác được chuyển upstream mà chưa kiểm chứng. Nếu ứng dụng có nhiều đường dẫn alias cho cùng resource, xác định một quy tắc canonical rõ ràng, redirect hoặc normalize đồng nhất tại cùng một tầng.

### 5.4. HTTP method và request body

Nginx proxy cache mặc định chỉ cache GET và HEAD. Không bật cache cho POST hoặc method khác chỉ để tăng hiệu năng. POST có thể chứa body làm thay đổi kết quả nhưng body không nằm trong cache key mặc định. Nếu cần cache một method khác, phải thiết kế semantics idempotent, key đại diện đầy đủ body/input và cơ chế bảo vệ; thông thường nên để method ghi dữ liệu không cache.

~~~nginx
proxy_cache_methods GET HEAD;
~~~

Cấu hình này giữ phạm vi cache ở GET/HEAD. Nó không thay thế việc kiểm tra endpoint có thực sự public và response có phụ thuộc danh tính hay không.

## 6. Tách cache theo người dùng và tenant

### 6.1. Dữ liệu cá nhân không dùng shared cache

Các URL như `/profile`, `/orders`, `/billing` hoặc `/settings` thường trả dữ liệu theo session hoặc Authorization. Không cố cache chúng bằng cách thêm token vào cache key. Cách an toàn là không bật shared cache ở location riêng tư:

~~~nginx
location ^~ /private/ {
    proxy_cache off;
    proxy_pass http://application_backend;
}
~~~

Nếu một URL dưới namespace public có thể trả nội dung khác nhau theo credential, request có credential phải bypass lookup và response tương ứng không được lưu. Dùng cả `proxy_cache_bypass` và `proxy_no_cache` như đã học ở bài loại trừ request đăng nhập.

### 6.2. Tenant header phải được xác thực

Một số ứng dụng chọn tenant qua header như `X-Tenant-ID`. Nếu client có thể tự đặt header và backend dùng nó để chọn dữ liệu, cache có nguy cơ lẫn tenant hoặc cho phép truy cập tenant không được phép.

Không dùng trực tiếp header tùy ý làm cache key hoặc upstream identity. Trước hết, xác thực tenant ở gateway/backend, xác định nguồn header đáng tin, và xóa header client tự gửi nếu cần. Với dữ liệu riêng theo tenant, ưu tiên cache off hoặc bypass/no-cache cho request đã xác thực.

Nếu nội dung thực sự công khai theo tenant và tenant đã được xác minh, có thể canonicalize tenant thành một giá trị hữu hạn rồi đưa vào key:

~~~nginx
map $http_x_tenant_id $public_tenant {
    default "";
    tenant-a tenant-a;
    tenant-b tenant-b;
}

proxy_cache_key "$scheme|$canonical_cache_host|$public_tenant|$request_uri";
~~~

Ví dụ này chỉ phù hợp khi tenant ID được xác minh trước khi cache lookup hoặc chỉ nhận từ một proxy tin cậy. Map chỉ giới hạn giá trị; bản thân nó không xác thực quyền của người gửi. Nếu tenant được suy ra từ token hoặc session, không dùng giá trị do client gửi trực tiếp để chọn cache entry. Nếu `$public_tenant` rỗng, phải từ chối request hoặc bypass và không lưu response; không để mọi tenant không hợp lệ dùng chung một key có thành phần tenant rỗng.

### 6.3. Locale và biến thể công khai

Locale có thể là biến thể hợp lệ để cache nếu nội dung không phụ thuộc user:

~~~nginx
map $http_accept_language $public_locale {
    default en;
    ~*^vi vi;
    ~*^en en;
}
~~~

Khi đó có thể thêm `$public_locale` vào cache key. Tuy nhiên, ví dụ map đơn giản này chỉ phân loại một số giá trị Accept-Language; ứng dụng thực tế cần quy tắc thương lượng ngôn ngữ nhất quán với backend. Không đưa toàn bộ chuỗi header dài vào key nếu chỉ có một số locale được hỗ trợ.

Nếu backend dùng `Vary: Accept-Language`, Nginx mặc định xử lý Vary để tạo biến thể cache theo header được nêu. Response có `Vary: *` không được Nginx cache. Không cấu hình bỏ qua Vary nếu response thực sự thay đổi theo header đó. Dù vậy, Vary không thay thế kiểm soát authorization hoặc tenant identity.

## 7. Cấu hình mẫu: host allowlist và cache public an toàn

Ví dụ sau minh họa một cache zone được dùng chung bởi nhiều virtual host. Cache key có scheme, canonical host và URI; request có Authorization hoặc Cookie bị bypass; response có Set-Cookie không được lưu. Endpoint private không bật cache.

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:100m
        max_size=2g
        inactive=30m
        use_temp_path=off;

    map $host $canonical_cache_host {
        default "";
        app.example.test app.example.test;
        www.example.test app.example.test;
        shop.example.test shop.example.test;
    }

    map $http_authorization $skip_cache_auth {
        default 1;
        ""      0;
    }

    map $http_cookie $skip_cache_cookie {
        default 1;
        ""      0;
    }

    upstream public_origin {
        server 10.80.0.21:8080;
        server 10.80.0.22:8080;
    }

    server {
        listen 443 ssl;
        server_name app.example.test www.example.test;

        ssl_certificate     /etc/nginx/tls/app.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app.key;

        if ($canonical_cache_host = "") {
            return 444;
        }

        location ^~ /public/ {
            proxy_pass http://public_origin;

            proxy_set_header Host              $canonical_cache_host;
            proxy_set_header X-Forwarded-Host  $canonical_cache_host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-Port  $server_port;
            proxy_set_header Forwarded         "";
            proxy_set_header X-Original-URL    "";
            proxy_set_header X-Rewrite-URL     "";

            proxy_cache public_cache;
            proxy_cache_key "$scheme|$canonical_cache_host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 5m;
            proxy_cache_lock on;

            proxy_cache_bypass $skip_cache_auth $skip_cache_cookie;
            proxy_no_cache
                $skip_cache_auth
                $skip_cache_cookie
                $upstream_http_set_cookie;

            add_header X-Cache-Status $upstream_cache_status always;
        }

        location ^~ /private/ {
            proxy_cache off;
            proxy_pass http://public_origin;
        }

        location ^~ /auth/ {
            proxy_cache off;
            proxy_pass http://public_origin;
        }
    }

    server {
        listen 443 ssl default_server;
        server_name _;
        ssl_certificate     /etc/nginx/tls/default.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/default.key;
        return 444;
    }
}
~~~

Địa chỉ backend, hostname và certificate chỉ là giá trị minh họa. Nếu có thêm virtual host `shop.example.test`, cần khai báo server block và certificate tương ứng; map canonical host đã có giá trị riêng cho domain đó. Default server phải được cấu hình phù hợp với TLS listener của môi trường.

### 7.1. Vì sao cache key dùng canonical host?

`$canonical_cache_host` chỉ nhận giá trị trong allowlist. Hai alias của cùng một ứng dụng có thể cùng canonical value; domain khác tenant có value riêng. Cache key và Host gửi upstream dùng cùng giá trị, tránh trường hợp cache tách theo một domain nhưng backend lại xử lý theo domain khác.

### 7.2. Vì sao không thêm forwarded headers vào key?

Cấu hình đặt lại hoặc xóa các forwarded headers mà backend có thể dùng để tạo response. Như vậy, client không thể thay đổi nội dung qua một forwarded header không nằm trong key. Nếu backend cần một forwarded header khác, hãy xác định giá trị đáng tin và ghi đè nó; không chuyển tiếp nguyên văn input của client.

### 7.3. Cấu hình không tự làm endpoint thành public

Prefix `/public/` chỉ là quy ước URL. Backend vẫn phải bảo đảm response thực sự giống nhau cho mọi người dùng. Nếu response phụ thuộc quyền, tenant đã xác thực, cookie hoặc token, hãy chuyển endpoint sang location private hoặc thêm điều kiện bypass/no-cache tương ứng.

## 8. Kiểm thử cache key và nguy cơ poisoning

Kiểm thử cần xác minh cả cache status lẫn body thực nhận. Dùng dữ liệu thử nghiệm không nhạy cảm và một cache zone dành riêng cho lab.

### 8.1. So sánh hai hostname

Gửi cùng path tới hai domain có nội dung khác nhau:

~~~bash
curl -i --resolve shop-a.example.test:443:192.0.2.10 \
  https://shop-a.example.test/offers

curl -i --resolve shop-b.example.test:443:192.0.2.10 \
  https://shop-b.example.test/offers
~~~

Thay IP minh họa bằng địa chỉ lab. Kỳ vọng:
- Host A và Host B được route tới đúng virtual host.
- Cache key chứa canonical host hoặc một giá trị host tương đương đã được xác thực.
- Response của A không được trả cho B.
- Gọi lại từng URL có thể tạo HIT riêng trong đúng host variant.

Nếu hai alias được chủ ý canonicalize về cùng host, xác minh rằng chúng thật sự có cùng nội dung và cùng chính sách truy cập.

### 8.2. Thử Host không nằm trong allowlist

~~~bash
curl -i --resolve attacker.example:443:192.0.2.10 \
  https://attacker.example/offers
~~~

Kỳ vọng: request không vào virtual host có cache; default server từ chối hoặc đóng kết nối theo cấu hình. Nếu certificate của default server không khớp hostname thử nghiệm, TLS client có thể dừng ở lỗi xác minh trước khi nhận HTTP response 444; dùng certificate lab phù hợp và kiểm tra error/access log để xác nhận default server đã xử lý request. Không tắt xác minh TLS để kết luận production an toàn.

### 8.3. Thử forwarded header giả mạo

~~~bash
curl -i https://app.example.test/public/catalog \
  -H "X-Forwarded-Host: attacker.example" \
  -H "X-Forwarded-Proto: http" \
  -H "Forwarded: host=attacker.example;proto=http"
~~~

Kỳ vọng:
- Backend chỉ nhận canonical host và scheme do Nginx đặt.
- Response không chứa absolute URL hoặc redirect trỏ tới `attacker.example`.
- Request giả mạo không tạo cache entry khác hoặc đầu độc response của request bình thường.

Kiểm tra log/backend test endpoint để xác nhận giá trị header upstream. Chỉ nhìn response status là chưa đủ.

### 8.4. Thử query khác nhau và tham số lặp

~~~bash
curl -i "https://app.example.test/public/search?q=nginx"
curl -i "https://app.example.test/public/search?q=apache"
curl -i "https://app.example.test/public/search?a=1&b=2"
curl -i "https://app.example.test/public/search?b=2&a=1"
curl -i "https://app.example.test/public/search?a=1&a=2"
~~~

Kỳ vọng: nếu backend trả nội dung khác nhau, cache key cũng phải phân biệt các request đó hoặc endpoint phải bypass cache. Nếu backend canonicalize query, hãy chứng minh quy tắc cache và backend tương ứng.

### 8.5. Thử Authorization, cookie và tenant

~~~bash
curl -i https://app.example.test/public/catalog \
  -H "Authorization: Bearer test-user-A"

curl -i https://app.example.test/public/catalog \
  -H "Authorization: Bearer test-user-B"

curl -i https://app.example.test/public/catalog \
  -H "Cookie: sessionid=test-session-A"

curl -i https://app.example.test/public/catalog \
  -H "Cookie: sessionid=test-session-B"
~~~

Kỳ vọng: request mang Authorization hoặc Cookie bypass lookup và response không được lưu. Với tenant header, dùng các tenant test đã được backend xác minh; không dùng ID giả để giả định đã kiểm tra authorization.

### 8.6. Test matrix

| Biến thể | Request A | Request B | Điều phải chứng minh |
|---|---|---|---|
| Host | shop-a | shop-b | Không dùng chung response nếu nội dung khác |
| Scheme | HTTP | HTTPS | Key hoặc redirect canonical xử lý nhất quán |
| Forwarded host | canonical | attacker-supplied | Backend chỉ tin giá trị proxy đã đặt |
| Query | q=nginx | q=apache | Response khác không va chạm key |
| Query order | a=1&b=2 | b=2&a=1 | Cache và backend cùng quy tắc chuẩn hóa |
| Authorization | user A | user B | Cả hai bypass shared cache |
| Cookie | session A | session B | Không lẫn response giữa session |
| Tenant | tenant A | tenant B | Chỉ cache biến thể tenant đã xác minh hoặc tắt cache |
| Unknown Host | allowed | unknown | Host không hợp lệ không vào cacheable vhost |

Sau mỗi cặp request, lặp lại request A và B để xem HIT/MISS/BYPASS và so sánh body. Cache status chỉ là tín hiệu; tiêu chí quyết định là đúng nội dung và đúng phạm vi chia sẻ.

## 9. Logging và quan sát cache key an toàn

Có thể ghi cache status, host đã canonicalize và URI path để điều tra collision mà không ghi credential:

~~~nginx
log_format cache_key_audit
    'host="$host" canonical="$canonical_cache_host" '
    'uri="$uri" status=$status '
    'cache="$upstream_cache_status" '
    'upstream="$upstream_addr" '
    'request_time=$request_time';

access_log /var/log/nginx/cache-key-audit.log cache_key_audit;
~~~

Các trường hữu ích:
- `$host`: host Nginx dùng để xử lý request.
- `$canonical_cache_host`: host sau allowlist map.
- `$uri`: URI path đã chuẩn hóa, không chứa query string.
- `$upstream_cache_status`: HIT, MISS, BYPASS, EXPIRED, STALE, UPDATING hoặc REVALIDATED.
- `$upstream_addr`: upstream nhận request khi có proxy.
- `$status` và `$request_time`: HTTP status và thời gian xử lý.

Không ghi `$http_authorization`, `$http_cookie`, token, session ID hoặc toàn bộ request headers. Query string có thể chứa email, token reset hoặc dữ liệu cá nhân; nếu cần log query để debug, hãy redact tham số nhạy cảm ở ứng dụng/log pipeline thay vì ghi nguyên `$request_uri`.

Cache key không nên được in ra log nếu nó có chứa tenant identifier hoặc giá trị nhạy cảm. Ghi canonical category hoặc cờ phân loại đã được làm sạch sẽ an toàn hơn. Không dùng raw cache key làm metric label vì cardinality có thể tăng không giới hạn.

### 9.1. Kiểm tra cấu hình thực tế

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` kiểm tra cú pháp và các tham chiếu file. `nginx -T` in cấu hình đã nạp sau include, giúp xác định:
- Server block nào là default server.
- Hostname nào thuộc từng virtual host.
- Cache zone và cache key nào được áp dụng.
- Location nào đang bật hoặc tắt proxy cache.
- Header nào được ghi đè hoặc xóa.
- Có `proxy_ignore_headers` hoặc cấu hình cache rộng nào làm thay đổi policy không.

Sau khi thay đổi, reload theo quy trình triển khai của môi trường. Không kiểm tra riêng một snippet nếu còn include hoặc location khác có thể ghi đè hành vi.

## 10. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Domain B nhận HTML/branding của domain A | Cache key thiếu host hoặc canonical map gộp sai alias | So sánh cache key, host map và response từng domain |
| Request có Host lạ vào vhost có cache | Default server hoặc server_name xử lý Host chưa chặt | `nginx -T`, thử Host không nằm allowlist |
| Response có link tới domain attacker | Backend tin X-Forwarded-Host/Forwarded do client gửi | Kiểm tra header upstream và absolute URL trong body |
| Redirect dùng scheme sai | X-Forwarded-Proto không được proxy ghi đè | Kiểm tra scheme client, TLS termination và header upstream |
| Search query A nhận kết quả query B | Cache key bỏ query string hoặc normalize sai | So sánh `$request_uri` và `$uri` trong key |
| Query có tham số lặp tạo nội dung khác nhưng chung key | Cache/backend xử lý duplicate parameters khác nhau | Thử query order và tham số lặp |
| User A và B nhận cùng dữ liệu | Cache endpoint riêng tư hoặc thiếu bypass/no-cache | Kiểm tra Authorization, cookie, tenant và location |
| Locale bị trộn | Response thay đổi theo Accept-Language nhưng cache không tách variant | Kiểm tra Vary hoặc locale canonical key |
| Một alias tạo quá nhiều cache entry | Host chưa canonicalize theo alias policy | Rà soát map canonical host |
| Cache status luôn MISS | Key biến động, TTL/response header hoặc upstream không cho cache | Xem key inputs, Cache-Control, Set-Cookie và log |
| Header lạ không có tác dụng với backend | Nginx đã ghi đè hoặc xóa header | Kiểm tra cấu hình proxy_set_header và log backend |

Nếu phát hiện poisoning hoặc lẫn dữ liệu, xử lý theo thứ tự:
1. Tắt cache ở location bị ảnh hưởng hoặc bật bypass trong lúc điều tra.
2. Xác định các cache key/host/variant đã bị ảnh hưởng.
3. Purge cache entry theo cơ chế có kiểm soát hoặc thay cache zone/path nếu cần.
4. Sửa host allowlist, forwarded headers, cache key và cache scope.
5. Kiểm thử lại bằng domain, query và danh tính độc lập.
6. Rà soát CDN, browser và cache ở tầng khác; sửa Nginx không tự xóa entry đã lưu ở nơi khác.

Không chỉ purge rồi bật lại cache với cùng policy. Nếu chưa sửa nguồn collision/unkeyed input, response có thể bị đầu độc trở lại.

## 11. Checklist trước khi bật shared cache

1. Domain có được giới hạn bằng server_name và default server không?
2. Cache key có chứa canonical host khi response phụ thuộc public hostname không?
3. Các alias chỉ được gộp nếu thực sự cùng nội dung và chính sách truy cập?
4. Backend nhận Host và forwarded headers đã được Nginx xác định chưa?
5. Client có thể tự gửi X-Forwarded-Host, X-Forwarded-Proto hoặc Forwarded tới backend không?
6. Có header nào ảnh hưởng response nhưng không nằm trong cache key hoặc Vary không?
7. Query string có được giữ trong key khi backend dùng query để tạo response không?
8. Cache và backend có cùng quy tắc xử lý query lặp, encoding và path normalization không?
9. Có bật cache cho method ngoài GET/HEAD không? Nếu có, đã đánh giá body và idempotency chưa?
10. Dữ liệu theo user/session/tenant đã bypass hoặc cache off chưa?
11. Tenant header có được xác minh trước khi dùng trong key hoặc routing không?
12. Locale hoặc biến thể công khai có được canonicalize thành tập giá trị hữu hạn không?
13. Backend có trả Vary, Cache-Control, Set-Cookie đúng semantics không?
14. Có vô tình bỏ qua Vary hoặc Cache-Control bằng proxy_ignore_headers không?
15. Log có ghi token, cookie, query nhạy cảm hoặc raw cache key không?
16. Đã thử hai hostname, hai query, hai user và một Host không hợp lệ chưa?
17. Đã kiểm tra cache body thực nhận sau cả MISS và HIT chưa?
18. Có quy trình purge cache cũ và rà soát CDN/browser cache khi phát hiện poisoning không?

## 12. Bài tập thực hành và tự kiểm tra

1. Phân biệt cache poisoning, cache collision và cache deception.
2. Nêu cache key mặc định của Nginx proxy cache và giải thích từng biến.
3. Vì sao `$proxy_host` không thay thế public hostname trong hệ thống nhiều virtual host?
4. So sánh `$host`, `$http_host`, `$server_name` và `$proxy_host`.
5. Hai domain cùng proxy tới một upstream group và cùng URI. Khi nào cache key mặc định có thể gây lẫn nội dung?
6. Viết `proxy_cache_key` có scheme, canonical host và request URI.
7. Vì sao thêm raw Host header vào cache key chưa đủ để chống Host poisoning?
8. Thiết kế map allowlist canonical host cho hai domain và một alias.
9. Cấu hình default server để từ chối Host không được phép. Vì sao `server_name _;` tự nó không làm server thành default?
10. Backend tạo absolute URL từ X-Forwarded-Host. Kẻ tấn công có thể thao túng response thế nào nếu proxy chuyển tiếp header nguyên vẹn?
11. Viết các `proxy_set_header` để ghi đè Host, X-Forwarded-Host và X-Forwarded-Proto.
12. Vì sao không tin `$http_x_forwarded_host` từ request Internet?
13. Giải thích unkeyed input và nêu bốn ví dụ có thể làm response khác nhau.
14. Vì sao `$request_uri` phù hợp hơn `$uri` nếu query string ảnh hưởng response?
15. Backend xử lý `a=1&a=2` khác `a=2`. Rủi ro nếu cache key loại query là gì?
16. Vì sao proxy và backend phải canonicalize path/query nhất quán?
17. Vì sao không nên bật proxy cache cho POST chỉ để tăng hit ratio?
18. Một ứng dụng chọn tenant bằng X-Tenant-ID. Cần xác thực và cache policy ra sao?
19. Khi nào có thể cache nội dung công khai theo tenant hoặc locale?
20. Vary: Accept-Language giúp gì và vì sao Vary không thay thế authorization?
21. Thiết kế test với shop-a và shop-b trên cùng IP để chứng minh không lẫn cache.
22. Viết curl test gửi X-Forwarded-Host giả mạo và xác minh backend không tin giá trị đó.
23. Hai query khác nhau nhận cùng body dù backend trả kết quả khác. Những thành phần cache key nào cần kiểm tra?
24. Đọc access log có canonical host và upstream_cache_status. Làm thế nào phát hiện collision mà không ghi token/cookie?
25. Khi phát hiện cache poisoning, vì sao chỉ purge cache mà không sửa nguồn collision là chưa đủ?

Khi hoàn tất lab, lưu lại **hostname đầu vào**, **canonical host**, **URI/query đã thử**, **forwarded headers**, **cache status**, **upstream**, **HTTP status** và **body thực nhận**. Dùng credential và tenant test giả lập; không ghi token hoặc session ID thật vào báo cáo. Mục tiêu là chứng minh mọi response được cache trong đúng domain, đúng biến thể công khai và đúng phạm vi chia sẻ.
