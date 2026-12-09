# Thực hiện phục hồi có thể chạy lại nhiều lần

## Mục tiêu của bài học

Phục hồi sau sự cố (crash recovery) thường không chạy trong điều kiện lý tưởng. Process có thể dừng giữa lúc đọc log, ghi lại một file, cập nhật index, hoàn tác transaction hoặc công bố checkpoint. Ngay cả chính tiến trình recovery cũng có thể crash. Khi khởi động lại, hệ thống phải tiếp tục mà không làm dữ liệu sai thêm.

Một recovery procedure đáng tin cậy cần có khả năng chạy lại nhiều lần. Nếu một bước đã hoàn thành trước crash, lần chạy sau phải nhận ra trạng thái đó hoặc thực hiện lại cùng thao tác mà không tạo thêm tác động. Nếu một bước mới chỉ hoàn thành một phần, recovery phải phát hiện phần nào hợp lệ và đưa dữ liệu về trạng thái xác định.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, điều này liên quan trực tiếp đến transaction log, LSN, before-image, after-image, FileChannel, ghi nguyên tử, force, checksum, khóa liên tiến trình, checkpoint và backup. Một thao tác ghi file có thể bị partial write; một append có thể bị lặp; một rename có thể đã xảy ra dù caller chưa nhận được phản hồi.

Bài học này trình bày:

- Khái niệm idempotency và khả năng replay recovery.
- Vì sao recovery có thể crash và phải tự phục hồi.
- Redo, undo và compensation log record (CLR).
- LSN, pageLSN và version guard để tránh áp dụng trùng.
- Ghi file tuyệt đối, append, truncate, rename và delete theo cách có thể lặp.
- WAL, force và thứ tự bền vững.
- Recovery phases, checkpoint và recovery progress.
- Khóa store trong suốt recovery.
- Java patterns cho write image, replace file và kiểm tra trạng thái.
- Kiểm thử crash lặp lại tại mọi điểm ghi và force.

Các ví dụ Java trong bài dùng Java 11 trở lên.

## 1. Vì sao recovery cũng có thể gặp crash?

Giả sử transaction T1 đã commit và cần redo hai file:

~~~text
A.dat: 500 -> 400
B.dat: 200 -> 300
~~~

Recovery chạy:

1. Ghi A.dat = 400.
2. Process crash trước khi ghi B.dat.
3. Ứng dụng khởi động lại.
4. Recovery nhìn thấy T1 vẫn cần redo.

Nếu lần chạy thứ hai ghi A.dat = 400 lần nữa thì kết quả vẫn đúng. Nhưng nếu redo được viết thành balance = balance - 100, lần chạy thứ hai có thể trừ thêm 100 và làm sai dữ liệu.

Tình huống tương tự xuất hiện khi undo. Recovery có thể khôi phục một file rồi crash trước khi ghi file khác. Lần sau phải biết thao tác undo nào đã hoàn tất hoặc phải lặp lại chúng theo cách an toàn.

Vì vậy, không thể giả định recovery chỉ chạy một lần. Thiết kế phải chịu được:

- Crash trước khi bắt đầu recovery.
- Crash giữa hai thao tác file.
- Crash giữa partial write và force.
- Crash sau force nhưng trước khi ghi progress marker.
- Crash trong lúc ghi CLR hoặc checkpoint.
- Crash sau khi cập nhật dữ liệu nhưng trước khi trả trạng thái cho caller.
- Nhiều lần restart liên tiếp với cùng log.

## 2. Idempotent là gì?

Một thao tác là idempotent nếu thực hiện một lần hay nhiều lần đều đưa hệ thống về cùng một trạng thái cuối.

Với phép gán tuyệt đối:

~~~text
balance := 400
~~~

Thực hiện một lần hay mười lần, balance vẫn là 400.

Với phép biến đổi tương đối:

~~~text
balance := balance - 100
~~~

Thực hiện hai lần sẽ trừ 200. Đây không phải thao tác idempotent.

| Thao tác | Có thể idempotent? | Điều kiện |
|---|---|---|
| Ghi after-image tuyệt đối | Có | Ghi đúng file generation và offset |
| Ghi before-image tuyệt đối | Có | Không ghi đè update hợp lệ mới hơn |
| Cộng/trừ một delta | Không mặc định | Cần LSN guard hoặc deduplication |
| Tạo thư mục | Có | Chấp nhận thư mục đã tồn tại và xác minh loại |
| Ghi file tạm bằng tên ngẫu nhiên | Không tự động | Cần job ID và quy tắc cleanup |
| Replace pointer bằng cùng nội dung | Có theo trạng thái | Phải xác minh pointer và generation |
| Append một record | Không | Cần operation ID hoặc LSN dedup |
| Truncate về một độ dài cố định | Có | Độc quyền file và không có writer mới |
| Xóa file | Có về kết quả vắng mặt | Phải xác minh đúng generation được xóa |

Idempotency không có nghĩa là thao tác không gây lỗi. Nó có nghĩa là nếu thao tác đã hoàn tất nhưng process chưa kịp ghi nhận điều đó, chạy lại vẫn không làm thay đổi kết quả đúng.

## 3. Replayable recovery và idempotent operation

Replayable recovery là một quy trình có thể đọc lại log và tiếp tục sau crash. Idempotency là một thuộc tính của từng thao tác được replay.

Hai khái niệm liên quan nhưng không giống nhau:

- Recovery có thể replay được vì log ghi rõ thao tác đã thực hiện tới đâu.
- Recovery có thể idempotent vì mọi thao tác có thể lặp mà không cần biết chính xác lần trước dừng ở byte nào.
- Hệ thống tốt thường kết hợp cả hai: log/progress xác định công việc, còn idempotent operation làm cho việc lặp an toàn.

Không nên chỉ dựa vào một biến recoveryDone trong memory. Process crash sẽ làm mất biến đó. Trạng thái cần thiết phải được lưu bền vững hoặc có thể tái tạo từ log và file.

## 4. Phân biệt trạng thái mong muốn với trạng thái đã thực hiện

Recovery cần so sánh trạng thái hiện tại với trạng thái mục tiêu.

Ví dụ một log record:

~~~text
LSN=820
transactionId=T1
fileId=account-A
offset=0
beforeImage=500
afterImage=400
~~~

Mục tiêu redo là vùng dữ liệu tương ứng phải phản ánh after-image của LSN 820. Recovery không nên mù quáng chạy lại phép trừ 100; nó nên xác định vùng dữ liệu đã ở phiên bản LSN 820 hay chưa.

Một cách làm là lưu LSN cuối cùng đã áp dụng trên record/page:

~~~text
pageLSN = 819  -> LSN 820 chưa áp dụng
pageLSN = 820  -> LSN 820 đã áp dụng
pageLSN = 821  -> dữ liệu đã có thay đổi mới hơn
~~~

Cơ chế version guard giúp recovery phân biệt trạng thái cũ và trạng thái đã cập nhật.

## 5. LSN và pageLSN

LSN (Log Sequence Number) là số thứ tự tăng dần của log record. PageLSN hoặc recordLSN ghi nhận log sequence mới nhất đã được áp dụng vào page/record.

Quy tắc redo cơ bản:

1. Đọc page/record và kiểm tra checksum.
2. Đọc pageLSN hiện tại.
3. Nếu pageLSN lớn hơn hoặc bằng LSN của log record, bỏ qua redo record đó.
4. Nếu pageLSN nhỏ hơn LSN, áp dụng after-image.
5. Cập nhật pageLSN cùng data image.
6. Ghi page theo WAL.

Ví dụ:

~~~text
Log record: LSN 820, afterImage = balance 400

Disk pageLSN = 819
  -> apply afterImage
  -> pageLSN = 820

Disk pageLSN = 820
  -> skip, already applied

Disk pageLSN = 825
  -> skip old redo record
~~~

Nếu LSN của page lớn hơn log record, recovery không được ghi after-image cũ đè lên dữ liệu mới hơn. Quy tắc này giả định pageLSN và data image cùng thuộc một chuỗi LSN có thứ tự xác định.

## 6. Version guard phải được ghi cùng dữ liệu

Không được force pageLSN mới riêng trước khi data image tương ứng đã được ghi đúng. Nếu pageLSN=820 bền vững nhưng payload vẫn là giá trị cũ, lần recovery sau có thể bỏ qua redo và để dữ liệu sai.

Data image, pageLSN và checksum cần thuộc cùng đơn vị cập nhật có thể phục hồi. Có thể dùng:

- Page write có checksum và cơ chế phát hiện torn page.
- Doublewrite area.
- Shadow page/file generation.
- Atomic replace một file hoàn chỉnh.
- Record format có version và checksum cùng frame.

Nếu hệ thống chỉ ghi in-place và một page có thể bị torn write, version guard đơn thuần không đủ. Recovery phải phát hiện page hỏng và khôi phục từ log hoặc bản sao an toàn.

## 7. Redo bằng after-image tuyệt đối

After-image tuyệt đối mô tả trạng thái mong muốn tại một vị trí:

~~~text
account-A:
  balance = 400
  recordVersion = 820
~~~

Redo có thể thực hiện bằng cách ghi đúng image đó nếu version trên disk nhỏ hơn 820.

Một operation dạng set balance to 400 dễ lặp hơn subtract 100. Nhưng vẫn phải bảo vệ identity của đối tượng: file có thể đã được thay thế bằng generation mới, hoặc offset có thể thuộc record khác sau compaction.

Log cần định danh ổn định như:

- File ID và generation ID.
- Record key hoặc page ID.
- Offset và length theo format version.
- Expected version và target version.
- Checksum của image.

Không dùng một path tùy ý từ log để mở file. Ánh xạ file ID qua registry nằm dưới root dữ liệu đã được kiểm soát.

## 8. Redo bằng logical operation

Đôi khi log lưu thao tác nghiệp vụ thay vì after-image:

~~~text
INCREMENT_COUNTER(key=orders, delta=1)
~~~

Logical operation có thể tiết kiệm log nhưng không tự idempotent. Nếu recovery chạy lại, counter có thể tăng nhiều lần.

Có hai cách phổ biến:

1. Lưu operation ID/LSN đã áp dụng trong cùng transaction với thay đổi dữ liệu.
2. Chuyển logical operation thành after-image xác định trước khi ghi log.

Ví dụ dedup:

~~~text
operationId=OP-991
key=orders
delta=1

appliedOperations:
  OP-991 -> applied
~~~

Đánh dấu operation đã áp dụng và cập nhật dữ liệu phải là một transaction. Nếu đánh dấu trước rồi crash trước data write, lần sau sẽ bỏ qua thay đổi bị thiếu. Nếu ghi data trước rồi crash trước marker, lần sau sẽ áp dụng trùng.

## 9. Undo cũng cần idempotent

Undo dùng before-image để đưa dữ liệu về trạng thái trước transaction. Nếu recovery crash sau khi undo một số file, lần sau có thể phải undo lại.

Ví dụ:

~~~text
T1 update:
  A: 500 -> 400
  B: 200 -> 300

Undo:
  A := 500
  B := 200
~~~

Ghi lại A=500 lần thứ hai vẫn cho cùng giá trị nếu không có transaction mới được phép chạy trong lúc recovery.

Tuy nhiên, undo tuyệt đối có thể phá hỏng transaction hợp lệ mới nếu hệ thống cho writer chạy song song. Vì vậy recovery cần khóa store hoặc dùng version/transaction ownership để ngăn undo cũ ghi đè dữ liệu mới.

## 10. Undo theo thứ tự ngược

Một transaction có thể cập nhật cùng vùng dữ liệu nhiều lần:

~~~text
LSN 100: X 10 -> 20
LSN 110: X 20 -> 30
LSN 120: X 30 -> 40
~~~

Undo phải đi theo thứ tự ngược:

~~~text
LSN 120: X := 30
LSN 110: X := 20
LSN 100: X := 10
~~~

Nếu undo theo thứ tự tăng dần, cuối cùng X sẽ là 30 thay vì 10.

Với nhiều transaction, thứ tự undo còn phải tuân theo transaction dependency và protocol isolation. Không chỉ sắp xếp tất cả before-image toàn cục theo offset rồi ghi lại.

## 11. Compensation Log Record (CLR)

Trong recovery kiểu ARIES, khi undo một update, hệ thống ghi Compensation Log Record (CLR) mô tả hành động undo đã thực hiện.

CLR thường chứa:

- LSN của CLR.
- Transaction ID.
- Tham chiếu tới log record đang được undo.
- Redo information của thao tác compensation.
- undoNextLSN chỉ vị trí cần tiếp tục undo.

CLR là redo-only: nếu recovery crash sau khi CLR được ghi bền vững, lần sau có thể redo CLR để bảo đảm thao tác undo được áp dụng, sau đó tiếp tục từ undoNextLSN.

Thứ tự WAL quan trọng:

1. Ghi CLR vào log.
2. Bảo đảm CLR bền vững trước khi page/file chứa kết quả undo được force.
3. Áp dụng thao tác undo.
4. Ghi page/file theo protocol.

Nếu crash sau khi CLR đã force nhưng trước khi page được ghi, recovery redo CLR. Nếu crash sau khi page đã được ghi bền vững, CLR vẫn cho biết thao tác undo đã hoàn tất và không cần undo lại cùng log record.

## 12. Recovery phases và trạng thái transaction

Một recovery manager thường phân tích log để xác định:

- Transaction đã commit.
- Transaction chưa commit.
- LSN cuối của từng transaction.
- Những file/page có thể chưa được ghi đủ.
- Checkpoint gần nhất.
- Những thao tác undo còn phải hoàn tất.

Với protocol kiểu ARIES, recovery có ba pha:

~~~text
             WAL + checkpoint
                    |
                    v
                ANALYSIS
                    |
                    v
                  REDO
                    |
                    v
                  UNDO
                    |
                    v
             RECOVERY COMPLETE
~~~

Analysis dựng lại transaction table và dirty page table. Redo khôi phục lịch sử đã được log. Undo hoàn tác các transaction chưa commit và ghi CLR để recovery có thể tiếp tục nếu lại crash.

Một protocol nhỏ hơn có thể dùng một journal đơn giản, nhưng vẫn phải xác định rõ trạng thái nào đã bền vững và thao tác nào được phép lặp.

## 13. Recovery phải khóa store trước khi bắt đầu

Không cho writer bình thường chạy song song với recovery nếu protocol không hỗ trợ điều đó.

Một startup sequence an toàn:

1. Mở lock file ổn định.
2. Lấy recovery lock độc quyền.
3. Xác minh CURRENT, manifest và transaction log.
4. Chạy analysis/redo/undo.
5. Force dữ liệu và recovery metadata cần thiết.
6. Ghi checkpoint hoặc recovery-complete marker.
7. Chỉ sau đó mới cho phép writer và reader normal traffic.

Nếu process crash, OS giải phóng file lock khi process/channel kết thúc theo semantics của provider. Process mới lấy lock và chạy recovery lại từ trạng thái bền vững.

Reader chỉ được mở trước recovery nếu storage format có cơ chế đảm bảo snapshot hoàn toàn nhất quán khi recovery chưa hoàn tất. Nếu không, block normal traffic cho đến khi recovery xong.

## 14. Không dùng một cờ recovery trong memory

Ví dụ không an toàn:

~~~java
if (!recoveryDone) {
    recover();
    recoveryDone = true;
}
~~~

Nếu process crash sau khi recover xong A.dat nhưng trước khi recover B.dat, biến recoveryDone mất khi restart. Nếu code không có progress hoặc idempotency, lần sau có thể làm sai.

Một cờ bền vững cũng không đủ nếu ghi cờ trước khi dữ liệu được force. Cờ DONE phải được ghi sau khi mọi thao tác cần thiết đã hoàn thành và force theo protocol.

Tốt hơn là dùng:

- Log record và LSN làm nguồn tiến độ.
- CLR cho từng bước undo.
- Checkpoint có checksum và commit pointer.
- Recovery epoch hoặc generation.
- Các thao tác dữ liệu idempotent.

## 15. File write có thể bị partial

FileChannel.write không bảo đảm một lần gọi sẽ tiêu thụ toàn bộ ByteBuffer. Process cũng có thể crash giữa các lần write.

Ví dụ record dài 100 byte có thể chỉ ghi 60 byte trước crash. Recovery không thể xem file đã có một record hoàn chỉnh chỉ vì header đã xuất hiện.

Một record cần framing:

~~~text
+---------+---------+----------+---------+----------+
| Magic   | Version | Length   | Payload | CRC32C   |
+---------+---------+----------+---------+----------+
~~~

Recovery kiểm tra:

- Header đủ byte.
- Magic/version đúng.
- Length không âm và trong giới hạn.
- Payload/trailer đủ byte.
- Checksum khớp.
- LSN và transaction ID hợp lệ.

EOF giữa frame cuối có thể là tail chưa hoàn chỉnh. Checksum sai ở giữa log cần được xem là corruption, không tự động bỏ qua.

## 16. Java: ghi hết ByteBuffer

Helper sau lặp cho đến khi buffer hết:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written <= 0) {
            throw new IOException("Ghi không tiến triển");
        }
    }
}
~~~

Helper này chỉ xử lý partial write trong một lần chạy. Nó không tự giải quyết crash giữa các lần gọi. Để recovery lặp an toàn, cần framing, checksum, LSN/version và một protocol commit.

Nếu append log, khóa phải được giữ xuyên suốt cả frame. Nếu process crash giữa frame, recovery xác minh tail và truncate về offset hợp lệ trước khi append tiếp.

## 17. Java: ghi image tại offset cố định

Ghi after-image hoặc before-image tuyệt đối có thể lặp nếu file identity, offset và version được xác minh.

~~~java
static void writeImage(
        FileChannel channel,
        long offset,
        byte[] image) throws IOException {

    ByteBuffer buffer = ByteBuffer.wrap(image);
    long position = offset;

    while (buffer.hasRemaining()) {
        int written = channel.write(buffer, position);
        if (written <= 0) {
            throw new IOException("Ghi image không tiến triển");
        }
        position += written;
    }
}
~~~

Nếu crash giữa lần ghi, recovery có thể ghi lại toàn bộ image từ cùng offset. Nhưng nếu record/page có thể bị torn, cần checksum hoặc doublewrite/shadow mechanism để phát hiện image không hoàn chỉnh.

Không gọi writeImage cho một offset cũ nếu file generation đã thay đổi. Hãy xác minh generation ID và expected version trước khi áp dụng.

## 18. Java: redo có version guard

Đoạn dưới là pseudocode cho record có version và checksum. Hàm readRecord và writeRecordAtomically là helper do storage format triển khai.

~~~java
void redo(UpdateRecord update) throws IOException {
    StoredRecord current = readRecord(
        update.fileId(),
        update.key()
    );

    if (current.version() >= update.targetVersion()) {
        return;
    }

    if (current.version() != update.expectedVersion()) {
        throw new IOException("Version conflict khi redo");
    }

    StoredRecord next = new StoredRecord(
        update.afterImage(),
        update.targetVersion()
    );

    writeRecordAtomically(update.fileId(), update.key(), next);
}
~~~

Nếu current version bằng targetVersion, thao tác đã áp dụng. Nếu version lớn hơn targetVersion, dữ liệu đã tiến xa hơn; không ghi after-image cũ đè lên. Điều kiện này chỉ an toàn khi version tăng đơn điệu trên cùng một record và phiên bản mới hơn bao hàm lịch sử của phiên bản cũ. Nếu version thấp hơn expectedVersion, log chain hoặc file state có thể bị thiếu; dừng để điều tra thay vì đoán.

Việc ghi payload, version và checksum phải là một đơn vị có thể phục hồi. Không ghi version trước payload.

## 19. Java: replace file theo cách có thể chạy lại

Với file nhỏ hoặc immutable generation, có thể tạo output tạm, force rồi atomic move vào tên đích.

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
    Path directory = absoluteTarget.getParent();
    if (directory == null) {
        throw new IOException("Target không có thư mục cha");
    }

    Files.createDirectories(directory);
    Path temporary = Files.createTempFile(directory, "replace-", ".tmp");
    boolean moved = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            writeFully(channel, ByteBuffer.wrap(content));
            channel.force(true);
        }

        verifyContent(temporary, content);

        try {
            Files.move(
                temporary,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException("Provider không hỗ trợ atomic move", e);
        }

        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

Đoạn code tạo tệp tạm trong cùng thư mục với target để atomic move không vô tình đi qua filesystem khác. Nó minh họa ghi một file hoàn chỉnh. Để recovery lặp an toàn, target nên gắn với generation hoặc digest xác định. Nếu crash sau move nhưng trước progress marker, lần sau kiểm tra target hash; nếu target đã đúng thì xem bước replace hoàn tất.

Không dùng tên temporary ngẫu nhiên làm bằng chứng commit. Commit nên được xác định bằng manifest/pointer có generation và checksum.

Atomic move và force có semantics phụ thuộc provider, filesystem và nền tảng. force(true) trên file không tự bảo đảm directory entry đã bền vững trên mọi hệ thống. Cần kiểm thử trên môi trường triển khai.

## 20. Các thao tác file có thể lặp an toàn

### Tạo thư mục

Files.createDirectories(path) có thể gọi lại khi thư mục đã tồn tại. Tuy nhiên cần xác minh path hiện tại là thư mục hợp lệ và không bị thay bằng symbolic link ngoài root.

### Tạo file immutable

Dùng tên chứa generation hoặc content digest. Nếu file đã tồn tại, kiểm tra kích thước và checksum có khớp nội dung mong đợi không. Không ghi đè một file cùng tên nhưng khác nội dung.

### Replace pointer

Ghi pointer tạm, force, xác minh rồi atomic replace. Nếu recovery chạy lại, đọc pointer hiện tại: nếu nó đã trỏ tới generation mong muốn và checksum đúng, bỏ qua bước replace.

### Delete

deleteIfExists có thể chạy nhiều lần, nhưng chỉ an toàn khi xác minh file ID/generation không còn được manifest, reader hoặc backup tham chiếu. Không xóa file chỉ vì tên có vẻ cũ.

### Truncate

Truncate về một độ dài cố định có thể lặp nếu file đang được khóa độc quyền và protocol chứng minh phần sau là tail không hợp lệ. Không truncate một file đang được writer khác append.

## 21. Append không tự idempotent

Append cùng một record hai lần sẽ tạo hai record. Nếu recovery không biết lần trước đã append hay chưa, retry có thể nhân đôi sự kiện.

Một record log nên có operation ID hoặc LSN duy nhất:

~~~text
operationId=OP-991
transactionId=T1
lsn=820
payload=...
~~~

Reader/recovery duy trì vị trí LSN đã áp dụng hoặc tập operation ID đã xử lý. Khi replay, nếu LSN/operation ID đã được commit thì bỏ qua.

Với append vào file dữ liệu, một cách an toàn hơn là:

- Giữ writer lock.
- Đọc tail đã xác minh.
- Kiểm tra operation ID đã tồn tại chưa.
- Nếu chưa, append frame hoàn chỉnh.
- Force theo durability contract.
- Cập nhật checkpoint/index có thể tái tạo.

Kiểm tra trùng và append phải nằm trong cùng critical section. Nếu tách ra, hai recovery worker có thể cùng thấy operation chưa tồn tại rồi cùng append.

## 22. Truncate sau partial append

Giả sử log có hai frame hợp lệ và frame thứ ba bị cắt:

~~~text
[FRAME-1 valid][FRAME-2 valid][FRAME-3 partial]
~~~

Recovery scan từ ranh giới đã xác minh. Nếu EOF nằm giữa frame cuối, truncate về offset bắt đầu frame 3 rồi force file. Sau đó có thể append lại record nếu transaction protocol yêu cầu.

Nếu frame 3 đủ chiều dài nhưng checksum sai, không thể tự kết luận đó chỉ là partial append. Giữ bằng chứng corruption và áp dụng chính sách quarantine/restore.

Sau truncate, recovery phải cập nhật tail offset và LSN tiếp theo từ frame cuối hợp lệ. Không dùng cached offset trước crash.

## 23. Recovery progress và recovery epoch

Có thể lưu metadata tiến độ:

~~~text
recoveryEpoch=42
baseCheckpointLSN=700
phase=REDO
lastAppliedLSN=820
manifestGeneration=19
checksum=...
~~~

Recovery epoch giúp nhận biết một lần chạy recovery. Progress marker giúp giảm lượng công việc phải lặp.

Nhưng marker không được đi trước dữ liệu:

- Nếu marker nói LSN 820 đã áp dụng, data tương ứng phải bền vững.
- Nếu data chưa bền vững, marker không được force.
- Nếu marker và data không thể commit cùng nhau, dùng pageLSN/version guard hoặc thiết kế replay idempotent để sửa khoảng hở.

Một chiến lược an toàn là xem progress marker như tối ưu hóa. Nếu marker bị thiếu, recovery có thể scan lại log và dùng LSN guard để bỏ qua phần đã hoàn thành.

## 24. Checkpoint có thể công bố nhiều lần

Checkpoint ghi lại recovery state tại một LSN. Quy trình an toàn:

1. Tạo checkpoint generation mới trong file tạm.
2. Ghi transaction table/dirty file state cần thiết.
3. Ghi LSN và manifest generation.
4. Tính checksum.
5. Force checkpoint file.
6. Xác minh file.
7. Atomic replace checkpoint pointer.
8. Chỉ sau đó mới xét thu hồi log cũ.

Nếu crash trước bước 7, checkpoint cũ vẫn được dùng. Nếu crash sau bước 7 nhưng trước khi log cũ bị xóa, checkpoint mới có thể được dùng và log cũ vẫn còn an toàn.

Không xóa log trước khi checkpoint pointer mới đã bền vững và mọi transaction cần log cũ đã hoàn tất.

## 25. Recovery complete marker

Một marker RECOVERY_COMPLETE có thể giúp startup nhanh, nhưng không nên là nguồn chân lý duy nhất.

Marker nên chứa:

- Recovery epoch.
- Checkpoint LSN hoặc log end LSN đã xử lý.
- Manifest generation.
- Digest của recovery metadata.
- Format version.

Trước khi mở normal traffic, recovery cần force marker sau khi tất cả thao tác dữ liệu bắt buộc đã bền vững.

Nếu crash sau khi marker được force, lần khởi động sau xác minh marker và các generation liên quan. Nếu marker không hợp lệ hoặc log có record mới hơn, chạy recovery lại.

## 26. Recovery nhiều file theo cùng transaction

Giả sử transaction T1 cập nhật A.dat, B.dat và C.dat. Redo có thể đã ghi A và B trước khi crash.

Recovery không nên lưu một cờ T1_redone=true sau khi ghi A. Nếu crash trước B và cờ đã bền vững, B sẽ bị bỏ sót.

Có hai cách:

1. Per-record progress: mỗi update có LSN/version được ghi cùng file record; recovery kiểm tra từng record.
2. Transaction completion marker: chỉ đánh dấu transaction hoàn tất sau khi mọi update của nó đã được áp dụng và force.

Per-record progress thường linh hoạt hơn vì transaction có thể có nhiều file và recovery có thể dừng ở bất kỳ điểm nào.

Nếu dùng marker transaction-level, thứ tự phải là: apply tất cả file, force tất cả file, rồi mới force completion marker.

## 27. Undo nhiều file và CLR

Với transaction chưa commit, recovery undo các update theo thứ tự ngược. Sau mỗi hành động undo, ghi CLR đủ thông tin để lần recovery sau biết thao tác đó đã được thực hiện.

Ví dụ:

~~~text
T1:
  LSN 10: A 500 -> 400
  LSN 11: B 200 -> 300
  LSN 12: C 900 -> 800
  -- crash, chưa COMMIT

Recovery:
  CLR 20: undo C -> C=900, undoNextLSN=11
  CLR 21: undo B -> B=200, undoNextLSN=10
  -- crash
  CLR 22: undo A -> A=500, undoNextLSN=END
  ABORT T1
~~~

Nếu recovery crash sau CLR 21, lần sau redo các CLR đã force rồi tiếp tục từ undoNextLSN. Không undo lại các thao tác đã được CLR bao phủ.

## 28. Thứ tự force trong recovery

WAL vẫn áp dụng trong lúc recovery.

Một số invariant:

- Log record mô tả update phải bền vững trước khi data image tương ứng được force.
- CLR phải bền vững trước khi page chứa kết quả undo được force.
- Checkpoint phải bền vững trước khi log cũ được thu hồi.
- CURRENT/manifest pointer chỉ được công bố sau khi file đích đã force và xác minh.
- Completion marker chỉ được công bố sau khi mọi thay đổi cần thiết đã bền vững.

Không nhầm write() thành durability. FileChannel.force(true) yêu cầu provider đồng bộ file content và metadata theo khả năng nền tảng; nó không tự tạo transaction giữa nhiều file.

## 29. Recovery lock và thứ tự khóa

Recovery thường cần độc quyền vì nó có thể ghi lại data file, truncate log hoặc thay pointer.

Một thứ tự khóa thống nhất:

1. Lấy JVM recovery lock.
2. Lấy OS FileLock trên lock file ổn định.
3. Đọc CURRENT/manifest/log sau khi đã khóa.
4. Chạy recovery.
5. Force các file cần thiết.
6. Công bố checkpoint/recovery marker.
7. Nhả FileLock.
8. Nhả JVM lock.

Mọi writer/maintenance process phải tuân thủ cùng thứ tự. Không để một process giữ FileLock rồi chờ JVM lock trong khi process khác làm ngược lại.

FileLock thường có semantics phụ thuộc OS/filesystem và không thay thế JVM lock. Trong cùng JVM, vùng khóa chồng lấn có thể gây OverlappingFileLockException.

## 30. Side effect bên ngoài không thể tự replay như file

Recovery không nên trực tiếp gửi email, gọi API thanh toán hoặc phát sự kiện ra hệ thống khác mỗi lần replay log. Những side effect này có thể xảy ra nhiều lần.

Dùng transactional outbox:

1. Transaction ghi thay đổi dữ liệu và một outbox record có event ID.
2. Commit transaction bền vững.
3. Worker đọc outbox và gửi event.
4. Consumer deduplicate bằng event ID.
5. Outbox được đánh dấu delivered sau khi xác nhận theo protocol.

Nếu worker crash sau khi gửi nhưng trước khi đánh dấu delivered, event có thể được gửi lại. Consumer cần idempotency key hoặc inbox deduplication. Không tuyên bố exactly-once nếu hệ thống ngoài không hỗ trợ giao thức tương ứng.

## 31. Java: kiểm tra trạng thái file trước khi replay

Ví dụ helper kiểm tra file đích theo digest:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;

static boolean hasExpectedContent(
        Path path,
        byte[] expected) throws IOException {

    if (!Files.exists(path)) {
        return false;
    }

    byte[] actual = Files.readAllBytes(path);
    return Arrays.equals(sha256(actual), sha256(expected));
}

static byte[] sha256(byte[] bytes) {
    try {
        return MessageDigest.getInstance("SHA-256").digest(bytes);
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("SHA-256 không có trong Java runtime", e);
    }
}
~~~

Ví dụ này phù hợp với file nhỏ. Với file lớn, tính digest theo stream để tránh nạp toàn bộ file vào heap. Digest xác minh nội dung nhưng không thay thế kiểm tra file identity, generation và quyền truy cập.

Nếu target đã có nội dung mong đợi, recovery có thể xem bước ghi đã hoàn tất. Nếu target có nội dung khác, không tự ghi đè khi chưa xác định generation và transaction ownership.

## 32. Crash matrix: recovery crash nhiều lần

| Điểm crash | Trạng thái bền vững có thể có | Lần recovery tiếp theo |
|---|---|---|
| Trước khi đọc log | Không có thay đổi recovery | Bắt đầu lại từ checkpoint |
| Sau analysis, trước progress marker | Data chưa đổi | Chạy analysis lại |
| Sau redo một file, trước file kế | Một số file đã có after-image | Version guard bỏ qua file đã redo |
| Sau write, trước force | Nội dung file không chắc bền vững | Đọc checksum/version; redo lại nếu cần |
| Sau force, trước marker | Data đã bền vững, marker cũ | Version guard nhận ra đã áp dụng |
| Sau CLR force, trước undo page write | CLR bền vững, page chưa undo | Redo CLR |
| Sau undo page force, trước next CLR | CLR mô tả thao tác đã hoàn tất | Tiếp tục từ undoNextLSN |
| Sau checkpoint file force, trước pointer replace | Checkpoint candidate | Dùng checkpoint cũ |
| Sau pointer replace, trước log cleanup | Checkpoint mới active, log cũ còn | Dùng checkpoint mới, cleanup sau |
| Sau completion marker, trước startup unlock | Recovery có thể đã xong | Xác minh marker và generation rồi mở traffic |

Crash matrix phải được kiểm tra bằng fault injection, không chỉ suy luận trên giấy.

## 33. Kiểm thử recovery có thể chạy lặp

Một test hữu ích:

1. Tạo store với nhiều file và transaction log.
2. Tạo transaction gồm nhiều update.
3. Chọn một điểm fault injection.
4. Dừng process đúng điểm đó.
5. Restart và chạy recovery.
6. Dừng recovery lần nữa ở một điểm khác.
7. Restart tiếp và chạy recovery.
8. Lặp cho đến khi recovery hoàn tất.
9. Chạy recovery thêm một lần nữa để xác nhận trạng thái ổn định.
10. Kiểm tra tất cả file, sequence, checksum và invariant nghiệp vụ.

Các assertion cần có:

- Redo không nhân đôi delta.
- Undo không hoàn tác transaction đã commit.
- CLR không bị áp dụng sai thứ tự.
- PageLSN không vượt log durable LSN.
- Không có file thiếu hoặc generation trộn.
- Recovery complete marker chỉ xuất hiện khi dữ liệu đã bền vững.
- Chạy recovery thêm lần nữa không làm thay đổi kết quả.

## 34. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Replay phép cộng/trừ không guard | Giá trị thay đổi nhiều lần | After-image tuyệt đối hoặc dedup theo LSN |
| Đánh dấu hoàn tất trước data force | Recovery bỏ qua dữ liệu chưa bền vững | Data force trước marker |
| Ghi pageLSN riêng trước payload | Recovery tin nhầm page đã cập nhật | Cập nhật version và data như một đơn vị |
| Undo không ghi CLR/progress | Recovery có thể lặp hoặc bỏ sót undo | CLR và undoNextLSN |
| Append lại không kiểm tra operation ID | Record trùng | Dedupe trong cùng writer lock |
| Rename không xác minh generation | Thay nhầm file | Pointer chứa generation và checksum |
| Recovery chạy cùng writer | Ghi đè update mới | Recovery lock độc quyền |
| Xóa log trước checkpoint durable | Mất thông tin redo/undo | Checkpoint pointer và low-water mark |
| Xóa file cũ chỉ theo tuổi | Xóa file reader/backup đang dùng | Lease, pin và manifest reference |
| Gửi side effect trong replay | Email/event bị lặp | Outbox và consumer dedup |
| Chỉ test recovery một lần | Bỏ sót crash trong recovery | Lặp fault injection nhiều epoch |

## 35. Quy trình triển khai

Khi xây dựng recovery có thể chạy lại:

1. Định nghĩa transaction log record với LSN và transaction ID.
2. Chọn redo-only, undo-only hoặc undo/redo theo write protocol.
3. Định nghĩa before-image, after-image và file generation identity.
4. Chọn version guard/pageLSN hoặc CLR để nhận diện thao tác đã áp dụng.
5. Bảo đảm WAL trước mọi data force.
6. Ghi thao tác file theo kiểu tuyệt đối hoặc có operation ID.
7. Dùng framing, length limit và checksum cho log/data.
8. Lấy recovery lock trước khi sửa dữ liệu.
9. Chạy analysis, redo và undo theo protocol.
10. Ghi progress/checkpoint sau khi dữ liệu tương ứng đã bền vững.
11. Chỉ công bố recovery-complete marker sau khi mọi bước bắt buộc đã force.
12. Giữ log và backup tới khi low-water mark cho phép thu hồi.
13. Tách side effect bên ngoài qua outbox/idempotency key.
14. Kiểm thử crash tại mọi điểm write/force/marker và chạy recovery nhiều lần.

## Checklist thiết kế

Trước khi đưa recovery vào vận hành, hãy xác nhận:

- Mọi redo operation có thể lặp mà không nhân đôi thay đổi không?
- Mọi undo operation có before-image và thứ tự đảo ngược đúng không?
- Có LSN/version guard hoặc CLR để nhận diện bước đã áp dụng không?
- Data và pageLSN/checksum có được ghi theo đơn vị nhất quán không?
- WAL có được force trước data write/force không?
- Partial frame và torn page có thể được phát hiện không?
- Recovery lock có chặn writer bình thường không?
- Progress marker có được ghi sau data durability không?
- Checkpoint pointer có thể phục hồi nếu crash giữa publication không?
- Log chỉ được truncate sau khi low-water mark an toàn không?
- Append có operation ID/LSN để deduplicate không?
- File rename/delete có kiểm tra generation và reference không?
- Side effect bên ngoài có outbox hoặc idempotency protocol không?
- Có fault-injection test cho crash trong chính recovery không?
- Chạy recovery thêm một lần có giữ nguyên trạng thái cuối không?

## Kết luận

Phục hồi có thể chạy lại nhiều lần cần hai nền tảng: log đủ thông tin để biết trạng thái cần đạt và thao tác có thể lặp mà không tạo thêm tác động. Redo bằng after-image tuyệt đối, undo bằng before-image, LSN/version guard và CLR giúp recovery nhận ra công việc đã hoàn tất. Với append, delta và side effect bên ngoài, cần operation ID hoặc cơ chế deduplication.

Thứ tự bền vững vẫn là yếu tố quyết định: log trước data theo WAL, data trước progress marker, output trước pointer publication và checkpoint trước log truncation. Recovery phải chạy dưới khóa phù hợp, xác minh checksum/generation, rồi chỉ mở normal traffic khi trạng thái đã nhất quán.

Cuối cùng, hãy kiểm thử crash ngay trong recovery và chạy lại nhiều lần. Nếu lần chạy thứ hai làm dữ liệu thay đổi thêm, protocol chưa đủ idempotent. Khi mỗi bước có trạng thái xác định, version guard và bằng chứng bền vững, hệ thống có thể tiếp tục phục hồi sau nhiều lần process dừng mà không làm sai dữ liệu.

