# Tiếp tục hoặc hủy quá trình chuyển đổi bị gián đoạn

Khi ứng dụng thay đổi định dạng file, schema record hoặc cách tổ chức thư mục, nó thường phải chuyển dữ liệu hiện có sang phiên bản mới. Với kho dữ liệu lớn, migration có thể kéo dài nhiều phút hoặc nhiều giờ. Process có thể dừng giữa chừng vì mất điện, lỗi I/O, hết dung lượng, deploy mới hoặc bị người vận hành dừng. Khi khởi động lại, ứng dụng phải biết chính xác phần nào đã hoàn tất, phần nào chỉ mới ghi dở và liệu có thể tiếp tục hay nên hủy.

Một migration an toàn cần có **trạng thái bền vững, checkpoint, thao tác idempotent và commit point rõ ràng**. Không thể chỉ kiểm tra thư mục đích đã tồn tại rồi tiếp tục từ file kế tiếp: file hiện tại có thể bị cắt cụt, checkpoint có thể được ghi trước dữ liệu, hoặc nguồn đã thay đổi kể từ lần chạy trước.

Thiết kế dễ phục hồi nhất là giữ nguyên generation nguồn, ghi kết quả sang generation đích riêng, lưu tiến độ vào journal, xác minh toàn bộ kết quả rồi công bố generation mới bằng manifest/pointer. Trước commit, ứng dụng vẫn dùng nguồn cũ và có thể bỏ staging. Sau commit, generation mới là trạng thái active; muốn quay lại cần một migration rollback có kiểm soát.

## Migration có thể bị gián đoạn ở đâu?

Ví dụ một kho đang dùng schema version 3 và cần chuyển sang version 4:

~~~text
store/
  generations/
    gen-003/              # source schema v3
  migration/
    migrate-003-to-004/
      records-0001.tmp
      records-0002.bin
      progress.log
  CURRENT                 # vẫn trỏ gen-003
~~~

Quá trình có thể bị dừng ở nhiều thời điểm:

- Đã đọc source nhưng chưa ghi output.
- Đã ghi một phần output nhưng chưa force.
- Output đã force nhưng checkpoint chưa được append.
- Checkpoint đã force nhưng process chưa cập nhật bộ đếm trong RAM.
- Một số file đã chuyển xong, một file khác đang dở.
- Tất cả output đã ghi nhưng chưa hoàn tất validation.
- Destination đã sẵn sàng nhưng manifest chưa được publish.
- Pointer đã được thay nhưng đồng bộ directory metadata chưa xác nhận.

Các trường hợp này không có cùng cách xử lý. Cần một protocol để phân biệt dữ liệu đã bền vững, dữ liệu staging chưa commit và transaction đã commit nhưng response chưa được gửi.

## Nguyên tắc thiết kế

Một migration có khả năng resume/abort nên tuân thủ các nguyên tắc:

1. **Giữ nguồn bất biến:** migration đọc từ một source generation đã chốt; không sửa trực tiếp dữ liệu nguồn trong lúc chuyển đổi.
2. **Có migration ID ổn định:** mọi journal record, file staging và checkpoint đều gắn với cùng ID.
3. **Ghi tiến độ bền vững:** checkpoint chỉ được công bố sau khi output tương ứng đã được force.
4. **Batch idempotent:** chạy lại một batch không tạo dữ liệu trùng hoặc làm sai kết quả.
5. **Xác minh trước commit:** kiểm tra schema, count, checksum và invariant xuyên file.
6. **Một commit point:** reader chọn source hoặc destination qua manifest/pointer chung.
7. **Fence writer:** chỉ một migration worker được quyền thay đổi staging và publish.
8. **Giữ khả năng phục hồi:** không xóa source hoặc backup cho đến khi destination đã commit và retention cho phép.

Không coi việc tạo xong thư mục đích là migration đã bắt đầu bền vững, cũng không coi một file output tồn tại là file đó đã hoàn chỉnh.

## State machine của migration

Một state machine tường minh giúp quyết định có thể tiếp tục, hủy hay phải điều tra:

| State | Ý nghĩa | Có thể resume? | Có thể abort? |
|---|---|---:|---:|
| NEW | Chưa chuẩn bị staging | Có | Có |
| PREPARING | Đang tạo manifest/journal và thư mục đích | Có, sau khi xác minh | Có |
| COPYING | Đang chuyển file/batch | Có, từ checkpoint hợp lệ | Có |
| VALIDATING | Đang kiểm tra destination | Có, chạy lại validation | Có |
| READY_TO_COMMIT | Destination hợp lệ, chờ publish | Có | Có |
| COMMITTING | Đang publish manifest/pointer | Chỉ sau khi xác định commit outcome | Chỉ khi chứng minh chưa commit |
| COMMITTED | Destination đã được công bố | Không cần resume | Không phải abort; rollback là migration mới |
| ABORTING | Đã ghi ý định hủy, đang cleanup staging | Có thể tiếp tục cleanup | Đang thực hiện |
| ABORTED | Đã hủy trước commit | Không | Đã xong |
| NEEDS_REPAIR | Journal/output/source không khớp | Không tự động | Cần điều tra/repair |

Luồng cơ bản:

~~~text
NEW -> PREPARING -> COPYING -> VALIDATING -> READY_TO_COMMIT
                                                   |
                                                   v
                                              COMMITTING
                                                   |
                                                   v
                                               COMMITTED

PREPARING / COPYING / VALIDATING / READY_TO_COMMIT
          |
          v
       ABORTING -> ABORTED

Bất kỳ state nào có metadata mâu thuẫn hoặc checksum sai không giải thích được
          |
          v
      NEEDS_REPAIR
~~~

State trong journal là bằng chứng phục hồi. Biến trạng thái trong RAM chỉ là cache và sẽ mất sau crash. Nếu state cuối cùng là COMMITTING, ứng dụng phải đọc pointer/manifest và đối chiếu transaction ID để xác định commit đã xảy ra chưa.

## Lưu migration manifest và journal

Migration manifest mô tả kế hoạch và danh tính nguồn/đích. Ví dụ:

| Field | Mục đích |
|---|---|
| migrationId | UUID hoặc ID duy nhất của lần chuyển đổi |
| storeId | Định danh kho |
| sourceGeneration | Generation nguồn đã chốt |
| sourceSchemaVersion | Schema đang đọc |
| targetGeneration | Generation đích riêng |
| targetSchemaVersion | Schema cần tạo |
| migrationCodeVersion | Phiên bản logic chuyển đổi |
| startedAt | Thời điểm chẩn đoán |
| lastCheckpoint | ID checkpoint cuối đã xác minh |
| state | State machine hiện tại |
| sourceManifestDigest | Digest manifest nguồn |

Journal ghi các sự kiện theo thứ tự, ví dụ:

~~~text
MIGRATION_BEGIN id=m-104 source=gen-003 target=gen-004
FILE_BEGIN id=m-104 file=customers-00
BATCH_DONE id=m-104 file=customers-00 sourceOffset=0 targetOffset=8192
BATCH_DONE id=m-104 file=customers-00 sourceOffset=4096 targetOffset=12288
FILE_DONE id=m-104 file=customers-00 sha256=...
FILE_BEGIN id=m-104 file=orders-00
...
STATE id=m-104 value=VALIDATING
STATE id=m-104 value=READY_TO_COMMIT
~~~

Journal nên có framing, sequence và checksum/CRC để nhận diện record cuối bị cắt cụt. Mỗi record cần chứa migration ID; record thuộc migration khác phải bị từ chối. Có thể dùng append-only journal hoặc một checkpoint file thay thế an toàn, nhưng phải có quy tắc rõ ràng về thứ tự durability.

Trong giai đoạn PREPARING, hãy tạo migration directory, journal và các staging file cần thiết trước khi ghi checkpoint đầu tiên. Force nội dung khởi tạo và đồng bộ directory entry theo khả năng của nền tảng. Nếu file mới chỉ được force nhưng tên file chưa bền vững sau power loss, journal có thể trỏ đến một output không còn tồn tại. Java NIO không cung cấp cách force thư mục portable trên mọi provider; cần xác minh cơ chế của hệ điều hành/FileStore triển khai.

Không chỉ lưu một phần trăm hoàn thành. Con số 75% không cho biết batch cuối đã force chưa, output offset nào hợp lệ hoặc file nào cần chạy lại.

## Checkpoint phải theo sau dữ liệu đã force

Với migration theo batch, checkpoint nên lưu ít nhất:

- File ID hoặc partition ID.
- Source generation và source offset tiếp theo.
- Target generation và target offset tiếp theo.
- Sequence/record ID cuối đã chuyển.
- Batch ID.
- Digest hoặc checksum của output batch.
- Migration code/schema version.

Thứ tự an toàn:

1. Đọc một batch từ source generation bất biến.
2. Chuyển đổi và ghi output vào staging.
3. Force output file; nếu đây là file vừa tạo, bảo đảm directory entry của nó đã được đồng bộ theo durability contract.
4. Tính/ghi nhận checksum của batch.
5. Append checkpoint record vào journal.
6. Force journal.
7. Chỉ sau đó cập nhật progress trong RAM hoặc báo batch hoàn tất.

Nếu crash sau bước 3 nhưng trước bước 6, output có thể chứa batch chưa được checkpoint. Khi resume, truncate output về target offset của checkpoint cuối hoặc ghi đè batch tại đúng offset đã xác định. Không được tự tăng source offset chỉ vì thấy byte ở target.

Nếu checkpoint đã force nhưng output tương ứng không còn tồn tại hoặc checksum sai, đây là mâu thuẫn durability. Không tự bỏ qua checkpoint; chuyển NEEDS_REPAIR và kiểm tra source/backup.

## Thiết kế batch idempotent

Một batch có thể được chạy lại sau crash. Để kết quả không bị nhân đôi:

- Tạo batch ID ổn định từ migration ID, file ID và source range.
- Output được ghi tại offset xác định hoặc vào file staging riêng có tên xác định.
- Checkpoint chỉ ghi một lần theo batch ID; duplicate record phải được nhận diện.
- Chuyển đổi cùng source bytes và cùng migration code version phải tạo output giống nhau.
- Nếu output batch đã tồn tại, xác minh checksum trước khi quyết định tái sử dụng.
- Nếu output không khớp, ghi lại từ checkpoint trước đó hoặc chuyển repair; không nối tiếp mù quáng.

Với record-oriented migration, có thể dùng source record ID/version làm idempotency key. Với file lớn, dùng source offset + length + digest làm batch identity. Không dùng timestamp hiện tại làm batch ID vì retry sẽ tạo ID khác.

Nếu phép chuyển đổi không deterministic (ví dụ chèn thời gian hiện tại hoặc random ID), hãy tạo giá trị đó một lần và ghi vào journal/input mapping để retry dùng lại cùng giá trị.

## Quy trình resume sau khi process khởi động lại

Khi khởi động, ứng dụng không nên tự động tiếp tục mọi thư mục migration đang tồn tại. Trước hết cần lấy quyền sở hữu và xác minh state:

1. Mở lock file ổn định và lấy exclusive lock hoặc fencing token.
2. Đọc CURRENT để biết generation đang active.
3. Đọc migration manifest và journal đúng migration ID.
4. Kiểm tra source generation còn tồn tại, manifest digest và schema version vẫn khớp.
5. Parse journal đến record cuối hoàn chỉnh; bỏ qua tail journal bị cắt cụt theo framing đã định nghĩa.
6. Xác minh checkpoint cuối và output tương ứng.
7. Kiểm tra migration code version có tương thích với journal không.
8. Xác định state và chọn resume, abort hoặc NEEDS_REPAIR.
9. Nếu resume, truncate output chưa checkpoint về offset bền vững cuối cùng rồi chạy lại batch tiếp theo.
10. Sau khi hoàn tất, chạy validation đầy đủ trước commit.

### Quyết định theo trạng thái

| Phát hiện khi startup | Hành động |
|---|---|
| Không có journal, staging rỗng | Có thể khởi tạo migration mới |
| Journal hợp lệ, source generation còn nguyên, checkpoint hợp lệ | Resume |
| Journal có tail cuối bị cắt cụt, mọi record trước đó hợp lệ | Bỏ tail chưa hoàn chỉnh rồi xác minh checkpoint cuối |
| Output dài hơn checkpoint | Truncate staging về target offset checkpoint sau khi xác minh |
| Output ngắn hơn checkpoint hoặc checksum checkpoint sai | NEEDS_REPAIR |
| Source generation đã bị xóa hoặc thay đổi | Không resume; phục hồi source từ backup hoặc điều tra |
| Migration code version không tương thích | Chạy đúng binary tương thích hoặc viết migration tiếp nối có version rõ ràng |
| CURRENT đã trỏ target generation và manifest hợp lệ | Đánh dấu/khôi phục COMMITTED, không chạy lại migration |
| CURRENT trỏ source nhưng target đã hoàn tất validation | Có thể tiếp tục từ READY_TO_COMMIT |
| Không xác định được pointer đã publish hay chưa | Read-only/outcome unknown cho đến khi đối chiếu transaction ID |

## Ví dụ Java: ghi batch rồi mới ghi checkpoint

Ví dụ sau minh họa thứ tự ghi một batch vào staging file. Hàm chuyển đổi và hàm encode checkpoint được lược bớt; trong triển khai thật, checkpoint phải là frame có length, version và checksum.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

record Checkpoint(
    long sourceOffset,
    long targetOffset,
    long lastRecordSequence,
    String batchId,
    byte[] outputSha256
) {
    Checkpoint {
        outputSha256 = outputSha256.clone();
    }

    @Override
    public byte[] outputSha256() {
        return outputSha256.clone();
    }
}

final class MigrationBatchWriter {
    static Checkpoint writeBatch(
            Path targetPath,
            FileChannel journal,
            Checkpoint previous,
            byte[] convertedBatch,
            long nextSourceOffset,
            long lastSequence,
            String batchId,
            byte[] batchSha256)
            throws IOException, NoSuchAlgorithmException {

        if (previous == null || convertedBatch == null
                || batchId == null || batchId.isBlank()
                || batchSha256 == null || batchSha256.length != 32
                || previous.sourceOffset() < 0
                || previous.targetOffset() < 0
                || nextSourceOffset <= previous.sourceOffset()
                || lastSequence < previous.lastRecordSequence()) {
            throw new IOException("Checkpoint không hợp lệ");
        }
        byte[] actualBatchSha256 =
            MessageDigest.getInstance("SHA-256").digest(convertedBatch);
        if (!MessageDigest.isEqual(actualBatchSha256, batchSha256)) {
            throw new IOException("Batch digest không khớp");
        }

        try (FileChannel target = FileChannel.open(
                targetPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {

            long checkpointOffset = previous.targetOffset();
            if (target.size() < checkpointOffset) {
                throw new IOException(
                    "Output ngắn hơn checkpoint; cần repair");
            }

            // Loại bỏ phần output có thể đã ghi sau checkpoint trước crash.
            target.truncate(checkpointOffset);
            long nextTargetOffset =
                Math.addExact(checkpointOffset, convertedBatch.length);
            writeFullyAt(
                target,
                ByteBuffer.wrap(convertedBatch),
                checkpointOffset);
            target.force(true);

            Checkpoint next = new Checkpoint(
                nextSourceOffset,
                nextTargetOffset,
                lastSequence,
                batchId,
                actualBatchSha256);

            // Frame checkpoint phải có length/version/CRC và được append.
            appendCheckpointFrame(journal, next);
            journal.force(true);
            return next;
        } catch (ArithmeticException overflow) {
            throw new IOException("Offset overflow", overflow);
        }
    }

    private static void writeFullyAt(
            FileChannel channel,
            ByteBuffer buffer,
            long position) throws IOException {
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer, position);
            if (written == 0) {
                Thread.yield();
                continue;
            }
            position += written;
        }
    }

    private static void appendCheckpointFrame(
            FileChannel journal,
            Checkpoint checkpoint) throws IOException {
        // Serialize một journal frame có checksum; triển khai theo format
        // của ứng dụng và không ghi object serialization mặc định.
        ByteBuffer frame = encodeCheckpointFrame(checkpoint);
        while (frame.hasRemaining()) {
            journal.write(frame);
        }
    }
}
~~~

Đoạn mã giả định journal channel đã được mở ở chế độ append/đúng vị trí cuối hợp lệ và chỉ có một migration writer. batchSha256 phải là SHA-256 của chính convertedBatch sau khi encode target; checkpoint lưu digest này để resume xác minh output batch. appendCheckpointFrame và encodeCheckpointFrame phải tạo record có framing và CRC; journal cần được scan/truncate về tail hợp lệ trước khi resume. Không chia sẻ cùng một FileChannel journal cho nhiều writer không có lock.

Để ví dụ đáp ứng durability sau power loss, target staging file và journal nên được tạo trong PREPARING, force và đồng bộ directory entry trước khi bắt đầu checkpoint. Đoạn code chỉ minh họa ghi batch; nó không thay thế bước khởi tạo và đồng bộ thư mục theo nền tảng.

Khi resume, đọc checkpoint cuối hợp lệ, xác minh output có ít nhất targetOffset byte, kiểm tra digest prefix nếu format yêu cầu, rồi truncate phần byte vượt checkpoint. Nếu output ngắn hơn checkpoint hoặc prefix checksum sai, không tự đặt offset mới theo kích thước file; chuyển NEEDS_REPAIR.

## Validation trước khi commit

Chuyển đổi xong từng file không có nghĩa toàn bộ migration hợp lệ. Trước commit cần kiểm tra:

- Tất cả file đầu vào dự kiến đã được xử lý.
- Mọi file output tồn tại, kích thước và digest khớp manifest.
- Record count hoặc entity count không bị thiếu/trùng ngoài quy tắc.
- Schema version và format header đúng target.
- Index được rebuild hoặc cập nhật đúng generation.
- Sequence/checkpoint không có khoảng trống ngoài quy tắc.
- Tombstone, ID, reference và invariant nghiệp vụ còn đúng.
- Migration ID/source generation/target generation nhất quán trong mọi metadata.
- Có đủ dung lượng và khả năng publish theo durability contract.

Validation nên có thể chạy lại mà không thay đổi dữ liệu. Nếu phát hiện mismatch, giữ staging để điều tra hoặc tạo lại từ source; không publish một destination chỉ gần đúng.

## Commit migration bằng manifest/pointer

Khi validation đạt, migration chuyển READY_TO_COMMIT. Destination đã hoàn chỉnh nhưng chưa được reader sử dụng. Commit cần một điểm publish chung:

1. Ghi target manifest với source generation, target schema, migration ID, file list, size và digest.
2. Force mọi output và manifest.
3. Xác minh lại manifest và các file được tham chiếu.
4. Ghi pointer tạm trỏ đến target generation.
5. Force pointer tạm.
6. Atomic move pointer tạm thành CURRENT.
7. Đồng bộ directory metadata theo khả năng nền tảng nếu hợp đồng yêu cầu.
8. Ghi/đánh dấu migration COMMITTED và trả receipt.

Pointer/manifest là commit point logic. Nếu crash trước publish, source vẫn active. Nếu crash sau publish nhưng trước khi journal ghi COMMITTED, startup phải kiểm tra CURRENT: nếu pointer trỏ target generation có manifest hợp lệ và migration ID khớp, đánh dấu migration committed thay vì chạy lại.

Nếu atomic move đã xảy ra nhưng directory sync hoặc phản hồi bị lỗi, kết quả có thể là outcome unknown. Không bắt đầu một migration mới hoặc retry với ID khác. Đọc CURRENT, manifest và transaction ID để xác định trạng thái; nếu chưa thể xác minh, giữ read-only.

## Khi nào nên abort?

Abort phù hợp khi migration chưa commit và có lý do khiến việc tiếp tục không an toàn hoặc không còn cần thiết:

- Source generation không còn khớp digest đã chốt.
- Migration code/schema mapping bị phát hiện sai.
- Target format không tương thích với phiên bản ứng dụng triển khai.
- Destination thiếu file hoặc checkpoint không thể xác minh.
- Hết dung lượng hoặc lỗi thiết bị khiến staging không thể hoàn tất.
- Người vận hành hủy kế hoạch trước commit.
- Một migration mới thay thế kế hoạch cũ, nhưng source vẫn còn nguyên và chưa publish.

Không abort chỉ vì process bị dừng bình thường hoặc một batch chưa hoàn tất. Nếu source và checkpoint hợp lệ, resume thường ít tốn kém hơn. Nếu có thể xác minh batch chưa checkpoint và ghi lại idempotent, hãy tiếp tục.

## Quy trình abort an toàn

Với mô hình source bất biến + target staging:

1. Lấy exclusive migration lock/fencing token.
2. Xác minh migration chưa commit bằng CURRENT/manifest.
3. Ngừng worker và chờ mọi I/O đang chạy kết thúc.
4. Append state ABORTING vào journal rồi force.
5. Giữ lại manifest, journal và log cần thiết cho audit.
6. Đánh dấu target generation là orphan/aborted.
7. Xóa staging theo retention policy sau khi chắc chắn không có reader hoặc process khác sử dụng.
8. Append ABORTED và force nếu journal vẫn được giữ.
9. Xác minh CURRENT vẫn trỏ source generation.

Không xóa source generation khi abort. Không xóa journal trước khi lưu record chứng minh migration chưa commit. Cleanup nên có thể chạy lại; nếu crash trong cleanup, lần sau tiếp tục xóa các file staging còn lại.

Nếu dùng in-place migration, abort phức tạp hơn: cần undo log đầy đủ hoặc bản backup có thể restore. Không thể chỉ xóa file tạm để quay lại nếu một phần source đã bị ghi đè.

## Resume hay abort: ma trận quyết định

| Tình huống | Quyết định | Lý do |
|---|---|---|
| Output và checkpoint khớp, source bất biến | Resume | Có thể tiếp tục batch kế tiếp |
| Output có byte vượt checkpoint, prefix checkpoint hợp lệ | Resume sau truncate staging | Byte vượt checkpoint chưa được commit |
| Output ngắn hơn checkpoint | NEEDS_REPAIR | Journal khẳng định dữ liệu bền vững nhưng output không còn đủ |
| Source digest thay đổi | Abort/restore source | Input không còn là snapshot đã chốt |
| Migration code thay đổi semantics | Abort hoặc chạy binary tương thích | Không trộn hai thuật toán trong một migration |
| Validation phát hiện lỗi có thể sửa từ source | Rebuild file/batch hoặc abort | Không publish output sai |
| Validation phát hiện lỗi không giải thích được | NEEDS_REPAIR | Cần điều tra nguồn |
| Target hợp lệ, CURRENT vẫn source | Resume commit | Destination đã sẵn sàng |
| CURRENT đã target, journal chưa ghi COMMITTED | Reconcile thành COMMITTED | Commit point đã xảy ra |
| CURRENT không đọc được hoặc trỏ generation thiếu | Read-only/NEEDS_REPAIR | Không thể xác định trạng thái active |
| Đã COMMITTED và có ghi mới trên schema đích | Không abort bằng cách đổi pointer về source | Có thể mất các thay đổi sau commit |

## Rollback sau commit là một migration khác

Trước commit, hủy migration chỉ cần bỏ staging vì source vẫn active. Sau commit, destination đã trở thành dữ liệu chính. Xóa destination và trỏ lại source có thể làm mất các cập nhật phát sinh sau cutover.

Muốn rollback sau commit, cần một trong các chiến lược:

- **Giữ old generation chỉ để đọc:** nếu chưa có ghi mới và cutover chưa cho phép mutation, có thể chuyển pointer về generation cũ sau khi xác minh.
- **Reverse migration:** chuyển dữ liệu schema mới về schema cũ bằng một migration có ID/journal/checkpoint riêng.
- **Change log/dual-write:** lưu mọi thay đổi sau cutover theo dạng có thể replay hoặc áp dụng ngược vào generation cũ.
- **Restore backup:** phục hồi bản backup và chấp nhận RPO tương ứng; phải thông báo rõ các giao dịch có thể mất.

Không gọi rollback là abort sau khi commit. Đây là một transaction mới, có validation và commit point riêng. Nếu schema mới chứa thông tin không biểu diễn được ở schema cũ, reverse migration có thể mất dữ liệu; phải định nghĩa chính sách chuyển đổi rõ ràng trước khi cutover.

## Nhiều worker hoặc nhiều process cùng migration

Chỉ một worker được sở hữu migration state tại một thời điểm, trừ khi thiết kế partition rõ ràng. Nếu nhiều process cùng chạy resume:

- Cùng đọc checkpoint C.
- Cùng xử lý batch tiếp theo.
- Cùng ghi vào một output offset.
- Cùng append checkpoint hoặc publish manifest.

Kết quả có thể là record trùng, checkpoint đảo thứ tự hoặc output bị ghi đè.

Dùng lock file ổn định, single coordinator hoặc lease với fencing token. Lock phải được lấy trước khi đọc checkpoint và giữ trong vùng thay đổi/publish. Nếu dùng lease, mọi lần ghi checkpoint và commit cần kiểm tra token hiện hành để process cũ không thể tiếp tục sau khi lease hết hạn.

Nếu chia migration theo partition, mỗi partition cần checkpoint riêng và manifest tổng hợp chỉ publish khi mọi partition đã hoàn tất/được xác minh. Không dùng một progress counter toàn cục nếu không thể xác định partition nào đã commit.

## Migration có writer đang hoạt động

Nếu ứng dụng tiếp tục nhận ghi trong lúc migration, source snapshot tại thời điểm bắt đầu sẽ nhanh chóng cũ. Có một số lựa chọn:

1. **Pause writes:** chặn ghi, chốt source generation, migrate, validate và cutover. Đơn giản nhưng có downtime ghi.
2. **Snapshot + change log:** chụp source tại sequence S, migrate snapshot, sau đó replay log thay đổi sau S vào destination.
3. **Dual-write:** ghi vào cả schema cũ và mới trong giai đoạn chuyển tiếp. Cần transaction/repair protocol để tránh hai bản lệch nhau.
4. **Read compatibility layer:** giữ dữ liệu cũ và đọc được cả hai format trong một khoảng thời gian, sau đó cutover.

Với snapshot + change log, quy trình thường là:

- Chốt S và source generation.
- Migrate snapshot đến S trong background.
- Replay event S+1 trở đi vào target.
- Đóng admission ghi trong thời gian ngắn, chốt sequence cuối T.
- Replay phần còn lại đến T và xác minh.
- Publish target generation tại T.
- Mở lại ghi theo schema mới.

Không cutover khi target mới chỉ bắt kịp gần tail. Phải có barrier cuối để bảo đảm không còn event bị bỏ sót giữa lần replay cuối và pointer publish.

## Ví dụ layout thư mục

~~~text
store/
  CURRENT
  generations/
    gen-003/
      manifest.bin
      records.dat
      index.bin
    gen-004/
      manifest.bin
      records.dat
      index.bin
  migrations/
    m-104/
      migration.json
      progress.log
      staging/
        records.part
        index.part
~~~

gen-003 là source bất biến; m-104/staging là vùng làm việc; gen-004 chỉ được tạo/publish sau validation. CURRENT chỉ trỏ đến một generation active. Các file tạm và journal không được reader nghiệp vụ coi là dữ liệu active.

## Bảo vệ nguồn và dung lượng

Migration thường cần thêm dung lượng vì source và target cùng tồn tại. Trước khi bắt đầu:

- Ước tính kích thước output và temporary overhead.
- Dự trữ dung lượng cho journal, manifest và validation.
- Giữ khoảng trống cho recovery hoặc cleanup.
- Kiểm tra quota, quyền ghi và FileStore.
- Xác minh backup/source generation có thể đọc.

Không xóa source để giải phóng chỗ trước khi target commit. Nếu không đủ dung lượng cho hai generation, cần chiến lược khác đã được thiết kế như chunked replacement có WAL/undo; không tự chuyển sang ghi đè source giữa chừng.

## Bảo mật và tính tương thích

Migration có thể đọc mọi record và tạo file mới, vì vậy cần:

- Giới hạn đường dẫn trong storage root; không nhận path tùy ý từ manifest không xác thực.
- Kiểm tra symlink và file type theo policy.
- Giới hạn record length, file size và số entry trước khi cấp phát.
- Không deserialize class tùy ý từ dữ liệu cũ.
- Ghi rõ source/target schema và migration code version.
- Không downgrade tự động nếu format mới có dữ liệu không biểu diễn được ở format cũ.
- Giữ quyền truy cập staging/journal phù hợp vì chúng có thể chứa dữ liệu nhạy cảm.

Nếu binary mới tiếp tục một migration cũ, nó phải hiểu chính xác format journal và semantics của checkpoint. Nếu không tương thích, chạy lại binary tương thích hoặc tạo một quy trình migration mới sau khi xác minh state; không sửa version trong manifest để ép resume.

## Kiểm thử crash và resume/abort

Các ca quan trọng:

1. Crash trước khi ghi output batch.
2. Crash giữa lúc ghi batch, trước force.
3. Crash sau force output nhưng trước checkpoint.
4. Crash sau force checkpoint.
5. Crash sau khi một file hoàn tất nhưng file kế tiếp đang dở.
6. Journal tail bị cắt cụt; parser chỉ bỏ record cuối không hoàn chỉnh theo framing.
7. Output dài hơn checkpoint; resume truncate phần chưa checkpoint và ghi lại batch.
8. Output ngắn hơn checkpoint hoặc checksum sai; chuyển NEEDS_REPAIR.
9. Source generation thay đổi hoặc bị thiếu; không tiếp tục với input khác.
10. Migration code version không tương thích; từ chối resume.
11. Crash trong validation; validation chạy lại an toàn.
12. Crash trước pointer publish; CURRENT vẫn source.
13. Crash sau pointer publish nhưng trước journal COMMITTED; startup reconcile theo CURRENT/manifest.
14. Crash trong abort cleanup; lần sau cleanup tiếp tục idempotent.
15. Hai process cùng resume; lock/fencing ngăn ghi trùng.
16. Writer tiếp tục trong lúc migration; barrier cuối không bỏ sót event.
17. Rollback sau commit khi đã có write mới; reverse migration/change log bảo toàn dữ liệu.
18. Hết dung lượng giữa migration; source vẫn nguyên vẹn và không publish target thiếu.

Sau mỗi lần test, mở một process mới và xác minh trạng thái trên đĩa: CURRENT, manifest, journal, checkpoint, output digest, record count và invariant nghiệp vụ. Không chỉ kiểm tra biến progress trong RAM.

## Quy trình vận hành

1. **Chốt nguồn:** xác minh source generation, schema version và manifest digest.
2. **Tạo migration ID:** ghi kế hoạch và target generation vào manifest/journal.
3. **Lấy quyền sở hữu:** lock hoặc fencing token để chỉ một worker điều khiển migration.
4. **Chuyển theo batch:** batch ID ổn định, output idempotent.
5. **Force rồi checkpoint:** output phải bền vững trước checkpoint.
6. **Resume có kiểm tra:** xác minh journal, source và output trước khi tiếp tục.
7. **Abort trước commit:** ghi ABORTING, giữ evidence và dọn staging có thể chạy lại.
8. **Validate toàn bộ:** checksum, schema, record count, index và invariant.
9. **Commit một lần:** publish manifest/pointer chung rồi xác nhận COMMITTED.
10. **Giữ source:** chỉ cleanup sau retention, backup và rollback window.
11. **Rollback nếu cần:** thực hiện migration ngược hoặc restore có RPO rõ ràng.
12. **Quan sát:** theo dõi state, batch, bytes, checkpoint, retry, lỗi và dung lượng.

## Kết luận

Một migration bị gián đoạn chỉ có thể tiếp tục an toàn khi ứng dụng xác minh được source generation, journal, checkpoint và output tương ứng. Hãy ghi output trước, force dữ liệu rồi mới force checkpoint; thiết kế batch idempotent để retry không tạo dữ liệu trùng. Trước commit, có thể abort bằng cách bỏ staging và giữ source. Sau commit, rollback là một migration mới vì destination đã trở thành dữ liệu active và có thể đã nhận thêm thay đổi. Một manifest/pointer chung làm rõ commit point, còn state machine và crash tests giúp startup quyết định resume, abort hay chuyển sang NEEDS_REPAIR mà không phải đoán.
