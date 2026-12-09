# Lựa chọn ghi thay thế, cập nhật tại chỗ và ghi nối tiếp

Khi lưu dữ liệu bền vững bằng tệp trong Java, một quyết định quan trọng là cách thay đổi nội dung đã có. Ứng dụng có thể tạo một phiên bản hoàn chỉnh rồi thay tệp cũ, sửa trực tiếp một vùng byte trong tệp, hoặc giữ nguyên dữ liệu cũ và ghi thêm bản ghi mới vào cuối tệp. Ba cách này lần lượt được gọi là **ghi thay thế**, **cập nhật tại chỗ** và **ghi nối tiếp**.

Mỗi cách có đặc tính riêng về tốc độ, khả năng phục hồi, mức độ phức tạp và cách phối hợp nhiều tiến trình. Chọn đúng mô hình giúp ứng dụng tránh làm hỏng dữ liệu khi đang ghi, đồng thời đáp ứng nhu cầu đọc, cập nhật và khôi phục sau sự cố. Trong phạm vi lưu trữ tệp bằng Java, các API thường dùng là Path, Files, FileChannel và FileLock.

## 1. Ba mô hình ghi dữ liệu

### Ghi thay thế: tạo phiên bản mới rồi công bố

Với ghi thay thế, ứng dụng không sửa nội dung tệp đang được sử dụng ngay từ đầu. Thay vào đó, ứng dụng tạo một tệp tạm, ghi toàn bộ trạng thái mới vào đó, kiểm tra và đồng bộ nội dung, sau đó đổi tên tệp tạm thành tệp chính.

Ví dụ, tệp **data/settings.json** đang chứa cấu hình hiện hành. Khi người dùng thay đổi nhiều thiết lập, ứng dụng tạo **settings.json.tmp**, ghi toàn bộ cấu hình mới, rồi thay thế tệp chính sau khi việc ghi hoàn tất.

Luồng xử lý điển hình:

1. Tạo thư mục cha nếu cần và tạo tệp tạm duy nhất trong cùng thư mục với tệp đích.
2. Ghi đầy đủ nội dung mới vào tệp tạm; xử lý vòng lặp ghi cho đến khi ByteBuffer được tiêu thụ hết.
3. Gọi FileChannel.force(true) để yêu cầu hệ điều hành đẩy nội dung và metadata của tệp xuống thiết bị lưu trữ.
4. Đóng kênh ghi, sau đó yêu cầu đổi tên tệp tạm thành tệp đích bằng ATOMIC_MOVE.
5. Nếu việc công bố thất bại, giữ nguyên tệp chính và xử lý tệp tạm theo chính sách dọn dẹp hoặc điều tra.

Ưu điểm của mô hình này là người đọc thường thấy một phiên bản hoàn chỉnh: phiên bản cũ trước khi đổi tên và phiên bản mới sau khi đổi tên. Nó phù hợp với tệp trạng thái có kích thước vừa phải, cấu hình, chỉ mục hoặc snapshot mà mỗi lần cập nhật có thể tạo lại toàn bộ.

Đổi lại, mỗi lần ghi phải tạo và ghi lại toàn bộ tệp. Với tệp rất lớn hoặc cập nhật thường xuyên một trường nhỏ, chi phí I/O và dung lượng tạm có thể cao. Ứng dụng cũng cần đủ dung lượng để chứa đồng thời tệp cũ và phiên bản tạm.

### Cập nhật tại chỗ: sửa trực tiếp vùng dữ liệu hiện có

Với cập nhật tại chỗ, ứng dụng mở tệp hiện hành và ghi vào một vị trí byte xác định. Những vùng khác của tệp được giữ nguyên. Cách này có ích khi cấu trúc tệp cho phép định vị bản ghi nhanh, chẳng hạn bảng có các slot kích thước cố định hoặc một tệp chỉ mục.

Giả sử mỗi bản ghi chiếm 128 byte và bản ghi thứ n bắt đầu tại vị trí n nhân với 128. Ứng dụng có thể tính offset rồi dùng FileChannel ghi đúng vùng đó mà không cần tạo lại toàn bộ tệp.

Ưu điểm là chỉ ghi phần dữ liệu thay đổi, có thể tiết kiệm I/O khi tệp lớn và cấu trúc được thiết kế cho truy cập ngẫu nhiên. Tuy nhiên, mô hình này nhạy cảm với lỗi giữa chừng: nếu tiến trình dừng sau khi mới ghi một phần bản ghi, vùng dữ liệu có thể chứa hỗn hợp byte cũ và mới.

Để sử dụng an toàn, cần xác định rõ:

- Cách tính offset và kích thước bản ghi; tránh thay đổi độ dài tùy ý nếu chưa có cơ chế quản lý vùng trống hoặc chỉ mục.
- Quy tắc khóa để hai luồng hoặc hai tiến trình không cùng sửa một vùng.
- Cách phát hiện bản ghi hỏng, chẳng hạn có version, độ dài, checksum hoặc số thế hệ.
- Cách khôi phục nếu thao tác ghi chỉ hoàn thành một phần; có thể cần write-ahead log, hai bản ghi luân phiên hoặc copy-on-write.

Cập nhật tại chỗ thường phù hợp với cấu trúc tệp có vị trí ổn định và yêu cầu truy cập ngẫu nhiên. Nó không tự động an toàn chỉ vì một lệnh write đã trả về thành công.

### Ghi nối tiếp: giữ bản ghi cũ và thêm bản ghi mới

Với ghi nối tiếp, ứng dụng không sửa các bản ghi đã ghi trước đó. Mỗi thay đổi được biểu diễn thành một bản ghi mới ở cuối tệp. Khi đọc, ứng dụng lần lượt xử lý các bản ghi để dựng lại trạng thái hiện tại hoặc tìm sự kiện cần thiết.

Ví dụ, thay vì sửa số dư tài khoản trong một tệp duy nhất, ứng dụng có thể ghi các sự kiện nạp tiền, rút tiền và điều chỉnh vào **data/account-events.log**. Số dư được tính bằng cách áp dụng các sự kiện theo thứ tự.

Ưu điểm của mô hình này:

- Thao tác ghi thường đơn giản và tuần tự; không cần dịch chuyển các bản ghi cũ.
- Lịch sử thay đổi được giữ lại, hỗ trợ kiểm tra và dựng lại trạng thái.
- Có thể phát triển thành nhật ký giao dịch, event log hoặc write-ahead log.
- Khi sự cố xảy ra ở cuối tệp, ứng dụng có thể nhận diện bản ghi cuối bị thiếu hoặc chưa hoàn chỉnh nếu định dạng có khung bản ghi và kiểm tra toàn vẹn.

Nhược điểm là tệp tăng dần theo thời gian. Đọc trạng thái hiện tại có thể phải phát lại nhiều bản ghi; do đó hệ thống thường cần snapshot, chỉ mục hoặc compaction. Ghi nối tiếp cũng không có nghĩa mỗi bản ghi tự động được ghi nguyên tử hoặc bền vững: một lần ghi có thể bị ngắt giữa chừng, và nhiều tiến trình có thể chen dữ liệu vào nhau nếu không có giao thức phối hợp.

## 2. So sánh và tình huống phù hợp

| Tiêu chí | Ghi thay thế | Cập nhật tại chỗ | Ghi nối tiếp |
|---|---|---|---|
| Cách thay đổi | Ghi phiên bản mới rồi đổi tên | Ghi vào offset hiện có | Thêm bản ghi ở cuối |
| Dữ liệu cũ | Được thay sau khi công bố thành công | Phần không bị cập nhật vẫn giữ nguyên | Được giữ lại |
| Mẫu truy cập | Toàn bộ snapshot | Truy cập ngẫu nhiên | Tuần tự, theo lịch sử |
| Chi phí ghi | Có thể ghi lại toàn bộ tệp | Có thể chỉ ghi vùng nhỏ | Thường ghi thêm phần mới |
| Rủi ro chính | Công bố phiên bản mới và quản lý tệp tạm | Bản ghi bị ghi dở hoặc xung đột | Bản ghi cuối không hoàn chỉnh, tệp tăng không giới hạn |
| Phục hồi thường dùng | Giữ bản cũ hoặc snapshot dự phòng | Journal, checksum, bản ghi luân phiên | Quét khung bản ghi, bỏ phần đuôi lỗi, replay |
| Ví dụ | Cấu hình, snapshot trạng thái | Slot cố định, chỉ mục | Event log, journal, lịch sử giao dịch |

Một ứng dụng có thể kết hợp cả ba mô hình. Chẳng hạn, ứng dụng ghi các sự kiện mới vào journal theo kiểu nối tiếp, định kỳ tạo snapshot bằng ghi thay thế, và dùng chỉ mục cập nhật tại chỗ để tìm bản ghi nhanh. Khi khởi động, ứng dụng nạp snapshot rồi phát lại các sự kiện sau số thứ tự snapshot.

Không nên quyết định chỉ dựa trên kích thước tệp. Hãy xem xét tần suất cập nhật, kích thước phần thay đổi, yêu cầu giữ lịch sử, tốc độ đọc, số tiến trình cùng ghi, khả năng khôi phục và hệ thống tệp triển khai.

## 3. Ghi thay thế trong Java bằng Path, Files và FileChannel

Ví dụ dưới đây ghi nội dung vào tệp tạm cùng thư mục, gọi force(true), rồi yêu cầu đổi tên nguyên tử:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceFile(Path target, byte[] content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();
    if (parent == null) {
        throw new IOException("Đường dẫn đích không có thư mục cha");
    }

    Files.createDirectories(parent);
    Path temp = Files.createTempFile(
            parent, "new-" + absoluteTarget.getFileName(), ".pending");
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(
                temp,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
        published = true;
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
                "Hệ thống tệp không hỗ trợ đổi tên nguyên tử", e);
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Tạo tệp tạm trong cùng thư mục giúp tăng khả năng tệp tạm và tệp đích nằm trên cùng hệ thống tệp, là điều kiện quan trọng để đổi tên nguyên tử được hỗ trợ. Tệp tạm có tên riêng để tránh hai lần ghi cùng dùng một tệp trung gian.

Có một điểm cần kiểm tra trên môi trường đích: khi dùng ATOMIC_MOVE và tệp đích đã tồn tại, hành vi thay thế phụ thuộc nhà cung cấp hệ thống tệp. REPLACE_EXISTING không biến mọi hệ thống tệp thành một cơ chế thay thế nguyên tử có cùng hành vi. Nếu nền tảng không hỗ trợ thao tác cần thiết, ứng dụng phải có chính sách rõ ràng: báo lỗi, dùng tên phiên bản mới kèm một manifest/pointer được công bố riêng, hoặc chấp nhận một phương án thay thế có mức bảo đảm thấp hơn và được kiểm thử.

force(true) yêu cầu đồng bộ nội dung và metadata của tệp. Nó không tạo ra một bảo đảm tuyệt đối trước mọi lỗi phần cứng, bộ điều khiển lưu trữ hoặc cấu hình hệ điều hành. Việc đồng bộ metadata của thư mục sau khi đổi tên cũng không có API Java di động thống nhất cho mọi nền tảng. Vì vậy, cần phân biệt tính nguyên tử của thao tác đổi tên với độ bền của toàn bộ quy trình sau mất điện.

Nếu dữ liệu quan trọng, có thể giữ thêm một snapshot trước đó hoặc một bản backup có checksum. Bản backup phải được tạo từ một trạng thái nhất quán; sao chép tệp trong khi một tiến trình đang sửa nó có thể tạo ra bản sao không đầy đủ.

## 4. Cập nhật tại chỗ và khóa vùng dữ liệu

Ví dụ sau cập nhật một slot có độ dài cố định trong tệp đã tồn tại. Nó khóa toàn bộ tệp để các tiến trình tuân thủ cùng giao thức không đồng thời ghi, sau đó ghi tại offset đã cho và gọi force:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void overwriteFixedSlot(
        Path file, long offset, byte[] record) throws IOException {
    try (FileChannel channel = FileChannel.open(
            file, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
        try (FileLock lock = channel.lock()) {
            long size = channel.size();
            if (offset < 0 || record.length > size
                    || offset > size - record.length) {
                throw new IOException("Slot nằm ngoài phạm vi tệp");
            }

            ByteBuffer buffer = ByteBuffer.wrap(record);
            long position = offset;
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer, position);
                if (written == 0) {
                    continue;
                }
                position += written;
            }
            channel.force(true);
        }
    }
}
~~~

Ví dụ giả định tệp đã được tạo và slot có độ dài đúng bằng record. Trong ứng dụng thật, cần kiểm tra kích thước slot, định dạng, checksum và phiên bản trước khi ghi. Nếu cập nhật dựa trên giá trị cũ, thao tác đọc, tính toán và ghi phải nằm trong cùng phạm vi khóa để tránh mất cập nhật.

FileLock là khóa do hệ điều hành quản lý; tính advisory hay mandatory phụ thuộc nền tảng. Trên nhiều hệ thống, các tiến trình khác phải tự nguyện tuân theo giao thức khóa. Khóa không thay thế việc kiểm tra dữ liệu đầu vào hoặc bảo vệ khỏi chương trình khác cố tình ghi trực tiếp. Hành vi khóa trên hệ thống tệp mạng còn phụ thuộc nền tảng và cấu hình triển khai.

Trong cùng một JVM, các yêu cầu khóa vùng chồng lấn có thể ném OverlappingFileLockException thay vì chờ như một mutex thông thường. Nếu nhiều luồng trong ứng dụng cùng truy cập, hãy phối hợp thêm bằng ReentrantLock hoặc một cơ chế đồng bộ nội bộ; sau đó dùng FileLock để phối hợp giữa các tiến trình. Tất cả bên ghi, đọc-modify-write và tác vụ bảo trì phải dùng cùng giao thức khóa.

Khóa ngăn các thao tác hợp tác ghi đè lên nhau, nhưng không làm cho một bản ghi dài trở thành nguyên tử. Nếu tiến trình dừng giữa lúc ghi slot, nội dung có thể mới một phần. Có thể giảm rủi ro bằng cách lưu checksum và số thế hệ trong mỗi slot, ghi vào một trong hai slot luân phiên rồi chọn bản hợp lệ mới nhất khi đọc, hoặc ghi journal trước khi sửa dữ liệu chính.

Nếu bản ghi có độ dài thay đổi, ghi tại chỗ phức tạp hơn. Việc chèn thêm byte có thể làm dịch chuyển mọi bản ghi sau nó. Khi đó cần một chỉ mục, vùng trống/free list, trang dữ liệu có kích thước cố định hoặc chuyển sang ghi nối tiếp và compaction.

## 5. Ghi nối tiếp với khung bản ghi và checksum

Không nên chỉ nối các chuỗi tùy ý vào cuối tệp rồi hy vọng lần đọc sau có thể phân tách chính xác. Một định dạng ghi nối tiếp cần có ranh giới bản ghi rõ ràng. Một khung đơn giản có thể gồm:

~~~text
+----------------+----------------------+----------------+
| Độ dài payload | Payload               | CRC32C         |
| 4 byte         | N byte                | 4 byte         |
+----------------+----------------------+----------------+
~~~

Trong hệ thống lớn hơn, khung bản ghi có thể bổ sung magic number, phiên bản định dạng, sequence number, loại sự kiện, transaction ID và commit marker. Độ dài giới hạn giúp phát hiện dữ liệu lỗi trước khi cấp phát bộ nhớ; checksum giúp nhận biết payload bị hỏng hoặc bị cắt cụt.

Ví dụ sau nối một bản ghi có độ dài và CRC32C. CRC32C có sẵn từ Java 9; nếu dùng Java 8, cần chọn thuật toán hoặc thư viện tương thích:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.zip.CRC32C;

static final int MAX_RECORD_BYTES = 1024 * 1024;

static void appendRecord(Path file, byte[] payload) throws IOException {
    if (payload.length > MAX_RECORD_BYTES) {
        throw new IOException("Bản ghi vượt giới hạn kích thước");
    }

    CRC32C checksum = new CRC32C();
    checksum.update(payload, 0, payload.length);

    ByteBuffer frame = ByteBuffer.allocate(4 + payload.length + 4);
    frame.putInt(payload.length);
    frame.put(payload);
    frame.putInt((int) checksum.getValue());
    frame.flip();

    try (FileChannel channel = FileChannel.open(
            file,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {
        try (FileLock lock = channel.lock()) {
            channel.position(channel.size());
            while (frame.hasRemaining()) {
                channel.write(frame);
            }
            channel.force(true);
        }
    }
}
~~~

Khóa được giữ trong suốt thời gian lấy kích thước, chuyển vị trí đến cuối tệp và ghi khung. Nhờ vậy, các tiến trình cùng tuân thủ khóa không chen bản ghi vào cùng một vùng. Nếu ứng dụng chỉ dùng một tiến trình ghi, một writer thread hoặc hàng đợi ghi tập trung thường đơn giản hơn.

Một reader đang chạy đồng thời vẫn có thể nhìn thấy bản ghi chưa ghi xong nếu không phối hợp. Reader cần đọc theo khung, kiểm tra độ dài và checksum, chỉ công nhận bản ghi hoàn chỉnh; nếu cần một snapshot nhất quán, reader phải phối hợp khóa hoặc giới hạn phạm vi đọc tại một điểm đã xác nhận. Không được giả định rằng một lời gọi write duy nhất luôn ghi toàn bộ buffer.

## 6. Phục hồi sau khi ghi bị gián đoạn

Mỗi mô hình cần một chiến lược khôi phục riêng:

| Mô hình | Dấu hiệu sự cố | Cách xử lý thường dùng |
|---|---|---|
| Ghi thay thế | Có tệp tạm, tệp chính cũ hoặc tệp chính mới | Xác thực tệp chính; nếu chưa công bố thì bỏ hoặc giữ tệp tạm để điều tra; khôi phục từ snapshot hợp lệ khi cần |
| Cập nhật tại chỗ | Slot có checksum sai, version không hợp lệ hoặc dữ liệu không khớp | Đọc journal để redo/undo; chọn slot luân phiên có checksum và generation hợp lệ; phục hồi từ backup nếu không thể sửa |
| Ghi nối tiếp | Khung cuối thiếu byte, độ dài vượt giới hạn hoặc checksum sai | Quét từ đầu, xác định offset cuối cùng hợp lệ; xử lý phần đuôi bị ghi dở theo chính sách; replay các bản ghi hợp lệ |

Với tệp nối tiếp, quy trình phục hồi có thể thực hiện như sau:

1. Mở tệp với quyền đọc và khóa độc quyền nếu cần sửa tệp.
2. Đọc lần lượt header, kiểm tra độ dài không âm và không vượt giới hạn.
3. Kiểm tra còn đủ byte cho payload và checksum.
4. Tính lại checksum; nếu hợp lệ, ghi nhận offset kết thúc bản ghi.
5. Khi gặp phần đuôi chưa hoàn chỉnh, dừng ở bản ghi hợp lệ cuối cùng. Chỉ truncate phần đuôi sau khi xác định đó là bản ghi cuối bị ghi dở và chính sách cho phép loại bỏ nó.
6. Nếu phát hiện lỗi ở giữa tệp, coi đó là dấu hiệu hỏng dữ liệu nghiêm trọng; không âm thầm cắt bỏ mọi thứ phía sau vì có thể làm mất nhiều giao dịch hợp lệ.

Nếu dùng journal để bảo vệ cập nhật tại chỗ, nguyên tắc write-ahead là ghi thông tin phục hồi vào journal và đồng bộ journal trước khi ghi các trang dữ liệu chính. Journal nên có sequence number hoặc transaction ID để xác định bản ghi nào đã commit, đã áp dụng và có thể phát lại an toàn. Thao tác replay cần có tính idempotent hoặc có cách phát hiện giao dịch đã được áp dụng để tránh cộng/trừ hai lần.

## 7. Snapshot, compaction và backup

Ghi nối tiếp giữ lại lịch sử nhưng làm tệp ngày càng lớn. Một cách phổ biến là định kỳ tạo snapshot:

- Chọn một sequence number đã hoàn tất, ví dụ N.
- Dựng trạng thái ứng dụng đến hết bản ghi N.
- Ghi snapshot mới bằng quy trình ghi thay thế và xác thực snapshot.
- Chỉ sau khi snapshot được công bố và có thể khôi phục, mới xem xét rút gọn journal đến phần sau N.
- Giữ đủ metadata để biết snapshot tương ứng với sequence number nào và journal bắt đầu từ đâu.

Không xóa journal trước khi snapshot mới được ghi và kiểm tra thành công. Nếu xóa trước rồi tiến trình gặp sự cố, ứng dụng có thể mất cả lịch sử lẫn trạng thái đã tổng hợp. Khi có reader đang hoạt động, compaction cũng cần cơ chế phối hợp để reader không giữ offset vào tệp vừa bị thay thế hoặc cắt ngắn.

Backup là một lớp bảo vệ riêng. Snapshot phục vụ tăng tốc khởi động hoặc giảm lượng journal phải phát lại; backup phục vụ khôi phục khi tệp hoặc thiết bị lưu trữ bị mất, hỏng hay bị xóa nhầm. Một bản sao nằm cùng ổ đĩa không bảo vệ được trước mọi sự cố của ổ đĩa. Cần kiểm tra backup định kỳ bằng cách phục hồi thử, xác thực checksum và xác nhận ứng dụng đọc được dữ liệu đã khôi phục.

## 8. Cách chọn mô hình cho một chức năng

Hãy bắt đầu từ cách dữ liệu được sử dụng:

- Nếu mỗi lần cập nhật tạo ra một trạng thái hoàn chỉnh có kích thước vừa phải, và việc đọc chủ yếu nạp toàn bộ trạng thái, ghi thay thế thường dễ hiểu và dễ phục hồi.
- Nếu tệp lớn, bản ghi có vị trí và kích thước ổn định, ứng dụng cần đọc hoặc sửa một vùng nhỏ, cập nhật tại chỗ có thể tiết kiệm I/O. Đổi lại, phải đầu tư cho khóa, checksum và phục hồi.
- Nếu cần giữ lịch sử, ghi tuần tự, truy vết hoặc phát lại thay đổi, ghi nối tiếp thường phù hợp. Cần có framing, checksum, quy tắc phục hồi và kế hoạch snapshot/compaction.
- Nếu nhiều tiến trình cùng ghi, hãy xác định một giao thức khóa được tất cả bên tuân thủ hoặc chuyển sang một writer duy nhất. Không dựa vào giả định rằng thao tác append hay một lần write tự động không thể bị xen kẽ.
- Nếu dữ liệu có giá trị cao, kết hợp mô hình ghi với kiểm soát toàn vẹn, backup và kiểm thử sự cố. Không có lựa chọn ghi nào tự thay thế được toàn bộ các lớp bảo vệ đó.

Ví dụ cho một ứng dụng quản lý đơn hàng: tệp cấu hình có thể được ghi thay thế; một chỉ mục có slot cố định có thể được cập nhật tại chỗ dưới khóa; các sự kiện tạo đơn, thanh toán và hoàn tiền có thể được ghi nối tiếp vào journal. Snapshot định kỳ giúp khôi phục trạng thái nhanh hơn, còn backup độc lập giúp phục hồi khi dữ liệu chính bị mất.

## 9. Kiểm thử các trường hợp quan trọng

Không chỉ kiểm thử trường hợp ghi thành công. Hãy chủ động kiểm tra:

- **Ghi thay thế:** dừng tiến trình trước khi ghi xong tệp tạm, sau force, ngay trước move và ngay sau move; xác minh tệp chính luôn ở một trạng thái có thể nhận diện và phục hồi.
- **Cập nhật tại chỗ:** mô phỏng lỗi giữa lúc ghi slot; chạy hai tiến trình cùng cập nhật; kiểm tra khóa, checksum, generation và khả năng phục hồi.
- **Ghi nối tiếp:** dừng tiến trình giữa header, payload và checksum; xác minh reader nhận diện phần đuôi chưa hoàn chỉnh; kiểm tra checksum sai và độ dài không hợp lệ.
- **Tài nguyên:** thử khi hết dung lượng, hết quyền ghi, thư mục bị đổi quyền hoặc tệp bị xóa trong lúc ứng dụng chạy.
- **Đồng thời:** chạy nhiều writer, reader và tác vụ compaction; xác minh không mất bản ghi, trùng sequence number hoặc đọc snapshot không nhất quán.
- **Khôi phục:** phục hồi từ backup trên một thư mục sạch, kiểm tra checksum, số bản ghi và trạng thái nghiệp vụ sau khi nạp.

Kiểm thử bằng cách ném IOException trong mã có ích nhưng chưa mô phỏng đầy đủ mất điện hoặc tiến trình bị hệ điều hành kết thúc. Với dữ liệu quan trọng, cần có kiểm thử crash/restart trên hệ thống tệp và môi trường triển khai mục tiêu. Ghi nhận rõ giới hạn của nền tảng, đặc biệt khi dùng ổ mạng, volume container hoặc thiết bị có bộ đệm ghi riêng.

## Kết luận

Ghi thay thế phù hợp khi cần công bố một trạng thái hoàn chỉnh; cập nhật tại chỗ phù hợp khi cần sửa vùng dữ liệu ổn định và có cơ chế khóa, kiểm tra, phục hồi; ghi nối tiếp phù hợp khi cần giữ lịch sử và ghi tuần tự. Lựa chọn tốt phụ thuộc vào cách ứng dụng đọc và thay đổi dữ liệu, số bên cùng ghi, yêu cầu phục hồi và đặc tính hệ thống tệp. Kết hợp đúng mô hình ghi với force, khóa, checksum, snapshot và backup sẽ giúp dữ liệu bền vững hơn khi ứng dụng gặp lỗi.
