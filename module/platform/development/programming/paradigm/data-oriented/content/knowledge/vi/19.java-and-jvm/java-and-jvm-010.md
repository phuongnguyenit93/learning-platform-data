# ByteBuffer: dữ liệu nhị phân, thứ tự byte và truy cập theo vị trí

Trong chương **Java và JVM** của **Data-Oriented Programming (DOP)**, việc biểu diễn dữ liệu không chỉ dừng ở object, record hay collection. Khi dữ liệu đi qua mạng, file nhị phân, bộ đệm dùng chung hoặc thư viện native, ứng dụng thường phải làm việc với một **dãy byte có bố cục và hợp đồng đọc/ghi xác định**. `java.nio.ByteBuffer` là một công cụ quan trọng của JVM cho nhu cầu ấy.

Giả sử một dịch vụ nhận gói tin gồm **mã nhận dạng, phiên bản, cờ, độ dài payload và các byte nội dung**. Nếu mỗi phía tự đoán cách diễn giải các byte, một số nguyên có thể bị đọc sai do thứ tự byte; một trường độ dài không được kiểm tra có thể dẫn đến cấp phát vô lý; một đoạn dữ liệu chưa nhận đủ có thể bị hiểu nhầm là bản ghi hoàn chỉnh. `ByteBuffer` giúp đọc và ghi dữ liệu nguyên thủy theo một **cursor có trạng thái**, nhưng ứng dụng vẫn phải thiết kế **protocol, giới hạn, ownership và kiểm tra dữ liệu**.

Bài học tập trung vào:

- phân biệt **`capacity`, `position`, `limit` và `mark`**;
- hiểu thao tác **relative** và **absolute**;
- diễn giải **big-endian/little-endian** đúng hợp đồng;
- dùng `allocate`, `allocateDirect`, `wrap`, `slice`, `duplicate` và view có kiểm soát;
- xây codec Java cho gói tin nhị phân và xử lý dữ liệu đến từng phần;
- nhận diện sai lầm về aliasing, dữ liệu chưa hoàn chỉnh, bộ nhớ trực tiếp và đồng thời;
- liên hệ bố cục binary với **SoA/AoS, xử lý theo lô, tính cục bộ, ECS và tối ưu có đo đạc**.

Tư duy DOP nhấn mạnh **định nghĩa hợp đồng dữ liệu rõ, giữ trạng thái biến đổi trong phạm vi kiểm soát và tách xử lý khỏi cách lưu trữ**. DOD giúp quyết định khi nào một bố cục binary liên tục phù hợp hơn object thông thường. **Không nên thay mọi object Java bằng ByteBuffer chỉ vì kỳ vọng tăng tốc**; lợi ích phụ thuộc workload và chi phí chuyển đổi.

## 1. ByteBuffer là gì và giải quyết vấn đề nào?

`ByteBuffer` là một lớp trừu tượng trong `java.nio` biểu diễn một **chuỗi byte có thể đọc/ghi qua các thao tác được kiểm soát bằng cursor**. Nó hỗ trợ:

- đọc/ghi từng `byte` hoặc kiểu nguyên thủy như `short`, `int`, `long`, `float`, `double`;
- đọc/ghi tuần tự hoặc truy cập theo chỉ số tuyệt đối;
- giới hạn một vùng dữ liệu đang có ý nghĩa để đọc;
- chọn thứ tự byte khi diễn giải giá trị nhiều byte;
- tạo các view trên cùng vùng nhớ, hoặc chuyển giữa buffer ở heap và vùng nhớ trực tiếp;
- làm việc với các API I/O dạng channel như `FileChannel` và `SocketChannel`.

Một vài ứng dụng thực tế:

| Tình huống | Vai trò của ByteBuffer | Yêu cầu bổ sung |
|---|---|---|
| Gói tin mạng | Encode/decode header và payload | Framing, giới hạn độ dài, dữ liệu đến thiếu |
| File nhị phân | Đọc bản ghi có offset xác định | Version schema, lỗi file hỏng, byte order |
| Trao đổi với native code | Biểu diễn dữ liệu dạng byte liên tục | ABI, alignment, lifetime, ownership |
| Batch dữ liệu số | Đọc một loạt bản ghi với stride cố định | Kiểu, offset, tính cục bộ, benchmark |
| ECS/engine | Lưu hoặc serialize component dạng binary | ID, schema, snapshot và thay đổi cấu trúc |
| Zero-copy hoặc giảm copy | Truyền view đến consumer phù hợp | Không tái sử dụng bộ nhớ khi còn reader |

**`ByteBuffer` không phải serializer tự động.** Nó không tự biết gói tin có bao nhiêu trường, trường nào là unsigned, hay phiên bản protocol nào tương thích. Những quyết định ấy thuộc **hợp đồng dữ liệu** do ứng dụng định nghĩa.

## 2. Bốn trạng thái cốt lõi: capacity, position, limit, mark

Mỗi buffer có những thông số:

- **`capacity`**: số byte tối đa mà buffer có thể chứa; không đổi trong vòng đời buffer đó.
- **`position`**: chỉ số của byte tiếp theo được đọc/ghi bằng thao tác relative.
- **`limit`**: ranh giới trên **không bao gồm** của vùng dữ liệu đang được thao tác.
- **`mark`**: vị trí được đánh dấu tùy chọn để quay về bằng `reset()`.

Bất biến:

\[
0 \le \mathrm{position} \le \mathrm{limit} \le \mathrm{capacity}
\]

`remaining()` bằng `limit() - position()`, còn `hasRemaining()` cho biết có byte nào trước limit chưa được xử lý hay không.

```text
ByteBuffer capacity = 12, position = 4, limit = 9

offset:    0  1  2  3 | 4  5  6  7  8 | 9 10 11
           đã đi qua |  còn lại       | ngoài limit
                      ^                ^
                   position          limit

remaining = 9 - 4 = 5 byte
```

**`limit` không nhất thiết là số byte đã được ghi từ lúc buffer được tạo.** `allocate(12)` ban đầu có `position=0, limit=12, capacity=12`, dù chưa có gói tin hợp lệ nào. Chính ứng dụng phải quản lý thời điểm buffer chuyển sang trạng thái đọc.

### Ví dụ đọc trạng thái

```java
import java.nio.ByteBuffer;

ByteBuffer buffer = ByteBuffer.allocate(12);
System.out.println(buffer.capacity());   // 12
System.out.println(buffer.position());   // 0
System.out.println(buffer.limit());      // 12

buffer.put((byte) 10);
buffer.put((byte) 20);
buffer.put((byte) 30);
System.out.println(buffer.position());   // 3
System.out.println(buffer.remaining());  // 9: còn chỗ ghi

buffer.flip();
System.out.println(buffer.position());   // 0
System.out.println(buffer.limit());      // 3
System.out.println(buffer.remaining());  // 3: byte có nghĩa để đọc
```

Điểm quan trọng là **một biến `remaining` có ý nghĩa khác nhau tùy chế độ**. Trong chế độ ghi, nó là phần buffer còn chỗ; trong chế độ đọc, nó là phần dữ liệu từ `position` đến `limit` chưa được đọc.

## 3. Chuyển đổi giữa ghi và đọc: flip, clear, rewind, compact

Nhiều lỗi ByteBuffer xuất phát từ việc quên một thao tác chuyển trạng thái.

| Phương thức | Tác động lên cursor | Khi nào dùng |
|---|---|---|
| `flip()` | `limit = position`, `position = 0`, bỏ mark | Vừa ghi xong, chuẩn bị đọc byte đã ghi |
| `clear()` | `position = 0`, `limit = capacity`, bỏ mark | Chuẩn bị ghi đè lại buffer |
| `rewind()` | `position = 0`, giữ limit, bỏ mark | Đọc lại vùng hiện tại từ đầu |
| `compact()` | Dồn byte chưa đọc vào đầu; `position = số byte còn lại`, `limit = capacity` | Đọc xong một phần, cần nhận thêm byte vào phía sau |
| `mark()` | Ghi nhớ position hiện tại | Muốn quay lại cursor sau khi thử đọc |
| `reset()` | Trả position về mark | Quay về điểm đã đánh dấu, nếu mark còn hợp lệ |

```mermaid
flowchart LR
    W["Chế độ ghi<br/>position = số byte đã ghi"] -->|"flip()"| R["Chế độ đọc<br/>[position,limit) là dữ liệu chờ đọc"]
    R -->|"compact()"| W
    R -->|"clear() bỏ dữ liệu chưa đọc ở mức logic"| W
    R -->|"rewind() đọc lại"| R
```

### Thí dụ: vì sao cần compact thay vì clear?

Giả sử buffer đã nhận 10 byte, parser chỉ đọc được 6 byte; còn lại 4 byte đầu của gói tiếp theo:

```text
Trước compact (read mode):
capacity=16, position=6, limit=10

[đã đọc 6 byte][4 byte chưa đọc][vùng chưa dùng]
                ^
             position

Sau compact (write mode):
[4 byte chưa đọc][chỗ trống để nhận thêm 12 byte]
                 ^
              position=4
limit=16
```

Nếu gọi `clear()` ngay, parser mất thông tin về bốn byte chưa đọc — **không nhất thiết các byte bị xóa khỏi RAM**, nhưng vùng ấy được đánh dấu có thể bị ghi đè ở lần đọc tiếp theo. `clear()` chỉ reset trạng thái cursor, **không zero-fill, không bảo vệ dữ liệu bí mật và không hủy mọi tham chiếu cũ**.

### Thao tác mark và reset

```java
ByteBuffer b = ByteBuffer.wrap(new byte[] {10, 20, 30});

int first = Byte.toUnsignedInt(b.get()); // 10, position=1
b.mark();                                // mark=1
int second = Byte.toUnsignedInt(b.get()); // 20, position=2
b.reset();                               // position=1
int again = Byte.toUnsignedInt(b.get());  // 20
```

`reset()` có thể ném `InvalidMarkException` nếu chưa đặt mark hoặc mark đã bị vô hiệu hóa. Trong parser nhị phân có dữ liệu đến từng phần, dùng `duplicate()` như một cursor thử và chỉ commit `position` khi đã có đủ frame thường dễ lý giải hơn việc quản lý mark qua nhiều nhánh lỗi.

## 4. Truy cập tương đối (relative) và tuyệt đối (absolute)

**Relative access** sử dụng và cập nhật `position`:

```java
ByteBuffer b = ByteBuffer.allocate(8);
b.putInt(42);          // Ghi 4 byte, position từ 0 -> 4.
b.putShort((short) 7); // Ghi 2 byte, position từ 4 -> 6.
b.flip();              // position=0, limit=6.

int id = b.getInt();         // 42, position=4.
short status = b.getShort(); // 7, position=6.
System.out.println(b.hasRemaining()); // false.
```

**Absolute access** nhận trực tiếp chỉ số byte, **không thay đổi `position`**:

```java
ByteBuffer b = ByteBuffer.allocate(12);
b.putInt(0, 1001); // Byte [0..4).
b.putInt(4, 2002); // Byte [4..8).
b.putInt(8, 3003); // Byte [8..12).

System.out.println(b.position()); // 0.
System.out.println(b.getInt(4));  // 2002.
System.out.println(b.position()); // Vẫn 0.
```

Absolute access rất hữu ích cho **bản ghi có field offset cố định** hoặc sửa một field trong header sau khi đã ghi các phần khác. Tuy nhiên:

- index là **offset theo byte**, không phải chỉ số `int`;
- `getInt(i)` cần các byte `[i,i+4)` nằm trong giới hạn có thể truy cập;
- relative `getInt()` cần ít nhất 4 byte `remaining()`;
- absolute get/put **không tự cập nhật giới hạn dữ liệu đã được ghi**: nếu ghi bằng absolute rồi gọi `flip()` khi position vẫn 0, limit sẽ thành 0!

### Trường hợp absolute write và flip dễ sai

```java
ByteBuffer header = ByteBuffer.allocate(8);
header.putInt(0, 0x01020304);
header.putInt(4, 99);

// Chưa được gọi flip ngay: position vẫn là 0.
header.position(8); // Công bố rằng 8 byte đầu đã được ghi.
header.flip();      // position=0, limit=8.
```

Khi dùng absolute access ở nhiều nơi, cần một **hợp đồng rõ về vùng đã điền dữ liệu**. Nếu không, lẫn lộn giữa logical length và cursor thường gây mất frame hoặc xuất dữ liệu ngoài phạm vi.

## 5. Thứ tự byte: big-endian và little-endian

Một số nguyên gồm nhiều byte có thể được lưu theo hai thứ tự phổ biến:

- **Big-endian:** byte có trọng số cao nhất đứng trước.
- **Little-endian:** byte có trọng số thấp nhất đứng trước.

Với số 32-bit `0x01020304`:

```text
Giá trị: 0x01020304

Big-endian bytes:     01 02 03 04
Little-endian bytes:  04 03 02 01

Đọc cùng dãy 01 02 03 04:
  big-endian    → 0x01020304
  little-endian → 0x04030201
```

`ByteBuffer` mới mặc định sử dụng `ByteOrder.BIG_ENDIAN` để đọc/ghi kiểu nhiều byte; **không nên dựa vào thứ tự native của CPU khi thiết kế protocol**. Muốn dùng little-endian, gọi `order(ByteOrder.LITTLE_ENDIAN)` ở đối tượng buffer thực hiện phép đọc/ghi.

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

ByteBuffer b = ByteBuffer.allocate(4);
b.order(ByteOrder.BIG_ENDIAN);
b.putInt(0x01020304);

System.out.printf("%02X %02X %02X %02X%n",
    b.get(0) & 0xFF,
    b.get(1) & 0xFF,
    b.get(2) & 0xFF,
    b.get(3) & 0xFF);
// 01 02 03 04

b.flip();
System.out.printf("BE: %08X%n", b.getInt());
// 01020304

b.rewind();
b.order(ByteOrder.LITTLE_ENDIAN);
System.out.printf("LE: %08X%n", b.getInt());
// 04030201
```

**Byte order ảnh hưởng đến các kiểu nhiều byte** như `short/int/long/float/double`, không thay đổi ý nghĩa một byte đơn. Nếu đọc sai endian, chương trình có thể nhận một số **hợp lệ về kiểu nhưng sai hoàn toàn về giá trị** — khác với lỗi thiếu byte vốn thường ném exception.

### Chọn thứ tự byte thế nào?

| Bối cảnh | Quy tắc khuyến nghị |
|---|---|
| Protocol mạng tự thiết kế | Chọn **một endian cố định** trong đặc tả, thường big-endian |
| File nhị phân định dạng đã tồn tại | Tuân thủ endian được file format định nghĩa |
| Header cross-platform | Ghi rõ endian theo từng field; không suy từ hệ điều hành |
| Native interop | Theo ABI/hợp đồng phía native; có thể dùng `ByteOrder.nativeOrder()` khi thực sự được phép |
| Dữ liệu hỗn hợp | Đặt order rõ cho từng view/đoạn cần thiết; tránh thay đổi order ngầm giữa các bước |

**`ByteOrder.nativeOrder()` không phải lựa chọn mặc định cho dữ liệu lưu lâu dài hay truyền qua mạng**: cùng một file cần được giải mã nhất quán trên các kiến trúc khác nhau.

## 6. Java byte là signed: xử lý các trường unsigned

Trong Java, `byte` có miền `-128..127` và `short` có miền `-32768..32767`. Trong protocol, một trường **unsigned 8-bit** có thể có giá trị `0..255`; unsigned 16-bit có thể là `0..65535`.

```java
ByteBuffer b = ByteBuffer.allocate(3);
b.put((byte) 0xFF);
b.putShort((short) 0xCAFE);
b.flip();

int u8 = Byte.toUnsignedInt(b.get());         // 255.
int u16 = Short.toUnsignedInt(b.getShort());  // 51966.
```

Các cách thường dùng:

| Kiểu trên wire | Đọc ByteBuffer | Biểu diễn an toàn trong Java |
|---|---|---|
| Signed 8-bit | `get()` | `byte` hoặc mở rộng thành `int` |
| Unsigned 8-bit | `Byte.toUnsignedInt(get())` | `int` |
| Signed 16-bit | `getShort()` | `short` hoặc `int` |
| Unsigned 16-bit | `Short.toUnsignedInt(getShort())` | `int` |
| Signed 32-bit | `getInt()` | `int` |
| Unsigned 32-bit | `Integer.toUnsignedLong(getInt())` | `long` |
| Signed 64-bit | `getLong()` | `long` |

Với unsigned 64-bit, `long` không chứa được mọi giá trị không âm trong miền `0..2^64-1`; cần một quy ước như `BigInteger` hoặc hai word 32-bit. **Đổi kiểu Java không tự động sửa cấu trúc trên wire.**

Những trường kích thước, chỉ số và phiên bản cần kiểm tra **miền cho phép** trước khi cấp phát, tạo slice, tăng position hay gửi tới phần nghiệp vụ.

## 7. Bố cục dữ liệu binary theo offset cố định

Giả sử một bản ghi cảm biến gồm:

| Field | Kiểu trên wire | Offset | Kích thước |
|---|---|---:|---:|
| `sensorId` | Signed int32 | 0 | 4 byte |
| `timestampMs` | Signed int64 | 4 | 8 byte |
| `temperature` | IEEE-754 float32 | 12 | 4 byte |
| **Tổng** |  |  | **16 byte** |

Một mảng gồm `N` bản ghi có thể chiếm lý thuyết `16 × N` byte nếu format không thêm padding. ByteBuffer không tự chèn padding vào các lệnh `putInt`/`putLong`/`putFloat`; **alignment và layout phải được nêu rõ trong hợp đồng**.

```text
Record 0: [sensorId 4][timestamp 8][temperature 4]
Record 1: [sensorId 4][timestamp 8][temperature 4]
Record 2: [sensorId 4][timestamp 8][temperature 4]

Offset của record i = i * 16
```

### Encode và decode theo chỉ số tuyệt đối

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public final class ReadingLayout {
  private ReadingLayout() {}

  public record Reading(int sensorId, long timestampMs, float temperature) {}
  public static final int STRIDE = 16;

  public static ByteBuffer encodeReadings(Reading[] values) {
    int bytes = Math.multiplyExact(values.length, STRIDE);
    ByteBuffer out = ByteBuffer.allocate(bytes)
                               .order(ByteOrder.LITTLE_ENDIAN);

    for (int i = 0; i < values.length; i++) {
        int base = i * STRIDE;
        Reading r = values[i];
        out.putInt(base, r.sensorId());
        out.putLong(base + 4, r.timestampMs());
        out.putFloat(base + 12, r.temperature());
    }

    // Chỉ absolute writes: cần công bố rõ số byte đã ghi.
    out.position(bytes);
    out.flip();
    return out;
}

  public static Reading decodeReading(ByteBuffer source, int index) {
    if (index < 0 ||
        (long) index * STRIDE + STRIDE > source.limit()) {
        throw new IndexOutOfBoundsException("Record không tồn tại");
    }
    // Đặt endian tại điểm đọc, không trông chờ trạng thái order
    // của một view được tạo ở module khác.
    ByteBuffer b = source.duplicate().order(ByteOrder.LITTLE_ENDIAN);
    int base = index * STRIDE;
    return new Reading(
        b.getInt(base),
        b.getLong(base + 4),
        b.getFloat(base + 12)
    );
}
}
```

**Đặc tính của đoạn mã:** truy cập absolute không thay đổi `source.position()`. `Math.multiplyExact` ngăn overflow khi tính tổng dung lượng; phép so sánh bằng `long` ở phía đọc tránh overflow khi tính byte cuối của record. Ví dụ giả định buffer nguồn bắt đầu bằng **record 0 ở index byte 0** và limit được đặt đúng theo dữ liệu có nghĩa.

**Giới hạn cần ghi rõ:** `temperature` là float32; nếu giá trị nguồn cần độ chính xác cao hơn, việc giảm sang float32 có thể làm thay đổi kết quả. Nếu `Reading[]` có phần tử null, code ném lỗi khi encode; ranh giới nghiệp vụ phải định nghĩa có cho phép null/NaN/Infinity hay không.

### Truy cập theo hàng hay theo cột?

Layout trên là **AoS dạng binary**: mỗi record chứa ba field cạnh nhau. Nếu kernel chỉ cần quét tất cả `temperature`, mỗi giá trị cách nhau 16 byte. Một layout **SoA** tách `sensorId[]`, `timestamp[]`, `temperature[]` có thể giúp quét cột nhiệt độ liên tục, nhưng chi phí chuyển đổi và các phép truy cập đa trường cần được đo.

Điểm quan trọng là **bố cục phụ thuộc mẫu truy cập**. ByteBuffer mang dữ liệu liên tục không tự động tối ưu mọi vòng lặp: stride, alignment, số field cần đọc và working set vẫn quyết định locality.

## 8. allocate, allocateDirect và wrap: nguồn bộ nhớ nằm ở đâu?

Ba cách tạo buffer thông dụng:

```java
ByteBuffer heap = ByteBuffer.allocate(1024);
ByteBuffer direct = ByteBuffer.allocateDirect(1024);
byte[] raw = new byte[1024];
ByteBuffer wrapped = ByteBuffer.wrap(raw);
```

| Phương án | Đặc điểm | Khi phù hợp |
|---|---|---|
| `allocate(n)` | Tạo một heap byte buffer | Dữ liệu nhỏ/vừa, xử lý đơn giản, có thể cần truy cập mảng |
| `allocateDirect(n)` | Backing storage trực tiếp, ngoài Java heap thông thường | Một số đường I/O/native có thể lợi; cân nhắc cấp phát và giải phóng |
| `wrap(byte[])` | Tạo buffer **chia sẻ mảng byte có sẵn** | Adapter trên nguồn đã là `byte[]`, tránh copy khi hợp đồng cho phép |

### `wrap` không tạo snapshot độc lập

```java
byte[] raw = {1, 2, 3, 4};
ByteBuffer view = ByteBuffer.wrap(raw);

view.put(0, (byte) 9);
System.out.println(raw[0]); // 9.

raw[1] = 8;
System.out.println(view.get(1)); // 8.
```

`ByteBuffer.wrap(raw)` thường có `position=0`, `limit=raw.length`, `capacity=raw.length`. Riêng `wrap(raw, offset, length)` đặt **position=offset, limit=offset+length** nhưng capacity vẫn dựa trên toàn mảng; nó **không tạo buffer index 0 đại diện offset đó**. Nếu muốn một view có index 0 tương ứng đoạn đã chọn, hãy kiểm tra cách dùng `slice()` một cách tường minh.

### Direct buffer không phải lựa chọn “luôn nhanh”

`allocateDirect` có thể giảm chi phí copy ở một số đường channel/native, nhưng thường có **chi phí cấp phát cao hơn** và lifetime của vùng nhớ liên quan tới quản lý tài nguyên của JVM. Nó **không** có nghĩa mọi lệnh `getInt` sẽ nhanh hơn heap buffer, cũng không đồng nghĩa dữ liệu được giải phóng đúng thời điểm một biến Java ra khỏi scope.

Khi benchmark, tính **chi phí tạo/tái sử dụng buffer, copy, I/O, footprint và GC/direct memory pressure**. Một pool direct buffer cần hợp đồng ownership rõ, đặc biệt khi view còn được consumer giữ.

## 9. slice, duplicate và asReadOnlyBuffer: view chia sẻ dữ liệu

Các phương thức này tạo **một đối tượng buffer khác có cursor riêng**, nhưng có thể cùng trỏ tới các byte vật lý.

### `slice()`: vùng còn lại thành view bắt đầu ở 0

```java
ByteBuffer original = ByteBuffer.wrap(
    new byte[] {10, 20, 30, 40, 50}
);
original.position(1);
original.limit(4);

ByteBuffer slice = original.slice();
System.out.println(slice.capacity()); // 3.
System.out.println(slice.position()); // 0.
System.out.println(slice.limit());    // 3.
System.out.println(slice.get(0));     // 20.

slice.put(0, (byte) 99);
System.out.println(original.get(1));  // 99: cùng dữ liệu gốc.
System.out.println(original.position()); // Vẫn 1.
```

### `duplicate()`: cùng vùng dữ liệu, cursor độc lập

```java
ByteBuffer original = ByteBuffer.wrap(new byte[] {1, 2, 3, 4});
original.position(2);
ByteBuffer copyCursor = original.duplicate();

copyCursor.get();                // Đọc byte 3, position của copyCursor = 3.
System.out.println(original.position()); // Vẫn 2.
copyCursor.put(0, (byte) 9);
System.out.println(original.get(0));      // 9: byte vẫn chia sẻ.
```

### `asReadOnlyBuffer()`: chặn ghi **qua view**, không đóng băng nguồn

```java
ByteBuffer original = ByteBuffer.wrap(new byte[] {5, 6, 7});
ByteBuffer readOnly = original.asReadOnlyBuffer();
System.out.println(readOnly.isReadOnly()); // true.

original.put(0, (byte) 42);
System.out.println(readOnly.get(0)); // 42: cùng byte vật lý.
// readOnly.put((byte) 1) sẽ ném ReadOnlyBufferException.
```

**Bẫy thường gặp:**

- View **không tự tạo bản sao**; có thể giữ cả backing buffer lớn trong bộ nhớ.
- Vị trí/giới hạn/mark của các view có thể độc lập, nhưng **content vẫn chia sẻ**.
- View chỉ đọc không phải snapshot bất biến nếu nơi khác vẫn có quyền ghi nguồn.
- Một số thao tác tạo view có **quy tắc byte order riêng** theo API và phiên bản Java; nếu đọc trường nhiều byte trên view, **gọi `order(...)` rõ ràng** tại nơi dùng, thay vì tin rằng view luôn giữ nguyên order của nguồn.
- Không giữ view qua thời điểm producer `clear`/`compact` rồi tái sử dụng buffer nếu hợp đồng hứa dữ liệu ổn định.

## 10. View kiểu số: asIntBuffer, asLongBuffer và đơn vị của position

`ByteBuffer` có thể tạo một view diễn giải bytes thành các phần tử nhiều byte, chẳng hạn `asIntBuffer()`. Khi đó **đơn vị chỉ số của view đã đổi từ byte sang `int`**.

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.IntBuffer;

ByteBuffer bytes = ByteBuffer.allocate(16)
                             .order(ByteOrder.LITTLE_ENDIAN);
IntBuffer ints = bytes.asIntBuffer();

ints.put(0, 100);
ints.put(1, 200);

System.out.println(bytes.getInt(0)); // 100.
System.out.println(bytes.getInt(4)); // 200.
System.out.println(ints.capacity()); // 4 int, không phải 16 int.
```

Một `IntBuffer` được tạo tại thời điểm cụ thể có byte order diễn giải **theo order của ByteBuffer lúc tạo view**. Nếu thay `bytes.order(...)` về sau, không nên giả định view `ints` tự đổi cách diễn giải; hãy tạo lại view với order mong muốn.

**Lưu ý:** `asIntBuffer()` dùng vùng **remaining** của `ByteBuffer` tại lúc tạo view, nên `position/limit` của buffer gốc cần được đặt đúng. Số phần tử của view là phần nguyên của `remaining / 4`. Vì thế:

```java
ByteBuffer b = ByteBuffer.allocate(12);
b.position(2);
b.limit(11);  // remaining = 9 byte.
IntBuffer numbers = b.order(ByteOrder.BIG_ENDIAN).asIntBuffer();
System.out.println(numbers.capacity()); // 2 int.
```

Đừng trộn lẫn chỉ số byte và chỉ số phần tử khi chuyển qua lại giữa ByteBuffer và typed view. Với dữ liệu không căn chỉnh, khả năng truy cập và hiệu năng có thể khác theo cách triển khai và kiến trúc; đừng đoán từ tên API.

## 11. Ví dụ đầy đủ: codec gói tin nhị phân có hợp đồng rõ

Ta định nghĩa protocol nhỏ như sau:

| Field | Offset (byte) | Độ dài | Hợp đồng |
|---|---:|---:|---|
| Magic | 0 | 2 | Unsigned 16-bit, giá trị `0xCAFE` |
| Version | 2 | 1 | Unsigned 8-bit, hiện hỗ trợ `1` |
| Flags | 3 | 1 | Unsigned 8-bit |
| Payload length | 4 | 4 | Signed int32, **không âm**, tối đa 1 MiB |
| Payload | 8 | N | Chính xác N byte |

Header có **8 byte**, mọi trường nhiều byte đều **big-endian**. Trường length là độ dài **payload**, không tính header. Chúng ta dùng `byte[]` cho payload ở ranh giới ứng dụng nhằm có snapshot độc lập; đây là lựa chọn ưu tiên **dễ kiểm soát ownership** hơn zero-copy tuyệt đối.

### 11.1. Codec Java 17 (có thể đặt trong `PacketCodec.java`)

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Objects;
import java.util.Optional;

public final class PacketCodec {
    private PacketCodec() {}

    public static final int HEADER_BYTES = 8;
    public static final int MAGIC = 0xCAFE;
    public static final int VERSION = 1;
    public static final int MAX_PAYLOAD = 1024 * 1024;

    // Array có thể bị sửa ở runtime: copy tại ranh giới
    // constructor và accessor để Packet không lộ buffer mutable.
    public record Packet(int version, int flags, byte[] payload) {
        public Packet {
            payload = Objects.requireNonNull(payload, "payload").clone();
        }

        @Override
        public byte[] payload() {
            return payload.clone();
        }
    }

    public static ByteBuffer encode(Packet packet) {
        Objects.requireNonNull(packet, "packet");
        if (packet.version() != VERSION) {
            throw new IllegalArgumentException("Unsupported version");
        }
        if (packet.flags() < 0 || packet.flags() > 255) {
            throw new IllegalArgumentException("Flags outside uint8");
        }
        byte[] payload = packet.payload();
        if (payload.length > MAX_PAYLOAD) {
            throw new IllegalArgumentException("Payload too large");
        }

        ByteBuffer out = ByteBuffer.allocate(
            HEADER_BYTES + payload.length
        ).order(ByteOrder.BIG_ENDIAN);

        out.putShort((short) MAGIC);
        out.put((byte) packet.version());
        out.put((byte) packet.flags());
        out.putInt(payload.length);
        out.put(payload);
        out.flip(); // Ready to send/read.
        return out;
    }

    /**
     * Input phải ở READ mode.
     * Nếu chưa có đủ một frame, trả Optional.empty()
     * và giữ nguyên vị trí của input.
     * Nếu frame hợp lệ và đủ, chỉ tiêu thụ một frame.
     */
    public static Optional<Packet> tryDecode(ByteBuffer input) {
        Objects.requireNonNull(input, "input");
        ByteBuffer cursor = input.duplicate()
                                 .order(ByteOrder.BIG_ENDIAN);
        if (cursor.remaining() < HEADER_BYTES) {
            return Optional.empty();
        }

        int magic = Short.toUnsignedInt(cursor.getShort());
        int version = Byte.toUnsignedInt(cursor.get());
        int flags = Byte.toUnsignedInt(cursor.get());
        int length = cursor.getInt();

        if (magic != MAGIC) {
            throw new IllegalArgumentException("Invalid magic");
        }
        if (version != VERSION) {
            throw new IllegalArgumentException("Unsupported version");
        }
        if (length < 0 || length > MAX_PAYLOAD) {
            throw new IllegalArgumentException("Invalid payload length");
        }
        if (cursor.remaining() < length) {
            return Optional.empty(); // Incomplete payload.
        }

        byte[] body = new byte[length];
        cursor.get(body);
        // Commit input position CHỈ sau khi có frame hoàn chỉnh.
        input.position(cursor.position());
        return Optional.of(new Packet(version, flags, body));
    }
}
```

### Vì sao codec được tách thành hai hàm?

- `encode` nhận dữ liệu miền với `version/flags/payload` và trả ra một buffer ở **read mode**, sẵn sàng cho channel.
- `tryDecode` nhận ByteBuffer ở **read mode**, không cần biết nguồn là socket, file hay dữ liệu test.
- `cursor = input.duplicate()` cho phép **thử parse mà không thay đổi vị trí input** khi frame chưa đủ.
- `order(BIG_ENDIAN)` được đặt rõ tại điểm encode/decode, không phụ thuộc trạng thái ở caller.
- `length` được kiểm tra **trước khi cấp phát** payload.
- `input.position(cursor.position())` chỉ thực hiện sau khi toàn bộ frame được đọc thành công.
- Không đưa buffer nội bộ và ownership nhạy cảm tới phần nghiệp vụ: `Packet` sao chép mảng tại constructor/accessor.

**Lưu ý về copy:** `tryDecode` tạo một mảng `body`, constructor `Packet` lại clone để bảo vệ quyền sở hữu; `encode` lấy bản sao từ `packet.payload()`. Đây là chi phí có chủ đích để ví dụ có contract an toàn. Khi profile cho thấy copy là nút thắt, có thể thiết kế một API nhận view có lifetime rõ, hoặc chuyển quyền sở hữu mà không sao chép, nhưng không nên tự ý bỏ copy rồi giữ cùng kỳ vọng bất biến.

**Quy tắc lỗi:** khi magic/version/length không hợp lệ, parser ném exception và **giữ nguyên vị trí input** vì mới đọc trên duplicate. Caller phải quyết định đóng kết nối, cách ly file, báo lỗi hoặc một chính sách resynchronization được đặc tả; không tự bỏ byte tùy tiện rồi tiếp tục như thể protocol vẫn đồng bộ.

## 12. Nhận dữ liệu chưa đủ: decode theo từng lần đọc

Một lần `read` từ socket/channel **không bảo đảm** trả đủ 8 byte header, càng không bảo đảm trả đủ payload. TCP là byte stream: ranh giới giữa các lần đọc **không trùng** ranh giới gói tin ứng dụng.

Do đó:

1. Nhận thêm byte vào buffer ở **write mode**.
2. Gọi `flip()` để chuyển sang read mode.
3. Thử parse **nhiều frame hoàn chỉnh** đang có.
4. Nếu còn một frame dở dang, **không tiêu thụ phần đầu của nó**.
5. Gọi `compact()` để giữ phần dở dang và chừa chỗ nhận thêm.

```mermaid
flowchart TD
    A["Nhận thêm byte vào staging (write mode)"] --> B["flip() → read mode"]
    B --> C{"Đủ header + payload cho một frame?"}
    C -->|"Có"| D["Decode + tiêu thụ một frame"]
    D --> C
    C -->|"Chưa"| E["compact() giữ byte chưa xử lý"]
    E --> A
    C -->|"Frame sai protocol"| F["Báo lỗi / đóng luồng theo policy"]
```

### 12.1. Kiểm thử gói tin bị chia thành hai phần

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Optional;

var original = new PacketCodec.Packet(
    1, 3, "abc".getBytes(StandardCharsets.UTF_8)
);
ByteBuffer encoded = PacketCodec.encode(original);
byte[] wire = new byte[encoded.remaining()];
encoded.get(wire);

ByteBuffer inbound = ByteBuffer.allocate(wire.length + 4);
inbound.put(wire, 0, 3);  // Chỉ có 3 byte header.
inbound.flip();

int initialPosition = inbound.position();
Optional<PacketCodec.Packet> incomplete =
    PacketCodec.tryDecode(inbound);
if (incomplete.isPresent() ||
    inbound.position() != initialPosition) {
    throw new AssertionError("Incomplete frame đã bị tiêu thụ");
}

inbound.compact(); // Giữ 3 byte đầu ở vị trí [0..3).
inbound.put(wire, 3, wire.length - 3);
inbound.flip();

PacketCodec.Packet parsed = PacketCodec.tryDecode(inbound)
    .orElseThrow(() -> new AssertionError("Thiếu frame"));
if (parsed.flags() != 3 ||
    !Arrays.equals(parsed.payload(), original.payload()) ||
    inbound.hasRemaining()) {
    throw new AssertionError("Giải mã không khớp");
}
```

Đoạn kiểm thử dùng byte trong bộ nhớ, không cần socket; nó chứng minh **tính chất đọc thiếu** và `compact`/`flip`. Chúng ta vẫn phải kiểm thử trường hợp hai frame liên tiếp trong cùng một buffer, frame rỗng, payload đúng giới hạn và header có length âm.

### 12.2. Vòng đọc channel: ý tưởng vận hành

```java
// Giả mã Java, không phải chương trình độc lập.
// staging ban đầu ở write mode, đủ capacity cho frame tối đa.
for (;;) {
    int read = channel.read(staging);  // Có thể đọc ít byte.
    staging.flip();

    while (true) {
        var next = PacketCodec.tryDecode(staging);
        if (next.isEmpty()) break;
        handlePacket(next.get());
    }

    boolean incomplete = staging.hasRemaining();
    staging.compact();

    if (read == -1) {
        if (incomplete) throw new EOFException("Truncated frame");
        break;
    }
    if (read == 0 && channelIsNonBlocking) {
        // Trở về event loop/selector, đợi lần có byte tiếp theo.
        break;
    }
}
```

**Điều kiện của giả mã:** `staging` phải có đủ capacity theo kích thước frame tối đa; nếu hết chỗ mà parser vẫn báo incomplete, phải từ chối frame hoặc thay buffer có giới hạn thay vì quay vòng mãi. Không nên spin khi `read=0` trên channel không blocking. Khi handler ném lỗi, cleanup và quyết định tiếp tục/đóng luồng cần rõ ràng. Nếu EOF đến sau một frame hoàn chỉnh, vòng parse có thể xử lý frame đó rồi kiểm tra phần còn sót.

Tài liệu này không tự xây đầy đủ event loop với selector, TLS, cancellation hay timeout; những phần ấy thuộc kiến trúc I/O của ứng dụng.

## 13. Ghi ra channel cũng có thể chỉ ghi được một phần

Tương tự, một lệnh `WritableByteChannel.write(buffer)` có thể chỉ tiêu thụ **một phần** các byte `remaining`. Không được mặc định một lần `write` đã gửi đủ frame.

### Với channel blocking có tiến triển

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.WritableByteChannel;

static void writeFullyBlocking(
    WritableByteChannel channel,
    ByteBuffer frame
) throws IOException {
    while (frame.hasRemaining()) {
        int written = channel.write(frame);
        if (written < 0) {
            throw new IOException("Channel closed during write");
        }
        if (written == 0) {
            // Tránh busy-spin; với nonblocking channel phải
            // đăng ký readiness và tiếp tục sau.
            throw new IOException("Write made no progress");
        }
    }
}
```

`ByteBuffer.position()` được channel cập nhật theo số byte đã ghi, nên lượt sau tiếp tục từ **đúng byte còn lại**. Trong ứng dụng nonblocking, `write` trả 0 không nhất thiết là lỗi; phải giữ buffer và trở lại khi channel sẵn sàng ghi (ví dụ qua `Selector.OP_WRITE`), không ép đoạn code blocking ở trên làm giải pháp chung.

**Không tái sử dụng hoặc sửa backing buffer trước khi toàn bộ frame được gửi**. Nếu một thread khác thay đổi payload trong lúc channel đang đọc buffer, dữ liệu trên wire có thể không nhất quán.

## 14. Tránh lỗi limit, bounds và kích thước nhận từ bên ngoài

`ByteBuffer` hỗ trợ kiểm tra biên, nhưng không thay thế validation của ứng dụng.

| Tình huống | Hành vi thường gặp | Cần làm |
|---|---|---|
| Relative `getInt()` khi còn ít hơn 4 byte | `BufferUnderflowException` | Kiểm tra `remaining() >= 4` trước khi đọc |
| Relative `putInt()` khi hết chỗ | `BufferOverflowException` | Kiểm tra capacity/remaining hoặc cấp buffer đủ |
| Absolute `getInt(index)` vượt limit | `IndexOutOfBoundsException` | Xác thực index và độ dài field |
| Ghi qua read-only buffer | `ReadOnlyBufferException` | Chọn owner và đường ghi hợp lệ |
| Byte order sai | Có thể đọc thành giá trị khác nhưng **không ném lỗi** | Đặt endian cố định theo protocol |
| Payload length âm hoặc quá lớn | Có thể gây lỗi cấp phát hoặc sử dụng RAM không kiểm soát nếu không kiểm tra | Validate giới hạn trước khi allocate/slice |
| `clear()` nhầm khi còn frame dở dang | Byte logic chưa đọc có nguy cơ bị ghi đè | Dùng `compact()` đúng giao thức |
| `flip()` sau absolute writes nhưng position vẫn 0 | Limit thành 0, frame như rỗng | Công bố logical length bằng position trước flip |

### Kiểm tra số học trước khi tính offset

Đối với buffer có kích thước do client gửi, không nên tính:

```java
// Có rủi ro overflow của int nếu count lớn:
int bytes = count * recordSize;
```

Thay bằng giới hạn rõ:

```java
if (count < 0 || count > MAX_RECORDS) {
    throw new IllegalArgumentException("Invalid record count");
}
int bytes = Math.multiplyExact(count, recordSize);
// Sau đó mới xét hạn mức bộ nhớ và cấp phát.
```

Tương tự, trước khi gọi `position(position + length)`, cần bảo đảm phép cộng không overflow và vùng nằm trong `limit`. Trong parser zero-copy, một view có thể có offset vật lý khác 0; mọi chỉ số phải được diễn giải tương ứng với **buffer/view đang dùng**, không phải luôn tương ứng với mảng gốc.

## 15. ByteBuffer và ranh giới DOP: parse một lần, trả dữ liệu có nghĩa

Một thiết kế dễ bảo trì không để mọi hàm nghiệp vụ tự biết rằng `flags` nằm ở offset 3, `length` ở offset 4 hoặc protocol dùng big-endian.

```mermaid
flowchart LR
    A["Socket / file / binary input"] --> B["Validation + ByteBuffer codec"]
    B --> C["Packet / domain DTO"]
    C --> D["Xử lý nghiệp vụ dạng dữ liệu tường minh"]
    D --> E["Adapter serialize"]
    E --> F["ByteBuffer / channel"]
```

**Lợi ích của ranh giới này:**

1. **Hợp đồng tập trung:** một nơi quyết định endian, field offset, version và giới hạn.
2. **Xử lý tách lưu trữ:** phần nghiệp vụ nhận `Packet` hoặc record có tên trường, không phải các offset khó hiểu.
3. **Giảm mutation ẩn:** ByteBuffer mutable nằm trong codec/I/O; object miền có thể dùng kiểu bất biến hoặc snapshot.
4. **Dễ kiểm thử:** test codec bằng byte cố định, test nghiệp vụ bằng dữ liệu có cấu trúc, không cần mở socket.
5. **Dễ tiến hóa:** đổi binary layout hoặc thêm version không ép mọi consumer thay cách đọc.

Không cần copy ở mọi tầng nếu hiệu năng đòi hỏi khác. Nhưng nếu trả `ByteBuffer.slice()` ra khỏi codec, hợp đồng phải ghi **ai đang sở hữu backing memory, thời điểm hợp lệ và có được tái sử dụng hay không**.

### Định nghĩa rõ phiên bản protocol

Một decoder không nên diễn giải header phiên bản 2 bằng layout của phiên bản 1 mà không kiểm tra. Khi mở rộng schema, có thể:

- giữ header cố định, version chọn codec tương ứng;
- dùng length-delimited fields hoặc các phần mở rộng có quy tắc bỏ qua;
- định nghĩa khả năng tương thích backward/forward rõ ràng;
- dùng checksum/signature nếu threat model hoặc độ tin cậy dữ liệu yêu cầu.

**Magic bytes không phải xác thực an toàn** và một length hợp lệ không chứng minh nội dung payload là dữ liệu nghiệp vụ hợp lệ. Validation mức binary và validation mức nghiệp vụ là **hai bước khác nhau**.

## 16. Buffer mutable, aliasing và vòng đời của snapshot

Trong Java, việc truyền `ByteBuffer` qua nhiều module có thể chia sẻ **cả cursor và backing content** nếu truyền cùng đối tượng; `duplicate()` tách cursor nhưng không tách content.

Ví dụ:

```java
ByteBuffer source = ByteBuffer.wrap(new byte[] {1, 2, 3, 4});
ByteBuffer duplicate = source.duplicate();

duplicate.position(2);
System.out.println(source.position()); // 0: cursor khác.

duplicate.put(0, (byte) 99);
System.out.println(source.get(0)); // 99: content chung.
```

Từ đó suy ra các nguyên tắc:

- Chỉ một chủ thể được phép **ghi** vùng mutable tại một thời điểm, hoặc phải có đồng bộ cụ thể.
- Reader đang giữ view **không được mặc định dữ liệu bất biến** nếu owner vẫn có thể ghi.
- `clear` và `compact` của producer có thể tái sử dụng những byte mà consumer cũ vẫn nhìn thấy.
- Nếu cần snapshot lâu dài, hãy **copy các byte được phép giữ** hoặc chuyển quyền sở hữu.
- Với buffer pool, phải có quy tắc **trả buffer** sau khi mọi consumer dùng xong; không trả chỉ vì hàm parse đã return.

### Trả view zero-copy có điều kiện

Một codec zero-copy có thể trả:

```java
// Đoạn code minh họa khi source đang ở read mode
// và đủ dữ liệu, sau bước xác thực offset/length.
ByteBuffer payloadView = source.slice();
payloadView.limit(payloadLength);
payloadView = payloadView.asReadOnlyBuffer();
```

View trên cùng backing memory. `asReadOnlyBuffer()` ngăn caller ghi qua view ấy, **nhưng không ngăn owner khác sửa nguồn**. Muốn contract thật sự bất biến, phải có ownership độc quyền cho phía đọc, reference counting, snapshot copy hoặc quy tắc phiên bản/đồng bộ. “Zero-copy” chỉ đúng khi đường đi thực tế tránh sao chép; một consumer cuối có thể phải copy vào cấu trúc riêng.

## 17. ByteBuffer khi nhiều thread cùng làm việc

Các buffer có cursor mutable **không được thiết kế để nhiều thread tự do thay `position/limit` cùng lúc**. Dùng chung cùng một đối tượng ByteBuffer và gọi `get()/put()` relative từ nhiều thread có thể làm sai cursor hoặc đọc/ghi đè ngoài mong muốn.

Một số cách tổ chức:

| Tổ chức | Điểm tốt | Điều cần giữ |
|---|---|---|
| Một thread sở hữu buffer I/O | Đơn giản, không tranh chấp cursor | Chuyển dữ liệu cho worker bằng message/snapshot |
| Mỗi worker nhận buffer riêng | Ownership rõ, dễ debug | Tính chi phí copy/transfer |
| Nhiều view theo partition không chồng ghi | Có thể xử lý batch liên tục | Backing shared; phải bảo đảm không có writer ngoài vùng |
| Shared direct/heap backing với đồng bộ | Giảm copy trong một số pipeline | Java Memory Model, barrier, atomicity và lifetime |
| Bất biến ở mức ứng dụng | Nhiều reader cùng đọc | Không có đường ghi ẩn vào backing storage |

**Truy cập absolute `putInt(index)` không tự biến thao tác thành atomic hay thread-safe.** Việc nhiều thread ghi các byte khác nhau có thể hợp lý trong một giao thức phân vùng rõ, nhưng vẫn cần quy tắc công bố khi pha tiếp theo đọc dữ liệu hoàn chỉnh. Đối với chia sẻ dữ liệu giữa thread, dùng cơ chế đồng bộ tương ứng của Java như `java.util.concurrent`, lock, barrier hoặc `VarHandle` khi cần semantics atomic/memory ordering; không dùng `ByteBuffer.order()` như một cơ chế đồng bộ.

### Ví dụ hợp đồng theo pha

```text
Phase A:
  Thread 0 ghi records[0..1000)
  Thread 1 ghi records[1000..2000)
  Không thread nào ghi vào records của thread khác.

Barrier: cả hai writer hoàn thành và dữ liệu được công bố.

Phase B:
  Reader quét records[0..2000) từ snapshot hoàn chỉnh.
```

Để làm điều này với ByteBuffer, hãy xác định **offset theo byte = recordIndex × STRIDE**, bảo đảm không chồng lấn các field, và giữ bản ghi/struct đồng bộ ở mức ứng dụng. Nếu thứ tự dữ liệu hoặc bước cập nhật phụ thuộc toàn cục, barrier và một snapshot riêng có thể cần thiết ngay cả khi vùng ghi không trùng nhau.

## 18. Tính cục bộ, ECS và xử lý theo lô: khi nào binary layout có ích?

Một lợi ích chính của DOD là **chọn biểu diễn theo cách các system thực sự truy cập dữ liệu**.

### Truy cập một record đầy đủ

Nếu handler thường cần `sensorId`, `timestamp` và `temperature` cùng lúc, layout 16 byte mỗi record giúp lấy các field của một record từ vùng gần nhau.

### Quét một trường trên hàng triệu record

Nếu batch chỉ tính trung bình `temperature`, bố trí SoA có cột float liên tục có thể giảm byte không liên quan phải đi qua cache. Tuy nhiên, chuyển AoS → SoA cũng tốn một lượt đọc/ghi và thêm buffer, nên cần tính số lần quét sau chuyển đổi.

### ECS

Một ECS có thể lưu Position/Velocity theo các cột kiểu nguyên thủy hoặc một binary chunk. MovementSystem chỉ đọc component nó cần, không kéo theo chuỗi tên hay metadata giao diện. Nhưng **offset trong chunk không phải entity ID**: khi thêm/xóa component hoặc compact, mapping ID → offset phải được cập nhật. ByteBuffer không tự duy trì những bất biến ấy.

### Xử lý theo lô

Đọc và ghi hàng nghìn record liên tục có thể khấu hao overhead gọi hàm, xử lý I/O và tạo object. Dù vậy, batch size quá lớn có thể tăng peak memory hoặc độ trễ trước khi xuất kết quả. Tối ưu phải dựa trên latency, throughput và memory footprint của workload thật.

### SIMD

ByteBuffer là **một cách biểu diễn dữ liệu liên tục**, không phải lệnh SIMD. Không được suy ra rằng một vòng lặp `getFloat(i * STRIDE)` sẽ tự vector hóa. Compiler/JIT, byte order, alignment, stride, nhánh, phụ thuộc và lựa chọn cấu trúc dữ liệu quyết định cơ hội vector hóa. Đối với kernel số học, `float[]` hoặc các API vector/chuyên biệt đôi khi phù hợp hơn một lớp binary I/O tổng quát.

## 19. Đo hiệu năng: heap, direct, copy và truy cập theo vị trí

Không có lựa chọn luôn nhanh nhất giữa `byte[]`, `ByteBuffer.allocate`, `allocateDirect`, object/record hay primitive array. Nên đặt giả thuyết cụ thể:

| Câu hỏi | Phép đo phù hợp |
|---|---|
| Heap hay direct tốt hơn cho I/O? | End-to-end đọc/ghi channel, có cả allocation và reuse |
| Relative hay absolute access nhanh hơn? | Microbenchmark cùng semantics, cùng layout và giới hạn |
| AoS hay SoA tốt cho truy vấn một field? | Quét cùng workload, tính cả chi phí chuyển đổi |
| Clone payload có quá đắt không? | Throughput, GC, retained memory, p95/p99 |
| `compact()` gây copy nhiều không? | Kích thước frame, chunking, thời gian parsing |
| Buffer pool có ích không? | Allocation rate, direct memory pressure và lỗi lifetime |
| Byte order ảnh hưởng gì? | So sánh đúng format, tránh đổi contract trong benchmark |
| Nhiều worker có tốt hơn một thread? | Thời gian dispatch, copy, barrier, băng thông và kết quả |

**Không thể kết luận chỉ bằng kích thước buffer.** Một buffer nhỏ có thể nằm trong cache; buffer lớn có thể bị giới hạn bởi băng thông RAM; direct buffer có thể giúp một số đường I/O nhưng chậm hơn trong đường tính toán; JIT có thể tối ưu code sau warm-up. Mọi kết quả phải ghi rõ phiên bản JDK, phần cứng, dữ liệu và cách đo.

### Công thức chi phí tổng thể

Với một pipeline binary:

\[
T_{\mathrm{total}} =
T_{\mathrm{read}} +
T_{\mathrm{parse}} +
T_{\mathrm{validate}} +
T_{\mathrm{transform}} +
T_{\mathrm{serialize}} +
T_{\mathrm{write}}.
\]

Nếu đổi sang direct ByteBuffer giảm `T_read` nhưng làm tăng `T_transform` hoặc chi phí lifecycle, thời gian tổng chưa chắc giảm. Nếu `T_parse` chỉ chiếm 5% request, tối ưu parser nhanh gấp đôi chỉ giúp giới hạn một phần nhỏ của latency end-to-end. Cần profile trước khi đánh đổi tính dễ bảo trì lấy code phụ thuộc layout ở nhiều nơi.

## 20. Test codec: byte vàng (golden bytes), round-trip và lỗi biên

Kiểm thử binary phải đi từ **byte trên wire** chứ không chỉ so sánh Java object. Nếu encoder và decoder cùng mắc một lỗi endian, test round-trip vẫn có thể pass dù file/gói tin thực tế không tương thích.

### 20.1. Golden bytes cho gói payload rỗng

Theo protocol mục 11, gói `version=1, flags=2, payload=[]` phải có byte:

```text
CA FE   01   02   00 00 00 00
magic  ver flags length = 0 (big-endian)
```

```java
import java.util.Arrays;
import java.nio.ByteBuffer;

ByteBuffer encoded = PacketCodec.encode(
    new PacketCodec.Packet(1, 2, new byte[0])
);
byte[] actual = new byte[encoded.remaining()];
encoded.get(actual);

byte[] golden = {
    (byte) 0xCA, (byte) 0xFE,
    0x01, 0x02,
    0x00, 0x00, 0x00, 0x00
};
if (!Arrays.equals(actual, golden)) {
    throw new AssertionError("Wire bytes không đúng protocol");
}
```

### 20.2. Kiểm thử round-trip

```java
import java.util.Arrays;

byte[] payload = {0, 1, (byte) 0xFF, 42};
var packet = new PacketCodec.Packet(1, 255, payload);
var encoded = PacketCodec.encode(packet);
var decoded = PacketCodec.tryDecode(encoded)
    .orElseThrow(() -> new AssertionError("Không decode được"));

if (decoded.version() != 1 ||
    decoded.flags() != 255 ||
    !Arrays.equals(decoded.payload(), payload)) {
    throw new AssertionError("Round-trip khác đầu vào");
}
```

### 20.3. Danh sách trường hợp biên

| Ca | Điều cần xác minh |
|---|---|
| Header 0–7 byte | Trả incomplete, giữ nguyên position |
| Header đủ nhưng thiếu payload | Trả incomplete, không tiêu thụ byte |
| Nhiều frame ghép trong một buffer | Decode từng frame theo cursor đúng |
| Payload rỗng | Độ dài 0 hợp lệ nếu contract cho phép |
| Payload vượt giới hạn | Từ chối trước khi cấp phát |
| Length âm | Từ chối, không dùng làm kích thước mảng |
| Magic sai | Từ chối theo policy |
| Version không hỗ trợ | Không tự giải mã theo schema cũ |
| Flags `0xFF` | Đọc thành unsigned 255, không phải -1 |
| Golden bytes nhiều endian | Decode/encode đúng endian chuẩn |
| Absolute field offset sai | Test bắt lỗi không đổi vị trí hoặc ghi đè nhầm |
| `slice/duplicate` | Cursor tách riêng nhưng content chia sẻ |
| View read-only | Ghi qua view bị từ chối; nguồn mutable vẫn ảnh hưởng |
| EOF giữa frame | Báo truncated frame theo hợp đồng |
| Nonblocking `read/write` trả 0 | Không busy-spin hoặc mất dữ liệu |
| Buffer pool reuse | Không sửa dữ liệu consumer còn giữ |

Khi có yêu cầu an toàn cao, bổ sung **fuzz testing** với input nhị phân ngẫu nhiên, budget giới hạn bộ nhớ/CPU và kiểm thử crash recovery. Không nên chỉ dùng test “gửi gì nhận nấy”; dữ liệu hỏng thường làm lộ lỗi validation và vòng đời buffer.

## 21. Những nhầm lẫn phổ biến

**“`capacity` là số byte hợp lệ.”** Không. Nó là sức chứa tối đa của buffer; vùng hợp lệ cần được quản lý qua position/limit và contract.

**“`flip()` xóa buffer.”** Không. Nó chuyển từ trạng thái ghi sang đọc bằng cách đặt position/limit, không xóa nội dung.

**“`clear()` làm sạch mọi byte.”** Không. Nó chỉ reset cursor và có thể khiến byte cũ bị ghi đè sau đó; không dùng để xóa bí mật.

**“Absolute `putInt(0, x)` sẽ tự tăng `position`.”** Không. Nó không thay đổi position; phải công bố logical length đúng trước flip.

**“Byte order của protocol có thể lấy theo CPU.”** Không. Protocol/file phải quy định rõ endian; native order không tự tạo tính tương thích.

**“`get()` của Java trả unsigned byte.”** Không. Cần `Byte.toUnsignedInt` hoặc phép mask phù hợp.

**“`ByteBuffer.wrap(array)` tạo bản sao.”** Không. Nó chia sẻ mảng gốc.

**“`slice/duplicate/asReadOnlyBuffer` đều độc lập về dữ liệu.”** Không. Chúng có thể chia sẻ backing content; read-only view không làm dữ liệu gốc bất biến.

**“`allocateDirect` chắc chắn nhanh hơn `allocate`.”** Không. Direct buffer có overhead và chỉ hữu ích trong một số đường I/O/native; phải đo.

**“Một lần `channel.read` luôn nhận đủ gói tin.”** Không. Phải có framing, xử lý incomplete và `compact`.

**“Một lần `channel.write` luôn gửi hết frame.”** Không. Phải xử lý partial write và giữ buffer tới khi gửi xong.

**“`ByteBuffer` làm mọi truy cập cùng bộ nhớ trở nên thread-safe.”** Không. Cursor và backing content mutable cần ownership/synchronization.

**“Binary layout liên tục đồng nghĩa SIMD tự động.”** Không. Kiểu dữ liệu, stride, JIT và ISA còn quyết định.

**“Round-trip pass nghĩa là protocol đúng.”** Không. Encoder và decoder có thể cùng mắc lỗi; cần golden bytes độc lập.

## 22. Bài tập và tình huống áp dụng

### Tình huống A — Flip bị quên

Một hàm ghi 12 byte bằng `put` rồi trả ByteBuffer cho `FileChannel.write` mà không gọi `flip()`. Điều gì xảy ra?

> **Gợi ý:** Position đang ở 12, limit vẫn bằng capacity; channel đọc từ vị trí 12, không phải từ đầu header. Đặt buffer sang read mode bằng `flip()` trước khi gửi.

### Tình huống B — Đọc file little-endian sai

Một file chứa bốn byte `04 03 02 01` cho trường uint32 và đặc tả nói little-endian. Decoder dùng mặc định big-endian nên trả giá trị khác. Sửa thế nào?

> **Gợi ý:** Tạo view/decoder có `order(ByteOrder.LITTLE_ENDIAN)` trước `getInt`; nếu là unsigned, diễn giải bằng `Integer.toUnsignedLong`. Kiểm thử bằng golden bytes.

### Tình huống C — Parser gói tin 1 MiB

Header khai báo payload dài 1.000.000 byte, nhưng lần đọc đầu chỉ nhận được 16 byte. Có nên lập tức gọi `get(new byte[1_000_000])`?

> **Gợi ý:** Không. Kiểm tra giới hạn rồi xác định `remaining()`; nếu chưa đủ, trả incomplete và chờ thêm. Chỉ cấp payload sau khi có đủ byte, hoặc dùng streaming parser có chính sách memory budget.

### Tình huống D — Ghi tuyệt đối rồi flip

Code dùng `putInt(0, 123)` và `putInt(4, 456)` trên buffer 8 byte, sau đó gọi `flip()` và thấy limit bằng 0. Vì sao?

> **Gợi ý:** Absolute put không tăng position. Phải đánh dấu logical length `position(8)` trước `flip()`, hoặc dùng relative put ngay từ đầu.

### Tình huống E — View chứa dữ liệu thay đổi bất ngờ

Parser trả `payloadView = source.slice()` cho xử lý bất đồng bộ, sau đó gọi `compact()` và nhận frame mới vào cùng buffer. Consumer đọc payload sai. Lỗi gì?

> **Gợi ý:** View chia sẻ backing content; producer đã ghi đè trước khi consumer hoàn tất. Dùng copy, chuyển quyền sở hữu buffer hoặc giao thức lifetime/reference-counting.

### Tình huống F — Chuyển AoS sang SoA trong batch

Một triệu bản ghi cảm biến có bố cục 16 byte như mục 7. Kernel thường chỉ tính tổng nhiệt độ. Có nên chuyển sang một cột `float[]`?

> **Gợi ý:** Đây là ứng viên để đo vì lượt quét sẽ liên tục hơn. Nhưng chuyển đổi tốn một pass và bộ nhớ; nếu chỉ tính một lần, có thể quét trực tiếp cũng đủ tốt. So sánh end-to-end trên dữ liệu thật.

### Tình huống G — Hai thread dùng chung ByteBuffer

Hai thread cùng gọi relative `putInt` trên một ByteBuffer. Mỗi thread nghĩ mình đang ghi một vùng khác nhau theo logic, nhưng dữ liệu thỉnh thoảng bị lệch. Vì sao?

> **Gợi ý:** Position là trạng thái mutable chia sẻ; các lời gọi có thể làm sai cursor. Giao range/owner riêng, dùng duplicate với cursor độc lập nếu contract backing memory cho phép, và đặt synchronization/barrier thích hợp.

### Tình huống H — Trực tiếp chưa chắc tốt hơn

Benchmark cho thấy `allocateDirect` xử lý mỗi request nhỏ chậm hơn heap buffer; nhóm định dùng direct cho mọi message vì “off-heap luôn nhanh”. Cần làm gì?

> **Gợi ý:** Đo từng giai đoạn: allocation, channel I/O, copy, parse, GC và độ trễ đuôi. Có thể pool direct buffer ở đường I/O lớn, nhưng không bắt buộc với message nhỏ.

### Tình huống I — Codec cùng sai endian vẫn pass round-trip

Encoder ghi little-endian nhưng protocol quy định big-endian; decoder cũng đọc little-endian nên round-trip thành công. Làm sao bắt lỗi?

> **Gợi ý:** Dùng golden bytes được xác định độc lập với implementation. Kiểm tra cụ thể giá trị `0x01020304` phải được ghi theo thứ tự `01 02 03 04` khi big-endian.

## 23. Checklist thiết kế ByteBuffer an toàn và dễ tối ưu

1. **Viết binary schema:** magic, version, endian, field offsets, độ dài và kiểu signed/unsigned.
2. **Đặt giới hạn tài nguyên:** độ dài frame, số record, memory budget, timeout.
3. **Chọn biểu diễn bộ nhớ:** `byte[]`, heap buffer, direct buffer, object hoặc typed primitive array theo workload.
4. **Giữ trạng thái cursor rõ:** nơi ghi, nơi `flip`, nơi đọc, nơi `compact`.
5. **Phân biệt relative/absolute:** byte offset và vị trí hiện tại không phải một.
6. **Đặt byte order tường minh:** đặc biệt sau khi tạo view hoặc parser ở module khác.
7. **Kiểm tra unsigned và overflow:** field length, flags, count và phép tính offset.
8. **Parse transactionally:** chưa đủ một frame thì không tiêu thụ header của frame dở dang.
9. **Xử lý partial I/O:** vòng đọc và ghi phải chịu được số byte bất kỳ và EOF.
10. **Không giữ view sai lifetime:** `wrap/slice/duplicate` có thể alias backing data.
11. **Quy định ownership:** ai được ghi, ai chỉ đọc và khi nào buffer có thể tái sử dụng.
12. **Tách codec khỏi nghiệp vụ:** trả cấu trúc có tên trường; không rò offset khắp ứng dụng.
13. **Thiết kế versioning:** parser phải từ chối hoặc xử lý version ngoài hỗ trợ theo policy.
14. **Test golden bytes:** đừng chỉ tin round-trip.
15. **Test boundary/fuzz:** truncated frame, length âm/quá lớn, sai magic và nhiều frame nối tiếp.
16. **Benchmark end-to-end:** allocation, copy, parse, write, GC, direct memory và p95/p99.
17. **Giữ đường tối ưu cô lập:** dùng layout chuyên biệt chỉ ở hotspot đã có số đo.
18. **Bảo đảm tính đúng khi song song:** không trộn cursor, backing memory hoặc snapshot giữa các owner.

## Kết luận

**`ByteBuffer` là công cụ biểu diễn và thao tác dữ liệu nhị phân theo byte**, có các hợp đồng rõ về `capacity`, `position`, `limit`, `mark`, byte order và phạm vi truy cập. Dùng đúng `flip`/`compact` giúp xử lý dữ liệu đến từng phần; phân biệt relative/absolute giúp tránh lệch cursor; đặt big-endian/little-endian tường minh giúp giao tiếp liên nền tảng; còn việc kiểm tra độ dài, offset, version và signed/unsigned ngăn nhiều lỗi nghiêm trọng của binary parser.

Trong DOP, hãy cô lập ByteBuffer ở **ranh giới dữ liệu**, nhận/gửi những cấu trúc có hợp đồng tường minh và kiểm soát mutation, aliasing, lifetime. Trong DOD, có thể dùng layout liên tục, SoA, ECS hoặc batch để tối ưu truy cập khi phép đo cho thấy lợi ích — nhưng **ByteBuffer, direct memory hay zero-copy không tự động làm ứng dụng nhanh hơn hoặc an toàn hơn**. Thiết kế tốt là nơi **các byte được diễn giải đúng, dữ liệu chưa đủ không bị coi là hoàn chỉnh và chi phí tối ưu được chứng minh trên workload thực tế**.
