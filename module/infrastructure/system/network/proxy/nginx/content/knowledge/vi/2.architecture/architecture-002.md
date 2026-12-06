# Mô hình xử lý sự kiện và I/O không chặn của Nginx

Trong chương **Kiến trúc** của module **NETWORK_PROXY_NGINX**, bài học này giải thích vì sao Nginx có thể duy trì nhiều kết nối mạng đồng thời khi làm **web server** hoặc **reverse proxy**. Đây là nền tảng để hiểu các cấu hình `server`, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và xử lý sự cố trước các backend.

Sau bài học, người học có thể:

- Phân biệt **kết nối**, **yêu cầu HTTP**, **tiến trình worker** và **sự kiện I/O**.
- Mô tả cách master/worker kết hợp với cơ chế thông báo I/O sẵn sàng của hệ điều hành.
- Giải thích chu trình nhận yêu cầu, chuyển tiếp đến backend và trả phản hồi mà không để một kết nối chậm giữ toàn bộ worker.
- Đọc cấu hình, diễn giải các giới hạn tài nguyên và nhận diện những tình huống vẫn có thể làm worker bị chặn.

## 1. Bài toán: nhiều kết nối nhưng không phải kết nối nào cũng bận

Một reverse proxy thường phải chờ rất nhiều thứ: client gửi hết HTTP header, backend bắt đầu phản hồi, TCP cho phép ghi thêm dữ liệu, client đọc phần dữ liệu đã gửi hoặc bộ định thời hết hạn. Trong phần lớn thời gian của một kết nối, CPU **không có công việc hữu ích để thực hiện** cho kết nối ấy.

Giả sử cùng lúc có ba client:

1. **Client A** đã gửi yêu cầu và đang chờ backend trả lời.
2. **Client B** tải một tệp lớn nhưng đọc rất chậm.
3. **Client C** vừa gửi một yêu cầu nhỏ có thể xử lý ngay.

Nếu chương trình gọi một thao tác mạng kiểu *blocking* và đứng chờ A hoặc B ngay trên luồng thực thi duy nhất, C sẽ bị trì hoãn dù dữ liệu của C đã sẵn sàng. Cách tiếp cận kiểu một luồng cho mỗi kết nối có thể tránh việc chờ dây chuyền này, nhưng phải gánh thêm tài nguyên và chi phí điều phối cho nhiều luồng.

Nginx chủ yếu giải quyết bằng hai ý tưởng kết hợp:

- **I/O không chặn (non-blocking I/O):** khi socket chưa thể đọc hoặc ghi ngay, thao tác trả quyền điều khiển cho chương trình thay vì giữ luồng chờ.
- **Xử lý theo sự kiện (event-driven):** worker đăng ký các sự kiện cần quan tâm, sau đó xử lý những socket đã sẵn sàng và tiếp tục các công việc còn dang dở.

| Khía cạnh | Mô hình luồng chờ I/O theo kết nối (minh họa) | Mô hình event loop của Nginx |
|---|---|---|
| Khi client chưa gửi dữ liệu | Luồng có thể nằm chờ ở `read()` | Worker tiếp tục xử lý kết nối khác |
| Khi socket chưa ghi thêm được | Luồng có thể nằm chờ ở `write()` | Worker ghi nhớ dữ liệu còn lại và đợi sự kiện có thể ghi |
| Đơn vị điều phối chính | Nhiều luồng và bộ lập lịch hệ điều hành | Một vòng lặp sự kiện cho mỗi worker, kết hợp nhiều worker |
| Chi phí trên mỗi kết nối | Có thể cần stack và trạng thái của luồng riêng | Chủ yếu là socket, bộ đệm và trạng thái kết nối/yêu cầu |
| Giới hạn thực tế | Luồng, bộ nhớ, file descriptor, CPU… | File descriptor, bộ nhớ, CPU, mạng, backend… |

Đây là so sánh hai cách tổ chức điển hình, không có nghĩa mọi web server khác đều dùng một luồng cho mỗi kết nối hoặc Nginx hoàn toàn không bao giờ dùng thread.

## 2. Kiến trúc master/worker

Một bản triển khai Nginx điển hình có **master process** và nhiều **worker process**.

- **Master process** đọc/kiểm tra cấu hình, quản lý vòng đời worker và xử lý tín hiệu như reload hoặc shutdown. Trong quá trình khởi tạo, nó chuẩn bị những tài nguyên cần thiết, gồm socket lắng nghe.
- **Worker process** nhận kết nối, xử lý giao thức, HTTP request, reverse proxy và các sự kiện I/O. Mỗi worker có vòng lặp sự kiện riêng, có thể quản lý rất nhiều kết nối.
- **Hệ điều hành** quản lý socket và cho worker biết những socket nào có thể đọc/ghi hoặc phát sinh sự kiện đáng chú ý.

```mermaid
flowchart TB
    M["Master process<br/>Đọc cấu hình, quản lý worker"]
    M --> W1["Worker 1<br/>Event loop + trạng thái kết nối"]
    M --> W2["Worker 2<br/>Event loop + trạng thái kết nối"]
    M --> WN["Worker N<br/>Event loop + trạng thái kết nối"]
    K["Kernel<br/>Socket và thông báo I/O sẵn sàng"]
    K -. "Thông báo sự kiện" .-> W1
    K -. "Thông báo sự kiện" .-> W2
    K -. "Thông báo sự kiện" .-> WN
```

Với `worker_processes auto;`, Nginx tự chọn số worker theo môi trường CPU hiện có. Nhiều worker là **nhiều tiến trình có thể chạy song song** trên nhiều lõi; bên trong một worker, xử lý mạng chủ yếu theo vòng lặp sự kiện. Một kết nối không mặc nhiên được cấp một thread riêng.

Khi reload cấu hình thành công, Nginx có thể tạo các worker theo cấu hình mới và cho worker cũ hoàn tất những công việc còn tồn tại theo cơ chế graceful shutdown. Vì vậy, việc quản lý kết nối còn gắn với vòng đời worker.

> **Phân biệt:** `worker_processes` quyết định số tiến trình worker. `worker_connections` xác định số kết nối mà **mỗi worker** được cấu hình có thể xử lý đồng thời; hai tham số không biểu diễn số HTTP request mỗi giây.

## 3. Non-blocking I/O thực sự hoạt động như thế nào?

### 3.1. Readiness: socket đã có thể thực hiện thao tác

Với socket ở chế độ non-blocking, các lời gọi như `accept()`, `recv()`, `send()` hay `connect()` không được phép giữ worker chờ vô thời hạn chỉ vì mạng chưa sẵn sàng.

Ví dụ, khi một socket chưa có dữ liệu để đọc, `recv()` có thể trả lỗi `EAGAIN` hoặc `EWOULDBLOCK`. Điều này **không có nghĩa request hỏng**; nó thường chỉ có nghĩa: *hiện chưa đọc thêm được, hãy thử sau khi có sự kiện mới*. Tương tự, `send()` có thể chỉ gửi được một phần bộ đệm, hoặc tạm thời chưa gửi thêm được.

Nginx dùng cơ chế sự kiện của hệ điều hành để tránh liên tục thử lại một socket chưa sẵn sàng:

- Trên **Linux**, một cơ chế thông dụng là `epoll`.
- Trên **FreeBSD/macOS** và một số hệ BSD, cơ chế tương ứng là `kqueue`.
- Việc chọn phương thức thực tế phụ thuộc hệ điều hành, bản build và cấu hình event của Nginx.

Cơ chế readiness báo rằng một thao tác I/O **có khả năng tiến triển**, không bảo đảm đã có đầy đủ HTTP request, cả phản hồi hoặc toàn bộ số byte cần truyền. Chương trình vẫn phải kiểm tra kết quả từng thao tác, xử lý dữ liệu từng phần và xử lý cả tình huống `EAGAIN`.

### 3.2. Event loop: tiếp tục phần việc có thể làm ngay

Mô hình tư duy đơn giản hóa của một worker:

```text
while (worker_con_hoat_dong) {
    events = doi_su_kien_io_hoac_timer();

    for (event in events) {
        if (event.co_the_doc)
            doc_va_xu_ly_den_khi_chua_doc_them_duoc();

        if (event.co_the_ghi)
            gui_du_lieu_dang_cho_den_khi_chua_ghi_them_duoc();
    }

    xu_ly_cac_timer_het_han();
}
```

Đây là **giả mã để hiểu nguyên lý**, không phải mã nguồn hoặc thứ tự xử lý chính xác bên trong Nginx. Nginx còn có hàng đợi sự kiện, các handler theo giai đoạn xử lý HTTP và nhiều cơ chế nội bộ khác.

Điểm mấu chốt là: sau khi một thao tác không thể tiến triển, worker **lưu trạng thái để tiếp tục sau** và chuyển sang kết nối đã sẵn sàng khác. Worker không cần polling bận (*busy-wait*) liên tục trên từng socket.

### 3.3. Ví dụ ba kết nối A, B, C

| Thời điểm | Sự kiện | Worker xử lý |
|---|---|---|
| T1 | A đã chuyển request đến backend nhưng chưa nhận phản hồi | Ghi nhận chờ đọc từ socket upstream của A, chuyển sang việc khác |
| T2 | B không còn chỗ trống trong bộ đệm gửi của kernel | Giữ phần response chưa gửi, chờ socket B có thể ghi |
| T3 | C có đủ header HTTP để xử lý | Đọc và xử lý request C ngay |
| T4 | Backend của A trả dữ liệu | Tiếp tục response A từ sự kiện socket upstream có thể đọc |
| T5 | B có thể nhận thêm dữ liệu | Tiếp tục gửi phần còn lại cho B |

Từ góc nhìn bên ngoài, A, B và C đang tiến triển **đồng thời theo thời gian** (*concurrency*). Điều đó không có nghĩa một worker phải chạy mã ứng dụng của cả ba kết nối **cùng một lúc** trên ba lõi CPU (*parallelism*).

## 4. Chu trình một HTTP request qua reverse proxy

Xét luồng: client gửi `GET /api/items` đến Nginx, Nginx chuyển đến backend và trả response.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx worker
    participant K as Kernel / event notification
    participant B as Backend

    C->>N: Kết nối TCP và gửi HTTP request
    N->>K: Theo dõi socket client và upstream
    N->>B: Kết nối/gửi request khi socket sẵn sàng
    Note over N: Chuyển sang xử lý kết nối khác
    B-->>K: Có dữ liệu response
    K-->>N: Socket upstream có thể đọc
    N->>N: Đọc, xử lý header và buffer nếu cần
    N-->>C: Gửi response khi socket client có thể ghi
    Note over N: Nếu tạm chưa ghi được, giữ trạng thái để tiếp tục
```

Các bước quan trọng:

1. **Chấp nhận kết nối:** worker nhận kết nối từ socket lắng nghe, tạo trạng thái kết nối và theo dõi sự kiện đọc.
2. **Nhận request:** khi socket client sẵn sàng, worker đọc dữ liệu từng phần, phân tích HTTP và chọn `server`/`location` theo cấu hình.
3. **Chọn upstream:** nếu `location` có `proxy_pass`, worker lựa chọn backend theo nhóm `upstream` và thiết lập hoặc tái sử dụng kết nối upstream.
4. **Chuyển request:** worker gửi request đến backend trên socket non-blocking. Nếu kết nối hoặc thao tác ghi chưa sẵn sàng, nó tiếp tục khi có sự kiện phù hợp.
5. **Nhận response:** worker đọc header và body từ backend. Tùy chế độ buffering, dữ liệu có thể nằm trong bộ đệm của Nginx, được ghi tạm ra đĩa hoặc được chuyển dần cho client.
6. **Gửi về client:** worker theo dõi khả năng ghi trên socket client. Khi gửi xong, kết nối có thể được giữ để tái sử dụng theo keep-alive, hoặc đóng theo giao thức và cấu hình.

Trong đường đi proxy thông thường, Nginx phải quản lý **ít nhất hai kết nối mạng đang hoạt động** cho một request đang được chuyển tiếp: một kết nối phía client và một kết nối phía backend. Một request có thể kết thúc trong khi kết nối vẫn còn sống, và một kết nối keep-alive có thể chuyên chở nhiều request nối tiếp nhau.

### Phân biệt connection, request và stream

- **TCP connection:** kênh truyền ở tầng giao vận, tồn tại trong một khoảng thời gian và có socket/file descriptor tương ứng.
- **HTTP request:** một lần tương tác ứng dụng; một connection HTTP/1.1 keep-alive có thể phục vụ nhiều request theo thời gian.
- **HTTP/2 stream:** các request/response có thể được ghép kênh trên một kết nối TCP, nên số request đang hoạt động và số socket không nhất thiết bằng nhau.
- **WebSocket:** sau khi upgrade theo HTTP/1.1, kết nối có thể tồn tại lâu và truyền dữ liệu hai chiều; event loop vẫn chờ đọc/ghi trên socket của hai phía.
- **gRPC:** thường dùng HTTP/2 và có thể streaming dài hạn; Nginx xử lý I/O theo sự kiện và cần cấu hình chuyển tiếp giao thức phù hợp, như `grpc_pass`.

Với HTTP/3 nếu Nginx được build và cấu hình hỗ trợ QUIC, giao vận dùng UDP và có cơ chế quản lý luồng/timeout riêng. Nguyên lý xử lý nhiều hoạt động I/O theo sự kiện vẫn có ích, nhưng không được đồng nhất HTTP/3 với một kết nối TCP truyền thống.

## 5. Buffering, backpressure và client chậm

Một vấn đề thực tế của reverse proxy là **backend tạo dữ liệu nhanh hơn tốc độ client nhận được**. Không thể coi một lần `send()` thành công là client đã đọc hết response.

Với `proxy_buffering on;`, Nginx cố gắng đọc response từ backend sớm, sử dụng các buffer và có thể dùng file tạm khi cần. Điều này thường giúp backend được giải phóng sớm hơn trong trường hợp client chậm, đổi lại Nginx phải dùng bộ nhớ hoặc I/O đĩa và có thể bổ sung độ trễ cho kiểu nội dung cần truyền ngay.

Với `proxy_buffering off;`, response được chuyển tiếp dần khi Nginx nhận từ upstream; Nginx thường không cố đọc trọn response từ backend càng sớm càng tốt. Nếu client không theo kịp, áp lực có thể lan ngược về upstream và giữ kết nối backend lâu hơn.

```text
Backend nhanh
    |
    v
[Upstream socket] -> [Buffer Nginx] -> [Client socket] -> Client chậm
                          |
                          +--> Có thể dùng file tạm khi buffering bật
```

**Backpressure** là tình huống nơi phía tiêu thụ chậm buộc phía cung cấp giảm hoặc dừng việc gửi thêm dữ liệu. Nó biểu hiện qua bộ đệm đầy, `send()` tạm chưa ghi được, worker ngừng đọc thêm dữ liệu hoặc kết nối upstream phải chờ. Đây là hành vi điều tiết cần thiết để tránh sử dụng bộ nhớ không giới hạn.

Chọn bật/tắt buffering phải dựa vào dạng traffic:

| Tình huống | Điều cần cân nhắc |
|---|---|
| JSON/HTML thông thường từ backend | Buffering thường có lợi khi client chậm và backend cần trả nhanh |
| Server-Sent Events, dữ liệu phát liên tục | Có thể cần tắt buffering cho endpoint streaming cụ thể |
| Tải xuống lớn | Cần tính buffer, file tạm, thông lượng đĩa và khả năng tiếp nhận của client |
| WebSocket | Sau khi thiết lập tunnel nâng cấp giao thức, dữ liệu truyền hai chiều theo cơ chế khác với HTTP response buffering thông thường |

Non-blocking socket giúp worker không đứng chờ mạng, nhưng **không tự loại bỏ các giới hạn về buffer, băng thông hoặc bộ nhớ**.

## 6. Cấu hình minh họa

Ví dụ dưới đây là cấu hình tối giản theo cấu trúc `nginx.conf`. Giả sử đã có hai HTTP backend hoạt động trên `127.0.0.1:9001` và `127.0.0.1:9002`; Nginx nhận request trên cổng `8080`.

```nginx
worker_processes auto;

events {
    worker_connections 4096;
}

http {
    log_format upstream_timing
        '$remote_addr "$request" status=$status '
        'request_time=$request_time '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_response_time=$upstream_response_time';

    upstream app_backend {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        keepalive 32;
    }

    server {
        listen 8080;
        server_name localhost;
        access_log logs/access.log upstream_timing;

        location / {
            proxy_pass http://app_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;
            proxy_buffering on;
        }
    }
}
```

Cách đọc cấu hình dưới góc nhìn mô hình sự kiện:

- `worker_processes auto` cho phép nhiều worker thực thi song song; từng worker vẫn quản lý nhiều socket theo event loop.
- `worker_connections 4096` là giới hạn kết nối cấu hình **theo worker**, gồm kết nối client, kết nối upstream và những kết nối khác worker quản lý. Nó không có nghĩa Nginx chắc chắn phục vụ được 4.096 client đang proxy đồng thời trên mỗi worker.
- `upstream app_backend` xác định hai backend. Nếu không khai báo thuật toán khác, Nginx thông thường cân bằng tải theo round-robin với các server phù hợp.
- `keepalive 32` đặt giới hạn số **kết nối upstream nhàn rỗi được giữ trong cache của mỗi worker** cho nhóm upstream này; đó không phải giới hạn toàn bộ kết nối upstream đang hoạt động.
- `proxy_http_version 1.1` và header `Connection` rỗng tạo điều kiện dùng kết nối upstream HTTP/1.1 liên tục; Nginx không phải mở một TCP connection mới cho mọi request nếu có kết nối phù hợp để tái sử dụng.
- `proxy_connect_timeout` kiểm soát thời gian thiết lập kết nối tới backend. `proxy_read_timeout` kiểm soát thời gian chờ **giữa các lần đọc kế tiếp từ upstream**, không phải ngân sách thời gian cho toàn bộ request.
- Các biến `$request_time` và `$upstream_response_time` cho phép đối chiếu tổng thời gian xử lý phía Nginx với thời gian làm việc phía upstream; chúng cần được diễn giải theo số lần thử upstream và cách ghi log.

Thử cấu hình sau khi đã bố trí đúng file trong môi trường Nginx:

```bash
nginx -t
nginx -s reload
curl -v -H "Host: localhost" http://127.0.0.1:8080/api/items
```

Lệnh `nginx -t` kiểm tra cú pháp/các file tham chiếu trước khi reload. Nếu backend chưa chạy, lệnh `curl` có thể nhận **502 Bad Gateway**; đây là lỗi kết nối hoặc phản hồi từ upstream, không tự chứng minh event loop của Nginx bị lỗi.

### Một phép tính công suất để tránh hiểu sai

Giả sử có **4 worker**, mỗi worker đặt `worker_connections 4096`. Tổng giới hạn cấu hình nhìn theo các worker là khoảng **16.384 kết nối mà worker quản lý**. Nếu mỗi phiên proxy đang hoạt động đồng thời dùng một socket client và một socket upstream thì phép chia thô cho hai cho ra khoảng **8.192 cặp kết nối**.

Đây chỉ là phép tính *minh họa*, **không phải số client đồng thời được bảo đảm**: kết nối keep-alive, các socket khác, file descriptor, hạn mức hệ điều hành, bộ nhớ, thời gian giữ upstream, phân bố kết nối giữa worker và các giới hạn backend đều làm thay đổi kết quả. Một request HTTP/2 cũng không tương ứng duy nhất với một socket.

## 7. Những công việc vẫn có thể chặn worker

I/O mạng non-blocking không biến mọi thao tác hệ thống thành bất đồng bộ. Event loop chỉ hoạt động tốt khi handler trả quyền điều khiển kịp thời.

| Tác vụ | Ảnh hưởng có thể gặp | Hướng suy nghĩ |
|---|---|---|
| Xử lý CPU nặng, mã module chạy lâu | Worker không xử lý kịp sự kiện khác trong cùng tiến trình | Giảm công việc đồng bộ trên event loop, phân phối tải qua nhiều worker/backend |
| Truy cập đĩa, file metadata hoặc đọc file chậm | Một số thao tác filesystem có thể chặn dù socket mạng non-blocking | Đánh giá `sendfile`, AIO hoặc thread pool cho tác vụ/OS có hỗ trợ |
| Nén dữ liệu, xử lý TLS, regex phức tạp | Tốn CPU; non-blocking không giúp loại bỏ thời gian tính toán | Theo dõi CPU worker và profile loại traffic |
| Backend quá chậm | Worker có thể không bị chặn nhưng request chiếm kết nối, bộ đệm, timer lâu hơn | Kiểm tra timeout, concurrency và năng lực upstream |
| Client gửi/nhận rất chậm | Tăng số socket mở và bộ nhớ trạng thái | Tinh chỉnh timeout, buffer, giới hạn kết nối/tốc độ hợp lý |

Nginx có các cơ chế tùy chọn như **thread pool** cho một số tác vụ I/O file. Điều này không mâu thuẫn với kiến trúc event-driven: xử lý socket vẫn chủ yếu theo sự kiện; những công việc có khả năng chặn có thể được giao cho cơ chế khác khi được hỗ trợ và cấu hình phù hợp.

Tương tự, TLS handshake có thể tiến triển qua nhiều lượt đọc/ghi socket không chặn, nhưng phép toán mật mã vẫn tiêu tốn CPU. Việc bật HTTPS không khiến chi phí TLS biến mất.

## 8. Quan sát và chẩn đoán trong thực tế

Khi có nhiều request chậm, cần xác định **chậm ở đâu**: phía client, vòng xử lý worker, kết nối upstream hay backend.

### 8.1. Các số đo hữu ích

- **Access log:** `$request_time`, `$upstream_connect_time`, `$upstream_header_time`, `$upstream_response_time`, HTTP status, upstream status và địa chỉ upstream (nếu đưa các biến tương ứng vào `log_format`).
- **Error log:** tìm thông báo như `worker_connections are not enough`, `too many open files`, `upstream timed out` hoặc `connect() failed`.
- **Trạng thái Nginx:** module `stub_status` (khi được build/bật) cung cấp số kết nối `Active` và các trạng thái `Reading`, `Writing`, `Waiting`.
- **Hệ điều hành:** quan sát số socket TCP, file descriptor, CPU của từng worker, RAM và I/O đĩa.
- **Backend:** theo dõi latency, hàng đợi công việc, connection pool và CPU backend; Nginx không thể tạo ra năng lực xử lý mà backend không có.

Lưu ý khi diễn giải `stub_status`: `Waiting` thường gồm kết nối keep-alive nhàn rỗi; `Reading` và `Writing` là trạng thái hoạt động của Nginx, không phải hai giá trị chính xác cho mọi số byte đọc/ghi. `Active` không phải số request đang được thực thi trong backend.

Một số lệnh kiểm tra trên Linux (chọn lệnh phù hợp với quyền và môi trường triển khai):

```bash
nginx -t
nginx -T
ps -ef | grep nginx
ss -s
ss -tan state established
```

`nginx -T` in cấu hình hiệu lực sau khi kiểm tra, giúp đối chiếu các block `events`, `http`, `server` và `location`. `ss` giúp xem tình trạng kết nối TCP ở hệ điều hành; không nên suy một-một số kết nối TCP thành số request đang xử lý.

### 8.2. Đọc triệu chứng theo nguyên nhân

| Triệu chứng | Khả năng cần điều tra | Dấu hiệu/kiểm tra tiếp theo |
|---|---|---|
| Nhiều connection `Waiting`, CPU thấp | Nhiều client giữ HTTP keep-alive | Kiểm tra `keepalive_timeout`, số file descriptor và nguồn traffic |
| Nhiều connection đang `Writing`, client nhận chậm | Đầu ra bị giới hạn bởi client hoặc mạng | Kiểm tra tốc độ client, buffer, băng thông và giới hạn tốc độ |
| `$upstream_connect_time` tăng | TCP connect tới backend chậm, backend quá tải hoặc sự cố mạng | Kiểm tra TCP, backlog, địa chỉ upstream, số kết nối backend |
| `$upstream_response_time` cao | Backend xử lý chậm hoặc trả dữ liệu lâu | Kiểm tra tracing/log, CPU, database và timeout backend |
| HTTP **502** | Không kết nối được, upstream đóng kết nối hoặc trả phản hồi không hợp lệ… | Đọc error log và đối chiếu địa chỉ/port backend |
| HTTP **504** | Timeout trong quá trình tương tác với upstream | Đối chiếu log, timeout và độ trễ backend |
| `worker_connections are not enough` | Giới hạn kết nối cấu hình của worker đã tới ngưỡng | Đối chiếu `worker_connections`, file descriptor và số socket thực tế |
| CPU một worker luôn cao | Worker bận xử lý tác vụ tốn CPU hoặc có thành phần đồng bộ lâu | Quan sát tiến trình, nội dung request và module đang bật |

Điều chỉnh giới hạn kết nối chỉ hữu ích khi đã kiểm tra giới hạn file descriptor của tiến trình và hệ điều hành, tài nguyên bộ nhớ và năng lực backend. Tăng `worker_connections` đơn thuần không giải quyết tình trạng backend quá tải.

## 9. Liên hệ với các tính năng Nginx khác

Tư duy sự kiện và I/O không chặn giúp giải thích hành vi của nhiều tính năng sẽ gặp khi thực hành:

- **Virtual host và `location`:** quyết định cách route request sau khi nhận/parse dữ liệu; không yêu cầu tạo một worker riêng cho mỗi route.
- **Upstream và cân bằng tải:** worker chọn backend, theo dõi socket upstream và có thể tái sử dụng các kết nối nhàn rỗi.
- **Cache:** có thể giảm số request phải chuyển đến backend; đồng thời cần lưu ý chi phí bộ nhớ và thao tác đĩa.
- **TLS/HTTPS:** kết nối được quản lý bằng sự kiện nhưng vẫn chịu chi phí CPU của mã hóa.
- **WebSocket/gRPC:** kết nối hoặc stream tồn tại lâu khiến số kết nối và số request/stream khác nhau rõ rệt; timeout và buffering cần phù hợp giao thức.
- **Kiểm soát truy cập, giới hạn lưu lượng:** quyết định request/kết nối nào được phép đi tiếp và điều tiết tài nguyên, bổ sung cho năng lực xử lý nhiều kết nối.
- **Logging:** nối kết thời gian tổng thể, thời gian upstream và trạng thái socket để khoanh vùng nghẽn.

Cùng một kiến trúc có thể phục vụ web tĩnh, proxy API, truyền dữ liệu dài hạn hoặc nhiều backend, nhưng cấu hình tốt cần xét **đường đi của dữ liệu** và **điểm có thể gây chờ** của từng kiểu traffic.

## 10. Tự kiểm tra

**Câu 1.** Một worker đang proxy request A và backend của A chưa trả dữ liệu. Vì sao worker vẫn có thể xử lý request B?

**Giải thích:** worker đăng ký chờ dữ liệu trên socket upstream của A và tiếp tục các sự kiện sẵn sàng khác. Socket A không làm worker đứng ở một lệnh đọc blocking.

**Câu 2.** Cấu hình `worker_connections 4096` có bảo đảm một worker proxy được 4.096 client đang trao đổi dữ liệu với backend không?

**Giải thích:** không. Một phiên proxy thường đồng thời dùng socket client và socket upstream; ngoài ra còn giới hạn file descriptor, bộ nhớ, kết nối keep-alive và nhiều tài nguyên khác.

**Câu 3.** Khi client đọc response rất chậm, tắt `proxy_buffering` có luôn tăng hiệu năng không?

**Giải thích:** không. Khi tắt buffering, việc đọc từ upstream gắn chặt hơn với tốc độ chuyển dữ liệu cho client, có thể khiến backend bị giữ kết nối lâu hơn. Với streaming, độ trễ chuyển từng phần dữ liệu lại có thể quan trọng hơn.

**Câu 4.** Nginx dùng non-blocking I/O nhưng CPU worker vẫn đạt 100%. Có mâu thuẫn không?

**Giải thích:** không. Non-blocking giúp tránh việc **chờ I/O mạng**, còn xử lý HTTP, TLS, nén và mã module vẫn cần CPU. Một tác vụ đồng bộ chạy lâu có thể làm chậm toàn bộ các kết nối do worker đó quản lý.

**Câu 5.** Khi log xuất hiện `upstream timed out`, có thể kết luận rằng `epoll` hoặc `kqueue` hoạt động sai không?

**Giải thích:** chưa thể. Cần kiểm tra khả năng kết nối backend, độ trễ xử lý, giới hạn upstream và timeout cấu hình trước. Hết thời gian chờ có thể xảy ra ngay cả khi vòng lặp sự kiện vẫn hoạt động bình thường.

---

**Ghi nhớ khi thực hành:** Nginx đạt khả năng quản lý nhiều kết nối nhờ **nhiều worker**, **socket không chặn**, **thông báo I/O sẵn sàng** và **lưu trạng thái để tiếp tục sau mỗi sự kiện**. Khả năng chịu tải thực tế vẫn phụ thuộc CPU, bộ nhớ, file descriptor, timeout, buffer, mạng và backend; hãy dùng số đo và log để chọn cấu hình phù hợp.
