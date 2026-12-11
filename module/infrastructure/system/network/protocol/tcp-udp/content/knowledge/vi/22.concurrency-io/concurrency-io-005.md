# Bộ đệm đọc/ghi theo kết nối và quản lý partial I/O

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích vì sao một lần đọc hoặc ghi trên TCP có thể chỉ xử lý một phần dữ liệu.
- Tổ chức read buffer, write queue và trạng thái giao thức riêng cho từng kết nối.
- Dùng `ByteBuffer` đúng chế độ đọc/ghi và xử lý frame chưa hoàn chỉnh.
- Quản lý partial read, partial write trong Java NIO mà không làm mất hoặc gửi lặp byte.
- Chỉ bật `OP_WRITE` khi có dữ liệu chờ gửi và xử lý backpressure bằng giới hạn queue.
- Phân biệt buffering của TCP stream với ranh giới datagram của UDP.
- Chẩn đoán nghẽn I/O, buffer overflow và kết nối chậm bằng metrics, `ss` và Wireshark.

## 1. Vì sao cần quản lý partial I/O?

TCP cung cấp một luồng byte liên tục. Ứng dụng ghi một frame 8 KB không có nghĩa kernel sẽ phát một segment duy nhất, và phía nhận gọi `read()` một lần cũng không có nghĩa sẽ nhận đủ 8 KB. Dữ liệu có thể được chia qua nhiều lần đọc, hoặc nhiều lần ghi của ứng dụng có thể được gom vào một lần đọc.

Với socket blocking, thao tác đọc thường chờ cho đến khi có ít nhất một phần dữ liệu hoặc xảy ra EOF/lỗi. Một lần `InputStream.read(byte[])` vẫn có thể trả về ít byte hơn độ dài mảng. Nếu ứng dụng cần đọc đủ một header hoặc payload, nó phải lặp hoặc dùng helper như `DataInputStream.readFully()`.

Với `SocketChannel` non-blocking, `read()` và `write()` có thể trả về `0` khi hiện tại không thể tiến thêm. Ứng dụng phải giữ lại trạng thái buffer và tiếp tục khi selector báo sự kiện phù hợp. Nếu bỏ qua partial I/O, ứng dụng có thể mất byte, gửi trùng byte, parse sai frame hoặc làm event loop quay bận.

Các nguyên tắc nền tảng:

- Mỗi kết nối TCP có trạng thái đọc/ghi riêng.
- Byte đã đọc từ channel phải được giữ cho đến khi parser tiêu thụ hoặc chuyển giao thành công.
- Byte chưa ghi hết phải nằm trong write queue để gửi tiếp.
- Không giả định một lần `read()` hay `write()` tương ứng một message hoặc một packet.
- Mọi buffer và queue cần giới hạn kích thước để áp lực ngược có thể truyền về nơi tạo dữ liệu.

## 2. Trạng thái I/O riêng cho từng kết nối

Một server xử lý nhiều TCP client thường duy trì một đối tượng trạng thái cho mỗi kết nối. Tối thiểu, trạng thái này cần:

| Thành phần | Vai trò |
|---|---|
| Socket/channel | Endpoint TCP của đúng client đó. |
| Read buffer | Lưu byte mới nhận và phần frame chưa hoàn chỉnh. |
| Write queue | Giữ các buffer cần gửi nhưng chưa ghi hết. |
| Decoder/parser state | Theo dõi header, payload và framing đang xử lý. |
| Queue byte count | Đo lượng dữ liệu đầu ra đang chờ để áp dụng giới hạn. |
| Connection state | EOF, closing, timeout, lỗi và trạng thái đăng ký selector. |

~~~mermaid
flowchart TD
    A[Event loop / Selector] --> B[Connection A]
    A --> C[Connection B]
    A --> D[Connection C]
    B --> B1[Read buffer A]
    B --> B2[Write queue A]
    B --> B3[Parser state A]
    C --> C1[Read buffer B]
    C --> C2[Write queue B]
    C --> C3[Parser state B]
    D --> D1[Read buffer C]
    D --> D2[Write queue C]
    D --> D3[Parser state C]
~~~

Không dùng chung một `ByteBuffer` có thể thay đổi position giữa nhiều kết nối. Nếu hai client cùng ghi vào hoặc cùng đọc từ một buffer, dữ liệu có thể bị trộn và việc cập nhật `position`/`limit` sẽ xung đột. Buffer dùng chung chỉ phù hợp khi có thiết kế đồng bộ và ownership rõ ràng; thông thường mỗi connection sở hữu buffer riêng.

## 3. Vòng đời của `ByteBuffer`

`ByteBuffer` có `capacity`, `position` và `limit`:

- Khi **ghi vào buffer**, dữ liệu được đặt tại `position`, sau đó position tăng.
- `flip()` chuyển buffer từ chế độ ghi sang chế độ đọc: limit nhận giá trị position hiện tại và position trở về 0.
- Khi **đọc từ buffer**, position tăng cho đến limit.
- `compact()` giữ lại phần byte chưa đọc, dồn về đầu buffer và chuyển về chế độ ghi tiếp.
- `clear()` đặt position về 0 và limit về capacity; nó không xóa byte cũ mà chỉ cho phép ghi đè.

~~~mermaid
flowchart LR
    A[Buffer ở chế độ ghi] --> B[Channel đọc byte vào buffer]
    B --> C[flip]
    C --> D[Parser đọc byte hiện có]
    D --> E{Còn frame chưa đủ?}
    E -->|Có| F[compact giữ byte còn lại]
    E -->|Không| G[clear hoặc compact]
    F --> B
    G --> B
~~~

Ví dụ thao tác cơ bản:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(1024);

// Giả sử channel đã ghi một số byte vào buffer.
int count = channel.read(buffer);

buffer.flip();
while (buffer.hasRemaining()) {
    byte value = buffer.get();
    // Đưa byte vào parser hoặc xử lý theo giao thức.
}

buffer.clear();
~~~

Đoạn mã minh họa trường hợp parser tiêu thụ hết dữ liệu. Nếu còn một phần frame chưa hoàn chỉnh, không được `clear()` vì sẽ làm mất byte đó; phải giữ lại bằng `compact()` hoặc một cơ chế lưu trữ tương đương.

## 4. Đọc TCP và giữ lại frame chưa hoàn chỉnh

Giả sử giao thức ứng dụng dùng header length-prefix 4 byte, theo big-endian, tiếp theo là payload. Một lần đọc có thể chỉ nhận:

- 2 byte đầu của header;
- đủ header nhưng mới nhận một phần payload;
- nhiều frame hoàn chỉnh cùng lúc;
- một frame hoàn chỉnh và một phần frame kế tiếp.

Parser phải xử lý cả bốn trường hợp. Không được giả định `readBuffer` chứa đúng một frame.

Ví dụ dưới đây dùng read buffer 64 KiB và giới hạn frame 60 KiB để một frame hợp lệ có thể nằm trọn trong buffer. Giao thức cần frame lớn hơn phải dùng buffer tăng trưởng có giới hạn hoặc parser streaming theo từng phần payload.

~~~java
static final int READ_BUFFER_SIZE = 64 * 1024;
static final int MAX_FRAME_SIZE = 60 * 1024;

static void onReadable(Connection connection) throws IOException {
    ByteBuffer input = connection.readBuffer;
    int byteBudget = 256 * 1024; // Giới hạn công việc cho một lượt event.

    while (byteBudget > 0) {
        int count = connection.channel.read(input);

        if (count == -1) {
            handlePeerEof(connection);
            return;
        }
        if (count == 0) {
            break; // Non-blocking channel hiện chưa có thêm byte.
        }

        byteBudget -= count;
        input.flip();

        while (input.remaining() >= Integer.BYTES) {
            input.mark();
            int length = input.getInt();

            if (length < 0 || length > MAX_FRAME_SIZE) {
                throw new IOException("Invalid frame length: " + length);
            }

            if (input.remaining() < length) {
                input.reset(); // Giữ cả header để parse lại sau lần đọc tiếp.
                break;
            }

            byte[] payload = new byte[length];
            input.get(payload);
            handleFrame(connection, payload);
        }

        input.compact(); // Giữ phần header/payload chưa hoàn chỉnh.
        if (!input.hasRemaining()) {
            throw new IOException("Read buffer full; frame limit or parser is inconsistent");
        }
    }
}
~~~

`Connection`, `handlePeerEof()` và `handleFrame()` là các thành phần do ứng dụng định nghĩa. Ví dụ tập trung vào trạng thái buffer và parser, không phải server hoàn chỉnh. Trong triển khai thực tế, `handleFrame()` nên có giới hạn thời gian và tài nguyên; nếu xử lý nghiệp vụ nặng, hãy chuyển công việc sang worker có queue giới hạn thay vì giữ event loop quá lâu.

Khi EOF xảy ra, ứng dụng cần kiểm tra parser có còn byte của một frame chưa hoàn chỉnh hay không. EOF giữa header hoặc payload là frame bị cắt; EOF đúng tại ranh giới frame có thể là kết thúc luồng hợp lệ theo giao thức. TCP không tự biết ranh giới message.

## 5. Partial write và write queue

Với `SocketChannel.write(buffer)`, channel chỉ ghi tối đa số byte hiện có thể nhận. Sau lời gọi, position của buffer tăng theo số byte đã ghi. Nếu `buffer.hasRemaining()` vẫn đúng, phần còn lại phải được giữ và gửi trong lần writable tiếp theo.

Không được tạo lại buffer từ đầu sau partial write, vì như vậy các byte đã ghi có thể bị gửi lặp. Cũng không được bỏ buffer khi chưa ghi hết, vì phần còn lại sẽ mất.

Một connection thường dùng `Deque<ByteBuffer>` làm write queue. Mỗi buffer đại diện cho một đoạn byte đã encode theo framing của ứng dụng:

~~~java
static void enqueue(Connection connection, byte[] payload) {
    ByteBuffer frame = ByteBuffer.allocate(Integer.BYTES + payload.length);
    frame.putInt(payload.length);
    frame.put(payload);
    frame.flip();

    connection.writeQueue.addLast(frame);
    connection.queuedBytes += frame.remaining();
    enableWriteInterest(connection); // Thêm OP_WRITE cho key.
}

static void onWritable(Connection connection) throws IOException {
    int byteBudget = 256 * 1024;

    while (!connection.writeQueue.isEmpty() && byteBudget > 0) {
        ByteBuffer head = connection.writeQueue.peekFirst();
        int written = connection.channel.write(head);

        if (written == 0) {
            break; // Socket chưa nhận thêm dữ liệu; đợi OP_WRITE tiếp theo.
        }

        connection.queuedBytes -= written;
        byteBudget -= written;

        if (!head.hasRemaining()) {
            connection.writeQueue.removeFirst();
        }
    }

    if (connection.writeQueue.isEmpty()) {
        disableWriteInterest(connection); // Bỏ OP_WRITE khi không còn dữ liệu.
    }
}
~~~

Đây là pseudocode gần với Java NIO; `Connection` và các hàm cập nhật interest ops phụ thuộc cấu trúc server. Queue cần lưu buffer theo đúng thứ tự giao thức. Nếu nhiều worker tạo response đồng thời, phải có quy tắc đồng bộ và thứ tự rõ ràng trước khi đưa buffer vào queue.

### Vì sao chỉ bật `OP_WRITE` khi có dữ liệu?

Socket TCP thường writable trong phần lớn thời gian. Nếu đăng ký `OP_WRITE` liên tục dù write queue rỗng, selector có thể liên tục trả về sự kiện writable và làm event loop tiêu tốn CPU mà không tạo ra công việc hữu ích.

Quy tắc thực tế:

1. Khi write queue chuyển từ rỗng sang có dữ liệu, bật `OP_WRITE`.
2. Ghi cho đến khi queue rỗng, channel trả 0 hoặc đạt byte budget của lượt event.
3. Nếu queue rỗng, tắt `OP_WRITE`.
4. Nếu còn byte chưa gửi, giữ `OP_WRITE` để tiếp tục sau.

## 6. Giới hạn queue và backpressure

Write queue không giới hạn có thể tăng mãi nếu ứng dụng tạo response nhanh hơn tốc độ mạng hoặc client nhận dữ liệu. Một client chậm khi đó có thể giữ nhiều bộ nhớ và ảnh hưởng các client khác.

Đặt **high watermark** và **low watermark** cho lượng byte chờ gửi:

- Khi `queuedBytes` vượt high watermark, tạm dừng đọc thêm từ client hoặc giảm tốc độ tạo response.
- Khi queue giảm xuống dưới low watermark, cho phép đọc/tiếp nhận công việc trở lại.
- Đặt hard limit cao hơn để đóng hoặc từ chối kết nối nếu client tiếp tục tạo backlog vượt giới hạn.

~~~mermaid
flowchart TD
    A[Write queue tăng] --> B{Vượt high watermark?}
    B -->|Chưa| C[Tiếp tục đọc và xử lý]
    B -->|Rồi| D[Tạm dừng OP_READ / giảm sản xuất]
    D --> E[Socket ghi dần dữ liệu]
    E --> F{Queue xuống dưới low watermark?}
    F -->|Chưa| E
    F -->|Rồi| G[Cho phép OP_READ / tiếp tục sản xuất]
    G --> C
~~~

Ví dụ, server có thể đặt high watermark 1 MiB, low watermark 256 KiB và hard limit 4 MiB cho mỗi connection. Đây chỉ là số minh họa; giá trị thật phải dựa trên số kết nối, kích thước frame, bộ nhớ, throughput và yêu cầu latency.

Backpressure nên truyền ngược đến nơi tạo dữ liệu. Nếu chỉ tạm dừng `OP_READ` nhưng một worker khác vẫn đẩy response vào queue vô hạn, vấn đề bộ nhớ vẫn còn. Queue công việc giữa event loop và worker cũng cần giới hạn; khi đầy, ứng dụng phải chờ, từ chối, giảm tải hoặc bỏ dữ liệu theo chính sách rõ ràng.

## 7. Ownership và concurrency của buffer

`ByteBuffer` có state mutable (`position`, `limit`, `mark`). Không nên để nhiều thread cùng thay đổi một buffer mà không đồng bộ. Một mô hình đơn giản cho server NIO là:

- Event loop sở hữu channel, read buffer, write queue và selector key.
- Worker nhận một bản dữ liệu đã tách khỏi read buffer, xử lý nghiệp vụ rồi tạo response.
- Worker gửi lệnh enqueue về event loop qua một queue thread-safe.
- Event loop thực hiện thay đổi write queue và gọi `selector.wakeup()` để xử lý lệnh sớm.

~~~mermaid
sequenceDiagram
    participant E as Event loop
    participant W as Worker
    participant Q as Task queue
    E->>E: Đọc và parse frame
    E->>W: Giao payload đã tách riêng
    W->>W: Xử lý nghiệp vụ
    W->>Q: Enqueue response command
    W->>E: selector.wakeup()
    E->>Q: Lấy command
    E->>E: Thêm ByteBuffer vào write queue
    E->>E: Bật OP_WRITE và ghi khi writable
~~~

Nếu worker giữ tham chiếu đến vùng nhớ của read buffer rồi event loop tiếp tục `compact()`/ghi đè, worker có thể đọc phải dữ liệu đã thay đổi. Hãy copy payload, chuyển ownership rõ ràng hoặc dùng buffer pool có quy tắc trả/nhận buffer chặt chẽ.

Không giữ lock trong lúc chờ network I/O. Lock dài có thể làm một client chậm chặn worker khác hoặc gây deadlock giữa event loop và worker.

## 8. Công bằng giữa các kết nối và giới hạn công việc mỗi lượt

Một client có thể gửi liên tục dữ liệu hoặc tạo response lớn. Nếu event loop xử lý toàn bộ dữ liệu của client đó trong một lượt, các client khác có thể phải chờ lâu dù chúng đã sẵn sàng.

Có thể đặt byte budget hoặc frame budget cho mỗi lượt xử lý:

- Đọc tối đa một lượng byte nhất định rồi quay lại selector.
- Xử lý tối đa một số frame trước khi phục vụ key khác.
- Ghi tối đa một lượng byte nhất định trong một lượt writable.
- Dùng queue công việc có giới hạn và công bằng giữa các connection.

Budget không thay thế backpressure. Nó chỉ giúp phân phối thời gian CPU; nếu queue tiếp tục tăng, cần giảm tốc hoặc từ chối công việc.

## 9. UDP: buffer theo datagram, không ghép thành byte stream

UDP có semantics khác TCP. Mỗi lần nhận UDP tương ứng với một datagram; ranh giới datagram được giữ ở tầng UDP. Ứng dụng không cần ghép các phần byte qua nhiều lần đọc như TCP stream, nhưng phải cấp buffer đủ lớn cho datagram theo giới hạn giao thức.

Với `DatagramChannel` non-blocking:

- `receive(buffer)` nhận tối đa một datagram vào buffer và trả địa chỉ sender; có thể trả `null` nếu chưa có datagram.
- Nếu buffer không đủ lớn, phần payload dư của datagram có thể bị cắt bỏ; phần bị cắt không được nhận lại bằng lần `receive()` tiếp theo.
- `send(buffer, target)` gửi một datagram đến đích; trong non-blocking mode, nếu hiện chưa gửi được, thao tác có thể trả 0. Ứng dụng phải giữ nguyên datagram để thử lại theo chính sách.
- Không ghép nhiều datagram vào một buffer rồi xem chúng như một TCP stream; mỗi datagram có header và ranh giới riêng.

Ví dụ nhận một datagram:

~~~java
ByteBuffer datagram = ByteBuffer.allocate(2048);
SocketAddress sender = datagramChannel.receive(datagram);

if (sender != null) {
    datagram.flip();
    byte[] payload = new byte[datagram.remaining()];
    datagram.get(payload);
    handleDatagram(sender, payload);
}
~~~

Buffer 2048 byte chỉ phù hợp nếu giao thức ứng dụng đặt giới hạn datagram nhỏ hơn hoặc bằng mức đó. Chọn kích thước theo protocol và MTU/path; tránh gửi datagram IP quá lớn vì phân mảnh có thể làm tăng nguy cơ mất toàn bộ datagram. Nếu cần phát hiện datagram bị cắt, thiết kế header ứng dụng có length hoặc checksum riêng và kiểm tra giới hạn kích thước.

UDP không có backpressure theo kiểu receive window của TCP. Nếu ứng dụng nhận không kịp, kernel receive queue có thể đầy và datagram bị drop. Hãy theo dõi socket drops, giảm tốc sender bằng feedback hoặc bỏ dữ liệu cũ theo chính sách thời gian thực.

## 10. Đóng kết nối và dọn trạng thái

Khi TCP channel đóng hoặc xảy ra lỗi không thể phục hồi, cần dọn toàn bộ trạng thái liên quan:

1. Hủy `SelectionKey` để selector không tiếp tục phát sự kiện cho channel đã đóng.
2. Đóng channel và giải phóng tài nguyên.
3. Xóa read buffer, write queue và parser state.
4. Giảm bộ đếm kết nối và bộ nhớ đang dùng.
5. Hủy hoặc đánh dấu các task worker còn pending để chúng không enqueue response vào connection đã đóng.
6. Ghi log lý do đóng, endpoint và số byte/frame đã xử lý.

Nếu peer gửi FIN, channel có thể báo EOF ở chiều đọc trong khi ứng dụng vẫn có thể gửi dữ liệu ở chiều còn lại tùy trạng thái half-close và giao thức. Không đóng ngay toàn socket nếu ứng dụng còn cần gửi response cuối cùng. Ngược lại, nếu protocol yêu cầu kết thúc hoàn toàn, hãy đóng sau khi write queue đã được xử lý hoặc hết deadline.

## 11. Chẩn đoán partial I/O và buffer pressure

Khi thấy latency tăng, CPU cao hoặc client bị treo, thu thập metrics theo từng connection:

| Metric | Điều cần tìm |
|---|---|
| Bytes read/written | Throughput thực tế và chiều dữ liệu bị dừng. |
| Partial write count | Số lần `write()` chưa tiêu thụ hết buffer. |
| Zero-byte read/write | Mức độ channel tạm thời không tiến triển trong non-blocking mode. |
| Read buffer occupancy | Parser có thường xuyên giữ frame chưa đủ hoặc buffer gần đầy không. |
| Write queue bytes | Client hoặc đường truyền có đang chậm hơn tốc độ tạo response không. |
| Queue wait time | Worker/event loop có bị backlog không. |
| Frame size và parse errors | Peer gửi frame quá lớn, sai định dạng hoặc không đủ dữ liệu không. |
| Connection close reason | EOF, timeout, reset hay lỗi ứng dụng. |

Trên Linux, xem socket và memory queue:

~~~bash
ss -tinm
ss -ltnp
~~~

Đầu ra phụ thuộc kernel và phiên bản iproute2. Có thể quan sát trạng thái TCP, RTT, retransmission và bộ nhớ socket; không phải mọi trường đều xuất hiện trên mọi máy.

Trong Wireshark, filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp.stream == 0` | Cô lập một kết nối TCP. |
| `tcp.len > 0` | Hiển thị segment có payload. |
| `tcp.analysis.retransmission` | Tìm retransmission được Wireshark nhận diện. |
| `tcp.analysis.zero_window` | Tìm receiver quảng bá receive window bằng 0. |
| `tcp.flags.fin == 1 || tcp.flags.reset == 1` | Theo dõi đóng kết nối hoặc reset. |

Packet capture không thể cho biết chính xác một lần `read()` Java trả về bao nhiêu byte; TCP stack có thể gom hoặc chia dữ liệu khác với ranh giới packet. Hãy đối chiếu capture với log số byte mỗi lần đọc/ghi và metrics của buffer/queue ở ứng dụng.

### Quy trình khoanh vùng

1. Xác nhận handshake và endpoint đúng.
2. So sánh byte/second ở sender và receiver.
3. Kiểm tra read buffer có bị đầy do frame chưa hoàn chỉnh hoặc parser chậm không.
4. Kiểm tra write queue có tăng liên tục, vượt high watermark hoặc không giảm không.
5. Kiểm tra `OP_READ`/`OP_WRITE` có được bật và tắt đúng trạng thái không.
6. Đối chiếu retransmission, zero window, RTT và FIN/RST trong capture.
7. Kiểm tra worker queue, thread dump, lock và thời gian xử lý nghiệp vụ.

## 12. Những lỗi thường gặp

- **“Một lần TCP read nhận đúng một message.”** TCP là byte stream; read có thể trả một phần, nhiều frame hoặc header/payload chưa đủ.
- **“Có thể clear read buffer sau mỗi lần đọc.”** Nếu còn frame chưa hoàn chỉnh, `clear()` làm mất byte; phải compact hoặc lưu phần còn lại.
- **“Partial write là lỗi.”** Đây là kết quả bình thường; giữ buffer và tiếp tục từ position hiện tại.
- **“Gửi lại cả buffer sau partial write.”** Điều này có thể gửi trùng phần byte đã được channel chấp nhận; tiếp tục từ position còn lại.
- **“Luôn đăng ký OP_WRITE.”** Socket thường writable liên tục; chỉ bật khi queue có dữ liệu để tránh busy wakeup.
- **“Write queue càng lớn càng an toàn.”** Queue không giới hạn có thể làm cạn bộ nhớ và tăng latency; cần high/low watermark và hard limit.
- **“Có thể dùng chung ByteBuffer cho mọi client.”** Buffer mutable có position/limit riêng; mỗi connection cần ownership và trạng thái tách biệt.
- **“UDP cũng cần ghép partial read giống TCP.”** UDP giữ ranh giới datagram; buffer quá nhỏ có thể làm datagram bị cắt, không phải phần còn lại chờ lần đọc sau.
- **“TCP ACK chứng minh ứng dụng đã xử lý dữ liệu.”** ACK xác nhận ở tầng transport; chỉ phản hồi ứng dụng mới xác nhận nghiệp vụ.

## Ghi nhớ

TCP là byte stream nên read và write có thể chỉ tiến một phần. Mỗi connection cần read buffer, write queue và parser state riêng. Dùng `flip()` để parse byte đã nhận, `compact()` để giữ phần frame chưa đủ, và tiếp tục partial write từ position hiện tại của buffer. Với NIO, chỉ bật `OP_WRITE` khi có dữ liệu chờ; đặt giới hạn queue, high/low watermark và byte budget để backpressure và fairness hoạt động. Buffer mutable cần ownership rõ ràng giữa event loop và worker. UDP giữ ranh giới datagram, vì vậy mỗi lần receive xử lý một datagram; buffer quá nhỏ có thể làm mất phần payload dư. Chẩn đoán bằng metrics per-connection, socket state và packet capture, không suy ra ranh giới `read()` từ ranh giới TCP packet.
