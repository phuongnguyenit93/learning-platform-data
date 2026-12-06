# Nén gzip, loại nội dung cần nén và chi phí CPU

Một trang web có thể gửi hàng trăm kilobyte HTML, CSS, JavaScript và JSON cho mỗi lượt truy cập. Phần lớn nội dung dạng văn bản có nhiều mẫu lặp, vì vậy có thể nén trước khi truyền qua mạng. Nginx hỗ trợ HTTP gzip bằng module `ngx_http_gzip_module`: client thông báo khả năng giải nén qua `Accept-Encoding`, Nginx chọn response phù hợp và đánh dấu body đã nén bằng `Content-Encoding: gzip`.

Nén giúp giảm số byte truyền, có thể rút ngắn thời gian tải khi băng thông là nút thắt. Đổi lại, Nginx phải dùng CPU và bộ nhớ để nén response. Nếu nén ảnh JPEG, video MP4 hoặc file ZIP vốn đã được nén, kích thước thường giảm rất ít, đôi khi còn tăng. Vì vậy, cấu hình tốt cần chọn đúng MIME type, ngưỡng kích thước và mức nén theo đặc điểm nội dung cũng như năng lực CPU.

Bài thuộc chương **Hiệu năng** của module `NETWORK_PROXY_NGINX`. Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Trọng tâm ở đây là **nén gzip cho response HTTP, lựa chọn loại nội dung nên nén và cân bằng lợi ích băng thông với chi phí CPU**.

Sau khi học, bạn có thể:

- Mô tả content negotiation qua `Accept-Encoding` và `Content-Encoding`.
- Bật gzip bằng `gzip` và chọn MIME type bằng `gzip_types`.
- Phân biệt MIME type với phần mở rộng file.
- Điều chỉnh `gzip_min_length`, `gzip_comp_level`, `gzip_buffers` và `gzip_http_version`.
- Hiểu `gzip_proxied`, `gzip_vary` và `gzip_disable`.
- Chọn nội dung nên nén và nội dung nên giữ nguyên.
- Đánh giá chi phí CPU, dung lượng truyền, độ trễ và mức nén.
- Dùng file gzip tạo sẵn với `gzip_static` khi phù hợp.
- Quan sát `$gzip_ratio`, response headers và log để đo hiệu quả.
- Kiểm thử gzip với `curl` và so sánh response có/không nén.

## 1. HTTP gzip giải quyết điều gì?

Nén HTTP là cách mã hóa body response trước khi gửi cho client. Với nội dung văn bản, các chuỗi lặp, khoảng trắng, tên thuộc tính và cú pháp thường tạo nhiều dư thừa. Gzip dùng thuật toán DEFLATE để biểu diễn nội dung đó bằng ít byte hơn.

Ví dụ một file JSON có kích thước 300 KB có thể còn 35 KB sau khi nén, tùy cấu trúc dữ liệu. Client giải nén response rồi sử dụng JSON gốc như bình thường.

### 1.1. Luồng content negotiation

Client gửi danh sách encoding mà nó hỗ trợ:

```http
GET /assets/app.js HTTP/1.1
Host: www.example.test
Accept-Encoding: gzip, br
```

Nếu Nginx chọn gzip, response có dạng:

```http
HTTP/1.1 200 OK
Content-Type: application/javascript
Content-Encoding: gzip
Vary: Accept-Encoding
```

Body response là dữ liệu gzip. Browser tự giải nén trước khi thực thi JavaScript.

```mermaid
sequenceDiagram
    participant C as Browser
    participant N as Nginx
    participant F as File/Backend
    C->>N: GET /assets/app.js<br/>Accept-Encoding: gzip
    N->>F: Lấy representation gốc
    F-->>N: JavaScript bytes
    Note over N: gzip filter nén response
    N-->>C: Content-Encoding: gzip<br/>Vary: Accept-Encoding<br/>Compressed body
    Note over C: Browser giải nén và dùng JavaScript
```

### 1.2. Accept-Encoding và Content-Encoding

| Header | Hướng | Ý nghĩa |
| --- | --- | --- |
| `Accept-Encoding` | Request | Client thông báo những content encoding nó có thể giải nén |
| `Content-Encoding` | Response | Server thông báo encoding đã áp dụng lên representation |
| `Vary` | Response | Cache biết response có thể khác theo request header nào |

Ví dụ client gửi:

```http
Accept-Encoding: gzip, br;q=0.8, identity;q=0.5
```

Client ưu tiên gzip hơn br trong ví dụ này. Giá trị `q` thể hiện trọng số ưu tiên từ 0 đến 1. Server vẫn có thể chọn representation không nén nếu phù hợp và được client chấp nhận.

Nếu client không quảng bá gzip, Nginx không nên gửi body gzip cho client đó. Đừng ép nén bằng cách tự thêm `Content-Encoding: gzip` nếu body thực tế chưa được nén.

### 1.3. Content-Encoding không phải Transfer-Encoding

`Content-Encoding` mô tả cách mã hóa representation, ví dụ gzip. `Transfer-Encoding` mô tả cách đóng gói thông điệp trên một hop của HTTP/1.1, ví dụ chunked transfer.

Một response có thể đồng thời có body gzip và được truyền theo chunked encoding. Hai header giải quyết hai lớp khác nhau.

Khi có `Content-Encoding: gzip`, metadata như `Content-Length` (nếu có) thường mô tả số byte của representation đã nén, không phải kích thước body gốc.

### 1.4. Gzip chỉ nén response body

`ngx_http_gzip_module` là response filter. Nó nén body phản hồi từ static file handler hoặc upstream khi response thỏa điều kiện. Nó không tự giải nén request body người dùng gửi lên và không thay thế xử lý upload.

Nginx cũng không cần client cài phần mềm riêng: các browser hiện đại hỗ trợ gzip và tự xử lý content encoding.

## 2. Nginx gzip module và cách kiểm tra

Module `ngx_http_gzip_module` nén response bằng gzip. Module được build mặc định trong cấu hình Nginx thông thường; có thể bị loại khỏi binary bằng tùy chọn `--without-http_gzip_module` khi build source. Zlib là thư viện cần cho module này.

Kiểm tra binary:

```bash
nginx -v
nginx -V
nginx -t
```

Trong output `nginx -V`, xem configure arguments. Nếu binary được build không có gzip module, cần cài package/build phù hợp. Không giả định mọi bản Nginx đóng gói tùy chỉnh đều giống nhau.

### 2.1. Bật gzip ở cấp http

Cấu hình đơn giản:

```nginx
http {
    gzip on;
    gzip_vary on;

    gzip_types
        text/plain
        text/css
        application/javascript
        application/json
        application/xml
        image/svg+xml;
}
```

- `gzip on` bật bộ lọc gzip.
- `gzip_types` liệt kê MIME type bổ sung ngoài `text/html`.
- `gzip_vary on` thêm `Vary: Accept-Encoding` để cache phân biệt response nén và không nén.

Response `text/html` luôn được xem là loại gzip, kể cả khi không liệt kê trong `gzip_types`.

### 2.2. gzip_types nhận MIME type, không nhận phần mở rộng

Đúng:

```nginx
gzip_types text/css application/json image/svg+xml;
```

Không đúng:

```nginx
gzip_types css js json svg;
```

Nginx quyết định MIME type dựa trên cấu hình `types` và `default_type`. Ví dụ file `.js` thường có Content-Type là `application/javascript` hoặc một MIME JavaScript tương ứng tùy bảng MIME; nếu MIME thực tế không nằm trong `gzip_types`, file sẽ không được nén chỉ vì tên kết thúc bằng `.js`.

Kiểm tra response header thay vì chỉ nhìn phần mở rộng file:

```bash
curl -I https://www.example.test/assets/app.js
```

### 2.3. Cấu hình MIME type

Nginx thường nạp bảng MIME bằng directive `include mime.types`. Ví dụ:

```nginx
http {
    include mime.types;
    default_type application/octet-stream;
}
```

Nếu MIME type bị ánh xạ sai, lựa chọn `gzip_types` cũng có thể sai. Không đặt mọi file thành `text/plain` chỉ để làm chúng được nén; hãy giữ Content-Type đúng để browser xử lý nội dung an toàn và chính xác.

### 2.4. Phạm vi áp dụng

Các directive gzip có thể được đặt ở context `http`, `server` hoặc `location` theo tài liệu của từng directive. Cấu hình ở cấp `http` áp dụng rộng; location cụ thể có thể tắt gzip cho endpoint nhạy cảm hoặc có đặc tính riêng.

Ví dụ tắt gzip cho route nhạy cảm:

```nginx
location /account/ {
    gzip off;
    proxy_pass http://account_backend;
}
```

Ví dụ này minh họa phạm vi cấu hình. Cần đánh giá response thực tế và nguy cơ bảo mật trước khi quyết định route nào phải tắt nén.
## 3. Các directive gzip quan trọng

### 3.1. gzip

`gzip on` bật nén gzip. Mặc định là `off`.

```nginx
http {
    gzip on;
}
```

Bật gzip không có nghĩa mọi response đều được nén. Nginx còn xét khả năng của client, MIME type, độ dài response, HTTP version, cấu hình cho proxied request và một số điều kiện khác.

### 3.2. gzip_types

`gzip_types` chọn MIME type được nén thêm ngoài `text/html`.

```nginx
gzip_types
    text/plain
    text/css
    application/javascript
    text/javascript
    application/json
    application/xml
    text/xml
    image/svg+xml
    application/wasm;
```

Danh sách cần khớp với Content-Type thực tế. Nếu upstream trả `application/problem+json`, nó không tự động khớp `application/json`; có thể thêm MIME type cụ thể nếu cần.

Giá trị đặc biệt `*` khớp mọi MIME type, nhưng thường không nên dùng ở cấu hình production tổng quát vì có thể nén cả ảnh, video, file nén hoặc binary không có lợi.

### 3.3. gzip_min_length

`gzip_min_length` đặt kích thước response tối thiểu để nén. Mặc định là 20 byte. Nginx xác định kích thước dựa trên response header `Content-Length`; vì vậy response không có `Content-Length` sẽ không thỏa điều kiện ngưỡng này và thường không được nén.

Ví dụ:

```nginx
gzip_min_length 1024;
```

Cấu hình này đặt ngưỡng 1 KiB. Response nhỏ hơn ngưỡng thường không được nén vì chi phí header gzip và CPU có thể không đáng so với số byte tiết kiệm.

Không đặt ngưỡng quá cao cho mọi hệ thống. HTML nhỏ có thể vẫn nén có lợi khi số request lớn hoặc mạng chậm; hãy đo dữ liệu thực tế.

### 3.4. gzip_comp_level

`gzip_comp_level` đặt mức nén từ 1 tới 9. Mặc định là 1.

```nginx
gzip_comp_level 4;
```

- Mức thấp thường nén nhanh hơn, tiêu tốn ít CPU hơn.
- Mức cao thường tìm cách giảm kích thước nhiều hơn nhưng cần nhiều CPU hơn.
- Chênh lệch kích thước giữa các mức có thể nhỏ, tùy dữ liệu.
- Mức cao không đảm bảo thời gian tải end-to-end tốt hơn nếu CPU trở thành nút thắt.

Mức 3 hoặc 4 thường là điểm bắt đầu để benchmark cho nội dung văn bản động, nhưng không có giá trị tối ưu chung cho mọi ứng dụng. Nginx mặc định mức 1 vì chi phí CPU thấp là lựa chọn an toàn khi chưa đo.

### 3.5. gzip_buffers

`gzip_buffers` đặt số lượng và kích thước buffer dùng để nén response.

```nginx
gzip_buffers 16 8k;
```

Mặc định thường là 32 buffer 4 KiB hoặc 16 buffer 8 KiB, tùy page size của hệ thống. Đây là cấu hình bộ đệm cho quá trình nén, không phải cache response và cũng không phải giới hạn kích thước file được nén.

Tăng buffer không tự động làm gzip nhanh hơn. Chỉ thay đổi khi có số liệu về memory pressure, response lớn, throughput hoặc dấu hiệu buffer gây hạn chế. Cần tính cả số request đồng thời vì bộ nhớ sử dụng có thể tăng theo concurrency.

### 3.6. gzip_http_version

`gzip_http_version` đặt HTTP version tối thiểu của request để response được nén. Mặc định là 1.1.

```nginx
gzip_http_version 1.1;
```

Đa số website hiện đại có thể giữ mặc định. Chỉ hạ ngưỡng xuống HTTP/1.0 khi phải hỗ trợ client/proxy cũ và đã kiểm thử.

### 3.7. gzip_vary

`gzip_vary on` yêu cầu Nginx thêm header:

```http
Vary: Accept-Encoding
```

Một URL có thể có hai representation: bản gzip và bản identity (không nén). Shared cache cần biết response thay đổi theo `Accept-Encoding`; nếu không, cache có thể trả representation gzip cho client không hỗ trợ hoặc lưu đè bản identity bằng bản gzip.

Với website có CDN hoặc reverse proxy cache, `gzip_vary on` là cấu hình nên cân nhắc khi dùng content negotiation. Kiểm tra CDN có tôn trọng `Vary` và cache key thực tế không.

### 3.8. gzip_proxied

`gzip_proxied` điều khiển việc nén response cho request proxied theo một số điều kiện. Nginx xác định request là proxied dựa trên sự hiện diện của request header `Via`. Giá trị mặc định là `off`.

Ví dụ:

```nginx
gzip_proxied expired no-cache no-store private auth;
```

Các tham số thường dùng:

| Tham số | Điều kiện |
| --- | --- |
| `off` | Không nén response cho request proxied |
| `expired` | Response có Expires cho biết không còn fresh |
| `no-cache` | Response có Cache-Control: no-cache |
| `no-store` | Response có Cache-Control: no-store |
| `private` | Response có Cache-Control: private |
| `no_last_modified` | Response không có Last-Modified |
| `no_etag` | Response không có ETag |
| `auth` | Request có Authorization |
| `any` | Cho phép nén mọi request proxied |

`gzip_proxied any` là lựa chọn rộng. Chỉ bật khi bạn muốn gzip cả response proxied và đã kiểm tra tương thích với cache/upstream. Directive này không có nghĩa “bật gzip khi location có proxy_pass” trong mọi trường hợp; điều kiện Via header là chi tiết cần nhớ.

### 3.9. gzip_disable

`gzip_disable` tắt gzip cho request có User-Agent khớp regular expression.

Ví dụ tài liệu thường minh họa mask cũ `msie6` cho một số trình duyệt legacy:

```nginx
gzip_disable msie6;
```

Trong môi trường hiện đại thường không cần ngoại lệ này. User-Agent có thể bị giả mạo và không phải tín hiệu bảo mật đáng tin cậy. Chỉ thêm ngoại lệ khi có client cũ được xác định rõ và có kiểm thử.
## 4. Chọn loại nội dung nào nên nén?

Nguyên tắc chung: nén nội dung có nhiều dư thừa, giữ nguyên nội dung đã được nén bằng định dạng chuyên dụng hoặc có entropy cao.

### 4.1. Nhóm thường có lợi

| Loại nội dung | MIME type ví dụ | Khuyến nghị | Lý do |
| --- | --- | --- | --- |
| HTML | `text/html` | Nén | Có tag, thuộc tính, khoảng trắng và chuỗi lặp; Nginx luôn xem HTML là gzip type |
| CSS | `text/css` | Nén | Nhiều selector, dấu câu và tên thuộc tính lặp |
| JavaScript | `application/javascript`, `text/javascript` | Nén | Mã nguồn có nhiều token và chuỗi lặp |
| JSON | `application/json` | Nén | Key, dấu ngoặc, dấu phẩy và tên field lặp |
| XML | `application/xml`, `text/xml` | Nén | Tag và cấu trúc lặp |
| Text/CSV | `text/plain`, `text/csv` | Nén | Văn bản và delimiter lặp |
| SVG | `image/svg+xml` | Nén | SVG là văn bản XML |
| WebAssembly | `application/wasm` | Đo thử | Binary có thể nén tốt, nhưng cần đo CPU và kích thước thực |

### 4.2. Nhóm thường không có lợi

| Loại nội dung | MIME type ví dụ | Khuyến nghị | Lý do |
| --- | --- | --- | --- |
| JPEG | `image/jpeg` | Không nén lại | Đã dùng nén mất dữ liệu |
| PNG | `image/png` | Thường không nén lại | Đã có bộ lọc và DEFLATE trong định dạng |
| WebP/AVIF | `image/webp`, `image/avif` | Không nén lại | Đã được tối ưu/nén ở định dạng ảnh |
| MP4/WebM | `video/mp4`, `video/webm` | Không nén lại | Video đã được nén bằng codec |
| MP3/AAC | `audio/mpeg`, `audio/aac` | Không nén lại | Audio đã nén |
| ZIP/GZIP | `application/zip`, `application/gzip` | Không nén lại | Đã là archive/compressed stream |
| WOFF2 | `font/woff2` | Không nén lại | Định dạng font đã nén |
| DOCX/XLSX/PPTX | OpenXML MIME type | Thường không nén lại | Các định dạng này là container ZIP |

Đây là khuyến nghị ban đầu, không phải luật tuyệt đối cho mọi file. Một số file PDF hoặc binary có thể chứa nhiều dữ liệu chưa nén; cần đo một mẫu đại diện trước khi đưa vào hoặc loại khỏi danh sách.

### 4.3. Vì sao không dùng gzip_types *?

Cấu hình:

```nginx
gzip_types *;
```

có thể làm Nginx thử nén những MIME type không phù hợp, như ảnh JPEG, file ZIP hoặc video. Kết quả có thể không giảm dung lượng nhưng vẫn tốn CPU và thêm overhead.

Chọn allowlist MIME type giúp cấu hình dễ hiểu và kiểm soát tốt hơn. Khi ứng dụng bổ sung loại nội dung mới, hãy đo và cập nhật danh sách có chủ đích.

### 4.4. Kích thước nhỏ có thể không đáng nén

Gzip tạo thêm header/trailer và phải chạy thuật toán nén. Với body rất nhỏ, số byte tiết kiệm có thể không bù chi phí CPU và overhead. `gzip_min_length` giúp bỏ qua response nhỏ, nhưng chỉ dựa vào Content-Length; response streaming không có Content-Length cần được kiểm tra riêng.

### 4.5. MIME type phải phản ánh nội dung thực

Không khai báo một file ảnh thành `text/plain` chỉ để nó đi vào gzip. MIME type ảnh hưởng browser, bảo mật, cache và cách xử lý nội dung. Nếu MIME mapping sai, sửa bảng `types` hoặc metadata của upstream trước khi điều chỉnh gzip.

## 5. Chi phí CPU và đánh đổi hiệu năng

Gzip đổi CPU lấy băng thông. Nginx phải đọc body, tìm mẫu lặp, mã hóa DEFLATE và gửi representation mới. Khi nén response động, công việc này diễn ra trên đường xử lý request nên có thể ảnh hưởng throughput và latency của worker.

### 5.1. Khi gzip giúp hệ thống nhanh hơn

Gzip thường có lợi khi:

- Response là HTML/CSS/JS/JSON lớn và có tỷ lệ nén tốt.
- Băng thông giữa server và client hạn chế.
- Client ở xa, RTT cao hoặc mạng di động biến động.
- CPU server còn dư và backend không bị nghẽn bởi nén.
- Một response được gửi tới nhiều client, giúp tiết kiệm đáng kể tổng byte truyền.

Ví dụ response JSON gốc 400 KiB nén còn 50 KiB. Server truyền khoảng 1/8 số byte body ban đầu; lợi ích có thể lớn trên kết nối chậm.

### 5.2. Khi gzip có thể làm chậm hệ thống

Gzip có thể không có lợi khi:

- CPU worker đã gần bão hòa.
- Nội dung đã nén như JPEG, MP4, ZIP hoặc WOFF2.
- Response rất nhỏ.
- Nội dung ngẫu nhiên hoặc entropy cao khó nén.
- Response được tạo động với chi phí CPU vốn đã cao.
- Mức nén đặt quá cao làm tăng thời gian xử lý mà chỉ tiết kiệm thêm rất ít byte.

Nếu CPU là nút thắt, gzip có thể làm tăng queue và thời gian phản hồi dù dung lượng mạng giảm. Với dịch vụ bị giới hạn CPU trong container, cần theo dõi CPU throttling và latency cùng lúc.

### 5.3. Tác động của compression level

Mức nén cao hơn thường cần thêm công việc tìm kiếm mẫu và tạo mã hóa hiệu quả hơn. Lợi ích về kích thước có tính diminishing returns: tăng từ level 1 lên 3 có thể đáng giá, nhưng từ 6 lên 9 có thể chỉ giảm thêm ít byte trong khi CPU tăng rõ rệt.

Bảng định hướng, không phải benchmark cố định:

| Level | Xu hướng | Khi cân nhắc |
| --- | --- | --- |
| 1 | Nén nhanh, tỷ lệ nén vừa phải | CPU hạn chế, nội dung động |
| 2–3 | Thỏa hiệp tốc độ và kích thước | Điểm bắt đầu cho API/text response |
| 4–5 | Nén sâu hơn, CPU tăng | Có CPU dư và payload lớn |
| 6–9 | Ưu tiên tỷ lệ nén, CPU thường cao hơn | Chỉ khi đo cho thấy tiết kiệm truyền đáng giá |

Nginx mặc định level 1. Hãy benchmark trên payload đại diện thay vì chọn level 9 với suy nghĩ “nén tốt nhất luôn nhanh nhất”.

### 5.4. Ước lượng byte tiết kiệm

Giả sử:

- Body gốc: 400 KiB.
- Body gzip: 50 KiB.
- Số response tương tự mỗi ngày: 100.000.

Tỷ lệ nén theo cách biểu diễn original/compressed là 8:1. Mỗi response tiết kiệm khoảng 350 KiB; tổng byte truyền giảm khoảng 33,4 GiB/ngày (xấp xỉ 35,8 GB, chưa tính header và các yếu tố vận hành).

Nếu response chỉ còn 380 KiB, lợi ích 20 KiB có thể không đáng với CPU phải dùng để nén, đặc biệt khi tải request rất lớn.

### 5.5. Tính cả latency, không chỉ byte

Thời gian truyền lý tưởng giảm gần theo tỷ lệ byte nếu băng thông là giới hạn chính. Nhưng thời gian thực tế còn gồm:

- Thời gian backend tạo response.
- Thời gian Nginx nén.
- Queue/wait do CPU contention.
- RTT, packet loss và TLS overhead.
- Thời gian client giải nén.

Vì vậy cần đo ít nhất response bytes, request latency, CPU usage và throughput. Một cấu hình giảm byte 70% nhưng làm CPU tăng mạnh có thể cải thiện mạng nhưng làm p99 latency xấu đi.

### 5.6. Nén động và nén trước

Có hai cách xử lý phổ biến:

1. **Nén động:** Nginx nén response mỗi lần phục vụ. Phù hợp nội dung động hoặc nội dung không thể chuẩn bị trước.
2. **Nén trước:** Pipeline build tạo sẵn file `.gz`; Nginx chỉ đọc và gửi file nén khi client hỗ trợ. Phù hợp asset tĩnh ít thay đổi.

Nén trước chuyển chi phí CPU từ thời điểm request sang build/deploy. Với asset versioned, cách này thường giảm CPU runtime và cho phép chọn mức nén cao hơn trong pipeline.

## 6. Gzip với reverse proxy và cache

Khi Nginx đứng trước backend, cần xác định tầng nào chịu trách nhiệm nén. Có thể để backend gửi nội dung gốc cho Nginx nén, hoặc backend gửi representation đã nén nếu pipeline của ứng dụng được thiết kế như vậy.

### 6.1. Nginx nén response từ upstream

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://api_backend;

    gzip on;
    gzip_min_length 1024;
    gzip_comp_level 3;
    gzip_types application/json application/xml text/plain;
    gzip_vary on;
    gzip_proxied any;
}
```

`gzip_proxied any` cho phép nén response proxied khi request đáp ứng điều kiện nhận diện proxied của gzip module (có header Via). Nếu request không có Via, directive này không phải điều kiện bật gzip; các điều kiện gzip khác vẫn được xét.

### 6.2. Tránh nén hai lần

Nếu upstream đã trả `Content-Encoding: gzip`, body đã nén. Không cần cố nén lại như nội dung văn bản thông thường; gzip filter không nên được xem như cơ chế để nén một gzip stream lần thứ hai.

Kiểm tra response headers từ upstream và response cuối cùng. Nếu backend tự nén, xác định rõ ai chịu trách nhiệm cho representation và ai quản lý `Vary`.

### 6.3. Vary và reverse proxy cache

Một URL có thể được lưu dưới hai representation:

- Bản identity cho request không chấp nhận gzip.
- Bản gzip cho request có `Accept-Encoding: gzip`.

`gzip_vary on` thêm `Vary: Accept-Encoding` để cache HTTP nhận biết sự khác biệt. Nếu CDN hoặc proxy cache bỏ qua Vary, có nguy cơ trả representation không phù hợp với client.

Với Nginx proxy cache, kiểm tra cache key, header Vary và chính sách cache của upstream. Không bỏ qua Vary để ép tăng hit ratio nếu điều đó làm các client nhận nhầm encoding.

### 6.4. Gzip và proxy_set_header Accept-Encoding

Nginx proxy module mặc định chuyển nhiều request headers tới upstream. Nếu muốn upstream trả nội dung gốc để Nginx chịu trách nhiệm nén, có thể cân nhắc xóa Accept-Encoding gửi tới upstream:

```nginx
location /api/ {
    proxy_set_header Accept-Encoding "";
    proxy_pass http://api_backend;

    gzip on;
    gzip_types application/json text/plain;
}
```

Điều này làm backend không nhận header Accept-Encoding từ client trong request proxied và thường trả representation identity. Chỉ làm khi muốn Nginx kiểm soát nén ở edge và đã xác minh ứng dụng không phụ thuộc header này cho logic khác.

Nếu backend cần tự chọn encoding, không xóa header đó. Hãy để một tầng chịu trách nhiệm rõ ràng và kiểm tra response thực tế.
## 7. Phục vụ file gzip tạo sẵn với gzip_static

Với asset tĩnh có nội dung không đổi theo từng request, có thể tạo file nén trong build pipeline thay vì để Nginx nén động mỗi lần truy cập. Module `ngx_http_gzip_static_module` cho phép Nginx tìm file có phần mở rộng `.gz` tương ứng và gửi file đó khi client chấp nhận gzip.

### 7.1. Cấu hình gzip_static

```nginx
location /assets/ {
    root /srv/www/site;

    gzip_static on;
    gzip_vary on;
}
```

Nếu client yêu cầu `/assets/app.js` và hỗ trợ gzip, Nginx tìm file `/srv/www/site/assets/app.js.gz`. Khi file nén tồn tại và module được bật, Nginx có thể gửi file `.gz` với `Content-Encoding: gzip`.

File gốc vẫn cần có nếu muốn phục vụ client không hỗ trợ gzip, trừ khi kiến trúc có cơ chế khác cung cấp representation identity.

### 7.2. Build file .gz

Trong pipeline deploy, có thể tạo file gzip:

```bash
gzip -k -9 app.js
```

Tùy chọn `-k` giữ lại file gốc; `-9` ưu tiên tỷ lệ nén cao hơn và thường tốn CPU build nhiều hơn. Vì việc nén diễn ra trước khi request tới, chi phí đó không nằm trên đường xử lý request Nginx.

Nên tạo file `.gz` từ đúng artifact version sẽ deploy. Nếu file gốc thay đổi mà file `.gz` không được tạo lại, client có thể nhận nội dung cũ.

### 7.3. gzip_static không phải nén động

| Cơ chế | Khi nén | Phù hợp |
| --- | --- | --- |
| `gzip on` | Mỗi response khi được gửi | Nội dung động hoặc không có file nén sẵn |
| `gzip_static on` | Trong build/deploy; Nginx chỉ phục vụ `.gz` | CSS/JS/HTML/JSON tĩnh, versioned assets |

`gzip_static` không tự nén response JSON do ứng dụng tạo. Nó tìm file `.gz` có sẵn trên filesystem.

### 7.4. Module gzip_static không được build mặc định

Theo tài liệu Nginx, module `ngx_http_gzip_static_module` không được build mặc định. Khi build từ source, cần tùy chọn:

```bash
./configure --with-http_gzip_static_module
```

Kiểm tra binary/package đang chạy trước khi thêm directive. Nếu Nginx báo `unknown directive "gzip_static"`, có thể module không có trong binary.

### 7.5. Cẩn thận với gzip_static always

`gzip_static always` phục vụ file `.gz` trong mọi trường hợp mà không kiểm tra client có hỗ trợ gzip hay không. Không dùng giá trị này cho website thông thường nếu client có thể không hỗ trợ gzip; client sẽ không giải mã đúng body trừ khi có cơ chế gunzip phù hợp.

Thông thường chọn `gzip_static on` để Nginx xét khả năng của client. Cần đồng bộ thời gian sửa đổi của file gốc và file `.gz` theo khuyến nghị tài liệu.

### 7.6. Gunzip cho client không hỗ trợ gzip

Module `ngx_http_gunzip_module` có thể giải nén response gzip cho client không hỗ trợ gzip, ví dụ khi chỉ lưu nội dung nén trên đĩa. Module này không được build mặc định; cần kiểm tra package/build và directive `gunzip`.

Không thêm gunzip chỉ vì đã bật gzip_static. Nếu còn file gốc, thường có thể phục vụ identity trực tiếp cho client không hỗ trợ gzip, đơn giản hơn so với giải nén ở runtime.

## 8. Bảo mật: gzip, TLS và BREACH

Nén HTTP và TLS compression là hai cơ chế khác nhau. `ngx_http_gzip_module` nén body HTTP trước khi TLS mã hóa dữ liệu truyền trên mạng. Dù TLS bảo vệ nội dung, kích thước ciphertext vẫn có thể tiết lộ thông tin về kích thước plaintext đã nén.

### 8.1. BREACH là gì?

BREACH là một nhóm tấn công side-channel có thể khai thác độ dài response HTTP đã nén qua TLS. Rủi ro tăng khi một response đồng thời chứa:

- Bí mật có giá trị, ví dụ CSRF token hoặc dữ liệu xác thực.
- Nội dung do attacker kiểm soát hoặc có thể làm thay đổi.
- Cơ chế cho phép attacker quan sát nhiều response và so sánh độ dài sau nén.

Nếu chuỗi attacker kiểm soát trùng với một phần secret, độ dài sau nén có thể thay đổi. Quan sát đủ nhiều lần có thể giúp suy luận secret trong một số điều kiện.

Không phải mọi website dùng HTTPS và gzip đều tự động bị khai thác. Cần có các điều kiện cụ thể về nội dung response, khả năng tạo request và quan sát response.

### 8.2. Giảm rủi ro

- Tắt gzip cho endpoint có response trộn secret với nội dung attacker kiểm soát khi không thể loại bỏ điều kiện rủi ro.
- Không phản chiếu input không tin cậy cạnh secret trong cùng response.
- Dùng token ngẫu nhiên đủ mạnh và thiết kế token/response phù hợp.
- Giảm khả năng attacker kích hoạt nhiều response có nội dung biến đổi tùy ý.
- Không dựa vào TLS như biện pháp loại bỏ side-channel về độ dài.

Ví dụ tắt gzip cho endpoint chứa dữ liệu nhạy cảm:

```nginx
location /account/security/ {
    gzip off;
    proxy_pass http://account_backend;
}
```

Đây là ví dụ theo route. Trong thực tế, xác định endpoint dựa trên nội dung response và threat model; không nhất thiết tắt gzip toàn site.

### 8.3. Không nhầm BREACH với TLS compression cũ

BREACH khai thác HTTP response compression kết hợp với TLS và điều kiện nội dung phù hợp. Nó không đồng nghĩa với TLS-level compression cũ. Tắt TLS compression không tự động loại bỏ rủi ro khi ứng dụng vẫn nén HTTP body bằng gzip.

## 9. Quan sát và đo hiệu quả gzip

Không đánh giá gzip chỉ bằng việc response có header `Content-Encoding`. Cần đo cả kích thước body, tỷ lệ nén, CPU, latency và số request phục vụ.

### 9.1. Biến $gzip_ratio

Nginx cung cấp biến `$gzip_ratio`, thể hiện tỷ lệ giữa kích thước response gốc và response sau gzip. Ví dụ ratio 4.0 gần tương đương body nén còn một phần tư kích thước gốc.

Nếu response không được gzip, biến có thể rỗng. Đây là chỉ số hữu ích trong access log để xem nhóm nội dung nào nén tốt.

### 9.2. Log ratio và encoding

Ví dụ:

```nginx
log_format gzip_perf
    '$remote_addr "$request" status=$status '
    'bytes=$body_bytes_sent '
    'gzip_ratio=$gzip_ratio '
    'encoding=$sent_http_content_encoding '
    'request_time=$request_time';

access_log /var/log/nginx/gzip-access.log gzip_perf;
```

Các trường cần theo dõi:

| Trường | Ý nghĩa |
| --- | --- |
| `$body_bytes_sent` | Số byte body Nginx gửi cho client |
| `$gzip_ratio` | Tỷ lệ kích thước gốc trên kích thước đã nén |
| `$sent_http_content_encoding` | Encoding Nginx gửi trong response |
| `$request_time` | Tổng thời gian xử lý request |

Nếu dùng gzip_static, Nginx gửi file đã nén sẵn; không nên kỳ vọng `$gzip_ratio` phản ánh cùng cách như gzip động vì Nginx không thực hiện bước nén body đó tại request time.

### 9.3. Đo bytes với curl

Gửi request yêu cầu gzip nhưng lưu body thô:

```bash
curl -sS \
  -H 'Accept-Encoding: gzip' \
  -D /tmp/gzip.headers \
  -o /tmp/gzip.body \
  https://www.example.test/assets/app.js

wc -c /tmp/gzip.body
grep -iE 'Content-Encoding|Content-Length|Vary' /tmp/gzip.headers
```

So sánh với identity:

```bash
curl -sS \
  -H 'Accept-Encoding: identity' \
  -D /tmp/identity.headers \
  -o /tmp/identity.body \
  https://www.example.test/assets/app.js

wc -c /tmp/identity.body
```

Không thêm `--compressed` khi mục tiêu là đo số byte gzip thực tế lưu xuống file; tùy chọn đó yêu cầu curl giải nén response trước khi ghi output.

### 9.4. Xác minh nội dung giải nén giống bản gốc

Có thể dùng curl tự giải nén response:

```bash
curl -sS --compressed \
  -o /tmp/decoded.body \
  https://www.example.test/assets/app.js

cmp /tmp/identity.body /tmp/decoded.body
```

Nếu `cmp` không in khác biệt và exit code bằng 0, hai body giống nhau. Đây là kiểm tra quan trọng: response gzip phải bảo toàn nội dung gốc, không làm thay đổi file.

### 9.5. Đo CPU và latency

Dùng cùng một payload và cùng số request để so sánh. Có thể quan sát worker Nginx bằng `pidstat` (gói sysstat) hoặc công cụ giám sát hệ thống:

```bash
pidstat -u -C nginx 1
```

Đo latency và throughput từ client bằng `curl -w`, `wrk` hoặc công cụ load test khác. Khi so sánh, giữ concurrency, số lần lặp, cache state và đường mạng tương đương.

Không kết luận từ một request đơn lẻ. Hãy chạy đủ lâu để có số liệu ổn định và xem p50/p95/p99, CPU utilization, bytes transmitted và số request/giây.
## 10. Lab: so sánh response gzip và identity

Lab tạo một Nginx instance riêng trên loopback và phục vụ cùng một file văn bản qua hai location: một location bật gzip, location còn lại tắt gzip. Mục tiêu là so sánh số byte, xác minh nội dung sau giải nén và quan sát CPU khi có nhiều request.

Lab chạy trên Linux VM/container có Nginx, curl và gzip. Không chỉnh sửa instance production đang phục vụ website.

### 10.1. Tạo payload giống nội dung thực tế

Tạo thư mục:

```bash
mkdir -p gzip-lab/logs
mkdir -p gzip-lab/www/gzip
mkdir -p gzip-lab/www/plain
```

Tạo file văn bản có nhiều chuỗi lặp:

```bash
awk 'BEGIN {
    for (i = 1; i <= 20000; i++) {
        printf "Nginx gzip performance lab line %05d: repeated words and phrases for compression testing.\n", i
    }
}' > gzip-lab/www/gzip/sample.txt

cp gzip-lab/www/gzip/sample.txt gzip-lab/www/plain/sample.txt

wc -c gzip-lab/www/gzip/sample.txt
```

Hai location sẽ phục vụ cùng nội dung, nên chênh lệch response body đến từ gzip chứ không phải khác biệt file.

### 10.2. Cấu hình Nginx lab

Tạo file `gzip-lab/nginx.conf`:

```nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log info;

events {
    worker_connections 512;
}

http {
    default_type text/plain;

    log_format gzip_lab
        'request="$request" status=$status '
        'bytes=$body_bytes_sent '
        'gzip_ratio=$gzip_ratio '
        'encoding=$sent_http_content_encoding '
        'request_time=$request_time';

    access_log logs/access.log gzip_lab;

    server {
        listen 127.0.0.1:18082;
        server_name localhost;

        location /gzip/ {
            root www;

            gzip on;
            gzip_min_length 1024;
            gzip_comp_level 4;
            gzip_buffers 16 8k;
            gzip_http_version 1.1;
            gzip_types text/plain;
            gzip_vary on;
        }

        location /plain/ {
            root www;
            gzip off;
        }
    }
}
```

Trong cấu hình này:

- `/gzip/` phục vụ file với gzip bật và ngưỡng 1 KiB.
- `/plain/` phục vụ cùng nội dung nhưng tắt gzip.
- Log ghi số byte body, gzip ratio, Content-Encoding và request time.
- Listener chỉ bind loopback `127.0.0.1`.

### 10.3. Kiểm tra và khởi động instance lab

Từ thư mục cha chứa `gzip-lab`:

```bash
nginx -p "$PWD/gzip-lab/" -c nginx.conf -t
nginx -p "$PWD/gzip-lab/" -c nginx.conf
```

Nếu Nginx yêu cầu prefix tuyệt đối, dùng đường dẫn tuyệt đối tới thư mục lab. Xác nhận listener đang hoạt động ở `127.0.0.1:18082`.

### 10.4. Tải bản identity

```bash
curl -sS \
  -H 'Accept-Encoding: identity' \
  -D /tmp/plain.headers \
  -o /tmp/plain.body \
  http://127.0.0.1:18082/plain/sample.txt

wc -c /tmp/plain.body
grep -iE 'Content-Encoding|Content-Length|Vary' /tmp/plain.headers
```

Kết quả mong đợi là body không có `Content-Encoding: gzip`. Kích thước body bằng kích thước file gốc.

### 10.5. Tải bản gzip

```bash
curl -sS \
  -H 'Accept-Encoding: gzip' \
  -D /tmp/gzip.headers \
  -o /tmp/gzip.body \
  http://127.0.0.1:18082/gzip/sample.txt

wc -c /tmp/gzip.body
grep -iE 'Content-Encoding|Content-Length|Vary' /tmp/gzip.headers
```

Kết quả mong đợi:

- Response có `Content-Encoding: gzip`.
- Response có `Vary: Accept-Encoding`.
- Kích thước `/tmp/gzip.body` nhỏ hơn đáng kể so với `/tmp/plain.body` với payload lặp này.

Nếu không có `Content-Encoding: gzip`, kiểm tra `Content-Type`, `gzip_types`, `gzip_min_length`, request `Accept-Encoding`, cấu hình location và error log.

### 10.6. Xác minh body giải nén giống bản gốc

```bash
gzip -t /tmp/gzip.body
gzip -dc /tmp/gzip.body > /tmp/decoded.body
cmp /tmp/plain.body /tmp/decoded.body
```

`gzip -t` kiểm tra stream gzip hợp lệ. `cmp` xác nhận nội dung sau giải nén giống hệt bản identity. Nếu `cmp` báo khác biệt, dừng triển khai và kiểm tra pipeline/response.

### 10.7. Đo latency và kích thước response

```bash
curl -sS -o /dev/null \
  -w 'plain_bytes=%{size_download} time_total=%{time_total}\n' \
  -H 'Accept-Encoding: identity' \
  http://127.0.0.1:18082/plain/sample.txt

curl -sS -o /dev/null \
  -w 'gzip_bytes=%{size_download} time_total=%{time_total}\n' \
  -H 'Accept-Encoding: gzip' \
  http://127.0.0.1:18082/gzip/sample.txt
```

Chạy nhiều lần và so sánh median/p95 nếu có công cụ benchmark. Một request đơn lẻ dễ bị ảnh hưởng bởi page cache, CPU scheduling và trạng thái kết nối.

### 10.8. Quan sát CPU khi có tải

Trong terminal thứ nhất, chạy:

```bash
pidstat -u -C nginx 1
```

Trong terminal thứ hai, tạo tải cho location gzip:

```bash
seq 1 100 | xargs -P8 -I{} curl -sS \
  -H 'Accept-Encoding: gzip' \
  -o /dev/null \
  http://127.0.0.1:18082/gzip/sample.txt
```

Lặp lại với `/plain/sample.txt` và so sánh CPU. Cùng lúc xem access log để kiểm tra `gzip_ratio`, bytes và request time.

Đây là lab nhỏ để quan sát hướng tác động, không phải benchmark production. Để có kết quả đáng tin cậy, tăng thời gian test, giữ concurrency cố định, chạy warm-up và tránh các workload khác trên máy.

### 10.9. Thử thay compression level

Đổi tạm:

```nginx
gzip_comp_level 1;
```

Sau đó kiểm tra cấu hình và reload lab:

```bash
nginx -p "$PWD/gzip-lab/" -c nginx.conf -t
nginx -p "$PWD/gzip-lab/" -c nginx.conf -s reload
```

Lưu số byte và CPU; lặp lại với level 4 rồi level 6. Dùng cùng file và cùng số request. So sánh phần trăm tiết kiệm byte với CPU và latency thay vì chỉ chọn mức tạo file nhỏ nhất.

### 10.10. Thử file nén sẵn nếu module hỗ trợ

Tạo file:

```bash
mkdir -p gzip-lab/www/precompressed
cp gzip-lab/www/gzip/sample.txt gzip-lab/www/precompressed/sample.txt
gzip -k -9 gzip-lab/www/precompressed/sample.txt
```

Nếu binary có `ngx_http_gzip_static_module`, thêm location:

```nginx
location /precompressed/ {
    root www;
    gzip_static on;
    gzip_vary on;
}
```

Kiểm tra và reload. Gọi:

```bash
curl -sS -H 'Accept-Encoding: gzip' -D - -o /dev/null \
  http://127.0.0.1:18082/precompressed/sample.txt
```

Nginx có thể gửi file `.gz` đã tạo trước. Nếu báo `unknown directive`, module không có trong binary; bỏ phép thử này hoặc cài/build module phù hợp.

### 10.11. Dừng instance lab

Dừng Nginx lab:

```bash
nginx -p "$PWD/gzip-lab/" -c nginx.conf -s quit
```

Xóa thư mục lab chỉ sau khi xác nhận đúng đường dẫn và không còn dữ liệu cần giữ.
## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không có `Content-Encoding: gzip` | Client không gửi Accept-Encoding gzip, gzip off hoặc response không đủ điều kiện | Kiểm tra request header, gzip, MIME type, Content-Length và error log |
| HTML nén nhưng JSON không nén | `text/html` luôn được xem là gzip type; JSON MIME type chưa có trong gzip_types | Kiểm tra Content-Type thực tế và bổ sung MIME type phù hợp |
| File `.js` không được nén | MIME type khác với giá trị trong gzip_types | Kiểm tra response Content-Type; có thể cần text/javascript hoặc application/javascript |
| gzip_types có `js` nhưng không hoạt động | Directive cần MIME type, không phải extension | Dùng application/javascript/text/javascript phù hợp |
| Response nhỏ không nén | Dưới gzip_min_length hoặc thiếu Content-Length để áp dụng ngưỡng | Kiểm tra kích thước và Content-Length |
| Ảnh gzip nhưng không giảm byte | Định dạng ảnh đã nén hoặc gzip_types quá rộng | Loại image/jpeg/png/webp/avif khỏi allowlist |
| CPU tăng mạnh sau khi bật gzip | Compression level cao, response lớn hoặc concurrency cao | Đo CPU, giảm level, dùng gzip_static cho asset tĩnh |
| Cache trả nhầm encoding | Thiếu Vary hoặc CDN không tôn trọng Vary | Bật gzip_vary và kiểm tra cache key/policy |
| Response upstream đã có Content-Encoding | Backend đã tự nén | Chọn một tầng chịu trách nhiệm nén và kiểm tra response cuối |
| gzip_proxied không hoạt động như mong đợi | Request không có Via hoặc điều kiện proxied không khớp | Kiểm tra Via và tham số gzip_proxied |
| gzip_static báo unknown directive | Module không được build hoặc cài | Kiểm tra package và --with-http_gzip_static_module |
| File .gz không được phục vụ | File sai tên/path, client không gửi gzip hoặc file nén không đồng bộ | Kiểm tra .gz, Accept-Encoding, mtime và access log |
| Client nhận body gzip nhưng không giải nén | gzip_static always hoặc header Content-Encoding sai | Dùng gzip_static on và kiểm tra headers/body |
| Browser lỗi nội dung sau giải nén | File gzip tạo sai hoặc body bị sửa | Dùng gzip -t, giải nén và so sánh với file gốc |
| gzip_ratio trống | Response không được nén động hoặc dùng gzip_static | Kiểm tra Content-Encoding và cách phục vụ file |
| Route chứa secret vẫn bật gzip | Chưa đánh giá rủi ro BREACH | Kiểm tra response có secret và input attacker kiểm soát; cân nhắc gzip off theo route |

### 11.1. Trình tự chẩn đoán

1. Xác nhận client gửi `Accept-Encoding: gzip`.
2. Xem `Content-Type` và đối chiếu với `gzip_types`.
3. Kiểm tra `gzip on`, `gzip_min_length`, HTTP version và các ngoại lệ.
4. Xem `Content-Encoding`, `Vary` và body thực tế.
5. Nếu proxied, kiểm tra Via và `gzip_proxied`.
6. Nếu dùng gzip_static, kiểm tra module, file `.gz` và đường dẫn.
7. So sánh bytes gốc/nén, CPU và request latency.
8. Với response nhạy cảm, đánh giá rủi ro BREACH trước khi bật gzip.

## 12. Checklist triển khai production

1. **Module:** xác nhận gzip module có trong binary và zlib dependency phù hợp.
2. **MIME mapping:** kiểm tra Content-Type thực tế trước khi cấu hình gzip_types.
3. **Allowlist:** ưu tiên HTML, CSS, JavaScript, JSON, XML, text và SVG.
4. **Already-compressed:** loại JPEG, PNG, video, audio, ZIP, GZIP và WOFF2 khỏi allowlist thông thường.
5. **Minimum size:** chọn gzip_min_length theo payload và response có Content-Length.
6. **Compression level:** bắt đầu từ level thấp, benchmark trước khi tăng.
7. **Buffers:** giữ mặc định nếu chưa có bằng chứng cần thay đổi.
8. **HTTP version:** giữ gzip_http_version mặc định trừ khi cần hỗ trợ client cũ.
9. **Vary:** bật gzip_vary khi cache có thể lưu nhiều representation theo Accept-Encoding.
10. **Proxy:** hiểu Via và gzip_proxied khi Nginx xử lý request proxied.
11. **Ownership:** xác định backend hay Nginx chịu trách nhiệm nén; tránh cấu hình chồng chéo.
12. **Static assets:** cân nhắc gzip_static để chuyển CPU nén sang build/deploy.
13. **Cache:** bảo đảm CDN/proxy cache tôn trọng Vary và representation.
14. **Security:** đánh giá BREACH với response TLS có secret và input attacker kiểm soát.
15. **Metrics:** log gzip_ratio, bytes, Content-Encoding và request_time.
16. **Benchmark:** đo bytes, CPU, throughput và p50/p95/p99 với cùng workload.
17. **Capacity:** theo dõi CPU throttling, worker saturation và băng thông.
18. **Validation:** kiểm tra body giải nén giống nội dung gốc.
19. **Rollout:** thử staging, canary và theo dõi trước khi bật rộng.
20. **Change management:** kiểm tra nginx -t, lưu cấu hình cũ và chuẩn bị rollback.

## 13. Bài tập vận dụng có đáp án

**Câu 1.** Client dùng header nào để thông báo hỗ trợ gzip?

**Đáp án:** `Accept-Encoding: gzip`.

**Câu 2.** Nginx dùng header nào để báo body đã được nén?

**Đáp án:** `Content-Encoding: gzip`.

**Câu 3.** `gzip_types` nhận phần mở rộng file hay MIME type?

**Đáp án:** MIME type, ví dụ `text/css`, `application/json`, `image/svg+xml`. `text/html` luôn được xem là gzip type.

**Câu 4.** Vì sao không nên cấu hình `gzip_types *` cho mọi website?

**Đáp án:** Nó có thể làm Nginx nén lại nội dung vốn đã nén như JPEG, MP4 hoặc ZIP, gây tốn CPU mà không tiết kiệm được nhiều byte.

**Câu 5.** `gzip_min_length` dựa vào thông tin nào?

**Đáp án:** Nginx xác định độ dài dựa trên response header Content-Length; response không có Content-Length không áp dụng ngưỡng theo cách thông thường.

**Câu 6.** `gzip_comp_level` có các giá trị nào?

**Đáp án:** Từ 1 tới 9; mặc định là 1. Mức cao thường tốn CPU hơn để tìm tỷ lệ nén tốt hơn.

**Câu 7.** `gzip_vary on` thêm header nào?

**Đáp án:** `Vary: Accept-Encoding`, giúp cache phân biệt representation gzip và identity.

**Câu 8.** `gzip_proxied` nhận diện request proxied dựa trên điều gì?

**Đáp án:** Sự hiện diện của request header `Via`; mặc định gzip_proxied là off.

**Câu 9.** Vì sao response JPEG thường không nên gzip lại?

**Đáp án:** JPEG đã dùng nén mất dữ liệu; gzip thường không giảm đáng kể và có thể làm tăng kích thước body.

**Câu 10.** Khác biệt giữa gzip động và gzip_static?

**Đáp án:** Gzip động nén response trong lúc phục vụ; gzip_static gửi file `.gz` đã được tạo trước cho client hỗ trợ gzip.

**Câu 11.** Module gzip_static có được build mặc định không?

**Đáp án:** Không. Khi build từ source cần `--with-http_gzip_static_module`.

**Câu 12.** Vì sao gzip level 9 không luôn tốt hơn level 1?

**Đáp án:** Level 9 có thể giảm thêm ít byte nhưng tiêu tốn CPU nhiều hơn, làm latency hoặc throughput xấu đi.

**Câu 13.** `gzip_ratio` biểu thị điều gì?

**Đáp án:** Tỷ lệ giữa kích thước response gốc và response sau gzip; ratio 4.0 nghĩa body nén còn khoảng một phần tư body gốc.

**Câu 14.** Vì sao cần đo CPU khi bật gzip?

**Đáp án:** Nén sử dụng CPU trên đường xử lý response. Nếu CPU trở thành nút thắt, thời gian xử lý và p99 latency có thể tăng dù băng thông giảm.

**Câu 15.** BREACH liên quan gì tới gzip và TLS?

**Đáp án:** Nó khai thác độ dài response HTTP đã nén qua TLS trong những điều kiện có secret và nội dung attacker kiểm soát; TLS không che giấu hoàn toàn side-channel về độ dài.

**Câu 16.** Làm thế nào xác minh response gzip không làm thay đổi nội dung?

**Đáp án:** Tải body gzip, giải nén bằng `gzip -dc`, rồi dùng `cmp` so sánh với body identity.

## 14. Ghi nhớ khi vận hành

```text
Client sends Accept-Encoding: gzip
              |
              v
      Nginx checks response
              |
       +------+------+
       |             |
  MIME/size ok?   Not eligible
       |             |
       v             v
  gzip response   identity response
       |             |
       +------+------+
              |
              v
Content-Encoding / Vary headers
              |
              v
       Client decodes body
```

Ba điều cần giữ rõ:

- **MIME type quyết định phạm vi:** gzip_types chọn nội dung có thể nén; không chọn theo phần mở rộng file.
- **CPU đổi lấy băng thông:** mức nén cao hơn có thể tiết kiệm thêm byte nhưng làm tăng chi phí xử lý.
- **Đo trước khi mở rộng:** so sánh bytes, gzip_ratio, CPU và latency trên payload thật; dùng gzip_static cho asset tĩnh khi phù hợp.

**Kết luận:** `gzip` giúp giảm dung lượng truyền của HTML, CSS, JavaScript, JSON, XML, text và SVG, nhưng cũng tiêu tốn CPU và có thể gây rủi ro side-channel trên một số response TLS. Cấu hình Nginx hiệu quả cần chọn MIME type phù hợp, đặt ngưỡng kích thước và compression level theo workload, bật Vary cho cache, cân nhắc file `.gz` tạo sẵn và đo cả băng thông lẫn CPU/latency trước khi triển khai rộng.

## Tài liệu tham khảo

- [Nginx — ngx_http_gzip_module](https://nginx.org/en/docs/http/ngx_http_gzip_module.html)
- [Nginx — ngx_http_gzip_static_module](https://nginx.org/en/docs/http/ngx_http_gzip_static_module.html)
- [Nginx — ngx_http_gunzip_module](https://nginx.org/en/docs/http/ngx_http_gunzip_module.html)
- [Nginx — Building nginx from Sources](https://nginx.org/en/docs/configure.html)
- [MDN — Compression in HTTP](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Compression)
- [MDN — Accept-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Accept-Encoding)
- [MDN — Content-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Encoding)
