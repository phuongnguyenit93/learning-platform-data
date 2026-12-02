# I/O đồng bộ, bất đồng bộ, chặn và không chặn

Một chương trình có thể phải chờ dữ liệu từ bàn phím, tệp, socket mạng hoặc thiết bị lưu trữ. Trong thời gian chờ, CPU có thể chạy luồng khác hoặc xử lý công việc độc lập. Cách chương trình yêu cầu I/O và cách lời gọi I/O phản hồi ảnh hưởng trực tiếp đến độ trễ, thông lượng, khả năng mở rộng và độ phức tạp của mã.

Bốn khái niệm thường được nhắc cùng nhau là **I/O đồng bộ**, **I/O bất đồng bộ**, **I/O chặn** và **I/O không chặn**. Chúng liên quan nhưng mô tả hai khía cạnh khác nhau:

- **Đồng bộ hay bất đồng bộ** mô tả cách chương trình nhận kết quả hoàn tất của thao tác I/O.
- **Chặn hay không chặn** mô tả lời gọi hiện tại có phải đợi điều kiện I/O trước khi trả quyền điều khiển hay không.

Vì vậy, không nên mặc định đồng bộ luôn chặn và bất đồng bộ luôn không chặn. Một socket có thể được cấu hình không chặn nhưng chương trình vẫn dùng mô hình đồng bộ bằng cách thử đọc và xử lý kết quả ngay. Ngược lại, một thư viện bất đồng bộ có thể dùng thread pool để chạy lời gọi I/O chặn ở luồng nền rồi thông báo kết quả cho luồng sự kiện.

Bài học này phân biệt hai trục khái niệm, mô tả hành vi của các API, so sánh readiness notification với completion notification và hướng dẫn chọn mô hình I/O phù hợp.

## 1. I/O là gì và vì sao có thời gian chờ?

I/O (Input/Output) là hoạt động trao đổi dữ liệu giữa chương trình với môi trường bên ngoài hoặc với một thành phần hệ thống khác. Ví dụ:

- Đọc dữ liệu từ tệp trên SSD hoặc HDD.
- Ghi dữ liệu vào thiết bị lưu trữ.
- Nhận gói tin từ socket mạng.
- Gửi dữ liệu đến máy chủ khác.
- Đọc đầu vào từ terminal, bàn phím hoặc thiết bị cảm biến.
- Trao đổi dữ liệu với thiết bị âm thanh, camera hoặc bộ điều khiển.

Thời gian hoàn tất I/O có thể lớn hơn nhiều so với một phép tính CPU đơn giản. Một thao tác đọc có thể phải chờ thiết bị, mạng, bộ đệm, hàng đợi hoặc dữ liệu đến từ một tiến trình khác.

Nếu một luồng gọi thao tác đọc và phải đợi dữ liệu, luồng đó chưa thể tiếp tục phần mã sau lời gọi. Hệ điều hành có thể đưa luồng vào trạng thái ngủ để scheduler chạy luồng khác. Khi dữ liệu sẵn sàng, kernel đánh thức luồng và lời gọi tiếp tục.

Một chương trình có thể chọn để lời gọi chờ ngay tại chỗ, thử thao tác rồi trả về ngay nếu hiện chưa thể tiến hành, đăng ký yêu cầu và nhận thông báo sau khi thao tác hoàn tất, hoặc theo dõi nhiều nguồn I/O và xử lý nguồn nào sẵn sàng trước.

## 2. Hai trục khái niệm cần phân biệt

### 2.1. Đồng bộ và bất đồng bộ: khi nào nhận kết quả?

Trong mô hình **I/O đồng bộ (synchronous I/O)**, luồng gọi trực tiếp thực hiện thao tác và nhận kết quả của thao tác đó qua lời gọi. Theo ngữ nghĩa phổ biến của API đồng bộ, lời gọi trả về khi thao tác đã hoàn tất ở mức mà API quy định, hoặc khi có lỗi.

Trong mô hình **I/O bất đồng bộ (asynchronous I/O)**, chương trình khởi tạo thao tác rồi tiếp tục làm công việc khác. Kết quả hoàn tất được cung cấp sau đó qua callback, future/promise, completion queue, event hoặc một cơ chế thông báo tương đương.

Ví dụ: gọi read đồng bộ thì số byte đã đọc được trả về qua lời gọi; với yêu cầu đọc bất đồng bộ, lời gọi submit trả về trước, còn kết quả được báo sau khi thao tác hoàn tất.

Điểm phân biệt là **thời điểm kết quả của thao tác có sẵn cho chương trình**, không phải chương trình có dùng nhiều luồng hay không.

### 2.2. Chặn và không chặn: lời gọi có đợi không?

Trong mô hình **I/O chặn (blocking I/O)**, lời gọi có thể giữ luồng hiện tại chờ cho đến khi điều kiện cần thiết được đáp ứng, thao tác hoàn tất một phần hoặc gặp lỗi, tùy API.

Trong mô hình **I/O không chặn (nonblocking I/O)**, lời gọi trả quyền điều khiển ngay khi hiện chưa thể tiến hành mà không phải chờ điều kiện I/O. Nó có thể trả về một số byte đã xử lý được, kết quả cho biết hiện chưa có dữ liệu, hoặc lỗi tạm thời như EAGAIN hay EWOULDBLOCK trên POSIX.

Không chặn không có nghĩa thao tác luôn hoàn tất ngay. Nó có nghĩa lời gọi không giữ luồng để đợi dữ liệu hoặc khả năng ghi tiếp.

## 3. Bảng phân biệt hai trục

| Khái niệm | Câu hỏi cần trả lời | Hành vi điển hình |
|---|---|---|
| Đồng bộ | Kết quả thao tác được trả qua lời gọi hiện tại khi nào? | Lời gọi cung cấp số byte, kết quả hoặc lỗi của thao tác |
| Bất đồng bộ | Kết quả thao tác được cung cấp bằng cách nào sau khi khởi tạo? | Nhận completion về sau qua callback, future hoặc completion queue |
| Chặn | Luồng gọi có phải chờ trong lời gọi không? | Luồng có thể ngủ cho đến khi điều kiện I/O được đáp ứng |
| Không chặn | Lời gọi có trả về ngay khi hiện chưa thể tiến hành không? | Trả kết quả tạm thời, một phần hoặc EAGAIN/EWOULDBLOCK |

Hai trục này có thể kết hợp theo cách triển khai:

| Cách dùng | Ví dụ | Diễn giải |
|---|---|---|
| Đồng bộ + chặn | read trên file descriptor chặn | Luồng gọi đợi và nhận kết quả trực tiếp từ read |
| Đồng bộ + không chặn | recv trên socket đặt O_NONBLOCK | Thử nhận ngay; nếu chưa có dữ liệu, trả EAGAIN/EWOULDBLOCK |
| Bất đồng bộ + trả về sớm khi submit | Gửi yêu cầu đọc vào completion API | Lời gọi khởi tạo trả về; kết quả được báo khi hoàn tất |
| API bất đồng bộ dùng luồng nền | Thư viện đưa lời gọi đọc chặn vào worker thread | Luồng ứng dụng không chờ, nhưng worker vẫn thực hiện I/O chặn |

Bảng này mô tả cách nhìn ở mức ứng dụng. Một API cụ thể có thể có ngữ nghĩa riêng; cần đọc tài liệu của hệ điều hành hoặc thư viện để biết chính xác thời điểm trả về và thời điểm buffer được sử dụng.

## 4. I/O đồng bộ có chặn

Đây là mô hình đơn giản và dễ hình dung nhất. Chương trình gọi một hàm đọc hoặc ghi. Nếu dữ liệu chưa sẵn sàng, luồng gọi chờ.

Ví dụ POSIX:

~~~c
char buffer[4096];
ssize_t n = read(fd, buffer, sizeof(buffer));

if (n > 0) {
    /* Xử lý n byte đã đọc */
} else if (n == 0) {
    /* EOF: không còn dữ liệu để đọc */
} else {
    /* Kiểm tra errno để biết lỗi */
}
~~~

Với file descriptor chặn, read có thể đợi dữ liệu tùy loại đối tượng. Khi trả về, giá trị dương cho biết số byte đã đọc; 0 thường biểu thị EOF với tệp hoặc luồng; -1 biểu thị lỗi và errno cung cấp chi tiết.

Lời gọi read không bảo đảm luôn đọc đủ số byte yêu cầu. Ví dụ, chương trình yêu cầu 4.096 byte nhưng chỉ nhận 1.024 byte vì dữ liệu hiện có ít hơn, luồng kết thúc hoặc điều kiện của đối tượng cho phép trả về sớm.

Ưu điểm của mô hình này là luồng điều khiển dễ đọc, kết quả nằm ngay sau lời gọi và dễ debug với chương trình nhỏ. Hạn chế là một luồng có thể bị giữ trong lúc chờ; nếu dùng một luồng cho mỗi kết nối, số lượng luồng lớn làm tăng chi phí stack, lập lịch và chuyển ngữ cảnh.

Blocking I/O không nhất thiết lãng phí CPU trong lúc chờ: kernel thường đưa luồng vào trạng thái ngủ để scheduler chạy luồng khác. Chi phí chủ yếu nằm ở việc luồng đó không thể tiếp tục công việc riêng cho đến khi được đánh thức.

## 5. I/O đồng bộ không chặn

Với I/O không chặn, chương trình thử thực hiện thao tác. Nếu dữ liệu chưa sẵn sàng, lời gọi trả về ngay thay vì giữ luồng chờ.

Trên POSIX, một file descriptor có thể được đặt cờ O_NONBLOCK. Ví dụ với socket:

~~~c
int flags = fcntl(sock, F_GETFL, 0);
if (flags == -1) {
    /* Xử lý lỗi */
}

if (fcntl(sock, F_SETFL, flags | O_NONBLOCK) == -1) {
    /* Xử lý lỗi */
}

char buffer[4096];
ssize_t n = recv(sock, buffer, sizeof(buffer), 0);

if (n > 0) {
    /* Có n byte để xử lý */
} else if (n == 0) {
    /* Peer đóng kết nối theo ngữ nghĩa stream */
} else if (errno == EAGAIN || errno == EWOULDBLOCK) {
    /* Hiện chưa có dữ liệu; quay lại sau */
} else if (errno == EINTR) {
    /* Bị ngắt bởi signal; cân nhắc thử lại */
} else {
    /* Lỗi khác */
}
~~~

Lời gọi recv vẫn là lời gọi đồng bộ: nó trả kết quả của lần thử ngay trong lời gọi. Nhưng vì socket không chặn, nó không đợi dữ liệu đến nếu hiện chưa có dữ liệu.

### Vì sao không nên busy-wait?

Một vòng lặp liên tục gọi lại recv khi nhận EAGAIN hoặc EWOULDBLOCK mà không làm công việc hữu ích có thể tiêu tốn CPU trong khi vẫn chưa có dữ liệu. Đây là **busy-wait**.

Thay vì thử liên tục, chương trình thường kết hợp nonblocking socket với một cơ chế chờ sự kiện như select, poll hoặc epoll. Khi kernel báo socket có thể đọc hoặc ghi, ứng dụng thử thao tác lại.

Với socket không chặn, send hoặc write có thể chỉ gửi được một phần dữ liệu. Ứng dụng phải lưu phần còn lại và tiếp tục khi socket có thể ghi. Không được giả định một lần send luôn gửi toàn bộ buffer.

## 6. Readiness notification: select, poll và epoll

Một ứng dụng có thể quản lý nhiều socket bằng cách yêu cầu kernel theo dõi trạng thái sẵn sàng của chúng.

**Readiness notification** cho biết một thao tác I/O có khả năng tiến hành mà không phải chờ theo điều kiện hiện tại. Ví dụ:

- Socket có dữ liệu để đọc.
- Socket có thể nhận thêm dữ liệu gửi vào bộ đệm.
- Có kết nối mới đang chờ accept.
- Một phía đã đóng kết nối hoặc có lỗi cần xử lý.

Các API phổ biến trên POSIX/Linux:

- select: theo dõi các tập file descriptor có trạng thái sẵn sàng.
- poll: theo dõi danh sách file descriptor và sự kiện mong muốn.
- epoll: cơ chế theo dõi sự kiện trên Linux, phù hợp với số lượng lớn file descriptor.

Readiness notification **không phải completion notification**. Kernel báo rằng thao tác có thể được thử; chính ứng dụng vẫn gọi recv, send, read hoặc write để chuyển dữ liệu.

### 6.1. Luồng hoạt động với readiness

1. Đặt socket ở chế độ nonblocking.
2. Đăng ký socket với select, poll hoặc epoll.
3. Chờ một hoặc nhiều socket báo sự kiện.
4. Khi socket báo readable, gọi recv/read cho đến khi hết dữ liệu hiện có hoặc nhận EAGAIN.
5. Khi socket báo writable, tiếp tục gửi phần dữ liệu còn trong hàng đợi.
6. Xử lý EOF, lỗi và sự kiện đóng kết nối.

    Ứng dụng                 Kernel                    Socket
       |                        |                         |
       |-- đăng ký sự kiện ---->|                         |
       |-- chờ readiness ------>|                         |
       |                        |<---- dữ liệu đến -------|
       |<--- readable event ----|                         |
       |-- recv/read ---------->|---- lấy dữ liệu ------->|
       |<--- số byte/kết quả ---|                         |

Ứng dụng không nhận sẵn kết quả đọc trong sự kiện readiness. Nó nhận thông báo rồi thực hiện lời gọi I/O để lấy dữ liệu.

### 6.2. Level-triggered và edge-triggered

Một số cơ chế như epoll hỗ trợ hai cách báo sự kiện:

- **Level-triggered (LT):** sự kiện tiếp tục được báo khi điều kiện sẵn sàng vẫn còn đúng. Ví dụ, socket còn dữ liệu chưa đọc thì vẫn được báo readable.
- **Edge-triggered (ET):** thông báo khi trạng thái chuyển từ chưa sẵn sàng sang sẵn sàng. Ứng dụng thường phải đọc hoặc ghi lặp cho đến khi nhận EAGAIN/EWOULDBLOCK để không bỏ sót dữ liệu còn trong buffer.

ET có thể giảm số lần thông báo, nhưng đòi hỏi quản lý trạng thái và vòng đọc/ghi cẩn thận hơn. Nếu chỉ đọc một phần rồi chờ cạnh mới, phần dữ liệu còn lại có thể không tạo ra cạnh mới.

### 6.3. Readiness không đảm bảo lần gọi kế tiếp chắc chắn thành công

Giữa lúc kernel báo readable và lúc ứng dụng gọi recv, trạng thái socket có thể thay đổi. Một luồng khác có thể đọc hết dữ liệu, kết nối có thể đóng hoặc một lỗi có thể xuất hiện. Vì vậy, ứng dụng vẫn phải xử lý EAGAIN, EOF và lỗi sau khi nhận sự kiện.

Đây là lý do các socket dùng readiness thường được đặt ở chế độ nonblocking.

## 7. I/O bất đồng bộ: nhận kết quả khi thao tác hoàn tất

Trong I/O bất đồng bộ theo mô hình completion, chương trình gửi yêu cầu cho hệ thống rồi nhận một mã định danh hoặc đối tượng đại diện cho thao tác đang chạy. Khi thao tác hoàn tất, hệ thống cung cấp kết quả qua completion queue, callback, future hoặc cơ chế tương đương.

Luồng khái quát:

1. Chuẩn bị buffer và mô tả yêu cầu.
2. Submit yêu cầu I/O.
3. Lời gọi submit trả về trước khi dữ liệu hoàn tất.
4. Chương trình tiếp tục công việc khác.
5. Kernel hoặc thiết bị hoàn tất thao tác.
6. Hệ thống phát completion chứa trạng thái và số byte.
7. Chương trình xử lý kết quả và thu hồi buffer.

    Ứng dụng                Kernel/thiết bị
       |                           |
       |-- submit read ----------->|
       |<-- request accepted ------|
       |                           |
       | làm công việc khác        |
       |                           |
       |<-- completion: n bytes ---|
       |                           |
       | xử lý dữ liệu              |

Completion cho biết thao tác đã hoàn tất theo hợp đồng API. Ứng dụng không cần tự gọi read để lấy phần dữ liệu đó sau khi nhận completion.

### 7.1. Ví dụ các API completion

Một số hệ thống cung cấp API bất đồng bộ ở mức hệ điều hành:

- Windows Overlapped I/O kết hợp completion routine hoặc I/O Completion Ports (IOCP).
- Linux io_uring cho phép submit yêu cầu vào submission queue và nhận kết quả trong completion queue.
- POSIX AIO cung cấp giao diện bất đồng bộ cho một số loại I/O; mức hỗ trợ và hiệu quả phụ thuộc hệ thống và loại tệp.

Không phải API mang tên async nào cũng bảo đảm mọi thao tác được thực hiện trực tiếp bởi phần cứng hoặc kernel theo cùng một cách. Một thư viện có thể triển khai bất đồng bộ bằng worker thread. Cần xem tài liệu API để hiểu nơi thao tác thực sự chạy và cách quản lý buffer.

### 7.2. Vòng đời buffer

Với completion-based I/O, buffer thường phải còn hợp lệ trong suốt thời gian thao tác đang diễn ra. Chương trình không được:

- Giải phóng buffer trước khi nhận completion.
- Ghi đè dữ liệu mà thiết bị hoặc kernel vẫn đang đọc.
- Đọc dữ liệu đích trước khi thao tác ghi vào buffer hoàn tất.
- Tái sử dụng đối tượng yêu cầu khi completion cũ chưa được xử lý.

Đây là khác biệt quan trọng so với lời gọi đồng bộ đơn giản, nơi buffer thường có thể được tái sử dụng sau khi lời gọi trả về theo hợp đồng API.

## 8. Readiness notification và completion notification khác nhau

Đây là điểm dễ nhầm nhất khi học I/O hiện đại.

| Tiêu chí | Readiness notification | Completion notification |
|---|---|---|
| Thông báo điều gì? | Tài nguyên có thể thực hiện thao tác I/O mà không phải chờ theo trạng thái hiện tại | Thao tác I/O đã hoàn tất |
| Ứng dụng phải gọi read/write sau thông báo? | Có | Không cần gọi lại để lấy kết quả của yêu cầu đã hoàn tất |
| Ví dụ | select, poll, epoll | io_uring completion queue, Windows IOCP |
| Kiểu quản lý phổ biến | Nonblocking socket và event loop | Submit request và xử lý completion |
| Rủi ro chính | Trạng thái thay đổi trước khi thao tác; đọc/ghi một phần | Buffer hết hạn, completion đến muộn, hủy và vòng đời request |

Readiness là thông báo về **khả năng tiến hành**. Completion là thông báo về **kết quả của thao tác đã được khởi tạo**.

Một event loop dùng epoll vẫn thường gọi recv/send trên socket nonblocking. Một chương trình dùng io_uring có thể submit một thao tác đọc và xử lý completion sau đó. Hai mô hình đều cho phép quản lý nhiều I/O, nhưng hợp đồng và cách xử lý dữ liệu khác nhau.

## 9. Event loop và lập trình bất đồng bộ

**Event loop** là vòng lặp nhận sự kiện và phân phối công việc đến handler hoặc coroutine tương ứng. Nó thường dùng một luồng hoặc một nhóm nhỏ luồng để quản lý nhiều kết nối I/O.

Một event loop điển hình:

1. Đăng ký các socket hoặc thao tác cần theo dõi.
2. Chờ sự kiện từ kernel.
3. Chọn handler/coroutine tương ứng.
4. Chạy handler cho đến khi hoàn tất hoặc cần chờ thêm I/O.
5. Quay lại chờ sự kiện tiếp theo.

Với mô hình readiness, event loop thường theo dõi socket nonblocking. Với mô hình completion, event loop xử lý completion queue.

### 9.1. async/await có nghĩa gì?

Trong nhiều ngôn ngữ, async/await cung cấp cú pháp để viết luồng điều khiển bất đồng bộ dễ đọc hơn:

- async đánh dấu hàm hoặc tác vụ có thể tạm nhường quyền điều khiển.
- await chờ một kết quả bất đồng bộ; trong lúc chờ, coroutine có thể bị tạm dừng để event loop chạy công việc khác.

await không nhất thiết chặn thread của event loop. Tuy nhiên, nếu gọi một hàm đồng bộ chặn bên trong event loop, toàn bộ luồng event loop có thể bị giữ lại và những coroutine khác không được chạy.

Ví dụ Python:

~~~python
import asyncio

async def fetch_one(name):
    print("bắt đầu", name)
    await asyncio.sleep(1)
    print("hoàn tất", name)
    return name

async def main():
    results = await asyncio.gather(
        fetch_one("A"),
        fetch_one("B"),
        fetch_one("C"),
    )
    print(results)

asyncio.run(main())
~~~

asyncio.sleep ở đây là thao tác chờ bất đồng bộ minh họa: coroutine tạm nhường event loop thay vì giữ luồng ngủ theo cách của time.sleep. Ví dụ không thực hiện I/O mạng thật, nhưng cho thấy nhiều coroutine có thể tiến triển xen kẽ trong một event loop.

Không nên gọi time.sleep, đọc tệp đồng bộ chậm hoặc lời gọi mạng chặn trực tiếp trong coroutine chạy trên event loop. Nếu cần dùng API chặn, có thể chuyển nó sang worker thread hoặc process pool theo cơ chế thư viện cung cấp.

## 10. Partial I/O, EOF và xử lý lỗi

Dù dùng blocking, nonblocking hay asynchronous I/O, ứng dụng vẫn phải xử lý kết quả thực tế của thao tác.

### 10.1. Đọc một phần

read/recv có thể trả về ít byte hơn số byte yêu cầu. Với stream socket, dữ liệu là luồng byte nên một lần nhận không tương ứng với một thông điệp ứng dụng. Ứng dụng cần vòng lặp hoặc framing protocol để đọc đủ header/payload.

### 10.2. Ghi một phần

write/send có thể chỉ chấp nhận một phần buffer. Phần chưa gửi phải được lưu lại và tiếp tục khi tài nguyên sẵn sàng. Không được coi một lần send trả về dương là toàn bộ thông điệp đã được gửi.

### 10.3. EOF và đóng kết nối

Với stream socket, recv trả về 0 thường cho biết peer đã đóng phía gửi một cách có trật tự. Với tệp, read trả về 0 thường biểu thị đã đến cuối tệp. EOF khác với EAGAIN: EOF là không còn dữ liệu trong luồng theo trạng thái đóng, còn EAGAIN cho biết hiện chưa thể đọc mà không chờ.

### 10.4. EINTR và EAGAIN

- EINTR: thao tác bị ngắt bởi signal trước khi hoàn tất theo điều kiện API; chương trình có thể cần thử lại hoặc xử lý signal.
- EAGAIN/EWOULDBLOCK: thao tác không chặn hiện chưa thể tiến hành; ứng dụng thường chờ readiness rồi thử lại.
- Các lỗi khác như ECONNRESET, EPIPE hoặc EBADF cần được xử lý theo ngữ nghĩa của kết nối và descriptor.

Với asynchronous completion, lỗi thường được mã hóa trong trường trạng thái của completion. Cần kiểm tra cả mã lỗi lẫn số byte hoàn tất.

## 11. Timeout, cancellation và backpressure

### Timeout

Timeout giới hạn thời gian ứng dụng chờ một thao tác hoặc một phản hồi. Timeout không tự động hủy I/O ở kernel hoặc thiết bị trừ khi API quy định rõ. Một thao tác có thể hoàn tất sau khi ứng dụng đã hết thời gian chờ; khi đó chương trình phải xử lý completion muộn và vòng đời buffer an toàn.

### Cancellation

Hủy yêu cầu bất đồng bộ không có nghĩa thao tác chắc chắn chưa xảy ra. Tùy API, yêu cầu có thể được hủy trước khi bắt đầu, đang chạy và không thể hủy ngay, đã hoàn tất trước khi yêu cầu hủy được xử lý, hoặc báo completion với trạng thái hủy hay trạng thái hoàn tất bình thường.

Ứng dụng cần xử lý race giữa cancellation và completion, không giải phóng buffer chỉ vì đã gửi yêu cầu hủy.

### Backpressure

Nếu nhà sản xuất tạo dữ liệu nhanh hơn tốc độ bên nhận xử lý, hàng đợi sẽ tăng và có thể tiêu thụ hết bộ nhớ. **Backpressure** là cách giới hạn lượng công việc đang chờ, ví dụ:

- Giới hạn số yêu cầu I/O đang hoạt động.
- Giới hạn kích thước hàng đợi gửi.
- Tạm ngừng đọc khi buffer ứng dụng đầy.
- Điều chỉnh tốc độ tạo dữ liệu hoặc từ chối yêu cầu khi quá tải.

Nonblocking và asynchronous I/O không tự giải quyết backpressure. Ứng dụng vẫn cần chính sách giới hạn tài nguyên và xử lý quá tải.

## 12. I/O tệp và I/O mạng: các lưu ý khác nhau

Không phải mọi loại file descriptor đều có hành vi giống nhau.

### Socket và pipe

Socket, pipe và FIFO thường hỗ trợ chế độ nonblocking. Khi không có dữ liệu, thao tác đọc có thể trả EAGAIN; khi buffer gửi đầy, thao tác ghi cũng có thể trả EAGAIN. Readiness API như poll/epoll thường được dùng để theo dõi chúng.

### Tệp thông thường

Trên nhiều hệ thống Unix, tệp thông thường thường được báo luôn sẵn sàng bởi readiness API. Đặt O_NONBLOCK trên tệp thường không biến việc đọc từ thiết bị lưu trữ thành một thao tác bất đồng bộ thực sự. Nếu cache miss buộc hệ thống phải đọc từ đĩa, lời gọi read thông thường vẫn có thể chờ.

Vì vậy, readiness API rất phù hợp cho socket và pipe nhưng không phải giải pháp tổng quát để làm mọi thao tác tệp thông thường trở nên không chặn.

### I/O bất đồng bộ với tệp

Muốn đọc/ghi tệp mà không giữ luồng ứng dụng, có thể dùng API completion phù hợp, thư viện chuyển thao tác sang worker thread hoặc cơ chế bất đồng bộ của nền tảng. Cần kiểm tra mức hỗ trợ thực tế: một số API AIO có giới hạn theo loại tệp hoặc có thể được triển khai bằng thread nội bộ.

## 13. So sánh các mô hình triển khai

| Mô hình | Cách tổ chức | Ưu điểm | Hạn chế |
|---|---|---|---|
| Một luồng chặn cho mỗi tác vụ | Mỗi luồng gọi I/O đồng bộ | Dễ viết và debug | Tốn tài nguyên khi số tác vụ lớn |
| Thread pool | Worker thực hiện I/O chặn; caller nhận kết quả qua future/callback | Tái sử dụng số lượng luồng hữu hạn, dễ tích hợp API đồng bộ | I/O chặn vẫn chiếm worker; pool có thể cạn |
| Nonblocking + readiness event loop | Một hoặc vài luồng theo dõi nhiều socket | Mở rộng tốt với nhiều kết nối chờ I/O | Phải quản lý partial I/O và trạng thái kết nối |
| Completion-based async I/O | Submit nhiều yêu cầu, xử lý completion | Giảm nhu cầu gọi lại thao tác và phù hợp hàng đợi I/O lớn | Quản lý buffer/request/cancellation phức tạp |

Không có mô hình tốt nhất cho mọi chương trình. Tác vụ ít kết nối và cần sự đơn giản có thể dùng blocking I/O. Máy chủ nhiều kết nối đồng thời thường dùng event loop, thread pool hoặc completion API tùy loại I/O, nền tảng và yêu cầu độ trễ.

## 14. Ví dụ thiết kế server TCP

Giả sử một server cần phục vụ hàng chục nghìn kết nối TCP, mỗi kết nối chỉ thỉnh thoảng gửi một yêu cầu nhỏ.

### Phương án A: blocking thread-per-connection

- Accept một kết nối.
- Tạo một worker thread cho kết nối đó.
- Worker gọi recv blocking và xử lý yêu cầu.
- Khi client không gửi dữ liệu, worker có thể ngủ chờ.

Ưu điểm là mã đơn giản. Hạn chế là số lượng thread tăng theo số kết nối, kéo theo bộ nhớ stack, scheduler và chi phí quản lý.

### Phương án B: nonblocking + epoll

- Đặt socket listener và socket client ở chế độ nonblocking.
- Đăng ký socket với epoll.
- Event loop chờ sự kiện.
- Khi có readable, đọc lặp cho đến EAGAIN.
- Khi có writable và còn dữ liệu gửi, gửi tiếp phần còn lại.
- Giữ trạng thái parser và hàng đợi output riêng cho từng kết nối.

Mô hình này dùng ít thread để quản lý nhiều kết nối, nhưng handler phải chạy nhanh. Một phép tính CPU-bound kéo dài trong event loop có thể làm chậm mọi kết nối do cùng luồng xử lý sự kiện.

### Phương án C: async completion

- Submit các yêu cầu đọc/ghi theo API completion của nền tảng.
- Gắn định danh kết nối và trạng thái yêu cầu vào metadata.
- Nhận completion, xử lý số byte hoặc lỗi.
- Submit yêu cầu tiếp theo khi cần.
- Giữ buffer hợp lệ đến khi completion tương ứng được xử lý.

Completion API có thể phù hợp với lượng I/O lớn, nhưng cần hiểu rõ cách nền tảng thực hiện thao tác, giới hạn queue và vòng đời buffer.

## 15. Chọn mô hình nào?

Có thể dùng các câu hỏi sau:

1. Số lượng I/O đồng thời có lớn không?
2. Tác vụ chủ yếu chờ mạng, chờ thiết bị hay tính toán CPU?
3. API của thiết bị/tệp có hỗ trợ nonblocking hoặc completion thực sự không?
4. Có cần xử lý nhiều kết nối trong ít thread không?
5. Đội ngũ có thể quản lý trạng thái, cancellation, buffer lifetime và partial I/O phức tạp không?
6. Mục tiêu chính là giảm độ trễ, tăng thông lượng hay đơn giản hóa triển khai?

Gợi ý:

- Chương trình nhỏ, công cụ dòng lệnh hoặc tác vụ tuần tự: synchronous blocking thường dễ hiểu và đủ tốt.
- Số lượng socket vừa hoặc lớn, có thể dùng readiness API: nonblocking + event loop là lựa chọn phổ biến.
- Cần tích hợp thư viện đồng bộ trong ứng dụng bất đồng bộ: thread pool có thể là cầu nối hữu ích.
- Cần quản lý hàng đợi I/O lớn và nền tảng hỗ trợ tốt: cân nhắc completion-based API.
- Tệp thông thường có thể chặn khi cache miss: không nên giả định O_NONBLOCK làm mọi read/write tệp trở thành không chặn.

## 16. Những nhầm lẫn thường gặp

- **Đồng bộ không đồng nghĩa với chặn.** Một lời gọi đồng bộ trên socket nonblocking có thể trả ngay EAGAIN.
- **Bất đồng bộ không đồng nghĩa với chạy song song.** Một event loop đơn luồng có thể điều phối nhiều thao tác I/O đang chờ mà không chạy chúng đồng thời trên nhiều CPU.
- **Không chặn không có nghĩa hoàn tất ngay.** Lời gọi có thể trả kết quả một phần hoặc báo hiện chưa sẵn sàng.
- **Readiness không phải completion.** epoll báo socket có thể đọc; ứng dụng vẫn phải gọi recv để lấy dữ liệu.
- **Một lần read/recv không bảo đảm đủ số byte yêu cầu.** Phải xử lý partial read, EOF và framing.
- **Một lần write/send không bảo đảm gửi hết buffer.** Phần còn lại cần được giữ và gửi tiếp.
- **async/await không tự làm lời gọi blocking trở nên bất đồng bộ.** Gọi hàm chặn trong event loop có thể chặn toàn bộ luồng event loop.
- **Timeout không nhất thiết hủy thao tác.** Completion có thể đến sau timeout hoặc sau yêu cầu cancellation.
- **O_NONBLOCK trên tệp thông thường không bảo đảm đọc đĩa luôn trả về ngay.** Cần phân biệt tệp, socket, pipe và API completion.

## 17. Tự kiểm tra

1. Đồng bộ/bất đồng bộ và chặn/không chặn mô tả hai khía cạnh nào?
2. Vì sao read trên socket nonblocking vẫn là một lời gọi đồng bộ?
3. Khi recv trả EAGAIN hoặc EWOULDBLOCK, ứng dụng nên làm gì?
4. Vì sao busy-wait có thể lãng phí CPU?
5. Readiness notification khác completion notification như thế nào?
6. Vì sao ứng dụng dùng epoll thường đọc lặp cho đến EAGAIN, đặc biệt ở edge-triggered mode?
7. async/await tạm dừng coroutine như thế nào mà không nhất thiết chặn thread event loop?
8. Vì sao buffer phải còn hợp lệ cho đến khi asynchronous I/O hoàn tất?
9. Partial read, partial write và EOF cần được xử lý ra sao?
10. Vì sao O_NONBLOCK không bảo đảm I/O tệp thông thường luôn không chặn?
11. Timeout và cancellation có thể tạo race với completion như thế nào?
12. Khi nào thread pool, readiness event loop hoặc completion API là lựa chọn phù hợp?

Khi trả lời được các câu hỏi này, người học có thể phân biệt chính xác hai trục đồng bộ/bất đồng bộ và chặn/không chặn, giải thích readiness với completion, xử lý partial I/O và lỗi thường gặp, đồng thời lựa chọn mô hình I/O phù hợp với loại thiết bị và tải của hệ thống.
