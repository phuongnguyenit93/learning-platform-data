# Memory-mapped file và tác động đến bộ nhớ tiến trình

## 1. Memory mapping là gì?

Memory-mapped file là cơ chế ánh xạ một vùng của file vào không gian địa chỉ ảo của tiến trình. Thay vì đọc từng khối dữ liệu bằng các lệnh I/O tường minh rồi chép vào buffer do ứng dụng quản lý, chương trình truy cập vùng dữ liệu đã ánh xạ như một vùng nhớ.

Trên các hệ điều hành phổ biến, hệ điều hành quản lý quan hệ giữa vùng địa chỉ ảo và các trang của file. Khi chương trình truy cập một trang chưa có trong bộ nhớ vật lý, page fault có thể khiến hệ điều hành nạp dữ liệu từ page cache hoặc thiết bị lưu trữ. Các trang được truy cập thường xuyên có thể tiếp tục nằm trong RAM; những trang ít dùng có thể bị thu hồi theo chính sách bộ nhớ của hệ điều hành.

Memory mapping thường hữu ích khi:

- Đọc file lớn hoặc dữ liệu có cấu trúc cần truy cập theo vị trí.
- Truy cập ngẫu nhiên vào các vùng dữ liệu mà không muốn tự quản lý nhiều lần đọc/ghi block.
- Chia sẻ vùng dữ liệu file-backed giữa nhiều tiến trình theo semantics của hệ điều hành.
- Làm việc với index, segment, log hoặc dữ liệu nhị phân có offset ổn định.

Memory mapping cũng làm thay đổi cách quan sát bộ nhớ tiến trình. Dung lượng file được ánh xạ vào không gian địa chỉ ảo không đồng nghĩa toàn bộ file đã được nạp vào RAM. Tuy nhiên, các trang đã được truy cập có thể trở thành resident pages, được tính vào RSS/PSS hoặc bộ nhớ file-backed của container tùy hệ điều hành và cách đo.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, cần xem memory-mapped file là tài nguyên file-backed ngoài heap. Việc đánh giá phải kết hợp kích thước vùng ánh xạ, working set thực tế, page fault, page cache, dirty pages, RSS và giới hạn memory của tiến trình/container.

## 2. Virtual address, resident memory và page cache

Khi ứng dụng ánh xạ file, hệ điều hành dành một vùng địa chỉ ảo cho mapping. Vùng này tạo ra không gian để process truy cập file bằng load/store memory operation. Các trang vật lý không nhất thiết được nạp ngay tại thời điểm gọi map.

Cần phân biệt ba khái niệm:

- **Virtual address space:** vùng địa chỉ mà tiến trình có thể truy cập. Mapping file lớn có thể làm virtual size tăng mạnh dù chưa đọc toàn bộ dữ liệu.
- **Resident set:** những trang hiện đang có mặt trong RAM và được tính vào bộ nhớ resident của tiến trình theo cách hệ điều hành báo cáo.
- **Page cache:** bộ nhớ hệ điều hành dùng để cache nội dung file. File-backed mapping thường tương tác với page cache; trang có thể được chia sẻ giữa các process cùng ánh xạ file.

Một file 20 GiB có thể được ánh xạ vào một tiến trình mà không làm RSS tăng ngay 20 GiB. Nếu tiến trình chỉ đọc một số vùng, chỉ những trang cần thiết mới có thể được đưa vào RAM. Khi workload truy cập gần như toàn bộ file, working set resident có thể tăng đáng kể.

### 2.1. Page fault khi truy cập mapping

Khi CPU truy cập một địa chỉ thuộc mapping nhưng trang tương ứng chưa có trong trạng thái resident hoặc chưa được thiết lập page table phù hợp, hệ điều hành xử lý page fault.

Hai loại thường được nhắc tới trên Linux:

- **Minor page fault:** cần cập nhật mapping/page table hoặc lấy trang đã có sẵn trong RAM/page cache mà không cần đọc từ thiết bị lưu trữ.
- **Major page fault:** cần thực hiện I/O để lấy trang từ backing storage hoặc chờ I/O tương ứng.

Page fault không tự động là lỗi. Nó là một phần bình thường của cơ chế demand paging. Tuy nhiên, major fault trong đường xử lý request có thể tạo latency cao và khó dự đoán, nhất là với truy cập ngẫu nhiên hoặc working set lớn hơn RAM khả dụng.

### 2.2. Working set và locality

Working set là tập trang mà workload thường xuyên truy cập trong một khoảng thời gian. Nếu working set vừa với bộ nhớ có thể cấp cho ứng dụng và hệ điều hành, mapping có thể tận dụng page cache hiệu quả.

Nếu working set lớn hơn RAM khả dụng, hệ điều hành phải liên tục nạp trang mới và thu hồi trang cũ. Khi workload quay lại các trang vừa bị thu hồi, page fault và I/O tăng. Hiện tượng này có thể tạo page churn hoặc thrashing, làm latency tăng dù heap Java vẫn thấp.

Truy cập tuần tự thường có thể tận dụng read-ahead của hệ điều hành. Truy cập ngẫu nhiên trên file lớn có thể tạo nhiều page fault rải rác. Cần benchmark bằng pattern truy cập giống production, không chỉ đo một lần đọc tuần tự.

## 3. Memory mapping trong Java

Java cung cấp memory mapping qua **FileChannel**. API truyền thống trả về **MappedByteBuffer**, cho phép truy cập dữ liệu theo vị trí bằng các thao tác của **ByteBuffer**.

Ví dụ đọc một file theo mapping:

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class MappedFileReader {
    public static byte readFirstByte(Path path) throws IOException {
        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {
            long size = channel.size();
            if (size == 0) {
                throw new IllegalArgumentException("File is empty");
            }

            MappedByteBuffer mapped = channel.map(
                FileChannel.MapMode.READ_ONLY, 0, 1);

            return mapped.get(0);
        }
    }
}
~~~

Ví dụ minh họa thao tác mapping truyền thống. Cần lưu ý rằng đóng **FileChannel** không đồng nghĩa mapping được unmap ngay. Mapping có vòng đời riêng và vẫn có thể tồn tại sau khi channel đã đóng.

### 3.1. Các chế độ mapping

**FileChannel.MapMode** cung cấp các chế độ chính:

| Chế độ | Ý nghĩa | Tác động khi ghi |
|---|---|---|
| **READ_ONLY** | Chỉ đọc vùng file được ánh xạ | Ghi qua mapping bị cấm |
| **READ_WRITE** | Đọc và ghi vùng file được ánh xạ | Thay đổi có thể được ghi về file |
| **PRIVATE** | Mapping copy-on-write | Thay đổi của process không được ghi trở lại file gốc theo semantics của chế độ này |

**PRIVATE** thường phù hợp khi process cần sửa dữ liệu trong vùng mapping cho riêng mình mà không muốn thay đổi file gốc. Khi ghi vào trang private, hệ điều hành có thể tạo bản sao copy-on-write. Những trang này có thể làm tăng anonymous/private memory thay vì chỉ là file-backed shared pages.

Không chọn mode chỉ dựa trên tên. Hãy xác định rõ dữ liệu có được phép thay đổi không, có cần chia sẻ thay đổi với process khác không và yêu cầu persistence là gì.

### 3.2. Offset, length và giới hạn vùng ánh xạ

Mapping thường chỉ ánh xạ một vùng bắt đầu tại offset và có length xác định. Cần kiểm tra:

- Offset không âm và nằm trong phạm vi file phù hợp.
- Length không âm và không vượt quá dữ liệu file có thể ánh xạ.
- Phép cộng offset + length không overflow.
- File không bị truncate hoặc thay đổi kích thước theo cách xung đột trong lúc mapping còn được sử dụng.
- Kích thước mapping phù hợp với giới hạn API, JVM và nền tảng.

Với mode ghi, API có thể mở rộng file để chứa vùng mapping được yêu cầu; nội dung vùng mới mở rộng không nên được giả định là đã khởi tạo theo giá trị nghiệp vụ. Hãy kiểm tra contract của mode và JDK đang dùng, đồng thời tự khởi tạo metadata/record trước khi cho reader truy cập.

**MappedByteBuffer** kế thừa giới hạn chỉ số kiểu **int** của **ByteBuffer**, nên một buffer đơn lẻ không thể biểu diễn vùng lớn hơn giới hạn dung lượng của nó. Với file lớn, có thể chia thành các window/segment nhỏ, mỗi vùng có offset và lifecycle riêng. API Foreign Function & Memory hiện đại hỗ trợ **MemorySegment** với kích thước biểu diễn bằng **long**, nhưng vẫn phải tuân thủ giới hạn nền tảng và API.

## 4. Mapping không nạp toàn bộ file ngay lập tức

Một hiểu lầm phổ biến là gọi **map()** đồng nghĩa đọc toàn bộ file vào RAM. Thực tế, mapping chủ yếu thiết lập vùng địa chỉ ảo và metadata cần thiết. Việc nạp trang thường diễn ra khi trang được truy cập, tùy hệ điều hành và JVM.

Điều này có một số hệ quả:

- RSS có thể tăng dần khi ứng dụng truy cập thêm các vùng của file.
- Hai process ánh xạ cùng file có thể chia sẻ các trang file-backed resident; số RSS riêng lẻ có thể cộng trùng trang chia sẻ.
- PSS phân bổ chi phí trang chia sẻ theo tỷ lệ giữa các process mapping trang đó.
- Page cache có thể giữ trang sau khi một process không còn truy cập, để process khác hoặc lần truy cập sau dùng lại.
- Áp lực bộ nhớ có thể khiến hệ điều hành thu hồi page cache hoặc mapping pages; truy cập lại có thể phát sinh page fault.

Không nên lấy kích thước mapping làm đại diện cho RSS. Cũng không nên chỉ nhìn RSS của một process nếu có nhiều process chia sẻ cùng file mapping.

### 4.1. load() và isLoaded()

**MappedByteBuffer.load()** yêu cầu hệ điều hành nạp các trang của mapping vào bộ nhớ vật lý trong phạm vi có thể. Nó có thể tạo I/O và làm tăng working set, vì vậy gọi trên một file rất lớn có thể gây áp lực bộ nhớ.

**isLoaded()** chỉ là gợi ý về việc các trang hiện có khả năng resident; trạng thái có thể thay đổi ngay sau khi kiểm tra do hệ điều hành thu hồi hoặc nạp trang. Không dùng kết quả này như một cam kết rằng lần truy cập kế tiếp sẽ không có page fault.

Nếu cần prefetch, chỉ làm trên vùng có working set được kiểm soát và đo tác động đến latency, I/O và memory headroom.

## 5. Tác động đến RSS, PSS và container memory

Memory mapping làm xuất hiện một loại bộ nhớ cần quan sát riêng so với Java heap và direct buffer.

| Chỉ số | Ý nghĩa | Cách diễn giải với mapped file |
|---|---|---|
| VSZ / virtual size | Tổng không gian địa chỉ ảo của process | Có thể tăng gần với tổng kích thước mapping |
| RSS | Trang resident đang được tính cho process | Tăng khi các trang mapping được nạp vào RAM |
| PSS | Resident pages chia sẻ được phân bổ theo tỷ lệ | Hữu ích khi nhiều process cùng mapping file |
| Heap used | Object Java đang dùng trên heap | Không bao gồm trực tiếp các trang file-backed mapping |
| Direct buffer memory | Vùng direct buffer do JVM quản lý | Là nhóm off-heap khác với file-backed mapping |
| Container memory | Bộ nhớ được tính cho cgroup/container | Có thể gồm anonymous memory và file cache tùy accounting |

Trên Linux, có thể xem mapping theo process trong **/proc/<pid>/maps** và thông tin RSS/PSS theo vùng trong **/proc/<pid>/smaps** hoặc **smaps_rollup**. Các trường như **Rss**, **Pss**, **Shared_Clean**, **Private_Dirty**, **Anonymous** và **FilePmdMapped** giúp phân biệt một phần file-backed và anonymous memory.

Với cgroup v2, **memory.current** cho biết mức sử dụng bộ nhớ hiện tại của cgroup; **memory.stat** có thể cung cấp các nhóm như **anon**, **file**, **file_mapped**, **file_dirty** và **file_writeback**. Cách accounting và trường metric cụ thể phụ thuộc kernel. Không cộng RSS của nhiều process một cách đơn giản khi các process chia sẻ cùng page cache, vì có thể đếm lặp trang vật lý.

### 5.1. Mapped pages vẫn có thể gây OOM container

Heap Java có thể còn nhiều dung lượng nhưng container vẫn chạm memory limit vì file-backed pages, direct memory, native allocation, thread stack hoặc anonymous memory tăng. Hệ điều hành có thể reclaim một phần page cache, nhưng không phải mọi trang đều có thể thu hồi ngay hoặc không có chi phí.

Nếu mapping có nhiều trang dirty, hệ điều hành có thể cần writeback trước khi tái sử dụng chúng. Khi memory pressure cao, page reclaim và writeback có thể làm I/O tăng và kéo dài latency.

Vì vậy, không thể kết luận tiến trình an toàn chỉ vì heap used thấp hơn **-Xmx**. Cần theo dõi RSS/PSS, cgroup memory, page cache và dirty/writeback pages cùng heap metrics.

## 6. Đọc mapping và ghi mapping có chi phí khác nhau

### 6.1. Read-only mapping

Với read-only mapping, ứng dụng đọc trực tiếp nội dung file qua vùng địa chỉ được ánh xạ. Khi trang chưa resident, lần truy cập có thể phát sinh page fault và I/O. Khi trang đã ở page cache, truy cập tiếp theo có thể nhanh hơn đáng kể.

Đối với dữ liệu đọc nhiều, ít thay đổi và có locality tốt, mapping có thể giảm số lần gọi I/O API và tận dụng page cache. Nhưng mapping không đảm bảo mọi thao tác đọc đều nhanh: random access trên storage chậm có thể tạo tail latency cao.

### 6.2. Read-write mapping

Với **READ_WRITE**, ghi vào vùng mapping có thể làm trang trở thành dirty. Hệ điều hành ghi dirty pages về backing file theo cơ chế writeback của nó. Thời điểm ghi vật lý có thể khác thời điểm ứng dụng thực hiện store.

**MappedByteBuffer.force()** yêu cầu các thay đổi trong mapping được ghi về storage theo semantics của API. Lệnh này có thể chờ I/O và làm tăng latency. Nó không tạo transaction nhiều field, không thay thế protocol WAL và không tự đảm bảo tính nhất quán của cấu trúc dữ liệu khi process crash.

Nếu dữ liệu cần durability hoặc crash consistency, cần thiết kế định dạng ghi, thứ tự cập nhật, checksum, versioning và cơ chế đồng bộ phù hợp. Một thao tác ghi memory-mapped không tự động trở thành giao dịch nguyên tử.

### 6.3. Copy-on-write mapping

Với **PRIVATE**, ghi vào mapping tạo thay đổi riêng cho process theo copy-on-write. Các thay đổi này không được dùng như cách cập nhật file gốc. Khi ghi nhiều trang, private dirty memory có thể tăng và tác động đến RSS/container memory.

Nếu mục tiêu là cập nhật file, cần chọn **READ_WRITE** hoặc API ghi file phù hợp. Nếu mục tiêu là tạo bản làm việc riêng, **PRIVATE** có thể hữu ích nhưng phải tính ngân sách cho các trang copy-on-write.

## 7. Persistence và đồng bộ dữ liệu

Memory mapping cung cấp cách truy cập file qua bộ nhớ, nhưng không tự giải quyết mọi vấn đề về durability, atomicity và concurrency.

### 7.1. Ghi dữ liệu bền vững

Với mapping read-write, gọi **force()** khi cần yêu cầu đồng bộ các thay đổi của vùng mapping xuống storage. Semantics cuối cùng còn phụ thuộc filesystem, thiết bị lưu trữ và nền tảng. Không nên diễn giải **force()** như một transaction database hoặc bảo đảm rằng nhiều trường được ghi nguyên tử cùng nhau.

Nếu ứng dụng cần bảo đảm dữ liệu sau crash, cần thiết kế giao thức ghi rõ ràng. Ví dụ, ghi dữ liệu mới vào vùng riêng, force dữ liệu theo thứ tự cần thiết, rồi cập nhật metadata/version hoặc commit marker theo quy tắc đã thiết kế. Đối với hệ thống quan trọng, nên dùng storage engine hoặc database có cơ chế durability được kiểm chứng thay vì tự tạo transaction bằng vài thao tác trên mapping.

### 7.2. Nhiều thread hoặc process cùng truy cập

Nếu nhiều thread cùng đọc/ghi mapping, phải xác định vùng nào được chia sẻ và cách đồng bộ. Không giả định rằng nhiều thao tác ghi vào các vị trí liên quan tự động có tính nguyên tử hoặc có thứ tự nhìn thấy mong muốn.

File lock có thể giúp phối hợp giữa process, nhưng semantics và mức độ bắt buộc phụ thuộc hệ điều hành/filesystem; trên nhiều nền tảng, file lock có tính advisory. Một process không tuân thủ giao thức lock vẫn có thể truy cập file. Lock vùng file cũng không tự động biến nhiều thao tác ghi thành transaction.

Đối với dữ liệu dùng chung, cần quy định ownership của vùng, protocol version, locking hoặc atomic primitive phù hợp, cách phát hiện ghi dở và phục hồi sau crash.

### 7.3. Tránh thay đổi kích thước file khi mapping đang hoạt động

Nếu một process truncate file trong khi process khác vẫn giữ mapping, hành vi truy cập vào vùng bị thay đổi có thể phụ thuộc hệ điều hành và có thể dẫn tới lỗi nghiêm trọng. Không nên dựa vào một hành vi nhất quán xuyên nền tảng.

Thiết kế an toàn hơn là quản lý vòng đời file và mapping qua một giao thức: ngừng cấp quyền truy cập mới, chờ reader/writer đang hoạt động kết thúc, unmap hoặc đóng scope, rồi mới truncate/replace file. Có thể dùng file generation mới và chuyển metadata/handle sau khi mapping cũ không còn được sử dụng.

## 8. Vòng đời mapping và giới hạn cleanup

Mapping là tài nguyên có vòng đời riêng. Một số khác biệt quan trọng:

- Đóng **FileChannel** sau khi map không tự động unmap vùng đã ánh xạ.
- Với **MappedByteBuffer** truyền thống, mapping thường tồn tại cho đến khi buffer được thu gom; Java API truyền thống không cung cấp một phương thức close/unmap tường minh phổ quát.
- Chờ GC để unmap không phù hợp nếu ứng dụng cần giải phóng mapping đúng deadline hoặc mở/đóng nhiều file lớn liên tục.
- Một mapping còn sống có thể tiếp tục giữ vùng địa chỉ và các trang resident mà hệ điều hành chưa thu hồi.
- Không nên dùng reflection hoặc API nội bộ như một cơ chế unmap portable; chúng có thể thay đổi giữa các JDK và vendor.

Đối với mapping truyền thống, quản lý số mapping đồng thời, giới hạn file size, tránh giữ reference tới MappedByteBuffer lâu hơn cần thiết và theo dõi số file đang mở. Cần hiểu rằng đóng channel chỉ giải phóng channel/descriptor theo hợp đồng; nó không nhất thiết kết thúc mapping.

### 8.1. Foreign Function & Memory API với Arena

Từ JDK 22, Foreign Function & Memory API được chuẩn hóa và **FileChannel** có overload map vào **Arena**, trả về **MemorySegment**. Arena cung cấp scope rõ ràng hơn cho vòng đời vùng nhớ mapping.

Ví dụ đọc một vùng file với Arena:

~~~java
import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class ScopedMapping {
    public static byte readFirstByte(Path path) throws IOException {
        try (FileChannel channel = FileChannel.open(
                    path, StandardOpenOption.READ);
             Arena arena = Arena.ofConfined()) {

            long size = channel.size();
            if (size == 0) {
                throw new IllegalArgumentException("File is empty");
            }

            MemorySegment segment = channel.map(
                FileChannel.MapMode.READ_ONLY, 0, size, arena);

            return segment.get(ValueLayout.JAVA_BYTE, 0);
        }
    }
}
~~~

Khi thoát khỏi try-with-resources, Arena được đóng và segment thuộc scope đó không còn được truy cập. Điều này giúp vòng đời mapping rõ ràng hơn so với chờ GC của MappedByteBuffer truyền thống.

**Arena.ofConfined()** giới hạn truy cập theo thread sở hữu. Nếu cần chia sẻ segment giữa nhiều thread, phải chọn shared arena phù hợp và đồng bộ thời điểm đóng với các thao tác đang chạy. Đóng Arena trong khi thread khác còn truy cập segment sẽ khiến thao tác đó không còn hợp lệ.

FFM API có từ trước dưới dạng preview/incubator ở một số JDK; ví dụ trên yêu cầu API chuẩn hóa trong JDK 22 trở lên. Với JDK cũ hơn, kiểm tra chính xác API và trạng thái preview của phiên bản đang dùng.

## 9. Mapping file lớn theo cửa sổ

Với file lớn hơn giới hạn của một MappedByteBuffer, hoặc khi không muốn giữ một vùng mapping rất lớn, có thể chia file thành các cửa sổ (window). Mỗi cửa sổ ánh xạ một offset và length giới hạn.

Ví dụ khái niệm:

~~~java
long fileSize = channel.size();
long windowSize = 256L * 1024 * 1024;

for (long offset = 0; offset < fileSize; offset += windowSize) {
    long length = Math.min(windowSize, fileSize - offset);

    MappedByteBuffer window = channel.map(
        FileChannel.MapMode.READ_ONLY, offset, length);

    // Xử lý các record nằm trong cửa sổ hiện tại.
    // Không giữ reference tới mọi window nếu không cần.
}
~~~

Ví dụ minh họa cách tính vùng. Code production cần xử lý record cắt qua ranh giới hai window, overflow khi tính offset, lỗi I/O và chính sách lifecycle/unmap. Nếu một record có thể bắt đầu ở cuối window và kết thúc ở window tiếp theo, cần carry phần dữ liệu chưa hoàn chỉnh hoặc chọn window alignment theo định dạng record.

Windowing giới hạn kích thước từng buffer và giúp xử lý dữ liệu theo vùng có locality rõ ràng. Với MappedByteBuffer truyền thống, bỏ tham chiếu tới window cũ chỉ làm buffer đủ điều kiện để GC thu gom; nó không bảo đảm mapping được unmap ngay trước khi mở window tiếp theo. Nếu cần kết thúc từng mapping theo scope xác định, cân nhắc API MemorySegment với Arena trên JDK 22 trở lên. Dù dùng cách nào, không giữ reference tới window đã xử lý trong collection hoặc callback nếu không còn cần.

Với FFM API trên JDK mới, có thể map segment theo offset/length bằng Arena và đóng scope khi xử lý xong. Vẫn cần kiểm soát tổng số segment, working set và concurrency.

## 10. Khi nào memory mapping phù hợp?

Mapping có thể phù hợp khi dữ liệu file có cấu trúc, cần truy cập theo offset, được đọc nhiều và có locality tốt. Một số tình huống:

- Index hoặc dictionary lớn được đọc thường xuyên.
- Segment dữ liệu bất biến hoặc gần như bất biến.
- File log hoặc data file cần scan theo vùng.
- Dữ liệu nhị phân có record cố định hoặc offset được lưu sẵn.
- Nhiều process cần chia sẻ dữ liệu file-backed theo giao thức rõ ràng.

Mapping có thể kém phù hợp khi:

- Mỗi request chỉ đọc một lượng nhỏ và ngẫu nhiên trên file rất lớn.
- Working set vượt xa RAM và tạo nhiều major page fault.
- Đường xử lý có yêu cầu latency rất chặt nhưng page fault/I/O không được kiểm soát.
- File thường xuyên bị truncate, replace hoặc ghi đồng thời mà không có protocol.
- Ứng dụng cần cleanup mapping tức thời nhưng đang dùng API truyền thống không có scope unmap rõ ràng.
- Dữ liệu cần transaction, durability hoặc crash recovery phức tạp mà mapping đơn thuần không cung cấp.

### 10.1. So sánh với read/write buffer thông thường

| Tiêu chí | Memory-mapped file | FileChannel read/write với buffer |
|---|---|---|
| Cách truy cập | Truy cập vùng file qua địa chỉ bộ nhớ | Gọi API đọc/ghi vào buffer |
| Nạp dữ liệu | Demand paging và page cache | I/O đưa dữ liệu vào buffer theo thao tác |
| Random access | Có thể thuận tiện khi truy cập theo offset | Cần quản lý position hoặc positional read |
| Kiểm soát I/O | Page fault và writeback do OS điều phối | Ứng dụng kiểm soát thời điểm và kích thước thao tác rõ hơn |
| Vòng đời | Mapping có lifecycle riêng | Buffer và channel có thể đóng/quản lý tường minh hơn |
| Bộ nhớ | File-backed pages và address space | Buffer heap/direct do ứng dụng quản lý |
| Latency | Có thể có page fault bất ngờ | I/O vẫn có thể chậm nhưng ranh giới thao tác rõ hơn |
| Chia sẻ process | Có thể chia sẻ mapping theo OS semantics | Thường cần cơ chế IPC hoặc file I/O riêng |

Không có phương pháp luôn nhanh hơn. Mapping có thể giảm chi phí gọi API hoặc copy trong một số workload, nhưng page fault, TLB pressure, cache miss, storage latency và quản lý mapping cũng có chi phí. Hãy benchmark với kích thước file, pattern truy cập và concurrency thực tế.

### 10.2. Mapping không đồng nghĩa zero-copy toàn bộ pipeline

Truy cập memory-mapped file không tự động loại bỏ mọi copy. Ứng dụng vẫn có thể copy bytes sang array, decode thành String, parse thành object hoặc serialize sang buffer khác. Network stack và thư viện tiếp theo cũng có thể tạo copy.

Nếu mục tiêu là giảm copy, cần phân tích toàn bộ pipeline và đo allocation/copy thực tế. Không kết luận zero-copy chỉ vì dùng memory mapping.

## 11. Đo tác động của mapping

Một bài benchmark nên ghi nhận đồng thời:

| Nhóm | Metric |
|---|---|
| Mapping | Tổng byte mapped, số mapping, tuổi mapping và vùng được truy cập |
| Process memory | VSZ, RSS, PSS, shared/private pages |
| Container | memory.current, memory.stat, memory.events và memory limit |
| Page fault | Minor/major fault rate, fault latency nếu công cụ hỗ trợ |
| I/O | Read bytes, write bytes, IOPS, storage latency và writeback |
| CPU | Process CPU, system CPU, page fault handling và throttling |
| Ứng dụng | Throughput, p50/p95/p99, timeout và error rate |
| File | File size, file generation, số descriptor và trạng thái open |

### 11.1. Linux process metrics

Trên Linux, các nguồn thường dùng:

- **/proc/<pid>/maps:** danh sách vùng memory mapping và file tương ứng.
- **/proc/<pid>/smaps:** chi tiết theo mapping như Size, Rss, Pss, Shared/Private và dirty pages.
- **/proc/<pid>/smaps_rollup:** tổng hợp một số thông tin resident của process.
- **/proc/<pid>/stat** và các công cụ hệ thống: thông tin page fault và CPU theo process.
- Cgroup v2 **memory.current**, **memory.stat**, **memory.events**: accounting và sự kiện bộ nhớ của container.

Đây là giao diện đặc thù Linux. Trên Windows hoặc các hệ điều hành khác, cần dùng công cụ tương ứng như process working set, mapped file view và system memory counters.

### 11.2. Kiểm tra page fault và storage I/O

Nếu latency tăng sau khi bật mapping, hãy xác định có phải major page fault hoặc storage I/O đang nằm trên đường xử lý. Có thể dùng công cụ profiling hệ điều hành, performance counter hoặc tracing để quan sát fault và I/O. Phân biệt fault do lần đầu truy cập với fault lặp lại do working set bị thu hồi.

Một benchmark chỉ chạy lần thứ hai có thể tận dụng page cache nóng và cho kết quả tốt hơn lần đầu. Báo cáo phải nói rõ đo cold-cache hay warm-cache. Nếu production có cả hai trạng thái, cần thử cả hai.

## 12. Ví dụ điều tra: heap thấp nhưng RSS tăng

Một dịch vụ ánh xạ nhiều file index. Heap used dao động ổn định quanh 500 MiB, nhưng RSS tăng từ 1,2 GiB lên 3,0 GiB khi lưu lượng đọc mở rộng sang nhiều vùng dữ liệu. Container memory tiến gần limit và có dấu hiệu reclaim.

Quy trình điều tra:

1. Kiểm tra tổng dung lượng mapping và các file đang được ánh xạ.
2. So sánh RSS/PSS theo từng vùng trong **smaps** để tìm mapping có resident pages lớn.
3. Đối chiếu **memory.stat** để xem file-backed memory, anonymous memory và dirty/writeback pages.
4. Xem page fault và storage I/O theo thời gian.
5. Xác định workload có mở rộng working set hay mapping cũ không được kết thúc.
6. Kiểm tra channel, MappedByteBuffer reference và scope/arena nếu dùng FFM.
7. Giảm số mapping đồng thời hoặc dùng windowing nếu phù hợp; thiết lập lifecycle rõ ràng và thử lại.
8. Chạy soak test để xác nhận RSS và container memory ổn định sau nhiều chu kỳ.

Trong tình huống này, tăng **-Xmx** không giải quyết trực tiếp nguyên nhân vì heap không phải phần tăng chính. Cần quản lý file-backed pages, working set, mapping lifetime và tổng memory budget của container.

## 13. Ngân sách bộ nhớ cho memory-mapped file

Khi lập ngân sách, không dùng tổng kích thước file mapped làm RSS dự kiến, nhưng cũng không bỏ qua mapping vì “nó không nằm trên heap”.

Có thể chia ngân sách tiến trình thành:

\[
M_{process} \approx M_{heap} + M_{metaspace/code} + M_{stacks}
+ M_{direct/native} + M_{mapped\ resident} + M_{other}
\]

Đây là mô hình khái niệm; RSS/PSS và cgroup accounting có thể đếm shared/file-backed pages theo cách khác nhau, nên không cộng các metric từ nhiều nguồn một cách máy móc.

Đối với mapping, cần ước lượng:

- Tổng vùng địa chỉ ảo được map.
- Working set resident trong tải bình thường và burst.
- Tỷ lệ trang private dirty do copy-on-write hoặc ghi mapping.
- Page cache và file-backed memory được tính trong cgroup.
- Số mapping đồng thời và thời gian giữ mapping.
- Headroom cho heap, native allocation, thread stack và I/O buffers.

Ví dụ, ứng dụng ánh xạ 50 GiB file index nhưng chỉ truy cập 2 GiB working set trong điều kiện bình thường. RSS mapping có thể thấp hơn nhiều so với 50 GiB. Nếu một đợt truy vấn mới làm working set tăng lên 15 GiB, memory pressure có thể thay đổi đáng kể dù kích thước mapping không đổi.

Cần thử cả workload đại diện và workload mở rộng working set. Nếu working set vượt memory budget, cần phân vùng dữ liệu, window mapping, giới hạn concurrency hoặc thay đổi chiến lược lưu trữ.

## 14. Những lỗi thiết kế thường gặp

- **Coi kích thước mapping là RSS:** virtual address space và resident pages là hai khái niệm khác nhau.
- **Cho rằng map nạp toàn bộ file vào RAM:** demand paging thường chỉ nạp trang khi cần.
- **Chỉ nhìn heap:** mapped file, page cache và native memory có thể làm container OOM dù heap thấp.
- **Đóng channel rồi cho rằng mapping đã unmap:** MappedByteBuffer có lifecycle riêng.
- **Giữ MappedByteBuffer trong cache không giới hạn:** mapping và reference có thể tồn tại lâu ngoài dự kiến.
- **Dùng load() trên toàn file lớn:** có thể làm working set và memory pressure tăng đột ngột.
- **Bỏ qua major page fault:** random access có thể tạo tail latency lớn.
- **Dùng PRIVATE nhưng kỳ vọng ghi về file gốc:** copy-on-write không phải chế độ cập nhật file.
- **Dùng force() như transaction:** force không cung cấp atomicity hoặc protocol crash recovery.
- **Truncate file khi process khác còn mapping:** hành vi có thể khác nhau theo nền tảng và gây lỗi nghiêm trọng.
- **Cho rằng mapping luôn zero-copy:** ứng dụng vẫn có thể tạo bản sao ở các tầng tiếp theo.
- **Cộng RSS của các process chia sẻ mapping:** có thể đếm trùng trang vật lý; PSS phù hợp hơn cho phân bổ.
- **Không có ownership và unmap policy:** số mapping, descriptor hoặc vùng resident có thể tăng theo thời gian.

## 15. Checklist vận hành

- [ ] Xác định rõ file, offset, length và MapMode cho từng mapping.
- [ ] Kiểm tra overflow, kích thước file và giới hạn của API.
- [ ] Đo VSZ, RSS/PSS, page fault, I/O và container memory.
- [ ] Xác định working set và locality của workload.
- [ ] Phân biệt cold-cache và warm-cache khi benchmark.
- [ ] Không dùng load() hoặc prefetch toàn file nếu chưa đo memory headroom.
- [ ] Dùng force() khi cần yêu cầu writeback và hiểu giới hạn durability.
- [ ] Có protocol đồng bộ giữa thread/process cùng truy cập mapping.
- [ ] Không truncate/replace file khi mapping còn được sử dụng.
- [ ] Quản lý lifecycle mapping; hiểu rằng đóng channel không unmap MappedByteBuffer.
- [ ] Cân nhắc Arena/MemorySegment trên JDK 22+ khi cần scope cleanup rõ ràng.
- [ ] Giới hạn số mapping đồng thời và cân nhắc windowing cho file lớn.
- [ ] Kiểm chứng bằng soak/burst test và theo dõi OOM/container memory.

## 16. Nguyên tắc áp dụng

- Memory mapping ánh xạ file vào virtual address space; nó không nạp toàn bộ file vào RAM ngay lập tức.
- Working set, page fault, page cache và dirty pages quyết định phần lớn tác động bộ nhớ/I/O thực tế.
- Phân biệt VSZ, RSS, PSS, heap và container memory.
- File-backed pages vẫn có thể góp phần vào memory pressure và OOM của container.
- Chọn READ_ONLY, READ_WRITE hoặc PRIVATE theo semantics dữ liệu và persistence.
- Mapping có lifecycle riêng; đóng FileChannel không đồng nghĩa unmap MappedByteBuffer.
- Dùng Arena/MemorySegment khi phù hợp với JDK hiện đại và cần scope cleanup rõ ràng.
- Thiết kế đồng bộ, writeback và crash recovery riêng; memory mapping không tự cung cấp transaction.
- Benchmark theo pattern truy cập, working set, cache state và concurrency giống production.
- Quản lý mapping bằng ownership, giới hạn số lượng, windowing và telemetry.

Memory-mapped file giúp truy cập dữ liệu file qua vùng nhớ và tận dụng cơ chế paging/page cache của hệ điều hành. Khi hiểu khác biệt giữa virtual mapping, resident pages, page cache và heap, người vận hành có thể dự báo đúng tác động đến RSS/container memory, phát hiện page fault gây latency và thiết kế vòng đời mapping phù hợp với ứng dụng runtime.
