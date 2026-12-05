# `ByteBuffer.allocate` và `ByteBuffer.allocateDirect`

## 1. Vì sao Java có hai cách cấp phát ByteBuffer?

Ứng dụng Java thường cần vùng đệm để đọc file, nhận dữ liệu qua socket, mã hóa/giải mã, phân tích giao thức hoặc chuyển dữ liệu tới thư viện native. `ByteBuffer` cung cấp một giao diện thống nhất để đọc và ghi dữ liệu theo vị trí, giới hạn và dung lượng. Tuy nhiên, vùng dữ liệu bên dưới buffer có thể nằm trong heap do GC quản lý hoặc nằm ngoài heap trong bộ nhớ native.

Hai cách tạo buffer phổ biến là:

```java
ByteBuffer heapBuffer = ByteBuffer.allocate(64 * 1024);
ByteBuffer directBuffer = ByteBuffer.allocateDirect(64 * 1024);
```

`allocate()` tạo heap buffer, thường được backing bởi một mảng `byte[]`. `allocateDirect()` tạo direct buffer, có nội dung được lưu ngoài heap Java thông thường. Cả hai vẫn là đối tượng `ByteBuffer` trên heap; điểm khác nhau chính là nơi lưu phần dữ liệu buffer.

Việc chọn loại buffer ảnh hưởng đến allocation cost, khả năng GC nhìn thấy dữ liệu, chi phí sao chép khi I/O, mức dùng native memory và cách quản lý vòng đời. Direct buffer không mặc định nhanh hơn heap buffer. Lựa chọn phù hợp phụ thuộc kích thước dữ liệu, thời gian sử dụng, API I/O, tần suất tái sử dụng và giới hạn bộ nhớ của tiến trình.

## 2. Heap buffer và direct buffer khác nhau ở đâu?

| Đặc điểm | `ByteBuffer.allocate()` | `ByteBuffer.allocateDirect()` |
|---|---|---|
| Vùng dữ liệu | Heap, thường là `byte[]` | Bộ nhớ ngoài heap, thường là native memory |
| Wrapper `ByteBuffer` | Đối tượng Java trên heap | Đối tượng Java trên heap |
| Quản lý nội dung | GC quản lý mảng backing | JVM/runtime quản lý native allocation; thu hồi thường gắn với reachability và cơ chế cleanup |
| Tạo buffer | Thường nhanh và rẻ hơn | Thường tốn chi phí cấp phát hơn |
| Truy cập qua `array()` | Có thể dùng với heap buffer có array | Không hỗ trợ truy cập backing array; `hasArray()` thường trả `false` |
| Native I/O | Có thể cần copy qua buffer trung gian tùy API/runtime | Có thể giúp tránh một lần copy trung gian trong một số API I/O |
| Áp lực bộ nhớ | Tăng heap allocation và GC pressure | Tăng direct/native memory và áp lực lên giới hạn tiến trình/container |
| Thu hồi tường minh | Mảng được thu hồi khi không còn reachable | `ByteBuffer` không có `close()` công khai; không được giả định native memory được giải phóng ngay khi bỏ tham chiếu |

### 2.1. Heap buffer

Heap buffer được tạo bằng `ByteBuffer.allocate(capacity)`. Nội dung thường nằm trong một mảng byte thuộc heap. Vì vậy, dữ liệu buffer được tính vào heap usage và được GC thu hồi cùng object khi không còn tham chiếu.

Ưu điểm:

- Cấp phát thường rẻ hơn direct buffer.
- Dễ dùng với API cần `byte[]`, vì heap buffer có thể expose backing array qua `array()` khi buffer hỗ trợ.
- Dữ liệu được quản lý bởi GC và không tạo thêm một vùng direct memory riêng.
- Phù hợp với buffer nhỏ, ngắn hạn, xử lý dữ liệu thuần Java hoặc dữ liệu cần thao tác trực tiếp trên mảng.

Hạn chế:

- Tăng allocation trên heap; nếu tạo nhiều buffer tạm có thể làm allocation rate và GC pressure tăng.
- Khi truyền dữ liệu cho native I/O, runtime hoặc API có thể cần copy dữ liệu qua vùng đệm trung gian. Chi tiết phụ thuộc API và implementation.

### 2.2. Direct buffer

Direct buffer được tạo bằng `ByteBuffer.allocateDirect(capacity)`. Phần dữ liệu buffer được cấp phát ngoài heap Java thông thường. Javadoc khuyến nghị cân nhắc direct buffer khi buffer lớn, tồn tại tương đối lâu và được dùng cho I/O native; chi phí cấp phát và thu hồi của direct buffer thường cao hơn heap buffer.

Ưu điểm:

- Một số API I/O native có thể truy cập nội dung trực tiếp mà không cần copy qua buffer trung gian.
- Giảm lượng dữ liệu buffer nằm trong heap và có thể giảm áp lực GC do các mảng byte lớn.
- Có thể hữu ích khi tái sử dụng buffer lớn qua nhiều lần đọc/ghi.

Hạn chế:

- Cấp phát thường đắt hơn heap buffer.
- Nội dung chiếm direct/native memory, không thể chỉ nhìn heap usage để biết tổng bộ nhớ.
- `ByteBuffer` không cung cấp `close()` để giải phóng direct memory đúng thời điểm.
- Nếu tạo direct buffer liên tục và bỏ tham chiếu nhanh, native memory có thể tăng trước khi cleanup chạy.
- Direct buffer không đảm bảo zero-copy; lợi ích phụ thuộc API, hệ điều hành, JVM và đường I/O cụ thể.

## 3. Hiểu cấu trúc và trạng thái của ByteBuffer

Mỗi `ByteBuffer` có ba giá trị quan trọng:

- **Capacity:** tổng số byte mà buffer có thể chứa; không thay đổi sau khi tạo.
- **Position:** vị trí đọc hoặc ghi kế tiếp.
- **Limit:** ranh giới mà thao tác đọc/ghi hiện tại không được vượt qua.

Ngoài ra, buffer có thể có `mark`, byte order và thuộc tính read-only/direct. Các thao tác `put()` và `get()` cập nhật position. Việc dùng đúng position và limit quan trọng hơn việc chọn heap hay direct; lỗi trạng thái buffer có thể làm mất dữ liệu hoặc đọc sai ranh giới.

### 3.1. Chu trình ghi rồi đọc

Khi ghi dữ liệu vào buffer, position tăng theo số byte đã ghi. Gọi `flip()` để chuyển từ chế độ ghi sang chế độ đọc:

```java
ByteBuffer buffer = ByteBuffer.allocate(16);
buffer.putInt(42);
buffer.putShort((short) 7);

buffer.flip(); // limit = position cũ, position = 0

int id = buffer.getInt();
short type = buffer.getShort();
```

Sau `flip()`, limit được đặt bằng position cũ và position trở về 0. Buffer chỉ đọc phần dữ liệu đã được ghi.

### 3.2. Tái sử dụng buffer

Sau khi đọc hết dữ liệu, `clear()` đặt position về 0 và limit về capacity để buffer sẵn sàng ghi dữ liệu mới. `clear()` không xóa nội dung cũ và không zero-fill vùng nhớ.

```java
buffer.clear();
buffer.put(newData);
buffer.flip();
consume(buffer);
```

Nếu cần giữ phần dữ liệu chưa xử lý ở đầu buffer và dồn nó về đầu để tiếp tục đọc thêm, dùng `compact()`:

```java
buffer.compact();
channel.read(buffer);
buffer.flip();
```

`compact()` sao chép các byte còn lại từ position đến limit về đầu buffer, đặt position sau phần dữ liệu được giữ và limit về capacity. Nó hữu ích khi parse giao thức theo từng phần, nhưng cũng thực hiện copy nội bộ.

### 3.3. Byte order

ByteBuffer mặc định dùng big-endian. Khi đọc/ghi dữ liệu nhị phân từ giao thức hoặc định dạng file, phải đặt byte order theo đặc tả:

```java
buffer.order(ByteOrder.LITTLE_ENDIAN);
```

Không giả định byte order của máy chạy là byte order của dữ liệu. Một lỗi endian có thể làm parser đọc sai độ dài, offset hoặc giá trị số dù buffer được cấp phát đúng loại.

## 4. Ví dụ dùng heap buffer và direct buffer với FileChannel

`FileChannel` hỗ trợ đọc/ghi qua `ByteBuffer`. Ví dụ sau minh họa việc tái sử dụng direct buffer để đọc file theo từng khối:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class DirectFileReader {
    public static void read(Path path) throws IOException {
        ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024);

        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {
            int bytesRead;
            while ((bytesRead = channel.read(buffer)) != -1) {
                if (bytesRead == 0) {
                    continue;
                }

                buffer.flip();
                consume(buffer);
                buffer.clear();
            }
        }
    }

    private static void consume(ByteBuffer buffer) {
        while (buffer.hasRemaining()) {
            byte value = buffer.get();
            // Xử lý byte theo định dạng dữ liệu của ứng dụng.
        }
    }
}
```

Ví dụ này cấp phát một buffer rồi tái sử dụng cho nhiều lần đọc, thay vì tạo buffer mới trong mỗi vòng lặp. Điều đó giảm số lần cấp phát direct memory và tránh tích lũy nhiều buffer lớn. `consume()` phải xử lý dữ liệu đồng bộ trước khi buffer được `clear()` và ghi đè ở lần đọc tiếp theo.

Có thể thay `allocateDirect()` bằng `allocate()` để so sánh. Với heap buffer, một implementation có thể dùng buffer trung gian direct khi thực hiện native I/O. Hành vi cụ thể phụ thuộc JDK và đường gọi; không nên suy ra rằng mọi heap buffer luôn gây đúng một lần copy hoặc mọi direct buffer đều zero-copy.

Đối với file channel, `read()` có thể trả về 0 trong một số tình huống không blocking hoặc theo đặc tính channel. Ví dụ bỏ qua lần đọc 0 để tiếp tục vòng lặp chỉ phù hợp với ngữ cảnh blocking file channel thông thường; với non-blocking channel cần tích hợp selector và chính sách tránh busy loop.

## 5. Ví dụ truyền dữ liệu qua SocketChannel

Direct buffer thường được cân nhắc trong đường truyền dữ liệu mạng có lượng I/O lớn. Ví dụ sau minh họa ghi toàn bộ nội dung buffer qua `SocketChannel`:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;

static void writeFully(SocketChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written == 0) {
            // Với non-blocking channel, chờ readiness qua Selector.
            // Không spin liên tục trong production.
            return;
        }
    }
}
```

Với non-blocking channel, khi `write()` trả 0, ứng dụng cần đăng ký/chờ sự kiện writable qua `Selector` rồi tiếp tục ghi từ position hiện tại. Không dùng vòng lặp busy-spin vì nó tiêu thụ CPU trong khi socket chưa sẵn sàng.

Direct buffer có thể giúp giảm copy trong một số đường I/O, nhưng chi phí network stack, TLS, kernel, hệ điều hành và driver vẫn tồn tại. Với TLS, compression hoặc encode/decode, dữ liệu có thể phải đi qua các buffer khác. Hãy đo toàn bộ đường đi thay vì chỉ benchmark một lệnh `put()` hoặc `write()`.

## 6. Direct buffer không phải lúc nào cũng nhanh hơn

Direct buffer thường có chi phí tạo lớn hơn. Nếu ứng dụng tạo buffer nhỏ cho mỗi request rồi bỏ ngay, chi phí cấp phát native memory và cleanup có thể lớn hơn lợi ích giảm copy.

| Workload | Lựa chọn nên thử trước | Lý do |
|---|---|---|
| Buffer nhỏ, sống ngắn, xử lý thuần Java | Heap buffer | Cấp phát rẻ, dễ làm việc với byte array và GC quản lý |
| Parser cần truy cập backing `byte[]` | Heap buffer | Có thể dùng `array()` nếu buffer hỗ trợ |
| I/O lớn, buffer được tái sử dụng lâu | Direct buffer | Có thể giảm copy ở một số API native I/O |
| Nhiều request đồng thời, mỗi request tạo direct buffer mới | Heap buffer hoặc pool có giới hạn | Tránh native allocation tăng đột biến |
| Dữ liệu phải đi qua nhiều bước encode/decode | Đo cả hai | Lợi ích direct có thể mất do copy ở các bước khác |
| Dịch vụ có memory limit chặt | Chọn theo ngân sách và benchmark | Direct memory cũng tính vào footprint tiến trình/container |

Không có ngưỡng kích thước cố định mà từ đó direct buffer luôn tốt hơn. Một buffer 4 KiB có thể phù hợp với pool I/O cụ thể; một buffer 1 MiB vẫn có thể không phù hợp nếu chỉ dùng một lần. Cần xét thời gian sống, tần suất sử dụng, số buffer đồng thời và API nhận dữ liệu.

## 7. Vòng đời và thu hồi direct memory

### 7.1. ByteBuffer không có close()

`ByteBuffer` không triển khai `AutoCloseable` và không có phương thức `close()` công khai. Khi direct buffer không còn reachable, JVM có thể thu hồi vùng nhớ native thông qua cơ chế cleanup nội bộ gắn với vòng đời object. Thời điểm đó phụ thuộc GC và runtime, không phải ngay lúc biến ra khỏi scope.

Vì vậy, đoạn code sau không đảm bảo direct memory được trả ngay sau mỗi vòng lặp:

```java
for (int i = 0; i < 10_000; i++) {
    ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);
    process(buffer);
    // Bỏ tham chiếu không đồng nghĩa native memory được giải phóng ngay.
}
```

Đoạn code có thể tạo lượng lớn direct allocation trước khi cleanup diễn ra. Hậu quả có thể là tăng RSS, tăng direct buffer usage hoặc gặp `OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory`.

Không gọi các API nội bộ không được hỗ trợ của JDK để ép giải phóng direct buffer. Những cách dựa vào reflection hoặc `Unsafe` có thể bị chặn bởi module system, thay đổi giữa các JDK và gây use-after-free nếu buffer vẫn đang được dùng.

### 7.2. Tái sử dụng hoặc pooling

Nếu buffer lớn được dùng thường xuyên, có thể tạo một pool có giới hạn để tái sử dụng. Pool phải quản lý rõ:

- Tổng dung lượng direct memory tối đa.
- Kích thước buffer và số lượng buffer.
- Chủ sở hữu hiện tại của mỗi buffer.
- Cách mượn và trả buffer đúng một lần.
- Hành vi khi pool cạn: chờ có timeout, từ chối hoặc backpressure.
- Cách xử lý buffer bị bỏ quên hoặc trả về khi vẫn còn operation đang chạy.

Ví dụ về quy tắc sử dụng pool:

```java
DirectBufferLease lease = pool.acquire(timeout);
if (lease == null) {
    throw new RejectedExecutionException("Direct buffer pool exhausted");
}

try (lease) {
    ByteBuffer buffer = lease.buffer();
    buffer.clear();
    readAndProcess(buffer);
}
```

`DirectBufferLease` và `pool` ở đây là API minh họa của ứng dụng, không phải lớp có sẵn trong JDK. Lease nên triển khai `AutoCloseable` và trả buffer về pool đúng một lần khi đóng. Pool chỉ được tái sử dụng buffer sau khi chắc chắn không còn thread hoặc native operation nào truy cập nội dung đó.

Không đưa buffer đang được một request sử dụng trở lại pool chỉ vì request timeout ở phía caller. Nếu thao tác native vẫn chạy, buffer có thể bị ghi đè trong lúc native code đang đọc. Cancellation và ownership phải bảo đảm operation đã dừng hoặc đã nhả buffer trước khi trả pool.

### 7.3. Slice, duplicate và shared content

`slice()`, `duplicate()` và `asReadOnlyBuffer()` tạo view mới nhưng thường chia sẻ cùng vùng dữ liệu nền với buffer gốc. Position, limit và mark của từng view độc lập; nội dung được chia sẻ.

Điều này quan trọng với pooling. Trả buffer gốc về pool khi một slice hoặc duplicate vẫn còn được dùng có thể khiến consumer đọc dữ liệu đã bị ghi đè. Pool cần quản lý toàn bộ vòng đời của các view hoặc chỉ cho phép mượn/trả theo một hợp đồng không để view thoát ra ngoài.

Buffer không an toàn để nhiều thread cùng thay đổi position/limit mà không đồng bộ. Nếu chia sẻ nội dung cho nhiều thread, hãy quy định rõ thread nào được ghi, thread nào chỉ đọc và thời điểm công bố dữ liệu. Read-only view ngăn ghi qua view đó nhưng không ngăn buffer khác thay đổi cùng vùng nhớ.

## 8. Lập ngân sách direct memory

Direct memory nằm ngoài Java heap nhưng vẫn tiêu thụ tài nguyên của tiến trình và thường được tính vào memory limit của container khi các trang được commit/resident. Không thể bỏ qua direct buffer chỉ vì heap dashboard còn nhiều khoảng trống.

Ví dụ một container có memory limit 2 GiB có thể lập ngân sách mục tiêu ban đầu như sau:

| Thành phần | Ngân sách minh họa |
|---|---:|
| Java heap max | 1.024 MiB |
| Direct buffer tối đa | 256 MiB |
| Metaspace và code cache | 160 MiB |
| Thread stack và cấu trúc thread | 160 MiB |
| Native library/JVM memory khác | 160 MiB |
| Mapping và thành phần phụ | 96 MiB |
| Headroom cho dao động tải | 192 MiB |
| **Tổng** | **2.048 MiB** |

Đây là bảng ngân sách giả định để minh họa cách phân bổ, không phải cấu hình mặc định. Các vùng có cách accounting khác nhau theo hệ điều hành, JVM và container. Hãy đo RSS, cgroup memory, direct buffer pool và native memory thực tế; tránh cộng hai lần các chỉ số đã bao gồm nhau.

### 8.1. Giới hạn MaxDirectMemorySize

Với HotSpot/OpenJDK, `-XX:MaxDirectMemorySize` có thể dùng để giới hạn tổng dung lượng direct buffer được JVM quản lý theo cơ chế tương ứng:

```bash
java -Xmx1024m -XX:MaxDirectMemorySize=256m -jar app.jar
```

Ví dụ trên đặt heap max 1.024 MiB và direct memory max 256 MiB. Đây là hai ngân sách khác nhau; tổng bộ nhớ tiến trình còn gồm metaspace, code cache, thread stack, native library, GC structures và các vùng khác.

Nếu không đặt `MaxDirectMemorySize`, giá trị mặc định phụ thuộc JVM/version và cách runtime xác định giới hạn; không nên giả định nó luôn bằng một tỷ lệ cố định của heap. Hãy kiểm tra runtime flags và metrics trên đúng JDK đang chạy.

Đặt giới hạn quá thấp có thể khiến ứng dụng thất bại khi cần cấp phát direct buffer; đặt quá cao không làm container có thêm bộ nhớ vật lý. Cấu hình phải nằm trong ngân sách cgroup và được kiểm chứng bằng tải đỉnh.

### 8.2. Theo dõi bằng BufferPoolMXBean

JMX cung cấp `BufferPoolMXBean` để quan sát các buffer pool như `direct` và `mapped`:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(
        BufferPoolMXBean.class)) {
    System.out.printf(
            "pool=%s count=%d used=%d capacity=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getMemoryUsed(),
            pool.getTotalCapacity());
}
```

Các giá trị có ý nghĩa:

- `getCount()`: số buffer trong pool mà JVM báo cáo.
- `getTotalCapacity()`: tổng capacity của các buffer trong pool.
- `getMemoryUsed()`: lượng bộ nhớ mà JVM ước lượng đang dùng cho pool; giá trị có thể là `-1` nếu không xác định được.

Không đồng nhất `totalCapacity` với RSS. Capacity là dung lượng logic của buffer; memory used là ước lượng theo implementation; RSS/cgroup memory phản ánh mức resident/accounting của hệ điều hành. Theo dõi cả ba để hiểu direct memory và tác động lên container.

## 9. Chẩn đoán direct memory tăng bất thường

Các dấu hiệu thường gặp:

- Heap used ổn định nhưng RSS hoặc cgroup memory tăng.
- Buffer pool `direct` có `count`, `capacity` hoặc `memoryUsed` tăng theo thời gian.
- Xuất hiện `OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory`.
- Tăng số request đồng thời làm native memory tăng gần tuyến tính.
- Tài nguyên giảm chậm sau khi tải kết thúc vì buffer vẫn còn reachable hoặc cleanup chưa được thực hiện.

Quy trình điều tra:

1. Xác định direct memory limit, heap max, container memory limit và mức headroom hiện tại.
2. Đo direct buffer pool theo thời gian bằng JMX hoặc metrics tương đương.
3. Đối chiếu số buffer, tổng capacity và thời điểm tăng với request rate, thread count và queue depth.
4. Tìm nơi gọi `allocateDirect()` và kiểm tra có tạo buffer trong mỗi request/task hay không.
5. Kiểm tra buffer có được giữ trong cache, queue, field tĩnh, callback hoặc view (`slice`/`duplicate`) hay không.
6. Kiểm tra pool có giới hạn tổng dung lượng, có trả buffer đúng một lần và có xử lý cancellation không.
7. So sánh RSS, cgroup memory, heap và native memory để loại trừ các nguồn tăng khác.
8. Chạy tải đại diện sau khi sửa và xác nhận số buffer cùng direct memory trở về mức ổn định.

Không tăng `MaxDirectMemorySize` ngay khi gặp lỗi reserve. Nếu nguyên nhân là buffer leak hoặc allocation không giới hạn, tăng giới hạn chỉ trì hoãn sự cố và có thể khiến container bị OOM kill.

## 10. An toàn dữ liệu và quyền sở hữu

### 10.1. Buffer cũ không tự được xóa

`clear()` chỉ thay đổi position, limit và mark; nó không xóa byte cũ. Nếu buffer chứa token, dữ liệu cá nhân hoặc nội dung nhạy cảm, việc tái sử dụng có thể làm dữ liệu cũ bị đọc bởi consumer tiếp theo nếu code không ghi đè đầy đủ.

Khi yêu cầu bảo mật cần xóa dữ liệu, phải chủ động ghi đè vùng có dữ liệu nhạy cảm trước khi trả buffer về pool, đồng thời hiểu giới hạn của việc xóa trong môi trường JVM và native. Không giả định `clear()` hoặc GC sẽ zero-fill bộ nhớ ngay.

### 10.2. Quyền sở hữu và chuyển giao

Mỗi buffer nên có một chủ sở hữu tại một thời điểm. Nếu một component mượn buffer từ pool, nó phải trả lại sau khi mọi thao tác đọc/ghi hoàn tất. Khi chuyển buffer sang tác vụ bất đồng bộ, cần chuyển cả quyền sở hữu hoặc tạo một bản sao có vòng đời độc lập.

Không trả buffer về pool khi callback, future, native operation hoặc một thread khác vẫn giữ view của nó. Không dùng cùng buffer cho hai request đồng thời nếu không có cơ chế phân vùng hoặc đồng bộ.

## 11. So sánh hiệu năng đúng cách

Để quyết định heap hay direct buffer, benchmark phải đại diện cho đường xử lý thật.

Đo tối thiểu:

- Thời gian cấp phát buffer và chi phí cleanup.
- Throughput đọc/ghi ở cùng kích thước buffer.
- CPU time/request hoặc bytes/second.
- Allocation rate và GC pause đối với heap buffer.
- Direct memory usage, RSS và cgroup memory đối với direct buffer.
- Latency p50/p95/p99 dưới cùng số request đồng thời.
- Số buffer đồng thời và thời gian giữ buffer.

Thử nhiều kích thước và vòng đời khác nhau, chẳng hạn 4 KiB, 64 KiB và 1 MiB; dùng workload đại diện thay vì coi các kích thước này là ngưỡng lựa chọn. So sánh cả trường hợp tạo mới mỗi lần và trường hợp tái sử dụng qua pool.

Nếu chỉ benchmark `put()` vào heap và direct buffer trong một vòng lặp, kết quả không thể đại diện cho native I/O. Nếu mục tiêu là tối ưu socket/file, hãy benchmark toàn bộ đường channel read/write cùng dữ liệu, số kết nối và tải đồng thời phù hợp.

## 12. Những sai lầm thường gặp

- **Cho rằng direct luôn nhanh hơn:** direct allocation đắt và không đảm bảo zero-copy. Đo cả cấp phát, I/O và cleanup.
- **Tạo direct buffer cho từng request:** native memory có thể tăng trước khi cleanup. Tái sử dụng hoặc dùng pool có giới hạn.
- **Bỏ tham chiếu rồi nghĩ bộ nhớ được trả ngay:** thời điểm cleanup phụ thuộc GC/runtime. Quản lý vòng đời và giới hạn dung lượng.
- **Chỉ theo dõi heap:** direct memory nằm ngoài heap. Theo dõi BufferPoolMXBean, RSS và cgroup memory.
- **Đặt direct memory limit bằng toàn bộ container:** không còn headroom cho heap và native resource khác. Lập ngân sách tổng thể.
- **Gọi `clear()` để xóa dữ liệu:** `clear()` không zero-fill. Xóa dữ liệu nhạy cảm theo yêu cầu bảo mật trước khi tái sử dụng.
- **Trả buffer khi view vẫn còn được dùng:** slice/duplicate chia sẻ nội dung. Quản lý ownership của cả view và operation.
- **Dùng buffer chung giữa nhiều thread mà không có quy tắc:** position/limit và nội dung có thể bị race. Xác định quyền đọc/ghi hoặc đồng bộ.
- **Tăng MaxDirectMemorySize để chữa leak:** giới hạn lớn hơn chỉ trì hoãn cạn bộ nhớ. Tìm nơi cấp phát và retention trước.

## 13. Checklist lựa chọn và vận hành

- Buffer có nhỏ, ngắn hạn và chủ yếu xử lý trong Java không?
- API đích có thực sự hưởng lợi từ direct buffer không?
- Đã đo cả allocation cost và I/O throughput chưa?
- Direct buffer có được tái sử dụng hoặc quản lý bằng pool có giới hạn không?
- Pool có giới hạn số lượng, tổng capacity và thời gian chờ mượn không?
- Quyền sở hữu có rõ ràng khi chuyển qua task bất đồng bộ không?
- Không còn operation hoặc view nào sử dụng buffer trước khi trả pool chứ?
- Đã đặt ngân sách direct memory cùng heap, metaspace, stack và native memory chưa?
- Đã theo dõi direct pool, RSS và cgroup memory chưa?
- Có xử lý `OutOfMemoryError` do direct buffer exhaustion và chính sách backpressure phù hợp không?
- Dữ liệu nhạy cảm có được xử lý trước khi buffer được tái sử dụng không?
- Benchmark có dùng workload và đường I/O thực tế không?

## 14. Kết luận

`ByteBuffer.allocate()` tạo heap buffer, phù hợp với dữ liệu nhỏ, ngắn hạn và xử lý thuần Java. `ByteBuffer.allocateDirect()` tạo direct buffer với nội dung ngoài heap, có thể hữu ích cho I/O native lớn và được tái sử dụng, nhưng chi phí cấp phát cao hơn và làm tăng direct/native memory. Cả hai đều dùng chung mô hình position, limit, capacity và các thao tác đọc/ghi của ByteBuffer.

Hãy chọn buffer dựa trên benchmark của đường xử lý thực tế. Với direct buffer, cần quản lý số lượng và dung lượng, tái sử dụng có giới hạn, xác định ownership khi có task bất đồng bộ, theo dõi BufferPoolMXBean cùng RSS/cgroup memory và giữ headroom cho toàn bộ tiến trình. Heap usage thấp không có nghĩa ứng dụng còn đủ bộ nhớ native, và direct buffer không tự động mang lại hiệu năng cao hơn.
