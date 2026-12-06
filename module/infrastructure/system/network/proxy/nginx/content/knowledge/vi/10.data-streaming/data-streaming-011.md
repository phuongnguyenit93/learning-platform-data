# Tải xuống tệp lớn, yêu cầu Range và phản hồi một phần

## 1. Vì sao cần tải tệp theo từng khoảng byte?

Trong chương **Truyền dữ liệu** của module **NETWORK_PROXY_NGINX**, Nginx vừa có thể phục vụ nội dung tĩnh như web server vừa đứng trước backend như reverse proxy. Những kiến thức về virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng và logging đều liên quan đến cách dữ liệu đi qua Nginx. Với **tệp lớn**, điểm khác biệt quan trọng là client có thể phải tải trong thời gian dài, bị ngắt kết nối hoặc muốn tiếp tục từ vị trí đã tải.

Ví dụ một người đang tải tệp phát hành 2 GiB, đã nhận 1,5 GiB thì mạng mất kết nối. Nếu phải gửi lại toàn bộ tệp, cả người dùng và máy chủ đều lãng phí thời gian, băng thông. HTTP **byte-range request** cho phép client xin phần còn lại của **cùng một biểu diễn tệp**, miễn server hỗ trợ và nội dung chưa thay đổi theo cách làm việc ghép mảnh không còn hợp lệ.

Sau bài này, bạn có thể:

1. Giải thích cú pháp `Range`, `Accept-Ranges`, `Content-Range` và các phản hồi `200`, `206`, `416`.
2. Phân biệt byte offset với số lượng byte được gửi và tính đúng dải bao gồm hai đầu.
3. Dùng `ETag`, `Last-Modified` và `If-Range` để nhận biết khi nào nên tiếp tục, khi nào cần tải lại từ đầu.
4. Cấu hình Nginx phục vụ file tĩnh có byte-range và chuyển tiếp download qua HTTP upstream.
5. Lựa chọn `sendfile`, `proxy_buffering`, timeout, rate limit và cache theo yêu cầu thực tế.
6. Kiểm thử bằng `curl`, giải thích log và chẩn đoán khi download bị lỗi, hỏng hoặc không resume được.

> Các tên miền `download.example.test`, địa chỉ `127.0.0.1`, cổng `8080` và file `/srv/www/downloads/large.bin` trong bài chỉ dùng cho môi trường lab. Không giả định một hệ thống production đã có các tài nguyên này.

## 2. HTTP Range: xin một phần biểu diễn được chọn

HTTP byte-range được dùng chủ yếu với **GET**. Đơn vị `bytes` đếm từ offset **0**. Nếu một file dài `N` byte, byte đầu có vị trí `0`, byte cuối có vị trí `N-1`.

Giả sử file có kích thước 8 MiB:

```text
8 MiB = 8 × 1024 × 1024 = 8.388.608 byte
Offset đầu: 0
Offset cuối: 8.388.607
```

Các cách biểu diễn:

| Header client gửi | Ý nghĩa khi file đủ dài |
| --- | --- |
| `Range: bytes=0-1023` | 1.024 byte đầu |
| `Range: bytes=1024-2047` | 1.024 byte kế tiếp |
| `Range: bytes=1048576-` | Từ offset 1.048.576 đến cuối |
| `Range: bytes=-512` | 512 byte cuối |
| `Range: bytes=0-0` | Đúng một byte đầu |
| `Range: bytes=0-99,200-299` | Hai khoảng byte rời nhau |

Công thức số byte của một dải từ `start` đến `end` là:

```text
size = end - start + 1
```

Chẳng hạn `bytes=0-1023` có 1.024 byte, **không phải 1.023 byte**. Khoảng có đầu hoặc cuối nằm ngoài file sẽ được server xử lý theo quy tắc HTTP và khả năng thực tế.

**Range là đề nghị, không phải mệnh lệnh.** Server được phép bỏ qua header và gửi toàn bộ response bằng `200 OK`. Client tải tiếp **phải kiểm tra status và Content-Range**, không thể chỉ nhìn request mình đã gửi.

Range áp dụng cho **byte của biểu diễn HTTP được chọn**. Khi response có `Content-Encoding: gzip`, offset của bản đã nén khác offset của bản chưa nén. Nếu client đổi `Accept-Encoding` hoặc proxy nén/giải nén khác nhau giữa các request, không thể ghép các mảnh theo byte một cách tùy tiện.

### 2.1. Không nhầm Range với phân trang API

`Range: bytes=0-1023` chọn một dải byte của một biểu diễn tài nguyên. `GET /items?page=1` lại yêu cầu một trang kết quả theo nghiệp vụ. Nginx không tự biến API phân trang thành API hỗ trợ byte-range; backend trả JSON động có thể không hỗ trợ Range. Ngược lại, file tĩnh có thể hỗ trợ Range mà không cần code API phân trang.

## 3. Phân biệt phản hồi 200, 206 và 416

### 3.1. 200 OK: gửi toàn bộ

Client gửi GET bình thường:

```http
GET /downloads/large.bin HTTP/1.1
Host: download.example.test
```

Một response điển hình cho file 8 MiB:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 8388608
Accept-Ranges: bytes
ETag: "example-validator"

[8.388.608 byte dữ liệu]
```

`Accept-Ranges: bytes` cho biết hỗ trợ byte-range; sự có mặt của header này hữu ích nhưng không phải điều kiện duy nhất để biết server có hỗ trợ Range. `Content-Length` ở ví dụ là kích thước body đầy đủ; một số response động/giao thức có thể không phát `Content-Length`.

Nếu client đã gửi `Range` nhưng nhận `200`, response vẫn là **toàn bộ biểu diễn**. Client không được nối body này vào phần đang tải dở.

### 3.2. 206 Partial Content: gửi một khoảng

Request:

```http
GET /downloads/large.bin HTTP/1.1
Host: download.example.test
Range: bytes=0-1023
```

Response điển hình:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-1023/8388608
Content-Length: 1024

[1.024 byte ở vị trí 0 tới 1.023]
```

Cách đọc `Content-Range: bytes 0-1023/8388608`:

- `bytes` là đơn vị.
- `0-1023` là **vùng thực tế** được trả, bao gồm hai đầu.
- `8388608` là kích thước của biểu diễn hoàn chỉnh.

Client cần xác nhận `Content-Range` khớp với vị trí mong đợi trước khi ghép mảnh. Một request xin khoảng vượt quá byte cuối **nhưng có phần giao với file** vẫn có thể nhận `206` chứa phần hợp lệ.

### 3.3. 416 Range Not Satisfiable: không lấy được khoảng nào

Với file 8.388.608 byte, offset `999999999` ở ngoài file:

```http
GET /downloads/large.bin HTTP/1.1
Host: download.example.test
Range: bytes=999999999-
```

Response thường gặp:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */8388608
```

`bytes */8388608` mô tả **chiều dài hiện tại** của biểu diễn. Nó giúp client hiểu vì sao offset lưu trong file tải dở không còn phù hợp. Một số request Range sai cú pháp có thể bị server bỏ qua hoặc xử lý khác; không giả định mọi chuỗi bất thường đều trả 416.

### 3.4. Nhiều khoảng trong một request

Ví dụ:

```http
Range: bytes=0-99,200-299
```

Nếu server chấp nhận cả hai, có thể trả `206` với `Content-Type: multipart/byteranges; boundary=...`. Mỗi phần có `Content-Range` riêng, ví dụ:

```http
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=lab-boundary

--lab-boundary
Content-Type: application/octet-stream
Content-Range: bytes 0-99/8388608

[100 byte]
--lab-boundary
Content-Type: application/octet-stream
Content-Range: bytes 200-299/8388608

[100 byte]
--lab-boundary--
```

Đây chỉ là **sơ đồ cấu trúc**, không phải một phản hồi Nginx nguyên gốc. Không phải server nào cũng xử lý multi-range; với trình tải tiếp cơ bản, một khoảng liên tục mỗi request thường đơn giản và dễ kiểm chứng hơn.

## 4. Tải tiếp phải thuộc cùng một phiên bản file

Nếu file ở URL không đổi nhưng nội dung đã cập nhật, lấy nửa đầu version A và nửa sau version B có thể làm hỏng file cuối. Các validator giúp xác định phiên bản:

| Validator | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `ETag` mạnh, ví dụ `"v42"` | Định danh trạng thái một biểu diễn theo server | Có thể dùng trong `If-Range` |
| ETag yếu, ví dụ `W/"v42"` | Hai biểu diễn tương đương về ngữ nghĩa nhưng chưa chắc giống từng byte | **Không dùng** ETag yếu làm giá trị `If-Range` |
| `Last-Modified` | Thời điểm server công bố nội dung được sửa gần nhất | Độ phân giải thời gian có thể không đủ để phân biệt mọi thay đổi |

Không coi ETag mặc nhiên là checksum mật mã. ETag có thể dựa trên metadata, revision hoặc cơ chế riêng của server. Với bản phát hành quan trọng, nên xác thực thêm **checksum SHA-256 của toàn bộ file** sau tải.

### 4.1. If-Range hoạt động thế nào?

Client đã tải 1 MiB đầu và ghi nhận ETag mạnh `"v42"`. Khi xin phần còn lại:

```http
GET /downloads/large.bin HTTP/1.1
Host: download.example.test
Range: bytes=1048576-
If-Range: "v42"
```

Nếu validator phù hợp với biểu diễn hiện tại, server có thể trả `206` bắt đầu từ byte 1.048.576. Nếu validator không phù hợp, server **bỏ qua Range và trả 200 đầy đủ**, để client thay bản đang tải dở thay vì nối sai.

```mermaid
flowchart TD
    A["Có file tải dở và validator"] --> B["GET Range + If-Range"]
    B --> C{"Status thực tế"}
    C -->|206| D["Kiểm Content-Range và nối đúng offset"]
    C -->|200| E["Lưu toàn bộ phiên bản mới; không append"]
    C -->|416| F["Kiểm tra kích thước và validator"]
    C -->|Lỗi khác| G["Dừng ghép, xử lý lỗi"]
```

`If-Range` khác `If-None-Match`. `If-None-Match` thường dùng cho conditional GET và có thể nhận `304 Not Modified`; `If-Range` nhằm chọn giữa **một phần của phiên bản đã biết** và **toàn bộ biểu diễn**.

### 4.2. Các quy tắc bên client cần giữ

- Ghi lại kích thước đã tải, URL phiên bản và validator phù hợp.
- Khi nhận `206`, đối chiếu `Content-Range` với offset đang có và kích thước file nếu server cung cấp.
- Khi nhận `200`, không append vào file đang tải dở.
- Khi nhận `416`, kiểm tra xem file hiện tại đã hoàn chỉnh chưa, hay offset quá lớn do file thay đổi.
- Sau khi ghép tất cả phần, xác minh tổng kích thước và checksum nếu có giá trị tin cậy.

Nếu một endpoint không có validator đủ tin cậy, nên phát file dưới URL **bất biến theo phiên bản**, thay vì dựa vào sự ổn định ngầm định của một URL có nội dung thay đổi.

## 5. Phục vụ file tĩnh lớn trực tiếp bằng Nginx

Nếu file đã tồn tại trên ổ đĩa có thể đọc bởi Nginx, server không cần hỏi backend cho từng byte. Đây là mô hình phù hợp cho archive, gói cài đặt hoặc tệp export đã hoàn tất.

Ví dụ file:

```text
/srv/www/downloads/large.bin
```

Cấu hình lab độc lập:

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    # Yêu cầu cơ chế gửi file tối ưu khi được hỗ trợ.
    sendfile on;

    server {
        listen 8080;
        server_name download.example.test;

        location /downloads/ {
            # /downloads/large.bin -> /srv/www/downloads/large.bin
            root /srv/www;
            autoindex off;

            # Mỗi request được xử lý tối đa một khoảng byte.
            max_ranges 1;

            add_header X-Content-Type-Options nosniff always;
        }
    }
}
```

Chú thích:

1. `root /srv/www;` ghép root với URI để tìm file. Quy tắc của `alias` khác `root`; không thay thế hai directive mà không kiểm tra đường dẫn kết quả.
2. `sendfile on;` có thể giảm một số thao tác copy khi hệ điều hành/cấu hình hỗ trợ; không đảm bảo mọi trường hợp truyền HTTPS hoặc I/O đều zero-copy.
3. `max_ranges 1;` giới hạn số dải byte Nginx xử lý. Nếu số dải vượt giới hạn, Nginx có thể coi request như GET thông thường. `max_ranges 0;` dùng để vô hiệu hóa xử lý byte-range trong context đó.
4. `autoindex off;` không cho tự liệt kê danh sách file trong thư mục. Nó **không** thay thế kiểm tra quyền đọc và chính sách truy cập.
5. `add_header ... always` là ví dụ một response header tăng cường an toàn xử lý MIME tại client, không quyết định việc server có hỗ trợ Range hay không.

Nếu Nginx hiện đã có `http { ... }`, **không dán nguyên một khối `http` khác vào bên trong**. Đặt `server` ở context HTTP hiện có và cân nhắc `sendfile` tại nơi thích hợp.

### 5.1. Chuẩn bị tệp kiểm thử 8 MiB

Trong Linux lab:

```bash
sudo install -d -m 0755 /srv/www/downloads

# Tạo file thưa 8 MiB; đủ để kiểm tra offset và kích thước.
sudo truncate -s 8388608 /srv/www/downloads/large.bin

# Xác minh file có số byte mong muốn.
stat -c '%s %n' /srv/www/downloads/large.bin
```

File tạo bằng `truncate` chứa vùng trống logic, dùng để thử giao thức và chiều dài, **không phản ánh hiệu năng đọc file thực**. Cấp quyền cho Nginx đọc file; bảo đảm cổng 8080 không xung đột với một server khác.

## 6. Kiểm thử Range với curl

Trước khi áp dụng thay đổi, chạy:

```bash
sudo nginx -t
sudo nginx -s reload
```

Chỉ reload khi test cấu hình đạt; dùng phương thức phù hợp với service manager hoặc container của bạn.

### 6.1. GET toàn bộ

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  http://127.0.0.1:8080/downloads/large.bin
```

Dự kiến `200 OK`, `Content-Length: 8388608` và có thể thấy `ETag`, `Last-Modified`, `Accept-Ranges: bytes`. Nếu 403/404, kiểm tra đường dẫn `root`, quyền đọc và virtual host trước.

### 6.2. GET 1.024 byte đầu

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=0-1023' \
  http://127.0.0.1:8080/downloads/large.bin
```

Dự kiến phản hồi:

```text
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-1023/8388608
Content-Length: 1024
```

Muốn lưu body:

```bash
curl -sS \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=0-1023' \
  -o /tmp/range-first.bin \
  http://127.0.0.1:8080/downloads/large.bin

wc -c /tmp/range-first.bin
```

Kết quả `wc -c` kỳ vọng là `1024` **nếu status thực tế là 206 và khoảng đúng**. Một trình tải chuyên dụng cần xác minh status và `Content-Range`, không chỉ kích thước tệp đầu ra.

### 6.3. Tải đoạn giữa và 512 byte cuối

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=1024-3071' \
  http://127.0.0.1:8080/downloads/large.bin

curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=-512' \
  http://127.0.0.1:8080/downloads/large.bin
```

Suffix 512 byte của file thử có khoảng `8388096-8388607`. Với file còn nguyên, server thường trả `206` và `Content-Range` tương ứng.

### 6.4. Khoảng không thỏa mãn

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=999999999-' \
  http://127.0.0.1:8080/downloads/large.bin
```

Dự kiến `416` và `Content-Range: bytes */8388608`.

### 6.5. Multi-range với max_ranges 1

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=0-99,200-299' \
  http://127.0.0.1:8080/downloads/large.bin
```

Do cấu hình chỉ cho phép tối đa một dải, Nginx có thể xử lý như GET thông thường và trả `200`. Việc giới hạn số dải giúp kiểm soát chi phí xử lý những request bất thường.

**Lưu ý:** `curl -I` sử dụng phương thức HEAD. Để quan sát header của **GET có Range**, ưu tiên `curl -D - -o /dev/null`; HEAD không phải phép thử thay thế hoàn toàn.

## 7. Thử If-Range và tải tiếp

### 7.1. Lấy validator của bản hiện hành

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  http://127.0.0.1:8080/downloads/large.bin
```

Ghi ETag mạnh thực tế, ví dụ minh họa `"v42"`. Giá trị ETag do Nginx trả cho file lab có thể khác chuỗi minh họa, vì vậy **phải thay bằng giá trị thực** để thử nhánh khớp.

### 7.2. Nếu validator khớp

```bash
# Thay "v42" bằng strong ETag thật đã ghi được.
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=1048576-' \
  -H 'If-Range: "v42"' \
  http://127.0.0.1:8080/downloads/large.bin
```

Nếu ETag khớp, thường nhận `206` với `Content-Range: bytes 1048576-8388607/8388608`. Nếu ETag không khớp, thường nhận full `200`.

### 7.3. Cố ý gửi validator cũ

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=1048576-' \
  -H 'If-Range: "old-version-never-matches"' \
  http://127.0.0.1:8080/downloads/large.bin
```

Kỳ vọng server trả `200 OK` toàn bộ. Mục tiêu là hiểu lý do **phải bỏ phần tải dở** khi phiên bản không còn tương thích.

### 7.4. Dùng trình tải hỗ trợ resume

`curl` có tùy chọn lấy offset từ kích thước file đã tồn tại:

```bash
# /tmp/large-copy.bin đã chứa một phần đầu của đúng file.
curl -C - -o /tmp/large-copy.bin \
  http://download.example.test:8080/downloads/large.bin
```

`-C -` không tự chứng minh phần sẵn có là đúng phiên bản file. Cần kiểm tra response, lỗi, validator và checksum toàn file hoàn chỉnh. Không dùng URL động thay đổi nội dung tùy ý để append dữ liệu.

## 8. Download qua reverse proxy và upstream

Khi file nằm ở backend hoặc object storage, Nginx là HTTP reverse proxy:

```mermaid
flowchart LR
    C["Client: Range, If-Range"] --> N["Nginx proxy"]
    N --> B["Backend hoặc storage HTTP"]
    B --> N
    N --> C
```

Ví dụ Nginx đứng trước backend `127.0.0.1:9000`:

```nginx
# Hai khối này được đặt trong http { ... }.
upstream download_backend {
    server 127.0.0.1:9000;
    keepalive 16;
}

server {
    listen 8080;
    server_name download.example.test;

    location /downloads/ {
        # Giữ nguyên path /downloads/... trong tình huống không rewrite.
        proxy_pass http://download_backend;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Forwarded-Proto $scheme;
        # Tránh gửi Connection: close khi muốn tái sử dụng upstream connection.
        proxy_set_header Connection "";

        proxy_connect_timeout 3s;
        proxy_read_timeout 60s;

        # Streaming một cách trực tiếp hơn, không dùng proxy cache trong ví dụ.
        proxy_buffering off;
    }
}
```

Với `proxy_pass http://download_backend;` (không có phần URI), request gốc thường được chuyển nguyên khi không có rewrite trước đó. Nếu dùng `proxy_pass http://download_backend/;`, Nginx có thể thay tiền tố `/downloads/` bằng `/`; backend sẽ thấy path khác. Cần đối chiếu route thật thay vì tự ý đổi dấu slash.

### 8.1. Chuyển Range và If-Range thế nào?

Nginx HTTP proxy thường chuyển tiếp các request header của client nếu không bị một directive/module điều chỉnh. Tuy nhiên, không nên khẳng định backend nhận Range chỉ vì phía client đã gửi. Hãy kiểm tra header ở backend echo/log.

Nếu cần đặt rõ hai header ở một `location` không dùng chiến lược Range/cache đặc biệt, có thể dùng:

```nginx
proxy_set_header Range $http_range;
proxy_set_header If-Range $http_if_range;
```

Giá trị rỗng thường khiến Nginx không phát header đó. **Không ép chuyển Range gốc** khi đang dùng `slice` hoặc một module đã xây dựng Range mới, vì có thể phá logic cache hoặc các phần con của response.

### 8.2. Khi upstream không hỗ trợ Range

Backend có thể bỏ qua `Range` và trả `200` toàn file. Nginx có thể chuyển response ấy về client; trong một số cấu hình, nó cũng có cơ chế xử lý byte-range ở tầng proxy. Nhưng **không** tự tạo header `Content-Range` cố định, không tự đổi status sang `206` nếu body không đúng khoảng byte.

Directive `proxy_force_ranges on;` có thể cho phép xử lý byte-range cho response proxy kể cả khi upstream không quảng bá `Accept-Ranges`. Sử dụng nó cần kiểm thử kỹ biểu diễn nội dung, độ dài, validator, buffering và backend thật. Nếu sản phẩm bắt buộc tải tiếp hiệu quả, tốt nhất để backend/storage có khả năng trả Range đúng hợp đồng.

### 8.3. Kiểm tra phản hồi ở từng chặng

Thực hiện cùng một request:

```bash
# Trực tiếp tới backend (điều chỉnh route thực tế).
curl -sS -D - -o /dev/null \
  -H 'Range: bytes=0-1023' \
  http://127.0.0.1:9000/downloads/large.bin

# Qua Nginx.
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=0-1023' \
  http://127.0.0.1:8080/downloads/large.bin
```

Nếu backend trả 206 còn Nginx trả 200, tìm xem có `proxy_cache`, `proxy_set_header Range`, rewrite, module hoặc trạng thái cache làm thay đổi hành vi. Nếu cả hai trả 200, cần xác minh nguồn phát có hỗ trợ byte-range hay không.

## 9. Buffering, streaming và timeout

### 9.1. proxy_buffering on/off

`proxy_buffering` điều khiển cách Nginx đệm **response từ upstream**:

| Cấu hình | Hành vi thường gặp | Đánh đổi |
| --- | --- | --- |
| `proxy_buffering on;` | Nginx nhận và lưu một phần response trong buffer RAM, có thể dùng file tạm trên đĩa | Giúp upstream giải phóng kết nối sớm hơn khi client chậm, nhưng tăng nhu cầu I/O/buffer |
| `proxy_buffering off;` | Nginx chuyển dữ liệu dần khi nhận từ backend | Có thể giảm mức đệm và latency đầu, nhưng backend có thể phải giữ kết nối lâu hơn cho client chậm |

**Bật buffering không có nghĩa toàn bộ file hàng GiB nằm trong RAM.** Nginx dùng các buffer và cơ chế file tạm. **Tắt buffering không có nghĩa mọi tầng hết buffer**, vì socket, TLS, CDN và ứng dụng vẫn có buffer riêng.

Các directive như `proxy_buffers`, `proxy_buffer_size`, `proxy_max_temp_file_size` và `proxy_temp_file_write_size` liên quan đến cách Nginx dùng buffer và file tạm. Đặc biệt, `proxy_max_temp_file_size 0;` không giới hạn độ lớn file mà client được phép download; nó can thiệp cơ chế ghi file tạm khi proxy buffering.

`proxy_request_buffering` lại điều khiển **request body client gửi tới upstream** (thường liên quan upload), không phải giải pháp trực tiếp cho việc streaming **response tải xuống**.

### 9.2. Timeout thường không phải thời hạn tải toàn file

Ví dụ:

```nginx
proxy_connect_timeout 3s;
proxy_read_timeout 60s;
send_timeout 60s;
```

- `proxy_connect_timeout` giới hạn việc thiết lập kết nối tới upstream.
- `proxy_read_timeout` thường giới hạn khoảng thời gian **giữa các lần đọc** dữ liệu từ upstream, không phải “file phải tải xong trong 60 giây”.
- `send_timeout` liên quan khoảng chờ gửi dữ liệu tới client, không phải thời hạn tổng của cả download.

Một download dài nhiều phút có thể hoàn toàn hợp lệ nếu dữ liệu vẫn tiến triển. Cần xét timeout ở CDN, load balancer, backend, trình duyệt và proxy; chỉ tăng một timeout Nginx chưa chắc xử lý được sự cố.

### 9.3. Giới hạn tốc độ byte khác giới hạn request

`limit_rate` có thể giới hạn tốc độ gửi response:

```nginx
location /downloads/ {
    root /srv/www;
    limit_rate 1m;
}
```

`limit_rate` tác động tốc độ truyền của **mỗi request**; nó không tự đảm bảo tổng băng thông trên mọi kết nối của một người dùng. `limit_req` giới hạn **tốc độ request**, không trực tiếp giới hạn tổng byte. Nếu client tải song song nhiều range, cần đánh giá cả `limit_conn` và các giới hạn vận hành khác.

## 10. Range kết hợp cache: cần đồng nhất phiên bản và biểu diễn

Tải file lớn nhiều lần có thể hưởng lợi từ `proxy_cache` hoặc CDN, nhưng cache làm xuất hiện câu hỏi mới:

- Cache đang lưu full `200` hay partial `206`?
- Cache key phân biệt URL, query, version và những yếu tố ảnh hưởng representation chưa?
- Những mảnh byte lấy từ cache có **cùng ETag/phiên bản** không?
- File có dữ liệu riêng theo người dùng, session hoặc signed URL không?
- Có `Content-Encoding` thay đổi theo `Accept-Encoding` hay tầng proxy không?
- Khi file được cập nhật, cơ chế invalidation/purge xử lý mọi mảnh ra sao?

Không nên tự lưu body 206 vào một cache key chung cho cả file rồi phát lại như toàn bộ nội dung. Nginx có cơ chế cache và xử lý Range riêng; phải kiểm thử cả cache hit/miss, 206/200/416, validator và thay đổi phiên bản.

### 10.1. Module slice (nâng cao)

`ngx_http_slice_module` có thể chia biểu diễn lớn thành các **slice** để tải/cache theo các đoạn. Module này không phải bản build Nginx nào cũng có; cần kiểm tra build và tài liệu phiên bản thực tế.

Khung cấu hình tham khảo, **chưa phải file hoàn chỉnh để deploy**:

```nginx
# Giả định http đã có proxy_cache_path tạo zone download_cache
# và Nginx đã hỗ trợ ngx_http_slice_module.
location /downloads/ {
    slice 1m;

    proxy_cache download_cache;
    proxy_cache_key "$scheme$proxy_host$request_uri$slice_range";
    proxy_cache_valid 200 206 1h;

    proxy_set_header Range $slice_range;
    proxy_pass http://download_backend;
}
```

`$slice_range` biểu thị khoảng của slice đang được xử lý, phải đưa vào cache key để các slice không trùng cache entry. Khi đã dùng slice, **không ghi đè `Range` bằng `$http_range`** vì sẽ làm sai request slice. Cần thiết kế thêm khả năng backend hỗ trợ byte-range, cache zone, bảo mật, TTL, ETag, invalidation và các giới hạn của slice với tính năng cache nền nếu dùng.

### 10.2. File riêng với X-Accel-Redirect

Nếu backend phải kiểm tra quyền trước khi tải, có thể để Nginx thực hiện phần truyền file sau khi backend chấp thuận. Backend trả `X-Accel-Redirect` tới một location `internal`:

```nginx
server {
    listen 8080;
    server_name download.example.test;

    # Backend kiểm tra quyền đối với report ID.
    location /api/downloads/ {
        proxy_pass http://auth_backend;
        proxy_set_header Host $host;
    }

    # Không được truy cập trực tiếp qua URI public.
    location /protected-files/ {
        internal;
        alias /srv/private-downloads/;
        max_ranges 1;
    }
}
```

Sau khi xác nhận người dùng có quyền, backend có thể trả:

```http
X-Accel-Redirect: /protected-files/report-123.bin
```

Nginx xử lý internal redirect và gửi file nếu đường dẫn ánh xạ hợp lệ. Cơ chế này có thể kết hợp phục vụ static Range, nhưng **phải thử thực tế qua đường `/api/downloads/`**, không chỉ gọi location nội bộ.

`internal` ngăn request từ client truy cập trực tiếp location ấy, **không thay** xác thực/ủy quyền ở backend hoặc kiểm soát file path/symlink. Backend không được ghép chuỗi file do client tự nhập vào `X-Accel-Redirect` mà chưa xác thực và chuẩn hóa.

## 11. Bảo vệ tính toàn vẹn, quyền truy cập và tài nguyên

### 11.1. Mỗi Range request vẫn cần được phép truy cập

Một request xin `bytes=1048576-` vẫn là request tải tài nguyên. Nếu file yêu cầu xác thực, ứng dụng phải kiểm tra trên từng request theo chính sách. Không cho phép tải các đoạn còn lại bằng một URL/credential đã hết hiệu lực nếu hợp đồng bảo mật không cho phép.

Cache cần phân biệt dữ liệu của nhiều người dùng; cấu hình sai `Cache-Control`, `Vary` hoặc cache key có thể làm rò rỉ dữ liệu riêng tư. URL ký số, cookie, bearer token và quyền theo đối tượng cần được xử lý ở tầng phù hợp.

### 11.2. URL bất biến giúp tránh ghép nhầm

Thay vì ghi đè file phát hành tại cùng một URL trong lúc client đang tải:

1. Tạo bản file mới hoàn chỉnh.
2. Xác nhận kích thước, checksum, quyền file.
3. Công bố dưới URL/tên file có phiên bản hoặc hash.
4. Cập nhật manifest hoặc đường dẫn tham chiếu.
5. Duy trì bản cũ trong thời gian hỗ trợ download/resume hợp lý.

Trong hệ thống export, có thể tạo file tạm gắn với export ID và TTL. Nếu file thay đổi trong khi đọc, `If-Range`/ETag không thể cứu được mọi sự cố lưu trữ thiếu nhất quán; cần một thiết kế phát hành nội dung ổn định.

### 11.3. Range không phải cơ chế chống quá tải duy nhất

Client có thể gửi nhiều dải hoặc mở nhiều kết nối để tải đồng thời. `max_ranges` hạn chế số dải mỗi request ở nơi Nginx tự xử lý Range, nhưng không thay thế `limit_req`, `limit_conn`, auth, quota, timeout và giới hạn tài nguyên. Chọn giới hạn theo ứng dụng thật: với công cụ tải tiếp đơn giản, một dải mỗi request thường đã đủ.

### 11.4. Đừng trộn byte của các Content-Encoding

Dải byte trên response `Content-Encoding: gzip` không giống dải tương ứng ở response không nén. Khi download ZIP, video hoặc archive vốn đã nén, thường không cần thêm nén HTTP. Nếu có nén biến thể, validator và cache phải nhận diện đúng từng representation để client không nối nhầm.

## 12. Logging và chẩn đoán vấn đề Range

Cần ghi lại Range mà client yêu cầu, status đã trả và byte thực tế đã gửi. Ví dụ trong `http`:

```nginx
log_format download_range
    '$remote_addr "$request" '
    'status=$status range="$http_range" '
    'sent_range="$sent_http_content_range" '
    'body_bytes_sent=$body_bytes_sent '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time';

server {
    listen 8080;
    server_name download.example.test;

    access_log /var/log/nginx/download-range.log download_range;

    location /downloads/ {
        root /srv/www;
        max_ranges 1;
    }
}
```

| Biến | Ý nghĩa |
| --- | --- |
| `$http_range` | Range header ở request client, có thể không tồn tại |
| `$status` | HTTP status cuối Nginx gửi client |
| `$sent_http_content_range` | Content-Range Nginx thực sự gửi, nếu có |
| `$body_bytes_sent` | Số byte **body** đã gửi cho client |
| `$upstream_status` | Status phía backend, nếu có |
| `$upstream_response_time` | Thời gian phản hồi phía upstream theo đo đạc Nginx |
| `$request_time` | Thời gian xử lý request phía Nginx |

Trong trường hợp file tĩnh, trường upstream thường trống hoặc `-`. Với reverse proxy, cần thêm bằng chứng ở backend để xem server trả 206 thật hay Nginx đã đổi hành vi. Nếu client cắt kết nối, số byte gửi có thể thấp hơn `Content-Length` dự kiến.

**Lưu ý an toàn:** URL download hoặc query có thể chứa signed token/định danh riêng tư; không ghi và chia sẻ log chứa toàn bộ thông tin nhạy cảm một cách tùy tiện. Chọn retention và quyền truy cập phù hợp.

### 12.1. Bảng triệu chứng

| Hiện tượng | Khả năng | Cách kiểm chứng |
| --- | --- | --- |
| Gửi Range nhưng luôn nhận 200 | Server bỏ qua Range; `max_ranges`; If-Range không khớp; proxy/cache sửa request | Đối chiếu status, Content-Range và validator |
| Nhận 206 nhưng file ghép bị hỏng | Append sai vị trí; trộn version; nén khác nhau; thiếu checksum | Kiểm tra Content-Range từng mảnh và hash cuối |
| Nhận 416 | Offset vượt file, file bị rút ngắn, metadata tải dở sai | Xem `Content-Range: bytes */N` |
| Backend trực tiếp 206, qua Nginx 200 | Proxy/cache/header/rewrite khác nhau | Gửi cùng request qua từng hop |
| Download lớn gây disk I/O cao | Proxy buffering dùng temp file, cache lớn | Đo temp files, disk usage, buffered responses |
| Backend chậm, 504 | Khoảng chờ upstream quá lâu, backend treo, lỗi đường truyền | Error log, `proxy_read_timeout`, backend log |
| Client chậm làm giữ kết nối upstream | Proxy buffering off hoặc nhiều client đồng thời | Đo số connection và thời gian mỗi request |
| File cá nhân bị tải ngoài luồng auth | Static root công khai, thiếu `internal`, backend bypass | Thử direct URL, kiểm tra quyền và routing |
| Mảnh từ cache sai phiên bản | Cache key, ETag, invalidation chưa nhất quán | Test hit/miss và phiên bản |
| Lỗi chỉ sau CDN | CDN sửa encoding/cache/Range | So sánh origin, Nginx và CDN |

### 12.2. Quy trình debug ngắn

1. Xác nhận file tồn tại, chiều dài, phiên bản và quyền truy cập.
2. Kiểm tra full GET (200), ETag, Last-Modified, Content-Encoding.
3. Thử `Range: bytes=0-0` và `Range: bytes=0-1023`.
4. Thử offset vượt cuối để kiểm tra phản hồi 416.
5. Thử `If-Range` với validator khớp và không khớp.
6. So sánh response từ backend, Nginx và CDN.
7. Kiểm tra số byte đã nhận, thứ tự ghép và checksum file cuối.

## 13. Bài tập thực hành

### Bài tập A: tính Content-Range

File dài 10.000 byte, client gửi:

```http
Range: bytes=2500-4999
```

**Yêu cầu:** tính byte đầu, byte cuối, độ dài body và giá trị Content-Range.

**Đáp án:** các byte 2500 tới 4999, tổng `4999 - 2500 + 1 = 2500` byte. Header là `Content-Range: bytes 2500-4999/10000`.

### Bài tập B: dự đoán mã trạng thái

Giả sử file 8 MiB ổn định và Nginx hỗ trợ Range:

| Request | Kết quả thường gặp |
| --- | --- |
| Không có Range | `200 OK`, toàn file |
| `Range: bytes=0-0` | `206`, 1 byte |
| `Range: bytes=-512` | `206`, 512 byte cuối |
| `Range: bytes=8388608-` | `416`, không còn byte nào ở offset này |
| `Range: bytes=0-99999999` | `206`, phần hợp lệ cắt tới cuối |
| `Range: bytes=0-99,200-299` khi `max_ranges 1` | Có thể được coi là GET đầy đủ và trả 200 |

### Bài tập C: sửa trình tải resume bị lỗi

Client đã tải byte `0-1048575` của version A. Nó gửi Range cho phần còn lại nhưng nhận `200 OK` của version B, rồi append vào bản A.

**Yêu cầu:** mô tả cách sửa.

**Gợi ý:** lưu validator khi tải phần đầu, gửi `If-Range` cùng Range, chỉ append khi nhận `206` đúng offset, bỏ phần tải dở nếu nhận `200` toàn bộ, kiểm tra `416` và hash hoàn chỉnh.

### Bài tập D: chọn buffering

Một backend phải truyền file 3 GiB đến hàng trăm client chậm. Có người đề nghị `proxy_buffering off;` toàn hệ thống để tránh file tạm.

**Yêu cầu:** đánh giá hai mặt của quyết định.

**Đáp án định hướng:** có thể giảm việc đệm response/tạm ghi đĩa trong một số tình huống nhưng kéo dài thời gian backend bị giữ kết nối vì client chậm. Cần đo RAM, temp disk, upstream connections, throughput và độ trễ. Nên cân nhắc phục vụ file tĩnh hoặc cache/storages chuyên trách khi nội dung đã hoàn tất.

### Bài tập E: file riêng có hỗ trợ Range

API tạo báo cáo theo người dùng. Hãy đề xuất cách backend xác thực quyền nhưng không tự stream toàn bộ file lớn.

**Đáp án định hướng:** backend xác thực report ID và quyền, chọn file an toàn, trả `X-Accel-Redirect` tới location `internal`. Nginx phục vụ file và Range theo policy; kiểm thử cả đường đi đã xác thực và việc client không thể gọi trực tiếp URI internal.

### Bài tập F: CDN làm hỏng checksum

File tải trực tiếp qua Nginx thành công, nhưng qua CDN thì resume tạo file sai hash.

**Gợi ý kiểm tra:** Content-Encoding/Vary, ETag/If-Range, status 206/Content-Range qua từng hop, cache key, invalidation, việc CDN biến đổi representation và cách client ghép từng phần.

## 14. Checklist trước khi triển khai

- [ ] URL/version của file ổn định đủ lâu cho download/resume.
- [ ] Full GET và các header Content-Type, Content-Length/ETag/Last-Modified được xác minh.
- [ ] Đã thử Range đầu, giữa, suffix, vượt cuối và multi-range theo chính sách.
- [ ] Client kiểm tra response 206 và Content-Range trước khi append.
- [ ] Client không nối response 200 toàn bộ vào file tải dở.
- [ ] Static root/alias, file permission, `sendfile` và `max_ranges` được kiểm tra.
- [ ] Với reverse proxy, Range/If-Range và status upstream được xác minh.
- [ ] Buffering, timeout, cache và giới hạn băng thông được đo theo workload.
- [ ] Tài nguyên riêng có auth cho mỗi request, tránh cache trộn người dùng.
- [ ] Content-Encoding, ETag và checksum nhất quán giữa các lần tải.
- [ ] Có log để quan sát status, Range, Content-Range, byte gửi và lỗi 502/504.
- [ ] `nginx -t` thành công; reload có kiểm soát và smoke test trên đường đi thật.

---

### Ghi nhớ

HTTP byte-range cho phép client yêu cầu một phần file bằng `Range` và nhận `206 Partial Content` với `Content-Range`. Khi khoảng không hợp lệ có thể nhận `416`; khi Range bị bỏ qua hoặc `If-Range` không khớp, client có thể nhận `200` toàn bộ. Vì vậy **tải tiếp an toàn luôn kiểm tra status, offset và phiên bản nội dung**.

Nginx có thể gửi file tĩnh trực tiếp hoặc proxy download từ backend. Cần kết hợp Range với `sendfile`, buffering, timeout, cache, giới hạn tài nguyên, phân quyền và quan sát. Một bài kiểm thử đầy đủ phải xác nhận byte thực tế, độ dài, validator và checksum file hoàn chỉnh từ đầu đến cuối.
