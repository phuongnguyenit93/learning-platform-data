# LengthFieldBasedFrameDecoder và các tham số trường độ dài

Trong chương **Codec và định khung** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, TCP cung cấp một **dòng byte liên tục**, không giữ ranh giới giữa các lần ghi của sender. Một lần ghi có thể được chia thành nhiều lần đọc; nhiều lần ghi có thể được gom vào một lần đọc. Vì vậy, server Netty cần một cơ chế **framing** để biết một message ứng dụng bắt đầu và kết thúc ở đâu trước khi chuyển dữ liệu cho handler nghiệp vụ.

Một giao thức phổ biến đặt **trường độ dài** (*length field*) ở header. Trường này mô tả số byte của payload hoặc kích thước frame theo quy ước của giao thức. Netty cung cấp `LengthFieldBasedFrameDecoder` để tích lũy byte, đọc trường độ dài, tính tổng frame, chờ đủ dữ liệu và phát từng frame hoàn chỉnh.

Điểm dễ sai nhất không phải cú pháp constructor mà là **ý nghĩa của con số độ dài**. Trường có thể đếm payload, đếm cả chính nó, đếm phần còn lại sau một prefix, hoặc bỏ qua một trailer như checksum. Các tham số `lengthFieldOffset`, `lengthFieldLength`, `lengthAdjustment` và `initialBytesToStrip` phải khớp chính xác với định nghĩa wire protocol.

> **Công thức cần nhớ:** `frameLength = lengthFieldValue + lengthAdjustment + lengthFieldEndOffset`, trong đó `lengthFieldEndOffset = lengthFieldOffset + lengthFieldLength`. Đây là độ dài toàn bộ frame mà decoder cần chờ, trước khi bỏ các byte theo `initialBytesToStrip`.

Bài viết sử dụng API Netty 4.1.x và Java NIO. Mục tiêu là xây client/server mạng bất đồng bộ với codec đúng, giới hạn frame không tin cậy, quản lý `ByteBuf` và tránh để một client gửi dữ liệu dở dang chiếm bộ nhớ vô hạn trên `EventLoop`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao TCP cần framing và vì sao một lần `channelRead` không tương đương một message.
2. Tính `frameLength` từ trường độ dài và bốn tham số offset/length/adjustment/strip.
3. Chọn đúng `lengthFieldOffset`, `lengthFieldLength`, `lengthAdjustment`, `initialBytesToStrip` và `maxFrameLength`.
4. Nhận biết trường độ dài big-endian/little-endian và các kích thước trường Netty hỗ trợ.
5. Phân biệt trường độ dài chỉ payload, độ dài tính cả header, độ dài tính từ sau prefix và frame có trailer.
6. Hiểu cách decoder xử lý dữ liệu đến từng phần, frame quá dài và chế độ `failFast`.
7. Đặt decoder trong `ChannelPipeline` đúng thứ tự với decoder/encoder khác.
8. Xử lý ownership của frame `ByteBuf` được phát ra, kể cả khi downstream giữ hoặc offload.
9. Kiểm thử frame chia nhỏ, nhiều frame trong một lần đọc, malformed length và oversized frame bằng `EmbeddedChannel`.

## 2. Vì sao TCP cần định khung?

TCP là giao thức byte-stream. Giả sử client thực hiện ba lần ghi:

```text
write("HELLO")
write("WORLD")
write("BYE")
```

Server có thể nhận dữ liệu qua những lần đọc như sau:

```text
Lần đọc 1: "HE"
Lần đọc 2: "LLOWOR"
Lần đọc 3: "LD BYE"
```

Hoặc tất cả byte có thể tới trong một lần đọc. TCP bảo đảm thứ tự byte trong cùng một kết nối, nhưng **không bảo toàn ranh giới message**. Vì vậy:

- Không được giả định một lần `channelRead(ctx, msg)` tương ứng một lần `write` của client.
- Không được tự parse header khi chưa đủ số byte cần thiết.
- Không được gọi `readInt()` trên `ByteBuf` khi chưa xác nhận còn ít nhất 4 byte.
- Không được coi `channelReadComplete()` là dấu kết thúc một message.
- Phải xác định ranh giới frame bằng length-prefix, delimiter, fixed-size frame hoặc một giao thức framing khác.

### 2.1. Các cách framing phổ biến

| Cách framing | Quy tắc | Ví dụ | Điểm cần lưu ý |
| --- | --- | --- | --- |
| Fixed length | Mỗi frame có kích thước cố định | Mỗi record đúng 64 byte | Đơn giản nhưng có thể lãng phí |
| Delimiter based | Kết thúc bằng ký tự/chuỗi phân cách | Dòng kết thúc bằng `\n` | Phải xử lý delimiter bị chia qua nhiều lần đọc và giới hạn độ dài |
| Length-prefixed | Header chứa độ dài | `[4-byte length][payload]` | Phải validate length trước khi giữ/cấp phát dữ liệu lớn |
| Self-describing protocol | Parser xác định cấu trúc và điểm kết thúc | Một số binary protocol có marker/field lồng nhau | Decoder phức tạp, cần state machine rõ |
| Datagram boundary | Mỗi UDP datagram có ranh giới riêng | `DatagramPacket` | Không dùng TCP stream decoder như thể UDP là byte stream |

`LengthFieldBasedFrameDecoder` giải quyết trường hợp **length-prefixed frame**. Nó không tự xác thực nội dung nghiệp vụ, không giải mã toàn bộ message và không thay thế các bước kiểm tra magic/version/checksum nếu giao thức yêu cầu.

### 2.2. Một frame length-prefixed điển hình

Giả sử giao thức có dạng:

```text
+----------------------+---------------------------+
| Payload length (4 B) | Payload (N bytes)         |
+----------------------+---------------------------+
        big-endian
```

Nếu trường length chỉ đếm payload:

- Header dài 4 byte.
- Payload dài N byte.
- Toàn frame dài `4 + N` byte.
- Decoder cần chờ đủ `4 + N` byte.
- Sau khi frame hoàn chỉnh, có thể bỏ 4 byte length để handler chỉ nhận payload.

Một ví dụ:

```text
00 00 00 05  48 45 4C 4C 4F
| length = 5 |  H  E  L  L  O
```

Frame trên có 9 byte. Giá trị length là 5, không phải 9. Nếu decoder nhầm trường length là tổng frame length, nó sẽ cắt frame sai.

## 3. Công thức tính frameLength

Đây là phần quan trọng nhất của `LengthFieldBasedFrameDecoder`.

Đặt:

- `lengthFieldOffset`: số byte tính từ đầu frame đến byte đầu tiên của trường length.
- `lengthFieldLength`: số byte dùng để mã hóa trường length.
- `lengthFieldEndOffset = lengthFieldOffset + lengthFieldLength`: vị trí ngay sau trường length, tính từ đầu frame.
- `lengthFieldValue`: giá trị số đọc được từ trường length.
- `lengthAdjustment`: số byte cần cộng/trừ để chuyển giá trị length trong wire protocol thành kích thước toàn frame.
- `frameLength`: tổng số byte decoder phải thu thập cho một frame, tính từ byte đầu tiên của frame.

Netty tính:

```text
frameLength =
    lengthFieldValue
    + lengthAdjustment
    + lengthFieldEndOffset
```

Có thể viết tương đương:

```text
frameLength =
    lengthFieldValue
    + lengthAdjustment
    + lengthFieldOffset
    + lengthFieldLength
```

**`initialBytesToStrip` không tham gia công thức tính frameLength.** Nó chỉ quyết định sau khi đã có một frame hoàn chỉnh, decoder bỏ bao nhiêu byte ở đầu frame trước khi phát frame cho handler sau.

### 3.1. Ví dụ 1 — Trường length chỉ đếm payload

Wire format:

```text
[length: 4 bytes][payload: N bytes]
```

Giá trị tham số:

| Tham số | Giá trị | Lý do |
| --- | ---: | --- |
| `lengthFieldOffset` | 0 | Trường length bắt đầu ngay đầu frame |
| `lengthFieldLength` | 4 | Trường length có 4 byte |
| `lengthAdjustment` | 0 | Giá trị length chỉ là payload, không cần bù thêm |
| `initialBytesToStrip` | 4 | Bỏ trường length trước khi chuyển payload |
| `maxFrameLength` | Theo protocol | Tính cả 4 byte header và payload |

Ta có:

```text
lengthFieldEndOffset = 0 + 4 = 4
frameLength = N + 0 + 4 = N + 4
```

Cấu hình:

```java
new LengthFieldBasedFrameDecoder(
    1024 * 1024, // maxFrameLength
    0,           // lengthFieldOffset
    4,           // lengthFieldLength
    0,           // lengthAdjustment
    4            // initialBytesToStrip
);
```

Nếu payload dài 5 byte, decoder chờ 9 byte rồi phát 5 byte payload.

### 3.2. Ví dụ 2 — Trường length tính cả chính trường length

Một số giao thức định nghĩa length là **tổng số byte từ đầu length field tới cuối payload**, nghĩa là giá trị length đã bao gồm 4 byte length nhưng không bao gồm prefix nào đứng trước nó.

Wire format:

```text
[length: 4 bytes][payload]
```

Nếu trường length là `L = 4 + payloadLength` thì tổng frame cũng bằng L. Nhưng công thức mặc định cộng `lengthFieldEndOffset = 4`, nên cần trừ 4:

| Tham số | Giá trị |
| --- | ---: |
| `lengthFieldOffset` | 0 |
| `lengthFieldLength` | 4 |
| `lengthAdjustment` | -4 |
| `initialBytesToStrip` | 4 |

Tính:

```text
frameLength = L + (-4) + 4 = L
```

Cấu hình:

```java
new LengthFieldBasedFrameDecoder(
    1024 * 1024,
    0,
    4,
    -4,
    4
);
```

Nếu payload có 5 byte thì trường length mang giá trị 9; decoder chờ tổng cộng 9 byte, sau đó bỏ 4 byte header và phát 5 byte payload.

### 3.3. Ví dụ 3 — Có magic prefix và checksum trailer

Giả sử frame:

```text
[magic: 2 B][payloadLength: 4 B][payload: N B][CRC: 4 B]
```

Trường length chỉ đếm payload, còn CRC 4 byte nằm sau payload. Ta có:

| Tham số | Giá trị | Giải thích |
| --- | ---: | --- |
| `lengthFieldOffset` | 2 | Bỏ qua magic 2 byte để tới length |
| `lengthFieldLength` | 4 | Trường length dài 4 byte |
| `lengthAdjustment` | 4 | Bù thêm CRC trailer 4 byte |
| `initialBytesToStrip` | 6 | Bỏ magic + length, chỉ phát payload + CRC |
| `maxFrameLength` | Theo giới hạn toàn frame | Bao gồm magic, length, payload và CRC |

Tính:

```text
lengthFieldEndOffset = 2 + 4 = 6
frameLength = N + 4 + 6 = N + 10
```

Cấu hình:

```java
new LengthFieldBasedFrameDecoder(
    ByteOrder.BIG_ENDIAN,
    1024 * 1024,
    2,
    4,
    4,
    6,
    true
);
```

Decoder chỉ thực hiện framing; nó **không tự xác minh magic hoặc CRC**. Vì `initialBytesToStrip=6`, handler phía sau nhận payload cùng 4 byte CRC. Một handler/decoder tiếp theo phải kiểm tra magic/CRC theo đúng định dạng còn lại, hoặc dùng custom decoder nếu cần xác minh trước khi bỏ header.

### 3.4. Ví dụ 4 — Prefix đứng trước length và length tính cả length field

Wire format:

```text
[magic: 2 B][length: 4 B][payload: N B]
```

Giả sử length đếm **4 byte length + payload**, không đếm magic. Khi đó:

```text
lengthFieldOffset = 2
lengthFieldLength = 4
lengthFieldEndOffset = 6
lengthAdjustment = -4

frameLength = (4 + N) - 4 + 6
            = N + 6
```

Cấu hình:

```java
new LengthFieldBasedFrameDecoder(
    1024 * 1024,
    2,
    4,
    -4,
    6
);
```

Đây là trường hợp rất dễ nhầm: offset 2 làm `lengthFieldEndOffset` bằng 6, nhưng vì length value đã tính 4 byte trường length nên phải trừ 4 để ra kích thước frame tính từ magic.

### 3.5. Bảng tổng hợp bốn quy ước length

| Wire format | Ý nghĩa length | Offset | Field length | Adjustment | Strip |
| --- | --- | ---: | ---: | ---: | ---: |
| `[L4][payload]` | Chỉ payload | 0 | 4 | 0 | 4 |
| `[L4][payload]` | Length + payload | 0 | 4 | -4 | 4 |
| `[magic2][L4][payload][CRC4]` | Chỉ payload | 2 | 4 | +4 | 6 |
| `[magic2][L4][payload]` | Length + payload, không tính magic | 2 | 4 | -4 | 6 |

**Đừng học thuộc các giá trị adjustment.** Hãy vẽ wire frame, ghi rõ length đang đếm vùng nào, rồi áp dụng công thức. Nếu protocol thay đổi thêm trailer, prefix hoặc cách tính length, phải tính lại tham số và sửa test tương ứng.

## 4. Ý nghĩa từng tham số của constructor

Netty 4.1 có constructor tổng quát:

```java
new LengthFieldBasedFrameDecoder(
    ByteOrder byteOrder,
    int maxFrameLength,
    int lengthFieldOffset,
    int lengthFieldLength,
    int lengthAdjustment,
    int initialBytesToStrip,
    boolean failFast
);
```

Ngoài ra có overload mặc định big-endian và overload bỏ `failFast`. Chọn constructor đầy đủ khi wire protocol có byte order hoặc chính sách lỗi cần chỉ rõ.

### 4.1. `maxFrameLength`

Đây là **giới hạn tổng frame length** theo công thức của decoder, không phải chỉ payload length và không phải giới hạn tổng memory của server.

Ví dụ frame `[length:4][payload:N]`, nếu payload tối đa 64 KiB thì:

```text
maxFrameLength = 4 + 64 KiB
```

Nếu đặt `maxFrameLength=64 KiB` mà vẫn muốn payload đủ 64 KiB, decoder sẽ từ chối vì frame tổng có thêm 4 byte header.

Chọn giá trị dựa trên:

- Giới hạn protocol được công bố.
- Header/trailer có tính vào tổng frame hay không.
- Số frame đồng thời có thể tồn tại.
- Inbound cumulation và buffer phụ.
- Giới hạn aggregate byte theo Channel/toàn server.
- TLS, business queue và outbound responses.

**Không đặt `maxFrameLength` thật lớn chỉ để tránh lỗi TooLongFrameException.** Trường length do peer gửi là dữ liệu không tin cậy. Một client có thể gửi header khai báo hàng GiB rồi giữ socket mở, khiến server chờ dữ liệu và giữ tài nguyên trong thời gian dài.

### 4.2. `lengthFieldOffset`

Là vị trí bắt đầu của trường length, tính từ **đầu frame**, không tính từ vị trí đọc hiện tại của một lần socket read.

Ví dụ:

```text
[magic:2][version:1][flags:1][length:4][payload]
0       2          3       4       8
                            ^
                     lengthFieldOffset = 4
```

Với format này, trường length bắt đầu ở byte offset 4, dài 4 byte; `lengthFieldEndOffset=8`. Nếu length chỉ đếm payload, adjustment bằng 0 và frame total là `8 + payloadLength`.

### 4.3. `lengthFieldLength`

Là số byte của trường length. Netty 4.1 hỗ trợ các độ dài phổ biến:

- 1 byte: giá trị unsigned 8-bit.
- 2 byte: unsigned 16-bit.
- 3 byte: unsigned 24-bit.
- 4 byte: unsigned 32-bit theo cách đọc của decoder.
- 8 byte: trường 64-bit.

Các giá trị này là **độ dài trường**, không phải số byte tối đa của frame. Với ứng dụng thực tế, `maxFrameLength` vẫn là giới hạn chặt hơn để ngăn frame quá lớn.

### 4.4. `lengthAdjustment`

Điều chỉnh giá trị đọc được thành tổng frame length. Có thể dương, âm hoặc bằng 0.

Các trường hợp:

- **0:** length value đã là số byte nằm sau length field; cộng `lengthFieldEndOffset` là ra tổng frame.
- **Âm:** length value đã tính một phần header (thường là chính length field), nên phải trừ phần đã được tính trùng.
- **Dương:** có trailer hoặc byte bổ sung không được tính trong length value, cần cộng thêm.

Đừng lấy `lengthAdjustment` bằng `-lengthFieldLength` theo thói quen. Chỉ đúng khi wire protocol quy định length đã bao gồm chính trường length nhưng không bao gồm prefix đứng trước nó.

### 4.5. `initialBytesToStrip`

Số byte bỏ khỏi **đầu frame đã hoàn chỉnh** trước khi đưa ra pipeline tiếp theo.

- `0`: phát toàn bộ frame, bao gồm magic và length.
- `lengthFieldEndOffset`: thường bỏ prefix/header đến hết trường length.
- Một giá trị nhỏ hơn: giữ lại một phần header cho handler sau.
- Không thể dùng tham số này để xóa một trường nằm **giữa frame** mà vẫn giữ prefix đứng trước; nếu cần thao tác không liên tục, hãy viết custom decoder hoặc handler chuyển đổi.

Giá trị strip không được lớn hơn frame length thực tế. Decoder cần có đủ frame trước khi thực hiện strip.

### 4.6. `byteOrder`

Mặc định các constructor không truyền byte order sử dụng **big-endian**, phù hợp nhiều binary protocol/network protocol. Nếu wire format quy định little-endian, truyền `ByteOrder.LITTLE_ENDIAN`.

Không được suy ra byte order từ kiến trúc CPU của máy chạy server. Byte order là **hợp đồng trên wire** và phải giống nhau giữa client/server.

### 4.7. `failFast`

Tham số này quyết định **thời điểm decoder phát `TooLongFrameException`** khi phát hiện frame vượt `maxFrameLength`:

- `true`: báo lỗi sớm ngay khi đã đọc được length và xác định frame quá dài.
- `false`: tiếp tục discard phần frame quá dài, rồi mới báo lỗi sau khi đã bỏ hết frame đó.

Trong cả hai chế độ, decoder vẫn cần xử lý phần còn lại của frame oversized để tránh hiểu nhầm byte của frame đó là frame tiếp theo. `failFast` **không có nghĩa** một chế độ đóng kết nối và chế độ kia giữ kết nối; việc đóng/giữ là chính sách của ứng dụng trong pipeline.

Nếu handler error policy đóng Channel ngay sau lỗi `failFast=true`, việc discard phần còn lại không còn ý nghĩa thực tế cho kết nối đó. Nếu muốn giữ Channel sau oversized frame, phải kiểm chứng decoder resynchronization và protocol policy rất cẩn thận; mặc định an toàn thường là đóng.

## 5. Chọn lengthFieldLength và byte order

### 5.1. Trường 1, 2, 3, 4 hoặc 8 byte

| Độ dài trường | Số bit | Giá trị biểu diễn tối đa về mặt định dạng | Tình huống |
| ---: | ---: | ---: | --- |
| 1 byte | 8 | 255 | Frame rất nhỏ, tiết kiệm header |
| 2 byte | 16 | 65.535 | Message nhỏ/vừa |
| 3 byte | 24 | 16.777.215 | Protocol muốn header 3 byte |
| 4 byte | 32 | 4.294.967.295 theo unsigned wire value | Protocol phổ biến; giới hạn thực tế thường thấp hơn |
| 8 byte | 64 | 2^64 - 1 về mặt wire representation | Trường rất lớn; ứng dụng phải giới hạn thực tế |

Decoder nhận `maxFrameLength` là số nguyên `int`, do đó không thể chấp nhận một frame lớn tùy ý chỉ vì wire length field có 8 byte. Hãy chọn độ rộng trường phù hợp với giới hạn sản phẩm; **trường càng rộng không làm ứng dụng an toàn hơn**.

### 5.2. Ví dụ big-endian và little-endian

Payload dài 5 byte, length field 4 byte:

```text
Big-endian:    00 00 00 05
Little-endian: 05 00 00 00
```

Cấu hình big-endian:

```java
new LengthFieldBasedFrameDecoder(
    ByteOrder.BIG_ENDIAN,
    1024 * 1024,
    0, 4, 0, 4, true
);
```

Cấu hình little-endian:

```java
new LengthFieldBasedFrameDecoder(
    ByteOrder.LITTLE_ENDIAN,
    1024 * 1024,
    0, 4, 0, 4, true
);
```

Nếu client gửi little-endian nhưng server dùng big-endian, giá trị 5 có thể bị diễn giải thành một số rất lớn, dẫn tới oversized frame hoặc server chờ sai số byte. Hãy có test chứa **byte pattern cụ thể** thay vì chỉ test client/server cùng dùng một thư viện, vì hai phía có thể cùng mắc một lỗi.

## 6. Đặt LengthFieldBasedFrameDecoder trong ChannelPipeline

Một pipeline TCP phổ biến:

```text
Inbound:
TCP bytes
  → LengthFieldBasedFrameDecoder
  → StringDecoder / Protobuf decoder / custom message decoder
  → BusinessHandler

Outbound:
BusinessHandler
  → StringEncoder / message encoder
  → LengthFieldPrepender
  → TCP socket
```

Pipeline được khai báo theo một thứ tự. **Inbound đi từ head đến tail**, còn **outbound đi ngược từ context phát write về head**. Vì thế encoder thường được thêm trước handler tạo response để outbound write đi ngược qua encoder đó.

### 6.1. Ví dụ pipeline line-up cho binary length-prefixed text

Giả sử request wire format là:

```text
[4-byte big-endian payload length][UTF-8 payload]
```

Pipeline:

```java
ch.pipeline()
    .addLast("frameDecoder",
        new LengthFieldBasedFrameDecoder(
            1024 * 1024,
            0,
            4,
            0,
            4
        ))
    .addLast("stringDecoder",
        new StringDecoder(StandardCharsets.UTF_8))
    .addLast("lengthPrepender",
        new LengthFieldPrepender(4))
    .addLast("stringEncoder",
        new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business", new CommandHandler());
```

- Inbound: frame decoder bỏ 4 byte length và phát payload `ByteBuf`; String decoder chuyển thành `String`; business handler nhận chuỗi.
- Outbound: business handler gọi `ctx.writeAndFlush("PONG")`; traversal đi ngược qua String encoder để tạo ByteBuf, rồi qua LengthFieldPrepender để thêm 4 byte length, sau đó ra transport.
- `LengthFieldPrepender(4)` mặc định thêm độ dài payload ở trước message; nó phải tương ứng với quy ước của decoder phía peer.
- Nếu business handler được đặt trước encoder trong pipeline theo cách không phù hợp, outbound traversal có thể không đi qua encoder cần thiết.

### 6.2. `initialBytesToStrip` quyết định handler sau nhìn thấy gì

Với `[length:4][payload]`:

- `initialBytesToStrip=4`: handler sau chỉ nhận payload.
- `initialBytesToStrip=0`: handler sau nhận cả length field và payload; decoder tiếp theo phải tự xử lý header.
- `initialBytesToStrip=2`: handler sau nhận 2 byte cuối của length field cùng payload, thường không phải protocol mong muốn.

Không chọn `strip` chỉ để code handler tiện hơn nếu làm mất dữ liệu cần cho xác thực hoặc tracing. Nếu cần giữ message ID/version nhưng bỏ length, hãy thiết kế frame format và decoder cho đúng.

## 7. Ví dụ hoàn chỉnh: Netty TCP server và Java client

Ví dụ dưới đây triển khai một protocol đơn giản:

```text
Request/response:
[4-byte big-endian payload length][UTF-8 text payload]

PING   → PONG
ECHO x → x
Khác   → ERR unknown command
```

Server giới hạn payload tối đa 64 KiB. Vì tổng frame gồm 4 byte length và payload, `maxFrameLength` là `4 + 64 KiB`. Server không cần tự parse header trong business handler: decoder đã đảm nhận framing.

### 7.1. Mã server

```java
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
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class LengthPrefixedTextServer {
    private static final int MAX_PAYLOAD = 64 * 1024;
    private static final int LENGTH_FIELD_BYTES = 4;
    private static final int MAX_FRAME =
        LENGTH_FIELD_BYTES + MAX_PAYLOAD;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_FRAME,
                                    0,
                                    LENGTH_FIELD_BYTES,
                                    0,
                                    LENGTH_FIELD_BYTES,
                                    true))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("lengthOut",
                                new LengthFieldPrepender(
                                    LENGTH_FIELD_BYTES))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business", new CommandHandler());
                    }
                })
                .bind("127.0.0.1", 9101)
                .sync() // Chờ ở main thread, không chặn EventLoop.
                .channel();

            System.out.println("Listening on 127.0.0.1:9101");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String command) {
            final String response;

            if ("PING".equals(command)) {
                response = "PONG";
            } else if (command.startsWith("ECHO ")) {
                response = command.substring(5);
            } else {
                response = "ERR unknown command";
            }

            ctx.writeAndFlush(response)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Client protocol error: "
                + cause.getClass().getSimpleName());
            ctx.close();
        }
    }
}
```

Trong ví dụ, `LengthFieldBasedFrameDecoder` được thêm trước `StringDecoder`, để mỗi lần decoder phát ra đúng một frame hoàn chỉnh. `StringEncoder` và `LengthFieldPrepender` được thêm trước business handler, nên outbound từ business đi qua String encoder trước rồi được prepend length field.

`SimpleChannelInboundHandler<String>` tiêu thụ chuỗi đã decode; chuỗi không phải reference-counted. Nếu handler nhận trực tiếp `ByteBuf`, cần tuân theo auto-release/ownership của kiểu handler đã chọn.

### 7.2. Java client gửi và nhận frame

Client dùng `DataOutputStream.writeInt` để ghi length big-endian và `DataInputStream.readInt` để đọc length response. Đây là client blocking đơn giản để minh họa wire protocol; trong ứng dụng bất đồng bộ, client Netty sẽ dùng pipeline tương ứng.

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class LengthPrefixedTextClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9101);
             DataOutputStream out =
                 new DataOutputStream(socket.getOutputStream());
             DataInputStream in =
                 new DataInputStream(socket.getInputStream())) {

            socket.setSoTimeout(5000);

            for (String command : new String[] {
                    "PING", "ECHO hello", "UNKNOWN"}) {
                byte[] payload = command.getBytes(StandardCharsets.UTF_8);

                out.writeInt(payload.length);
                out.write(payload);
                out.flush();

                int responseLength = in.readInt();
                if (responseLength < 0 || responseLength > 64 * 1024) {
                    throw new IllegalStateException(
                        "Invalid response length: " + responseLength);
                }

                byte[] response = new byte[responseLength];
                in.readFully(response);

                System.out.println(command + " -> "
                    + new String(response, StandardCharsets.UTF_8));
            }
        }
    }
}
```

Output dự kiến:

```text
PING -> PONG
ECHO hello -> hello
UNKNOWN -> ERR unknown command
```

Client phải kiểm tra length **trước khi cấp phát mảng**. Trong ví dụ, server đáng tin cậy trong môi trường loopback, nhưng client vẫn validate để minh họa nguyên tắc. `readInt()` có thể chặn cho đến khi đủ 4 byte; `readFully()` chặn cho đến khi đủ payload hoặc ném EOF/timeout. Đây không phải cách đọc phù hợp cho Netty EventLoop.

## 8. Decoder xử lý dữ liệu phân mảnh và nhiều frame như thế nào?

`LengthFieldBasedFrameDecoder` kế thừa cơ chế decoder byte-to-message của Netty. Khi một lần đọc chưa đủ header hoặc chưa đủ body, decoder **giữ lại cumulation** và chờ thêm byte. Khi có đủ frame, nó phát frame đó và tiếp tục kiểm tra xem cumulation còn frame kế tiếp hay không.

### 8.1. Header bị chia qua nhiều lần đọc

Giả sử frame là `[length:4][payload:5]`:

```text
TCP read #1: 00 00
TCP read #2: 00 05 48 45
TCP read #3: 4C 4C 4F

Sau read #1:
  Chưa đủ 4 byte header → chờ.

Sau read #2:
  Đã đọc được length = 5,
  nhưng mới có 2/5 byte payload → chờ.

Sau read #3:
  Đủ payload → phát frame "HELLO".
```

Business handler chỉ nhận frame hoàn chỉnh, không cần tự ghép từng mảnh TCP. Đây là lý do framing decoder nên đứng trước business handler.

### 8.2. Nhiều frame trong một lần đọc

```text
Một lần TCP read:
[00 00 00 02][H I][00 00 00 03][B Y E]

Decoder phát:
  Frame 1: "HI"
  Frame 2: "BYE"
```

Một lần đọc có thể tạo ra nhiều message. Không nên gom tất cả thành một request chỉ vì chúng cùng xuất hiện trong một `ByteBuf` inbound.

### 8.3. Frame chưa hoàn chỉnh không phải lỗi ngay lập tức

Một header mới tới 2/4 byte có thể chỉ là **TCP segmentation bình thường**. Decoder phải chờ; không phát `TooLongFrameException` hoặc đóng Channel chỉ vì một lần đọc chưa đủ dữ liệu.

Tuy nhiên, nếu client gửi header hợp lệ khai báo một frame rất lớn rồi ngừng gửi, server có thể giữ cumulation và Channel lâu. Vì vậy cần kết hợp:

- `maxFrameLength` để giới hạn một frame.
- Read-idle timeout và **deadline tổng** để giới hạn thời gian gửi.
- Giới hạn số connection và inflight bytes.
- Backpressure để không tiếp tục nhận vô hạn khi downstream quá tải.
- Chính sách đóng kết nối khi frame bị cắt cụt hoặc vượt giới hạn.

## 9. Frame quá dài, failFast và discard

Khi trường length cho biết frame vượt `maxFrameLength`, decoder phát `TooLongFrameException`. Ví dụ:

```text
maxFrameLength = 1024
length field cho biết payload = 5000
frameLength = 4 + 5000 = 5004
```

Netty không thể coi byte kế tiếp ngay sau header là đầu frame mới, vì 5.000 byte payload của frame oversized có thể vẫn đang tới. Decoder có cơ chế **discarding** để bỏ phần còn lại của frame vi phạm và giữ ranh giới cho những frame sau nếu ứng dụng chọn tiếp tục.

### 9.1. `failFast=true`

- Khi đã đọc được length và xác định frame vượt max, decoder phát lỗi sớm.
- Phần byte còn lại của frame oversized vẫn được xử lý theo trạng thái discard của decoder.
- Nếu error handler đóng Channel ngay, kết nối chấm dứt; decoder không cần khôi phục để đọc frame tiếp.

### 9.2. `failFast=false`

- Decoder tiếp tục discard phần còn lại của frame oversized.
- Lỗi được phát sau khi frame vi phạm đã bị discard hoàn tất.
- Điều này có thể hữu ích khi protocol và chính sách ứng dụng muốn resynchronize, nhưng client có thể giữ kết nối bận lâu bằng cách gửi phần còn lại rất chậm.

**Không dùng `failFast=false` như một cách chống DoS.** Nó có thể trì hoãn việc báo lỗi cho tới khi decoder nhận hết lượng byte oversized. Cần timeout, rate limit và chính sách đóng phù hợp.

### 9.3. Đóng hay giữ kết nối sau TooLongFrameException?

Chính sách an toàn thường là **đóng Channel** khi peer gửi frame vượt giới hạn. Có thể giữ kết nối nếu protocol quy định rõ hành vi phục hồi, decoder đã discard đúng frame, và test chứng minh frame kế tiếp được parse đúng. Tuy nhiên, tiếp tục sau lỗi size thường cho client cơ hội tiêu tốn băng thông/CPU bằng payload lớn.

Ví dụ error policy đơn giản:

```java
@Override
public void exceptionCaught(
        ChannelHandlerContext ctx, Throwable cause) {
    if (cause instanceof TooLongFrameException) {
        // Vi phạm giới hạn frame: kết thúc kết nối.
        ctx.close();
        return;
    }

    ctx.close();
}
```

Trong hệ thống thực tế, có thể phân loại exception và log metadata, nhưng không gửi stack trace hoặc payload không tin cậy về client.

## 10. Length field không thay thế validation của protocol

Decoder biết cách tính kích thước frame; nó không biết nội dung frame có hợp lệ hay không. Sau khi framing, ứng dụng vẫn có thể cần xác minh:

1. **Magic/preamble:** frame có đúng marker mở đầu không?
2. **Version:** version protocol có được hỗ trợ không?
3. **Flags/reserved bits:** các bit dành riêng có phải bằng 0 theo spec?
4. **Message type:** mã loại message có hợp lệ không?
5. **Payload schema:** protobuf/JSON/custom fields có hợp lệ không?
6. **Checksum/MAC:** dữ liệu có bị hỏng hoặc giả mạo không?
7. **Authorization:** client có quyền thực hiện operation không?

Nếu header chứa magic trước length, `LengthFieldBasedFrameDecoder` có thể dùng offset để đọc length nhưng **không tự kiểm tra magic**. Thêm một decoder/handler riêng để xác minh. Nếu phải xác minh magic trước khi tin trường length, custom decoder có thể phù hợp hơn để kiểm tra prefix trước khi chấp nhận kích thước.

### 10.1. Độ dài âm, overflow và dữ liệu không hợp lệ

Một length field không được diễn giải thành frame length hợp lệ có thể là malformed input. Decoder kiểm tra các điều kiện như giá trị length âm hoặc vượt giới hạn; ứng dụng không nên tự cộng length bằng `int` mà bỏ qua overflow.

Trong custom decoder, dùng phép tính có kiểm soát:

```java
long total = (long) lengthValue
    + lengthAdjustment
    + lengthFieldEndOffset;

if (total < lengthFieldEndOffset
        || total > MAX_FRAME_LENGTH) {
    throw new CorruptedFrameException("Invalid frame length");
}
```

Đây là **mẫu cho custom decoder**, không cần lặp lại phép tính nếu đang dùng `LengthFieldBasedFrameDecoder`. Ép sang `long` trước khi cộng giúp tránh overflow `int` trong code tự viết. Cần kiểm tra length field đủ byte trước khi đọc và không allocate theo giá trị chưa validate.

### 10.2. Không tin length field từ client

Một client độc hại có thể gửi:

- Length bằng 0 dù protocol yêu cầu payload tối thiểu.
- Length âm hoặc pattern bit cao bất thường.
- Length rất lớn để ép server chờ.
- Length nhỏ hơn header/trailer mà protocol yêu cầu.
- Length hợp lệ nhưng payload không bao giờ hoàn tất.
- Nhiều frame nhỏ liên tục để vượt quota tổng.

`maxFrameLength` chỉ giới hạn **một frame**. Cần giới hạn thêm tổng bytes inflight, số request, tốc độ request, thời gian nhận frame và số kết nối.

## 11. Khi nào cần custom decoder thay vì LengthFieldBasedFrameDecoder?

`LengthFieldBasedFrameDecoder` phù hợp khi:

- Trường length nằm tại offset cố định tính từ đầu frame.
- Độ dài trường thuộc nhóm được hỗ trợ.
- Kích thước frame có thể tính bằng công thức tuyến tính.
- Không cần kiểm tra nội dung prefix trước khi đọc length.
- Quy tắc strip là bỏ một số byte liên tiếp ở đầu frame.

Hãy cân nhắc `ByteToMessageDecoder` tùy biến nếu:

- Magic/version phải được xác minh **trước** khi tin length.
- Length mã hóa kiểu varint hoặc nằm ở vị trí phụ thuộc field khác.
- Frame có nhiều length field và kích thước cần tính theo quy tắc phức tạp.
- Phải xác thực checksum trước khi phát message.
- Cần giải mã nén hoặc mã hóa có state riêng.
- Cần resynchronization theo marker sau dữ liệu hỏng.
- Cần bỏ một trường ở giữa frame nhưng vẫn giữ prefix và suffix.
- Length phụ thuộc một field khác hoặc thuật toán không biểu diễn được bằng một `lengthAdjustment`.

### 11.1. Khung custom decoder tối giản

Ví dụ dưới đây chỉ minh họa việc chờ header 4 byte rồi đọc payload length; production phải bổ sung kiểm tra giới hạn, overflow, exception và chính sách malformed input:

```java
public final class SimpleLengthDecoder extends ByteToMessageDecoder {
    private static final int HEADER_BYTES = 4;
    private static final int MAX_PAYLOAD = 64 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {
        if (in.readableBytes() < HEADER_BYTES) {
            return; // Chờ đủ header.
        }

        in.markReaderIndex();
        long length = in.readUnsignedInt();

        if (length > MAX_PAYLOAD) {
            throw new TooLongFrameException(
                "Payload too large: " + length);
        }

        if (in.readableBytes() < length) {
            in.resetReaderIndex(); // Chưa đủ body; đọc lại header lần sau.
            return;
        }

        out.add(in.readRetainedSlice((int) length));
    }
}
```

Các import cần có gồm `ByteBuf`, `ByteToMessageDecoder`, `ChannelHandlerContext`, `TooLongFrameException` và `List`. `readRetainedSlice` tạo một frame view có reference ownership riêng; downstream phải release frame theo hợp đồng. Không gọi thêm `release()` cho cùng reference sau khi đã chuyển vào `out`.

Đoạn code trên minh họa nguyên tắc, không thay thế decoder production: nó không xác minh zero length, magic/version, checksum, tổng quota, deadline hoặc các trường hợp EOF giữa frame. Trong decoder thật, cần kiểm tra mọi trạng thái và viết test cho fragment/oversized/truncated frames.

## 12. LengthFieldPrepender ở chiều outbound

Nếu inbound dùng `LengthFieldBasedFrameDecoder` thì chiều outbound thường cần encoder thêm length prefix. `LengthFieldPrepender` làm nhiệm vụ này cho các quy ước đơn giản.

Ví dụ:

```java
pipeline.addLast("lengthOut", new LengthFieldPrepender(4));
pipeline.addLast("stringOut",
    new StringEncoder(StandardCharsets.UTF_8));
pipeline.addLast("business", new CommandHandler());
```

Khi business gọi `ctx.writeAndFlush("PONG")`, outbound traversal đi ngược:

```text
CommandHandler
   ↓
StringEncoder: String → ByteBuf payload
   ↓
LengthFieldPrepender: prepend 4-byte payload length
   ↓
Transport
```

Vì vậy, `LengthFieldPrepender` phải nhận được kiểu message mà nó hỗ trợ, thường là `ByteBuf` sau khi `StringEncoder` đã chuyển đổi. Thứ tự pipeline khai báo phải được hiểu cùng với hướng outbound.

### 12.1. Đừng nhầm length của payload với length của frame

`new LengthFieldPrepender(4)` mặc định tạo prefix từ độ dài message được ghi. Khi kết hợp với decoder phía peer cho format `[length:4][payload]`, `lengthAdjustment=0` và `initialBytesToStrip=4`, hai chiều khớp nhau.

Nếu protocol yêu cầu length bao gồm chính length field hoặc bao gồm trailer, hãy cấu hình overload phù hợp của `LengthFieldPrepender` hoặc viết encoder riêng. **Không giả định mọi protocol dùng cùng semantics**.

### 12.2. Outbound frame cũng phải có giới hạn

Một encoder có thể prepend length đúng nhưng không tự bảo đảm response nhỏ hơn giới hạn của peer. Business handler cần kiểm soát kích thước response, tránh tạo một `ByteBuf` rất lớn rồi mới phát hiện không thể ghi. Kết hợp response size cap, write-buffer watermarks và backpressure.

## 13. UDP và ranh giới datagram

UDP khác TCP: mỗi lần nhận datagram cung cấp một packet có ranh giới riêng. Netty thường đưa message dưới dạng `DatagramPacket`. Vì vậy, không dùng `LengthFieldBasedFrameDecoder` trên UDP pipeline như thể datagram là một luồng byte TCP.

Tuy nhiên, ứng dụng vẫn có thể dùng **length field bên trong payload UDP** để xác thực cấu trúc message hoặc tương thích protocol chung. Khi đó, decoder phải xử lý một datagram hoàn chỉnh và kiểm tra rằng length field khớp chính xác số byte còn lại; không được chờ thêm datagram khác để hoàn thành frame.

| Đặc điểm | TCP | UDP |
| --- | --- | --- |
| Ranh giới message ở transport | Không có; byte stream | Có; từng datagram |
| LengthFieldBasedFrameDecoder | Phù hợp để tách frame từ stream | Không dùng như stream cumulator mặc định |
| Message bị chia | Có thể qua nhiều lần read | Một datagram không tự ghép thành message khác ở tầng UDP |
| Message quá lớn | Có thể làm cumulation/connection giữ lâu | Có giới hạn datagram/IP path và nguy cơ fragmentation ở IP |
| Thứ tự/độ tin cậy | TCP cung cấp byte stream có thứ tự | UDP không bảo đảm delivery/order |

Nếu protocol chạy trên cả TCP và UDP, hãy định nghĩa rõ cùng một wire format có length field nhưng triển khai **transport-specific framing** cho mỗi loại.

## 14. Backpressure và memory khi frame chưa hoàn tất

Một length field có thể báo payload 1 MiB. Decoder phải giữ những byte đã nhận cho đến khi đủ frame hoặc Channel đóng/lỗi. Một client có thể gửi header trước rồi mỗi vài giây gửi thêm một byte để giữ cumulation sống lâu.

Biện pháp bảo vệ:

- Giới hạn `maxFrameLength`.
- Giới hạn thời gian hoàn thành frame (deadline), không chỉ read-idle timeout.
- Giới hạn tổng bytes đang tích lũy và số request inflight theo Channel.
- Dùng `setAutoRead(false)` có điều phối khi downstream quá tải; bật lại khi có capacity.
- Dùng `isWritable()` và write watermarks cho outbound.
- Đóng kết nối khi frame malformed/oversized theo policy.
- Tránh giữ retained slice nhỏ từ cumulation lớn trong business task lâu hơn cần thiết.

**Một frame hợp lệ về kích thước vẫn có thể gây DoS qua thời gian gửi chậm.** Giới hạn size và giới hạn thời gian là hai lớp khác nhau.

## 15. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` giúp test decoder không cần mở TCP socket. Nên kiểm tra ít nhất bốn hành vi: frame bị chia nhỏ, nhiều frame liền nhau, length không hợp lệ và frame vượt giới hạn.

### 15.1. Test frame bị chia nhỏ

Với format `[4-byte payload length][payload]`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.nio.charset.StandardCharsets;

EmbeddedChannel ch = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(
        1024, 0, 4, 0, 4)
);

try {
    // Chỉ có 2 byte đầu header: chưa phát frame.
    ch.writeInbound(Unpooled.wrappedBuffer(
        new byte[] {0, 0}));

    if (ch.readInbound() != null) {
        throw new AssertionError("Frame emitted too early");
    }

    // Phần còn lại header và 2/5 byte payload.
    ch.writeInbound(Unpooled.wrappedBuffer(
        new byte[] {0, 5, 'H', 'E'}));

    if (ch.readInbound() != null) {
        throw new AssertionError("Incomplete payload emitted");
    }

    // Hoàn tất payload.
    ch.writeInbound(Unpooled.wrappedBuffer(
        new byte[] {'L', 'L', 'O'}));

    ByteBuf frame = ch.readInbound();
    if (frame == null) {
        throw new AssertionError("Missing complete frame");
    }
    try {
        String actual = frame.toString(StandardCharsets.UTF_8);
        if (!"HELLO".equals(actual)) {
            throw new AssertionError("Wrong frame: " + actual);
        }
    } finally {
        frame.release();
    }
} finally {
    ch.finishAndReleaseAll();
}
```

Test thể hiện decoder không phát message khi mới nhận một phần header/body. Khi frame hoàn chỉnh, test sở hữu buffer trả về bởi `readInbound()` và phải release sau khi kiểm tra.

### 15.2. Test nhiều frame trong cùng một buffer

Tạo một buffer chứa hai frame liên tiếp:

```java
ByteBuf combined = Unpooled.buffer();
combined.writeInt(2).writeBytes(new byte[] {'H', 'I'});
combined.writeInt(3).writeBytes(new byte[] {'B', 'Y', 'E'});

EmbeddedChannel ch = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4)
);

try {
    ch.writeInbound(combined);

    ByteBuf first = ch.readInbound();
    ByteBuf second = ch.readInbound();
    try {
        if (!"HI".equals(first.toString(StandardCharsets.UTF_8))) {
            throw new AssertionError("Bad first frame");
        }
        if (!"BYE".equals(second.toString(StandardCharsets.UTF_8))) {
            throw new AssertionError("Bad second frame");
        }
    } finally {
        if (first != null) first.release();
        if (second != null) second.release();
    }
} finally {
    ch.finishAndReleaseAll();
}
```

Trong code production, thêm null-check/exception handling cho cả hai frame trước khi đọc; ví dụ trên giả định hai frame đều hợp lệ. Khi `writeInbound` thành công, quyền sở hữu input được pipeline tiếp nhận theo API; không release lại `combined` ở caller sau khi đã bàn giao.

### 15.3. Test frame quá dài

Cấu hình `maxFrameLength` nhỏ, gửi header khai báo payload lớn hơn giới hạn và xác nhận decoder phát `TooLongFrameException` theo chế độ `failFast` đã chọn.

Các chi tiết exception có thể được `EmbeddedChannel` ném lại từ `writeInbound`, hoặc lưu lại rồi phát ra khi chạy task/kiểm tra exception tùy đường xử lý và phiên bản. Vì thế, test nên kiểm tra **cause chain/loại lỗi** theo harness cụ thể, không dựa vào một dòng output console cố định.

### 15.4. Ma trận test framing

| Test | Input | Kết quả cần xác minh |
| --- | --- | --- |
| Header chia nhỏ | 2 byte rồi 2 byte còn lại | Không phát frame trước khi đủ header |
| Body chia nhỏ | Header đầy đủ, body chưa đủ | Decoder giữ cumulation, chưa phát |
| Nhiều frame | Hai frame trong một inbound buffer | Phát đúng hai message theo thứ tự |
| Length bằng 0 | Header khai báo zero payload | Chấp nhận hay từ chối theo protocol |
| Length vượt max | Header khai báo quá lớn | `TooLongFrameException`, policy đóng/giữ đúng |
| Strip header | `initialBytesToStrip=4` | Downstream chỉ nhận payload |
| Giữ header | `initialBytesToStrip=0` | Downstream nhận toàn bộ frame |
| Adjustment âm | Length đã tính cả field | Tổng frame tính đúng, không cắt cụt |
| Trailer | Length chỉ payload + CRC | Decoder chờ cả trailer theo adjustment |
| Little-endian | Byte pattern little-endian | Đọc đúng length theo `ByteOrder` |
| EOF giữa frame | Client đóng khi body còn thiếu | Không coi frame dở dang là request hợp lệ |
| Slow sender | Gửi nhỏ giọt sau header | Deadline/read timeout giải phóng cumulation |
| Reference count | Frame được downstream consume | Buffer release đúng một lần |

`EmbeddedChannel` phù hợp kiểm thử decoder logic và ownership. Để xác minh TCP segmentation, timeout thực, kernel socket buffers và slow sender, cần thêm integration test với socket loopback.

## 16. Những lỗi thường gặp khi cấu hình

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Nghĩ length field luôn đếm payload | Tổng frame bị tính sai | Đọc protocol spec, áp công thức |
| Quên cộng `lengthFieldEndOffset` | Decoder chờ thiếu hoặc thừa byte | Tính `offset + fieldLength` |
| Dùng `lengthAdjustment=-4` cho mọi field 4 byte | Sai khi length chỉ đếm payload hoặc có trailer | Chỉ trừ khi length đã bao gồm 4 byte đó |
| Đặt `maxFrameLength` bằng payload max | Frame hợp lệ bị từ chối vì còn header/trailer | Đặt max theo tổng frame |
| Nghĩ `initialBytesToStrip` tham gia frameLength | Strip sai hoặc parse sai | Tách bước tính frame và bước bỏ prefix |
| Dùng little-endian một phía, big-endian phía kia | Length thành số rất lớn/nhỏ | Wire protocol phải quy định byte order |
| Nghĩ một TCP read là một frame | Message bị cắt/ghép sai | Dùng framing decoder |
| Dùng `channelReadComplete()` làm dấu kết thúc frame | Xử lý sớm khi frame chưa đủ | Đợi decoder phát frame |
| Đặt decoder sau business handler | Business nhận byte chưa framing | Đặt decoder trước handler cần message |
| Đặt outbound encoder sai thứ tự | Write không được encode/prepend đúng | Tính outbound traversal từ context về head |
| `failFast=false` được hiểu là không báo lỗi | Lỗi bị trì hoãn đến khi discard xong | Hiểu đúng timing và đặt timeout |
| Tin `maxFrameLength` là tổng memory limit | Nhiều frame/Channel vẫn có thể vượt memory | Thêm aggregate inflight quota |
| Chờ frame lớn vô hạn | Slowloris giữ cumulation | Deadline tổng và read-idle policy |
| Dùng length decoder cho UDP như TCP | Ghép sai ranh giới datagram | Xử lý datagram theo packet boundary |
| Chỉ test client/server cùng một codec | Hai bên có thể cùng mắc một lỗi | Test byte pattern độc lập và golden frames |
| Không release frame ByteBuf trong test | Leak test buffers | Release mọi message test đã lấy ra |

## 17. Bài tập thực hành

**Bài 1 — Tính tham số cơ bản.** Giao thức `[length:2][payload:N]`, length chỉ đếm payload. Hãy chọn offset, field length, adjustment, strip và max frame nếu payload tối đa 8 KiB. Tính frameLength với N = 100.

**Bài 2 — Length bao gồm header.** Giao thức `[length:4][payload]`, giá trị length bao gồm cả 4 byte trường length. Tính adjustment và giải thích vì sao không dùng 0.

**Bài 3 — Magic và trailer.** Giao thức `[magic:2][version:1][length:4][payload:N][CRC:4]`, length chỉ đếm payload. Tính offset, end offset, adjustment và strip nếu handler sau cần version + payload + CRC nhưng không cần magic/length. Chú ý strip là một vùng liên tục ở đầu frame.

**Bài 4 — Little-endian.** Tạo golden bytes cho payload 5 byte. Test decoder với big-endian và little-endian; ghi nhận sự khác nhau của giá trị length.

**Bài 5 — Frame fragmentation.** Dùng EmbeddedChannel gửi header từng byte, body từng phần. Xác nhận không có message phát ra cho tới khi frame hoàn chỉnh.

**Bài 6 — Coalesced frames.** Gửi 100 frame nối tiếp trong một ByteBuf. Xác nhận decoder phát đủ 100 message, đúng thứ tự và không gộp thành một message.

**Bài 7 — failFast.** Thử cùng một oversized frame với `failFast=true` và `false`. Ghi thời điểm exception được phát và thời điểm discard hoàn tất. Giải thích vì sao `failFast` không quyết định trực tiếp việc đóng Channel.

**Bài 8 — Trường length độc hại.** Gửi length cực lớn nhưng không gửi body. Thêm max frame, deadline tổng, quota connection và đo lượng cumulation bị giữ.

**Bài 9 — Outbound symmetry.** Dùng `LengthFieldPrepender(4)` và `StringEncoder`, xác nhận byte wire đúng `[4-byte payload length][UTF-8 payload]`. Đảo thứ tự handler và giải thích outbound traversal.

**Bài 10 — Custom decoder.** Viết decoder có magic/version validation trước length. Khi magic sai, phát `CorruptedFrameException`; khi frame thiếu, chờ; khi length vượt giới hạn, đóng theo policy.

**Bài 11 — EOF giữa frame.** Client gửi đủ header và một nửa payload rồi đóng. Xác định ứng dụng phải cleanup cumulation và request state thế nào; không xử lý phần dở dang như frame hợp lệ.

**Bài 12 — UDP.** Nhận một `DatagramPacket` chứa length field. Kiểm tra length khai báo khớp chính xác payload còn lại của datagram, không chờ datagram kế tiếp để hoàn tất frame.

### Câu hỏi tự kiểm tra

1. Vì sao TCP cần framing dù mỗi lần sender gọi `write()` đã có một message?
2. Công thức `frameLength` của `LengthFieldBasedFrameDecoder` là gì?
3. `lengthFieldEndOffset` được tính từ hai tham số nào?
4. Khi length chỉ đếm payload, adjustment thường bằng bao nhiêu?
5. Khi length đã bao gồm chính length field, vì sao adjustment thường âm?
6. `initialBytesToStrip` ảnh hưởng tới frameLength hay nội dung output?
7. `maxFrameLength` có bao gồm header và trailer không?
8. `failFast=true` khác `false` ở thời điểm nào?
9. Decoder có làm mất ranh giới frame nếu TCP chia header qua nhiều lần read không?
10. Vì sao `channelReadComplete()` không phải frame boundary?
11. Khi nào cần custom decoder thay vì `LengthFieldBasedFrameDecoder`?
12. `LengthFieldPrepender` phải được đặt thế nào so với encoder và business handler?
13. Vì sao max frame không thay thế aggregate memory quota?
14. Tại sao slow sender vẫn có thể giữ cumulation dù length hợp lệ?
15. Vì sao không dùng stream framing decoder như TCP cho UDP datagram?
16. Ai chịu trách nhiệm release ByteBuf frame được phát ra và downstream consume?
17. Test `EmbeddedChannel` chứng minh được gì và không chứng minh được gì?

**Kết luận:** `LengthFieldBasedFrameDecoder` giúp biến TCP byte stream thành những frame hoàn chỉnh bằng cách đọc length field và áp dụng công thức `frameLength = lengthFieldValue + lengthAdjustment + lengthFieldEndOffset`. Để cấu hình đúng, phải hiểu length đếm vùng nào, header/trailer nằm ở đâu, byte order và phần header muốn strip. Để vận hành an toàn, luôn đặt `maxFrameLength`, deadline, quota inflight, backpressure và ownership của ByteBuf; framing đúng là nền tảng của codec, nhưng chưa thay thế validation và bảo vệ tài nguyên ở tầng ứng dụng.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html)
- [Netty 4.1 API — LengthFieldPrepender](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldPrepender.html)
- [Netty 4.1 API — ByteToMessageDecoder](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html)
- [Netty 4.1 API — TooLongFrameException](https://netty.io/4.1/api/io/netty/handler/codec/TooLongFrameException.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [Java SE 21 — DataInputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/DataInputStream.html)
- [Java SE 21 — DataOutputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/DataOutputStream.html)
