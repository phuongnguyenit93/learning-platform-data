# Định danh phiên, số thứ tự và số thứ tự thông điệp

UDP là giao thức không kết nối ở tầng vận chuyển. Mỗi datagram được gửi độc lập và UDP không tự tạo phiên ứng dụng, không đánh số thông điệp, không xác nhận giao hàng, không sắp xếp lại dữ liệu và không loại bỏ bản sao theo yêu cầu của ứng dụng. Nếu một dịch vụ cần biết datagram thuộc phiên làm việc nào, phát hiện mất gói, nhận ra dữ liệu trùng hoặc khôi phục thứ tự, nó phải định nghĩa các thông tin đó ở tầng ứng dụng.

Ba khái niệm cần phân biệt là **định danh phiên**, **số thứ tự datagram** và **số thứ tự thông điệp**. Định danh phiên cho biết dữ liệu thuộc một lần trao đổi logic nào. Số thứ tự datagram theo dõi từng đơn vị UDP được gửi trong phiên. Số thứ tự thông điệp theo dõi dữ liệu nghiệp vụ ở tầng ứng dụng, kể cả khi một thông điệp được chia thành nhiều datagram.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, giúp hiểu UDP datagram, độ tin cậy do ứng dụng xây dựng và cách chẩn đoán mất gói, trùng lặp, sai thứ tự. Trọng tâm là thiết kế định danh rõ ràng để hệ thống có thể phát hiện trạng thái bất thường mà không nhầm địa chỉ mạng với danh tính phiên.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao UDP không có session ID hay sequence number tích hợp.
- Phân biệt 5-tuple của luồng mạng với định danh phiên ở tầng ứng dụng.
- Thiết kế session ID có vòng đời và khả năng chống nhầm phiên cũ.
- Phân biệt packet/datagram sequence, message sequence và request/correlation ID.
- Xử lý sequence wraparound, mất gói, datagram đến sai thứ tự và bản sao.
- Thiết kế ACK, retry, duplicate suppression và reassembly ở tầng ứng dụng.
- Hiểu các rủi ro khi dùng sequence number như một cơ chế bảo mật.
- Đọc header ứng dụng trong Wireshark và xây dựng quy trình chẩn đoán.

## 1. UDP không tự duy trì phiên ứng dụng

UDP cung cấp cách gửi và nhận datagram qua port. Mỗi datagram mang địa chỉ/cổng nguồn và đích trong IP/UDP headers, nhưng UDP không thực hiện handshake để tạo một phiên có trạng thái như TCP.

Một socket UDP được gọi bằng API kiểu `connect()` vẫn không biến UDP thành TCP. Với UDP socket, thao tác này thường thiết lập peer mặc định cho các lời gọi gửi và lọc datagram nhận theo peer đó ở tầng socket. Nó không tạo handshake, không xác nhận dữ liệu, không cấp sequence number và không bảo đảm datagram đến đích.

Vì vậy, ứng dụng có thể nhận các datagram:

- Đến từ cùng một địa chỉ/cổng nhưng thuộc những lần đăng nhập hoặc phiên nghiệp vụ khác nhau.
- Đến từ cùng một phiên nhưng bị đảo thứ tự.
- Bị lặp lại do sender retry hoặc do logic tầng ứng dụng.
- Đến sau khi phiên đã hết hạn hoặc đã được tạo lại.
- Đến từ địa chỉ/cổng khác vì NAT, roaming hoặc thay đổi đường mạng.

Nếu ứng dụng cần nhóm các datagram thành một cuộc trao đổi logic, nó phải tự định nghĩa session identity và quy tắc chấp nhận dữ liệu.

## 2. 5-tuple không phải session ID

Một luồng UDP thường được mô tả bằng 5-tuple:

1. Địa chỉ IP nguồn.
2. Port nguồn.
3. Địa chỉ IP đích.
4. Port đích.
5. Giao thức vận chuyển (UDP).

5-tuple hữu ích cho routing, firewall, NAT và phân loại flow. Tuy nhiên, nó không phải danh tính bền vững của một phiên ứng dụng.

Ví dụ, một thiết bị di động chuyển từ Wi-Fi sang mạng di động có thể đổi địa chỉ IP hoặc source port. NAT cũng có thể ánh xạ lại port khi mapping hết hạn hoặc thay đổi. Cùng một cặp địa chỉ/cổng có thể được tái sử dụng sau khi phiên cũ kết thúc. Nếu server dùng riêng 5-tuple để nhận diện phiên, nó có thể nhầm dữ liệu mới với phiên cũ hoặc xem một phiên hợp lệ là phiên khác.

~~~text
Phiên ứng dụng A
  session_id = 8f2a...
  5-tuple ban đầu = IP_A:port_1 -> IP_S:port_S / UDP

Thiết bị đổi mạng hoặc NAT mapping đổi

Phiên ứng dụng A vẫn tiếp tục
  session_id = 8f2a...
  5-tuple mới = IP_B:port_2 -> IP_S:port_S / UDP
~~~

Trong thực tế, server không nên tự động tin mọi datagram mang session ID cũ từ một địa chỉ mới. Nó cần xác thực datagram, kiểm tra chính sách migration/rebinding và có thể yêu cầu challenge-response trước khi cập nhật endpoint hiện tại.

## 3. Session ID ở tầng ứng dụng

**Session ID** là giá trị do giao thức ứng dụng tạo để nhận diện một phiên logic. Nó cho server biết datagram đang nói về phiên nào, độc lập với địa chỉ IP và port hiện tại.

Một session ID tốt nên:

- Có độ dài đủ lớn để tránh trùng ngẫu nhiên.
- Được tạo bằng nguồn ngẫu nhiên an toàn nếu việc đoán ID có thể cho phép truy cập phiên.
- Không chứa thông tin cá nhân hoặc bí mật có thể đọc trực tiếp.
- Có vòng đời rõ ràng: tạo, hoạt động, hết hạn và kết thúc.
- Được gắn với trạng thái xác thực hoặc khóa phiên nếu giao thức cần chống giả mạo.
- Không được tái sử dụng quá sớm khiến datagram cũ bị gắn vào phiên mới.

Ví dụ, giao thức có thể dùng session ID 128 bit được tạo ngẫu nhiên khi thiết lập phiên. Server lưu ánh xạ từ session ID đến trạng thái phiên, khóa xác thực, endpoint hiện tại, cửa sổ sequence và thời điểm hết hạn.

Session ID chỉ là định danh. Nếu không có cơ chế xác thực, kẻ khác có thể sao chép ID từ một packet quan sát được và gửi datagram giả. Với phiên nhạy cảm, nên xác thực header và payload bằng MAC hoặc cơ chế mật mã phù hợp.

### Tạo và kết thúc phiên

Vì UDP không có handshake vận chuyển, giao thức ứng dụng có thể định nghĩa một quy trình như:

~~~text
Client                                  Server
  |                                       |
  |---- HELLO (nonce, capabilities) ----->|
  |<--- COOKIE / CHALLENGE ---------------|
  |---- AUTH / CONFIRM ------------------>|
  |<--- SESSION_ACCEPT (session_id) -------|
  |                                       |
  |---- DATA (session_id, sequence) ------>|
  |<--- ACK -------------------------------|
  |                                       |
  |---- CLOSE ---------------------------->|
  |<--- CLOSE_ACK (optional) --------------|
~~~

Đây là một thiết kế minh họa, không phải handshake chuẩn của UDP. Một số giao thức có thể tạo session ID phía server, một số dùng cookie stateless trước khi cấp trạng thái. Dù chọn cách nào, cần giới hạn tài nguyên trước khi xác minh client để tránh bị lợi dụng tạo nhiều phiên giả.

Phiên cũng cần timeout khi không còn hoạt động. Nếu ứng dụng chỉ dựa vào CLOSE, một client bị mất mạng có thể để trạng thái server tồn tại vô hạn. Idle timeout, heartbeat hoặc lease giúp thu hồi trạng thái cũ.

## 4. Ba loại số định danh thường gặp

Một giao thức UDP có thể cần nhiều bộ đếm hoặc ID. Không nên dùng một trường duy nhất cho mọi mục đích.

| Trường | Nhận diện điều gì? | Khi nào tăng/đổi? | Dùng để |
|---|---|---|---|
| session_id | Một phiên logic | Khi tạo phiên mới | Phân tách trạng thái giữa các phiên |
| datagram_seq / packet_seq | Một datagram logic trong phiên | Mỗi datagram mới | Phát hiện mất, trùng và thứ tự datagram |
| message_seq | Một thông điệp nghiệp vụ | Mỗi thông điệp mới | Ghép nhiều datagram thành một thông điệp, sắp xếp message |
| request_id / correlation_id | Một yêu cầu cần ghép với phản hồi | Mỗi thao tác logic mới | Liên kết request-response và retry idempotent |

### Datagram sequence

Datagram sequence number tăng theo mỗi datagram logic mới được tạo trong một phiên. Receiver có thể dùng nó để phát hiện:

- **Gap:** thiếu một hoặc nhiều số giữa hai datagram nhận được.
- **Duplicate:** đã nhận số này trước đó.
- **Reordering:** datagram có số nhỏ hơn đến sau datagram có số lớn hơn.

Nếu sender truyền lại đúng cùng một datagram logic, giao thức có thể giữ nguyên datagram sequence để receiver nhận ra bản truyền lại là bản sao. Nếu sender tạo một datagram retry mới cho cùng một request, datagram sequence có thể tăng nhưng request_id vẫn giữ nguyên để server nhận ra cùng một thao tác nghiệp vụ. Quy tắc này phải được định nghĩa rõ trong giao thức.

### Message sequence

Message sequence tăng một lần cho mỗi thông điệp logic ở tầng ứng dụng. Nếu một message được chia thành nhiều datagram, các datagram có thể chia sẻ cùng message_seq và thêm fragment index/offset để xác định phần dữ liệu.

Ví dụ:

| Datagram sequence | Message sequence | Fragment | Ý nghĩa |
|---:|---:|---:|---|
| 100 | 42 | 0 | Phần đầu message 42 |
| 101 | 42 | 1 | Phần tiếp theo của message 42 |
| 102 | 43 | 0 | Message 43, một datagram |
| 103 | 44 | 0 | Message 44, một datagram |

Nếu ứng dụng luôn gửi đúng một message trong mỗi datagram, datagram sequence và message sequence có thể trùng nhau về giá trị. Dù vậy, ý nghĩa logic vẫn khác. Khi sau này cần phân mảnh hoặc gửi nhiều datagram cho một message, việc phân biệt hai trường sẽ tránh phải thay đổi toàn bộ cách hiểu giao thức.

### Request ID không phải sequence number

Request ID hoặc correlation ID liên kết yêu cầu với phản hồi. Nó không nhất thiết thể hiện thứ tự gửi. Ví dụ, client có thể gửi request 700 và request 701; server xử lý request 701 trước. Phản hồi vẫn mang request_id tương ứng để client ghép đúng kết quả.

Nếu client retry request 700 vì timeout, giữ request_id 700 giúp server nhận biết đó là cùng một thao tác logic và tránh thực hiện hai lần nếu API cần idempotency. Datagram sequence của lần gửi retry có thể là số mới nếu đó là datagram mới; request_id vẫn giữ nguyên.

## 5. Thiết kế header ứng dụng

Một header UDP ứng dụng có thể mang các trường như sau:

| Trường | Ví dụ độ dài | Mục đích |
|---|---:|---|
| version | 1 byte | Phiên bản định dạng giao thức |
| flags | 1 byte | Loại packet, ACK, fragment, control |
| header_length | 2 byte | Độ dài header để mở rộng tương thích |
| session_id | 16 byte | Nhận diện phiên |
| datagram_seq | 4 byte | Số thứ tự datagram |
| message_seq | 4 byte | Số thứ tự thông điệp |
| request_id | 8 hoặc 16 byte | Liên kết yêu cầu/phản hồi |
| fragment_index | 2 byte | Vị trí fragment trong message |
| fragment_count | 2 byte | Tổng số fragment nếu đã biết |
| payload_length | 2 hoặc 4 byte | Độ dài payload ứng dụng |
| auth_tag | tùy chọn | Xác thực header và payload |

Đây chỉ là ví dụ thiết kế. Không phải giao thức nào cũng cần tất cả trường. Header quá lớn làm giảm payload hữu dụng của UDP và tăng overhead. Hãy chọn trường dựa trên yêu cầu thực tế.

~~~text
UDP datagram
+---------------------------+
| IP header                 |
+---------------------------+
| UDP header (8 byte)       |
+---------------------------+
| Application header        |
|  version / flags          |
|  session_id               |
|  datagram_seq             |
|  message_seq / request_id |
|  fragment metadata        |
|  auth tag (if used)       |
+---------------------------+
| Application payload       |
+---------------------------+
~~~

Một số nguyên tắc triển khai:

- Quy định byte order rõ ràng, thường dùng network byte order (big-endian) cho trường số nhiều byte.
- Kiểm tra `header_length` và `payload_length` trước khi đọc field hoặc cấp phát bộ nhớ.
- Giới hạn payload theo PMTU để tránh IP fragmentation.
- Không giả định mọi phiên bản header đều có cùng độ dài.
- Bỏ qua hoặc từ chối field mở rộng theo quy tắc version đã công bố.
- Xác thực header quan trọng cùng payload để kẻ khác không thể đổi sequence hoặc session ID mà vẫn được chấp nhận.

## 6. Phát hiện mất gói, trùng lặp và sai thứ tự

UDP không bảo đảm datagram đến đủ, đúng thứ tự hoặc chỉ một lần. Ứng dụng cần quyết định mức độ tin cậy cần thiết.

### Phát hiện mất gói bằng sequence gap

Giả sử receiver nhận:

~~~text
datagram_seq: 200, 201, 203, 204
~~~

Khi thấy 203 sau 201, receiver biết đã có khoảng trống tại 202. Tuy nhiên, nó chưa thể kết luận 202 bị mất vĩnh viễn: datagram 202 có thể đang bị trễ và đến sau.

Receiver có thể giữ một cửa sổ nhận (receive window) chứa các sequence gần nhất. Khi 202 đến muộn, receiver đánh dấu đã nhận và xử lý theo chính sách reorder. Nếu quá thời gian chờ hoặc sequence đã vượt cửa sổ, ứng dụng có thể coi datagram là mất và phát yêu cầu retransmit nếu giao thức hỗ trợ.

### Phát hiện duplicate

Receiver lưu dấu vết các datagram sequence đã xử lý trong một cửa sổ giới hạn. Nếu cùng session_id và datagram_seq xuất hiện lần nữa, nó có thể bỏ bản sao hoặc gửi lại ACK mà không thực thi payload lần thứ hai.

Không nên giữ danh sách duplicate vô hạn. Cần dùng sliding window, bitmap hoặc cache có thời hạn để giới hạn bộ nhớ.

### Reordering

Mạng có thể làm datagram đến sai thứ tự do nhiều đường truyền, hàng đợi hoặc xử lý song song. Nếu ứng dụng cần đúng thứ tự, nó có thể:

1. Giữ datagram đến trước trong reorder buffer.
2. Theo dõi sequence tiếp theo đang mong đợi.
3. Chờ gap trong một khoảng thời gian giới hạn.
4. Khi gap được lấp, giao dữ liệu theo thứ tự.
5. Khi hết timeout, đánh dấu thiếu, yêu cầu retransmit hoặc bỏ qua tùy chính sách.

Ứng dụng thời gian thực có thể chọn bỏ dữ liệu quá cũ thay vì chờ đủ, vì độ trễ thấp quan trọng hơn việc nhận mọi datagram. Ví dụ, một frame video cũ có thể không còn giá trị khi frame mới đã đến.

## 7. Sequence wraparound

Sequence number có độ dài hữu hạn nên cuối cùng sẽ quay vòng về 0. Nếu dùng trường 32 bit, phép tăng thường được hiểu theo modulo \(2^{32}\).

~~~text
...  4294967294
     4294967295
     0
     1
     2  ...
~~~

Không thể so sánh số sequence bằng phép so sánh số nguyên thông thường trong mọi trường hợp. Ví dụ, sau wraparound, số 0 có thể mới hơn 4294967295.

Một cách so sánh phổ biến là dùng arithmetic modulo với điều kiện cửa sổ nhận nhỏ hơn một nửa không gian sequence. Với sequence 32 bit, khoảng cách cần xét phải nhỏ hơn \(2^{31}\) để so sánh trước/sau không nhập nhằng.

Ví dụ pseudocode minh họa:

~~~c
#include <stdint.h>

/* True khi a đứng sau b trong không gian sequence 32-bit,
   với giả định khoảng cách hợp lệ nhỏ hơn 2^31. */
static int seq_after(uint32_t a, uint32_t b) {
    return (int32_t)(a - b) > 0;
}
~~~

Cách ép kiểu và phép toán cần được kiểm tra theo ngôn ngữ, compiler và quy tắc số nguyên của implementation. Với C, việc chuyển giá trị unsigned lớn sang signed không biểu diễn được có thể phụ thuộc implementation; một implementation production nên dùng phép so sánh modulo được định nghĩa rõ hoặc thư viện/protocol helper đã kiểm chứng.

Một lựa chọn khác là dùng sequence 64 bit để giảm khả năng wraparound trong vòng đời phiên. Tuy nhiên, vẫn cần định nghĩa cách xử lý reset, phiên mới và datagram cũ.

## 8. Tránh nhận nhầm datagram của phiên cũ

Một lỗi thường gặp là client khởi động lại và đặt sequence number về 0, trong khi server vẫn còn trạng thái phiên cũ. Datagram cũ bị trễ có thể đến sau khi phiên mới bắt đầu và bị hiểu nhầm là dữ liệu mới.

Để tránh điều này:

- Tạo session_id mới cho mỗi phiên mới.
- Có thể dùng epoch/generation counter để phân biệt lần khởi động hoặc lần tạo phiên.
- Hết hạn trạng thái phiên cũ sau idle timeout.
- Không tái sử dụng session ID trong khoảng thời gian ngắn.
- Gắn sequence window với session_id, không dùng một bộ đếm toàn cục không có phạm vi.
- Xác thực packet trước khi cập nhật trạng thái phiên.
- Có quy tắc rõ ràng khi endpoint thay đổi địa chỉ do NAT rebinding hoặc roaming.

Nếu session_id bị lặp lại hoặc đoán được, dữ liệu cũ và packet giả có thể được chấp nhận. Random session ID đủ lớn làm giảm xác suất trùng, nhưng xác thực mật mã vẫn cần thiết khi cần chống giả mạo.

## 9. ACK và retransmission ở tầng ứng dụng

UDP không có ACK hay retransmission tích hợp. Nếu một dịch vụ cần xác nhận giao hàng, nó phải định nghĩa thông điệp ACK và quy tắc retry.

Một ACK có thể xác nhận các mức khác nhau:

| Loại xác nhận | Ý nghĩa |
|---|---|
| Datagram received | Datagram đã đến và được protocol handler nhận |
| Message accepted | Message đã được kiểm tra cấu trúc và chấp nhận |
| Operation committed | Thao tác nghiệp vụ đã được thực hiện bền vững |
| Response generated | Server đã tạo phản hồi cho request |

Không nên dùng một ACK chung mà không định nghĩa nó xác nhận điều gì. ACK ở tầng ứng dụng không tự động đồng nghĩa dữ liệu đã được ghi vào database hoặc thao tác nghiệp vụ đã hoàn tất.

### Retry và duplicate suppression

Khi client không nhận ACK trong thời hạn, nó có thể gửi lại. Nhưng nếu ACK bị mất trong khi server đã thực hiện thao tác, retry có thể khiến thao tác bị thực hiện lần thứ hai.

Giải pháp thường dùng:

- Giữ request_id ổn định qua các lần retry của cùng một thao tác.
- Server lưu kết quả hoặc trạng thái xử lý theo request_id trong một khoảng thời gian.
- Khi nhận request trùng, server trả lại kết quả trước đó thay vì thực hiện lại.
- Đặt giới hạn số lần retry và dùng backoff để tránh tạo burst.
- Đặt thời hạn hết hiệu lực cho request và cache duplicate.
- Dùng idempotency key cho thao tác có thể gây thay đổi trạng thái.

Ví dụ, lệnh “đặt hàng” cần idempotency để retry không tạo hai đơn hàng. Một telemetry update có thể chấp nhận mất một mẫu mới hơn mà không cần retransmit mọi mẫu cũ.

## 10. Cửa sổ nhận và ACK bitmap

Một ACK có thể xác nhận sequence lớn nhất đã nhận hoặc mô tả nhiều sequence đã nhận trong một cửa sổ. Nếu datagram có thể đến sai thứ tự, ACK tích lũy đơn giản có thể không đủ để mô tả các datagram đã nhận phía sau gap.

Một cách là dùng selective ACK bitmap. Ví dụ, receiver đang mong sequence 500:

~~~text
Expected sequence = 500
Bitmap (bit 0 là 500):
bit:       7 6 5 4 3 2 1 0
received:  1 1 0 1 1 0 0 0
           | |   | |
           | |   | +---- sequence 504
           | |   +------ sequence 503
           | +---------- sequence 506
           +------------ sequence 507
~~~

Bitmap này là minh họa về một cửa sổ sequence, không phải định dạng chuẩn UDP. Giao thức cần quy định rõ bit nào tương ứng với sequence nào, kích thước cửa sổ, cách dịch cửa sổ và cách xử lý wraparound.

Selective ACK giúp sender chỉ gửi lại datagram còn thiếu thay vì gửi lại tất cả. Tuy nhiên, ACK bitmap tăng kích thước header và trạng thái. Với ứng dụng không cần độ tin cậy cao, sequence gap và thống kê loss có thể đã đủ.

## 11. Bảo mật: session ID và sequence number không phải cơ chế xác thực

Session ID và sequence number giúp nhận diện và sắp xếp dữ liệu. Chúng không chứng minh người gửi là hợp lệ.

Kẻ tấn công có thể:

- Giả mạo địa chỉ IP nguồn trong một số môi trường.
- Đoán hoặc quan sát session ID.
- Gửi datagram với sequence number lớn để làm trượt receive window.
- Phát lại datagram cũ để kích hoạt thao tác lặp.
- Gửi nhiều session ID ngẫu nhiên để làm cạn trạng thái server.
- Gửi datagram giả có kích thước lớn để tiêu tốn CPU/bộ nhớ reassembly.

Biện pháp bảo vệ phù hợp có thể gồm:

- Session ID ngẫu nhiên đủ lớn.
- Cookie hoặc challenge-response trước khi cấp trạng thái server.
- MAC hoặc AEAD để xác thực header và payload.
- Nonce/sequence chống replay với cửa sổ nhận.
- Rate limiting và giới hạn số phiên chưa xác thực.
- Timeout và giới hạn bộ nhớ cho reorder/reassembly cache.
- Không gửi phản hồi lớn hơn nhiều so với request nhỏ chưa xác thực để tránh amplification.

Nếu dùng AEAD, cần bảo đảm nonce không bị tái sử dụng với cùng khóa. Datagram sequence có thể tham gia tạo nonce, nhưng thiết kế phải tính cả session/epoch, key rotation, retry và wraparound. Không tự ghép nonce tùy ý mà không theo tài liệu của thuật toán hoặc giao thức đã kiểm chứng.

## 12. Ví dụ thiết kế một phiên UDP

Giả sử một thiết bị gửi telemetry đến server. Mỗi mẫu telemetry là một message độc lập, một datagram UDP. Server cần phát hiện mất, duplicate và dữ liệu đến trễ.

Một header tối giản có thể gồm:

~~~text
version        : 1 byte
flags          : 1 byte
session_id     : 16 bytes
datagram_seq   : 4 bytes
message_seq    : 4 bytes
payload_length : 2 bytes
auth_tag       : 16 bytes (nếu cần xác thực)
payload        : N bytes
~~~

Quy tắc:

1. Client tạo session_id mới sau khi hoàn tất thủ tục xác thực.
2. Mỗi datagram telemetry mới tăng datagram_seq.
3. message_seq tăng một lần cho mỗi mẫu telemetry logic.
4. Khi retry cùng một datagram vì chưa có ACK, giữ nguyên sequence và nội dung logic để server nhận diện duplicate.
5. Server xác thực packet, kiểm tra session còn hiệu lực và so sánh sequence với receive window.
6. Server bỏ qua bản sao đã xử lý nhưng có thể gửi lại ACK.
7. Nếu thấy gap, server ghi nhận mất datagram; chỉ yêu cầu retransmit nếu chính sách dữ liệu cần.
8. Khi phiên hết hạn, server thu hồi trạng thái và từ chối packet cũ.

Nếu mỗi telemetry sample luôn vừa một datagram, message_seq và datagram_seq có thể cùng tăng một bước. Giữ hai khái niệm trong tài liệu giao thức vẫn giúp thay đổi về sau nếu một message cần nhiều datagram.

## 13. Phân tích session và sequence trong Wireshark

Wireshark có thể phân loại UDP flow bằng địa chỉ/cổng, nhưng session ID và sequence number do ứng dụng định nghĩa thường nằm trong payload. Wireshark chỉ giải mã chúng thành field nếu có dissector phù hợp hoặc người phân tích tự diễn giải payload.

Quy trình phân tích:

1. Lọc theo địa chỉ, port và UDP để chọn flow cần xem.
2. Mở một datagram và xác định vị trí application header.
3. Đọc session_id, datagram_seq, message_seq và request_id.
4. Sắp xếp theo thời gian capture, sau đó đối chiếu sequence.
5. Tìm gap, duplicate, sequence lùi, wraparound hoặc session_id thay đổi bất thường.
6. Đối chiếu ACK/retry nếu giao thức có định nghĩa.
7. So sánh capture ở sender và receiver để phân biệt packet không đến với packet đến nhưng bị ứng dụng loại bỏ.

Một số display filter cơ bản:

- `udp` — toàn bộ UDP.
- `udp.port == 9000` — UDP port 9000.
- `udp.length > 1200` — datagram có UDP length lớn hơn 1200 byte.
- `ip.src == 192.0.2.10` — packet từ địa chỉ nguồn ví dụ.
- `frame.time_delta` — thời gian giữa frame hiện tại và frame trước trong capture.

Tên field và khả năng giải mã payload phụ thuộc phiên bản Wireshark và dissector. Không thể lọc trực tiếp session_id tùy chỉnh nếu Wireshark chưa biết cấu trúc header; có thể dùng Lua dissector hoặc công cụ phân tích payload riêng.

### Log ứng dụng nên ghi gì?

Để ghép log với packet capture, log nên có:

- session_id hoặc dạng rút gọn không nhạy cảm.
- datagram_seq và message_seq.
- request_id nếu có request-response.
- Địa chỉ/cổng peer quan sát được, theo chính sách bảo vệ dữ liệu.
- Thời điểm nhận và kết quả xác thực.
- Kết quả duplicate/gap/reorder.
- ACK được gửi, retry count và timeout.
- Lý do loại bỏ datagram, ví dụ session expired, invalid tag hoặc outside receive window.

Không log khóa bí mật, token xác thực đầy đủ hoặc payload nhạy cảm chỉ để tiện chẩn đoán.

## 14. Các lỗi thiết kế thường gặp

- **Dùng source IP làm session ID:** NAT, roaming hoặc port mapping thay đổi có thể làm phiên bị nhận diện sai.
- **Dùng một sequence cho cả datagram và message:** khi một message được chia thành nhiều datagram, ý nghĩa bộ đếm trở nên mơ hồ.
- **Reset sequence về 0 mà không đổi session:** datagram cũ có thể bị nhận nhầm là dữ liệu mới.
- **So sánh sequence như số nguyên thông thường:** lỗi xuất hiện khi counter wraparound.
- **Không có cửa sổ duplicate:** retry có thể làm server thực hiện thao tác hai lần.
- **Giữ reorder buffer vô hạn:** kẻ gửi có thể tạo sequence gap lớn để tiêu tốn bộ nhớ.
- **ACK không định nghĩa ý nghĩa:** sender tưởng nghiệp vụ đã hoàn tất trong khi receiver mới chỉ nhận datagram.
- **Retry không giới hạn:** tạo burst, khuếch đại congestion và làm server quá tải.
- **Coi session ID là bí mật xác thực:** ID bị lộ có thể bị phát lại hoặc giả mạo.
- **Không giới hạn session chưa xác thực:** server có thể bị cạn bộ nhớ bởi nhiều phiên giả.

## 15. Tự kiểm tra

**Câu 1:** Vì sao 5-tuple không đủ để nhận diện phiên ứng dụng UDP lâu dài?

**Trả lời:** NAT, roaming và thay đổi mạng có thể đổi IP/port; tuple cũng có thể được tái sử dụng. Session ID ở tầng ứng dụng nhận diện phiên logic độc lập với endpoint hiện tại.

**Câu 2:** Datagram sequence và message sequence khác nhau thế nào?

**Trả lời:** Datagram sequence đánh số từng datagram logic; message sequence đánh số thông điệp nghiệp vụ. Một message có thể gồm nhiều datagram nên nhiều datagram có thể dùng cùng message_seq.

**Câu 3:** Nếu receiver nhận sequence 100, 101, 103 thì có thể kết luận 102 đã mất vĩnh viễn không?

**Trả lời:** Chưa. Datagram 102 có thể đến trễ. Receiver cần reorder window và timeout trước khi quyết định đánh dấu mất hoặc yêu cầu retransmit.

**Câu 4:** Khi retry cùng một thao tác nghiệp vụ, vì sao request_id nên giữ nguyên?

**Trả lời:** Để server nhận ra các lần gửi là cùng một thao tác, hỗ trợ duplicate suppression và idempotency, tránh thực hiện hành động hai lần khi ACK bị mất.

**Câu 5:** Vì sao sequence number không đủ để chống giả mạo hoặc replay?

**Trả lời:** Kẻ tấn công có thể đoán, quan sát hoặc giả mạo sequence. Cần xác thực mật mã, nonce/anti-replay window và kiểm tra session hợp lệ.

**Câu 6:** Vì sao sequence 32 bit cần quy tắc wraparound?

**Trả lời:** Sau \(2^{32}\) giá trị, counter quay về 0. So sánh thông thường có thể đảo thứ tự; cần arithmetic modulo và giới hạn receive window nhỏ hơn nửa không gian sequence.

## Ghi nhớ

UDP không tự tạo session ID, sequence number hay ACK. Ứng dụng cần định nghĩa session_id để nhận diện phiên logic, datagram_seq để theo dõi từng datagram và message_seq để theo dõi thông điệp nghiệp vụ. Request_id liên kết yêu cầu với phản hồi và hỗ trợ idempotency khi retry. Receiver dùng cửa sổ sequence để phát hiện gap, duplicate và reordering; counter hữu hạn phải có quy tắc wraparound và phiên mới cần tách khỏi dữ liệu cũ. Session ID và sequence không thay thế xác thực mật mã. Hãy định nghĩa rõ vòng đời phiên, ý nghĩa từng ID, ACK/retry, giới hạn bộ nhớ và cách chẩn đoán ngay trong giao thức ứng dụng.

