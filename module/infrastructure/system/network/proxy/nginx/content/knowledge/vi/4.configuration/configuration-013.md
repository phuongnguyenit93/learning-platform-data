# Phân biệt biến môi trường của tiến trình với biến trong cấu hình Nginx

## 1. Vấn đề: cùng ký hiệu biến nhưng hai cơ chế khác nhau

Trong module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng và logging. Khi triển khai cùng một Nginx trước những backend khác nhau ở local, staging và production, nhu cầu phổ biến là đặt địa chỉ backend qua **biến môi trường**. Tuy nhiên, nhiều người nhầm biến môi trường của hệ điều hành với **biến trong cấu hình Nginx**.

Ví dụ, shell đã khai báo:

~~~bash
export BACKEND_HOST=127.0.0.1
export BACKEND_PORT=3000
~~~

Nhưng trong tệp cấu hình Nginx, đoạn sau **không tự động** thay **$BACKEND_HOST** bằng **127.0.0.1**:

~~~nginx
# Ví dụ minh họa kỳ vọng sai:
server {
    listen 8080;
    location /api/ {
        proxy_pass http://$BACKEND_HOST:3000;
    }
}
~~~

Nếu Nginx không có biến cấu hình được đăng ký với tên tương ứng, lệnh kiểm tra có thể báo **unknown "backend_host" variable**. Đáng chú ý, thêm **env BACKEND_HOST;** vào tệp Nginx cũng **không tạo ra biến cấu hình $BACKEND_HOST**.

Có hai khái niệm riêng:

- **Biến môi trường của tiến trình** (*process environment variable*): cặp khóa–giá trị do shell, systemd, container runtime hoặc tiến trình cha cung cấp cho một tiến trình, chẳng hạn **BACKEND_HOST**, **APP_MODE**, **TZ**.
- **Biến Nginx** (*Nginx variable*): do Nginx và các module quản lý, ví dụ **$host**, **$request_uri**, **$remote_addr**, **$upstream_addr**. Nhiều biến được xác định cho từng request hoặc kết nối.

Bài học này giúp giải thích chúng khác nhau ở đâu, khi nào được xử lý và cách dùng đúng khi triển khai reverse proxy.

### Kết quả học tập

Sau bài học, bạn có thể phân biệt hai loại biến, hiểu chỉ thị **env**, sử dụng biến Nginx cho header và log, tự định nghĩa biến với **map** hoặc **set**, render template bằng **envsubst** mà vẫn bảo toàn biến runtime và chẩn đoán lỗi phát sinh trong quá trình triển khai.

## 2. Bảng so sánh

| Thuộc tính | Biến môi trường của tiến trình | Biến trong Nginx |
| --- | --- | --- |
| Ví dụ | **BACKEND_HOST**, **APP_MODE**, **BACKEND_PORT** | **$host**, **$scheme**, **$request_uri**, **$upstream_response_time** |
| Ai cấp hoặc tạo? | Tiến trình cha, shell, service manager, container runtime | Nginx core, module HTTP, các chỉ thị như **map**, **set** |
| Cách biểu diễn | **BACKEND_HOST=api.internal** | **$host** hoặc **$request_uri** trong cấu hình |
| Phạm vi | Môi trường riêng của một tiến trình; tiến trình con có thể kế thừa | Các ngữ cảnh và vòng đời xử lý biến do Nginx quy định |
| Khi nào hình thành? | Thường lúc tiến trình bắt đầu | Có thể lúc đọc cấu hình, khi cần đánh giá biến hoặc lúc xử lý request |
| Giá trị có phụ thuộc request? | Thông thường không | Nhiều biến có, chẳng hạn **$host** và **$remote_addr** |
| Có tự dùng lẫn nhau không? | **Không** | **Không** |
| Mục đích | Cấu hình lúc triển khai, cung cấp dữ liệu cho script/module | Header HTTP, log, định tuyến, cache key, giới hạn truy cập |
| Thay đổi giá trị | Cần cơ chế cập nhật environment / khởi tạo tiến trình thích hợp | Đổi theo request hoặc đổi cấu hình rồi reload khi cần |

Ký hiệu **$** ở shell và trong cấu hình Nginx trông giống nhau, nhưng được hai bộ xử lý khác nhau đọc. Ví dụ, **$BACKEND_HOST** trong lệnh shell dùng environment của shell; **$host** trong chỉ thị Nginx dùng biến HTTP do Nginx cung cấp.

## 3. Ba giai đoạn: khởi chạy, nạp cấu hình và xử lý request

~~~mermaid
flowchart TD
    A["Shell / systemd / Docker<br/>BACKEND_HOST=api.internal"]
    B["Environment của tiến trình khởi động"]
    T["Bước render template<br/>envsubst (nếu dùng)"]
    F["Cấu hình Nginx hoàn chỉnh"]
    M["Master Nginx đọc cấu hình"]
    W["Worker Nginx"]
    R["HTTP request: Host, URI, headers"]
    V["Biến Nginx: $host, $request_uri,<br/>$remote_addr, $upstream_addr"]
    O["Reverse proxy / response / logs"]
    A --> B
    B --> T
    T --> F
    F --> M
    M --> W
    R --> W
    W --> V
    V --> O
    B -. "env ở main giữ giá trị cho tiến trình/module hỗ trợ" .-> M
~~~

**Giai đoạn 1 – tạo tiến trình:** shell hoặc bộ quản lý dịch vụ cung cấp biến môi trường khi tạo process. Nginx thông thường loại bỏ phần lớn environment kế thừa, ngoại trừ **TZ**; **env** ở cấp main có thể yêu cầu giữ những biến cần thiết.

**Giai đoạn 2 – đọc cấu hình:** Nginx phân tích chỉ thị, ngữ cảnh và biến cấu hình. Nếu muốn thay địa chỉ backend bằng environment, một script hoặc entrypoint cần **render tệp template trước**. Parser Nginx không mặc nhiên thực hiện thay thế này.

**Giai đoạn 3 – xử lý HTTP:** worker tiếp nhận request, lấy **$host**, **$scheme**, **$remote_addr**, v.v. phù hợp với request. Các biến upstream như **$upstream_addr** hoặc **$upstream_response_time** chỉ có ý nghĩa khi đã có hoạt động liên quan đến backend.

Sự khác biệt này giải thích vì sao **BACKEND_HOST** có thể cố định trong một bản triển khai, trong khi **$host** vẫn thay đổi theo mỗi request đi vào cùng một worker.

## 4. Environment của tiến trình và chỉ thị env

### 4.1. Environment đến từ đâu?

Trên Linux, môi trường có thể được cấp bởi shell:

~~~bash
export APP_MODE=staging
export BACKEND_HOST=127.0.0.1
export BACKEND_PORT=3000
~~~

Nếu Nginx được khởi chạy bằng systemd, environment của dịch vụ phụ thuộc vào cấu hình service như **Environment=** hoặc **EnvironmentFile=**. Khi dùng container, những giá trị được cấp thông qua **docker run --env**, Compose hoặc cơ chế triển khai của nền tảng container.

Đặt biến trong một cửa sổ terminal không có nghĩa Nginx được systemd khởi động từ trước đang có biến đó. Môi trường thuộc **từng process**, không phải một kho biến toàn cục thay đổi được cho mọi process đang chạy.

### 4.2. Chỉ thị env tại main dùng làm gì?

~~~nginx
# main: nằm ngoài mọi khối.
env APP_MODE;
env BACKEND_HOST;
env WORKER_LABEL=nginx-edge-01;

events {
    worker_connections 1024;
}

http {
    server {
        listen 8080;
        location = /health {
            return 200 "ok";
        }
    }
}
~~~

- **env APP_MODE;** yêu cầu Nginx giữ biến environment đã có tên APP_MODE.
- **env BACKEND_HOST;** yêu cầu giữ biến BACKEND_HOST.
- **env WORKER_LABEL=nginx-edge-01;** gán giá trị environment cho tên WORKER_LABEL.

Chỉ thị này hữu ích cho thư viện và module thật sự đọc environment của tiến trình. Nó **không đăng ký** những tên đó thành biến HTTP để dùng với dấu **$** trong **proxy_pass**, **log_format** hoặc **proxy_set_header**.

Một nhầm lẫn thường gặp:

~~~nginx
env BACKEND_HOST;

http {
    server {
        listen 8080;
        location /api/ {
            # env phía trên không tạo biến $BACKEND_HOST.
            # proxy_pass http://$BACKEND_HOST:3000;
            return 200 "Example only";
        }
    }
}
~~~

**env** chỉ hợp lệ ở ngữ cảnh **main**, không khai báo trong **http**, **server** hay **location**. Một module mở rộng có thể cung cấp cách đọc environment riêng, nhưng phải theo đúng tài liệu của module; không thể giả định parser Nginx có khả năng đó.

### 4.3. Đổi environment rồi reload có được không?

Thông thường **nginx -s reload** yêu cầu master đọc lại cấu hình và điều phối worker mới; nó không nhận các biến mới từ shell bên ngoài và cũng không tự gọi lại script render tệp. Nếu môi trường được dùng để tạo cấu hình, hãy render lại file trước khi kiểm tra và reload. Nếu bản thân environment của process cần đổi, dùng cơ chế cập nhật/restart dịch vụ của hệ thống triển khai.

Ví dụ trong Docker, đổi biến khai báo ở cấu hình triển khai thường đòi hỏi tái tạo hoặc khởi động lại workload bằng environment mới. Reload Nginx ở container đang chạy không đồng nghĩa chạy lại entrypoint.

## 5. Biến Nginx có sẵn: động theo request hoặc upstream

| Biến | Ý nghĩa | Ứng dụng |
| --- | --- | --- |
| **$host** | Host từ request theo thứ tự ưu tiên của Nginx, có thể dùng tên server làm dự phòng | Host header, log, định tuyến |
| **$http_host** | Giá trị header HTTP Host gốc nếu có | Chẩn đoán tên host client gửi |
| **$request_uri** | URI gốc gồm query string | Log, kiểm tra URL gốc |
| **$uri** | URI hiện tại đã được xử lý/chuẩn hóa, có thể thay đổi sau internal redirect | Phục vụ tệp, rewrite |
| **$args** | Chuỗi tham số query | Kiểm tra truy vấn |
| **$remote_addr** | IP peer mà Nginx nhìn thấy, chịu ảnh hưởng của cấu hình real IP nếu có | Logging, access control, rate limit |
| **$scheme** | Giao thức của request Nginx tiếp nhận, thường là http hoặc https | X-Forwarded-Proto |
| **$http_user_agent** | Giá trị header User-Agent | Quan sát request |
| **$request_id** | Mã request do Nginx cung cấp | Truy vết giữa Nginx và backend |
| **$upstream_addr** | Địa chỉ upstream thực tế nếu được sử dụng | Chẩn đoán cân bằng tải |
| **$upstream_status** | Trạng thái của upstream nếu có | Phân tích lỗi backend |
| **$upstream_response_time** | Thời gian phản hồi upstream | Đo độ trễ backend |
| **$request_time** | Thời gian xử lý request tại Nginx | Đo độ trễ tại proxy |

Khi Nginx trả trực tiếp nội dung mà không gọi upstream, các biến **$upstream_...** có thể không có dữ liệu hữu ích và hiển thị **-** trong log. Khi upstream được retry, một biến có thể có nhiều giá trị.

**$remote_addr** khác với một biến môi trường tên REMOTE_ADDR. Nếu Nginx nằm sau load balancer, giá trị IP peer không nhất thiết là IP người dùng cuối; chỉ dùng thông tin forwarded sau khi xác định proxy phía trước đáng tin cậy.

### 5.1. Biến trong access log

~~~nginx
http {
    log_format gateway
        '$remote_addr host=$host "$request" '
        'status=$status rt=$request_time '
        'upstream=$upstream_addr urt=$upstream_response_time';

    access_log /var/log/nginx/access.log gateway;

    server {
        listen 8080;
        location = /health {
            return 200 "ok";
        }
    }
}
~~~

**log_format** thuộc ngữ cảnh **http**; **access_log** có thể đặt ở **http**, **server** hoặc **location**. Những biến trong log được Nginx đánh giá theo hoạt động request thực tế, không cần có environment cùng tên.

### 5.2. Biến trong reverse proxy

~~~nginx
http {
    upstream api_pool {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://api_pool;
        }
    }
}
~~~

**$host** và **$scheme** được lấy cho từng request. Backend có thể nhận các header khác nhau mà Nginx không cần reload. Không nên mặc nhiên coi HTTP Host hay header do client gửi là dữ liệu đáng tin cậy; nếu backend dùng chúng để tạo liên kết, redirect hoặc quyết định bảo mật, cần giới hạn những virtual host được chấp nhận.

## 6. Biến do map và set tạo ra

### 6.1. map ở ngữ cảnh http

~~~nginx
http {
    map $host $site_label {
        default              "unknown";
        api.example.test     "api";
        docs.example.test    "docs";
    }

    log_format named_site '$remote_addr site=$site_label "$request" $status';

    server {
        listen 8080;
        server_name api.example.test docs.example.test;
        access_log /var/log/nginx/access.log named_site;

        location / {
            proxy_set_header X-Site-Label $site_label;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

**$site_label** là biến **cấu hình Nginx** tạo bởi map từ **$host**. Không cần khai báo environment **SITE_LABEL**. Giá trị map thường được đánh giá khi cần dùng. **map** phải khai báo trong **http** chứ không đặt trong **server** hay **location**.

Một trường hợp thực hành WebSocket dùng map:

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        '' close;
    }

    server {
        listen 8080;

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

**$http_upgrade** lấy từ header Upgrade; **$connection_upgrade** là biến Nginx do map tạo. Không cần environment tên CONNECTION_UPGRADE.

### 6.2. set tại server hoặc location

~~~nginx
http {
    server {
        listen 8080;
        set $site_stage "demo";

        location = /health {
            add_header X-Site-Stage $site_stage always;
            return 200 "ok";
        }
    }
}
~~~

Chỉ thị **set** của module rewrite tạo/gán biến Nginx trong các ngữ cảnh được hỗ trợ như **server**, **location** hoặc những khối **if** phù hợp. **set** không chạy lệnh shell, cũng không thay đổi environment của tiến trình. Khi cần nhiều quy tắc ánh xạ theo Host/header, map thường diễn đạt rõ hơn.

### 6.3. $uri khác $request_uri

**$request_uri** giữ URI yêu cầu gốc (thường gồm cả query string), còn **$uri** đại diện cho URI hiện tại và có thể đổi khi Nginx thực hiện rewrite/internal redirect. Đây là hai biến Nginx với ngữ nghĩa và thời điểm đánh giá khác nhau; không nên dùng lẫn trong proxy, cache key hoặc redirect.

## 7. Dùng environment để tạo cấu hình: template và envsubst

Mục tiêu: cùng một mẫu Nginx được dùng cho local, staging và production, nhưng backend IP/host/port khác nhau. Cách đơn giản là render một **template** thành cấu hình Nginx thật **trước khi Nginx tải tệp**.

### 7.1. Template có cả placeholder môi trường và biến Nginx

Giả sử tệp cấu hình chính có **include /etc/nginx/conf.d/*.conf;** trong **http**. Tệp template **gateway.conf.template** được thiết kế để chèn trực tiếp vào ngữ cảnh http:

~~~nginx
# gateway.conf.template
upstream api_pool {
    server $BACKEND_HOST:$BACKEND_PORT;
}

server {
    listen 8080;
    server_name gateway.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://api_pool;
    }
}
~~~

Trong template này:

- **$BACKEND_HOST** và **$BACKEND_PORT** là placeholder để thay bằng environment **một lần lúc render**.
- **$host**, **$proxy_add_x_forwarded_for** và **$scheme** là biến Nginx **phải giữ nguyên** trong tệp đã render để worker có thể dùng chúng cho từng request.

Không được mặc định chạy envsubst cho mọi tên biến trong template; nếu trong môi trường shell không có biến **host** hay **scheme**, envsubst không giới hạn có thể thay chúng bằng chuỗi rỗng, làm sai cấu hình hoặc sai hành vi.

### 7.2. Chỉ thay những biến triển khai đã định trước

Ví dụ shell Linux có **envsubst** (thường thuộc bộ gettext):

~~~bash
export BACKEND_HOST=127.0.0.1
export BACKEND_PORT=3000

# Dấu nháy đơn giữ nguyên $ trong danh sách biến cho envsubst.
envsubst '$BACKEND_HOST $BACKEND_PORT' \
    < /etc/nginx/templates/gateway.conf.template \
    > /etc/nginx/conf.d/gateway.conf

# Chỉ reload khi kiểm tra thành công.
nginx -t && nginx -s reload
~~~

Cần quyền ghi các đường dẫn tương ứng; trên một bản cài khác, vị trí cấu hình và công cụ quản lý dịch vụ có thể khác. Thao tác reload chỉ áp dụng ở nơi được phép thay đổi dịch vụ.

Sau khi render thành công, phần quan trọng của tệp **gateway.conf** sẽ là:

~~~nginx
upstream api_pool {
    server 127.0.0.1:3000;
}

server {
    listen 8080;
    server_name gateway.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://api_pool;
    }
}
~~~

Địa chỉ backend đã trở thành giá trị tĩnh trong cấu hình Nginx, nhưng các biến Nginx runtime vẫn còn nguyên.

**envsubst** là công cụ thay thế văn bản chạy bên ngoài Nginx. Nó không đánh giá request, không biết backend nào khỏe và không tham gia cân bằng tải của Nginx.

### 7.3. Kiểm tra đầu vào khi render

Nếu **BACKEND_HOST** không được cấp, dòng **server $BACKEND_HOST:$BACKEND_PORT;** có thể thành **server :3000;** và lỗi. Nếu placeholder chứa dấu chấm phẩy/xuống dòng từ nguồn không đáng tin, văn bản chèn vào có thể ảnh hưởng đến ngữ nghĩa hoặc cú pháp Nginx.

Nên kiểm tra trước:

~~~bash
if [ -z "$BACKEND_HOST" ] || [ -z "$BACKEND_PORT" ]; then
    echo "Missing backend configuration" >&2
    exit 1
fi
~~~

Đây là **cú pháp shell**, không phải cú pháp trong nginx.conf. Với môi trường production, còn cần kiểm tra hostname hợp lệ, port là số trong phạm vi cho phép, tránh đầu vào chứa ký tự điều khiển và render tệp bằng quy trình an toàn. **nginx -t** kiểm tra cú pháp và một số điều kiện nạp cấu hình, nhưng không xác nhận backend có trả response đúng hay không.

### 7.4. Docker và entrypoint

Một số image Nginx, gồm nhiều bản image chính thức, có entrypoint hỗ trợ render template ở những đường dẫn theo quy ước như **/etc/nginx/templates/*.template** sang **/etc/nginx/conf.d/** khi container bắt đầu. Điều này phụ thuộc phiên bản image và entrypoint thực tế; Nginx cài trực tiếp hoặc image tùy biến không mặc nhiên có tính năng ấy.

Khi đổi environment trong cấu hình Docker Compose hoặc Kubernetes, thường cần áp dụng lại workload theo quy trình triển khai để tiến trình mới nhận environment và script template chạy lại. Chỉ gửi tín hiệu reload cho Nginx trong container đang chạy **không tự chạy lại entrypoint**.

### 7.5. Khi nào có thể dùng biến trong proxy_pass?

Nginx cho phép dùng một số biến cấu hình trong **proxy_pass** khi cú pháp/ngữ cảnh hỗ trợ. Nhưng biến Nginx được tạo bằng **set** hoặc **map** vẫn khác environment. Khi dùng proxy_pass với biến, việc phân giải DNS, xử lý URI và chọn upstream có các quy tắc riêng; cần xem xét kỹ trước khi thay một upstream tĩnh bằng đích động. Với nhu cầu đơn thuần đổi backend theo môi trường triển khai, **render upstream tĩnh** thường dễ kiểm tra hơn.

## 8. Chẩn đoán những nhầm lẫn thường gặp

| Triệu chứng/kỳ vọng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Có **BACKEND_HOST** ở shell nhưng Nginx báo **unknown variable** | Tên environment không tự là biến Nginx | Render template hoặc dùng một cơ chế module thực sự hỗ trợ |
| Đã thêm **env BACKEND_HOST;** nhưng **$BACKEND_HOST** vẫn không sử dụng được | env giữ environment, không tạo biến HTTP | Dùng biến Nginx hợp lệ hoặc render |
| **env directive is not allowed here** | Đặt env trong http/server/location | Chuyển env lên main |
| **map directive is not allowed here** | Đặt map vào server/location | Chuyển map ra http |
| **set directive is not allowed here** | Đặt set trong http | Dùng ngữ cảnh được hỗ trợ hoặc thay bằng map |
| **$host** thành rỗng sau render | envsubst đã thay cả biến runtime | Chỉ định whitelist tên biến cho envsubst |
| Reload xong vẫn thấy backend cũ | Chưa render lại file hoặc environment của tiến trình không đổi | Kiểm tra tệp đã render, quy trình cập nhật môi trường và reload |
| Nginx báo lỗi cú pháp sau render | Environment rỗng/sai định dạng hoặc sinh ký tự không hợp lệ | Kiểm tra giá trị đầu vào, xem file kết quả và chạy nginx -t |
| Có HTTP 502/504 dù nginx -t thành công | Backend sai cổng, không sẵn sàng, giao thức sai hoặc timeout | Kiểm tra kết nối backend, error log và upstream metrics |
| IP dùng cho giới hạn request không đúng | Tin trực tiếp vào X-Forwarded-For hoặc chưa cấu hình real IP phù hợp | Chỉ tin các proxy được kiểm soát, kiểm tra địa chỉ Nginx thực sự thấy |

Một lỗi đặc trưng khi envsubst chạy mà không giới hạn danh sách:

~~~nginx
# Trong template:
proxy_set_header Host $host;

# Nếu envsubst thay $host bằng chuỗi rỗng:
proxy_set_header Host ;
~~~

Tệp sau render có thể lỗi cú pháp; với các chỉ thị khác, nó thậm chí có thể vẫn hợp lệ nhưng hoạt động sai. Cần kiểm tra nội dung file thực sự được Nginx nạp.

## 9. Quy trình kiểm tra theo từng tầng

### Tầng 1: environment tại nơi chạy bước render

Kiểm tra rằng biến triển khai tồn tại **trong đúng tiến trình chạy script render**. Tránh in toàn bộ environment ra log vì có thể có credential, token hoặc thông số bí mật. Việc biến tồn tại trong terminal của quản trị viên chưa chứng minh container entrypoint đang thấy nó.

### Tầng 2: tệp cấu hình Nginx sau render

~~~bash
nginx -T
nginx -t
~~~

**nginx -T** hiển thị cấu hình đang được nạp và những tệp include, giúp phát hiện backend còn sai hoặc các biến runtime bị thay rỗng. **nginx -t** kiểm tra cú pháp và điều kiện nạp. Đầu ra của nginx -T có thể chứa thông tin cấu hình nhạy cảm, cần rà soát trước khi lưu hoặc chia sẻ.

### Tầng 3: request thực tế và các biến upstream

~~~nginx
http {
    log_format gateway_debug
        '$remote_addr "$request" status=$status '
        'backend=$upstream_addr upstream_status=$upstream_status '
        'upstream_time=$upstream_response_time';

    access_log /var/log/nginx/access.log gateway_debug;

    server {
        listen 8080;
        server_name gateway.example.test;

        location /api/ {
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Thử request:

~~~bash
curl -i -H 'Host: gateway.example.test' \
    http://127.0.0.1:8080/api/health
~~~

Trong access log, **$upstream_addr** cho biết Nginx đã thử gọi backend nào, **$upstream_status** và **$upstream_response_time** cho biết phản hồi và độ trễ khi có dữ liệu upstream. Kết hợp error log, trạng thái backend và thử kết nối trực tiếp để phân biệt lỗi template với lỗi mạng hoặc ứng dụng.

## 10. Bảo mật khi dùng environment và cấu hình sinh từ template

Environment hữu ích cho triển khai, nhưng **không mặc nhiên bảo mật**. Giá trị có thể bị lộ qua công cụ chẩn đoán, nhật ký CI, thông tin tiến trình hoặc file đã render. Đặc biệt với Nginx làm gateway chung, cần:

- Hạn chế đưa password, token và nội dung khóa TLS trực tiếp vào log, response header hoặc tệp cấu hình có thể được xuất qua **nginx -T**.
- Với TLS, ưu tiên tham chiếu các tệp chứng chỉ/khóa có quyền truy cập phù hợp hoặc cơ chế secret được hỗ trợ.
- Kiểm soát quyền đọc template, cấu hình sau render và log.
- Không lấy các giá trị do HTTP client điều khiển để thay trực tiếp vào cấu hình Nginx.
- Chỉ tin **X-Forwarded-For** hoặc header tương tự sau khi cấu hình ranh giới tin cậy đối với proxy phía trước.

Giá trị dùng cho cache key, rate limiting và access control phải dựa vào những biến Nginx có ý nghĩa đã được xác minh, không suy diễn từ tên giống environment.

## 11. Thực hành: một template cho ba môi trường

| Môi trường | BACKEND_HOST | BACKEND_PORT |
| --- | --- | --- |
| Local | 127.0.0.1 | 3000 |
| Staging | staging-api.internal | 8080 |
| Production | prod-api.internal | 8080 |

**Yêu cầu:** cùng một template Nginx có **upstream api_pool**, một virtual host nghe cổng 8080, location **/api/** chuyển request tới backend tương ứng và thêm header **X-Request-ID** để truy vết.

Hãy thực hiện:

1. Tạo template với hai placeholder **$BACKEND_HOST** và **$BACKEND_PORT** ở định nghĩa upstream.
2. Trong **location /api/**, dùng các biến Nginx **$host**, **$scheme** và **$request_id** để tạo header cho backend.
3. Viết lệnh envsubst chỉ thay đúng hai biến môi trường và giữ nguyên các biến Nginx.
4. Render lần lượt theo từng môi trường; xác nhận địa chỉ backend khác nhau trong file đã render nhưng cấu trúc virtual host/location giữ nguyên.
5. Kiểm tra bằng **nginx -t**; sau đó gửi **curl** với Host phù hợp và quan sát access/error log.
6. Giải thích vì sao **env BACKEND_HOST;** ở main không thay cho bước render template.
7. Phân tích lỗi nếu chạy envsubst không giới hạn và biến **$request_id** bị thay bằng chuỗi rỗng.

Kết quả mong đợi là cùng cấu trúc Nginx được tái sử dụng, đích upstream thay đổi theo môi trường triển khai, còn các biến runtime tiếp tục được Nginx đánh giá riêng cho từng request.

## 12. Điểm cần ghi nhớ

- **Biến môi trường** là dữ liệu của process; **biến Nginx** là dữ liệu do Nginx/module quản lý. Cả hai có thể xuất hiện cùng ký hiệu **$** trong ngữ cảnh khác nhau nhưng không tự liên thông.
- Chỉ thị **env** ở **main** giữ/đặt environment cho các process và module cần nó; **không** tạo biến HTTP mang tên tương ứng.
- **map** ở **http** và **set** trong những ngữ cảnh được hỗ trợ tạo/gán biến Nginx, không thay đổi environment.
- **envsubst** xử lý template **trước khi Nginx nạp cấu hình**. Chỉ thay whitelist biến triển khai để giữ nguyên **$host**, **$scheme** và những biến runtime khác.
- Khi gặp sự cố, lần lượt kiểm tra **environment của bước triển khai → file đã render → nginx -t/nginx -T → request và log upstream**.
