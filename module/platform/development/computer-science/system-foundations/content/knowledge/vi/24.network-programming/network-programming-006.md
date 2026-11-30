# Thông báo hoàn tất I/O, vòng lặp sự kiện và tránh chặn luồng sự kiện

## 1. Vì sao lập trình mạng cần vòng lặp sự kiện?

Một máy chủ mạng có thể đồng thời phục vụ hàng nghìn kết nối. Mỗi kết nối có thể chờ dữ liệu đến, chờ gửi dữ liệu, chờ timeout hoặc chờ một dịch vụ khác phản hồi. Nếu tạo một luồng riêng cho từng thao tác rồi để luồng ngủ trong lúc chờ I/O, hệ thống có thể tốn nhiều bộ nhớ và chi phí lập lịch.

**Event loop (vòng lặp sự kiện)** là một mô hình điều phối trong đó một luồng thực thi nhận thông báo từ hệ điều hành, bộ hẹn giờ và các tác vụ bất đồng bộ, sau đó gọi phần xử lý tương ứng. Khi một kết nối chưa sẵn sàng, event loop có thể chuyển sang xử lý kết nối khác thay vì chờ tại một lệnh đọc hoặc ghi.

Một event loop hiệu quả cần hai điều kiện:

- Các thao tác chờ I/O phải được biểu diễn theo cách không chặn luồng điều phối.
- Mỗi callback hoặc đoạn mã chạy trên event loop phải hoàn tất nhanh, nhường cơ hội cho sự kiện khác.

Có hai cách thông báo I/O thường gặp:

- **Readiness notification (thông báo sẵn sàng):** hệ điều hành báo rằng một thao tác như đọc hoặc ghi có thể được thực hiện mà không phải chờ lâu. Ứng dụng vẫn phải thực hiện thao tác I/O.
- **Completion notification (thông báo hoàn tất):** ứng dụng đã gửi yêu cầu I/O bất đồng bộ; hệ điều hành báo khi thao tác đó hoàn tất, kèm số byte hoặc trạng thái lỗi.

Hai cơ chế này là nền tảng của các mô hình Reactor và Proactor. Hiểu sự khác nhau giúp chọn đúng API, xử lý dữ liệu từng phần, tránh chặn event loop và kiểm soát áp lực bộ nhớ.

Trong môn **Computer Science System Foundations**, chủ đề này kết nối socket, hệ điều hành, interrupt/event notification, lập lịch luồng, bộ đệm, đồng bộ và hiệu năng của máy chủ mạng.

## 2. I/O đồng bộ và I/O bất đồng bộ

Với I/O đồng bộ kiểu blocking, lời gọi đọc có thể giữ luồng hiện tại cho đến khi có dữ liệu, gặp EOF hoặc phát sinh lỗi.

~~~text
Luồng ứng dụng                 Hệ điều hành
     |                              |
     |---- recv(socket) ----------->|
     |                              | chờ dữ liệu
     |          bị block             |
     |                              | dữ liệu đến
     |<--- dữ liệu / lỗi ------------|
     | tiếp tục                      |
~~~

Nếu một luồng duy nhất phục vụ nhiều kết nối, một lời gọi recv bị block có thể khiến tất cả kết nối khác phải chờ.

Với I/O không chặn (nonblocking), lời gọi trả về ngay nếu hiện chưa thể hoàn tất. Ứng dụng có thể nhận trạng thái như EAGAIN hoặc EWOULDBLOCK để biết cần chờ sự kiện tiếp theo. Event loop tiếp tục xử lý việc khác.

Với I/O bất đồng bộ theo mô hình completion, ứng dụng gửi một yêu cầu đọc hoặc ghi và nhận thông báo sau khi hệ điều hành hoàn tất thao tác. Luồng điều phối không phải đứng chờ kết quả tại điểm gửi yêu cầu.

| Mô hình | Khi gọi thao tác | Cách biết có thể tiếp tục |
|---|---|---|
| Blocking I/O | Có thể chặn luồng đến khi hoàn tất hoặc cần thêm điều kiện | Lời gọi trả về |
| Nonblocking I/O | Trả về ngay nếu chưa sẵn sàng | Thăm dò hoặc nhận readiness event rồi thử lại |
| Asynchronous completion I/O | Gửi yêu cầu và tiếp tục công việc khác | Nhận completion event chứa kết quả |

Không nên dùng từ “async” như thể mọi API bất đồng bộ đều hoạt động giống nhau. Có API chỉ báo readiness; có API thực sự nhận yêu cầu I/O và báo completion. Thư viện có thể cung cấp cùng một giao diện cấp cao nhưng triển khai khác nhau tùy hệ điều hành.

## 3. Readiness notification và completion notification

Đây là khác biệt quan trọng nhất của bài học.

### 3.1. Readiness: thao tác có thể tiến hành

Một socket được báo readable nghĩa là một lệnh đọc phù hợp có thể trả về ngay với dữ liệu, EOF hoặc một trạng thái cần xử lý. Nó không có nghĩa ứng dụng đã nhận đủ một thông điệp hoàn chỉnh.

Một socket được báo writable nghĩa là có khả năng ghi một lượng dữ liệu mà không bị block tại thời điểm kiểm tra. Điều đó không bảo đảm toàn bộ buffer ứng dụng sẽ được gửi trong một lần.

Ví dụ, một kết nối TCP có thể chỉ có 200 byte đã đến. Readiness event báo socket có thể đọc; recv có thể chỉ trả 200 byte dù giao thức ứng dụng đang chờ một thông điệp dài 1 KiB.

### 3.2. Completion: thao tác đã có kết quả

Trong mô hình completion, ứng dụng gửi yêu cầu đọc một buffer. Khi hoàn tất, hệ điều hành thông báo:

- Yêu cầu nào đã hoàn tất.
- Số byte đã đọc hoặc ghi.
- Trạng thái thành công hoặc mã lỗi.
- Ngữ cảnh ứng dụng gắn với yêu cầu.

Ứng dụng xử lý kết quả đó thay vì tự gọi lại thao tác chỉ vì socket đã sẵn sàng.

Completion có thể báo thành công với số byte ít hơn số byte yêu cầu. “Hoàn tất” có nghĩa yêu cầu cụ thể đã kết thúc theo quy tắc API; không nhất thiết toàn bộ dữ liệu của giao thức đã được xử lý.

### 3.3. Bảng so sánh

| Thuộc tính | Readiness notification | Completion notification |
|---|---|---|
| Thông báo nói gì? | Có thể thực hiện I/O mà không block | Yêu cầu I/O đã kết thúc |
| Ai thực hiện thao tác đọc/ghi? | Ứng dụng sau khi nhận event | Hệ điều hành/runtime thực hiện yêu cầu đã gửi |
| Dữ liệu kết quả | Ứng dụng gọi recv/send để lấy | Completion thường mang số byte và trạng thái |
| Mẫu thiết kế | Reactor | Proactor |
| API tiêu biểu | select, poll, epoll, kqueue | Windows IOCP; Linux io_uring với submission/completion queue |

Một số API và runtime có thể kết hợp hoặc trừu tượng hóa cả hai mô hình. Cần xem ngữ nghĩa thực tế của API thay vì chỉ dựa vào tên hàm “async”.

## 4. Reactor và Proactor

### 4.1. Reactor

Reactor chờ các đối tượng I/O trở nên sẵn sàng. Khi nhận sự kiện, event loop gọi handler; handler thực hiện thao tác I/O không chặn và xử lý dữ liệu đã nhận.

~~~mermaid
flowchart TD
    APP["Ứng dụng đăng ký socket và interest"]
    OS["Bộ ghép sự kiện của hệ điều hành"]
    READY["Readiness event"]
    HANDLER["Handler chạy trên event loop"]
    IO["Ứng dụng gọi recv / send không chặn"]
    APP --> OS --> READY --> HANDLER --> IO
    IO -->|"Cần chờ tiếp"| OS
~~~

Ví dụ: server đăng ký socket với epoll để nhận thông báo khi có thể đọc. Khi epoll báo readable, handler gọi recv cho đến khi không còn dữ liệu sẵn sàng hoặc đạt giới hạn công việc của lượt xử lý.

### 4.2. Proactor

Proactor nhận yêu cầu I/O đã được gửi đi và thông báo khi yêu cầu hoàn tất. Handler xử lý kết quả completion.

~~~mermaid
flowchart TD
    APP["Ứng dụng tạo yêu cầu I/O"]
    OS["Hệ điều hành thực hiện I/O"]
    COMPLETE["Completion event: bytes / status"]
    HANDLER["Completion handler"]
    NEXT["Xử lý dữ liệu và gửi yêu cầu tiếp theo"]
    APP --> OS --> COMPLETE --> HANDLER --> NEXT
    NEXT -->|"Có I/O mới"| OS
~~~

Ví dụ: ứng dụng Windows gửi WSARecv với OVERLAPPED; sau khi thao tác kết thúc, completion packet được đưa vào I/O Completion Port (IOCP). Worker nhận packet và xử lý số byte, lỗi cùng ngữ cảnh yêu cầu.

### 4.3. Khi nào mô hình nào phù hợp?

Reactor phổ biến với socket nonblocking trên Unix-like. Proactor phù hợp với API cung cấp I/O completion rõ ràng. Một runtime đa nền tảng có thể dùng readiness trên một hệ điều hành và completion trên hệ điều hành khác nhưng vẫn cung cấp cùng abstraction cho ứng dụng.

Điều quan trọng là code ứng dụng phải tuân thủ hợp đồng của runtime: biết khi nào cần gọi recv/send, khi nào buffer có thể được tái sử dụng và khi nào thao tác được xem là hoàn tất.

## 5. Các API thông báo I/O phổ biến

| API | Hệ điều hành / nền tảng | Mô hình chủ đạo | Đặc điểm |
|---|---|---|---|
| select | Nhiều hệ Unix-like và Windows | Readiness | API lâu đời; tập descriptor thường bị giới hạn hoặc tốn chi phí quét |
| poll | Nhiều hệ Unix-like | Readiness | Không dùng bitmap fd_set; vẫn có thể phải quét danh sách |
| epoll | Linux | Readiness | Theo dõi tập descriptor lớn; hỗ trợ level-triggered và edge-triggered |
| kqueue | BSD, macOS và các hệ liên quan | Readiness / event notification | Bộ lọc sự kiện cho socket, file và một số nguồn sự kiện khác |
| IOCP | Windows | Completion | Nhận completion packet từ các thao tác overlapped |
| io_uring | Linux | Submission và completion | Ứng dụng gửi SQE, nhận CQE; hỗ trợ nhiều loại thao tác I/O |

select và poll thường được dùng để chờ readiness trên một tập descriptor. epoll và kqueue cung cấp cách theo dõi sự kiện hiệu quả hơn cho workload có nhiều kết nối, tùy cách sử dụng.

IOCP là cơ chế completion của Windows. Ứng dụng gửi I/O overlapped và nhận completion packet khi thao tác kết thúc. IOCP cũng có thể dùng để điều phối worker threads.

io_uring trên Linux cung cấp submission queue (SQ) để gửi yêu cầu và completion queue (CQ) để nhận kết quả. Khả năng và mức độ bất đồng bộ thực tế phụ thuộc loại thao tác, kernel, driver và cách cấu hình. Không phải mọi thao tác đều chắc chắn được thực hiện theo một đường hoàn toàn không block trong mọi môi trường.

## 6. Vòng lặp sự kiện hoạt động như thế nào?

Một event loop đơn giản thường thực hiện các công việc sau:

1. Kiểm tra callback hoặc task đã sẵn sàng.
2. Xử lý timer đã đến hạn.
3. Chờ hệ điều hành thông báo readiness hoặc completion.
4. Chuyển sự kiện thành callback/task cần chạy.
5. Chạy handler trong thời gian ngắn.
6. Lặp lại.

~~~mermaid
flowchart TD
    START["Bắt đầu vòng lặp"]
    READYQ["Lấy callback/task đã sẵn sàng"]
    TIMER["Xử lý timer đến hạn"]
    WAIT["Chờ OS event hoặc completion"]
    DISPATCH["Phân phối sự kiện cho handler"]
    RUN["Chạy callback/task"]
    CHECK{"Event loop còn hoạt động?"}
    START --> READYQ --> TIMER --> WAIT --> DISPATCH --> RUN --> CHECK
    CHECK -->|"Có"| READYQ
    CHECK -->|"Không"| STOP["Kết thúc"]
~~~

Thứ tự chính xác, cách gom sự kiện và thời điểm chạy timer phụ thuộc runtime. Ví dụ, event loop có thể xử lý một số callback đã sẵn sàng trước khi chờ kernel, hoặc giới hạn số callback trong mỗi lượt để tránh một nguồn sự kiện chiếm hết thời gian.

### 6.1. Một luồng event loop phục vụ nhiều kết nối

Giả sử một server có ba kết nối:

- Kết nối A đang chờ client gửi dữ liệu.
- Kết nối B đã có dữ liệu cần đọc.
- Kết nối C có buffer cần gửi.

Event loop có thể nhận thông báo cho B và C, xử lý chúng rồi quay lại chờ. A không chiếm CPU trong lúc chưa có dữ liệu.

Đây là lý do event loop phù hợp với workload I/O-bound có nhiều kết nối đồng thời nhưng mỗi kết nối cần ít CPU trong từng bước.

### 6.2. Event loop không nhất thiết chỉ có một luồng trong toàn hệ thống

Một event loop cụ thể thường chạy callback tuần tự trên luồng sở hữu nó. Tuy nhiên, ứng dụng có thể chạy nhiều event loop trên nhiều luồng hoặc nhiều process. Mỗi loop có tập task và trạng thái riêng; giao tiếp giữa các loop cần cơ chế thread-safe hoặc message passing phù hợp.

## 7. Socket nonblocking và xử lý I/O từng phần

TCP là giao thức byte stream. Nó không giữ ranh giới thông điệp của ứng dụng. Một lần recv có thể trả về ít byte hơn yêu cầu; một lần send có thể chỉ gửi được một phần buffer.

Với socket nonblocking:

- recv có thể trả về dữ liệu hiện có, EOF hoặc EAGAIN/EWOULDBLOCK.
- send có thể ghi một phần dữ liệu hoặc trả EAGAIN/EWOULDBLOCK nếu buffer gửi đang đầy.
- recv trả 0 thường báo peer đã đóng hướng gửi một cách có trật tự (EOF).
- EINTR thường yêu cầu thử lại thao tác theo quy tắc API.
- Lỗi kết nối thực sự cần được xử lý như một trạng thái riêng.

Ứng dụng phải giữ phần dữ liệu chưa gửi trong output buffer. Chỉ đăng ký sự kiện writable khi thật sự còn dữ liệu cần gửi; nếu luôn theo dõi writable, socket thường xuyên sẵn sàng ghi và event loop có thể quay vòng bận không cần thiết.

### 7.1. Mẫu xử lý đọc

Pseudocode cho readiness handler:

~~~text
on_readable(socket):
    while còn ngân sách xử lý:
        result = recv(socket, buffer)

        nếu result có dữ liệu:
            thêm byte vào input buffer
            phân tích các thông điệp hoàn chỉnh
            tiếp tục nếu còn dữ liệu sẵn sàng

        nếu result == 0:
            xử lý EOF và đóng hướng đọc

        nếu lỗi là EAGAIN hoặc EWOULDBLOCK:
            kết thúc lượt đọc, chờ readiness tiếp theo

        nếu lỗi là EINTR:
            thử lại theo quy tắc hệ điều hành

        nếu lỗi khác:
            đóng kết nối hoặc xử lý lỗi
~~~

Không nên giả định một lần readable tương ứng một request hoàn chỉnh. Bộ phân tích giao thức cần buffer dữ liệu chưa đủ, xác định ranh giới message bằng length prefix, delimiter hoặc framing đã quy định.

### 7.2. Mẫu xử lý ghi

~~~text
on_writable(socket):
    while output buffer còn dữ liệu và còn ngân sách:
        n = send(socket, phần dữ liệu chưa gửi)

        nếu n > 0:
            bỏ n byte đầu khỏi output buffer

        nếu lỗi là EAGAIN hoặc EWOULDBLOCK:
            giữ phần còn lại và chờ writable event tiếp theo

        nếu lỗi là EINTR:
            thử lại theo quy tắc hệ điều hành

        nếu lỗi khác:
            xử lý lỗi kết nối

    nếu output buffer rỗng:
        bỏ đăng ký writable interest
~~~

Nếu send trả về 300 byte trong khi buffer có 1.000 byte, 700 byte còn lại vẫn phải được giữ. Xóa toàn bộ buffer sau một lần send sẽ làm mất dữ liệu.

## 8. Level-triggered và edge-triggered

Một số API readiness như epoll hỗ trợ hai cách thông báo.

### 8.1. Level-triggered (LT)

Ở chế độ level-triggered, event tiếp tục được báo khi điều kiện sẵn sàng vẫn còn đúng. Nếu socket còn dữ liệu chưa đọc, lần chờ tiếp theo vẫn có thể nhận readable event.

LT dễ sử dụng hơn vì handler có thể đọc một phần rồi quay lại event loop. Tuy vậy, nếu ứng dụng liên tục nhận event mà không xử lý được dữ liệu, nó có thể tiêu tốn nhiều lượt dispatch.

### 8.2. Edge-triggered (ET)

Ở chế độ edge-triggered, event thường được báo khi trạng thái chuyển từ chưa sẵn sàng sang sẵn sàng. Nếu handler chỉ đọc một phần dữ liệu rồi dừng, dữ liệu còn lại có thể không tạo thêm cạnh mới; ứng dụng có nguy cơ chờ mãi dù dữ liệu vẫn còn trong socket.

Vì vậy, với EPOLLET, socket thường phải ở chế độ nonblocking và handler phải đọc hoặc ghi cho đến khi gặp EAGAIN/EWOULDBLOCK, hoặc áp dụng một chiến lược ngân sách và tự lên lịch tiếp tục đúng cách.

~~~mermaid
flowchart TD
    A["Socket chuyển sang readable"]
    B["Kernel gửi event"]
    C["Handler đọc dữ liệu"]
    D{"Đã tới EAGAIN?"}
    E["Đăng ký chờ cạnh tiếp theo"]
    F["Tiếp tục đọc"]
    A --> B --> C --> D
    D -->|"Chưa"| F --> C
    D -->|"Rồi"| E
~~~

Nếu cần giới hạn thời gian một handler để bảo đảm fairness, không thể đơn giản dừng giữa chừng rồi giả định ET sẽ báo lại. Phải lưu trạng thái và tự đưa công việc còn lại vào hàng đợi runnable, hoặc dùng cơ chế rearm/one-shot phù hợp.

### 8.3. EPOLLONESHOT và rearm

EPOLLONESHOT khiến descriptor được báo một lần rồi tạm vô hiệu hóa cho đến khi ứng dụng rearm bằng epoll_ctl. Cách này có thể giúp phân phối việc xử lý giữa worker threads hoặc ngăn nhiều handler cùng xử lý một descriptor. Sau khi hoàn tất phần việc, ứng dụng phải rearm đúng cách.

LT, ET và one-shot là chính sách dispatch; chúng không thay đổi bản chất TCP stream hay bảo đảm một message hoàn chỉnh.

## 9. Tránh chặn luồng event loop

Một event loop thường chỉ có một luồng thực thi callback tại một thời điểm. Nếu một callback chạy lâu hoặc gọi API blocking, mọi task khác trên loop có thể bị trì hoãn.

Các thao tác cần tránh trên event-loop thread:

- Gọi socket blocking hoặc chờ đồng bộ một response mạng.
- Đọc/ghi file có thể mất nhiều thời gian.
- Gọi DNS resolver đồng bộ.
- Chờ database driver đồng bộ.
- Dùng sleep để chờ timer.
- Thực hiện nén, mã hóa, xử lý ảnh hoặc tính toán CPU nặng trong callback.
- Chờ mutex có thể bị giữ lâu.
- Ghi log đồng bộ vào đích chậm hoặc bị nghẽn.

Thay vào đó:

- Dùng API nonblocking hoặc async tương ứng cho socket.
- Dùng timer của event loop thay cho sleep.
- Dùng async DNS/database client nếu có.
- Đưa blocking I/O vào thread pool.
- Đưa công việc CPU-bound nặng sang process pool hoặc worker process khi phù hợp.
- Chia nhỏ công việc dài thành các bước ngắn có thể nhường loop.

### 9.1. Vì sao một thao tác blocking làm chậm mọi kết nối?

~~~mermaid
sequenceDiagram
    participant L as Event loop
    participant A as Client A
    participant B as Client B
    participant C as Client C
    A->>L: Callback A bắt đầu
    L->>L: Gọi hàm blocking trong 2 giây
    B->>L: Dữ liệu B đã sẵn sàng
    C->>L: Timer C đã đến hạn
    Note over L,C: B và C phải chờ callback A kết thúc
    L->>B: Xử lý dữ liệu B muộn
    L->>C: Chạy timer C muộn
~~~

Ngay cả khi chỉ một callback block trong thời gian ngắn, độ trễ của tất cả kết nối trên loop đó có thể tăng. Nếu callback block thường xuyên, throughput và tail latency suy giảm đáng kể.

## 10. Ví dụ Python asyncio

Python asyncio cung cấp event loop và API socket/stream bất đồng bộ. Ví dụ echo server dưới đây nhận dữ liệu rồi gửi lại cho client:

~~~python
import asyncio

async def handle_client(reader, writer):
    peer = writer.get_extra_info("peername")
    print("connected:", peer)

    try:
        while True:
            data = await reader.read(4096)

            if not data:
                break

            writer.write(data)
            await writer.drain()
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except ConnectionError:
            pass

async def main():
    server = await asyncio.start_server(
        handle_client,
        host="127.0.0.1",
        port=8888,
    )

    addresses = ", ".join(
        str(sock.getsockname()) for sock in server.sockets
    )
    print("listening on", addresses)

    async with server:
        await server.serve_forever()

asyncio.run(main())
~~~

Một số điểm cần hiểu:

- start_server đăng ký server socket với event loop.
- Mỗi client được xử lý bởi coroutine riêng.
- await reader.read(4096) tạm dừng coroutine hiện tại khi chưa có dữ liệu; event loop có thể chạy coroutine khác.
- writer.write thêm dữ liệu vào buffer gửi; await writer.drain tạo điểm chờ khi buffer cần được xả theo cơ chế flow control.
- reader.read trả về một phần byte stream, không bảo đảm một message ứng dụng đầy đủ.
- Khi client đóng kết nối, read trả về byte rỗng và vòng lặp kết thúc.

Từ khóa async/await không tự tạo một thread mới cho mỗi coroutine. Coroutine nhường quyền điều khiển tại các điểm await khi đối tượng được await chưa hoàn tất. Nếu gọi một hàm blocking trực tiếp bên trong coroutine, event loop vẫn bị chặn.

## 11. Đưa blocking I/O ra khỏi event loop

Nếu thư viện cần dùng chỉ có API đồng bộ, có thể chuyển lời gọi sang thread pool. Trong Python:

~~~python
import asyncio

def blocking_lookup(key):
    # Ví dụ: thư viện đồng bộ có thể block khi truy cập dịch vụ.
    return slow_legacy_client.lookup(key)

async def handle_request(key):
    result = await asyncio.to_thread(blocking_lookup, key)
    return result
~~~

asyncio.to_thread chạy hàm đồng bộ trong một thread khác và trả kết quả về coroutine. Event loop có thể tiếp tục phục vụ task khác trong lúc thread làm việc.

Với công việc CPU-bound nặng, thread pool có thể không giúp tăng song song trong CPython nếu tác vụ giữ GIL. Có thể cân nhắc process pool, native extension nhả GIL hoặc worker service riêng. Quyết định phụ thuộc ngôn ngữ, runtime và loại workload.

Thread pool cũng có giới hạn. Nếu gửi quá nhiều việc blocking, hàng đợi có thể tăng không giới hạn hoặc worker bị chiếm hết. Cần giới hạn số tác vụ đồng thời, timeout và chính sách từ chối/backpressure.

## 12. DNS, file I/O và database

Socket là ví dụ dễ thấy của I/O bất đồng bộ, nhưng không phải mọi thao tác I/O đều được hỗ trợ theo cùng cách.

### 12.1. DNS

Một hàm phân giải tên đồng bộ có thể chờ resolver, mạng, cache hoặc timeout. Nếu gọi trực tiếp trên event-loop thread, nó có thể làm loop dừng. Dùng resolver bất đồng bộ của runtime hoặc đưa thao tác đồng bộ sang thread pool.

### 12.2. File I/O

Trên nhiều hệ Unix-like, readiness API không hữu ích cho regular file theo cùng cách như socket; file thường được báo sẵn sàng ngay cả khi thao tác thực tế có thể chờ storage hoặc page fault. O_NONBLOCK không biến mọi thao tác đọc regular file thành I/O bất đồng bộ thực sự.

Với file I/O có thể chậm, dùng thread pool hoặc API async phù hợp với nền tảng. Trên Linux, io_uring hỗ trợ nhiều thao tác file, nhưng hiệu quả phụ thuộc kernel, filesystem, driver và loại request.

### 12.3. Database và dịch vụ bên ngoài

Một database client đồng bộ có thể block trong lúc chờ mạng hoặc server. Dùng driver async nếu có, hoặc chạy client đồng bộ trong worker pool. Cần đặt timeout và giới hạn connection pool; async không làm cho database tự xử lý nhanh hơn.

## 13. Backpressure và giới hạn hàng đợi

Một server có thể đọc dữ liệu nhanh hơn khả năng xử lý hoặc gửi dữ liệu chậm hơn tốc độ tạo output. Nếu cứ nhận thêm dữ liệu và thêm vào queue không giới hạn, bộ nhớ có thể tăng đến khi tiến trình bị hệ điều hành dừng.

**Backpressure (điều áp ngược)** là cơ chế làm chậm hoặc tạm dừng nguồn gửi khi bên nhận không theo kịp.

Một số kỹ thuật:

- Dùng queue có kích thước giới hạn.
- Tạm ngừng đọc socket khi input queue vượt high watermark.
- Tiếp tục đọc khi queue giảm xuống dưới low watermark.
- Giới hạn kích thước request và output buffer.
- Dùng await drain hoặc cơ chế flow control của runtime.
- Từ chối hoặc đóng kết nối gửi dữ liệu vượt giới hạn.
- Giới hạn số request đang xử lý trên mỗi client.

TCP có flow control ở cấp byte giữa hai endpoint, nhưng điều đó không tự giới hạn queue ở tầng ứng dụng. Ứng dụng vẫn có thể đọc hết dữ liệu vào RAM rồi tích lũy hàng đợi nội bộ quá lớn.

### 13.1. High và low watermark

~~~mermaid
flowchart TD
    A["Input queue tăng"]
    B{"Queue vượt high watermark?"}
    C["Tạm dừng đọc socket"]
    D["Worker xử lý và queue giảm"]
    E{"Queue dưới low watermark?"}
    F["Bật lại đọc socket"]
    A --> B
    B -->|"Có"| C --> D --> E
    B -->|"Chưa"| A
    E -->|"Có"| F --> A
    E -->|"Chưa"| D
~~~

Dùng hai ngưỡng khác nhau tránh việc bật/tắt đọc liên tục khi queue dao động quanh một giá trị. Ngưỡng phải phù hợp bộ nhớ, kích thước message và tốc độ xử lý thực tế.

## 14. Fairness và tránh một kết nối chiếm event loop

Nếu một socket luôn có dữ liệu, handler có thể đọc liên tục và chiếm event loop. Những kết nối khác dù đã sẵn sàng vẫn phải chờ.

Một số cách cải thiện fairness:

- Giới hạn số byte hoặc số message xử lý trong mỗi lượt.
- Chia công việc CPU thành các bước nhỏ.
- Đưa phần còn lại vào hàng đợi runnable của event loop.
- Dùng round-robin hoặc lịch ưu tiên có giới hạn.
- Tránh callback chạy vòng lặp không có điểm nhường.
- Theo dõi độ trễ timer và độ trễ dispatch.

Với edge-triggered readiness, cần đặc biệt cẩn thận: nếu dừng đọc trước EAGAIN thì phải tự lên lịch tiếp tục hoặc rearm theo thiết kế. Chỉ trả về và chờ cạnh mới có thể làm mất tiến triển.

Fairness cũng cần cân bằng với throughput. Giới hạn quá nhỏ làm tăng số lần dispatch và context chuyển trạng thái; giới hạn quá lớn làm tăng tail latency của kết nối khác.

## 15. Timeout và hủy thao tác

Một request mạng có thể chờ mãi nếu peer không phản hồi. Event loop nên dùng timer và timeout để giới hạn thời gian chờ.

Cần phân biệt:

- **Timeout:** ứng dụng quyết định không chờ kết quả lâu hơn.
- **Cancellation:** yêu cầu hủy tác vụ hoặc thao tác I/O.
- **Completion đến muộn:** thao tác có thể hoàn tất gần cùng thời điểm với yêu cầu hủy.

Hủy coroutine không luôn có nghĩa thao tác ở kernel hoặc dịch vụ từ xa đã dừng ngay. Với completion API, một completion packet có thể vẫn đến sau khi ứng dụng yêu cầu cancel. Ứng dụng phải giữ context và buffer đủ lâu, xử lý kết quả cuối cùng đúng một lần và giải phóng tài nguyên an toàn.

Một thao tác timeout cũng không chứng minh server chưa thực hiện request. Ví dụ, client gửi lệnh thanh toán rồi timeout khi chờ response; server có thể đã xử lý xong nhưng response bị trễ. Giao thức nghiệp vụ cần request ID hoặc idempotency key để xử lý retry an toàn.

## 16. Vòng đời buffer và trạng thái yêu cầu I/O

Với API completion, buffer và cấu trúc mô tả yêu cầu phải còn hợp lệ cho đến khi nhận completion hoặc trạng thái hủy cuối cùng theo hợp đồng API.

Ví dụ trên Windows IOCP, một thao tác overlapped thường gắn với một cấu trúc OVERLAPPED và buffer. Không được giải phóng hoặc tái sử dụng vùng nhớ đó cho yêu cầu khác trước khi biết thao tác cũ đã kết thúc.

Một state machine đơn giản cho request:

~~~mermaid
stateDiagram-v2
    [*] --> Prepared
    Prepared --> Submitted: gửi I/O
    Submitted --> Completed: nhận completion
    Submitted --> Cancelling: yêu cầu hủy
    Cancelling --> Completed: nhận kết quả cuối
    Completed --> Processed: xử lý kết quả và giải phóng
    Processed --> [*]
~~~

Trong thực tế, có thể có trạng thái lỗi, timeout, cancel race và partial completion. Thiết kế nên bảo đảm mỗi request có một nơi sở hữu buffer, có quy tắc chuyển trạng thái rõ ràng và không xử lý completion hai lần.

## 17. Windows IOCP: ví dụ completion-based

I/O Completion Port (IOCP) cho phép nhiều worker threads chờ nhận completion packet từ một hàng đợi chung.

Quy trình khái quát:

1. Tạo IOCP bằng CreateIoCompletionPort.
2. Gắn socket hoặc handle phù hợp vào completion port.
3. Chuẩn bị OVERLAPPED cùng buffer cho yêu cầu I/O.
4. Gọi API overlapped như WSARecv hoặc WSASend.
5. Nếu thao tác hoàn tất ngay hoặc đang pending, xử lý theo hợp đồng API và trạng thái completion notification đã cấu hình.
6. Worker gọi GetQueuedCompletionStatus để lấy completion packet.
7. Dựa trên completion key và OVERLAPPED, tìm context ứng dụng, kiểm tra số byte/trạng thái rồi tiếp tục.

~~~mermaid
flowchart TD
    APP["Ứng dụng gửi WSARecv / WSASend"]
    KERNEL["Kernel thực hiện thao tác overlapped"]
    PORT["I/O Completion Port"]
    WORKER["Worker lấy packet bằng GetQueuedCompletionStatus"]
    HANDLER["Xử lý bytes, status và context"]
    NEXT["Gửi yêu cầu tiếp hoặc đóng kết nối"]
    APP --> KERNEL --> PORT --> WORKER --> HANDLER --> NEXT
    NEXT -->|"I/O mới"| KERNEL
~~~

IOCP giúp điều phối số lượng kết nối lớn mà không cần một thread chờ riêng cho từng socket. Số worker, thời gian xử lý mỗi completion và cách phân phối connection context vẫn cần được thiết kế cẩn thận.

Một số API có thể trả về thao tác hoàn tất ngay tại lời gọi. Cấu hình completion notification quyết định khi nào và theo cách nào packet được đưa vào IOCP. Ứng dụng phải xử lý cả completion đồng bộ lẫn pending theo đúng quy tắc API, tránh xử lý kết quả hai lần.

## 18. Linux epoll và io_uring: hai cách tiếp cận

### 18.1. epoll

epoll là readiness notification API trên Linux. Ứng dụng đăng ký descriptor cùng interest như EPOLLIN hoặc EPOLLOUT, sau đó chờ event bằng epoll_wait.

Mẫu xử lý thường gặp:

1. Tạo epoll instance.
2. Đặt socket nonblocking.
3. Đăng ký socket với EPOLLIN.
4. Khi event đến, đọc dữ liệu cho đến EAGAIN hoặc hết ngân sách.
5. Nếu có dữ liệu cần gửi, thêm EPOLLOUT.
6. Khi output buffer rỗng, bỏ EPOLLOUT để tránh busy loop.

epoll không tự đọc dữ liệu vào buffer ứng dụng. Nó báo socket sẵn sàng để ứng dụng gọi recv/send.

### 18.2. io_uring

io_uring cung cấp submission queue và completion queue:

- Ứng dụng chuẩn bị một submission queue entry (SQE) mô tả thao tác.
- Ứng dụng đưa SQE vào submission queue để kernel xử lý.
- Khi thao tác kết thúc, kernel ghi completion queue entry (CQE).
- Ứng dụng lấy CQE, đọc kết quả và giải phóng context tương ứng.

~~~mermaid
flowchart LR
    APP["Ứng dụng"]
    SQ["Submission Queue"]
    K["Kernel / I/O subsystem"]
    CQ["Completion Queue"]
    APP -->|"Tạo SQE"| SQ --> K
    K -->|"Kết quả CQE"| CQ --> APP
~~~

io_uring có thể giảm chi phí system call và hỗ trợ nhiều loại I/O. Tuy nhiên, ứng dụng cần quản lý vòng đời request, buffer, cancellation, queue overflow và các khác biệt theo phiên bản kernel. Một số thao tác hoặc cấu hình có thể thực hiện đồng bộ hoặc fallback tùy môi trường.

Không nên kết luận io_uring luôn nhanh hơn epoll. Cần benchmark với workload, kernel, filesystem, driver và cấu hình cụ thể.

## 19. Xử lý lỗi trong mô hình bất đồng bộ

Trong chương trình blocking, lỗi thường xuất hiện ngay tại lời gọi. Trong chương trình bất đồng bộ, lỗi có thể được báo sau khi callback hoặc coroutine đã kết thúc bước gửi yêu cầu.

Cần có quy tắc rõ cho các tình huống:

- Kết nối bị reset hoặc peer đóng.
- Timeout khi chờ dữ liệu.
- I/O hoàn tất một phần.
- Hủy request và completion đến muộn.
- Queue đầy hoặc vượt giới hạn bộ nhớ.
- Lỗi parse protocol.
- Lỗi DNS, TLS hoặc database.
- Server đóng trong lúc client còn request đang chờ.

Không nên bỏ qua exception trong callback. Nếu lỗi bị nuốt, connection có thể bị giữ mà không có tiến triển, buffer không được giải phóng hoặc client chờ mãi.

Một handler nên có cleanup idempotent: gọi nhiều lần cũng không giải phóng tài nguyên hai lần hoặc làm trạng thái kết nối trở nên không nhất quán.

## 20. Đo độ trễ và sức khỏe của event loop

Một server có thể vẫn nhận kết nối nhưng event loop đã bị block hoặc quá tải. Cần quan sát các chỉ số:

| Chỉ số | Ý nghĩa |
|---|---|
| Event loop lag | Độ trễ giữa thời điểm timer dự kiến chạy và thời điểm thực tế |
| Active connections | Số kết nối đang được quản lý |
| Pending tasks | Số coroutine/task đang chờ hoặc sẵn sàng |
| Completion queue depth | Số completion đang chờ xử lý |
| Input/output buffer size | Dung lượng dữ liệu đang giữ trong bộ nhớ |
| Retry/EAGAIN count | Mức độ thao tác phải thử lại hoặc chờ tiếp |
| Request latency | Thời gian xử lý request, nên xem cả percentile cao |
| Worker pool queue | Số tác vụ blocking đang chờ worker |
| CPU utilization | Mức tiêu thụ CPU của event loop và worker |

Có thể đo event loop lag bằng timer định kỳ: ghi thời điểm dự kiến, khi callback chạy thì so sánh với thời gian thực tế. Nếu callback trễ tăng, nguyên nhân có thể là blocking call, CPU-bound task, queue quá tải hoặc hệ thống bị thiếu CPU.

Đừng chỉ đo throughput trung bình. P95/P99 latency, số request timeout, độ dài queue và số lần retry thường cho thấy vấn đề mà throughput trung bình che khuất.

## 21. Các lỗi thiết kế thường gặp

- **Nhầm readiness với completion:** readiness chỉ báo có thể thử I/O; ứng dụng vẫn phải gọi thao tác và xử lý partial I/O.
- **Giả định một event tương ứng một message:** TCP là byte stream; cần framing và buffer.
- **Dùng blocking API trên event-loop thread:** một lời gọi chờ có thể trì hoãn mọi kết nối trên loop.
- **Không giữ phần dữ liệu chưa gửi:** send có thể ghi ít byte hơn yêu cầu.
- **Luôn đăng ký writable event:** socket thường luôn writable khi buffer còn chỗ, có thể gây busy loop.
- **Dùng edge-triggered nhưng không drain đến EAGAIN:** dữ liệu còn lại có thể không tạo cạnh mới.
- **Đọc không giới hạn trong một callback:** một kết nối có thể chiếm event loop và làm giảm fairness.
- **Không có backpressure:** queue và buffer có thể tăng không giới hạn.
- **Giải phóng buffer trước completion:** kernel hoặc runtime có thể vẫn đang sử dụng vùng nhớ.
- **Cho rằng cancel đồng nghĩa remote operation đã dừng:** server có thể đã thực hiện request trước khi client timeout.
- **Dùng thread pool không giới hạn:** hàng đợi blocking task có thể trở thành bottleneck mới.
- **Cho rằng async tự làm CPU-bound nhanh hơn:** async chủ yếu giúp chờ I/O mà không giữ luồng điều phối.

## 22. Quy trình thiết kế event-driven server

Khi xây dựng server có nhiều kết nối, có thể đi theo quy trình:

1. Xác định workload chủ yếu là I/O-bound hay CPU-bound.
2. Chọn mô hình readiness hoặc completion phù hợp với nền tảng và runtime.
3. Dùng socket nonblocking nếu xử lý theo readiness.
4. Thiết kế state machine cho từng connection: connecting, open, reading, writing, closing và closed.
5. Xử lý partial read/write và EOF.
6. Xác định framing của giao thức; không dựa vào ranh giới của lần recv.
7. Giới hạn thời gian callback và số byte/message mỗi lượt.
8. Dùng backpressure, queue giới hạn và giới hạn số request đồng thời.
9. Chuyển blocking I/O hoặc CPU-bound task sang worker phù hợp.
10. Thiết kế timeout, cancellation và cleanup tài nguyên.
11. Với completion API, giữ buffer và operation context đến khi nhận trạng thái cuối.
12. Đo event loop lag, queue depth, throughput và tail latency dưới tải thực tế.

Mỗi lựa chọn cần được kiểm tra trên hệ điều hành và runtime mục tiêu. Một thiết kế đúng về API vẫn có thể chậm nếu callback quá dài, queue không giới hạn hoặc một cache line bị tranh chấp.

## 23. Ghi nhớ

- Readiness notification báo thao tác I/O có thể tiến hành; completion notification báo yêu cầu I/O đã có kết quả.
- Reactor xử lý readiness bằng handler thực hiện I/O không chặn; Proactor xử lý kết quả của thao tác đã gửi.
- select, poll, epoll và kqueue thường cung cấp readiness; IOCP cung cấp completion; io_uring dùng submission/completion queue.
- Event loop điều phối nhiều kết nối bằng cách chạy callback/task sẵn sàng và chờ sự kiện từ hệ điều hành.
- Một callback blocking có thể trì hoãn mọi task trên event loop đó.
- TCP là byte stream; read/write có thể hoàn tất từng phần và cần buffer cùng framing.
- Edge-triggered thường cần drain đến EAGAIN hoặc tự lên lịch phần việc còn lại.
- Backpressure, queue giới hạn và fairness bảo vệ bộ nhớ cũng như độ trễ.
- Timeout và cancellation cần xử lý race với completion đến muộn.
- Blocking file, DNS, database và CPU-bound work cần được xử lý bằng API async hoặc worker phù hợp.
- Với completion API, buffer và operation context phải còn hợp lệ đến khi thao tác kết thúc theo hợp đồng API.
- Theo dõi event loop lag, queue depth và tail latency để phát hiện chặn luồng và quá tải.

