# Máy chủ đang lắng nghe, hàng đợi chấp nhận và xử lý quá tải

Trong module `COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS`, người học tìm hiểu cách hệ điều hành quản lý tiến trình, luồng, tài nguyên và giao tiếp mạng. Bài này thuộc chương **Lập trình mạng**, giải thích điều xảy ra từ lúc một máy chủ mở cổng TCP để chờ kết nối đến lúc ứng dụng nhận socket và xử lý yêu cầu. Trọng tâm là tham số `listen()` và hàng đợi kết nối, vì đây là nơi nhiều người thường nhầm lẫn giữa số kết nối đang chờ, số kết nối đang hoạt động và năng lực xử lý của ứng dụng.

Một máy chủ có thể vẫn chạy nhưng không nhận kịp kết nối mới. Khi đó, client có thể chờ lâu, timeout hoặc bị từ chối dù tiến trình máy chủ chưa dừng. Hiểu vòng đời socket, các hàng đợi trong kernel và hàng đợi công việc của ứng dụng giúp xác định điểm nghẽn nằm ở bắt tay TCP, vòng `accept()`, worker hay tài nguyên hệ thống.

## 1. Vòng đời của một TCP server

Một máy chủ TCP thường thực hiện các bước sau:

1. Tạo socket bằng `socket()`.
2. Gắn socket với địa chỉ và cổng bằng `bind()`.
3. Chuyển socket sang trạng thái lắng nghe bằng `listen()`.
4. Chờ kết nối đến và lấy từng kết nối bằng `accept()` hoặc `accept4()`.
5. Trao socket kết nối cho logic xử lý, worker thread hoặc event loop.
6. Đọc/ghi dữ liệu, đóng kết nối và giải phóng tài nguyên.

Socket lắng nghe (listening socket) là điểm nhận kết nối mới. Khi `accept()` thành công, hệ điều hành trả về một socket mới đại diện cho kết nối với một client cụ thể. Socket lắng nghe vẫn tồn tại để nhận các kết nối tiếp theo; socket mới có trạng thái, địa chỉ peer và vòng đời riêng.

Ở phía TCP, kết nối thường trải qua bắt tay ba bước:

```text
Client                         Server
  | -------- SYN -------------> |
  | <------ SYN + ACK --------- |
  | -------- ACK -------------> |
  |                             |  Kết nối hoàn tất bắt tay
  |                             |  chờ ứng dụng accept()
  | <==== dữ liệu TCP ========> |
```

Việc bắt tay TCP hoàn tất và việc ứng dụng gọi `accept()` là hai sự kiện khác nhau. Kernel có thể hoàn tất bắt tay và giữ socket đã thiết lập trong hàng đợi chờ ứng dụng lấy ra. Vì vậy, một máy chủ có thể có nhiều kết nối đã bắt tay xong nhưng chưa được chương trình chấp nhận.

## 2. `listen()` và ý nghĩa của backlog

Trên giao diện socket kiểu BSD/POSIX, `listen()` có dạng:

```c
int listen(int sockfd, int backlog);
```

Tham số `backlog` yêu cầu hệ điều hành dành khả năng xếp hàng cho các kết nối đang chờ được ứng dụng `accept()`. Nó là giới hạn hoặc gợi ý về độ dài hàng đợi kết nối chờ, theo ngữ nghĩa của hệ điều hành. Giá trị này không phải số worker, số kết nối đồng thời tối đa của máy chủ hay số client mà ứng dụng có thể phục vụ trong toàn bộ vòng đời.

Ví dụ, máy chủ gọi `listen(fd, 128)`. Điều đó không có nghĩa máy chủ chỉ được phép có 128 client đang hoạt động. Các kết nối đã được `accept()` và đang được worker xử lý không còn nằm trong hàng đợi chờ accept đó. Máy chủ có thể có nhiều kết nối đang hoạt động hơn backlog, tùy giới hạn file descriptor, bộ nhớ, chính sách ứng dụng và khả năng của hệ điều hành.

Giá trị backlog cũng không nhất thiết được hệ điều hành giữ nguyên. Trên Linux, backlog được giới hạn tối đa bởi `net.core.somaxconn`; nếu ứng dụng yêu cầu giá trị lớn hơn, kernel giới hạn nó theo cấu hình này. Các hệ điều hành khác có quy tắc và giới hạn riêng. Vì vậy, không nên giả định một con số trong mã nguồn sẽ tương đương cùng độ dài hàng đợi trên mọi máy.

Backlog có tác dụng hấp thụ các đợt kết nối đến nhanh hơn tốc độ ứng dụng `accept()` trong một khoảng ngắn. Nó không làm tăng tốc độ xử lý yêu cầu và không thể bù cho tình trạng ứng dụng bị quá tải kéo dài.

## 3. Hàng đợi SYN và hàng đợi accept

Trên Linux, cần phân biệt hai loại trạng thái/hàng đợi thường được mô tả riêng:

- **SYN queue (hàng đợi yêu cầu bắt tay chưa hoàn tất):** lưu trạng thái của các yêu cầu kết nối đang trong quá trình bắt tay TCP, thường được quan sát qua trạng thái như `SYN-RECV`.
- **Accept queue (hàng đợi kết nối đã hoàn tất bắt tay):** giữ các socket đã thiết lập xong nhưng chưa được ứng dụng lấy bằng `accept()`.

Trong mô hình Linux phổ biến, tham số `backlog` của `listen()` giới hạn hàng đợi các kết nối đã hoàn tất bắt tay đang chờ `accept()`. Hàng đợi SYN có cơ chế và giới hạn riêng, liên quan đến `net.ipv4.tcp_max_syn_backlog`. `net.core.somaxconn` giới hạn backlog tối đa mà ứng dụng có thể yêu cầu cho hàng đợi accept. Đây là chi tiết triển khai Linux; không nên áp dụng nguyên xi cho mọi hệ điều hành.

Hai hàng đợi này phản ánh hai điểm nghẽn khác nhau:

| Hiện tượng | Điểm nghẽn có thể gặp | Điều cần kiểm tra |
|---|---|---|
| Nhiều SYN đến nhưng bắt tay không hoàn tất | SYN queue, xử lý SYN hoặc tải mạng | SYN retransmission, SYN-RECV, SYN cookies, firewall và giới hạn kernel |
| Bắt tay hoàn tất nhưng ứng dụng không lấy kịp kết nối | Accept queue | Tốc độ vòng accept, CPU của tiến trình, event loop và lỗi accept |
| Kết nối đã accept tăng nhanh nhưng yêu cầu chậm | Hàng đợi công việc hoặc worker | Queue ứng dụng, thời gian xử lý, DB, thread pool và I/O phụ thuộc |

### 3.1. SYN cookies

Khi máy chủ chịu lượng lớn SYN mà không thể lưu trạng thái cho tất cả yêu cầu, SYN cookies có thể giúp giảm nhu cầu cấp phát trạng thái cho mỗi SYN trước khi bắt tay hoàn tất. Thay vì lưu đầy đủ trạng thái cho yêu cầu ban đầu, máy chủ mã hóa thông tin cần thiết vào giá trị sequence number trong SYN-ACK. Khi client trả ACK hợp lệ, máy chủ có thể kiểm tra cookie và tiếp tục thiết lập kết nối.

SYN cookies là biện pháp giảm tác động của SYN flood lên tài nguyên dành cho trạng thái bắt tay. Chúng không thay thế việc giới hạn kết nối ở tầng ứng dụng, không tăng năng lực xử lý request và không bảo vệ mọi tài nguyên khác như CPU, băng thông hay bộ nhớ sau khi kết nối được thiết lập. Một số tùy chọn TCP có thể bị hạn chế trong chế độ cookie tùy cách triển khai.

## 4. `accept()` thực hiện điều gì?

`accept()` lấy một kết nối đang chờ từ socket lắng nghe và tạo socket mới cho kết nối đó. Nếu hàng đợi chưa có kết nối và listening socket ở chế độ blocking, lời gọi thường chờ. Nếu socket ở chế độ nonblocking, lời gọi có thể trả về lỗi `EAGAIN` hoặc `EWOULDBLOCK` khi hiện không có kết nối chờ.

Ví dụ tối giản trên Unix:

```c
for (;;) {
    int client_fd = accept(listen_fd, NULL, NULL);
    if (client_fd >= 0) {
        handle_or_enqueue(client_fd);
        continue;
    }

    if (errno == EINTR) {
        continue;  // lời gọi bị gián đoạn; thử lại
    }

    // Ghi nhận và xử lý lỗi theo loại lỗi và trạng thái máy chủ.
    break;
}
```

Trong ứng dụng thực tế, cần xử lý lỗi chi tiết, cấu hình socket mới, quản lý quyền truy cập, timeout và vòng đời kết nối. Trên Linux, `accept4()` có thể đặt `SOCK_NONBLOCK` và `SOCK_CLOEXEC` ngay khi tạo socket kết nối. Trên hệ thống không có `accept4()`, ứng dụng có thể gọi `accept()` rồi thiết lập cờ bằng `fcntl()`; cần tránh khoảng thời gian mà descriptor chưa có cờ close-on-exec nếu tiến trình có thể `fork()`/`exec()` đồng thời.

Các lỗi thường gặp:

- `EINTR`: lời gọi bị gián đoạn bởi tín hiệu; thường có thể thử lại.
- `EAGAIN` hoặc `EWOULDBLOCK`: socket nonblocking hiện không có kết nối chờ.
- `ECONNABORTED`: một kết nối đang chờ bị hủy trước khi được ứng dụng nhận; thường có thể tiếp tục vòng lặp.
- `EMFILE`: tiến trình đã dùng hết giới hạn file descriptor của chính nó.
- `ENFILE`: toàn hệ thống đã hết tài nguyên file descriptor.
- `ENOBUFS` hoặc `ENOMEM`: kernel thiếu tài nguyên bộ nhớ hoặc buffer để hoàn tất thao tác.

Không nên xử lý mọi lỗi bằng một vòng lặp retry không giới hạn. Nếu `EMFILE` hoặc `ENFILE` kéo dài, retry liên tục có thể khiến CPU bận mà không giải quyết được nguyên nhân. Cần ghi log có giới hạn, giảm tốc độ nhận, giải phóng descriptor hoặc khôi phục sau khi tài nguyên được giải phóng.

## 5. Accept loop và cách phân phối kết nối

Sau khi accept, máy chủ phải quyết định ai sẽ xử lý socket mới. Một số mô hình phổ biến:

### 5.1. Một acceptor và nhóm worker

Một luồng chuyên nhận kết nối gọi `accept()` liên tục, sau đó đưa socket vào hàng đợi công việc để nhóm worker xử lý. Cách này tách trách nhiệm nhận kết nối khỏi xử lý request và giúp kiểm soát số worker.

Hàng đợi giữa acceptor và worker phải có giới hạn. Nếu acceptor tiếp tục nhận kết nối rồi thêm vô hạn vào queue trong khi worker xử lý chậm, ứng dụng vẫn tích lũy quá tải dù accept queue trong kernel không đầy. Khi queue đạt giới hạn, máy chủ cần chính sách rõ ràng: từ chối kết nối mới, đóng kết nối ít ưu tiên, áp dụng backpressure hoặc tạm dừng nhận tùy giao thức.

### 5.2. Mỗi kết nối một luồng

Máy chủ có thể tạo một luồng cho mỗi kết nối. Mô hình này dễ hiểu và phù hợp với số lượng kết nối nhỏ hoặc vừa, nhưng mỗi luồng tiêu thụ stack, trạng thái lập lịch và tài nguyên quản lý. Khi số kết nối tăng rất lớn, chi phí bộ nhớ, context switch và lập lịch có thể tăng mạnh.

Nếu dùng mô hình này, cần giới hạn số luồng và xác định hành vi khi đạt giới hạn. Việc tạo luồng không giới hạn có thể biến một đợt kết nối tăng đột ngột thành cạn bộ nhớ hoặc quá tải CPU.

### 5.3. Event loop và I/O nonblocking

Máy chủ event-driven thường dùng socket nonblocking cùng cơ chế multiplexing như `epoll` trên Linux, `kqueue` trên BSD/macOS hoặc IOCP trên Windows. Một số ít luồng có thể theo dõi nhiều socket và xử lý sự kiện khi chúng sẵn sàng.

Mô hình này giảm nhu cầu duy trì một luồng bị chặn cho mỗi kết nối, nhưng yêu cầu quản lý trạng thái giao thức rõ ràng. Một callback xử lý quá lâu có thể chặn event loop và làm các kết nối khác bị trì hoãn. Vì vậy, công việc CPU-bound hoặc thao tác chờ dài thường cần được chuyển sang worker pool phù hợp.

### 5.4. Nhiều acceptor cùng chờ

Một số máy chủ dùng nhiều luồng hoặc tiến trình cùng chờ trên một listening socket, hoặc tạo nhiều listening socket dùng chung cổng. Điều này có thể tăng khả năng tận dụng nhiều lõi, nhưng hành vi đánh thức luồng, phân phối kết nối và công bằng phụ thuộc hệ điều hành cùng cơ chế như `SO_REUSEPORT` hoặc `EPOLLEXCLUSIVE` trên Linux.

Nếu nhiều luồng cùng thức dậy để cạnh tranh một kết nối nhưng chỉ một luồng nhận được, các luồng còn lại có thể thức dậy không cần thiết. Hiện tượng này thường được gọi là **thundering herd**. Các cơ chế kernel và kiến trúc acceptor phù hợp có thể giảm hiện tượng này; không nên mặc định rằng tăng số acceptor luôn tăng thông lượng.

## 6. Backlog không phải cơ chế giải quyết quá tải lâu dài

Hãy xét tốc độ kết nối mới đến là `λ` (kết nối/giây) và tốc độ ứng dụng có thể accept là `μ` (kết nối/giây). Nếu trong một khoảng thời gian ngắn `λ` lớn hơn `μ`, hàng đợi có thể tăng và backlog giúp hấp thụ một phần đợt tăng đó.

Nếu `λ` duy trì lớn hơn `μ` trong thời gian dài, hàng đợi hữu hạn cuối cùng sẽ đầy. Khi đó, các kết nối mới có thể bị trì hoãn, bị từ chối hoặc phải thử lại tùy hệ điều hành và trạng thái TCP. Tăng backlog chỉ kéo dài thời gian trước khi hàng đợi đầy; nó không làm tăng năng lực xử lý của ứng dụng.

Đối với tầng xử lý request, nếu có `c` worker và mỗi worker phục vụ trung bình `μ_w` request/giây, năng lực lý thuyết gần đúng là `c × μ_w`. Khi tốc độ request đến tiến gần năng lực này, thời gian chờ trong hàng đợi có thể tăng nhanh. Nếu tốc độ đến vượt năng lực trong thời gian dài, queue sẽ tăng liên tục nếu không có giới hạn hoặc chính sách từ chối.

Ví dụ, một máy chủ có 4 worker, mỗi worker xử lý trung bình 50 request/giây, có năng lực xử lý xấp xỉ 200 request/giây trong điều kiện đo. Nếu tải đến duy trì 260 request/giây, queue ứng dụng tăng khoảng 60 request mỗi giây nếu không có backpressure hoặc từ chối tải. Tăng backlog TCP không giải quyết được queue request đang phình ra ở tầng ứng dụng.

## 7. Thiết kế xử lý quá tải

Máy chủ cần xác định điểm nào phải nhận kết nối, điểm nào có thể từ chối và cách bảo vệ tài nguyên quan trọng.

### 7.1. Giới hạn hàng đợi ứng dụng

Đặt giới hạn cho số socket đã accept nhưng chưa được xử lý và số request đang chờ. Khi đạt ngưỡng, máy chủ có thể tạm ngừng lấy thêm kết nối hoặc chủ động đóng kết nối mới. Hàng đợi hữu hạn giúp bộ nhớ và độ trễ không tăng vô hạn.

Giới hạn nên dựa trên kích thước dữ liệu, bộ nhớ mỗi kết nối, thời gian xử lý và mục tiêu latency. Một queue 1000 phần tử có thể nhẹ với tác vụ nhỏ nhưng rất tốn bộ nhớ nếu mỗi phần tử giữ buffer lớn hoặc nhiều trạng thái.

### 7.2. Admission control và load shedding

**Admission control** quyết định có nhận thêm công việc hay không dựa trên tài nguyên và mức tải. **Load shedding** loại bỏ một phần tải khi hệ thống quá tải để bảo vệ các request quan trọng hơn.

Ví dụ, API có thể trả `503 Service Unavailable` kèm `Retry-After` khi chưa thể xử lý yêu cầu. Một số hệ thống từ chối sớm trước khi đọc toàn bộ body, giới hạn số kết nối theo client hoặc ưu tiên request quan trọng. Nếu dùng retry, client cần backoff có jitter để tránh nhiều client đồng loạt gửi lại và tạo thêm một đợt tải mới.

### 7.3. Timeout và deadline

Timeout cần áp dụng ở nhiều giai đoạn: thời gian chờ handshake, thời gian chờ dữ liệu đầu tiên, thời gian đọc request, thời gian xử lý và thời gian ghi phản hồi. Một client kết nối rồi gửi dữ liệu rất chậm có thể chiếm socket và bộ nhớ lâu dù không tạo nhiều request hữu ích.

Deadline tổng thể giúp giới hạn thời gian một yêu cầu được phép tiêu thụ tài nguyên. Khi deadline hết hạn, máy chủ có thể hủy công việc, đóng socket hoặc trả lỗi phù hợp. Timeout quá ngắn gây lỗi giả cho client chậm; timeout quá dài giữ tài nguyên trong lúc hệ thống quá tải.

### 7.4. Giới hạn tài nguyên theo kết nối và client

Mỗi kết nối có thể tiêu thụ file descriptor, bộ nhớ socket, buffer, trạng thái TLS, timer và worker. Máy chủ nên có giới hạn tổng số kết nối, giới hạn theo địa chỉ hoặc danh tính client, giới hạn request đồng thời và giới hạn tốc độ tạo kết nối. Cần cân nhắc client nằm sau NAT: nhiều người dùng hợp lệ có thể chia sẻ một địa chỉ IP công cộng.

### 7.5. Bảo vệ vòng accept khi cạn file descriptor

Nếu tiến trình hết descriptor, `accept()` có thể trả `EMFILE`. Một kỹ thuật trên Unix là duy trì một descriptor dự phòng mở sẵn, thường trỏ tới `/dev/null`. Khi gặp `EMFILE`, tiến trình đóng descriptor dự phòng, accept rồi đóng ngay một kết nối đang chờ để giải phóng một slot, sau đó mở lại descriptor dự phòng. Đây là kỹ thuật giảm kẹt accept loop, không thay thế việc giới hạn kết nối và điều tra nguyên nhân cạn descriptor.

## 8. Quan sát hàng đợi và sức khỏe máy chủ

Chỉ nhìn CPU hoặc số kết nối tổng cộng chưa đủ để xác định điểm nghẽn. Nên quan sát riêng từng giai đoạn:

| Chỉ số | Ý nghĩa |
|---|---|
| SYN-RECV và SYN retransmission | Có vấn đề ở giai đoạn bắt tay, mất gói hoặc tải SYN bất thường không? |
| Accept queue hiện tại và giới hạn | Ứng dụng có lấy kết nối khỏi kernel đủ nhanh không? |
| Tốc độ accept | Số kết nối được ứng dụng nhận mỗi giây có theo kịp tải đến không? |
| Số socket active | Có quá nhiều kết nối đang giữ tài nguyên không? |
| Độ sâu queue ứng dụng | Worker có xử lý kịp socket/request được accept không? |
| Worker utilization | Worker có bận, bị block hoặc chờ tài nguyên phụ thuộc không? |
| Accept errors | Có `EMFILE`, `ENFILE`, `ECONNABORTED`, `ENOBUFS` hoặc `ENOMEM` không? |
| Request latency và timeout | Độ trễ tăng ở giai đoạn chờ accept, chờ worker hay xử lý backend? |
| Tỷ lệ từ chối và retry | Chính sách quá tải có hoạt động và client có retry quá dồn dập không? |

Trên Linux, có thể dùng `ss -lnt` để xem socket TCP đang lắng nghe. Với listening socket, `Recv-Q` thường biểu diễn số kết nối đã hoàn tất đang chờ accept và `Send-Q` biểu diễn giới hạn backlog được áp dụng. Cách hiển thị là đặc thù công cụ/hệ điều hành và cần đối chiếu phiên bản. `ss -ant` giúp quan sát trạng thái kết nối; `ss -s` cung cấp thống kê tổng quan.

Các giá trị cấu hình Linux liên quan gồm `net.core.somaxconn`, `net.ipv4.tcp_max_syn_backlog` và `net.ipv4.tcp_syncookies`. Chỉ tăng các giá trị này khi số liệu cho thấy đúng hàng đợi đang là điểm nghẽn và máy chủ có đủ tài nguyên để xử lý thêm kết nối. Tăng backlog mà accept loop hoặc worker vẫn chậm chỉ làm tăng số kết nối chờ và có thể tăng latency.

## 9. Tắt máy chủ có kiểm soát

Khi triển khai phiên bản mới hoặc dừng dịch vụ, máy chủ nên shutdown có kiểm soát:

1. Ngừng nhận kết nối mới hoặc ngừng đăng ký listener vào bộ cân bằng tải.
2. Đóng hoặc vô hiệu hóa listening socket để không nhận thêm kết nối.
3. Cho các kết nối đang hoạt động hoàn tất trong khoảng thời gian drain đã định.
4. Hủy hoặc từ chối công việc còn lại khi deadline shutdown hết hạn.
5. Đóng các socket, giải phóng worker và tài nguyên còn lại.

Nếu đóng tiến trình đột ngột, client có thể gặp reset hoặc timeout và các thao tác đang thực hiện có thể không biết kết quả đã được commit hay chưa. Giao thức ứng dụng nên hỗ trợ request ID hoặc thao tác idempotent khi client cần thử lại sau khi kết nối bị ngắt.

## 10. Những điểm cần ghi nhớ

- Listening socket nhận kết nối mới; mỗi lần `accept()` thành công trả về một socket riêng cho client.
- `listen(backlog)` liên quan đến kết nối chờ accept; nó không phải giới hạn tổng số client đang hoạt động hay số worker.
- Trên Linux, cần phân biệt SYN queue với accept queue; `somaxconn` giới hạn backlog accept, còn SYN backlog có cơ chế cấu hình riêng.
- SYN cookies giảm nhu cầu lưu trạng thái cho yêu cầu bắt tay ban đầu nhưng không giải quyết quá tải ở tầng ứng dụng.
- Accept loop cần xử lý nonblocking, `EINTR`, `EAGAIN`, `ECONNABORTED` và tình trạng cạn file descriptor/tài nguyên.
- Hàng đợi ứng dụng sau accept cũng phải có giới hạn. Backlog lớn chỉ hấp thụ burst ngắn, không khắc phục tải vượt năng lực kéo dài.
- Admission control, load shedding, timeout, deadline và giới hạn kết nối giúp bảo vệ tài nguyên khi quá tải.
- Quan sát SYN queue, accept queue, tốc độ accept, queue worker, latency và lỗi hệ thống giúp tìm đúng giai đoạn gây nghẽn.

Khi máy chủ không nhận kịp kết nối, hãy lần theo chuỗi từ SYN, bắt tay TCP, accept queue, vòng `accept()`, hàng đợi ứng dụng đến worker và backend. Đo riêng từng giai đoạn sẽ cho biết nên điều chỉnh kernel backlog, tối ưu accept loop hay giảm tải xử lý ở tầng ứng dụng.
