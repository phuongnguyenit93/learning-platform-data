# Mô phỏng đóng có trật tự, reset và mất mạng im lặng

Khi một ứng dụng TCP ngừng trao đổi dữ liệu, chỉ nhìn thấy client timeout là chưa đủ để biết kết nối đã kết thúc theo cách nào. Peer có thể đóng có trật tự bằng FIN, reset kết nối bằng RST, hoặc packet có thể bị drop im lặng khiến hai phía không nhận được thông báo đóng. Ba tình huống này tạo ra hành vi khác nhau ở packet capture, socket API và trạng thái ứng dụng.

TCP FIN biểu thị một phía đã hoàn tất gửi byte theo chiều của nó. TCP RST hủy trạng thái kết nối đột ngột. Mất mạng im lặng không gửi FIN hay RST; sender thường retransmit dữ liệu hoặc SYN và chỉ báo lỗi sau khi timeout/retry của TCP hết hạn. Ở tầng ứng dụng, một lời gọi recv() có thể timeout trước khi TCP connection thực sự bị kernel kết thúc.

Sau bài học, bạn có thể:

- Mô phỏng TCP close có trật tự và nhận biết EOF/half-close.
- Tạo một TCP reset có kiểm soát trong lab và nhận biết ConnectionResetError.
- Mô phỏng packet loss im lặng trong network namespace riêng.
- Phân biệt FIN, RST, retransmission và application timeout trong packet timeline.
- Giải thích vì sao TCP recv() trả b"" khác với timeout hoặc reset.
- Nhận biết UDP không có FIN/RST và không tự retransmit.
- Dùng Wireshark, tcpdump, ss và tc netem để quan sát kết quả.
- Dọn dẹp môi trường lab và tránh ảnh hưởng interface mạng thật.

## 1. Ba kết quả cần phân biệt

| Tình huống | Packet TCP thường thấy | Kết quả ở socket/API | Ý nghĩa |
|---|---|---|---|
| Đóng có trật tự | FIN, ACK và FIN chiều còn lại khi hoàn tất | recv() trả b"" sau khi dữ liệu đã đọc hết | Peer kết thúc chiều gửi của nó |
| Reset | RST | Thường nhận ConnectionResetError/ECONNRESET khi thao tác I/O | Kết nối bị hủy đột ngột |
| Mất mạng im lặng | Không có FIN/RST; có thể thấy retransmission và ACK không tiến lên | Lời gọi có thể chờ, timeout ở ứng dụng hoặc cuối cùng lỗi sau TCP retry | Không có tín hiệu đóng rõ ràng từ peer |

Không được kết luận “peer đã đóng” chỉ vì một lần recv() không trả dữ liệu. Cần phân biệt:

- recv() trả b"": TCP đã báo EOF cho chiều nhận.
- socket.timeout: hết thời gian chờ của lời gọi blocking; socket có thể vẫn còn mở.
- ConnectionResetError: TCP stack báo kết nối đã bị reset.
- OSError khác: lỗi socket/hệ điều hành; cần xem errno và trạng thái socket.

## 2. Đóng TCP có trật tự bằng FIN

TCP là full-duplex: hai chiều truyền dữ liệu được quản lý độc lập. Khi một phía gọi shutdown(SHUT_WR), nó thông báo rằng ứng dụng sẽ không gửi thêm byte theo chiều gửi. TCP gửi FIN sau dữ liệu đã được xếp hàng; peer nhận FIN sau khi đọc hết byte trước đó và recv() sẽ trả b"".

Phía nhận FIN vẫn có thể gửi dữ liệu ngược lại. Đây là **half-close**. Kết nối chỉ kết thúc hoàn toàn khi cả hai chiều được đóng và quá trình TCP teardown hoàn tất.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Data
    C->>S: FIN
    S-->>C: ACK
    Note over S: recv() trả EOF sau khi đọc hết data
    S-->>C: Response (nếu cần)
    S-->>C: FIN
    C->>S: ACK
~~~

FIN không có nghĩa mọi xử lý nghiệp vụ đã hoàn tất. Nó chỉ báo kết thúc byte stream theo một chiều. Nếu ứng dụng cần xác nhận “đã lưu dữ liệu” hoặc “đã xử lý request”, cần response ở tầng ứng dụng trước hoặc sau khi đóng theo protocol riêng.

## 3. Ví dụ Python: client half-close và server nhận EOF

Tạo file server_fin.py:

~~~python
import socket

HOST = "127.0.0.1"
PORT = 9100

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(1)
    print("listening", (HOST, PORT))

    conn, peer = listener.accept()
    with conn:
        print("accepted", peer)
        received = bytearray()
        while True:
            chunk = conn.recv(4096)
            if chunk == b"":
                print("orderly EOF from client")
                break
            received.extend(chunk)
            print("received", len(chunk), "bytes")

        conn.sendall(b"server received " + str(len(received)).encode() + b" bytes\n")
        # close() sau sendall() sẽ đóng chiều gửi theo cách có trật tự
~~~

Tạo file client_fin.py:

~~~python
import socket

with socket.create_connection(("127.0.0.1", 9100), timeout=3) as sock:
    sock.sendall(b"hello before FIN\n")
    sock.shutdown(socket.SHUT_WR)
    print("client sent FIN for its sending direction")

    response = bytearray()
    while True:
        chunk = sock.recv(4096)
        if chunk == b"":
            print("server closed its sending direction")
            break
        response.extend(chunk)

    print(response.decode("utf-8", errors="replace"), end="")
~~~

Chạy server trước, rồi chạy client:

~~~bash
python3 server_fin.py
python3 client_fin.py
~~~

Server đọc đến EOF, sau đó vẫn gửi response cho client. Client đã shutdown chiều gửi nhưng vẫn nhận được response. Kết quả minh họa rõ rằng FIN đóng một chiều, không nhất thiết đóng ngay cả hai chiều.

Trong chương trình thực tế, cần xác định protocol có cho phép half-close hay không. Nếu server chờ request hoàn chỉnh trước khi phản hồi, EOF có thể là dấu hiệu kết thúc request; nếu protocol dùng length prefix, EOF giữa frame là lỗi framing chứ không phải request hợp lệ.

## 4. Quan sát FIN trong packet capture

Wireshark display filter:

~~~text
tcp.flags.fin == 1
~~~

Để xem FIN cùng ACK:

~~~text
tcp.flags.fin == 1 && tcp.flags.ack == 1
~~~

Trong tcpdump:

~~~bash
sudo tcpdump -nn -tttt -i lo 'tcp port 9100'
~~~

Trong timeline, tìm FIN từ client, ACK từ server và FIN chiều ngược lại. FIN tiêu thụ một số sequence number; ACK của FIN thường xác nhận sequence number đó cộng một. Packet FIN có thể đồng thời mang payload nếu ứng dụng còn byte cuối cùng đang được gửi.

Nếu thấy client gửi FIN nhưng server không gửi ACK, kiểm tra packet có đến interface server không, capture có bị drop không và server có phản hồi hay không. Nếu FIN/ACK hoàn tất nhưng ứng dụng vẫn báo lỗi, kiểm tra protocol framing, xử lý EOF và logic ứng dụng.

## 5. Reset TCP bằng RST

RST dùng để hủy trạng thái TCP thay vì đóng stream có trật tự. Khi socket bị reset, ứng dụng thường nhận lỗi như ConnectionResetError khi đọc hoặc ghi. Dữ liệu chưa được ứng dụng nhận có thể bị bỏ; không được xem RST như một FIN nhanh.

RST có thể xuất hiện trong nhiều trường hợp:

- Kết nối đến port không có listener.
- Ứng dụng đóng socket theo chế độ abortive.
- Packet không phù hợp với trạng thái TCP hiện có.
- Firewall hoặc middlebox chủ động gửi TCP reset theo policy.
- Một đầu kết nối đã mất state và không còn nhận diện connection.

Packet RST có thể do endpoint hoặc thiết bị trung gian phát ra. Xem source/destination và capture ở cả hai phía nếu cần xác định nguồn phát.

## 6. Ví dụ Python Linux: abortive close bằng SO_LINGER

Trên Linux, có thể mô phỏng abortive close bằng cách đặt SO_LINGER với bật linger và timeout bằng 0 rồi đóng socket. Kernel thường phát RST thay vì thực hiện close có trật tự cho kết nối đó.

Server server_reset.py:

~~~python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 9101))
    listener.listen(1)
    print("listening on 9101")

    conn, peer = listener.accept()
    with conn:
        print("accepted", peer)
        try:
            while True:
                data = conn.recv(4096)
                if data == b"":
                    print("orderly EOF")
                    break
                print("received", repr(data))
        except ConnectionResetError as exc:
            print("connection reset by peer:", exc)
~~~

Client client_reset.py:

~~~python
import socket
import struct

sock = socket.create_connection(("127.0.0.1", 9101), timeout=3)
sock.sendall(b"data before abortive close\n")

# Linux-specific layout for struct linger: two native integers.
sock.setsockopt(
    socket.SOL_SOCKET,
    socket.SO_LINGER,
    struct.pack("ii", 1, 0),
)
sock.close()
print("client performed abortive close")
~~~

Chạy server trước, sau đó chạy client:

~~~bash
python3 server_reset.py
python3 client_reset.py
~~~

Đây là ví dụ dành cho Linux và môi trường lab. Layout struct linger và hành vi chi tiết có thể khác theo hệ điều hành/runtime. Trên nền tảng khác, hãy kiểm tra tài liệu socket API của nền tảng đó. Nếu server đọc được payload trước khi nhận RST hay nhận reset ngay phụ thuộc thời điểm packet đến và lịch xử lý; điểm cần xác minh là packet capture có RST và server có thể báo reset.

Không dùng abortive close cho dữ liệu nghiệp vụ cần bảo đảm đã được peer xử lý. Hãy dùng protocol response/acknowledgment ở tầng ứng dụng nếu cần xác nhận kết quả.

## 7. Nhận biết RST bằng Wireshark và tcpdump

Wireshark:

~~~text
tcp.flags.reset == 1
~~~

tcpdump:

~~~bash
sudo tcpdump -nn -tttt -i lo 'tcp port 9101 and (tcp[tcpflags] & tcp-rst != 0)'
~~~

RST thường xuất hiện với cờ ACK hoặc một tổ hợp cờ phụ thuộc trạng thái. Đừng chỉ dựa vào một mẫu flag cố định; kiểm tra cờ RST, tuple, sequence/acknowledgment number và thời điểm.

Nếu thấy RST ngay sau SYN, có thể port bị từ chối hoặc một middlebox chủ động reset. Nếu RST xuất hiện sau khi đã truyền payload, kiểm tra ứng dụng đóng abortive, protocol error, timeout hoặc thiết bị trung gian. Capture hai đầu giúp xác định RST xuất phát từ host nào.

## 8. Mất mạng im lặng khác với FIN và RST

Khi packet bị drop im lặng, thiết bị mạng không gửi thông báo TCP close. Sender không biết chắc packet đã mất ngay lập tức. TCP thường retransmit cùng vùng sequence space nếu dữ liệu chưa được ACK; nếu SYN bị drop, client có thể retransmit SYN. Nếu ACK bị drop, sender có thể gửi lại dữ liệu đã được receiver nhận trước đó.

Các dấu hiệu thường gặp:

- Không có FIN hoặc RST tại thời điểm sự cố.
- Cùng sequence range xuất hiện nhiều lần.
- ACK number không tiến lên hoặc không quay về sender.
- RTT/RTO và thời gian chờ tăng.
- Ứng dụng hết deadline trước khi TCP stack kết luận kết nối thất bại.
- Cuối cùng socket có thể báo timeout hoặc lỗi kết nối tùy trạng thái và hệ điều hành.

Mất mạng im lặng không nhất thiết có nghĩa toàn bộ kết nối đã biến mất. Có thể chỉ một chiều bị drop, route bị blackhole, firewall dùng DROP, interface mất link hoặc packet bị mất trong queue.

## 9. Phân biệt application timeout với TCP timeout

Một ứng dụng có thể đặt timeout ngắn hơn nhiều so với TCP retransmission timeout:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.settimeout(2.0)
try:
    data = sock.recv(4096)
except socket.timeout:
    print("application read deadline elapsed")
~~~

Nếu recv() timeout sau 2 giây, điều đó chỉ có nghĩa lời gọi blocking đã chờ đủ thời gian mà không nhận được dữ liệu. Socket có thể vẫn ở trạng thái established; TCP kernel vẫn có thể retransmit dữ liệu và tiếp tục chờ ACK sau khi hàm trả timeout.

Phân biệt:

- **Application deadline:** ngân sách thời gian do chương trình đặt cho request hoặc thao tác.
- **Socket operation timeout:** giới hạn thời gian blocking của một lời gọi socket trong API có hỗ trợ.
- **TCP RTO:** timer do TCP stack tính để retransmit segment chưa được xác nhận.
- **Connection failure detection:** quyết định của TCP stack hoặc ứng dụng rằng kết nối không còn sử dụng được.

Không tự động đóng socket sau một lần socket.timeout trừ khi protocol và policy ứng dụng yêu cầu. Nếu request đã hết hạn, ứng dụng có thể hủy request, đánh dấu kết nối không còn hữu ích hoặc tiếp tục dùng socket tùy thiết kế.

## 10. Mô phỏng mất packet trong network namespace Linux

Để thử silent drop mà không làm gián đoạn mạng của máy thật, tạo hai Linux network namespace nối bằng cặp virtual Ethernet. tc netem sẽ áp dụng packet loss trên interface ảo nằm trong namespace. Không áp dụng netem loss 100% lên interface vật lý hoặc lo của host đang dùng.

### 10.1. Tạo hai namespace và veth

~~~bash
sudo ip netns add ns-client
sudo ip netns add ns-server

sudo ip link add veth-c type veth peer name veth-s
sudo ip link set veth-c netns ns-client
sudo ip link set veth-s netns ns-server

sudo ip -n ns-client addr add 10.203.0.1/24 dev veth-c
sudo ip -n ns-server addr add 10.203.0.2/24 dev veth-s

sudo ip -n ns-client link set lo up
sudo ip -n ns-server link set lo up
sudo ip -n ns-client link set veth-c up
sudo ip -n ns-server link set veth-s up
~~~

Hai namespace có mạng riêng và kết nối trực tiếp qua veth. Địa chỉ 10.203.0.1 và 10.203.0.2 chỉ dùng trong lab.

### 10.2. Xác minh đường đi trước khi gây loss

~~~bash
sudo ip netns exec ns-client ping -c 2 10.203.0.2
sudo ip netns exec ns-client ip addr show
sudo ip netns exec ns-server ip addr show
~~~

Ping thành công xác nhận đường ICMP cơ bản trong lab. Nếu ping bị chặn, vẫn có thể kiểm tra TCP bằng listener; không được nhầm ICMP policy với TCP service state.

### 10.3. Chạy một TCP connection có thể giữ mở

Để bật packet loss sau handshake, dùng một server/client giữ kết nối mở thay vì client FIN ở phần trước. Tạo server_hold.py:

~~~python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("10.203.0.2", 9100))
    listener.listen(1)
    print("listening on 10.203.0.2:9100")

    conn, peer = listener.accept()
    with conn:
        print("accepted", peer)
        while True:
            data = conn.recv(4096)
            if data == b"":
                print("peer closed orderly")
                break
            print("received", repr(data))
            conn.sendall(b"echo:" + data)
~~~

Tạo client_hold.py:

~~~python
import socket

sock = socket.create_connection(("10.203.0.2", 9100), timeout=5)
sock.settimeout(5)

try:
    sock.sendall(b"baseline\n")
    print("baseline response:", sock.recv(4096))

    input("Apply tc netem in another terminal, then press Enter: ")
    sock.sendall(b"after-loss\n")
    try:
        print("response during loss:", sock.recv(4096))
    except socket.timeout:
        print("application read timed out; TCP socket may still be established")

    input("Remove tc netem in another terminal, then press Enter: ")
    sock.settimeout(15)
    try:
        print("response after recovery:", sock.recv(4096))
    except socket.timeout:
        print("no response after recovery; inspect TCP state and packet capture")
finally:
    sock.close()
~~~

Chạy hai chương trình trong namespace tương ứng:

~~~bash
sudo ip netns exec ns-server python3 server_hold.py
sudo ip netns exec ns-client python3 client_hold.py
~~~

Client nhận response baseline trước, sau đó dừng tại prompt để bạn bật qdisc. Khi packet loss được bật, client gửi thêm dữ liệu và có thể timeout ở lần recv nhưng vẫn giữ socket mở. Sau khi gỡ qdisc, TCP có thể retransmit dữ liệu chưa được ACK và client có thể nhận response trễ. Thời gian phục hồi phụ thuộc RTO, retry state và hệ điều hành; không coi 15 giây là bảo đảm phục hồi.

### 10.4. Áp dụng packet loss sau khi kết nối đã established

Trước hết tạo một TCP connection đang mở và xác minh có thể gửi/nhận dữ liệu. Sau đó, trong terminal khác, drop packet egress ở interface client:

~~~bash
sudo ip netns exec ns-client tc qdisc add dev veth-c root netem loss 100%
~~~

Để mô phỏng mất cả hai chiều:

~~~bash
sudo ip netns exec ns-server tc qdisc add dev veth-s root netem loss 100%
~~~

Khi client_hold.py đang dừng ở prompt, áp dụng qdisc trên interface client rồi tiếp tục. Client gửi payload mới; server sẽ không nhận được packet bị drop, client không nhận ACK/response và TCP có thể retransmit. Vì qdisc được áp dụng sau khi connection established, ta đang quan sát một kết nối đang hoạt động gặp blackhole thay vì chỉ kiểm tra SYN ban đầu.

Kiểm tra qdisc:

~~~bash
sudo ip netns exec ns-client tc -s qdisc show dev veth-c
sudo ip netns exec ns-server tc -s qdisc show dev veth-s
~~~

Counter drop giúp xác nhận qdisc đã loại packet. Đây là mô phỏng loss trong lab, không phải bằng chứng về một lỗi trên mạng production.

### 10.5. Gỡ packet loss và dọn namespace

Gỡ qdisc sau thử nghiệm:

~~~bash
sudo ip netns exec ns-client tc qdisc del dev veth-c root
sudo ip netns exec ns-server tc qdisc del dev veth-s root
~~~

Sau khi dừng process trong namespace, xóa namespace:

~~~bash
sudo ip netns del ns-client
sudo ip netns del ns-server
~~~

Khi namespace bị xóa, interface veth thuộc namespace đó cũng được giải phóng. Nếu tc qdisc del báo không có qdisc, kiểm tra tc -s qdisc show; có thể qdisc đã được gỡ trước đó.

## 11. Bắt packet trong lab namespace

Có thể chạy tcpdump bên trong từng namespace:

~~~bash
# Capture phía client
sudo ip netns exec ns-client tcpdump -nn -i veth-c 'tcp port 9100'

# Capture phía server
sudo ip netns exec ns-server tcpdump -nn -i veth-s 'tcp port 9100'
~~~

Nếu cần lưu PCAP:

~~~bash
sudo ip netns exec ns-client tcpdump -nn -i veth-c 'tcp port 9100' -s 0 -w client-side.pcap
sudo ip netns exec ns-server tcpdump -nn -i veth-s 'tcp port 9100' -s 0 -w server-side.pcap
~~~

So sánh hai capture:

- Client thấy retransmission nhưng server không thấy packet tương ứng: packet có thể bị drop trên chiều client-to-server.
- Server thấy payload nhưng client không thấy ACK/response: kiểm tra chiều server-to-client.
- Cả hai phía thấy FIN/ACK: close có trật tự đã đi qua điểm capture.
- Một phía thấy RST phát ra: xác định host/interface gửi reset và thời điểm.
- Không có packet mới ở cả hai capture: kiểm tra ứng dụng có thực sự gọi send hay chưa, filter và trạng thái process.

Capture ở interface veth có thể thấy packet tại điểm khác với qdisc drop tùy hook/kernel; đối chiếu qdisc counters để xác nhận packet đã bị loại.

## 12. Firewall DROP và REJECT khác nhau

Firewall có thể xử lý packet theo hai cách dễ nhầm:

- **DROP:** loại packet im lặng, không gửi thông báo transport về sender. TCP có thể retransmit và chờ timeout.
- **REJECT:** từ chối chủ động và có thể trả ICMP error hoặc TCP RST tùy protocol/rule. Sender thường phát hiện nhanh hơn.

Với TCP, một firewall REJECT bằng TCP reset có thể tạo RST giống như endpoint từ chối kết nối. Packet capture ở nhiều điểm giúp xác định reset đến từ server thật hay middlebox.

Trong lab, nếu dùng nftables/iptables, chỉ thêm rule trong namespace thử nghiệm hoặc môi trường được cô lập. Không thay đổi firewall của host đang truy cập từ xa nếu chưa có console/rollback vì một rule DROP có thể cắt chính phiên quản trị.

## 13. UDP khi mạng mất im lặng

UDP không có FIN, RST, sequence-based ACK hoặc retransmission ở transport. Nếu datagram bị drop:

- Sender có thể không nhận được lỗi nào và sendto() vẫn trả số byte đã được hệ điều hành chấp nhận.
- Receiver không thấy datagram.
- Nếu ứng dụng chờ response, nó có thể timeout theo deadline riêng.
- Nếu protocol có sequence number, receiver có thể phát hiện gap khi datagram sau đến.
- Nếu protocol không có sequence/response, ứng dụng có thể không biết datagram đã mất.

Ví dụ Python:

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.settimeout(2.0)

try:
    sock.sendto(b"probe", ("127.0.0.1", 9200))
    print("datagram accepted by local socket API")
    data, peer = sock.recvfrom(2048)
    print("response from", peer, ":", data)
except socket.timeout:
    print("no UDP response before application deadline")
finally:
    sock.close()
~~~

Thông báo “accepted by local socket API” chỉ nói rằng lời gọi gửi không báo lỗi cục bộ. Nó không xác nhận receiver đã nhận datagram. Timeout ở ví dụ là timeout chờ response do ứng dụng đặt.

## 14. So sánh dấu hiệu FIN, RST và silent drop

| Dấu hiệu | FIN có trật tự | RST | Silent drop |
|---|---|---|---|
| Packet kết thúc | FIN và ACK | RST | Không có FIN/RST do loss |
| recv() TCP | Cuối cùng trả b"" sau khi đọc hết byte | Thường ném reset error | Có thể tiếp tục chờ hoặc timeout |
| TCP retransmission | FIN có thể được retransmit nếu ACK mất | Thường không tiếp tục stream sau reset | Data/SYN/ACK có thể retransmit |
| Socket state | Teardown theo state machine | Bị reset/đóng nhanh | Có thể vẫn ESTABLISHED một thời gian |
| Ứng dụng | Có thể xử lý EOF như kết thúc request | Xử lý lỗi kết nối | Cần deadline và logic retry/reconnect |
| Packet capture | Nhìn thấy FIN | Nhìn thấy RST | Thấy retransmission hoặc khoảng im lặng; có thể không thấy packet ở điểm drop |

Một FIN cũng có thể bị mất trên đường truyền và được retransmit; vì vậy “có retransmission” không đồng nghĩa silent drop duy nhất. Phải xem packet flags và trình tự sự kiện.

## 15. Đọc trạng thái socket bằng ss

Trên Linux, xem TCP socket:

~~~bash
ss -tin
ss -tan state established
ss -tan state time-wait
ss -tan state close-wait
~~~

Trong network namespace:

~~~bash
sudo ip netns exec ns-client ss -tin
sudo ip netns exec ns-server ss -tin
~~~

Các trạng thái hữu ích:

- **ESTAB:** kết nối đang established theo TCP stack.
- **FIN-WAIT-1 / FIN-WAIT-2:** phía local đã gửi FIN và đang chờ tiến trình đóng tiếp.
- **CLOSE-WAIT:** local đã nhận FIN và đang chờ ứng dụng đóng socket.
- **TIME-WAIT:** giữ trạng thái sau active close để xử lý segment cũ và retransmission ACK cuối.
- **CLOSED:** không còn connection state hoạt động.

Nếu ứng dụng gọi recv() timeout nhưng ss vẫn cho thấy ESTAB, điều đó phù hợp với application timeout trên một socket chưa bị TCP kết thúc. Nếu CLOSE-WAIT tồn tại lâu, kiểm tra ứng dụng đã nhận EOF nhưng quên close socket hay chưa.

## 16. Xử lý timeout, retry và reconnect

Khi ứng dụng gặp timeout:

1. Xác định timeout thuộc một lần recv(), một request hay toàn bộ session.
2. Kiểm tra socket còn sử dụng được hay đã nhận reset/EOF.
3. Nếu retry request, dùng request ID hoặc idempotency key để tránh thực hiện tác vụ hai lần.
4. Dùng backoff và jitter để tránh nhiều client reconnect cùng lúc.
5. Đặt giới hạn retry và deadline tổng thể.
6. Khi reconnect, tạo connection state mới; không tái sử dụng framing/buffer cũ nếu stream trước đã bị reset.
7. Ghi nhận nguyên nhân quan sát được (FIN, RST, timeout, errno) riêng với giả thuyết nguyên nhân mạng.

Không tự động retry mọi thao tác. Một request có thể đã được server xử lý nhưng response bị mất; retry không có idempotency có thể tạo tác dụng phụ lặp lại.

## 17. Chẩn đoán bằng Wireshark

Display filter:

~~~text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.flags.syn == 1
~~~

Khi phân tích:

- Lọc đúng tcp.stream để tránh trộn nhiều kết nối.
- Xem tuple và hướng truyền.
- Đối chiếu sequence range của retransmission.
- Xác định FIN/RST phát ra từ phía nào.
- Kiểm tra ACK có tiến lên sau payload không.
- So sánh timestamp giữa packet và application log.
- Kiểm tra capture drop và offload trước khi kết luận packet không xuất hiện.

Nếu capture chỉ có ở một phía, một packet không xuất hiện có thể do capture point hoặc capture loss. Khi có thể, thu đồng thời ở client và server với đồng hồ đủ đồng bộ hoặc dùng timestamp tương đối trong từng capture.

## 18. Các lỗi diễn giải thường gặp

- **“recv() timeout nghĩa peer đã đóng.”** Timeout chỉ kết thúc lần chờ; EOF mới là recv() trả b"".
- **“FIN đóng cả hai chiều ngay lập tức.”** FIN đóng chiều gửi của bên phát; peer có thể tiếp tục gửi response.
- **“RST và FIN tương đương.”** FIN là close có trật tự; RST hủy trạng thái kết nối.
- **“Silent drop sẽ gửi lỗi về ngay.”** DROP không gửi thông báo; TCP cần retransmit và chờ timeout.
- **“Một lần sendall() thành công nghĩa peer đã xử lý.”** Nó chỉ báo dữ liệu đã được chấp nhận bởi socket API/kernel cục bộ.
- **“SO_LINGER bằng 0 là portable.”** Cách biểu diễn và hành vi abortive close phụ thuộc nền tảng; ví dụ Python trên đây hướng đến Linux.
- **“Một lần socket timeout làm TCP connection đóng.”** Socket có thể vẫn established và TCP tiếp tục retry ở kernel.
- **“UDP có FIN/RST.”** UDP header không có các cờ này; ứng dụng phải tự định nghĩa session/liveness nếu cần.
- **“Không thấy packet trong capture chứng minh packet chưa rời sender.”** Capture có thể bị drop hoặc đặt ở điểm không quan sát được packet.
- **“Có retransmission chắc chắn do packet loss.”** Reordering, ACK loss và capture artifacts cũng có thể tạo dấu hiệu tương tự.

## 19. Checklist thực hành lab

1. Tạo TCP server/client trên loopback hoặc network namespace cô lập.
2. Chạy kịch bản shutdown(SHUT_WR) và xác nhận server đọc được EOF.
3. Capture FIN/ACK ở hai chiều và đối chiếu với log server/client.
4. Chạy kịch bản abortive close trên Linux bằng SO_LINGER zero timeout.
5. Xác nhận RST trong capture và reset error ở phía peer.
6. Tạo hai network namespace cùng cặp veth.
7. Thiết lập TCP connection trước khi bật packet loss.
8. Áp dụng tc netem loss 100% trên veth trong namespace lab.
9. Quan sát retransmission, ACK không tiến lên và application timeout.
10. Gỡ qdisc, dừng process và xóa namespace.
11. Lặp lại với UDP để thấy sendto() không có ACK transport và receiver có thể không nhận.
12. Ghi rõ khác biệt giữa packet evidence, socket result và application result.

## 20. Ghi nhớ

FIN là tín hiệu đóng có trật tự theo một chiều TCP; sau khi đọc hết dữ liệu trước FIN, recv() trả b"". RST hủy kết nối đột ngột và thường khiến thao tác I/O báo reset error. Silent drop không gửi FIN/RST; TCP có thể retransmit và giữ socket established cho đến khi ứng dụng deadline hoặc TCP retry hết hạn. Một application timeout không tự chứng minh TCP connection đã chết.

Dùng loopback cho ví dụ FIN, một lab Linux/network namespace riêng cho packet loss, và SO_LINGER zero timeout trên Linux để quan sát RST. Kết hợp packet capture hai phía, ss, socket API và log ứng dụng để phân biệt transport teardown với request timeout. UDP không có FIN/RST/retransmission ở transport; muốn phát hiện mất datagram hoặc peer liveness, ứng dụng cần sequence number, response, deadline và retry policy riêng.
