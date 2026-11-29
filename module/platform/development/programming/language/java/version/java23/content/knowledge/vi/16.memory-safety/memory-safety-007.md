# Phạm vi, giới hạn vùng nhớ và vòng đời tài nguyên

Foreign Function & Memory API (FFM API) cung cấp cách làm việc với vùng nhớ ngoài heap và dữ liệu native bằng các kiểu Java có kiểm tra. Thành phần trung tâm là MemorySegment: một đối tượng đại diện cho một vùng nhớ liên tục, có kích thước xác định và một scope quản lý thời gian tồn tại. Arena cấp phát các native segment và quyết định khi nào vùng nhớ được giải phóng, thread nào được phép truy cập.

**FFM API đã là API Java ổn định từ JDK 22 qua JEP 454 và tiếp tục ổn định trong JDK 27.** Không cần bật preview hoặc thêm module incubator để dùng Arena, MemorySegment và MemoryLayout. Bài này tập trung vào ba bảo đảm an toàn cần hiểu riêng: giới hạn không gian (spatial bounds), giới hạn thời gian (temporal bounds) và giới hạn thread (thread confinement). Một thao tác truy cập còn phải thỏa mãn yêu cầu alignment của layout.

## 1. MemorySegment và Arena

MemorySegment biểu diễn một vùng nhớ liên tục. Vùng đó có thể nằm trong Java heap hoặc ngoài heap:

| Loại segment | Vùng nhớ nền | Cách tạo phổ biến | Quản lý vòng đời |
|---|---|---|---|
| Heap segment | Bên trong heap, thường là Java array hoặc Buffer | MemorySegment.ofArray(array), MemorySegment.ofBuffer(buffer) | Java object và scope tự động giữ vùng nhớ nền còn reachable |
| Native segment | Ngoài Java heap | Arena.allocate(...) hoặc SegmentAllocator.allocate(...) | Arena quyết định vòng đời và thời điểm giải phóng |
| Mapped segment | Một vùng file được ánh xạ vào bộ nhớ | FileChannel.map(..., arena) | Arena điều khiển thời gian tồn tại và unmap |

MemorySegment không tự sở hữu một vùng nhớ theo nghĩa có thể tự giải phóng nó. Segment là handle có giới hạn tới vùng nhớ nền. Với native segment, Arena là đối tượng quản lý vòng đời. Nhiều segment có thể cùng thuộc một Arena; đóng Arena sẽ vô hiệu hóa tất cả segment thuộc scope của nó.

Arena cũng triển khai SegmentAllocator. Ngoài allocate theo kích thước byte và alignment, có thể dùng allocate với MemoryLayout hoặc allocateFrom để cấp phát và khởi tạo dữ liệu trong một bước.

## 2. Ba giới hạn an toàn của MemorySegment

Mọi thao tác đọc/ghi qua MemorySegment đều được kiểm tra theo các giới hạn mà segment mang theo.

### Spatial bounds: giới hạn không gian

Mỗi segment có địa chỉ bắt đầu và byteSize. Hai thông tin này xác định khoảng byte mà segment được phép truy cập. Một thao tác không thể đọc hoặc ghi ra ngoài khoảng đó.

Ví dụ, segment dài 16 byte chỉ có thể truy cập một giá trị int 4 byte ở offset 0, 4, 8 hoặc 12 nếu layout yêu cầu alignment 4 byte. Truy cập int ở offset 16 sẽ vượt giới hạn, vì giá trị 4 byte sẽ nằm ngoài segment.

### Temporal bounds: giới hạn thời gian

Mỗi segment gắn với một MemorySegment.Scope. Scope mô hình hóa vòng đời của vùng nhớ nền. Khi scope không còn alive, segment không thể được truy cập, dù biến Java vẫn còn giữ reference tới segment.

Với native segment được cấp phát từ Arena có thể đóng, scope còn alive từ lúc Arena được tạo cho đến khi Arena đóng thành công. Với automatic scope, scope còn alive khi vùng nhớ và các đối tượng quản lý nó còn reachable; GC có thể thu hồi sau đó.

### Thread confinement: giới hạn thread

Một segment chỉ được truy cập từ những thread mà Arena cho phép. Heap segment có thể được truy cập từ mọi thread. Native segment được cấp phát từ confined Arena chỉ truy cập được bởi owner thread; native segment từ shared, automatic hoặc global Arena có thể được truy cập từ nhiều thread.

Thread confinement là quy tắc riêng với lifetime. Một scope còn alive không có nghĩa mọi thread đều được phép truy cập segment đó.

### Alignment: căn chỉnh truy cập

Mỗi ValueLayout quy định kích thước, kiểu Java, byte order và alignment. Offset truy cập phải tạo ra địa chỉ phù hợp với alignment của layout. Ví dụ, ValueLayout.JAVA_INT có alignment 4 byte; offset không phù hợp có thể gây IllegalArgumentException dù vẫn nằm trong byteSize.

## 3. Truy cập theo byte offset và ValueLayout

Các phương thức get và set nhận một ValueLayout cùng offset tính bằng byte:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class SegmentAccessExample {
    public static void main(String[] args) {
        MemoryLayout layout =
                MemoryLayout.sequenceLayout(4, ValueLayout.JAVA_INT);

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment numbers = arena.allocate(layout);

            numbers.set(ValueLayout.JAVA_INT, 0, 10);
            numbers.set(ValueLayout.JAVA_INT, 4, 20);
            numbers.set(ValueLayout.JAVA_INT, 8, 30);
            numbers.set(ValueLayout.JAVA_INT, 12, 40);

            int third = numbers.get(ValueLayout.JAVA_INT, 8);
            System.out.println(third);
        }
    }
}
~~~

Offset 8 có nghĩa là byte thứ 8 tính từ đầu segment, không phải phần tử thứ 8. Vì mỗi int chiếm 4 byte, phần tử thứ ba bắt đầu tại offset 8.

Khi làm việc với mảng đồng nhất, các phương thức theo index dễ đọc hơn:

~~~java
numbers.setAtIndex(ValueLayout.JAVA_INT, 0, 10);
numbers.setAtIndex(ValueLayout.JAVA_INT, 1, 20);
numbers.setAtIndex(ValueLayout.JAVA_INT, 2, 30);

int third = numbers.getAtIndex(ValueLayout.JAVA_INT, 2);
~~~

getAtIndex và setAtIndex quy đổi index thành offset bằng index nhân với byteSize của layout. Index là chỉ số phần tử; offset của get/set là số byte. Không trộn lẫn hai cách tính này.

ValueLayout cũng xác định byte order. Các layout dựng sẵn như JAVA_INT sử dụng native byte order. Khi đọc định dạng file hoặc giao thức có byte order cố định, hãy tạo layout với byte order được quy định, ví dụ ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN), thay vì mặc định giả định định dạng dữ liệu giống thứ tự byte của máy.

## 4. Kiểm tra giới hạn và alignment

Một thao tác truy cập phải thỏa mãn đồng thời:

1. Scope của segment vẫn alive.
2. Thread hiện tại được phép truy cập segment.
3. Offset và kích thước layout nằm hoàn toàn trong byteSize.
4. Địa chỉ đích phù hợp alignment của layout.
5. Với thao tác ghi, segment không ở chế độ read-only.

Các lỗi thường gặp:

| Điều kiện vi phạm | Exception thường gặp |
|---|---|
| Offset hoặc vùng đọc/ghi vượt byteSize | IndexOutOfBoundsException |
| Scope đã bị invalidated hoặc Arena đã đóng | IllegalStateException |
| Thread không có quyền truy cập confined segment | WrongThreadException |
| Offset không phù hợp alignment của layout | IllegalArgumentException |
| Ghi vào read-only segment | IllegalArgumentException |

Ví dụ, với segment 16 byte chứa bốn int:

~~~java
numbers.get(ValueLayout.JAVA_INT, 16); // IndexOutOfBoundsException
numbers.get(ValueLayout.JAVA_INT, 1);  // IllegalArgumentException do alignment
~~~

Dòng đầu bắt đầu ở offset 16 nên không còn đủ 4 byte cho int. Dòng thứ hai nằm trong vùng 16 byte nhưng địa chỉ không thỏa alignment 4 byte của JAVA_INT. Có thể dùng layout có alignment nhỏ hơn khi định dạng nhị phân thực sự quy định dữ liệu không căn chỉnh:

~~~java
var unalignedInt = ValueLayout.JAVA_INT.withByteAlignment(1);
int value = numbers.get(unalignedInt, 1);
~~~

Chỉ hạ alignment khi cấu trúc dữ liệu cho phép. Không dùng layout alignment 1 như cách che giấu một offset hoặc struct layout được tính sai.

## 5. Slice thu hẹp giới hạn vùng nhớ

asSlice tạo một segment mới trỏ vào một phần của cùng vùng nhớ nền. Nó không cấp phát hay sao chép dữ liệu. Segment mới có địa chỉ bắt đầu dịch theo offset và byteSize nhỏ hơn hoặc bằng segment gốc.

~~~java
MemorySegment whole = arena.allocate(64);

// Slice bắt đầu tại byte 16 và dài 12 byte.
MemorySegment record = whole.asSlice(16, 12);

// Chỉ truy cập được 12 byte trong slice này.
record.set(ValueLayout.JAVA_INT, 0, 100);
record.set(ValueLayout.JAVA_INT, 4, 200);
record.set(ValueLayout.JAVA_INT, 8, 300);
~~~

Slice có spatial bounds chặt hơn segment gốc. Truy cập offset 12 bằng một layout 4 byte sẽ vượt giới hạn slice, dù địa chỉ đó có thể vẫn nằm bên trong segment gốc. Đây là cách chia một vùng lớn thành các phần nhỏ để mỗi thành phần chỉ được thao tác trên phần dữ liệu mình sở hữu.

Slice kế thừa temporal bounds và quy tắc thread access của segment nguồn. Khi Arena của segment gốc đóng, mọi slice cũng không còn truy cập được. Tạo slice không kéo dài vòng đời vùng nhớ.

Khi slice theo MemoryLayout, API còn kiểm tra alignment của layout:

~~~java
MemorySegment intField =
        whole.asSlice(16, ValueLayout.JAVA_INT);
int value = intField.get(ValueLayout.JAVA_INT, 0);
~~~

Slice theo layout hữu ích khi đọc struct hoặc trường dữ liệu có kích thước và alignment đã biết. Với cấu trúc phức tạp, nên mô tả toàn bộ bằng MemoryLayout thay vì tự cộng các offset bằng số ma thuật.

## 6. Scope và trạng thái alive

Scope là đối tượng mô hình hóa vòng đời. Có thể truy vấn:

~~~java
boolean alive = segment.scope().isAlive();
~~~

isAlive chỉ cho biết vùng nhớ nền còn hợp lệ theo scope. Nó không thay thế kiểm tra thread access, bounds hoặc alignment. Một segment có thể còn alive nhưng không được truy cập từ thread hiện tại; hoặc thread được phép truy cập nhưng offset yêu cầu lại vượt giới hạn.

Scope của Arena có thể đóng rõ ràng hoặc được quản lý tự động:

- Global scope không bao giờ bị invalidated.
- Automatic scope còn alive khi vùng nhớ liên quan còn reachable và có thể được GC thu hồi sau đó.
- Confined và shared scope được invalidated khi Arena tương ứng đóng thành công.
- Heap segment từ Java array có automatic scope giữ array nền reachable trong khi segment còn reachable.

Scope không phải một bộ đếm tham chiếu do ứng dụng tự tăng/giảm. Hãy để Arena hoặc cơ chế quản lý tương ứng quyết định lifetime; không cố tự mô phỏng vòng đời bằng cách giữ hoặc xóa một biến segment.

## 7. Bốn loại Arena và cách chọn

Arena quyết định thời điểm giải phóng native memory và thread nào có thể truy cập segment. JDK 27 có bốn cách tạo Arena:

| Arena | Lifetime | Đóng tường minh | Thread được truy cập | Trường hợp sử dụng |
|---|---|---|---|---|
| Arena.ofConfined() | Có giới hạn, do ứng dụng quản lý | Có, bởi owner thread | Chỉ owner thread | Mặc định phù hợp cho thao tác đồng bộ trong một thread |
| Arena.ofShared() | Có giới hạn, do ứng dụng quản lý | Có, bởi bất kỳ thread nào | Mọi thread | Dữ liệu native được chia sẻ giữa nhiều thread |
| Arena.ofAuto() | Có giới hạn, GC quản lý | Không; close ném UnsupportedOperationException | Mọi thread | Khi lifetime phụ thuộc reachability và không cần giải phóng đúng thời điểm |
| Arena.global() | Không giới hạn | Không; close ném UnsupportedOperationException | Mọi thread | Dữ liệu native cần sống trong toàn bộ thời gian chạy |

### Confined Arena

Confined Arena có owner thread, thường là thread tạo Arena. Chỉ owner thread được cấp phát, truy cập và đóng Arena. Truy cập segment từ thread khác hoặc đóng Arena từ thread khác sẽ gây WrongThreadException.

Confined Arena thường là lựa chọn mặc định tốt nhất cho một thao tác nghiệp vụ: cấp phát dữ liệu native, gọi thư viện hoặc xử lý dữ liệu, sao chép kết quả về Java, rồi đóng Arena ngay khi hoàn tất.

### Shared Arena

Shared Arena không có owner thread. Mọi thread có thể truy cập segment và bất kỳ thread nào cũng có thể đóng Arena. Cần phối hợp vòng đời để chỉ đóng sau khi mọi công việc đang sử dụng segment đã kết thúc.

Shared Arena bảo đảm quy tắc lifetime và thread access của segment; nó không tự đồng bộ các lần đọc/ghi dữ liệu. Nếu nhiều thread cùng sửa một vùng nhớ, ứng dụng vẫn cần lock, VarHandle với memory ordering phù hợp, atomic operation hoặc chia segment thành các vùng không chồng lấn.

close có thể thất bại với IllegalStateException nếu segment của Arena đang được truy cập đồng thời trong một số trường hợp, chẳng hạn khi được sử dụng bởi downcall method handle. Hãy dừng và join các task đang sử dụng vùng nhớ trước khi đóng Arena.

### Automatic Arena

Automatic Arena cho phép truy cập từ nhiều thread, nhưng thời điểm giải phóng do GC quyết định. Vùng nhớ chỉ đủ điều kiện được thu hồi khi Arena và các segment liên quan không còn reachable. Thời điểm giải phóng không xác định.

Không dùng Arena.ofAuto() nếu ứng dụng cần đóng file mapping hoặc giải phóng native memory ngay tại một mốc cụ thể. Gán segment = null không đồng nghĩa bộ nhớ được giải phóng ngay lập tức.

### Global Arena

Global Arena cho lifetime không giới hạn và truy cập từ mọi thread. Segment được cấp phát từ global Arena không được giải phóng trong suốt thời gian chạy. Gọi close sẽ ném UnsupportedOperationException.

Chỉ dùng global Arena khi lifetime toàn chương trình thực sự phù hợp. Không dùng nó cho buffer tạm thời, request, file mapping hoặc dữ liệu có thể được giải phóng sớm.

## 8. Quản lý tài nguyên bằng try-with-resources

Với tài nguyên native cần vòng đời xác định, hãy ưu tiên Arena.ofConfined() trong try-with-resources:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class NativeBufferExample {
    static byte[] copyResult() {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment nativeBuffer = arena.allocate(4);
            nativeBuffer.set(ValueLayout.JAVA_BYTE, 0, (byte) 10);
            nativeBuffer.set(ValueLayout.JAVA_BYTE, 1, (byte) 20);
            nativeBuffer.set(ValueLayout.JAVA_BYTE, 2, (byte) 30);
            nativeBuffer.set(ValueLayout.JAVA_BYTE, 3, (byte) 40);

            return nativeBuffer.toArray(ValueLayout.JAVA_BYTE);
        }
    }
}
~~~

toArray tạo bản sao trên Java heap. Vì vậy, mảng byte trả về vẫn sử dụng được sau khi Arena đóng. Nếu trả trực tiếp nativeBuffer ra ngoài, caller sẽ nhận một segment có scope sắp bị invalidated khi method kết thúc.

Đừng trả segment thuộc một confined Arena cục bộ nếu caller không sở hữu và kiểm soát Arena đó. Nếu API phải trả segment cho caller, cần xác định rõ ai sở hữu Arena, ai có quyền đóng và lifetime của segment được ràng buộc với object nào.

Khi Arena đóng thành công:

- Scope chuyển sang trạng thái không alive.
- Mọi segment được cấp phát từ Arena đều mất khả năng truy cập.
- Vùng native memory tương ứng được giải phóng.
- Các slice và view kế thừa scope đó cũng mất khả năng truy cập.

Đọc segment sau khi đóng sẽ ném IllegalStateException. close không idempotent: gọi close lần thứ hai trên Arena đã đóng cũng ném IllegalStateException. Dùng try-with-resources giúp tránh quên đóng và bảo đảm đóng khi block kết thúc bình thường hoặc do exception.

## 9. Phân biệt lifetime của segment với lifetime của Java object

Một biến Java giữ reference tới MemorySegment có thể vẫn tồn tại sau khi native memory đã được giải phóng. Reference Java còn sống không có nghĩa vùng nhớ nền còn hợp lệ.

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class LifetimeExample {
    public static void main(String[] args) {
        MemorySegment escaped;

        try (Arena arena = Arena.ofConfined()) {
            escaped = arena.allocate(8);
            escaped.set(ValueLayout.JAVA_LONG, 0, 123L);
            System.out.println(escaped.scope().isAlive()); // true
        }

        System.out.println(escaped.scope().isAlive()); // false

        // escaped.get(ValueLayout.JAVA_LONG, 0);
        // IllegalStateException: scope đã bị invalidated.
    }
}
~~~

Đây là temporal safety: API phát hiện truy cập sau khi lifetime kết thúc và từ chối thao tác. Không dựa vào việc reference còn tồn tại để kết luận native memory chưa bị giải phóng.

## 10. Heap segment không cần Arena đóng tường minh

Không phải MemorySegment nào cũng cần Arena. Ví dụ, ofArray tạo segment trỏ trực tiếp vào vùng nhớ của Java array:

~~~java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class HeapSegmentExample {
    public static void main(String[] args) {
        int[] values = { 10, 20, 30 };
        MemorySegment segment = MemorySegment.ofArray(values);

        segment.setAtIndex(ValueLayout.JAVA_INT, 1, 99);
        System.out.println(values[1]); // 99
    }
}
~~~

Segment và array dùng chung vùng nhớ; ofArray không sao chép dữ liệu. Scope tự động giữ array reachable khi segment còn reachable và segment có thể truy cập từ mọi thread. Không có native resource cần gọi close.

MemorySegment.ofBuffer cũng tạo view trên vùng nhớ nền của Buffer. Nếu Buffer là direct buffer, segment là native segment và scope tự động giữ Buffer reachable. Nếu Buffer được tạo từ một segment bằng asByteBuffer(), segment tạo ngược từ Buffer dùng lại scope ban đầu. Không được giả định mọi segment từ Buffer đều có cùng kiểu vùng nhớ hoặc cùng lifetime.

## 11. Vòng đời của memory-mapped file

JDK hiện hành cho phép FileChannel.map trả về MemorySegment, với lifetime do Arena truyền vào quyết định. Khi Arena đóng, mapped segment được unmap:

~~~java
import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class MappedFileExample {
    static byte firstByte(Path path) throws IOException {
        try (FileChannel channel =
                     FileChannel.open(path, StandardOpenOption.READ);
             Arena arena = Arena.ofConfined()) {

            if (channel.size() == 0) {
                throw new IllegalArgumentException("File is empty");
            }

            MemorySegment mapped = channel.map(
                    FileChannel.MapMode.READ_ONLY,
                    0,
                    channel.size(),
                    arena);

            return mapped.get(ValueLayout.JAVA_BYTE, 0);
        }
    }
}
~~~

FileChannel và Arena là hai tài nguyên riêng, vì vậy quản lý cả hai bằng try-with-resources. Segment được ánh xạ có lifetime của Arena; khi Arena đóng, mapping được giải phóng. Với READ_ONLY, segment không cho phép ghi.

Không để một chương trình khác truncate hoặc thay đổi cấu trúc file trong lúc đang truy cập mapped segment. Nếu backing file bị truncate, một phần mapping có thể trở nên không thể truy cập; thao tác truy cập có thể ném exception không xác định tại thời điểm truy cập hoặc sau đó. Với mapping cần ghi, dùng force() khi cần yêu cầu đẩy cập nhật xuống storage theo hợp đồng của API và hệ điều hành.

## 12. Raw address và reinterpret là vùng rủi ro cao

MemorySegment.ofAddress(long) tạo một native segment có kích thước bằng 0. Nó biểu diễn địa chỉ, nhưng không cung cấp quyền truy cập dữ liệu ở địa chỉ đó. Mọi truy cập trực tiếp đều vượt giới hạn kích thước bằng 0.

Các phương thức reinterpret có thể tạo alias cho cùng địa chỉ nhưng thay đổi kích thước hoặc scope. Đây là restricted methods của Java platform. Nếu khai báo kích thước lớn hơn vùng nhớ thực hoặc gắn lifetime không phù hợp, JVM có thể crash hoặc dữ liệu có thể bị memory corruption. Các kiểm tra bounds thông thường không thể xác minh một con trỏ native tùy ý thật sự trỏ tới bao nhiêu byte.

Chỉ dùng reinterpret khi hợp đồng native xác định chính xác kích thước, alignment, quyền sở hữu và thời gian tồn tại của vùng nhớ. Không dùng nó để bỏ qua IndexOutOfBoundsException, mở rộng tùy tiện một zero-length segment hoặc giữ con trỏ sau khi thư viện native đã giải phóng vùng nhớ.

## 13. Phối hợp lifetime và truy cập đa luồng

Shared Arena cho phép nhiều thread truy cập cùng segment, nhưng ứng dụng phải điều phối dữ liệu và thời điểm đóng:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class SharedArenaExample {
    public static void main(String[] args) throws InterruptedException {
        try (Arena arena = Arena.ofShared()) {
            MemorySegment result = arena.allocate(ValueLayout.JAVA_INT);

            Thread worker = Thread.ofPlatform().start(
                    () -> result.set(ValueLayout.JAVA_INT, 0, 42));

            worker.join();
            int value = result.get(ValueLayout.JAVA_INT, 0);
            System.out.println(value);
        }
    }
}
~~~

Main thread chờ worker kết thúc trước khi đọc và trước khi Arena đóng. Đây là quy tắc vòng đời cần giữ trong chương trình thực tế: mọi task dùng segment phải hoàn tất trước khi chủ sở hữu đóng Arena.

Nếu nhiều thread cùng cập nhật một vùng nhớ, shared Arena không tự tạo atomicity hay happens-before cho dữ liệu. Dùng đồng bộ hóa phù hợp hoặc chia segment thành các slice không chồng lấn. Nếu chỉ một thread cần thao tác với vùng nhớ, confined Arena thường đơn giản hơn và có chi phí kiểm tra thread thấp hơn.

## 14. FFM API hiện hành và các API bộ nhớ cũ

FFM API được hoàn tất trong JDK 22 qua JEP 454. Từ Java 22, các kiểu chính cần dùng là:

- java.lang.foreign.MemorySegment để biểu diễn vùng nhớ.
- java.lang.foreign.Arena để quản lý native memory và lifetime.
- java.lang.foreign.MemorySegment.Scope để truy vấn trạng thái lifetime.
- java.lang.foreign.MemoryLayout và ValueLayout để mô tả kích thước, kiểu, alignment và byte order.
- java.lang.foreign.SegmentAllocator để cấp phát segment từ một allocator hoặc Arena.

Không dùng các ví dụ cũ từ những vòng preview dựa trên MemoryAddress, MemorySession hoặc SegmentScope như thể đó là API hiện hành. Những tên và cách quản lý vòng đời đó thuộc các thiết kế cũ trước JEP 454.

Java 23 cũng đã deprecated for removal các phương thức truy cập bộ nhớ của sun.misc.Unsafe qua JEP 471. Từ JDK 24, lần đầu gọi các phương thức memory-access này phát cảnh báo runtime. Với dữ liệu heap và thao tác truy cập có cấu trúc, ưu tiên VarHandle hoặc API Java tiêu chuẩn; với native memory, ưu tiên FFM API. Không xây dựng cơ chế quản lý vòng đời mới dựa trên Unsafe hoặc tự gọi malloc/free qua raw pointer nếu FFM đáp ứng được nhu cầu.

Với Arena, MemorySegment và MemoryLayout hiện hành, không cần bật --enable-preview. Các restricted methods như reinterpret hoặc một số thao tác liên kết native có thể yêu cầu quyền native access riêng; điều đó không có nghĩa toàn bộ FFM API là preview.

## 15. Checklist thiết kế vùng nhớ an toàn

- Xác định vùng nhớ là heap, native hay memory-mapped trước khi chọn cách quản lý lifetime.
- Với native memory tạm thời, ưu tiên Arena.ofConfined() trong try-with-resources.
- Dùng Arena.ofShared() chỉ khi nhiều thread thật sự cần truy cập cùng segment; phối hợp dừng task trước khi close.
- Không dùng Arena.ofAuto() hoặc Arena.global() nếu cần giải phóng tài nguyên tại thời điểm xác định.
- Kiểm tra byteSize, offset, layout.byteSize và alignment trước khi thiết kế phép truy cập.
- Dùng asSlice để thu hẹp quyền truy cập theo vùng dữ liệu thay vì truyền cả segment lớn cho mọi thành phần.
- Nhớ slice kế thừa scope và thread confinement của segment gốc.
- Không giữ segment ra ngoài lifetime của Arena sở hữu nó; nếu dữ liệu phải tồn tại lâu hơn, sao chép về Java heap hoặc chuyển quyền sở hữu Arena một cách rõ ràng.
- Phân biệt isAlive với isAccessibleBy; một cái kiểm tra lifetime, một cái kiểm tra thread.
- Đồng bộ nội dung nếu nhiều thread cùng đọc/ghi; shared Arena chỉ giải quyết khả năng truy cập và lifetime.
- Tránh raw address và reinterpret trừ khi hợp đồng native xác định chính xác kích thước và lifetime.
- Không dùng các phương thức memory-access của sun.misc.Unsafe đã deprecated for removal từ Java 23.

## Kết luận

MemorySegment cung cấp spatial bounds thông qua địa chỉ và byteSize, temporal bounds thông qua Scope, cùng kiểm tra alignment và thread access cho từng thao tác. Arena quản lý vòng đời native memory: confined phù hợp với một thread và lifetime xác định; shared dành cho truy cập đa luồng có điều phối; automatic giao thời điểm thu hồi cho GC; global giữ vùng nhớ đến hết tiến trình. Với mã hiện đại, hãy chọn Arena có lifetime ngắn nhất đáp ứng được công việc, dùng slice để thu hẹp vùng truy cập và không để segment thoát khỏi scope sở hữu nó.

## Tài liệu tham khảo

- [JEP 454 — Foreign Function & Memory API (Final), JDK 22](https://openjdk.org/jeps/454)
- [JEP 471 — Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal, JDK 23](https://openjdk.org/jeps/471)
- [Java SE 27 API — MemorySegment](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html)
- [Java SE 27 API — MemorySegment.Scope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.Scope.html)
- [Java SE 27 API — Arena](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html)
- [Java SE 27 API — SegmentAllocator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/SegmentAllocator.html)
- [Java SE 27 API — ValueLayout](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html)
- [Java SE 27 API — FileChannel.map with Arena](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/channels/FileChannel.html)
- [Oracle Java 27 Guide — Memory Segments and Arenas](https://docs.oracle.com/en/java/javase/27/core/memory-segments-and-arenas.html)
- [Oracle JDK 27 Migration Guide — Plan for Removal of sun.misc.Unsafe](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html)
