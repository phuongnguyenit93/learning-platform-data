# Mở đồng thời và các chuyển trạng thái liên quan

Trong kết nối TCP thông thường, một endpoint chủ động gửi SYN còn endpoint kia đang ở trạng thái lắng nghe. TCP cũng hỗ trợ **simultaneous open** (mở đồng thời): cả hai endpoint đều chủ động mở kết nối và SYN của chúng đi đến nhau trước khi một bên nhận được SYN-ACK.

Tình huống này ít gặp trong mô hình client/server truyền thống, nhưng hữu ích khi tìm hiểu TCP state machine, ứng dụng ngang hàng và một số kỹ thuật thiết lập kết nối xuyên NAT. Điểm quan trọng là hai phía cùng bắt đầu bằng active open; khi nhận SYN từ peer trong lúc đang chờ phản hồi, mỗi phía chuyển trạng thái và tiếp tục handshake theo quy tắc TCP.

## 1. Mở đồng thời là gì?

Mỗi kết nối TCP được xác định bởi giao thức và bộ bốn endpoint: IP nguồn, cổng nguồn, IP đích và cổng đích. Trong simultaneous open, hai máy đã biết endpoint của nhau và mỗi máy chủ động yêu cầu mở kết nối đến endpoint còn lại.

Giả sử:

- Endpoint A có địa chỉ `192.0.2.10:41000`.
- Endpoint B có địa chỉ `198.51.100.20:42000`.
- A gọi active open đến B, đồng thời B gọi active open đến A.
- A chọn Initial Sequence Number (ISN) là `a`; B chọn ISN là `b`.

Không endpoint nào cần ở trạng thái `LISTEN` cho kết nối này. Cả hai socket đều bắt đầu ở trạng thái `CLOSED`, thực hiện active open và chuyển sang `SYN-SENT` khi gửi SYN.

Để simultaneous open thành công, hai SYN phải thuộc cùng một kết nối TCP theo cặp endpoint đối ứng. Mỗi phía cần có socket và endpoint cục bộ phù hợp; định tuyến, firewall và thiết bị NAT trên đường đi cũng phải cho phép các packet bắt tay đến được peer. TCP hỗ trợ cơ chế này, nhưng không có nghĩa mọi mạng hoặc mọi cấu hình NAT đều cho phép nó hoạt động.

## 2. Trình tự handshake khi hai SYN đi chéo nhau

Giả sử A và B gửi SYN gần như cùng lúc. Mỗi bên đang ở `SYN-SENT` khi nhận SYN của bên kia.

1. A gửi `SYN` với `Seq=a`; B gửi `SYN` với `Seq=b`.
2. A nhận SYN của B khi đang ở `SYN-SENT`. A gửi `SYN-ACK` với `Seq=a`, `Ack=b+1` và chuyển sang `SYN-RECEIVED`.
3. B nhận SYN của A khi đang ở `SYN-SENT`. B gửi `SYN-ACK` với `Seq=b`, `Ack=a+1` và chuyển sang `SYN-RECEIVED`.
4. A nhận SYN-ACK của B, xác nhận SYN của B bằng ACK `b+1` và chuyển sang `ESTABLISHED`.
5. B nhận SYN-ACK của A, xác nhận SYN của A bằng ACK `a+1` và chuyển sang `ESTABLISHED`.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    Note over A,B: Cả hai thực hiện active open
    A->>B: SYN, Seq=a
    B->>A: SYN, Seq=b
    Note over A,B: Mỗi bên nhận SYN khi đang SYN-SENT
    A->>B: SYN-ACK, Seq=a, Ack=b+1
    B->>A: SYN-ACK, Seq=b, Ack=a+1
    A->>B: ACK, Seq=a+1, Ack=b+1
    B->>A: ACK, Seq=b+1, Ack=a+1
    Note over A,B: Cả hai ở ESTABLISHED
```

Vì SYN tiêu thụ một vị trí sequence number, ACK xác nhận SYN có giá trị ISN cộng một. SYN-ACK giữ sequence number ban đầu của SYN do chính endpoint đó gửi. Sau handshake, byte dữ liệu đầu tiên của A thường bắt đầu tại `a+1`, còn byte dữ liệu đầu tiên của B bắt đầu tại `b+1`.

Handshake simultaneous open có hai SYN ban đầu, hai SYN-ACK và các ACK xác nhận. Đây không phải là hai kết nối độc lập và cũng không phải một handshake thông thường có thêm một SYN không liên quan. Hai phía đang hoàn tất cùng một kết nối TCP.

## 3. Các chuyển trạng thái TCP liên quan

Trạng thái TCP phụ thuộc vào trạng thái hiện tại và segment nhận được. Trong simultaneous open, điểm đặc biệt là một endpoint đang `SYN-SENT` nhận được SYN chưa có ACK xác nhận SYN của chính nó.

| Trạng thái hiện tại | Sự kiện | Hành động TCP | Trạng thái tiếp theo |
| --- | --- | --- | --- |
| `CLOSED` | Ứng dụng yêu cầu active open | Gửi SYN | `SYN-SENT` |
| `SYN-SENT` | Nhận SYN từ peer, chưa xác nhận SYN cục bộ | Gửi SYN-ACK xác nhận SYN peer và tiếp tục SYN của mình | `SYN-RECEIVED` |
| `SYN-RECEIVED` | Nhận SYN-ACK hợp lệ xác nhận SYN cục bộ | Gửi ACK xác nhận SYN của peer | `ESTABLISHED` |
| `SYN-SENT` | Nhận SYN-ACK của một passive opener thông thường | Gửi ACK | `ESTABLISHED` |
| `SYN-SENT` | Hết thời gian chờ phản hồi | Truyền lại SYN theo bộ đếm và timer TCP | `SYN-SENT` |
| `SYN-RECEIVED` | Nhận lại SYN trùng lặp trong khi chờ hoàn tất | Có thể truyền lại SYN-ACK | `SYN-RECEIVED` |

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> SYN_SENT: active open / gửi SYN
    SYN_SENT --> SYN_RECEIVED: nhận SYN chéo / gửi SYN-ACK
    SYN_RECEIVED --> ESTABLISHED: nhận SYN-ACK xác nhận SYN cục bộ
    SYN_SENT --> ESTABLISHED: nhận SYN-ACK từ passive opener
    SYN_SENT --> SYN_SENT: timeout / retransmit SYN
    SYN_RECEIVED --> SYN_RECEIVED: SYN lặp / retransmit SYN-ACK
    ESTABLISHED --> [*]
```

Sơ đồ chỉ thể hiện các chuyển tiếp liên quan đến mở kết nối. TCP state machine đầy đủ còn có các nhánh xử lý RST, timeout, đóng kết nối và lỗi khác. Một packet capture có thể không hiển thị các trạng thái nội bộ trực tiếp; cần suy ra trạng thái từ cờ, sequence number, acknowledgment number và thứ tự packet.

## 4. So sánh simultaneous open với handshake thông thường

| Đặc điểm | Mở thông thường | Mở đồng thời |
| --- | --- | --- |
| Bên chủ động | Một endpoint | Cả hai endpoint |
| Bên còn lại lúc bắt đầu | Đang `LISTEN` | Cũng ở `SYN-SENT` |
| Packet đầu tiên | SYN từ active opener | SYN từ cả A và B |
| Phản hồi ban đầu | SYN-ACK từ passive opener | Mỗi bên phản hồi SYN chéo bằng SYN-ACK |
| Trạng thái trung gian | Active: `SYN-SENT`; passive: `SYN-RECEIVED` | Cả hai có thể đi từ `SYN-SENT` sang `SYN-RECEIVED` |
| Kết quả | Cả hai ở `ESTABLISHED` | Cả hai ở `ESTABLISHED` |

Điểm khác biệt nằm ở cách khởi tạo và chuyển trạng thái. Sau khi vào `ESTABLISHED`, hai kiểu kết nối cung cấp cùng dịch vụ TCP: byte được truyền tin cậy, có thứ tự và song công toàn phần.

## 5. Phân biệt mở đồng thời với hai kết nối riêng biệt

Hai tiến trình cùng gọi `connect()` không tự động có nghĩa là simultaneous open. Muốn là simultaneous open, các SYN phải hướng đến endpoint đối ứng của cùng một kết nối TCP. Nếu mỗi tiến trình kết nối đến một máy chủ hoặc cổng khác, chúng chỉ đang tạo hai kết nối độc lập.

Ví dụ một kết nối đồng thời:

```text
Endpoint A                         Endpoint B
192.0.2.10:41000  <------------>  198.51.100.20:42000
      active open                       active open
```

Hai chiều của bộ endpoint phải khớp nhau:

```text
A local  = 192.0.2.10:41000
A remote = 198.51.100.20:42000

B local  = 198.51.100.20:42000
B remote = 192.0.2.10:41000
```

Nếu một phía dùng cổng nguồn tạm thời do hệ điều hành tự chọn mà phía kia không biết cổng đó, peer có thể không gửi SYN đến đúng endpoint. Một số thiết kế peer-to-peer vì vậy cần trao đổi trước địa chỉ/cổng hoặc phối hợp qua một dịch vụ điều phối.

## 6. Simultaneous open trong ứng dụng ngang hàng và NAT

Trong mô hình client/server, máy chủ thường có địa chỉ và cổng ổn định, luôn `LISTEN`; máy khách biết endpoint đó và thực hiện active open. Trong một hệ thống ngang hàng, cả hai peer có thể muốn khởi tạo kết nối trực tiếp và không có một bên duy nhất đóng vai trò server thường trực.

Simultaneous open là một khả năng của TCP để xử lý tình huống hai bên cùng chủ động. Tuy nhiên, khi hai peer nằm sau NAT hoặc firewall stateful, việc trao đổi SYN có thể phức tạp hơn:

- NAT có thể chỉ tạo mapping sau khi thiết bị bên trong gửi packet ra ngoài.
- Firewall có thể chỉ cho phép packet đến khi đã có trạng thái hoặc mapping phù hợp.
- Hai peer cần biết endpoint công khai hoặc mapping mà peer kia có thể sử dụng.
- Một số NAT không hỗ trợ hoặc xử lý không ổn định kiểu kết nối xuyên trực tiếp này.
- Cần cơ chế điều phối ngoài băng (out-of-band coordination) để trao đổi thời điểm gửi SYN và thông tin endpoint.

Vì vậy, simultaneous TCP open là một phần của giao thức TCP, còn khả năng thiết lập kết nối peer-to-peer xuyên NAT phụ thuộc thêm vào hành vi NAT, firewall, định tuyến và cơ chế điều phối. Không nên giả định chỉ cần gọi `connect()` ở hai phía là mọi mạng đều kết nối được.

## 7. Ví dụ cách tổ chức hai peer chủ động kết nối

Ở mức socket API, mỗi peer cần tạo socket TCP, bind vào endpoint cục bộ đã thống nhất và gọi `connect()` đến endpoint của peer còn lại. Hai tiến trình phải phối hợp thời điểm thực hiện để SYN có cơ hội đi chéo nhau.

Pseudocode cho peer A:

```python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.bind(("192.0.2.10", 41000))
# Chờ tín hiệu điều phối để hai peer bắt đầu gần như đồng thời.
sock.connect(("198.51.100.20", 42000))
```

Pseudocode cho peer B:

```python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.bind(("198.51.100.20", 42000))
# Nhận cùng tín hiệu điều phối với peer A.
sock.connect(("192.0.2.10", 41000))
```

Đây là minh họa cấu trúc, không phải chương trình hoàn chỉnh để chạy nguyên trạng: cần thay địa chỉ bằng endpoint thật, xử lý lỗi, timeout, đóng socket và đồng bộ hai tiến trình. Trong thử nghiệm thực tế, nên chạy hai peer trên hai máy hoặc môi trường mạng riêng có thể kiểm soát, bắt gói ở cả hai đầu và xác nhận SYN thực sự đi đến peer.

Không nên dùng `listen()` trên cùng socket nếu mục tiêu là minh họa active open ở cả hai phía. `listen()` tạo passive open; simultaneous open yêu cầu cả hai endpoint khởi tạo kết nối chủ động.

## 8. Đọc simultaneous open trong packet capture

Giả sử A có ISN `1000` và B có ISN `7000`. Một capture lý tưởng có thể hiển thị:

| Thứ tự | Hướng | Cờ | Seq | Ack | Ý nghĩa |
| ---: | --- | --- | ---: | ---: | --- |
| 1 | A → B | SYN | 1000 | — | A chủ động mở |
| 2 | B → A | SYN | 7000 | — | B cũng chủ động mở |
| 3 | A → B | SYN, ACK | 1000 | 7001 | A xác nhận SYN của B |
| 4 | B → A | SYN, ACK | 7000 | 1001 | B xác nhận SYN của A |
| 5 | A → B | ACK | 1001 | 7001 | A xác nhận SYN-ACK của B |
| 6 | B → A | ACK | 7001 | 1001 | B xác nhận SYN-ACK của A |

Packet có thể đến theo thứ tự khác với bảng nếu độ trễ hai chiều khác nhau. Ví dụ, A có thể nhận SYN-ACK trước khi capture ghi nhận SYN-ACK ở chiều ngược lại. Hãy dựa vào sequence/ACK và trạng thái của từng endpoint thay vì yêu cầu timestamp phải khớp một thứ tự cố định.

Các bộ lọc Wireshark hữu ích:

```text
# SYN, không có ACK: bao gồm SYN khởi tạo từ cả hai phía
tcp.flags.syn == 1 && tcp.flags.ack == 0

# SYN-ACK
tcp.flags.syn == 1 && tcp.flags.ack == 1

# Một cặp địa chỉ/cổng cụ thể
tcp.port == 41000 || tcp.port == 42000
```

Trên Linux, có thể dùng:

```bash
# Bắt toàn bộ packet của cặp cổng thử nghiệm
sudo tcpdump -nn -i any 'tcp port 41000 or tcp port 42000'

# Kiểm tra trạng thái socket TCP
ss -nto
```

Để xác nhận simultaneous open, tìm hai SYN khởi tạo từ hai endpoint đối ứng, sau đó kiểm tra mỗi phía có gửi SYN-ACK xác nhận ISN của peer và cuối cùng trao đổi ACK để đạt `ESTABLISHED` hay không.

## 9. Sự cố thường gặp và cách khoanh vùng

| Quan sát | Khả năng | Hướng kiểm tra |
| --- | --- | --- |
| Chỉ thấy SYN từ A, B không thấy SYN từ A | Route, firewall hoặc endpoint B sai | Bắt gói tại B, kiểm tra route và cổng đích |
| Cả hai gửi SYN nhưng không nhận SYN của peer | Packet bị lọc hoặc NAT không tạo mapping phù hợp | Capture ở hai đầu và kiểm tra NAT/firewall |
| Một phía nhận SYN nhưng trả RST | Socket đích không ở `SYN-SENT`/`LISTEN` phù hợp hoặc endpoint không tồn tại | Kiểm tra socket bind, trạng thái TCP và endpoint được trao đổi |
| SYN được truyền lại nhiều lần | Không có phản hồi hoặc phản hồi không quay về | Kiểm tra chiều về, ACL, NAT mapping và timeout |
| Một phía ở `SYN-RECEIVED` lâu | SYN-ACK hoặc ACK cuối bị mất | Kiểm tra packet capture hai chiều và retransmission SYN-ACK |
| Handshake xong nhưng ứng dụng không trao đổi dữ liệu | Vấn đề ở socket hoặc giao thức ứng dụng | Kiểm tra socket handle, vòng đời ứng dụng và framing |

Simultaneous open khó chẩn đoán nếu chỉ bắt gói ở một đầu. Khi có thể, hãy thu capture đồng thời ở cả hai endpoint để biết packet nào thực sự rời máy, packet nào đến máy kia và nơi nào bắt đầu mất dấu.

## 10. Simultaneous open khác simultaneous close

Hai thuật ngữ mô tả hai giai đoạn khác nhau:

- **Simultaneous open** xảy ra khi cả hai endpoint chủ động mở kết nối bằng SYN. Các chuyển trạng thái đặc trưng nằm ở `SYN-SENT` và `SYN-RECEIVED`.
- **Simultaneous close** xảy ra khi cả hai endpoint gửi FIN trước khi nhận FIN của bên kia. Hai phía có thể đi qua `FIN-WAIT-1`, `CLOSING` và `TIME-WAIT` tùy thời điểm ACK và FIN đến.

Không nên nhầm hai tình huống này. Mở đồng thời liên quan đến thiết lập kết nối; đóng đồng thời liên quan đến kết thúc hai chiều của một kết nối đã thiết lập. Cả hai đều là trường hợp hợp lệ trong TCP state machine.

## 11. Những điểm cần nhớ

- Simultaneous open xảy ra khi cả hai endpoint cùng active open và SYN của chúng đi chéo nhau.
- Khi một endpoint ở `SYN-SENT` nhận SYN từ peer, nó gửi SYN-ACK và chuyển sang `SYN-RECEIVED`.
- Sau khi nhận SYN-ACK xác nhận SYN cục bộ, endpoint gửi ACK và chuyển sang `ESTABLISHED`.
- Hai SYN ban đầu thuộc cùng một kết nối TCP theo cặp endpoint đối ứng, không phải hai kết nối riêng biệt.
- Simultaneous open không cần socket `LISTEN` cho kết nối đó; mỗi bên dùng active open qua `connect()`.
- TCP hỗ trợ simultaneous open, nhưng NAT, firewall, định tuyến và trao đổi endpoint có thể khiến kết nối peer-to-peer thất bại.
- Simultaneous close là tình huống khác, xảy ra khi hai bên cùng bắt đầu đóng một kết nối đã thiết lập.
- Khi chẩn đoán, đối chiếu SYN hai chiều, SYN-ACK, ACK, sequence number, trạng thái socket và packet capture tại cả hai đầu.
