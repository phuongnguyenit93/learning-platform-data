# Nghẽn đầu hàng (head-of-line blocking), gộp gói nhỏ và ảnh hưởng đến độ trễ

Một ứng dụng gửi nhiều yêu cầu qua mạng có thể phải chờ dù một phần dữ liệu đã đến nơi. Một kết nối TCP có thể nhận được các đoạn dữ liệu phía sau nhưng ứng dụng vẫn chưa đọc được chúng vì một đoạn trước đó bị mất. Ở tình huống khác, ứng dụng gửi nhiều lần các mẩu dữ liệu rất nhỏ; hệ điều hành hoặc giao thức có thể trì hoãn hay gộp chúng để giảm chi phí xử lý, làm tăng thời gian chờ trước khi dữ liệu được truyền đi.

Hai hiện tượng này liên quan đến cách dữ liệu được xếp hàng, đóng gói, truyền, xác nhận và giao cho ứng dụng. Nghẽn đầu hàng (head-of-line blocking, viết tắt HOL) làm một đơn vị dữ liệu phải chờ đơn vị đứng trước. Gộp dữ liệu hoặc gói nhỏ có thể giảm overhead và tăng thông lượng, nhưng cũng có thể tạo thêm độ trễ. Hiểu rõ vị trí xảy ra hiện tượng giúp thiết kế giao thức, ứng dụng mạng và hệ thống phân tán phù hợp với yêu cầu thời gian đáp ứng.

## 1. Độ trễ mạng hình thành ở nhiều lớp

Độ trễ đầu cuối là tổng hợp của nhiều khoảng thời gian. Một yêu cầu có thể phải chờ trong hàng đợi của ứng dụng, chờ hệ điều hành đưa dữ liệu xuống card mạng, chờ đường truyền, chờ thiết bị mạng chuyển tiếp, rồi chờ máy nhận xử lý và phản hồi.

Các thành phần thường gặp gồm:

- **Độ trễ xử lý:** thời gian ứng dụng, kernel, card mạng hoặc thiết bị trung gian xử lý dữ liệu.
- **Độ trễ xếp hàng:** thời gian dữ liệu chờ phía trước các gói hoặc tác vụ khác.
- **Độ trễ truyền trên đường truyền:** thời gian đẩy số bit của một gói lên liên kết, phụ thuộc kích thước gói và tốc độ liên kết.
- **Độ trễ lan truyền:** thời gian tín hiệu đi qua môi trường truyền, phụ thuộc khoảng cách và môi trường.
- **Độ trễ giao thức:** thời gian chờ xác nhận, truyền lại, ghép thứ tự, timeout hoặc hoàn tất bắt tay.

Có thể mô tả đường đi khái quát như sau:

~~~mermaid
flowchart LR
    A["Ứng dụng gửi"] --> B["Hàng đợi socket và kernel"]
    B --> C["Card mạng"]
    C --> D["Mạng trung gian"]
    D --> E["Card mạng nhận"]
    E --> F["TCP/UDP và socket"]
    F --> G["Ứng dụng nhận"]
~~~

Một thao tác gửi trả về thành công thường chỉ có nghĩa dữ liệu đã được chấp nhận ở một lớp của máy gửi. Nó không chứng minh dữ liệu đã đi ra dây mạng, đến máy nhận hoặc được ứng dụng phía bên kia xử lý. Khi đo độ trễ, cần xác định rõ điểm bắt đầu và điểm kết thúc của phép đo.

## 2. Nghẽn đầu hàng là gì?

Nghẽn đầu hàng xảy ra khi một đơn vị dữ liệu hoặc công việc phía sau không thể tiếp tục dù bản thân nó đã sẵn sàng, vì đơn vị đứng trước chưa hoàn tất. Hiện tượng này có thể xuất hiện ở nhiều lớp:

1. **Hàng đợi ứng dụng:** một tác vụ chậm ở đầu hàng làm các tác vụ sau phải chờ dù chúng độc lập.
2. **Giao thức truyền tải:** dữ liệu đến sau bị giữ lại để bảo đảm thứ tự hoặc tính toàn vẹn của luồng.
3. **Giao thức ứng dụng:** phản hồi hoặc thông điệp phải được xử lý theo thứ tự quy định.
4. **Hàng đợi mạng:** một gói lớn hoặc luồng tải cao chiếm chỗ trong hàng đợi, làm các gói khác chờ.

Không phải mọi độ trễ đều là HOL. Nếu tất cả dữ liệu cùng chậm vì đường truyền bận hoặc máy chủ xử lý quá tải, đó có thể là nghẽn mạng hoặc nghẽn xử lý. HOL có đặc điểm là một đơn vị bị chặn bởi một đơn vị cụ thể đứng trước nó.

## 3. HOL trong TCP: thứ tự của luồng byte

TCP cung cấp một luồng byte tin cậy và có thứ tự. Ứng dụng gửi byte vào socket; TCP chia luồng thành các segment để truyền. Ở phía nhận, TCP sắp xếp dữ liệu theo số thứ tự và chỉ giao cho ứng dụng một dải byte liên tục theo thứ tự.

Giả sử máy gửi truyền ba đoạn dữ liệu liên tiếp:

~~~text
Thứ tự gửi:      [A] [B] [C]
Đến máy nhận:    [A] [ ] [C]
                           ^
                    B bị mất trên đường truyền
~~~

Máy nhận có thể đã nhận C và lưu tạm dữ liệu đó trong bộ đệm. Tuy nhiên, nếu B chưa được khôi phục, luồng byte vẫn có một khoảng trống. TCP không giao phần byte thuộc C cho ứng dụng trước khi byte bị thiếu được nhận và dải dữ liệu trở nên liên tục.

Đây là TCP head-of-line blocking. Nó xuất phát từ hợp đồng luồng byte có thứ tự của TCP, không phải vì TCP không thể nhận hoặc lưu các segment đến sai thứ tự.

### 3.1. ACK, retransmission và SACK

TCP dùng số thứ tự và ACK để theo dõi dữ liệu đã nhận. ACK cộng dồn thường xác nhận rằng mọi byte trước số thứ tự được báo đã được nhận liên tục. Khi thiếu một đoạn, bên nhận có thể tiếp tục ACK số thứ tự đang chờ, cho bên gửi biết vẫn còn khoảng trống.

Selective Acknowledgment (SACK), khi được hai bên hỗ trợ và thương lượng, cho phép bên nhận thông báo những dải dữ liệu không liên tục đã nhận. Thông tin này giúp bên gửi xác định phần nào cần truyền lại, giảm việc gửi lại dữ liệu đã đến. Tuy nhiên, SACK không thay đổi hợp đồng giao byte có thứ tự cho ứng dụng: phần dữ liệu phía sau khoảng trống vẫn chưa được giao vượt qua khoảng trống đó.

Bên gửi có thể phát hiện mất dữ liệu qua ACK lặp hoặc qua timeout truyền lại (retransmission timeout, RTO). Cơ chế phát hiện và khôi phục phụ thuộc trạng thái kết nối, thuật toán TCP và điều kiện mạng. Trong lúc chờ khôi phục, ứng dụng nhận có thể bị chặn dù một số byte phía sau đã đến.

### 3.2. Vì sao TCP HOL ảnh hưởng nhiều yêu cầu trên cùng kết nối?

Một kết nối TCP chỉ cung cấp một luồng byte có thứ tự. Nếu một giao thức ứng dụng đặt nhiều thông điệp hoặc nhiều luồng logic lên cùng kết nối, mất một segment có thể làm chậm việc đọc phần dữ liệu đứng sau nó trong luồng TCP.

Ví dụ, một trình duyệt hoặc client có thể gửi nhiều yêu cầu logic qua một kết nối. Nếu các phản hồi được ghép vào cùng luồng TCP, mất dữ liệu trong một phần luồng có thể trì hoãn việc giao dữ liệu sau đó, kể cả khi phần sau thuộc một yêu cầu khác.

Tách nhiều kết nối TCP có thể giảm phạm vi một khoảng trống ảnh hưởng, nhưng tạo thêm chi phí kết nối, bắt tay, bộ nhớ, socket và cạnh tranh băng thông. Mở nhiều kết nối cũng không loại bỏ nghẽn ở đường truyền chung hoặc tại máy chủ.

## 4. HOL ở giao thức ứng dụng và các giao thức HTTP

HOL không chỉ xuất hiện trong TCP. Giao thức ứng dụng có thể tự quy định thứ tự phản hồi hoặc thứ tự xử lý.

### 4.1. HTTP/1.1

Với mô hình một yêu cầu rồi chờ phản hồi trên một kết nối, yêu cầu sau thường phải đợi yêu cầu trước hoàn tất. HTTP/1.1 có hỗ trợ pipelining trong một số điều kiện, cho phép gửi nhiều yêu cầu mà không đợi từng phản hồi, nhưng phản hồi phải được trả theo thứ tự yêu cầu. Một phản hồi chậm ở đầu hàng có thể giữ các phản hồi sau lại.

Trong thực tế, mức hỗ trợ pipelining của client, server và proxy không đồng đều. Trình duyệt thường dùng nhiều kết nối để tăng mức song song thay vì phụ thuộc vào pipelining trên một kết nối.

### 4.2. HTTP/2

HTTP/2 đưa nhiều stream logic vào cùng một kết nối TCP. Các frame của những stream khác nhau có thể được xen kẽ trên kết nối, giúp nhiều yêu cầu cùng tiến triển ở tầng HTTP. Cách này giảm kiểu HOL do phải chờ một phản hồi HTTP/1.1 trước khi bắt đầu phản hồi tiếp theo.

Tuy nhiên, tất cả frame HTTP/2 vẫn đi qua một luồng byte TCP có thứ tự. Nếu một segment TCP bị mất, dữ liệu sau khoảng trống không thể được giao lên tầng HTTP/2 cho đến khi TCP khôi phục phần thiếu. Vì vậy, mất gói ở tầng TCP có thể ảnh hưởng nhiều stream HTTP/2 cùng lúc. Đây là lý do HTTP/2 multiplexing không loại bỏ TCP HOL.

### 4.3. HTTP/3 và QUIC

HTTP/3 chạy trên QUIC, một giao thức truyền tải được triển khai ở không gian người dùng và thường chạy trên UDP. QUIC cung cấp truyền dữ liệu tin cậy, mã hóa và các stream có thứ tự riêng.

Một stream QUIC có thứ tự byte riêng. Nếu mất dữ liệu thuộc một stream, phần dữ liệu phía sau trong chính stream đó phải chờ khôi phục khoảng trống. Nhưng dữ liệu của stream khác có thể được giao cho ứng dụng khi đã sẵn sàng, không cần chờ khoảng trống ở stream bị mất. Nhờ đó, QUIC giảm HOL giữa các stream so với việc multiplex tất cả dữ liệu trên một luồng byte TCP.

QUIC vẫn có điều khiển tắc nghẽn ở cấp kết nối và các gói bị mất vẫn cần được xử lý. Nếu nhiều stream cùng chia sẻ một kết nối, chúng vẫn cạnh tranh cửa sổ tắc nghẽn và tài nguyên đường truyền. QUIC giảm một dạng HOL cụ thể giữa các stream; nó không loại bỏ mọi độ trễ, mất gói hay nghẽn mạng.

| Cơ chế | Cách tổ chức dữ liệu | Ảnh hưởng khi mất dữ liệu |
|---|---|---|
| TCP | Một luồng byte có thứ tự cho mỗi kết nối | Khoảng trống có thể chặn giao các byte phía sau trong cùng luồng |
| HTTP/2 trên TCP | Nhiều stream HTTP/2 multiplex trên một kết nối TCP | Mất segment TCP có thể chặn dữ liệu của nhiều stream |
| QUIC | Nhiều stream có thứ tự riêng trong một kết nối | Khoảng trống thường chặn stream bị ảnh hưởng; stream khác có thể tiếp tục |
| UDP thuần | Các datagram độc lập, không bảo đảm thứ tự hay truyền lại | Mất một datagram không tự động chặn datagram sau ở tầng UDP |

## 5. UDP và HOL

UDP cung cấp dịch vụ datagram. Mỗi lần gửi tạo một thông điệp datagram riêng; UDP không bảo đảm giao tin cậy, không bảo đảm thứ tự và không tự truyền lại datagram bị mất.

Nếu datagram thứ hai bị mất nhưng datagram thứ ba đến được, UDP có thể giao datagram thứ ba cho ứng dụng mà không phải đợi datagram thứ hai. Theo nghĩa đó, UDP không có cơ chế HOL do thứ tự luồng byte như TCP.

Tuy nhiên, ứng dụng dùng UDP vẫn có thể tự tạo HOL:

- Ứng dụng gắn số thứ tự và chỉ xử lý thông điệp khi nhận đủ thứ tự.
- Một giao thức tin cậy trên UDP giữ các thông điệp sau trong bộ đệm để chờ truyền lại thông điệp bị mất.
- Một worker xử lý tuần tự các datagram; một tác vụ lâu làm các tác vụ sau chờ.
- Ứng dụng chờ đủ nhiều mảnh của một thông điệp lớn trước khi xử lý, khiến mất một mảnh làm chậm toàn thông điệp.

UDP không tự động làm ứng dụng nhanh hơn TCP. Ứng dụng phải tự quyết định cách xử lý mất gói, trùng lặp, thứ tự, điều khiển tắc nghẽn và bảo vệ trước lưu lượng quá tải. Nếu bỏ qua những vấn đề đó, ứng dụng có thể giảm độ tin cậy hoặc gây ảnh hưởng xấu đến mạng.

## 6. Gói nhỏ và chi phí truyền tải

Một ứng dụng có thể tạo nhiều lần gửi với payload rất nhỏ, ví dụ gửi từng ký tự, từng trường dữ liệu hoặc từng bản ghi. Mỗi gói mạng có phần header của các tầng giao thức. Khi payload nhỏ, tỷ lệ header so với dữ liệu hữu ích có thể cao.

Ví dụ minh họa:

| Payload | Giả định overhead header | Tỷ lệ header trên tổng byte |
|---:|---:|---:|
| 20 byte | 40 byte | 66,7% |
| 100 byte | 40 byte | 28,6% |
| 1.000 byte | 40 byte | 3,8% |

Bảng chỉ minh họa phép tính với giả định cố định 40 byte header; thực tế còn có Ethernet, TCP options, IP version, VLAN, tunnel và các lớp đóng gói khác. Không thể dùng tỷ lệ này như một con số chung cho mọi mạng.

Nhiều gói nhỏ có thể làm tăng:

- Số lượng header cần truyền và xử lý.
- Số lần xử lý gói ở kernel, card mạng và thiết bị trung gian.
- Chi phí ngắt hoặc xử lý nhận, dù nhiều hệ thống dùng batching, interrupt moderation và cơ chế như NAPI để giảm chi phí này.
- Áp lực lên bảng trạng thái, hàng đợi và bộ đệm.
- Số lần gọi API hoặc chuyển ngữ cảnh nếu ứng dụng gửi từng mẩu nhỏ riêng biệt.

Gói nhỏ không phải lúc nào cũng xấu. Với tương tác thời gian thực, gửi một thông điệp nhỏ ngay lập tức có thể tốt hơn chờ gom đủ một lô. Với dữ liệu khối lớn, gộp dữ liệu thường giúp giảm overhead và tăng hiệu quả sử dụng CPU, nhưng phải cân bằng với thời gian chờ.

## 7. Gộp dữ liệu và gói nhỏ diễn ra ở đâu?

Cụm từ “gộp gói” có thể mô tả nhiều cơ chế khác nhau. Cần phân biệt gộp dữ liệu ở ứng dụng, gom lần gửi trong kernel và các kỹ thuật offload của card mạng.

### 7.1. Gộp ở tầng ứng dụng

Ứng dụng có thể gom nhiều bản ghi nhỏ thành một buffer rồi gửi một lần. Ví dụ, thay vì gửi từng trường của một bản ghi, ứng dụng tuần tự hóa cả thông điệp vào buffer rồi gọi send().

Cách này có thể giảm số lần gọi hệ thống và số lần xử lý ở các tầng dưới. Tuy nhiên, nếu ứng dụng chờ buffer đạt kích thước cố định trước khi gửi, bản ghi đầu tiên trong buffer phải chờ bản ghi sau. Có thể dùng một trong các chính sách:

- Gửi khi buffer đạt ngưỡng kích thước.
- Gửi khi hết một khoảng thời gian tối đa.
- Gửi ngay khi gặp thông điệp có độ ưu tiên cao.
- Gửi ngay khi ứng dụng chuyển sang trạng thái chờ phản hồi.

Chính sách kết hợp kích thước và timeout thường giúp giới hạn độ trễ tối đa trong khi vẫn tận dụng batching.

### 7.2. Gộp ở TCP: Nagle

Thuật toán Nagle được thiết kế để hạn chế việc gửi nhiều segment TCP rất nhỏ. Về khái quát, khi có dữ liệu nhỏ hơn MSS cần gửi trong lúc vẫn còn dữ liệu trước đó chưa được xác nhận, TCP có thể giữ dữ liệu nhỏ lại. Dữ liệu được gửi khi phần dữ liệu đang chờ được ACK hoặc khi đã có đủ dữ liệu để tạo segment lớn hơn theo điều kiện của thuật toán.

Nagle có thể giảm số segment nhỏ và overhead trên mạng. Nhưng với ứng dụng tương tác gửi một mẩu nhỏ rồi chờ phản hồi, thời gian chờ ACK có thể làm tăng độ trễ.

Nagle không có nghĩa TCP luôn gộp mọi lần write() thành một segment. Ranh giới lời gọi write()/send() không được bảo toàn như ranh giới thông điệp trong TCP. TCP là luồng byte; stack quyết định cách phân đoạn theo trạng thái, MSS, cửa sổ, dữ liệu sẵn có và chính sách của hệ thống.

### 7.3. Delayed ACK và tương tác với Nagle

Delayed ACK là kỹ thuật bên nhận trì hoãn một ACK trong thời gian ngắn để có cơ hội xác nhận nhiều dữ liệu hơn hoặc kết hợp ACK với dữ liệu gửi ngược chiều. Nó giúp giảm số ACK trong một số tình huống.

Nếu Nagle ở phía gửi giữ một mẩu dữ liệu nhỏ cho đến khi dữ liệu trước được ACK, trong khi bên nhận trì hoãn ACK, một số mẫu trao đổi có thể phát sinh khoảng chờ đáng kể. Đây là tương tác thường được gọi là Nagle/delayed-ACK interaction.

Không có một thời gian trì hoãn cố định áp dụng cho mọi hệ điều hành. Timer, điều kiện gửi ACK, phiên bản kernel và trạng thái kết nối đều ảnh hưởng. Khi phân tích độ trễ, cần đo trên nền tảng thực tế thay vì giả định mọi ACK bị trì hoãn cùng một khoảng thời gian.

### 7.4. TCP_NODELAY

Trên nhiều hệ thống Unix-like, ứng dụng có thể đặt tùy chọn TCP_NODELAY để tắt thuật toán Nagle cho socket TCP. Ví dụ:

~~~c
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <sys/socket.h>

int enabled = 1;
if (setsockopt(fd, IPPROTO_TCP, TCP_NODELAY,
               &enabled, sizeof(enabled)) == -1) {
    /* Xử lý lỗi setsockopt. */
}
~~~

TCP_NODELAY phù hợp với một số ứng dụng tương tác nhạy với độ trễ, chẳng hạn giao thức gửi yêu cầu nhỏ và cần phản hồi ngay. Tuy nhiên:

- Nó không biến TCP thành giao thức thông điệp.
- Nó không bảo đảm mỗi lần send() tạo ra đúng một segment hoặc một gói IP.
- Nó không tắt delayed ACK ở phía nhận.
- Nó không giải quyết HOL do mất segment.
- Nó có thể làm tăng số segment nhỏ, overhead và tải xử lý khi dùng thiếu cân nhắc.

Nên bật theo nhu cầu của ứng dụng hoặc loại socket sau khi đo kiểm, không nên mặc định bật cho mọi kết nối.

### 7.5. TCP_CORK và MSG_MORE trên Linux

Linux cung cấp một số cơ chế riêng để điều khiển việc đẩy dữ liệu TCP:

- TCP_CORK cho phép giữ dữ liệu lại để tạo segment đầy hơn trong một số tình huống, cho đến khi ứng dụng bỏ cork hoặc điều kiện hệ thống yêu cầu gửi.
- MSG_MORE là gợi ý trong một lần gửi rằng ứng dụng còn dữ liệu sẽ gửi tiếp, giúp kernel trì hoãn việc đẩy dữ liệu trong một số trường hợp.

Đây là giao diện đặc thù Linux, không phải API POSIX di động. Chúng hữu ích trong một số mẫu gửi header và body hoặc nhiều phần dữ liệu liên tiếp, nhưng có thể gây độ trễ nếu ứng dụng quên bỏ cork hoặc không gửi phần tiếp theo như dự kiến. Phải đọc tài liệu nền tảng và đặt giới hạn thời gian phù hợp.

### 7.6. Gộp ở kernel và card mạng

Kernel và card mạng có thể dùng các cơ chế như TCP Segmentation Offload (TSO), Generic Segmentation Offload (GSO), Generic Receive Offload (GRO) hoặc Large Receive Offload (LRO). Các cơ chế này giảm chi phí xử lý bằng cách cho phép xử lý các khối dữ liệu lớn hơn ở một lớp, rồi phân đoạn hoặc gom nhận ở lớp thích hợp.

Các offload này không đồng nghĩa giao thức trên dây đã thay đổi. Ví dụ, khi TSO hoạt động, kernel có thể đưa một khối lớn xuống card mạng; card mạng phân đoạn thành các frame phù hợp với MTU khi truyền. Ở phía nhận, GRO có thể gom nhiều gói đã nhận thành một khối lớn hơn trước khi chuyển tiếp lên lớp cao hơn.

Vì vậy, một bản chụp gói tại host có thể hiển thị đơn vị lớn hơn kích thước frame thực tế trên đường truyền. Vị trí capture và trạng thái offload ảnh hưởng đến những gì công cụ phân tích nhìn thấy. Khi cần xác nhận kích thước gói trên dây, nên capture ở một điểm phù hợp hoặc kiểm tra cấu hình offload.

## 8. Kích thước MSS, MTU và phân mảnh

MTU là kích thước tối đa của gói ở một liên kết lớp 2 theo cấu hình liên kết đó. Với TCP, MSS là lượng dữ liệu TCP tối đa trong một segment, không bao gồm header TCP và IP. Hai bên thường trao đổi MSS trong quá trình bắt tay TCP; giá trị sử dụng còn phải phù hợp với đường truyền.

MSS không đồng nghĩa MTU. Với Ethernet MTU 1500 byte và IPv4 không có IP options, MSS TCP thường là 1460 byte vì phần header IPv4 và TCP cơ bản chiếm 40 byte. Với IPv6 cơ bản, header IPv6 và TCP cơ bản chiếm 60 byte, nên MSS thường là 1440 byte trong cùng giả định MTU 1500. TCP options, tunnel và các cơ chế khác có thể làm thay đổi lượng dữ liệu thực tế trong gói.

Gửi payload quá lớn không có nghĩa TCP sẽ tạo một gói IP vượt MTU. TCP thường phân đoạn luồng theo MSS và điều kiện đường truyền. IP fragmentation là cơ chế ở lớp IP, có đặc điểm và rủi ro riêng; trong nhiều thiết kế mạng hiện đại, Path MTU Discovery được dùng để tránh phân mảnh trên đường đi.

Khi gộp dữ liệu, cần tránh tạo thông điệp ứng dụng quá lớn rồi giả định nó tương ứng một gói duy nhất. TCP có thể chia thông điệp thành nhiều segment; UDP datagram lớn có thể bị phân mảnh IP hoặc bị loại nếu vượt giới hạn đường truyền. Với UDP, ứng dụng thường nên tránh datagram lớn dễ gây phân mảnh, đặc biệt khi không kiểm soát được đường truyền.

## 9. Ví dụ: chọn cách gửi cho hai kiểu ứng dụng

### 9.1. Ứng dụng tương tác gửi thông điệp ngắn

Một dịch vụ điều khiển gửi một lệnh ngắn và cần phản hồi nhanh. Nếu ứng dụng gửi lệnh rồi chờ phản hồi, việc gom lệnh vào buffer lớn có thể tạo thêm thời gian chờ không cần thiết. Sau khi đo và xác nhận Nagle gây ảnh hưởng, ứng dụng có thể cân nhắc TCP_NODELAY cho socket đó.

Điều này không loại bỏ độ trễ do RTT, xử lý máy chủ, mất gói hoặc hàng đợi mạng. Cần đo thời gian từ lúc ứng dụng tạo yêu cầu đến lúc nhận phản hồi, đồng thời ghi nhận các khoảng thời gian ở máy gửi và máy nhận.

### 9.2. Ứng dụng truyền nhiều bản ghi nhỏ

Một dịch vụ gửi hàng nghìn bản ghi telemetry mỗi giây có thể gom nhiều bản ghi vào một buffer theo ngưỡng kích thước hoặc timeout ngắn. Cách này giảm số lần gọi send() và thường giảm số segment nhỏ.

Tuy nhiên, nếu chờ đủ một buffer lớn mới gửi, bản ghi đầu tiên có thể phải chờ lâu. Ứng dụng cần chọn ngưỡng sao cho đáp ứng mục tiêu latency percentile, ví dụ p95 hoặc p99, đồng thời đo throughput và CPU. Nếu một số bản ghi cần ưu tiên cao, có thể tách luồng hoặc gửi ngay theo chính sách rõ ràng.

## 10. Cách đo và chẩn đoán HOL, gói nhỏ

Để xác định nguyên nhân, cần quan sát cả thời gian ứng dụng lẫn hành vi giao thức. Chỉ nhìn số gói hoặc chỉ nhìn thời gian ping thường không đủ.

### 10.1. Đo ở tầng ứng dụng

Ghi timestamp ở các mốc:

- Khi ứng dụng tạo thông điệp.
- Trước và sau lời gọi send()/write().
- Khi máy nhận đọc được dữ liệu.
- Khi máy nhận xử lý xong yêu cầu.
- Khi máy gửi nhận được phản hồi và hoàn tất xử lý.

Dùng đồng hồ đơn điệu để đo thời lượng trong cùng một máy. Không lấy hai timestamp từ hai máy rồi trừ trực tiếp nếu chưa đồng bộ đồng hồ và chưa tính sai số đồng bộ. Với phép đo đầu cuối giữa hai máy, RTT đo từ cùng một máy thường dễ diễn giải hơn.

Theo dõi nhiều percentile thay vì chỉ trung bình. HOL thường tạo đuôi độ trễ dài khi một số gói bị mất hoặc một tác vụ đầu hàng bị chậm.

### 10.2. Quan sát TCP và socket trên Linux

Một số công cụ hữu ích:

~~~sh
ss -ti
sudo tcpdump -nn -ttt -i eth0 'tcp'
~~~

- ss -ti hiển thị thông tin TCP mở rộng của socket, có thể gồm RTT ước lượng, retransmission và trạng thái điều khiển tắc nghẽn tùy kernel.
- tcpdump có thể giúp quan sát sequence number, ACK, retransmission, kích thước segment và thời điểm gói đến tại điểm capture.

Khi đọc capture, cần nhớ rằng ACK lặp không phải lúc nào cũng chứng minh một segment đã mất; có thể có thay đổi đường đi hoặc gói đến sai thứ tự. Retransmission cũng cần được đối chiếu với sequence number và thời điểm. Capture tại host có thể chịu ảnh hưởng của TSO/GSO/GRO và không phản ánh chính xác từng frame trên dây.

### 10.3. So sánh trước và sau khi thay đổi

Khi thử TCP_NODELAY hoặc thay đổi batching, giữ nguyên các điều kiện khác càng nhiều càng tốt. So sánh:

- p50, p95 và p99 latency.
- Throughput và số thông điệp mỗi giây.
- Số segment/gói trên mỗi đơn vị dữ liệu hữu ích.
- Tỷ lệ retransmission và số lần timeout.
- CPU ở client, server và kernel.
- Số lần gọi send()/write() và kích thước mỗi lần gửi.
- Mức độ sử dụng bộ đệm và hàng đợi.

Nếu latency giảm nhưng CPU và packet rate tăng mạnh, cần đánh giá trade-off theo mục tiêu dịch vụ. Nếu thay đổi không cải thiện latency, nguyên nhân có thể nằm ở RTT, xử lý ứng dụng, queueing, mất gói hoặc HOL ở một lớp khác.

## 11. Các cách giảm HOL và kiểm soát độ trễ

Không có một giải pháp duy nhất phù hợp mọi trường hợp. Trước hết phải xác định HOL xảy ra ở lớp nào.

### 11.1. Giảm HOL ở tầng ứng dụng

- Không để một worker xử lý tuần tự các tác vụ độc lập nếu có thể xử lý song song an toàn.
- Dùng hàng đợi riêng cho tác vụ có độ ưu tiên hoặc đặc tính thời gian khác nhau.
- Đặt timeout và giới hạn số tác vụ chờ.
- Tránh một thông điệp lỗi hoặc quá lớn chặn toàn bộ pipeline.
- Tách các luồng công việc độc lập khi cần cô lập lỗi và độ trễ.

Song song hóa cần bảo đảm thứ tự ở những nơi nghiệp vụ yêu cầu, tránh race condition và kiểm soát mức sử dụng CPU, bộ nhớ.

### 11.2. Giảm tác động của TCP HOL

- Tránh mất gói bằng cách xử lý nguyên nhân nghẽn, lỗi liên kết và hàng đợi quá tải.
- Dùng giao thức có multiplexing phù hợp với nhu cầu; hiểu rằng HTTP/2 vẫn chịu TCP HOL.
- Cân nhắc HTTP/3/QUIC khi client, server và hạ tầng hỗ trợ, đồng thời đo lợi ích trên đường truyền thực tế.
- Tránh mở quá nhiều kết nối TCP như một cách chữa HOL, vì có thể tăng tải và cạnh tranh tài nguyên.
- Không coi SACK là cơ chế loại bỏ HOL; nó giúp khôi phục mất dữ liệu hiệu quả hơn.

### 11.3. Chọn chính sách batching phù hợp

- Với luồng dữ liệu lớn, gom dữ liệu theo kích thước có thể giảm overhead.
- Với ứng dụng tương tác, dùng ngưỡng thời gian ngắn hoặc gửi ngay các thông điệp cần phản hồi nhanh.
- Giới hạn thời gian tối đa một bản ghi phải chờ trong buffer.
- Tách dữ liệu ưu tiên cao khỏi batch nền nếu yêu cầu latency khác nhau.
- Đo p95/p99 sau khi thay đổi, không chỉ đo thông lượng.

### 11.4. Chọn tùy chọn TCP có căn cứ

TCP_NODELAY có thể hữu ích cho các thông điệp nhỏ nhạy với độ trễ. TCP_CORK hoặc MSG_MORE có thể hữu ích khi ứng dụng chủ động gửi nhiều phần liên tiếp và muốn kernel gom chúng. Các tùy chọn có tác động khác nhau, một số phụ thuộc nền tảng. Chỉ bật chúng ở nơi có số liệu chứng minh và có kiểm thử tải.

## 12. Những nhầm lẫn thường gặp

- **TCP nhận dữ liệu sai thứ tự thì loại bỏ toàn bộ dữ liệu sau:** không chính xác. TCP có thể lưu các segment đến sai thứ tự, nhưng chưa giao byte vượt qua khoảng trống cho ứng dụng.
- **SACK loại bỏ TCP HOL:** không đúng. SACK hỗ trợ phát hiện và khôi phục mất dữ liệu; TCP vẫn giao luồng byte theo thứ tự.
- **HTTP/2 không có HOL:** HTTP/2 giảm HOL ở tầng HTTP so với mô hình phản hồi tuần tự, nhưng vẫn chịu HOL của một kết nối TCP.
- **UDP không bao giờ có HOL:** UDP không tạo HOL do thứ tự luồng byte ở tầng truyền tải; ứng dụng hoặc giao thức xây trên UDP vẫn có thể tạo HOL.
- **Mỗi lần write() tương ứng một gói TCP:** không đúng. TCP cung cấp luồng byte và có thể gộp hoặc chia dữ liệu độc lập với ranh giới lời gọi.
- **TCP_NODELAY buộc gửi ngay một packet cho mỗi lần send():** không đúng. Nó tắt Nagle, nhưng không bảo đảm ánh xạ một-một giữa lời gọi ứng dụng và gói trên mạng.
- **Gộp dữ liệu luôn tốt:** không đúng. Gộp giảm overhead nhưng có thể làm tăng thời gian chờ và tạo burst.
- **Gói nhỏ luôn làm mạng chậm:** không đúng. Gói nhỏ có thể cần thiết cho tương tác; tác động phụ thuộc packet rate, tốc độ liên kết, tải CPU và yêu cầu độ trễ.
- **Capture tại máy chủ luôn cho thấy đúng frame trên dây:** không đúng khi offload thay đổi cách dữ liệu được quan sát ở host.

## 13. Checklist thiết kế và vận hành

Khi phân tích một ứng dụng có độ trễ cao, hãy kiểm tra:

- [ ] Đã xác định HOL xảy ra ở hàng đợi ứng dụng, tầng truyền tải, giao thức ứng dụng hay hàng đợi mạng.
- [ ] Đã xác định giao thức dùng TCP, UDP thuần hay giao thức khác xây trên UDP.
- [ ] Đã kiểm tra mất gói, retransmission, RTT, ACK và trạng thái cửa sổ TCP.
- [ ] Đã xem xét liệu nhiều stream logic có dùng chung một luồng TCP hay không.
- [ ] Đã kiểm tra batching ở ứng dụng và thời gian tối đa dữ liệu chờ trong buffer.
- [ ] Đã xác định Nagle, delayed ACK và tùy chọn socket có ảnh hưởng trong workload thực tế không.
- [ ] Đã phân biệt TCP_NODELAY với các cơ chế Linux như TCP_CORK và MSG_MORE.
- [ ] Đã xem xét MTU, MSS, tunnel và khả năng phân mảnh.
- [ ] Đã tính đến TSO, GSO, GRO hoặc LRO khi phân tích packet capture.
- [ ] Đã đo p50, p95, p99 latency cùng throughput, packet rate và CPU.
- [ ] Đã kiểm thử dưới tải, có mất gói và trên đường truyền gần với môi trường triển khai.

## 14. Kết luận

HOL là hiện tượng một đơn vị dữ liệu hoặc công việc phải chờ đơn vị đứng trước, có thể xuất hiện ở ứng dụng, TCP, giao thức ứng dụng hoặc hàng đợi mạng. TCP bảo đảm luồng byte có thứ tự nên một khoảng trống do mất segment có thể chặn dữ liệu phía sau. UDP không áp đặt thứ tự ở tầng truyền tải, nhưng ứng dụng vẫn có thể tự tạo cơ chế chờ theo thứ tự. QUIC giảm HOL giữa các stream bằng cách duy trì thứ tự riêng cho từng stream, dù các stream vẫn chia sẻ tài nguyên và điều khiển tắc nghẽn của kết nối.

Gộp dữ liệu và gói nhỏ là một bài toán cân bằng. Batching, Nagle và các cơ chế offload có thể giảm số gói, overhead và chi phí xử lý; đổi lại, việc chờ gom dữ liệu có thể làm tăng độ trễ. Thiết kế tốt cần xác định đúng lớp gây chờ, chọn chính sách gửi phù hợp với đặc tính workload và đo đồng thời độ trễ, thông lượng, packet rate cùng tải xử lý.
