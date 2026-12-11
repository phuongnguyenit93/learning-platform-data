# Mô phỏng bên nhận chậm để quan sát backpressure

Một ứng dụng TCP có thể gửi dữ liệu nhanh hơn tốc độ ứng dụng ở đầu nhận xử lý. Khi receiver đọc socket chậm, dữ liệu tích tụ trong receive buffer của kernel. TCP thông báo khả năng nhận còn lại bằng receive window (rwnd). Khi buffer gần đầy, window thu hẹp; khi không còn chỗ, receiver có thể quảng bá zero window. Sender phải giới hạn dữ liệu đang truyền theo cửa sổ này. Nếu sender tiếp tục ghi, send buffer cục bộ cuối cùng cũng có thể đầy và lời gọi send hoặc sendall bị chậm lại.

Hiện tượng này là một dạng **backpressure**: tốc độ tiêu thụ chậm ở đầu nhận truyền ngược tín hiệu tới phía gửi để điều tiết tốc độ. Trong bài thực hành, bạn sẽ chạy một TCP receiver cố ý ngủ sau mỗi lần đọc, một sender gửi vài megabyte và đo thời gian sendall. Đồng thời, bạn sẽ bắt gói trên loopback để quan sát receive window, zero-window notification và window update.

Bài thực hành dùng localhost nên không cần máy chủ bên ngoài. Kết quả thời gian và việc có thấy zero window hay không phụ thuộc hệ điều hành, kích thước buffer và TCP stack; điều quan trọng là biết cách đọc các dấu hiệu và giải thích chúng.

## Mục tiêu

Sau bài thực hành, bạn có thể:

- Tạo TCP receiver đọc dữ liệu chậm có chủ đích.
- Tạo TCP sender đo thời gian từng lần sendall và tổng thời gian gửi.
- Giải thích chuỗi nguyên nhân từ ứng dụng đọc chậm đến receive window thu hẹp.
- Nhận diện zero window, zero-window probe và window update trong Wireshark.
- Phân biệt flow control ở receiver với congestion control của mạng.
- Hiểu vì sao sendall hoàn tất không chứng minh ứng dụng từ xa đã xử lý dữ liệu.
- So sánh TCP backpressure với hành vi của UDP khi receiver bị quá tải.
- Điều chỉnh buffer, tốc độ đọc và kích thước dữ liệu để quan sát các tình huống khác nhau.

## 1. Mô hình cần quan sát

TCP có hai giới hạn chính đối với dữ liệu đang bay trên đường truyền:

- **Receive window (rwnd):** lượng dữ liệu mà receiver còn có thể nhận và buffer. Receiver quảng bá giá trị này trong TCP header.
- **Congestion window (cwnd):** giới hạn do sender duy trì để kiểm soát lượng dữ liệu đang bay trên mạng, dựa trên thuật toán congestion control.

Trong điều kiện thông thường, lượng dữ liệu sender có thể giữ outstanding bị giới hạn bởi giá trị nhỏ hơn giữa rwnd và cwnd. rwnd phản ánh khả năng nhận của peer; cwnd phản ánh đánh giá của sender về khả năng chịu tải của đường truyền.

Luồng backpressure trong bài thực hành:

~~~text
Ứng dụng receiver đọc chậm
          |
          v
Receive buffer của kernel đầy dần
          |
          v
TCP advertised receive window giảm
          |
          v
Sender bị giới hạn lượng byte outstanding
          |
          v
Send buffer phía sender tích tụ dữ liệu
          |
          v
send()/sendall() phải chờ buffer được giải phóng
~~~

Nếu receiver tạm thời không còn chỗ, nó có thể quảng bá receive window bằng 0. Sender dừng gửi dữ liệu mới theo cửa sổ nhận cho đến khi receiver đọc thêm và quảng bá window lớn hơn. TCP có thể dùng zero-window probe để kiểm tra khi nào receiver mở lại cửa sổ.

Đây là flow control, giúp sender không làm tràn bộ đệm nhận của peer. Congestion control giải quyết vấn đề khác: tránh làm quá tải mạng. Một kết nối có thể bị giới hạn bởi rwnd dù mạng còn rảnh, hoặc bởi cwnd dù receiver còn nhiều buffer.

## 2. Chuẩn bị môi trường

Bạn cần:

- Python 3.
- Hai terminal để chạy receiver và sender.
- Wireshark hoặc tcpdump để quan sát packet.
- Quyền bắt gói trên loopback nếu hệ điều hành yêu cầu quyền quản trị.

Bài thực hành dùng địa chỉ 127.0.0.1 và TCP port 50007. Traffic không rời máy. Nếu port này đang được ứng dụng khác sử dụng, đổi cùng một giá trị port trong cả hai chương trình và capture filter.

Trên Linux, interface loopback thường tên là lo. Trên macOS thường là lo0. Trên Windows, chọn Npcap Loopback Adapter trong Wireshark. Không bắt trên Ethernet vật lý nếu mục tiêu là traffic localhost.

## 3. Tạo receiver đọc chậm

Tạo file slow_receiver.py với nội dung:

~~~python
import socket
import time

HOST = "127.0.0.1"
PORT = 50007
READ_SIZE = 4096
RECEIVE_BUFFER = 16 * 1024
DELAY_SECONDS = 0.02

def main():
    total_received = 0
    last_reported = 0
    started = time.perf_counter()

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((HOST, PORT))
        listener.listen(1)
        print(f"Listening on {HOST}:{PORT}")

        conn, address = listener.accept()
        with conn:
            conn.setsockopt(
                socket.SOL_SOCKET,
                socket.SO_RCVBUF,
                RECEIVE_BUFFER
            )
            actual_buffer = conn.getsockopt(
                socket.SOL_SOCKET,
                socket.SO_RCVBUF
            )
            print(f"Accepted {address}; SO_RCVBUF={actual_buffer}")

            while True:
                data = conn.recv(READ_SIZE)
                if not data:
                    break

                total_received += len(data)

                if total_received - last_reported >= 256 * 1024:
                    elapsed = time.perf_counter() - started
                    print(
                        f"received={total_received / 1024:.0f} KiB "
                        f"elapsed={elapsed:.2f}s"
                    )
                    last_reported = total_received

                # Giả lập ứng dụng xử lý chậm sau mỗi lần đọc.
                time.sleep(DELAY_SECONDS)

    elapsed = time.perf_counter() - started
    print(
        f"Finished: {total_received} bytes in {elapsed:.2f}s "
        f"({total_received / max(elapsed, 0.001) / 1024:.1f} KiB/s)"
    )

if __name__ == "__main__":
    main()
~~~

Receiver thực hiện các bước:

1. Bind socket vào localhost port 50007 và listen.
2. Accept một kết nối TCP.
3. Đặt SO_RCVBUF để yêu cầu receive buffer nhỏ hơn cho thử nghiệm.
4. Mỗi lần đọc tối đa 4 KiB.
5. Ngủ 20 ms sau mỗi lần đọc để cố ý giảm tốc độ tiêu thụ.
6. Tiếp tục đọc đến khi sender đóng hướng gửi và recv trả về dữ liệu rỗng.

SO_RCVBUF là kích thước buffer socket được yêu cầu từ hệ điều hành. Giá trị getsockopt trả về có thể khác giá trị yêu cầu; Linux thường báo giá trị lớn hơn do cách kernel tính overhead và quản lý buffer. TCP window scaling, autotuning và giới hạn hệ điều hành cũng ảnh hưởng receive window quan sát được. Hãy ghi nhận giá trị thực tế thay vì giả định mọi hệ điều hành áp dụng đúng 16 KiB.

## 4. Tạo sender đo thời gian ghi

Tạo file slow_sender.py:

~~~python
import socket
import time

HOST = "127.0.0.1"
PORT = 50007
SEND_BUFFER = 16 * 1024
TOTAL_BYTES = 2 * 1024 * 1024
CHUNK_SIZE = 16 * 1024

def main():
    payload = b"x" * CHUNK_SIZE
    sent_total = 0
    slow_calls = 0
    max_call_seconds = 0.0
    started = time.perf_counter()

    with socket.create_connection((HOST, PORT), timeout=10.0) as sock:
        sock.setsockopt(
            socket.SOL_SOCKET,
            socket.SO_SNDBUF,
            SEND_BUFFER
        )
        actual_buffer = sock.getsockopt(
            socket.SOL_SOCKET,
            socket.SO_SNDBUF
        )
        print(f"Connected; SO_SNDBUF={actual_buffer}")

        chunk_count = (TOTAL_BYTES + CHUNK_SIZE - 1) // CHUNK_SIZE

        for index in range(chunk_count):
            remaining = TOTAL_BYTES - sent_total
            block = payload[:min(CHUNK_SIZE, remaining)]

            call_started = time.perf_counter()
            sock.sendall(block)
            call_seconds = time.perf_counter() - call_started

            sent_total += len(block)
            max_call_seconds = max(max_call_seconds, call_seconds)

            if call_seconds >= 0.02:
                slow_calls += 1

            if (index + 1) % 8 == 0 or sent_total == TOTAL_BYTES:
                elapsed = time.perf_counter() - started
                print(
                    f"sent={sent_total / 1024:.0f} KiB "
                    f"elapsed={elapsed:.2f}s "
                    f"last_sendall={call_seconds * 1000:.1f}ms "
                    f"max_sendall={max_call_seconds * 1000:.1f}ms"
                )

        # Báo rằng sender không còn gửi byte nào nữa.
        sock.shutdown(socket.SHUT_WR)

    elapsed = time.perf_counter() - started
    print(
        f"Finished: {sent_total} bytes in {elapsed:.2f}s; "
        f"slow_sendall_calls={slow_calls}; "
        f"max_sendall={max_call_seconds * 1000:.1f}ms"
    )

if __name__ == "__main__":
    main()
~~~

Sender gửi tổng cộng 2 MiB, chia thành các khối 16 KiB. Mỗi lần sendall được đo bằng time.perf_counter. Khi buffer cục bộ còn chỗ, sendall có thể hoàn tất nhanh. Khi receiver đọc chậm và các cửa sổ/buffer liên quan bị lấp đầy, một số lần sendall có thể mất nhiều thời gian hơn vì phải chờ TCP cho phép gửi thêm.

Lưu ý: sendall hoàn tất có nghĩa toàn bộ byte đã được chuyển cho socket layer cục bộ theo API. Nó không chứng minh ứng dụng receiver đã đọc, parse hoặc xử lý các byte đó. Sender chỉ biết peer đã nhận ở tầng TCP thông qua ACK, còn việc xử lý nghiệp vụ cần giao thức ứng dụng xác nhận riêng.

## 5. Chạy thử lần đầu

Mở hai terminal.

**Terminal 1 — chạy receiver:**

~~~bash
python slow_receiver.py
~~~

Chờ thông báo Listening.

**Terminal 2 — chạy sender:**

~~~bash
python slow_sender.py
~~~

Quan sát:

- Receiver in số byte đã đọc tăng dần theo thời gian.
- Sender có thể gửi nhanh lúc đầu vì kernel còn buffer.
- Sau khi các buffer/cửa sổ bị lấp đầy, một số lần sendall có thể kéo dài rõ rệt.
- Tổng thời gian gửi phản ánh tốc độ mà toàn bộ đường xử lý có thể tiêu thụ, không chỉ tốc độ vòng lặp Python.

Nếu sender gửi hết ngay lập tức trên hệ điều hành của bạn, điều đó chưa chứng minh backpressure không hoạt động. Kernel có thể dùng receive buffer lớn, autotuning hoặc loopback có hành vi khác. Hãy thực hiện phần điều chỉnh ở mục 10 và kiểm tra packet capture.

## 6. Bắt gói trên loopback

Bắt gói trước khi chạy sender. Trên Linux:

~~~bash
sudo tcpdump -i lo -nn -s 0 -w slow-receiver.pcap \
  'tcp port 50007'
~~~

Trên macOS, thay interface thành lo0:

~~~bash
sudo tcpdump -i lo0 -nn -s 0 -w slow-receiver.pcap \
  'tcp port 50007'
~~~

Trên Windows, chọn Npcap Loopback Adapter trong Wireshark và dùng capture filter:

~~~text
tcp port 50007
~~~

Sau khi capture bắt đầu, chạy receiver rồi sender. Khi sender hoàn tất và receiver đã đọc hết dữ liệu, dừng capture.

Trong Wireshark, dùng display filter:

| Filter | Điều cần quan sát |
|---|---|
| tcp.port == 50007 | Tất cả packet của kết nối thử nghiệm |
| tcp.analysis.zero_window | Receiver quảng bá receive window bằng 0 |
| tcp.analysis.window_update | Receiver quảng bá window lớn hơn sau khi đọc thêm |
| tcp.analysis.zero_window_probe | Sender thăm dò khi peer đang quảng bá zero window |
| tcp.analysis.retransmission | Segment được Wireshark nhận diện là retransmission |

Tên filter có thể khác đôi chút giữa phiên bản Wireshark; dùng autocomplete để xác nhận field được hỗ trợ.

## 7. Đọc diễn biến receive window

Chọn một packet từ receiver gửi về sender và mở phần TCP trong Packet Details. Kiểm tra:

- Window size value: giá trị window được quảng bá trong TCP header.
- Window scale factor: hệ số scaling đã thương lượng trong SYN/SYN-ACK, nếu có.
- Calculated window size: receive window sau khi áp dụng window scaling.
- Source/destination port để xác định hướng packet.

Bạn có thể thấy diễn biến khái quát:

~~~text
Receiver đọc nhanh lúc đầu
    |
    v
Advertised window còn lớn
    |
    v
Sender tiếp tục chuyển dữ liệu
    |
    v
Receiver đọc chậm hơn tốc độ dữ liệu đến
    |
    v
Receive buffer dần đầy, advertised window thu hẹp
    |
    v
Có thể xuất hiện ZeroWindow
    |
    v
Receiver đọc thêm và gửi Window Update
    |
    v
Sender tiếp tục truyền dữ liệu
~~~

Nếu receive window về 0, receiver đang báo rằng hiện tại nó không có chỗ nhận thêm dữ liệu trong cửa sổ TCP. Sender phải dừng gửi dữ liệu mới vượt giới hạn này. Để tránh tình trạng hai bên không bao giờ phát hiện cửa sổ đã mở lại, TCP dùng persist mechanism; sender có thể gửi zero-window probe theo bộ định thời.

Khi receiver đọc thêm dữ liệu, buffer giải phóng và receiver có thể gửi window update với giá trị lớn hơn 0. Sender sau đó tiếp tục gửi. Window update không phải ACK nghiệp vụ; nó chỉ báo khả năng nhận dữ liệu ở tầng TCP.

## 8. Vì sao sendall có thể bị chậm?

sendall cố gắng gửi toàn bộ buffer được truyền vào. Nó có thể phải thực hiện nhiều lần ghi nội bộ và chờ khi socket không thể nhận thêm dữ liệu. Thời gian chờ có thể xuất hiện khi:

- Receive window phía peer nhỏ hoặc bằng 0.
- Congestion window phía sender hạn chế lượng dữ liệu đang bay.
- Send buffer của socket cục bộ đã đầy.
- Receiver hoặc mạng xử lý dữ liệu chậm.
- Hệ điều hành lập lịch tiến trình không đều.

Trong bài lab, receiver ngủ sau mỗi lần recv, nên tốc độ ứng dụng tiêu thụ thấp. Receive buffer kernel tích tụ dữ liệu; khi không còn chỗ, TCP giảm advertised window. Khi sender không thể đẩy thêm byte vào send buffer, sendall bắt đầu chờ.

Không phải mọi lần sendall chậm đều do zero window. Có thể congestion control, CPU scheduling, buffer nhỏ hoặc tải máy cũng ảnh hưởng. Hãy đối chiếu thời gian sendall với window advertisement, RTT, retransmission và số liệu socket.

## 9. Phân biệt flow control và congestion control

| Cơ chế | Bảo vệ điều gì? | Tín hiệu chính | Trong bài lab |
|---|---|---|---|
| Flow control | Receive buffer của receiver | Advertised receive window (rwnd) | Receiver đọc chậm làm window thu hẹp |
| Congestion control | Khả năng chịu tải của đường truyền | Congestion window (cwnd), ACK, loss/ECN và RTT | Loopback thường ít thể hiện congestion mạng |
| Application backpressure | Hàng đợi và tài nguyên của ứng dụng | Queue depth, permit, pause/resume hoặc phản hồi ứng dụng | Receiver chủ động giảm tốc độ đọc |

rwnd nằm trong TCP header dưới dạng advertised window, có thể được điều chỉnh bởi window scaling. cwnd là trạng thái nội bộ sender, không được quảng bá trực tiếp trong TCP header. Lượng dữ liệu outstanding thường bị giới hạn bởi cả hai.

Backpressure ở tầng ứng dụng có thể bắt đầu trước TCP. Ví dụ, server có bounded work queue. Khi queue đầy, server tạm dừng đọc socket; điều đó khiến receive buffer kernel tích tụ, advertised window giảm và áp lực lan về sender. Đây là cách TCP flow control hỗ trợ một thiết kế application backpressure.

## 10. Thử nghiệm thay đổi tốc độ và buffer

Thực hiện từng thay đổi một để hiểu quan hệ nguyên nhân-kết quả.

### Thử nghiệm A — Receiver đọc nhanh

Trong slow_receiver.py, đặt:

~~~python
DELAY_SECONDS = 0.0
~~~

Chạy lại receiver và sender. So sánh tổng thời gian gửi và thời gian từng lần sendall. Thông thường receiver sẽ tiêu thụ dữ liệu nhanh hơn, do đó sender ít phải chờ hơn và receive window có thể không về 0.

### Thử nghiệm B — Receiver chậm hơn

Đổi thành:

~~~python
DELAY_SECONDS = 0.05
~~~

Receiver chỉ xử lý một khối 4 KiB sau mỗi 50 ms, tương đương tốc độ tiêu thụ ứng dụng khoảng 80 KiB/s trước khi tính overhead. Sender có thể phải chờ lâu hơn. Đừng để chương trình chạy quá lâu; có thể giảm TOTAL_BYTES nếu muốn rút ngắn thử nghiệm.

### Thử nghiệm C — Giảm receive buffer

Đổi:

~~~python
RECEIVE_BUFFER = 8 * 1024
~~~

Quan sát giá trị SO_RCVBUF thực tế mà hệ điều hành báo lại và xem receive window thay đổi. Một số hệ điều hành áp dụng giới hạn tối thiểu hoặc điều chỉnh buffer; không thể giả định window trên dây đúng bằng số byte truyền vào setsockopt.

### Thử nghiệm D — Tăng lượng dữ liệu

Đổi trong sender:

~~~python
TOTAL_BYTES = 8 * 1024 * 1024
~~~

Tăng dữ liệu giúp dễ quan sát buffer tích tụ, nhưng thời gian chạy sẽ dài hơn. Chỉ tăng khi thử nghiệm 2 MiB chưa tạo ra thay đổi window rõ ràng.

Ghi lại kết quả:

| Lần chạy | Delay receiver | SO_RCVBUF thực tế | Tổng byte | Tổng thời gian sender | Zero window? |
|---|---:|---:|---:|---:|---|
| A | 0 ms | Ghi giá trị thực tế | 2 MiB | Ghi kết quả | Có/Không |
| B | 20 ms | Ghi giá trị thực tế | 2 MiB | Ghi kết quả | Có/Không |
| C | 50 ms | Ghi giá trị thực tế | 2 MiB | Ghi kết quả | Có/Không |
| D | 50 ms | Ghi giá trị thực tế | 8 MiB | Ghi kết quả | Có/Không |

Không so sánh số liệu giữa các máy như một benchmark tuyệt đối. Hãy so sánh các lần chạy trên cùng máy, cùng phiên bản hệ điều hành và cùng cấu hình capture.

## 11. Kiểm tra trạng thái socket trên Linux

Trong lúc sender và receiver đang chạy, mở terminal thứ ba:

~~~bash
ss -tinm
~~~

Tìm connection có port 50007. Tùy kernel và phiên bản iproute2, output có thể cung cấp RTT, retransmission, congestion window, thông tin send/receive queue và bộ nhớ socket.

Các trường có thể hữu ích:

- Send-Q: dữ liệu đang chờ được gửi/được xử lý theo cách hiển thị của socket.
- Recv-Q: dữ liệu đã được nhận vào socket nhưng ứng dụng chưa đọc hết.
- rtt/rto: ước lượng thời gian khứ hồi và retransmission timeout.
- cwnd: congestion window phía sender.
- retrans: thông tin retransmission nếu kernel cung cấp.

Ý nghĩa cụ thể của Send-Q/Recv-Q phụ thuộc loại socket và trạng thái quan sát. Đừng coi một giá trị đơn lẻ là bằng chứng đầy đủ; đối chiếu với packet capture và log ứng dụng.

## 12. Điều gì xảy ra nếu cùng thử nghiệm dùng UDP?

UDP không có receive window end-to-end và không có flow control tích hợp tương đương TCP. Nếu receiver đọc datagram chậm, receive queue của UDP socket có thể đầy. Khi đó kernel có thể drop datagram mới; sender thường không tự động chậm lại chỉ vì receiver không đọc kịp.

~~~text
TCP:
Receiver đọc chậm
      |
      v
rwnd giảm / zero window
      |
      v
Sender bị điều tiết
      |
      v
sendall có thể phải chờ

UDP:
Receiver đọc chậm
      |
      v
UDP receive queue đầy
      |
      v
Datagram mới có thể bị drop
      |
      v
Sender vẫn có thể tiếp tục gửi
~~~

Nếu ứng dụng UDP cần backpressure, phải xây dựng ở tầng ứng dụng. Ví dụ:

- Receiver gửi thông điệp credit/ACK để sender chỉ gửi trong giới hạn cho phép.
- Sender dùng rate limiter hoặc pacing.
- Receiver quảng bá capacity hoặc queue depth.
- Sender giảm tốc độ khi nhận thông báo overload.
- Ứng dụng có sequence number để phát hiện datagram bị mất và cơ chế retry phù hợp.

Không phải datagram nào cũng nên retransmit. Với media thời gian thực, bỏ một frame cũ có thể tốt hơn gửi lại khi đã quá hạn. Với telemetry hoặc lệnh điều khiển, cần thiết kế reliability và deadline theo yêu cầu nghiệp vụ.

## 13. Troubleshooting khi không thấy backpressure

Nếu sender hoàn tất quá nhanh hoặc Wireshark không hiển thị zero window, kiểm tra:

1. Receiver có thực sự chạy và đang dùng đúng port không?
2. Sender có gửi đủ dữ liệu lớn hơn tổng buffer socket không?
3. SO_RCVBUF được hệ điều hành áp dụng là bao nhiêu?
4. Receiver có ngủ sau mỗi lần đọc không?
5. Capture có đúng loopback interface và đúng port không?
6. Wireshark có giải mã đúng TCP stream và cả hai hướng không?
7. Có capture drops hoặc packet offload làm thay đổi cách hiển thị không?
8. Hệ điều hành có autotuning hoặc giới hạn buffer khác cấu hình yêu cầu không?

Thử tăng TOTAL_BYTES, giảm RECEIVE_BUFFER hoặc tăng DELAY_SECONDS từng bước. Đừng thay đổi tất cả cùng lúc vì sẽ khó biết yếu tố nào tạo ra khác biệt.

Zero window không bắt buộc phải xuất hiện trong mọi lần chạy. Nếu sender chậm hơn receiver, buffer không đầy. Nếu kernel buffer lớn, lượng dữ liệu 2 MiB có thể chưa đủ làm window về 0. Nếu capture thiếu chiều receiver-to-sender, bạn có thể không thấy advertised window dù nó đã thay đổi.

## 14. Dọn dẹp sau thử nghiệm

- Dừng tcpdump hoặc Wireshark capture.
- Đợi sender và receiver kết thúc bình thường.
- Đóng các terminal hoặc tiến trình còn chạy.
- Xóa file pcap nếu không còn cần và tuân thủ chính sách lưu trữ.
- Không để receiver listen lâu trên port thử nghiệm sau khi hoàn tất.

Nếu chương trình bị dừng giữa chừng, đóng tiến trình receiver và sender rồi kiểm tra port đã được giải phóng trước khi chạy lại.

## 15. Những nhầm lẫn thường gặp

- **Receiver đọc chậm thì sender lập tức bị block.** Sai; dữ liệu có thể tích tụ trong send buffer, mạng và receive buffer trước khi backpressure lan tới ứng dụng sender.
- **Zero window là dấu hiệu congestion trên Internet.** Sai; zero window báo receiver không còn receive capacity, không phải congestion window của mạng.
- **Congestion window và receive window là một.** Sai; cwnd do sender quản lý để kiểm soát tải mạng, rwnd do receiver quảng bá để bảo vệ buffer.
- **sendall trả về nghĩa là receiver đã xử lý dữ liệu.** Sai; nó chỉ báo dữ liệu đã được gửi hết tới socket layer cục bộ theo API.
- **Mọi lần sendall chậm đều do zero window.** Sai; congestion control, scheduling, CPU, buffer và RTT cũng ảnh hưởng.
- **TCP zero window làm mất dữ liệu ngay lập tức.** Sai; sender dừng gửi dữ liệu mới vượt cửa sổ và dùng persist probe để kiểm tra khi cửa sổ mở lại.
- **UDP tự giảm tốc độ khi receiver không đọc kịp.** Sai; UDP không có flow control tích hợp; datagram có thể bị drop khi receive queue đầy.
- **SO_RCVBUF bằng đúng advertised window.** Sai; kernel accounting, window scaling, autotuning và giới hạn nền tảng ảnh hưởng giá trị thực tế.
- **Không thấy zero window nghĩa là không có backpressure.** Sai; sender vẫn có thể bị điều tiết bởi cửa sổ nhỏ, buffer hoặc congestion control mà không đạt zero window.

## Tự kiểm tra

1. Vì sao receiver đọc chậm làm receive buffer của kernel đầy dần?
2. rwnd khác cwnd ở mục đích và nơi quản lý như thế nào?
3. Zero window báo cho sender điều gì?
4. Khi receiver đọc thêm dữ liệu, window update có ý nghĩa gì?
5. Vì sao sender có thể gửi nhanh lúc đầu rồi sendall mới bắt đầu chậm?
6. sendall hoàn tất có chứng minh ứng dụng server đã xử lý dữ liệu không?
7. Vì sao UDP receiver chậm có thể làm mất datagram mà không làm sender tự chậm lại?
8. Nếu không thấy zero window trong capture, cần kiểm tra những yếu tố nào?

**Gợi ý trả lời:** (1) Ứng dụng lấy dữ liệu khỏi socket chậm hơn tốc độ dữ liệu đến, khiến receive queue tích tụ. (2) rwnd bảo vệ receive buffer của peer và được quảng bá trong TCP header; cwnd do sender quản lý để tránh quá tải mạng. (3) Receiver hiện không có receive capacity để nhận thêm byte trong cửa sổ. (4) Receiver đã giải phóng buffer và quảng bá khả năng nhận lớn hơn. (5) Kernel còn buffer ban đầu; khi buffer và cửa sổ bị lấp đầy, sender phải chờ. (6) Không; chỉ xác nhận dữ liệu đã được chuyển cho socket layer cục bộ theo API. (7) UDP không có flow control tích hợp; receive queue đầy có thể drop datagram. (8) Kiểm tra đúng interface/chiều, lượng dữ liệu, SO_RCVBUF thực tế, receiver delay, capture drops và autotuning.
