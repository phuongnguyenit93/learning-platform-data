# Cách worker sử dụng CPU, bộ nhớ, socket và bộ mô tả tệp

## 1. Vì sao cần hiểu tài nguyên của worker Nginx?

Trong một hệ thống web, Nginx có thể phục vụ tệp tĩnh, làm reverse proxy trước ứng dụng, phân phối yêu cầu cho nhiều backend, kết thúc TLS/HTTPS, xử lý WebSocket hoặc gRPC. Để cấu hình và chẩn đoán đúng, ta cần biết một **worker process** dùng những tài nguyên nào khi nhận và xử lý các kết nối.

Nginx nổi bật nhờ kiến trúc **hướng sự kiện (event-driven)**. Thay vì tạo một tiến trình hoặc một luồng riêng cho mỗi client, một worker có thể theo dõi nhiều kết nối mạng trong một vòng lặp sự kiện. Cách tổ chức này thường tiết kiệm chi phí lập lịch hơn khi có nhiều kết nối đồng thời, đặc biệt trong các tình huống I/O mạng.

Nhưng “không có một thread cho mỗi request” **không có nghĩa** kết nối không tiêu thụ tài nguyên. Mỗi kết nối TCP, mỗi request đang xử lý, mỗi bộ đệm và mỗi tệp đang mở vẫn sử dụng CPU, bộ nhớ, socket hoặc **file descriptor (FD, bộ mô tả tệp)**. Các giới hạn khác nhau có thể khiến Nginx nghẽn dù backend vẫn còn khỏe.

**Mục tiêu học tập**

Sau bài học, bạn có thể:

1. Mô tả cách master process và worker process phối hợp khi Nginx chạy.
2. Giải thích vòng lặp sự kiện giúp một worker phục vụ nhiều kết nối như thế nào.
3. Phân biệt CPU time, bộ nhớ tiến trình, bộ nhớ kernel, socket và file descriptor.
4. Ước lượng sơ bộ giới hạn kết nối khi Nginx làm reverse proxy và cân bằng tải.
5. Đọc cấu hình liên quan đến `worker_processes`, `worker_connections`, `worker_rlimit_nofile` và `upstream keepalive`.
6. Kiểm tra được triệu chứng cạn FD, áp lực bộ nhớ, CPU cao và quá nhiều kết nối bằng các công cụ Linux.

## 2. Master process, worker process và đường đi của yêu cầu

Một bản triển khai Nginx điển hình gồm **một master process** và **nhiều worker process**. Tùy tính năng, còn có tiến trình phụ phục vụ cache hoặc các chức năng khác.

```text
                         Hệ điều hành
                               │
                         Nginx master
                  đọc cấu hình, quản lý worker
                               │
                ┌──────────────┼──────────────┐
                ▼              ▼              ▼
             Worker 1       Worker 2       Worker 3
                │              │              │
              Event          Event          Event
              loop           loop           loop
                │              │              │
                └──────────┬───┴──────────────┘
                           │
                    Listen TCP :443
                           ▲
                           │
                        Clients
                           │
              ┌────────────┴────────────┐
              ▼                         ▼
          Nội dung tĩnh           HTTP upstream
                                  ├── Backend A
                                  └── Backend B
```

Sơ đồ thể hiện quan hệ logic; không có nghĩa các worker thay nhau xử lý từng đoạn của **cùng một** request.

**Master process** chịu trách nhiệm chính về khởi động, đọc và kiểm tra cấu hình khi khởi tạo, quản lý worker, nhận tín hiệu reload/shutdown. Nó thường không chạy vòng lặp HTTP request cho client. Trong cách tổ chức thông dụng, master thiết lập các listening socket và worker kế thừa quyền truy cập socket đó. Với một số lựa chọn như `reuseport`, mỗi worker có thể có listening socket riêng.

**Worker process** trực tiếp nhận kết nối được hệ điều hành báo sẵn sàng, đọc dữ liệu, phân tích HTTP, áp dụng `server`/`location`, phục vụ tài nguyên hoặc chuyển tiếp đến backend rồi gửi phản hồi. Mỗi worker là một **tiến trình hệ điều hành** có không gian địa chỉ và giới hạn tài nguyên của riêng nó.

Thông thường, trong worker Nginx, vòng lặp sự kiện chính chạy trên một luồng thực thi; vì vậy một worker xử lý các event theo lượt, không đồng nghĩa thực thi mã CPU của mọi kết nối cùng một lúc. Nginx vẫn có thể dùng **thread pool cho một số công việc I/O** khi được biên dịch và cấu hình phù hợp, nên tránh tuyệt đối hóa rằng Nginx “không dùng thread”.

### Vòng đời ngắn của một request reverse proxy

```text
Client                   Nginx worker                         Backend
  │                           │                                  │
  │ TCP connect               │                                  │
  ├──────────────────────────>│ accept()                         │
  │                           │ [FD client đã được tạo]           │
  │ GET /api/orders           │                                  │
  ├──────────────────────────>│ đọc request, chọn location        │
  │                           │                                  │
  │                           │ TCP connect / reuse keepalive    │
  │                           ├─────────────────────────────────>│
  │                           │ [FD upstream đang dùng]          │
  │                           │ GET /api/orders                  │
  │                           ├─────────────────────────────────>│
  │                           │<─────────────────────────────────┤
  │<──────────────────────────┤ chuyển tiếp response             │
  │                           │                                  │
  │ có thể giữ keepalive      │ trả FD upstream về pool          │
  │ hoặc đóng kết nối         │ hoặc đóng; tiếp tục event loop   │
```

Ở giai đoạn proxy đang trao đổi với backend, Nginx thường có **ít nhất hai kết nối mạng liên quan**: kết nối client–Nginx và kết nối Nginx–backend. Mỗi TCP socket đang mở tương ứng với một FD **trong tiến trình sở hữu nó**. Với trang tĩnh, Nginx có thể mở thêm FD cho file nội dung. Với HTTPS, phiên TLS dùng tài nguyên CPU/bộ nhớ bổ sung nhưng không mặc nhiên tạo thêm một socket TCP chỉ vì có mã hóa.

## 3. Worker sử dụng CPU như thế nào?

### 3.1. Vòng lặp sự kiện khác mô hình một luồng cho mỗi kết nối

Trên Linux, Nginx thường dùng cơ chế thông báo sẵn sàng I/O như `epoll`; trên các hệ điều hành khác có thể dùng cơ chế tương ứng, ví dụ `kqueue` trên FreeBSD. Worker đăng ký quan tâm tới các sự kiện đọc/ghi và xử lý khi hệ điều hành cho biết socket có thể tiếp tục tiến triển.

Mã giả sau minh họa ý tưởng, **không phải mã nguồn hay thứ tự thực thi đầy đủ của Nginx**:

```text
while (worker còn chạy) {
    events = đợi_sự_kiện_I_O_sẵn_sàng();

    for (event in events) {
        if (listen socket sẵn_sàng)  nhận_kết_nối_mới();
        if (client có_dữ_liệu)       đọc_và_xử_lý_yêu_cầu();
        if (upstream sẵn_sàng)       đọc_hoặc_ghi_với_backend();
        if (client ghi_được)        gửi_tiếp_phản_hồi();
    }

    xử_lý_timer_và_công_việc_liên_quan();
}
```

Khi một worker chờ backend phản hồi qua socket **không chặn (nonblocking)**, nó không phải đứng đợi riêng backend đó; nó có thể xử lý các socket khác đang sẵn sàng. Do đó, hàng nghìn kết nối có thể được một worker quản lý mà không cần hàng nghìn luồng ứng dụng.

Tuy nhiên, xử lý CPU vẫn tiêu tốn thời gian thực. Một thao tác chiếm CPU quá lâu hoặc một thao tác chặn không được chuyển cho cơ chế phù hợp có thể làm nhiều kết nối khác trong cùng worker phản hồi chậm.

### 3.2. Những thao tác có thể tiêu hao CPU

| Công việc của Nginx | Tác động CPU thường gặp |
|---|---|
| Phân tích HTTP, chọn `server`/`location`, xử lý header | Có chi phí cho mỗi yêu cầu; cấu hình regex phức tạp có thể làm tăng CPU |
| Bắt tay TLS, mã hóa/giải mã HTTPS | Tăng CPU khi tạo nhiều phiên TLS hoặc lưu lượng mã hóa lớn |
| Nén `gzip` và các bộ lọc nội dung | Tiêu hao CPU để đổi lấy băng thông thấp hơn |
| Kiểm soát truy cập, rate limit, logging | Thêm công việc cho đường đi request |
| Reverse proxy đọc/ghi dữ liệu | CPU cho xử lý sự kiện, copy/buffer và giao thức; thường còn phụ thuộc I/O |
| Phục vụ file lớn với `sendfile` | Có thể giảm copy dữ liệu qua user space; vẫn dùng tài nguyên kernel, bộ nhớ và mạng |

**Nginx không thể làm CPU của backend tăng theo cùng một cách như CPU của chính nó.** Nếu ứng dụng phía sau mất 2 giây để truy vấn dữ liệu, Nginx thường chỉ giữ trạng thái yêu cầu và đợi I/O; cần đo riêng CPU của backend.

### 3.3. Chọn số worker

Ở ngữ cảnh chính của file `nginx.conf`:

```nginx
worker_processes auto;
```

Tùy chọn `auto` để Nginx xác định số worker theo số bộ xử lý mà hệ thống nhìn thấy. Nhiều worker cho phép hệ điều hành lập lịch các worker lên nhiều CPU, nhưng:

- **Một worker không đồng nghĩa với một CPU lõi cố định.** Hệ điều hành có thể chuyển worker giữa các lõi, trừ khi có chính sách affinity.
- **Nhiều worker hơn không tự động tăng thông lượng.** Hiệu năng còn phụ thuộc CPU thật được cấp, giới hạn cgroup/container, workload, khóa chia sẻ, ổ đĩa, backend và kết nối mạng.
- Nếu chương trình chạy trong container có quota CPU thấp hơn số CPU nhìn thấy, cần kiểm tra quota và benchmark thực tế thay vì chỉ dựa vào `auto`.
- `worker_cpu_affinity` có thể ghim worker vào CPU theo cấu hình phù hợp, nhưng đó là lựa chọn điều chỉnh chuyên sâu; không cần đặt mặc định cho mọi hệ thống.

Với reverse proxy tải nhẹ, số worker thường ít quan trọng hơn **khả năng kết nối đến backend và cấu hình buffer/FD**. Với lưu lượng TLS, nén lớn hoặc rất nhiều request/giây, CPU worker có thể trở thành giới hạn rõ rệt.

## 4. Worker sử dụng bộ nhớ ra sao?

Câu “một kết nối Nginx tốn bao nhiêu RAM?” không có một đáp án cố định. Chi phí thay đổi theo giao thức, trạng thái, kích thước header/body, cấu hình buffer, cache, TLS, module và số request đang hoạt động.

### 4.1. Bốn nơi tiêu thụ bộ nhớ dễ nhầm lẫn

| Khu vực | Chứa gì? | Cần nhớ |
|---|---|---|
| **Bộ nhớ riêng của worker** | Đối tượng connection/request, cấu trúc parser, các buffer proxy, TLS state và dữ liệu module | Nhiều worker có bộ nhớ riêng; tải của từng worker có thể khác nhau |
| **Shared memory zone của Nginx** | Trạng thái dùng chung giữa worker, chẳng hạn các zone rate limit, thống kê/metadata cache | Nhiều worker ánh xạ cùng vùng; không cộng toàn bộ vùng chia sẻ cho từng worker |
| **Bộ nhớ kernel** | Socket và bộ đệm TCP, trạng thái kết nối, các cấu trúc hệ điều hành | Không thể chỉ nhìn RSS của Nginx để thấy toàn bộ chi phí mạng |
| **Page cache của hệ điều hành / dữ liệu trên đĩa** | Dữ liệu file đã đọc, dữ liệu cache file và các tệp tạm | File cache không đồng nghĩa toàn bộ nội dung nằm trong RAM của worker |

Ví dụ, `proxy_cache_path` có thể dùng **disk cache** cho response, trong khi `keys_zone` giữ **metadata cache trong shared memory**. Đây là hai loại tài nguyên khác nhau. Tương tự, `open_file_cache` lưu cache thông tin file và có thể giữ FD mở; không phải cache toàn bộ nội dung file vào heap của worker.

Khi quan sát `ps` hoặc `top`, chỉ số **RSS** của nhiều worker có thể cùng tính một số trang nhớ chung. Muốn phân tích kỹ mức tiêu thụ vật lý, cần quan sát thêm thông tin chia sẻ hoặc PSS/`smaps_rollup` nếu hệ điều hành hỗ trợ; cộng thẳng RSS của mọi worker có thể đếm trùng bộ nhớ.

### 4.2. Bộ đệm khi Nginx làm reverse proxy

Nginx không nhất thiết chuyển từng byte của upstream ngay tức thì ra client. Nếu `proxy_buffering on`, Nginx có thể đọc response từ backend vào các buffer, gửi cho client theo tốc độ của client, hoặc dùng tệp tạm khi response lớn và cấu hình cho phép.

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_buffering on;
    proxy_buffer_size 16k;
    proxy_buffers 8 16k;
}
```

Trong ví dụ này, cấu hình cho một response có một buffer ban đầu kích thước 16 KiB và tối đa tám buffer bổ sung kích thước 16 KiB theo cơ chế `proxy_buffers`: tổng dung lượng **cấu hình** là 16 + 8 × 16 = **144 KiB** cho các buffer response tương ứng, chưa kể cấu trúc request và những chi phí khác. Nginx có thể cấp phát và sử dụng theo nhu cầu; con số 144 KiB **không phải** lượng RAM cố định mà mọi client đều chiếm.

Nếu giả sử có 2.000 response đồng thời đều sử dụng hết lượng buffer nói trên, riêng phần buffer này có thể xấp xỉ:

\[
2\,000 \times 144\ \mathrm{KiB}
= 288\,000\ \mathrm{KiB}
\approx 281{,}25\ \mathrm{MiB}.
\]

Đây là **kịch bản minh họa** để thấy tác động nhân theo mức đồng thời, không phải công thức dự báo bộ nhớ chính xác cho cấu hình Nginx bất kỳ. Các buffer, cấu trúc TLS, cache, kết nối rảnh và bộ nhớ kernel vẫn phải tính riêng.

### 4.3. Các tình huống làm thay đổi bộ nhớ

- **Keepalive client:** giữ trạng thái kết nối và socket khi tạm thời không có request mới; ít CPU bắt tay lại hơn nhưng tốn tài nguyên cho kết nối nhàn rỗi.
- **Upstream keepalive:** giữ một số kết nối tới backend để tái sử dụng; giảm chi phí kết nối nhưng vẫn giữ FD và bộ nhớ liên quan.
- **WebSocket:** kết nối sống lâu, cần quản lý trạng thái và hai đầu socket qua thời gian dài.
- **HTTP/2/gRPC:** nhiều request/stream có thể chia sẻ một kết nối TCP ở phía client, trong khi mỗi stream đang hoạt động vẫn có thể tạo thêm trạng thái xử lý, buffer và kết nối upstream theo cách proxy hoạt động.
- **HTTPS:** thêm trạng thái TLS, mã hóa và bộ đệm; tái sử dụng phiên/kết nối có thể giảm chi phí bắt tay.
- **Upload file lớn:** body không nhất thiết giữ trọn trong RAM; Nginx có thể ghi ra thư mục tạm theo kích thước và cấu hình `client_body_buffer_size`/`client_body_temp_path`.
- **Cache:** metadata/cache zone, file cache trên đĩa và page cache của OS cần được theo dõi tách biệt.

Do đó, khi RAM tăng cao, hãy hỏi **bao nhiêu kết nối đang mở**, **bao nhiêu request thật sự đang xử lý**, **mỗi request giữ bao nhiêu buffer**, và **bộ nhớ nào thuộc kernel hoặc vùng shared memory**.

## 5. Socket và file descriptor: quan hệ và vòng đời

### 5.1. Socket là gì? FD là gì?

**Socket** là điểm giao tiếp để một tiến trình thực hiện I/O mạng. TCP socket biểu diễn các thao tác trên kết nối; còn Unix-domain socket có thể dùng để giao tiếp giữa các tiến trình trên cùng máy.

**File descriptor (FD)** là một số nguyên nhỏ mà **một tiến trình** dùng để tham chiếu tới tài nguyên I/O đang mở: socket, file, pipe, event polling object và một số tài nguyên kernel khác. Cùng số FD như `7` có thể chỉ hai tài nguyên hoàn toàn khác nhau trong hai worker.

Nói cách khác:

- Socket là **một loại tài nguyên I/O**.
- FD là **tay cầm (handle) trong tiến trình** để tham chiếu tới tài nguyên I/O đó.
- Một kết nối mạng đang mở thường giữ một socket FD ở phía Nginx.
- **Không phải FD nào cũng là socket.** FD còn được dùng cho file tĩnh, file log, file cache/tạm, pipe và các tài nguyên nội bộ.
- Mức giới hạn FD là **theo tiến trình**; không phải một số duy nhất chia đều cho toàn bộ các worker.

### 5.2. Các FD thường gặp ở worker

| Loại FD | Khi nào xuất hiện? | Cần lưu ý |
|---|---|---|
| **Listening socket** | Nginx lắng nghe `:80`, `:443` hoặc cổng khác | Có thể được nhiều worker kế thừa/chia sẻ; khi dùng `reuseport` có thể là socket riêng cho worker |
| **Client socket** | TCP client được `accept()` | Mở trong suốt thời gian kết nối, kể cả keepalive rảnh |
| **Upstream socket** | Reverse proxy kết nối backend HTTP, TCP hoặc Unix socket | Tăng thêm FD khi request sử dụng backend; connection pool giữ socket nhàn rỗi |
| **File tĩnh** | Nginx đọc HTML, CSS, ảnh hoặc file download | Có thể đóng sau phục vụ hoặc được cache FD tùy cấu hình |
| **File log** | Ghi access/error log | FD có thể tồn tại lâu và được nhiều tiến trình dùng theo cơ chế của hệ điều hành |
| **File tạm/cache** | Buffer request/response ra đĩa, proxy cache | Tải lớn có thể tăng áp lực FD và disk I/O |
| **Event/IPC** | Epoll, pipe hoặc kênh điều khiển giữa tiến trình | Cũng nằm trong ngân sách FD của worker |

Cần tách biệt **kết nối được lập ở mức TCP** với **request HTTP**. Một kết nối keepalive có thể phục vụ nhiều request tuần tự. Một kết nối HTTP/2 có thể phục vụ nhiều stream đồng thời. Vì vậy **số request/giây, request đang xử lý, socket và FD không phải bốn cách gọi cùng một chỉ số**.

### 5.3. Mỗi kiểu lưu lượng chiếm socket ra sao?

```text
A. Nginx phục vụ file tĩnh:
Client TCP ──[1 socket FD phía Nginx]──> Worker ──[có thể mở file FD]──> File

B. Nginx làm reverse proxy HTTP/1.1:
Client TCP ──[client FD]──> Worker ──[upstream FD]──> Backend TCP

C. WebSocket sau khi nâng cấp:
Client TCP ══[FD sống lâu]══ Worker ══[FD sống lâu]══ Backend TCP

D. HTTP/2 từ client:
1 TCP client FD ──> Worker ──> nhiều request/stream đồng thời,
                              có thể cần nhiều upstream FD
```

Trong trường hợp B, cùng một request thường gắn với hai kết nối TCP phía Nginx trong lúc chuyển tiếp. Điều này giải thích vì sao dùng `worker_connections = 4096` **không có nghĩa** một worker xử lý được 4096 client reverse proxy đang hoạt động đồng thời.

## 6. Ba nhóm giới hạn cần phân biệt

### 6.1. `worker_processes`: số tiến trình

```nginx
worker_processes auto;
```

Directive này đặt số worker xử lý lưu lượng. Nó ảnh hưởng khả năng tận dụng CPU, số vòng lặp sự kiện và số lượng ngân sách tài nguyên **theo tiến trình**. Nó không trực tiếp đặt số request/giây.

### 6.2. `worker_connections`: số connection được quản lý bởi mỗi worker

Trong khối `events`:

```nginx
events {
    worker_connections 4096;
}
```

`worker_connections` giới hạn số connection đồng thời một worker có thể mở/quản lý theo mô hình kết nối của Nginx. Với reverse proxy, nó **bao gồm cả kết nối tới backend**, chứ không chỉ client. Các FD khác như file và log vẫn tiêu thụ giới hạn FD của hệ điều hành.

Công thức sơ bộ:

\[
C_{\text{tổng, lý thuyết}} = W \times C_{\text{worker}}
\]

Trong đó `W` là số worker, `C_worker` là `worker_connections`. Công thức này mô tả **tổng số slot connection tối đa theo cấu hình**, không phải số client HTTP có thể phục vụ thành công.

Ví dụ, 4 worker × 4096 slot = **16.384 connection slot**. Nếu tất cả yêu cầu đang hoạt động là reverse proxy HTTP/1.1 với một client socket và một upstream socket cho mỗi yêu cầu, ước lượng lý tưởng ban đầu là khoảng **8.192 request đang proxy đồng thời**. Con số thực có thể thấp hơn đáng kể vì keepalive rảnh, các connection khác, FD phụ, giới hạn hệ điều hành, tài nguyên bộ nhớ, CPU, cổng kết nối nguồn, giới hạn backend và phân bố tải giữa worker.

Với HTTP/2, nhiều request có thể chia sẻ cùng một client TCP socket, nên không áp dụng máy móc phép chia đôi nói trên. Khi có WebSocket sống lâu, tốc độ request/giây có thể thấp mà nhiều connection slot vẫn bị chiếm.

### 6.3. `RLIMIT_NOFILE`: tổng FD được phép mở cho một tiến trình

Ngay cả khi `worker_connections` cho phép nhiều kết nối, worker cũng không thể mở vô hạn FD. Linux áp dụng soft/hard limit cho số FD mở của tiến trình, thường được gọi là **nofile limit** hay `RLIMIT_NOFILE`.

Nginx có directive ở ngữ cảnh chính:

```nginx
worker_rlimit_nofile 16384;
```

Nó yêu cầu điều chỉnh mức giới hạn FD của **worker process**. Nhưng còn phải kiểm tra quyền và hard limit, giới hạn do trình quản lý dịch vụ hoặc hệ thống cấp. Ví dụ, nếu Nginx chạy dưới systemd, cấu hình `LimitNOFILE` của unit cũng có ảnh hưởng. Việc khai báo `worker_rlimit_nofile` không tự đảm bảo mọi giới hạn hệ điều hành và quyền tài nguyên đều cho phép mức đó.

Một số giới hạn liên quan khác:

- **Listen backlog:** số kết nối chờ được ứng dụng `accept()`, khác với số socket đã được worker chấp nhận.
- **Bộ nhớ socket TCP/kernel:** nhiều kết nối vẫn dùng RAM kernel, kể cả worker không giữ body trong bộ nhớ user space.
- **Connection tracking, giới hạn cổng nguồn, firewall/NAT:** đặc biệt quan trọng khi Nginx mở rất nhiều kết nối **đi ra** cùng các backend.
- **Giới hạn phía backend:** backend chỉ chấp nhận một số kết nối nhất định, dẫn tới lỗi dù Nginx còn FD.

Không nên chỉ tăng `worker_connections` khi thấy lỗi “quá tải”. Cần xác định **giới hạn nào thật sự chạm ngưỡng**.

## 7. Cấu hình minh họa tài nguyên cho reverse proxy

Đây là một ví dụ `nginx.conf` tối giản để học các tham số chính. Giả sử có hai backend HTTP thực sự đang chạy ở `127.0.0.1:9001` và `127.0.0.1:9002` trên cùng máy. Ví dụ dùng HTTP cổng `8080` để không cần chứng chỉ TLS hay quyền bind cổng đặc quyền trong bài thực hành.

```nginx
# Main context
worker_processes auto;
worker_rlimit_nofile 16384;

events {
    worker_connections 4096;
}

http {
    upstream app_pool {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;

        # Số kết nối upstream NHÀN RỖI được cache trên mỗi worker.
        # Không phải giới hạn tổng kết nối tới backend.
        keepalive 32;
    }

    server {
        listen 8080;
        server_name localhost;

        # Khoảng thời gian giữ kết nối HTTP client ở trạng thái idle.
        keepalive_timeout 15s;

        location / {
            proxy_pass http://app_pool;

            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;

            proxy_buffering on;
            proxy_buffer_size 16k;
            proxy_buffers 8 16k;
        }
    }
}
```

Cấu hình cần được đặt đúng cấp file cấu hình; các bản phân phối khác nhau có thể có tổ chức `include` khác nhau. Nếu sửa file Nginx đang dùng trong thực tế, phải gộp các directive theo đúng ngữ cảnh hiện hữu thay vì lồng một khối `http` thứ hai.

Đọc cấu hình theo góc nhìn tài nguyên:

- `worker_processes auto`: tạo số worker theo CPU mà Nginx phát hiện.
- `worker_rlimit_nofile 16384`: đặt mức nofile mong muốn cho mỗi worker, còn tùy giới hạn hệ điều hành thực tế.
- `worker_connections 4096`: ngân sách connection slot của mỗi worker.
- `upstream keepalive 32`: **mỗi worker** giữ lại tối đa 32 kết nối upstream **nhàn rỗi trong cache của upstream này**; không giới hạn số kết nối upstream đang hoạt động là 32.
- `keepalive_timeout 15s`: giảm thời gian socket client nhàn rỗi bị giữ quá lâu, đổi lại có thể tăng kết nối lại.
- `proxy_buffers` và `proxy_buffer_size`: quyết định phần bộ nhớ có thể dành cho buffering của các response đang xử lý.
- `proxy_connect_timeout` và `proxy_read_timeout`: giới hạn thời gian chờ trong các tình huống khác nhau; timeout không đồng nghĩa giới hạn tổng thời gian một response hoàn tất.

**Đừng hiểu `keepalive 32` là “32 kết nối cho mỗi server” hay “tối đa 32 client”.** Đây là số kết nối upstream **nhàn rỗi được lưu để tái sử dụng cho cả nhóm upstream trên mỗi worker**. Số kết nối mở thực tế còn có kết nối đang hoạt động và có thể vượt số cache này.

Để thử trên máy Linux có Nginx và backend phù hợp:

```bash
sudo nginx -t
sudo nginx -s reload

curl -i -H 'Host: localhost' http://127.0.0.1:8080/
```

Chỉ reload sau khi `nginx -t` thành công. Nếu backend chưa chạy, cấu hình có thể hợp lệ nhưng request vẫn nhận `502 Bad Gateway`; đó là vấn đề kết nối tới backend, không nhất thiết là lỗi cú pháp.

## 8. Theo dõi CPU, bộ nhớ, socket và FD trên Linux

Khi chẩn đoán, nên đo **cùng lúc** cả bốn nhóm tài nguyên, rồi đối chiếu với access log, error log và trạng thái backend.

### 8.1. Xác định tiến trình Nginx

```bash
ps -eo pid,ppid,%cpu,rss,comm,args | grep '[n]ginx'
```

Kết quả thường có một tiến trình master và nhiều worker. Các cột quan trọng:

- `PID`: mã tiến trình để kiểm tra giới hạn FD cụ thể.
- `PPID`: quan hệ cha–con, giúp nhận ra worker trực thuộc master.
- `%CPU`: tỷ lệ CPU mà tiến trình sử dụng trong khoảng thống kê của lệnh.
- `RSS`: bộ nhớ vật lý ánh xạ trong tiến trình, có thể bao gồm vùng shared memory.

Nếu các worker dùng CPU khác nhau nhiều, có thể lưu lượng không chia đều, hoặc một số kết nối dài hạn tập trung vào vài worker; phải xem thêm số connection và loại workload.

### 8.2. Kiểm tra giới hạn và FD đang mở

Trước hết tìm PID thật của **worker** rồi thay `12345` trong các lệnh sau:

```bash
cat /proc/12345/limits
ls -1 /proc/12345/fd | wc -l
ls -l /proc/12345/fd | head -30
```

Trong `/proc/12345/limits`, tìm dòng `Max open files` để biết soft và hard limit hiện áp dụng **cho đúng worker đó**. Đếm `/proc/12345/fd` cho biết xấp xỉ số FD tại thời điểm đo, bao gồm socket, file và các loại FD khác; đây là số đo tức thời, không phải số request đang chạy.

Nếu Nginx chạy dưới systemd, có thể xem giá trị unit đang áp dụng:

```bash
systemctl show nginx -p LimitNOFILE
```

Lệnh `ulimit -n` trên shell đang dùng chỉ cho biết giới hạn của **shell đó**, không chứng minh worker được systemd khởi động có cùng giới hạn. Trên một số bản cài đặt tên unit dịch vụ có thể khác `nginx`.

### 8.3. Quan sát listening socket và kết nối mạng

```bash
sudo ss -ltnp
sudo ss -tanp | grep ':8080'
```

`ss -ltnp` liệt kê các socket TCP đang lắng nghe, giúp phát hiện Nginx có bind đúng `:8080` hoặc `:443`. `ss -tanp` liệt kê trạng thái TCP và tiến trình liên quan nếu đủ quyền; với backend ở `127.0.0.1:9001`, `9002`, có thể lọc thêm theo các cổng đó để quan sát kết nối upstream. Công cụ `lsof -p 12345` (nếu được cài) cũng có thể giúp phân loại FD của worker.

**Chú ý:** một số trạng thái TCP như `TIME_WAIT` tồn tại ở mức kernel sau khi tiến trình đã đóng socket; không nên mặc định coi mỗi dòng `TIME_WAIT` là một FD đang mở của worker.

### 8.4. Kết hợp log với số liệu tài nguyên

Trong `http`, có thể tạo định dạng log dùng khi phân tích reverse proxy:

```nginx
log_format upstream_timing
    '$remote_addr "$request" $status '
    'rt=$request_time '
    'ua=$upstream_addr '
    'us=$upstream_status '
    'urt=$upstream_response_time';
```

Sau đó cấu hình `access_log` dùng định dạng này trong `server`, ví dụ:

```nginx
access_log /var/log/nginx/access.log upstream_timing;
```

Đường dẫn log tùy bản cài đặt và quyền ghi của tiến trình. Các biến quan trọng:

- `$request_time`: thời gian xử lý request tại Nginx theo định nghĩa của module log.
- `$upstream_addr`: địa chỉ backend đã được liên hệ.
- `$upstream_status`: mã trạng thái từ upstream hoặc dữ liệu tương ứng.
- `$upstream_response_time`: thời gian phản hồi upstream; có thể có nhiều giá trị nếu Nginx thử nhiều upstream.

Log thời gian giúp phân biệt backend phản hồi chậm với worker bận xử lý hoặc kết nối khách hàng chậm, dù vẫn cần đối chiếu thời gian và chỉ số hệ điều hành để kết luận.

## 9. Tình huống thực tế: chọn tham số và tìm điểm nghẽn

Giả sử một dịch vụ `NETWORK_PROXY_NGINX` chạy bốn worker, mỗi worker cấu hình `worker_connections 4096`. Nginx đứng trước hai API, nhận HTTPS từ client và giữ upstream keepalive. Một lúc tải tăng, một phần request bị `502`/`504`.

Nếu chỉ tính `4 × 4096 = 16384` rồi nói rằng hệ thống chịu 16.384 người dùng đồng thời, ta đã bỏ qua nhiều lớp tài nguyên.

### Bước 1: Xác định loại kết nối

- Request HTTP/1.1 thông thường đang proxy thường cần client FD và upstream FD.
- Kết nối client nhàn rỗi vẫn có thể giữ client FD.
- Pool upstream giữ một số socket nhàn rỗi để tái sử dụng.
- WebSocket giữ lâu cả socket client và upstream.
- Một kết nối HTTP/2 có thể mang nhiều request/stream; phải đếm cả số stream đang xử lý và tài nguyên từng request.

### Bước 2: Kiểm tra ngân sách FD thực của worker

Nếu `/proc/PID/limits` cho thấy giới hạn mở file thấp hơn dự kiến, worker có thể hết FD **trước** khi chạm mục tiêu `worker_connections`. Trong error log, những thông điệp như `Too many open files` hoặc lỗi `accept()`/`socket()`/`open()` với `EMFILE` gợi ý giới hạn FD theo tiến trình.

Ngược lại, log dạng `worker_connections are not enough` gợi ý giới hạn connection slot của worker; nâng nofile **một mình** không giải quyết giới hạn cấu hình này.

### Bước 3: So CPU và bộ nhớ với lưu lượng

Nếu CPU worker gần đầy trong lúc TLS handshake hoặc gzip tăng mạnh, tăng giới hạn FD sẽ không tạo thêm năng lực CPU. Nếu RSS/PSS hoặc bộ nhớ máy tăng theo số response proxy đồng thời, cần xem lại kích thước buffer, response lớn, số kết nối và khả năng dùng temporary file.

### Bước 4: Xác minh backend và mạng

Nếu backend không nhận kết nối mới, bị reset, timeout hoặc trả response chậm, Nginx có thể báo lỗi dù bản thân worker còn tài nguyên. Kiểm tra log upstream, số kết nối đang chờ/đang mở tới backend, CPU/RAM/backend pool trước khi đổi cấu hình một cách đại trà.

### Bảng chẩn đoán nhanh

| Triệu chứng | Tín hiệu cần tìm | Hướng điều tra |
|---|---|---|
| `Too many open files` hoặc `EMFILE` | FD đang mở gần soft limit của worker | `/proc/PID/limits`, `/proc/PID/fd`, nofile của service, connection/file cache |
| `worker_connections are not enough` | Worker chạm giới hạn connection slot | Kết nối client và upstream, keepalive, WebSocket, số worker, `events` |
| CPU worker cao, độ trễ tăng | %CPU cao; TLS/gzip/regex/logging nhiều | CPU quota, loại request, TLS, nén, mô hình tải |
| RAM tăng theo tải | RSS/PSS, shared memory, socket memory và buffer | `proxy_buffering`, body upload, TLS, cache, số request đồng thời |
| Nhiều `502` | Upstream từ chối/ngắt kết nối hoặc giao thức sai | Backend, `proxy_pass`, cổng, socket, error log |
| Nhiều `504` | Chờ upstream quá lâu | Độ trễ backend, queue, timeout, mạng |
| Độ trễ tăng khi nhiều client chậm | Nhiều client socket/response buffer | Client keepalive, tốc độ mạng, buffer, timeout và giới hạn đồng thời |
| Tải không đều giữa worker | PID có CPU/FD chênh lệch rõ | Phân bố accept, kết nối dài hạn, affinity, reuseport và workload |

Các triệu chứng trong bảng là **gợi ý điều tra**, không phải kết luận chắc chắn chỉ từ một dòng log.

## 10. Những hiểu lầm phổ biến

**“Nginx có 4 worker trên máy 4 CPU nghĩa là mỗi worker sở hữu một lõi.”** Không. Worker là tiến trình; hệ điều hành quyết định lịch chạy, trừ khi được cấu hình affinity. CPU quota trong container còn có thể làm số CPU nhìn thấy khác năng lực được cấp.

**“Nginx event-driven nên 100.000 kết nối không cần RAM.”** Không. Worker, socket kernel, TLS và các buffer đều cần bộ nhớ. Càng nhiều kết nối lâu dài, càng phải đo bộ nhớ và FD.

**“`worker_connections 4096` nghĩa là 4096 request/giây.”** Không. Đây là giới hạn connection đồng thời theo worker, khác hoàn toàn throughput request/giây.

**“Tăng `worker_connections` là đủ để nhận nhiều client hơn.”** Không. Giới hạn nofile, RAM, CPU, backend và các giới hạn mạng có thể chạm trước. Nginx còn giữ nhiều connection ở upstream khi làm proxy.

**“Cấu hình `keepalive 32` chỉ cho tối đa 32 kết nối tới backend.”** Không. Nó mô tả số kết nối upstream **rảnh được cache trên mỗi worker** trong nhóm upstream đó; kết nối đang bận không bị khống chế bởi con số này.

**“Một socket TCP đồng nghĩa một request HTTP.”** Không. Keepalive có thể phục vụ nhiều request tuần tự; HTTP/2 có thể có nhiều stream đồng thời trên một TCP connection.

**“Tất cả RAM liên quan đến proxy nằm trong RSS của worker.”** Không. Bộ nhớ kernel socket, page cache, shared memory và file cache trên đĩa cần xem riêng; RSS cũng có thể đếm trùng phần bộ nhớ được chia sẻ.

**“Nginx báo `502` chắc chắn là hết FD.”** Không. Lỗi backend chưa chạy, đóng kết nối sớm, sai giao thức hoặc nhiều nguyên nhân upstream khác cũng có thể gây `502`. Cần xem error log và trạng thái backend.

## 11. Bài thực hành và câu hỏi tự kiểm tra

### Bài thực hành: Quan sát thay đổi khi tăng số kết nối

**Điều kiện:** sử dụng máy thử nghiệm có Nginx và ít nhất một backend HTTP đang hoạt động. Tránh chạy kiểm thử tải mạnh trực tiếp trên môi trường production.

1. Cấu hình Nginx làm reverse proxy tới backend, dùng `worker_processes auto` và `worker_connections 1024` hoặc một mức phù hợp cho môi trường thử.
2. Ghi lại PID của các worker, giới hạn `Max open files` và số FD đang mở trước tải.
3. Phát nhiều request HTTP giữ keepalive hoặc chạy công cụ tải có giới hạn rõ số client; đồng thời quan sát `ss`, CPU, RSS và số FD của một vài worker.
4. Đổi kịch bản sang kết nối giữ lâu (chẳng hạn WebSocket nếu backend hỗ trợ); so lượng kết nối đang mở với request/giây.
5. Thử ứng dụng trả response lớn để quan sát ảnh hưởng của proxy buffering và I/O; đối chiếu bộ nhớ với số request đồng thời.
6. Thu thập error log và các chỉ số, rồi giải thích điểm nghẽn dựa trên **cấu hình + số đo**, không chỉ dựa vào số `worker_connections`.

Đây là bài quan sát; không có chỉ tiêu rằng mọi máy thử phải đạt một số request/giây cố định.

### Câu hỏi kiểm tra

**Câu 1.** Với `worker_processes 2` và `worker_connections 1024`, có thể kết luận chắc chắn Nginx phục vụ được 2048 client reverse proxy đang hoạt động đồng thời không?

**Trả lời:** Không. 2048 là tổng connection slot lý thuyết, trong khi một request đang proxy thường dùng cả client và upstream connection, chưa kể FD/giới hạn khác.

**Câu 2.** Một request tới file ảnh tĩnh có cần upstream socket không?

**Trả lời:** Không, nếu Nginx trực tiếp đọc và trả file. Nó có client socket và có thể mở file FD; không cần kết nối mạng đến backend.

**Câu 3.** Vì sao giữ 5.000 kết nối WebSocket có thể nặng hơn 5.000 request HTTP hoàn tất nhanh?

**Trả lời:** WebSocket giữ socket và trạng thái trong thời gian dài (thường cả đầu client lẫn upstream); request HTTP ngắn có thể nhanh chóng giải phóng hoặc tái sử dụng connection.

**Câu 4.** Nếu tăng `worker_rlimit_nofile` mà vẫn thấy `worker_connections are not enough`, nên xem gì?

**Trả lời:** Xem `worker_connections`, số connection thực gồm cả client/upstream, phân bố theo worker, keepalive và loại lưu lượng. Nofile limit và connection slot là hai giới hạn riêng.

**Câu 5.** Vì sao cộng RSS của toàn bộ worker có thể làm ước lượng bộ nhớ bị cao?

**Trả lời:** Vì các tiến trình có thể ánh xạ cùng vùng shared memory và thư viện dùng chung; RSS mỗi tiến trình có thể tính lại cùng những trang vật lý đó.

**Câu 6.** `upstream keepalive 32` có bảo đảm backend chỉ có 32 kết nối đến từ toàn bộ Nginx không?

**Trả lời:** Không. Đây là giới hạn cache kết nối upstream nhàn rỗi **trên từng worker** đối với upstream đó, không phải tổng kết nối đang mở hay đang hoạt động.

## 12. Kết nối kiến thức với các chủ đề Nginx tiếp theo

Hiểu worker giúp dự đoán tác động của cấu hình Nginx:

- Khi đặt `server`, `location` và `proxy_pass`, hãy nghĩ đến đường đi **client socket → worker → upstream socket**.
- Khi cấu hình `upstream` để cân bằng tải, hãy nghĩ đến số socket đồng thời và lượng kết nối nhàn rỗi trong mỗi worker.
- Khi bật TLS/HTTPS, gzip, WebSocket hoặc gRPC, hãy nghĩ đến **CPU, trạng thái giao thức, thời gian sống kết nối và buffer**.
- Khi bật cache, rate limit hay logging, hãy phân biệt **bộ nhớ riêng, shared memory zone, disk I/O và FD**.
- Khi gặp lỗi trước backend, hãy đối chiếu **error log + số liệu tiến trình + giới hạn hệ điều hành + trạng thái backend** để tìm đúng nguyên nhân.

Một worker là tiến trình xử lý sự kiện, có CPU time, bộ nhớ và bảng FD của riêng nó. Socket và file đều dùng FD; reverse proxy thường sử dụng FD ở cả hai phía. `worker_processes`, `worker_connections` và nofile limit kiểm soát các khía cạnh khác nhau của năng lực hệ thống. Chỉ khi xem chúng cùng điều kiện mạng, cấu hình buffer và năng lực backend, ta mới đánh giá đúng khả năng phục vụ của Nginx.
