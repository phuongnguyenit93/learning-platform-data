# Kết nối, độ tin cậy, thứ tự và ranh giới thông điệp

TCP và UDP đều là giao thức tầng vận chuyển của bộ giao thức IP. Chúng giúp ứng dụng gửi dữ liệu giữa các tiến trình trên những máy khác nhau bằng địa chỉ IP và số cổng, nhưng cung cấp hai cách giao tiếp khác nhau. TCP tạo một kết nối logic và cung cấp luồng byte tin cậy, có thứ tự. UDP gửi từng datagram độc lập, giữ ranh giới của mỗi datagram và giảm phần việc mà tầng vận chuyển phải thực hiện.

Hiểu được khác biệt này giúp chọn giao thức phù hợp, thiết kế định dạng dữ liệu và tìm nguyên nhân khi kết nối chậm, mất dữ liệu hoặc không nhận được phản hồi.

Sau bài học, bạn có thể:

- Mô tả TCP thiết lập, duy trì và đóng kết nối như thế nào.
- Giải thích ACK, số thứ tự, truyền lại, điều khiển luồng và điều khiển tắc nghẽn.
- Phân biệt luồng byte TCP với datagram UDP và hiểu ý nghĩa của ranh giới thông điệp.
- Mô tả cách socket TCP và UDP được ứng dụng sử dụng.
- Chọn TCP hoặc UDP theo yêu cầu về độ tin cậy, thứ tự, độ trễ và khả năng chịu mất gói.
- Đọc dấu hiệu cơ bản trong kết quả `ss`, `netstat`, `tcpdump` và Wireshark để khoanh vùng sự cố.

## 1. TCP và UDP nằm ở đâu trong đường truyền?

Ứng dụng thường làm việc với socket do hệ điều hành cung cấp. Socket cho phép ứng dụng gửi hoặc nhận dữ liệu qua một giao thức vận chuyển. TCP và UDP dùng số cổng để phân phối dữ liệu đến đúng tiến trình trên máy đích; địa chỉ IP giúp đưa gói tin đến đúng máy.

Một cách hình dung đơn giản:

```text
Ứng dụng A                         Ứng dụng B
    |                                  ^
  socket                             socket
    |                                  ^
   TCP hoặc UDP  ---------------->  TCP hoặc UDP
    |                                  ^
    +------------- IP ----------------+
```

Địa chỉ IP cùng số cổng xác định một đầu cuối giao tiếp. Với một kết nối TCP, hệ điều hành phân biệt kết nối bằng bộ bốn: IP nguồn, cổng nguồn, IP đích và cổng đích. Nhờ vậy, một máy chủ có thể phục vụ nhiều kết nối cùng lúc trên một cổng lắng nghe, chẳng hạn cổng HTTPS 443.

## 2. TCP: kết nối và luồng byte tin cậy

TCP (Transmission Control Protocol) cung cấp một luồng byte hai chiều giữa hai đầu cuối. Trước khi trao đổi dữ liệu thông thường, hai phía thiết lập trạng thái kết nối. Trong quá trình truyền, TCP đánh số byte, xác nhận dữ liệu đã nhận và truyền lại phần bị mất khi cần.

### 2.1. Bắt tay ba bước

Một kết nối TCP thường bắt đầu bằng quy trình bắt tay ba bước:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN (đề nghị mở kết nối, số thứ tự ban đầu)
    S->>C: SYN + ACK (đồng ý và xác nhận SYN)
    C->>S: ACK (xác nhận SYN của server)
    Note over C,S: Kết nối TCP được thiết lập
    C->>S: Dữ liệu ứng dụng
```

1. Client gửi `SYN` để yêu cầu mở kết nối và thông báo số thứ tự ban đầu của mình.
2. Server trả `SYN-ACK`: chấp nhận yêu cầu, đồng thời xác nhận SYN của client và gửi số thứ tự ban đầu của server.
3. Client gửi `ACK` xác nhận SYN của server. Hai phía có thể bắt đầu trao đổi dữ liệu.

Bắt tay giúp hai đầu cuối đồng bộ trạng thái và số thứ tự. Nó không xác nhận rằng ứng dụng phía server đang hoạt động đúng, rằng người dùng đã đăng nhập, hay rằng một phiên TLS đã hoàn tất. Những việc đó thuộc các lớp hoặc bước xử lý khác.

Nếu server không phản hồi SYN, client có thể gửi lại SYN sau một khoảng chờ. Nguyên nhân có thể là server không lắng nghe cổng đó, firewall chặn gói, đường truyền gặp sự cố hoặc máy đích không thể truy cập. Một gói `RST` thường biểu thị kết nối bị từ chối hoặc bị đặt lại; cần xem ngữ cảnh và vị trí phát gói để kết luận.

### 2.2. Số thứ tự, ACK và truyền lại

TCP đánh số các byte trong luồng. Bên nhận gửi ACK để báo cho bên gửi biết dữ liệu đã nhận liên tục đến đâu. ACK thông thường là xác nhận cộng dồn: ACK mang giá trị N có nghĩa bên nhận đang chờ byte N tiếp theo. Các tùy chọn như Selective Acknowledgment (SACK) có thể cho bên gửi biết thêm những đoạn dữ liệu đã đến ngoài phần liên tục đó.

Ví dụ, bên gửi phát các byte theo thứ tự 1000–1499 rồi 1500–1999. Nếu đoạn thứ hai đến trước hoặc đoạn đầu bị mất, bên nhận chưa thể chuyển phần byte thiếu cho ứng dụng như một luồng liên tục. ACK và thông tin SACK giúp bên gửi nhận biết tiến độ; TCP có thể truyền lại đoạn bị thiếu. Bên nhận loại bỏ dữ liệu trùng và sắp xếp lại byte trước khi giao luồng cho ứng dụng.

TCP có thể phát hiện lỗi bit bằng checksum. Nếu dữ liệu không hợp lệ hoặc bị mất trên đường truyền, cơ chế xác nhận và truyền lại giúp phục hồi luồng byte. Việc truyền lại có thể được kích hoạt bởi bộ định thời hết hạn hoặc các dấu hiệu mất gói như ACK trùng lặp. Cách phục hồi cụ thể phụ thuộc thuật toán TCP của hệ điều hành.

Độ tin cậy ở đây có phạm vi rõ ràng: TCP cố gắng cung cấp luồng byte đầy đủ, đúng thứ tự cho ứng dụng trong suốt thời gian kết nối còn hoạt động. ACK TCP xác nhận dữ liệu đã đến ngăn xếp TCP ở đầu kia; nó không chứng minh ứng dụng đã đọc, xử lý, lưu vào cơ sở dữ liệu hay thực hiện giao dịch. Nếu kết nối đứt sau khi client gửi yêu cầu, client có thể không biết server đã xử lý yêu cầu hay chưa. Với thao tác có tác động như tạo đơn hàng hoặc trừ tiền, ứng dụng vẫn cần cơ chế định danh yêu cầu, kiểm tra trạng thái và xử lý lặp an toàn (idempotency).

### 2.3. TCP là luồng byte, không phải luồng thông điệp

Đây là khác biệt quan trọng khi lập trình socket. TCP chỉ bảo đảm thứ tự byte, không giữ ranh giới giữa các lần `send` của ứng dụng. Một lần gửi có thể được bên nhận đọc thành nhiều lần; nhiều lần gửi cũng có thể được đọc gộp trong một lần.

Giả sử ứng dụng gửi hai thông điệp `HELLO` và `WORLD`. Bên nhận có thể đọc `HELLOWORLD`, hoặc đọc `HE`, rồi `LLOW`, rồi `ORLD`. Các cách đọc này đều hợp lệ vì TCP chỉ cung cấp chuỗi byte liên tục.

Ứng dụng cần tự định nghĩa cách tách thông điệp, thường gọi là framing. Một số cách phổ biến:

- **Độ dài cố định:** mọi bản ghi có cùng số byte; bên nhận đọc đủ đúng số byte đó.
- **Dấu phân cách:** thông điệp kết thúc bằng ký tự hoặc chuỗi đặc biệt, chẳng hạn dòng kết thúc `\n`. Cần quy định cách escape nếu dữ liệu có thể chứa dấu phân cách.
- **Tiền tố độ dài:** phần đầu bản ghi chứa số byte của phần nội dung tiếp theo. Bên nhận đọc đủ trường độ dài, sau đó đọc đủ số byte đã khai báo.

Ví dụ với tiền tố độ dài 4 byte:

```text
+----------------------+-----------------------------+
| Độ dài: 00 00 00 05   | Nội dung: H E L L O         |
+----------------------+-----------------------------+
```

Một lời gọi đọc socket có thể trả về ít byte hơn số byte ứng dụng mong muốn. Vì vậy, mã nhận phải tiếp tục đọc cho đến khi có đủ dữ liệu, gặp lỗi hoặc kết nối đóng. Nếu bỏ qua framing hoặc giả định mỗi lần đọc tương ứng một lần gửi, ứng dụng có thể ghép nhầm thông điệp, xử lý dữ liệu thiếu hoặc chờ vô hạn.

### 2.4. Điều khiển luồng và điều khiển tắc nghẽn

TCP có hai cơ chế điều chỉnh tốc độ gửi với hai mục tiêu khác nhau:

**Điều khiển luồng (flow control)** bảo vệ bên nhận khỏi bị tràn bộ đệm. Bên nhận quảng bá cửa sổ nhận (receive window, thường viết là `rwnd`) để cho biết còn có thể nhận bao nhiêu byte. Nếu ứng dụng nhận đọc chậm, cửa sổ có thể thu nhỏ; khi bộ đệm đầy, bên nhận có thể quảng bá cửa sổ bằng 0. Bên gửi phải giảm hoặc tạm dừng việc gửi dữ liệu mới cho đến khi có thể tiếp tục.

**Điều khiển tắc nghẽn (congestion control)** bảo vệ mạng khỏi bị quá tải. Bên gửi duy trì cửa sổ tắc nghẽn (`cwnd`) và điều chỉnh lượng dữ liệu chưa được xác nhận đang lưu thông trên mạng. Khi đường truyền có dấu hiệu tắc nghẽn, chẳng hạn mất gói hoặc nhận tín hiệu ECN, thuật toán TCP có thể giảm tốc độ gửi; khi mạng hoạt động tốt, nó tăng dần mức gửi theo thuật toán.

Lượng dữ liệu đang truyền mà TCP cho phép thường bị giới hạn bởi giá trị nhỏ hơn giữa cửa sổ nhận và cửa sổ tắc nghẽn. Vì vậy:

- `rwnd` nhỏ thường gợi ý bên nhận hoặc ứng dụng nhận không theo kịp.
- `cwnd` bị thu hẹp thường liên quan đến điều kiện tắc nghẽn trên đường mạng.
- Cả hai đều có thể làm giảm thông lượng, nhưng cần phân biệt nguyên nhân trước khi thay đổi cấu hình.

Truyền lại giúp khôi phục dữ liệu bị mất, nhưng cũng tiêu tốn thời gian và băng thông. Một kết nối TCP có thể vẫn hoạt động và cuối cùng giao đủ dữ liệu, trong khi ứng dụng cảm nhận độ trễ tăng do phải chờ ACK hoặc truyền lại.

### 2.5. Đóng kết nối

TCP đóng kết nối theo cơ chế có trao đổi trạng thái. Một phía gửi `FIN` để báo rằng nó không còn dữ liệu cần gửi theo chiều đó; phía kia xác nhận bằng `ACK`. Khi phía còn lại cũng kết thúc chiều gửi của mình, nó gửi `FIN` và nhận `ACK`. Do TCP là kết nối hai chiều, hai chiều có thể kết thúc ở những thời điểm khác nhau.

`FIN` biểu thị kết thúc có trật tự. `RST` đặt lại kết nối đột ngột, thường xảy ra khi một đầu cuối từ chối hoặc không thể tiếp tục trạng thái kết nối. Sau khi đóng, một phía có thể ở trạng thái `TIME_WAIT` trong một khoảng thời gian để xử lý các đoạn tin cũ còn trên mạng và hỗ trợ việc truyền lại FIN cuối cùng.

## 3. UDP: datagram gọn nhẹ và không thiết lập kết nối

UDP (User Datagram Protocol) gửi dữ liệu dưới dạng các datagram độc lập. Mỗi datagram có phần header UDP và phần dữ liệu; hệ điều hành giao từng datagram cho ứng dụng nhận. Ranh giới datagram được giữ nguyên: một lần nhận lấy một datagram (hoặc một phần nếu bộ đệm nhận quá nhỏ, khiến phần còn lại bị cắt bỏ tùy API).

UDP không thực hiện bắt tay trước khi gửi và không cung cấp sẵn ACK, truyền lại, sắp xếp lại thứ tự hay loại bỏ bản sao ở tầng vận chuyển. Datagram có thể đến, đến trễ, đến sai thứ tự hoặc không đến. Ứng dụng cần tự quyết định có chấp nhận mất dữ liệu hay cần bổ sung cơ chế xác nhận, đánh số, truyền lại hoặc sửa lỗi.

UDP có checksum để phát hiện dữ liệu bị hỏng. Tuy nhiên, checksum không phải cơ chế khôi phục: phát hiện datagram lỗi không đồng nghĩa UDP sẽ yêu cầu gửi lại. UDP cũng không có cơ chế điều khiển luồng và điều khiển tắc nghẽn tích hợp như TCP. Ứng dụng gửi tốc độ cao cần tự thiết kế hành vi phù hợp với khả năng của thiết bị nhận và tình trạng mạng.

### 3.1. UDP có giữ ranh giới thông điệp

Nếu ứng dụng gửi hai datagram riêng, phía nhận xử lý chúng như hai đơn vị riêng khi cả hai đến nơi. Điều này thuận tiện cho dữ liệu vốn đã chia thành thông điệp độc lập, chẳng hạn một truy vấn DNS hoặc một gói trạng thái trò chơi.

Tuy vậy, ranh giới datagram không có nghĩa là datagram chắc chắn đến nơi. Nếu một datagram bị mất, UDP không tự gửi lại. Nếu ứng dụng gửi nhiều datagram liên tiếp, phía nhận có thể thấy datagram sau trước datagram trước. Giao thức ứng dụng phải xác định có cần số thứ tự, thời hạn sử dụng, xác nhận hay cơ chế bỏ dữ liệu cũ hay không.

### 3.2. Kích thước datagram và phân mảnh

Datagram UDP được đóng gói trong gói IP. Nếu datagram quá lớn so với MTU trên đường đi, gói IP có thể cần phân mảnh hoặc bị loại bỏ tùy phiên bản IP, cờ phân mảnh và thiết bị mạng. Mất một mảnh có thể khiến toàn bộ datagram không thể ghép lại. Phân mảnh cũng làm tăng rủi ro mất dữ liệu và chi phí xử lý.

Vì vậy, ứng dụng UDP thường nên giữ datagram ở kích thước vừa phải, tính đến MTU đường đi và giới hạn bộ đệm. Không nên giả định rằng một datagram lớn sẽ luôn đi qua mọi mạng. Với giao thức cần truyền dữ liệu lớn, có thể chia thành các đơn vị nhỏ và định nghĩa cơ chế phát hiện thiếu mảnh, ghép lại và hết hạn dữ liệu.

### 3.3. Lệnh `connect` trên socket UDP có nghĩa gì?

Một số API socket cho phép gọi `connect` trên socket UDP. Thao tác này thường đặt địa chỉ và cổng đích mặc định, đồng thời giới hạn datagram nhận vào peer đã chọn theo hành vi của hệ điều hành. Nó giúp API gửi/nhận thuận tiện hơn, nhưng không thực hiện bắt tay TCP và không tạo ra bảo đảm giao hàng, thứ tự hay độ tin cậy.

## 4. So sánh TCP và UDP

| Tiêu chí | TCP | UDP |
|---|---|---|
| Mô hình | Kết nối logic, hai chiều | Gửi datagram độc lập |
| Thiết lập trước khi trao đổi | Có bắt tay TCP | Không có bắt tay ở tầng UDP |
| Đơn vị dữ liệu với ứng dụng | Luồng byte | Datagram có ranh giới |
| Thứ tự | Giao byte theo thứ tự | Không bảo đảm thứ tự |
| Mất dữ liệu | ACK và truyền lại | Ứng dụng tự xử lý nếu cần |
| Bản sao | TCP loại bỏ dữ liệu trùng trong luồng | Ứng dụng không nên giả định không có bản sao |
| Điều khiển luồng | Có | Không tích hợp |
| Điều khiển tắc nghẽn | Có | Không tích hợp ở UDP |
| Chi phí tầng vận chuyển | Nhiều trạng thái và cơ chế hơn | Header nhỏ, ít trạng thái hơn |
| Phù hợp khi | Cần luồng byte đầy đủ, đúng thứ tự | Cần thông điệp độc lập, độ trễ thấp hoặc ứng dụng tự kiểm soát độ tin cậy |

TCP có header cơ bản lớn hơn UDP (20 byte so với 8 byte, chưa tính tùy chọn TCP), nhưng khác biệt hiệu năng không chỉ nằm ở số byte header. Bắt tay, ACK, truyền lại, điều khiển luồng và điều khiển tắc nghẽn đều ảnh hưởng đến hành vi truyền dữ liệu. Ngược lại, dùng UDP không tự động làm ứng dụng nhanh hơn: nếu ứng dụng phải tự xây dựng xác nhận và truyền lại, tổng độ phức tạp và độ trễ có thể tăng.

## 5. Socket TCP và UDP trong ứng dụng

Socket là giao diện mà ứng dụng dùng để giao tiếp qua mạng. Các bước cụ thể phụ thuộc ngôn ngữ và hệ điều hành, nhưng vòng đời thường có dạng sau.

### 5.1. Máy chủ TCP và máy khách TCP

Máy chủ TCP thường:

1. Tạo socket TCP.
2. Gắn socket với địa chỉ và cổng bằng `bind`.
3. Gọi `listen` để chờ yêu cầu kết nối.
4. Gọi `accept` để nhận một socket đại diện cho kết nối của một client.
5. Đọc và ghi luồng byte; thực hiện framing ở tầng ứng dụng.
6. Đóng socket khi phiên giao tiếp kết thúc.

Máy khách TCP tạo socket rồi gọi `connect` đến địa chỉ và cổng máy chủ. Hệ điều hành thực hiện bắt tay TCP. Khi kết nối được thiết lập, hai phía có thể gửi và nhận dữ liệu đồng thời.

### 5.2. Socket UDP

Máy chủ UDP thường tạo socket, `bind` vào cổng cần nhận rồi lặp lại thao tác nhận datagram. Mỗi datagram nhận được có thể kèm địa chỉ và cổng nguồn để máy chủ biết nơi phản hồi. Máy khách UDP có thể gửi datagram bằng `sendto` đến địa chỉ đích mà không cần thiết lập kết nối TCP.

Vì UDP không thiết lập kết nối, máy chủ thường dùng một socket để nhận datagram từ nhiều client. Ứng dụng cần xác định cách ghép các datagram thành phiên logic nếu giao thức của nó có khái niệm phiên.

### 5.3. Cổng nguồn và cổng đích

Máy chủ thường lắng nghe trên một cổng đã biết, ví dụ HTTPS thường dùng TCP 443. Máy khách thường được hệ điều hành cấp một cổng nguồn tạm thời (ephemeral port). Gói phản hồi dùng thông tin địa chỉ và cổng để quay lại đúng socket của client.

Firewall, NAT và chính sách mạng có thể cho phép hoặc chặn TCP và UDP khác nhau. Vì vậy, một dịch vụ có thể truy cập được qua TCP nhưng không nhận được datagram UDP, hoặc ngược lại. Khi chẩn đoán, cần kiểm tra đúng giao thức và cổng thay vì chỉ kiểm tra tên máy chủ.

## 6. Chọn giao thức theo yêu cầu ứng dụng

Hãy bắt đầu từ hành vi mà ứng dụng cần, thay vì mặc định một giao thức luôn tốt hơn.

**Ưu tiên TCP khi** dữ liệu cần đến đầy đủ và đúng thứ tự, ứng dụng muốn một luồng byte liên tục, và độ trễ do bắt tay hoặc truyền lại có thể chấp nhận được. Các phiên đăng nhập, truyền tệp, kết nối cơ sở dữ liệu và nhiều API web truyền thống thường dùng TCP.

**Cân nhắc UDP khi** dữ liệu được chia thành thông điệp độc lập, thông tin mới có thể thay thế thông tin cũ, hoặc ứng dụng cần tự kiểm soát cách xử lý mất gói và độ trễ. Thoại thời gian thực, video tương tác, trạng thái trò chơi và truy vấn DNS truyền thống là những ví dụ thường gặp. Trong cuộc gọi thoại, một gói âm thanh đến quá muộn có thể ít giá trị hơn việc bỏ qua nó để phát gói mới nhất.

Một số giao thức xây dựng độ tin cậy ở tầng cao hơn UDP. QUIC là ví dụ quan trọng: nó chạy trên UDP nhưng tự triển khai các cơ chế truyền dữ liệu tin cậy, mã hóa và nhiều luồng logic. HTTP/3 sử dụng QUIC; HTTP/1.1 và HTTP/2 thường chạy trên TCP. Do đó, khi thấy UDP trong bản ghi gói tin, không thể kết luận rằng ứng dụng phía trên không có độ tin cậy.

| Tình huống | Lựa chọn thường gặp | Lý do chính |
|---|---|---|
| Truyền tệp hoặc dữ liệu cần đầy đủ | TCP | Cần byte đầy đủ và đúng thứ tự |
| API web dùng HTTP/1.1 hoặc HTTP/2 | TCP | Mô hình truyền thống của các phiên bản này |
| HTTP/3 | QUIC trên UDP | QUIC cung cấp độ tin cậy và bảo mật ở tầng trên UDP |
| Thoại/video tương tác | Thường dùng UDP | Có thể ưu tiên dữ liệu mới và độ trễ thấp |
| DNS truyền thống | Thường dùng UDP; có thể dùng TCP | Truy vấn thường gọn; TCP được dùng trong các trường hợp cần thiết |
| Trò chơi nhiều người | Thường dùng UDP cho cập nhật thời gian thực | Có thể bỏ trạng thái cũ và xử lý thứ tự ở tầng ứng dụng |

Đây là các mẫu phổ biến, không phải quy tắc tuyệt đối. Một ứng dụng có thể dùng cả TCP và UDP cho những loại dữ liệu khác nhau. Cũng cần xét đến firewall, NAT, MTU, khả năng triển khai trên mạng thực tế và chi phí xây dựng giao thức ứng dụng.

## 7. Phân tích và chẩn đoán bằng công cụ

Khi một kết nối gặp vấn đề, hãy xác định trước giao thức, địa chỉ, cổng và thời điểm xảy ra lỗi. Sau đó kiểm tra trạng thái socket, thử khả năng kết nối và xem gói tin trên đường truyền.

### 7.1. Kiểm tra socket đang mở

Trên Linux, `ss` cho biết socket và trạng thái TCP:

```bash
# Liệt kê socket TCP, kèm tiến trình nếu có quyền xem
ss -tanp

# Liệt kê socket UDP
ss -uapn

# Chỉ xem kết nối TCP đang ESTABLISHED
ss -tan state established
```

Trên Windows, có thể dùng:

```powershell
# Liệt kê kết nối TCP và PID của tiến trình sở hữu
netstat -ano

# Xem các kết nối TCP bằng PowerShell
Get-NetTCPConnection
```

Các trạng thái như `LISTEN`, `ESTABLISHED`, `SYN-SENT`, `CLOSE-WAIT` và `TIME-WAIT` cho biết socket đang ở giai đoạn nào. Ví dụ, nhiều kết nối `SYN-SENT` có thể gợi ý client chưa nhận được phản hồi bắt tay; nhiều socket `CLOSE-WAIT` kéo dài có thể cho thấy ứng dụng chưa đóng socket sau khi peer đã đóng chiều gửi. Cần xem thêm log ứng dụng và lưu lượng mạng để xác nhận.

### 7.2. Thử cổng TCP

Trên hệ thống có Netcat:

```bash
nc -vz example.com 443
```

Trên Windows:

```powershell
Test-NetConnection example.com -Port 443
```

Các lệnh này kiểm tra khả năng thiết lập kết nối TCP đến cổng đích. Kết quả thành công chỉ cho biết bắt tay TCP có thể hoàn tất; nó chưa chứng minh dịch vụ ứng dụng trả lời đúng hoặc xác thực thành công.

### 7.3. Bắt gói bằng tcpdump hoặc Wireshark

Trên Linux, có thể bắt lưu lượng TCP hoặc UDP theo cổng:

```bash
# Bắt gói TCP đến hoặc đi qua cổng 443
sudo tcpdump -nn -i any 'tcp port 443'

# Bắt gói DNS truyền thống qua UDP
sudo tcpdump -nn -i any 'udp port 53'

# Lưu gói TCP cổng 443 vào tệp để phân tích sau
sudo tcpdump -nn -i any 'tcp port 443' -w https-trace.pcap
```

Trong Wireshark, một số display filter hữu ích:

```text
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.zero_window
udp.port == 53
```

Các filter này giúp tìm gói SYN, gói reset, dấu hiệu truyền lại, ACK trùng, cửa sổ nhận bằng 0 và lưu lượng UDP DNS. Có thể mở tệp capture bằng Wireshark hoặc dùng `tshark` để lọc từ dòng lệnh. Nếu lưu lượng đã mã hóa bằng TLS, nội dung ứng dụng có thể không đọc được, nhưng thông tin về địa chỉ, cổng, thời điểm, kích thước, bắt tay TCP và truyền lại vẫn hữu ích.

### 7.4. Đọc một số dấu hiệu thường gặp

| Dấu hiệu trong bản ghi | Khả năng cần kiểm tra |
|---|---|
| SYN được gửi lặp lại nhưng không thấy SYN-ACK | Server không phản hồi, firewall lọc, sai địa chỉ/cổng hoặc đường mạng có sự cố |
| Nhận RST ngay khi kết nối | Cổng có thể không có dịch vụ lắng nghe hoặc kết nối bị chủ động từ chối |
| Nhiều lần truyền lại TCP | Mất gói, đường truyền không ổn định, tắc nghẽn hoặc ACK bị mất |
| TCP zero window | Ứng dụng nhận hoặc bộ đệm nhận không theo kịp dữ liệu |
| Bắt tay TCP thành công nhưng ứng dụng chờ mãi | Kiểm tra TLS, giao thức ứng dụng, framing, timeout và log hai phía |
| Client gửi UDP nhưng không thấy phản hồi | Kiểm tra cổng đích, firewall/NAT, server, định dạng datagram và đường phản hồi |

Một bản ghi gói tin chỉ thể hiện những gì đã quan sát tại điểm bắt. Nếu không thấy gói phản hồi, gói đó có thể chưa được gửi, bị chặn trước điểm bắt, hoặc đi qua giao diện khác. So sánh capture ở hai đầu và đối chiếu log ứng dụng sẽ giúp khoanh vùng chính xác hơn.

## 8. Quy trình khoanh vùng sự cố

Khi người dùng báo dịch vụ không kết nối được hoặc phản hồi chậm, có thể tiến hành theo thứ tự:

1. **Xác nhận đích:** kiểm tra hostname phân giải thành IP nào, giao thức nào được dùng và cổng đích có chính xác không.
2. **Kiểm tra máy chủ:** xác nhận tiến trình đang chạy và socket đang `LISTEN` trên đúng địa chỉ/cổng.
3. **Kiểm tra đường TCP hoặc UDP:** với TCP, thử bắt tay đến đúng cổng; với UDP, gửi một datagram hợp lệ và xác minh server có nhận, xử lý và phản hồi hay không. UDP không có bắt tay để kiểm tra bằng một phép thử kết nối đơn giản.
4. **Quan sát gói tin:** tìm SYN/SYN-ACK/ACK, RST, FIN, truyền lại, cửa sổ bằng 0 hoặc datagram bị thiếu.
5. **Đối chiếu ứng dụng:** kiểm tra log, timeout, định dạng thông điệp, framing, tốc độ đọc/ghi và trạng thái xử lý yêu cầu.
6. **Thay đổi từng yếu tố:** chỉ điều chỉnh firewall, MTU, timeout hoặc cấu hình socket sau khi có bằng chứng phù hợp; đo lại để xác nhận tác động.

Ví dụ: client báo “TCP đã kết nối nhưng API không trả lời”. Nếu capture cho thấy bắt tay hoàn tất và dữ liệu được ACK, đường TCP cơ bản đã hoạt động. Bước tiếp theo là kiểm tra client có gửi đúng framing hay không, server có đọc đủ thông điệp không, TLS đã hoàn tất chưa và ứng dụng có bị kẹt khi xử lý yêu cầu không. Việc tăng timeout có thể che triệu chứng nhưng không giải quyết lỗi định dạng hoặc xử lý.

## 9. Những nhầm lẫn thường gặp

- **“TCP gửi mỗi lần một thông điệp.”** TCP gửi luồng byte; ứng dụng phải tự đóng khung thông điệp.
- **“Có ACK nghĩa là ứng dụng đã xử lý xong.”** ACK TCP chỉ xác nhận dữ liệu ở tầng TCP của đầu nhận.
- **“UDP luôn nhanh hơn TCP.”** UDP giảm cơ chế ở tầng vận chuyển, nhưng mất gói, xử lý bù ở ứng dụng và điều kiện mạng vẫn quyết định độ trễ thực tế.
- **“UDP không thể tin cậy.”** UDP không cung cấp độ tin cậy sẵn có; ứng dụng hoặc giao thức phía trên có thể bổ sung xác nhận, truyền lại và sắp xếp dữ liệu.
- **“Gọi `connect` trên UDP tạo kết nối như TCP.”** Với UDP, thao tác này chủ yếu cấu hình peer mặc định cho socket; không có bắt tay TCP.
- **“Bắt tay TCP thành công nghĩa là dịch vụ hoạt động.”** Nó chỉ xác nhận kết nối tầng vận chuyển được thiết lập. Dịch vụ vẫn có thể lỗi ở TLS hoặc tầng ứng dụng.

## 10. Ghi nhớ

TCP phù hợp với luồng byte cần đầy đủ và đúng thứ tự. Nó dùng bắt tay, số thứ tự, ACK, truyền lại, điều khiển luồng và điều khiển tắc nghẽn để quản lý kết nối. Vì TCP không giữ ranh giới thông điệp, ứng dụng phải có framing rõ ràng và vẫn cần xử lý trường hợp kết nối đứt khi kết quả nghiệp vụ chưa rõ.

UDP phù hợp với các datagram độc lập khi ứng dụng cần tự quyết định cách xử lý mất gói, thứ tự và thời hạn dữ liệu. UDP giữ ranh giới datagram và có ít cơ chế vận chuyển hơn, nhưng ứng dụng phải cân nhắc kích thước datagram, khả năng mất gói và hành vi khi mạng tắc nghẽn.

Khi chẩn đoán, hãy phân biệt ba lớp câu hỏi: socket có mở đúng không, giao thức vận chuyển có trao đổi dữ liệu đúng không, và ứng dụng có hiểu cũng như xử lý dữ liệu đó không. Công cụ trạng thái socket và bắt gói giúp xác định gói tin đi đến đâu; log ứng dụng giúp giải thích điều gì xảy ra sau khi dữ liệu được nhận.
