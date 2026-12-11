# Tạo luồng UDP thời gian thực có jitter buffer đơn giản

UDP chuyển từng datagram độc lập và không bảo đảm datagram đến đủ, đúng thứ tự hoặc đúng thời điểm. Với ứng dụng thời gian thực như thoại, game hoặc telemetry, chờ retransmission có thể làm dữ liệu đến quá muộn để sử dụng. Ứng dụng thường cần một **jitter buffer**: vùng đệm giữ datagram đến sớm hoặc sai thứ tự trong một khoảng ngắn, rồi phát dữ liệu theo lịch đều đặn.

Trong lab này, ta tạo một luồng UDP đơn giản bằng Python. Sender gửi frame theo chu kỳ; mỗi datagram có sequence number và media timestamp. Receiver sắp xếp datagram trong buffer có giới hạn, chờ một playout delay cố định, rồi phát từng frame theo deadline. Ta cũng mô phỏng mất gói và biến động thời gian gửi để quan sát packet trễ, packet đến sai thứ tự và slot bị thiếu.

Bài thực hành làm rõ rằng UDP không tự sửa mất gói hoặc sắp xếp lại dữ liệu. Những hành vi này phải được ứng dụng thiết kế theo nhu cầu latency của mình.

## 1. Jitter là gì và vì sao cần jitter buffer?

**Jitter** là sự biến thiên thời gian đến của các packet. Nếu sender phát đều mỗi 50 ms, receiver lý tưởng cũng nhận packet cách nhau 50 ms. Nhưng queueing, scheduling, Wi-Fi, đường truyền và hệ điều hành có thể làm khoảng cách đến thay đổi.

Ví dụ sender phát các frame theo lịch:

~~~text
Thời điểm gửi:  0 ms   50 ms  100 ms  150 ms  200 ms
Sequence:        0      1      2       3       4
~~~

Receiver có thể quan sát:

~~~text
Thời điểm đến:  12 ms   90 ms  105 ms  151 ms  260 ms
Sequence:         0       2      1       3       4
~~~

Packet 2 đến trước packet 1; packet 4 đến muộn hơn đáng kể. Nếu ứng dụng phát ngay khi nhận, thời gian phát sẽ không đều và packet 2 có thể được phát trước packet 1. Jitter buffer giữ packet đến sớm, đợi đến deadline phát, sau đó phát theo sequence/timestamp. Packet đến sau deadline bị xem là quá trễ và thường bị loại vì phát nó sẽ làm tăng độ trễ hoặc phá nhịp.

## 2. Mô hình playout

Jitter buffer trong lab dùng lịch phát cố định:

- Sender tạo một frame mỗi interval_ms mili giây.
- Mỗi datagram mang sequence number và timestamp trên media timeline.
- Receiver bắt đầu lịch phát sau target_delay_ms kể từ packet đầu tiên được nhận, có hiệu chỉnh theo timestamp của packet đó.
- Mỗi slot phát có deadline cách slot trước một interval_ms.
- Nếu packet đã có trong buffer tại deadline, receiver phát nó.
- Nếu không có, receiver đánh dấu slot bị thiếu và tiếp tục; nó không chờ vô hạn.
- Packet đến sau deadline, trùng sequence hoặc nằm quá xa cửa sổ buffer sẽ bị loại.

Jitter buffer cố định đánh đổi độ trễ với khả năng hấp thụ biến động. Tăng target delay giúp có thêm thời gian chờ packet đến muộn, nhưng làm tăng latency đầu-cuối.

~~~mermaid
flowchart TD
    A[UDP datagram đến] --> B{Header hợp lệ?}
    B -- Không --> X[Loại packet lỗi]
    B -- Có --> C{Sequence còn trong cửa sổ?}
    C -- Trùng / đã phát --> Y[Loại duplicate hoặc late]
    C -- Quá xa --> Z[Loại ngoài cửa sổ]
    C -- Hợp lệ --> D[Lưu vào jitter buffer]
    D --> E{Đến playout deadline?}
    E -- Chưa --> D
    E -- Rồi --> F{Có packet cho sequence cần phát?}
    F -- Có --> G[Phát frame]
    F -- Không --> H[Đánh dấu slot thiếu]
    G --> I[Tăng sequence, đặt deadline tiếp]
    H --> I
    I --> E
~~~

## 3. Định dạng datagram của lab

Header có 8 byte:

| Offset | Kích thước | Trường | Ý nghĩa |
| ---: | ---: | --- | --- |
| 0 | 4 byte | Sequence number | Số thứ tự frame, unsigned 32-bit, big-endian |
| 4 | 4 byte | Media timestamp | Thời điểm frame trên timeline sender, mili giây, unsigned 32-bit, big-endian |
| 8 | Phần còn lại | Payload | Nội dung frame UTF-8 trong lab |

Python format !II biểu diễn hai unsigned 32-bit theo network byte order. Sender tạo timestamp bằng sequence * interval_ms. Timestamp là thời gian tương đối trên media timeline, không phải giờ hệ thống.

Receiver dùng thời gian đến đo bằng time.monotonic(). Để ước lượng jitter, nó so sánh **độ chênh giữa các khoảng đến** với **độ chênh giữa các media timestamp**. Phép tính theo delta không cần đồng bộ đồng hồ tuyệt đối giữa sender và receiver.

Đây là protocol minh họa, không phải RTP. RTP có header, timestamp clock rate, payload type, SSRC và các cơ chế liên quan; khi xây sản phẩm media thực tế, nên cân nhắc RTP/RTCP hoặc giao thức media đã được chuẩn hóa.

## 4. Viết UDP sender

Sender phát datagram theo media interval. Tùy chọn --jitter-ms thêm độ trễ ngẫu nhiên vào lịch gửi để mô phỏng biến động thời điểm phát; khi mức biến động lớn hơn interval, thứ tự gửi có thể đảo. Tùy chọn --drop-every cố ý bỏ một số sequence để mô phỏng mất frame.

Tạo file sender.py:

~~~python
import argparse
import random
import socket
import struct
import time

HEADER = struct.Struct("!II")
MAX_DATAGRAM_SIZE = 1200


def build_datagram(sequence, interval_ms):
    timestamp_ms = sequence * interval_ms
    payload = f"frame-{sequence:04d}".encode("utf-8")
    datagram = HEADER.pack(sequence, timestamp_ms) + payload

    if len(datagram) > MAX_DATAGRAM_SIZE:
        raise ValueError("datagram exceeds lab size limit")

    return datagram


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9100)
    parser.add_argument("--count", type=int, default=40)
    parser.add_argument("--interval-ms", type=int, default=50)
    parser.add_argument("--jitter-ms", type=int, default=0)
    parser.add_argument("--drop-every", type=int, default=0)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    if args.count <= 0 or args.interval_ms <= 0:
        parser.error("count and interval-ms must be positive")
    if args.jitter_ms < 0 or args.drop_every < 0:
        parser.error("jitter-ms and drop-every cannot be negative")
    if args.count * args.interval_ms >= 2**32:
        parser.error("media timestamp exceeds the lab's 32-bit range")

    random.seed(args.seed)
    schedule = []

    for sequence in range(args.count):
        if args.drop_every and (sequence + 1) % args.drop_every == 0:
            print(f"SIMULATED_DROP seq={sequence}")
            continue

        extra_delay = random.uniform(0, args.jitter_ms) / 1000.0
        send_offset = sequence * args.interval_ms / 1000.0 + extra_delay
        schedule.append((send_offset, sequence))

    # Sắp xếp theo thời điểm phát mô phỏng; sequence có thể bị đảo.
    schedule.sort()

    destination = (args.host, args.port)
    start = time.monotonic()

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        for send_offset, sequence in schedule:
            deadline = start + send_offset
            remaining = deadline - time.monotonic()
            if remaining > 0:
                time.sleep(remaining)

            datagram = build_datagram(sequence, args.interval_ms)
            sock.sendto(datagram, destination)
            print(f"SEND seq={sequence} bytes={len(datagram)}")

    print(f"Sent {len(schedule)} datagrams to {destination}")


if __name__ == "__main__":
    main()
~~~

Sender tạo lịch phát trước rồi sắp xếp theo thời điểm gửi dự kiến. Nhờ vậy, nếu jitter mô phỏng đủ lớn, sequence 1 có thể được gửi trước sequence 0. --drop-every 10 bỏ sequence 9, 19, 29 và 39 trong một luồng 40 frame.

Giới hạn 1.200 byte là ngân sách bảo thủ cho datagram của lab nhằm tránh tạo packet lớn dễ bị phân mảnh trên nhiều đường mạng. Đây không phải bảo đảm MTU của mọi path; ứng dụng thực tế cần xác định payload phù hợp với Path MTU và overhead của IP/UDP/tunnel.

## 5. Viết UDP receiver với jitter buffer

Receiver dùng dictionary làm buffer, khóa theo sequence number. Nó có các giới hạn:

- window-size: chỉ nhận sequence nằm trong một cửa sổ hữu hạn phía trước sequence sắp phát.
- Packet duplicate không ghi đè packet đã buffer.
- Packet có sequence nhỏ hơn sequence sắp phát bị coi là late.
- Packet không đúng header/timestamp hoặc quá kích thước bị loại.
- Mỗi deadline chỉ chờ đến giờ phát đã định; thiếu packet thì bỏ slot và tiếp tục.

Tạo file receiver.py:

~~~python
import argparse
import select
import socket
import struct
import time

HEADER = struct.Struct("!II")
MAX_DATAGRAM_SIZE = 1200


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9100)
    parser.add_argument("--count", type=int, default=40)
    parser.add_argument("--interval-ms", type=int, default=50)
    parser.add_argument("--target-delay-ms", type=int, default=150)
    parser.add_argument("--window-size", type=int, default=64)
    parser.add_argument("--startup-timeout", type=float, default=10.0)
    args = parser.parse_args()

    if args.count <= 0 or args.interval_ms <= 0:
        parser.error("count and interval-ms must be positive")
    if args.target_delay_ms < 0 or args.window_size <= 0:
        parser.error("target delay cannot be negative and window must be positive")
    if args.startup_timeout <= 0:
        parser.error("startup-timeout must be positive")
    if args.count * args.interval_ms >= 2**32:
        parser.error("media timestamp exceeds the lab's 32-bit range")

    interval_s = args.interval_ms / 1000.0
    target_delay_s = args.target_delay_ms / 1000.0

    buffer = {}
    expected_sequence = 0
    playout_origin = None
    wait_started = time.monotonic()

    previous_arrival = None
    previous_timestamp = None
    jitter_s = 0.0
    last_arrival_sequence = None

    stats = {
        "valid_received": 0,
        "played": 0,
        "missing_slots": 0,
        "late": 0,
        "duplicates": 0,
        "outside_window": 0,
        "malformed": 0,
        "out_of_order": 0,
        "buffer_peak": 0,
    }

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((args.bind, args.port))
    sock.setblocking(False)

    print(
        f"Listening on {args.bind}:{args.port}; "
        f"count={args.count}, interval={args.interval_ms} ms, "
        f"target_delay={args.target_delay_ms} ms"
    )

    try:
        while expected_sequence < args.count:
            now = time.monotonic()

            if playout_origin is None:
                if now - wait_started >= args.startup_timeout:
                    print("No valid datagram received before startup timeout")
                    break
                timeout = min(0.25, args.startup_timeout - (now - wait_started))
            else:
                next_deadline = playout_origin + expected_sequence * interval_s
                timeout = max(0.0, min(0.05, next_deadline - now))

            readable, _, _ = select.select([sock], [], [], timeout)

            if readable:
                raw, peer = sock.recvfrom(MAX_DATAGRAM_SIZE + 1)
                arrival = time.monotonic()

                if len(raw) > MAX_DATAGRAM_SIZE or len(raw) <= HEADER.size:
                    stats["malformed"] += 1
                    print(f"DROP malformed datagram from {peer}")
                    continue

                sequence, timestamp_ms = HEADER.unpack_from(raw)
                payload = raw[HEADER.size:]

                if sequence >= args.count or timestamp_ms != sequence * args.interval_ms:
                    stats["malformed"] += 1
                    print(f"DROP invalid header seq={sequence}")
                    continue

                try:
                    text = payload.decode("utf-8", errors="strict")
                except UnicodeDecodeError:
                    stats["malformed"] += 1
                    print(f"DROP invalid UTF-8 seq={sequence}")
                    continue

                # RFC 3550-style smoothed interarrival jitter estimate.
                # Delta timestamps are used, so clocks need not be synchronized.
                if previous_arrival is not None:
                    arrival_delta = arrival - previous_arrival
                    media_delta = (timestamp_ms - previous_timestamp) / 1000.0
                    variation = abs(arrival_delta - media_delta)
                    jitter_s += (variation - jitter_s) / 16.0

                previous_arrival = arrival
                previous_timestamp = timestamp_ms

                if last_arrival_sequence is not None and sequence < last_arrival_sequence:
                    stats["out_of_order"] += 1
                last_arrival_sequence = sequence

                if playout_origin is None:
                    # Align this packet's media timestamp to arrival + target delay.
                    playout_origin = arrival + target_delay_s - timestamp_ms / 1000.0

                packet_deadline = playout_origin + sequence * interval_s

                if sequence < expected_sequence or arrival > packet_deadline:
                    stats["late"] += 1
                    print(f"DROP late seq={sequence}")
                    continue

                if sequence >= expected_sequence + args.window_size:
                    stats["outside_window"] += 1
                    print(f"DROP outside-window seq={sequence}")
                    continue

                if sequence in buffer:
                    stats["duplicates"] += 1
                    print(f"DROP duplicate seq={sequence}")
                    continue

                buffer[sequence] = (text, arrival, peer)
                stats["valid_received"] += 1
                stats["buffer_peak"] = max(stats["buffer_peak"], len(buffer))
                print(f"BUFFER seq={sequence} from={peer}")

            if playout_origin is None:
                continue

            # Phát mọi slot đã đến deadline; không chờ packet trễ vô hạn.
            now = time.monotonic()
            while expected_sequence < args.count:
                deadline = playout_origin + expected_sequence * interval_s
                if now < deadline:
                    break

                item = buffer.pop(expected_sequence, None)
                if item is None:
                    stats["missing_slots"] += 1
                    print(f"PLAYOUT_MISS seq={expected_sequence}")
                else:
                    text, arrival, peer = item
                    stats["played"] += 1
                    print(f"PLAY seq={expected_sequence} payload={text!r}")

                expected_sequence += 1
                now = time.monotonic()

    finally:
        sock.close()

    print("\n--- Receiver statistics ---")
    for name, value in stats.items():
        print(f"{name}: {value}")
    print(f"estimated_interarrival_jitter_ms: {jitter_s * 1000:.2f}")
    print(f"unplayed_buffer_entries: {len(buffer)}")


if __name__ == "__main__":
    main()
~~~

Receiver kỳ vọng sequence bắt đầu từ 0 và biết trước số slot cần phát qua --count. Packet đầu tiên nhận được dùng để neo media timeline vào đồng hồ monotonic local; nếu packet đầu tiên đến là sequence 3, các slot 0–2 vẫn được tính là thiếu. Một receiver tham gia giữa luồng thực tế cần cơ chế đồng bộ/join riêng để biết sequence bắt đầu hợp lệ.

Cửa sổ chỉ giữ packet trong phạm vi expected_sequence đến expected_sequence + window_size - 1. Nhờ vậy một packet có sequence rất xa không thể làm buffer tăng vô hạn. Lab dùng sequence 32-bit đơn giản và không xử lý wraparound; giao thức chạy dài cần session/stream ID, epoch và serial-number arithmetic để phân biệt sequence mới với sequence cũ khi bộ đếm quay vòng.

## 6. Chạy lab trên loopback

Đặt sender.py và receiver.py trong cùng thư mục.

Terminal thứ nhất — khởi động receiver trước:

~~~bash
python receiver.py --bind 127.0.0.1 --port 9100 --count 40 --interval-ms 50 --target-delay-ms 150
~~~

Terminal thứ hai — gửi luồng không thêm jitter:

~~~bash
python sender.py --host 127.0.0.1 --port 9100 --count 40 --interval-ms 50
~~~

Receiver sẽ buffer datagram rồi phát theo slot cách nhau 50 ms. Do target delay là 150 ms, frame đầu tiên được phát sau khoảng đệm này; các frame tiếp theo phát theo lịch.

## 7. Mô phỏng jitter, reorder và packet loss

Chạy receiver như phần trước, sau đó chạy sender với jitter và bỏ một số packet:

~~~bash
python sender.py --host 127.0.0.1 --port 9100 --count 40 --interval-ms 50 --jitter-ms 80 --drop-every 10 --seed 7
~~~

--jitter-ms 80 làm thời điểm gửi từng sequence biến thiên trong khoảng 0–80 ms. Vì khoảng này lớn hơn interval 50 ms, một sequence sau có thể được gửi trước sequence trước. --drop-every 10 cố ý không gửi các sequence 9, 19, 29 và 39.

Quan sát log receiver:

- BUFFER: datagram hợp lệ được giữ trong jitter buffer.
- PLAY: frame có mặt đúng deadline và được phát.
- PLAYOUT_MISS: đến deadline nhưng không có frame tương ứng.
- DROP late: packet đến sau deadline hoặc sequence đã được phát.
- DROP duplicate: cùng sequence đã có trong buffer.
- DROP outside-window: sequence vượt cửa sổ buffer.
- out_of_order: packet đến có sequence nhỏ hơn packet hợp lệ nhận ngay trước đó.

Lưu ý: PLAYOUT_MISS là slot không có dữ liệu để phát đúng deadline. Nguyên nhân có thể là sender cố ý bỏ packet, packet mất trên mạng, packet đến quá muộn hoặc bị loại vì không hợp lệ. Không được coi số này là phép đo packet loss thuần túy nếu chưa phân biệt các nguyên nhân.

## 8. Target delay ảnh hưởng ra sao?

Target delay là khoảng thời gian receiver dành để chờ packet đến trước khi phát. Nó tạo vùng đệm thời gian để hấp thụ jitter:

| Target delay | Tác động |
| --- | --- |
| Quá nhỏ | Ít latency nhưng packet đảo thứ tự hoặc đến trễ dễ bị bỏ |
| Vừa đủ | Hấp thụ phần lớn biến động thông thường, latency ở mức chấp nhận được |
| Quá lớn | Ít late packet hơn nhưng tăng latency, làm thoại/game tương tác kém tự nhiên |

Thử các giá trị 0, 50, 150 và 300 ms với cùng một seed. So sánh played, missing_slots, late và thời gian phát cuối cùng. Kết quả cụ thể phụ thuộc lịch mô phỏng và tốc độ máy.

Một jitter buffer cố định dễ hiểu nhưng không tối ưu cho mọi mạng. Hệ thống thực tế có thể dùng adaptive jitter buffer: ước lượng jitter theo thời gian rồi tăng/giảm target delay trong giới hạn để cân bằng độ trễ và tỷ lệ late loss. Việc điều chỉnh phải tránh thay đổi quá nhanh gây dao động playout.

## 9. Jitter estimate và timestamp

Receiver cập nhật một ước lượng biến thiên khoảng đến theo dạng làm mượt:

~~~text
arrival_delta = arrival_now - arrival_previous
media_delta   = timestamp_now - timestamp_previous
D             = abs(arrival_delta - media_delta)
J             = J + (D - J) / 16
~~~

Đây là dạng ước lượng interarrival jitter theo tinh thần RFC 3550. Nó dùng chênh lệch timestamp giữa các packet, nên không cần đồng bộ giờ tuyệt đối giữa sender và receiver. Trong lab, timestamp tăng theo media interval; trong hệ thống media thực, timestamp thường dùng clock rate của codec/stream.

Khi packet đến sai thứ tự, media timestamp có thể giảm so với packet vừa nhận. Giá trị tuyệt đối trong công thức vẫn tạo ra một chỉ báo biến thiên, nhưng mẫu jitter có thể tăng mạnh khi reorder. Do đó cần đọc jitter estimate cùng reorder/late counters, không dùng một số duy nhất làm kết luận chất lượng.

## 10. Vì sao không retransmit mọi packet bị mất?

Với file transfer, mất dữ liệu thường cần được phục hồi đầy đủ; TCP phù hợp vì có ACK, retransmission và sắp xếp byte stream. Với thoại trực tiếp, frame cũ đến sau deadline có thể ít giá trị hơn frame mới. Retransmission có thể khiến dữ liệu đến sau thời điểm phát, tăng latency và làm trải nghiệm xấu hơn.

Ứng dụng thời gian thực thường chọn chính sách theo loại dữ liệu:

- **Audio:** có thể dùng packet-loss concealment (PLC), nội suy hoặc che khoảng mất bằng âm thanh gần nhất.
- **Video:** có thể bỏ frame phụ thuộc hoặc yêu cầu keyframe theo cơ chế của codec/transport; không phải frame nào cũng có thể phát độc lập.
- **Game state:** thường ưu tiên state mới nhất, bỏ update cũ nếu đã có state mới hơn.
- **Telemetry:** có thể bỏ sample trễ nếu mục tiêu là trạng thái hiện tại; dữ liệu kiểm toán lại cần lưu đầy đủ qua một kênh khác.

Lab đánh dấu slot thiếu và tiếp tục. Nó không tạo âm thanh/video thật và không thực hiện PLC; đây là phần có thể mở rộng sau khi đã hiểu framing và playout.

## 11. Giới hạn và an toàn khi dùng UDP

UDP không cung cấp flow control hoặc congestion control đầu-cuối. Một sender thực tế phải điều tiết tốc độ và phản ứng với tình trạng mạng; không nên phát vô hạn chỉ vì UDP sendto() không báo lỗi.

Một số giới hạn cần có:

- Giới hạn kích thước datagram để tránh fragmentation.
- Giới hạn buffer theo số packet và tổng byte.
- Kiểm tra header, stream/session ID, sequence và timestamp.
- Bỏ duplicate, packet quá cũ và packet ngoài cửa sổ.
- Đặt startup timeout và playout deadline.
- Rate limit nguồn gửi và kiểm soát số stream.
- Dùng xác thực/integrity phù hợp nếu datagram đi qua mạng không tin cậy; source IP/port không phải danh tính xác thực.
- Không bind ra interface công khai khi chưa có authentication, access policy và giới hạn tải.

Trong lab, cả hai chương trình dùng loopback để không phát traffic ra mạng. Khi đổi receiver sang địa chỉ LAN, hãy giới hạn client và giữ rate/datagram size ở mức phù hợp. Nếu cần độ tin cậy, chống giả mạo hoặc congestion control, hãy dùng giao thức đã có cơ chế phù hợp hoặc thiết kế chúng ở tầng ứng dụng một cách có chủ đích.

## 12. Quan sát UDP bằng tcpdump và Wireshark

Trên Linux, capture traffic của lab:

~~~bash
sudo tcpdump -nn -i lo 'udp port 9100' -w udp-jitter-lab.pcap
~~~

Wireshark display filter:

~~~text
udp.port == 9100
~~~

Các trường cần quan sát:

- Source/destination port của datagram.
- UDP length và payload length.
- Sequence number ở 4 byte đầu payload UDP.
- Media timestamp ở 4 byte tiếp theo.
- Khoảng cách thời gian đến giữa các datagram.
- Thứ tự sequence so với thứ tự packet capture.

Wireshark không tự hiểu header tùy biến này là RTP. Dùng Follow UDP Stream nếu phù hợp với phiên bản/cấu hình, hoặc xem UDP payload ở dạng hex/ASCII. Có thể export packet bytes để kiểm tra header; không nhầm thứ tự hiển thị trong capture với thứ tự phát của ứng dụng nếu có nhiều capture point.

## 13. Bài tập mở rộng

1. Thử interval 20 ms, 50 ms và 100 ms; so sánh độ mượt playout với latency.
2. Thử target delay nhỏ hơn, bằng và lớn hơn mức jitter mô phỏng.
3. Tăng jitter-ms để quan sát reorder và late drops.
4. Thay drop-every bằng một pattern bỏ packet không đều.
5. Tạo duplicate sequence ở sender và xác nhận receiver chỉ buffer một bản.
6. Giảm window-size để quan sát packet ngoài cửa sổ bị loại.
7. Thêm stream ID để receiver không trộn datagram từ hai phiên sender.
8. Thêm sequence wraparound test và serial-number arithmetic.
9. Thay payload text bằng frame bytes nhỏ, vẫn giữ giới hạn datagram.
10. Thiết kế chính sách concealment cho slot thiếu thay vì chỉ in PLAYOUT_MISS.
11. Thêm adaptive jitter buffer với min/max target delay và giới hạn tốc độ thay đổi.
12. Thêm feedback từ receiver để sender giảm tốc độ khi loss/jitter tăng.

## 14. Tiêu chí hoàn thành lab

- Sender gửi datagram UDP có sequence number và media timestamp.
- Receiver parse header và từ chối datagram sai định dạng.
- Receiver buffer packet theo sequence trong giới hạn xác định.
- Playout diễn ra theo deadline đều đặn dựa trên monotonic clock.
- Packet đến sai thứ tự có thể được sắp lại nếu đến trước deadline.
- Packet trễ, trùng hoặc ngoài cửa sổ được loại và thống kê.
- Slot không có packet khi đến deadline được đánh dấu thiếu, không chờ vô hạn.
- Người học giải thích được target delay làm giảm late loss nhưng tăng latency.
- Người học phân biệt jitter, reordering, late arrival và packet loss.
- Người học quan sát được sequence/timestamp bằng tcpdump hoặc Wireshark.

## 15. Những điểm cần nhớ

- UDP chuyển datagram độc lập; ứng dụng tự quyết định ordering, deadline và recovery.
- Jitter là biến thiên thời gian đến; jitter buffer giữ packet sớm để phát theo lịch.
- Sequence number giúp phát hiện thứ tự, duplicate và slot thiếu.
- Media timestamp mô tả timeline phát; dùng delta timestamp để ước lượng jitter mà không cần đồng bộ clock tuyệt đối.
- Target delay lớn hấp thụ được nhiều jitter hơn nhưng làm tăng latency.
- Packet đến sau playout deadline thường nên bỏ thay vì phát muộn.
- Buffer phải có giới hạn số packet/byte và cửa sổ sequence.
- Slot thiếu không tự chứng minh packet mất trên mạng; có thể do sender drop, late arrival hoặc validation.
- TCP retransmission phù hợp với truyền dữ liệu cần đầy đủ; thời gian thực có thể ưu tiên frame mới hơn dữ liệu cũ.
- UDP không có congestion control đầu-cuối; ứng dụng phải pacing và phản ứng với congestion.
- Lab dùng protocol minh họa; hệ thống media thực tế nên cân nhắc RTP/RTCP hoặc giải pháp đã chuẩn hóa.

