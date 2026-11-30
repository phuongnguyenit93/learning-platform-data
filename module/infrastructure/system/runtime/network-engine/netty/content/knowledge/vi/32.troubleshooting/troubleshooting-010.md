# Cảnh báo leak và cách lần theo đường giữ tham chiếu

Trong Netty, nhiều đối tượng mang dữ liệu mạng như `ByteBuf` và `ByteBufHolder` sử dụng cơ chế đếm tham chiếu để quản lý bộ nhớ. Cơ chế này giúp Netty tái sử dụng vùng nhớ hiệu quả, đặc biệt với bộ đệm direct và allocator dạng pool. Đổi lại, mỗi nhánh xử lý phải xác định rõ ai đang sở hữu một tham chiếu và tại thời điểm nào trách nhiệm giải phóng được chuyển giao. Chỉ cần một nhánh quên `release()`, giữ bộ đệm trong hàng đợi quá lâu hoặc xử lý sai một đường đi lỗi, bộ nhớ có thể bị giữ lại dù ứng dụng không còn cần dữ liệu đó.

Bài học này tập trung vào cách đọc cảnh báo leak, dựng lại vòng đời của một `ByteBuf`, tìm điểm làm mất quyền sở hữu và sửa lỗi mà không tạo ra double release hoặc lỗi truy cập bộ nhớ đã giải phóng. Đây là kỹ năng cần thiết khi xây dựng client/server bất đồng bộ với Netty: dữ liệu đi qua EventLoop, pipeline handler, codec, tác vụ nền và các callback có thể hoàn tất ở những thời điểm khác nhau.

## 1. Hiểu đúng cảnh báo leak

Một đối tượng reference-counted thường bắt đầu với `refCnt()` bằng 1. Mỗi lần gọi `retain()` sẽ tăng số tham chiếu; mỗi lần gọi `release()` sẽ giảm số tham chiếu. Khi bộ đếm về 0, đối tượng giải phóng tài nguyên mà nó quản lý. Với `ByteBuf` được cấp phát từ allocator, tài nguyên có thể là vùng nhớ heap hoặc direct được quản lý bởi allocator/pool.

Leak xảy ra khi ứng dụng không đưa bộ đếm về 0, sau đó không còn đường tham chiếu Java hữu ích nào để tiếp tục gọi `release()`. Bộ nhớ vì thế vẫn bị giữ theo cơ chế reference counting. Garbage Collector quản lý vòng đời object Java, nhưng không tự thay thế lời gọi `release()` của Netty. Vì vậy, một `ByteBuf` có thể không còn được ứng dụng sử dụng mà vùng nhớ nền vẫn chưa được trả về allocator.

Thông báo thường gặp có dạng `LEAK: ByteBuf.release() was not called before it's garbage-collected`. Nội dung cụ thể phụ thuộc phiên bản Netty và loại đối tượng. Cảnh báo này cho biết leak detector đã phát hiện một tài nguyên được theo dõi bị thu gom khi chưa được đóng đúng cách. Nó không nhất thiết chỉ ra ngay dòng code đã quên release: stack trace cấp phát thường cho biết nơi tạo tài nguyên, còn các access record (nếu được bật) giúp lần theo những nơi tài nguyên từng đi qua.

Phân biệt bốn tình huống sau trước khi sửa:

| Hiện tượng | Dấu hiệu thường thấy | Hướng điều tra |
|---|---|---|
| Leak tham chiếu | Leak detector báo tài nguyên bị thu gom khi chưa release | Tìm nhánh sở hữu cuối cùng không giải phóng hoặc không chuyển giao rõ ràng |
| Double release | `IllegalReferenceCountException`, bộ đếm bị giảm quá 0 | Tìm hai nơi cùng cho rằng mình sở hữu tham chiếu cuối cùng |
| Use-after-release | Truy cập buffer có `refCnt()` bằng 0 hoặc đã bị giải phóng | Tìm nơi dùng dữ liệu sau khi chuyển giao hoặc sau khi handler kết thúc |
| Giữ tài nguyên quá lâu | Không nhất thiết có leak report, nhưng số buffer đang giữ hoặc bộ nhớ direct tăng | Kiểm tra hàng đợi, cache, tác vụ nền và các luồng bị nghẽn |

Leak và giữ tài nguyên quá lâu có liên quan nhưng không hoàn toàn giống nhau. Một buffer vẫn còn được tham chiếu hợp lệ trong một hàng đợi có thể chưa bị leak detector báo, nhưng nếu hàng đợi không giới hạn hoặc tác vụ không bao giờ hoàn tất thì bộ nhớ vẫn tăng. Ngược lại, double release thường gây lỗi ngay tại thời điểm giảm bộ đếm, chứ không phải là một leak.

## 2. Đọc và cấu hình ResourceLeakDetector

Netty cung cấp `ResourceLeakDetector` để theo dõi một mẫu các tài nguyên reference-counted và ghi log khi phát hiện tài nguyên bị bỏ quên. Các mức thường dùng là:

| Mức | Hành vi khái quát | Khi nên dùng |
|---|---|---|
| `DISABLED` | Tắt theo dõi leak | Chỉ dùng khi đã cân nhắc rõ tác động và có cơ chế giám sát khác phù hợp |
| `SIMPLE` | Theo dõi theo mẫu với chi phí thấp | Mức mặc định phù hợp cho nhiều môi trường chạy thông thường |
| `ADVANCED` | Theo dõi theo mẫu và ghi thêm lịch sử truy cập gần đây | Điều tra lỗi ở môi trường tái hiện được, cần biết buffer đã đi qua đâu |
| `PARANOID` | Theo dõi mọi tài nguyên được tạo | Kiểm thử có kiểm soát, đặc biệt khi cần tăng khả năng bắt lỗi hiếm |

Tên và chi tiết cấu hình có thể thay đổi theo phiên bản Netty. Trong một bài kiểm thử hoặc một tiến trình chẩn đoán riêng, có thể đặt mức bằng API:

```java
import io.netty.util.ResourceLeakDetector;

ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.ADVANCED);
```

Để tăng khả năng phát hiện trong một bài kiểm thử cô lập, có thể dùng:

```java
ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID);
```

`PARANOID` có thể tăng đáng kể chi phí theo dõi và lượng log. Không nên bật rộng rãi trong production chỉ để hy vọng tìm được lỗi; hãy tái hiện trên môi trường kiểm thử hoặc một tiến trình chẩn đoán có kiểm soát. Khi thay đổi mức bằng API tĩnh trong test suite, lưu mức cũ và khôi phục trong `finally` để tránh ảnh hưởng các test chạy sau.

Khi đọc log, tập trung vào các phần sau:

1. **Loại tài nguyên và thông báo leak:** xác định đối tượng bị theo dõi là `ByteBuf`, holder hay loại tài nguyên reference-counted khác.
2. **Allocation trace:** tìm vị trí cấp phát. Đây là điểm bắt đầu dựng vòng đời, chưa chắc là nơi gây lỗi.
3. **Recent access records:** nếu mức theo dõi có ghi lịch sử, xem những handler hoặc thao tác cuối cùng đã truy cập tài nguyên.
4. **Hint do ứng dụng cung cấp:** những lời gọi `touch(hint)` có thể bổ sung ngữ cảnh như tên hàng đợi, bước giải mã hoặc tác vụ nền.

Ví dụ gắn dấu mốc khi chuyển buffer qua một ranh giới bất đồng bộ:

```java
ByteBuf retained = input.retainedDuplicate();
retained.touch("queued for asynchronous message processing");
```

`touch()` không tăng hoặc giảm reference count, cũng không sửa lỗi sở hữu. Nó chỉ thêm thông tin chẩn đoán khi leak-aware buffer hỗ trợ ghi access record ở mức hiện tại. Hãy dùng hint ngắn, ổn định và có ý nghĩa; tránh đưa dữ liệu nhạy cảm của request vào log.

Leak detector có tính chất chẩn đoán dựa trên việc theo dõi và thu gom đối tượng, nên cảnh báo có thể xuất hiện trễ so với thời điểm đường xử lý bị lỗi. Không nên coi việc chưa thấy log ngay sau một request là bằng chứng không có leak. Kết hợp log với kiểm tra reference count, kiểm thử đường đi lỗi và quan sát bộ nhớ trong một khoảng thời gian đủ dài.

## 3. Dựng lại vòng đời và quyền sở hữu ByteBuf

Khi lần theo leak, hãy viết lại đường đi của buffer thành các bước có chủ sở hữu rõ ràng:

```text
allocate / decode
       |
       v
handler A owns one reference
       |
       +---- consume and release
       |
       +---- transfer to handler B
       |
       +---- retain, then hand to async task
                                  |
                                  v
                         task completes or fails
                                  |
                                  v
                              release
```

Ở mỗi mũi tên, trả lời hai câu hỏi: tham chiếu nào đang được chuyển giao, và ai phải release nó khi công việc kết thúc? Nếu không thể trả lời, đó là điểm cần xem kỹ trong code.

### Handler nhận dữ liệu inbound

Với `ChannelInboundHandlerAdapter`, handler nhận message và phải quản lý việc giải phóng khi tiêu thụ message. Nếu handler chuyển tiếp message bằng `ctx.fireChannelRead(msg)`, quyền sở hữu tham chiếu được chuyển cho handler tiếp theo; handler hiện tại không release thêm sau khi chuyển tiếp thành công.

Ví dụ handler tiêu thụ `ByteBuf` và không chuyển tiếp:

```java
public final class InspectAndDiscardHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            if (msg instanceof ByteBuf buf) {
                inspect(buf);
            }
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }

    private void inspect(ByteBuf buf) {
        // Đọc dữ liệu đồng bộ trong thời gian handler đang sở hữu message.
    }
}
```

Ví dụ trên phù hợp khi handler thực sự tiêu thụ hoặc loại bỏ message. Nếu cần chuyển tiếp, phải chuyển tiếp đúng một lần và không release message sau khi quyền sở hữu đã được giao cho downstream. Khi handler chỉ xử lý một số loại message, các loại còn lại cũng cần có đường chuyển tiếp hoặc giải phóng rõ ràng.

`SimpleChannelInboundHandler<T>` thường tự release message sau khi `channelRead0()` kết thúc, vì vậy rất tiện cho xử lý đồng bộ:

```java
public final class LoggingHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        logHeader(msg);
        // msg được SimpleChannelInboundHandler tự release sau khi method kết thúc.
    }
}
```

Nếu cần giữ message sau khi `channelRead0()` trả về, phải gọi `retain()` hoặc tạo một view retained trước khi lưu hay chuyển cho tác vụ khác. Nếu không, auto-release sẽ làm buffer mất hiệu lực khi tác vụ nền sử dụng nó.

### Chuyển buffer sang tác vụ bất đồng bộ

Một lỗi phổ biến là đưa trực tiếp `msg` vào executor rồi để handler kết thúc. Với `SimpleChannelInboundHandler`, message sẽ được auto-release; với handler khác, quyền sở hữu có thể đã được chuyển hoặc giải phóng ở một nơi khác. Tác vụ nền vì vậy có thể đọc một buffer đã hết tham chiếu.

Hãy tạo một tham chiếu được giữ lại cho tác vụ, rồi release trong `finally` khi tác vụ hoàn tất:

```java
public final class AsyncHandler extends SimpleChannelInboundHandler<ByteBuf> {
    private final Executor executor;

    public AsyncHandler(Executor executor) {
        this.executor = executor;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        ByteBuf taskBuffer = msg.retainedDuplicate();
        try {
            executor.execute(() -> {
                try {
                    process(taskBuffer);
                } finally {
                    taskBuffer.release();
                }
            });
        } catch (RejectedExecutionException e) {
            // Executor từ chối nhận task: task chưa nhận quyền sở hữu buffer.
            taskBuffer.release();
            throw e;
        }
    }

    private void process(ByteBuf buffer) {
        // Chỉ truy cập buffer trong thời gian task đang giữ tham chiếu.
    }
}
```

Trong ví dụ này, `retainedDuplicate()` tạo view có reader/writer index riêng nhưng chia sẻ vùng nhớ và reference count với buffer gốc; thao tác retained làm tăng số tham chiếu. `SimpleChannelInboundHandler` sau đó release tham chiếu inbound của nó, còn tác vụ nền release tham chiếu đã nhận. Nhánh executor từ chối task cũng phải release vì chưa có task nào chịu trách nhiệm đó.

Nếu executor hỗ trợ hủy tác vụ, timeout hoặc shutdown, cần bảo đảm mọi tác vụ bị loại bỏ trước khi chạy cũng giải phóng buffer đã được giao cho chúng. Đừng chỉ đặt `release()` trong thân `Runnable` rồi bỏ qua trường hợp task bị hủy khỏi hàng đợi trước khi thân hàm bắt đầu. Với hàng đợi do ứng dụng quản lý, hãy định nghĩa rõ ai dọn các phần tử còn lại khi đóng channel hoặc dừng service.

### Tạo buffer và chuyển cho outbound pipeline

Khi ứng dụng tạo một buffer mới để ghi ra channel, sau khi gọi `write()` hoặc `writeAndFlush()` thành công, quyền sở hữu message được chuyển cho outbound pipeline/Netty. Không release buffer lần nữa ở phía caller sau khi đã chuyển giao. Nếu quá trình tạo hoặc encode thất bại trước lúc chuyển giao, caller vẫn phải giải phóng buffer.

Một mẫu quản lý nhánh lỗi:

```java
ByteBuf response = ctx.alloc().buffer();
try {
    encodeResponse(response);
    ctx.writeAndFlush(response);
    response = null; // Đã chuyển quyền sở hữu cho outbound pipeline.
} finally {
    ReferenceCountUtil.safeRelease(response);
}
```

Sau lệnh ghi, biến được đặt thành `null` để khối `finally` chỉ giải phóng buffer nếu việc encode hoặc chuyển giao thất bại trước đó. Khi một handler outbound tạo message mới hoặc giữ lại message để ghi sau, cũng phải áp dụng cùng nguyên tắc: mỗi tham chiếu có đúng một chủ sở hữu tại mỗi thời điểm.

`ReferenceCountUtil.safeRelease()` hữu ích trong một số nhánh dọn dẹp mà việc release lặp lại có thể làm nhiễu xử lý lỗi. Nó không thay thế việc thiết kế quyền sở hữu chính xác. Nếu dùng `safeRelease()` để che mọi lỗi, double release và nhánh chuyển giao sai có thể bị giấu đi.

## 4. Những điểm dễ làm mất dấu tham chiếu

### Buffer dẫn xuất: slice, duplicate và copy

Không phải mọi API tạo buffer mới đều tạo vùng nhớ độc lập. Các API như `slice()`, `readSlice()` và `duplicate()` tạo view chia sẻ vùng nhớ và reference count với buffer gốc; chúng không tự tăng reference count. Nếu view được giữ qua thời điểm buffer gốc bị release, view có thể trở nên không hợp lệ.

Các API như `retainedSlice()`, `readRetainedSlice()` và `retainedDuplicate()` tạo view có giữ thêm một tham chiếu. Mỗi tham chiếu được giữ thêm vẫn phải được release đúng một lần. `copy()` tạo vùng dữ liệu độc lập với vòng đời reference count riêng, đổi lại có chi phí sao chép bộ nhớ.

| API | Vùng nhớ | Tác động reference count | Lưu ý sở hữu |
|---|---|---|---|
| `slice()` / `readSlice()` | Chia sẻ với buffer gốc | Không tự tăng | Chỉ dùng khi vòng đời của buffer gốc còn bảo đảm |
| `duplicate()` | Chia sẻ với buffer gốc | Không tự tăng | Index độc lập, vòng đời vẫn phụ thuộc tham chiếu chung |
| `retainedSlice()` / `readRetainedSlice()` | Chia sẻ với buffer gốc | Tăng một tham chiếu | Phải release view sau khi dùng |
| `retainedDuplicate()` | Chia sẻ với buffer gốc | Tăng một tham chiếu | Phù hợp khi cần view sống lâu hơn tham chiếu hiện tại |
| `copy()` | Vùng nhớ độc lập | Có bộ đếm riêng ban đầu | Phải release bản sao theo vòng đời riêng |

Lỗi hay gặp là gọi `slice()`, đưa view vào queue, rồi release buffer gốc ngay khi handler kết thúc. Lỗi ngược lại là dùng `retainedSlice()` nhưng quên release view khi queue hoàn tất. Cũng cần tránh release cả view và buffer gốc nhiều lần theo giả định chúng có bộ đếm riêng: các view chia sẻ cùng reference count trừ khi API nói rõ khác.

### CompositeByteBuf và ByteBufHolder

`CompositeByteBuf` quản lý các component được thêm vào nó. Khi thêm component, cần xem API đang dùng và quy ước ownership của Netty: component được chuyển cho composite quản lý, và khi composite được release thì các component tương ứng cũng được giải phóng. Không tiếp tục release một component đã chuyển quyền sở hữu nếu không chủ động giữ thêm tham chiếu.

`ByteBufHolder` như các message chứa buffer thường triển khai `ReferenceCounted` và ủy quyền vòng đời cho nội dung bên trong. Khi xử lý holder, hãy quản lý holder theo API của nó; không tùy tiện release cả holder lẫn buffer chứa bên trong như thể đó là hai tài nguyên độc lập. Nếu cần giữ nội dung riêng, dùng API retained phù hợp và ghi rõ tham chiếu mới thuộc về ai.

### Hàng đợi, cache và nhánh lỗi

Tập trung tìm các điểm sau trong code:

- `Queue`, `List`, map hoặc cache giữ `ByteBuf`/holder sau khi handler kết thúc.
- Callback, `Promise`, `Future` hoặc task nền có thể không chạy khi timeout, cancel, executor shutdown hoặc channel đóng.
- Nhánh exception trả về sớm trước `release()` hoặc trước khi chuyển giao message.
- Hàng đợi bị giới hạn dung lượng nhưng khi đầy lại bỏ message mà không release.
- Handler chuyển tiếp message trong một nhánh nhưng release message trong `finally` của mọi nhánh.
- Buffer được retain khi enqueue nhưng không release khi dequeue, xử lý thất bại hoặc dọn queue.
- Decoder, aggregator hoặc handler tùy biến giữ dữ liệu dồn tích qua nhiều lần đọc mà không hoàn tất hay dọn dẹp khi channel đóng.

Với queue, nên gói cả thao tác nhận và giải phóng vào một abstraction có quy ước rõ. Ví dụ, nếu queue sở hữu buffer sau khi enqueue thành công thì consumer phải release sau khi xử lý, còn đường enqueue thất bại phải release ngay tại producer. Quy ước này cần được áp dụng cả khi queue bị đóng và khi các phần tử còn tồn tại bị loại bỏ.

## 5. Quy trình lần theo một leak report

Khi có cảnh báo leak, thực hiện theo trình tự sau để thu hẹp phạm vi:

1. **Thu thập log đầy đủ.** Giữ nguyên allocation trace, recent access records, tên thread, loại buffer và thời điểm xảy ra. Một dòng log rút gọn thường không đủ để xác định đường đi.
2. **Tái hiện có kiểm soát.** Xác định request, protocol frame, kích thước dữ liệu và tải đồng thời có thể kích hoạt lỗi. Dùng `ADVANCED` để tăng thông tin lịch sử; chỉ dùng `PARANOID` trong test hoặc tiến trình cô lập.
3. **Bắt đầu từ allocation trace.** Tìm nơi tạo buffer hoặc nơi codec cấp phát. Ghi lại các handler và service có thể nhận tài nguyên đó.
4. **Lần theo mọi nhánh.** Với mỗi nơi nhận buffer, xác định nó tiêu thụ, chuyển tiếp, retain, lưu vào queue hay tạo view. Kiểm tra cả nhánh thành công, exception, cancel, timeout và channel close.
5. **Đối chiếu số lần giữ và release.** Mỗi `retain()` hoặc API retained phải có một điểm kết thúc chịu trách nhiệm release. Mỗi lần chuyển giao phải có một bên nhận ownership rõ ràng.
6. **Sửa tại ranh giới sở hữu.** Thêm release ở nhánh thực sự kết thúc quyền sở hữu, hoặc retain trước khi giao cho tác vụ sống lâu hơn. Tránh thêm release theo phỏng đoán ở nhiều lớp.
7. **Kiểm tra cả lỗi đối nghịch.** Sau khi sửa leak, xác minh không xuất hiện double release hoặc use-after-release, đặc biệt khi handler tự động release hoặc task có thể bị hủy.
8. **Chạy lại test và quan sát.** Dùng test tái hiện, kiểm tra log leak và theo dõi xu hướng bộ nhớ trong cùng điều kiện tải. Leak detector không thay thế kiểm tra dung lượng queue và thời gian giữ buffer.

Một cách hữu ích là vẽ bảng ownership cho đường xử lý đang điều tra:

| Điểm trong luồng | Hành động | Chủ sở hữu sau hành động | Nơi release dự kiến |
|---|---|---|---|
| Decoder cấp phát | Tạo buffer với ref count ban đầu | Decoder/handler nhận message | Handler tiêu thụ hoặc handler downstream |
| Handler chuyển tiếp | `ctx.fireChannelRead(msg)` | Handler downstream | Handler downstream hoặc nơi nó chuyển tiếp tiếp |
| Handler đưa sang worker | `retainedDuplicate()` rồi enqueue thành công | Worker/task | `finally` của task hoặc bộ dọn task bị hủy |
| Worker hoàn tất | Xử lý xong | Không còn chủ sở hữu của tham chiếu worker | `release()` trong `finally` |
| Tạo outbound message | `writeAndFlush(msg)` | Outbound pipeline/Netty | Netty trong quá trình xử lý write |

Bảng này giúp phát hiện hai lỗi đối xứng: một tham chiếu không có ai nhận trách nhiệm release, hoặc hai thành phần cùng nghĩ mình là chủ sở hữu và cùng release.

## 6. Kiểm thử đường đi sở hữu và giải phóng

`EmbeddedChannel` cho phép kiểm thử handler và pipeline mà không cần mở socket thật. Với test reference counting, cần kiểm tra cả message đầu vào, message đầu ra, các buffer giữ trong task và phần tử còn lại trong queue.

Ví dụ khung kiểm thử bảo đảm dọn message còn nằm trong channel:

```java
ResourceLeakDetector.Level previous = ResourceLeakDetector.getLevel();
ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID);

EmbeddedChannel channel = new EmbeddedChannel(new MyInboundHandler());
try {
    ByteBuf input = Unpooled.copiedBuffer("hello", CharsetUtil.UTF_8);
    channel.writeInbound(input);

    // Đọc và kiểm tra kết quả theo hợp đồng của handler.
    Object inbound = channel.readInbound();
    ReferenceCountUtil.release(inbound);
} finally {
    channel.finishAndReleaseAll();
    ResourceLeakDetector.setLevel(previous);
}
```

Đoạn code là khung minh họa; test thực tế cần điều chỉnh kiểu message và ownership theo handler đang kiểm thử. Nếu handler chuyển message ra ngoài qua queue riêng hoặc executor, `finishAndReleaseAll()` không tự dọn các tài nguyên do queue/task của ứng dụng nắm giữ. Test phải đóng queue, chờ hoặc hủy task theo cơ chế của ứng dụng và release mọi phần tử còn lại.

Ngoài leak detector, có thể kiểm tra `refCnt()` ở các ranh giới mà hợp đồng sở hữu đã được xác định. Ví dụ, sau khi consumer release một buffer được test quản lý, kiểm tra reference count đã về 0. Không nên viết assertion dựa trên một giá trị ref count trung gian khi nhiều handler hoặc tác vụ hợp lệ cùng chia sẻ buffer; hãy kiểm tra tại điểm ownership đã kết thúc.

Nên có test riêng cho các tình huống:

- Xử lý message bình thường và chuyển tiếp qua nhiều handler.
- Handler loại bỏ message hoặc gặp exception trước khi chuyển tiếp.
- Executor nhận task, executor từ chối task và task bị hủy khi shutdown.
- Queue đầy, queue đóng và service dọn các phần tử chưa xử lý.
- Buffer dẫn xuất được dùng sau khi handler gốc kết thúc.
- Channel đóng trong khi còn message hoặc tác vụ đang giữ tham chiếu.

## 7. Ví dụ điều tra: leak chỉ xuất hiện khi worker bị nghẽn

Giả sử một handler nhận `ByteBuf`, gọi `executor.execute(() -> decode(msg))` rồi trả về. Khi tải thấp, worker xử lý nhanh nên lỗi có thể khó nhận ra. Khi executor bị nghẽn, handler kết thúc trước khi worker đọc dữ liệu. Nếu handler là `SimpleChannelInboundHandler`, Netty tự release message sau `channelRead0()`, khiến worker có thể gặp `IllegalReferenceCountException`. Nếu code đã retain để tránh lỗi này nhưng task bị loại khỏi queue khi shutdown mà không chạy `finally`, tham chiếu lại bị leak.

Hãy điều tra theo hai ranh giới. Thứ nhất, lúc enqueue thành công, task phải nhận một tham chiếu riêng bằng API retained; lúc enqueue thất bại, producer phải release tham chiếu đó. Thứ hai, khi task chạy xong, task release trong `finally`; khi task bị hủy trước khi chạy, cơ chế hủy phải release thay cho task. Sau đó kiểm thử cả trạng thái executor bình thường, queue đầy và shutdown.

Điểm quan trọng là một `finally` trong thân task chỉ bao phủ trường hợp thân task đã bắt đầu. Nó không bao phủ một `Runnable` bị loại khỏi queue trước khi chạy. Thiết kế ownership của hàng đợi phải bao gồm cả vòng đời chưa chạy.

## 8. Nguyên tắc tránh leak trong code Netty

- Viết rõ hợp đồng ownership cho mỗi handler: tiêu thụ, chuyển tiếp hay giữ lại để xử lý sau.
- Dùng `SimpleChannelInboundHandler` cho xử lý đồng bộ phù hợp với auto-release; retain khi cần kéo dài vòng đời qua thời điểm method kết thúc.
- Dùng `try/finally` cho tham chiếu mà code hiện tại đang sở hữu, nhất là khi có exception.
- Khi enqueue hoặc chuyển sang executor, xử lý cả trường hợp nhận thành công, từ chối, hủy và shutdown.
- Phân biệt API tạo view chia sẻ tham chiếu với API retained; không suy luận rằng một object Java mới luôn có bộ đếm độc lập.
- Ghi chú bằng `touch(hint)` tại ranh giới khó quan sát khi cần điều tra, nhưng không coi hint là cơ chế quản lý vòng đời.
- Không dùng `safeRelease()` để che một mô hình ownership chưa rõ ràng.
- Kết hợp leak detector với test reference count, test exception/cancel và giám sát queue/bộ nhớ direct.

Khi một cảnh báo xuất hiện, hãy bắt đầu từ allocation trace, lần qua từng lần chuyển giao và tìm điểm cuối cùng còn chịu trách nhiệm cho tham chiếu. Khi mỗi tham chiếu có đúng một chủ sở hữu và mọi nhánh kết thúc đều có release tương ứng, việc điều tra leak trở nên có hệ thống; đồng thời nguy cơ sửa leak thành double release hoặc use-after-release cũng giảm đáng kể.
