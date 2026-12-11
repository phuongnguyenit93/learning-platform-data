# FIN-WAIT-1 và FIN-WAIT-2

TCP đóng kết nối theo từng chiều. Khi một ứng dụng chủ động kết thúc việc gửi dữ liệu, TCP gửi segment có cờ FIN để báo rằng chiều gửi của nó đã hoàn tất. Phía gửi FIN vẫn có thể tiếp tục nhận dữ liệu từ peer trong khi chờ peer đóng chiều ngược lại. Hai trạng thái **FIN-WAIT-1** và **FIN-WAIT-2** mô tả phần đầu của quá trình đóng chủ động này.

FIN-WAIT-1 bắt đầu sau khi TCP gửi FIN và đang chờ xác nhận FIN đó. Khi FIN được peer xác nhận, kết nối chuyển sang FIN-WAIT-2: chiều gửi cục bộ đã được xác nhận kết thúc, nhưng TCP vẫn chờ peer gửi FIN để kết thúc chiều còn lại. Vì vậy, FIN-WAIT-2 là trạng thái half-close hợp lệ, không tự động có nghĩa kết nối bị lỗi.

Sau bài học, bạn có thể:

- Giải thích điều kiện đi vào FIN-WAIT-1 và FIN-WAIT-2.
- Phân biệt việc FIN được gửi, FIN được ACK và FIN của peer được nhận.
- Theo dõi sequence number và acknowledgment number trong quá trình đóng TCP.
- Giải thích vì sao FIN-WAIT-2 vẫn có thể nhận dữ liệu từ peer.
- Phân biệt đóng tuần tự với simultaneous close và trạng thái CLOSING.
- Dùng `ss`, `netstat`, PowerShell hoặc Wireshark để quan sát và chẩn đoán các trạng thái này.

## 1. Đóng TCP là quá trình kết thúc hai chiều

TCP là kết nối song công toàn phần. Một kết nối có hai luồng byte độc lập:

- Chiều A → B: A gửi dữ liệu và B nhận dữ liệu.
- Chiều B → A: B gửi dữ liệu và A nhận dữ liệu.

FIN chỉ kết thúc chiều gửi của bên phát FIN. Khi A gửi FIN, A cam kết không gửi thêm byte nào sau FIN trên chiều A → B. A vẫn có thể nhận dữ liệu từ B trên chiều B → A cho đến khi B cũng kết thúc chiều gửi.

Ví dụ, một client gửi yêu cầu, sau đó gọi `shutdown(SHUT_WR)`. Server đọc hết yêu cầu và nhận EOF ở chiều từ client. Server vẫn có thể gửi phản hồi. Client phải tiếp tục đọc phản hồi dù đã gửi FIN. Khi server gửi FIN, chiều còn lại mới được kết thúc.

```text
Client                                           Server
  |                                                |
  |  Request bytes                                 |
  |----------------------------------------------->|
  |                                                |
  |  FIN                                           |
  |----------------------------------------------->|
  |                                                |  đọc hết request
  |                                                |  nhận EOF từ client
  |                                                |
  |  ACK của FIN                                   |
  |<-----------------------------------------------|
  |                                                |
  |  Response bytes                                |
  |<-----------------------------------------------|
  |                                                |
  |  FIN                                           |
  |<-----------------------------------------------|
  |                                                |
  |  ACK                                           |
  |----------------------------------------------->|
```

Sơ đồ trên thể hiện đóng tuần tự: client chủ động đóng trước, server xác nhận FIN rồi tiếp tục gửi phản hồi trước khi đóng chiều gửi của mình.

## 2. FIN tiêu thụ một vị trí trong sequence space

FIN là một cờ TCP trong header. FIN không phải payload và không chứa thông điệp văn bản như “đã đóng”. Tuy nhiên, FIN tiêu thụ một vị trí trong sequence space, giống SYN. Vì vậy, peer xác nhận FIN bằng ACK có số thứ tự kế tiếp sau vị trí FIN.

Giả sử client đã gửi 500 byte dữ liệu, byte cuối có sequence number 1500. FIN tiếp theo có thể dùng `SEQ=1501`. Server xác nhận FIN bằng `ACK=1502`:

```text
Client -> Server: FIN, SEQ=1501
Server -> Client: ACK, ACK=1502
```

ACK bằng 1502 cho biết server đã nhận FIN ở vị trí 1501 và đang chờ vị trí tiếp theo. Nếu ACK của FIN được gộp cùng dữ liệu hoặc cờ khác trong một segment, ý nghĩa xác nhận vẫn như vậy.

Khi đọc capture, đừng nhầm ba sự kiện:

1. **FIN được gửi:** bên phát đã yêu cầu kết thúc chiều gửi của mình.
2. **FIN được ACK:** peer xác nhận đã nhận FIN; phía phát FIN có thể chuyển từ FIN-WAIT-1 sang FIN-WAIT-2.
3. **FIN của peer được nhận:** chiều gửi ngược lại cũng kết thúc; sau khi xử lý ACK liên quan, phía chủ động đóng có thể tiến đến TIME-WAIT.

Việc một FIN được ACK không đồng nghĩa toàn bộ kết nối đã đóng. Nó chỉ xác nhận một chiều gửi đã kết thúc.

## 3. FIN-WAIT-1: đã gửi FIN, đang chờ xác nhận

Một TCP endpoint đi vào **FIN-WAIT-1** khi ứng dụng chủ động đóng chiều gửi trong lúc kết nối đang ở ESTABLISHED, thường thông qua `close()` hoặc `shutdown(SHUT_WR)` theo cách triển khai và vòng đời socket. TCP xếp dữ liệu đã gửi trước đó theo đúng thứ tự rồi phát FIN ở cuối luồng gửi.

Trong FIN-WAIT-1, endpoint đang chờ peer xác nhận FIN của mình. Trong thời gian này, các tình huống sau có thể xảy ra:

- Peer gửi ACK xác nhận FIN: endpoint chuyển sang FIN-WAIT-2.
- Peer gửi FIN trước khi FIN cục bộ được xác nhận: đây có thể là simultaneous close; endpoint chuyển sang CLOSING và tiếp tục chờ ACK cho FIN của chính mình.
- Peer gửi một segment vừa chứa FIN vừa xác nhận FIN cục bộ: cả hai chiều đã kết thúc; endpoint có thể chuyển thẳng sang TIME-WAIT.
- FIN hoặc ACK bị mất: TCP có thể truyền lại segment điều khiển theo cơ chế retransmission và timer.

FIN-WAIT-1 thường ngắn trong kết nối khỏe mạnh. Nếu một kết nối nằm lâu ở trạng thái này, cần xem FIN có thực sự rời máy hay không, peer có nhận được FIN không, ACK có quay về không và có retransmission hoặc lọc gói trên đường đi không.

### Ví dụ luồng đóng bình thường

Giả sử client đang ở ESTABLISHED và quyết định đóng chiều gửi:

| Bước | Hướng | Segment | Kết quả phía client |
|---|---|---|---|
| 1 | Client → Server | FIN | Đi vào FIN-WAIT-1 |
| 2 | Server → Client | ACK của FIN | FIN được xác nhận; chuyển sang FIN-WAIT-2 |
| 3 | Server → Client | Có thể tiếp tục gửi dữ liệu | Client vẫn nhận dữ liệu bình thường |
| 4 | Server → Client | FIN | Peer kết thúc chiều gửi còn lại |
| 5 | Client → Server | ACK của FIN | Client đi vào TIME-WAIT sau khi xác nhận FIN peer |

Các segment dữ liệu của server có thể xuất hiện giữa bước 2 và bước 4. Đây là hành vi hợp lệ của half-close.

## 4. FIN-WAIT-2: FIN cục bộ đã được xác nhận

Endpoint đi vào **FIN-WAIT-2** sau khi nhận ACK xác nhận FIN mà chính nó đã gửi. Từ thời điểm này, TCP biết peer đã nhận yêu cầu kết thúc chiều gửi cục bộ. Tuy nhiên, peer có thể vẫn cần thời gian để hoàn tất công việc và gửi dữ liệu cuối cùng.

Trong FIN-WAIT-2:

- Endpoint không còn gửi thêm dữ liệu ứng dụng theo chiều đã đóng.
- Endpoint vẫn nhận dữ liệu TCP hợp lệ từ peer.
- Peer có thể gửi nhiều segment dữ liệu trước khi gửi FIN.
- Khi FIN của peer đến đúng thứ tự, endpoint xác nhận FIN và thường chuyển sang TIME-WAIT.

Điều này giải thích vì sao FIN-WAIT-2 không đồng nghĩa “socket không còn hoạt động”. Một chiều đã kết thúc, chiều kia vẫn có thể truyền dữ liệu.

### Ví dụ half-close trong ứng dụng

Client gửi yêu cầu hoàn chỉnh rồi gọi:

```python
sock.sendall(b"request body")
sock.shutdown(socket.SHUT_WR)

# Vẫn đọc phản hồi từ server sau khi đã gửi FIN.
response = bytearray()
while True:
    chunk = sock.recv(4096)
    if chunk == b"":
        break
    response.extend(chunk)
```

Sau `shutdown(socket.SHUT_WR)`, client không gửi thêm byte nào trên chiều gửi. Khi server xác nhận FIN, TCP ở phía client có thể ở FIN-WAIT-2 trong lúc chờ phản hồi. Server có thể xử lý yêu cầu, gửi dữ liệu phản hồi rồi mới phát FIN của mình.

Đây là một lý do ứng dụng đôi khi chủ động half-close thay vì đóng hoàn toàn socket ngay sau khi gửi yêu cầu: peer cần nhận biết yêu cầu đã kết thúc nhưng client vẫn cần đọc kết quả.

## 5. FIN-WAIT-1, FIN-WAIT-2 và CLOSING khi đóng đồng thời

Không phải kết nối nào cũng đóng theo thứ tự “một bên gửi FIN, bên kia ACK, sau đó bên kia mới gửi FIN”. Hai ứng dụng có thể cùng quyết định kết thúc gần như đồng thời. Đây là **simultaneous close**.

Nếu endpoint đang ở FIN-WAIT-1 nhận FIN của peer trước khi ACK xác nhận FIN cục bộ đến, endpoint chuyển sang **CLOSING**. Nó đã biết peer cũng kết thúc chiều gửi, nhưng vẫn chờ ACK cho FIN của chính mình. Khi ACK đó đến, endpoint chuyển sang TIME-WAIT.

```text
Endpoint A                                      Endpoint B
    |                                                |
    |  FIN                                           |
    |----------------------------------------------->|
    |                                                |
    |  FIN                                           |
    |<-----------------------------------------------|
    |                                                |
    |  A nhận FIN khi FIN cục bộ chưa được ACK        |
    |  FIN-WAIT-1 -> CLOSING                         |
    |                                                |
    |  ACK xác nhận FIN của A                        |
    |<-----------------------------------------------|
    |                                                |
    |  CLOSING -> TIME-WAIT                          |
    |                                                |
```

Trong thực tế, ACK và FIN có thể được gộp hoặc đến theo thứ tự khác nhau. Nếu endpoint ở FIN-WAIT-1 nhận segment FIN đồng thời ACK xác nhận FIN của chính nó, nó có thể đi thẳng vào TIME-WAIT thay vì ở CLOSING. Điều kiện chuyển trạng thái phụ thuộc việc FIN cục bộ đã được xác nhận hay chưa.

Đừng nhầm CLOSING với FIN-WAIT-2:

- FIN-WAIT-2: FIN cục bộ đã được ACK; endpoint chỉ còn chờ FIN của peer.
- CLOSING: endpoint đã nhận FIN của peer nhưng FIN cục bộ vẫn chưa được ACK.

## 6. Sơ đồ chuyển trạng thái rút gọn

Sơ đồ sau tập trung vào phía chủ động đóng kết nối từ ESTABLISHED:

```text
                    ứng dụng đóng chiều gửi
              ESTABLISHED -------------------->
                                                   FIN-WAIT-1
                                                      |
                         ACK xác nhận FIN cục bộ     |
                         <----------------------------+
                                                      v
                                                  FIN-WAIT-2
                                                      |
                         nhận FIN từ peer             |
                         + gửi ACK                    |
                         ---------------------------->
                                                   TIME-WAIT

FIN-WAIT-1 -- nhận FIN trước ACK FIN cục bộ --> CLOSING
     |                                             |
     | nhận FIN đồng thời ACK FIN cục bộ           | ACK FIN cục bộ
     +---------------------> TIME-WAIT <-----------+
```

Đây là sơ đồ học tập rút gọn. TCP có nhiều nhánh xử lý khác tùy trạng thái, segment đến và cách ACK/FIN được kết hợp. Khi chẩn đoán, hãy xác định trạng thái hiện tại cùng segment cụ thể đã kích hoạt chuyển trạng thái.

| Trạng thái | FIN cục bộ | FIN của peer | Điều đang chờ |
|---|---|---|---|
| FIN-WAIT-1 | Đã gửi | Chưa nhận hoặc chưa xử lý | ACK xác nhận FIN cục bộ; có thể nhận FIN peer trước ACK |
| FIN-WAIT-2 | Đã gửi và được ACK | Chưa nhận | FIN của peer |
| CLOSING | Đã gửi nhưng chưa được ACK | Đã nhận | ACK xác nhận FIN cục bộ |
| TIME-WAIT | Đã gửi và được xác nhận | Đã nhận | Hết thời gian TIME-WAIT theo TCP |

## 7. Vì sao FIN-WAIT-2 có thể tồn tại lâu?

FIN-WAIT-2 có thể là trạng thái bình thường nếu peer cần xử lý công việc trước khi đóng chiều gửi. Ví dụ, client gửi yêu cầu và half-close; server đọc EOF, thực hiện truy vấn cơ sở dữ liệu hoặc tạo báo cáo, sau đó gửi phản hồi và FIN. Trong thời gian server xử lý, client ở FIN-WAIT-2.

Tuy nhiên, FIN-WAIT-2 kéo dài có thể cho thấy peer không bao giờ gửi FIN. Một số nguyên nhân thường gặp:

- Ứng dụng peer giữ chiều gửi mở vì quên gọi `shutdown()` hoặc `close()`.
- Giao thức ứng dụng chờ một điều kiện kết thúc nhưng hai bên không thống nhất framing.
- Peer bị treo hoặc không còn tiến trình xử lý socket.
- FIN của peer bị lọc hoặc mất trên đường truyền và không được truyền lại thành công.
- Ứng dụng chủ động half-close để nhận dữ liệu vô thời hạn, nhưng không đặt timeout hoặc chính sách hủy.

Hệ điều hành có thể áp dụng timer hoặc chính sách quản lý FIN-WAIT-2 cho socket đã bị đóng ở phía ứng dụng. Cách quản lý và thời gian cụ thể khác nhau giữa hệ điều hành, cấu hình và trạng thái socket. Không nên giả định mọi FIN-WAIT-2 đều tự hết sau cùng một khoảng thời gian trên mọi nền tảng.

FIN-WAIT-1 kéo dài thường gợi ý vấn đề xác nhận FIN cục bộ; FIN-WAIT-2 kéo dài thường gợi ý peer chưa kết thúc chiều gửi còn lại. Đây là hướng điều tra ban đầu, không phải kết luận chắc chắn chỉ dựa trên tên trạng thái.

## 8. Quan sát trạng thái bằng công cụ hệ điều hành

### Linux: `ss`

Liệt kê socket TCP và trạng thái:

```bash
ss -tan
```

Lọc các socket ở FIN-WAIT-1 hoặc FIN-WAIT-2:

```bash
ss -tan state fin-wait-1
ss -tan state fin-wait-2
```

Hiển thị thêm tiến trình sở hữu socket (có thể cần quyền phù hợp):

```bash
sudo ss -tanp
```

Các cột địa chỉ local/peer giúp xác định kết nối nào đang ở trạng thái cần điều tra. Thông tin PID/process giúp tìm ứng dụng sở hữu socket.

### Windows: PowerShell

Liệt kê kết nối ở FIN-WAIT-1 và FIN-WAIT-2:

```powershell
Get-NetTCPConnection -State FinWait1
Get-NetTCPConnection -State FinWait2
```

Để xem tiến trình sở hữu kết nối, đọc trường `OwningProcess` rồi đối chiếu:

```powershell
Get-NetTCPConnection -State FinWait2 |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

Get-Process -Id <PID>
```

Tên trạng thái có thể được hiển thị theo cách khác trong `netstat -ano`, tùy công cụ và hệ điều hành. Trên Windows, `netstat -ano` cũng giúp xem endpoint và PID để điều tra thêm.

### Wireshark

Các display filter sau giúp tìm segment điều khiển:

| Display filter | Mục đích |
|---|---|
| `tcp.flags.fin == 1` | Tìm segment có FIN |
| `tcp.flags.ack == 1` | Tìm segment có ACK |
| `tcp.flags.reset == 1` | Tìm segment có RST để phân biệt reset với đóng có trật tự |
| `tcp.stream == 0` | Giới hạn vào một luồng TCP cụ thể; thay số stream theo capture |
| `tcp.analysis.retransmission` | Tìm retransmission mà Wireshark nhận diện |
| `tcp.analysis.lost_segment` | Tìm dấu hiệu segment bị thiếu trong capture/luồng quan sát |

Khi phân tích một luồng:

1. Xác định endpoint nào gửi FIN trước.
2. Ghi Sequence Number của FIN và ACK dự kiến (FIN SEQ + 1, tính modulo (2^{32})).
3. Xác định ACK xác nhận FIN có quay về endpoint phát FIN không.
4. Sau ACK, kiểm tra endpoint có còn nhận payload từ peer trong FIN-WAIT-2 không.
5. Tìm FIN từ peer và ACK tương ứng; kiểm tra chuyển sang TIME-WAIT.
6. Nếu thiếu ACK hoặc FIN, kiểm tra retransmission, packet loss, firewall và điểm capture.

Wireshark không nhìn trực tiếp trạng thái nội bộ của socket trên mọi máy. Nó suy ra hành vi từ packet quan sát được. Muốn xác nhận trạng thái kernel, hãy đối chiếu capture với `ss`, `netstat` hoặc `Get-NetTCPConnection` trên endpoint.

## 9. Ví dụ chẩn đoán

### Trường hợp A: FIN-WAIT-1 tồn tại lâu

Một máy khách chủ động đóng kết nối. Lệnh xem socket cho thấy FIN-WAIT-1 kéo dài. Trong capture, máy khách gửi FIN nhiều lần nhưng không thấy ACK từ server.

Hướng điều tra:

- Kiểm tra capture ở phía server xem FIN có đến hay không.
- Nếu FIN đến server nhưng ACK không rời server, kiểm tra TCP stack và trạng thái socket phía server.
- Nếu ACK rời server nhưng không đến client, kiểm tra đường về, firewall, NAT và điểm capture.
- Kiểm tra retransmission timer và liệu peer có gửi RST hay không.

Không nên kết luận server cố tình bỏ qua kết nối chỉ từ FIN-WAIT-1; packet có thể bị mất hoặc bị lọc.

### Trường hợp B: FIN-WAIT-2 tồn tại lâu

Client gửi FIN, nhận ACK và chuyển sang FIN-WAIT-2. Sau đó không thấy FIN từ server. Server vẫn giữ kết nối hoặc ứng dụng đang chờ thêm một sự kiện.

Hướng điều tra:

- Xác định server có tiếp tục gửi payload hay không.
- Kiểm tra logic server có điều kiện kết thúc chiều gửi rõ ràng không.
- Xác nhận ứng dụng server có gọi `shutdown(SHUT_WR)` hoặc đóng socket khi hoàn tất không.
- Đặt timeout hoặc deadline ở giao thức ứng dụng nếu không thể chờ vô hạn.
- Nếu server đã gửi FIN nhưng client không thấy, kiểm tra packet capture hai phía và đường truyền.

### Trường hợp C: thấy CLOSING

Hai endpoint cùng gửi FIN gần như đồng thời. Một phía nhận FIN của peer trước khi ACK FIN của mình được ghi nhận, nên đi vào CLOSING. Khi ACK FIN cục bộ đến, nó chuyển sang TIME-WAIT.

Đây là một nhánh hợp lệ của TCP state machine. Không cần giả định có lỗi chỉ vì capture hiển thị hai FIN gần nhau hoặc socket tạm thời ở CLOSING.

## 10. Bài thực hành

1. **Đóng tuần tự:** tạo client và server TCP cục bộ. Client gửi yêu cầu, gọi `shutdown(SHUT_WR)`; server đọc đến EOF, gửi phản hồi, sau đó đóng chiều gửi. Quan sát FIN, ACK và trạng thái socket ở hai phía.
2. **Nhận dữ liệu trong FIN-WAIT-2:** sửa server để chờ một khoảng thời gian ngắn sau khi đọc EOF rồi mới gửi phản hồi. Trong khoảng chờ, quan sát client ở FIN-WAIT-2 và xác nhận client vẫn nhận được dữ liệu khi server gửi.
3. **Simultaneous close:** trong một chương trình lab, cho cả client và server chủ động gọi `shutdown(SHUT_WR)` gần như đồng thời. Dùng Wireshark tìm FIN hai chiều và kiểm tra có xuất hiện CLOSING hay không. Do timing và cách triển khai, không phải lần chạy nào cũng quan sát được CLOSING.
4. **Đối chiếu trạng thái và packet:** chạy `ss -tan` trên Linux hoặc `Get-NetTCPConnection` trên Windows trong khi đóng kết nối. So sánh trạng thái socket với các FIN/ACK trong capture.
5. **Tìm nguyên nhân FIN-WAIT-2 lâu:** tạo một server lab cố ý giữ chiều gửi mở sau khi đọc yêu cầu. Quan sát FIN-WAIT-2 ở client, sau đó cho server kết thúc chiều gửi và ghi lại chuyển trạng thái.

Chỉ thực hiện bài lab trên máy và mạng bạn kiểm soát. Không tạo lưu lượng hoặc can thiệp kết nối của hệ thống bên ngoài.

## 11. Những nhầm lẫn thường gặp

- **“FIN-WAIT-1 nghĩa là đang chờ FIN của peer.”** Không chính xác. Trọng tâm của FIN-WAIT-1 là chờ ACK cho FIN cục bộ; FIN peer có thể đến trong thời gian này và dẫn sang CLOSING hoặc TIME-WAIT.
- **“FIN-WAIT-2 nghĩa là toàn bộ kết nối đã đóng.”** Không đúng. Chiều gửi cục bộ đã được xác nhận kết thúc, nhưng chiều nhận vẫn có thể nhận dữ liệu.
- **“ACK FIN đồng nghĩa peer đã đóng cả hai chiều.”** Không đúng. ACK chỉ xác nhận FIN của chiều tương ứng.
- **“FIN là một byte payload.”** Không đúng. FIN là cờ điều khiển và tiêu thụ một vị trí sequence space, nhưng không phải byte dữ liệu ứng dụng.
- **“FIN-WAIT-2 luôn là lỗi.”** Không đúng. Nó có thể là trạng thái half-close hợp lệ trong khi peer hoàn tất công việc.
- **“CLOSING và FIN-WAIT-2 giống nhau.”** Không đúng. CLOSING chờ ACK cho FIN cục bộ sau khi đã nhận FIN peer; FIN-WAIT-2 đã nhận ACK FIN cục bộ và đang chờ FIN peer.
- **“Mọi kết nối đều đóng theo bốn segment FIN/ACK cố định.”** Không đúng. ACK có thể gộp với dữ liệu hoặc FIN; simultaneous close cũng có thể tạo nhánh trạng thái khác.
- **“Chỉ nhìn tên state là biết chính xác lỗi.”** Không đúng. Cần kết hợp trạng thái socket, packet capture, tiến trình sở hữu socket và logic ứng dụng.

## 12. Kiểm tra mức độ nắm vững

Trước khi chuyển sang nội dung TCP state tiếp theo, hãy tự trả lời:

- [ ] Điều gì khiến một endpoint đi vào FIN-WAIT-1?
- [ ] ACK nào khiến FIN-WAIT-1 chuyển sang FIN-WAIT-2?
- [ ] Vì sao FIN-WAIT-2 vẫn có thể nhận payload từ peer?
- [ ] FIN của peer làm FIN-WAIT-2 chuyển sang trạng thái nào?
- [ ] Khi nào endpoint đi vào CLOSING trong simultaneous close?
- [ ] Phân biệt CLOSING với FIN-WAIT-2 bằng FIN/ACK nào còn đang chờ?
- [ ] Vì sao ACK của FIN có giá trị SEQ của FIN cộng một?
- [ ] Những nguyên nhân nào có thể khiến FIN-WAIT-1 hoặc FIN-WAIT-2 kéo dài?
- [ ] Làm thế nào đối chiếu trạng thái kernel với packet capture?
- [ ] Vì sao không thể kết luận một kết nối lỗi chỉ dựa trên FIN-WAIT-2?

Bạn đã nắm vững chủ đề khi có thể đọc chuỗi FIN/ACK, xác định đúng thời điểm chuyển FIN-WAIT-1 sang FIN-WAIT-2, giải thích dữ liệu vẫn có thể đến trong FIN-WAIT-2 và nhận diện nhánh CLOSING khi hai bên đóng đồng thời.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| FIN-WAIT-1 | Trạng thái của phía chủ động đóng sau khi gửi FIN và đang chờ FIN được xác nhận hoặc xử lý nhánh đóng đồng thời |
| FIN-WAIT-2 | Trạng thái sau khi FIN cục bộ được ACK; tiếp tục chờ FIN từ peer |
| CLOSING | Trạng thái simultaneous close khi đã nhận FIN peer nhưng FIN cục bộ chưa được ACK |
| TIME-WAIT | Trạng thái chờ sau khi đóng để xử lý segment trễ và retransmission FIN cuối |
| FIN | Cờ TCP kết thúc chiều gửi của endpoint phát FIN |
| Half-close | Tình trạng một chiều TCP đã kết thúc trong khi chiều còn lại vẫn có thể hoạt động |
| Simultaneous close | Hai endpoint cùng khởi tạo đóng kết nối gần như đồng thời |
| Sequence space | Không gian số thứ tự dùng để đánh số byte và các cờ SYN/FIN |
| ACK | Segment xác nhận dữ liệu hoặc FIN đã nhận theo sequence number |
