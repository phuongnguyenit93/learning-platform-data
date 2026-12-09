# Chia nhật ký thành các phân đoạn

## 1. Vì sao cần chia append-only log thành phân đoạn?

Một append-only log ghi các bản ghi mới vào cuối tệp. Cách tổ chức này đơn giản khi log còn nhỏ, nhưng tệp có thể tăng liên tục trong suốt vòng đời ứng dụng. Một tệp duy nhất cuối cùng sẽ gây khó khăn cho vận hành và phục hồi:

- Khởi động lại phải quét một tệp rất lớn để tìm ranh giới hợp lệ cuối cùng.
- Backup một tệp đang được ghi cần phối hợp chặt với writer.
- Xóa dữ liệu cũ theo thời hạn có thể buộc phải viết lại hoặc sao chép phần còn giữ.
- Một lỗi ở vùng cuối tệp có thể làm chậm quá trình kiểm tra toàn bộ log.
- Một tệp quá lớn khó di chuyển, nén, lưu trữ lạnh hoặc truyền qua mạng.
- Việc xoay vòng và giữ log theo dung lượng cần có ranh giới quản lý rõ ràng.

**Log segmentation** chia luồng bản ghi thành nhiều tệp nhỏ hơn, gọi là segment. Mỗi segment chứa một khoảng bản ghi liên tiếp. Khi segment hiện tại đạt ngưỡng kích thước, thời gian hoặc số bản ghi, writer đóng segment đó và bắt đầu segment tiếp theo.

Ví dụ:

~~~text
segments/
  segment-000000000001.log
  segment-000000000002.log
  segment-000000000003.open
~~~

Hai tệp .log là các segment đã đóng (sealed). Tệp .open là segment hiện đang nhận bản ghi.

Chia segment không tự làm dữ liệu bền vững hơn. Ứng dụng vẫn cần framing cho từng record, checksum, chính sách force, khóa writer và quy trình phục hồi. Segmentation tổ chức vòng đời của log thành các đơn vị nhỏ, dễ kiểm tra và quản lý hơn.

## 2. Xác định ranh giới và danh tính của segment

Mỗi segment cần có danh tính ổn định, không phụ thuộc vào thời gian hệ thống có thể bị chỉnh lùi. Một lựa chọn là **segmentId tăng dần**:

- Segment đầu có ID 1.
- Segment kế tiếp có ID 2.
- ID không được tái sử dụng sau khi segment đã được công bố.
- Các tiến trình cùng ghi một kho phải cấp ID dưới cùng giao thức khóa.

Tên tệp có thể zero-pad để sắp xếp từ điển trùng với thứ tự số:

~~~text
segment-000000000001.log
segment-000000000002.log
segment-000000000003.open
~~~

Không nên chỉ dùng timestamp làm danh tính segment. Hai segment có thể được tạo trong cùng một đơn vị thời gian, đồng hồ có thể bị chỉnh lùi và nhiều máy có thể có clock khác nhau.

Một segment thường cần ghi metadata sau:

- Segment ID.
- Phiên bản định dạng.
- Sequence đầu tiên.
- Sequence cuối cùng khi đóng.
- Thời điểm tạo để quan sát và vận hành.
- Trạng thái open/sealed.
- Checksum hoặc digest theo chính sách kiểm soát toàn vẹn.

Sequence của record nên tăng liên tục trên toàn bộ log, không bắt đầu lại từ 1 trong từng segment. Nhờ vậy reader có thể phát hiện thiếu, trùng hoặc đảo thứ tự khi ghép các segment.

## 3. Cấu trúc thư mục và tên tệp

Một cấu trúc cơ bản:

~~~text
data/
  store.lock
  manifest.dat
  segments/
    segment-000000000041.log
    segment-000000000042.log
    segment-000000000043.open
    .segment-000000000044.tmp
~~~

Vai trò:

| Thành phần | Mục đích |
| --- | --- |
| store.lock | Lock file ổn định để điều phối writer và thao tác quản trị |
| manifest.dat | Metadata giúp tìm segment, sequence và checkpoint nhanh hơn |
| segments/*.log | Segment đã đóng, không còn append |
| segments/*.open | Segment đang hoạt động |
| segments/.*.tmp | Tệp tạm khi tạo hoặc chuyển đổi segment |

Lock file phải ổn định và không bị xóa hoặc thay thế trong lúc các tiến trình có thể truy cập kho. Không khóa trực tiếp segment sẽ được rename khi đóng; khóa cần gắn với một tệp riêng có vòng đời ổn định.

Mỗi segment mới nên được tạo với CREATE_NEW để tránh vô tình truncate một tệp có cùng ID. Nếu tên đã tồn tại, phải kiểm tra trạng thái kho và cấp ID khác theo quy trình phục hồi; không mở lại bằng TRUNCATE_EXISTING.

## 4. Header và footer của segment

Bên cạnh framing của từng record, segment có thể có header và footer riêng:

~~~text
+--------------------------------+
| Segment header                |
| magic / format version        |
| segment ID / first sequence   |
| creation metadata / checksum  |
+--------------------------------+
| Record 1                       |
+--------------------------------+
| Record 2                       |
+--------------------------------+
| ...                            |
+--------------------------------+
| Record N                       |
+--------------------------------+
| Segment footer / seal         |
| last sequence / record count  |
| digest / sealed marker        |
+--------------------------------+
~~~

**Header** cho biết reader đang đọc segment nào và cách diễn giải nội dung. Header nên có magic, version, segment ID và sequence đầu tiên dự kiến. Có thể thêm checksum để phát hiện header bị hỏng.

**Footer** đánh dấu segment đã được đóng có chủ đích. Nó có thể chứa sequence cuối, số record, byte count và digest của nội dung. Reader có thể so sánh footer với kết quả scan thực tế.

Segment .open không có footer sealed. Khi xoay vòng, writer ghi footer, force và đổi tên segment thành .log. Reader chỉ coi .log là segment đã đóng nếu footer và toàn bộ record đều hợp lệ.

Footer không thay thế checksum của từng record. Footer kiểm tra tổng thể segment; record checksum giúp xác định vị trí lỗi và ranh giới từng bản ghi.

## 5. Chọn ngưỡng xoay vòng

Segment có thể được đóng khi đạt một hoặc nhiều ngưỡng:

- **Kích thước:** tổng byte segment đạt maxSegmentBytes.
- **Thời gian:** segment hoạt động quá maxSegmentAge.
- **Số bản ghi:** số record đạt maxRecordsPerSegment.
- **Sự kiện vận hành:** backup, checkpoint, snapshot hoặc yêu cầu quản trị.
- **Điều kiện dung lượng:** cần tạo segment mới trên volume còn đủ chỗ.

Thực tế thường kết hợp ngưỡng:

~~~text
rotate khi:
  currentBytes >= maxSegmentBytes
  HOẶC nextRecordBytes > maxSegmentBytes - currentBytes
  HOẶC currentAge >= maxSegmentAge và segment không rỗng
  HOẶC currentRecordCount >= maxRecordsPerSegment
~~~

Kiểm tra kích thước trước khi append giúp tránh segment vượt ngưỡng chỉ vì một record mới. Nếu một record riêng lẻ lớn hơn maxSegmentBytes, cần chọn chính sách rõ:

- Từ chối record nếu vượt giới hạn định dạng.
- Cho phép một segment chứa duy nhất record lớn và ghi nhận ngoại lệ.
- Dùng ngưỡng segment lớn hơn giới hạn payload tối đa.

Không được chia đôi một record qua hai segment nếu định dạng không được thiết kế để hỗ trợ việc đó. Một record phải nằm trọn trong một segment.

Khi tính ngưỡng, dùng phép so sánh tránh tràn số thay vì cộng hai giá trị long một cách mù quáng. Trước hết xác minh currentBytes không âm và không vượt maxSegmentBytes, sau đó so sánh nextRecordBytes với phần dung lượng còn lại.

## 6. Chọn kích thước segment theo workload

Segment quá nhỏ làm tăng số lượng tệp, chi phí metadata thư mục, số lần mở/đóng và lượng manifest cần quản lý. Segment quá lớn làm tăng thời gian scan, backup, restore và lượng dữ liệu cần kiểm tra khi phục hồi.

Cần cân nhắc:

- Tốc độ ghi trung bình và đỉnh.
- Kích thước record trung bình và lớn nhất.
- Thời gian phục hồi mục tiêu.
- Chu kỳ backup và thời gian lưu giữ.
- Khả năng của filesystem khi có nhiều tệp.
- Chi phí nén, checksum và truyền segment.
- Dung lượng đĩa và chính sách retention.

Ví dụ, 256 MiB, 1 GiB hoặc 4 GiB có thể là các điểm bắt đầu để benchmark, không phải kích thước chuẩn áp dụng cho mọi ứng dụng.

Nếu log ghi 20 MiB mỗi giây, segment 1 GiB sẽ đầy trong khoảng 51 giây khi tải liên tục. Nếu tốc độ ghi chỉ 100 KiB mỗi giây, cùng segment có thể mất nhiều giờ mới đầy. Vì vậy, ngưỡng thời gian có thể cần thiết khi muốn tạo ranh giới backup định kỳ.

## 7. Xoay vòng theo thời gian

Xoay vòng theo thời gian hữu ích khi hệ thống cần segment theo giờ/ngày hoặc cần giới hạn thời gian giữ dữ liệu trong segment đang mở.

Không nên tạo một segment mới mỗi khi timer chạy nếu không có record mới. Có thể lưu openedAt hoặc lastAppendAt, rồi chỉ rotate khi segment không rỗng và đã vượt thời gian quy định.

Thời gian tạo segment phục vụ phân loại và vận hành; segment ID vẫn là danh tính thứ tự chính. Không nên dùng timestamp để suy ra sequence hoặc xác định segment nào phải được replay trước.

Đồng hồ hệ thống có thể thay đổi do NTP, chỉnh giờ thủ công hoặc reboot. Nếu đo tuổi segment trong một tiến trình đang chạy, có thể dùng monotonic clock như System.nanoTime() cho khoảng thời gian; thời điểm lịch vẫn dùng để ghi metadata quan sát.

Giá trị nanoTime chỉ có ý nghĩa khi so sánh các lần đọc trong cùng môi trường chạy; không lưu nó làm timestamp tuyệt đối và không so sánh giá trị nanoTime giữa các lần khởi động JVM.

## 8. Thứ tự xoay vòng an toàn

Một giao thức rollover cần bảo đảm segment cũ được đóng hoàn chỉnh trước khi segment mới trở thành nơi ghi hiện hành.

Trình tự khái quát:

~~~text
Ngừng nhận append vào segment cũ
          |
          v
Ghi footer / seal marker
          |
          v
force(true) segment cũ
          |
          v
Đóng channel cũ
          |
          v
ATOMIC_MOVE .open -> .log
          |
          v
Đồng bộ thư mục nếu nền tảng hỗ trợ
          |
          v
Tạo segment .open mới bằng CREATE_NEW
          |
          v
Ghi header và force(true)
          |
          v
Đồng bộ thư mục nếu nền tảng hỗ trợ
          |
          v
Cập nhật active segment và tiếp tục append
~~~

Các nguyên tắc:

1. Chỉ một writer được phép rollover tại một thời điểm.
2. Không ghi thêm record vào segment sau khi footer seal đã được ghi.
3. Không đổi tên segment trước khi footer và nội dung đã được force theo chính sách.
4. Tạo segment mới với ID lớn hơn và header hợp lệ.
5. Chỉ tiếp tục nhận append sau khi segment mới sẵn sàng.
6. Nếu atomic move là yêu cầu bắt buộc nhưng provider không hỗ trợ, báo lỗi và dừng rollover an toàn.

Atomic move thay đổi tên tệp theo một bước nếu provider hỗ trợ. Nó không tự đồng bộ metadata thư mục. Nếu yêu cầu sống sót qua mất điện bao gồm cả việc tạo, rename hoặc xóa entry thư mục, cần cơ chế đồng bộ thư mục phù hợp nền tảng. Java SE không cung cấp bảo đảm fsync thư mục portable cho mọi provider.

## 9. Ví dụ Java cho quy trình rollover

Ví dụ dưới đây tập trung vào thứ tự thao tác. Các hàm encodeSeal(), encodeHeader() và writeFully() là helper của định dạng log; syncDirectoryIfSupported() là phần triển khai riêng theo nền tảng.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.Locale;

final class SegmentRotator {
    private FileChannel activeChannel;
    private Path activePath;
    private final Path segmentDirectory;

    SegmentRotator(
            FileChannel activeChannel,
            Path activePath,
            Path segmentDirectory) {
        this.activeChannel = activeChannel;
        this.activePath = activePath;
        this.segmentDirectory = segmentDirectory;
    }

    void rotate(
            long currentSegmentId,
            long nextSegmentId,
            long lastSequence,
            long recordCount) throws IOException {

        if (nextSegmentId <= currentSegmentId) {
            throw new IOException("Segment ID mới phải tăng");
        }
        if (recordCount <= 0) {
            throw new IOException("Không rollover segment rỗng");
        }
        if (lastSequence == Long.MAX_VALUE) {
            throw new IOException("Sequence đã đạt giới hạn long");
        }

        Path sealedPath = segmentDirectory.resolve(
                String.format(Locale.ROOT, "segment-%012d.log", currentSegmentId));
        Path nextPath = segmentDirectory.resolve(
                String.format(Locale.ROOT, "segment-%012d.open", nextSegmentId));

        // ID phải được cấp dưới khóa độc quyền; không ghi đè segment đã tồn tại.
        if (Files.exists(sealedPath) || Files.exists(nextPath)) {
            throw new IOException("Segment đích đã tồn tại; cần recovery/cấp ID khác");
        }

        // 1. Đóng nội dung segment hiện tại.
        ByteBuffer footer = encodeSeal(lastSequence, recordCount);
        writeFully(activeChannel, footer);
        activeChannel.force(true);
        activeChannel.close();

        // 2. Công bố segment cũ dưới tên sealed.
        try {
            Files.move(
                    activePath,
                    sealedPath,
                    StandardCopyOption.ATOMIC_MOVE);
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException("Không hỗ trợ atomic segment rollover", e);
        }
        syncDirectoryIfSupported(segmentDirectory);

        // 3. Tạo segment mới mà không ghi đè tệp có sẵn.
        try (FileChannel next = FileChannel.open(
                nextPath,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {
            writeFully(next, encodeHeader(nextSegmentId, lastSequence + 1));
            next.force(true);
        }
        syncDirectoryIfSupported(segmentDirectory);

        // 4. Nếu dùng manifest, cập nhật manifest nguyên tử tại đây.
        // Chỉ chuyển active pointer và nhận append sau khi metadata đã được công bố.
        activePath = nextPath;
        activeChannel = FileChannel.open(
                nextPath,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
        activeChannel.position(activeChannel.size());
    }

    // Các helper này phụ thuộc định dạng record/segment và nền tảng.
    private static ByteBuffer encodeSeal(long lastSequence, long recordCount) {
        throw new UnsupportedOperationException("Cài đặt theo segment format");
    }

    private static ByteBuffer encodeHeader(long segmentId, long firstSequence) {
        throw new UnsupportedOperationException("Cài đặt theo segment format");
    }

    private static void writeFully(FileChannel channel, ByteBuffer buffer)
            throws IOException {
        int zeroWrites = 0;
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                if (++zeroWrites > 16) {
                    throw new IOException("Không có tiến triển khi ghi segment");
                }
                Thread.yield();
                continue;
            }
            zeroWrites = 0;
        }
    }

    private static void syncDirectoryIfSupported(Path directory)
            throws IOException {
        // Cần triển khai và kiểm thử theo filesystem/provider mục tiêu.
    }
}
~~~

Đây là skeleton minh họa thứ tự rollover, không phải một lớp hoàn chỉnh để đưa thẳng vào production. Ví dụ yêu cầu segment hiện tại có ít nhất một record và kiểm tra overflow của sequence; tên tệp dùng Locale.ROOT để không phụ thuộc locale của máy. Trong triển khai thực tế cần xử lý cả lỗi sau khi channel cũ đã đóng, lỗi move, lỗi tạo segment mới và trường hợp khởi động lại giữa các bước. Nếu lỗi xảy ra sau khi channel cũ đóng, writer phải dừng và chạy recovery; không tiếp tục dùng object SegmentRotator với activeChannel đã đóng hoặc activePath cũ. Mọi thao tác này phải nằm dưới cùng giao thức khóa kho dữ liệu.

## 10. Manifest và chỉ mục segment

Khi số lượng segment lớn, ứng dụng có thể dùng manifest để tránh quét toàn bộ thư mục mỗi lần khởi động.

Manifest có thể chứa:

- Segment ID nhỏ nhất còn được giữ.
- Segment ID lớn nhất đã seal.
- Segment ID hiện hành.
- Sequence đầu và cuối của mỗi segment.
- Kích thước segment.
- Checksum hoặc digest.
- Checkpoint replay.
- Phiên bản manifest.

Manifest là metadata để tăng tốc tra cứu. Cần xác định nó là nguồn sự thật hay chỉ là cache có thể dựng lại.

Một chính sách an toàn thường coi segment đã xác minh là nguồn dữ liệu chính, còn manifest có thể được tái tạo bằng cách quét thư mục. Nếu manifest hỏng hoặc cũ, ứng dụng scan segment và xây lại.

Nếu manifest là nguồn sự thật bắt buộc, phải thiết kế transaction/commit protocol để cập nhật segment và manifest theo thứ tự. Không được ghi manifest trỏ đến segment mới trước khi segment đó đã được tạo và force thành công.

Có thể ghi manifest mới vào tệp tạm, force, rồi atomic move thay thế manifest cũ. Metadata thư mục sau move vẫn cần được xem xét theo yêu cầu durability.

Với retention, nếu manifest là nguồn sự thật, hãy công bố manifest mới đã loại các segment hết hạn trước khi xóa những tệp đó. Nếu crash xảy ra sau cập nhật manifest nhưng trước khi xóa, các tệp dư có thể được nhận diện là orphan và dọn sau. Nếu xóa trước rồi mới cập nhật manifest, manifest có thể trỏ đến segment không còn tồn tại. Nếu manifest chỉ là cache có thể dựng lại, vẫn cần checkpoint hoặc metadata retention bền vững để recovery không đưa các segment đã hết hạn trở lại tập replay.

## 11. Phục hồi khi crash giữa rollover

Rollover gồm nhiều bước nên cần quy tắc xử lý mọi điểm dừng:

| Điểm crash | Trạng thái có thể gặp | Cách phục hồi |
| --- | --- | --- |
| Trong lúc ghi footer | .open có thể có footer dở dang | Scan record; xác định ranh giới hợp lệ, không coi segment đã sealed |
| Sau force footer, trước rename | .open có footer hợp lệ | Xác minh rồi tiếp tục rename hoặc hoàn tất rollover |
| Sau rename, trước sync thư mục | .log có thể nhìn thấy; độ bền entry phụ thuộc filesystem | Scan lại thư mục và kiểm tra footer |
| Sau rename, trước khi tạo segment mới | Có sealed segment nhưng chưa có active segment | Tạo segment ID tiếp theo sau khi phục hồi |
| Trong lúc ghi header segment mới | .open mới có thể chưa đủ header | Quarantine/điều tra hoặc tái tạo theo chính sách, không append mù |
| Sau force header, trước sync thư mục | Header đã được yêu cầu đồng bộ nhưng entry thư mục có thể chưa bền | Scan và xác minh tên segment sau reboot |
| Sau khi tạo segment mới | Có .log cũ và .open mới | Kiểm tra sequence liên tục rồi tiếp tục |

Không nên chỉ dựa vào tên .open hoặc .log để kết luận nội dung hợp lệ. Reader phải kiểm tra header, record, footer và sequence.

Nếu tìm thấy nhiều .open, cần dừng ghi và chạy recovery có kiểm soát. Không tự chọn tệp có timestamp mới nhất rồi bỏ các tệp còn lại; chúng có thể chứa record đã được ghi hoặc là dấu vết của lần rollover lỗi.

## 12. Quét và xác minh các segment khi khởi động

Quá trình recovery nên làm dưới khóa độc quyền để không có writer khác thay đổi thư mục hoặc segment trong lúc quét.

Một trình tự phổ biến:

1. Liệt kê các tệp segment theo ID số.
2. Kiểm tra tên và ID không trùng.
3. Đọc header và xác minh magic/version/segment ID.
4. Quét từng record, xác minh length, checksum, marker và sequence.
5. Với segment .log, yêu cầu footer sealed hợp lệ.
6. Với segment .open, xác định record hợp lệ cuối và trạng thái tail.
7. Kiểm tra sequence liên tục giữa các segment.
8. Xác định segment nào có thể tiếp tục append.
9. Xây lại manifest nếu manifest thiếu hoặc không nhất quán.
10. Chỉ sau khi recovery hoàn tất mới mở writer.

Segment .log đã sealed mà thiếu footer là dấu hiệu cần điều tra. Segment .open có tail bị cắt cụt có thể được truncate về record hợp lệ cuối nếu chính sách cho phép và không có writer hoạt động.

Nếu sequence bị nhảy, trùng hoặc segment ID bị trùng, không tự động bỏ qua. Cần giữ bằng chứng, đối chiếu checkpoint/backup và áp dụng chính sách phục hồi đã định.

## 13. Reader đọc qua nhiều segment

Reader cần duyệt segment theo ID tăng dần, sau đó duyệt record theo sequence. Không nên sắp xếp chỉ theo thời gian sửa tệp vì timestamp có thể thay đổi khi copy/restore.

Một reader có thể:

- Đọc các segment sealed trước, vì nội dung của chúng không còn thay đổi.
- Đọc segment active đến một offset snapshot đã xác định.
- Dùng shared lock hoặc giao thức snapshot để tránh đọc phần đang được writer ghi.
- Kiểm tra sequence và checksum trong suốt quá trình replay.

Nếu reader đang chạy trong khi writer rollover, nó có thể thấy tên segment đổi từ .open sang .log. Reader nên dùng một snapshot danh sách segment hoặc phối hợp bằng lock/manifest generation để không bỏ sót hoặc đọc lặp segment.

Reader đã mở channel tới segment cũ có thể tiếp tục dùng file handle đó sau rename tùy nền tảng. Không nên dựa vào hành vi này như một hợp đồng portable; quản lý vòng đời reader và segment cần được định nghĩa rõ.

## 14. Backup và snapshot theo segment

Segment sealed là đơn vị backup thuận tiện vì nội dung không còn thay đổi. Có thể sao chép các segment đã đóng mà không cần chặn writer lâu, miễn là chúng chưa bị retention xóa.

Segment active vẫn đang thay đổi. Có một số lựa chọn:

- Giữ shared/exclusive lock trong lúc copy.
- Ghi nhận committed offset rồi copy đúng phần đã commit theo định dạng hỗ trợ.
- Thực hiện rollover để đóng active segment, sau đó backup segment sealed.
- Tạo snapshot nhất quán bằng cơ chế riêng của ứng dụng hoặc filesystem.

Một backup nhất quán cần cả metadata để biết thứ tự và ranh giới replay. Không chỉ sao chép các file .log mà bỏ manifest/checkpoint nếu quá trình restore phụ thuộc chúng; ngược lại, nếu manifest có thể dựng lại, cần ghi rõ cách rebuild.

Khi sao chép segment, có thể xác minh kích thước và checksum sau khi copy. Nên thử restore định kỳ trên thư mục riêng và replay log để chứng minh backup sử dụng được.

## 15. Retention và xóa segment cũ

Retention thường dựa trên thời gian hoặc dung lượng:

- Giữ segment trong N ngày.
- Giữ tối đa M GiB.
- Giữ ít nhất K segment gần nhất.
- Giữ tất cả segment cần thiết để replay từ checkpoint gần nhất.

Không nên xóa segment chỉ vì nó cũ. Trước khi xóa, phải xác minh checkpoint/snapshot mới hơn đã được tạo, force và kiểm tra thành công. Nếu xóa segment cần thiết cho replay, kho dữ liệu có thể không phục hồi được trạng thái hiện tại.

Một quy trình retention an toàn:

1. Tạo checkpoint/snapshot mới.
2. Force và công bố checkpoint.
3. Xác minh checkpoint có thể đọc và replay.
4. Tính tập segment không còn cần thiết.
5. Cập nhật manifest hoặc metadata retention theo giao thức.
6. Xóa các segment cũ dưới khóa quản trị phù hợp.
7. Đồng bộ metadata thư mục nếu yêu cầu durability cần và nền tảng hỗ trợ.

Không xóa segment active. Không xóa segment mà một reader hoặc backup job vẫn đang sử dụng. Có thể dùng reference count trong ứng dụng hoặc giao thức lease/lock riêng cho tác vụ đọc và xóa.

## 16. Nén, mã hóa và lưu trữ lạnh

Segment sealed là ứng viên phù hợp để nén hoặc mã hóa vì không còn append. Có thể xử lý theo quy trình:

1. Đọc segment sealed và xác minh footer.
2. Nén hoặc mã hóa sang tệp tạm mới.
3. Ghi metadata cho biết codec, key version và checksum.
4. Force tệp kết quả.
5. Atomic move sang tên chính thức.
6. Cập nhật manifest.
7. Chỉ xóa bản cũ sau khi bản mới được xác minh và backup theo chính sách.

Không nén segment .open trực tiếp khi writer vẫn hoạt động. Nếu cần nén active segment, hãy rollover trước để tạo một segment sealed.

Khi mã hóa, cần lưu nonce/IV, thuật toán và phiên bản khóa theo định dạng. Việc xoay vòng khóa phải giữ khả năng giải mã các segment cũ hoặc có quy trình re-encryption rõ ràng.

## 17. Nhiều writer và khóa khi rollover

Rollover thay đổi active segment, manifest và tên tệp. Vì vậy, thao tác này cần cùng giao thức khóa với append.

Một writer duy nhất là mô hình đơn giản nhất:

~~~text
Caller A ----+
Caller B ----+--> Queue --> Single log writer
Caller C ----+                  |
                                 +--> append record
                                 |
                                 +--> check thresholds
                                 |
                                 +--> seal / force / rename
                                 |
                                 +--> create next segment
~~~

Nếu nhiều process cùng ghi, cần khóa trong JVM và FileLock trên lock file ổn định. Vùng tới hạn phải bao gồm:

- Xác định active segment.
- Kiểm tra ngưỡng rollover.
- Cấp segment ID mới.
- Cấp sequence record.
- Ghi record hoặc seal footer.
- Force và rename.
- Cập nhật manifest/active pointer.

Không khóa trực tiếp segment đang được rename. Lock file riêng phải giữ nguyên đối tượng tệp qua mọi lần rollover.

## 18. Theo dõi vận hành

Các metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| active_segment_id | Segment đang nhận append |
| active_segment_bytes | Kích thước segment active |
| active_segment_age_seconds | Tuổi segment active |
| segments_total | Tổng số segment hiện có |
| sealed_segments_total | Số segment đã đóng |
| rollover_total | Số lần rollover |
| rollover_duration_ms | Thời gian đóng và tạo segment |
| rollover_errors_total | Số lỗi rollover |
| oldest_segment_age_seconds | Tuổi segment cũ nhất |
| recovery_scan_duration_ms | Thời gian scan khi khởi động |
| recovery_truncated_bytes | Số byte tail bị loại bỏ theo chính sách |
| retention_deleted_segments_total | Số segment đã xóa |
| manifest_rebuild_total | Số lần phải dựng lại manifest |

Cảnh báo khi:

- Segment active vượt ngưỡng mà chưa rollover.
- Có nhiều hơn một segment .open.
- Segment ID hoặc sequence bị trùng/nhảy.
- Rollover lỗi liên tục.
- Dung lượng thư mục gần đầy.
- Retention không thể xóa vì reader/backup còn giữ segment.
- Recovery scan vượt thời gian khởi động cho phép.

## 19. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng timestamp làm ID duy nhất | Trùng tên hoặc thứ tự sai khi clock đổi | Dùng segment ID tăng dần |
| Không ghi header | Khó xác định version và danh tính segment | Có header cố định, được xác minh |
| Không có footer/seal | Không phân biệt rõ segment đóng và active | Ghi footer rồi force trước rename |
| Rename trước force | Tên sealed có thể công bố nội dung chưa đồng bộ | Force trước khi công bố |
| Xóa lock file | Các process có thể khóa hai đối tượng khác nhau | Giữ lock file ổn định |
| Tạo segment mới bằng truncate | Có thể ghi đè dữ liệu segment cũ | Dùng CREATE_NEW |
| Chỉ dùng manifest | Manifest hỏng làm mất khả năng tìm segment | Có thể rebuild từ segment hoặc backup manifest |
| Xóa segment trước checkpoint | Không replay được trạng thái hiện tại | Xác minh checkpoint trước retention |
| Backup segment active không phối hợp | Bản backup có thể kết thúc giữa record | Snapshot/lock/rollover hoặc committed offset |
| Có nhiều .open nhưng tự chọn một | Có thể bỏ sót dữ liệu | Dừng ghi và recovery có kiểm soát |
| Chia đôi một record qua hai segment | Reader khó xác định framing | Giữ mỗi record trọn trong một segment |
| Nén active segment | Writer và compressor tranh chấp dữ liệu | Chỉ xử lý segment sealed |
| Dựa vào timestamp sửa tệp để sắp thứ tự | Restore/copy có thể thay đổi timestamp | Sắp theo segment ID và sequence |

## 20. Kiểm thử segmentation và recovery

Một bộ kiểm thử nên bao gồm:

| Tình huống | Điều cần xác minh |
| --- | --- |
| Segment đạt ngưỡng byte | Rollover trước record tiếp theo theo chính sách |
| Segment đạt ngưỡng thời gian | Đóng segment không rỗng đúng hạn mục tiêu |
| Record lớn hơn ngưỡng segment | Áp dụng chính sách record lớn nhất quán |
| Rollover khi log rỗng | Không tạo chuỗi segment rỗng vô hạn |
| Crash trong lúc ghi footer | Segment .open được recovery đúng |
| Crash sau force, trước rename | Có thể hoàn tất seal sau khi xác minh |
| Crash sau rename, trước tạo segment mới | Tạo segment ID tiếp theo |
| Crash khi ghi header mới | Không append vào segment header dở dang |
| Nhiều .open | Recovery dừng và yêu cầu xử lý |
| Sequence qua ranh giới segment | Không trùng hoặc thiếu ngoài chính sách |
| Manifest hỏng | Rebuild từ segment đã xác minh |
| Backup/restore | Thứ tự replay và checkpoint chính xác |
| Retention | Không xóa segment cần cho recovery |
| Nén segment sealed | Nội dung sau giải nén khớp checksum |
| Hai writer rollover đồng thời | Chỉ một active segment và ID duy nhất |

Nên có fault injection tại từng bước rollover: sau footer write, sau force, sau close, sau rename, sau sync thư mục, sau tạo segment mới và sau force header. Sau mỗi lần mô phỏng crash, chạy recovery rồi xác minh mọi record đã xác nhận vẫn có thể replay.

Kill tiến trình chỉ kiểm tra process crash. Muốn kiểm tra power-loss durability phải dùng môi trường thử nghiệm có khả năng reset VM hoặc thiết bị và filesystem mục tiêu.

## 21. Quy trình triển khai tổng quát

Một kho append-only log có segmentation có thể vận hành theo quy trình:

1. Tạo thư mục segment và lock file ổn định.
2. Lấy khóa độc quyền khi khởi tạo hoặc recovery.
3. Quét segment, xác minh header/footer và sequence.
4. Xác định segment active hoặc tạo segment mới bằng CREATE_NEW.
5. Mở active segment và định vị EOF hợp lệ.
6. Mã hóa record, kiểm tra giới hạn và cấp sequence.
7. Nếu record kế tiếp vượt ngưỡng, rollover trước khi append.
8. Ghi đầy đủ record, checksum và commit marker.
9. Force theo chính sách durability rồi mới xác nhận caller.
10. Theo dõi ngưỡng size/time/count và lặp rollover khi cần.
11. Backup segment sealed và checkpoint theo lịch.
12. Retention chỉ xóa segment sau khi checkpoint được xác minh.
13. Khi shutdown, force dữ liệu pending và đóng active channel.
14. Khi khởi động lại, recovery trước khi nhận append mới.

## 22. Checklist trước khi đưa vào ứng dụng

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Segment ID có duy nhất và tăng dần không? | Không phụ thuộc timestamp |
| Tên active và sealed có rõ không? | .open và .log theo quy ước |
| Header có version và sequence đầu không? | Có thể xác minh segment |
| Footer có seal marker và sequence cuối không? | Biết segment đã đóng |
| Ngưỡng rollover gồm những gì? | Byte, thời gian, record count hoặc kết hợp |
| Record có nằm trọn trong một segment không? | Không cắt record tùy tiện |
| Rollover có force trước rename không? | Nội dung cũ được đồng bộ trước seal |
| Có dùng atomic move không? | Provider đã được kiểm thử |
| Metadata thư mục được xử lý thế nào? | Có cơ chế nền tảng nếu yêu cầu durability |
| Chỉ có một active segment không? | Recovery kiểm tra invariant này |
| Manifest có thể rebuild không? | Có nguồn dữ liệu và quy trình tái tạo |
| Backup có nhất quán không? | Segment sealed hoặc snapshot có lock |
| Retention có bảo vệ checkpoint không? | Không xóa dữ liệu cần replay |
| Nhiều writer được điều phối không? | Single writer hoặc lock protocol |
| Crash ở từng bước rollover đã được test chưa? | Có fault-injection và recovery verification |

Chia append-only log thành các segment tạo ra ranh giới quản lý rõ cho backup, replay, retention và phục hồi. Một thiết kế đáng tin cậy cần segment ID ổn định, header/footer có thể xác minh, rollover theo thứ tự force và công bố rõ ràng, cùng quy trình recovery cho mọi điểm crash. Khi phối hợp segment với record framing, khóa writer, manifest có thể dựng lại và checkpoint được xác minh, kho dữ liệu có thể tăng trưởng lâu dài mà vẫn giữ được khả năng kiểm soát và phục hồi.
