# Giao tiếp luồng byte và giao tiếp bằng bản tin

## 1. Hai cách nhìn về dữ liệu khi giao tiếp

Khi hai thành phần trao đổi dữ liệu, chúng có thể nhìn dữ liệu như một **luồng byte liên tục (byte stream)** hoặc một chuỗi **bản tin riêng biệt (messages)**. Hai cách nhìn này ảnh hưởng tới cách gửi, nhận, xác định ranh giới dữ liệu, xử lý lỗi và điều phối nhiều công việc đồng thời.

Với byte stream, bên gửi đưa các byte vào một luồng có thứ tự. Bên nhận đọc được một số byte bất kỳ đang sẵn sàng; một lần đọc không nhất thiết tương ứng với một lần ghi ở phía gửi. Nếu ứng dụng cần phân biệt từng request hoặc record, nó phải định nghĩa framing để tìm ranh giới bản tin trong luồng.

Với message-oriented communication, mỗi lần gửi tạo một đơn vị bản tin có ranh giới riêng theo semantics của transport hoặc API. Bên nhận lấy từng message; ranh giới message được bảo toàn ở tầng đó. Tuy vậy, điều này không tự bảo đảm message được giao, được xử lý đúng một lần hoặc được lưu bền vững.

Bài học thuộc chương **Mạng** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là phân biệt stream với message semantics, hiểu TCP byte stream, UDP datagram, message queue, framing, partial read/write và những đánh đổi khi thiết kế protocol.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Byte stream** | Chuỗi byte có thứ tự, không mang ranh giới record ở mức đọc/ghi |
| **Message** | Đơn vị dữ liệu riêng biệt theo semantics của protocol hoặc API |
| **Datagram** | Đơn vị gói dữ liệu độc lập, thường được gửi/nhận như một message |
| **Framing** | Quy tắc mã hóa ranh giới và kích thước message trong một byte stream |
| **Partial read/write** | Một thao tác đọc/ghi chỉ xử lý một phần số byte được yêu cầu |
| **Transport** | Tầng chuyển dữ liệu giữa các endpoint, ví dụ TCP hoặc UDP |
| **Application protocol** | Quy tắc nghiệp vụ về message, field, request, response và lỗi |
| **Message broker** | Hệ thống trung gian nhận, lưu, phân phối message cho consumer |
| **Backpressure** | Cơ chế giới hạn lượng dữ liệu/công việc upstream gửi khi downstream không theo kịp |

**TCP là byte stream, không phải message transport.** Nếu ứng dụng gửi hai lần `write`, bên nhận có thể đọc thành một lần, nhiều lần hoặc từng phần. Muốn khôi phục message, protocol ứng dụng phải định nghĩa framing.

## 2. Byte stream: dữ liệu là một chuỗi byte liên tục

### 2.1. Không có ranh giới record tự nhiên

Giả sử sender gọi:

~~~text
write("HELLO")
write("WORLD")
~~~

Ở phía nhận, các lần `read` có thể trả:

~~~text
read() → "HELLOWORLD"
~~~

hoặc:

~~~text
read() → "HEL"
read() → "LOWO"
read() → "RLD"
~~~

hoặc một cách chia khác. Các byte vẫn giữ thứ tự trong stream, nhưng ranh giới lời gọi `write` của sender không được bảo toàn thành ranh giới `read` ở receiver.

### 2.2. Vì sao hệ thống không giữ ranh giới write?

Transport có thể chia dữ liệu thành segment, gom nhiều lần ghi, buffer tại runtime/kernel, điều chỉnh theo congestion và flow control, hoặc nhận dữ liệu theo kích thước khác với lần gửi. Một lần ghi của ứng dụng không phải một packet mạng cố định.

Vì vậy:

- Không giả định một `read` trả đủ một request.
- Không giả định một `read` chỉ trả một request.
- Không dùng kích thước buffer nhận làm ranh giới message.
- Không dùng thời điểm một lần `write` kết thúc làm dấu phân cách cho peer.

### 2.3. Stream có thứ tự nhưng không tự biết cấu trúc

Một byte stream có thể truyền nội dung văn bản, binary payload, nhiều request nối tiếp hoặc dữ liệu media. Transport chỉ cung cấp chuỗi byte theo semantics của nó; ứng dụng phải biết byte nào là header, payload, delimiter hoặc kết thúc phiên.

## 3. Message-oriented communication: dữ liệu có ranh giới riêng

### 3.1. Mỗi lần nhận trả về một đơn vị message

Trong message-oriented API, receiver nhận một message riêng biệt thay vì đọc một đoạn tùy ý từ chuỗi byte liên tục. Ví dụ:

~~~text
send_message("HELLO")
send_message("WORLD")

receive_message() → "HELLO"
receive_message() → "WORLD"
~~~

Đây là mô hình khái niệm. API có thể trả thêm metadata như sender address, flags, message size hoặc trạng thái truncation.

### 3.2. Ranh giới message không đồng nghĩa bảo đảm giao hàng

Một datagram có thể giữ ranh giới message nhưng vẫn bị mất, đến trễ hoặc sai thứ tự. Một message broker có thể lưu message và retry theo cấu hình nhưng vẫn có thể giao trùng. Vì vậy cần tách:

- **Message boundary:** nơi một message bắt đầu và kết thúc.
- **Delivery guarantee:** message có được giao hay không.
- **Ordering guarantee:** message được quan sát theo thứ tự nào.
- **Processing guarantee:** consumer đã xử lý tới mốc nào.
- **Durability:** message có còn sau sự cố theo contract hay không.

### 3.3. Message có thể chứa payload lớn

Một message vẫn có thể lớn hơn buffer nhận hoặc giới hạn transport. Message-oriented không có nghĩa kích thước không giới hạn; API có thể từ chối, báo kích thước cần thiết hoặc cắt phần dư nếu receiver buffer quá nhỏ.

## 4. So sánh byte stream và message

| Tiêu chí | Byte stream | Message-oriented |
|---|---|---|
| Ranh giới dữ liệu | Ứng dụng phải xác định bằng framing | Được giữ ở tầng message API/transport |
| Đọc dữ liệu | Có thể trả bất kỳ số byte hiện có | Thường trả một message hoặc báo trạng thái message |
| Kích thước | Luồng liên tục; message do ứng dụng định nghĩa | Mỗi message có giới hạn theo transport/API |
| Thứ tự | Có thể có bảo đảm thứ tự byte, tùy transport | Tùy protocol; datagram thường không bảo đảm thứ tự |
| Delivery | Tùy transport | Tùy transport/broker; boundary không đảm bảo delivery |
| Buffering | Có buffer stream và framing state | Có buffer theo message/queue |
| Phù hợp | Kết nối liên tục, stream dữ liệu, protocol tự định nghĩa frame | Datagram, command/event, message queue |
| Trách nhiệm ứng dụng | Parse và tái tạo frame | Parse nội dung từng message và xử lý delivery semantics |

Không có mô hình nào tốt hơn trong mọi tình huống. Lựa chọn phụ thuộc cách dữ liệu được tạo, giới hạn kích thước, độ tin cậy, thứ tự và khả năng kiểm soát protocol.

## 5. TCP: byte stream có kết nối

### 5.1. TCP cung cấp gì?

TCP cung cấp một luồng byte hai chiều giữa hai endpoint sau khi kết nối được thiết lập. Trong điều kiện kết nối còn hoạt động và lỗi được xử lý theo protocol, TCP cung cấp:

- Byte được chuyển theo thứ tự trong mỗi chiều stream.
- Retransmission để khắc phục mất segment.
- Phát hiện lỗi truyền ở mức transport.
- Flow control để tránh gửi vượt khả năng nhận của peer.
- Congestion control để điều chỉnh tải lên mạng.

TCP không cung cấp ranh giới message cho ứng dụng. Ứng dụng cần framing để xác định một request/response hoặc record kết thúc ở đâu.

### 5.2. Một kết nối TCP là hai luồng byte

TCP full-duplex cho phép hai phía gửi và nhận đồng thời. Dữ liệu chiều A→B và B→A có thứ tự riêng; không có một thứ tự toàn cục duy nhất giữa hai chiều.

~~~mermaid
flowchart LR
    A["Endpoint A"] -->|"Byte stream A → B"| B["Endpoint B"]
    B -->|"Byte stream B → A"| A
~~~

### 5.3. TCP segment không phải application message

TCP chia byte stream thành segment để truyền qua mạng. Một application message có thể trải qua nhiều TCP segment; một segment có thể chứa byte thuộc nhiều message. Segment boundary không phải message boundary.

Tương tự, Ethernet frame, IP packet, TLS record và HTTP request cũng thuộc những tầng khác nhau. Không nên lấy ranh giới của một tầng làm ranh giới của tầng khác nếu protocol không định nghĩa quan hệ đó.

## 6. UDP: datagram giữ ranh giới message

### 6.1. Datagram semantics

UDP cung cấp mô hình datagram: mỗi lần gửi tạo một datagram riêng; phía nhận lấy một datagram tại một lần receive theo API. Datagram có ranh giới riêng, khác với TCP stream.

UDP không tự cung cấp:

- Bảo đảm giao hàng.
- Retransmission khi mất datagram.
- Thứ tự đến.
- Loại bỏ mọi duplicate ở tầng ứng dụng.
- Điều khiển luồng ứng dụng theo nhu cầu consumer.

Ứng dụng cần tự thiết kế timeout, retry, sequence number, deduplication hoặc congestion response nếu workload yêu cầu.

### 6.2. Datagram có thể bị mất hoặc đến không đúng thứ tự

Nếu sender gửi D1 rồi D2, receiver có thể nhận D2 trước D1, chỉ nhận một trong hai hoặc không nhận cả hai. Ranh giới message được giữ cho datagram đã nhận, nhưng delivery và ordering không được bảo đảm như TCP.

### 6.3. Buffer nhận quá nhỏ

Nếu datagram lớn hơn buffer mà receiver cung cấp, một số API có thể cắt phần dữ liệu dư và báo cờ truncation hoặc kích thước cần thiết. Phần bị cắt thường không thể lấy lại bằng lần receive kế tiếp như phần còn lại của stream. Receiver cần chọn buffer và giới hạn datagram phù hợp.

### 6.4. Giới hạn kích thước và fragmentation

Datagram quá lớn có thể bị IP fragmentation hoặc không truyền được qua path có MTU thấp. Fragmentation làm tăng rủi ro mất toàn bộ datagram nếu một fragment bị mất. Nhiều ứng dụng chọn payload nhỏ hơn path MTU dự kiến hoặc dùng cơ chế phân mảnh/reassembly ở tầng ứng dụng với giới hạn rõ ràng.

## 7. Message queue và broker

Message queue là abstraction ở tầng ứng dụng hoặc middleware. Producer gửi một message tới queue/broker; broker có thể lưu, định tuyến và phân phối message cho consumer.

~~~mermaid
flowchart LR
    P1["Producer A"] --> Q["Message broker / queue"]
    P2["Producer B"] --> Q
    Q --> C1["Consumer 1"]
    Q --> C2["Consumer 2"]
~~~

Message broker có thể cung cấp các tính năng mà TCP/UDP không tự có:

- Lưu message trong queue.
- Acknowledgement từ consumer.
- Retry hoặc redelivery.
- Dead-letter queue.
- Routing theo topic/key.
- Consumer group và phân phối tải.
- Persistence/replication theo cấu hình.

Những tính năng này tùy broker và cấu hình. Một queue trong bộ nhớ có thể mất message khi process dừng; một broker durable có thể vẫn có mức replication/commit khác nhau.

### 7.1. Message boundary không đồng nghĩa exactly-once

Broker có thể giao message ít nhất một lần (at-least-once), dẫn tới consumer nhận lại message nếu ACK bị mất hoặc consumer crash sau xử lý nhưng trước ACK. Consumer thường cần idempotency key hoặc deduplication.

Exactly-once thường chỉ có ý nghĩa trong một phạm vi cụ thể, ví dụ atomic consume-process-commit trong cùng transaction hoặc một pipeline được hỗ trợ. Không suy ra exactly-once chỉ vì API nhận một message mỗi lần.

### 7.2. Queue semantics khác datagram semantics

UDP datagram thường được chuyển trực tiếp giữa endpoint và không có broker lưu trữ. Message queue có thể giữ message qua thời gian consumer offline và điều phối retry/ack. Cả hai đều có ranh giới message nhưng delivery model khác nhau.

## 8. Framing: tạo ranh giới message trên byte stream

Khi dùng TCP hoặc stream IPC, ứng dụng cần framing để biết một message kết thúc ở đâu.

### 8.1. Fixed-length framing

Mọi message có cùng kích thước. Receiver đọc đúng số byte quy định cho mỗi record:

~~~text
Message size = 16 bytes

Stream:
| 16-byte message A | 16-byte message B | 16-byte message C |
~~~

Ưu điểm là parse đơn giản. Hạn chế là lãng phí nếu payload có kích thước thay đổi hoặc cần versioning linh hoạt.

### 8.2. Delimiter-based framing

Message kết thúc bằng delimiter, ví dụ newline:

~~~text
{"type":"ping"}\n
{"type":"status"}\n
{"type":"close"}\n
~~~

Receiver đọc tới delimiter rồi parse một record. Nếu payload có thể chứa delimiter, protocol phải định nghĩa escaping, quoting hoặc encoding sao cho delimiter trong nội dung không bị hiểu nhầm là ranh giới.

### 8.3. Length-prefix framing

Header cho biết payload dài bao nhiêu:

~~~text
+-------------------+----------------------+
| Length: 4 bytes   | Payload: N bytes     |
+-------------------+----------------------+
~~~

Ví dụ, header ghi số byte payload theo network byte order. Receiver đọc đủ header, parse N, kiểm tra giới hạn, rồi đọc đủ N byte trước khi chuyển frame cho parser nghiệp vụ.

### 8.4. Self-describing hoặc TLV framing

Một số protocol dùng type-length-value (TLV), field tags hoặc cấu trúc self-describing. Receiver đọc type và length để biết cách parse phần tiếp theo. Cách này hỗ trợ mở rộng nhưng parser phức tạp hơn và vẫn cần giới hạn độ dài.

### 8.5. So sánh các kiểu framing

| Kiểu | Ưu điểm | Hạn chế |
|---|---|---|
| **Fixed length** | Parse đơn giản, overhead thấp | Kích thước cố định, khó mở rộng |
| **Delimiter** | Dễ đọc/debug, phù hợp text line | Cần escaping và xử lý delimiter trong payload |
| **Length prefix** | Hỗ trợ payload thay đổi, parse chính xác | Cần đọc đủ header và payload; phải giới hạn length |
| **TLV/self-describing** | Có type/version/field mở rộng | Parser và validation phức tạp hơn |

## 9. Đọc đủ một frame: partial read là bình thường

Một lần `read` trên stream có thể trả ít byte hơn số byte cần. Hàm đọc frame phải tích lũy cho tới khi đủ dữ liệu hoặc gặp EOF/lỗi:

~~~text
read_exact(channel, target_length):
    buffer = allocate(target_length)
    offset = 0

    while offset < target_length:
        n = read(channel, buffer[offset:])
        if n == EOF:
            report_incomplete_frame()
        if n == WOULD_BLOCK:
            wait_until_readable(channel)
            continue
        if n > 0:
            offset += n

    return buffer
~~~

Đây là giả mã. API thực tế có thể dùng async operation, cancellation token, timeout hoặc trả số byte/exception khác nhau. Nếu EOF xảy ra khi chưa đủ header hoặc payload, đó là frame không hoàn chỉnh; ứng dụng cần coi là kết nối kết thúc bất thường hoặc xử lý theo protocol.

### 9.1. Đọc header rồi đọc payload

Với length-prefix:

1. Đọc đủ header cố định.
2. Parse payload length.
3. Kiểm tra length không vượt giới hạn protocol và tài nguyên.
4. Đọc đủ payload.
5. Chỉ sau đó mới chuyển frame cho tầng nghiệp vụ.

Không cấp phát bộ nhớ theo length chưa được kiểm tra. Một peer có thể gửi length rất lớn để làm cạn bộ nhớ.

### 9.2. Một lần read có thể chứa nhiều frame

Nếu buffer nhận chứa byte của ba frame, parser cần tách cả ba frame, giữ phần frame chưa hoàn chỉnh nếu còn thiếu byte và tiếp tục parse khi có dữ liệu mới. Không được giả định mỗi read tương ứng một frame.

## 10. Ghi đủ một frame: partial write và serialization

Một lần write có thể chỉ gửi một phần byte. Sender cần lặp cho tới khi toàn bộ frame được chấp nhận hoặc có lỗi:

~~~text
write_all(channel, frame):
    offset = 0
    while offset < frame.length:
        n = write(channel, frame[offset:])
        if n == WOULD_BLOCK:
            wait_until_writable(channel)
            continue
        if n <= 0:
            fail_or_close_connection()
        offset += n
~~~

Đây là giả mã cho stream. Cần xử lý interrupted, cancellation, timeout, channel close và API-specific error.

### 10.1. Nhiều writer trên cùng stream

Nếu nhiều thread cùng ghi vào một TCP stream, byte của các frame có thể bị xen kẽ nếu việc ghi frame gồm nhiều thao tác hoặc API không bảo đảm serialize toàn bộ record. Ví dụ:

~~~text
Thread A: header A ---- payload A
Thread B: header B ---- payload B

Possible stream:
header A | header B | payload A | payload B
~~~

Receiver có thể không parse được vì framing bị phá vỡ. Một giải pháp là dùng một writer task/thread duy nhất nhận frame từ queue và ghi tuần tự. Hoặc dùng lock quanh toàn bộ frame, với lưu ý không giữ lock trong lúc chờ I/O quá lâu nếu thiết kế có thể tránh.

### 10.2. Serialize theo frame, không chỉ theo từng write

Nếu một frame được tạo từ header và payload riêng, cần bảo đảm hai phần được ghi theo một thứ tự không bị writer khác chen vào. Atomicity của một system call không tự bảo vệ chuỗi nhiều system call.

## 11. EOF, kết thúc message và đóng kết nối

Trong byte stream, EOF thường biểu thị phía gửi đã kết thúc luồng byte theo hướng đó hoặc kết nối đã đóng. Nó không phải một delimiter message tùy ý, trừ khi protocol định nghĩa rằng đóng stream là kết thúc một phiên duy nhất.

Các khái niệm cần phân biệt:

- **Message end:** ranh giới của một frame/message.
- **End-of-stream (EOF):** không còn byte nào sẽ được gửi tiếp trên hướng stream đó.
- **Half-close:** một phía ngừng gửi nhưng vẫn có thể nhận.
- **Connection close:** kết thúc kết nối theo transport/API.
- **Application shutdown message:** message nghiệp vụ yêu cầu kết thúc phiên.

Với TCP, half-close cho phép một phía báo hết dữ liệu gửi nhưng vẫn nhận response. Với protocol nhiều request trên một kết nối, EOF thường kết thúc cả stream chứ không phải kết thúc từng request.

Trong message-oriented API, message rỗng có thể là một message hợp lệ; không nên dùng payload length bằng 0 làm dấu kết thúc nếu protocol chưa quy định rõ.

## 12. Thứ tự, độ tin cậy và xử lý trùng

### 12.1. TCP ordering

TCP giao byte theo thứ tự trong một kết nối. Nếu một segment bị mất, TCP có thể phải chờ retransmission trước khi ứng dụng đọc được các byte phía sau trong stream. Đây là một dạng head-of-line blocking ở tầng TCP.

### 12.2. UDP ordering và reliability

UDP không bảo đảm datagram đến theo thứ tự gửi hoặc được giao. Nếu ứng dụng cần thứ tự, nó có thể thêm sequence number và reorder buffer; nếu cần reliability, nó cần ACK/retry/timeout và chính sách chống duplicate.

### 12.3. Message broker ordering

Broker có thể bảo đảm thứ tự trong một queue, partition hoặc key, nhưng không nhất thiết bảo đảm thứ tự toàn cục giữa nhiều partition/consumer. Cần xem semantics cụ thể của broker và cách consumer xử lý đồng thời.

### 12.4. Delivery semantics

| Semantics | Ý nghĩa |
|---|---|
| **At-most-once** | Message không được giao lại; có thể mất |
| **At-least-once** | Message được retry để tăng khả năng xử lý; có thể giao trùng |
| **Effectively-once** | Dùng idempotency/deduplication để hiệu ứng nghiệp vụ chỉ xảy ra một lần trong phạm vi xác định |
| **Exactly-once** | Bảo đảm trong phạm vi protocol/transaction được định nghĩa; không phải thuộc tính mặc định của message boundary |

## 13. Flow control, congestion control và backpressure

Stream và message system đều cần tránh producer làm consumer quá tải, nhưng cơ chế có thể khác nhau.

- **TCP flow control:** receiver quảng bá receive window để sender không vượt khả năng buffer nhận của peer.
- **TCP congestion control:** sender điều chỉnh tốc độ theo tình trạng tắc nghẽn mạng.
- **Application backpressure:** ứng dụng giới hạn số request/message đang chờ hoặc đang xử lý.
- **Broker prefetch/credit:** consumer chỉ nhận một lượng message tối đa trước khi ACK hoặc trả credit.

~~~mermaid
flowchart TD
    P["Producer / sender"] --> Q["Application queue"]
    Q --> T["Transport"]
    T --> R["Receiver / consumer"]
    R -. "flow control / demand" .-> T
    R -. "application backpressure" .-> Q
    Q -. "admission / rate limit" .-> P
~~~

TCP flow control không bảo vệ queue nghiệp vụ ở phía receiver. Kernel có thể nhận byte vào socket buffer trong khi application worker chưa xử lý kịp. Vì vậy cần bounded queue và giới hạn in-flight work ở tầng ứng dụng.

## 14. Multiplexing nhiều message trên một kết nối

Một kết nối byte stream có thể mang nhiều loại request hoặc nhiều logical channel. Protocol cần cách phân biệt chúng:

- Length prefix để xác định kích thước frame.
- Stream/request ID để ghép response với request.
- Type field để phân biệt message kind.
- Sequence number để kiểm tra thứ tự hoặc phát hiện thiếu frame.
- Version/flags để mở rộng protocol.

~~~text
Frame:
+----------+----------+----------+----------------+
| Length   | Type     | StreamID | Payload        |
+----------+----------+----------+----------------+
~~~ 

Multiplexing giúp dùng lại một kết nối, giảm chi phí thiết lập connection. Nhưng nếu nhiều logical stream cùng đi qua một TCP connection, mất một TCP segment có thể trì hoãn byte của mọi logical stream phía sau do TCP ordering. Protocol có thể giải quyết một số vấn đề ở tầng ứng dụng, nhưng không loại bỏ head-of-line blocking của TCP transport.

## 15. Serialization, encoding và versioning

Message cần được biểu diễn thành byte để truyền. **Serialization** chuyển cấu trúc dữ liệu thành định dạng wire; **deserialization** parse byte thành cấu trúc ở phía nhận.

Các quyết định cần xác định:

- Encoding văn bản (ví dụ UTF-8).
- Byte order cho số nhiều byte.
- Signed/unsigned và độ rộng field.
- Length và maximum payload.
- Version/schema evolution.
- Optional field và giá trị mặc định.
- Compression và cách xác định độ dài trước/sau nén.
- Checksum hoặc authentication tag nếu cần.

Không nên gửi trực tiếp layout bộ nhớ của struct/object nội bộ trừ khi protocol quy định ABI, alignment, endianness và version một cách rõ ràng. Wire format nên được định nghĩa độc lập với cách runtime lưu object trong RAM.

### 15.1. Deserialize dữ liệu không tin cậy

Receiver phải coi payload là dữ liệu không tin cậy:

- Kiểm tra length trước cấp phát.
- Giới hạn độ sâu và số field.
- Kiểm tra type/tag và version.
- Từ chối integer overflow khi tính offset/length.
- Giới hạn chi phí decompression.
- Tránh deserialization có thể khởi tạo class hoặc thực thi hành vi tùy ý từ input.

## 16. Message size, batching và hiệu năng

### 16.1. Message quá nhỏ

Nhiều message rất nhỏ có thể tạo overhead lớn:

- Header/protocol overhead trên mỗi message.
- System call hoặc scheduling nhiều lần.
- Nhiều lần ACK hoặc broker metadata.
- Chi phí allocation và serialization.

Batching nhiều item vào một message có thể tăng throughput, nhưng làm tăng latency chờ batch đầy, memory footprint và phạm vi retry khi lỗi.

### 16.2. Message quá lớn

Message lớn có thể:

- Cần buffer lớn ở sender và receiver.
- Tăng thời gian serialize/deserialize.
- Tăng nguy cơ allocation spike hoặc memory pressure.
- Làm một worker giữ tài nguyên lâu.
- Khó retry hoặc truyền lại một phần.

Có thể chia thành chunk có sequence/offset và checksum, hoặc dùng stream cho payload lớn. Cần định nghĩa resume/reassembly và giới hạn số chunk đang bay.

### 16.3. Batching và flush

Batching giúp gom nhiều message thành một frame hoặc một lần gửi. Nhưng nếu protocol cần latency thấp, chờ batch đủ có thể làm tăng response time. Có thể flush theo size threshold, time threshold hoặc khi có message ưu tiên cao.

## 17. Chọn stream hay message theo workload

| Workload | Lựa chọn thường phù hợp | Lý do và lưu ý |
|---|---|---|
| Truyền file lớn | Byte stream | Xử lý liên tục, có thể resume theo offset nếu protocol hỗ trợ |
| Request/response nhiều lần trên một kết nối | TCP stream + framing | Kết nối ổn định, cần phân biệt từng request/response |
| Telemetry nhỏ, thời gian thực | UDP datagram hoặc message protocol | Boundary rõ, có thể chấp nhận mất một số mẫu; cần kiểm soát MTU |
| Event processing qua broker | Message queue | Có queue, ACK, retry và routing theo contract |
| Audio/video liên tục | Stream hoặc datagram tùy yêu cầu latency/jitter | Cần xử lý timing, buffering và mất gói |
| IPC giữa process trên cùng máy | Stream, datagram hoặc sequenced-packet socket | Chọn theo boundary, ordering và API OS |
| Command cần xác nhận xử lý | Message protocol có application ACK | ACK phải định nghĩa mốc xử lý/commit |
| Payload lớn, nhiều request multiplex | Stream có framing và ID | Cần parser, flow control và xử lý head-of-line |

## 18. Ví dụ: request/response trên TCP stream

Giả sử một client gửi nhiều request trên một kết nối. Protocol dùng header length 4 byte và request ID:

~~~text
Frame:
    length: 4 bytes
    request_id: 8 bytes
    type: 1 byte
    payload: length - header_size bytes
~~~

Client có thể gửi hai frame liên tiếp. Server đọc byte stream, parse đủ header, xác thực length, đọc payload rồi đưa request vào worker queue. Response chứa request ID để client ghép kết quả với request ban đầu.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant W as Worker
    C->>S: Frame(request 101)
    C->>S: Frame(request 102)
    S->>S: Parse stream framing
    S->>W: Dispatch request 101
    S->>W: Dispatch request 102
    W-->>S: Response 102
    W-->>S: Response 101
    S-->>C: Response(request_id 102)
    S-->>C: Response(request_id 101)
~~~

Nếu protocol cho phép xử lý song song, response có thể về khác thứ tự request. Request ID giúp ghép response. Nếu semantics yêu cầu thứ tự, server phải serialize hoặc client phải reorder theo sequence.

## 19. Ví dụ: message queue với acknowledgement

Một consumer nhận message từ broker:

1. Broker giao message có ID.
2. Consumer kiểm tra và xử lý.
3. Consumer commit kết quả hoặc ghi trạng thái idempotency.
4. Consumer gửi ACK.
5. Broker loại message khỏi trạng thái chờ giao lại theo semantics.

Nếu consumer crash sau bước 3 nhưng trước bước 4, broker có thể giao lại message. Vì vậy xử lý cần idempotent hoặc có deduplication. Nếu ACK trước khi commit, message có thể bị mất khỏi queue dù nghiệp vụ chưa hoàn tất.

## 20. Bảo mật và độ bền của parser

Framing là ranh giới tin cậy đầu tiên của một protocol. Lỗi parser có thể làm lệch toàn bộ stream hoặc gây tiêu thụ tài nguyên quá mức.

Các nguyên tắc:

- Đặt maximum frame/message size.
- Kiểm tra length và phép cộng offset để tránh integer overflow.
- Không cấp phát theo length chưa xác thực.
- Đặt timeout cho việc nhận header/payload chưa hoàn chỉnh.
- Giới hạn số frame hoặc request đang chờ parse.
- Kiểm tra delimiter/escaping chính xác.
- Kiểm tra checksum, MAC hoặc chữ ký khi protocol yêu cầu.
- Dùng TLS hoặc kênh bảo mật phù hợp khi cần confidentiality/integrity.
- Không xem TLS record boundary là application message boundary.

Một peer có thể gửi header hợp lệ khai báo payload rất lớn rồi gửi từng byte cực chậm. Nếu server giữ buffer và worker vô hạn, đây có thể là slow-read/slowloris-style resource exhaustion. Cần deadline, quota và giới hạn in-flight.

## 21. Đo lường và chẩn đoán stream/message

| Chỉ số | Ý nghĩa |
|---|---|
| **Bytes sent/received** | Lượng byte qua transport |
| **Messages/frames sent/received** | Số đơn vị logic được gửi/parse |
| **Frame size distribution** | Phân phối kích thước message |
| **Partial read/write count** | Mức độ thao tác không xử lý hết dữ liệu trong một lần |
| **Parse errors/truncated frames** | Lỗi framing hoặc dữ liệu không hoàn chỉnh |
| **Queue depth / in-flight messages** | Lượng message đang chờ hoặc đang xử lý |
| **Queueing and processing latency** | Thời gian chờ và thời gian xử lý riêng |
| **Retransmission/loss** | Chỉ số transport/network nếu có |
| **ACK latency** | Thời gian tới mốc xác nhận |
| **Reconnect and retry rate** | Mức độ gián đoạn và gửi lại |
| **Dropped/rejected messages** | Message bị loại hoặc từ chối |

### 21.1. Một số dấu hiệu

- Server nhận nhiều byte nhưng không tạo được frame: framing sai, thiếu byte hoặc peer gửi không hoàn chỉnh.
- Parse error tăng sau reconnect: parser chưa xử lý đúng trạng thái frame dang dở hoặc protocol version mismatch.
- Queue tăng nhưng bytes nhận ổn định: consumer chậm hoặc message processing bị nghẽn.
- UDP loss tăng khi message lớn: kiểm tra MTU, fragmentation và receive buffer.
- TCP latency tăng dù network throughput cao: kiểm tra retransmission, congestion và head-of-line blocking.
- Message được giao lại: kiểm tra ACK timing, consumer crash và idempotency.

## 22. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Một lần TCP write tương ứng một lần TCP read.” | TCP là byte stream; read có thể trả một phần hoặc nhiều lần write gộp lại. |
| “TCP packet là application message.” | TCP segment và application frame thuộc các tầng khác nhau. |
| “TCP giữ ranh giới message.” | TCP giữ thứ tự byte, ứng dụng phải tự framing. |
| “UDP datagram luôn được giao.” | UDP không bảo đảm delivery, ordering hoặc retransmission. |
| “Message boundary nghĩa exactly-once.” | Boundary chỉ xác định đơn vị; delivery/processing guarantee là vấn đề khác. |
| “Một lần read đủ header thì payload cũng đủ.” | Payload có thể đến qua nhiều lần read. |
| “Một lần write luôn gửi hết frame.” | Stream write có thể partial; cần write-all loop. |
| “Length prefix có thể tin cậy trực tiếp.” | Phải kiểm tra length và giới hạn trước khi cấp phát/đọc payload. |
| “Delimiter không cần escaping.” | Payload có thể chứa delimiter; protocol phải định nghĩa encoding/escaping. |
| “Một message queue luôn durable.” | Durability phụ thuộc broker, storage và cấu hình. |
| “ACK nghĩa message đã commit.” | ACK chỉ xác nhận mốc được protocol định nghĩa. |
| “Nhiều thread có thể ghi cùng stream mà frame luôn nguyên vẹn.” | Cần serialize toàn bộ frame hoặc dùng một writer chuyên trách. |
| “TLS record là message của ứng dụng.” | TLS bảo vệ record ở tầng bảo mật; application framing vẫn riêng. |
| “Flow control của TCP giới hạn queue nghiệp vụ.” | TCP bảo vệ receive buffer; ứng dụng cần backpressure và queue bound riêng. |

## 23. Cách tư duy về byte stream và message

~~~text
          APPLICATION DATA
                 |
          CHỌN SEMANTICS
             /       \
        BYTE STREAM   MESSAGE
            |           |
       DEFINE FRAME   MESSAGE BOUNDARY
            |           |
       READ/WRITE     SEND/RECEIVE
       PARTIAL SAFE   SIZE/TRUNCATION SAFE
            \           /
          DELIVERY / ORDERING
                 |
        ACK / RETRY / IDEMPOTENCY
                 |
       BACKPRESSURE / RESOURCE LIMITS
~~~

Byte stream cung cấp chuỗi byte có thứ tự nhưng ứng dụng phải định nghĩa framing. Message-oriented communication giữ ranh giới message ở tầng tương ứng nhưng không tự bảo đảm delivery, ordering, durability hay xử lý đúng một lần. TCP là stream; UDP là datagram; message broker là abstraction message có thêm semantics riêng theo cấu hình.

Khi thiết kế giao tiếp, hãy xác định **đơn vị dữ liệu logic, cách mã hóa ranh giới, giới hạn kích thước, hành vi partial read/write, thứ tự và độ tin cậy cần có, cách ACK/retry, cũng như backpressure và lifetime của buffer**. Phân biệt đúng stream với message giúp xây protocol có thể parse an toàn, chịu được tải và hoạt động đúng qua nhiều runtime, độc lập với một ngôn ngữ lập trình cụ thể.
