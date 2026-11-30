# EmbeddedChannel và kiểm thử Pipeline không cần socket

## 1. Vì sao cần kiểm thử pipeline mà không mở socket?

Một ứng dụng **RUNTIME_NETWORK_ENGINE_NETTY** thường có nhiều thành phần ghép thành một đường xử lý: decoder tách frame, codec chuyển bytes thành message, handler kiểm tra protocol, business handler gọi dịch vụ và encoder tạo phản hồi. Một lỗi nhỏ trong thứ tự handler, cách chuyển tiếp event hoặc quản lý `ByteBuf` có thể làm hỏng mọi kết nối.

Nếu mỗi lần kiểm thử đều phải khởi động server thật, mở port, tạo client và chờ network, test sẽ chậm, dễ phụ thuộc môi trường và khó tạo các trường hợp biên như frame bị chia nhỏ hoặc hai frame dính liền. Netty cung cấp **`EmbeddedChannel`** để chạy `ChannelPipeline` trong bộ nhớ, giúp kiểm thử handler/codec mà không cần socket TCP/UDP thật.

`EmbeddedChannel` không phải một mock đơn giản của interface `Channel`. Nó cung cấp pipeline và các hàng đợi inbound/outbound để ta đưa message vào, lấy message ra, kích hoạt task đang chờ và kiểm tra trạng thái. Nhờ đó có thể kiểm thử phần lớn logic ở tầng pipeline một cách nhanh và xác định.

Mục tiêu bài học trong chương **Kiểm thử** là biết cách dựng `EmbeddedChannel`, kiểm tra luồng inbound/outbound, framing, lifecycle, exception, scheduled task và ownership của `ByteBuf`; đồng thời nhận biết những gì vẫn phải kiểm tra bằng integration test có socket thật.

## 2. `EmbeddedChannel` mô phỏng những gì?

Một `EmbeddedChannel` có thể chạy các handler Netty trong cùng tiến trình, không cần bind port hoặc kết nối tới địa chỉ mạng. Test có thể:

- Gửi message vào pipeline như dữ liệu inbound bằng `writeInbound(...)`.
- Đọc message được handler chuyển tiếp qua hàng đợi inbound bằng `readInbound()`.
- Đưa message đi theo hướng outbound bằng `writeOutbound(...)`.
- Lấy message đã được ghi ra hàng đợi outbound bằng `readOutbound()`.
- Kiểm tra `Channel`, `ChannelPipeline`, `ChannelHandlerContext`, attributes, user events và exception.
- Chạy các task đã được enqueue hoặc task scheduled đã đến hạn bằng API của embedded event loop.
- Đóng Channel và dọn message còn nằm trong hàng đợi.

Sơ đồ luồng dữ liệu:

~~~mermaid
flowchart LR
    A[Test code] -->|writeInbound| B[Inbound pipeline]
    B --> C[Decoder / Handler]
    C -->|fireChannelRead| D[Inbound queue]
    D -->|readInbound| A
    A -->|writeOutbound| E[Outbound pipeline]
    E --> F[Encoder / Outbound handler]
    F -->|write| G[Outbound queue]
    G -->|readOutbound| A
~~~

Trong thực tế, pipeline có thể ghi outbound ngay trong khi xử lý inbound. Khi đó test gọi `writeInbound(...)`, rồi lấy phản hồi bằng `readOutbound()`.

`EmbeddedChannel` không tạo TCP packet, không chạy kernel socket, không kiểm tra NAT/firewall, không mô phỏng đầy đủ TLS handshake trên network hay hành vi của load balancer. Nó tập trung kiểm thử **hành vi handler và pipeline**.

## 3. Hướng đi của event trong ChannelPipeline

Hiểu đúng hướng đi là điều kiện để viết test có ý nghĩa:

- **Inbound event** thường đi từ đầu pipeline đến cuối pipeline: `channelRegistered`, `channelActive`, `channelRead`, `channelReadComplete`, `userEventTriggered`, `exceptionCaught`.
- **Outbound operation** đi theo chiều ngược lại, từ cuối pipeline về đầu: `bind`, `connect`, `write`, `flush`, `close`, `disconnect`.
- `ctx.fireChannelRead(msg)` chuyển inbound event sang handler kế tiếp.
- `ctx.write(msg)` khởi đầu outbound traversal từ context hiện tại về phía head.
- `ctx.channel().write(msg)` khởi đầu outbound traversal từ cuối pipeline.

Ví dụ pipeline:

~~~text
HEAD -> FrameDecoder -> Encoder -> Validator -> BusinessHandler -> TAIL
          inbound ----------------------------------------------->
          <----------------------------------------------- outbound
~~~

Một lỗi thường gặp là test đúng handler nhưng đặt sai vị trí trong pipeline. Ví dụ encoder không nằm trên đường outbound traversal bắt đầu từ context gọi `write`, nên test không thấy bytes đã mã hóa. Khi test không nhận được output, cần kiểm tra cả thứ tự handler lẫn nơi bắt đầu outbound write.

### Kiểm tra thứ tự handler bằng event log

Có thể tạo các handler test đơn giản ghi lại tên khi nhận event:

~~~java
final class RecordingInboundHandler extends ChannelInboundHandlerAdapter {
    private final String name;
    private final List<String> events;

    RecordingInboundHandler(String name, List<String> events) {
        this.name = name;
        this.events = events;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        events.add(name);
        ctx.fireChannelRead(msg);
    }
}
~~~

Sau đó:

~~~java
List<String> events = new ArrayList<>();
EmbeddedChannel channel = new EmbeddedChannel(
    new RecordingInboundHandler("first", events),
    new RecordingInboundHandler("second", events)
);

ByteBuf input = Unpooled.buffer().writeByte(7);
channel.writeInbound(input);

assertEquals(List.of("first", "second"), events);
ByteBuf forwarded = channel.readInbound();
assertNotNull(forwarded);
forwarded.release();
channel.finishAndReleaseAll();
~~~

Ví dụ này minh họa inbound traversal. Trong test thực tế nên dùng `try/finally` để luôn dọn Channel, kể cả assertion thất bại. Message `ByteBuf` đưa vào `writeInbound` đã được bàn giao cho pipeline; test không được release lại `input` một cách tùy tiện sau khi đã chuyển quyền sở hữu.

## 4. Test đầu tiên: handler nhận message và tạo phản hồi

Giả sử protocol nhận một chuỗi `PING` và trả về `PONG`. Có thể kiểm thử handler mà không cần mở socket:

~~~java
final class PingHandler extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String message) {
        if ("PING".equals(message)) {
            ctx.writeAndFlush("PONG");
        } else {
            ctx.fireChannelRead(message);
        }
    }
}
~~~

Test:

~~~java
@Test
void pingProducesPong() {
    EmbeddedChannel channel = new EmbeddedChannel(new PingHandler());
    try {
        channel.writeInbound("PING");

        String response = channel.readOutbound();
        assertEquals("PONG", response);
        assertNull(channel.readOutbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Test chứng minh handler nhận đúng message và phát phản hồi đúng kiểu. Nó chưa chứng minh bytes trên wire có đúng framing hoặc encoding; muốn kiểm tra wire format phải thêm encoder/decoder vào pipeline.

Nếu handler dùng `SimpleChannelInboundHandler<String>`, chuỗi không có reference counting. Nếu handler nhận `ByteBuf`, cần kiểm tra rõ ai sở hữu và release buffer.

## 5. Kiểm thử decoder và TCP fragmentation

TCP là byte stream, không bảo toàn ranh giới message. Decoder phải xử lý trường hợp một frame bị chia thành nhiều lần đọc và trường hợp nhiều frame nằm trong một lần đọc.

Giả sử frame có cấu trúc:

~~~text
+--------------------+-------------------------+
| length: 4 bytes    | payload: N bytes        |
+--------------------+-------------------------+
length = số byte payload
big-endian
~~~

Dùng `LengthFieldBasedFrameDecoder`:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(
        1024, // tổng kích thước frame tối đa
        0,    // length field bắt đầu ở offset 0
        4,    // length field dài 4 bytes
        0,    // lengthAdjustment
        4     // bỏ length field khỏi frame được phát ra
    )
);
~~~

Kiểm thử frame bị chia:

~~~java
@Test
void decoderWaitsUntilWholeFrameArrives() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4)
    );
    try {
        // Chỉ có 2 byte đầu của length field.
        channel.writeInbound(Unpooled.wrappedBuffer(
            new byte[] { 0, 0 }
        ));
        assertNull(channel.readInbound());

        // Gửi tiếp phần còn lại: length=3 và payload [1,2,3].
        channel.writeInbound(Unpooled.wrappedBuffer(
            new byte[] { 0, 3, 1, 2, 3 }
        ));

        ByteBuf frame = channel.readInbound();
        assertNotNull(frame);
        try {
            assertEquals(3, frame.readableBytes());
            assertEquals(1, frame.readUnsignedByte());
            assertEquals(2, frame.readUnsignedByte());
            assertEquals(3, frame.readUnsignedByte());
        } finally {
            frame.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

`writeInbound` bàn giao từng buffer vào decoder. Khi frame chưa đủ, decoder giữ phần bytes cần thiết trong cumulation buffer; test không tự release lại các input buffer sau khi đã bàn giao. Khi `readInbound()` trả về một `ByteBuf`, test nhận ownership của message đó và phải release đúng một lần.

### Kiểm thử nhiều frame trong một lần đọc

~~~java
@Test
void decoderSplitsCoalescedFrames() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4)
    );
    try {
        ByteBuf input = Unpooled.buffer();
        input.writeInt(2).writeByte(10).writeByte(11);
        input.writeInt(1).writeByte(12);

        channel.writeInbound(input);

        ByteBuf first = channel.readInbound();
        ByteBuf second = channel.readInbound();
        assertNotNull(first);
        assertNotNull(second);
        try {
            assertEquals(2, first.readableBytes());
            assertEquals(10, first.readUnsignedByte());
            assertEquals(11, first.readUnsignedByte());
            assertEquals(1, second.readableBytes());
            assertEquals(12, second.readUnsignedByte());
        } finally {
            first.release();
            second.release();
        }
        assertNull(channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Đây là test codec quan trọng: hai frame liền nhau không được nhập thành một message và cũng không bị bỏ sót frame thứ hai.

## 6. Kiểm thử encoder và outbound pipeline

Encoder thường được kiểm thử bằng cách gửi object outbound và xác minh bytes đã mã hóa. Ví dụ:

~~~java
final class IntegerEncoder extends MessageToByteEncoder<Integer> {
    @Override
    protected void encode(
            ChannelHandlerContext ctx, Integer value, ByteBuf out) {
        out.writeInt(value);
    }
}
~~~

Test:

~~~java
@Test
void encoderWritesBigEndianInteger() {
    EmbeddedChannel channel = new EmbeddedChannel(new IntegerEncoder());
    try {
        channel.writeOutbound(0x01020304);

        ByteBuf encoded = channel.readOutbound();
        assertNotNull(encoded);
        try {
            assertEquals(4, encoded.readableBytes());
            assertEquals(1, encoded.readUnsignedByte());
            assertEquals(2, encoded.readUnsignedByte());
            assertEquals(3, encoded.readUnsignedByte());
            assertEquals(4, encoded.readUnsignedByte());
        } finally {
            encoded.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Với encoder trả `ByteBuf`, test nhận message từ `readOutbound()` và release nếu đó là reference-counted object. Với outbound object bất biến như `String` hoặc `Integer`, không cần release.

Khi pipeline có nhiều outbound handler, kiểm tra thứ tự mã hóa và handler nào nhìn thấy object ở từng giai đoạn. Đừng chỉ kiểm tra `writeOutbound` trả `true`; giá trị này cho biết có message được xử lý/đưa vào outbound queue, không chứng minh peer thật đã nhận bytes.

## 7. Kiểm thử giới hạn frame và dữ liệu lỗi

Một decoder an toàn phải được kiểm thử ở các biên:

| Trường hợp | Kết quả mong muốn |
|---|---|
| Frame nhỏ nhất hợp lệ | Decode đúng một message |
| Frame ở đúng giới hạn | Được chấp nhận nếu schema hợp lệ |
| Frame lớn hơn maxFrameLength | Từ chối theo chính sách, không allocate vô hạn |
| Length field âm/giá trị không hợp lệ theo protocol | Reject hoặc đóng Channel |
| Header chưa đầy đủ | Chưa phát message |
| Payload bị cắt giữa chừng | Chờ bytes còn lại trong thời hạn cho phép |
| Version/type không hỗ trợ | Phát lỗi protocol hoặc đóng |
| UTF-8 sai / field sai schema | Từ chối rõ ràng |
| Nhiều frame liên tiếp | Tách đúng thứ tự |
| Frame malformed sau frame hợp lệ | Không làm sai lệch xử lý frame trước |

Ví dụ kiểm tra oversized frame với `LengthFieldBasedFrameDecoder`:

~~~java
@Test
void oversizedFrameIsRejected() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new LengthFieldBasedFrameDecoder(8, 0, 4, 0, 4)
    );
    try {
        ByteBuf input = Unpooled.buffer();
        input.writeInt(100); // payload khai báo 100 bytes, vượt max frame
        input.writeZero(8);
        assertThrows(
            TooLongFrameException.class,
            () -> channel.writeInbound(input)
        );
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Việc exception được ném trực tiếp ra test hay được chuyển tới `exceptionCaught` phụ thuộc handler xử lý lỗi và cách EmbeddedChannel kiểm tra exception chưa được xử lý. Nếu pipeline có exception handler chủ động đóng Channel, test nên xác minh trạng thái đóng và loại lỗi đã ghi nhận thay vì mong exception luôn thoát ra caller.

Một số lỗi protocol nên đóng Channel vì stream có thể không còn đồng bộ. Một số lỗi nghiệp vụ có thể trả response lỗi rồi tiếp tục. Test cần phản ánh đúng hợp đồng protocol, không áp một hành vi duy nhất cho mọi exception.

## 8. Kiểm thử exception và lỗi handler

`exceptionCaught` là một phần của pipeline và cần có test riêng. Có thể dùng handler ghi lại loại lỗi:

~~~java
final class RecordingExceptionHandler extends ChannelInboundHandlerAdapter {
    Throwable captured;

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        captured = cause;
        ctx.close();
    }
}
~~~

Test có thể gắn một handler cố ý ném exception trước nó:

~~~java
final class FailingHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        throw new IllegalArgumentException("invalid message");
    }
}
~~~

~~~java
@Test
void exceptionIsForwardedAndChannelClosed() {
    RecordingExceptionHandler recorder = new RecordingExceptionHandler();
    EmbeddedChannel channel = new EmbeddedChannel(
        new FailingHandler(),
        recorder
    );
    try {
        channel.writeInbound("bad");
        assertInstanceOf(IllegalArgumentException.class, recorder.captured);
        assertFalse(channel.isActive());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Trong test thật, phải xét ownership của `msg` khi handler ném exception. Nếu handler nhận `ByteBuf` và không chuyển tiếp hoặc release đúng cách, cần bảo đảm đường lỗi cũng giải phóng message. Có thể viết test theo từng loại handler (`SimpleChannelInboundHandler`, `ChannelInboundHandlerAdapter`, decoder) vì quy tắc auto-release khác nhau.

Không nên so sánh message exception chứa path, SQL hoặc dữ liệu nhạy cảm; thường chỉ cần kiểm tra loại exception, mã lỗi protocol và hành vi đóng/mở Channel.

## 9. Kiểm thử lifecycle: registered, active, inactive và close

Một Channel có vòng đời và các handler có thể nhận callback tương ứng:

- `handlerAdded`: handler được thêm vào pipeline.
- `channelRegistered`: Channel đăng ký với EventLoop.
- `channelActive`: Channel sẵn sàng hoạt động theo transport.
- `channelInactive`: Channel không còn active.
- `handlerRemoved`: handler bị gỡ khỏi pipeline.

`EmbeddedChannel` tự quản lý việc register/active theo constructor và trạng thái embedded. Khi viết test, không giả định rằng việc gọi constructor chỉ thêm handler mà không kích hoạt lifecycle; hãy ghi nhận callback thực tế của phiên bản Netty đang dùng.

Ví dụ:

~~~java
final class LifecycleRecorder extends ChannelInboundHandlerAdapter {
    final List<String> events = new ArrayList<>();

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        events.add("handlerAdded");
    }

    @Override
    public void channelRegistered(ChannelHandlerContext ctx) {
        events.add("registered");
        ctx.fireChannelRegistered();
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        events.add("active");
        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        events.add("inactive");
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        events.add("handlerRemoved");
    }
}
~~~

~~~java
@Test
void closeTriggersInactiveLifecycle() {
    LifecycleRecorder recorder = new LifecycleRecorder();
    EmbeddedChannel channel = new EmbeddedChannel(recorder);
    try {
        assertTrue(channel.isActive());
        channel.close();
        channel.runPendingTasks();

        assertTrue(recorder.events.contains("handlerAdded"));
        assertTrue(recorder.events.contains("active"));
        assertTrue(recorder.events.contains("inactive"));
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Test không nên phụ thuộc thứ tự callback ngoài hợp đồng đã xác định hoặc chi tiết nội bộ thay đổi theo phiên bản. Nếu thứ tự quan trọng đối với logic ứng dụng, kiểm tra rõ thứ tự đó và ghi nhận lý do.

Đối với handler có timer hoặc listener, test đóng Channel rồi xác minh `ScheduledFuture` đã cancel, callback muộn không ghi vào Channel cũ và state không bị giữ lại.

## 10. Kiểm thử user event và IdleStateHandler

`IdleStateHandler` phát `IdleStateEvent` thông qua `userEventTriggered`. Có thể test handler phản ứng với sự kiện bằng cách gửi một event trực tiếp:

~~~java
final class IdleRecorder extends ChannelInboundHandlerAdapter {
    IdleState observed;

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
        if (evt instanceof IdleStateEvent) {
            observed = ((IdleStateEvent) evt).state();
        }
        ctx.fireUserEventTriggered(evt);
    }
}
~~~

~~~java
@Test
void handlesWriterIdleEvent() {
    IdleRecorder recorder = new IdleRecorder();
    EmbeddedChannel channel = new EmbeddedChannel(recorder);
    try {
        channel.pipeline().fireUserEventTriggered(
            IdleStateEvent.WRITER_IDLE_STATE_EVENT
        );
        assertEquals(IdleState.WRITER_IDLE, recorder.observed);
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Test trên kiểm tra **handler nhận và phản ứng với event**. Nó không chứng minh timer thật đã chạy đúng khoảng thời gian. Với scheduled task, `EmbeddedChannel` có các API như `runPendingTasks()` và `runScheduledPendingTasks()` để chạy task đã đến hạn theo embedded event loop. Chúng không phải lúc nào cũng cung cấp một đồng hồ ảo có thể tùy ý tua tới tương lai.

Nếu cần test chính xác deadline mà không chờ thời gian thực, nên tách logic chính sách khỏi Netty và inject một abstraction clock/scheduler có thể điều khiển trong test. Test scheduler xác định được lúc nào task đến hạn; integration test bổ sung xác minh cách Netty gắn timer vào EventLoop. Tránh `Thread.sleep(30_000)` trong unit test vì làm suite chậm và dễ flaky.

## 11. Kiểm thử `ByteBuf` ownership và reference counting

Một test pipeline tốt phải quan sát vòng đời buffer, không chỉ giá trị bytes.

### Inbound ownership

Khi gọi `writeInbound(buf)`, test chuyển message cho pipeline. Nếu handler là `SimpleChannelInboundHandler<ByteBuf>`, mặc định handler auto-release message khi callback kết thúc. Nếu pipeline chuyển tiếp buffer, handler tiếp theo tiếp tục nhận ownership theo hợp đồng Netty.

Khi `readInbound()` trả về một `ByteBuf`, test lấy message khỏi hàng đợi và phải release sau khi assertion hoàn tất:

~~~java
ByteBuf received = channel.readInbound();
assertNotNull(received);
try {
    assertEquals(42, received.readInt());
} finally {
    received.release();
}
~~~

### Outbound ownership

Sau `writeOutbound(buf)` hoặc `ctx.writeAndFlush(buf)`, buffer được chuyển cho pipeline/outbound queue. Khi test lấy ra bằng `readOutbound()`, test chịu trách nhiệm release nếu message reference-counted:

~~~java
ByteBuf sent = channel.readOutbound();
assertNotNull(sent);
try {
    assertEquals(expectedBytes, sent.readableBytes());
} finally {
    sent.release();
}
~~~

### Những assertion hữu ích

- `refCnt()` có giá trị như dự kiến ở điểm chuyển quyền sở hữu.
- Không truy cập buffer sau khi reference count về 0.
- Không release hai lần.
- Buffer được giải phóng cả trên success, exception, timeout và executor rejection.
- `finishAndReleaseAll()` dọn các message còn trong hàng đợi inbound/outbound của EmbeddedChannel.

Đừng viết test chỉ để assertion `refCnt() == 0` sau mọi callback nếu code có chủ đích chuyển ownership sang handler kế tiếp. Hãy xác định ai sở hữu buffer ở từng bước, rồi kiểm tra tại đúng điểm chuyển giao.

Với leak detection, có thể chạy test suite ở cấu hình phát hiện phù hợp; tuy nhiên leak detector không thay thế assertion ownership. Nó có overhead và có thể dùng sampling, nên cần kết hợp test xác định.

## 12. Kiểm thử backpressure và write buffering

Một handler có thể tạo phản hồi nhanh hơn client đọc dữ liệu. Khi outbound buffer tăng, `Channel.isWritable()` có thể chuyển thành false dựa trên `WriteBufferWaterMark`.

Có thể cấu hình watermark nhỏ trong test để dễ kích hoạt trạng thái không writable:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(
    new ChannelOutboundHandlerAdapter()
);
channel.config().setWriteBufferWaterMark(
    new WriteBufferWaterMark(8, 16)
);
~~~

Tuy nhiên, chỉ set watermark không tự đảm bảo test đã vượt ngưỡng. Cần ghi đủ bytes **chưa flush** qua `write()` để pending outbound bytes tăng, rồi kiểm tra `isWritable()` và callback `channelWritabilityChanged`. Chi tiết accounting phụ thuộc transport/embedded outbound buffer và phiên bản Netty; hãy xác nhận hành vi với API đang dùng.

Khi test backpressure, nên kiểm tra:
- Handler dừng hoặc giảm tạo response khi Channel không writable.
- Khi trạng thái writable trở lại, handler tiếp tục xử lý theo chính sách.
- Queue ứng dụng có giới hạn và reject/timeout khi quá tải.
- Không mất hoặc gửi trùng message trong lúc chuyển trạng thái.
- Đóng Channel giải phóng message đang chờ.

`EmbeddedChannel` hữu ích để test logic phản ứng với writability, nhưng throughput/backpressure thực tế còn phụ thuộc socket send buffer, kernel, network congestion và tốc độ đọc của peer; cần integration/load test cho phần đó.

## 13. Test codec theo ma trận trường hợp

Đừng chỉ có một test “happy path”. Với mỗi codec, hãy lập ma trận:

| Nhóm | Trường hợp cần kiểm thử |
|---|---|
| Kích thước | nhỏ nhất, bình thường, sát giới hạn, vượt giới hạn |
| Framing | header phân mảnh, payload phân mảnh, nhiều frame cùng chunk |
| Encoding | UTF-8 hợp lệ, malformed UTF-8, byte order, signed/unsigned |
| Schema | version cũ/mới, type lạ, thiếu field, field thừa |
| Trạng thái | trước/sau authentication, Channel draining, request sau close |
| Error | exception từ decoder, handler và encoder |
| Ownership | release, retain, chuyển handler, queue reject, close |
| Output | byte order, length prefix, delimiter, flush, không có bytes thừa |

Một cách hiệu quả là test round-trip có kiểm soát:

1. Encode object hợp lệ thành bytes.
2. Đưa bytes qua decoder tương ứng trong một `EmbeddedChannel` khác.
3. So sánh message sau decode với giá trị mong đợi.
4. Test riêng bytes không hợp lệ để chắc chắn decoder từ chối.

Không dùng round-trip đơn lẻ làm bằng chứng đầy đủ: encoder và decoder cùng có một lỗi đối xứng có thể khiến test round-trip vẫn pass dù wire format không tương thích với client thật. Hãy có **golden byte vectors** hoặc test với ví dụ được đặc tả độc lập.

## 14. Tổ chức test để tránh flaky và rò tài nguyên

Một cấu trúc test JUnit thường dùng:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(handlerA, handlerB);
try {
    // Arrange: tạo input và trạng thái ban đầu.
    // Act: writeInbound/writeOutbound, chạy task cần thiết.
    // Assert: kiểm tra output, state, exception và ownership.
} finally {
    channel.finishAndReleaseAll();
}
~~~

Nguyên tắc:

- Mỗi test tạo Channel và handler state riêng; không chia sẻ một handler mutable giữa nhiều Channel trừ khi handler được thiết kế `@Sharable` và thread-safe.
- Luôn dọn Channel trong `finally` hoặc `@AfterEach`, kể cả assertion ném lỗi.
- Release `ByteBuf` mà test lấy ra từ inbound/outbound queue.
- Không gọi `readInbound()`/`readOutbound()` quá nhiều lần mà không kiểm tra null; đọc queue sẽ tiêu thụ message.
- Chạy `runPendingTasks()` sau thao tác nếu code đã enqueue task cần được xử lý trong embedded event loop.
- Không phụ thuộc thời gian máy hoặc thứ tự thread ngẫu nhiên; dùng latch/controllable executor cho test đồng bộ hóa khi cần.
- Không dùng port thật trong unit test EmbeddedChannel; nếu cần test bind/connect, hãy chuyển sang integration test.
- Dùng test names mô tả hành vi và failure condition, không chỉ tên class.

Một test fail do `IllegalReferenceCountException` thường là tín hiệu ownership chưa rõ. Đừng “sửa” bằng cách gọi `retain()` ở mọi nơi; hãy xác định chính xác chuyển giao và điểm release tương ứng.

## 15. `EmbeddedChannel` không thay thế integration test

`EmbeddedChannel` kiểm tra logic pipeline trong bộ nhớ. Nó không mô phỏng đầy đủ:

- TCP retransmission, packet loss, congestion window, half-open connection và kernel socket buffer.
- UDP datagram loss/reordering, MTU, fragmentation ở tầng IP và behavior của network interface.
- TLS handshake thực, certificate validation, cipher negotiation, ALPN và tương tác với peer thật.
- NAT, firewall, load balancer, proxy idle timeout và DNS.
- OS-specific socket options như `SO_KEEPALIVE`, send/receive buffer và behavior khi close.
- Scheduling/CPU contention thực tế của nhiều EventLoop và thread pool dưới tải.
- Hiệu năng throughput/latency ở quy mô production.

Một chiến lược kiểm thử cân bằng:

| Tầng test | Công cụ | Mục tiêu |
|---|---|---|
| Unit pipeline | `EmbeddedChannel` | Handler, codec, state, exception, ownership |
| Integration local | Server/client Netty thật trên loopback | Bind/connect, TLS, socket options, close |
| Protocol compatibility | Client/server độc lập hoặc golden vectors | Wire format và version compatibility |
| Fault injection | Proxy/network emulator | Delay, drop, reset, half-open, timeout |
| Load/stress | Load generator và metrics | Throughput, p99, memory, EventLoop lag, backpressure |

Không nên bỏ integration test chỉ vì toàn bộ EmbeddedChannel tests đều pass. Ngược lại, không cần mở socket thật cho mọi trường hợp kiểm tra một nhánh `if` trong handler; chọn đúng tầng test giúp suite nhanh và dễ chẩn đoán.

## 16. Ví dụ test tổng hợp một pipeline đơn giản

Giả sử pipeline gồm frame decoder, handler xử lý PING và outbound encoder. Ta muốn xác nhận một frame hợp lệ tạo đúng PONG trên wire.

~~~java
@Test
void pingFrameProducesExpectedWireResponse() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4),
        new LengthFieldPrepender(4),
        new PingResponseEncoder(),
        new PingFrameHandler()
    );
    try {
        ByteBuf request = Unpooled.buffer();
        request.writeInt(2); // body length
        request.writeByte(1); // protocol version
        request.writeByte(1); // PING

        channel.writeInbound(request);

        ByteBuf response = channel.readOutbound();
        assertNotNull(response);
        try {
            assertEquals(6, response.readableBytes());
            assertEquals(2, response.readInt());
            assertEquals(1, response.readUnsignedByte());
            assertEquals(3, response.readUnsignedByte()); // PONG
            assertFalse(response.isReadable());
        } finally {
            response.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Đây là skeleton minh họa; `PingFrameHandler` và `PingResponseEncoder` là các handler ứng dụng cần định nghĩa theo protocol. Phải đặt outbound handler đúng thứ tự: `LengthFieldPrepender` thêm length prefix cho message được encoder tạo ra. Nếu handler tự tạo frame đã có prefix thì không thêm prepender lần nữa.

Test tổng hợp này hữu ích nhưng không thay thế test riêng cho:
- Frame decoder khi fragmented/coalesced.
- Handler nhận type sai và payload thừa.
- Encoder khi payload rỗng/lớn.
- ByteBuf reference counting trên từng đường lỗi.
- Lifecycle khi Channel đóng giữa xử lý.

## 17. Quy trình thực hành khi viết một test pipeline

Với một feature Netty mới, có thể đi theo quy trình:

1. **Xác định contract:** input là object hay bytes? Message nào được phép? Output và error behavior mong đợi là gì?
2. **Xác định ranh giới pipeline:** decoder nào tạo message, handler nào tiêu thụ/chuyển tiếp, encoder nào tạo wire bytes?
3. **Viết happy path trước:** dùng EmbeddedChannel kiểm tra một input hợp lệ và output chính xác.
4. **Thêm trường hợp biên:** fragmented/coalesced frames, length sai, type/version lạ, empty payload, oversized input.
5. **Kiểm tra lifecycle và exception:** Channel active/inactive, close, user event, exceptionCaught, timer cleanup.
6. **Kiểm tra ownership:** ByteBuf được release/chuyển giao đúng trên success, error, cancel và queue rejection.
7. **Kiểm tra flow control:** Channel writability, in-flight limit, queue bounded và slow consumer.
8. **Bổ sung integration test:** chỉ những hành vi cần socket/TLS/OS/network thật mới chạy ở tầng này.
9. **Quan sát kết quả:** test phải cho biết fail ở framing, handler, encoding, ownership hay lifecycle; tránh một test quá lớn khó tìm nguyên nhân.

### Câu hỏi tự kiểm tra

1. Vì sao một lần `channelRead()` không tương ứng một frame TCP? **TCP là byte stream**, nên decoder phải ghép bytes và tách frame theo protocol.
2. `writeInbound()` đã bàn giao một `ByteBuf` cho pipeline; test có nên release lại input ngay sau lệnh đó không? **Không**, ownership đã chuyển cho pipeline.
3. `readOutbound()` trả một `ByteBuf`; ai release? **Test**, sau khi assertion hoàn tất.
4. `runScheduledPendingTasks()` có phải API tua đồng hồ ảo tùy ý không? **Không**; nó chạy scheduled tasks đã đến hạn theo embedded event loop. Dùng scheduler/clock có thể điều khiển khi cần test deadline xác định.
5. EmbeddedChannel có chứng minh `SO_KEEPALIVE` hoạt động trên Linux/Windows không? **Không**; cần socket integration test trên môi trường mục tiêu.
6. Round-trip encoder/decoder pass có chứng minh wire format tương thích client khác không? **Không**; cần golden vectors hoặc implementation độc lập.

## 18. Những nguyên tắc cần giữ

`EmbeddedChannel` là công cụ nhanh để kiểm tra **hành vi của ChannelPipeline**: inbound/outbound traversal, framing, codec, lifecycle, exception, user events, scheduled tasks và ownership của `ByteBuf`. Hãy viết test theo hợp đồng protocol, luôn dọn Channel và buffer, kiểm tra cả đường lỗi và các trường hợp frame biên.

Dùng integration test cho socket, TLS, OS options, proxy/network behavior và load thực. Kết hợp hai tầng giúp phát hiện lỗi sớm mà vẫn xác nhận được hành vi khi ứng dụng chạy trên mạng thật. Trong mọi test, hãy làm rõ **message đi qua handler nào, ai đang sở hữu buffer và trạng thái Channel đang ở đâu**; đó là nền tảng để kiểm thử Netty ổn định và có giá trị.
