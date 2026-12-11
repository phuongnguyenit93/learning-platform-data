# Nagle và TCP_NODELAY

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích vì sao TCP gom các lần ghi nhỏ thành segment lớn hơn.
- Mô tả quy tắc hoạt động của thuật toán Nagle và điều kiện dữ liệu nhỏ được gửi đi.
- Phân biệt Nagle với delayed ACK và hiểu vì sao hai cơ chế có thể làm tăng độ trễ khi kết hợp.
- Giải thích `TCP_NODELAY` tắt Nagle trên một socket như thế nào.
- Chọn giữa batching ở ứng dụng, Nagle và `TCP_NODELAY` theo yêu cầu độ trễ và hiệu suất.
- Đọc packet capture để nhận biết dữ liệu bị giữ lại, được gom hoặc được gửi thành nhiều segment nhỏ.

## 1. Vấn đề của các lần ghi TCP nhỏ

TCP cung cấp một luồng byte. Ứng dụng có thể gọi `send()` hoặc `write()` nhiều lần với các mẩu dữ liệu nhỏ, nhưng mỗi lần gọi không nhất thiết tạo ra một TCP segment riêng. TCP và hệ điều hành có thể gom dữ liệu, chia dữ liệu hoặc trì hoãn việc phát segment tùy trạng thái kết nối, kích thước dữ liệu và chính sách gửi.

Nếu mỗi lần ghi vài byte đều được phát thành một segment riêng, lượng header TCP/IP và overhead tầng liên kết có thể lớn so với dữ liệu hữu ích. Ví dụ, gửi liên tục nhiều mẩu 1–5 byte sẽ tạo nhiều packet nhỏ, làm tăng số packet phải xử lý ở hai đầu và trên thiết bị mạng.

Thuật toán **Nagle** được thiết kế để giảm số lượng segment nhỏ. Ý tưởng là gửi dữ liệu nhỏ đầu tiên khi có thể, nhưng nếu vẫn còn dữ liệu đã gửi mà chưa được ACK, hãy gom thêm các lần ghi nhỏ vào buffer. Khi ACK đến hoặc đã có đủ dữ liệu để tạo segment lớn (thường là một MSS), TCP có thể gửi phần dữ liệu đang chờ.

Nagle là cơ chế ở phía gửi TCP. Nó không thay đổi ranh giới thông điệp của ứng dụng và không làm TCP trở thành giao thức message-oriented.

## 2. Thuật toán Nagle hoạt động như thế nào?

Ở mức khái niệm, quy tắc Nagle có thể diễn giải như sau:

1. Nếu không có dữ liệu đã gửi đang chờ ACK, TCP có thể gửi ngay một mẩu dữ liệu nhỏ.
2. Nếu vẫn còn dữ liệu chưa được ACK, các mẩu dữ liệu mới nhỏ hơn MSS có thể được giữ lại và gom trong buffer gửi.
3. Khi ACK xác nhận dữ liệu đang bay đến, TCP có thể phát phần dữ liệu nhỏ đang chờ.
4. Nếu lượng dữ liệu đang chờ đủ để tạo một segment cỡ MSS, TCP có thể gửi segment đầy đủ mà không cần chờ ACK cho từng mẩu nhỏ trước đó, miễn các giới hạn cửa sổ và congestion control cho phép.

~~~mermaid
flowchart TD
    A[Ứng dụng ghi dữ liệu] --> B{Có dữ liệu chưa được ACK?}
    B -->|Không| C[Gửi mẩu dữ liệu nhỏ]
    B -->|Có| D{Dữ liệu chờ đã đủ MSS?}
    D -->|Có| E[Gửi segment đầy đủ nếu cửa sổ cho phép]
    D -->|Chưa| F[Giữ và gom dữ liệu trong send buffer]
    F --> G[ACK đến hoặc có thêm dữ liệu]
    G --> D
    C --> H[Tiếp tục theo dõi ACK]
    E --> H
~~~

MSS (Maximum Segment Size) là lượng payload TCP tối đa mà một endpoint sẵn sàng nhận trong một segment; nó không bao gồm header TCP và IP. Kích thước segment thực tế còn phụ thuộc PMTU, TCP options, congestion window, receive window và dữ liệu đang chờ.

Nagle không bắt buộc mọi lần ghi nhỏ đều phải chờ. Nếu không có dữ liệu chưa được ACK, mẩu đầu tiên thường có thể được gửi ngay. Nếu ứng dụng tạo đủ dữ liệu để lấp một segment, TCP cũng có thể phát segment đó dù dữ liệu trước còn đang bay. Cơ chế tập trung hạn chế việc phát liên tiếp nhiều segment nhỏ khi dữ liệu nhỏ trước đó chưa được xác nhận.

## 3. Ví dụ: nhiều lần ghi nhỏ

Giả sử ứng dụng ghi ba mẩu dữ liệu, mỗi mẩu 20 byte, trong khi MSS là 1460 byte:

| Lần ghi | Dữ liệu | Trạng thái giả định |
|---:|---:|---|
| 1 | 20 byte | Chưa có dữ liệu đang bay; TCP gửi mẩu đầu tiên. |
| 2 | 20 byte | Mẩu đầu tiên chưa được ACK; Nagle có thể giữ mẩu thứ hai trong buffer. |
| 3 | 20 byte | ACK vẫn chưa đến; mẩu thứ ba có thể được gom cùng mẩu thứ hai. |
| ACK đến | — | TCP có thể gửi 40 byte đang chờ trong một segment. |

Nếu ứng dụng tiếp tục ghi đủ dữ liệu để tạo một segment cỡ MSS, TCP có thể gửi phần đầy đủ đó theo các giới hạn truyền hiện tại. Điều này giảm số segment nhỏ so với việc phát từng mẩu 20 byte.

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng / TCP sender
    participant B as TCP receiver
    A->>B: Segment nhỏ #1 (20 byte)
    Note over A: Segment #1 chưa được ACK
    A->>A: write #2 (20 byte), giữ trong buffer
    A->>A: write #3 (20 byte), gom thêm
    B-->>A: ACK cho segment #1
    A->>B: Segment nhỏ đã gom (40 byte)
~~~

Đây là mô hình minh họa. Thời điểm gửi thực tế còn phụ thuộc lịch chạy của kernel, buffer, ACK, MSS, cửa sổ nhận và congestion control. Một lần `write()` không tương ứng cố định với một packet; packet capture mới cho biết segment nào thực sự xuất hiện trên đường truyền.

## 4. Delayed ACK là cơ chế khác

**Delayed ACK** là chính sách ở phía nhận: thay vì gửi ACK ngay cho mọi segment, TCP receiver có thể trì hoãn ACK trong một khoảng thời gian ngắn để có cơ hội xác nhận nhiều dữ liệu cùng lúc hoặc gộp ACK với dữ liệu chiều ngược. Mục tiêu là giảm số lượng ACK và overhead điều khiển.

Nagle và delayed ACK thường được nhắc cùng nhau nhưng giải quyết hai vấn đề khác nhau:

| Cơ chế | Nằm ở đâu | Điều tiết điều gì? |
|---|---|---|
| Nagle | TCP sender | Giữ/gom dữ liệu nhỏ khi còn dữ liệu chưa được ACK. |
| Delayed ACK | TCP receiver | Trì hoãn một ACK trong thời gian ngắn để có thể ACK gộp hoặc piggyback. |

Khi hai cơ chế tương tác, độ trễ có thể tăng:

1. Sender phát một segment nhỏ đầu tiên.
2. Ứng dụng ghi thêm một mẩu nhỏ; Nagle giữ mẩu này vì segment trước chưa được ACK.
3. Receiver có thể trì hoãn ACK của segment đầu tiên để chờ thêm dữ liệu hoặc dữ liệu chiều ngược.
4. Mẩu dữ liệu thứ hai vẫn chưa được gửi nên receiver không nhận thêm dữ liệu để thúc đẩy ACK gộp.
5. Sender phải chờ ACK hoặc một điều kiện gửi khác; ứng dụng có thể thấy một khoảng dừng không mong đợi.

~~~mermaid
sequenceDiagram
    participant S as Sender (Nagle bật)
    participant R as Receiver (delayed ACK)
    S->>R: Segment nhỏ đầu tiên
    Note over S: Ứng dụng ghi mẩu nhỏ thứ hai
    Note over S: Nagle giữ mẩu thứ hai vì segment đầu chưa được ACK
    Note over R: Receiver trì hoãn ACK trong thời gian ngắn
    R-->>S: ACK được gửi khi timer hết hoặc điều kiện ACK xảy ra
    S->>R: Mẩu dữ liệu nhỏ đang chờ
~~~

Đây là một tương tác có thể xảy ra, không phải mọi kết nối đều bị treo theo cách này. Quy tắc delayed ACK và thời gian trì hoãn khác nhau giữa hệ điều hành, phiên bản và điều kiện kết nối. Không nên giả định một giá trị timer cố định trên mọi nền tảng.

## 5. TCP_NODELAY làm gì?

`TCP_NODELAY` là tùy chọn socket TCP dùng để tắt thuật toán Nagle cho socket đó. Khi được bật, TCP không giữ dữ liệu nhỏ chỉ vì còn dữ liệu trước đó chưa được ACK theo quy tắc Nagle; dữ liệu có thể được chuyển xuống tầng gửi sớm hơn.

`TCP_NODELAY` không:

- Tắt delayed ACK ở phía nhận.
- Bỏ qua congestion control hoặc receive window.
- Bảo đảm mỗi lần `send()` tạo ra đúng một segment.
- Bảo đảm packet xuất hiện trên dây ngay lập tức; kernel, qdisc, NIC và lịch gửi vẫn có thể ảnh hưởng thời điểm phát.
- Thay đổi TCP từ byte stream thành thông điệp có ranh giới.

Tên tùy chọn là `TCP_NODELAY`; trên các API socket phổ biến, nó được đặt ở mức `IPPROTO_TCP`.

### Ví dụ C

~~~c
#include <sys/types.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <netinet/tcp.h>

int enabled = 1;
if (setsockopt(fd, IPPROTO_TCP, TCP_NODELAY,
               &enabled, sizeof(enabled)) == -1) {
    /* Xử lý lỗi theo ứng dụng */
}
~~~

Đoạn mã giả định `fd` là một TCP socket đã được tạo. Trên nền tảng khác, header hoặc kiểu tham số có thể khác; cần kiểm tra tài liệu socket API của hệ điều hành.

### Ví dụ Python

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
sock.connect(("example.net", 443))
~~~

Trong ví dụ, `TCP_NODELAY` được đặt trên socket trước khi kết nối. Ứng dụng cũng có thể đặt tùy chọn trên socket đã kết nối nếu hệ điều hành hỗ trợ. Việc bật tùy chọn nên dựa trên đo đạc độ trễ và packet rate, không chỉ dựa vào giả định rằng gửi packet nhỏ luôn tốt hơn.

## 6. Khi nào nên bật TCP_NODELAY?

`TCP_NODELAY` có thể phù hợp với ứng dụng nhạy độ trễ, thường xuyên gửi các mẩu nhỏ và cần chúng được chuyển xuống tầng gửi sớm:

- Giao thức tương tác request/response với thông điệp ngắn.
- Remote terminal hoặc giao diện dòng lệnh cần phản hồi nhanh cho từng thao tác.
- Game hoặc ứng dụng điều khiển thời gian thực gửi các cập nhật nhỏ.
- Một số dịch vụ RPC cần giảm thời gian chờ do gom dữ liệu.

Tuy nhiên, `TCP_NODELAY` có thể làm tăng số lượng segment nhỏ. Mỗi segment có header và overhead xử lý; trên hệ thống có packet rate cao, điều này có thể tăng CPU, interrupt/softirq và tải thiết bị mạng. Nếu ứng dụng có thể gom các trường dữ liệu thành một lần ghi hợp lý, batching ở tầng ứng dụng thường cho kết quả tốt hơn việc phát nhiều packet nhỏ liên tiếp.

| Tình huống | Hướng cân nhắc |
|---|---|
| Giao dịch ngắn, mỗi byte cần phản hồi nhanh | Đo thử `TCP_NODELAY`; kiểm tra độ trễ đầu-cuối và packet rate. |
| Truyền tệp hoặc stream dữ liệu lớn | Nagle thường không phải nút thắt chính; TCP đã có thể gửi segment đầy đủ. |
| Ứng dụng ghi nhiều mẩu nhỏ liên tiếp có thể gom trước | Batching ở ứng dụng hoặc buffer theo thông điệp có thể hiệu quả hơn. |
| Server chịu tải rất cao với nhiều kết nối | Cân nhắc overhead packet nhỏ và CPU trước khi bật toàn cục. |
| Giao thức cần độ trễ thấp nhưng cũng cần gom header/payload | Thiết kế framing và batching có chủ đích; đo với cấu hình thực tế. |

Không có quy tắc rằng `TCP_NODELAY` phải bật hoặc tắt cho mọi ứng dụng. Hãy chọn theo mô hình lưu lượng và kết quả đo.

## 7. Batching ở ứng dụng và các cơ chế liên quan

Nếu ứng dụng biết nhiều mẩu dữ liệu thuộc cùng một thông điệp hoặc một đợt cập nhật, nó có thể gom chúng trước khi gọi `send()`/`write()`. Cách này giúp giảm packet nhỏ mà không phụ thuộc hoàn toàn vào Nagle.

Các cách thường gặp:

- **Application buffering:** ghi dữ liệu vào buffer ứng dụng rồi gửi khi đủ kích thước hoặc đến thời hạn flush.
- **`writev()`/gather I/O:** gửi nhiều vùng bộ nhớ trong một thao tác API; kernel có thể xử lý chúng như một luồng byte liên tục, không tạo ranh giới message TCP.
- **`TCP_CORK` trên Linux:** cho phép ứng dụng chủ động trì hoãn phát các phần dữ liệu chưa đầy đủ để gom thành packet phù hợp; cần bỏ cork/flush theo API và không được để dữ liệu bị giữ vô thời hạn.
- **`MSG_MORE` trên Linux:** gợi ý rằng còn dữ liệu sẽ được gửi tiếp, giúp kernel có cơ hội gom dữ liệu trước khi phát.

Các cơ chế như `TCP_CORK` và `MSG_MORE` có tính đặc thù nền tảng và khác với `TCP_NODELAY`. Hãy đọc tài liệu hệ điều hành trước khi dùng; không giả định chúng hoạt động giống nhau trên Windows, Linux và BSD.

### Không nhầm PSH với TCP_NODELAY

Cờ **PSH (Push)** trong header TCP không phải nút bật/tắt Nagle và cũng không phải dấu phân cách thông điệp. PSH liên quan đến việc chuyển dữ liệu đã nhận lên ứng dụng theo ngữ nghĩa TCP; nó không bảo đảm một lần `send()` tương ứng một segment, và không buộc packet phải được phát ngay lập tức.

## 8. Thí nghiệm so sánh hai cấu hình

Để đánh giá Nagle và `TCP_NODELAY`, hãy dùng cùng một ứng dụng thử nghiệm và cùng payload. Có thể thiết kế thử nghiệm như sau:

1. Tạo TCP client/server trên môi trường kiểm soát.
2. Gửi một mẩu nhỏ, sau đó gửi thêm mẩu nhỏ thứ hai trước khi ACK đầu tiên quay về.
3. Chạy lần đầu với cấu hình mặc định của hệ điều hành/socket.
4. Chạy lần hai với `TCP_NODELAY` bật ở sender.
5. Bắt gói ở hai đầu để xem thời điểm segment phát, ACK quay về và số lượng packet.
6. Đo latency từ lúc ứng dụng ghi dữ liệu đến khi ứng dụng nhận phản hồi, không chỉ đo thời gian gọi `send()`.
7. Lặp lại dưới nhiều RTT và tải khác nhau; ghi nhận packet rate, CPU, retransmission và throughput.

| Chỉ số | Cấu hình Nagle mặc định | `TCP_NODELAY` |
|---|---|---|
| Thời điểm gửi mẩu nhỏ thứ hai | Có thể chờ ACK hoặc đủ dữ liệu để gửi segment đầy đủ | Không bị Nagle giữ lại; vẫn chịu các giới hạn TCP khác |
| Số segment nhỏ | Có thể ít hơn do gom dữ liệu | Có thể nhiều hơn |
| Latency cho dữ liệu nhỏ | Có thể tăng trong một số mẫu request/response | Có thể giảm nếu Nagle là nguyên nhân chờ |
| Overhead và packet rate | Có thể thấp hơn | Có thể cao hơn |
| Throughput dữ liệu lớn | Thường không khác đáng kể nếu đã gửi segment đầy đủ | Thường không khác đáng kể chỉ vì tùy chọn này |

Không dùng thời gian trả về của `send()` làm đại diện duy nhất cho thời điểm packet ra mạng. Với socket buffering, `send()` có thể chỉ chép dữ liệu vào buffer cục bộ. Cần packet capture và đo ở tầng ứng dụng phía nhận để đánh giá kết quả đầu-cuối.

## 9. Đọc Nagle trong Wireshark

Wireshark không có một cờ TCP riêng nói rằng Nagle đang bật. Người phân tích suy luận từ chuỗi packet, ACK và thời điểm gửi:

1. Lọc đúng TCP stream bằng `tcp.stream == N`.
2. Xem các segment nhỏ và ghi sequence number, payload length cùng timestamp.
3. Tìm khoảng thời gian có dữ liệu ứng dụng đang chờ nhưng chưa thấy segment tương ứng trên capture.
4. Kiểm tra có dữ liệu trước đó chưa được ACK hay không.
5. Quan sát khi ACK đến: liệu phần dữ liệu nhỏ tiếp theo có được gửi ngay sau đó không.
6. So sánh capture khi bật và tắt `TCP_NODELAY` trong cùng điều kiện thử nghiệm.

Display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp.len > 0` | Chỉ hiển thị segment có payload TCP. |
| `tcp.len < 100` | Tìm các segment có payload nhỏ hơn 100 byte (điều chỉnh ngưỡng theo bài thử). |
| `tcp.analysis.ack_rtt` | Tìm các packet có giá trị ACK RTT do Wireshark tính được. |
| `tcp.stream == 0` | Giới hạn trong một TCP stream. |
| `tcp.analysis.retransmission` | Phân biệt một số segment truyền lại với dữ liệu mới. |

Nhãn `tcp.analysis.ack_rtt` và các trường phân tích có thể thay đổi giữa phiên bản Wireshark. Nếu filter không được hỗ trợ, xem trực tiếp timestamp, TCP sequence/ACK và payload length trong packet list hoặc TCP stream graph.

Một capture đơn lẻ không chứng minh chắc chắn Nagle đã giữ dữ liệu. Có thể có batching ở ứng dụng, scheduling delay, pacing, congestion window, receive window hoặc capture bị thiếu packet. Muốn kết luận, hãy so sánh hai cấu hình trong cùng điều kiện và kết hợp log thời điểm gọi API ở ứng dụng.

## 10. Những nhầm lẫn thường gặp

- **“Mỗi lần `send()` tạo một TCP segment.”** TCP là byte stream; kernel có thể gom hoặc chia dữ liệu qua nhiều segment.
- **“Nagle giữ mọi dữ liệu nhỏ cho đến khi đủ MSS.”** Mẩu nhỏ đầu tiên thường có thể gửi khi không có dữ liệu đang chờ ACK; Nagle chủ yếu gom các mẩu nhỏ tiếp theo khi dữ liệu trước còn outstanding.
- **“Nagle và delayed ACK là một thuật toán.”** Nagle ở sender; delayed ACK ở receiver. Chúng có thể tương tác làm tăng độ trễ.
- **“TCP_NODELAY tắt mọi cơ chế trì hoãn packet.”** Nó tắt Nagle trên socket; pacing, cửa sổ, buffer kernel, qdisc và NIC vẫn ảnh hưởng thời điểm phát.
- **“TCP_NODELAY làm mỗi lần ghi thành một packet.”** Nó không bảo toàn ranh giới lần ghi và không bảo đảm mapping một-một.
- **“PSH tương đương TCP_NODELAY.”** PSH là cờ TCP với ngữ nghĩa riêng; nó không điều khiển thuật toán Nagle.
- **“Tắt Nagle luôn cải thiện hiệu năng.”** Độ trễ có thể giảm nhưng packet rate và overhead có thể tăng; cần đo theo workload thực tế.

## Ghi nhớ

Nagle giảm packet nhỏ bằng cách gửi mẩu đầu tiên khi có thể, sau đó gom các mẩu nhỏ tiếp theo khi dữ liệu trước vẫn chưa được ACK; dữ liệu có thể được gửi khi ACK đến hoặc khi đã đủ một segment lớn. Delayed ACK là cơ chế riêng ở receiver và tương tác với Nagle có thể tạo khoảng chờ trong giao dịch nhỏ. `TCP_NODELAY` tắt Nagle cho socket, phù hợp khi độ trễ mẩu nhỏ quan trọng, nhưng có thể tăng packet rate và overhead. Ưu tiên batching có chủ đích khi ứng dụng biết ranh giới dữ liệu; luôn đo latency, throughput và packet rate trong điều kiện thực tế.
