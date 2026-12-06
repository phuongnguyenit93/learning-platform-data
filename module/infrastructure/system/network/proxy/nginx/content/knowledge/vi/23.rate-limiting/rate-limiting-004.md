# Ý nghĩa của rate, burst, delay và nodelay

## 1. Vì sao cần giới hạn tốc độ request?

Một reverse proxy thường tiếp nhận traffic từ nhiều client rồi chuyển request tới một số backend. Nếu một client gửi request quá nhanh, một đợt retry đồng loạt hoặc một bot tạo burst lớn, backend có thể bị chiếm hết worker, connection và CPU. Hậu quả là latency tăng, request hợp lệ bị timeout và dịch vụ khó phục hồi.

Nginx cung cấp module `ngx_http_limit_req_module` để giới hạn tốc độ xử lý request theo một khóa (key), thường là địa chỉ IP client. Module sử dụng thuật toán **leaky bucket**: mỗi request làm tăng lượng request dư (excess) của key; lượng dư giảm dần theo thời gian theo tốc độ đã cấu hình. Khi lượng dư nằm trong ngưỡng cho phép, request được xử lý ngay, được trì hoãn hoặc bị từ chối tùy cấu hình.

Bốn tham số `rate`, `burst`, `delay` và `nodelay` phối hợp để quyết định:

- Tốc độ xử lý bình quân mà Nginx hướng tới.
- Số request đến dồn dập có thể được chấp nhận ngoài tốc độ đó.
- Bao nhiêu request dư được đi qua ngay.
- Bao nhiêu request dư phải chờ để làm phẳng traffic.

Trong module **NETWORK_PROXY_NGINX**, người học cần hiểu các tham số này để bảo vệ API, endpoint đăng nhập, tìm kiếm và backend trước traffic đột biến. Cấu hình đúng phải cân bằng giữa bảo vệ backend và độ trễ mà client cảm nhận.

**Mục tiêu học tập:** sau bài này, người học có thể khai báo `limit_req_zone`, gắn `limit_req` vào location/server, giải thích `rate`, `burst`, `delay`, `nodelay`, dự đoán request được pass/delay/reject, bật dry run để quan sát và đọc trạng thái trong access log.

## 2. Mô hình leaky bucket của Nginx

### 2.1. Ý tưởng

Hãy hình dung mỗi key có một chiếc xô chứa lượng request dư:

- Request đến làm lượng dư tăng.
- Theo thời gian, xô rò dần với tốc độ được xác định bởi `rate`.
- Nếu lượng dư không vượt ngưỡng `burst`, Nginx có thể nhận request.
- Nếu lượng dư vượt ngưỡng `delay`, Nginx trì hoãn request để làm phẳng tốc độ.
- Nếu lượng dư vượt ngưỡng `burst`, Nginx từ chối request.

~~~mermaid
flowchart TD
    A["Request đến"] --> B["Tìm trạng thái theo key"]
    B --> C["Giảm excess theo thời gian đã trôi qua"]
    C --> D["Tính excess sau khi thêm request mới"]
    D --> E{"excess > burst?"}
    E -->|Có| R["REJECTED"]
    E -->|Không| F{"excess > delay?"}
    F -->|Có| G["DELAYED"]
    F -->|Không| P["PASSED ngay"]
    G --> H["Chờ theo rate rồi chuyển tiếp"]
    P --> U["Xử lý request"]
    H --> U
~~~

Đây là mô hình khái niệm. Nginx cập nhật lượng dư theo thời gian ở độ phân giải mili giây; `burst` và `delay` là các ngưỡng cố định, không phải bộ đếm tự đặt lại vào đầu mỗi giây.

### 2.2. Không phải fixed window

`rate=10r/s` không có nghĩa Nginx chia thời gian thành từng ô một giây rồi cho đúng 10 request trong mỗi ô. Thuật toán leaky bucket theo dõi excess liên tục theo thời gian.

Vì vậy, một client có thể gửi một nhóm request nhanh trong giới hạn `burst`, sau đó phải chờ hoặc bị từ chối tùy chính sách. Khi client ngừng gửi, excess giảm dần và khả năng tiếp nhận burst được phục hồi.

### 2.3. Trạng thái được lưu theo key

Nginx lưu trạng thái của mỗi key trong vùng nhớ chia sẻ do `limit_req_zone` khai báo. Các worker của cùng một Nginx instance dùng chung vùng này, nhờ đó giới hạn không bị tách thành một bộ đếm riêng cho từng worker.

Nếu dùng nhiều máy Nginx độc lập, mỗi máy có vùng nhớ riêng. Giới hạn theo IP khi đó được áp dụng riêng trên từng máy, trừ khi có cơ chế đồng bộ/phân phối trạng thái phù hợp ở tầng triển khai.

## 3. Khai báo rate và key bằng limit_req_zone

### 3.1. Cấu hình cơ bản

`limit_req_zone` được khai báo trong context `http`:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:20m
        rate=10r/s;
}
~~~

| Thành phần | Ý nghĩa |
| --- | --- |
| `$binary_remote_addr` | Khóa nhận diện client theo địa chỉ IP ở dạng nhị phân |
| `zone=per_ip:20m` | Vùng nhớ chia sẻ tên `per_ip`, kích thước 20 MB |
| `rate=10r/s` | Tốc độ xử lý mục tiêu 10 request/giây cho mỗi key |

Với cấu hình này, mỗi địa chỉ IP có trạng thái riêng. Nhiều request từ cùng IP cùng tiêu thụ một hạn mức, kể cả khi chúng đi tới nhiều URI dùng chung zone.

### 3.2. Đơn vị rate

Rate được khai báo theo request/giây (`r/s`) hoặc request/phút (`r/m`):

~~~nginx
limit_req_zone $binary_remote_addr zone=fast:10m rate=10r/s;
limit_req_zone $binary_remote_addr zone=slow:10m rate=30r/m;
~~~

`30r/m` tương đương trung bình 0,5 request/giây. Dùng `r/m` khi cần biểu diễn tốc độ nhỏ hơn một request mỗi giây.

Rate là tốc độ làm giảm excess và điều tiết request, không phải cam kết latency hay thông lượng backend. Backend vẫn có thể xử lý chậm hơn rate nếu CPU, database hoặc dependency bị nghẽn.

### 3.3. Vì sao thường dùng binary_remote_addr?

`$binary_remote_addr` lưu địa chỉ IPv4 bằng 4 byte và IPv6 bằng 16 byte. Dùng dạng nhị phân giúp tiết kiệm bộ nhớ so với chuỗi địa chỉ.

Mỗi key còn cần metadata trạng thái trong shared memory. Vì vậy kích thước zone phải tính theo số lượng client/key có thể hoạt động, không chỉ theo tốc độ request.

### 3.4. Key rỗng

Request có giá trị key rỗng không được tính vào zone. Điều này có thể dùng có chủ đích khi muốn bỏ qua giới hạn cho một nhóm request, nhưng phải bảo đảm key rỗng chỉ xuất hiện ở đúng trường hợp được phép.

Không dùng một header do client tự gửi làm danh tính tin cậy nếu header đó có thể bị giả mạo. Nếu rate limit theo API key hoặc user ID, giá trị key phải được xác thực/chuẩn hóa ở tầng đáng tin cậy trước khi Nginx dùng nó.

## 4. Ý nghĩa của rate

`rate` quy định tốc độ mà excess được làm giảm và request được điều tiết cho mỗi key.

Ví dụ:

~~~nginx
limit_req_zone $binary_remote_addr zone=api:20m rate=5r/s;
~~~

Với mỗi IP, Nginx hướng tới tốc độ xử lý bình quân 5 request/giây. Nếu request đến đều ở tốc độ này, thông thường chúng được xử lý mà không cần trì hoãn đáng kể. Nếu request đến nhanh hơn, excess tích lũy; `burst` và `delay` quyết định cách xử lý lượng dư đó.

### 4.1. Rate thấp và rate cao

| Rate | Trường hợp thường gặp | Điều cần cân nhắc |
| --- | --- | --- |
| `1r/s` | Đăng nhập, gửi OTP, thao tác nhạy cảm | Người dùng hợp lệ có thể thao tác nhanh nhiều lần; cần burst nhỏ và phản hồi rõ |
| `5r/s` | API thông thường có chi phí xử lý vừa phải | Cần xem request mix và số người dùng chung NAT |
| `30r/m` | Endpoint hiếm khi cần gọi | Phải cân nhắc retry và thời gian chờ của client |
| `100r/s` | API đọc nhẹ hoặc tài nguyên tĩnh qua proxy | Cần dựa vào capacity đo được của backend |

Đây chỉ là ví dụ minh họa, không phải giá trị mặc định cho production. Rate phù hợp phải xuất phát từ tải backend, mức sử dụng hợp lệ, phân phối người dùng và SLA.

### 4.2. Per-IP không đồng nghĩa per-user

Nhiều người dùng có thể chia sẻ một IP công cộng qua NAT, mạng doanh nghiệp hoặc nhà mạng di động. Giới hạn per-IP quá thấp có thể khiến người dùng hợp lệ ảnh hưởng lẫn nhau.

Ngược lại, một client có thể đổi IP hoặc phân tán request qua nhiều IP để né giới hạn. Với API có xác thực, có thể cần kết hợp giới hạn theo IP và theo danh tính đã xác thực.

## 5. Ý nghĩa của burst

`burst` xác định số request dư tối đa mà Nginx chấp nhận vượt lên trên tốc độ `rate` trong trạng thái bucket hiện tại.

Ví dụ:

~~~nginx
limit_req_zone $binary_remote_addr zone=api:20m rate=5r/s;

server {
    location /api/ {
        limit_req zone=api burst=10;
    }
}
~~~

`rate=5r/s` đặt tốc độ điều tiết 5 request/giây. `burst=10` cho phép tối đa 10 request dư được giữ trong trạng thái bucket. Các request dư này có thể bị trì hoãn để được xử lý theo tốc độ cấu hình. Khi excess vượt `burst`, request mới bị từ chối.

### 5.1. Burst không phải quota theo cửa sổ thời gian

`burst=10` không có nghĩa client luôn được gửi thêm đúng 10 request trong mỗi giây. Burst là dung lượng excess của bucket, được giải phóng dần theo rate khi thời gian trôi qua.

Nếu client vừa tiêu thụ hết burst, gửi thêm request ngay lập tức có thể bị từ chối. Nếu client chờ đủ lâu để excess giảm, dung lượng burst sẽ dần phục hồi.

### 5.2. Burst lớn và nhỏ

| Cấu hình | Tác động |
| --- | --- |
| Burst nhỏ | Chặn burst nhanh, bảo vệ backend chặt hơn nhưng dễ từ chối traffic hợp lệ tăng đột ngột |
| Burst lớn | Hấp thụ đợt traffic dồn dập tốt hơn nhưng có thể tạo nhiều request chờ và tăng latency |

Burst lớn không làm tăng năng lực xử lý bền vững của backend. Nó chỉ hấp thụ dao động ngắn hạn. Nếu traffic vượt rate trong thời gian dài, hàng đợi vẫn bị lấp đầy và request mới bị từ chối.

## 6. Ý nghĩa của delay

`delay` đặt ngưỡng mềm bên trong `burst`: số request dư tối đa được xử lý ngay trước khi Nginx bắt đầu trì hoãn request.

Ví dụ:

~~~nginx
limit_req_zone $binary_remote_addr zone=api:20m rate=5r/s;

location /api/ {
    limit_req zone=api burst=20 delay=5;
}
~~~

Trong ví dụ này, tốc độ điều tiết là 5 request/giây cho mỗi key. Tối đa 5 request dư đầu tiên được xử lý ngay. Request dư tiếp theo vẫn được chấp nhận nếu chưa vượt `burst`, nhưng sẽ bị trì hoãn để làm phẳng traffic. Khi excess vượt 20, request mới bị từ chối.

### 6.1. Delay mặc định

Nếu khai báo `burst` mà không chỉ định `delay` hoặc `nodelay`, giá trị delay mặc định là 0. Điều đó có nghĩa mọi request dư đều bị trì hoãn; không có phần excess nào được ưu tiên đi qua ngay.

~~~nginx
limit_req zone=api burst=20;
~~~

Trong cấu hình trên, Nginx cho phép tối đa 20 request dư trong bucket nhưng trì hoãn chúng theo rate. Nếu client gửi quá nhanh, request sẽ chờ lâu hơn; nếu lượng dư vượt burst, request bị từ chối.

### 6.2. Delay tăng theo lượng dư

Khi excess vượt ngưỡng `delay` nhưng chưa vượt `burst`, thời gian trì hoãn tăng theo phần excess vượt ngưỡng delay và tốc độ rate.

\[
\text{delay time} \approx
\frac{\text{excess} - \text{delay threshold}}{\text{rate}}
\]

Đây là cách diễn giải khái niệm; Nginx tính thời gian bằng đơn vị nội bộ và độ phân giải mili giây. Request càng vượt xa ngưỡng delay thì thời gian chờ càng lớn.

### 6.3. Khi nào nên dùng delay?

`delay` phù hợp khi backend cần traffic đều hơn nhưng vẫn muốn chấp nhận một phần burst ngắn mà không làm client chờ. Ví dụ API có thể phục vụ nhanh một số request đầu của burst, sau đó điều tiết phần còn lại.

Không đặt delay lớn nếu client có timeout ngắn hoặc request không còn giá trị sau khi chờ. Với endpoint nhạy thời gian, từ chối sớm bằng 429 có thể dễ dự đoán hơn việc giữ request trong thời gian dài.

## 7. Ý nghĩa của nodelay

`nodelay` cho phép tất cả request dư trong giới hạn `burst` được xử lý ngay, không chờ theo rate. Nginx vẫn ghi nhận lượng dư vào bucket; vì vậy burst slot đã dùng không được giải phóng tức thì mà giảm dần theo rate.

~~~nginx
limit_req_zone $binary_remote_addr zone=api:20m rate=5r/s;

location /api/ {
    limit_req zone=api burst=20 nodelay;
}
~~~

Với `burst=20 nodelay`, client có thể đẩy tối đa 20 request dư qua ngay khi còn đủ slot. Nếu tiếp tục gửi khi bucket đã đầy, request mới bị từ chối. Những slot đã dùng sẽ được giải phóng dần theo rate 5 request/giây.

### 7.1. Nodelay không tắt rate limit

`nodelay` không có nghĩa bỏ giới hạn tốc độ. Nó chỉ bỏ thời gian chờ cho request dư trong phạm vi burst. Trạng thái excess vẫn được tính, và request tiếp theo có thể bị từ chối cho đến khi bucket rò đủ để giải phóng dung lượng.

### 7.2. Nodelay có thể tạo spike tới backend

Vì request dư được chuyển tiếp ngay, backend có thể nhận một nhóm request lớn trong thời gian rất ngắn. Điều này hữu ích nếu backend đủ capacity cho burst, nhưng nguy hiểm nếu backend chỉ chịu được tốc độ đều.

Không dùng burst lớn cùng nodelay chỉ để tránh client thấy latency. Cần xác định backend có đủ concurrency, connection và CPU để xử lý cả burst đồng thời hay không.

### 7.3. Nodelay và delay là hai lựa chọn khác nhau

| Cấu hình | Request dư trong ngưỡng | Hành vi |
| --- | --- | --- |
| `burst=10` | Tối đa 10 | Tất cả request dư bị trì hoãn theo rate |
| `burst=10 delay=3` | Tối đa 10 | 3 request dư đầu đi ngay; phần dư tiếp theo bị trì hoãn |
| `burst=10 nodelay` | Tối đa 10 | Tất cả request dư đi ngay |
| `burst=0` hoặc không khai báo burst | Không có dung lượng dư | Request vượt rate bị từ chối |

`nodelay` tương đương đặt ngưỡng delay bằng burst: mọi request dư được chấp nhận đều không phải chờ.

## 8. So sánh bằng một tình huống

Giả sử một client gửi 12 request gần như đồng thời. Zone có `rate=5r/s`, `burst=10`. Bỏ qua các request trước đó và giả định bucket ban đầu trống.

| Chính sách | 5 request dư đầu | 5 request dư tiếp theo | Request dư thứ 11 trở đi |
| --- | --- | --- | --- |
| Không ghi `delay`/`nodelay` | Được nhận nhưng bị trì hoãn | Được nhận nhưng bị trì hoãn | Bị từ chối khi vượt burst |
| `delay=5` | Đi ngay | Bị trì hoãn | Bị từ chối khi vượt burst |
| `nodelay` | Đi ngay | Đi ngay | Bị từ chối khi vượt burst |

Trong ví dụ này, request đầu tiên không phải request dư; 10 request tiếp theo nằm trong burst; request thứ 12 vượt dung lượng burst và bị từ chối. Bảng chỉ minh họa khi bucket ban đầu trống. Nếu key đã có excess từ traffic trước đó, số request có thể được nhận ngay sẽ ít hơn.

### 8.1. Chọn chính sách theo loại endpoint

| Endpoint | Hướng lựa chọn | Lý do |
| --- | --- | --- |
| Đăng nhập/OTP | Rate thấp, burst nhỏ; cân nhắc delay hoặc reject sớm | Hạn chế brute force và retry dồn dập |
| API đọc có thể cache | Rate theo IP/user, burst vừa | Hấp thụ thao tác giao diện gọi nhiều API |
| API ghi dữ liệu | Rate chặt, phản hồi reject rõ | Bảo vệ transaction và backend |
| Webhook | Rate theo đối tác/key đã xác thực | Một đối tác không chiếm hết capacity |
| Endpoint nội bộ batch | Zone riêng và burst được tính theo job | Tránh batch ảnh hưởng traffic người dùng |

Không có cấu hình chung tối ưu cho mọi endpoint. Nên tách zone theo mục tiêu bảo vệ và nhóm người dùng.

## 9. Cấu hình giới hạn nhiều tầng

Một API có thể cần giới hạn theo từng IP và đồng thời giới hạn tổng tốc độ của virtual host. Hai zone độc lập giúp bảo vệ cả một client đơn lẻ lẫn toàn bộ backend.

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:20m
        rate=10r/s;

    limit_req_zone $server_name
        zone=per_vhost:10m
        rate=1000r/s;

    log_format rate_limit
        '$time_iso8601 remote=$remote_addr '
        'request="$request" status=$status '
        'limit_req=$limit_req_status '
        'request_time=$request_time';

    server {
        listen 80;
        server_name app.example.test;

        location /api/ {
            limit_req zone=per_ip burst=20 delay=5;
            limit_req zone=per_vhost burst=100 nodelay;
            limit_req_status 429;
            limit_req_log_level notice;

            access_log /var/log/nginx/rate-limit.log rate_limit;
            proxy_pass http://app_backend;
        }
    }
}
~~~

Trong ví dụ:

- `per_ip` giới hạn mỗi IP ở mức 10 request/giây, cho phép 5 request dư đầu tiên đi ngay và điều tiết phần dư còn lại trong burst 20.
- `per_vhost` áp dụng giới hạn tổng cho server name ở mức 1000 request/giây; burst 100 được chuyển tiếp ngay nếu còn slot.
- Request có thể phải tuân thủ cả hai zone. Nếu một trong hai zone từ chối, request không được chuyển tiếp tới upstream.
- `limit_req_status 429` trả mã Too Many Requests khi Nginx từ chối request do vượt giới hạn.

### 9.1. Nhiều limit_req cùng áp dụng

Có thể khai báo nhiều directive `limit_req` ở cùng context. Ví dụ trên cùng lúc áp dụng per-IP và per-vhost. Mỗi zone giữ state và tính excess độc lập.

Lưu ý về kế thừa: các directive `limit_req` ở cấp trên chỉ được kế thừa nếu cấp hiện tại không khai báo directive `limit_req` nào. Nếu server có một limit_req nhưng location khai báo một limit_req khác, cấu hình ở server không tự động được cộng thêm. Hãy khai báo lại tất cả zone cần áp dụng tại location đó.

### 9.2. Giới hạn toàn server không phải tổng của nhiều server

Key `$server_name` tạo state theo giá trị server name. Các virtual host có tên khác nhau có thể có ngân sách riêng, dù cùng dùng một backend. Nếu mục tiêu là giới hạn tổng cho một nhóm route hoặc toàn bộ backend qua nhiều host, hãy chọn key và zone thể hiện đúng phạm vi chia sẻ.

### 9.3. Mã HTTP khi từ chối

Mặc định, module trả HTTP 503 cho request bị từ chối. Với API công khai, có thể đặt `limit_req_status 429` để thể hiện rõ client đã gửi quá nhiều request.

Nginx không tự thêm header `Retry-After` dựa trên thời gian bucket phục hồi. Nếu API cần hướng dẫn thời gian retry, hãy thiết kế phản hồi ở tầng ứng dụng hoặc dùng cơ chế phù hợp đã kiểm chứng.

## 10. Địa chỉ client thật khi Nginx đứng sau load balancer

Nếu Nginx nhận traffic từ load balancer, biến `$remote_addr` có thể là địa chỉ của load balancer thay vì địa chỉ client cuối cùng. Nếu dùng `$binary_remote_addr` trực tiếp trong trường hợp này, nhiều người dùng có thể bị gom vào cùng một key và cùng chia sẻ một hạn mức.

Có thể cấu hình Real IP module để Nginx nhận địa chỉ client từ header do proxy tin cậy gửi:

~~~nginx
http {
    set_real_ip_from 10.0.10.0/24;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr
        zone=per_real_ip:20m
        rate=10r/s;
}
~~~

`set_real_ip_from` phải liệt kê đúng dải địa chỉ của load balancer/proxy được tin cậy. Chỉ tin header forwarded khi request đến từ proxy đó. Không đặt dải tin cậy thành `0.0.0.0/0` hoặc `::/0`, vì client có thể tự giả mạo địa chỉ trong header.

`real_ip_recursive on` giúp tìm địa chỉ client phù hợp trong chuỗi forwarded khi các proxy trung gian đều được khai báo tin cậy. Cần thiết kế chuỗi proxy và header nhất quán; nếu không, Nginx có thể chọn sai địa chỉ hoặc gộp nhầm người dùng.

### 10.1. Kiểm tra địa chỉ được dùng làm key

Trong môi trường staging, log `$remote_addr`, `$realip_remote_addr` và `$binary_remote_addr` (nếu cần kiểm tra) để xác minh Nginx nhìn thấy đúng client. Không ghi toàn bộ forwarded chain ra log công khai nếu header có thể chứa thông tin nhạy cảm.

Nếu Nginx nhận kết nối trực tiếp từ client, không cần cấu hình Real IP chỉ để bật per-IP rate limit. Khi đó `$remote_addr` đã là peer TCP mà Nginx nhận.

## 11. Dung lượng shared memory zone

`limit_req_zone` tạo vùng nhớ dùng chung để lưu state của các key. Kích thước zone phải đủ cho số lượng client/key hoạt động trong khoảng thời gian traffic thực tế.

Trên hệ thống 64-bit, tài liệu Nginx ước tính state chiếm khoảng 128 byte; zone 1 MB có thể giữ khoảng 8.000 state. Đây là ước lượng, vì còn phụ thuộc cấu trúc nội bộ và overhead cấp phát.

Ví dụ:

~~~nginx
limit_req_zone $binary_remote_addr
    zone=per_ip:20m
    rate=10r/s;
~~~

Zone 20 MB có dung lượng state lý thuyết vào khoảng 160.000 key theo ước lượng trên, nhưng cần dự phòng overhead và dao động số client.

### 11.1. Khi zone cạn

Khi zone không còn chỗ, Nginx có thể loại bỏ state ít được sử dụng gần đây nhất. Nếu sau khi thu hồi vẫn không thể tạo state mới, request có thể bị kết thúc với lỗi.

Điều này có thể tạo ra lỗi bất ngờ khi có lượng lớn địa chỉ IP/key mới, ví dụ bot phân tán hoặc client liên tục thay IP. Theo dõi log lỗi và số lượng key ước tính để điều chỉnh kích thước zone.

### 11.2. Không tạo key có cardinality quá cao

Nếu key chứa URI đầy đủ, query string, request ID hoặc header thay đổi theo từng request, mỗi request có thể tạo một state mới. Điều này làm zone nhanh cạn và phá vỡ mục tiêu giới hạn theo người dùng.

Chọn key ổn định và có cardinality phù hợp, chẳng hạn địa chỉ IP, ID người dùng đã xác thực hoặc API key đã được kiểm chứng. Tránh đưa token thô hoặc dữ liệu bí mật vào key.

## 12. Dry run trước khi bật enforcement

Khi chưa chắc rate/burst phù hợp, có thể bật `limit_req_dry_run on` để quan sát tác động trước khi thực sự trì hoãn hoặc từ chối request:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=api:20m
        rate=10r/s;

    limit_req_dry_run on;

    log_format rate_observe
        '$remote_addr "$request" status=$status '
        'limit_req=$limit_req_status '
        'request_time=$request_time';

    server {
        location /api/ {
            limit_req zone=api burst=20 delay=5;
            access_log /var/log/nginx/rate-observe.log rate_observe;
            proxy_pass http://app_backend;
        }
    }
}
~~~

Trong dry run, Nginx vẫn tính và ghi nhận excess trong shared zone như bình thường, nhưng không thực sự giới hạn tốc độ xử lý: request không bị trì hoãn hoặc từ chối bởi limit_req. Nhờ vậy có thể ước lượng bao nhiêu request sẽ bị ảnh hưởng khi chuyển sang enforcement.

### 12.1. Các giá trị của limit_req_status

Biến `$limit_req_status` phản ánh kết quả của module:

| Giá trị | Ý nghĩa |
| --- | --- |
| `PASSED` | Request nằm trong giới hạn và được xử lý bình thường |
| `DELAYED` | Request được chấp nhận nhưng bị trì hoãn |
| `REJECTED` | Request bị từ chối do vượt burst |
| `DELAYED_DRY_RUN` | Nếu enforcement bật, request sẽ bị trì hoãn; hiện tại chỉ ghi nhận trong dry run |
| `REJECTED_DRY_RUN` | Nếu enforcement bật, request sẽ bị từ chối; hiện tại chỉ ghi nhận trong dry run |

Biến này có từ Nginx 1.17.6. Nếu bản Nginx cũ hơn không hỗ trợ biến, có thể vẫn dùng log/error log hiện có nhưng mất cách phân loại trực tiếp này.

### 12.2. Chuyển từ dry run sang enforcement

Trong thời gian quan sát:

1. Ghi log `$limit_req_status` và nhóm theo route/key đã được ẩn danh phù hợp.
2. Đo tỷ lệ `DELAYED_DRY_RUN` và `REJECTED_DRY_RUN` theo endpoint.
3. Đối chiếu với latency, error rate, retry và tải backend.
4. Điều chỉnh rate, burst, delay để giảm ảnh hưởng tới người dùng hợp lệ.
5. Chỉ chuyển `limit_req_dry_run off` khi đã có ngưỡng phù hợp và kế hoạch rollback.

Dry run không bảo vệ backend khỏi burst trong thời gian quan sát, vì request vẫn được chuyển tiếp như bình thường. Không dùng dry run lâu dài trong thời điểm backend đang quá tải.

## 13. Logging và phản hồi khi bị giới hạn

### 13.1. Log level

`limit_req_log_level` điều khiển mức log khi request bị trì hoãn hoặc từ chối. Mặc định là `error`. Log cho request bị trì hoãn thấp hơn một cấp so với log từ chối; ví dụ cấu hình `notice` sẽ ghi delay ở mức info.

~~~nginx
limit_req_log_level notice;
limit_req_status 429;
~~~

Không bật log quá chi tiết trên traffic lớn nếu hệ thống log không đủ capacity. Một bot gửi hàng nghìn request có thể tạo lượng log lớn, làm tăng I/O và che lấp lỗi quan trọng.

### 13.2. HTTP 429

`429 Too Many Requests` là mã phản hồi phù hợp cho API khi client vượt tốc độ được phép. Mã mặc định của module là 503, vì vậy cần cấu hình `limit_req_status 429` nếu muốn trả 429.

Nginx không tự tính và thêm `Retry-After` cho từng request bị từ chối. Nếu client cần biết thời điểm retry, API có thể trả header này từ ứng dụng hoặc dùng chính sách retry được thiết kế rõ ràng.

### 13.3. Không để client retry đồng loạt

Nếu nhiều client nhận 429 cùng lúc rồi retry ngay, hệ thống có thể tạo một burst mới. Client nên dùng exponential backoff và jitter; server nên cung cấp hướng dẫn retry phù hợp với semantics của API.

Với request ghi dữ liệu, client cần có idempotency key hoặc cơ chế chống gửi trùng trước khi tự động retry.

## 14. Giới hạn request khác giới hạn connection và băng thông

`limit_req` điều tiết tốc độ xử lý request theo key. Nó không trực tiếp giới hạn số byte được truyền hoặc số connection đồng thời.

| Cơ chế | Kiểm soát | Ví dụ mục tiêu |
| --- | --- | --- |
| `limit_req` | Tốc độ request theo key | Mỗi IP không vượt mức request/giây |
| `limit_conn` | Số connection đồng thời theo key | Một IP không giữ quá nhiều connection cùng lúc |
| `limit_rate` | Tốc độ truyền response tới client | Giới hạn tốc độ tải dữ liệu |

Một client có thể gửi ít request nhưng giữ nhiều connection mở; trường hợp đó cần xem `limit_conn`. Một client có thể gửi request rate thấp nhưng tải file lớn; trường hợp đó cần xem `limit_rate`. Có thể phối hợp các module, nhưng cần tính toán để tránh giới hạn chồng chéo gây ảnh hưởng người dùng hợp lệ.

Rate limit ở Nginx cũng không thay thế bảo vệ DDoS ở CDN, firewall, load balancer hoặc upstream network. Nếu traffic đã làm nghẽn đường truyền trước khi tới Nginx, module HTTP không thể khôi phục băng thông đã bị chiếm.

## 15. Giới hạn phân tán qua nhiều Nginx instance

Shared memory zone được chia sẻ giữa các worker của cùng một Nginx instance. Nếu có nhiều instance độc lập sau load balancer, mỗi instance có state riêng; cùng một client có thể được tính ở từng node khác nhau.

Ví dụ, nếu một IP được phân phối đều qua 4 node và mỗi node cho phép 10r/s, tổng tốc độ quan sát được có thể cao hơn 10r/s vì mỗi node áp dụng hạn mức cục bộ riêng. Đây không phải một quota toàn cụm.

Với NGINX Plus, zone synchronization có thể đồng bộ trạng thái zone giữa các instance trong cấu hình hỗ trợ. Tính năng đồng bộ zone là khả năng thương mại; không giả định tham số `sync` có sẵn trong mọi bản Nginx Open Source.

Nếu cần giới hạn chính xác theo tài khoản hoặc API key trên toàn cụm, có thể đặt rate limiter ở API gateway/service dùng kho trạng thái phân tán, hoặc bảo đảm request của một key được định tuyến nhất quán tới cùng node. Cần đánh giá độ trễ đồng bộ, partition mạng và hành vi khi node lỗi.

Không nhân số node với rate rồi coi đó là quota toàn cụm nếu mục tiêu là một giới hạn toàn cục. Hãy xác định rõ hạn mức là per-IP per-node, per-IP toàn cụm, per-user hay per-tenant.

## 16. Phiên bản Nginx và khả năng tương thích

Các directive và biến được bổ sung qua nhiều phiên bản:

| Tính năng | Phiên bản xuất hiện |
| --- | --- |
| `ngx_http_limit_req_module` | 0.7.21 |
| `limit_req_log_level` | 0.8.18 |
| `limit_req_status` | 1.3.15 |
| Tham số `delay=` | 1.15.7 |
| `limit_req_dry_run` | 1.17.1 |
| Biến `$limit_req_status` | 1.17.6 |

Trước khi dùng `delay=`, dry run hoặc biến trạng thái, hãy kiểm tra phiên bản Nginx:

~~~bash
nginx -v
nginx -V
nginx -t
~~~

`nginx -V` hiển thị tham số build. Nếu cấu hình Real IP ở phần trước, xác nhận binary có module `ngx_http_realip_module`; module này cần được build với tùy chọn `--with-http_realip_module`.

Không đưa directive mới vào cấu hình production trước khi xác nhận binary đang chạy hỗ trợ nó. Với hệ thống dùng nhiều phiên bản Nginx, kiểm tra từng node để tránh một node reload thất bại trong khi các node còn lại đã nhận cấu hình mới.

## 17. Chẩn đoán khi rate limit hoạt động không như dự kiến

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Nhiều người dùng cùng bị giới hạn | Nginx nhìn thấy IP của load balancer | Kiểm tra Real IP và trusted proxy |
| Client gửi rất nhanh nhưng không bị giới hạn | Key rỗng, location chưa áp dụng limit_req hoặc dry run đang bật | Kiểm tra key, context và limit_req_dry_run |
| Request bị delay quá lâu | Rate thấp, burst lớn và delay mặc định bằng 0 | Đọc delay/burst và latency client |
| Backend nhận spike lớn dù có rate limit | Đang dùng nodelay với burst lớn | Kiểm tra concurrency và chính sách nodelay |
| Request hợp lệ bị 429 | Per-IP quá thấp hoặc nhiều người dùng chung NAT | Phân tích traffic theo IP/user và điều chỉnh zone |
| Rate limit khác nhau giữa các node | Mỗi instance có shared zone riêng | Kiểm tra phân phối traffic và kiến trúc đồng bộ |
| Zone thường xuyên cạn | Key cardinality quá cao hoặc zone quá nhỏ | Kiểm tra key và error log |
| Không thấy trạng thái trong access log | Phiên bản chưa hỗ trợ biến hoặc log_format không dùng nó | Kiểm tra phiên bản và format |

### 17.1. Kiểm tra theo thứ tự

1. Xác nhận request vào đúng server/location có directive `limit_req`.
2. Xác nhận `limit_req_zone` được khai báo ở context http và zone name trùng khớp.
3. Kiểm tra giá trị key thực tế, đặc biệt khi có load balancer hoặc Real IP.
4. Kiểm tra `limit_req_dry_run` có đang bật hay không.
5. Đọc `$limit_req_status` và error log để phân biệt pass, delay và reject.
6. Kiểm tra inheritance: directive ở location có thể làm mất các limit_req được kế thừa từ server.
7. Kiểm tra shared zone có đủ bộ nhớ và key có cardinality hợp lý.
8. Nếu có nhiều Nginx instance, xác định giới hạn đang áp dụng cục bộ hay toàn cụm.

Không tăng rate ngay khi thấy 429. Trước tiên xác định request đó đến từ client quá nhanh, nhiều người dùng chung NAT, sai địa chỉ client hay một cấu hình key không phù hợp.

## 18. Thực hành lab

### 18.1. Cấu hình rate limit cho endpoint thử nghiệm

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=lab_per_ip:10m
        rate=2r/s;

    limit_req_status 429;

    log_format lab_rate
        '$remote_addr "$request" status=$status '
        'limit_req=$limit_req_status '
        'request_time=$request_time';

    server {
        listen 8080;
        server_name localhost;

        access_log /var/log/nginx/lab-rate.log lab_rate;

        location /fast/ {
            limit_req zone=lab_per_ip burst=4;
            return 200 "accepted\n";
        }

        location /smooth/ {
            limit_req zone=lab_per_ip burst=4 delay=1;
            return 200 "accepted\n";
        }

        location /instant/ {
            limit_req zone=lab_per_ip burst=4 nodelay;
            return 200 "accepted\n";
        }
    }
}
~~~

Đây là cấu hình minh họa cho một instance lab độc lập. Ba location dùng chung zone nên cùng một IP chia sẻ state; khi so sánh, hãy chờ excess giảm về gần 0 giữa các lượt thử hoặc dùng zone/key riêng để cô lập kết quả.

### 18.2. Gửi request liên tiếp

~~~bash
seq 1 10 | xargs -P 10 -I {} \
    curl -sS -o /dev/null -w '%{http_code} %{time_total}\n' \
    http://127.0.0.1:8080/fast/
~~~

Lệnh gửi 10 request đồng thời để tạo burst rõ hơn. Có thể cần cài GNU xargs hoặc dùng công cụ tải tương đương trên hệ điều hành khác.

Quan sát:

- Request được xử lý ngay thường có thời gian thấp.
- Request được delay có tổng thời gian cao hơn.
- Request vượt burst nhận HTTP 429 theo cấu hình.

### 18.3. So sánh delay và nodelay

Gửi cùng một nhóm request tới `/smooth/` và `/instant/`, sau khi chờ state cũ giảm. So sánh latency của client và số request backend nhận trong một khoảng ngắn.

`delay` làm traffic đi ra đều hơn nhưng tăng thời gian chờ của request dư. `nodelay` cho burst đi qua nhanh hơn nhưng có thể tạo spike tới backend. Ghi nhận cả latency lẫn concurrency; không đánh giá chỉ bằng số request thành công.

### 18.4. Thử dry run

Bật `limit_req_dry_run on`, gửi lại cùng workload và đọc `$limit_req_status` trong access log. Các request có thể bị delay/reject nếu enforcement bật sẽ xuất hiện dưới dạng trạng thái dry run, nhưng client vẫn nhận response bình thường.

Sau lab, tắt dry run và khôi phục cấu hình thử nghiệm. Không áp dụng bài test burst lên dịch vụ production.

## 19. Bài tập tình huống và lời giải

### Bài 1 — Rate và burst

Zone khai báo `rate=5r/s` và location khai báo `burst=10`. Burst có nghĩa là client được gửi thêm 10 request trong mỗi giây không?

**Đáp án:** không. Burst là dung lượng excess của bucket, được giải phóng dần theo rate. Nó không phải quota cố định theo cửa sổ một giây.

### Bài 2 — Burst không có nodelay

Với `burst=20` và không có `delay`/`nodelay`, request dư được xử lý thế nào?

**Đáp án:** delay mặc định bằng 0, nên các request dư được chấp nhận sẽ bị trì hoãn để làm phẳng traffic. Khi excess vượt 20, request mới bị từ chối.

### Bài 3 — Delay bằng 5

Với `burst=20 delay=5`, điều gì xảy ra khi một key có excess nằm trong khoảng trên 5 nhưng không vượt 20?

**Đáp án:** request được chấp nhận nhưng bị trì hoãn. Tối đa 5 request dư đầu tiên có thể đi ngay; phần excess cao hơn ngưỡng delay được điều tiết.

### Bài 4 — Nodelay

Với `burst=10 nodelay`, client gửi một burst 10 request dư gần như đồng thời.

**Đáp án:** các request nằm trong burst được chuyển tiếp ngay. Nginx vẫn ghi nhận excess; các slot không được giải phóng ngay mà giảm dần theo rate. Request tiếp theo có thể bị từ chối nếu bucket vẫn đầy.

### Bài 5 — Nhiều người dùng cùng bị 429

Nginx đứng sau một load balancer và dùng `$binary_remote_addr` làm key. Nhiều người dùng cùng bị giới hạn.

**Đáp án:** Nginx có thể đang nhìn thấy địa chỉ của load balancer. Cấu hình Real IP với danh sách proxy tin cậy, xác minh địa chỉ client và không tin forwarded header từ nguồn bất kỳ.

### Bài 6 — Vì sao dry run vẫn có trạng thái reject?

Log có `REJECTED_DRY_RUN` nhưng client vẫn nhận HTTP 200.

**Đáp án:** dry run vẫn tính excess và ghi nhận kết quả giả định, nhưng không thực sự từ chối request. Đây là tín hiệu để đánh giá trước khi bật enforcement.

### Bài 7 — Hai Nginx node có rate limit gấp đôi

Một client được phân phối qua hai Nginx instance độc lập; mỗi node cấu hình 10r/s.

**Đáp án:** mỗi node có shared zone riêng, nên quota là cục bộ. Client có thể nhận tổng tốc độ lớn hơn 10r/s khi traffic đi qua nhiều node. Cần zone synchronization có hỗ trợ, định tuyến nhất quán hoặc rate limiter phân tán nếu cần quota toàn cụm.

### Bài 8 — Rate limit không chặn connection đồng thời

Client gửi ít request nhưng mở hàng trăm connection cùng lúc.

**Đáp án:** `limit_req` giới hạn tốc độ request, không giới hạn connection đồng thời. Cân nhắc `limit_conn` và các giới hạn tài nguyên khác.

## 20. Checklist triển khai

- [ ] Xác định endpoint cần bảo vệ và capacity backend đo được.
- [ ] Chọn key ổn định, tin cậy và phù hợp với phạm vi giới hạn.
- [ ] Dùng `$binary_remote_addr` khi giới hạn theo IP.
- [ ] Nếu có load balancer, chỉ tin forwarded header từ proxy được khai báo tin cậy.
- [ ] Khai báo `limit_req_zone` trong context http với shared memory đủ lớn.
- [ ] Chọn `rate` theo traffic hợp lệ và SLA.
- [ ] Chọn `burst` để hấp thụ dao động ngắn hạn.
- [ ] Chọn `delay` hoặc `nodelay` dựa trên khả năng chịu burst của backend.
- [ ] Kiểm tra request dư bị delay có thể vượt timeout của client hay không.
- [ ] Áp dụng nhiều zone khi cần giới hạn per-IP và tổng vhost.
- [ ] Kiểm tra quy tắc inheritance của `limit_req` giữa http/server/location.
- [ ] Đặt `limit_req_status 429` nếu API cần phản hồi Too Many Requests.
- [ ] Ghi `$limit_req_status` và theo dõi tỷ lệ pass/delay/reject.
- [ ] Dùng dry run để đánh giá trước khi bật enforcement.
- [ ] Theo dõi dung lượng zone và số lượng key.
- [ ] Xác định giới hạn đang áp dụng per-node hay toàn cụm.
- [ ] Phối hợp `limit_req` với `limit_conn`/`limit_rate` khi cần kiểm soát khác nhau.
- [ ] Thiết kế retry với backoff, jitter và idempotency cho request ghi.
- [ ] Benchmark trong staging, có ngưỡng dừng và kế hoạch rollback.

## 21. Kết luận

`rate` xác định tốc độ điều tiết cho mỗi key; `burst` là dung lượng excess có thể chấp nhận; `delay` chia burst thành phần được xử lý ngay và phần phải chờ; `nodelay` cho toàn bộ request dư trong burst đi qua ngay nhưng vẫn giữ trạng thái excess để giới hạn các request tiếp theo.

Không nên xem burst là quota theo từng giây hoặc nodelay là tắt rate limit. Cả hai đều hoạt động trên state của leaky bucket và cần được chọn theo khả năng chịu tải thực tế của backend. Với API, hãy quan sát trạng thái qua dry run và access log trước khi enforce, kiểm tra đúng client IP khi có proxy trung gian và xác định rõ giới hạn có hiệu lực trên từng node hay toàn cụm.

## 22. Tài liệu tham khảo

- [Nginx — Module ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): limit_req_zone, rate, burst, delay, nodelay, dry run, status và biến limit_req_status.
- [Nginx — Rate Limiting with NGINX](https://blog.nginx.org/blog/rate-limiting-nginx): ví dụ thực hành về burst và nodelay.
- [Nginx — Real IP module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): xác định địa chỉ client khi đứng sau proxy/load balancer.
- [Nginx — Module ngx_http_limit_conn_module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html): giới hạn số connection đồng thời.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): ý nghĩa HTTP 429 Too Many Requests.
