# Phân biệt giới hạn tốc độ yêu cầu với giới hạn kết nối

Một API có thể bị quá tải theo hai cách khác nhau. Client có thể gửi một lượng lớn request trong thời gian ngắn, dù mỗi request xử lý rất nhanh; hoặc chỉ gửi vài request nhưng mỗi request giữ tài nguyên lâu, khiến nhiều request cùng tồn tại và chiếm hết năng lực xử lý. Nginx cung cấp hai cơ chế tương ứng: **giới hạn tốc độ yêu cầu** bằng module **limit_req** và **giới hạn số request đồng thời** bằng module **limit_conn**.

Hai cơ chế cùng giúp bảo vệ backend nhưng đo hai đại lượng khác nhau. **limit_req** kiểm soát tốc độ request theo một khóa nhận diện; **limit_conn** giới hạn số request đang được xử lý đồng thời theo khóa đó. Hiểu rõ khác biệt giúp chọn đúng chính sách và tránh cấu hình khiến người dùng hợp lệ bị từ chối.

## 1. Hai loại giới hạn giải quyết hai vấn đề khác nhau

| Tiêu chí | Giới hạn tốc độ yêu cầu (limit_req) | Giới hạn kết nối (limit_conn) |
|---|---|---|
| Đại lượng được kiểm soát | Số request theo thời gian | Số request đang được xử lý đồng thời |
| Câu hỏi cần trả lời | Một client được gửi bao nhiêu request trong một khoảng thời gian? | Một client có thể giữ bao nhiêu request đang hoạt động cùng lúc? |
| Cơ chế Nginx | Leaky bucket, có thể trì hoãn hoặc từ chối request vượt ngưỡng | Đếm số request đang được xử lý theo khóa |
| Phù hợp với | API có giới hạn quota, endpoint đăng nhập, tìm kiếm, gửi OTP | Endpoint xử lý lâu, tải tệp, truy vấn nặng, stream hoặc request chờ backend |
| Ví dụ chính sách | Trung bình 5 request/giây, cho phép burst ngắn | Tối đa 20 request đồng thời trên mỗi địa chỉ client |
| Không trực tiếp giới hạn | Số request đang chạy cùng lúc | Tổng số request trong một giây hoặc một phút |

Hãy hình dung hai tình huống:

- Một client gửi 100 request rất nhanh, mỗi request chỉ mất vài mili giây. Các request hoàn tất nhanh nên số request đồng thời có thể thấp, nhưng tốc độ gửi rất cao. **limit_req** phù hợp để kiểm soát tình huống này.
- Một client chỉ gửi 3 request, nhưng mỗi request mất 30 giây để hoàn tất. Tốc độ gửi không cao, song các request giữ tài nguyên lâu. **limit_conn** có thể giới hạn số request cùng tồn tại.

Một hệ thống có thể cần cả hai. Giới hạn tốc độ ngăn client gửi request quá dồn dập; giới hạn đồng thời ngăn quá nhiều công việc kéo dài cùng chiếm tài nguyên.

## 2. Giới hạn tốc độ yêu cầu với limit_req

### 2.1. Leaky bucket và tốc độ trung bình

Nginx dùng thuật toán **leaky bucket** để theo dõi lượng request vượt quá tốc độ đã đặt. Có thể hình dung một chiếc bình nhận request ở đầu vào và cho request đi qua theo tốc độ ổn định. Nếu request đến dồn dập, phần vượt ngưỡng được tích lũy trong giới hạn burst; khi vượt khả năng cho phép, Nginx từ chối request.

Khai báo vùng trạng thái bằng **limit_req_zone** trong khối **http**:

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=api_rate:10m rate=5r/s;
}
~~~

Ý nghĩa:

- **$binary_remote_addr** là khóa nhận diện client dựa trên địa chỉ IP ở dạng nhị phân.
- **zone=api_rate:10m** tạo vùng bộ nhớ chia sẻ tên api_rate, dung lượng 10 MB để lưu trạng thái của các khóa.
- **rate=5r/s** đặt tốc độ trung bình là 5 request mỗi giây cho mỗi khóa.

Vùng trạng thái được các worker process của **cùng một Nginx instance** dùng chung. Nhờ vậy, nhiều worker vẫn tính giới hạn trên cùng trạng thái. Nếu hệ thống có nhiều Nginx instance độc lập, mỗi instance có vùng trạng thái riêng; chính sách này không tự tạo ra quota toàn cụm.

Áp dụng vùng đã khai báo bằng **limit_req** trong **server** hoặc **location**:

~~~nginx
location /api/ {
    limit_req zone=api_rate;
    proxy_pass http://api_backend;
}
~~~

Khi không khai báo **burst**, request vượt tốc độ được phép có thể bị từ chối ngay. Để chấp nhận những đợt tăng tải ngắn, có thể dùng **burst**.

### 2.2. burst, nodelay và delay

Ví dụ:

~~~nginx
location /api/ {
    limit_req zone=api_rate burst=10;
    proxy_pass http://api_backend;
}
~~~

Với **burst=10**, Nginx cho phép tối đa 10 request vượt nhịp trung bình được giữ trong phần burst. Khi không có **nodelay**, các request vượt tốc độ được trì hoãn để điều tiết nhịp xử lý. Client có thể phải chờ trước khi request được chuyển tiếp tới phần xử lý tiếp theo.

Nếu dùng:

~~~nginx
limit_req zone=api_rate burst=10 nodelay;
~~~

các request nằm trong phần burst được xử lý ngay thay vì chờ theo nhịp rò của bucket. Phần burst vẫn có giới hạn; khi vượt ngưỡng cho phép, request tiếp tục bị từ chối. **nodelay** không xóa bỏ rate limit và không biến giới hạn thành vô hạn.

Từ các phiên bản Nginx hỗ trợ tham số **delay**, có thể chọn một ngưỡng trước khi bắt đầu trì hoãn:

~~~nginx
limit_req zone=api_rate burst=10 delay=5;
~~~

Với ví dụ này, phần vượt ngưỡng trung bình nhưng nằm trong 5 vị trí đầu của burst được xử lý không trì hoãn; phần vượt quá ngưỡng đó nhưng vẫn nằm trong burst sẽ bị trì hoãn. Cách này tạo vùng đệm cho một đợt request nhỏ và làm chậm phần tăng tải lớn hơn trước khi từ chối.

Chọn cách xử lý theo đặc tính client:

- Dùng **burst** có trì hoãn nếu client có thể chờ và cần làm phẳng đợt request dồn.
- Dùng **burst** cùng **nodelay** nếu cần chấp nhận nhanh một đợt request ngắn, đồng thời vẫn muốn giới hạn tổng phần vượt.
- Dùng burst nhỏ hoặc không dùng burst cho endpoint nhạy cảm với lạm dụng, sau khi đã kiểm thử ảnh hưởng tới client hợp lệ.

Không có một giá trị burst phù hợp cho mọi API. Hãy dựa trên request pattern thực tế, độ trễ backend và hành vi retry của client.

### 2.3. Chọn khóa giới hạn

Khóa quyết định request nào được tính chung một hạn mức. Các lựa chọn thường gặp:

- **Theo IP client:** **$binary_remote_addr** phù hợp khi muốn áp dụng giới hạn cơ bản cho từng địa chỉ IP.
- **Theo người dùng đã xác thực:** dùng một định danh đã được xác thực và chuẩn hóa bởi ứng dụng hoặc lớp xác thực đáng tin cậy.
- **Theo nhóm endpoint:** khai báo các zone riêng cho API công khai, đăng nhập, tìm kiếm hoặc endpoint tốn tài nguyên.

Nếu nhiều người dùng truy cập Internet qua cùng NAT, proxy doanh nghiệp hoặc mạng di động, giới hạn theo IP có thể khiến họ dùng chung một hạn mức. Ngược lại, nếu client có thể đổi IP dễ dàng, giới hạn theo IP đơn thuần không đảm bảo một người dùng chỉ có một quota.

Không nên mặc định dùng một header do client tự gửi, chẳng hạn **X-User-ID** hoặc **X-API-Key**, làm khóa tin cậy. Client có thể tự đặt giá trị đó. Chỉ dùng danh tính khi nó đã được xác thực, kiểm tra và chuẩn hóa bởi một lớp đáng tin cậy. Với hệ thống cần quota theo tài khoản hoặc API key, cần thiết kế luồng xác thực và rate limit thống nhất.

Nếu Nginx đứng sau load balancer hoặc CDN, **$binary_remote_addr** có thể chỉ là địa chỉ của proxy trung gian. Chỉ cấu hình module Real IP với dải địa chỉ của proxy đáng tin cậy; không tin mọi giá trị **X-Forwarded-For** từ Internet. Ví dụ minh họa khi proxy phía trước dùng dải mạng đã xác minh:

~~~nginx
http {
    set_real_ip_from 192.0.2.0/24;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr zone=api_rate:10m rate=5r/s;
}
~~~

Dải **192.0.2.0/24** là dải dành cho tài liệu minh họa, phải thay bằng CIDR thực tế của proxy tin cậy. Nếu chưa xác định được chuỗi proxy và địa chỉ client thực, hãy kiểm tra luồng mạng trước khi bật giới hạn theo IP.

## 3. Giới hạn request đồng thời với limit_conn

### 3.1. Nginx đếm điều gì?

Khai báo vùng trạng thái bằng **limit_conn_zone** trong khối **http**:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=api_concurrent:10m;
}
~~~

Áp dụng giới hạn trong location:

~~~nginx
location /api/ {
    limit_conn api_concurrent 20;
    proxy_pass http://api_backend;
}
~~~

Ví dụ này giới hạn tối đa 20 request đang được xử lý đồng thời cho mỗi khóa IP trong vùng **api_concurrent**.

Cần hiểu chính xác cách Nginx đếm:

- Một request chỉ được tính sau khi Nginx đã đọc xong header request và đang xử lý request đó.
- Kết nối keepalive đang rảnh, chờ client gửi request tiếp theo, không được tính là request đang hoạt động.
- Kết nối TCP đã mở nhưng client chưa gửi đủ header request không được tính vào giới hạn này.
- Với HTTP/2 và HTTP/3, mỗi request đồng thời trên một stream được tính như một kết nối riêng cho mục đích của module **limit_conn**.

Do đó, **limit_conn** là giới hạn số request đang được xử lý theo khóa, không phải công tắc giới hạn mọi socket TCP đang mở. Một client dùng một kết nối HTTP/2 có thể mở nhiều stream đồng thời và các stream đó được tính riêng.

### 3.2. Khi nào giới hạn đồng thời hữu ích?

**limit_conn** phù hợp với endpoint có thời gian xử lý dài hoặc giữ tài nguyên trong suốt request:

- Tải lên hoặc tải xuống tệp lớn.
- API tạo báo cáo, truy vấn dữ liệu lớn hoặc xử lý tác vụ lâu.
- Endpoint stream dữ liệu hoặc giữ response mở.
- Backend có giới hạn số tác vụ đồng thời hoặc pool kết nối nhỏ.

Ví dụ, nếu một người dùng gửi 50 request cùng lúc tới API tạo báo cáo, mỗi request mất 20 giây, giới hạn đồng thời có thể giữ số request đang chạy trong một ngưỡng phù hợp với năng lực backend.

Tuy nhiên, **limit_conn** không thay thế timeout. Client có thể mở kết nối nhưng gửi header rất chậm; vì request chưa được tính, cần kết hợp các timeout phù hợp như **client_header_timeout** và **client_body_timeout**. **keepalive_timeout** quản lý thời gian chờ của kết nối keepalive; **client_max_body_size** giới hạn kích thước body. Mỗi directive giải quyết một khía cạnh riêng.

## 4. Kết hợp giới hạn tốc độ và giới hạn đồng thời

Một API thường cần cả hai cơ chế. Ví dụ dưới đây:

~~~nginx
http {
    limit_req_zone  $binary_remote_addr zone=api_rate:10m rate=5r/s;
    limit_conn_zone $binary_remote_addr zone=api_concurrent:10m;

    log_format rate_audit
        '$remote_addr "$request" status=$status '
        'limit_req=$limit_req_status '
        'limit_conn=$limit_conn_status '
        'request_time=$request_time';

    upstream api_backend {
        server 127.0.0.1:3000;
    }

    server {
        listen 443 ssl;
        server_name api.example.com;

        limit_req_status 429;
        limit_conn_status 429;

        location /api/ {
            limit_req zone=api_rate burst=10 nodelay;
            limit_conn api_concurrent 20;

            proxy_pass http://api_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
~~~

Trong cấu hình:

- **limit_req_zone** đặt tốc độ trung bình 5 request/giây cho mỗi IP.
- **burst=10 nodelay** cho phép một đợt tăng ngắn trong giới hạn burst mà không trì hoãn các request đó.
- **limit_conn_zone** lưu số request đang hoạt động theo cùng khóa IP.
- **limit_conn ... 20** giới hạn tối đa 20 request đồng thời cho mỗi IP.
- Hai directive status đặt response từ chối là HTTP 429 Too Many Requests.
- Các biến trạng thái được ghi vào access log để phân tích request đã qua, bị trì hoãn hoặc bị từ chối.

Đây là cấu hình minh họa. Cần điều chỉnh tốc độ, burst, số request đồng thời, chứng chỉ TLS, upstream và cách nhận diện client theo tải thực tế. Không sao chép nguyên các con số này vào production khi chưa đo và thử nghiệm.

### 4.1. Vì sao dùng HTTP 429?

Mặc định, Nginx trả HTTP 503 cho request bị giới hạn bởi hai module này. Có thể thay đổi bằng:

~~~nginx
limit_req_status 429;
limit_conn_status 429;
~~~

429 biểu thị client gửi quá nhiều request trong một khoảng thời gian hoặc vượt chính sách giới hạn. Client nên xử lý response này theo chính sách retry có backoff và jitter; retry liên tục ngay lập tức có thể làm tình trạng quá tải nặng hơn.

Nginx không tự tính một giá trị **Retry-After** chính xác cho mọi chính sách limit. Nếu muốn phát header đó, cần xác định rõ thời gian chờ dựa trên chính sách và cách client retry; không nên đặt một con số cố định khiến client hiểu sai.

## 5. Quan sát và thử nghiệm chính sách

### 5.1. Ghi trạng thái giới hạn vào access log

Có thể ghi trạng thái của hai module:

~~~nginx
log_format rate_audit
    '$time_iso8601 '
    'client=$remote_addr '
    'request="$request" '
    'status=$status '
    'limit_req=$limit_req_status '
    'limit_conn=$limit_conn_status '
    'rt=$request_time';

access_log /var/log/nginx/rate_audit.log rate_audit;
~~~

Các giá trị thường gặp:

| Biến | Giá trị | Ý nghĩa |
|---|---|---|
| **$limit_req_status** | **PASSED** | Request không vượt giới hạn |
| **$limit_req_status** | **DELAYED** | Request được trì hoãn do rate limit |
| **$limit_req_status** | **REJECTED** | Request bị từ chối |
| **$limit_req_status** | **DELAYED_DRY_RUN** | Đáng lẽ bị trì hoãn trong chế độ thử |
| **$limit_req_status** | **REJECTED_DRY_RUN** | Đáng lẽ bị từ chối trong chế độ thử |
| **$limit_conn_status** | **PASSED** | Request không vượt giới hạn đồng thời |
| **$limit_conn_status** | **REJECTED** | Request bị từ chối do giới hạn đồng thời |
| **$limit_conn_status** | **REJECTED_DRY_RUN** | Đáng lẽ bị từ chối trong chế độ thử |

Các biến trạng thái này có trong những phiên bản Nginx hỗ trợ tương ứng; hãy kiểm tra phiên bản đang cài trước khi thêm vào log format. Log cũng nên được bảo vệ quyền truy cập và thời gian lưu giữ vì có thể chứa IP, URL và dữ liệu vận hành.

### 5.2. Chạy thử ở chế độ dry-run

Trước khi từ chối request thật, có thể dùng chế độ dry-run nếu phiên bản Nginx hỗ trợ (từ 1.17.1):

~~~nginx
location /api/ {
    limit_req_dry_run on;
    limit_conn_dry_run on;

    limit_req zone=api_rate burst=10 nodelay;
    limit_conn api_concurrent 20;

    proxy_pass http://api_backend;
}
~~~

Dry-run ghi nhận request đáng lẽ bị trì hoãn hoặc từ chối nhưng không thực hiện hành động giới hạn tương ứng. Nhờ vậy, đội vận hành có thể quan sát tỷ lệ request bị ảnh hưởng trước khi bật enforce.

Trong giai đoạn thử nghiệm:

1. Thu thập access log và trạng thái **limit_req**/**limit_conn**.
2. Xác định nhóm client, endpoint và thời điểm có nhiều request bị đánh dấu.
3. Đối chiếu với lưu lượng hợp lệ, lịch tác vụ, retry của ứng dụng và tải backend.
4. Điều chỉnh khóa, tốc độ, burst và giới hạn đồng thời.
5. Khi kết quả phù hợp với mục tiêu, tắt dry-run và theo dõi response 429 cùng tỷ lệ lỗi nghiệp vụ.

Dry-run không chứng minh mọi client đều được bảo vệ; nó chỉ giúp quan sát tác động của chính sách trên traffic thử nghiệm. Hãy kiểm thử với workload đại diện trước khi enforce.

### 5.3. Đo bằng tải đồng thời

Có thể dùng công cụ tạo tải như **wrk** hoặc **hey** trên staging. Ví dụ:

~~~bash
wrk -t2 -c30 -d30s --latency https://api.example.com/api/test
~~~

Lệnh tạo tải bằng 2 thread và 30 kết nối đồng thời trong 30 giây. Quan sát latency, throughput và access log để xác định request được thông qua, trì hoãn hay từ chối. Công cụ và tham số cần giữ giống nhau khi so sánh các chính sách.

Để đánh giá **limit_conn**, chọn endpoint thử nghiệm có thời gian xử lý đủ dài để tạo nhiều request cùng tồn tại. Để đánh giá **limit_req**, tạo một đợt request dồn và kiểm tra số request bị trì hoãn/từ chối. Một bài benchmark duy nhất có thể không tách bạch được hai cơ chế nếu endpoint phản hồi quá nhanh hoặc tải đầu vào không được kiểm soát.

Chỉ chạy thử tải lớn trên môi trường được phép, tốt nhất là staging có backend và giới hạn tài nguyên gần production. Không tạo benchmark tùy tiện trên endpoint đang phục vụ người dùng.

## 6. Chọn chính sách theo loại endpoint

| Endpoint | Rủi ro chính | Chính sách cần cân nhắc |
|---|---|---|
| Đăng nhập | Thử mật khẩu hoặc gửi request lặp | **limit_req** chặt theo IP và/hoặc danh tính đã xác thực; kết hợp cơ chế chống brute force ở tầng ứng dụng |
| Gửi OTP/email | Gửi yêu cầu dồn dập gây chi phí hoặc làm phiền người dùng | **limit_req** theo tài khoản/đích gửi đã xác minh; quota nghiệp vụ ở backend |
| Tìm kiếm | Nhiều truy vấn liên tiếp làm tăng tải DB | **limit_req**; **limit_conn** nếu truy vấn dài và có nhiều request chạy cùng lúc |
| Tạo báo cáo | Mỗi request chiếm CPU/DB trong thời gian dài | **limit_conn** để giới hạn số tác vụ đồng thời; thêm quota hoặc hàng đợi ở ứng dụng |
| Upload | Request giữ kết nối lâu và chiếm băng thông/disk | **limit_conn**, timeout và **client_max_body_size**; có thể cần giới hạn tốc độ riêng |
| WebSocket hoặc stream | Kết nối sống lâu, chiếm tài nguyên | Đánh giá giới hạn đồng thời và timeout theo vòng đời kết nối; kiểm tra kỹ cách client được tính |
| Tài nguyên tĩnh | Nhiều request ngắn, thường được cache | Chỉ áp rate limit khi có nhu cầu; ưu tiên cache/CDN và chính sách phù hợp |

Không nên dùng một chính sách duy nhất cho mọi endpoint. Đăng nhập, gửi OTP và tạo báo cáo có chi phí và tác động khác nhau. Có thể tạo các zone riêng cho từng nhóm, mỗi zone có tốc độ và burst riêng.

## 7. Những nhầm lẫn và giới hạn cần biết

### 7.1. limit_conn không đếm mọi socket đang mở

Một kết nối TCP idle dùng keepalive không đồng nghĩa với một request đang xử lý. Các client mở socket nhưng chưa gửi xong header cũng chưa được tính. Nếu mục tiêu là giới hạn số file descriptor hoặc socket của toàn máy, cần xem các giới hạn hệ điều hành và cấu hình worker; **limit_conn** không thay thế chúng.

### 7.2. Rate limit theo IP có thể không công bằng

Nhiều người dùng có thể chia sẻ một IP công cộng qua NAT. Ngược lại, bot có thể phân tán request qua nhiều IP. Vì vậy, giới hạn theo IP hữu ích như một lớp cơ bản nhưng không phải định danh người dùng hoàn hảo. Với quota tài khoản, cần một danh tính đã xác thực và một nơi quản lý quota đáng tin cậy.

### 7.3. Vùng trạng thái không tự đồng bộ giữa nhiều Nginx instance

Shared memory zone được chia sẻ giữa worker process của cùng một instance. Nếu có 4 instance độc lập cùng áp dụng 5 request/giây cho một IP, client có thể nhận được hạn mức hiệu dụng lớn hơn khi request được phân phối qua nhiều instance. Nếu cần quota toàn cụm hoặc quota tài khoản nhất quán, hãy dùng API gateway hoặc dịch vụ rate limit tập trung có trạng thái dùng chung.

### 7.4. Rate limit không thay thế bảo vệ DDoS

Rate limit ở Nginx giúp kiểm soát traffic HTTP đã đến được lớp xử lý này. Nó không tự hấp thụ được mọi cuộc tấn công phân tán ở tầng mạng hoặc lưu lượng vượt năng lực đường truyền. Hệ thống Internet-facing có thể cần CDN, WAF, dịch vụ chống DDoS, firewall và giới hạn ở nhiều tầng.

### 7.5. Phân biệt với các directive giới hạn khác

| Directive | Kiểm soát | Khác với hai module đang học |
|---|---|---|
| **limit_rate** | Tốc độ truyền response tới một client | Giới hạn băng thông truyền dữ liệu, không phải số request/giây |
| **client_max_body_size** | Kích thước tối đa của request body | Giới hạn kích thước upload, không phải tốc độ hoặc đồng thời |
| **client_header_timeout** | Thời gian chờ đọc header request | Giảm nguy cơ client gửi header quá chậm |
| **client_body_timeout** | Thời gian chờ giữa các lần đọc body | Kiểm soát khoảng chờ khi client gửi body |
| **keepalive_timeout** | Thời gian giữ kết nối keepalive idle | Quản lý thời gian chờ của kết nối rảnh |
| **worker_connections** | Số kết nối đồng thời tối đa mà một worker có thể mở | Giới hạn năng lực kết nối ở cấp worker, không phải quota theo client |

Một request có thể bị từ chối bởi nhiều lớp chính sách. Hãy dùng log và status code để xác định lớp nào đang tác động; tránh tăng mọi giới hạn cùng lúc khi chưa tìm được nút thắt.

## 8. Bài thực hành: bảo vệ API bằng hai loại giới hạn

**Tình huống:** Một API có endpoint /api/search nhận nhiều request ngắn và endpoint /api/report tạo báo cáo mất nhiều giây. Backend có năng lực xử lý giới hạn. Mục tiêu là kiểm soát tốc độ tìm kiếm và số báo cáo chạy đồng thời trên mỗi IP client.

**Thực hiện:**

1. Xác nhận Nginx nhận đúng địa chỉ client. Nếu có CDN/load balancer phía trước, kiểm tra cấu hình Real IP và chỉ tin proxy đã xác minh.
2. Khai báo zone rate cho tìm kiếm và zone đồng thời cho báo cáo trong khối **http**.
3. Đặt tốc độ tìm kiếm ban đầu dựa trên traffic hợp lệ; chọn burst đủ cho hành vi giao diện bình thường.
4. Đặt giới hạn request đồng thời cho báo cáo theo khả năng CPU, DB và worker của backend.
5. Bật **limit_req_dry_run** và **limit_conn_dry_run** trên môi trường thử nghiệm; ghi **$limit_req_status** và **$limit_conn_status**.
6. Tạo tải đại diện cho cả request ngắn và request kéo dài. Kiểm tra latency, throughput, số request bị đánh dấu, CPU, bộ nhớ và tải backend.
7. Điều chỉnh khóa, rate, burst và concurrency. Xác minh người dùng sau NAT không bị giới hạn quá mức và client có retry theo backoff.
8. Chuyển sang enforce với status 429, theo dõi log và phản hồi người dùng. Có phương án rollback nếu request hợp lệ bị từ chối ngoài dự kiến.

Ví dụ cấu hình minh họa:

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=search_rate:10m rate=8r/s;
    limit_conn_zone $binary_remote_addr zone=report_concurrent:10m;

    server {
        listen 443 ssl;
        server_name api.example.com;

        limit_req_status 429;
        limit_conn_status 429;

        location /api/search {
            limit_req zone=search_rate burst=12 delay=4;
            proxy_pass http://api_backend;
        }

        location /api/report {
            limit_conn report_concurrent 3;
            proxy_pass http://api_backend;
        }
    }
}
~~~

Trong ví dụ, endpoint tìm kiếm được điều tiết theo tốc độ trung bình 8 request/giây với burst 12; endpoint báo cáo cho phép tối đa 3 request đang xử lý đồng thời trên mỗi IP. Các con số chỉ để minh họa cách tách chính sách. Hãy đo tải thực tế để chọn giá trị phù hợp và cân nhắc quota theo tài khoản nếu IP không phản ánh đúng người dùng.

**Tiêu chí hoàn thành:**

- Giải thích được request rate và concurrency là hai đại lượng khác nhau.
- Zone được khai báo ở **http**, chính sách được áp dụng đúng location.
- Địa chỉ client được xác định từ nguồn đáng tin cậy.
- Log phân biệt được request passed, delayed và rejected.
- Chính sách không làm gián đoạn workload hợp lệ trong kịch bản đã kiểm thử.
- Có kế hoạch theo dõi, điều chỉnh và rollback.

## 9. Câu hỏi tự kiểm tra

1. Vì sao một client có thể vượt rate limit nhưng vẫn không vượt concurrency limit?
2. Một client gửi 3 request, mỗi request xử lý trong 30 giây. Cơ chế nào giúp giới hạn số request cùng tồn tại?
3. **burst=10 nodelay** khác **burst=10** như thế nào?
4. Vì sao **limit_conn** không thể thay thế **client_header_timeout**?
5. Điều gì xảy ra nếu Nginx đứng sau CDN nhưng rate limit vẫn dùng địa chỉ IP của CDN?
6. Vì sao shared memory zone không đảm bảo quota toàn cụm khi có nhiều Nginx instance?
7. Khi nào nên dùng quota theo tài khoản thay vì chỉ theo IP?

Khi thiết kế chính sách, hãy bắt đầu từ hành vi của từng endpoint và năng lực backend. Dùng **limit_req** để điều tiết số request theo thời gian, dùng **limit_conn** để giới hạn số request đang hoạt động, rồi quan sát bằng log và thử nghiệm trước khi enforce. Chọn khóa nhận diện đáng tin cậy và đặt ngưỡng dựa trên traffic hợp lệ sẽ giúp bảo vệ backend mà vẫn giữ trải nghiệm ổn định cho người dùng.
