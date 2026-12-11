# Timeout nhận và tổ chức vòng lặp xử lý

UDP nhận dữ liệu theo từng datagram. Ứng dụng thường cần chờ datagram tiếp theo, nhưng không thể chờ vô hạn: chương trình có thể cần kiểm tra lệnh dừng, cập nhật trạng thái, gửi heartbeat hoặc thực hiện công việc định kỳ. **Receive timeout** giới hạn thời gian một lần chờ dữ liệu. Khi hết thời gian mà chưa có datagram, socket API báo timeout để vòng lặp tiếp tục xử lý.

Timeout không có nghĩa datagram đã mất, peer đã ngắt kết nối hay socket đã hỏng. Nó chỉ cho biết trong khoảng chờ đó không có datagram phù hợp được giao cho lời gọi nhận. UDP không có trạng thái kết nối và không tự retransmit; nếu ứng dụng cần phát hiện một thông điệp mong đợi bị thiếu, phải dùng sequence number, deadline hoặc ACK ở tầng ứng dụng.

Sau bài học, bạn có thể:

- Đặt và xử lý receive timeout cho UDP socket.
- Tổ chức vòng lặp nhận liên tục mà không busy-wait.
- Phân biệt idle timeout, deadline của request và timeout của một lần `recvfrom()`.
- Dùng `time.monotonic()` để đo thời gian và quản lý deadline.
- Chọn giữa blocking timeout, non-blocking I/O và `selectors` khi quản lý nhiều socket.
- Giữ vòng lặp nhận phản hồi nhanh bằng bounded queue và worker.
- Xử lý datagram rỗng, lỗi socket, truncation và shutdown an toàn.
- Theo dõi timeout, packet rate, sequence gap và queue drop khi vận hành.

## 1. Receive timeout giải quyết vấn đề gì?

Một UDP server thường gọi `recvfrom()` để chờ datagram. Với socket blocking mặc định, lời gọi có thể chờ cho đến khi có dữ liệu hoặc xảy ra lỗi. Nếu chương trình cần dừng theo yêu cầu, kiểm tra trạng thái thiết bị hoặc thực hiện công việc định kỳ, chờ vô hạn có thể làm luồng xử lý không có cơ hội chạy phần việc khác.

Đặt receive timeout giúp lời gọi nhận trả quyền điều khiển sau một khoảng thời gian xác định. Ứng dụng có thể:

- Kiểm tra cờ shutdown hoặc trạng thái service.
- Gửi heartbeat hoặc cập nhật thống kê.
- Kiểm tra deadline của phiên hoặc tác vụ.
- Thực hiện công việc định kỳ.
- Tiếp tục chờ datagram tiếp theo.

Timeout không tự tạo ACK, không yêu cầu sender gửi lại và không chứng minh packet bị mất. Nó chỉ là giới hạn thời gian chờ do ứng dụng đặt trên thao tác nhận.

## 2. Đặt timeout bằng socket.settimeout()

Trong Python, `socket.settimeout(seconds)` đặt chế độ timeout cho các thao tác blocking trên socket. Nếu không có dữ liệu trước khi hết khoảng chờ, thao tác nhận ném `socket.timeout` (trong các phiên bản Python hiện đại, lớp này tương thích với `TimeoutError`).

Ví dụ:

```python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 9000))
sock.settimeout(2.0)

try:
    data, peer = sock.recvfrom(65535)
    print("received", len(data), "bytes from", peer)
except socket.timeout:
    print("no datagram arrived within 2 seconds")
finally:
    sock.close()
```

Giá trị timeout tính bằng giây và có thể là số thực. Giá trị dương bật chế độ timeout; `None` đưa socket về blocking vô hạn; `0.0` đặt socket ở chế độ non-blocking. Không dùng `0.0` nếu vòng lặp không có cơ chế chờ readiness, vì chương trình có thể quay liên tục và tiêu thụ CPU.

Buffer `65535` trong ví dụ là vùng nhận lớn để minh họa; ứng dụng thực tế nên chọn kích thước theo giới hạn datagram của giao thức và kiểm tra truncation khi cần. Kích thước UDP payload tối đa thực tế còn phụ thuộc IP version và header; không phải mọi hệ điều hành đều cho phép datagram có toàn bộ 65.535 byte payload.

## 3. Tổ chức vòng lặp nhận cơ bản

Vòng lặp UDP thường chạy cho đến khi ứng dụng yêu cầu dừng. Khi receive timeout xảy ra, chương trình xử lý công việc định kỳ rồi tiếp tục chờ:

```python
import socket
import time

MAX_DATAGRAM = 4096
RECEIVE_TIMEOUT = 1.0

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 9000))
sock.settimeout(RECEIVE_TIMEOUT)

running = True
last_report = time.monotonic()

try:
    while running:
        try:
            data, peer = sock.recvfrom(MAX_DATAGRAM)
        except socket.timeout:
            # Không có datagram trong khoảng chờ; vòng lặp vẫn hoạt động.
            check_shutdown_request()
            emit_periodic_metrics()
            continue

        # Một datagram đã đến; xử lý nhanh hoặc chuyển vào queue.
        handle_datagram(data, peer)

        now = time.monotonic()
        if now - last_report >= 10.0:
            emit_periodic_metrics()
            last_report = now
finally:
    sock.close()
```

Các hàm `check_shutdown_request()`, `emit_periodic_metrics()` và `handle_datagram()` là placeholder cho logic ứng dụng. Trong service thực tế, nên dùng cơ chế shutdown có đồng bộ và bảo đảm việc ghi metric không làm chậm vòng lặp nhận.

Không nên coi timeout là lỗi cần log ở mức ERROR mỗi lần. Nếu timeout một giây được dùng để kiểm tra trạng thái, việc nó xảy ra thường xuyên là hành vi bình thường. Ghi metric hoặc log định kỳ sẽ hữu ích hơn ghi một dòng cho từng lần timeout.

## 4. Timeout của một lần nhận khác deadline tổng thể

`settimeout(1.0)` giới hạn mỗi thao tác blocking. Nếu vòng lặp nhận một datagram, xử lý xong rồi gọi `recvfrom()` lại, lần chờ mới có thể có thêm một giây. Vì vậy, một request hoặc phiên có thể kéo dài lâu hơn nhiều so với giá trị timeout.

Phân biệt ba khái niệm:

- **Receive/idle timeout:** khoảng thời gian tối đa một lần nhận chờ datagram tiếp theo.
- **Request deadline:** thời điểm cuối cùng mà một thao tác nghiệp vụ phải hoàn tất, bao gồm nhận, xử lý và phản hồi.
- **Session lifetime:** thời gian tối đa một phiên hoặc trạng thái ứng dụng được duy trì.

Ví dụ, mỗi lần nhận có idle timeout 2 giây. Peer gửi một datagram sau mỗi 1,9 giây thì socket không bao giờ timeout, dù phiên có thể đã tồn tại hàng giờ. Nếu phiên chỉ được phép sống 30 giây, ứng dụng phải có session deadline riêng.

## 5. Dùng monotonic clock để tính deadline

Không nên dùng đồng hồ lịch như `time.time()` để đo khoảng thời gian vì đồng hồ hệ thống có thể được đồng bộ hoặc điều chỉnh. `time.monotonic()` phù hợp để đo thời lượng và tính deadline trong một tiến trình.

Một deadline được tạo một lần:

\[
deadline = monotonic\_now + allowed\_duration
\]

Trước mỗi bước, tính thời gian còn lại:

\[
remaining = deadline - monotonic\_now
\]

Nếu `remaining <= 0`, thao tác đã hết ngân sách. Nếu còn thời gian, đặt timeout cho lần chờ tiếp theo bằng giá trị còn lại, không cấp lại toàn bộ thời gian ban đầu.

Ví dụ chờ một datagram trước deadline:

```python
import socket
import time


def receive_before(sock, deadline, max_datagram=4096):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("request deadline exceeded")

    previous_timeout = sock.gettimeout()
    try:
        sock.settimeout(remaining)
        return sock.recvfrom(max_datagram)
    finally:
        sock.settimeout(previous_timeout)


deadline = time.monotonic() + 5.0
try:
    data, peer = receive_before(sock, deadline)
except socket.timeout as exc:
    raise TimeoutError("no datagram before request deadline") from exc
```

Hàm này giới hạn một lần chờ đến deadline. Nếu request gồm nhiều datagram hoặc nhiều bước, truyền cùng một deadline qua tất cả bước và luôn tính lại `remaining`. Không tạo deadline mới sau mỗi packet nếu mục tiêu là giới hạn tổng thời gian.

Trong ứng dụng nhiều thread, không nên để nhiều thread cùng thay đổi timeout của một socket. Hãy để một thành phần sở hữu socket và điều phối các thao tác nhận/gửi, hoặc dùng event loop/selector.

## 6. Datagram rỗng không phải EOF

UDP có thể mang payload dài 0 byte. Vì vậy:

```python
data, peer = sock.recvfrom(4096)
if data == b"":
    print("received an empty UDP datagram from", peer)
```

Đây là một datagram hợp lệ. Nó không có nghĩa peer đã đóng socket. UDP không có kết nối và không có EOF theo nghĩa TCP stream.

Với TCP, `recv()` trả `b""` khi peer đóng hướng gửi một cách có trật tự và byte stream đã cạn. Không áp dụng cách kiểm tra EOF của TCP cho UDP. Nếu giao thức UDP không cho phép payload rỗng, ứng dụng có thể từ chối nó như lỗi định dạng, nhưng vẫn phải phân biệt với timeout.

## 7. Timeout không chứng minh packet đã mất

Khi `recvfrom()` timeout, có nhiều khả năng:

- Sender chưa gửi datagram trong khoảng chờ.
- Sender đã gửi nhưng packet mất trên đường truyền.
- Packet đến sau khi timeout đã kết thúc.
- Firewall, NAT hoặc thiết bị mạng loại bỏ packet.
- Packet đến host nhưng bị drop trước socket queue.
- Packet được giao cho socket khác do bind/port/interface không như dự kiến.
- Ứng dụng đang xử lý datagram trước đó và chưa quay lại receive loop.

UDP không có ACK hoặc sequence number ở header UDP. Nếu ứng dụng phải biết một thông điệp mong đợi đã mất, cần thêm sequence number hoặc request ID vào payload, định nghĩa thời hạn chờ và quyết định retry/skip.

Không nên retransmit vô hạn ngay khi một lần receive timeout. Nếu sender và receiver cùng retry quá nhanh, tải có thể tăng khi mạng đang congestion. Dùng giới hạn số lần thử, exponential backoff, jitter và deadline tổng thể khi giao thức yêu cầu retry.

## 8. Phân biệt timeout, socket error và packet truncation

Các tình huống này cần được xử lý riêng:

| Kết quả | Ý nghĩa | Hành động |
|---|---|---|
| `socket.timeout` | Không có datagram phù hợp trong khoảng chờ | Kiểm tra deadline, tiếp tục vòng lặp hoặc xử lý timeout nghiệp vụ |
| `OSError` | Lỗi hệ điều hành/socket như network unreachable hoặc socket đóng | Ghi nhận errno, phân loại lỗi và quyết định dừng/retry |
| `data == b""` từ UDP | Nhận được datagram payload rỗng | Xử lý theo giao thức ứng dụng |
| `MSG_TRUNC` khi dùng `recvmsg()` | Buffer nhận không đủ chứa toàn bộ datagram | Tăng buffer hoặc từ chối datagram bị cắt |
| Không có packet trong capture | Packet có thể chưa đến điểm capture | Kiểm tra sender, route và điểm bắt gói |
| Có packet trong capture nhưng app không ghi nhận | Drop trong host, sai socket hoặc app đọc chậm | Kiểm tra socket queue, counters và receive loop |

Không bắt mọi exception rồi bỏ qua. Nếu có lỗi socket thực sự, vòng lặp có thể lặp vô hạn trong trạng thái lỗi hoặc che giấu sự cố. Chỉ xử lý timeout như trường hợp bình thường; phân loại `OSError` theo errno và chính sách service.

## 9. Xử lý nhanh trong receive loop

Vòng lặp nhận nên làm ít việc trước khi quay lại socket. Nếu xử lý datagram gồm truy vấn database, ghi file, giải mã nặng hoặc gọi API bên ngoài, thời gian xử lý có thể khiến socket queue đầy.

Một mẫu thường dùng:

1. Nhận datagram.
2. Kiểm tra độ dài và header tối thiểu.
3. Gắn timestamp/sequence metadata cần thiết.
4. Đưa công việc vào queue có giới hạn.
5. Worker xử lý nội dung.
6. Nếu queue đầy, áp dụng drop policy hoặc feedback theo loại dữ liệu.

Queue cần có giới hạn. Queue vô hạn chỉ chuyển tình trạng quá tải từ kernel receive buffer sang RAM của tiến trình.

Ví dụ:

```python
import queue
import socket

MAX_DATAGRAM = 4096
work_queue = queue.Queue(maxsize=2048)


def receive_loop(sock):
    while service_is_running():
        try:
            data, peer = sock.recvfrom(MAX_DATAGRAM)
        except socket.timeout:
            check_shutdown_request()
            continue
        except OSError as exc:
            if not service_is_running():
                break
            record_socket_error(exc)
            continue

        try:
            work_queue.put_nowait((data, peer))
        except queue.Full:
            increment_application_drop_counter()
```

Đây là cấu trúc minh họa; `service_is_running()`, `record_socket_error()` và metric cần được triển khai phù hợp. Nếu socket đã hỏng lâu dài, không nên `continue` vô hạn: cần phân loại lỗi không thể phục hồi và thoát hoặc tạo lại socket theo chính sách.

## 10. Bounded batch processing

Khi packet rate cao, một receive loop có thể xử lý nhiều datagram liên tiếp trước khi chạy công việc định kỳ. Tuy nhiên, nếu xử lý vô hạn đến khi socket queue rỗng, các socket khác hoặc tác vụ điều khiển có thể bị đói CPU.

Có thể giới hạn số datagram xử lý trong một batch:

```python
MAX_BATCH = 64

def drain_ready_datagrams(sock):
    processed = 0
    while processed < MAX_BATCH:
        try:
            data, peer = sock.recvfrom(4096)
        except BlockingIOError:
            break

        enqueue_or_process(data, peer)
        processed += 1

    return processed
```

Hàm này giả định socket đã được đặt non-blocking và chỉ được gọi khi socket sẵn sàng đọc. Giới hạn batch giúp vòng lặp trả quyền điều khiển sau tối đa 64 datagram. Chọn batch size bằng cách đo throughput, latency và fairness giữa các socket.

## 11. Quản lý nhiều socket bằng selectors

Nếu service phải nhận từ nhiều UDP socket hoặc nhiều giao diện, tạo một thread blocking cho mỗi socket có thể không cần thiết. Python `selectors` cung cấp abstraction trên các cơ chế readiness của hệ điều hành.

Ví dụ:

```python
import selectors
import socket

selector = selectors.DefaultSelector()

sock_a = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock_a.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock_a.bind(("0.0.0.0", 9000))
sock_a.setblocking(False)

sock_b = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock_b.bind(("0.0.0.0", 9001))
sock_b.setblocking(False)

selector.register(sock_a, selectors.EVENT_READ, data="sensor-a")
selector.register(sock_b, selectors.EVENT_READ, data="sensor-b")

try:
    while service_is_running():
        for key, mask in selector.select(timeout=1.0):
            sock = key.fileobj
            for _ in range(64):
                try:
                    data, peer = sock.recvfrom(4096)
                except BlockingIOError:
                    break
                handle_datagram(key.data, data, peer)
finally:
    selector.close()
    sock_a.close()
    sock_b.close()
```

`selector.select(timeout=1.0)` chờ tối đa một giây để có socket sẵn sàng. Nếu không có sự kiện, nó trả danh sách rỗng; đây là timeout của selector, không phải lỗi UDP. Sau khi socket báo readable, vòng lặp đọc tối đa 64 datagram rồi nhường quyền điều khiển.

Khi dùng selector, socket phải non-blocking để lần đọc không làm event loop bị treo nếu trạng thái readiness thay đổi. Một socket có thể được đăng ký với selector và gắn metadata qua `data` để biết nguồn logic.

## 12. Timeout trong asyncio

Với `asyncio`, UDP thường được xử lý qua `DatagramProtocol` và `DatagramTransport`. Callback `datagram_received()` được gọi khi datagram đến; ứng dụng không cần gọi `recvfrom()` blocking trong callback.

Ví dụ:

```python
import asyncio


class Receiver(asyncio.DatagramProtocol):
    def datagram_received(self, data, addr):
        enqueue_datagram(data, addr)

    def error_received(self, exc):
        record_socket_error(exc)


async def main():
    loop = asyncio.get_running_loop()
    transport, protocol = await loop.create_datagram_endpoint(
        Receiver,
        local_addr=("0.0.0.0", 9000),
    )
    try:
        await run_until_shutdown()
    finally:
        transport.close()


asyncio.run(main())
```

Trong mô hình callback này, không đặt `settimeout()` cho từng datagram. Nếu ứng dụng cần công việc định kỳ, có thể dùng task async với `asyncio.sleep()` hoặc timer của event loop. Nếu cần timeout cho một thao tác bất đồng bộ, dùng `asyncio.wait_for()` hoặc `asyncio.timeout()` tùy phiên bản Python. Timeout của task không tự chứng minh UDP packet bị mất.

## 13. Shutdown an toàn

Một vòng lặp nhận phải có cách dừng rõ ràng. Một số lựa chọn:

- Receive timeout ngắn để vòng lặp định kỳ kiểm tra cờ shutdown.
- Event hoặc cancellation token kết hợp selector/event loop.
- Socket được đóng từ luồng điều khiển, với hành vi đánh thức receiver được xác định theo nền tảng.
- Wakeup socket hoặc pipe riêng cho event loop.

Không nên dựa vào việc gửi một datagram rỗng để dừng receiver trừ khi giao thức định nghĩa rõ đây là control message và đã xác thực nguồn. Datagram rỗng vốn là dữ liệu UDP hợp lệ; nếu dùng nó làm sentinel, phải phân biệt với datagram rỗng thông thường.

Khi shutdown:

1. Ngừng nhận công việc mới.
2. Quyết định xử lý hay bỏ datagram còn trong queue.
3. Hủy hoặc hoàn tất worker theo deadline.
4. Đóng selector và socket đúng thứ tự.
5. Ghi metric cuối cùng và giải phóng tài nguyên.

## 14. Chọn khoảng timeout phù hợp

Timeout quá ngắn làm vòng lặp thức dậy thường xuyên và tăng overhead; timeout quá dài làm chậm phản hồi shutdown hoặc công việc định kỳ nếu không có cơ chế đánh thức khác.

| Mục tiêu | Cách chọn timeout |
|---|---|
| Kiểm tra shutdown đơn giản | Đủ ngắn để đáp ứng thời gian dừng mong muốn, nhưng không thức dậy quá thường xuyên |
| Giao thức có deadline request | Tính `remaining` từ deadline tuyệt đối trước mỗi lần chờ |
| Nhiều socket | Dùng selector timeout để xử lý sự kiện và tác vụ định kỳ |
| Event loop async | Dùng timer/task của event loop, không chặn callback |
| Thiết bị cần heartbeat | Đặt lịch heartbeat độc lập với receive timeout và xử lý jitter mạng |

Không có một giá trị timeout tối ưu cho mọi ứng dụng. Hãy dựa vào latency mục tiêu, RTT, tốc độ datagram, thời gian xử lý và yêu cầu shutdown.

## 15. Đo lường vòng lặp nhận

Các metric hữu ích:

- Datagrams received và bytes received.
- Receive timeout count, theo dõi theo cửa sổ thời gian.
- Socket errors theo errno.
- Datagram rỗng và datagram bị truncate.
- Application queue depth và queue drop.
- Số sequence gap, duplicate và out-of-order nếu protocol có sequence number.
- Thời gian từ lúc nhận đến lúc xử lý xong.
- Packet rate, burst size và CPU của receive thread.

Không nên coi số lần timeout là packet loss. Nếu timeout được đặt 1 giây và hệ thống nhận 10 datagram/giây, timeout count thấp là bình thường. Nếu hệ thống không nhận datagram trong thời gian dài, cần đối chiếu sender, packet capture, socket counters và trạng thái service.

## 16. Chẩn đoán bằng Wireshark và tcpdump

Wireshark có thể xác nhận datagram có đến điểm capture của host hay không. Một số display filter:

```text
udp.port == 9000
udp.length > 8
udp.checksum_bad
ip.flags.mf == 1
```

`udp.length` bao gồm UDP header 8 byte; payload length bằng UDP length trừ 8. Nếu ứng dụng không nhận packet nhưng capture có packet, kiểm tra socket bind, firewall cục bộ, receive queue và tốc độ đọc. Nếu capture cũng không có packet, kiểm tra sender và đường truyền.

Trên Linux:

```bash
# Bắt datagram đến cổng 9000
sudo tcpdump -nn -i any 'udp port 9000' -s 0 -w udp-receive-loop.pcap

# Xem thống kê UDP tổng hợp
netstat -su

# Xem bộ đếm lỗi nhận và buffer
nstat -az | grep -E 'UdpInDatagrams|UdpInErrors|UdpRcvbufErrors|UdpNoPorts'

# Xem socket UDP và hàng đợi/bộ nhớ
ss -u -a -m
```

Capture cho biết packet xuất hiện ở điểm bắt, không cho biết ứng dụng đã xử lý nó. So sánh timestamp capture với log `received_at`, `processed_at`, sequence number và timeout để tìm khoảng chờ.

## 17. Quy trình điều tra khi ứng dụng không nhận datagram

1. **Xác nhận socket:** kiểm tra IP/port bind, address family và interface.
2. **Xác nhận sender:** ghi lại thời điểm gửi, địa chỉ đích, port và sequence number nếu có.
3. **Kiểm tra timeout:** xác định timeout của một lần nhận hay deadline tổng thể đã hết.
4. **Capture ở receiver:** xem datagram có đến giao diện/host không.
5. **Kiểm tra socket queue:** xem `Recv-Q`, receive buffer và bộ đếm `UdpRcvbufErrors`.
6. **Kiểm tra receive loop:** xác định thread có bị block trong xử lý trước đó không.
7. **Kiểm tra truncation:** so sánh UDP payload size với buffer nhận và xem `MSG_TRUNC` nếu API hỗ trợ.
8. **Kiểm tra datagram rỗng:** xác định `b""` là payload hợp lệ hay timeout/EOF bị xử lý nhầm.
9. **Kiểm tra deadline/retry:** bảo đảm timeout không kích hoạt retry vô hạn hoặc retry đồng loạt.
10. **Đo lại:** đối chiếu packet rate, queue depth, sequence gap và processing latency sau thay đổi.

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Timeout xảy ra đều đặn khi không có traffic | Receive timeout hoạt động bình thường | Giữ ở mức INFO/metric, không log ERROR mỗi lần |
| Capture có packet nhưng ứng dụng không ghi nhận | Socket sai, firewall cục bộ, queue drop hoặc app không đọc kịp | Kiểm tra bind, `ss`, UDP counters và receive loop |
| `UdpRcvbufErrors` tăng | Socket receive buffer bị đầy | Tăng tốc đọc, điều chỉnh buffer và xử lý burst |
| Ứng dụng thấy `b""` | UDP datagram payload rỗng | Xử lý theo protocol; không coi là EOF |
| Ứng dụng nhận payload ngắn hơn dự kiến | Buffer nhận nhỏ hoặc protocol framing sai | Dùng buffer phù hợp, kiểm tra `MSG_TRUNC` và length field |
| CPU cao khi không có traffic | Non-blocking loop quay liên tục | Dùng blocking timeout hoặc selector readiness |
| Nhiều datagram bị trễ xử lý | Công việc nặng nằm trong receive loop hoặc queue quá dài | Tách worker, giới hạn queue và đặt drop policy |

## 18. Những nhầm lẫn thường gặp

- **“Receive timeout nghĩa packet đã mất.”** Nó chỉ nói không có datagram được giao trong khoảng chờ; packet có thể chưa gửi hoặc đến muộn.
- **“Timeout đóng UDP socket.”** `socket.timeout` không tự đóng socket; ứng dụng quyết định tiếp tục hay đóng.
- **“Timeout một giây giới hạn toàn bộ phiên trong một giây.”** Nó giới hạn từng thao tác chờ, không phải session lifetime.
- **“Có thể dùng `time.time()` cho mọi deadline.”** Đồng hồ lịch có thể điều chỉnh; dùng monotonic clock để đo thời lượng.
- **“Datagram rỗng là peer đóng.”** UDP cho phép payload dài 0 byte; UDP không có EOF như TCP.
- **“Bắt mọi exception rồi tiếp tục là an toàn.”** Lỗi socket lâu dài có thể làm vòng lặp quay vô hạn và che giấu sự cố.
- **“Non-blocking recv không cần chờ readiness.”** Nếu quay vòng liên tục khi chưa có dữ liệu, CPU sẽ bị lãng phí.
- **“Selector timeout là socket error.”** Selector trả danh sách rỗng khi hết thời gian chờ mà không có socket sẵn sàng.
- **“Xử lý datagram ngay trong receive loop luôn tốt.”** Công việc nặng có thể làm socket queue đầy; dùng queue giới hạn và worker khi cần.
- **“Timeout count là packet loss count.”** Cần sequence number, capture và counters để đo mất datagram.

## 19. Ghi nhớ

Receive timeout giới hạn thời gian một lần chờ UDP datagram. Trong Python, `settimeout()` và `socket.timeout` giúp vòng lặp nhận định kỳ kiểm tra shutdown, deadline và công việc nền. Timeout không chứng minh packet bị mất, peer đã đóng hay socket bị lỗi. UDP datagram rỗng hợp lệ và phải được phân biệt với timeout.

Hãy dùng `time.monotonic()` cho deadline tổng thể, không đặt lại toàn bộ ngân sách sau mỗi lần nhận. Giữ receive loop ngắn, dùng bounded queue và worker khi xử lý nặng; với nhiều socket, cân nhắc `selectors` hoặc asyncio thay vì busy-wait. Khi chẩn đoán, ghép log ứng dụng với Wireshark/tcpdump, socket queue, UDP counters, sequence gap và processing latency để xác định packet chưa đến, bị drop hay chỉ được xử lý chậm.
