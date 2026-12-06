# Cú pháp rewrite, nhóm bắt và giá trị thay thế trong Nginx

## 1. Rewrite URI để giải quyết vấn đề gì?

Trong một website, URL mà người dùng gửi đến không phải lúc nào cũng trùng với đường dẫn mà Nginx hoặc backend nên xử lý. Sau khi nâng cấp ứng dụng, các đường dẫn cũ như `/old-products/42` có thể cần được chuyển sang `/products/42`; một API cũ tại `/api/v1/orders` có thể phải đi vào handler mới; hoặc tên miền cũ cần thông báo cho trình duyệt rằng tài nguyên đã chuyển vị trí.

Nginx cung cấp directive **`rewrite`** để kiểm tra URI bằng **biểu thức chính quy (regex)** và tạo **URI thay thế**. Tùy cờ điều khiển, Nginx có thể tiếp tục xử lý nội bộ hoặc trả phản hồi chuyển hướng HTTP cho client. Quy tắc quan trọng:

- **Internal rewrite:** đổi URI được Nginx xử lý nhưng trình duyệt không tự thấy URL thay đổi trong thanh địa chỉ.
- **External redirect:** trả HTTP 301 hoặc 302 kèm header `Location`; client có thể gửi thêm request đến URL mới.
- **Regex capture:** lấy một phần của URI nguồn bằng nhóm bắt và dùng lại trong chuỗi thay thế.
- **Query string:** tham số sau dấu `?` thường được giữ lại khi rewrite, trừ khi chuỗi thay thế có chỉ dẫn thay đổi hoặc bỏ chúng.

Trong module `NETWORK_PROXY_NGINX`, kiến thức này gắn trực tiếp với cấu hình Nginx làm web server và reverse proxy qua `server`, `location`, `upstream`, cân bằng tải và TLS/HTTPS. Một quy tắc rewrite sai có thể gây lỗi 404, chuyển request đến sai backend, làm thất lạc query hoặc tạo vòng lặp. Nó cũng ảnh hưởng tới cache, WebSocket/gRPC, kiểm soát truy cập, rate limiting và ghi log nếu các tính năng đó phụ thuộc vào URI.

**Mục tiêu của bài học:** người học có thể đọc và viết directive `rewrite`, sử dụng nhóm bắt dạng số và dạng tên, dự đoán URI sau thay thế, chọn cờ phù hợp, kiểm tra HTTP response bằng `curl` và khoanh vùng các lỗi thông thường.

## 2. Phân biệt URI gốc, URI hiện tại và query string

Giả sử client gửi:

```http
GET /legacy/items/42?lang=vi&page=2 HTTP/1.1
Host: shop.example.test

```

Ba biến thường dùng khi xét rewrite:

| Biến | Ý nghĩa trong request trên |
|---|---|
| `$request_uri` | `/legacy/items/42?lang=vi&page=2` — URI ban đầu client gửi, gồm query string |
| `$uri` | `/legacy/items/42` — URI hiện tại Nginx xử lý, không gồm query |
| `$args` | `lang=vi&page=2` — phần query string hiện tại, không có dấu `?` |

`rewrite` kiểm tra **URI hiện tại đã chuẩn hóa**, về nguyên tắc tương đương phần đường dẫn mà `$uri` biểu diễn. Nó không trực tiếp khớp phần query string. Nếu URI thay đổi qua rewrite hoặc internal redirect, `$uri` có thể thay đổi; `$request_uri` vẫn hữu ích để truy vết request gốc.

Ví dụ, nếu rewrite từ `/legacy/items/42` sang `/products/42`, sau khi xử lý nội bộ:

```text
$request_uri = /legacy/items/42?lang=vi&page=2
$uri         = /products/42
$args        = lang=vi&page=2
```

Nginx vẫn có thể trả HTTP 200 tại URL người dùng vừa yêu cầu. Trình duyệt chỉ đổi địa chỉ hiển thị khi nhận và làm theo một **HTTP redirect**.

**Vì sao cần phân biệt?** Khi dùng `proxy_pass` hoặc `try_files`, đích nội bộ thường phụ thuộc URI đang được xử lý; còn access log cần giữ `$request_uri` để biết người dùng ban đầu yêu cầu gì.

### URI được chuẩn hóa trước khi khớp

Nginx có thể chuẩn hóa đường dẫn bằng cách giải mã các ký tự percent-encoded phù hợp, xử lý thành phần đường dẫn `.`, `..` và ghép dấu slash liên tiếp tùy cấu hình `merge_slashes`. Vì thế, khi thiết kế pattern cần kiểm tra **URI thực sự được Nginx dùng để khớp**, nhất là với ký tự được mã hóa hoặc đường dẫn bất thường. Không lấy việc regex khớp thành công làm bằng chứng rằng URL ban đầu đã an toàn hoặc đã được cấp quyền.

## 3. Cú pháp đầy đủ của directive rewrite

Cú pháp trong Nginx HTTP rewrite module:

```nginx
rewrite regex replacement [flag];
```

Các thành phần:

| Thành phần | Vai trò |
|---|---|
| `rewrite` | Tên directive |
| `regex` | Biểu thức chính quy kiểm tra URI hiện tại |
| `replacement` | Giá trị thay thế; có thể chứa văn bản cố định, biến Nginx hoặc nhóm bắt |
| `[flag]` | Cờ tùy chọn điều khiển việc tiếp tục xử lý, tìm location mới hoặc trả redirect |
| `;` | Ký tự kết thúc directive trong file cấu hình |

Ví dụ:

```nginx
rewrite ^/old/([0-9]+)$ /new/$1 last;
```

Cách đọc theo thứ tự:

1. `^/old/`: URI phải bắt đầu bằng `/old/`.
2. `([0-9]+)`: bắt một hoặc nhiều chữ số, tạo **nhóm bắt thứ nhất**.
3. `$`: kết thúc ngay sau nhóm chữ số.
4. `/new/$1`: dựng URI mới, chèn chuỗi chữ số đã bắt tại vị trí `$1`.
5. `last`: dừng nhóm chỉ thị rewrite đang chạy, rồi khởi động tìm **location phù hợp với URI mới**.

Ví dụ:

```text
/old/7           -> /new/7
/old/1024        -> /new/1024
/old/ABC         -> không khớp
/old/42/details  -> không khớp
```

Regex chỉ được áp dụng khi request đến đường đi xử lý có chứa directive đó. Ví dụ `rewrite` đặt trong `location /old/` không tác động lên request vào `/images/logo.png` nếu request không đi qua location ấy.

**Ngữ cảnh:** `rewrite` có thể được cấu hình ở `server`, `location` và ngữ cảnh `if` được hỗ trợ bởi HTTP rewrite module. Các chỉ thị ở mức `server` và `location` tham gia những giai đoạn xử lý khác nhau; file cấu hình Nginx không phải script chạy từ trên xuống cho tất cả module.

## 4. Viết regex đúng: anchor, nhóm và ký tự đặc biệt

Một số ký hiệu PCRE thường gặp trong `rewrite`:

| Ký hiệu | Chức năng | Ví dụ |
|---|---|---|
| `^` | Neo đầu chuỗi URI | `^/old/` |
| `$` | Neo cuối chuỗi URI | `/([0-9]+)$` |
| `[0-9]` | Một chữ số ASCII | `/v[0-9]` |
| `+` | Một hoặc nhiều lần | `[0-9]+` |
| `*` | Không hoặc nhiều lần | `[a-z]*` |
| `?` | Ký tự/nhóm đứng trước có hoặc không | `jpe?g` |
| `\.` | Dấu chấm thật | `\.html$` |
| `.` | Một ký tự bất kỳ theo quy tắc regex | `a.c` |
| `(...)` | Nhóm bắt số thứ tự | `([a-z0-9-]+)` |
| `(?:...)` | Nhóm không đánh số capture | `(?:jpg\|png)` |
| `(?<name>...)` | Nhóm bắt đặt tên | `(?<id>[0-9]+)` |

Trong cột regex của bảng Markdown, ký hiệu `\|` biểu diễn dấu `|` để bảng không bị tách cột. Trong cấu hình Nginx, dùng dấu `|` thông thường như `(?:jpg|png)`.

### 4.1. Neo cả đầu lẫn cuối khi cần khớp chính xác

```nginx
rewrite ^/old/([0-9]+)$ /new/$1 last;
```

So sánh với pattern thiếu `$`:

```nginx
rewrite ^/old/([0-9]+) /new/$1 last;
```

Pattern thứ hai có thể khớp **một phần** của `/old/42/details`. Nếu chuỗi thay thế lại bỏ phần sau, request có thể bị chuyển sang route không mong muốn. Khi chuyển đổi một route chính xác, hãy dùng `^` và `$` với chủ đích rõ ràng.

### 4.2. Escape dấu chấm khi khớp đuôi file

```nginx
# Dấu chấm trong regex là ký tự bất kỳ: thường quá rộng.
rewrite ^/old/(.+).html$ /new/$1 last;

# Dấu chấm thật phải viết \.
rewrite ^/old/(.+)\.html$ /new/$1 last;
```

Nếu muốn giới hạn ID hoặc slug, ưu tiên tập ký tự rõ ràng thay cho `.*` hoặc `.+` không kiểm soát:

```nginx
rewrite ^/post/([a-z0-9-]+)$ /articles/$1 last;
```

Pattern này chỉ nhận slug bằng chữ thường ASCII, chữ số và dấu `-`. Không tự động nhận `/post/Hello` do regex mặc định phân biệt hoa/thường.

### 4.3. Phân biệt hoa/thường trong rewrite

Modifier `location ~`/`location ~*` là cú pháp **chọn location**, không phải modifier được đặt sau từ khóa `rewrite`. Regex trong rewrite theo mặc định có phân biệt hoa/thường. Nếu cần không phân biệt, có thể dùng cờ nội tuyến của PCRE như `(?i)`:

```nginx
rewrite (?i)^/legacy/([a-z0-9-]+)$ /new/$1 last;
```

Khi đó các dạng như `/legacy/test` và `/LEGACY/TEST` đều có thể khớp. Hãy chọn chính sách URL rõ ràng; nhiều API cố ý coi chữ hoa và chữ thường là khác nhau.

### 4.4. Regex có dấu ngoặc nhọn trong Nginx config

Lượng từ như `{1,3}` chứa ngoặc nhọn dễ làm parser Nginx hiểu nhầm cú pháp khối nếu viết trực tiếp. Khi cần, hãy đặt **toàn bộ pattern trong dấu nháy**:

```nginx
rewrite "^/old/([0-9]{1,3})$" /new/$1 last;
```

Pattern nhận từ một đến ba chữ số. Dấu nháy giúp giữ biểu thức làm một tham số cấu hình; nó không tự thay đổi quy tắc của regex.

## 5. Nhóm bắt theo số: `$1` đến `$9`

Các cặp ngoặc tròn **bắt dữ liệu** và đánh số theo thứ tự dấu ngoặc bắt mở từ trái sang phải. Dữ liệu được bắt có thể được tham chiếu bằng `$1`, `$2`, …, `$9` trong chuỗi thay thế.

Ví dụ có hai nhóm:

```nginx
rewrite ^/old/([a-z]+)/([0-9]+)$ /new/$1/id/$2 last;
```

Với request `/old/books/42`:

```text
Regex:       ^/old/([a-z]+)/([0-9]+)$
Nhóm $1:    books
Nhóm $2:    42
Replacement: /new/$1/id/$2
URI sau:     /new/books/id/42
```

Bảng dự đoán:

| URI ban đầu | Nhóm bắt | URI mới |
|---|---|---|
| `/old/books/42` | `$1=books`, `$2=42` | `/new/books/id/42` |
| `/old/users/7` | `$1=users`, `$2=7` | `/new/users/id/7` |
| `/old/BOOKS/42` | Không khớp `[a-z]+` | Không rewrite |
| `/old/books/42/details` | Không khớp dấu `$` | Không rewrite |

### 5.1. Nhóm không bắt tránh thay đổi thứ tự

Xem:

```nginx
rewrite ^/old/(book|movie)/([0-9]+)$ /new/$1/$2 last;
```

`$1` là loại `book`/`movie`, `$2` là mã số. Nếu chỉ cần nhóm lựa chọn nhưng không muốn nó chiếm chỉ số capture, dùng `(?:...)`:

```nginx
rewrite ^/old/(?:book|movie)/([0-9]+)$ /new/$1 last;
```

Bây giờ `$1` là số ID. Đây là lựa chọn hữu ích khi regex dài và ta muốn tránh vô tình thay đổi số nhóm bắt lúc chỉnh sửa.

### 5.2. Không dựa vào `$1` của regex cũ sau nhiều bước

Capture số có thể bị thay đổi khi một phép kiểm tra regex khác được đánh giá trong quá trình xử lý request hoặc khi Nginx tìm lại location. Vì vậy, hãy **dùng `$1`/`$2` trực tiếp trong replacement** của directive tạo ra capture, hoặc dùng nhóm bắt có tên cho giá trị cần tham chiếu ổn định và dễ đọc.

Không xem `$1` là “biến lưu vĩnh viễn ID của client” qua mọi rewrite và location trong một request. Chúng là kết quả capture gắn với việc đánh giá regex theo cơ chế của Nginx.

## 6. Nhóm bắt có tên: `(?<name>...)`

Khi có nhiều nhóm bắt, tên rõ nghĩa giúp giảm phụ thuộc vào thứ tự số:

```nginx
rewrite ^/docs/(?<lang>vi|en)/(?<slug>[a-z0-9-]+)$ /library/$lang/$slug last;
```

Ví dụ:

```text
/docs/vi/nginx-basics -> /library/vi/nginx-basics
/docs/en/reverse-proxy -> /library/en/reverse-proxy
/docs/fr/nginx         -> không khớp vì lang chỉ là vi hoặc en
/docs/vi/Hello         -> không khớp vì slug giới hạn chữ thường
```

Trong biểu thức:

- `(?<lang>vi|en)` đặt tên capture là `lang`.
- `(?<slug>[a-z0-9-]+)` đặt tên capture là `slug`.
- `$lang` và `$slug` được thay bằng giá trị capture khi tạo URI mới.

Nhóm bắt có tên hữu ích khi replacement dùng nhiều giá trị; tuy nhiên cũng cần tránh đặt tên trùng một biến Nginx có ý nghĩa khác trong cùng cấu hình. Tên capture chỉ là cách truy cập kết quả regex, **không phải dữ liệu được xác thực**. Pattern phải đủ chặt với tình huống dùng thật, đặc biệt khi giá trị được đưa vào đường dẫn file, route nghiệp vụ hoặc proxy.

Ví dụ khác dùng capture theo định dạng ID:

```nginx
rewrite ^/product/(?<product_id>[0-9]+)$ /catalog/items/$product_id last;
```

Đối với request `/product/501`, URI sau rewrite là `/catalog/items/501`.

## 7. Chuỗi replacement: URI mới, biến và dấu hỏi

Tham số `replacement` có thể chứa:

- Chuỗi URI cố định: `/new-page`.
- Capture số: `/products/$1`.
- Capture có tên: `/library/$lang/$slug`.
- Biến Nginx được directive hỗ trợ: ví dụ `$host` hoặc `$scheme` trong cấu hình redirect phù hợp.
- Query string mới: `/search?q=$1`.

Phải phân biệt phần **đường dẫn URI** với **query string**. Với rewrite nội bộ, Nginx xử lý chuỗi thay thế theo các quy tắc riêng về việc giữ hoặc thêm arguments của request trước đó.

### 7.1. Mặc định giữ query string cũ

```nginx
rewrite ^/old$ /new last;
```

Với request `/old?lang=vi&page=2`, Nginx thay đổi đường dẫn thành `/new` và **giữ query** `lang=vi&page=2`:

```text
Request ban đầu: /old?lang=vi&page=2
URI mới:         /new
Query mới:       lang=vi&page=2
URL logic:       /new?lang=vi&page=2
```

Lúc này `$uri=/new`, `$args=lang=vi&page=2`. `$request_uri` vẫn giữ giá trị ban đầu để truy vết.

### 7.2. Thêm query mới: query cũ có thể được nối tiếp

```nginx
rewrite ^/old$ /new?source=legacy last;
```

Với request `/old?lang=vi`, kết quả thường là:

```text
/new?source=legacy&lang=vi
```

Khi replacement có arguments mới, Nginx mặc định **nối arguments ban đầu phía sau**. Điều này dễ tạo tham số trùng tên, ví dụ `source=legacy&source=user`. Backend có thể phân giải các giá trị trùng theo nhiều cách khác nhau; khi thiết kế route, hãy quyết định rõ có muốn giữ tham số cũ hay không.

### 7.3. Dấu `?` cuối replacement giúp bỏ query cũ

```nginx
rewrite ^/old$ /new? last;
```

Dấu hỏi cuối replacement là tín hiệu không nối arguments cũ, nên request `/old?lang=vi` được xử lý với URI `/new` và query rỗng.

Nếu muốn **tạo arguments mới nhưng không nối arguments cũ**, có thể viết:

```nginx
rewrite ^/old$ /new?source=legacy? last;
```

Ký tự `?` cuối là tín hiệu ngăn nối arguments cũ; nó không được giữ như một tham số query cuối cùng trong URI được xử lý. Kết quả logic là `/new?source=legacy`.

### 7.4. Bảng tổng hợp quy tắc arguments

Giả sử request ban đầu là `/old?x=1` và regex khớp `^/old$`:

| Replacement | Kết quả URI và query logic |
|---|---|
| `/new` | `/new?x=1` |
| `/new?from=old` | `/new?from=old&x=1` |
| `/new?` | `/new` (bỏ query cũ) |
| `/new?from=old?` | `/new?from=old` (không nối query cũ) |

Đây là điểm cần kiểm thử khi backend sử dụng token truy vấn, phân trang, lọc dữ liệu hoặc cache key. Không tự giả định rewrite sẽ bỏ query chỉ vì replacement không chứa dấu `?`.

**Lưu ý với URL redirect:** khi chuyển hướng ra trình duyệt, hãy kiểm tra thực tế header `Location` mà Nginx trả về, không chỉ suy từ URI nội bộ. Việc trả redirect cũng có quy tắc cấu hình liên quan tới hostname, scheme và port.

## 8. Bốn cờ phổ biến: `last`, `break`, `redirect`, `permanent`

Bốn cờ này điều khiển **bước tiếp theo sau khi regex khớp và replacement được tạo**:

| Cờ | Kết quả chính | Trình duyệt nhận HTTP redirect? |
|---|---|---|
| `last` | Dừng bộ chỉ thị rewrite hiện tại, tìm lại location cho URI mới | Không |
| `break` | Dừng bộ chỉ thị rewrite hiện tại, tiếp tục xử lý trong cấu hình location hiện tại | Không |
| `redirect` | Trả redirect tạm thời, thường HTTP **302** | Có |
| `permanent` | Trả redirect vĩnh viễn, HTTP **301** | Có |

Nếu không ghi cờ, Nginx có thể tiếp tục chạy các chỉ thị rewrite còn lại trong cùng tập xử lý; khi URI đã đổi, cơ chế chọn lại location cũng có thể tham gia theo quy tắc module. Khi muốn hành vi rõ ràng, **ghi cờ đúng mục đích** thường dễ đọc và ít gây nhầm lẫn hơn.

### 8.1. `last`: chuyển tới location mới trong Nginx

```nginx
location = /old {
    rewrite ^/old$ /new last;
}

location = /new {
    default_type text/plain;
    return 200 "handled-by-new-location\n";
}
```

Client yêu cầu `/old`; Nginx đổi URI thành `/new`, **tìm lại location**, rồi chạy handler của `location = /new`. Client thấy một response HTTP 200, không có HTTP redirect do `last`.

Một trường hợp phổ biến: chuyển route API phiên bản cũ sang route xử lý mới trong cùng Nginx.

### 8.2. `break`: giữ location hiện tại

```nginx
location /legacy-api/ {
    rewrite ^/legacy-api/(.*)$ /api/$1 break;

    proxy_pass http://127.0.0.1:9000;
    proxy_set_header Host $host;
}
```

Với request `/legacy-api/orders`:

- URI hiện tại đổi thành `/api/orders`.
- `break` dừng nhóm rewrite đang chạy.
- Nginx **tiếp tục trong location `/legacy-api/`** và sử dụng cấu hình `proxy_pass` ở đó.
- Backend tại `127.0.0.1:9000` nhận URI đã được đổi theo cơ chế proxy phù hợp, giả sử backend có thật và hoạt động.

Đây là ví dụ dùng `proxy_pass` **không kèm phần URI phía sau host** để dễ kiểm soát đường dẫn. Khi rewrite bằng `break` trong một proxied location, Nginx có quy tắc đặc biệt về URI chuyển upstream; đừng suy diễn dựa trên ví dụ `proxy_pass http://backend/;` cắt prefix đơn giản.

**Điểm dễ nhầm:** `break` dừng xử lý các chỉ thị **rewrite module** còn lại trong tập hiện tại. Vì `return` cũng thuộc rewrite module, đừng đặt `return` ngay sau một `rewrite ... break` rồi mặc định nghĩ rằng `return` chắc chắn sẽ chạy. Muốn quan sát `break`, hãy dùng handler nội dung như `proxy_pass` hoặc phục vụ file có cấu hình phù hợp.

### 8.3. `redirect` và `permanent`: thông báo cho client

```nginx
location = /moved-temporarily {
    rewrite ^/moved-temporarily$ /new-page redirect;
}

location = /moved-permanently {
    rewrite ^/moved-permanently$ /new-page permanent;
}
```

Nếu regex khớp:

- `redirect` trả phản hồi **302 Found** với `Location` trỏ tới URL mới.
- `permanent` trả **301 Moved Permanently** với `Location` tương ứng.

Đây là **hai request khác nhau ở cấp HTTP** khi client thực sự làm theo redirect: request đầu nhận 301/302; request sau do client tự gửi đến địa chỉ mới. Vì vậy log, cache và hành vi phương thức HTTP có thể khác internal rewrite.

Nginx thường tạo URL tuyệt đối trong header `Location` theo các tham số redirect của server; chi tiết hostname/port có thể phụ thuộc `absolute_redirect`, `server_name_in_redirect` và `port_in_redirect`. Khi kiểm tra, nên xem nguyên header thay vì giả định chuỗi `Location` luôn chỉ có đường dẫn tương đối.

### 8.4. Redirect đến URL tuyệt đối

```nginx
rewrite ^/old-docs/(.*)$ https://docs.example.test/new/$1 permanent;
```

Khi replacement bắt đầu bằng URL tuyệt đối với `http://` hoặc `https://`, Nginx xử lý như một redirect ra client theo quy tắc của rewrite module. Flag `permanent` giúp dùng mã 301 cho trường hợp trên. Với các redirect chuyển host, cân nhắc dùng host cố định đã được kiểm soát, tránh ghép địa chỉ từ header do client tự cung cấp.

**Phân biệt với `return`:** nếu chỉ muốn redirect một đường dẫn cố định, cấu hình `return 301 https://docs.example.test/new-page;` thường đơn giản và dễ hiểu hơn `rewrite`. `rewrite` phát huy tác dụng khi cần regex và capture để tạo đường dẫn đích linh hoạt.

## 9. Khi rewrite chạy: giai đoạn server và location

Nginx không đọc tất cả directive theo thứ tự dòng rồi thực thi như shell script. Rewrite module hoạt động trong các giai đoạn xử lý HTTP:

```text
Client request
     │
     ▼
Nhận request line, header
     │
     ▼
Xử lý rewrite ở mức server (nếu có)
     │
     ▼
Tìm location theo URI hiện tại
     │
     ▼
Xử lý rewrite trong location
     │
     ├── last và URI đổi ───> Tìm location mới
     │                           │
     │                           └─> Có thể chạy rewrite tiếp
     │
     ├── break ────────────> Giữ cấu hình location hiện tại
     │
     └── redirect/permanent ──> Trả 302/301 cho client
     │
     ▼
Content handler: return, static file, proxy_pass, ...
     │
     ▼
HTTP response và access log
```

Sơ đồ khái niệm này bỏ qua một số phase khác như access, precontent và xử lý module. Thực tế có thể có nhiều vòng tìm location khi URI đổi; **Nginx có giới hạn số lần lặp rewrite/internal redirect** để tránh vòng lặp vô hạn, và lỗi lặp quá mức có thể dẫn đến HTTP **500**.

### Vòng lặp do `last` quay lại chính location

Ví dụ **không nên triển khai**:

```nginx
location /download/ {
    rewrite ^/download/(.*)$ /download/new/$1 last;
}
```

Request `/download/file.pdf` có thể lần lượt thành:

```text
/download/file.pdf
/download/new/file.pdf
/download/new/new/file.pdf
/download/new/new/new/file.pdf
...
```

Do URI mới vẫn bắt đầu bằng `/download/`, Nginx lại chọn location cũ rồi chạy rewrite. Sau các vòng chuyển hướng nội bộ, giới hạn bảo vệ có thể bị chạm và Nginx trả HTTP 500.

Cách sửa là thiết kế URI đích đi sang một route **không bị rule cũ bắt lại**, hoặc dùng `break` nếu thực sự muốn tiếp tục xử lý nội dung trong location đang chọn:

```nginx
location /download/ {
    rewrite ^/download/(.*)$ /files/$1 last;
}

location /files/ {
    root /srv/www;
}
```

Ví dụ giả định file đích tồn tại dưới đường dẫn tương ứng. Nếu file không có hoặc quyền không đủ, có thể trả 403/404, nhưng đó là vấn đề phục vụ file, không nhất thiết là lỗi rewrite.

## 10. Bài thực hành đầy đủ: nhìn thấy kết quả của từng rewrite

Để tránh phụ thuộc backend hoặc file thật, phần lớn ví dụ dưới đây dùng `return 200` cho URI đích. Chỉ một khối `server` được sử dụng, lắng nghe ở `127.0.0.1:8080` để dễ thử cục bộ.

**Lưu ý cấu hình:** các directive `server` dưới đây phải nằm trong khối `http` của cấu hình Nginx. Trên nhiều hệ thống Linux, file trong `/etc/nginx/conf.d/` đã được include trong `http`; không lồng thêm một khối `http` vào file đã include tại cấp đó. Không ghi đè cấu hình production.

```nginx
server {
    listen 127.0.0.1:8080;
    server_name rewrite.test;
    default_type text/plain;

    # Đích dùng chung, hiển thị URI hiện tại và URI gốc.
    location = /new {
        return 200 "handler=new\nuri=$uri\nrequest_uri=$request_uri\nargs=$args\n";
    }

    # Giữ query string cũ.
    location = /old {
        rewrite ^/old$ /new last;
    }

    # Bỏ query string cũ.
    location = /old-drop-query {
        rewrite ^/old-drop-query$ /new? last;
    }

    # Thêm query mới và nối query cũ.
    location = /old-add-query {
        rewrite ^/old-add-query$ /new?from=legacy last;
    }

    # Redirect trả về cho client.
    location = /old-redirect {
        rewrite ^/old-redirect$ /new redirect;
    }

    location = /old-permanent {
        rewrite ^/old-permanent$ /new permanent;
    }

    # Bắt nhóm số rồi chuyển sang location mới.
    location ~ ^/v1/items/([0-9]+)$ {
        rewrite ^/v1/items/([0-9]+)$ /v2/items/$1 last;
    }

    location ~ ^/v2/items/(?<item_id>[0-9]+)$ {
        return 200 "handler=v2\nid=$item_id\nuri=$uri\nrequest_uri=$request_uri\nargs=$args\n";
    }

    location / {
        return 404 "route-not-found\n";
    }
}
```

### 10.1. Kiểm tra cấu hình và socket

Sau khi nạp khối `server` vào môi trường Nginx được phép thử:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep ':8080'
```

Chỉ reload khi `nginx -t` thành công. Nếu cổng 8080 đang bị sử dụng, hãy thay bằng cổng thử nghiệm phù hợp và sửa URL `curl` tương ứng.

### 10.2. Test internal rewrite giữ arguments

```bash
curl -i -H 'Host: rewrite.test' \
  'http://127.0.0.1:8080/old?x=1'
```

Body dự kiến:

```text
handler=new
uri=/new
request_uri=/old?x=1
args=x=1
```

Điều đó cho thấy `last` đã chuyển đến handler của `/new`. Client nhận HTTP 200, không phải một redirect 301/302.

### 10.3. Test bỏ và thêm arguments

```bash
curl -i -H 'Host: rewrite.test' \
  'http://127.0.0.1:8080/old-drop-query?x=1'

curl -i -H 'Host: rewrite.test' \
  'http://127.0.0.1:8080/old-add-query?x=1'
```

Với request thứ nhất, dòng `args=` rỗng. Với request thứ hai, dòng `args=from=legacy&x=1`. `$request_uri` ở cả hai vẫn biểu diễn URL gốc mà client gửi.

### 10.4. Test capture và location mới

```bash
curl -i -H 'Host: rewrite.test' \
  'http://127.0.0.1:8080/v1/items/42?source=web'
```

Kết quả body mong đợi:

```text
handler=v2
id=42
uri=/v2/items/42
request_uri=/v1/items/42?source=web
args=source=web
```

Nhóm bắt số `$1` từ regex trong `rewrite` được dùng ngay để tạo `/v2/items/42`. Sau `last`, Nginx tìm lại location; location đích dùng **named capture `item_id`** của regex mới để tạo dòng `id=42`.

### 10.5. Test redirect mà không tự theo chuyển hướng

```bash
curl -i -H 'Host: rewrite.test' \
  'http://127.0.0.1:8080/old-redirect?x=1'

curl -i -H 'Host: rewrite.test' \
  'http://127.0.0.1:8080/old-permanent?x=1'
```

Cần quan sát status **302** và **301**, cùng header `Location`, chẳng hạn URL trỏ tới `/new?x=1` sau khi Nginx tạo địa chỉ redirect. Địa chỉ host/port thực tế trong header phụ thuộc cách Nginx dựng redirect; nếu đang chạy loopback với `Host: rewrite.test`, đừng tự suy rằng client khác trên Internet có thể truy cập hostname đó.

Khi dùng `curl -L`, curl theo redirect và có thể thực hiện thêm request; điều đó hữu ích khi kiểm thử đích cuối nhưng làm mất tính trực quan của phản hồi redirect ban đầu. Trước tiên nên dùng `curl -i` không có `-L`.

### 10.6. Bảng kết quả cần dự đoán trước khi chạy

| Request | Hành vi Nginx | Status dự kiến |
|---|---|---|
| `/old?x=1` | Internal rewrite sang `/new`, giữ `x=1` | 200 |
| `/old-drop-query?x=1` | Internal rewrite sang `/new`, bỏ `x=1` | 200 |
| `/old-add-query?x=1` | Sang `/new`, query `from=legacy&x=1` | 200 |
| `/v1/items/42?source=web` | Capture `42`, sang `/v2/items/42` | 200 |
| `/v1/items/ABC` | Regex số không khớp, vào fallback | 404 |
| `/old-redirect?x=1` | HTTP redirect tạm thời | 302 |
| `/old-permanent?x=1` | HTTP redirect vĩnh viễn | 301 |

Các phản hồi trên dựa vào đúng cấu hình mẫu; nếu Nginx chọn virtual host khác do `Host` không khớp hoặc có cấu hình khác trên cùng địa chỉ/cổng, cần xác minh lại trước khi diễn giải kết quả.

## 11. Rewrite trong reverse proxy và cân bằng tải

Một hệ thống thực tế thường muốn giữ URL công khai nhưng gửi request đến đường dẫn khác ở backend. Ví dụ ứng dụng cũ gọi `/legacy-api/orders`, trong khi backend mới xử lý `/api/orders`.

Có thể triển khai:

```nginx
upstream api_pool {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
}

server {
    listen 80;
    server_name api.example.test;

    location /legacy-api/ {
        rewrite ^/legacy-api/(.*)$ /api/$1 break;

        proxy_pass http://api_pool;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

`upstream` và `server` trong ví dụ thuộc ngữ cảnh `http`. Các địa chỉ `10.0.0.11`, `10.0.0.12` chỉ minh họa, cần có backend thật để kiểm chứng.

- `break` giữ **location đang xử lý** và dùng cấu hình proxy bên trong location đó.
- `proxy_pass http://api_pool;` không có hậu tố URI, tránh nhầm cơ chế cắt prefix.
- `upstream` cho phép Nginx phân phối các kết nối/request phù hợp đến nhiều backend.
- Query string cũ được giữ mặc định, nên `/legacy-api/orders?limit=10` trở thành request upstream tại `/api/orders?limit=10` theo cấu hình này.

Cần nhớ **rewrite không tự xác thực request** và không đảm bảo route backend tồn tại. Nếu backend không hoạt động hoặc giao thức sai, Nginx có thể trả `502`/`504` dù regex đã khớp đúng.

### Tránh nhầm với proxy_pass có URI

Nginx có quy tắc riêng về việc thay phần URI trong `proxy_pass http://backend/;` đối với **prefix location**. Khi kết hợp `rewrite ... break` và proxy trong cùng location, một số cách viết có URI trong `proxy_pass` sẽ không có hành vi “cắt prefix” như tưởng tượng. Với **regex location**, Nginx còn có giới hạn về việc dùng URI trong `proxy_pass` vì không xác định được prefix cần thay.

Hãy chọn một chiến lược rõ ràng: route bằng prefix và `proxy_pass`, hoặc rewrite tường minh rồi proxy, và **kiểm tra URI thực tế mà backend nhận**. Nếu không cần regex/capture, nhiều trường hợp chỉ dùng một prefix location với `proxy_pass` là đơn giản hơn.

## 12. Rewrite và chuyển hướng khi triển khai HTTPS

Khi chuyển toàn bộ site từ HTTP sang HTTPS hoặc đổi tên miền, thường không cần regex phức tạp.

Ví dụ ở server HTTP:

```nginx
server {
    listen 80;
    server_name old.example.test;

    return 301 https://new.example.test$request_uri;
}
```

`$request_uri` giữ đường dẫn và query gốc; `return 301` truyền thẳng URL mới, dễ hiểu và dễ kiểm chứng. Điểm HTTPS đích phải được cấu hình chứng chỉ/TLS phù hợp trước khi triển khai.

Với redirect chỉ đổi đường dẫn có capture, `rewrite` có ích:

```nginx
server {
    listen 80;
    server_name old.example.test;

    location ~ ^/docs/([a-z0-9-]+)$ {
        rewrite ^/docs/([a-z0-9-]+)$ https://new.example.test/guides/$1 permanent;
    }
}
```

Request `/docs/nginx?lang=vi` được chuyển về URL đích tương ứng; nên kiểm tra header `Location` để chắc chắn các query arguments được giữ hoặc loại bỏ đúng yêu cầu.

**Cân nhắc phương thức HTTP:** HTTP 301/302 có thể dẫn đến thay đổi phương thức request ở một số client khi theo redirect. Nếu nghiệp vụ yêu cầu bảo toàn phương thức và body, các mã 307/308 có ngữ nghĩa phù hợp hơn, nhưng `rewrite` không cung cấp cờ 307/308. Có thể dùng `return 307 ...;` hoặc `return 308 ...;` khi phiên bản Nginx hỗ trợ và cấu hình thích hợp.

Không tạo redirect host tùy ý bằng `$http_host` hoặc tham số query do client kiểm soát; điều đó có thể tạo open redirect hoặc sinh URL ngoài miền dự định.

## 13. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| URI không thay đổi | Regex không khớp, request không vào đúng `location`, pattern sai hoa/thường | `curl -v`, `nginx -T`, `$uri`, `$request_uri` |
| Phần ID không xuất hiện trong URI mới | Nhóm `(...)` không bắt đúng, sai số `$1`/`$2` | Kiểm tra thứ tự nhóm, anchor, thử mẫu URI cụ thể |
| Query mất ngoài ý muốn | Replacement có dấu `?` cuối hoặc rewrite khác đã đổi args | So `$args` trước/sau, kiểm tra replacement |
| Query bị nhân đôi | Replacement thêm args nhưng Nginx nối thêm args cũ | Dùng dấu `?` cuối khi muốn chặn nối args |
| `last` rồi request vào location lạ | Nginx tìm lại location theo URI mới | So location rules cho URI sau rewrite |
| `break` không nhảy sang location đích | `break` giữ location hiện tại theo thiết kế | Dùng `last` nếu muốn chọn location mới |
| Client không thấy URL đổi | Rewrite nội bộ, không có HTTP 301/302 | Cần `redirect`/`permanent` hoặc `return` |
| HTTP 500 và log nhắc chu kỳ rewrite | URI mới vẫn khớp rule cũ, tạo vòng lặp | Kiểm tra chuỗi URI qua mỗi vòng; sửa pattern/target |
| HTTP 404 sau rewrite | File/handler ở URI mới không tồn tại hoặc sai route | Kiểm tra `try_files`, `root`, location đích |
| HTTP 502/504 sau rewrite proxy | Backend lỗi, timeout hoặc URI gửi upstream sai | Kiểm tra `proxy_pass`, backend, log upstream |
| `nginx -t` lỗi khi regex chứa `{...}` | Parser diễn giải ngoặc nhọn theo cú pháp cấu hình | Đặt regex trong dấu nháy |
| Redirect trỏ sai host hoặc scheme | Thiết lập redirect/Host/proxy/TLS không phù hợp | Đọc `Location` thật, `server_name` và proxy chain |

### 13.1. Xem cấu hình đang được nạp

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -t` kiểm tra cấu hình; `nginx -T` còn in cấu hình đã ghép từ các file include. Khi có nhiều server/location, cần biết request vào **khối nào**, bởi một rewrite trong location không ảnh hưởng tới request được xử lý hoàn toàn ở location khác.

### 13.2. Ghi log URI gốc, URI mới và upstream

Đặt `log_format` trong ngữ cảnh `http`:

```nginx
log_format rewrite_diag
    '$remote_addr "$request" status=$status '
    'request_uri="$request_uri" uri="$uri" args="$args" '
    'upstream="$upstream_addr" upstream_status="$upstream_status"';
```

Khai báo trong `server` muốn theo dõi:

```nginx
access_log /var/log/nginx/rewrite_diag.log rewrite_diag;
```

Với internal rewrite, trong access log cuối request, `$request_uri` cho biết URL gốc, còn `$uri` có thể cho biết URI đã đổi. Nếu backend được gọi, các biến upstream giúp phân biệt lỗi rewrite và lỗi upstream.

Đường dẫn log phải phù hợp hệ điều hành, quyền ghi và môi trường thực tế. Không log tràn lan token, thông tin xác thực hoặc query chứa dữ liệu nhạy cảm ở production.

### 13.3. Rewrite log khi cần phân tích từng bước

Có thể bật logging của rewrite module ở mức cấu hình phù hợp:

```nginx
rewrite_log on;
```

Để xem thông tin rewrite, `error_log` cần được đặt ở mức ghi nhận **notice** hoặc chi tiết hơn tại ngữ cảnh phù hợp, ví dụ ở `server` của môi trường thử nghiệm:

```nginx
error_log /var/log/nginx/error.log notice;
```

Lệnh `rewrite_log on;` được dùng khi cần quan sát việc regex được kiểm tra và URI được rewrite. Khi đã chẩn đoán xong, có thể tắt log bổ sung để tránh làm log quá nhiều. Với traffic lớn, phải cân nhắc tác động tới I/O.

### 13.4. Luôn xem HTTP response trước khi theo redirect

```bash
curl -i -H 'Host: rewrite.test' \
  'http://127.0.0.1:8080/old-redirect?x=1'
```

Nếu muốn theo redirect, dùng thêm `-L`; nhưng nên kiểm tra 301/302 và `Location` ở request đầu trước. Trường hợp HTTPS, `curl -v` còn giúp thấy chặng TLS, hostname và lỗi xác minh chứng chỉ.

## 14. Bài tập tự kiểm tra

### Bài 1 — Hai nhóm bắt

Có cấu hình:

```nginx
rewrite ^/store/([a-z]+)/([0-9]+)$ /catalog/$1/id/$2 last;
```

**Câu hỏi:** request `/store/books/37?ref=mail` được xử lý với URI và query nào?

**Đáp án:** `/catalog/books/id/37?ref=mail`. Nhóm `$1=books`, `$2=37`; query `ref=mail` được giữ mặc định.

### Bài 2 — Thêm tham số mà không giữ query cũ

Yêu cầu: `/old?from=user` chuyển nội bộ sang `/new?from=legacy`, không tạo `from=legacy&from=user`. Viết replacement nào?

**Đáp án:**

```nginx
rewrite ^/old$ /new?from=legacy? last;
```

Dấu hỏi cuối replacement ngăn nối query cũ.

### Bài 3 — Chọn `last` hay `break`

Trong `location /legacy/` có `proxy_pass`. Bạn muốn đổi URI từ `/legacy/x` thành `/api/x` rồi **dùng ngay cấu hình proxy trong location hiện tại**, không chọn location `/api/` khác. Dùng cờ gì?

**Đáp án:** `break`; ví dụ `rewrite ^/legacy/(.*)$ /api/$1 break;`. Nếu dùng `last`, Nginx sẽ tìm lại location cho URI mới, có thể vào location khác hoặc fallback.

### Bài 4 — Nhận diện vòng lặp

Có:

```nginx
location /download/ {
    rewrite ^/download/(.*)$ /download/new/$1 last;
}
```

**Câu hỏi:** tại sao request `/download/file.pdf` có thể trả HTTP 500?

**Đáp án:** URI sau rewrite vẫn nằm dưới prefix `/download/`, khiến request quay lại cùng location, rewrite lặp tiếp và vượt giới hạn vòng lặp nội bộ. Cần chỉnh URI đích hoặc cách xử lý.

### Bài 5 — Nhóm bắt có tên

Có:

```nginx
rewrite ^/docs/(?<lang>vi|en)/(?<slug>[a-z0-9-]+)$ /library/$lang/$slug last;
```

**Câu hỏi:** `/docs/vi/nginx-proxy` thành gì, và `/docs/fr/nginx-proxy` có khớp không?

**Đáp án:** URI đầu thành `/library/vi/nginx-proxy`. URI thứ hai không khớp, vì `fr` không nằm trong `vi|en`.

### Bài 6 — Redirect và URL trên trình duyệt

**Câu hỏi:** khi muốn chuyển site cũ sang domain mới vĩnh viễn để client cập nhật URL, nên dùng internal `rewrite ... last` hay redirect 301?

**Đáp án:** dùng HTTP 301, chẳng hạn `return 301 https://new.example.test$request_uri;` khi chỉ cần đổi host, hoặc `rewrite ... permanent` nếu cần regex capture. `last` chỉ đổi URI Nginx xử lý nội bộ.

### Bài 7 — Regex có lượng từ

Một bạn viết regex `^/old/([0-9]{1,3})$` không đặt nháy và `nginx -t` báo lỗi cú pháp. Làm sao sửa?

**Đáp án:** đặt toàn bộ regex trong dấu nháy: `rewrite "^/old/([0-9]{1,3})$" /new/$1 last;`. Sau đó kiểm tra lại `nginx -t` và thử một vài URI hợp lệ, không hợp lệ.

## 15. Ghi nhớ và tài liệu tham khảo

- `rewrite regex replacement [flag];` khớp **URI hiện tại** bằng regex rồi dựng URI/URL thay thế.
- `(...)` tạo nhóm bắt đánh số và dùng `$1`–`$9`; `(?<name>...)` tạo nhóm có tên và dùng `$name`. Chú ý anchor, escape dấu chấm và thứ tự capture.
- Mặc định query cũ được giữ. Replacement có query mới thường nối query cũ; thêm dấu `?` ở **cuối replacement** để tránh nối.
- `last` tìm lại location cho URI mới; `break` giữ location đang xử lý; `redirect` trả 302; `permanent` trả 301.
- Internal rewrite không tự làm URL trên trình duyệt đổi; HTTP redirect tạo phản hồi yêu cầu client chuyển địa chỉ.
- Khi rewrite trước reverse proxy, kiểm tra cả **URI gửi backend**, quy tắc `proxy_pass` và routing ở location mới.
- Khi chẩn đoán, đối chiếu `$request_uri`, `$uri`, `$args`, `Location` và upstream log thay vì nhìn một mã HTTP duy nhất.

Tài liệu chính thức để kiểm tra chi tiết ngữ nghĩa và phiên bản Nginx:

- [ngx_http_rewrite_module — rewrite](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#rewrite): tham số, các cờ, nối query, thứ tự xử lý và giới hạn vòng lặp.
- [ngx_http_core_module — location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): chọn location dựa trên URI hiện tại.
- [ngx_http_proxy_module — proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): quy tắc gửi URI tới upstream.

Một rewrite đúng phải thỏa cả ba điều: **regex khớp đúng route cần đổi, replacement tạo đúng URI/query và flag dẫn request đến đúng bước xử lý tiếp theo**. Các phép thử `curl` cho URI bình thường, URI có query và URI không khớp là cách đơn giản để xác nhận đủ cả ba.
