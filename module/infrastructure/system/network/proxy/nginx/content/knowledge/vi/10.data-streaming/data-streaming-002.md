# Giới hạn kích thước request body bằng client_max_body_size

## 1. Vì sao Nginx cần giới hạn kích thước request body?

Khi Nginx phục vụ ứng dụng web hoặc đứng trước backend dưới vai trò **reverse proxy**, client có thể gửi dữ liệu trong **request body**: JSON tạo đơn hàng, biểu mẫu, ảnh đại diện, tệp PDF, bản sao lưu hoặc dữ liệu upload qua API. Nếu không có chính sách kích thước rõ ràng, một request quá lớn có thể tiêu thụ băng thông, thời gian đọc dữ liệu, dung lượng lưu tạm, tài nguyên mạng hoặc tài nguyên xử lý của backend.

Nginx có directive **`client_max_body_size`** để đặt giới hạn độ lớn body của HTTP request. Khi body vượt mức cho phép, Nginx có thể từ chối request bằng **HTTP 413 Content Too Large**, thường gặp dưới cách hiển thị lịch sử là **413 Request Entity Too Large** hoặc **413 Payload Too Large**.

Bài thuộc chương **Truyền dữ liệu** của module `NETWORK_PROXY_NGINX`. Directive này đặc biệt quan trọng khi triển khai Nginx làm web server/reverse proxy với `server`, `location`, `upstream`, cân bằng tải, TLS/HTTPS và các chức năng như cache, WebSocket, gRPC, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

Một số tình huống thực tế:

- Ứng dụng bán hàng chỉ nhận JSON nhỏ, nên có thể giới hạn body ở vài trăm KiB hoặc một vài MiB.
- Endpoint ảnh đại diện cho phép file nhỏ, trong khi endpoint tài liệu cần mức lớn hơn.
- Dịch vụ upload qua Nginx trả 413 trước khi ứng dụng nhận được request đầy đủ.
- Client upload file “vừa đúng 1 MiB” nhưng gửi bằng `multipart/form-data` và bị 413 vì body còn chứa metadata của biểu mẫu.
- Tăng dung lượng upload trong ứng dụng mà quên giới hạn ở Nginx, CDN hoặc load balancer phía trước.

**Mục tiêu học tập**

Sau bài này, bạn có thể:

1. Hiểu `client_max_body_size` giới hạn **request body**, không phải response body, độ dài URL hay header.
2. Viết và đặt directive tại đúng ngữ cảnh `http`, `server` hoặc `location`.
3. Giải thích giá trị mặc định, hậu tố đơn vị `k`/`m`/`g` và giá trị `0`.
4. Phân biệt kiểm tra body có `Content-Length` và body truyền theo từng phần.
5. Tạo backend thử nghiệm nhận POST, gửi request bằng `curl` và xác nhận mã 413.
6. Phân biệt `client_max_body_size` với buffer, timeout, rate limit và giới hạn phía backend.
7. Chẩn đoán 413 trong chuỗi proxy nhiều lớp dựa trên log và kết quả đo cụ thể.

## 2. Request body là gì và khác header, URL ra sao?

Một HTTP request có thể gồm **request line**, **headers** và **body**:

```http
POST /api/upload HTTP/1.1
Host: upload.example.test
Content-Type: application/json
Content-Length: 26

{"name":"nginx","ok":true}
```

Trong ví dụ, dòng `POST /api/upload HTTP/1.1` và những header không phải body. Phần JSON sau dòng trống mới là **request body**. Header `Content-Length` cho biết số byte của body khi được dùng và hợp lệ. Con số trong ví dụ chỉ mang tính minh họa; để kiểm tra độ dài thực tế phải đo đúng số byte được gửi.

### Các loại body thường gặp

| Trường hợp | Body chứa gì? | Lưu ý khi giới hạn |
|---|---|---|
| `POST` JSON | Dữ liệu JSON | Giới hạn theo byte của body HTTP, không phải số thuộc tính JSON |
| `POST` form | Dữ liệu được mã hóa dạng biểu mẫu | Body có thể dài hơn chuỗi mà người dùng nhập |
| `multipart/form-data` | Một hoặc nhiều file cộng ranh giới part và header của từng part | **Body lớn hơn kích thước riêng của file** |
| `PUT` / `PATCH` | Tệp hoặc dữ liệu cập nhật | Vẫn chịu `client_max_body_size` nếu body đi qua Nginx |
| HTTP request không có body | Không có dữ liệu body hoặc body rỗng | Thường không chạm giới hạn kích thước body |

**Điểm mấu chốt:** `client_max_body_size` đo kích thước **body mà Nginx nhận và xử lý**, không phải tổng số byte client gửi tính cả URL, header và TCP/TLS framing.

Giới hạn độ dài URL và request header do các cơ chế khác quản lý, ví dụ các buffer đọc request line/header của HTTP core module. Không thể tăng `client_max_body_size` để sửa mọi lỗi liên quan request header quá lớn.

### Kích thước biểu mẫu multipart có overhead

Một file 1 MiB gửi bằng:

```bash
curl -F 'file=@photo.bin' http://127.0.0.1:18080/upload/
```

không tạo body dài chính xác 1 MiB. Body multipart còn có boundary, header `Content-Disposition`, tên trường, tên file, phân cách dòng và các byte khác. Vì thế nếu `client_max_body_size 1m;`, **file 1 MiB có thể bị từ chối** vì request body tổng cộng vượt 1 MiB.

Cần xác định chính sách theo **tổng request body** và chừa overhead hợp lý. Ứng dụng vẫn có thể cần một giới hạn riêng theo **kích thước tệp** hoặc **số lượng tệp**.

## 3. Cú pháp, đơn vị và giá trị mặc định

Cú pháp:

```nginx
client_max_body_size size;
```

Ví dụ:

```nginx
client_max_body_size 256k;
client_max_body_size 1m;
client_max_body_size 10m;
client_max_body_size 2g;
```

Nginx hỗ trợ hậu tố kích thước thường dùng:

| Giá trị | Giới hạn theo byte |
|---|---:|
| `512` | 512 byte |
| `256k` | 262.144 byte (256 KiB) |
| `1m` | 1.048.576 byte (1 MiB) |
| `10m` | 10.485.760 byte (10 MiB) |
| `2g` | 2.147.483.648 byte (2 GiB) |

Các hậu tố `k`, `m`, `g` trong cách viết kích thước Nginx sử dụng lũy thừa của 1024, không phải đơn vị thập phân MB theo lũy thừa của 1000. Tránh ghi `10MB` hay `10MiB` như một giá trị directive nếu cú pháp parser không hỗ trợ; dùng `10m`.

**Giá trị mặc định của `client_max_body_size` là `1m`.** Vì vậy, một Nginx mới cài có thể từ chối request body lớn hơn 1 MiB ngay cả khi ứng dụng phía sau cho phép upload lớn hơn.

### Giá trị `0`: tắt kiểm tra giới hạn của directive

```nginx
client_max_body_size 0;
```

`0` **vô hiệu hóa giới hạn kích thước body của riêng directive này**. Nó **không** có nghĩa hệ thống cho phép upload vô hạn trong thực tế:

- Proxy/CDN ở phía trước có thể có giới hạn riêng.
- Backend, framework hoặc API gateway có thể giới hạn kích thước.
- Đĩa tạm, RAM, thời gian chờ, tốc độ mạng và quota hệ thống vẫn có giới hạn.
- Lưu lượng quá lớn có thể tạo rủi ro từ chối dịch vụ và chi phí tài nguyên.

Không nên bật `0` toàn cục chỉ để giải quyết một endpoint upload đặc biệt. Ưu tiên đặt một mức hợp lý cho từng nhóm URL.

## 4. Đặt directive ở đâu: http, server và location

`client_max_body_size` được dùng trong những ngữ cảnh:

- `http` — mức mặc định chung cho các server nằm trong HTTP context.
- `server` — mức áp dụng cho một virtual host.
- `location` — mức áp dụng cho một nhóm URI hoặc endpoint cụ thể.

Ví dụ nhiều mức:

```nginx
http {
    # Giá trị dùng chung khi không được ghi đè ở cấp thấp hơn.
    client_max_body_size 2m;

    server {
        listen 80;
        server_name app.example.test;

        # Ghi đè mức chung cho virtual host này.
        client_max_body_size 4m;

        location /api/ {
            proxy_pass http://127.0.0.1:9000;
            # Không khai báo riêng: kế thừa 4m của server.
        }

        location /avatar/ {
            client_max_body_size 1m;
            proxy_pass http://127.0.0.1:9000;
        }

        location /documents/ {
            client_max_body_size 20m;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Khi Nginx chọn `location /avatar/`, giới hạn có hiệu lực ở ví dụ là **1 MiB**. Với `/documents/` là **20 MiB**. Với `/api/` là **4 MiB**, nhờ kế thừa từ `server`.

**Quy tắc quan trọng:** giá trị khai báo ở ngữ cảnh cụ thể hơn **ghi đè** giá trị kế thừa, chứ không cộng dồn. Nếu bạn đặt `client_max_body_size 20m;` tại location mà request thực sự đi qua, giới hạn 4 MiB ở server sẽ không được cộng thêm thành 24 MiB.

Trong bản cài phổ biến, file `/etc/nginx/nginx.conf` chứa `http { ... }` và include các file `/etc/nginx/conf.d/*.conf` vào bên trong. Nếu file đã được include trong `http`, **không tạo một khối `http` thứ hai** trong file đó; chỉ khai báo các directive `server`/`location` thích hợp.

### Chú ý location matching

Nginx chọn `location` theo quy tắc exact, prefix và regex; vì vậy phải đặt giới hạn ở **location thật sự xử lý request**.

Ví dụ:

```nginx
location /uploads/ {
    client_max_body_size 20m;
    proxy_pass http://127.0.0.1:9000;
}

location ~* \.php$ {
    client_max_body_size 1m;
    proxy_pass http://127.0.0.1:9000;
}
```

Nếu request `/uploads/submit.php` khớp regex và regex location được chọn thay cho prefix thường, giới hạn có thể là **1 MiB**, không phải 20 MiB. Khi cần một prefix được ưu tiên trước các regex cùng cấp, cân nhắc `location ^~ /uploads/` và kiểm thử các URI cụ thể.

Không nên vội tăng giới hạn toàn cục khi chỉ một endpoint bị lỗi; trước tiên hãy xác minh request thực sự vào `server`/`location` nào.

## 5. Nginx phát hiện body vượt giới hạn khi nào?

Một request body có thể được gửi với kích thước biết trước hoặc được truyền dần. Nginx có thể phát hiện vượt giới hạn ở những thời điểm khác nhau.

### 5.1. Có Content-Length

Với HTTP/1.1 request có header hợp lệ:

```http
POST /upload/ HTTP/1.1
Host: upload.example.test
Content-Length: 1572864
Content-Type: application/octet-stream

...1572864 bytes...
```

Nếu giới hạn là `client_max_body_size 1m;`, kích thước 1.572.864 byte (1,5 MiB) **lớn hơn** 1.048.576 byte. Khi Nginx có đủ thông tin để áp dụng giới hạn và kiểm tra request body, nó có thể từ chối bằng 413 **trước khi đọc hoặc chuyển toàn bộ body**.

Việc response 413 xuất hiện sớm là hành vi có ích để tránh tiêu thụ tài nguyên không cần thiết. Tuy nhiên, không nên khẳng định Nginx **luôn** phải hoàn thành toàn bộ handshake, đọc hết body hoặc chuyển tất cả byte cho upstream trước khi từ chối.

Một số client sử dụng `Expect: 100-continue` để chờ server cho phép gửi body lớn. Khi có thể quyết định từ header, server/proxy có thể trả lỗi ngay thay vì cho phép client truyền body. Cách hiển thị của công cụ kiểm thử còn phụ thuộc phiên bản, giao thức và chuỗi proxy.

### 5.2. Không có Content-Length biết trước

Với HTTP/1.1 `Transfer-Encoding: chunked`, độ dài body tổng thể có thể không có sẵn ở header đầu tiên. Nginx đọc các phần dữ liệu và theo dõi dung lượng; khi body vượt giới hạn trong quá trình xử lý, nó có thể trả 413.

```text
Client                    Nginx                    Backend
  │                         │                          │
  ├── Header -------------->│                          │
  ├── Chunk 1 ------------->│                          │
  ├── Chunk 2 ------------->│                          │
  ├── ... ----------------->│                          │
  │                         ├─ Vượt ngưỡng?            │
  │<── HTTP 413 ------------┤                          │
  │                         │                          │
```

Nếu cấu hình cho phép **streaming request body** tới upstream trong khi dữ liệu còn đang đến, backend **có thể đã nhận một phần body** trước khi Nginx phát hiện quá ngưỡng. Do đó không nên coi 413 luôn là bằng chứng backend **chưa nhận bất kỳ byte nào**.

HTTP/2 có cơ chế stream/data frame riêng; không dùng `Transfer-Encoding: chunked` theo kiểu HTTP/1.1. Vẫn cần chính sách kích thước body cho các request mang dữ liệu.

### 5.3. Lớn hơn và bằng giới hạn

Về nguyên tắc, `client_max_body_size` kiểm tra **body có vượt quá mức cấu hình hay không**. Một body đúng bằng giới hạn không phải trường hợp “lớn hơn”, nhưng trong thực hành cần nhớ:

- Dữ liệu đo phải tính bằng **byte body thực tế**.
- `multipart/form-data` có overhead ngoài dữ liệu file.
- Có thể có các proxy khác trong chuỗi giới hạn thấp hơn.
- Ứng dụng có thể tự từ chối ngay cả khi Nginx chấp nhận request.

Muốn kiểm tra ranh giới, dùng request có body được tạo với kích thước xác định và ghi lại số byte thực sự gửi.

## 6. HTTP 413 nghĩa là gì?

Trong HTTP, mã **413** cho biết server không muốn hoặc không thể xử lý request vì nội dung gửi lên quá lớn theo chính sách của nó. Một số trang hoặc công cụ vẫn hiển thị cụm từ lịch sử *Request Entity Too Large*/*Payload Too Large*, trong khi cách gọi hiện đại là *Content Too Large*.

Ví dụ phản hồi:

```http
HTTP/1.1 413 Content Too Large
Content-Type: text/html
Connection: close

<html><body>413 Content Too Large</body></html>
```

Đây là phản hồi minh họa. Header, body HTML và reason phrase thực tế phụ thuộc phiên bản, cấu hình và lớp proxy đã trả response.

### 413 không đồng nghĩa 502 hoặc 504

| Mã HTTP | Ý nghĩa thường gặp | Hướng điều tra |
|---|---|---|
| `413` | Request body vượt giới hạn cho phép | `client_max_body_size`, CDN/WAF, backend upload limit |
| `400` | Request không hợp lệ theo cách một thành phần xử lý | Framing/body/header, syntax, proxy/app |
| `404` | Route/tài nguyên không tồn tại | `server`/`location`, rewrite, backend |
| `408` | Server timeout khi chờ request | Tốc độ gửi request, timeout mạng |
| `502` | Proxy gặp sự cố giao tiếp hoặc phản hồi upstream không hợp lệ | Backend, cổng, giao thức, kết nối |
| `504` | Proxy timeout chờ upstream | Độ trễ backend, kết nối, timeout |

413 có thể xuất hiện **ngay tại Nginx**, từ CDN/WAF trước Nginx hoặc từ backend phía sau. Chỉ nhìn status code chưa đủ để biết lớp nào áp dụng giới hạn.

### Backend có luôn thấy request bị 413 không?

Không. Khi Nginx tự áp dụng `client_max_body_size` và từ chối request trước khi proxy, backend có thể không ghi nhận request tương ứng. Nếu backend tự có giới hạn riêng, Nginx có thể kết nối backend và nhận một response 413 từ upstream.

Khi điều tra, kiểm tra đồng thời **access/error log của Nginx**, **upstream status** và **log của ứng dụng** thay vì chỉ mở rộng một giới hạn.

## 7. client_max_body_size không phải request buffering

Nginx có nhiều directive liên quan tới request body, nhưng chúng giải quyết những bài toán khác nhau.

| Directive | Tác dụng | Có thay thế `client_max_body_size` không? |
|---|---|---|
| `client_max_body_size` | Giới hạn tổng kích thước body theo chính sách | Chính directive đặt giới hạn |
| `client_body_buffer_size` | Kích thước bộ đệm khi đọc body | Không; body lớn có thể được ghi ra tệp tạm |
| `client_body_temp_path` | Nơi lưu tệp tạm cho request body nếu được dùng | Không; chỉ thay vị trí lưu tạm |
| `client_body_timeout` | Timeout giữa các lần đọc body từ client | Không; giới hạn về thời gian chờ, không phải dung lượng |
| `proxy_request_buffering` | Quyết định Nginx buffer toàn bộ request body trước khi gửi upstream hay gửi dần khi khả thi | Không; streaming không đồng nghĩa bỏ giới hạn |
| `proxy_buffering` | Buffer **response từ upstream** | Không liên quan trực tiếp tới hạn mức request body |
| `proxy_read_timeout` | Timeout giữa các lần đọc từ upstream | Không giới hạn dung lượng request body |
| `limit_req` | Giới hạn tốc độ request theo khóa | Không giới hạn byte body của mỗi request |
| `limit_conn` | Giới hạn số kết nối/định nghĩa concurrent connections theo khóa | Không quyết định kích thước body |

### 7.1. client_body_buffer_size không tăng hạn mức upload

Ví dụ:

```nginx
location /upload/ {
    client_max_body_size 10m;
    client_body_buffer_size 128k;
    proxy_pass http://127.0.0.1:9000;
}
```

Nginx cho phép body tối đa 10 MiB theo directive kích thước, dù buffer body chỉ 128 KiB. Khi request body lớn hơn buffer, Nginx có thể dùng tệp tạm trên đĩa theo cơ chế của nó. Điều đó tiêu thụ disk I/O và dung lượng lưu tạm nhưng không có nghĩa body bị từ chối chỉ vì buffer nhỏ.

Tương tự, tăng `client_body_buffer_size` lên 10 MiB **không làm thay đổi** `client_max_body_size` đang là 1 MiB.

### 7.2. proxy_request_buffering on/off

Ví dụ:

```nginx
location /upload/ {
    client_max_body_size 20m;
    proxy_request_buffering on;
    proxy_pass http://127.0.0.1:9000;
}
```

Khi buffering **bật**, Nginx thường đọc toàn bộ request body rồi mới chuyển lên upstream, có thể giữ một phần trong RAM và phần còn lại ở file tạm. Tác dụng thường gặp là tách tốc độ upload của client khỏi cách backend nhận body, nhưng có thể tốn thêm đĩa và thêm độ trễ trước khi backend được gọi.

Khi buffering **tắt**:

```nginx
location /upload/ {
    client_max_body_size 20m;
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://127.0.0.1:9000;
}
```

Nginx có thể chuyển body dần tới backend khi nhận từ client, nhưng **`client_max_body_size` vẫn áp dụng**. Nếu phía client gửi chunked và muốn tránh buffering không cần thiết, phiên bản/giao thức proxy upstream ảnh hưởng cách Nginx có thể stream body; cấu hình `proxy_http_version 1.1` giúp đáp ứng điều kiện thường được nhắc trong tài liệu proxy module.

**Đánh đổi khi stream:** sau khi Nginx bắt đầu gửi body đến upstream, khả năng thử lại sang backend khác bị hạn chế hơn; nếu phát hiện body quá lớn khi đã stream một phần, backend có thể nhận dữ liệu không hoàn chỉnh. Ứng dụng phải xử lý an toàn những upload bị ngắt.

Vì vậy, `proxy_request_buffering off` không phải một cách “lách” giới hạn; đó là lựa chọn kiến trúc luồng truyền dữ liệu.

## 8. Lab: Nginx + backend nhận POST để kiểm chứng 413

Để kiểm chứng `client_max_body_size` đúng nghĩa, cần một endpoint **thực sự đọc request body**. Không nên dùng `location /upload/ { return 200 "ok"; }` làm test chính, vì handler `return` có thể kết thúc xử lý mà không đọc body; kết quả đó không chứng minh hệ thống có chấp nhận upload thực tế hay không.

Ví dụ lab này dùng Nginx làm reverse proxy tới một backend Node.js đơn giản. Backend chỉ **đếm byte nhận được** và trả JSON; nó không lưu file. Nếu máy chưa có Node.js, bạn có thể thay bằng bất kỳ backend thử nghiệm nào thực sự nhận POST/PUT và báo số byte đã đọc.

### 8.1. Chạy backend thử nghiệm

Trên terminal của máy thử nghiệm có Node.js, chạy:

```bash
node -e '
const http = require("http");
http.createServer((req, res) => {
  let bytes = 0;
  req.on("data", chunk => { bytes += chunk.length; });
  req.on("end", () => {
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ method: req.method, path: req.url, bytes }));
  });
}).listen(19000, "127.0.0.1", () => console.log("backend on 19000"));
'
```

Giữ terminal này hoạt động trong lúc thử. Backend lắng nghe **chỉ trên loopback** tại cổng 19000 và trả lại số byte body thực sự nhận. Khi xong, nhấn `Ctrl+C` ở terminal backend.

Lưu ý: đây là code dành cho lab, không phải server upload production. Nó không xác thực client, không giới hạn tốc độ hay xử lý an toàn tất cả các trường hợp lỗi. Do chỉ đếm byte, nó không lưu file ra đĩa.

### 8.2. Cấu hình Nginx theo server và location

Đặt khối `server` dưới đây trong ngữ cảnh `http` của cấu hình thử nghiệm. Nếu dùng `/etc/nginx/conf.d/*.conf` được include từ `http`, **không lồng thêm một khối `http` khác** vào file đó.

```nginx
server {
    listen 127.0.0.1:18080;
    server_name upload.test;

    # Hạn mức chung cho virtual host.
    client_max_body_size 2m;

    location /upload/ {
        # Ghi đè: chỉ cho body không vượt 1 MiB.
        client_max_body_size 1m;

        proxy_pass http://127.0.0.1:19000;
        proxy_set_header Host $host;
        proxy_request_buffering on;
    }

    location /large-upload/ {
        # Endpoint có hạn mức riêng cao hơn.
        client_max_body_size 4m;

        proxy_pass http://127.0.0.1:19000;
        proxy_set_header Host $host;
    }

    location = /healthz {
        default_type text/plain;
        return 200 "nginx-ok\n";
    }
}
```

Ở đây:

- `/upload/` có hạn mức **1 MiB**.
- `/large-upload/` có hạn mức **4 MiB**.
- `/healthz` là phép thử tiến trình/route, **không phải phép thử upload body**.
- `proxy_pass` **không có URI phía sau địa chỉ**, nên backend nhận đường dẫn dạng `/upload/` hoặc `/large-upload/` trong trường hợp không rewrite.
- Backend Node.js phải đang chạy; nếu không, request được phép theo dung lượng vẫn có thể lỗi 502.

Kiểm tra Nginx:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19000'
```

Chỉ reload khi `nginx -t` thành công. Nếu cổng đã bị chiếm, chọn cổng thử nghiệm khác và sửa nhất quán trong cả backend, Nginx và các lệnh `curl`.

### 8.3. Tạo hai body có kích thước xác định

Trên Linux, tạo hai tệp thử nghiệm vô hại bằng `dd`:

```bash
dd if=/dev/zero of=/tmp/nginx-body-512k.bin bs=1024 count=512
dd if=/dev/zero of=/tmp/nginx-body-1536k.bin bs=1024 count=1536

wc -c /tmp/nginx-body-512k.bin /tmp/nginx-body-1536k.bin
```

Kết quả đếm byte dự kiến:

```text
 524288 /tmp/nginx-body-512k.bin
1572864 /tmp/nginx-body-1536k.bin
```

Dùng `--data-binary @file` để gửi **body nhị phân** mà không thêm cấu trúc multipart; `curl` sẽ lấy dữ liệu tệp làm body request. Nếu dùng `-F`, hãy nhớ overhead multipart làm body lớn hơn file.

### 8.4. Thử body nhỏ hơn giới hạn

```bash
curl -i -H 'Host: upload.test' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/nginx-body-512k.bin \
  http://127.0.0.1:18080/upload/data
```

Khi Nginx/backend hoạt động đúng, backend trả HTTP 200 và JSON tương tự:

```json
{"method":"POST","path":"/upload/data","bytes":524288}
```

Đây là kiểm tra **body đã được backend đọc**. Việc chỉ thấy Nginx listener hoạt động hoặc endpoint `/healthz` trả 200 không đủ để kết luận upload body thành công.

### 8.5. Thử body vượt 1 MiB

```bash
curl -i -H 'Host: upload.test' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/nginx-body-1536k.bin \
  http://127.0.0.1:18080/upload/data
```

Với `client_max_body_size 1m;` ở `/upload/`, kết quả kỳ vọng là HTTP **413** từ Nginx. Backend thường không trả JSON thành công cho request bị chặn bởi Nginx ở bước này.

Tùy thời điểm client gửi body, có thể thấy `curl` hiển thị thêm thông tin kết nối hoặc dừng gửi dữ liệu; đọc **status HTTP**, `nginx error_log` và thông tin `curl -v` nếu cần để giải thích đúng.

### 8.6. Cùng body nhưng khác location

```bash
curl -i -H 'Host: upload.test' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/nginx-body-1536k.bin \
  http://127.0.0.1:18080/large-upload/data
```

Body 1,5 MiB **không vượt** hạn mức 4 MiB tại `/large-upload/`, nên backend dự kiến trả HTTP 200 và JSON `"bytes":1572864`.

**Bài học từ thử nghiệm:** cấu hình ở `location` cụ thể hơn có thể đặt hạn mức khác với `server`. Khi debug, cần xác định request rơi vào location nào, không chỉ tìm một dòng `client_max_body_size` bất kỳ trong file.

### 8.7. Dọn dữ liệu thử nghiệm

```bash
rm -f /tmp/nginx-body-512k.bin /tmp/nginx-body-1536k.bin
```

Chỉ xóa đúng các tệp đã tạo trong lab. Nếu máy có nhiều Nginx/người dùng đang dùng cổng 18080, hãy dừng hoặc gỡ riêng cấu hình thử nghiệm một cách có kiểm soát.

## 9. Thử nghiệm với multipart/form-data

Để thấy overhead của biểu mẫu file:

```bash
curl -i -H 'Host: upload.test' \
  -F 'file=@/tmp/nginx-body-512k.bin' \
  -F 'description=demo' \
  http://127.0.0.1:18080/upload/form
```

Lệnh này phải chạy **trước khi dọn tệp ở bước 8.7** hoặc sau khi tạo lại tệp. Backend Node.js chỉ đếm toàn bộ body, không phân tích multipart. Số byte in ra sẽ lớn hơn **524.288 byte** vì có boundary, part header và các ký tự phân cách.

Nếu muốn upload một file “đến 10 MiB” qua multipart, không nên đặt chính xác `client_max_body_size 10m;` rồi kỳ vọng mọi file 10 MiB đều đi qua. Có thể đặt mức Nginx cao hơn một khoảng phù hợp để chứa overhead, đồng thời đặt kiểm soát chính xác kích thước tệp và loại file tại ứng dụng.

### HTTP body khác Content-Length header

`Content-Length` phản ánh tổng số byte body khi được dùng và được xác định đúng. Không nên tự đặt một header `Content-Length` khác kích thước body thực gửi bằng `curl -H` để “qua mặt” `client_max_body_size`; request không nhất quán có thể bị từ chối hoặc gây lỗi framing. Dùng `--data-binary` với file thật để công cụ HTTP tạo message nhất quán.

## 10. Khi nào nên đặt hạn mức theo từng endpoint?

Không có một con số đúng cho mọi ứng dụng. Nên đánh giá loại dữ liệu và nghiệp vụ.

| Nhóm endpoint | Ví dụ hạn mức minh họa | Lý do |
|---|---|---|
| JSON API thông thường | `256k` đến `2m` | Body thường nhỏ; đặt theo schema thực tế |
| Tạo ảnh đại diện | `2m` đến `8m` | Có file và overhead biểu mẫu |
| Upload tài liệu | `20m` hoặc mức đã quy định | Phụ thuộc yêu cầu sản phẩm |
| Nhập dữ liệu hàng loạt | `50m` hoặc mức riêng | Cần thêm kiểm soát tốc độ, CPU và disk |
| Endpoint không cần body | Mức nhỏ phù hợp | Hạn chế body ngoài ý muốn, nhưng không thay validation ứng dụng |

**Đây chỉ là ví dụ thiết kế, không phải chuẩn hoặc khuyến nghị chung cho production.** Con số cần xuất phát từ điều kiện nghiệp vụ, hạ tầng, rủi ro DoS, giới hạn upstream và kiểm thử.

Ví dụ:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    client_max_body_size 1m;

    location /api/ {
        client_max_body_size 512k;
        proxy_pass http://127.0.0.1:9000;
    }

    location /upload/avatar/ {
        client_max_body_size 6m;
        proxy_pass http://127.0.0.1:9000;
    }

    location /upload/documents/ {
        client_max_body_size 24m;
        proxy_pass http://127.0.0.1:9000;
    }
}
```

Ví dụ chứng chỉ chỉ để minh họa, cần các file có thật và chính sách TLS phù hợp. Nếu `/upload/avatar/` còn khớp regex location được ưu tiên hơn, hạn mức từ location regex đó có thể áp dụng thay; hãy kiểm tra thuật toán `location` của cấu hình thực tế.

Việc client kết nối HTTPS **không thay đổi bản chất của hạn mức body**. TLS ảnh hưởng bảo mật và CPU, còn `client_max_body_size` vẫn giới hạn HTTP request body sau khi Nginx xử lý giao thức.

## 11. Nhiều lớp proxy: giới hạn nào quyết định?

Trong thực tế, request có thể đi qua nhiều lớp:

```text
Client
  │  Body 8 MiB
  ▼
CDN / WAF      giới hạn 5 MiB  ───> trả 413 tại CDN/WAF
  │
  ▼
Load balancer  giới hạn 10 MiB
  │
  ▼
Nginx         client_max_body_size 20m
  │
  ▼
Backend       giới hạn 15 MiB
```

Nếu lớp phía trước chỉ cho 5 MiB, việc tăng Nginx từ 1 MiB lên 20 MiB **không giúp** request 8 MiB vượt qua CDN/WAF. Ngược lại, nếu Nginx cho 20 MiB nhưng backend chỉ cho 15 MiB, backend có thể trả 413 hoặc mã lỗi khác theo ứng dụng.

**Cách làm đúng:** liệt kê các giới hạn ở mỗi lớp, xác định lớp nào trả lỗi, rồi điều chỉnh chính sách một cách nhất quán. Không nên mở giới hạn ở tất cả các lớp lên vô hạn chỉ vì một khách hàng báo upload thất bại.

Nếu Nginx phân phối request đến nhiều backend bằng `upstream`, các backend có thể có giới hạn khác nhau. Khi đó người dùng có thể thấy upload lúc thành công lúc thất bại tùy backend được chọn; cần đồng bộ chính sách backend và ghi `$upstream_addr` để điều tra.

### Vị trí 413 trong chuỗi

- **413 do CDN/WAF trước Nginx:** có thể **không có access log** tương ứng trên Nginx.
- **413 do Nginx tự sinh:** error log có thể báo request entity/body quá lớn, và request có thể không được chuyển upstream.
- **413 do backend:** Nginx có thể ghi `$upstream_status=413`, cho thấy có phản hồi từ upstream.
- **Ứng dụng dùng mã khác:** một số backend tự xử lý lỗi upload bằng 400/422 hay mã khác; cần xem body và log thực tế.

## 12. Logging và quan sát để chẩn đoán

Trong ngữ cảnh `http`, có thể tạo access log phục vụ kiểm tra kích thước body:

```nginx
log_format upload_diag
    '$remote_addr "$request" status=$status '
    'content_length="$http_content_length" '
    'request_length=$request_length '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time';
```

Trong `server`:

```nginx
access_log /var/log/nginx/upload_diag.log upload_diag;
```

Các biến cần hiểu đúng:

| Biến | Ý nghĩa |
|---|---|
| `$http_content_length` | Giá trị header `Content-Length` client gửi, nếu có; không phải lúc nào cũng tồn tại |
| `$request_length` | Tổng độ dài request Nginx đã ghi nhận, gồm request line, header và body nhận được; **không phải chỉ body** |
| `$status` | HTTP status mà Nginx trả cho client |
| `$upstream_addr` | Địa chỉ upstream được liên hệ, nếu có |
| `$upstream_status` | Mã trạng thái liên quan upstream, nếu có |
| `$request_time` | Thời gian xử lý request theo cách Nginx ghi nhận |

**Không lấy `$request_length` làm số byte chính xác của file upload**. Nó bao gồm cả request line/header và chỉ phản ánh dữ liệu được Nginx đọc trong vòng đời request. Với upload bị từ chối sớm, Nginx có thể chưa nhận toàn bộ body.

Để xem nguyên nhân 413, kiểm tra error log tại vị trí do bản cài cấu hình, ví dụ:

```bash
sudo tail -n 50 /var/log/nginx/error.log
```

Thông điệp như “client intended to send too large body” thường gợi ý `Content-Length` vượt `client_max_body_size`. Câu chữ có thể thay đổi theo phiên bản và tình huống; cần đối chiếu cấu hình thực tế.

### Xác minh cấu hình đang được Nginx nạp

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -t` kiểm tra cú pháp; `nginx -T` in cấu hình hợp nhất sau include. Chỉ xem output trong môi trường có quyền, vì file cấu hình có thể chứa thông tin triển khai nhạy cảm.

Khi có nhiều location, phải xét **giới hạn có hiệu lực tại đường xử lý request**, không chỉ xem một dòng `client_max_body_size` tìm được đầu tiên.

## 13. Quy trình xử lý sự cố 413 từng bước

**Bước 1 — Ghi lại request cụ thể.** Xác định URL, HTTP method, `Content-Type`, file/form, kích thước body thực và trạng thái phản hồi. Có thể dùng:

```bash
curl -v -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/nginx-body-1536k.bin \
  http://127.0.0.1:18080/upload/data
```

**Bước 2 — Xác định lớp trả 413.** So khớp thời gian request với access/error log Nginx, CDN/WAF nếu có và backend. Nếu không thấy request tới Nginx, kiểm tra phía trước; nếu `$upstream_status` là 413, kiểm tra backend.

**Bước 3 — Xác định virtual host và location.** So `Host`, `server_name`, `location`, regex priority, rewrite và internal redirect. Cùng một path có thể áp dụng giới hạn khác nếu đi vào location khác.

**Bước 4 — Kiểm tra byte thực tế.** Đừng chỉ nhìn kích thước file hiển thị trên giao diện; body multipart có overhead. `Content-Length` có thể hữu ích khi hợp lệ và có mặt, còn với body streaming cần xem cách client truyền và cách proxy đọc.

**Bước 5 — Kiểm tra directive có liên quan nhưng khác mục tiêu.** `client_body_buffer_size`, `client_body_temp_path`, `proxy_request_buffering` và timeout có thể ảnh hưởng hiệu năng/đường đi upload, nhưng **không thay thế** `client_max_body_size`.

**Bước 6 — Chọn mức phù hợp rồi kiểm thử ranh giới.** Thay đổi đúng scope, chạy `nginx -t`, reload, thử body nhỏ hơn/đúng bằng/vượt mức và thêm trường hợp multipart.

**Bước 7 — Theo dõi tài nguyên.** Sau khi tăng mức giới hạn, kiểm tra RAM, disk temp, CPU/backend và lưu lượng. Chính sách cho phép body lớn không đảm bảo ứng dụng có thể xử lý nó hiệu quả.

### Bảng sự cố phổ biến

| Triệu chứng | Cách diễn giải có thể | Hướng kiểm tra |
|---|---|---|
| Mới cài Nginx, POST 2 MiB bị 413 | Mặc định `1m` chưa được ghi đè | Scope `http`/`server`/`location`, `nginx -T` |
| Upload 1 MiB qua multipart bị 413 | Tổng body vượt 1 MiB vì overhead | Dùng body nhị phân để test, đo Content-Length |
| Nâng limit ở server nhưng vẫn 413 | Location cụ thể/regex có limit thấp hơn | Xác định location thực tế được chọn |
| Tăng limit Nginx mà không tác dụng | CDN/WAF hoặc backend có giới hạn riêng | Log từng lớp, upstream status |
| Body nhỏ vẫn lỗi | Backend/route/protocol không phù hợp, không nhất thiết do limit | Status, error log, backend và `proxy_pass` |
| Upload lớn chậm, đầy disk | Buffering body ra file tạm hoặc băng thông chậm | `client_body_buffer_size`, temp path, disk quota |
| Dùng streaming rồi backend nhận body dở | Vượt limit hoặc client ngắt sau khi đã gửi phần đầu | Backend xử lý upload gián đoạn, buffering policy |
| Cứ gặp 502 khi thử upload | Backend chưa chạy hoặc timeout/sai cổng | `upstream_addr`, error log, kiểm tra backend |
| HTTP 413 có HTML mặc định | Nginx hoặc lớp proxy khác tạo response lỗi | Nguồn 413, tùy biến trang lỗi/API nếu cần |
| WebSocket/gRPC lỗi không rõ nguyên nhân | Không phải mọi lỗi giao thức đều do body size | Kiểm tra handshake/protocol và log riêng |

## 14. Thiết kế bảo mật và vận hành

`client_max_body_size` là một **lớp bảo vệ tài nguyên**, không phải giải pháp đầy đủ cho an toàn upload.

Các biện pháp bổ sung:

1. **Giới hạn theo nghiệp vụ:** ứng dụng kiểm tra file type, cấu trúc nội dung, số file, kích thước file và quyền của người upload.
2. **Đặt hạn mức hợp lý cho từng route:** API JSON khác endpoint video/backup. Tránh mở `client_max_body_size 0;` toàn cục nếu không cần.
3. **Kiểm soát tốc độ và đồng thời:** dùng các cơ chế rate/connection limit thích hợp và bảo vệ tầng mạng/CDN.
4. **Bảo vệ lưu trữ tạm:** giám sát disk quota, quyền và tài nguyên của thư mục chứa request body tạm.
5. **Timeout hợp lý:** `client_body_timeout` có thể giúp xử lý client gửi quá chậm giữa các lần đọc; không thay thế mọi biện pháp chống slow upload.
6. **Đồng bộ giới hạn nhiều lớp:** CDN, Nginx, backend và ứng dụng cần chính sách tương thích.
7. **Theo dõi HTTP 413 và độ trễ:** số lần bị từ chối tăng đột ngột có thể chỉ ra lỗi client, thay đổi workload hoặc hoạt động không mong muốn.
8. **Giữ dữ liệu nhạy cảm ngoài log:** không log nguyên body upload, thông tin xác thực hoặc token trong query.

Khi dùng **cache**, cần nhớ `client_max_body_size` xử lý request đầu vào, còn cache response hoạt động theo cơ chế khác. Khi dùng **WebSocket**, request nâng cấp ban đầu là HTTP request nhưng dữ liệu sau khi tunnel được thiết lập không thể coi đơn giản là nhiều HTTP request body thông thường. Khi dùng **gRPC**, lưu lượng dựa trên HTTP/2 và có quy tắc message size riêng trong gRPC/backend; không dùng `client_max_body_size` như cách duy nhất để kiểm soát độ lớn của từng thông điệp gRPC trên một stream.

### Có nên đặt chung một mức cho toàn hệ thống?

Chỉ khi workload thật sự đồng nhất. Nếu toàn bộ hệ thống API nhận JSON nhỏ, mức chung có thể hữu ích. Nếu có upload file lớn, hãy đặt **ngoại lệ rõ ràng** cho đúng endpoint, đồng thời kiểm tra các location regex hoặc rewrite có thể làm request đi sang route khác. Một chính sách nhỏ theo mặc định và lớn hơn theo quyền/đường dẫn thường dễ vận hành hơn một mức rất cao cho mọi request.

## 15. Bài tập tự kiểm tra

### Bài 1 — Dung lượng và giá trị mặc định

Không khai báo `client_max_body_size` ở bất kỳ cấp nào. Nginx thường có mức mặc định bao nhiêu?

**Đáp án:** `1m`, tương đương 1.048.576 byte request body. Từng bản triển khai có thể còn giới hạn bên ngoài hoặc do ứng dụng.

### Bài 2 — Kế thừa theo location

Có:

```nginx
server {
    client_max_body_size 4m;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }

    location /upload/ {
        client_max_body_size 12m;
        proxy_pass http://127.0.0.1:9000;
    }
}
```

**Câu hỏi:** giới hạn ở `/api/orders` và `/upload/file` là bao nhiêu?

**Đáp án:** lần lượt là 4 MiB và 12 MiB, giả sử các request thật sự vào đúng hai location trong cấu hình.

### Bài 3 — Multipart 1 MiB

Một file 1 MiB gửi bằng `multipart/form-data` bị từ chối dù Nginx đặt `client_max_body_size 1m;`. Vì sao?

**Đáp án:** body multipart còn thêm boundary, part headers và ký tự phân cách, nên tổng body vượt 1 MiB. Giới hạn Nginx áp dụng cho body đầy đủ, không chỉ dữ liệu của file.

### Bài 4 — Dùng buffering để tăng hạn mức?

Một bạn đặt `client_body_buffer_size 8m;` trong khi `client_max_body_size 1m;`. Body 4 MiB có được chấp nhận không?

**Đáp án:** không, chỉ tăng buffer không làm thay đổi giới hạn `client_max_body_size`. Nginx vẫn có thể trả 413.

### Bài 5 — Streaming có bỏ qua giới hạn không?

`proxy_request_buffering off;` có làm `client_max_body_size` mất hiệu lực không?

**Đáp án:** không. Chúng là hai directive độc lập. Nginx vẫn áp dụng giới hạn khi nhận body; trong một số điều kiện streaming, backend có thể đã nhận một phần dữ liệu trước khi Nginx phát hiện vượt ngưỡng.

### Bài 6 — Nginx cho 20m nhưng vẫn 413

Nginx đặt `client_max_body_size 20m;` mà client gửi 8 MiB vẫn bị 413. Phía trước có CDN giới hạn 5 MiB. Cần tăng ở đâu?

**Đáp án:** trước tiên xác nhận CDN là lớp trả 413. Nếu chính sách cho phép 8 MiB, phải điều chỉnh mức ở CDN hoặc thiết kế đường upload khác phù hợp; tăng Nginx không giúp request đi qua lớp bị chặn trước đó.

### Bài 7 — Có phải request_length chính là kích thước body?

Trong access log, `$request_length=1049000`. Có thể kết luận body dài đúng 1.049.000 byte không?

**Đáp án:** không. `$request_length` bao gồm cả request line, header và body mà Nginx ghi nhận. Dùng phép thử có tệp body biết trước độ dài hoặc số byte tại backend để đo chính xác.

### Bài 8 — Giới hạn 0

`client_max_body_size 0;` có phải “upload vô hạn tuyệt đối” không?

**Đáp án:** không. Nó chỉ tắt kiểm tra kích thước body của directive này; các giới hạn ở upstream, CDN, hệ thống tệp, bộ nhớ, backend và thời gian chờ vẫn tồn tại.

## 16. Ghi nhớ và tài liệu chính thức

- `client_max_body_size size;` kiểm soát **kích thước HTTP request body**. Mặc định là `1m`; `0` tắt riêng phép kiểm tra này.
- Có thể cấu hình ở `http`, `server` hoặc `location`; giá trị ở cấp cụ thể hơn ghi đè giá trị kế thừa khi request được xử lý ở scope đó.
- Body vượt hạn mức có thể tạo **HTTP 413**. `Content-Length` giúp Nginx nhận biết sớm khi hợp lệ; body truyền dần có thể bị phát hiện vượt ngưỡng trong lúc đọc.
- **Multipart có overhead**; file đúng bằng hạn mức có thể khiến body tổng vượt hạn mức.
- `client_body_buffer_size`, `proxy_request_buffering`, `client_body_timeout` và `proxy_buffering` có mục đích khác, không tự tăng/bỏ hạn mức body.
- Trong hệ thống có CDN/WAF, Nginx và backend, **lớp giới hạn thấp nhất trên đường request** có thể quyết định kết quả. Cần xác định đúng nơi trả 413.
- Muốn kiểm chứng chấp nhận upload, hãy gửi POST tới endpoint **thực sự đọc body**, rồi quan sát số byte tại backend, status và log Nginx.

Tài liệu tham khảo chính thức:

- [Nginx — client_max_body_size](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_max_body_size): ngữ cảnh, mặc định, mã 413 và giá trị 0.
- [Nginx — client_body_buffer_size](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_body_buffer_size): bộ đệm đọc request body.
- [Nginx — client_body_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_body_timeout): timeout khi nhận body từ client.
- [Nginx — proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering): buffering/streaming request body tới upstream.
- [HTTP Semantics — 413 Content Too Large](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.14): ý nghĩa status 413.

Một cấu hình tốt không chỉ “tăng số m” để upload chạy được. Cần **đặt hạn mức đúng endpoint, hiểu byte body thực tế, biết Nginx xử lý body ra sao và kiểm tra những giới hạn trên toàn chuỗi proxy**. Khi đó bạn có thể xử lý 413 chính xác mà vẫn giữ được kiểm soát tài nguyên và độ tin cậy của ứng dụng.
