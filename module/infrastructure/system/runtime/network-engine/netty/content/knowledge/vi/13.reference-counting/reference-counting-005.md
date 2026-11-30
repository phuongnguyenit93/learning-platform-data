# Derived buffer, retainedSlice và retainedDuplicate

Trong Netty, nhiều thao tác với `ByteBuf` **không sao chép byte** mà chỉ tạo một **view** (góc nhìn) mới trỏ đến cùng vùng nhớ. Ví dụ `slice()` tạo view trên một đoạn dữ liệu, `duplicate()` tạo view có bộ chỉ số đọc/ghi riêng, còn `retainedSlice()` và `retainedDuplicate()` giữ thêm quyền tham chiếu để view có thể sống độc lập với thời điểm bên sở hữu buffer gốc gọi `release()`.

Cơ chế này giúp hạn chế copy dữ liệu khi tách header/payload, chuyển tiếp frame, triển khai codec hoặc phát phản hồi trong Netty. Nhưng nó cũng là nguồn gốc của nhiều lỗi khó tái hiện: **use-after-release, double-release, giữ nguyên một vùng direct memory lớn chỉ để dùng vài byte, hoặc thay đổi dữ liệu đang được một Channel khác gửi**.

Bài thuộc chương **Quản lý tham chiếu** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Mục tiêu là hiểu chính xác khác biệt giữa **view không retained**, **view có retained ownership** và **bản copy độc lập**; áp dụng trong `ChannelPipeline`, `SimpleChannelInboundHandler`, xử lý bất đồng bộ với `EventLoop`, kiểm thử `EmbeddedChannel` và tổ chức backpressure đúng cách.

## 1. Derived buffer là gì?

`Derived buffer` là một `ByteBuf` được tạo từ một `ByteBuf` khác bằng thao tác như `slice()` hoặc `duplicate()`. Thông thường, nó **chia sẻ cùng storage** với buffer nguồn:

~~~text
Storage chứa:     [ H ][ D ][ R ][ P ][ I ][ N ][ G ]
                    0    1    2    3    4    5    6
                     \_________    \_______________
                         |                 |
                         |                 +-- payload slice(3, 4)
                         |
                         +-- header slice(0, 3)

Original ByteBuf:
  dữ liệu = HDRPING, capacity / indexes của original

Header view:
  dữ liệu = HDR, readerIndex=0, writerIndex=3

Payload view:
  dữ liệu = PING, readerIndex=0, writerIndex=4

Các view khác nhau có thể cùng truy cập một storage.
Không có bản sao byte chỉ vì xuất hiện hai ByteBuf object.
~~~

**Chia sẻ storage** đồng nghĩa một thay đổi tại byte tương ứng của view A có thể nhìn thấy qua view B. **Chỉ số đọc/ghi có thể độc lập** không đồng nghĩa dữ liệu độc lập; mỗi view có thể đọc ở vị trí riêng nhưng vẫn cùng nhìn vào các byte ban đầu.

Hai thuộc tính cần phân biệt:

- **Memory/storage ownership:** vùng nhớ bên dưới được giữ hợp lệ trong bao lâu, ai phải `release()`.
- **Read/write indexes:** view đang nhìn đoạn nào và tiến chỉ số nào khi gọi `readByte()` hoặc `writeByte()`.

Nếu chỉ quan tâm dữ liệu có bị sao chép hay không, bạn mới hiểu **một nửa** câu chuyện; nửa còn lại là **reference counting**.

## 2. Nắm lại reference counting trước khi dùng view

Những `ByteBuf` tham chiếu đếm có phương thức `refCnt()`, `retain()` và `release()`:

- `retain()`: giữ thêm một quyền tham chiếu đến dữ liệu, dùng khi cần kéo dài vòng đời buffer.
- `release()`: trả một quyền tham chiếu; khi không còn quyền tham chiếu, storage có thể được thu hồi hoặc tái sử dụng.
- `refCnt()`: phục vụ chẩn đoán và hiểu cơ chế, **không nên** được dùng làm điều kiện thay thế một hợp đồng ownership.
- Sử dụng ByteBuf sau khi quyền sở hữu và lifetime hợp lệ đã kết thúc có thể gây `IllegalReferenceCountException` hoặc hành vi không còn hợp lệ theo contract.

~~~text
                 Một vùng ByteBuf storage
                          |
                 owner ban đầu có ref
                          |
             +------------+-------------+
             |                          |
        Chỉ mượn view               Giữ view về sau
        slice()/duplicate()          retainedSlice()
             |                      retainedDuplicate()
     Không tăng lifetime                 |
             |                       thêm quyền giữ
     Parent owner release                 |
             |                      Parent release
     View KHÔNG còn bảo đảm               |
     sử dụng an toàn                  retained view
                                     vẫn còn hợp lệ
                                          |
                                retained view.release()
                                          |
                                     tài nguyên được
                                   thu hồi khi đủ điều kiện
~~~

Trong Netty 4.x, `slice()` và `duplicate()` không tự tăng reference count. Các thao tác `retainedSlice()`, `retainedDuplicate()` tạo view **giữ thêm quyền sử dụng storage**. Với các implementation pooled/derived, cách biểu diễn bộ đếm của view và parent có thể khác nhau; không thiết kế logic dựa trên giả định `view.refCnt()` phải luôn bằng một giá trị cụ thể của `parent.refCnt()`.

**Quy tắc thực hành quan trọng hơn con số refCnt:** mỗi quyền sở hữu được chuyển hoặc được retain phải có **một lần release tương ứng bởi bên sở hữu cuối cùng**. Không release một view không retained như thể nó là một bản sao độc lập, rồi vẫn sử dụng parent.

### Retain không phải copy

`retain()` tăng quyền giữ tham chiếu; nó **không copy dữ liệu**. Nếu bạn cần bản sao có thể sửa tự do mà không ảnh hưởng đến nguồn, hãy dùng `copy()` hoặc tự sao chép thành `byte[]`.

## 3. So sánh các thao tác tạo derived buffer

| API | Đoạn dữ liệu nhìn thấy | Chỉ số riêng? | Copy byte? | Giữ lifetime riêng để sử dụng sau khi parent release? |
| --- | --- | --- | --- | --- |
| `slice(index, length)` | Một khoảng do chỉ định | Có; thường bắt đầu reader=0, writer=length | Không | **Không** tự retain |
| `readSlice(length)` | `length` byte kể từ reader index hiện tại | Có; parent tiến reader index | Không | **Không** tự retain |
| `duplicate()` | Toàn bộ vùng ByteBuf mà view biểu diễn | Có; khởi tạo từ các index hiện tại | Không | **Không** tự retain |
| `retainedSlice(index, length)` | Một khoảng do chỉ định | Có | Không | **Có**, theo contract retained view |
| `readRetainedSlice(length)` | Đoạn từ reader index; parent tiến reader index | Có | Không | **Có** |
| `retainedDuplicate()` | Toàn bộ vùng ByteBuf mà view biểu diễn | Có | Không | **Có** |
| `copy(index, length)` | Một khoảng do chỉ định | Có | **Có** | **Có**, storage độc lập |

`retainedSlice()` và `retainedDuplicate()` về mặt sử dụng tương đương việc có một view đồng thời được **retain**, nhưng Netty có thể tối ưu implementation khác `slice().retain()` / `duplicate().retain()`. Đừng phụ thuộc vào cấu trúc lớp con hoặc chi tiết bộ đếm nội bộ.

Để tránh nhầm:

- `slice` và `retainedSlice`: cùng ý tưởng **lấy một đoạn byte**, khác quyền giữ lifetime.
- `duplicate` và `retainedDuplicate`: cùng ý tưởng **view toàn bộ buffer và các index độc lập**, khác quyền giữ lifetime.
- `copy`: tạo **dữ liệu độc lập**, phù hợp khi phải sửa nội dung hoặc giữ dữ liệu lâu dài.
- Tiền tố `read` ở `readSlice` / `readRetainedSlice`: thêm hành động **tiến `readerIndex` của nguồn**.

## 4. Slice và readSlice: lấy đúng đoạn byte

Giả sử một bản tin đã được frame decoder tách hoàn chỉnh gồm header 2 byte và payload 4 byte:

~~~text
Original readable bytes:
   [ 0x01 ][ 0x02 ][ P ][ I ][ N ][ G ]
      ^                     ^
      |                     |
  readerIndex          payload bắt đầu
      |
  byte 0,1 = header; byte 2..5 = payload

header:  slice(readerIndex, 2)
payload: slice(readerIndex + 2, 4)
~~~

Dùng `slice(index, length)` khi bạn muốn lấy một đoạn **theo index tuyệt đối trong view hiện tại** mà không thay đổi các index của parent:

~~~java
import io.netty.buffer.ByteBuf;

static void inspectFrame(ByteBuf frame) {
    int start = frame.readerIndex();
    int available = frame.readableBytes();
    if (available < 2) {
        throw new IllegalArgumentException("Missing header");
    }

    ByteBuf headerView = frame.slice(start, 2);
    ByteBuf payloadView = frame.slice(start + 2, available - 2);

    int version = headerView.getUnsignedByte(0);
    int kind = headerView.getUnsignedByte(1);
    int size = payloadView.readableBytes();

    // Đọc các view NGAY trong lúc frame còn sống.
    // Không release riêng headerView/payloadView vì chưa retain.
    // Ví dụ này chỉ inspect, không chuyển ownership đi nơi khác.
}
~~~

Nếu bạn chỉ cần đọc tuần tự, `readSlice(length)` có thể giúp cấu trúc code ngắn hơn:

~~~java
static void readFrameFields(ByteBuf frame) {
    if (frame.readableBytes() < 2) {
        throw new IllegalArgumentException("Missing header");
    }

    ByteBuf header = frame.readSlice(2);
    ByteBuf payload = frame.readSlice(frame.readableBytes());

    // Parent đã tiến readerIndex đến cuối frame.
    // header và payload là borrowed views; chỉ sử dụng
    // khi frame vẫn còn ownership/lifetime hợp lệ.
}
~~~

**Không gửi các view không retained đi xử lý bất đồng bộ** nếu parent sẽ được giải phóng ngay sau callback. `readSlice` có thể tiến reader index nhưng **không** chuyển thành ownership kéo dài.

### Tác động tới arrayOffset

Với heap buffer có `hasArray() == true`, một `slice()` có thể có `arrayOffset()` khác parent. Nếu cần đưa view cho API đồng bộ đọc `byte[]`, luôn dùng:

~~~java
if (payloadView.hasArray()) {
    byte[] bytes = payloadView.array();
    int offset = payloadView.arrayOffset()
            + payloadView.readerIndex();
    int length = payloadView.readableBytes();
    // Chỉ đọc [offset, offset + length) lúc view còn hợp lệ.
}
~~~

Không suy ra direct/heap từ sự tồn tại của một derived view: `slice()` vẫn giữ loại storage nền; `CompositeByteBuf` có thể không có một mảng duy nhất.

## 5. duplicate(): chỉ số độc lập, nội dung vẫn chia sẻ

`duplicate()` phù hợp khi bạn muốn đọc cùng một vùng dữ liệu bằng **một bộ index riêng** mà không di chuyển `readerIndex` của nguồn.

~~~java
ByteBuf original = ...; // Đang sở hữu và còn sống.

ByteBuf view = original.duplicate();

int before = original.readerIndex();
if (view.isReadable()) {
    view.readByte(); // Chỉ readerIndex của view tiến.
}

// original.readerIndex() vẫn là before.
// Nhưng dữ liệu gốc và view vẫn trỏ cùng storage.
~~~

Nếu sửa byte qua `setByte(index, value)`, thay đổi có thể hiện lên cả hai view. Vì thế duplicate **không** phải snapshot và **không tạo thread-safety**.

Khi một tác vụ async cần đọc buffer sau khi callback Netty đã kết thúc, `duplicate()` chưa đủ: hãy cân nhắc `retainedDuplicate()` hoặc copy thành một dạng dữ liệu có ownership độc lập.

## 6. retainedSlice(): giữ payload sau khi parent bị auto-release

Một tình huống phổ biến trong Netty: `SimpleChannelInboundHandler<ByteBuf>` mặc định **auto-release** inbound message sau khi `channelRead0()` kết thúc. Handler chỉ muốn chuyển phần payload của frame sang outbound hoặc downstream, không copy byte.

**Sai — view không retained:**

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf frame) {
    ByteBuf payload = frame.slice(
            frame.readerIndex() + 2,
            frame.readableBytes() - 2);

    // NGUY HIỂM: frame sẽ bị SimpleChannelInboundHandler
    // auto-release ngay sau khi method này kết thúc.
    ctx.writeAndFlush(payload);
}
~~~

Với một số tình huống write được tiến hành nhanh trong cùng EventLoop, lỗi có thể **không xuất hiện ngay**; nhưng nó vi phạm hợp đồng ownership: Netty có thể còn cần payload sau khi parent đã được release. Không dựa vào may mắn của thời điểm flush.

**Đúng — chuyển một retained view cho outbound:**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class StripTwoByteHeaderHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf frame) {
        final int headerSize = 2;
        if (frame.readableBytes() < headerSize) {
            ctx.close();
            return;
        }

        int payloadStart = frame.readerIndex() + headerSize;
        int payloadLength = frame.readableBytes() - headerSize;

        ByteBuf payload = frame.retainedSlice(
                payloadStart, payloadLength);

        // Giao ownership của payload cho Netty outbound.
        ctx.writeAndFlush(payload)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

        // KHÔNG payload.release() ở đây.
        // Handler sẽ auto-release frame gốc sau callback.
    }
}
~~~

Điểm quan trọng của đoạn mã:

1. `retainedSlice` tạo view trên đúng payload, **không copy** byte.
2. View có một **quyền giữ reference** phù hợp để storage còn hợp lệ khi parent inbound được auto-release.
3. Khi `ctx.writeAndFlush(payload)` thành công ở bước nhận message, ownership outbound chuyển cho Netty. **Không release thêm** payload trong handler.
4. Netty quản lý việc release outbound message theo hợp đồng pipeline; future dùng để quan sát thành công/thất bại, không phải tín hiệu “đến lúc release lại payload bằng tay”.
5. Nếu không gửi outbound mà lưu view để dùng sau, chính đoạn code sở hữu view phải release nó ở mọi nhánh thành công, lỗi và hủy.

Cần lưu ý **cả khối dữ liệu nền vẫn được giữ sống**, không chỉ đoạn payload có kích thước nhỏ; nếu parent là một allocation lớn, giữ một retained slice nhỏ lâu dài cũng có thể ghim vùng nhớ lớn.

## 7. retainedDuplicate(): echo không copy dữ liệu

Khi handler cần phản hồi **toàn bộ phần dữ liệu đang đọc** mà không thay đổi byte, `retainedDuplicate()` thường thuận tiện hơn `copy()`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class EchoBytesHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {

        // Tạo view có reader/writer indexes riêng và
        // giữ thêm quyền sử dụng storage cho outbound.
        ByteBuf outbound = msg.retainedDuplicate();

        ctx.writeAndFlush(outbound)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

        // Không release outbound; Netty đã nhận ownership.
        // msg sẽ được auto-release sau callback.
    }
}
~~~

Tại sao `duplicate()` không đủ? Vì khi `channelRead0` kết thúc, `SimpleChannelInboundHandler` auto-release message nhận được. `duplicate()` không giữ thêm quyền tham chiếu để view chắc chắn còn sống trong lúc write pending; `retainedDuplicate()` giải quyết đúng ranh giới lifetime.

**Nhưng retainedDuplicate không tạo snapshot:** nếu nguồn bị sửa sau khi chuyển ownership, outbound có thể nhìn thấy byte đã bị thay đổi. Với dữ liệu cần bất biến giữa các worker hoặc nhiều Channel, hãy cân nhắc `copy()`, encoding trước khi phát hoặc thiết kế rõ ai được phép sửa vùng nhớ.

### Khi nào copy thay vì retainedDuplicate?

| Yêu cầu | Thường chọn |
| --- | --- |
| Echo nguyên payload, write outbound ngay qua cùng pipeline | `retainedDuplicate()` |
| Lấy một trường payload rồi gửi tiếp không copy | `retainedSlice(...)` |
| Thư viện khác xử lý async và không hiểu `ByteBuf`/release | Copy sang DTO/`byte[]` |
| Cần sửa phản hồi nhưng không thay đổi input | `copy()` hoặc cấp buffer mới |
| Giữ vài byte từ một frame rất lớn trong nhiều phút | Copy đoạn nhỏ để tránh ghim allocation lớn |
| Nhiều consumer độc lập có vòng đời khác nhau | Một ownership rõ cho từng consumer, thường copy hoặc retain mỗi nhánh |
| Chuyển buffer ra ngoài tiến trình / lưu bền vững | Serialization/copy thích hợp, không giữ ByteBuf view lâu dài |

## 8. readRetainedSlice() và quyền sở hữu khi parser tiêu thụ dữ liệu

`readRetainedSlice(length)` vừa **tiến reader index** của nguồn, vừa trả một view **retained** có thể sống vượt parent. Nó phù hợp khi parser đã biết chính xác độ dài phần cần tách:

~~~java
static ByteBuf extractPayload(ByteBuf frame) {
    if (frame.readableBytes() < 2) {
        throw new IllegalArgumentException("Missing header");
    }

    int payloadLength = frame.readableBytes() - 2;
    frame.skipBytes(2); // Tiến reader index qua header.
    return frame.readRetainedSlice(payloadLength);
}
~~~

Hợp đồng quan trọng: **bên gọi sở hữu ByteBuf trả về**, phải chuyển ownership cho pipeline/Netty hoặc release nếu không chuyển tiếp. Parent frame vẫn có ownership riêng của nó và phải được release theo vòng đời inbound.

Đoạn sau là ví dụ tiêu thụ view tại chỗ, không giữ qua callback:

~~~java
ByteBuf frame = ...; // Code đang sở hữu frame hợp lệ.
ByteBuf borrowed = frame.readSlice(4); // Không retain.

// Xử lý borrowed đồng bộ khi frame vẫn còn sống.
// KHÔNG release borrowed riêng như một reference độc lập.
// Khi code sở hữu frame kết thúc, release frame đúng một lần.
~~~

Nếu thay bằng `readRetainedSlice(4)`, view được giữ thêm reference, nên bên nhận phải release view hoặc chuyển ownership đúng cách.

## 9. Ownership theo từng loại handler: vấn đề không chỉ ở tên API

Các handler Netty có hợp đồng quản lý reference khác nhau. Phải xác định **ai sở hữu message sau mỗi lời gọi**:

| Vị trí trong pipeline | Điều cần làm |
| --- | --- |
| `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release | Muốn giữ dữ liệu sau callback phải copy hoặc retained view |
| `ChannelInboundHandlerAdapter` nhận và **tiêu thụ** inbound ByteBuf | Tự release trong `finally`, kể cả khi parse lỗi |
| Adapter chỉ gọi `ctx.fireChannelRead(msg)` | Chuyển ownership sang handler sau, không đồng thời release msg |
| Decoder `ByteToMessageDecoder` quản lý cumulation | Tuân thủ contract decoder, không tự giải phóng bộ đệm nội bộ của Netty |
| `ctx.writeAndFlush(buf)` | Outbound nhận ownership theo hợp đồng; không release ngay sau khi gọi |
| Task nghiệp vụ giữ retained view | Task/coordinator phải release view khi hoàn thành hoặc bị hủy |
| `EmbeddedChannel.readOutbound()` | Test nhận quyền sở hữu message, phải release sau assert |

### Ví dụ tự release khi tiêu thụ inbound

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

final class InspectAndDiscardHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object message) {
        try {
            ByteBuf buf = (ByteBuf) message;
            if (buf.isReadable()) {
                int kind = buf.getUnsignedByte(buf.readerIndex());
                // Chỉ quan sát metadata; không giữ buffer.
                recordKind(kind); // Hàm ứng dụng, không blocking.
            }
        } finally {
            // Handler tự tiêu thụ message, không forward.
            ReferenceCountUtil.release(message);
        }
    }

    private static void recordKind(int kind) {
        // Minh họa: chỉ cập nhật counter hoặc metric nhẹ.
    }
}
~~~

Lỗi thường gặp là tạo `slice()` rồi gọi `release()` trên cả parent và slice như thể đó là **hai** buffer độc lập. Với derived view không retained, hai lần release có thể làm cạn quyền tham chiếu và khiến các nhánh khác dùng vào vùng nhớ đã được trả.

### Một ví dụ không cần retain

Nếu một `ChannelInboundHandlerAdapter` chỉ tạo view để đọc đồng bộ, sau đó chuyển nguyên message đến handler tiếp theo bằng `ctx.fireChannelRead(msg)`, code có thể dùng `slice()` tạm thời mà không retain: view chỉ được mượn **trong thời gian handler còn quyền sử dụng message**. Sau khi forward, không dùng lại borrowed view nếu không có quyền sở hữu rõ.

## 10. Chuyển retained view sang executor khác: lifetime và concurrency

Một `EventLoop` có thể phục vụ nhiều `Channel`; không được chặn EventLoop để làm JDBC, nén dữ liệu lớn hoặc xử lý CPU nặng. Nếu cần offload, việc giữ retained view là một lựa chọn nhưng đòi hỏi phối hợp lifecycle:

~~~text
Netty EventLoop
  │
  ├── inbound ByteBuf / frame
  │
  ├── retainedSlice(payload)
  │
  ├── submit tới bounded business executor
  │            │
  │            ├── đọc payload, parse lâu
  │            ├── trích xuất DTO/result
  │            └── release retained view trong finally
  │
  └── handler inbound kết thúc
        │
        └── auto-release parent frame
             (retained view vẫn giữ storage nếu được sở hữu đúng)
~~~

Mẫu minh họa, với executor có giới hạn do ứng dụng quản lý:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf frame) {

    int payloadStart = frame.readerIndex();
    int payloadLength = frame.readableBytes();
    ByteBuf held = frame.retainedSlice(payloadStart, payloadLength);

    try {
        businessExecutor.execute(() -> {
            try {
                // Không sửa buffer gốc từ thread khác;
                // biến dữ liệu thành DTO/value độc lập.
                byte[] bytes = new byte[held.readableBytes()];
                held.getBytes(held.readerIndex(), bytes);

                Result result = service.process(bytes);
                ctx.executor().execute(() -> {
                    if (ctx.channel().isActive()) {
                        ctx.writeAndFlush(encodeResult(result));
                    }
                });
            } finally {
                held.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        // Executor từ chối trước khi nhận task:
        // handler vẫn đang sở hữu held, phải trả reference.
        held.release();
        ctx.close();
    }
}
~~~

Ở đây `businessExecutor`, `Result`, `service` và `encodeResult` là thành phần ứng dụng giả định; đoạn code minh họa ownership, chưa phải class hoàn chỉnh. Code production cần bắt lỗi service, timeout, rejection của `ctx.executor().execute(...)` khi shutdown, giới hạn in-flight và dọn task bị hủy.

**Điểm tinh tế:** retained view giải quyết **lifetime**, không tự giải quyết **thread-safety**. Nếu EventLoop vẫn sửa storage trong khi worker đang đọc, dù refCnt hợp lệ bạn vẫn có nguy cơ data race hoặc đọc byte không nhất quán. Tốt nhất decode sang DTO/`byte[]` khi dữ liệu không lớn, hoặc quy định buffer là **read-only theo hợp đồng** trong thời gian chia sẻ.

Một **retained slice nhỏ** vẫn có thể giữ cả vùng storage của parent lớn. Nếu phải giữ trong queue dài, sao chép đúng phần cần thiết giúp giảm áp lực direct memory dù tốn chi phí copy một lần.

## 11. Derived buffer với heap/direct và pooling

Các thao tác `slice/duplicate/retained...` là cơ chế **view và reference counting**, không phụ thuộc riêng vào heap hay direct memory:

- Heap `ByteBuf` có thể cho truy cập `byte[]` qua `hasArray()`, nhưng view vẫn có `arrayOffset()` riêng và vẫn chịu lifetime.
- Direct `ByteBuf` không cung cấp mảng Java thông thường; có thể dùng `getBytes` hoặc `nioBuffer` mà không cần copy logic protocol.
- Pooled `ByteBuf` có thể tái sử dụng vùng nhớ sau khi reference được trả đủ; dùng view sau release đặc biệt nguy hiểm.
- `CompositeByteBuf` có thể gồm nhiều component; derived view không tự bảo đảm có một mảng nền duy nhất.
- `ByteBufAllocator` được dùng để tạo buffer; một buffer được tạo riêng cần được release, trừ khi đã chuyển ownership đi nơi khác.

~~~java
ByteBuf source = ctx.alloc().directBuffer(128);
try {
    source.writeBytes(new byte[] {1, 2, 3, 4});

    // Chỉ mượn để đọc ngay, không release riêng view.
    ByteBuf borrowed = source.slice(1, 2);
    int a = borrowed.readUnsignedByte();
    int b = borrowed.readUnsignedByte();
} finally {
    source.release();
}
~~~

Nếu thay `slice(1, 2)` bằng `retainedSlice(1, 2)`, bên giữ retained view **phải** có release tương ứng, ngay cả khi chỉ đọc trong cùng method; không tạo retained view khi không có nhu cầu kéo dài lifetime.

## 12. Minh họa Netty 4.x: strip header rồi echo không copy

Một TCP server nhận các frame với cấu trúc:

~~~text
4-byte length prefix (big-endian)
        |
        v
+------------+---------------+-------------------+
| length = 6 | 2-byte header | payload: "PING"   |
+------------+---------------+-------------------+

Inbound decoder bỏ phần length prefix.
Handler nhận [header][payload].
Handler dùng retainedSlice để gửi lại payload.
Outbound encoder bổ sung length prefix mới.
~~~

Server này chỉ dùng NIO transport trong ví dụ, nhưng xử lý `ByteBuf` không dựa vào mảng nền hay loại memory.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

public final class RetainedPayloadServer {
    private static final int HEADER_BYTES = 2;
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bosses = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            Channel server = new ServerBootstrap()
                    .group(bosses, workers)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            installPipeline(ch.pipeline());
                        }
                    })
                    .bind("127.0.0.1", 9000)
                    .sync() // Chỉ đợi trên main thread.
                    .channel();

            System.out.println("Listening on 127.0.0.1:9000");
            server.closeFuture().sync();
        } finally {
            bosses.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    static void installPipeline(ChannelPipeline p) {
        // Tối đa 2-byte app header + 64 KiB payload + 4-byte length.
        p.addLast("frameIn", new LengthFieldBasedFrameDecoder(
                MAX_PAYLOAD_BYTES + HEADER_BYTES + 4,
                0, 4, 0, 4));

        // Outbound đi ngược từ handler về head.
        p.addLast("lengthOut", new LengthFieldPrepender(4));
        p.addLast("echo", new StripHeaderEchoHandler());
    }

    static final class StripHeaderEchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf frame) {

            if (frame.readableBytes() < HEADER_BYTES) {
                ctx.close();
                return;
            }

            int start = frame.readerIndex() + HEADER_BYTES;
            int length = frame.readableBytes() - HEADER_BYTES;

            // Giao một retained view cho outbound.
            ctx.writeAndFlush(frame.retainedSlice(start, length))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            // frame gốc được auto-release sau callback.
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: log an toàn + cleanup theo chính sách.
            ctx.close();
        }
    }
}
~~~

**Phân tích ownership:**

1. `LengthFieldBasedFrameDecoder` quản lý byte TCP và phát một `ByteBuf` chứa frame logic. TCP có thể chia/gộp các lượt đọc; không dựa vào một lần `channelRead`.
2. `StripHeaderEchoHandler` tạo `retainedSlice` trên vùng payload sau hai byte header.
3. `SimpleChannelInboundHandler` auto-release frame khi callback kết thúc.
4. Outbound nhận retained view và chuyển qua `LengthFieldPrepender`; Netty sở hữu việc release khi thông điệp được xử lý hoặc thất bại theo contract.
5. Không release tay retained view sau `writeAndFlush`. Nếu copy thay cho view, mã hóa vẫn đúng nhưng phải trả chi phí sao chép.
6. `ChannelFutureListener.CLOSE_ON_FAILURE` xử lý lỗi ghi bất đồng bộ mà không chặn `EventLoop`.

Ví dụ chưa có TLS, auth hoặc heartbeat. Trong hệ thống thật, hãy đặt `SslHandler` trước framing nếu cần bảo mật và áp dụng giới hạn request, write buffer watermark và chính sách peer chậm. Cơ chế retained view chỉ tối ưu thao tác trên byte, **không tự cung cấp backpressure**.

## 13. Kiểm thử JUnit 5: view không copy và retained view sống qua release

Test dưới đây dùng `Unpooled` để tập trung vào contract view. Khi chạy Netty 4.x với implementation pooled, không nên assert chính xác các con số `refCnt()` của parent/derived view nếu không phải mục tiêu kiểm thử implementation đó.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class DerivedByteBufTest {

    @Test
    void sliceChiaSeByteNhungCoIndexRieng() {
        ByteBuf parent = Unpooled.copiedBuffer(
                "HDRPING", StandardCharsets.UTF_8);

        try {
            ByteBuf payload = parent.slice(3, 4);

            assertEquals("PING",
                    payload.toString(StandardCharsets.UTF_8));

            int originalIndex = parent.readerIndex();
            payload.readByte();

            assertEquals(originalIndex, parent.readerIndex());

            parent.setByte(3, 'K');
            assertEquals('K', payload.getUnsignedByte(0));

            // Không payload.release(): slice không retain.
        } finally {
            parent.release();
        }
    }

    @Test
    void retainedSliceConHopLeSauKhiReleaseParent() {
        ByteBuf parent = Unpooled.copiedBuffer(
                "HDRPING", StandardCharsets.UTF_8);
        ByteBuf payload = parent.retainedSlice(3, 4);

        try {
            parent.release(); // Trả ownership gốc.
            assertEquals("PING",
                    payload.toString(StandardCharsets.UTF_8));
        } finally {
            // Test sở hữu payload và trả quyền retained.
            payload.release();
        }
    }

    @Test
    void retainedDuplicateGiuNoiDungVaChiSoDocRieng() {
        ByteBuf parent = Unpooled.copiedBuffer(
                "PING", StandardCharsets.UTF_8);
        ByteBuf duplicate = parent.retainedDuplicate();

        try {
            parent.release();
            assertEquals("PING",
                    duplicate.toString(StandardCharsets.UTF_8));

            duplicate.readByte();
            assertEquals(3, duplicate.readableBytes());
        } finally {
            duplicate.release();
        }
    }
}
~~~

Điều quan trọng mà test xác minh là **vòng đời hợp lệ của retained view** và **chia sẻ storage**, không phải sự tồn tại của một bản copy. Nếu code chỉ test `slice()` rồi không release parent tới cuối test, bạn chưa kiểm tra ranh giới lỗi thường gặp: sử dụng view sau khi bên sở hữu nguồn đã kết thúc.

Trong code production cần xử lý exception giữa `retainedSlice` và bước giao ownership: nếu view đã được tạo nhưng một lỗi xuất hiện **trước khi bên nhận thực sự nhận**, caller hiện tại vẫn chịu trách nhiệm release view. Không để nhánh lỗi bỏ quên quyền retained.

## 14. Kiểm thử pipeline bằng EmbeddedChannel

`EmbeddedChannel` là cách kiểm tra một handler sử dụng `retainedSlice` không rò reference khi frame đến từng mảnh. Nó mô phỏng pipeline trong bộ nhớ, không cần mở TCP socket thật.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class RetainedPayloadServerTest {

    @Test
    void stripHeaderVaEchoPayloadKhiFrameBiPhanManh() {
        EmbeddedChannel ch = new EmbeddedChannel();
        RetainedPayloadServer.installPipeline(ch.pipeline());

        try {
            // 00 00 00 06 = 6 byte sau length header.
            // 01 02 = app header; 50 49 4E 47 = "PING".
            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {0, 0, 0}));
            assertNull(ch.readOutbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {6, 1, 2, 'P'}));
            assertNull(ch.readOutbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {'I', 'N', 'G'}));

            ByteBuf outbound = ch.readOutbound();
            assertNotNull(outbound);
            try {
                // Output chỉ còn 4-byte length + payload.
                assertEquals(4, outbound.readInt());
                assertEquals("PING",
                        outbound.toString(StandardCharsets.UTF_8));
            } finally {
                // readOutbound trao ownership buffer cho test.
                outbound.release();
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Test trên chứng minh rằng codec đọc đúng một frame phân mảnh, handler bỏ app header và retained payload vẫn có thể đi qua outbound sau auto-release của input. Nó không đo hiệu năng, không chứng minh “zero-copy toàn đường mạng”, và không kiểm tra TLS hoặc giới hạn bộ nhớ khi peer nhận chậm.

Bổ sung test cho frame quá lớn, payload rỗng, close giữa lúc write, timeout khi giữ retained view trong executor, cancellation của service và các trường hợp write failure. Kiểm soát leak bằng cơ chế `ResourceLeakDetector` và xác nhận mỗi quyền retain đều được trả khi test kết thúc.

## 15. Sai lầm thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `slice()` trong `SimpleChannelInboundHandler` rồi gửi outbound | Parent auto-release có thể làm view hết hiệu lực | `retainedSlice()` hoặc copy theo contract |
| Dùng `duplicate()` rồi giữ tới callback async | Không tự giữ lifetime | `retainedDuplicate()` hoặc copy |
| Release cả parent và view không retained như hai owner độc lập | Double-release, use-after-release | Chỉ release những quyền sở hữu thực sự có |
| Không release retained view khi task bị cancel/reject | Leak direct/heap memory | Có cleanup trong mọi nhánh, dùng `finally` |
| Gọi `retain()` nhiều lần “cho chắc” | Leak khi không release đủ | Mỗi retain phải có owner và release tương ứng |
| Coi `retainedDuplicate()` là deep copy | Data race, response bị sửa ngoài ý muốn | Copy nếu cần độc lập dữ liệu |
| Giữ slice rất nhỏ của parent cực lớn trong queue lâu | Ghim allocation lớn, tăng memory pressure | Copy đoạn nhỏ thành buffer độc lập |
| Dùng `refCnt()` để quyết định có được release không | Race và che lỗi hợp đồng ownership | Quản lý owner/transfer tường minh |
| Chuyển retained view sang nhiều consumer mà không phân ownership | Consumer release sai hoặc sử dụng sau release | Mỗi nhánh có retain/copy và người release riêng |
| Gửi `ByteBuf` rồi release tay ngay sau `writeAndFlush` | Double-release / outbound buffer hỏng | Chuyển ownership sang Netty và theo dõi future |
| Thay đổi source khi outbound dùng view chung | Dữ liệu gửi có thể đổi giữa chừng | Immutability policy hoặc copy |
| Retain buffer để chạy JDBC ngay trên EventLoop | Không giải quyết blocking, nhiều Channel khác bị chậm | Offload thực sự và giới hạn in-flight |

### Backpressure và retained memory

Ngay cả khi mọi `release()` đều đúng, hệ thống vẫn có thể thiếu bộ nhớ nếu tạo **quá nhiều retained views cùng lúc**. Ví dụ server gửi broadcast tới 10.000 client; mỗi client đọc chậm nên có một outbound write pending giữ reference tới cùng storage. Đúng reference counting nhưng vẫn ghim dữ liệu tới khi các write được xử lý hoặc thất bại.

Vì thế phải kết hợp:

- `Channel.isWritable()` và `WriteBufferWaterMark` để điều tiết producer.
- Hạn mức request in-flight, outbound queue và số lượng retained buffer đang tồn tại.
- Deadline và policy drop/retry/close cho peer nhận chậm.
- Giới hạn frame trong `LengthFieldBasedFrameDecoder` và các codec khác.
- Quan sát memory/GC, direct memory, pending bytes, EventLoop lag và leak detector.
- TLS/auth khi protocol yêu cầu; retainedSlice không có ý nghĩa bảo mật hoặc quản lý session.

Không coi `release()` là cơ chế tự động xóa byte nhạy cảm; pooled storage có thể được tái sử dụng. Với dữ liệu bí mật cần chính sách riêng về thời gian tồn tại, bảo vệ log và xử lý bộ nhớ.

## 16. Tình huống thực tế: gateway IoT chuyển tiếp payload

Một gateway Netty nhận frame nhị phân từ 20.000 thiết bị. Frame có 2 byte flags, 4 byte sequence number và payload lên đến 256 KiB. Gateway phải chuyển payload sang một dịch vụ khác, có lúc cần lưu header để phân tích sau.

Quy trình phù hợp:

1. **Framing:** decoder tách bản tin hoàn chỉnh và kiểm tra độ dài trước khi tạo derived view.
2. **Xử lý header:** nếu đọc đồng bộ ngay trong EventLoop, dùng `slice()` hoặc `getUnsignedByte/getInt` mà không retain; không để header view sống quá lifetime inbound.
3. **Chuyển payload:** nếu chuyển thẳng outbound, dùng `retainedSlice(payloadStart, payloadLength)` và giao quyền sở hữu cho Netty; không release lại.
4. **Lưu vài byte metadata lâu dài:** copy thành DTO/`byte[]` nhỏ thay vì retained slice của buffer payload 256 KiB, tránh ghim allocation lớn.
5. **Xử lý trong worker pool:** nếu cần offload, copy thành DTO hoặc giữ retained view có owner rõ ràng; release trong `finally` và xử lý cancellation/rejection.
6. **Phản hồi:** dùng `ChannelFuture` để quan sát write; write success khác với ACK nghiệp vụ của dịch vụ bên kia.
7. **Điều tiết:** khi Channel không writable, không tạo vô hạn retained views hoặc task. Giới hạn queue, frame, request và đóng peer vi phạm chính sách.
8. **Bảo mật:** cấu hình TLS và authorization thích hợp, tránh vô tình broadcast buffer chứa thông tin của tenant khác.

### Câu hỏi tự kiểm tra

1. **`slice()` có sao chép byte không?** Không, nó là view dùng chung storage.
2. **`duplicate()` có làm readerIndex của parent thay đổi khi đọc qua duplicate không?** Không, chỉ số view độc lập.
3. **`slice()` có tự giữ storage nếu parent release không?** Không. Muốn dùng sau cần retained view hoặc copy.
4. **`retainedSlice(index,length)` khác `slice(index,length)` quan trọng nhất ở đâu?** Nó giữ quyền tham chiếu để view sống quá lifetime của owner gốc.
5. **`retainedDuplicate()` có tạo một byte array độc lập không?** Không, vẫn chia sẻ storage.
6. **`readRetainedSlice()` khác `retainedSlice(index,length)`?** Nó lấy byte từ reader index hiện tại và tiến reader index của nguồn.
7. **Vì sao `SimpleChannelInboundHandler<ByteBuf>` cần retained view khi giao dữ liệu outbound?** Vì inbound buffer mặc định auto-release sau callback.
8. **Ai release view sau `ctx.writeAndFlush(view)`?** Netty/pipeline theo hợp đồng outbound; handler không tự release lại sau khi giao ownership thành công.
9. **Khi một executor từ chối task giữ retained view, phải làm gì?** Owner hiện tại phải release view rồi xử lý lỗi/reject theo chính sách.
10. **Reference counting chính xác có giải quyết backlog outbound vô hạn không?** Không; vẫn phải áp dụng backpressure và giới hạn tài nguyên.
11. **Có nên giữ một retainedSlice 20 byte của buffer 10 MiB nhiều phút?** Thường nên copy 20 byte thành dữ liệu riêng để tránh giữ allocation lớn.
12. **`refCnt()` có phải cơ chế phân quyền release giữa các handler không?** Không. Quyền sở hữu được xác định bằng contract, không bằng việc đoán từ ref count tại một thời điểm.

**Ghi nhớ:** `slice()` và `duplicate()` là **borrowed views** chia sẻ dữ liệu, không tự giữ lifetime. `retainedSlice()` và `retainedDuplicate()` là **retained views** phù hợp khi phải chuyển quyền sở hữu qua callback, outbound write hoặc task bất đồng bộ; chúng vẫn **không copy byte**. Chỉ `copy()` hoặc chuyển sang dữ liệu độc lập mới giải quyết aliasing. Trong Netty, an toàn bộ nhớ đòi hỏi **đúng ownership, đúng retain/release, không chặn EventLoop, kiểm thử lifecycle và giới hạn retained data bằng backpressure**.
