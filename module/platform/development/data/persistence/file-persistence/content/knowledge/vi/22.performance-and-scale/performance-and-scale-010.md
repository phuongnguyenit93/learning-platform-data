# Quản lý dung lượng trống và phần dự phòng cho ghi thay thế

Ghi thay thế an toàn thường cần tạo dữ liệu mới trước khi công bố nó. Trong lúc ghi, dữ liệu cũ vẫn phải tồn tại để reader tiếp tục sử dụng và để recovery có thể quay lại nếu thao tác thất bại. Vì vậy, một thao tác thay thế có thể cần nhiều dung lượng trống hơn kích thước cuối cùng của dữ liệu. Compaction, snapshot, rebuild index và migration cũng có đặc điểm tương tự: nguồn cũ và kết quả mới phải cùng tồn tại cho tới khi commit được xác minh.

Nếu chỉ kiểm tra dung lượng trống trước khi bắt đầu, nhiều writer có thể cùng nhìn thấy một con số đủ lớn rồi đồng thời chiếm hết phần còn lại. Một lần ghi có thể dừng giữa chừng vì hết dung lượng, để lại tệp tạm, journal chưa hoàn tất hoặc một generation chưa thể công bố. Thiết kế lưu trữ bền vững bằng tệp cần dự toán dung lượng đỉnh, giữ phần headroom cho recovery, đặt giới hạn cho công việc đồng thời và có cách xử lý ENOSPC mà không làm hỏng dữ liệu hiện hành.

Bài học này trình bày cách đo dung lượng bằng Java NIO, tính peak space cho replacement, compaction và backup, tổ chức reservation, thiết kế staging cùng filesystem, xử lý thiếu dung lượng và kiểm thử trên volume hoặc quota có giới hạn.

## 1. Dung lượng cuối cùng và dung lượng đỉnh

Dung lượng cuối cùng là lượng dữ liệu còn lại sau khi thao tác hoàn tất và cleanup được phép chạy. Dung lượng đỉnh là lượng không gian cần thiết tại thời điểm nhiều artifact cùng tồn tại.

Ví dụ, một file hiện hành có kích thước 8 GiB. Ứng dụng muốn tạo file thay thế 9 GiB. Trong lúc ghi file mới, file cũ vẫn còn nguyên. Thao tác cần ít nhất 9 GiB dung lượng mới, cộng journal, manifest, index tạm và headroom. Sau khi công bố file mới, file cũ mới có thể được cleanup nếu không còn reader hoặc backup nào cần nó.

~~~text
Trước khi thay thế:
  current.data       8 GiB

Trong lúc ghi:
  current.data       8 GiB
  replacement.tmp    9 GiB
  journal/metadata   0.2 GiB

Sau commit và cleanup:
  replacement.data   9 GiB
~~~

Trong ví dụ này, dữ liệu cuối cùng chỉ chiếm 9 GiB, nhưng thao tác phải có chỗ cho khoảng 17.2 GiB trước khi tính safety margin. Dự toán theo kích thước cuối cùng sẽ đánh giá thiếu gần một nửa nhu cầu đỉnh.

## 2. Những thao tác tạo nhu cầu dung lượng đỉnh

| Thao tác | Vì sao cần thêm dung lượng |
|---|---|
| Atomic replacement | File tạm phải được ghi xong trước khi thay file đích |
| Compaction | Segment/generation mới được tạo trong khi segment cũ còn được giữ |
| Snapshot | Snapshot mới cùng tồn tại với snapshot trước trong thời gian publish |
| Rebuild index | Index mới được xây trước khi thay index hiện hành |
| Schema migration | Dữ liệu đích có thể tồn tại song song với dữ liệu nguồn |
| Backup | Bản sao cần dung lượng riêng; backup cùng volume không bảo vệ khi volume hỏng |
| Journal/WAL | Log tăng trong khi transaction chưa checkpoint hoặc chưa cleanup |
| Recovery | Cần chỗ ghi marker, checkpoint, bản sao chẩn đoán hoặc dữ liệu redo |
| Reader retention | Generation cũ phải được giữ trong khi reader còn mở |

Không phải tất cả các thành phần đều nằm trên cùng volume. Hãy tính riêng theo từng FileStore hoặc quota. Nếu staging ở volume khác với file đích, việc move có thể trở thành copy và không còn bảo đảm atomic rename.

## 3. Công thức dự toán peak space

Với một thao tác ghi thay thế, có thể bắt đầu từ công thức:

~~~text
requiredPeak =
    replacementOutput
  + journalGrowth
  + manifestAndMetadata
  + temporaryIndexOrCheckpoint
  + concurrentWork
  + safetyHeadroom
~~~

Trong đó:

- replacementOutput: kích thước lớn nhất của file hoặc generation mới.
- journalGrowth: phần journal/WAL có thể tăng trước checkpoint hoặc cleanup.
- manifestAndMetadata: manifest, pointer, checksum, directory metadata và file phụ.
- temporaryIndexOrCheckpoint: index hoặc checkpoint mới nếu được tạo song song.
- concurrentWork: phần dung lượng đã dành cho các job khác trên cùng volume.
- safetyHeadroom: phần không gian không được dùng cho công việc thông thường, để xử lý recovery và biến động.

Với compaction, replacementOutput thường là toàn bộ generation đích, không chỉ phần dữ liệu tăng thêm. Nguồn cũ vẫn tồn tại tới khi generation mới được commit và không còn reader pin.

Nếu kích thước output phụ thuộc dữ liệu, dùng ước lượng bảo thủ hoặc giới hạn output. Không lấy tỷ lệ nén trung bình làm giới hạn cứng; dữ liệu xấu nhất có thể nén kém hơn dự kiến.

## 4. Tính dung lượng cho replacement đơn giản

Giả sử:

| Thành phần | Dung lượng |
|---|---:|
| File đích mới | 9 GiB |
| Journal tăng thêm | 128 MiB |
| Manifest và checksum | 8 MiB |
| Index tạm | 512 MiB |
| Safety headroom | 2 GiB |
| Tổng tối thiểu | khoảng 11.63 GiB |

File cũ không được cộng vào requiredPeak nếu đang tính lượng dung lượng trống cần có thêm, vì nó đã chiếm dung lượng trước khi thao tác bắt đầu. Tuy nhiên, file cũ vẫn phải được tính trong tổng sức chứa volume khi lập kế hoạch capacity toàn hệ thống.

Phân biệt hai câu hỏi:

- Volume còn bao nhiêu byte trống ngay bây giờ?
- Thao tác cần thêm bao nhiêu byte ngoài dữ liệu đã tồn tại?

Không cộng file cũ lần thứ hai vào free-space requirement, nhưng cũng không bỏ qua nó khi dự báo dung lượng tổng.

## 5. Compaction thường có peak space lớn hơn file cuối

Compaction đọc nhiều segment cũ và ghi generation mới. Trong thời gian build:

~~~text
segments cũ:  12 GiB
generation mới đang tạo: 10 GiB
index mới:     1 GiB
journal và metadata: 0.3 GiB
~~~

Generation mới có thể nhỏ hơn tổng segment cũ, nhưng volume vẫn phải giữ cả nguồn và đích cùng lúc. Sau khi CURRENT chuyển sang generation mới, segment cũ có thể còn cần cho reader đang chạy, snapshot retention, rollback hoặc backup.

Vì vậy, không giải phóng dung lượng cũ ngay sau khi move CURRENT. Cleanup phải dựa trên reader lease/pin, transaction state và retention policy. Nếu reader giữ memory mapping, việc file cũ còn được map cũng cần được tính đến.

## 6. Phân biệt free space, usable space và quota

Hệ thống tệp có nhiều con số dung lượng:

| Chỉ số | Ý nghĩa |
|---|---|
| Total space | Tổng dung lượng mà provider báo cho FileStore |
| Unallocated space | Dung lượng chưa được cấp phát trên filesystem |
| Usable space | Dung lượng provider báo là có thể dùng bởi JVM hiện tại |
| User/project quota | Giới hạn cấp phát cho user, group hoặc project |
| Container/ephemeral quota | Giới hạn do runtime hoặc nền tảng triển khai áp dụng |

Trong Java NIO, FileStore cung cấp getTotalSpace(), getUnallocatedSpace() và getUsableSpace(). getUsableSpace() thường là chỉ số phù hợp hơn cho admission check của ứng dụng vì nó phản ánh dung lượng provider cho biết JVM có thể sử dụng. Các giá trị vẫn là ảnh chụp tại thời điểm gọi và có thể thay đổi ngay sau đó.

Quota, container ephemeral storage, snapshot overhead và inode limit có thể không được biểu diễn đầy đủ bởi một con số FileStore duy nhất. Nếu triển khai có quota riêng, phải đọc quota từ nền tảng vận hành hoặc cấu hình giới hạn đó trong ứng dụng.

## 7. Đọc dung lượng bằng Java NIO

Files.getFileStore yêu cầu đường dẫn tồn tại. Khi thư mục đích chưa được tạo, hãy dùng thư mục cha hiện có trên cùng volume để kiểm tra:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

record SpaceSnapshot(
        long totalBytes,
        long usableBytes,
        long unallocatedBytes) {
}

static SpaceSnapshot readSpace(Path existingDirectory)
        throws IOException {
    if (!Files.isDirectory(existingDirectory)) {
        throw new IOException(
                "Đường dẫn kiểm tra phải là thư mục tồn tại");
    }

    FileStore store = Files.getFileStore(existingDirectory);
    return new SpaceSnapshot(
            store.getTotalSpace(),
            store.getUsableSpace(),
            store.getUnallocatedSpace());
}
~~~

Không giả định usableBytes luôn bằng unallocatedBytes. Nếu provider không lấy được một giá trị, kết quả có thể không hữu ích cho quyết định an toàn. Hãy coi giá trị không xác định hoặc bằng 0 là lý do để từ chối công việc có yêu cầu dung lượng lớn hoặc chuyển sang cơ chế kiểm tra phù hợp của nền tảng.

Đường dẫn kiểm tra phải nằm trên cùng FileStore với staging và file đích. Dùng một thư mục tạm ở volume khác sẽ cho kết quả sai về dung lượng cần thiết.

## 8. Kiểm tra phép cộng và giới hạn số byte

Kích thước file và dung lượng được biểu diễn bằng long. Khi cộng nhiều thành phần, phải phát hiện overflow:

~~~java
import java.io.IOException;

record SpaceBudget(
        long replacementBytes,
        long journalBytes,
        long metadataBytes,
        long temporaryIndexBytes,
        long concurrentBytes,
        long safetyHeadroomBytes) {

    SpaceBudget {
        if (replacementBytes < 0
                || journalBytes < 0
                || metadataBytes < 0
                || temporaryIndexBytes < 0
                || concurrentBytes < 0
                || safetyHeadroomBytes < 0) {
            throw new IllegalArgumentException(
                    "Dung lượng dự toán không được âm");
        }
    }

    long requiredBytes() throws IOException {
        try {
            long total = Math.addExact(
                    replacementBytes, journalBytes);
            total = Math.addExact(total, metadataBytes);
            total = Math.addExact(total, temporaryIndexBytes);
            total = Math.addExact(total, concurrentBytes);
            return Math.addExact(total, safetyHeadroomBytes);
        } catch (ArithmeticException e) {
            throw new IOException(
                    "Tổng dung lượng dự toán bị overflow", e);
        }
    }
}
~~~

Không dùng phép cộng long thông thường rồi kiểm tra kết quả âm sau đó; overflow có thể làm số dương rất lớn trở thành số âm và khiến admission check chấp nhận nhầm.

concurrentBytes là phần công việc đồng thời chưa được phản ánh trong một reservation ledger khác. Nếu budget manager đã cộng reservation của mọi job đang chạy, không đưa cùng số byte vào concurrentBytes lần nữa; nếu không, capacity sẽ bị tính trùng.

## 9. Admission check trước khi bắt đầu

Một lần kiểm tra đơn giản:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void requireSpace(
        Path stagingDirectory,
        SpaceBudget budget) throws IOException {

    long required = budget.requiredBytes();
    long usable = Files.getFileStore(stagingDirectory)
            .getUsableSpace();

    if (usable <= 0 || usable < required) {
        throw new IOException(
                "Không đủ dung lượng: usable=" + usable
                + ", required=" + required);
    }
}
~~~

Đây chỉ là bước admission ban đầu. Nó không khóa dung lượng trên filesystem và không bảo đảm lần ghi sau đó sẽ thành công. Một process khác, log hệ thống hoặc người vận hành có thể tiêu thụ dung lượng sau khi check. Vì vậy, cần reservation trong ứng dụng, safety headroom và xử lý lỗi ghi thực tế.

## 10. Kiểm tra free space có race condition

Hai writer có thể cùng đọc usable space:

~~~text
Volume usable: 10 GiB

Writer A cần 7 GiB -> check PASS
Writer B cần 6 GiB -> check PASS

A ghi 7 GiB
B ghi 6 GiB
Tổng nhu cầu: 13 GiB -> ENOSPC
~~~

Mỗi lần check riêng lẻ đều đúng tại thời điểm đọc. Sai lầm là xem kết quả check như một reservation.

Admission control phải tính cả công việc đã được nhận nhưng chưa ghi hết. Trong cùng JVM, dùng một budget manager được chia sẻ giữa mọi writer. Nếu có nhiều process, cần một reservation ledger chung hoặc một service điều phối và khóa liên tiến trình.

## 11. Reservation cho các writer đồng thời

Giả sử:

- U là usable space hiện tại.
- H là safety headroom cần giữ lại.
- R là tổng reservation còn chưa được tiêu thụ của các job đã nhận.
- B là reservation mới.

Chỉ nhận job mới khi:

~~~text
U >= H + R + B
~~~

Reservation phải được giữ cho tới khi job commit hoặc abort và đã giải phóng phần staging không còn cần thiết. Khi một phần dung lượng đã thực sự được cấp phát và con số usable space phản ánh phần giảm đó, manager giảm reservation còn lại tương ứng để tránh tính cùng một phần dung lượng hai lần. Nếu job tăng kích thước vượt dự toán, nó phải xin thêm reservation trước khi ghi thêm.

Một budget manager trong JVM có thể dùng synchronized hoặc lock để cập nhật R một cách nguyên tử. Tất cả writer phải đi qua cùng manager. Nếu mỗi component tự tạo manager riêng, race condition vẫn tồn tại.

## 12. Ví dụ reservation trong một JVM

Đoạn code minh họa quản lý phần dung lượng đã hứa cho các job trong một process:

~~~java
import java.io.IOException;

final class InProcessSpaceBudget {
    private long reservedBytes;
    private final long safetyHeadroomBytes;

    InProcessSpaceBudget(long safetyHeadroomBytes) {
        if (safetyHeadroomBytes < 0) {
            throw new IllegalArgumentException();
        }
        this.safetyHeadroomBytes = safetyHeadroomBytes;
    }

    synchronized Reservation reserve(
            long usableBytes,
            long requestedBytes) throws IOException {
        if (usableBytes < 0 || requestedBytes <= 0) {
            throw new IllegalArgumentException();
        }

        final long required;
        try {
            required = Math.addExact(
                    Math.addExact(
                            reservedBytes,
                            safetyHeadroomBytes),
                    requestedBytes);
        } catch (ArithmeticException e) {
            throw new IOException("Reservation bị overflow", e);
        }

        if (usableBytes < required) {
            throw new IOException("Không đủ headroom cho job mới");
        }

        reservedBytes = Math.addExact(
                reservedBytes, requestedBytes);
        return new Reservation(this, requestedBytes);
    }

    private synchronized void release(long bytes) {
        reservedBytes -= bytes;
        if (reservedBytes < 0) {
            throw new IllegalStateException(
                    "Reservation accounting bị âm");
        }
    }

    private synchronized void consume(long bytes) {
        reservedBytes -= bytes;
        if (reservedBytes < 0) {
            throw new IllegalStateException(
                    "Reservation accounting bị âm");
        }
    }

    static final class Reservation implements AutoCloseable {
        private InProcessSpaceBudget owner;
        private long remainingBytes;

        private Reservation(
                InProcessSpaceBudget owner, long bytes) {
            this.owner = owner;
            this.remainingBytes = bytes;
        }

        public synchronized void consume(long allocatedBytes) {
            if (owner == null
                    || allocatedBytes < 0
                    || allocatedBytes > remainingBytes) {
                throw new IllegalArgumentException(
                        "Phần dung lượng tiêu thụ không hợp lệ");
            }
            owner.consume(allocatedBytes);
            remainingBytes -= allocatedBytes;
        }

        @Override
        public synchronized void close() {
            if (owner != null) {
                owner.release(remainingBytes);
                remainingBytes = 0;
                owner = null;
            }
        }
    }
}
~~~

Đây là ví dụ cho một JVM. Gọi consume chỉ sau khi xác minh dung lượng đã thực sự được cấp phát và đã được phản ánh trong lần đo usable space tiếp theo; không dùng số byte logic của sparse file làm số byte đã tiêu thụ vật lý. Ứng dụng thật cần xử lý crash của process, job bị treo, tăng/giảm reservation và trạng thái transaction. Reservation trong heap mất khi process dừng; với nhiều process, phải có ledger bền vững hoặc coordinator chung.

## 13. Reservation liên tiến trình

Nếu nhiều JVM cùng ghi một volume, một local lock không đủ. Có thể dùng:

- Một service quản lý capacity cho toàn bộ writer.
- Một reservation file/ledger được cập nhật dưới stable FileLock.
- Một queue có concurrency limit và worker sở hữu duy nhất volume.
- Partition storage theo quota riêng để các job không tranh cùng một budget.

Ledger cần lưu reservation ID, transaction ID, volume ID, byte count, thời điểm tạo và trạng thái. Khi recovery, không xóa reservation chỉ vì process owner không còn chạy; trước tiên phải xác minh transaction đã commit, abort hay còn staging cần xử lý.

Không dùng tên đường dẫn làm volume identity duy nhất. Hai mount point có thể trỏ cùng filesystem, hoặc cùng một đường dẫn có thể được remount. Dùng volume identity do môi trường triển khai cung cấp hoặc cấu hình rõ ràng.

## 14. Chọn safety headroom

Safety headroom là phần dung lượng dành riêng cho hoạt động ngoài luồng ghi bình thường:

- Ghi journal hoặc recovery marker.
- Tạo checkpoint nhỏ.
- Ghi log chẩn đoán và manifest.
- Hoàn tất cleanup tệp tạm.
- Duy trì hoạt động của service trong lúc dừng nhận job mới.

Không có một tỷ lệ phần trăm đúng cho mọi hệ thống. Chọn headroom dựa trên:

1. Kích thước tối đa của recovery metadata.
2. Tốc độ tăng log khi service chuyển sang read-only.
3. Số transaction có thể đang ở trạng thái PREPARED.
4. Kích thước lớn nhất của thao tác cleanup.
5. Biến động dung lượng do hệ thống hoặc tenant khác.
6. RPO/RTO và cách phục hồi đã diễn tập.

Headroom cần là một cấu hình có đơn vị byte rõ ràng, có metric và có cảnh báo. Không đặt giá trị nhỏ chỉ để tăng throughput.

## 15. Ngưỡng dừng và ngưỡng tiếp tục

Có thể dùng hai ngưỡng để điều tiết:

- Ngưỡng dừng (stop threshold): khi usable space xuống dưới ngưỡng này, ngừng nhận job nặng hoặc giảm concurrency.
- Ngưỡng tiếp tục (resume threshold): chỉ mở lại admission khi dung lượng đã tăng vượt ngưỡng cao hơn ngưỡng dừng.

Hai ngưỡng tạo hysteresis, tránh hệ thống liên tục bật/tắt admission khi dung lượng dao động quanh một điểm.

Ví dụ:

~~~text
usable space giảm
       |
       v
below STOP -> stop compaction and large replacements
       |
       v
cleanup / backup rotation / operator action
       |
       v
above RESUME -> resume admission gradually
~~~

Ngưỡng RESUME phải cao hơn ngưỡng STOP khi đo dung lượng trống. Chọn giá trị theo peak operation và tốc độ tăng dữ liệu, không chỉ theo phần trăm volume.

## 16. Dành riêng dung lượng cho recovery

Một số hệ thống giữ một reserve file đã được cấp phát trước. Khi volume gần đầy, ứng dụng có thể xóa reserve file này để giải phóng một phần block, dành chỗ cho recovery marker hoặc cleanup.

Reserve file có giới hạn:

- Tạo file rỗng hoặc file sparse không đảm bảo block đã được cấp phát.
- Java NIO không có API portable bảo đảm preallocate block vật lý trên mọi filesystem.
- Ghi zero có thể bị filesystem nén, tối ưu sparse hoặc xử lý theo cơ chế riêng.
- Xóa reserve file có thể cần cập nhật metadata thư mục, việc đó cũng có thể thất bại nếu filesystem đã quá đầy.
- Reserve file không tạo chỗ cho một replacement lớn; nó chỉ là safety valve cho recovery nhỏ.

Nếu dùng reserve file, tạo và xác minh nó khi volume còn đủ dung lượng, đặt tên/đường dẫn riêng, không map nó và không đưa nó vào cleanup thông thường. Chỉ giải phóng theo runbook khi có tình huống thiếu dung lượng. Sau đó phải tái tạo reserve khi volume đã phục hồi.

## 17. Preallocation và sparse file

Preallocation giúp phát hiện thiếu dung lượng sớm hơn, nhưng cần hiểu semantics của filesystem. Files.createFile chỉ tạo directory entry và file rỗng; nó không dành trước toàn bộ dung lượng cho nội dung tương lai.

FileChannel.truncate chỉ thu nhỏ file nếu size mới nhỏ hơn kích thước hiện tại; không dùng truncate để mở rộng và coi đó là preallocation. Ghi một byte tại offset cuối có thể tạo sparse file, tùy filesystem, nên cũng không chứng minh tất cả block đã được cấp phát.

Java chuẩn không có API portable tương đương posix_fallocate. Nếu cần preallocate vật lý:

- Dùng native/platform-specific API có kiểm soát.
- Hoặc ghi các block dữ liệu theo kích thước thực tế và force, hiểu chi phí I/O.
- Kiểm tra quota và dung lượng sau khi cấp phát.
- Test trên filesystem đích, gồm sparse, compression, deduplication và copy-on-write nếu có.

Không dựa vào preallocation như bằng chứng duy nhất rằng thao tác sẽ không gặp ENOSPC về sau; metadata, journal và các writer khác vẫn có thể tiêu thụ dung lượng.

## 18. Staging phải nằm trên cùng FileStore với file đích

Để thay thế bằng atomic move, staging thường được tạo trong cùng thư mục hoặc cùng filesystem với đích:

~~~text
data/
  CURRENT
  generation-41/
  generation-42.tmp/
~~~

Nếu staging ở volume khác, move có thể bị từ chối hoặc cần copy. Copy giữa filesystem không phải atomic rename; nó có thể thất bại giữa chừng và tạo file đích một phần.

Dùng Files.getFileStore cho thư mục staging và thư mục đích để kiểm tra chúng thuộc cùng FileStore. Cùng đường dẫn cha là cách đơn giản để giữ staging trên cùng filesystem, nhưng mount point và provider vẫn cần được xác minh trong môi trường triển khai.

## 19. Ghi replacement theo thứ tự an toàn

Một quy trình thay thế:

1. Tính kích thước output tối đa và các artifact phụ.
2. Đọc usable space và xin reservation.
3. Tạo file tạm trong thư mục đích.
4. Ghi dữ liệu theo stream, xử lý partial writes.
5. Force file tạm theo durability policy.
6. Đọc lại hoặc kiểm tra checksum, kích thước và schema.
7. Ghi commit intent nếu protocol yêu cầu.
8. Công bố file mới bằng atomic move hoặc manifest pointer.
9. Đọc lại commit point để xác minh.
10. Chỉ sau đó mới giải phóng reservation và lên lịch cleanup.

Nếu bước ghi, force hoặc verify thất bại, không thay file hiện hành. Xóa staging do transaction sở hữu khi có thể; nếu không thể cleanup vì ENOSPC hoặc I/O, giữ lại để recovery nhận diện là orphan.

## 20. Ví dụ ghi tệp tạm và force

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeFully(
        FileChannel channel, ByteBuffer buffer) throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written <= 0) {
            throw new IOException("Ghi không tiến triển");
        }
    }
}

static Path writeStagingFile(
        Path targetDirectory, byte[] bytes) throws IOException {
    Path stagingFile = Files.createTempFile(
            targetDirectory, ".replacement-", ".tmp");
    try {
        try (FileChannel channel = FileChannel.open(
                stagingFile, StandardOpenOption.WRITE)) {
            writeFully(channel, ByteBuffer.wrap(bytes));
            channel.force(true);
        }
        return stagingFile;
    } catch (IOException failure) {
        try {
            Files.deleteIfExists(stagingFile);
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

Ví dụ dùng byte array để làm rõ vòng đời; với file lớn, hãy stream theo chunk để tránh giữ toàn bộ output trong heap. Files.createTempFile tạo tên staging duy nhất trong thư mục đích. Nếu process chết trước cleanup, file có prefix riêng để recovery nhận diện; không xóa nó chỉ dựa trên tuổi file.

Ví dụ dừng với IOException khi một lần ghi không tiến triển, để caller áp dụng retry có giới hạn hoặc hủy job theo policy. Ví dụ tập trung vào partial write và force; production writer cần xử lý backpressure và cancellation.

## 21. Công bố bằng atomic move

Ví dụ đơn giản:

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void publish(
        Path staging, Path target) throws IOException {
    try {
        Files.move(
                staging,
                target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
                "Filesystem không hỗ trợ atomic move theo yêu cầu", e);
    }
}
~~~

Provider có thể có quy tắc riêng khi target đã tồn tại trong chế độ ATOMIC_MOVE; không giả định mọi filesystem thay thế target giống nhau. Kiểm thử semantics thực tế trước khi dùng. Nếu atomic move không được hỗ trợ, không âm thầm chuyển sang copy rồi vẫn tuyên bố replacement là nguyên tử.

Với storage generation, thường an toàn hơn khi tạo tên generation duy nhất, xác minh toàn bộ generation rồi thay một pointer nhỏ như CURRENT theo protocol đã kiểm thử. Generation cũ được giữ theo retention và reader pin.

Atomic move cũng không tự bảo đảm durability của directory entry sau mất điện trên mọi nền tảng. Nếu yêu cầu durability nghiêm ngặt, cần đồng bộ metadata thư mục bằng cơ chế phù hợp của nền tảng và kiểm thử crash.

## 22. Đừng xóa file cũ để lấy chỗ trước khi ghi file mới

Một cách tưởng như tiết kiệm dung lượng là xóa file cũ trước, rồi ghi replacement. Nếu process dừng giữa hai bước, dữ liệu duy nhất đã mất và không còn nguồn để recovery.

Nếu không đủ chỗ cho old + new:

- Từ chối thao tác và yêu cầu giải phóng capacity an toàn.
- Ghi replacement theo chunk vào một format có journal/redo protocol đã thiết kế để chịu partial progress.
- Dùng volume staging riêng và một quy trình copy/verify/publish phù hợp.
- Tăng quota hoặc mở rộng volume trước khi nhận job.

Không tự phát minh in-place overwrite để tiết kiệm chỗ nếu chưa có WAL, checksum, recovery và crash test. An toàn dữ liệu quan trọng hơn việc cố hoàn tất một replacement khi thiếu headroom.

## 23. Xử lý ENOSPC và quota exceeded

Hết dung lượng có thể xuất hiện khi:

- Mở file hoặc tạo directory entry.
- Ghi một chunk.
- Force dữ liệu.
- Ghi journal hoặc manifest.
- Tạo index hoặc checkpoint.
- Rename/replace cần cập nhật metadata.
- Ghi backup hoặc log.

Trên nhiều provider, lỗi được báo dưới dạng IOException hoặc FileSystemException. Không dựa vào chuỗi thông báo lỗi để xác định chính xác mọi loại quota; dùng telemetry và mã lỗi nền tảng nếu có.

Khi gặp lỗi:

1. Dừng nhận job mới trên volume.
2. Đánh dấu transaction hiện tại chưa commit.
3. Không công bố staging file chưa được xác minh.
4. Giữ nguyên CURRENT hoặc file hiện hành.
5. Đóng channel và giải phóng lock theo protocol.
6. Cleanup chỉ artifact do transaction sở hữu nếu việc đó an toàn.
7. Nếu cleanup cần thêm metadata mà volume không cho phép, dùng emergency reserve theo runbook.
8. Ghi incident và chuyển service sang degraded/read-only nếu cần.
9. Sau khi capacity được phục hồi, chạy recovery và xác minh trước khi mở write.

Không retry ghi liên tục khi usable space chưa tăng. Retry mù chỉ tạo thêm I/O và log, đồng thời có thể làm tình hình xấu hơn.

## 24. Khi journal cũng không thể ghi

ENOSPC có thể xảy ra ngay lúc ứng dụng cần ghi ABORTED hoặc recovery marker. Vì vậy, phần headroom dành cho journal và metadata phải được tính riêng.

Nếu không thể ghi terminal record:

- Không tuyên bố transaction đã abort bền vững.
- Giữ transaction ở trạng thái chưa rõ và service not-ready/read-only theo policy.
- Dùng tên staging có transaction ID để recovery nhận diện.
- Khi có chỗ, đọc CURRENT, journal và manifest để quyết định commit/abort.
- Không xóa artifact chỉ dựa trên tuổi file.

Một emergency reserve có thể giúp ghi một marker nhỏ hoặc thực hiện cleanup, nhưng không thể thay thế journal protocol. Recovery phải có cách xác định trạng thái nếu marker cuối cùng không ghi được.

## 25. Cleanup tệp tạm sau khi thất bại

Mỗi staging file nên có:

- Transaction ID.
- Generation hoặc job ID.
- Trạng thái hoặc manifest candidate.
- Checksum nếu nội dung đã hoàn tất.
- Quy tắc xác định owner và thời điểm cleanup.

Cleanup phải kiểm tra file có được CURRENT, manifest, backup hoặc reader pin tham chiếu không. Chỉ xóa artifact được chứng minh là orphan. Không xóa file tạm của process khác đang hoạt động chỉ vì file cũ hơn một khoảng thời gian cố định.

Nếu cleanup thất bại vì thiếu dung lượng metadata hoặc lỗi quyền, ghi nhận và retry sau. Orphan cleanup cần idempotent.

## 26. Dung lượng cho backup và retention

Backup trên cùng volume tiêu thụ capacity nhưng không bảo vệ trước hỏng volume, ransomware hoặc xóa nhầm toàn bộ filesystem. Nếu backup bắt buộc nằm cùng volume vì lý do vận hành tạm thời, vẫn cần một bản sao độc lập ở nơi khác.

Capacity model cần tính:

- Số generation hiện hành.
- Số generation cũ đang được reader giữ.
- Rollback window.
- Số bản backup và kích thước từng bản.
- Snapshot retention.
- Journal chưa checkpoint.
- Index có thể rebuild.
- Temporary output của compaction/migration.

Nếu retention không có giới hạn, dung lượng cuối cùng sẽ tăng không giới hạn dù từng replacement đều có đủ headroom. Thiết lập policy về số generation, tuổi, backup count và giới hạn volume.

## 27. Copy-on-write, snapshot và reflink

Một số filesystem hoặc storage layer hỗ trợ snapshot, reflink hay copy-on-write. Hai file có thể ban đầu chia sẻ block vật lý; khi một file thay đổi, hệ thống cấp block mới. Vì vậy, kích thước logic của file không phản ánh đầy đủ dung lượng vật lý mới cần cấp.

Khi dùng COW:

- Snapshot có thể rẻ lúc tạo nhưng tăng dung lượng khi dữ liệu thay đổi.
- Xóa file logic chưa chắc giải phóng block còn được snapshot tham chiếu.
- Compaction có thể làm phát sinh nhiều block mới hơn dự kiến.
- Quota có thể tính theo block thực, logical size hoặc chính sách riêng.

Đọc metric từ storage provider và kiểm thử bằng workload tương tự production. Không dựa vào kích thước file nhân với số snapshot như công thức chính xác nếu storage dùng block sharing.

## 28. Compression và kích thước output

Compression làm dung lượng output biến động theo dữ liệu. Một batch có nhiều text lặp có thể nén rất tốt; batch có dữ liệu đã nén hoặc entropy cao có thể gần như không giảm.

Để dự toán:

- Dùng worst-case bound của codec nếu có.
- Nếu không có bound chặt, đặt maximum output size và dừng khi vượt.
- Cộng metadata, index và block alignment.
- Không dùng tỷ lệ nén trung bình để nhận job vượt headroom.
- Nếu output lớn hơn reservation, xin thêm reservation trước khi ghi tiếp.

Nếu codec có thể tạo output lớn hơn input do framing, đừng giả định compression luôn tiết kiệm dung lượng.

## 29. Inode và giới hạn metadata

Dung lượng byte còn trống không bảo đảm có thể tạo thêm file. Filesystem có thể hết inode, directory entry hoặc quota metadata trước khi hết data blocks. Điều này đặc biệt quan trọng khi thiết kế mỗi record thành một file nhỏ.

Theo dõi:

- Số file và directory.
- Inode hoặc file-count quota nếu nền tảng cung cấp.
- Số staging file chưa cleanup.
- Số segment và snapshot được giữ.
- Tốc độ tạo file mỗi giây.

Gộp record vào segment hoặc container file có thể giảm metadata overhead, nhưng cần index và compaction phù hợp.

## 30. Giám sát và cảnh báo capacity

Metric nên bao gồm:

| Metric | Mục đích |
|---|---|
| filesystem_total_bytes | Dung lượng tổng |
| filesystem_usable_bytes | Dung lượng provider báo JVM dùng được |
| filesystem_unallocated_bytes | Dung lượng chưa cấp phát |
| application_reserved_bytes | Reservation của các job đang chạy |
| safety_headroom_bytes | Headroom phải giữ lại |
| replacement_peak_estimate_bytes | Peak space dự toán cho job |
| staging_bytes | Dung lượng staging hiện tại |
| orphan_bytes | Dung lượng artifact chưa được tham chiếu |
| compaction_output_bytes | Output compaction |
| backup_bytes | Dung lượng backup |
| enospc_failures | Số lỗi hết dung lượng |
| quota_exceeded_failures | Số lỗi quota |
| capacity_admission_rejections | Số job bị từ chối do capacity |

Gắn metric với volume ID, tenant hoặc quota scope. Không chỉ theo dõi một phần trăm chung cho toàn máy nếu dữ liệu nằm trên nhiều mount point.

Alert cần có thời gian dự báo. Ví dụ, nếu tốc độ tăng trung bình là G bytes mỗi giờ và usable space sau reservation là U, thời gian còn lại ước lượng là U/G. Dự báo này hỗ trợ vận hành nhưng không thay thế admission check.

## 31. Capacity model cho nhiều volume

Nếu data, journal, backup và staging nằm trên volume khác nhau, tính ngân sách độc lập:

| Volume | Thành phần | Kiểm tra cần thiết |
|---|---|---|
| Data | Generation hiện hành và generation mới | Peak của replacement/compaction |
| Journal | WAL, checkpoint, transaction markers | Headroom cho commit/recovery |
| Staging | File tạm và migration output | Quota riêng và cleanup |
| Backup | Snapshot và bản sao | Retention và restore test |
| Index | Index hiện hành và index rebuild | Có thể rebuild hoặc cần giữ song song |

Đừng cộng usable space của các volume thành một số tổng rồi cho rằng bất kỳ job nào cũng dùng được. Một job cần 5 GiB trên volume data không thể dùng 10 GiB còn trống trên volume backup trừ khi kiến trúc cho phép chuyển dữ liệu và chấp nhận semantics tương ứng.

## 32. Kiểm thử thiếu dung lượng

Không thử làm đầy volume production để kiểm tra. Dùng filesystem test riêng, loopback volume, container quota hoặc test fixture có giới hạn dung lượng.

Test nên bao gồm:

- Admission pass khi đủ headroom.
- Admission reject khi thiếu một byte so với budget.
- Hai writer cạnh tranh và reservation ngăn oversubscription.
- Reservation được giải phóng sau commit và abort.
- Process chết khi đang giữ reservation; recovery xử lý ledger cũ.
- Replacement dừng giữa lúc ghi staging.
- ENOSPC khi ghi chunk.
- ENOSPC khi force hoặc ghi journal.
- Atomic move không được hỗ trợ.
- Target tồn tại và provider có semantics thay thế khác nhau.
- Staging và target ở hai FileStore.
- Compaction output lớn hơn dự toán.
- Quota bị vượt dù FileStore còn usable space.
- Hết inode trong khi byte vẫn còn.
- Snapshot/COW làm block usage tăng sau update.
- Orphan cleanup chạy lại nhiều lần.
- Emergency reserve được giải phóng và tái tạo theo runbook.

Mỗi test phải xác minh file hiện hành vẫn đọc được, CURRENT không trỏ candidate dở dang, transaction chưa commit không bị báo thành công và lần recovery tiếp theo có thể tiếp tục.

## 33. Những sai lầm thường gặp

- **Chỉ kiểm tra dung lượng cuối cùng:** replacement cần old và new cùng tồn tại. Tính peak space.
- **Xem getUsableSpace là reservation:** giá trị thay đổi ngay sau khi đọc. Dùng budget manager và headroom.
- **Mỗi writer tự kiểm tra rồi tự ghi:** các writer có thể cùng oversubscribe volume. Dùng coordinator chung.
- **Tạo staging trên volume khác:** move có thể thành copy hoặc không atomic. Đặt staging cùng FileStore.
- **Xóa file cũ trước khi ghi mới:** crash có thể làm mất dữ liệu duy nhất. Giữ nguồn cho tới commit.
- **Dùng tỷ lệ nén trung bình:** output xấu nhất có thể lớn hơn. Dùng bound bảo thủ.
- **Coi file rỗng là preallocation:** directory entry không dành trước data blocks.
- **Dùng truncate để mở rộng file:** FileChannel.truncate không phải API preallocation.
- **Không giữ chỗ cho journal:** khi ENOSPC, recovery cũng không ghi được marker.
- **Cleanup theo tuổi file:** có thể xóa staging của job còn hoạt động. Dựa trên transaction state và reference.
- **Coi byte trống là đủ:** inode hoặc quota metadata có thể đã cạn.
- **Giải phóng generation cũ ngay sau publish:** reader, snapshot hoặc rollback vẫn có thể cần nó.
- **Fallback sang copy khi atomic move lỗi:** thay đổi semantics mà không có commit protocol mới.

## 34. Quy trình vận hành đề xuất

Trước một replacement, compaction hoặc migration:

1. Xác định volume và quota thực tế của mọi output.
2. Đo kích thước nguồn và tính output tối đa.
3. Cộng journal, manifest, index, checkpoint và metadata tạm.
4. Cộng reservation của job đồng thời và safety headroom.
5. Đọc usable space và kiểm tra quota/inode nếu có.
6. Xin reservation dưới coordinator hoặc stable interprocess lock.
7. Tạo staging cùng FileStore với đích.
8. Ghi theo stream, xử lý partial write và giới hạn output.
9. Force và xác minh kích thước/checksum/schema.
10. Ghi commit intent và publish theo atomic protocol.
11. Đọc lại commit point để xác nhận.
12. Giải phóng reservation sau khi transaction đạt trạng thái terminal.
13. Giữ generation cũ theo reader pin và retention.
14. Cleanup orphan sau khi xác minh không còn tham chiếu.
15. Khi ENOSPC, dừng admission, giữ dữ liệu hiện hành và chạy recovery trước khi mở ghi lại.

## Kết luận

Quản lý dung lượng cho ghi thay thế phải dựa trên dung lượng đỉnh trong suốt transaction. File cũ, file mới, journal, manifest, index tạm và generation được reader giữ có thể cùng tồn tại; vì vậy free space cuối cùng không phản ánh nhu cầu thực. Dùng FileStore.getUsableSpace để quan sát, nhưng coi đó là snapshot chứ không phải reservation. Kết hợp budget manager, reservation liên tiến trình, ngưỡng dừng/ngưỡng tiếp tục và safety headroom. Tạo staging trên cùng FileStore, force và xác minh trước khi publish, giữ file cũ cho tới khi commit được xác nhận. Khi gặp ENOSPC, dừng admission và bảo toàn commit point; không xóa dữ liệu hiện hành để cố hoàn tất một thao tác thiếu dung lượng.
