# Đối soát dữ liệu và kiểm tra phiên bản sau phục hồi

Khôi phục một bản backup không kết thúc khi các file đã được copy về storage. Một bộ file có thể đọc được nhưng thiếu segment, sai checksum, lệch generation, thiếu WAL hoặc chứa schema mà phiên bản ứng dụng hiện tại không hiểu. Nếu khởi động ứng dụng ngay sau khi copy, hệ thống có thể phục vụ dữ liệu không đầy đủ hoặc ghi tiếp lên một trạng thái chưa được xác minh, khiến việc phục hồi khó hơn.

Sau restore, cần đối soát cả hai mặt: dữ liệu có đầy đủ và nhất quán theo giao thức lưu trữ hay không; phiên bản ứng dụng, schema, codec và metadata có tương thích với dữ liệu vừa phục hồi hay không. Các kiểm tra này phải diễn ra trong vùng staging cô lập. Chỉ khi manifest, checksum, record, index, journal, sequence và compatibility đều đạt yêu cầu mới publish generation và cho phép ứng dụng ghi tiếp.

Bài học này trình bày quy trình xác minh backup sau phục hồi cho storage dựa trên file trong Java. Nội dung bao gồm backup manifest, checksum, WAL/replay, snapshot và generation, đối soát data/index/catalog, kiểm tra schema và ứng dụng, xử lý dữ liệu thiếu hoặc lệch phiên bản, repair, cutover, observability và kiểm thử crash. Mục tiêu là biến restore thành một quy trình có bằng chứng, có thể lặp lại và có đường phục hồi rõ ràng.

## 1. Restore thành công về mặt copy chưa đủ

Một lệnh copy trả về thành công chỉ chứng minh thao tác copy đã hoàn tất theo API. Nó không chứng minh:

- Tất cả file cần thiết của backup set đã được copy.
- Các file thuộc cùng một snapshot hoặc generation.
- Byte trên đĩa khớp với byte trong backup manifest.
- File không bị truncate hoặc thay đổi giữa lúc backup và restore.
- WAL hoặc journal đã được replay đến đúng recovery point.
- Index và metadata tham chiếu đúng các data segment.
- Schema, codec, compression và encryption key vẫn được hỗ trợ.
- Không có record bị trùng, mất hoặc vi phạm invariant nghiệp vụ.
- Ứng dụng có thể ghi tiếp mà không làm hỏng trạng thái vừa phục hồi.

Do đó, cần phân biệt ba trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Copy complete | Các thao tác sao chép đã kết thúc |
| Storage verified | File, manifest, checksum, record và quan hệ nội bộ đã được xác minh |
| Ready to serve | Ứng dụng tương thích, recovery hoàn tất và generation được publish |

Không chuyển thẳng từ copy complete sang ready to serve.

## 2. Định nghĩa recovery point và mục tiêu phục hồi

Trước khi restore, xác định chính xác trạng thái muốn khôi phục:

- Backup ID hoặc snapshot ID.
- Thời điểm snapshot.
- Base backup và incremental chain cần thiết.
- WAL/journal segment cần replay.
- Sequence, LSN, transaction ID hoặc commit index cuối cùng được xác nhận.
- Generation data/index/manifest tương ứng.
- Application build và schema version dùng để tạo dữ liệu.

RPO (Recovery Point Objective) mô tả mức mất dữ liệu tối đa chấp nhận được theo thời gian hoặc commit sequence. RTO (Recovery Time Objective) mô tả thời gian mục tiêu để dịch vụ hoạt động trở lại. Chúng là mục tiêu vận hành, không phải bằng chứng rằng một backup cụ thể hợp lệ.

Một restore có thể chọn:

| Kiểu restore | Recovery point |
|---|---|
| Snapshot restore | Đúng trạng thái tại snapshot đã commit |
| Snapshot + WAL replay | Snapshot cộng các transaction đã commit sau snapshot đến target sequence |
| Point-in-time recovery | Trạng thái ngay trước một thời điểm/transaction được chọn |
| Full generation restore | Toàn bộ data, index và manifest của một generation đã publish |

Không chọn WAL segment chỉ dựa trên tên file hoặc timestamp gần đúng. Dùng manifest/sequence chain để xác định segment liên tục và đúng database/store identity.

## 3. Tách vùng staging khỏi storage đang phục vụ

Không restore đè lên active directory đang được ứng dụng sử dụng. Hãy tạo staging directory hoặc generation mới:

~~~text
store/
  active/
    CURRENT
    generations/
      gen-41/
  restore-staging/
    restore-2026-12-09-001/
      backup/
      data/
      index/
      wal/
      manifest/
      verification/
  quarantine/
~~~

Staging phải có permission riêng, không được reader hoặc writer production tự động sử dụng. Chỉ tiến trình restore và verifier được quyền ghi. Ứng dụng đang phục vụ không được mở file trong staging.

Lợi ích:

- Có thể kiểm tra và chạy recovery nhiều lần mà không ảnh hưởng active generation.
- Có thể so sánh staging với backup manifest.
- Có thể dừng hoặc bỏ staging nếu verification thất bại.
- Cutover có thể thực hiện bằng publish manifest/pointer theo protocol.
- Generation cũ vẫn còn để rollback trong giới hạn dữ liệu cho phép.

Nếu staging nằm trên filesystem khác active store, atomic move giữa hai nơi có thể không được hỗ trợ. Hãy copy hoàn chỉnh sang filesystem đích, force và xác minh lại trước khi publish.

## 4. Backup manifest là nguồn mô tả backup set

Mỗi backup set cần manifest bất biến, chứa ít nhất:

- Backup ID và store ID.
- Backup type: full, incremental hoặc snapshot.
- Parent/base backup ID.
- Generation và snapshot sequence.
- Schema version và format version.
- Application build hoặc writer compatibility level.
- Codec, compression và encryption algorithm/key ID.
- Danh sách file, logical size và checksum.
- WAL/journal range và thứ tự segment.
- Thời điểm tạo, trạng thái hoàn tất và signature/MAC nếu có.

Ví dụ manifest rút gọn:

~~~yaml
backupId: backup-20261209-001
storeId: customer-store-01
kind: incremental
baseBackupId: backup-20261208-004
generation: 42
snapshotSequence: 820000
targetSequence: 824500
schemaVersion: 7
formatVersion: 3
writerBuild: app-5.8.2
codec: json-gzip
encryption:
  algorithm: AES-256-GCM
  keyId: backup-key-17
files:
  - path: data/segment-0042.dat
    size: 8388608
    sha256: 8a...
  - path: index/catalog.idx
    size: 262144
    sha256: 31...
wal:
  firstSequence: 820001
  lastSequence: 824500
  segments:
    - wal/wal-00091.log
    - wal/wal-00092.log
~~~

Đây là ví dụ schema minh họa, không phải format chuẩn của Java. Manifest thực tế cần được version hóa và xác thực nguồn gốc. Không tin manifest được lấy cùng một archive không xác thực nếu attacker có thể sửa cả payload lẫn checksum.

## 5. Xác thực manifest trước khi đọc payload

Trước khi copy hoặc giải mã:

1. Xác minh chữ ký số hoặc MAC của manifest.
2. Kiểm tra store ID đúng môi trường đích.
3. Kiểm tra backup ID và parent chain.
4. Kiểm tra schema/format version có nằm trong policy hỗ trợ.
5. Kiểm tra encryption key ID có thể truy cập qua key management.
6. Kiểm tra danh sách file không chứa absolute path hoặc path traversal.
7. Kiểm tra file path không trùng nhau sau canonicalization.
8. Kiểm tra kích thước và số lượng file nằm trong giới hạn.

Checksum chỉ chứng minh payload khớp với giá trị checksum được cung cấp. Nếu attacker có thể thay cả payload và manifest, checksum không chứng minh nguồn gốc. Cần chữ ký/MAC và trust anchor nằm ngoài backup set.

## 6. Kiểm tra đường dẫn trong backup

Manifest hoặc archive có thể chứa path không an toàn. Không nối chuỗi path lấy từ manifest với staging root rồi mở trực tiếp.

Một resolver tối thiểu:

~~~java
import java.nio.file.Path;

static Path resolveManifestPath(Path stagingRoot, String relativeName)
        throws java.io.IOException {
    Path root = stagingRoot.toRealPath();
    Path relative = root.getFileSystem().getPath(relativeName);

    if (relative.isAbsolute() || relative.getRoot() != null) {
        throw new SecurityException("Absolute backup path is forbidden");
    }
    for (Path part : relative) {
        String name = part.toString();
        if (name.isEmpty() || name.equals(".") || name.equals("..")
                || name.indexOf(':') >= 0 || name.indexOf('\\') >= 0) {
            throw new SecurityException("Invalid backup path component");
        }
    }

    Path resolved = root.resolve(relative).normalize();
    if (!resolved.startsWith(root) || resolved.equals(root)) {
        throw new SecurityException("Backup path escapes staging root");
    }
    return resolved;
}
~~~

Đây là kiểm tra lexical; khi tạo file, dùng CREATE_NEW và NOFOLLOW_LINKS, staging directory chỉ cho restore process ghi và không cho đối thủ thay parent. Với threat model có đối thủ sửa directory đồng thời, cần thao tác directory-relative và provider hỗ trợ SecureDirectoryStream như đã trình bày trong phần bảo mật lưu trữ.

## 7. Xác minh file count, size và checksum

Sau khi copy, so sánh từng file với manifest:

- File tồn tại.
- Là regular file theo policy.
- Logical size đúng.
- SHA-256 hoặc checksum algorithm đã khai báo khớp.
- Không có file bắt buộc bị thiếu.
- Không có file ngoài manifest nếu backup format không cho phép.
- Không có duplicate path hoặc collision.

Ví dụ tính SHA-256 theo streaming:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256(Path file)
        throws IOException, NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[64 * 1024];

    try (InputStream input = Files.newInputStream(file)) {
        int read;
        while ((read = input.read(buffer)) != -1) {
            digest.update(buffer, 0, read);
        }
    }
    return HexFormat.of().formatHex(digest.digest());
}
~~~

Ví dụ yêu cầu JDK 17 vì dùng HexFormat. Với JDK cũ hơn, có thể chuyển digest thành chuỗi hex bằng encoder riêng đã được kiểm thử.

Không đọc toàn bộ file vào byte[] chỉ để tính checksum. Streaming giữ bộ nhớ ổn định cho file lớn. Khi file rất lớn, giới hạn concurrency và buffer để verifier không gây áp lực I/O hoặc memory lên hệ thống.

## 8. Kiểm tra lại file sau khi copy

Hash của file nguồn và file đích phải được tính trên đúng snapshot. Nếu source backup vẫn có thể bị thay đổi, hash nguồn tính trước copy và hash đích tính sau copy có thể khác vì source đã đổi giữa hai lần đọc.

Thiết kế tốt:

- Backup source immutable sau khi manifest commit.
- Manifest chứa checksum của byte snapshot đã chốt.
- Restore chỉ đọc source đã được pin hoặc object version cụ thể.
- Destination được tạo mới trong staging.
- Sau copy, force destination nếu durability yêu cầu.
- Đọc lại destination để xác minh checksum.

Nếu backup source ở object storage, dùng immutable object version hoặc ETag/version ID theo semantics provider; ETag không phải lúc nào cũng là MD5.

## 9. Đối soát backup chain

Với incremental backup, không thể chỉ restore file incremental mới nhất. Cần toàn bộ chain từ base full đến target:

~~~text
Full backup B100
       |
       v
Incremental B101
       |
       v
Incremental B102
       |
       v
Target sequence 824500
~~~

Kiểm tra:

- Mỗi incremental trỏ đúng base hoặc parent.
- Store ID và generation lineage không đổi ngoài policy.
- Sequence range liên tục hoặc có gap được giải thích rõ.
- Không có segment trùng sequence với nội dung khác.
- Không có WAL segment bị thiếu giữa first và last sequence.
- Target sequence không vượt quá dữ liệu đã commit.
- Mỗi manifest được xác thực và checksum hợp lệ.

Nếu chain có gap, không tự bỏ qua segment rồi tiếp tục. Có thể chọn recovery point cũ hơn, lấy segment từ replica khác hoặc dừng restore và báo thiếu dữ liệu.

## 10. WAL và journal replay

Snapshot thường phản ánh trạng thái tại một sequence S. WAL/journal giữ thay đổi sau S. Để phục hồi đến target T:

1. Restore snapshot tại S.
2. Xác minh snapshot và checkpoint.
3. Đọc WAL theo đúng thứ tự sequence.
4. Bỏ record chưa commit theo protocol.
5. Replay các transaction đã commit đến T.
6. Kiểm tra sequence cuối cùng và commit marker.
7. Tạo checkpoint mới nếu recovery protocol yêu cầu.
8. Force dữ liệu và metadata cần thiết.

~~~text
Snapshot at S
    |
    v
Validate snapshot + manifest
    |
    v
Replay committed WAL S+1 ... T
    |
    v
Verify commit sequence == T
    |
    v
Build/rebuild indexes
    |
    v
Verify store invariants
~~~

WAL replay phải idempotent hoặc có recovery marker để restart sau crash không áp dụng một transaction hai lần. Nếu mỗi record có transaction ID, sequence và commit marker, recovery có thể phân biệt record đã commit với phần đuôi chưa hoàn tất.

Không replay WAL chỉ dựa vào thứ tự tên file. Dùng sequence/LSN trong record và manifest.

## 11. Phân biệt sequence, timestamp và generation

Các giá trị này giải quyết những câu hỏi khác nhau:

| Giá trị | Ý nghĩa | Không nên dùng thay cho |
|---|---|---|
| Timestamp | Thời gian tạo hoặc commit theo clock | Thứ tự commit tuyệt đối |
| Sequence/LSN | Vị trí/thứ tự trong log | Schema version |
| Generation | Phiên bản snapshot/data/index đã publish | Application build |
| Schema version | Cách diễn giải record | File format version |
| Format version | Cách parse byte/framing | Business revision |
| Application build | Phiên bản binary | Compatibility guarantee |

Clock có thể lệch hoặc quay lùi; timestamp không phải lúc nào cũng đủ để xác định transaction nào đứng trước. Sequence/LSN phù hợp hơn cho WAL ordering nếu được cấp phát và commit theo protocol của storage.

## 12. Đối soát manifest, data, index và metadata

Một store có nhiều thành phần phụ thuộc nhau:

- Data segment chứa record.
- Index ánh xạ key đến offset hoặc segment.
- Manifest xác định generation và file đang active.
- Catalog chứa object metadata và schema version.
- WAL/journal giữ transaction chưa checkpoint.
- Checkpoint ghi vị trí recovery.

Các thành phần phải cùng generation hoặc có watermark tương thích. Ví dụ index generation 42 không được trỏ vào data generation 41 nếu format không hỗ trợ quan hệ đó.

Kiểm tra:

- Manifest liệt kê đủ file.
- Mỗi file trong manifest tồn tại và checksum đúng.
- Index entries trỏ đến offset hợp lệ.
- Offset và length nằm trong file bounds.
- Record ID và key trong index khớp record thực.
- Không có duplicate key ngoài quy tắc nghiệp vụ.
- Catalog không trỏ đến object đã mất.
- Mọi object bắt buộc đều có record.
- Checkpoint không vượt committed WAL sequence.
- WAL replay kết thúc ở target sequence dự kiến.

Nếu index có thể rebuild từ data source-of-truth, có thể restore data trước rồi rebuild index. Tuy nhiên, phải xác minh data đầy đủ và schema tương thích trước khi dùng index mới.

## 13. Kiểm tra checksum ở nhiều cấp

Một checksum toàn file phát hiện byte bị thay đổi nhưng không xác nhận cấu trúc record hoặc quan hệ giữa file.

Nên có các cấp:

| Cấp | Kiểm tra |
|---|---|
| File | SHA-256/BLAKE3 hoặc algorithm đã khai báo |
| Block/page | Checksum từng block để định vị corruption |
| Record | Length, checksum, framing, schema version |
| Segment | Header, footer, sequence range, record count |
| Generation | Manifest, file list, parent generation, root hash |
| Logical store | Key uniqueness, reference integrity, business invariants |

Checksum không thay thế MAC/chữ ký khi cần xác thực nguồn gốc. CRC phù hợp phát hiện lỗi ngẫu nhiên nhưng không chống attacker cố ý sửa dữ liệu.

## 14. Kiểm tra record sau khi restore

Sau khi file-level verification pass, cần parse record theo format đã biết:

- Magic/header hợp lệ.
- Length không âm và nằm trong file bounds.
- Record không vượt giới hạn kích thước.
- Checksum record khớp.
- Schema version được hỗ trợ.
- Field bắt buộc tồn tại.
- Encoding và byte order đúng.
- Enum/flags không chứa giá trị cấm.
- Sequence và record ID hợp lệ.

Không tin length trong file. Dùng Math.addExact() khi tính offset + length để tránh overflow. Không cấp phát buffer theo length chưa giới hạn vì file hỏng có thể yêu cầu hàng gigabyte bộ nhớ.

Nếu một record lỗi, ghi nhận file, offset, segment và loại lỗi. Tùy storage contract, có thể dừng toàn bộ restore hoặc cách ly partition/segment. Không âm thầm bỏ record nếu điều đó làm thay đổi semantics của dữ liệu.

## 15. Kiểm tra schema version

Schema version mô tả cấu trúc và semantics của record. Sau restore, xác định:

- Các version đang có trong từng file/record.
- Version thấp nhất và cao nhất.
- Có version chưa được ứng dụng hỗ trợ hay không.
- Có migration path từ version cũ sang current không.
- Conversion có mất dữ liệu hoặc không thể đảo ngược không.
- Field mới thiếu ở record cũ được default theo quy tắc nào.
- Field cũ không còn dùng được có được giữ lại trong raw bytes không.

Không giả định mọi record trong một store có cùng schema version. Append-only log có thể chứa nhiều version trong lúc migration diễn ra. Verifier cần thống kê theo version và kiểm tra mọi version nằm trong compatibility policy.

## 16. Kiểm tra format version, codec và encryption

Schema là một lớp trong nhiều lớp định dạng:

- Container/file format: header, framing, footer.
- Record schema: field và semantics.
- Compression codec: gzip, zstd hoặc codec riêng.
- Encryption format: algorithm, nonce/IV, tag và key ID.
- Index format: page layout, key encoding, comparator.

Ứng dụng có thể hiểu schema nhưng không đọc được codec hoặc encryption format. Manifest cần khai báo từng lớp và verifier phải xác minh provider/algorithm/key có sẵn.

Không đổi key ID hoặc encryption mode bằng cách sửa manifest thủ công. Nếu key không còn, restore phải dừng hoặc đi theo quy trình key recovery/escrow được phê duyệt.

## 17. Ma trận tương thích ứng dụng và dữ liệu

Lập compatibility matrix trước khi khởi động binary:

| Ứng dụng | Đọc schema V5 | Đọc schema V6 | Đọc schema V7 | Ghi schema |
|---|---:|---:|---:|---|
| App 5.6 | Có | Không | Không | V5 |
| App 5.7 | Có | Có | Không | V5 hoặc V6 theo cấu hình |
| App 5.8 | Có | Có | Có | V7 |

Đây là ví dụ minh họa. Điền ma trận từ contract thực tế, không suy luận chỉ từ số phiên bản application.

Ngoài schema, cần kiểm tra:

- File format version.
- Index format.
- WAL record version.
- Codec/compression support.
- Encryption algorithm và key availability.
- Feature flag có bật writer mới không.
- Migration binary có thể chạy với data version đã restore không.

Ứng dụng đọc được không có nghĩa ứng dụng ghi an toàn. Một binary cũ có thể đọc schema mới bằng cách bỏ qua field nhưng khi ghi lại sẽ làm mất field đó. Kiểm tra read compatibility và write compatibility riêng.

## 18. Chọn binary nào để phục hồi?

Có ba hướng thường gặp:

### Dùng đúng phiên bản đã tạo backup

Phù hợp khi cần tái tạo môi trường gốc và version cũ vẫn được hỗ trợ, an toàn. Cần xác minh runtime, dependency, codec và key vẫn có.

### Dùng phiên bản mới có backward reader

Phù hợp khi ứng dụng mới đọc được schema cũ và có migration được kiểm thử. Nên restore vào staging, chạy migration trên generation mới và xác minh trước cutover.

### Dùng migration tool riêng

Phù hợp khi binary phục vụ hiện tại không nên chứa decoder/migration cũ hoặc cần chuyển dữ liệu qua nhiều version. Migration tool phải có version rõ, audit log, dry-run và recovery protocol.

Không dùng binary mới để tự động rewrite dữ liệu ngay trong lần đọc kiểm tra đầu tiên. Tách verification read-only khỏi migration write để biết chính xác trạng thái trước khi thay đổi.

## 19. Read-only verification trước migration

Quy trình tốt thường có hai pha:

1. **Verification read-only:** đọc, parse, hash, kiểm tra invariant và tạo report. Không thay đổi payload hoặc manifest nguồn.
2. **Migration/recovery write:** chỉ chạy sau khi report pass hoặc có kế hoạch xử lý lỗi được phê duyệt; ghi vào generation mới.

Lợi ích:

- Có baseline trước migration.
- Phân biệt corruption có sẵn với lỗi do migration.
- Có thể chạy lại verifier để so sánh.
- Dễ quyết định rollback hoặc forward recovery.
- Không vô tình làm thay đổi backup nguồn.

Nếu WAL replay là bắt buộc để tạo trạng thái nhất quán, replay vào staging generation, không sửa backup archive gốc.

## 20. Kiểm tra application build và runtime

Manifest có thể ghi writer build, nhưng không phải mọi build đều đảm bảo compatibility. Trước cutover, kiểm tra:

- Application artifact đúng checksum/signature.
- JDK/runtime version nằm trong support range.
- Migration tool đúng version.
- Dependency codec/encryption có mặt.
- Configuration có storage root và key ID đúng.
- Feature flags không bật format writer mà consumer chưa hiểu.
- Các node trong cluster có cùng compatibility level cần thiết.

Trong rolling deployment, không cho node cũ ghi schema mà node mới không đọc được, hoặc node mới ghi schema mà node cũ không hiểu. Nếu chưa thể đồng bộ version, dùng expand-contract: deploy reader hỗ trợ trước, rồi mới bật writer schema mới.

## 21. Kiểm tra index và khả năng rebuild

Index sau restore có thể:

- Khớp generation và checksum.
- Có checksum đúng nhưng chứa offset sai do manifest/index lệch.
- Thiếu entry do backup không cùng snapshot.
- Dùng index format cũ mà binary hiện tại không đọc được.

Kiểm tra index bằng cách sample hoặc full scan tùy yêu cầu:

1. Parse page header và checksum.
2. Kiểm tra key ordering/comparator.
3. Kiểm tra offset/length nằm trong data segment.
4. Đọc record tại offset và so sánh key.
5. Kiểm tra duplicate hoặc missing key.
6. So sánh entry count với data scan.

Nếu index là dữ liệu dẫn xuất và có thể rebuild, rebuild trong staging sau khi data verification pass. Sau đó chạy lại đối soát giữa index mới và data. Không rebuild index từ data chưa được xác minh.

## 22. Đối soát số lượng và quan hệ logic

File count và byte count chỉ là kiểm tra thô. Cần các invariant phù hợp domain:

- Số object active trong catalog bằng số object có record.
- Mỗi foreign/reference key trỏ đến object tồn tại.
- Mỗi segment nằm trong manifest có sequence range hợp lệ.
- Không có record ID trùng ngoài policy.
- Tombstone không bị biến mất trước retention.
- Object đã xóa không xuất hiện lại do restore thiếu deletion ledger.
- Tổng số record theo partition khớp catalog.
- Tổng balance/count/aggregate theo domain khớp báo cáo chuẩn nếu có.

Các aggregate có thể phát hiện sai lệch lớn nhưng không thay thế record-level validation. Hai lỗi khác nhau có thể bù trừ để tổng vẫn bằng nhau.

## 23. Xử lý tombstone và deletion ledger

Khi restore backup cũ, dữ liệu đã bị xóa sau thời điểm backup có thể xuất hiện trở lại. Nếu hệ thống có deletion ledger hoặc tombstone ngoài data snapshot, cần replay chúng trước khi publish.

Kiểm tra:

- Deletion ledger có sequence và backup dependency đúng.
- Mọi tombstone cần áp dụng nằm sau snapshot sequence và không vượt recovery target.
- Tombstone áp dụng idempotently.
- Không xóa nhầm object được tạo lại với ID/revision mới.
- Backup retention/legal hold được tôn trọng.
- Các replica/cache được đồng bộ theo deletion policy.

Không dùng timestamp đơn thuần để quyết định tombstone mới hơn record nếu hệ thống có sequence hoặc revision chính thức. Clock skew có thể khiến thứ tự sai.

## 24. Phát hiện dữ liệu thiếu và dữ liệu thừa

Đối soát tạo ra hai nhóm:

| Nhóm | Ý nghĩa | Hành động |
|---|---|---|
| Missing | Manifest/catalog tham chiếu file hoặc record không tồn tại | Dừng hoặc cách ly phạm vi ảnh hưởng, tìm backup/replica/WAL |
| Extra | File/record tồn tại nhưng không có tham chiếu hiện hành | Xác minh temp, generation cũ, backup và lease trước khi quarantine |

Extra không tự động là lỗi; có thể là orphan do crash hoặc file được giữ theo retention. Missing nghiêm trọng hơn vì có thể là mất dữ liệu, nhưng cũng cần loại trừ scan partial, volume chưa mount hoặc path mapping sai.

Không xóa extra trước khi restore hoàn tất. Giữ report để so sánh sau khi WAL replay và index rebuild, vì những bước này có thể tạo reference mới.

## 25. Phân loại kết quả verification

Một verifier nên trả trạng thái có cấu trúc:

| Trạng thái | Ý nghĩa | Cho phép cutover? |
|---|---|---|
| PASS | Tất cả kiểm tra bắt buộc đạt | Có, nếu operational checks cũng đạt |
| PASS_WITH_WARNINGS | Kiểm tra bắt buộc đạt, có sai lệch không ảnh hưởng correctness theo policy | Chỉ khi warning được chấp nhận |
| INCOMPLETE | Scan chưa hết, thiếu permission hoặc thiếu dependency | Không |
| CORRUPT | Checksum, framing hoặc invariant bắt buộc sai | Không |
| INCOMPATIBLE | Binary/schema/codec/key không tương thích | Không |
| NEEDS_REPAIR | Có thể phục hồi bằng WAL/replica/index rebuild | Chưa, phải repair rồi verify lại |
| FAILED | Lỗi không phân loại hoặc verifier gặp sự cố | Không |

Không chuyển INCOMPLETE thành PASS chỉ vì không tìm thấy lỗi. Chưa quan sát được dữ liệu không đồng nghĩa dữ liệu đúng.

## 26. Ví dụ kết quả verification report

~~~yaml
restoreId: restore-20261209-001
backupId: backup-20261209-001
storeId: customer-store-01
stagingGeneration: 42
snapshotSequence: 820000
replayedThroughSequence: 824500
applicationBuild: app-5.8.2
schemaVersions:
  min: 6
  max: 7
  unsupported: []
checks:
  manifestSignature: PASS
  fileCount: PASS
  fileSize: PASS
  fileChecksum: PASS
  walContinuity: PASS
  recordFraming: PASS
  indexReferences: PASS
  catalogIntegrity: PASS
  deletionLedger: PASS
  schemaCompatibility: PASS
warnings: []
status: PASS
~~~

Report phải bất biến sau khi hoàn tất hoặc có revision/audit nếu được cập nhật. Gắn checksum/signature cho report nếu nó là bằng chứng audit. Không chỉ log dòng "restore OK" không có restore ID và recovery point.

## 27. State machine của restore

~~~text
PLANNED
   |
   v
STAGING_CREATED
   |
   v
MANIFEST_VERIFIED
   |
   v
FILES_RESTORED
   |
   v
FILES_VERIFIED
   |
   v
WAL_REPLAYED
   |
   v
LOGICAL_VERIFIED
   |
   v
COMPATIBILITY_VERIFIED
   |
   v
READY_TO_PUBLISH
   |
   v
PUBLISHED
   |
   v
SERVING

Any failed mandatory check -> HOLD / FAILED
Repairable issue -> NEEDS_REPAIR -> VERIFY_AGAIN
~~~

Mỗi state cần ghi:

- Restore ID.
- Backup ID và manifest digest.
- Staging path/generation.
- Current state và state revision.
- Recovery target sequence.
- Application/schema compatibility result.
- Started/updated/completed timestamp.
- Error code và retry count.

State transition phải idempotent. Nếu process restart, nó đọc state đã commit và tiếp tục hoặc chạy lại bước an toàn. Không đánh dấu PUBLISHED trước khi pointer/manifest mới đã được publish bền vững.

## 28. Recovery khi process crash giữa restore

Crash có thể xảy ra:

- Khi copy một file lớn.
- Sau khi copy nhưng trước checksum verify.
- Giữa WAL replay.
- Sau replay nhưng trước checkpoint.
- Trong lúc rebuild index.
- Sau khi ghi manifest mới nhưng trước publish CURRENT.
- Sau publish nhưng trước khi ghi restore state.

Thiết kế:

- Mỗi file có trạng thái copy/verified.
- Destination tạo bằng CREATE_NEW hoặc temp name riêng.
- Partial file không được coi là verified.
- WAL replay có sequence checkpoint và transaction ID.
- Index rebuild có generation riêng.
- Publish có intent/commit record hoặc atomic manifest replacement.
- Recovery reconcile state ledger với filesystem để xử lý crash giữa hai thao tác.

Nếu không thể xác định bước cuối đã commit, giữ generation ở staging và chạy verifier/recovery; không tự động đưa vào serving.

## 29. Repair: khi nào rebuild, khi nào dừng?

Một số lỗi có thể sửa:

| Sai lệch | Hướng xử lý có thể |
|---|---|
| Index hỏng nhưng data đầy đủ | Rebuild index trong staging |
| WAL tail chưa commit | Bỏ phần chưa commit theo recovery protocol |
| Thiếu WAL segment có replica | Lấy segment từ replica và xác minh checksum |
| File copy bị hỏng | Copy lại từ backup source immutable |
| Schema cũ được hỗ trợ migration | Migrate sang generation mới |
| Codec/key thiếu | Khôi phục dependency/key trước khi tiếp tục |

Một số lỗi cần dừng:

- Missing committed data không có backup/replica.
- Checksum sai và không có nguồn bản sao đáng tin.
- Manifest signature không hợp lệ.
- Sequence gap không giải thích được.
- Record framing sai ngoài khả năng repair.
- Store ID hoặc encryption key không khớp.
- Compatibility không có migration path đã kiểm thử.

Không tự sửa byte trong backup gốc. Repair trên staging/generation mới và giữ nguyên nguồn để audit hoặc thử lại.

## 30. Migration sau restore

Nếu cần nâng schema:

1. Restore và verify source schema trước.
2. Chọn migration tool và target schema version.
3. Tạo generation đích riêng.
4. Chuyển đổi deterministic và idempotent.
5. Ghi checkpoint theo partition/record.
6. Kiểm tra số lượng, checksum và business invariant.
7. Rebuild index cho schema đích.
8. Tạo manifest mới với schema/format version.
9. Chạy verifier lại trên generation đích.
10. Chỉ publish sau khi compatibility check pass.

Không trộn migration với verification source. Giữ report trước migration để biết dữ liệu nguồn có lỗi gì và report sau migration để xác nhận chuyển đổi không tạo lỗi mới.

## 31. Cutover và publish generation

Khi staging đạt READY_TO_PUBLISH:

1. Xác nhận writer cũ đã dừng hoặc được fence.
2. Đảm bảo data/index/manifest cùng generation.
3. Force file và metadata theo durability contract.
4. Tạo manifest/pointer mới.
5. Publish CURRENT bằng atomic replacement nếu provider hỗ trợ.
6. Đọc lại CURRENT và xác minh generation.
7. Khởi động reader theo generation mới.
8. Cho phép writer sau khi mọi compatibility gate đạt.
9. Giữ generation cũ theo rollback policy.

Không mở writer trước khi publish hoàn tất. Nếu writer cũ vẫn có thể ghi vào generation cũ, cần fencing token hoặc maintenance barrier để ngăn split-brain.

## 32. Rollback sau cutover

Rollback ứng dụng và rollback dữ liệu là hai việc khác nhau:

- Rollback ứng dụng: chạy binary trước đó.
- Rollback generation: trỏ CURRENT về generation cũ.
- Forward recovery: giữ generation mới và sửa lỗi.

Nếu đã có write mới sau cutover, quay CURRENT về generation cũ có thể làm mất các write đó. Cần xác định:

- Có delta log từ lúc cutover không?
- Có thể replay delta vào generation cũ không?
- Schema mới có thể reverse-migrate không?
- Có side effect ngoài file store không?
- Reader nào đang pin generation mới?

Không thực hiện rollback generation nếu chưa có kế hoạch bảo toàn write sau cutover. Khi reverse migration không an toàn, forward recovery có thể là lựa chọn duy nhất.

## 33. Kiểm tra sau khi ứng dụng khởi động

Sau cutover nhưng trước khi mở traffic đầy đủ:

- Đọc thử các key đại diện ở nhiều partition.
- Chạy health check chỉ đọc.
- Kiểm tra index lookup và full scan sample.
- Kiểm tra write/read round trip trên canary object được phép.
- Xác minh sequence mới bắt đầu sau recovery target.
- Kiểm tra không có writer nào dùng generation cũ.
- Theo dõi error rate, checksum error, missing reference và latency.
- Xác minh backup mới có thể được tạo từ generation đã phục hồi.

Canary write cần một object hoặc namespace dành riêng, có thể cleanup theo policy. Không dùng record nghiệp vụ thật để thử nếu chưa có kế hoạch rollback.

## 34. Bằng chứng và audit trail

Giữ lại:

- Backup manifest và signature verification result.
- File checksum report.
- WAL segment list và replay range.
- Record/index/catalog verification report.
- Schema/format/application compatibility matrix.
- Migration report nếu có.
- Restore state transitions.
- Cutover timestamp và generation ID.
- Người hoặc automation đã phê duyệt bước publish.
- Warnings, exceptions và repair actions.

Audit report nên có ID liên kết, không nhất thiết lưu full path nhạy cảm ở mọi log. Bảo vệ report khỏi sửa đổi trái phép và áp dụng retention tương ứng với dữ liệu được phục hồi.

## 35. Metric và cảnh báo

Metric vận hành:

- restore_duration_seconds
- restore_files_total
- restore_bytes_total
- restore_file_checksum_failures_total
- restore_manifest_validation_failures_total
- restore_wal_replay_sequence
- restore_wal_replay_lag
- restore_record_parse_failures_total
- restore_missing_references_total
- restore_extra_files_total
- restore_schema_versions_total
- restore_unsupported_versions_total
- restore_index_rebuild_duration_seconds
- restore_verification_status
- restore_cutover_generation
- restore_post_cutover_errors_total

Gắn label có cardinality giới hạn như store ID, restore type và stage. Không dùng full path hoặc record ID làm metric label.

Alert nếu:

- Restore vượt RTO dự kiến.
- Checksum hoặc manifest signature fail.
- WAL chain bị gap.
- Unsupported schema/codec/key xuất hiện.
- Missing reference khác 0.
- Verification incomplete nhưng có yêu cầu cutover.
- Generation sau publish không khớp manifest.
- Writer tiếp tục ghi generation cũ.

## 36. Kiểm thử restore và reconciliation

### Manifest và file verification

- Manifest signature hợp lệ/không hợp lệ.
- Thiếu file bắt buộc.
- File thừa trong namespace backup.
- File size mismatch.
- Checksum mismatch một bit.
- Duplicate path sau canonicalization.
- Path traversal trong manifest/archive.
- Backup chain thiếu parent hoặc sequence gap.

### WAL và logical consistency

- Replay đúng từ S đến T.
- Record chưa commit ở tail bị xử lý đúng.
- Crash giữa replay và restart không duplicate transaction.
- Checkpoint không vượt committed sequence.
- Index offset ngoài file bounds bị phát hiện.
- Duplicate key và missing reference được báo.
- Tombstone sau snapshot được áp dụng.
- Restore point trước/sau một transaction cho kết quả mong đợi.

### Compatibility

- Schema version cũ được reader mới hỗ trợ.
- Future schema bị từ chối rõ ràng.
- Binary cũ không ghi đè field mới.
- Codec/encryption key thiếu làm restore hold.
- Migration idempotent khi retry.
- Index format và data schema không tương thích bị phát hiện.

### Crash/cutover

- Crash sau copy trước checksum.
- Crash sau WAL replay trước checkpoint.
- Crash trong index rebuild.
- Crash trước/sau publish CURRENT.
- Writer cũ bị fence.
- Reader pin generation cũ được xử lý.
- Rollback có write delta sau cutover.
- Restore lại từ backup đã phục hồi.

Một restore drill phải chạy trên môi trường cô lập, với backup thật đã được kiểm soát. Chỉ kiểm tra file tồn tại hoặc gọi API restore thành công không đủ chứng minh khả năng phục hồi.

## 37. Checklist trước khi cho phép phục vụ

- Backup ID, store ID, base chain và recovery point đúng.
- Manifest signature/MAC hợp lệ.
- Mọi file bắt buộc có mặt và đúng size/checksum.
- Không có path traversal hoặc duplicate path.
- WAL/journal liên tục và replay đến target sequence.
- Checkpoint và commit marker hợp lệ.
- Record framing, checksum và schema được xác minh.
- Data, index, catalog và manifest cùng generation.
- Index reference và offset hợp lệ.
- Tombstone/deletion ledger được áp dụng đúng.
- Không còn missing reference bắt buộc.
- Extra file được phân loại, chưa xóa tự động.
- Codec, compression, encryption key và format version có hỗ trợ.
- Application build có read/write compatibility cần thiết.
- Migration đã chạy riêng và verifier sau migration pass.
- Restore report đầy đủ, không INCOMPLETE.
- Writer cũ đã dừng hoặc bị fence.
- CURRENT/pointer publish thành công và đọc lại đúng generation.
- Post-cutover health check và canary đạt.
- Có rollback/forward recovery plan và giữ generation cũ theo policy.

Đối soát dữ liệu và kiểm tra phiên bản sau phục hồi là cổng an toàn giữa thao tác copy và việc đưa ứng dụng trở lại phục vụ. Hãy restore vào staging, xác thực manifest và checksum, kiểm tra backup chain/WAL, parse record, đối soát data/index/catalog/tombstone, rồi xác minh schema, format, codec, key và application compatibility. Phân loại rõ PASS, INCOMPLETE, CORRUPT, INCOMPATIBLE và NEEDS_REPAIR; mọi trạng thái chưa chắc chắn đều phải giữ ở staging. Chỉ publish generation sau khi recovery và verifier đạt yêu cầu, writer cũ được fence và report có đủ bằng chứng. Một restore được coi là hoàn tất khi dữ liệu đúng, ứng dụng hiểu đúng dữ liệu và hệ thống có thể tiếp tục ghi mà không phá hủy trạng thái đã phục hồi.
