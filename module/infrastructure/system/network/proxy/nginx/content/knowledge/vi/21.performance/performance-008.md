# gzip_static, tệp nén sẵn và mô-đun Brotli khi được cài

Trong module **NETWORK_PROXY_NGINX**, Nginx có thể giảm lượng dữ liệu truyền tới trình duyệt bằng cách phục vụ representation đã được nén. Thay vì nén lại nội dung ở mỗi request, đội triển khai có thể tạo trước các tệp nén như `app.js.gz` hoặc `app.js.br` trong quá trình build, rồi để Nginx chọn representation phù hợp với khả năng của client.

Directive **`gzip_static`** thuộc HTTP module của Nginx và cho phép phục vụ tệp gzip đã tạo sẵn. Khi module có mặt và cấu hình bật, request tới `/assets/app.js` có thể được phục vụ từ `app.js.gz` nếu client quảng bá hỗ trợ gzip. Nginx vẫn trả MIME type của tài nguyên gốc, đồng thời gửi `Content-Encoding: gzip` để client giải nén đúng cách.

Với Brotli, một số bản phân phối hoặc bản build có thể cung cấp module bổ sung như `ngx_brotli`. Module này có thể hỗ trợ phục vụ tệp `.br` đã nén sẵn qua `brotli_static`, hoặc nén động response qua filter directive `brotli on`. Khả năng có sẵn, tên module và cách nạp phụ thuộc package/build đang chạy; không nên giả định mọi binary Nginx đều có Brotli.

Nén tĩnh đặc biệt hữu ích cho CSS, JavaScript, JSON, SVG, HTML và các tài nguyên công khai được tạo trong pipeline build. Cách làm này chuyển chi phí nén sang giai đoạn build/deploy, giảm CPU runtime và giúp response có kích thước nhỏ hơn. Tuy nhiên, cần giữ file gốc và file nén đồng bộ, thương lượng encoding đúng, phát header cache phù hợp và tránh nén lại dữ liệu vốn đã được nén.

Bài học tập trung vào **gzip_static, artifact nén sẵn, Brotli khi module được cài, content negotiation và cách kiểm thử response thực tế**. Nội dung gắn với hiệu năng web server, static content, cache, MIME type, TLS/HTTPS, logging và triển khai an toàn.

Sau bài này, bạn có thể:

- Giải thích lợi ích và giới hạn của nén tĩnh so với nén động.
- Kiểm tra Nginx có hỗ trợ `gzip_static` hay không.
- Cấu hình `gzip_static on` và hiểu khác biệt với `always`.
- Tạo và triển khai file `.gz` đồng bộ với file gốc.
- Giải thích `Accept-Encoding`, `Content-Encoding` và `Vary: Accept-Encoding`.
- Nhận biết vai trò của `gzip_vary`.
- Phân biệt Brotli static với Brotli dynamic compression.
- Kiểm tra và nạp Brotli module nếu package/build cung cấp.
- Chọn MIME types, compression level và tài nguyên phù hợp để nén.
- Tránh stale compressed artifacts, double compression và cache variant sai.
- Kiểm thử bằng curl, đọc response headers và kiểm tra log.
- Dựng lab phục vụ file gốc, gzip và Brotli để so sánh negotiation.

## 1. Vì sao phục vụ tệp nén sẵn?

Một file JavaScript, CSS hoặc JSON có thể chứa nhiều chuỗi lặp, khoảng trắng và cấu trúc văn bản dễ nén. Gzip và Brotli khai thác sự lặp lại đó để giảm số byte truyền qua mạng.

Ví dụ một bundle JavaScript có kích thước 600 KB có thể giảm còn khoảng 150 KB khi gzip hoặc thấp hơn khi Brotli, tùy nội dung. Con số thực tế phụ thuộc file, mức nén và thuật toán; không nên dùng một tỷ lệ cố định để dự báo mọi ứng dụng.

### 1.1. Nén động và nén tĩnh

| Cách làm | Khi nào nén? | CPU runtime | Yêu cầu artifact |
|---|---|---:|---|
| Gzip động | Khi Nginx xử lý response | Có | File gốc |
| Gzip tĩnh | Trước khi deploy/build | Rất thấp khi phục vụ file đã nén | File gốc và file .gz |
| Brotli động | Khi filter xử lý response | Có, tùy quality level | File gốc |
| Brotli tĩnh | Trước khi deploy/build | Rất thấp khi phục vụ file đã nén | File gốc và file .br |

Nén tĩnh phù hợp với asset ít thay đổi giữa các request. Nginx chỉ cần kiểm tra representation phù hợp và đọc file nén đã có trên disk. CPU nén được tiêu thụ trong build pipeline, nơi có thể kiểm soát tài nguyên và thời gian.

### 1.2. Luồng phục vụ gzip_static

```mermaid
sequenceDiagram
    participant C as Browser
    participant N as Nginx
    participant F as Filesystem
    C->>N: GET /assets/app.js<br/>Accept-Encoding: gzip
    N->>F: Kiểm tra app.js.gz
    alt File .gz tồn tại
        F-->>N: Đọc app.js.gz
        N-->>C: 200 Content-Encoding: gzip
    else File .gz không tồn tại
        N->>F: Đọc app.js
        F-->>N: File gốc
        N-->>C: File gốc hoặc gzip động nếu được bật
    end
```

Nginx chọn representation theo request header và cấu hình. Browser giải nén nội dung dựa trên `Content-Encoding`; ứng dụng nhận nội dung gốc sau khi browser xử lý encoding.

### 1.3. Vì sao build-time compression giảm tải?

Với nén động, mỗi cache miss hoặc request cần nén có thể tiêu thụ CPU để tạo compressed representation. Với tệp nén sẵn:

- Build pipeline nén file một lần cho mỗi phiên bản artifact.
- Nginx đọc file nén và truyền đi.
- Nhiều worker có thể phục vụ cùng artifact mà không lặp lại công việc nén.
- Kích thước và hash của compressed artifact có thể được kiểm tra trước deploy.
- Runtime CPU dành nhiều hơn cho kết nối, TLS và xử lý request.

Nếu nội dung thay đổi liên tục hoặc được sinh động theo user, precompression không phải lúc nào cũng phù hợp. Khi đó cần cân nhắc nén động hoặc không nén tùy response.

## 2. HTTP content negotiation

Client thông báo những content codings mà nó hỗ trợ bằng request header `Accept-Encoding`.

Ví dụ:

```http
GET /assets/app.js HTTP/1.1
Host: www.example.test
Accept-Encoding: gzip, br
```

Server chọn một representation phù hợp và cho client biết encoding đã dùng bằng response header `Content-Encoding`.

### 2.1. Accept-Encoding

Một số giá trị thường gặp:

| Request header | Ý nghĩa |
|---|---|
| `Accept-Encoding: gzip` | Client chấp nhận gzip |
| `Accept-Encoding: br` | Client chấp nhận Brotli |
| `Accept-Encoding: gzip, br` | Client chấp nhận cả hai |
| `Accept-Encoding: gzip;q=1, br;q=0.8` | Client ưu tiên gzip hơn theo quality value |
| `Accept-Encoding: identity` | Client yêu cầu representation không mã hóa content |
| `Accept-Encoding: *` | Client chấp nhận các content codings không được liệt kê cụ thể theo quy tắc HTTP |
| Không có header | Không có thông tin hỗ trợ encoding trong request |

Quality value từ 0 đến 1 thể hiện mức chấp nhận/ưu tiên. Giá trị `q=0` có nghĩa client không chấp nhận coding đó.

Không giả định mọi client gửi cùng một header. Có browser, bot, health checker và HTTP client gửi Accept-Encoding khác nhau.

### 2.2. Content-Encoding

Nếu Nginx phục vụ `app.js.gz` cho URI `/assets/app.js`, response thường có:

```http
HTTP/1.1 200 OK
Content-Type: application/javascript
Content-Encoding: gzip
```

`Content-Type` mô tả loại nội dung gốc. `Content-Encoding` mô tả cách representation được mã hóa trên đường truyền. Browser giải mã gzip trước khi đưa nội dung cho JavaScript engine.

Với Brotli:

```http
HTTP/1.1 200 OK
Content-Type: application/javascript
Content-Encoding: br
```

Không đặt Content-Type thành application/gzip hoặc application/octet-stream chỉ vì file trên disk có hậu tố .gz. Nginx static compression module phục vụ representation nén của URI gốc và cần giữ MIME type phù hợp.

### 2.3. Identity representation

Nếu client không chấp nhận gzip hoặc Brotli, Nginx cần phục vụ file gốc nếu cấu hình và file cho phép. Không ép mọi client nhận compressed representation.

Directive `gzip_static always` có semantics khác: nó yêu cầu phục vụ file gzip sẵn có bất kể client có gửi Accept-Encoding hỗ trợ gzip hay không. Chỉ dùng khi toàn bộ client phía sau chắc chắn hỗ trợ encoding đó; nếu không, client có thể không giải mã được response.

### 2.4. Vary: Accept-Encoding

Một URL có thể trả nhiều representation:

- Không nén.
- Gzip.
- Brotli.

Shared cache hoặc CDN cần biết response thay đổi theo request header nào. Header:

```http
Vary: Accept-Encoding
```

cho cache biết phải phân biệt representation dựa trên Accept-Encoding theo HTTP caching semantics.

Với Nginx gzip module, có thể bật:

```nginx
gzip_vary on;
```

Directive này cho phép thêm Vary: Accept-Encoding khi gzip, gzip_static hoặc gunzip hoạt động. Với Brotli module bên ngoài, hãy xác minh behavior của module và response thực tế; bảo đảm các cache layer phân biệt encoding variants. Tránh thêm nhiều Vary header trùng hoặc ghi đè một Vary khác do backend phát.

## 3. gzip_static là gì?

`ngx_http_gzip_static_module` là module HTTP cho phép Nginx gửi file gzip đã được tạo sẵn thay cho file gốc khi client hỗ trợ gzip.

Các directive chính:

```nginx
gzip_static on;
```

- Mặc định: `off`.
- Context: `http`, `server`, `location`.
- Module không được build mặc định trong mọi binary.
- Build option thường dùng: `--with-http_gzip_static_module`.
- Module kiểm tra file nén có hậu tố `.gz` tương ứng với URI/file hiện tại.

### 3.1. Ví dụ ánh xạ

Filesystem:

```text
/srv/www/site/
└── assets/
    ├── app.js
    └── app.js.gz
```

Client request:

```http
GET /assets/app.js
Accept-Encoding: gzip
```

Nginx kiểm tra file tương ứng `app.js.gz`. Nếu file tồn tại và client chấp nhận gzip, Nginx phục vụ file nén. URL bên ngoài vẫn là `/assets/app.js`.

### 3.2. Cấu hình tối thiểu

```nginx
http {
    gzip_static on;
    gzip_vary on;

    server {
        listen 80;
        server_name www.example.test;
        root /srv/www/site;

        location /assets/ {
            try_files $uri =404;
        }
    }
}
```

`gzip_static` có thể được cấu hình ở http/server/location. Ví dụ này giả định module đã có trong binary hoặc được nạp như dynamic module theo package.

### 3.3. on và always

| Giá trị | Hành vi |
|---|---|
| `gzip_static off` | Không phục vụ file .gz sẵn |
| `gzip_static on` | Chỉ phục vụ file .gz khi client chấp nhận gzip |
| `gzip_static always` | Phục vụ file .gz bất kể Accept-Encoding |

Trong triển khai web thông thường, `on` là lựa chọn an toàn. `always` có thể làm client không hỗ trợ gzip nhận bytes nén không thể giải mã. Không dùng always cho endpoint có nhiều loại client trừ khi đã kiểm soát khả năng encoding.

### 3.4. gzip_static không tạo file .gz

Module chỉ phục vụ file đã tồn tại. Nó không chạy gzip command, không tự sinh artifact và không cập nhật compressed file khi source thay đổi.

Build/deploy pipeline chịu trách nhiệm tạo cặp file:

```text
app.js
app.js.gz
```

Nếu file gốc đã được cập nhật nhưng file .gz còn cũ, client hỗ trợ gzip có thể nhận nội dung khác client không hỗ trợ gzip. Đây là lỗi release consistency nghiêm trọng.

## 4. Kiểm tra module gzip_static

### 4.1. Xem phiên bản và configure arguments

```bash
nginx -v
nginx -V 2>&1
```

Tìm option:

```text
--with-http_gzip_static_module
```

Nếu có, module có thể được build vào binary. Nếu không có option này, kiểm tra package có module dynamic tương ứng hay không.

### 4.2. Kiểm tra cấu hình đang chạy

```bash
nginx -T
```

Tìm:

- `load_module` nếu module được nạp động.
- `gzip_static` ở đúng context.
- `root` hoặc `alias`.
- Location đang xử lý URI asset.
- Các directive gzip liên quan.

Output của `nginx -T` có thể chứa hostname nội bộ, đường dẫn, token hoặc thông tin nhạy cảm. Chỉ chia sẻ trong phạm vi tin cậy và che secret trước khi gửi ra ngoài.

### 4.3. Dynamic module

Một số package cung cấp module gzip static dưới dạng dynamic module. Nếu vậy, nạp module ở main context trước các block events/http:

```nginx
load_module modules/ngx_http_gzip_static_module.so;

events {
    worker_connections 1024;
}

http {
    gzip_static on;
}
```

Đường dẫn chỉ là ví dụ; dùng vị trí package cung cấp. Không đặt `load_module` bên trong `http` hoặc `server`. Tên file và việc package có cung cấp module hay không phụ thuộc bản phân phối.

### 4.4. Lỗi unknown directive

Nếu Nginx báo:

```text
unknown directive "gzip_static"
```

nguyên nhân thường là module chưa được build/nạp hoặc đang kiểm tra một binary khác với binary service sử dụng.

Không sửa bằng cách xóa directive nếu mục tiêu là phục vụ file nén sẵn. Trước hết xác định package/binary, build options và module path.

## 5. Tạo file gzip sẵn

### 5.1. Tạo artifact bằng gzip

Với một file JavaScript:

```bash
gzip -n -9 -c app.js > app.js.gz
```

Ý nghĩa:

- `-c` ghi compressed bytes ra stdout.
- `-9` chọn mức nén cao; tốn CPU build nhiều hơn nhưng có thể giảm kích thước.
- `-n` không lưu tên file và timestamp gốc trong gzip header, giúp artifact ổn định hơn giữa các lần build có cùng nội dung.

Giữ file gốc:

```text
app.js
app.js.gz
```

Không chạy lệnh gzip mặc định lên file gốc nếu muốn giữ source, vì một số cách dùng gzip có thể thay file nguồn bằng file nén.

### 5.2. Kiểm tra gzip artifact

Kiểm tra tính toàn vẹn:

```bash
gzip -t app.js.gz
```

Giải nén ra stdout và so sánh:

```bash
gzip -dc app.js.gz | cmp - app.js
```

Nếu `cmp` không in gì và exit code là 0, nội dung giải nén trùng với file gốc.

Xem kích thước:

```bash
wc -c app.js app.js.gz
```

Không phải file nào cũng nén nhỏ hơn. JPEG, PNG, WebP, AVIF, MP4, ZIP, PDF có thể đã nén nội bộ; gzip lại có thể tiết kiệm rất ít hoặc làm file lớn hơn.

### 5.3. Chọn mức nén

Mức nén cao thường tăng thời gian CPU trong build để giảm kích thước thêm một phần. Với pipeline build, có thể chọn mức cao nếu thời gian build chấp nhận được. Với build liên tục và bundle lớn, mức trung bình có thể cân bằng hơn.

Đo cả hai:

- Thời gian build.
- Kích thước artifact.
- Tỷ lệ giảm bytes.
- Tốc độ phục vụ thực tế.
- Chi phí storage và CDN transfer.

Không tối ưu theo một file mẫu rồi áp dụng kết luận cho toàn bộ asset set.

### 5.4. Nén nhiều asset

Ví dụ shell build:

```bash
find dist/assets -type f \( -name '*.js' -o -name '*.css' -o -name '*.json' -o -name '*.svg' \) -print0 |
while IFS= read -r -d '' file; do
    gzip -n -6 -c "$file" > "$file.gz"
done
```

Đây là ví dụ cho môi trường Bash. Kiểm tra file list và artifact sau build. Tránh nén lại các file đã có extension .gz/.br hoặc loại nội dung vốn đã nén.

### 5.5. Build artifact trong cùng release

Một release nên chứa source và compressed variants được tạo từ cùng một build:

```text
release-2026-12-06/
├── index.html
└── assets/
    ├── app.7c21a9.js
    ├── app.7c21a9.js.gz
    ├── app.7c21a9.js.br
    ├── app.91b3c2.css
    ├── app.91b3c2.css.gz
    └── app.91b3c2.css.br
```

Không copy file nén từ release cũ sang release mới nếu source đã thay đổi. Nên tạo toàn bộ artifact trong thư mục staging, kiểm tra hash/giải nén, rồi publish cả release theo một bước atomic hoặc đổi symlink release.

## 6. Brotli: khi module được cài

Brotli là thuật toán nén được thiết kế cho web content. Một số client quảng bá `br` trong Accept-Encoding. Tùy Nginx distribution, Brotli có thể được cung cấp bởi package/module bổ sung, thường gặp là dự án `ngx_brotli`.

Không phải mọi bản Nginx đều có Brotli. Cần xác minh binary, module path và phiên bản tương thích trước khi dùng directive.

### 6.1. Hai chức năng khác nhau

| Directive | Chức năng |
|---|---|
| `brotli on` | Nén động response bằng Brotli filter |
| `brotli_static on` | Kiểm tra và phục vụ file .br đã nén sẵn |
| `brotli_comp_level` | Chọn quality/compression level cho nén động |
| `brotli_types` | Chọn MIME types được nén động |
| `brotli_min_length` | Kích thước tối thiểu cho nén động |

Tên và khả năng directive phụ thuộc module được cài. Hãy đọc tài liệu đúng version/package trước khi áp dụng.

### 6.2. Static Brotli

Nếu module static đã có và file .br tồn tại:

```nginx
brotli_static on;
```

Nginx có thể phục vụ `app.js.br` khi client chấp nhận Brotli. Nginx giữ URI bên ngoài là `/assets/app.js` và gửi `Content-Encoding: br`.

### 6.3. Dynamic Brotli

Nếu filter module được cài:

```nginx
brotli on;
brotli_comp_level 5;
brotli_types
    text/plain
    text/css
    application/javascript
    application/json
    application/xml
    image/svg+xml;
```

Nginx nén response động theo module. Quality level cao hơn thường tốn CPU hơn. Với nội dung tĩnh có thể precompress trong build để tránh chi phí nén mỗi request.

### 6.4. Static và dynamic fallback

Một cấu hình có thể bật cả static và dynamic:

```nginx
brotli on;
brotli_static on;
```

Ý tưởng là dùng artifact .br đã có khi phù hợp; nếu không có, filter có thể nén động response thuộc phạm vi được cấu hình. Hành vi cụ thể phụ thuộc module/version và filter chain; kiểm thử thực tế với asset có .br và asset không có .br.

### 6.5. Nạp dynamic Brotli module

Một số bản build yêu cầu nạp hai module filter/static riêng:

```nginx
load_module modules/ngx_http_brotli_filter_module.so;
load_module modules/ngx_http_brotli_static_module.so;

events {
    worker_connections 1024;
}

http {
    brotli on;
    brotli_static on;
}
```

Tên file chỉ là ví dụ thường gặp. Package có thể dùng tên/path khác hoặc build module vào binary. Không copy tên module từ máy khác mà chưa xác minh file tồn tại và tương thích.

### 6.6. Kiểm tra module Brotli

Dùng:

```bash
nginx -V 2>&1
nginx -T
```

Kiểm tra module files trong thư mục module của package và các dòng `load_module`. Có thể cần xem package manager để xác định gói module đã được cài.

Nếu Nginx báo `unknown directive "brotli_static"` hoặc `unknown directive "brotli"`, module tương ứng chưa được nạp hoặc binary không có module. Không bật directive trước khi xác minh.

### 6.7. Tương thích phiên bản

Dynamic module phải tương thích với Nginx binary đang chạy và cách build ABI của package. Module build cho một phiên bản hoặc package khác có thể không load được.

Khi nâng cấp Nginx:

- Kiểm tra package Brotli tương ứng.
- Build/install module tương thích với binary mới.
- Kiểm tra module path và ABI.
- Chạy `nginx -t`.
- Reload trong cửa sổ triển khai có giám sát.
- Xác minh response br/gzip và error log.

## 7. Cấu hình gzip và Brotli cùng nhau

Một site có thể muốn phục vụ Brotli cho client hỗ trợ br, gzip cho client chỉ hỗ trợ gzip và identity cho client không chấp nhận hai coding này.

Ví dụ khung cấu hình:

```nginx
http {
    gzip on;
    gzip_static on;
    gzip_vary on;
    gzip_min_length 1024;
    gzip_comp_level 5;
    gzip_types
        text/plain
        text/css
        application/javascript
        application/json
        application/xml
        image/svg+xml;

    # Chỉ thêm các directive này nếu Brotli module đã được cài.
    brotli on;
    brotli_static on;
    brotli_comp_level 5;
    brotli_types
        text/plain
        text/css
        application/javascript
        application/json
        application/xml
        image/svg+xml;
}
```

Đây là khung minh họa, không phải cấu hình có thể copy nguyên trạng vào mọi binary. Nếu Brotli module không có, các directive brotli làm Nginx test thất bại. Hãy tách include file hoặc template theo môi trường có module.

### 7.1. Không giả định thuật toán được ưu tiên giống nhau ở mọi build

Khi cả gzip và Brotli modules được cài, lựa chọn coding phụ thuộc Accept-Encoding, module/filter behavior và phiên bản. Đừng giả định chỉ cần bật cả hai là Nginx luôn chọn Brotli khi client quảng bá br.

Test với nhiều request headers:

- `Accept-Encoding: br`
- `Accept-Encoding: gzip`
- `Accept-Encoding: br, gzip`
- `Accept-Encoding: gzip;q=1, br;q=0.5`
- `Accept-Encoding: identity`

Đọc Content-Encoding và body thực tế để xác nhận lựa chọn. Nếu có CDN phía trước, kiểm tra cả cache key/Vary và response từ edge.

### 7.2. Tránh nén hai lần

Nếu backend đã trả response có Content-Encoding gzip hoặc br, không nên áp dụng thêm một lớp nén không đúng cách. Nginx compression filters và proxy behavior có thể xử lý header/encoding theo quy tắc riêng; cần xem upstream response và filter configuration.

Không đặt thủ công `Content-Encoding` thành gzip cho file chưa được gzip, hoặc br cho file không phải Brotli stream. Client sẽ cố giải mã bytes sai và báo lỗi.

### 7.3. Không nén mọi MIME type

Ưu tiên nội dung text có thể nén:

- HTML.
- CSS.
- JavaScript.
- JSON.
- XML.
- SVG.
- Text/plain.

Không mặc định nén lại:

- JPEG, PNG, WebP, AVIF.
- MP4, WebM.
- ZIP, gzip, Brotli.
- PDF hoặc định dạng đã nén nội bộ, trừ khi đo được lợi ích.

Nén lại có thể tăng CPU và đôi khi tăng kích thước. Kiểm tra loại nội dung qua MIME type thay vì chỉ dựa trên extension.

## 8. MIME type, Content-Encoding và Vary

Đây là ba phần khác nhau của response:

| Header | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Content-Type | Nội dung gốc là loại gì? | application/javascript |
| Content-Encoding | Representation được mã hóa bằng cách nào? | gzip hoặc br |
| Vary | Request header nào làm response thay đổi? | Accept-Encoding |

### 8.1. MIME type đến từ URI gốc

Khi request `/assets/app.js` được phục vụ từ `app.js.gz`, response vẫn cần MIME type JavaScript. Nếu trả `application/gzip`, một số browser/client có thể xử lý không đúng nội dung script.

Nginx dùng MIME mapping cho URI gốc; giữ file gốc và cấu hình types phù hợp.

### 8.2. Content-Encoding phải đúng bytes

- File .gz → `Content-Encoding: gzip`.
- File .br → `Content-Encoding: br`.
- File gốc → không có Content-Encoding nén, trừ khi upstream/filter đã mã hóa.

Nếu file .gz bị rename thành .br mà không chuyển đổi format, Nginx sẽ khai báo br nhưng bytes là gzip; client giải mã thất bại.

### 8.3. Vary cho shared cache

Nếu cùng URI trả gzip và identity, cache cần phân biệt. Với gzip, bật `gzip_vary on` để thêm Vary phù hợp khi module gzip/static được dùng.

Với Brotli module, xác minh response có Vary: Accept-Encoding theo implementation/package. Nếu một CDN/cache nằm phía trước Nginx, kiểm tra cách cache đó xử lý Vary. Không tự ý xóa Vary trong proxy/cache layer.

### 8.4. ETag và compressed variants

Nếu Nginx phục vụ nhiều representation của cùng resource, validator phải có semantics đúng cho representation được truyền. Đừng giả định ETag của file gốc luôn mô tả chính xác compressed variants trong mọi cấu hình. Kiểm tra response headers, cache behavior và conditional requests qua Nginx.

## 9. Root, alias và vị trí file nén

Nginx cần tìm đúng file .gz hoặc .br tương ứng URI. Root/alias quyết định đường dẫn filesystem.

### 9.1. Với root

```nginx
server {
    root /srv/www/site;

    location /assets/ {
        gzip_static on;
    }
}
```

Request `/assets/app.js` ánh xạ file gốc tới:

```text
/srv/www/site/assets/app.js
```

File gzip tương ứng nằm cạnh source:

```text
/srv/www/site/assets/app.js.gz
```

Brotli variant:

```text
/srv/www/site/assets/app.js.br
```

### 9.2. Với alias

```nginx
location /downloads/ {
    alias /srv/archive/;
    gzip_static on;
}
```

Request `/downloads/manual.txt` được ánh xạ theo alias tới `/srv/archive/manual.txt`. Artifact nén cần nằm cạnh file gốc theo path thực tế mà module sử dụng.

Alias và regex location có quy tắc ánh xạ riêng. Nếu dùng alias phức tạp, hãy kiểm thử bằng một file nhỏ, xác minh Content-Encoding và log path thay vì suy ra từ cấu hình root.

### 9.3. Quyền filesystem

Nginx worker cần quyền đọc file gốc và compressed artifact. File .gz tồn tại nhưng worker không đọc được có thể khiến request thất bại hoặc fallback theo behavior module.

Kiểm tra:

```bash
namei -l /srv/www/site/assets/app.js
ls -l /srv/www/site/assets/app.js*
```

Không dùng chmod 777. Cấp quyền tối thiểu cho service account và thư mục cha.

## 10. Cache, CDN và versioning

Precompressed file tạo ra nhiều representation cho cùng URL. Cache layer cần phân biệt encoding và phiên bản.

### 10.1. Cache theo Accept-Encoding

Nếu response có:

```http
Vary: Accept-Encoding
```

HTTP shared caches biết response có thể khác nhau theo header đó. Điều này giúp tránh trả gzip bytes cho client chỉ chấp nhận identity hoặc br bytes cho client không hỗ trợ Brotli.

Không xóa Vary tại CDN hoặc reverse proxy nếu cache đang dùng cùng URL cho nhiều encoding variants.

### 10.2. Versioned asset URLs

Tên file có hash nội dung giúp cache lâu:

```text
app.7c21a9.js
app.7c21a9.js.gz
app.7c21a9.js.br
```

Khi source thay đổi, build tạo URL mới. Có thể dùng cache policy dài hạn cho URL có hash vì nội dung không bị ghi đè dưới cùng tên.

### 10.3. Đồng bộ source và compressed artifacts

Deploy không nên cập nhật source trước rồi cập nhật .gz/.br sau nếu trong khoảng giữa có request. Người dùng khác nhau có thể nhận các phiên bản khác nhau.

Cách an toàn:

1. Build toàn bộ source và compressed variants trong staging directory.
2. Kiểm tra gzip integrity, Brotli decode và hash.
3. Đảm bảo file gốc/nén cùng release identifier.
4. Publish toàn bộ release atomically hoặc đổi symlink release.
5. Giữ release cũ đủ lâu cho request đang chạy và rollback.
6. Theo dõi 404, decode error và cache status sau deploy.

### 10.4. Purge và invalidation

Nếu asset URL không versioned và bị ghi đè, browser/CDN có thể tiếp tục dùng representation cũ. Cần TTL, purge/invalidation hoặc versioned URL.

Không giả định Nginx OSS có cache purge tích hợp cho mọi cấu hình. Khả năng purge phụ thuộc edition/module/package; kiểm tra công cụ thực tế.

## 11. Hiệu năng và lựa chọn compression level

Nén giảm bytes nhưng tiêu thụ CPU hoặc thời gian build. Lựa chọn cần cân bằng:

- Kích thước response.
- CPU ở build/runtime.
- Độ trễ trước khi byte đầu tiên được gửi.
- Số request đồng thời.
- Chi phí egress/CDN.
- Khả năng tái sử dụng compressed artifact.
- Loại nội dung và tần suất thay đổi.

### 11.1. Nén tĩnh cho asset fingerprinted

CSS/JS có content hash thường là ứng viên tốt:

- Source ít thay đổi sau build.
- URL mới được tạo khi content đổi.
- Có thể nén một lần ở CI.
- CDN có thể cache dài hạn.
- Nginx không cần nén lại mỗi request.

### 11.2. Brotli quality level

Brotli có quality range theo module/build cụ thể; các bản ngx_brotli phổ biến cho mức 0 đến 11. Mức cao có thể tạo file nhỏ hơn nhưng build lâu hơn. Với precompression, có thể dùng quality cao nếu thời gian build chấp nhận được.

Với Brotli dynamic, quality cao làm tăng CPU runtime. Hãy dùng mức vừa phải và benchmark. Không áp dụng cùng một quality cho mọi response mà không đo.

### 11.3. File nhỏ

Nén file rất nhỏ có thể không đem lại lợi ích sau khi tính header/protocol overhead. Một số module có minimum length cho dynamic compression. Với precompressed assets, pipeline có thể bỏ qua file nếu compressed size không nhỏ hơn source đủ nhiều.

### 11.4. Đo thay vì đoán

Có thể so sánh:

```bash
wc -c dist/assets/app.js
wc -c dist/assets/app.js.gz
wc -c dist/assets/app.js.br
```

Tính tỷ lệ:

```text
ratio = compressed_size / original_size
saving_percent = (1 - ratio) * 100
```

Đo riêng từng loại asset. Không gộp ảnh, font, video và JavaScript vào một tỷ lệ duy nhất.

## 12. Bảo mật và độ tin cậy

### 12.1. Không tin compressed artifact từ nguồn không kiểm soát

File .gz/.br là artifact được deploy. Nếu pipeline tạo artifact từ source bị thay đổi ngoài ý muốn, Nginx sẽ phục vụ nội dung đó như asset hợp lệ.

Dùng build pipeline tin cậy, artifact signing/checksum và quyền ghi thư mục deploy hạn chế.

### 12.2. Không nhầm encoding với encryption

Gzip và Brotli chỉ nén dữ liệu. Chúng không mã hóa bí mật. HTTPS/TLS bảo vệ dữ liệu trên đường truyền; gzip/br không thay thế TLS.

### 12.3. Nén response bí mật và compression side channels

Nén nội dung có chứa secret cùng dữ liệu do attacker kiểm soát trong cùng response có thể tạo rủi ro side-channel trong một số mô hình, nơi attacker đo kích thước compressed response để suy luận secret.

Đặc biệt thận trọng với response động chứa token/CSRF secret cùng input phản ánh được. Không bật nén rộng rãi cho response nhạy cảm nếu chưa đánh giá threat model. Static public assets không mang secret thường ít gặp vấn đề này.

### 12.4. Không phục vụ file nén như nội dung gốc

Chỉ để module chọn .gz/.br khi client chấp nhận coding. Nếu cần ngăn client yêu cầu trực tiếp URI có hậu tố .gz hoặc .br, có thể thêm policy location cho asset path phù hợp. Đừng chặn các file archive hợp lệ nếu website có chủ đích cung cấp download .gz/.br.

### 12.5. Tránh path traversal và symlink ngoài document root

Dùng root/alias chuẩn, giữ artifact trong thư mục deploy do hệ thống quản lý và không cho người dùng không tin cậy ghi vào cây asset. Kiểm tra symlink policy và quyền filesystem.

## 13. Logging và kiểm thử response

Cần xác minh Nginx đã phục vụ đúng representation, không chỉ kiểm tra file nén tồn tại trên disk.

### 13.1. Curl với gzip

```bash
curl -sS -D - -o /dev/null \
  -H 'Accept-Encoding: gzip' \
  http://127.0.0.1:18080/assets/app.js
```

Kỳ vọng:

```http
HTTP/1.1 200 OK
Content-Type: application/javascript
Content-Encoding: gzip
Vary: Accept-Encoding
```

Header cụ thể có thể có thêm Date, Server, ETag, Last-Modified, Cache-Control. Điều quan trọng là Content-Encoding và MIME type đúng.

### 13.2. Curl với Brotli

```bash
curl -sS -D - -o /dev/null \
  -H 'Accept-Encoding: br' \
  http://127.0.0.1:18080/assets/app.js
```

Nếu Brotli static module có sẵn và file .br tồn tại, kỳ vọng `Content-Encoding: br`. Nếu module không được cài hoặc không có artifact, response có thể là gzip/identity tùy cấu hình và negotiation; không kết luận Brotli đã hoạt động chỉ vì request không lỗi.

### 13.3. Client không chấp nhận compression

```bash
curl -sS -D - -o /dev/null \
  -H 'Accept-Encoding: identity' \
  http://127.0.0.1:18080/assets/app.js
```

Kỳ vọng representation identity nếu cấu hình cho phép và không có `always` ép gzip.

### 13.4. Xem response body đã giải mã

Curl tự giải mã content encoding trong một số chế độ khi dùng `--compressed`. Để kiểm tra header và body:

```bash
curl --compressed -sS \
  -H 'Accept-Encoding: gzip, br' \
  http://127.0.0.1:18080/assets/app.js
```

Lưu ý `--compressed` yêu cầu curl quảng bá và giải mã các encoding mà bản curl hỗ trợ. Khả năng Brotli của curl phụ thuộc build. Dùng `curl -V` để xem features và kiểm tra bằng client tương ứng nếu curl không hỗ trợ br.

### 13.5. Kiểm tra response header

Không chỉ kiểm tra status 200. Xác nhận:

- Content-Type là MIME type gốc.
- Content-Encoding khớp bytes.
- Vary: Accept-Encoding có mặt khi cần.
- Content-Length, nếu có, mô tả representation được truyền.
- ETag/Last-Modified/cache headers phù hợp release.
- Client giải mã body thành nội dung đúng.

### 13.6. Error log

Lỗi thường gặp có thể bao gồm:

- File .gz/.br không tồn tại.
- Permission denied khi mở artifact.
- Module chưa được nạp.
- Module không tương thích binary.
- MIME type sai.
- Cache/CDN trả nhầm variant.
- Compressed file bị truncate/corrupt.

Đối chiếu error log với filesystem và response headers. Không log toàn bộ request headers nhạy cảm chỉ để chẩn đoán encoding.

## 14. Cấu hình tham khảo cho static assets

Ví dụ gzip static có gzip dynamic fallback:

```nginx
http {
    gzip on;
    gzip_static on;
    gzip_vary on;
    gzip_min_length 1024;
    gzip_comp_level 5;
    gzip_types
        text/plain
        text/css
        application/javascript
        application/json
        application/xml
        image/svg+xml;

    server {
        listen 80;
        server_name www.example.test;
        root /srv/www/site;

        location ^~ /assets/ {
            try_files $uri =404;
            expires 1y;
            add_header Cache-Control "public, immutable";
        }
    }
}
```

Trong ví dụ, URL assets được version hóa và file .gz được tạo trong build. Nếu .gz không có, gzip filter có thể nén động các response thuộc MIME types được bật. Với asset fingerprinted, nên ưu tiên đảm bảo precompressed artifact có mặt để giảm runtime CPU.

### 14.1. Bổ sung Brotli khi module đã cài

Chỉ khi Brotli module đã được nạp, có thể thêm:

```nginx
http {
    brotli on;
    brotli_static on;
    brotli_comp_level 5;
    brotli_types
        text/plain
        text/css
        application/javascript
        application/json
        application/xml
        image/svg+xml;
}
```

Đặt các directive này ở context được module hỗ trợ. Xác minh exact syntax theo module package đang dùng. Không thêm vào cấu hình chung nếu có môi trường production/staging dùng binary không có Brotli.

### 14.2. Tách include theo khả năng module

Có thể tổ chức cấu hình theo package/build:

```text
conf.d/
├── static-assets.conf
├── gzip-static.conf
└── brotli-static.conf
```

Chỉ include `brotli-static.conf` trên máy đã cài/nạp module. Cấu hình chung có thể giữ gzip_static nếu binary hỗ trợ module đó. Kiểm tra bằng `nginx -t` sau mỗi thay đổi.

### 14.3. Cache policy cho fingerprinted assets

Với URL có hash:

```nginx
location ^~ /assets/ {
    try_files $uri =404;
    expires 1y;
    add_header Cache-Control "public, immutable";
}
```

Chỉ dùng TTL dài khi deploy tạo URL mới mỗi lần nội dung thay đổi. Nếu URL không versioned, TTL dài có thể khiến client giữ file cũ.

## 15. Lab: gzip_static và Brotli static nếu có module

Lab tạo một file text/JavaScript giả lập, tạo file .gz và .br, sau đó cấu hình Nginx phục vụ file nén sẵn. Brotli là phần tùy chọn phụ thuộc module đã cài.

**Yêu cầu:** Linux lab có Nginx với gzip_static module, gzip command, curl; có thể cài Brotli CLI/module trong môi trường lab riêng nếu cần. Dùng loopback port 18080 và thư mục /tmp/nginx-compression-lab. Không dùng PID, port hoặc web root production.

### 15.1. Tạo file gốc

```bash
mkdir -p /tmp/nginx-compression-lab/www/assets
mkdir -p /tmp/nginx-compression-lab/logs

cat > /tmp/nginx-compression-lab/www/assets/app.js <<'EOF'
function renderCatalog(items) {
  const title = "Public catalog";
  return title + ": " + items.join(", ");
}

const items = [
  "keyboard",
  "mouse",
  "monitor",
  "headset",
  "webcam"
];

console.log(renderCatalog(items));
EOF
```

File mẫu nhỏ để dễ đọc. Có thể thay bằng một bundle lớn hơn để đo compression ratio.

### 15.2. Tạo gzip artifact

```bash
cd /tmp/nginx-compression-lab/www/assets
gzip -n -9 -c app.js > app.js.gz
gzip -t app.js.gz
gzip -dc app.js.gz | cmp - app.js
```

Nếu lệnh kiểm tra thành công, compressed file giải nén đúng nội dung source.

### 15.3. Tạo Brotli artifact nếu CLI có sẵn

Kiểm tra:

```bash
brotli --version
```

Nếu CLI có sẵn:

```bash
brotli -q 5 -f app.js -o app.js.br
brotli -d -c app.js.br | cmp - app.js
```

Nếu không có Brotli CLI, bỏ qua phần artifact .br hoặc cài package trong môi trường lab được quản lý. Không tải binary/module không rõ nguồn vào production.

### 15.4. Kiểm tra module Nginx

```bash
nginx -V 2>&1
nginx -T
```

Xác nhận gzip_static đã build/nạp. Nếu có Brotli, xác nhận filter/static modules đã được load.

### 15.5. Cấu hình Nginx gzip_static

Lưu `/tmp/nginx-compression-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-compression-lab/nginx.pid;
error_log /tmp/nginx-compression-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    gzip_static on;
    gzip_vary on;

    log_format compression_lab
        'request="$request" '
        'status=$status '
        'encoding="$sent_http_content_encoding" '
        'type="$sent_http_content_type" '
        'file="$request_filename"';

    access_log /tmp/nginx-compression-lab/logs/access.log compression_lab;

    server {
        listen 127.0.0.1:18080;
        server_name compression-lab.local;
        root /tmp/nginx-compression-lab/www;

        location ^~ /assets/ {
            try_files $uri =404;
            add_header Cache-Control "public, max-age=60";
        }
    }
}
```

Nếu gzip_static module là dynamic, thêm đúng `load_module` ở đầu file với đường dẫn thực tế. Không thêm directive Brotli vào file này nếu module chưa được nạp.

### 15.6. Kiểm tra và khởi động

```bash
nginx -t \
  -c /tmp/nginx-compression-lab/nginx.conf \
  -p /tmp/nginx-compression-lab/
```

Nếu cấu hình hợp lệ và port loopback chưa bị chiếm:

```bash
nginx \
  -c /tmp/nginx-compression-lab/nginx.conf \
  -p /tmp/nginx-compression-lab/
```

Dùng đúng config và prefix của lab cho mọi thao tác. Không tác động Nginx production.

### 15.7. Request với gzip

```bash
curl -sS -D - -o /dev/null \
  -H 'Accept-Encoding: gzip' \
  http://127.0.0.1:18080/assets/app.js
```

Kỳ vọng:

- HTTP 200.
- Content-Type là application/javascript.
- Content-Encoding là gzip.
- Vary: Accept-Encoding có mặt nếu gzip_vary hoạt động.
- Nginx phục vụ file app.js.gz.

### 15.8. Request identity

```bash
curl -sS -D - -o /dev/null \
  -H 'Accept-Encoding: identity' \
  http://127.0.0.1:18080/assets/app.js
```

Kỳ vọng file gốc được phục vụ và không có Content-Encoding gzip. Nếu response vẫn gzip, kiểm tra có `gzip_static always`, gzip dynamic policy hoặc proxy phía trước đang nén.

### 15.9. Kiểm tra body giải mã

```bash
curl --compressed -sS \
  -H 'Accept-Encoding: gzip' \
  http://127.0.0.1:18080/assets/app.js
```

Nội dung hiển thị phải khớp source app.js.

### 15.10. Request Brotli nếu module đã cài

Nếu đã tạo app.js.br và nạp Brotli static module:

```bash
curl -sS -D - -o /dev/null \
  -H 'Accept-Encoding: br' \
  http://127.0.0.1:18080/assets/app.js
```

Kỳ vọng Content-Encoding: br. Nếu không có, kiểm tra module load, directive brotli_static, artifact path và error log. Nếu curl build không hỗ trợ Brotli decode, vẫn có thể đọc response headers bằng curl nhưng dùng client Brotli-aware để kiểm tra body.

### 15.11. Thử file nén bị thiếu

Tạm di chuyển file gzip trong lab:

```bash
mv app.js.gz app.js.gz.disabled
```

Gửi lại request gzip. Nếu gzip dynamic filter được bật, Nginx có thể nén source động; nếu không, response có thể là identity. Khôi phục file:

```bash
mv app.js.gz.disabled app.js.gz
```

Không thực hiện trên release đang phục vụ production.

### 15.12. Đọc log và kích thước file

```bash
tail -n 30 /tmp/nginx-compression-lab/logs/access.log
wc -c /tmp/nginx-compression-lab/www/assets/app.js*
```

Đối chiếu Content-Encoding, Content-Type và file size. Access log cho thấy encoding được gửi trong response qua biến `$sent_http_content_encoding`.

### 15.13. Dừng lab

```bash
nginx -s quit \
  -c /tmp/nginx-compression-lab/nginx.conf \
  -p /tmp/nginx-compression-lab/
```

Xác nhận Nginx lab đã dừng trước khi dọn thư mục. Không dùng lệnh stop mặc định để dừng Nginx production.

## 16. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| gzip_static không hoạt động | Module chưa build/nạp hoặc directive chưa bật | nginx -V, nginx -T, error log |
| Nginx báo unknown directive gzip_static | gzip_static module không có | Build option hoặc dynamic module package |
| Request gzip nhận identity | Client không gửi gzip, file .gz thiếu hoặc path sai | Accept-Encoding, root/alias, filesystem |
| Client không hỗ trợ gzip nhận bytes nén | Dùng gzip_static always | Chuyển về on hoặc xác minh mọi client hỗ trợ |
| Brotli directive unknown | Brotli module chưa nạp | Module package, load_module, ABI |
| Request br không có Content-Encoding br | Module/artifact/negotiation không đúng | Accept-Encoding, brotli_static, file .br |
| MIME type là application/gzip | Phục vụ trực tiếp URI .gz thay vì URI gốc | Request URL, location, Content-Type |
| Browser báo decode error | Header Content-Encoding không khớp bytes hoặc artifact corrupt | gzip -t, Brotli decode, response headers |
| Một client nhận asset cũ | File .gz/.br không đồng bộ source hoặc cache stale | Build artifact hash, release atomicity, CDN cache |
| CDN trả gzip cho client chỉ hỗ trợ br/identity | Vary thiếu hoặc cache bỏ qua Vary | gzip_vary, Brotli module headers, CDN cache key |
| Response bị nén hai lần | Upstream đã encoded hoặc filter chain sai | Upstream headers, Content-Encoding, filter config |
| Nén làm CPU tăng | Nén động/quality quá cao | Compression level, static artifact, metrics |
| File nén lớn hơn file gốc | Nội dung vốn đã nén hoặc file nhỏ | Đo ratio, loại asset khỏi compression |
| File có trên disk nhưng Nginx không đọc | Permission/path/symlink | namei, ls -l, worker user |
| Brotli module không load sau upgrade | Module ABI/package không tương thích | Phiên bản Nginx, package module, build flags |
| Cache variants lẫn nhau | Vary thiếu hoặc proxy/CDN không tôn trọng | Response headers và cache configuration |

### 16.1. Chẩn đoán theo thứ tự

1. Xác nhận client gửi Accept-Encoding đúng.
2. Kiểm tra binary/module có gzip_static hoặc Brotli.
3. Kiểm tra directive trong context được chọn.
4. Xác định đường dẫn source và file nén.
5. Kiểm tra worker có quyền đọc artifact.
6. Xác nhận Content-Encoding và Content-Type.
7. Xác nhận Vary: Accept-Encoding.
8. Kiểm tra file nén giải mã được và trùng source.
9. Đối chiếu cache/CDN nếu response khác giữa client.
10. Đo CPU/bytes trước và sau để xác nhận lợi ích.

### 16.2. Kiểm tra module trước khi reload

Luôn chạy:

```bash
nginx -t
```

Nếu thêm Brotli directive nhưng module chưa có, config test sẽ thất bại. Không reload khi test fail. Khôi phục cấu hình hợp lệ hoặc cài/nạp đúng module trước.

## 17. Bài tập vận dụng có đáp án

### Bài 1. gzip_static làm gì?

Nginx nhận request `/assets/app.js` và client gửi `Accept-Encoding: gzip`. File `app.js.gz` tồn tại. gzip_static on thực hiện gì?

**Đáp án:** Nginx phục vụ file nén sẵn app.js.gz cho URI app.js và gửi Content-Encoding: gzip. Client giải mã representation.

### Bài 2. gzip_static có tự nén không?

Nếu file .gz chưa tồn tại, gzip_static có tự tạo nó không?

**Đáp án:** Không. Module chỉ kiểm tra/phục vụ artifact đã tạo. Cần build pipeline tạo file .gz; nếu gzip dynamic được bật, filter có thể nén source như fallback.

### Bài 3. on và always

Khác biệt giữa gzip_static on và gzip_static always?

**Đáp án:** on chỉ phục vụ file nén khi client chấp nhận gzip. always phục vụ file gzip bất kể Accept-Encoding; client không hỗ trợ có thể không giải mã được.

### Bài 4. Content-Type

Nginx phục vụ app.js.gz cho URI app.js. Content-Type nên là gì?

**Đáp án:** application/javascript theo tài nguyên gốc. Content-Encoding là gzip; không đổi Content-Type thành application/gzip.

### Bài 5. Content-Encoding

File .br được phục vụ cho client. Header encoding là gì?

**Đáp án:** Content-Encoding: br. Header phải khớp định dạng bytes thực tế.

### Bài 6. Vary

Vì sao response gzip và identity cần Vary: Accept-Encoding?

**Đáp án:** Shared cache/CDN cần phân biệt representation theo request header để không trả gzip bytes cho client không hỗ trợ hoặc variant khác.

### Bài 7. gzip_vary

Directive gzip_vary on dùng để làm gì?

**Đáp án:** Cho phép Nginx thêm Vary: Accept-Encoding khi gzip, gzip_static hoặc gunzip hoạt động.

### Bài 8. Brotli module

Mọi binary Nginx có directive brotli_static không?

**Đáp án:** Không. Brotli thường do module bổ sung/package cung cấp. Cần kiểm tra build, load_module và tương thích phiên bản.

### Bài 9. Static và dynamic Brotli

brotli_static và brotli on khác nhau thế nào?

**Đáp án:** brotli_static phục vụ file .br đã tạo sẵn; brotli on bật filter nén response động theo module.

### Bài 10. Source mới, gzip cũ

Deploy app.js mới nhưng app.js.gz cũ. Client gzip và identity có thể nhận nội dung khác nhau không?

**Đáp án:** Có. Hai representation không còn đồng bộ. Build và publish cả source/compressed variants cùng release.

### Bài 11. Tài nguyên JPEG

Có nên gzip file JPEG một lần nữa không?

**Đáp án:** Thường không. JPEG đã nén nội bộ; gzip thường tiết kiệm rất ít hoặc làm tăng kích thước và tốn CPU/build time.

### Bài 12. Accept-Encoding q value

Client gửi `Accept-Encoding: gzip;q=1, br;q=0`. Có được gửi Brotli không?

**Đáp án:** Không. q=0 biểu thị client không chấp nhận br. Server cần chọn coding khác được chấp nhận hoặc identity theo negotiation.

### Bài 13. Brotli dynamic level

Tăng Brotli quality level có luôn làm request nhanh hơn không?

**Đáp án:** Không. Có thể giảm bytes nhưng tăng CPU/thời gian nén động. Với asset tĩnh, precompress trong build có thể chuyển chi phí ra khỏi runtime.

### Bài 14. gzip_static module unknown

Nginx báo unknown directive gzip_static. Cần kiểm tra gì?

**Đáp án:** nginx -V, package module dynamic, load_module và binary thực sự được service sử dụng.

### Bài 15. Double compression

Upstream đã gửi Content-Encoding gzip, Nginx lại cố nén response. Rủi ro?

**Đáp án:** Có thể tạo encoding/filter behavior sai hoặc nén không cần thiết. Kiểm tra upstream headers và filter chain, không gắn Content-Encoding thủ công sai.

### Bài 16. Content-Encoding br nhưng bytes gzip

Client làm gì?

**Đáp án:** Client cố giải mã bytes theo Brotli nhưng dữ liệu là gzip, dẫn tới decode error. Header phải khớp định dạng artifact.

### Bài 17. Cache HIT nhưng sai encoding

CDN trả gzip representation cho client chỉ gửi identity. Nguyên nhân thường gặp?

**Đáp án:** Cache không phân biệt Accept-Encoding, Vary bị thiếu/bị xóa hoặc CDN không tôn trọng Vary. Kiểm tra response và cache key ở edge.

### Bài 18. Compression và TLS

Gzip/Brotli có thay thế HTTPS không?

**Đáp án:** Không. Gzip/Brotli chỉ nén; TLS mã hóa và xác thực kết nối. Hai cơ chế giải quyết vấn đề khác nhau.

## 18. Checklist triển khai

### Module và cấu hình

- [ ] Đã kiểm tra Nginx binary/version bằng nginx -V.
- [ ] gzip_static module đã build hoặc nạp dynamic.
- [ ] Brotli directives chỉ được dùng khi module tương ứng có sẵn.
- [ ] Dynamic module tương thích binary và package hiện tại.
- [ ] gzip_static on được chọn cho client negotiation thông thường.
- [ ] Không dùng always nếu chưa kiểm soát mọi client.
- [ ] gzip_vary on được bật khi dùng gzip/static gzip.
- [ ] Brotli response được kiểm tra Vary: Accept-Encoding.

### Build artifacts

- [ ] File .gz/.br được tạo từ đúng source release.
- [ ] Source và compressed variants được publish cùng nhau.
- [ ] gzip -t và giải nén so sánh thành công.
- [ ] Brotli artifact được decode và so sánh với source.
- [ ] File nén không lớn hơn source một cách vô ích.
- [ ] Asset URL có content hash/version nếu cache dài hạn.
- [ ] Pipeline không nén lại file đã nén nội bộ.

### HTTP response

- [ ] Accept-Encoding được negotiation đúng.
- [ ] Content-Encoding khớp compressed bytes.
- [ ] Content-Type vẫn là MIME type của tài nguyên gốc.
- [ ] Vary phân biệt encoding variants.
- [ ] Client identity nhận representation không nén khi phù hợp.
- [ ] Không có double compression.
- [ ] ETag/Last-Modified/cache headers phù hợp variants.

### Vận hành và bảo mật

- [ ] Worker có quyền đọc source và compressed files.
- [ ] Artifact được tạo từ pipeline tin cậy và có kiểm tra integrity.
- [ ] Release cập nhật atomic để tránh source/compressed mismatch.
- [ ] CDN/shared cache tôn trọng Vary.
- [ ] Compression side-channel được đánh giá cho response chứa secret và input attacker-controlled.
- [ ] HTTPS/TLS vẫn được cấu hình riêng.
- [ ] Đã chạy nginx -t và kiểm tra error log sau reload.

### Kiểm thử và đo lường

- [ ] Đã test gzip, br và identity bằng client phù hợp.
- [ ] Đã xác nhận Content-Encoding và Content-Type.
- [ ] Đã xác nhận Vary: Accept-Encoding.
- [ ] Đã kiểm tra body giải mã trùng source.
- [ ] Đã đo kích thước source/gzip/br.
- [ ] Đã đo CPU và latency nếu dùng dynamic compression.
- [ ] Đã kiểm tra CDN/cache variants sau deploy.
- [ ] Đã thử rollback khi artifact nén bị lỗi.

## 19. Tổng kết

`gzip_static` cho phép Nginx phục vụ file gzip đã được tạo trước, thay vì nén nội dung ở mỗi request. File `app.js.gz` được dùng cho URI `app.js` khi client chấp nhận gzip; Nginx gửi Content-Encoding: gzip và giữ Content-Type của tài nguyên gốc. File nén phải được build, kiểm tra và deploy đồng bộ với source.

Brotli có thể phục vụ file .br tĩnh hoặc nén response động khi module tương ứng được cài. Module không có sẵn trong mọi Nginx binary; cần xác minh package, build options, load_module và tương thích phiên bản. Khi cả gzip và Brotli cùng hoạt động, hãy kiểm thử content negotiation thay vì giả định một thuật toán luôn được ưu tiên.

Các cache layer cần phân biệt representation theo Accept-Encoding qua Vary. Hãy kiểm tra Content-Type, Content-Encoding, Vary, file integrity, quyền filesystem và release consistency. Precompression có thể giảm CPU runtime và bytes truyền, nhưng hiệu quả cần được đo theo từng nhóm asset; nén lại nội dung vốn đã nén hoặc phục vụ artifact cũ có thể làm hiệu năng và tính đúng đắn xấu đi.

## Tài liệu tham khảo

- [NGINX — ngx_http_gzip_static_module](https://nginx.org/en/docs/http/ngx_http_gzip_static_module.html)
- [NGINX — ngx_http_gzip_module](https://nginx.org/en/docs/http/ngx_http_gzip_module.html)
- [NGINX — ngx_http_core_module: types](https://nginx.org/en/docs/http/ngx_http_core_module.html#types)
- [Google — Brotli: A general-purpose data compressor](https://github.com/google/brotli)
- [ngx_brotli — NGINX Brotli module](https://github.com/google/ngx_brotli)
- [RFC 9110 — HTTP Semantics: Content Codings](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching and Vary](https://www.rfc-editor.org/rfc/rfc9111)
