# Kiểu MIME, charset và header Content-Type

## 1. Vì sao MIME type và charset quan trọng khi phục vụ nội dung tĩnh?

Nginx có thể gửi cùng một tập tin cho browser, nhưng cách browser xử lý response phụ thuộc vào metadata đi kèm. Một file `index.html` phải được nhận diện là HTML; file CSS cần được nhận diện là stylesheet; JavaScript phải có media type phù hợp; file ảnh, font, JSON và tài liệu tải xuống cũng cần khai báo đúng kiểu.

Nếu Nginx trả nội dung HTML với `Content-Type: text/plain`, browser có thể hiển thị mã nguồn thay vì dựng trang. Nếu trả CSS hoặc JavaScript với kiểu sai và bật `X-Content-Type-Options: nosniff`, browser có thể chặn tài nguyên. Nếu byte tiếng Việt được lưu ở UTF-8 nhưng response khai charset khác, ký tự có thể bị lỗi hiển thị.

```mermaid
flowchart LR
    F["File trên đĩa<br/>.html / .css / .js / .png"]
    N["Nginx HTTP module<br/>types + default_type"]
    H["HTTP response<br/>Content-Type"]
    C["Browser / client<br/>diễn giải representation"]
    F --> N --> H --> C
    CS["Charset module<br/>charset / charset_types"]
    CS --> H
    S["Security header<br/>X-Content-Type-Options: nosniff"]
    S --> H
```

Nginx thường suy ra media type từ **phần mở rộng tên file** bằng bảng `types` được nạp từ `mime.types`. Directive `charset` có thể thêm tham số charset vào `Content-Type` và, khi được cấu hình nguồn/đích phù hợp, chuyển đổi một số bảng mã văn bản. Header `X-Content-Type-Options: nosniff` yêu cầu browser tôn trọng kiểu đã khai báo trong những ngữ cảnh được chuẩn trình duyệt quy định.

Bài thuộc chương **Nội dung tĩnh** của module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

**Mục tiêu học tập:**

- Giải thích MIME type/media type, charset và `Content-Type`.
- Cấu hình Nginx ánh xạ phần mở rộng bằng `types` và file `mime.types`.
- Chọn `default_type` phù hợp khi không có mapping.
- Thêm charset UTF-8 cho các loại nội dung văn bản và hiểu giới hạn chuyển đổi của charset module.
- Bảo vệ response bằng `X-Content-Type-Options: nosniff`.
- Kiểm tra header và byte thực tế bằng `curl`, browser DevTools và công cụ hệ thống.

## 2. MIME type (media type) là gì?

MIME type là tên gọi phổ biến của **media type** trong HTTP. Media type mô tả định dạng dữ liệu và cách client nên xử lý representation nhận được.

Cấu trúc tổng quát:

```text
type/subtype
```

Ví dụ:

- `text/html`: tài liệu HTML.
- `text/css`: stylesheet CSS.
- `text/javascript`: JavaScript.
- `application/json`: dữ liệu JSON.
- `image/svg+xml`: ảnh vector SVG.
- `image/png`: ảnh PNG.
- `application/pdf`: tài liệu PDF.
- `application/octet-stream`: dữ liệu nhị phân tổng quát.

Media type có thể có tham số sau dấu chấm phẩy. Ví dụ:

```http
Content-Type: text/html; charset=utf-8
```

Trong ví dụ này, `text/html` là media type và `charset=utf-8` là tham số cho biết bảng mã ký tự của representation văn bản.

Tên type/subtype không phân biệt chữ hoa và chữ thường theo cú pháp HTTP. Thực tế nên dùng dạng chữ thường thống nhất để dễ đọc log và cấu hình.

### MIME type không được xác định chỉ bởi nội dung file

Nginx phục vụ static file thường tra phần mở rộng, chẳng hạn `.css`, `.svg` hoặc `.pdf`, trong bảng mapping. Nó không đọc mọi file để phân tích magic bytes rồi tự đoán định dạng. Vì vậy:

- Đổi tên `malware.txt` thành `photo.png` không biến byte bên trong thành ảnh PNG.
- File có phần mở rộng không đúng có thể được gửi với Content-Type không đúng.
- Một extension không có trong bảng `types` sẽ dùng `default_type`.
- Với nội dung do người dùng tải lên, cần xác minh định dạng và chính sách lưu trữ ở ứng dụng; không tin tên file client gửi.

MIME type là metadata mô tả nội dung, không phải bằng chứng rằng nội dung thực sự an toàn hoặc đúng định dạng.

## 3. Content-Type trong HTTP response

Header `Content-Type` mô tả media type của representation được gửi trong response. Browser dùng nó để quyết định cách diễn giải nội dung, trong phạm vi ngữ nghĩa của request và các chính sách trình duyệt.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/css; charset=utf-8
Content-Length: 2480

body { font-family: sans-serif; }
```

Với static file, Nginx tạo Content-Type dựa trên mapping extension và cấu hình charset. Khi reverse proxy tới backend, backend thường tạo Content-Type của response; Nginx chuyển tiếp header đó trừ khi cấu hình xử lý/ẩn/thay đổi header tương ứng.

### Accept và Content-Type trả lời hai câu hỏi khác nhau

| Header | Hướng | Ý nghĩa |
| --- | --- | --- |
| `Accept` | Client → server | Client có thể xử lý những media type nào hoặc ưu tiên loại nào |
| `Content-Type` | Server → client | Representation trong response hiện tại thuộc media type nào |
| `Content-Encoding` | Server → client | Content coding nào đã được áp dụng, ví dụ `gzip` |
| `Content-Disposition` | Server → client | Gợi ý hiển thị inline hay tải xuống dưới dạng attachment |

Ví dụ client gửi `Accept: application/json` không có nghĩa Nginx sẽ tự biến file HTML thành JSON. Nginx cần có cấu hình/content negotiation phù hợp hoặc ứng dụng phải chọn representation tương ứng. `Content-Type` mô tả body thực tế được gửi.

### Content-Type khác Content-Encoding

Giả sử server gửi file JavaScript đã nén gzip:

```http
Content-Type: text/javascript
Content-Encoding: gzip
```

`Content-Type` vẫn mô tả JavaScript. `Content-Encoding` cho client biết cần giải nén gzip để thu được representation có media type đó. Nén không làm thay đổi loại MIME gốc.

Không dùng `Content-Type: gzip` để thay thế `Content-Encoding: gzip`. Cũng không nhầm `Content-Encoding` với `Transfer-Encoding`, vốn liên quan cách truyền message ở HTTP/1.1.

### Một response chỉ nên có một Content-Type nhất quán

Không tạo nhiều header `Content-Type` mâu thuẫn cho cùng một response. Nhiều giá trị Content-Type có thể khiến các client xử lý không đồng nhất và tạo vấn đề tương thích/bảo mật. Với static file, hãy để `types`, `default_type` và charset module sinh header phù hợp; không thêm một `Content-Type` thứ hai bằng `add_header`.

## 4. Các media type thường gặp cho nội dung tĩnh

Bảng dưới là những mapping thường thấy. File `mime.types` được cài cùng Nginx có thể khác nhau theo phiên bản/package; hãy kiểm tra response thực tế thay vì giả định mọi hệ thống có cùng danh sách.

| Phần mở rộng | Media type thường dùng | Ghi chú |
| --- | --- | --- |
| `.html`, `.htm` | `text/html` | Tài liệu HTML |
| `.css` | `text/css` | Stylesheet |
| `.js`, `.mjs` | `text/javascript` | JavaScript; `.mjs` thường biểu thị module |
| `.txt` | `text/plain` | Văn bản thuần |
| `.xml` | `application/xml` | XML |
| `.json` | `application/json` | JSON; nội dung trao đổi liên hệ thống dùng UTF-8 |
| `.svg` | `image/svg+xml` | SVG là định dạng XML-based |
| `.png` | `image/png` | Ảnh PNG |
| `.jpg`, `.jpeg` | `image/jpeg` | Ảnh JPEG |
| `.gif` | `image/gif` | Ảnh GIF |
| `.webp` | `image/webp` | Ảnh WebP |
| `.ico` | `image/vnd.microsoft.icon` | Icon |
| `.pdf` | `application/pdf` | PDF |
| `.wasm` | `application/wasm` | WebAssembly |
| `.woff2` | `font/woff2` | Web font |
| `.mp4` | `video/mp4` | Video MP4 |
| `.mp3` | `audio/mpeg` | Audio MPEG |
| `.bin` | `application/octet-stream` | Dữ liệu nhị phân tổng quát |

### Lưu ý riêng về JavaScript

RFC 9239 xác định `text/javascript` là media type JavaScript hiện hành; `application/javascript` là alias cũ đã được đánh dấu obsolete trong registry. Nhiều file `mime.types` của hệ điều hành vẫn có thể chứa mapping cũ vì lý do tương thích.

Khi cần chuẩn hóa mapping, kiểm tra file `mime.types` của package và response header. Không thêm một `types {}` nhỏ ở cấp `http` hoặc `server` chỉ để đổi `.js`, vì directive `types` ở cấp con có thể thay bảng mapping kế thừa cho phạm vi đó. Nếu chỉ muốn điều chỉnh JavaScript, có thể tạo location chuyên biệt chỉ khớp `.js`/`.mjs`:

```nginx
location ~* \.(?:js|mjs)$ {
    types {
        text/javascript js mjs;
    }
}
```

Location này chỉ phục vụ JavaScript nên bảng mapping hẹp không ảnh hưởng các extension khác. Với cấu hình thật, kiểm tra thứ tự và độ ưu tiên `location` để bảo đảm request JavaScript thực sự đi vào location này.

## 5. Nginx ánh xạ extension bằng types và mime.types

Directive `types` thuộc HTTP core module, có thể dùng trong `http`, `server` và `location`. Nó ánh xạ phần mở rộng tên file tới MIME type của response. Phần mở rộng được so khớp không phân biệt hoa/thường.

Ví dụ:

```nginx
http {
    types {
        text/html       html htm;
        text/css        css;
        text/javascript js mjs;
        application/json json;
        image/svg+xml   svg;
        image/png       png;
        image/jpeg      jpg jpeg;
        application/pdf pdf;
    }
}
```

Một media type có thể được ánh xạ tới nhiều extension. Ví dụ `image/jpeg jpg jpeg;` áp dụng cho cả `.jpg` và `.jpeg`.

Trong thực tế không cần tự duy trì toàn bộ danh sách MIME type. Nginx phân phối file `mime.types` có sẵn với một bảng mapping khá đầy đủ. Cấu hình phổ biến:

```nginx
http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    # server blocks...
}
```

Đường dẫn `mime.types` phụ thuộc hệ điều hành và package. Một số bản cài đặt dùng `conf/mime.types` tương đối với prefix Nginx; hãy tìm đúng file được package cài và tránh include trùng lặp nếu cấu hình chính đã nạp file đó.

### Quy tắc kế thừa của types

Nếu không khai báo `types` ở cấp hiện tại, mapping từ cấp trên được kế thừa. Khi định nghĩa một `types {}` mới trong `server` hoặc `location`, không giả định Nginx tự ghép từng dòng với toàn bộ mapping của cấp cha. Một bảng hẹp ở cấp con có thể làm các extension khác rơi về `default_type` trong phạm vi đó.

Vì vậy:

- Nạp bảng `mime.types` đầy đủ ở cấp `http` cho phần lớn static files.
- Chỉ dùng `types {}` hẹp trong location có phạm vi file rõ ràng.
- Nếu cần thay đổi bảng MIME toàn site, quản lý một file mapping đầy đủ và kiểm tra toàn bộ response sau khi đổi.

### types_hash_max_size và types_hash_bucket_size

Nginx lưu mapping trong hash table. Hai directive này điều chỉnh kích thước hash table:

```nginx
http {
    types_hash_max_size 2048;
    types_hash_bucket_size 128;

    include /etc/nginx/mime.types;
}
```

Chỉ tăng các giá trị này khi Nginx báo warning về kích thước types hash hoặc bảng mapping thực sự lớn. Chúng không sửa MIME mapping sai và không cần được tăng mặc định cho mọi website.

## 6. default_type: xử lý extension chưa có mapping

Khi extension không được khai báo trong `types`, Nginx sử dụng `default_type`. Giá trị mặc định theo tài liệu Nginx là `text/plain`; nhiều cấu hình static site chọn `application/octet-stream` để coi file không nhận diện là dữ liệu nhị phân tổng quát.

Ví dụ:

```nginx
http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    server {
        listen 8080;
        server_name _;
        root /srv/www/public;
    }
}
```

Nếu request tới `/assets/unknown.data` và extension `.data` không có mapping, response sẽ dùng `application/octet-stream`.

### default_type không thay thế mapping cụ thể

Khi `.css` đã map thành `text/css`, Nginx vẫn trả `text/css`; `default_type` chỉ là giá trị dự phòng khi không có MIME mapping áp dụng.

Không đặt toàn bộ static site thành `default_type text/html;`. Khi đó ảnh, CSS, JavaScript và file download có thể bị gắn sai Content-Type.

### Ép một thư mục tải xuống thành binary

Có trường hợp muốn tất cả file trong một location được gửi như binary, bất kể extension:

```nginx
location /download/ {
    types { }
    default_type application/octet-stream;
    add_header Content-Disposition "attachment";
}
```

`types { }` rỗng vô hiệu hóa mapping extension trong location này; `default_type` sẽ áp dụng cho các file được phục vụ tại đó. `Content-Disposition: attachment` gợi ý client tải file xuống thay vì hiển thị inline. Hai cơ chế có vai trò khác nhau: Content-Type mô tả kiểu dữ liệu, Content-Disposition gợi ý cách trình bày.

Chỉ dùng kiểu ép này cho endpoint download đã xác định. Không áp dụng cho toàn bộ `/assets/`, vì browser cần MIME type chính xác để tải CSS, JavaScript, font và hình ảnh.

## 7. Charset và mã hóa ký tự

Charset mô tả cách ánh xạ byte trong representation văn bản thành ký tự. UTF-8 là lựa chọn phổ biến cho HTML, CSS, JavaScript, XML và dữ liệu văn bản hiện đại.

Cần phân biệt:

- **Media type:** dữ liệu là HTML, CSS, JavaScript, JSON hay XML?
- **Charset:** byte văn bản được mã hóa theo bảng mã nào?
- **Content-Encoding:** representation đã được nén/biến đổi như gzip hay br chưa?

Ví dụ `text/html; charset=utf-8` mô tả HTML có byte văn bản UTF-8. JSON trao đổi giữa các hệ thống phải dùng UTF-8 theo RFC 8259; media type `application/json` không định nghĩa tham số `charset`. Vì vậy không cần ép `charset=utf-8` vào Content-Type của JSON.

### Đảm bảo byte thực tế và metadata thống nhất

Với HTML tiếng Việt, nên đồng bộ cả ba phần:

1. File được lưu thành UTF-8.
2. HTTP response khai `Content-Type: text/html; charset=utf-8`.
3. Tài liệu HTML có `<meta charset="utf-8">` ở đầu phần head.

Meta charset trong HTML không thay thế việc cấu hình response header. Với static assets khác, hãy xác nhận byte thực tế của file và media type tương ứng. Chỉ thêm charset khi representation là văn bản phù hợp.

Không thể sửa một file đã lưu sai bảng mã chỉ bằng cách thêm `charset utf-8;` vào Nginx. Khi byte nguồn không phải UTF-8, hãy xác định encoding nguồn và chuyển đổi file tại bước build/deploy hoặc cấu hình chuyển đổi có chủ đích.

## 8. Cấu hình charset và charset_types trong Nginx

`ngx_http_charset_module` có nhiệm vụ thêm charset vào `Content-Type` response và, khi cấu hình nguồn/đích phù hợp, chuyển đổi nội dung từ charset này sang charset khác.

Directive cơ bản:

```nginx
server {
    charset utf-8;
}
```

`charset` mặc định là `off`. Khi đặt `charset utf-8;`, Nginx thêm tham số `charset=utf-8` vào Content-Type của các response được charset module xử lý.

Tuy nhiên, module không áp dụng cho mọi MIME type. `charset_types` xác định những media type được xử lý ngoài `text/html`.

Danh sách mặc định của Nginx gồm:

- `text/html`
- `text/xml`
- `text/plain`
- `text/vnd.wap.wml`
- `application/javascript`
- `application/rss+xml`

Nếu site dùng `text/css`, `text/javascript` hoặc `application/xml`, cần xem danh sách mặc định và bổ sung kiểu cần thiết. Ví dụ:

```nginx
http {
    charset utf-8;
    charset_types
        text/html
        text/css
        text/plain
        text/javascript
        application/xml
        image/svg+xml;
}
```

Giá trị đặc biệt `*` có thể khớp mọi MIME type. Không nên dùng `charset_types *;` cho toàn site vì ảnh, font, PDF và dữ liệu nhị phân không phải văn bản cần charset.

**Không thêm `application/json` chỉ để ép `charset=utf-8`.** JSON trao đổi liên hệ thống đã phải dùng UTF-8 theo RFC 8259; media type `application/json` không định nghĩa tham số charset. Để JSON đúng UTF-8, hãy tạo file JSON đúng byte encoding và giữ Content-Type là `application/json`.

### Charset không tự động chuyển mọi encoding sang UTF-8

`charset utf-8;` có thể chỉ bổ sung metadata charset. Việc chuyển đổi byte cần biết charset nguồn bằng `source_charset` và có bảng chuyển đổi phù hợp.

Ví dụ file nguồn là Windows-1251, muốn gửi UTF-8:

```nginx
location /legacy/ {
    charset utf-8;
    source_charset windows-1251;
}
```

Trong cấu hình này, Nginx biết nguồn là Windows-1251 và đích là UTF-8 nên có thể chuyển đổi nếu module có bảng chuyển đổi tương ứng. Với nội dung mới, cách bền vững hơn thường là chuẩn hóa file về UTF-8 tại build/deploy và không cần runtime conversion.

### Các directive source_charset, override_charset và charset_map

- `source_charset`: khai báo charset nguồn của response. Nếu khác charset đích được đặt bằng `charset`, Nginx thực hiện chuyển đổi khi có bảng phù hợp.
- `override_charset`: mặc định `off`; điều khiển việc chuyển đổi response nhận từ upstream/FastCGI/uwsgi/SCGI/gRPC khi response đó đã có charset trong Content-Type. Khi bật, charset trong response nhận được được dùng làm charset nguồn.
- `charset_map`: định nghĩa bảng ánh xạ mã ký tự giữa hai charset.

Ví dụ bảng chuyển đổi:

```nginx
http {
    charset_map koi8-r utf-8 {
        C0 D18E;
        C1 D0B0;
        # Bảng đầy đủ cần có các mapping còn lại.
    }
}
```

Đây chỉ là minh họa cú pháp, không phải bảng chuyển đổi đầy đủ. Không tự tạo một bảng vài ký tự rồi coi đã chuyển đổi chính xác toàn bộ ngôn ngữ. Khi thiếu mapping, Nginx có quy tắc thay thế ký tự; dữ liệu có thể bị mất.

Giới hạn quan trọng của charset module:

- Chuyển đổi theo một chiều từ server tới client.
- Hỗ trợ chuyển đổi giữa các charset một byte và giữa charset một byte với UTF-8.
- Không phải bộ chuyển đổi tổng quát cho mọi encoding.
- Không dùng để sửa dữ liệu nhị phân hoặc file nguồn có encoding không xác định.

Nếu upstream đã trả `Content-Type` kèm charset, cần kiểm tra `override_charset` trước khi kỳ vọng Nginx chuyển đổi. Đừng thay đổi charset metadata mà không chuyển đổi byte tương ứng; làm vậy khiến client đọc sai nội dung.

## 9. Content-Type, charset và header bảo mật

Nginx tự tạo Content-Type cho static files từ bảng MIME. Charset module có thể thêm tham số charset cho những loại nội dung được chọn. Vì vậy không nên thêm header trùng lặp bằng `add_header Content-Type ...;`.

Ví dụ cấu hình header bảo vệ MIME sniffing:

```nginx
server {
    listen 8080;
    server_name static.example.test;
    root /srv/www/public;

    add_header X-Content-Type-Options nosniff always;
}
```

`X-Content-Type-Options: nosniff` yêu cầu browser không tự đoán lại kiểu MIME trong các ngữ cảnh được quy định. Với script và stylesheet, browser có thể chặn tải khi media type không phù hợp. Header này giúp giảm rủi ro khi file do người dùng tải lên hoặc file có extension/Content-Type không đúng.

**nosniff không sửa MIME type sai.** Nếu file JavaScript được trả về dưới dạng `text/plain`, bật nosniff có thể làm browser chặn script; cần sửa mapping để trả đúng `text/javascript`. Hãy cấu hình đúng MIME trước, sau đó dùng nosniff làm lớp bảo vệ.

### Quy tắc kế thừa add_header

Theo quy tắc mặc định, các `add_header` ở cấp cha chỉ được kế thừa nếu cấp con không khai báo `add_header` nào. Ví dụ một location tự thêm `Cache-Control` có thể làm mất header `X-Content-Type-Options` khai ở server.

Cách an toàn là lặp lại header bảo mật trong location có khai báo header riêng:

```nginx
server {
    add_header X-Content-Type-Options nosniff always;

    location /assets/ {
        add_header X-Content-Type-Options nosniff always;
        add_header Cache-Control "public, max-age=31536000, immutable";
    }
}
```

Nginx từ phiên bản 1.29.3 có directive `add_header_inherit` để điều chỉnh quy tắc kế thừa; tham số `merge` cho phép ghép các header từ cấp cha và cấp con. Nếu triển khai nhiều phiên bản Nginx, hãy kiểm tra phiên bản trước khi dùng. Không giả định cấu hình trên phiên bản cũ hiểu directive mới.

### Khi nào dùng Content-Disposition?

`Content-Disposition: attachment` gợi ý browser tải response xuống. Nó thường được dùng cùng `application/octet-stream` cho download generic, nhưng không phải header thay thế Content-Type.

Với file do người dùng tải lên, cân nhắc phục vụ từ hostname riêng, dùng Content-Type phù hợp hoặc octet-stream, đặt `X-Content-Type-Options: nosniff` và `Content-Disposition: attachment` khi phù hợp. Không cho rằng đổi đuôi file hoặc thêm attachment tự nó làm nội dung an toàn.

## 10. Cấu hình mẫu cho static site

Ví dụ sau nạp bảng MIME chuẩn, chọn kiểu dự phòng là binary, thêm charset UTF-8 cho các loại văn bản cần thiết và bật header nosniff.

```nginx
http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    charset utf-8;
    charset_types
        text/html
        text/css
        text/plain
        text/javascript
        application/javascript
        application/xml
        image/svg+xml;

    server {
        listen 127.0.0.1:8080;
        server_name static.example.test;
        root /srv/www/public;

        add_header X-Content-Type-Options nosniff always;

        location / {
            try_files $uri =404;
        }

        location /download/ {
            types { }
            default_type application/octet-stream;

            # Location có add_header riêng nên khai lại header bảo mật.
            add_header X-Content-Type-Options nosniff always;
            add_header Content-Disposition "attachment";
        }
    }
}
```

Giải thích:

- `include /etc/nginx/mime.types;` nạp mapping extension → media type. Điều chỉnh đường dẫn theo package.
- `default_type application/octet-stream;` dùng cho extension không có mapping.
- `charset utf-8;` thêm charset UTF-8 cho các response thuộc nhóm được charset module xử lý.
- `charset_types` liệt kê loại văn bản cần xử lý. Có cả `application/javascript` để tương thích các bảng mime.types cũ có thể dùng alias này cho file JS.
- `X-Content-Type-Options nosniff always` bật bảo vệ MIME sniffing cho cả các response lỗi.
- `try_files $uri =404;` chỉ phục vụ file tồn tại, trả 404 khi không tìm thấy.
- `types { }` trong `/download/` tắt mapping extension cho riêng location đó; `default_type` trở thành kiểu response dự phòng cho các file tại đây.
- `Content-Disposition: attachment` gợi ý tải xuống. Header này không thay thế MIME type.

Trong một hệ thống đã có `http {}`, hãy tích hợp các directive vào context phù hợp thay vì tạo một khối `http` thứ hai. Không include lại `mime.types` nếu cấu hình hiện tại đã nạp file đó.

## 11. Lab: kiểm tra MIME type và charset bằng Nginx

Lab dùng Nginx phục vụ file trên loopback, để người học quan sát chính xác response header và nội dung. Các lệnh bên dưới dùng Linux shell; nếu chạy Nginx trong container, thay đường dẫn file và service command theo môi trường.

### Bước 1 — tạo cây thư mục và file thử nghiệm

```bash
sudo mkdir -p /srv/mime-lab/public/download

sudo tee /srv/mime-lab/public/index.html >/dev/null <<'EOF'
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>MIME và charset lab</title>
  <link rel="stylesheet" href="/style.css">
</head>
<body>
  <h1>Xin chào Việt Nam</h1>
  <p>Kiểm tra Content-Type và UTF-8.</p>
  <script src="/app.js"></script>
</body>
</html>
EOF

sudo tee /srv/mime-lab/public/style.css >/dev/null <<'EOF'
body { font-family: sans-serif; }
h1 { color: navy; }
EOF

sudo tee /srv/mime-lab/public/app.js >/dev/null <<'EOF'
console.log("Xin chào từ JavaScript");
EOF

sudo tee /srv/mime-lab/public/data.json >/dev/null <<'EOF'
{"message":"Xin chào","encoding":"UTF-8"}
EOF

sudo tee /srv/mime-lab/public/logo.svg >/dev/null <<'EOF'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 40">
  <rect width="100" height="40" fill="#245"/>
  <text x="10" y="27" fill="white">SVG</text>
</svg>
EOF

sudo tee /srv/mime-lab/public/unknown.data >/dev/null <<'EOF'
This extension has no MIME mapping in the lab.
EOF

sudo tee /srv/mime-lab/public/download/readme.txt >/dev/null <<'EOF'
This file is served as a generic binary download in this lab.
EOF
```

Nếu tạo file bằng công cụ editor, lưu HTML, CSS, JavaScript, JSON và SVG dưới dạng UTF-8. Tránh chuyển file sang encoding khác khi copy giữa Windows và Linux.

### Bước 2 — cấu hình server lab

Thêm cấu hình sau vào site Nginx được include. Đặt `server` đúng trong `http` context; không tạo thêm một `http {}` nếu file chính đã có. Khối `http` cấp trên phải nạp `mime.types` và đặt `default_type application/octet-stream;` như ví dụ ở phần cấu hình mẫu; nếu chưa có, thêm hai directive đó một lần trong `http` context.

```nginx
server {
    listen 127.0.0.1:8080;
    server_name localhost;

    root /srv/mime-lab/public;

    charset utf-8;
    charset_types
        text/html
        text/css
        text/plain
        text/javascript
        application/javascript
        image/svg+xml;

    add_header X-Content-Type-Options nosniff always;

    location / {
        try_files $uri =404;
    }

    location /download/ {
        types { }
        default_type application/octet-stream;

        add_header X-Content-Type-Options nosniff always;
        add_header Content-Disposition "attachment";
    }
}
```

Đảm bảo port 8080 chưa được process khác sử dụng. Listener chỉ bind `127.0.0.1` để lab không mở ra interface mạng ngoài.

### Bước 3 — kiểm tra cấu hình và reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
```

Nếu Nginx không chạy bằng systemd, dùng cơ chế reload của package/container. Chỉ reload khi `nginx -t` thành công.

### Bước 4 — kiểm tra response header

Dùng `curl` để xem header mà không tải body ra terminal:

```bash
curl -sS -D - -o /dev/null http://127.0.0.1:8080/index.html
curl -sS -D - -o /dev/null http://127.0.0.1:8080/style.css
curl -sS -D - -o /dev/null http://127.0.0.1:8080/app.js
curl -sS -D - -o /dev/null http://127.0.0.1:8080/data.json
curl -sS -D - -o /dev/null http://127.0.0.1:8080/logo.svg
curl -sS -D - -o /dev/null http://127.0.0.1:8080/unknown.data
curl -sS -D - -o /dev/null http://127.0.0.1:8080/download/readme.txt
```

Kết quả mong đợi:

| URL | Content-Type dự kiến | Header đáng chú ý |
| --- | --- | --- |
| `/index.html` | `text/html; charset=utf-8` | `X-Content-Type-Options: nosniff` |
| `/style.css` | `text/css; charset=utf-8` | `nosniff` |
| `/app.js` | `text/javascript; charset=utf-8` hoặc alias tương thích kèm charset từ mime.types | Kiểm tra mapping thực tế của package |
| `/data.json` | `application/json` | Không cần tham số charset |
| `/logo.svg` | `image/svg+xml; charset=utf-8` nếu charset_types áp dụng | `nosniff` |
| `/unknown.data` | `application/octet-stream` | Kiểu dự phòng |
| `/download/readme.txt` | `application/octet-stream` | `Content-Disposition: attachment` |

Nếu package map `.js` thành `application/javascript`, response có thể là `application/javascript; charset=utf-8` vì cấu hình lab thêm alias cũ vào `charset_types`. Nếu đã chuẩn hóa mapping thành `text/javascript`, response dùng media type hiện hành đó.

### Bước 5 — xác minh byte của file

Header chỉ mô tả representation; hãy kiểm tra file nguồn thực tế:

```bash
file -bi /srv/mime-lab/public/index.html
xxd -g 1 -l 80 /srv/mime-lab/public/index.html
iconv -f UTF-8 -t UTF-8 /srv/mime-lab/public/index.html >/dev/null
```

- `file -bi` đưa ra nhận định MIME/charset dựa trên nội dung; đây là công cụ nhận diện, không phải nguồn metadata HTTP.
- `xxd` hiển thị byte đầu file để có thể quan sát BOM hoặc byte UTF-8.
- `iconv` với cùng encoding có thể giúp phát hiện byte UTF-8 không hợp lệ; nếu lệnh báo lỗi, cần kiểm tra file nguồn.

Với browser, mở Developer Tools → Network → chọn file → Headers để so sánh Content-Type, charset, status và URL thực tế. Tab Response/Preview giúp kiểm tra browser có nhận đúng nội dung hay không.

### Bước 6 — kiểm tra download và lỗi 404

```bash
curl -sS -D - -o /dev/null http://127.0.0.1:8080/download/readme.txt
curl -sS -D - -o /dev/null http://127.0.0.1:8080/not-found.js
```

File trong `/download/` phải có `Content-Disposition: attachment` và Content-Type generic. File không tồn tại phải trả 404. Kiểm tra header trên cả response thành công và response lỗi để xác nhận `always` có tác dụng.

**Kết thúc lab:** bỏ site thử nghiệm hoặc tắt listener 8080 nếu không còn dùng. Không để thư mục lab hay endpoint download thử nghiệm public trên máy production.

## 12. Chẩn đoán lỗi MIME type và charset

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Browser hiển thị HTML như văn bản | Content-Type bị map thành `text/plain` hoặc `application/octet-stream` | Kiểm tra response header; sửa mapping extension và `mime.types` |
| CSS không được áp dụng khi bật nosniff | CSS trả sai MIME type, ví dụ `text/plain` | Đảm bảo `.css` trả `text/css`; kiểm tra DevTools Console/Network |
| JavaScript bị browser chặn | MIME type không phải JavaScript type được browser chấp nhận | Kiểm tra `.js`/`.mjs`, mapping trong `mime.types` và `Content-Type` |
| Tiếng Việt thành ký tự lỗi | Byte nguồn và charset header không thống nhất | Kiểm tra encoding thật bằng `file`, `xxd`, `iconv`; chuẩn hóa file UTF-8 |
| Thêm `charset utf-8` nhưng nội dung vẫn lỗi | Charset chỉ thêm metadata, nguồn không phải UTF-8 hoặc cần conversion | Xác định source charset; dùng `source_charset` khi conversion được hỗ trợ hoặc chuyển file tại build |
| CSS/JS không có charset như mong đợi | MIME type chưa nằm trong `charset_types` | Kiểm tra danh sách mặc định và khai báo loại văn bản cần xử lý |
| JSON trả `application/octet-stream` | `.json` chưa có mapping trong bảng `types` | Nạp `mime.types` hoặc thêm mapping JSON đúng phạm vi |
| Tất cả file trong một location thành octet-stream | `types { }` ở location đã tắt bảng mapping kế thừa | Chỉ dùng `types { }` cho endpoint download có chủ đích |
| Một số file đổi MIME sau khi thêm `types { }` | Bảng `types` ở cấp con thay mapping kế thừa trong phạm vi đó | Đưa mapping đầy đủ lên cấp phù hợp hoặc giới hạn location chỉ khớp extension cần thay |
| Response có hai giá trị Content-Type | Dùng `add_header Content-Type` cùng với header do Nginx/upstream tạo | Bỏ header thủ công; dùng `types`, `default_type`, `charset` |
| Header nosniff biến mất trong một location | Location khai báo `add_header` riêng nên không kế thừa header ở server theo quy tắc mặc định | Lặp lại header bảo mật hoặc dùng `add_header_inherit merge` trên phiên bản hỗ trợ |
| `unknown directive "charset"` | Charset module không có trong binary hoặc chưa được nạp | Kiểm tra `nginx -V`, package/module và build flags |
| Static file trả 404 | Sai `root`/`alias`, URI path hoặc file không tồn tại | Dùng `nginx -T`, kiểm tra đường dẫn file và quyền đọc |
| `application/javascript` xuất hiện thay cho `text/javascript` | File `mime.types` của package còn mapping legacy | Kiểm tra RFC 9239 và điều chỉnh mapping có kiểm soát nếu cần |
| `charset` bị thêm vào ảnh/font/PDF | Dùng `charset_types *;` hoặc liệt kê MIME binary | Chỉ liệt kê media type văn bản cần charset |
| File tải xuống được render inline | Chỉ đặt `application/octet-stream` hoặc Content-Disposition chưa phù hợp | Kiểm tra cả Content-Type và `Content-Disposition: attachment` |

### Trình tự khoanh vùng

1. Xác nhận status code và URL có trỏ đúng file.
2. Xem chính xác response header bằng `curl -D -` hoặc browser DevTools.
3. Kiểm tra mapping extension trong `mime.types` và `types` ở mọi cấp context.
4. Kiểm tra `default_type` nếu extension không có mapping.
5. Với lỗi ký tự, xác minh byte nguồn trước khi đổi charset header.
6. Nếu response đến từ upstream, kiểm tra Content-Type upstream gửi và cấu hình charset/override ở Nginx.
7. Chạy `nginx -t`, reload và kiểm tra lại response sau thay đổi.

Đừng sửa đồng thời MIME mapping, charset và Content-Encoding khi chưa xác định lớp gây lỗi. Mỗi lớp mô tả một thuộc tính khác nhau của representation.

## 13. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1.** File `style.css` được Nginx trả về với `Content-Type: text/plain`. Browser có thể xử lý stylesheet đúng không?

*Gợi ý:* Không nên kỳ vọng như vậy. Sửa mapping `.css` thành `text/css`; khi bật nosniff, browser có thể chặn stylesheet có MIME không hợp lệ.

**Bài 2.** `Content-Type: text/html; charset=utf-8` cho biết hai điều gì?

*Gợi ý:* Representation là HTML và byte văn bản được khai báo theo UTF-8.

**Bài 3.** `Content-Encoding: gzip` có thay thế `Content-Type` không?

*Gợi ý:* Không. Content-Type mô tả định dạng representation; Content-Encoding mô tả phép nén/biến đổi cần giải mã.

**Bài 4.** Một file `.unknown` không có mapping sẽ dùng loại nào?

*Gợi ý:* Nginx dùng `default_type`; giá trị mặc định là `text/plain` nếu cấu hình không thay đổi.

**Bài 5.** Vì sao không nên đặt `default_type text/html;` cho toàn bộ static site?

*Gợi ý:* Ảnh, CSS, JavaScript, font và file nhị phân sẽ bị gắn sai media type.

**Bài 6.** Nginx có thể tự sửa byte Windows-1252 thành UTF-8 chỉ bằng `charset utf-8;` không?

*Gợi ý:* Không. Cần khai báo charset nguồn và bảng chuyển đổi được hỗ trợ, hoặc chuyển file tại build/deploy.

**Bài 7.** Tại sao không cần thêm `charset=utf-8` vào `application/json`?

*Gợi ý:* JSON trao đổi giữa các hệ thống phải dùng UTF-8 theo RFC 8259; media type `application/json` không định nghĩa tham số charset.

**Bài 8.** Khi bật `X-Content-Type-Options: nosniff`, file JavaScript trả về `text/plain` có thể ra sao?

*Gợi ý:* Browser có thể chặn script vì MIME type không đúng. Cần sửa Content-Type, không tắt nosniff để che mapping sai.

**Bài 9.** Một location có `types { }` và `default_type application/octet-stream;`. Điều gì xảy ra với file `.txt` trong location đó?

*Gợi ý:* Mapping extension bị vô hiệu hóa ở location; response dùng `application/octet-stream`.

**Bài 10.** Vì sao `add_header Content-Type text/html;` không phải cách tốt để sửa MIME mapping?

*Gợi ý:* Nginx đã tự tạo Content-Type từ types/default_type hoặc upstream. Thêm header thủ công có thể tạo giá trị trùng/mâu thuẫn; hãy sửa mapping gốc.

**Bài 11.** Server khai `charset utf-8;` nhưng CSS không có charset. Cần kiểm tra directive nào?

*Gợi ý:* Kiểm tra `charset_types`; `text/css` có thể cần được liệt kê rõ.

**Bài 12.** Vì sao header nosniff có thể biến mất ở location dù đã khai ở server?

*Gợi ý:* Theo quy tắc kế thừa mặc định, location có `add_header` riêng sẽ không kế thừa các add_header từ cấp cha. Lặp lại header bảo mật hoặc dùng `add_header_inherit merge` ở phiên bản hỗ trợ.

**Bài 13.** File `.js` được trả `application/javascript`. Có phải chắc chắn Nginx bị lỗi?

*Gợi ý:* Không nhất thiết; đây là alias legacy vẫn có thể gặp trong mime.types cũ. RFC 9239 hiện ưu tiên `text/javascript`; kiểm tra phiên bản mapping và chuẩn hóa có kiểm soát.

**Bài 14.** `file -bi index.html` cho kết quả UTF-8 có chứng minh browser nhận đúng charset không?

*Gợi ý:* Chưa. Nó chỉ nhận diện file cục bộ. Cần kiểm tra cả response Content-Type/charset và byte thực tế qua HTTP.

**Bài 15.** Một file upload có tên `avatar.png` nhưng byte thực tế là HTML. Có thể tin extension để trả `image/png` không?

*Gợi ý:* Không. Ứng dụng cần xác minh định dạng thực tế và chính sách upload; tên file do client cung cấp không chứng minh nội dung an toàn.

## 14. Checklist triển khai và kết luận

- [ ] Nạp đúng file `mime.types` và kiểm tra mapping thực tế cho extension của site.
- [ ] Chọn `default_type` phù hợp cho extension chưa biết; tránh ép toàn site thành `text/html`.
- [ ] Kiểm tra `types` ở `http`, `server`, `location`; nhớ mapping cấp con có thể thay mapping kế thừa.
- [ ] Dùng media type hiện hành cho JavaScript và rà soát alias cũ trong package.
- [ ] Đảm bảo byte file văn bản và charset response thống nhất, ưu tiên UTF-8.
- [ ] Chỉ cấu hình `charset_types` cho loại nội dung văn bản; không thêm charset cho ảnh/font/PDF.
- [ ] Không ép charset vào `application/json`; bảo đảm byte JSON thực tế là UTF-8.
- [ ] Chỉ dùng `source_charset`, `override_charset`, `charset_map` khi biết chính xác encoding nguồn và giới hạn chuyển đổi.
- [ ] Để Nginx tạo Content-Type từ `types`/`default_type`; không thêm header Content-Type trùng bằng `add_header`.
- [ ] Bật `X-Content-Type-Options: nosniff` và kiểm tra quy tắc kế thừa `add_header` ở các location.
- [ ] Dùng `Content-Disposition` cho download khi cần; phân biệt nó với MIME type.
- [ ] Kiểm tra header bằng curl/DevTools và xác minh byte file khi gặp lỗi charset.
- [ ] Chạy `nginx -t` trước reload và kiểm tra lại response sau triển khai.

**Kết luận:** MIME type cho client biết representation thuộc định dạng nào; charset cho biết byte văn bản được diễn giải theo bảng mã nào; Content-Encoding mô tả phép nén/biến đổi trên representation. Nginx phục vụ static file thường xác định MIME từ extension qua `types`/`mime.types`, dùng `default_type` khi không có mapping và có thể bổ sung charset bằng charset module. Cấu hình đúng cần thống nhất giữa byte thực tế, Content-Type và charset; header `nosniff` giúp browser không tự đoán lại kiểu trong các ngữ cảnh được quy định. Khi chẩn đoán, hãy kiểm tra response header, bảng mapping và byte nguồn theo thứ tự, thay vì dùng một header thủ công để che sai lệch ở lớp khác.

### Tài liệu tham khảo chính thức

- [NGINX — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `types`, `default_type`, `types_hash_max_size` và `types_hash_bucket_size`.
- [NGINX — ngx_http_charset_module](https://nginx.org/en/docs/http/ngx_http_charset_module.html): `charset`, `charset_types`, `source_charset`, `override_charset` và `charset_map`.
- [NGINX — ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html): `add_header`, `always` và quy tắc kế thừa header.
- [RFC 9110 — HTTP Semantics, Section 8.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3): Content-Type, media type và charset parameters.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html): UTF-8 và media type `application/json`.
- [RFC 9239 — Updates to ECMAScript Media Types](https://www.rfc-editor.org/rfc/rfc9239.html): media type JavaScript `text/javascript` và các alias cũ.
- [IANA — Media Types Registry](https://www.iana.org/assignments/media-types): đăng ký media type chính thức.
- [MDN — MIME type verification](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/MIME_types): `X-Content-Type-Options: nosniff` và MIME mismatch.
- [MDN — Content-Type header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Type): ý nghĩa Content-Type và ví dụ response header.
