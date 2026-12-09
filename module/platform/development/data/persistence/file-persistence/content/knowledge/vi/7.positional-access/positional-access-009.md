# Lựa chọn bộ đệm trên heap và bộ đệm trực tiếp

Khi đọc hoặc ghi tệp bằng Java NIO, `FileChannel` trao đổi dữ liệu thông qua `ByteBuffer`. Ta có thể tạo bộ đệm bằng `ByteBuffer.allocate(...)` để lưu nội dung trong heap của JVM, hoặc `ByteBuffer.allocateDirect(...)` để yêu cầu một vùng nhớ trực tiếp, thường nằm ngoài heap. Cả hai loại đều có thể dùng với thao tác đọc/ghi theo vị trí của `FileChannel`, nhưng khác nhau về cách quản lý bộ nhớ, khả năng truy cập mảng, chi phí cấp phát và hiệu năng I/O.

Không có loại bộ đệm nào luôn nhanh hơn. Bộ đệm heap thường thuận tiện cho xử lý dữ liệu trong Java và các thao tác ngắn. Bộ đệm direct có thể giảm một số bước sao chép trung gian khi làm I/O với hệ điều hành, đặc biệt khi được tái sử dụng trong các luồng I/O lớn. Đổi lại, cấp phát và thu hồi bộ đệm direct có chi phí riêng, đồng thời tiêu thụ bộ nhớ native ngoài heap.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, việc chọn buffer ảnh hưởng đến cách đọc bản ghi theo offset, ghi các vùng dữ liệu, quản lý bộ nhớ khi xử lý tệp lớn và duy trì hiệu năng ổn định. Quyết định nên dựa trên kích thước I/O, vòng đời buffer, API xử lý dữ liệu và kết quả đo trên workload thực tế.

## 1. ByteBuffer và trạng thái của bộ đệm

`ByteBuffer` là vùng chứa byte có ba thông số quan trọng:

- **capacity:** tổng số byte mà bộ đệm có thể chứa.
- **position:** vị trí đọc hoặc ghi tiếp theo.
- **limit:** ranh giới mà thao tác đọc hoặc ghi hiện tại không được vượt qua.

Khi tạo một buffer mới, `position` thường bằng 0 và `limit` bằng `capacity`. Sau khi đọc dữ liệu từ tệp vào buffer, `position` tăng theo số byte đã đọc. Gọi `flip()` sẽ đặt `limit` về vị trí hiện tại và đưa `position` về 0 để chuyển từ chế độ ghi sang chế độ đọc.

```java
ByteBuffer buffer = ByteBuffer.allocate(8);

buffer.put((byte) 10);
buffer.put((byte) 20);

buffer.flip();
while (buffer.hasRemaining()) {
    System.out.println(buffer.get());
}
```

Sau hai lần `put`, buffer có `position = 2`, `limit = 8`. Sau `flip()`, buffer có `position = 0`, `limit = 2`; vòng lặp chỉ đọc hai byte đã ghi.

Các thao tác trạng thái thường dùng:

| Phương thức | Tác dụng |
|---|---|
| `flip()` | Chuẩn bị đọc dữ liệu vừa được ghi vào buffer: `limit = position`, `position = 0` |
| `clear()` | Chuẩn bị ghi lại toàn bộ vùng chứa: `position = 0`, `limit = capacity` |
| `rewind()` | Đưa `position` về 0 nhưng giữ nguyên `limit` |
| `remaining()` | Số byte còn có thể đọc hoặc ghi trước `limit` |
| `hasRemaining()` | Kiểm tra còn byte trong phạm vi hiện tại hay không |
| `compact()` | Dồn byte chưa đọc về đầu buffer để có thể ghi tiếp phía sau |
| `mark()` / `reset()` | Đánh dấu và quay lại một vị trí trong buffer |

`clear()` không xóa byte cũ và không ghi số 0 vào bộ nhớ. Nó chỉ thay đổi `position` và `limit`. Nếu buffer chứa dữ liệu nhạy cảm, ứng dụng phải chủ động ghi đè nội dung trước khi tái sử dụng hoặc trả buffer về pool.

## 2. Bộ đệm heap là gì?

Bộ đệm heap được tạo bằng `ByteBuffer.allocate(capacity)`:

```java
ByteBuffer heapBuffer = ByteBuffer.allocate(64 * 1024);
System.out.println(heapBuffer.isDirect()); // false
System.out.println(heapBuffer.hasArray()); // true
```

Vùng chứa byte của heap buffer nằm trong bộ nhớ do JVM quản lý, thường là một mảng `byte[]`. Đối tượng `ByteBuffer` cung cấp giao diện làm việc thuận tiện với mảng này.

Ưu điểm của heap buffer:

- **Dễ làm việc với mã Java:** có thể lấy mảng nền bằng `array()` khi buffer hỗ trợ truy cập mảng.
- **Quản lý vòng đời quen thuộc:** vùng nhớ thuộc heap và được thu hồi cùng đối tượng theo cơ chế garbage collection.
- **Chi phí cấp phát đơn giản:** thường phù hợp với buffer nhỏ, ngắn hạn và các tác vụ xử lý dữ liệu trong bộ nhớ.
- **Tương thích với API nhận mảng:** dễ chuyển dữ liệu giữa `ByteBuffer`, `byte[]` và các thư viện Java.
- **Dễ kiểm thử và quan sát:** nội dung có thể được kiểm tra qua mảng nền khi API cho phép.

Hạn chế:

- Khi gọi I/O native, JVM có thể cần sao chép dữ liệu qua một vùng buffer direct tạm thời trước khi chuyển cho hệ điều hành hoặc thiết bị. Chi tiết phụ thuộc implementation và loại thao tác.
- Mảng nền làm tăng số đối tượng heap và có thể tạo áp lực GC nếu cấp phát nhiều buffer lớn liên tục.
- Với workload I/O lớn và lặp lại, chi phí sao chép bổ sung có thể ảnh hưởng throughput hoặc độ trễ.

Heap buffer là lựa chọn tốt khi dữ liệu cần được xử lý chủ yếu trong Java, kích thước vừa phải, vòng đời ngắn hoặc cần truy cập trực tiếp mảng byte.

## 3. Bộ đệm direct là gì?

Bộ đệm direct được tạo bằng `ByteBuffer.allocateDirect(capacity)`:

```java
ByteBuffer directBuffer = ByteBuffer.allocateDirect(64 * 1024);
System.out.println(directBuffer.isDirect()); // true
System.out.println(directBuffer.hasArray()); // thường là false
```

Direct buffer sử dụng vùng nhớ trực tiếp, thường được cấp phát ngoài heap của JVM. Đối tượng `ByteBuffer` quản lý vùng nhớ đó vẫn là đối tượng Java, nhưng nội dung byte không nằm trong một mảng heap có thể truy cập trực tiếp bằng `array()`.

Ưu điểm:

- **Có thể giảm sao chép trung gian:** các thao tác I/O native có thể sử dụng trực tiếp vùng nhớ này theo khả năng của JVM và hệ điều hành.
- **Phù hợp với buffer sống lâu:** một vùng direct buffer được tái sử dụng qua nhiều lần đọc/ghi có thể amortize chi phí cấp phát ban đầu.
- **Không tạo mảng byte heap tương ứng:** có thể giảm một phần áp lực heap/GC trong workload I/O lớn.

Hạn chế:

- **Cấp phát thường đắt hơn:** việc cấp phát vùng nhớ native có thể tốn thời gian hơn cấp phát heap buffer.
- **Thu hồi không có API giải phóng trực tiếp khả chuyển:** vùng nhớ thường được JVM thu hồi khi buffer không còn được tham chiếu và cơ chế quản lý nội bộ xử lý việc giải phóng. Không nên dựa vào thời điểm GC cụ thể.
- **Tiêu thụ bộ nhớ ngoài heap:** direct memory có giới hạn riêng; cấp phát quá nhiều có thể dẫn đến `OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory` dù heap vẫn còn dung lượng.
- **Không truy cập mảng nền:** `hasArray()` thường trả về `false`, và gọi `array()` có thể ném `UnsupportedOperationException`.
- **Không tự làm dữ liệu bền vững:** direct buffer chỉ là vùng nhớ; dữ liệu chỉ được lưu vào tệp khi ứng dụng thực hiện thao tác ghi thích hợp.

Direct buffer không đồng nghĩa với bộ nhớ được khóa trong RAM vật lý, cũng không bảo đảm mọi thao tác I/O đều không sao chép. Đây là một yêu cầu/khả năng tối ưu cho native I/O, không phải cam kết về đường đi dữ liệu trên mọi JVM và filesystem.

## 4. So sánh heap và direct

| Tiêu chí | Heap buffer | Direct buffer |
|---|---|---|
| Cách tạo | `ByteBuffer.allocate(n)` | `ByteBuffer.allocateDirect(n)` |
| `isDirect()` | `false` | `true` |
| Vùng nhớ dữ liệu | Heap JVM, thường là `byte[]` | Vùng nhớ trực tiếp, thường ngoài heap |
| `hasArray()` | Thường `true` | Thường `false` |
| Truy cập `array()` | Có thể dùng nếu `hasArray()` | Thường không hỗ trợ |
| Cấp phát | Thường nhanh và đơn giản | Thường tốn chi phí hơn |
| Thu hồi | Garbage collection quản lý đối tượng heap | JVM quản lý vùng nhớ native gắn với buffer; thời điểm thu hồi không nên giả định |
| Áp lực bộ nhớ | Heap và GC | Bộ nhớ direct/native ngoài heap |
| Native I/O | Có thể cần buffer trung gian tùy implementation | Có thể tránh một số lần sao chép trung gian |
| Trường hợp phù hợp | Xử lý trong Java, buffer nhỏ/ngắn hạn, API cần mảng | I/O lớn, lặp lại, buffer có thể tái sử dụng và đã đo được lợi ích |

Không nên kết luận direct buffer nhanh hơn chỉ dựa trên `isDirect()`. Hiệu năng còn phụ thuộc kích thước buffer, số lần gọi I/O, loại thiết bị, filesystem, cache hệ điều hành, JVM, số luồng và cách ứng dụng xử lý dữ liệu sau khi đọc.

## 5. Dùng hai loại buffer với FileChannel

`FileChannel.read(ByteBuffer)` đọc từ vị trí hiện tại của channel. `FileChannel.read(ByteBuffer, long position)` đọc từ offset được chỉ định mà không thay đổi vị trí hiện tại của channel. Cả hai dạng đều nhận heap buffer hoặc direct buffer.

Ví dụ sau chọn loại buffer bằng tham số và đọc một vùng dữ liệu bắt đầu tại offset cho trước:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static ByteBuffer readAt(Path path, long fileOffset, int capacity, boolean direct)
        throws IOException {
    if (fileOffset < 0 || capacity < 0) {
        throw new IllegalArgumentException("Offset và capacity phải không âm");
    }

    ByteBuffer buffer = direct
            ? ByteBuffer.allocateDirect(capacity)
            : ByteBuffer.allocate(capacity);

    try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
        long position = fileOffset;
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer, position);
            if (count < 0 || count == 0) {
                break;
            }
            position += count;
        }
    }

    buffer.flip();
    return buffer;
}
```

Hàm xử lý trường hợp một lần đọc không lấy đủ số byte yêu cầu bằng cách tiếp tục đọc tại offset kế tiếp. Nếu channel chạm EOF hoặc không tiến triển (`count == 0`), vòng lặp dừng. Sau `flip()`, `limit` là số byte thực tế đã đọc; caller chỉ nên đọc trong phạm vi `hasRemaining()`.

Vì đây là positional read, biến `position` được truyền vào mỗi lần đọc xác định offset của thao tác. Vị trí hiện tại nội bộ của channel không bị thay đổi. Điều này hữu ích khi nhiều vùng dữ liệu được đọc độc lập hoặc nhiều luồng chia sẻ một channel với quy tắc phối hợp phù hợp.

Channel được đóng khi hàm kết thúc, nhưng buffer được trả về vẫn giữ nội dung đã đọc. Nếu đó là direct buffer, vùng nhớ của nó tiếp tục tồn tại trong khi buffer còn được tham chiếu và được JVM quản lý sau đó.

## 6. Ghi dữ liệu theo vị trí

Khi ghi, buffer phải ở trạng thái đọc: `position` chỉ đến byte đầu tiên cần ghi và `limit` chỉ sau byte cuối cùng. Ví dụ:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAt(Path path, long fileOffset, byte[] data, boolean direct)
        throws IOException {
    if (fileOffset < 0) {
        throw new IllegalArgumentException("Offset phải không âm");
    }

    ByteBuffer buffer = direct
            ? ByteBuffer.allocateDirect(data.length)
            : ByteBuffer.allocate(data.length);
    buffer.put(data);
    buffer.flip();

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {
        long position = fileOffset;
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer, position);
            if (count == 0) {
                throw new IOException("Ghi không tiến triển tại offset " + position);
            }
            position += count;
        }
    }
}
```

Hàm ghi tiếp tục cho đến khi buffer cạn, vì một lần `write` không nhất thiết ghi hết dữ liệu. Nó không tự gọi `force(...)`; nếu ứng dụng yêu cầu đồng bộ dữ liệu xuống thiết bị, cần xác định chính sách durability riêng. Direct buffer không thay thế cho `FileChannel.force(...)`, ghi nguyên tử hoặc khóa liên tiến trình.

Ví dụ mở channel với `CREATE` và `WRITE` nhưng không `TRUNCATE_EXISTING`, vì vậy các byte cũ sau vùng vừa ghi vẫn còn. Nếu muốn thay toàn bộ tệp, cần quy trình thay thế hoặc truncate có chủ ý. Nếu muốn cập nhật một bản ghi có kích thước cố định, hãy xác định offset và chiều dài chính xác để không ghi đè vùng lân cận.

## 7. Chọn loại buffer theo workload

Không nên chọn buffer chỉ theo kích thước tệp tổng thể. Hãy xem xét kích thước từng lần I/O, tần suất sử dụng và cách dữ liệu được xử lý sau khi đọc.

| Workload | Lựa chọn khởi đầu hợp lý | Lý do |
|---|---|---|
| Đọc vài byte header hoặc metadata | Heap | Đơn giản, chi phí direct buffer không đáng kể so với lượng dữ liệu nhỏ |
| Đọc bản ghi nhỏ rồi phân tích bằng Java | Heap | Dễ truy cập mảng và chuyển dữ liệu sang API Java |
| Đọc/ghi khối lớn lặp đi lặp lại | Thử direct | Có cơ hội giảm sao chép native I/O nếu buffer được tái sử dụng |
| Nhiều thao tác I/O tuần tự với pool buffer | Thử direct và heap bằng benchmark | Kết quả phụ thuộc workload và chi phí quản lý pool |
| Buffer chỉ dùng một lần, tuổi thọ rất ngắn | Thường heap | Tránh chi phí cấp phát/thu hồi direct cho mỗi lần gọi |
| Parser cần `byte[]` | Heap hoặc copy có chủ đích | Direct buffer không cung cấp mảng nền thông thường |
| Pipeline truyền dữ liệu giữa nhiều channel | Có thể dùng direct pool | Giảm chuyển đổi trung gian nếu pipeline thực sự tận dụng buffer trực tiếp |

Đây chỉ là điểm xuất phát. Với dữ liệu nhỏ, thời gian gọi hệ điều hành và chi phí xử lý có thể lớn hơn khác biệt giữa hai loại buffer. Với dữ liệu lớn, bottleneck có thể nằm ở thiết bị, page cache, giải mã, checksum hoặc đồng bộ thay vì buffer.

## 8. Tái sử dụng direct buffer và quản lý bộ nhớ

Direct buffer phù hợp hơn khi có vòng đời đủ dài để tái sử dụng. Một chiến lược phổ biến là cấp phát một số buffer khi khởi động hoặc khi tăng tải, sau đó đưa chúng vào pool để các thao tác I/O mượn và trả lại.

Một pool cần có giới hạn:

- Giới hạn tổng số byte direct buffer, không chỉ số lượng buffer.
- Chọn kích thước phù hợp với workload và giới hạn bộ nhớ của tiến trình.
- Trả buffer về pool trong `finally` hoặc qua cơ chế quản lý tài nguyên tương đương.
- Không cho hai thao tác cùng sử dụng một buffer khi chưa có đồng bộ.
- Xử lý backpressure khi pool hết buffer thay vì cấp phát direct mới vô hạn.
- Có chính sách loại bỏ buffer lớn không còn cần thiết để tránh giữ native memory quá lâu.

Ví dụ quản lý mượn/trả đơn giản bằng `ArrayBlockingQueue`:

```java
import java.nio.ByteBuffer;
import java.util.concurrent.ArrayBlockingQueue;

final class DirectBufferPool {
    private final ArrayBlockingQueue<ByteBuffer> buffers;

    DirectBufferPool(int count, int capacity) {
        if (count <= 0 || capacity <= 0) {
            throw new IllegalArgumentException("count và capacity phải dương");
        }
        buffers = new ArrayBlockingQueue<>(count);
        for (int i = 0; i < count; i++) {
            buffers.add(ByteBuffer.allocateDirect(capacity));
        }
    }

    ByteBuffer acquire() throws InterruptedException {
        ByteBuffer buffer = buffers.take();
        buffer.clear();
        return buffer;
    }

    void release(ByteBuffer buffer) {
        if (buffer == null || !buffer.isDirect()) {
            throw new IllegalArgumentException("Chỉ nhận direct buffer của pool");
        }
        buffer.clear();
        if (!buffers.offer(buffer)) {
            throw new IllegalStateException("Pool đã đầy hoặc buffer bị trả hai lần");
        }
    }
}
```

Đây là ví dụ tối giản để minh họa quyền sở hữu buffer. Trong triển khai thực tế, pool cần xác nhận buffer trả về đúng pool và đúng capacity, tránh trả hai lần, xử lý hủy tác vụ và bảo đảm buffer luôn được trả lại trong `finally`. `clear()` chỉ đặt lại trạng thái; nó không xóa dữ liệu cũ. Nếu dữ liệu nhạy cảm, cần xóa byte trước khi release.

Một buffer direct không có phương thức `close()` chuẩn để giải phóng ngay. Không nên dùng reflection hoặc API nội bộ như một cơ chế giải phóng bắt buộc trong ứng dụng portable. Hãy giới hạn số lượng buffer, tái sử dụng và để JVM quản lý vòng đời native memory.

## 9. Heap, direct và giới hạn bộ nhớ

Heap buffer tiêu thụ heap của JVM. Nếu cấp phát nhiều buffer heap lớn, heap usage và hoạt động GC tăng lên. Direct buffer tiêu thụ bộ nhớ direct/native ngoài heap; vùng nhớ này vẫn ảnh hưởng đến tổng bộ nhớ của tiến trình dù không xuất hiện như mảng byte trong heap dump thông thường.

Các điểm cần theo dõi:

- Heap used, GC pause và allocation rate.
- Tổng dung lượng direct buffer được ứng dụng giữ hoặc pool.
- Giới hạn direct memory của JVM, ví dụ cấu hình `-XX:MaxDirectMemorySize` nếu môi trường triển khai đặt giá trị này.
- Tổng RSS hoặc native memory của tiến trình.
- Số lượng buffer đang mượn, số buffer rảnh và thời gian chờ pool.
- Lỗi cấp phát như `OutOfMemoryError` liên quan đến heap hoặc direct buffer.

Không nên chỉ nhìn heap usage rồi kết luận tiến trình còn nhiều bộ nhớ. Một ứng dụng có heap còn trống vẫn có thể không cấp phát được direct buffer do giới hạn direct memory hoặc giới hạn bộ nhớ hệ điều hành/container.

## 10. Direct buffer không phải memory-mapped file

Direct buffer và memory-mapped file đều có liên quan đến vùng nhớ ngoài heap, nhưng chúng là hai cơ chế khác nhau:

- `ByteBuffer.allocateDirect(...)` tạo vùng nhớ trực tiếp do ứng dụng quản lý và nạp byte vào bằng thao tác I/O hoặc thao tác buffer.
- `FileChannel.map(...)` tạo `MappedByteBuffer` ánh xạ một vùng của tệp vào không gian địa chỉ tiến trình. Việc đọc/ghi buffer tác động đến vùng tệp được ánh xạ theo semantics của mapping.

Direct buffer không tự phản ánh một vùng tệp và không tự lưu dữ liệu xuống đĩa. Muốn ghi nội dung direct buffer vào tệp, vẫn cần gọi `FileChannel.write(...)`. Với memory-mapped buffer, việc đồng bộ thay đổi có cơ chế riêng như `MappedByteBuffer.force()`; không nên suy luận rằng `allocateDirect()` cũng làm được điều đó.

## 11. Byte order và định dạng bản ghi

`ByteBuffer` có byte order để diễn giải các kiểu nhiều byte như `short`, `int` và `long`. Mặc định là big-endian. Khi lưu dữ liệu nhị phân, định dạng tệp phải quy định byte order rõ ràng và reader phải đặt đúng order trước khi đọc trường.

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

ByteBuffer buffer = ByteBuffer.allocateDirect(16);
buffer.order(ByteOrder.LITTLE_ENDIAN);
buffer.putInt(0x50455253);
buffer.putLong(42L);
buffer.flip();

int magic = buffer.getInt();
long recordId = buffer.getLong();
```

Việc chọn heap hay direct không thay đổi byte order. Cả hai đều tuân theo quy tắc `ByteBuffer.order(...)`. Nếu dữ liệu đã lưu phải được đọc trên nhiều nền tảng, không dùng thứ tự byte mặc định như một phần ngầm định của định dạng.

## 12. Đo hiệu năng đúng cách

Để so sánh heap và direct, hãy đo đúng workload của ứng dụng. Một phép đo chỉ gọi `allocateDirect()` rồi đọc một lần có thể chủ yếu đo chi phí cấp phát, không phản ánh throughput khi buffer được tái sử dụng. Ngược lại, chỉ đo vòng lặp `put/get` trong RAM không phản ánh chi phí I/O thật.

Một benchmark có ích nên:

1. Dùng cùng tệp, cùng dữ liệu, cùng offset và cùng kích thước buffer cho hai phương án.
2. Đo cả trường hợp cấp phát mới và trường hợp tái sử dụng buffer nếu ứng dụng có pool.
3. Có warm-up và nhiều lần lặp; tránh kết luận từ một lần chạy.
4. Tách thời gian cấp phát, thời gian đọc/ghi, xử lý dữ liệu và đồng bộ tệp.
5. Đo throughput, latency phân vị, CPU, GC và mức dùng direct/native memory.
6. Thử kích thước buffer khác nhau và mức độ đồng thời gần với tải thật.
7. Chạy trên filesystem và thiết bị triển khai; cache nóng/lạnh có thể làm kết quả thay đổi đáng kể.

JMH phù hợp cho benchmark JVM có kiểm soát. Với I/O tệp thực tế, cần thêm bài đo end-to-end và tránh để cache hệ điều hành hoặc dữ liệu thử quá nhỏ làm sai lệch kết luận. Không nên dùng `System.nanoTime()` trong một vòng lặp ngắn duy nhất rồi coi đó là bằng chứng tổng quát.

## 13. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng direct buffer cho mọi thao tác | Tốn native memory và chi phí cấp phát không cần thiết | Chọn theo workload và benchmark |
| Cấp phát direct buffer cho mỗi request | Tăng chi phí cấp phát và áp lực native memory | Tái sử dụng hoặc dùng pool có giới hạn |
| Gọi `array()` trên direct buffer | Có thể ném `UnsupportedOperationException` | Kiểm tra `hasArray()` hoặc xử lý qua `get/put` |
| Gọi `clear()` rồi nghĩ dữ liệu đã bị xóa | Byte cũ vẫn còn trong vùng nhớ | Ghi đè nội dung nếu cần xóa dữ liệu |
| Không gọi `flip()` sau khi ghi vào buffer | Channel có thể thấy `position == limit` hoặc không có byte để ghi | Chuyển trạng thái buffer đúng trước I/O |
| Giả định một lần `read`/`write` xử lý toàn bộ buffer | Có thể bỏ sót byte khi thao tác một phần | Lặp đến khi đủ, EOF hoặc không tiến triển |
| Nghĩ direct buffer tự làm dữ liệu bền vững | Dữ liệu vẫn chỉ ở vùng nhớ cho đến khi được ghi ra tệp | Dùng channel write và durability protocol phù hợp |
| Giữ buffer trong pool vô hạn | Có thể cạn direct memory | Giới hạn tổng dung lượng và backpressure |
| Dùng buffer chung đồng thời không đồng bộ | Vị trí và nội dung buffer bị tranh chấp | Mỗi thao tác sở hữu buffer riêng hoặc phối hợp rõ ràng |

## 14. Checklist lựa chọn

- [ ] Bắt đầu với heap buffer nếu chưa có bằng chứng direct buffer mang lại lợi ích.
- [ ] Dùng direct buffer khi workload native I/O lớn, lặp lại và có thể tái sử dụng buffer.
- [ ] Không cấp phát direct buffer liên tục cho các thao tác nhỏ, ngắn hạn.
- [ ] Kiểm tra `isDirect()` và `hasArray()` thay vì giả định loại buffer.
- [ ] Quản lý tổng dung lượng direct memory và giới hạn pool.
- [ ] Đóng `FileChannel` bằng `try-with-resources`; quản lý buffer theo vòng đời riêng.
- [ ] Xử lý partial read/write và trạng thái `position`, `limit` đúng cách.
- [ ] Quy định byte order rõ ràng cho định dạng nhị phân.
- [ ] Không nhầm direct buffer với memory-mapped file hoặc cơ chế durability.
- [ ] Benchmark trên filesystem, thiết bị và tải thực tế trước khi tối ưu.
- [ ] Xóa dữ liệu nhạy cảm trước khi tái sử dụng buffer nếu yêu cầu bảo mật đòi hỏi.

## 15. Tự kiểm tra

1. `ByteBuffer.allocate(...)` và `ByteBuffer.allocateDirect(...)` khác nhau ở đâu về vùng nhớ và quản lý vòng đời?
2. Vì sao direct buffer có thể giảm một số lần sao chép khi I/O nhưng không bảo đảm luôn nhanh hơn?
3. Tại sao không nên cấp phát direct buffer mới cho mỗi lần đọc một header nhỏ?
4. `hasArray()` và `array()` có ý nghĩa gì khi làm việc với direct buffer?
5. Vì sao `clear()` không xóa nội dung byte cũ?
6. Trong positional read của `FileChannel`, vì sao phải cập nhật offset theo số byte thực tế đã đọc?
7. Direct buffer khác memory-mapped file như thế nào?
8. Cần đo những chỉ số nào trước khi quyết định chuyển một workload từ heap sang direct buffer?

Lựa chọn heap hay direct là quyết định về vòng đời bộ nhớ và đường đi dữ liệu. Heap buffer thuận tiện cho xử lý Java và buffer ngắn hạn; direct buffer có thể hữu ích cho I/O lớn, lặp lại và được tái sử dụng, nhưng cần giới hạn native memory và quản lý vòng đời cẩn thận. Hãy bắt đầu từ yêu cầu của thao tác đọc/ghi theo vị trí, giữ đúng trạng thái `ByteBuffer`, rồi đo workload thực tế trước khi chọn phương án tối ưu.
