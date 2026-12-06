# Tác động của thao tác chặn và hệ thống tệp chậm đến worker

## 1. Mục tiêu học tập và bối cảnh

Nginx nổi tiếng với kiến trúc **event-driven**: một số lượng nhỏ worker có thể quản lý rất nhiều kết nối đồng thời. Tuy nhiên, lợi thế này phụ thuộc vào điều kiện quan trọng: **worker phải nhanh chóng quay lại vòng lặp sự kiện**. Một lời gọi hệ thống (system call), đoạn mã đồng bộ hoặc thao tác hệ thống tệp quá chậm có thể giữ worker ở một công việc trong khi các kết nối khác phải chờ.

Bài học này nằm trong phần **Kiến trúc** của mô-đun `NETWORK_PROXY_NGINX`. Trong các bài thực hành, Nginx vừa có thể phục vụ tệp tĩnh, vừa làm reverse proxy trước backend với `server`, `location`, `upstream`, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng và logging. Những chức năng đó tạo ra nhiều đường đi dữ liệu khác nhau: một số chủ yếu chờ sự kiện mạng, một số có thể đụng đến bộ nhớ đệm của hệ điều hành hoặc hệ thống tệp.

Sau bài học, người học có thể:

- Giải thích tại sao **một thao tác chặn trong worker** có thể làm tăng độ trễ của nhiều kết nối không liên quan.
- Phân biệt **backend trả lời chậm** với **worker bị chặn bởi thao tác đồng bộ**.
- Nhận diện các vị trí phát sinh disk I/O: tệp tĩnh, request/response body tạm, proxy cache và log.
- Phân tích giới hạn của `sendfile`, page cache, `open_file_cache` và các phương án AIO/thread pool.
- Thiết kế phép thử và chuỗi quan sát để tìm nguồn gây nghẽn, sau đó chọn biện pháp giảm thiểu phù hợp.

## 2. Worker và vòng lặp sự kiện của Nginx

### 2.1. Vì sao một worker quản lý được nhiều kết nối?

Thông thường Nginx có một **master process** quản lý các **worker process**. Worker chấp nhận và xử lý kết nối, thực thi các pha HTTP, cấu hình proxy và thao tác I/O. Trên Linux, worker thường dùng cơ chế thông báo sự kiện như `epoll`; trên hệ điều hành khác có thể dùng `kqueue` hoặc cơ chế phù hợp.

Ý tưởng cơ bản:

1. Worker đăng ký quan tâm đến sự kiện, chẳng hạn socket sẵn sàng đọc hoặc ghi.
2. Worker xử lý những công việc đã sẵn sàng cho đến khi không thể tiếp tục ngay.
3. Với I/O mạng chưa sẵn sàng, worker đăng ký/chờ sự kiện rồi **trả quyền điều khiển về event loop**.
4. Khi hệ điều hành báo sự kiện tiếp theo, worker tiếp tục phần việc có thể thực hiện.

~~~text
                            ┌───────────────────────┐
 Client A ── socket ────────>│                       │─────> Backend A
 Client B ── socket ────────>│   Nginx worker        │─────> Backend B
 Client C ── socket ────────>│   event loop          │
                            │   events / timers     │
                            └───────────────────────┘
                                      │
                                      └── tệp tĩnh, log, cache, temp file
~~~

Với socket mạng dùng cơ chế bất đồng bộ/nonblocking, việc backend chưa trả dữ liệu **không nhất thiết** làm worker đứng yên chờ backend. Worker có thể tiếp tục xử lý những kết nối khác. Đây là điểm mạnh của kiến trúc Nginx khi làm reverse proxy.

Tuy nhiên, event loop không tự động biến **mọi** đoạn mã hoặc **mọi lời gọi I/O** thành thao tác không chặn.

### 2.2. Blocking nghĩa là gì?

Một thao tác **chặn (blocking)** là thao tác khiến luồng thực thi hiện tại phải đợi kết quả trước khi tiếp tục. Với worker đơn luồng đang chạy event loop, nếu một lời gọi mất 200 ms thì worker đó có thể không xử lý được các sự kiện khác trong khoảng thời gian ấy.

Những nguyên nhân có thể gồm:

- Lệnh đọc/ghi tệp phải chờ thiết bị lưu trữ hoặc filesystem trả dữ liệu.
- Lời gọi mở tệp, tra cứu metadata, khóa tệp hay thao tác trên hệ thống tệp mạng bị treo.
- Mô-đun mở rộng thực hiện hàm đồng bộ chậm, ví dụ gọi dịch vụ/SDK theo kiểu chờ hoặc dùng CPU quá lâu trong request handler.
- Tác vụ nén, xử lý nội dung, biểu thức chính quy hoặc lập trình mở rộng có thời gian CPU bất thường trước khi trả về event loop.
- Một lệnh ghi log hoặc ghi tệp tạm gặp hệ thống lưu trữ không đáp ứng.

Cần phân biệt **blocking I/O**, **CPU-bound work** và **chờ kết nối mạng theo cách nonblocking**. Ba trường hợp đều có thể khiến request chậm, nhưng cách ảnh hưởng đến worker và cách xử lý khác nhau.

### 2.3. Hai dòng thời gian đối chiếu

**Trường hợp A: backend chậm nhưng proxy hoạt động theo I/O mạng không chặn.**

~~~text
Thời gian →       0 ms        20 ms                  300 ms

Client A          yêu cầu API ---------------------- nhận phản hồi
Worker            gửi upstream  ── xử lý B/C/D ───── xử lý A
Backend A          nhận yêu cầu ..................... trả kết quả
Client B/C/D                    được phục vụ trong lúc đợi A
~~~

Việc đợi upstream ở đây phần lớn được thể hiện bằng trạng thái kết nối và timer, không phải worker bận ngồi chờ toàn bộ 300 ms. Tất nhiên request A vẫn giữ tài nguyên như socket, bộ đệm và một số trạng thái trong Nginx.

**Trường hợp B: một thao tác đọc tệp đồng bộ bị chặn trong 300 ms.**

~~~text
Thời gian →       0 ms        20 ms                  300 ms

Client A          yêu cầu file ──────────────── nhận được phần dữ liệu
Worker            mở/đọc tệp [     BỊ CHẶN      ] ── xử lý sự kiện mới
Client B          yêu cầu API ...... chờ ............ bắt đầu được xử lý
Client C          gửi dữ liệu ....... chờ ............ tiếp tục được xử lý
~~~

Ở trường hợp B, nhiều sự kiện chờ trong worker bị ảnh hưởng dù không liên quan đến tệp của Client A. Các worker khác có thể vẫn làm việc bình thường, nên lỗi có thể xuất hiện thành những đợt trễ khó đoán hoặc chỉ trên một phần kết nối.

## 3. Hệ thống tệp chậm làm tắc worker như thế nào?

### 3.1. Tệp tĩnh và page cache

Giả sử Nginx phục vụ `/assets/video.mp4`. Có hai tình huống thường gặp:

- **Cache nóng (warm page cache)**: các trang dữ liệu tệp đã nằm trong RAM của hệ điều hành, nên thao tác đọc có thể hoàn thành nhanh.
- **Cache lạnh (cold page cache)**: hệ điều hành phải lấy dữ liệu từ SSD/HDD, thiết bị lưu trữ qua mạng hoặc tầng lưu trữ ảo hóa. Việc đọc có thể mất nhiều thời gian và một số lời gọi hệ thống phải chờ.

`sendfile on;` có thể giảm số lần sao chép dữ liệu giữa kernel và user space trên đường gửi tệp. Đây là tối ưu quan trọng, nhưng **không bảo đảm lời gọi gửi tệp luôn trả về tức thì**. Nếu cần đọc dữ liệu chưa có trong page cache, tầng filesystem vẫn có thể phát sinh chờ I/O.

Điểm cốt lõi: **nonblocking socket ≠ nonblocking file I/O**. Trên nhiều nền tảng, trạng thái “file descriptor sẵn sàng” không giúp dự đoán liệu thao tác đọc tệp thường (regular file) có phải chờ disk miss hay không.

### 3.2. Metadata, mở tệp và hệ thống tệp mạng

Đọc nội dung tệp không phải thao tác đắt duy nhất. Worker có thể cần:

- Xác định tệp tồn tại hay không, quyền truy cập và thời gian sửa đổi.
- Mở file descriptor, xử lý đường dẫn và symlink.
- Tra cứu inode, directory entry hoặc metadata của tệp.
- Đọc nội dung chứng chỉ, cấu hình phụ trợ hoặc tệp mà mô-đun sử dụng tại thời điểm phát sinh yêu cầu, tùy thiết kế.

Ngay cả khi một tệp nhỏ, hệ thống tệp ở xa như NFS hoặc storage gắn qua mạng có thể khiến `open`/`stat` hoặc thao tác đọc chậm do độ trễ mạng, mất kết nối, khóa và trạng thái máy chủ lưu trữ.

**Không phải tất cả các thao tác liệt kê luôn chạy trong luồng event loop ở mọi cấu hình.** Cần xác định đường mã và phiên bản cụ thể. Nhưng khi một thao tác đồng bộ thực sự chạy trong worker, hiệu ứng chặn có thể xảy ra.

### 3.3. Request body và tệp tạm

Khi Nginx nhận upload lớn và cấu hình buffering, body không phải lúc nào cũng được giữ hoàn toàn trong RAM. Một phần hoặc toàn bộ body có thể được ghi ra vùng tệp tạm khi vượt bộ đệm cho phép.

Ví dụ:

~~~nginx
location /upload/ {
    client_body_buffer_size 64k;
    proxy_request_buffering on;
    proxy_pass http://upload_backend;
}
~~~

- `client_body_buffer_size` xác định vùng đệm ban đầu cho request body trong những tình huống phù hợp.
- `proxy_request_buffering on` yêu cầu Nginx đọc và đệm request body trước khi gửi tới backend.
- Khi body lớn, có thể xuất hiện ghi tệp dưới `client_body_temp_path`, tùy cấu hình và kích thước dữ liệu.

Điều này có lợi nếu cần cách ly tốc độ upload của client với backend, nhưng kéo theo áp lực ghi đĩa và giới hạn dung lượng tạm. Chuyển sang `proxy_request_buffering off` có thể giúp streaming body tới backend trong một số kịch bản, đồng thời thay đổi khả năng retry, backpressure và cách backend nhận dữ liệu; không nên tắt chỉ để tránh tệp tạm mà bỏ qua các hệ quả đó.

### 3.4. Response buffering và proxy cache

Với response từ backend, `proxy_buffering on` cho phép Nginx nhận dữ liệu và đệm trong lúc client tiêu thụ chậm hơn. Nếu response vượt dung lượng bộ đệm RAM được cấp và điều kiện cho phép, Nginx có thể chuyển một phần sang **proxy temporary file**.

Nếu dùng `proxy_cache`, Nginx còn đọc/ghi các cache object trên ổ đĩa. Cache hit không nhất thiết là “chỉ chạy trong RAM”: metadata/cache key có thể được quản lý trong bộ nhớ, nhưng nội dung body thường được đặt ở storage đã cấu hình. Một cache hit lạnh vẫn có thể cần đọc dữ liệu từ disk.

~~~text
Client ──request──> Nginx ───────────> Upstream
                       │                  │
                       │<──── response ───┘
                       ├── RAM buffers
                       ├── proxy temp file (nếu vượt ngưỡng)
                       └── proxy cache file (nếu bật cache và đủ điều kiện)
~~~

Các vùng lưu trữ khác nhau có thể cùng tranh IOPS hoặc băng thông. Một đợt upload lớn, cache miss dồn dập hoặc response bị spill ra tệp có thể làm chậm cả đường phục vụ tệp tĩnh.

### 3.5. Logging, xử lý bổ sung và TLS

`access_log` và `error_log` thường ghi tới tệp. Trên filesystem bận, việc ghi log có thể góp phần tăng thời gian xử lý. Ghi log theo buffer/flush có thể giảm số lần ghi, nhưng cũng làm log xuất hiện trễ và có thể mất một phần log chưa flush khi tiến trình lỗi.

TLS handshake, nén hoặc một mô-đun xử lý nội dung có thể tiêu thụ CPU đáng kể. Đây không phải nhất thiết là I/O tệp. Nếu đường xử lý đồng bộ giữ worker quá lâu, kết quả cuối cùng vẫn là event loop không tiến triển đều đặn.

Với WebSocket và gRPC, kết nối dài và nhiều luồng dữ liệu làm **độ trễ sự kiện** dễ thấy hơn: một sự kiện bị phục vụ muộn có thể làm heartbeat, stream data hoặc timeout diễn ra không đúng kỳ vọng. Việc có WebSocket/gRPC tự nó không gây blocking file I/O; vấn đề phát sinh khi chúng **chia sẻ worker** với công việc bị chặn.

## 4. Hệ quả ở cấp độ hệ thống

### 4.1. Head-of-line blocking trong một worker

Một request phục vụ file có thể giữ worker bận, khiến event xử lý socket khác phải đợi. Đây là dạng **head-of-line blocking trong lịch xử lý sự kiện**, khác với head-of-line blocking của giao thức HTTP/1.1 trên một kết nối.

Giả sử một worker đang phục vụ hàng trăm kết nối. Một lời gọi filesystem đột ngột mất 250 ms. Trong khoảng đó, nếu các sự kiện đến đều 400 sự kiện/giây, có thể có khoảng **100 sự kiện mới cần được xử lý sau đó** (`400 × 0,25 = 100`). Đây chỉ là minh họa về lượng công việc có thể bị dồn, **không phải** dự đoán chính xác số request lỗi hoặc độ trễ cuối cùng: hệ điều hành, phân phối worker và cơ chế I/O thực tế làm thay đổi kết quả.

Tác động thường thấy:

- **Tail latency tăng**: p95/p99 có thể xấu đi nhiều dù độ trễ trung bình chưa thay đổi đáng kể.
- **Timeout giả tạo**: kết nối mạng và backend vẫn còn sống, nhưng sự kiện đọc/ghi hoặc timer được xử lý muộn.
- **Bất công giữa request**: request nhẹ phải chờ request đụng phải disk chậm.
- **Sụt thông lượng hiệu dụng** nếu thao tác chặn lặp lại liên tục.
- **Dồn hàng đợi** ở nhiều tầng: socket buffer, hàng chờ accept, thread pool, request buffer hoặc ứng dụng phía sau.

### 4.2. Vì sao tăng `worker_connections` không chữa được?

`worker_connections` giới hạn số kết nối mà một worker có thể quản lý trong những điều kiện nhất định. Tăng giới hạn không khiến đoạn mã đồng bộ trả về nhanh hơn. Nếu worker bị chặn 250 ms, thêm khả năng giữ kết nối chỉ có thể làm nhiều kết nối cùng phải chờ.

Tăng `worker_processes` có thể giảm mức độ ảnh hưởng trong một số tình huống vì còn worker khác xử lý việc. Tuy nhiên, mọi worker vẫn có thể tranh cùng một ổ đĩa, và nếu tắc I/O lặp lại trên tất cả worker, vấn đề gốc không biến mất.

### 4.3. Vì sao backend chậm không nhất thiết làm worker chậm?

Với `proxy_pass` thông thường, Nginx dùng I/O socket không chặn. Một backend mất 800 ms để xử lý yêu cầu **có thể** khiến thời gian phản hồi của request đó là khoảng 800 ms, nhưng worker vẫn phục vụ các kết nối khác khi đang đợi dữ liệu.

Ngược lại, một mô-đun bên thứ ba gọi hàm đồng bộ để chờ backend hoặc đọc tệp trên NFS trong worker có thể chặn event loop. Vì vậy, khi thấy `$upstream_response_time` cao, không nên suy ra ngay worker bị khóa; cần kiểm tra thêm độ trễ của request tĩnh, CPU, disk và hoạt động của worker.

## 5. Những cơ chế giảm tác động và giới hạn của chúng

| Cơ chế | Giúp ích ở đâu | Không giải quyết được điều gì? |
|---|---|---|
| `sendfile` | Giảm copy khi gửi tệp trong điều kiện nền tảng hỗ trợ | Không đảm bảo không đợi page cache miss hoặc filesystem chậm |
| Page cache của hệ điều hành | Giữ dữ liệu được truy cập thường xuyên trong RAM | Không cứu được cache lạnh, working set quá lớn hoặc storage treo |
| `open_file_cache` | Cache file descriptor/metadata/kết quả tra cứu theo chính sách | Không cache toàn bộ nội dung tệp và không chữa disk read chậm |
| `aio threads` | Có thể chuyển **các thao tác file I/O được Nginx hỗ trợ** sang thread pool, để event loop không phải đợi trực tiếp | Không tự chuyển mọi lệnh ghi log, tệp tạm hay mô-đun đồng bộ sang thread |
| Native AIO/`aio on` | Cho phép asynchronous file I/O theo khả năng OS và cấu hình tương ứng | Không mặc nhiên áp dụng cho tất cả đường I/O; trên Linux có ràng buộc liên quan `directio` và căn chỉnh |
| `proxy_buffering` | Có thể tách nhịp đọc upstream khỏi tốc độ nhận của client | Nếu response lớn, có thể tăng áp lực tệp tạm và disk |
| `proxy_request_buffering` | Có thể tách nhịp client upload khỏi backend | Body lớn có thể phải ghi tệp tạm |
| Nhanh hơn / tách riêng storage | Giảm latency và tranh chấp I/O | Không sửa đoạn mã chặn CPU hoặc logic synchronous |
| Tăng số worker | Tăng khả năng phân bố một số sự kiện sang worker khác | Không loại bỏ blocking trong từng worker và không tăng IOPS vô hạn |

### 5.1. `open_file_cache`: tối ưu tra cứu, không phải cache nội dung

Ví dụ:

~~~nginx
http {
    open_file_cache max=10000 inactive=30s;
    open_file_cache_valid 60s;
    open_file_cache_min_uses 2;
    open_file_cache_errors on;

    server {
        listen 8080;
        root /srv/www;

        location /assets/ {
            try_files $uri =404;
        }
    }
}
~~~

Cấu hình hướng đến giảm các thao tác mở/tra cứu tệp được lặp lại khi điều kiện phù hợp. Phải hiểu vòng đời và thời gian hiệu lực của cache: nếu tệp bị cập nhật hoặc xóa, thông tin được giữ tạm có thể làm hành vi quan sát khác với đọc metadata mới mỗi lần.

Đặc biệt, `open_file_cache` **không giữ toàn bộ byte của `/assets/large.iso` trong RAM**. Muốn đọc file nhanh vẫn phụ thuộc page cache, thiết bị lưu trữ và mô hình truy cập.

### 5.2. `sendfile` và `aio threads`

Nếu yêu cầu chính là phục vụ tệp tĩnh lớn và có những lần đọc bị chặn, một hướng cần đánh giá là **threaded AIO** của Nginx. Tính năng này cần bản Nginx được biên dịch có hỗ trợ thread (thường kiểm tra tham số `--with-threads` qua `nginx -V`), đồng thời phụ thuộc nền tảng và phiên bản.

Ví dụ cấu hình học tập độc lập:

~~~nginx
# Main context: bên ngoài events/http/server.
thread_pool file_pool threads=16 max_queue=1024;

events {
    worker_connections 2048;
}

http {
    server {
        listen 8080;
        server_name files.example.test;

        location /files/ {
            root /srv/www;
            sendfile on;
            aio threads=file_pool;
        }
    }
}
~~~

Với URI `/files/archive.tar`, chỉ thị `root` trên ánh xạ tới đường dẫn `/srv/www/files/archive.tar`. Đây là ví dụ để xem mối liên hệ giữa `location`, tệp vật lý và đường gửi tệp.

- `thread_pool file_pool threads=16 max_queue=1024;` khai báo nhóm 16 thread với giới hạn hàng đợi 1.024 nhiệm vụ chờ. Các con số chỉ minh họa; kích thước tối ưu phụ thuộc disk, CPU và kiểu tải.
- `aio threads=file_pool;` yêu cầu Nginx giao các thao tác file I/O **được hỗ trợ** cho pool đó.
- Worker có thể tiếp tục nhận sự kiện khác trong khi thread thực hiện công việc đủ điều kiện; khi hoàn thành, kết quả được đưa trở lại luồng xử lý của worker.
- Pool không tạo thêm băng thông vật lý. Nếu disk quá chậm, hàng chờ tăng và có thể chạm `max_queue`; cần quan sát lỗi, latency và mức tải thay vì tăng threads vô hạn.

**Lưu ý tương thích:** không thể giả định tất cả bản Nginx hoặc tất cả bản đóng gói đều hỗ trợ `aio threads`. Hãy chạy `nginx -V` để xem build, `nginx -t` để kiểm tra cấu hình và đo đạc trên nền tảng thực tế. Tính năng phân luồng file I/O không phải giải pháp chung cho mọi đoạn mã blocking do ứng dụng/mô-đun tự viết.

### 5.3. `aio on` và `directio` không đồng nghĩa với `aio threads`

Nginx còn có các cơ chế AIO gắn với khả năng hệ điều hành. Trên Linux, native AIO cho file có những yêu cầu liên quan `directio` và căn chỉnh buffer; khi dùng đồng thời `sendfile`, việc Nginx chọn đường I/O còn phụ thuộc ngưỡng `directio` và phiên bản.

Không nên tự suy luận rằng:

- Bật `aio on` thì mọi lệnh đọc/ghi, kể cả access log, đều bất đồng bộ.
- Bật `directio` luôn tăng tốc: bỏ qua page cache trong một số đường đọc có thể làm workload đọc lặp lại chậm hơn.
- Bật `sendfile`, `aio threads` và `directio` cùng lúc sẽ luôn tạo kết quả nhanh nhất.

Thực hành đúng là **chọn cơ chế theo kiểu truy cập tệp, nền tảng và bản dựng**; sau đó so sánh kết quả dưới tải thật.

## 6. Điều tra một tình huống thực tế

Giả sử Nginx có hai route:

- `/assets/` trả ảnh và video từ một ổ đĩa gắn qua mạng.
- `/api/` proxy đến một backend HTTP nội bộ chạy khỏe.

Người dùng nhận thấy đôi lúc `/api/ping` phản hồi chậm tới 400 ms, dù backend trực tiếp thường trả trong 5 ms. Các lần chậm trùng với lúc nhiều người tải tệp lớn từ `/assets/`.

**Giả thuyết A:** đọc tệp từ storage gây blocking trong một hoặc nhiều worker, làm event xử lý API bị hoãn.

**Giả thuyết B:** network/storage dùng chung bị quá tải, nhưng worker vẫn xử lý event kịp; độ trễ tăng ở tầng khác.

**Giả thuyết C:** thiếu CPU do nén/TLS hoặc một mô-đun; request API bị phục vụ muộn.

Cần thu thập dữ liệu để phân biệt, thay vì kết luận ngay từ tương quan.

### 6.1. Ghi log để biết chậm ở proxy hay upstream

Ví dụ cấu hình log có thể đặt trong `http`:

~~~nginx
log_format perf
    '$remote_addr [$time_local] "$request" '
    'status=$status rt=$request_time '
    'uct=$upstream_connect_time urt=$upstream_response_time '
    'bytes=$body_bytes_sent';

access_log /var/log/nginx/access.log perf;
~~~

Giải thích các biến quan trọng:

- `$request_time`: thời gian xử lý request được Nginx ghi nhận, tính từ lúc đọc các byte đầu tiên của request đến khi ghi log lúc request hoàn tất.
- `$upstream_connect_time`: thời gian thiết lập kết nối với upstream ở những request có dùng upstream.
- `$upstream_response_time`: thời gian Nginx ghi nhận trong quá trình nhận phản hồi từ upstream; với nhiều lần thử upstream, giá trị có thể gồm nhiều phần.
- Với response tĩnh không đi qua upstream, các trường `$upstream_*` có thể mang giá trị `-`; đây là trạng thái bình thường.

Nếu `request_time` cao nhưng `upstream_response_time` thấp, cần xem các pha còn lại như upload của client, tốc độ client nhận phản hồi, tệp tĩnh, buffering hoặc xử lý trong proxy. **Chênh lệch này không tự chứng minh worker bị chặn**: hai thời gian có cách đo và phạm vi khác nhau.

### 6.2. Kiểm tra bản dựng và cấu hình đang chạy

~~~bash
nginx -v
nginx -V 2>&1
nginx -t
~~~

Hãy xác nhận mô-đun và khả năng thread AIO có mặt. Nếu xem toàn bộ cấu hình bằng `nginx -T`, cẩn thận với thông tin nhạy cảm có thể xuất hiện trong log đầu ra hoặc chỉ thị.

Quan sát những chỉ thị có thể tạo disk I/O:

- `root`/`alias`, `try_files`, `sendfile`, `aio`, `directio`.
- `client_body_buffer_size`, `client_body_temp_path`, `proxy_request_buffering`.
- `proxy_buffering`, `proxy_buffers`, `proxy_temp_path`, `proxy_cache_path`.
- `access_log`, `error_log` và đường dẫn lưu trữ thực tế.

Nếu mount chứa cache, temporary file và log cùng dùng một thiết bị, chúng có thể cạnh tranh I/O ngay cả khi đi qua các `location` khác nhau.

### 6.3. Đo trên hệ điều hành

Trên Linux, có thể sử dụng công cụ phù hợp nếu đã cài:

~~~bash
# Quan sát CPU, runnable queue và hoạt động I/O ở mức hệ thống.
vmstat 1

# Kiểm tra độ trễ, thời gian chờ và mức bận của thiết bị block.
iostat -xz 1

# Xem I/O theo tiến trình khi công cụ và quyền truy cập cho phép.
pidstat -d 1
~~~

Các trường như `await`, `aqu-sz` và `%util` trong `iostat` có ý nghĩa tùy phiên bản và thiết bị; đừng diễn giải một ngưỡng duy nhất cho mọi loại SSD, RAID hoặc storage ảo. Với NFS, object storage gateway hoặc filesystem mạng, phải quan sát thêm metric phía mount và máy chủ lưu trữ: thống kê block disk tại máy Nginx có thể không phản ánh toàn bộ đường I/O.

Có thể dùng profiler, tracing hoặc thống kê syscall để kiểm tra worker thực sự dành thời gian ở đâu, nhưng các công cụ gắn trực tiếp vào tiến trình có overhead và cần dùng đúng quyền, đúng môi trường.

### 6.4. Thiết kế phép thử kiểm chứng

1. Tạo lưu lượng `/api/ping` ổn định và ghi p50/p95/p99, request rate, lỗi và timeout.
2. Tạo thêm tải phục vụ tệp tĩnh với kích thước/truy cập đại diện; quan sát độ trễ API có thay đổi hay không.
3. So sánh **lần đọc đầu** với **những lần đọc lại** để tìm dấu hiệu page cache, nhưng không giả định lần sau luôn nóng.
4. Quan sát CPU, disk, network, filesystem từ xa và metric backend trong cùng thời điểm.
5. Thử một thay đổi riêng lẻ trong staging, ví dụ storage nhanh hơn, chuyển bớt tệp tạm/cache khỏi thiết bị đang tranh chấp, hoặc bật thread AIO nếu phù hợp; đo lại theo cùng tải.
6. Kiểm tra hoạt động trong trường hợp xấu: disk tăng độ trễ đột ngột, backend timeout, tải upload đồng thời cao và đường log bị nghẽn.

**Không chủ động xóa page cache của kernel hoặc tạo lỗi đĩa trên máy production chỉ để thử nghiệm.** Thay vào đó dùng môi trường staging hoặc workload không phá hủy phù hợp.

### 6.5. Ma trận suy luận nhanh

| Quan sát | Có thể gợi ý | Việc cần làm tiếp |
|---|---|---|
| API bị trễ khi tải file lạnh; backend trực tiếp vẫn nhanh | File I/O/metadata ảnh hưởng đến lịch worker hoặc tài nguyên máy | So sánh worker, thời gian syscall và số liệu storage; thử pool trên đường tệp phù hợp |
| `$upstream_response_time` tăng cùng lúc backend CPU tăng | Backend thật sự chậm hoặc phụ thuộc của backend chậm | Đo backend, database, queue và timeout; không quy hết cho Nginx |
| Upload lớn làm tăng disk write và `/api/` chậm | Body buffering hoặc temp file cùng tranh storage | Kiểm tra request temp path, kích thước buffer và chính sách streaming |
| Cache hit vẫn chậm trên disk | Cache object phải đọc từ storage hoặc page cache lạnh | Quan sát latency thiết bị, kích thước cache/working set và vị trí đặt cache |
| Worker CPU cao nhưng disk nhàn | Tính toán đồng bộ, nén, regex hoặc module gây tốn CPU | Profile CPU, xem module/config/traffic và giới hạn công việc mỗi request |
| Mọi kết nối chậm, bất kể static hay proxy | CPU, network, disk hoặc scheduler ở cấp máy; có thể nhiều worker cùng bị ảnh hưởng | Quan sát toàn hệ thống, không chỉ request log |
| Bật thread pool nhưng latency vẫn xấu | Đường I/O không được offload, pool đầy hoặc storage vẫn nghẽn | Xác nhận code path, queue, build flags, metric disk và kết quả trước/sau |

## 7. Nguyên tắc thiết kế để tránh worker bị giữ quá lâu

### 7.1. Giữ thời gian xử lý mỗi sự kiện ngắn và có thể dự đoán

Các công việc CPU nặng, đọc file không dự đoán được hoặc truy vấn đồng bộ trong module là rủi ro vì chúng giữ worker trước khi event loop xử lý công việc tiếp theo. Với mã mở rộng, cần xác minh API dùng cơ chế bất đồng bộ phù hợp và không đưa lời gọi chặn vào handler.

### 7.2. Phân tách loại I/O và giới hạn tải

- Đặt cache/temp/log trên storage có khả năng đáp ứng và đủ dung lượng; cân nhắc tách chúng khi có tranh chấp thực tế.
- Áp dụng giới hạn kích thước body, timeout, `limit_req` hoặc `limit_conn` khi có lý do nghiệp vụ và bảo vệ năng lực hệ thống.
- Dùng buffering có chủ đích. Stream upload có thể giảm ghi tệp tạm nhưng tăng thời gian backend giữ kết nối; response buffering giúp backend thoát sớm khỏi client chậm nhưng có thể cần temp file.
- Khi cần file throughput lớn, cân nhắc CDN hoặc dịch vụ phân phối nội dung riêng, giảm số lần Nginx chính phải đọc tệp lạnh.
- Không tăng số worker, thread pool hoặc buffer theo cảm tính. Mỗi lựa chọn có chi phí RAM, CPU, hàng chờ hoặc I/O.

### 7.3. Kết hợp logging và chẩn đoán lỗi

Theo dõi cả **request latency** và **độ trễ của tài nguyên nền**. Chỉ nhìn vào HTTP 200 không đủ để khẳng định hệ thống khỏe. Cần phân biệt p99 của endpoint tĩnh, p99 của proxy, thời gian backend, disk latency, mức tải CPU và thời gian lỗi. Với TLS/WebSocket/gRPC, nên bổ sung metric kết nối và timeout để phát hiện những gián đoạn ngắn mà health check HTTP đơn giản dễ bỏ sót.

## 8. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập 1: Phân tích timeline

Một worker Nginx nhận sự kiện cho ba request:

- A: gửi đến backend, backend xử lý 600 ms.
- B: phục vụ file; thao tác filesystem đồng bộ phải đợi 180 ms.
- C: request API đơn giản, backend trả trong 3 ms.

**Câu hỏi:** A và B khác nhau ở điểm nào đối với khả năng worker phục vụ C?

**Gợi ý:** Với I/O upstream theo cơ chế nonblocking, A chờ backend nhưng worker vẫn có cơ hội phục vụ C. Nếu B thực sự làm worker bị kẹt trong syscall 180 ms, sự kiện của C có thể phải chờ cho đến khi B trả quyền điều khiển. Độ trễ thực tế của C còn tùy thứ tự các sự kiện và worker nào sở hữu kết nối.

### Bài tập 2: Chọn giải pháp cho tệp tĩnh

Máy chủ phục vụ các file 1–2 GB trên storage có latency dao động. Bộ phận vận hành đề xuất: bật `open_file_cache`, bật `sendfile`, thử `aio threads` hoặc tăng `worker_connections` lên gấp 10.

**Câu hỏi:** Mỗi lựa chọn giải quyết vấn đề nào, lựa chọn nào không xử lý trực tiếp thời gian chờ đọc tệp?

**Gợi ý:** `open_file_cache` tối ưu metadata/file descriptor, `sendfile` giảm copy, `aio threads` có thể offload file I/O được hỗ trợ; `worker_connections` không làm syscall bị chặn nhanh hơn. Cần đo kết quả với cold-cache, warm-cache và hàng chờ thread pool.

### Bài tập 3: Phân biệt tác động của buffering

Sau khi bật proxy buffering, backend xử lý request nhanh hơn nhưng disk write tăng và p99 ở Nginx xấu đi khi response rất lớn.

**Câu hỏi:** Có thể xảy ra điều gì, và cần kiểm tra chỉ thị nào?

**Gợi ý:** Response có thể bị spill từ RAM buffer sang temp file. Kiểm tra `proxy_buffering`, kích thước `proxy_buffers`, giới hạn/đường dẫn temp file, tốc độ client nhận dữ liệu và trạng thái disk; không tắt buffering hàng loạt khi chưa hiểu backpressure.

### Bài tập 4: Tránh kết luận sai từ metrics

Log cho thấy `request_time=0.500` và `upstream_response_time=0.490` đối với request API. Đồng thời `/assets/` có những lần đọc chậm.

**Câu hỏi:** Có đủ bằng chứng để nói worker bị chặn 490 ms bởi disk không?

**Gợi ý:** Không. `upstream_response_time` phản ánh thời gian upstream theo cách đo của Nginx; cần đo thêm endpoint khác, backend trực tiếp và filesystem. Hai sự kiện xảy ra cùng thời điểm chưa chứng minh nguyên nhân.

## 9. Những điểm cần nhớ

1. **Một worker Nginx có thể quản lý nhiều kết nối vì phần lớn I/O mạng hoạt động theo sự kiện.** Khả năng này phụ thuộc vào việc code xử lý nhanh và trả về event loop.
2. **Filesystem thông thường có thể gây chờ đồng bộ** khi dữ liệu/metadata không có sẵn hoặc storage chậm; `sendfile` không bảo đảm xóa bỏ rủi ro page cache miss.
3. **File tạm, proxy cache và log** là các nguồn I/O ngoài tệp tĩnh. Cần xem toàn bộ đường đi dữ liệu trước khi kết luận backend hoặc proxy có lỗi.
4. **Backend phản hồi chậm và worker bị blocking** là hai tình huống khác nhau, dù đều có thể làm request chậm; đo cả upstream latency lẫn các metric của proxy và hệ thống.
5. **Thread AIO, cache và tối ưu storage** có phạm vi hiệu lực cụ thể. Xác nhận phiên bản/bản dựng, kiểm tra `nginx -t`, đo dưới tải thực tế và theo dõi p95/p99, disk latency cũng như hàng chờ trước khi triển khai.

Các đoạn cấu hình trong bài dùng để minh họa cơ chế trên một bản Nginx tương thích. Khi triển khai thật, cần bổ sung bảo vệ TLS/HTTPS, giới hạn truy cập, quyền thư mục và logging phù hợp với hệ thống đang vận hành.
