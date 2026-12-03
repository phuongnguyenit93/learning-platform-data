# Bộ đệm gửi nhận và đọc ghi không đầy đủ

## 1. Vì sao gửi và nhận dữ liệu qua mạng cần xử lý nhiều lần?

Khi một chương trình gửi dữ liệu qua socket, lời gọi gửi thường không có nghĩa toàn bộ nội dung đã được chuyển tới máy bên kia. Hệ điều hành có thể chỉ nhận một phần dữ liệu vào bộ đệm gửi; phần còn lại cần được gửi trong những lần tiếp theo. Ở chiều nhận, một lời gọi đọc có thể trả về ít byte hơn số byte chương trình yêu cầu vì hiện tại chỉ có từng đó dữ liệu sẵn sàng.

Hiện tượng này thường được gọi là **partial write** và **partial read**. Đây là hành vi bình thường của API mạng, đặc biệt với TCP, socket non-blocking, tải lớn hoặc khi bộ đệm có giới hạn.

Một chương trình mạng đúng cần quản lý:

- Vị trí hiện tại trong buffer gửi và số byte còn chưa gửi.
- Số byte đã nhận và số byte còn cần để tạo thành một thông điệp hoàn chỉnh.
- Ranh giới thông điệp ở tầng ứng dụng.
- Trạng thái socket, timeout, cancellation và lỗi.
- Áp lực ngược (backpressure) khi bên nhận hoặc mạng xử lý chậm.

Bài thuộc chương **Mạng** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho socket, dịch vụ, worker, event loop, thư viện I/O và giao thức mạng; chi tiết API phụ thuộc hệ điều hành và transport.

Sau bài này, người học có thể phân biệt TCP stream với UDP datagram, giải thích partial read/write, xây dựng vòng lặp gửi/nhận đúng, xử lý framing, EOF và lỗi, quản lý buffer lifetime, áp dụng non-blocking I/O và backpressure, cũng như hiểu các giới hạn khi dùng TLS hoặc thao tác bất đồng bộ.

## 2. Các lớp bộ đệm trong đường truyền mạng

Dữ liệu thường đi qua nhiều lớp trước khi tới ứng dụng ở đầu kia:

1. Buffer do ứng dụng tạo và quản lý.
2. Buffer của thư viện hoặc runtime, nếu API có buffering.
3. Buffer gửi của socket trong kernel.
4. Hàng đợi của network stack và thiết bị mạng.
5. Mạng truyền dữ liệu.
6. Buffer nhận của kernel phía bên kia.
7. Buffer của runtime/thư viện nhận.
8. Buffer do ứng dụng nhận quản lý.

~~~mermaid
flowchart LR
    A["Ứng dụng gửi<br/>send buffer"]
    B["Runtime / thư viện"]
    C["Socket send buffer"]
    D["Network stack / NIC"]
    E["Mạng"]
    F["Socket receive buffer"]
    G["Runtime / thư viện"]
    H["Ứng dụng nhận<br/>receive buffer"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

Mỗi lớp có dung lượng và quy tắc riêng. Một lần gửi có thể chỉ chuyển dữ liệu từ buffer ứng dụng sang kernel; kernel tiếp tục xử lý bất đồng bộ sau khi lời gọi đã trả về. Ở chiều nhận, dữ liệu có thể đã đến kernel nhưng ứng dụng chưa được scheduler chạy để đọc.

Vì vậy, cần phân biệt **ứng dụng đã giao dữ liệu cho socket**, **transport đã chuyển dữ liệu**, **peer đã nhận ở tầng transport** và **ứng dụng peer đã xử lý dữ liệu**. Đây là những mốc khác nhau.

## 3. TCP là byte stream, không phải giao thức thông điệp

TCP cung cấp một luồng byte có thứ tự giữa hai đầu kết nối. Nó không giữ ranh giới giữa các lần `send` của bên gửi hoặc các lần `recv` của bên nhận.

Ví dụ, ứng dụng gửi hai lần:

~~~text
send("HELLO")
send("WORLD")
~~~

Bên nhận có thể nhận:

- Một lần đọc trả về `HELLOWORLD`.
- Hai lần đọc lần lượt trả về `HELLO` và `WORLD`.
- Một lần đọc trả về `HEL`, lần tiếp theo trả về `LOWOR`, rồi `LD`.

Tất cả đều phù hợp với TCP stream. TCP bảo đảm thứ tự byte trong luồng, không bảo đảm mỗi lần gửi tương ứng một lần đọc.

~~~mermaid
flowchart TD
    A["Sender: HELLO"]
    B["Sender: WORLD"]
    C["TCP byte stream: HELLOWORLD"]
    D["Receiver read 1: HEL"]
    E["Receiver read 2: LOWOR"]
    F["Receiver read 3: LD"]
    A --> C
    B --> C
    C --> D --> E --> F
~~~

Ứng dụng phải tự định nghĩa **message framing** để biết một thông điệp bắt đầu và kết thúc ở đâu.

## 4. UDP datagram có ranh giới thông điệp

UDP gửi từng datagram độc lập. Một lần nhận thường trả về một datagram, không ghép byte của nhiều datagram thành một stream như TCP. Datagram có thể bị mất, trùng lặp hoặc đến sai thứ tự; UDP không tự cung cấp cơ chế truyền lại và sắp xếp lại như TCP.

Điểm khác biệt:

| Thuộc tính | TCP | UDP |
| --- | --- | --- |
| Mô hình dữ liệu | Byte stream | Datagram/message |
| Ranh giới lần gửi | Không được giữ ở phía nhận | Được giữ theo từng datagram |
| Thứ tự | Có thứ tự byte trong kết nối | Không bảo đảm thứ tự datagram |
| Mất dữ liệu | TCP xử lý truyền lại trong phạm vi kết nối | Ứng dụng/giao thức cao hơn tự xử lý nếu cần |
| Partial read | Có thể đọc ít byte hơn yêu cầu; tiếp tục stream | Buffer nhận quá nhỏ có thể làm datagram bị cắt hoặc báo truncation |
| Kết thúc | FIN/EOF ở một chiều stream | Không có EOF stream; datagram rỗng vẫn hợp lệ |

Với UDP, buffer nhận phải đủ lớn cho kích thước datagram mà ứng dụng chấp nhận. Nếu buffer quá nhỏ, phần còn lại của datagram có thể bị loại bỏ và API có thể cung cấp cờ báo truncation tùy nền tảng.

## 5. Partial write: gửi chưa hết dữ liệu

Một lời gọi `send` hoặc `write` trên socket có thể trả về số byte đã được chấp nhận, nhỏ hơn số byte chương trình yêu cầu gửi.

Ví dụ, buffer có 12.000 byte nhưng lời gọi đầu chỉ gửi được 4.000 byte. Chương trình phải tiếp tục từ offset 4.000; không được gửi lại từ đầu nếu không muốn lặp dữ liệu.

~~~text
offset = 0

while offset < data.length:
    n = send(socket, data[offset:])

    nếu n > 0:
        offset += n
    nếu n là lỗi tạm thời:
        chờ socket writable rồi thử lại
    nếu n là lỗi không thể phục hồi:
        xử lý lỗi và kết thúc
~~~

Đây là mã giả. API thực tế có thể trả exception, error code hoặc trạng thái riêng. Nếu lời gọi bị ngắt bởi signal, một số API báo EINTR; nếu socket non-blocking chưa thể gửi tiếp, thường có trạng thái tương đương EAGAIN/EWOULDBLOCK.

### 5.1. Không gửi lại toàn bộ buffer sau partial write

Giả sử lần đầu gửi 4 KB trong tổng 10 KB. Nếu chương trình gửi lại toàn bộ 10 KB, peer có thể nhận 4 KB đầu hai lần. Với TCP, các byte đã được chấp nhận vẫn nằm trong luồng; gửi lại từ đầu sẽ tạo thêm byte mới chứ không ghi đè byte cũ.

Do đó, phải duy trì offset hoặc queue segment để biết chính xác phần nào đã được API chấp nhận.

### 5.2. Send thành công không có nghĩa peer đã xử lý

Khi `send` trả về số byte dương, điều đó thường chỉ xác nhận một số byte đã được chấp nhận ở tầng socket cục bộ theo semantics API. Nó không chứng minh peer đã đọc, parse, commit hay xử lý dữ liệu.

Ngay cả TCP acknowledgment cũng là xác nhận ở tầng transport, không phải xác nhận nghiệp vụ từ ứng dụng peer. Nếu cần biết peer đã xử lý, giao thức ứng dụng phải có response/acknowledgment riêng.

## 6. Partial read: nhận chưa đủ dữ liệu ứng dụng cần

Lời gọi `recv` trên TCP thường trả về số byte hiện có và không vượt quá dung lượng buffer. Nó không chờ cho đến khi đủ một message trừ khi API hoặc helper được xây dựng rõ để thực hiện việc đó.

Ví dụ, ứng dụng cần đọc 8 byte header nhưng lần đầu chỉ nhận 3 byte. Cần giữ 3 byte đó, đọc tiếp 5 byte còn lại rồi mới parse header.

~~~text
received = 0
while received < required:
    n = recv(socket, buffer[received:required])

    nếu n > 0:
        received += n
    nếu n == 0:
        xử lý EOF / peer đóng chiều gửi
    nếu lỗi tạm thời:
        chờ readable rồi thử lại
    nếu lỗi khác:
        xử lý lỗi
~~~

Với socket non-blocking, `recv` có thể báo chưa có dữ liệu thay vì chờ. Với socket blocking, lời gọi vẫn có thể trả về sớm hơn số byte yêu cầu nếu đã có dữ liệu sẵn hoặc trạng thái kết nối thay đổi.

### 6.1. Đọc đúng N byte là helper ở tầng ứng dụng

Một hàm kiểu `read_exactly(N)` thường là vòng lặp trên nhiều lần đọc. Hàm phải xác định rõ hành vi khi EOF xảy ra trước khi nhận đủ N byte: trả lỗi truncated message, trả số byte đã nhận hay cung cấp kết quả một phần.

Không nên parse cấu trúc yêu cầu đủ N byte nếu mới chỉ có một phần buffer. Hãy kiểm tra chiều dài trước khi đọc field và giữ lại dữ liệu chưa tiêu thụ cho message tiếp theo.

## 7. EOF và đóng kết nối TCP

Với TCP, khi peer đóng chiều gửi một cách có trật tự, phía nhận có thể đọc hết dữ liệu đã được gửi rồi nhận kết quả EOF. Trong nhiều API stream socket, `recv` trả về 0 biểu thị không còn byte nào và peer đã đóng chiều gửi.

TCP hỗ trợ **half-close**: một bên có thể ngừng gửi nhưng vẫn tiếp tục nhận. Vì vậy, EOF ở chiều nhận không nhất thiết có nghĩa socket hai chiều đã hoàn toàn không thể sử dụng.

Phân biệt:

- **EOF trên TCP stream:** peer đã đóng chiều gửi một cách có trật tự.
- **Connection reset/error:** kết nối bị kết thúc bất thường hoặc không thể tiếp tục.
- **UDP datagram rỗng:** một datagram có payload dài 0 byte; không phải EOF.

Ứng dụng phải dựa vào loại socket và API. Không được coi mọi kết quả nhận 0 byte trên mọi transport là cùng một ý nghĩa.

## 8. Message framing: xác định ranh giới thông điệp

Vì TCP chỉ cung cấp byte stream, tầng ứng dụng cần quy tắc framing. Một số cách phổ biến:

| Cách framing | Cách hoạt động | Lưu ý |
| --- | --- | --- |
| Fixed-size | Mỗi message có độ dài cố định. | Đơn giản nhưng có thể lãng phí hoặc khó mở rộng. |
| Delimiter-based | Kết thúc bằng ký tự/dãy byte phân cách. | Phải escape delimiter nếu nó có thể xuất hiện trong payload. |
| Length-prefixed | Header chứa chiều dài payload. | Phải kiểm tra length, overflow và giới hạn bộ nhớ. |
| Self-describing format | Định dạng có cấu trúc và quy tắc kết thúc riêng. | Parser vẫn cần xử lý dữ liệu đến từng phần. |
| Connection-per-message | Mỗi kết nối chỉ mang một message theo hợp đồng. | Tốn kết nối/handshake hơn và vẫn cần quy tắc đóng rõ. |

### 8.1. Length-prefixed framing

Một giao thức có thể gửi header 4 byte biểu diễn độ dài payload, sau đó gửi đúng số byte payload:

~~~text
+----------------------+----------------------+
| length: 4 bytes      | payload: length bytes|
+----------------------+----------------------+
~~~

Receiver thực hiện:

1. Đọc đủ 4 byte header.
2. Parse length theo byte order được giao thức quy định.
3. Kiểm tra length không vượt giới hạn cho phép.
4. Đọc đủ length byte payload.
5. Parse message và tiếp tục với byte còn lại trong buffer.

Nếu length khai báo quá lớn, không nên cấp phát ngay một buffer khổng lồ. Cần giới hạn kích thước, kiểm tra overflow, xác thực loại message và có chính sách timeout để chống peer gửi header rồi giữ kết nối vô hạn.

### 8.2. Delimiter-based framing

Với giao thức kết thúc dòng, receiver có thể tích lũy byte cho đến khi gặp newline. Nhưng một lần recv có thể chứa nửa dòng, nhiều dòng hoặc newline nằm giữa buffer. Parser cần giữ phần sau delimiter để xử lý message kế tiếp.

Nếu payload có thể chứa delimiter, giao thức phải định nghĩa escaping, quoting hoặc encoding không nhập nhằng.

## 9. Fragmentation và coalescing ở tầng ứng dụng

Với TCP, một message có thể bị chia qua nhiều lần nhận (fragmentation theo quan sát của ứng dụng), và nhiều message có thể đến trong cùng một lần nhận (coalescing).

~~~mermaid
flowchart TD
    A["Message A"]
    B["Message B"]
    C["TCP stream: bytes A nối bytes B"]
    D["recv #1: cuối A chưa đủ"]
    E["recv #2: phần còn lại A + đầu B"]
    F["recv #3: phần còn lại B"]
    G["Framing parser"]
    H["Message A hoàn chỉnh"]
    I["Message B hoàn chỉnh"]
    A --> C
    B --> C
    C --> D
    C --> E
    C --> F
    D --> G
    E --> G
    F --> G
    G --> H
    G --> I
~~~

Parser cần có buffer tích lũy hoặc state machine. Sau khi lấy ra một message hoàn chỉnh, phải giữ lại mọi byte dư thuộc message tiếp theo.

Không được giả định một packet mạng tương ứng một message ứng dụng. Segmentation, retransmission, buffering và coalescing đều có thể làm ranh giới khác nhau.

## 10. Buffer tích lũy và parser state machine

Một receiver stream thường duy trì:

- Buffer chứa byte đã nhận nhưng chưa tiêu thụ.
- Vị trí đọc hiện tại.
- Trạng thái parser: đang chờ header, đang chờ payload hay đã có message.
- Chiều dài message hiện tại và giới hạn cho phép.
- Trạng thái kết nối và deadline.

~~~text
on_bytes_received(bytes):
    append bytes to input_buffer

    while parser có đủ dữ liệu cho bước kế tiếp:
        nếu chưa có header hoàn chỉnh:
            nếu chưa đủ header:
                return
            parse và validate length

        nếu chưa đủ payload:
            return

        lấy một message hoàn chỉnh
        chuyển message cho tầng xử lý
        bỏ phần byte đã tiêu thụ khỏi buffer
~~~

Với tải lớn, việc xóa/di chuyển byte ở đầu buffer liên tục có thể tốn chi phí. Có thể dùng read/write index, ring buffer, segmented buffer hoặc slice/reference-counted buffer để giảm copy. Nhưng phải quản lý lifetime và tránh giữ toàn bộ buffer lớn chỉ vì một slice nhỏ còn được tham chiếu.

## 11. Non-blocking I/O và trạng thái chưa sẵn sàng

Với socket non-blocking, lời gọi send/recv không chờ vô hạn khi hiện tại không thể tiến triển. Nó có thể:

- Gửi/nhận được một phần byte.
- Báo chưa thể tiến triển lúc này (EAGAIN/EWOULDBLOCK hoặc trạng thái tương đương).
- Bị ngắt (EINTR) và cần xử lý theo API.
- Trả lỗi kết nối hoặc lỗi khác.

Ứng dụng thường kết hợp non-blocking socket với readiness notification như select, poll, epoll, kqueue hoặc completion-based I/O tùy nền tảng.

### 11.1. Readiness không có nghĩa hoàn tất

Socket báo writable thường chỉ có nghĩa hiện tại có khả năng gửi ít nhất một phần dữ liệu mà không block. Nó không bảo đảm toàn bộ buffer lớn có thể được gửi trong một lần.

Socket báo readable có thể có một số byte, EOF hoặc trạng thái lỗi cần đọc/kiểm tra. Nó không bảo đảm đủ một message ứng dụng.

### 11.2. Edge-triggered và drain đến EAGAIN

Với một số cơ chế readiness edge-triggered, ứng dụng thường phải đọc hoặc ghi lặp lại cho đến khi API báo không thể tiến triển nữa. Nếu chỉ đọc một phần rồi quay lại chờ event mới, có thể bỏ lỡ cơ hội xử lý dữ liệu còn trong buffer kernel tùy semantics notification.

Mẫu khái niệm:

~~~text
on_readable:
    loop:
        n = recv(socket, buffer)
        nếu n > 0:
            feed_parser(buffer[0:n])
            tiếp tục
        nếu n == 0:
            xử lý EOF
            dừng
        nếu would_block:
            dừng loop và chờ event tiếp
        nếu lỗi khác:
            xử lý lỗi
            dừng
~~~

Với completion-based I/O, quy tắc khác: ứng dụng submit operation và xử lý completion record; không nên áp dụng máy móc vòng lặp readiness vào mô hình completion.

## 12. Buffer gửi và queue dữ liệu chưa gửi

Một kết nối có thể có nhiều message cần gửi. Thay vì gọi send trực tiếp từ nhiều nơi, ứng dụng thường đưa dữ liệu vào một outbound queue do một writer hoặc event loop quản lý.

Mỗi phần tử queue có thể lưu:

- Buffer hoặc chuỗi segment.
- Offset byte đã gửi.
- Tổng chiều dài.
- Metadata message/correlation ID.
- Deadline hoặc chính sách hủy.
- Quy tắc giải phóng buffer sau khi gửi xong.

~~~mermaid
flowchart LR
    A["Producer A"]
    B["Producer B"]
    C["Outbound queue"]
    D["Single writer"]
    E["Socket send"]
    A --> C
    B --> C
    C --> D --> E
~~~

Single-writer pattern giúp tránh các producer gửi đồng thời làm byte của các frame ứng dụng bị xen kẽ. Nếu nhiều luồng trực tiếp gọi send trên cùng stream, thứ tự byte có thể phản ánh sự đan xen của các lần gọi; không nên dựa vào một lời gọi send như ranh giới atomic của message.

## 13. Buffer ownership và lifetime

Khi một API gửi bất đồng bộ, nó có thể tiếp tục tham chiếu buffer sau khi hàm submit đã trả về. Nếu ứng dụng sửa hoặc giải phóng buffer quá sớm, dữ liệu gửi có thể bị thay đổi, hỏng hoặc truy cập vùng nhớ không còn hợp lệ.

Cần biết rõ hợp đồng:

- API copy dữ liệu ngay khi gọi hay giữ tham chiếu?
- Khi nào buffer được phép tái sử dụng?
- Completion/cancellation notification nào xác nhận không còn truy cập?
- Nếu operation bị hủy, buffer có thể vẫn được hệ điều hành hoặc thiết bị sử dụng không?
- Nhiều operation có thể cùng tham chiếu một buffer không?

Với API đồng bộ kiểu send, sau khi lời gọi trả về, ứng dụng thường có thể tái sử dụng phần byte đã được API chấp nhận theo hợp đồng của API; phần chưa gửi vẫn thuộc trách nhiệm ứng dụng. Với async I/O, phải chờ mốc completion hoặc quy tắc ownership được tài liệu quy định.

### 13.1. Zero-copy không có nghĩa không cần quản lý lifetime

Zero-copy hoặc scatter/gather có thể tránh một số lần sao chép, nhưng thường làm buffer ownership quan trọng hơn. Buffer phải còn hợp lệ và không bị sửa trong thời gian kernel/runtime đang sử dụng. Cần tuân thủ completion semantics.

## 14. Scatter/gather I/O và partial progress

Một số API cho phép gửi nhiều vùng nhớ trong một operation (writev/sendmsg hoặc tương đương), giảm số lần gọi và tránh ghép buffer. Nhưng operation vẫn có thể chỉ gửi một phần tổng dữ liệu.

Ví dụ có ba segment:

~~~text
segment 1: header (4 bytes)
segment 2: metadata (12 bytes)
segment 3: payload (4096 bytes)
~~~

Nếu API báo đã gửi 10 byte, tức 4 byte đầu của header và 6 byte đầu metadata đã được chấp nhận. Lần tiếp theo phải bắt đầu từ offset 6 của segment metadata, không gửi lại header.

Vì vậy, queue cần biểu diễn tiến độ qua danh sách segment: bỏ các segment đã gửi hết và cập nhật offset của segment đầu tiên chưa hoàn tất.

## 15. Backpressure: khi bên gửi nhanh hơn bên nhận

**Backpressure (áp lực ngược)** là cơ chế làm chậm hoặc hạn chế producer khi consumer không xử lý kịp. Nếu producer tiếp tục tạo dữ liệu trong khi socket send buffer hoặc outbound queue đầy, bộ nhớ có thể tăng không giới hạn.

Một hệ thống cần xác định:

- Dung lượng tối đa của outbound queue.
- Ngưỡng bắt đầu pause producer.
- Điều kiện resume khi queue giảm.
- Chính sách khi queue đầy: block, reject, drop, shed load hoặc ghi bền vững ra nơi khác.
- Deadline và cancellation của message đang chờ.

~~~mermaid
flowchart TD
    A["Producer tạo dữ liệu"]
    B["Outbound queue"]
    C{"Queue vượt high-water mark?"}
    D["Pause / throttle producer"]
    E["Writer gửi dữ liệu"]
    F{"Queue xuống low-water mark?"}
    G["Resume producer"]
    A --> B --> C
    C -->|"Có"| D
    C -->|"Không"| E
    D --> E
    E --> F
    F -->|"Có"| G
    F -->|"Chưa"| E
    G --> A
~~~

High-water và low-water mark tạo hysteresis, tránh pause/resume liên tục quanh một ngưỡng. Queue nên có giới hạn thực tế theo số byte, không chỉ số message vì kích thước message có thể rất khác nhau.

## 16. TCP flow control và congestion control

Hai cơ chế thường bị nhầm:

- **Flow control:** điều chỉnh lượng dữ liệu bên gửi được phép đưa tới receiver dựa trên khả năng tiếp nhận/buffer của bên nhận, thường thể hiện qua receive window.
- **Congestion control:** điều chỉnh tốc độ gửi để tránh làm quá tải mạng trên đường đi, dựa trên tín hiệu tắc nghẽn và thuật toán transport.

Cả hai có thể làm tốc độ gửi thấp hơn tốc độ ứng dụng tạo dữ liệu. Nhưng chúng không thay thế backpressure ở tầng ứng dụng: queue trong process vẫn có thể phình to nếu producer không bị giới hạn.

Ứng dụng cần theo dõi lượng dữ liệu chờ, thời gian queue, tốc độ drain và trạng thái kết nối thay vì giả định TCP sẽ tự giải quyết mọi vấn đề bộ nhớ.

## 17. Xử lý lỗi, retry và tiến độ một phần

Khi gửi/nhận lỗi, cần biết đã có bao nhiêu byte được xử lý:

- Nếu partial write rồi gặp lỗi kết nối, một phần dữ liệu có thể đã được gửi; không thể giả định peer chưa nhận gì.
- Nếu partial read rồi kết nối reset, ứng dụng có thể có một phần message chưa hoàn chỉnh.
- Nếu timeout xảy ra trong khi gửi, không thể tùy tiện gửi lại toàn bộ message trên cùng stream mà không biết offset và trạng thái giao thức.
- Nếu kết nối bị đóng, phần còn lại thường cần được xử lý theo chính sách reconnect/protocol.

### 17.1. Không retry message mù quáng

Nếu đã gửi một phần frame rồi mất kết nối, peer có thể đã nhận prefix của frame. Trên kết nối TCP cũ, luồng sẽ không tiếp tục sau khi connection mất. Khi reconnect, gửi lại message có thể tạo thao tác trùng nếu peer đã xử lý toàn bộ message trước khi response bị mất.

Giao thức ứng dụng nên có message ID, sequence number hoặc idempotency key nếu thao tác có side effect và cần retry an toàn.

### 17.2. Send-all helper có giới hạn

Một helper kiểu `send_all` thường lặp cho tới khi toàn bộ buffer được chấp nhận hoặc có lỗi. Nếu lỗi xảy ra sau khi đã gửi một phần, helper có thể báo lỗi nhưng không thể tự suy ra peer đã xử lý bao nhiêu byte ở tầng ứng dụng. Caller vẫn cần chính sách cho trạng thái không chắc chắn.

## 18. TLS thêm một lớp buffering và framing

Khi dùng TLS, dữ liệu ứng dụng được đóng gói thành TLS records trước khi đi qua TCP. Một lần ghi plaintext có thể tạo một hoặc nhiều record; một lần đọc từ TLS API có thể trả về ít plaintext hơn số byte ứng dụng yêu cầu.

TLS API cũng có thể cần nhiều bước nội bộ: một thao tác đọc có thể yêu cầu socket readable hoặc writable tùy handshake, renegotiation/key update và trạng thái protocol của thư viện. Một số API báo trạng thái tương đương WANT_READ/WANT_WRITE.

Không nên giả định:

- Một lần write plaintext tương ứng một TCP segment.
- Một lần read TLS tương ứng một record hoàn chỉnh.
- Dữ liệu đã được đưa vào TLS library nghĩa là peer đã nhận.
- Có thể trộn raw socket I/O với TLS API trên cùng stream tùy ý.

Ứng dụng nên dùng nhất quán TLS abstraction và tuân thủ trạng thái buffer/ownership của thư viện.

## 19. Cancellation và timeout trong lúc gửi/nhận

Một task có thể bị hủy khi outbound queue còn dữ liệu hoặc khi đang chờ đọc đủ message. Cần xác định:

- Dữ liệu chưa được gửi có bị loại khỏi queue không?
- Phần đã gửi có thể tiếp tục trên kết nối không?
- Nếu frame đã gửi một phần, có thể bỏ phần còn lại mà giữ kết nối không?
- Buffer có còn được async API sử dụng không?
- Reader đang tích lũy một message dở dang cần reset parser thế nào?

Với TCP, nếu hủy giữa frame và bỏ phần byte còn lại, peer có thể diễn giải byte của message kế tiếp như phần payload còn thiếu của frame trước. Thường cần hoàn tất frame, dùng protocol có cơ chế hủy rõ hoặc đóng kết nối để bỏ stream không còn đồng bộ.

Timeout của caller cũng không tự dừng operation I/O. Cần truyền cancellation tới API hỗ trợ và chờ completion/cancellation theo hợp đồng trước khi giải phóng buffer.

## 20. Nhiều reader/writer trên cùng socket

Nhiều tác vụ có thể cùng muốn đọc hoặc ghi một socket. Cần một chính sách ownership rõ ràng:

- Một reader duy nhất sở hữu stream và phân phối message đã parse cho consumer.
- Một writer duy nhất tuần tự hóa frame vào outbound queue.
- Nếu cho phép nhiều reader, phải định nghĩa cách chia byte/message và tránh hai reader cùng tiêu thụ một header.
- Nếu cho phép nhiều writer, phải bảo đảm frame không bị xen kẽ; dùng lock hoặc serialization queue.

Một stream TCP không tự cung cấp message isolation giữa nhiều producer. Nếu hai producer gửi header/payload theo nhiều lần gọi, byte có thể xen vào nhau tùy lịch thực thi. Single-writer pattern thường đơn giản hơn để bảo toàn framing và thứ tự giao thức.

## 21. Chẩn đoán vấn đề buffer và partial I/O

Khi ứng dụng bị treo, mất dữ liệu hoặc queue tăng, hãy theo dõi:

| Chỉ số | Câu hỏi |
| --- | --- |
| Bytes requested / bytes transferred | Mỗi lời gọi thực sự tiến triển bao nhiêu? |
| Send offset / receive offset | Buffer còn bao nhiêu byte chưa xử lý? |
| Socket send/receive queue | Kernel đang giữ bao nhiêu dữ liệu? |
| Application queue bytes | Producer đang tạo nhanh hơn writer bao nhiêu? |
| Partial read/write count | Partial progress có thường xuyên không? |
| EAGAIN/EWOULDBLOCK count | Socket thường xuyên chưa sẵn sàng không? |
| Queue wait / drain rate | Backpressure đang ở đâu? |
| Frame parse errors | Có thiếu header, length sai hoặc message bị cắt không? |
| EOF/reset/timeout | Kết nối kết thúc theo cách nào? |
| Buffer lifetime/completion | Buffer có bị sửa hoặc release quá sớm không? |

### 21.1. Triệu chứng và hướng điều tra

- **Message bị dính vào nhau:** parser giả định một recv tương ứng một message.
- **Message bị chia nhỏ:** parser không tích lũy byte qua nhiều lần đọc.
- **Dữ liệu bị lặp:** sender gửi lại toàn buffer sau partial write.
- **Frame bị lệch:** nhiều writer gửi đồng thời hoặc cancellation bỏ dở frame.
- **Memory tăng theo thời gian:** outbound/inbound queue không giới hạn hoặc consumer chậm.
- **CPU cao khi socket chưa sẵn sàng:** vòng lặp busy-spin thay vì chờ readiness.
- **Mất dữ liệu cuối:** ứng dụng đóng socket mà chưa drain outbound queue theo chính sách.
- **Buffer bị hỏng trong async I/O:** ứng dụng tái sử dụng buffer trước completion.
- **UDP message bị thiếu đuôi:** receive buffer nhỏ và datagram bị truncation.

## 22. Những nhầm lẫn thường gặp

**“Một lần send luôn gửi hết buffer.”** Không. API có thể chỉ chấp nhận một phần byte.

**“Một lần recv trả về đúng một message.”** Không với TCP. TCP là byte stream và không giữ ranh giới lần gửi.

**“Send thành công nghĩa peer đã xử lý.”** Không. Nó thường chỉ xác nhận dữ liệu được chấp nhận ở tầng cục bộ.

**“TCP packet boundary là message boundary.”** Không. Segment và lần đọc không phải ranh giới ứng dụng.

**“UDP cũng là stream nên có thể đọc tiếp phần còn lại.”** Không. UDP giữ ranh giới datagram; buffer quá nhỏ có thể làm datagram bị cắt.

**“recv trả về 0 luôn là EOF.”** Không. Với TCP stream, 0 thường là EOF; UDP có thể có datagram payload rỗng.

**“Socket writable nghĩa gửi được toàn bộ queue.”** Không. Chỉ có thể gửi một phần; cần theo dõi offset và chờ lần tiếp theo.

**“Kernel buffer đầy thì ứng dụng không cần làm gì.”** Không. Ứng dụng vẫn cần backpressure và giới hạn queue để tránh tăng bộ nhớ.

**“Cancel giữa frame chỉ cần bỏ phần còn lại.”** Không. Peer có thể mất đồng bộ framing; có thể phải hoàn tất frame hoặc đóng kết nối.

**“Async send trả về là có thể sửa buffer.”** Không nhất thiết. Phải theo ownership/completion contract của API.

## 23. Tình huống tự kiểm tra

**Tình huống A — Partial write.** Ứng dụng muốn gửi 10 KB, send trả về 4 KB. Lần tiếp theo nên gửi từ đâu? **Từ offset 4 KB**, chỉ gửi phần còn lại.

**Tình huống B — TCP framing.** Sender gọi send hai lần cho hai message. Receiver có thể nhận cả hai trong một recv không? **Có.** TCP không bảo toàn ranh giới message.

**Tình huống C — Partial read.** Ứng dụng cần header 8 byte nhưng recv mới trả 3 byte. Có nên parse header không? **Không.** Cần tích lũy đủ 8 byte trước khi parse.

**Tình huống D — EOF.** TCP recv trả 0 sau khi dữ liệu đã được đọc hết. Điều này thường biểu thị gì? **Peer đã đóng chiều gửi một cách có trật tự.**

**Tình huống E — UDP.** Một datagram dài 2 KB được nhận bằng buffer 1 KB. Điều gì có thể xảy ra? **Datagram có thể bị truncation; phần còn lại không được đọc như lần recv kế tiếp của cùng datagram.**

**Tình huống F — Non-blocking.** Socket writable nhưng send chỉ chấp nhận 512 byte trong buffer 8 KB. Điều này có hợp lệ không? **Có.** Readiness không bảo đảm toàn bộ buffer có thể gửi.

**Tình huống G — Backpressure.** Producer tạo 50 MB/s, writer chỉ gửi 10 MB/s. Nếu queue không giới hạn, điều gì xảy ra? **Bộ nhớ chờ có thể tăng liên tục; cần throttle, giới hạn queue hoặc shed load.**

**Tình huống H — Concurrent writers.** Hai producer gửi header và payload qua cùng TCP socket mà không serialization. Rủi ro gì? **Các frame có thể xen byte, làm peer parse sai giao thức.**

**Tình huống I — Cancel giữa frame.** Sender đã gửi header và một phần payload rồi hủy phần còn lại. Vì sao có thể phải đóng kết nối? **Peer đang chờ phần payload còn thiếu và có thể diễn giải byte sau thành phần tiếp theo của frame cũ.**

**Tình huống J — Send success.** Send trả về đủ số byte yêu cầu. Có thể kết luận server đã commit thao tác nghiệp vụ không? **Không.** Cần acknowledgment ở tầng ứng dụng hoặc truy vấn trạng thái.

## 24. Ghi nhớ

Với TCP, send và recv làm việc trên **byte stream**: một lần gửi có thể được nhận qua nhiều lần đọc, và nhiều lần gửi có thể được nhận trong một lần đọc. Partial write cần giữ offset để chỉ gửi phần còn lại; partial read cần tích lũy dữ liệu và parser framing để tạo message hoàn chỉnh. Với UDP, mỗi lần nhận gắn với một datagram và buffer quá nhỏ có thể làm datagram bị truncation.

Hãy quản lý buffer ownership/lifetime, phân biệt readiness với completion, giới hạn queue và áp dụng backpressure khi producer nhanh hơn consumer. Send thành công không chứng minh peer đã xử lý; timeout hoặc cancellation giữa frame có thể để lại trạng thái giao thức không xác định. Thiết kế reader/writer, framing, retry và cleanup theo đúng semantics của transport và API. Các nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
