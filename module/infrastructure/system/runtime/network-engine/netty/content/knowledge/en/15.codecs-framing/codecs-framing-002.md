# ByteToMessageDecoder và tích lũy dữ liệu chưa đủ

> **Chương:** Codec và định khung  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec, TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Một TCP client gửi thông điệp `PING` dài bốn byte. Ở phía server, ứng dụng không có bảo đảm rằng bốn byte ấy sẽ xuất hiện cùng lúc trong một lần gọi `channelRead`. Có thể kernel/transport đưa tới `PI` trước, rồi `NG` sau; hoặc nhiều thông điệp khác nhau xuất hiện trong cùng một khối dữ liệu. Nếu handler cố giải mã lệnh khi **chưa đủ byte**, nó sẽ tạo request sai, làm lệch framing hoặc đánh mất phần dữ liệu còn thiếu.

Trong Netty, `ByteToMessageDecoder` là lớp nền dành cho việc **biến một luồng các ByteBuf inbound thành các message hoàn chỉnh**, bằng cách **tích lũy dữ liệu chưa đủ** qua nhiều lần nhận. Đây là một điểm nối quan trọng giữa TCP byte stream và application protocol: phần còn thiếu được giữ lại trong *cumulation buffer*; khi dữ liệu mới tới, phương thức `decode(...)` được thử tiếp; chỉ frame đủ dữ liệu mới được đưa vào `out` và chuyển xuống các handler sau.

Điều khó không chỉ là “nối hai ByteBuf”: phải giữ đúng `readerIndex`, tránh đọc quá số byte khả dụng, giới hạn kích thước frame để chống cạn bộ nhớ, và quản lý `refCnt` của ByteBuf được phát ra. Bài học trình bày cơ chế, ví dụ Netty 4.x, kiểm thử `EmbeddedChannel` và những trường hợp dễ lỗi trong thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao TCP không giữ ranh giới message và khi nào cần framing decoder.
2. Mô tả vai trò của `ByteToMessageDecoder`, `decode(ctx,in,out)` và *cumulation*.
3. Phân biệt **chưa đủ header**, **đủ header nhưng thiếu payload**, **đủ một frame**, **nhiều frame nối nhau**.
4. Viết decoder length-prefix an toàn, không làm thay đổi `readerIndex` khi frame chưa đủ.
5. Sử dụng `getInt`, `markReaderIndex/resetReaderIndex`, `skipBytes` và `readRetainedSlice` đúng hoàn cảnh.
6. Hiểu quan hệ giữa buffer tích lũy của decoder và reference counting của các frame đã phát.
7. Tránh tạo message mà không tiêu thụ byte, vòng lặp decode không tiến triển và lỗi truy cập vượt phạm vi.
8. Chọn giữa decoder tự viết và `LengthFieldBasedFrameDecoder`, `LineBasedFrameDecoder`, `DelimiterBasedFrameDecoder`.
9. Giới hạn frame, kết nối và thời gian chờ để hạn chế memory retention, slow client và backpressure.
10. Kiểm thử mảnh header/payload, nhiều frame cùng buffer, length không hợp lệ và phản hồi qua pipeline hai chiều.
11. Hiểu ảnh hưởng của `AUTO_READ`, TLS, UDP và chuyển xử lý sang executor khác đối với cumulation.

## 2. TCP là luồng byte, không phải hàng đợi message

Giả sử giao thức quy định mỗi thông điệp bắt đầu bằng số byte payload. Client gửi liên tiếp hai frame:

```text
Frame 1: [00 00 00 04] [50 49 4E 47]          = length 4, "PING"
Frame 2: [00 00 00 05] [48 45 4C 4C 4F]       = length 5, "HELLO"
```

TCP giữ thứ tự bytes nhưng không giữ nguyên “lần write” của phía gửi. Server có thể nhận:

| Lần Netty đọc bytes | Nội dung có thể đến | Decoder cần làm |
| --- | --- | --- |
| Lần 1 | `00 00` | Giữ lại vì header 4 byte chưa đủ |
| Lần 2 | `00 04 50 49` | Biết length=4, nhưng payload mới có 2 byte |
| Lần 3 | `4E 47 00 00 00 05 48` | Hoàn tất PING; giữ phần đầu của frame tiếp |
| Lần 4 | `45 4C 4C 4F` | Hoàn tất HELLO |
| Một lần khác | Toàn bộ hai frame | Phát cả hai message |

```mermaid
flowchart TB
    R1["TCP inbound: mảnh 1"] --> C["Cumulation ByteBuf"]
    R2["TCP inbound: mảnh 2"] --> C
    R3["TCP inbound: mảnh 3"] --> C
    C --> D{"Đủ header và payload?"}
    D -->|Chưa| W["Giữ phần chưa đủ; chờ bytes mới"]
    D -->|Đủ| F["Phát một frame ByteBuf vào out"]
    F --> N{"Còn bytes đủ tạo frame nữa?"}
    N -->|Có| D
    N -->|Không| W
```

**Một lần `channelRead` không tương ứng với một frame.** Một đợt I/O có thể gồm nhiều `ByteBuf`; một `ByteBuf` có thể chứa nhiều frame; một frame có thể kéo dài qua nhiều lần đọc. Decoder phải dựa trên **độ dài và cú pháp wire format**, không dựa vào số lần callback.

Nếu là giao thức theo dòng, `\n` có thể đánh dấu kết thúc frame. Nếu là binary protocol, có thể dùng length-prefix. Với giao thức phức tạp có nhiều pha, decoder có thể lưu state và chuyển trạng thái; nhưng vẫn phải xử lý tốt dữ liệu đến từng mảnh.

## 3. `ByteToMessageDecoder` đảm nhận điều gì?

`ByteToMessageDecoder` là một `ChannelInboundHandler` của Netty 4.x, được dùng bằng cách kế thừa và override:

```java
@Override
protected void decode(ChannelHandlerContext ctx,
                      ByteBuf in,
                      List<Object> out) throws Exception {
    // Chỉ đọc đủ bytes để xác định message hoàn chỉnh.
    // Thêm message hoàn chỉnh vào out.
}
```

Các vai trò quan trọng:

- **Nhận byte inbound:** transport hoặc handler trước đưa `ByteBuf` vào decoder qua pipeline.
- **Tích lũy:** decoder kết hợp dữ liệu chưa xử lý với bytes mới khi cần; phần còn thiếu có thể tồn tại qua nhiều lần `channelRead`.
- **Gọi `decode` khi có dữ liệu:** code của bạn quyết định có đủ frame hay chưa. Khi đủ, nó tiêu thụ chính xác số bytes của frame đó.
- **Phát message:** object được thêm vào `out` sẽ được chuyển tới inbound handler tiếp theo theo hợp đồng decoder.
- **Quản lý cumulation:** lớp nền theo dõi vùng bytes chưa tiêu thụ và giải phóng các buffer nội bộ khi thích hợp.

**Bạn không cần tự xây `ByteArrayOutputStream`, mảng nối bytes hay một queue byte thứ hai chỉ để làm framing**. Lớp nền đã hỗ trợ cumulation; thứ bạn phải viết là **quy tắc nhận diện và tiêu thụ frame**.

### Cú pháp không đồng nghĩa ngữ nghĩa nghiệp vụ

Framing decoder thường chỉ trả về `ByteBuf` chứa payload hoàn chỉnh. Một `StringDecoder`, Protobuf decoder hoặc codec khác có thể chuyển frame thành `String`/DTO. Business handler chỉ nên nhìn request hoàn chỉnh, không cần biết TCP đã chia payload thành bao nhiêu mảnh.

```text
TCP bytes → ByteToMessageDecoder → framed ByteBuf
          → protocol decoder     → Request
          → business handler     → Response
          → protocol/frame encoders → TCP bytes
```

Các tầng vẫn chạy trên EventLoop nếu không cấu hình executor riêng; chia pipeline thành nhiều handler **không tự tạo thêm thread**.

## 4. Cumulation: vùng nhớ chứa phần bytes chưa xử lý

Cumulation là dữ liệu inbound **chưa được decoder tiêu thụ hoàn toàn**. Nó có thể chứa:

1. Một header mới có 1–3 byte;
2. Header đầy đủ nhưng payload chưa đủ;
3. Một frame đầy đủ và một phần frame kế tiếp;
4. Nhiều frame liên tục.

Mỗi khi bytes mới tới, `ByteToMessageDecoder` đưa chúng vào luồng xử lý với dữ liệu còn tồn. `decode(...)` được cung cấp một `ByteBuf` biểu diễn bytes đang khả dụng; **không được giả định nó là chính instance `ByteBuf` transport vừa phát**. Lớp nền có thể gộp, copy, compose hoặc compact dữ liệu theo cấu hình và trạng thái bộ đệm.

### Khi chưa đủ bytes, làm gì?

Với thiết kế đơn giản nhất: **không tiêu thụ bất kỳ byte nào thuộc frame chưa hoàn chỉnh**, không thêm message vào `out` và `return`.

```java
if (in.readableBytes() < HEADER_SIZE) {
    return; // Thiếu header, decoder giữ lại bytes.
}

int bodyLength = in.getInt(in.readerIndex());
// ... kiểm tra bodyLength ...
if (in.readableBytes() < HEADER_SIZE + bodyLength) {
    return; // Đã biết length, nhưng còn thiếu payload.
}
```

`getInt(index)` đọc bằng **chỉ số tuyệt đối**, không làm thay đổi `readerIndex`. Vì vậy lần gọi `decode` sau vẫn nhìn thấy đầy đủ header và payload đã chờ từ trước.

Nếu bạn gọi `readInt()` trước khi kiểm tra payload, nó sẽ tăng `readerIndex` qua header. Khi payload chưa đủ mà đơn giản `return`, lần gọi sau sẽ **mất vị trí header ban đầu**. Có thể sửa bằng `markReaderIndex/resetReaderIndex` hoặc duy trì state riêng đúng cách; hai chiến lược nằm ở mục 7.

### Cumulation không phải queue vô hạn an toàn

Nếu một client gửi header chỉ ra payload rất lớn, hoặc giữ frame dang dở rất lâu, decoder có thể phải giữ nhiều bytes. Cần áp dụng:

- **Max frame length** ngay khi có đủ header.
- Timeout/idle policy khi peer gửi header/payload chậm.
- Giới hạn kết nối, rate và tổng bộ nhớ.
- Không tích lũy vô hạn “chờ thêm dữ liệu” khi protocol đã rõ là không hợp lệ.

## 5. Hợp đồng quan trọng của `decode(...)`

Một decoder đúng thường tuân thủ:

| Tình huống | `readerIndex` | `out` | Kết quả |
| --- | --- | --- | --- |
| Chưa đủ header | Không thay đổi | Không thêm | Chờ inbound mới |
| Header đủ, payload thiếu | Không thay đổi, hoặc phục hồi đúng vị trí | Không thêm | Chờ inbound mới |
| Frame hoàn chỉnh | Tăng qua **đúng header + body** | Thêm frame/DTO hoàn chỉnh | Có message chuyển xuống handler sau |
| Còn frame hoàn chỉnh khác | Tiếp tục tiêu thụ trong decode loop | Thêm message tiếp | Không bỏ frame |
| Length sai / vượt giới hạn | Quyết định lỗi ngay, không đợi body khổng lồ | Không phát frame lỗi | Exception/chính sách đóng |
| Kết nối đóng giữa frame | Xử lý theo `decodeLast`/lifecycle và protocol | Không tạo frame giả | Phát hiện hoặc xử lý truncated frame |

**Không được phát một message từ `out` mà không tiêu thụ input trong một vòng decode có tiến triển.** `ByteToMessageDecoder` có cơ chế phát hiện một số vi phạm, vì code không tiến triển có thể làm loop bất tận hoặc tạo bản sao message lặp lại.

Ví dụ nguy hiểm:

```java
@Override
protected void decode(ChannelHandlerContext ctx,
                      ByteBuf in,
                      List<Object> out) {
    if (in.readableBytes() >= 4) {
        // Sai: thêm output mà không tăng readerIndex,
        // cùng một frame có thể bị phát lặp.
        out.add(in.copy(0, 4));
    }
}
```

Dù có copy, quy tắc decode vẫn sai. Một frame được phát phải tương ứng với bytes đã thực sự được **tiêu thụ** khỏi vùng tích lũy, hoặc với state machine đã tiến triển hợp lệ.

### Phát nhiều frame trong một lần đọc

`ByteToMessageDecoder` có cơ chế gọi decoder nhiều lần khi input còn đủ để tiếp tục. Thường chỉ cần decode **tối đa một frame mỗi lượt `decode(...)`** và để lớp nền gọi tiếp cho frame sau.

Không cần tự tạo `while(true)` bất tận trong `decode` để lấy mọi frame; nếu tự viết loop, phải bảo đảm từng vòng tiến triển, xử lý điều kiện thiếu bytes và không trộn ownership của nhiều output.

## 6. Thiết kế giao thức length-prefix để thực hành

Ta định nghĩa một TCP protocol đơn giản:

```text
+---------------------------+-------------------------------+
| 4-byte signed int (BE)    | payload (length bytes)        |
+---------------------------+-------------------------------+
          length                      body
```

Quy tắc:

- Header dài **4 bytes**, thứ tự byte big-endian.
- Trường `length` chỉ số bytes của payload, **không bao gồm header**.
- Chấp nhận payload có length từ **1 đến 8192 bytes**.
- Length bằng 0, âm hoặc lớn hơn 8192 là **lỗi framing**: đóng kết nối trong ví dụ.
- Payload là UTF-8 chứa lệnh, như `PING` hoặc `HELLO`.
- Server phản hồi `PONG` cho `PING`; với lệnh khác trả `ACK:<lệnh>`.
- Response được mã hóa UTF-8 và gắn lại prefix 4 bytes cùng quy tắc.

Ví dụ:

```text
[00 00 00 04] [50 49 4E 47]
      4           P I N G

[00 00 00 05] [48 45 4C 4C 4F]
      5            H E L L O
```

### Vì sao giới hạn 8192 bytes phải áp dụng sớm?

Khi header đã đủ bốn byte, decoder biết length; nó cần từ chối giá trị vượt giới hạn **trước khi tích lũy toàn bộ body**. Không đợi client gửi xong một payload 1 GiB rồi mới báo frame quá dài.

Giá trị trên là ví dụ đào tạo. Production phải tính theo message lớn nhất hợp lệ, số connection, memory budget, timeout và đặc điểm transport.

## 7. Hai cách tránh mất header khi payload chưa đủ

### Cách A — Kiểm tra bằng getter tuyệt đối trước khi tăng index

Đây là phương án ưu tiên cho ví dụ:

```java
if (in.readableBytes() < 4) {
    return;
}

int length = in.getInt(in.readerIndex());
if (length <= 0 || length > 8192) {
    throw new CorruptedFrameException("Invalid length");
}

if (in.readableBytes() < 4 + length) {
    return;
}

in.skipBytes(4);
out.add(in.readRetainedSlice(length));
```

Điều xảy ra:

- Chưa đủ header hoặc body: **không đổi `readerIndex`**.
- Đủ frame: bỏ 4 byte header bằng `skipBytes(4)`, phát body bằng `readRetainedSlice(length)`.
- Sau khi phát frame, `readerIndex` tiến đúng `4 + length` bytes.
- Nếu input còn frame thứ hai, decoder loop có thể xử lý tiếp.

**Không phải** cách triển khai này “copy” toàn bộ body: `readRetainedSlice` tạo view giữ reference của dữ liệu hiện có. Nó giúp output có reference tồn tại sau khi decoder tiếp tục quản lý/release cumulation.

### Cách B — `markReaderIndex()` rồi `resetReaderIndex()`

Một số parser dễ đọc hơn nếu tạm đọc header:

```java
if (in.readableBytes() < 4) {
    return;
}

in.markReaderIndex();
int length = in.readInt();

if (length <= 0 || length > 8192) {
    throw new CorruptedFrameException("Invalid length");
}

if (in.readableBytes() < length) {
    in.resetReaderIndex(); // Trả về đầu header trước khi return.
    return;
}

out.add(in.readRetainedSlice(length));
```

Nếu quên `resetReaderIndex` trong nhánh chưa đủ payload, decoder đã tiêu thụ header mà chưa lưu trạng thái ở nơi khác. Đợt inbound sau có thể lấy bốn byte payload làm length mới, gây lệch stream.

### Có thể đọc header trước và giữ `pendingLength` không?

Có. Decoder theo state machine có thể tiêu thụ header rồi lưu `pendingLength` trong field của **instance riêng cho từng Channel**. Sau đó nó chờ đúng số byte body; khi xong phải reset state sang trạng thái đọc header mới. Cách này phù hợp giao thức nhiều pha, nhưng phức tạp hơn và dễ sai khi:

- Một buffer chứa nhiều frame;
- Header đến từng mảnh;
- Có lỗi giữa frame;
- Channel đóng trước khi body đủ;
- Handler bị remove/reuse giữa vòng đời.

Với length-prefix đơn giản, kiểm tra header theo index trước khi consume giúp code gọn và dễ chứng minh tính đúng.

## 8. Viết `ByteToMessageDecoder` an toàn bằng Java Netty 4.x

Ví dụ chính là `BoundedLengthFrameDecoder`: nhận byte stream và phát **một frame payload `ByteBuf`** khi đủ data. Không parse business command, không gọi database và không block EventLoop.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;

import java.util.List;

public final class BoundedLengthFrameDecoder
        extends ByteToMessageDecoder {

    private static final int HEADER_BYTES = 4;
    private final int maxBodyBytes;

    public BoundedLengthFrameDecoder(int maxBodyBytes) {
        if (maxBodyBytes < 1
                || maxBodyBytes > Integer.MAX_VALUE - HEADER_BYTES) {
            throw new IllegalArgumentException("Invalid maxBodyBytes");
        }
        this.maxBodyBytes = maxBodyBytes;
    }

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in,
                          List<Object> out) {
        // 1) Chưa đủ 4 byte header: giữ nguyên toàn bộ input.
        if (in.readableBytes() < HEADER_BYTES) {
            return;
        }

        final int head = in.readerIndex();
        final int bodyLength = in.getInt(head); // Không tăng readerIndex.

        // 2) Kiểm tra giá trị length trước khi chờ/đọc body.
        if (bodyLength <= 0) {
            throw new CorruptedFrameException(
                "Body length must be positive: " + bodyLength);
        }
        if (bodyLength > maxBodyBytes) {
            throw new TooLongFrameException(
                "Body length " + bodyLength
                    + " exceeds " + maxBodyBytes);
        }

        // bodyLength đã nằm trong khoảng [1, maxBodyBytes].
        // maxBodyBytes được kiểm tra để tránh tràn số khi cộng.
        int totalLength = HEADER_BYTES + bodyLength;

        // 3) Body thiếu: không thay đổi readerIndex.
        if (in.readableBytes() < totalLength) {
            return;
        }

        // 4) Đủ một frame: tiêu thụ header và chuyển quyền
        // sở hữu một retained slice payload sang handler sau.
        in.skipBytes(HEADER_BYTES);
        ByteBuf frame = in.readRetainedSlice(bodyLength);
        out.add(frame);
    }
}
```

### Các bảo đảm của code

- Không gọi `readInt` khi header chưa đủ.
- Không thay `readerIndex` ở mọi nhánh thiếu bytes.
- Từ chối length bằng 0, âm hoặc vượt giới hạn.
- Sau khi có đủ frame, tiêu thụ **đúng** header và payload.
- Phát `ByteBuf` có `readableBytes() == bodyLength` và không chứa header.
- Với nhiều frame trong cumulation, lớp nền có cơ hội gọi `decode` tiếp.
- Không tự gọi `in.release()` hoặc `ctx.fireChannelRead(frame)` trong `decode`; phát qua `out` đúng hợp đồng.

**Một frame chưa đủ không phải exception.** Nó là trạng thái bình thường của TCP stream; `decode` chỉ `return` và chờ dữ liệu tiếp. Exception chỉ dành cho dữ liệu đã có thể xác định là **không hợp lệ**.

### Vì sao dùng `readRetainedSlice` chứ không dùng `readSlice`?

`readSlice(length)` tạo một view nhưng không tự tăng reference count để giữ backing buffer sống cho một owner mới. Decoder có thể tiếp tục tiêu thụ/compact/release cumulation, trong khi handler sau hoặc một task async còn dùng frame. `readRetainedSlice(length)` được khuyến nghị khi phát view của cumulation ra ngoài, vì nó giữ một reference cho output.

Nếu muốn output **không chia sẻ bytes** với vùng gốc, có thể dùng `readBytes(length)` (tạo buffer mới) hoặc `copy(index,length)` và tăng index một cách chính xác; phải cân nhắc chi phí copy và release. Với retained slice, **lifetime được giữ**, nhưng các alias vẫn có thể nhìn thấy thay đổi bytes nếu một bên khác ghi vào backing storage.

### Ownership sau `out.add(frame)`

Từ thời điểm `out.add(frame)`, output được chuyển tiếp qua pipeline. Decoder không được release `frame` một lần nữa. Handler phía sau nhận frame có quyền sở hữu theo hợp đồng:

- Nếu `SimpleChannelInboundHandler<ByteBuf>` tiêu thụ frame, nó thường auto-release khi `channelRead0` return.
- Nếu `MessageToMessageDecoder<ByteBuf>` chuyển frame thành DTO, base class quản lý release input được nó chấp nhận.
- Nếu một `ChannelInboundHandlerAdapter` tiêu thụ frame, handler phải tự release (hoặc forward), tránh leak.
- Nếu chuyển frame tới worker sau callback, phải copy/retain/transfer ownership rõ ràng.

## 9. `readerIndex` và `writerIndex` qua các đợt đọc

Một `ByteBuf` có:

- `readerIndex()`: byte kế tiếp có thể đọc tuần tự;
- `writerIndex()`: kết thúc các bytes được coi là đã ghi;
- `readableBytes() = writerIndex() - readerIndex()`.

Giả sử cumulation lúc đầu mới có header dài 2 byte:

```text
in: [00 00]
readerIndex = 0
writerIndex = 2
readableBytes = 2
decode → return, không dịch index
```

Khi có thêm bytes:

```text
in: [00 00 00 04 50 49]
readerIndex = 0
writerIndex = 6
readableBytes = 6
header = 4, payload mới có 2 → return, không dịch index
```

Khi có đủ bytes:

```text
in: [00 00 00 04 50 49 4E 47]
readerIndex = 0
writerIndex = 8
skipBytes(4)         → readerIndex = 4
readRetainedSlice(4) → readerIndex = 8
out: ByteBuf("PING")
```

Sau khi bytes được tiêu thụ, decoder có thể giải phóng hoặc dọn bớt vùng tích lũy, tùy implementation. **Không viết code phụ thuộc vào identity của `in` hoặc suy rằng index của một instance sẽ giữ nguyên qua lần `decode` tiếp**. Điều cần bất biến là quy tắc consume và output của protocol.

### Lỗi đọc theo index tuyệt đối

`ByteBuf.getInt(i)` đọc bytes từ vị trí `i` mà **không** tăng `readerIndex`. Cần chắc chắn có đủ số byte readable từ vị trí ấy trước khi gọi. Với format theo network byte order, các ví dụ dùng buffer có thứ tự big-endian mặc định; nếu protocol có little-endian, hãy dùng đúng API `getIntLE(...)` và encoder đối xứng.

Không dùng `capacity()` để xác nhận frame đã đến đầy đủ: một buffer có thể có capacity lớn nhưng `writerIndex` chỉ mới đến một phần. Đọc bytes nằm ngoài phần dữ liệu nhận được có thể tạo command giả hoặc dùng data cũ.

## 10. Tự viết hay dùng decoder có sẵn?

Netty cung cấp sẵn nhiều framing decoder. **Ưu tiên decoder có sẵn nếu wire format khớp**, vì chúng đã giải quyết nhiều tình huống rìa:

| Wire protocol | Handler phù hợp | Điểm chú ý |
| --- | --- | --- |
| 4-byte length-prefix | `LengthFieldBasedFrameDecoder` | Offset/length/adjustment/bytesToStrip và maxFrameLength |
| Một dòng kết thúc `\n` | `LineBasedFrameDecoder` | Giới hạn chiều dài dòng, xử lý `\r\n` và delimiter |
| Delimiter tùy biến | `DelimiterBasedFrameDecoder` | Escape delimiter, frame dài, delimiter split |
| Frame cố định N byte | `FixedLengthFrameDecoder` | Chỉ phù hợp khi đúng N byte/frame |
| Cấu trúc binary nhiều pha | Tự viết `ByteToMessageDecoder` | State machine, parse thiếu byte, max length |
| Giao thức phức tạp có nhiều loại body | Decoder tùy biến hoặc codec chuyên biệt | Giữ hợp đồng ownership và error policy |

Với wire format trong mục 6, decoder sẵn có tương đương về mặt framing là:

```java
new LengthFieldBasedFrameDecoder(
    8192 + 4, // maxFrameLength: cả header 4 byte
    0,        // lengthFieldOffset
    4,        // lengthFieldLength
    0,        // lengthAdjustment: header chỉ số body
    4         // initialBytesToStrip: bỏ header
);
```

Lưu ý: decoder dựng sẵn có chính sách riêng cho length zero, length vượt giới hạn và discarded bytes. Ví dụ tự viết trong bài **cố tình từ chối bodyLength=0**, nên hai cấu hình không mặc nhiên tương đương hoàn toàn về quy tắc domain/validation. Đừng thay handler mà không viết test cho các trường hợp biên.

### Khi nào viết decoder tùy chỉnh?

Ví dụ:

- Header chứa magic number, version, flags và length;
- Frame cần checksum hoặc có nhiều kiểu payload;
- Một protocol handshake với nhiều trạng thái;
- Header có độ dài biến thiên;
- Một state machine yêu cầu chờ thêm dữ liệu theo từng pha.

Khi tự viết, trước hết liệt kê **chính xác khi nào return vì thiếu byte**, **khi nào consume** và **ai release output**. Cần test các ranh giới ở từng byte, không chỉ một payload đầy đủ.

## 11. Server Netty 4.x hoàn chỉnh với decoder tùy chỉnh

Dưới đây là server TCP `LengthPrefixDemoServer` dùng `BoundedLengthFrameDecoder` ở mục 8. Hai class có thể đặt thành hai file Java cùng package trong dự án Netty 4.x; ví dụ tập trung vào cấu hình `ChannelPipeline` và vòng đời các frame.

Giao thức: mỗi request có 4-byte length rồi payload UTF-8. Server trả `PONG` nếu nhận `PING`, còn lại trả `ACK:` cộng payload. String encoding sử dụng UTF-8. Với dữ liệu không phải text hợp lệ, production cần quy tắc validation charset nghiêm ngặt (xem mục 17).

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class LengthPrefixDemoServer {

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installChildPipeline(ch.pipeline());
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Length-prefix server on TCP :9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    static void installChildPipeline(ChannelPipeline p) {
        p.addLast("frameDecoder", new BoundedLengthFrameDecoder(8192))
         .addLast("utf8Decoder",
             new StringDecoder(StandardCharsets.UTF_8))
         .addLast("lengthPrefixEncoder",
             new LengthFieldPrepender(4))
         .addLast("utf8Encoder",
             new StringEncoder(StandardCharsets.UTF_8))
         .addLast("business", new CommandHandler());
    }

    static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String command) {
            String reply = command.equals("PING")
                ? "PONG"
                : "ACK:" + command;

            // Outbound đi ngược qua StringEncoder rồi
            // LengthFieldPrepender để tạo 4-byte length + payload.
            ctx.writeAndFlush(reply)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Demo: lỗi framing/protocol -> đóng child kết nối đó.
            System.err.println("Invalid client stream: " + cause);
            ctx.close();
        }
    }
}
```

### Đường inbound và outbound

```mermaid
flowchart LR
    I["TCP stream ByteBuf"] --> F["BoundedLengthFrameDecoder"]
    F --> D["StringDecoder"]
    D --> B["CommandHandler"]
    B --> E["StringEncoder"]
    E --> P["LengthFieldPrepender"]
    P --> O["TCP outbound"]
```

`StringDecoder` biến frame `ByteBuf` thành `String`; `CommandHandler` không phải biết chiều dài prefix hay ByteBuf cumulation. Chiều outbound bắt đầu từ `ctx.writeAndFlush(reply)` trong business handler; để chạy qua `StringEncoder` trước `LengthFieldPrepender`, **thứ tự thêm vào pipeline phải là `lengthPrefixEncoder` rồi `utf8Encoder`** (đường outbound tìm handler về phía HEAD).

Không thêm business handler vào `ServerBootstrap.handler(...)` của parent listening Channel; request TCP của client đến **child pipeline** qua `childHandler(...)`. Mỗi child cần instance decoder có state riêng.

### Vì sao response có thể gồm nhiều outbound ByteBuf?

Một encoder như `LengthFieldPrepender` có thể phát **header ByteBuf và payload ByteBuf riêng** theo cách triển khai của nó. Đừng viết test mặc định response luôn ở đúng **một** outbound ByteBuf sau `writeAndFlush`. Hãy gom các outbound chunks theo thứ tự để kiểm tra wire bytes; mục 13 có code cụ thể.

## 12. Từng bước khi client gửi frame chưa đủ

Giả sử client cần gửi `PING`:

```text
00 00 00 04 50 49 4E 47
```

Mô phỏng ba lần inbound:

1. **Mảnh A:** `00 00`. `in.readableBytes()==2`, decoder chưa đọc header, `return`, không có message.
2. **Mảnh B:** `00 04 50`. Cumulation giờ chứa `00 00 00 04 50`; length=4, nhưng body mới có 1 byte, `return`, không tăng readerIndex.
3. **Mảnh C:** `49 4E 47`. Cumulation có đủ 8 byte; decoder bỏ 4-byte header và phát retained slice chứa `PING`.
4. `StringDecoder` đọc frame và phát `String("PING")`.
5. `CommandHandler` tạo response `"PONG"`.
6. `StringEncoder` tạo UTF-8 bytes `50 4F 4E 47`.
7. `LengthFieldPrepender` thêm `00 00 00 04`. Client nhận wire response hợp lệ.

Điểm then chốt: trước mảnh C, **không có message ứng dụng** để business handler xử lý. Đây là đặc tính cần thiết chứ không phải độ trễ do decoder “lỗi”.

### Hai frame gộp trong một input

```text
00 00 00 04 50 49 4E 47
00 00 00 05 48 45 4C 4C 4F
```

Bộ decoder sẽ phát `PING` và `HELLO` theo thứ tự, dù client gửi một lần hay Netty đọc gộp một `ByteBuf`. Business handler nhận hai callback riêng theo output frame, không phải một request chứa mười ba byte payload trộn lại.

## 13. Kiểm thử `EmbeddedChannel`: partial header, partial body, multiple frames

`EmbeddedChannel` chạy decoder/pipeline trong bộ nhớ để tạo các phân mảnh nhân tạo. Mọi `ByteBuf` lấy ra từ `readInbound()` hoặc `readOutbound()` phải được test release sau khi dùng.

### 13.1. Unit test chỉ riêng decoder

Đặt JUnit Jupiter test cùng package với `BoundedLengthFrameDecoder`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class BoundedLengthFrameDecoderTest {
    @Test
    void waitsForPartialHeaderAndBody() {
        EmbeddedChannel ch =
            new EmbeddedChannel(new BoundedLengthFrameDecoder(8192));

        try {
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {0, 0}));
            assertNull(ch.readInbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {0, 4, 'P'}));
            assertNull(ch.readInbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {'I', 'N', 'G'}));

            ByteBuf frame = ch.readInbound();
            try {
                assertNotNull(frame);
                assertEquals(4, frame.readableBytes());
                assertEquals("PING",
                    frame.toString(StandardCharsets.UTF_8));
            } finally {
                if (frame != null) {
                    frame.release();
                }
            }

            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void emitsTwoFramesFromOneCumulation() {
        EmbeddedChannel ch =
            new EmbeddedChannel(new BoundedLengthFrameDecoder(8192));

        try {
            ByteBuf combined = Unpooled.buffer();
            combined.writeInt(4);
            combined.writeBytes(new byte[] {'P', 'I', 'N', 'G'});
            combined.writeInt(5);
            combined.writeBytes(new byte[] {
                'H', 'E', 'L', 'L', 'O'
            });
            ch.writeInbound(combined);

            ByteBuf first = ch.readInbound();
            ByteBuf second = ch.readInbound();

            try {
                assertNotNull(first);
                assertNotNull(second);
                assertEquals("PING",
                    first.toString(StandardCharsets.UTF_8));
                assertEquals("HELLO",
                    second.toString(StandardCharsets.UTF_8));
                assertNull(ch.readInbound());
            } finally {
                if (first != null) first.release();
                if (second != null) second.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void rejectsOversizeBodyFromHeaderAlone() {
        EmbeddedChannel ch =
            new EmbeddedChannel(new BoundedLengthFrameDecoder(8192));

        try {
            ByteBuf badHeader = Unpooled.buffer(4);
            badHeader.writeInt(8193);

            assertThrows(DecoderException.class,
                () -> ch.writeInbound(badHeader));
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Các test xác nhận:

- **Mảnh header** chưa đủ không sinh frame.
- **Header đủ nhưng body thiếu** vẫn chưa sinh frame.
- Khi đủ data, decoder phát body và không lặp message.
- **Hai frame nối nhau** cho hai output, không bị dính.
- Header vượt giới hạn bị từ chối **ngay khi đã đủ 4 bytes**; không cần tải body.
- Các frame output được release đúng ownership sau `readInbound()`.

Ở test length quá lớn, `TooLongFrameException` là một loại `DecoderException`. Dùng một assertion về supertype giúp test tập trung vào việc input bị từ chối; có thể bổ sung assertion cụ thể về nguyên nhân và `channelInactive` khi cần test error policy.

### 13.2. Test toàn pipeline và gom outbound chunks

Với `LengthPrefixDemoServer` ở mục 11, không nên giả định một response chỉ là một outbound buffer. Test dưới đây gom toàn bộ các chunks mà `EmbeddedChannel` trả ra theo thứ tự:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class LengthPrefixDemoServerTest {
    @Test
    void fragmentedPingIsRepliedWithValidLengthPrefix() {
        EmbeddedChannel ch = new EmbeddedChannel();
        LengthPrefixDemoServer.installChildPipeline(ch.pipeline());

        try {
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {0, 0, 0, 4, 'P'}));
            assertNull(ch.readOutbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {'I', 'N', 'G'}));

            // Encoder có thể phát nhiều ByteBuf outbound.
            // Gộp lại chỉ nhằm kiểm tra wire format trong test.
            ByteBuf wire = Unpooled.buffer();
            try {
                ByteBuf chunk;
                while ((chunk = ch.readOutbound()) != null) {
                    try {
                        wire.writeBytes(chunk);
                    } finally {
                        chunk.release();
                    }
                }

                assertEquals(4, wire.readInt());
                assertEquals(4, wire.readableBytes());
                assertEquals("PONG",
                    wire.toString(StandardCharsets.UTF_8));
            } finally {
                wire.release();
            }

            assertNull(ch.readInbound()); // Business đã tiêu thụ.
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Sau `wire.readInt()`, `readerIndex` đã tăng bốn byte; `toString(charset)` không di chuyển `readerIndex`. Assertion `wire.readableBytes()==4` xác nhận chiều dài payload khớp header, còn `toString` xác nhận nội dung `PONG`. Với một giao thức xử lý nhiều response, test cần lặp theo `length` và đọc từng payload chính xác, không gộp tất cả response thành một chuỗi duy nhất.

**Giới hạn của `EmbeddedChannel`:** `writeInbound(...)` đẩy dữ liệu trực tiếp vào pipeline, không mô phỏng kernel TCP receive window, packet loss, NIO selector, epoll/kqueue hoặc timing EventLoop thực. Để kiểm chứng tương tác mạng/backpressure/TLS cần integration test với socket thật.

## 14. Phát frame bằng `readRetainedSlice` và quản lý refCnt

`ByteToMessageDecoder` giữ buffer nội bộ để tích lũy. Nếu bạn phát một view `ByteBuf` trỏ vào cùng vùng nhớ, cần bảo đảm view có **quyền sống** sau khi decoder hoàn thành.

So sánh:

```java
// Khuyến nghị khi phát một view từ cumulation:
out.add(in.readRetainedSlice(length));

// Dễ sai ownership nếu không có kế hoạch retain cụ thể:
out.add(in.readSlice(length));

// Tạo dữ liệu độc lập nhưng có chi phí copy:
out.add(in.readBytes(length));
```

Cả ba dạng trên tăng `readerIndex` theo length; nhưng khác cách quản lý bộ nhớ.

| Phương pháp | Sao chép payload? | Quyền sống của output | Điểm cần lưu ý |
| --- | --- | --- | --- |
| `readRetainedSlice(length)` | Không | Giữ reference cho vùng dữ liệu dùng chung | Handler tiêu thụ phải release output |
| `readSlice(length)` | Không | Không tự giữ reference bổ sung | Không an toàn nếu cumulation được release trước khi output còn dùng |
| `readBytes(length)` | Có | Buffer output độc lập | Tốn copy; output vẫn cần release |
| `copy(index,length)` | Có | Buffer độc lập, không tăng index của source | Phải tăng index nguồn chính xác nếu frame được tiêu thụ |

Đừng release `in` bằng tay trong `decode`. `ByteToMessageDecoder` chịu trách nhiệm quản lý cumulation. Nếu dùng `out.add(frame)`, **đừng release `frame` ngay sau đó**: ownership đã được chuyển theo pipeline.

### Trong decoder tiếp theo sẽ có chuyện gì?

`StringDecoder` nhận frame `ByteBuf` rồi chuyển thành `String`. Nó thuộc nhóm message-to-message decoding và sẽ xử lý release input được nó chấp nhận theo hợp đồng của Netty. Vì thế:

```text
Framing decoder giữ cumulation
    └─ out.add(retainedSlice)
             └─ StringDecoder đọc frame
                      └─ release frame sau decode
                               └─ Business nhận String
```

Nếu business handler nhận trực tiếp `ByteBuf`, một `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release sau `channelRead0`; một `ChannelInboundHandlerAdapter` tiêu thụ buffer phải tự release. Nếu handler chỉ quan sát và `fireChannelRead(msg)` thì không release.

### Chuyển frame sang worker thread

`readRetainedSlice` bảo vệ output frame khỏi bị giải phóng ngay khi decoder xử lý cumulation, **nhưng không bảo đảm frame sống sau khi handler nghiệp vụ auto-release nó**. Trước khi offload:

- `retain()` thêm reference và worker release trong `finally`, nếu dữ liệu chỉ đọc và không có mutation đồng thời.
- `copy()` tạo snapshot độc lập, worker release bản copy.
- `byte[]` mới tạo bằng `getBytes` phù hợp với service Java thông thường.
- Trên nhánh executor reject/cancel/Channel close cần cleanup reference đã bàn giao.

Không đưa trực tiếp `ByteBuf` vào lambda chạy muộn rồi để `SimpleChannelInboundHandler` auto-release mà không retain/copy.

## 15. Tối ưu cumulation: `MERGE_CUMULATOR` và `COMPOSITE_CUMULATOR`

`ByteToMessageDecoder` cung cấp cơ chế cumulator, bao gồm hai lựa chọn quen thuộc:

- `MERGE_CUMULATOR`: gộp bytes vào cumulation; khi cần có thể cấp phát/copy để tạo vùng đủ chứa dữ liệu.
- `COMPOSITE_CUMULATOR`: tận dụng `CompositeByteBuf` để liên kết các thành phần, giảm copy bytes trong một số tình huống.

Minh họa cấu hình (nếu đã xác định lợi ích qua profiling):

```java
BoundedLengthFrameDecoder decoder =
    new BoundedLengthFrameDecoder(8192);
decoder.setCumulator(ByteToMessageDecoder.COMPOSITE_CUMULATOR);
pipeline.addLast("frame", decoder);
```

Các imports/đối tượng khác là thành phần của pipeline thực tế. Đừng dùng một instance decoder cho nhiều Channel.

| Khía cạnh | Merge | Composite |
| --- | --- | --- |
| Tư duy | Có xu hướng tích lũy trong vùng có thể truy cập liên tục | Có thể giữ nhiều thành phần ByteBuf |
| Copy bytes | Có thể phát sinh | Có thể giảm, không bảo đảm bằng 0 |
| `getInt`/đọc qua component boundary | Đọc thường đơn giản hơn | Có thể tốn thêm truy cập qua component |
| Số vùng nhớ/reference | Ít thành phần hơn trong nhiều tình huống | Nhiều component có thể giữ vùng nhớ lâu hơn |
| Tính đúng wire protocol | Không thay đổi | Không thay đổi |
| Lựa chọn | Phổ biến làm mặc định | Chỉ chọn khi workload/profiler hỗ trợ |

**Không coi COMPOSITE là zero-copy toàn hệ thống.** TLS, codec, allocator, pooling, việc compact và outbound encoding vẫn có thể copy ở nơi khác. Muốn tối ưu, đo CPU, memory bandwidth, direct memory, GC và p95/p99 latency trên dữ liệu thực, không chỉ đếm số lần gọi `copy()` trong source.

### Dọn byte đã tiêu thụ

`ByteToMessageDecoder` có logic quản lý/compact cumulation để tránh giữ mãi các byte đã tiêu thụ. Nó có các tùy chọn tuning như `setDiscardAfterReads(...)` và lựa chọn cumulator. Các thông số này ảnh hưởng chi phí compact/copy và memory retention, không thay thế việc kiểm tra frame size, timeout hoặc release output đúng cách.

Một decoder tùy biến không nên tự gọi `discardReadBytes` liên tục ngay trong `decode` nếu không hiểu lifecycle của cumulation; hành vi dọn bộ đệm nên để lớp nền xử lý theo hợp đồng mặc định trừ khi có lý do rõ ràng.

## 16. Khi Channel đóng giữa một frame: `decodeLast` và vòng đời

Một kết nối có thể bị đóng sau khi gửi header và một nửa payload. Khi đó không thể tiếp tục chờ TCP byte mới mãi.

`ByteToMessageDecoder` có đường xử lý cuối vòng đời, trong đó `decodeLast(ctx,in,out)` được gọi khi phía inbound kết thúc theo cơ chế của decoder. Với một giao thức strict, bạn có thể định nghĩa chính sách “EOF khi còn bytes chưa tạo frame” là lỗi giao thức.

Mẫu mở rộng minh họa:

```java
@Override
protected void decodeLast(ChannelHandlerContext ctx,
                          ByteBuf in,
                          List<Object> out) throws Exception {
    // Cơ hội cuối để decode những frame đã hoàn chỉnh.
    decode(ctx, in, out);

    if (in.isReadable()) {
        throw new CorruptedFrameException(
            "Connection ended with incomplete frame: "
                + in.readableBytes() + " buffered byte(s)");
    }
}
```

**Đây là chính sách minh họa**, không phải mặc định bắt buộc của mọi giao thức. Nếu Channel đóng khi header length vừa đủ nhưng payload thiếu, `in.isReadable()` vẫn true theo decoder ở mục 8 vì chưa tiêu thụ header. Nếu protocol cho phép EOF kết thúc message, decoder cần logic khác. Nếu input đã được chuyển sang state fields, chỉ `in.isReadable()` có thể chưa đủ để nhận diện trạng thái dang dở.

Lưu ý khi dùng `decodeLast`:

- Không tự release `in`; base class sở hữu cumulation.
- Không phát message giả từ partial bytes để “cho xong”.
- Exception có thể kích hoạt `exceptionCaught` hoặc đóng Channel tùy chính sách; cần test rõ.
- Khi handler bị remove giữa chừng, phải hiểu cách Netty chuyển/giải phóng dữ liệu còn lại để không mất byte hoặc giải phóng hai lần.

### `channelInactive` không tự hoàn tất nghiệp vụ

Kết nối bị đóng sẽ không bảo đảm các request đã decode được xử lý xong, response đã gửi hoặc worker đã release buffer. Nếu handler business offload công việc, nó phải tiếp tục quản lý các reference riêng sau khi Channel không còn active và bỏ phản hồi trễ có kiểm soát.

## 17. Framing, protocol validation và các loại lỗi

Framing chỉ xác định **một body byte hoàn chỉnh**. Giải mã UTF-8, cú pháp command, authentication và business validation là các lớp khác.

| Loại lỗi | Ví dụ | Tầng xử lý |
| --- | --- | --- |
| Header mới có 2/4 byte | Chưa đủ header | Bình thường: giữ cumulation, chờ thêm |
| Header đủ, body mới có 2/8 byte | Chưa đủ payload | Bình thường: chờ thêm |
| Length = 0/âm | Không phù hợp protocol ví dụ | Framing decoder báo lỗi |
| Length = 1 GiB | Vượt 8192 bytes | Framing decoder từ chối ngay |
| Body đủ bytes nhưng UTF-8 malformed | Bytes không hợp lệ theo charset | Protocol decoder báo lỗi hoặc thay thế theo chính sách |
| Body UTF-8 hợp lệ nhưng lệnh không hỗ trợ | `"UNKNOWN"` | Protocol/business trả lỗi có kiểu |
| User chưa xác thực | Lệnh hợp lệ nhưng không được phép | Authentication/business |
| Worker quá tải | Không còn quota xử lý | Overload/backpressure |
| TCP disconnect lúc đang xử lý | Trạng thái kết nối thay đổi | Lifecycle, cleanup, cancellation |

Ví dụ `StringDecoder(StandardCharsets.UTF_8)` đơn giản hóa giao thức văn bản nhưng **không mặc nhiên là UTF-8 strict** với mọi dữ liệu. Nếu protocol yêu cầu từ chối malformed sequences, dùng một decoder riêng cấu hình `CharsetDecoder` với `CodingErrorAction.REPORT`, và làm test cho input sai byte.

### Có nên đóng kết nối khi frame sai?

Đối với length-prefix bị phá hỏng, việc **đóng child Channel** thường là chính sách an toàn cho ví dụ: nếu không thể tin ranh giới, tiếp tục đọc có thể làm lệch mọi message sau. Một số protocol có phép resynchronization rõ ràng thì có thể tiếp tục sau khi xử lý lỗi; nhưng không được chỉ nuốt exception rồi cố đọc ngẫu nhiên bytes tiếp.

Không đóng **parent ServerChannel** chỉ vì một child gửi frame sai, trừ khi hệ thống có chính sách đặc biệt. Việc bind/accept của parent và framing của child là hai phạm vi riêng.

## 18. `AUTO_READ=false` và decoder đang chờ dữ liệu

Một số hệ thống tắt `ChannelOption.AUTO_READ` để chỉ đọc thêm khi business có capacity:

```java
bootstrap.childOption(ChannelOption.AUTO_READ, false);
```

Khi tự điều khiển đọc, cần nhớ:

- `Channel.read()`/`ctx.read()` chỉ **yêu cầu một đợt đọc bất đồng bộ**, không bảo đảm một message.
- Decoder có thể nhận một nửa frame; nếu không ai yêu cầu đọc tiếp, phần còn thiếu có thể nằm ở kernel receive buffer và ứng dụng không có message để xử lý.
- Nếu chỉ gọi `read()` sau khi **business hoàn tất một request**, mà business chưa bao giờ nhận request vì frame chưa đủ, có nguy cơ dừng tiến trình.
- `ByteToMessageDecoder` có cơ chế chủ động yêu cầu đọc thêm trong một số tình huống `AUTO_READ=false` và chưa phát được message ở đợt trước; không nên coi đó là chính sách backpressure tổng quát cho mọi custom pipeline.
- Một chu kỳ read có thể phát **nhiều frame**, nên không giới hạn cứng số request bằng cách gọi read một lần.
- Khi full business queue, cần chính sách reject/backpressure ở **message boundary**, không chỉ tắt đọc sau khi nhiều request đã vào pipeline.

```mermaid
flowchart TB
    K["Kernel socket receive buffer"] --> D["ByteToMessageDecoder cumulation"]
    D -->|Frame đủ| B["Business handler"]
    D -->|Frame thiếu| W["Cần thêm bytes để hoàn thiện"]
    B --> Q["Bounded business executor"]
    Q --> P["Capacity / completion"]
    P --> R["Quyết định resume read trên EventLoop"]
    R --> K
```

### Tránh deadlock với protocol nhiều pha

Một protocol handshake cần client gửi thêm bytes để hoàn tất, trong khi phía server ngừng đọc vì chờ “request hợp lệ” chưa bao giờ được phát ra. Hãy tách **progress cho framing/handshake** khỏi **quota xử lý business**. Kết hợp frame-size limit, timeout và reserved capacity cho control messages khi cần.

## 19. Backpressure, memory retention và chống slow client

`ByteToMessageDecoder` giúp gom bytes đúng format, nhưng nó không tự giới hạn toàn bộ mức tải của server.

| Điểm tích lũy | Dữ liệu có thể giữ | Cơ chế kiểm soát |
| --- | --- | --- |
| Kernel TCP receive buffer | Bytes chưa đọc vào Netty | TCP flow control, kernel buffer tuning |
| Decoder cumulation | Header/body đang dang dở | Max frame, timeout, close malformed |
| Decoded messages đang chờ business | DTO/ByteBuf đã phát | Per-Channel in-flight, bounded queues |
| Business worker queue | Task, reference/DTO | Queue + memory budget + reject/cancel |
| Netty outbound buffer | Response chờ gửi | `WRITE_BUFFER_WATER_MARK`, `isWritable()` |
| Kernel send buffer | Bytes chờ peer nhận | TCP flow control, peer read rate |

**Max frame chỉ giới hạn một frame.** 10.000 frame hợp lệ 8 KiB vẫn có thể tạo tải dữ liệu rất lớn. Production cần giới hạn tổng connection, request in-flight, queue depth, bytes pending, timeout và rate.

### Slowloris kiểu gửi frame từng byte

Một client có thể gửi length hợp lệ 8192 nhưng chỉ gửi một byte body mỗi vài giây. Decoder giữ partial cumulation và chờ. Giới hạn frame kích thước không giải quyết vấn đề **thời gian giữ kết nối và buffer**.

Có thể bổ sung:

- `ReadTimeoutHandler` / `IdleStateHandler` phù hợp với protocol;
- Giới hạn thời gian tối đa để hoàn thành một frame (frame deadline);
- Giới hạn số kết nối đang giữ partial frames;
- Chính sách đóng peer vi phạm, metric timeout và memory retention.

`IdleStateHandler` theo dõi trạng thái idle theo thời gian, còn **deadline hoàn thành frame** có thể cần logic tùy biến. Peer cứ gửi đều đặn một byte dưới ngưỡng idle có thể tránh một idle timeout đơn giản; không coi nó là giải pháp toàn diện.

### Response chậm có ảnh hưởng inbound không?

Một peer đọc response chậm làm outbound buffer tăng; điều này **khác** decoder cumulation inbound. Có thể dùng `Channel.isWritable()` và watermark để giảm producer/read theo thiết kế, nhưng không tự suy rằng tắt inbound luôn an toàn: một số protocol cần nhận control messages để tiến triển.

## 20. TLS, UDP và các trường hợp transport khác

### TLS

Khi chạy TLS qua TCP, `SslHandler` giải mã TLS records rồi phát **plaintext bytes** vào các handler application. Framing decoder phải đứng **sau `SslHandler`** ở inbound:

```text
TCP encrypted bytes
    → SslHandler
    → ByteToMessageDecoder của application
    → StringDecoder/RequestDecoder
    → Business
```

TLS records không tương đương application frames. Một frame có thể trải qua nhiều TLS records hoặc một TLS record có thể chứa nhiều frame, tùy dữ liệu và cách ghi. Do đó cumulation vẫn cần ngay cả khi đã có TLS.

`AUTO_READ=false` còn phải phối hợp với TLS handshake, vì handshake cần nhiều lượt đọc/ghi trước khi business có message. Không dừng đọc vô thời hạn để chờ application command khi handshake chưa tiến triển.

### UDP

UDP có ranh giới datagram ở transport, khác TCP byte stream. `DatagramChannel` thường đưa inbound `DatagramPacket` chứa `ByteBuf` và metadata địa chỉ. Không nên gộp payload của **hai datagram UDP độc lập** bằng một TCP-style `ByteToMessageDecoder` rồi giả định chúng là hai nửa của cùng một datagram.

Nếu protocol UDP yêu cầu tự phân mảnh ở tầng ứng dụng và tái lắp ghép qua nhiều datagram, cần một cơ chế có message ID, sequence, timeout, limit và xử lý mất/trùng/out-of-order riêng. Đó không phải cumulation mặc định của TCP `ByteToMessageDecoder`.

### Native transports

NIO, epoll và kqueue có thể khác ở cách báo readiness và kích thước đợt I/O. Nhưng với framing decoder, hợp đồng vẫn là: **không suy một read bằng một frame; chỉ phát message khi wire bytes đủ và hợp lệ**.

## 21. Chẩn đoán lỗi decoder trong thực tế

| Hiện tượng | Nguyên nhân hay gặp | Hướng điều tra |
| --- | --- | --- |
| Request bị decode sai sau khi nhận phần đầu | `readInt` làm mất header rồi return khi thiếu body | Dùng `getInt` hoặc mark/reset |
| Client gửi đủ message nhưng không có response | Header/length endian sai, thiếu bytes, business chưa nhận frame | Log length/readableBytes có giới hạn |
| Một message được xử lý nhiều lần | Phát output mà không consume bytes | So lại `readerIndex` mỗi vòng |
| Nhiều message dính nhau | Không loop/không parse từng frame đúng | Test gộp hai frame |
| `IndexOutOfBoundsException` ở `readInt/getInt` | Không kiểm tra đủ header trước khi đọc | Guard bằng `readableBytes` |
| Direct memory tăng trong connection sống lâu | Partial cumulation/retained slices giữ backing | Max frame, timeout, kiểm soát refCnt |
| `IllegalReferenceCountException` ở handler sau | Phát `readSlice` không retain, hoặc release sai ownership | Dùng `readRetainedSlice`/copy và release đúng |
| Giữ bộ nhớ dù message đã parse | Decoder giữ state/worker queue giữ buffer | Xem cumulation, executor queue và release |
| Decoder không nhận frame mới với `AUTO_READ=false` | Không có đường resume read | Quản lý read requests khi thiếu frame/capacity |
| Lỗi chỉ có ở TLS | Sai vị trí `SslHandler` hoặc ngừng đọc handshake | Vẽ pipeline và kiểm thử handshake |
| Request Unicode bị hỏng | Sai charset/byte length, decoder text | UTF-8 nhất quán, strict validation |
| Client gửi length cực lớn rồi treo | Thiếu giới hạn length sớm | Reject ngay khi đủ header |
| Test full buffer pass, production fail | Chưa test fragmentation/closing giữa frame | EmbeddedChannel + TCP integration |
| `@Sharable` decoder gây lỗi | Reuse một decoder có cumulation per-Channel | Tạo instance mới cho mỗi Channel |

### Quy trình debug có thứ tự

1. Xác định giao thức wire format: header dài mấy byte, byte order, length có tính header không?
2. Kiểm tra position và `readableBytes` trước từng thao tác đọc.
3. Test lần lượt header 1/2/3/4 byte và payload 0..N byte.
4. Xác minh chưa đủ frame thì **không làm tăng index** (hoặc state machine lưu chính xác).
5. Xác minh đủ frame thì **consume chính xác** và chỉ phát đúng một message cho frame đó.
6. Test hai frame hợp lệ nối nhau trong một buffer.
7. Test body length âm, 0, vượt giới hạn và malformed input.
8. Quan sát ownership: input cumulation do decoder quản lý, output do handler sau quản lý.
9. Kiểm tra các handler codec khác, output ordering và response framing.
10. Sau test pipeline logic, bổ sung integration test với socket, timeout và TLS nếu có.

Không bật dump payload ở mọi read trên EventLoop trong production: log đồng bộ và dữ liệu nhạy cảm có thể trở thành bottleneck/lỗ hổng. Dùng metrics, sampling và debug giới hạn thời gian.

## 22. Bài tập thực hành

### Bài A — Bảng tiến trình cumulation

Một client gửi `00 00`, rồi `00 05 48 45`, rồi `4C 4C 4F`.

Hãy điền từng bước: số byte tích lũy, `readerIndex`, độ dài body mong đợi, có phát output không, và nội dung frame cuối. Giải thích vì sao không được tăng readerIndex sau hai đợt đầu.

### Bài B — Chỉ ra bug trong decoder

```java
@Override
protected void decode(ChannelHandlerContext ctx,
                      ByteBuf in,
                      List<Object> out) {
    if (in.readableBytes() < 4) return;
    int size = in.readInt();

    if (in.readableBytes() < size) return;

    out.add(in.readSlice(size));
}
```

Xác định ít nhất bốn vấn đề: header bị consume trước khi body đủ, length chưa validate, vùng output chưa được retain, giới hạn frame chưa có. Sửa bằng `getInt` + `readRetainedSlice` hoặc mark/reset; viết test cho partial payload.

### Bài C — Hai frame trong một buffer

Tạo một `ByteBuf` chứa hai frame `PING` và `HELLO`, rồi `writeInbound` một lần vào `EmbeddedChannel` chỉ có `BoundedLengthFrameDecoder`. Xác nhận hai output đúng thứ tự, không có output thứ ba, và release cả hai.

### Bài D — Thêm loại message khác

Đổi protocol thành:

```text
4-byte length + 1-byte opcode + payload
```

Tách việc đọc frame khỏi parsing opcode. Nếu opcode=1 là PING, opcode=2 là ECHO, business handler chỉ nhận typed `Request`. Viết test khi header và opcode bị chia qua nhiều lần inbound.

### Bài E — Kiểm thử EOF giữa frame

Một client gửi header `length=10` và chỉ 3 byte body rồi đóng. Viết `decodeLast` chính sách strict báo truncated frame. Test exception/cleanup bằng `EmbeddedChannel.finish()` hoặc callback mô phỏng phù hợp, không giải phóng cumulation hai lần.

### Bài F — Tùy chọn cumulator

Thử `MERGE_CUMULATOR` và `COMPOSITE_CUMULATOR` trên payload nhỏ/lớn bị chia thành nhiều mảnh. Xác minh output bytes giống nhau; sau đó đo throughput, allocations, direct memory và giữ backing buffer. Chỉ chọn tùy chọn tối ưu sau khi có benchmark phù hợp.

### Bài G — Bảo vệ chống slow client

Thử client gửi một header length hợp lệ rồi gửi payload từng byte với khoảng nghỉ dài. Thêm frame deadline, giới hạn connection và metric partial frames; xác nhận server đóng client vi phạm nhưng vẫn phục vụ kết nối khác.

### Câu hỏi tự đánh giá

1. Vì sao một lần `channelRead` không đồng nghĩa một message TCP?
2. `ByteToMessageDecoder` tích lũy dữ liệu ở đâu và ai quản lý buffer tích lũy?
3. Khi header chưa đủ, `decode` nên làm gì?
4. Tại sao dùng `getInt(readerIndex)` an toàn hơn `readInt()` trước khi biết body đủ?
5. Khi dùng `markReaderIndex`, nhánh nào bắt buộc `resetReaderIndex`?
6. `readableBytes` khác `capacity` thế nào khi xác nhận frame đủ?
7. Vì sao `out.add(...)` phải tương ứng với việc consume bytes hoặc thay đổi state hợp lệ?
8. `readRetainedSlice` khác `readSlice` về reference count ra sao?
9. Vì sao decoder không tự `in.release()`?
10. Trong ví dụ, length-prefix 4 bytes có tính chính nó vào body length không?
11. Làm sao từ chối frame quá lớn trước khi nhận hết body?
12. Nếu một buffer chứa hai frame, có cần tự gọi `fireChannelRead` hai lần không?
13. `LengthFieldBasedFrameDecoder` đã giải quyết tình huống nào mà ta không nên viết lại nếu không cần?
14. Vì sao `ByteToMessageDecoder` có state không nên chia sẻ giữa nhiều Channel?
15. Khi Channel đóng với partial frame, cần chính sách `decodeLast` nào?
16. `COMPOSITE_CUMULATOR` có bảo đảm không copy bytes ở mọi nơi không?
17. `AUTO_READ=false` có làm decoder tự hoàn tất frame không?
18. TLS record boundaries có thay thế application framing không?
19. UDP datagram có nên được nối tùy tiện qua nhiều read như TCP stream không?
20. Test nào chứng minh thiếu payload không làm mất header?

## 23. Ghi nhớ

**`ByteToMessageDecoder` biến một luồng ByteBuf inbound thành các message hoàn chỉnh bằng cách giữ những bytes chưa đủ trong cumulation qua nhiều lần đọc.** Khi **chưa đủ header/body**, decoder phải giữ nguyên các bytes thuộc frame dang dở (hoặc lưu state hợp lệ) và chưa phát message. Khi **đủ frame**, nó tiêu thụ đúng số bytes, phát output bằng `out.add(...)`, và lớp nền tiếp tục xử lý dữ liệu còn lại.

Với length-prefix đơn giản, mẫu an toàn là **kiểm tra `readableBytes` → nhìn length bằng `getInt(readerIndex)` → kiểm tra giới hạn → chỉ khi đủ mới `skipBytes` và `readRetainedSlice`**. Decoder quản lý cumulation; handler sau quản lý output frame theo reference counting. Kết hợp max-frame, timeout, backpressure, pipeline TLS đúng thứ tự, decoder riêng từng Channel và test `EmbeddedChannel` cho từng cách chia/gộp bytes sẽ giúp tránh mất dữ liệu, leak và lỗi decode chỉ xuất hiện dưới tải.

