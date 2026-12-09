# Lựa chọn chế độ chỉ đọc, đọc ghi và ánh xạ riêng

Memory-mapped file cho phép chương trình ánh xạ một vùng của tệp vào không gian địa chỉ bộ nhớ. Thay vì gọi read/write cho từng lần truy cập, ứng dụng đọc hoặc sửa byte qua buffer được ánh xạ; hệ điều hành quản lý việc đưa các trang dữ liệu vào bộ nhớ và đồng bộ thay đổi theo cơ chế của nền tảng.

Java cung cấp ba chế độ ánh xạ chính qua FileChannel.MapMode: READ_ONLY, READ_WRITE và PRIVATE. Chọn sai chế độ có thể khiến chương trình ghi nhầm xuống tệp, không lưu được thay đổi mong muốn hoặc tạo giả định sai về tính nhất quán khi nhiều reader/writer cùng hoạt động.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, memory mapping là một cách truy cập dữ liệu theo vị trí bên cạnh FileChannel read/write thông thường. Cần chọn mode theo mục đích lưu trữ, phối hợp khóa và version, kiểm soát vùng ánh xạ, hiểu durability của force() và quản lý vòng đời mapping.

## 1. Memory mapping hoạt động như thế nào?

Khi ánh xạ một vùng tệp, chương trình yêu cầu hệ điều hành liên kết một vùng địa chỉ ảo với nội dung tệp. Các trang có thể được nạp khi chương trình truy cập chúng; việc ánh xạ không có nghĩa toàn bộ tệp lập tức được đọc vào heap Java hoặc nằm thường trực trong RAM.

~~~text
Java application
      |
      | FileChannel.map(mode, position, size)
      v
MappedByteBuffer
      |
      v
Virtual memory mapping
      |
      v
Operating system page cache
      |
      v
File on storage
~~~

Các thao tác get/put trên MappedByteBuffer truy cập vùng đã ánh xạ. Hệ điều hành quản lý page fault, cache và việc ghi các trang thay đổi xuống storage. Điều này có thể hữu ích cho truy cập ngẫu nhiên, index lớn hoặc cấu trúc dữ liệu có offset ổn định.

Memory mapping không tự tạo transaction, record lock, checksum, schema validation hay cơ chế commit. Những thuộc tính đó vẫn phải do định dạng dữ liệu và giao thức của ứng dụng đảm nhiệm.

## 2. Ba chế độ ánh xạ

| Mode | Đọc từ tệp | Ghi qua buffer | Thay đổi có ghi xuống tệp? | Mục đích |
|---|---|---|---|---|
| READ_ONLY | Có | Không | Không | Đọc dữ liệu, bảo vệ nội dung khỏi thao tác put của ứng dụng |
| READ_WRITE | Có | Có | Có thể được ghi xuống tệp; dùng force() để yêu cầu đồng bộ | Cập nhật trực tiếp vùng dữ liệu dùng chung |
| PRIVATE | Có | Có | Không; thay đổi qua mapping là copy-on-write riêng | Thử nghiệm hoặc sửa bản nhìn cục bộ mà không ghi lại tệp nguồn |

Mode được chọn khi tạo mapping. Không thể biến một mapping READ_ONLY thành READ_WRITE bằng cách đổi ByteBuffer hoặc thay đổi quyền của channel.

PRIVATE không phải là một tệp riêng, cũng không phải cơ chế bảo mật. Nó tạo hiệu ứng copy-on-write cho các trang được sửa qua mapping; dữ liệu nguồn không nhận các thay đổi đó. Các thay đổi từ process khác đối với tệp nguồn có thể được nhìn thấy hoặc không, tùy nền tảng và thời điểm; không dựa vào đó để đồng bộ dữ liệu.

## 3. READ_ONLY: ánh xạ chỉ đọc

READ_ONLY phù hợp khi ứng dụng cần tra cứu dữ liệu mà không có quyền sửa nội dung qua mapping. Ví dụ:

- Đọc bảng tra cứu hoặc dictionary được tạo trước.
- Đọc segment bất biến sau khi writer đã seal.
- Đọc index snapshot theo generation.
- Phân tích file lớn theo offset mà không tạo bản sao byte lớn trong heap.
- Cho nhiều reader cùng truy cập dữ liệu bất biến.

Channel phải được mở để đọc. MappedByteBuffer ở mode này là read-only; thao tác ghi như put hoặc putInt sẽ ném ReadOnlyBufferException.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static long readLongAt(Path path, long offset) throws IOException {
    try (FileChannel channel =
                 FileChannel.open(path, StandardOpenOption.READ)) {
        long fileSize = channel.size();
        long end = Math.addExact(offset, Long.BYTES);
        if (offset < 0 || end > fileSize) {
            throw new IOException("Vùng đọc nằm ngoài kích thước tệp");
        }

        MappedByteBuffer mapped = channel.map(
                FileChannel.MapMode.READ_ONLY,
                offset,
                Long.BYTES);
        mapped.order(ByteOrder.BIG_ENDIAN);
        return mapped.getLong();
    }
}
~~~

Ví dụ chỉ ánh xạ đúng 8 byte cần đọc. Với nhiều lần đọc gần nhau, có thể ánh xạ một window lớn hơn để giảm số lần map; khi đó phải tự kiểm tra offset tương đối và giới hạn của window.

Đóng FileChannel không làm MappedByteBuffer mất hiệu lực ngay. Mapping có vòng đời riêng và tiếp tục tồn tại cho đến khi buffer cùng mapping được giải phóng theo cơ chế runtime. Vì vậy không dùng việc đóng channel như một cách unmap tức thời.

## 4. READ_WRITE: ánh xạ đọc ghi dùng chung

READ_WRITE cho phép ứng dụng đọc và sửa byte trong vùng ánh xạ. Các thay đổi được thực hiện qua buffer có thể được truyền xuống tệp; gọi MappedByteBuffer.force() để yêu cầu ghi các thay đổi của mapping xuống storage theo hợp đồng API và khả năng của nền tảng.

Mode này phù hợp khi:

- Cần cập nhật một cấu trúc fixed-layout tại offset đã biết.
- Có giao thức khóa bảo vệ các vùng dữ liệu được sửa.
- Ứng dụng quản lý version, checksum và trạng thái commit.
- Có thể kiểm soát reader để không đọc trạng thái đang cập nhật dở.

Channel cần được mở cả READ và WRITE. Ví dụ sau cập nhật một long trong vùng đã tồn tại:

~~~java
import java.io.IOException;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeLongAt(
        Path path,
        long offset,
        long value) throws IOException {

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {

        long end = Math.addExact(offset, Long.BYTES);
        if (offset < 0 || end > channel.size()) {
            throw new IOException("Vùng ghi phải nằm trong tệp hiện có");
        }

        MappedByteBuffer mapped = channel.map(
                FileChannel.MapMode.READ_WRITE,
                offset,
                Long.BYTES);
        mapped.order(ByteOrder.BIG_ENDIAN);
        mapped.putLong(value);
        mapped.force();
    }
}
~~~

Ví dụ này giả định vùng 8 byte đã được cấp phát và không có reader/writer khác truy cập xung đột. Nó chưa phải một transaction: nếu process dừng giữa thao tác cập nhật cấu trúc nhiều trường, tệp có thể chứa trạng thái dở dang.

## 5. PRIVATE: ánh xạ riêng copy-on-write

PRIVATE cho phép đọc nội dung ban đầu của tệp và sửa buffer theo cách copy-on-write. Những byte được ghi qua mapping riêng không được truyền trở lại tệp nguồn và không phải thay đổi dùng chung cho process khác.

Mode này hữu ích cho:

- Thử sửa cấu trúc nhị phân trong một phiên phân tích.
- Tạo một view làm việc có thể thay đổi mà không ghi lại file gốc.
- Chạy thuật toán trên dữ liệu map mà muốn bỏ toàn bộ thay đổi khi kết thúc.
- Thử nghiệm parser hoặc transformation trên file mẫu.

Channel chỉ cần mở để đọc. Ví dụ:

~~~java
import java.io.IOException;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static int previewPrivateEdit(Path path, long offset)
        throws IOException {
    try (FileChannel channel =
                 FileChannel.open(path, StandardOpenOption.READ)) {
        long end = Math.addExact(offset, Integer.BYTES);
        if (offset < 0 || end > channel.size()) {
            throw new IOException("Vùng ánh xạ nằm ngoài tệp");
        }

        MappedByteBuffer mapped = channel.map(
                FileChannel.MapMode.PRIVATE,
                offset,
                Integer.BYTES);
        mapped.order(ByteOrder.BIG_ENDIAN);

        int original = mapped.getInt();
        mapped.putInt(original + 1);
        return mapped.getInt();
    }
}
~~~

Giá trị trả về phản ánh thay đổi trong mapping riêng. Tệp nguồn không được cập nhật bởi putInt này. Không gọi force() với kỳ vọng ghi thay đổi PRIVATE xuống tệp; mode này được thiết kế để thay đổi không được truyền về file.

## 6. Chọn mode theo mục tiêu

| Nhu cầu | Mode thường phù hợp | Lý do |
|---|---|---|
| Đọc segment bất biến | READ_ONLY | Không cho code vô tình sửa byte qua buffer |
| Cập nhật trực tiếp một vùng file | READ_WRITE | Thay đổi mapping có thể được ghi xuống file |
| Thử thay đổi mà giữ nguyên file gốc | PRIVATE | Copy-on-write, không ghi lại file nguồn |
| Đọc và xử lý tuần tự một lần | FileChannel read hoặc stream có thể phù hợp hơn | Không cần giữ mapping và quản lý lifetime |
| Ghi record append có framing | FileChannel write thường phù hợp hơn | Cần kiểm soát append, partial write, force và commit |
| Thay thế toàn bộ snapshot | Temp file + force + atomic publish | Dễ xác định ranh giới commit hơn sửa mapping tại chỗ |

Không chọn memory mapping chỉ vì nghĩ nó luôn nhanh hơn read/write. Kết quả phụ thuộc kích thước file, pattern truy cập, page fault, filesystem, số reader, bộ nhớ và thiết bị lưu trữ. Hãy đo workload thực tế.

## 7. Quyền mở channel phải khớp với mode

Các mode yêu cầu quyền channel khác nhau:

| Map mode | Quyền channel tối thiểu |
|---|---|
| READ_ONLY | READ |
| PRIVATE | READ |
| READ_WRITE | READ và WRITE |

Nếu mở channel thiếu quyền, map có thể thất bại với NonReadableChannelException hoặc NonWritableChannelException. Quyền filesystem của process cũng phải cho phép thao tác tương ứng.

Không mở WRITE chỉ để đọc file bằng READ_ONLY. Quyền tối thiểu giúp phát hiện lỗi thiết kế sớm và giảm nguy cơ ghi ngoài ý muốn.

## 8. Kiểm tra position, size và giới hạn vùng ánh xạ

FileChannel.map nhận position và size kiểu long, nhưng MappedByteBuffer thuộc họ ByteBuffer có capacity và index kiểu int. Mapping truyền thống bằng MappedByteBuffer vì vậy phù hợp với từng vùng có kích thước không vượt giới hạn ByteBuffer, thay vì ánh xạ một file tùy ý lớn hơn giới hạn đó thành một buffer duy nhất.

Trước khi map:

1. Xác nhận position không âm.
2. Xác nhận size dương hoặc xử lý riêng file rỗng.
3. Dùng phép cộng có kiểm tra overflow cho position + size.
4. Kiểm tra vùng nằm trong kích thước tệp khi thao tác cần vùng hiện có.
5. Giới hạn size theo ngân sách bộ nhớ và thiết kế window.
6. Xác minh record/region không vượt qua boundary đã cấp phát.

Ví dụ helper kiểm tra vùng:

~~~java
static long checkedEnd(long position, long size) throws IOException {
    if (position < 0 || size <= 0) {
        throw new IOException("Position/size không hợp lệ");
    }
    try {
        return Math.addExact(position, size);
    } catch (ArithmeticException exception) {
        throw new IOException("Position + size bị overflow", exception);
    }
}
~~~

Nếu file rỗng, không cố map một vùng có size 0 rồi giả định mọi provider xử lý giống nhau. Xử lý riêng bằng logic không map hoặc tạo file có layout hợp lệ trước.

Với READ_WRITE, yêu cầu ánh xạ vùng vượt EOF có thể làm tệp được mở rộng theo semantics của API/provider. Nếu cần cấp phát dung lượng, hãy thực hiện bước mở rộng tệp riêng dưới writer lock, xác minh kích thước mới và force theo durability policy trước khi map. Không để một offset hoặc length sai vô tình làm tệp tăng kích thước.

## 9. Ánh xạ file lớn theo window

Với file lớn, ánh xạ từng window có thể giữ mức sử dụng address space và buffer trong giới hạn:

~~~text
Large file
0                    1 GiB                 2 GiB
|---------------------|---------------------|
       Window 0              Window 1
       map/read              map/read
~~~

Khi đọc record ở offset bất kỳ:

1. Tính windowStart theo kích thước window.
2. Tính offset tương đối bên trong window.
3. Xác nhận record không vượt window; nếu vượt, dùng window lớn hơn hoặc đọc qua FileChannel.
4. Map vùng window.
5. Đọc record và xác minh length/checksum.
6. Chuyển sang window kế tiếp theo quy tắc lifetime đã chọn.

Không giữ hàng nghìn mapping cùng lúc nếu không có lý do. Mỗi mapping tiêu thụ tài nguyên hệ điều hành và có thể giữ file handle/page mapping lâu hơn dự kiến.

Từ Java 22, FileChannel có overload map nhận Arena và trả về MemorySegment. API Foreign Function & Memory này cho phép quản lý lifetime vùng ánh xạ thông qua Arena, hữu ích khi cần đóng mapping xác định. Nó có mô hình truy cập khác MappedByteBuffer; hãy kiểm tra tài liệu JDK mục tiêu và không trộn ví dụ MemorySegment vào code chạy trên JDK cũ.

## 10. READ_WRITE không đồng nghĩa ghi bền vững ngay lập tức

Khi gọi put trên READ_WRITE mapping, dữ liệu được sửa trong vùng mapping và hệ điều hành quản lý việc ghi lại. Thời điểm thay đổi đến thiết bị lưu trữ không nhất thiết trùng với thời điểm put trả về.

MappedByteBuffer.force() yêu cầu ghi các thay đổi của mapping xuống storage. Với mapping trên thiết bị lưu trữ local, API đưa ra bảo đảm ghi theo hợp đồng của nền tảng; với storage từ xa, bảo đảm có thể yếu hơn. Không suy ra rằng mọi filesystem, controller và thiết bị đều có cùng hành vi mất điện.

Phân biệt:

- put(): thay đổi byte qua mapping.
- force(): yêu cầu đồng bộ các thay đổi của vùng mapping.
- FileChannel.force(): yêu cầu đồng bộ thay đổi được thực hiện qua channel.
- Directory sync: xử lý durability của entry tên tệp sau create/rename/delete; force trên mapping không tự giải quyết việc này.

Nếu ứng dụng cần xác nhận transaction đã commit, force mapping chỉ là một bước trong protocol. Cần commit marker, sequence, checksum hoặc journal để xác định record nào hợp lệ sau crash.

## 11. READ_ONLY và dữ liệu bị thay đổi từ process khác

READ_ONLY ngăn ứng dụng ghi qua buffer của nó, nhưng không đảm bảo file bất biến trước mọi process. Một process khác có thể cập nhật file qua mapping READ_WRITE, FileChannel hoặc thao tác filesystem.

Việc thay đổi bên ngoài có được nhìn thấy trong mapping hiện tại và nhìn thấy vào thời điểm nào phụ thuộc hệ điều hành và filesystem. Không coi READ_ONLY là snapshot nhất quán của toàn bộ file.

Nếu reader cần một view ổn định:

- Dùng segment bất biến sau khi seal.
- Dùng generation snapshot và manifest pointer.
- Giữ lock hoặc lease theo protocol khi đọc dữ liệu có thể bị thay đổi.
- Đọc và kiểm tra generation/version trước và sau vùng đọc nếu thiết kế cho phép.
- Dùng checksum hoặc version marker để phát hiện record thay đổi giữa chừng.

## 12. PRIVATE không phải snapshot transaction

PRIVATE giữ các thay đổi do chính mapping tạo ra ở dạng copy-on-write, nhưng không đóng băng mọi thay đổi bên ngoài vào file. Nếu process khác sửa file nguồn, nội dung chưa được copy-on-write trong mapping có thể chịu semantics phụ thuộc nền tảng.

Do đó:

- PRIVATE không thay thế snapshot filesystem.
- PRIVATE không tạo transaction rollback cho file nguồn.
- PRIVATE không bảo đảm một view nhất quán nếu file nguồn đang bị sửa đồng thời.
- PRIVATE không phải cơ chế che giấu dữ liệu khỏi process khác.

Nếu cần snapshot nhất quán, hãy tạo generation bất biến hoặc dùng snapshot/copy protocol có commit rõ ràng.

## 13. Tránh truncate hoặc thay thế file khi còn mapping

Một mapping có thể tồn tại lâu hơn FileChannel đã tạo nó. Vì vậy đóng channel không có nghĩa mapping đã biến mất.

Không truncate, tái sử dụng offset hoặc thay thế file trong khi mapping còn có thể được truy cập. Khi tệp bị truncate bên dưới một mapping đang tồn tại, hành vi truy cập vùng bị cắt không được bảo đảm đồng nhất giữa nền tảng; có thể phát sinh lỗi truy cập bộ nhớ hoặc hành vi không mong muốn.

Một số hệ điều hành cũng hạn chế xóa/rename file đang được map hoặc đang mở. Không dựa vào việc một nền tảng cho phép unlink để kết luận mọi nền tảng đều cho phép.

Quy trình an toàn thường là:

1. Ngừng cấp mapping mới cho generation cũ.
2. Chờ reader lease/reference của generation cũ được giải phóng.
3. Bảo đảm không còn code truy cập MappedByteBuffer.
4. Chỉ sau đó mới truncate, thay thế hoặc xóa file theo GC protocol.

## 14. Vòng đời mapping và giải phóng tài nguyên

MappedByteBuffer không có API unmap khả chuyển, công khai để đóng mapping ngay. Mapping thường được giải phóng khi buffer và các view liên quan không còn reachable và runtime thu hồi chúng. Vì vậy:

- Giữ reference tới buffer chỉ trong phạm vi cần thiết.
- Không lưu MappedByteBuffer vô hạn trong cache.
- Không tạo mapping mới liên tục mà không theo dõi số mapping.
- Không giả định channel.close() giải phóng mapping.
- Thiết kế window và generation để không cần xóa file ngay sau khi close channel.

Duplicate, slice hoặc view khác có thể vẫn giữ vùng mapping sống. Trước khi thiết kế cơ chế cleanup, cần hiểu object nào còn giữ reference.

Nếu cần vòng đời deterministic, cân nhắc API MemorySegment với Arena trên JDK 22 trở lên. Đóng Arena kết thúc lifetime của segment được cấp từ arena đó; truy cập segment sau khi arena đóng sẽ thất bại theo API. Đây là lựa chọn khác với MappedByteBuffer và cần chọn theo baseline JDK của ứng dụng.

## 15. Đồng bộ nhiều thread và process

Memory mapping không tự cung cấp khóa. ByteBuffer và MappedByteBuffer không an toàn cho việc nhiều thread cùng sửa cùng vùng mà không có coordination.

Nếu hai thread cùng cập nhật một record:

- Một thread có thể ghi nửa đầu, thread kia ghi nửa sau.
- Reader có thể quan sát kết hợp byte từ hai trạng thái.
- Counter hoặc length có thể được cập nhật trước payload.
- Checksum có thể khớp một trạng thái khác với trạng thái reader đang hiểu.

Các lựa chọn phối hợp:

- Khóa trong JVM cho thread cùng process.
- FileLock hoặc lock protocol riêng cho process khác.
- Partition lock theo vùng/record.
- Immutable record + pointer/version publication.
- Sequence lock hoặc atomic protocol được thiết kế rõ ràng, có memory ordering phù hợp.

FileLock là khóa advisory trên nhiều nền tảng và chỉ có tác dụng khi các process cùng tuân theo protocol. Nó không biến nhiều thao tác put thành transaction và không tự đồng bộ các thay đổi mapping.

## 16. Không cập nhật record nhiều trường theo kiểu tùy tiện

Giả sử record có:

~~~text
version : 8 bytes
balance : 8 bytes
flags   : 4 bytes
checksum: 4 bytes
~~~

Nếu writer cập nhật balance rồi checksum rồi version, reader có thể quan sát trạng thái trung gian. Thứ tự ghi byte và force không đảm bảo record nhiều trường được công bố nguyên tử.

Một giao thức có thể dùng hai slot:

1. Chọn slot không active.
2. Ghi payload mới và checksum vào slot đó.
3. Force vùng dữ liệu.
4. Ghi commit marker hoặc active generation theo protocol.
5. Force marker.
6. Reader chỉ dùng slot có marker/version/checksum hợp lệ.

Một lựa chọn khác là append record mới vào log rồi cập nhật index/pointer sau commit. Dù dùng cách nào, phải định nghĩa crash matrix và xử lý trường hợp marker bị ghi dở.

## 17. FileLock và map mode là hai khái niệm khác nhau

Map mode xác định cách buffer ánh xạ tương tác với file. FileLock xác định quyền phối hợp giữa các process tuân theo giao thức khóa. Hai thứ không thay thế nhau:

| Cơ chế | Giải quyết |
|---|---|
| READ_ONLY | Ngăn ghi qua buffer mapping này |
| READ_WRITE | Cho phép sửa mapping dùng chung |
| PRIVATE | Copy-on-write, không ghi thay đổi mapping về file |
| FileLock | Điều phối truy cập giữa process theo vùng khóa và semantics provider |
| ReentrantLock | Điều phối thread trong cùng JVM |
| Version/checksum/commit marker | Phát hiện và công bố trạng thái record hợp lệ |

READ_ONLY không ngăn process khác ghi file. READ_WRITE không tự khóa writer khác. PRIVATE không ngăn process khác thay đổi file nguồn.

## 18. Kiểm tra record trong vùng ánh xạ

Khi ánh xạ một segment chứa nhiều record, mỗi record vẫn cần framing:

~~~text
recordLength | sequence | schemaVersion | payload | checksum
~~~

Reader phải kiểm tra:

- Offset nằm trong vùng map.
- Header đủ byte.
- Length không âm và không vượt giới hạn.
- Offset + header + payload + checksum không overflow.
- Record không vượt capacity của window.
- Checksum và sequence hợp lệ.
- Schema version được hỗ trợ.

Không tin length từ file để cấp phát buffer tùy ý. Kiểm tra giới hạn trước khi tạo slice hoặc đọc payload. Nếu record vượt window, dùng window phù hợp hoặc đọc qua FileChannel.

## 19. Ví dụ đọc nhiều record trong một mapping

Ví dụ sau dùng framing đơn giản gồm length 4 byte và payload; code minh họa kiểm tra boundary, chưa bao gồm checksum/schema:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;

static byte[] readPayload(MappedByteBuffer mapped, int offset)
        throws IOException {
    if (offset < 0 || offset > mapped.limit() - Integer.BYTES) {
        throw new IOException("Không đủ byte cho record header");
    }

    ByteBuffer view = mapped.asReadOnlyBuffer();
    view.order(ByteOrder.BIG_ENDIAN);
    view.position(offset);

    int length = view.getInt();
    if (length < 0 || length > 1_048_576) {
        throw new IOException("Record length vượt giới hạn");
    }
    if (length > view.remaining()) {
        throw new IOException("Payload vượt vùng ánh xạ");
    }

    byte[] payload = new byte[length];
    view.get(payload);
    return payload;
}
~~~

Hàm dùng read-only view để tránh thay đổi vị trí của buffer gốc. Trong ứng dụng thật, cần tính thêm checksum/header và tránh copy payload nếu workload cần zero-copy; nhưng zero-copy cũng kéo dài lifetime của mapping và view.

## 20. Khi nào nên dùng FileChannel thay memory mapping?

Memory mapping thường phù hợp với truy cập ngẫu nhiên lặp lại vào dữ liệu có layout ổn định. FileChannel hoặc stream có thể phù hợp hơn khi:

- Dữ liệu được đọc tuần tự một lần.
- Record nhỏ và cần xử lý rồi bỏ ngay.
- File thường xuyên được append hoặc rotate.
- Cần kiểm soát rõ partial read/write và backpressure.
- Muốn đóng tài nguyên theo cách xác định.
- Kích thước file nhỏ, mapping không đem lại lợi ích đo được.
- Môi trường triển khai có hạn chế về address space hoặc mapping count.

Đừng biến toàn bộ kho thành memory-mapped chỉ để tránh một vài lời gọi read. Hãy benchmark trên file size, access pattern, concurrency và storage thật.

## 21. Durability và crash recovery

MappedByteBuffer.force() có thể được dùng để yêu cầu đồng bộ thay đổi của mapping, nhưng không phải transaction commit. Một ứng dụng cần xác định:

- Những byte nào được ghi trước.
- Khi nào checksum được tính và ghi.
- Commit marker hoặc sequence nào xác định record hợp lệ.
- Force được gọi trên vùng nào và ở thời điểm nào.
- Metadata/manifest nào cần cập nhật.
- Directory entry có cần sync theo platform không.
- Recovery xử lý record bị ghi dở ra sao.

Nếu crash trong lúc sửa record tại chỗ, checksum có thể sai. Recovery cần dừng hoặc quarantine record theo framing; không tự giả định giá trị cũ hay mới đều đúng.

Với dữ liệu quan trọng, immutable generation hoặc append-only log thường dễ recovery hơn việc ghi đè nhiều trường trong mapping. Memory mapping có thể vẫn được dùng để đọc các generation bất biến.

## 22. Tệp bị truncate hoặc resize

Thay đổi kích thước file trong lúc mapping còn sống là tình huống rủi ro. Reader có thể truy cập vùng không còn được hỗ trợ bởi file. Hành vi có thể khác giữa OS và provider.

Quy tắc vận hành:

- Không truncate segment đang được reader map.
- Không tái sử dụng segment ID cho file mới khi mapping cũ còn tồn tại.
- Dùng generation ID bất biến cho mỗi file.
- Chờ reader lease hết trước khi thu hồi.
- Nếu cần resize, tạo file/generation mới, copy/verify rồi publish pointer.

## 23. Theo dõi memory mapping

Vận hành hệ thống cần quan sát:

- Số mapping đang sống và tổng vùng byte đã map.
- Số mapping theo file/generation.
- Page fault và latency truy cập.
- Tỷ lệ cache hit nếu nền tảng cung cấp.
- Số lần force và thời gian force.
- Lỗi map do quyền, kích thước hoặc address space.
- Số generation chờ reader release.
- Số lỗi checksum/framing khi đọc mapping.

Mapped bytes không bằng resident memory. Vùng map lớn có thể chiếm virtual address space nhưng chỉ một phần trang được resident. Dùng metric phù hợp thay vì coi tổng size mapping là RAM thực dùng.

## 24. Kiểm thử ba mode

Các test nên bao gồm:

1. READ_ONLY đọc đúng byte và thao tác put ném ReadOnlyBufferException.
2. READ_WRITE cập nhật byte và force; mở lại file xác minh nội dung.
3. PRIVATE cập nhật buffer nhưng file nguồn không nhận thay đổi đó.
4. Mỗi mode được mở với quyền channel tối thiểu đúng yêu cầu.
5. Position âm, size âm, overflow và vùng vượt EOF bị từ chối.
6. File rỗng được xử lý riêng.
7. Mapping window lớn và record vượt window được xử lý đúng.
8. Reader và writer đồng thời tuân theo lock/version protocol.
9. Process crash giữa payload và checksum được phát hiện.
10. Truncate/replace bị trì hoãn đến khi mapping/lease được giải phóng.
11. Channel đóng nhưng mapping còn được dùng; lifetime được hiểu đúng.
12. Nhiều thread truy cập cùng buffer có synchronization phù hợp.
13. FileLock contention giữa hai process trên filesystem mục tiêu.
14. READ_ONLY mapping khi process khác sửa file không được giả định có visibility tức thời.
15. PRIVATE mapping không bị nhầm với snapshot nhất quán.

Test durability nên chạy trên filesystem và thiết bị mục tiêu. Một unit test trên RAM hoặc filesystem tạm không chứng minh được hành vi khi mất điện.

## 25. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng READ_WRITE khi chỉ cần đọc | Tăng nguy cơ sửa nhầm file | Chọn READ_ONLY |
| Nghĩ PRIVATE ghi thay đổi xuống file | Dữ liệu mong muốn không được lưu | Dùng READ_WRITE hoặc writer protocol |
| Nghĩ READ_ONLY là snapshot bất biến | Đọc thấy dữ liệu bị thay đổi ngoài dự kiến | Dùng immutable generation/lease |
| Gọi put rồi nghĩ dữ liệu đã bền vững | Crash có thể làm mất cập nhật | force và commit protocol |
| Nghĩ force tạo transaction nhiều trường | Reader có thể thấy record dở | Version/marker/checksum hoặc append-only |
| Đóng channel rồi xóa file ngay | Mapping vẫn có thể còn sống | Quản lý mapping lifetime và reader lease |
| Map file lớn thành một buffer duy nhất | Vượt giới hạn ByteBuffer/address space | Map theo window hoặc MemorySegment |
| Truncate file khi còn mapping | Truy cập vùng không còn hợp lệ | Immutable generation và grace period |
| Dùng FileLock như memory barrier | Không bảo đảm thread visibility hoặc record atomicity | Kết hợp synchronization và protocol |
| Không kiểm tra length trước khi đọc | Buffer underflow hoặc cấp phát quá lớn | Bounds check và giới hạn payload |

## 26. Checklist lựa chọn và triển khai

- [ ] Xác định rõ mục tiêu: đọc, ghi dùng chung hay copy-on-write riêng.
- [ ] Chọn READ_ONLY, READ_WRITE hoặc PRIVATE theo semantics cần có.
- [ ] Mở FileChannel với quyền tối thiểu đúng mode.
- [ ] Kiểm tra position, size, overflow và file size trước khi map.
- [ ] Dùng window cho file lớn vượt giới hạn buffer truyền thống.
- [ ] Xác minh framing, length, sequence, schema và checksum.
- [ ] Dùng force() theo durability policy cho READ_WRITE mapping.
- [ ] Không xem force() là transaction commit hoặc directory sync.
- [ ] Phối hợp thread/process bằng lock và version protocol.
- [ ] Không truncate/replace khi mapping hoặc reader lease còn sống.
- [ ] Hiểu mapping có thể sống sau channel.close().
- [ ] Có chiến lược giải phóng mapping và giới hạn số mapping.
- [ ] Dùng immutable generation khi cần reader view ổn định.
- [ ] Benchmark so với FileChannel read/write trên workload thật.
- [ ] Kiểm thử trên filesystem và JDK triển khai.

## 27. Tự kiểm tra

1. READ_ONLY khác READ_WRITE ở quyền sửa nội dung mapping như thế nào?
2. PRIVATE copy-on-write có nghĩa gì và vì sao nó không phải snapshot transaction?
3. Vì sao READ_ONLY không đảm bảo file không bị process khác thay đổi?
4. READ_WRITE cần gọi force() trong trường hợp nào?
5. force() khác commit marker và directory sync ra sao?
6. Vì sao MappedByteBuffer có giới hạn kích thước khác với tham số long của map?
7. Vì sao đóng FileChannel không đồng nghĩa mapping đã được unmap?
8. FileLock có tự làm thao tác ghi nhiều trường trở thành nguyên tử không?
9. Vì sao không nên truncate segment khi reader còn mapping?
10. Khi nào FileChannel read/write là lựa chọn đơn giản và phù hợp hơn memory mapping?

Chọn mode theo ý nghĩa lưu trữ: READ_ONLY để đọc qua mapping, READ_WRITE để sửa vùng file dùng chung và force theo durability policy, PRIVATE để thử thay đổi copy-on-write mà không ghi lại file nguồn. Không mode nào tự cung cấp transaction, khóa hay snapshot nhất quán. Hãy kết hợp framing, version, checksum, lock, generation và quản lý lifetime để bảo đảm reader không thấy dữ liệu dở và file không bị thu hồi khi mapping còn được sử dụng.
