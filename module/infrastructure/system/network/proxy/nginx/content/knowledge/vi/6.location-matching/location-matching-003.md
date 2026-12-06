# Location theo tiền tố và tiền tố có ^~ trong Nginx

Trong Nginx, `server_name` quyết định virtual host xử lý một hostname, còn `location` quyết định **cách xử lý URI của request** bên trong virtual host đã chọn. Có những cấu hình nhìn rất hợp lý nhưng hoạt động không như mong muốn: một request `/assets/app.js` lại vào `location ~* \.js$` thay vì `location /assets/`, hoặc `location ^~ /api/` không ngăn được regex “chiếm” một URI nằm sâu hơn dưới `/api/v2/`.

Nguồn gốc thường là hiểu sai **location theo tiền tố thông thường** và **location tiền tố có `^~`**. Hai dạng này cùng so khớp phần đầu của URI, nhưng cách chúng tương tác với regex rất khác nhau.

Đây là bài thuộc chương **Location** của module `NETWORK_PROXY_NGINX`. Trong phạm vi thực hành Nginx làm web server và reverse proxy, bài học liên hệ cách chọn location với nội dung tĩnh, `proxy_pass` tới upstream, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng và logging. Chúng ta tập trung vào **quy tắc khớp location của HTTP Nginx**; module `stream` chuyên proxy TCP/UDP có cấu trúc khác.

Sau khi học, bạn có thể:

- Phân biệt `location /path/` và `location ^~ /path/` dựa trên **thuật toán chọn location**, không chỉ cách viết.
- Dự đoán kết quả khi prefix, prefix `^~`, exact và regex cùng có thể khớp một URI.
- Giải thích vì sao **prefix dài nhất** vẫn quan trọng ngay cả khi có một prefix `^~` ngắn hơn.
- Kiểm tra ảnh hưởng của dấu `/` cuối, query string, URI normalization và internal redirect.
- Viết, kiểm thử và chẩn đoán cấu hình phục vụ file tĩnh, reverse proxy, cache và kiểm soát truy cập theo đường dẫn.

## 1. Bốn dạng location cần đặt trong cùng bức tranh

Một cấu hình Nginx thường có các dạng sau:

```nginx
server {
    listen 8080;
    server_name nginx-lab.example;

    location = /health {
        return 200 "exact\n";
    }

    location ^~ /assets/ {
        return 200 "prefix ^~\n";
    }

    location /api/ {
        return 200 "prefix thường\n";
    }

    location ~* \.(css|js)$ {
        return 200 "regex không phân biệt hoa/thường\n";
    }
}
```

| Cú pháp | Kiểu so khớp | Ý nghĩa | Tương tác với regex |
| --- | --- | --- | --- |
| `location = /health` | **Exact**: khớp toàn URI | Chỉ đúng đường dẫn `/health` sau khi Nginx chuẩn hóa URI để chọn location | Khớp là dừng ngay, không kiểm tra regex |
| `location /api/` | **Prefix thường**: URI bắt đầu bằng `/api/` | Có thể khớp `/api/users`, `/api/v1/orders` | Khi là prefix dài nhất, Nginx vẫn có thể chọn regex khớp |
| `location ^~ /assets/` | **Prefix có `^~`**: vẫn là phép khớp tiền tố | Có thể khớp `/assets/a.css`, `/assets/img/logo.svg` | Nếu là **prefix dài nhất**, Nginx bỏ qua vòng xét regex ở cấp lựa chọn tương ứng |
| `location ~ \.php$` | **Regex phân biệt hoa/thường** | Khớp các URI thỏa biểu thức PCRE | Regex khớp đầu tiên thắng nếu bước xét regex được thực hiện |
| `location ~* \.(css\|js)$` | **Regex không phân biệt hoa/thường** | Khớp các URI kết thúc bằng .css/.js bất kể kiểu hoa/thường | Tương tự regex thường, nhưng không phân biệt case |

Dấu `^~` là **một modifier của prefix**, không phải toán tử chính quy. Đừng nhầm với ký tự `^` bắt đầu chuỗi trong regex hay ký hiệu `~` mở đầu regex.

Để phân tích đúng, luôn giả định request đã vào **một khối `server` cụ thể**. Hai `location` ở hai virtual host khác nhau không cạnh tranh trực tiếp với nhau. `server_name`/`listen` được xét ở một bước trước.

## 2. Thuật toán lựa chọn location ở mức cơ bản

Với các location được khai báo trực tiếp trong cùng khối `server`, không lồng nhau, cách Nginx chọn thường được mô tả bằng các bước:

1. Kiểm tra `location = ...`. Nếu có exact location khớp toàn URI, **chọn ngay** và kết thúc tìm kiếm.
2. Tìm tất cả location **theo tiền tố** có thể khớp URI, gồm prefix thường và prefix `^~`. **Ghi nhớ prefix dài nhất**.
3. Nếu prefix dài nhất được đánh dấu `^~`, **chọn prefix đó** mà không tiếp tục xét các regex cùng cấp.
4. Nếu prefix dài nhất là prefix thường (hoặc không có prefix phù hợp), xét các location regex theo **thứ tự khai báo**, chọn **regex đầu tiên khớp** nếu có.
5. Nếu không có regex phù hợp, quay lại **prefix dài nhất đã nhớ**. Nếu không có location được cấu hình khớp, Nginx dùng hành vi xử lý phù hợp của server/module hiện hành; trong thực hành thường khai báo `location /` làm fallback rõ ràng.

```mermaid
flowchart TD
    A["URI đã chuẩn hóa trong server đã chọn"] --> B{"Có exact location = khớp?"}
    B -->|Có| X["Chọn exact, dừng"]
    B -->|Không| C["Tìm prefix dài nhất<br/>(thường hoặc ^~)"]
    C --> D{"Prefix dài nhất có ^~?"}
    D -->|Có| P["Chọn prefix ^~; bỏ qua regex"]
    D -->|Không| E{"Regex đầu tiên khớp?"}
    E -->|Có| R["Chọn regex"]
    E -->|Không| F["Chọn prefix dài nhất<br/>nếu có"]
```

Có thể ghi nhớ thứ tự trong một dòng:

**Exact → prefix dài nhất → nếu prefix dài nhất có `^~` thì chọn ngay; nếu không, regex đầu tiên khớp → fallback về prefix dài nhất.**

Điểm quyết định là **“prefix dài nhất”**, không phải “cứ tồn tại một prefix `^~` khớp thì regex bị tắt cho cả nhánh”. Khi nhiều prefix cùng khớp, Nginx phải chọn prefix dài nhất trước khi xét tính chất `^~`.

> Các ví dụ chính của bài dùng location đặt trực tiếp dưới `server` để làm rõ thuật toán. Nginx còn hỗ trợ **location lồng nhau**, và việc chọn regex ở các mức lồng có thể có quy tắc phức tạp hơn. Đừng suy luận thứ tự toàn cục cho mọi cấp lồng chỉ từ bảng đơn giản này; khi thiết kế cấu hình lồng nhau, cần kiểm thử cụ thể.

## 3. Prefix thường: khớp từ đầu URI, chưa chắc là kết quả cuối

Cú pháp đơn giản:

```nginx
location /images/ {
    # Phục vụ hoặc xử lý mọi URI bắt đầu bằng /images/
}
```

Prefix này khớp:

- `/images/logo.png`;
- `/images/2026/banner.jpg`;
- `/images/`;
- `/images/a.css?rev=7`, vì phần query không tham gia so khớp location.

Nó không khớp:

- `/image/logo.png` (khác tên prefix);
- `/images` (thiếu dấu `/` cuối);
- `/images-old/logo.png` (không bắt đầu bằng chính chuỗi `/images/`).

### 3.1. Prefix dài hơn thắng prefix ngắn hơn nếu không bị regex vượt qua

```nginx
server {
    listen 8080;

    location / {
        return 200 "root\n";
    }

    location /app/ {
        return 200 "app\n";
    }

    location /app/admin/ {
        return 200 "admin\n";
    }
}
```

Không có regex, do đó:

| URI | Các prefix khớp | Kết quả |
| --- | --- | --- |
| `/` | `/` | `root` |
| `/app/users` | `/`, `/app/` | `app` |
| `/app/admin/list` | `/`, `/app/`, `/app/admin/` | `admin` |
| `/application` | `/` | `root` |

Nginx không chọn prefix được khai báo trước. Nó chọn **prefix khớp dài nhất**; thứ tự viết các prefix thường không làm thay đổi kết quả ở ví dụ này.

### 3.2. Regex có thể thắng prefix thường dài nhất

Bổ sung:

```nginx
location /app/ {
    return 200 "app prefix\n";
}

location ~* \.(css|js)$ {
    return 200 "static extension regex\n";
}
```

Đối với `/app/main.js`, Nginx ghi nhớ `/app/` là prefix dài nhất, sau đó vẫn xét regex. Regex `~* \.(css|js)$` khớp nên **regex được chọn**, dù `/app/` đã khớp từ trước.

Với `/app/profile`, regex không khớp nên Nginx quay về `/app/`. Đây là hành vi cốt lõi của **prefix thường**: nó là **ứng viên được nhớ**, chưa hẳn là location cuối cùng.

## 4. Prefix có `^~`: bỏ qua regex khi chính nó dài nhất

Cú pháp:

```nginx
location ^~ /assets/ {
    return 200 "assets prefix ^~\n";
}
```

Nó vẫn khớp chuỗi đầu URI như `location /assets/`. Dấu `^~` thay đổi **bước tiếp theo của thuật toán**: nếu `/assets/` là prefix dài nhất phù hợp, Nginx **không thử các regex cạnh tranh cùng cấp**, kể cả regex được khai báo trước location đó trong file.

Ví dụ:

```nginx
server {
    listen 8080;

    location ^~ /assets/ {
        return 200 "assets ^~\n";
    }

    location ~* \.(css|js)$ {
        return 200 "regex extension\n";
    }

    location / {
        return 200 "fallback\n";
    }
}
```

| URI | Prefix dài nhất | Regex có được xét? | Location cuối |
| --- | --- | --- | --- |
| `/assets/app.js` | `^~ /assets/` | Không | `^~ /assets/` |
| `/assets/theme.CSS` | `^~ /assets/` | Không | `^~ /assets/` |
| `/assets/logo.png` | `^~ /assets/` | Không | `^~ /assets/` |
| `/files/app.js` | `/` | Có | `~* \.(css\|js)$` |
| `/files/readme.txt` | `/` | Có nhưng không khớp | `/` |

Ở đây, `^~` hữu ích khi muốn toàn bộ request thuộc một khu vực được xử lý ổn định bởi một prefix location, chẳng hạn thư mục chứa **tài sản tĩnh đã được kiểm soát**. Nhưng nó **không phải một chỉ thị bảo mật** và không tự chặn request; nó chỉ điều chỉnh cách chọn location.

### 4.1. Cạm bẫy quan trọng: có `^~` khớp nhưng không phải prefix dài nhất

Xem ba location:

```nginx
server {
    listen 8080;

    location ^~ /api/ {
        return 200 "api ^~\n";
    }

    location /api/v2/ {
        return 200 "api v2 prefix thuong\n";
    }

    location ~* \.json$ {
        return 200 "regex json\n";
    }
}
```

Với request `/api/v2/users.json`:

- `^~ /api/` khớp, vì URI bắt đầu bằng `/api/`.
- `/api/v2/` **cũng khớp và dài hơn**, nên **đây mới là prefix dài nhất**.
- Prefix dài nhất **không có `^~`**, Nginx tiếp tục kiểm tra regex.
- `~* \.json$` khớp, vì vậy **regex được chọn**.

Với `/api/v1/users.json`:

- `/api/v2/` không khớp;
- `^~ /api/` là prefix dài nhất;
- Regex bị bỏ qua, nên chọn **`^~ /api/`**.

Đây là lỗi suy luận thường gặp: **`^~` không “khóa” toàn bộ cây URI bên dưới nó nếu tồn tại prefix dài hơn trong cùng cấp lựa chọn**.

Muốn `/api/v2/` cũng tránh regex, cần thiết kế rõ location đó:

```nginx
location ^~ /api/ {
    # Xử lý các nhánh API còn lại
}

location ^~ /api/v2/ {
    # Xử lý riêng nhánh API v2 và cũng bỏ qua regex
}
```

Việc cùng dùng `^~` chỉ cần thiết nếu bạn thực sự muốn nhánh dài hơn **không** chịu ảnh hưởng của regex. Không nên tự động thêm `^~` cho mọi location khi chưa hiểu nhu cầu xử lý file, cache, quyền truy cập và rewrite.

### 4.2. Exact vẫn thắng `^~`

```nginx
location = /assets/health {
    return 200 "exact health\n";
}

location ^~ /assets/ {
    return 200 "assets ^~\n";
}
```

`/assets/health` khớp cả hai dạng nhưng **exact thắng**. Từ `^~` không có nghĩa “ưu tiên hơn `=`”.

## 5. Bài lab đầy đủ: xác định location cho mười URI

Đây là một cấu hình thử nghiệm **không cần backend hoặc file tĩnh**, vì từng location trả một chuỗi mô tả trực tiếp. Đặt các khối sau trong một `server` thuộc context `http` của Nginx thử nghiệm và đảm bảo không có server khác tranh chấp địa chỉ/cổng; sử dụng cổng 8080 để tránh yêu cầu đặc quyền cổng 80.

```nginx
server {
    listen 8080;
    server_name location-lab.example;

    location = /assets/ping {
        add_header X-Selected-Location "exact-assets-ping" always;
        return 200 "exact-assets-ping\n";
    }

    location ^~ /assets/ {
        add_header X-Selected-Location "caret-assets" always;
        return 200 "caret-assets\n";
    }

    location /assets/private/ {
        add_header X-Selected-Location "plain-private" always;
        return 200 "plain-private\n";
    }

    location /public/ {
        add_header X-Selected-Location "plain-public" always;
        return 200 "plain-public\n";
    }

    location ~* \.(css|js)$ {
        add_header X-Selected-Location "regex-static-ext" always;
        return 200 "regex-static-ext\n";
    }

    location / {
        add_header X-Selected-Location "root-fallback" always;
        return 200 "root-fallback\n";
    }
}
```

Vì tất cả location đều trả text, bạn có thể đọc header `X-Selected-Location` để biết chắc location nào xử lý request. Việc thêm `add_header` tại các location này chỉ phục vụ lab; trong hệ thống thật cần chú ý quy tắc **kế thừa theo nhóm** của `add_header` khi khai báo response security headers ở cấp `server` hoặc `http`.

Dự đoán:

| URI request | Prefix dài nhất | Bước regex | Kết quả |
| --- | --- | --- | --- |
| `/assets/ping` | Không cần xét sau exact | Bỏ qua | `exact-assets-ping` |
| `/assets/app.js` | `^~ /assets/` | Không xét | `caret-assets` |
| `/assets/theme.CSS?ver=2` | `^~ /assets/` | Không xét | `caret-assets` |
| `/assets/logo.svg` | `^~ /assets/` | Không xét | `caret-assets` |
| `/assets/private/file.txt` | `/assets/private/` (plain dài hơn) | Có, không khớp | `plain-private` |
| `/assets/private/file.js` | `/assets/private/` (plain dài hơn) | Có, khớp | `regex-static-ext` |
| `/public/app.js` | `/public/` | Có, khớp | `regex-static-ext` |
| `/public/readme.txt` | `/public/` | Có, không khớp | `plain-public` |
| `/other/app.css` | `/` | Có, khớp | `regex-static-ext` |
| `/assets2/app.js` | `/` (không khớp `/assets/`) | Có, khớp | `regex-static-ext` |

Đặc biệt, ba request đáng chú ý:

- `/assets/app.js` chọn `^~ /assets/` dù regex .js cũng có thể khớp.
- `/assets/private/file.js` chọn **regex**, vì `/assets/private/` là prefix dài hơn nhưng không có `^~`.
- `/assets/ping` chọn **exact**, dù cũng bắt đầu bằng `/assets/`.

Ba trường hợp này cùng xuất hiện trong một cấu hình sẽ kiểm tra xem bạn có hiểu **thứ tự ra quyết định** thay vì chỉ học thuộc “`^~` mạnh hơn regex” hay không.

### 5.1. Thử trực tiếp bằng curl

Nếu Nginx lab đã nạp cấu hình và đang nghe tại `127.0.0.1:8080`:

```bash
# Kiểm tra cấu hình, rồi reload bằng phương pháp phù hợp môi trường lab
sudo nginx -t
sudo nginx -s reload

# Exact
curl -i -H 'Host: location-lab.example' \
  http://127.0.0.1:8080/assets/ping

# ^~ prefix dài nhất
curl -i -H 'Host: location-lab.example' \
  http://127.0.0.1:8080/assets/app.js

# Prefix thường dài hơn ^~, regex thắng
curl -i -H 'Host: location-lab.example' \
  http://127.0.0.1:8080/assets/private/file.js

# Prefix thường dài hơn ^~, regex không khớp
curl -i -H 'Host: location-lab.example' \
  http://127.0.0.1:8080/assets/private/file.txt

# Prefix thường, có regex match
curl -i -H 'Host: location-lab.example' \
  'http://127.0.0.1:8080/public/app.js?rev=7'
```

Trong response, quan sát `X-Selected-Location` và body. Cùng một cấu hình có thể khác kết quả dự đoán nếu request thực tế đi tới Nginx instance khác, vhost khác hoặc bị một lớp proxy đứng trước sửa URI/Host; xác minh đúng `listen` và `server_name` trước.

## 6. Các trường hợp ranh giới của phép khớp prefix

### 6.1. `/api` và `/api/` là hai prefix khác nhau

Xem:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
```

`/api/users` bắt đầu bằng `/api/` nên khớp; `/api` **không** bắt đầu bằng `/api/` nên không khớp prefix này. Với location prefix kết thúc bằng dấu `/` và dùng một số chỉ thị chuyển tiếp như `proxy_pass`, Nginx còn có hành vi **redirect 301** từ đường dẫn tương ứng **không có dấu `/` cuối** sang dạng có `/`. Ví dụ request `/api` có thể nhận `301` đến `/api/`, trừ khi có location exact riêng xử lý `/api`. Vì vậy không nên kết luận mọi request `/api` đều lập tức được xử lý bởi `location /`.

Nếu cần quy tắc rõ ràng, khai báo exact:

```nginx
location = /api {
    return 308 /api/;
}

location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
```

Mã `308` giữ nguyên method theo ngữ nghĩa HTTP redirect hiện đại, hữu ích khi bạn không muốn `POST` bị client đổi sang `GET`; tuy nhiên client cần hỗ trợ phù hợp và bạn vẫn phải cân nhắc tác động của redirect với API đang hoạt động.

Tương tự, `location /api` **có thể** khớp cả `/apiculture` hoặc `/api-v2`, vì nó so khớp chuỗi ký tự đầu, **không kiểm tra ranh giới thành phần đường dẫn**. Nếu chỉ muốn namespace `/api/`, hãy dùng prefix có dấu `/` cuối và thêm exact cho trường hợp cần thiết.

### 6.2. Query string không quyết định location

Đối với:

```text
GET /assets/app.js?version=3&theme=dark HTTP/1.1
```

Nginx chọn location dựa trên **phần đường dẫn URI**, ở đây là `/assets/app.js`, không dựa trên `?version=3&theme=dark`. Hai request sau sẽ được xét cùng đường dẫn location:

```text
/assets/app.js?version=1
/assets/app.js?version=99
```

Query string vẫn có thể ảnh hưởng đến cache key, upstream request, ứng dụng hoặc các chỉ thị khác, nhưng nó **không thay đổi việc so khớp prefix/regex location theo URI path**.

### 6.3. URI dùng để match được chuẩn hóa

Khi tìm location, Nginx làm việc với **URI đã được chuẩn hóa**: giải mã một số dạng percent-encoding, xử lý các thành phần đường dẫn `.` và `..`, và theo mặc định hợp nhất các dấu `/` liên tiếp khi `merge_slashes on`.

Ví dụ:

```text
/assets//app.js
/assets/./app.js
/assets/css/../app.js
```

Trong cấu hình mặc định, các dạng trên có thể dẫn tới cùng URI được dùng để chọn location là `/assets/app.js`. Do đó, không nên suy luận location chỉ bằng cách tìm kiếm chuỗi thô trong request line.

Hai biến thường dùng khi debug:

| Biến | Nội dung | Lưu ý |
| --- | --- | --- |
| `$request_uri` | URI request gốc như Nginx nhận, thường gồm query string | Dùng để đối chiếu dữ liệu client gửi; giữ phần query |
| `$uri` / `$document_uri` | URI hiện tại đã chuẩn hóa, có thể thay đổi do rewrite/internal redirect | Gần với đường dẫn đang được dùng trong các pha xử lý, không bao gồm query string |

Nếu vận hành với `merge_slashes off` hoặc có rewrite phức tạp, cần kiểm tra riêng. Việc tắt `merge_slashes` có thể ảnh hưởng đến bảo mật/định tuyến và không nên làm chỉ để “chữa” một location chưa hiểu rõ.

### 6.4. Chữ hoa/chữ thường và phần mở rộng

`location /assets/` là phép khớp prefix chữ theo cách xử lý URI của Nginx; trên các nền tảng Linux phổ biến, `/Assets/app.js` **khác** `/assets/app.js`. Trong khi đó `location ~* \.js$` dùng regex **không phân biệt chữ hoa/thường**, nên có thể khớp cả `.js` và `.JS`. Với `location ~ \.js$`, regex mặc định phân biệt chữ hoa/thường.

Không nên trông cậy việc hệ điều hành hoặc filesystem bỏ qua hoa/thường khi triển khai Linux production. Để bảo đảm đường dẫn đáng tin cậy, dùng URL thống nhất kiểu chữ và kiểm thử ngay trên nền tảng chạy Nginx thật.

## 7. Phân biệt location matching với root, alias và proxy_pass

Chọn được một location **mới là bước đầu**. Các directive bên trong location đó quyết định tài nguyên được trả từ đâu.

### 7.1. `^~` không tự tạo đường dẫn file

```nginx
server {
    listen 8080;
    server_name static.example.test;

    location ^~ /assets/ {
        root /srv/www;
        try_files $uri =404;
    }
}
```

Request `/assets/app.css` được tìm ở:

```text
/srv/www/assets/app.css
```

Vì `root` nối URI với thư mục gốc. Nếu muốn lưu asset tại `/srv/static-files/app.css`, dùng `alias` có mapping phù hợp:

```nginx
location ^~ /assets/ {
    alias /srv/static-files/;
}
```

Khi đó `/assets/app.css` được ánh xạ tới `/srv/static-files/app.css`. Chú ý dấu `/` cuối ở location prefix và đường dẫn alias để tránh nối path sai. Trong cả hai trường hợp, **`^~` chỉ quyết định cách chọn location**, không thay thế cơ chế `root`/`alias` và không tự cấp quyền filesystem.

### 7.2. `^~` không quyết định URI gửi upstream

Ví dụ một API:

```nginx
location ^~ /api/ {
    proxy_pass http://127.0.0.1:9000;
}
```

Với request `/api/users` và không có rewrite, backend thường nhận URI `/api/users` vì `proxy_pass` ở đây **không có phần URI**.

Ngược lại:

```nginx
location ^~ /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
```

Lúc này `proxy_pass` có phần URI `/`, Nginx thay prefix location tương ứng bằng phần URI được khai báo; backend thường nhận `/users`. Dấu `/` sau địa chỉ upstream là khác biệt quan trọng.

Hai cấu hình có **cùng thuật toán location matching**; phần URI gửi backend phụ thuộc cú pháp `proxy_pass` và các thao tác rewrite liên quan, **không** phụ thuộc việc có `^~` hay không.

### 7.3. Ví dụ triển khai static và API

Giả sử Nginx phục vụ frontend tĩnh và proxy request `/api/` đến một nhóm backend. Ví dụ nằm trong context `http`; các đường dẫn và upstream đều là giá trị lab, cần chuẩn bị trước khi chạy:

```nginx
upstream app_pool {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
    keepalive 16;
}

server {
    listen 8080;
    server_name nginx-lab.example;

    root /srv/nginx-lab/public;

    # Các asset này do quá trình build đáng tin cậy tạo ra.
    location ^~ /assets/ {
        try_files $uri =404;
        add_header Cache-Control "public, max-age=3600";
    }

    # API được định tuyến tới backend; giữ nguyên /api/ trong URI upstream.
    location ^~ /api/ {
        proxy_pass http://app_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Ví dụ một handler regex cho các file đuôi PHP nằm ngoài hai vùng ^~.
    location ~ \.php$ {
        return 403;
    }

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Cách định tuyến:

| URI | Location dự kiến | Hành động |
| --- | --- | --- |
| `/assets/app.css` | `^~ /assets/` | Đọc file tĩnh theo `root` |
| `/api/users` | `^~ /api/` | Proxy tới `app_pool` |
| `/api/report.php` | `^~ /api/` | Proxy tới backend API; regex PHP không xét |
| `/index.html` | `/` | Đọc file tĩnh |
| `/other/report.php` | `~ \.php$` | Trả 403 |

Phân tích bảo mật rất quan trọng: trong ví dụ, `/assets/report.php` cũng thuộc `^~ /assets/`, nên regex `~ \.php$` **không có cơ hội chặn**. Điều này chỉ chấp nhận được nếu cây `/assets/` thực sự chỉ gồm file build công khai đã được kiểm soát. Nếu thư mục có mã nguồn, cấu hình, file tải lên từ người dùng hoặc dữ liệu riêng tư, `^~` có thể làm lộ nội dung file qua static serving. Đặt dữ liệu không được công khai **ngoài document root** và áp dụng quy tắc kiểm soát ngay trong đường xử lý có hiệu lực.

Tương tự, header bảo mật hoặc caching được khai báo ở `server` có thể cần khai báo lại ở location nếu location có một `add_header` riêng, do quy tắc kế thừa đặc thù của `add_header`. Việc chọn location đúng và việc header trả về đúng là **hai phép kiểm tra khác nhau**.

## 8. Tác động đến kiểm soát truy cập, upload, WebSocket, gRPC và cache

### 8.1. `^~` có thể vô hiệu hóa một quy tắc regex bạn tưởng đang bảo vệ toàn site

Xét:

```nginx
server {
    listen 8080;
    root /srv/www/public;

    # Ý định cấm đọc các tệp có tên bắt đầu bằng dấu chấm.
    location ~ /\. {
        return 403;
    }

    location ^~ /uploads/ {
        try_files $uri =404;
    }
}
```

Với `/uploads/.env`, `^~ /uploads/` là prefix dài nhất và **bỏ qua regex `~ /\.`**. Nếu tệp này thật sự nằm dưới document root và worker đọc được, nó có nguy cơ được trả về client. Cấu hình trên **không bảo vệ đầy đủ** thư mục uploads.

Hướng thiết kế an toàn: đặt file tải lên trong kho lưu trữ phù hợp, tách dữ liệu công khai và riêng tư, chặn file nhạy cảm **ngay trong location thực tế phục vụ nội dung**, và kiểm thử request tới các đường dẫn có dấu chấm, phần mở rộng đáng ngờ, đường dẫn được mã hóa và nested paths. Tránh phụ thuộc một regex bảo vệ chung khi có các `^~` có thể che nó.

### 8.2. Regex bảo mật có thể thắng prefix thường

Nếu bạn dùng prefix thường:

```nginx
location /uploads/ {
    root /srv/www;
}

location ~ \.php$ {
    return 403;
}
```

Request `/uploads/shell.php` có prefix `/uploads/`, nhưng regex `\.php$` có thể thắng. Đổi prefix sang `^~ /uploads/` sẽ thay đổi hành vi này. Trong quyết định thiết kế, cần đánh giá **mục đích của regex** trước khi đổi modifier: regex có thể là handler ứng dụng hoặc là rule bảo vệ tệp.

### 8.3. Vùng ACME challenge và regex cấm dotfile

Một số site sử dụng đường dẫn `/.well-known/acme-challenge/` để chứng minh quyền sở hữu tên miền với ACME. Ví dụ:

```nginx
location ^~ /.well-known/acme-challenge/ {
    root /srv/acme-webroot;
    try_files $uri =404;
}

location ~ /\. {
    return 403;
}
```

Ở đây, `^~` cho phép request đến **nhánh ACME cụ thể** được phục vụ mà không bị regex cấm dotfile bắt mất. Với cấu hình `root` trên, `/.well-known/acme-challenge/TOKEN` sẽ tìm `/srv/acme-webroot/.well-known/acme-challenge/TOKEN`. Thư mục này chỉ nên chứa token challenge được phép công khai; mọi đường dẫn ngoài phạm vi cần tiếp tục chịu chính sách bảo vệ tương ứng.

### 8.4. API, WebSocket, gRPC và rate limiting

Đối với một API gateway:

```nginx
location ^~ /api/ {
    proxy_pass http://127.0.0.1:9000;
}

location ^~ /ws/ {
    proxy_pass http://127.0.0.1:9001;
    # Cần thêm cấu hình Upgrade và Connection phù hợp cho WebSocket HTTP/1.1.
}

location ^~ /grpc/ {
    # Chỉ là minh họa vị trí đặt quy tắc; cấu hình grpc_pass
    # cần backend gRPC và URI dịch vụ phù hợp.
    grpc_pass grpc://127.0.0.1:50051;
}
```

Tại các location này, `^~` có thể giúp bảo đảm các request thuộc prefix dài nhất đi theo handler đã định thay vì bị regex tổng quát bắt trước. Nhưng từng giao thức vẫn cần cấu hình tương ứng:

- WebSocket truyền thống cần xử lý upgrade headers, HTTP version và timeout đúng.
- gRPC thường dùng HTTP/2 và `grpc_pass`; route path gRPC thường là `/package.Service/Method`. Nếu prefix `/grpc/` không phù hợp với URI client gửi, location sẽ không được chọn.
- `limit_req`, `limit_conn`, authentication, ACL, cache hay logging phải được áp dụng ở **location thực tế được chọn** hoặc kế thừa đúng theo directive cụ thể.
- Nếu prefix con dài hơn hoặc internal redirect dẫn request sang location khác, chính sách cuối cùng có thể khác kỳ vọng.

Không nên đổi hàng loạt các prefix thành `^~` với lý do “tối ưu tốc độ” mà chưa biết các regex đang thực hiện nhiệm vụ gì. Tác động rõ ràng nhất của `^~` là **thay đổi tuyến xử lý**, ảnh hưởng đến độ đúng và an toàn.

## 9. Internal redirect: location có thể được chọn lại

Sau khi Nginx chọn location ban đầu, các cơ chế như `rewrite ... last`, `try_files` với fallback URI hoặc `error_page` có thể gây **internal redirect**, khiến Nginx thực hiện lại bước chọn location với URI mới.

Ví dụ:

```nginx
server {
    listen 8080;
    root /srv/site/public;

    location ^~ /app/ {
        try_files $uri /index.html;
    }

    location = /index.html {
        add_header X-Final-Location "index-exact" always;
    }
}
```

Giả sử `/srv/site/public/app/missing-page` không tồn tại, còn `/srv/site/public/index.html` tồn tại:

1. Client gửi `/app/missing-page`, prefix dài nhất là `^~ /app/`.
2. `try_files` thử file theo `$uri` và không tìm thấy.
3. Fallback `/index.html` kích hoạt internal redirect đến URI mới.
4. Nginx **chọn location lại**, lúc này exact `= /index.html` được dùng.

Vì vậy, phát biểu “`^~` đảm bảo request nằm trong một location từ đầu đến cuối” là **sai**. Nó chỉ quyết định việc bỏ qua vòng regex **ở lần lựa chọn location mà prefix `^~` thắng**. Cần kiểm tra các bước rewrite và internal redirect để hiểu handler cuối, header, access policy và cache.

Tương tự:

```nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location ^~ /new/ {
    return 200 "new location\n";
}
```

Với `rewrite ... last`, URI có thể được viết lại rồi Nginx thực hiện tìm location lại. Ngược lại, `rewrite ... break` có ngữ nghĩa khác: dừng xử lý rewrite ở ngữ cảnh hiện tại và thường tiếp tục xử lý trong location đó, thay vì buộc tìm location mới. Cần dùng đúng cờ theo mục tiêu định tuyến.

## 10. Cách quan sát location thực sự được chọn

### 10.1. Dùng response header riêng trong môi trường lab

Cách đơn giản nhất là như bài lab ở phần 5: trong từng location, đặt một giá trị `X-Selected-Location` khác nhau và dùng `curl -i`. Đây là phép kiểm tra trực quan từ **response cuối**, hữu ích khi không cần backend.

Nhưng nếu response bị internal redirect đến location khác, header trong location ban đầu có thể **không còn xuất hiện**. Điều này là dữ kiện có ích để tìm nguyên nhân chuyển tuyến.

### 10.2. Dùng log phân biệt URI gốc và URI cuối

Ví dụ trong context `http`:

```nginx
log_format loc_trace
    'host="$host" request_uri="$request_uri" current_uri="$uri" '
    'status=$status upstream="$upstream_addr" rt=$request_time';

access_log /var/log/nginx/location-trace.log loc_trace;
```

`$request_uri` thường giữ nguyên URI client gửi; `$uri` thể hiện URI đang được xử lý sau các bước chuẩn hóa/rewrite/internal redirect. Nếu hai giá trị khác nhau trong log, hãy điều tra quá trình xử lý URI thay vì chỉ kiểm tra bảng prefix ban đầu.

Nginx không có một biến access-log phổ dụng sẵn có mang tên **“location cuối cùng được chọn”** để tự động in một cách tổng quát. Khi cần quan sát, có thể:

- Đặt header thử nghiệm hoặc biến marker khác nhau tại các location trong lab.
- Đối chiếu `$request_uri`, `$uri`, `$status` và `$upstream_addr`.
- Kiểm tra error log hoặc debug log khi bản build và cấu hình hỗ trợ; hạn chế bật debug log trên production nếu không cần.
- Đọc `nginx -T` để xác định chuỗi cấu hình đã nạp, kể cả `include`.

### 10.3. Bài kiểm thử phải gồm cả trường hợp âm tính

Nếu chỉ thử `/assets/a.js`, bạn có thể bỏ sót lỗi `/assets/private/a.js` do prefix con dài hơn. Bộ smoke test cần có:

| Nhóm kiểm thử | URI mẫu | Câu hỏi cần trả lời |
| --- | --- | --- |
| Exact so với `^~` | `/assets/ping` | Exact có thắng không? |
| `^~` so với regex | `/assets/app.js` | Regex có bị bỏ qua không? |
| Prefix con dài hơn `^~` cha | `/assets/private/app.js` | Regex có được xét lại không? |
| Prefix con dài hơn, regex không khớp | `/assets/private/readme.txt` | Prefix thường dài nhất có thắng không? |
| Prefix thường so với regex | `/public/app.css` | Regex có thắng không? |
| Query string | `/assets/app.js?v=2` | Query có làm đổi location không? |
| Thiếu dấu slash | `/api` so với `/api/` | Có redirect/route khác không? |
| URI có dạng đặc biệt | `/assets//app.js` | Chuẩn hóa URI ảnh hưởng gì? |
| Nội dung nhạy cảm | `/assets/.env`, `/uploads/test.php` | Chính sách bảo vệ có bị `^~` che không? |
| Internal redirect | `/app/unknown` → `/index.html` | Location cuối là gì? |

## 11. Các lỗi cấu hình thường gặp và hướng xử lý

| Hiện tượng | Cách giải thích có thể xảy ra | Hướng chẩn đoán |
| --- | --- | --- |
| `location /assets/` có khai báo nhưng `/assets/app.js` vào regex .js | Prefix thường chưa ngăn regex | Dùng `^~` nếu cần bỏ qua regex và đã kiểm tra chính sách an toàn |
| Có `^~ /api/` nhưng `/api/v2/a.json` lại vào regex .json | `/api/v2/` là prefix thường **dài hơn**, nên regex vẫn được xét | Xem tất cả prefix khớp; cấu hình nhánh dài hơn theo mục đích |
| Request `/api` không vào `/api/` | Không cùng chuỗi prefix; với proxy prefix kết thúc slash có thể có redirect tự động | Đặt exact `= /api` hoặc thử/kiểm tra 301 và handler thực |
| `/assets-old/a.js` bất ngờ vào location `/assets` | Prefix không có slash cuối khớp cả tên gần giống | Đổi prefix thành `/assets/` nếu cần ranh giới namespace |
| Chặn dotfile bằng regex nhưng `/uploads/.env` vẫn được trả | `^~ /uploads/` thắng và che regex bảo vệ | Xây chính sách ngay trong vùng upload, tách dữ liệu khỏi document root |
| Vẫn thấy regex được xử lý dù đã đặt `^~` | Prefix dài hơn, server khác hoặc internal redirect | Đọc `nginx -T`, xác minh Host/port, marker của location cuối và URI rewrite |
| Thêm `^~` thì endpoint PHP/API ngừng chạy | Regex handler trước đó bị bỏ qua | Xác định mục tiêu location, cân nhắc route sang backend bằng prefix và giữ quy tắc deny |
| Request có `?download=1` vẫn vào cùng location | Query string không được dùng để chọn location | Dùng logic ứng dụng hoặc directive phù hợp nếu cần phân nhánh theo query |
| URL khớp location nhưng trả 404 | Sai `root`/`alias`, thiếu file, URI upstream sai, hoặc try_files fallback | Xem path mapping, `proxy_pass`, error log và internal redirect |
| URL khớp location nhưng trả 502/504 | Backend proxy lỗi, timeout hoặc mạng | Kiểm tra upstream và error log; không mặc định lỗi do `^~` |
| Header bảo mật biến mất tại location mới | `add_header` ở location có quy tắc kế thừa đặc thù | Kiểm tra toàn bộ header response và các cấp cấu hình |
| `nginx -t` báo duplicate location | Khai báo trùng/conflict trong cùng server theo cách không được hỗ trợ | Đọc file include, hợp nhất hoặc tách location đúng mục đích |

Trong một hệ thống có nhiều reverse proxy phía trước, backend có thể quan sát URI đã được rewrite hoặc thay prefix `proxy_pass`, không hẳn là path mà client gửi. Tìm lỗi cần tách **chọn location** và **biến đổi URI** thành hai bước khác nhau.

## 12. Câu hỏi tự kiểm tra và đáp án

**Câu 1.** Có `location /api/` và `location ~ \.json$`. Client gọi `/api/users.json`. Nếu không có exact hay prefix khác, location nào được chọn?

**Đáp án:** Regex `~ \.json$`. `/api/` là prefix thường, nên regex vẫn được xét và có thể thắng.

**Câu 2.** Thay `location /api/` thành `location ^~ /api/`. Client vẫn gọi `/api/users.json`. Kết quả?

**Đáp án:** Nếu `^~ /api/` là prefix dài nhất, Nginx bỏ qua regex và chọn `^~ /api/`.

**Câu 3.** Có `location ^~ /api/`, `location /api/v2/` và `location ~ \.json$`. Request `/api/v2/users.json` chọn đâu?

**Đáp án:** Regex. Prefix `/api/v2/` dài hơn `^~ /api/`, nhưng là prefix thường, nên Nginx vẫn kiểm tra regex và chọn regex phù hợp.

**Câu 4.** Có `location = /assets/app.js` và `location ^~ /assets/`. Request `/assets/app.js` chọn đâu?

**Đáp án:** Exact `= /assets/app.js` luôn thắng vì khớp toàn URI.

**Câu 5.** `location ^~ /static/` có khớp `/static` hoặc `/static-old/a.css` không?

**Đáp án:** Không. Cả hai chuỗi đều không bắt đầu bằng chính prefix `/static/`. Nếu cần xử lý `/static`, thêm exact phù hợp.

**Câu 6.** `location ^~ /uploads/` và `location ~ /\.` có ngăn client tải `/uploads/.env` không?

**Đáp án:** Không bảo đảm. `^~ /uploads/` có thể thắng, bỏ qua regex cấm dotfile và phục vụ file nếu handler có thể đọc file. Cần kiểm soát dữ liệu và quyền truy cập tại đúng handler.

**Câu 7.** Request `/app/missing` bắt đầu xử lý trong `location ^~ /app/`, nhưng `try_files` fallback đến `/index.html`. Có chắc header của location `/app/` xuất hiện ở response cuối không?

**Đáp án:** Không. Fallback có thể tạo internal redirect và Nginx chọn một location khác cho `/index.html`. Cần xem handler cuối và quy tắc header tương ứng.

**Câu 8.** Tại sao `proxy_pass http://backend;` và `proxy_pass http://backend/;` có thể tạo URI upstream khác dù location đều là `^~ /api/`?

**Đáp án:** Phần URI của `proxy_pass` quyết định Nginx thay thế tiền tố location hay giữ URI gốc trong các trường hợp thông thường. `^~` chỉ tác động chọn location, không quyết định quy tắc thay URI upstream.

**Câu 9.** Hai location `location /a/` và `location ^~ /a/b/` cùng khớp `/a/b/c.js`, có thêm regex .js. Location nào thắng?

**Đáp án:** `^~ /a/b/` là prefix dài nhất nên regex bị bỏ qua.

**Câu 10.** Hai location `location ^~ /a/` và `location /a/b/` cùng khớp `/a/b/c.js`, có thêm regex .js. Location nào thắng?

**Đáp án:** `/a/b/` dài hơn nhưng là prefix thường, vì thế Nginx xét regex; regex .js thắng nếu khớp.

## 13. Cách áp dụng khi thiết kế Nginx thật

Trước khi thêm `^~`, tự trả lời bốn câu hỏi theo đúng thứ tự:

1. **URI nào sẽ khớp prefix?** Xem cả dấu `/` cuối, query, normalization và nhánh sâu hơn.
2. **Có prefix nào dài hơn không?** Chỉ prefix dài nhất mới quyết định có bỏ qua regex hay không.
3. **Những regex đang làm gì?** Regex có thể dùng xử lý extension, rewrite, chặn file nhạy cảm hoặc chuyển request đến backend; bỏ qua chúng có thể thay đổi tuyến xử lý và chính sách bảo mật.
4. **Sau khi chọn location, request đi đâu?** Kiểm tra `root`/`alias`, `proxy_pass`, `try_files`, rewrite/internal redirect, header, cache và quyền truy cập.

Dùng `location /path/` khi muốn khớp namespace nhưng vẫn cho các regex phù hợp được chọn. Dùng `location ^~ /path/` khi có chủ đích giữ toàn bộ các URI thuộc **prefix dài nhất ấy** trong cùng handler, sau khi đã kiểm tra tác động đến các regex và dữ liệu có thể được phục vụ. Với exact endpoint rõ ràng như health check, `location = /health` thường dễ dự đoán nhất.

Một cấu hình location đáng tin cậy cần được xác minh bằng **bảng URI → location mong đợi**, các request thử thực tế và log sau khi reload. Quy tắc “**prefix dài nhất, rồi mới xét `^~`**” là điểm mấu chốt để tránh nhầm lẫn trong Nginx reverse proxy, static serving và routing nhiều backend.

## Tài liệu tra cứu

- [Nginx — ngx_http_core_module: location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- [Nginx — Beginner’s guide: Serving static content và proxying](https://nginx.org/en/docs/beginners_guide.html)
- [Nginx — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [Nginx — ngx_http_rewrite_module: rewrite](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#rewrite)
