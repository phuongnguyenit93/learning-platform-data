# Giới hạn kích thước trước khi cấp phát bộ nhớ theo dữ liệu đầu vào

> **Chương: Giao thức ứng dụng**  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu `EventLoop`, `ChannelPipeline`, handler, codec và transport TCP/UDP; thực hành quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn EventLoop.  
> Bài này hướng dẫn thiết kế parser/decoder có giới hạn: **không tin length, count hay kích thước do peer gửi; kiểm tra trước khi cấp phát, copy, giải nén hoặc đưa dữ liệu vào queue**. Trọng tâm là chống cấp phát quá lớn, integer overflow, giữ bộ nhớ quá lâu và quá tải khi nhiều kết nối gửi dữ liệu không đáng tin cậy.

## 1. Vì sao kích thước đầu vào là ranh giới bảo mật?

Nhiều giao thức mạng gửi kích thước payload trong header:

~~~text
[4 byte length][payload]
~~~

Ví dụ client gửi header khai báo payload 32 byte:

~~~text
00 00 00 20  [32 byte payload...]
~~~

Server đọc trường length rồi chuẩn bị vùng nhớ để chứa payload. Nếu server tin mọi giá trị từ client, một peer có thể gửi header khai báo hàng gigabyte nhưng không gửi payload:

~~~text
00 00 00 00 7F FF FF FF
└──── length = 2,147,483,647 bytes ────┘
~~~

Nếu code làm ngay:

~~~java
int length = in.readInt();
byte[] payload = new byte[length];
~~~

thì có thể ném `OutOfMemoryError`, tạo áp lực GC, hoặc làm tiến trình ngừng phục vụ các kết nối khác. Với direct buffer, hậu quả có thể là áp lực native memory và `OutOfMemoryError: Direct buffer memory`.

**Quy tắc nền tảng:**

> Dữ liệu do peer cung cấp là dữ liệu không đáng tin cậy. Phải kiểm tra kiểu, phạm vi, phép tính tổng và ngân sách bộ nhớ **trước** khi cấp phát dựa trên dữ liệu đó.

Giới hạn kích thước không chỉ là tối ưu hiệu năng. Nó là một phần của thiết kế giao thức và phòng vệ trước DoS.

## 2. Những trường kích thước cần kiểm soát

Không chỉ length-prefix mới có thể gây cấp phát lớn. Bất kỳ trường nào ảnh hưởng đến bộ nhớ, vòng lặp, số object hoặc thời gian xử lý đều cần giới hạn.

| Trường đầu vào | Ví dụ | Rủi ro |
|---|---|---|
| Payload length | `payloadLength=500000000` | Cấp phát mảng/ByteBuf rất lớn |
| Frame length tổng | Header + payload + extension | Tràn số khi cộng hoặc tính sai max |
| Item count | `recordCount=100000000` | Tạo hàng triệu object hoặc vòng lặp |
| Item length | Mỗi record có length riêng | Tổng các item vượt ngân sách |
| String length | Số byte UTF-8 | Nhầm số ký tự với byte |
| Compressed length | Kích thước dữ liệu nén | Buffer nhận nén quá lớn |
| Uncompressed length | Kích thước khai báo sau giải nén | Decompression bomb |
| Chunk count | Số mảnh trong một message | Tạo nhiều buffer/entry |
| Metadata length | Header mở rộng, attributes | Cấp phát phụ trợ không giới hạn |
| Nested length | Độ dài trường bên trong payload | Vượt giới hạn tổng dù từng trường nhỏ |

Một frame tối đa 1 MiB vẫn có thể làm server cạn tài nguyên nếu mỗi frame khai báo hàng trăm nghìn phần tử hoặc chứa dữ liệu nén bung ra hàng gigabyte. Cần kiểm tra **mọi cấp** của cấu trúc.

## 3. Thứ tự xử lý an toàn: parse, validate, rồi mới allocate

Với length-prefix, trình tự an toàn:

1. Kiểm tra đã có đủ bytes của header.
2. Đọc length vào kiểu số có thể biểu diễn đúng miền giá trị (ví dụ `long` cho unsigned 32-bit).
3. Kiểm tra giá trị âm/0 theo protocol, giới hạn tối đa và các giới hạn nghiệp vụ.
4. Tính kích thước tổng bằng phép toán an toàn, tránh overflow.
5. Chỉ khi đủ payload bytes mới tiêu thụ frame.
6. Chỉ sau khi kiểm tra mới allocate/copy/decompress hoặc tạo object theo count.
7. Bảo đảm buffer/lease được release khi parse lỗi, task bị từ chối hoặc bị hủy.
8. Áp giới hạn cho số bytes đang chờ theo Channel và toàn server.

~~~mermaid
flowchart TD
    A["Nhận bytes từ peer"] --> B{"Đủ header?"}
    B -->|Chưa| C["Giữ cumulation, đợi thêm"]
    B -->|Đủ| D["Đọc length vào kiểu phù hợp"]
    D --> E{"Length hợp lệ và <= max?"}
    E -->|Không| F["Reject frame / đóng Channel"]
    E -->|Có| G["Tính total size an toàn"]
    G --> H{"Ngân sách bộ nhớ còn đủ?"}
    H -->|Không| I["Backpressure hoặc từ chối"]
    H -->|Có| J{"Đã nhận đủ payload?"}
    J -->|Chưa| K["Đợi thêm; không allocate theo length"]
    J -->|Đủ| L["Tiêu thụ frame / allocate có kiểm soát"]
    L --> M["Bàn giao và release đúng ownership"]
~~~

**Không đảo thứ tự** thành allocate trước rồi mới so sánh length. Việc kiểm tra sau cấp phát đã quá muộn để ngăn DoS.

## 4. Đọc length đúng kiểu: unsigned, signed và byte order

Giả sử protocol định nghĩa trường length là **unsigned 32-bit big-endian**, tức giá trị từ 0 đến 4.294.967.295.

### 4.1. Tránh readInt nếu cần miền unsigned

~~~java
int length = in.readInt();
~~~

`readInt()` trả `int` có dấu. Các giá trị unsigned từ 2.147.483.648 trở lên sẽ hiện thành số âm. Nếu code chỉ kiểm tra `length > MAX`, số âm có thể lọt qua điều kiện.

Dùng:

~~~java
long length = in.readUnsignedInt();
~~~

`readUnsignedInt()` trả `long`, giữ đúng miền unsigned 32-bit. Sau đó mới kiểm tra giới hạn ứng dụng; chỉ cast sang `int` khi đã chứng minh giá trị nằm trong miền int không âm.

~~~java
long declared = in.readUnsignedInt();

if (declared < 1 || declared > MAX_PAYLOAD_BYTES) {
    throw new CorruptedFrameException("Invalid payload length");
}

int safeLength = (int) declared; // An toàn sau khi đã kiểm tra.
~~~

### 4.2. Byte order là một phần của protocol

Big-endian length 5:

~~~text
00 00 00 05
~~~

Little-endian length 5:

~~~text
05 00 00 00
~~~

Netty mặc định dùng big-endian cho các thao tác số nguyên thông thường như `readInt()`/`readUnsignedInt()`. Nếu protocol dùng little-endian, phải đọc bằng API little-endian phù hợp và cấu hình framing decoder cùng byte order. Không đổi charset để chữa sai byte order.

### 4.3. Length là số byte, không phải số ký tự

Nếu payload là UTF-8, số byte có thể lớn hơn `String.length()`. Header phải đếm đúng đơn vị mà protocol định nghĩa. Với binary protocol, length thường là số byte payload; hãy ghi rõ điều này trong đặc tả.

## 5. Integer overflow: lỗi kiểm tra tưởng đúng nhưng vẫn sai

Một phép tính có thể tràn trước khi được so sánh:

~~~java
int total = HEADER_BYTES + payloadLength;
if (total > MAX_FRAME_BYTES) {
    reject();
}
~~~

Nếu `payloadLength` rất lớn, phép cộng kiểu int có thể overflow thành số âm hoặc số nhỏ, khiến kiểm tra sai.

### 5.1. Tính bằng long trước

~~~java
long totalLength = (long) HEADER_BYTES + payloadLength;

if (totalLength > MAX_FRAME_BYTES) {
    reject();
}
~~~

Với giá trị unsigned 32-bit, cộng header trong `long` an toàn. Tổng quát hơn, dùng `Math.addExact` để phép cộng overflow được phát hiện:

~~~java
long total;
try {
    total = Math.addExact(headerLength, payloadLength);
} catch (ArithmeticException overflow) {
    throw new CorruptedFrameException("Frame length overflow", overflow);
}
~~~

### 5.2. Nhân count với item size cũng phải an toàn

Sai:

~~~java
int allocation = recordCount * RECORD_BYTES;
byte[] records = new byte[allocation];
~~~

Đúng hơn:

~~~java
long allocation;
try {
    allocation = Math.multiplyExact(
        (long) recordCount,
        (long) RECORD_BYTES
    );
} catch (ArithmeticException overflow) {
    throw new CorruptedFrameException("Record size overflow", overflow);
}

if (recordCount < 0
        || recordCount > MAX_RECORDS
        || allocation > MAX_RECORD_BYTES) {
    throw new CorruptedFrameException("Too many records");
}

int safeAllocation = Math.toIntExact(allocation);
~~~

Kiểm tra count và tổng bytes **trước** khi tạo array, list capacity hoặc ByteBuf. Dùng `long` chỉ giải quyết overflow trong phép tính, không tự đặt ra giới hạn tài nguyên hợp lý.

### 5.3. Kiểm tra mọi phép tính phụ thuộc input

Các phép tính cần rà soát:

- `headerBytes + payloadLength`;
- `itemCount * itemSize`;
- `offset + fieldLength`;
- `compressedLength + trailerLength`;
- `currentQueuedBytes + newFrameBytes`;
- `fragmentCount * perFragmentOverhead`.

Với quota cộng dồn, tránh kiểu kiểm tra `used + requested <= limit` nếu phép cộng có thể overflow. Có thể viết:

~~~java
if (requested < 0 || requested > limit - used) {
    reject();
}
~~~

Điều kiện này giả định `0 <= used <= limit` được duy trì; invariant của bộ đếm quota phải được bảo vệ.

## 6. Ví dụ custom ByteToMessageDecoder: kiểm tra trước khi lấy frame

Protocol trong ví dụ:

~~~text
[4 byte unsigned length, big-endian][payload]

- Length tính số byte payload, không tính header.
- Cho phép 1..1 MiB.
- Length = 0 không hợp lệ.
- Không cấp phát buffer theo length khai báo.
~~~

Decoder chỉ đọc header khi đủ, kiểm tra length trước khi cast, đợi đủ payload rồi xuất một retained slice:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;

import java.util.List;

public final class BoundedPayloadDecoder extends ByteToMessageDecoder {
    private static final int HEADER_BYTES = 4;

    private final long maxPayloadBytes;

    public BoundedPayloadDecoder(long maxPayloadBytes) {
        if (maxPayloadBytes < 1
                || maxPayloadBytes > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid maxPayloadBytes");
        }
        this.maxPayloadBytes = maxPayloadBytes;
    }

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        // Chưa đủ header: không đọc và không allocate theo length.
        if (in.readableBytes() < HEADER_BYTES) {
            return;
        }

        in.markReaderIndex();
        long payloadLength = in.readUnsignedInt();

        // Kiểm tra trước cast, allocate, copy hoặc giải nén.
        if (payloadLength == 0) {
            throw new CorruptedFrameException(
                "Empty payload is not allowed"
            );
        }

        if (payloadLength > maxPayloadBytes) {
            throw new TooLongFrameException(
                "Payload length " + payloadLength
                    + " exceeds limit " + maxPayloadBytes
            );
        }

        long totalFrameLength = HEADER_BYTES + payloadLength;
        if (totalFrameLength > HEADER_BYTES + maxPayloadBytes) {
            throw new CorruptedFrameException("Frame size overflow");
        }

        // Header hợp lệ nhưng payload chưa tới đủ: quay lại đầu header.
        if (in.readableBytes() < payloadLength) {
            in.resetReaderIndex();
            return;
        }

        // Không tạo byte[]/ByteBuf theo length không tin cậy.
        // Chỉ xuất view sau khi length hợp lệ và payload đã đủ.
        ByteBuf frame = in.readRetainedSlice((int) payloadLength);
        out.add(frame); // Downstream nhận ownership; không release tại đây.
    }
}
~~~

### 6.1. Vì sao chưa cần cấp phát payload riêng?

`readRetainedSlice(length)` tạo một view chia sẻ vùng nhớ nền và tăng reference count. Nó không tạo mảng payload mới theo length. Decoder có thể chuyển frame sang handler sau khi đã xác thực.

Nếu cần một vùng nhớ độc lập, có thể dùng `in.readBytes(safeLength)` **sau khi** đã kiểm tra giới hạn và đủ dữ liệu. API đó tạo buffer mới và copy; buffer mới sẽ có ownership/release riêng.

### 6.2. Lưu ý về retained slice và memory pinning

Retained slice tiết kiệm copy nhưng vẫn giữ vùng nhớ nền sống. Nếu một frame nhỏ được giữ lâu trong queue, nó có thể giữ cả allocation/cumulation lớn hơn cần thiết. Vì vậy:

- Dùng retained slice khi consumer xử lý nhanh và ownership rõ.
- Cân nhắc copy khi payload cần sống lâu, queue chậm hoặc muốn tách lifetime khỏi cumulation.
- Dù copy hay retained, vẫn phải giới hạn queue và release đúng lúc.

### 6.3. Không tự release input của ByteToMessageDecoder

`ByteToMessageDecoder` quản lý cumulation của nó. Custom decoder không gọi `in.release()` trong `decode`. Output đưa vào `out` đã được bàn giao; downstream sẽ tiêu thụ/release theo contract.

## 7. Dùng LengthFieldBasedFrameDecoder có giới hạn

Với protocol `[4 byte payload length][payload]`, codec có sẵn:

~~~java
private static final int HEADER_BYTES = 4;
private static final int MAX_PAYLOAD_BYTES = 1024 * 1024;

int maxFrameLength = Math.addExact(
    HEADER_BYTES, MAX_PAYLOAD_BYTES
);

pipeline.addLast(
    "frameIn",
    new LengthFieldBasedFrameDecoder(
        maxFrameLength,
        0, // lengthFieldOffset
        4, // lengthFieldLength
        0, // lengthAdjustment
        4  // initialBytesToStrip
    )
);
~~~

`maxFrameLength` giới hạn **toàn bộ frame** theo cách codec tính, gồm header và payload. Nếu payload tối đa 1 MiB, frame tối đa là 1 MiB + 4 byte.

### 7.1. Ý nghĩa các tham số

| Tham số | Ý nghĩa | Ví dụ |
|---|---|---:|
| `maxFrameLength` | Tổng frame tối đa | 1 MiB + 4 |
| `lengthFieldOffset` | Offset trường length từ đầu frame | 0 |
| `lengthFieldLength` | Số byte của length field | 4 |
| `lengthAdjustment` | Bù trừ theo định nghĩa protocol | 0 |
| `initialBytesToStrip` | Số byte bỏ khỏi frame output | 4 |

Nếu length field tính cả header hoặc nằm sau magic/version, cần cấu hình khác. Kiểm tra ví dụ của protocol cụ thể, không copy các tham số này một cách máy móc.

### 7.2. Decoder built-in bảo vệ gì và không bảo vệ gì?

Nó phát hiện frame vượt giới hạn và xử lý cumulation/framing chuẩn. Nhưng nó không tự giới hạn:

- Tổng số kết nối đang hoạt động;
- Tổng số frame đang nằm trong queue nghiệp vụ;
- Dung lượng dữ liệu sau giải nén;
- Số record lồng bên trong payload;
- Thời gian một peer giữ frame dang dở;
- Tổng bytes outbound đang chờ client đọc.

Giới hạn frame là lớp bảo vệ cần thiết, không phải ngân sách bộ nhớ toàn server.

## 8. Không cấp phát trước khi payload đã được xác thực

Một số code tự viết thường mắc lỗi:

~~~java
long declared = in.readUnsignedInt();

// SAI: allocation diễn ra trước khi validate.
ByteBuf payload = ctx.alloc().buffer((int) declared);

if (declared > MAX_PAYLOAD_BYTES) {
    throw new TooLongFrameException();
}
~~~

Đổi thứ tự:

~~~java
long declared = in.readUnsignedInt();

if (declared < MIN_PAYLOAD_BYTES
        || declared > MAX_PAYLOAD_BYTES) {
    throw new CorruptedFrameException("Invalid payload size");
}

if (in.readableBytes() < declared) {
    // Không cần allocate payload mới để chờ.
    return;
}

int safeLength = (int) declared;
ByteBuf payload = ctx.alloc().buffer(safeLength, safeLength);
try {
    payload.writeBytes(in, safeLength);
    out.add(payload);
    payload = null; // Ownership đã chuyển vào out.
} finally {
    if (payload != null) {
        payload.release(); // Chỉ release nếu chưa bàn giao.
    }
}
~~~

Đoạn này minh họa đường copy. Khi dùng `out.add(payload)`, decoder chuyển quyền cho pipeline và không release output. `payload=null` giúp biểu diễn rằng biến cục bộ không còn giữ ownership; trong code production nên đóng gói rõ hơn để tránh nhầm lẫn.

**Tốt hơn trong nhiều decoder:** dùng `readRetainedSlice` để không copy nếu consumer không giữ frame lâu. Dù vậy, kiểm tra length và payload availability vẫn phải đi trước.

### 8.1. Không cast trước khi kiểm tra

Sai:

~~~java
int length = (int) in.readUnsignedInt();
if (length > MAX_PAYLOAD_BYTES) {
    reject();
}
~~~

Cast từ unsigned long sang int trước kiểm tra có thể biến giá trị lớn thành số âm. Đúng:

~~~java
long declared = in.readUnsignedInt();
if (declared > MAX_PAYLOAD_BYTES) {
    reject();
}
int length = (int) declared;
~~~

## 9. Ngân sách bộ nhớ theo ba cấp

Một giới hạn per-frame không đủ để kiểm soát bộ nhớ. Nên thiết kế ít nhất ba cấp:

| Cấp | Ví dụ giới hạn | Mục tiêu |
|---|---|---|
| **Per frame** | Payload tối đa 1 MiB | Không một frame nào yêu cầu lượng dữ liệu quá lớn |
| **Per Channel** | Pending inbound/outbound tối đa 4 MiB, tối đa 100 request đang xử lý | Một client không chiếm hết tài nguyên |
| **Global server** | Tổng bytes đang xử lý tối đa theo capacity máy, số connection tối đa | Nhiều client không cộng dồn vượt ngân sách |

Các con số chỉ minh họa. Chọn giới hạn dựa trên memory budget, traffic, latency và kích thước hợp lệ của protocol.

### 9.1. Tổng bộ nhớ không chỉ là payload

~~~text
Tổng tài nguyên liên quan mạng
  = cumulation buffers
  + decoded frames đang chờ
  + application request/response queues
  + TLS buffers và codec state
  + outbound pending writes
  + object/metadata cho mỗi connection
  + allocator pools và overhead
~~~

Không cộng chính xác các thành phần này bằng một công thức đơn giản nếu allocator pooling/chia sẻ vùng nhớ, nhưng sơ đồ giúp tránh chỉ nhìn vào payload length.

### 9.2. Quota cộng dồn cần thao tác nguyên tử

Nếu nhiều EventLoop cùng nhận frame, một biến `long usedBytes` không được cập nhật không đồng bộ. Cần cơ chế atomic/semaphore hoặc quota owner theo thread. Ý tưởng reserve:

~~~java
final class ByteBudget {
    private final long limit;
    private final java.util.concurrent.atomic.AtomicLong used =
        new java.util.concurrent.atomic.AtomicLong();

    ByteBudget(long limit) {
        if (limit <= 0) {
            throw new IllegalArgumentException("limit must be positive");
        }
        this.limit = limit;
    }

    boolean tryReserve(long bytes) {
        if (bytes < 0 || bytes > limit) {
            return false;
        }

        for (;;) {
            long current = used.get();

            // Dạng trừ tránh current + bytes bị overflow.
            if (bytes > limit - current) {
                return false;
            }

            if (used.compareAndSet(current, current + bytes)) {
                return true;
            }
        }
    }

    void release(long bytes) {
        if (bytes <= 0) {
            throw new IllegalArgumentException("bytes must be positive");
        }

        for (;;) {
            long current = used.get();
            if (bytes > current) {
                throw new IllegalStateException("Release exceeds reserved bytes");
            }
            if (used.compareAndSet(current, current - bytes)) {
                return;
            }
        }
    }

    long usedBytes() {
        return used.get();
    }
}
~~~

Đây là bộ đếm tổng minh họa. CAS ngăn bộ đếm đi xuống dưới 0, nhưng nếu một reservation bị release hai lần trong khi các reservation khác vẫn còn, bộ đếm tổng không thể tự nhận diện quyền nào bị trả lặp. Vì vậy, trong code thực tế hãy tạo một **lease riêng cho mỗi lần reserve**, có cờ atomic để chỉ cho phép close/release một lần. Gắn lease với request/frame và trả lease khi dữ liệu thực sự rời khỏi queue/consumer.

### 9.3. Reserve và ByteBuf lifetime phải đồng bộ

Nếu một retained frame chuyển từ decoder sang worker, ngân sách phải được giữ cho đến khi worker release frame. Nếu decoder reserve rồi reject trước khi tạo frame, phải trả quota. Nếu task bị cancel trước khi chạy, owner của task bị hủy phải trả quota.

Một pattern tốt là đóng gói `ByteBuf` và quota lease vào một object có vòng đời rõ, với thao tác close/release idempotent được đồng bộ. Không để buffer và counter đi qua hai queue độc lập mà không có một owner thống nhất.

## 10. Nested length, count và cấu trúc nhiều tầng

Một frame ngoài hợp lệ có thể chứa nhiều trường bên trong:

~~~text
[frameLength]
    [recordCount]
       [recordLength][record]
       [recordLength][record]
       ...
~~~

Phải kiểm tra từng trường trước khi tạo array/list/object.

### 10.1. Count không được điều khiển trực tiếp allocation

Sai:

~~~java
int count = in.readInt();
List<Record> records = new ArrayList<>(count);
~~~

Peer có thể khai báo count cực lớn khiến ArrayList allocate backing array hoặc gây vòng lặp rất dài.

Đúng hơn:

~~~java
long count = in.readUnsignedInt();

if (count > MAX_RECORDS) {
    throw new CorruptedFrameException("Too many records");
}

// Chỉ cast sau khi kiểm tra.
int safeCount = (int) count;
List<Record> records = new ArrayList<>(safeCount);
~~~

Vẫn cần kiểm tra còn đủ bytes cho mỗi record, tổng bytes và tổng thời gian xử lý. Một triệu record rỗng có thể chiếm CPU/object overhead đáng kể dù payload không lớn.

### 10.2. Nested length và tổng frame

Ví dụ có 100 records, mỗi record tối đa 64 KiB. Không được suy ra tổng tối đa chỉ từ một trường nếu protocol cho phép các record cộng dồn. Kiểm tra:

- Mỗi record length ≤ giới hạn record;
- Tổng length cộng dồn ≤ giới hạn frame;
- Count ≤ giới hạn record count;
- Header/metadata cộng payload không vượt frame max;
- Các phép cộng/nhân không overflow.

### 10.3. Offset và slice phải nằm trong vùng readable

Khi parse field ở offset:

~~~java
if (offset < 0 || fieldLength < 0
        || (long) offset + fieldLength > in.readableBytes()) {
    throw new CorruptedFrameException("Field outside frame");
}
~~~

Dùng phép cộng `long` để tránh overflow của `offset + fieldLength`. Đảm bảo offset tương đối đúng với `readerIndex` và API absolute hay relative mà bạn chọn.

## 11. Compression bomb: giới hạn cả compressed lẫn decompressed size

Một payload nén nhỏ có thể giải nén thành dữ liệu rất lớn. Chỉ giới hạn kích thước bytes truyền trên mạng là chưa đủ.

Ví dụ:

~~~text
Compressed payload:      50 KiB
Declared uncompressed:  500 MiB
~~~

Nếu decoder tạo buffer 500 MiB trước khi kiểm tra, server có thể bị DoS.

Cần giới hạn:

- Compressed frame bytes;
- Uncompressed output bytes;
- Tỷ lệ nén tối đa nếu protocol cần;
- Số block/chunk;
- Thời gian CPU giải nén;
- Tổng dữ liệu giải nén đang chờ;
- Cấu trúc nested sau giải nén.

### 11.1. Kiểm tra declared uncompressed length

~~~java
long uncompressedLength = in.readUnsignedInt();

if (uncompressedLength > MAX_UNCOMPRESSED_BYTES) {
    throw new TooLongFrameException("Uncompressed payload too large");
}

int safeLength = (int) uncompressedLength;
// Chỉ sau đây mới tạo destination có giới hạn.
~~~

Không tin trường khai báo chỉ vì nó nằm trong một frame đã qua framing. Nó vẫn là dữ liệu do peer kiểm soát.

### 11.2. Giới hạn trong lúc giải nén, không chỉ trước

Một số định dạng có thể không cung cấp kích thước output đáng tin hoặc output có thể vượt khai báo. Bộ giải nén phải được cấu hình/bao quanh bởi một **output cap**: dừng ngay khi vượt số bytes cho phép. Không đợi giải nén xong mới kiểm tra `output.length`.

## 12. Slowloris: frame hợp lệ nhưng gửi quá chậm

Giới hạn max frame ngăn frame quá lớn, nhưng không ngăn peer khai báo frame 1 MiB hợp lệ rồi gửi một byte mỗi vài chục giây. Decoder giữ cumulation và connection trong thời gian dài.

Các biện pháp:

- Idle/read timeout để đóng connection không có dữ liệu;
- Deadline tuyệt đối cho thời gian hoàn thành một frame sau byte đầu/header;
- Giới hạn số connection có frame dang dở;
- Giới hạn bytes pending và số request in-flight;
- Rate limit theo IP/account/tenant theo chính sách;
- Dọn cumulation/Channel state khi inactive;
- Không cấp phát trước đủ payload nếu không cần.

`ReadTimeoutHandler` có thể phát hiện một khoảng thời gian không có read, nhưng peer gửi nhỏ giọt liên tục có thể tránh idle timeout. Nếu cần giới hạn **thời gian hoàn thành frame**, phải theo dõi deadline của frame, không chỉ thời gian giữa hai lần read.

Không dùng `Thread.sleep` trong decoder để chờ frame. Việc đó chặn EventLoop và làm ảnh hưởng mọi Channel cùng EventLoop.

## 13. UDP và giới hạn datagram

UDP bảo tồn ranh giới datagram ở tầng transport, nhưng payload vẫn là dữ liệu không đáng tin cậy. Cần kiểm tra:

- Kích thước datagram và giới hạn protocol;
- Header/count/length bên trong datagram;
- Tổng bytes và số records;
- Fragmentation do ứng dụng tự thiết kế;
- Sender/peer identity và xác thực;
- Không tạo buffer theo length khai báo nếu datagram thực tế chưa có đủ bytes.

Không dùng cơ chế cumulation TCP để ghép datagram từ các peer khác nhau. Nếu một datagram chứa nhiều record, parse **trong phạm vi datagram đó** và kiểm tra mỗi record không vượt vùng readable.

## 14. Ví dụ server Netty: giới hạn inbound trước khi tạo String

Server sau dùng Netty 4.1.x, Java 11+, protocol `[4-byte payload length][UTF-8 bytes]`, payload tối đa 64 KiB. Framing decoder kiểm tra giới hạn trước khi StringDecoder tạo String. Business handler chỉ nhận String đã qua framing.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;

import java.nio.charset.StandardCharsets;

public final class BoundedTextServer {
    private static final int PORT = 9000;
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;
    private static final int HEADER_BYTES = 4;

    private static final class TextHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {

            // Ví dụ xử lý ngắn; không làm blocking I/O tại đây.
            if ("ping".equals(request)) {
                ctx.writeAndFlush("pong");
            } else {
                ctx.writeAndFlush("accepted");
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: phân loại TooLongFrameException,
            // protocol violation và lỗi khác; không log payload.
            ctx.close(); // Đóng child Channel bị lỗi.
        }
    }

    public static void main(String[] args) throws InterruptedException {
        int maxFrameLength =
            Math.addExact(MAX_PAYLOAD_BYTES, HEADER_BYTES);

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("boundedFrame",
                                new LengthFieldBasedFrameDecoder(
                                    maxFrameLength,
                                    0, 4, 0, 4))
                            .addLast("utf8",
                                new StringDecoder(StandardCharsets.UTF_8))
                            // Encoder ở mục 15, cùng package với server.
                            .addLast("boundedOut",
                                new BoundedUtf8FrameEncoder(MAX_PAYLOAD_BYTES))
                            .addLast("business", new TextHandler());
                    }
                });

            Channel listener =
                bootstrap.bind("127.0.0.1", PORT).sync().channel();

            System.out.println("Listening at " + listener.localAddress());
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 14.1. Giới hạn được áp ở đâu?

- `LengthFieldBasedFrameDecoder` nhận bytes từ transport.
- Khi đủ header, nó đọc length và kiểm tra `maxFrameLength`.
- Nếu frame vượt giới hạn, decoder ném `TooLongFrameException` theo cơ chế codec; không chờ tích lũy toàn bộ payload quá dài.
- Chỉ frame hợp lệ mới được chuyển sang `StringDecoder`.
- `StringDecoder` tạo String từ payload đã định khung.

### 14.2. Vì sao StringDecoder không thể là lớp bảo vệ đầu tiên?

Nếu StringDecoder chạy trước framing, nó có thể tạo String từ một chunk lớn hoặc chunk chứa nhiều frame. Lúc đó application đã tạo object String trước khi xác định từng frame và giới hạn đúng theo protocol. Framing phải xảy ra trước bước chuyển payload thành object nghiệp vụ.

### 14.3. Outbound cũng cần giới hạn

Inbound max frame không tự bảo vệ server khỏi việc business tạo response quá lớn. Validate kích thước response theo **byte length** trước khi encode/allocate; giới hạn pending outbound bytes và theo dõi `Channel.isWritable()`. Không để một client đọc chậm khiến server giữ vô hạn response buffers.

## 15. Custom outbound encoder: validate trước khi ghi

Ví dụ encoder nhận `CharSequence`, đo UTF-8 byte length, từ chối nếu quá giới hạn rồi mới ghi header và payload vào output buffer:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToByteEncoder;
import io.netty.handler.codec.TooLongFrameException;

public final class BoundedUtf8FrameEncoder
        extends MessageToByteEncoder<CharSequence> {

    private static final int HEADER_BYTES = 4;
    private final int maxPayloadBytes;

    public BoundedUtf8FrameEncoder(int maxPayloadBytes) {
        if (maxPayloadBytes <= 0
                || maxPayloadBytes > Integer.MAX_VALUE - HEADER_BYTES) {
            throw new IllegalArgumentException("Invalid maxPayloadBytes");
        }
        this.maxPayloadBytes = maxPayloadBytes;
    }

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            CharSequence message,
            ByteBuf out) {

        // Tính số byte UTF-8, không dùng message.length().
        int payloadBytes = ByteBufUtil.utf8Bytes(message);

        if (payloadBytes > maxPayloadBytes) {
            throw new TooLongFrameException(
                "Outbound payload exceeds " + maxPayloadBytes
            );
        }

        // Chỉ reserve/write sau khi kiểm tra.
        int requiredBytes = Math.addExact(HEADER_BYTES, payloadBytes);
        out.ensureWritable(requiredBytes);
        out.writeInt(payloadBytes);
        ByteBufUtil.writeUtf8(out, message);
    }
}
~~~

Encoder này gộp cả encode text và length-prefix, tránh phải tính độ dài bằng một lần encode tạm rồi lại encode lần nữa. `MessageToByteEncoder` quản lý output buffer và input message theo contract của codec. Không giữ `out` hoặc truy cập sau khi encode kết thúc.

### 15.1. Đặt encoder đúng vị trí

Trong pipeline, thêm encoder **trước business handler** để outbound từ business đi ngược qua nó:

~~~java
pipeline.addLast("boundedOut", new BoundedUtf8FrameEncoder(MAX_PAYLOAD));
pipeline.addLast("business", new TextHandler());
~~~

Nếu gọi `ctx.writeAndFlush(response)` từ business handler, outbound event đi về head qua `boundedOut`. Nếu gọi `channel.writeAndFlush`, sự kiện bắt đầu ở tail; vẫn đi qua handler nếu handler nằm trên pipeline.

### 15.2. Nếu encoder từ chối message

`TooLongFrameException` được truyền qua outbound Future/exception path của Netty. Business cần quan sát Future thất bại và áp chính sách phù hợp, chẳng hạn reject request, đóng Channel hoặc trả lỗi protocol nhỏ. Không retry vô hạn với cùng message quá lớn.

## 16. Kiểm thử giới hạn bằng EmbeddedChannel

`EmbeddedChannel` giúp kiểm tra decoder/encoder mà không mở socket. Các ví dụ dùng JUnit 5 và Netty 4.1.x.

### 16.1. Test A — Header quá lớn bị từ chối dù chưa có payload

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class OversizedHeaderTest {
    @Test
    void rejectsDeclaredLengthBeforePayloadArrives() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new BoundedPayloadDecoder(1024));

        try {
            // Length = 1025, chỉ gửi header, không gửi payload.
            assertThrows(DecoderException.class, () ->
                channel.writeInbound(
                    Unpooled.wrappedBuffer(
                        new byte[] {0, 0, 4, 1}
                    )
                )
            );
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

`CorruptedFrameException` và `TooLongFrameException` thuộc hệ exception decoder của Netty nên thường được bọc/đưa ra như `DecoderException` qua EmbeddedChannel. Test xác nhận decoder từ chối **ngay khi đọc header**, không cần payload 1025 byte.

### 16.2. Test B — Payload đúng bằng giới hạn được chấp nhận

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class MaximumAllowedPayloadTest {
    @Test
    void acceptsPayloadExactlyAtConfiguredLimit() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new BoundedPayloadDecoder(3));

        try {
            ByteBuf wire = Unpooled.buffer();
            wire.writeInt(3);
            wire.writeBytes(new byte[] {10, 20, 30});

            assertTrue(channel.writeInbound(wire));

            ByteBuf frame = channel.readInbound();
            try {
                assertNotNull(frame);
                assertEquals(3, frame.readableBytes());
                assertEquals(10, frame.readUnsignedByte());
                assertEquals(20, frame.readUnsignedByte());
                assertEquals(30, frame.readUnsignedByte());
            } finally {
                if (frame != null) {
                    frame.release();
                }
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test xác minh giới hạn là inclusive: `length == maxPayloadBytes` hợp lệ. Frame output là retained slice và test nhận ownership qua `readInbound()` nên phải release.

### 16.3. Test C — Header bị chia qua nhiều lần nhận

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class FragmentedHeaderTest {
    @Test
    void waitsUntilAllLengthBytesArrive() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new BoundedPayloadDecoder(16));

        try {
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 0})
            ));
            assertNull(channel.readInbound());

            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 2, 65, 66})
            ));

            ByteBuf frame = channel.readInbound();
            try {
                assertNotNull(frame);
                assertEquals(2, frame.readableBytes());
                assertEquals(65, frame.readUnsignedByte());
                assertEquals(66, frame.readUnsignedByte());
            } finally {
                if (frame != null) {
                    frame.release();
                }
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Hai byte đầu được giữ trong cumulation. Lần sau thêm hai byte header và hai payload bytes, decoder mới phát frame.

### 16.4. Test D — Header hợp lệ nhưng payload chưa đủ

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class IncompletePayloadTest {
    @Test
    void doesNotEmitOrLoseHeaderWhenPayloadIsPartial() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new BoundedPayloadDecoder(16));

        try {
            // Length=4 nhưng hiện chỉ có 2 payload bytes.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(
                    new byte[] {0, 0, 0, 4, 11, 22}
                )
            ));
            assertNull(channel.readInbound());

            // Hai bytes còn lại hoàn tất frame.
            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {33, 44})
            ));

            ByteBuf frame = channel.readInbound();
            try {
                assertNotNull(frame);
                assertEquals(4, frame.readableBytes());
                assertEquals(11, frame.readUnsignedByte());
                assertEquals(22, frame.readUnsignedByte());
                assertEquals(33, frame.readUnsignedByte());
                assertEquals(44, frame.readUnsignedByte());
            } finally {
                if (frame != null) {
                    frame.release();
                }
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test này phát hiện lỗi đọc header rồi return mà không reset `readerIndex`.

### 16.5. Test E — Length bằng 0 theo policy bị từ chối

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class EmptyPayloadPolicyTest {
    @Test
    void rejectsZeroLengthWhenProtocolDisallowsIt() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new BoundedPayloadDecoder(16));

        try {
            assertThrows(DecoderException.class, () ->
                channel.writeInbound(
                    Unpooled.wrappedBuffer(new byte[] {0, 0, 0, 0})
                )
            );
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Nếu protocol cho phép frame rỗng, hãy đổi decoder policy và test riêng. Không coi length 0 là lỗi phổ quát của mọi giao thức.

### 16.6. Test F — Built-in decoder từ chối frame vượt max

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class BuiltInMaxFrameTest {
    @Test
    void lengthFieldDecoderEnforcesTotalFrameLimit() {
        // Frame max = 4-byte header + 3-byte payload = 7.
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(7, 0, 4, 0, 4)
        );

        try {
            // Khai báo payload 4 bytes => tổng frame 8 > 7.
            assertThrows(DecoderException.class, () ->
                channel.writeInbound(
                    Unpooled.wrappedBuffer(new byte[] {0, 0, 0, 4})
                )
            );
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test nhấn mạnh `maxFrameLength` tính cả header trong layout đã chọn. Không gửi payload vẫn đủ để phát hiện tổng frame vượt max sau khi đọc length field.

## 17. Các lỗi thường gặp và cách sửa

| Lỗi | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| `new byte[(int) length]` ngay sau parse | Length chưa được xác thực | Validate min/max và cast sau |
| `readInt()` cho unsigned length | Giá trị lớn thành số âm | `readUnsignedInt()` vào long |
| `HEADER + length` kiểu int | Integer overflow | Tính long/`Math.addExact` |
| `count * itemSize` không kiểm tra | Overflow hoặc cấp phát list lớn | `Math.multiplyExact` và max count |
| Dùng `String.length()` làm byte length | UTF-8 nhiều byte | Tính số byte theo charset |
| Coi max frame là max memory server | Nhiều Channel/queue cộng dồn | Per-frame, per-channel, global budgets |
| Chỉ giới hạn compressed bytes | Decompression bomb | Giới hạn output và ratio |
| Chỉ dùng ReadTimeoutHandler | Peer gửi nhỏ giọt | Deadline hoàn thành frame |
| Dùng `capacity` thay `readableBytes` | Đọc byte chưa nhận | Kiểm tra readable bytes |
| Allocate trước khi payload đủ | Giữ memory cho peer chậm | Cumulate có giới hạn, allocate sau validate |
| Retained slice giữ lâu trong queue | Pin vùng nhớ nền | Bounded queue hoặc copy |
| Outbound không có max | Server tự tạo response quá lớn | Validate trước encode và watermarks |
| Release quota sai số lần | Counter âm hoặc budget sai | Lease gắn với owner, cleanup một lần |
| Block EventLoop để chờ payload | Ảnh hưởng nhiều Channel | Return, timeout và event-driven flow |

## 18. Bài tập vận dụng

### Bài tập 1 — unsigned length

Một header 4 byte là `FF FF FF FF`. Giá trị khi đọc bằng `readInt()` khác gì so với `readUnsignedInt()`? Vì sao phải kiểm tra max trước khi cast sang int?

### Bài tập 2 — overflow

Với `headerLength=16` và `payloadLength` do client gửi, viết kiểm tra tổng frame không overflow. Mở rộng cho `recordCount * recordSize` và `offset + fieldLength`.

### Bài tập 3 — custom decoder

Viết `ByteToMessageDecoder` nhận unsigned 32-bit length, payload tối đa 64 KiB, length 0 bị từ chối. Decoder phải chờ đủ header/payload, reset đúng index, phát retained slice và không allocate theo length chưa kiểm tra.

### Bài tập 4 — built-in decoder

Cấu hình `LengthFieldBasedFrameDecoder` cho layout `[2-byte magic][1-byte version][4-byte payload length][payload]`. Xác định offset=3, lengthFieldLength=4, adjustment=0, strip=7 và maxFrameLength=7+maxPayload. Kiểm thử một frame quá giới hạn.

### Bài tập 5 — ngân sách bộ nhớ

Server có 500 Channel, mỗi Channel tối đa 4 MiB pending inbound. Tính giới hạn lý thuyết và phân tích vì sao vẫn phải dành ngân sách cho TLS, outbound writes, object overhead và allocator pools. Đề xuất global cap thấp hơn tổng per-channel cực đại.

### Bài tập 6 — nested records

Một frame khai báo 200.000 records, mỗi record có length riêng. Đề xuất max record count, max record length, tổng record bytes, kiểm tra count và timeout để tránh CPU/memory DoS.

### Bài tập 7 — compression bomb

Compressed payload 100 KiB khai báo uncompressed 1 GiB. Viết các bước validate compressed length, uncompressed length, compression ratio và output cap trong lúc giải nén.

### Bài tập 8 — slowloris

Peer khai báo frame hợp lệ 1 MiB nhưng gửi một byte mỗi giây. Vì sao max frame và idle timeout riêng lẻ có thể chưa đủ? Thiết kế deadline hoàn thành frame và giới hạn số frame dang dở.

### Bài tập 9 — ownership và budget lease

Một decoder reserve quota 64 KiB, xuất retained slice sang worker. Mô tả ai giữ lease, ai release nếu parse lỗi, queue reject, task cancel trước khi chạy và task hoàn tất. Đảm bảo không release buffer/quota hai lần.

### Bài tập 10 — test suite

Viết JUnit/`EmbeddedChannel` cho length dưới min, bằng min, bằng max, vượt max, unsigned lớn nhất, header phân mảnh, payload thiếu, built-in maxFrameLength và outbound encoder vượt max. Thêm integration test slow-reader/slowloris trên socket thật.

## 19. Checklist trước khi triển khai

- [ ] Xác định mọi field đầu vào có thể ảnh hưởng đến allocation, count, loop hoặc queue.
- [ ] Đọc length theo đúng signedness và byte order của protocol.
- [ ] Kiểm tra min/max **trước cast, allocate, copy hoặc decompress**.
- [ ] Tính tổng length bằng long hoặc phép toán exact; không để integer overflow.
- [ ] Giới hạn cả frame size và nested count/item size.
- [ ] Dùng `LengthFieldBasedFrameDecoder` với `maxFrameLength` gồm đúng phần header/payload.
- [ ] Với custom decoder, kiểm tra header, mark/reset khi thiếu payload và chỉ xuất frame đủ.
- [ ] Không tự release input cumulation của `ByteToMessageDecoder`.
- [ ] Hiểu retained slice chia sẻ memory và có thể pin allocation lâu.
- [ ] Có per-frame, per-Channel và global memory/queue budget.
- [ ] Có output cap cho decompression, không chỉ compressed input cap.
- [ ] Có timeout/deadline cho frame dang dở để chống slowloris.
- [ ] Giới hạn outbound response trước khi encode/cấp phát.
- [ ] Xử lý reject/cancel/shutdown và release quota/buffer đúng owner.
- [ ] Không block EventLoop để chờ payload hoặc budget.
- [ ] Kiểm thử boundary, unsigned, overflow, fragmented header/payload và frame quá lớn bằng EmbeddedChannel.
- [ ] Thêm integration test TCP/TLS và tải nhiều kết nối trước production.

**Kết luận:** Một length field là dữ liệu do peer kiểm soát, không phải chỉ thị cấp phát bộ nhớ. Hãy đọc đúng signedness, kiểm tra min/max và phép tính tổng trước khi cast hoặc allocate; đợi đủ payload; áp ngân sách theo frame, Channel và toàn server; giới hạn cả dữ liệu sau giải nén và thời gian giữ frame dang dở. Kết hợp decoder có giới hạn, ownership `ByteBuf` rõ ràng, backpressure và kiểm thử boundary sẽ giúp Netty xử lý giao thức an toàn trước dữ liệu lớn hoặc cố ý gây quá tải.
