# Kiểm thử dấu gạch chéo, query string và ký tự mã hóa trong URI

## 1. Vì sao phải kiểm thử URI ở nhiều dạng?

Nginx định tuyến request dựa trên URI đã được phân tích và chuẩn hóa. Một client có thể gửi cùng một tài nguyên bằng nhiều cách viết khác nhau: có hoặc không có dấu gạch chéo cuối, nhiều dấu gạch chéo liên tiếp, query parameter theo thứ tự khác nhau, ký tự percent-encoded hoặc đoạn đường dẫn chứa dấu chấm. Những dạng này có thể đi qua các location khác nhau, được rewrite khác nhau hoặc tới backend dưới dạng khác với dạng Nginx đã dùng để match.

Một cấu hình hoạt động với request đơn giản như `/api/users` chưa chắc xử lý đúng các trường hợp:
- `/api/users/` có dấu gạch chéo cuối.
- `/api//users` có hai dấu gạch chéo liên tiếp.
- `/api/users?id=10&sort=desc` có query string.
- `/api/a%2Fb` có dấu gạch chéo được mã hóa.
- `/api/%2e%2e/admin` có đoạn dot segment được mã hóa.
- `/api/caf%C3%A9` có ký tự UTF-8 được mã hóa.
- `/api/search?q=a+b` có dấu cộng trong query.
- `/api/search?q=a%2Bb` có dấu cộng được mã hóa thành dữ liệu.

Khác biệt giữa URI gốc, URI đã chuẩn hóa và URI được gửi tới upstream có thể tạo ra lỗi chức năng hoặc lỗ hổng kiểm soát truy cập. Ví dụ, Nginx có thể match ACL trên một URI đã giải mã, trong khi backend giải mã thêm lần nữa hoặc diễn giải dấu phân cách theo quy tắc khác.

Bài học thuộc chương **Kiểm thử** của module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

**Mục tiêu học tập:**

- Phân biệt request target, path, query string và fragment.
- Hiểu cách Nginx chuẩn hóa URI trước khi chọn location.
- Kiểm thử slash, trailing slash, dot segment và percent-encoding.
- Phân biệt `$request_uri`, `$uri`, `$args` và `$request`.
- Hiểu tác động của rewrite, internal redirect và `proxy_pass`.
- Dùng curl để gửi request giữ nguyên dạng path cần kiểm tra.
- Xây dựng test matrix và regression test cho URI.
- Phát hiện sự khác biệt canonicalization giữa Nginx, proxy trung gian và backend.

## 2. Cấu tạo URI trong một HTTP request

### 2.1. Path, query string và fragment

Một URL có dạng tổng quát:

~~~text
https://app.example.test/api/items/42?view=full&lang=vi#details
\____/   \________________/ \________/ \______________/ \______/
 scheme         authority       path       query string  fragment
~~~

Các phần có ý nghĩa khác nhau:

| Thành phần | Ví dụ | Có được gửi trong HTTP request target? |
|---|---|---|
| Scheme | https | Không; dùng để thiết lập kết nối và TLS |
| Authority | app.example.test:443 | Không nằm trong origin-form phổ biến; host được gửi qua Host header |
| Path | /api/items/42 | Có |
| Query string | view=full&lang=vi | Có, sau dấu hỏi |
| Fragment | details | Không; fragment được client xử lý, không gửi tới server |

Với request thông thường tới origin server, HTTP/1.1 dùng origin-form:

~~~http
GET /api/items/42?view=full&lang=vi HTTP/1.1
Host: app.example.test
~~~

Nginx nhận request target có path và query string. Fragment như `#details` không đến Nginx. Vì vậy không thể viết location để match fragment; nếu client mở URL có fragment, server chỉ thấy path và query.

### 2.2. Query string không tham gia location matching

Nginx chọn location dựa trên URI path đã chuẩn hóa. Query string không được dùng để chọn location.

Ví dụ hai request:

~~~text
/api/items?id=10
/api/items?id=20
~~~

đều được xử lý bởi cùng location path, chẳng hạn:

~~~nginx
location = /api/items {
    proxy_pass http://app_backend;
}
~~~

Ứng dụng phía sau đọc query parameter để quyết định dữ liệu trả về. Không tạo location riêng cho từng giá trị query bằng cách giả định Nginx tự match query trong location.

Nếu cần policy dựa trên query, dùng cơ chế có chủ đích như map/biến hoặc xử lý ở application layer; kiểm tra kỹ encoding, duplicate parameter và thứ tự tham số. Query string không phải danh tính an toàn: client có thể tự thay đổi nó.

### 2.3. Các biến URI quan trọng của Nginx

| Biến | Ý nghĩa |
|---|---|
| `$request` | Dòng request gốc, ví dụ `GET /api/a?x=1 HTTP/1.1` |
| `$request_uri` | Request URI gốc được nhận, bao gồm query string; không đổi qua internal redirect |
| `$uri` | URI path hiện tại đã chuẩn hóa, không gồm query string; có thể thay đổi qua rewrite/internal redirect |
| `$args` | Query string hiện tại, không gồm dấu hỏi; có thể thay đổi bởi rewrite |
| `$query_string` | Bí danh của `$args` |
| `$is_args` | Chuỗi dấu hỏi nếu có args, nếu không là chuỗi rỗng |
| `$arg_name` | Giá trị của request argument có tên tương ứng |

Ví dụ request:

~~~text
/api/a%2Fb?tag=blue&tag=green
~~~

Trong log hoặc echo backend, có thể thấy:
- `$request_uri` giữ dạng URI ban đầu mà client gửi, gồm query.
- `$uri` phản ánh path đã chuẩn hóa để Nginx định tuyến.
- `$args` phản ánh query hiện tại.
- `$request` cho biết request line ban đầu.

Nếu rewrite đổi URI hoặc query string, `$uri` và `$args` có thể thay đổi trong khi `$request_uri` vẫn giữ giá trị gốc. Đây là công cụ quan trọng để xác định request đã thay đổi ở giai đoạn nào.

Không nhầm `$request_uri` với URL đầy đủ có scheme và hostname. Biến này không chứa scheme/authority.

## 3. Nginx chuẩn hóa URI như thế nào?

### 3.1. Chuẩn hóa trước khi chọn location

Nginx thực hiện chuẩn hóa URI path trước khi tìm location. Quá trình này bao gồm:
- Giải mã các ký tự được mã hóa dạng `%XX`.
- Xử lý các thành phần `.` và `..` trong path.
- Có thể gộp nhiều dấu slash liên tiếp tùy `merge_slashes`.
- Loại query string khỏi phần path dùng để match location.

Ví dụ các path có thể được chuẩn hóa tương tự:

| Request path | Dạng path chuẩn hóa thường thấy |
|---|---|
| /a/./b | /a/b |
| /a/x/../b | /a/b |
| /a//b với merge_slashes on | /a/b |
| /a%2Fb | /a/b sau khi percent-decode |
| /a/%2e%2e/b | /b sau giải mã và xử lý dot segment |

Đây là lý do hai chuỗi path khác nhau có thể đi vào cùng một location. Đừng đánh giá location matching chỉ bằng chuỗi URL nhìn thấy trong thanh địa chỉ.

### 3.2. merge_slashes

Directive `merge_slashes` điều khiển việc gộp các dấu gạch chéo liên tiếp trong URI:

~~~nginx
http {
    merge_slashes on;

    server {
        listen 8080;
        server_name test.example.test;

        location /api/ {
            return 200 "api-prefix\n";
        }

        location / {
            return 200 "root\n";
        }
    }
}
~~~

Mặc định là `on`. Với `merge_slashes on`, path `/api//users` được gộp thành `/api/users` trước khi location matching.

Nếu đặt:

~~~nginx
merge_slashes off;
~~~

các dấu slash liên tiếp được giữ như những phần khác nhau của URI khi tìm location. Điều này có thể làm request đi vào location khác, vì vậy chỉ tắt khi ứng dụng có yêu cầu cụ thể và toàn bộ proxy/backend đã được kiểm thử cùng cách diễn giải.

Không dùng `merge_slashes off` như một cách sửa nhanh cho ứng dụng xử lý path sai. Hãy xác định lớp nào cần giữ slash kép và đảm bảo ACL, cache key, router backend cùng thống nhất.

### 3.3. Dot segment và path traversal

Các đoạn `.` và `..` biểu thị thư mục hiện tại và thư mục cha theo quy tắc URI path normalization. Chúng có thể xuất hiện trực tiếp hoặc được percent-encode:
- `/public/../admin`
- `/public/%2e%2e/admin`
- `/public/.%2e/admin`
- `/public/%2E./admin`

Nginx chuẩn hóa URI trước location matching, nên một location bảo vệ `/admin/` có thể được áp dụng sau khi path được chuẩn hóa. Tuy nhiên, backend, framework, application router hoặc một proxy khác có thể chuẩn hóa lại theo quy tắc khác.

Kiểm thử phải xác minh:
1. Location/ACL nào được chọn tại Nginx.
2. URI nào được chuyển tới upstream.
3. Backend cuối cùng diễn giải path ra sao.
4. Không có cách mã hóa thứ hai làm vượt qua kiểm soát truy cập.

Không chỉ kiểm tra status code. Một request bị trả 404 vẫn có thể đã đi tới upstream hoặc chạm một route không mong muốn. Dùng staging và dữ liệu giả khi kiểm thử path traversal.

### 3.4. Percent-encoding và byte UTF-8

Percent-encoding biểu diễn byte bằng dấu phần trăm theo sau hai chữ số hex. Ví dụ:
- Space: `%20`.
- Slash: `%2F`.
- Percent literal: `%25`.
- Question mark: `%3F`.
- Hash: `%23`.
- UTF-8 của `é`: `%C3%A9`.

Nginx xử lý URI như chuỗi byte theo quy tắc parser/normalization của nó. Ứng dụng phía sau có thể chuyển byte thành Unicode theo encoding riêng. Hãy kiểm tra cả dạng encoded và decoded trên đường đi từ client tới backend.

Một số lưu ý:
- `%2F` có thể được giải mã thành slash trước khi location matching.
- `%252F` giải mã một lần thành chuỗi `%2F`; backend có thể giải mã thêm lần nữa.
- `%2e` và `%2E` cùng biểu diễn byte dấu chấm.
- Hex digit không phân biệt hoa thường trong percent-encoding.
- Chuỗi UTF-8 sai hoặc percent escape không hợp lệ có thể bị parser/client từ chối; kiểm tra response thực tế và error log trên đúng phiên bản.

Không tự giả định Nginx và backend đều decode cùng số lần. Mục tiêu là một canonical representation duy nhất từ lớp kiểm soát truy cập tới application router.

### 3.5. Dấu cộng và dấu cách

Dấu cộng có ý nghĩa khác nhau tùy vị trí:
- Trong path, dấu `+` là dấu cộng thông thường; Nginx không tự coi nó là dấu cách.
- Trong query string theo quy ước `application/x-www-form-urlencoded`, nhiều framework diễn giải dấu `+` thành dấu cách.
- `%2B` biểu diễn dấu cộng như dữ liệu.
- `%20` biểu diễn dấu cách được mã hóa.

Ví dụ:

~~~text
/search?q=a+b
/search?q=a%20b
/search?q=a%2Bb
~~~

Ba request này có thể được application framework diễn giải khác nhau. Nginx thường chuyển query string tới upstream; chính ứng dụng hoặc thư viện parse query mới quyết định semantics của dấu cộng. Test bằng đúng framework đang chạy, không suy ra từ log của Nginx.

### 3.6. Ký tự phân cách và các dạng bất thường

Kiểm thử thêm:
- `%3F`: question mark nằm trong path data sau khi decode, có thể bị ứng dụng xử lý khác.
- `%23`: hash được mã hóa, khác fragment `#` do browser không gửi.
- `%5C`: backslash được mã hóa; backend chạy trên nền tảng hoặc framework khác có thể diễn giải như separator.
- `;`: một số framework dùng semicolon làm path parameter hoặc matrix parameter.
- `%00`: byte NUL được mã hóa; nhiều parser/backend từ chối hoặc cắt chuỗi.
- `%`, `%2`, `%GG`: percent escape sai định dạng cần được kiểm tra ở parser/client.

Không yêu cầu mọi ký tự phải được chấp nhận. Điều quan trọng là request hợp lệ được xử lý nhất quán, request không hợp lệ bị từ chối ở lớp phù hợp và không có bypass ACL/cache/router.

## 4. Kiểm thử dấu slash và trailing slash

### 4.1. Slash cuối có thể làm thay đổi routing

Hai URI `/api` và `/api/` là hai path khác nhau. Nếu location là prefix `/api/`, request tới `/api` không tự động giống request tới `/api/`.

Ví dụ:

~~~nginx
server {
    listen 8080;
    server_name test.example.test;

    location = /api {
        return 200 "exact-api\n";
    }

    location /api/ {
        return 200 "api-prefix\n";
    }
}
~~~

Trong cấu hình này:
- `/api` khớp exact location.
- `/api/` khớp prefix location.
- `/api/users` khớp prefix location.
- `/apix` không khớp prefix `/api/`.

Nếu không có exact location `= /api` và location prefix kết thúc bằng slash có proxy_pass/fastcgi_pass hoặc một số directive upstream tương tự, Nginx có thể tự trả redirect 301 cho request không có slash cuối tới URI có slash. Hành vi này cần được kiểm thử vì client có thể theo redirect, thay đổi method trong một số trường hợp hoặc làm phát sinh thêm request.

### 4.2. Chọn một canonical URL cho endpoint

Với endpoint dạng collection, thống nhất một dạng:
- Chỉ dùng `/api/items`; hoặc
- Chỉ dùng `/api/items/`.

Nếu hỗ trợ cả hai, xác định dạng canonical và dùng redirect rõ ràng. Kiểm tra status, Location header, query string được giữ hay không và method/body sau redirect.

Ví dụ redirect giữ query:

~~~nginx
location = /api/items/ {
    return 301 /api/items$is_args$args;
}
~~~

Ví dụ này chuyển slash cuối về dạng không slash và giữ query string hiện tại. Với API dùng POST/PUT, cân nhắc semantics của 301/302 và client behavior; nếu cần giữ method/body, kiểm tra 307/308 và hợp đồng API. Đừng thay status redirect chỉ dựa vào một lần thử trên browser.

### 4.3. Slash kép và slash ở giữa path

Với `merge_slashes on`, `/api//items` thường được chuẩn hóa thành `/api/items` trước khi location match. Tuy nhiên, ứng dụng có thể nhận raw URI khác tùy cấu hình proxy_pass và có thể có logic riêng cho slash kép.

Test tối thiểu:
- `/api/items`.
- `/api/items/`.
- `/api//items`.
- `//api/items`.
- `/api///items`.
- `/api/%2Fitems`.

Ghi lại location được chọn, status, redirect và URI backend nhận. Không chỉ kiểm tra một trang trả 200; cần biết chính xác request có tới đúng handler không.

## 5. Kiểm thử query string

### 5.1. Query string được tách khỏi path

Ví dụ các request sau có cùng path:
- `/search?q=nginx`.
- `/search?q=nginx&sort=recent`.
- `/search?sort=recent&q=nginx`.
- `/search?q=nginx&q=proxy`.

Nginx chọn location theo `/search`. Query parameters được chuyển tới ứng dụng để parse. Thứ tự, duplicate key và giá trị rỗng có thể quan trọng với backend, cache key, signature hoặc business logic.

### 5.2. Các trường hợp query cần có trong test matrix

| Trường hợp | Ví dụ | Điều cần xác minh |
|---|---|---|
| Không có query | /search | Backend nhận args rỗng |
| Một parameter | /search?q=nginx | Giá trị được parse đúng |
| Nhiều parameter | /search?q=nginx&page=2 | Không mất parameter |
| Đổi thứ tự | /search?page=2&q=nginx | Ứng dụng xử lý theo key, nếu hợp đồng cho phép |
| Duplicate key | /search?tag=a&tag=b | Framework giữ list, lấy first/last hay từ chối |
| Giá trị rỗng | /search?q= | Phân biệt thiếu key và key rỗng |
| Không có value | /search?debug | Kiểm tra parser backend |
| Dấu cộng | /search?q=a+b | Framework diễn giải dấu cộng ra sao |
| Plus encoded | /search?q=a%2Bb | Giá trị có dấu cộng literal |
| Dấu cách encoded | /search?q=a%20b | Giá trị có space |
| Query có percent | /search?q=%252F | Số lần decode ở ứng dụng |
| Dấu phân cách | /search?a=1;b=2 | Framework có coi semicolon là separator không |

Không chuẩn hóa hoặc sắp xếp query parameter tùy tiện nếu chữ ký request, cache key hoặc backend phân biệt thứ tự. Một số hệ thống ký request dựa trên canonical query; proxy thay đổi thứ tự hoặc encoding có thể làm chữ ký không hợp lệ.

### 5.3. Rewrite có thể thay đổi query string

Nginx rewrite có thể giữ hoặc thay query tùy replacement:
- Nếu replacement chứa query mới, Nginx mặc định nối query cũ vào phía sau query mới.
- Nếu replacement không chỉ định query mới, Nginx giữ query hiện tại.
- Nếu replacement kết thúc bằng dấu hỏi, Nginx bỏ query string cũ.
- Dùng biến `$args` khi cần ghép lại query có chủ đích.

Ví dụ:

~~~nginx
location /old-search {
    rewrite ^ /search last;
}
~~~

Request `/old-search?q=nginx` được chuyển nội bộ tới URI `/search?q=nginx` trong trường hợp này.

Ví dụ replacement có query mới:

~~~nginx
location /legacy {
    rewrite ^/legacy$ /search?source=legacy last;
}
~~~

Test bằng cả request có và không có query để xác minh args cuối cùng. Đặc biệt kiểm tra duplicate parameters và giá trị chứa `%26` hoặc `%3D`, vì decode sai có thể làm dữ liệu trở thành dấu phân cách mới.

### 5.4. Fragment không phải query string

URL `/search?q=nginx#results` chỉ gửi `/search?q=nginx` tới Nginx. Fragment không xuất hiện trong `$request_uri` hoặc `$args`. Nếu ứng dụng cần trạng thái sau dấu hash, browser xử lý phần đó ở client-side; server không thể dựa vào fragment để định tuyến.

## 6. Kiểm thử percent-encoding và canonicalization

### 6.1. Encoded slash

`%2F` biểu diễn byte slash. Nginx giải mã URI trước khi location matching, nên một path như `/api/a%2Fb` có thể được match như path có thêm separator. Nhưng dạng được gửi tới upstream còn phụ thuộc proxy_pass và các bước rewrite.

Kiểm tra ba góc nhìn:
1. Raw request URI từ client.
2. URI chuẩn hóa mà Nginx dùng để match.
3. Path mà application router nhận và parse.

Nếu ACL cho phép `/api/a` nhưng cấm `/api/a/b`, phải test encoded slash và các biến thể hex hoa/thường. Đừng giả định encoded slash luôn là dữ liệu nằm trong một segment.

### 6.2. Double encoding

`%252F` giải mã một lần thành chuỗi `%2F`. Nếu backend giải mã lần thứ hai, nó có thể trở thành slash. Tương tự:
- `%252e%252e` có thể trở thành `%2e%2e` sau một lần decode và `..` sau lần tiếp theo.
- `%2525` có thể trở thành `%25` rồi thành dấu phần trăm.
- Nhiều tầng proxy/application có thể vô tình decode ở mỗi tầng.

Một policy an toàn cần thống nhất canonicalization và số lần decode. Nếu Nginx kiểm tra ACL trên dạng đã chuẩn hóa nhưng backend decode thêm, cùng một request có thể mang nghĩa khác khi tới ứng dụng.

### 6.3. UTF-8 và Unicode normalization

Với path có ký tự ngoài ASCII, kiểm tra:
- Dạng Unicode hiển thị.
- Dạng UTF-8 percent-encoded.
- Các ký tự nhìn giống nhau nhưng có code point khác.
- NFC/NFD nếu ứng dụng hoặc filesystem có normalize.
- Case folding nếu router/framework không phân biệt hoa thường.

Nginx không thay thế Unicode normalization policy của ứng dụng. Nếu file system, object storage hoặc backend router coi hai chuỗi là cùng tài nguyên trong khi ACL/cache coi chúng khác nhau, có thể phát sinh bypass hoặc cache inconsistency.

### 6.4. Malformed encoding

Gửi thử các dạng percent escape sai như `%`, `%2`, `%GG` trong staging. Client có thể từ chối trước khi gửi; nếu request được gửi, Nginx parser có thể trả lỗi 400. Ghi nhận:
- Client có thực sự gửi request hay không.
- Nginx trả status nào.
- Error log có ghi invalid request URI không.
- Backend có nhận request hay không.

Không đưa malformed request vào production load test nếu chưa có kế hoạch bảo vệ. Mục tiêu là xác minh request sai bị từ chối sớm và không tới handler không mong muốn.

## 7. Location matching và internal redirect

### 7.1. Thứ tự chọn location

Nginx location matching dùng URI path đã chuẩn hóa. Quy tắc chính:
1. Exact location `location = /path` được ưu tiên và dừng tìm kiếm khi khớp.
2. Nginx tìm prefix location khớp dài nhất.
3. Nếu prefix dài nhất có `^~`, Nginx bỏ qua bước kiểm tra regex.
4. Nếu không có `^~`, Nginx xét regex location theo thứ tự khai báo; regex đầu tiên khớp được chọn.
5. Nếu không regex nào khớp, dùng prefix location dài nhất.

Query string không tham gia các bước này.

### 7.2. Cấu hình quan sát location được chọn

Trong staging, có thể dựng các response khác nhau để thấy location nào xử lý request:

~~~nginx
server {
    listen 8080;
    server_name uri-test.example.test;

    location = /api {
        default_type text/plain;
        return 200 "location=exact-api\n";
    }

    location ^~ /api/ {
        default_type text/plain;
        return 200 "location=api-prefix\n";
    }

    location ~* \.(css|js)$ {
        default_type text/plain;
        return 200 "location=asset-regex\n";
    }

    location / {
        default_type text/plain;
        return 200 "location=root\n";
    }
}
~~~

Gửi các request `/api`, `/api/`, `/api/users`, `/api/users.js`, `/assets/app.css` và `/apix`. Quan sát response body để xác định location. Sau đó thử slash kép và percent-encoded slash để kiểm tra normalization trước matching.

### 7.3. Rewrite last và break

`rewrite ... last` thay đổi URI rồi thực hiện tìm location lại. `rewrite ... break` dừng xử lý rewrite trong location hiện tại và tiếp tục xử lý tại location đó.

Ví dụ dùng last:

~~~nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /api/$1 last;
}

location /api/ {
    proxy_pass http://app_backend;
}
~~~

Request `/legacy/users?id=7` được chuyển nội bộ tới URI `/api/users?id=7` và Nginx tìm location phù hợp lần nữa.

Ví dụ dùng break:

~~~nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /internal/$1 break;
    proxy_pass http://app_backend;
}
~~~

Request được xử lý tiếp trong location hiện tại. URI đã thay đổi; khi dùng proxy_pass, cần đọc đúng quy tắc URI replacement và kiểm thử upstream path thực tế.

### 7.4. try_files và internal redirect

`try_files` có thể kiểm tra file rồi internal redirect tới URI fallback. Khi internal redirect xảy ra, Nginx có thể tìm location mới dựa trên URI mới. Vì vậy một request ban đầu match location static có thể cuối cùng đi tới front controller hoặc application route.

Test:
- File tồn tại.
- File không tồn tại và fallback sang `/index.php`.
- Query string có sẵn.
- Path có slash cuối.
- Path có percent-encoded character.
- Fallback không tạo vòng lặp internal redirect.
Ghi cả `$request_uri` và `$uri` để thấy URI ban đầu và URI hiện tại sau internal redirect.

## 8. Kiểm thử proxy_pass và URI tới upstream

### 8.1. proxy_pass không có URI component

Ví dụ:

~~~nginx
location /api/ {
    proxy_pass http://app_backend;
}
~~~

Khi `proxy_pass` không có phần URI phía sau upstream name, Nginx chuyển request URI tới upstream theo dạng client gửi khi request được xử lý ban đầu. Nếu URI đã bị thay đổi trong quá trình xử lý, Nginx chuyển URI đã chuẩn hóa hiện tại.

Vì vậy, với request `/api/a%2Fb?x=1`, cần ghi nhận cả `$request_uri` và URI thực tế mà backend nhận. Đừng suy luận chỉ từ `$uri`.

### 8.2. proxy_pass có URI component

Ví dụ:

~~~nginx
location /api/ {
    proxy_pass http://app_backend/;
}
~~~

Phần URI khớp location prefix được thay bằng URI khai báo trong `proxy_pass`. Với cấu hình trên, request:

~~~text
/api/users/42?view=full
~~~

được chuyển thành upstream URI:

~~~text
/users/42?view=full
~~~

Ví dụ dùng prefix khác:

~~~nginx
location /api/ {
    proxy_pass http://app_backend/v1/;
}
~~~

Request `/api/users/42?view=full` được chuyển tới `/v1/users/42?view=full`.

Bảng so sánh:

| Location | proxy_pass | Request | URI dự kiến tới upstream |
|---|---|---|---|
| `/api/` | `http://app_backend` | `/api/users?id=1` | `/api/users?id=1` |
| `/api/` | `http://app_backend/` | `/api/users?id=1` | `/users?id=1` |
| `/api/` | `http://app_backend/v1/` | `/api/users?id=1` | `/v1/users?id=1` |

Đây là khác biệt rất quan trọng khi thêm hoặc bỏ dấu slash sau upstream trong `proxy_pass`. Một thay đổi chỉ một ký tự có thể làm backend nhận route khác.

### 8.3. URI replacement và rewrite

Nếu rewrite thay URI trong location dùng `proxy_pass`, cách chuyển URI phụ thuộc cờ rewrite và việc `proxy_pass` có URI component hay không. Với `rewrite ... break` trong cùng location, URI được thay đổi và xử lý tiếp tại location hiện tại; phần URI được chỉ định trong `proxy_pass` có thể bị bỏ qua và URI đã thay đổi được chuyển tới upstream.

Với regex location hoặc named location, Nginx không thể xác định một prefix cố định để thay thế. Trong các trường hợp đó, `proxy_pass` nên được khai báo không có URI component hoặc dùng cách định tuyến được thiết kế rõ ràng.

Nếu `proxy_pass` chứa biến, quy tắc xử lý URI khác với trường hợp upstream tĩnh. Hãy kiểm tra tài liệu và test đúng cấu hình thực tế thay vì áp dụng máy móc bảng prefix replacement.

### 8.4. Những ca phải kiểm tra ở backend

Tạo một echo endpoint chỉ dùng trong staging để ghi lại:
- Request target mà HTTP server nhận.
- Path sau khi framework parse.
- Query string và danh sách duplicate parameter.
- Host và forwarded headers.
- Route/controller được chọn.

So sánh các request:
- `/api/users`
- `/api/users/`
- `/api//users`
- `/api/a%2Fb`
- `/api/a%252Fb`
- `/api/users?id=1&id=2`
- `/api/users?name=a+b`
- `/api/users?name=a%2Bb`

Không dùng echo endpoint công khai hoặc trả raw header/query có thể chứa token. Gỡ hoặc giới hạn endpoint sau khi hoàn tất lab.

## 9. Dùng curl để gửi URI cần kiểm thử

### 9.1. Giữ nguyên dot segment với --path-as-is

curl có thể chuẩn hóa dot segment trước khi gửi request. Dùng `--path-as-is` để yêu cầu curl giữ path như đã nhập:

~~~bash
curl --http1.1 --path-as-is \
  --resolve app.example.test:443:127.0.0.1 \
  --connect-timeout 2 --max-time 5 \
  -sS -D - \
  'https://app.example.test/api/a/../admin?from=test'
~~~

Không dùng `-L` trong lần đầu nếu muốn quan sát redirect gốc. Sau đó có thể chạy lại với `-L` để kiểm tra chuỗi redirect và URI cuối cùng.

### 9.2. Gửi request target chính xác với --request-target

Để gửi một request target cụ thể trong khi URL vẫn xác định hostname/SNI:

~~~bash
curl --http1.1 \
  --resolve app.example.test:443:127.0.0.1 \
  --request-target '/api/a%2Fb?tag=blue&tag=green' \
  --connect-timeout 2 --max-time 5 \
  -sS -D - \
  'https://app.example.test/'
~~~

Có thể dùng cách này để thử encoded slash, encoded dot segment hoặc malformed percent escape. Chỉ thực hiện trong staging vì một số request bất thường có thể bị từ chối bởi curl, TLS terminator, WAF hoặc Nginx parser trước khi tới application.

Ví dụ test double encoding:

~~~bash
curl --http1.1 \
  --resolve app.example.test:443:127.0.0.1 \
  --request-target '/api/%252e%252e/admin?case=double' \
  -sS -D - \
  'https://app.example.test/'
~~~

### 9.3. Tạo query string có encode

Dùng `--get` cùng `--data-urlencode` để curl tạo query string:

~~~bash
curl --get \
  --data-urlencode 'q=a b' \
  --data-urlencode 'tag=one' \
  --data-urlencode 'tag=two' \
  'https://app.example.test/search'
~~~

Lệnh này hữu ích để kiểm tra space và duplicate key. Nếu cần kiểm tra dấu cộng literal, gửi request target thô như `/search?q=a+b` và so sánh với `/search?q=a%2Bb`.

### 9.4. Kiểm tra redirect và Location header

Xem response đầu tiên:

~~~bash
curl --path-as-is -sS -D - -o /dev/null \
  'https://app.example.test/api/items/'
~~~

Sau đó theo redirect:

~~~bash
curl --path-as-is -L -sS -D - \
  'https://app.example.test/api/items/'
~~~

Kiểm tra:
- Status 301/302/307/308.
- Location header có giữ query không.
- Redirect có tạo vòng lặp không.
- Method/body có được giữ theo semantics mong đợi không.
- Redirect có chuyển sang hostname hoặc scheme khác không.

### 9.5. Đừng để client làm sai lệch kết quả test

Một số client/browser tự chuẩn hóa URL, encode ký tự hoặc loại fragment. Ghi rõ công cụ và tùy chọn dùng trong test case. Nếu cần chứng minh request target chính xác, dùng verbose trace hoặc packet capture trong môi trường được phép; không suy luận từ URL hiển thị trên thanh địa chỉ.

`curl --path-as-is` kiểm soát việc curl xử lý dot segment. `--request-target` cho phép chỉ định request target. Hai tùy chọn phục vụ mục đích khác nhau; chọn đúng tùy dạng URI cần gửi.

## 10. Logging để quan sát URI trước và sau xử lý

### 10.1. Log các biến URI và upstream

Trong staging, có thể dùng format riêng:

~~~nginx
http {
    log_format uri_test
        'time=$time_iso8601 '
        'request="$request" '
        'request_uri="$request_uri" '
        'uri="$uri" '
        'args="$args" '
        'status=$status '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time '
        'upstream_time="$upstream_response_time"';

    server {
        listen 8080;
        server_name uri-test.example.test;

        access_log /var/log/nginx/uri-test.log uri_test;
    }
}
~~~

Các trường giúp trả lời:
- Client gửi request line nào?
- URI gốc có dạng encoded hay decoded?
- URI hiện tại sau rewrite/internal redirect là gì?
- Query string hiện tại có thay đổi không?
- Request có tới upstream không?
- Upstream nào được chọn và trả status gì?
- Request mất bao lâu?

Nếu có nhiều lần thử upstream, các biến upstream có thể chứa nhiều giá trị theo thứ tự. Đọc chúng cùng error log để biết lần thử nào thành công/thất bại.

### 10.2. Log không được làm lộ dữ liệu

Query string có thể chứa token, email, mã reset hoặc thông tin cá nhân. Không bật log raw args trên production nếu chưa đánh giá privacy. Có thể dùng access log riêng ở staging, route template hoặc map giá trị đã redacted.

Không ghi Authorization, Cookie hoặc request body chỉ để debug URI. Đặt retention ngắn cho log test, giới hạn quyền truy cập và xóa theo chính sách sau khi hoàn tất.

### 10.3. Phân biệt access log và error log

Access log ghi request đã được xử lý và các biến tại thời điểm log. Error log giúp nhận biết request URI sai, client gửi dữ liệu không hợp lệ, upstream connect failure hoặc lỗi rewrite/internal redirect.

Nếu request bị từ chối ngay ở parser trước khi tạo HTTP request hợp lệ, access log có thể không có dòng tương ứng. Vì vậy khi test malformed URI, kiểm tra cả error log và kết quả client.



## 11. Ma trận kiểm thử URI

### 11.1. Xác định expected result trước khi chạy

Mỗi test case cần mô tả rõ:
- Request target chính xác.
- Host header và TLS SNI.
- Nginx location dự kiến.
- URI hiện tại tại Nginx.
- URI/path backend dự kiến nhận.
- Status và response marker mong đợi.
- Query parameters sau khi parse.
- Có redirect hay internal redirect không.

Không chỉ lưu kết quả “200/404”. Một test có thể trả 200 nhưng đi vào sai location hoặc gửi sai URI tới upstream.

### 11.2. Ma trận mẫu

| Nhóm | Request target | Điều cần xác minh |
|---|---|---|
| Exact path | `/api` | Exact location hoặc redirect policy |
| Trailing slash | `/api/` | Prefix location và canonical URL |
| Child path | `/api/users/1` | Prefix route và upstream mapping |
| Prefix gần giống | `/apix` | Không match nhầm `/api/` |
| Double slash | `/api//users` | merge_slashes và backend path |
| Triple slash | `/api///users` | Chuẩn hóa nhất quán |
| Dot segment | `/api/a/../admin` | Curl giữ nguyên, Nginx chuẩn hóa |
| Encoded dot | `/api/%2e%2e/admin` | Location/ACL sau decode |
| Encoded slash | `/api/a%2Fb` | Segment boundary ở Nginx và backend |
| Double encoded slash | `/api/a%252Fb` | Không decode thêm ngoài dự kiến |
| Lowercase hex | `/api/a%2fb` | Kết quả giống uppercase hex |
| Query only | `/api/users?id=1` | Location giống request không query |
| Query order | `/search?a=1&b=2` và `/search?b=2&a=1` | Signature/cache/application semantics |
| Duplicate args | `/search?tag=a&tag=b` | Framework xử lý duplicate |
| Plus | `/search?q=a+b` | Space hay dấu cộng theo parser |
| Plus encoded | `/search?q=a%2Bb` | Dấu cộng literal |
| UTF-8 | `/files/caf%C3%A9.txt` | Backend decode đúng |
| Encoded question mark | `/api/a%3Fb` | Không tách nhầm query |
| Encoded hash | `/api/a%23b` | Không nhầm với fragment |
| Malformed escape | `/api/%GG` | Client/parser từ chối đúng lớp |
| Rewrite | `/legacy/users?id=1` | URI mới, location mới và args |
| Proxy URI | `/api/users?id=1` | Upstream path theo proxy_pass |
| Internal redirect | `/assets/missing.js` | try_files fallback và loop |

Thêm các test đặc thù ứng dụng: dấu chấm trong tên file, semicolon path parameter, ký tự Unicode tương đương về mặt hiển thị, case sensitivity, encoded NUL và path dài sát giới hạn cấu hình.

### 11.3. Test từng lớp, không chỉ end-to-end

Chia test thành:
1. **Client serialization:** client có gửi đúng request target không?
2. **Nginx parsing/matching:** URI nào được match và location nào chạy?
3. **Proxy forwarding:** upstream nhận request target/path/query nào?
4. **Application parsing:** framework tạo route và argument nào?
5. **Business behavior:** kết quả có đúng với hợp đồng ứng dụng không?

Nếu test end-to-end fail, dùng log hoặc echo backend để khoanh vùng lớp đầu tiên có kết quả khác expected.

## 12. Tự động hóa regression test

### 12.1. Test status và response marker

Với route staging có response marker xác định, có thể dùng Bash để kiểm tra status:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

BASE_URL="https://app.example.test"
RESOLVE="app.example.test:443:127.0.0.1"

expect_status() {
    expected="$1"
    target="$2"

    actual="$(curl --http1.1 --path-as-is \
        --resolve "$RESOLVE" \
        --connect-timeout 2 --max-time 5 \
        -sS -o /dev/null -w '%{http_code}' \
        "$BASE_URL$target")"

    if [ "$actual" != "$expected" ]; then
        printf 'FAIL target=%s expected=%s actual=%s\n' \
            "$target" "$expected" "$actual"
        return 1
    fi

    printf 'PASS target=%s status=%s\n' "$target" "$actual"
}

expect_status 200 '/health/nginx'
expect_status 200 '/api/users'
expect_status 200 '/api/users/'
~~~

Các status trong ví dụ chỉ là hợp đồng của staging. Thay bằng status đã định nghĩa cho ứng dụng. Với redirect, kiểm tra status và Location header riêng; không tự động follow redirect trong test đầu tiên.

### 12.2. Kiểm tra raw request target

Để test encoded slash và duplicate query chính xác hơn, có thể dùng hàm riêng:

~~~bash
expect_target_status() {
    expected="$1"
    target="$2"

    actual="$(curl --http1.1 \
        --resolve "$RESOLVE" \
        --request-target "$target" \
        --connect-timeout 2 --max-time 5 \
        -sS -o /dev/null -w '%{http_code}' \
        "$BASE_URL/")"

    if [ "$actual" != "$expected" ]; then
        printf 'FAIL target=%s expected=%s actual=%s\n' \
            "$target" "$expected" "$actual"
        return 1
    fi

    printf 'PASS target=%s status=%s\n' "$target" "$actual"
}

expect_target_status 200 '/api/a%2Fb?tag=one&tag=two'
expect_target_status 200 '/search?q=a+b'
expect_target_status 200 '/search?q=a%2Bb'
~~~

Không mặc định các request encoded phải trả 200. Đặt expected status theo policy: có route hợp lệ thì assert status/response phù hợp; request bị cấm hoặc sai định dạng thì assert bị từ chối ở lớp đã định.

### 12.3. Kiểm tra response body và upstream path

Status code không đủ để chứng minh location đúng. Có thể:
- Dùng endpoint echo ở staging trả route marker.
- Đọc access log chứa `$request_uri`, `$uri`, `$args`, `$upstream_addr` và `$upstream_status`.
- Đọc log backend để xác nhận path/query đã nhận.
- So sánh body marker hoặc JSON field với expected route.

Không để test chỉ pass khi status là 200 nếu một route fallback có thể trả trang HTML 200 cho request API sai.

### 12.4. Chạy test sau mỗi thay đổi có liên quan

Chạy regression suite khi thay đổi:
- `location`, `rewrite`, `try_files`.
- `proxy_pass` hoặc upstream protocol.
- `merge_slashes`.
- Redirect/canonical URL.
- Cache key hoặc cache bypass.
- ACL/WAF rule.
- Nginx version, framework/router hoặc middleware backend.
- CDN/load balancer đứng trước Nginx.

Giữ test fixture và expected results trong version control. Khi thay đổi semantics có chủ đích, cập nhật expected result qua review thay vì âm thầm bỏ test đang fail.

## 13. Rủi ro bảo mật và tính nhất quán

### 13.1. ACL bypass do khác biệt canonicalization

Một lớp có thể kiểm tra path trước khi decode, lớp khác kiểm tra sau khi decode. Nếu Nginx, WAF, CDN và backend không thống nhất cách giải mã và chuẩn hóa, cùng một request có thể được đánh giá khác nhau.

Các dạng cần đưa vào security regression suite:
- Encoded slash và backslash.
- Encoded dot segment.
- Double encoding.
- Mixed case trong hex escape.
- Nhiều slash liên tiếp.
- Query parameter duplicate.
- Unicode normalization khác nhau.

Kiểm soát truy cập phải được thực hiện trên canonical representation phù hợp và backend vẫn cần authorization ở application layer. Không dùng location matching làm lớp bảo vệ duy nhất cho dữ liệu nhạy cảm.

### 13.2. Cache key và URI variants

Các URI khác nhau về encoding hoặc query order có thể tạo cache key khác nhau, dù ứng dụng trả cùng một nội dung. Ngược lại, nếu cache key bỏ qua một query parameter có ảnh hưởng tới nội dung, cache có thể trả dữ liệu của request khác.

Kiểm tra:
- Cache key có chứa path và query cần thiết không?
- Query parameter nào được phép bỏ qua?
- `%2F` và slash thật có tạo hai cache object không?
- Query duplicate/order có ảnh hưởng representation không?
- Auth/cookie/tenant có được đưa vào cache policy đúng cách không?
- Request bị bypass cache có nhất quán với ACL và upstream routing không?

Không loại query parameter khỏi cache key chỉ để tăng hit ratio nếu parameter đó thay đổi nội dung hoặc quyền truy cập.

### 13.3. Request signature và query canonicalization

API signing thường tạo chữ ký từ method, path, query và một số header. Nếu client ký một dạng query nhưng proxy/backend canonicalize theo dạng khác, request hợp lệ có thể bị từ chối. Nếu hai tầng canonicalize khác nhau, attacker có thể tìm dạng request mà một tầng ký/xác thực khác tầng thực thi.

Thống nhất thuật toán canonicalization với API contract:
- Quy tắc percent-decode.
- Quy tắc encode lại.
- Thứ tự query parameter.
- Cách xử lý duplicate key và giá trị rỗng.
- Slash cuối và dot segment.
- Unicode normalization.

Nginx không tự bảo đảm chữ ký của ứng dụng còn hợp lệ sau rewrite hoặc URI replacement. Test chữ ký qua đúng đường đi production-like.

### 13.4. Không log dữ liệu nhạy cảm trong query

Token, mã reset, email và dữ liệu cá nhân có thể nằm trong query string. Dùng route/parameter redaction, không log raw query trên production khi không cần thiết. Nếu cần debug tạm thời, giới hạn nguồn, thời gian, retention và quyền truy cập.

### 13.5. Giới hạn request và parser

Nginx có giới hạn độ dài request line/header và có thể từ chối request malformed trước khi xử lý location. Khi test URI dài, encoding bất thường hoặc nhiều query parameters, phân biệt:
- Request bị client từ chối.
- Request bị proxy/CDN/WAF từ chối.
- Nginx trả 400/414.
- Backend trả lỗi sau khi nhận request.

Không nới giới hạn parser toàn cục chỉ để làm một test case pass. Xác định nhu cầu hợp lệ và ảnh hưởng tới memory/resource trước khi đổi giới hạn.

## 14. Bài lab: kiểm tra URI qua Nginx và upstream

### 14.1. Mục tiêu và topology

Dựng một Nginx staging trước một echo backend. Backend test cần ghi lại request target, path/query sau khi framework parse và các header debug do Nginx chuyển tiếp.

~~~text
curl / test client
       |
       v
Nginx :443
  |-- /health/nginx  -> response của Nginx
  |-- /__uri_debug   -> echo backend
  |-- /api/*         -> echo backend với URI prefix được thay
  |-- /legacy/*      -> rewrite nội bộ rồi chọn location mới
~~~

Mục tiêu là chứng minh:
- Query string không làm thay đổi location match.
- Slash cuối và slash kép có thể ảnh hưởng routing.
- Nginx chuẩn hóa path trước khi chọn location.
- `proxy_pass` có URI component có thể thay prefix path.
- Rewrite có thể thay URI hiện tại nhưng giữ request URI gốc.
- Log và backend echo cho thấy các dạng URI khác nhau.

Chỉ dùng hostname, certificate, backend và dữ liệu test của staging. Không gửi payload path traversal tới production.

### 14.2. Cấu hình Nginx cho lab

Ví dụ:

~~~nginx
http {
    log_format uri_lab
        'request="$request" request_uri="$request_uri" '
        'uri="$uri" args="$args" status=$status '
        'upstream="$upstream_addr" upstream_status="$upstream_status"';

    upstream uri_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 443 ssl;
        server_name uri-test.example.test;

        ssl_certificate     /etc/nginx/tls/uri-test.crt;
        ssl_certificate_key /etc/nginx/tls/uri-test.key;

        access_log /var/log/nginx/uri-lab.log uri_lab;

        location = /__uri_debug {
            proxy_set_header X-Original-Request-URI $request_uri;
            proxy_set_header X-Normalized-URI $uri;
            proxy_set_header X-Current-Args $args;
            proxy_pass http://uri_backend;
        }

        location = /api {
            return 308 /api/;
        }

        location /api/ {
            proxy_set_header X-Original-Request-URI $request_uri;
            proxy_set_header X-Normalized-URI $uri;
            proxy_set_header X-Current-Args $args;
            proxy_pass http://uri_backend/v1/;
        }

        location /legacy/ {
            rewrite ^/legacy/(.*)$ /api/$1 last;
        }

        location / {
            return 404;
        }
    }
}
~~~

Echo backend cần hiển thị các header X-Original-Request-URI, X-Normalized-URI, X-Current-Args và request target nó nhận. Nếu backend test không hiển thị request target raw, bật access log phù hợp ở backend hoặc dùng một fixture có khả năng ghi request line.

Cấu hình dùng chứng thư và backend minh họa; điều chỉnh path và quyền file theo môi trường lab. Endpoint debug không được mở public trong production.

### 14.3. Kiểm tra cú pháp và từng dạng URI

Chạy:

~~~bash
nginx -t
~~~

Gửi request với Host/SNI đúng:

~~~bash
curl --resolve uri-test.example.test:443:127.0.0.1 \
  --path-as-is -sS -D - \
  'https://uri-test.example.test/api/users?id=1'
~~~

Thử lần lượt:
- `/api` và `/api/` để quan sát 308.
- `/api/users` và `/api/users/`.
- `/api//users` khi `merge_slashes on`.
- `/api/a%2Fb` và `/api/a%252Fb`.
- `/api/users?id=1&tag=a&tag=b`.
- `/legacy/users?id=1` để kiểm tra rewrite last.
- `/__uri_debug?x=1` để đối chiếu các header debug.

### 14.4. Đọc kết quả

Với `/api/users?id=1`, location `/api/` dùng `proxy_pass http://uri_backend/v1/` nên backend dự kiến nhận path `/v1/users` cùng query string `id=1`.

Với `/legacy/users?id=1`, rewrite chuyển URI nội bộ sang `/api/users?id=1` rồi Nginx tìm location mới. `$request_uri` vẫn cho biết client gửi `/legacy/users?id=1`; `$uri` tại location sau rewrite phản ánh URI hiện tại.

Với encoded slash và double encoding, so sánh:
- Request URI gốc trong access log.
- URI normalized header.
- Request target/path do backend ghi.
- Route/controller thực sự được gọi.

Nếu ba lớp không thống nhất, ghi lại chính xác vị trí khác biệt trước khi sửa policy.

### 14.5. Hoàn tất lab

Lab đạt yêu cầu khi:
1. Test slash cuối trả đúng status/redirect theo hợp đồng.
2. Query string không làm location match thay đổi.
3. Slash kép được xử lý theo merge_slashes đã chọn.
4. Encoded slash và double encoding không vượt ACL hoặc route policy.
5. Backend nhận đúng URI prefix sau proxy_pass.
6. Rewrite tạo URI mới như mong đợi và request URI gốc vẫn truy vết được.
7. Access log và backend log có đủ dữ liệu để giải thích kết quả.
8. Endpoint debug được giới hạn hoặc gỡ sau lab.

## 15. Bài tập thực hành kèm đáp án gợi ý

### Bài 1 — Query string có tạo location riêng không?

Hai request `/search?q=nginx` và `/search?q=proxy` đi vào location nào?

**Gợi ý:** Cùng path `/search` nên location match giống nhau. Ứng dụng parse query để quyết định nội dung.

### Bài 2 — Slash cuối trả redirect

Cấu hình có `location /api/` và `proxy_pass`. Request tới `/api` nhận 301/308.

**Gợi ý:** Kiểm tra quy tắc automatic slash redirect của prefix location kết thúc bằng slash và upstream directive. Dùng exact location nếu cần định nghĩa hành vi riêng.

### Bài 3 — Hai slash liên tiếp

`/api//users` match location `/api/users` khi nào?

**Gợi ý:** Với `merge_slashes on` mặc định, Nginx gộp slash liên tiếp trước location matching. Nếu tắt, cần test lại routing và backend behavior.

### Bài 4 — Encoded slash vượt segment boundary

ACL bảo vệ `/api/private/` nhưng client gửi `/api%2Fprivate/data`.

**Gợi ý:** Percent-decoding xảy ra trước location matching. Test location thực tế, URI upstream và backend route; authorization vẫn phải được kiểm tra ở application layer.

### Bài 5 — Double encoding

Nginx nhận `/api/%252e%252e/admin` nhưng backend thấy path có `..`.

**Gợi ý:** Có thể backend decode thêm lần nữa. Thống nhất số lần decode và canonicalization ở các tầng; không cho backend tự diễn giải khác với ACL.

### Bài 6 — proxy_pass thay path

Location `/api/` dùng `proxy_pass http://backend/v1/`. Request `/api/users` tới backend thành path nào?

**Gợi ý:** Prefix location khớp được thay bằng URI component, nên backend nhận `/v1/users`.

### Bài 7 — Query duplicate

Request `/search?tag=a&tag=b` nhưng ứng dụng chỉ dùng một tag.

**Gợi ý:** Đây là semantics của framework/parser query. Xác định rõ first/last/list/reject và kiểm thử cache key/signature cùng semantics đó.

### Bài 8 — Rewrite last

Request `/legacy/users?id=1` được rewrite sang `/api/users?id=1` với cờ last.

**Gợi ý:** Nginx thực hiện internal redirect và tìm location lại. `$request_uri` giữ URI gốc; `$uri` phản ánh URI hiện tại sau rewrite.

### Bài 9 — Curl và dot segment

Test `/api/a/../admin` nhưng log chỉ thấy `/api/admin`.

**Gợi ý:** Client có thể đã chuẩn hóa path trước khi gửi. Dùng curl --path-as-is hoặc --request-target để xác minh request target thực tế.

### Bài 10 — Status 200 nhưng sai backend route

Một request encoded trả 200 nhưng echo backend cho thấy controller khác.

**Gợi ý:** Status không đủ. So sánh request URI, normalized URI, proxy_pass mapping và backend route; bổ sung assertion response marker/route.

### Bài 11 — Query string chứa token

Access log ghi toàn bộ query string trong production.

**Gợi ý:** Loại token và dữ liệu nhạy cảm khỏi log, dùng redaction hoặc route template; giới hạn retention và quyền truy cập.

### Bài 12 — Cache có hai object cho cùng nội dung

`/items/1?sort=asc` và `/items/1?sort=asc&trace=1` tạo cache entry riêng dù trace không ảnh hưởng nội dung.

**Gợi ý:** Xem xét cache key và danh sách parameter được phép bỏ qua. Chỉ loại parameter khi chứng minh nó không ảnh hưởng nội dung, authorization hoặc tenant isolation.

## 16. Checklist trước khi thay đổi URI routing

- **Request target:** Đã ghi path, query và fragment semantics chưa?
- **Normalization:** Đã kiểm tra percent-decode, dot segment và merge_slashes chưa?
- **Slash:** Đã test exact path, trailing slash, double slash và prefix gần giống chưa?
- **Query:** Đã test duplicate key, thứ tự, empty value, plus và percent-encoding chưa?
- **Location:** Đã xác nhận exact/prefix/^~/regex matching theo thứ tự chưa?
- **Rewrite:** Đã kiểm tra last, break, try_files và internal redirect chưa?
- **proxy_pass:** Đã xác nhận URI component và slash replacement chưa?
- **Backend:** Đã ghi request target, parsed path và route thực tế chưa?
- **Encoding:** Đã test encoded slash, double encoding, UTF-8 và malformed escape chưa?
- **Security:** ACL/WAF/backend authorization có dùng canonicalization nhất quán không?
- **Cache:** Cache key có phản ánh path/query thực sự ảnh hưởng representation không?
- **Signature:** Request signing có cùng canonical query/path ở client, proxy và backend không?
- **Client tool:** Đã dùng curl --path-as-is hoặc --request-target khi cần chưa?
- **Logs:** Có request_uri, uri, args, upstream status/timing mà không lộ secret không?
- **Regression:** Test suite đã được chạy trên đúng Nginx version và backend framework chưa?
- **Environment:** Các test bất thường chỉ chạy trong staging/lab có kiểm soát chưa?

## 17. Tổng kết

1. **Nginx match location trên URI path đã chuẩn hóa.** Query string và fragment không tham gia location matching.
2. **Slash cuối và slash kép có thể thay đổi routing.** Kiểm tra exact location, prefix location, merge_slashes và automatic slash redirect.
3. **Percent-encoding ảnh hưởng segment boundary.** Encoded slash, dot segment và double encoding cần được test qua mọi tầng.
4. **Các biến URI mô tả những giai đoạn khác nhau.** $request_uri giữ URI gốc; $uri là URI hiện tại đã chuẩn hóa; $args có thể thay đổi qua rewrite.
5. **proxy_pass có hoặc không có URI component cho kết quả khác nhau.** Dấu slash sau upstream có thể thay đổi path backend nhận.
6. **Rewrite và internal redirect có thể chọn location mới.** Dùng last, break và try_files đúng mục đích rồi kiểm tra URI cuối.
7. **curl có thể làm sai lệch test nếu tự chuẩn hóa path.** Dùng --path-as-is và --request-target để gửi request cần kiểm tra.
8. **Status code không đủ chứng minh routing đúng.** Đối chiếu location marker, upstream log và application route.
9. **Canonicalization là vấn đề bảo mật xuyên tầng.** Nginx, WAF, cache, signature validator và backend phải thống nhất cách hiểu URI.
10. **Regression test cần chạy sau thay đổi routing.** Lưu request target và expected behavior trong version control.

Kiểm thử URI phải theo dõi toàn bộ đường đi từ request target client gửi tới route mà backend thực thi. Khi kiểm tra đồng thời URI gốc, URI chuẩn hóa, URI được proxy chuyển tiếp và query đã parse, đội vận hành có thể phát hiện sớm sai lệch routing, cache và authorization trước khi chúng trở thành lỗi production.

**Tài liệu tham khảo chính thức:**

- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [Nginx Core module — merge_slashes and URI variables](https://nginx.org/en/docs/ngx_core_module.html)
- [Nginx — Location matching](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- [Nginx Proxy module — proxy_pass URI processing](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [Nginx Rewrite module — rewrite and internal redirect](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html)
- [Nginx Variables — request URI and arguments](https://nginx.org/en/docs/http/ngx_http_core_module.html#variables)
- [curl manual — --path-as-is and --request-target](https://curl.se/docs/manpage.html)

