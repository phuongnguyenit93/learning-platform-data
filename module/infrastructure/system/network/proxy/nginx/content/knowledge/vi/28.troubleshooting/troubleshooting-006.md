# Lỗi 400 hoặc 431 liên quan đến header, cookie và giới hạn kích thước

Một request có thể thất bại trước khi Nginx chuyển nó tới ứng dụng. Nguyên nhân thường gặp là request header không hợp lệ hoặc quá lớn: cookie tích lũy qua nhiều lần đăng nhập, token xác thực có payload dài, header tracing bị lặp, hoặc một proxy phía trước thêm nhiều trường chuyển tiếp. Client có thể thấy HTTP 400 hoặc 431, trong khi backend không ghi nhận request nào.

Khi điều tra, cần xác định **thành phần nào đã từ chối request** và **phần nào của request vượt giới hạn**. Request line, header, request body và response header từ upstream có các giới hạn khác nhau. Tăng một buffer bất kỳ có thể không giải quyết đúng lỗi, đồng thời làm tăng mức bộ nhớ mà Nginx có thể cấp cho nhiều kết nối đồng thời.

Bài học này hướng dẫn cách phân biệt 400, 431, 414 và 413; hiểu **client_header_buffer_size** và **large_client_header_buffers**; nhận diện cookie, Authorization và header forwarding gây phình request; chẩn đoán qua nhiều proxy; và điều chỉnh giới hạn theo nhu cầu có kiểm soát.

## 1. Hiểu các lỗi HTTP liên quan đến kích thước request

Không phải mọi lỗi “request too large” đều cùng một nguyên nhân. Trước khi sửa cấu hình, hãy xác định phần dữ liệu bị giới hạn.

| Status | Ý nghĩa | Phần request liên quan | Hướng điều tra |
|---|---|---|---|
| **400 Bad Request** | Request sai cú pháp hoặc không thể phân tích theo quy tắc của server | Header không hợp lệ, header field quá lớn theo cách Nginx xử lý, Host hoặc request syntax sai | Error log Nginx, định dạng header và buffer đọc request |
| **431 Request Header Fields Too Large** | Server từ chối vì header fields quá lớn, riêng lẻ hoặc tổng thể | Cookie, Authorization, tracing hoặc tổng kích thước header | Xác định hop trả 431 và đo từng header |
| **414 URI Too Long** | Request target/URI quá dài | Path, query string hoặc request line | Độ dài URI, query parameter và large_client_header_buffers |
| **413 Content Too Large** | Request body vượt giới hạn cho phép | Upload, JSON body, form hoặc file | client_max_body_size và giới hạn body ở các hop |

### 1.1. Vì sao Nginx có thể trả 400 khi header quá lớn?

Theo hành vi được mô tả trong tài liệu Nginx, nếu một request header field không thể nằm trong một buffer lớn được cấp cho header, Nginx trả **400 Bad Request**. Nếu request line không vừa một buffer, Nginx trả **414 Request-URI Too Large**.

Vì vậy, client thấy 400 không nhất thiết có nghĩa header sai cú pháp. Error log có thể cho biết Nginx đã gặp dòng header quá lớn khi đọc request headers.

**431** là status HTTP dành cho trường hợp các request header fields quá lớn. Status này có thể được phát ra bởi ứng dụng, CDN, WAF, API gateway, ingress controller hoặc một proxy khác trên đường đi. Khi thấy 431, không nên mặc định Nginx trực tiếp tạo response đó; hãy xác định hop nào trả status.

### 1.2. Phân biệt request header với request body

Ví dụ:

~~~http
POST /api/import HTTP/1.1
Host: app.example.com
Content-Type: application/json
Content-Length: 12000000
Authorization: Bearer example-token

{"items":[...]}
~~~

- Host, Content-Type, Content-Length và Authorization thuộc request header.
- JSON sau dòng trống là request body.
- Header có thể bị giới hạn bởi client_header_buffer_size và large_client_header_buffers.
- Body có giới hạn riêng, thường liên quan tới client_max_body_size và cơ chế buffering.

Nếu body quá lớn, Nginx thường trả 413. Tăng large_client_header_buffers không phải cách sửa lỗi upload bị từ chối.

### 1.3. Phân biệt request header với response header từ upstream

Khi Nginx proxy tới ứng dụng, ứng dụng có thể trả response header quá lớn, ví dụ nhiều Set-Cookie hoặc header metadata dài. Đây là chiều **upstream response**, không phải client request.

Một số directive liên quan:

| Directive | Chức năng |
|---|---|
| client_header_buffer_size | Buffer ban đầu để đọc request header từ client |
| large_client_header_buffers | Số lượng và kích thước buffer lớn dùng khi request line/header cần thêm chỗ |
| client_max_body_size | Giới hạn kích thước request body |
| client_body_buffer_size | Buffer để đọc request body |
| proxy_buffer_size | Buffer đọc phần đầu response từ upstream, thường chứa response headers |
| fastcgi_buffer_size | Buffer đọc phần đầu response từ FastCGI upstream |

Nếu error log ghi upstream sent too big header while reading response header from upstream, hãy điều tra response header và proxy_buffer_size. Không tăng buffer request header để xử lý lỗi response header.

## 2. Nginx đọc request line và header bằng buffer như thế nào?

Nginx phải đọc request line và header trước khi có thể chọn virtual host, location và chuyển request tới upstream. Các buffer được cấp phát theo cấu hình trong context http hoặc server.

### 2.1. client_header_buffer_size

client_header_buffer_size xác định kích thước buffer ban đầu để đọc request header. Giá trị mặc định thường là **1k**.

Ví dụ:

~~~nginx
http {
    client_header_buffer_size 1k;
}
~~~

Nếu request line và các header nhỏ vừa buffer này, Nginx có thể xử lý mà không cần cấp phát buffer lớn hơn. Khi dữ liệu không vừa, Nginx có thể sử dụng các buffer được khai báo trong large_client_header_buffers.

Không nên tăng buffer ban đầu quá lớn chỉ vì một số request có cookie dài. Buffer ban đầu ảnh hưởng tới nhiều kết nối hơn so với buffer lớn chỉ cấp khi cần.

### 2.2. large_client_header_buffers

Cú pháp:

~~~nginx
large_client_header_buffers number size;
~~~

Ví dụ:

~~~nginx
http {
    large_client_header_buffers 4 8k;
}
~~~

- number: số buffer lớn tối đa được dùng để đọc một request.
- size: kích thước mỗi buffer.
- Giá trị mặc định thường là 4 8k.
- Buffer lớn được cấp phát khi cần; sau khi request kết thúc và connection chuyển sang keepalive, các buffer lớn này được giải phóng theo hành vi Nginx.

Có hai giới hạn cần chú ý:

1. Request line phải nằm trong một buffer; nếu vượt kích thước một buffer, Nginx trả 414.
2. Mỗi header field cũng phải nằm trong một buffer; một field quá lớn có thể khiến Nginx trả 400.

Số lượng buffer giới hạn lượng bộ nhớ lớn Nginx có thể sử dụng để đọc phần header của một request. Vì vậy, không chỉ nhìn kích thước mỗi buffer mà bỏ qua số buffer và số kết nối đồng thời.

### 2.3. Ví dụ điều chỉnh có kiểm soát

Nếu ứng dụng thực sự cần một số header dài hơn mặc định, có thể thử:

~~~nginx
http {
    client_header_buffer_size 2k;
    large_client_header_buffers 4 16k;
}
~~~

Đây là giá trị minh họa, không phải khuyến nghị áp dụng chung. Với cấu hình này, một request line hoặc một header field riêng lẻ vẫn phải vừa trong buffer 16 KiB. Tổng lượng buffer lớn có thể được cấp cho một request tối đa theo cấu hình là 4 × 16 KiB, nhưng buffer chỉ được cấp khi cần.

Hãy thay đổi từng bước nhỏ, kiểm tra bằng nginx -t, triển khai ở staging, sau đó thử lại request đại diện. Không tăng lên 64k hoặc 128k trên mọi virtual host nếu chưa đo nhu cầu và đánh giá mức tiêu thụ bộ nhớ khi có nhiều kết nối đồng thời.

### 2.4. Buffer lớn có thể ảnh hưởng bộ nhớ như thế nào?

Giả sử nhiều kết nối cùng gửi header lớn và Nginx phải cấp phát buffer lớn. Ngân sách bộ nhớ có thể tăng theo số kết nối đang xử lý request và số buffer cần cấp.

Ước lượng thận trọng để lập ngân sách:

\[
Memory_{header} \approx ConcurrentRequests \times NumberOfBuffers \times BufferSize
\]

Đây là ước lượng biên trên đơn giản, không phải dự báo chính xác mức RSS. Nginx cấp buffer theo nhu cầu; không phải mọi connection đều luôn giữ đủ toàn bộ buffer lớn. Tuy vậy, khi tăng number hoặc size, một lượng kết nối đồng thời lớn có thể làm memory pressure tăng đáng kể.

Cần xem thêm:

- Số kết nối đồng thời và số request đang đọc header.
- worker_connections và giới hạn file descriptor.
- Memory limit của container/cgroup.
- Rate limit và connection limit.
- Thời gian client gửi header và client_header_timeout.

### 2.5. client_header_timeout

client_header_timeout đặt thời gian Nginx chờ client gửi toàn bộ request header. Giá trị mặc định thường là 60 giây.

Ví dụ:

~~~nginx
http {
    client_header_timeout 15s;
}
~~~

Timeout này giúp hạn chế client giữ connection quá lâu mà gửi header rất chậm. Nó không tăng kích thước header được phép. Chọn giá trị phù hợp với mạng client thực tế; đặt quá thấp có thể làm client trên mạng chậm bị ngắt dù header hợp lệ.

## 3. Những header thường làm request phình to

Header tăng dần theo thời gian thường là nguyên nhân khó nhận ra. Một request riêng lẻ có thể nhỏ, nhưng sau nhiều lần đăng nhập hoặc tích hợp thêm middleware, tổng header có thể vượt giới hạn.

### 3.1. Cookie tích lũy

Browser gửi cookie phù hợp với domain/path trong header Cookie. Một ứng dụng có thể tích lũy nhiều cookie từ:

- Session và refresh token.
- CSRF token.
- Preference hoặc feature flag.
- Cookie do nhiều ứng dụng cùng domain tạo.
- Cookie cũ chưa được xóa sau khi đổi tên hoặc đổi phiên bản.
- Cookie dùng cho nhiều subdomain với phạm vi domain rộng.

Ví dụ:

~~~http
Cookie: session_id=...; csrf_token=...; locale=vi; preferences=...; experiment=...
~~~

Nếu mỗi cookie chứa một JWT hoặc state dài, header Cookie có thể tăng nhanh. Cookie được gửi lại trên nhiều request phù hợp domain/path, vì vậy phần dữ liệu này có thể lặp lại trong mọi API call.

Một số browser áp dụng giới hạn kích thước cookie riêng; quy tắc và tổng giới hạn khác nhau giữa browser. Không nên dựa vào một con số của browser để thay thế giới hạn tại proxy và server.

### 3.2. Authorization và JWT

Header Authorization có thể chứa bearer token:

~~~http
Authorization: Bearer eyJ...example...
~~~

JWT có thể lớn khi payload chứa nhiều claim, role, group, permission hoặc dữ liệu hồ sơ. Nếu token được chuyển tiếp qua nhiều service và mỗi service bổ sung thêm metadata, request header có thể càng dài.

Các hướng giảm kích thước:

- Chỉ đưa claim cần thiết vào access token.
- Dùng opaque session ID và tra cứu state ở server nếu phù hợp kiến trúc.
- Tránh nhúng danh sách quyền rất dài vào mỗi token.
- Không lặp cùng thông tin ở cookie và Authorization nếu không cần.
- Xem xét chu kỳ refresh và cách ứng dụng lưu session.

Không cắt token, bỏ claim hoặc bỏ qua kiểm tra chữ ký chỉ để request vừa giới hạn. Thay đổi định dạng token phải được phối hợp với hệ thống xác thực và backend.

### 3.3. Header forwarding và tracing

Các header sau có thể tăng kích thước khi qua nhiều lớp:

- X-Forwarded-For
- Forwarded
- X-Forwarded-Host
- X-Forwarded-Proto
- X-Request-ID
- traceparent
- tracestate
- baggage
- Header tùy chỉnh từ gateway hoặc service mesh

X-Forwarded-For có thể chứa chuỗi IP dài nếu mỗi proxy nối thêm địa chỉ. Tracing baggage có thể mang nhiều cặp key/value và được chuyển tiếp qua nhiều service. Một số middleware vô tình tạo header trùng lặp hoặc nối lại giá trị đã có.

Kiểm tra xem proxy có đang thêm lại cùng một header ở nhiều tầng hay không. Chỉ tin các header chuyển tiếp từ proxy nằm trong trust boundary; không lấy X-Forwarded-For do client tùy ý gửi làm nguồn IP đáng tin cậy.

### 3.4. User-Agent, Referer và header tùy chỉnh

User-Agent và Referer thường nhỏ hơn cookie/token nhưng vẫn có thể rất dài hoặc bất thường. Client, SDK, extension hoặc crawler có thể gửi chuỗi khác thường. Header tùy chỉnh của ứng dụng cũng có thể chứa metadata, context hoặc JSON được encode.

Không nên chấp nhận mọi header không giới hạn chỉ vì chúng đến từ client nội bộ. Hãy xác định header nào thực sự cần, giới hạn giá trị ở nơi tạo và loại bỏ header không còn sử dụng.

## 4. Cách xác định phần header gây lỗi

### 4.1. Thu thập bằng chứng ở đúng hop

Một request có thể đi qua:

~~~text
Browser / Client
    -> CDN / WAF
    -> External Load Balancer
    -> Ingress / API Gateway
    -> Nginx
    -> Application
~~~

Mỗi lớp có thể áp dụng giới hạn riêng và trả status khác nhau. Hãy ghi nhận:

- Status code và response headers client nhận được.
- Request ID hoặc correlation ID nếu có.
- Hostname, thời điểm và đường đi của request.
- Log tại CDN/WAF/load balancer/ingress.
- Nginx error log và access log.
- Log của ứng dụng nếu request đã tới backend.

Nếu có thể, trong staging hãy gửi cùng request trực tiếp tới Nginx bằng cách giữ Host header và SNI phù hợp, đồng thời bỏ qua CDN hoặc load balancer phía trước. So sánh response giúp xác định hop nào đang từ chối request. Không mở listener nội bộ ra Internet chỉ để thử nghiệm.

### 4.2. Đọc error log Nginx

Các thông báo có thể gặp:

~~~text
client sent too large header line while reading client request headers
client sent too long URI while reading client request line
client sent invalid method while reading client request line
~~~

Câu đầu gợi ý một header field quá lớn; câu thứ hai gợi ý request line/URI quá dài. Câu thứ ba chỉ ra request syntax hoặc method không hợp lệ.

Thông điệp chính xác có thể khác theo phiên bản và trường hợp. Nếu parser từ chối request sớm, access log có thể không có đầy đủ thông tin request như các request đã được xử lý bình thường. Vì vậy cần kiểm tra error log và log ở proxy phía trước.

### 4.3. Dùng curl để tái hiện có kiểm soát

Thử request thông thường:

~~~bash
curl -v --http1.1 https://app.example.com/api/profile
~~~

Thử thêm một header giả lập có kích thước tăng dần:

~~~bash
curl -v --http1.1 \
  -H 'X-Diagnostic: test-value' \
  https://app.example.com/api/profile
~~~

Có thể thay giá trị test bằng chuỗi dài được tạo riêng trong môi trường staging. Không dùng cookie thật, bearer token thật hoặc dữ liệu cá nhân trong command history, ticket hay log.

Để so sánh HTTP/2:

~~~bash
curl -v --http2 https://app.example.com/api/profile
~~~

HTTP/2 dùng HPACK để nén header trên đường truyền, nhưng không nên cho rằng nén sẽ bỏ qua giới hạn kích thước header logic ở server hoặc các hop trung gian. Các proxy có thể giải nén và áp dụng giới hạn riêng. Hãy ghi protocol và xác định nơi response được tạo.

### 4.4. Kiểm tra cookie mà không lộ giá trị

Khi cần xác định cookie nào làm header tăng:

- Dùng browser developer tools để xem tên cookie, domain, path và kích thước.
- Kiểm tra cookie do từng ứng dụng/subdomain đặt.
- Dùng profile thử nghiệm với cookie giả.
- Ghi số lượng và kích thước, không ghi nội dung session/token.
- Xóa từng nhóm cookie trong profile thử nghiệm để xác định nhóm gây ra thay đổi.

Tránh bật access log ghi toàn bộ http_cookie hoặc http_authorization. Đây là dữ liệu nhạy cảm và có thể tạo sự cố bảo mật nghiêm trọng.

### 4.5. Phân biệt header đơn lẻ và tổng header

Một header field riêng lẻ có thể vượt kích thước một buffer, ví dụ một Cookie header rất dài. Trường hợp khác, từng header đều nhỏ nhưng có quá nhiều header hoặc tổng dữ liệu lớn do nhiều middleware thêm vào.

Hãy kiểm tra riêng:

- Độ dài request line và URI.
- Độ dài từng header field.
- Số lượng header field.
- Tổng kích thước header.
- Kích thước request body.

large_client_header_buffers có cả số buffer và kích thước mỗi buffer. Tăng size giúp một field dài hơn có thể vừa trong một buffer; tăng number có thể cho phép Nginx sử dụng thêm buffer khi đọc header. Chỉ thay đổi theo bằng chứng cụ thể.

## 5. Cấu hình Nginx để xử lý header lớn hợp lệ

### 5.1. Khai báo ở context phù hợp

Ví dụ cấu hình ở cấp HTTP:

~~~nginx
http {
    client_header_buffer_size 2k;
    large_client_header_buffers 4 16k;
    client_header_timeout 15s;

    server {
        listen 443 ssl;
        server_name app.example.com;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
~~~

Các directive này có thể đặt ở context http hoặc server theo tài liệu của directive. Nếu chỉ một virtual host cần header lớn hơn, cân nhắc đặt trong server block đó để hạn chế phạm vi ảnh hưởng.

Không đặt các directive này trong location nếu context không hỗ trợ. Luôn chạy nginx -t sau khi sửa.

### 5.2. Tăng buffer theo từng bước

Một quy trình an toàn:

1. Ghi lại giá trị hiện tại và status/error log.
2. Xác định header cụ thể vượt giới hạn.
3. Xác nhận header đó hợp lệ và thực sự cần thiết.
4. Giảm kích thước header tại nguồn nếu có thể.
5. Nếu vẫn cần, tăng size ở mức nhỏ đủ đáp ứng.
6. Chỉ tăng number khi bằng chứng cho thấy số buffer là giới hạn.
7. Kiểm tra memory và số connection đồng thời.
8. Chạy nginx -t, triển khai staging và tái hiện request.
9. Kiểm tra cùng request qua tất cả proxy trung gian.
10. Theo dõi 400/431, memory, connection và error log sau rollout.

Đừng dùng một cấu hình rất lớn cho mọi server chỉ vì một endpoint SSO có token dài. Có thể giới hạn riêng virtual host hoặc route nếu kiến trúc và context cho phép.

### 5.3. Đồng bộ giới hạn trên toàn chuỗi proxy

Giả sử request đi qua CDN, load balancer, Nginx và ứng dụng. Nếu CDN cho phép 32 KiB nhưng ingress chỉ cho 16 KiB, request vẫn bị từ chối tại ingress. Nếu Nginx chấp nhận 32 KiB nhưng backend HTTP server chỉ nhận 16 KiB, ứng dụng vẫn có thể trả 400 hoặc 431.

Lập bảng giới hạn:

| Hop | Giới hạn cần xác minh | Bằng chứng |
|---|---|---|
| Client/browser | Cookie quota và hành vi gửi header | Developer tools, browser profile |
| CDN/WAF | Request header size/count | Provider config và edge logs |
| Load balancer | Header size/count và protocol | LB config, access logs |
| Ingress/Nginx | client_header_buffer_size, large_client_header_buffers | nginx -T, error log |
| Application server | Header size/count | Server config và application logs |

Giới hạn hiệu lực là giới hạn nhỏ nhất trên đường đi, đồng thời còn phụ thuộc cách từng hop tính kích thước và số lượng header. Đừng chỉ tăng Nginx khi thành phần thực sự trả lỗi là WAF hoặc application server.

## 6. Những directive dễ bị nhầm với giới hạn header

| Directive | Giới hạn hoặc chức năng | Có sửa trực tiếp lỗi client request header không? |
|---|---|---|
| client_header_buffer_size | Buffer ban đầu đọc request header | Có |
| large_client_header_buffers | Buffer lớn đọc request line/header | Có |
| client_max_body_size | Kích thước request body | Không; xử lý lỗi 413 |
| client_body_buffer_size | Buffer request body | Không |
| proxy_buffer_size | Phần đầu response từ upstream | Không; xử lý response header upstream |
| proxy_buffers | Buffer response body từ upstream | Không |
| fastcgi_buffer_size | Phần đầu response từ FastCGI | Không |
| client_header_timeout | Thời gian chờ client gửi header | Không tăng kích thước được phép |

### 6.1. client_max_body_size không phải giới hạn cookie

Ví dụ:

~~~nginx
server {
    client_max_body_size 20m;
}
~~~

Directive này cho phép request body lớn hơn, ví dụ upload file hoặc JSON payload. Nó không tăng giới hạn header. Nếu client nhận 400/431 do Cookie hoặc Authorization, tăng client_max_body_size không giải quyết nguyên nhân.

### 6.2. proxy_buffer_size xử lý chiều response

Ví dụ:

~~~nginx
location / {
    proxy_pass http://app_backend;
    proxy_buffer_size 16k;
}
~~~

Directive này điều chỉnh buffer đọc phần đầu response từ upstream. Nếu backend trả nhiều Set-Cookie hoặc response headers dài, Nginx có thể ghi lỗi upstream sent too big header while reading response header from upstream. Đó là vấn đề ở chiều response.

Cần xác định request hay response bị quá lớn trước khi sửa. Tăng buffer response cũng có chi phí bộ nhớ và cần được kiểm thử.

### 6.3. Header có dấu gạch dưới và header không hợp lệ

Nginx mặc định có underscores_in_headers off trong cấu hình thông thường. Header name có dấu gạch dưới có thể bị xem là không hợp lệ/không được nhận theo thiết lập này. ignore_invalid_headers cũng ảnh hưởng cách Nginx xử lý header không hợp lệ.

Ví dụ:

~~~nginx
http {
    underscores_in_headers on;
}
~~~

Chỉ bật nếu ứng dụng thực sự cần header name có dấu gạch dưới và mọi thành phần trong chuỗi đều xử lý nhất quán. Không bật ignore_invalid_headers off hoặc nới kiểm tra header một cách tùy tiện để che lỗi client. Tên header HTTP nên tuân theo cú pháp chuẩn và thường dùng dấu gạch ngang.

Header name sai cú pháp là vấn đề khác với header hợp lệ nhưng quá lớn.

## 7. Xử lý cookie và token tại nguồn

Tăng buffer chỉ nên là một phần của giải pháp nếu request header lớn là nhu cầu hợp lệ. Nếu cookie hoặc token phình do thiết kế ứng dụng, hãy sửa tại nguồn.

### 7.1. Giảm cookie không cần thiết

- Xóa cookie cũ khi đổi phiên bản hoặc đổi tên.
- Chỉ đặt cookie trên domain/path cần thiết.
- Tránh đặt cookie domain quá rộng nếu nhiều ứng dụng không cần dùng chung.
- Không lưu toàn bộ preference hoặc dữ liệu hồ sơ trong cookie.
- Dùng session ID ngắn và lưu state phía server khi phù hợp.
- Đặt thời hạn và quy trình xóa cookie rõ ràng.
- Kiểm tra ứng dụng có tạo cookie trùng tên nhưng khác Path hay Domain không.

Không xóa cookie xác thực tùy tiện ở Nginx. Việc loại bỏ cookie có thể làm sai trạng thái đăng nhập, CSRF protection hoặc session semantics.

### 7.2. Rút gọn token

JWT có thể tăng kích thước do payload chứa nhiều claim. Có thể:

- Chỉ đưa claim cần cho việc xác thực/ủy quyền vào token.
- Tra cứu role hoặc quyền chi tiết ở backend khi cần.
- Dùng mã định danh ngắn cho session hoặc token reference.
- Tránh nhúng dữ liệu lặp lại hoặc JSON lớn.
- Đặt giới hạn và kiểm tra kích thước token tại nơi phát hành.

Không cắt chuỗi token, thay đổi encoding hoặc bỏ qua signature validation ở proxy. Token phải được xử lý theo hợp đồng xác thực của hệ thống.

### 7.3. Giảm header forwarding và tracing

- Không nối thêm cùng một IP nhiều lần vào X-Forwarded-For.
- Chỉ giữ forwarding headers cần thiết cho backend.
- Loại bỏ header nội bộ không còn sử dụng.
- Giới hạn số key và kích thước của tracing baggage.
- Tránh chuyển tiếp cùng metadata qua nhiều header.
- Chuẩn hóa quy tắc tạo và ghi request ID.

Không loại bỏ Forwarded hoặc X-Forwarded-* nếu backend dùng chúng để xác định scheme, host hoặc client address mà chưa đánh giá tác động. Thay đổi phải giữ đúng trust boundary và hành vi ứng dụng.

## 8. Quy trình chẩn đoán từ client tới backend

Khi có báo cáo 400/431, thực hiện theo trình tự:

1. **Ghi nhận request:** hostname, path, method, protocol, thời điểm và status. Không lưu token/cookie thật vào ticket.
2. **Xác định response source:** xem response headers, request ID và log tại CDN/WAF/load balancer.
3. **So sánh đường đi:** nếu được phép, gửi cùng request tới Nginx staging hoặc internal endpoint để bỏ qua từng hop.
4. **Đọc Nginx error log:** tìm thông báo header line quá lớn, URI quá dài hoặc request syntax không hợp lệ.
5. **Kiểm tra access log:** xem status, request length, upstream status/address nếu request được xử lý đủ để ghi log.
6. **Kiểm tra backend:** xác định request có tới ứng dụng không; nếu backend trả 431, tìm header field hoặc tổng header bị từ chối.
7. **Đo header:** xem cookie, Authorization, forwarding và tracing riêng biệt bằng dữ liệu thử nghiệm đã che.
8. **Phân loại giới hạn:** request line, một header field, số lượng/tổng header, body hay response header.
9. **Sửa tại nguồn:** giảm cookie/token/header không cần thiết trước.
10. **Điều chỉnh buffer:** chỉ tăng đúng directive ở đúng hop nếu kích thước lớn là hợp lệ và cần thiết.
11. **Kiểm thử:** HTTP/1.1, HTTP/2, đăng nhập/SSO, API và các client đại diện.
12. **Theo dõi:** 400/431/414/413, error log, memory, active connections và request rate sau thay đổi.

### 8.1. Access log an toàn để hỗ trợ điều tra

Có thể ghi các trường tổng quan:

~~~nginx
log_format request_size_diag
    '$time_iso8601 '
    'request_id=$request_id '
    'host=$host '
    'status=$status '
    'request_length=$request_length '
    'request_time=$request_time '
    'upstream_status=$upstream_status '
    'upstream_addr=$upstream_addr';

access_log /var/log/nginx/request-size-diag.log request_size_diag;
~~~

$request_length bao gồm request line, request headers và request body đã đọc; nó không cho biết chính xác từng header field dài bao nhiêu. Một request bị từ chối trong giai đoạn parse có thể không có đủ dữ liệu để xuất hiện như request bình thường trong access log.

Không thêm http_cookie, http_authorization hoặc toàn bộ header vào log để tìm nguyên nhân. Dùng công cụ kiểm tra ở staging và dữ liệu giả lập để đo kích thước mà không làm lộ bí mật.

## 9. Những lỗi xử lý phổ biến

| Cách xử lý sai | Vì sao không hiệu quả hoặc nguy hiểm | Cách làm phù hợp |
|---|---|---|
| Tăng client_max_body_size để sửa 431 | Directive giới hạn body, không phải header | Kiểm tra large_client_header_buffers và hop trả lỗi |
| Tăng proxy_buffer_size để sửa Cookie request lớn | Directive này đọc response header từ upstream | Kiểm tra request header ở phía client |
| Tăng mọi buffer lên rất lớn | Có thể tăng memory pressure khi nhiều kết nối đồng thời | Đo kích thước cần thiết và tăng từng bước |
| Chỉ sửa Nginx khi CDN trả 431 | Request đã bị chặn trước khi tới Nginx | Xem log và giới hạn tại CDN/WAF |
| Ghi http_cookie và http_authorization vào access log | Có thể làm lộ session và credential | Ghi kích thước/tổng request và dùng dữ liệu giả |
| Bỏ toàn bộ Cookie để request qua được | Có thể phá đăng nhập, CSRF hoặc session | Giảm cookie tại ứng dụng và giữ semantics |
| Cắt JWT ở proxy | Token không còn hợp lệ và có thể gây lỗi xác thực | Rút gọn claim ở hệ thống phát hành token |
| Tắt kiểm tra header không hợp lệ | Chấp nhận input sai có thể gây khác biệt giữa các hop | Sửa client và chuẩn hóa header name |
| Chỉ thử bằng một browser | Cookie và protocol có thể khác giữa client | Kiểm tra các client, SSO và HTTP version đại diện |
| Không theo dõi memory sau khi tăng buffer | Có thể che lỗi trước mắt nhưng tạo áp lực tài nguyên | Theo dõi memory, connection và error rate |

## 10. Bài thực hành: điều tra 400/431 do cookie và Authorization

**Tình huống:** Một API sau đăng nhập SSO thỉnh thoảng trả 400 hoặc 431. Request đi qua CDN, load balancer và Nginx reverse proxy trước khi tới backend. Request chưa đăng nhập hoạt động bình thường; request sau đăng nhập thất bại ở một số endpoint.

**Thực hiện:**

1. Ghi nhận hostname, path, method, HTTP version, thời điểm và status của request lỗi.
2. Dùng browser profile thử nghiệm để kiểm tra tên cookie, domain, path và kích thước; không sao chép giá trị session/token vào báo cáo.
3. So sánh request trước và sau đăng nhập để xác định cookie hoặc Authorization tăng bao nhiêu.
4. Kiểm tra response headers và request ID để xác định CDN, load balancer, Nginx hay backend đã trả lỗi.
5. Đọc error log Nginx để tìm thông báo header line quá lớn hoặc URI quá dài.
6. Gửi cùng request giả lập trực tiếp tới Nginx staging bằng Host/SNI phù hợp để so sánh với đường đi qua CDN.
7. Kiểm tra client_header_buffer_size và large_client_header_buffers trong cấu hình hiệu lực.
8. Kiểm tra backend có trả 431 hay không và xác minh giới hạn header ở application server.
9. Tách cookie, Authorization, forwarding và tracing để xác định nhóm gây phình request.
10. Loại bỏ cookie cũ và claim không cần thiết tại ứng dụng; chuẩn hóa forwarding/tracing headers.
11. Nếu một header hợp lệ vẫn cần kích thước lớn hơn, tăng buffer ở đúng virtual host/hop với mức nhỏ nhất đáp ứng.
12. Chạy nginx -t, thử lại trên staging bằng HTTP/1.1 và HTTP/2, sau đó kiểm tra đăng nhập, API và các route đại diện.
13. Theo dõi 400/431, error log, request length, memory và connection sau triển khai.

Ví dụ cấu hình staging:

~~~nginx
http {
    client_header_buffer_size 2k;
    large_client_header_buffers 4 16k;
    client_header_timeout 15s;

    upstream app_backend {
        server 127.0.0.1:8080;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
~~~

Cấu hình chỉ minh họa một mức buffer tăng vừa phải. Hãy đo header thực tế, kiểm tra giới hạn của mọi hop và đánh giá memory trước khi dùng trên production.

**Tiêu chí hoàn thành:**

- Phân biệt được 400, 431, 414 và 413.
- Giải thích được client_header_buffer_size và large_client_header_buffers.
- Biết request line và từng header field phải vừa trong buffer phù hợp.
- Nhận diện được cookie, JWT, forwarding và tracing làm request header tăng kích thước.
- Xác định được hop tạo response 400/431.
- Phân biệt request header, request body và upstream response header.
- Điều chỉnh buffer theo nhu cầu và đánh giá tác động bộ nhớ.
- Không ghi cookie/token thật vào access log.
- Kiểm thử lại các client và protocol sau khi thay đổi.

## 11. Câu hỏi tự kiểm tra

1. Vì sao một header field quá lớn có thể khiến Nginx trả 400 thay vì 431?
2. Status 431 có thể được tạo bởi những thành phần nào trên đường request?
3. Request line quá dài khác header field quá dài như thế nào?
4. Vì sao large_client_header_buffers có cả số lượng và kích thước buffer?
5. Vì sao không nên tăng client_header_buffer_size quá lớn cho mọi kết nối?
6. Cookie và JWT có thể làm request header tăng kích thước theo thời gian như thế nào?
7. Vì sao nhiều proxy cùng nối X-Forwarded-For hoặc tracing baggage có thể tạo header dài?
8. client_max_body_size khác proxy_buffer_size và large_client_header_buffers ở điểm nào?
9. Làm thế nào xác định CDN, load balancer, Nginx hay backend là nơi trả 431?
10. Vì sao không nên ghi http_cookie và http_authorization vào access log?
11. HTTP/2 header compression có loại bỏ giới hạn kích thước header ở các hop không?
12. Tăng buffer có thể ảnh hưởng memory như thế nào khi có nhiều request đồng thời?
13. Vì sao nên giảm kích thước cookie/token tại nguồn trước khi tăng giới hạn proxy?

Khi xử lý 400 hoặc 431, hãy xác định hop từ chối request và phần dữ liệu vượt giới hạn. Dùng error log, request ID, kiểm tra cookie/token đã che và cấu hình hiệu lực để phân biệt request line, header field, tổng header, body và response header. Giảm dữ liệu không cần thiết trước; chỉ tăng buffer đúng nơi, theo mức đã đo và có kiểm thử memory cùng các client thực tế.
