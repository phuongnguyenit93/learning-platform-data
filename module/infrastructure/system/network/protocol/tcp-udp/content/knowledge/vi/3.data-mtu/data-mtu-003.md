# UDP giữ ranh giới thông điệp như thế nào

UDP (User Datagram Protocol) là giao thức giao vận hướng thông điệp. Mỗi lần ứng dụng gửi một datagram qua socket UDP, hệ điều hành xử lý nó như một đơn vị dữ liệu riêng. Ở phía nhận, một lần nhận lấy tối đa một datagram; dữ liệu của datagram này không bị ghép nối thành luồng byte với datagram kế tiếp.

Đặc tính đó giúp UDP phù hợp với các ứng dụng trao đổi những thông điệp độc lập, chẳng hạn truy vấn DNS, dữ liệu trạng thái trong trò chơi hoặc một số luồng âm thanh và video thời gian thực. Tuy nhiên, ranh giới thông điệp được giữ nguyên không có nghĩa là datagram chắc chắn đến nơi, đến đúng thứ tự hoặc được xử lý đúng một lần. UDP không tự cung cấp xác nhận, truyền lại hay sắp xếp lại dữ liệu.

Sau bài học, bạn có thể:

- Giải thích datagram là đơn vị dữ liệu độc lập của UDP và phân biệt nó với luồng byte của TCP.
- Mô tả mối quan hệ giữa một thao tác gửi, một UDP datagram và một thao tác nhận.
- Nhận biết các trường hợp mất datagram, sai thứ tự, trùng lặp, datagram rỗng và dữ liệu bị cắt cụt.
- Giải thích vì sao kích thước datagram cần tính đến MTU và Path MTU.
- Thiết kế cách đóng gói thông điệp ở tầng ứng dụng và chẩn đoán vấn đề bằng socket API cùng Wireshark.

## 1. Datagram là một đơn vị dữ liệu riêng

UDP không thiết lập một luồng kết nối trước khi gửi dữ liệu. Ứng dụng tạo một datagram và gửi nó đến địa chỉ IP cùng cổng đích. Header UDP có độ dài 8 byte, gồm bốn trường:

| Trường | Kích thước | Vai trò |
|---|---:|---|
| Source Port | 16 bit | Cổng nguồn; có thể bằng 0 nếu ứng dụng không cần chỉ định cổng trả lời |
| Destination Port | 16 bit | Cổng đích để hệ điều hành phân phối datagram đến socket phù hợp |
| Length | 16 bit | Độ dài toàn bộ UDP datagram, bao gồm header UDP và dữ liệu |
| Checksum | 16 bit | Phát hiện lỗi trên header và dữ liệu UDP cùng thông tin pseudo-header IP |

Phần sau header là payload do ứng dụng định nghĩa. UDP không hiểu payload đó là một câu lệnh, bản ghi, ảnh hay mẫu âm thanh; nó chỉ vận chuyển một dãy byte trong datagram.

```text
Một lần gửi của ứng dụng
        │
        ▼
+----------------------+----------------------------+
| UDP header (8 byte)  | Payload của ứng dụng        |
+----------------------+----------------------------+
              Một UDP datagram
```

Nếu ứng dụng gửi ba datagram, chúng là ba đơn vị riêng biệt:

```text
sendto("A")  ──►  [Datagram A]  ──►
sendto("B")  ──►  [Datagram B]  ──►  Mạng IP
sendto("C")  ──►  [Datagram C]  ──►
```

Mỗi datagram mang thông tin độ dài riêng. Bên nhận biết điểm kết thúc của datagram hiện tại mà không cần ký tự phân cách, ký hiệu xuống dòng hay một lệnh đóng luồng. Đây là ý nghĩa cốt lõi của việc UDP giữ ranh giới thông điệp.

Một datagram không nhất thiết tương ứng với một thông điệp nghiệp vụ hoàn chỉnh. Ứng dụng có thể định nghĩa payload chứa nhiều trường, nhiều bản ghi hoặc một phần dữ liệu lớn. Nhưng ở tầng UDP, toàn bộ payload đó vẫn thuộc cùng một datagram.

## 2. Một lần gửi và một lần nhận hoạt động ra sao?

Với socket kiểu datagram, chẳng hạn `SOCK_DGRAM`, một thao tác gửi thành công tạo một datagram. Ứng dụng có thể dùng `sendto()` để chỉ rõ địa chỉ đích trong mỗi lần gửi. Nếu socket UDP đã gọi `connect()`, ứng dụng thường dùng `send()` và hệ điều hành dùng peer đã chọn làm đích mặc định. `connect()` trên UDP không thực hiện TCP three-way handshake; nó chỉ cấu hình peer cho socket và thường giới hạn các datagram nhận vào peer đó.

Ở phía nhận, mỗi lần `recvfrom()` hoặc thao tác nhận tương đương lấy tối đa một datagram từ hàng đợi của socket. Nếu datagram có 100 byte và bộ đệm nhận có sức chứa 1.000 byte, ứng dụng nhận 100 byte. Datagram tiếp theo vẫn nằm riêng trong hàng đợi để lần nhận sau xử lý.

Ví dụ, giả sử bên gửi thực hiện:

```text
sendto("Xin ")
sendto("chào")
sendto("bạn")
```

Nếu cả ba datagram đến và ứng dụng nhận từng datagram, bên nhận thu được ba payload độc lập: `Xin `, `chào` và `bạn`. Nó không tự động nhận một luồng byte `Xin chàobạn` như cách đọc TCP có thể quan sát khi nhiều lần ghi được ghép thành một luồng.

### Ví dụ socket UDP bằng Python

Máy nhận có thể bind một socket vào cổng 9999 và xử lý từng datagram:

```python
import socket

server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
server.bind(("0.0.0.0", 9999))

while True:
    payload, peer = server.recvfrom(2048)
    print(f"Nhận {len(payload)} byte từ {peer}: {payload!r}")
```

Máy gửi:

```python
import socket

client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
destination = ("127.0.0.1", 9999)

client.sendto(b"Xin ", destination)
client.sendto(b"chao", destination)
client.sendto(b"ban", destination)
```

Ba lệnh `sendto()` tạo ba datagram. Nếu tất cả đến nơi và được đọc, vòng lặp nhận xử lý từng datagram riêng. Ví dụ dùng loopback để dễ thử nghiệm trên một máy; khi chạy giữa hai máy, thay địa chỉ đích bằng địa chỉ IP có thể truy cập của máy nhận và bảo đảm chính sách firewall cho phép UDP đến cổng đó.

Thao tác gửi thành công chỉ cho biết hệ điều hành cục bộ đã chấp nhận dữ liệu để gửi. Nó không phải ACK từ máy đích và không chứng minh ứng dụng đích đã nhận hoặc xử lý datagram.

## 3. So sánh ranh giới dữ liệu của UDP và TCP

Khác biệt quan trọng nhất giữa hai giao thức là cách chúng biểu diễn dữ liệu cho ứng dụng:

| Đặc tính | UDP | TCP |
|---|---|---|
| Mô hình dữ liệu | Datagram độc lập | Luồng byte liên tục |
| Ranh giới mỗi lần gửi | Được giữ thành ranh giới datagram | Không được giữ cho ứng dụng nhận |
| Một lần nhận | Nhận tối đa một datagram | Nhận số byte hiện có, có thể ít hơn hoặc nhiều hơn một lần ghi của bên gửi |
| Thứ tự | Không bảo đảm | Cung cấp byte theo thứ tự |
| Truyền lại | Ứng dụng tự quyết định nếu cần | TCP tự truyền lại dữ liệu chưa được xác nhận theo cơ chế của nó |
| Thiết lập kết nối ở tầng giao vận | Không có handshake UDP | Có handshake TCP trước khi truyền dữ liệu thông thường |

Với TCP, nếu ứng dụng gửi `Xin ` rồi gửi `chào`, phía nhận có thể đọc `X`, sau đó `in chào`, hoặc nhận toàn bộ `Xin chào` trong một lần `recv()`. TCP chỉ bảo đảm thứ tự byte trong luồng; nó không lưu ranh giới giữa các lần `send()`.

Với UDP, hai lần gửi đó tạo hai datagram riêng. Nếu datagram thứ hai đến trước datagram thứ nhất, ứng dụng có thể nhận `chào` trước `Xin `. UDP giữ ranh giới nhưng không bảo đảm thứ tự giao hàng. Ứng dụng cần số thứ tự hoặc mã thông điệp riêng nếu thứ tự là quan trọng.

Vì vậy, hãy phân biệt hai khái niệm:

- **Ranh giới dữ liệu:** nơi một đơn vị dữ liệu kết thúc và đơn vị kế tiếp bắt đầu. UDP giữ ranh giới datagram.
- **Độ tin cậy giao hàng:** dữ liệu có đến nơi, đúng thứ tự và không bị thiếu hay không. UDP không tự bảo đảm các thuộc tính này.

Giữ ranh giới không đồng nghĩa với bảo đảm giao hàng. Một datagram bị mất vẫn là một datagram hoàn chỉnh ở phía gửi, nhưng ứng dụng nhận sẽ không thấy nó.

## 4. Các tình huống ứng dụng cần xử lý

### 4.1. Mất datagram

Packet IP mang datagram UDP có thể bị loại bỏ bởi mạng, router, firewall hoặc do hàng đợi nhận trên máy đích đầy. UDP không gửi ACK và không tự truyền lại. Ứng dụng không thể chỉ dựa vào việc `sendto()` trả về thành công để kết luận dữ liệu đã đến nơi.

Nếu việc mất dữ liệu có thể chấp nhận được, ứng dụng có thể tiếp tục với thông tin mới nhất. Ví dụ, một gói cập nhật vị trí mới có thể làm cho gói vị trí cũ trở nên không cần thiết. Nếu mọi thông điệp đều quan trọng, ứng dụng cần thiết kế xác nhận, timeout và gửi lại, hoặc chọn một giao thức cung cấp độ tin cậy phù hợp.

### 4.2. Datagram đến sai thứ tự hoặc bị lặp

UDP không cam kết thứ tự. Các datagram có thể đi qua đường khác nhau hoặc chịu độ trễ khác nhau; ứng dụng có thể nhận datagram mới trước datagram cũ. Mạng hoặc logic gửi lại ở tầng ứng dụng cũng có thể khiến cùng một thông điệp xuất hiện nhiều lần.

Nếu thứ tự quan trọng, payload có thể chứa số thứ tự hoặc timestamp. Nếu ứng dụng phải loại bỏ bản sao, nó cần mã định danh thông điệp và khoảng thời gian lưu các mã đã xử lý. Timestamp đơn thuần không phải lúc nào cũng đủ để nhận diện trùng lặp, nhất là khi đồng hồ hai máy không đồng bộ.

### 4.3. Datagram bị cắt cụt do bộ đệm nhận quá nhỏ

Một lần nhận UDP chỉ có một vùng đệm. Nếu datagram lớn hơn vùng đệm, phần dữ liệu vượt quá có thể bị loại bỏ; lần `recvfrom()` tiếp theo nhận datagram kế tiếp, không đọc tiếp phần còn thiếu của datagram trước.

Ví dụ, máy gửi một datagram 1.400 byte nhưng ứng dụng nhận chỉ cấp bộ đệm 512 byte. Ứng dụng có thể chỉ thấy 512 byte và mất phần còn lại. Cách API báo hiệu việc cắt cụt phụ thuộc hệ điều hành và hàm nhận: một số API cung cấp cờ hoặc mã lỗi riêng, một số trả về độ dài phần đã sao chép. Hãy đọc tài liệu của API đang dùng và đặt kích thước bộ đệm phù hợp với kích thước datagram tối đa mà ứng dụng chấp nhận.

Không nên xử lý phần dữ liệu nhận được như một thông điệp hoàn chỉnh nếu API báo datagram đã bị cắt cụt. Hãy bỏ datagram đó hoặc xử lý theo định dạng cho phép phát hiện thiếu dữ liệu.

### 4.4. Datagram rỗng

UDP cho phép payload có độ dài bằng 0. Một datagram rỗng vẫn có header UDP và là một thông điệp hợp lệ ở tầng giao vận. Nếu API nhận trả về độ dài 0 cho socket UDP, điều đó có thể biểu thị một datagram rỗng.

Điểm này khác TCP: với socket TCP, `recv()` trả về 0 thường biểu thị peer đã đóng luồng một cách có trật tự và không còn byte nào để đọc. Không được dùng cùng một cách diễn giải cho UDP. Ứng dụng UDP cần quyết định datagram rỗng có ý nghĩa gì trong giao thức của mình.

### 4.5. Hàng đợi nhận bị đầy

Nếu datagram đến nhanh hơn tốc độ ứng dụng đọc, hàng đợi socket có thể đầy. Khi đó kernel có thể loại bỏ các datagram mới đến. Tăng kích thước receive buffer có thể giúp hấp thụ các đợt dữ liệu ngắn, nhưng không giải quyết được tình trạng ứng dụng xử lý chậm kéo dài.

Khi cần, ứng dụng nên đọc dữ liệu kịp thời, tránh xử lý nặng ngay trên luồng nhận, đo số datagram bị mất và điều chỉnh tốc độ gửi. Cần phân biệt mất datagram trên đường truyền với mất do hàng đợi ở máy nhận.

## 5. Kích thước datagram, MTU và phân mảnh IP

Ranh giới UDP được giữ qua tầng IP, nhưng datagram vẫn phải được truyền qua các liên kết có giới hạn kích thước. **MTU** là kích thước packet IP tối đa có thể đi qua một liên kết theo cấu hình của liên kết đó. Nếu UDP datagram quá lớn so với MTU của đường đi, packet IP có thể phải phân mảnh hoặc bị loại bỏ.

UDP không tự chia payload thành các phần nhỏ có số thứ tự rồi ghép lại ở tầng UDP. Nếu IP phân mảnh một packet chứa UDP datagram, việc chia và ghép là trách nhiệm của IP. Máy nhận chỉ chuyển datagram lên UDP sau khi đã nhận và lắp ráp đầy đủ packet IP. Nếu thiếu một fragment, toàn bộ packet IP không thể lắp ráp hoàn chỉnh và datagram UDP đó không được giao cho ứng dụng.

### Ví dụ với MTU Ethernet 1500 byte

Giả sử đường truyền có MTU 1500 byte, không có header mở rộng IPv6 hay tùy chọn IPv4, và ta muốn packet IP không bị phân mảnh:

| Thành phần | IPv4 | IPv6 |
|---|---:|---:|
| MTU liên kết | 1500 byte | 1500 byte |
| Header IP cơ bản | 20 byte | 40 byte |
| Header UDP | 8 byte | 8 byte |
| Payload UDP tối đa theo ví dụ | 1472 byte | 1452 byte |

Đây là phép tính minh họa cho một đường truyền đơn giản. VPN, tunnel, header mở rộng, tùy chọn IP hoặc liên kết có MTU thấp hơn có thể làm kích thước payload an toàn nhỏ đi. Kích thước tối đa mà một hệ điều hành chấp nhận cho một datagram cũng không có nghĩa datagram đó phù hợp với mọi đường truyền.

### Path MTU Discovery

MTU của từng liên kết trên đường đi có thể khác nhau. **Path MTU** là MTU nhỏ nhất trên đường từ nguồn đến đích. Path MTU Discovery giúp bên gửi tìm kích thước packet phù hợp. Với IPv4, packet có cờ DF (Don't Fragment) có thể bị router loại bỏ nếu vượt MTU và nguồn có thể nhận ICMP báo cần giảm kích thước. Với IPv6, router không phân mảnh packet; nút nguồn cần điều chỉnh kích thước hoặc thực hiện phân mảnh theo quy tắc IPv6.

Trong thực tế, một ứng dụng UDP nên ưu tiên gửi datagram đủ nhỏ để tránh phân mảnh IP trên đường đi. Nếu ứng dụng phải chuyển một khối dữ liệu lớn, nó có thể chia dữ liệu thành các datagram ứng dụng nhỏ, mỗi phần mang mã thông điệp, số thứ tự phần, tổng số phần và thông tin kiểm tra. Máy nhận ghép lại sau khi xác minh đủ các phần. Cách này vẫn cần timeout, giới hạn bộ nhớ và chính sách loại bỏ thông điệp chưa hoàn chỉnh.

Không nên mặc định chia một payload lớn thành nhiều datagram là đủ để tạo độ tin cậy. Các phần vẫn có thể mất, đến sai thứ tự hoặc trùng lặp. Nếu bài toán cần truyền dữ liệu tin cậy và có kiểm soát tắc nghẽn, hãy cân nhắc TCP hoặc một giao thức phù hợp như QUIC thay vì tự xây dựng toàn bộ cơ chế giao vận.

## 6. Thiết kế định dạng thông điệp ở tầng ứng dụng

UDP cung cấp ranh giới datagram; ứng dụng quyết định ý nghĩa của payload. Một định dạng thông điệp có thể bắt đầu bằng header ứng dụng nhỏ, ví dụ:

```text
+----------------+----------------+----------------+------------------+
| Message ID     | Sequence       | Payload length | Payload          |
| 32 bit         | 32 bit         | 16 bit         | N byte           |
+----------------+----------------+----------------+------------------+
```

Đây chỉ là ví dụ minh họa. Một giao thức thực tế cần xác định byte order, phiên bản định dạng, giới hạn kích thước, cách xử lý trường không hợp lệ và cơ chế xác thực nếu cần.

Một số quyết định thiết kế thường gặp:

- **Định danh:** dùng message ID để nhận diện thông điệp và phát hiện bản sao khi cần.
- **Thứ tự:** dùng sequence number nếu cần sắp xếp datagram; quy định cách xử lý khi thiếu số thứ tự.
- **Thời hạn:** đặt timeout để loại bỏ dữ liệu cũ hoặc thông điệp ghép chưa hoàn chỉnh.
- **Kích thước:** đặt giới hạn payload nhỏ hơn mức có thể gây phân mảnh trên môi trường mục tiêu.
- **Xác nhận:** chỉ bổ sung ACK và gửi lại khi yêu cầu nghiệp vụ cần; định nghĩa số lần thử, khoảng chờ và điều kiện dừng.
- **Điều khiển tốc độ:** tránh gửi nhanh hơn khả năng của mạng hoặc máy nhận; UDP không tự cung cấp congestion control.
- **Bảo mật:** checksum UDP không thay thế xác thực mật mã hay mã hóa. Dùng cơ chế bảo mật đã được thiết kế và kiểm chứng khi dữ liệu cần tính toàn vẹn trước hành vi chủ ý hoặc tính bí mật.

Nếu ứng dụng bổ sung ACK, retransmission, sequence number, flow control và congestion control, nó đang xây dựng nhiều chức năng thường có ở một giao thức giao vận. Việc này cần được cân nhắc kỹ vì xử lý timeout, bản sao, tắc nghẽn và bảo mật rất dễ sai. Ưu tiên giao thức chuẩn đã phù hợp với bài toán khi có thể.

## 7. Quan sát datagram bằng Wireshark

Wireshark giúp xác nhận ứng dụng đang gửi loại packet nào, kích thước ra sao và có dấu hiệu phân mảnh hay không. Bắt gói trên đúng giao diện, sau đó dùng các display filter sau:

| Display filter | Mục đích |
|---|---|
| `udp` | Hiển thị packet có UDP |
| `udp.port == 9999` | Lọc datagram có cổng nguồn hoặc đích là 9999 |
| `udp.srcport == 9999` | Lọc theo cổng nguồn UDP |
| `udp.dstport == 9999` | Lọc theo cổng đích UDP |
| `udp.length > 1200` | Tìm UDP datagram có trường Length lớn hơn 1200 byte |
| `ip.flags.mf == 1` | Tìm fragment IPv4 có cờ More Fragments |
| `ip.frag_offset > 0` | Tìm fragment IPv4 có offset lớn hơn 0 |

Khi mở chi tiết một packet UDP, hãy kiểm tra:

1. Địa chỉ IP nguồn và đích có đúng máy đang thử nghiệm không.
2. Cổng nguồn và cổng đích có đúng socket dự kiến không.
3. Trường UDP Length có phù hợp với header 8 byte cộng payload không.
4. Payload có đúng định dạng ứng dụng và kích thước dự kiến không.
5. Có dấu hiệu fragment IPv4 hoặc thông báo ICMP liên quan đến MTU hay không.

Một capture tại máy gửi chỉ chứng minh packet xuất hiện ở điểm bắt gói đó. Để xác định datagram có đến máy nhận hay không, hãy capture ở cả hai đầu nếu có thể. Nếu thấy datagram ở máy gửi nhưng không thấy ở máy nhận, hãy kiểm tra đường truyền, ACL/firewall, NAT, route và điểm bắt gói. Nếu thấy datagram tại máy nhận nhưng ứng dụng không xử lý, hãy kiểm tra bind address, cổng, kích thước bộ đệm, hàng đợi socket và logic ứng dụng.

## 8. Bài thực hành

### Bài 1: xác nhận ranh giới datagram

Chạy ví dụ Python ở phần 2 trên máy cục bộ. Gửi ba payload riêng biệt và quan sát ba lần nhận. Sau đó gửi một payload duy nhất chứa chuỗi `Xin chào bạn`; so sánh số lần nhận và nội dung payload. Giải thích vì sao số lần gọi gửi quyết định số datagram được tạo trong ví dụ.

### Bài 2: quan sát datagram rỗng

Thử gửi `b""` bằng `sendto()` và xem phía nhận trả về gì. Xác nhận ứng dụng vẫn nhận được một datagram dù payload có độ dài bằng 0. Ghi lại cách chương trình của bạn phân biệt datagram rỗng với trường hợp không có dữ liệu đến.

### Bài 3: kiểm tra bộ đệm nhỏ

Sửa máy nhận để dùng bộ đệm nhỏ hơn payload gửi, ví dụ nhận 64 byte trong khi bên gửi phát datagram 200 byte. Quan sát hành vi của API trên hệ điều hành đang dùng và tìm cách nhận biết datagram bị cắt cụt. Không ghép phần còn thiếu từ lần nhận tiếp theo vì phần đó không tồn tại như một phần tiếp nối của datagram cũ.

### Bài 4: xem kích thước và phân mảnh

Gửi các datagram có kích thước tăng dần trong một môi trường lab do bạn kiểm soát. Dùng Wireshark để quan sát UDP Length, kích thước IP packet và dấu hiệu fragment. Nếu có VPN hoặc tunnel, so sánh kết quả khi bật và tắt đường hầm trong môi trường được phép. Không gửi lưu lượng lớn đến máy chủ hoặc mạng mà bạn không quản lý.

### Bài 5: phân biệt mất gói với lỗi ứng dụng

Capture cùng một luồng UDP ở cả hai máy. Nếu datagram có ở máy gửi nhưng không có ở máy nhận, kiểm tra mạng và firewall. Nếu datagram có ở máy nhận nhưng ứng dụng không đọc được, kiểm tra socket đã bind đúng IP/cổng chưa, bộ đệm có đủ lớn không và ứng dụng có đọc hàng đợi kịp thời không.

## 9. Những nhầm lẫn thường gặp

- **“UDP giữ ranh giới nên không mất dữ liệu.”** Ranh giới datagram được giữ khi datagram được giao, nhưng UDP không bảo đảm giao hàng.
- **“Một lần `recvfrom()` có thể lấy phần còn lại của datagram ở lần sau.”** Với socket datagram thông thường, lần nhận lấy tối đa một datagram; phần bị cắt cụt không trở thành phần tiếp nối ở lần nhận kế tiếp.
- **“UDP luôn nhận theo đúng thứ tự gửi.”** UDP không bảo đảm thứ tự. Ứng dụng phải tự sắp xếp nếu cần.
- **“`sendto()` thành công nghĩa là máy đích đã nhận.”** Nó chỉ cho biết thao tác gửi được hệ điều hành cục bộ chấp nhận; UDP không có ACK tích hợp.
- **“Datagram rỗng là kết nối đã đóng.”** Datagram UDP rỗng là một thông điệp hợp lệ. Giá trị trả về 0 trên socket TCP thường mang ý nghĩa EOF, nhưng không nên áp dụng cách hiểu đó cho UDP.
- **“UDP tự chia thông điệp lớn thành nhiều phần để ứng dụng ghép lại.”** UDP không có cơ chế phân mảnh thông điệp ở tầng ứng dụng. IP có thể phân mảnh packet, còn muốn chia/ghép thông điệp lớn thì ứng dụng phải thiết kế giao thức riêng hoặc dùng giao thức phù hợp.
- **“Checksum UDP bảo vệ dữ liệu khỏi mọi thay đổi.”** Checksum chủ yếu phát hiện lỗi truyền dẫn; nó không cung cấp xác thực mật mã hay chống sửa đổi có chủ ý.

## 10. Kiểm tra mức độ nắm vững

Trước khi chuyển sang nội dung chuyên sâu hơn, hãy tự trả lời:

- [ ] Vì sao UDP được gọi là giao thức hướng datagram?
- [ ] Một lần `sendto()` thành công thường tạo ra đơn vị dữ liệu nào?
- [ ] Vì sao ba lần gửi UDP không tự động trở thành một luồng byte ở bên nhận?
- [ ] Điều gì xảy ra nếu datagram lớn hơn bộ đệm nhận?
- [ ] Vì sao một datagram UDP có payload rỗng vẫn hợp lệ?
- [ ] UDP có bảo đảm thứ tự, giao hàng hoặc loại bỏ bản sao không?
- [ ] Vì sao phân mảnh IP có thể làm mất toàn bộ datagram UDP?
- [ ] Những trường nào trong payload ứng dụng có thể giúp sắp xếp, phát hiện bản sao và ghép các phần dữ liệu?
- [ ] Làm thế nào phân biệt packet không đến máy nhận với ứng dụng không đọc được socket?

Bạn đã nắm được chủ đề khi có thể giải thích rõ hai điều: UDP giữ ranh giới của từng datagram cho ứng dụng, còn việc datagram có đến nơi, đúng thứ tự và được xử lý thành công hay không phụ thuộc vào mạng cùng logic của ứng dụng.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Datagram | Đơn vị dữ liệu độc lập mà UDP vận chuyển |
| Payload | Phần dữ liệu ứng dụng nằm sau header UDP |
| Message boundary | Ranh giới phân tách một thông điệp khỏi thông điệp kế tiếp |
| Datagram truncation | Tình trạng payload bị cắt do vùng đệm nhận quá nhỏ |
| Receive buffer | Bộ đệm mà ứng dụng cung cấp để nhận dữ liệu |
| Path MTU | MTU nhỏ nhất trên đường đi từ nguồn đến đích |
| IP fragmentation | Việc chia một IP packet thành các fragment để truyền qua liên kết có giới hạn kích thước |
| Sequence number | Số thứ tự ứng dụng có thể dùng để sắp xếp hoặc phát hiện thiếu datagram |
| Message ID | Mã nhận diện một thông điệp để phát hiện bản sao hoặc ghép các phần |
