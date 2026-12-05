# ByteBuffer position, limit, capacity và vòng đời tái sử dụng

## 1. ByteBuffer là vùng nhớ có trạng thái

Java NIO ByteBuffer cung cấp một vùng nhớ byte có kích thước cố định cùng một số con trỏ trạng thái để đọc, ghi và chuyển giao dữ liệu giữa các bước xử lý. Buffer thường được dùng với SocketChannel, FileChannel, AsynchronousFileChannel, parser giao thức, codec và các pipeline streaming.

Ba thuộc tính cần hiểu rõ là:

- capacity: tổng số byte mà buffer có thể chứa; giá trị này cố định sau khi tạo.
- limit: ranh giới hiện tại mà thao tác đọc/ghi không được vượt qua.
- position: vị trí tiếp theo sẽ được đọc hoặc ghi.

Ngoài ra, buffer có mark tùy chọn để ghi nhớ một position và quay lại sau đó.

Trong module RUNTIME_RESOURCE_MANAGEMENT, ByteBuffer liên quan trực tiếp tới heap, direct memory, socket, file I/O, streaming và pool ngoài JDBC. Dùng buffer sai state có thể làm mất byte, đọc nhầm dữ liệu cũ, ghi thiếu dữ liệu hoặc giữ vùng nhớ lâu hơn cần thiết.

Bài này giải thích invariant của position/limit/capacity, các chuyển trạng thái read/write, flip/clear/rewind/compact/mark, thao tác tương đối và tuyệt đối, partial I/O, view buffer, tái sử dụng trong pool và cách kiểm thử vòng đời.

## 2. Ba invariant của ByteBuffer

Với mọi ByteBuffer hợp lệ:

    0 <= position <= limit <= capacity

Ba giá trị này có quan hệ chặt chẽ:

- capacity không thay đổi sau khi buffer được tạo.
- limit không thể lớn hơn capacity.
- position không thể lớn hơn limit.
- remaining bằng limit trừ position.
- hasRemaining() trả true khi position nhỏ hơn limit.

Ví dụ:

    ByteBuffer buffer = ByteBuffer.allocate(16);

Ngay sau khi tạo:

| Thuộc tính | Giá trị |
|---|---:|
| capacity | 16 |
| limit | 16 |
| position | 0 |
| remaining | 16 |

Buffer đang có thể nhận tối đa 16 byte bằng thao tác ghi tương đối.

Sau khi ghi 5 byte:

    buffer.put(new byte[] { 10, 20, 30, 40, 50 });

State trở thành:

| Thuộc tính | Giá trị |
|---|---:|
| capacity | 16 |
| limit | 16 |
| position | 5 |
| remaining | 11 |

Position là vị trí kế tiếp để ghi. Nó không phải số byte đã được đọc từ channel hay số byte còn lại trên toàn bộ buffer.

## 3. Capacity là kích thước cố định

capacity xác định vùng chứa tối đa của buffer. ByteBuffer.allocate(1024) tạo buffer heap có capacity 1024 byte; ByteBuffer.allocateDirect(1024) tạo direct buffer có capacity tương tự nhưng vùng nhớ được cấp ngoài heap theo implementation của JVM.

Không thể tăng capacity của một ByteBuffer hiện có. Nếu cần vùng lớn hơn, phải tạo buffer mới và copy dữ liệu còn cần giữ, hoặc dùng một chiến lược chunked buffer.

Không nên cấp capacity bằng kích thước payload không giới hạn. Với nhiều request đồng thời, tổng memory gần đúng là số buffer đang sống nhân với capacity, cộng overhead và các vùng nhớ khác.

Ví dụ, 500 request mỗi request giữ direct buffer 1 MiB có thể giữ khoảng 500 MiB direct memory, chưa tính TLS, socket buffer, heap object và native allocation khác.

### 3.1. Chọn capacity theo workload

Buffer nhỏ làm tăng số lần đọc/ghi và syscall; buffer quá lớn làm tăng memory footprint và áp lực cache. Chọn kích thước bằng benchmark trên workload thực tế, cân nhắc:
- Kích thước frame hoặc record thường gặp.
- Throughput và latency mục tiêu.
- Số operation đồng thời.
- Heap/direct memory budget.
- Kích thước batch và downstream processing.
- Giới hạn payload tối đa.

Với payload lớn, xử lý theo chunk thường an toàn hơn việc cấp một buffer bằng toàn bộ payload.

## 4. Limit là ranh giới thao tác hiện tại

limit xác định vùng buffer đang được phép đọc hoặc ghi. Nó có thể nhỏ hơn capacity.

Ví dụ:

    ByteBuffer buffer = ByteBuffer.allocate(16);
    buffer.limit(8);

Buffer vẫn có capacity 16 nhưng chỉ 8 byte đầu thuộc vùng thao tác hiện tại. Thao tác relative get/put không thể vượt limit.

Đặt limit thấp hơn position sẽ làm position bị kéo xuống bằng limit. Mark nằm sau limit cũng bị loại bỏ.

Limit thường thay đổi khi chuyển giữa write mode và read mode:
- Khi ghi dữ liệu vào buffer, limit thường bằng capacity.
- Khi chuẩn bị đọc dữ liệu vừa ghi, flip() đặt limit bằng position hiện tại.

Limit không cho biết payload tổng cộng lớn bao nhiêu; nó chỉ là ranh giới của lần thao tác hiện tại.

## 5. Position là con trỏ thao tác tiếp theo

Relative operations sử dụng position hiện tại và tự tăng position sau thao tác thành công.

Ví dụ:

    ByteBuffer buffer = ByteBuffer.allocate(8);
    buffer.put((byte) 7);
    buffer.put((byte) 9);

Sau hai lần put, position bằng 2. Nếu gọi get() ngay, thao tác sẽ đọc từ position 2, không đọc lại byte ở index 0.

Một thao tác relative get/put có thể ném BufferUnderflowException hoặc BufferOverflowException nếu không đủ remaining.

Position giúp pipeline tiến dần qua dữ liệu mà không phải tự quản lý offset sau mỗi thao tác. Nhưng phải chuyển mode đúng trước khi đổi từ ghi sang đọc.

## 6. Write mode và read mode

Write mode nghĩa là buffer đang nhận dữ liệu. Ứng dụng thường ghi qua put() hoặc channel.read(buffer). Position tăng theo số byte được ghi vào buffer.

Read mode nghĩa là buffer đang cung cấp dữ liệu. Ứng dụng thường đọc qua get() hoặc channel.write(buffer). Position tăng theo số byte đã tiêu thụ.

Cùng một ByteBuffer được dùng cho cả hai hướng; flip(), clear() và compact() chuyển state giữa các giai đoạn.

### 6.1. Write mode

Buffer mới tạo đã ở state phù hợp để ghi:

    ByteBuffer buffer = ByteBuffer.allocate(32);
    buffer.put(header);
    buffer.put(payload);

Position cho biết số byte đã được đưa vào. Limit thường bằng capacity.

### 6.2. Chuyển sang read mode

Sau khi ghi xong, gọi:

    buffer.flip();

flip() đặt limit bằng position hiện tại, đưa position về 0 và loại bỏ mark. Giờ buffer chỉ cho phép đọc phần dữ liệu vừa ghi.

### 6.3. Đọc xong và chuẩn bị ghi lại

Nếu đã tiêu thụ toàn bộ dữ liệu, gọi:

    buffer.clear();

clear() đặt position về 0 và limit về capacity. Buffer sẵn sàng nhận dữ liệu mới.

clear() không xóa nội dung byte cũ. Nó chỉ reset metadata position/limit/mark.

## 7. flip(): kết thúc ghi, bắt đầu đọc

flip() là thao tác thường dùng nhất khi chuyển buffer từ write mode sang read mode.

Trước flip:
- position là số byte đã ghi.
- limit thường là capacity.

Sau flip:
- position bằng 0.
- limit bằng position cũ.
- remaining bằng số byte đã ghi.

Ví dụ:

    ByteBuffer buffer = ByteBuffer.allocate(8);
    buffer.put(new byte[] { 1, 2, 3 });
    buffer.flip();

State sau flip là position 0, limit 3, capacity 8. Các thao tác get() chỉ đọc ba byte đầu.

Nếu quên flip(), limit vẫn bằng capacity và position vẫn ở cuối dữ liệu vừa ghi. get() có thể đọc vùng chưa được ghi thay vì phần payload thực tế, hoặc trả dữ liệu cũ còn sót trong buffer.

Không gọi flip() nhiều lần liên tiếp khi chưa có lần ghi mới. Lần flip thứ hai sẽ đặt limit bằng position hiện tại, thường bằng 0 sau lần flip đầu, làm dữ liệu có vẻ biến mất.

## 8. clear(): reset state, không xóa dữ liệu

clear() đặt:

    position = 0
    limit = capacity
    mark = undefined

Nó không ghi số 0 vào vùng nhớ và không giải phóng buffer. Byte cũ vẫn tồn tại trong backing storage.

Điều này quan trọng khi buffer được tái sử dụng giữa nhiều request:
- Nếu code chỉ đọc tới limit, byte cũ ngoài limit không được đọc qua relative get.
- Nếu code dùng absolute access, slice, duplicate hoặc truyền vùng nhớ ra native code, dữ liệu cũ vẫn có thể bị quan sát.
- Nếu buffer chứa secret, clear() không phải thao tác zeroization.

Nếu policy bảo mật yêu cầu xóa dữ liệu, phải ghi đè vùng nhớ trước khi return buffer về pool. Với direct buffer, thao tác zero phải được thực hiện khi buffer và view còn hợp lệ.

## 9. rewind(): đọc lại từ đầu trong cùng read limit

rewind() đặt position về 0 và loại bỏ mark, nhưng giữ nguyên limit.

Dùng khi muốn đọc lại cùng vùng dữ liệu mà không thay đổi ranh giới:

    buffer.flip();
    consume(buffer);

    buffer.rewind();
    consumeAgain(buffer);

Khác clear(), rewind() không đặt limit về capacity. Nó phù hợp để đọc lại dữ liệu đã chuẩn bị, không phải để bắt đầu một lượt ghi mới.

## 10. compact(): giữ byte chưa xử lý và mở chỗ ghi tiếp

compact() hữu ích khi buffer có thể chứa một phần record chưa hoàn chỉnh ở cuối.

Trước compact:
- Buffer đang ở read mode.
- Dữ liệu chưa đọc nằm trong vùng từ position tới limit.

compact() copy phần remaining về đầu buffer, đặt position bằng số byte còn lại, đặt limit bằng capacity và loại bỏ mark.

Ví dụ:

    ByteBuffer buffer = ByteBuffer.allocate(16);
    buffer.put(new byte[] { 1, 2, 3, 4, 5, 6 });
    buffer.flip();

    buffer.get();
    buffer.get();

    buffer.compact();

Sau khi đọc hai byte đầu, bốn byte còn lại được dời về đầu buffer. Position bằng 4, limit bằng 16. Ứng dụng có thể ghi thêm dữ liệu từ position 4 mà vẫn giữ bốn byte chưa xử lý.

### 10.1. Khi nào dùng compact thay clear?

- Dùng clear() khi mọi byte hiện tại đã được tiêu thụ hoặc không cần giữ lại.
- Dùng compact() khi còn byte chưa xử lý và cần nhận thêm dữ liệu phía sau.

Nếu gọi clear() khi còn byte chưa đọc, dữ liệu đó bị bỏ khỏi vùng thao tác và có thể mất một phần frame hoặc record.

### 10.2. compact() có chi phí copy

compact() phải di chuyển remaining bytes trong backing storage. Nếu buffer thường xuyên giữ phần dư lớn, thao tác này có thể tốn CPU và memory bandwidth.

Với protocol parser, giữ phần dư nhỏ bằng cách giới hạn frame size và xử lý sớm. Nếu cần xử lý nhiều frame lớn, cân nhắc parser incremental hoặc cấu trúc ring buffer.

## 11. mark() và reset()

mark() ghi nhớ position hiện tại. reset() đưa position về mark gần nhất.

    buffer.mark();
    inspectHeader(buffer);

    buffer.reset();
    parseHeaderAgain(buffer);

Mark chỉ là một điểm khôi phục tạm thời, không phải snapshot dữ liệu. Nếu position bị đặt thấp hơn mark hoặc limit thay đổi làm mark không còn hợp lệ, mark bị loại bỏ. Các thao tác flip(), clear(), rewind() và compact() cũng loại bỏ mark.

Gọi reset() khi mark không còn hợp lệ sẽ ném InvalidMarkException.

Không dùng mark/reset như cơ chế rollback cho một parser phức tạp nếu parser còn thay đổi state bên ngoài buffer. Mark chỉ khôi phục position, không khôi phục các object hoặc side effect khác.

## 12. Relative access và absolute access

Relative access dùng position hiện tại và cập nhật position:

    byte first = buffer.get();
    buffer.put((byte) 42);

Absolute access chỉ định index rõ ràng và không thay đổi position:

    byte value = buffer.get(3);
    buffer.put(3, (byte) 42);

Index tuyệt đối vẫn phải nằm trong vùng được giới hạn bởi limit, không chỉ capacity. Nếu index ngoài giới hạn, thao tác ném IndexOutOfBoundsException.

Absolute access hữu ích khi đọc header ở offset cố định hoặc cập nhật một trường mà không làm thay đổi luồng đọc hiện tại. Tuy nhiên, nhiều thread ghi vào cùng backing storage qua absolute access vẫn có thể race.

## 13. Đọc từ channel: clear, read, flip, consume

Với FileChannel hoặc SocketChannel, read(buffer) chuyển byte từ channel vào buffer và tăng position theo số byte nhận được.

Chu trình đơn giản:

    ByteBuffer buffer = ByteBuffer.allocate(8192);

    int count = channel.read(buffer);
    if (count == -1) {
        handleEndOfStream();
    } else {
        buffer.flip();
        while (buffer.hasRemaining()) {
            processByte(buffer.get());
        }
        buffer.clear();
    }

Đoạn trên minh họa khi toàn bộ dữ liệu trong buffer được xử lý hết. Với non-blocking channel, read() trả 0 nghĩa là hiện chưa có byte để đọc; dừng vòng lặp và chờ OP_READ từ selector thay vì gọi read liên tục gây busy-spin.

### 13.1. Không giả định một lần read lấp đầy buffer

Một lần read có thể nhận ít byte hơn capacity. TCP là byte stream, không bảo toàn ranh giới message. Một lần read có thể nhận:
- Một phần header.
- Header và một phần body.
- Nhiều frame liên tiếp.
- Không có byte nào tại thời điểm non-blocking read.

Parser phải tích lũy đủ byte để xử lý một đơn vị protocol, đồng thời giữ phần dư bằng compact().

### 13.2. EOF và buffer còn dữ liệu

Nếu read() trả -1, channel đã báo EOF. Nhưng buffer có thể vẫn chứa byte đã đọc trước đó. Xử lý dữ liệu còn trong buffer trước khi kết thúc parser, rồi mới xử lý EOF/truncated frame theo protocol.

Không bỏ dữ liệu còn lại chỉ vì lần read cuối trả -1.

## 14. Ví dụ parser incremental dùng compact()

Một parser nhận frame có header 4 byte chứa độ dài payload có thể làm việc theo từng lượt:

    ByteBuffer buffer = ByteBuffer.allocate(64 * 1024);
    buffer.order(ByteOrder.BIG_ENDIAN); // Khớp thứ tự byte đã quy định trong protocol.

    // Gọi khi selector báo OP_READ; buffer đang ở write mode.
    int count = channel.read(buffer);
    if (count == -1) {
        buffer.flip();
        processCompleteFrames(buffer);
        if (buffer.hasRemaining()) {
            throw new EOFException("Truncated frame at end of stream");
        }
        return;
    }
    if (count == 0) {
        return; // Giữ nguyên buffer và chờ OP_READ tiếp theo.
    }

    buffer.flip();

    while (buffer.remaining() >= 4) {
        buffer.mark();
        int payloadLength = buffer.getInt();

        if (payloadLength < 0 || payloadLength > MAX_FRAME_SIZE) {
            throw new IOException("Invalid frame length");
        }

        if (buffer.remaining() < payloadLength) {
            buffer.reset();
            break;
        }

        processFrame(buffer, payloadLength);
    }

    buffer.compact();

Đây là khung minh họa chạy trong callback khi selector báo OP_READ. processFrame cần tiêu thụ chính xác payloadLength byte; processCompleteFrames cần parse mọi frame hoàn chỉnh còn lại khi EOF đến. Nếu parser đọc header nhưng chưa đủ payload, reset() đưa position về đầu header rồi compact() giữ nguyên toàn bộ frame chưa hoàn chỉnh cho lần read tiếp theo. Với buffer cố định, MAX_FRAME_SIZE phải không lớn hơn capacity trừ 4 byte header; nếu frame có thể lớn hơn, cần chiến lược tăng buffer có giới hạn hoặc parser chunked riêng, nếu không buffer có thể đầy và không còn chỗ nhận phần frame còn lại. Khi read() trả 0, giữ state buffer và quay về selector chờ OP_READ, không lặp read ngay.

Trong code production, cần xử lý EOF giữa frame, read trả 0 với non-blocking channel, frame length overflow và giới hạn payload. Không cấp buffer vô hạn theo độ dài do peer gửi.

## 15. Ghi ra channel: flip rồi xử lý partial write

Channel.write(buffer) đọc byte từ buffer và tăng position theo số byte đã ghi. Một lần write không bảo đảm ghi hết remaining bytes.

Ví dụ với blocking channel:

    buffer.flip();
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
    buffer.clear();

Với non-blocking SocketChannel, write có thể ghi một phần hoặc trả 0. Khi đó phải giữ phần còn lại và đăng ký/đợi OP_WRITE:

    buffer.flip();
    int written = channel.write(buffer);

    if (buffer.hasRemaining()) {
        registerWriteInterest(channel);
    } else {
        buffer.clear();
    }

Khi được báo có thể ghi tiếp, tiếp tục write từ position hiện tại. Chỉ clear() sau khi mọi byte đã được ghi hoặc khi policy quyết định bỏ phần còn lại.

### 15.1. compact() khi cần nối thêm dữ liệu

Nếu buffer đang có byte chưa ghi và producer cần append dữ liệu mới, compact() sẽ dời phần chưa ghi về đầu, rồi để position ở sau phần đó để ghi tiếp.

Không ghi đè phần remaining khi channel chưa tiêu thụ xong. Đó là một nguyên nhân phổ biến gây payload bị cắt hoặc trộn lẫn giữa các message.

## 16. Slice, duplicate và read-only view

ByteBuffer có thể tạo view để thao tác trên cùng backing storage:

- slice(): tạo buffer mới bắt đầu tại position hiện tại của buffer gốc và có capacity bằng remaining của buffer gốc.
- duplicate(): tạo buffer mới có cùng nội dung, position, limit, capacity và mark tương ứng tại thời điểm tạo.
- asReadOnlyBuffer(): tạo view không cho ghi qua view đó.

Các view có state position/limit độc lập nhưng thường chia sẻ backing storage và nội dung byte với buffer gốc.

### 16.1. Slice không copy dữ liệu

Ví dụ:

    buffer.position(4);
    buffer.limit(12);

    ByteBuffer slice = buffer.slice();

Slice có capacity 8 và index 0 của slice tương ứng index 4 của buffer gốc. Ghi vào slice làm thay đổi vùng nhớ mà buffer gốc nhìn thấy.

Nếu buffer gốc được return về pool trong khi slice vẫn được dùng, borrower mới có thể ghi đè dữ liệu slice đang đọc.

### 16.2. Duplicate không phải bản sao độc lập

duplicate() tạo state con trỏ riêng, nhưng byte storage vẫn được chia sẻ. Thay đổi position của duplicate không làm thay đổi position của buffer gốc; thay đổi byte qua duplicate có thể được nhìn thấy qua buffer gốc.

Không dùng duplicate() như cách copy payload để chuyển ownership sang thread khác.

### 16.3. Read-only view không bảo đảm dữ liệu bất biến

Read-only buffer ngăn ghi thông qua chính view đó. Nhưng buffer gốc hoặc view writable khác vẫn có thể thay đổi backing storage. Nếu cần snapshot bất biến, copy dữ liệu sang vùng nhớ do consumer sở hữu hoặc bảo đảm owner không mutate trong thời gian đọc.

### 16.4. Byte order của view

Khi xử lý trường nhiều byte như short, int hoặc long, đặt ByteOrder tường minh trên buffer/view dùng để parse. Không dựa vào giả định mọi view hoặc mọi đoạn code đều dùng cùng thứ tự byte.

## 17. Heap ByteBuffer và direct ByteBuffer

ByteBuffer.allocate() tạo buffer backed bởi byte array trên heap. Nó thuận tiện, dễ kiểm tra và thường phù hợp với xử lý dữ liệu ứng dụng.

ByteBuffer.allocateDirect() yêu cầu vùng nhớ direct, thường nằm ngoài heap. Direct buffer có thể giảm một số lần copy trong I/O native tùy JVM, OS và driver, nhưng không bảo đảm zero-copy cho toàn bộ pipeline.

So sánh:

| Đặc điểm | Heap buffer | Direct buffer |
|---|---|---|
| Backing storage | Heap byte array | Vùng nhớ direct/native |
| Truy cập array() | Thường có | Không hỗ trợ trực tiếp |
| Chi phí cấp phát | Thường thấp hơn | Thường đắt hơn |
| Thu hồi | Theo GC | Theo cơ chế quản lý direct memory của JVM |
| Phù hợp | Buffer ngắn hạn, xử lý ứng dụng | I/O cần direct memory, pool tái sử dụng |
| Rủi ro | Heap pressure | Native/direct memory pressure |

Direct buffer không miễn phí và không được giải phóng ngay khi gọi clear(). clear() chỉ thay đổi state. ByteBuffer không có API close portable để giải phóng direct memory tức thì; pool cần bỏ mọi reference khi resource không còn dùng, giới hạn tổng capacity direct buffer và theo dõi direct memory/RSS. Thời điểm native memory được thu hồi phụ thuộc cơ chế quản lý của JVM.

## 18. Vòng đời tái sử dụng buffer trong pool

Một buffer pooled nên đi qua lifecycle rõ:

    IDLE
      |
      | borrow
      v
    LEASED
      |
      | operation hoàn tất
      v
    RESETTING
      |
      +---- reset/validate thành công ---> IDLE
      |
      +---- lỗi hoặc không an toàn -----> DESTROYED

Khi borrow:
- Cấp một lease độc quyền.
- Đưa buffer về state đã quy định, thường position 0 và limit capacity.
- Thiết lập byte order nếu API yêu cầu.
- Đảm bảo không còn borrower cũ hoặc view cũ đang hoạt động.

Khi return:
- Chờ mọi read/write/callback sử dụng buffer kết thúc.
- Xóa dữ liệu nhạy cảm nếu policy yêu cầu.
- Reset position/limit/mark.
- Kiểm tra buffer còn hợp lệ và không bị giữ bởi operation khác.
- Return đúng một lần; nếu state không xác định thì discard/destroy.

### 18.1. clear() thường là bước reset, không phải cleanup đầy đủ

clear() không:
- Zero byte content.
- Giải phóng direct memory.
- Hủy slice/duplicate đã tạo.
- Chờ callback đang chạy.
- Phát hiện stale reference.
- Bảo đảm buffer không còn được thread khác sử dụng.

Do đó, reset state chỉ là một phần của return. Ownership và completion phải được xác nhận trước.

### 18.2. Không để view thoát khỏi lease

Nếu code tạo slice hoặc duplicate rồi truyền cho async consumer, lease phải sống tới khi consumer hoàn tất. Không return buffer gốc trong khi view vẫn được sử dụng vì view chia sẻ vùng nhớ.

Nếu consumer cần giữ dữ liệu lâu hơn, copy ra buffer riêng do consumer sở hữu hoặc chuyển ownership của cả lease theo contract.

## 19. Thread safety và ownership

ByteBuffer không thread-safe. Nhiều thread không được đồng thời thay đổi position/limit hoặc ghi cùng backing storage nếu không có đồng bộ và contract rõ.

Ngay cả khi hai thread dùng duplicate() với position riêng, chúng vẫn có thể ghi vào cùng vùng nhớ. State con trỏ độc lập không đồng nghĩa dữ liệu độc lập.

Các nguyên tắc:
- Một borrower sở hữu buffer trong một lease theo mặc định.
- Chỉ chuyển buffer sang thread khác khi ownership được chuyển giao rõ.
- Không return khi thread/callback khác còn dùng buffer.
- Nếu cần chia sẻ read-only, bảo đảm backing storage không bị mutate trong thời gian đọc.
- Dùng copy hoặc synchronization nếu cần nhiều writer.
- Không dựa vào việc ByteBuffer là object Java để bỏ qua data race.

## 20. Các lỗi thường gặp khi quản lý position, limit và capacity

1. Quên flip() sau khi ghi và đọc nhầm vùng chưa được tạo dữ liệu.
2. Gọi flip() hai lần làm limit về 0.
3. Gọi clear() khi vẫn còn byte chưa xử lý.
4. Dùng rewind() như thể nó reset limit về capacity.
5. Nhầm capacity với số byte hợp lệ hiện tại.
6. Nghĩ clear() xóa nội dung buffer.
7. Nghĩ một lần channel.read() hoặc write() xử lý hết dữ liệu.
8. Bỏ qua read() trả -1 hoặc 0.
9. Không giữ phần frame chưa đầy đủ bằng compact().
10. Ghi đè remaining bytes sau partial write.
11. Dùng absolute index vượt limit.
12. Dùng mark/reset sau khi thao tác đã loại bỏ mark.
13. Nghĩ slice()/duplicate() copy byte storage.
14. Return buffer về pool trong khi view vẫn đang dùng.
15. Cho nhiều thread ghi cùng buffer mà không có ownership.
16. Dùng direct buffer không giới hạn và chỉ theo dõi heap.
17. Nghĩ read-only view làm backing storage bất biến.
18. Không xóa sensitive data trước khi tái sử dụng khi policy yêu cầu.

## 21. Kiểm thử ByteBuffer state và vòng đời tái sử dụng

Unit test nên kiểm tra state sau từng thao tác:

| Thao tác | Position | Limit | Capacity |
|---|---:|---:|---:|
| allocate(8) | 0 | 8 | 8 |
| put 3 byte | 3 | 8 | 8 |
| flip() | 0 | 3 | 8 |
| get 1 byte | 1 | 3 | 8 |
| compact() | 2 | 8 | 8 |
| clear() | 0 | 8 | 8 |

Trong ví dụ compact, sau flip có 3 byte hợp lệ; get một byte để lại 2 byte, compact dời hai byte đó về đầu buffer.

Các test cần có:
- Invariant position <= limit <= capacity sau mọi thao tác.
- BufferOverflowException và BufferUnderflowException khi vượt ranh giới.
- Mark/reset và InvalidMarkException.
- Partial channel read/write.
- EOF giữa frame và read trả 0 với non-blocking channel.
- compact giữ byte chưa xử lý.
- slice/duplicate chia sẻ nội dung nhưng có state độc lập.
- Read-only view từ chối ghi.
- Pool reset state trước lần borrow tiếp theo.
- Use-after-return và double-return trong debug lease.
- Direct buffer capacity budget và cleanup khi pool shutdown.
- Sensitive bytes được zero trước khi tái sử dụng theo policy.

### 21.1. Test tái sử dụng bằng pool nhỏ

Dùng pool có một hoặc hai buffer. Borrow, ghi payload A, return, rồi borrow lại và ghi payload B. Xác nhận:
- State position/limit được reset đúng.
- Parser của borrower B không đọc byte ngoài limit.
- Nếu policy yêu cầu zeroization, byte cũ đã được ghi đè.
- Borrower A không còn quyền dùng buffer hoặc view cũ.
- Không có hai lease active cùng nhận một buffer identity.

### 21.2. Test partial I/O có thể lặp lại

Dùng channel test hoặc channel không blocking để tạo lần read/write chỉ xử lý một phần dữ liệu. Xác nhận parser giữ lại phần frame chưa đủ, writer tiếp tục từ position hiện tại và không clear trước khi remaining bằng 0.

Không dùng Thread.sleep() để đoán lúc channel sẵn sàng. Dùng selector, latch hoặc fake channel kiểm soát số byte mỗi lần đọc/ghi.

## 22. Checklist thiết kế và vận hành

Trước khi đưa ByteBuffer hoặc buffer pool vào production, hãy xác nhận:

- Capacity được chọn theo payload và concurrency budget.
- Code hiểu rõ invariant 0 <= position <= limit <= capacity.
- Mỗi chuyển write/read mode dùng flip/clear/compact đúng mục đích.
- clear() không bị nhầm với zeroization hoặc free.
- Partial read/write và EOF được xử lý.
- Byte chưa xử lý được giữ bằng compact hoặc cấu trúc incremental phù hợp.
- Mark/reset chỉ dùng cho rollback position trong phạm vi hợp lệ.
- Absolute access không vượt limit.
- Slice/duplicate/read-only view được xem là alias của backing storage.
- Byte order được đặt tường minh khi parse multi-byte fields.
- Direct memory có giới hạn và metric riêng.
- Buffer có một owner trong mỗi lease.
- Không return khi callback hoặc view còn sử dụng.
- Reset state và xóa dữ liệu nhạy cảm theo policy.
- Buffer hỏng hoặc state không xác định bị loại khỏi pool.
- Có test cho partial I/O, reuse, stale view, race và shutdown.

position, limit và capacity mô tả ba khía cạnh khác nhau của cùng một vùng nhớ: vị trí thao tác tiếp theo, ranh giới thao tác hiện tại và kích thước tối đa. flip(), clear(), rewind() và compact() chỉ thay đổi state; chúng không tự xóa byte, giải phóng memory hoặc kết thúc ownership. Khi tái sử dụng buffer, hãy giữ lease độc quyền, xử lý hết mọi view và operation trước khi return, reset state đúng contract và giới hạn tổng heap/direct memory theo concurrency.

