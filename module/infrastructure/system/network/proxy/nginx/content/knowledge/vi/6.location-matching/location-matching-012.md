# Những lỗi định tuyến do location chồng lấn hoặc regex quá rộng

Trong Nginx, hai khối `location` có thể cùng khớp một URI nhưng chỉ một khối được chọn để xử lý tại mỗi lượt tìm kiếm location. Nếu người cấu hình hiểu sai độ ưu tiên, một request `/api/users.json` có thể đi vào bộ xử lý file `.json`, file `/uploads/.env` có thể vượt qua một regex cấm dotfile, hoặc `/admin-guide` vô tình bị chuyển sang backend quản trị. Đặc biệt, lỗi định tuyến không nhất thiết dẫn đến 404: request có thể **trả 200 từ backend hoặc tài nguyên sai**, khó phát hiện hơn lỗi cú pháp.

Bài thuộc chương **Location** của module `NETWORK_PROXY_NGINX`. Mục tiêu của module là thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS, đồng thời mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Trong bài này, mọi ví dụ đều phục vụ câu hỏi chính: **Vì sao request vào nhầm location, làm thế nào dự đoán chính xác kết quả và sửa cấu hình mà không mở thêm đường truy cập ngoài ý muốn?**

Sau khi học, bạn có thể:

- Xác định location được chọn khi exact, các prefix, `^~` và nhiều regex cùng khớp một URI.
- Nhận diện regex không có neo `^`/`$`, dấu chấm không escape, cờ `~*` không phù hợp và regex đặt sai thứ tự.
- Phân biệt lỗi **chọn location** với lỗi **ánh xạ file**, **URI gửi upstream** và **internal redirect**.
- Giải thích rủi ro bảo mật khi một location được chọn ngoài dự tính làm mất quy tắc chặn, xác thực hoặc giới hạn lưu lượng.
- Tạo bảng ca kiểm thử, dùng `nginx -T`, `nginx -t`, `curl`, response marker và log để xác minh cách xử lý thực tế.

## 1. Trước tiên cần nhớ đúng thuật toán chọn location

Nginx chọn khối `server` dựa trên địa chỉ/cổng lắng nghe và thông tin hostname, sau đó mới chọn `location` trong ngữ cảnh server đó. Để tập trung vào lỗi chồng lấn, các ví dụ bên dưới giả định các location được khai báo **trực tiếp trong cùng một `server`**. Khi dùng location lồng nhau, cách xét regex tại từng mức có thêm chi tiết, cần phân tích cấu trúc thực tế.

Đối với cách bố trí đơn giản này, quy tắc lựa chọn là:

1. Nếu có `location = /path` khớp **chính xác** URI đã chuẩn hóa, Nginx chọn ngay.
2. Nếu không, Nginx tìm và ghi nhớ **prefix dài nhất** trong các prefix thông thường và prefix có `^~`.
3. Nếu **prefix dài nhất** có `^~`, Nginx chọn nó, không xét regex cạnh tranh ở cấp đó.
4. Nếu prefix dài nhất không có `^~`, Nginx thử các `location ~ ...` và `location ~* ...` **theo thứ tự khai báo**, chọn regex đầu tiên khớp.
5. Nếu không có regex nào khớp, Nginx dùng **prefix dài nhất đã nhớ** nếu có.

```mermaid
flowchart TD
    A["Request tới virtual host đã chọn"] --> B["Chuẩn hóa URI path"]
    B --> C{"Có location = khớp?"}
    C -->|Có| D["Chọn exact"]
    C -->|Không| E["Tìm prefix dài nhất"]
    E --> F{"Prefix dài nhất có ^~?"}
    F -->|Có| G["Chọn prefix ^~"]
    F -->|Không| H{"Regex đầu tiên khớp?"}
    H -->|Có| I["Chọn regex"]
    H -->|Không| J["Chọn prefix dài nhất"]
```

| Dạng location | Ví dụ | Cơ chế chọn | Lỗi hiểu nhầm điển hình |
| --- | --- | --- | --- |
| Exact | `location = /health` | Khớp toàn URI, kết thúc tìm kiếm | Cho rằng query string `?x=1` làm exact không còn khớp |
| Prefix thường | `location /api/` | Được nhớ nếu khớp dài nhất, nhưng có thể bị regex thay thế | Tưởng rằng prefix luôn được ưu tiên hơn regex |
| Prefix `^~` | `location ^~ /api/` | Bỏ qua regex **khi chính nó là prefix dài nhất** | Tưởng `^~` ngắn hơn cũng có thể khóa mọi URI con |
| Regex phân biệt hoa/thường | `location ~ \.json$` | Được thử theo thứ tự nếu bước regex xảy ra | Tưởng regex cụ thể hơn tự động thắng regex đứng trước |
| Regex không phân biệt hoa/thường | `location ~* \.(css\|js)$` | Giống `~`, nhưng không phân biệt hoa/thường | Dùng `~*` quá rộng khiến nhiều URI ngoài ý muốn khớp |

**Nginx không chọn location theo thứ tự từ trên xuống của tất cả các khối.** Thứ tự khai báo chủ yếu quan trọng **giữa các regex có thể cùng khớp**. Exact và prefix tuân theo quy tắc khác.

Trong phần chẩn đoán, hãy đặt hai câu hỏi riêng: **“Location nào được chọn?”** và **“Sau đó location ấy làm gì?”**. Location đúng vẫn có thể trả 404 do `root` sai; location sai vẫn có thể trả 200 nếu backend khác nhận request.

## 2. Lỗi 1: Prefix thiếu ranh giới đường dẫn

### 2.1. `/api` cũng khớp `/apiculture`

Một prefix thường chỉ so khớp **chuỗi ký tự ở đầu URI**; nó không tự hiểu ranh giới tên thư mục.

```nginx
server {
    listen 8080;

    location /api {
        proxy_pass http://127.0.0.1:9000;
    }

    location / {
        root /srv/web/public;
    }
}
```

Prefix `/api` có thể khớp cả:

- `/api`;
- `/api/users`;
- `/api-v2/users`;
- `/apiculture/index.html`.

Điều này gây lỗi nếu ý định ban đầu chỉ là đưa namespace `/api/` tới backend. Một trang công khai `/apiculture/index.html` có thể bị chuyển nhầm vào API.

**Cách sửa:** định nghĩa ranh giới rõ ràng và xử lý riêng path gốc:

```nginx
location = /api {
    return 308 /api/;
}

location ^~ /api/ {
    proxy_pass http://127.0.0.1:9000;
}

location / {
    root /srv/web/public;
}
```

Dạng `^~` trong ví dụ giúp tránh một số regex tổng quát lấn sang API. Nếu không có yêu cầu tránh regex, `location /api/` cũng có thể phù hợp. Quyết định có dùng `^~` cần dựa vào các regex thực tế, không chỉ để sửa dấu `/`.

**Chú ý:** với `location /api/` kết thúc bằng dấu `/` và dùng `proxy_pass` hoặc một số handler upstream tương ứng, Nginx có thể tự gửi **301** từ `/api` sang `/api/` nếu không có exact location điều khiển. Exact `= /api` giúp người vận hành chủ động quy tắc redirect. Khi redirect một API có POST/PUT, cần đánh giá method, body và hành vi client; đừng tùy tiện thay đổi route đang có người dùng.

### 2.2. Prefix quá rộng ở đường dẫn quản trị

```nginx
location /admin {
    proxy_pass http://127.0.0.1:9100;
}
```

Location này có thể khớp `/admin`, `/admin/users` **và cả `/admin-guide`**. Nếu backend quản trị và web public có chính sách xác thực khác nhau, đây là lỗi phân tuyến có thể gây hậu quả thực tế.

Một cách tổ chức chặt hơn:

```nginx
location = /admin {
    return 308 /admin/;
}

location ^~ /admin/ {
    # Bổ sung cơ chế authentication/authorization phù hợp.
    proxy_pass http://127.0.0.1:9100;
}
```

Các dấu `/` và exact location là phần của **hợp đồng URL**, không chỉ là chi tiết thẩm mỹ. Cần quyết định rõ URL nào thuộc namespace quản trị trước khi đặt proxy.

## 3. Lỗi 2: Prefix thường bị regex phần mở rộng “cướp” request

Giả sử bạn có handler API và một regex dùng để phục vụ tệp `.json`/`.js`:

```nginx
server {
    listen 8080;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }

    location ~* \.(json|js)$ {
        root /srv/web/public;
    }
}
```

Request `/api/users.json` khớp prefix `/api/`. Tuy nhiên, vì đó là **prefix thường**, Nginx tiếp tục thử regex. `~* \.(json|js)$` khớp nên **regex được chọn**; Nginx thử đọc file `/srv/web/public/api/users.json`, thay vì gọi backend API.

Người dùng có thể nhận **404**, nhưng nếu file trùng tên thực sự tồn tại, có thể nhận dữ liệu ngoài dự tính. Regex cho tài nguyên tĩnh trở thành một tuyến thay thế API.

### Cách sửa khi toàn bộ namespace API phải đi vào upstream

```nginx
location ^~ /api/ {
    proxy_pass http://127.0.0.1:9000;
}

location ~* \.(json|js)$ {
    root /srv/web/public;
}
```

Lúc này, nếu `^~ /api/` là prefix dài nhất, regex sẽ không được xét cho request `/api/users.json`.

**Nhưng có một cạm bẫy:** nếu sau đó thêm `location /api/v2/` dài hơn nhưng không có `^~`, request `/api/v2/users.json` lại có thể đi vào regex. Cần phân tích **toàn bộ prefix có thể khớp**, không chỉ nhìn thấy một `^~` ở cha.

### Trường hợp có prefix con dài hơn

```nginx
location ^~ /api/ {
    return 200 "api ^~\n";
}

location /api/v2/ {
    return 200 "api v2 prefix\n";
}

location ~* \.json$ {
    return 200 "regex json\n";
}
```

| URI | Prefix dài nhất | Regex được xét? | Kết quả |
| --- | --- | --- | --- |
| `/api/users.json` | `^~ /api/` | Không | `api ^~` |
| `/api/v2/users` | `/api/v2/` | Có, không khớp | `api v2 prefix` |
| `/api/v2/users.json` | `/api/v2/` | Có và khớp | `regex json` |

Nếu `/api/v2/` cũng cần bỏ qua regex, dùng `location ^~ /api/v2/` trong thiết kế tương ứng. Cũng cần rà soát các **location lồng nhau** nếu cấu hình thực tế dùng chúng, vì có thêm quy tắc tìm kiếm theo cấp.

## 4. Lỗi 3: Regex không có ranh giới và neo phù hợp

Regex có thể khớp ở **một đoạn bên trong URI** nếu không buộc vị trí. Những ký tự như `.`, `*`, `+`, `?` hay `|` có ý nghĩa cú pháp regex, khác cách viết một chuỗi đường dẫn literal.

### 4.1. Thiếu dấu `^`: bắt cả đường dẫn có chữ “admin” ở giữa

```nginx
# Quá rộng: 'admin' xuất hiện ở bất cứ vị trí nào trong URI.
location ~* admin {
    proxy_pass http://127.0.0.1:9100;
}
```

Regex này có thể khớp `/admin/users`, nhưng cũng khớp `/public/admin-guide.html`, `/docs/admin-intro`, thậm chí `/foo/notadmin`. Nếu regex được xét và khớp trước các regex khác, nó có thể chuyển nhầm request sang backend quản trị.

Muốn chỉ nhận namespace:

```nginx
location ~* ^/admin(?:/|$) {
    proxy_pass http://127.0.0.1:9100;
}
```

Ý nghĩa:

- `^` buộc bắt đầu từ đầu URI.
- `/admin` là phần tên đường dẫn mong muốn.
- `(?:/|$)` yêu cầu ngay sau `admin` là dấu `/` hoặc kết thúc URI, để không nhận `/admin-guide`.

Tuy nhiên, nếu quy tắc là namespace cố định, cấu hình **exact + prefix `/admin/`** thường dễ kiểm soát hơn regex. Ngoài định tuyến, endpoint quản trị vẫn cần xác thực, phân quyền và các biện pháp bảo vệ phù hợp.

### 4.2. Thiếu `$`: `\.php` cũng khớp `.php.jpg`

```nginx
# Ví dụ regex mở rộng không mong muốn:
location ~ \.php {
    proxy_pass http://127.0.0.1:9000;
}
```

Mẫu `\.php` tìm chuỗi “.php” ở bất kỳ vị trí nào; vì vậy `/uploads/photo.php.jpg` cũng có thể khớp. Nếu mục đích chỉ là đường dẫn kết thúc bằng `.php`, tối thiểu cần:

```nginx
location ~ \.php$ {
    # Handler cho tệp .php thật, nếu kiến trúc cần.
}
```

**Dấu `$` chỉ sửa một phần vấn đề.** `/uploads/shell.php` vẫn kết thúc bằng `.php`. Không nên biến mọi file upload thành mã thực thi; giải pháp an toàn là tách kho upload khỏi vùng thực thi, chặn đường dẫn không được phép và chỉ chạy code tại những endpoint đã được xác định rõ.

### 4.3. Không escape dấu chấm: `.` khớp một ký tự bất kỳ

```nginx
# Sai nếu bạn muốn dấu chấm thật trước "json":
location ~ .json$ {
    return 200 "matched\n";
}
```

Trong regex, `.` có nghĩa là **một ký tự bất kỳ** (theo quy tắc engine), vì vậy mẫu trên có thể khớp `/reportXjson` chứ không chỉ `/report.json`.

```nginx
# Buộc có dấu chấm literal:
location ~ \.json$ {
    return 200 "json\n";
}
```

Khi dùng `location ~*`, so khớp thường **không phân biệt hoa/thường**; file `.JS` hoặc `.Json` cũng có thể được bắt. Dùng `~` khi cần phân biệt chữ hoa/chữ thường theo chính sách ứng dụng.

### 4.4. Mở rộng bằng `.*` quá nhiều

Ví dụ `location ~* ^/api.*` sẽ khớp nhiều nhánh ngoài ý muốn như `/api-v2`, `/apiculture`. Với namespace, thay bằng tiền tố có dấu slash (`/api/`) hoặc regex có ranh giới `^/api(?:/|$)`.

Một regex càng rộng càng khó dự đoán khi thêm site mới hoặc nhiều location khác vào cùng server. Cần viết **tập URL được phép** trước rồi mới chọn mẫu, thay vì bắt đầu bằng `.*` và cố loại trừ dần.

## 5. Lỗi 4: Thứ tự regex làm handler tổng quát thắng handler chuyên biệt

Nginx xét regex **theo thứ tự khai báo**, chọn regex **đầu tiên khớp** nếu vòng regex được thực hiện. Độ dài hay “độ cụ thể” của regex **không làm nó tự ưu tiên**.

```nginx
server {
    listen 8080;

    location ~* \.(json|js|css)$ {
        return 200 "generic extension\n";
    }

    location ~ ^/api/reports/[^/]+\.json$ {
        return 200 "report api\n";
    }

    location / {
        return 200 "fallback\n";
    }
}
```

Với `GET /api/reports/daily.json`:

- Prefix dài nhất là `/`, không có `^~`.
- Regex generic `\.(json|js|css)$` đứng **trước** và khớp.
- Nginx chọn regex generic, **không chạy tiếp** regex report ở dưới.

Đảo thứ tự hai regex có thể sửa một trường hợp:

```nginx
# Regex đặc thù ở trước
location ~ ^/api/reports/[^/]+\.json$ {
    return 200 "report api\n";
}

# Regex rộng ở sau
location ~* \.(json|js|css)$ {
    return 200 "generic extension\n";
}
```

Tuy nhiên, với API có nhiều định dạng và đường dẫn, thay vì dựa vào thứ tự regex ngày càng phức tạp, có thể chọn prefix ổn định:

```nginx
location ^~ /api/reports/ {
    proxy_pass http://127.0.0.1:9000;
}

location ~* \.(json|js|css)$ {
    root /srv/web/public;
}
```

Nên dùng cách nào tùy URL contract. Nếu có prefix con dài hơn thì vẫn phải kiểm tra quy tắc `^~` như mục 3.

**Lưu ý file include:** các regex có thể nằm ở nhiều file `conf.d/*.conf` hoặc các file được `include`. Thứ tự có hiệu lực là thứ tự Nginx nạp nội dung cấu hình, không thể chỉ đoán bằng vị trí hiển thị trong trình quản lý file. Dùng `nginx -T` để xem cấu hình hợp nhất theo thứ tự đọc và tránh phụ thuộc vào một thứ tự file không được quản lý rõ.

## 6. Lỗi 5: Dùng `^~` che luôn regex kiểm soát truy cập

`^~` có thể sửa lỗi regex bắt nhầm API, nhưng nếu dùng thiếu cân nhắc, nó cũng có thể **bỏ qua regex chặn nội dung nhạy cảm**.

### 6.1. Dotfile trong vùng static hoặc upload

```nginx
server {
    listen 8080;
    root /srv/www/public;

    # Tác giả muốn chặn tệp/đường dẫn chứa thành phần bắt đầu bằng dấu chấm.
    location ~ /\. {
        return 403;
    }

    # Tác giả muốn tất cả uploads không bị regex extension can thiệp.
    location ^~ /uploads/ {
        try_files $uri =404;
    }
}
```

Khi gọi `/uploads/.env`:

1. Prefix `^~ /uploads/` khớp và là prefix dài nhất.
2. Nginx bỏ qua bước regex, bao gồm `location ~ /\.`.
3. `try_files` thử đọc file theo document root. Nếu file tồn tại và có quyền đọc, nó có thể được trả cho client.

Đây là **rủi ro lộ tệp**, không chỉ lỗi định tuyến. Đừng xem regex bảo vệ toàn site là hàng rào duy nhất nếu đã có các prefix `^~`.

Cách thiết kế an toàn hơn:

- Đặt secret, `.env`, code nguồn và tệp backup **ngoài document root**.
- Tách **upload riêng tư** khỏi vùng phục vụ công khai; nếu cần download, trả file qua ứng dụng kiểm tra quyền hoặc một cơ chế nội bộ được kiểm soát.
- Nếu prefix `^~ /uploads/` phải phục vụ file công khai, chỉ đưa **file đã được xác thực/sàng lọc** vào cây đó và áp dụng quy tắc chặn trực tiếp trong handler phù hợp.
- Kiểm thử các tên như `.env`, `.git/config`, `backup.sql`, `photo.php` và biến thể URL theo chính sách.

Ví dụ chặn toàn bộ vùng private ngay tại prefix:

```nginx
location ^~ /private-uploads/ {
    return 403;
}
```

Đây chỉ là mẫu minh họa; nếu cần cho phép tải file đã phân quyền, phải thiết kế luồng ứng dụng khác phù hợp. Thêm một `location ~ ...` khác ở phía dưới **không** tự sửa được vấn đề khi `^~` đã ngăn xét regex.

### 6.2. Một ngoại lệ hợp lệ cũng cần kiểm soát phạm vi

Khi ACME HTTP-01 sử dụng `/.well-known/acme-challenge/`, có thể dùng prefix đặc thù để tránh regex dotfile bắt nhầm:

```nginx
location ^~ /.well-known/acme-challenge/ {
    root /srv/acme-webroot;
    try_files $uri =404;
}

location ~ /\. {
    return 403;
}
```

Trong ví dụ, request `/.well-known/acme-challenge/TOKEN` tìm file tại `/srv/acme-webroot/.well-known/acme-challenge/TOKEN`. Chỉ nên đặt token công khai của challenge tại vùng đó. Mục đích là **ngoại lệ hẹp**, không phải mở cả `/.well-known/` thành vùng công khai chứa tệp tùy ý.

### 6.3. Giới hạn lưu lượng và xác thực cũng gắn với location thực được chọn

Giả sử bạn có:

```nginx
# Chỉ minh họa cấu trúc; limit_req_zone phải được định nghĩa trong http {}.
location /api/ {
    limit_req zone=api_rate burst=10 nodelay;
    proxy_pass http://127.0.0.1:9000;
}

location ~* \.json$ {
    root /srv/web/public;
}
```

Nếu `/api/users.json` đi vào regex `\.json$`, cấu hình `limit_req` đặt **chỉ ở `location /api/`** không được áp dụng theo ý định. Tương tự, một location khác có `auth_basic`, `allow`/`deny` hoặc logging riêng có thể bị bỏ qua khi chọn nhầm handler.

Không nên dùng một lớp kiểm soát truy cập duy nhất theo path cho dữ liệu thực sự nhạy cảm; ứng dụng/backend phải tiếp tục thực hiện xác thực và phân quyền phù hợp. Khi sửa quy tắc location, kiểm tra lại các control của **handler cuối** và các quy tắc kế thừa liên quan.

## 7. Lỗi 6: Chọn đúng location nhưng `proxy_pass` biến đổi URI sai

Một cấu hình trông như “định tuyến nhầm” thực ra có thể là **location đúng, nhưng upstream nhận đường dẫn khác** do cú pháp `proxy_pass`.

### 7.1. Dấu slash cuối thay đổi cách thay tiền tố

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
```

Với request `/api/users` và không có rewrite, upstream thường nhận `/api/users` vì `proxy_pass` ở đây **không có thành phần URI**.

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
```

Với cùng request `/api/users`, trong trường hợp prefix location thông thường, phần `/api/` được thay bởi phần URI `/` của `proxy_pass`, nên upstream thường nhận `/users`.

| Cấu hình | URI client | URI upstream thông thường |
| --- | --- | --- |
| `location /api/` + `proxy_pass http://backend;` | `/api/users` | `/api/users` |
| `location /api/` + `proxy_pass http://backend/;` | `/api/users` | `/users` |
| `location /api/` + `proxy_pass http://backend/v1/;` | `/api/users` | `/v1/users` |

Hành vi còn chịu ảnh hưởng của rewrite, biến trong `proxy_pass` và URI đã được chuẩn hóa. Khi nhận 404 từ backend, phải xem **URI thực backend nhận** trước khi đổi location matching.

### 7.2. Regex location và `proxy_pass` có URI là tổ hợp không hợp lệ

Trong regex location, Nginx không thể xác định một tiền tố URI cố định để thay thế theo cơ chế `proxy_pass`. Do đó, `proxy_pass` trong regex location thông thường cần **không có thành phần URI**:

```nginx
# Ví dụ sai, chỉ dùng để minh họa lỗi:
# location ~ ^/api/(.*)$ {
#     proxy_pass http://127.0.0.1:9000/;
# }
# Nginx có thể báo: "proxy_pass" cannot have URI part
# in location given by regular expression ...
```

Ví dụ hợp lệ về mặt định tuyến regex:

```nginx
location ~ ^/api/[a-z0-9-]+$ {
    proxy_pass http://127.0.0.1:9000;
}
```

Dù hợp lệ, regex trên thường khó bảo trì hơn prefix `/api/` nếu mọi đường dẫn dưới namespace đều đi cùng backend. Khi muốn thay URI trong regex location, cần thiết kế rewrite/biến rõ ràng theo tài liệu thay vì mặc định Nginx sẽ loại bỏ một phần prefix.

**Cách chẩn đoán:** kiểm tra `nginx -t` để phát hiện kết hợp directive sai; dùng backend echo/log URL để nhận ra sai lệch về URI mà không nhầm với chọn location.

## 8. Lỗi 7: Internal redirect khiến Nginx chọn location lần nữa

Bước chọn location không nhất thiết chỉ diễn ra một lần. `rewrite ... last`, `try_files` với URI fallback, `error_page` hay các cơ chế internal redirect khác có thể đổi URI và kích hoạt một lần tìm location mới.

Ví dụ SPA:

```nginx
server {
    listen 8080;
    root /srv/spa/public;

    location /app/ {
        try_files $uri /index.html;
    }

    location = /index.html {
        add_header X-Handler "index-exact" always;
    }

    location ~* \.js$ {
        add_header X-Handler "javascript-regex" always;
        try_files $uri =404;
    }
}
```

Giả sử file `/srv/spa/public/app/missing` không tồn tại nhưng `/srv/spa/public/index.html` có tồn tại:

1. `/app/missing` được xử lý trước tại `location /app/`.
2. `try_files` không tìm thấy file theo `$uri`.
3. Fallback `/index.html` tạo **internal redirect**.
4. Nginx tìm location lại; exact `= /index.html` trở thành handler cuối.

Nếu request là `/app/app.js`, regex `\.js$` có thể thắng prefix `/app/` ngay **trước** khi các bước `try_files` tại prefix chạy. Vì vậy một lỗi SPA tải không được bundle JS có thể bắt nguồn từ cả **regex precedence** lẫn **đường dẫn file**.

```nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location ^~ /new/ {
    return 200 "new handler\n";
}
```

Với `rewrite ... last`, Nginx có thể chọn location lại sau khi URI thay đổi. `rewrite ... break` thì có ngữ nghĩa khác: dừng vòng rewrite đang xử lý và tiếp tục với ngữ cảnh hiện hành trong các trường hợp tương ứng. Cần phân biệt chúng trước khi tìm cách chữa lỗi location.

**Hệ quả:** marker hoặc response header gắn với location ban đầu có thể không xuất hiện ở response cuối. Khi chẩn đoán, so sánh `$request_uri` với `$uri` và truy dấu nơi tạo internal redirect.

## 9. Lỗi 8: Trộn nhiều regex vào chung một server mà không có hợp đồng URL

Giả sử bạn muốn một reverse proxy phục vụ SPA, API và WebSocket:

```nginx
# Mẫu dễ lỗi khi mở rộng theo thời gian:
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}

location /ws/ {
    proxy_pass http://127.0.0.1:9001;
}

location ~* \.(js|css|json)$ {
    root /srv/spa/public;
}

location ~* ^/(api|ws|admin) {
    proxy_pass http://127.0.0.1:9999;
}
```

Các location ở trên cạnh tranh theo nhiều hướng:

- `/api/users.json` có thể vào regex đuôi file thay vì API.
- `/ws/config.json` có thể vào regex file thay vì backend WebSocket.
- Regex `^/(api|ws|admin)` cũng khớp `/apiculture` và `/admin-guide` vì thiếu ranh giới URL.
- Nếu hai regex cùng khớp, regex **được khai báo trước** sẽ thắng khi vòng regex được chạy.
- Với WebSocket thực, việc chọn đúng `/ws/` còn phải đi kèm cấu hình HTTP/1.1 Upgrade hoặc cơ chế khác phù hợp, timeout và request headers.

### 9.1. Chuyển từ “regex bắt mọi thứ” sang namespace rõ ràng

Ví dụ sau tách API, WebSocket và nội dung tĩnh theo namespace. Nó là skeleton minh họa, cần thay hostname, upstream, file thật và chính sách bảo mật khi triển khai:

```nginx
upstream api_pool {
    server 127.0.0.1:9000;
    server 127.0.0.1:9002;
    keepalive 16;
}

# Trong http {}, trước server:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 8080;
    server_name app.example.test;

    root /srv/spa/public;

    # Route API nguyên tiền tố /api/.
    location ^~ /api/ {
        proxy_pass http://api_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # WebSocket HTTP/1.1 Upgrade.
    location ^~ /ws/ {
        proxy_pass http://127.0.0.1:9001;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 3600s;
    }

    # Chỉ phục vụ asset đã build công khai.
    location ^~ /assets/ {
        try_files $uri =404;
    }

    # Fallback cho trang SPA.
    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Điểm cốt lõi:

- Path API và WebSocket **có ranh giới `/`**, không dùng regex quá rộng.
- `^~` tránh một số regex cùng cấp trong tương lai chiếm các namespace này, **miễn không có prefix dài hơn làm đổi điều kiện**.
- Không có regex đuôi file tự ý bắt request sang backend khác.
- Nội dung tĩnh giới hạn ở cây build công khai; dữ liệu bí mật, upload riêng tư và file runtime được giữ ngoài document root.
- Các location cần thêm xác thực, ACL, rate limit, cache policy và log theo đúng tuyến được chọn.
- Nếu dùng gRPC, nên thiết kế URI thực của RPC (thường dạng `/package.Service/Method`) và cấu hình `grpc_pass`/HTTP/2 tương ứng; một prefix `/grpc/` bất kỳ không tự khớp mọi RPC.

Lỗi định tuyến thường là hệ quả của việc bổ sung location theo từng tính năng nhưng không duy trì một **bảng trách nhiệm cho từng namespace URL**.

## 10. Bài lab tái hiện nhiều lỗi chồng lấn trong một server

Các ví dụ lab dùng **một virtual host và cổng 8080**, không cần backend hoặc file tĩnh, vì từng location trả text. Nhờ đó có thể cô lập chính xác thuật toán location matching.

### 10.1. Cấu hình lab

Đặt đoạn sau trong context `http` của Nginx thử nghiệm, ví dụ bên trong một file site được `include` từ `nginx.conf`:

```nginx
server {
    listen 8080;
    server_name routing-lab.example;

    location = /api {
        add_header X-Route "exact-api" always;
        return 200 "exact-api\n";
    }

    location ^~ /api/ {
        add_header X-Route "api-caret" always;
        return 200 "api-caret\n";
    }

    location /api/v2/ {
        add_header X-Route "api-v2-plain" always;
        return 200 "api-v2-plain\n";
    }

    location ^~ /assets/ {
        add_header X-Route "assets-caret" always;
        return 200 "assets-caret\n";
    }

    location /assets/raw/ {
        add_header X-Route "assets-raw-plain" always;
        return 200 "assets-raw-plain\n";
    }

    location /admin/ {
        add_header X-Route "admin-plain" always;
        return 200 "admin-plain\n";
    }

    location ~* \.(json|js|css)$ {
        add_header X-Route "regex-extension" always;
        return 200 "regex-extension\n";
    }

    location ~* admin {
        add_header X-Route "regex-admin-wide" always;
        return 200 "regex-admin-wide\n";
    }

    location / {
        add_header X-Route "root" always;
        return 200 "root\n";
    }
}
```

Ở đây, `X-Route` chỉ là marker lab. Đừng dựa vào nó như một cơ chế xác thực hay tin rằng Nginx luôn có biến mặc định mang tên `$location`. Trong cấu hình thật, nếu có internal redirect, marker từ handler ban đầu có thể không còn ở response cuối.

### 10.2. Bảng dự đoán URI → location

| Request URI | Prefix dài nhất hoặc exact | Xét regex? | `X-Route` dự kiến |
| --- | --- | --- | --- |
| `/api` | Exact `= /api` | Không | `exact-api` |
| `/api/users.json` | `^~ /api/` | Không | `api-caret` |
| `/api/v2/users` | `/api/v2/` | Có, không khớp | `api-v2-plain` |
| `/api/v2/users.json` | `/api/v2/`, dài hơn `^~ /api/` | Có, khớp extension | `regex-extension` |
| `/assets/app.js` | `^~ /assets/` | Không | `assets-caret` |
| `/assets/raw/app.js` | `/assets/raw/`, dài hơn `^~ /assets/` | Có, khớp extension | `regex-extension` |
| `/assets/raw/readme.txt` | `/assets/raw/` | Có, không khớp | `assets-raw-plain` |
| `/admin/users` | `/admin/` | Có, khớp regex `admin` | `regex-admin-wide` |
| `/docs/admin-guide` | `/` | Có, khớp regex `admin` | `regex-admin-wide` |
| `/apiculture/info` | `/` | Có, không khớp | `root` |
| `/public/app.JS` | `/` | Có, khớp `~*` không phân biệt hoa/thường | `regex-extension` |
| `/unknown` | `/` | Có, không khớp | `root` |

Ba trường hợp đáng chú ý:

1. `/api/v2/users.json` vẫn vào regex dù có `^~ /api/`; prefix `/api/v2/` **dài hơn** nên quyết định có xét regex.
2. `/docs/admin-guide` bị regex `~* admin` bắt mặc dù URL không thuộc `/admin/`.
3. `/assets/raw/app.js` bị handler extension bắt vì prefix con thường dài hơn `^~ /assets/`.

### 10.3. Dùng curl kiểm thử

Sau khi cấu hình đã được đặt trong instance lab, kiểm tra và áp dụng theo cách quản lý hiện tại:

```bash
sudo nginx -t
sudo nginx -s reload
```

Chỉ reload khi cú pháp hợp lệ và bạn đã xác nhận đúng instance. Sau đó:

```bash
# API v1 vẫn được ^~ bao phủ
curl -i -H 'Host: routing-lab.example' \
  http://127.0.0.1:8080/api/users.json

# API v2 có prefix thường dài hơn; regex có thể thắng
curl -i -H 'Host: routing-lab.example' \
  http://127.0.0.1:8080/api/v2/users.json

# Regex chứa 'admin' bắt nhầm URL tài liệu
curl -i -H 'Host: routing-lab.example' \
  http://127.0.0.1:8080/docs/admin-guide

# ^~ assets bị prefix con dài hơn làm thay đổi kết quả
curl -i -H 'Host: routing-lab.example' \
  http://127.0.0.1:8080/assets/raw/app.js

# Exact /api
curl -i -H 'Host: routing-lab.example' \
  http://127.0.0.1:8080/api
```

Đọc `X-Route` và response body. Nếu kết quả khác bảng, xem `nginx -T` để kiểm tra có location khác, file include khác hoặc server block khác tranh chấp hay không; cũng đối chiếu port, hostname và proxy phía trước. Một cấu hình có nhiều regex hoặc nhiều virtual host có thể không khớp với giả định lab.

### 10.4. Bài thực hành sửa lỗi

Từ cấu hình lab, hãy đề xuất thay đổi sao cho:

- Mọi URI `/api/v2/...` đều đi vào handler API v2, kể cả đuôi `.json`.
- Mọi URI `/assets/raw/...` đều đi vào handler raw, kể cả `.js`.
- URI `/docs/admin-guide` không còn bị regex quản trị bắt, trong khi `/admin/users` vẫn được xử lý bởi một handler quản trị rõ ràng.

Một cách sửa:

```nginx
# Thay prefix con thường bằng prefix ^~ nếu muốn chặn regex:
location ^~ /api/v2/ {
    return 200 "api v2\n";
}

location ^~ /assets/raw/ {
    return 200 "assets raw\n";
}

# Với admin, dùng namespace thay cho regex ~* admin.
location = /admin {
    return 308 /admin/;
}

location ^~ /admin/ {
    return 200 "admin\n";
}

# Loại bỏ location ~* admin cũ; giữ regex extension
# nếu nó còn phục vụ các URL thực sự cần nó.
```

Đây là các **đoạn thay thế** các block tương ứng trong lab, không thêm bản sao có cùng tên location vào cấu hình hiện tại. Khi bỏ regex quản trị, cần chắc chắn các endpoint khác trước đây dựa vào nó đã được định tuyến lại theo hợp đồng URL mới.

## 11. Chẩn đoán lỗi định tuyến ở hệ thống thật

### 11.1. Thu thập thông tin theo đúng lớp

Trong quá trình chẩn đoán, đi theo thứ tự:

1. **Nginx instance, IP:port và hostname:** xác định request vào server block nào (`listen`, `server_name`, SNI nếu HTTPS).
2. **URI dùng để chọn location:** phân biệt URI thô và URI đã chuẩn hóa, kiểm tra có rewrite/internal redirect hay không.
3. **Các ứng viên location:** lập danh sách exact, mọi prefix khớp (chọn dài nhất), regex theo thứ tự. Ghi rõ `^~` nằm trên prefix nào.
4. **Hành động của location thắng:** `root`/`alias`, `try_files`, `proxy_pass`/`grpc_pass`, `return`, access control, cache, rate limit và header.
5. **Kết quả downstream/upstream:** xem status, file path, backend nhận được URI/Host và log lỗi.
6. **Ảnh hưởng phụ khi sửa:** request lân cận, tệp nhạy cảm, các path kết thúc bằng slash, HTTP method, query và endpoint WebSocket/gRPC.

Đừng sửa regex trước khi biết request có thật sự đi vào regex đó không. Lỗi 404 của API có thể do backend nhận thiếu `/api/` vì `proxy_pass` có dấu slash cuối; lỗi 502 có thể do backend down dù chọn đúng location.

### 11.2. Lệnh đọc cấu hình

```bash
nginx -v
nginx -V
sudo nginx -t
sudo nginx -T
```

- `nginx -t` kiểm tra cú pháp, các tham chiếu cấu hình quan trọng và một số lỗi directive/context trước reload.
- `nginx -T` in cấu hình và những file được include, giúp thấy thứ tự regex và vị trí location nằm dưới server nào.
- `nginx -V` giúp xác nhận phiên bản, module, đường dẫn cấu hình build. Nếu máy có nhiều binary/instance, cần đối chiếu instance đang nhận traffic.

Các lệnh trên không tự chứng minh một URI sẽ trả response đúng; cần thực hiện kiểm thử HTTP.

### 11.3. Log phân biệt URI gốc và URI đang xử lý

Trong `http` có thể cấu hình log phục vụ lab:

```nginx
log_format route_trace
    'host="$host" request_uri="$request_uri" uri="$uri" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" rt=$request_time';

access_log /var/log/nginx/route-trace.log route_trace;
```

Các trường có ý nghĩa:

| Trường | Thông tin | Tác dụng |
| --- | --- | --- |
| `$host` | Host hiệu lực của request | Xem virtual host dự kiến |
| `$request_uri` | URI ban đầu gồm query string | Xem client thực sự đã gửi gì |
| `$uri` | URI hiện tại đã chuẩn hóa, có thể đổi do internal redirect | Phát hiện request đã bị viết lại hoặc đổi location |
| `$status` | Mã phản hồi cuối | Không tự chỉ ra location đã chọn |
| `$upstream_addr` | Địa chỉ backend đã liên hệ | Phân biệt trả nội bộ và proxy |
| `$upstream_status` | Mã từ upstream nếu có | Tách lỗi upstream khỏi lỗi Nginx tự trả |
| `$request_time` | Thời gian xử lý request | Hữu ích khi route nhầm làm chậm hoặc đổi backend |

Nginx **không có biến access-log chuẩn phổ dụng `$location`** để in trực tiếp tên location cuối. Để xác minh trong lab, đặt marker `X-Route` hoặc một dấu hiệu quan sát được ở từng handler, kết hợp log. Với reverse proxy, xem log/echo endpoint của backend để xác nhận URI và header **thực tế backend nhận**.

### 11.4. URI normalization có thể thay đổi kết quả so khớp

Nginx chọn location bằng URI đã xử lý/chuẩn hóa, bao gồm việc giải mã một số percent-encoding, giải quyết `.`/`..` và theo mặc định gộp nhiều dấu `/` liên tiếp khi `merge_slashes on`.

Vì vậy `/api//v2/users` có thể được xét gần với `/api/v2/users` trong cấu hình mặc định. Query string `?page=2` không tham gia so khớp location, dù nó còn tác động tới upstream/cache tùy cấu hình. Kiểm tra riêng những trường hợp:

```text
/api/v2/users.json
/api/v2/users.json?page=2
/api//v2/users.json
/api/./v2/users.json
/api/v1/../v2/users.json
```

Đừng lấy chuỗi `$request_uri` thô làm bằng chứng duy nhất rằng location phải khớp theo đúng các byte đó. Cũng không nên tắt chuẩn hóa hoặc thay `merge_slashes` chỉ để né một lỗi định tuyến chưa hiểu rõ.

### 11.5. Quan sát regex và CPU

Regex được thử sau khi xét prefix theo thuật toán. Nếu có nhiều regex rộng, mỗi request phải được xét theo chuỗi regex liên quan cho tới khi tìm được mẫu phù hợp hoặc hết mẫu. Một regex phức tạp với lượng input lớn còn có thể làm tăng chi phí CPU, phụ thuộc biểu thức và cách PCRE xử lý.

Tuy nhiên, **thấy latency cao không đủ chứng minh regex là nguyên nhân**: cần đo CPU, thời gian backend, số kết nối, logging và request volume. Tối ưu nên bắt đầu bằng **giảm độ chồng lấn và tính nhập nhằng của URL**, hạn chế regex không cần thiết và kiểm tra benchmark trước/sau trên khối lượng traffic đại diện.

## 12. Bảng lỗi điển hình và cách xác minh

| Triệu chứng | Nguyên nhân có thể | Thử nghiệm / hướng sửa |
| --- | --- | --- |
| `/api/users.json` trả file hoặc 404 thay vì backend | Regex extension thắng prefix `/api/` thường | Tìm prefix dài nhất; đặt `^~` nếu cần; xác nhận marker/upstream |
| `/api/v2/users.json` vẫn vào regex dù có `^~ /api/` | `/api/v2/` dài hơn nhưng không có `^~` | Rà mọi prefix; cấu hình nhánh con đúng ý định |
| `/docs/admin-guide` bị proxy sang backend quản trị | Regex `~* admin` không có anchor/ranh giới | Thay bằng exact + `/admin/` hoặc regex `^/admin(?:/|$)` |
| `/uploads/photo.php.jpg` vào handler PHP | Regex `\.php` thiếu `$` | Viết đúng phần mở rộng; chặn thực thi trong upload |
| `/uploads/.env` bị phục vụ | `^~ /uploads/` che regex chặn dotfile | Tách file nhạy cảm ngoài document root; kiểm soát tại handler thực |
| Exact endpoint đúng nhưng URL lân cận sai | `location =` chỉ khớp toàn URI | Thêm prefix hoặc exact cho các URL dự định; thử dấu slash |
| Backend nhận `/users` thay vì `/api/users` | `proxy_pass` có thành phần URI `/` | Kiểm tra trailing slash và upstream logs |
| `nginx -t` lỗi với proxy trong regex location | `proxy_pass` có thành phần URI không hợp lệ trong regex location | Bỏ thành phần URI hoặc dùng prefix/rewrite hợp lệ |
| SPA trả HTML thay vì JS hoặc JS trả 404 | Regex extension/`try_files`/fallback chọn handler khác | Xem URI cuối, handler thực, root và đường dẫn file |
| `/api` trả 301 thay vì vào API backend | Prefix `/api/` với handler proxy có slash cuối | Thử `curl -i`; định nghĩa exact `= /api` nếu cần |
| Một số request bỏ qua rate limiting hoặc auth | Request đi vào regex/location không có rule tương ứng | Tính lại location thắng; áp policy ở handler cuối và backend |
| Regex riêng cho JSON không bao giờ chạy | Regex tổng quát đứng trước khớp trước | Đổi thứ tự hoặc dùng namespace prefix thích hợp |
| HTTPS host đúng nhưng route sai | Có thể đang vào virtual host khác vì SNI/Host hoặc listen | Kiểm tra server_name, port, SNI trước khi xét location |
| Đã sửa file nhưng kết quả không đổi | Chưa reload, file không được include, đang kiểm tra instance khác | `nginx -T`, `nginx -t`, reload đúng instance và thử lại |

## 13. Tự kiểm tra với đáp án

**Câu 1.** Có `location /api/` và `location ~* \.json$`. Request `/api/users.json` vào đâu?

**Đáp án:** Regex `\.json$`, vì prefix `/api/` là prefix thường và regex được xét sau khi ghi nhớ prefix dài nhất.

**Câu 2.** Đổi thành `location ^~ /api/`, nhưng thêm `location /api/v2/`. Request `/api/v2/users.json` vẫn có thể vào regex không?

**Đáp án:** Có. `/api/v2/` dài hơn `^~ /api/`, là prefix thường, nên regex được xét. Nếu regex khớp, regex thắng.

**Câu 3.** Regex `~* admin` có bắt `/docs/admin-manual` không?

**Đáp án:** Có thể có, vì không có neo `^` và ranh giới `/`/`$`. Nếu Nginx đi tới vòng regex và mẫu này là regex khớp đầu tiên, nó được chọn.

**Câu 4.** Tại sao `location ~ \.php` nguy hiểm hơn `location ~ \.php$` khi định tuyến file?

**Đáp án:** Mẫu không có `$` có thể khớp cả `/image.php.jpg`. Nhưng ngay cả mẫu có `$` cũng cần giới hạn nơi được thực thi code; file upload `.php` vẫn có thể khớp.

**Câu 5.** `location ^~ /uploads/` và regex `location ~ /\.` đều có. Request `/uploads/.env` có chắc bị regex chặn không?

**Đáp án:** Không. Nếu `^~ /uploads/` là prefix dài nhất, Nginx bỏ qua regex. Cần bảo vệ dữ liệu và handler upload ngay tại tuyến thực tế.

**Câu 6.** Hai regex đều khớp. Regex sau có vẻ “cụ thể hơn”, có tự thắng regex trước không?

**Đáp án:** Không. Khi vòng regex được chạy, Nginx chọn regex **đầu tiên khớp** theo thứ tự cấu hình.

**Câu 7.** `location /api/ { proxy_pass http://backend/; }` nhận `GET /api/orders`. Backend thường thấy URI nào?

**Đáp án:** `/orders` khi áp dụng quy tắc thay phần URI của prefix location thông thường. Nếu muốn giữ `/api/orders`, cân nhắc dạng không có phần URI: `proxy_pass http://backend;`, rồi kiểm tra rewrite và log thực tế.

**Câu 8.** `curl` trả status 404 cho `/api/users`. Điều đó có đủ kết luận regex đã bắt nhầm không?

**Đáp án:** Không. Có thể chọn đúng API location nhưng backend trả 404 do URI sai, thiếu route hoặc backend lỗi. Cần quan sát handler thực, upstream và log.

**Câu 9.** Request `/app/missing` vào `location /app/`, sau đó `try_files` chuyển nội bộ sang `/index.html`. Có phải mọi response header của `/app/` được giữ nguyên?

**Đáp án:** Không. Internal redirect có thể khiến Nginx chọn lại location cho `/index.html` và dùng bộ header của handler cuối theo quy tắc kế thừa tương ứng.

**Câu 10.** Tại sao bảng ca kiểm thử chỉ có các request hợp lệ thông thường là chưa đủ?

**Đáp án:** Lỗi chồng lấn thường xuất hiện ở các trường hợp biên như `/apiculture`, `/api` thiếu slash, URL có dấu chấm, `.php.jpg`, `.env`, query string và nhánh con dài hơn `^~`. Cần kiểm thử cả URL được phép lẫn URL phải bị từ chối hoặc không được proxy.

## 14. Phương pháp thiết kế location ít chồng lấn

Khi xây dựng virtual host mới, có thể dùng trình tự sau:

1. **Lập bản đồ URL trước:** nhóm endpoint theo tên miền và namespace; xác định chính xác `/api/`, `/assets/`, `/ws/`, `/admin/` và đường dẫn đặc biệt.
2. **Ưu tiên exact hoặc prefix rõ ràng:** exact cho endpoint duy nhất, prefix kết thúc `/` cho namespace. Chỉ dùng regex khi có điều kiện thực sự cần mẫu biến thiên.
3. **Kiểm tra mọi prefix dài hơn:** một `^~` ở cấp cha không bảo đảm regex bị bỏ qua nếu prefix con dài hơn là prefix thường.
4. **Thu hẹp regex:** dùng anchor, escape dấu chấm, ranh giới path, cờ case thích hợp và sắp xếp regex theo độ ưu tiên thực tế.
5. **Đặt kiểm soát truy cập tại handler có hiệu lực:** không dựa vào regex bảo vệ bị một `^~` che; dữ liệu nhạy cảm cần nằm ngoài vùng public.
6. **Kiểm tra URI sau khi route:** phân biệt `proxy_pass` có/không có URI, `root`/`alias` và internal redirect.
7. **Tạo test cases trước khi reload:** với mỗi namespace, thử URL thông thường, đường dẫn con, file extension, thiếu slash, URI không hợp lệ và URL gần giống.
8. **Xác minh đầu cuối:** `nginx -t`, `nginx -T`, `curl`, access/error log và log backend. Sau thay đổi, so sánh kết quả trước/sau trên những đường dẫn khác cũng có thể bị ảnh hưởng.

Đừng đánh giá một cấu hình Nginx chỉ qua việc một endpoint hoạt động. Với location chồng lấn, lỗi thường nằm ở **endpoint khác trông tương tự** hoặc **request bất thường được route đến nơi không nên đến**. Khi bạn luôn tính exact, prefix dài nhất, `^~`, thứ tự regex, rồi kiểm tra hành vi trong handler đã chọn, việc chẩn đoán và sửa lỗi sẽ có cơ sở rõ ràng ngay cả với reverse proxy có nhiều backend, cache và chính sách truy cập.

## Tài liệu tham khảo

- [Nginx — ngx_http_core_module: location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- [Nginx — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [Nginx — ngx_http_rewrite_module: rewrite](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#rewrite)
- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
