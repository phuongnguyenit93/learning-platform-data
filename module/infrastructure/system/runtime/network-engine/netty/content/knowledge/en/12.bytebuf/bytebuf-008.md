# Byte order, số nguyên độ dài thay đổi và mã hóa ký tự

Trong một giao thức mạng, mỗi byte chỉ có ý nghĩa khi **hai đầu thống nhất cách giải mã**. Ví dụ, `01 00 00 00` là số 16.777.216 khi đọc theo big-endian nhưng là số 1 khi đọc little-endian. Số 300 được biểu diễn bằng bốn byte trong định dạng fixed32, nhưng chỉ cần hai byte với unsigned VarInt. Chuỗi `"đ"` có một ký tự Java nhưng dài hai byte trong UTF-8. Chỉ một sai khác nhỏ về **byte order**, **VarInt** hoặc **charset** cũng đủ làm parser của client và server mất đồng bộ.

Bài thuộc chương **ByteBuf** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Kiến thức này hỗ trợ mục tiêu xây dựng client/server bất đồng bộ với Netty, đọc đúng các trường trong `ByteBuf`, tổ chức `ChannelPipeline` và codec cho TCP/UDP, quản lý reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và không chặn `EventLoop`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **big-endian** và **little-endian** khi đọc/ghi các trường số có kích thước cố định bằng `ByteBuf`.
2. Hiểu và tự mã hóa, giải mã **unsigned base-128 VarInt32**, kể cả trường hợp prefix bị chia qua nhiều lần đọc TCP.
3. Giải thích **ZigZag** dành cho số có dấu và phân biệt nó với unsigned VarInt hay two's complement.
4. Phân biệt số **byte UTF-8**, số UTF-16 code units (`String.length()`) và số Unicode code points.
5. Định nghĩa giao thức `[VarInt payloadLength][UTF-8 payload]` với giới hạn rõ ràng, tránh overflow, overlong continuation và lỗi charset.
6. Viết một `ByteToMessageDecoder` và `MessageToByteEncoder` phù hợp với giao thức; lắp vào TCP `ChannelPipeline`.
7. Viết test `EmbeddedChannel` để kiểm tra hex, byte order, VarInt, Unicode, frame bị chia và nhiều frame được gộp.
8. Kiểm soát vòng đời `ByteBuf`, các giới hạn tài nguyên, timeout và backpressure.

**Tiền đề:** Java căn bản, toán tử bit (`&`, `|`, `<<`, `>>>`), Java NIO, `readerIndex`/`writerIndex` của `ByteBuf`, TCP là dòng byte và `ChannelPipeline`. Các ví dụ dùng Netty 4.x và JUnit 5.

## 2. Quy định wire format trước khi lập trình

Một parser đúng chỉ có thể được viết sau khi định dạng trên wire được đặc tả chính xác:

| Quyết định | Lựa chọn minh họa trong bài |
| --- | --- |
| Trường số cố định | Big-endian theo network byte order |
| Số có độ dài biến đổi | Unsigned base-128 VarInt, little-endian theo nhóm 7-bit |
| Miền giá trị VarInt32 | 0 đến `2^32 - 1`, tối đa 5 byte |
| Giá trị âm | ZigZag + VarInt nếu *giao thức* chỉ định |
| Text encoding | UTF-8 |
| Độ dài text | Số **byte UTF-8**, không phải số ký tự |
| Framing ứng dụng | `[VarInt length][N byte UTF-8 payload]` |
| Kích thước payload tối đa | 65.536 byte |
| Charset lỗi | Báo lỗi, không tự động thay byte hỏng |
| Dữ liệu chưa đủ | Giữ nguyên trạng thái đọc, chờ lượt I/O tiếp theo |
| Dữ liệu sai định dạng | Từ chối frame và xử lý Channel theo chính sách |

Không có quan hệ một-một giữa số lần gọi `write()` của client, số lần `channelRead()` ở server và số frame đã đủ. TCP có thể **chia một frame thành nhiều lần đọc** hoặc **gộp nhiều frame trong một lần đọc**.

~~~mermaid
flowchart LR
    Text["String ứng dụng"] --> UTF8["Encode UTF-8"]
    UTF8 --> Size["Đếm byte UTF-8"]
    Size --> Varint["Encode length thành VarInt"]
    Varint --> Frame["VarInt prefix + payload"]
    Numeric["Trường số fixed-width"] --> Order["Áp byte order"]
    Order --> Frame
    Frame --> TCP["ByteBuf → TCP socket"]
~~~

## 3. Byte order: big-endian và little-endian

Một giá trị số nhiều byte phải có thứ tự truyền bytes. Ví dụ `0x01020304`:

~~~text
Giá trị 32 bit: 0x01020304

Big-endian:    01 02 03 04
               ^        ^
             byte cao  byte thấp

Little-endian: 04 03 02 01
               ^        ^
             byte thấp byte cao
~~~

Big-endian đặt byte có trọng số lớn ở phía trước; little-endian đặt byte có trọng số nhỏ phía trước. Đối với các giao thức IP truyền thống, **network byte order** là big-endian; nhưng một giao thức ứng dụng tự định nghĩa vẫn có thể chọn little-endian, miễn hai đầu đồng ý.

| Bytes | Big-endian UInt32 | Little-endian UInt32 |
| --- | ---: | ---: |
| `00 00 00 01` | 1 | 16.777.216 |
| `01 00 00 00` | 16.777.216 | 1 |
| `01 02 03 04` | 16.909.060 | 67.305.985 |

**Signedness khác byte order.** Với cùng bốn byte `FF FF FF FF`, `readInt()` trả số `-1` dưới dạng Java signed int, nhưng `readUnsignedInt()` trả `4.294.967.295L`. Thứ tự byte không tự quyết định một số được hiểu là âm hay dương.

### 3.1. ByteBuf hỗ trợ cả hai thứ tự

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

public final class EndianExample {
    public static void main(String[] args) {
        ByteBuf buf = Unpooled.buffer(8);
        try {
            buf.writeInt(0x01020304);      // BE: 01 02 03 04
            buf.writeIntLE(0x01020304);    // LE: 04 03 02 01

            for (int i = 0; i < buf.writerIndex(); i++) {
                System.out.printf("%02X ", buf.getUnsignedByte(i));
            }
            // 01 02 03 04 04 03 02 01
            System.out.println();

            int a = buf.readInt();
            int b = buf.readIntLE();
            System.out.println(a == b); // true
        } finally {
            buf.release();
        }
    }
}
~~~

`getUnsignedByte(index)` không làm thay đổi `readerIndex`. Ngược lại, `readInt()` và `readIntLE()` tiêu thụ bốn byte theo thứ tự tương ứng. Các phương thức `writeInt()` và `writeIntLE()` tăng `writerIndex` thêm bốn.

| Kiểu dữ liệu | Big-endian | Little-endian |
| --- | --- | --- |
| 16-bit signed | `writeShort`, `readShort` | `writeShortLE`, `readShortLE` |
| 16-bit unsigned | `writeShort`, `readUnsignedShort` | `writeShortLE`, `readUnsignedShortLE` |
| 32-bit | `writeInt`, `readInt` | `writeIntLE`, `readIntLE` |
| 64-bit | `writeLong`, `readLong` | `writeLongLE`, `readLongLE` |

Khi giao thức có các field numeric khác nhau, mỗi field phải có hợp đồng riêng. Đừng mặc định CPU little-endian nghĩa là một TCP protocol nên gửi little-endian.

### 3.2. Lỗi rất dễ gặp với length prefix

~~~text
Client muốn gửi length = 1.
Client writeIntLE(1): 01 00 00 00.

Server readInt():     0x01000000 = 16.777.216
~~~

Một server có thể hiểu nhầm độ dài cực lớn, giữ dữ liệu trong bộ đệm hoặc từ chối frame. Để khắc phục, **so sánh raw hex của header**, xác định rõ endian của định dạng và kiểm tra độ dài trước khi cấp phát memory.

## 4. Unsigned VarInt: số nguyên có độ dài thay đổi

Một **unsigned VarInt** dạng base-128 (LEB128-style) chia giá trị thành các nhóm **7 bit**:

- Bảy bit thấp (`0x7F`) của mỗi byte chứa một phần giá trị.
- Bit cao (`0x80`) là **continuation bit**: 1 nghĩa là còn byte kế tiếp, 0 nghĩa là đây là byte cuối.
- Nhóm 7 bit trọng số thấp được gửi trước.

~~~text
Một byte VarInt:

   bit: 7 6 5 4 3 2 1 0
        C d d d d d d d

   C = 1: còn byte tiếp theo
   C = 0: kết thúc VarInt
   d = 7 bit dữ liệu
~~~

**VarInt không đơn giản là `readIntLE` với số byte ít hơn.** Nó có bit continuation và kích thước thay đổi. Một tên chung “VarInt” cũng chưa đủ: protobuf unsigned VarInt, signed LEB128, ZigZag+VarInt và một số biến thể khác không có hợp đồng giống hệt nhau.

### 4.1. Ví dụ 300 thành `AC 02`

Số 300 = `44 + 2 × 128`.

~~~text
Nhóm thấp:  44 = 0x2C  → còn byte → 0xAC
Nhóm cao:    2 = 0x02  → kết thúc  → 0x02

Wire: AC 02

Decode:
  (AC & 7F) + ((02 & 7F) << 7)
  = 44 + 256
  = 300
~~~

| Giá trị unsigned | Hex VarInt | Số byte |
| --- | --- | ---: |
| 0 | `00` | 1 |
| 1 | `01` | 1 |
| 127 | `7F` | 1 |
| 128 | `80 01` | 2 |
| 300 | `AC 02` | 2 |
| 16.383 | `FF 7F` | 2 |
| 16.384 | `80 80 01` | 3 |
| 65.536 | `80 80 04` | 3 |
| `2^32 − 1` | `FF FF FF FF 0F` | 5 |

UInt32 VarInt cần **tối đa năm byte**. Ở byte thứ năm, chỉ bốn bit thấp có thể chứa giá trị; continuation bit hoặc các bit cao khác phải bị từ chối. VarInt dành cho UInt64 có thể cần tối đa mười byte; không dùng decoder UInt32 cho UInt64.

### 4.2. Mã hóa UInt32 vào ByteBuf

Java không có primitive unsigned int độc lập, nên dùng `long` để biểu diễn đầy đủ miền UInt32.

~~~java
import io.netty.buffer.ByteBuf;

public final class VarintWire {
    public static final int MAX_UTF8_BYTES = 64 * 1024;

    private VarintWire() {}

    public static void writeUnsigned32(ByteBuf out, long value) {
        if (value < 0L || value > 0xFFFF_FFFFL) {
            throw new IllegalArgumentException(
                "Outside UInt32: " + value);
        }

        while ((value & ~0x7FL) != 0) {
            out.writeByte(((int) value & 0x7F) | 0x80);
            value >>>= 7;
        }
        out.writeByte((int) value);
    }
}
~~~

Mỗi `writeByte` tăng `writerIndex` một byte. Nếu client gửi VarInt cho **length**, phải kiểm tra length tối đa trước khi gửi; nếu server đọc VarInt, phải xác thực length tối đa trước khi nhận nội dung.

### 4.3. Những input VarInt cần chặn

| Bytes | Ý nghĩa | Chính sách |
| --- | --- | --- |
| `80` | Có continuation, chưa có byte kế | Giữ nguyên input, chờ thêm |
| `AC` | Một phần của số 300 | Chờ byte `02` |
| `80 80 80 80 80` | Byte thứ năm vẫn có continuation | Lỗi VarInt32 |
| `FF FF FF FF 1F` | Giá trị lớn hơn UInt32 | Lỗi overflow |
| `FF FF FF FF 0F` | UInt32 hợp lệ nhưng rất lớn | Không cho dùng làm payload length nếu vượt hạn mức |
| `80 00` | Biểu diễn không tối thiểu của số 0 | Quy định **canonical encoding policy** |

**VarInt non-canonical:** Các byte `80 00` cho ra số 0 trong bộ giải mã chấp nhận biểu diễn dư thừa, nhưng một wire protocol yêu cầu canonical form có thể phải từ chối. Việc này quan trọng khi bytes được ký, băm, so sánh hoặc dùng trong xác thực; decoder dưới đây minh họa chính sách **chấp nhận biểu diễn dư nhưng vẫn chặn overflow**. Có thể bổ sung kiểm tra tính tối thiểu nếu protocol yêu cầu.

## 5. Số âm, two's complement và ZigZag

Nếu lấy một số âm 32-bit ở dạng two's complement rồi mã hóa như unsigned VarInt, giá trị bit pattern thường rất lớn. Một số giao thức (như protobuf trường `int32`) còn sử dụng quy tắc sign-extension khiến số âm tiêu tốn **10 byte**.

**ZigZag** là một phép ánh xạ số có dấu sang số không dấu nhằm đưa các số âm nhỏ về sát 0:

| Signed int | ZigZag unsigned | Hex VarInt |
| --- | ---: | --- |
| 0 | 0 | `00` |
| −1 | 1 | `01` |
| 1 | 2 | `02` |
| −2 | 3 | `03` |
| 2 | 4 | `04` |
| −3 | 5 | `05` |
| 3 | 6 | `06` |

~~~java
static long zigZagEncode32(int value) {
    int bits = (value << 1) ^ (value >> 31);
    return Integer.toUnsignedLong(bits);
}

static int zigZagDecode32(int encodedBits) {
    return (encodedBits >>> 1) ^ -(encodedBits & 1);
}
~~~

**Giới hạn quan trọng:** Không tự động ZigZag mọi VarInt có dấu. Trong protobuf, `sint32` dùng ZigZag trong khi `uint32` không dùng; `int32` có quy tắc mã hóa khác cho số âm. Trường length luôn không âm trong giao thức đang thiết kế, vì vậy nó được biểu diễn bằng **unsigned VarInt32**, không phải ZigZag.

## 6. String.length() không phải số byte UTF-8

Java `String` dùng các **UTF-16 code units** để biểu diễn nội dung Unicode. `String.length()` đếm code units, không đếm số code points và không đo số byte khi encode sang UTF-8.

| Chuỗi | `String.length()` | Unicode code points | Byte UTF-8 |
| --- | ---: | ---: | ---: |
| `"A"` | 1 | 1 | 1 |
| `"đ"` | 1 | 1 | 2 |
| `"ế"` | 1 | 1 | 3 |
| `"🚀"` | 2 | 1 | 4 |
| `"Ađ🚀"` | 4 | 3 | 7 |

Ví dụ `🚀` là một code point nhưng cần hai UTF-16 code units (một surrogate pair) và bốn byte UTF-8. Nếu client dùng `String.length()==4` làm length prefix cho `"Ađ🚀"`, server sẽ nhận nhầm số byte payload (đúng ra phải là 7), khiến stream bị lệch.

~~~java
import java.nio.charset.StandardCharsets;

String text = "Ađ🚀";
int javaLength = text.length(); // 4 UTF-16 code units
int codePoints = text.codePointCount(0, text.length()); // 3
byte[] encoded = text.getBytes(StandardCharsets.UTF_8);
int wireLength = encoded.length; // 7 byte UTF-8
~~~

**Chỉ dùng `wireLength` cho frame có byteLength prefix.** Không sử dụng số code points hoặc số UTF-16 code units thay thế cho độ dài payload.

### 6.1. Charset phải được chỉ định rõ ràng

~~~java
// Không nên thiết kế wire format dựa vào charset mặc định:
byte[] platformDependent = text.getBytes();

// Quy định cụ thể trong protocol:
byte[] utf8Bytes = text.getBytes(StandardCharsets.UTF_8);
~~~

UTF-8 có số byte biến đổi theo code point. US-ASCII chỉ biểu diễn được ASCII 7-bit, còn UTF-16LE và UTF-16BE có byte order riêng cho từng code unit. **Byte order của một numeric header không quyết định charset của payload**: một frame có thể dùng header big-endian và payload UTF-8.

### 6.2. Normalization và hai chuỗi nhìn giống nhau

`"é"` có thể được biểu diễn bằng U+00E9 (UTF-8: `C3 A9`), hoặc chữ `e` (U+0065) cộng dấu sắc kết hợp (U+0301), có bytes UTF-8 `65 CC 81`. Hai biểu diễn có thể hiển thị gần giống nhau nhưng khác bytes và có thể khác theo `String.equals`.

Nếu protocol dùng text làm khóa định danh, tên người dùng, dữ liệu được ký số hoặc giá trị xác thực, phải quy định Unicode normalization (NFC/NFKC...) ở **tầng ứng dụng/giao thức phù hợp**. Không tự sửa text trong decoder mà không có đặc tả; normalization có thể thay đổi byteLength và giá trị chữ ký.

## 7. UTF-8 hỏng: báo lỗi hay thay ký tự?

Không phải chuỗi byte nào cũng là UTF-8 hợp lệ. Ví dụ `C3 28` không hợp lệ vì `C3` yêu cầu một continuation byte nhưng `28` không phải continuation.

Các API encode/decode tiện dụng đôi khi có thể thay dữ liệu hỏng bằng ký tự replacement. Điều đó có thể phù hợp cho hiển thị văn bản nhưng **không nên được mặc định** đối với token, request được ký, khóa hoặc giao thức đòi chính xác byte.

### 7.1. Decoder UTF-8 nghiêm ngặt

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(ByteBuffer bytes)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(bytes).toString();
}
~~~

Chỉ gọi strict decoder sau khi đã có **đủ payload của frame**. Nếu TCP mới chuyển một phần của code point nhiều byte, decode quá sớm có thể nhận nhầm phần dữ liệu dở thành UTF-8 lỗi.

### 7.2. Encoder UTF-8 nghiêm ngặt

Một Java String có thể chứa surrogate lẻ không hợp lệ. Với protocol yêu cầu strict Unicode, dùng `CharsetEncoder` có `REPORT` thay cho việc giả định rằng `getBytes(UTF_8)` chắc chắn ném lỗi.

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static ByteBuffer encodeUtf8Strict(String text)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .encode(CharBuffer.wrap(text));
}
~~~

**BOM:** UTF-8 không cần byte order mark. Nếu một client gửi ba byte đầu `EF BB BF`, hãy xác định từ protocol chúng là nội dung, metadata được hỗ trợ hay dữ liệu bị cấm. Không tự xóa BOM mù quáng vì làm thay đổi byteLength và bytes đã ký.

## 8. Giao thức thực hành: VarInt length + UTF-8 payload

Ta xây dựng một giao thức đơn giản với format:

~~~text
+-------------------------+-----------------------------+
| Unsigned VarInt32 N     | N byte UTF-8 payload        |
| Prefix dài 1..5 byte    | 0..65536 byte               |
+-------------------------+-----------------------------+

N là byteLength của payload, KHÔNG tính prefix.
N = 0 cho phép chuỗi rỗng.
N <= 65536.
UTF-8 không BOM, strict malformed-input policy.
~~~

Ví dụ trên wire:

~~~text
"PING":   04 | 50 49 4E 47

"đ":      02 | C4 91

"Ađ🚀":   07 | 41 C4 91 F0 9F 9A 80

300 byte payload:
          AC 02 | [300 byte]
~~~

Chỉ từ hai byte `AC 02`, decoder xác định payload có độ dài 300. Nhưng nó **chưa được phát message** cho business handler cho đến khi đủ chính xác 300 byte tiếp theo.

~~~mermaid
sequenceDiagram
    participant Client as TCP client
    participant Loop as EventLoop
    participant Frame as VarInt frame decoder
    participant App as Business handler
    Client->>Loop: Gửi prefix và phần payload đầu
    Loop->>Frame: channelRead(ByteBuf #1)
    Note over Frame: Đủ/thiếu prefix,<br/>payload vẫn thiếu
    Frame-->>Loop: Return, không block
    Client->>Loop: Gửi phần payload còn lại
    Loop->>Frame: channelRead(ByteBuf #2)
    Frame->>App: channelRead(String hoàn chỉnh)
    Note over App: Chỉ xử lý sau khi<br/>có đủ frame và UTF-8 hợp lệ
~~~

## 9. Viết VarIntUtf8FrameDecoder với ByteToMessageDecoder

`ByteToMessageDecoder` duy trì bytes chưa đủ qua các lần `channelRead`. Vì vậy decoder của ta không phải `sleep()` hay tạo thread đợi byte mới. Khi thiếu header hoặc payload, nó **return ngay, không thay đổi readerIndex**.

Decoder thực hiện:

1. Peek tối đa năm byte bằng `getUnsignedByte` (không tiến readerIndex).
2. Từ chối bit thừa ở byte thứ năm và continuation quá giới hạn.
3. Đọc length vào `long` để tránh việc UInt32 thành signed int âm.
4. Áp `MAX_UTF8_BYTES` trước khi decode payload.
5. Khi đủ bytes, gọi strict UTF-8 decoder, sau đó mới `skipBytes` và `out.add(String)`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.List;

public final class VarintUtf8FrameDecoder extends ByteToMessageDecoder {

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {

        int start = in.readerIndex();
        int available = in.readableBytes();
        long length = 0L;

        for (int i = 0; i < 5; i++) {
            if (available <= i) {
                // Prefix chưa đủ; không tiến readerIndex.
                return;
            }

            int b = in.getUnsignedByte(start + i);
            if (i == 4 && (b & 0xF0) != 0) {
                throw new CorruptedFrameException(
                    "VarInt32 overflow or overlong continuation");
            }

            length |= ((long) (b & 0x7F)) << (7 * i);

            if ((b & 0x80) != 0) {
                continue;
            }

            if (length > VarintWire.MAX_UTF8_BYTES) {
                throw new CorruptedFrameException(
                    "Payload too large: " + length);
            }

            int prefixBytes = i + 1;
            int bodyBytes = (int) length;

            if (available - prefixBytes < bodyBytes) {
                // Có header nhưng chưa đủ payload.
                return;
            }

            ByteBuffer view = in.nioBuffer(
                start + prefixBytes, bodyBytes);

            final String decoded;
            try {
                decoded = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(view)
                    .toString();
            } catch (CharacterCodingException invalidText) {
                throw new CorruptedFrameException(
                    "Invalid UTF-8 payload", invalidText);
            }

            in.skipBytes(prefixBytes + bodyBytes);
            out.add(decoded);
            return; // Netty sẽ xử lý frame kế nếu còn dữ liệu.
        }

        throw new CorruptedFrameException(
            "VarInt32 longer than five bytes");
    }
}
~~~

### 9.1. Tại sao không đọc thẳng bằng readUnsignedByte?

Nếu đọc byte đầu `AC` rồi chưa có `02`, một decoder tự viết có thể mất dấu vị trí ban đầu và không biết phải tiếp tục từ đâu. Ở đây `getUnsignedByte(start+i)` **không tăng readerIndex**, nên khi chưa đủ prefix, toàn bộ dữ liệu vẫn nguyên vẹn trong cumulation của `ByteToMessageDecoder`. Chỉ sau khi có **đủ cả header và payload** mới gọi `skipBytes`.

### 9.2. Decoder hành xử thế nào với từng input?

| Bytes đang có | Hành vi |
| --- | --- |
| `80` | Chờ byte tiếp theo của prefix |
| `AC 02` | Biết length=300 nhưng chưa có payload; chờ |
| `AC 02` + 100 byte | Chờ thêm 200 byte |
| `04 50 49 4E 47` | Phát `"PING"` |
| `02 C4` | Biết length=2, mới có một byte của `"đ"`; chờ |
| `02 C4 91` | Phát `"đ"` |
| `02 C3 28` | Ném lỗi vì UTF-8 hỏng |
| `80 80 80 80 80` | Lỗi continuation quá năm byte |
| `FF FF FF FF 0F` | UInt32 hợp lệ, nhưng length lớn hơn 65.536 nên từ chối |

**Giới hạn decoder minh họa:** VarInt non-canonical như `80 00` được chấp nhận vì có giá trị hợp lệ. Nếu wire protocol yêu cầu mã hóa tối thiểu, thêm kiểm tra canonical representation. Lỗi framing/malformed input thường nên làm Channel bị đóng theo policy vì stream có thể đã mất đồng bộ.

**Lưu ý hiệu năng:** `in.nioBuffer(...)` có thể tạo view chia sẻ memory hoặc phải copy tùy loại `ByteBuf`; không mặc định mọi trường hợp đều zero-copy. Cách viết này ưu tiên kiểm chứng semantics và strict UTF-8. Các tối ưu sau profiling vẫn phải bảo toàn test byte-level.

## 10. Viết VarintUtf8FrameEncoder

Chiều outbound cần **encode text trước rồi mới đo độ dài bytes**:

1. Dùng `CharsetEncoder` UTF-8 strict.
2. Tính `payload.remaining()`: số byte đã encode.
3. Kiểm tra giới hạn.
4. Ghi unsigned VarInt length và payload bytes.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToByteEncoder;

import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public final class VarintUtf8FrameEncoder
        extends MessageToByteEncoder<String> {

    @Override
    protected void encode(
            ChannelHandlerContext ctx, String text, ByteBuf out) {
        final ByteBuffer payload;
        try {
            payload = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .encode(CharBuffer.wrap(text));
        } catch (CharacterCodingException invalidText) {
            throw new EncoderException(
                "Cannot encode text as UTF-8", invalidText);
        }

        int size = payload.remaining();
        if (size > VarintWire.MAX_UTF8_BYTES) {
            throw new EncoderException(
                "UTF-8 body exceeds limit: " + size);
        }

        VarintWire.writeUnsigned32(out, size);
        out.writeBytes(payload);
    }
}
~~~

`payload.remaining()` đếm **byte UTF-8**, không đếm `String.length()`. Khi `ByteBuf.writeBytes(ByteBuffer)` chạy, `writerIndex` tăng theo số byte thực ghi. Encoder không gọi `flip()` trên `ByteBuf` vì `ByteBuf` có `readerIndex`/`writerIndex` tách biệt.

**So sánh với fixed32 framing:** Nếu thay `VarintWire.writeUnsigned32(out,size)` bằng `out.writeInt(size)`, wire header trở thành bốn byte cố định. Client/server phải **cùng đổi decoder**. `LengthFieldPrepender(4)` cũng tạo prefix chiều dài cố định, không tương đương VarInt.

## 11. Lắp codec vào TCP ChannelPipeline

Server mẫu có thể tạo pipeline:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class VarintEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("decode", new VarintUtf8FrameDecoder())
                            .addLast("encode", new VarintUtf8FrameEncoder())
                            .addLast("business",
                                new SimpleChannelInboundHandler<String>() {
                                    @Override
                                    protected void channelRead0(
                                            ChannelHandlerContext ctx,
                                            String request) {
                                        ctx.writeAndFlush("ACK:" + request)
                                            .addListener(
                                                ChannelFutureListener
                                                    .CLOSE_ON_FAILURE);
                                    }

                                    @Override
                                    public void exceptionCaught(
                                            ChannelHandlerContext ctx,
                                            Throwable cause) {
                                        // Demo: đóng Channel khi protocol lỗi.
                                        cause.printStackTrace();
                                        ctx.close();
                                    }
                                });
                    }
                });

            Channel server = bootstrap.bind("127.0.0.1", 9000)
                .sync().channel(); // Chờ trên main, không chặn EventLoop.
            System.out.println("VarInt echo at 127.0.0.1:9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

**Inbound:** TCP bytes → `VarintUtf8FrameDecoder` → `String` → business.

**Outbound từ business:** `ctx.writeAndFlush("ACK:" + request)` → `VarintUtf8FrameEncoder` (nằm phía HEAD so với business) → byte frame → socket.

Không dùng netcat gõ `PING` rồi Enter để kiểm chứng giao thức này: netcat thường chỉ gửi bytes văn bản/newline mà **không tự chèn VarInt prefix**. Cần client sử dụng cùng encoder hoặc test `EmbeddedChannel`.

### 11.1. TLS và UDP có thay đổi quy tắc không?

- Với TCP/TLS, đặt `SslHandler` gần HEAD, trước decoder ứng dụng để byte ciphertext được giải mã thành plaintext; outbound từ encoder ứng dụng đi qua `SslHandler` khi ra socket. `channelActive` của TCP không bảo đảm TLS handshake đã xong.
- Với UDP, `NioDatagramChannel` thường nhận `DatagramPacket` có content `ByteBuf` và metadata sender/recipient. Không gắn thẳng một `ByteToMessageDecoder` mong nhận ByteBuf TCP vào pipeline UDP rồi giả định tự nhận được DatagramPacket; cần adapter/decoder hiểu datagram.
- Với Unix domain **stream**, việc framing theo VarInt vẫn có thể phù hợp vì dữ liệu vẫn là byte stream, dù loại Channel/address khác TCP.

## 12. Kiểm thử byte-level bằng EmbeddedChannel

`EmbeddedChannel` cho phép đưa vào những bytes phân mảnh hoặc gộp và quan sát bytes outbound. Đây là cách xác nhận decoder không coi một `channelRead` là một request và encoder luôn dùng đúng UTF-8 byteLength.

### 12.1. JUnit 5: VarInt, endian, framing và Unicode

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class VarintUtf8CodecTest {

    private static EmbeddedChannel channel() {
        return new EmbeddedChannel(
            new VarintUtf8FrameDecoder(),
            new VarintUtf8FrameEncoder());
    }

    private static ByteBuf bytes(int... octets) {
        ByteBuf b = Unpooled.buffer(octets.length);
        for (int octet : octets) {
            b.writeByte(octet);
        }
        return b;
    }

    @Test
    void varintEncodingUsesExpectedOctets() {
        ByteBuf b = Unpooled.buffer(16);
        try {
            VarintWire.writeUnsigned32(b, 300);
            VarintWire.writeUnsigned32(b, 16384);

            assertEquals(0xAC, b.readUnsignedByte());
            assertEquals(0x02, b.readUnsignedByte());
            assertEquals(0x80, b.readUnsignedByte());
            assertEquals(0x80, b.readUnsignedByte());
            assertEquals(0x01, b.readUnsignedByte());
            assertEquals(0, b.readableBytes());
        } finally {
            b.release();
        }
    }

    @Test
    void endianEncodingChangesRawBytes() {
        ByteBuf b = Unpooled.buffer(8);
        try {
            b.writeInt(0x01020304);
            b.writeIntLE(0x01020304);
            assertEquals(0x01, b.getUnsignedByte(0));
            assertEquals(0x04, b.getUnsignedByte(3));
            assertEquals(0x04, b.getUnsignedByte(4));
            assertEquals(0x01, b.getUnsignedByte(7));

            assertEquals(0x01020304, b.readInt());
            assertEquals(0x01020304, b.readIntLE());
        } finally {
            b.release();
        }
    }

    @Test
    void utf8PayloadCanBeSplitAcrossReads() {
        EmbeddedChannel ch = channel();
        try {
            // "đ" = C4 91, payload length = 2.
            assertFalse(ch.writeInbound(bytes(0x02, 0xC4)));
            assertNull(ch.readInbound());

            assertTrue(ch.writeInbound(bytes(0x91)));
            assertEquals("đ", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void twoFramesInOneInputProduceTwoStrings() {
        EmbeddedChannel ch = channel();
        try {
            ByteBuf combined = Unpooled.buffer();
            combined.writeByte(4).writeBytes(
                "PING".getBytes(StandardCharsets.UTF_8));
            combined.writeByte(2).writeBytes(
                "đ".getBytes(StandardCharsets.UTF_8));

            assertTrue(ch.writeInbound(combined));
            assertEquals("PING", ch.readInbound());
            assertEquals("đ", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void outboundLengthMeasuresBytesNotJavaChars() {
        EmbeddedChannel ch = channel();
        try {
            assertTrue(ch.writeOutbound("Ađ🚀"));
            ByteBuf out = ch.readOutbound();
            assertNotNull(out);
            try {
                // A=1, đ=2, 🚀=4 bytes => prefix 07.
                assertEquals(7, out.readUnsignedByte());
                assertEquals(7, out.readableBytes());
                assertEquals("Ađ🚀", out.toString(
                    out.readerIndex(),
                    out.readableBytes(), StandardCharsets.UTF_8));
            } finally {
                out.release();
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void partialTwoByteVarintPreservesFrame() {
        EmbeddedChannel ch = channel();
        try {
            // VarInt 128 = 80 01.
            assertFalse(ch.writeInbound(bytes(0x80)));
            assertNull(ch.readInbound());

            // Prefix đủ, mới một byte của 128 byte payload.
            assertFalse(ch.writeInbound(bytes(0x01, 'A')));
            assertNull(ch.readInbound());

            ByteBuf rest = Unpooled.buffer(127);
            for (int i = 0; i < 127; i++) {
                rest.writeByte('B');
            }
            assertTrue(ch.writeInbound(rest));

            String result = ch.readInbound();
            assertNotNull(result);
            assertEquals(128, result.length()); // ASCII only.
            assertEquals('A', result.charAt(0));
            assertEquals('B', result.charAt(127));
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

### 12.2. Giải thích assertion và ownership

- `writeInbound(...)` trả `false` khi decoder chưa đưa message hoàn chỉnh vào inbound queue; **không có nghĩa Netty từ chối bytes**.
- VarInt128 có prefix hai byte `80 01`. Decoder chỉ phát frame sau khi đã nhận thêm đủ 128 byte payload.
- Một `ByteBuf` chứa hai frame có thể tạo **hai Strings** ở inbound queue.
- Với `"Ađ🚀"`, `String.length()==4` nhưng outbound prefix phải là `07` vì UTF-8 có bảy byte.
- Test đọc outbound `ByteBuf` qua `readOutbound()` phải gọi `release()`. Input ByteBuf đã chuyển cho `writeInbound()` không được test tự release lần nữa.
- `finishAndReleaseAll()` dọn các message còn giữ trong EmbeddedChannel, không thay thế release những buffer đã lấy ra để test sử dụng.

### 12.3. Những ca lỗi cần bổ sung

| Trường hợp | Kỳ vọng |
| --- | --- |
| Năm byte `80` liên tiếp | Từ chối VarInt32 quá dài |
| `FF FF FF FF 1F` | Từ chối overflow |
| Prefix cho payload 65.537 byte | Từ chối ngay khi đọc đủ prefix, không giữ payload lớn |
| `02 C3 28` | Từ chối UTF-8 malformed, không thay ký tự |
| Java String có surrogate lẻ | Strict encoder báo lỗi |
| `80 00` | Theo policy: chấp nhận hoặc từ chối non-canonical |
| Prefix dở rồi Channel đóng | Xử lý truncated frame/EOF theo policy, không leak |
| Một frame hoàn chỉnh và một frame dở | Phát frame trước, giữ bytes dở cho lần sau |
| Payload nhiều byte Unicode | Prefix tính theo UTF-8 bytes |
| 1000 frame nhỏ trên một Channel | Giới hạn tổng request in-flight và memory, không chỉ frame size |

Nếu test ném exception, dùng `assertThrows` cho loại `DecoderException`/`CorruptedFrameException` phù hợp với pipeline cụ thể. Với stream framing lỗi, production thường đóng Channel để tránh tiếp tục trong trạng thái mất đồng bộ. `EmbeddedChannel` chỉ kiểm tra codec và propagation; không thay thế integration test với socket thật hay TLS handshake.

## 13. Bảo mật và giới hạn tải

Việc mã hóa chính xác chưa đồng nghĩa hệ thống chịu tải an toàn. Những rủi ro cần quản lý:

- **Header rất dài hoặc overflow:** giới hạn VarInt32 tối đa năm byte, kiểm tra byte thứ năm và từ chối length vượt max.
- **Partial frame kéo dài:** client có thể gửi length hợp lệ rồi dừng. Cần timeout, giới hạn số kết nối và memory budget; không chờ blocking.
- **Nhiều frame nhỏ liên tục:** max 65.536 byte/frame không giới hạn tổng request đang chờ, kích thước hàng đợi hoặc thời gian CPU.
- **Unicode bất thường:** strict decode, định nghĩa normalization, kiểm tra control characters theo protocol. Không dùng text đã decode như dữ liệu có quyền truy cập mặc định.
- **Chia sẻ ByteBuf:** `ByteToMessageDecoder` quản lý cumulation, không tự lưu `in` qua callback rồi release tùy tiện. Nếu offload xử lý `ByteBuf` sang thread khác, copy có giới hạn hoặc retain/release rõ ràng.
- **Outbound backpressure:** `Channel.isWritable()`, `channelWritabilityChanged()`, `WriteBufferWaterMark` và bounded queue giúp tránh sản xuất phản hồi nhanh hơn client tiêu thụ.
- **EventLoop:** không gọi `Thread.sleep()`, `Future.get()` hoặc vòng chờ trong codec khi thiếu bytes; trả về ngay.

`ByteBuf.isWritable()` nói về chỗ trống trong **buffer**, còn `Channel.isWritable()` nói về trạng thái **outbound Channel**. Đừng dùng một khái niệm thay cho khái niệm kia.

## 14. Debug byte-level theo một trình tự nhất quán

Nếu client kết nối thành công nhưng server không đọc được request:

1. Đọc lại **đặc tả wire format**: field cố định BE/LE, unsigned/signed VarInt, charset, BOM, byteLength, giới hạn frame.
2. Lấy hex của một frame mẫu ở cả client và server (giới hạn kích thước log, loại bí mật). Không log đồng bộ quá nhiều trên EventLoop.
3. Với fixed32, đối chiếu `writeInt` với `readInt` và `writeIntLE` với `readIntLE`.
4. Với VarInt, kiểm tra continuation bit từng byte, tối đa năm byte, giá trị UInt32 và tính canonical nếu giao thức yêu cầu.
5. Với Unicode, **encode trước rồi đếm bytes**, không dùng `String.length`.
6. Với split TCP, chắc decoder không tăng readerIndex khi prefix/payload chưa đủ.
7. Với lỗi UTF-8, xác định chính sách REPORT/REPLACE thay vì đổ lỗi cho mạng.
8. Kiểm tra refCnt, buffer ownership, queue size, timeouts và tốc độ của business handler.
9. Chạy test `EmbeddedChannel` cho malformed, split/coalesced frames và payload Unicode; sau đó mới kiểm chứng transport thật.

| Triệu chứng | Nguyên nhân | Sửa |
| --- | --- | --- |
| Length 1 bị đọc thành 16.777.216 | BE/LE không khớp | So sánh raw header và API |
| ByteBuf có 2 byte header mà decoder đợi 4 byte | VarInt vs fixed32 mismatch | Chọn cùng header format |
| Chuỗi tiếng Việt bị cắt | Length dùng số Java characters | Dùng UTF-8 byteLength |
| Emoji bị chia thành UTF-8 lỗi | Decode trước khi đủ frame | Framing trước, strict decode sau |
| Prefix kéo dài mãi | Không giới hạn continuation | Từ chối VarInt quá năm byte |
| Số length âm trong Java | Nhầm UInt32 với signed int | Dùng long và kiểm tra giới hạn |
| Memory tăng do client gửi frame dở | Thiếu timeout hoặc connection quota | Áp frame bound, idle timeout |
| Future write success nhưng client không hiểu data | Sai wire format hoặc charset | Byte-level regression test |
| Buffer bị use-after-release | Sai ownership | Rà soát retain/release |

## 15. Bài tập thực hành

**Bài A — endian.** Ghi `0x01020304` thành BE và LE, dự đoán tám byte output. Cố tình đọc bytes LE bằng `readInt()` rồi giải thích giá trị nhận được.

**Bài B — VarInt bằng tay.** Tính các byte cho 0, 127, 128, 300, 16.383, 16.384 và 65.536. Đánh dấu continuation bit và kiểm tra kết quả bằng `VarintWire.writeUnsigned32`.

**Bài C — ZigZag.** Tính và giải mã ZigZag32 cho −3, −2, −1, 0, 1, 2, 3. Vì sao không dùng ZigZag cho unsigned payload length? Vì sao protobuf `int32` âm và `sint32` âm có thể có độ dài mã hóa khác nhau?

**Bài D — Unicode.** Đo `length()`, `codePointCount()` và byteLength của `"Ađ🚀"`. So sánh `"é"` với `"e"` + combining accent, ghi tác động tới hex và tính bằng nhau.

**Bài E — split frame.** Gửi `80` ở lần đọc thứ nhất, `01 41` ở lần thứ hai và 127 byte `42` ở lần thứ ba. Kiểm tra decoder giữ nguyên prefix chưa đủ và chỉ phát frame khi đủ payload.

**Bài F — lỗi giao thức.** Gửi `02 C3 28` và một VarInt có sáu byte. Xác minh chương trình từ chối frame, không cấp phát bộ nhớ vô hạn và đóng Channel theo chính sách lỗi đã định.

**Bài G — thay framing.** Đổi từ VarInt prefix sang 4-byte fixed32 big-endian. Liệt kê tất cả nơi phải đổi, bao gồm encoder, decoder và test. Vì sao không được chỉ thay một phía?

**Bài H — backpressure.** Cho client gửi hàng nghìn frame nhỏ trong khi backend chậm. Thiết kế max in-flight, bounded queue, timeout và policy pause/resume. Vì sao giới hạn 65.536 byte/frame là chưa đủ để bảo vệ RAM?

## 16. Checklist review codec

- [ ] Định nghĩa chính xác byte order của mọi fixed-width field.
- [ ] Xác định VarInt variant, signedness, số byte tối đa và overflow policy.
- [ ] Có chính sách non-canonical VarInt.
- [ ] Length prefix đo **số byte UTF-8**, không phải số UTF-16 code units.
- [ ] Charset, BOM, Unicode normalization và malformed input được quy định.
- [ ] Decoder không tiêu thụ prefix dở; trả về ngay khi thiếu byte.
- [ ] Kiểm tra length trước khi decode/cấp phát nội dung lớn.
- [ ] Encoder/decoder dùng cùng wire contract và giới hạn.
- [ ] Đặt encoder đúng vị trí để outbound `ctx.write` không bỏ qua nó.
- [ ] `ByteBuf`/reference counting được quản lý đúng; không giữ cumulation tùy tiện.
- [ ] Có test boundaries, split/coalesce, Unicode, malformed UTF-8 và VarInt lỗi.
- [ ] Không chặn EventLoop trong decoder hay handler.
- [ ] Có timeout, giới hạn số request đồng thời và outbound backpressure.
- [ ] Với TLS/UDP, pipeline dùng đúng loại message và thứ tự mã hóa.

## 17. Tài liệu tham khảo

- [Netty ByteBuf API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html) — `readIntLE`, `readUnsignedInt`, `getUnsignedByte`, `writerIndex` và `readerIndex`.
- [Netty ByteToMessageDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — tích lũy dữ liệu TCP chưa đủ.
- [Netty MessageToByteEncoder API](https://netty.io/4.1/api/io/netty/handler/codec/MessageToByteEncoder.html) — encode message thành ByteBuf.
- [Netty LengthFieldBasedFrameDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html) — đối chiếu với framing fixed-width.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — kiểm thử codec.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — ownership ByteBuf.
- [Protocol Buffers Encoding Guide](https://protobuf.dev/programming-guides/encoding/) — unsigned base-128 VarInt, ZigZag và protobuf wire types.
- [Java StandardCharsets API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html) — UTF-8 và các charset chuẩn.
- [Java CharsetDecoder API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/CharsetDecoder.html) — báo lỗi malformed data.
- [Java CharsetEncoder API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/CharsetEncoder.html) — encoding Unicode và handling invalid input.
- [Unicode Standard – Encoding Forms](https://www.unicode.org/versions/latest/core-spec/chapter-3/) — UTF-8, UTF-16 và Unicode code points.

**Kết luận:** Byte order quy định cách sắp xếp bytes trong **trường số cố định**; VarInt mã hóa **số nguyên thành các nhóm 7-bit có continuation**; còn UTF-8 quy định bytes cần để biểu diễn ký tự. Một codec Netty chỉ đúng khi hai phía thống nhất cả ba, giới hạn tài nguyên, kiểm soát `ByteBuf` và kiểm thử byte-level bằng `EmbeddedChannel`. Các ví dụ minh họa kiến thức Netty 4.x, chưa thay thế vòng Content QA chuyên môn hoặc kiểm thử tích hợp của quy trình.
