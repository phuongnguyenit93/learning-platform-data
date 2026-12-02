# Kiểm thử dữ liệu sai, độ dài vượt giới hạn và trạng thái giao thức sai

Trong một ứng dụng Netty, dữ liệu đi qua pipeline trước khi tới logic nghiệp vụ. Một frame có thể bị chia thành nhiều lần đọc TCP, nhiều frame có thể đến trong cùng một lần đọc, và peer từ xa có thể gửi dữ liệu thiếu, sai định dạng hoặc cố ý khai báo độ dài bất thường. Handler cũng có thể nhận một thông điệp hợp lệ về cú pháp nhưng không hợp lệ tại thời điểm hiện tại của phiên, chẳng hạn gửi dữ liệu trước khi xác thực.

Bài học này tập trung vào cách kiểm thử ba nhóm lỗi đó ở ranh giới decoder và handler: dữ liệu sai, độ dài vượt giới hạn và chuyển trạng thái giao thức không hợp lệ. Các ví dụ dùng Java, Netty và JUnit 5. Những kiểu như **ProtocolMessage** và **MessageType** là kiểu dữ liệu của ứng dụng minh họa; hãy thay bằng kiểu thực tế của protocol đang xây dựng.

## 1. Mục tiêu và nguyên tắc kiểm thử

Một bộ kiểm thử tốt cần chứng minh được các hành vi sau:

- Dữ liệu không đúng định dạng bị từ chối một cách xác định; decoder không tạo ra thông điệp nghiệp vụ từ một frame lỗi.
- Độ dài được kiểm tra trước khi cấp phát bộ nhớ, sao chép payload hoặc chuyển kiểu số có thể gây tràn.
- Frame chưa đầy đủ được giữ lại để ghép với dữ liệu đến sau trên TCP; khi kết nối kết thúc mà frame vẫn thiếu, ứng dụng nhận diện đó là dữ liệu bị cắt cụt.
- Thông điệp đúng cú pháp nhưng sai thứ tự bị từ chối theo máy trạng thái của phiên.
- Lỗi không làm rò rỉ **ByteBuf**, không để channel ở trạng thái nửa hợp lệ và không khiến EventLoop bị chặn.
- Các thông điệp hợp lệ ngay tại biên giới vẫn được xử lý đúng, tránh việc kiểm tra quá chặt làm loại bỏ dữ liệu hợp lệ.

Trước khi viết test, hãy xác định hợp đồng của protocol: cấu trúc header, cách biểu diễn độ dài, kích thước tối đa, các loại thông điệp, trạng thái nào được phép gửi từng loại và chính sách khi phát hiện lỗi. Test phải kiểm tra hợp đồng đã chọn, không tự đặt ra hành vi tùy ý trong từng test.

## 2. Phân loại đầu vào lỗi và kết quả mong đợi

| Nhóm lỗi | Ví dụ | Hành vi cần kiểm tra |
|---|---|---|
| Header không hợp lệ | Thiếu byte header, magic number sai, version không hỗ trợ | Không phát ra message; báo lỗi hoặc đóng channel theo chính sách |
| Độ dài sai | Độ dài âm nếu trường là số có dấu, độ dài lớn hơn giới hạn, giá trị gây tràn khi cộng header | Từ chối trước khi cấp phát hoặc đọc payload |
| Frame không đầy đủ | Header khai báo 100 byte nhưng peer chỉ gửi 20 byte rồi đóng kết nối | Không phát ra frame hoàn chỉnh; nhận diện frame bị cắt cụt khi kết thúc stream |
| Payload sai | Enum không tồn tại, chuỗi UTF-8 không hợp lệ, trường bắt buộc bị thiếu, checksum sai | Không chuyển dữ liệu lỗi sang tầng nghiệp vụ |
| Trạng thái sai | Gửi DATA trước AUTH, AUTH lặp lại, gửi message sau CLOSE | Từ chối chuyển trạng thái và áp dụng chính sách đóng hoặc từ chối message |
| Kích thước nghiệp vụ vượt mức | Frame nằm trong giới hạn transport nhưng trường tên, danh sách hoặc metadata quá lớn | Từ chối theo giới hạn riêng của trường nghiệp vụ |

Cần tách giới hạn của frame khỏi giới hạn của từng trường. Ví dụ, frame tối đa 64 KiB không có nghĩa một trường tên người dùng được phép dài 64 KiB. Mỗi trường có thể cần giới hạn nhỏ hơn theo mục đích sử dụng.

## 3. Kiểm tra độ dài an toàn trong decoder

### 3.1. Kiểm tra trước khi cấp phát

Giả sử protocol TCP dùng header 4 byte không dấu, biểu diễn số byte payload. Decoder phải kiểm tra đủ header, đọc độ dài, so sánh với giới hạn rồi mới chuyển độ dài sang **int** hoặc lấy payload.

~~~java
final class StrictFrameDecoder extends ByteToMessageDecoder {
    private static final int HEADER_BYTES = Integer.BYTES;

    private final int maxPayloadLength;

    StrictFrameDecoder(int maxPayloadLength) {
        if (maxPayloadLength < 0) {
            throw new IllegalArgumentException("maxPayloadLength must be >= 0");
        }
        this.maxPayloadLength = maxPayloadLength;
    }

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        if (in.readableBytes() < HEADER_BYTES) {
            return;
        }

        in.markReaderIndex();
        long payloadLength = in.readUnsignedInt();

        if (payloadLength > maxPayloadLength) {
            throw new TooLongFrameException("Payload exceeds configured limit");
        }

        if (in.readableBytes() < payloadLength) {
            in.resetReaderIndex();
            return;
        }

        // Chỉ ép kiểu sau khi đã chứng minh giá trị nằm trong giới hạn int.
        out.add(in.readRetainedSlice((int) payloadLength));
    }

    @Override
    protected void decodeLast(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        // Khi stream kết thúc, giải mã hết frame đầy đủ còn lại.
        while (in.isReadable()) {
            int readerIndexBeforeDecode = in.readerIndex();
            decode(ctx, in, out);

            if (in.readerIndex() == readerIndexBeforeDecode) {
                break;
            }
        }

        // Còn byte chưa tiêu thụ nghĩa là header hoặc payload cuối stream bị thiếu.
        if (in.isReadable()) {
            throw new CorruptedFrameException("Connection ended with an incomplete frame");
        }
    }
}
~~~

Ví dụ trên giả định trường độ dài là số nguyên 32 bit không dấu và giới hạn payload không vượt **Integer.MAX_VALUE**. Nếu protocol quy định trường có dấu, hãy đọc bằng **readInt()** và từ chối giá trị âm. Nếu protocol dùng độ dài 64 bit, cần kiểm tra giới hạn trên kiểu **long** trước mọi phép cộng, cấp phát hoặc chuyển kiểu.

Không nên viết kiểu xử lý sau:

~~~java
int length = in.readInt();
ByteBuf payload = ctx.alloc().buffer(length);
~~~

Đoạn mã này cấp phát trước khi xác thực độ dài. Giá trị âm có thể gây lỗi cấp phát; giá trị rất lớn có thể tiêu thụ bộ nhớ ngoài dự kiến. Các phép tính như **headerLength + payloadLength** cũng phải được kiểm tra tràn số trước khi dùng làm kích thước frame.

### 3.2. Có thể dùng decoder có sẵn của Netty

Với protocol có length field tiêu chuẩn, **LengthFieldBasedFrameDecoder** thường phù hợp hơn decoder tự viết. Ví dụ, nếu trường 4 byte ở offset 0 biểu diễn số byte payload và payload tối đa là 1.024 byte:

~~~java
int maxPayloadLength = 1024;
int maxFrameLength = Integer.BYTES + maxPayloadLength;

pipeline.addLast(new LengthFieldBasedFrameDecoder(
        maxFrameLength,
        0,
        Integer.BYTES,
        0,
        Integer.BYTES,
        true
));
~~~

**maxFrameLength** tính cả header. Tham số cuối **true** yêu cầu decoder báo lỗi sớm khi phát hiện frame vượt giới hạn. Decoder có sẵn giải quyết việc tách frame theo độ dài; ứng dụng vẫn phải kiểm tra giá trị trường, encoding, quyền truy cập và trạng thái protocol ở các handler tiếp theo.

**ByteToMessageDecoder** giữ buffer tích lũy riêng cho mỗi channel, vì vậy không đánh dấu lớp decoder này là **@Sharable** và không dùng chung một instance cho nhiều channel.

## 4. Kiểm thử decoder bằng EmbeddedChannel

**EmbeddedChannel** cho phép chạy pipeline trong bộ nhớ mà không cần mở socket. Đây là cách phù hợp để kiểm tra decoder, encoder và handler theo từng thông điệp. Test vẫn đi qua cơ chế gọi handler của Netty nên có thể quan sát message được phát ra, exception và trạng thái channel.

### 4.1. Tạo decoder và giải phóng tài nguyên

~~~java
class StrictFrameDecoderTest {
    private static final int MAX_PAYLOAD = 1024;

    @Test
    void rejectsPayloadAboveLimit() {
        EmbeddedChannel channel =
                new EmbeddedChannel(new StrictFrameDecoder(MAX_PAYLOAD));

        try {
            ByteBuf input = Unpooled.buffer(Integer.BYTES)
                    .writeInt(MAX_PAYLOAD + 1);

            assertThrows(
                    TooLongFrameException.class,
                    () -> channel.writeInbound(input)
            );
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test này chứng minh decoder từ chối độ dài vượt giới hạn ngay khi đọc header. Nó không cần gửi payload lớn; việc chỉ gửi header đã đủ để xác nhận decoder không đợi hoặc cấp phát theo độ dài không hợp lệ.

Nếu trường độ dài được định nghĩa là số có dấu, bổ sung test cho giá trị âm. Nếu trường là số không dấu, kiểm tra các giá trị lớn nhất mà protocol có thể biểu diễn và bảo đảm chúng bị từ chối trước khi chuyển sang **int**.

### 4.2. Kiểm tra frame bị chia qua nhiều lần đọc

TCP là byte stream, không bảo toàn ranh giới message. Một lần đọc có thể chỉ chứa một phần header hoặc payload. Decoder phải giữ lại dữ liệu chưa đủ và tiếp tục khi byte tiếp theo đến.

~~~java
@Test
void waitsForRemainingPayloadBeforeEmittingFrame() {
    EmbeddedChannel channel =
            new EmbeddedChannel(new StrictFrameDecoder(1024));

    try {
        // Header khai báo payload dài 3 byte, nhưng lần đọc đầu chỉ có 1 byte.
        boolean firstProducedMessage = channel.writeInbound(
                Unpooled.buffer()
                        .writeInt(3)
                        .writeByte(0x61)
        );

        assertFalse(firstProducedMessage);
        assertNull(channel.readInbound());

        // Hai byte còn lại hoàn tất frame.
        boolean secondProducedMessage = channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0x62, 0x63})
        );

        assertTrue(secondProducedMessage);

        ByteBuf payload = channel.readInbound();
        try {
            assertEquals("abc", payload.toString(StandardCharsets.UTF_8));
        } finally {
            payload.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Test xác nhận hai điều: decoder không phát message khi payload chưa đầy đủ và phát đúng payload sau khi nhận đủ byte. Có thể mở rộng test bằng cách chia header thành từng byte, chia payload ở nhiều vị trí khác nhau hoặc gửi nhiều frame liên tiếp trong một lần ghi.

### 4.3. Kiểm tra nhiều frame trong cùng một lần đọc

Một lần đọc TCP cũng có thể chứa nhiều frame nối tiếp. Gửi hai frame đã mã hóa vào cùng một **ByteBuf**, sau đó xác nhận decoder phát ra hai message theo đúng thứ tự. Test này phát hiện decoder chỉ xử lý một frame rồi bỏ sót phần còn lại hoặc xử lý sai reader index.

### 4.4. Kiểm tra frame bị cắt cụt khi kết nối kết thúc

Một frame chưa đầy đủ trong lúc kết nối còn hoạt động là tình huống bình thường; nó có thể được hoàn tất ở lần đọc sau. Nhưng nếu channel đóng mà header hoặc payload vẫn thiếu, dữ liệu đó là frame bị cắt cụt.

Phần **decodeLast** trong ví dụ decoder chủ động từ chối byte còn lại khi stream kết thúc. Hãy kiểm tra tình huống này bằng cách ghi một frame chưa hoàn chỉnh rồi đóng channel, đồng thời xác nhận pipeline phát lỗi theo chính sách đã chọn. Khi test **finish()** có exception, vẫn cần bảo đảm các message và buffer còn trong channel được giải phóng.

## 5. Kiểm tra payload và trường dữ liệu sai

Sau khi decoder xác định ranh giới frame, handler hoặc codec cấp cao hơn cần xác thực nội dung. Những kiểm tra thường gặp gồm:

- Kiểu message có thuộc tập giá trị được protocol hỗ trợ hay không.
- Version, magic number, reserved bits và flags có đúng quy định hay không.
- Trường bắt buộc có hiện diện; trường tùy chọn có tuân thủ giới hạn hay không.
- Giá trị số có nằm trong miền hợp lệ; phép tính tổng, nhân hoặc chuyển kiểu có bị tràn hay không.
- Chuỗi có encoding hợp lệ và độ dài được tính theo byte hay ký tự đúng với đặc tả hay không.
- Checksum hoặc chữ ký có hợp lệ nếu protocol yêu cầu hay không.

Đối với UTF-8, **new String(bytes, StandardCharsets.UTF_8)** có thể thay thế chuỗi byte sai bằng ký tự thay thế. Nếu protocol yêu cầu từ chối UTF-8 không hợp lệ, hãy dùng **CharsetDecoder** với **CodingErrorAction.REPORT**, rồi viết test cho chuỗi bị thiếu continuation byte, continuation byte sai và chuỗi vượt giới hạn byte.

Một test payload lỗi nên kiểm tra cả kết quả lẫn tác động: không có message nghiệp vụ nào được phát ra, trạng thái phiên không bị thay đổi, channel được đóng hoặc message bị từ chối theo đúng hợp đồng. Tránh chỉ kiểm tra rằng một exception xuất hiện; một lỗi có thể đã được bắt và ghi log trong pipeline nhưng message sai vẫn tiếp tục tới handler sau.

## 6. Kiểm thử trạng thái giao thức

### 6.1. Mô tả máy trạng thái trước khi viết test

Ví dụ protocol có handshake xác thực trước khi trao đổi dữ liệu:

| Trạng thái hiện tại | Message nhận được | Kết quả |
|---|---|---|
| WAIT_AUTH | AUTH hợp lệ | Chuyển sang READY |
| WAIT_AUTH | DATA hoặc CLOSE không được phép | Từ chối và đóng channel |
| READY | DATA hợp lệ | Xử lý dữ liệu, giữ trạng thái READY |
| READY | AUTH lặp lại | Từ chối theo protocol |
| READY | CLOSE hợp lệ | Đóng channel |
| READY | Message không được hỗ trợ | Từ chối theo protocol |

Bảng này là hợp đồng cho test. Với protocol thực tế, hãy bổ sung các trạng thái như HANDSHAKING, AUTHENTICATING, CLOSING hoặc FAILED nếu chúng có ý nghĩa riêng. Mỗi chuyển trạng thái cần xác định message đầu vào, điều kiện hợp lệ, trạng thái mới và hành vi khi thất bại.

### 6.2. Handler kiểm tra thứ tự message

Ví dụ dưới đây giả định **ProtocolMessage** có phương thức **getType()** và **MessageType** có các giá trị **AUTH**, **DATA**, **CLOSE**.

~~~java
final class SessionStateHandler
        extends SimpleChannelInboundHandler<ProtocolMessage> {

    private enum State {
        WAIT_AUTH,
        READY
    }

    private State state = State.WAIT_AUTH;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            ProtocolMessage message) {

        if (state == State.WAIT_AUTH) {
            if (message.getType() != MessageType.AUTH) {
                throw new CorruptedFrameException(
                        "Message received before authentication"
                );
            }

            // Chỉ chuyển trạng thái sau khi AUTH đã được xác thực đầy đủ.
            state = State.READY;
            return;
        }

        if (message.getType() == MessageType.AUTH) {
            throw new CorruptedFrameException("Duplicate AUTH message");
        }

        if (message.getType() == MessageType.DATA) {
            // Xử lý DATA sau khi kiểm tra các trường nghiệp vụ.
            return;
        }

        if (message.getType() == MessageType.CLOSE) {
            ctx.close();
            return;
        }

        throw new CorruptedFrameException("Unsupported message for current state");
    }
}

final class CloseOnProtocolError extends ChannelInboundHandlerAdapter {
    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx,
            Throwable cause) {

        // Ứng dụng có thể ghi log an toàn trước khi đóng channel.
        ctx.close();
    }
}
~~~

Đặt handler xử lý lỗi phía sau handler kiểm tra trạng thái trong inbound pipeline để exception được chuyển tiếp tới **CloseOnProtocolError**. Trong ứng dụng thật, chỉ ghi metadata cần thiết để chẩn đoán; không ghi token, mật khẩu hoặc toàn bộ payload nhạy cảm.

### 6.3. Kiểm thử message đến sai thứ tự

~~~java
@Test
void closesChannelWhenDataArrivesBeforeAuthentication() {
    EmbeddedChannel channel = new EmbeddedChannel(
            new SessionStateHandler(),
            new CloseOnProtocolError()
    );

    try {
        channel.writeInbound(new ProtocolMessage(MessageType.DATA));
        channel.runPendingTasks();

        assertFalse(channel.isActive());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Bổ sung test cho AUTH hợp lệ rồi DATA hợp lệ, AUTH lặp lại sau khi đã READY, CLOSE hợp lệ và message không được hỗ trợ. Test cho đường đi hợp lệ rất quan trọng: nó xác nhận handler không đóng channel nhầm khi message đúng thứ tự.

Với handler có nhiều chuyển trạng thái, nên kiểm tra từng cạnh của máy trạng thái. Đặc biệt chú ý trường hợp exception xảy ra giữa lúc xác thực và lúc cập nhật trạng thái: trạng thái không được chuyển sang READY nếu bước xác thực thất bại.

## 7. Kiểm tra TCP và UDP theo đúng đặc tính transport

TCP cung cấp byte stream. Vì vậy, test TCP cần bao phủ header bị chia nhỏ, payload bị chia nhỏ, nhiều frame ghép trong một lần đọc và frame chưa hoàn chỉnh khi channel đóng. **ByteToMessageDecoder** phù hợp với kiểu framing này.

UDP bảo toàn ranh giới datagram ở tầng ứng dụng. Với UDP, mỗi datagram cần được kiểm tra độc lập: kích thước datagram, header, độ dài nội bộ và payload phải nhất quán trong chính datagram đó. Có thể dùng handler nhận **DatagramPacket** để kiểm tra; không ghép phần thiếu của datagram này với datagram tiếp theo như cách decoder TCP tích lũy byte stream. Datagram quá lớn hoặc sai định dạng cần bị loại bỏ theo chính sách của protocol.

**EmbeddedChannel** rất hữu ích cho logic pipeline nhưng không mô phỏng đầy đủ socket, phân mảnh IP, mất gói UDP, timeout mạng, TCP reset hay backpressure của kernel. Khi các thuộc tính transport đó ảnh hưởng đến hành vi sản phẩm, hãy bổ sung integration test với socket thực và kiểm soát điều kiện mạng trong môi trường test.

## 8. Quản lý ByteBuf và tránh rò rỉ trong test

Netty dùng reference counting để quản lý vòng đời buffer. Test phải tuân thủ quyền sở hữu giống như code chạy thật:

- Khi chuyển **ByteBuf** vào pipeline, coi quyền sở hữu đã được chuyển cho pipeline hoặc handler nhận message theo contract của handler.
- Nếu test đọc một **ByteBuf** từ inbound queue, test phải giải phóng buffer sau khi kiểm tra.
- **readRetainedSlice** tăng reference count; bên nhận slice phải release đúng một lần.
- **SimpleChannelInboundHandler** tự giải phóng message được nhận sau callback theo mặc định. Nếu cần giữ message sau callback, phải **retain()** và chịu trách nhiệm release sau đó.
- Gọi **finishAndReleaseAll()** trong phần dọn dẹp để giải phóng message còn nằm trong inbound hoặc outbound queue.

Có thể bật Netty Resource Leak Detector ở mức nghiêm ngặt trong cấu hình test để tìm đường đi quên release. Leak detector hỗ trợ phát hiện lỗi vòng đời buffer, nhưng không thay thế việc xác định rõ ai sở hữu và ai phải giải phóng từng message.

Không dùng **Thread.sleep()** để chờ handler trong test EmbeddedChannel. Hãy thực thi các task đang chờ bằng **runPendingTasks()** khi cần, kiểm tra kết quả trực tiếp và dùng abstraction về clock nếu cần kiểm thử timeout. Test chạy trên EventLoop phải tránh gọi API chặn hoặc thực hiện I/O đồng bộ.

## 9. Ma trận test biên nên có

| Đối tượng | Giá trị hoặc tình huống | Điều cần xác nhận |
|---|---|---|
| Độ dài payload | 0 | Chấp nhận hoặc từ chối đúng theo đặc tả |
| Độ dài payload | 1 và giá trị nhỏ nhất hợp lệ | Phát đúng payload |
| Độ dài payload | Đúng giới hạn tối đa | Chấp nhận, không cắt dữ liệu |
| Độ dài payload | Giới hạn tối đa + 1 | Từ chối trước khi cấp phát |
| Trường độ dài | Âm nếu là số có dấu | Từ chối |
| Trường độ dài | Giá trị lớn nhất của kiểu wire | Từ chối an toàn nếu vượt giới hạn |
| Header | Thiếu một phần header | Chờ thêm byte khi TCP còn mở |
| Payload | Thiếu một phần payload | Không phát frame sớm |
| Kết thúc stream | Header hoặc payload còn thiếu | Báo frame bị cắt cụt |
| Payload | Encoding hoặc enum không hợp lệ | Không tới tầng nghiệp vụ |
| Trạng thái | DATA trước AUTH | Từ chối theo chính sách |
| Trạng thái | AUTH lặp lại | Từ chối theo chính sách |
| Trạng thái | DATA sau AUTH hợp lệ | Tiếp tục xử lý |
| Nhiều frame | Nhiều frame trong một lần đọc | Phát đủ và đúng thứ tự |
| Phân mảnh TCP | Một frame qua nhiều lần đọc | Ghép đúng một frame |

Với mỗi giới hạn, kiểm tra cả giá trị ngay dưới, đúng bằng và ngay trên giới hạn. Nếu có phép cộng độ dài header và payload, kiểm tra các giá trị gần giới hạn kiểu số để phát hiện tràn. Với protocol có nhiều loại message, áp dụng giới hạn riêng theo loại thay vì chỉ dùng một con số chung.

## 10. Khi nào cần integration test hoặc fuzz test

Unit test với **EmbeddedChannel** phù hợp để kiểm tra các trường hợp xác định và tái hiện lỗi nhanh. Nên thêm các lớp kiểm thử khác khi rủi ro của protocol yêu cầu:

- Integration test xác nhận client và server thực sự tương thích về framing, timeout, đóng kết nối và xử lý lỗi trên socket.
- Fuzz test đưa chuỗi byte ngẫu nhiên hoặc được biến đổi vào decoder để tìm crash, vòng lặp không tiến triển, cấp phát bất thường và lỗi reader index.
- Property-based test kiểm tra các tính chất như: encode rồi decode phải giữ nguyên message hợp lệ; decoder không phát message khi frame chưa hoàn chỉnh; độ dài vượt giới hạn luôn bị từ chối.
- Kiểm thử tải xác nhận lượng message lỗi lớn không làm EventLoop bị chặn, bộ nhớ tăng không kiểm soát hoặc log bị bão hòa.

Khi phát hiện lỗi bằng fuzz test, lưu lại input nhỏ nhất tái hiện được và chuyển nó thành regression test cố định. Mỗi lần sửa decoder hoặc state handler, regression test phải tiếp tục chứng minh lỗi cũ không quay lại.

## 11. Tiêu chí hoàn thành

Có thể xem phần kiểm thử dữ liệu lỗi đạt yêu cầu khi bộ test chứng minh được:

1. Decoder từ chối header và độ dài sai trước khi tạo payload hoặc cấp phát theo kích thước không đáng tin cậy.
2. Decoder xử lý đúng frame bị chia nhỏ và nhiều frame ghép lại trên TCP.
3. Kết nối kết thúc giữa frame được nhận diện là dữ liệu bị cắt cụt.
4. Payload sai encoding, enum hoặc trường nghiệp vụ không lọt xuống tầng xử lý.
5. Máy trạng thái từ chối message sai thứ tự và vẫn chấp nhận chuỗi message hợp lệ.
6. Mọi **ByteBuf** được giải phóng đúng quyền sở hữu; test không để lại message trong queue.
7. Các kiểm tra không chặn EventLoop và không dựa vào thời gian chờ tùy ý.

Những test này tạo hàng rào bảo vệ ở ranh giới mạng của ứng dụng Netty. Decoder giới hạn cấu trúc và kích thước đầu vào; handler xác nhận message phù hợp với trạng thái phiên; các test tài nguyên bảo đảm đường đi lỗi vẫn an toàn khi peer gửi dữ liệu không đáng tin cậy.

