# Chọn độ tin cậy theo yêu cầu thông điệp

UDP gửi từng datagram độc lập và không tự bảo đảm datagram sẽ đến nơi, đến đúng thứ tự hoặc chỉ đến một lần. Tuy vậy, điều đó không có nghĩa mọi ứng dụng UDP đều phải chấp nhận mất dữ liệu. Ứng dụng có thể bổ sung ACK, timeout, retransmission, sequence number, deduplication hoặc cơ chế sửa lỗi để đạt mức tin cậy phù hợp.

Điểm quan trọng là **không phải thông điệp nào cũng cần cùng một mức tin cậy**. Một bản cập nhật vị trí mới có thể thay thế bản cũ; một lệnh điều khiển cần xác nhận có thể phải được xử lý đúng một lần ở cấp nghiệp vụ; một gói âm thanh đến quá muộn có thể không còn giá trị. Thiết kế tốt chọn chính sách theo ý nghĩa và deadline của message thay vì mặc định gửi lại mọi datagram cho đến khi nhận ACK.

## 1. UDP cung cấp best-effort datagram

UDP giữ ranh giới datagram nhưng không có các cơ chế tin cậy tích hợp như TCP:

- Không có ACK vận chuyển để xác nhận từng datagram.
- Không có retransmission tự động khi datagram bị mất.
- Không có sequence number vận chuyển để sắp xếp datagram đến sai thứ tự.
- Không có cơ chế loại bỏ datagram trùng cho ứng dụng.
- Không có flow control hoặc congestion control tương đương TCP.

Ứng dụng nhận được datagram thì có thể xử lý nó; nếu không nhận được, UDP không tự thông báo cho sender. Một lời gọi `sendto()` thành công thường chỉ cho biết hệ điều hành đã chấp nhận dữ liệu để gửi, không chứng minh datagram đã đến peer hoặc được ứng dụng peer xử lý.

## 2. Xác định ý nghĩa của message trước khi thêm độ tin cậy

Trước khi chọn ACK/retry, hãy trả lời ba câu hỏi:

1. **Mất message có chấp nhận được không?** Nếu mất một bản cập nhật nhưng message tiếp theo chứa trạng thái mới nhất, retry có thể không cần thiết.
2. **Message còn giá trị sau bao lâu?** Nếu message hết hạn nhanh, gửi lại sau deadline chỉ làm tăng tải và có thể gây hành động lỗi thời.
3. **Xử lý trùng có gây hậu quả không?** Nếu receiver thực hiện thao tác thay đổi trạng thái, sender retry có thể khiến thao tác bị thực hiện nhiều lần nếu không có deduplication hoặc idempotency.

Ví dụ về các yêu cầu khác nhau:

| Loại thông điệp | Mất một message | Đến sai thứ tự | Retry có phù hợp? |
| --- | --- | --- | --- |
| Vị trí mới nhất trong game | Có thể chấp nhận nếu bản sau thay thế | Có thể bỏ bản cũ | Thường không retry message đã lỗi thời |
| Telemetry định kỳ | Có thể chấp nhận một tỷ lệ mất nhỏ | Thường xử lý theo timestamp | Có thể gom hoặc gửi lại theo batch nếu cần dữ liệu đầy đủ |
| Âm thanh thời gian thực | Có thể che giấu một phần mất packet | Packet quá trễ thường không còn ích lợi | Thường ưu tiên deadline, không retry muộn |
| Lệnh điều khiển thiết bị | Có thể không chấp nhận mất lệnh | Cần xác định thứ tự lệnh | ACK/retry có giới hạn và chống xử lý trùng |
| Giao dịch nghiệp vụ | Không được xem là hoàn tất nếu chưa có kết quả rõ ràng | Thứ tự có thể ảnh hưởng trạng thái | Cần xác nhận ứng dụng, idempotency và truy vấn kết quả |

Không nên dùng một chính sách retry chung cho mọi loại message chỉ vì tất cả đều chạy trên UDP.

## 3. Các mức tin cậy thường dùng

Có thể thiết kế chính sách theo nhiều mức. Các mức này là lựa chọn ở tầng ứng dụng, không phải chế độ được UDP tự cung cấp.

| Mức | Cơ chế | Phù hợp khi |
| --- | --- | --- |
| Best effort | Gửi một lần, không ACK, không retry | Message mới sẽ thay thế message cũ hoặc mất một phần dữ liệu chấp nhận được |
| Có phản hồi nhưng không retry | Receiver gửi ACK hoặc response; sender ghi nhận nhưng không gửi lại | Cần đo tình trạng nhận nhưng không cần bảo đảm từng message |
| Retry có giới hạn | ACK, timeout, số lần thử tối đa và deadline | Message quan trọng nhưng còn giá trị trong một khoảng thời gian hữu hạn |
| Tin cậy có thứ tự | Sequence number, ACK, reorder buffer, retransmission | Các message tạo thành một chuỗi mà thứ tự xử lý quan trọng |
| Tin cậy ở cấp nghiệp vụ | Request ID, idempotency, ACK kết quả, tra cứu trạng thái | Lệnh hoặc giao dịch có tác động cần xác định kết quả xử lý |

Một ứng dụng có thể kết hợp các mức theo loại message. Ví dụ, cùng một kết nối UDP có thể gửi telemetry best-effort và lệnh điều khiển có ACK/retry, miễn là giao thức định nghĩa rõ type và chính sách cho từng loại.

## 4. ACK cần xác nhận điều gì?

ACK của ứng dụng là một datagram riêng do giao thức ứng dụng định nghĩa. ACK nên chứa ít nhất một định danh để sender biết nó đang xác nhận message nào.

Một header message đơn giản có thể gồm:

| Trường | Mục đích |
| --- | --- |
| Message type | Phân biệt DATA, ACK, ERROR hoặc loại message khác |
| Message ID | Định danh duy nhất một request trong phạm vi phiên hoặc client |
| Sequence number | Thể hiện thứ tự nếu message thuộc một luồng có thứ tự |
| Timestamp/deadline | Giúp đánh giá message còn hợp lệ hay đã quá hạn |
| Payload length | Kiểm tra độ dài nội dung |

Quan trọng hơn, giao thức phải định nghĩa ACK đang xác nhận giai đoạn nào:

- **Received:** datagram đã đến và được receiver tiếp nhận ở tầng giao thức.
- **Validated:** nội dung đã vượt qua kiểm tra định dạng, xác thực và quyền truy cập.
- **Processed:** ứng dụng đã thực hiện thao tác được yêu cầu.
- **Committed:** kết quả đã được ghi bền vững hoặc đạt điểm hoàn tất mà nghiệp vụ yêu cầu.

Các mức này không tương đương nhau. Nếu receiver gửi ACK ngay sau khi đọc datagram từ socket nhưng trước khi thực hiện thao tác, sender chỉ biết message đã được nhận, chưa biết thao tác thành công. Với giao dịch quan trọng, cần ACK kết quả hoặc một API truy vấn trạng thái nghiệp vụ.

## 5. Retry, timeout và deadline

Khi sender cần bảo đảm một message được nhận, nó có thể lưu message đang chờ ACK và đặt timer. Nếu ACK phù hợp đến trước timeout, sender đánh dấu message hoàn tất. Nếu timeout xảy ra, sender cân nhắc gửi lại.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: DATA id=42
    Note over S: Chờ ACK đến deadline
    alt ACK đến đúng hạn
        R-->>S: ACK id=42
        Note over S: Đánh dấu hoàn tất
    else Không nhận ACK
        Note over S: Timeout, kiểm tra retry budget
        S->>R: DATA id=42 (retry)
        R-->>S: ACK id=42
        Note over S: Hoàn tất nếu ACK hợp lệ
    end
```

Một chính sách retry nên có:

- **Response timeout:** khoảng chờ ACK cho một lần gửi.
- **Retry budget:** số lần gửi lại tối đa hoặc tổng thời gian được phép thử.
- **Absolute deadline:** thời điểm cuối cùng message còn giá trị.
- **Backoff:** tăng khoảng chờ giữa các lần thử để giảm áp lực khi mạng đang lỗi.
- **Jitter:** thêm độ ngẫu nhiên vào lịch retry để nhiều client không đồng loạt gửi lại.
- **Cancellation:** dừng retry nếu message bị hủy hoặc đã lỗi thời.

Ví dụ, một lệnh cập nhật cấu hình có deadline 10 giây có thể thử lại sau các khoảng chờ tăng dần nhưng phải dừng khi deadline hết. Một gói vị trí game có tuổi thọ 100 ms có thể bị bỏ ngay khi quá hạn, kể cả khi chưa có ACK.

## 6. Exponential backoff và congestion control

Nếu nhiều sender đồng loạt retry với chu kỳ cố định, chúng có thể tạo ra một đợt traffic mới đúng lúc mạng đang tắc nghẽn. Điều này làm tăng mất packet và gây retry storm.

Exponential backoff tăng thời gian chờ theo cấp số nhân, ví dụ `100 ms`, `200 ms`, `400 ms`, `800 ms`, kèm giới hạn trên. Jitter giúp phân tán thời điểm thử lại giữa các client.

Tuy nhiên, backoff riêng lẻ không thay thế congestion control. Ứng dụng UDP gửi nhiều dữ liệu cần có cách điều chỉnh tốc độ theo tình trạng mạng, giới hạn tốc độ hoặc dùng giao thức tầng cao hơn đã có congestion control. Các nguyên tắc vận hành UDP trên Internet được mô tả trong RFC 8085.

Các quy tắc thực tế:

- Giới hạn tốc độ gửi và số message outstanding.
- Không retry vô hạn.
- Giảm tốc độ khi có dấu hiệu mất packet hoặc RTT tăng.
- Tránh gửi lại message đã quá deadline.
- Thêm jitter vào retry schedule.
- Dùng pacing để tránh burst lớn.

## 7. Xử lý message trùng: Message ID và deduplication

ACK có thể bị mất ngay cả khi receiver đã xử lý message. Sender sẽ timeout và gửi lại. Vì vậy, receiver có thể nhận cùng một message nhiều lần.

Receiver nên dùng Message ID để nhận diện request đã xử lý. Khi nhận lại một ID cũ:

1. Kiểm tra ID thuộc client/session nào và còn trong cửa sổ lưu trữ deduplication hay không.
2. Nếu đã xử lý, không thực hiện tác động lần nữa.
3. Gửi lại ACK hoặc kết quả đã lưu cho request đó.
4. Nếu ID mới, xác thực, xử lý và lưu trạng thái cùng kết quả theo cách nhất quán.

```text
Sender                         Receiver
  |                               |
  |---- DATA id=42 -------------->|
  |                               | Xử lý id=42
  |<--- ACK id=42 (bị mất) -------X
  |                               |
  |---- DATA id=42 (retry) ------>|
  |                               | ID đã xử lý
  |<--- ACK id=42 (gửi lại) ------|
```

Deduplication cần lưu ID đủ lâu để bao phủ khoảng retry và độ trễ có thể xảy ra. Nếu ID chỉ duy nhất trong một client, phải kết hợp client/session ID để tránh xung đột. Với hệ thống phân tán hoặc sau khi server restart, trạng thái deduplication có thể cần được lưu bền vững.

## 8. Idempotency và giới hạn của “exactly once”

Một thao tác là **idempotent** nếu thực hiện lặp lại cùng một yêu cầu không làm thay đổi kết quả cuối cùng sau lần đầu. Ví dụ, đặt trạng thái thiết bị thành `ON` thường dễ idempotent hơn lệnh “toggle trạng thái”.

| Kiểu thao tác | Retry có nguy cơ gì? | Cách thiết kế |
| --- | --- | --- |
| `SET temperature=20` | Lặp lại thường cho cùng trạng thái cuối | Có thể retry với request ID và kiểm tra phiên bản |
| `TOGGLE light` | Mỗi lần retry có thể đảo trạng thái thêm lần nữa | Dùng lệnh đặt trạng thái cụ thể thay cho toggle hoặc deduplicate |
| `CHARGE account 100` | Retry có thể trừ tiền nhiều lần | Idempotency key, lưu kết quả và kiểm tra trạng thái giao dịch |
| `INCREMENT counter` | Retry có thể tăng nhiều lần | Request ID duy nhất và thao tác cập nhật nguyên tử |

Trong mạng không thể phân biệt chắc chắn giữa “request đã mất” và “request đã được xử lý nhưng ACK bị mất” chỉ bằng timeout. Vì vậy, một giao thức có thể cung cấp retry và deduplication, nhưng bảo đảm exactly-once cho tác động nghiệp vụ cần sự phối hợp với lưu trữ và logic giao dịch. Thiết kế phổ biến là at-least-once delivery kết hợp idempotency/deduplication để đạt hiệu ứng gần exactly-once trong phạm vi nghiệp vụ xác định.

## 9. Ordering: khi nào cần giữ thứ tự?

UDP có thể chuyển datagram đến sai thứ tự. Nếu message độc lập, receiver có thể xử lý ngay khi đến. Nếu message phụ thuộc nhau, ứng dụng cần sequence number hoặc version.

Ví dụ:

```text
Sender gửi:       seq=10, state=A
                  seq=11, state=B
                  seq=12, state=C

Receiver nhận:    seq=12, seq=10, seq=11
```

Receiver có thể chọn một trong các chính sách:

- **Process immediately:** xử lý ngay khi đến, phù hợp với message độc lập.
- **Reorder buffer:** giữ message đến sớm cho đến khi nhận được sequence còn thiếu.
- **Latest-wins:** chỉ áp dụng version mới hơn; bỏ message cũ đến muộn.
- **Deadline-based ordering:** chờ trong một khoảng ngắn, sau deadline bỏ phần còn thiếu và tiếp tục.

Reorder buffer cần giới hạn dung lượng và thời gian chờ. Nếu chờ một sequence bị mất vô hạn, toàn bộ message phía sau có thể bị giữ lại. Với trạng thái realtime, latest-wins thường phù hợp hơn việc cố khôi phục mọi bản cập nhật cũ.

## 10. Chọn độ tin cậy theo deadline và giá trị dữ liệu

Độ tin cậy không chỉ là “có retry hay không”. Một message có thể được nhận trễ đến mức không còn giá trị. Hãy cân nhắc deadline và hậu quả của việc mất dữ liệu:

| Message | Chính sách phù hợp thường gặp | Lý do |
| --- | --- | --- |
| Audio frame realtime | Không retry sau deadline; dùng concealment/FEC nếu phù hợp | Packet trễ không giúp khôi phục âm thanh đã phát |
| Vị trí người chơi | Latest-wins, sequence/version; bỏ bản cũ | Trạng thái mới thay thế trạng thái cũ |
| Telemetry định kỳ | Best effort hoặc batch có ACK | Một mẫu có thể mất nhưng dữ liệu tổng hợp vẫn hữu ích |
| Lệnh bật/tắt thiết bị | ACK, retry có giới hạn, request ID và idempotency | Cần biết lệnh đã được áp dụng và tránh thực hiện lặp |
| Tệp hoặc cấu hình lớn | Chia phần, checksum, ACK theo block và retry phần thiếu | Cần phát hiện thiếu/sai dữ liệu và phục hồi có chọn lọc |

Forward Error Correction (FEC) là một lựa chọn khác: sender thêm dữ liệu dư để receiver có thể khôi phục một số packet mất mà không cần round trip để retry. FEC tiêu tốn băng thông và phù hợp khi độ trễ chờ retransmission không chấp nhận được.

## 11. Ví dụ giao thức UDP có ACK và retry có giới hạn

Ví dụ đơn giản sau minh họa ý tưởng sender gửi request có ID, chờ ACK và retry một số lần. Đây là mã học tập; giao thức thực tế cần thêm xác thực, giới hạn kích thước, deduplication phía server, xử lý concurrency, congestion control và deadline tổng thể.

```python
import socket
import time
import uuid

server = ("127.0.0.1", 9001)
request_id = uuid.uuid4().hex
message = f"DATA {request_id} set-mode=eco".encode()

base_timeout = 0.25
max_attempts = 4

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    for attempt in range(max_attempts):
        sock.sendto(message, server)
        sock.settimeout(base_timeout * (2 ** attempt))

        try:
            response, peer = sock.recvfrom(2048)
        except socket.timeout:
            continue

        if peer == server and response == f"ACK {request_id}".encode():
            print("Request acknowledged")
            break
    else:
        raise TimeoutError("No ACK received within retry budget")
```

Ví dụ này chưa có jitter và dùng địa chỉ peer đơn giản để minh họa. Trong sản phẩm, cần kiểm tra endpoint phản hồi, xác thực ACK, áp dụng deadline tuyệt đối, tránh retry sau khi hết hạn và xử lý trường hợp ACK đến muộn. Server cũng phải lưu request ID đã xử lý để gửi lại kết quả mà không thực hiện tác động lần nữa.

## 12. Các nguyên nhân thường gặp và hướng chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Sender timeout nhưng receiver log đã xử lý request | ACK bị mất hoặc bị lọc | Capture hai đầu, kiểm tra ACK và request ID |
| Receiver xử lý cùng một request nhiều lần | Thiếu deduplication hoặc ID không ổn định | Log request ID, kho lưu dedup và retry sender |
| Message đến sai thứ tự | Packet reordering hoặc nhiều worker xử lý song song | Sequence number, timestamp, reorder buffer và policy latest-wins |
| Retry tăng đột biến khi mạng chậm | Timeout quá ngắn hoặc không có backoff/jitter | RTT, retry schedule, rate limit và congestion signals |
| Receiver bỏ message dù capture thấy datagram đến | Socket receive buffer đầy, truncation hoặc parser từ chối | `recvfrom`/`recvmsg`, `MSG_TRUNC`, socket drop counters và log parser |
| Message được ACK nhưng nghiệp vụ chưa hoàn tất | ACK xác nhận quá sớm ở tầng nhận | Định nghĩa lại ACK semantics và thêm processing/commit result |
| Request retry sau khi đã hết giá trị | Không kiểm tra deadline | Timestamp, TTL ứng dụng và cancellation policy |

Quy trình kiểm tra:

1. Ghi log message ID, loại message, sequence/version và deadline ở sender lẫn receiver.
2. So sánh datagram đã gửi, datagram nhận được và ACK tương ứng bằng packet capture.
3. Kiểm tra ACK đang xác nhận receipt, validation, processing hay commit.
4. Xác định có duplicate, reordering, truncation hoặc socket queue drop không.
5. Kiểm tra retry budget, backoff, jitter và tốc độ gửi tổng thể.
6. Với tác động nghiệp vụ, đối chiếu request ID với trạng thái lưu trữ để xác định kết quả trước khi retry.

## 13. Những điểm cần nhớ

- UDP cơ bản chỉ cung cấp datagram best-effort; ứng dụng tự chọn có cần ACK, retry, ordering và deduplication hay không.
- Chọn độ tin cậy dựa trên hậu quả khi mất message, giá trị sau deadline và rủi ro xử lý trùng.
- ACK phải định danh message và nói rõ nó xác nhận receipt, processing hay commit.
- Retry cần timeout, retry budget, deadline, backoff và jitter; không retry vô hạn.
- UDP sender cần pacing và congestion control phù hợp; backoff của một request không thay thế kiểm soát tải toàn luồng.
- Message ID và deduplication ngăn receiver thực hiện lại một request đã xử lý.
- Idempotency giúp retry an toàn hơn; exactly-once cho tác động nghiệp vụ cần phối hợp logic ứng dụng và lưu trữ.
- Sequence number, reorder buffer hoặc latest-wins chỉ nên dùng khi yêu cầu thứ tự của message cần đến.
- Với dữ liệu realtime, bỏ message quá hạn hoặc dùng FEC có thể tốt hơn retransmission muộn.
- Khi chẩn đoán, kết hợp packet capture với log message ID, ACK semantics, deadline và kết quả xử lý ứng dụng.
