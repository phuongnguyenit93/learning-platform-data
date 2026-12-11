# Giới hạn của độ tin cậy khi kết nối bị đứt

TCP cung cấp luồng byte tin cậy và có thứ tự **trong phạm vi một kết nối còn hoạt động**. TCP phát hiện mất segment, truyền lại dữ liệu chưa được xác nhận và loại bỏ dữ liệu trùng lặp trước khi cung cấp luồng byte cho ứng dụng. Tuy nhiên, khi kết nối bị reset, hết thời gian chờ hoặc đường truyền biến mất, ứng dụng có thể không biết chính xác yêu cầu cuối cùng đã được máy chủ nhận hay xử lý đến đâu.

Đây là giới hạn quan trọng của độ tin cậy TCP: giao thức vận chuyển có thể phục hồi mất gói trong một kết nối, nhưng không thể tự bảo đảm một thao tác nghiệp vụ hoàn tất khi kết nối đứt giữa chừng. Muốn phục hồi an toàn qua lần kết nối mới, ứng dụng cần xác định trạng thái yêu cầu, nhận diện lần gửi lặp và quy định rõ cách retry.

## 1. TCP tin cậy trong một kết nối có nghĩa là gì?

Trong một kết nối TCP đang hoạt động, hai đầu dùng sequence number, ACK, checksum và retransmission để cung cấp luồng byte liên tục, đúng thứ tự và không giao dữ liệu trùng lặp cho ứng dụng. Nếu một segment bị mất nhưng kết nối vẫn có thể tiếp tục, TCP có thể truyền lại phần byte chưa được xác nhận.

Điều đó không đồng nghĩa TCP bảo đảm mọi byte sẽ đến đích trong mọi hoàn cảnh. Nếu mạng hoặc máy đích không phục hồi trước khi các bộ định thời và chính sách retry kết thúc, TCP sẽ báo lỗi hoặc kết nối sẽ bị đóng. Dữ liệu chưa được xác nhận không thể tiếp tục được truyền bằng sequence space của một kết nối đã chấm dứt.

| TCP có thể xử lý trong kết nối | TCP không tự bảo đảm khi kết nối đứt |
|---|---|
| Phát hiện segment bị mất qua ACK hoặc timeout | Yêu cầu nghiệp vụ đã hoàn tất ở ứng dụng |
| Truyền lại byte chưa được xác nhận | Dữ liệu đã được ứng dụng đọc hoặc lưu bền vững |
| Sắp xếp byte đến sai thứ tự | Một yêu cầu được thực hiện đúng một lần qua nhiều kết nối |
| Loại bỏ dữ liệu trùng theo sequence number | Máy khách biết kết quả khi phản hồi ứng dụng bị mất |
| Báo lỗi khi không thể tiếp tục kết nối | Tự khôi phục trạng thái giao dịch sau khi tiến trình hoặc máy chủ khởi động lại |

Vì vậy, nên hiểu TCP là cơ chế vận chuyển tin cậy có điều kiện theo vòng đời kết nối. Độ tin cậy của toàn bộ thao tác ứng dụng còn phụ thuộc giao thức ứng dụng, xử lý lỗi và lưu trữ.

## 2. Vì sao kết nối đứt có thể tạo ra kết quả không xác định?

Khi máy khách gửi dữ liệu, có nhiều mốc khác nhau: dữ liệu được chấp nhận vào bộ đệm gửi cục bộ, được truyền qua mạng, được TCP phía máy chủ xác nhận, được ứng dụng máy chủ đọc, được xử lý và cuối cùng có thể được commit vào hệ thống lưu trữ. Kết nối có thể đứt giữa bất kỳ hai mốc nào.

Ví dụ, máy khách gửi yêu cầu tạo một đơn hàng. TCP phía máy chủ nhận đủ byte và gửi ACK. Ứng dụng máy chủ đọc yêu cầu rồi commit đơn hàng. Ngay sau đó, phản hồi xác nhận bị mất khi đường truyền đứt. Máy khách thấy timeout và không biết đơn hàng đã được tạo hay chưa.

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant T as TCP máy chủ
    participant A as Ứng dụng máy chủ
    participant DB as Cơ sở dữ liệu
    C->>T: Gửi byte yêu cầu tạo đơn
    T-->>C: TCP ACK
    T->>A: Cung cấp dữ liệu qua socket
    A->>DB: Tạo đơn và commit
    DB-->>A: Commit thành công
    A--xC: Phản hồi hoàn tất bị mất
    Note over C: Timeout; chưa biết kết quả nghiệp vụ
```

Máy khách không thể suy ra thao tác thất bại chỉ vì không nhận được phản hồi. Máy chủ có thể đã hoàn tất công việc, đang xử lý, hoặc chưa đọc yêu cầu. Nếu máy khách gửi lại như một thao tác mới, tác dụng phụ có thể xảy ra lần thứ hai.

## 3. Phân biệt các trường hợp dữ liệu khi kết nối bị đứt

Trạng thái dữ liệu tại thời điểm lỗi quyết định điều có thể kết luận:

| Trường hợp | Điều máy khách biết | Điều vẫn chưa biết |
|---|---|---|
| `send()` chưa chấp nhận byte nào và trả lỗi | Lời gọi gửi thất bại ở phía cục bộ | Không thể suy ra trạng thái của các thao tác trước đó trên kết nối |
| `send()` trả về số byte nhỏ hơn số byte ứng dụng muốn gửi | Chỉ số byte được trả về đã được API chấp nhận; phần còn lại cần được xử lý | Chưa biết peer đã nhận hay ứng dụng đã xử lý phần byte đó |
| Dữ liệu đã gửi nhưng chưa được TCP ACK | TCP chưa xác nhận sequence space đó; segment có thể đang trên đường hoặc ACK bị mất | Không thể chắc chắn peer chưa nhận dữ liệu |
| TCP ACK đã xác nhận byte | TCP phía bên kia đã xác nhận phần sequence space tương ứng | Chưa biết ứng dụng đã đọc, xử lý hay commit |
| Ứng dụng đã commit nhưng phản hồi bị mất | Máy chủ có thể đã hoàn tất thao tác | Máy khách chưa biết kết quả nếu không có truy vấn trạng thái hoặc cơ chế chống trùng |

Một điểm khó là **ACK bị mất**. Máy chủ có thể đã nhận dữ liệu nhưng ACK không đến máy khách. TCP sẽ thử truyền lại trong cùng kết nối; nếu kết nối sau đó đứt, máy khách vẫn không có bằng chứng cuối cùng về trạng thái xử lý ứng dụng. Ngay cả khi không thấy ACK trong bản capture tại máy khách, cũng không thể kết luận máy chủ chưa nhận segment.

## 4. `send()` thành công không có nghĩa dữ liệu đã đến máy chủ

Lời gọi `send()` thường trả về số byte đã được chấp nhận vào bộ đệm gửi cục bộ. Với socket non-blocking, lời gọi có thể chỉ chấp nhận một phần dữ liệu hoặc trả về lỗi tạm thời như `EAGAIN`/`EWOULDBLOCK`. Ứng dụng phải tiếp tục gửi phần còn lại khi socket sẵn sàng.

Trong Python, `sendall()` cố gắng gửi toàn bộ buffer hoặc ném exception nếu không thể hoàn tất. Khi exception xảy ra, ứng dụng không có cách tổng quát để biết chính xác peer đã nhận bao nhiêu byte của buffer đó. Một phần dữ liệu có thể đã được gửi trước khi lỗi xuất hiện.

Ví dụ:

```python
import socket

sock = socket.create_connection(("server.example", 9000), timeout=5)
payload = b"CREATE_ORDER product=P17 quantity=2\n"

try:
    sock.sendall(payload)
except OSError as exc:
    # Không thể giả định máy chủ chưa nhận byte nào.
    # Nếu yêu cầu có tác dụng phụ, cần tra cứu/retry bằng request ID.
    print(f"Kết nối gửi lỗi: {exc}")
finally:
    sock.close()
```

Đoạn mã minh họa tình huống lỗi. Ứng dụng thực tế cần thêm framing, request ID, timeout theo yêu cầu và xử lý phản hồi. Không nên tự động tạo một request ID mới khi gửi lại cùng thao tác logic, vì máy chủ có thể đã thực hiện yêu cầu đầu tiên.

## 5. FIN, RST và timeout báo hiệu những điều khác nhau

Không phải mọi kết nối kết thúc đều có cùng ý nghĩa:

| Cách kết thúc | Dấu hiệu TCP | Ý nghĩa ở tầng vận chuyển | Cách ứng dụng nên hiểu |
|---|---|---|---|
| Đóng có trật tự | FIN được trao đổi và xác nhận | Một chiều gửi đã kết thúc; dữ liệu trước FIN được giao theo thứ tự | Có thể đọc đến EOF; vẫn cần biết giao thức ứng dụng đã hoàn tất hay chưa |
| Đặt lại kết nối | RST | Kết nối bị hủy bất thường hoặc không thể tiếp tục theo trạng thái hiện tại | Xử lý lỗi; kết quả của yêu cầu đang xử lý có thể chưa xác định |
| Timeout hoặc mất đường truyền | Không nhận được phản hồi cần thiết trong thời hạn | TCP hoặc ứng dụng không thể xác nhận kết nối còn tiến triển | Không suy ra máy chủ chưa thực hiện thao tác; cần tra cứu hoặc retry an toàn |

FIN là dấu hiệu đóng có trật tự ở tầng TCP, không phải xác nhận rằng nghiệp vụ đã thành công. RST thường làm kết nối kết thúc ngay và có thể khiến dữ liệu chưa đọc hoặc chưa được xử lý không còn khả dụng theo cách ứng dụng mong đợi. Timeout có thể xảy ra khi một đường truyền bị phân vùng mạng và không có FIN hay RST nào đến được máy khách.

Nếu ứng dụng nhận EOF sau FIN, nó biết peer đã kết thúc chiều gửi. Nếu nhận lỗi reset, nó biết kết nối đã bị hủy. Trong cả hai trường hợp, trạng thái nghiệp vụ vẫn phải được xác định theo giao thức ứng dụng.

## 6. Kết nối half-open và phát hiện peer không còn hoạt động

Một kết nối có thể tồn tại trong bảng trạng thái cục bộ dù tiến trình hoặc máy bên kia đã mất khả năng phản hồi. Ví dụ, máy chủ bị tắt đột ngột hoặc đường mạng bị ngắt mà không có FIN/RST đến máy khách. Máy khách có thể chỉ phát hiện sự cố khi gửi dữ liệu và không nhận ACK, hoặc khi một bộ định thời hết hạn.

TCP có một số cơ chế phát hiện và giới hạn thời gian chờ:

- **Retransmission timeout (RTO):** truyền lại dữ liệu chưa được xác nhận. Các lần timeout thường áp dụng exponential backoff.
- **Keepalive:** gửi probe trên kết nối nhàn rỗi để kiểm tra peer còn phản hồi hay không, nếu được bật và cấu hình. Keepalive thường có chu kỳ dài và không thay thế timeout của từng yêu cầu.
- **Application heartbeat:** thông điệp ở tầng ứng dụng giúp kiểm tra dịch vụ có phản hồi theo giao thức hay không. Heartbeat vẫn không chứng minh một giao dịch cụ thể đã commit.
- **Application deadline:** giới hạn thời gian mà một yêu cầu được phép chờ kết quả. Khi deadline hết, ứng dụng quyết định tra cứu, retry hoặc báo trạng thái chưa xác định.

Trên Linux, tùy chọn `TCP_USER_TIMEOUT` có thể giới hạn thời gian dữ liệu đã gửi nhưng chưa được xác nhận được phép nằm trong TCP trước khi kết nối bị đóng. Đây là cơ chế ở tầng TCP, không phải deadline cho việc ứng dụng máy chủ xử lý xong một yêu cầu. Tên tùy chọn và khả năng hỗ trợ phụ thuộc hệ điều hành.

Không nên dùng một giá trị timeout duy nhất cho mọi tình huống. Timeout quá ngắn có thể tạo retry khi máy chủ vẫn đang xử lý; timeout quá dài làm ứng dụng giữ tài nguyên và phản hồi chậm khi peer thực sự đã mất.

## 7. Kết nối mới không tiếp tục sequence space của kết nối cũ

Khi một kết nối TCP kết thúc, lần kết nối mới có trạng thái và sequence space mới. Hai đầu thực hiện bắt tay lại và dùng ISN mới. TCP không mang theo danh sách các yêu cầu nghiệp vụ đã gửi trong kết nối trước, cũng không tự ghép dữ liệu còn dang dở với luồng byte của kết nối mới.

Ví dụ, máy khách gửi một thông điệp dài nhưng kết nối đứt sau khi máy chủ nhận một phần. Khi kết nối mới được tạo, TCP không thể tự nối phần byte còn thiếu vào thông điệp cũ. Ứng dụng phải quyết định gửi lại toàn bộ thông điệp, tiếp tục từ offset đã xác nhận ở tầng ứng dụng, hoặc hủy thao tác.

Nếu giao thức truyền tệp có hỗ trợ tiếp tục, máy khách và máy chủ cần trao đổi thông tin ở tầng ứng dụng như mã tệp, kích thước, checksum nội dung và offset đã lưu. TCP chỉ vận chuyển byte trong từng kết nối; nó không cung cấp khả năng resume qua kết nối mới.

## 8. Retry an toàn bằng request ID và idempotency

Với yêu cầu có tác dụng phụ, máy khách nên gắn một định danh duy nhất cho **thao tác logic**, rồi giữ nguyên định danh đó khi retry. Máy chủ lưu trạng thái và kết quả gắn với định danh để nhận ra yêu cầu lặp.

Quy trình đề xuất:

1. Máy khách tạo `request_id` khi bắt đầu một thao tác mới.
2. Máy khách gửi yêu cầu có `request_id` qua TCP.
3. Nếu nhận phản hồi cuối, máy khách xử lý kết quả theo trạng thái được trả về.
4. Nếu kết nối đứt hoặc timeout trước phản hồi cuối, máy khách coi kết quả là chưa xác định.
5. Máy khách truy vấn trạng thái bằng `request_id`, hoặc gửi lại cùng yêu cầu với cùng `request_id` theo hợp đồng API.
6. Máy chủ kiểm tra định danh. Nếu đã xử lý, máy chủ trả lại kết quả đã lưu; nếu chưa, máy chủ thực hiện và ghi nhận kết quả nhất quán với thay đổi nghiệp vụ.

Ví dụ yêu cầu:

```json
{
  "request_id": "order-7f31",
  "operation": "create_order",
  "payload": {
    "product_id": "P17",
    "quantity": 2
  }
}
```

Phản hồi cuối:

```json
{
  "request_id": "order-7f31",
  "status": "committed",
  "order_id": "O9001"
}
```

Nếu máy khách gửi lại `order-7f31`, máy chủ có thể trả lại `O9001` mà không tạo đơn hàng thứ hai. Để làm được điều đó, bản ghi idempotency và thay đổi nghiệp vụ cần được lưu nhất quán, thường trong cùng transaction nếu chúng nằm trong cùng cơ sở dữ liệu. Nếu hai hệ thống khác nhau tham gia thao tác, cần thiết kế workflow, transactional outbox hoặc cơ chế bù trừ phù hợp.

Idempotency giúp nhiều lần gửi cùng thao tác logic tạo ra một kết quả nghiệp vụ tương đương. Nó không tự bảo đảm mọi thành phần của hệ thống chỉ chạy một lần. Cần quy định thời gian lưu key, phạm vi duy nhất, cách xử lý hai request đồng thời và hành vi khi cùng key nhưng payload khác nhau.

## 9. Vì sao không thể chỉ dựa vào TCP để có “exactly once”?

TCP cung cấp truyền byte tin cậy trong kết nối, nhưng không quản lý danh tính của thao tác nghiệp vụ qua các kết nối. Khi phản hồi bị mất, máy khách không thể biết liệu máy chủ chưa nhận, đang xử lý, đã commit hay đã gửi phản hồi mà phản hồi bị mất.

Các chính sách retry ở tầng ứng dụng thường tạo ra những lựa chọn sau:

| Chính sách | Hành vi | Rủi ro |
|---|---|---|
| Không retry sau timeout | Tránh gửi lại thao tác | Có thể bỏ sót thao tác chưa được thực hiện dù máy khách không biết kết quả |
| Retry như yêu cầu mới | Gửi lại với định danh mới | Có thể thực hiện tác dụng phụ hai lần |
| Retry cùng idempotency key | Máy chủ nhận diện thao tác lặp và trả kết quả cũ hoặc trạng thái hiện tại | Cần lưu key và kết quả một cách nhất quán |
| Tra cứu trạng thái trước khi retry | Hỏi máy chủ về kết quả đã biết | Cần API tra cứu và dữ liệu trạng thái đủ tin cậy |

“Exactly once” ở mức hiệu ứng nghiệp vụ thường được xây dựng bằng transaction, deduplication và idempotency ở tầng ứng dụng. TCP đơn thuần không thể cung cấp bảo đảm này qua sự cố và reconnect.

## 10. TCP và UDP khi đường truyền bị gián đoạn

TCP tự quản lý ACK, thứ tự và retransmission trong một kết nối. UDP gửi datagram độc lập, không có ACK hoặc retransmission tích hợp. Khi datagram UDP bị mất, ứng dụng không tự động biết datagram đã mất trừ khi giao thức ứng dụng bổ sung phản hồi, timeout hoặc số thứ tự.

| Khía cạnh khi mất kết nối hoặc mất gói | TCP | UDP |
|---|---|---|
| Phát hiện mất dữ liệu | Sequence number, ACK và timeout trong kết nối | Ứng dụng cần cơ chế riêng nếu cần phát hiện |
| Truyền lại | TCP tự truyền lại byte trong kết nối còn hoạt động | Ứng dụng hoặc giao thức phía trên tự quyết định gửi lại datagram |
| Thứ tự | TCP cung cấp luồng byte có thứ tự | Datagram có thể đến sai thứ tự |
| Khi đường truyền đứt | Kết nối có thể timeout hoặc thất bại; không tự nối tiếp qua kết nối mới | Datagrams không có trạng thái kết nối TCP để tiếp tục; ứng dụng quyết định xử lý |
| Trạng thái nghiệp vụ | Phải được xác nhận ở tầng ứng dụng | Cũng phải được xác nhận ở tầng ứng dụng nếu nghiệp vụ cần |

UDP không tự động nhanh hoặc đáng tin cậy hơn TCP. Một ứng dụng UDP có thể xây dựng retry, sequence number và xác nhận nghiệp vụ riêng, nhưng phải tự giải quyết các vấn đề như dữ liệu trùng, thứ tự, timeout và điều khiển tắc nghẽn.

## 11. Thiết kế ứng dụng để phục hồi khi kết nối đứt

Một giao thức ứng dụng bền vững nên xác định rõ:

- **Framing:** cách xác định ranh giới thông điệp trong luồng byte TCP, ví dụ độ dài tiền tố hoặc delimiter.
- **Request ID:** mã định danh cho mỗi thao tác logic, duy trì qua lần kết nối lại.
- **Trạng thái yêu cầu:** phân biệt `received`, `accepted`, `processing`, `committed`, `failed` và trạng thái chưa xác định.
- **Deadline:** giới hạn thời gian chờ ở tầng ứng dụng, tách khỏi RTO và keepalive của TCP.
- **Retry policy:** quy định thao tác nào được retry, dùng cùng ID hay không và số lần thử tối đa.
- **Deduplication:** máy chủ phát hiện yêu cầu lặp và không thực hiện lại tác dụng phụ đã hoàn tất.
- **Status query:** cho phép máy khách tra cứu kết quả khi phản hồi cuối bị mất.
- **Resume protocol:** với truyền dữ liệu lớn, trao đổi offset hoặc checkpoint ở tầng ứng dụng để tiếp tục sau reconnect.

Khi reconnect, ứng dụng cần thiết lập kết nối TCP mới, xác thực lại nếu cần và tiếp tục theo trạng thái nghiệp vụ đã lưu. Không nên coi việc bắt tay TCP thành công là bằng chứng rằng yêu cầu cũ đã được phục hồi.

## 12. Chẩn đoán sự cố bằng Wireshark và log

### Wireshark

Các bộ lọc sau giúp tìm dấu hiệu retransmission, reset và đóng kết nối:

```text
tcp.analysis.retransmission
tcp.analysis.lost_segment
tcp.flags.reset == 1
tcp.flags.fin == 1
tcp.flags.ack == 1
```

Khi xem packet, đối chiếu địa chỉ/cổng hai đầu, sequence number, acknowledgment number, TCP payload length, flags và timestamp. Nếu thấy retransmission, hãy xác định dữ liệu nào chưa được xác nhận và kết nối có tiếp tục được hay đã kết thúc. Nếu thấy RST, kiểm tra packet trước đó và trạng thái socket ở cả hai đầu.

Một bản capture một phía không luôn cho biết gói đã mất ở đâu. Có thể segment đã đến máy chủ nhưng ACK bị mất trên đường về; hoặc ACK đã đến nhưng phản hồi ứng dụng chưa được gửi. Khi có thể, thu packet ở cả máy khách và máy chủ rồi ghép với log có `request_id`.

### Linux

```bash
# Xem các kết nối TCP và trạng thái
ss -tan

# Xem thông tin TCP chi tiết, bao gồm timer và bộ đếm khi có hỗ trợ
ss -ti

# Thu packet TCP để phân tích
sudo tcpdump -ni eth0 -s 0 -w connection-failure.pcap 'tcp'
```

### Windows

```powershell
# Xem kết nối TCP và trạng thái
Get-NetTCPConnection

# Xem các kết nối đang chờ phản hồi hoặc đã reset/đóng theo trạng thái quan sát
Get-NetTCPConnection -State SynSent
Get-NetTCPConnection -State Established
```

Các lệnh cho biết trạng thái tại thời điểm truy vấn. Để xác định kết quả nghiệp vụ, cần đối chiếu log máy chủ, bản ghi request ID và trạng thái lưu trữ; bảng trạng thái TCP không chứa thông tin transaction của ứng dụng.

## 13. Quy trình xử lý khi kết nối đứt giữa yêu cầu

Khi máy khách timeout hoặc nhận lỗi kết nối sau khi gửi một yêu cầu, thực hiện theo trình tự:

1. **Xác định thao tác:** lấy `request_id`, loại thao tác và thời điểm gửi.
2. **Xác định mức vận chuyển:** kiểm tra `send()` trả về bao nhiêu byte, TCP ACK đã xác nhận đến đâu và kết nối kết thúc bằng FIN, RST hay timeout.
3. **Không suy đoán kết quả nghiệp vụ từ ACK:** ghi nhận kết quả là chưa xác định nếu chưa có phản hồi ứng dụng cuối.
4. **Tra cứu trạng thái:** hỏi máy chủ bằng `request_id` nếu API hỗ trợ.
5. **Retry có kiểm soát:** nếu cần gửi lại, giữ nguyên idempotency key và tuân thủ deadline/backoff của API.
6. **Đối chiếu máy chủ:** kiểm tra log tiếp nhận, xử lý, commit và gửi phản hồi.
7. **Đóng hoặc tái tạo kết nối:** tạo kết nối TCP mới sau khi kết nối cũ không thể tiếp tục; dùng giao thức ứng dụng để tiếp tục công việc dang dở.

Không retry một thao tác có tác dụng phụ bằng ID mới chỉ vì máy khách không nhận được phản hồi. Hãy xác định xem API có bảo đảm idempotency hay cung cấp cách tra cứu trạng thái trước khi quyết định.

## 14. Tự kiểm tra

1. **Máy khách gọi `sendall()` thành công rồi kết nối đứt.** Có thể kết luận API đã chấp nhận buffer để gửi; chưa thể kết luận máy chủ đã nhận hoặc xử lý toàn bộ yêu cầu.
2. **Máy khách không thấy TCP ACK.** Segment có thể bị mất, ACK có thể bị mất hoặc capture có thể không quan sát được chiều phản hồi. Không thể kết luận chắc máy chủ chưa nhận dữ liệu.
3. **Máy khách nhận TCP ACK nhưng không có phản hồi ứng dụng.** TCP phía máy chủ đã xác nhận byte; trạng thái nghiệp vụ vẫn chưa biết.
4. **Máy chủ commit đơn hàng nhưng kết nối đứt trước khi phản hồi đến máy khách.** Máy khách cần tra cứu hoặc retry cùng idempotency key để tránh tạo đơn hàng trùng.
5. **Máy khách reconnect thành công.** Kết nối TCP mới không tự tiếp tục sequence space hay khôi phục yêu cầu cũ; ứng dụng phải dùng request ID hoặc checkpoint.
6. **Một ứng dụng UDP cần phục hồi datagram bị mất.** Nó phải tự định nghĩa ACK, timeout, retry và cách loại bỏ datagram trùng nếu yêu cầu nghiệp vụ cần các bảo đảm đó.

Khi kết nối bị đứt, hãy tách rõ điều TCP đã xác nhận, điều ứng dụng đã tiếp nhận và điều nghiệp vụ đã hoàn tất. TCP giúp truyền byte tin cậy trong một kết nối còn hoạt động; request ID, idempotency, truy vấn trạng thái và checkpoint mới giúp ứng dụng phục hồi an toàn qua lần kết nối mới.
