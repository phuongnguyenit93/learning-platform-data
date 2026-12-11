# Thread Pool và hàng đợi xử lý có giới hạn

Một TCP/UDP server phải xử lý nhiều sự kiện mạng trong khi vẫn giữ thời gian phản hồi ổn định. Nếu tạo một thread mới cho mọi kết nối hoặc mọi datagram, số thread có thể tăng không kiểm soát, tiêu thụ stack memory, gây tranh chấp CPU và làm hệ thống khó dừng an toàn. Nếu chỉ dùng một thread để xử lý mọi công việc, một client chậm có thể giữ chân server và làm các client khác phải chờ.

**Thread pool** giải quyết bài toán quản lý số worker bằng cách tạo trước một nhóm thread có giới hạn. **Bounded work queue** giới hạn số công việc đang chờ worker xử lý. Khi worker bận và queue đầy, server phải áp dụng một chính sách quá tải rõ ràng: chờ để tạo backpressure, từ chối kết nối, bỏ datagram cũ, gộp trạng thái hoặc trả lỗi phù hợp.

Thread pool và bounded queue không tự làm server nhanh hơn. Chúng giúp giới hạn tài nguyên, kiểm soát lượng công việc đang chờ và giữ hành vi quá tải có thể dự đoán. Muốn chọn kích thước pool/queue đúng, cần đo thời gian xử lý, tốc độ công việc đến, latency mục tiêu và giới hạn bộ nhớ.

Sau bài học, bạn có thể:

- Giải thích thread pool, worker thread, work item và bounded queue.
- Phân biệt số worker đang chạy với số công việc đang chờ.
- Ước lượng worker count và queue capacity dựa trên tải và thời gian chờ mục tiêu.
- Thiết kế producer/consumer có backpressure và xử lý queue đầy.
- Xây dựng TCP server đưa accepted connection vào bounded queue.
- Xây dựng UDP receiver tách nhận datagram khỏi xử lý ứng dụng.
- Chọn chính sách overload phù hợp: block, reject, drop, coalesce hoặc shed load.
- Dừng worker pool có trật tự và giải phóng socket khi có lỗi.
- Theo dõi queue depth, queue wait, worker utilization, rejection và latency.
- Phân biệt giới hạn thread pool với listen backlog, socket buffer và congestion control.

## 1. Vì sao server cần concurrency?

Một server có thể đồng thời nhận dữ liệu từ nhiều client. Mỗi kết nối hoặc datagram có thể cần parse, xác thực, truy vấn dữ liệu, gọi API khác hoặc ghi log. Nếu xử lý một công việc xong mới nhận công việc tiếp theo, thời gian chờ của các client sẽ tăng khi một thao tác chậm.

Ví dụ, một TCP server phục vụ ba client:

```text
Client A ---- request ---->
Client B ---- request ---->  Server
Client C ---- request ---->

Một luồng xử lý tuần tự:
  A xử lý 500 ms -> B chờ -> C chờ

Nhiều worker:
  Worker 1 xử lý A
  Worker 2 xử lý B
  Worker 3 xử lý C
```

Concurrency cho phép nhiều công việc tiến triển đồng thời. Với I/O-bound workload, thread có thể chờ socket, file hoặc dịch vụ khác trong khi worker khác làm việc. Nhưng tạo thread vô hạn không phải cách mở rộng an toàn: mỗi thread tiêu thụ tài nguyên và số lượng quá lớn có thể làm scheduler, bộ nhớ và CPU quá tải.

## 2. Thread pool gồm những thành phần nào?

Một thread pool tối thiểu có ba thành phần:

- **Producer:** nhận yêu cầu từ socket hoặc thành phần khác, rồi tạo work item.
- **Work queue:** lưu các work item đang chờ worker. Bounded queue có dung lượng tối đa xác định.
- **Worker threads:** lấy work item khỏi queue và thực thi. Số worker được giới hạn.

```text
                 Producer
          accept() / recvfrom()
                     |
                     v
          +---------------------+
          | Bounded work queue  |
          | capacity = Q        |
          +---------------------+
             |      |      |
             v      v      v
          Worker  Worker  Worker
             1      2       N
             |      |       |
             +------+-------+
                    |
                    v
             Kết quả / response
```

Khi queue còn chỗ, producer thêm công việc. Worker lấy công việc ra thì một vị trí trong queue được giải phóng. Khi queue đầy, producer không thể tiếp tục thêm mà không áp dụng một chính sách cụ thể.

### Ba con số cần phân biệt

Giả sử server có 8 worker và queue capacity 64:

- Tối đa 8 work item đang được worker thực thi cùng lúc.
- Tối đa 64 work item đang chờ trong queue.
- Tổng số work item đã được pool nhận nhưng chưa hoàn tất có thể lên đến 72.

Queue capacity không phải số worker. Tăng queue không làm tăng tốc độ xử lý; nó chỉ cho phép tích lũy nhiều việc hơn trước khi từ chối hoặc tạo backpressure.

## 3. Vì sao queue phải có giới hạn?

Một queue không giới hạn có thể hấp thụ burst trong thời gian ngắn, nhưng khi tốc độ công việc đến lớn hơn tốc độ worker hoàn thành, queue tăng mãi. Mỗi work item có thể giữ payload, địa chỉ peer, socket, object ứng dụng hoặc tham chiếu đến bộ nhớ khác. Queue lớn vì thế làm tăng memory usage và thời gian chờ.

Ví dụ, một server nhận 2.000 request/giây nhưng chỉ xử lý được 1.200 request/giây. Mỗi giây queue tăng trung bình khoảng 800 request nếu không có giới hạn hoặc cơ chế giảm tải. Sau một khoảng thời gian, server có thể hết bộ nhớ hoặc latency tăng đến mức request hết hạn.

Bounded queue đặt một giới hạn hữu hình cho số công việc chờ. Khi queue đầy, server buộc phải phản ứng thay vì âm thầm tích lũy thêm việc.

Lợi ích:

- Giới hạn bộ nhớ dành cho công việc chờ.
- Giới hạn thời gian chờ do queueing ở mức có thể quản lý tốt hơn.
- Tạo tín hiệu quá tải rõ ràng để metric và log ghi nhận.
- Ngăn producer nhanh làm worker pool bị ngập việc vô hạn.
- Cho phép áp dụng backpressure hoặc load shedding.

Bounded queue không loại bỏ overload. Nó làm overload lộ ra ở một điểm có thể đo và xử lý.

## 4. Producer/consumer và backpressure

Producer tạo work item; consumer (worker) lấy item và xử lý. Backpressure xảy ra khi tốc độ producer phải giảm hoặc chờ vì consumer không theo kịp.

Với `queue.Queue(maxsize=Q)` trong Python:

- `put(item)` chờ khi queue đầy cho đến khi có chỗ hoặc bị ngắt theo cơ chế ứng dụng.
- `put(item, timeout=T)` chờ tối đa T giây rồi ném `queue.Full`.
- `put_nowait(item)` không chờ; nếu đầy, ném `queue.Full` ngay.
- `get()` chờ khi queue rỗng.
- `task_done()` báo một item đã được xử lý xong.
- `join()` chờ cho đến khi mọi item đã được `task_done()`.

```text
Producer nhanh                 Worker chậm
      |                              |
      v                              v
  put(item) ---> [Q1][Q2][Q3] ---> get()
      |             queue            |
      |                              v
      +-- queue đầy             xử lý xong
            |
            +--> block / reject / drop / retry
```

Không gọi `task_done()` khi item chỉ vừa được lấy khỏi queue; hãy gọi sau khi xử lý xong hoặc sau khi đã quyết định loại item. Nếu thiếu `task_done()`, `queue.join()` có thể chờ mãi. Nếu gọi nhiều lần hơn số item đã `get()`, Python báo `ValueError`.

## 5. Chọn chính sách khi queue đầy

Không có một chính sách overload phù hợp cho mọi ứng dụng. Hãy dựa vào ý nghĩa công việc và deadline của dữ liệu.

| Chính sách | Hành vi | Phù hợp khi | Rủi ro |
|---|---|---|---|
| Block producer | Chờ queue có chỗ | Producer có thể chậm lại và không giữ tài nguyên quá lâu | Có thể làm accept/receive loop ngừng phục vụ việc mới |
| Reject mới | Không nhận work item mới, trả lỗi hoặc đóng kết nối | Request mới có thể thử lại sau | Client cần hiểu lỗi và retry có kiểm soát |
| Drop mới | Bỏ datagram mới đến khi queue đầy | Datagram chỉ là telemetry hoặc update có thể bỏ | Có thể bỏ dữ liệu mới quan trọng hơn dữ liệu cũ |
| Drop cũ | Bỏ item đang chờ cũ để dành chỗ cho item mới | Trạng thái mới thay thế trạng thái cũ | Không phù hợp với giao dịch cần xử lý đủ |
| Coalesce | Gộp nhiều update thành trạng thái mới nhất | Nhiều update cùng key chỉ cần giá trị cuối | Cần logic gộp đúng theo semantics |
| Shed load | Loại loại công việc ưu tiên thấp | Có nhiều lớp dịch vụ | Cần phân loại và metric chính xác |

### TCP và UDP cần cách xử lý khác nhau

Với TCP, producer thường là accept loop. Nếu queue đầy, server có thể chờ ngắn để tạo backpressure, hoặc từ chối accepted socket bằng cách đóng nó. Chờ quá lâu trong accept loop khiến server không accept các kết nối mới; backlog của kernel có thể đầy.

Với UDP, producer thường là receive loop. Nếu queue đầy và receiver không đọc tiếp, socket receive buffer có thể đầy và kernel sẽ drop datagram. Ứng dụng có thể chủ động drop datagram mới khi queue đầy để tiếp tục nhận datagram tiếp theo và ghi metric. Không có cách báo lỗi đáng tin cậy đến từng sender trừ khi protocol ứng dụng định nghĩa phản hồi.

## 6. Tính worker count và queue capacity

Worker count và queue capacity nên được chọn từ số liệu, không chỉ dựa trên số kết nối tối đa.

### 6.1. Năng lực xử lý trung bình

Giả sử mỗi worker xử lý trung bình μ work item/giây và có W worker. Năng lực xử lý lý thuyết gần đúng là:

\[
\text{service capacity} \approx W \times \mu
\]

Nếu tốc độ công việc đến trung bình là λ, hệ thống chỉ có thể ổn định lâu dài khi tốc độ đến thấp hơn năng lực xử lý và còn đủ headroom cho burst, biến động thời gian xử lý và các tác vụ nền.

Ví dụ, 8 worker mỗi worker hoàn thành trung bình 25 request/giây có năng lực lý thuyết khoảng 200 request/giây. Nếu traffic đến liên tục 240 request/giây, queue sẽ tăng dù có 8 worker. Tăng queue chỉ kéo dài thời gian trước khi đầy; cần tăng năng lực xử lý, giảm chi phí mỗi request hoặc giới hạn traffic.

### 6.2. Dùng Little's Law để ước lượng queue

Little's Law mô tả quan hệ trung bình giữa số item trong hệ thống (L), tốc độ đến (\lambda) và thời gian trung bình ở trong hệ thống (W):

\[
L = \lambda W
\]

Nếu server muốn giữ thời gian chờ trung bình trong queue khoảng 100 ms và có 200 request/giây đến ổn định, số request chờ trung bình tương ứng khoảng:

\[
Q_{avg} \approx 200 \times 0.1 = 20
\]

Đây là ước lượng trung bình, không phải capacity tối ưu. Queue capacity cần xét burst, phân bố thời gian xử lý, deadline và headroom. Queue capacity quá lớn có thể cho phép request chờ lâu hơn deadline của ứng dụng.

### 6.3. Không dùng queue để che service quá chậm

Nếu tốc độ đến liên tục cao hơn năng lực xử lý, queue chắc chắn sẽ đầy. Hướng giải quyết có thể là:

- Tăng số worker nếu CPU, bộ nhớ và dependency cho phép.
- Giảm thời gian xử lý bằng cache, batching hoặc tối ưu I/O.
- Giới hạn tốc độ hoặc quota theo client.
- Loại bỏ hoặc gộp công việc cũ không còn giá trị.
- Tách loại công việc chậm sang pool riêng để không chặn request nhanh.
- Mở rộng thêm process hoặc instance nếu kiến trúc cho phép.

## 7. TCP server với bounded queue trong Python

Ví dụ sau tạo một listening socket, một queue có giới hạn và một nhóm worker cố định. Accept loop nhận kết nối rồi đưa `(conn, peer)` vào queue. Nếu queue đầy trong thời gian chờ ngắn, server đóng accepted socket và ghi nhận sự kiện overload.

Tạo file `tcp_pool_server.py`:

```python
import queue
import socket
import threading

HOST = "127.0.0.1"
PORT = 50000
WORKER_COUNT = 4
QUEUE_CAPACITY = 32
ACCEPT_ENQUEUE_TIMEOUT = 0.05
CLIENT_IDLE_TIMEOUT = 15.0

ConnectionJob = tuple[socket.socket, tuple[str, int]]
jobs: queue.Queue[ConnectionJob | None] = queue.Queue(
    maxsize=QUEUE_CAPACITY
)


def handle_client(conn: socket.socket, peer: tuple[str, int]) -> None:
    with conn:
        conn.settimeout(CLIENT_IDLE_TIMEOUT)
        print(f"worker handling {peer}")

        while True:
            try:
                data = conn.recv(4096)
            except socket.timeout:
                print(f"idle timeout: {peer}")
                return

            if not data:
                return

            # Demo protocol: echo the received bytes.
            conn.sendall(data)


def worker_loop() -> None:
    while True:
        job = jobs.get()
        try:
            if job is None:
                return

            conn, peer = job
            try:
                handle_client(conn, peer)
            except OSError as exc:
                print(f"connection error from {peer}: {exc}")
        finally:
            jobs.task_done()


def main() -> None:
    workers = [
        threading.Thread(target=worker_loop, name=f"tcp-worker-{i}")
        for i in range(WORKER_COUNT)
    ]

    for thread in workers:
        thread.start()

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind((HOST, PORT))
            listener.listen(128)
            listener.settimeout(1.0)
            print(f"listening on {HOST}:{PORT}")

            while True:
                try:
                    conn, peer = listener.accept()
                except socket.timeout:
                    continue

                try:
                    jobs.put(
                        (conn, peer),
                        timeout=ACCEPT_ENQUEUE_TIMEOUT,
                    )
                except queue.Full:
                    # Do not leak a connection that could not enter the pool.
                    conn.close()
                    print(f"overloaded: rejected {peer}")

    except KeyboardInterrupt:
        print("stopping accept loop")
    finally:
        # Wait for accepted jobs to finish before asking workers to exit.
        jobs.join()

        for _ in workers:
            jobs.put(None)

        jobs.join()
        for thread in workers:
            thread.join()


if __name__ == "__main__":
    main()
```

### Điểm quan trọng trong ví dụ

- Số worker được cố định ở `WORKER_COUNT`.
- `queue.Queue(maxsize=QUEUE_CAPACITY)` giới hạn số accepted connection đang chờ.
- Accept loop chỉ chờ tối đa `ACCEPT_ENQUEUE_TIMEOUT` khi queue đầy.
- Nếu queue vẫn đầy, accepted socket được đóng ngay để không rò rỉ FD.
- Worker đóng socket trong `with conn`, kể cả khi `recv()` hoặc `sendall()` lỗi.
- `task_done()` nằm trong `finally`, nên mỗi `get()` đều được cân bằng.
- Khi dừng, server đợi các job đã nhận hoàn tất rồi đưa sentinel `None` để worker thoát.

Đây là ví dụ lab đơn giản. Trong server production, cần có cơ chế dừng accept loop rõ ràng, timeout/deadline cho toàn request, log/metric có cấu trúc và chính sách đóng các kết nối đang hoạt động khi shutdown. `CLIENT_IDLE_TIMEOUT` chỉ giới hạn thời gian chờ một lần đọc; nó không đặt deadline tổng thể cho cả phiên.

### Chạy thử

```bash
python tcp_pool_server.py
```

Từ terminal khác, có thể dùng client Python hoặc `nc`/`ncat` nếu có:

```bash
nc 127.0.0.1 50000
```

Nhập dữ liệu rồi quan sát server echo. Để thử overload, mở nhiều client và giữ các kết nối idle; khi số kết nối đang xử lý và queue chờ đạt giới hạn, server sẽ đóng kết nối mới không thể đưa vào queue.

## 8. UDP receiver với bounded work queue

UDP receiver thường có một vòng lặp đọc datagram nhanh và chuyển payload sang worker để parse hoặc xử lý. Nếu worker xử lý trực tiếp trong receive loop, một datagram tốn thời gian có thể ngăn receiver đọc các datagram tiếp theo.

Kiến trúc:

```text
UDP socket
    |
    v
recvfrom() loop
    |
    v
Bounded queue
    |          queue đầy -> drop + metric
    |
    +-------> Worker 1
    +-------> Worker 2
    +-------> Worker N
```

Ví dụ:

```python
import queue
import socket
import threading

HOST = "127.0.0.1"
PORT = 50001
MAX_DATAGRAM = 1200
WORKER_COUNT = 4
QUEUE_CAPACITY = 256

jobs: queue.Queue[tuple[bytes, tuple[str, int]]] = queue.Queue(
    maxsize=QUEUE_CAPACITY
)
stop = threading.Event()
drop_count = 0
drop_lock = threading.Lock()


def process_datagram(data: bytes, peer: tuple[str, int]) -> None:
    # Replace with bounded parsing/processing work.
    print(f"processing {len(data)} bytes from {peer}")


def worker_loop() -> None:
    while True:
        try:
            data, peer = jobs.get(timeout=0.5)
        except queue.Empty:
            if stop.is_set():
                return
            continue

        try:
            process_datagram(data, peer)
        except Exception as exc:
            print(f"processing failed for {peer}: {exc}")
        finally:
            jobs.task_done()


def main() -> None:
    global drop_count

    workers = [
        threading.Thread(target=worker_loop, name=f"udp-worker-{i}")
        for i in range(WORKER_COUNT)
    ]
    for thread in workers:
        thread.start()

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind((HOST, PORT))
            sock.settimeout(0.5)
            print(f"UDP receiver on {HOST}:{PORT}")

            while not stop.is_set():
                try:
                    data, peer = sock.recvfrom(MAX_DATAGRAM)
                except socket.timeout:
                    continue

                try:
                    jobs.put_nowait((data, peer))
                except queue.Full:
                    with drop_lock:
                        drop_count += 1

    except KeyboardInterrupt:
        print("stopping UDP receiver")
    finally:
        stop.set()
        jobs.join()
        for thread in workers:
            thread.join()
        print(f"application queue drops: {drop_count}")


if __name__ == "__main__":
    main()
```

Ví dụ này cố ý dùng `put_nowait()`: nếu queue đầy, receiver tiếp tục đọc datagram tiếp theo và bỏ datagram mới vừa nhận. Điều này có thể phù hợp với telemetry hoặc trạng thái có thể thay thế. Với message cần tin cậy, không nên âm thầm drop; protocol cần ACK/retry hoặc một đường xử lý khác.

Một giới hạn của ví dụ: `process_datagram()` phải có thời gian xử lý hữu hạn. Nếu worker bị kẹt vô hạn, `jobs.join()` trong shutdown cũng có thể chờ vô hạn. Hệ thống thật cần timeout, cancellation hoặc cách cô lập công việc không thể dừng.

### Chia sẻ UDP socket giữa worker

Trong ví dụ, worker chỉ xử lý payload. Nếu worker cần gửi response, có thể truyền tham chiếu socket cho worker và dùng `sendto()`; tuy nhiên cần thiết kế rõ quyền sở hữu và kiểm soát dữ liệu dùng chung. Với logic phức tạp, có thể để worker tạo response rồi đưa vào một outbound queue do một sender loop gửi đi.

## 9. Không phải mọi ThreadPoolExecutor đều có bounded queue

Python `concurrent.futures.ThreadPoolExecutor` thuận tiện để quản lý worker, nhưng API chuẩn không cung cấp tham số `max_queue_size` cho hàng đợi công việc. Không nên giả định đặt `max_workers=8` đồng nghĩa chỉ có 8 hoặc một số hữu hạn task đang chờ.

Nếu dùng `ThreadPoolExecutor`, cần đặt giới hạn số task đang chạy cộng đang chờ bằng semaphore hoặc một lớp submit có kiểm soát. Ví dụ:

```python
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore

WORKERS = 8
MAX_IN_FLIGHT = 40  # Bao gồm task đang chạy và task đang chờ

executor = ThreadPoolExecutor(max_workers=WORKERS)
slots = BoundedSemaphore(MAX_IN_FLIGHT)


def submit_bounded(fn, *args, timeout=0.05, **kwargs):
    if not slots.acquire(timeout=timeout):
        raise RuntimeError("work capacity exhausted")

    try:
        future = executor.submit(fn, *args, **kwargs)
    except BaseException:
        slots.release()
        raise

    future.add_done_callback(lambda _future: slots.release())
    return future
```

Semaphore ở đây giới hạn tổng số task đã submit nhưng chưa hoàn tất. Khi task kết thúc, callback giải phóng một slot. Nếu không lấy được slot trong thời gian cho phép, caller phải áp dụng chính sách overload.

Đây là mẫu tối giản; khi shutdown cần ngừng nhận task mới trước khi gọi `executor.shutdown(wait=True)`. Không gọi `submit_bounded()` sau khi executor đã shutdown. Nếu callback hoặc code submit có trạng thái phức tạp, hãy đóng gói thành một lớp có quản lý lifecycle và metric rõ ràng.

## 10. Worker count: I/O-bound và CPU-bound

Số worker hợp lý phụ thuộc loại công việc:

- **I/O-bound:** worker thường chờ socket, database hoặc file. Có thể cần nhiều worker hơn số CPU core, nhưng vẫn phải giới hạn theo số kết nối, bộ nhớ, pool kết nối database và latency.
- **CPU-bound:** worker liên tục tính toán. Với Python CPython thông thường, GIL giới hạn thực thi bytecode Python song song trong một process; tăng thread không nhất thiết tăng throughput CPU. Có thể cân nhắc process pool, native extension giải phóng GIL hoặc tách workload.
- **Mixed workload:** một request vừa chờ I/O vừa parse/compute. Đo thời gian từng giai đoạn và tránh để công việc CPU dài chiếm hết worker phục vụ I/O.

Không có công thức duy nhất “worker = số core × hệ số”. Hãy bắt đầu với số worker vừa phải, đo CPU, context switch, queue wait, service time, memory và tail latency rồi điều chỉnh.

## 11. Một pool hay nhiều pool?

Nếu mọi công việc dùng chung một queue, request chậm có thể chiếm worker và làm request nhanh phải chờ. Đây là một dạng head-of-line blocking ở tầng ứng dụng.

Có thể tách pool theo loại công việc:

- Pool nhận/đọc socket.
- Pool xử lý CPU hoặc giải mã payload.
- Pool gọi dịch vụ ngoài/database.
- Pool ghi log hoặc lưu trữ nền.

Tách pool giúp giới hạn tài nguyên cho từng loại công việc, nhưng cũng tạo thêm queue và cơ chế chuyển giao. Nếu một pool downstream đầy, producer upstream vẫn cần backpressure hoặc overload policy; nếu không, queue giữa các pool chỉ chuyển vị trí tích lũy.

Không nên dùng thread pool riêng cho mọi hàm nhỏ. Chi phí chuyển queue, context switch và đồng bộ có thể lớn hơn công việc thực hiện.

## 12. Backpressure khác flow control và congestion control

Ba khái niệm có liên quan nhưng bảo vệ các tài nguyên khác nhau:

| Cơ chế | Phạm vi | Điều tiết điều gì? |
|---|---|---|
| Application backpressure | Bên trong ứng dụng | Producer tạo work item theo tốc độ consumer xử lý được |
| TCP flow control | TCP giữa hai endpoint | Sender không vượt receive window của peer |
| TCP congestion control | TCP và đường truyền | Sender điều chỉnh tốc độ theo tín hiệu congestion của mạng |

Bounded queue trong server là backpressure ở tầng ứng dụng. TCP receive window không biết queue nội bộ của ứng dụng có đầy hay không, trừ khi ứng dụng đọc socket chậm khiến kernel receive buffer đầy và advertised window giảm. Congestion control phản ứng với tình trạng mạng, không trực tiếp điều chỉnh số worker trong process.

UDP không có receive window TCP. Nếu UDP receiver đọc socket chậm, kernel receive buffer có thể đầy và datagram bị drop trước khi ứng dụng nhìn thấy. Queue ứng dụng đầy là một điểm drop khác, cần metric riêng để phân biệt.

## 13. Queue capacity và latency

Một queue lớn có thể làm tăng thời gian chờ trước khi worker bắt đầu xử lý. Giả sử mỗi worker xử lý một request trung bình trong 20 ms. Với 4 worker, năng lực lý thuyết gần đúng là 200 request/giây nếu công việc đều và không có overhead. Nếu 80 request đang chờ, chúng có thể phải trải qua nhiều lượt xử lý trước khi bắt đầu; request ở cuối queue có thể hết deadline trước khi được thực thi.

Vì vậy, queue capacity nên được liên kết với deadline:

- Request tương tác cần phản hồi trong 100 ms không nên nằm trong queue vài giây.
- Datagram trạng thái mới có thể thay thế datagram cũ; giữ cả nghìn trạng thái cũ thường không hữu ích.
- Tác vụ batch có thể chấp nhận queue dài hơn nếu có giới hạn lưu trữ và thời gian hoàn tất.
- Giao dịch cần tin cậy nên được lưu bền vững hoặc xác nhận theo semantics rõ ràng, không chỉ giữ trong RAM queue.

Queue bounded giới hạn số item, nhưng không tự đảm bảo giới hạn thời gian chờ nếu thời gian xử lý không có giới hạn. Cần timeout/deadline ở cả queue wait và handler.

## 14. Các chính sách overload thực tế

### Block với timeout

Producer chờ queue có chỗ trong một khoảng ngắn. Nếu có chỗ, enqueue; nếu hết timeout, reject/drop. Đây là lựa chọn cân bằng khi muốn tạo backpressure nhưng không để producer bị kẹt vô hạn.

### Reject và phản hồi TCP

Với TCP, server có thể đóng accepted connection khi queue đầy. Nếu protocol đã có framing và trạng thái cho phép, server có thể gửi một thông điệp overload trước khi đóng. Không gửi response tùy tiện khi chưa xác định client đã gửi đủ request hoặc protocol cho phép.

### Drop datagram UDP

Với UDP, drop datagram mới khi queue đầy là lựa chọn đơn giản cho telemetry hoặc snapshot có thể thay thế. Ghi counter drop và theo dõi tỷ lệ drop; không tạo response lớn cho mọi datagram bị bỏ.

### Drop oldest hoặc coalesce

Với state update theo key, có thể lưu một giá trị mới nhất cho mỗi client/entity thay vì queue mọi update. Ví dụ, nếu worker chưa xử lý vị trí của người chơi A, update mới có thể thay thế update cũ. Cách này giảm stale work nhưng cần đảm bảo không bỏ các sự kiện không thể thay thế.

### Shed load theo ưu tiên

Khi quá tải, giữ request quan trọng và loại request ưu tiên thấp. Phân loại phải dựa trên quyền và semantics của ứng dụng, không tin nhãn priority do client tự khai báo nếu không xác thực.

## 15. Graceful shutdown và xử lý lỗi worker

Một pool cần quy trình dừng rõ ràng:

1. Ngừng nhận công việc mới.
2. Quyết định xử lý hết queue hiện tại hay hủy các item chưa chạy.
3. Cho worker hoàn thành công việc đang chạy trong deadline.
4. Gửi tín hiệu dừng (sentinel) hoặc dùng cơ chế shutdown của pool.
5. Join worker và xác nhận thread đã kết thúc.
6. Đóng socket, database connection và tài nguyên dùng chung.

Trong mẫu `queue.Queue`, sentinel thường là một giá trị đặc biệt như `None`. Nếu dùng N worker, cần gửi đủ N sentinel để mỗi worker có thể nhận một tín hiệu dừng. Mỗi sentinel lấy khỏi queue cũng phải được `task_done()` để `join()` hoàn tất.

Nếu queue đầy khi muốn gửi sentinel, có thể đợi queue được xử lý hoặc dùng một chiến lược shutdown khác. Không được bỏ qua `task_done()` hoặc gọi `join()` trước khi có đường để worker tiếp tục xử lý, nếu không shutdown có thể deadlock.

Worker cần bắt lỗi ở ranh giới work item để một request lỗi không làm thread chết ngoài dự kiến. Tuy nhiên, không nên bắt mọi exception rồi bỏ qua; cần log lỗi, tăng metric và phân loại lỗi có thể tiếp tục với lỗi cho thấy process ở trạng thái không an toàn.

## 16. Tránh giữ tài nguyên socket trong queue quá lâu

Với TCP, queue chứa accepted socket giữ một file descriptor và socket kernel object cho mỗi connection đang chờ. Nếu queue đầy hoặc worker xử lý chậm, số socket chờ tăng. Cần giới hạn queue, timeout đọc và chính sách từ chối.

Với UDP, queue thường chứa bytes payload và peer address. Điều này tránh giữ một socket riêng cho từng sender, nhưng payload vẫn tiêu thụ bộ nhớ. Hãy giới hạn kích thước datagram, queue capacity và số bản sao payload được tạo trong quá trình parse.

Không đưa object lớn hoặc tham chiếu đến toàn bộ session vào queue nếu worker chỉ cần vài trường nhỏ. Work item nên chứa dữ liệu tối thiểu đủ để xử lý.

## 17. Quan sát và metric cho thread pool

Chỉ đo số thread là chưa đủ. Một pool có thể có đủ thread nhưng queue wait cao, hoặc worker bị kẹt ở dependency ngoài.

Metric nên cân nhắc:

| Metric | Ý nghĩa | Dấu hiệu cần chú ý |
|---|---|---|
| Active workers | Số worker đang xử lý | Luôn bằng max có thể cho thấy pool bão hòa |
| Queue depth | Số work item đang chờ | Tăng liên tục cho thấy producer vượt consumer |
| Queue wait time | Thời gian từ enqueue đến worker bắt đầu | P95/P99 cao cho thấy latency bị tích lũy trước xử lý |
| Service time | Thời gian worker xử lý một item | Tăng có thể do dependency hoặc CPU chậm |
| Rejected/dropped | Số item không được nhận | Tăng là tín hiệu overload hoặc cấu hình quá chặt |
| Completed rate | Số item hoàn tất mỗi giây | So với arrival rate để biết backlog có giảm không |
| Worker errors | Lỗi xử lý theo loại | Tăng có thể làm retry hoặc load phát sinh thêm |
| Shutdown duration | Thời gian dừng pool | Dài bất thường có thể do handler không có deadline |

Theo dõi cả percentile latency (P50/P95/P99), không chỉ average. Một số ít request chờ rất lâu có thể bị che khuất bởi trung bình thấp.

### Log có cấu trúc

Log work item nên chứa request ID hoặc connection ID, peer, thời gian enqueue, worker bắt đầu, kết quả và lý do reject/drop. Tránh log toàn bộ payload nhạy cảm. Với UDP, sequence number giúp đối chiếu loss ở tầng ứng dụng; với TCP, log connection lifecycle và request framing.

## 18. Những lỗi thiết kế thường gặp

- **Tạo thread mới cho mọi request:** thread count tăng theo tải, dễ cạn memory và làm scheduler quá tải.
- **Dùng queue không giới hạn:** overload biến thành memory growth và latency không giới hạn.
- **Tăng queue để sửa throughput:** queue chỉ trì hoãn lúc đầy, không tăng service capacity.
- **Block accept loop quá lâu:** server không accept kết nối mới và listen backlog có thể đầy.
- **Drop UDP mà không đo:** ứng dụng mất dữ liệu nhưng không biết queue nội bộ là điểm drop.
- **Giữ socket khi enqueue thất bại:** accepted connection bị rò rỉ FD.
- **Thiếu `task_done()`:** `queue.join()` có thể chờ mãi.
- **Gửi quá ít sentinel:** một số worker không bao giờ thoát.
- **Không có deadline handler:** shutdown và queue wait có thể bị kẹt bởi công việc không kết thúc.
- **Dùng cùng pool cho việc CPU dài và I/O ngắn:** việc CPU có thể chiếm hết worker và làm request tương tác chờ.
- **Coi bounded queue là congestion control:** queue nội bộ không kiểm soát tải mạng hoặc TCP congestion window.
- **Retry khi overload mà không backoff:** retry storm làm queue càng nhanh đầy.

## 19. Bài thực hành

1. **Tạo pool có giới hạn:** chạy TCP server mẫu với 2 worker và queue capacity 4. Mở nhiều client, giữ một số kết nối idle và quan sát khi server bắt đầu reject.
2. **So sánh queue capacity:** thử capacity 4, 16 và 64 với cùng tải. Ghi queue wait, P95 latency, memory và số kết nối bị reject.
3. **Thử backpressure:** thay `put(timeout=...)` bằng `put()` blocking. Quan sát accept loop và listen backlog khi queue đầy. Khôi phục timeout sau thử nghiệm.
4. **UDP bounded queue:** chạy receiver mẫu với worker xử lý chậm có kiểm soát. Tăng datagram rate trong lab và quan sát application queue drop counter.
5. **Thử drop policy:** so sánh drop-newest với coalesce latest-state cho message update có sequence number. Xác định chính sách nào phù hợp với snapshot và chính sách nào không được dùng cho giao dịch.
6. **Đo worker count:** thử 1, 2, 4 và 8 worker cho workload I/O-bound trong lab. So sánh throughput, CPU, queue depth và P95 latency.
7. **Thử shutdown:** gửi Ctrl+C khi có client đang hoạt động. Quan sát queue drain, sentinel và worker join. Thêm một handler không kết thúc để thấy vì sao cần timeout/deadline.
8. **Đọc metric:** ghi arrival rate, completion rate, queue depth, rejected count và service time. Xác định trường hợp queue tăng liên tục dù worker count không đổi.

Chỉ tạo tải trên máy hoặc mạng bạn kiểm soát. Dùng số client và bitrate nhỏ, đặt timeout và dừng thử nghiệm sau khi thu đủ số liệu; không cố ý làm cạn tài nguyên trên dịch vụ đang phục vụ người dùng.

## 20. Kiểm tra mức độ nắm vững

Trước khi chuyển sang nội dung concurrency/I/O tiếp theo, hãy tự trả lời:

- [ ] Thread pool gồm producer, work queue và worker như thế nào?
- [ ] Worker count khác queue capacity ra sao?
- [ ] Vì sao queue không giới hạn nguy hiểm khi arrival rate cao hơn service rate?
- [ ] Bounded queue tạo backpressure ở điểm nào?
- [ ] Khi queue đầy, block, reject, drop và coalesce phù hợp với loại dữ liệu nào?
- [ ] Vì sao TCP accept loop và UDP receive loop cần chính sách overload khác nhau?
- [ ] Little's Law giúp ước lượng queue trung bình như thế nào?
- [ ] Vì sao tăng queue không giải quyết overload kéo dài?
- [ ] Thread pool phù hợp với I/O-bound và CPU-bound khác nhau ra sao?
- [ ] Vì sao `ThreadPoolExecutor(max_workers=N)` không tự bảo đảm bounded submission queue?
- [ ] `task_done()`, `join()` và sentinel phối hợp thế nào khi shutdown?
- [ ] Cần metric nào để phân biệt worker saturation với dependency chậm?
- [ ] Application backpressure khác TCP flow control và congestion control ra sao?

Bạn đã nắm vững chủ đề khi có thể thiết kế một pool với worker/queue giới hạn, chọn overload policy theo semantics dữ liệu, dừng pool an toàn và dùng metric để nhận biết khi nào server cần giảm tải hoặc tăng năng lực xử lý.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Thread pool | Nhóm thread có số lượng giới hạn dùng để thực thi nhiều work item |
| Worker | Thread lấy work item từ queue và xử lý |
| Producer | Thành phần tạo và đưa work item vào queue |
| Work queue | Nơi lưu công việc đang chờ worker |
| Bounded queue | Queue có capacity tối đa xác định |
| Backpressure | Cơ chế làm producer chậm lại khi consumer không theo kịp |
| Queue depth | Số work item hiện đang chờ trong queue |
| Queue wait time | Thời gian item nằm trong queue trước khi được xử lý |
| Service time | Thời gian worker thực hiện một work item |
| Load shedding | Chủ động loại bớt công việc khi hệ thống quá tải |
| Coalescing | Gộp nhiều update có thể thay thế thành trạng thái mới nhất |
| Little's Law | Quan hệ trung bình L = λW giữa số item, arrival rate và thời gian trong hệ thống |
| Sentinel | Giá trị đặc biệt báo worker kết thúc vòng lặp |
| Graceful shutdown | Dừng nhận việc mới, xử lý/đóng việc đang có và kết thúc worker có trật tự |
| `queue.Full` | Exception của Python khi thêm item vào bounded queue đang đầy mà không chờ được |
| `task_done()` | Báo một item đã được xử lý xong để cân bằng bộ đếm queue |
| `queue.join()` | Chờ đến khi mọi item đã được báo hoàn tất |
