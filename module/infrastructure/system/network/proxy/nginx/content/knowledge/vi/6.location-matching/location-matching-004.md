# Location biểu thức chính quy phân biệt và không phân biệt hoa thường

## 1. Vì sao Nginx cần location dùng biểu thức chính quy?

Khi Nginx nhận HTTP request, nó chọn một khối `server` dựa vào địa chỉ/cổng lắng nghe và tên host, rồi chọn khối `location` phù hợp với đường dẫn URI để quyết định cách xử lý. Một ứng dụng thường có các đường dẫn đa dạng: `/api/users`, `/images/logo.PNG`, `/assets/site.css` hoặc `/reports/2026.pdf`. Khớp theo prefix thuần túy đôi khi chưa đủ để biểu diễn các nhóm đường dẫn này.

**Location dùng biểu thức chính quy (regular expression, regex)** cho phép nhận diện cấu trúc đường dẫn, ví dụ “mọi file có đuôi .css hoặc .js” hay “đường dẫn /api/v1/users với phiên bản gồm chữ số”. Nginx có hai cú pháp regex quan trọng:

- `location ~ <regex>`: **phân biệt chữ hoa và chữ thường** (*case-sensitive*).
- `location ~* <regex>`: **không phân biệt chữ hoa và chữ thường** (*case-insensitive*).

Ví dụ, `location ~ \.css$` khớp `/site.css` nhưng không khớp `/site.CSS`. Đổi thành `location ~* \.css$` thì cả hai đều khớp. Đây là khác biệt dễ gây lỗi khi cấu hình static asset, cache header, routing API hoặc quyền truy cập.

Bài thuộc chương **Location** của module `NETWORK_PROXY_NGINX`. Khi thực hành Nginx làm web server, reverse proxy, virtual host, `upstream`, cân bằng tải, TLS/HTTPS, cache và xử lý WebSocket/gRPC, hiểu đúng luật khớp location giúp request được gửi đến đúng backend hoặc đúng handler.

**Mục tiêu học tập**

Sau bài này, bạn có thể:

1. Viết regex location với `~` và `~*`, giải thích kết quả khớp của các URI khác nhau về chữ hoa/thường.
2. Dùng `^`, `$`, `\.`, nhóm `(...)`, lớp ký tự và lượng từ trong các pattern phổ biến.
3. Xác định thứ tự lựa chọn giữa `=`, prefix, `^~` và các regex location.
4. Dự đoán trường hợp regex ghi đè một prefix thông thường và vì sao thứ tự regex trong file quan trọng.
5. Kiểm thử bằng cấu hình `return` và `curl` trước khi dùng `root`, `alias` hoặc `proxy_pass`.
6. Tránh lỗi dẫn tới sai route, gửi yêu cầu nhầm backend hoặc áp dụng chính sách truy cập không như dự định.

## 2. Cú pháp location và ý nghĩa của các ký hiệu

Trong khối `server`, Nginx thường cho phép các dạng:

```nginx
location = /healthz { ... }           # Khớp chính xác URI
location /images/ { ... }             # Khớp tiền tố URI
location ^~ /private/ { ... }         # Prefix được ưu tiên khi là prefix dài nhất
location ~ \.css$ { ... }             # Regex phân biệt hoa/thường
location ~* \.(css|js)$ { ... }       # Regex không phân biệt hoa/thường
```

Các dấu có ý nghĩa riêng:

| Cú pháp | Loại so khớp | Đặc điểm |
|---|---|---|
| `location = /path` | Exact match | Nếu URI khớp chính xác, Nginx kết thúc tìm location |
| `location /path` | Prefix | URI bắt đầu bằng chuỗi `/path`; Nginx ghi nhớ prefix dài nhất |
| `location ^~ /path/` | Prefix đặc biệt | Nếu đây là **prefix dài nhất khớp**, bỏ qua bước xét regex ở cùng cấp tìm kiếm phù hợp |
| `location ~ <regex>` | Regex có phân biệt hoa/thường | `A` và `a` khác nhau |
| `location ~* <regex>` | Regex không phân biệt hoa/thường | `A` và `a` được khớp không phân biệt theo cơ chế regex |
| `location @name` | Named location | Dùng cho điều hướng nội bộ, không được chọn trực tiếp qua URI thông thường |

Chú ý: `~*` là **một modifier của location**, không phải phép nhân hay ký hiệu wildcard. `^~` là modifier cho **prefix**, không phải một regex có dấu `^`. Dấu `^` trong biểu thức `^/api/` là **anchor bắt đầu chuỗi**, hoàn toàn khác ý nghĩa của `^~` đứng sau từ khóa `location`.

Regex location của Nginx dùng thư viện biểu thức chính quy thuộc họ **PCRE/PCRE2** tùy cách xây dựng Nginx. Các pattern dưới đây có cú pháp tương thích thông dụng của PCRE. Không nên giả định regex Nginx hoàn toàn giống glob của shell, `location` prefix hoặc cú pháp regex trong mọi ngôn ngữ lập trình khác.

### So sánh trực tiếp `~` và `~*`

```nginx
location ~ \.CSS$ {
    return 200 "case-sensitive\n";
}

location ~* \.css$ {
    return 200 "case-insensitive\n";
}
```

Nếu không có exact hoặc `^~` prefix chặn bước regex, Nginx xét regex **theo thứ tự khai báo**:

- `/style.CSS` khớp cả hai pattern, nên **regex đầu** (`~ \.CSS$`) thắng.
- `/style.css` không khớp regex đầu do chữ thường, nhưng khớp regex thứ hai (`~*`).
- `/style.CsS` không khớp regex đầu, nhưng khớp regex thứ hai.
- `/style.CSS.map` không khớp vì ký hiệu `$` yêu cầu đuôi `CSS` hoặc `css` nằm cuối URI.

Vì vậy, **kết quả không chỉ phụ thuộc modifier**: khi nhiều regex đều có thể khớp, thứ tự của chúng quyết định location nào được dùng.

## 3. Regex khớp trên phần nào của request?

Nginx dùng **URI đã chuẩn hóa** để tìm location. Về nguyên tắc, quá trình chuẩn hóa có thể bao gồm giải mã ký tự được percent-encode (`%XX`), xử lý thành phần đường dẫn `.` và `..`, và hợp nhất các dấu slash liền nhau khi bật `merge_slashes`.

Giả sử request:

```http
GET /assets/main.CSS?version=2&debug=1 HTTP/1.1
Host: example.test

```

Regex location xét phần đường dẫn URI, ở đây là `/assets/main.CSS`. Phần sau dấu `?` là **query string** và không tham gia phép chọn location thông thường. Vì thế:

- `location ~* \.css$` **khớp** request trên, dù URI gốc có `?version=2&debug=1`.
- `location ~* debug` **không khớp** chỉ vì query có `debug=1`.
- `location ~ \.css$` **không khớp** do đường dẫn thực có đuôi `.CSS`.

Điều này khác khi bạn chủ động dùng biến `$request_uri` trong một regex của directive khác: `$request_uri` có thể bao gồm cả query, còn phép so khớp `location` thông thường dựa trên **URI chuẩn hóa**.

### URI hiện tại có thể thay đổi

Nếu một directive như `rewrite` hoặc `try_files` gây **internal redirect**, Nginx có thể tìm lại location dựa trên URI mới. Khi đó, location cuối cùng không nhất thiết là location đã khớp đầu tiên.

Phân biệt:

- `$request_uri`: URI ban đầu client gửi, thường giữ nguyên để phục vụ truy vết.
- `$uri`: URI hiện tại Nginx đang xử lý, có thể đổi sau rewrite/internal redirect.

Khi debug routing, xem cả hai biến trong access log để hiểu vì sao một request có vẻ “đi vào nhầm location”.

### Ảnh hưởng của hệ điều hành

Trên Linux, so khớp prefix dạng chuỗi thông thường có phân biệt hoa/thường. Trên một số hệ điều hành như macOS/Cygwin, Nginx có quy tắc riêng cho prefix trên môi trường filesystem không phân biệt hoa/thường. Tuy nhiên, với **regex location**, modifier `~` hoặc `~*` vẫn là cách chỉ rõ độ nhạy chữ hoa/thường của biểu thức.

Đừng coi sự khác nhau giữa tên file `Photo.JPG` và `photo.jpg` trên đĩa là cùng một chuyện với sự khác nhau trong **so khớp URI** của Nginx: kết quả phục vụ file còn phụ thuộc hệ thống tệp và cách dùng `root`/`alias`.

## 4. Thứ tự Nginx chọn location

Trong các cấu hình location cơ bản đặt trực tiếp cùng cấp trong một `server`, mô hình quyết định như sau:

1. Kiểm tra **location khớp chính xác** (`=`). Nếu có match, dùng ngay location đó.
2. Tìm các **location tiền tố** và ghi nhớ tiền tố khớp **dài nhất**.
3. Nếu prefix dài nhất có modifier `^~`, sử dụng nó và **không duyệt regex**.
4. Nếu không, duyệt các **regex location** theo **thứ tự xuất hiện trong cấu hình**. Regex đầu tiên khớp sẽ được chọn.
5. Nếu không regex nào khớp, dùng prefix dài nhất đã ghi nhớ.

Mô hình này bao quát các ví dụ trong bài. Với location lồng nhau và các kiểu location khác trên phiên bản mới, việc tìm kiếm có thêm chi tiết; khi hệ thống phức tạp, cần kiểm tra đúng ngữ cảnh lồng nhau thay vì áp dụng máy móc một thứ tự toàn cục.

```mermaid
flowchart TD
    A["Nhận request và URI đã chuẩn hóa"] --> B{"Khớp location = ?"}
    B -->|Có| X["Chọn exact location"]
    B -->|Không| C["Tìm prefix dài nhất"]
    C --> D{"Prefix dài nhất có ^~ ?"}
    D -->|Có| Y["Chọn ^~ prefix"]
    D -->|Không| E["Duyệt regex theo thứ tự khai báo"]
    E --> F{"Có regex khớp?"}
    F -->|Có| Z["Chọn regex đầu tiên khớp"]
    F -->|Không| G["Dùng prefix dài nhất"]
```

**Hai hiểu nhầm thường gặp:**

- “Nginx luôn chọn prefix dài nhất, vì vậy regex không thể thắng prefix.” Sai: prefix thường được **ghi nhớ**, sau đó regex vẫn có thể được thử và được chọn.
- “`~*` luôn được ưu tiên hơn `~` vì nó khớp rộng hơn.” Sai: không có thứ tự ưu tiên riêng giữa hai modifier này; **regex đầu tiên khớp** theo thứ tự khai báo thắng.

### Ví dụ prefix bị regex ghi đè

```nginx
location /assets/ {
    return 200 "prefix assets\n";
}

location ~* \.css$ {
    return 200 "regex css\n";
}
```

Request `/assets/site.css` khớp prefix `/assets/`, nhưng cũng khớp regex. Vì prefix chỉ là prefix thông thường, Nginx chọn **regex css**.

Nếu thay prefix thành:

```nginx
location ^~ /assets/ {
    return 200 "protected prefix assets\n";
}
```

thì `/assets/site.css` sử dụng **prefix `^~`**, không bị regex CSS ghi đè.

Lưu ý điều kiện “prefix dài nhất”: `^~` không phải lựa chọn tuyệt đối nếu còn một prefix dài hơn khớp và cấu hình lồng nhau có thứ tự xử lý riêng. Khi muốn một đường dẫn không thể bị các quy tắc rộng hơn bắt nhầm, hãy thiết kế rõ cả prefix và các nhánh con.

## 5. Cấu hình thực hành: nhìn thấy location được chọn

Thay vì dùng file và backend thật, ta cho mỗi location trả về một chuỗi riêng bằng `return` để quan sát trực tiếp.

Các khối bên dưới là **một cấu hình `server` hoàn chỉnh** để đặt trong ngữ cảnh `http` của Nginx, chẳng hạn một file được include từ `/etc/nginx/conf.d/` nếu bản cài đang dùng cấu trúc đó. Ví dụ lắng nghe tại `127.0.0.1:8080` để thử trên chính máy Nginx; hãy chọn cổng khác nếu 8080 đang được dịch vụ khác dùng.

```nginx
server {
    listen 127.0.0.1:8080;
    server_name location.test;

    # Exact match luôn kết thúc tìm kiếm nếu trùng URI.
    location = /healthz {
        default_type text/plain;
        return 200 "exact-health\n";
    }

    # Bảo vệ cả đường dẫn gốc và nhánh phía dưới.
    location = /private {
        return 403;
    }

    location ^~ /private/ {
        return 403;
    }

    # Prefix thông thường: regex phù hợp vẫn có thể ghi đè.
    location /assets/ {
        default_type text/plain;
        return 200 "prefix-assets\n";
    }

    # Regex 1: chỉ đuôi .CSS viết HOA đúng như pattern.
    location ~ \.CSS$ {
        default_type text/plain;
        return 200 "regex-case-sensitive\n";
    }

    # Regex 2: .css hoặc .js ở mọi kiểu hoa/thường.
    location ~* \.(css|js)$ {
        default_type text/plain;
        return 200 "regex-case-insensitive\n";
    }

    # Prefix fallback.
    location / {
        default_type text/plain;
        return 200 "fallback\n";
    }
}
```

Đây là **cấu hình minh họa để học location matching**. Nó không mở proxy đến backend, không phụ thuộc hệ thống file và chưa cấu hình TLS. Với module triển khai thực tế, location có thể thay các lệnh `return` bằng phục vụ tài nguyên, reverse proxy, cơ chế cache hoặc kiểm soát truy cập tương ứng.

Sau khi tạo cấu hình tại vị trí được Nginx nạp, chạy trên **máy có Nginx**:

```bash
sudo nginx -t
sudo nginx -s reload
```

Chỉ reload sau khi `nginx -t` báo thành công. Xác định listener:

```bash
sudo ss -ltnp | grep ':8080'
```

Ví dụ request:

```bash
curl -i -H 'Host: location.test' \
  http://127.0.0.1:8080/assets/site.CSS
```

Kết quả dự kiến là HTTP 200 với body `regex-case-sensitive`, do regex `~ \.CSS$` xuất hiện trước regex `~* \.(css|js)$`.

### Bảng dự đoán kết quả

Các kết quả sau dựa trên **đúng cấu hình mẫu** ở trên, khi không có rewrite hoặc cấu hình khác ảnh hưởng:

| Request URI | Location được chọn | Kết quả |
|---|---|---|
| `/healthz` | `= /healthz` | `exact-health` |
| `/healthz?file=.CSS` | `= /healthz` | `exact-health`; query không làm đổi location |
| `/Healthz` | `/` | `fallback` |
| `/assets/guide.txt` | `/assets/` | `prefix-assets` |
| `/assets/site.css` | `~* \.(css\|js)$` | `regex-case-insensitive` |
| `/assets/site.CSS` | `~ \.CSS$` | `regex-case-sensitive` |
| `/assets/site.CsS` | `~* \.(css\|js)$` | `regex-case-insensitive` |
| `/script.JS` | `~* \.(css\|js)$` | `regex-case-insensitive` |
| `/script.js.map` | `/` | `fallback` |
| `/private/secret.css` | `^~ /private/` | HTTP 403 |
| `/private` | `= /private` | HTTP 403 |
| `/photos/cat.jpg` | `/` | `fallback` |

Trong bảng, ký hiệu `\|` trong biểu thức ở ô regex là dấu `|` được escape để bảng Markdown không tách cột; cấu hình thật dùng `(css|js)` như trong code block.

Tự thử bằng một nhóm lệnh:

```bash
curl -sS -i -H 'Host: location.test' \
  'http://127.0.0.1:8080/assets/site.css'

curl -sS -i -H 'Host: location.test' \
  'http://127.0.0.1:8080/assets/site.CSS'

curl -sS -i -H 'Host: location.test' \
  'http://127.0.0.1:8080/assets/site.CsS'

curl -sS -i -H 'Host: location.test' \
  'http://127.0.0.1:8080/private/secret.css'

curl -sS -i -H 'Host: location.test' \
  'http://127.0.0.1:8080/healthz?file=.CSS'
```

Dùng `-i` để thấy status, header và body. Nếu phản hồi không giống bảng, trước tiên cần xác định request có đang vào đúng `server` theo `Host` và đúng địa chỉ/cổng hay không; tránh kết luận sai rằng regex hoạt động khác tài liệu.

## 6. Thứ tự regex có thể thay đổi hoàn toàn kết quả

Hai location regex cùng có thể khớp `/assets/site.CSS`:

```nginx
location ~ \.CSS$ {
    return 200 "A-sensitive\n";
}

location ~* \.(css|js)$ {
    return 200 "B-insensitive\n";
}
```

Với thứ tự trên, Nginx chọn **A-sensitive** cho `/assets/site.CSS`.

Đảo vị trí:

```nginx
location ~* \.(css|js)$ {
    return 200 "B-insensitive\n";
}

location ~ \.CSS$ {
    return 200 "A-sensitive\n";
}
```

Bây giờ cùng URI đó sẽ trả **B-insensitive** vì regex không phân biệt hoa/thường đã khớp đầu tiên. Regex thứ hai không còn cơ hội được chọn.

Điều này dẫn tới hai quy tắc triển khai:

1. Đặt regex **cụ thể hơn** phía trên regex tổng quát khi chúng có khả năng cùng khớp.
2. Nếu một đường dẫn phải có **chính sách riêng không được ghi đè**, cân nhắc exact location hoặc prefix `^~` ở vị trí thích hợp và kiểm thử các đường dẫn con.

Ví dụ, nếu regex chung cho file `.php` hoặc `.css` xuất hiện trước quy tắc đường dẫn đặc thù, việc chọn location có thể làm thay đổi backend xử lý, header cache hoặc các kiểm tra quyền. Vấn đề không nằm ở ký tự hoa/thường riêng lẻ mà ở **toàn bộ thuật toán chọn location**.

## 7. Các thành phần regex nên biết

Regex location thường dùng các cấu trúc sau:

| Ký hiệu | Ý nghĩa | Ví dụ |
|---|---|---|
| `^` | Neo đầu URI | `^/api/` |
| `$` | Neo cuối URI | `\.css$` |
| `\.` | Dấu chấm thật | `logo\.png` |
| `.` | Một ký tự bất kỳ theo quy tắc regex | `a.c` có thể khớp `abc` |
| `(a\|b)` | Chọn một trong hai nhóm | `\.(jpg\|png)$` |
| `(?:...)` | Nhóm không tạo capture số | `\.(?:css\|js)$` |
| `[0-9]` | Một chữ số ASCII từ 0 đến 9 | `v[0-9]` |
| `+` | Lặp một hoặc nhiều lần | `[0-9]+` |
| `*` | Lặp không hoặc nhiều lần | `[a-z]*` |
| `?` | Tùy chọn/định lượng 0 hoặc 1 | `jpe?g` |
| `(...)` | Capture group có thể tham chiếu về sau | `([0-9]+)` |

Trong các ví dụ ở ô bảng, dấu `\|` được escape cho cú pháp bảng Markdown. Trong **cấu hình Nginx**, pattern được viết với dấu `|` bình thường, ví dụ `(css|js)`.

### 7.1. Luôn escape dấu chấm trong đuôi file

```nginx
# Sai ý định nếu cần dấu chấm thật:
location ~* .png$ {
    return 200 "too-broad\n";
}

# Chính xác hơn:
location ~* \.png$ {
    return 200 "png-only\n";
}
```

Ở pattern đầu, dấu `.` trong regex có nghĩa là một ký tự bất kỳ, nên có thể khớp chuỗi không chứa dấu chấm theo cách không mong muốn. Pattern thứ hai dùng `\.` để chỉ dấu chấm thật.

Nếu muốn nhận nhiều đuôi ảnh:

```nginx
location ~* \.(jpe?g|png|webp|gif)$ {
    expires 7d;
    add_header Cache-Control "public";
}
```

Đây là ví dụ nhận diện phần mở rộng URI để đặt header cache. Nên chọn chính sách cache theo nội dung, phiên bản tài nguyên và yêu cầu bảo mật thực tế; đừng áp dụng `public` cho nội dung riêng tư.

### 7.2. Giới hạn prefix của một route bằng anchor

```nginx
location ~ ^/api/v[0-9]+/users(?:/|$) {
    return 200 "api-users-case-sensitive\n";
}
```

Pattern yêu cầu đường dẫn bắt đầu từ `/api/v`, theo sau ít nhất một chữ số, rồi `/users`, sau đó là dấu `/` hoặc hết URI.

| URI | Khớp? | Vì sao |
|---|---|---|
| `/api/v1/users` | Có | Đúng prefix và kết thúc URI |
| `/api/v12/users/42` | Có | Có slash sau `users` |
| `/api/v1/usersXYZ` | Không | Sau `users` là chữ `X`, không phải slash/hết chuỗi |
| `/API/v1/users` | Không | `~` phân biệt chữ hoa |
| `/api/vA/users` | Không | `A` không thuộc `[0-9]` |

Đổi modifier từ `~` thành `~*` để `/API/V1/Users` cũng có thể khớp, vì pattern được đánh giá không phân biệt hoa/thường. Việc route API có nên chấp nhận đường dẫn sai kiểu chữ hay không là quyết định thiết kế API; nhiều hệ thống cố ý phân biệt hoa/thường để giảm nhập nhằng.

### 7.3. Nhóm và capture

Regex location có thể lấy dữ liệu từ URI bằng capture. Ví dụ:

```nginx
location ~ ^/reports/(?<report_id>[0-9]+)\.pdf$ {
    default_type text/plain;
    return 200 "report_id=$report_id\n";
}
```

`(?<report_id>...)` tạo **named capture** tên `report_id`; request `/reports/123.pdf` sẽ có body `report_id=123` trong ví dụ.

Khi dùng capture để tạo đường dẫn file hoặc tham số upstream, phải giới hạn pattern chặt và kiểm tra dữ liệu đưa vào. Regex có capture không tự bảo đảm file tồn tại, không cung cấp xác thực và không thay thế kiểm tra quyền truy cập.

**Lưu ý cú pháp:** nếu pattern có lượng từ dùng ngoặc nhọn như `[0-9]{1,3}`, nên đặt toàn bộ regex vào dấu nháy trong file cấu hình Nginx để tránh parser hiểu dấu ngoặc nhọn theo cú pháp khối. Ví dụ:

```nginx
location ~ "^/reports/[0-9]{1,3}\.pdf$" {
    return 200 "report-pattern\n";
}
```

## 8. Sử dụng regex location với reverse proxy và upstream

Nginx có thể chọn backend dựa trên một nhóm đường dẫn regex, ví dụ API có phiên bản đường dẫn:

```nginx
# Trong ngữ cảnh http:
upstream api_pool {
    server 127.0.0.1:9000;
}

server {
    listen 127.0.0.1:8080;
    server_name api.test;

    # Nhận /api/v1/..., /API/V2/... theo regex case-insensitive.
    location ~* ^/api/v[0-9]+/ {
        proxy_pass http://api_pool;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    location / {
        return 404;
    }
}
```

Ví dụ giả định một backend thật sự đang lắng nghe tại `127.0.0.1:9000`. Nếu không có backend, Nginx có thể nạp cấu hình hợp lệ nhưng trả lỗi `502 Bad Gateway` khi request vào route API.

**Quy tắc đặc biệt với `proxy_pass`:** khi `location` được khai báo bằng **regex**, Nginx không thể xác định phần URI prefix cần thay thế bằng cách thông thường. Vì vậy, dạng `proxy_pass` **không có URI phía sau host/upstream** là lựa chọn phù hợp:

```nginx
# Trong regex location:
proxy_pass http://api_pool;
```

Không thêm dấu `/` như dạng `proxy_pass http://api_pool/;` với ý định tự động cắt prefix; cách thêm URI này không phù hợp với quy tắc `proxy_pass` trong regex location và có thể khiến `nginx -t` báo lỗi. Nếu thực sự muốn đổi đường dẫn, hãy thiết kế rewrite hoặc ánh xạ rõ ràng, kiểm tra URI phía backend nhận được và tránh tự suy diễn như khi dùng prefix location.

Regex location cũng có thể dùng trong cấu hình cache, WebSocket hoặc gRPC, nhưng phải tuân thủ các directive của giao thức tương ứng. Ví dụ, WebSocket cần các header Upgrade/Connection và timeout phù hợp; gRPC dùng `grpc_pass` chứ không phải `proxy_pass` cho lưu lượng gRPC thông thường.

### Khi nào không nên dùng regex để route?

Nếu chỉ có một prefix cố định như `/api/`, dạng:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
```

thường dễ hiểu hơn. Regex có thêm chi phí so khớp và tương tác với thứ tự location. Chỉ chọn regex khi thật sự cần biểu diễn cấu trúc URI hoặc nhiều nhóm đường dẫn.

## 9. Kết hợp regex với `root` và `alias`

Khi Nginx làm web server, một regex location có thể phục vụ tệp dựa vào phần mở rộng, nhưng **match URI** và **tìm file trên đĩa** là hai chuyện khác nhau.

Ví dụ:

```nginx
server {
    listen 127.0.0.1:8080;
    server_name files.test;

    root /srv/www;

    location ~* \.(png|jpg|jpeg)$ {
        try_files $uri =404;
    }
}
```

Request `/images/LOGO.PNG` có thể vào location regex không phân biệt hoa/thường. Nhưng trên Linux, nếu chỉ tồn tại file `/srv/www/images/logo.png` thì Nginx có thể trả `404` do **tên file trên đĩa phân biệt hoa/thường**. Modifier `~*` không tự đổi chữ trong đường dẫn thành chữ thường hay tự tìm file có tên khác.

Nếu sử dụng `alias` bên trong regex location, cần chú ý phần đường dẫn được tạo. Tài liệu Nginx khuyến nghị dùng các capture trong regex để xác định đường dẫn file:

```nginx
location ~ ^/downloads/(?<file_id>[a-z0-9_-]+)\.pdf$ {
    alias /srv/reports/$file_id.pdf;
}
```

Với request `/downloads/report_01.pdf`, capture `$file_id` là `report_01`. File tương ứng dự kiến là `/srv/reports/report_01.pdf`, nếu tồn tại và worker có quyền đọc. Pattern ở đây giới hạn chữ, chữ số, dấu gạch dưới và gạch ngang để tránh cho client đưa dấu slash hoặc `..` tùy ý vào capture.

Nếu cần phục vụ một thư mục tĩnh đơn giản, prefix location với `root` hoặc `alias` phù hợp thường dễ đọc hơn regex. Đặc biệt, đừng dùng một regex đuôi file rộng để mặc nhiên cho phép tải nội dung nhạy cảm trong thư mục nội bộ.

## 10. Chú ý khi đặt regex cho kiểm soát truy cập

Location matching có thể trở thành một phần của chính sách truy cập, nên sai thứ tự có thể gây hệ quả lớn hơn việc trả nhầm CSS.

Ví dụ bạn muốn các request dưới `/private/` luôn bị chặn:

```nginx
location = /private {
    return 403;
}

location ^~ /private/ {
    return 403;
}

location ~* \.(css|js|png)$ {
    # Chỉ dùng ví dụ về chính sách tài nguyên công khai.
    root /srv/public;
}
```

Bởi `/private/` là prefix `^~` phù hợp dài nhất cho `/private/report.png`, regex đuôi `.png` không ghi đè quy tắc chặn. Exact location `= /private` xử lý thêm đường dẫn không có slash.

Nhưng **location không thay thế phân quyền của ứng dụng**. Với hệ thống thật, phải kiểm tra các đường dẫn có thể bypass, route tương đương, URI chuẩn hóa, internal redirect và mọi đường tới backend. Có thể cần thêm xác thực, phân quyền hoặc các chính sách ở tầng upstream.

Một tình huống khác: cấu hình regex `location ~* \.(jpg|png)$` và prefix `location /uploads/`. Nếu prefix thường chỉ đặt một quy tắc hạn chế nào đó nhưng regex được chọn, **cấu hình hạn chế ở prefix có thể không áp dụng như người viết kỳ vọng**. Khi gộp chính sách, nên đặt nó ở mức phù hợp hoặc ưu tiên prefix bằng `^~`, kiểm thử bằng nhiều biến thể đường dẫn và chữ hoa/thường.

## 11. Quy trình debug khi regex location khớp sai

Khi request vào nhầm backend hoặc Nginx áp dụng sai header/cache:

**Bước 1 — Kiểm tra Nginx đang dùng cấu hình nào.**

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -t` kiểm tra tính hợp lệ; `nginx -T` in toàn bộ cấu hình sau include. Trong môi trường có nhiều file cấu hình, thứ tự include có thể ảnh hưởng thứ tự regex. Không giả định thứ tự theo tên file nếu chưa xem output nạp thực tế. Chỉ sử dụng `nginx -T` tại môi trường có quyền vì cấu hình có thể chứa thông tin triển khai.

**Bước 2 — Xác nhận đúng virtual host.**

```bash
curl -v -H 'Host: location.test' \
  'http://127.0.0.1:8080/assets/site.CSS'
```

Nếu `Host` không khớp `server_name` dự định, Nginx có thể chọn default server khác cho địa chỉ/cổng, khiến bảng location đang xem không có tác dụng với request.

**Bước 3 — Dùng response để xác định chính xác location được chọn.**

Trong môi trường thử nghiệm, thay handler bằng các phản hồi `return 200 "name\n";` khác nhau như ở mục 5. Khi không thể thay handler, có thể dùng header hoặc access log riêng ở từng location, nhưng cần kiểm tra cơ chế kế thừa các directive log/header để không làm sai kết luận.

**Bước 4 — Tính lại thứ tự theo thuật toán.**

Hãy hỏi:

1. Có exact location `=` khớp URI không?
2. Prefix dài nhất là gì; có `^~` không?
3. Nếu regex được xét, regex nào xuất hiện **trước và khớp đầu tiên**?
4. URI đang so khớp là URI chuẩn hóa nào, có internal redirect không?
5. Pattern có escape dấu chấm và dùng anchor đủ chặt không?

**Bước 5 — Phân biệt sai location với lỗi xử lý bên trong location.**

- Nhận `404` có thể do `try_files` không tìm được file, dù location đã khớp đúng.
- Nhận `502` có thể do backend không hoạt động, dù regex đã đưa request đúng vào `proxy_pass`.
- Nhận header cache không mong muốn có thể do thứ tự regex, cấu hình `add_header`, hoặc kế thừa directive.
- Nhận URL chuyển hướng khác dự kiến có thể do `rewrite`/internal redirect và lần chọn location tiếp theo.

Không thể kết luận regex khớp sai chỉ từ một status code. Cần thấy handler thực sự được thực thi và đường đi request.

### Bảng lỗi phổ biến

| Hiện tượng | Khả năng | Cách xác minh |
|---|---|---|
| `/style.CSS` không vào `~ \.css$` | Regex phân biệt hoa/thường | So `~` với `~*` |
| `/style.css` bị regex tổng quát bắt trước | Regex đầu tiên khớp thắng | Đọc thứ tự regex trong `nginx -T` |
| `/assets/site.css` không vào `/assets/` | Prefix thường bị regex ghi đè | Xét `^~` nếu cần giữ prefix |
| `/private/report.png` đi vào quy tắc ảnh công khai | Chính sách private chưa được ưu tiên đúng | Exact và `^~`; kiểm tra cả URI có/không slash |
| `/file.css.map` bị khớp sai | Pattern không có `$` hoặc dấu `.` không escape | Dùng `\.css$` nếu cần đúng đuôi |
| Regex không khớp khi URL có query | Nhầm query với path hoặc pattern khác | Location xét URI path đã chuẩn hóa |
| `~*` khớp nhưng file vẫn 404 | Tên file trên đĩa khác chữ hoa/thường | `root`/`alias` và file thật |
| Sau `rewrite` request vào location khác | Internal redirect tạo vòng chọn lại | Log cả `$uri` và `$request_uri` |
| `nginx -t` báo lỗi `proxy_pass` có URI trong regex | Dạng `proxy_pass` không hợp lệ cho regex location | Dùng `proxy_pass http://upstream;`, tách rewrite nếu cần |

## 12. Bài tập thực hành

### Bài tập 1 — Dự đoán phân biệt hoa/thường

Có:

```nginx
location ~ \.jpg$ {
    return 200 "A\n";
}

location ~* \.jpg$ {
    return 200 "B\n";
}

location / {
    return 200 "C\n";
}
```

Giả sử không có exact hoặc `^~` prefix phù hợp khác. Hãy dự đoán:

| URI | Kết quả |
|---|---|
| `/a.jpg` | `A` |
| `/a.JPG` | `B` |
| `/a.JpG` | `B` |
| `/a.jpeg` | `C` |
| `/a.jpg?size=2` | `A` |

Giải thích: `~ \.jpg$` chỉ khớp đuôi chữ thường đúng như pattern và được khai báo trước. `~*` bắt các biến thể chữ hoa/thường không khớp regex đầu. Query không được dùng để chọn location.

### Bài tập 2 — Tìm request bị regex ghi đè prefix

```nginx
location /api/ {
    return 200 "api-prefix\n";
}

location ~* \.json$ {
    return 200 "json-regex\n";
}
```

Request `/api/items.json` trả gì? Nếu muốn mọi đường dẫn dưới `/api/` luôn dùng prefix thay vì regex mở rộng file, sửa ra sao?

**Đáp án:** request trả `json-regex`. Có thể đổi prefix thành `location ^~ /api/` để Nginx bỏ qua regex khi đây là prefix dài nhất phù hợp. Cần kiểm tra cả các location lồng và prefix dài hơn nếu cấu hình thực tế phức tạp.

### Bài tập 3 — Sửa regex quá rộng

Một người viết:

```nginx
location ~* .css {
    return 200 "css\n";
}
```

Vì sao pattern này có thể bắt nhầm những URI không phải file CSS? Hãy sửa để chỉ nhận URI kết thúc bằng `.css`, không phân biệt hoa/thường.

**Đáp án:** dấu `.` không escape khớp ký tự bất kỳ và pattern thiếu anchor cuối. Dùng `location ~* \.css$`.

### Bài tập 4 — Thứ tự regex

Hai location:

```nginx
location ~* \.(png|jpg)$ {
    return 200 "general-images\n";
}

location ~ ^/avatars/.+\.png$ {
    return 200 "avatars\n";
}
```

`/avatars/user.png` vào location nào? Cần làm gì nếu muốn nó vào location `avatars`?

**Đáp án:** vào `general-images` vì regex không phân biệt hoa/thường đầu tiên đã khớp. Đặt regex `^/avatars/...` lên trước regex tổng quát, hoặc dùng một prefix `^~ /avatars/` nếu yêu cầu xử lý toàn bộ nội dung dưới prefix nhất quán và không cần regex.

### Bài tập 5 — Regex với đuôi JSON và query

Có:

```nginx
location ~* \.json$ {
    return 200 "json\n";
}
```

Request `/api/products.json?page=2` có khớp không? Request `/api/products?format=json` có khớp không?

**Đáp án:** request đầu **khớp**, vì URI path kết thúc `.json`. Request thứ hai **không khớp**, vì `json` chỉ nằm trong query.

### Bài tập 6 — Regex location và reverse proxy

Một cấu hình:

```nginx
location ~* ^/api/v[0-9]+/ {
    proxy_pass http://127.0.0.1:9000/;
}
```

Vấn đề là gì?

**Đáp án:** trong regex location, `proxy_pass` không nên chứa **phần URI** sau địa chỉ upstream, vì Nginx không xác định được prefix cần thay thế theo quy tắc thông thường. Dùng `proxy_pass http://127.0.0.1:9000;` hoặc thiết kế rewrite/routing tường minh và kiểm chứng URI backend nhận được.

## 13. Ghi nhớ và tài liệu chính thức

- `~` là **regex phân biệt chữ hoa/thường**; `~*` là **regex không phân biệt hoa/thường**.
- Nginx khớp location với **URI path đã chuẩn hóa**; **query string không quyết định** location thông thường.
- `=` khớp chính xác và kết thúc tìm kiếm. Prefix dài nhất có `^~` có thể bỏ qua regex. Các regex còn lại xét **theo thứ tự xuất hiện**, và **regex đầu tiên khớp** thắng.
- Prefix thường có thể bị regex ghi đè. Thứ tự `~`/`~*` quan trọng hơn việc regex nào khớp nhiều loại URI hơn.
- Dùng `\.` cho dấu chấm thật, `$` để khóa cuối URI, `^` để khóa đầu URI; kiểm thử các biến thể chữ hoa/thường và đường dẫn con.
- Trong regex location làm reverse proxy, dùng `proxy_pass` **không có URI hậu tố**, rồi xử lý rewrite riêng khi cần.
- Match regex thành công không chứng minh file tồn tại hay backend đang khỏe. Phân biệt lỗi chọn location, lỗi file, lỗi upstream và quyền truy cập.

Để kiểm tra sâu thêm ngữ nghĩa và các trường hợp đặc biệt, tham khảo tài liệu Nginx chính thức:

- [ngx_http_core_module — location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): cú pháp, chuẩn hóa URI, thứ tự tìm exact/prefix/regex và `alias`.
- [ngx_http_proxy_module — proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): URI gửi upstream và giới hạn `proxy_pass` trong regex location.

Khi không chắc request sẽ vào đâu, cách đáng tin cậy nhất là **đọc cấu hình được nạp, áp dụng đúng thứ tự so khớp và viết phép thử `curl` cho những URI cụ thể**. Cách này giúp tránh lỗi route âm thầm trong Nginx khi hệ thống có nhiều virtual host, backend, cache và quy tắc truy cập.
