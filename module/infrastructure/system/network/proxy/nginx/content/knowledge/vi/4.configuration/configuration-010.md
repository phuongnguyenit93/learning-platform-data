# Đơn vị kích thước, thời gian và cách đọc giới hạn cấu hình Nginx

## 1. Vì sao phải đọc đơn vị theo từng directive?

Khi cấu hình Nginx làm web server hoặc reverse proxy, rất nhiều dòng có một số đi kèm ký hiệu ngắn:

```nginx
client_max_body_size 10m;
proxy_read_timeout 60s;
limit_req_zone $binary_remote_addr zone=per_ip:10m rate=60r/m;
proxy_cache_path /var/cache/nginx/public
                 keys_zone=public:20m max_size=2g inactive=30m;
```

Ở đây, **`10m` trong `client_max_body_size` là 10 MiB**, còn **`30m` trong `inactive` là 30 phút**; `60r/m` nghĩa là 60 request mỗi phút. Dù đều chứa chữ `m`, ba giá trị thuộc ba loại đại lượng khác nhau.

Bài thuộc chương **Cấu hình** của module **NETWORK_PROXY_NGINX**. Hiểu các đơn vị giúp người học cấu hình Nginx làm web server, reverse proxy, virtual host, `location`, `upstream`, TLS/HTTPS và kiểm soát giới hạn request một cách dự đoán được. Cách đọc này cũng hữu ích khi quản lý cache, WebSocket, gRPC, logging, chẩn đoán timeout và giới hạn tài nguyên trước backend.

**Nguyên tắc đầu tiên:** không có một cách diễn giải chung cho mọi số trong Nginx. Phải đọc **tên directive, vị trí tham số, ngữ cảnh sử dụng và cú pháp mà directive hỗ trợ** trước khi quy đổi.

Sau bài học, người học có thể:

- Phân biệt byte, KiB, MiB, GiB; giây, mili giây, phút, giờ và các đơn vị đặc biệt.
- Hiểu số không kèm hậu tố và số `0` theo đúng directive.
- Tính giới hạn HTTP request body, buffer, cache, tốc độ, kết nối và timeout.
- Đọc cấu hình nhiều tầng `http`, `server` và `location` mà không nhầm giá trị khai báo với giá trị thực sự áp dụng.
- Dùng phép thử HTTP và log Nginx để xác định một giới hạn có hoạt động đúng ý định.

## 2. Đơn vị dung lượng: byte, k, m và g

Nhiều directive đo **kích thước dữ liệu** của Nginx dùng số nguyên tính bằng byte, có thể hỗ trợ các hậu tố:

| Cách viết | Giá trị theo hệ nhị phân | Quy đổi ví dụ | Lưu ý |
| --- | ---: | --- | --- |
| `1024` | 1.024 byte | 1 KiB | Khi directive nhận kích thước byte |
| `1k` hoặc `1K` | 1.024 byte | 1 KiB | `k` thường chỉ bội số 1.024 |
| `1m` hoặc `1M` | 1.048.576 byte | 1 MiB | Chỉ khi directive đang nhận **dung lượng** |
| `1g` hoặc `1G` | 1.073.741.824 byte | 1 GiB | Dùng khi directive cụ thể hỗ trợ hậu tố `g` |
| `512k` | 524.288 byte | 512 KiB | Không đồng nghĩa 512.000 byte |
| `10m` | 10.485.760 byte | 10 MiB | Không phải 10.000.000 byte |

Các hậu tố được chấp nhận **phụ thuộc vào bộ phân tích giá trị của từng directive**. Chẳng hạn, `max_size=2g` thường dùng cho cache trên đĩa; không nên giả định mọi directive nhận kích thước đều chấp nhận `g`.

Chữ `b`/`B` hay ký hiệu `MB` không phải một định dạng đơn vị tùy ý có thể thêm vào mọi directive Nginx. Hãy dùng chính xác cú pháp của directive đang cấu hình.

### Phân biệt `MiB` và `MB`

Trong đo lường:

- **1 MiB** = 2²⁰ byte = 1.048.576 byte.
- **1 MB** (hệ thập phân) = 10⁶ byte = 1.000.000 byte.

Vì thế, một ngưỡng Nginx `client_max_body_size 10m;` tương ứng khoảng **10,49 MB thập phân**, còn sản phẩm tải lên được giới thiệu “10 MB” có thể sử dụng cách đo khác. Khi giao diện hiển thị giới hạn upload, nên ghi rõ đơn vị để tránh tranh cãi ở sát ngưỡng.

### Hai nơi dùng `m` nhưng mang ý nghĩa hoàn toàn khác

```nginx
client_max_body_size 20m;   # 20 MiB mỗi request body
proxy_read_timeout 20m;     # 20 phút chờ giữa các lần đọc từ upstream
```

Đọc chữ `m` một cách máy móc sẽ dẫn đến cấu hình sai lớn: `20m` ở timeout dài hơn `20s` **60 lần**, trong khi `20m` ở kích thước gấp `20k` **1.024 lần**.

## 3. Đơn vị thời gian và bẫy chữ hoa/chữ thường

Nhiều directive nhận khoảng thời gian trong Nginx hỗ trợ hậu tố như sau:

| Hậu tố | Ý nghĩa thời gian | Ví dụ |
| --- | --- | --- |
| `ms` | mili giây | `200ms` = 0,2 giây |
| `s` | giây | `30s` = 30 giây |
| `m` | phút | `2m` = 120 giây |
| `h` | giờ | `1h` = 3.600 giây |
| `d` | ngày | `1d` = 24 giờ |
| `w` | tuần | `1w` = 7 ngày |
| `M` | tháng quy ước 30 ngày | `1M` = 30 ngày |
| `y` | năm quy ước 365 ngày | `1y` = 365 ngày |

**`m` khác `M` trong ngữ cảnh thời gian.** `1m` là một phút, còn `1M` là một tháng quy ước. Nhưng trong một directive đo dung lượng, `1m` và `1M` có thể cùng nghĩa một MiB. Ngữ cảnh của directive luôn quyết định cách đọc.

Ví dụ:

```nginx
proxy_connect_timeout 5s;
proxy_read_timeout 1m;
client_body_timeout 30s;
keepalive_timeout 65s;
```

Một số bộ phân tích thời gian hỗ trợ dạng ghép như `1h30m`; tuy nhiên, hãy kiểm tra cú pháp và độ phân giải được directive cụ thể cho phép. Viết một đơn vị rõ ràng (`90m`) thường dễ đọc, dễ rà soát hơn.

### Số không có hậu tố có đơn vị gì?

Không có quy tắc “mọi số trần đều là mili giây”. Nhiều directive timeout diễn giải số không hậu tố là **giây**:

```nginx
proxy_read_timeout 60;      # 60 giây
proxy_read_timeout 60s;     # 60 giây; cách viết tự mô tả hơn
```

Trong khi đó, directive thuộc loại đếm hoặc kích thước sẽ hiểu số trần theo đơn vị riêng, ví dụ:

```nginx
worker_connections 1024;    # số kết nối mà một worker có thể mở
client_max_body_size 1024;  # 1.024 byte request body
listen 8080;                # số cổng TCP, không phải thời lượng
```

Một số directive thời gian có độ phân giải mili giây, số khác chỉ chấp nhận giây; cần đọc tài liệu cụ thể trước khi dùng `ms`. Nếu viết `60000` trong một directive mặc định dùng giây và mong đợi “60 giây”, kết quả có thể thành **60.000 giây**.

## 4. Bộ từ vựng: giới hạn nào đang được đo?

Khi gặp một directive chứa số, trước hết xác định nó thuộc nhóm nào:

| Nhóm giới hạn | Ví dụ | Đơn vị/nội dung | Câu hỏi cần trả lời |
| --- | --- | --- | --- |
| Request body | `client_max_body_size 16m` | Byte tối đa của body | Một lần upload có được nhận không? |
| Buffer | `proxy_buffers 8 16k` | Số lượng × dung lượng mỗi buffer | Dữ liệu được giữ trong bộ nhớ thế nào? |
| Timeout | `proxy_read_timeout 60s` | Khoảng thời gian chờ thao tác | Chờ giữa những sự kiện nào? |
| Cache storage | `max_size=2g` | Dung lượng cache trên disk | Cache có vượt ngưỡng dọn dẹp không? |
| Cache metadata | `keys_zone=public:20m` | RAM dùng chung cho chỉ mục | Có đủ không gian lưu metadata không? |
| Request rate | `rate=10r/s` | Request trên giây cho mỗi key | Tốc độ nhận request trung bình? |
| Concurrent connection | `limit_conn perip 10` | Số kết nối/request đồng thời theo zone | Có bao nhiêu trao đổi cùng lúc? |
| Bandwidth | `limit_rate 512k` | Byte/giây trên mỗi request | Response được truyền nhanh tới đâu? |
| Worker capacity | `worker_connections 1024` | Số kết nối worker có thể mở | Đáp ứng đồng thời bị giới hạn bởi gì? |
| HTTP status | `limit_req_status 429` | Mã trạng thái HTTP | Nginx trả mã nào khi từ chối? |

Không nên so sánh `client_max_body_size 10m` với `limit_rate 10m` chỉ bằng con số: trường hợp đầu là **tổng byte trong một request body**, trường hợp sau là **byte mỗi giây khi gửi response**.

## 5. Giới hạn request body và buffer

### `client_max_body_size`

```nginx
server {
    listen 8080;
    server_name upload.example.test;

    client_max_body_size 16m;

    location /upload/ {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

`client_max_body_size 16m;` đặt giới hạn cho **HTTP request body**, không đặt giới hạn kích thước response, tốc độ mạng hay số file có thể lưu. Với request body vượt giới hạn, Nginx thường trả **`413 Content Too Large`** (trước đây thường gọi `413 Request Entity Too Large`). Tùy dữ liệu nhận được và cách client gửi, Nginx có thể phát hiện qua `Content-Length` hoặc khi đọc body.

Trình duyệt và ứng dụng backend cũng có giới hạn riêng: Nginx cho phép tối đa 16 MiB **không bảo đảm** backend chấp nhận 16 MiB. Nếu backend chỉ cho 8 MiB, request dưới ngưỡng Nginx vẫn có thể bị từ chối ở backend.

Giá trị `0` của **riêng `client_max_body_size`** vô hiệu hóa việc kiểm tra giới hạn request body của directive này:

```nginx
client_max_body_size 0;
```

Đó không phải lựa chọn mặc định nên áp dụng cho mọi upload. Vẫn cần quản lý dung lượng disk, giới hạn runtime, timeout, body parsing và bảo vệ backend; `0` ở một directive khác có thể mang nghĩa hoàn toàn khác.

### Kích thước buffer là cơ chế riêng

```nginx
client_body_buffer_size 32k;

proxy_buffer_size 8k;
proxy_buffers 8 16k;
```

- `client_body_buffer_size 32k`: quy mô buffer dùng khi đọc request body; nếu body lớn, Nginx có thể sử dụng tệp tạm tùy cách xử lý.
- `proxy_buffer_size 8k`: kích thước buffer dành cho phần đầu response nhận từ upstream.
- `proxy_buffers 8 16k`: cấu hình **8 buffer, mỗi buffer 16 KiB**, tổng dung lượng phần nhóm đó là 128 KiB; đây không phải “8 × 16 byte”.
- Những buffer không đồng nghĩa một giới hạn tuyệt đối cho kích thước HTTP response. Khi bật buffering, Nginx có thể ghi dữ liệu ra tệp tạm tùy directive và điều kiện.

Buffer quá nhỏ có thể tăng thao tác ghi tệp hoặc gây lỗi nếu header upstream vượt khả năng chứa; buffer quá lớn làm tăng áp lực RAM khi nhiều request đồng thời. Cần đo đặc tính response, số lượng kết nối và hành vi spill-to-disk trước khi tăng đồng loạt.

### Một số directive buffer có hai giá trị khác loại

```nginx
large_client_header_buffers 4 8k;
```

`4` là **số buffer**, `8k` là **dung lượng một buffer**. Với directive này, một request line hoặc một trường header lớn cần thỏa điều kiện giới hạn đối với buffer tương ứng, nên không thể chỉ lấy `4 × 8 KiB` làm kích thước tối đa cho *một* trường header.

## 6. Timeout: phải hỏi “đang chờ giữa hai thao tác nào?”

Trong reverse proxy, một timeout không phải lúc nào cũng là thời gian tối đa cho **toàn bộ request**.

| Directive | Ví dụ | Bắt đầu từ vấn đề nào? | Cách hiểu thực tế |
| --- | --- | --- | --- |
| `client_header_timeout` | `10s` | Đọc header từ client | Chờ client gửi đủ header trong giới hạn |
| `client_body_timeout` | `30s` | Đọc body từ client | Khoảng chờ giữa các thao tác đọc body, không mặc định là tổng thời gian upload |
| `proxy_connect_timeout` | `5s` | Nginx kết nối upstream | Giới hạn thời gian thiết lập kết nối tới backend |
| `proxy_send_timeout` | `30s` | Nginx gửi request tới upstream | Khoảng chờ giữa các thao tác ghi request, không mặc định là tổng thời gian upload |
| `proxy_read_timeout` | `60s` | Nginx nhận response từ upstream | Khoảng chờ giữa các thao tác đọc từ upstream, không phải timeout tổng của response |
| `send_timeout` | `30s` | Nginx gửi response tới client | Khoảng chờ giữa các thao tác ghi về client |
| `keepalive_timeout` | `65s` | Giữ kết nối client sau request | Thời gian nhàn rỗi cho kết nối keep-alive |
| `ssl_session_timeout` | `10m` | Tái sử dụng phiên TLS | Thời hạn sử dụng lại session theo cấu hình |

### Ví dụ: response mất hai phút có nhất thiết vượt `proxy_read_timeout 60s`?

Không. Nếu backend streaming dữ liệu liên tục, và **không có khoảng ngắt giữa hai lần đọc vượt 60 giây**, Nginx vẫn có thể hoàn thành response kéo dài hai phút hoặc hơn. Nhưng nếu upstream không gửi bất kỳ dữ liệu nào trong hơn 60 giây kể từ lần đọc trước, Nginx có thể hết thời gian chờ và trả lỗi hoặc đóng kết nối tùy thời điểm xử lý.

Đây là điều cần chú ý khi proxy cho ứng dụng trả báo cáo lâu, sự kiện streaming, WebSocket hoặc các HTTP API cần thời gian xử lý lớn.

### Ví dụ: tổng upload dài không đồng nghĩa vi phạm `client_body_timeout`

Một client truyền file lớn qua mạng chậm nhưng vẫn đều đặn có thể hoàn thành sau vài phút dù `client_body_timeout 30s`, miễn là không có khoảng chờ đọc body vượt ngưỡng tương ứng. Muốn giới hạn **tổng thời lượng** request phải xem thêm những cơ chế phù hợp ở tầng ứng dụng, load balancer hoặc kiến trúc triển khai.

### Cẩn trọng khi thay timeout

- Tăng `proxy_read_timeout` có thể giúp request dài hợp lệ, nhưng cũng giữ các kết nối với backend bị treo lâu hơn.
- Giảm timeout có thể phát hiện upstream chậm sớm hơn, nhưng cũng gây lỗi với các request streaming/chậm đúng thiết kế.
- Timeout của Nginx chỉ là một tầng: CDN, load balancer, ingress, ứng dụng và client có thể có giới hạn riêng.
- Các đường WebSocket/gRPC cần hiểu timeout và keepalive theo cách trao đổi dữ liệu của giao thức, thay vì chỉ sao chép con số từ HTTP request ngắn.

## 7. Giới hạn tốc độ request: `limit_req_zone` và `limit_req`

Nginx dùng module `ngx_http_limit_req_module` để kiểm soát **tốc độ xử lý request theo một key**. Thông thường, key là IP client đã xác định đáng tin cậy.

Ví dụ:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=req_per_ip:10m rate=10r/s;

    server {
        listen 8080;

        location /api/ {
            limit_req zone=req_per_ip burst=20 nodelay;
            limit_req_status 429;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
```

Cách đọc chính xác:

- `$binary_remote_addr`: key theo địa chỉ IP; địa chỉ thực tế phụ thuộc proxy trung gian và cấu hình real IP tin cậy.
- `zone=req_per_ip:10m`: cấp **10 MiB shared memory** cho trạng thái giới hạn theo key. `10m` **không phải** 10 phút hay 10 request.
- `rate=10r/s`: tốc độ giới hạn trung bình **10 request/giây trên mỗi key**.
- `burst=20`: cho phép mức dư đột biến theo cơ chế tính vượt của bộ giới hạn, không có nghĩa “cho thêm 20 request/giây vĩnh viễn”.
- `nodelay`: các request vượt nhịp cơ bản nhưng còn trong ngưỡng burst có thể được xử lý ngay, trong khi trạng thái giới hạn vẫn được ghi nhận; request vượt ngưỡng sẽ bị từ chối.
- `limit_req_status 429`: chọn mã HTTP 429 khi request bị từ chối bởi `limit_req`. Mặc định của module là mã khác (thường 503) nếu không chỉnh.

Nginx dùng cơ chế tương tự **leaky bucket**; số request được chấp nhận ngay tại một thời điểm có thể lớn hơn `rate` nhờ `burst`. Không được coi `rate=10r/s` là phép kiểm cứng “mỗi giây chỉ có đúng 10 request”, bất kể lịch sử truy cập.

### `r/s` khác `r/m`

| Ví dụ | Ý nghĩa | Tốc độ trung bình tương đương |
| --- | --- | --- |
| `rate=10r/s` | 10 request/giây | 600 request/phút |
| `rate=60r/m` | 60 request/phút | 1 request/giây |
| `rate=120r/m` | 120 request/phút | 2 request/giây |

`r/m` là request **per minute**, không phải “request trên mỗi MiB”. Cũng không được viết `rate=1m` với hy vọng nói “một triệu request”; cú pháp rate là riêng của directive.

Có thể theo dõi hoạt động giới hạn trước khi chặn thật bằng `limit_req_dry_run on;` ở phiên bản hỗ trợ, rồi đọc log; cần nhớ rằng dry run không từ chối request như khi bật cưỡng chế.

### Key và số replica ảnh hưởng hiệu lực

Khi Nginx đặt sau CDN/load balancer, `$remote_addr` có thể là địa chỉ của proxy phía trước. Nếu lấy nhầm key này, tất cả client có thể bị gộp chung. Cần cấu hình `set_real_ip_from` và nguồn IP thực (`real_ip_header`) **chỉ với proxy tin cậy**, vì header client gửi tùy ý có thể bị giả mạo.

Nếu có nhiều instance Nginx độc lập, mỗi instance thường có trạng thái `limit_req_zone` riêng. Giới hạn 10 r/s trên **mỗi instance** không tự biến thành 10 r/s **toàn cụm**. Với nhu cầu rate limiting toàn hệ thống, cần thiết kế bổ sung.

## 8. Giới hạn số kết nối và tốc độ truyền dữ liệu

### `limit_conn` đo mức đồng thời, không đo request mỗi giây

```nginx
http {
    limit_conn_zone $binary_remote_addr zone=conn_per_ip:10m;

    server {
        listen 8080;

        location /download/ {
            limit_conn conn_per_ip 10;
            limit_conn_status 429;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
```

- `zone=conn_per_ip:10m`: vùng **RAM dùng chung 10 MiB** lưu trạng thái theo key.
- `limit_conn conn_per_ip 10`: áp dụng giới hạn **10 kết nối đồng thời** được tính theo cơ chế module cho cùng key.
- Mức đồng thời khác với `rate=10r/s`. Một client có thể gửi nhiều request ngắn trong một giây nhưng duy trì rất ít request đồng thời; ngược lại, một client mở nhiều request dài có thể vượt giới hạn đồng thời dù rate thấp.

`limit_conn` chỉ tính các kết nối khi request đã được Nginx xử lý tới giai đoạn phù hợp (sau khi đọc đủ request header). Với HTTP/2 và HTTP/3, các request đồng thời trên cùng một kết nối vận chuyển có thể được tính riêng theo cơ chế module; vì vậy không đơn giản quy đổi “10 kết nối” thành “10 socket TCP”.

### `limit_rate` đo byte mỗi giây

```nginx
location /download/ {
    limit_rate_after 1m;
    limit_rate 512k;
}
```

- `limit_rate_after 1m`: sau khi đã truyền lượng dữ liệu được xác định bởi directive (ví dụ 1 MiB), bắt đầu áp dụng rate limit.
- `limit_rate 512k`: giới hạn tốc độ truyền response xấp xỉ **512 KiB/giây cho mỗi request** (524.288 byte/giây).
- Giá trị này không đồng nghĩa **512 kilobit/giây**. Đổi sang bit/giây: 512 KiB/s × 8 ≈ 4,19 Mbit/s theo hệ thập phân.

Vì `limit_rate` được áp dụng **theo request**, client tải nhiều request song song có thể đạt tổng băng thông cao hơn ngưỡng mỗi request. Muốn kiểm soát tổng băng thông theo client hoặc toàn cụm cần xem thêm các cơ chế quản trị mạng thích hợp.

## 9. Giới hạn tài nguyên worker: số kết nối không phải dung lượng RAM

Ví dụ trong ngữ cảnh main/events:

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    keepalive_timeout 65s;
}
```

- `worker_processes auto` để Nginx xác định số worker theo tài nguyên xử lý được phát hiện; **`auto` không phải một đơn vị kích thước hoặc thời gian**.
- `worker_connections 1024` giới hạn số kết nối mà **mỗi worker** có thể mở (bao gồm kết nối với upstream và các kết nối khác được worker quản lý), không phải số HTTP request/giây.
- Giới hạn thực tế còn chịu ảnh hưởng bởi file descriptor của hệ điều hành, `worker_rlimit_nofile`, tài nguyên CPU/RAM, TLS và số socket Nginx cần cho mỗi request.

Không nên suy luận rằng 4 worker × 1.024 connections = chắc chắn phục vụ đồng thời 4.096 client reverse proxy. Một request proxy có thể chiếm **một kết nối tới client và một kết nối tới upstream**, bên cạnh các kết nối giữ sống và tài nguyên khác. Số client thực tế có thể thấp hơn phép nhân đơn giản.

## 10. Cache: phân biệt RAM, disk, thời gian lưu và số mục

Một cấu hình cache phổ biến cho reverse proxy:

```nginx
proxy_cache_path /var/cache/nginx/public
                 levels=1:2
                 keys_zone=public_cache:20m
                 max_size=2g
                 inactive=30m
                 use_temp_path=off
                 manager_threshold=200ms
                 manager_sleep=50ms
                 loader_threshold=200ms;
```

Cách đọc từng phần:

| Tham số | Giá trị | Đại lượng | Tác động |
| --- | --- | --- | --- |
| `keys_zone=public_cache:20m` | 20 MiB | RAM dùng chung | Lưu metadata/chỉ mục các entry cache |
| `max_size=2g` | 2 GiB | Dung lượng cache trên đĩa | Cache manager dọn theo chính sách khi cần |
| `inactive=30m` | 30 phút | Thời gian không được truy cập | Entry không dùng có thể bị loại |
| `manager_threshold=200ms` | 200 mili giây | Giới hạn thời gian một đợt dọn | Điều tiết công việc cache manager |
| `manager_sleep=50ms` | 50 mili giây | Khoảng nghỉ giữa các đợt | Điều tiết tần suất xử lý |
| `loader_threshold=200ms` | 200 mili giây | Giới hạn một đợt nạp metadata | Điều tiết cache loader |

**`keys_zone` và `max_size` là hai vùng tài nguyên khác nhau.** 20 MiB cho metadata không có nghĩa nội dung response bị giới hạn 20 MiB. Nội dung cache chủ yếu nằm trong file trên disk.

**`inactive` không phải TTL của response.** Ví dụ:

```nginx
location /public/ {
    proxy_pass http://127.0.0.1:3000;
    proxy_cache public_cache;
    proxy_cache_valid 200 10m;
}
```

`proxy_cache_valid 200 10m` đặt thời gian fresh 10 phút cho response mã 200 trong những trường hợp header/policy không ghi đè hoặc ngăn cache; còn `inactive=30m` quyết định khi nào entry ít được truy cập có thể bị dọn khỏi cache, kể cả nếu nó vẫn còn fresh.

`max_size` cũng không phải quota cứng được thực thi tức thời: Nginx cache manager xử lý dọn file theo nhiều lượt, nên dữ liệu có thể vượt ngưỡng tạm thời. Khi triển khai cần giám sát filesystem và không dựa duy nhất vào con số `max_size`.

### Đơn vị trong cache không phải một hệ duy nhất

Trong cùng directive `proxy_cache_path`:

- `keys_zone=:20m` là **MiB RAM**.
- `max_size=2g` là **GiB disk**.
- `inactive=30m` là **phút**.
- `manager_sleep=50ms` là **mili giây**.

Vì vậy, đọc toàn bộ dòng chỉ bằng “m là mega” sẽ sai ở ít nhất một tham số.

## 11. Ngữ cảnh và kế thừa: tìm đúng giá trị đang có hiệu lực

Một directive có thể xuất hiện ở nhiều ngữ cảnh. Đối với những directive hỗ trợ cấu hình nhiều cấp, giá trị đặt trong `location` thường được dùng thay cho giá trị kế thừa từ `server` hoặc `http`, theo quy tắc riêng của directive/module.

```nginx
http {
    client_max_body_size 4m;
    proxy_read_timeout 30s;

    server {
        listen 8080;
        server_name api.example.test;

        client_max_body_size 8m;

        location /api/ {
            proxy_pass http://127.0.0.1:3000;
            proxy_read_timeout 90s;
        }

        location /upload/ {
            client_max_body_size 32m;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
```

Với ví dụ này:

| Request vào Nginx | Body limit dự kiến | Proxy read timeout dự kiến |
| --- | --- | --- |
| `/api/items` | 8 MiB, từ `server` | 90 giây, từ `location /api/` |
| `/upload/file` | 32 MiB, từ `location /upload/` | 30 giây, kế thừa từ `http` |
| Một `server` khác không ghi đè | 4 MiB, nếu được kế thừa | 30 giây, nếu được kế thừa |

Đây là diễn giải cho các directive cụ thể trong ví dụ. **Không nên tổng quát rằng mọi directive Nginx đều kế thừa theo cùng một quy tắc.** Chẳng hạn, `limit_req` có cách kế thừa riêng: các quy tắc ở cấp trên chỉ được thừa kế nếu cấp hiện tại không khai báo quy tắc tương ứng. `proxy_cache_path` được khai báo ở `http`; không chuyển nó nguyên xi vào `location`.

**Vị trí thực của directive phụ thuộc virtual host và thuật toán chọn `location`.** Nếu request đi vào `server` mặc định, bị rewrite, hoặc được xử lý bởi một `location` regex có ưu tiên khác, giới hạn hiệu lực có thể không phải dòng bạn đang nhìn. Khi chẩn đoán, cần xác minh cấu hình đã được include, tên host, cổng và `location` được chọn.

## 12. Một cấu hình thực hành tập trung vào đơn vị

Bài lab sau giả định có backend HTTP đang chạy trên `127.0.0.1:3000` và Nginx được cấu hình với quyền đọc/ghi thư mục cache thích hợp. Cấu hình minh họa ở cấp `http`, **không chèn nguyên khối `http { ... }` vào file đã được include bên trong `http`**.

```nginx
http {
    # Kích thước zone được tính bằng MiB RAM; rate tính theo request/giây.
    limit_req_zone $binary_remote_addr zone=api_per_ip:10m rate=5r/s;
    limit_conn_zone $binary_remote_addr zone=conn_per_ip:10m;

    # Cache metadata trong RAM, nội dung trên disk, inactive là thời gian.
    proxy_cache_path /var/cache/nginx/public
                     levels=1:2
                     keys_zone=public_cache:20m
                     max_size=1g
                     inactive=20m
                     use_temp_path=off;

    log_format limit_diag
        '$remote_addr "$request" status=$status '
        'request_time=$request_time '
        'upstream_time=$upstream_response_time '
        'cache=$upstream_cache_status';

    server {
        listen 8080;
        server_name limits.example.test;

        access_log /var/log/nginx/limits-access.log limit_diag;
        error_log  /var/log/nginx/limits-error.log warn;

        client_max_body_size 16m;
        client_header_timeout 10s;
        client_body_timeout 30s;
        keepalive_timeout 65s;

        location /api/ {
            proxy_pass http://127.0.0.1:3000;

            proxy_connect_timeout 5s;
            proxy_send_timeout 30s;
            proxy_read_timeout 60s;

            limit_req zone=api_per_ip burst=10 nodelay;
            limit_req_status 429;
            limit_conn conn_per_ip 20;
            limit_conn_status 429;
        }

        location /public/ {
            proxy_pass http://127.0.0.1:3000;

            proxy_cache public_cache;
            proxy_cache_key "$scheme$host$request_uri";
            proxy_cache_valid 200 10m;
            proxy_cache_valid 404 30s;

            # Không lưu chung response theo thông tin xác thực của client.
            proxy_cache_bypass $http_authorization $http_cookie;
            proxy_no_cache    $http_authorization $http_cookie;
        }

        location /download/ {
            proxy_pass http://127.0.0.1:3000;
            limit_rate_after 1m;
            limit_rate 512k;
        }
    }
}
```

**Đọc theo nhóm tài nguyên:**

1. `16m` ở `client_max_body_size` là dung lượng tối đa của **request body**.
2. `10s`, `30s`, `65s`, `5s`, `60s` là **thời gian**; nhưng từng timeout đo một khoảng chờ cụ thể.
3. `10m` và `20m` ở `keys_zone`/`zone` là **RAM metadata/trạng thái**.
4. `1g` là **giới hạn mục tiêu cho cache disk**; `20m` ở `inactive` là **20 phút**.
5. `5r/s` là **request/giây theo key**; `burst=10` là **số request vượt nhịp** được cho phép theo cơ chế giới hạn.
6. `limit_conn ... 20` là **giới hạn mức đồng thời theo key**.
7. `limit_rate 512k` là **512 KiB/giây trên mỗi request**; `limit_rate_after 1m` là ngưỡng dữ liệu đã truyền trước khi bắt đầu khống chế tốc độ.

Ví dụ có chủ ý tách `/api/`, `/public/` và `/download/` để thể hiện việc giới hạn được áp dụng theo từng `location`. Trong môi trường thật, cần thêm các quy tắc TLS/HTTPS, virtual host, chính sách header và các điều kiện riêng của backend.

### Kiểm tra cấu hình đã nạp

```bash
sudo nginx -t
sudo nginx -T
```

Chỉ reload nếu kiểm tra cấu hình thành công:

```bash
sudo systemctl reload nginx
```

`nginx -T` in toàn bộ cấu hình hiệu lực, hữu ích khi có `include` và nhiều virtual host; đầu ra có thể chứa dữ liệu vận hành nhạy cảm nên chỉ lưu/chia sẻ theo quyền phù hợp.

## 13. Đọc log và đo thực nghiệm

Một số biến log có đơn vị riêng, không được suy luận từ tên biến:

| Biến | Ý nghĩa | Đơn vị hiển thị |
| --- | --- | --- |
| `$request_time` | Thời gian xử lý request tại Nginx | **Giây**, thường có độ phân giải mili giây, ví dụ `0.250` |
| `$upstream_response_time` | Thời gian nhận phản hồi từ upstream | **Giây**, ví dụ `1.235`, có thể là danh sách giá trị hoặc `-` tùy luồng |
| `$body_bytes_sent` | Byte trong response body gửi về client | **Byte** |
| `$request_length` | Kích thước request (gồm các phần mà biến thống kê) | **Byte** |
| `$status` | HTTP status của response | **Mã trạng thái**, không có đơn vị |
| `$upstream_cache_status` | Kết quả cache như HIT/MISS/BYPASS | **Trạng thái văn bản** |

Ví dụ dòng log giả định:

```text
192.0.2.10 "GET /api/report HTTP/1.1" status=200 request_time=1.245 upstream_time=1.201 cache=-
```

`request_time=1.245` nghĩa là **1,245 giây**, không phải 1,245 mili giây. Không thể kết luận `proxy_read_timeout 1s` chắc chắn phải kích hoạt chỉ vì tổng request_time lớn hơn một giây: timeout đó có ngữ nghĩa khác với tổng thời gian request.

### Bài đo kích thước body

Chuẩn bị hai tệp thử nghiệm tại máy client, một tệp nhỏ hơn 16 MiB và một tệp lớn hơn 16 MiB, rồi gửi đến endpoint backend có hỗ trợ POST:

```bash
curl -i -X POST --data-binary @small-payload.bin \
  http://127.0.0.1:8080/api/upload

curl -i -X POST --data-binary @large-payload.bin \
  http://127.0.0.1:8080/api/upload
```

Kỳ vọng với cấu hình ví dụ: tệp vượt 16 MiB thường nhận `413` từ Nginx. Tệp nhỏ hơn vẫn có thể bị backend từ chối vì lý do nghiệp vụ hoặc giới hạn backend. Tệp thử nghiệm và endpoint phải do người học chuẩn bị trong môi trường lab; các lệnh trên chỉ minh họa cách gửi request.

### Bài đo tốc độ request

Gửi một số request liên tiếp tới `/api/` và xem status/log. Nếu xuất hiện `429`, phân biệt rõ:

- Request bị từ chối bởi `limit_req` hay `limit_conn` (xem ngữ cảnh và log)?
- Request đến từ một key IP hay nhiều key?
- Mức đồng thời có cao không, hay chỉ là các đợt request dồn?
- Proxy/CDN phía trước có làm Nginx nhìn sai địa chỉ nguồn không?

Không suy diễn trực tiếp từ “5 r/s” rằng request thứ sáu trong bất kỳ giây đồng hồ nào chắc chắn bị chặn; `burst` và trạng thái theo thời gian làm kết quả thay đổi.

## 14. Các lỗi diễn giải thường gặp

| Cách hiểu sai | Kết luận đúng |
| --- | --- |
| `client_max_body_size 10m` là 10 phút | Là 10 MiB request body |
| `proxy_read_timeout 10m` là 10 MiB | Là 10 phút chờ giữa các thao tác đọc upstream |
| `inactive=30m` là TTL 30 phút của cache | Là ngưỡng **không được truy cập** 30 phút trước khi entry có thể bị dọn |
| `keys_zone=cache:20m` nghĩa cache lưu được 20 MiB ảnh | Là 20 MiB **shared memory cho metadata**, không phải disk payload |
| `max_size=2g` không bao giờ vượt 2 GiB dù một mili giây | Manager dọn theo đợt; có thể tạm vượt ngưỡng |
| `rate=60r/m` nghĩa 60 request trên mỗi megabyte | Nghĩa 60 request/phút |
| `limit_rate 256k` nghĩa 256 kbit/s toàn máy | Là 256 KiB/s **mỗi request**, khoảng 2,10 Mbit/s |
| `proxy_buffers 8 16k` có 16 buffer, mỗi buffer 8 byte | Là 8 buffer, mỗi buffer 16 KiB |
| `proxy_read_timeout 60s` giới hạn mọi response tối đa 60 giây | Chủ yếu giới hạn **khoảng chờ giữa các thao tác đọc** |
| `worker_connections 1024` nghĩa mỗi worker xử lý được 1.024 client proxy đồng thời | Worker phải dùng kết nối cả đến client lẫn upstream, còn bị giới hạn bởi OS/tài nguyên |
| `limit_conn per_ip 10` đồng nghĩa 10 request mỗi giây | Là giới hạn kết nối/request **đồng thời**, khác giới hạn rate |
| Mọi directive đều hiểu `0` là vô hạn | `0` phụ thuộc từng directive; ví dụ `client_max_body_size 0` tắt kiểm tra kích thước body |
| Chỉ cần sửa giá trị trong một `location` rồi reload là mọi request áp dụng | Phải kiểm tra `server`/`location` thực sự được chọn, quy tắc kế thừa và file include |

### Mô hình xử lý lỗi theo bốn câu hỏi

Khi một cấu hình có đơn vị gây sự cố, đi theo thứ tự:

1. **Đại lượng:** số đó đang đo byte, giây, request/giây, kết nối hay số lượng buffer?
2. **Phạm vi:** áp dụng cho một request, một client/key, một worker, một cache zone hay toàn instance?
3. **Thời điểm:** giới hạn xảy ra ngay lập tức (như body 413), theo nhịp/đợt (cache manager), hay theo khoảng chờ (timeout)?
4. **Vị trí:** directive có nằm đúng `http`/`server`/`location`, có bị ghi đè, không được kế thừa hoặc không được include không?

Trả lời được bốn câu hỏi này thường đủ để khoanh vùng phần lớn lỗi “cấu hình nhìn đúng nhưng hệ thống xử lý khác mong đợi”.

## 15. Bài tập vận dụng

**Bài 1 — Quy đổi.** `client_max_body_size 8m;` tương ứng bao nhiêu byte? `proxy_read_timeout 2m;` tương ứng bao nhiêu giây?

*Gợi ý:* 8 × 1.048.576 = **8.388.608 byte**; 2 × 60 = **120 giây**.

**Bài 2 — Cùng chữ `m`.** Trong cấu hình `keys_zone=api:10m rate=60r/m` và `inactive=30m`, hãy xác định từng đơn vị.

*Gợi ý:* 10 MiB RAM cho zone; 60 request/phút; 30 phút không được truy cập.

**Bài 3 — Timeout.** Backend streaming dữ liệu trong 150 giây, cứ 15 giây gửi một phần; Nginx dùng `proxy_read_timeout 30s`. Có nhất thiết bị timeout vì toàn response dài hơn 30 giây không?

*Gợi ý:* Không; cần xem khoảng chờ giữa các lần đọc upstream. Nếu từng khoảng chờ không vượt ngưỡng và các yếu tố khác bình thường, response dài vẫn có thể hoàn thành.

**Bài 4 — Buffer.** `proxy_buffers 16 8k;` tương đương bao nhiêu buffer và bao nhiêu byte tổng dung lượng nhóm buffer?

*Gợi ý:* 16 buffer × 8 × 1.024 = **131.072 byte** (128 KiB), chưa cộng các buffer/vùng nhớ khác.

**Bài 5 — Bandwidth.** `limit_rate 1m;` có nghĩa tối đa 1 megabit mỗi giây cho toàn bộ server không?

*Gợi ý:* Không. Nó giới hạn khoảng **1 MiB mỗi giây cho mỗi request** khi directive có hiệu lực; tổng băng thông còn phụ thuộc số request đồng thời và chính sách khác.

**Bài 6 — Rate và burst.** `rate=5r/s` với `burst=10 nodelay` có bảo đảm rằng request thứ sáu gửi trong một giây lịch luôn nhận `429` không?

*Gợi ý:* Không. Nginx xét trạng thái rate theo thời gian và `burst` cho phép một mức dư đột biến; `nodelay` thay đổi cách request trong mức cho phép được xử lý tức thời.

**Bài 7 — Cache.** `max_size=1g`, `keys_zone=cache:8m` và `inactive=15m`: hãy nói rõ tài nguyên hoặc thời gian của từng giá trị, và vì sao 8 MiB không phải giới hạn response cache.

*Gợi ý:* 1 GiB disk, 8 MiB RAM metadata, 15 phút không truy cập; nội dung cache nằm trên disk.

**Bài 8 — Kế thừa.** `http` đặt `client_max_body_size 4m`, `server` đặt `8m`, riêng `location /upload/` đặt `32m`. Request đi vào `/upload/` chịu giới hạn nào?

*Gợi ý:* Với cấu hình khớp như mô tả, **32 MiB** ở `location`. Tuy nhiên phải xác minh `server`/`location` thực tế được chọn.

## 16. Kết luận

Trong Nginx, một giá trị như `10m` không tự nói nó là dung lượng hay thời lượng. Ý nghĩa đến từ **directive và vị trí tham số**. Với cấu hình web server và reverse proxy, cần phân biệt ít nhất bốn lớp:

- **Kích thước**: byte, KiB, MiB, GiB; ví dụ request body, buffer, RAM metadata và cache disk.
- **Thời gian**: `ms`, `s`, `m`, `h`; đặc biệt phải đọc timeout theo sự kiện mà nó chờ.
- **Tốc độ/đồng thời**: `r/s`, `r/m`, `limit_rate`, `limit_conn`; mỗi loại đo một hiện tượng khác nhau.
- **Phạm vi cấu hình**: `main`, `events`, `http`, `server`, `location` và các quy tắc kế thừa riêng.

Đọc đúng đơn vị ngay từ đầu giúp chọn ngưỡng hợp lý, tránh mở rộng thời gian chờ quá mức, hạn chế lỗi upload `413`, rate limit sai, hết bộ nhớ, đầy disk cache hoặc chẩn đoán nhầm timeout backend.

### Tài liệu tham khảo chính thức

- [NGINX — Configuring NGINX and NGINX Plus as a Web Server](https://docs.nginx.com/nginx/admin-guide/web-server/web-server/).
- [NGINX — Core module](https://nginx.org/en/docs/ngx_core_module.html): `worker_processes`, `worker_rlimit_nofile` và các directive main.
- [NGINX — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `client_max_body_size`, `client_body_timeout`, `keepalive_timeout`, `limit_rate`, v.v.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): timeout, buffering, cache và `proxy_cache_path`.
- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): `rate`, `burst`, `limit_req_zone`.
- [NGINX — ngx_http_limit_conn_module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html): giới hạn đồng thời theo key.
