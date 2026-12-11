# Theo dõi vòng đời TCP từ bắt tay tới đóng kết nối

TCP connection đi qua các trạng thái từ lúc client gửi SYN đến khi hai đầu trao đổi FIN/ACK và giải phóng tài nguyên. Bài thực hành này quan sát handshake, ESTABLISHED, trao đổi byte, half-close, TIME_WAIT và RST bằng socket state, packet capture và một TCP client/server nhỏ.

## 1. Vòng đời TCP

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> LISTEN: Server bind() / listen()
    CLOSED --> SYN_SENT: Client connect() / SYN
    LISTEN --> SYN_RECEIVED: Nhận SYN
    SYN_SENT --> ESTABLISHED: Nhận SYN-ACK, gửi ACK
    SYN_RECEIVED --> ESTABLISHED: Nhận ACK cuối
    ESTABLISHED --> FIN_WAIT_1: Active close
    ESTABLISHED --> CLOSE_WAIT: Nhận FIN
    FIN_WAIT_1 --> FIN_WAIT_2: FIN được ACK
    FIN_WAIT_1 --> CLOSING: FIN đồng thời
    CLOSING --> TIME_WAIT: ACK FIN
    FIN_WAIT_2 --> TIME_WAIT: Nhận FIN, gửi ACK
    CLOSE_WAIT --> LAST_ACK: Ứng dụng đóng socket
    LAST_ACK --> CLOSED: Nhận ACK cuối
    TIME_WAIT --> CLOSED: Hết thời gian chờ
~~~

Không phải kết nối nào cũng đi qua mọi trạng thái. Đường đi phụ thuộc bên chủ động đóng, thứ tự FIN/ACK và việc kết nối có bị reset hay không.

## 2. Chuẩn bị và quan sát LISTEN

Bài lab dùng loopback `127.0.0.1` và TCP port `9090`, nên lưu lượng chỉ chạy trên máy hiện tại. Cần Python 3, hai terminal và Wireshark hoặc tcpdump.

Server tạo socket `SOCK_STREAM`, bind vào địa chỉ/cổng rồi gọi listen. Socket này ở trạng thái LISTEN và chờ kết nối. Khi accept thành công, server nhận một connected socket riêng để trao đổi dữ liệu với client.

Linux:

~~~bash
ss -ltnp 'sport = :9090'
~~~

Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 9090
~~~

LISTEN không có nghĩa đã có client kết nối. Nếu không thấy listener, kiểm tra tiến trình server, bind address, port conflict và lỗi khởi động.

## 3. Three-way handshake

Client gọi connect. TCP thực hiện ba bước:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, Seq = x
    S-->>C: SYN + ACK, Seq = y, Ack = x + 1
    C->>S: ACK, Ack = y + 1
    Note over C,S: ESTABLISHED
~~~

- SYN mang Initial Sequence Number của bên gửi.
- SYN-ACK xác nhận SYN của client và gửi sequence number của server.
- ACK cuối xác nhận SYN của server; hai đầu có thể truyền dữ liệu ứng dụng.

SYN tiêu thụ một vị trí trong sequence space nên ACK tăng một. Hai ISN độc lập; không so sánh chúng như cùng một bộ đếm. Trong SYN/SYN-ACK, hai bên có thể thương lượng MSS, Window Scale, SACK Permitted và Timestamp.

Wireshark filter:

~~~text
tcp.port == 9090
tcp.port == 9090 && tcp.flags.syn == 1 && tcp.flags.ack == 0
~~~

Nếu chỉ thấy SYN lặp lại, handshake chưa hoàn tất. Nếu nhận RST, endpoint hoặc thiết bị trung gian từ chối kết nối. Nếu SYN không có phản hồi, kiểm tra listener, firewall, route và đường về.

## 4. ESTABLISHED và dữ liệu

Sau handshake, hai đầu ở ESTABLISHED. TCP cung cấp byte stream có thứ tự, không giữ ranh giới mỗi lần send/recv. Một lần send có thể được chia thành nhiều segment; nhiều lần send có thể được ghép trước khi ứng dụng đọc.

Trong Wireshark, quan sát:

- Sequence Number: vị trí byte đầu tiên trong payload.
- Acknowledgment Number: byte tiếp theo receiver đang chờ.
- TCP Len: số byte payload.
- Window: cửa sổ nhận được quảng bá.
- Flags: ACK, PSH và các flag khác.

ACK xác nhận byte ở tầng TCP, không chứng minh ứng dụng đã xử lý request hoặc commit giao dịch.

## 5. TCP server cho bài lab

Lưu thành `tcp_lifecycle_server.py`:

~~~python
import socket

HOST = "127.0.0.1"
PORT = 9090


def recv_line(conn):
    data = bytearray()
    while b"\n" not in data:
        chunk = conn.recv(1024)
        if not chunk:
            if data:
                raise ConnectionError("incomplete line")
            return None
        data.extend(chunk)
        if len(data) > 4096:
            raise ValueError("line too long")
    line, _, _rest = data.partition(b"\n")
    return bytes(line)


def main():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((HOST, PORT))
        listener.listen(5)
        print("Listening on", HOST, PORT)

        conn, peer = listener.accept()
        with conn:
            conn.settimeout(30)
            print("Accepted", peer)
            request = recv_line(conn)
            if request is None:
                return

            print("Request:", request.decode("utf-8", errors="replace"))
            conn.sendall(b"ACK: request received\n")

            print("Waiting for client FIN")
            while conn.recv(1024):
                pass

            print("recv() returned EOF after peer FIN")
            conn.sendall(b"Server observed your FIN\n")
            print("Closing server socket")


if __name__ == "__main__":
    main()
~~~

Server xử lý một client để packet capture dễ đọc. Newline là delimiter của message trong ví dụ; hàm recv_line vẫn lặp đọc vì recv không đảm bảo trả về đủ một dòng trong một lần gọi.

## 6. TCP client cho bài lab

Lưu thành `tcp_lifecycle_client.py`:

~~~python
import socket

HOST = "127.0.0.1"
PORT = 9090


def read_until_eof(sock):
    chunks = []
    while True:
        chunk = sock.recv(1024)
        if not chunk:
            return b"".join(chunks)
        chunks.append(chunk)


def read_line(sock):
    data = bytearray()
    while b"\n" not in data:
        chunk = sock.recv(1024)
        if not chunk:
            raise ConnectionError("server closed before completing its line")
        data.extend(chunk)
    line, _, _rest = data.partition(b"\n")
    return bytes(line)


def main():
    with socket.create_connection((HOST, PORT), timeout=5) as sock:
        sock.settimeout(30)
        print("Connected:", sock.getsockname(), "->", sock.getpeername())
        sock.sendall(b"hello from client\n")
        print("Server:", read_line(sock).decode("utf-8", errors="replace"))

        input("Press Enter to half-close the client write side...")
        sock.shutdown(socket.SHUT_WR)
        print("Client sent FIN; still waiting for server data")

        final_data = read_until_eof(sock)
        print("Final data:", final_data.decode("utf-8", errors="replace"))


if __name__ == "__main__":
    main()
~~~

Client dùng `shutdown(socket.SHUT_WR)` để đóng chiều gửi nhưng tiếp tục nhận. Đây là half-close.

## 7. Chạy và quan sát ESTABLISHED

Terminal 1:

~~~bash
python tcp_lifecycle_server.py
~~~

Terminal 2:

~~~bash
python tcp_lifecycle_client.py
~~~

Khi client dừng ở prompt Enter, xem socket state.

Linux:

~~~bash
ss -tanp '( sport = :9090 or dport = :9090 )'
ss -tan state established
~~~

Windows:

~~~powershell
Get-NetTCPConnection -LocalPort 9090 |
  Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State
~~~

Trong Wireshark, dùng `tcp.port == 9090` rồi chọn Follow → TCP Stream để xem byte stream hai chiều.

## 8. Half-close và FIN

Sau khi nhấn Enter, client gọi shutdown write và gửi FIN. FIN chỉ đóng chiều gửi của client; chiều server → client vẫn có thể truyền dữ liệu.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: FIN, ACK
    S-->>C: ACK
    Note over S: recv() trả EOF
    S-->>C: Payload cuối
    S-->>C: FIN, ACK
    C->>S: ACK
    Note over C: TIME_WAIT
~~~

Các trạng thái thường gặp:

- Client active close: ESTABLISHED → FIN_WAIT_1.
- FIN của client được ACK: FIN_WAIT_1 → FIN_WAIT_2.
- Server nhận FIN: ESTABLISHED → CLOSE_WAIT.
- Server đóng socket và gửi FIN: CLOSE_WAIT → LAST_ACK.
- Server nhận ACK cuối: LAST_ACK → CLOSED.
- Client nhận FIN của server và ACK: FIN_WAIT_2 → TIME_WAIT.
- TIME_WAIT hết thời gian chờ: CLOSED.

Server vẫn có thể gửi dữ liệu sau khi nhận FIN vì FIN kết thúc một chiều byte stream, không đóng ngay chiều ngược lại.

## 9. TIME_WAIT

Bên active close thường đi vào TIME_WAIT sau khi gửi ACK cuối. Trạng thái này có hai mục đích chính:

1. Có thể gửi lại ACK cuối nếu FIN của peer được truyền lại.
2. Ngăn segment cũ của kết nối trước gây nhầm lẫn với kết nối mới dùng lại cùng cặp địa chỉ/cổng trong một khoảng thời gian.

Linux:

~~~bash
ss -tan state time-wait
~~~

Windows:

~~~powershell
Get-NetTCPConnection -State TimeWait
~~~

TIME_WAIT là trạng thái bình thường, không tự động là socket leak. Nếu số lượng lớn, xem tốc độ tạo/đóng kết nối, bên nào active close và khả năng reuse connection. Thời gian cụ thể phụ thuộc quy tắc TCP và hệ điều hành.

## 10. RST và đóng bất thường

FIN là đóng có trật tự một chiều. RST reset hoặc từ chối kết nối. RST có thể xuất hiện khi kết nối đến port không có listener, ứng dụng abort socket hoặc thiết bị trung gian chủ động reset theo policy.

Wireshark filter:

~~~text
tcp.port == 9090 && tcp.flags.reset == 1
~~~

Khi thấy RST, xác định packet đến từ endpoint nào, thời điểm nào và đối chiếu packet trước đó với log ứng dụng. RST không giải thích nguyên nhân nghiệp vụ cụ thể. Dữ liệu chưa đọc có thể bị mất đối với ứng dụng khi kết nối bị reset.

## 11. TCP state cần nhận biết

| State | Ý nghĩa | Thường thấy ở |
|---|---|---|
| CLOSED | Không có kết nối đang hoạt động | Ban đầu/cuối |
| LISTEN | Chờ SYN | Server |
| SYN_SENT | Đã gửi SYN, chờ phản hồi | Client |
| SYN_RECEIVED | Đã nhận SYN, gửi SYN-ACK | Server |
| ESTABLISHED | Có thể trao đổi byte | Cả hai đầu |
| FIN_WAIT_1 | Đã gửi FIN, chờ ACK/FIN | Active closer |
| FIN_WAIT_2 | FIN đã được ACK, chờ FIN peer | Active closer |
| CLOSE_WAIT | Đã nhận FIN, ứng dụng chưa đóng socket | Passive closer |
| CLOSING | FIN hai chiều gần đồng thời | Cả hai đầu |
| LAST_ACK | Đã gửi FIN, chờ ACK cuối | Passive closer |
| TIME_WAIT | Chờ hết thời gian bảo vệ | Thường active closer |

CLOSE_WAIT kéo dài thường cho thấy ứng dụng đã nhận EOF nhưng chưa đóng socket cục bộ hoặc đang kẹt cleanup. TIME_WAIT nhiều thường liên quan đến tốc độ tạo/đóng kết nối; hai trạng thái này có ý nghĩa khác nhau.

## 12. Wireshark filters và packet checklist

~~~text
# Tất cả packet của lab
tcp.port == 9090

# SYN mở kết nối
tcp.port == 9090 && tcp.flags.syn == 1 && tcp.flags.ack == 0

# SYN-ACK
tcp.port == 9090 && tcp.flags.syn == 1 && tcp.flags.ack == 1

# FIN
tcp.port == 9090 && tcp.flags.fin == 1

# RST
tcp.port == 9090 && tcp.flags.reset == 1

# Segment có payload
tcp.port == 9090 && tcp.len > 0

# Retransmission
tcp.port == 9090 && tcp.analysis.retransmission
~~~

Đọc chuỗi packet:

| Pha | Hướng | Flag | Xác nhận |
|---|---|---|---|
| Handshake 1 | Client → Server | SYN | Client mở kết nối |
| Handshake 2 | Server → Client | SYN, ACK | Server xác nhận SYN |
| Handshake 3 | Client → Server | ACK | Kết nối thiết lập |
| Request/response | Hai chiều | ACK, có thể PSH | Payload được chuyển |
| Client half-close | Client → Server | FIN, ACK | Client không gửi thêm |
| ACK FIN | Server → Client | ACK | FIN được xác nhận |
| Server close | Server → Client | FIN, ACK | Server đóng chiều gửi |
| Final ACK | Client → Server | ACK | Client xác nhận FIN |

PSH không phải dấu kết thúc message. TCP stream vẫn cần framing ở tầng ứng dụng.

## 13. tcpdump và socket state

Linux capture loopback:

~~~bash
# Xem trực tiếp
sudo tcpdump -ni lo -nn -tttt -vv 'tcp port 9090'

# Lưu pcap
sudo tcpdump -ni lo -s 0 -w tcp-lifecycle.pcap 'tcp port 9090'
~~~

Nếu chạy trên giao diện khác, thay `lo` bằng interface tương ứng. Trên Windows, chọn Npcap Loopback Adapter trong Wireshark.

Các lệnh Linux:

~~~bash
ss -ltnp 'sport = :9090'
ss -tanp '( sport = :9090 or dport = :9090 )'
ss -tan state established
ss -tan state close-wait
ss -tan state time-wait
ss -tin
~~~

Các lệnh Windows:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 9090
Get-NetTCPConnection -LocalPort 9090 |
  Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State
Get-NetTCPConnection -State TimeWait
~~~

Socket state thay đổi nhanh. Để quan sát ESTABLISHED, giữ client ở prompt Enter. Để quan sát TIME_WAIT, kiểm tra ngay sau khi hai đầu đóng; trạng thái có thể hết trước khi lệnh chạy.

## 14. Các biến thể đóng kết nối

- **Server active close:** nếu server gửi FIN trước, server có thể đi vào FIN_WAIT và TIME_WAIT; client nhận FIN rồi qua CLOSE_WAIT/LAST_ACK.
- **Simultaneous close:** hai đầu gửi FIN gần đồng thời; CLOSING có thể xuất hiện.
- **Reset:** RST kết thúc kết nối bất thường thay cho FIN/ACK.
- **Half-close:** một chiều đã FIN nhưng chiều còn lại vẫn có thể gửi dữ liệu.
- **Application không đọc hết:** đóng socket khi còn dữ liệu chưa đọc có thể dẫn đến reset tùy điều kiện và hệ điều hành.

Ứng dụng nên xử lý EOF, đọc/ghi theo protocol và đóng socket theo thứ tự được đặc tả.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| SYN-ACK nghĩa ứng dụng đã xử lý request | SYN-ACK chỉ phản hồi handshake TCP |
| TCP ACK nghĩa request đã commit | ACK xác nhận byte ở tầng TCP, không xác nhận nghiệp vụ |
| Một send tương ứng một segment | TCP là byte stream; stack có thể chia/gộp |
| FIN đóng ngay cả hai chiều | FIN đóng chiều gửi của bên phát |
| CLOSE_WAIT kéo dài là TIME_WAIT | CLOSE_WAIT là ứng dụng chưa đóng sau khi peer FIN; TIME_WAIT là trạng thái bảo vệ sau đóng |
| TIME_WAIT luôn là leak | TIME_WAIT là trạng thái TCP bình thường |
| RST tương đương FIN | RST abort kết nối; FIN là đóng có trật tự |
| PSH là dấu kết thúc message | PSH không thay thế framing |
| Không thấy TIME_WAIT trong capture nghĩa là không có | TIME_WAIT là socket state, không phải packet riêng |

## 16. Checklist thực hành

- [ ] Bắt capture trước khi client connect.
- [ ] Server xuất hiện ở LISTEN trên port 9090.
- [ ] Quan sát SYN, SYN-ACK và ACK.
- [ ] Xác nhận ESTABLISHED ở hai đầu.
- [ ] Quan sát request và response payload.
- [ ] Client gọi shutdown write và gửi FIN.
- [ ] Server recv nhận EOF.
- [ ] Server gửi dữ liệu cuối sau FIN của client.
- [ ] Quan sát FIN của server và ACK cuối.
- [ ] Kiểm tra client active close đi vào TIME_WAIT.
- [ ] Phân biệt FIN/ACK với RST.
- [ ] Đối chiếu capture, socket state và log ứng dụng.

## 17. Tự kiểm tra

1. **Server ở LISTEN nhưng chưa có client:** chưa có kết nối ESTABLISHED.
2. **Client nhận SYN-ACK:** server phản hồi; client cần ACK cuối.
3. **ACK tăng một sau SYN:** SYN tiêu thụ một vị trí sequence space.
4. **Hai lần sendall được đọc bằng một recv:** hợp lệ vì TCP không giữ ranh giới lần gửi.
5. **Client gọi shutdown(SHUT_WR):** client gửi FIN nhưng vẫn nhận được dữ liệu.
6. **Server recv trả b"":** peer đóng chiều gửi; server vẫn có thể gửi chiều ngược lại.
7. **CLOSE_WAIT tồn tại lâu:** kiểm tra ứng dụng có đóng socket sau EOF không.
8. **Active closer ở TIME_WAIT:** hành vi bình thường để bảo vệ kết nối cũ và ACK cuối.
9. **Capture thấy RST:** điều tra reset/abort và packet trước đó.
10. **Không thấy TIME_WAIT trong pcap:** kiểm tra socket table; TIME_WAIT không phải một packet riêng.

Sau bài lab, hãy đọc được chuỗi LISTEN → SYN/SYN-ACK/ACK → ESTABLISHED → dữ liệu → FIN/ACK → TIME_WAIT. Packet capture cho biết TCP đã trao đổi gì; socket table cho biết kernel đang giữ trạng thái nào; log ứng dụng cho biết chương trình đã xử lý dữ liệu đến đâu.
