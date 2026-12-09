# Vai trò của FileChannel và ByteBuffer

Khi một ứng dụng Java cần đọc hoặc cập nhật một phần dữ liệu trong tệp, hai lớp quan trọng của NIO là `FileChannel` và `ByteBuffer`. `FileChannel` đại diện cho một kênh làm việc với tệp: nó mở tệp, quản lý vị trí đọc/ghi, hỗ trợ truy cập tuần tự hoặc tại một offset cụ thể và cung cấp thao tác yêu cầu đồng bộ dữ liệu. `ByteBuffer` giữ các byte đang được xử lý và quản lý vùng dữ liệu bằng ba giá trị `capacity`, `position` và `limit`.

Hai lớp có trách nhiệm khác nhau. Channel quyết định byte được đọc từ hoặc ghi vào đâu trong tệp; buffer quyết định byte nào đang sẵn sàng để đọc hoặc ghi trong bộ nhớ. Hiểu đúng trạng thái của cả hai giúp ứng dụng xử lý bản ghi có độ dài cố định, cập nhật header, đọc index, phục hồi journal và tránh lỗi do đọc/ghi thiếu byte.

## 1. FileChannel và ByteBuffer phối hợp như thế nào?

`FileChannel` làm việc với dữ liệu dạng byte. Nó không tự hiểu JSON, số tiền, chuỗi UTF-8 hay ranh giới bản ghi nghiệp vụ. Ứng dụng phải định nghĩa layout của dữ liệu, chuyển giá trị thành byte, đặt byte vào `ByteBuffer`, rồi yêu cầu channel chuyển chúng tới offset mong muốn.

```text
Giá trị nghiệp vụ
       |
       | serialize / encode
       v
ByteBuffer trong bộ nhớ
       |
       | FileChannel.write(...)
       v
Các byte trong tệp

Các byte trong tệp
       |
       | FileChannel.read(...)
       v
ByteBuffer trong bộ nhớ
       |
       | flip / get / decode
       v
Giá trị nghiệp vụ
```

| Thành phần | Trách nhiệm | Ví dụ thao tác |
|---|---|---|
| `FileChannel` | Truy cập tệp, quản lý offset, đọc/ghi và yêu cầu đồng bộ. | `read`, `write`, `position`, `size`, `truncate`, `force`. |
| `ByteBuffer` | Quản lý vùng byte trong bộ nhớ và vị trí đọc/ghi trong vùng đó. | `put`, `get`, `flip`, `clear`, `compact`. |
| Serializer/parser | Định nghĩa cấu trúc bản ghi và chuyển đổi kiểu dữ liệu. | Header, version, sequence, payload, checksum. |

Một lần `channel.write(buffer)` không có nghĩa toàn bộ buffer đã được ghi. Tương tự, một lần `channel.read(buffer)` không có nghĩa buffer đã đầy. Ứng dụng phải kiểm tra `hasRemaining()` và lặp khi cần.

## 2. Mở và đóng FileChannel

Có thể mở channel trực tiếp bằng `FileChannel.open` và các `StandardOpenOption`:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void inspectFile(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ)) {
        System.out.println("File size: " + channel.size());
        System.out.println("Current position: " + channel.position());
    }
}
```

Các option thường dùng:

| Option | Ý nghĩa |
|---|---|
| `READ` | Mở để đọc. |
| `WRITE` | Mở để ghi. |
| `CREATE` | Tạo nếu chưa tồn tại. |
| `CREATE_NEW` | Tạo mới và thất bại nếu đường dẫn đã tồn tại. |
| `TRUNCATE_EXISTING` | Cắt nội dung về 0 khi mở để ghi, nếu option được hỗ trợ trong tổ hợp đang dùng. |
| `DELETE_ON_CLOSE` | Yêu cầu xóa tệp khi channel đóng, nếu provider hỗ trợ. |

Không phải mọi tổ hợp option đều có ý nghĩa hoặc được mọi provider hỗ trợ. Ví dụ, không thể ghi nếu channel chỉ mở với `READ`. Với dữ liệu quan trọng, hãy chọn option tường minh và không mở trực tiếp tệp snapshot hiện hành với `TRUNCATE_EXISTING` trước khi có phiên bản thay thế an toàn.

`FileChannel` nên được đóng bằng try-with-resources. Đóng channel giải phóng tài nguyên hệ thống và hoàn tất việc đóng luồng, nhưng không tự động đồng nghĩa với việc dữ liệu đã được đồng bộ bền vững theo yêu cầu của ứng dụng. Khi cần durability, phải gọi `force` theo giao thức commit.

## 3. Trạng thái của ByteBuffer

Mỗi `ByteBuffer` có ba giá trị chính:

- `capacity`: tổng số byte buffer có thể chứa; không thay đổi sau khi tạo.
- `position`: vị trí tiếp theo sẽ được đọc hoặc ghi.
- `limit`: ranh giới không được vượt qua trong thao tác hiện tại.

Số byte còn lại luôn là:

\[
remaining = limit - position
\]

Và `hasRemaining()` trả về `true` khi `position < limit`.

Ví dụ tạo buffer:

```java
import java.nio.ByteBuffer;

ByteBuffer buffer = ByteBuffer.allocate(16);
System.out.println(buffer.capacity()); // 16
System.out.println(buffer.position()); // 0
System.out.println(buffer.limit());    // 16
```

Khi gọi `put`, `position` tăng theo số byte đã ghi vào buffer. Khi gọi `get`, `position` tăng theo số byte đã đọc khỏi buffer. `ByteBuffer` không tự phân biệt “đang chuẩn bị ghi ra tệp” hay “đang nhận byte từ tệp”; ứng dụng quản lý trạng thái đó bằng các thao tác chuyển trạng thái.

### 3.1. flip: chuyển từ ghi buffer sang đọc buffer

Khi ứng dụng điền byte vào buffer bằng `put`, `position` chỉ đến cuối vùng vừa điền. Trước khi đọc lại vùng đó hoặc truyền cho `FileChannel.write`, cần gọi `flip()`:

```java
ByteBuffer buffer = ByteBuffer.allocate(8);
buffer.putInt(42);
buffer.putInt(2026);

buffer.flip();

int id = buffer.getInt();
int year = buffer.getInt();
```

`flip()` đặt `limit` bằng `position` hiện tại rồi đặt `position` về 0. Nhờ vậy, thao tác đọc chỉ nhìn thấy vùng byte vừa được ghi.

Nếu quên `flip()` trước `channel.write(buffer)`, buffer vẫn có `position` ở cuối vùng đã điền và `limit` bằng `capacity`. Channel sẽ chỉ nhìn thấy phần `remaining` sau position, có thể bằng 0, nên không ghi byte nào.

### 3.2. clear: chuẩn bị ghi một lượt mới

Sau khi buffer đã được đọc hết, `clear()` đặt `position = 0` và `limit = capacity`:

```java
buffer.clear();
```

`clear()` không xóa các byte cũ khỏi bộ nhớ. Nó chỉ đặt lại ranh giới để buffer có thể được ghi lại. Không được giả định các vị trí chưa ghi chứa số 0.

### 3.3. rewind: đọc lại từ đầu vùng hiện hành

`rewind()` đặt `position = 0` nhưng giữ nguyên `limit`. Dùng nó khi muốn đọc lại dữ liệu trong cùng vùng đã được xác định mà không mở rộng limit.

### 3.4. compact: giữ lại phần chưa xử lý

`compact()` sao chép các byte từ `position` đến `limit` về đầu buffer, sau đó đặt `position` ngay sau phần byte được giữ và `limit = capacity`.

Thao tác này hữu ích khi đọc dữ liệu theo luồng mà một phần cuối chưa tạo thành bản ghi hoàn chỉnh. Ứng dụng giữ phần byte chưa xử lý, nạp thêm byte mới vào phần còn trống rồi phân tích tiếp.

### 3.5. Bảng chuyển trạng thái

| Thao tác | position sau thao tác | limit sau thao tác | Mục đích |
|---|---:|---:|---|
| `allocate(n)` | 0 | n | Tạo buffer mới. |
| `put(...)` | Tăng theo byte đã ghi | Không đổi | Điền dữ liệu vào buffer. |
| `flip()` | 0 | Position cũ | Đọc vùng vừa điền hoặc ghi ra channel. |
| `get(...)` | Tăng theo byte đã đọc | Không đổi | Lấy dữ liệu khỏi buffer. |
| `clear()` | 0 | Capacity | Chuẩn bị ghi lại toàn bộ buffer. |
| `rewind()` | 0 | Giữ nguyên | Đọc lại vùng hiện hành. |
| `compact()` | Số byte còn lại trước đó | Capacity | Giữ phần chưa đọc và chuẩn bị nạp thêm. |

## 4. Ghi byte từ ByteBuffer vào tệp

Khi ghi, ứng dụng đặt dữ liệu vào buffer, gọi `flip()` rồi truyền buffer cho channel:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeTwoIntegers(Path path, int first, int second)
        throws IOException {
    ByteBuffer buffer = ByteBuffer.allocate(Integer.BYTES * 2);
    buffer.putInt(first);
    buffer.putInt(second);
    buffer.flip();

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count == 0) {
                throw new IOException("Write made no progress");
            }
        }
        channel.force(true);
    }
}
```

Vòng lặp bảo đảm ứng dụng tiếp tục ghi cho đến khi buffer hết. Mỗi lần `write` làm tăng position của buffer theo số byte thực sự đã ghi. `FileChannel.write` không bảo đảm một lần gọi ghi hết mọi byte còn lại.

Ví dụ trên minh họa API và gọi `force`, nhưng việc truncate rồi ghi trực tiếp vào tệp đích không phải mẫu an toàn cho snapshot quan trọng. Trong ứng dụng thật, nên ghi vào tệp tạm cùng thư mục, gọi `force(true)`, rồi công bố bằng atomic move nếu filesystem hỗ trợ.

## 5. Đọc byte từ tệp vào ByteBuffer

Khi đọc, channel đặt byte vào buffer và làm tăng `position`. Sau khi đọc xong vùng mong muốn, gọi `flip()` để chuyển buffer sang trạng thái ứng dụng có thể `get` dữ liệu:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static int[] readTwoIntegers(Path path) throws IOException {
    ByteBuffer buffer = ByteBuffer.allocate(Integer.BYTES * 2);

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count < 0) {
                throw new java.io.EOFException("Incomplete integer pair");
            }
            if (count == 0) {
                throw new IOException("Read made no progress");
            }
        }
    }

    buffer.flip();
    return new int[] { buffer.getInt(), buffer.getInt() };
}
```

Không giả định một lần `read` trả về đủ byte. Nó có thể đọc ít hơn số byte còn lại trong buffer. Giá trị `-1` báo EOF; nếu ứng dụng đang chờ một cấu trúc có độ dài cố định mà EOF xuất hiện trước khi đủ byte, dữ liệu bị thiếu và cần báo lỗi.

Đối với tệp có độ dài thay đổi, hãy đọc header trước, kiểm tra length nằm trong giới hạn cho phép, rồi mới cấp phát buffer cho payload. Không cấp phát tùy ý theo một length chưa được xác thực lấy từ tệp không tin cậy.

## 6. Byte order và cách biểu diễn kiểu số

`ByteBuffer` hỗ trợ đọc/ghi các kiểu nguyên thủy như `short`, `int`, `long`, `float` và `double`. Thứ tự byte (endianness) ảnh hưởng cách các byte của một giá trị nhiều byte được sắp xếp.

- Big-endian: byte có trọng số cao được đặt trước.
- Little-endian: byte có trọng số thấp được đặt trước.

`ByteBuffer` mặc định dùng `ByteOrder.BIG_ENDIAN`. Dù mặc định là vậy, định dạng lưu trữ nên quy định rõ byte order và đặt tường minh để tránh phụ thuộc vào giả định của người đọc:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

ByteBuffer buffer = ByteBuffer.allocate(16)
        .order(ByteOrder.BIG_ENDIAN);
buffer.putLong(123456789L);
buffer.putInt(7);
buffer.putInt(2026);
buffer.flip();
```

Byte order không phải charset. Charset điều khiển cách mã hóa ký tự; byte order điều khiển cách sắp xếp byte của giá trị nhiều byte trong buffer. Nếu lưu chuỗi, hãy encode chuỗi thành byte theo charset đã chọn rồi mới đưa các byte đó vào buffer.

Với định dạng nhị phân, nên có header mô tả magic, version, byte order hoặc quy ước cố định trong schema. Không thay đổi endianness giữa các phiên bản mà không tăng version hoặc có cơ chế tương thích.

## 7. FileChannel có hai kiểu truy cập chính

### 7.1. Truy cập tuần tự bằng vị trí hiện tại

Các lời gọi `read(buffer)` và `write(buffer)` sử dụng vị trí hiện tại của channel. Sau thao tác, vị trí channel được cập nhật theo số byte đã đọc hoặc ghi.

```java
long before = channel.position();
int count = channel.read(buffer);
long after = channel.position();
```

Kiểu truy cập này phù hợp khi đọc hoặc ghi một luồng dữ liệu từ đầu đến cuối. Khi cần chuyển vùng, có thể gọi `channel.position(offset)` trước thao tác tiếp theo.

Vị trí channel là trạng thái dùng chung của đối tượng channel. Nếu nhiều luồng cùng thay đổi position rồi đọc/ghi tương đối, thứ tự thao tác có thể làm các luồng ảnh hưởng lẫn nhau. Khi có nhiều worker truy cập cùng tệp, hãy dùng giao thức đồng bộ hoặc truy cập theo vị trí tường minh.

### 7.2. Truy cập theo vị trí (positional I/O)

`FileChannel` có overload nhận offset:

```java
int read(ByteBuffer dst, long position)
int write(ByteBuffer src, long position)
```

Tham số `position` là offset byte trong tệp. Các thao tác positional không thay đổi vị trí hiện tại của channel. Điều này hữu ích khi đọc header ở đầu tệp, cập nhật một record tại offset xác định hoặc cho nhiều worker làm việc trên các vùng không chồng lấn.

```java
long current = channel.position();
channel.read(buffer, 128);
long stillCurrent = channel.position();
```

Sau lời gọi positional, `current` và `stillCurrent` không đổi do chính thao tác đó. Tuy nhiên, `position` của `buffer` vẫn thay đổi theo số byte đọc/ghi. Đây là hai loại vị trí khác nhau:

| Vị trí | Thuộc về | Ý nghĩa |
|---|---|---|
| `channel.position()` | Tệp | Offset mặc định cho thao tác tuần tự tiếp theo. |
| Tham số positional | Tệp | Offset cụ thể cho một lần đọc/ghi. |
| `buffer.position()` | Bộ nhớ | Vị trí byte tiếp theo trong vùng buffer. |

Positional I/O giúp tránh tranh chấp trên vị trí hiện tại của channel, nhưng không tự khóa vùng dữ liệu và không làm cho một bản ghi được ghi nguyên tử. Hai worker vẫn có thể ghi đè cùng offset nếu ứng dụng không phân vùng hoặc đồng bộ.

## 8. Đọc/ghi đầy đủ tại offset xác định

Vì một thao tác có thể xử lý ít byte hơn yêu cầu, helper positional cần lặp và tăng offset theo số byte đã xử lý.

### 8.1. Đọc đủ một vùng

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void readFullyAt(FileChannel channel, ByteBuffer target,
                        long startOffset) throws IOException {
    if (startOffset < 0) {
        throw new IllegalArgumentException("Negative file offset");
    }

    long offset = startOffset;
    while (target.hasRemaining()) {
        int count = channel.read(target, offset);
        if (count < 0) {
            throw new EOFException("Unexpected end of file at " + offset);
        }
        if (count == 0) {
            throw new IOException("Read made no progress at " + offset);
        }
        offset = Math.addExact(offset, count);
    }
}
```

Sau khi helper trả về, buffer ở trạng thái ghi dữ liệu: `position` đã tăng đến số byte nhận được và `limit` giữ nguyên. Caller cần gọi `flip()` trước khi đọc các trường bằng `getInt`, `getLong` hoặc `get`.

### 8.2. Ghi hết một vùng

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFullyAt(FileChannel channel, ByteBuffer source,
                         long startOffset) throws IOException {
    if (startOffset < 0) {
        throw new IllegalArgumentException("Negative file offset");
    }

    long offset = startOffset;
    while (source.hasRemaining()) {
        int count = channel.write(source, offset);
        if (count == 0) {
            throw new IOException("Write made no progress at " + offset);
        }
        offset = Math.addExact(offset, count);
    }
}
```

Trong cả hai helper, buffer position tiến lên theo số byte đã xử lý, còn offset tệp được tăng tương ứng. Không tăng offset theo `buffer.position()` nếu buffer có position ban đầu khác 0 hoặc được tái sử dụng mà không đặt lại đúng trạng thái. Với `FileChannel` blocking, một lần gọi không tiến triển khi buffer vẫn còn byte cần xử lý là tình huống bất thường; ví dụ chọn báo lỗi để tránh vòng lặp vô hạn. Nếu dùng một loại channel khác có thể trả về 0 như tín hiệu tạm thời, cần cơ chế chờ readiness hoặc retry có kiểm soát phù hợp với loại channel đó.

Các vòng lặp trên minh họa cho `FileChannel`, vốn hoạt động ở chế độ blocking. Nếu dùng API non-blocking khác, không được quay vòng bận khi thao tác trả về 0; cần chờ readiness bằng cơ chế phù hợp. Trong hệ thống thật, cũng nên giới hạn kích thước vùng đọc/ghi và kiểm tra overflow của phép tính offset.

## 9. Bản ghi có độ dài cố định và truy cập ngẫu nhiên

Positional I/O phù hợp với tệp có layout xác định. Ví dụ, mỗi record có 24 byte:

| Offset tương đối | Kích thước | Trường | Kiểu |
|---:|---:|---|---|
| 0 | 4 byte | version | `int` |
| 4 | 4 byte | flags | `int` |
| 8 | 8 byte | sequence | `long` |
| 16 | 8 byte | amountMinor | `long` |

Offset của record thứ `i` là:

\[
offset(i) = headerSize + i \times recordSize
\]

Ví dụ code:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;

static final int RECORD_SIZE = 24;

static void writeRecord(FileChannel channel, long index,
                        int version, int flags,
                        long sequence, long amountMinor)
        throws IOException {
    if (index < 0) {
        throw new IllegalArgumentException("Negative record index");
    }

    long offset = Math.multiplyExact(index, (long) RECORD_SIZE);
    ByteBuffer record = ByteBuffer.allocate(RECORD_SIZE)
            .order(ByteOrder.BIG_ENDIAN);
    record.putInt(version);
    record.putInt(flags);
    record.putLong(sequence);
    record.putLong(amountMinor);
    record.flip();

    writeFullyAt(channel, record, offset);
}
```

Đây là ví dụ record bắt đầu từ offset 0. Nếu tệp có header chung, hãy cộng `headerSize` vào offset và kiểm tra header trước khi truy cập record.

### 9.1. Kiểm tra offset và kích thước

Không nên tính offset bằng `int`, vì tệp lớn có thể vượt giới hạn 2 GiB. Dùng `long` và phép toán kiểm tra overflow như `Math.multiplyExact` hoặc `Math.addExact`.

Trước khi đọc record index `i`, cần xác minh:

- `i` không âm và nằm trong phạm vi nghiệp vụ.
- Header và record size đúng version.
- Offset không overflow.
- `channel.size()` đủ lớn để chứa toàn bộ record.
- Giá trị trường sau khi decode thỏa các bất biến nghiệp vụ.

`channel.size()` là kích thước tệp tại thời điểm truy vấn; nếu có writer đồng thời, kích thước có thể thay đổi ngay sau đó. Cần khóa hoặc dùng generation bất biến để có một góc nhìn nhất quán.

### 9.2. Record cố định không tự tạo tính nguyên tử

Một record 24 byte có thể được ghi qua nhiều lần `write`. Nếu tiến trình dừng giữa lúc ghi, tệp có thể chứa một phần record mới và một phần record cũ. Positional I/O chỉ xác định vị trí, không bảo đảm tất cả byte của record xuất hiện cùng lúc.

Để phát hiện và phục hồi trạng thái dở dang, format có thể thêm length, generation, checksum hoặc trạng thái commit. Với cập nhật quan trọng, dùng journal append có framing hoặc ghi generation mới rồi công bố qua manifest. Không dựa vào kích thước record cố định để suy luận rằng một lần cập nhật đã hoàn tất.

## 10. Buffer lớn, buffer trực tiếp và hiệu năng

Có hai cách tạo buffer thường gặp:

```java
ByteBuffer heap = ByteBuffer.allocate(64 * 1024);
ByteBuffer direct = ByteBuffer.allocateDirect(64 * 1024);
```

- Heap buffer lưu vùng byte trong heap của JVM. Dễ quản lý và thường phù hợp với dữ liệu ứng dụng.
- Direct buffer lưu vùng byte ngoài heap do JVM quản lý. Nó có thể giảm một số lần sao chép trung gian khi I/O native, nhưng tốn chi phí cấp phát/thu hồi và không phải lúc nào cũng nhanh hơn.

Không nên mặc định `allocateDirect` luôn tăng hiệu năng. Hãy đo bằng workload thực tế, kích thước buffer, filesystem, JDK và thiết bị đích. Với buffer dùng lặp lại, có thể tái sử dụng để giảm cấp phát, nhưng phải quản lý ownership và trạng thái buffer cẩn thận.

`ByteBuffer` không thread-safe. Không chia sẻ cùng một buffer cho nhiều thread đang cùng thay đổi `position`, `limit` hoặc nội dung. Có thể dùng buffer riêng cho mỗi worker. `duplicate()` tạo view có position/limit độc lập nhưng chia sẻ nội dung; `slice()` cũng chia sẻ vùng byte nền. `asReadOnlyBuffer()` chặn thao tác ghi qua view đó, nhưng nội dung nền vẫn có thể bị thay đổi thông qua buffer khác.

## 11. ByteBuffer views và byte order

### 11.1. duplicate

`duplicate()` tạo buffer mới có cùng nội dung, capacity và các giá trị position/limit/mark được sao chép. Sau đó position và limit của hai buffer có thể thay đổi độc lập, nhưng chúng chia sẻ vùng byte. Byte order của buffer dẫn xuất được đặt về `BIG_ENDIAN`; nếu layout cần little-endian, hãy đặt lại `order()` trên buffer mới.

### 11.2. slice

`slice()` tạo view bắt đầu từ vùng `position` hiện tại của buffer gốc và có capacity bằng số byte còn lại. Thay đổi nội dung qua slice cũng thay đổi vùng dữ liệu chung. Byte order của slice là `BIG_ENDIAN`; hãy đặt lại byte order nếu parser đọc kiểu số nhiều byte theo quy ước khác.

### 11.3. read-only view

`asReadOnlyBuffer()` tạo view chỉ đọc. Các thao tác `put` qua view sẽ bị từ chối bằng `ReadOnlyBufferException`. Đây là bảo vệ ở API của view, không phải bản sao bất biến của dữ liệu. Như các buffer dẫn xuất khác, hãy đặt lại byte order nếu cần dựa vào thứ tự byte của buffer gốc.

Các view hữu ích khi parser chia một vùng byte thành header và payload mà không cần copy. Tuy nhiên, cần hiểu rõ chúng chia sẻ dữ liệu nền và có vòng đời phụ thuộc buffer gốc.

## 12. Kết hợp FileChannel với durability

`FileChannel.force(boolean)` yêu cầu đồng bộ các cập nhật của tệp với thiết bị lưu trữ theo hợp đồng API:

- `force(false)`: yêu cầu đồng bộ nội dung tệp.
- `force(true)`: yêu cầu đồng bộ nội dung và metadata của tệp.

Ví dụ:

```java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.WRITE,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    writeFullyAt(channel, buffer, 0);
    channel.force(true);
}
```

`force` không tạo transaction nhiều tệp và không bảo đảm mọi phần cứng hoặc storage provider thực thi cùng một mức độ bền vững. Với filesystem cục bộ, Java định nghĩa yêu cầu đồng bộ theo hợp đồng của channel; với thiết bị từ xa hoặc không cục bộ, bảo đảm có thể khác. Đồng bộ metadata thư mục sau rename cũng có thể cần cơ chế riêng theo nền tảng.

### 12.1. Thứ tự commit cho snapshot

Một quy trình phổ biến:

1. Serialize trạng thái thành byte theo schema đã version.
2. Tạo tệp tạm trong cùng thư mục với tệp đích.
3. Ghi toàn bộ byte bằng vòng lặp cho đến khi buffer hết.
4. Gọi `force(true)` trên channel của tệp tạm.
5. Đóng channel.
6. Di chuyển tệp tạm sang tên generation mới hoặc tên đích bằng `ATOMIC_MOVE` nếu được hỗ trợ.
7. Đồng bộ metadata thư mục nếu nền tảng yêu cầu để bảo vệ việc công bố tên sau mất điện.
8. Cập nhật manifest hoặc checkpoint theo giao thức đã định.

Nếu bước `force` hoặc move thất bại, trạng thái commit có thể chưa rõ. Hãy dùng generation, checksum và manifest để xác định phiên bản hợp lệ khi khởi động lại.

### 12.2. force không thay thế checksum

`force` yêu cầu đồng bộ byte và metadata; nó không chứng minh nội dung đúng. Một record có thể được ghi bền vững nhưng chứa giá trị sai do bug serialize hoặc cập nhật đồng thời. Cần kết hợp checksum để phát hiện hỏng byte và validation nghiệp vụ để kiểm tra ý nghĩa dữ liệu.

## 13. Đồng bộ khi nhiều luồng hoặc tiến trình truy cập

Positional I/O có thể giúp nhiều worker đọc các vùng không chồng lấn mà không phải thay đổi channel position. Nhưng nếu hai worker ghi cùng một vùng, dữ liệu có thể bị ghi đè hoặc trộn theo thứ tự không mong muốn.

Một số nguyên tắc:

- Chia file thành vùng độc lập, mỗi worker sở hữu một vùng không chồng lấn.
- Dùng khóa trong JVM nếu nhiều thread cùng cập nhật một record hoặc metadata chung.
- Dùng `FileLock` nếu nhiều tiến trình cần phối hợp và mọi writer đều tuân thủ cùng giao thức.
- Không giả định khóa filesystem mạng có ngữ nghĩa giống khóa trên filesystem cục bộ.
- Không dùng cùng một `ByteBuffer` có trạng thái mutable cho nhiều thread.
- Đọc lại và kiểm tra sequence/version trước khi commit nếu có optimistic concurrency.

Khóa vùng tệp chỉ phối hợp các bên tham gia giao thức. Nó không biến một lần positional write thành thao tác nguyên tử, cũng không thay thế journal hoặc cơ chế commit.

## 14. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Quên `flip()` trước khi ghi | Buffer còn position ở cuối vùng vừa put, remaining có thể bằng 0. | Gọi `flip()` trước khi channel đọc byte từ buffer. |
| Gọi `clear()` rồi nghĩ byte cũ đã bị xóa | `clear()` chỉ đặt lại position và limit. | Ghi đè dữ liệu cần thiết hoặc khởi tạo vùng byte tường minh. |
| Giả định một lần read/write xử lý hết buffer | Channel có thể đọc/ghi một phần. | Lặp đến khi buffer hết hoặc xử lý EOF. |
| Nhầm channel position với buffer position | Một thuộc về offset trong tệp, một thuộc vùng bộ nhớ. | Theo dõi riêng hai trạng thái. |
| Dùng `int` cho offset tệp | Tệp lớn có thể vượt 2 GiB. | Dùng `long` và kiểm tra overflow. |
| Nghĩ positional write là atomic | Positional chỉ chỉ định offset. | Dùng framing, checksum, generation và commit protocol. |
| Chia sẻ ByteBuffer giữa các thread | Position/limit và nội dung mutable không thread-safe. | Dùng buffer riêng hoặc đồng bộ ownership. |
| Dùng direct buffer mà không đo | Chi phí cấp phát và quản lý có thể lớn. | Benchmark với workload thực tế. |
| Gọi `force` rồi coi nghiệp vụ đã đúng | Force không kiểm tra nội dung hoặc bất biến. | Kết hợp checksum và validation. |

## 15. Checklist khi dùng FileChannel và ByteBuffer

- [ ] Chọn `StandardOpenOption` đúng với mục đích đọc/ghi.
- [ ] Đóng channel bằng try-with-resources.
- [ ] Hiểu `capacity`, `position`, `limit` và `remaining`.
- [ ] Gọi `flip()` trước khi đọc dữ liệu vừa put hoặc ghi buffer ra channel.
- [ ] Dùng `clear`, `rewind` và `compact` đúng mục đích.
- [ ] Lặp khi đọc/ghi cho đến khi đủ byte; xử lý EOF rõ ràng.
- [ ] Phân biệt channel position, positional offset và buffer position.
- [ ] Dùng `long` cho offset và kiểm tra overflow.
- [ ] Định nghĩa byte order và record layout trong schema.
- [ ] Không xem positional I/O là cơ chế transaction hoặc atomic write.
- [ ] Không chia sẻ buffer mutable giữa nhiều thread.
- [ ] Gọi `force` theo hợp đồng durability và hiểu giới hạn provider.
- [ ] Kết hợp checksum, version, sequence và phục hồi cho dữ liệu quan trọng.

## Kết luận

`FileChannel` cung cấp cách làm việc với tệp theo byte, gồm truy cập tuần tự, truy cập tại offset, quản lý kích thước và yêu cầu đồng bộ dữ liệu. `ByteBuffer` quản lý vùng byte trong bộ nhớ bằng `capacity`, `position` và `limit`; các thao tác `flip`, `clear`, `rewind` và `compact` xác định cách ứng dụng chuyển giữa các pha ghi và đọc.

Khi kết hợp hai lớp, hãy xử lý partial read/write, phân biệt vị trí channel với vị trí buffer, định nghĩa byte order và layout bản ghi rõ ràng, đồng thời kiểm soát truy cập đồng thời. Positional I/O giúp đọc/ghi vùng cụ thể mà không thay đổi vị trí tuần tự của channel, nhưng không tự tạo tính nguyên tử hay durability. Với dữ liệu quan trọng, cần thêm checksum, version, khóa, `force`, giao thức công bố và quy trình phục hồi để bảo vệ ý nghĩa dữ liệu qua sự cố.
