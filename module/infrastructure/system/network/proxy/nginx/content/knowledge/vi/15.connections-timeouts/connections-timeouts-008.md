# Phối hợp timeout giữa client, CDN, Nginx, load balancer và ứng dụng

## 1. Vì sao phải phối hợp timeout?

Trong chương **Kết nối và timeout** của module **NETWORK_PROXY_NGINX**, một request thường đi qua nhiều thành phần:

```text
Client / Browser
      |
      v
CDN / Edge proxy
      |
      v
Load balancer
      |
      v
NGINX reverse proxy
      |
      v
Application / API
      |
      v
Database, cache hoặc dịch vụ phụ trợ
```

Mỗi tầng có thể đặt một giới hạn thời gian riêng. Nếu các giới hạn không được thiết kế cùng nhau, người dùng có thể thấy lỗi trước khi ứng dụng kịp trả thông báo có ý nghĩa; một tầng có thể đóng kết nối trong khi tầng bên trong vẫn tiếp tục xử lý; hoặc request bị gửi lại làm tăng tải khi hệ thống đang suy giảm.

Ví dụ: ứng dụng cần tối đa 15 giây để hoàn thành một thao tác đọc, Nginx chờ upstream im lặng trong 10 giây, load balancer đóng kết nối sau 8 giây không có dữ liệu, CDN ngắt origin response sau 6 giây, còn client chờ tối đa 30 giây. Client có thể nhận lỗi từ CDN sau 6 giây dù client sẵn sàng chờ lâu hơn. Tăng timeout ở client lên 60 giây không giải quyết được tầng CDN đang đóng kết nối sớm.

Bài này hướng dẫn xây dựng **ngân sách thời gian end-to-end**, phân biệt deadline tổng với timeout theo khoảng im lặng, và phối hợp chính sách cho client, CDN, load balancer, Nginx và ứng dụng.

Sau bài học, người học có thể:

1. Phân biệt deadline tổng với idle timeout.
2. Xác định timeout theo từng giai đoạn và chiều dữ liệu.
3. Xây dựng thứ tự timeout có margin dựa trên đường đi request thực tế.
4. Phối hợp timeout của client, CDN, LB, Nginx, ứng dụng và database.
5. Hiểu tác động của retry, upload, download, SSE, WebSocket và gRPC.
6. Đọc status 408/499/502/504 và log timing để tìm tầng gây lỗi.
7. Kiểm chứng hành vi bằng lab có backend phản hồi chậm và phát heartbeat.

## 2. Deadline tổng và idle timeout

### 2.1. Deadline tổng (overall deadline)

Deadline tổng là giới hạn thời gian cho **toàn bộ một thao tác**, tính từ thời điểm bắt đầu theo quy ước của client hoặc hệ thống. Ví dụ client cho một API call tối đa 30 giây:

```text
0s                 30s
|-------------------|
 DNS + connect + TLS + upload + wait + download
|                                      |
+------------- overall deadline -------+
```

Khi hết deadline, client phải dừng chờ hoặc hủy request theo cơ chế của thư viện. Deadline tổng giúp ứng dụng biết còn bao nhiêu thời gian để hoàn tất công việc và tránh giữ request vô hạn.

### 2.2. Idle timeout

Idle timeout thường đo **khoảng thời gian không có hoạt động I/O liên tiếp**, chẳng hạn:

- Không đọc được dữ liệu response mới từ upstream.
- Không ghi thêm request body tới backend.
- Không đọc thêm request body từ client.
- Không ghi thêm response tới client.
- Một kết nối keepalive không nhận request tiếp theo.

Idle timeout không nhất thiết giới hạn tổng thời gian response.

Ví dụ Nginx có:

```nginx
proxy_read_timeout 5s;
```

Nếu backend gửi một phần dữ liệu mỗi 3 giây, response có thể kéo dài 60 giây hoặc lâu hơn mà không vi phạm khoảng chờ 5 giây giữa các lần đọc. Nếu backend im lặng 6 giây, Nginx có thể timeout dù tổng thời gian từ lúc bắt đầu mới chỉ là 6 giây.

```text
Response A: heartbeat mỗi 3 giây

0s --data-- 3s --data-- 6s --data-- 9s --data--> ...
      <3s       <3s       <3s

proxy_read_timeout = 5s
=> mỗi khoảng đọc đều ngắn hơn 5s


Response B: im lặng 6 giây

0s --data-------------------------------- 6s --data
      |
      +---- khoảng không có dữ liệu 6s ----+

proxy_read_timeout = 5s
=> timeout có thể xảy ra trước dữ liệu tiếp theo
```

### 2.3. So sánh các loại giới hạn

| Loại giới hạn | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Overall deadline | Toàn bộ thao tác được phép kéo dài bao lâu? | Client API timeout 30s |
| Connect timeout | Mất tối đa bao lâu để thiết lập kết nối? | TCP/TLS tới upstream tối đa 2s |
| Read idle timeout | Cho phép im lặng bao lâu giữa các lần đọc? | Nginx chờ upstream tối đa 18s giữa hai lần đọc |
| Send idle timeout | Cho phép chờ bao lâu giữa các lần ghi? | Nginx gửi request body tối đa 10s giữa các lần ghi |
| Keepalive idle timeout | Giữ kết nối nhàn rỗi bao lâu để chờ request kế tiếp? | HTTP keepalive 30s |
| Retry window | Cho phép bắt đầu thử upstream khác trong khoảng thời gian nào? | Nginx retry window 3s |

**Không cộng hoặc so sánh trực tiếp các con số nếu chúng đo các loại thời gian khác nhau.** Một deadline 30 giây và một idle timeout 5 giây có thể cùng tồn tại mà không mâu thuẫn.

## 3. Timeout ở từng tầng

### 3.1. Client

Client có thể đặt timeout thiết lập kết nối, deadline tổng API call, deadline riêng cho upload/download, chính sách retry với backoff và hủy request khi người dùng rời trang.

Ví dụ với curl:

```bash
curl --connect-timeout 3 --max-time 30 \
  -sS -o /dev/null \
  -w 'status=%{http_code} connect=%{time_connect}s total=%{time_total}s\n' \
  https://api.example.test/health
```

- **--connect-timeout 3** giới hạn giai đoạn kết nối, bao gồm các bước cần thiết như DNS/TCP/TLS tùy giao thức và build curl.
- **--max-time 30** giới hạn tổng thời gian thực hiện transfer.
- **time_connect** là thời gian tới khi kết nối được thiết lập theo phép đo curl.
- **time_total** là tổng thời gian transfer.

Trong SDK, cần kiểm tra chính xác timeout nào bao gồm DNS, TLS, upload và download; tên gọi giữa các thư viện có thể khác nhau. Đừng chỉ cấu hình timeout ở UI rồi để worker/service bên trong tiếp tục xử lý không giới hạn.

### 3.2. CDN và edge proxy

CDN thường có nhiều loại giới hạn:

- Thời gian chờ kết nối tới origin.
- Thời gian chờ byte đầu tiên (time to first byte).
- Khoảng thời gian origin không gửi thêm dữ liệu.
- Giới hạn tổng thời gian response hoặc giới hạn riêng cho streaming.
- Thời gian giữ kết nối client và origin nhàn rỗi.

Tên gọi và cách tính phụ thuộc nhà cung cấp. Một số dịch vụ phân biệt **origin response timeout** với **overall request timeout**; một số giới hạn thay đổi theo gói hoặc loại nội dung.

**Không có một giá trị CDN phổ quát để copy vào mọi hệ thống.** Tra đúng tài liệu của CDN đang dùng và xác định timeout đó đo thời gian từ lúc nào đến lúc nào. Đặc biệt, cần biết nó là deadline tổng, timeout byte đầu tiên hay idle timeout.

### 3.3. Load balancer

Load balancer có thể có idle timeout trên kết nối client-facing, timeout kết nối tới Nginx/backend, backend response timeout, thời gian draining khi target bị loại và timeout health check.

Một idle timeout 60 giây có thể cho phép kết nối TCP giữ mở khi không có request, nhưng không có nghĩa một API request đang chờ được phép xử lý đúng 60 giây. Hãy phân biệt **idle connection**, **request processing** và **health check**.

Nếu load balancer nằm trước Nginx, nó thường quan sát kết nối từ client/CDN đến Nginx. Nếu có một load balancer khác nằm giữa Nginx và ứng dụng, cần thêm một bộ timeout trên hop Nginx → LB → app.

### 3.4. Nginx: các chỉ thị thường dùng

| Chỉ thị | Hướng / giai đoạn | Ý nghĩa chính |
| --- | --- | --- |
| **client_header_timeout** | Client → Nginx | Thời gian nhận toàn bộ request header |
| **client_body_timeout** | Client → Nginx | Khoảng chờ giữa hai lần đọc request body |
| **send_timeout** | Nginx → Client | Khoảng chờ giữa các lần ghi response tới client |
| **keepalive_timeout** | Client connection | Thời gian chờ request tiếp theo trên kết nối keepalive |
| **proxy_connect_timeout** | Nginx → upstream | Thời gian thiết lập kết nối tới upstream |
| **proxy_send_timeout** | Nginx → upstream | Khoảng chờ giữa các lần ghi request tới upstream |
| **proxy_read_timeout** | Upstream → Nginx | Khoảng chờ giữa các lần đọc response từ upstream |
| **resolver_timeout** | Nginx → DNS | Thời gian chờ DNS resolver |
| **proxy_next_upstream_timeout** | Retry | Cửa sổ cho phép chuyển sang upstream kế tiếp |

Các chỉ thị có thể đặt ở những ngữ cảnh Nginx được tài liệu quy định; thường cần kiểm tra hiệu lực trong **http**, **server** và **location**. Không giả định một giá trị khai báo ở nơi khác đã được kế thừa nếu có cấu hình cục bộ ghi đè.

### 3.5. Ứng dụng và dependency

Ứng dụng nên có deadline riêng cho xử lý request tổng thể, truy vấn database, gọi service khác, đợi message queue/cache và các thao tác I/O dài.

Deadline ứng dụng nên để ứng dụng có cơ hội **trả lỗi có kiểm soát trước khi proxy bỏ chờ**. Nếu Nginx đóng kết nối trước, ứng dụng có thể tiếp tục chạy, giữ worker/DB connection và hoàn tất một side effect mà client không nhận được kết quả.

Ví dụ: API deadline 15 giây; query DB tối đa 5 giây; service dependency tối đa 4 giây; phần còn lại dành cho xử lý và trả response. Các con số phải được đo và phân bổ theo dependency thực, không nhất thiết cộng đơn giản nếu các thao tác chạy song song.

## 4. Xây dựng ngân sách timeout

Giả sử đường đi là:

```text
Client -> CDN -> Edge Load Balancer -> Nginx -> Application
```

Với API đọc thông thường, có thể bắt đầu bằng ngân sách minh họa:

| Thành phần | Ví dụ | Loại giới hạn | Vai trò |
| --- | ---: | --- | --- |
| Client | 30s | Deadline tổng | Tổng thời gian client sẵn sàng chờ |
| CDN | 26s | Origin response / theo provider | CDN ngừng chờ origin trước client deadline |
| Edge LB | 23s | Idle/response tùy LB | Giới hạn hop từ LB tới Nginx |
| Nginx | 18s | proxy_read_timeout | Chờ khoảng im lặng từ upstream |
| Application | 15s | Deadline xử lý tổng | Trả kết quả/lỗi có kiểm soát trước Nginx |
| DB query | 5s | Query deadline | Không giữ truy vấn vô hạn |

Đây là **một ví dụ thiết kế**, không phải giá trị mặc định hay khuyến nghị cho mọi hệ thống. Các lớp ở ngoài có margin lớn hơn để lớp trong có cơ hội kết thúc và trả response. Với Nginx, **proxy_read_timeout 18s** là idle timeout; không phải deadline tổng 18 giây cho mọi response.

Nếu edge LB timeout được đo theo khoảng im lặng, ứng dụng cần trả dữ liệu hoặc kết thúc sớm hơn idle limit của LB. Nếu CDN có giới hạn tổng response, việc gửi heartbeat không nhất thiết kéo dài deadline tổng đó. Phải phân biệt semantics thực tế của từng nhà cung cấp.

### 4.1. Dành margin giữa các tầng

Không đặt mọi tầng đúng 10 giây. Khi nhiều timeout bằng nhau, thứ tự đóng kết nối có thể phụ thuộc scheduler, mạng và sai khác đồng hồ.

Có thể dành margin cho Nginx nhận lỗi từ ứng dụng và tạo response, LB nhận response từ Nginx, CDN nhận response từ LB, client nhận body cuối cùng, TLS/network overhead và biến thiên tải.

Margin nên dựa trên phân phối latency thực tế, p95/p99 và mức dao động của hệ thống. Nếu p99 của ứng dụng đã là 14 giây, deadline 15 giây có thể quá sát và tạo nhiều lỗi ở giờ cao điểm.

### 4.2. Đường đi khác thì thứ tự cũng khác

Nếu kiến trúc là:

```text
Client -> CDN -> Nginx -> Internal LB -> Application
```

thì timeout internal LB nằm **sau** Nginx. Không thể bê nguyên bảng trước mà giữ thứ tự. Hãy vẽ lại request path, đặt timeout của từng hop theo đúng chiều kết nối và xác định ai là bên chủ động đóng socket.

### 4.3. Truyền deadline xuống ứng dụng

Nếu client gửi deadline 30 giây nhưng request mất 4 giây qua DNS, TLS, CDN và queue trước khi vào ứng dụng, app không còn đủ 30 giây để xử lý.

Các hệ thống có thể truyền deadline/cancellation context qua giao thức hoặc header được kiểm soát. Tuy nhiên:

- Không tin một header deadline do client tùy ý đặt nếu nó có thể ép backend xử lý vô hạn.
- Xác thực, chuẩn hóa và giới hạn deadline tối đa tại gateway.
- Trừ thời gian đã dùng khi chuyển deadline sang service tiếp theo.
- Khi request bị hủy, truyền cancellation tới DB/worker nếu framework hỗ trợ.
- Nếu không truyền được deadline, dùng timeout nội bộ bảo thủ và giám sát phần việc vẫn chạy sau khi client rời đi.

## 5. Hiểu đúng các timeout HTTP của Nginx

### 5.1. client_header_timeout

```nginx
client_header_timeout 10s;
```

Giới hạn thời gian nhận **toàn bộ request header** từ client. Nếu client gửi header quá chậm hoặc không hoàn tất, Nginx có thể đóng kết nối và trả 408 Request Time-out khi có thể gửi response.

Chỉ thị này không giới hạn thời gian backend xử lý response.

### 5.2. client_body_timeout

```nginx
client_body_timeout 15s;
```

Giới hạn khoảng thời gian giữa hai lần đọc liên tiếp của request body. Đây không phải tổng thời gian upload.

Nếu client gửi dữ liệu đều đặn mỗi 5 giây, upload lớn có thể kéo dài lâu hơn 15 giây mà không vi phạm idle timeout. Nếu client ngừng gửi quá 15 giây, Nginx có thể đóng request.

Với upload lớn, cần phối hợp client upload deadline, CDN/LB request body timeout, **client_body_timeout**, **client_max_body_size** (giới hạn kích thước body, không phải timeout), **proxy_request_buffering**, timeout gửi body tới upstream và giới hạn dung lượng/worker của ứng dụng.

### 5.3. send_timeout

```nginx
send_timeout 15s;
```

Giới hạn khoảng chờ giữa các lần ghi response từ Nginx tới client. Nếu client đọc quá chậm hoặc ngừng đọc, Nginx có thể đóng kết nối.

Đây không phải deadline tổng cho response. Một download dài vẫn có thể tiếp tục nếu client đọc đều và không để khoảng ghi vượt timeout.

### 5.4. keepalive_timeout

```nginx
keepalive_timeout 30s;
```

Đây là thời gian giữ một kết nối HTTP client nhàn rỗi để chờ request kế tiếp. Nó không giới hạn thời gian xử lý request đang chạy.

Ví dụ client nhận response xong và giữ socket để tái sử dụng. Nếu không gửi request mới trong thời gian cấu hình, Nginx có thể đóng kết nối. Đừng đặt **keepalive_timeout** thấp rồi kết luận API đang bị timeout khi backend xử lý lâu.

### 5.5. proxy_connect_timeout

```nginx
proxy_connect_timeout 2s;
```

Giới hạn thời gian thiết lập kết nối tới upstream. Nó không phải thời gian chờ ứng dụng hoàn thành request. Tài liệu Nginx lưu ý giá trị này thông thường không thể lớn hơn 75 giây.

Nếu kết nối TCP được thiết lập nhanh nhưng backend xử lý 20 giây, **proxy_connect_timeout 2s** không phải nguyên nhân của timeout response. Khi đó cần xem **proxy_read_timeout** và deadline ứng dụng.

### 5.6. proxy_send_timeout

```nginx
proxy_send_timeout 10s;
```

Giới hạn khoảng chờ giữa các lần ghi request tới upstream. Thường quan trọng với request body lớn hoặc backend đọc chậm.

Đây không phải tổng thời gian upload hay tổng thời gian xử lý của backend. Nếu backend đọc body chậm, Nginx có thể bị chặn khi gửi dữ liệu và khoảng chờ ghi có thể vượt timeout.

### 5.7. proxy_read_timeout

```nginx
proxy_read_timeout 18s;
```

Giới hạn khoảng chờ giữa các lần đọc liên tiếp từ upstream. Nếu backend không gửi dữ liệu trong khoảng đó, Nginx có thể đóng kết nối và trả 504 Gateway Timeout.

Nó không giới hạn tổng thời lượng response. Với SSE hoặc streaming, backend có thể gửi heartbeat đều đặn để giữ luồng hoạt động, miễn các tầng trung gian khác cũng cho phép.

### 5.8. resolver_timeout

```nginx
resolver_timeout 2s;
```

Giới hạn thời gian Nginx chờ resolver DNS trong các tình huống phân giải runtime. Đây là giai đoạn DNS, không phải thời gian kết nối tới backend hoặc xử lý ứng dụng.

Nếu hostname upstream literal đã được phân giải khi nạp cấu hình, **resolver_timeout** không tự làm cho hostname đó cập nhật động.

### 5.9. proxy_next_upstream_timeout

```nginx
proxy_next_upstream_timeout 3s;
```

Giới hạn cửa sổ thời gian cho phép Nginx tiếp tục chuyển request sang upstream kế tiếp. Nó không phải deadline tổng của request. Số lần thử còn chịu **proxy_next_upstream_tries** và điều kiện retry.

Retry có thể làm tăng tải và độ trễ. Với thao tác ghi không idempotent, retry sau khi request đã gửi tới backend có thể tạo side effect trùng lặp; không bật **non_idempotent** tùy tiện.

## 6. Cấu hình Nginx có ngân sách timeout rõ ràng

Giả sử Nginx nằm sau CDN và edge load balancer, phía sau là ứng dụng HTTP. Ví dụ cấu hình:

```nginx
http {
    client_header_timeout 10s;
    client_body_timeout 15s;
    send_timeout 15s;
    keepalive_timeout 30s;

    upstream app_pool {
        server 127.0.0.1:3201;
        server 127.0.0.1:3202;
        keepalive 16;
    }

    server {
        listen 8080;
        server_name api.lab.test;

        location /api/ {
            proxy_pass http://app_pool;

            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 2s;
            proxy_send_timeout 10s;
            proxy_read_timeout 18s;

            proxy_next_upstream error timeout http_502 http_503;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 3s;
        }
    }
}
```

Đây là ví dụ minh họa cho Nginx được include như cấu hình độc lập trong ngữ cảnh http. Nếu file đã được include bên trong http, chỉ đặt các chỉ thị bên trong, không thêm khối http thứ hai.

Các giá trị có ý nghĩa:

- Client header phải hoàn tất trong 10 giây.
- Request body không được có khoảng ngừng đọc quá 15 giây.
- Nginx không giữ kết nối client nhàn rỗi quá 30 giây để chờ request kế tiếp.
- Kết nối upstream phải thiết lập trong 2 giây.
- Nginx không chờ quá 10 giây giữa các lần ghi request tới upstream.
- Nginx không chờ quá 18 giây giữa các lần đọc response từ upstream.
- Retry chỉ áp dụng cho điều kiện đã liệt kê, tối đa hai attempts và cửa sổ thử peer kế tiếp 3 giây.

**keepalive 16** trong upstream là cache số kết nối upstream idle tối đa theo worker; nó không phải số kết nối active tối đa. Dòng **proxy_set_header Connection ""** hỗ trợ tái sử dụng kết nối HTTP/1.1 tới backend. Không dùng các giá trị này như một bộ timeout thay thế cho timeout xử lý request.

**Cấu hình này không tự đặt deadline tổng 18 giây.** Deadline của client/CDN/LB và ứng dụng vẫn cần được cấu hình ở các tầng tương ứng.

## 7. Ứng dụng nên kết thúc trước proxy

Nếu Nginx chờ response tối đa 18 giây giữa các lần đọc, ứng dụng có thể đặt deadline xử lý tổng 15 giây để có cơ hội trả response có kiểm soát.

```text
Request vào application
  |
  +-- kiểm tra deadline còn lại
  |
  +-- truy vấn DB: tối đa 5s
  |
  +-- gọi service phụ: tối đa 4s
  |
  +-- xử lý và serialize response
  |
  +-- nếu gần deadline: hủy dependency / trả lỗi có kiểm soát
  |
  v
Response về Nginx trước idle gap 18s
```

Cần phân biệt deadline tổng của app với timeout từng dependency. Nếu app đặt DB query timeout 5 giây nhưng cho phép ba lần retry tuần tự, thời gian DB có thể vượt 5 giây nếu timeout được áp dụng mỗi lần. Một deadline tổng cần được truyền qua từng lần thử.

### 7.1. Không để công việc tiếp tục vô hạn sau khi client rời đi

Khi CDN hoặc client đóng kết nối, Nginx có thể ghi 499 hoặc log client prematurely closed connection. Backend có thể vẫn đang tính toán.

Nếu framework hỗ trợ cancellation, hãy truyền tín hiệu hủy xuống DB/HTTP client/background operation. Nếu không, cần deadline nội bộ để request tự kết thúc và giải phóng worker.

Không phải tác vụ nào cũng nên hủy ngay khi client disconnect: ví dụ giao dịch đã commit hoặc background job được chấp nhận cần semantics riêng. Xác định rõ thời điểm side effect và cách client truy vấn kết quả sau timeout.

## 8. Retry, timeout và nguy cơ nhân tải

```text
Client SDK: retry tối đa 2 lần
       |
CDN / gateway: có retry theo policy
       |
Nginx: proxy_next_upstream_tries 2
       |
Application: retry dependency 3 lần
       |
Database / downstream
```

Nếu mỗi tầng retry độc lập, một lỗi backend có thể tạo ra nhiều request hoặc truy vấn hơn đáng kể so với một request ban đầu. Đây là **retry amplification**.

Ví dụ lý thuyết: client thử 2 attempts, Nginx thử 2 attempts, app gọi dependency 3 lần. Một thao tác ban đầu có thể tạo tối đa 2 × 2 × 3 = 12 lượt gọi dependency trong trường hợp xấu, nếu mọi tầng đều thực hiện đủ lượt và không có giới hạn chung.

Để giảm nguy cơ:

- Chỉ một hoặc một số tầng được quyền retry cho từng loại lỗi.
- Giới hạn số attempts và thời gian retry.
- Dùng exponential backoff và jitter ở tầng phù hợp.
- Không retry request không idempotent nếu không có cơ chế chống trùng.
- Giảm tải khi dependency đang quá tải thay vì retry dồn dập.
- Dùng request ID/trace ID để nhìn thấy các attempts thuộc cùng một thao tác.

### 8.1. Retry timeout không đảm bảo request cũ đã dừng

Nếu Nginx timeout chờ backend A rồi thử backend B, backend A có thể vẫn tiếp tục chạy. Khi đó A và B có thể đồng thời thực hiện cùng công việc.

Đối với API ghi, điều này có thể tạo hai side effect. Backend cần idempotency key, deduplication hoặc transaction semantics thích hợp. Nginx không thể xác định chắc chắn backend đã commit hay chưa chỉ từ việc kết nối bị timeout.

### 8.2. Timeout không thay thế circuit breaker

Timeout ngăn một kết nối chờ quá lâu theo điều kiện cấu hình, nhưng không tự động quản lý trạng thái suy giảm của dịch vụ như circuit breaker đầy đủ. Hệ thống cần theo dõi lỗi, latency, concurrency, queue và khả năng phục hồi để quyết định khi nào ngừng gửi tải.

## 9. CDN và load balancer: xác minh semantics

Trước khi đặt timeout cho CDN/LB, trả lời các câu hỏi:

| Câu hỏi | Vì sao cần biết? |
| --- | --- |
| Timeout bắt đầu từ lúc nhận request, mở origin connection hay gửi request tới origin? | Xác định phần thời gian nào đã bị tính |
| Đây là tổng deadline hay idle timeout? | Heartbeat có thể reset idle timeout nhưng không reset deadline tổng |
| Timeout áp dụng cho byte đầu tiên hay toàn response? | Streaming và API response ngắn có hành vi khác |
| Có khác nhau giữa upload và download? | Request body lớn có thể bị giới hạn riêng |
| Có giới hạn khác cho WebSocket/gRPC? | Kết nối dài có semantics riêng |
| LB có retry tự động không? | Có thể nhân số request tới Nginx/backend |
| Khi timeout, LB đóng TCP, trả HTTP 504 hay reset stream? | Ảnh hưởng mã lỗi và cách chẩn đoán |
| Có hỗ trợ connection draining khi deploy? | Tránh cắt request đang xử lý |

Tên setting khác nhau giữa các nhà cung cấp. Đọc tài liệu dịch vụ đang dùng và xác minh bằng request kiểm thử; đừng suy ra từ tên “request timeout” rằng nó là deadline tổng.

### 9.1. CDN timeout ngắn hơn Nginx

Ví dụ Nginx chờ upstream 30 giây nhưng CDN chỉ chờ origin 20 giây. Khi backend mất 25 giây mới trả response, Nginx vẫn chờ, nhưng CDN đã đóng kết nối và client có thể thấy lỗi do CDN tạo.

Nginx có thể tiếp tục xử lý sau khi client-facing connection đã đóng, tùy thời điểm và cơ chế hủy; backend có thể vẫn hoàn tất. Vì vậy cần xem log cả CDN, LB, Nginx và ứng dụng.

### 9.2. LB timeout ngắn hơn app

Nếu LB đóng kết nối tới Nginx sau 10 giây không có dữ liệu, còn app xử lý trong 15 giây, Nginx có thể tiếp tục đợi app dù client phía trước đã rời. Nếu không có cancellation/deadline, tài nguyên vẫn bị chiếm.

### 9.3. LB health check khác request timeout

Health check có interval, timeout, unhealthy threshold và healthy threshold. Chúng quyết định lúc nào target được đưa ra/vào khỏi pool, không phải timeout của một API request. Đặt health check quá ngắn có thể đánh dấu nhầm ứng dụng đang tải cao là unhealthy.

## 10. Streaming, WebSocket và gRPC

### 10.1. Server-Sent Events (SSE)

SSE là response HTTP dài, trong đó server gửi các event theo thời gian. Ví dụ:

```nginx
location /events/ {
    proxy_pass http://app_pool;
    proxy_buffering off;
    proxy_read_timeout 60s;
}
```

**proxy_buffering off** giúp dữ liệu được chuyển tới client sớm hơn, còn **proxy_read_timeout 60s** giới hạn khoảng im lặng giữa các lần đọc từ upstream.

Backend có thể phát heartbeat/comment định kỳ, ví dụ mỗi 15 giây, nếu tất cả các tầng trên đường đi cho phép idle khoảng 60 giây. Heartbeat cần nhỏ và có ý nghĩa với giao thức; đừng gửi dữ liệu giả gây hiểu nhầm nghiệp vụ.

CDN/LB có thể có timeout riêng và có thể áp deadline tổng, nên heartbeat không đảm bảo stream tồn tại vô hạn.

### 10.2. WebSocket

WebSocket giữ một kết nối lâu dài sau HTTP Upgrade. Cần:

- Cấu hình Upgrade/Connection đúng.
- Chọn idle timeout phù hợp ở CDN, LB và Nginx.
- Dùng ping/pong để phát hiện kết nối chết và duy trì hoạt động khi cần.
- Thiết kế reconnect/backoff ở client.
- Xử lý trạng thái session và event khi reconnect.

**proxy_read_timeout** có thể đóng tunnel nếu không có dữ liệu từ upstream trong khoảng cấu hình. Ping từ phía client không nhất thiết reset timeout đọc từ upstream nếu backend không gửi pong; cần hiểu ping/pong đi qua proxy như thế nào.

### 10.3. gRPC

gRPC thường chạy trên HTTP/2 và có deadline ở client/service. Nginx dùng **grpc_pass** và các timeout tương ứng:

```nginx
location / {
    grpc_pass grpc://grpc_pool;
    grpc_connect_timeout 2s;
    grpc_send_timeout 10s;
    grpc_read_timeout 30s;
}
```

**grpc_read_timeout** cũng cần được hiểu theo khoảng thời gian giữa các lần đọc từ upstream, không phải deadline tổng cho toàn RPC. Client gRPC nên truyền deadline; server cần tôn trọng cancellation/deadline. Nếu dùng TLS tới gRPC backend, cần bộ chỉ thị **grpc_ssl_*** tương ứng, không copy nguyên **proxy_ssl_***.

## 11. Upload, download và body buffering

### 11.1. Upload lớn

Với upload, request đi theo chiều client → Nginx → backend. Các yếu tố:

- Client upload deadline và tốc độ mạng.
- CDN/LB request body timeout và giới hạn body size.
- **client_body_timeout** ở Nginx.
- **client_max_body_size** giới hạn kích thước request body.
- **proxy_request_buffering** quyết định Nginx đọc hết body trước hay truyền dần tới upstream.
- **proxy_send_timeout** giới hạn khoảng chờ giữa các lần ghi body tới upstream.
- Deadline xử lý upload của ứng dụng và storage.

Nếu **proxy_request_buffering on**, Nginx có thể đọc body từ client trước rồi mới gửi tới upstream; thời gian upload client vẫn tiêu tốn deadline của request ở các tầng phía trước. Nếu **off**, body có thể được gửi dần tới backend và ảnh hưởng retry khi truyền đã bắt đầu.

### 11.2. Download lớn

Download đi theo chiều backend → Nginx → client. Các yếu tố:

- **proxy_read_timeout** giữa các lần đọc upstream.
- **send_timeout** giữa các lần ghi xuống client.
- CDN/LB response idle timeout hoặc max response duration.
- Client download deadline và tốc độ đọc.
- Buffering và temporary file I/O.

Một file lớn có thể tải lâu hơn timeout tổng thông thường nếu mỗi tầng cho phép và dữ liệu vẫn tiến triển. Nhưng nếu client ngừng đọc, **send_timeout** có thể đóng kết nối.

### 11.3. Không dùng timeout để thay giới hạn dung lượng

**client_max_body_size** là giới hạn kích thước request body, không phải thời gian upload. **proxy_buffer_size** và **proxy_buffers** là bộ đệm response, không phải timeout. **limit_rate** điều chỉnh tốc độ gửi/nhận trong các trường hợp tương ứng, không phải deadline tổng.

Khi điều tra upload bị 413, xem body size limit. Khi bị 408, xem thời gian đọc request. Khi bị 504, xem upstream wait/response. Đừng thay đổi các chỉ thị không cùng chức năng chỉ vì tất cả đều có thể ảnh hưởng một request.

## 12. Lab: backend nhanh, chậm và streaming heartbeat

Lab chạy trên Linux có Nginx, Node.js và curl. Dùng loopback để không mở dịch vụ ra mạng bên ngoài:

| Thành phần | Địa chỉ |
| --- | --- |
| Nginx | **127.0.0.1:18098** |
| Backend Node.js | **127.0.0.1:3201** |
| Host thử nghiệm | **timeout.lab.test** |

### 12.1. Tạo backend Node.js

Tạo file **app.js** trong thư mục lab riêng:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://localhost");

  if (url.pathname === "/fast") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("fast response\n");
    return;
  }

  if (url.pathname === "/slow-first-byte") {
    // Không gửi header/body trong 8 giây.
    setTimeout(() => {
      if (res.destroyed) return;
      res.writeHead(200, { "Content-Type": "text/plain" });
      res.end("response after 8 seconds\n");
    }, 8000);
    return;
  }

  if (url.pathname === "/heartbeat") {
    res.writeHead(200, {
      "Content-Type": "text/event-stream",
      "Cache-Control": "no-cache"
    });

    let count = 0;
    const timer = setInterval(() => {
      if (res.destroyed) {
        clearInterval(timer);
        return;
      }
      res.write("data: tick-" + count + "\n\n");
      count++;
      if (count === 6) {
        clearInterval(timer);
        res.end();
      }
    }, 3000);

    res.on("close", () => clearInterval(timer));
    return;
  }

  if (url.pathname === "/stall-between-chunks") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.write("first chunk\n");

    setTimeout(() => {
      if (!res.destroyed) {
        res.end("second chunk after 8 seconds\n");
      }
    }, 8000);
    return;
  }

  res.writeHead(404, { "Content-Type": "text/plain" });
  res.end("not found\n");
});

server.listen(3201, "127.0.0.1", () => {
  console.log("backend listening on 127.0.0.1:3201");
});
```

Chạy:

```bash
node app.js
```

Kiểm tra backend trực tiếp:

```bash
curl --noproxy '*' -i http://127.0.0.1:3201/fast
```

Đảm bảo backend trả 200 trước khi cấu hình Nginx.

### 12.2. Cấu hình Nginx lab

Giả sử file cấu hình **timeout-lab.conf** được include bên trong ngữ cảnh http:

```nginx
upstream timeout_lab_backend {
    server 127.0.0.1:3201;
}

server {
    listen 127.0.0.1:18098;
    server_name timeout.lab.test;

    client_header_timeout 10s;
    client_body_timeout 15s;
    send_timeout 15s;
    keepalive_timeout 30s;

    location / {
        proxy_pass http://timeout_lab_backend;

        proxy_connect_timeout 2s;
        proxy_send_timeout 10s;
        proxy_read_timeout 5s;

        proxy_buffering off;
    }
}
```

Cổng 18098 chỉ bind loopback. Nếu cổng bị chiếm, chọn cổng khác và đổi đồng bộ trong file cùng lệnh curl.

Kiểm tra và reload:

```bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -lntp
```

Nếu hệ thống không dùng systemd, dùng cơ chế reload phù hợp. Chỉ reload sau khi nginx -t thành công.

### 12.3. Thử response nhanh

```bash
curl --noproxy '*' --connect-timeout 3 --max-time 15 \
  -i --resolve 'timeout.lab.test:18098:127.0.0.1' \
  http://timeout.lab.test:18098/fast
```

Kỳ vọng HTTP 200 nhanh. Đây là baseline để xác nhận Nginx tới backend hoạt động.

### 12.4. Thử chờ byte đầu tiên quá lâu

Backend /slow-first-byte im lặng 8 giây, nhưng Nginx có **proxy_read_timeout 5s**:

```bash
curl --noproxy '*' --connect-timeout 3 --max-time 15 \
  -i --resolve 'timeout.lab.test:18098:127.0.0.1' \
  http://timeout.lab.test:18098/slow-first-byte
```

Dự kiến Nginx trả **504 Gateway Timeout** sau khoảng 5 giây kể từ khi chờ response upstream, thay vì chờ backend đủ 8 giây. Thời gian thực tế có thể lệch do scheduling và thời điểm bắt đầu đọc.

Backend Node.js có thể vẫn chạy timer và cố gửi response sau khi Nginx đã đóng kết nối. Đây là minh họa cho việc timeout proxy không tự đảm bảo ứng dụng đã dừng xử lý.

### 12.5. Thử heartbeat đều đặn

Endpoint /heartbeat gửi một event mỗi 3 giây, tổng thời gian khoảng 18 giây. Nginx có **proxy_read_timeout 5s**:

```bash
curl --noproxy '*' -N --connect-timeout 3 --max-time 25 \
  --resolve 'timeout.lab.test:18098:127.0.0.1' \
  http://timeout.lab.test:18098/heartbeat
```

Dự kiến nhận đủ các event vì khoảng cách giữa các lần đọc nhỏ hơn 5 giây, dù tổng thời gian response lớn hơn 5 giây.

Điều này chứng minh **proxy_read_timeout** là idle timeout giữa các lần đọc, không phải deadline tổng response.

### 12.6. Thử một khoảng im lặng giữa response chunks

Endpoint /stall-between-chunks gửi chunk đầu, sau đó im lặng 8 giây:

```bash
curl --noproxy '*' -N --connect-timeout 3 --max-time 15 \
  -i --resolve 'timeout.lab.test:18098:127.0.0.1' \
  http://timeout.lab.test:18098/stall-between-chunks
```

Dù Nginx đã nhận chunk đầu, khoảng chờ tới chunk thứ hai vẫn vượt 5 giây. Kết nối có thể bị timeout giữa response; client có thể thấy response 200 đã bắt đầu nhưng body không hoàn tất, tùy thời điểm header/body đã được gửi. Đây là khác biệt với /slow-first-byte, nơi Nginx chưa nhận response header và thường có thể trả 504 đầy đủ.

### 12.7. Thử client deadline ngắn hơn backend

Đặt **--max-time 2** cho endpoint /slow-first-byte:

```bash
curl --noproxy '*' --connect-timeout 1 --max-time 2 \
  -i --resolve 'timeout.lab.test:18098:127.0.0.1' \
  http://timeout.lab.test:18098/slow-first-byte
```

Curl có thể hủy transfer sau khoảng 2 giây, trước khi Nginx chạm **proxy_read_timeout 5s**. Nginx có thể ghi trạng thái client đóng kết nối, thường được log là 499. Backend có thể vẫn tiếp tục timer. Đây là bằng chứng client deadline và proxy idle timeout là hai giới hạn khác nhau.

### 12.8. Thử thay đổi timeout có kiểm soát

Thay **proxy_read_timeout 5s;** thành **proxy_read_timeout 10s;**, kiểm tra nginx -t, reload và gọi lại /slow-first-byte. Dự kiến backend có thời gian trả sau 8 giây và request thành công.

Sau đó đặt lại 5 giây. Ghi lại status, thời gian, log và trạng thái backend để so sánh. Chỉ thay đổi một biến trong mỗi phép thử để kết quả dễ giải thích.

## 13. Đọc status và log theo đúng tầng

| Status / dấu hiệu | Ý nghĩa thường gặp | Nơi cần kiểm tra |
| --- | --- | --- |
| 408 Request Timeout | Nginx không nhận đủ request header/body theo giới hạn | Client upload, client_header_timeout, client_body_timeout |
| 499 trong access log | Client đóng kết nối trước khi Nginx hoàn tất response | Client deadline, CDN/LB timeout, hủy request |
| 502 Bad Gateway | Lỗi kết nối/protocol upstream hoặc response không hợp lệ | proxy_connect_timeout, backend listener, error log |
| 504 Gateway Timeout | Nginx chờ upstream quá lâu theo timeout áp dụng | proxy_connect_timeout, proxy_read_timeout, backend |
| 503 Service Unavailable | Có thể do ứng dụng, gateway hoặc upstream policy | App logs, upstream status, retry và capacity |
| Client timeout nhưng Nginx status 200 | Client rời sau khi response đã được tạo/gửi một phần hoặc log không cùng request | Correlation ID, access log, client trace |
| CDN trả 524/504 hoặc mã riêng | CDN timeout theo semantics nhà cung cấp | CDN analytics, origin timeout, Nginx/app log |
| LB reset connection | Idle/response timeout hoặc target bị draining | LB access/target logs, connection lifecycle |

Mã 499 là mã nội bộ thường thấy trong Nginx access log, không phải status chuẩn mà ứng dụng chủ động gửi cho client. Một CDN hoặc load balancer có thể thay đổi mã lỗi mà client quan sát được.

### 13.1. Log format có timing từng upstream

Trong ngữ cảnh http:

```nginx
log_format timeout_trace
    'request="$request" status=$status '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'header_time="$upstream_header_time" '
    'response_time="$upstream_response_time"';
```

Trong server:

```nginx
access_log /var/log/nginx/timeout-trace.log timeout_trace;
```

Các biến giúp tách:

- **request_time**: tổng thời gian Nginx xử lý request.
- **upstream_connect_time**: thời gian kết nối tới upstream.
- **upstream_header_time**: thời gian tới khi nhận response header từ upstream.
- **upstream_response_time**: thời gian nhận response từ upstream.
- **upstream_status**: status của từng attempt nếu có nhiều lần thử.

Nếu có retry, các biến upstream có thể chứa nhiều giá trị. Không ép mọi request thành một upstream attempt duy nhất khi phân tích log.

### 13.2. Correlation ID qua các tầng

Dùng request ID hoặc trace ID nhất quán để nối log từ CDN, LB, Nginx và ứng dụng. Ví dụ Nginx có thể ghi biến **$request_id** và chuyển ID đã được tin cậy tới backend.

Không phản chiếu header request ID do client tùy ý gửi nếu chưa chuẩn hóa. Gateway nên quyết định nguồn ID tin cậy, giới hạn định dạng và bảo đảm cùng một thao tác được nhận diện xuyên suốt retry.

Ví dụ:

```nginx
proxy_set_header X-Request-ID $request_id;
```

Đây là một ID Nginx tạo cho request hiện tại; nếu hệ thống muốn giữ trace ID từ CDN, cần thiết kế quy tắc tin cậy và validate riêng.

### 13.3. Lệnh chẩn đoán

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/timeout-trace.log
```

Đường dẫn log phụ thuộc bản cài và container. nginx -T có thể in hostname, đường dẫn secret hoặc cấu hình nội bộ; kiểm duyệt trước khi chia sẻ.

## 14. Tình huống thực tế và cách phối hợp

### 14.1. API đọc có p99 khoảng 2 giây

Không cần timeout 5 phút chỉ vì muốn tránh 504. Có thể bắt đầu với app deadline 4 giây, Nginx connect 1 giây/read idle 5 giây, LB origin idle 8 giây, CDN origin response 10 giây và client total 12 giây.

Đây chỉ là giả thuyết. Phải kiểm tra p95/p99, thời gian DNS/TLS, queue và biến thiên tải trước khi chọn.

### 14.2. Report chạy 45 giây

Nếu report đồng bộ cần 45 giây, hãy xác định CDN/LB có cho phép response lâu như vậy không. Có thể tăng deadline tổng ở các tầng, nhưng cần đánh giá số worker bị giữ, DB connection, concurrency và retry.

Một lựa chọn khác là chuyển report thành background job: API nhận yêu cầu và trả job ID nhanh, client poll hoặc nhận notification khi hoàn tất. Đây là quyết định kiến trúc, không phải chỉ tăng **proxy_read_timeout** lên 5 phút.

### 14.3. SSE kéo dài nhiều giờ

Không đặt một deadline ngắn nếu giao thức yêu cầu kết nối dài, nhưng phải đặt idle timeout lớn hơn chu kỳ heartbeat ở tất cả các tầng. Client phải reconnect có backoff và có cơ chế resume event nếu cần.

Một CDN có overall response cap vẫn có thể ngắt stream dù heartbeat đều; khi đó phải xem khả năng streaming của gói/dịch vụ, hoặc thiết kế reconnect theo giới hạn của provider.

### 14.4. Upload video lớn

Đặt riêng upload deadline, body idle timeout, body size limit, storage timeout và thời gian xử lý hậu kỳ. Nếu Nginx buffer request vào disk, theo dõi dung lượng temp path và I/O. Nếu stream trực tiếp tới backend, backend phải có khả năng đọc body đều và xử lý disconnect.

### 14.5. Backend chậm bất thường

Nếu backend thường trả 2 giây nhưng đột ngột mất 20 giây, tăng timeout không phải phản ứng đầu tiên. Kiểm tra CPU, DB, queue, dependency, connection pool và saturation. Timeout quá dài có thể giữ worker và connection lâu hơn, làm sự cố lan rộng.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| **proxy_read_timeout 10s** giới hạn response tối đa 10 giây | Sai: giới hạn khoảng im lặng giữa các lần đọc upstream |
| **keepalive_timeout 30s** giới hạn API xử lý 30 giây | Sai: áp dụng cho kết nối client nhàn rỗi giữa các request |
| Client chờ 60 giây nên CDN cũng chờ 60 giây | Sai: mỗi tầng có giới hạn độc lập |
| **proxy_connect_timeout** là thời gian app xử lý | Sai: nó giới hạn thiết lập kết nối upstream |
| **proxy_send_timeout** là tổng thời gian upload | Sai: giới hạn khoảng chờ giữa các lần ghi tới upstream |
| **client_body_timeout** là deadline toàn bộ upload | Sai: là khoảng chờ giữa các lần đọc body |
| **proxy_next_upstream_timeout** là deadline request | Sai: là cửa sổ thời gian cho phép chuyển peer |
| Gửi heartbeat làm mọi CDN timeout không bao giờ xảy ra | Sai: heartbeat chỉ giúp với idle timeout phù hợp, không vượt overall cap |
| Nginx timeout nghĩa backend đã dừng | Sai: backend có thể vẫn xử lý sau khi client/proxy ngắt |
| 504 luôn do ứng dụng trả | Sai: Nginx/CDN/LB có thể tạo 504 |
| Tăng tất cả timeout sẽ tăng độ tin cậy | Sai: có thể giữ tài nguyên quá lâu và làm sự cố lan rộng |
| Retry luôn làm giảm lỗi | Sai: retry có thể nhân tải và lặp side effect |
| **client_max_body_size** là timeout upload | Sai: đó là giới hạn kích thước request body |
| 499 là response HTTP chuẩn từ backend | Sai: thường là mã log nội bộ của Nginx khi client đóng kết nối |

## 16. Bài tập vận dụng

### Bài 1 — Vẽ lại đường đi timeout

Vẽ chuỗi Client → CDN → Load balancer → Nginx → App → DB. Với mỗi hop, ghi timeout tổng, connect timeout, idle timeout và retry nếu có. Xác định ai đóng kết nối đầu tiên trong trường hợp app chờ DB 20 giây.

### Bài 2 — Tính ngân sách deadline

Cho client deadline 30 giây, CDN origin timeout 26 giây, LB idle timeout 23 giây, Nginx **proxy_read_timeout 18s**, app deadline 15 giây. Giải thích vì sao đây là thứ tự hợp lý cho API response một lần, và vì sao không thể suy ra tổng thời gian request luôn nhỏ hơn 18 giây từ **proxy_read_timeout**.

### Bài 3 — Phân biệt idle timeout và overall deadline

Chạy /slow-first-byte, /heartbeat và /stall-between-chunks trong lab. Ghi thời gian và status. Giải thích vì sao response tổng 18 giây có thể thành công khi heartbeat mỗi 3 giây, nhưng khoảng im lặng 8 giây lại làm timeout.

### Bài 4 — Client rời trước Nginx

Dùng curl **--max-time 2** gọi endpoint mất 8 giây mới trả response. Quan sát Nginx access log và backend log. Giải thích tại sao backend có thể vẫn hoàn tất sau khi client timeout, và cách truyền cancellation/deadline xuống ứng dụng.

### Bài 5 — Upload và download

Thiết kế timeout cho upload 2 GB và download file 5 GB. Phân biệt **client_body_timeout**, **proxy_send_timeout**, **proxy_read_timeout**, **send_timeout**, **client_max_body_size** và deadline của client. Không chọn một con số chung cho tất cả.

### Bài 6 — Streaming và CDN

Một SSE gửi heartbeat mỗi 15 giây; CDN idle timeout là 20 giây, LB idle timeout là 30 giây và Nginx **proxy_read_timeout 60s**. Phân tích khoảng margin và các rủi ro nếu scheduler/network jitter làm heartbeat trễ. Sau đó giả sử CDN còn overall response cap 10 phút; giải thích tại sao heartbeat không giữ kết nối vô hạn.

### Bài 7 — Retry amplification

Client retry 2 attempts, Nginx retry 2 attempts, app retry DB 3 attempts. Tính số lượt gọi DB tối đa theo giả định mọi tầng đều thử đủ. Đề xuất một retry budget hợp lý hơn và cách chống duplicate side effect cho POST.

### Bài 8 — Thiết kế runbook

Viết quy trình khi client thấy 504: thu request ID, kiểm tra CDN/LB logs, Nginx status/timing, upstream address/status, app deadline, DB latency. Xác định dấu hiệu phân biệt timeout DNS, connect, read, app và client disconnect.

### Tiêu chí nghiệm thu

- Phân biệt deadline tổng với idle timeout.
- Giải thích đúng từng chỉ thị timeout HTTP của Nginx và chiều dữ liệu.
- Đặt ngân sách theo đúng thứ tự các tầng của kiến trúc thực tế, có margin.
- Không nhầm **proxy_read_timeout** với deadline tổng response.
- Hiểu CDN/LB có semantics khác nhau và phải kiểm tra tài liệu provider.
- Biết app cần deadline/cancellation để không tiếp tục giữ tài nguyên sau khi client rời.
- Đánh giá retry, idempotency và retry amplification.
- Kiểm thử delay/heartbeat bằng curl, đọc status/log và giải thích kết quả.

## 17. Tài liệu tham khảo chính thức

- [NGINX Core Module — client_header_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_header_timeout): thời gian nhận request header.
- [NGINX Core Module — client_body_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_body_timeout): khoảng chờ giữa các lần đọc request body.
- [NGINX Core Module — send_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#send_timeout): khoảng chờ giữa các lần ghi response tới client.
- [NGINX Core Module — keepalive_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#keepalive_timeout): thời gian chờ request tiếp theo trên kết nối keepalive.
- [NGINX Proxy Module — proxy_connect_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_connect_timeout): thời gian thiết lập kết nối upstream.
- [NGINX Proxy Module — proxy_send_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_send_timeout): khoảng chờ giữa các lần ghi request tới upstream.
- [NGINX Proxy Module — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout): khoảng chờ giữa các lần đọc response từ upstream.
- [NGINX Proxy Module — proxy_next_upstream_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream_timeout): cửa sổ chuyển sang upstream tiếp theo.
- [NGINX HTTP Log Module](https://nginx.org/en/docs/http/ngx_http_log_module.html): request/upstream timing variables.
- [curl manual](https://curl.se/docs/manpage.html): --connect-timeout, --max-time, --limit-rate và --write-out.
