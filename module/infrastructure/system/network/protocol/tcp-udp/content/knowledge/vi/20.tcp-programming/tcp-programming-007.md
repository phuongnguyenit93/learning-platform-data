# Quản lý timeout, hủy thao tác và đóng tài nguyên

Một TCP socket có thể tồn tại lâu hơn thời gian ứng dụng sẵn sàng chờ một thao tác. Kết nối có thể bị chậm, peer ngừng phản hồi hoặc ứng dụng bị yêu cầu hủy công việc. Nếu chương trình không đặt timeout, không xử lý hủy và không đóng tài nguyên đúng lúc, các luồng thực thi có thể bị kẹt, socket và file descriptor bị giữ lại, hoặc tác vụ cũ tiếp tục chạy sau khi người dùng đã bỏ yêu cầu.

Quản lý vòng đời TCP cần phối hợp ba việc: **timeout** giới hạn thời gian chờ, **cancellation (hủy)** dừng công việc không còn cần thiết, và **close/shutdown** giải phóng hoặc kết thúc socket theo đúng trình tự. Ba việc này liên quan nhưng không thay thế nhau. Timeout không tự động bảo đảm thao tác từ xa bị hủy; hủy tác vụ không nhất thiết đóng socket; đóng socket cũng không chứng minh peer chưa nhận dữ liệu.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt connect timeout, read/write timeout, idle timeout và deadline tổng thể.
- Dùng đồng hồ monotonic để quản lý ngân sách thời gian cho một request.
- Xử lý timeout sau khi đã đọc hoặc gửi một phần dữ liệu TCP.
- Hủy thao tác đồng bộ và bất đồng bộ mà vẫn bảo đảm cleanup.
- Phân biệt shutdown một chiều, đóng kết nối graceful và đóng abortive.
- Đóng socket, stream và tài nguyên liên quan theo đúng quyền sở hữu.
- Thiết kế retry an toàn khi kết quả của thao tác trước đó chưa rõ.

## 1. Timeout là giới hạn chờ, không phải bảo đảm hoàn tất

Timeout xác định khoảng thời gian một thao tác được phép chờ trước khi ứng dụng nhận lỗi timeout hoặc tự quyết định dừng. TCP không có một timeout duy nhất đại diện cho toàn bộ request.

| Loại timeout | Phạm vi | Ví dụ |
|---|---|---|
| Connect timeout | Thời gian thiết lập TCP connection | Không chờ vô hạn khi server không phản hồi SYN. |
| Read timeout | Một lần đọc hoặc khoảng chờ dữ liệu tiếp theo | Không chờ vô hạn khi peer chưa gửi byte tiếp theo. |
| Write timeout | Thời gian chờ thao tác ghi có thể tiến triển | Tránh giữ tác vụ mãi khi bộ đệm gửi không thể nhận thêm. |
| Idle timeout | Khoảng thời gian không có hoạt động | Đóng session không hoạt động theo chính sách ứng dụng. |
| Request deadline | Tổng thời gian từ lúc bắt đầu đến khi kết quả không còn được chấp nhận | Một API request có ngân sách 2 giây cho kết nối, gửi, xử lý và nhận phản hồi. |

Một read timeout 2 giây thường giới hạn thời gian chờ trong một lần đọc. Nếu chương trình đọc từng byte và mỗi byte tới cách nhau 1,9 giây, tổng thời gian có thể kéo dài rất lâu dù không lần đọc nào vượt timeout. Request deadline giải quyết vấn đề này bằng một mốc kết thúc chung.

Ví dụ, một request có ngân sách 1 giây:

- Thiết lập kết nối dùng 150 ms.
- Gửi yêu cầu dùng 100 ms.
- Chờ máy chủ xử lý và phản hồi dùng 600 ms.
- Còn 150 ms cho các bước cuối và cleanup.

Nếu mỗi bước tự bắt đầu một timeout 1 giây mới, tổng thời gian có thể vượt xa yêu cầu ban đầu. Hãy truyền cùng deadline hoặc thời gian còn lại qua mọi bước.

## 2. Dùng đồng hồ monotonic và deadline tổng thể

Đồng hồ lịch có thể thay đổi do đồng bộ thời gian, chỉnh giờ hoặc cập nhật múi giờ. Đo thời gian trôi qua nên dùng đồng hồ monotonic, chẳng hạn hàm time.monotonic() trong Python.

Công thức:

\[
\text{remaining} = \text{deadline} - \text{monotonic\_now}
\]

Trước mỗi thao tác có thể chặn, tính lại thời gian còn lại. Nếu giá trị bằng hoặc nhỏ hơn 0, request đã hết hạn.

Ví dụ Python dùng socket TCP:

~~~python
import socket
import time

def remaining(deadline):
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise TimeoutError("Request deadline exceeded")
    return seconds

def recv_exact(sock, size, deadline):
    chunks = []
    received = 0

    while received < size:
        sock.settimeout(remaining(deadline))
        chunk = sock.recv(size - received)

        if not chunk:
            raise ConnectionError("Peer closed before frame was complete")

        chunks.append(chunk)
        received += len(chunk)

    return b"".join(chunks)

def request_status(host, port):
    deadline = time.monotonic() + 2.0
    sock = None

    try:
        sock = socket.create_connection(
            (host, port),
            timeout=remaining(deadline)
        )

        sock.settimeout(remaining(deadline))
        sock.sendall(b"STATUS?")

        # Ví dụ giao thức phản hồi: 4 byte độ dài, sau đó là payload.
        header = recv_exact(sock, 4, deadline)
        payload_size = int.from_bytes(header, "big")

        if payload_size > 1024 * 1024:
            raise ValueError("Response frame is too large")

        return recv_exact(sock, payload_size, deadline)

    finally:
        if sock is not None:
            sock.close()
~~~

Trong ví dụ, deadline được tạo một lần trước khi kết nối. Mỗi thao tác đọc và ghi sử dụng phần ngân sách còn lại. recv_exact() xử lý việc TCP trả về ít byte hơn số byte cần đọc; nó cũng báo lỗi nếu peer đóng luồng trước khi frame hoàn chỉnh.

Ví dụ giả định giao thức phản hồi có header độ dài 4 byte. Ứng dụng thực tế phải thống nhất framing với server, xác thực dữ liệu, giới hạn kích thước frame và xác định chính sách khi response đến muộn.

socket.create_connection() nhận timeout cho thao tác kết nối. Sau khi kết nối, settimeout() đặt chế độ timeout cho các thao tác socket tiếp theo. Cần lưu ý sendall() có thể đã gửi một phần dữ liệu trước khi timeout; Python không trả lại số byte đã gửi khi sendall() phát sinh timeout. Vì vậy, ứng dụng không thể mặc định rằng server chưa nhận request.

## 3. Phân biệt timeout với EOF và lỗi kết nối

Timeout và EOF mang ý nghĩa khác nhau:

- **Timeout:** trong khoảng thời gian cho phép, thao tác chưa tiến triển theo yêu cầu.
- **EOF trên TCP:** recv() trả về b""; peer đã đóng hướng gửi và không còn byte nào để đọc.
- **Connection reset:** peer hoặc thiết bị mạng đã reset kết nối; thao tác I/O có thể báo lỗi.
- **Broken pipe:** ứng dụng ghi vào kết nối mà phía bên kia không còn nhận dữ liệu; hệ điều hành có thể báo lỗi.
- **Application error:** TCP hoạt động bình thường nhưng giao thức hoặc nghiệp vụ trả về lỗi.

Ví dụ, recv() timeout không có nghĩa peer đã đóng kết nối. Socket có thể vẫn sử dụng được sau timeout, tùy trạng thái giao thức và chính sách ứng dụng. Nhưng nếu ứng dụng đã đọc một phần frame rồi quyết định bỏ request, nó phải giữ phần dữ liệu đó đúng cách hoặc đóng kết nối để tránh nhầm byte của frame cũ với request tiếp theo.

Với giao thức request/response đơn giản, khi timeout xảy ra giữa một frame, cách an toàn thường là hủy request và đóng connection nếu không có cơ chế đồng bộ lại luồng. Nếu kết nối được tái sử dụng, parser phải giữ chính xác trạng thái frame dang dở và tiếp tục từ byte đã nhận.

## 4. Hủy thao tác đồng bộ

Trong chương trình đồng bộ, cách đơn giản để giới hạn thời gian chờ là đặt timeout cho socket và kiểm tra deadline trước từng bước. Khi timeout xảy ra, ứng dụng xử lý lỗi và đi qua khối finally để đóng socket.

Ví dụ:

~~~python
import socket

def fetch_one(host, port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(3.0)

    try:
        sock.connect((host, port))
        sock.sendall(b"PING")
        return sock.recv(1024)
    except socket.timeout:
        # Ghi nhận timeout và để caller quyết định trạng thái nghiệp vụ.
        raise
    finally:
        sock.close()
~~~

Dùng with cũng giúp đóng socket ngay khi thoát khỏi phạm vi:

~~~python
import socket

with socket.create_connection(("192.0.2.10", 9000), timeout=3.0) as sock:
    sock.sendall(b"PING")
    response = sock.recv(1024)
~~~

Context manager đóng socket khi khối with kết thúc, kể cả khi có exception. Trong ứng dụng lớn, cần xác định rõ thành phần nào sở hữu socket để tránh hai nơi cùng đóng hoặc một nơi đóng khi nơi khác vẫn đang sử dụng.

### Hủy công việc chạy trong thread

Một thread Python đang chặn trong recv() không có API chung để bị thread khác cưỡng bức dừng an toàn. Một số hệ điều hành có thể làm I/O thức dậy khi socket bị đóng từ thread khác, nhưng hành vi phụ thuộc nền tảng và không nên coi là cơ chế portable.

Các lựa chọn thường dùng:

- Đặt timeout ngắn hoặc hữu hạn, rồi kiểm tra cancellation flag giữa các lần chờ.
- Dùng non-blocking socket và selector; gửi tín hiệu đánh thức qua socketpair hoặc cơ chế wakeup riêng.
- Thiết kế thread sở hữu socket và tự đóng nó khi nhận yêu cầu dừng.
- Dùng hàng đợi công việc có sentinel để báo worker kết thúc sau khi hoàn thành hoặc hủy công việc đang chờ.

Không nên kết thúc thread bằng cách cưỡng bức dừng tùy tiện. Thread có thể đang giữ khóa, cập nhật dữ liệu hoặc ở giữa một thao tác không thể rollback.

## 5. Hủy tác vụ bất đồng bộ

Trong asyncio, Task.cancel() yêu cầu hủy task. Việc hủy thường được truyền vào task tại một điểm await; coroutine có thể thực hiện cleanup trong finally rồi để CancelledError tiếp tục lan truyền.

asyncio.timeout() (Python 3.11 trở lên) giới hạn thời gian của một khối bất đồng bộ. Ví dụ:

~~~python
import asyncio

async def fetch_status(host, port):
    writer = None

    try:
        async with asyncio.timeout(2.0):
            reader, writer = await asyncio.open_connection(host, port)

            writer.write(b"STATUS?")
            await writer.drain()

            # Ví dụ giao thức phản hồi có header độ dài 4 byte.
            header = await reader.readexactly(4)
            size = int.from_bytes(header, "big")

            if size > 1024 * 1024:
                raise ValueError("Response frame is too large")

            return await reader.readexactly(size)

    finally:
        if writer is not None:
            writer.close()
            try:
                async with asyncio.timeout(1.0):
                    await writer.wait_closed()
            except (TimeoutError, OSError):
                # Cleanup có giới hạn; lỗi đóng được xử lý theo chính sách ứng dụng.
                pass

async def main():
    try:
        response = await fetch_status("192.0.2.10", 9000)
        print(response)
    except TimeoutError:
        print("Request deadline exceeded")
    except asyncio.CancelledError:
        # Nếu main bị hủy, giữ ngữ nghĩa cancellation.
        raise

asyncio.run(main())
~~~

writer.close() yêu cầu đóng stream; await writer.wait_closed() chờ quá trình đóng hoàn tất theo API. Cleanup có timeout riêng để không làm task bị giữ vô hạn khi đóng. Trong ứng dụng thực tế, cần quyết định cách ghi log lỗi cleanup và không được nuốt CancelledError của tác vụ chính.

Nếu task bị hủy, không phải lúc nào thao tác phía server cũng dừng. Request có thể đã được gửi và server vẫn tiếp tục xử lý. Khi nghiệp vụ cần bảo đảm, hãy dùng request ID, idempotency hoặc API hủy riêng ở tầng ứng dụng.

Không nên bắt mọi exception rồi trả về kết quả thành công giả. Hãy phân biệt TimeoutError, lỗi I/O và CancelledError để caller biết công việc kết thúc vì lý do gì.

## 6. Đóng TCP: close(), shutdown() và FIN

TCP hỗ trợ đóng kết nối có trình tự. Một bên có thể thông báo rằng nó không còn gửi dữ liệu bằng cách đóng hướng gửi. Peer vẫn có thể gửi dữ liệu theo hướng ngược lại cho đến khi hướng đó cũng được đóng.

### close()

close() giải phóng socket handle/file descriptor ở tiến trình hiện tại. Với kết nối TCP thông thường, hệ điều hành thực hiện quy trình đóng TCP phù hợp và có thể gửi FIN khi không còn dữ liệu cần gửi theo chính sách của stack. Nhưng close() không phải bằng chứng peer đã đọc hoặc xử lý mọi byte.

Nếu nhiều nơi cùng giữ tham chiếu tới socket hoặc file descriptor đã được duplicate, đóng một tham chiếu không nhất thiết giải phóng hoàn toàn socket bên dưới. Cần quản lý quyền sở hữu rõ ràng.

### shutdown()

shutdown() điều khiển một hoặc cả hai hướng truyền:

- SHUT_WR: ngừng gửi thêm byte. TCP thực hiện đóng hướng gửi; peer có thể nhận EOF sau khi đọc hết dữ liệu đã gửi.
- SHUT_RD: ngừng nhận dữ liệu ở phía cục bộ; hành vi chi tiết phụ thuộc nền tảng.
- SHUT_RDWR: ngừng cả hai hướng.

Một mẫu đóng graceful thường là:

1. Gửi thông điệp cuối cùng nếu giao thức yêu cầu.
2. Gọi shutdown(SHUT_WR) để thông báo không gửi thêm byte.
3. Tiếp tục đọc phản hồi hoặc dữ liệu còn lại theo giao thức.
4. Khi nhận EOF hoặc hoàn tất quy trình đóng, gọi close().

Ví dụ:

~~~python
import socket

sock = socket.create_connection(("192.0.2.10", 9000), timeout=3.0)

try:
    sock.sendall(b"GOODBYE")
    sock.shutdown(socket.SHUT_WR)

    # Đọc cho đến EOF hoặc đến khi giao thức báo kết thúc.
    while True:
        data = sock.recv(4096)
        if not data:
            break
        process(data)
finally:
    sock.close()
~~~

Đây chỉ là ví dụ minh họa. Không phải giao thức nào cũng yêu cầu đọc đến EOF; một số giao thức có frame đóng hoặc phản hồi kết thúc riêng. Hãy tuân thủ quy tắc đóng của giao thức ứng dụng.

### Đóng abortive và RST

Trong một số hệ điều hành, cấu hình SO_LINGER với thời gian chờ bằng 0 có thể khiến socket đóng theo kiểu abortive và gửi TCP RST thay vì hoàn tất quy trình FIN thông thường. Đây là hành vi phụ thuộc hệ điều hành và cấu hình socket.

RST có thể khiến peer nhận lỗi ngay và loại bỏ dữ liệu chưa được xử lý trong kết nối. Chỉ dùng đóng abortive khi ứng dụng thực sự muốn hủy kết nối ở mức TCP và hiểu rõ tác động. Không dùng nó như cách mặc định để đóng mọi socket.

## 7. Đóng socket không đồng nghĩa hủy yêu cầu từ xa

Giả sử client gửi yêu cầu tạo tài khoản, sau đó timeout và đóng TCP socket. Có thể xảy ra các trường hợp:

- Request chưa rời máy client.
- Một phần request đã được gửi nhưng server chưa nhận đủ frame.
- Server đã nhận đủ request và đang xử lý.
- Server đã commit thay đổi nhưng response chưa được gửi.
- Server đã gửi response nhưng client không nhận được trước deadline.

Đóng socket chỉ quản lý tài nguyên và trạng thái kết nối cục bộ. Nó không thể rollback một transaction đã commit ở server và không thể thu hồi byte mà peer đã nhận.

Với thao tác có tác động, hãy thiết kế giao thức ứng dụng để có thể tra cứu kết quả hoặc gửi lại an toàn:

- Gắn request ID duy nhất cho thao tác logic.
- Giữ nguyên ID khi retry cùng thao tác.
- Dùng idempotency key hoặc ràng buộc duy nhất ở server.
- Phân biệt trạng thái FAILED với UNKNOWN khi không biết server đã commit hay chưa.
- Nếu cần hủy nghiệp vụ, định nghĩa một lệnh cancel riêng và quy tắc xử lý race giữa cancel và commit.

Lệnh cancel ở tầng ứng dụng cũng không thể luôn đảo ngược tác động đã hoàn tất. Server cần trả trạng thái rõ ràng như CANCELLED, TOO_LATE hoặc COMPLETED.

## 8. Quản lý nhiều tài nguyên theo quyền sở hữu

Một thao tác mạng thường dùng nhiều tài nguyên: socket, selector, timer, task, buffer, file và đôi khi cả thread. Mỗi tài nguyên cần một chủ sở hữu chịu trách nhiệm đóng hoặc giải phóng.

Một thứ tự cleanup thường gặp:

1. Ngừng nhận công việc mới cho request hoặc connection.
2. Đánh dấu task/session đang dừng và ngăn callback mới sử dụng tài nguyên.
3. Hủy task con hoặc chờ chúng kết thúc theo deadline cleanup.
4. Thực hiện shutdown theo giao thức nếu cần.
5. Đóng socket và unregister khỏi selector.
6. Giải phóng buffer, timer, file và các handle liên quan.
7. Ghi nhận kết quả đóng và lỗi cleanup để chẩn đoán.

Không nên đóng selector trước khi đã unregister hoặc đóng các socket mà event loop còn quản lý. Không nên giải phóng buffer trong khi task khác vẫn đang tham chiếu. Nếu một socket được chia sẻ giữa nhiều task, cần đồng bộ quyền sở hữu và quy tắc shutdown.

Trong server, listener socket và mỗi accepted client socket là các tài nguyên khác nhau. Đóng listener ngừng nhận kết nối mới nhưng không tự động đóng mọi client connection đã accept. Server cần theo dõi và đóng từng connection khi shutdown.

## 9. Ví dụ server shutdown có giới hạn thời gian

Khi server dừng, không nên chờ tất cả client mãi mãi. Một quy trình shutdown thường có hai giai đoạn: ngừng nhận kết nối mới, rồi cho các kết nối hiện tại một khoảng thời gian để hoàn tất và đóng.

Mã giả:

~~~text
shutdown_server(deadline):
    stop_accepting_new_connections()
    mark_server_as_draining()

    for each active_connection:
        notify_application_to_finish_or_cancel()

    while active_connections_exist() and now() < deadline:
        wait_for_connections_to_finish()

    for each remaining_connection:
        cancel_pending_tasks()
        close_socket()

    close_listener()
    release_event_loop_resources()
~~~

Deadline shutdown cần được truyền xuống từng connection. Nếu hết thời gian, server phải quyết định kết nối còn lại được đóng theo cách nào và ghi nhận những request có kết quả chưa rõ. Không nên tuyên bố mọi thao tác đã bị hủy chỉ vì tiến trình server bắt đầu shutdown.

## 10. Chẩn đoán timeout và đóng kết nối

Khi một thao tác timeout hoặc socket đóng bất ngờ, hãy đối chiếu log ứng dụng với trạng thái TCP.

Có thể bắt gói bằng tcpdump:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -w tcp-lifecycle.pcap \
  'host 192.0.2.10 and tcp port 9000'
~~~

Các Wireshark display filter hữu ích:

| Filter | Dấu hiệu |
|---|---|
| tcp.flags.fin == 1 | FIN: một phía bắt đầu đóng hướng gửi. |
| tcp.flags.reset == 1 | RST: kết nối bị reset. |
| tcp.analysis.retransmission | Segment bị nhận diện là truyền lại. |
| tcp.analysis.zero_window | Peer quảng bá receive window bằng 0. |
| tcp.analysis.window_update | Peer cập nhật receive window. |
| tcp.stream == 0 | Giới hạn vào một TCP stream; thay chỉ số theo stream cần kiểm tra. |

Quy trình điều tra:

1. Ghi timestamp monotonic và request ID ở log ứng dụng để liên kết các bước của cùng một request.
2. Phân biệt connect timeout, read timeout, write timeout và request deadline.
3. Xác định request đã được gửi bao nhiêu byte và response đã được nhận bao nhiêu byte.
4. Kiểm tra FIN hoặc RST để biết kết nối đóng graceful hay bị reset.
5. Tìm retransmission, duplicate ACK và zero window để xác định dấu hiệu mất gói hoặc bên nhận không đọc dữ liệu.
6. Đối chiếu log server và trạng thái transaction để xác định request đã được xử lý hay kết quả còn chưa rõ.
7. Kiểm tra socket, task, selector và file descriptor còn mở sau khi request kết thúc hay không.

Một bản capture ở client không thể chứng minh server chưa commit dữ liệu. Nếu cần xác định kết quả nghiệp vụ, phải kiểm tra log hoặc trạng thái ở server. Khi có thể, bắt gói ở cả hai đầu để xác định FIN, RST hoặc ACK bị mất ở đoạn nào.

## 11. Những nhầm lẫn thường gặp

- **Read timeout nghĩa là TCP connection đã chết.** Sai; thao tác đọc đã hết thời gian chờ, còn trạng thái kết nối cần được đánh giá riêng.
- **Mỗi lần đọc có timeout nên tổng request cũng có timeout.** Sai; nhiều lần đọc có thể kéo dài vượt ngân sách nếu timeout được đặt lại sau mỗi lần.
- **Hủy client task đồng nghĩa server dừng xử lý request.** Sai; server có thể đã nhận và tiếp tục thực hiện.
- **close() bảo đảm peer đã nhận hết dữ liệu.** Sai; close quản lý socket cục bộ, không phải xác nhận nghiệp vụ.
- **shutdown(SHUT_WR) đóng cả hai chiều.** Sai; nó đóng hướng gửi của socket cục bộ, hướng nhận vẫn có thể tiếp tục.
- **RST là cách đóng graceful.** Sai; RST reset kết nối và có thể làm mất dữ liệu chưa được xử lý.
- **Đóng listener sẽ đóng tất cả client socket.** Sai; các accepted connection cần được quản lý riêng.
- **Bắt mọi exception và bỏ qua để cleanup là đủ.** Sai; cần giữ lại thông tin lỗi và không nuốt cancellation hoặc lỗi nghiệp vụ.

## Kết luận

Timeout giới hạn thời gian ứng dụng chờ, cancellation yêu cầu công việc dừng, còn shutdown và close quản lý vòng đời socket. Hãy dùng deadline tổng thể dựa trên đồng hồ monotonic, xử lý partial I/O và kết quả chưa rõ, thực hiện cleanup trong finally hoặc context manager, và đóng kết nối theo quy tắc giao thức. Đặc biệt, đóng socket không thể thu hồi dữ liệu đã tới server hoặc hủy một transaction đã commit; thao tác nghiệp vụ cần request ID, idempotency và cơ chế tra cứu hoặc hủy riêng khi cần.
