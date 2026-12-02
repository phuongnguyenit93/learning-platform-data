# Decoder chờ mãi do sai trường độ dài hoặc readerIndex

Khi một decoder của Netty không phát ra message dù dữ liệu đã đến, nguyên nhân thường nằm ở cách xác định ranh giới frame. Decoder có thể đang chờ thêm byte vì trường độ dài được đọc sai, hoặc vì `readerIndex` đã bị dịch chuyển trước khi frame hoàn chỉnh. Hai lỗi này tạo ra biểu hiện gần giống nhau: handler phía sau không nhận được message, trong khi dữ liệu vẫn tiếp tục đi vào kết nối.

Bài này tập trung vào decoder dựa trên `ByteToMessageDecoder`, đặc biệt là `LengthFieldBasedFrameDecoder`. Mục tiêu là tính đúng kích thước frame, giữ nguyên vị trí đọc khi dữ liệu chưa đủ, và kiểm chứng hành vi với dữ liệu bị chia thành nhiều lần đọc.

## Vì sao decoder có thể chờ mãi?

TCP cung cấp một luồng byte liên tục. Một lần đọc có thể chứa nửa header, một frame, nhiều frame nối tiếp hoặc phần cuối của frame trước cùng phần đầu frame sau. Netty không đảm bảo ranh giới lần đọc trùng với ranh giới message của ứng dụng.

`ByteToMessageDecoder` giữ lại dữ liệu chưa xử lý trong cumulation buffer và gọi `decode` khi có dữ liệu mới. Nếu decoder nhận ra frame chưa đủ, nó phải trả về để chờ lần đọc tiếp theo. Đây là hành vi bình thường. Sự cố xuất hiện khi phép tính kích thước khiến decoder tin rằng frame cần nhiều byte hơn thực tế, hoặc khi decoder làm mất vị trí bắt đầu của frame trong lúc kiểm tra dữ liệu chưa đủ.

Ví dụ, giao thức quy định header có 6 byte và payload có 20 byte. Nếu decoder đọc nhầm trường độ dài thành 2.000.000, nó sẽ tiếp tục chờ số byte đó. Nếu decoder đã dùng `readInt()` để lấy độ dài rồi trả về khi payload chưa đủ, lần gọi tiếp theo có thể bắt đầu đọc từ giữa header hoặc payload. Cả hai trường hợp đều làm quá trình phân khung mất đồng bộ.

Hãy phân biệt tình trạng này với EventLoop bị chặn. Khi decoder trả về vì frame chưa đủ, EventLoop vẫn có thể xử lý các sự kiện khác. Khi một handler chạy vòng lặp chờ byte, gọi I/O đồng bộ hoặc thực hiện công việc tốn thời gian trên EventLoop, thread mới thực sự bị chặn. Log tại đầu `decode` và số liệu `readableBytes` giúp phân biệt hai tình huống.

## Xác định chính xác ý nghĩa trường độ dài

Trước khi cấu hình decoder, cần viết rõ định dạng frame từ tài liệu giao thức. Xét frame mẫu sau:

```text
+----------------+----------------------+------------------+
| magic: 2 bytes | payloadLength: 4 bytes | payload: N bytes |
+----------------+----------------------+------------------+
```

Trong ví dụ này, `payloadLength` chỉ đếm số byte của payload, trường độ dài dùng thứ tự byte big-endian và header dài 6 byte. Một frame có payload dài 5 byte sẽ có tổng kích thước 11 byte.

Có thể dùng `LengthFieldBasedFrameDecoder` như sau:

```java
int maxFrameLength = 1024 * 1024;

LengthFieldBasedFrameDecoder frameDecoder =
    new LengthFieldBasedFrameDecoder(
        ByteOrder.BIG_ENDIAN,
        maxFrameLength,
        2,      // lengthFieldOffset: magic chiếm 2 byte
        4,      // lengthFieldLength: trường độ dài chiếm 4 byte
        0,      // lengthAdjustment: trường chỉ đếm payload
        6,      // initialBytesToStrip: bỏ toàn bộ header khỏi output
        true    // failFast: báo frame vượt giới hạn ngay khi phát hiện
    );
```

Netty tính kích thước frame theo công thức:

```text
lengthFieldEndOffset = lengthFieldOffset + lengthFieldLength
frameLength = unadjustedLength + lengthAdjustment + lengthFieldEndOffset
```

Với cấu hình trên, `lengthFieldEndOffset` bằng `2 + 4 = 6`. Nếu trường độ dài mang giá trị 5, `frameLength` bằng `5 + 0 + 6 = 11` byte. Decoder chỉ phát frame khi có đủ 11 byte. `initialBytesToStrip` điều khiển số byte bỏ khỏi message đầu ra; nó không tham gia phép tính tổng kích thước frame.

`lengthAdjustment` phải phản ánh đúng định nghĩa của trường độ dài trong giao thức:

| Ý nghĩa giá trị trong trường độ dài | Cấu hình điều chỉnh với header kết thúc tại byte 6 |
| --- | ---: |
| Chỉ đếm payload; không có phần phụ phía sau | `0` |
| Đếm toàn bộ frame, bao gồm cả 6 byte header | `-6` |
| Đếm payload và còn có checksum 4 byte nằm sau payload | `4` |

Ví dụ, nếu trường độ dài chứa tổng kích thước frame là 11, công thức cần cho ra 11: `11 + (-6) + 6 = 11`. Nếu đặt `lengthAdjustment` bằng 0 trong trường hợp này, decoder sẽ đợi 17 byte. Đây là một nguyên nhân điển hình khiến decoder có vẻ như không bao giờ hoàn tất frame.

Các tham số thường bị nhầm lẫn:

- `lengthFieldOffset` là số byte từ đầu frame đến vị trí bắt đầu trường độ dài. Nó không phải vị trí tuyệt đối trong `ByteBuf`.
- `lengthFieldLength` là số byte dùng để mã hóa độ dài. Giá trị này phải khớp giao thức, chẳng hạn 2 hoặc 4 byte.
- `lengthAdjustment` bù phần byte mà giá trị độ dài chưa tính hoặc đã tính dư so với công thức của Netty.
- `initialBytesToStrip` chỉ bỏ byte ở đầu frame đầu ra. Đặt sai tham số này có thể làm handler nhận thiếu header hoặc mất dữ liệu, dù decoder vẫn tìm được ranh giới frame.
- `maxFrameLength` giới hạn tổng kích thước frame theo byte, bao gồm các byte header được tính trong `frameLength`. Hãy chọn giới hạn phù hợp với kích thước tối đa của toàn frame.

Ngoài ra, phải kiểm tra byte order và kiểu số. Nếu giao thức gửi big-endian nhưng decoder đọc little-endian, giá trị độ dài có thể tăng lên rất lớn. Với decoder tự viết, `readInt()` trả về `int` có dấu; nếu trường 4 byte được định nghĩa là số nguyên không dấu, hãy dùng `getUnsignedInt()` và giữ kết quả ở kiểu `long` cho đến khi đã kiểm tra giới hạn.

## Giữ readerIndex ổn định khi frame chưa đầy đủ

`readerIndex` là vị trí đọc hiện tại trong `ByteBuf`, còn `writerIndex` là vị trí kết thúc dữ liệu đã ghi. Số byte có thể đọc được là:

```text
readableBytes = writerIndex - readerIndex
```

Các phương thức `read*()` tiêu thụ dữ liệu và tăng `readerIndex`. Các phương thức `get*()` đọc tại một chỉ số tuyệt đối mà không thay đổi `readerIndex`. Khi cần xem header để quyết định frame đã đầy đủ hay chưa, nên dùng `get*()`; chỉ dịch chuyển chỉ số đọc sau khi đã xác nhận toàn bộ frame hiện có.

Một lỗi phổ biến là đọc trường độ dài bằng `readInt()`, sau đó phát hiện payload chưa đủ và trả về. Decoder đã tiêu thụ 4 byte của header. Khi dữ liệu mới đến, `readerIndex` không còn trỏ vào đầu frame, nên lần phân tích tiếp theo đọc nhầm byte. Cách sửa là đọc thăm dò bằng `getUnsignedInt()` tại vị trí tương đối với `readerIndex()` hiện tại.

Ví dụ decoder tự viết cho định dạng frame ở trên:

```java
public final class PayloadDecoder extends ByteToMessageDecoder {
    private static final int HEADER_LENGTH = 6;
    private static final long MAX_PAYLOAD_LENGTH = 1024 * 1024;
    private static final int MAGIC = 0xCAFE;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        // Chưa đủ header thì chưa đọc hoặc tiêu thụ byte nào.
        if (in.readableBytes() < HEADER_LENGTH) {
            return;
        }

        int frameStart = in.readerIndex();
        int magic = in.getUnsignedShort(frameStart);
        if (magic != MAGIC) {
            throw new CorruptedFrameException("Invalid frame magic");
        }

        // Trường độ dài bắt đầu sau magic; getUnsignedInt không đổi readerIndex.
        long payloadLength = in.getUnsignedInt(frameStart + 2);
        if (payloadLength > MAX_PAYLOAD_LENGTH) {
            throw new TooLongFrameException(
                "Payload length exceeds limit: " + payloadLength);
        }

        long frameLength = HEADER_LENGTH + payloadLength;
        if (in.readableBytes() < frameLength) {
            return;
        }

        // Chỉ tiêu thụ header và payload sau khi đã có đủ toàn bộ frame.
        in.skipBytes(HEADER_LENGTH);
        out.add(in.readRetainedSlice((int) payloadLength));
    }
}
```

Điểm quan trọng là mọi phép đọc header đều dùng chỉ số bắt đầu từ `in.readerIndex()`, không giả định frame luôn nằm ở vị trí 0 của buffer. Sau khi một frame được xử lý, `ByteToMessageDecoder` có thể tiếp tục gọi `decode` với frame kế tiếp đang nằm trong cùng buffer. Dùng chỉ số tuyệt đối cố định như `getUnsignedInt(2)` sẽ hoạt động ở lần đầu nhưng có thể sai sau khi frame trước đã bị tiêu thụ.

Decoder chỉ tăng `readerIndex` sau khi đã kiểm tra đủ header, giá trị độ dài hợp lệ và toàn bộ frame đã có mặt. Khi frame chưa đầy đủ, lệnh `return` giữ nguyên vị trí đọc để lần gọi tiếp theo phân tích lại đúng cùng header. Nếu header sai magic hoặc độ dài vượt giới hạn, decoder cần áp dụng chính sách lỗi rõ ràng, chẳng hạn ném `CorruptedFrameException` hoặc `TooLongFrameException`; trả về vô thời hạn với dữ liệu không hợp lệ sẽ khiến lỗi khó phát hiện.

`readRetainedSlice()` tạo một view có giữ tham chiếu đến vùng nhớ của buffer. Handler nhận message phải giải phóng `ByteBuf` sau khi dùng, thường bằng `ReferenceCountUtil.release(msg)` hoặc theo quy tắc ownership của pipeline. Nếu muốn output là bản sao độc lập, có thể cân nhắc `readBytes()` với chi phí cấp phát và sao chép tương ứng.

## Các lỗi cấu hình và dấu hiệu nhận biết

| Lỗi | Biểu hiện thường thấy | Cách kiểm tra và sửa |
| --- | --- | --- |
| Sai byte order | Độ dài giải mã lớn bất thường hoặc thay đổi mạnh khi nhìn cùng một gói tin | Đối chiếu byte trên wire với `ByteOrder` trong giao thức; thử tính giá trị thủ công từ hex dump |
| Sai offset hoặc số byte của trường độ dài | Decoder đọc nhầm magic, cờ hoặc một phần payload thành độ dài | Đếm byte từ đầu frame; xác nhận `lengthFieldOffset` và `lengthFieldLength` |
| Sai `lengthAdjustment` | Decoder luôn đợi thừa một đoạn cố định, thường bằng kích thước header hoặc checksum | Tính `frameLength` theo công thức của Netty với một frame mẫu đã biết |
| Nhầm `initialBytesToStrip` | Handler phía sau thiếu magic/header hoặc thiếu cả phần payload đầu | Xác định header nào cần giữ ở output; nhớ rằng tham số này không sửa tổng chiều dài frame |
| Dùng số có dấu cho trường không dấu | Giá trị độ dài âm hoặc sai khi bit cao nhất được bật | Dùng `getUnsignedShort()` hoặc `getUnsignedInt()` và kiểm tra giới hạn trước khi ép kiểu |
| Gọi `read*()` trước khi xác nhận đủ frame | `readerIndex` thay đổi sau lần decode trả về; lần sau phân tích từ byte sai | Dùng `get*()` để đọc thăm dò; chỉ tiêu thụ buffer sau khi frame hoàn chỉnh |
| Dùng chỉ số tuyệt đối cố định | Frame đầu đúng, các frame tiếp theo bị lỗi hoặc chờ sai kích thước | Tính vị trí từ `in.readerIndex() + lengthFieldOffset` |
| Không giới hạn độ dài | Một giá trị lỗi khiến decoder giữ buffer và chờ lượng dữ liệu rất lớn | Đặt `maxFrameLength` hoặc giới hạn payload riêng trước khi cấp phát/ép kiểu |

Nếu độ dài được giải mã nhỏ hơn thực tế, decoder có thể phát một frame bị cắt và để phần còn lại bị hiểu nhầm là frame mới. Nếu độ dài lớn hơn thực tế, decoder sẽ tiếp tục đợi. Vì vậy, chỉ quan sát việc decoder chưa phát message chưa đủ để kết luận cần tăng timeout; trước tiên hãy xác minh byte đầu vào và phép tính frame length.

## Quy trình chẩn đoán tại pipeline

1. **Ghi lại định dạng wire.** Ghi thứ tự từng trường, số byte, byte order và ý nghĩa chính xác của trường độ dài. Xác định trường đó đếm payload, phần còn lại sau trường độ dài hay toàn bộ frame.
2. **Lấy một mẫu hex có ranh giới rõ ràng.** Đánh dấu đầu frame, vị trí trường độ dài và cuối payload. Không dùng ranh giới của một lần `channelRead` làm ranh giới frame TCP.
3. **Ghi trạng thái buffer ở đầu `decode`.** Log `readerIndex()`, `writerIndex()` và `readableBytes()`. Có thể dùng `get*()` để log giá trị trường độ dài mà không làm thay đổi buffer.
4. **Tính frame length độc lập.** Với `LengthFieldBasedFrameDecoder`, tính `unadjustedLength + lengthAdjustment + lengthFieldEndOffset`. Với decoder tự viết, cộng đúng header, payload và phần phụ theo đặc tả.
5. **Theo dõi readerIndex qua lần decode.** Nếu dữ liệu chưa đủ mà `readerIndex` vẫn tăng, tìm các lệnh `read*()` đã chạy trước nhánh `return`.
6. **Kiểm tra giới hạn và dữ liệu lỗi.** Đảm bảo độ dài không vượt `maxFrameLength` hoặc giới hạn payload. Xác định cách xử lý magic sai, độ dài âm/không hợp lệ và kết nối đóng giữa frame.
7. **Kiểm thử phân mảnh và gộp frame.** Gửi header thành nhiều phần, payload thành nhiều phần, rồi gửi hai frame liên tiếp trong một lần ghi. Decoder phải xử lý đúng cả ba trường hợp.

Log hữu ích nên cho thấy một chuỗi như sau: lần đầu có 4 byte, header cần 6 byte nên decoder trả về với `readerIndex` không đổi; lần sau tổng cộng có 11 byte, độ dài payload là 5 và frame hoàn tất. Nếu log hiển thị độ dài hàng trăm triệu byte trong khi gói tin chỉ dài vài chục byte, hãy kiểm tra offset, byte order và cách diễn giải trường độ dài trước tiên.

Không thêm vòng lặp chờ dữ liệu trong `decode`, không gọi `Thread.sleep()` và không chặn EventLoop để chờ payload. Khi chưa đủ byte, trả về ngay; Netty sẽ gọi decoder lại khi cumulation nhận thêm dữ liệu.

## Kiểm thử với EmbeddedChannel

`EmbeddedChannel` giúp kiểm thử decoder mà không cần mở socket. Bài kiểm thử dưới đây mô phỏng header đến trước, payload đến sau. Với cấu hình này, trường độ dài chỉ đếm payload và decoder bỏ 6 byte header khỏi message đầu ra.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.util.CharsetUtil;
import java.nio.ByteOrder;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class FrameDecoderTest {
    @Test
    void waitsForTheRestOfTheFrameWithoutLosingTheHeader() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                ByteOrder.BIG_ENDIAN,
                1024,
                2,
                4,
                0,
                6,
                true));

        try {
            // Mới có magic và một phần trường độ dài: chưa đủ header 6 byte.
            assertFalse(channel.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {(byte) 0xCA, (byte) 0xFE, 0, 0})));
            assertNull(channel.readInbound());

            // Bổ sung phần còn lại của trường độ dài và payload "hello".
            assertTrue(channel.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {0, 5, 'h', 'e', 'l', 'l', 'o'})));

            ByteBuf payload = channel.readInbound();
            assertNotNull(payload);
            try {
                assertEquals("hello", payload.toString(CharsetUtil.US_ASCII));
            } finally {
                payload.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Kiểm thử này xác nhận decoder không phát message khi mới nhận một phần header và phát đúng payload sau khi phần còn lại đến. Nên bổ sung các trường hợp tương ứng với giao thức thực tế: nhiều frame trong cùng một lần ghi, một frame chia thành nhiều đoạn, độ dài bằng 0 nếu được phép, độ dài ở sát giới hạn, độ dài vượt giới hạn, byte order sai và header không hợp lệ. Với decoder tự viết, có thể kiểm tra thêm rằng `readerIndex` không đổi sau lần gọi trả về vì frame chưa đầy đủ.

Khi kiểm thử nhiều frame nối tiếp, hãy xác nhận mỗi message được phát đúng một lần và thứ tự được giữ nguyên. Điều này phát hiện các lỗi chỉ số cố định và lỗi tiêu thụ thừa byte mà bài kiểm thử một frame đơn lẻ thường bỏ sót.

## Khi kết nối đóng trước khi frame hoàn tất

Nếu peer đóng kết nối khi cumulation vẫn chứa một phần header hoặc payload, frame sẽ không bao giờ hoàn chỉnh. Đây là trường hợp khác với decoder chờ dữ liệu trên một kết nối còn mở. Hãy kiểm tra log `channelInactive`, kích thước byte còn lại và đặc tả giao thức. Nếu ứng dụng cần báo lỗi rõ ràng khi kết thúc luồng với frame dở dang, có thể triển khai xử lý phù hợp trong `decodeLast`; không được tự coi phần dữ liệu còn lại là một frame hợp lệ.

Khi xử lý xong, hãy xác nhận ba điều: phép tính frame length khớp với đặc tả và mẫu byte thực tế; decoder giữ nguyên `readerIndex` trong mọi nhánh chờ thêm dữ liệu; và kiểm thử vẫn thành công khi dữ liệu bị phân mảnh hoặc nhiều frame được gộp trong cùng một lần ghi. Đây là cơ sở để handler phía sau nhận được message đầy đủ và đúng thứ tự.
