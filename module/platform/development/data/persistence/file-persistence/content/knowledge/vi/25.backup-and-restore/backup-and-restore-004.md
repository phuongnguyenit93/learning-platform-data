# Lựa chọn sao lưu đầy đủ và sao lưu bổ sung

Sao lưu (backup) là tạo một bản sao có thể dùng để phục hồi dữ liệu khi file bị xóa, hỏng, mã hóa bởi ransomware, thiết bị mất hoặc một lần triển khai làm hỏng định dạng. Khi kho dữ liệu lớn dần, sao chép toàn bộ mỗi lần có thể tốn nhiều dung lượng và thời gian. Sao lưu bổ sung (incremental backup) chỉ lưu phần thay đổi kể từ một mốc backup trước đó, giúp giảm lượng dữ liệu phải đọc và ghi. Đổi lại, phục hồi thường cần nhiều thành phần theo đúng thứ tự.

Sao lưu đầy đủ (full backup) tạo một bản sao độc lập của toàn bộ phạm vi dữ liệu tại một thời điểm nhất quán. Incremental backup lưu thay đổi kể từ full hoặc một incremental trước đó trong chuỗi. Differential backup lưu thay đổi kể từ full gần nhất; mỗi bản differential thường lớn dần cho đến full tiếp theo nhưng restore chỉ cần full và differential mới nhất.

Không có chiến lược tốt nhất cho mọi hệ thống. Cần chọn dựa trên tốc độ thay đổi dữ liệu, dung lượng, cửa sổ backup, băng thông, RPO, RTO, độ phức tạp của chuỗi phụ thuộc và khả năng kiểm thử restore. Dù chọn cách nào, backup phải đại diện cho một trạng thái nhất quán của file store; sao chép từng file đang được cập nhật có thể tạo ra một bộ dữ liệu không thể phục hồi.

## Full, incremental và differential khác nhau thế nào?

Giả sử có các mốc dữ liệu F0, rồi dữ liệu thay đổi ở các ngày D1, D2 và D3:

~~~text
Full backup:
F0: [A B C D]

Incremental:
F0: [A B C D]
I1: [B thay đổi, E mới]
I2: [C thay đổi]
I3: [D xóa, F mới]

Differential:
F0: [A B C D]
D1: [B thay đổi, E mới]
D2: [B thay đổi, C thay đổi, E mới]
D3: [B thay đổi, C thay đổi, D xóa, E mới, F mới]
~~~

| Loại backup | Phạm vi mỗi lần | Dung lượng mỗi lần | Thành phần cần để restore |
|---|---|---|---|
| Full | Toàn bộ trạng thái trong phạm vi | Lớn nhất | Một full backup và metadata của nó |
| Incremental | Thay đổi từ backup thành công ngay trước đó | Thường nhỏ nhất | Full nền và mọi incremental cần thiết theo thứ tự |
| Differential | Thay đổi từ full gần nhất | Tăng dần đến full tiếp theo | Full nền và differential được chọn |

### Full backup

Ưu điểm:

- Có thể restore độc lập nếu backup hoàn chỉnh và nhất quán.
- Quy trình restore đơn giản, ít phụ thuộc vào các bản trước.
- Dễ kiểm tra, sao chép sang nơi khác và giữ làm mốc.
- Hạn chế rủi ro mất một mắt xích trong chuỗi incremental.

Chi phí:

- Đọc và ghi toàn bộ dữ liệu, kể cả phần không thay đổi.
- Cần cửa sổ backup dài hơn khi kho lớn.
- Tốn dung lượng đích và băng thông.
- Có thể tạo tải đọc lớn lên thiết bị đang phục vụ ứng dụng.

Full backup phù hợp làm baseline, cho dữ liệu nhỏ, hoặc khi yêu cầu restore đơn giản và nhanh hơn chi phí lưu trữ.

### Incremental backup

Incremental chỉ ghi các thay đổi kể từ backup gần nhất trong chuỗi, có thể là full hoặc một incremental trước đó.

Ưu điểm:

- Thời gian và dung lượng mỗi lần thường thấp.
- Giảm lượng dữ liệu phải đọc từ nguồn và băng thông truyền.
- Có thể chạy thường xuyên để giảm lượng dữ liệu mất giữa các mốc backup.

Chi phí:

- Restore phải áp dụng full rồi lần lượt các incremental liên quan.
- Một incremental bị thiếu hoặc hỏng có thể làm các mốc sau không phục hồi được.
- Catalog phải quản lý parent/child, sequence và dependency chính xác.
- Chuỗi dài làm tăng thời gian restore và độ phức tạp vận hành.

Incremental phù hợp khi dữ liệu thay đổi ít so với tổng dung lượng, cần backup thường xuyên và hệ thống có catalog, kiểm tra chuỗi cùng restore drill đáng tin cậy.

### Differential backup

Differential lưu mọi thay đổi kể từ full gần nhất. Khi ngày càng nhiều dữ liệu thay đổi, mỗi bản differential có thể lớn dần.

Ưu điểm:

- Restore chỉ cần full nền và differential cuối cùng được chọn.
- Không cần áp dụng từng incremental trung gian.
- Thường cân bằng giữa dung lượng backup và độ đơn giản khi phục hồi.

Chi phí:

- Dung lượng tăng theo thời gian sau full.
- Các lần backup về cuối chu kỳ có thể gần bằng full.
- Cần tạo full mới theo lịch để giới hạn kích thước differential.

Differential phù hợp khi muốn giảm thời gian restore so với chuỗi incremental dài và chấp nhận backup hàng ngày lớn dần.

## Ví dụ chuỗi backup và restore

Giả sử full F100 được tạo ở sequence 1000. Sau đó có:

| Backup | Mốc nguồn | Nội dung |
|---|---:|---|
| F100 | 1000 | Toàn bộ snapshot tại sequence 1000 |
| I101 | 1050 | Thay đổi từ 1000 đến 1050 |
| I102 | 1100 | Thay đổi từ 1050 đến 1100 |
| I103 | 1180 | Thay đổi từ 1100 đến 1180 |

Để restore tới sequence 1180, cần:

1. Xác minh và restore F100.
2. Xác minh I101 có parent là F100 và apply.
3. Xác minh I102 có parent là I101 và apply.
4. Xác minh I103 có parent là I102 và apply.
5. Kiểm tra manifest, checksum, sequence và invariant cuối cùng.

Nếu thiếu I102, không được bỏ qua rồi apply I103 như thể chuỗi liên tục. I103 có thể chỉ chứa thay đổi từ 1100 đến 1180 và phụ thuộc trạng thái tại 1100. Cần tìm một backup khác hoặc restore tới mốc gần nhất có chuỗi đầy đủ.

Với differential, nếu có F100, D101 tại 1050, D102 tại 1100 và D103 tại 1180, để restore tới 1180 chỉ cần F100 và D103, vì D103 đã chứa toàn bộ khác biệt so với F100.

## Chọn chiến lược theo RPO và RTO

Hai mục tiêu phục hồi cần được định nghĩa trước:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất, thường đo bằng thời gian hoặc sequence.
- **RTO (Recovery Time Objective):** thời gian tối đa để đưa dịch vụ trở lại trạng thái phục vụ.

Backup không thay thế log bền vững hoặc replication nếu RPO yêu cầu gần bằng không. Ví dụ full mỗi đêm có thể chỉ đáp ứng RPO 24 giờ nếu không có incremental/log backup giữa các lần full.

| Yêu cầu | Chiến lược thường phù hợp |
|---|---|
| Kho nhỏ, restore phải đơn giản | Full thường xuyên |
| Kho lớn, thay đổi ít, backup window ngắn | Full định kỳ + incremental thường xuyên |
| Restore cần ít bước, dung lượng vừa phải | Full định kỳ + differential |
| RPO rất thấp | Full nền + incremental/log backup thường xuyên hoặc replication |
| RTO rất thấp | Full/synthetic full gần đây, snapshot sẵn sàng, restore song song và kiểm thử thường xuyên |
| Nhiều mốc lịch sử cần giữ | Incremental có catalog/retention theo chain hoặc snapshot độc lập |

Đừng chỉ chọn incremental vì file backup nhỏ. Hãy đo thời gian restore thực tế, bao gồm tải backup, giải mã, giải nén, xác minh checksum, apply log và khởi động ứng dụng.

## Ước lượng dung lượng và thời gian

Gọi:

- S là tổng kích thước dữ liệu trong phạm vi backup.
- r là tỷ lệ byte thay đổi trung bình trong một chu kỳ.
- N là số chu kỳ giữa hai full.
- C là dung lượng metadata/catalog.

Ước lượng đơn giản:

~~~text
Full mỗi lần                 ≈ S + metadata
Incremental mỗi chu kỳ       ≈ r × S + metadata
Tổng incremental một chu kỳ  ≈ N × r × S + metadata
Differential ngày thứ k      ≈ tỷ lệ thay đổi tích lũy đến ngày k × S
~~~

Đây chỉ là ước lượng. Incremental ở cấp file có thể phải copy cả file nếu chỉ một phần nhỏ thay đổi; incremental ở cấp block có thể giảm dung lượng nhưng cần block map, digest và khả năng dựng lại file. Compression và dedup làm dung lượng thực tế khác tổng byte logic.

Thời gian backup gần đúng:

~~~text
backup time ≈ bytes read / source read throughput
           + bytes transferred / network throughput
           + bytes written / destination throughput
           + hashing, compression and encryption time
~~~

Các pha có thể chồng lấp nếu pipeline được thiết kế phù hợp. Khi benchmark, đo riêng từng pha và tổng thời gian end-to-end.

## Chọn mức incremental: file, block hay record

Incremental backup có thể phát hiện thay đổi ở nhiều mức:

| Mức | Cách xác định thay đổi | Đặc điểm |
|---|---|---|
| File-level | Kích thước, mtime, file ID hoặc digest của cả file | Đơn giản, nhưng một byte đổi có thể phải copy cả file |
| Block-level | So sánh checksum/hash theo block | Tiết kiệm khi file lớn chỉ đổi một phần; cần block map |
| Record/event-level | Dựa vào sequence hoặc journal | Gần với thay đổi logic; phụ thuộc log đầy đủ và format |
| Filesystem snapshot | Dùng snapshot/clone của volume hoặc filesystem | Có thể nhanh, nhưng phụ thuộc provider và semantics |

mtime và size chỉ là tín hiệu phát hiện thay đổi, không phải bằng chứng nội dung giống nhau. Timestamp có thể có độ phân giải thấp, bị giữ nguyên khi copy hoặc bị thay đổi. Nếu correctness quan trọng, xác minh bằng digest hoặc generation/sequence.

Với append-only log, incremental theo segment đóng là tự nhiên: mỗi backup ghi nhận segment ID và sequence range mới kể từ checkpoint. Với file mutable lớn, block-level incremental có thể giảm dung lượng nhưng cần manifest ánh xạ block và cơ chế tái tạo chính xác.

## Tạo backup nhất quán từ file store đang hoạt động

Sao chép từng file đang thay đổi không tạo ra snapshot nhất quán. Ví dụ:

- Copy index ở thời điểm T1.
- Writer commit record mới và cập nhật manifest ở T2.
- Copy log ở T3.

Backup có thể chứa index cũ nhưng log mới, hoặc manifest trỏ đến file chưa được copy. Từng file có thể đọc được nhưng cả store không khớp.

Các cách tạo read view nhất quán:

### Backup generation bất biến

Nếu store dùng generation bất biến và CURRENT trỏ đến một generation đã commit, pin generation đó. Backup đọc manifest và toàn bộ dependency của generation. Writer có thể tạo generation mới trong lúc backup đọc generation đã pin.

### Snapshot có khóa hoặc barrier

Tạm dừng writer, chốt sequence/manifest, flush và force dữ liệu cần thiết, rồi tạo snapshot. Sau khi snapshot được pin, có thể mở lại writer. Cửa sổ pause cần được đo và giới hạn.

### Snapshot của filesystem/volume

Dùng snapshot nhất quán của filesystem hoặc volume nếu nền tảng hỗ trợ. Phải xác minh snapshot có application consistency hay chỉ crash consistency. Snapshot crash-consistent có thể tương đương mất điện đột ngột và vẫn cần WAL recovery khi restore.

### Base snapshot cộng change log

Chụp trạng thái tại sequence S, sau đó backup log từ S trở đi. Manifest phải ghi chính xác S, log start/end sequence và dependency. Restore snapshot rồi replay log đến mốc mong muốn.

Không gọi một bản copy file đang hoạt động là backup nhất quán nếu chưa có protocol snapshot, lock hoặc generation pin.

## Manifest cho mỗi backup

Mỗi backup nên có manifest riêng để xác định nó chứa gì và cần thành phần nào để restore:

| Trường | Mục đích |
|---|---|
| backupId | ID duy nhất |
| backupType | FULL, INCREMENTAL, DIFFERENTIAL hoặc SYNTHETIC_FULL |
| storeId | Định danh nguồn |
| sourceGeneration | Generation nguồn được pin |
| sourceSchemaVersion | Format/schema của dữ liệu |
| baseBackupId | Full nền hoặc backup cha |
| parentBackupId | Backup ngay trước đó nếu là incremental |
| startSequence / endSequence | Phạm vi log hoặc event |
| createdAt | Thời điểm tạo |
| files / blocks | Danh sách payload và digest |
| compression / encryption | Cách giải mã nội dung |
| manifestDigest | Digest của manifest |
| status | BUILDING, VERIFIED, PUBLISHED hoặc FAILED |

Manifest incremental phải mô tả parent chính xác. Không dựa vào tên file hoặc ngày tháng để suy ra thứ tự. Một backup có cùng store ID nhưng source generation khác có thể không áp dụng được vào chain hiện tại.

Manifest cần được ghi và xác minh trước khi đánh dấu backup VERIFIED. Nếu dùng chữ ký hoặc HMAC, key ID và version của key phải nằm trong metadata để phục hồi có thể tìm đúng khóa.

## Quy trình tạo backup đầy đủ

1. Chọn source generation/snapshot nhất quán.
2. Pin generation hoặc chốt barrier/sequence.
3. Tạo backup ID và manifest trạng thái BUILDING.
4. Đọc file/block theo manifest nguồn.
5. Tính digest, nén và mã hóa theo policy.
6. Ghi payload vào thư mục staging ở đích.
7. Force payload và metadata cần thiết.
8. Đọc lại hoặc xác minh digest sau khi ghi.
9. Hoàn thiện manifest với file list, size, digest và checkpoint.
10. Force manifest và publish thư mục backup bằng rename/marker nguyên tử nếu provider hỗ trợ.
11. Đánh dấu backup VERIFIED/PUBLISHED và ghi receipt.
12. Thả source pin sau khi backup đã hoàn tất và catalog đã ghi nhận.

Nếu crash trước publish, backup vẫn ở staging và không được restore như một bản hoàn chỉnh. Khi restart, có thể resume nếu manifest, source snapshot và từng payload đã xác minh; nếu không, đánh dấu FAILED và tạo lại theo policy.

## Quy trình tạo incremental backup

Với incremental dựa trên log/segment:

1. Đọc catalog và tìm backup gần nhất đã VERIFIED.
2. Xác minh parent backup và checkpoint cuối.
3. Pin source generation hiện tại.
4. Chốt start sequence ngay sau end sequence của parent.
5. Chọn mọi segment/event liên tục đến end sequence mới.
6. Kiểm tra không có gap, duplicate hoặc segment chưa commit.
7. Copy/hash/compress/encrypt các segment mới.
8. Ghi manifest trỏ parent và sequence range.
9. Force, xác minh payload rồi publish backup.
10. Chỉ cập nhật catalog checkpoint sau khi backup đã VERIFIED.

Nếu có segment mới nhưng chưa commit, không đưa nó vào incremental. Nếu parent backup hỏng hoặc bị xóa, incremental con không còn restore độc lập; cần tạo full mới hoặc tìm lại parent hợp lệ.

## Ví dụ Java: copy file bất biến và xác minh SHA-256

Ví dụ sau minh họa copy một file thuộc generation bất biến vào thư mục staging của backup, tính digest nguồn trong lúc copy và đọc lại destination để xác minh. Hàm không tự tạo snapshot; caller phải pin generation và xác thực manifest trước khi gọi.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

record CopyResult(long bytes, String sha256) {}

final class BackupFileCopier {
    static CopyResult copyAndVerify(
            Path immutableSource,
            Path stagingDestination,
            long expectedSourceBytes,
            byte[] expectedSourceSha256)
            throws IOException, NoSuchAlgorithmException {

        if (expectedSourceBytes < 0 || expectedSourceSha256 == null
                || expectedSourceSha256.length != 32) {
            throw new IllegalArgumentException(
                "Expected size/digest không hợp lệ");
        }

        MessageDigest sourceDigest = MessageDigest.getInstance("SHA-256");
        MessageDigest targetDigest = MessageDigest.getInstance("SHA-256");
        long total = 0;
        byte[] buffer = new byte[128 * 1024];

        try (InputStream in = Files.newInputStream(immutableSource);
             FileChannel out = FileChannel.open(
                 stagingDestination,
                 StandardOpenOption.CREATE_NEW,
                 StandardOpenOption.WRITE)) {
            for (int count; (count = in.read(buffer)) != -1;) {
                sourceDigest.update(buffer, 0, count);
                ByteBuffer bytes = ByteBuffer.wrap(buffer, 0, count);
                while (bytes.hasRemaining()) {
                    out.write(bytes);
                }
                total = Math.addExact(total, count);
            }
            out.force(true);
        } catch (ArithmeticException overflow) {
            throw new IOException("File quá lớn", overflow);
        }

        // Đọc lại destination để xác minh nội dung sau khi ghi.
        try (InputStream in = Files.newInputStream(stagingDestination)) {
            for (int count; (count = in.read(buffer)) != -1;) {
                targetDigest.update(buffer, 0, count);
            }
        }

        byte[] expected = sourceDigest.digest();
        byte[] actual = targetDigest.digest();
        if (total != expectedSourceBytes
                || !MessageDigest.isEqual(expectedSourceSha256, expected)) {
            throw new IOException("Source không khớp trusted manifest digest");
        }
        if (!MessageDigest.isEqual(expected, actual)) {
            throw new IOException("Digest backup không khớp source");
        }

        return new CopyResult(total, HexFormat.of().formatHex(actual));
    }
}
~~~

Ví dụ là phần copy/verify nội dung, chưa phải một backup transaction hoàn chỉnh. expectedSourceSha256 và expectedSourceBytes phải lấy từ manifest nguồn đã được xác thực độc lập. Ví dụ gọi force(true) trên FileChannel để đồng bộ nội dung và metadata của file; thao tác này không tự đồng bộ directory entry chứa tên file. Trước khi publish backup, cần đồng bộ directory metadata theo durability contract của nền tảng. Destination phải ở vùng staging do service quản lý và chưa tồn tại. Sau khi tất cả file hoàn tất, mới tạo manifest và publish backup.

Không dùng hàm này cho source mutable đang được writer thay đổi. Nếu source có thể thay đổi trong lúc copy, digest nguồn chỉ mô tả chuỗi byte mà reader quan sát được, không chứng minh đó là một generation nhất quán.

## Restore: thứ tự quan trọng hơn tốc độ copy

Restore nên diễn ra trong thư mục staging riêng, không ghi đè trực tiếp lên store đang phục vụ:

1. Chọn backup ID và target sequence cần phục hồi.
2. Đọc manifest và xác thực chữ ký/checksum.
3. Kiểm tra store ID, schema version và parent chain.
4. Xác minh tất cả payload có mặt và digest khớp.
5. Giải mã/giải nén vào staging.
6. Restore full baseline.
7. Apply differential hoặc incremental theo đúng thứ tự dependency.
8. Replay WAL/log nếu mục tiêu cần sequence mới hơn backup.
9. Rebuild index nếu format yêu cầu.
10. Kiểm tra record count, checksum, sequence và invariant xuyên file.
11. Chạy recovery thử trên staging hoặc mở read-only để kiểm tra.
12. Publish generation phục hồi bằng manifest/CURRENT theo protocol atomic và durable.
13. Chỉ mở read-write sau khi consistency và writer ownership được xác minh.

Nếu restore thất bại ở bước nào, giữ staging và log chẩn đoán; store hiện hành vẫn được bảo vệ. Không xóa hoặc ghi đè CURRENT trước khi generation phục hồi đã hoàn chỉnh và được xác minh.

## RPO, RTO và lựa chọn chain

Một chuỗi incremental dài giảm dung lượng backup hằng ngày nhưng tăng số bước restore và xác suất một mắt xích bị thiếu. Có thể giới hạn chain bằng full định kỳ hoặc synthetic full:

- Full hàng tuần + incremental hằng ngày.
- Full hằng tháng + differential hằng ngày.
- Full định kỳ + incremental liên tục theo segment/sequence.
- Synthetic full được tạo từ full nền và các incremental mà không đọc lại toàn bộ production source, nếu backup repository hỗ trợ.

Synthetic full vẫn cần manifest mới, digest, kiểm tra dependency và restore test. Nó không tự động trở thành độc lập chỉ vì được đặt tên FULL.

Chọn chu kỳ bằng cách đo:

- Tổng dung lượng backup theo retention window.
- Thời gian tạo full/incremental/differential.
- Thời gian restore từng chain đến mốc mới nhất và mốc lịch sử.
- Xác suất lỗi/thiếu một backup trong chain.
- Băng thông và I/O cạnh tranh với workload production.
- Thời gian verify sau restore.

Nếu RTO chặt, tạo full mới thường xuyên hơn hoặc materialize synthetic full để rút ngắn chain. Nếu RPO chặt, tăng tần suất incremental/log backup và xác minh chúng được publish trước khi cập nhật checkpoint.

## Retention và xóa backup cũ

Không xóa full backup chỉ vì đã quá hạn nếu incremental còn phụ thuộc vào nó. Khi xóa một node trong backup graph:

1. Liệt kê mọi backup con và dependency.
2. Xác định chain nào còn cần node đó.
3. Tạo full/synthetic full thay thế nếu cần.
4. Xác minh backup mới và restore test.
5. Chỉ sau đó mới xóa parent cũ theo retention.

Retention cần xét backup lịch sử, legal hold, yêu cầu audit và khả năng khôi phục. Catalog phải ngăn xóa parent đang được một chain hợp lệ tham chiếu.

## Bảo vệ backup khỏi hỏng và ransomware

Backup nên được tách khỏi quyền ghi của ứng dụng chính:

- Dùng tài khoản hoặc credential riêng cho backup repository.
- Hạn chế quyền delete/overwrite; bật object lock/immutability nếu nền tảng hỗ trợ.
- Giữ ít nhất một bản sao offline hoặc ở miền quản trị khác.
- Mã hóa khi truyền và khi lưu; quản lý khóa tách khỏi dữ liệu backup.
- Xác thực manifest bằng HMAC/chữ ký nếu cần chống sửa đổi có chủ đích.
- Kiểm tra digest định kỳ và restore test.
- Theo dõi lỗi backup, khoảng trống sequence và thời điểm backup thành công cuối.

Mô hình 3-2-1-1-0 thường được dùng như hướng dẫn: có nhiều bản sao, trên nhiều loại media, một bản ngoài site, một bản offline/immutable và không có lỗi chưa được kiểm tra qua verification/restore test. Điều quan trọng là các bản sao phải độc lập đủ mức; ba thư mục trên cùng một volume không phải ba bản sao chống mất volume.

## Backup encryption và quản lý khóa

Nếu backup được mã hóa, manifest nên lưu thuật toán, key ID, version và thông tin nonce/format cần thiết; không lưu secret key trực tiếp trong manifest. Khóa phải có backup/escrow theo quy trình riêng, kiểm soát truy cập và thử khôi phục.

Một backup có checksum đúng nhưng không còn khóa giải mã là backup không sử dụng được. Thử restore cần bao gồm lấy khóa từ quy trình vận hành thực tế, giải mã, giải nén và kiểm tra dữ liệu.

Không tái sử dụng nonce theo cách vi phạm yêu cầu của thuật toán mã hóa. Nếu mã hóa theo block, mỗi block cần nonce/tag và associated data gắn với store ID, backup ID, file ID, block index và generation để tránh tráo block giữa các backup.

## Kiểm thử backup và restore

Các ca kiểm thử tối thiểu:

1. Full backup được tạo, xác minh và restore độc lập.
2. Incremental chain đầy đủ restore đúng đến end sequence.
3. Thiếu một incremental ở giữa; restore phải dừng và báo chain không đầy đủ.
4. Differential restore dùng đúng full nền và differential mới nhất.
5. Manifest parent ID sai; không áp dụng payload.
6. Một payload bị thay byte; digest mismatch và backup không VERIFIED.
7. Backup bị cắt cụt hoặc thiếu file; restore từ chối publish.
8. Crash giữa copy; staging không bị coi là backup hoàn chỉnh.
9. Crash sau payload force nhưng trước manifest publish; restart có thể verify/resume hoặc bỏ staging.
10. Source thay đổi trong lúc backup; pin/version protocol phát hiện và từ chối snapshot không nhất quán.
11. Khóa giải mã bị thiếu hoặc sai; restore báo lỗi trước publish.
12. Restore sang FileStore khác; kiểm tra atomic publish và durability policy.
13. Restore xong, mở process mới và kiểm tra index, log, record count, invariant.
14. Backup retention xóa parent; catalog ngăn xóa khi còn child phụ thuộc.
15. Restore drill đo thời gian end-to-end và so với RTO.

Một backup chỉ được đánh dấu VERIFIED khi nội dung và metadata đã được kiểm tra theo policy. Tốt hơn nữa là định kỳ restore vào môi trường cách ly, khởi động ứng dụng và chạy truy vấn/consistency check đại diện.

## Metrics và cảnh báo

Theo dõi:

- Thời điểm full/incremental/differential gần nhất thành công.
- Backup age và khoảng trống sequence.
- Bytes read, transferred, written và compression ratio.
- Thời gian backup, verify và restore.
- Độ dài chain incremental hiện tại.
- Số backup đang BUILDING, FAILED, VERIFIED và PUBLISHED.
- Số manifest/payload mismatch.
- Dung lượng repository và retention backlog.
- Khóa mã hóa còn khả dụng hay không.
- Kết quả restore drill và RPO/RTO thực tế.

Alert khi backup quá hạn, chain bị đứt, parent sắp bị retention xóa, repository gần đầy, digest mismatch hoặc restore drill vượt RTO. Một dashboard chỉ có trạng thái job xanh không đủ chứng minh backup có thể dùng.

## Quy trình lựa chọn và vận hành

1. **Định nghĩa RPO/RTO:** xác định lượng dữ liệu mất tối đa và thời gian phục hồi cho từng loại dữ liệu.
2. **Đo change rate:** thống kê byte/record/segment thay đổi mỗi giờ/ngày.
3. **Chọn granularity:** file, block, record hoặc log segment.
4. **Chọn baseline:** full định kỳ; xác định có cần differential hay incremental.
5. **Thiết kế chain:** manifest parent, sequence range, digest và retention dependency.
6. **Tạo snapshot nhất quán:** pin generation hoặc dùng barrier/snapshot có xác minh.
7. **Publish an toàn:** staging, force, verify và manifest commit.
8. **Kiểm tra chain:** phát hiện gap, parent mismatch và backup chưa VERIFIED.
9. **Restore drill:** thử restore full, chain mới nhất và một mốc lịch sử.
10. **Điều chỉnh lịch:** dựa trên dung lượng, thời gian backup/restore và SLO.

## Kết luận

Full backup đơn giản khi restore nhưng tốn dung lượng và I/O; incremental tiết kiệm mỗi lần nhưng cần chuỗi parent liên tục; differential nằm giữa hai lựa chọn khi restore chỉ cần full nền và bản differential mới nhất. Hãy chọn theo RPO, RTO, change rate, cửa sổ backup, dung lượng và kết quả restore drill. Quan trọng nhất, tạo backup từ generation/snapshot nhất quán, ghi manifest với dependency và sequence rõ ràng, force và xác minh payload trước khi publish. Chỉ coi backup là đáng tin khi đã kiểm tra được cả chuỗi, khóa giải mã và khả năng restore end-to-end.
