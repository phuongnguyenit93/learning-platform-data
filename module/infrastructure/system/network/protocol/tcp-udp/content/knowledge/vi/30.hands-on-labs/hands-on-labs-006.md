# Xây UDP echo có số thứ tự và thống kê mất gói

UDP gửi datagram độc lập và không tự xác nhận rằng bên nhận đã nhận hoặc xử lý dữ liệu. Một lời gọi sendto() thành công chỉ cho biết hệ điều hành chấp nhận datagram để gửi; ứng dụng không nhận được ACK transport như TCP. Nếu cần biết datagram nào đã quay về, ứng dụng phải tự đưa thông tin nhận diện vào payload và định nghĩa timeout cùng cách thống kê.

Trong bài thực hành này, bạn xây một UDP echo server và một client Python. Client gắn số thứ tự cùng timestamp vào từng datagram, gửi một loạt packet rồi chờ echo. Server có thể cố ý bỏ qua mỗi datagram thứ N để mô phỏng mất gói. Client dùng số thứ tự để tính số echo duy nhất nhận được, số echo bị thiếu, datagram trùng, datagram đến sai thứ tự và RTT.

Kết quả “mất echo” là phép đo vòng đi-về của bài lab. Nếu không nhận được echo, nguyên nhân có thể là request mất trên đường tới server, server cố ý drop, server quá tải hoặc response mất trên đường về. Chỉ quan sát ở client không đủ để xác định chính xác chiều nào mất gói; ta sẽ đối chiếu log server và packet capture.

## Mục tiêu

Sau bài thực hành, bạn có thể:

- Xây UDP echo server nhận và gửi lại nguyên payload.
- Tạo header ứng dụng chứa sequence number và timestamp.
- Gửi nhiều datagram mà không chờ từng echo một.
- Đếm echo duy nhất, echo bị thiếu, duplicate và out-of-order.
- Tính tỷ lệ echo bị thiếu và RTT trung bình, nhỏ nhất, lớn nhất.
- Mô phỏng mất datagram có kiểm soát ở server.
- Bắt và lọc UDP traffic bằng tcpdump và Wireshark.
- Giải thích giới hạn của thống kê mất gói ở tầng ứng dụng.
- So sánh UDP echo với độ tin cậy và retransmission tích hợp của TCP.

## 1. Thiết kế giao thức echo

Một UDP datagram trong bài lab có payload gồm hai trường:

| Trường | Kích thước | Ý nghĩa |
|---|---:|---|
| Sequence number | 4 byte | Số thứ tự datagram, bắt đầu từ 0 |
| Timestamp | 8 byte | Thời điểm client gửi, tính bằng monotonic clock |
| Tổng header | 12 byte | Dùng để ghép echo với datagram gốc |

Dùng định dạng struct **!IQ** của Python:

- **!** chọn network byte order (big-endian).
- **I** là unsigned 32-bit integer cho sequence number.
- **Q** là unsigned 64-bit integer cho timestamp nanosecond.

Server không cần hiểu timestamp để echo; nó chỉ trả lại nguyên payload. Client so sánh sequence và timestamp trong echo với dữ liệu đã gửi. Timestamp được đo bằng time.monotonic_ns() trên client, sau đó server phản chiếu đúng giá trị đó. Vì cùng một đồng hồ monotonic của client được dùng ở cả hai phép đo, client có thể tính RTT ngay cả khi server chạy trên máy khác; server không cần đồng bộ đồng hồ với client.

~~~text
Client                                      UDP echo server
  |                                                |
  | seq=0, timestamp=T0 -------------------------->|
  |<-------------------------- echo(seq=0, T0)     |
  |                                                |
  | seq=1, timestamp=T1 -------------------------->|
  |<-------------------------- echo(seq=1, T1)     |
  |                                                |
  | seq=2, timestamp=T2 -------------------------->|
  |<-------------------------- echo(seq=2, T2)     |
  |                                                |
  |      Client thống kê sequence nhận được        |
~~~

UDP không bảo đảm datagram được giao, không bảo đảm thứ tự và cũng không loại bỏ bản sao ở tầng ứng dụng. Vì vậy, client không giả định echo đến theo thứ tự gửi. Nó lưu tập sequence đã nhận để phát hiện duplicate và so sánh sequence hiện tại với sequence lớn nhất đã thấy để đếm out-of-order.

## 2. Chuẩn bị môi trường

Bạn cần:

- Python 3.
- Hai terminal.
- Wireshark hoặc tcpdump để quan sát UDP.
- Quyền bắt gói trên loopback nếu hệ điều hành yêu cầu.

Mặc định bài lab chạy trên 127.0.0.1, UDP port 50007. Traffic không rời máy. Nếu port đang được sử dụng, đổi cùng giá trị trong server, client và capture filter.

Tạo một thư mục riêng cho bài lab, rồi lưu hai chương trình dưới đây thành udp_echo_server.py và udp_echo_client.py.

## 3. Tạo UDP echo server

Server nhận datagram, kiểm tra header 12 byte, tùy chọn drop theo sequence number hoặc trì hoãn phản hồi, rồi echo nguyên payload về đúng địa chỉ nguồn.

~~~python
import argparse
import socket
import struct
import time

HEADER = struct.Struct("!IQ")
MAX_DATAGRAM = 2048

def main():
    parser = argparse.ArgumentParser(description="UDP echo server for packet-loss lab")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=50007)
    parser.add_argument(
        "--drop-every",
        type=int,
        default=0,
        help="Drop each Nth sequence number; 0 disables intentional drops",
    )
    parser.add_argument(
        "--delay-ms",
        type=float,
        default=0.0,
        help="Pause before echoing each received datagram",
    )
    args = parser.parse_args()

    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    if args.drop_every < 0 or args.delay_ms < 0:
        parser.error("drop-every and delay-ms cannot be negative")

    received = 0
    echoed = 0
    intentionally_dropped = 0
    malformed = 0

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((args.host, args.port))
        print(f"UDP echo server listening on {args.host}:{args.port}")
        print(
            f"drop_every={args.drop_every}, "
            f"delay_ms={args.delay_ms}"
        )

        try:
            while True:
                data, address = sock.recvfrom(MAX_DATAGRAM)
                received += 1

                if len(data) != HEADER.size:
                    malformed += 1
                    print(f"Ignore malformed datagram from {address}: {len(data)} bytes")
                    continue

                sequence, sent_ns = HEADER.unpack(data)

                # Sequence bắt đầu từ 0; drop-every 10 sẽ bỏ seq 9, 19, 29...
                if args.drop_every and (sequence + 1) % args.drop_every == 0:
                    intentionally_dropped += 1
                    print(f"Intentionally dropped seq={sequence} from {address}")
                    continue

                if args.delay_ms:
                    time.sleep(args.delay_ms / 1000.0)

                try:
                    sock.sendto(data, address)
                    echoed += 1
                except OSError as error:
                    print(f"Echo failed for seq={sequence}: {error}")

                if received % 100 == 0:
                    print(
                        f"received={received}, echoed={echoed}, "
                        f"intentional_drops={intentionally_dropped}, "
                        f"malformed={malformed}"
                    )

        except KeyboardInterrupt:
            print("\nStopping server...")

    print(
        f"Summary: received={received}, echoed={echoed}, "
        f"intentional_drops={intentionally_dropped}, malformed={malformed}"
    )

if __name__ == "__main__":
    main()
~~~

Các tham số:

- **--host:** địa chỉ bind; mặc định chỉ nhận trên localhost.
- **--port:** UDP port; mặc định 50007.
- **--drop-every N:** bỏ qua các sequence thứ N, 2N, 3N... theo cách đếm từ 1. Giá trị 0 tắt drop chủ động.
- **--delay-ms:** ngủ trước khi echo mỗi datagram. Tham số này mô phỏng server xử lý chậm; nếu gửi nhanh, receive queue của kernel có thể đầy và gây drop ngoài dự kiến.

Server không gửi thông báo lỗi cho mỗi datagram bị drop. Đó là chủ ý: client phải phát hiện echo thiếu bằng timeout, giống cách một ứng dụng UDP phải tự xác định thông điệp chưa được phản hồi.

## 4. Tạo UDP echo client

Client gửi một burst datagram, ghi lại timestamp của từng sequence, sau đó thu echo cho đến khi hết thời gian chờ. Nó không chờ một echo trước khi gửi datagram tiếp theo, nhờ vậy có thể quan sát response đến sai thứ tự hoặc bị lặp nếu đường truyền/implementation tạo ra các tình huống đó.

~~~python
import argparse
import socket
import struct
import time

HEADER = struct.Struct("!IQ")
MAX_DATAGRAM = 2048

def main():
    parser = argparse.ArgumentParser(description="UDP echo client with loss statistics")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=50007)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--interval-ms", type=float, default=2.0)
    parser.add_argument("--timeout-ms", type=float, default=3000.0)
    args = parser.parse_args()

    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    if not 1 <= args.count <= 0xFFFFFFFF:
        parser.error("count must be between 1 and 2^32-1")
    if args.interval_ms < 0 or args.timeout_ms <= 0:
        parser.error("interval-ms must be >= 0 and timeout-ms must be > 0")

    sent_at = {}
    seen = set()
    rtts_ms = []
    duplicates = 0
    out_of_order = 0
    malformed = 0
    unexpected = 0
    highest_sequence = None

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        # UDP connect() chỉ gắn peer mặc định và lọc nguồn nhận;
        # nó không thực hiện TCP-style handshake.
        sock.connect((args.host, args.port))

        print(f"Sending {args.count} UDP datagrams to {args.host}:{args.port}")

        for sequence in range(args.count):
            sent_ns = time.monotonic_ns()
            packet = HEADER.pack(sequence, sent_ns)

            sock.send(packet)
            sent_at[sequence] = sent_ns

            if args.interval_ms and sequence + 1 < args.count:
                time.sleep(args.interval_ms / 1000.0)

        print("All datagrams submitted; collecting echoes...")

        deadline = time.monotonic() + args.timeout_ms / 1000.0

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break

            sock.settimeout(min(0.1, remaining))

            try:
                data = sock.recv(MAX_DATAGRAM)
            except socket.timeout:
                continue
            except OSError as error:
                print(f"Receive error: {error}")
                break

            if len(data) != HEADER.size:
                malformed += 1
                continue

            sequence, echoed_sent_ns = HEADER.unpack(data)

            if sequence not in sent_at:
                unexpected += 1
                continue

            if echoed_sent_ns != sent_at[sequence]:
                unexpected += 1
                continue

            if sequence in seen:
                duplicates += 1
                continue

            if highest_sequence is not None and sequence < highest_sequence:
                out_of_order += 1

            highest_sequence = (
                sequence if highest_sequence is None
                else max(highest_sequence, sequence)
            )
            seen.add(sequence)

            rtt_ms = (time.monotonic_ns() - echoed_sent_ns) / 1_000_000
            rtts_ms.append(rtt_ms)

    missing = sorted(set(sent_at) - seen)
    sent_count = len(sent_at)
    unique_echoes = len(seen)
    loss_percent = (len(missing) / sent_count * 100.0) if sent_count else 0.0

    print("\n--- UDP echo statistics ---")
    print(f"Datagrams sent:       {sent_count}")
    print(f"Unique echoes:        {unique_echoes}")
    print(f"Missing echoes:       {len(missing)} ({loss_percent:.1f}%)")
    print(f"Duplicate echoes:     {duplicates}")
    print(f"Out-of-order echoes:  {out_of_order}")
    print(f"Malformed echoes:     {malformed}")
    print(f"Unexpected echoes:    {unexpected}")

    if rtts_ms:
        average = sum(rtts_ms) / len(rtts_ms)
        print(f"RTT min/avg/max:      {min(rtts_ms):.2f} / {average:.2f} / {max(rtts_ms):.2f} ms")
    else:
        print("RTT min/avg/max:      no echoes received")

    if missing:
        preview = missing[:20]
        suffix = " ..." if len(missing) > len(preview) else ""
        print(f"Missing sequence IDs: {preview}{suffix}")

if __name__ == "__main__":
    main()
~~~

Client dùng UDP socket đã connect() để thiết lập peer mặc định và chỉ nhận datagram từ peer đó theo hành vi của hệ điều hành. Đây không phải handshake TCP; không có SYN/SYN-ACK và không có bảo đảm peer đã sẵn sàng.

Client lưu timestamp theo từng sequence. Khi echo quay lại, nó xác minh sequence và timestamp khớp với datagram đã gửi. Nếu nhận lại sequence đã thấy, nó đếm duplicate. Nếu sequence mới nhỏ hơn sequence lớn nhất đã nhận trước đó, nó đếm out-of-order.

Missing echoes được tính sau khi hết timeout: số sequence đã gửi nhưng chưa nhận được echo duy nhất. Chương trình không tự retransmit datagram; mục tiêu là đo và quan sát hành vi UDP cơ bản.

## 5. Chạy thử không chủ động drop

Mở hai terminal trong thư mục chứa hai file.

**Terminal 1 — khởi động server:**

~~~bash
python udp_echo_server.py
~~~

Server sẽ bind vào 127.0.0.1:50007 và chờ datagram.

**Terminal 2 — chạy client:**

~~~bash
python udp_echo_client.py --count 100 --interval-ms 2 --timeout-ms 3000
~~~

Nếu không có lỗi hoặc drop, kết quả thường gần như:

~~~text
Datagrams sent:       100
Unique echoes:        100
Missing echoes:       0 (0.0%)
Duplicate echoes:     0
Out-of-order echoes:  0
Malformed echoes:     0
Unexpected echoes:    0
RTT min/avg/max:      ...
~~~

Giá trị RTT phụ thuộc máy, tải hệ thống và hệ điều hành. Không dùng số đo localhost làm đại diện cho RTT trên mạng thật.

UDP không bảo đảm rằng mọi lần chạy đều nhận đủ 100 echo. Ngay cả trên localhost, socket buffer, tiến trình bị scheduler trì hoãn hoặc máy quá tải vẫn có thể ảnh hưởng kết quả.

## 6. Mô phỏng mất datagram có kiểm soát

Dừng server bằng Ctrl+C, sau đó chạy lại với --drop-every 10:

~~~bash
python udp_echo_server.py --drop-every 10
~~~

Chạy client:

~~~bash
python udp_echo_client.py --count 100 --interval-ms 2 --timeout-ms 3000
~~~

Server chủ động bỏ các sequence 9, 19, 29... 99 trước khi gửi echo. Nếu không có mất gói bổ sung và timeout đủ dài, client dự kiến nhận 90 echo duy nhất và báo 10 echo thiếu, tương đương 10%.

Ví dụ thống kê:

~~~text
Datagrams sent:       100
Unique echoes:        90
Missing echoes:       10 (10.0%)
Duplicate echoes:     0
Out-of-order echoes:  0
Malformed echoes:     0
Unexpected echoes:    0
Missing sequence IDs: [9, 19, 29, 39, 49, 59, 69, 79, 89, 99]
~~~

Đây là kết quả dự kiến của mô phỏng drop chủ động, không phải số liệu bảo đảm trên mọi lần chạy. Server sẽ in các sequence bị bỏ; đối chiếu log server với danh sách missing ở client để xác nhận các echo thiếu đến từ hành vi drop đã cấu hình.

## 7. Mô phỏng receiver xử lý chậm

Dừng server rồi khởi động với delay:

~~~bash
python udp_echo_server.py --delay-ms 20
~~~

Gửi một burst lớn hơn:

~~~bash
python udp_echo_client.py --count 500 --interval-ms 0 --timeout-ms 5000
~~~

Server ngủ 20 ms trước mỗi echo nên chỉ xử lý một số lượng datagram giới hạn trong một khoảng thời gian. Client gửi nhanh hơn tốc độ server xử lý. Nếu datagram tích tụ trong receive queue của kernel, queue có thể đầy và kernel có thể drop datagram mới.

Thử thay đổi từng tham số:

- Giảm --interval-ms để tăng tốc độ gửi.
- Tăng --count để tạo burst dài hơn.
- Tăng --delay-ms để làm server phản hồi chậm hơn.
- Tăng --timeout-ms để cho server thêm thời gian xử lý và echo.

Không thay đổi tất cả cùng lúc. Ghi lại cấu hình và số liệu để xác định biến nào làm missing echo tăng.

Khác với TCP, UDP không có receive window quảng bá về sender. Nếu receiver không đọc kịp, sender vẫn có thể tiếp tục gửi datagram; ứng dụng cần tự xây dựng rate control, credit, ACK hoặc chính sách drop/retry nếu muốn kiểm soát tải.

## 8. Bắt gói bằng tcpdump

Trên Linux, bắt UDP localhost port 50007:

~~~bash
sudo tcpdump -i lo -nn -s 0 -w udp-echo.pcap 'udp port 50007'
~~~

Trên macOS, interface loopback thường là lo0:

~~~bash
sudo tcpdump -i lo0 -nn -s 0 -w udp-echo.pcap 'udp port 50007'
~~~

Trên Windows, chọn Npcap Loopback Adapter trong Wireshark và dùng capture filter:

~~~text
udp port 50007
~~~

Bắt đầu capture trước khi chạy client. Sau khi client báo cáo thống kê và server đã xử lý xong các datagram còn lại, dừng capture.

Có thể xem nhanh packet trên terminal mà không lưu file:

~~~bash
sudo tcpdump -i lo -nn -vv 'udp port 50007'
~~~

Các trường cần quan sát:

- Source IP/port và destination IP/port.
- UDP length.
- Payload length và nội dung sequence header.
- Số datagram request so với số datagram echo.
- Thời điểm gửi và phản hồi.
- Có sequence nào xuất hiện ở chiều request nhưng không có echo tương ứng không.

## 9. Phân tích trong Wireshark

Mở udp-echo.pcap và dùng display filter:

| Filter | Mục đích |
|---|---|
| udp.port == 50007 | Hiển thị cả request và echo |
| ip.src == 127.0.0.1 && udp.port == 50007 | Lọc packet có source IPv4 là localhost |
| udp.length > 20 | Tìm datagram có kích thước lớn hơn header UDP cộng payload header 12 byte |
| udp.payload | Hiển thị trường payload nếu Wireshark giải mã được |

Với mỗi datagram, mở User Datagram Protocol và Data trong Packet Details. Payload bắt đầu bằng:

- 4 byte đầu: sequence number dạng unsigned 32-bit big-endian.
- 8 byte tiếp theo: timestamp nanosecond dạng unsigned 64-bit big-endian.

Nếu Wireshark hiển thị payload dưới dạng hex, có thể đọc bốn byte đầu để xác định sequence number. Ví dụ sequence 9 có giá trị hex 00 00 00 09.

Để phân biệt request và echo, xem source/destination port. Request đi từ client port tạm thời tới server port 50007; echo đi từ server port 50007 về client port tạm thời.

Khi server chủ động drop sequence 9, bạn vẫn sẽ thấy request seq 9 đi tới server nhưng không thấy echo seq 9 quay về. Nếu request bị mất trước server, server không log sequence đó và capture tại server cũng không thấy request. Nếu response bị mất trên đường về, server log vẫn ghi đã echo nhưng client không nhận được.

## 10. Đọc thống kê và hiểu giới hạn phép đo

Các chỉ số của client có ý nghĩa như sau:

| Chỉ số | Cách tính | Ý nghĩa |
|---|---|---|
| Datagrams sent | Số lần client gửi thành công qua socket API | Số datagram được OS chấp nhận để gửi |
| Unique echoes | Số sequence hợp lệ, chưa thấy trước đó | Số echo duy nhất đã nhận |
| Missing echoes | Số sequence gửi trừ sequence có echo duy nhất | Không nhận được echo trong thời hạn chờ |
| Loss percentage | Missing echoes / sent × 100 | Tỷ lệ echo thiếu theo phép đo vòng đi-về |
| Duplicate echoes | Số echo có sequence đã nhận trước đó | Echo trùng được quan sát |
| Out-of-order echoes | Số echo mới đến với sequence thấp hơn sequence lớn nhất đã thấy | Dấu hiệu response đến sai thứ tự |
| RTT | Thời điểm nhận echo trừ timestamp client gửi | Thời gian vòng đi-về của datagram được echo |

Một echo thiếu không cho biết chính xác request hay response bị mất. Để phân biệt, cần log server và capture ở hai đầu. Trong bài mô phỏng, --drop-every cho phép xác nhận server cố ý bỏ request nào.

Một echo nhận được sau khi client đã hết timeout sẽ không xuất hiện trong thống kê cuối của lần chạy đó. Nếu server xử lý quá chậm, client có thể đánh dấu sequence là missing dù echo vẫn đang trên đường về. Tăng timeout hoặc giảm tốc độ gửi để kiểm tra giả thuyết này.

Duplicate echo có thể xuất hiện nếu ứng dụng tầng trên retry request và server echo lại nhiều lần, hoặc mạng/thiết bị tạo bản sao. Chương trình hiện tại không retry, nhưng vẫn đếm duplicate để có thể dùng lại client khi mở rộng bài lab.

Out-of-order có thể không xuất hiện trên loopback vì đường đi rất ngắn và ổn định. Để quan sát reordering tự nhiên, có thể chạy hai chương trình trên hai máy qua mạng có nhiều hop hoặc nhiều đường đi. Không nên giả định loopback sẽ tạo reordering chỉ vì client có khả năng đo nó.

## 11. Vì sao UDP cần sequence number ở tầng ứng dụng?

UDP header không có sequence number. Nó có source port, destination port, length và checksum, nhưng không có trường thứ tự datagram. Vì vậy, nếu ứng dụng cần biết message nào bị thiếu hoặc đến sai thứ tự, nó phải đưa sequence number vào payload.

Sequence number hỗ trợ:

- Phát hiện khoảng ID bị thiếu sau một burst.
- Phát hiện datagram trùng.
- Phát hiện response đến không theo thứ tự.
- Ghép echo với request ban đầu.
- Đo RTT khi payload mang timestamp.

Sequence number không tự làm UDP tin cậy. Nó chỉ giúp ứng dụng phát hiện sự kiện. Muốn phục hồi, ứng dụng phải thiết kế ACK, retransmission, retry limit, timeout, duplicate suppression và thứ tự xử lý. Việc retransmit mọi datagram có thể làm tăng tải hoặc khiến dữ liệu cũ đến quá muộn; chính sách cần phù hợp với loại dữ liệu.

## 12. So sánh với TCP

| Đặc điểm | UDP echo trong bài lab | TCP |
|---|---|---|
| Đơn vị dữ liệu | Datagram | Byte stream |
| Sequence number | Do ứng dụng tự thêm | TCP quản lý sequence number theo byte |
| ACK | Echo là phản hồi ứng dụng, không phải ACK UDP | TCP ACK được transport quản lý |
| Mất gói | Ứng dụng quan sát echo thiếu | TCP tự retransmit byte chưa được xác nhận |
| Thứ tự | Có thể đến sai thứ tự | TCP giao byte theo thứ tự |
| Duplicate | Ứng dụng cần nhận diện nếu giao thức có retry | TCP loại bỏ segment/byte trùng trước khi giao stream |
| Flow control | Không có receive window tích hợp | Có advertised receive window |
| Congestion control | Ứng dụng/giao thức UDP phải tự quản lý hoặc dùng cơ chế phù hợp | TCP có congestion control |
| Ranh giới message | Mỗi datagram giữ ranh giới | Ứng dụng phải framing byte stream |

Echo server là giao thức ứng dụng. Nếu client nhận echo, điều đó chứng minh một datagram request đã tới server, server đã xử lý đủ để gửi phản hồi và echo đã quay về client. Nó không phải xác nhận TCP-style cho mọi datagram UDP trong mạng.

## 13. Mở rộng: thêm retry có giới hạn

Sau khi hoàn tất phép đo cơ bản, có thể mở rộng client để retry những sequence chưa nhận echo. Một thiết kế an toàn cần:

1. Chỉ retry sequence chưa có echo.
2. Giới hạn số lần retry.
3. Dùng timeout có backoff.
4. Giữ nguyên sequence number và request ID qua các lần retry.
5. Server nhận biết duplicate request để không lặp lại tác động nghiệp vụ.
6. Client bỏ qua duplicate echo và chỉ tính một lần thành công cho mỗi sequence.

Đối với echo thuần túy, retry chỉ làm tăng số phản hồi. Với thao tác tạo dữ liệu hoặc thay đổi trạng thái, server cần idempotency key hoặc bảng deduplication để retry không thực hiện tác động hai lần.

Không thêm retry vào lần chạy cơ bản vì mục tiêu đầu tiên là đo loss thô của UDP. Hãy lưu kết quả trước khi mở rộng để so sánh.

## 14. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Client báo 100% missing | Server chưa chạy, sai IP/port hoặc firewall chặn | Kiểm tra log server, bind address và capture |
| Server nhận request nhưng client không thấy echo | Server drop có chủ đích, response mất hoặc timeout quá ngắn | Đối chiếu server log và capture hai chiều |
| Missing tăng khi delay-ms lớn | Server xử lý chậm hoặc receive queue đầy | Giảm tốc độ gửi, tăng timeout, kiểm tra socket queue |
| Duplicate echoes lớn hơn 0 | Có retry hoặc datagram echo bị lặp | Kiểm tra sequence và log server |
| Out-of-order lớn hơn 0 | Response đến sai thứ tự | Đối chiếu timestamp và packet capture |
| Client báo malformed | Payload không đúng header 12 byte | Kiểm tra phiên bản client/server và port |
| Không thấy packet trong tcpdump | Bắt sai interface hoặc sai port | Bắt loopback và kiểm tra capture filter |
| RTT tăng đột biến | Server delay, scheduler, queue hoặc mạng chậm | So sánh RTT với delay-ms và capture timestamp |

UDP datagram có kích thước lớn có thể bị phân mảnh IP hoặc bị drop nếu vượt giới hạn đường truyền. Bài lab dùng payload rất nhỏ để tập trung vào sequence và loss. Không nên dùng datagram lớn tùy tiện; hãy cân nhắc path MTU và giới hạn message của ứng dụng.

## 15. Dọn dẹp

- Dừng client và server sau khi hoàn thành các lần chạy.
- Dừng tcpdump/Wireshark capture.
- Lưu pcap chỉ khi cần phân tích tiếp và theo chính sách lưu trữ.
- Xóa file capture chứa dữ liệu không cần thiết.
- Không để server UDP thử nghiệm mở trên interface công khai.

Server mặc định chỉ bind 127.0.0.1, phù hợp cho thực hành local. Nếu đổi sang 0.0.0.0 để thử giữa hai máy, chỉ thực hiện trên mạng kiểm soát, giới hạn firewall theo IP nguồn và dừng server sau thử nghiệm.

## Tự kiểm tra

1. Vì sao UDP echo client cần sequence number trong payload?
2. send() thành công có chứng minh server đã nhận datagram không?
3. Missing echoes đo mất gói một chiều hay vòng đi-về?
4. Nếu server log đã echo seq 9 nhưng client không nhận, cần kiểm tra đâu?
5. Vì sao timestamp từ client vẫn dùng được để tính RTT khi server chạy trên máy khác?
6. --drop-every 10 bỏ những sequence nào trong chương trình?
7. Vì sao client phải gửi burst trước rồi mới thu echo để quan sát out-of-order?
8. UDP có tự retransmit datagram bị mất không?
9. Nếu server xử lý chậm, receive queue đầy có thể gây ra điều gì?
10. Khi mở rộng retry, vì sao server cần deduplication hoặc idempotency?

**Gợi ý trả lời:** (1) UDP không có sequence number ở transport; ứng dụng tự nhận diện message. (2) Không; nó chỉ cho biết OS chấp nhận datagram để gửi. (3) Vòng đi-về vì client chỉ quan sát echo. (4) Capture chiều response, timeout và đường về. (5) Client ghi timestamp bằng đồng hồ của chính nó và server chỉ echo lại nguyên giá trị; client trừ bằng cùng đồng hồ. (6) Seq 9, 19, 29... theo cách đếm từ 0. (7) Để nhiều datagram cùng tồn tại trên đường truyền, response có cơ hội đến không theo thứ tự. (8) Không; ứng dụng phải tự thiết kế retry nếu cần. (9) Kernel có thể drop datagram mới khi queue đầy. (10) Để một request được gửi lại không tạo tác động nghiệp vụ lặp.
