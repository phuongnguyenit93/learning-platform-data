# So sánh truyền gói nhỏ khi bật và tắt TCP_NODELAY

Một ứng dụng TCP có thể gọi `send()` nhiều lần để gửi các mẩu dữ liệu rất nhỏ. Tuy nhiên, mỗi lần gọi `send()` không tương ứng với một TCP segment riêng trên mạng. TCP là luồng byte; kernel có thể gom nhiều lần ghi thành một segment, chia dữ liệu thành nhiều segment hoặc trì hoãn việc gửi một phần dữ liệu để giảm số packet.

**Nagle algorithm** là một cơ chế TCP giúp giảm số segment nhỏ bằng cách giữ dữ liệu nhỏ khi vẫn còn dữ liệu chưa được ACK, rồi gửi khi có thể ghép thêm dữ liệu hoặc khi dữ liệu outstanding đã được xác nhận. Socket option `TCP_NODELAY` tắt Nagle cho socket đó, khiến dữ liệu nhỏ đủ điều kiện gửi ngay hơn. Điều này có thể giảm độ trễ của ứng dụng tương tác, nhưng cũng có thể làm tăng số segment, packet rate, header overhead và chi phí xử lý.

Trong bài thực hành này, bạn sẽ chạy cùng một workload gồm nhiều bản ghi nhỏ với `TCP_NODELAY` tắt và bật, giữ nguyên kích thước bản ghi, số lần gửi, khoảng cách giữa các lần ghi và RTT. Sau đó bạn đo thời gian hoàn tất ở ứng dụng, quan sát packet bằng tcpdump/Wireshark và giải thích vì sao kết quả có thể khác nhau. Mục tiêu là hiểu hành vi thực tế của stack TCP, không giả định rằng một lần `send()` luôn tạo ra một packet.

## 1. Mục tiêu và kết quả mong đợi

Sau bài thực hành, bạn có thể:

- Giải thích Nagle algorithm và lý do TCP gom các lần ghi nhỏ.
- Bật/tắt `TCP_NODELAY` trên một TCP socket.
- Tạo workload lặp lại với các bản ghi nhỏ có kích thước cố định.
- Đo thời gian truyền hoàn tất và so sánh nhiều lần chạy.
- Dùng packet capture để xem số segment, payload length, ACK và thời điểm truyền.
- Nhận biết ảnh hưởng của RTT, delayed ACK, packet offload và buffering của ứng dụng.
- Chọn `TCP_NODELAY` dựa trên yêu cầu latency và packet rate của workload.

Kết quả không nhất thiết luôn là “bật nhanh hơn”. Khi dữ liệu được gửi thành một batch lớn hoặc ACK quay về rất nhanh, khác biệt có thể nhỏ. Khi ứng dụng gửi từng mẩu rất nhỏ trong lúc còn dữ liệu outstanding và RTT đáng kể, tắt Nagle có thể làm các mẩu dữ liệu được gửi sớm hơn.

## 2. Nagle algorithm và TCP_NODELAY

### Vì sao có Nagle?

Nếu ứng dụng gửi từng byte hoặc vài byte một lần, TCP có thể tạo rất nhiều segment nhỏ. Mỗi segment mang header IP/TCP, chiếm tài nguyên xử lý ở sender, receiver và thiết bị mạng. Nagle algorithm giảm tình trạng gửi quá nhiều segment nhỏ bằng cách:

1. Cho phép gửi một segment nhỏ khi chưa có dữ liệu outstanding.
2. Khi còn dữ liệu chưa được ACK, giữ các lần ghi nhỏ tiếp theo trong send buffer.
3. Gửi phần dữ liệu đã gom khi có ACK xác nhận dữ liệu outstanding hoặc khi có đủ dữ liệu để tạo segment lớn hơn.

Đây là mô tả khái niệm; hành vi chính xác còn phụ thuộc trạng thái socket, kích thước MSS, dữ liệu đang outstanding, ACK, batching của kernel và các tùy chọn khác.

### TCP_NODELAY làm gì?

`TCP_NODELAY` là socket option ở tầng TCP:

- Giá trị `0`: Nagle được phép hoạt động (hành vi mặc định phổ biến).
- Giá trị `1`: tắt Nagle cho socket; dữ liệu nhỏ có thể được gửi mà không chờ điều kiện gom của Nagle.

`TCP_NODELAY` không:

- Biến TCP thành giao thức message-oriented.
- Bảo đảm mỗi lần `send()` tạo đúng một segment hoặc một packet.
- Tắt delayed ACK ở phía nhận.
- Tắt congestion control, flow control hoặc retransmission.
- Bỏ qua MSS, MTU, pacing, send buffer hay giới hạn của network stack.
- Bảo đảm packet xuất hiện ngay trên dây trong cùng thời điểm gọi `send()`.

Kernel và NIC vẫn có thể gom hoặc phân đoạn dữ liệu vì batching, TSO/GSO/GRO, scheduler và các cơ chế khác. `TCP_NODELAY` điều khiển Nagle; nó không phải lệnh “mỗi write là một packet”.

## 3. Nagle và delayed ACK có liên quan thế nào?

Delayed ACK là cơ chế ở phía nhận cho phép trì hoãn ACK trong một khoảng ngắn để có thể xác nhận nhiều segment cùng lúc hoặc kết hợp ACK với dữ liệu gửi ngược chiều. Nó khác Nagle:

| Cơ chế | Phía hoạt động | Mục tiêu |
|---|---|---|
| Nagle | Sender | Giảm segment nhỏ khi còn dữ liệu chưa được ACK |
| Delayed ACK | Receiver | Giảm số ACK bằng cách trì hoãn ACK trong một số tình huống |
| TCP_NODELAY | Cấu hình socket sender | Tắt Nagle trên socket |

Trong một số mẫu request/response nhỏ, hai cơ chế có thể tương tác tạo ra độ trễ đáng kể: sender giữ dữ liệu nhỏ chờ ACK theo Nagle, trong khi receiver chưa gửi ACK ngay vì delayed ACK. Đây thường được gọi là tương tác Nagle/delayed-ACK. Không phải mọi hệ điều hành hay mọi luồng traffic đều biểu hiện giống nhau; cách ACK phụ thuộc stack TCP và pattern dữ liệu.

Tắt Nagle có thể loại bỏ phần chờ do Nagle ở sender, nhưng không tắt delayed ACK ở receiver. Nếu ứng dụng bị trễ vì server xử lý chậm, scheduler, queue hoặc round trip khác, `TCP_NODELAY` không tự giải quyết được.

## 4. Chuẩn bị môi trường thực hành

Bạn cần:

- Hai endpoint có thể kết nối TCP với nhau; có thể là hai máy Linux, máy ảo hoặc hai network namespace trong lab.
- Python 3 ở cả hai phía.
- Quyền bắt packet bằng tcpdump hoặc Wireshark.
- Một TCP port thử nghiệm, ví dụ `9000`.
- Nếu muốn thấy rõ khác biệt, nên có RTT đủ lớn và ổn định, chẳng hạn 20–50 ms.

Không nên chỉ chạy client và server trên loopback rồi kết luận về mạng có RTT cao. Loopback có độ trễ rất thấp, nên ACK có thể quay về trước khi nhiều lần ghi tiếp theo được gửi. Kết quả khi đó có thể gần như giống nhau.

### Ghi lại baseline

Trước khi thử, ghi lại:

| Thông số | Giá trị cần ghi |
|---|---|
| Client/server IP | Địa chỉ thực tế của hai endpoint |
| RTT nền | RTT khi không chạy workload |
| MTU/MSS | MTU interface và MSS TCP quan sát được |
| Số bản ghi | Ví dụ 200 bản ghi |
| Kích thước bản ghi | Ví dụ 16 byte |
| Khoảng cách giữa lần gửi | Ví dụ 1 ms |
| Phiên bản hệ điều hành/Python | Để tái lập kết quả |
| Capture point | Interface và vị trí bắt packet |

Giữ các thông số này giống nhau giữa hai chế độ. Chỉ thay `TCP_NODELAY`.

## 5. Tạo TCP server nhận bản ghi nhỏ

TCP không giữ ranh giới giữa các lần `send()`. Server cần tự xác định ranh giới bản ghi. Trong lab này, mỗi bản ghi có kích thước cố định 16 byte: 4 byte đầu chứa số thứ tự, 12 byte còn lại là phần đệm.

Lưu đoạn sau thành `server.py` trên máy nhận:

~~~python
import socket
import struct

HOST = "0.0.0.0"
PORT = 9000
FRAME_SIZE = 16


def recv_exact(conn, size):
    data = bytearray()
    while len(data) < size:
        part = conn.recv(size - len(data))
        if not part:
            if not data:
                return None
            raise RuntimeError("Kết nối đóng giữa một bản ghi")
        data.extend(part)
    return bytes(data)


with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen()
    print(f"Listening on {HOST}:{PORT}")

    while True:
        conn, peer = listener.accept()
        with conn:
            count = 0
            while True:
                frame = recv_exact(conn, FRAME_SIZE)
                if frame is None:
                    break
                sequence = struct.unpack("!I", frame[:4])[0]
                if sequence != count:
                    raise RuntimeError(
                        f"Expected sequence {count}, received {sequence}"
                    )
                count += 1

            conn.sendall(struct.pack("!I", count))
            print(f"{peer}: received {count} records")
~~~

Server đọc đủ 16 byte cho mỗi bản ghi, bất kể TCP giao dữ liệu trong một hay nhiều lần `recv()`. Khi client đóng chiều gửi, server trả về số bản ghi đã nhận. Server tiếp tục chờ kết nối mới để có thể chạy nhiều lượt thử.

Khởi động server:

~~~bash
python3 server.py
~~~

Đảm bảo firewall của lab cho phép TCP port `9000`. Nếu server chạy trong container hoặc VM, kiểm tra port mapping và địa chỉ mà client thực sự có thể truy cập.

## 6. Tạo client có thể bật/tắt TCP_NODELAY

Client gửi một chuỗi bản ghi 16 byte. Tham số `--nodelay off` đặt `TCP_NODELAY=0`; `--nodelay on` đặt `TCP_NODELAY=1`.

Lưu thành `client.py` trên máy gửi:

~~~python
import argparse
import socket
import struct
import time

FRAME_SIZE = 16


def recv_exact(sock, size):
    data = bytearray()
    while len(data) < size:
        part = sock.recv(size - len(data))
        if not part:
            raise RuntimeError("Server đóng kết nối trước khi trả kết quả")
        data.extend(part)
    return bytes(data)


parser = argparse.ArgumentParser()
parser.add_argument("--host", required=True)
parser.add_argument("--port", type=int, default=9000)
parser.add_argument("--nodelay", choices=("on", "off"), default="off")
parser.add_argument("--count", type=int, default=200)
parser.add_argument("--interval-ms", type=float, default=1.0)
args = parser.parse_args()

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
    enabled = 1 if args.nodelay == "on" else 0
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, enabled)
    sock.connect((args.host, args.port))

    start = time.perf_counter()
    for sequence in range(args.count):
        frame = struct.pack("!I", sequence) + (b"x" * 12)
        sock.sendall(frame)
        if args.interval_ms > 0:
            time.sleep(args.interval_ms / 1000.0)

    sock.shutdown(socket.SHUT_WR)
    reply = recv_exact(sock, 4)
    elapsed = time.perf_counter() - start

received = struct.unpack("!I", reply)[0]
if received != args.count:
    raise RuntimeError(
        f"Expected {args.count} records, server received {received}"
    )

print(
    f"TCP_NODELAY={args.nodelay}, records={received}, "
    f"elapsed={elapsed * 1000:.2f} ms"
)
~~~

Chạy thử khi Nagle được phép:

~~~bash
python3 client.py --host 192.0.2.20 --nodelay off --count 200 --interval-ms 1
~~~

Sau đó chạy lại với Nagle tắt:

~~~bash
python3 client.py --host 192.0.2.20 --nodelay on --count 200 --interval-ms 1
~~~

Thay `192.0.2.20` bằng địa chỉ server trong lab. Hai lệnh cần dùng cùng server, số bản ghi, kích thước bản ghi và khoảng cách gửi.

## 7. Tạo RTT ổn định trong lab

Nếu hai máy ở cùng LAN có RTT rất thấp, khác biệt giữa hai chế độ có thể khó thấy. Có thể dùng một đường lab có độ trễ đã biết, hoặc Linux `tc netem` để thêm delay ở egress của hai endpoint.

Ví dụ trên hai đầu của một cặp veth trong network namespace:

~~~bash
# Chạy ở namespace phía client, trên interface veth-client
sudo ip netns exec ns-client tc qdisc replace dev veth-client root netem delay 10ms

# Chạy ở namespace phía server, trên interface veth-server
sudo ip netns exec ns-server tc qdisc replace dev veth-server root netem delay 10ms
~~~

Mỗi chiều thêm khoảng 10 ms, nên RTT tăng thêm xấp xỉ 20 ms. Tên namespace và interface chỉ là ví dụ; dùng đúng topology lab của bạn. Nếu chỉ thêm delay một chiều, RTT chỉ tăng xấp xỉ phần delay đó.

Xóa cấu hình sau khi thử:

~~~bash
sudo ip netns exec ns-client tc qdisc del dev veth-client root
sudo ip netns exec ns-server tc qdisc del dev veth-server root
~~~

Chỉ áp dụng `tc` trong lab hoặc trên interface đã được phép kiểm soát. Lệnh `replace ... root` thay root qdisc hiện tại trên interface, nên có thể ghi đè cấu hình queue/shaping đang có.

## 8. Bắt packet để quan sát hai chế độ

Trên interface đi tới server, bắt TCP port `9000`:

~~~bash
sudo tcpdump -ni eth0 -nn -tttt -s 0 -w nodelay-test.pcap 'tcp port 9000'
~~~

Thực hiện một lượt `TCP_NODELAY=off`, dừng capture hoặc lưu file riêng; sau đó bắt một file khác cho lượt `TCP_NODELAY=on`. Ví dụ:

~~~bash
sudo tcpdump -ni eth0 -nn -tttt -s 0 -w nodelay-off.pcap 'tcp port 9000'
sudo tcpdump -ni eth0 -nn -tttt -s 0 -w nodelay-on.pcap 'tcp port 9000'
~~~

Hai lệnh trên minh họa hai lần capture riêng; không chạy đồng thời nếu muốn tách kết quả. Có thể bắt ở client hoặc server, nhưng cần dùng cùng điểm capture khi so sánh. Capture ở receiver thường giúp quan sát packet đã đến đầu nhận; capture trên host gửi có thể bị ảnh hưởng bởi TSO/GSO.

Đọc nhanh bằng tcpdump:

~~~bash
tcpdump -nn -tttt -r nodelay-off.pcap 'tcp port 9000'
tcpdump -nn -tttt -r nodelay-on.pcap 'tcp port 9000'
~~~

Để xem thêm sequence number, ACK và chi tiết TCP:

~~~bash
tcpdump -nn -S -vv -r nodelay-off.pcap 'tcp port 9000'
~~~

Trong Wireshark, các display filter hữu ích:

~~~text
tcp.port == 9000
tcp.len > 0
tcp.analysis.ack_rtt
tcp.analysis.retransmission
tcp.flags.ack == 1
~~~

`tcp.len > 0` lọc segment có TCP payload. Segment chỉ mang ACK thường có TCP payload length bằng 0. Kiểm tra thời gian, TCP payload length, sequence/ACK number và số segment; đừng chỉ đếm tổng packet vì handshake, ACK thuần và FIN/RST cũng xuất hiện trong capture.

## 9. Cần quan sát điều gì?

Với mỗi chế độ, ghi lại:

| Chỉ số | Cách quan sát | Ý nghĩa |
|---|---|---|
| Tổng thời gian client | Output của client | Thời gian gửi batch và nhận xác nhận hoàn tất |
| Số record server nhận | Output server | Xác nhận dữ liệu ứng dụng đầy đủ |
| Số TCP segment có payload | `tcp.len > 0` trong Wireshark | Mức độ gom hoặc chia dữ liệu |
| Kích thước payload mỗi segment | TCP payload length | Có bao nhiêu byte dữ liệu trong từng segment |
| Khoảng cách thời gian giữa segment | Timestamp packet | Dữ liệu được phát thành cụm hay rải đều |
| ACK và RTT | TCP analysis/sequence graph | Phản hồi xác nhận dữ liệu |
| Retransmission | `tcp.analysis.retransmission` | Packet phải truyền lại |

Kỳ vọng thường gặp khi RTT đủ lớn và ứng dụng gửi các mẩu nhỏ cách nhau ngắn:

- Với `TCP_NODELAY=off`, một số mẩu ghi nhỏ có thể được giữ lại và gom trước khi gửi.
- Với `TCP_NODELAY=on`, dữ liệu nhỏ có thể được gửi sớm hơn, tạo nhiều segment payload nhỏ hơn.
- Thời gian hoàn tất workload tương tác có thể giảm khi bật `TCP_NODELAY`.
- Số segment hoặc packet có thể tăng khi bật `TCP_NODELAY`.

Đây là xu hướng có thể quan sát, không phải kết quả bắt buộc. Nếu ACK quay về nhanh, kernel gom dữ liệu theo cách khác hoặc workload đã gửi theo batch lớn, hai file capture có thể gần như giống nhau.

## 10. Bảng ghi kết quả thực nghiệm

Chạy ít nhất 5 lượt cho mỗi chế độ. Đổi thứ tự chạy giữa các lượt để tránh việc tải nền hoặc trạng thái mạng luôn ưu tiên một chế độ.

| Lượt | TCP_NODELAY | RTT nền | Thời gian hoàn tất | Segment có payload | Retransmission |
|---:|---|---:|---:|---:|---:|
| 1 | Off | 20 ms | … | … | … |
| 2 | On | 20 ms | … | … | … |
| 3 | On | 20 ms | … | … | … |
| 4 | Off | 20 ms | … | … | … |
| 5 | Off | 20 ms | … | … | … |
| 6 | On | 20 ms | … | … | … |

Tính median cho thời gian hoàn tất và số segment. Nếu muốn báo p95, cần đủ số lượt đo để percentile có ý nghĩa; 5 lượt chỉ phù hợp minh họa, không đủ cho kết luận hiệu năng production.

Không lấy số liệu mẫu trong bài làm kết quả thực tế. Ghi rõ interface, RTT, số record, khoảng cách gửi và vị trí capture để người khác có thể tái lập.

## 11. Thử thay đổi RTT và khoảng cách giữa các lần ghi

TCP_NODELAY thường có tác động dễ thấy hơn khi:

- RTT đủ lớn để dữ liệu trước đó vẫn chưa được ACK khi lần ghi tiếp theo diễn ra.
- Ứng dụng tạo nhiều lần ghi nhỏ.
- Các lần ghi xảy ra gần nhau, trước khi ACK quay về.

Hãy giữ nguyên số record và thay từng yếu tố một:

| Thử nghiệm | RTT | Khoảng cách giữa lần ghi | Điều cần quan sát |
|---|---:|---:|---|
| A | Rất thấp | 1 ms | ACK có thể về nhanh; khác biệt có thể nhỏ |
| B | 20 ms | 1 ms | Có thể thấy Nagle gom các lần ghi khi dữ liệu còn outstanding |
| C | 20 ms | 20 ms | ACK có thể về trước lần ghi kế tiếp; khác biệt có thể giảm |
| D | 50 ms | 1 ms | Dữ liệu outstanding tồn tại lâu hơn; quan sát mức gom và latency |

Đây là giả thuyết để kiểm tra. ACK policy, pacing, scheduler, congestion window, delayed ACK và packet offload có thể làm kết quả khác nhau giữa các hệ thống.

## 12. Vì sao server recv() không cho biết ranh giới send()?

TCP cung cấp một luồng byte có thứ tự. Nếu client gọi:

~~~python
sock.sendall(b"A")
sock.sendall(b"B")
sock.sendall(b"C")
~~~

Server có thể nhận `b"ABC"` trong một lần `recv(3)`, hoặc nhận `b"A"` rồi `b"BC"`, hoặc nhận từng byte riêng. TCP không lưu ranh giới của ba lần gọi send.

Vì vậy, bài lab dùng `recv_exact()` để tái tạo record 16 byte từ luồng. Ranh giới record do giao thức ứng dụng định nghĩa bằng độ dài cố định, length prefix hoặc delimiter; nó không được TCP tự bảo đảm.

Packet capture có thể cho thấy TCP segment chứa 16, 32 hoặc nhiều byte, nhưng ứng dụng vẫn đọc theo cách khác. Không suy ra số lần `send()` từ số lần `recv()` hoặc ngược lại.

## 13. Khi nào nên bật TCP_NODELAY?

`TCP_NODELAY` có thể phù hợp với:

- Giao thức request/response nhỏ, nhạy với latency.
- Game hoặc ứng dụng tương tác gửi cập nhật nhỏ thường xuyên.
- Terminal từ xa hoặc điều khiển thiết bị, nơi dữ liệu nhỏ cần được phát sớm.
- Ứng dụng gửi nhiều frame nhỏ mà việc chờ gom dữ liệu gây trễ có thể đo được.

Nagle có thể vẫn hữu ích với:

- Ứng dụng gửi nhiều mẩu nhỏ liên tiếp và không cần từng mẩu đến sớm.
- Workload bulk transfer vốn có thể gom dữ liệu thành buffer lớn.
- Ứng dụng cần giảm packet rate, header overhead và chi phí interrupt/processing.

Không nên bật `TCP_NODELAY` toàn cục cho mọi socket chỉ vì một benchmark nhỏ cho thấy độ trễ thấp hơn. Hãy cấu hình theo socket và workload cụ thể, đo cả latency lẫn packet rate, rồi kiểm tra tác động khi có nhiều kết nối đồng thời.

## 14. Các lựa chọn khác: batching, write buffering và TCP_CORK

Ứng dụng có thể chủ động gom dữ liệu trước khi gọi send:

- Tạo một buffer chứa nhiều trường nhỏ rồi gửi một lần.
- Dùng `writev()`/`sendmsg()` để gửi nhiều vùng bộ nhớ trong một thao tác hệ thống (kernel vẫn quyết định packetization).
- Dùng buffering ở tầng ứng dụng để tránh quá nhiều syscall.
- Trên Linux, `TCP_CORK` có thể giữ dữ liệu để gom thành segment lớn hơn trong một số trường hợp; phải tháo cork đúng cách và hiểu tương tác với `TCP_NODELAY`.

Các kỹ thuật này phục vụ mục tiêu khác nhau. `TCP_NODELAY` giảm chờ do Nagle; batching giảm số lần ghi và có thể tăng kích thước segment. Với giao thức có header và payload, gom header/payload thành một buffer thường dễ dự đoán hơn việc gửi nhiều mẩu nhỏ rời rạc.

## 15. Những yếu tố có thể làm kết quả sai lệch

- **RTT quá thấp:** ACK quay về trước lần ghi tiếp theo, khiến Nagle ít có cơ hội gom dữ liệu.
- **Delayed ACK:** chính sách ACK khác nhau giữa hệ điều hành và có thể tương tác với Nagle.
- **TCP offload:** TSO/GSO ở sender hoặc GRO/LRO ở receiver làm packet capture trên host trông như có segment lớn hơn thực tế trên dây.
- **Capture point:** bắt trên host gửi, host nhận hoặc switch mirror port có thể cho kết quả packetization khác nhau.
- **Ứng dụng buffering:** thư viện, runtime hoặc TLS có thể gom dữ liệu trước khi gọi socket.
- **Scheduler và CPU:** sleep 1 ms không bảo đảm thread thức dậy đúng sau 1 ms.
- **Packet loss/retransmission:** làm thay đổi thời gian hoàn tất và lượng dữ liệu outstanding.
- **Congestion control/pacing:** có thể giới hạn thời điểm packet được phát dù Nagle đã tắt.
- **Nhiễu từ workload khác:** backup, update hoặc người dùng khác có thể làm RTT và queue thay đổi.
- **Không giữ cùng điều kiện:** thay số record, kích thước payload hoặc RTT giữa hai lượt khiến so sánh mất ý nghĩa.

Nếu cần xác nhận packet thật sự xuất hiện trên dây, dùng capture ở thiết bị mạng phù hợp hoặc ở đầu nhận, đồng thời xem xét offload. Không tắt offload trên production chỉ để làm capture “đẹp” nếu chưa hiểu ảnh hưởng và chưa có kế hoạch khôi phục.

## 16. Quy trình kết luận từ dữ liệu

Khi hoàn tất phép thử, trả lời theo thứ tự:

1. Hai chế độ có cùng số record và cùng số byte ứng dụng không?
2. RTT nền và tải nền có tương đương không?
3. Thời gian hoàn tất median thay đổi bao nhiêu?
4. Số segment có payload và kích thước payload phân bố ra sao?
5. Có retransmission hoặc packet loss không?
6. Thay đổi quan sát được có lặp lại qua nhiều lượt không?
7. Có thể giải thích khác biệt bằng Nagle, ACK timing hoặc yếu tố khác không?
8. Ứng dụng thực tế ưu tiên latency hay packet efficiency?

Một kết luận tốt có thể là: “Trong lab RTT 20 ms, workload 200 record × 16 byte, cách nhau 1 ms, TCP_NODELAY bật giảm thời gian hoàn tất median nhưng làm tăng số segment nhỏ. Khi khoảng cách gửi tăng lên gần RTT, khác biệt giảm. Vì workload thực tế nhạy latency, cấu hình được bật cho socket này và tiếp tục theo dõi packet rate.”

Đây chỉ là mẫu diễn đạt; hãy thay bằng số liệu thực tế từ môi trường của bạn. Nếu hai chế độ không khác đáng kể, đó cũng là kết quả hợp lệ: workload hoặc stack hiện tại không bị Nagle giới hạn rõ ràng.

## 17. Những nhầm lẫn thường gặp

- **Một lần send() không bằng một TCP segment.** TCP là byte stream và kernel có thể gom/chia dữ liệu.
- **TCP_NODELAY không tạo ranh giới message.** Ứng dụng vẫn cần framing.
- **TCP_NODELAY không tắt delayed ACK.** Hai cơ chế nằm ở hai đầu khác nhau.
- **TCP_NODELAY không bảo đảm packet đi ngay trên dây.** Pacing, congestion control, scheduler và offload vẫn tác động.
- **Bật TCP_NODELAY có thể tăng packet rate.** Độ trễ thấp hơn có thể đi kèm nhiều segment nhỏ và overhead cao hơn.
- **Nagle không phải lúc nào cũng làm chậm ứng dụng.** Khi ACK về nhanh hoặc ứng dụng gửi batch, khác biệt có thể rất nhỏ.
- **Không thấy khác biệt không chứng minh option không hoạt động.** Có thể workload không tạo điều kiện để Nagle trì hoãn.
- **Packet capture trên host có thể bị ảnh hưởng bởi offload.** Kiểm tra vị trí bắt và capture ở receiver khi cần.
- **UDP không dùng TCP_NODELAY.** Đây là option riêng của TCP socket.
- **Không nên tối ưu chỉ theo một lần benchmark.** Cần lặp lại và kiểm tra workload gần với ứng dụng thực tế.

## Tự kiểm tra

1. Nagle algorithm cố gắng giảm loại packet nào và dựa trên trạng thái nào?
2. Khi đặt `TCP_NODELAY=1`, điều gì thay đổi và điều gì vẫn do TCP stack quyết định?
3. Vì sao một lần `send()` không tương ứng với một lần `recv()` ở peer?
4. Delayed ACK khác Nagle ở điểm nào?
5. Vì sao nên thêm RTT có kiểm soát khi muốn quan sát khác biệt giữa hai chế độ?
6. Nếu bật TCP_NODELAY làm số segment tăng nhưng thời gian hoàn tất giảm, trade-off là gì?
7. Tại sao cần capture ở cùng một điểm và kiểm tra TSO/GSO/GRO?
8. Khi nào nên ưu tiên batching thay vì bật TCP_NODELAY?

**Gợi ý trả lời:** (1) Nagle giảm segment TCP nhỏ khi còn dữ liệu chưa được ACK, bằng cách giữ các lần ghi nhỏ để gom thêm dữ liệu. (2) Nagle bị tắt trên socket nên dữ liệu nhỏ đủ điều kiện gửi sớm hơn; TCP vẫn kiểm soát flow, congestion, retransmission, pacing và packetization. (3) TCP là byte stream, không bảo toàn ranh giới lần ghi; receiver có thể nhận một phần hoặc nhiều lần ghi trong một recv. (4) Nagle hoạt động ở sender để hạn chế segment nhỏ; delayed ACK hoạt động ở receiver để trì hoãn ACK trong một số tình huống. (5) RTT lớn hơn làm dữ liệu trước đó có thể còn outstanding khi lần ghi tiếp theo xảy ra, tạo điều kiện quan sát Nagle. (6) Đổi latency lấy packet rate/header overhead và chi phí xử lý cao hơn. (7) Capture point và offload có thể làm cách packet được hiển thị khác với packet thực tế trên dây. (8) Khi ứng dụng có thể gom dữ liệu mà không làm tăng latency vượt yêu cầu và muốn giảm syscall/segment nhỏ.
