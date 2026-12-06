# Phân biệt các biến thời gian request và upstream trong Nginx

Khi điều tra một request chậm qua Nginx, chỉ nhìn HTTP status hoặc tổng thời gian là chưa đủ. Nginx cung cấp các biến thời gian để tách quá trình xử lý ở edge và backend: `$request_time`, `$upstream_connect_time`, `$upstream_header_time` và `$upstream_response_time`.

Bốn biến này đo các khoảng thời gian khác nhau. `$request_time` bao quát vòng đời request ở Nginx từ lúc nhận byte đầu tiên của request đến lúc ghi access log sau khi gửi byte cuối cùng của response cho client. Ba biến `$upstream_*` mô tả từng lần Nginx làm việc với upstream: thiết lập kết nối, nhận response header và nhận hết response. Chúng giúp xác định độ trễ nằm ở client, đường truyền tới backend, thời gian backend tạo header hay quá trình truyền response.

Bài học thuộc chương **Nhật ký** của module **NETWORK_PROXY_NGINX**. Bạn sẽ đọc các biến này trong access log, hiểu cách chúng liên hệ với nhau, phân tích trường hợp retry nhiều upstream, ảnh hưởng của request/response buffering và cache, rồi dùng số liệu để khoanh vùng nguyên nhân chậm.

Sau bài học, bạn có thể:

- Giải thích mốc bắt đầu và kết thúc của từng biến thời gian.
- Phân biệt thời gian xử lý toàn request với thời gian xử lý một upstream attempt.
- Đọc thời gian kết nối, nhận header và nhận toàn bộ response.
- Phân tích các giá trị nhiều lần thử được phân tách bằng dấu phẩy hoặc dấu hai chấm.
- Hiểu ảnh hưởng của upload, download, buffering, keepalive và retry.
- Cấu hình access log ghi timing variables mà không lộ dữ liệu nhạy cảm.
- Đọc một dòng log và xác định hướng điều tra phù hợp.
- Đối chiếu số liệu Nginx với timing phía client mà không nhầm hai mốc đo.

## 1. Bốn biến thời gian đo điều gì?

### 1.1. `$request_time` — thời gian toàn request tại Nginx

`$request_time` là tổng thời gian xử lý request tại Nginx, tính bằng giây với độ phân giải mili giây. Khoảng đo bắt đầu khi Nginx đọc byte đầu tiên của request từ client và kết thúc khi access log được ghi sau khi byte cuối cùng của response đã được gửi tới client.

Do đó, biến này có thể bao gồm:
- Thời gian Nginx nhận request header và request body từ client.
- Thời gian xử lý nội bộ và chọn location.
- Thời gian chờ, kết nối và trao đổi dữ liệu với upstream nếu có.
- Thời gian Nginx gửi response về client.
- Khoảng thời gian bị kéo dài bởi client gửi request chậm hoặc nhận response chậm.

`$request_time` không bao gồm thời gian DNS lookup, TCP connect hoặc TLS handshake của client trước khi gửi HTTP request. Nó bắt đầu khi Nginx đọc byte request đầu tiên. Nếu client tải trang chậm do thiết lập kết nối tới Nginx, timing phía client có thể cao hơn request_time.

### 1.2. `$upstream_connect_time` — thời gian thiết lập kết nối upstream

`$upstream_connect_time` ghi thời gian Nginx thiết lập kết nối với upstream server, tính bằng giây với độ phân giải mili giây. Nếu kết nối upstream dùng SSL/TLS, thời gian handshake TLS giữa Nginx và upstream được tính trong biến này.

Biến này giúp điều tra:
- Đường mạng từ Nginx tới backend.
- TCP handshake và khả năng backend accept connection.
- Firewall, routing, backlog hoặc tình trạng upstream quá tải khi nhận kết nối.
- TLS handshake khi Nginx kết nối HTTPS tới upstream.

Đây là thời gian kết nối **Nginx → upstream**, không phải TLS handshake giữa trình duyệt và Nginx. Nếu client truy cập HTTPS nhưng Nginx proxy tới backend bằng HTTP, TLS của client không nằm trong `$upstream_connect_time`.

### 1.3. `$upstream_header_time` — thời gian nhận response header upstream

`$upstream_header_time` ghi thời gian từ khi bắt đầu một upstream attempt đến khi Nginx nhận được response header hoàn chỉnh từ upstream. Giá trị tính bằng giây với độ phân giải mili giây.

Khoảng này bao gồm thời gian thiết lập kết nối, gửi request tới upstream và chờ upstream trả response header. Vì vậy, nó không phải thời gian CPU thuần của ứng dụng.

Nếu connect time thấp nhưng header time cao, có thể upstream nhận kết nối nhanh nhưng mất nhiều thời gian trước khi gửi header. Nguyên nhân có thể là:
- Ứng dụng xử lý nghiệp vụ hoặc truy vấn database lâu.
- Backend chờ queue, lock hoặc dịch vụ phụ thuộc.
- Request body lớn cần được gửi tới upstream.
- Mạng hoặc upstream truyền request/response header chậm.

### 1.4. `$upstream_response_time` — thời gian nhận toàn bộ response upstream

`$upstream_response_time` ghi thời gian của một upstream attempt từ lúc bắt đầu attempt đến khi Nginx nhận hết response từ upstream, tính bằng giây với độ phân giải mili giây.

Khoảng đo bao gồm quá trình thiết lập kết nối, trao đổi request, chờ response header và đọc response body. Khi upstream trả header nhanh nhưng body lớn hoặc truyền chậm, `$upstream_response_time` có thể lớn hơn đáng kể `$upstream_header_time`.

Biến này đo quá trình Nginx nhận response từ upstream. Nó không nhất thiết bao gồm toàn bộ thời gian Nginx gửi response đó tới client, đặc biệt khi response buffering được bật.

### 1.5. Bảng so sánh nhanh

| Biến | Mốc bắt đầu | Mốc kết thúc | Phạm vi |
|---|---|---|---|
| `$request_time` | Nginx đọc byte đầu tiên từ client | Ghi access log sau khi gửi byte cuối tới client | Toàn request ở Nginx |
| `$upstream_connect_time` | Bắt đầu upstream attempt | Thiết lập kết nối upstream xong | Kết nối tới upstream, gồm TLS handshake upstream nếu có |
| `$upstream_header_time` | Bắt đầu upstream attempt | Nhận đủ response header upstream | Kết nối, gửi request và chờ header |
| `$upstream_response_time` | Bắt đầu upstream attempt | Nhận hết response upstream | Toàn bộ attempt tới upstream |

Các biến upstream được ghi theo từng lần thử upstream. Nếu Nginx không gọi upstream, chẳng hạn phục vụ static file hoặc trả response từ cache HIT, các biến upstream thường hiển thị dấu gạch ngang (`-`) hoặc không có giá trị tương ứng trong log.

## 2. Hiểu quan hệ giữa các mốc thời gian

### 2.1. Dòng thời gian của một request proxy thông thường

Với một request đơn giản không retry, có thể hình dung:

~~~text
Client                  Nginx                         Upstream
  |                       |                               |
  |---- request bytes --->|                               |
  |                       |---- connect ----------------->|
  |                       |<--- connection ready ---------|
  |                       |---- request ----------------->|
  |                       |<--- response headers ---------|
  |                       |<--- response body ------------|
  |<--- response bytes ---|                               |
  |                       |                               |
  |                 ghi access log                        |
  |                       |                               |

$request_time:
  |-------------------------------------------------------|

$upstream_connect_time:
                          |----|

$upstream_header_time:
                          |----------------|

$upstream_response_time:
                          |---------------------------|
~~~

Sơ đồ là mô hình khái niệm. Trong thực tế, request body có thể được buffer trước khi proxy hoặc stream đồng thời tới upstream; response cũng có thể được buffer trước khi gửi tới client. Vì vậy, không nên lấy một phép trừ đơn giản rồi gán toàn bộ phần chênh lệch cho một thành phần cụ thể.

### 2.2. Các mốc upstream có tính tích lũy

Với một lần thử thành công:
- `$upstream_connect_time` đo phần thiết lập kết nối.
- `$upstream_header_time` đo từ đầu attempt tới khi nhận đủ header.
- `$upstream_response_time` đo từ đầu attempt tới khi nhận hết response.

Thông thường, thời gian kết nối là một phần của thời gian tới header; thời gian tới header là một phần của thời gian nhận hết response. Có thể dùng chênh lệch giữa header time và response time để ước lượng giai đoạn đọc body từ upstream.

Ví dụ:

~~~text
upstream_connect_time  = 0.004
upstream_header_time   = 0.120
upstream_response_time = 0.620
~~~

Cách đọc:
- Khoảng 4 ms để thiết lập kết nối upstream.
- Khoảng 120 ms từ đầu attempt tới khi nhận đủ response header.
- Khoảng 620 ms từ đầu attempt tới khi nhận hết response.
- Phần chênh khoảng 500 ms sau khi nhận header chủ yếu phản ánh thời gian nhận response body từ upstream.

Không thể kết luận backend mất đúng 116 ms để chạy code chỉ bằng cách trừ header time cho connect time. Phần đó còn có gửi request, xử lý ở backend, queue, database và truyền header qua mạng.

### 2.3. Vì sao request_time thường lớn hơn upstream_response_time?

`$request_time` bắt đầu từ phía client sớm hơn upstream attempt và kết thúc sau khi response được gửi về client. Nó có thể bao gồm thời gian:
- Client upload request body trước khi Nginx bắt đầu proxy.
- Nginx xử lý request và các internal redirect.
- Gửi dữ liệu response từ Nginx tới client sau khi upstream đã hoàn tất.
- Client nhận dữ liệu chậm hoặc mạng phía client có độ trễ cao.

Vì thế, request_time lớn trong khi upstream_response_time thấp có thể cho thấy thời gian nằm ngoài giai đoạn nhận response upstream. Cần xem buffering, upload/download và mạng client trước khi kết luận.

### 2.4. Không coi các phép trừ là phân rã chính xác

Một số phép so sánh hữu ích:
- `upstream_header_time - upstream_connect_time`: xấp xỉ thời gian từ khi kết nối xong tới khi nhận đủ response header; có thể gồm gửi request và chờ ứng dụng.
- `upstream_response_time - upstream_header_time`: xấp xỉ thời gian nhận response body sau header.
- `request_time - upstream_response_time`: phần thời gian không nằm trong một upstream attempt tương ứng; có thể gồm upload từ client, xử lý Nginx và gửi response tới client.

Các phép trừ chỉ là ước lượng cho một upstream attempt đơn giản. Khi có retry, internal redirect, request streaming hoặc nhiều upstream group, cần đọc từng phần tử tương ứng và hiểu cấu hình buffering. Không lấy tổng request_time trừ một giá trị upstream_response_time bất kỳ rồi gọi đó là thời gian client download.

## 3. Đọc timing trong access log

### 3.1. Tạo log_format riêng

Có thể định nghĩa format ghi cả bốn biến và thông tin upstream:

~~~nginx
http {
    log_format upstream_timing
        'time=$time_iso8601 '
        'client=$remote_addr host=$host '
        'method=$request_method uri="$uri" '
        'status=$status bytes_sent=$body_bytes_sent '
        'request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_header_time="$upstream_header_time" '
        'upstream_response_time="$upstream_response_time" '
        'cache="$upstream_cache_status"';

    access_log /var/log/nginx/upstream-timing.log upstream_timing;
}
~~~

`log_format` được khai báo trong context `http`. `access_log` có thể đặt ở context phù hợp để áp dụng cho server hoặc location mong muốn. Nếu đã có access log format khác, có thể khai báo thêm format riêng và chỉ bật tại virtual host cần điều tra.

Ví dụ dùng `$uri` thay vì `$request` để tránh ghi query string có thể chứa email, token reset hoặc dữ liệu nhạy cảm. Không ghi Authorization, Cookie, session ID hay request body vào timing log.

### 3.2. Ví dụ một dòng log thành công

~~~text
time=2026-12-06T10:20:30+07:00 client=203.0.113.10 host=api.example.test method=GET uri="/v1/products" status=200 bytes_sent=4820 request_time=1.240 upstream_addr="10.0.0.11:8080" upstream_status="200" upstream_connect_time="0.004" upstream_header_time="0.120" upstream_response_time="0.620" cache="-"
~~~

Có thể diễn giải:
- Nginx xử lý toàn request trong khoảng 1,240 giây.
- Kết nối upstream hoàn tất trong 4 ms.
- Response header được nhận sau khoảng 120 ms tính từ đầu upstream attempt.
- Toàn bộ response upstream được nhận sau khoảng 620 ms.
- Phần thời gian còn lại nằm ở các giai đoạn ngoài upstream attempt, chẳng hạn client gửi request, Nginx xử lý hoặc gửi response tới client.

Không khẳng định 620 ms là thời gian backend thực thi nghiệp vụ. Đó là thời gian Nginx đo cho toàn bộ upstream attempt tới lúc nhận hết response.

### 3.3. Giá trị dấu gạch ngang

Khi không có upstream được gọi, các biến `$upstream_*` có thể hiện `-`. Một số trường hợp:
- Nginx phục vụ static file trực tiếp.
- Request được trả từ proxy cache HIT.
- Nginx trả redirect hoặc lỗi nội bộ trước khi proxy.
- Request bị từ chối ở access phase.

Dấu `-` không có nghĩa upstream phản hồi trong 0 ms. Nó cho biết không có giá trị upstream tương ứng để đo. Có thể ghi thêm `$upstream_cache_status` để phân biệt cache HIT, MISS, BYPASS hoặc trạng thái cache khác.

### 3.4. Định dạng thời gian và độ chính xác

Các biến timing dùng đơn vị giây với độ phân giải mili giây. Ví dụ:
- `0.004` tương đương khoảng 4 ms.
- `0.120` tương đương khoảng 120 ms.
- `1.500` tương đương khoảng 1,5 giây.

`0.000` là một khoảng đo được làm tròn theo độ phân giải mili giây, không đồng nghĩa request không tồn tại. Ngược lại, dấu `-` biểu thị không có giá trị timing tương ứng. Khi upstream keepalive tái sử dụng kết nối có sẵn, connect time có thể bằng hoặc gần `0.000` vì Nginx không cần thực hiện một TCP/TLS handshake mới.

Đây là số liệu đo ở Nginx, không phải đồng hồ monotonic có thể cộng trực tiếp với timestamp từ nhiều máy khác nhau. Khi đối chiếu log Nginx, backend và database, hãy đồng bộ thời gian hệ thống (NTP) và phân biệt timestamp sự kiện với duration của từng tầng.

## 4. Nhiều upstream attempt, retry và internal redirect

### 4.1. Một request có thể gọi nhiều upstream

Khi upstream đầu tiên lỗi hoặc timeout, Nginx có thể thử server tiếp theo nếu cấu hình `proxy_next_upstream` cho phép. Một request vì vậy có thể có nhiều giá trị cho:
- `$upstream_addr`
- `$upstream_status`
- `$upstream_connect_time`
- `$upstream_header_time`
- `$upstream_response_time`

Các giá trị tương ứng với từng lần thử upstream và thường được phân tách bằng dấu phẩy. Không giả định mỗi biến chỉ có một số duy nhất.

Ví dụ:

~~~text
upstream_addr="10.0.0.11:8080, 10.0.0.12:8080"
upstream_status="502, 200"
upstream_connect_time="0.002, 0.003"
upstream_header_time="-, 0.090"
upstream_response_time="0.015, 0.280"
~~~

Có thể đọc:
- Nginx thử backend `10.0.0.11:8080` trước, sau đó thử `10.0.0.12:8080`.
- Lần đầu kết thúc với status 502; lần sau trả 200.
- Header time lần đầu là `-` vì chưa nhận được response header tương ứng.
- Lần thử thứ hai nhận header sau khoảng 90 ms và hoàn tất response sau khoảng 280 ms.

Đây là ví dụ minh họa định dạng; số liệu thực tế phụ thuộc nguyên nhân lỗi và phiên bản/cấu hình Nginx.

### 4.2. Đối chiếu các danh sách theo cùng vị trí

Khi đọc một dòng log có nhiều upstream attempt, ghép các phần tử cùng vị trí:
- Phần tử thứ nhất của `upstream_addr` tương ứng phần tử thứ nhất của `upstream_status` và các timing variables.
- Phần tử thứ hai tương ứng lần thử thứ hai.
- Tiếp tục tương tự cho các attempt còn lại.

Không lấy timing đầu tiên của một biến rồi ghép với status cuối cùng của biến khác. Không chỉ lấy giá trị cuối rồi kết luận lần đầu không có vấn đề; chính lần đầu có thể là nguyên nhân gây tăng latency.

### 4.3. Dấu hai chấm và nhiều upstream group

Khi request đi qua các upstream group khác nhau do internal redirect, Nginx có thể phân tách nhóm bằng dấu hai chấm. Dấu phẩy phân tách các server attempt trong cùng nhóm; dấu hai chấm phân tách các nhóm upstream trong quá trình xử lý.

Ví dụ dạng tổng quát:

~~~text
upstream_addr="10.0.0.11:8080, 10.0.0.12:8080 : 10.0.1.20:9000"
upstream_status="502, 200 : 200"
upstream_response_time="0.010, 0.180 : 0.025"
~~~

Dạng này cho biết có nhiều attempt trong một nhóm trước khi request được chuyển sang nhóm upstream khác. Khi phân tích, cần giữ ranh giới nhóm thay vì làm phẳng toàn bộ chuỗi thành một danh sách không phân biệt.

Địa chỉ IPv6 có thể chứa dấu hai chấm bên trong địa chỉ. Vì vậy, không viết parser đơn giản chỉ tách chuỗi tại mọi dấu hai chấm. Hãy dùng parser hiểu định dạng log và biểu diễn upstream address, hoặc xuất log có cấu trúc rõ ràng.

### 4.4. Retry có thể làm request_time tăng

Giả sử upstream đầu tiên mất 800 ms rồi mới thất bại, Nginx mới chuyển sang upstream thứ hai và nhận response sau 100 ms. Người dùng có thể thấy request mất gần một giây hoặc hơn dù backend thứ hai xử lý nhanh.

Khi thấy:
- Nhiều địa chỉ trong `$upstream_addr`.
- Status lỗi ở một attempt trước, rồi status thành công ở attempt sau.
- Tổng request_time cao hơn thời gian attempt thành công cuối.

Hãy kiểm tra retry policy, timeout và sức khỏe của từng upstream. Retry giúp tăng khả năng thành công nhưng cũng có thể làm tăng latency và tải backend nếu không kiểm soát số lần thử.

### 4.5. Không nhầm retry với nhiều request của client

Một dòng access log đại diện cho một request được Nginx ghi log. Nhiều giá trị upstream trong dòng đó thường phản ánh nhiều lần thử hoặc nhiều upstream group cho cùng request, không phải nhiều request độc lập từ client.

Dùng request ID/correlation ID nếu cần nối một request qua Nginx, ứng dụng và các dịch vụ phía sau. Tránh suy luận từ IP và timestamp gần nhau vì một client có thể gửi nhiều request đồng thời.

## 5. Buffering và ảnh hưởng tới timing

### 5.1. Request buffering

Với `proxy_request_buffering on`, Nginx mặc định đọc request body từ client trước khi gửi request tới upstream. Vì vậy, thời gian upload body có thể nằm trong `$request_time` nhưng xảy ra trước khi upstream attempt bắt đầu.

Ví dụ client upload một file lớn qua mạng chậm:
- Nginx mất nhiều giây nhận request body.
- Sau khi body được buffer xong, Nginx mới gửi request tới upstream.
- Upstream xử lý nhanh và trả response trong thời gian ngắn.

Log có thể cho thấy request_time cao nhưng upstream timing thấp. Đây có thể là upload chậm, không phải backend xử lý chậm.

Nếu dùng `proxy_request_buffering off`, Nginx chuyển request body tới upstream ngay khi nhận được. Upload từ client và việc gửi body tới upstream có thể diễn ra đồng thời; do đó, các khoảng đo có thể chồng lấn và phép trừ đơn giản càng khó diễn giải.

### 5.2. Response buffering

Với `proxy_buffering on`, Nginx mặc định có thể đọc response từ upstream vào buffer hoặc file tạm, sau đó gửi dữ liệu tới client. Nếu client nhận chậm, Nginx có thể tiếp tục gửi phần response đã buffer sau khi đã nhận xong response từ upstream.

Khi đó:
- `$upstream_response_time` có thể kết thúc sớm hơn.
- `$request_time` tiếp tục tăng trong lúc Nginx gửi response tới client.
- Chênh lệch lớn có thể liên quan đến client chậm, mạng downstream hoặc response lớn.

Với `proxy_buffering off`, Nginx chuyển response tới client đồng thời với việc đọc từ upstream. Nếu client chậm, backpressure có thể làm quá trình đọc response upstream kéo dài và ảnh hưởng `$upstream_response_time`.

### 5.3. Streaming và response giữ mở lâu

Các endpoint long polling, Server-Sent Events, download lớn hoặc streaming có thể giữ request mở lâu. Nếu upstream gửi header nhanh nhưng body tiếp tục được truyền trong nhiều phút:
- `$upstream_header_time` có thể nhỏ.
- `$upstream_response_time` tăng theo thời gian upstream truyền body.
- `$request_time` tăng cho tới khi Nginx hoàn tất gửi response hoặc request kết thúc.

Với WebSocket, request ban đầu có HTTP upgrade; sau upgrade, vòng đời kết nối không giống response HTTP thông thường. Không dùng bốn biến này như số đo thời lượng session WebSocket. Hãy dùng log kết nối/session hoặc metric chuyên biệt cho vòng đời WebSocket.

### 5.4. Kích thước response và client chậm

Nếu response body lớn, `$upstream_response_time` có thể cao vì Nginx cần nhận nhiều dữ liệu từ upstream. Nếu client downstream chậm, tác động lên timing phụ thuộc response buffering và cách Nginx chuyển dữ liệu.

Khi phân tích, hãy đối chiếu thêm:
- `$body_bytes_sent`: số byte body đã gửi tới client.
- `$request_length`: tổng kích thước request line, header và body đã nhận.
- `$request_completion`: request đã hoàn tất hay chưa.

Không kết luận client chậm chỉ từ request_time cao; cần xem response size, buffering, network và log của upstream.

## 6. Cache và request không có upstream

### 6.1. Cache HIT không có upstream attempt mới

Khi proxy cache trả response HIT, Nginx có thể phục vụ response mà không gọi backend. Trong trường hợp đó:
- `$request_time` vẫn đo toàn bộ thời gian Nginx xử lý và gửi response.
- Các biến `$upstream_*` có thể là dấu gạch ngang hoặc không có giá trị upstream mới.
- `$upstream_cache_status` cho biết trạng thái cache nếu được ghi log.

Ví dụ:

~~~text
status=200 request_time=0.006 upstream_addr="-" upstream_status="-" upstream_connect_time="-" upstream_header_time="-" upstream_response_time="-" cache="HIT"
~~~

Đây là request nhanh được phục vụ từ cache, không phải upstream phản hồi trong 0 ms.

### 6.2. Cache MISS, BYPASS và EXPIRED

Khi cache MISS hoặc EXPIRED, Nginx thường phải gọi upstream để lấy response; khi BYPASS, cache lookup có thể bị bỏ qua theo policy. Do đó, upstream timing có thể xuất hiện.

Không suy luận cache HIT chỉ vì upstream timing là dấu gạch ngang. Request có thể bị Nginx trả trực tiếp, bị từ chối hoặc xử lý theo đường đi khác. Hãy log `$upstream_cache_status`, `$status` và thông tin route để xác định.

### 6.3. Static file và response nội bộ

Static file được Nginx đọc từ disk, redirect nội bộ hoặc response do `return` tạo ra cũng có thể không có upstream. Khi đó, `$request_time` vẫn có ý nghĩa nhưng các biến upstream không có số đo tương ứng.

Nếu cần điều tra static content, hãy bổ sung log phù hợp cho file path, cache headers, file I/O hoặc hệ thống lưu trữ. Bốn biến upstream không thay thế metric của filesystem hoặc disk.

## 7. Đọc log để khoanh vùng nguyên nhân chậm

### 7.1. Ma trận triệu chứng và hướng điều tra

| Dấu hiệu | Khả năng cần kiểm tra | Bước tiếp theo |
|---|---|---|
| `$upstream_connect_time` cao | TCP/TLS handshake upstream, mạng, firewall, backlog hoặc backend accept chậm | Kiểm tra network path, TLS upstream, socket và log backend |
| Connect thấp, `$upstream_header_time` cao | Chờ gửi request, queue, xử lý ứng dụng, database hoặc dependency | Đối chiếu trace ứng dụng, DB query và thời gian nhận request body |
| Header thấp, `$upstream_response_time` cao | Response body lớn hoặc upstream truyền body chậm | Kiểm tra kích thước payload, streaming, disk/object storage và throughput |
| Upstream timing thấp, `$request_time` cao | Upload client, gửi response tới client, buffering hoặc xử lý Nginx ngoài upstream | Đối chiếu request_length, body_bytes_sent, buffering và network client |
| Nhiều upstream attempt, status lỗi rồi thành công | Retry hoặc failover làm tăng tổng thời gian | Xem từng địa chỉ, status, timeout và cấu hình proxy_next_upstream |
| Tất cả timing đều cao | Có thể có nhiều điểm nghẽn đồng thời hoặc backend/network quá tải | So sánh theo route, upstream, thời điểm và tải hệ thống |
| `$upstream_*` là dấu gạch ngang | Không có upstream attempt hoặc log không có giá trị tương ứng | Kiểm tra cache status, static route, access denial và internal redirect |

Đây là ma trận định hướng điều tra, không phải kết luận tự động. Một giá trị cao có thể do nhiều nguyên nhân; cần kết hợp log ứng dụng, network metrics và dữ liệu tải.

### 7.2. Connect time cao

Nếu connect time tăng:
- So sánh theo từng upstream address để xác định backend nào có vấn đề.
- Kiểm tra kết nối TCP, route, firewall, security group và backlog.
- Nếu upstream dùng HTTPS, kiểm tra TLS handshake, certificate chain và cấu hình TLS.
- Kiểm tra backend có quá tải hoặc cạn file descriptor/socket khiến accept chậm không.
- Xem có retry sang server khác sau khi connect thất bại hay không.

Connect time thấp không chứng minh backend khỏe. Backend có thể nhận kết nối nhanh nhưng xử lý request chậm; khi đó header time mới là tín hiệu cần xem.

### 7.3. Header time cao

Nếu connect time thấp nhưng header time cao, Nginx đã thiết lập kết nối tương đối nhanh nhưng chờ lâu để nhận đủ response header. Điều tra:
- Thời gian xử lý route trong ứng dụng.
- Queue worker, thread pool hoặc connection pool.
- Database query, lock và gọi dịch vụ phụ thuộc.
- Request body lớn hoặc upload chậm tới upstream.
- Upstream có gửi header theo kiểu streaming/chunked hay không.

Dùng trace ID để nối log Nginx với trace backend. Nếu backend chỉ ghi log khi xử lý xong, timestamp bắt đầu và kết thúc của request trong ứng dụng sẽ giúp tách thời gian queue khỏi thời gian thực thi.

### 7.4. Response time cao sau khi header đã nhanh

Nếu header time thấp nhưng response time cao, upstream đã bắt đầu trả response sớm nhưng mất lâu để Nginx nhận hết body. Hãy xem:
- Response có kích thước lớn không?
- Backend đọc dữ liệu từ disk, object storage hoặc dịch vụ bên ngoài không?
- Backend stream từng phần với khoảng nghỉ dài không?
- Băng thông và packet loss trên đường Nginx tới upstream.
- Buffering có bị tắt hoặc bị upstream header điều khiển không?

Nếu response nhỏ nhưng khoảng nhận body vẫn dài, kiểm tra backend có flush dữ liệu từng phần, chờ sự kiện hoặc bị block trong lúc stream hay không.

### 7.5. Request time cao nhưng upstream time thấp

Đây là dấu hiệu thường bị chẩn đoán nhầm thành backend chậm. Hãy kiểm tra:
- Client upload body chậm trước khi Nginx bắt đầu upstream attempt.
- Client nhận response chậm sau khi Nginx đã buffer response từ upstream.
- Response body lớn và băng thông downstream thấp.
- TLS/network ở phía client và các proxy trước Nginx.
- Client đóng kết nối sớm; xem status như 499 và log liên quan.
- Nginx xử lý redirect hoặc nội dung không đi qua upstream.

`$request_time` không đo DNS, TCP connect hoặc TLS handshake của trình duyệt tới Nginx. Muốn đo toàn bộ trải nghiệm phía client, cần timing từ browser hoặc công cụ client.

## 8. Đối chiếu với curl và metric phía client

### 8.1. Thu thập timing phía client

Có thể dùng curl để đo một số mốc phía client:

~~~bash
curl -sS -o /dev/null -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' https://api.example.test/v1/products
~~~

Các giá trị:
- `time_namelookup`: thời gian phân giải DNS ở client.
- `time_connect`: thời gian tới khi kết nối TCP tới server hoàn tất.
- `time_appconnect`: thời gian tới khi TLS handshake hoàn tất.
- `time_starttransfer`: thời gian từ lúc curl bắt đầu tới byte đầu tiên của response.
- `time_total`: tổng thời gian curl hoàn tất transfer.

Các mốc curl tính từ phía client và có thể bao gồm DNS, TCP, TLS, proxy phía client hoặc mạng Internet. Chúng không cùng điểm bắt đầu với `$request_time` hoặc `$upstream_header_time` của Nginx.

### 8.2. So sánh đúng phạm vi

Khi đối chiếu:
- Dùng Nginx access log để đo thời gian request sau khi byte đầu tiên tới Nginx.
- Dùng curl/browser để đo trải nghiệm từ client, bao gồm kết nối và TLS tới edge.
- Dùng trace backend để đo thời gian queue, xử lý ứng dụng, database và dependency.
- Dùng metric hệ thống để xem CPU, memory, network, disk và connection pool.

Nếu curl total là 2 giây nhưng Nginx request_time là 1 giây, khoảng chênh có thể nằm trước khi Nginx nhận request hoặc trong kết nối client tới edge. Cần xem timing curl và các proxy trung gian trước khi kết luận.

### 8.3. Đo p50, p95 và p99

Không chỉ xem một request mẫu hoặc giá trị trung bình. Hãy phân tích phân phối timing theo:
- Route và HTTP method.
- Upstream address hoặc upstream group.
- Status code và cache status.
- Kích thước request/response.
- Client network/region nếu có dữ liệu an toàn và hợp lệ.
- Khoảng thời gian trước, trong và sau sự cố.

P50 mô tả mức điển hình; p95/p99 cho thấy tail latency mà một nhóm người dùng gặp phải. Một upstream có p50 tốt nhưng p99 rất cao có thể đang có queue, timeout hoặc retry không ổn định.

Không gộp các phần tử retry thành một số rồi tính percentile như thể chúng là các request riêng. Trước tiên hãy parse mỗi request thành các attempt có thứ tự, sau đó tạo metric theo mục tiêu phân tích.

## 9. Quy trình điều tra một request chậm

Một quy trình có thể lặp lại:

1. Tìm access log theo timestamp, route, status và correlation ID.
2. Đọc `$request_time` để xác định tổng thời gian tại Nginx.
3. Đọc `$upstream_addr` và `$upstream_status` để biết có upstream hay retry.
4. Ghép từng `$upstream_connect_time`, `$upstream_header_time` và `$upstream_response_time` theo đúng thứ tự attempt.
5. Xác định giai đoạn nào chiếm thời gian lớn nhất.
6. Đối chiếu request length, body bytes sent, cache status và buffering.
7. Nối correlation ID với trace/log backend và database.
8. Kiểm tra network/system metrics cùng thời điểm.
9. Đề xuất thay đổi dựa trên bằng chứng, rồi so sánh p95/p99 trước và sau.

### 9.1. Ví dụ: backend xử lý chậm

Log:

~~~text
status=200 request_time=2.400 upstream_connect_time="0.003" upstream_header_time="2.100" upstream_response_time="2.180" upstream_status="200"
~~~

Connect nhanh, nhưng Nginx mất khoảng 2,1 giây từ đầu upstream attempt tới khi nhận header. Đây là dấu hiệu cần xem thời gian queue và xử lý trước khi backend gửi header. Khoảng 80 ms sau header để nhận hết body tương đối nhỏ trong ví dụ.

Bước tiếp theo là đối chiếu trace ứng dụng, database query và dependency. Không kết luận database là nguyên nhân nếu chưa có trace hoặc metric chứng minh.

### 9.2. Ví dụ: client nhận response chậm

Log:

~~~text
status=200 request_time=8.500 upstream_connect_time="0.002" upstream_header_time="0.050" upstream_response_time="0.300" bytes_sent=52428800
~~~

Upstream hoàn tất trong khoảng 300 ms nhưng request_time là 8,5 giây và response khoảng 50 MB đã gửi tới client. Có thể Nginx đã buffer response rồi gửi dần cho client chậm. Kiểm tra proxy buffering, tốc độ downstream, client network và số byte thực tế.

Nếu proxy buffering tắt, client chậm có thể tạo backpressure khiến upstream response time cũng tăng. Cần kiểm tra cấu hình thực tế trước khi chọn giải pháp.

### 9.3. Ví dụ: retry làm tăng latency

Log:

~~~text
status=200 request_time=1.050 upstream_addr="10.0.0.11:8080, 10.0.0.12:8080" upstream_status="504, 200" upstream_connect_time="0.002, 0.003" upstream_header_time="-, 0.080" upstream_response_time="0.810, 0.190"
~~~

Lần thử đầu mất khoảng 810 ms và kết thúc với 504; lần thử thứ hai trả thành công trong khoảng 190 ms. Response cuối là 200 nhưng người dùng vẫn phải chờ hơn một giây. Điều tra upstream đầu tiên, timeout, retry policy và việc retry có làm tăng tải lên các server còn lại không.

## 10. Lab: thu thập và phân tích timing

### 10.1. Cấu hình access log cho lab

Tạo một log format riêng trong context `http`:

~~~nginx
http {
    log_format upstream_timing
        'time=$time_iso8601 '
        'client=$remote_addr host=$host '
        'method=$request_method uri="$uri" '
        'status=$status bytes_sent=$body_bytes_sent '
        'request_length=$request_length '
        'request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_header_time="$upstream_header_time" '
        'upstream_response_time="$upstream_response_time" '
        'cache="$upstream_cache_status"';

    access_log /var/log/nginx/upstream-timing.log upstream_timing;
}
~~~

Dùng hostname, upstream và đường dẫn log của lab. Nếu Nginx chạy trong container, đặt log vào stdout/stderr hoặc volume theo cách triển khai của môi trường. Tránh ghi query string, token, cookie hoặc request body.

### 10.2. Chuẩn bị các endpoint có hành vi khác nhau

Dùng backend thử nghiệm có ít nhất các endpoint sau:
- `/fast`: trả header và body nhỏ ngay.
- `/slow-header`: chờ một khoảng thời gian trước khi gửi response header.
- `/large-body`: gửi response body lớn.
- `/stream`: gửi response thành nhiều phần với khoảng nghỉ.
- `/upload`: nhận request body lớn rồi trả response ngắn.

Các endpoint cần chạy trong lab riêng. Không tạo độ trễ hoặc tải thử trên API production.

### 10.3. Gửi request và lưu timing

~~~bash
curl -sS -o /dev/null https://api.example.test/fast
curl -sS -o /dev/null https://api.example.test/slow-header
curl -sS -o /dev/null https://api.example.test/large-body
curl -sS -o /dev/null https://api.example.test/stream
curl -sS -o /dev/null -X POST --data-binary @sample.bin https://api.example.test/upload
~~~

Sau mỗi request:
1. Tìm đúng dòng trong access log.
2. Ghi lại request_time và ba upstream timing.
3. Đối chiếu upstream address/status.
4. Ghi response size và request length.
5. Giải thích giai đoạn nào tạo ra phần lớn độ trễ.

### 10.4. So sánh buffering

Chạy endpoint upload với `proxy_request_buffering on` rồi `off`. So sánh request_time và upstream timing khi client upload chậm. Lưu ý upload stream có thể khiến thời gian client gửi body và upstream attempt chồng lấn.

Chạy endpoint large-body với `proxy_buffering on` rồi `off`. Dùng client nhận chậm hoặc giới hạn tốc độ download trong lab. Quan sát xem upstream_response_time và request_time thay đổi ra sao.

Không chỉ dựa vào một lần chạy. Lặp lại với payload và tốc độ mạng ổn định, ghi cấu hình đã dùng và so sánh p50/p95.

### 10.5. Kiểm thử retry

Cấu hình một upstream lab cố ý trả lỗi hoặc không phản hồi, cùng một upstream khỏe mạnh. Nếu dùng `proxy_next_upstream`, gửi request và quan sát:
- Số phần tử trong upstream_addr/status.
- Timing tương ứng của từng attempt.
- Tổng request_time.
- Status cuối cùng trả về client.

Xác nhận retry thực sự được kích hoạt theo policy. Không tạo retry loop vô hạn hoặc dùng upstream lỗi có thể gây ảnh hưởng tới hệ thống khác.

## 11. Những lỗi thường gặp khi đọc timing

| Cách hiểu sai | Vì sao sai | Cách đọc đúng |
|---|---|---|
| request_time chính là thời gian backend xử lý | Nó gồm cả upload, xử lý Nginx và gửi response tới client | Đối chiếu các upstream timing và client timing |
| upstream_connect_time là TLS handshake của browser | Biến đo kết nối Nginx tới upstream | Phân biệt TLS client-edge và TLS edge-upstream |
| upstream_header_time là CPU time của ứng dụng | Nó gồm connect, gửi request và chờ response header | Dùng trace backend để tách queue, app và DB |
| upstream_response_time là thời gian gửi xong cho client | Nó đo lúc Nginx nhận response từ upstream | Xem request_time và buffering để đánh giá downstream |
| Giá trị upstream duy nhất luôn đại diện cho toàn request | Retry hoặc internal redirect có thể tạo nhiều giá trị | Ghép từng phần tử theo upstream_addr/status |
| Dấu gạch ngang nghĩa là 0 ms | Không có upstream timing tương ứng | Kiểm tra cache, static route và đường xử lý nội bộ |
| request_time trừ upstream_response_time là thời gian download | Phần chênh có thể gồm upload và xử lý khác | Đối chiếu request_length, body_bytes_sent và buffering |
| Chỉ xem giá trị trung bình là đủ | Tail latency có thể bị che khuất | Theo dõi p50, p95, p99 theo route/upstream |
| Retry luôn làm request nhanh và đáng tin cậy hơn | Retry có thể tăng latency và tải | Xem từng attempt, timeout và retry policy |
| Client chậm luôn làm upstream_response_time tăng | Với buffering bật, Nginx có thể đọc xong upstream trước khi gửi hết cho client | Kiểm tra proxy_buffering và response flow |

### 11.1. Kiểm tra cấu hình và phiên bản

~~~bash
sudo nginx -t
sudo nginx -T
nginx -V
~~~

`nginx -t` kiểm tra cú pháp; `nginx -T` in cấu hình sau include; `nginx -V` hiển thị phiên bản và tùy chọn build. Dùng chúng để xác nhận log format được nạp ở context HTTP, access_log áp dụng đúng server/location, proxy buffering và retry policy đúng với môi trường.

### 11.2. Theo dõi log mà không lộ dữ liệu nhạy cảm

Chỉ ghi những trường cần thiết cho chẩn đoán. Tránh:
- Authorization header, bearer token và API key.
- Cookie, session ID và dữ liệu xác thực.
- Request body có thông tin cá nhân hoặc dữ liệu nghiệp vụ.
- Query string có token reset, email hoặc thông tin nhạy cảm.

Dùng `$uri` thay vì `$request_uri` nếu không cần query string. Nếu cần correlation ID, chỉ ghi ID được hệ thống tạo hoặc xác thực và không dùng dữ liệu bí mật làm ID.

## 12. Checklist trước khi dùng timing để kết luận

1. Log có ghi đủ request_time và ba upstream timing variables không?
2. Đã xác định request có thực sự gọi upstream không?
3. Có ghi upstream_addr và upstream_status để nhận biết retry?
4. Nếu có nhiều attempt, các giá trị đã được ghép theo đúng thứ tự chưa?
5. Có internal redirect tạo nhiều upstream group không?
6. Đã phân biệt TLS client-edge với TLS edge-upstream?
7. Đã kiểm tra request buffering và response buffering?
8. Request body hoặc response body có kích thước lớn không?
9. Endpoint có streaming, long polling hoặc WebSocket không?
10. Có cache HIT hoặc response nội bộ không có upstream không?
11. Đã đối chiếu Nginx timing với curl/browser và backend trace?
12. Đã phân tích p50, p95 và p99 thay vì chỉ nhìn trung bình?
13. Đồng hồ các máy đã được đồng bộ khi đối chiếu timestamp?
14. Log có tránh ghi token, cookie, body và query nhạy cảm không?
15. Đã kiểm tra status cuối cùng và các status upstream ở từng attempt?

## 13. Bài tập thực hành và tự kiểm tra

1. Giải thích mốc bắt đầu và kết thúc của `$request_time`.
2. `$request_time` có bao gồm DNS lookup và TLS handshake của browser tới Nginx không?
3. `$upstream_connect_time` đo kết nối nào? TLS handshake nào được tính vào đây?
4. Phân biệt `$upstream_header_time` và `$upstream_response_time`.
5. Với connect=0.005, header=0.100 và response=0.700, hãy diễn giải từng khoảng.
6. Vì sao không thể gọi header_time trừ connect_time là CPU time của backend?
7. Vì sao request_time có thể cao trong khi upstream_response_time thấp?
8. Nginx bật proxy_request_buffering. Upload chậm ảnh hưởng các biến thời gian thế nào?
9. Nginx bật proxy_buffering. Client download chậm có thể làm request_time khác upstream_response_time ra sao?
10. Một endpoint streaming có header time thấp nhưng response time nhiều phút. Điều đó cho biết điều gì?
11. Vì sao WebSocket session duration không nên được suy ra trực tiếp từ bốn biến này?
12. Khi cache HIT, vì sao upstream timing có thể là dấu gạch ngang?
13. Phân biệt dấu gạch ngang với giá trị 0.000.
14. Một dòng log có hai upstream_addr. Cách ghép status và timing theo từng attempt?
15. Dấu phẩy và dấu hai chấm trong upstream timing values biểu thị điều gì?
16. Vì sao parser log không nên tách mọi dấu hai chấm một cách ngây thơ?
17. Một upstream đầu tiên trả 504 sau 800 ms, upstream thứ hai trả 200 sau 100 ms. Vì sao người dùng vẫn thấy request chậm?
18. Connect time cao gợi ý những lớp hạ tầng nào cần kiểm tra?
19. Connect time thấp nhưng header time cao gợi ý hướng điều tra nào?
20. Header time thấp nhưng response time cao gợi ý vấn đề nào?
21. Viết log_format ghi request_time, upstream_connect_time, upstream_header_time và upstream_response_time.
22. Vì sao nên log `$uri` thay vì `$request_uri` khi query string có thể chứa dữ liệu nhạy cảm?
23. Các mốc curl time_total/time_starttransfer khác request_time/upstream_header_time ở điểm nào?
24. Vì sao cần theo dõi p95/p99 thay vì chỉ xem latency trung bình?
25. Thiết kế lab có endpoint slow-header, large-body, streaming và upload để phân biệt bốn biến thời gian.

Khi hoàn tất lab, lưu lại **route**, **request_time**, **upstream address/status**, **connect/header/response time theo từng attempt**, **request length**, **response bytes**, **cache status**, **buffering policy** và **client timing**. Mục tiêu là xác định đúng giai đoạn gây độ trễ, phân biệt vấn đề upstream với vấn đề client/Nginx, và đưa ra hướng điều tra có bằng chứng.

## 14. Tài liệu tham khảo

- [Nginx HTTP upstream module — embedded variables](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#variables)
- [Nginx log module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Nginx proxy module — buffering and upstream settings](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
