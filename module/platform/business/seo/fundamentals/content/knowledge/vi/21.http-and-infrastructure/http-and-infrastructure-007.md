# Kiểm tra nén HTTP và Content-Encoding để giảm dung lượng HTML, CSS và JavaScript

HTML, CSS và JavaScript thường là những tài nguyên văn bản có thể nén hiệu quả. Khi máy chủ hoặc CDN gửi các tài nguyên này dưới dạng gzip hoặc Brotli, số byte phải truyền qua mạng thường giảm đáng kể. Trình duyệt tự giải nén trước khi xử lý nội dung, vì vậy người dùng vẫn nhận được HTML, CSS và JavaScript như ban đầu.

Để biết phản hồi có được nén hay không, cần kiểm tra quá trình thương lượng giữa header `Accept-Encoding` của request và header `Content-Encoding` của response. Cần xem thêm `Vary: Accept-Encoding` để cache phân biệt các phiên bản nén, đồng thời đo dung lượng truyền thực tế thay vì chỉ nhìn kích thước file trong source code.

Nén HTTP có thể giúp giảm thời gian tải tài nguyên và hỗ trợ hiệu suất trang, nhưng không thay thế các biện pháp như tối ưu JavaScript, loại bỏ CSS không dùng, giảm request hoặc cải thiện máy chủ. Bài học này hướng dẫn cách hiểu header, chọn gzip/Brotli, cấu hình nén động và nén tĩnh, đo hiệu quả, kiểm tra cache/CDN và xử lý các lỗi thường gặp.

## 1. Nén HTTP là gì?

Nén HTTP (HTTP content compression) là việc máy chủ mã hóa phần thân phản hồi bằng một thuật toán nén trước khi gửi qua mạng. Trình duyệt hỗ trợ thuật toán đó sẽ giải nén dữ liệu rồi mới sử dụng nội dung.

Ví dụ, file HTML gốc có kích thước 100 KB. Sau khi nén Brotli, phần thân có thể chỉ còn 20 KB. Con số thực tế phụ thuộc vào nội dung, thuật toán, mức nén và cấu hình. Trình duyệt nhận 20 KB dữ liệu đã nén, giải nén thành HTML gốc và render như bình thường.

### 1.1. Tại sao HTML, CSS và JavaScript dễ nén?

Đây là các định dạng văn bản thường chứa nhiều mẫu lặp lại:

- HTML lặp lại tên thẻ, thuộc tính, class và cấu trúc thành phần.
- CSS lặp lại selector, thuộc tính và giá trị.
- JavaScript có thể lặp tên biến, cú pháp, chuỗi và cấu trúc mã.
- JSON, XML và SVG cũng thường có nhiều chuỗi văn bản lặp lại.

Các thuật toán nén tìm những mẫu lặp và biểu diễn chúng gọn hơn. Vì vậy, nội dung văn bản thường giảm dung lượng tốt hơn nhiều định dạng nhị phân đã được nén sẵn.

### 1.2. Nén nội dung không làm thay đổi logic trang

Nén HTTP chỉ thay đổi cách biểu diễn dữ liệu trong quá trình truyền. Sau khi giải nén, nội dung phải tương đương với tài nguyên gốc. Nén không tự động loại bỏ code không dùng, rút gọn HTML, tối ưu logic JavaScript hoặc giảm số lượng file.

Phân biệt:

| Kỹ thuật | Tác động chính |
|---|---|
| HTTP compression | Giảm số byte truyền qua mạng bằng gzip/Brotli hoặc coding khác |
| Minification | Loại bỏ khoảng trắng, chú thích và ký tự không cần thiết trong mã nguồn |
| Bundling | Kết hợp nhiều module/tệp thành một hoặc một số bundle |
| Tree shaking | Loại bỏ phần mã không được sử dụng trong quá trình build |
| Code splitting | Chia mã thành các phần để chỉ tải khi cần |
| Image optimization | Giảm kích thước ảnh hoặc chuyển sang định dạng ảnh phù hợp |

Các kỹ thuật này có thể phối hợp với nhau. Một file JavaScript đã minify vẫn có thể được nén HTTP thêm.

## 2. Accept-Encoding và Content-Encoding hoạt động như thế nào?

Nén HTTP sử dụng cơ chế thương lượng nội dung (content negotiation). Trình duyệt thông báo các phương thức giải nén mà nó hỗ trợ; máy chủ chọn một phương thức phù hợp rồi mô tả cách mã hóa trong phản hồi.

### 2.1. Accept-Encoding là header của request

Ví dụ request:

```http
GET /assets/app.js HTTP/1.1
Host: www.example.com
Accept-Encoding: br, gzip, deflate
```

Header `Accept-Encoding` cho máy chủ biết client có thể giải mã những content coding nào. Trong ví dụ, client thông báo hỗ trợ Brotli (`br`), gzip và deflate.

Client có thể dùng quality value để thể hiện mức ưu tiên:

```http
Accept-Encoding: br, gzip;q=0.8, identity;q=0.5
```

Giá trị `q` nằm trong khoảng 0 đến 1; giá trị cao hơn thể hiện mức ưu tiên cao hơn. Nếu không ghi `q`, giá trị mặc định là 1. `identity` biểu thị nội dung không áp dụng content coding.

### 2.2. Content-Encoding là header của response

Nếu máy chủ chọn Brotli, phản hồi có thể như sau:

```http
HTTP/1.1 200 OK
Content-Type: application/javascript; charset=utf-8
Content-Encoding: br
Vary: Accept-Encoding
```

Ý nghĩa:

- `Content-Type` mô tả loại nội dung sau khi giải mã.
- `Content-Encoding: br` cho biết phần thân phản hồi đã được mã hóa bằng Brotli.
- `Vary: Accept-Encoding` cho cache biết phản hồi có thể khác tùy header `Accept-Encoding` của request.

Nếu máy chủ chọn gzip, header thường là:

```http
Content-Encoding: gzip
```

Nếu không nén, response thường không có `Content-Encoding` hoặc biểu thị nội dung identity theo cách phù hợp.

### 2.3. Luồng thương lượng

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant S as Máy chủ/CDN
    B->>S: GET /assets/app.js\nAccept-Encoding: br, gzip
    S->>S: Chọn coding được hỗ trợ và phù hợp
    S-->>B: 200 OK\nContent-Encoding: br\nVary: Accept-Encoding
    B->>B: Giải nén Brotli
    B->>B: Phân tích và thực thi JavaScript
```

Máy chủ chỉ nên gửi `Content-Encoding` tương ứng với dữ liệu thực sự được mã hóa. Nếu khai báo `br` nhưng gửi byte chưa nén hoặc đã nén bằng gzip, trình duyệt có thể báo lỗi giải mã và tài nguyên không sử dụng được.

### 2.4. Content-Encoding khác Transfer-Encoding

Hai header này thường bị nhầm:

- `Content-Encoding` mô tả cách biểu diễn/mã hóa phần nội dung, ví dụ gzip hoặc Brotli.
- `Transfer-Encoding` mô tả cách truyền thông điệp trong một số phiên bản HTTP, ví dụ chunked trong HTTP/1.1.

Một response có thể dùng content compression và đồng thời được truyền theo cơ chế chunked. Chúng giải quyết hai vấn đề khác nhau. HTTP/2 và HTTP/3 không dùng `Transfer-Encoding: chunked` theo cách của HTTP/1.1.

### 2.5. Content-Length mô tả kích thước nào?

Khi response đã được nén, `Content-Length` nếu có thường mô tả số byte của phần thân đã mã hóa được truyền, không phải kích thước sau giải nén. Một số response dùng streaming hoặc cơ chế truyền khác nên không có `Content-Length`.

Không nên tự đặt `Content-Length` theo kích thước file gốc nếu tầng proxy hoặc ứng dụng đã nén nội dung. Sai lệch độ dài có thể làm response bị cắt hoặc khiến kết nối xử lý không đúng.

## 3. Các thuật toán nén phổ biến

### 3.1. Gzip

Gzip là lựa chọn phổ biến và được hỗ trợ rộng rãi. Gzip thường mang lại mức giảm dung lượng tốt cho HTML, CSS, JavaScript, JSON và XML, đồng thời có chi phí xử lý tương đối dễ kiểm soát.

Đặc điểm:

- Tương thích với hầu hết trình duyệt và máy chủ hiện đại.
- Có thể nén động tại request hoặc nén sẵn trong quá trình build.
- Phù hợp làm phương án dự phòng khi client không hỗ trợ Brotli.
- Header response dùng `Content-Encoding: gzip`.

### 3.2. Brotli

Brotli được thiết kế để nén nội dung web và thường tạo file nhỏ hơn gzip ở mức chất lượng tương đương, đặc biệt với nội dung văn bản. Mức lợi ích thực tế phụ thuộc dữ liệu và cấu hình.

Đặc điểm:

- Hỗ trợ tốt trong các trình duyệt hiện đại.
- Thường hiệu quả với HTML, CSS, JavaScript, JSON và SVG.
- Có thể tốn CPU hơn nếu dùng mức nén cao trong thời gian thực.
- Có thể nén sẵn trong quá trình build để giảm chi phí khi phục vụ.
- Header response dùng `Content-Encoding: br`.

### 3.3. Deflate và các coding khác

`deflate` là một content coding được định nghĩa trong HTTP nhưng hiện nay thường ít được ưu tiên hơn gzip và Brotli trong cấu hình web phổ biến. Một số hệ thống mới cũng hỗ trợ Zstandard (`zstd`), nhưng cần xác nhận hỗ trợ thực tế của trình duyệt, proxy, CDN và máy chủ trước khi dùng.

Không nên bật mọi thuật toán chỉ vì máy chủ có module hỗ trợ. Hãy chọn tập coding tương thích với client mục tiêu và có phương án dự phòng.

### 3.4. So sánh khái quát

| Tiêu chí | Gzip | Brotli |
|---|---|---|
| Tương thích | Rất rộng | Rộng trên trình duyệt hiện đại |
| Hiệu quả với văn bản web | Tốt | Thường tốt hơn ở cùng mục tiêu chất lượng |
| Chi phí nén | Thường thấp đến vừa | Có thể cao hơn ở mức nén cao |
| Nén sẵn khi build | Có | Có |
| Response header | `Content-Encoding: gzip` | `Content-Encoding: br` |
| Vai trò triển khai | Phương án tương thích rộng | Phương án ưu tiên khi client và hạ tầng hỗ trợ |

Không có tỷ lệ giảm dung lượng cố định cho mọi file. Cần đo trên chính HTML, CSS và JavaScript của website.

## 4. Tài nguyên nào nên được nén?

Ưu tiên các tài nguyên văn bản đủ lớn và được tải thường xuyên.

### 4.1. HTML

HTML thường có nhiều thẻ lặp, class, thuộc tính và nội dung văn bản. Nén HTML giúp giảm dung lượng document ban đầu, đặc biệt với trang có nhiều markup hoặc dữ liệu được render từ máy chủ.

Kiểm tra:

- Trang HTML trả về có `Content-Encoding` không?
- HTML có kích thước đủ lớn để lợi ích nén đáng kể không?
- Nội dung được render có bị nén hai lần ở app và CDN không?
- Các response HTML động có được cache và nén đúng cách không?

### 4.2. CSS

CSS có nhiều selector và thuộc tính lặp, thường nén tốt. Hãy nén CSS chính, CSS theo route và các stylesheet cần thiết trong lần tải đầu.

Nén HTTP không thay thế việc loại bỏ CSS không dùng hoặc chia CSS theo nhu cầu. Một file CSS rất lớn vẫn có thể làm trình duyệt tốn thời gian parse và tính style sau khi tải xong.

### 4.3. JavaScript

JavaScript thường là nhóm cần chú ý vì bundle có thể lớn và ảnh hưởng đến thời gian tải, parse, compile và thực thi.

Nén giúp giảm byte truyền, nhưng không làm giảm trực tiếp số lệnh JavaScript phải thực thi. Nếu bundle có nhiều mã không cần thiết, cần kết hợp code splitting, tree shaking, lazy loading và loại bỏ dependency dư thừa.

### 4.4. JSON, XML và SVG

Các định dạng văn bản này cũng thường nén hiệu quả. Ví dụ JSON từ API, XML feed hoặc SVG inline/asset có thể được nén nếu response type được cấu hình phù hợp.

### 4.5. Tài nguyên đã nén sẵn

Không nên áp dụng gzip/Brotli một cách máy móc cho mọi loại file. Nhiều định dạng đã có nén nội bộ:

- JPEG, PNG, WebP, AVIF.
- MP4, WebM, MP3 và nhiều định dạng âm thanh/video.
- ZIP, GZIP và các gói archive.
- WOFF2 và một số định dạng font hiện đại.
- PDF có thể đã chứa stream nén.

Nén lại những file này thường tiết kiệm rất ít, đôi khi tăng CPU và có thể làm dữ liệu lớn hơn. Hãy ưu tiên dựa trên `Content-Type` và thử đo thực tế.

## 5. Nén động và nén tĩnh

Có hai cách chính để tạo phiên bản nén.

### 5.1. Nén động (dynamic compression)

Máy chủ hoặc proxy nén nội dung khi nhận request. Ví dụ, cùng một HTML được nén bằng gzip hoặc Brotli tùy `Accept-Encoding` của client.

Ưu điểm:

- Không cần lưu nhiều file nén sẵn.
- Phù hợp với nội dung HTML được tạo động.
- Có thể chọn thuật toán theo khả năng client.

Hạn chế:

- Dùng CPU cho mỗi lần nén nếu không có cache.
- Mức nén quá cao có thể làm tăng thời gian phản hồi.
- Cần phối hợp cache và `Vary` để không phục vụ sai biến thể.

### 5.2. Nén tĩnh (pre-compression)

Trong quá trình build hoặc deploy, hệ thống tạo sẵn các phiên bản `.br` và `.gz` của file CSS/JS. Máy chủ/CDN chọn file tương ứng khi client yêu cầu.

Ví dụ cấu trúc:

```text
assets/
  app.js
  app.js.br
  app.js.gz
  styles.css
  styles.css.br
  styles.css.gz
```

Ưu điểm:

- Không phải nén lại ở mỗi request.
- Có thể dùng mức nén cao trong build mà không làm tăng CPU runtime.
- Phù hợp với asset có hash và cache dài hạn.

Hạn chế:

- Cần cập nhật file nén mỗi lần asset thay đổi.
- Cấu hình server phải chọn đúng file theo `Accept-Encoding`.
- Cần bảo đảm `Content-Type`, `Content-Encoding` và `Vary` chính xác.

### 5.3. Chọn cách nào?

| Loại tài nguyên | Cách thường phù hợp |
|---|---|
| HTML động | Nén động tại web server hoặc CDN |
| CSS/JS có tên file hash | Nén sẵn khi build, phục vụ qua web server/CDN |
| JSON API động | Nén động nếu payload đủ lớn và CPU cho phép |
| SVG/JSON/XML tĩnh | Nén sẵn hoặc nén động tùy quy trình deploy |
| File ảnh/video đã nén | Thường không bật nén HTTP bổ sung |

Có thể kết hợp hai cách, ví dụ nén động cho HTML và nén tĩnh cho bundle CSS/JS.

## 6. Cấu hình gzip và Brotli trên máy chủ

Tên directive và khả năng hỗ trợ phụ thuộc web server, phiên bản và module được cài đặt. Các ví dụ dưới đây minh họa nguyên tắc; cần thử trong môi trường staging và xác nhận module trước khi đưa vào production.

### 6.1. Ví dụ gzip trên Nginx

```nginx
http {
    gzip on;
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
}
```

Giải thích:

- `gzip on` bật gzip.
- `gzip_vary on` thêm tín hiệu Vary phù hợp cho cache.
- `gzip_min_length` đặt ngưỡng kích thước tối thiểu để tránh nén payload quá nhỏ.
- `gzip_comp_level` điều chỉnh mức nén và chi phí CPU.
- `gzip_types` liệt kê các MIME type cần nén; Nginx xử lý HTML theo mặc định.

Không nên sao chép cấu hình mà không kiểm tra MIME type thực tế. Ví dụ JavaScript có thể được phục vụ bằng `application/javascript` hoặc MIME type khác tùy hệ thống.

### 6.2. Ví dụ Brotli trên Nginx

Nếu Nginx được cài module Brotli phù hợp, cấu hình có thể có dạng:

```nginx
http {
    brotli on;
    brotli_comp_level 5;
    brotli_min_length 1024;
    brotli_types
        text/plain
        text/css
        application/javascript
        application/json
        application/xml
        image/svg+xml;
}
```

Các directive Brotli không có sẵn trong mọi bản Nginx. Nếu module chưa được cài, cấu hình có thể khiến Nginx không khởi động. Kiểm tra module, chạy kiểm tra cấu hình và thử trên staging trước khi reload.

### 6.3. Phục vụ file nén sẵn

Với Nginx, module gzip static có thể phục vụ file `.gz` đã tạo trước:

```nginx
location /assets/ {
    gzip_static on;
}
```

Việc phục vụ file Brotli nén sẵn cần module hoặc cơ chế tương ứng của web server/CDN. Không giả định `gzip_static` cũng xử lý `.br`.

Khi dùng pre-compressed assets, kiểm tra:

- File `.br`/`.gz` có khớp chính xác với asset gốc không?
- Server chỉ chọn coding mà client hỗ trợ không?
- Header `Content-Encoding` có đúng với file đã gửi không?
- `Vary: Accept-Encoding` có được trả phù hợp không?
- Cache có phân biệt biến thể nén không?

### 6.4. Apache và các nền tảng khác

Apache có thể dùng `mod_deflate` để nén gzip theo MIME type; một số môi trường có thêm module Brotli. IIS, Node.js, Java application server và CDN cũng có cơ chế riêng.

Nguyên tắc chung không thay đổi:

1. Client gửi `Accept-Encoding`.
2. Server chọn coding được hỗ trợ.
3. Response gửi `Content-Encoding` tương ứng.
4. Cache phân biệt biến thể qua `Vary` hoặc cơ chế cache key tương đương.
5. Client giải nén và nhận nội dung gốc.

## 7. Vary: Accept-Encoding và cache

Một lỗi triển khai quan trọng là nén response đúng nhưng cache không phân biệt phiên bản nén và không nén.

### 7.1. Vì sao cần Vary?

Giả sử cùng URL `/assets/app.js` có hai response:

- Client A hỗ trợ Brotli và nhận `Content-Encoding: br`.
- Client B chỉ hỗ trợ gzip và cần response gzip hoặc identity.

Nếu cache lưu một phiên bản rồi trả cho mọi client mà không xét `Accept-Encoding`, client có thể nhận coding không hỗ trợ hoặc response không phù hợp.

Header thường dùng:

```http
Vary: Accept-Encoding
```

Nó báo cho cache rằng response có thể thay đổi theo giá trị `Accept-Encoding` trong request. CDN có thể dùng cache key riêng hoặc chuẩn hóa header theo các biến thể được hỗ trợ, nhưng phải giữ hành vi tương đương.

### 7.2. Vary có thể tồn tại cùng các giá trị khác

Ví dụ response phụ thuộc cả ngôn ngữ và encoding:

```http
Vary: Accept-Encoding, Accept-Language
```

Không ghi đè các giá trị `Vary` khác do ứng dụng hoặc CDN cần dùng. Cần kiểm tra nhiều tầng proxy vì header có thể bị thay đổi khi đi qua origin, reverse proxy và CDN.

### 7.3. Cache-Control và asset có hash

CSS/JS có tên file chứa hash nội dung thường có thể cache lâu vì khi nội dung đổi, tên file cũng đổi. Ví dụ:

```http
Cache-Control: public, max-age=31536000, immutable
Vary: Accept-Encoding
Content-Encoding: br
```

HTML thường cần chính sách cache ngắn hơn hoặc revalidation vì nội dung có thể thay đổi mà URL không đổi. Dù cache policy khác nhau, các biến thể nén vẫn cần được xử lý chính xác.

### 7.4. ETag và phiên bản nén

Nếu server tạo ETag cho response, cần bảo đảm validator tương thích với representation được gửi. Nội dung gzip và Brotli có byte khác nhau dù sau giải nén cho cùng nội dung. Proxy/CDN phải quản lý validator và cache variant đúng cách để tránh trả nhầm representation.

Không tự tạo cùng một ETag mạnh cho các byte representation khác nhau nếu tầng phục vụ cần phân biệt chúng. Hãy để web server/CDN quản lý validator theo cấu hình hỗ trợ.

## 8. Đo hiệu quả nén HTTP

Không thể xác nhận nén chỉ bằng việc nhìn file nguồn hoặc cấu hình server. Cần gửi request có `Accept-Encoding` và đọc response thực tế.

### 8.1. Kiểm tra bằng curl

Trên Windows có thể dùng `curl.exe` để tránh alias PowerShell:

```powershell
curl.exe -sS -D - -o NUL `
  -H "Accept-Encoding: br, gzip" `
  -w "downloaded=%{size_download}`n" `
  https://www.example.com/assets/app.js
```

Lệnh này gửi GET, hiển thị response headers, bỏ phần thân vào `NUL` và in số byte tải xuống theo báo cáo của curl. Hãy tìm:

- `Content-Encoding: br` hoặc `Content-Encoding: gzip`.
- `Vary: Accept-Encoding`.
- `Content-Type` phù hợp với tài nguyên.
- Status code và redirect có đúng không.

Để kiểm tra response không nén, có thể gửi:

```powershell
curl.exe -sS -D - -o NUL `
  -H "Accept-Encoding: identity" `
  -w "downloaded=%{size_download}`n" `
  https://www.example.com/assets/app.js
```

So sánh `size_download` giữa hai request. Nếu CDN hoặc server không hỗ trợ identity theo cách mong đợi, hãy xem header thực tế và kiểm tra thêm tại origin.

### 8.2. Không chỉ dùng HEAD

Request HEAD hữu ích để xem header, nhưng một số máy chủ hoặc proxy xử lý HEAD khác GET. Khi xác minh content compression, hãy dùng GET để kiểm tra response thực tế. Có thể dùng `-I` để tham khảo, nhưng không nên kết luận chỉ từ HEAD.

### 8.3. Kiểm tra bằng Chrome DevTools

Trong tab Network:

1. Mở trang cần kiểm tra.
2. Chọn request loại Document, Stylesheet hoặc Script.
3. Xem Response Headers và tìm `Content-Encoding`.
4. Kiểm tra `Vary: Accept-Encoding`.
5. So sánh cột Size hoặc thông tin truyền tải với kích thước resource sau giải nén nếu DevTools hiển thị cả hai.
6. Thử tải lại với cache tắt để quan sát request thực tế.
7. Kiểm tra cả HTML, CSS và JavaScript thay vì chỉ một file.

Tên cột và cách hiển thị có thể thay đổi theo phiên bản trình duyệt. Phân biệt số byte truyền trên mạng với kích thước tài nguyên sau giải nén.

### 8.4. Kiểm tra nhiều điều kiện

- Client gửi `Accept-Encoding: br, gzip`.
- Client chỉ gửi gzip.
- Client yêu cầu identity.
- Request đến origin và request qua CDN.
- Cache lạnh và cache nóng.
- HTML động và asset tĩnh.
- Desktop, mobile và các trình duyệt mục tiêu.

Không phải mọi CDN đều phục vụ cùng coding ở origin và edge. Cần kiểm tra đường đi thực tế mà người dùng nhận được.

### 8.5. Tính tỷ lệ giảm dung lượng

Có thể tính:

\[
\text{Tỷ lệ giảm} = \frac{S_{gốc}-S_{nén}}{S_{gốc}}\times 100\%
\]

Ví dụ minh họa: file CSS gốc 200 KB, response gzip 50 KB:

\[
\frac{200-50}{200}\times 100\%=75\%
\]

Tỷ lệ này là mức giảm số byte truyền so với representation gốc trong phép đo. Không nên dùng một tỷ lệ mẫu làm cam kết cho mọi tài nguyên.

## 9. Ảnh hưởng của nén đến hiệu suất và SEO

### 9.1. Giảm thời gian truyền dữ liệu

Khi payload nhỏ hơn, trình duyệt cần tải ít byte hơn qua mạng. Lợi ích thường rõ hơn với:

- Kết nối di động hoặc băng thông thấp.
- HTML lớn.
- Bundle CSS/JavaScript lớn.
- Người dùng ở xa máy chủ hoặc CDN edge.
- Trang có nhiều tài nguyên văn bản.

### 9.2. Liên hệ với Core Web Vitals

Nén có thể góp phần cải thiện trải nghiệm tải trang:

- Giảm byte HTML ban đầu có thể hỗ trợ việc tải document nhanh hơn.
- Giảm CSS có thể giúp stylesheet quan trọng đến sớm hơn.
- Giảm JavaScript có thể giúp tải bundle nhanh hơn, đặc biệt khi mạng là nút thắt.

Tuy nhiên, nén không tự động cải thiện mọi chỉ số. LCP còn phụ thuộc server response, tài nguyên LCP, ảnh, CSS chặn render và các yếu tố khác. INP phụ thuộc đáng kể vào xử lý JavaScript và tương tác; nén file không làm giảm trực tiếp thời gian thực thi. CLS chủ yếu liên quan đến bố cục và thay đổi kích thước.

### 9.3. Tác động đến crawl và tài nguyên máy chủ

Payload nhỏ hơn có thể giảm lượng dữ liệu truyền cho crawler và người dùng. Nhưng nén động tiêu tốn CPU, nên nếu cấu hình mức nén quá cao hoặc nén lặp lại không có cache, thời gian phản hồi máy chủ có thể tăng.

Với website lớn, nên cân bằng giữa:

- Số byte truyền.
- CPU dùng để nén.
- Thời gian phản hồi.
- Tỷ lệ cache hit.
- Tần suất thay đổi nội dung.

### 9.4. Nén không phải yếu tố xếp hạng độc lập

Nén HTTP là biện pháp tối ưu hiệu suất và hạ tầng. Nó có thể hỗ trợ trải nghiệm trang, nhưng không bảo đảm thứ hạng tăng. Cần xem cùng chất lượng nội dung, khả năng crawl/index, trải nghiệm người dùng và các yếu tố kỹ thuật khác.

## 10. Những lưu ý về bảo mật và tính đúng đắn

### 10.1. Tránh nén hai lần

Nếu ứng dụng đã nén gzip rồi reverse proxy tiếp tục nén lần nữa, response có thể bị mã hóa lồng hoặc header không khớp với nội dung. Trình duyệt có thể không giải nén được hoặc phải giải nén nhiều lớp không mong muốn.

Chọn một tầng chịu trách nhiệm nén cho mỗi response hoặc cấu hình các tầng nhận biết coding hiện có. Không tự thêm `Content-Encoding` nếu chưa thực sự mã hóa phần thân tương ứng.

### 10.2. Chọn ngưỡng và mức nén hợp lý

Nén payload rất nhỏ có thể không đem lại lợi ích đáng kể vì overhead và chi phí CPU. Mức nén cao hơn thường tốn nhiều CPU hơn trong khi mức giảm bổ sung có thể nhỏ.

Hãy đo trên dữ liệu thật, chọn ngưỡng tối thiểu và mức nén phù hợp với loại nội dung, lưu lượng và năng lực máy chủ.

### 10.3. Cẩn trọng với dữ liệu bí mật trong response HTTPS

Một số kiểu tấn công như BREACH khai thác việc nén response HTTPS có chứa bí mật cùng dữ liệu do kẻ tấn công kiểm soát hoặc có thể đoán. Trong ứng dụng có phản hồi chứa token hoặc bí mật, cần đánh giá nguy cơ khi nén các response đó.

Biện pháp giảm rủi ro có thể gồm không nén response nhạy cảm trong điều kiện dễ bị khai thác, không phản chiếu dữ liệu không tin cậy cạnh bí mật, dùng token phù hợp và giới hạn khả năng quan sát lặp lại. Đây là quyết định bảo mật của ứng dụng; không nên tắt nén toàn bộ website mà không đánh giá phạm vi.

### 10.4. MIME type phải chính xác

Máy chủ thường chọn tài nguyên để nén dựa trên `Content-Type`. Nếu CSS bị trả sai MIME type hoặc JavaScript dùng loại nội dung không được đưa vào danh sách nén, nó có thể không được nén.

Kiểm tra response thực tế:

```http
Content-Type: text/css
Content-Encoding: br
```

Không chỉ dựa vào phần mở rộng `.css` hoặc `.js`; cấu hình có thể phụ thuộc MIME type mà server trả.

## 11. Quy trình audit và khắc phục nén HTTP

1. **Lập danh sách tài nguyên:** lấy HTML, CSS, JavaScript, JSON, XML và SVG quan trọng từ các trang mẫu.
2. **Đo kích thước gốc:** ghi nhận kích thước representation không nén.
3. **Kiểm tra request:** xác nhận client gửi `Accept-Encoding` phù hợp.
4. **Kiểm tra response:** đọc `Content-Encoding`, `Content-Type`, `Vary` và status code.
5. **So sánh dung lượng:** đo byte truyền của identity, gzip và Brotli khi có thể.
6. **Xác định tầng phục vụ:** origin, reverse proxy hay CDN đang thực hiện nén.
7. **Kiểm tra cache:** bảo đảm cache phân biệt biến thể encoding và không trả sai response.
8. **Chọn nén động/tĩnh:** HTML động thường nén runtime; CSS/JS có hash có thể pre-compress.
9. **Kiểm tra ngoại lệ:** file nhỏ, file đã nén sẵn và response chứa dữ liệu nhạy cảm.
10. **Triển khai staging:** kiểm tra cấu hình, lỗi giải nén, MIME type và các trình duyệt mục tiêu.
11. **Triển khai production:** theo dõi CPU, TTFB, byte truyền, cache hit và lỗi tài nguyên.
12. **Đo lại:** so sánh trước/sau trên cùng URL, cùng điều kiện mạng và cùng loại cache.

```mermaid
flowchart TD
    A[Chọn HTML, CSS, JS cần kiểm tra] --> B[Request gửi Accept-Encoding]
    B --> C[Kiểm tra response Content-Encoding]
    C --> D{Có gzip hoặc br?}
    D -- Không --> E[Kiểm tra MIME, server, CDN và cấu hình]
    D -- Có --> F[Kiểm tra Vary và cache variant]
    F --> G[Đo byte truyền và thời gian phản hồi]
    E --> H[Chọn nén động hoặc pre-compression]
    H --> I[Kiểm thử staging]
    G --> J{Lợi ích tốt và không lỗi?}
    I --> J
    J -- Không --> K[Điều chỉnh ngưỡng, mức nén hoặc phạm vi]
    K --> I
    J -- Có --> L[Triển khai và theo dõi production]
```

## 12. Ví dụ thực hành: kiểm tra nén HTML, CSS và JavaScript

Một website thương mại điện tử có các tài nguyên sau:

| Tài nguyên | Kích thước gốc minh họa | Hiện trạng |
|---|---:|---|
| HTML trang danh mục | 120 KB | Chưa có `Content-Encoding` |
| CSS chính | 180 KB | Đã minify nhưng chưa nén HTTP |
| JavaScript bundle | 650 KB | Đã minify, server trả gzip |
| SVG icon | 18 KB | Chưa nén |
| Ảnh WebP | 90 KB | Đã dùng định dạng nén ảnh |

Các kích thước chỉ là dữ liệu giả định để minh họa cách audit.

### 12.1. Đo phản hồi hiện tại

Gửi request với `Accept-Encoding: br, gzip` cho HTML, CSS và JS. Ghi lại status, `Content-Type`, `Content-Encoding`, `Vary` và số byte truyền. Nếu HTML không có `Content-Encoding`, kiểm tra xem response có đủ lớn và MIME type có nằm trong danh sách nén không.

### 12.2. Phân tích kết quả

- HTML 120 KB: phù hợp để nén động tại server hoặc CDN.
- CSS 180 KB: phù hợp với gzip/Brotli; có thể tạo `.br` và `.gz` trong build.
- JavaScript 650 KB: đã gzip; thử Brotli nếu hạ tầng và client hỗ trợ, đồng thời xem xét code splitting vì nén không giảm thời gian thực thi.
- SVG 18 KB: có thể nén vì là văn bản, nhưng cần đo lợi ích thực tế.
- WebP 90 KB: thường không cần gzip/Brotli bổ sung vì ảnh đã nén.

### 12.3. Cấu hình và kiểm thử

1. Bật gzip cho HTML, CSS, JavaScript và SVG phù hợp.
2. Bật Brotli nếu server/CDN hỗ trợ và có phương án fallback gzip.
3. Tạo asset `.br`/`.gz` trong build cho CSS/JS có hash.
4. Bảo đảm `Vary: Accept-Encoding` hoặc cache key tương đương.
5. Kiểm tra không có response bị nén hai lần.
6. Thử client chỉ hỗ trợ gzip và client hỗ trợ Brotli.
7. So sánh byte truyền, TTFB và thời gian tải trên cùng điều kiện.
8. Theo dõi CPU server và cache hit sau khi triển khai.

### 12.4. Tiêu chí đạt

- HTML, CSS và JavaScript đủ điều kiện được nén.
- Response khai báo đúng `Content-Encoding`.
- Cache phân biệt các biến thể encoding.
- Trình duyệt giải nén và thực thi tài nguyên bình thường.
- Dung lượng truyền giảm so với identity.
- Không làm tăng lỗi response, CPU hoặc thời gian phản hồi vượt mức chấp nhận.
- Các tài nguyên đã nén sẵn không bị nén lại không cần thiết.

## 13. Những lỗi thường gặp

- **Chỉ cấu hình Accept-Encoding:** đây là header request; cần kiểm tra `Content-Encoding` trong response.
- **Không có Content-Encoding:** server có thể chưa bật nén, MIME type không khớp hoặc CDN bỏ qua response.
- **Khai báo sai coding:** header nói `br` nhưng body là gzip hoặc identity.
- **Thiếu Vary:** cache có thể trả biến thể nén sai cho client.
- **Nén hai lần:** ứng dụng và proxy cùng nén một response mà không phối hợp.
- **Nén file ảnh/video đã nén:** tốn CPU mà giảm dung lượng rất ít.
- **Nén payload quá nhỏ:** lợi ích không bù chi phí.
- **Mức nén quá cao cho nội dung động:** tăng CPU và TTFB.
- **Không cập nhật file pre-compressed:** file `.br` hoặc `.gz` không khớp asset mới.
- **Sai MIME type:** CSS/JS không được đưa vào danh sách nén.
- **Chỉ kiểm tra HEAD:** phản hồi GET thực tế có thể khác.
- **Chỉ kiểm tra origin:** CDN có thể phục vụ header và coding khác.
- **Đồng nhất nén với minification:** nén giảm byte truyền nhưng không tự giảm code thực thi.
- **Cho rằng nén bảo đảm tăng thứ hạng:** nén hỗ trợ hiệu suất nhưng không phải cam kết ranking.
- **Bỏ qua response nhạy cảm:** nén nội dung có bí mật cùng dữ liệu do người dùng kiểm soát có thể tạo rủi ro BREACH trong một số điều kiện.

## 14. Checklist kiểm tra HTTP compression

- [ ] Đã xác định các tài nguyên HTML, CSS, JavaScript và JSON quan trọng.
- [ ] Request gửi `Accept-Encoding` phù hợp.
- [ ] Response trả `Content-Encoding` đúng với dữ liệu thực tế.
- [ ] Đã thử gzip và Brotli trên các client mục tiêu.
- [ ] `Content-Type` chính xác và MIME type cần thiết nằm trong cấu hình nén.
- [ ] Có `Vary: Accept-Encoding` hoặc cache key tương đương.
- [ ] Cache/CDN không trả nhầm biến thể coding.
- [ ] `Content-Length` và ETag do tầng phục vụ quản lý nhất quán.
- [ ] Không nén lặp hoặc khai báo `Content-Encoding` sai.
- [ ] Không nén lại ảnh, video, font hoặc archive đã nén sẵn nếu không có lợi ích.
- [ ] Có ngưỡng kích thước và mức nén phù hợp.
- [ ] CSS/JS tĩnh có thể được pre-compress khi phù hợp.
- [ ] Đã kiểm tra response GET qua origin và CDN.
- [ ] Đã so sánh byte truyền trước/sau và theo dõi CPU/TTFB.
- [ ] Đã đánh giá response có dữ liệu nhạy cảm trước khi bật nén rộng.
- [ ] Đã xác minh trình duyệt vẫn giải nén, render và thực thi bình thường.

## Kết luận

Nén HTTP giảm dung lượng HTML, CSS và JavaScript bằng cách mã hóa phần thân response với gzip hoặc Brotli. Client thông báo khả năng hỗ trợ qua `Accept-Encoding`; server chọn coding và trả `Content-Encoding`, còn `Vary: Accept-Encoding` giúp cache phân biệt các biến thể. Hãy ưu tiên nội dung văn bản đủ lớn, chọn nén động cho response tạo theo request và nén sẵn cho asset tĩnh, đồng thời tránh nén lại định dạng đã nén. Kiểm tra response GET qua origin/CDN, đo byte truyền, xác nhận MIME type và cache, rồi theo dõi CPU cùng thời gian phản hồi. Nén là một phần của tối ưu hiệu suất; cần phối hợp với tối ưu mã nguồn và tài nguyên để cải thiện trải nghiệm tải trang.
