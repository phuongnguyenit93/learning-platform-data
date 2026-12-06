# Bộ đệm header, body yêu cầu và các tệp tạm

Một HTTP request đi qua Nginx thường gồm **request line**, **các header** và, tùy phương thức/nghiệp vụ, **request body**. Với một yêu cầu lấy trang, phần body có thể rỗng; với POST gửi JSON, multipart upload hoặc API tải file lớn, body có thể chiếm hàng megabyte hay gigabyte. Nginx cần đọc dữ liệu này từ client, kiểm tra giới hạn, có thể đệm trong bộ nhớ hoặc ghi ra **tệp tạm** trước khi chuyển tiếp tới ứng dụng phía sau.

Do đó, ba nhóm cấu hình dễ bị nhầm lẫn phải được phân biệt:

- **Bộ đệm header yêu cầu** quyết định Nginx có thể đọc request line và các trường header lớn đến mức nào.
- **Bộ đệm và giới hạn body yêu cầu** quyết định dung lượng body được chấp nhận, phần nào tạm giữ trong RAM và khi nào cần dùng filesystem.
- **Chính sách gửi body tới upstream** quyết định Nginx đợi nhận hết body rồi mới proxy hay chuyển dần khi client đang gửi.

Bài này thuộc chương **Truyền dữ liệu** của module **NETWORK_PROXY_NGINX**. Mục tiêu là cấu hình và chẩn đoán Nginx làm web server/reverse proxy cho virtual host, location, upstream và cân bằng tải; đồng thời hiểu tác động tới TLS/HTTPS, cache, WebSocket, gRPC, giới hạn lưu lượng, logging và độ ổn định của các backend. Trọng tâm ở đây là **dữ liệu request đi từ client vào Nginx**, không nhầm với bộ đệm **response đi từ backend về client**.

## 1. Nginx tiếp nhận request theo những giai đoạn nào?

Một luồng đơn giản:

~~~mermaid
flowchart TD
    C["Client<br/>POST /api/upload"] --> H["Nginx đọc request line và header"]
    H --> V{"Request line/header hợp lệ,<br/>đủ giới hạn?"}
    V -->|"Không"| X["Từ chối request<br/>400 / 414 hoặc lỗi liên quan"]
    V -->|"Có"| B["Đọc request body,<br/>kiểm tra giới hạn kích thước"]
    B --> S{"proxy_request_buffering?"}
    S -->|"on"| M["Đệm body<br/>RAM và có thể tệp tạm"]
    M --> U["Chuyển body tới upstream"]
    S -->|"off"| T["Chuyển body dần<br/>khi đang nhận từ client"]
    T --> U
    U --> A["Ứng dụng đọc/xử lý body"]
    A --> R["Response qua Nginx về client"]
~~~

Đây là mô hình khái quát cho HTTP reverse proxy thông thường: trong một số trường hợp Nginx có thể từ chối sớm dựa trên header (ví dụ **Content-Length** vượt giới hạn), còn với upload truyền từng phần, giới hạn chỉ xác định được khi tiếp tục nhận dữ liệu. HTTP/2 có cơ chế truyền frame khác HTTP/1.1, nhưng người quản trị vẫn cần quan tâm tới tổng dung lượng, thời gian chờ và cách Nginx chuyển body vào upstream.

Không phải mọi request đều cần đọc toàn bộ body: một location dùng **return** để phản hồi ngay có thể không tiêu thụ body như một request được proxy hoặc một ứng dụng upload thật. Vì vậy, khi thử buffering, cần một endpoint thực sự nhận và đọc body; chỉ cấu hình **return 200** ở Nginx chưa đủ để kiểm chứng cách ghi tệp tạm.

## 2. Phân biệt header, body và response buffering

Giả sử client gửi:

~~~http
POST /api/files HTTP/1.1
Host: upload.example.test
Content-Type: application/octet-stream
Content-Length: 131072
Authorization: Bearer <token-redacted>

<131072 byte dữ liệu tệp>
~~~

Ở ví dụ này:

- **Request line** là POST /api/files HTTP/1.1.
- **Request header** gồm Host, Content-Type, Content-Length và Authorization; đây là metadata, không phải nội dung tệp.
- **Request body** là 131.072 byte nội dung phía sau dòng trống phân cách header/body.
- **Response header/body** chỉ xuất hiện khi Nginx hoặc upstream trả kết quả.

Ba loại bộ đệm trong Nginx có mục tiêu khác nhau:

| Nhóm | Các chỉ thị tiêu biểu | Luồng dữ liệu |
| --- | --- | --- |
| **Header request từ client** | client_header_buffer_size, large_client_header_buffers | Client → Nginx, trước khi xử lý body |
| **Body request từ client** | client_max_body_size, client_body_buffer_size, client_body_temp_path, client_body_timeout, proxy_request_buffering | Client → Nginx → upstream |
| **Header/body response từ upstream** | proxy_buffer_size, proxy_buffers, proxy_buffering, proxy_temp_path | Upstream → Nginx → client |

**proxy_buffering** và **proxy_request_buffering** không phải hai cách viết của cùng một tùy chọn. Cái đầu điều khiển việc Nginx nhận và đệm **response từ upstream**; cái sau điều khiển việc Nginx đệm **request body trước khi gửi upstream**. Đổi proxy_buffering để giải quyết upload request lớn thường là sai hướng.

## 3. Header yêu cầu: client_header_buffer_size

Chỉ thị **client_header_buffer_size** quy định kích thước buffer ban đầu Nginx dùng để đọc phần header của một request. Ví dụ:

~~~nginx
http {
    client_header_buffer_size 1k;
    # Các server block khác đặt ở đây.
}
~~~

Nếu request line hoặc một trường header không chứa vừa buffer nhỏ, Nginx có thể dùng các **buffer lớn hơn** theo cấu hình large_client_header_buffers. Vì thế **client_header_buffer_size không phải giới hạn tổng tuyệt đối của mọi header trong request**.

Request header lớn hơn bình thường có thể xuất phát từ:

- **Cookie** dài chứa nhiều trạng thái ứng dụng.
- Header **Authorization** mang token lớn.
- Header tùy chỉnh từ API gateway hoặc hệ thống tracing.
- URL có query string quá dài trong request line.

Tuy nhiên, tăng buffer không phải cách tốt nhất để sửa mọi trường hợp. Cookie phình to hoặc token quá dài có thể chỉ ra thiết kế ứng dụng chưa phù hợp; nhiều header lớn cũng làm tăng mức tài nguyên có thể bị chiếm khi có lượng kết nối đồng thời cao.

### 3.1. large_client_header_buffers và giới hạn từng trường

Ví dụ:

~~~nginx
http {
    client_header_buffer_size 1k;
    large_client_header_buffers 4 16k;
}
~~~

Đây là cấu hình minh họa: Nginx có thể dùng tối đa **bốn buffer lớn, mỗi buffer 16 KiB** khi cần xử lý request line/header lớn. Điều đặc biệt quan trọng là:

- **Request line** không được vượt kích thước **một** large header buffer; quá dài thường dẫn đến **414 Request-URI Too Large**.
- **Một trường header riêng lẻ** cũng phải vừa trong **một** large header buffer; vượt quá thường dẫn đến **400 Bad Request** theo cơ chế Nginx.
- Không thể hiểu **4 × 16 KiB = cho phép một header field dài 64 KiB**. Số lượng và kích thước buffer có ý nghĩa riêng.
- Các buffer không nhất thiết được cấp phát đủ cho mọi kết nối ngay từ đầu; Nginx sử dụng theo nhu cầu và quản lý vòng đời bộ nhớ.

Nginx có thể sử dụng mã nội bộ để báo lỗi header quá lớn rồi ánh xạ thành HTTP 400 cho client. Không nên giả định mọi phiên bản/hạ tầng sẽ trả 431 chỉ vì một framework khác dùng 431 Request Header Fields Too Large. Hãy kiểm tra **status mà Nginx thực sự trả** và error log.

### 3.2. Header buffer không giải quyết request body lớn

Nếu client upload một tệp 50 MiB với header chỉ vài trăm byte, tăng large_client_header_buffers sẽ **không** giúp upload qua giới hạn **client_max_body_size**. Ngược lại, tăng client_body_buffer_size không giải quyết một Cookie vượt ngưỡng header.

**Nguyên tắc chẩn đoán:** request bị từ chối trước khi body được đọc và log báo **request line/header quá lớn** thì xem nhóm header; log báo **request body quá lớn** thì xem nhóm body.

## 4. Giới hạn dung lượng body bằng client_max_body_size

**client_max_body_size** đặt kích thước tối đa của **request body** được Nginx chấp nhận. Ví dụ:

~~~nginx
server {
    listen 443 ssl;
    server_name upload.example.test;

    # Ví dụ chỉ chấp nhận body tối đa 20 MiB.
    client_max_body_size 20m;

    # Các chỉ thị TLS và location cần khai báo ở môi trường thật.
}
~~~

Nếu body vượt giới hạn, Nginx thường trả **413 Request Entity Too Large** (tên hiện đại: **Content Too Large**). Từ góc nhìn client, đây là lỗi yêu cầu quá lớn, không phải lỗi upstream 502.

Những điểm cần hiểu:

1. Đây là giới hạn **body** chứ không phải giới hạn request header, kích thước một JSON field hay dung lượng file người dùng nhìn thấy trong giao diện.
2. Upload **multipart/form-data** có thêm boundary và metadata của từng phần; tổng body truyền trên HTTP có thể lớn hơn dung lượng riêng của file.
3. Nếu client gửi **Content-Length** đủ lớn, Nginx có thể từ chối ngay mà không đọc hết body; với dữ liệu gửi dần, Nginx có thể phát hiện vượt giới hạn trong quá trình nhận.
4. Có thể cấu hình ở mức **http**, **server** hoặc **location** tùy phạm vi; hãy kiểm tra location thực sự được chọn.
5. Giá trị **0** có ý nghĩa vô hiệu hóa giới hạn kích thước của chỉ thị này; **không nên** dùng như lựa chọn mặc định trên API công khai.

Ví dụ phân biệt giới hạn:

~~~nginx
server {
    listen 80;
    server_name api.example.test;

    # Giới hạn chung cho server.
    client_max_body_size 1m;

    location /api/upload/ {
        # Chỉ đường dẫn upload được nhận body lớn hơn.
        client_max_body_size 100m;
        proxy_pass http://upload_backend;
    }

    location /api/ {
        proxy_pass http://api_backend;
    }
}
~~~

Request **POST /api/upload/image** có thể được phép đến 100 MiB trong mô hình trên; request **POST /api/orders** vẫn chịu giới hạn chung 1 MiB. Các ví dụ chưa khai báo upstream upload_backend/api_backend nên chỉ là trích đoạn cần ghép vào cấu hình có upstream hợp lệ.

**Đừng bỏ qua giới hạn của tầng khác:** CDN, load balancer, gateway, framework, web server backend và ứng dụng có thể có giới hạn riêng. Nginx cho phép 100 MiB không đảm bảo backend cũng chấp nhận 100 MiB.

## 5. client_body_buffer_size: bộ đệm body trong bộ nhớ

**client_body_buffer_size** xác định kích thước buffer Nginx sử dụng để đọc body từ client. Ví dụ:

~~~nginx
location /api/upload/ {
    client_max_body_size 100m;
    client_body_buffer_size 128k;
    proxy_pass http://upload_backend;
}
~~~

Với chế độ đệm request phù hợp, khi body không chứa vừa trong các buffer bộ nhớ, Nginx có thể **ghi body hoặc phần body vào tệp tạm trên đĩa**. Điều này không có nghĩa Nginx chỉ cho phép upload tối đa 128 KiB:

- **client_max_body_size 100m** kiểm soát giới hạn kích thước body được chấp nhận.
- **client_body_buffer_size 128k** liên quan đến dung lượng bộ đệm trong RAM.
- **client_body_temp_path** liên quan đến nơi Nginx ghi tệp tạm nếu cần.
- **proxy_request_buffering** liên quan đến việc Nginx đệm toàn body trước khi proxy hay chuyển dần đến upstream.

Ví dụ body 12 MiB, client_max_body_size 100 MiB và client_body_buffer_size 128 KiB: yêu cầu **không bị từ chối chỉ vì 12 MiB lớn hơn 128 KiB**. Nginx có thể sử dụng tệp tạm để nhận dữ liệu trước khi gửi tiếp cho backend.

Không nên hiểu **client_body_buffer_size** là số byte RAM được cấp cố định cho mọi request. Cách phân bổ thật phụ thuộc giao thức, kích thước body, chế độ buffering và chi tiết thực thi; nhưng tăng buffer cho rất nhiều kết nối đồng thời vẫn có thể đẩy sử dụng RAM lên cao.

## 6. client_body_temp_path: body tràn xuống filesystem thế nào?

Khi cần dùng tệp tạm cho **request body**, Nginx lưu chúng trong thư mục được cấu hình bởi **client_body_temp_path**. Ví dụ:

~~~nginx
http {
    client_body_temp_path /var/cache/nginx/client_temp 1 2;
}
~~~

Ý nghĩa:

- **/var/cache/nginx/client_temp** là thư mục gốc dành cho request body tạm. Đường dẫn cụ thể ở bản cài thực tế có thể khác.
- Các tham số **1 2** mô tả cách phân cấp thư mục con theo tên tệp, giúp tránh dồn quá nhiều tệp vào một thư mục.
- Nginx cần quyền tạo, ghi, đọc và xóa file/thư mục tương ứng theo user worker và chính sách hệ thống (ví dụ SELinux/AppArmor nếu có).

Không nên copy đường dẫn trên rồi cho rằng môi trường nào cũng tự tạo được: **cần kiểm tra thư mục tồn tại, quyền truy cập, không gian lưu trữ và chính sách bảo mật** trước khi dùng. Nginx có thể có đường dẫn mặc định phụ thuộc cách build/package.

~~~text
Client gửi body lớn
       |
       v
Nginx nhận các chunk dữ liệu
       |
       +----> Dùng buffer bộ nhớ cho dữ liệu đọc được
       |
       +----> Khi cần: ghi request body vào client_body_temp_path
                     |
                     v
               /var/cache/nginx/client_temp/...
                     |
                     v
               Nginx đọc dữ liệu để gửi đến backend
~~~

Thông báo log điển hình:

~~~text
a client request body is buffered to a temporary file
~~~

Thông báo như vậy **không mặc định là lỗi**. Nó chỉ ra Nginx đang sử dụng tệp tạm, thường ở mức cảnh báo. Nếu request hoàn tất và backend nhận đủ dữ liệu, đây có thể là hành vi đúng với cấu hình. Chỉ khi nó tăng đột biến, kéo theo chậm trễ, đầy đĩa hoặc lỗi ghi mới nên điều tra như vấn đề hiệu năng/vận hành.

### 6.1. Vòng đời tệp tạm

Trong chế độ hoạt động thông thường, tệp tạm phục vụ request có vòng đời gắn với xử lý request và được Nginx quản lý dọn dẹp. **Không được xem thư mục này là kho lưu trữ file upload dài hạn**. Nếu ứng dụng cần giữ file, backend hoặc kho object storage phải lưu dữ liệu một cách bền vững sau khi xác thực/kiểm tra.

Ngược lại, chỉ thị **client_body_in_file_only** có thể làm thay đổi cách lưu và dọn tệp:

~~~nginx
# Chủ yếu dành cho tích hợp hoặc chẩn đoán có kiểm soát.
client_body_in_file_only clean;
~~~

- **on** yêu cầu body được lưu vào tệp, và tệp **không bị tự xóa sau xử lý request** theo cơ chế thông thường của chỉ thị; có nguy cơ tích tụ dữ liệu nhạy cảm.
- **clean** cũng đưa body vào tệp nhưng cấu hình để Nginx **dọn tệp sau khi xử lý**.
- **off** là hành vi mặc định thông thường, không ép mọi body đều thành tệp chỉ vì có chỉ thị.

Không bật **client_body_in_file_only on** cho toàn hệ thống như mẹo sửa lỗi upload. Nếu có yêu cầu ứng dụng đọc file qua biến **$request_body_file**, cần hiểu quyền truy cập, vòng đời file và cách cấu hình backend nhận dữ liệu. Không đưa nguyên đường dẫn tệp tạm hoặc nội dung body vào log công khai.

### 6.2. Giới hạn của việc “tăng RAM để khỏi ghi đĩa”

Giả sử máy chủ nhận đồng thời 1.000 request upload. Nếu mỗi request thật sự sử dụng thêm 1 MiB cho bộ đệm, riêng phần đó có thể cần khoảng **1 GiB RAM**, chưa tính connection, header, worker, TLS, upstream response và bộ nhớ hệ điều hành.

Đây là **phép ước lượng áp lực tối đa trong một giả định**, không phải công thức cấp phát cố định của Nginx. Tăng client_body_buffer_size để tránh tệp tạm cho mọi request có thể chuyển vấn đề **disk I/O** thành vấn đề **RAM pressure**. Hãy đo cả memory, disk, concurrency và đặc điểm kích thước upload trước khi chỉnh.

## 7. proxy_request_buffering: đệm toàn bộ hay chuyển dần tới upstream?

Đây là chỉ thị quan trọng nhất khi muốn quyết định **thời điểm backend bắt đầu nhận request body**.

### 7.1. Chế độ mặc định: proxy_request_buffering on

~~~nginx
location /api/upload/ {
    client_max_body_size 100m;
    client_body_buffer_size 128k;
    proxy_request_buffering on;
    proxy_pass http://upload_backend;
}
~~~

Khi **on**, Nginx thông thường **đọc toàn bộ request body từ client trước khi bắt đầu gửi body/request tới upstream**. Nếu body vượt bộ đệm RAM, Nginx có thể dùng tệp tạm.

Ưu điểm:

- Backend không cần giữ kết nối chờ client upload chậm suốt thời gian truyền dữ liệu lên Nginx.
- Nginx có thể biết đã nhận đủ body trước khi chuyển tới ứng dụng.
- Dễ chuyển request sang một upstream khác trong những trường hợp phù hợp **trước khi bắt đầu gửi body**.

Đổi lại:

- Client có thể phải upload hết lên Nginx rồi backend mới nhận dữ liệu; tổng độ trễ tới lúc backend bắt đầu xử lý tăng.
- Body lớn và nhiều request đồng thời làm tăng nhu cầu RAM, disk và I/O tạm.
- Nginx cần đủ dung lượng tạm và thời gian để nhận dữ liệu.

### 7.2. Chuyển dần: proxy_request_buffering off

~~~nginx
location /api/upload/ {
    client_max_body_size 100m;
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://upload_backend;
}
~~~

Khi **off**, Nginx có thể **chuyển body tới upstream ngay trong lúc tiếp tục nhận body từ client**, thay vì đợi toàn bộ upload vào tệp tạm rồi mới gửi.

Ưu điểm:

- Backend có thể bắt đầu đọc/xử lý dữ liệu sớm hơn.
- Có thể giảm nhu cầu lưu trữ request body tạm của Nginx với các luồng upload.
- Hữu ích khi upstream được thiết kế để tiêu thụ body dạng stream.

Đổi lại:

- Upstream có thể phải giữ kết nối lâu tương ứng với client upload chậm.
- Một khi Nginx đã bắt đầu chuyển body đến upstream, thông thường **không thể chuyển tiếp lại request tới upstream khác** một cách an toàn theo cơ chế retry thông thường.
- Backend phải xử lý body gửi từng phần, ngắt kết nối, upload dở và hủy request.

**Cảnh báo giao thức:** với request dùng **HTTP/1.1 chunked transfer encoding**, Nginx có thể vẫn đệm body mặc dù proxy_request_buffering off, **trừ khi HTTP/1.1 được bật cho việc proxy tới upstream**. Vì thế ví dụ off đặt **proxy_http_version 1.1**; nhưng kết quả thực tế vẫn phụ thuộc loại client, cách gửi body, middleware và phiên bản/cấu hình Nginx.

**proxy_request_buffering off không phải lời hứa “không bao giờ có buffer hoặc tệp tạm”.** Nginx vẫn cần các buffer phục vụ xử lý I/O và các module khác có thể yêu cầu đọc body; không nên suy đoán hành vi từ một dòng chỉ thị duy nhất.

### 7.3. So sánh hai chế độ trên cùng một request

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend
    Note over C,A: proxy_request_buffering on
    C->>N: Gửi body từng phần
    C->>N: Gửi hết body
    Note over N: Có thể đệm RAM/tệp tạm
    N->>A: Bắt đầu gửi body sau khi nhận đủ
    A-->>N: Response
    N-->>C: Response
    Note over C,A: proxy_request_buffering off
    C->>N: Gửi phần đầu body
    N->>A: Chuyển phần đầu
    C->>N: Gửi phần tiếp theo
    N->>A: Chuyển phần tiếp theo
    A-->>N: Response sau khi ứng dụng xử lý
    N-->>C: Response
~~~

Sơ đồ là mô hình nguyên tắc, không phải cam kết thứ tự từng byte trên dây; Nginx và hệ điều hành có thể gom dữ liệu vào các lần đọc/ghi khác nhau.

## 8. Các timeout liên quan: không nhầm với dung lượng buffer

| Chỉ thị | Đối tượng | Tác dụng |
| --- | --- | --- |
| **client_header_timeout** | Quá trình đọc request header | Giới hạn thời gian nhận header; quá hạn có thể trả 408 |
| **client_body_timeout** | Các thao tác đọc request body từ client | Thời gian chờ giữa các lần đọc dữ liệu, không phải tổng thời gian được phép cho toàn upload |
| **client_max_body_size** | Dung lượng request body | Giới hạn body, có thể trả 413 |
| **client_body_buffer_size** | Buffer body | Dung lượng buffer đọc body trong RAM |
| **proxy_connect_timeout** | Kết nối từ Nginx đến upstream | Giới hạn chờ kết nối upstream |
| **proxy_send_timeout** | Gửi request sang upstream | Timeout giữa các thao tác ghi đến upstream, không phải tổng thời gian xử lý request |
| **proxy_read_timeout** | Đọc response từ upstream | Timeout giữa các lần đọc dữ liệu response, không phải tổng thời gian response |

Ví dụ trích đoạn:

~~~nginx
server {
    listen 80;
    server_name upload.example.test;

    client_header_timeout 15s;
    client_body_timeout 30s;
    client_max_body_size 100m;

    location /api/upload/ {
        proxy_connect_timeout 3s;
        proxy_send_timeout 60s;
        proxy_read_timeout 120s;
        proxy_pass http://upload_backend;
    }
}
~~~

Không giải quyết mọi timeout upload bằng cách tăng proxy_read_timeout: nếu client không gửi body đủ nhanh, vấn đề có thể nằm ở **client_body_timeout**. Nếu backend mất thời gian xử lý sau khi nhận body, cần điều tra **proxy_read_timeout**, ứng dụng và các tầng network. Tất cả thời gian minh họa phải được điều chỉnh theo SLA và giới hạn hạ tầng.

## 9. Ví dụ cấu hình thực tế cho API JSON và upload

Giả sử:

- **/api/** chủ yếu nhận JSON nhỏ, cần phản hồi nhanh.
- **/api/upload/** cho phép multipart hoặc binary upload tối đa 50 MiB.
- Backend API ở **10.0.1.11:8080** và backend upload ở **10.0.1.12:9090**.
- Nginx trực tiếp nhận HTTP trong môi trường thử nghiệm; nếu dùng HTTPS thật, cần thêm listen ssl và chứng chỉ hợp lệ.

Ví dụ đặt trong ngữ cảnh **http**:

~~~nginx
upstream api_backend {
    server 10.0.1.11:8080;
}

upstream upload_backend {
    server 10.0.1.12:9090;
}

# Chỉ sử dụng đường dẫn tạm sau khi xác minh nó ghi được.
client_body_temp_path /var/cache/nginx/client_temp 1 2;

server {
    listen 8080;
    server_name upload.example.test;

    client_header_buffer_size 2k;
    large_client_header_buffers 4 16k;
    client_header_timeout 15s;
    client_body_timeout 30s;
    client_max_body_size 1m;

    location /api/upload/ {
        client_max_body_size 50m;
        client_body_buffer_size 128k;
        proxy_request_buffering on;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_connect_timeout 3s;
        proxy_read_timeout 120s;
        proxy_pass http://upload_backend;
    }

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://api_backend;
    }
}
~~~

**Giải thích phạm vi:**

- Các chỉ thị trong **http** áp dụng làm mặc định cho server/location kế thừa khi không ghi đè, theo ngữ cảnh mà Nginx cho phép.
- Location **/api/upload/** là prefix dài hơn **/api/**, nên với cấu hình chỉ có hai prefix này, request upload đi vào nhóm dành cho tệp.
- Body upload tối đa **50m**; JSON ở các URI khác thường chịu mức **1m**.
- **proxy_request_buffering on** cho phép Nginx nhận body trước và dùng tệp tạm khi cần.
- Cả hai proxy_pass **không có phần URI** nên thường giữ đường dẫn /api/... mà client gửi; backend phải có router tương ứng.

**Lưu ý quan trọng về matching:** nếu server có regex location có thể khớp **/api/upload/file.json**, regex vẫn có thể vượt qua prefix thường. Nếu mục tiêu là bảo vệ nhánh upload khỏi regex tệp tĩnh, cân nhắc **location ^~ /api/upload/** khi đó là prefix dài nhất, rồi kiểm tra lại toàn bộ thuật toán location.

Không sao chép ví dụ nguyên trạng lên production: cần kiểm tra quyền thư mục tạm, cổng, cấu hình network, TLS, chính sách auth, rate limit, WAF và khả năng nhận file của backend. Các địa chỉ 10.0.1.x và tên miền .example.test chỉ là dữ liệu minh họa.

## 10. Chọn kiểu buffering theo từng dạng ứng dụng

| Loại lưu lượng | Nhu cầu thường gặp | Hướng cấu hình tham khảo |
| --- | --- | --- |
| JSON API nhỏ | Giới hạn body chặt, thời gian ngắn, ổn định | client_max_body_size nhỏ và buffering mặc định |
| Upload file qua multipart | Chấp nhận body lớn hơn; kiểm soát disk và timeout | Giới hạn theo location, định mức temp storage, đo I/O |
| Upload stream lớn cần xử lý sớm | Backend tiêu thụ streaming, không muốn Nginx nhận hết trước | Cân nhắc proxy_request_buffering off sau khi kiểm tra backend |
| API có nhiều upstream/failover | Ưu tiên có thể chuyển request trước khi gửi body | Thường thuận lợi hơn với request buffering on |
| Client mạng di động rất chậm | Tránh giữ quá nhiều kết nối upstream bị chiếm trong lúc upload | Buffering on có thể giúp cô lập backend khỏi client chậm |
| SSE / streaming response | Backend liên tục gửi response từng phần | Xem **proxy_buffering** và proxy_read_timeout; đây là hướng **response** |
| WebSocket | Upgrade từ HTTP sang kết nối hai chiều | Cấu hình Upgrade/Connection và timeout, không nhầm với request-body buffering |
| gRPC | HTTP/2, mô hình streaming/giao thức riêng | Dùng grpc_pass và chỉ thị tương ứng, không tự áp proxy_request_buffering của proxy HTTP |

Không có một cấu hình tốt cho mọi hệ thống. Tắt request buffering có thể giảm tệp tạm nhưng làm backend bị ảnh hưởng bởi client chậm; bật buffering có thể giúp cách ly backend nhưng làm tăng áp lực storage. Hãy chọn dựa trên **khối lượng request, kích thước body, tốc độ client, khả năng xử lý của backend và kế hoạch retry/failover**.

### 10.1. Tại sao cache không phải cách khắc phục upload chậm?

**proxy_cache** thường áp dụng cho các response đủ điều kiện, không phải cơ chế giữ request body thay cho client_body_temp_path. Với API upload có tác dụng phụ, không nên coi việc bật cache là cách để Nginx tự xử lý file lớn hiệu quả hơn. Tập trung vào body limit, buffering, timeout, disk và thiết kế upload.

## 11. Lab: quan sát request body lớn và buffer ở reverse proxy

Mục tiêu lab là **nhìn thấy đường đi thực** của một upload, không chỉ chứng minh Nginx trả 200. Cần có một backend thử nghiệm **thực sự đọc hết body và trả status**, ví dụ dịch vụ echo/upload test do nhóm vận hành kiểm soát chạy ở **127.0.0.1:19001**. Backend nên log method, Content-Length (nếu có), tổng số byte đã đọc và request ID; không log nội dung dữ liệu nhạy cảm.

Ví dụ Nginx cho môi trường thực hành:

~~~nginx
server {
    listen 127.0.0.1:18090;
    server_name _;

    client_max_body_size 2m;
    client_body_buffer_size 32k;
    client_body_timeout 30s;

    location /upload/ {
        proxy_request_buffering on;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://127.0.0.1:19001;
    }
}
~~~

Đây là đoạn cấu hình độc lập cho server block trong ngữ cảnh **http**. Không được chạy lab khi chưa có backend thử nghiệm nhận body. Nếu chưa có backend phù hợp, có thể kiểm tra cú pháp, giới hạn 413 và quan sát log, nhưng **không kết luận đã kiểm thử end-to-end buffering**.

### 11.1. Chuẩn bị dữ liệu thử và gọi upload

Trên môi trường Linux lab, có thể tạo hai tệp không nhạy cảm:

~~~bash
# Dữ liệu mẫu nhỏ hơn client_body_buffer_size.
dd if=/dev/zero of=/tmp/nginx-lab-16k.bin bs=1024 count=16

# Dữ liệu mẫu lớn hơn buffer nhưng nhỏ hơn client_max_body_size.
dd if=/dev/zero of=/tmp/nginx-lab-512k.bin bs=1024 count=512
~~~

Sau khi khai báo cấu hình trong file được Nginx include, kiểm tra rồi reload:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Gửi hai request để backend nhận dữ liệu:

~~~bash
curl -v --data-binary @/tmp/nginx-lab-16k.bin \
  -H 'Content-Type: application/octet-stream' \
  http://127.0.0.1:18090/upload/test

curl -v --data-binary @/tmp/nginx-lab-512k.bin \
  -H 'Content-Type: application/octet-stream' \
  http://127.0.0.1:18090/upload/test
~~~

Nếu cấu hình và backend đúng, cả hai request đều nằm dưới giới hạn 2 MiB; backend cần xác nhận đã nhận đúng **16.384 byte** và **524.288 byte**. Với request thứ hai, Nginx có khả năng dùng tệp tạm do body lớn hơn bộ đệm đã cấu hình. Tuy nhiên kết quả chính xác phụ thuộc chi tiết hoạt động; hãy xác minh qua log và I/O thay vì tự khẳng định một file nhất định phải xuất hiện.

### 11.2. Kiểm tra giới hạn 413

Tạo body lớn hơn 2 MiB:

~~~bash
dd if=/dev/zero of=/tmp/nginx-lab-3m.bin bs=1024 count=3072

curl -i --data-binary @/tmp/nginx-lab-3m.bin \
  -H 'Content-Type: application/octet-stream' \
  http://127.0.0.1:18090/upload/test
~~~

Nginx thường trả **413** trước khi backend xử lý toàn bộ dữ liệu. Một client sử dụng **Expect: 100-continue** hoặc HTTP framing khác có thể thay đổi thời điểm body thực sự được gửi; không đánh đồng số byte client đã truyền với giới hạn chấp nhận của Nginx.

### 11.3. So sánh buffering on và off

Đổi duy nhất:

~~~nginx
proxy_request_buffering off;
~~~

Rồi chạy nginx -t/reload, lặp lại upload 512 KiB với backend có khả năng ghi thời điểm đọc byte đầu tiên và byte cuối cùng. Với **on**, backend thường bắt đầu nhận sau khi Nginx nhận đủ body; với **off**, backend có thể bắt đầu nhận trước khi client gửi hết. Muốn khác biệt dễ thấy, dùng công cụ client upload chậm có kiểm soát trên môi trường lab, đồng thời quan sát log của backend.

**Không nên kết luận từ thời gian tổng của một lần curl duy nhất**: latency mạng, kích thước buffer kernel, tốc độ disk, scheduler và hành vi backend đều ảnh hưởng. Nếu backend đọc body rất nhanh và body nhỏ, hai chế độ có thể có thời gian tổng tương tự.

### 11.4. Quan sát tệp tạm an toàn

Trên môi trường lab, xác định đường dẫn client_body_temp_path thực tế của Nginx và quan sát cảnh báo trong error log khi upload lớn. Nếu muốn kiểm tra số lượng/tốc độ ghi tệp tạm, hãy dùng công cụ giám sát I/O hoặc filesystem với quyền phù hợp.

Tệp tạm có thể bị Nginx dọn ngay khi request kết thúc, nên không thấy nó sau khi curl hoàn tất **không chứng minh buffering đã tắt**. Không bật lưu tệp vĩnh viễn hay ghi request body bí mật ra disk chỉ để lấy bằng chứng; nếu cần quan sát sâu, thực hiện trên dữ liệu giả và môi trường thử nghiệm.

## 12. Log, metric và chẩn đoán tình trạng buffering

Một số biến Nginx hữu ích:

| Biến | Dữ liệu |
| --- | --- |
| **$request_length** | Kích thước request Nginx đã nhận, gồm request line, header và body |
| **$http_content_length** | Giá trị header Content-Length client gửi, có thể rỗng hoặc không phản ánh body thật trong các cách framing khác |
| **$request_time** | Thời gian xử lý request từ khi Nginx đọc byte đầu tới khi hoàn tất ghi log theo ngữ cảnh |
| **$upstream_response_time** | Thời gian liên quan đến phản hồi upstream, hữu ích khi so sánh với tổng request time |
| **$upstream_addr** | Upstream được kết nối tới, nếu có |
| **$status** | Mã Nginx trả cho client |
| **$request_id** | ID để liên kết log của proxy và backend khi được chuyển tiếp |

Ví dụ trong ngữ cảnh **http**:

~~~nginx
log_format upload_trace
    'request_id="$request_id" request="$request" '
    'status=$status request_length=$request_length '
    'content_length="$http_content_length" '
    'request_time=$request_time '
    'upstream_time="$upstream_response_time" '
    'upstream="$upstream_addr"';

access_log /var/log/nginx/upload-trace.log upload_trace;
~~~

Kết hợp access log với **error log** và log backend để phân biệt:

- **Nginx từ chối trước khi gọi backend:** 413 do client_max_body_size hoặc lỗi header; upstream_addr có thể rỗng.
- **Nginx nhận body rồi ghi tệp tạm:** log có thể báo buffering vào temporary file; chưa hẳn là lỗi.
- **Nginx kết nối upstream thất bại:** lỗi 502 hoặc 504 có thể xuất phát từ mạng/backend, không phải từ client_body_buffer_size.
- **Client bỏ cuộc trong khi upload:** có thể thấy mã nội bộ/ghi log **499** ở Nginx; đây không phải mã HTTP chính thức gửi cho client.

Trong vận hành, nên quan sát cả **sử dụng RAM, I/O disk, dung lượng còn lại, inode, độ trễ request, số lượng kết nối đang mở, băng thông vào/ra và lỗi từng location**. Một biểu đồ response time tăng có thể do Nginx đang chờ client gửi hết body, không nhất thiết vì ứng dụng xử lý chậm.

## 13. Bảng xử lý lỗi liên quan tới header, body và tệp tạm

| Hiện tượng | Nguyên nhân nên nghĩ đến | Kiểm tra/giải pháp |
| --- | --- | --- |
| **400 Bad Request** khi Cookie/Authorization quá dài | Một header field vượt giới hạn large_client_header_buffers, hoặc header không hợp lệ | Xem error log và độ dài từng trường; tăng giới hạn hợp lý nếu cần |
| **414 URI Too Large** | Request line quá dài, thường do URL/query | Rút ngắn URL, dùng body cho dữ liệu lớn; cân nhắc giới hạn header buffer |
| **413 Content Too Large** | client_max_body_size nhỏ hơn body yêu cầu | Kiểm tra scope http/server/location và giới hạn các tầng LB/backend |
| **408 Request Timeout** | Client không hoàn tất header/body theo timeout đọc | Xem client_header_timeout, client_body_timeout và tốc độ client |
| **499** trong access log | Client đóng kết nối trước khi Nginx trả response | Kiểm tra upload chậm, timeout client, mạng và cancel |
| **502 Bad Gateway** | Không kết nối được upstream hoặc upstream trả dữ liệu lỗi | Xem error log, network, process và giao thức backend |
| **504 Gateway Timeout** | Timeout khi kết nối/chờ upstream theo cấu hình | Kiểm tra proxy_connect_timeout/proxy_read_timeout, latency ứng dụng |
| **a client request body is buffered to a temporary file** | Body cần lưu tạm trên đĩa | Có thể bình thường; đo disk I/O và dung lượng |
| **Permission denied** khi ghi temp | User worker, quyền thư mục hoặc chính sách MAC không phù hợp | Kiểm tra owner/permission và SELinux/AppArmor |
| **No space left on device** khi ghi body | Đầy filesystem hoặc hết inode | Giới hạn upload/concurrency, dọn đúng dữ liệu, mở rộng/quota storage |
| Backend nhận quá chậm khi bật **off** | Upstream giữ kết nối với client chậm | Đo thời gian upload, số upstream connection và quy trình xử lý streaming |
| Body đi backend không đầy đủ | Client hủy, timeout, giới hạn kích thước hoặc backend dừng đọc | Đối chiếu byte count của backend, status, request ID, log network |

**Đặc biệt:** lỗi header quá dài và lỗi request body quá lớn là **hai nhóm khác nhau**. Đừng tăng ngẫu nhiên tất cả buffer/timeout mà chưa đọc error log.

## 14. Quy hoạch tài nguyên và bảo mật cho tệp tạm

Việc đệm body lớn trên disk mang theo các rủi ro vận hành và bảo mật:

1. **Đầy đĩa và inode:** nhiều upload đồng thời có thể sử dụng nhiều dung lượng tạm. Có thể cần filesystem riêng, quota, giới hạn body và giám sát cảnh báo.
2. **I/O cạnh tranh:** nếu temp body nằm cùng volume với database hoặc log quan trọng, hoạt động upload có thể gây độ trễ cho các dịch vụ khác.
3. **Dữ liệu nhạy cảm trên disk:** body có thể chứa tài liệu riêng tư, token hoặc thông tin cá nhân; phải quản lý quyền truy cập, mã hóa đĩa khi phù hợp và chính sách lưu giữ.
4. **Quyền file:** chỉ worker Nginx và các thành phần thực sự cần thiết được quyền truy cập; không đưa temp dir thành web root có thể duyệt qua HTTP.
5. **Client không đáng tin:** giới hạn body theo endpoint, xác thực upload, rate/concurrency limiting và bảo vệ trước các client rất chậm.
6. **Dọn dẹp:** để Nginx quản lý tệp tạm thông thường; không chạy quy trình xóa bừa thư mục đang dùng trong khi upload hoạt động, tránh làm hỏng request đang xử lý.

### 14.1. Buffering không phải cơ chế kiểm tra tính hợp lệ của file

Nginx có thể giới hạn dung lượng và kiểm soát truyền dữ liệu, nhưng **không tự chứng minh file upload an toàn**. Backend vẫn phải:

- Kiểm tra quyền upload của người dùng và đích lưu.
- Giới hạn số lượng file, loại file và dung lượng theo nghiệp vụ.
- Kiểm tra định dạng thực tế thay vì chỉ tin filename, Content-Type do client gửi.
- Quét hoặc cách ly tệp nếu yêu cầu bảo mật áp dụng.
- Xử lý upload dở, retry và idempotency đối với thao tác có tác dụng phụ.

Ngay cả khi Nginx từ chối file quá lớn bằng 413, ứng dụng vẫn cần bảo vệ các endpoint được gọi trực tiếp hoặc qua hạ tầng khác.

### 14.2. Chọn mức buffer dựa trên số liệu

Quy trình thực tế:

1. Đo phân bố request body: trung vị, p95, p99 và request lớn nhất hợp lệ.
2. Tách endpoint JSON nhỏ và endpoint upload lớn nếu chính sách khác nhau.
3. Chọn **client_max_body_size** dựa trên nghiệp vụ và giới hạn của CDN/LB/backend.
4. Chọn **client_body_buffer_size** vừa đủ cho lưu lượng phổ biến, không mặc định tăng ngang bằng upload tối đa.
5. Định mức dung lượng temp storage theo **số upload đồng thời × kích thước cần lưu tạm**, có dự phòng; đo lại thay vì coi đây là phép tính chính xác tuyệt đối.
6. Kiểm tra on/off với backend thật, bao gồm retry, hủy upload và client mạng chậm.
7. Thiết lập cảnh báo disk usage, inode, timeout và status lỗi; theo dõi sau mỗi lần thay đổi cấu hình.

## 15. Những hiểu nhầm thường gặp

### 15.1. “client_body_buffer_size 32k nghĩa là chỉ upload được 32 KiB”

**Sai.** Đó là kích thước buffer đọc body; giới hạn chấp nhận request body là **client_max_body_size**. Body lớn hơn buffer có thể đi qua tệp tạm.

### 15.2. “Thấy warning về tệp tạm là upload đã thất bại”

**Sai.** Đây có thể chỉ là thông báo Nginx phải đệm body ra file. Cần xem status cuối, lỗi ghi file, disk và byte count phía backend.

### 15.3. “proxy_buffering off sẽ làm Nginx không lưu request body”

**Sai.** proxy_buffering chủ yếu điều khiển **response buffering**. Muốn xét body client gửi lên, dùng **proxy_request_buffering** và các chỉ thị client_body_*.

### 15.4. “proxy_request_buffering off luôn loại bỏ toàn bộ tệp tạm”

**Không chính xác.** Nó thay đổi hành vi gửi body tới upstream; các trường hợp giao thức, module và cách xử lý body khác vẫn có thể cần buffer hoặc tệp tạm. Đặc biệt chú ý body chunked trong HTTP/1.1 và phiên bản HTTP được cấu hình cho proxy.

### 15.5. “Tăng large_client_header_buffers là sửa được 413”

**Sai.** 413 thường liên quan tới giới hạn body. Header quá dài mới là lý do xem lại client_header_buffer_size và large_client_header_buffers.

### 15.6. “Tệp tạm là nơi ứng dụng nên lưu file upload dài hạn”

**Sai.** Tệp body tạm do Nginx quản lý không có cam kết lưu giữ như kho bền vững. Backend phải lưu file vào hệ thống lưu trữ được thiết kế cho nghiệp vụ.

### 15.7. “Cứ tăng mọi timeout lên vài giờ là upload sẽ ổn”

**Không nên.** Timeout có nhiệm vụ kiểm soát client/backend chậm hoặc không phản hồi. Tăng quá rộng có thể làm các kết nối treo chiếm tài nguyên lâu hơn. Phải đo vị trí trễ rồi thay đổi đúng chỉ thị.

## 16. Bài tập vận dụng

### Tình huống A — Body 8 MiB, buffer 64 KiB

Nginx có:

~~~nginx
client_max_body_size 20m;
client_body_buffer_size 64k;
proxy_request_buffering on;
~~~

Client gửi POST có body 8 MiB tới một endpoint proxy bình thường.

**Yêu cầu:** Nginx có bắt buộc trả 413 không? Có thể dùng tệp tạm không? Backend bắt đầu nhận body vào thời điểm nào trong mô hình mặc định? **Gợi ý:** 8 MiB dưới giới hạn 20 MiB, buffer 64 KiB không phải trần kích thước body; khi buffering on, Nginx thường nhận đủ body trước khi gửi upstream.

### Tình huống B — Cookie quá dài

Request GET không có body nhưng Cookie dài bất thường khiến Nginx trả 400. Người vận hành đề xuất tăng client_max_body_size từ 1m lên 100m.

**Yêu cầu:** giải thích vì sao thay đổi này không giải quyết lỗi, phân biệt kích thước **một header field** và **tổng dung lượng nhiều buffer**, nêu cách kiểm tra request header/cookie.

### Tình huống C — API 413 mặc dù backend cho phép 100 MiB

Backend API cho phép tải file 100 MiB, Nginx để client_max_body_size 1m ở server và chưa ghi đè tại location /upload/.

**Yêu cầu:** lý giải tại sao backend có thể không nhận request, viết lại location có giới hạn phù hợp, rồi kiểm tra giới hạn của LB/CDN và backend. Chỉ tăng Nginx có đủ không?

### Tình huống D — Upload chậm và nhiều upstream

Hệ thống có ba backend upload. Client ở mạng di động gửi 200 MiB trong nhiều phút; operator đang cân nhắc proxy_request_buffering off.

**Yêu cầu:** so sánh tác động của on/off tới thời gian kết nối backend, temp storage và khả năng thử upstream khác khi lỗi. Khi off, backend cần xử lý upload bị cắt giữa chừng thế nào?

### Tình huống E — Tệp tạm làm đầy filesystem

Trong giờ cao điểm, log ghi nhiều dòng **a client request body is buffered to a temporary file**, tốc độ ghi disk tăng và cuối cùng xuất hiện **No space left on device**.

**Yêu cầu:** liệt kê những số liệu cần thu thập, cách tách temp storage khỏi dữ liệu quan trọng, lựa chọn giới hạn body/concurrency và quy trình giảm rủi ro. Vì sao không nên xóa bừa tệp tạm đang được Nginx sử dụng?

### Tình huống F — Streaming response không cập nhật ngay

Một endpoint SSE gửi sự kiện nhỏ mỗi giây, nhưng trình duyệt nhận nhiều sự kiện cùng lúc sau một khoảng chờ. Một người định đổi client_body_buffer_size và proxy_request_buffering.

**Yêu cầu:** giải thích vì sao hai chỉ thị trên không phải nơi đầu tiên để tìm lỗi của **response streaming**, nêu proxy_buffering và timeout ở hướng upstream → client cần kiểm tra.

### Câu hỏi tự kiểm tra

1. Sự khác biệt giữa **client_header_buffer_size** và **large_client_header_buffers** là gì?
2. Vì sao một header field 40 KiB có thể thất bại khi cấu hình **large_client_header_buffers 4 16k**?
3. **client_max_body_size** quyết định điều gì và thường tạo status nào khi vượt giới hạn?
4. Tại sao upload multipart có thể có Content-Length lớn hơn dung lượng file đính kèm?
5. **client_body_buffer_size** ảnh hưởng RAM và tệp tạm thế nào?
6. **client_body_temp_path** dùng cho request hay response?
7. Tại sao warning body được đệm vào tệp tạm không mặc định đồng nghĩa upload lỗi?
8. **proxy_request_buffering on** và **off** khác nhau ở thời điểm backend bắt đầu nhận body?
9. Tại sao khi request body đã bắt đầu chuyển đến upstream, Nginx khó retry sang upstream khác?
10. Có tình huống nào proxy_request_buffering off vẫn dẫn đến buffering, ví dụ liên quan tới HTTP/1.1 chunked không?
11. Vì sao **client_body_timeout** không phải tổng thời gian tối đa của một upload?
12. **proxy_buffering** khác **proxy_request_buffering** ở hướng dữ liệu nào?
13. Khi Nginx ghi 499 và client báo upload bị hủy, lỗi chắc chắn ở backend không?
14. Vì sao tăng buffer để tránh disk I/O cũng có thể tạo vấn đề RAM khi có nhiều request đồng thời?
15. Điều gì cần bảo đảm về quyền truy cập, dung lượng, log và vòng đời của thư mục tệp tạm?

**Kết luận:** để cấu hình Nginx nhận dữ liệu an toàn, cần tách rõ **header buffer** (đọc request line/header), **body limit** (cho phép body lớn đến đâu), **body buffer/temp file** (dữ liệu được giữ trong RAM hay trên filesystem) và **request buffering** (đợi đủ body hay chuyển dần đến upstream). Với web server/reverse proxy, hãy bắt đầu từ yêu cầu của backend và phân bố upload thật, cấu hình giới hạn theo location, kiểm soát thư mục tạm, kiểm thử on/off cùng backend đọc body thực sự, rồi đối chiếu log và tài nguyên trước khi triển khai rộng.
