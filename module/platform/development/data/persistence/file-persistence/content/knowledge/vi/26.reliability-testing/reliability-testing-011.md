# Kiểm thử sao lưu và phục hồi với dữ liệu đã kiểm chứng

Một quy trình backup chỉ đáng tin khi dữ liệu được phục hồi có thể đọc, có cấu trúc hợp lệ và giữ nguyên ý nghĩa nghiệp vụ tại recovery point đã chọn. Việc job backup kết thúc với exit code 0 hoặc tất cả file đã được copy không chứng minh hệ thống có thể khôi phục. File có thể thiếu, checksum sai, snapshot không nhất quán, WAL bị đứt đoạn, index trỏ sai offset hoặc ứng dụng hiện tại không hiểu schema được lưu trong backup.

Kiểm thử backup và restore cần một bộ dữ liệu chuẩn đã được xác minh trước. Bộ dữ liệu này đóng vai trò test oracle: sau khi backup và restore, hệ thống so sánh byte, record, quan hệ tham chiếu, sequence và invariant nghiệp vụ với trạng thái mong đợi. Nếu chỉ restore rồi đọc thử vài file, test có thể bỏ sót record bị mất, transaction bị áp dụng hai lần hoặc dữ liệu cũ xuất hiện trở lại.

Bài học này xây dựng chiến lược kiểm thử đầu cuối cho file persistence trong Java: tạo dữ liệu chuẩn, chụp snapshot nhất quán, kiểm tra backup artifact, phục hồi vào staging, replay journal, đối soát dữ liệu, tiêm lỗi, kiểm tra tương thích phiên bản và đo RPO/RTO. Các test phải chạy trong môi trường cô lập, có thể lặp lại và tạo được bằng chứng rõ ràng trước khi cho phép cutover.

## 1. Mục tiêu của kiểm thử backup và restore

Một test suite tốt phải trả lời được:

- Backup chứa đúng dữ liệu đã commit tại recovery point hay không?
- Snapshot có nhất quán giữa data, index, manifest và metadata không?
- WAL/journal có đủ segment và đúng thứ tự để replay không?
- File sau restore có đúng kích thước và checksum không?
- Record có parse được, đúng schema và không bị truncate không?
- Quan hệ tham chiếu, key uniqueness và invariant nghiệp vụ có còn đúng không?
- Transaction chưa commit có bị loại bỏ đúng cách không?
- Transaction đã commit có được phục hồi đúng một lần không?
- Ứng dụng và migration tool có hỗ trợ schema/format vừa phục hồi không?
- Backup hỏng, thiếu file, thiếu key hoặc crash giữa restore có bị phát hiện và giữ ở trạng thái an toàn không?
- Restore có đạt RPO/RTO đã cam kết không?
- Sau restore, hệ thống có thể tiếp tục ghi, backup lần tiếp theo và restore lại được không?

Không gom tất cả thành một assertion "restore thành công". Nên phân tầng kiểm tra để biết lỗi thuộc artifact, storage format, logical data, compatibility hay vận hành.

## 2. Phân biệt backup job, backup artifact và restore drill

| Hoạt động | Điều được kiểm tra | Điều chưa chứng minh |
|---|---|---|
| Backup job test | Job chạy, tạo output và ghi manifest | Output có thể phục hồi đúng hay không |
| Artifact verification | File đủ, size/hash/signature hợp lệ | Record và nghiệp vụ có nhất quán hay không |
| Restore test | Có thể dựng store từ backup và WAL | Dữ liệu có đúng oracle và app có tương thích hay không |
| Restore drill | Quy trình đầy đủ từ chọn backup đến phục vụ lại | Khả năng phục hồi ở mọi lỗi hiếm gặp nếu chưa fault-inject |
| Disaster recovery exercise | Con người, hạ tầng, key, runbook và mục tiêu thời gian | Mọi sự cố tương lai đều được xử lý |

Backup job test vẫn cần thiết, nhưng không thay thế restore drill. Một backup chỉ được coi là có thể phục hồi sau khi đã được restore và xác minh theo một quy trình cụ thể.

## 3. Dữ liệu đã kiểm chứng là test oracle

Test oracle là nguồn dữ liệu độc lập mô tả kết quả đúng mà test sẽ so sánh. Với file storage, oracle nên được tạo trước khi chạy backup và lưu ngoài vùng đang được backup/restore kiểm tra.

Một record fixture có thể gồm:

- Logical key hoặc record ID.
- Schema version.
- Revision hoặc sequence.
- Payload canonical.
- Payload length.
- Digest mong đợi.
- Quan hệ tham chiếu đến record khác.
- Trạng thái nghiệp vụ mong đợi.

Ví dụ:

~~~text
recordId = order-000042
schemaVersion = 3
revision = 17
commitSequence = 820042
payload = canonical bytes
sha256 = digest(payload)
references = [customer-0007, product-0012]
state = COMMITTED
~~~

Oracle không nên chỉ lấy lại từ chính backup sau khi restore. Nếu expected values được tạo từ artifact đang kiểm tra, cùng một lỗi có thể tồn tại ở cả hai phía và test vẫn pass.

## 4. Xây dựng fixture có tính tái lập

Fixture cần xác định seed và quy tắc tạo dữ liệu. Không dựa vào thời gian hiện tại, UUID ngẫu nhiên không lưu lại hoặc thứ tự iteration không ổn định nếu muốn so sánh kết quả giữa các lần chạy.

Một bộ fixture có thể bao gồm:

- Record nhỏ, record lớn và record rỗng nếu schema cho phép.
- Key ở biên độ dài tối đa.
- Unicode, dấu tiếng Việt và chuỗi có ký tự escape.
- Giá trị số ở min/max và decimal boundary.
- Record có null/optional field.
- Record tham chiếu đến record khác.
- Tombstone/deleted record.
- Nhiều schema version được hỗ trợ.
- Record ở nhiều partition hoặc segment.
- Transaction gồm nhiều record cần commit cùng nhau.

Lưu manifest oracle với số lượng record, sequence range, logical bytes và digest. Nếu cần kiểm tra byte-for-byte, lưu digest từng file/record; nếu cần kiểm tra semantics, lưu expected model và invariant.

## 5. Hai lớp oracle: byte và logic

| Lớp | Ví dụ assertion | Phát hiện |
|---|---|---|
| Byte-level | SHA-256 file, CRC record, payload digest | Copy sai, bit flip, truncate |
| Structural | Header, length, framing, sequence, footer | Record thiếu, lệch offset, tail partial |
| Logical | Key, field, reference, state transition | Dữ liệu sai ý nghĩa |
| Transactional | Commit sequence, atomic group, deduplication | Transaction thiếu hoặc áp dụng lặp |
| Operational | Generation, schema, key ID, RPO/RTO | Không thể phục vụ hoặc phục hồi đúng policy |

Một file có SHA-256 đúng vẫn có thể chứa dữ liệu sai nếu dữ liệu sai đã được backup từ trước. Ngược lại, byte representation có thể khác nhưng model logic tương đương sau migration. Hãy xác định test nào yêu cầu byte equality và test nào yêu cầu semantic equality.

## 6. Tạo test dataset và lưu expected digest trong Java

Ví dụ helper tính SHA-256 theo streaming, phù hợp file lớn:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256(Path path)
        throws IOException, NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[64 * 1024];

    try (InputStream input = Files.newInputStream(path)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }
    return HexFormat.of().formatHex(digest.digest());
}
~~~

Ví dụ dùng HexFormat yêu cầu JDK 17 trở lên. Với JDK cũ hơn, dùng hex encoder đã được kiểm thử. Không đọc toàn bộ file vào byte[] chỉ để tính hash.

Khi tạo fixture:

1. Gọi chính writer production để serialize record.
2. Force/commit theo protocol thật.
3. Đọc lại bằng reader độc lập.
4. Tạo expected model và digest.
5. Ghi oracle vào test resource hoặc file manifest riêng.
6. Đánh dấu fixture bất biến trong suốt test.

Không tạo fixture bằng cách tự ghép byte khác với production writer nếu mục tiêu là kiểm tra format thật. Tuy nhiên, vẫn cần một số fixture byte thủ công để test parser với input malformed mà writer production không thể tạo.

## 7. Tạo dữ liệu chuẩn có transaction và sequence

Một bộ fixture hữu ích cần mô phỏng lịch sử thay đổi:

~~~text
S=100: snapshot baseline
101: create customer-7          COMMITTED
102: create order-42            COMMITTED
103: update inventory-3         COMMITTED
104: begin transaction T9
105: write order-43              PENDING_COMMIT
106: write inventory-4           PENDING_COMMIT
107: commit T9                   COMMITTED
108: delete legacy-order-2       COMMITTED (tombstone)
109: begin transaction T11
110: partial record              NOT COMMITTED
~~~

Test cần biết transaction nào đã commit tại target sequence. Khi restore đến 109, T9 phải được áp dụng vì có commit marker ở sequence 107; T11 không được áp dụng vì mới bắt đầu và chưa có commit marker. Phần write chưa commit phải được loại bỏ hoặc giữ trong recovery area theo format.

Không dùng timestamp làm oracle duy nhất cho thứ tự transaction. Sequence/LSN và commit marker là căn cứ chính nếu storage protocol cung cấp chúng.

## 8. Chụp snapshot nhất quán khi có writer

Backup online phải xác định snapshot point S và cách giữ các thay đổi sau S:

- Quiesce writer trong lúc chụp.
- Dùng filesystem snapshot.
- Dùng immutable generation.
- Chụp data tại S rồi replay WAL từ S+1.

Test cần chạy writer đồng thời với backup và xác minh backup không chứa trạng thái nửa transaction. Nếu một transaction cập nhật hai record, restore không được thấy chỉ một nửa đã commit.

Kịch bản:

1. Tạo dataset baseline đến sequence S.
2. Bắt đầu backup snapshot.
3. Writer tiếp tục tạo transaction có sequence S+1 trở đi.
4. Tạo transaction multi-record và commit marker.
5. Kết thúc backup.
6. Restore snapshot và replay WAL đến target T.
7. So sánh với oracle tại T.

Nếu backup contract chỉ hứa snapshot tại S, không yêu cầu dữ liệu sau S xuất hiện. Nếu contract hứa snapshot + WAL đến T, cần xác minh mọi commit đến T xuất hiện đúng một lần.

## 9. Kiểm tra consistency giữa data, index và manifest

Backup có thể chứa file data mới nhưng index cũ, hoặc manifest trỏ đến generation không tồn tại. Test nên kiểm tra:

- Data segment và index có cùng generation hoặc watermark tương thích.
- Manifest liệt kê đủ file bắt buộc.
- Index offset và length nằm trong file bounds.
- Key ở index khớp key đọc từ record.
- Sequence range của segment không overlap sai hoặc có gap không giải thích.
- Record count trong footer khớp số record parse được.
- Checkpoint không vượt committed sequence.
- Catalog references đều có target.
- Tombstone/deletion ledger được giữ trong backup set.

Nếu index có thể rebuild, test cả hai đường: restore index từ backup và rebuild index từ data. Hai kết quả cần cho cùng logical lookup theo contract.

## 10. Kiểm tra backup artifact trước restore

Trước khi restore:

1. Xác minh manifest signature/MAC nếu có.
2. Kiểm tra backup ID, store ID và base backup.
3. Xác minh file list, size và checksum.
4. Kiểm tra incremental chain liên tục.
5. Kiểm tra WAL segment range.
6. Kiểm tra schema/format/codec/key ID.
7. Kiểm tra không có path traversal hoặc duplicate path.
8. Xác nhận source backup immutable hoặc được pin trong suốt copy.

Không restore một backup artifact có manifest không xác thực rồi dùng checksum nằm trong cùng artifact làm bằng chứng duy nhất. Checksum phát hiện sai byte so với manifest; chữ ký/MAC mới xác minh nguồn tạo manifest nếu key được bảo vệ.

## 11. Restore vào staging directory

Mọi test restore nên dùng thư mục tạm riêng:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

Path staging = Files.createTempDirectory("restore-test-");
~~~

Không trỏ test đến active production storage. Dùng test fixture hoặc backup copy đã được kiểm soát. Sau test, dọn staging theo cleanup policy; nếu test đang kiểm tra crash recovery, có thể giữ staging artifact để điều tra và gắn test run ID.

Tách các bước:

- Copy/restore files.
- Verify file bytes.
- Parse và validate records.
- Replay WAL.
- Rebuild/verify index.
- Compare logical state với oracle.
- Compatibility check.
- Publish test generation hoặc khởi động app test.

Điều này giúp test chỉ rõ bước nào thất bại.

## 12. Test copy và checksum sau restore

Ví dụ JUnit 5 minh họa so sánh file đã restore với expected digest:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;

class RestoredArtifactTest {
    @Test
    void restoredSegmentMatchesVerifiedFixture() throws Exception {
        Path restored = Path.of("target/test-restore/data/segment-01.dat");
        String expectedSha256 =
                "replace-with-digest-from-independent-fixture-manifest";

        assertEquals(expectedSha256, sha256(restored));
    }
}
~~~

Đường dẫn và digest trong ví dụ là placeholder; test thực tế nên lấy fixture từ test resource đã được review. Không tính expected digest từ file restored ngay trong cùng test rồi so sánh với chính nó.

Ngoài checksum, xác minh file size và loại entry. Với file lớn, tính hash streaming và giới hạn số verifier chạy đồng thời để tránh làm cạn I/O.

## 12.1. Khung test round-trip với oracle

Các interface dưới đây là abstraction của test harness trong ứng dụng. Chúng giúp test thể hiện rõ nguồn dữ liệu chuẩn, backup, restore và bước verify; implementation thực tế sẽ gọi writer, backup service và recovery code của dự án.

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.util.Map;

record RestoreOracle(
        long targetSequence,
        String logicalDigest,
        Map<String, String> recordDigests) {}

record VerificationReport(
        boolean passed,
        long replayedThroughSequence,
        String logicalDigest,
        Map<String, String> recordDigests) {}

interface VerifiedFixture {
    RestoreOracle create(Path sourceStore) throws IOException;
}

interface BackupHarness {
    Path createBackup(Path sourceStore, Path backupDirectory,
                      long targetSequence) throws IOException;
}

interface RestoreHarness {
    void restore(Path backup, Path stagingStore,
                 long targetSequence) throws IOException;
}

interface StoreVerifier {
    VerificationReport verify(Path restoredStore,
                              RestoreOracle oracle) throws IOException;
}
~~~

Test JUnit có thể dùng các abstraction này:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class BackupRestoreRoundTripTest {
    @TempDir
    Path temp;

    @Test
    void restoredStoreMatchesIndependentOracle() throws Exception {
        Path source = Files.createDirectory(temp.resolve("source"));
        Path backupDirectory =
                Files.createDirectory(temp.resolve("backup"));
        Path staging = temp.resolve("restored");

        RestoreOracle oracle = fixture.create(source);
        Path backup = backupHarness.createBackup(
                source, backupDirectory, oracle.targetSequence());

        restoreHarness.restore(
                backup, staging, oracle.targetSequence());

        VerificationReport report = verifier.verify(staging, oracle);
        assertTrue(report.passed());
        assertEquals(oracle.targetSequence(),
                report.replayedThroughSequence());
        assertEquals(oracle.logicalDigest(), report.logicalDigest());
        assertEquals(oracle.recordDigests(), report.recordDigests());
    }
}
~~~

Các dependency fixture, backupHarness, restoreHarness và verifier được inject hoặc khởi tạo bởi test setup. Oracle được tạo từ source store đã commit và đọc xác minh trước backup; verifier đọc store đã restore. Hai bên không dùng chung file output để tính expected digest.

## 13. Test record framing và dữ liệu bị truncate

Tạo các bản copy lỗi có kiểm soát:

- Cắt file ở giữa header.
- Cắt sau header nhưng trước payload đủ length.
- Cắt giữa payload.
- Cắt checksum/footer.
- Ghi length lớn hơn phần byte còn lại.
- Ghi length âm hoặc làm offset + length overflow.
- Thay magic/version.
- Đổi một byte payload nhưng giữ checksum cũ.

Kết quả mong đợi:

- Parser phân biệt clean EOF với partial record.
- Không trả record dở như record hợp lệ.
- Không cấp phát buffer theo length chưa giới hạn.
- Error report có file, offset và loại lỗi.
- Recovery chỉ truncate tail khi protocol cho phép và có last committed offset.
- Corruption ở giữa log không bị bỏ qua để replay tiếp.

## 14. Test checksum và xác thực nguồn gốc

Tách các test:

| Thao tác | Kết quả |
|---|---|
| Lật bit payload, giữ checksum | Checksum mismatch |
| Lật bit header | Header/checksum/MAC verification fail |
| Sửa payload rồi tính lại CRC | CRC pass nhưng MAC/signature fail nếu có |
| Sửa file và sửa digest cạnh file | Hash có thể pass; signature/MAC manifest phải fail |
| Dùng sai HMAC key | Authentication fail |
| Dùng sai encryption key hoặc sửa GCM tag | Decryption/authentication fail |
| Thay manifest bằng bản cũ hợp lệ | Anti-rollback policy phát hiện nếu có trusted checkpoint |

Test phải xác nhận verifier không tự tính lại tag rồi chấp nhận dữ liệu bị sửa. Không dùng CRC làm bằng chứng chống giả mạo.

## 15. Test incremental backup chain

Tạo một chain có base full và nhiều incremental:

~~~text
Full F10: sequence 1..1000
    |
    v
Increment I11: 1001..1200
    |
    v
Increment I12: 1201..1500
    |
    v
Target: 1500
~~~

Test các trường hợp:

- Chain đầy đủ restore đúng target.
- Thiếu I11 thì restore phải dừng hoặc chọn recovery point trước gap.
- I12 tham chiếu sai base thì từ chối.
- Sequence overlap với nội dung khác bị phát hiện.
- Segment duplicate không được replay hai lần.
- Manifest của một incremental bị sửa phải fail verification.
- Full backup không còn key giải mã thì restore báo dependency missing.

Không chỉ kiểm tra file incremental cuối cùng. Phải kiểm tra toàn bộ dependency chain.

## 16. Test WAL replay và transaction atomicity

Test WAL bằng oracle tại từng target sequence:

1. Restore snapshot tại S.
2. Replay đến T1 giữa hai transaction.
3. Verify trạng thái tại T1.
4. Replay tiếp đến T2 sau commit multi-record.
5. Verify tất cả record trong transaction cùng xuất hiện.
6. Replay lại cùng WAL nếu protocol cho phép retry; kết quả không được nhân đôi.

Kiểm tra:

- Transaction commit marker có mặt và hợp lệ.
- Transaction chưa commit không được áp dụng.
- Sequence tăng theo quy tắc.
- Duplicate transaction ID được deduplicate.
- Checkpoint chỉ tiến sau khi output transaction đã commit.
- Crash sau output nhưng trước checkpoint không tạo duplicate khi retry.

Nếu WAL replay không idempotent, recovery cần journal/checkpoint transaction rõ ràng để xác định operation đã commit hay chưa.

## 17. Test dữ liệu logic sau restore

Byte equality không đủ. So sánh logical state với oracle:

- Số record theo partition.
- Key uniqueness.
- Giá trị field quan trọng.
- Quan hệ foreign/reference key.
- Revision và commit sequence.
- Tombstone và trạng thái xóa.
- Aggregate nghiệp vụ.
- Record ordering nếu semantics yêu cầu.
- Invariant giữa các record trong cùng transaction.

Ví dụ: nếu order tham chiếu customer, mọi order đang active phải có customer tương ứng. Nếu inventory giảm khi order commit, hai thay đổi phải cùng hiện diện hoặc cùng không hiện diện.

Aggregate như tổng số order hoặc tổng balance hữu ích để phát hiện sai lệch, nhưng hai lỗi có thể bù nhau. Kết hợp aggregate với record-level checks và reference checks.

## 18. Test tombstone và dữ liệu bị xóa

Backup cũ có thể làm record đã xóa xuất hiện trở lại. Test:

1. Tạo record A.
2. Backup tại sequence S.
3. Xóa A và commit tombstone tại S+1.
4. Restore backup S.
5. Replay deletion ledger/WAL đến S+1.
6. Xác minh A vẫn bị xóa.

Nếu hệ thống hỗ trợ recreate cùng logical ID, cần revision/generation để tombstone cũ không xóa nhầm object mới. Không dùng timestamp đơn thuần nếu storage có sequence chính thức.

## 19. Test schema và application compatibility

Backup có thể được tạo bởi application build cũ. Test matrix:

| Binary | Đọc schema cũ | Đọc schema mới | Ghi schema cũ | Ghi schema mới |
|---|---:|---:|---:|---:|
| App A | Có | Không | Có | Không |
| App B | Có | Có | Theo policy | Có |
| Migration tool | Có | Có | Không ghi active | Tạo generation mới |

Các trường hợp:

- Binary hỗ trợ schema được restore.
- Future schema bị từ chối rõ ràng.
- Binary cũ không được ghi đè field mới mà nó không hiểu.
- Codec/compression provider bị thiếu.
- Encryption key ID không tồn tại hoặc đã bị revoke.
- Index format không tương thích.
- Migration từ schema cũ sang schema hiện hành có golden fixture.
- Migration retry không làm thay đổi kết quả lần hai.

Read compatibility và write compatibility phải được test riêng. Một binary đọc được record mới chưa chắc có thể ghi lại mà không làm mất field.

## 20. Test backup khi writer đang hoạt động

Dùng barrier/latch để điều khiển thời điểm thay vì sleep tùy ý:

~~~text
Test thread                 Writer thread
-----------                 -------------
start backup
                            write record A
                            commit A
capture snapshot S
                            begin transaction B
                            write first half of B
                            commit B
finish backup
restore to target T
compare against oracle(T)
~~~

Thực tế cần điều chỉnh thứ tự để xác định chính xác snapshot point. Mục tiêu là tạo được các trạng thái writer đang ở giữa transaction, đã commit nhưng chưa checkpoint, và đã ghi vào WAL sau snapshot.

Assert rằng backup chứa một trạng thái hợp lệ theo contract: transaction multi-record không bị chia đôi, sequence không gap ngoài policy và record chưa commit không xuất hiện.

## 21. Fault injection tại từng ranh giới

Backup/restore có nhiều bước có thể fail:

| Ranh giới | Lỗi cần mô phỏng | Kết quả mong đợi |
|---|---|---|
| Tạo temp file | Permission denied | Backup không được publish |
| Ghi header | Short write/crash | Temp không được coi là artifact hoàn chỉnh |
| Ghi payload | Disk full | File partial bị giữ ở staging/temp |
| Ghi checksum | Crash | Manifest không đánh dấu file verified |
| Force file | IOException | Không ACK durability |
| Publish manifest | Atomic move fail | Backup cũ vẫn được chọn |
| Copy file restore | Source mất kết nối | Restore ở INCOMPLETE |
| Verify checksum | Digest mismatch | Không replay/cutover |
| WAL replay | Crash giữa transaction | Restart không duplicate |
| Rebuild index | Disk full | Generation staging chưa publish |
| Publish CURRENT | Crash trước/sau move | Recovery xác định generation active |
| Start application | Schema/key incompatible | Không nhận traffic ghi |

Fault injection nên có điểm lỗi xác định và seed lưu lại để test tái lập.

## 22. Thiết kế fault hook

Có thể đặt abstraction cho các thao tác I/O để test tiêm lỗi:

~~~java
import java.io.IOException;

enum RestorePoint {
    AFTER_FILE_COPY,
    AFTER_FILE_FORCE,
    AFTER_CHECKSUM_VERIFY,
    AFTER_WAL_RECORD,
    AFTER_TRANSACTION_COMMIT,
    AFTER_INDEX_BUILD,
    BEFORE_PUBLISH,
    AFTER_PUBLISH
}

interface FaultHook {
    void hit(RestorePoint point) throws IOException;
}

final class NoFaultHook implements FaultHook {
    @Override
    public void hit(RestorePoint point) {
        // Production implementation does nothing.
    }
}
~~~

Test implementation có thể ném IOException tại một point hoặc kết thúc child process. Không để hook test có thể được bật từ request production; cấu hình fault injection phải chỉ có trong test profile và bị chặn ở build/release production.

## 23. Test crash process và mất điện là hai mức khác nhau

Các loại failure không tương đương:

| Failure | Mô phỏng | Giới hạn |
|---|---|---|
| Exception được ném | Fake I/O hoặc wrapper | Process vẫn chạy và có thể cleanup |
| Process crash | Kill child JVM hoặc Runtime.halt() | OS/page cache vẫn còn hoạt động |
| OS crash/VM reset | VM fault hoặc host test | Có thể mất dữ liệu chưa durable |
| Power loss thực tế | Hardware test lab | Khó lặp lại, phụ thuộc storage |

Runtime.halt() trong child JVM giúp kiểm tra restart sau process termination nhưng không chứng minh power-loss durability. Test force()/fsync cần môi trường mô phỏng OS/storage phù hợp nếu guarantee yêu cầu.

Không dùng System.exit() hoặc Runtime.halt() trong JVM test runner chính vì có thể kết thúc cả test suite. Chạy child process riêng, truyền test case ID và staging path, rồi xác minh state sau khi process kết thúc.

## 24. Test force và durability

Test cần xác định durability contract:

- FileChannel.force(true) được gọi ở bước nào?
- Directory entry sau rename có được đồng bộ theo nền tảng không?
- Backup được ACK trước hay sau force?
- Storage provider có guarantee tương ứng không?
- WAL và data file được force theo thứ tự nào?

Một test có thể xác minh call ordering bằng spy/fake channel, nhưng điều đó chỉ kiểm tra logic gọi API. Để kiểm tra persistence thực, cần crash/reboot test trên filesystem mục tiêu và đọc lại sau restart.

Không coi force() là transaction giữa nhiều file. Nếu backup cần data + manifest cùng commit, phải có publish protocol, intent marker hoặc generation pointer và recovery state machine.

## 25. Test restore idempotency

Chạy cùng một restore/recovery nhiều lần:

1. Restore backup vào staging.
2. Replay WAL đến target.
3. Lưu logical digest và sequence.
4. Khởi động lại recovery từ checkpoint trước đó.
5. Replay lại theo protocol.
6. So sánh logical digest và record count.

Kết quả không được có record duplicate, sequence nhảy lùi hoặc tombstone bị mất. Nếu restore tạo generation mới mỗi lần, generation ID có thể khác nhưng logical content phải tương đương.

Test thêm crash ở các điểm:

- Sau khi ghi record nhưng trước checkpoint.
- Sau checkpoint nhưng trước publish.
- Sau publish nhưng trước state ledger.

Recovery phải đối chiếu actual files với state ledger và hoàn tất idempotently.

## 26. Test backup encryption và key recovery

Nếu backup được mã hóa:

- Key ID trong manifest phải tồn tại.
- Key được lấy từ test key provider riêng, không hard-code production secret.
- Sai key phải fail authentication/decryption.
- Sửa ciphertext hoặc tag phải bị phát hiện.
- Key rotation vẫn cho phép restore backup cũ trong retention window.
- Key revoke phải có hành vi rõ ràng.
- Nonce/IV không được tái sử dụng theo cùng key nếu thuật toán yêu cầu uniqueness.
- Backup key recovery được test riêng với backup data.

Một backup còn nguyên byte nhưng mất key có thể không phục hồi được. Vì vậy restore drill phải kiểm tra cả quy trình truy cập key, permission và audit.

## 27. Test backup retention và incremental dependency

Xóa một base backup trong khi incremental còn phụ thuộc vào nó có thể làm toàn bộ chain không restore được.

Test:

- Không cho xóa base khi incremental còn active dependency.
- Retention planner giữ đủ chain cho restore point được cam kết.
- Sau khi hết retention, chain có thể prune theo thứ tự an toàn.
- Backup catalog cập nhật đồng bộ với physical deletion.
- Crash giữa catalog update và file delete có thể recovery.
- Restore vẫn pass cho mọi restore point còn trong retention policy.

Không đánh giá backup bằng tổng số file hoặc dung lượng. Cần biết có bao nhiêu restore point thực sự dùng được.

## 28. Đo RPO và RTO trong test

RPO được đo bằng khoảng cách giữa dữ liệu cuối cùng đã commit trước sự cố và dữ liệu cuối cùng phục hồi được. Có thể tính theo thời gian hoặc sequence:

\[
RPO_{\text{sequence}} =
S_{\text{last committed before failure}} -
S_{\text{last restored}}
\]

RTO là thời gian từ lúc bắt đầu quy trình phục hồi theo định nghĩa vận hành đến lúc dịch vụ đạt health check và sẵn sàng nhận traffic:

\[
RTO = t_{\text{service ready}} - t_{\text{recovery start}}
\]

Định nghĩa start/end thống nhất giữa test và production runbook. Có thể đo riêng thời gian restore bytes, WAL replay, index rebuild, verification, cutover và warm-up.

Không chỉ đo tốc độ copy. Một restore nhanh nhưng verification lâu hoặc cần rebuild index lớn vẫn có RTO cao.

## 29. Test performance và scale

Chạy test ở nhiều kích thước:

- Dataset nhỏ cho mỗi commit/CI.
- Dataset trung bình cho nightly test.
- Dataset lớn gần production cho release/restore drill.

Đo:

- Backup throughput (bytes/second).
- Restore throughput.
- Checksum throughput.
- WAL replay throughput.
- Index rebuild duration.
- Verification duration.
- Peak disk usage trong staging.
- Peak memory và file descriptor.
- RPO/RTO.
- Số retry và lỗi I/O.

Backup và restore có thể tạo write amplification do temp file, checksum pass, index rebuild và generation mới cùng tồn tại. Dự trù dung lượng cho cả source, staging, active generation và quarantine/retention.

## 30. Test sau cutover và tiếp tục ghi

Sau khi restore được publish:

1. Khởi động application bằng binary đã xác minh.
2. Chạy read-only health checks.
3. Đọc các key đại diện từ mọi partition.
4. Kiểm tra sequence tiếp theo lớn hơn recovery watermark.
5. Ghi một canary record trong namespace test.
6. Đọc lại và xác minh digest.
7. Tạo backup mới từ generation đã phục hồi.
8. Restore backup mới vào staging thứ hai.
9. So sánh logical state giữa hai store.

Vòng backup → restore thứ hai chứng minh hệ thống có thể tiếp tục vận hành sau recovery, không chỉ đọc được một snapshot cũ.

## 31. Phân biệt PASS, WARNING và FAIL

Verifier nên trả trạng thái có cấu trúc:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| PASS | Tất cả check bắt buộc đạt | Có thể qua compatibility/cutover gate |
| PASS_WITH_WARNINGS | Check bắt buộc đạt, warning được policy cho phép | Cần review warning |
| INCOMPLETE | Thiếu file, thiếu quyền hoặc scan chưa hoàn tất | Không cutover |
| CORRUPT | Checksum/framing/invariant bắt buộc sai | Dừng hoặc repair |
| INCOMPATIBLE | App/schema/codec/key không tương thích | Chọn binary/migration khác |
| NEEDS_REPAIR | Có thể sửa bằng backup chain, WAL hoặc rebuild | Repair rồi verify lại |
| FAILED | Lỗi không phân loại hoặc verifier không hoàn thành | Giữ staging, điều tra |

Không chuyển INCOMPLETE thành PASS vì các check đã chạy đều không báo lỗi. Chưa quan sát đủ dữ liệu không phải bằng chứng dữ liệu đúng.

## 32. Test restore khi thiếu hoặc hỏng một dependency

Tạo test riêng cho:

- Thiếu base backup.
- Thiếu một incremental.
- Thiếu WAL segment ở giữa chain.
- Thiếu manifest.
- Sai signature manifest.
- Thiếu encryption key.
- Sai schema version.
- Thiếu codec provider.
- Index hỏng nhưng data đầy đủ.
- Data segment hỏng nhưng index còn nguyên.
- Catalog tham chiếu đến object không có file.

Kết quả phải phân biệt lỗi có thể repair và lỗi buộc dừng. Ví dụ index có thể rebuild từ data đã xác minh; missing committed data không có replica thì không thể tự tạo lại.

## 33. Restore test không được làm thay đổi backup nguồn

Backup artifact nên immutable trong suốt test. Test cần:

- Hash backup source trước restore.
- Restore vào staging riêng.
- Hash lại backup source sau restore.
- Xác minh digest không đổi.
- Không replay WAL trực tiếp lên backup archive.
- Không chạy migration in-place trên backup.

Nếu backup source nằm trên object storage, dùng object version hoặc immutable retention. Nếu dùng local file, áp dụng permission read-only và không cấp quyền ghi cho restore process.

## 34. Lưu report và bằng chứng test

Mỗi restore drill cần report có:

- Test run ID.
- Backup ID và manifest digest.
- Store ID và recovery target.
- Dataset/oracle version.
- Application build và JDK version.
- Schema/format/codec/key IDs.
- File count/bytes và checksum result.
- WAL replay start/end sequence.
- Record count và logical digest.
- Missing/extra record count.
- Index/catalog/invariant result.
- RPO/RTO và các stage duration.
- Fault injection case và seed.
- PASS/WARNING/FAIL cùng lý do.

Report phải giữ được để so sánh giữa các lần chạy. Không dùng full path, secret hoặc payload nhạy cảm làm metric label/log field. Bảo vệ report nếu nó chứa metadata nhạy cảm.

## 35. Tự động hóa trong CI và release pipeline

Phân tầng:

| Tần suất | Bộ test |
|---|---|
| Mỗi commit | Fixture nhỏ, checksum, parser, basic backup/restore |
| Pull request | Snapshot/WAL consistency, corruption, idempotency |
| Nightly | Incremental chain, concurrency, fault injection, dataset trung bình |
| Trước release | Dataset lớn, compatibility matrix, key rotation, restore drill |
| Định kỳ vận hành | Disaster recovery exercise, RPO/RTO, restore từ backup lưu trữ thực |

CI nên tạo fixture deterministically, dùng temp directory, giới hạn tài nguyên và dọn dẹp an toàn. Không kết nối nhầm đến production bucket, production key hoặc active storage path.

Nếu test yêu cầu process crash, chạy child JVM với test profile và directory riêng. CI cần timeout và cleanup process con để tránh để lại file lock hoặc worker process.

## 36. Test trên filesystem và môi trường mục tiêu

Một số semantics phụ thuộc filesystem/provider:

- Atomic move và replacement.
- FileChannel.force và directory durability.
- FileLock/advisory lock.
- Case sensitivity và filename normalization.
- Permission/ACL.
- Rename/delete khi file đang mở.
- Sparse file và allocated size.
- Network filesystem cache semantics.

Unit test với in-memory provider không chứng minh hành vi trên NTFS, ext4, XFS, APFS hoặc network filesystem. Có integration test trên filesystem thực tế được hỗ trợ và ghi rõ môi trường chạy.

## 37. Checklist test suite

- Có fixture deterministic và oracle độc lập.
- Expected digest không được tính từ chính artifact đang kiểm tra.
- Có cả byte-level và logical-level assertions.
- Backup snapshot có recovery point/sequence rõ.
- Test writer đồng thời với backup.
- Data/index/manifest cùng generation.
- Incremental chain và WAL replay được kiểm tra.
- Transaction commit/abort và partial tail được test.
- Corruption, truncate và missing dependency được fault-inject.
- Record schema, codec, encryption key và app compatibility được kiểm tra.
- Tombstone và deletion ledger được replay.
- Restore chạy trong staging cô lập.
- Recovery retry/crash có tính idempotent.
- Index rebuild và business invariants được xác minh.
- Cutover có fencing và rollback/forward recovery plan.
- Sau cutover có canary read/write và backup round trip.
- RPO/RTO được đo theo định nghĩa thống nhất.
- Report có backup ID, target sequence, oracle version và bằng chứng.
- Test chạy trên filesystem/provider mục tiêu.

Kiểm thử sao lưu và phục hồi với dữ liệu đã kiểm chứng cần một oracle độc lập, recovery point rõ ràng và nhiều lớp xác minh. Hãy kiểm tra backup artifact trước, restore vào staging, replay đúng WAL, xác minh byte/record/index/catalog và invariant nghiệp vụ, rồi kiểm tra compatibility của application/schema/codec/key. Fault injection phải bao phủ các ranh giới ghi, force, publish, replay và cutover; crash test cần phân biệt process crash với OS/power loss. Chỉ khi dữ liệu khớp oracle, trạng thái phục hồi idempotent, ứng dụng có thể tiếp tục ghi và RPO/RTO đạt mục tiêu thì restore drill mới được coi là đạt.
