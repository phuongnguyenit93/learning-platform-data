# Location lồng nhau và phạm vi áp dụng cấu hình

Một Nginx virtual host có thể chứa nhiều `location`, và một số `location` còn chứa các `location` khác. Cách tổ chức này hữu ích khi nhiều đường dẫn chia sẻ phần cấu hình, nhưng cũng dễ dẫn đến sai lầm: đặt `deny all` ở một nhánh rồi tưởng tất cả request con đều bị chặn; khai báo `proxy_set_header` tại location cha rồi không thấy header đó ở backend; hoặc thêm một regex location khiến request đi sang nhánh không mong đợi.

Trong module **NETWORK_PROXY_NGINX**, bài học này làm rõ **cách location lồng nhau được so khớp** và **phạm vi hiệu lực của directive theo ngữ cảnh**. Kiến thức áp dụng khi Nginx phục vụ tệp tĩnh, làm reverse proxy đến upstream, triển khai cache, WebSocket/gRPC, giới hạn lưu lượng, xác thực và logging.

Mục tiêu sau khi học:

- Phân biệt cấu trúc `http → server → location → location` với thuật toán Nginx chọn location cho từng URI.
- Biết khi nào có thể lồng exact/prefix/regex location và vì sao URI trong location con vẫn là **đường dẫn đầy đủ**.
- Diễn giải ảnh hưởng của `=`, `^~`, `~`, `~*` và regex location ở các cấp khác nhau.
- Phân biệt **kế thừa giá trị cấu hình**, **thực thi handler nội dung** và **chọn lại location sau internal redirect**.
- Thiết kế cấu hình ít mơ hồ và kiểm chứng đường đi request, nhất là với API, vùng riêng tư và backend.

## 1. Phân biệt cây cấu hình với cây đường dẫn URI

### 1.1. Ngữ cảnh của Nginx

Một cấu hình HTTP điển hình có các mức:

~~~nginx
http {
    # Cấu hình chung cho các HTTP virtual host.

    server {
        listen 8080;
        server_name app.example.test;

        location /docs/ {
            # Cấu hình cho request được chọn vào /docs/.

            location /docs/examples/ {
                # Cấu hình location con.
            }
        }

        location /api/ {
            # Một location khác cùng cấp với /docs/.
        }
    }
}
~~~

Tệp cấu hình có thể tách bằng `include`, nhưng nội dung được chèn vẫn tuân theo cùng quy tắc ngữ cảnh. Một `location` lồng trong `location /docs/` **không** tự trở thành virtual host mới. Nó vẫn thuộc `server` hiện tại và được Nginx cân nhắc trong quá trình tìm cấu hình xử lý URI.

~~~mermaid
flowchart TD
    A["http"] --> B["server app.example.test:8080"]
    B --> C["location /docs/"]
    C --> D["location /docs/examples/"]
    B --> E["location /api/"]
    B --> F["location = /health"]
    D --> G["Root, headers, access ..."]
    E --> H["Proxy, limits ..."]
~~~

Cây trên mô tả **nơi directive được khai báo**. Đường đi của request phụ thuộc vào cơ chế chọn location, không phải Nginx luôn thực thi mọi chỉ thị của node cha trước rồi mới đi xuống node con.

### 1.2. Location con dùng URI đầy đủ

Với prefix location cha `/docs/`, viết:

~~~nginx
location /docs/ {
    location /docs/examples/ {
        # ...
    }
}
~~~

Nginx so khớp `/docs/examples/` trên **URI đầy đủ** như `/docs/examples/demo.html`. Cú pháp này không ghép tự động `/docs/` với một đoạn `examples/`.

Một cấu hình dễ nhầm:

~~~nginx
location /docs/ {
    location /examples/ {
        # Sai phạm vi: prefix con không nằm trong /docs/.
    }
}
~~~

Location prefix con phải nằm trong phạm vi prefix cha; khai báo kiểu thứ hai có thể bị Nginx từ chối khi kiểm tra cấu hình với lỗi dạng `location "/examples/" is outside location "/docs/"`. Các kiểu location lồng khác nhau có hạn chế cú pháp riêng, vì vậy nên thực hành trước với prefix location cha và các nhánh con rõ ràng.

### 1.3. URI so khớp không bao gồm query string

Ví dụ:

~~~http
GET /docs/examples/intro.html?lang=vi HTTP/1.1
Host: app.example.test
~~~

`location` được quyết định từ phần đường dẫn đã được Nginx chuẩn hóa (ở đây là `/docs/examples/intro.html`), **không** từ `?lang=vi`. Quá trình chuẩn hóa URI bao gồm giải mã các chuỗi percent-encoded phù hợp, xử lý các thành phần `.`/`..` và gộp nhiều dấu `/` khi `merge_slashes on` (mặc định). Vì vậy, không nên suy đoán location chỉ từ chuỗi URI thô chưa chuẩn hóa.

Một số biến hữu ích:

| Biến | Vai trò |
|---|---|
| `$request_uri` | URI ban đầu của client, thường gồm cả query string |
| `$uri` | URI hiện tại đã chuẩn hóa; có thể thay đổi khi rewrite/internal redirect |
| `$args` | Query string hiện tại |
| `$request_method` | Phương thức HTTP; riêng `location` bình thường không phân nhánh theo GET/POST |
| `$host` | Host Nginx xác định cho request, không phải bằng chứng client sở hữu tên miền |

Việc URI thay đổi có thể làm Nginx **chọn location lại**; cây cấu hình không thay đổi, nhưng nhánh xử lý cho request có thể thay đổi.

## 2. Cú pháp location và ý nghĩa của từng loại

Các dạng thường gặp:

~~~nginx
location = /health     { return 200 "ok"; }  # Chính xác
location ^~ /assets/   { root /srv/www; }     # Prefix ưu tiên trước regex cùng mức thích hợp
location /docs/        { root /srv/www; }     # Prefix thông thường
location ~ \.php$      { return 403; }        # Regex phân biệt hoa/thường
location ~* \.(png|jpg)$ { expires 1h; }      # Regex không phân biệt hoa/thường
location @fallback     { return 404; }        # Named location cho luồng nội bộ
~~~

| Ký hiệu | Kiểu so khớp | Đặc điểm |
|---|---|---|
| `=` | Exact | Khớp chính xác URI hiện tại; kết quả có thể kết thúc tìm location ngay |
| Không có modifier | Prefix | Khớp phần đầu URI; Nginx ghi nhận prefix phù hợp dài nhất |
| `^~` | Prefix với ưu tiên regex đặc biệt | Có thể ngăn việc xét regex ở mức tìm kiếm tương ứng; với nested location phải hiểu cả các cấp |
| `~` | Regex phân biệt hoa/thường | Dùng biểu thức chính quy, chọn theo thứ tự xét regex |
| `~*` | Regex không phân biệt hoa/thường | Phù hợp khi kiểm tra đuôi file như `.jpg`, `.CSS` |
| `@name` | Named location | Đích nội bộ dùng với `try_files`, `error_page`, `rewrite`/cơ chế chuyển điều khiển phù hợp; client không truy cập trực tiếp theo tên này |

Exact location và named location không phải các container thông thường để lồng nhiều location khác. Với cấu hình đa cấp, nên dùng một **prefix location** làm cha và khai báo các location con thuộc phạm vi của nó. Các location regex lồng nhau có quy tắc chọn phức tạp hơn; không nên xây dựng nhiều cấp regex để kiểm soát an ninh chỉ dựa vào cảm giác “lồng sâu nhất sẽ thắng”.

### 2.1. So khớp prefix là so khớp chuỗi, không phải phân đoạn đường dẫn

Ví dụ:

~~~nginx
location /api {
    proxy_pass http://127.0.0.1:9000;
}
~~~

Prefix `/api` cũng khớp `/apiv2` và `/apiary`. Nếu chỉ muốn đường dẫn API dạng `/api/…`, dùng:

~~~nginx
location = /api {
    return 308 /api/;
}

location ^~ /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

Chuyển hướng `/api` về `/api/` ở đây là lựa chọn có chủ đích; endpoint API không phải GET cần cân nhắc hành vi redirect và client hỗ trợ. `^~` giúp ưu tiên prefix `/api/` trước các regex ngang cấp có thể vô tình bắt URI như `/api/app.js`.

## 3. Nginx tìm location khi có lồng nhau

### 3.1. Với các location cùng một cấp

Trong trường hợp không lồng nhau, quy trình khái quát:

1. Nếu có `location = ...` khớp chính xác, dùng nó.
2. Tìm **prefix dài nhất** khớp URI.
3. Nếu prefix được chọn có `^~`, bỏ qua các regex cạnh tranh ở cấp tương ứng.
4. Nếu không, thử regex `~`/`~*` theo thứ tự khai báo; regex khớp đầu tiên có thể được chọn.
5. Nếu không có regex phù hợp, dùng prefix dài nhất.

Ví dụ:

~~~nginx
location = /health {
    return 200 "health";
}

location ^~ /api/ {
    proxy_pass http://127.0.0.1:9000;
}

location ~* \.js$ {
    root /srv/www;
}

location / {
    root /srv/www;
}
~~~

URI `/api/app.js` chọn `^~ /api/` và được proxy, trong khi `/js/app.js` có thể chọn regex `\.js$`. Thứ tự regex trở nên quan trọng khi nhiều regex cùng khớp URI. Query string như `?version=1` không làm đổi location.

### 3.2. Khi lồng nhau, việc chọn diễn ra theo các cấp

Với location lồng nhau, Nginx có thêm các bước tìm kiếm trong cây prefix, đánh giá regex ở cấp thích hợp và có thể quay về cấp ngoài. Cần tránh hai kết luận quá đơn giản:

- **“Location được viết trước luôn thắng”**: sai với exact/prefix và nhiều trường hợp regex.
- **“Location ở sâu nhất luôn thắng”**: sai khi một regex ở cấp khác được phép tham gia và khớp sau đó.

Có thể hình dung quá trình là **đi xuống các prefix phù hợp nhất**, thử exact/regex trong phạm vi hợp lệ, rồi có thể quay lên để xét những regex ở cấp ngoài nếu chưa bị điều kiện ưu tiên tương ứng loại trừ. Regex con của **nhánh prefix dài nhất** được ưu tiên xem xét theo cấu trúc tìm kiếm; không phải mọi regex lồng trong một prefix ngắn hơn đều được thử như nhau.

Điểm đặc biệt cần nhớ: `^~` ở một prefix **lồng sâu** không tự bảo đảm sẽ vô hiệu hóa **mọi regex ở cấp cha bên ngoài**. Khi một location ngoài có regex cạnh tranh và prefix được chọn ở cấp ngoài không dùng `^~`, regex bên ngoài vẫn có thể giành quyền xử lý trong một số bố cục nested. Nếu mục tiêu là bảo vệ trọn một nhánh URI, cấu trúc location **ngang cấp rõ ràng** thường an toàn hơn.

### 3.3. Ví dụ có regex con và regex ngoài

Xét cấu hình thử nghiệm:

~~~nginx
server {
    listen 8080;
    server_name example.test;

    location /docs/ {
        # Prefix để nhóm các request thuộc /docs/.
        location ~* \.txt$ {
            return 200 "nested txt\n";
        }
    }

    location ~* \.txt$ {
        return 200 "outer txt\n";
    }

    location / {
        return 200 "fallback\n";
    }
}
~~~

Với URI `/docs/readme.txt`, nhánh prefix `/docs/` được chọn để tìm tiếp; regex `\.txt$` trong nhánh phù hợp này có thể được chọn trước regex ngoài. Với `/elsewhere/readme.txt`, nhánh `/docs/` không khớp, còn regex ngoài có thể xử lý.

| URI | Nhánh/handler dự kiến | Lý do |
|---|---|---|
| `/docs/readme.txt` | Regex `\.txt$` lồng trong `/docs/` | URI khớp prefix, rồi regex trong nhánh đó |
| `/elsewhere/readme.txt` | Regex `\.txt$` bên ngoài | Không nằm trong nhánh `/docs/` |
| `/docs/readme.json` | Prefix `/docs/` | Không khớp regex `\.txt$`; nếu không có tệp/handler, kết quả thường là 404 |
| `/anything` | Prefix `/` | Fallback trả 200 trong ví dụ |

Đây là ví dụ để quan sát **ưu tiên chọn location**; trong hệ thống thực tế, không nên trả 200 tùy ý cho URI không tồn tại. Phần xử lý tệp/proxy phải phù hợp với nội dung cần phục vụ.

### 3.4. Cạm bẫy `^~` lồng nhau

Một cấu hình có thể trông như sau:

~~~nginx
server {
    listen 8080;

    location /files/ {
        location ^~ /files/private/ {
            return 403;
        }
    }

    location ~ \.txt$ {
        return 200 "regex outer\n";
    }
}
~~~

Người đọc dễ nghĩ mọi request `/files/private/*.txt` chắc chắn bị chặn vì prefix con có `^~`. Tuy nhiên, ở một số bố cục location lồng, regex bên ngoài có thể được xét ở giai đoạn quay lên và giành request nếu prefix tại cấp ngoài không dùng `^~`. **Không nên dùng cấu trúc này làm ranh giới bảo mật** mà chưa kiểm tra logic chọn location trên chính phiên bản/config đang chạy.

Với yêu cầu chặn toàn bộ cây `/files/private/`, viết rõ ràng ở cùng cấp:

~~~nginx
server {
    listen 8080;

    location ^~ /files/private/ {
        return 403;
    }

    location /files/ {
        root /srv/www;
    }

    location ~ \.txt$ {
        root /srv/www;
    }
}
~~~

Với cấu hình phẳng này, `/files/private/a.txt` có prefix dài nhất `^~ /files/private/`, chặn regex `\.txt$` ở cấp server. Vẫn cần tính đến **internal redirect** và location khác nếu còn cấu hình chuyển hướng URI, nhưng kết quả trực tiếp dễ dự đoán hơn.

**Thực hành tốt:** dùng nested location để nhóm hành vi có quan hệ rõ ràng; với vùng nhạy cảm, phân nhánh ở cấp server bằng exact/prefix `^~` tường minh và thử đủ các đuôi tệp như `.js`, `.txt`, `.php`, đường dẫn có hoặc không có dấu `/` cuối.

## 4. Phạm vi directive khi location được chọn

### 4.1. Kế thừa không có nghĩa “chạy lần lượt mọi directive cha”

Nginx tạo cấu hình có hiệu lực từ ngữ cảnh `http`, `server` và `location` theo **quy tắc merge của từng module**. Khi một request chọn location con:

- Directive cấp cha có thể cung cấp **giá trị mặc định** cho cấp con nếu con không khai báo giá trị riêng.
- Một directive được khai báo ở cấp con có thể **thay thế** giá trị cùng loại hoặc làm thay đổi việc kế thừa cả **nhóm directive**, tùy module.
- Một số directive chỉ được phép ở cấp `http`, ví dụ `upstream`, `map`, `log_format`, `limit_req_zone` và `proxy_cache_path`.
- Các directive **thực thi ngay trong phase** như `rewrite`/`return`, hoặc chọn **content handler** như `proxy_pass`, có ảnh hưởng khác với các giá trị cấu hình chỉ để đọc về sau.

Đừng diễn giải location lồng nhau như một chuỗi middleware luôn chạy theo thứ tự “cha → con”. Nginx chọn cấu hình cho request và thực thi các phase/handler trong phạm vi áp dụng.

### 4.2. Bảng các nhóm directive quan trọng

| Nhóm | Directive điển hình | Ngữ cảnh/phạm vi cần chú ý |
|---|---|---|
| Đường dẫn tệp | `root`, `alias` | `root` có thể kế thừa và được override; `alias` ánh xạ URI theo location cụ thể, cần đặc biệt thận trọng trong nested/regex location |
| Tệp mặc định | `index`, `autoindex` | Thuộc cấu hình phục vụ tĩnh; internal redirect do `index` có thể khiến chọn location lại |
| Header response | `add_header` | Quy tắc kế thừa phụ thuộc module/phiên bản; ở các cấu hình phổ biến, khai báo tại cấp con có thể làm các header từ cấp cha không còn tự xuất hiện |
| Header đến backend | `proxy_set_header` | Ở Nginx thông thường, chỉ kế thừa nhóm header cấp trên nếu cấp hiện tại **không có** `proxy_set_header` nào |
| Proxy timeout/buffering | `proxy_read_timeout`, `proxy_buffering` | Có thể cấu hình từ cấp cao hơn và override có chủ đích tại location; tránh khai báo trùng trong chính một ngữ cảnh sau `include` |
| Handler proxy | `proxy_pass`, `grpc_pass` | Xác định cách tạo nội dung/chuyển request của location được xử lý; nên khai báo rõ tại location cần dùng |
| Truy cập/xác thực | `allow`, `deny`, `auth_basic`, `auth_request` | Mỗi module có quy tắc kế thừa/đánh giá; cần đảm bảo location thực sự được chọn áp dụng chính sách |
| Giới hạn lưu lượng | `limit_req`, `limit_conn` | Quy tắc kế thừa theo nhóm; đặt tại phạm vi chính xác, không giả định thêm directive con sẽ tự cộng dồn mọi giới hạn từ cha |
| Logging | `access_log`, `error_log` | Có phạm vi kế thừa/ghi đè; các request qua internal redirect có thể được ghi theo location kết thúc |
| Cache | `proxy_cache`, `proxy_cache_valid` | Chỉ có hiệu quả khi request sử dụng handler proxy và đủ điều kiện; policy và key phải phù hợp từng endpoint |
| Chuyển đường đi | `rewrite`, `try_files`, `error_page` | Có thể đổi URI hoặc thực hiện internal redirect, làm location có hiệu lực tiếp theo khác location ban đầu |

Bảng trên là cách định hướng thiết kế. Muốn xác định chính xác một directive có được phép trong nested location và kế thừa ra sao, phải xem đặc điểm directive đó ở phiên bản Nginx đang chạy. Việc một file đặt **bên trong** location cha không bảo đảm mọi directive trong đó hợp lệ.

### 4.3. `root` cấp server và location con

Giả sử:

~~~nginx
server {
    listen 8080;
    root /srv/site;

    location /docs/ {
        # Sử dụng root /srv/site được kế thừa.

        location /docs/examples/ {
            # Không khai báo root: cũng dùng /srv/site.
            add_header X-Section "examples" always;
        }
    }
}
~~~

Nếu `/docs/examples/a.html` được xử lý bằng static file handler tại location con, đường dẫn dự kiến là `/srv/site/docs/examples/a.html`. Nginx không tự bỏ prefix `/docs/examples/` chỉ vì location được lồng. Location con có thể khai báo `root` khác, khi đó đường dẫn được tính lại từ **URI đầy đủ** với root mới.

### 4.4. Cạm bẫy kế thừa `proxy_set_header`

Ví dụ:

~~~nginx
http {
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header X-Forwarded-Proto $scheme;

    server {
        listen 8080;

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

Người viết kỳ vọng backend nhận cả `Host`, `X-Request-ID` và `X-Forwarded-Proto`. Nhưng trong Nginx, các `proxy_set_header` ở cấp trên **chỉ được kế thừa nếu cấp hiện tại không khai báo bất kỳ `proxy_set_header` nào**. Vì location đã khai báo `Host`, hai header cấp `http` có thể không được gửi như mong muốn.

Viết rõ bộ header trong một snippet được include tại **mỗi location proxy**:

~~~nginx
# snippets/proxy-headers.conf
proxy_set_header Host              $host;
proxy_set_header X-Request-ID      $request_id;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
~~~

~~~nginx
location /api/ {
    include /etc/nginx/snippets/proxy-headers.conf;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Cách tổ chức này cũng phù hợp với nhiều virtual host. Đừng include snippet có cả `proxy_pass` vào location rồi lại định nghĩa một `proxy_pass` khác trong cùng cấp.

### 4.5. Header response, access và rate limit

Cùng một lỗi tư duy xuất hiện với `add_header`. Trong những cấu hình Nginx phổ biến, nếu cấp con có `add_header` riêng, các header khai báo ở cấp cha có thể không được kế thừa. Nginx phiên bản mới có tùy chọn điều khiển kế thừa header; cần kiểm tra đúng version thay vì suy đoán. Khi thêm `X-Debug` trong location con, phải xác minh các security header (như HSTS tại HTTPS) còn xuất hiện ở response thực tế.

Với `auth_basic`, giá trị có thể kế thừa từ cấp cao hơn và được thay đổi/đặt `off` ở cấp con. Quyền IP `allow`/`deny` và các module access có quy tắc riêng, không thể suy từ `auth_basic`. Vùng giới hạn như `limit_req_zone` phải khai báo ở `http`, còn `limit_req` cần đặt ở location hoặc cấp được phép thực sự quản lý request.

Khi khai báo `limit_req` tại cấp con, đừng mặc định nó sẽ cộng thêm vào mọi `limit_req` cấp cha. Cơ chế kế thừa `limit_req` của Nginx thường chỉ lấy cấu hình cấp trên nếu **không có `limit_req` nào ở cấp hiện tại**. Với tài nguyên quan trọng, mô tả chính sách cuối cùng theo từng location và dùng phép thử tải có kiểm soát để xác nhận.

## 5. `root`, `alias` và đường dẫn tệp trong nested location

### 5.1. `root` ghép URI đầy đủ

Ví dụ:

~~~nginx
server {
    listen 8080;
    root /srv/www;

    location /static/ {
        location /static/images/ {
            try_files $uri =404;
        }
    }
}
~~~

Request `/static/images/logo.png` được phục vụ từ `/srv/www/static/images/logo.png` nếu tệp tồn tại và quyền đọc cho worker phù hợp.

Trong ví dụ này, `try_files $uri =404;` thử tệp theo root đã kế thừa, và trả 404 nếu không có. Trường hợp người dùng có quyền truy cập tệp nhưng vẫn nhận 404 cần kiểm tra URI chuẩn hóa, path thực tế, root có hiệu lực và thứ tự chọn location.

### 5.2. `alias` thay phần URI của location

Với mục tiêu phục vụ `/downloads/manual.pdf` từ `/srv/files/manual.pdf`, có thể đặt một location phẳng:

~~~nginx
location /downloads/ {
    alias /srv/files/;
    try_files $uri =404;
}
~~~

Ở prefix location này, phần `/downloads/` được thay bằng `/srv/files/`. Đây là phép ánh xạ khác với `root`. Dấu `/` cuối ở prefix và `alias` nên được thiết kế thống nhất để tránh ghép sai đường dẫn.

Khi kết hợp `alias` với nested location hoặc regex, cách tính đường dẫn khó đọc hơn; regex location có `alias` thường cần capture thích hợp. Với đường dẫn quan trọng hoặc có xử lý riêng từng phân vùng, nên dùng các location phẳng rõ ràng và thử đường dẫn thực thay vì lồng `alias` chỉ để tiết kiệm vài dòng.

### 5.3. Bảo vệ file nhạy cảm không chỉ là chặn một phần mở rộng

Ví dụ một regex toàn cục:

~~~nginx
location ~* \.(bak|old|log)$ {
    return 403;
}
~~~

Nó không tự bảo vệ mọi đường dẫn nhạy cảm nếu các prefix `^~` khác được chọn trước regex, hoặc có rewrite/internal redirect. Nếu thư mục `/srv/www/private` chứa file không được công khai, giải pháp tốt hơn là **không đặt tài nguyên bí mật dưới web root**. Nếu bắt buộc phân nhánh URI, đặt một location chặn rõ ràng ở cấp server cùng các quy tắc khác, sau đó kiểm thử mọi đường đi có thể tới nội dung đó.

## 6. Internal redirect và việc chọn lại location

Nested location đặc biệt dễ gây nhầm khi URI thay đổi trong quá trình xử lý.

### 6.1. `rewrite ... last` và `break`

~~~nginx
server {
    listen 8080;

    location /legacy/ {
        rewrite ^/legacy/(.*)$ /api/$1 last;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Client gửi `GET /legacy/orders?page=2`. Nginx chọn `/legacy/`, rewrite URI thành `/api/orders` rồi nhờ `last` **tìm location mới**. Request sau đó đi vào `/api/`. Query string `page=2` thường được giữ nếu quy tắc rewrite không thay thế hoặc bỏ nó.

- `last` kết thúc bộ quy tắc rewrite hiện tại và kích hoạt tìm location lại.
- `break` dừng bộ quy tắc rewrite hiện tại nhưng **tiếp tục xử lý ở location hiện tại**, không tự khởi động lượt tìm location mới.
- `return 301/302/307/308` gửi HTTP redirect cho client; trình duyệt tạo request mới, không phải internal redirect.

Nếu dùng rewrite trong location cha và request cuối cùng được xử lý trong một location con, phải xem phase rewrite và cách kế thừa cấu hình; không nên giả định rewrite ở cha luôn được chạy trước mọi handler con.

### 6.2. `try_files` có thể chuyển request ra ngoài nhánh

Ví dụ:

~~~nginx
server {
    listen 8080;
    root /srv/site;

    location /portal/ {
        try_files $uri $uri/ /index.html;
    }

    location = /index.html {
        add_header X-Fallback "index" always;
    }
}
~~~

Nếu tệp được thử dưới `/portal/` không tồn tại, phần tử cuối `/index.html` tạo **internal redirect** tới URI khác và Nginx chọn location lại. Request có thể chuyển từ `/portal/` sang exact location `/index.html` bên ngoài nhánh trước đó.

Điều này tạo ra ba hệ quả:

1. Các directive trong location kết thúc có thể khác location ban đầu; cần kiểm tra header, cache và access policy thực tế.
2. Một vùng private dùng fallback sang URI công khai phải được thiết kế sao cho nội dung nhạy cảm không thể truy cập qua **đường trực tiếp** hoặc một route khác.
3. `$uri` có thể đổi còn `$request_uri` vẫn phản ánh URI ban đầu của client; log nên ghi cả hai khi phân tích rewrite.

`error_page` và `index` cũng có thể tạo internal redirect. `try_files ... @named` có thể chuyển đến named location thay vì URI path, làm cấu hình có hiệu lực khác với nested prefix đang xét.

### 6.3. Named location không phải location con theo URL

Ví dụ:

~~~nginx
location /api/ {
    try_files $uri @api_backend;
}

location @api_backend {
    proxy_pass http://127.0.0.1:9000;
}
~~~

`@api_backend` là **đích nội bộ** mà `try_files` chuyển tới khi không tìm được tài nguyên. Request client trực tiếp tới URL `/@api_backend` không tự động được chọn vào named location. Named location được khai báo trong `server`, không phải dưới location prefix như một thư mục URI.

Với API thuần proxy, thường không cần dùng `try_files` trước `proxy_pass`; ví dụ trên chỉ để minh họa chuyển điều khiển và cách named location liên hệ với cấu trúc location.

## 7. Phân nhánh an toàn cho nội dung tĩnh, API và vùng quản trị

Một cấu trúc dễ bảo trì là giữ **ranh giới bảo mật và nội dung khác nhau** ở các location phẳng, rồi dùng nested location cho các nhánh tĩnh cùng mục tiêu rõ ràng.

### 7.1. Cấu hình thực hành

Giả sử web root có các tệp ở `/srv/site`, backend API lắng nghe tại `127.0.0.1:9000`. Các ví dụ cổng 8080 tránh phụ thuộc vào quyền mở cổng 80. Đây là file `nginx.conf` độc lập để minh họa; nếu sử dụng trong `http` hiện hữu thì không lồng thêm một khối `http`.

~~~nginx
events {
    worker_connections 1024;
}

http {
    limit_req_zone $binary_remote_addr zone=api_rate:10m rate=10r/s;
    limit_req_status 429;

    upstream api_backend {
        server 127.0.0.1:9000;
    }

    log_format route_debug
        '"$request" status=$status uri="$uri" '
        'initial="$request_uri" upstream="$upstream_addr" '
        'time=$request_time';

    server {
        listen 8080;
        server_name app.example.test;

        root /srv/site;
        access_log /var/log/nginx/route-debug.log route_debug;

        location = /health {
            default_type text/plain;
            return 200 "ok\n";
        }

        # Bảo vệ vùng nhạy cảm bằng prefix rõ ràng ở cấp server.
        location ^~ /docs/private/ {
            return 403;
        }

        # Nhánh tĩnh được nhóm để kế thừa root cấp server.
        location /docs/ {
            location = /docs/ping {
                default_type text/plain;
                return 200 "docs ready\n";
            }

            location /docs/examples/ {
                add_header X-Section "examples" always;
                try_files $uri $uri/ =404;
            }
        }

        # Reverse proxy API ở một location riêng.
        location ^~ /api/ {
            limit_req zone=api_rate burst=20 nodelay;

            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;
            proxy_pass http://api_backend;
        }

        location / {
            try_files $uri $uri/ =404;
        }
    }
}
~~~

Trong ví dụ, hai location con của `/docs/` thể hiện cấu hình riêng cho nhóm tài liệu; nhánh bảo mật `/docs/private/` lại được tách thành một **prefix `^~` cấp server**. Cách tổ chức này tránh phụ thuộc sự tranh chấp giữa regex ngoài và một `^~` nằm sâu bên trong.

Bảng kết quả dự kiến:

| Request | Location xử lý | Kết quả |
|---|---|---|
| `GET /health` | `= /health` | HTTP 200 trực tiếp |
| `GET /docs/ping` | Exact con của `/docs/` | HTTP 200 với `docs ready` |
| `GET /docs/examples/guide.html` | Prefix con của `/docs/` | Tìm `/srv/site/docs/examples/guide.html` |
| `GET /docs/private/key.txt` | `^~ /docs/private/` cùng cấp server | HTTP 403 trước khi phục vụ file |
| `GET /api/orders?page=2` | `^~ /api/` | Rate-limit rồi proxy đến `api_backend` |
| `GET /unknown` | Prefix `/` | Tìm tệp hoặc trả 404 |

Nếu request `/docs/examples/guide.html` nhận 404, hãy kiểm tra file tồn tại, đường dẫn và quyền đọc. Nếu `/api/orders` trả 502, hãy kiểm tra backend và log proxy; điều đó không chứng minh nested location đã chọn sai.

### 7.2. Dùng include để giữ chính sách dùng chung rõ ràng

Một snippet chứa các header proxy có thể được đưa vào mỗi location API:

~~~nginx
# /etc/nginx/snippets/proxy-headers.conf
proxy_set_header Host $host;
proxy_set_header X-Request-ID $request_id;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

~~~nginx
location ^~ /api/ {
    include /etc/nginx/snippets/proxy-headers.conf;
    proxy_pass http://api_backend;
}
~~~

Trong ví dụ này, snippet chỉ có ý nghĩa ở **ngữ cảnh nơi include được chèn**. Đặt một snippet chứa `location /api/...` bên trong location con sẽ tạo vị trí lồng mới, không tương đương việc đặt toàn bộ đoạn đó ở cấp server. Trước khi chuyển một block thành snippet, phải xác định liệu nó chứa directive **trong location** hay **khai báo location mới**.

## 8. Ứng dụng vào cache, WebSocket, gRPC và kiểm soát truy cập

### 8.1. Cache theo đường dẫn API

Khi API có nhánh công khai và nhánh cá nhân hóa, thường nên tách ở **các location phẳng**:

~~~nginx
# Các directive sau nằm trong một server { ... } đã có upstream/cache zone.

location ^~ /api/public/ {
    proxy_cache public_cache;
    proxy_cache_valid 200 30s;
    proxy_pass http://api_backend;
}

location ^~ /api/private/ {
    proxy_cache off;
    proxy_pass http://api_backend;
}
~~~

Vùng `public_cache` phải được khai báo bằng `proxy_cache_path` ở `http`. Cache key, cookie, header từ backend và điều kiện lưu phải được thiết kế cẩn thận; việc gọi một endpoint là `public` không tự bảo đảm response không chứa dữ liệu riêng tư.

Nếu định nghĩa `proxy_cache` ở location cha rồi tin rằng location con luôn tự đổi đúng policy, rủi ro nằm ở **quy tắc kế thừa** và **location thực sự được chọn**. Những endpoint khác nhau về phân quyền thường dễ kiểm toán hơn khi đặt ngang cấp.

### 8.2. WebSocket có timeout và header riêng

WebSocket thường bắt đầu bằng HTTP/1.1 Upgrade. Handler proxy cần các header thích hợp:

~~~nginx
# Đặt trong http { ... }:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      '';
}
~~~

~~~nginx
# Đặt trong server { ... }:
location ^~ /ws/ {
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host $host;

    proxy_read_timeout 1h;
    proxy_pass http://api_backend;
}
~~~

Với location riêng, thời gian chờ WebSocket không vô tình ảnh hưởng các request API thông thường. Nếu WebSocket là location con trong một prefix API, phải chắc chắn không có regex ngoài giành URL và các `proxy_set_header` cần thiết không bị mất do kế thừa.

### 8.3. gRPC vẫn là một content handler khác

Với gRPC, request thường đi qua HTTP/2; Nginx cần location dùng `grpc_pass`:

~~~nginx
# Ví dụ phần location trong server TLS/HTTP2 đã cấu hình:
location ^~ /grpc/ {
    grpc_set_header X-Request-ID $request_id;
    grpc_pass grpc://127.0.0.1:50051;
}
~~~

Không thể chỉ đặt `grpc_pass` dưới location con rồi giả định mọi URI prefix cha tự động thành gRPC. Tính tương thích đường dẫn service/method của gRPC, TLS/HTTP2 và upstream phải được kiểm tra độc lập. Các `proxy_set_header` dùng cho HTTP reverse proxy không thay thế cho `grpc_set_header` của module gRPC.

### 8.4. Authentication không được dựa vào một location dễ bị bỏ qua

Với vùng quản trị, đặt xác thực tại location mà URI nhạy cảm **chắc chắn được xử lý**:

~~~nginx
location ^~ /admin/ {
    auth_basic "Admin";
    auth_basic_user_file /etc/nginx/auth/admin.htpasswd;

    proxy_set_header Host $host;
    proxy_pass http://api_backend;
}
~~~

Hãy kiểm tra các URI như `/admin/`, `/admin/config.json` và các route rewrite đến nội dung tương ứng. Nếu ứng dụng còn cung cấp `/api/admin/...`, cần áp chính sách cho cả route đó; location /admin/ không ngầm bảo vệ đường dẫn khác. Xác thực ở Nginx và xác thực/ủy quyền bên trong backend là hai cơ chế có phạm vi khác nhau.

## 9. Các lỗi thường gặp khi dùng nested location

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| `location "... " is outside location "... "` | Prefix con không nằm trong prefix cha | So sánh **URI đầy đủ** của hai location |
| `location ... cannot be inside ...` | Lồng location vào kiểu cha không hỗ trợ, như exact/named trong ngữ cảnh không phù hợp | Đưa location về cấp server hoặc đổi cấu trúc |
| Một URL `.txt`/`.js` rơi vào handler khác dự kiến | Regex ở cấp khác cạnh tranh với prefix lồng nhau | Vẽ cây location, xem `^~` ở từng cấp, thử URI cụ thể |
| `/api2` đi nhầm location `/api` | Prefix so khớp theo chuỗi | Dùng `/api/` và exact `/api` nếu cần |
| Tệp tồn tại nhưng Nginx trả 404 | `root`/`alias` hiệu lực khác tưởng tượng; URI đổi sau rewrite | Kiểm tra `$uri`, `$request_uri`, `try_files`, đường dẫn thực |
| Truy cập vùng private vẫn có response 200 | Location bảo vệ không được chọn, policy bị ghi đè hoặc route khác truy cập cùng tài nguyên | Thử URI có nhiều đuôi file, regex, redirect và route thay thế |
| Header proxy biến mất trong location con | Nhóm `proxy_set_header` không kế thừa như mong đợi | Xem cấu hình gộp và header backend thực nhận |
| `add_header` bảo mật mất ở response một nhánh | Kế thừa header khác giữa các cấp | Dùng `curl -I`/`curl -i` cho nhiều URI và status |
| 401/403 không đều giữa các URL cùng khu vực | `auth_basic`/`allow`/`deny` có phạm vi hiệu lực khác nhau | Xác định location sau tất cả rewrite/internal redirect |
| Chỉ URL được rewrite bị lỗi | `last` hoặc `try_files` chuyển sang location khác | Log `$request_uri` cùng `$uri`; xem log rewrite nếu cần |
| 429 không xuất hiện trong location con | `limit_req` đặt nhầm cấp hoặc bị cấu hình con thay thế | Xem zone, rate và location thực sự được chọn |
| Backend nhận path sai | `proxy_pass` có/không có URI và rewrite path | Ghi URI tại backend, so sánh với các biến log ở Nginx |

**Lưu ý:** `nginx -t` giúp phát hiện lỗi cú pháp/ngữ cảnh và nhiều cấu hình trùng, nhưng không thể chứng minh mọi request đều được chọn vào location đúng. Những lỗi ưu tiên regex và kế thừa thường chỉ lộ ra khi thử URL thực tế.

## 10. Chẩn đoán location thực sự được chọn

### 10.1. Kiểm tra cú pháp và cấu hình đã gộp

Trên môi trường dùng Nginx theo cách thông thường:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -T` in nội dung cấu hình và các tệp được include, giúp nhìn toàn bộ location của một server. Đầu ra có thể chứa thông tin nhạy cảm cấu hình trực tiếp; chỉ chia sẻ bản đã rà soát. Nếu dùng systemd và sửa file cấu hình, cần reload bằng cách phù hợp sau khi `nginx -t` thành công:

~~~bash
sudo systemctl reload nginx
~~~

Một lần reload thành công không thay thế phép thử chức năng. Backend có thể chưa chạy, đường dẫn static có thể không tồn tại, hoặc Nginx có thể chọn một regex mà người viết không dự kiến.

### 10.2. Ghi log URI ban đầu, URI hiện tại và upstream

Cấu hình log tại `http`:

~~~nginx
log_format loc_debug
    'host=$host request="$request" original="$request_uri" '
    'uri="$uri" status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status"';
~~~

Áp dụng log tại virtual host:

~~~nginx
access_log /var/log/nginx/location-debug.log loc_debug;
~~~

Quan sát:

- `$request_uri` khác `$uri`: có thể có thay đổi URI, nhưng phải kiểm tra cấu hình để xác định loại rewrite/internal redirect.
- `$upstream_addr` xuất hiện: request đã liên hệ upstream; xem nơi định nghĩa `proxy_pass` hoặc `grpc_pass` tương ứng.
- `$upstream_addr` là `-`: request có thể được xử lý tại Nginx, nhưng cũng có các trường hợp handler khác và cache hit; không tự kết luận lỗi chỉ từ dấu `-`.
- `$status` cho biết status cuối, nhưng 404 có thể đến từ Nginx hoặc backend. So sánh `$upstream_status`.

Các biến trên không trực tiếp in **tên location được chọn**. Khi cần truy vết chính xác, có thể thêm header **chỉ trong môi trường thử nghiệm** vào từng location hoặc dùng error log ở mức debug nếu bản build Nginx hỗ trợ. Header test cũng tuân theo quy tắc `add_header` và kế thừa, nên cần đặt và giải thích có chủ đích.

Ví dụ ở một location thực hành:

~~~nginx
location ^~ /api/ {
    add_header X-Debug-Route "api-prefix" always;
    proxy_pass http://api_backend;
}
~~~

Không nên để lộ sơ đồ định tuyến nội bộ qua debug header ở production nếu không cần thiết.

### 10.3. Ma trận test đường đi request

Chạy các request với Host đúng, giả sử server mẫu ở phần 7 đã nạp:

~~~bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/health

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/docs/ping

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/docs/private/key.txt

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/docs/examples/guide.html

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/api/orders?page=2
~~~

Đối với nhánh private, nên thử cả `/docs/private/key.txt`, `/docs/private/a.js` và một tên không có đuôi. Điều cần chứng minh là **mọi URI nằm trong phạm vi bảo vệ** đều trả kết quả bị chặn, kể cả khi thêm các regex khác vào cấu hình về sau.

Nếu Nginx đứng sau load balancer hoặc CDN, cần chắc chắn proxy phía trước giữ Host/URI đúng; client có thể đang chạm đến virtual host khác trước khi bước location matching diễn ra.

## 11. Bài tập thực hành

1. **URI đầy đủ:** Trong `location /store/ { location /products/ { ... } }`, vì sao Nginx có thể báo lỗi? Viết lại location con cho URI `/store/products/1`.
2. **Thứ tự prefix và regex:** Cho `location /api/`, `location ~* \.js$` và `location ^~ /api/`. Giải thích khác biệt với request `/api/app.js`.
3. **Nested regex:** Viết server có regex `\.txt$` bên trong `/docs/` và một regex `\.txt$` ở cấp server; dự đoán và thử `/docs/a.txt`, `/elsewhere/a.txt`.
4. **Cạm bẫy `^~`:** Vì sao một `location ^~ /files/private/` nằm dưới `location /files/` có thể chưa đủ để chứng minh mọi regex cấp ngoài bị bỏ qua? Thiết kế lại theo một location bảo vệ ở cấp server.
5. **Kế thừa root:** Nếu `root /srv/site` ở server, `location /docs/` và `location /docs/examples/` không khai báo root mới, file nào được Nginx tìm với request `/docs/examples/a.html`?
6. **Kế thừa header:** `http` có hai `proxy_set_header`; location con thêm `proxy_set_header Host $host;`. Header nào có thể biến mất? Viết snippet để tránh phụ thuộc kế thừa nhóm.
7. **Redirect nội bộ:** `/portal/` có `try_files $uri /index.html`. Vì sao request ban đầu vào `/portal/` có thể kết thúc tại `location = /index.html`? Điều gì cần kiểm tra với access policy?
8. **Backend URI:** Với `location /api/` và hai cấu hình `proxy_pass http://backend;` so với `proxy_pass http://backend/;`, dự đoán đường dẫn backend nhận cho `/api/orders?page=2` trong trường hợp prefix location thông thường, không rewrite.
9. **Phân quyền:** Thiết kế các location cho `/admin/`, `/api/admin/` và tài nguyên tĩnh nhạy cảm sao cho không nhầm rằng một location cha bảo vệ tất cả route.
10. **Gỡ lỗi:** Một request `/docs/examples/app.js` bất ngờ không có header `X-Section`. Hãy liệt kê các bước tìm location thực tế, kiểm tra regex cạnh tranh, kế thừa `add_header` và internal redirect.
11. **Mở rộng module:** Đặt riêng các location cho API có `limit_req`, cache dữ liệu công khai, WebSocket và gRPC. Nêu nơi đặt `limit_req_zone`, `proxy_cache_path`, `map` và upstream để cấu hình hợp lệ.

Khi thực hành, hãy ghi cho mỗi URI: **server được chọn**, **location dự kiến**, **location thực tế**, **file/backend đã truy cập**, **status** và **các dấu hiệu log**. Những dữ liệu này giúp tìm lỗi do chọn location khác với lỗi nội dung tệp, timeout hay kết nối upstream.
