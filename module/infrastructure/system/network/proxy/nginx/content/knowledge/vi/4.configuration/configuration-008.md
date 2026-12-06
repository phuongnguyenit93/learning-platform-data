# Đường dẫn tuyệt đối, đường dẫn tương đối và tiền tố cấu hình trong Nginx

## 1. Một đường dẫn ngắn có thể trỏ đến nhiều nơi

Giả sử Nginx có cấu hình:

~~~nginx
server {
    listen 8080;
    server_name app.example.test;
    root html;
    access_log logs/access.log;
}
~~~

Đọc riêng đoạn này, ta chưa thể khẳng định Nginx sẽ tìm tệp web trong <code>/etc/nginx/html</code> hay ghi access log vào <code>/etc/nginx/logs</code>. Hai đường dẫn <code>html</code> và <code>logs/access.log</code> là **đường dẫn tương đối**; Nginx phải có một điểm gốc để chuyển chúng thành đường dẫn hệ thống tệp thực tế.

Trong Nginx, điểm gốc quan trọng đó được gọi là **prefix** (tiền tố đường dẫn). Ngoài ra còn có **configuration prefix**, liên quan đến vị trí của tệp cấu hình chính và cách giải quyết các đường dẫn <code>include</code>. Phân biệt hai khái niệm này giúp tránh những sự cố thường gặp:

- Cấu hình chạy trên máy A nhưng sang máy B báo không tìm thấy chứng chỉ, file include hoặc thư mục cache.
- <code>nginx -t</code> thành công nhưng request trả 404 vì <code>root</code> trỏ sai thư mục.
- Một file <code>server</code> được tách vào <code>conf.d</code> khiến tác giả tưởng <code>include</code> tương đối với thư mục của file vừa tách.
- Chạy Nginx với <code>-p</code> để thử nghiệm vô tình thay đổi vị trí log, PID hoặc tệp tạm.
- Một máy Nginx được cài bằng package dùng các đường dẫn khác với bản tự biên dịch.

Trong module <code>NETWORK_PROXY_NGINX</code>, hiểu đường dẫn là kỹ năng nền tảng khi triển khai web server và reverse proxy, virtual host, upstream, TLS/HTTPS, proxy cache, logging và chẩn đoán lỗi trước backend.

**Sau bài này**, người học cần phân biệt được đường dẫn tuyệt đối và tương đối, giải thích vai trò của <code>-p</code>/<code>-c</code>, dự đoán nơi Nginx đọc hoặc ghi file theo từng directive, và kiểm chứng đường dẫn hiệu lực trên một bản cài thực tế.

## 2. Ba loại “đường dẫn” dễ bị nhầm lẫn

Một file cấu hình Nginx có thể chứa đường dẫn hệ thống tệp, URI HTTP và địa chỉ upstream. Chúng không dùng chung một quy tắc giải quyết.

| Biểu thức | Loại | Ý nghĩa |
| --- | --- | --- |
| <code>/srv/www/site/index.html</code> | Đường dẫn hệ thống tệp tuyệt đối (Linux) | Bắt đầu từ gốc <code>/</code> của hệ thống tệp |
| <code>html</code> | Đường dẫn hệ thống tệp tương đối | Cần gốc tham chiếu phù hợp do Nginx/directive xác định |
| <code>logs/access.log</code> | Đường dẫn hệ thống tệp tương đối | Dùng cho vị trí file log, không phải URL |
| <code>/api/users</code> trong <code>location</code> | URI request | Dùng để chọn quy tắc xử lý HTTP |
| <code>/api/</code> sau <code>proxy_pass http://backend/;</code> | Thành phần URI ở đích proxy | Tham gia quy tắc chuyển đổi URI, không phải thư mục trên đĩa |
| <code>http://127.0.0.1:8080</code> | Địa chỉ upstream | Backend nhận request qua mạng |
| <code>unix:/run/app/backend.sock</code> | Endpoint socket | Một kết nối qua Unix-domain socket, không phải document root |

Trong bài này, **“tuyệt đối” và “tương đối” chủ yếu nói về đường dẫn hệ thống tệp của Nginx trên Linux**. Các ví dụ giả định Nginx chạy trên Linux; trên Windows cú pháp file path và bản phân phối có thể khác.

### Đường dẫn tuyệt đối

Ví dụ:

~~~nginx
root /srv/www/site;
access_log /var/log/nginx/site.access.log;
error_log /var/log/nginx/site.error.log warn;
ssl_certificate /etc/nginx/tls/fullchain.pem;
ssl_certificate_key /etc/nginx/tls/privkey.pem;
~~~

Các đường dẫn trên được xác định từ gốc filesystem. Đổi prefix Nginx không làm chúng tự chuyển sang một thư mục khác. Để chạy đúng, file hoặc thư mục tương ứng phải tồn tại, và tiến trình Nginx phải có quyền truy cập phù hợp.

### Đường dẫn tương đối

Ví dụ:

~~~nginx
root html;
access_log logs/site.access.log;
pid logs/nginx.pid;
~~~

Đây là các đường dẫn chưa có dấu <code>/</code> ở đầu. Với những directive file path như <code>root</code>, log và PID, Nginx thường giải quyết chúng dựa trên **runtime prefix**. Riêng <code>include</code> có cơ chế tham chiếu tới **thư mục chứa cấu hình chính**; cần xét riêng ở phần sau.

Không nên lấy thư mục đang đứng khi gõ lệnh ở terminal (<code>pwd</code>) làm đáp án mặc định cho mọi đường dẫn Nginx. Chạy lệnh từ thư mục khác không đồng nghĩa tất cả đường dẫn tương đối trong cấu hình sẽ thay đổi theo thư mục đó.

## 3. Runtime prefix và configuration prefix

### 3.1. Runtime prefix: gốc cho nhiều đường dẫn Nginx

Runtime prefix thường được xác định khi biên dịch/cài đặt Nginx, hoặc được chỉ định lúc chạy bằng tùy chọn <code>-p</code>. Trên một máy tự biên dịch, prefix mặc định có thể là <code>/usr/local/nginx/</code>; package Linux thường đặt binary, file cấu hình, log và dữ liệu ở các đường dẫn khác nhau.

Ví dụ:

~~~bash
nginx -p /srv/nginx-lab/ -c conf/nginx.conf -t
~~~

Trong lệnh này, <code>-p /srv/nginx-lab/</code> đặt runtime prefix thành <code>/srv/nginx-lab/</code>. Nếu config dùng <code>root www;</code>, đường dẫn tệp web dự kiến nằm dưới <code>/srv/nginx-lab/www/</code>. Nếu dùng <code>access_log logs/access.log;</code>, đường dẫn log dự kiến là <code>/srv/nginx-lab/logs/access.log</code>.

<code>-p</code> không chỉ thay đổi chỗ đọc cấu hình; nó có thể tác động đến nhiều file path tương đối như log, PID, tệp tạm hoặc cache. Các path tuyệt đối vẫn giữ vị trí của chúng.

### 3.2. Configuration file: tùy chọn <code>-c</code>

Tùy chọn <code>-c</code> chỉ định **tệp cấu hình chính**:

~~~bash
nginx -c /etc/nginx/nginx.conf -t
~~~

Nếu đường dẫn sau <code>-c</code> là **tuyệt đối**, Nginx dùng đúng vị trí đó. Nếu nó là **tương đối**, Nginx giải quyết nó theo runtime prefix đã xác định:

~~~bash
nginx -p /srv/nginx-lab/ -c conf/nginx.conf -t
~~~

Tệp cấu hình chính trong ví dụ là <code>/srv/nginx-lab/conf/nginx.conf</code>.

### 3.3. Configuration prefix: gốc tham chiếu cho include

Sau khi xác định đường dẫn của cấu hình chính, Nginx còn có **configuration prefix**: thư mục chứa file cấu hình chính. Các tên file tương đối trong directive <code>include</code> được giải quyết theo configuration prefix này.

Với lệnh:

~~~bash
nginx -p /srv/nginx-lab/ -c conf/nginx.conf -t
~~~

ta có:

| Thành phần | Giá trị trong ví dụ |
| --- | --- |
| Runtime prefix | <code>/srv/nginx-lab/</code> |
| File cấu hình chính | <code>/srv/nginx-lab/conf/nginx.conf</code> |
| Configuration prefix | <code>/srv/nginx-lab/conf/</code> |
| <code>include conf.d/*.conf;</code> | Tìm trong <code>/srv/nginx-lab/conf/conf.d/</code> |
| <code>root www;</code> | Dùng document root <code>/srv/nginx-lab/www/</code> |
| <code>access_log logs/access.log;</code> | Ghi vào <code>/srv/nginx-lab/logs/access.log</code> |

**Điểm mấu chốt:** trong cùng một file, <code>include conf.d/*.conf;</code> và <code>root www;</code> có thể lấy **hai thư mục gốc khác nhau**. Vì vậy không thể giải quyết mọi đường dẫn tương đối chỉ bằng một phép “nối với thư mục chứa file đang đọc”.

## 4. Không suy đoán cấu trúc thư mục dựa vào hệ điều hành

Một bản cài qua package có thể đặt:

- File cấu hình chính trong <code>/etc/nginx/nginx.conf</code>.
- Các tệp virtual host trong <code>/etc/nginx/conf.d/</code> hoặc một cơ chế include khác.
- Access/error log trong <code>/var/log/nginx/</code>.
- Tệp PID trong một thư mục chạy hệ thống như <code>/run/</code>.
- Web root trong <code>/usr/share/nginx/html/</code> hoặc thư mục ứng dụng.

Đó là **các ví dụ phổ biến**, không phải hợp đồng cố định giữa mọi bản Nginx. Có bản đặt prefix vào <code>/usr/share/nginx/</code> trong khi cấu hình chính vẫn ở <code>/etc/nginx/nginx.conf</code>; một bản build thủ công có thể dùng <code>/usr/local/nginx/</code>.

Để biết cách biên dịch binary đang dùng, kiểm tra:

~~~bash
nginx -V 2>&1
~~~

Dòng <code>configure arguments</code> có thể chứa các tùy chọn như:

~~~text
--prefix=/usr/share/nginx
--conf-path=/etc/nginx/nginx.conf
--error-log-path=/var/log/nginx/error.log
--http-log-path=/var/log/nginx/access.log
--pid-path=/run/nginx.pid
--modules-path=/usr/lib/nginx/modules
~~~

Những dòng trên minh họa **các tham số build có thể gặp**, không khẳng định máy của người học có chính các giá trị đó.

| Tham số / tùy chọn | Vai trò |
| --- | --- |
| <code>--prefix=...</code> | Prefix được chọn khi build |
| <code>--conf-path=...</code> | Vị trí cấu hình chính mặc định của bản build |
| <code>--error-log-path=...</code> | Đường dẫn error log mặc định theo bản build |
| <code>--http-log-path=...</code> | Đường dẫn HTTP access log mặc định theo bản build |
| <code>--pid-path=...</code> | Vị trí PID mặc định theo bản build |
| <code>--modules-path=...</code> | Thư mục module động theo cấu hình build |
| <code>nginx -p PREFIX</code> | Ghi đè runtime prefix khi chạy lệnh |
| <code>nginx -c FILE</code> | Chọn tệp cấu hình chính cụ thể |

Đường dẫn mặc định từ build có thể bị directive trong cấu hình hoặc tùy chọn lúc khởi động thay thế. Để xác định một file thực tế đang dùng, cần xét **cả build options, tham số khởi động và các directive hiện hữu**.

## 5. Thực hành: dựng một cây thư mục Nginx dễ kiểm tra

Giả sử có môi trường thử nghiệm với cấu trúc sau:

~~~text
/srv/nginx-lab/
├── conf/
│   ├── nginx.conf
│   ├── conf.d/
│   │   └── site.conf
│   └── snippets/
│       └── proxy-headers.conf
├── www/
│   ├── index.html
│   └── assets/
│       └── logo.svg
├── logs/
└── cache/
~~~

Các tệp và thư mục trong sơ đồ là giả định phục vụ bài học. Nginx không tự sinh toàn bộ cấu trúc trên. Thư mục log/cache phải được tạo trước và tiến trình cần có quyền ghi phù hợp.

### Tệp <code>/srv/nginx-lab/conf/nginx.conf</code>

~~~nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log warn;

events {
    worker_connections 512;
}

http {
    access_log logs/access.log;

    include conf.d/*.conf;
}
~~~

Các đường dẫn được giải quyết thành:

- <code>logs/nginx.pid</code> → <code>/srv/nginx-lab/logs/nginx.pid</code>.
- <code>logs/error.log</code> → <code>/srv/nginx-lab/logs/error.log</code>.
- <code>logs/access.log</code> → <code>/srv/nginx-lab/logs/access.log</code>.
- <code>conf.d/*.conf</code> → các tệp phù hợp dưới <code>/srv/nginx-lab/conf/conf.d/</code>.

### Tệp <code>/srv/nginx-lab/conf/conf.d/site.conf</code>

~~~nginx
server {
    listen 127.0.0.1:8088;
    server_name app.example.test;

    root www;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }

    location /api/ {
        include snippets/proxy-headers.conf;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

### Tệp <code>/srv/nginx-lab/conf/snippets/proxy-headers.conf</code>

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

Giờ kiểm tra ba request:

| Request | Nginx xử lý |
| --- | --- |
| <code>GET /</code> | Tìm tệp index trong document root <code>/srv/nginx-lab/www/</code> |
| <code>GET /assets/logo.svg</code> | Tìm <code>/srv/nginx-lab/www/assets/logo.svg</code> |
| <code>GET /api/users</code> | Chuyển request HTTP tới <code>127.0.0.1:9000</code>; không dùng document root để tìm file API |

Do <code>proxy_pass</code> trong ví dụ không chứa URI thay thế ở cuối địa chỉ upstream, URI <code>/api/users</code> được chuyển tới backend theo quy tắc proxy tương ứng.

**Điểm dễ sai:** <code>site.conf</code> được lưu trong <code>conf/conf.d</code>, nhưng <code>include snippets/proxy-headers.conf;</code> vẫn tìm file dưới <code>/srv/nginx-lab/conf/snippets/</code>, **không phải** <code>/srv/nginx-lab/conf/conf.d/snippets/</code>. Configuration prefix được xác định từ cấu hình chính, không thay đổi mỗi khi Nginx đi vào một file include lồng nhau.

Để kiểm tra cấu hình mà chưa khởi chạy dịch vụ demo:

~~~bash
nginx -p /srv/nginx-lab/ -c conf/nginx.conf -t
~~~

Khi muốn in các file cấu hình được đọc:

~~~bash
nginx -p /srv/nginx-lab/ -c conf/nginx.conf -T
~~~

Các lệnh này giả định người dùng có Nginx và các tệp minh họa đã được chuẩn bị. Trong lab riêng, Nginx phải có quyền mở những file cần thiết; <code>-t</code> có thể thất bại vì đường dẫn hoặc quyền truy cập dù cấu trúc directive hợp lệ.

## 6. Vì sao <code>include</code> không tương đối với file đang include?

Hình dung cấu hình chính có:

~~~nginx
# /srv/nginx-lab/conf/nginx.conf
http {
    include conf.d/*.conf;
}
~~~

Và một file trong <code>conf.d</code> có:

~~~nginx
# /srv/nginx-lab/conf/conf.d/site.conf
server {
    include snippets/site-common.conf;
}
~~~

Đường dẫn tương đối của <code>include snippets/site-common.conf;</code> vẫn được giải quyết dựa trên **configuration prefix của file chính**. Nginx tìm:

~~~text
/srv/nginx-lab/conf/snippets/site-common.conf
~~~

Nếu file thực tế nằm ở <code>/srv/nginx-lab/conf/conf.d/snippets/site-common.conf</code>, cần sửa đường dẫn include hoặc dùng đường dẫn tuyệt đối.

Điều này cũng áp dụng khi cấu hình được phân chia thành nhiều file <code>server</code> và <code>upstream</code>. Việc di chuyển một file cấu hình con không biến thư mục của file đó thành prefix mới.

### Include có wildcard

~~~nginx
include conf.d/*.conf;
~~~

Ký tự <code>*</code> cho phép chọn nhiều file. Dùng wildcard rất tiện khi triển khai nhiều virtual host, nhưng việc cấu hình đúng cú pháp không đảm bảo mọi file mong đợi đã được include. Nếu pattern không khớp tệp nào, cấu hình có thể vẫn hợp lệ nhưng virtual host mong đợi không được nạp. Phải kiểm tra nội dung thực sự được Nginx đọc.

Lệnh <code>nginx -T</code> hữu ích vì in nội dung cấu hình và các file include; tuy nhiên nó **không tính sẵn** mọi giá trị mặc định hoặc mọi đường dẫn hiệu lực. Cần tự đối chiếu cách giải quyết path với file thực tế.

## 7. <code>root</code>, <code>alias</code> và URI HTTP là các cơ chế khác nhau

Đối với web server, việc đường dẫn trên đĩa phụ thuộc prefix chưa phải toàn bộ câu chuyện. Sau khi xác định document root, Nginx còn ánh xạ **URI** thành đường dẫn tệp.

### 7.1. <code>root</code>: nối phần URI vào document root

~~~nginx
server {
    listen 8080;
    server_name app.example.test;
    root /srv/www/site;

    location /images/ {
        try_files $uri =404;
    }
}
~~~

Với request <code>GET /images/cat.png</code>, Nginx tìm:

~~~text
/srv/www/site/images/cat.png
~~~

Nếu thay <code>root /srv/www/site;</code> bằng <code>root www;</code> trong môi trường lab có prefix <code>/srv/nginx-lab/</code>, kết quả sẽ là:

~~~text
/srv/nginx-lab/www/images/cat.png
~~~

**Cách tính có hai bước:** giải quyết <code>root</code> nếu nó tương đối, sau đó nối phần URI vào document root theo ngữ nghĩa của directive.

### 7.2. <code>alias</code>: thay phần tiền tố URI khớp location

~~~nginx
location /images/ {
    alias /srv/shared/pictures/;
}
~~~

Với cùng request <code>/images/cat.png</code>, Nginx tìm:

~~~text
/srv/shared/pictures/cat.png
~~~

<code>alias</code> thay phần <code>/images/</code> bằng thư mục chỉ định. Trong dạng location tiền tố có dấu <code>/</code> cuối, nên dùng dấu <code>/</code> cuối ở giá trị <code>alias</code> như ví dụ để tránh nối đường dẫn ngoài ý muốn.

| Cấu hình | Request | Tệp đích |
| --- | --- | --- |
| <code>root /srv/www/site;</code> | <code>/images/cat.png</code> | <code>/srv/www/site/images/cat.png</code> |
| <code>root www;</code>, prefix <code>/srv/nginx-lab/</code> | <code>/images/cat.png</code> | <code>/srv/nginx-lab/www/images/cat.png</code> |
| <code>location /images/ { alias /srv/shared/pictures/; }</code> | <code>/images/cat.png</code> | <code>/srv/shared/pictures/cat.png</code> |

Như vậy, biết prefix mới chỉ giúp giải quyết giá trị file path tương đối. Muốn biết request được phục vụ từ file nào, còn phải xác định <code>server</code>, <code>location</code> và directive ánh xạ tệp có hiệu lực.

### 7.3. <code>try_files</code> không tìm trong thư mục cấu hình

Ví dụ:

~~~nginx
root /srv/www/site;

location / {
    try_files $uri $uri/ /index.html;
}
~~~

<code>try_files</code> kiểm tra các ứng viên theo ngữ cảnh <code>root</code>/<code>alias</code> có hiệu lực, sau đó có thể thực hiện internal redirect. Nó không lấy thư mục chứa <code>nginx.conf</code> làm gốc tìm file chỉ vì tên file đang có trong cấu hình.

Với ứng dụng single-page, <code>/index.html</code> cuối cùng trong ví dụ là URI để chuyển xử lý nội bộ; nó không phải chỉ thị “mở trực tiếp file <code>/index.html</code> ở gốc filesystem”.

## 8. Nhóm đường dẫn thường gặp trong hệ thống reverse proxy

Các thành phần khác nhau của module sử dụng đường dẫn cho những mục đích khác nhau:

| Chức năng | Ví dụ directive | Tác động khi dùng path tương đối |
| --- | --- | --- |
| Static web server | <code>root www;</code> | Document root phụ thuộc prefix và ánh xạ URI |
| Static file theo location | <code>alias /srv/files/;</code> | Ví dụ tuyệt đối nên không đổi theo prefix |
| Access log | <code>access_log logs/access.log;</code> | Đường dẫn file log phụ thuộc prefix |
| Error log | <code>error_log logs/error.log warn;</code> | Đường dẫn file log phụ thuộc prefix |
| PID của master | <code>pid logs/nginx.pid;</code> | File PID phụ thuộc prefix |
| Proxy cache | <code>proxy_cache_path cache/proxy ...;</code> | Vị trí dữ liệu cache phụ thuộc prefix |
| Tệp tạm | <code>client_body_temp_path temp/client;</code> | Vị trí lưu tạm phụ thuộc prefix |
| HTTPS | <code>ssl_certificate /etc/nginx/tls/fullchain.pem;</code> | Ví dụ tuyệt đối, độc lập với prefix |
| Module động | <code>load_module /usr/lib/nginx/modules/ngx_stream_module.so;</code> | Đường dẫn tuyệt đối xác định file module cụ thể |
| File cấu hình bổ sung | <code>include conf.d/*.conf;</code> | Dựa trên configuration prefix, khác các mục còn lại |

Khi dùng cache, cần đặc biệt chú ý đường dẫn lưu dữ liệu trên đĩa. Ví dụ, đặt trong context <code>http</code>:

~~~nginx
proxy_cache_path cache/proxy
    levels=1:2
    keys_zone=public_cache:10m
    max_size=512m
    inactive=10m;
~~~

Nếu runtime prefix là <code>/srv/nginx-lab/</code>, cache sẽ nằm dưới <code>/srv/nginx-lab/cache/proxy/</code>. Nếu chuyển sang prefix khác, Nginx có thể coi một thư mục khác là vùng cache. Điều đó gây tăng lượt cache MISS, mất dữ liệu cache cũ từ góc nhìn runtime mới hoặc lỗi quyền ghi. Đừng nhầm <code>keys_zone</code> (vùng bộ nhớ chia sẻ lưu metadata) với thư mục dữ liệu cache trên đĩa.

### HTTPS và đường dẫn chứng chỉ

Ví dụ:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8080;
    }
}
~~~

Đường dẫn chứng chỉ trong ví dụ chỉ để minh họa: tệp cần tồn tại, chứng chỉ phải hợp lệ với hostname, và khóa riêng phải được bảo vệ bằng quyền truy cập phù hợp. Với nhiều môi trường hoặc hệ thống phát hành chứng chỉ tự động, đường dẫn tuyệt đối thường giúp giảm mơ hồ. Việc dùng đường dẫn tuyệt đối không tự cấp hay gia hạn chứng chỉ.

## 9. So sánh hai lần chạy cùng một cấu hình

Giả sử cùng một nội dung file <code>conf/nginx.conf</code>:

~~~nginx
pid logs/nginx.pid;
error_log logs/error.log warn;

events {}

http {
    include conf.d/*.conf;
}
~~~

Ta có hai môi trường:

| Thuộc tính | Môi trường A | Môi trường B |
| --- | --- | --- |
| Lệnh | <code>nginx -p /srv/nginx-A/ -c conf/nginx.conf -t</code> | <code>nginx -p /srv/nginx-B/ -c conf/nginx.conf -t</code> |
| Config chính | <code>/srv/nginx-A/conf/nginx.conf</code> | <code>/srv/nginx-B/conf/nginx.conf</code> |
| Include | <code>/srv/nginx-A/conf/conf.d/*.conf</code> | <code>/srv/nginx-B/conf/conf.d/*.conf</code> |
| Error log | <code>/srv/nginx-A/logs/error.log</code> | <code>/srv/nginx-B/logs/error.log</code> |
| PID | <code>/srv/nginx-A/logs/nginx.pid</code> | <code>/srv/nginx-B/logs/nginx.pid</code> |

Trong trường hợp này, thay prefix **vừa đổi đường dẫn file cấu hình chính tương đối, vừa đổi nơi ghi file runtime**.

Nhưng nếu cả hai lệnh cùng dùng một file cấu hình chính tuyệt đối:

~~~bash
nginx -p /srv/nginx-A/ -c /etc/nginx/nginx.conf -t
nginx -p /srv/nginx-B/ -c /etc/nginx/nginx.conf -t
~~~

thì configuration prefix của cả hai là <code>/etc/nginx/</code>. Một dòng <code>include conf.d/*.conf;</code> trong file đó cùng trỏ đến <code>/etc/nginx/conf.d/</code>, trong khi những đường dẫn runtime tương đối như <code>logs/error.log</code> vẫn thay theo prefix A/B.

Đây là ví dụ rõ nhất cho thấy **prefix của runtime và prefix của cấu hình có thể khác nhau**.

## 10. Lỗi đường dẫn thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể xảy ra | Kiểm tra đầu tiên |
| --- | --- | --- |
| Nginx không mở được file include | Pattern/path tương đối sai hoặc file không có | Đường dẫn cấu hình chính, configuration prefix, <code>nginx -T</code> |
| <code>nginx -t</code> báo không mở được error log | Thư mục log không tồn tại hoặc tiến trình thiếu quyền | Prefix, file log và quyền thư mục cha |
| Response trả 404 cho file tĩnh | <code>root</code>/<code>alias</code> sai hoặc URI ánh xạ không đúng | Tính tệp đích từ URI và effective location |
| HTTPS không khởi tạo được | File chứng chỉ/khóa sai path, thiếu quyền hoặc file không hợp lệ | Đường dẫn thực và thông báo error log |
| Cache luôn MISS sau khi chuyển môi trường | Prefix làm thay đổi vị trí dữ liệu cache, hoặc cache policy thay đổi | <code>proxy_cache_path</code>, thư mục trên đĩa và cache key |
| PID không tìm thấy khi gửi tín hiệu | Đường dẫn PID cấu hình khác với tiến trình đang chạy | Tham số startup, <code>pid</code>, trạng thái dịch vụ |
| Virtual host biến mất sau khi tách file | <code>include</code> không khớp file được chuyển | <code>nginx -T</code>, cấu trúc thư mục và wildcard |
| Config chạy khi gõ trực tiếp nhưng khác khi qua systemd/container | Binary, tham số khởi động, prefix hoặc mount/permission khác nhau | Lệnh khởi chạy thực tế và filesystem bên trong môi trường |

### 10.1. Lỗi không mở được file và lỗi “config đúng nhưng thiếu dữ liệu”

Nếu Nginx báo kiểu:

~~~text
open() "/srv/nginx-lab/logs/error.log" failed (2: No such file or directory)
~~~

đường dẫn trong thông báo lỗi cho thấy Nginx đang cố mở **đường dẫn đã được giải quyết**. Đừng chỉ kiểm tra rằng cấu hình có chuỗi <code>logs/error.log</code>; hãy kiểm tra chính vị trí tuyệt đối trong thông báo.

Ngược lại, với <code>root www;</code>, <code>nginx -t</code> có thể PASS nhưng file <code>www/index.html</code> không tồn tại. Khả năng Nginx đọc một đoạn cấu hình và khả năng phục vụ một tài nguyên cụ thể là hai kiểm tra khác nhau.

### 10.2. Không sửa cấu hình dựa trên suy đoán về <code>pwd</code>

Ví dụ, người vận hành đứng ở thư mục:

~~~bash
cd /tmp
nginx -p /srv/nginx-lab/ -c conf/nginx.conf -t
~~~

Lệnh này không làm <code>root www;</code> trỏ đến <code>/tmp/www/</code>. Runtime prefix đã được chỉ định rõ. Khi phân tích, nên ghi lại **lệnh khởi chạy, đường dẫn cấu hình chính và các directive có hiệu lực**, thay vì tập trung vào thư mục làm việc của terminal.

## 11. Kiểm chứng có hệ thống trước khi triển khai

### Bước 1 — Xác định binary và đường dẫn mặc định

~~~bash
nginx -V 2>&1
~~~

Xem phiên bản, <code>--prefix</code>, <code>--conf-path</code>, <code>--pid-path</code> và các đường dẫn build có liên quan. Sau đó đối chiếu với tham số <code>-p</code>, <code>-c</code> của lệnh khởi động thực tế (service manager hoặc container có thể thiết lập chúng).

### Bước 2 — Xác định cấu hình đang đọc

~~~bash
nginx -p /srv/nginx-lab/ -c conf/nginx.conf -T
~~~

Lệnh dùng cho môi trường lab đã mô tả. Với hệ thống đang chạy, phải xác định đúng binary và startup options để tránh kiểm tra nhầm một bản cấu hình khác. <code>-T</code> in cả nội dung cấu hình đã include; đầu ra có thể chứa tên backend, thông tin nội bộ hoặc bí mật được viết trực tiếp trong cấu hình, nên cần giữ trong phạm vi được phép.

### Bước 3 — Lập bảng đường dẫn hiệu lực

Với mỗi directive quan trọng, ghi lại:

| Câu hỏi | Ví dụ trả lời |
| --- | --- |
| Directive nằm ở context nào? | <code>access_log</code> trong <code>http</code> |
| Đường dẫn tuyệt đối hay tương đối? | <code>logs/access.log</code> là tương đối |
| Gốc tham chiếu? | Runtime prefix <code>/srv/nginx-lab/</code> |
| Đường dẫn giải quyết thành? | <code>/srv/nginx-lab/logs/access.log</code> |
| Có file/thư mục và quyền phù hợp? | Phải kiểm tra trên host/container thực tế |

Tạo bảng tương tự cho <code>root</code>, <code>alias</code>, log, PID, cache, chứng chỉ, file include và những tệp ứng dụng cần phục vụ.

### Bước 4 — Kiểm tra cú pháp và tài nguyên có thể mở

~~~bash
nginx -p /srv/nginx-lab/ -c conf/nginx.conf -t
~~~

Chỉ áp dụng cấu hình sau khi lệnh kiểm tra thành công. Bản production có thể có nhiều master Nginx hoặc service manager; khi reload cần gửi tín hiệu tới đúng tiến trình và đúng cấu hình, tránh thử lệnh demo trên dịch vụ đang phục vụ người dùng.

### Bước 5 — Kiểm tra hành vi HTTP sau khi dịch vụ chạy

Ví dụ nếu lab đang nghe ở <code>127.0.0.1:8088</code>:

~~~bash
curl -i --resolve app.example.test:8088:127.0.0.1 \
  http://app.example.test:8088/

curl -i --resolve app.example.test:8088:127.0.0.1 \
  http://app.example.test:8088/assets/logo.svg

curl -i --resolve app.example.test:8088:127.0.0.1 \
  http://app.example.test:8088/api/health
~~~

Request API chỉ thành công nếu backend ở <code>127.0.0.1:9000</code> đang chạy và có route tương ứng. Nếu thất bại, đọc error log và xác định đó là lỗi file path, thiếu upstream hay lỗi ứng dụng.

## 12. Bài tập ứng dụng

### Bài 1 — Tính đường dẫn thực

Một tiến trình Nginx được kiểm tra với:

~~~bash
nginx -p /opt/demo-nginx/ -c config/main.conf -t
~~~

Trong file <code>config/main.conf</code> có:

~~~nginx
pid run/server.pid;
error_log log/error.log warn;

events {}

http {
    include sites/*.conf;
}
~~~

Trong file <code>config/sites/app.conf</code> có:

~~~nginx
server {
    listen 127.0.0.1:8080;
    root public;

    location /api/ {
        include snippets/proxy.conf;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Hãy tự điền những vị trí sau:

1. Tệp cấu hình chính.
2. Thư mục chứa các file khớp <code>sites/*.conf</code>.
3. Tệp được tìm bởi <code>include snippets/proxy.conf;</code>.
4. File PID và error log.
5. File phục vụ request <code>GET /images/banner.png</code> khi file tồn tại và location mặc định xử lý.

**Đáp án:**

| Mục | Đường dẫn dự kiến |
| --- | --- |
| Cấu hình chính | <code>/opt/demo-nginx/config/main.conf</code> |
| Site include | <code>/opt/demo-nginx/config/sites/*.conf</code> |
| Snippet include | <code>/opt/demo-nginx/config/snippets/proxy.conf</code> |
| PID | <code>/opt/demo-nginx/run/server.pid</code> |
| Error log | <code>/opt/demo-nginx/log/error.log</code> |
| File tĩnh cho <code>/images/banner.png</code> | <code>/opt/demo-nginx/public/images/banner.png</code> |

### Bài 2 — Chuyển cấu hình nhưng không chuyển dữ liệu

Một đội thay lệnh chạy từ:

~~~bash
nginx -p /srv/release-A/ -c /etc/nginx/nginx.conf -t
~~~

thành:

~~~bash
nginx -p /srv/release-B/ -c /etc/nginx/nginx.conf -t
~~~

File <code>/etc/nginx/nginx.conf</code> có:

~~~nginx
pid logs/nginx.pid;
error_log logs/error.log warn;

events {}

http {
    include conf.d/*.conf;
}
~~~

**Câu hỏi:** những đường dẫn nào đổi, và đường dẫn nào giữ nguyên?

**Đáp án:** tệp chính và các file <code>include</code> tương đối vẫn nằm dưới <code>/etc/nginx/</code>, vì configuration prefix không đổi. Các path runtime tương đối như <code>logs/nginx.pid</code> và <code>logs/error.log</code> chuyển từ <code>/srv/release-A/logs/</code> sang <code>/srv/release-B/logs/</code>. Nếu các file site có <code>root www;</code> thì document root cũng chuyển tương ứng. Những đường dẫn tuyệt đối trong các file site giữ nguyên, trừ khi sửa chính giá trị của chúng.

### Bài 3 — Phân biệt file path và URI

Xét hai location:

~~~nginx
location /static/ {
    alias /srv/assets/;
}

location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
~~~

Request <code>/static/logo.png</code> được Nginx ánh xạ thành file <code>/srv/assets/logo.png</code>. Request <code>/api/users</code> đi tới backend và trong dạng prefix location này backend nhận URI <code>/users</code> vì <code>proxy_pass</code> có phần URI <code>/</code>. Không có thư mục file <code>/users</code> nào được Nginx mở chỉ vì proxy chuyển URI đó.

## 13. Những nguyên tắc cần ghi nhớ

- Khi gặp một đường dẫn tương đối, trước hết xác định **directive đó tham chiếu theo runtime prefix hay configuration prefix**.
- Tùy chọn <code>-p</code> quyết định runtime prefix; <code>-c</code> chọn tệp cấu hình chính. Tên cấu hình chính tương đối được giải quyết theo runtime prefix.
- <code>include</code> tương đối tham chiếu thư mục của **cấu hình chính đã xác định**, không tự đổi gốc theo từng file include lồng nhau.
- <code>root</code> và <code>alias</code> vừa liên quan đến filesystem, vừa liên quan quy tắc ánh xạ URI; không đồng nhất với địa chỉ upstream.
- Path tuyệt đối giúp tránh nhầm prefix, nhưng vẫn cần kiểm tra sự tồn tại, quyền truy cập, mount, bản Nginx và môi trường thực thi.
- <code>nginx -t</code> kiểm tra cấu hình và các tài nguyên mà quá trình kiểm tra cần mở; request thực tế cùng log mới giúp xác nhận file tĩnh, backend, cache và TLS hoạt động theo ý định.

Khi triển khai Nginx làm web server hoặc reverse proxy, một chuỗi kiểm tra hữu ích là **lệnh khởi chạy → runtime prefix → cấu hình chính → configuration prefix → các file include → context và directive → đường dẫn thực → kết quả request/log**. Làm rõ từng mắt xích giúp phát hiện sai đường dẫn trước khi chúng trở thành lỗi 404, 502, thất bại TLS hoặc mất dữ liệu cache trong vận hành.
