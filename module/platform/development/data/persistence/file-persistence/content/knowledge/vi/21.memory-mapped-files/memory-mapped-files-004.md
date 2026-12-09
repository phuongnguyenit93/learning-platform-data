# Phân biệt thay đổi vùng nhớ và thời điểm dữ liệu được lưu bền

## 1. Vì sao thay đổi qua memory mapping chưa có nghĩa là đã lưu bền?

Memory-mapped file cho phép ứng dụng truy cập nội dung tệp qua vùng nhớ được ánh xạ. Thay vì gọi read/write cho từng đoạn byte, ứng dụng đọc và ghi trực tiếp trên MappedByteBuffer. Hệ điều hành quản lý việc đưa các trang dữ liệu giữa bộ nhớ và tệp.

Cách làm này thuận tiện cho truy cập ngẫu nhiên, chỉ mục lớn và cấu trúc dữ liệu có vị trí cố định. Tuy nhiên, một lệnh put vào MappedByteBuffer chỉ thay đổi nội dung vùng nhớ ánh xạ. Dữ liệu có thể đang nằm trong page cache hoặc cache của hệ điều hành và chưa được ghi bền vững xuống thiết bị.

Cần phân biệt:

- **Memory modification:** ứng dụng đã thay đổi byte qua vùng nhớ ánh xạ.
- **Write-back:** hệ điều hành đang hoặc đã ghi các trang bẩn về tệp.
- **Durability request:** ứng dụng gọi force để yêu cầu đồng bộ thay đổi.
- **Acknowledgement:** ứng dụng xác nhận thao tác thành công với caller sau khi mốc durability đã đạt.

Nếu ứng dụng trả lời thành công ngay sau put, process có thể crash hoặc máy mất điện trước khi dữ liệu được lưu bền vững. Vì vậy, memory mapping không loại bỏ nhu cầu thiết kế commit protocol.

## 2. Mô hình hoạt động của memory-mapped file

Khi gọi FileChannel.map(), JVM yêu cầu hệ điều hành ánh xạ một vùng của tệp vào không gian địa chỉ tiến trình.

~~~text
Ứng dụng Java
     |
     | MappedByteBuffer.get / put
     v
Vùng địa chỉ ảo của process
     |
     v
Các trang bộ nhớ ánh xạ (mapped pages)
     |
     v
Page cache / bộ nhớ đệm của OS
     |
     | write-back / force
     v
Filesystem và thiết bị lưu trữ
~~~

Một số hệ quả:

- Không nhất thiết toàn bộ tệp được nạp vào RAM ngay khi map.
- Trang được truy cập có thể được nạp theo nhu cầu.
- Ghi qua mapping có thể làm trang trở thành dirty page.
- Hệ điều hành có thể write-back các trang theo lịch riêng.
- force() yêu cầu đẩy các thay đổi của vùng mapping xuống storage theo hợp đồng nền tảng.
- Đóng FileChannel không đồng nghĩa mọi mapped buffer đã được unmap hoặc mọi thay đổi đã được force.

Mapping là cơ chế truy cập dữ liệu. Durability vẫn là một thuộc tính cần thiết kế và kiểm chứng riêng.

## 3. Ba chế độ ánh xạ và ý nghĩa lưu trữ

FileChannel cung cấp các chế độ ánh xạ chính:

| MapMode | Đọc | Ghi qua buffer | Thay đổi có ghi vào tệp? |
| --- | --- | --- | --- |
| READ_ONLY | Có | Không | Không |
| READ_WRITE | Có | Có | Có thể được write-back; cần force khi yêu cầu durability |
| PRIVATE | Có | Có | Không ghi thay đổi copy-on-write về tệp nguồn |

READ_ONLY phù hợp cho reader không cần sửa dữ liệu. READ_WRITE dùng khi ứng dụng muốn thay đổi nội dung tệp qua mapping. PRIVATE tạo bản sao copy-on-write cho process; thay đổi chỉ thuộc vùng mapping riêng và không phải cập nhật dữ liệu lưu trữ của tệp.

Không dùng PRIVATE nếu mục tiêu là cập nhật tệp bền vững. Cũng không cho rằng READ_WRITE tự động đồng bộ ngay sau mỗi put.

## 4. Phân biệt visibility, write-back và durability

Ba khái niệm thường bị nhầm:

| Khái niệm | Câu hỏi |
| --- | --- |
| Visibility | Thread hoặc process khác có nhìn thấy thay đổi không? |
| Write-back | Các trang bẩn đã được hệ điều hành ghi về filesystem chưa? |
| Durability | Thay đổi có được bảo đảm tồn tại qua loại sự cố mà hệ thống cam kết chịu được không? |

Một thread khác nhìn thấy giá trị mới không chứng minh dữ liệu đã bền vững. Một trang đã được write-back cũng không nhất thiết có cùng hợp đồng với force thành công trên thiết bị lưu trữ.

Đồng bộ thread cần lock hoặc cơ chế memory-ordering phù hợp. Đồng bộ dữ liệu xuống storage cần force và một hợp đồng durability rõ. Hai việc này giải quyết hai vấn đề khác nhau.

## 5. MappedByteBuffer và force()

MappedByteBuffer cung cấp force() để yêu cầu ghi các thay đổi của vùng mapping xuống thiết bị lưu trữ.

~~~java
mapped.putInt(0, 42); // Thay đổi byte trong vùng mapping.
mapped.force();       // Yêu cầu đồng bộ các thay đổi của mapping.
~~~

force() không phải transaction. Nó không làm một chuỗi nhiều trường trở thành thao tác nguyên tử, không tự kiểm tra checksum và không tự phối hợp nhiều writer.

Với tệp trên thiết bị lưu trữ cục bộ, force() thành công cung cấp bảo đảm ghi các thay đổi của mapping xuống thiết bị theo hợp đồng Java và nền tảng. Với tệp trên thiết bị không cục bộ hoặc provider đặc biệt, mức bảo đảm có thể khác; phải kiểm tra tài liệu provider và thử nghiệm trên môi trường triển khai.

Từ Java 13, MappedByteBuffer có overload force(index, length) để yêu cầu đồng bộ một phạm vi trong buffer. Khi dùng overload này, index và length phải nằm trong capacity của mapping; phạm vi được chọn phải bao phủ toàn bộ byte mà thao tác commit cần bảo vệ.

~~~java
// Có từ Java 13:
mapped.force(recordOffset, recordLength);
~~~

Nếu ứng dụng hỗ trợ JDK cũ hơn, dùng force() cho toàn bộ vùng mapping hoặc cung cấp implementation theo phiên bản runtime. Không gọi overload theo phạm vi rồi giả định các byte nằm ngoài phạm vi cũng đã được đồng bộ.

## 6. force() không biến nhiều lần ghi thành một transaction

Giả sử một record gồm sequence, payload length, payload và checksum. Ứng dụng ghi từng trường:

~~~text
Ghi sequence
    |
    v
Ghi payload length
    |
    v
Ghi payload
    |
    v
Ghi checksum
    |
    v
force()
~~~

Nếu process hoặc máy dừng giữa các bước, tệp có thể chứa record mới chỉ được ghi một phần. force() chỉ đồng bộ trạng thái hiện có tại thời điểm gọi; nó không thể tự khôi phục các trường chưa được ghi.

Ngay cả một putLong hoặc putInt cũng không nên được coi là crash-atomic trên mọi nền tảng và mọi vị trí. Không dựa vào việc một primitive có vẻ được ghi bằng một lệnh CPU để suy ra nó không thể bị torn write khi mất điện.

Cần framing, generation, checksum và commit protocol để xác định record nào hợp lệ sau recovery.

## 7. Chuẩn bị kích thước tệp trước khi map

Mapping có một phạm vi byte cụ thể: offset bắt đầu và size. Thiết kế cần quyết định tệp có kích thước cố định hay có thể mở rộng.

Với FileChannel.map(MapMode.READ_WRITE, position, size), vùng được map phải phù hợp với tệp và giới hạn của API/runtime. Để dễ dự đoán, thường nên mở rộng tệp đến kích thước cần thiết trước khi map.

MappedByteBuffer có capacity kiểu int, vì vậy mapping truyền thống qua FileChannel.map không phù hợp để biểu diễn một vùng lớn hơn Integer.MAX_VALUE byte trong một buffer. Chia dữ liệu thành các vùng/segment nhỏ hơn; với JDK 22 trở lên có thể cân nhắc API map trả về MemorySegment khi cần vùng lớn hơn và vòng đời được quản lý bằng Arena.

Không dùng truncate(size) để mở rộng tệp: truncate chỉ rút ngắn khi size nhỏ hơn kích thước hiện tại; truyền size lớn hơn không có nghĩa là tệp sẽ được mở rộng.

Ví dụ mở rộng tệp bằng cách ghi một byte tại vị trí cuối:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void ensureFileLength(FileChannel channel, long requiredLength)
        throws IOException {

    if (requiredLength <= 0) {
        throw new IllegalArgumentException("requiredLength phải dương");
    }

    long currentLength = channel.size();
    if (currentLength >= requiredLength) {
        return;
    }

    channel.position(requiredLength - 1);
    ByteBuffer lastByte = ByteBuffer.allocate(1);
    lastByte.put((byte) 0).flip();

    int zeroWrites = 0;
    while (lastByte.hasRemaining()) {
        int written = channel.write(lastByte);
        if (written == 0) {
            if (++zeroWrites > 16) {
                throw new IOException("Không thể mở rộng tệp");
            }
            Thread.yield();
        } else {
            zeroWrites = 0;
        }
    }

    channel.force(true);
}
~~~

Khoảng trống giữa EOF cũ và byte cuối được đọc như byte zero theo semantics của tệp. Filesystem có thể biểu diễn vùng này bằng sparse extent. Cần kiểm tra dung lượng, quota và giới hạn filesystem trước khi mở rộng.

## 8. Ví dụ map, sửa và force một vùng dữ liệu

Ví dụ sau dùng vùng cố định 4 KiB và ghi một số nguyên tại offset 0. Mục tiêu là minh họa thứ tự map, put và force:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class MappedValueStore {
    static void writeValue(Path path, int value) throws IOException {
        try (FileChannel channel = FileChannel.open(
                path,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {

            ensureFileLength(channel, 4096);

            MappedByteBuffer mapped = channel.map(
                    FileChannel.MapMode.READ_WRITE,
                    0,
                    4096);

            mapped.order(ByteOrder.BIG_ENDIAN);
            mapped.putInt(0, value);

            // force toàn bộ mapping để tương thích các JDK cũ hơn Java 13.
            mapped.force();
        }
    }

    private static void ensureFileLength(
            FileChannel channel,
            long requiredLength) throws IOException {
        if (requiredLength <= 0) {
            throw new IllegalArgumentException("requiredLength phải dương");
        }
        if (channel.size() >= requiredLength) {
            return;
        }

        channel.position(requiredLength - 1);
        ByteBuffer lastByte = ByteBuffer.allocate(1);
        lastByte.put((byte) 0).flip();
        int zeroWrites = 0;

        while (lastByte.hasRemaining()) {
            int written = channel.write(lastByte);
            if (written == 0) {
                if (++zeroWrites > 16) {
                    throw new IOException("Không thể mở rộng tệp");
                }
                Thread.yield();
            } else {
                zeroWrites = 0;
            }
        }
        channel.force(true);
    }
}
~~~

Trong mã production, cần bổ sung xử lý quota, dung lượng, lỗi I/O và điều phối khóa. Ví dụ giả định thư mục cha đã tồn tại, vùng mapping không bị process khác resize và không có writer khác cập nhật cùng offset.

Đóng FileChannel sau force không phải thao tác unmap tường minh. Mapping có thể còn tồn tại trong bộ nhớ cho đến khi JVM giải phóng nó theo cơ chế runtime.

## 9. Thứ tự force và xác nhận cho caller

Một quy trình ghi có durability contract có thể là:

~~~text
Kiểm tra input và khóa vùng dữ liệu
            |
            v
Ghi payload / record vào mapping
            |
            v
Ghi checksum và commit metadata
            |
            v
MappedByteBuffer.force()
            |
            v
Cập nhật trạng thái commit có thể xác minh
            |
            v
Force phần metadata commit
            |
            v
ACK caller
~~~

Thứ tự chính xác phụ thuộc định dạng và commit protocol. Nếu commit metadata được ghi trong cùng mapping, nó cũng có thể bị torn write. Nếu dùng một file manifest riêng, cần force manifest và publish theo giao thức riêng.

Không ACK chỉ vì put() hoàn tất. ACK phải tuân theo mốc durability mà sản phẩm cam kết.

Nếu force ném exception, trạng thái của thao tác là không chắc chắn. Dừng ghi vào vùng liên quan, scan và xác minh bằng sequence/checksum/commit marker trước khi retry.

## 10. Lập bản đồ trạng thái sau từng điểm gián đoạn

Giả sử writer cập nhật một slot trong file mapped:

| Điểm crash | Byte có thể còn | Diễn giải và recovery |
| --- | --- | --- |
| Trước put | Slot cũ | Dùng generation cũ |
| Sau một phần put | Slot có thể chứa hỗn hợp byte cũ/mới | Kiểm tra checksum và generation |
| Sau khi ghi đủ payload, trước checksum | Payload có thể đã đổi nhưng slot chưa hợp lệ | Không chấp nhận slot |
| Sau checksum, trước force | Slot có thể đọc được nhưng chưa được xác nhận durable | Recovery xác minh; caller chưa được ACK |
| Trong force | Kết quả durability chưa được xác nhận | Quét lại slot và metadata |
| Sau force, trước ACK | Dữ liệu đã được yêu cầu đồng bộ nhưng caller chưa biết kết quả | Dùng request ID/idempotency khi retry |
| Sau ACK | Theo durability contract, dữ liệu phải sống sót qua loại sự cố đã cam kết | Recovery chọn slot hợp lệ mới |

Nếu crash là process crash, các trang dirty có thể vẫn được OS write-back sau đó. Nếu mất điện, thay đổi chưa force có thể mất hoặc chỉ một phần được ghi. Không giả định mọi lần crash đều để lại cùng một trạng thái.

## 11. Thiết kế slot có generation và checksum

Một cách đơn giản để tránh ghi đè bản duy nhất là dùng hai slot hoặc nhiều generation. Mỗi slot có:

- Magic và format version.
- Generation ID tăng dần.
- Payload length.
- Payload.
- Checksum.
- Commit marker hoặc trạng thái hoàn tất theo format.

~~~text
File
+-----------------------------+
| Slot A                      |
| generation = 41             |
| payload + checksum          |
+-----------------------------+
| Slot B                      |
| generation = 42             |
| payload + checksum          |
+-----------------------------+
~~~

Writer ghi slot không hoạt động, force, rồi để reader chọn slot có generation cao nhất mà toàn bộ framing và checksum hợp lệ.

Không cần một con trỏ active duy nhất nếu reader có thể xác minh cả hai slot. Một pointer đơn lẻ cũng có thể bị torn write; nếu dùng pointer, nó cần cơ chế commit và kiểm tra riêng.

Nếu mất điện trước force, slot mới có thể không hợp lệ; slot cũ vẫn còn. Nếu force hoàn tất nhưng ACK bị mất, slot mới có thể được chọn dù caller không nhận phản hồi. Đây là trạng thái kết quả không rõ đối với caller; idempotency key giúp xử lý retry.

## 12. Checksum phát hiện torn write nhưng không sửa được dữ liệu

Checksum giúp phát hiện slot có byte không nhất quán. Nó không khôi phục byte cũ đã bị ghi đè.

Vì vậy, nếu chỉ có một slot và writer cập nhật tại chỗ, checksum mismatch có thể khiến dữ liệu duy nhất không còn dùng được. Hai slot hoặc generation bất biến giúp giữ một bản hợp lệ trong lúc ghi bản mới.

Một slot nên có sequence/generation để phân biệt bản cũ và mới. Khi recovery:

1. Đọc header từng slot.
2. Kiểm tra version và payload length trước cấp phát.
3. Kiểm tra commit marker và checksum.
4. Xác minh generation không trùng hoặc đi lùi ngoài policy.
5. Chọn slot hợp lệ mới nhất.
6. Nếu không có slot hợp lệ, dừng và phục hồi từ log/backup.

Không chọn slot chỉ dựa vào generation cao nếu checksum sai.

## 13. Memory mapping không cung cấp atomic transaction

MappedByteBuffer cho phép truy cập byte thuận tiện nhưng không có transaction bao trùm nhiều trường. Một cập nhật nhiều trường có thể bị gián đoạn giữa chừng.

Các giải pháp:

- Dùng hai slot và generation.
- Ghi append-only record rồi force.
- Dùng write-ahead log trước khi cập nhật mapped index.
- Dùng copy-on-write generation và publish pointer sau cùng.
- Lưu checksum và commit marker để phát hiện trạng thái chưa hoàn chỉnh.

Nếu dữ liệu là chỉ mục có thể dựng lại, có thể chấp nhận rebuild sau crash. Nếu là dữ liệu gốc duy nhất, cần log hoặc bản sao độc lập trước khi sửa tại chỗ.

## 14. Đồng bộ giữa nhiều thread

Các thread trong cùng JVM có thể cùng truy cập một MappedByteBuffer. Nếu hai thread sửa cùng vùng, dữ liệu có thể bị ghi đè hoặc reader quan sát một cấu trúc đang cập nhật.

Cần dùng:

- ReentrantLock hoặc ReadWriteLock cho vùng dữ liệu.
- Một writer duy nhất cho từng partition/region.
- Immutable record hoặc slot generation để reader đọc phiên bản ổn định.
- Quy tắc lock ordering nhất quán khi có nhiều vùng.

Khóa thread bảo vệ memory visibility và loại trừ lẫn nhau trong JVM. Nó không tự force dữ liệu xuống storage.

Không giả định một lời gọi putInt hoặc putLong tự tạo ra transaction nguyên tử cho cấu trúc record. Nếu cần atomic state transition, dùng giao thức dữ liệu có version và checksum.

## 15. Đồng bộ giữa nhiều process

Nhiều process có thể map cùng một tệp. Nếu chúng cùng sửa một offset mà không có giao thức, dữ liệu có thể bị ghi đè hoặc trộn.

Một cách phối hợp là:

- Dùng một lock file ổn định.
- Mỗi process lấy FileLock trước khi sửa vùng dùng chung.
- Trong mỗi JVM, dùng thêm ReentrantLock để điều phối thread.
- Xác định vùng byte mà lock bảo vệ.
- Không xóa hoặc thay thế lock file trong lúc các process có thể mở nó.

FileLock thường là advisory lock và hành vi phụ thuộc nền tảng/filesystem. Tất cả process tham gia phải tuân thủ cùng giao thức. Mapping không tự động khóa dữ liệu khi put/get.

FileLock cũng không phải cơ chế memory-ordering giữa các thread. Dùng lock trong JVM cho thread coordination và FileLock cho process coordination; dùng force cho durability.

## 16. Reader có thể nhìn thấy trạng thái đang cập nhật

Nếu writer sửa record tại chỗ, reader khác có thể đọc đúng lúc payload đã đổi nhưng checksum hoặc generation chưa được cập nhật. Reader có thể thấy trạng thái trung gian.

Có thể tránh bằng một trong các cách:

- Reader lấy shared lock, writer lấy exclusive lock.
- Writer ghi slot mới bất biến rồi publish generation sau khi force.
- Dùng seqlock/version marker với quy tắc đọc lại version trước và sau, nhưng vẫn phải xử lý crash và durability riêng.
- Dùng snapshot view bất biến cho reader.

Nếu dùng version marker, reader cần kiểm tra version không đổi và đang ở trạng thái committed trước khi chấp nhận payload. Version marker cũng phải được bảo vệ bằng checksum hoặc commit protocol; nó không tự giải quyết torn write.

## 17. Không truncate hoặc resize tệp khi mapping còn hoạt động

Một mapping đại diện cho một vùng tệp đã xác định. Truncate hoặc thay đổi kích thước tệp trong khi process khác còn dùng mapping có thể khiến truy cập vào vùng không còn hợp lệ.

Hành vi khi đọc/ghi vùng đã bị truncate phụ thuộc hệ điều hành và filesystem; có thể dẫn tới lỗi truy cập hoặc hành vi không thể dùng như một hợp đồng portable.

Quy tắc an toàn:

1. Lấy khóa độc quyền trên store.
2. Ngừng cấp mapping mới.
3. Chờ reader và writer nhả vùng cũ.
4. Đóng các channel liên quan.
5. Thực hiện resize hoặc thay generation.
6. Force và publish metadata.
7. Tạo mapping mới cho generation mới.
8. Cho phép reader/writer hoạt động trở lại.

Với dữ liệu cần tăng trưởng, segment hoặc generation có kích thước cố định thường dễ quản lý hơn một tệp mapped liên tục bị resize.

## 18. Vòng đời mapping và giới hạn tài nguyên

MappedByteBuffer không có phương thức close/unmap portable trong API truyền thống. Đóng FileChannel không bảo đảm mapping được giải phóng ngay.

Điều này có thể gây:

- Giữ virtual address space lâu hơn dự kiến.
- Giữ file handle hoặc mapping native tùy runtime/OS.
- Khó xóa hoặc thay thế file trên một số nền tảng.
- Tích lũy mapping nếu tạo quá nhiều segment nhỏ.

Cần quản lý số mapping đồng thời, tái sử dụng mapping trong thời gian hợp lý và tránh map/unmap liên tục trong vòng lặp nóng.

Trên JDK mới, có các API mapping dựa trên MemorySegment/Arena với vòng đời rõ hơn. Nếu dùng API đó, cần tuân thủ đúng phiên bản JDK và đóng Arena để kết thúc lifetime. Không trộn semantics của MemorySegment với MappedByteBuffer.

## 19. load() và isLoaded() không phải durability API

MappedByteBuffer có các phương thức load() và isLoaded():

- load() gợi ý nạp các trang của mapping vào bộ nhớ vật lý.
- isLoaded() trả về trạng thái loaded theo cách best-effort.
- Hai phương thức này phục vụ đặc tính truy cập và paging.
- Chúng không thay thế force() và không chứng minh dữ liệu đã bền vững.

Tương tự, gọi get() đọc được giá trị mới chỉ chứng minh process nhìn thấy giá trị đó. Nó không chứng minh giá trị đã tồn tại qua mất điện.

Không dùng isLoaded() làm điều kiện ACK hoặc checkpoint.

## 20. Xử lý lỗi khi force mapping

force() có thể thất bại do lỗi I/O hoặc vấn đề filesystem/thiết bị. Sau lỗi:

1. Không ACK thao tác đang ghi.
2. Đánh dấu vùng hoặc store cần recovery.
3. Ngừng writer khác sửa cùng vùng.
4. Đọc lại slot/record và kiểm tra generation, length, checksum.
5. Xác định phiên bản cũ còn hợp lệ hay không.
6. Nếu có log, replay từ commit point đã xác minh.
7. Nếu không còn bản hợp lệ, phục hồi từ replica/backup.
8. Chỉ mở lại writer sau khi invariant được xác minh.

Không lặp force vô hạn trên cùng trạng thái lỗi. Cần ghi nhận exception, offset, generation và trạng thái store để vận hành xử lý.

## 21. Crash khi cập nhật mapping và khi publish generation

Với thiết kế generation bất biến, quy trình có thể là:

~~~text
Generation 41 đang dùng
        |
        v
Tạo generation 42
        |
        v
Map và ghi generation 42
        |
        v
force mapping
        |
        v
Xác minh checksum
        |
        v
Publish manifest trỏ generation 42
        |
        v
ACK
        |
        v
Giữ generation 41 đến hết reader/rollback window
~~~

| Điểm crash | Trạng thái | Recovery |
| --- | --- | --- |
| Trong lúc ghi generation 42 | Tệp mới có thể dở | Dùng generation 41 |
| Sau force, trước verify | Generation 42 có thể bền nhưng chưa được chấp nhận | Xác minh lại |
| Sau verify, trước manifest | Generation 42 là orphan | Dùng 41; có thể tiếp tục hoặc dọn sau |
| Sau manifest publish | Manifest chọn generation 42 | Xác minh 42 rồi mở |
| Sau publish, trước ACK | Caller không biết kết quả | Retry theo idempotency key |
| Sau ACK | Generation 42 phải tồn tại theo durability contract | Recovery nạp 42 hoặc fallback được định nghĩa |

Nếu tệp generation mới vừa được tạo, cần xem xét durability của directory entry. force mapping bảo vệ nội dung vùng mapping theo khả năng nền tảng; nó không tự cung cấp portable directory fsync.

## 22. Backup và snapshot của mapped file

Không copy một mapped file đang được writer cập nhật rồi giả định bản copy là snapshot nhất quán. Copy có thể đọc một phần trước và một phần sau cập nhật.

Các lựa chọn:

- Tạm khóa writer và tạo bản sao nhất quán.
- Dùng generation bất biến: publish generation mới, rồi backup generation cũ/đã seal.
- Dùng filesystem snapshot nếu nền tảng cung cấp và snapshot bao phủ cả metadata liên quan.
- Dùng WAL/checkpoint để xác định committed offset và tái tạo snapshot.

Sau copy, kiểm tra file size, format version, generation, checksum và sequence. Một backup chỉ được tin khi restore thử nghiệm thành công.

## 23. Hiệu năng và áp lực bộ nhớ

Memory mapping có thể giảm số lần copy giữa heap và kernel buffer, nhưng không bảo đảm nhanh hơn mọi workload.

Cần cân nhắc:

- Truy cập tuần tự hay ngẫu nhiên.
- Working set có lớn hơn RAM không.
- Số mapping đồng thời.
- Page fault và page cache pressure.
- Kích thước vùng map và cách phân đoạn.
- Tần suất force.
- Mức độ tranh chấp giữa reader và writer.
- Hành vi filesystem trên thiết bị mục tiêu.

Force quá thường xuyên có thể làm tăng latency. Force quá thưa có thể làm tăng lượng dữ liệu chưa durable. Chọn batch size và checkpoint cadence dựa trên RPO, throughput và số liệu đo thực tế.

Không map toàn bộ kho dữ liệu chỉ vì API cho phép. Mapping theo segment hoặc vùng làm việc có thể giúp giới hạn tài nguyên và đơn giản hóa recovery.

## 24. Kiểm thử thay đổi vùng nhớ và durability

Một bộ kiểm thử nên phân biệt visibility và durability:

| Tình huống | Điều cần xác minh |
| --- | --- |
| put rồi get cùng buffer | Process đọc được thay đổi |
| Hai thread cùng sửa offset | Lock ngăn lost update |
| Hai process cùng sửa vùng | FileLock protocol được tuân thủ |
| READ_ONLY ghi dữ liệu | Bị từ chối |
| PRIVATE sửa dữ liệu | Tệp nguồn không bị cập nhật |
| READ_WRITE put rồi force | Nội dung được yêu cầu đồng bộ |
| Crash trước force | Recovery không giả định dữ liệu đã commit |
| Crash sau force, trước ACK | Retry không tạo duplicate nghiệp vụ |
| Torn slot write | Checksum/generation phát hiện |
| Force chỉ một range | Các byte ngoài range không được giả định đã force |
| Truncate khi mapping đang dùng | Quy trình khóa ngăn resize nguy hiểm |
| Map nhiều segment | Số mapping và tài nguyên được giới hạn |
| Copy trong lúc writer chạy | Backup protocol tạo snapshot nhất quán |
| Power-loss test | Kiểm tra trên filesystem/thiết bị thực tế |

Kill process chỉ kiểm tra process crash. Muốn kiểm tra power-loss durability cần reset VM hoặc thiết bị và xác minh trên filesystem, controller cache và cấu hình lưu trữ mục tiêu.

## 25. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Cho rằng put() đồng nghĩa durable | ACK trước khi dữ liệu được force | Force theo commit policy trước ACK |
| Dùng MapMode.PRIVATE để lưu dữ liệu | Thay đổi không ghi về tệp nguồn | Dùng READ_WRITE khi cần cập nhật tệp |
| Xem force() là transaction | Record nhiều trường có thể dở dang | Framing, checksum và generation |
| Xem force() là atomic write | Primitive hoặc record có thể torn | Hai slot/WAL/copy-on-write |
| Chỉ kiểm tra bằng get() | Nhầm visibility với durability | Kiểm tra force và recovery |
| Đóng channel rồi nghĩ mapping đã unmap | Mapping vẫn giữ tài nguyên | Quản lý vòng đời và số mapping |
| Truncate khi process khác còn map | Reader có thể truy cập vùng không hợp lệ | Lock và generation mới |
| Dùng FileLock thay lock thread | Thread cùng JVM vẫn có thể tranh chấp | Kết hợp ReentrantLock |
| Dùng isLoaded() làm bằng chứng lưu bền | Điều kiện sai | Dùng force |
| Map tệp lớn hơn giới hạn API | Map thất bại hoặc thiết kế không tương thích | Chia vùng; cân nhắc MemorySegment trên JDK 22+ |
| Copy mapped file đang ghi | Backup không nhất quán | Lock, immutable generation hoặc filesystem snapshot |
| Bỏ qua lỗi force | Không biết commit đã bền hay chưa | Dừng writer và recovery |

## 26. Checklist trước khi đưa memory mapping vào ứng dụng

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Chế độ map có đúng không? | READ_ONLY, READ_WRITE hoặc PRIVATE được chọn có chủ đích |
| Kích thước file/region có được quản lý không? | Không dựa vào truncate để mở rộng |
| Có giới hạn kích thước mapping không? | Phù hợp JDK và API đang dùng |
| Mốc force nằm ở đâu? | Trước ACK theo durability contract |
| Có phân biệt visibility và durability không? | Lock và force có trách nhiệm riêng |
| Record có framing/checksum không? | Recovery phát hiện partial/torn write |
| Có generation hoặc WAL không? | Giữ được bản hợp lệ trước khi cập nhật |
| Có nhiều writer không? | Single writer hoặc lock protocol |
| Reader có thấy trạng thái trung gian không? | Có snapshot/lock/version validation |
| Có resize/truncate mapping đang hoạt động không? | Có quy trình dừng và remap |
| Mapping được giải phóng thế nào? | Có giới hạn lifetime và số lượng |
| Backup có nhất quán không? | Generation/lock/snapshot protocol |
| Đã test force failure và crash chưa? | Có fault injection |
| Đã test power loss chưa? | Đúng filesystem và thiết bị mục tiêu |

Memory mapping thay đổi cách ứng dụng truy cập byte của tệp, nhưng không làm thay đổi nguyên tắc durability. put() cập nhật vùng nhớ ánh xạ; force() yêu cầu đồng bộ thay đổi; commit protocol xác định record/generation nào hợp lệ; lock điều phối thread và process. Khi tách rõ visibility, write-back, atomicity và durability, ứng dụng có thể tận dụng truy cập ngẫu nhiên của MappedByteBuffer mà vẫn phục hồi được sau crash và mất điện theo hợp đồng đã thiết kế.
