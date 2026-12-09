# Cơ chế ánh xạ vùng tệp vào không gian địa chỉ tiến trình

Ánh xạ bộ nhớ (memory mapping) cho phép một tiến trình làm việc với một vùng của tệp thông qua các địa chỉ trong không gian địa chỉ ảo của chính tiến trình đó. Thay vì đọc toàn bộ tệp vào một mảng byte do ứng dụng quản lý, chương trình yêu cầu hệ điều hành ánh xạ vùng byte của tệp vào một vùng địa chỉ. Khi chương trình truy cập các byte trong vùng này, hệ điều hành phối hợp với bộ nhớ ảo và cơ chế phân trang để cung cấp nội dung tương ứng.

Trong Java, API truyền thống là FileChannel.map(), trả về MappedByteBuffer. MappedByteBuffer vẫn là một ByteBuffer nên có thể dùng get(), put(), slice() và các thao tác đọc/ghi theo vị trí. Cơ chế này hữu ích khi làm việc với tệp lớn, truy cập ngẫu nhiên, index hoặc cấu trúc record có offset ổn định. Tuy nhiên, memory mapping không tự tạo transaction, không tự bảo vệ dữ liệu khỏi writer đồng thời và không bảo đảm mọi thay đổi đã bền vững ngay khi put() trả về.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Memory mapping cần được hiểu cùng page fault, giới hạn address space, vòng đời mapping, đồng bộ đồng thời, force, checksum, WAL, recovery và kiểm thử trên filesystem triển khai.

Sau bài học, người học có thể:

- Mô tả cách một vùng tệp được ánh xạ vào không gian địa chỉ ảo của tiến trình.
- Giải thích vai trò của page table, page fault và page cache ở mức khái niệm.
- Dùng FileChannel.map() và MappedByteBuffer để đọc hoặc cập nhật một vùng tệp.
- Phân biệt READ_ONLY, READ_WRITE và PRIVATE mapping.
- Tính offset, kích thước vùng và ranh giới record an toàn.
- Hiểu load(), isLoaded() và force() không có cùng mục đích.
- Phối hợp mapping với khóa, version, checksum và giao thức ghi bền vững.
- Nhận diện giới hạn kích thước, memory pressure và vòng đời unmap.
- Đánh giá khi nào memory mapping phù hợp hơn read/write thông thường.
- Kiểm thử crash, writer đồng thời và khác biệt giữa các hệ điều hành.

## 1. Không gian địa chỉ ảo của tiến trình

Mỗi tiến trình có một không gian địa chỉ ảo riêng. Địa chỉ mà chương trình sử dụng không nhất thiết là địa chỉ vật lý của RAM. Hệ điều hành và phần cứng quản lý việc ánh xạ địa chỉ ảo sang trang bộ nhớ vật lý hoặc sang nguồn dữ liệu khác.

Khi một tệp được memory-map, hệ điều hành thiết lập một vùng địa chỉ ảo có liên hệ với một vùng byte của tệp. Ứng dụng thao tác trên vùng địa chỉ đó như thao tác trên bộ nhớ. Khi trang tương ứng chưa có trong RAM, truy cập có thể gây page fault; hệ điều hành xử lý fault, lấy dữ liệu từ storage hoặc page cache, cập nhật mapping rồi tiếp tục thực thi.

Điều này không có nghĩa toàn bộ tệp được nạp vào RAM ngay lúc gọi map(). Mapping chủ yếu thiết lập quan hệ giữa vùng địa chỉ và tệp. Các trang thường được đưa vào bộ nhớ theo nhu cầu truy cập và chính sách của hệ điều hành.

## 2. Mô hình hoạt động từ tệp đến byte trong Java

Luồng khái niệm:

    File trên filesystem
          |
          v
    FileChannel.map(mode, position, size)
          |
          v
    Vùng địa chỉ ảo của tiến trình
          |
          v
    Truy cập MappedByteBuffer.get()/put()
          |
          v
    Page fault nếu trang chưa resident
          |
          v
    Hệ điều hành cung cấp trang từ file/page cache

Khi ghi qua mapping READ_WRITE, các trang có thể trở thành dirty pages. Hệ điều hành có thể ghi chúng về storage theo chính sách writeback. Ứng dụng có thể yêu cầu đồng bộ bằng force(), nhưng phải hiểu đúng phạm vi và giới hạn của API.

Đây là mô hình khái niệm. Chi tiết page cache, I/O scheduler, page size, readahead và writeback phụ thuộc hệ điều hành, filesystem, thiết bị và provider. Không thiết kế ứng dụng dựa trên giả định mọi hệ thống có cùng page size hoặc cùng thời điểm ghi trang xuống đĩa.

## 3. Memory mapping khác với đọc toàn bộ tệp vào byte[]

Với cách đọc thông thường:

    byte[] bytes = Files.readAllBytes(path);

Ứng dụng yêu cầu tạo một mảng byte trong Java heap chứa nội dung tệp. Nếu tệp lớn, mảng này có thể gây áp lực heap, sao chép dữ liệu và tạo thời gian cấp phát đáng kể.

Với memory mapping:

    MappedByteBuffer mapped = channel.map(
        FileChannel.MapMode.READ_ONLY,
        position,
        size
    );

Ứng dụng nhận một buffer gắn với vùng tệp được ánh xạ. Nội dung không nhất thiết được sao chép toàn bộ vào một byte[] trên Java heap. Việc truy cập trang được phối hợp qua cơ chế bộ nhớ ảo của hệ điều hành.

Memory mapping vẫn tiêu thụ tài nguyên: không gian địa chỉ ảo, page table, page cache, bộ nhớ resident khi các trang được truy cập và tài nguyên quản lý mapping. Vì vậy, nó không phải cách đọc miễn phí hoặc không giới hạn.

## 4. Vai trò của page và page fault

Hệ điều hành quản lý bộ nhớ theo các đơn vị trang (page). Kích thước trang phụ thuộc kiến trúc và cấu hình hệ thống; không nên hard-code một con số page size trong format dữ liệu.

Khi chương trình lần đầu truy cập một vùng chưa được nạp, CPU có thể phát sinh page fault. Hệ điều hành xác định trang thuộc mapping nào, lấy nội dung cần thiết từ page cache hoặc storage, cập nhật page table và tiếp tục.

Một số page fault được xử lý nhanh vì dữ liệu đã có trong RAM; một số cần I/O và có độ trễ cao hơn. Do đó:

- Truy cập tuần tự có thể tận dụng readahead.
- Truy cập ngẫu nhiên có thể gây nhiều fault rải rác.
- Truy cập lặp lại có thể nhanh hơn nếu trang vẫn nằm trong cache.
- Working set lớn hơn RAM có thể gây eviction và page fault lặp lại.

Không suy ra hiệu năng chỉ từ kích thước tệp. Mẫu truy cập, locality, cache, số tiến trình và tình trạng storage có ảnh hưởng lớn.

## 5. Ánh xạ một vùng, không nhất thiết toàn bộ tệp

FileChannel.map() nhận ba thông tin chính:

    map(mode, position, size)

- mode: kiểu mapping.
- position: offset byte bắt đầu trong file.
- size: số byte cần ánh xạ.

Vùng được yêu cầu là khoảng byte bắt đầu tại position và có độ dài size. Có thể ánh xạ một phần tệp để làm việc với một segment hoặc một cửa sổ dữ liệu.

Ví dụ, file chứa record cố định 128 byte. Record thứ 1000 bắt đầu tại:

    offset = 1000 * 128

Nếu dùng số nguyên 64-bit, hãy tính bằng Math.multiplyExact để phát hiện overflow. Luôn kiểm tra offset không âm và vùng offset + size nằm trong kích thước file đã xác minh.

## 6. MapMode: READ_ONLY, READ_WRITE và PRIVATE

Java cung cấp ba kiểu mapping phổ biến:

| MapMode | Đọc | Ghi qua buffer | Tác động đến file |
| --- | --- | --- | --- |
| READ_ONLY | Có | Không; ghi sẽ báo ReadOnlyBufferException | Không ghi file |
| READ_WRITE | Có | Có | Thay đổi được ghi vào file theo semantics của mapping và hệ điều hành |
| PRIVATE | Có | Có, theo copy-on-write | Thay đổi riêng của mapping không được ghi trở lại file |

### 6.1. READ_ONLY

Dùng khi ứng dụng chỉ tra cứu dữ liệu và không muốn sửa file qua mapping:

    MappedByteBuffer data = channel.map(
        FileChannel.MapMode.READ_ONLY,
        0,
        fileSize
    );

Buffer ở chế độ chỉ đọc. Các phương thức put() sẽ ném ReadOnlyBufferException.

### 6.2. READ_WRITE

Dùng khi ứng dụng cần cập nhật vùng tệp qua mapping:

    MappedByteBuffer data = channel.map(
        FileChannel.MapMode.READ_WRITE,
        0,
        fileSize
    );

Thay đổi qua put() tác động đến nội dung file theo semantics của mapping. Không đồng nghĩa mỗi lần put() đã được ghi bền vững xuống thiết bị. Dùng force() theo durability protocol khi cần yêu cầu đồng bộ.

### 6.3. PRIVATE

PRIVATE là copy-on-write mapping. Ghi vào buffer tạo thay đổi riêng cho mapping/process; các thay đổi đó không được ghi ngược vào file gốc. Dùng khi cần sửa dữ liệu trong một vùng làm việc tạm mà không muốn sửa file.

Không dùng PRIVATE nếu mục tiêu là lưu thay đổi xuống file. Cũng không coi dữ liệu PRIVATE là một bản snapshot bền vững; nó chỉ là trạng thái bộ nhớ của mapping.

## 7. Điều kiện mở FileChannel

Mapping mode phải tương thích với quyền mở channel:

- READ_ONLY cần channel có quyền đọc.
- READ_WRITE cần channel có quyền đọc và ghi.
- PRIVATE cần quyền đọc; thay đổi là copy-on-write và không ghi lại file.

Ví dụ mở channel chỉ đọc:

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ)) {
        long size = channel.size();
        MappedByteBuffer mapped = channel.map(
            FileChannel.MapMode.READ_ONLY,
            0,
            size
        );
        inspect(mapped);
    }

Channel có thể được đóng sau khi mapping đã được tạo; mapping vẫn có thể tiếp tục tồn tại và được truy cập trong thời gian vòng đời của buffer. Điều này có hệ quả quan trọng đối với việc giải phóng mapping và xóa/đổi tên file, sẽ được trình bày ở phần vòng đời.

## 8. Ví dụ Java: đọc header và record từ mapping

Giả sử file có header 16 byte, sau đó là các record cố định 32 byte. Ví dụ này chỉ minh họa cách truy cập offset; format thực tế vẫn cần kiểm tra magic, version, checksum và kích thước trước khi dùng.

    static int readRecordType(
            MappedByteBuffer mapped,
            int recordIndex) {

        final int HEADER_SIZE = 16;
        final int RECORD_SIZE = 32;
        final int TYPE_OFFSET = 0;

        int recordOffset = Math.addExact(
            HEADER_SIZE,
            Math.multiplyExact(recordIndex, RECORD_SIZE)
        );
        if (recordIndex < 0 ||
                recordOffset < 0 ||
                recordOffset > mapped.limit() - RECORD_SIZE) {
            throw new IndexOutOfBoundsException("Record nằm ngoài mapping");
        }
        int typePosition = Math.addExact(recordOffset, TYPE_OFFSET);

        return Byte.toUnsignedInt(mapped.get(typePosition));
    }

Vì MappedByteBuffer có capacity và index kiểu int, ví dụ dùng int cho offset trong buffer. Với file lớn hơn giới hạn của buffer, cần chia file thành nhiều mapping window hoặc dùng API MemorySegment phù hợp với JDK.

## 9. Byte order và cách diễn giải record

ByteBuffer mặc định dùng BIG_ENDIAN. Định dạng tệp phải quy định byte order rõ ràng và code phải đặt rõ:

    mapped.order(ByteOrder.BIG_ENDIAN);

Ví dụ đọc một trường 64-bit:

    long sequence = mapped.getLong(offset);

Nếu writer dùng little-endian nhưng reader để mặc định big-endian, giá trị có thể sai mà không phát sinh exception.

Không phụ thuộc native byte order của máy chạy. File format là hợp đồng giữa các phiên bản và nền tảng, nên byte order phải được lưu hoặc cố định trong spec.

## 10. Mapping window cho tệp lớn

MappedByteBuffer có chỉ số và capacity kiểu int. API map truyền thống có giới hạn kích thước vùng mapping bởi giới hạn buffer, nên không thể coi một MappedByteBuffer là view cho một tệp tùy ý lớn hơn 2 GiB.

Một cách là ánh xạ theo cửa sổ:

    long windowStart = 0;
    long windowSize = 1024L * 1024 * 1024;

    MappedByteBuffer window = channel.map(
        FileChannel.MapMode.READ_ONLY,
        windowStart,
        windowSize
    );

Khi cần vùng kế tiếp, tạo mapping mới với position tương ứng. Cần xử lý record nằm vắt qua ranh giới hai window: hoặc chọn window boundary theo record boundary, hoặc copy phần record qua buffer trung gian nhỏ để parse.

Không cộng offset bằng int khi tính vị trí toàn file. Dùng long cho file offset và chỉ chuyển sang int sau khi xác nhận offset nằm trong window hiện tại.

## 11. Tính kích thước và kiểm tra vùng map

Trước khi map:

1. Xác minh position không âm.
2. Xác minh size không âm và nằm trong giới hạn API/provider.
3. Lấy file size qua channel.
4. Tính end = position + size bằng Math.addExact.
5. Xác minh end không vượt file size theo format.
6. Xác minh format header và record boundary.

Ví dụ:

    long end;
    try {
        end = Math.addExact(position, size);
    } catch (ArithmeticException e) {
        throw new IOException("Mapping range overflow", e);
    }

    if (position < 0 || size < 0 || end > channel.size()) {
        throw new IOException("Mapping range ngoài kích thước file");
    }

Không dựa vào hành vi khi map vùng vượt EOF. Hành vi với vùng không nằm trong file không nên được dùng như cách mở rộng file portable. Nếu cần mở rộng, thực hiện thao tác ghi/extend rõ ràng qua channel, force theo protocol, rồi mới map vùng đã tồn tại.

## 12. Mapping không đồng nghĩa nạp toàn bộ file

Gọi map() không có nghĩa mọi byte trong vùng đã được đọc từ storage. Tùy provider và hệ điều hành, map có thể chủ yếu thiết lập mapping và trả buffer; page được đưa vào RAM khi cần.

Do đó:

- Đo thời gian map() không đo đầy đủ chi phí đọc dữ liệu.
- Lần truy cập đầu tiên có thể chịu page fault.
- Một benchmark cần phân biệt cold-cache và warm-cache.
- load() có thể yêu cầu đưa trang vào bộ nhớ, nhưng không phải cam kết toàn bộ dữ liệu sẽ luôn resident.
- isLoaded() chỉ là thông tin gợi ý về trạng thái resident tại thời điểm kiểm tra.

Không dùng isLoaded() làm điều kiện đúng/sai của nghiệp vụ hoặc để chứng minh dữ liệu đã bền vững.

## 13. load(), isLoaded() và force() khác nhau

| API | Mục đích | Không có nghĩa là |
| --- | --- | --- |
| load() | Yêu cầu nạp các trang mapping vào bộ nhớ | Commit dữ liệu xuống storage |
| isLoaded() | Gợi ý các trang có đang resident hay không | Bảo đảm trang sẽ tiếp tục resident |
| force() | Yêu cầu ghi thay đổi mapping xuống storage | Transaction nguyên tử hoặc fsync mọi metadata thư mục |

load() và isLoaded() chủ yếu liên quan đến residency/performance. force() liên quan đến việc đồng bộ thay đổi. Ba thao tác không thể thay thế nhau.

## 14. Ghi qua mapping và dirty pages

Với READ_WRITE, thao tác:

    mapped.putLong(offset, sequence);

có thể làm trang chứa offset trở thành dirty. Hệ điều hành có thể ghi dirty page xuống storage theo writeback policy. Thời điểm ghi thực tế không nhất thiết trùng với thời điểm put() trả về.

Ứng dụng cần xác định:

- Khi nào một cập nhật được xem là committed?
- Khi nào phải gọi force()?
- Cần checksum hoặc commit marker nào?
- Writer khác đọc dữ liệu trong thời gian cập nhật như thế nào?
- Crash giữa nhiều lần put() sẽ được recovery ra sao?

Một record nhiều field có thể bị process chết sau khi chỉ một phần byte được cập nhật. Memory mapping không tự biến nhiều put() thành một thao tác atomic.

## 15. force() và durability

MappedByteBuffer.force() yêu cầu ghi các thay đổi đã thực hiện đối với mapping xuống storage theo semantics của provider. Đây là thao tác cần xem xét khi cập nhật file qua READ_WRITE.

Ví dụ:

    mapped.putInt(statusOffset, newStatus);
    mapped.putLong(updatedAtOffset, timestamp);
    mapped.force();

force() không bảo đảm:

- Nhiều field được cập nhật như một transaction atomic.
- Một file khác trong cùng transaction đã được force.
- Directory entry của file mới đã bền vững.
- Storage từ xa có cùng durability semantics như local disk.
- Ứng dụng có thể bỏ qua WAL, checksum hoặc recovery protocol.

Nếu yêu cầu crash consistency, hãy thiết kế thứ tự ghi, commit marker hoặc WAL. Chỉ công bố record sau khi dữ liệu cần thiết đã được force theo protocol. Với các yêu cầu durability sau mất điện, xác minh semantics trên hệ điều hành, filesystem và thiết bị thực tế.

## 16. Memory mapping không phải transaction

Giả sử record gồm:

    status
    amount
    checksum

Writer cập nhật amount trước, status sau, rồi checksum cuối cùng. Nếu process chết giữa các lần put(), reader có thể thấy record với amount mới nhưng status cũ hoặc checksum không khớp.

Một thiết kế an toàn hơn có thể dùng:

- WAL ghi ý định và dữ liệu mới trước.
- Version/sequence hoặc commit marker để xác định record hoàn chỉnh.
- Checksum để phát hiện ghi dở hoặc corruption.
- Double-buffering hoặc immutable generation.
- Khóa reader/writer theo một protocol chung.

Memory mapping là cách truy cập byte; transaction semantics phải do định dạng và protocol ứng dụng cung cấp.

## 17. Đồng bộ giữa các luồng trong cùng JVM

MappedByteBuffer không tự cung cấp một giao dịch thread-safe cho nhiều field. Nếu nhiều thread đọc/ghi cùng record, cần dùng cơ chế đồng bộ trong JVM như synchronized, ReentrantReadWriteLock hoặc một protocol atomic được thiết kế rõ.

Ví dụ:

    private final ReentrantReadWriteLock lock =
        new ReentrantReadWriteLock();

    void updateRecord(MappedByteBuffer mapped, int offset, long value) {
        lock.writeLock().lock();
        try {
            mapped.putLong(offset, value);
            mapped.putLong(offset + 8, checksumFor(value));
            mapped.force();
        } finally {
            lock.writeLock().unlock();
        }
    }

Lock này chỉ phối hợp các thread sử dụng cùng đối tượng lock trong JVM. Nó không tự ngăn một process khác hoặc một chương trình native sửa cùng file.

## 18. Đồng bộ giữa nhiều tiến trình

Nếu nhiều JVM cùng map một file, cần một giao thức liên tiến trình:

- Cùng lock file ổn định hoặc cơ chế khóa được thống nhất.
- Cùng vùng byte và thứ tự lấy khóa.
- Writer lấy exclusive lock trước khi cập nhật record.
- Reader dùng shared lock nếu protocol và provider hỗ trợ, hoặc đọc qua immutable generation.
- Version/sequence và checksum giúp phát hiện trạng thái không nhất quán.

FileLock không tự khóa mọi truy cập bộ nhớ của mọi process theo cách giống một mutex Java. Hành vi đối với I/O qua mapping và các chương trình không tuân thủ giao thức phụ thuộc hệ điều hành/filesystem. Không giả định advisory lock có thể ngăn writer tùy ý ghi file.

## 19. Thay đổi kích thước file trong khi mapping

Không truncate hoặc thay đổi kích thước file khi còn mapping đang được sử dụng. Nếu vùng đã map tham chiếu đến phần file bị cắt, hành vi truy cập có thể khác giữa hệ điều hành và provider; trên một số nền tảng có thể gây lỗi truy cập bộ nhớ thay vì một IOException Java thông thường.

Quy tắc an toàn:

- Xác định trước kích thước vùng cần map.
- Giữ file ổn định trong suốt vòng đời mapping.
- Không truncate file để tái sử dụng vùng nhớ đang map.
- Nếu cần đổi kích thước, tạo generation/file mới rồi chuyển pointer.
- Đảm bảo reader cũ kết thúc trước khi cleanup file cũ.

Không dùng mapping để quan sát một file liên tục bị thay thế hoặc truncate nếu không có protocol rõ ràng.

## 20. Mapping và thay đổi từ process khác

Khi một process map file, process khác có thể sửa file qua channel hoặc mapping khác. Java không đưa ra một bảo đảm portable rằng mọi thay đổi nội dung/kích thước từ process khác sẽ được nhìn thấy đồng nhất trong mapping hiện tại.

Vì vậy:

- Không dựa vào cache coherence giả định giữa mọi mapping.
- Dùng lock/version/commit marker để phối hợp.
- Ưu tiên immutable generation nếu reader cần snapshot ổn định.
- Sau khi phát hiện version thay đổi, reader có thể đóng lượt đọc và mở generation mới theo protocol.

Một mapping có thể tiếp tục tham chiếu đến đối tượng file đã mở ngay cả khi đường dẫn được rename hoặc thay thế. Hành vi xóa/rename file đang map khác nhau theo hệ điều hành và sharing mode.

## 21. Vòng đời mapping và đóng FileChannel

Đóng FileChannel không đồng nghĩa mapping được unmap ngay. MappedByteBuffer và vùng mapping có thể còn tồn tại sau khi channel đóng; mapping được giữ cho đến khi buffer và các tham chiếu liên quan không còn được sử dụng và được thu hồi theo cơ chế runtime.

Hệ quả:

- File có thể vẫn bị giữ hoặc khó xóa/đổi tên trên một số hệ điều hành.
- Ánh xạ lớn có thể giữ tài nguyên address space lâu hơn dự kiến.
- Không dựa vào System.gc() để giải phóng mapping đúng thời điểm.
- Không dùng reflection/internal Cleaner API như một giải pháp portable được bảo đảm.

Với API MappedByteBuffer truyền thống, Java không cung cấp một phương thức unmap portable công khai tương đương close() cho mapping. Thiết kế nên giới hạn số mapping sống đồng thời và có chiến lược quản lý vòng đời rõ ràng.

## 22. Mapping có scope với MemorySegment trên JDK mới

Từ Java 22, Foreign Function & Memory API được chuẩn hóa và FileChannel có overload map nhận Arena, trả về MemorySegment. Arena quản lý vòng đời vùng nhớ; khi arena đóng, segment không còn được truy cập.

Mô hình minh họa:

    try (Arena arena = Arena.ofConfined()) {
        MemorySegment segment = channel.map(
            FileChannel.MapMode.READ_ONLY,
            0,
            size,
            arena
        );
        long value = segment.get(
            ValueLayout.JAVA_LONG_UNALIGNED,
            offset
        );
    }

API này cần JDK 22 trở lên và các import từ java.lang.foreign. Cách đọc/ghi layout phải khớp byte order và alignment của file format. Với JDK cũ, dùng FileChannel.map() và MappedByteBuffer; không trộn hai mô hình vòng đời.

## 23. Mapping và giới hạn bộ nhớ

Mapping một file lớn không có nghĩa ứng dụng được bảo đảm có thể truy cập mọi byte mà không gặp lỗi tài nguyên. Có thể gặp:

- Không đủ virtual address space liên tục.
- Giới hạn số mapping hoặc số vùng VM của hệ điều hành.
- Native memory/address-space pressure.
- Page fault dày đặc do working set quá lớn.
- Storage chậm hoặc lỗi I/O khi page được nạp.
- Fragmentation do tạo nhiều mapping nhỏ.

Giới hạn heap không mô tả đầy đủ khả năng mapping. Một tiến trình có heap còn trống vẫn có thể thiếu address space hoặc tài nguyên native. Theo dõi cả heap, native memory, RSS, page faults và số mapping.

## 24. Khi nào memory mapping phù hợp?

Các trường hợp có thể phù hợp:

- Index lớn có cấu trúc offset cố định.
- Tệp dữ liệu immutable được nhiều reader tra cứu.
- Truy cập ngẫu nhiên vào các vùng record đã biết.
- Dataset lớn hơn heap nhưng có working set nhỏ.
- Nhiều process cần truy cập cùng file theo một protocol đã kiểm thử.

Các trường hợp thường không phù hợp:

- File nhỏ và đọc tuần tự một lần.
- Dữ liệu cần transaction nhiều file.
- File thường xuyên thay đổi kích thước.
- Record thay đổi độ dài và di chuyển liên tục.
- Ứng dụng cần giải phóng mapping tức thì trên JDK cũ.
- Filesystem từ xa có semantics mapping hoặc cache chưa được kiểm chứng.
- Workload bị giới hạn bởi random I/O hoặc page fault hơn là copy vào heap.

Đừng chọn memory mapping chỉ vì file lớn. Hãy benchmark trên đúng pattern truy cập và môi trường triển khai.

## 25. So sánh với FileChannel read/write

| Tiêu chí | Memory mapping | FileChannel read/write |
| --- | --- | --- |
| Truy cập | ByteBuffer view của vùng file | Đọc/ghi qua buffer rõ ràng |
| Nạp dữ liệu | Thường theo page fault và chính sách OS | Theo các lần read/write |
| Truy cập ngẫu nhiên | Có thể thuận tiện với offset | Cần position/read hoặc scatter-gather |
| Bộ nhớ | Address space, page cache và native resources | Buffer do ứng dụng cấp, heap/direct |
| Vòng đời | Unmap không deterministic với API cũ | Channel có close rõ ràng |
| Ghi bền vững | MappedByteBuffer.force() | FileChannel.force() cho thay đổi qua channel |
| Transaction | Không tự cung cấp | Không tự cung cấp |
| Kích thước lớn | Cần window hoặc API mới | Có thể dùng long offset và buffer nhỏ |

FileChannel read/write thường dễ kiểm soát vòng đời và luồng lỗi hơn. Memory mapping có thể giảm chi phí một số kiểu truy cập, nhưng cần quản lý mapping, page fault và đồng bộ cẩn thận.

## 26. Ví dụ Java: mở mapping chỉ đọc có giới hạn

Một helper cơ bản:

    static MappedByteBuffer mapReadOnly(
            Path path,
            long position,
            long size) throws IOException {

        try (FileChannel channel = FileChannel.open(
                path,
                StandardOpenOption.READ)) {
            long fileSize = channel.size();
            long end;
            try {
                end = Math.addExact(position, size);
            } catch (ArithmeticException e) {
                throw new IOException("Mapping range overflow", e);
            }
            if (position < 0 || size < 0 || end > fileSize) {
                throw new IOException("Mapping range không hợp lệ");
            }
            if (size > Integer.MAX_VALUE) {
                throw new IOException(
                    "Vùng map vượt giới hạn MappedByteBuffer"
                );
            }
            return channel.map(
                FileChannel.MapMode.READ_ONLY,
                position,
                size
            );
        }
    }

Helper trả về buffer sau khi đóng channel. Mapping vẫn có thể dùng được, nhưng caller phải giữ tham chiếu và quản lý vòng đời buffer. Với code production, cân nhắc trả về một đối tượng owner chứa cả channel và mapping để quản lý tài nguyên dễ hiểu hơn; việc đóng channel vẫn không phải thao tác unmap deterministic.

## 27. Ví dụ Java: map READ_WRITE và force

Ví dụ cập nhật một vùng đã tồn tại:

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {

        long position = recordOffset;
        long size = RECORD_SIZE;
        long end = Math.addExact(position, size);

        if (position < 0 || end > channel.size()) {
            throw new IOException("Record nằm ngoài file");
        }

        MappedByteBuffer mapped = channel.map(
            FileChannel.MapMode.READ_WRITE,
            position,
            size
        );
        mapped.order(ByteOrder.BIG_ENDIAN);

        mapped.putLong(0, newSequence);
        mapped.putInt(8, newStatus);
        mapped.putInt(12, checksum(newSequence, newStatus));
        mapped.force();
    }

Ví dụ chỉ minh họa thao tác byte. Trong hệ thống thực, cần khóa writer, validate record cũ, có commit protocol và recovery nếu process chết giữa các lần put(). Không coi checksum cuối cùng là transaction marker nếu writer có thể bị dừng trước khi ghi xong.

## 28. Kiểm thử memory mapping

Một bộ kiểm thử nên bao gồm:

| Nhóm | Kịch bản | Điều cần xác minh |
| --- | --- | --- |
| Range | position âm, size âm, overflow | Bị từ chối trước map |
| EOF | Range vượt file | Bị từ chối theo format |
| Mode | put trên READ_ONLY | ReadOnlyBufferException |
| PRIVATE | Ghi rồi mở lại file | Thay đổi không được ghi vào file gốc |
| READ_WRITE | Ghi, force, mở lại | Nội dung theo durability contract |
| Window | Record nằm sát boundary | Không đọc nhầm hoặc thiếu byte |
| Concurrency | Hai thread cùng record | Lock/version protocol giữ invariant |
| Multi-process | Hai JVM cùng file | Lock protocol được thực thi trên filesystem mục tiêu |
| Truncate | File bị truncate khi mapping còn dùng | Hệ thống chặn thao tác hoặc test xác định failure mode |
| Lifecycle | Đóng channel, giữ mapping | Mapping behavior được hiểu đúng |
| Resource | Nhiều mapping hoặc mapping lớn | Không vượt giới hạn address space/native |
| Crash | Dừng process giữa nhiều put() | Recovery phát hiện record dở dang |

Chạy test trên các filesystem thực tế. Không lấy kết quả của một máy Linux local để suy ra hành vi giống hệt Windows, NFS hoặc SMB.

## 29. Benchmark đúng cách

So sánh memory mapping với read/write cần kiểm soát:

- Kích thước file và vùng làm việc.
- Truy cập tuần tự hay ngẫu nhiên.
- Kích thước record và số lần truy cập.
- Cold cache và warm cache.
- Số thread/process.
- Số mapping và cách chia window.
- Thời gian map, thời gian truy cập và thời gian force tách biệt.
- RAM, RSS, page faults, I/O throughput và CPU.

Không chỉ đo vòng lặp get() sau khi file đã nằm trong page cache. Cũng không chỉ đo thời gian map() mà bỏ qua page fault xảy ra khi truy cập. Benchmark cần phản ánh workload production và chạy nhiều lần trên cùng điều kiện.

## 30. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ map() nạp toàn bộ file | Đánh giá sai memory và latency | Hiểu mapping/page fault |
| Nghĩ put() là durable | Mất cập nhật khi crash | Dùng force và commit protocol |
| Dùng PRIVATE để lưu file | Thay đổi không được ghi lại | Dùng READ_WRITE khi phù hợp |
| Map vùng vượt EOF | Hành vi phụ thuộc provider | Validate range trước map |
| Truncate khi mapping còn dùng | Lỗi truy cập hoặc dữ liệu không xác định | Dùng generation/file mới |
| Dựa vào GC để unmap đúng lúc | Giữ resource hoặc không xóa được file | Giới hạn mapping; dùng API scoped khi có |
| Không khóa writer | Race và record pha trộn | Lock/version/immutable generation |
| Dùng int cho toàn bộ file offset | Overflow hoặc giới hạn 2 GiB | Dùng long và mapping windows |
| Coi force là transaction | Nhiều field/file vẫn có thể dở dang | WAL, checksum và recovery |
| Benchmark chỉ với cache nóng | Kết luận hiệu năng sai | Đo cold/warm và page faults |

## 31. Checklist trước khi dùng memory mapping

- [ ] Workload thực sự cần truy cập vùng tệp qua address space.
- [ ] Đã so sánh với FileChannel read/write bằng benchmark thực tế.
- [ ] Format quy định byte order, offset, record size và checksum.
- [ ] Range được kiểm tra bằng long và phép tính overflow-safe.
- [ ] Mapping mode đúng với mục đích đọc/ghi.
- [ ] Không map vùng vượt kích thước file đã xác minh.
- [ ] File không bị truncate/resize trong khi mapping còn được dùng.
- [ ] Reader/writer có protocol đồng bộ trong JVM và giữa process.
- [ ] Có WAL/commit marker/checksum nếu cần crash consistency.
- [ ] force() được dùng đúng mục đích và durability contract đã được kiểm thử.
- [ ] Có chiến lược quản lý vòng đời và số lượng mapping.
- [ ] Mapping windows xử lý record nằm qua ranh giới.
- [ ] Theo dõi address space, native memory, RSS và page faults.
- [ ] Test trên đúng OS, JDK và filesystem triển khai.

Memory mapping đưa một vùng tệp vào không gian địa chỉ ảo để chương trình truy cập byte thông qua cơ chế bộ nhớ ảo. Khi hiểu page fault, mapping mode, dirty page, force và vòng đời buffer, người phát triển có thể dùng kỹ thuật này cho truy cập dữ liệu lớn hoặc ngẫu nhiên. Độ bền vững và tính nhất quán vẫn phải được xây dựng bằng format, khóa, checksum, WAL, commit protocol và recovery phù hợp với filesystem thực tế.
