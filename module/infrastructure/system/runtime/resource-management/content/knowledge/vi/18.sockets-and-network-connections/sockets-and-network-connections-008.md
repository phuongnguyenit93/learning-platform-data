# Đọc ghi không đầy đủ và quản lý trạng thái buffer

Socket TCP cung cấp một luồng byte có thứ tự, không giữ ranh giới message của ứng dụng. Một lần đọc có thể nhận ít byte hơn số byte yêu cầu dù peer vẫn còn dữ liệu; một lần ghi có thể chỉ gửi được một phần buffer. Ứng dụng phải lưu trạng thái phần dữ liệu đã nhận, phần frame còn thiếu và vị trí buffer chưa gửi để tiếp tục ở lần I/O kế tiếp.

Nếu giả định một read tương ứng một message hoặc một write luôn gửi hết payload, hệ thống có thể parse sai frame, mất byte, lặp byte hoặc làm hỏng giao thức. Với non-blocking I/O, còn phải xử lý trường hợp thao tác trả 0 vì socket hiện chưa sẵn sàng. Buffer, queue outbound, timeout và vòng đời socket đều cần được quản lý như tài nguyên có giới hạn.

## 1. TCP là byte stream, không phải message queue

TCP bảo đảm luồng byte được truyền theo thứ tự trong một kết nối, nhưng không bảo toàn ranh giới lần gọi write của bên gửi. Nếu client gọi write ba lần với ba message, server có thể nhận chúng bằng một lần read, nhiều lần read hoặc các nhóm byte khác nhau.

Ví dụ client gửi:

~~~text
write("HELLO")
write("WORLD")
~~~

Server có thể nhận:
- Một lần read trả về HELLOWORLD.
- Hai lần read lần lượt trả HELLO và WORLD.
- Nhiều lần read với các phần như HE, LLOWO, RLD.

Cả ba cách đều hợp lệ với TCP. Ứng dụng phải tự định nghĩa framing để biết một message bắt đầu và kết thúc ở đâu.

### 1.1. Không dùng kích thước buffer làm kích thước message

Nếu buffer có 8 KiB, điều đó chỉ nói rằng ứng dụng có thể nhận tối đa lượng byte tương ứng trong lần đọc đó. Nó không có nghĩa peer gửi đúng 8 KiB mỗi message.

Một message có thể nhỏ hơn buffer, lớn hơn buffer hoặc bị chia ở bất kỳ vị trí byte nào. Parser cần giữ dữ liệu chưa đủ frame và chỉ phát message khi đã có đủ thành phần theo protocol.

### 1.2. UDP có semantics khác

UDP bảo toàn ranh giới datagram ở tầng socket, nhưng datagram có thể bị mất, trùng hoặc đến sai thứ tự tùy giao thức và môi trường. Các nguyên tắc partial read/write của TCP stream không nên áp dụng máy móc cho UDP. Bài này tập trung vào TCP socket và channel dạng stream.

## 2. Ý nghĩa giá trị trả về của read

API đọc socket thường trả số byte thực tế đã nhận. Caller phải dùng chính giá trị này để xác định vùng buffer chứa dữ liệu hợp lệ.

### 2.1. InputStream.read

Với InputStream:

- Giá trị dương: số byte đã đọc.
- Giá trị -1: EOF, peer đã kết thúc luồng output hoặc stream đã hết dữ liệu.
- Giá trị 0: có thể xuất hiện với một số implementation khi length bằng 0; với length dương, hợp đồng InputStream thông thường cố gắng đọc ít nhất một byte hoặc trả EOF.

Ví dụ:

~~~java
byte[] bytes = new byte[8192];

try (InputStream input = socket.getInputStream()) {
    int count;
    while ((count = input.read(bytes)) != -1) {
        parser.accept(bytes, 0, count);
    }
}
~~~

Không truyền bytes.length cho parser nếu count nhỏ hơn buffer. Phần sau count không thuộc dữ liệu mới nhận và có thể còn dữ liệu cũ từ lần đọc trước.

### 2.2. SocketChannel.read

Với SocketChannel:

- Giá trị dương: số byte đã đọc và buffer position tăng tương ứng.
- Giá trị 0: hiện chưa đọc được byte nào, thường gặp với non-blocking channel; cũng có thể xảy ra khi buffer không còn remaining.
- Giá trị -1: peer đã đóng output của kết nối, tức EOF ở chiều đọc.

Ở blocking SocketChannel, read thường chờ đến khi có dữ liệu, EOF hoặc lỗi, nhưng không có nghĩa nó phải lấp đầy buffer. Một lần read có thể trả ngay khi chỉ nhận được một phần dữ liệu.

Ở non-blocking SocketChannel, read trả 0 khi hiện không có dữ liệu để đọc. Không coi 0 là EOF và không lặp bận liên tục; đăng ký OP_READ với Selector rồi tiếp tục khi socket sẵn sàng.

### 2.3. EOF không đồng nghĩa cả socket đã đóng

TCP hỗ trợ half-close. Khi peer đóng chiều gửi, phía local có thể nhận EOF khi đọc nhưng vẫn có thể gửi dữ liệu ở chiều ngược lại nếu protocol cho phép.

Ví dụ peer gửi xong request rồi shutdown output; server đọc -1 nhưng vẫn có thể gửi response. Chỉ đóng toàn bộ socket khi giao thức và lifecycle xác định không còn chiều nào cần sử dụng.

## 3. Ý nghĩa giá trị trả về của write

Một lần ghi không nhất thiết gửi hết buffer.

Với WritableByteChannel.write(ByteBuffer):
- Giá trị dương: số byte đã ghi; buffer position tăng tương ứng.
- Giá trị 0: chưa ghi được byte nào trong lần gọi đó.
- Giá trị âm không phải kết quả thông thường của write channel; lỗi được báo bằng exception.

Với SocketChannel non-blocking, write thường trả 0 hoặc một phần khi send buffer của hệ điều hành chưa còn đủ chỗ. Với blocking channel, write có thể chờ nhưng vẫn không nên dựa vào một lần gọi để tiêu thụ hết buffer. Socket.getOutputStream().write không trả số byte; nếu nó ném IOException, caller thường không biết chính xác bao nhiêu byte đã được đẩy xuống tầng dưới trước lỗi.

~~~java
static void writeFully(SocketChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written == 0) {
            // Helper này coi zero progress là lỗi; non-blocking dùng Selector.
            throw new IOException("write made no progress");
        }
    }
}
~~~

Đây là helper cho tình huống blocking có giới hạn và muốn báo lỗi khi không tiến triển. SocketChannel.write thông thường trả số byte không âm; lỗi đóng kết nối được báo bằng IOException. Với non-blocking channel, không dùng vòng lặp này để chờ; giữ buffer trong outbound queue và tiếp tục khi có OP_WRITE.

### 3.1. Không tạo lại buffer từ đầu sau partial write

Giả sử buffer có 1.000 byte và lần write đầu gửi được 350 byte. Position của buffer đã là 350. Lần sau phải tiếp tục từ position hiện tại để gửi 650 byte còn lại.

Nếu gọi rewind hoặc tạo buffer mới từ toàn bộ payload, 350 byte đầu có thể bị gửi lặp. TCP không biết đó là byte trùng của cùng message; peer sẽ nhận chúng như dữ liệu mới trong stream.

### 3.2. Một write thành công không phải application acknowledgement

Khi SocketChannel.write trả về số byte dương, điều đó chỉ cho biết byte đã được chấp nhận vào tầng gửi của hệ điều hành theo semantics của API. Nó không chứng minh peer đã nhận, parse hoặc commit nghiệp vụ.

Nếu cần xác nhận xử lý, protocol ứng dụng phải có response/acknowledgement tương ứng. TCP ACK ở tầng transport không thay thế acknowledgement nghiệp vụ.

## 4. ByteBuffer và trạng thái position/limit/capacity

ByteBuffer có ba thuộc tính quan trọng:

- capacity: tổng dung lượng buffer.
- limit: ranh giới đọc hoặc ghi hiện tại.
- position: vị trí tiếp theo sẽ đọc hoặc ghi.

Các thao tác flip, clear và compact thay đổi trạng thái này. Dùng sai thứ tự có thể khiến parser bỏ byte hoặc gửi lại byte cũ.

### 4.1. Write mode và read mode

Khi nhận dữ liệu từ channel, buffer ở write mode:
- position chỉ vị trí tiếp theo để channel ghi byte.
- limit thường bằng capacity.
- remaining là vùng trống còn lại.

Sau khi read, gọi flip để chuyển sang read mode:
- limit được đặt bằng position cũ, tức cuối vùng dữ liệu vừa nhận.
- position trở về 0.
- Consumer đọc từ đầu đến limit.

Sau khi consumer xử lý xong, gọi clear nếu bỏ toàn bộ dữ liệu, hoặc compact nếu còn byte chưa xử lý.

### 4.2. Chu trình clear -> read -> flip -> consume -> compact

~~~java
ByteBuffer buffer = ByteBuffer.allocate(16 * 1024);

while (channel.isOpen()) {
    int count = channel.read(buffer);

    if (count < 0) {
        break;
    }
    if (count == 0) {
        throw new IOException("blocking read made no progress or buffer has no remaining space");
    }

    buffer.flip();
    parser.consumeAvailable(buffer);
    buffer.compact();
}
~~~

Ý nghĩa:
1. read ghi byte vào vùng từ position đến limit.
2. flip đưa buffer sang read mode.
3. parser lấy các frame hoàn chỉnh.
4. compact giữ lại phần byte chưa đủ frame, dời chúng về đầu buffer và đặt position ngay sau phần còn lại.
5. Lần read kế tiếp ghi tiếp vào vùng trống.

Với non-blocking channel, không spin khi read trả 0. Cần quản lý OP_READ và lịch xử lý theo Selector.

### 4.3. compact khác clear

clear đặt position về 0 và limit về capacity; dữ liệu cũ bị coi là không còn hợp lệ. compact giữ lại các byte còn lại từ position đến limit, chuyển chúng về đầu buffer, rồi đặt position sau phần dữ liệu được giữ.

Nếu parser chưa đủ một frame mà gọi clear, phần byte đó bị mất. Nếu parser đã consume hết dữ liệu mà chỉ compact, thao tác vẫn đúng nhưng có thể không cần thiết; clear đơn giản hơn khi không còn byte pending.

## 5. Framing: biết khi nào đã nhận đủ một message

TCP không cung cấp ranh giới message. Protocol ứng dụng cần định nghĩa cách nhận biết frame hoàn chỉnh.

Các chiến lược thường gặp:

| Cách framing | Cách xác định message | Điểm cần lưu ý |
| --- | --- | --- |
| Fixed length | Mỗi frame có độ dài cố định | Dễ parse nhưng có thể lãng phí |
| Length-prefixed | Header chứa payload length | Phải kiểm tra length trước khi cấp phát |
| Delimiter-based | Kết thúc bằng delimiter như newline | Escape delimiter và giới hạn frame |
| Connection-close delimited | EOF kết thúc message | Không phù hợp khi cần tái sử dụng connection |
| Multiplexed protocol | Stream ID và frame header | Cần quản lý trạng thái từng stream |

### 5.1. Length-prefixed frame

Một protocol đơn giản có header 4 byte chứa độ dài payload:

~~~text
+----------------------+----------------------+
| length: 4 bytes      | payload: N bytes     |
+----------------------+----------------------+
~~~

Parser phải:
1. Chờ đủ 4 byte header.
2. Đọc length theo byte order đã quy định.
3. Kiểm tra length không âm và không vượt maximum frame size.
4. Chờ đủ N byte payload.
5. Phát frame hoàn chỉnh.
6. Tiếp tục parse frame tiếp theo nếu buffer còn dữ liệu.

Không cấp phát mảng theo length trước khi kiểm tra giới hạn. Header không tin cậy có thể khai báo kích thước cực lớn để gây memory exhaustion.

### 5.2. Ví dụ parser incremental

~~~java
final class LengthPrefixedParser {
    private static final int HEADER_BYTES = Integer.BYTES;
    private static final int MAX_FRAME_BYTES = 1024 * 1024;

    void consume(ByteBuffer input, Consumer<byte[]> frames) {
        while (input.remaining() >= HEADER_BYTES) {
            input.mark();
            int length = input.getInt();

            if (length < 0 || length > MAX_FRAME_BYTES) {
                throw new IllegalArgumentException("invalid frame length");
            }

            if (input.remaining() < length) {
                input.reset();
                return;
            }

            byte[] payload = new byte[length];
            input.get(payload);
            frames.accept(payload);
        }
    }
}
~~~

Parser này giả định input là buffer chứa dữ liệu liên tục và caller sẽ compact phần còn lại sau khi consume. mark/reset giúp quay về đầu header nếu payload chưa đủ. Byte order mặc định của ByteBuffer là BIG_ENDIAN; nếu protocol dùng thứ tự khác, đặt order rõ ràng.

Trong production cần xác định hành vi với frame length bằng 0, lỗi protocol, allocation limit tổng, và callback frames có thể ném exception. Không để consumer giữ input buffer sau khi parser compact hoặc tái sử dụng nó.

### 5.3. Một buffer có thể chứa nhiều frame

Nếu buffer chứa hai frame hoàn chỉnh và một phần frame thứ ba, parser cần phát hai frame rồi giữ lại byte của frame thứ ba. Không dừng sau frame đầu và clear buffer; cũng không phát frame thứ ba khi chưa đủ payload.

Parser incremental phải có thể xử lý:
- Header bị chia qua nhiều lần read.
- Payload bị chia qua nhiều lần read.
- Nhiều frame trong cùng một lần read.
- Frame tiếp theo bắt đầu ngay sau frame trước.
- EOF giữa header hoặc payload.

### 5.4. EOF giữa frame là dữ liệu không hoàn chỉnh

Nếu peer gửi EOF khi parser đang chờ thêm byte để hoàn tất header hoặc payload, đó thường là truncated frame theo protocol length-prefixed. Không coi phần dữ liệu đã nhận là message hoàn chỉnh.

Nếu protocol định nghĩa EOF là kết thúc hợp lệ, parser phải biết connection-close-delimited semantics. Với protocol persistent connection, EOF giữa frame thường là lỗi protocol và cần ghi nhận số byte thiếu.

## 6. Đọc dữ liệu theo chunk mà không làm mất byte

Với buffer cố định, parser có thể giữ phần dữ liệu chưa tiêu thụ qua nhiều lần read.

~~~java
ByteBuffer inputBuffer = ByteBuffer.allocate(64 * 1024);

while (true) {
    int count = socketChannel.read(inputBuffer);

    if (count < 0) {
        inputBuffer.flip();
        parser.endOfInput(inputBuffer);
        break;
    }

    if (count == 0) {
        throw new IOException("blocking read made no progress or buffer has no remaining space");
    }

    inputBuffer.flip();
    parser.consumeAvailable(inputBuffer);
    inputBuffer.compact();
}
~~~

Đoạn mã minh họa vòng đọc blocking và trạng thái buffer, chưa phải event loop non-blocking hoàn chỉnh. Nếu blocking read trả 0 vì buffer không còn remaining, parser chưa giải phóng được chỗ; hãy kiểm tra frame limit hoặc lỗi parser. Với non-blocking channel, khi read trả 0 phải thoát callback để selector chờ OP_READ, không lặp tiếp. Nếu inputBuffer đầy mà parser vẫn không thể consume thêm byte, frame có thể lớn hơn buffer hoặc parser bị lỗi. Cần phát hiện trường hợp này và báo frame quá lớn/protocol error.

### 6.1. Không để parser giữ ByteBuffer dùng lại

Nếu parser lưu một slice hoặc duplicate của buffer rồi caller compact và ghi đè vùng nhớ, dữ liệu parser đang giữ có thể thay đổi. Nếu cần giữ payload sau callback, copy đúng vùng dữ liệu hoặc chuyển ownership của buffer theo một pool có lifecycle rõ ràng.

Slice/duplicate tạo view chia sẻ nội dung, không tự copy byte. Điều này quan trọng với direct buffer hoặc buffer pool vì use-after-recycle có thể làm dữ liệu của message bị thay đổi.

## 7. Ghi frame qua socket: giữ outbound state

Outbound message thường được encode thành ByteBuffer rồi đưa vào queue. Với non-blocking I/O, queue giữ các buffer chưa gửi hết; mỗi lần OP_WRITE báo socket writable, writer tiếp tục từ position hiện tại.

~~~java
Deque<ByteBuffer> outbound = new ArrayDeque<>();

void enqueue(ByteBuffer frame) {
    outbound.addLast(frame);
}

void onWritable(SocketChannel channel) throws IOException {
    while (!outbound.isEmpty()) {
        ByteBuffer current = outbound.peekFirst();
        int written = channel.write(current);

        if (current.hasRemaining()) {
            if (written == 0) {
                return;
            }
            return;
        }

        outbound.removeFirst();
    }
}
~~~

Mẫu này giữ buffer trong queue đến khi position chạm limit. Khi còn byte chưa gửi, callback kết thúc và chờ lần writable tiếp theo. Khi frame hoàn tất, mới remove buffer và chuyển sang frame tiếp theo.

Trong event loop thực tế, nếu queue còn dữ liệu thì giữ OP_WRITE; khi queue rỗng thì bỏ OP_WRITE để tránh selector liên tục báo writable và làm CPU quay vòng.

### 7.1. Không xóa buffer khi mới write một phần

Chỉ remove buffer khỏi outbound queue khi hasRemaining trả false. Nếu remove sau một lần write bất kể số byte, phần còn lại bị mất.

Nếu write trả 0, giữ nguyên buffer và chờ readiness. Không rewind, không tạo lại buffer từ payload gốc và không enqueue lại toàn frame.

### 7.2. Nhiều buffer cho một frame

Một frame có thể được biểu diễn bằng header và payload ở hai buffer. GatheringByteChannel.write(ByteBuffer[]) có thể ghi nhiều buffer trong một lần gọi nhưng vẫn có thể ghi một phần tổng dữ liệu.

Phải giữ position của từng buffer và tiếp tục từ buffer đầu tiên còn remaining. Không giả định gathering write tiêu thụ hết toàn bộ mảng buffer.

## 8. Non-blocking I/O và Selector

Non-blocking SocketChannel cho phép read/write trả về nhanh khi hiện chưa có khả năng tiến triển. Selector thông báo channel sẵn sàng cho một thao tác như accept, connect, read hoặc write.

### 8.1. OP_READ

Đăng ký OP_READ khi ứng dụng sẵn sàng nhận thêm byte. Khi selector báo readable:
- Gọi read vào buffer có remaining.
- Nếu đọc dương, chuyển dữ liệu cho parser.
- Nếu đọc 0, không có byte mới ở thời điểm đó.
- Nếu đọc -1, xử lý EOF/half-close.
- Nếu buffer đầy mà parser không giải phóng được chỗ, tạm dừng OP_READ hoặc báo frame quá lớn.

### 8.2. OP_WRITE

Socket thường writable trong phần lớn thời gian khi send buffer còn chỗ. Nếu luôn đăng ký OP_WRITE, selector có thể liên tục đánh thức event loop ngay cả khi không có dữ liệu cần gửi.

Chỉ bật OP_WRITE khi outbound queue có byte pending. Khi tất cả buffer đã gửi hết, xóa OP_WRITE khỏi interestOps.

### 8.3. Không busy-spin khi read/write trả 0

Không dùng vòng lặp while để gọi read/write liên tục trên non-blocking channel khi kết quả bằng 0. Điều đó có thể tiêu thụ CPU mà không tạo tiến triển.

Thay vào đó:
- Giữ trạng thái buffer.
- Đăng ký interest phù hợp.
- Quay lại selector.
- Tiếp tục khi readiness event xuất hiện.
- Dùng deadline và cancellation để tránh connection chờ vô hạn.

### 8.4. Readiness không bảo đảm toàn bộ dữ liệu sẵn sàng

Readable chỉ có nghĩa thao tác read có thể tiến triển mà không block theo semantics của channel. Nó không bảo đảm một frame hoàn chỉnh hoặc một buffer đầy.

Writable cũng chỉ có nghĩa có thể ghi một lượng byte mà không block; không bảo đảm toàn bộ outbound queue được gửi.

## 9. Backpressure và giới hạn outbound buffer

Nếu producer tạo response nhanh hơn socket gửi đi, outbound queue sẽ tăng. Mỗi ByteBuffer giữ payload trên heap hoặc direct memory. Nếu queue không giới hạn, slow client có thể làm memory tăng đến OOM.

Cần giới hạn:
- Tổng byte outbound đang chờ trên mỗi connection.
- Tổng byte outbound toàn server.
- Số connection có backlog lớn.
- Kích thước frame tối đa.
- Thời gian connection giữ dữ liệu pending.
- Số writer/encoder đồng thời.

### 9.1. Watermark theo byte

Có thể đặt high-water và low-water mark:
- Khi outbound bytes vượt high-water, tạm dừng nhận request mới hoặc giảm tốc producer.
- Khi queue giảm xuống low-water, cho phép đọc/nhận tiếp.
- Nếu vượt hard limit, từ chối request, đóng connection hoặc trả lỗi theo protocol.

Dùng hai ngưỡng giúp tránh bật/tắt đọc liên tục quanh một điểm.

### 9.2. Backpressure hai chiều

Nếu server không thể xử lý request nhanh, nó có thể ngừng đọc socket tạm thời để TCP receive window làm peer chậm lại. Nhưng điều này chỉ hiệu quả nếu framework không buffer toàn bộ request trước đó.

Nếu outbound queue đầy, có thể dừng tạo response mới hoặc từ chối công việc mới. Không nên tiếp tục tạo ByteBuffer lớn rồi hy vọng socket sẽ gửi kịp.

### 9.3. Per-connection và global budget

Giới hạn per-connection ngăn một client chiếm toàn bộ memory; global budget bảo vệ tổng memory của process. Cần cả hai vì hàng nghìn connection mỗi connection nằm dưới ngưỡng riêng vẫn có thể cộng lại thành lượng lớn.

## 10. EOF, half-close và đóng socket

Khi read trả -1, peer đã kết thúc chiều gửi. Đây không nhất thiết là lỗi. Protocol có thể cho phép server gửi response cuối cùng rồi mới đóng socket.

Socket hỗ trợ shutdownInput và shutdownOutput để đóng một chiều:
- shutdownOutput báo không gửi thêm byte ở chiều local.
- shutdownInput ngừng nhận dữ liệu ở chiều local.
- close giải phóng socket và cả hai chiều theo lifecycle của socket.

Không gọi close ngay khi nhận EOF nếu protocol yêu cầu gửi response sau khi client kết thúc request. Ngược lại, không giữ socket mở vô hạn sau khi cả hai chiều đã hoàn tất.

### 10.1. EOF giữa frame

Nếu EOF đến khi parser còn giữ byte header/payload chưa đủ, đánh dấu connection kết thúc với frame không hoàn chỉnh. Ghi số byte đã nhận và số byte cần thêm nếu biết. Không phát frame lỗi như một message hợp lệ.

### 10.2. FIN khác reset

EOF thường phản ánh peer đóng output một cách có trật tự. Connection reset thường được báo qua IOException như Connection reset hoặc Broken pipe tùy OS/API. Reset có thể xảy ra sau khi một phần dữ liệu đã được gửi hoặc nhận.

Khi connection lỗi, không suy ra rằng peer chưa nhận byte nào. Với operation có side effect, cần application-level idempotency key hoặc acknowledgement để xử lý retry an toàn.

## 11. Timeout và giới hạn thời gian không tiến triển

Một socket có thể mở nhưng không trao đổi dữ liệu trong thời gian dài. Cần đặt timeout theo loại thao tác và deadline tổng.

Với java.net.Socket, SO_TIMEOUT áp dụng cho blocking read trên InputStream; nó không phải timeout chung cho mọi thao tác socket. Với non-blocking SocketChannel, timeout thường được quản lý ở tầng ứng dụng qua timestamp/deadline và Selector.

Các timeout nên xem xét:
- Connect timeout.
- Read idle timeout.
- Write progress timeout.
- Tổng request/connection deadline.
- Time-to-live của connection.
- Timeout chờ outbound queue drain.
- Timeout handshake TLS nếu có.

Nếu một write liên tục không tiến triển, không giữ buffer và connection vô hạn. Sau deadline, đóng/cancel theo policy và giải phóng memory thuộc connection.

## 12. Charset và dữ liệu text chia giữa các lần read

UTF-8 dùng số byte biến đổi cho mỗi ký tự. Một lần read có thể kết thúc giữa một chuỗi byte của ký tự. Nếu tạo String riêng cho từng chunk, decoder có thể thay byte chưa hoàn chỉnh bằng ký tự thay thế hoặc báo lỗi.

Dùng InputStreamReader/BufferedReader hoặc CharsetDecoder giữ trạng thái qua nhiều chunk. Với CharsetDecoder:
- Giữ lại byte chưa đủ tạo ký tự hoàn chỉnh.
- Decode phần có thể xử lý.
- Khi EOF, gọi decode với endOfInput=true.
- Flush decoder để hoàn tất trạng thái.
- Xử lý malformed/unmappable input theo policy.

Không decode từng chunk độc lập nếu chunk boundary không trùng character boundary.

## 13. TLS và tầng framing bổ sung

Khi dùng TLS, ứng dụng làm việc với SSLEngine hoặc SSLSocket thay vì trực tiếp xem byte TCP là plaintext. TLS có record framing riêng; một lần socket read có thể chỉ chứa một phần TLS record hoặc nhiều record. Một lần unwrap có thể cần thêm network bytes hoặc application buffer space.

Với SSLEngine:
- Quản lý netIn, netOut và appIn/appOut buffer riêng.
- Theo dõi trạng thái handshake.
- Xử lý BUFFER_UNDERFLOW khi cần thêm network data.
- Xử lý BUFFER_OVERFLOW khi application buffer không đủ.
- Tiếp tục wrap/unwrap theo trạng thái và kết quả handshake.
- Không bỏ byte còn lại khi compact/flip buffer.
- Đóng outbound/inbound theo TLS close_notify semantics khi phù hợp.

Không áp dụng parser application trực tiếp lên encrypted network bytes. Giải mã TLS trước, sau đó mới parse protocol application. Các giới hạn buffer và timeout vẫn cần được áp dụng cho cả hai tầng.

## 14. Thread-safety và ownership của buffer

SocketChannel hỗ trợ một thread đọc và một thread ghi đồng thời theo hợp đồng của API, nhưng không nên để nhiều thread cùng đọc hoặc cùng ghi tùy tiện trên một channel. ByteBuffer bản thân không thread-safe.

Nếu event loop sở hữu channel:
- Event loop là owner của read/write state.
- Thread khác gửi outbound message qua queue an toàn.
- Chỉ event loop thay đổi position/limit của buffer đang gửi.
- Buffer chỉ được recycle sau khi write hoàn tất hoặc connection đã đóng và không còn consumer.
- Không cho producer sửa byte array sau khi wrap thành ByteBuffer nếu writer còn dùng.

Nếu dùng direct buffer pool, quản lý reference count hoặc ownership transfer để không tái sử dụng buffer khi socket chưa gửi hết.

## 15. Retry và tính đúng đắn của dữ liệu

Khi lỗi xảy ra giữa một frame:
- Có thể peer đã nhận một prefix.
- Có thể peer đã nhận toàn bộ nhưng acknowledgement bị mất.
- Có thể local buffer còn byte chưa gửi.
- Connection có thể đã reset và không thể tiếp tục cùng TCP stream.

Không thể chỉ reconnect rồi gửi lại toàn frame mà bảo đảm không trùng side effect. Protocol cần xác định request ID, sequence number, idempotency key hoặc acknowledgement.

### 15.1. Retry ở tầng application

Một thiết kế có thể:
1. Gán unique request ID cho operation.
2. Gửi frame có request ID.
3. Peer xử lý idempotently hoặc ghi nhận request ID đã xử lý.
4. Peer gửi acknowledgement chứa request ID.
5. Client chỉ retry khi policy cho phép và cùng request ID.
6. Peer trả lại kết quả cũ nếu nhận duplicate.

TCP bảo đảm thứ tự byte trong một connection, không bảo đảm exactly-once execution của nghiệp vụ qua reconnect.

### 15.2. Không bỏ phần buffer chưa gửi khi reconnect

Khi connection cũ đóng, buffer pending không thể đơn giản tiếp tục ghi vào socket mới nếu protocol không có cơ chế resume. Phải xác định operation đã được peer nhận đến đâu và retry theo application protocol. Giữ lại ByteBuffer chỉ giữ dữ liệu local; nó không cho biết peer đã commit bao nhiêu.

## 16. Metrics và chẩn đoán

Theo dõi trạng thái I/O và buffer ở cấp connection:

| Metric | Ý nghĩa | Dấu hiệu bất thường |
| --- | --- | --- |
| Bytes read/written | Throughput thực tế | Tốc độ giảm hoặc lệch với workload |
| Partial read/write count | Số lần xử lý nhiều lượt | Tăng mạnh có thể phản ánh tải/socket pressure |
| Zero-progress count | Read/write trả 0 | Non-blocking channel chờ readiness lâu |
| Inbound buffer bytes | Byte đã nhận nhưng chưa parse | Parser backlog tăng |
| Outbound queued bytes | Byte đang chờ gửi | Slow client hoặc network congestion |
| Oldest outbound age | Tuổi buffer chờ lâu nhất | Write progress bị đình trệ |
| Frame parse errors | Header/length/EOF sai | Protocol mismatch hoặc client lỗi |
| Connection reset/EOF | Kết thúc kết nối | Client disconnect hoặc network fault |
| Selector wakeups | Tần suất event loop | Busy loop hoặc OP_WRITE luôn bật |
| Open connections | Số socket đang mở | Tiến gần FD/connection budget |
| Buffer pool usage | Heap/direct buffer đã mượn | Leak hoặc thiếu buffer capacity |

Ghi metric tổng hợp thay vì log từng read/write nhỏ. Khi lỗi, ghi connection ID, peer, frame/request ID, buffer position/limit, byte count và deadline; không ghi payload nhạy cảm.

## 17. Quy trình xử lý partial I/O

Khi phát hiện message thiếu hoặc write không hoàn tất:

1. Xác định API đang dùng: InputStream/OutputStream hay SocketChannel.
2. Ghi giá trị read/write trả về và buffer position/limit.
3. Xác định channel blocking hay non-blocking.
4. Kiểm tra parser đang chờ header hay payload.
5. Xác nhận framing và maximum frame length.
6. Nếu read trả 0 trên non-blocking channel, chờ OP_READ.
7. Nếu write còn remaining, giữ buffer trong outbound queue và chờ OP_WRITE.
8. Nếu EOF giữa frame, đánh dấu truncated input.
9. Nếu connection reset, xác định operation có thể đã được peer nhận hay chưa.
10. Kiểm tra queue bytes, buffer pool và connection budget.
11. Áp dụng deadline, cancellation và cleanup.
12. Retry chỉ khi protocol có idempotency/acknowledgement phù hợp.

## 18. Ví dụ event loop quản lý outbound queue

Ví dụ giản lược dưới đây thể hiện cách giữ buffer đến khi gửi hết:

~~~java
final class ConnectionState {
    private final Deque<ByteBuffer> outbound = new ArrayDeque<>();
    private long queuedBytes;
    private final long maxQueuedBytes = 4L * 1024 * 1024;

    void enqueue(ByteBuffer frame) {
        int bytes = frame.remaining();
        if (bytes > maxQueuedBytes - queuedBytes) {
            throw new IllegalStateException("outbound budget exceeded");
        }
        outbound.addLast(frame);
        queuedBytes += bytes;
    }

    void writeReady(SocketChannel channel) throws IOException {
        while (!outbound.isEmpty()) {
            ByteBuffer current = outbound.peekFirst();
            int written = channel.write(current);
            queuedBytes -= written;

            if (current.hasRemaining()) {
                if (written == 0) {
                    return;
                }
                return;
            }

            outbound.removeFirst();
        }
    }

    boolean hasPendingWrites() {
        return !outbound.isEmpty();
    }
}
~~~

Ví dụ giả định enqueue và writeReady được gọi tuần tự bởi một event loop duy nhất. Nếu nhiều thread có thể gọi enqueue, cần queue thread-safe hoặc chuyển lệnh enqueue về event loop. queuedBytes phải luôn không âm. Không cho producer sửa buffer sau khi enqueue.

Sau mỗi lần enqueue, bật OP_WRITE. Khi hasPendingWrites trả false, bỏ OP_WRITE. Nếu writeReady trả về khi buffer còn remaining, giữ OP_WRITE để selector gọi lại khi socket writable.

Production còn cần:
- Hard limit toàn server ngoài per-connection limit.
- Maximum frame size và validation trước enqueue.
- Deadline cho outbound pending.
- Xử lý IOException và connection close để giải phóng toàn bộ queued buffers.
- Ownership/release nếu buffer đến từ pool.
- Không cập nhật queuedBytes từ nhiều thread nếu không đồng bộ.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Giả định một read nhận một message | Parser xử lý frame thiếu hoặc ghép sai | Dùng framing và incremental parser |
| Coi read trả ít byte là EOF | Bỏ phần còn lại của message | Chỉ -1 mới là EOF theo API |
| Coi read trả 0 là EOF | Đóng connection sai | Non-blocking: chờ OP_READ |
| Giả định một write gửi hết buffer | Mất phần còn lại | Giữ buffer và tiếp tục từ position |
| Rewind sau partial write | Gửi lặp prefix | Không reset position |
| Remove buffer sau một lần write | Mất byte chưa gửi | Chỉ remove khi hết remaining |
| Luôn bật OP_WRITE | Selector wakeup liên tục, CPU tăng | Chỉ bật khi outbound queue có dữ liệu |
| Clear buffer khi parser còn frame thiếu | Mất byte đầu frame | compact để giữ phần chưa consume |
| Decode UTF-8 theo từng chunk độc lập | Hỏng ký tự ở chunk boundary | CharsetDecoder giữ trạng thái |
| Queue outbound không giới hạn | Slow client gây memory exhaustion | Per-connection và global byte budget |
| Retry toàn frame sau reset | Duplicate side effect | Request ID, idempotency và acknowledgement |
| Đóng socket ngay khi read EOF | Không gửi được response sau half-close | Theo dõi hai chiều và protocol state |
| Chia sẻ ByteBuffer giữa nhiều thread | Position/limit race và dữ liệu hỏng | Một owner cho buffer đang I/O |

## 20. Checklist thiết kế

- [ ] Xác định protocol framing; không dựa vào kích thước read.
- [ ] Dùng số byte thực tế trả về từ read.
- [ ] Phân biệt 0, EOF (-1) và IOException.
- [ ] Giữ trạng thái parser qua nhiều lần read.
- [ ] Dùng flip/compact/clear đúng với buffer mode.
- [ ] Kiểm tra frame length trước khi cấp phát.
- [ ] Xử lý EOF giữa header/payload như frame không hoàn chỉnh nếu protocol yêu cầu.
- [ ] Giữ buffer outbound đến khi hasRemaining là false.
- [ ] Không rewind hoặc enqueue lại toàn frame sau partial write.
- [ ] Với non-blocking I/O, dùng Selector thay cho busy loop.
- [ ] Chỉ bật OP_WRITE khi có dữ liệu pending.
- [ ] Giới hạn outbound bytes theo connection và toàn server.
- [ ] Có read/write progress timeout và connection deadline.
- [ ] Phân biệt EOF, half-close và connection reset.
- [ ] Thiết kế idempotency/acknowledgement cho retry qua reconnect.
- [ ] Quản lý ownership và thread-safety của ByteBuffer.
- [ ] Theo dõi queue age, partial I/O, zero progress và connection count.

Đọc ghi socket tin cậy đòi hỏi ứng dụng quản lý tiến độ thay vì giả định mỗi lần gọi API hoàn tất một message. TCP chỉ cung cấp byte stream; parser phải giữ phần frame chưa đủ, writer phải giữ position của buffer chưa gửi, còn Selector quyết định khi nào non-blocking I/O có thể tiếp tục. Khi framing, buffer lifecycle, backpressure, timeout và acknowledgement được thiết kế cùng nhau, ứng dụng tránh mất/lặp byte, giữ memory trong giới hạn và xử lý connection chậm hoặc bị ngắt một cách có kiểm soát.
