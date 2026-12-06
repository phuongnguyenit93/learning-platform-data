# Điều kiện khiến Nginx không thể thử lại sau khi đã gửi dữ liệu

## 1. Một request lỗi có phải luôn chuyển sang backend khác được không?

Trong module **NETWORK_PROXY_NGINX**, Nginx làm web server và reverse proxy trước các backend HTTP/HTTPS, có thể dùng virtual host, location, upstream, cân bằng tải, TLS, cache, WebSocket, gRPC, giới hạn lưu lượng, kiểm soát truy cập và logging. Khi một backend lỗi, Nginx có khả năng **thử một upstream server khác** trong một số điều kiện thông qua các chỉ thị như **proxy_next_upstream**. Tuy nhiên, tính năng này có giới hạn quan trọng: **không phải thời điểm nào request cũng có thể được phát lại hoặc chuyển hướng an toàn**.

Hãy xét hai backend A và B, cùng phục vụ API:

~~~text
Client
  |
  v
Nginx reverse proxy
  |
  +----> Backend A (lỗi giữa chừng)
  |
  +----> Backend B (vẫn hoạt động)
~~~

Có ba tình huống rất khác nhau:

1. **Nginx chưa gửi response nào cho client**, request có thể được phát lại và lỗi nằm trong danh sách cho phép retry: Nginx *có thể* thử B.
2. **Nginx đã gửi header hoặc một phần response cho client**: không thể rút lại những byte đã phát để giả vờ như request chưa được xử lý. Việc retry trong cùng response là không thể theo cơ chế thông thường.
3. **Nginx đã bắt đầu truyền request body không được buffer tới A**, hoặc đã gửi một request không idempotent như POST/PATCH: Nginx có thể không thể hoặc không được phép thử B, ngay cả khi chưa gửi response cho client.

Ví dụ một request upload:

~~~http
POST /api/upload HTTP/1.1
Host: upload.example.test
Content-Length: 104857600
Content-Type: application/octet-stream

...100 MiB...
~~~

Nếu backend A đã nhận 40 MiB rồi mất kết nối, Nginx không thể chỉ gửi 60 MiB còn lại sang B để coi như hoàn tất. Nếu Nginx không giữ được body để bắt đầu lại, việc phát lại còn khó hơn. Nếu A đã ghi dữ liệu, việc gửi lại cả request cũng có thể tạo tác dụng phụ trùng lặp.

**Nguyên tắc cốt lõi:** retry không phải là “chuyển mạng” đơn thuần. Nó là **một lần thực thi request mới trên upstream khác**, nên phải xét trạng thái request, response và tính đúng đắn của ứng dụng.

### Sau bài học, bạn có thể

- Giải thích giới hạn retry sau khi Nginx đã gửi dữ liệu tới **client** hoặc **upstream**.
- Phân biệt lỗi kết nối trước khi gửi request với lỗi xảy ra khi đang upload hoặc stream response.
- Đọc đúng **proxy_next_upstream**, **proxy_next_upstream_tries**, **proxy_next_upstream_timeout**.
- Hiểu **proxy_request_buffering**, **proxy_buffering** và phương thức HTTP ảnh hưởng khả năng retry ra sao.
- Thiết kế chính sách cho GET, POST/PATCH, upload lớn, Server-Sent Events (SSE) và WebSocket.
- Sử dụng log upstream để xác định Nginx thực sự đã thử backend nào, lúc nào hết khả năng retry.

## 2. Phân biệt ba chiều dữ liệu và hai mốc không thể quay lại

Một request proxy không chỉ có một luồng dữ liệu. Cần quan sát cả hai chặng:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend A
    participant B as Backend B
    C->>N: Request header và body
    N->>A: Request header và body
    alt Lỗi trước khi có response gửi client, còn khả năng retry
        A--xN: Connection error / status được phép retry
        N->>B: Một request mới (nếu có thể replay)
        B-->>N: Response
        N-->>C: Response
    else Response đã phát tới client
        A-->>N: Response header + một phần body
        N-->>C: Response header + một phần body
        A--xN: Connection đứt giữa body
        Note over N,C: Không thể thay nửa response đã gửi bằng response từ B
    end
~~~

Có hai ranh giới cần nhớ:

- **Ranh giới A — dữ liệu đã gửi tới client:** một khi Nginx đã gửi bất kỳ phần response nào, nó không còn khả năng làm cho client “quên” phần đã nhận. Việc chuyển sang upstream khác cho *cùng response* không khả thi theo cơ chế retry HTTP proxy.
- **Ranh giới B — dữ liệu request đã gửi tới upstream:** tùy phương thức và cách buffering, request có thể không thể phát lại hoặc không an toàn để phát lại. Với **proxy_request_buffering off**, khi đã bắt đầu gửi request body tới upstream, Nginx không thể chuyển request đó sang server khác.

Hai ranh giới **không tương đương nhau**. Nginx có thể chưa gửi một byte response nào cho client nhưng vẫn không retry được, vì body đã stream lên A hoặc vì POST đã được chuyển đến A.

### 2.1. Một bảng quyết định nhanh

| Tình huống | Có thể thử backend khác? | Điều kiện hoặc lý do |
| --- | --- | --- |
| Kết nối tới A thất bại trước khi request được gửi | **Có thể** | Còn backend khác, lỗi được phép, còn ngân sách retry. |
| GET tới A nhận HTTP 503 trước khi response gửi client | **Có thể** | Cấu hình cho phép **http_503**, còn backend khác. |
| GET đã nhận được một phần response và Nginx đã chuyển phần đó cho client | **Không** | Không thể thay response đã bắt đầu gửi. |
| POST đã được gửi đến A, A lỗi trước khi trả lời | **Mặc định không retry POST** | Nhóm non-idempotent bị bảo vệ khi request đã gửi upstream. |
| POST đã gửi đến A, bật **non_idempotent** | **Có thể về mặt cấu hình, nhưng rủi ro** | Cần đủ điều kiện khác và bảo đảm không gây thực thi trùng. |
| Upload với **proxy_request_buffering off**, đã bắt đầu gửi body đến A | **Không** | Request không còn khả năng chuyển sang upstream khác. |
| A trả 404 hợp lệ, cấu hình chỉ retry **error timeout** | **Không** | HTTP 404 không nằm trong điều kiện thử lại. |
| A lỗi nhưng toàn bộ upstream khác đều không khả dụng | **Không** | Không có đích khác để thử. |
| Đã hết **proxy_next_upstream_tries/timeout** | **Không** | Ngân sách thử lại đã hết dù lỗi đúng loại. |

Bảng mô tả khả năng *trong nguyên tắc*, không hứa một request chắc chắn được retry. Quyết định thực tế phụ thuộc thêm trạng thái request nội bộ, phương thức, các chỉ thị Nginx và phiên bản đang chạy.

## 3. proxy_next_upstream: bật điều kiện chứ không xóa bỏ giới hạn

Chỉ thị **proxy_next_upstream** thuộc HTTP proxy module, quyết định **trong những trường hợp nào** Nginx được chuyển request tới server upstream tiếp theo.

~~~nginx
proxy_next_upstream error timeout;
~~~

Đây là giá trị mặc định thông dụng. Nó không đồng nghĩa “retry mọi HTTP 5xx”. Ví dụ dưới đây cho phép thêm một số response status:

~~~nginx
http {
    upstream api_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;

            proxy_pass http://api_pool;
        }
    }
}
~~~

Ý nghĩa:

- **error**: lỗi khi thiết lập kết nối, chuyển request hoặc đọc response header từ upstream theo phạm vi module.
- **timeout**: xảy ra timeout ở những giai đoạn nói trên.
- **http_502/http_503/http_504**: cho phép thử lại khi upstream trả các status tương ứng, miễn còn đáp ứng các ranh giới khác.
- **proxy_next_upstream_tries 2**: giới hạn số lần thử upstream cho request, tính cả lần đầu theo mô hình số lần thử.
- **proxy_next_upstream_timeout 5s**: giới hạn tổng thời gian dùng cho việc thử chuyển request sang upstream tiếp theo.
- **proxy_pass**: gửi HTTP request đến nhóm **api_pool**; thuật toán chọn peer của upstream vẫn hoạt động.

**Cấu hình cho phép retry một loại lỗi không đảm bảo retry thành công.** Nếu Nginx đã gửi response cho client hoặc không còn request body để phát lại, những điều kiện này không thể đảo ngược trạng thái.

### 3.1. Các giá trị và trường hợp cần biết

Một số tham số của **proxy_next_upstream**:

| Tham số | Vai trò | Lưu ý |
| --- | --- | --- |
| **error** | Lỗi trong quá trình kết nối/giao tiếp upstream theo quy tắc module | Một số lỗi sau khi đã bắt đầu response không thể được sửa bằng retry. |
| **timeout** | Timeout ở các giai đoạn có thể thử lại | Timeout chỉ có ý nghĩa khi request vẫn còn khả năng chuyển tiếp. |
| **invalid_header** | Upstream trả response header rỗng hoặc không hợp lệ | Khác lỗi nội dung JSON sai nhưng HTTP header hợp lệ. |
| **http_500**, **http_502**, **http_503**, **http_504** | Cho phép retry các HTTP status đã liệt kê | Không phải mặc định tất cả đều được bật. |
| **http_429** | Cho phép retry response giới hạn lưu lượng nếu được cấu hình | Cẩn thận tránh biến 429 thành cơn bão retry. |
| **http_403**, **http_404** | Có thể cho phép chuyển sang upstream khác vì status tương ứng | Chúng **không** được tính là “unsuccessful attempt” dùng để đánh dấu peer thất bại. |
| **non_idempotent** | Cho phép xét retry với phương thức như POST, LOCK, PATCH đã gửi upstream | Không khiến thao tác có tác dụng phụ trở nên an toàn. |
| **off** | Tắt việc chuyển sang server tiếp theo | Không có retry/failover theo chỉ thị này. |

Không nên mặc định mọi phản hồi HTTP 404, 429 hoặc 500 đều là bằng chứng server bị lỗi. Chúng có thể là phản hồi nghiệp vụ hợp lệ của ứng dụng. Cấu hình retry phải khớp ý nghĩa endpoint.

### 3.2. Giới hạn số lần và tổng thời gian

~~~nginx
location /api/ {
    proxy_next_upstream error timeout http_502 http_503 http_504;

    # Không được thử không giới hạn backend.
    proxy_next_upstream_tries 2;

    # Giới hạn thời gian dành cho các lần thử chuyển upstream.
    proxy_next_upstream_timeout 3s;

    proxy_connect_timeout 1s;
    proxy_read_timeout 10s;

    proxy_pass http://api_pool;
}
~~~

Nếu có ba server trong pool, **tries 2** không có nghĩa request tự thử cả ba. Nginx có thể chỉ thử tối đa hai peer rồi trả lỗi. Nếu hết ngân sách thời gian, việc còn một server khỏe cũng không đảm bảo request sẽ đến đó.

**Giá trị 0** của các chỉ thị giới hạn có ý nghĩa đặc biệt là không áp giới hạn tương ứng, chứ không phải “không cho retry”. Khi vận hành thực tế, nên chọn giới hạn hữu hạn để tránh tăng tải và kéo dài tail latency do nhiều lần thử.

## 4. Ranh giới thứ nhất: đã gửi response tới client

Đây là giới hạn **mang tính giao thức**. Khi Nginx đã gửi HTTP response header hoặc một phần response body cho client, việc đổi sang response của backend B ở giữa dòng có thể tạo nội dung hỏng hoặc thông tin HTTP mâu thuẫn.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 120

{"items":[{"id":1},{"id":2},
~~~

Giả sử client đã nhận những byte trên và backend A mất kết nối. Nếu Nginx tự chuyển sang backend B, B có thể trả một JSON khác, một status khác hoặc một body có độ dài khác. Nginx không thể gửi lại một response header mới hợp lệ cho cùng HTTP response đã bắt đầu, cũng không thể bảo đảm ghép hai body thành nội dung đúng.

**Kết quả thực tế:** client có thể thấy lỗi kết nối, body bị thiếu hoặc response không hoàn chỉnh; Nginx không thể khắc phục bằng cách tiếp tục nội dung từ B.

### 4.1. proxy_buffering có thay đổi giới hạn này không?

~~~nginx
location /api/ {
    proxy_buffering on;
    proxy_pass http://api_pool;
}
~~~

**proxy_buffering on** cho phép Nginx nhận response từ upstream vào buffer, có thể sử dụng tệp tạm khi phù hợp. Điều đó có thể **trì hoãn** một phần dữ liệu được gửi tới client trong một số điều kiện, nhưng **không biến toàn bộ response thành một giao dịch atomic**.

Nginx vẫn có thể bắt đầu chuyển response cho client trước khi đọc hết body. Nếu backend lỗi giữa chừng sau khi response đã được truyền ra ngoài, không thể retry để che lỗi.

Ngược lại:

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_pass http://api_pool;
}
~~~

Với **proxy_buffering off**, dữ liệu response thường được đẩy đến client sớm hơn; khi đã phát những event đầu tiên, việc chuyển backend cho **cùng HTTP response** không còn khả thi. Đó là tình huống thường gặp với Server-Sent Events (SSE).

### 4.2. Tại sao log có thể vẫn ghi HTTP 200?

Nginx có thể đã gửi **HTTP 200** cho client trước khi upstream lỗi. Khi body đứt giữa chừng, **$status** trong access log vẫn có thể là 200, dù response không đầy đủ. Vì thế, giám sát chỉ đếm HTTP 5xx có thể bỏ sót lỗi stream bị cắt.

Cần đối chiếu **$body_bytes_sent**, **$upstream_response_time**, error log và quan sát của client; nếu ứng dụng dùng Content-Length, việc client nhận thiếu byte là dấu hiệu hữu ích. Không nên kết luận “200 nghĩa là đã hoàn thành dữ liệu” cho mọi response streaming.

### 4.3. error_page không thể thu hồi response đã gửi

~~~nginx
server {
    listen 8080;
    error_page 502 503 504 /fallback.html;

    location = /fallback.html {
        internal;
        root /srv/www;
    }

    location /api/ {
        proxy_pass http://api_pool;
    }
}
~~~

Một trang lỗi dự phòng có thể giúp khi Nginx còn khả năng tạo một response mới, nhưng **không thể thay thế phần response đã gửi tới client**. Với response stream đã bắt đầu, fallback 502 không làm client “quay lại” trạng thái ban đầu.

Các chỉ thị **error_page** và **proxy_intercept_errors** liên quan đến tạo/chuyển hướng response lỗi; chúng **không giống** cơ chế chuyển thử upstream bằng **proxy_next_upstream**.

## 5. Ranh giới thứ hai: Nginx đã bắt đầu stream request body lên upstream

Một trường hợp khác xuất hiện ngay cả **trước khi Nginx gửi response về client**: request body đã được chuyển dần lên backend.

### 5.1. proxy_request_buffering on và off

~~~nginx
http {
    upstream uploads_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;

        location /buffered-upload/ {
            proxy_request_buffering on;
            proxy_pass http://uploads_pool;
        }

        location /streamed-upload/ {
            proxy_request_buffering off;
            proxy_http_version 1.1;
            proxy_pass http://uploads_pool;
        }
    }
}
~~~

| Đặc điểm | Buffering **on** | Buffering **off** |
| --- | --- | --- |
| Nginx nhận body từ client | Đọc đủ trước khi bắt đầu gửi body lên upstream trong mô hình thông thường | Có thể gửi body đồng thời trong lúc client còn upload |
| Dữ liệu để phát lại | Nginx thường đã có toàn bộ body trong buffer/RAM/tệp tạm | Có thể chỉ có một phần và không lưu đầy đủ |
| Khi upstream lỗi trước response | Retry **có thể** khả thi nếu phương thức/điều kiện khác cho phép | Nếu đã bắt đầu gửi body, **không thể chuyển request sang upstream tiếp theo** |
| Backend nhận body | Sau bước nhận/buffer body ở proxy | Có thể nhận sớm hơn, chịu ảnh hưởng upload chậm |
| Đánh đổi | Dùng RAM/tệp tạm, tăng trễ bắt đầu upstream | Giữ kết nối upstream lâu hơn, giảm khả năng failover giữa body |

**proxy_request_buffering on** là giá trị mặc định. Với upload lớn, bật buffering có thể tốn I/O tệp tạm, nhưng việc đã có body là một điều kiện thuận lợi cho retry khi an toàn.

### 5.2. Timeline upload streaming thất bại

~~~mermaid
sequenceDiagram
    participant C as Client upload 100 MiB
    participant N as Nginx (request buffering off)
    participant A as Backend A
    participant B as Backend B
    C->>N: Bắt đầu POST /upload
    N->>A: Request header
    C->>N: Body 0–40 MiB
    N->>A: Body 0–40 MiB
    A--xN: Đóng kết nối
    Note over N,B: Không thể gửi phần 40–100 MiB như một request mới tới B
    N-->>C: Lỗi/đứt kết nối tùy thời điểm
~~~

Backend B không có 40 MiB đầu. Một request HTTP hoàn chỉnh không thể được “tiếp tục” giữa hai backend chỉ bằng **proxy_next_upstream**. Nginx cũng không biết backend A đã ghi dữ liệu đến đâu hoặc đã commit thao tác gì.

**Upload resumable** phải được thiết kế ở tầng ứng dụng/giao thức: upload ID, các chunk độc lập có offset, checksum, idempotency và cơ chế xác nhận tiến độ. Đây không phải chức năng tự động của proxy retry.

### 5.3. Chunked HTTP/1.1 và giới hạn quan sát

Khi client gửi **Transfer-Encoding: chunked**, Nginx HTTP proxy có thể vẫn buffer request dù đã đặt **proxy_request_buffering off**, nếu phiên bản giao thức được cấu hình cho upstream không hỗ trợ chuyển tiếp theo cách cần thiết. Vì vậy ví dụ streaming thường ghi rõ:

~~~nginx
location /upload/ {
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://uploads_pool;
}
~~~

Không được suy ra chỉ từ tên chỉ thị rằng mọi request đều được stream từng chunk nguyên vẹn. Nginx có thể tái đóng khung HTTP; backend/framework còn có thể tự buffer body. Hãy kiểm tra thời điểm backend nhận byte đầu tiên và trạng thái request khi thử retry.

## 6. Ranh giới thứ ba: phương thức không idempotent đã gửi tới backend

Ngay cả khi Nginx **đã có toàn bộ request body**, retry POST/PATCH vẫn có nguy cơ thực thi lại tác vụ. Nginx vì thế có quy tắc riêng cho nhóm phương thức không idempotent.

### 6.1. Phân biệt idempotency và an toàn giao thức

Theo ngữ nghĩa HTTP:

- **GET**, **HEAD** dùng để lấy thông tin và thường có tính an toàn về tác dụng phụ theo thiết kế giao thức.
- **PUT**, **DELETE** được định nghĩa có tính *idempotent* về hiệu ứng mong muốn khi lặp lại cùng request; nhưng ứng dụng vẫn có thể có side effect như ghi log, notification hoặc implement sai.
- **POST**, **PATCH** và **LOCK** thuộc nhóm Nginx thường bảo vệ khỏi retry sau khi request đã gửi đến upstream vì không idempotent theo mặc định.

**Idempotent** nghĩa là thực hiện cùng thao tác một hoặc nhiều lần sẽ có cùng hiệu ứng trạng thái mong muốn trên tài nguyên, không có nghĩa mỗi lần trả cùng status, latency hay dữ liệu.

Một POST tạo đơn hàng:

~~~http
POST /api/orders HTTP/1.1
Host: shop.example.test
Content-Type: application/json

{"sku":"ABC-42","quantity":1}
~~~

Nếu backend A **đã tạo đơn hàng** nhưng bị mất kết nối trước khi trả response, Nginx không biết đơn đã được tạo. Tự retry sang B có thể tạo đơn thứ hai nếu hệ thống không chống trùng.

### 6.2. Hành vi mặc định với POST/PATCH

~~~nginx
location /api/orders {
    proxy_request_buffering on;
    proxy_next_upstream error timeout http_503;
    proxy_next_upstream_tries 2;
    proxy_pass http://api_pool;
}
~~~

Dù request body đã buffer và B vẫn khỏe, **POST đã gửi tới upstream A** thông thường **không được Nginx chuyển sang B** khi không bật tùy chọn đặc biệt. Đây là rào cản bảo vệ khỏi retry các phương thức không idempotent khi có thể đã gây tác dụng phụ.

Mốc này cần đọc chính xác: **request đã gửi tới upstream**, không phải “backend đã trả response” hay “Nginx đã gửi response về client”. Chỉ riêng việc chưa trả response **không chứng minh** request an toàn để gửi lại.

### 6.3. non_idempotent: ngoại lệ có chủ đích, không phải nút bảo đảm an toàn

Nginx có tùy chọn:

~~~nginx
location /api/orders {
    proxy_request_buffering on;

    # Chỉ là ví dụ về tùy chọn; KHÔNG sao chép vào production
    # nếu chưa có cơ chế chống tác dụng phụ trùng ở backend.
    proxy_next_upstream error timeout http_503 non_idempotent;
    proxy_next_upstream_tries 2;

    proxy_pass http://api_pool;
}
~~~

**non_idempotent** cho phép Nginx **xem xét thử lại** các phương thức thuộc nhóm này ngay cả khi request đã được gửi upstream. Nó **không** làm POST trở nên idempotent, không đồng bộ transaction và không biết backend đầu đã commit hay chưa.

Trước khi bật, cần có một hoặc nhiều đảm bảo ở tầng ứng dụng:

1. **Idempotency key** duy nhất cho thao tác, được backend kiểm tra và lưu trạng thái xử lý.
2. **Unique constraint hoặc transaction** để ngăn tạo bản ghi trùng.
3. **API idempotent theo thiết kế** cho thao tác cụ thể, có kiểm soát concurrency.
4. **Cơ chế truy vấn trạng thái thao tác** khi client/edge không chắc lần gọi đầu đã thành công.
5. Giới hạn số lần thử và xử lý backoff ở những lớp thực hiện retry.

**Quan trọng:** non_idempotent chỉ bỏ một rào cản. Nó **không thể** vượt qua việc đã gửi response cho client hoặc request body không còn khả năng phát lại do streaming.

## 7. Những tình huống tưởng có thể retry nhưng thực tế không

### 7.1. Upstream trả HTTP 500 nhưng chưa cấu hình http_500

~~~nginx
proxy_next_upstream error timeout;
~~~

Nếu backend trả HTTP 500 hợp lệ, Nginx **không mặc nhiên thử backend khác** chỉ vì có nhiều server. Muốn 500 là điều kiện chuyển thử cần chỉ định **http_500**, đồng thời xem việc lỗi 500 có phải lỗi hạ tầng hay lỗi nghiệp vụ chung của tất cả backend.

Nếu lỗi do dữ liệu request không hợp lệ và mọi backend cùng có logic đó, retry chỉ tạo thêm tải.

### 7.2. Upstream đã trả một phần body

Backend A trả HTTP 200 và truyền được nửa tệp rồi đóng kết nối. Nginx đã phát phần đầu cho client. Dù có:

~~~nginx
proxy_next_upstream error timeout http_502 http_503 http_504;
~~~

Nginx không thể thay phần cuối bằng một body khác từ backend B để bảo đảm tính nhất quán của response.

### 7.3. Đã gửi body tới A khi không buffer request

Backend A đã nhận một phần upload. Nginx không còn một request hoàn chỉnh có thể chuyển như một lần thử mới. **Thử lại chỉ phần body còn lại** là hành vi ứng dụng phải thiết kế, không phải proxy retry.

### 7.4. POST đã gửi upstream và thiếu non_idempotent

Nginx có thể ngừng retry dù còn backend B, để tránh xử lý lặp POST. Việc A có thực sự commit hay chưa **không được Nginx tự xác minh**.

### 7.5. Hết số lần thử hoặc thời hạn retry

Dù request là GET và chưa gửi response cho client, Nginx vẫn có thể ngừng thử khi chạm **proxy_next_upstream_tries** hoặc **proxy_next_upstream_timeout**.

### 7.6. Không còn peer khả dụng

Nếu upstream chỉ có một server, hoặc mọi server khác đều bị loại tạm thời/down/không thể chọn, không có đích khác để chuyển tiếp. **zone**, **max_fails** hay **fail_timeout** có thể ảnh hưởng trạng thái peer, nhưng không thể tạo ra một server khỏe khi không có.

### 7.7. Proxy response đã được cache hay đã xử lý nội bộ

Nếu request được phục vụ từ proxy cache, Nginx có thể không gọi upstream trong lần đó. Các cơ chế **proxy_cache_use_stale**, **error_page** hoặc fallback nội bộ là các chiến lược khả dụng khác, có điều kiện riêng; chúng không có nghĩa Nginx “retry một response đã gửi”.

## 8. Lỗi nào được tính là backend thất bại và vì sao điều đó khác retry?

Nginx theo dõi **unsuccessful attempts** để xử lý các thông số **max_fails** và **fail_timeout** của server trong upstream. Không phải mỗi lần response trông giống lỗi đều được tính như nhau.

Ví dụ:

~~~nginx
http {
    upstream api_pool {
        server 127.0.0.1:3001 max_fails=2 fail_timeout=10s;
        server 127.0.0.1:3002 max_fails=2 fail_timeout=10s;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_next_upstream error timeout http_502 http_503;
            proxy_pass http://api_pool;
        }
    }
}
~~~

Quy tắc khái niệm:

| Sự kiện | Có thể dùng làm điều kiện retry? | Có thể tính là lần thất bại của peer? |
| --- | --- | --- |
| Lỗi kết nối (**error**) | Có, nếu chưa vượt ranh giới | Thường được tính. |
| Timeout giao tiếp thuộc phạm vi upstream | Có, nếu còn khả năng retry | Thường được tính. |
| Invalid response header | Khi bật **invalid_header** | Được tính theo quy tắc module ngay cả khi không được bật là điều kiện chuyển tiếp. |
| HTTP 500/502/503/504/429 | Khi liệt kê status tương ứng | Được tính khi status đó được cấu hình làm điều kiện theo quy tắc module. |
| HTTP 403/404 | Có thể nếu liệt kê | Không được tính là “unsuccessful attempt” cho việc đánh dấu peer thất bại. |
| JSON chứa **"error": true** nhưng HTTP 200 | Không, nếu chỉ dùng các điều kiện proxy_next_upstream thông thường | Không tự được nhận biết là lỗi peer. |

**max_fails/fail_timeout** điều khiển việc một server có thể bị tạm coi là không khả dụng dựa trên lần thử thất bại. **proxy_next_upstream** điều khiển trường hợp thử server tiếp theo cho một request. Hai cơ chế liên quan nhưng không đồng nhất.

Với một upstream chỉ có **một server**, Nginx có xử lý đặc biệt đối với việc đánh dấu server không khả dụng. Không nên thử một backend duy nhất rồi suy ra chính xác hành vi của cụm nhiều backend.

## 9. Kết hợp request buffering và response buffering: bảng bốn trường hợp

Nginx có hai chỉ thị dễ bị nhầm:

- **proxy_request_buffering**: buffer body từ **client tới upstream**.
- **proxy_buffering**: buffer response từ **upstream về client**.

Chúng độc lập và có thể khai báo theo location:

| Request buffering | Response buffering | Ý nghĩa cho retry và streaming |
| --- | --- | --- |
| **on** | **on** | Nginx thường có toàn request body trước khi gửi; response được buffer theo cơ chế proxy, nhưng không hứa giữ nguyên đến khi hoàn chỉnh. |
| **on** | **off** | Request có thể có bản để phát lại, nhưng response được truyền về client sớm; sau khi đã phát response, không thể retry. |
| **off** | **on** | Request body có thể truyền sớm; sau khi đã gửi body tới upstream, không chuyển server khác được, dù response có thể được buffer. |
| **off** | **off** | Cả upload và download đều có thể stream; thích hợp cho một số dịch vụ nhưng giới hạn recovery tại proxy rõ rệt hơn. |

Ví dụ tình huống ingest và trả tiến độ:

~~~nginx
location /api/ingest/ {
    proxy_request_buffering off;
    proxy_buffering off;
    proxy_http_version 1.1;

    proxy_connect_timeout 3s;
    proxy_send_timeout 60s;
    proxy_read_timeout 120s;

    proxy_pass http://ingest_pool;
}
~~~

Cấu hình trên **không phải khuyến nghị mặc định cho mọi API**. Nó đòi backend xử lý stream, giới hạn kích thước, kiểm soát số kết nối, xử lý client ngắt và cơ chế khôi phục từ ứng dụng.

**Chỉ thị buffering không quyết định liệu phương thức POST có an toàn để retry hay không.** Đây là vấn đề khác, liên quan idempotency và trạng thái nghiệp vụ.

## 10. SSE, WebSocket và gRPC: không thể “thay ngầm backend” giữa luồng

### 10.1. SSE: response đã gửi thì client cần tự kết nối lại

Server-Sent Events (SSE) thường dùng response dạng luồng:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream

id: 101
data: {"progress":30}

id: 102
data: {"progress":40}

~~~

Khi Nginx đã chuyển các event trên cho client, nó không thể tự kết nối sang backend B rồi ghép event tiếp theo như thể cùng một stream nhất quán. Backend B có thể không biết event cuối, thiếu dữ liệu hoặc phát event trùng.

Thay vào đó, ứng dụng SSE thường cần:

- **Event ID** và hỗ trợ **Last-Event-ID** khi client reconnect.
- Nguồn sự kiện có thể phục hồi hoặc phát lại hợp lệ.
- Giới hạn/timeout và khả năng dọn kết nối cũ.
- Theo dõi số reconnect và thời gian gián đoạn, không chỉ HTTP status.

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_read_timeout 1h;
    proxy_pass http://events_pool;
}
~~~

Đây chỉ minh họa response streaming. Việc chọn timeout phải dựa vào heartbeat và nhu cầu vận hành; không đặt **1h** nếu không kiểm soát được số kết nối và tài nguyên.

### 10.2. WebSocket: sau 101 Switching Protocols là tunnel

Request WebSocket bắt đầu bằng HTTP Upgrade, backend trả **101 Switching Protocols** nếu handshake thành công. Sau đó, kết nối chuyển sang luồng dữ liệu hai chiều, không còn là một HTTP response thông thường có thể phát lại trên backend khác.

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        "" close;
    }

    upstream ws_pool {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
    }

    server {
        listen 8080;

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_read_timeout 3600s;
            proxy_pass http://ws_pool;
        }
    }
}
~~~

Khi WebSocket đã được nâng cấp, **proxy_next_upstream không thể di chuyển một WebSocket đang hoạt động sang backend khác mà vẫn giữ nguyên phiên ở phía client**. Cơ chế khôi phục nên đặt ở client và ứng dụng: reconnect, xác thực lại, resume token hoặc event sequence.

### 10.3. gRPC và HTTP/2

gRPC sử dụng các HTTP/2 stream và có thể streaming request/response. Nginx dùng **grpc_pass** và những chỉ thị tương ứng của gRPC module, không phải **proxy_pass** HTTP thông thường cho mọi trường hợp. Các quy tắc retry của module gRPC và protocol client có những chi tiết riêng.

Điểm chung về nguyên lý: khi đã có dữ liệu stream được chuyển cho client hoặc request streaming có tác dụng phụ, proxy không thể tự đảm bảo một phiên RPC mới trên backend B sẽ nối tiếp chính xác phiên cũ. Cần xem **deadline**, cancellation, trạng thái ứng dụng và cơ chế retry/resume của gRPC client/service.

**Không sao chép proxy_next_upstream vào một location grpc_pass rồi giả định cú pháp và hành vi giống hệt.** Xem chỉ thị của module cụ thể và thử nghiệm từng kiểu unary/streaming.

## 11. 502/503/504 không phải tất cả đều có nghĩa cần retry

Khi Nginx đứng trước backend, các mã lỗi có thể xuất phát từ nhiều lớp:

| Hiện tượng | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **502 Bad Gateway** | Không kết nối được backend, header upstream không hợp lệ hoặc response upstream lỗi | Kiểm tra error log, kết nối TCP/DNS/Unix socket và tình trạng backend. |
| **503 Service Unavailable** | Backend từ chối do quá tải, maintenance; hoặc Nginx trả 503 vì chính sách | Phân biệt upstream trả 503 hay Nginx tự trả. |
| **504 Gateway Timeout** | Nginx hết thời gian chờ khi giao tiếp backend | Phân biệt connect/send/read timeout; không tự tăng tất cả timeout. |
| **429 Too Many Requests** | Ứng dụng hoặc proxy đang giới hạn lưu lượng | Retry mù quáng có thể làm quá tải nghiêm trọng hơn. |
| **500 Internal Server Error** | Lỗi nghiệp vụ hoặc ứng dụng | Retry backend khác có thể chỉ lặp lại lỗi hoặc tạo tác dụng phụ. |
| **200 OK nhưng stream đứt giữa chừng** | Backend mất kết nối sau khi response đã bắt đầu | Client có thể nhận response thiếu; cần cơ chế reconnect/resume. |

Cần chú ý tới **thời điểm lỗi**. HTTP 502 trả về trước khi gửi response client có thể xử lý bằng retry hoặc fallback hợp lệ; lỗi socket sau khi một phần HTTP 200 đã đến client không thể được biến thành 502 mới theo cách thông thường.

**Retry storm:** nếu mỗi proxy, client và backend đều tự thử lại nhiều lần, một lỗi nhỏ có thể được khuếch đại thành hàng loạt request. Cần giới hạn tries, timeout tổng, thêm backoff/jitter ở lớp có quyền làm việc đó và ưu tiên idempotency.

## 12. Timeout: nơi lỗi xuất hiện quyết định cơ hội retry

Ba timeout ở chặng Nginx → upstream:

~~~nginx
location /api/ {
    proxy_connect_timeout 3s;
    proxy_send_timeout 30s;
    proxy_read_timeout 30s;

    proxy_next_upstream error timeout http_502 http_503;
    proxy_next_upstream_tries 2;

    proxy_pass http://api_pool;
}
~~~

| Timeout | Phạm vi chính | Ảnh hưởng đến khả năng retry |
| --- | --- | --- |
| **proxy_connect_timeout** | Thiết lập kết nối tới upstream | Nếu chưa gửi request, có thể thử backend khác khi đủ điều kiện. |
| **proxy_send_timeout** | Khoảng chờ giữa các lần ghi request tới upstream | Nếu đã stream body với buffering off, có thể không phát lại được; với POST đã gửi, còn rào cản non-idempotent. |
| **proxy_read_timeout** | Khoảng chờ giữa các lần đọc response từ upstream | Nếu response đã gửi client, không thể retry; nếu chưa gửi, còn xét giai đoạn lỗi/điều kiện. |

Những giá trị timeout này thường **không phải giới hạn tổng thời gian cho toàn bộ request**. Một stream có dữ liệu tới định kỳ có thể tồn tại lâu hơn giá trị proxy_read_timeout, nếu khoảng ngừng nhận dữ liệu không vượt ngưỡng.

Nếu muốn giới hạn thời gian tổng cho các lần thử backend khác, dùng **proxy_next_upstream_timeout** cùng với chính sách timeout bên ngoài và deadline ứng dụng tương ứng. **Nâng timeout có thể che triệu chứng chứ không giải quyết backend treo**.

## 13. Lab: một backend trả 503, backend còn lại trả 200

Bài lab giúp quan sát **retry trước khi gửi response cho client** và so sánh GET/POST. Không cần dừng tiến trình thật: hai backend HTTP được mô phỏng bằng các server Nginx trên loopback trong cùng instance.

Giả định các cổng **8080**, **9001**, **9002** đang rảnh và Nginx có quyền ghi log tại đường dẫn cấu hình. **Không dùng nguyên cấu hình lab cho production**.

### 13.1. Cấu hình hoàn chỉnh

~~~nginx
worker_processes 2;

events {
    worker_connections 1024;
}

http {
    log_format retry_trace
        'request="$request" method=$request_method '
        'status=$status '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect="$upstream_connect_time" '
        'upstream_header="$upstream_header_time" '
        'upstream_response="$upstream_response_time" '
        'request_time=$request_time';

    upstream demo_pool {
        # max_fails=0 chỉ để giữ peer trong lab khi chủ động trả 503;
        # không phải khuyến nghị cấu hình health cho production.
        server 127.0.0.1:9001 max_fails=0;
        server 127.0.0.1:9002 max_fails=0;
    }

    server {
        listen 127.0.0.1:8080;
        server_name retry.lab.test;

        access_log /var/log/nginx/retry-trace.log retry_trace;

        location /api/ {
            proxy_request_buffering on;

            proxy_next_upstream error timeout http_503;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 3s;

            proxy_set_header Host $host;
            proxy_pass http://demo_pool;
        }

        location = /health {
            default_type text/plain;
            return 200 "nginx-ok\n";
        }
    }

    # Backend A: cố tình trả 503 trước response body thành công.
    server {
        listen 127.0.0.1:9001;
        server_name backend-a.lab.test;

        location /api/ {
            default_type text/plain;
            return 503 "backend=A unavailable\n";
        }
    }

    # Backend B: trả 200 nếu Nginx chọn hoặc thử lại thành công.
    server {
        listen 127.0.0.1:9002;
        server_name backend-b.lab.test;

        location /api/ {
            default_type text/plain;
            return 200 "backend=B ok\n";
        }
    }
}
~~~

Trong cấu hình này:

- Khi một **GET** đi tới A và nhận **503**, Nginx có thể thử B vì đã bật **http_503**, còn một lần thử và chưa gửi response về client.
- Nếu **GET** được chọn vào B ngay từ đầu, nó trả 200 mà không có lần retry nào.
- Với **POST** đã gửi upstream A, Nginx thông thường không thử B vì chưa bật **non_idempotent**, dù request có buffering on. Nếu POST chọn B đầu tiên thì vẫn có thể trả 200.
- **max_fails=0** trong lab tắt việc đếm lần thất bại để chủ đích giữ A hiện diện cho nhiều lần quan sát. Production nên có chính sách phát hiện/loại peer hỏng hợp lý.

Nhìn vào response 200 **không đủ chứng minh** đã có retry: có thể Nginx đã chọn B ngay từ đầu. Phải đối chiếu **$upstream_addr** và **$upstream_status**.

### 13.2. Kiểm tra và gửi request

~~~bash
# Kiểm tra trước khi nạp cấu hình.
sudo nginx -t

# Hiển thị cấu hình sau include; chỉ chia sẻ sau khi rà soát bí mật.
sudo nginx -T

# Chỉ reload trong môi trường đã được phép thay đổi.
sudo nginx -s reload

# GET: thực hiện nhiều lần vì peer đầu tiên được chọn có thể thay đổi.
for i in 1 2 3 4 5 6; do
  curl -i -H 'Host: retry.lab.test' \
    http://127.0.0.1:8080/api/items
done

# POST: quan sát khác biệt của non-idempotent request.
for i in 1 2 3 4; do
  curl -i -X POST \
    -H 'Host: retry.lab.test' \
    -H 'Content-Type: application/json' \
    --data '{"sku":"ABC","quantity":1}' \
    http://127.0.0.1:8080/api/orders
done

sudo tail -f /var/log/nginx/retry-trace.log
~~~

Bài lab chỉ dùng body JSON nhỏ; **không chứng minh** được giới hạn của request streaming. Phần thử stream cần backend riêng có khả năng đọc body từng phần và đóng kết nối có kiểm soát.

### 13.3. Đọc log để biết đã retry hay chưa

Những dòng minh họa:

~~~text
request="GET /api/items HTTP/1.1" method=GET status=200
upstream_addr="127.0.0.1:9001, 127.0.0.1:9002"
upstream_status="503, 200"

request="GET /api/items HTTP/1.1" method=GET status=200
upstream_addr="127.0.0.1:9002"
upstream_status="200"

request="POST /api/orders HTTP/1.1" method=POST status=503
upstream_addr="127.0.0.1:9001"
upstream_status="503"
~~~

Các dòng trên **minh họa kết quả có thể xảy ra**, không phải kết quả đã chạy thực tế. Khi thấy hai địa chỉ/thứ tự status, có bằng chứng Nginx đã thử qua hai backend. Khi chỉ có một, có thể do backend đầu tiên thành công, không đủ điều kiện retry, hết số lần thử hoặc không còn peer khác.

### 13.4. Thử tắt retry

Trong lab riêng, thay:

~~~nginx
proxy_next_upstream error timeout http_503;
~~~

bằng:

~~~nginx
proxy_next_upstream off;
~~~

Sau kiểm tra cú pháp và reload, các request chọn backend A sẽ nhận 503 mà không được chuyển sang B. So sánh hai lượt thử để phân biệt tính năng retry với thuật toán round robin.

### 13.5. Thử status không nằm trong danh sách

Nếu đổi backend A từ HTTP 503 sang HTTP 500 nhưng giữ **proxy_next_upstream error timeout http_503**, Nginx thông thường sẽ không chuyển sang B chỉ vì 500, vì **http_500** chưa được bật.

Đây là cách đơn giản để hiểu “đúng loại lỗi” là điều kiện cần cho retry. Trước khi thử trên hệ thống thật, hãy xem tác động tới users và alerting.

## 14. Chẩn đoán trường hợp Nginx không thể thử lại

| Triệu chứng | Giả thuyết chính | Cách kiểm tra |
| --- | --- | --- |
| HTTP 503 từ backend dù pool còn server khác | Chưa bật **http_503** hoặc không còn khả năng thử lại | Xem **proxy_next_upstream**, log upstream, trạng thái peer. |
| POST không failover nhưng GET failover | POST đã gửi upstream, không có **non_idempotent** | Kiểm tra method và thời điểm gửi request; không bật tùy chọn mù quáng. |
| Upload stream lỗi giữa chừng | **proxy_request_buffering off** và body đã gửi lên backend | Kiểm tra request body streaming, log backend, cơ chế resume. |
| Client nhận response thiếu nhưng log status 200 | Header/body đã truyền tới client trước khi upstream đứt | Xem **$body_bytes_sent**, error log và Content-Length/event ID. |
| SSE đứt sau vài event | Stream đã mở; proxy không thể đổi backend giữ nguyên stream | Thiết kế reconnect/Last-Event-ID ở client và backend. |
| WebSocket bị đóng khi upstream mất | Kết nối tunnel đã thiết lập, không có live migration | Theo dõi reconnect, session resume, health và capacity. |
| Đã bật http_502 nhưng vẫn trả 502 | Hết tries/time, không còn peer, lỗi ở giai đoạn không thể retry hoặc status do Nginx tạo sau nhiều attempt | Đọc **$upstream_addr**, **$upstream_status**, error log. |
| Một request GET thử nhiều node, POST chỉ một node | Phương thức không idempotent có rào cản | Đối chiếu trạng thái request và buffering. |
| Retry quá nhiều khiến API quá tải | Tries không giới hạn hoặc nhiều tầng cùng retry | Giới hạn budget, deadline, backoff và circuit-breaking khi phù hợp. |
| 404 bị retry nhưng backend vẫn không bị đánh dấu unhealthy | **http_404** có thể được dùng cho retry nhưng không tính unsuccessful attempt | Phân biệt status-routing với đánh dấu peer lỗi. |
| Request chưa gửi response nhưng không retry | Điều kiện cần chưa đủ: body không replay, phương thức bị chặn hoặc budget hết | Kiểm tra đầy đủ các ranh giới và điều kiện. |
| Backend A đã ghi dữ liệu rồi request lặp sang B | Đã cho retry non-idempotent hoặc retry ở client/khác tầng | Kiểm tra idempotency key, transaction, audit trail. |

### Quy trình đọc log theo thứ tự

1. **Client gửi method nào?** GET/HEAD hay POST/PATCH/PUT/DELETE có tác dụng phụ?
2. **Nginx nhận request ở location nào?** Chỉ thị nào được áp dụng sau inheritance/rewrite?
3. **Request body đã gửi upstream chưa?** Có **proxy_request_buffering off** không? Có body stream không?
4. **Response đã gửi về client chưa?** Với stream, xem byte đã gửi và trạng thái kết nối.
5. **Lỗi thuộc loại nào?** Connection error, timeout, invalid header, HTTP status nào?
6. **proxy_next_upstream** có bao gồm điều kiện đó không? Có **non_idempotent** không?
7. **tries/timeout** và **server còn khả dụng** ra sao?
8. **Nginx đã thử những peer nào?** Xem **$upstream_addr**, **$upstream_status**, **$upstream_connect_time**, **$upstream_response_time**.
9. **Backend đã thực thi tác dụng phụ chưa?** Cần log và cơ chế đối soát của ứng dụng; Nginx không biết chắc.
10. **Khôi phục nên ở lớp nào?** Proxy retry, client retry có backoff, resumable upload hay ứng dụng truy vấn trạng thái?

## 15. Thiết kế retry theo tính đúng đắn thay vì chỉ tăng khả dụng

### 15.1. API GET đọc dữ liệu

Đối với GET thực sự không gây tác dụng phụ, có thể dùng retry giới hạn:

~~~nginx
location /api/catalog/ {
    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 3s;

    proxy_connect_timeout 1s;
    proxy_read_timeout 5s;

    proxy_pass http://catalog_pool;
}
~~~

Đây là điểm bắt đầu hợp lý cho nhiều GET API, **không đảm bảo phù hợp mọi dịch vụ**. Phải đo latency p95/p99, tỷ lệ retry, tình trạng backend và ngân sách deadline. Một request có thể thành công ở lần thử sau nhưng mất nhiều thời gian hơn.

### 15.2. API POST tạo dữ liệu

Đối với POST tạo đơn, chuyển tiền, gửi email hoặc gọi dịch vụ bên ngoài, mặc định nên tránh retry không kiểm soát sau khi request đã gửi. Nếu vẫn cần retry ở proxy hoặc client:

- Yêu cầu client gửi **Idempotency-Key** do ứng dụng định nghĩa và kiểm tra.
- Backend phải lưu kết quả xử lý theo key trong khoảng phù hợp, kể cả khi response bị mất.
- Dùng transaction/unique constraint để chống race condition khi hai request trùng đến hai node.
- Có endpoint truy vấn trạng thái hoặc đối soát giao dịch khi không biết lần đầu đã commit chưa.
- Giữ số lần retry hữu hạn, quan sát tác dụng phụ và phân biệt lỗi tạm thời với lỗi vĩnh viễn.

**Không được suy luận rằng có key trong header là đủ:** backend phải thực thi đúng hợp đồng, kiểm tra payload/subject, phạm vi key và concurrency.

### 15.3. Upload lớn và luồng liên tục

Với upload có khả năng bị ngắt:

- Dùng upload session/chunk index/offset và checksum nếu cần resume.
- Có giới hạn dung lượng, thời gian, quota và dọn dẹp phần upload chưa hoàn tất.
- Cho backend trả trạng thái đã nhận bao nhiêu byte hoặc chunk nào đã commit.
- Thử mất kết nối sau 10%, 50%, 90% để kiểm tra tính đúng đắn của retry/resume.
- Không dựa vào **proxy_next_upstream** để “sang node B và tiếp tục nửa file còn lại”.

Với SSE/WebSocket/gRPC streaming, phải thiết kế reconnect, sequence number, cursor hoặc resume token tùy giao thức và nghiệp vụ.

### 15.4. Cảnh báo retry storm

Nếu mỗi client thử lại ba lần, gateway thử lại hai lần và service A gọi service B với thêm ba lần, một request người dùng có thể gây nhiều lần gọi backend ngoài dự kiến. Tất cả lớp retry đều làm tăng tải đúng lúc hệ thống đang gặp lỗi.

Chọn **một lớp chịu trách nhiệm retry chính** nếu có thể, truyền deadline xuyên suốt, dùng backoff và jitter ở lớp thích hợp, thiết lập giới hạn concurrency và circuit breaker trong những hệ thống cần. Proxy retry không thay thế capacity planning, health check và xử lý quá tải.

## 16. Bài tập thực hành

### Bài 1. Phân biệt hai ranh giới

Cho bốn tình huống:

1. GET chưa gửi request đến backend A, TCP connect timeout.
2. GET đã nhận header và 200 KiB body từ A, Nginx đã gửi cho client 100 KiB rồi A ngắt.
3. POST với **proxy_request_buffering on** đã gửi request đến A nhưng chưa có response; A ngắt.
4. POST với **proxy_request_buffering off** đã chuyển 40% body lên A, A ngắt.

Hãy cho biết tình huống nào **có thể xét retry** và điều kiện nào còn thiếu. Phân biệt mốc **đã gửi dữ liệu cho client** với **đã gửi request cho upstream**.

### Bài 2. Viết cấu hình retry cho API GET

Một API đọc có hai backend, yêu cầu tối đa hai lần thử, chỉ retry với lỗi kết nối, timeout và HTTP 502/503/504. Hãy viết cấu hình **upstream**, **location**, **proxy_next_upstream**, **proxy_next_upstream_tries**, **proxy_next_upstream_timeout**.

Giải thích vì sao request có thể vẫn thất bại khi cả hai backend đều trả 503 hoặc khi response đã truyền một phần.

### Bài 3. Phân tích log

Log ghi:

~~~text
method=GET status=200
upstream_addr="10.20.1.11:8080, 10.20.1.12:8080"
upstream_status="503, 200"
~~~

Hãy giải thích thứ tự xử lý và xác định bằng chứng nào cho thấy có retry. Sau đó so sánh với:

~~~text
method=POST status=503
upstream_addr="10.20.1.11:8080"
upstream_status="503"
~~~

Tại sao không thể kết luận chắc chắn POST bị chặn retry chỉ dựa trên một dòng log mà không biết cấu hình và trạng thái peer?

### Bài 4. Idempotency và thanh toán

Một backend xử lý POST **/payments** đã ghi giao dịch thành công nhưng chết trước khi trả response. Nginx có backend B sẵn sàng. Hãy phân tích nguy cơ nếu bật **non_idempotent**, đề xuất idempotency key, transaction/unique constraint và endpoint đối soát để tránh trừ tiền hai lần.

### Bài 5. Streaming và khả năng khôi phục

Client gửi file 2 GiB qua **proxy_request_buffering off**, Nginx đã chuyển 1,2 GiB tới backend A thì A ngắt. Hãy giải thích:

- Vì sao proxy không thể tự chuyển 0,8 GiB còn lại sang B.
- Một giao thức upload nhiều phần cần lưu offset/checksum nào.
- Vì sao backend B cần truy cập trạng thái hoặc storage chung nếu muốn resume.
- Tại sao retry toàn bộ POST không mặc nhiên an toàn.

### Bài 6. SSE và 200 bị cắt

Một SSE endpoint đã gửi ba event cho trình duyệt rồi đứt kết nối. Access log Nginx ghi HTTP 200. Thiết kế cơ chế **Last-Event-ID** và xử lý reconnect để client không mất event hoặc xử lý event trùng. Giải thích vì sao **proxy_next_upstream http_502** không thể ghép nối stream đã phát.

### Câu hỏi tự kiểm tra

1. **proxy_next_upstream** mặc định thường cho phép những loại lỗi nào?
2. Vì sao HTTP 500 không luôn tự kích hoạt retry?
3. Điều kiện “chưa gửi response cho client” là **cần** hay **đủ** để retry?
4. **proxy_buffering on** có giữ nguyên toàn bộ response tới khi hoàn chỉnh không?
5. Tại sao Nginx không thể thay nửa response JSON bằng body từ backend khác?
6. **proxy_request_buffering off** ảnh hưởng gì đến khả năng replay request body?
7. Vì sao POST có thể không được retry dù đã buffer đủ body?
8. Tham số **non_idempotent** thay đổi rào cản nào và không thay đổi rào cản nào?
9. **proxy_next_upstream_tries 2** ảnh hưởng số lần thử ra sao?
10. Status **404** có thể cấu hình retry không, và có tính làm peer thất bại không?
11. Vì sao access log vẫn có thể ghi status 200 với response body bị cắt?
12. SSE/WebSocket đang hoạt động có thể được Nginx “di chuyển nóng” sang backend khác không?
13. Trường hợp nào cần resumable upload ở ứng dụng thay vì proxy retry?
14. Vì sao nhiều lớp cùng tự retry có thể làm quá tải hệ thống?

## 17. Kiến thức cần ghi nhớ

- **proxy_next_upstream** chỉ cho phép retry trong **những điều kiện lỗi được cấu hình**, không hứa một request sẽ luôn chuyển sang backend khác.
- **Khi response đã bắt đầu được gửi cho client, Nginx không thể thay hoặc nối tiếp response đó bằng response từ backend khác** theo cơ chế HTTP proxy retry.
- **Khi proxy_request_buffering off và Nginx đã bắt đầu gửi request body lên upstream**, nó không thể chuyển request đó sang server upstream tiếp theo; không có bản body hoàn chỉnh để phát lại theo cách thông thường.
- **POST, LOCK, PATCH** đã gửi đến upstream thường không được retry mặc định; **non_idempotent** có thể mở rào cản này nhưng không chống thực thi trùng.
- **proxy_request_buffering** là chiều request; **proxy_buffering** là chiều response. Bật response buffering không biến một response đã phát thành có thể thu hồi.
- **proxy_next_upstream_tries/timeout**, số peer khả dụng, timeout từng giai đoạn và trạng thái backend vẫn giới hạn khả năng failover.
- **HTTP status cuối không kể hết câu chuyện**: log cả **$upstream_addr**, **$upstream_status**, thời gian upstream, byte response đã gửi và lỗi kết nối.
- **Tính đúng đắn quan trọng hơn retry bằng mọi giá**: dùng idempotency, session/resumable upload, client reconnect và observability để phục hồi khi proxy không thể phát lại request một cách an toàn.
