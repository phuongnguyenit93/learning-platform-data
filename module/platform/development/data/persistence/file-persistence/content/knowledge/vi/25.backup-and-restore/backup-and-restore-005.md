# Kiểm tra số phần, kích thước và checksum của bản sao lưu

Một bản sao lưu chỉ có ích khi có thể xác minh rằng mọi phần dữ liệu cần thiết đều tồn tại, có đúng kích thước và chứa đúng bytes đã được ghi nhận lúc tạo backup. Một thư mục backup có thể vẫn tồn tại dù một part bị thiếu, bị truncate, bị lặp, bị đổi tên hoặc bị hỏng nội dung. Việc kiểm tra rằng file mở được hoặc tổng dung lượng thư mục có vẻ hợp lý không chứng minh backup có thể restore.

Với lưu trữ bền vững bằng tệp trong Java, cần có inventory mô tả chính xác backup gồm bao nhiêu part, thứ tự, offset, kích thước và checksum của từng part. Sau khi xác minh từng part, hệ thống kiểm tra tổng kích thước và checksum của toàn bộ luồng bytes theo đúng thứ tự ghép. Manifest phải được công bố là COMPLETE sau khi các part đã được ghi, force và xác minh. Restore chỉ sử dụng backup đã qua các bước kiểm tra này.

Bài học này trình bày cách thiết kế manifest backup, kiểm tra số phần, phát hiện part thiếu/lặp/sai thứ tự, xác minh kích thước và SHA-256, xử lý backup chưa hoàn tất, bảo vệ manifest, kiểm tra bằng Java NIO và diễn tập restore.

## 1. Một backup hoàn chỉnh cần chứng minh điều gì?

Trước khi cho phép restore, cần trả lời:

1. Backup có đúng số part như manifest đã công bố không?
2. Mọi part có đúng tên, index và thứ tự không?
3. Các part có liên tục về offset, không overlap và không có gap không?
4. Kích thước thực tế của mỗi part có khớp kích thước kỳ vọng không?
5. Tổng kích thước có khớp manifest không?
6. Checksum từng part có khớp không?
7. Checksum của toàn bộ luồng bytes sau khi ghép theo thứ tự có khớp không?
8. Manifest có đáng tin và backup đã được đánh dấu COMPLETE chưa?
9. Restore có thể đọc đúng format, key và metadata cần thiết không?

Không có một phép kiểm tra đơn lẻ nào trả lời được tất cả. Part count phát hiện thiếu file nhưng không phát hiện lật bit. Checksum phát hiện bytes sai nhưng không chứng minh danh sách part đầy đủ nếu manifest cũng bị thiếu hoặc bị sửa. Tổng kích thước đúng vẫn có thể chứa một part bị lặp và một part khác bị thiếu.

## 2. Backup đơn tệp và backup chia nhiều part

Backup có thể được lưu thành một file lớn hoặc chia thành nhiều part:

~~~text
backup-2026-12-09/
  manifest.json
  part-00000.bin
  part-00001.bin
  part-00002.bin
  part-00003.bin
~~~

Chia part có lợi khi:

- Có giới hạn kích thước file hoặc object trên storage đích.
- Cần truyền lại riêng phần bị lỗi.
- Muốn upload song song.
- Cần checkpoint tiến độ.
- Muốn giới hạn bộ nhớ khi sao lưu dữ liệu lớn.

Đổi lại, restore phải biết chính xác thứ tự và ranh giới của từng part. Không được dựa vào thứ tự liệt kê thư mục hoặc sắp xếp tên file theo từ điển.

## 3. Manifest là inventory có thẩm quyền

Manifest mô tả backup cần có:

~~~json
{
  "manifestVersion": 1,
  "backupId": "backup-2026-12-09-001",
  "sourceGeneration": "gen-120",
  "state": "COMPLETE",
  "partCount": 4,
  "totalSizeBytes": 10485760,
  "totalSha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "parts": [
    {
      "index": 0,
      "fileName": "part-00000.bin",
      "offset": 0,
      "sizeBytes": 3145728,
      "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    },
    {
      "index": 1,
      "fileName": "part-00001.bin",
      "offset": 3145728,
      "sizeBytes": 3145728,
      "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    },
    {
      "index": 2,
      "fileName": "part-00002.bin",
      "offset": 6291456,
      "sizeBytes": 3145728,
      "sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
    },
    {
      "index": 3,
      "fileName": "part-00003.bin",
      "offset": 9437184,
      "sizeBytes": 1048576,
      "sha256": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"
    }
  ]
}
~~~

Các giá trị digest trong ví dụ chỉ minh họa cấu trúc. Manifest thực tế phải chứa digest được tính từ bytes thật.

Các trường quan trọng:

| Trường | Mục đích |
|---|---|
| manifestVersion | Version của định dạng manifest |
| backupId | Định danh duy nhất của lần backup |
| sourceGeneration | Snapshot/generation nguồn |
| state | PREPARING, COMPLETE hoặc trạng thái lỗi theo protocol |
| partCount | Số part được mong đợi |
| totalSizeBytes | Tổng số byte của luồng backup |
| totalSha256 | Digest của toàn bộ luồng bytes sau khi ghép theo thứ tự |
| parts | Inventory từng part |
| index | Thứ tự logic của part |
| fileName | Tên file part |
| offset | Vị trí bắt đầu trong luồng logic |
| sizeBytes | Kích thước kỳ vọng |
| sha256 | Digest của bytes trong part |

Manifest là nguồn inventory. Không suy ra part count bằng cách đếm mọi file trong thư mục vì thư mục có thể chứa log, staging, file tạm hoặc artifact không thuộc backup.

## 4. Vì sao cần cả checksum từng part và checksum toàn bộ?

Checksum từng part giúp xác định chính xác phần nào bị hỏng và chỉ cần truyền lại phần đó. Checksum toàn bộ chứng minh thứ tự ghép cuối cùng tạo ra đúng luồng bytes đã được ghi nhận.

Ví dụ:

~~~text
Part 0: SHA-256 hợp lệ
Part 1: SHA-256 hợp lệ
Part 2: SHA-256 hợp lệ

Nhưng khi ghép sai thứ tự:
Part 0 + Part 2 + Part 1

=> Total SHA-256 không khớp
~~~

Nếu chỉ kiểm tra checksum từng part mà không kiểm tra index và offset, hệ thống có thể ghép các part hợp lệ theo thứ tự sai. Nếu chỉ kiểm tra checksum toàn bộ, khi sai sẽ khó xác định part nào cần truyền lại.

Nên dùng cả hai cấp:

- Per-part digest: xác minh bytes của từng part.
- Whole-stream digest: xác minh chuỗi bytes hoàn chỉnh theo thứ tự logic.

## 5. Phát hiện part thiếu, lặp và sai thứ tự

Giả sử manifest yêu cầu bốn part có index 0, 1, 2, 3:

| Inventory thực tế | Kết quả |
|---|---|
| 0, 1, 2, 3 | Đủ index |
| 0, 1, 3 | Thiếu part 2 |
| 0, 1, 1, 2, 3 | Duplicate index 1 |
| 0, 2, 1, 3 | Sai thứ tự nếu thứ tự lưu là bắt buộc |
| 0, 1, 2, 3, 4 | Có part ngoài manifest hoặc version protocol khác |

Validator phải kiểm tra:

- Số entry trong manifest bằng partCount.
- Index bắt đầu theo quy ước, thường là 0, và tăng liên tục.
- Không có index trùng.
- Không có filename trùng.
- Offset của part tiếp theo bằng offset trước cộng size trước.
- Không có gap hoặc overlap.
- Tổng size bằng totalSizeBytes.

Không sắp xếp lại danh sách rồi bỏ qua lỗi thứ tự nếu protocol yêu cầu inventory được lưu theo index tăng dần. Nếu muốn cho phép manifest entries không theo thứ tự vật lý, phải sắp xếp theo index một cách tường minh, đồng thời vẫn kiểm tra index duy nhất và contiguous.

## 6. Không dựa vào thứ tự tên file

Sắp xếp từ điển có thể tạo thứ tự sai:

~~~text
part-1.bin
part-10.bin
part-11.bin
part-2.bin
~~~

Nếu dùng tên file làm thứ tự, part 10 có thể bị đọc trước part 2. Dùng numeric index trong manifest. Tên file có thể zero-pad để dễ quan sát, nhưng index mới là nguồn xác định thứ tự.

Không dùng thứ tự trả về từ Files.list hoặc DirectoryStream làm thứ tự restore; filesystem không cam kết thứ tự liệt kê.

## 7. Kiểm tra offset, gap và overlap

Nếu mỗi part biểu diễn một đoạn liên tiếp của luồng backup, part đầu tiên bắt đầu tại offset 0. Với mỗi part:

~~~text
expectedOffset = previousOffset + previousSize

part.offset == expectedOffset
nextOffset = part.offset + part.sizeBytes
~~~

Ví dụ:

| Part | Offset | Size | End exclusive |
|---|---:|---:|---:|
| 0 | 0 | 1000 | 1000 |
| 1 | 1000 | 1000 | 2000 |
| 2 | 2000 | 500 | 2500 |

Nếu part 2 bắt đầu tại 2100, có gap 100 bytes. Nếu bắt đầu tại 1900, nó overlap 100 bytes với part trước. Cả hai đều phải bị từ chối theo format liên tục.

Phép cộng offset phải kiểm tra overflow. Không để offset + size tràn long rồi trở thành số nhỏ, khiến validator chấp nhận nhầm.

## 8. Kích thước logic và kích thước vật lý

Một backup có thể được nén hoặc mã hóa:

- totalSizeBytes thường là kích thước của luồng backup được lưu trên storage.
- sourceLogicalBytes có thể là kích thước dữ liệu trước nén.
- restoredLogicalBytes là kích thước dữ liệu sau giải nén/giải mã.

Không so sánh kích thước file backup nén với kích thước dữ liệu nguồn rồi kết luận thiếu. Manifest nên ghi rõ đơn vị và tầng dữ liệu:

| Trường | Ý nghĩa |
|---|---|
| storedSizeBytes | Bytes thực lưu trong backup |
| logicalSizeBytes | Bytes logic trước nén |
| restoredSizeBytes | Bytes dự kiến sau giải nén/giải mã |
| totalSizeBytes | Tổng bytes của các part theo định nghĩa manifest |

Nếu backup được chia part sau khi nén, part size và total digest nên áp dụng trên bytes đã nén. Nếu chia trước khi nén từng part độc lập, manifest cần ghi codec và checksum cho đúng tầng dữ liệu; không ghép các payload đã giải nén theo cách không được định nghĩa.

## 9. Chọn thuật toán checksum

| Thuật toán | Đặc điểm | Sử dụng |
|---|---|---|
| CRC32C | Nhanh, phát hiện lỗi ngẫu nhiên | Kiểm tra record/segment trong cùng hệ thống |
| SHA-256 | Digest mật mã, phổ biến và có sẵn trong Java | Kiểm tra nội dung backup và truyền tải |
| SHA-512 | Digest dài hơn, có thể hữu ích theo policy | Khi format hoặc tiêu chuẩn yêu cầu |
| HMAC-SHA-256 | Có khóa bí mật | Xác thực manifest/nội dung trước sửa đổi trái phép |
| Digital signature | Xác minh bằng public key | Xác thực nguồn backup và manifest |

SHA-256 phát hiện thay đổi bytes nếu expected digest được bảo vệ. Nếu người có thể sửa backup cũng sửa được manifest, họ có thể tính lại SHA-256 và thay cả hai. Khi cần chống giả mạo, ký manifest hoặc dùng HMAC với khóa được quản lý ngoài thư mục backup.

Checksum không phải mã hóa. Không đưa secret key vào manifest hoặc cùng thư mục backup dưới dạng plaintext.

## 10. Kiểm tra checksum từng part

Quy trình cho mỗi part:

1. Xác minh tên part nằm trong thư mục backup.
2. Xác minh file tồn tại và là regular file theo policy.
3. Đọc kích thước thực tế.
4. So sánh với sizeBytes trong manifest.
5. Stream file qua MessageDigest.
6. Đếm số bytes thực đã đọc.
7. So sánh byte count và SHA-256 với manifest.
8. Chỉ đánh dấu part VERIFIED khi mọi bước đạt.

Đọc theo stream để không phải nạp cả part lớn vào heap. Dùng buffer có kích thước cố định và giới hạn số worker kiểm tra song song để tránh gây áp lực memory và I/O.

## 11. Kiểm tra checksum toàn bộ luồng

Khi duyệt part theo index:

1. Khởi tạo một MessageDigest cho toàn luồng.
2. Với từng part, đọc bytes theo đúng thứ tự.
3. Cập nhật digest toàn luồng bằng chính bytes vừa đọc.
4. Sau part cuối, so sánh digest với totalSha256.

Không lấy SHA-256 của từng digest rồi nối các digest đó để gọi là checksum toàn bộ, trừ khi format định nghĩa rõ một Merkle tree hoặc digest-of-digests. Checksum toàn luồng thông thường là SHA-256 của chuỗi bytes gốc sau khi nối các part theo thứ tự.

Với backup rất lớn, cách streaming này chỉ cần một buffer nhỏ, không cần ghép tất cả part thành một file tạm trong lúc xác minh.

## 12. Ví dụ Java: cấu trúc manifest

Ví dụ dùng record và HexFormat, yêu cầu Java 17 trở lên:

~~~java
import java.util.List;
import java.util.Objects;

record BackupPart(
        int index,
        String fileName,
        long offset,
        long sizeBytes,
        String sha256) {

    BackupPart {
        Objects.requireNonNull(fileName);
        Objects.requireNonNull(sha256);
    }
}

record BackupManifest(
        int manifestVersion,
        String backupId,
        String state,
        int partCount,
        long totalSizeBytes,
        String totalSha256,
        List<BackupPart> parts) {

    BackupManifest {
        Objects.requireNonNull(backupId);
        Objects.requireNonNull(state);
        Objects.requireNonNull(totalSha256);
        parts = List.copyOf(parts);
    }
}
~~~

Manifest đã parse vẫn phải được validate. Record constructor chỉ sao chép danh sách và kiểm tra null cơ bản; nó không tự chứng minh index, offset, size hoặc digest hợp lệ.

## 13. Java: xác minh từng part và toàn luồng

Đoạn code sau kiểm tra part count, index, filename trùng, offset liên tục, file type, kích thước, checksum từng part, tổng kích thước và checksum toàn luồng:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.Set;

final class BackupVerifier {

private static final int MAX_PARTS = 1_000_000;
private static final long MAX_PART_SIZE_BYTES =
        16L * 1024 * 1024 * 1024;

record VerificationResult(
        int verifiedParts,
        long verifiedBytes,
        String totalSha256) {
}

static MessageDigest sha256() {
    try {
        return MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException impossible) {
        throw new AssertionError("JVM thiếu SHA-256", impossible);
    }
}

static String hex(byte[] digest) {
    return HexFormat.of().formatHex(digest);
}

static VerificationResult verifyBackup(
        Path backupDirectory,
        BackupManifest manifest) throws IOException {

    if (!"COMPLETE".equals(manifest.state())) {
        throw new IOException("Backup chưa ở trạng thái COMPLETE");
    }
    if (manifest.manifestVersion() != 1) {
        throw new IOException("Manifest version không được hỗ trợ");
    }
    if (manifest.partCount() < 0
            || manifest.partCount() > MAX_PARTS
            || manifest.totalSizeBytes() < 0
            || manifest.partCount() != manifest.parts().size()) {
        throw new IOException("Part count hoặc total size không hợp lệ");
    }
    if (!manifest.totalSha256().matches("[0-9a-f]{64}")) {
        throw new IOException("Total SHA-256 trong manifest không hợp lệ");
    }

    Path root = backupDirectory.toAbsolutePath().normalize();
    if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Backup root không phải thư mục hợp lệ");
    }

    Set<String> names = new HashSet<>();
    MessageDigest wholeDigest = sha256();
    long expectedOffset = 0;
    int verifiedParts = 0;

    for (int expectedIndex = 0;
         expectedIndex < manifest.parts().size();
         expectedIndex++) {

        BackupPart part = manifest.parts().get(expectedIndex);
        if (part.index() != expectedIndex) {
            throw new IOException("Part index thiếu, lặp hoặc sai thứ tự");
        }
        if (part.offset() != expectedOffset
                || part.sizeBytes() < 0
                || part.sizeBytes() > MAX_PART_SIZE_BYTES) {
            throw new IOException("Part offset hoặc size không liên tục");
        }
        if (!names.add(part.fileName())) {
            throw new IOException("Tên part bị lặp");
        }
        if (!part.sha256().matches("[0-9a-f]{64}")) {
            throw new IOException("SHA-256 trong manifest không hợp lệ");
        }

        if (!part.fileName().matches(
                "[A-Za-z0-9][A-Za-z0-9._-]{0,199}")) {
            throw new IOException("Tên part không hợp lệ");
        }

        Path relative = Path.of(part.fileName());
        Path file = root.resolve(relative).normalize();
        if (!file.startsWith(root) || file.equals(root)
                || !Files.isRegularFile(
                        file, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Part thiếu hoặc không phải regular file");
        }

        long actualSize = Files.size(file);
        if (actualSize != part.sizeBytes()) {
            throw new IOException("Kích thước part không khớp: "
                    + part.fileName());
        }

        MessageDigest partDigest = sha256();
        long bytesRead = 0;
        byte[] buffer = new byte[1024 * 1024];

        try (InputStream input = Files.newInputStream(
                file, LinkOption.NOFOLLOW_LINKS)) {
            int count;
            while ((count = input.read(buffer)) != -1) {
                partDigest.update(buffer, 0, count);
                wholeDigest.update(buffer, 0, count);
                try {
                    bytesRead = Math.addExact(bytesRead, count);
                } catch (ArithmeticException overflow) {
                    throw new IOException("Part size bị overflow", overflow);
                }
            }
        }

        if (bytesRead != part.sizeBytes()) {
            throw new IOException("Số bytes đọc không khớp: "
                    + part.fileName());
        }
        if (!hex(partDigest.digest()).equals(part.sha256())) {
            throw new IOException("Checksum part không khớp: "
                    + part.fileName());
        }

        try {
            expectedOffset = Math.addExact(
                    expectedOffset, part.sizeBytes());
        } catch (ArithmeticException overflow) {
            throw new IOException("Tổng offset bị overflow", overflow);
        }
        verifiedParts++;
    }

    if (expectedOffset != manifest.totalSizeBytes()) {
        throw new IOException("Tổng kích thước không khớp manifest");
    }

    String actualWholeDigest = hex(wholeDigest.digest());
    if (!actualWholeDigest.equals(manifest.totalSha256())) {
        throw new IOException("Checksum toàn backup không khớp");
    }

    return new VerificationResult(
            verifiedParts, expectedOffset, actualWholeDigest);
}
}
~~~

Ví dụ giả định manifest đã được parse và xác minh integrity/authenticity từ một nguồn tin cậy. MAX_PARTS và MAX_PART_SIZE_BYTES là giới hạn minh họa, cần cấu hình theo định dạng và capacity thực tế. Trong môi trường có thư mục backup mà user không tin cậy có thể sửa đồng thời, cần ngăn thay file giữa lúc kiểm tra path và mở stream bằng quyền thư mục phù hợp hoặc API file-handle an toàn của nền tảng. Không cho writer sửa backup trong lúc verify.

Code trên định nghĩa whole checksum là SHA-256 của bytes part 0 nối part 1, part 2 và tiếp tục theo index. Nếu format backup của hệ thống dùng Merkle root hoặc checksum trên dữ liệu đã giải nén, phải thay thuật toán theo đúng format; không đổi cách tính mà vẫn giữ cùng tên trường.

## 14. Trường hợp backup rỗng

Backup có thể hợp lệ nếu nguồn dữ liệu rỗng. Protocol cần quy định rõ:

- partCount bằng 0.
- totalSizeBytes bằng 0.
- parts là danh sách rỗng.
- totalSha256 là SHA-256 của luồng byte rỗng.

Hoặc protocol có thể yêu cầu một part rỗng. Hai cách đều có thể dùng, nhưng writer và reader phải thống nhất. Không để validator tự suy ra cách biểu diễn backup rỗng từ việc thư mục không có file.

## 15. Phát hiện part bị truncate hoặc tăng kích thước

Nếu manifest khai báo part có 4 MiB:

- File chỉ còn 3 MiB: thiếu bytes hoặc bị truncate.
- File có 5 MiB: có bytes thừa, có thể là append ngoài protocol.
- File vẫn 4 MiB nhưng nội dung đổi: checksum không khớp.
- File 4 MiB và checksum khớp nhưng index sai: inventory/order validation phát hiện.

Kích thước khớp là điều kiện cần, không đủ. Hai file có cùng kích thước vẫn có thể chứa nội dung khác.

## 16. Phát hiện file part bị thiếu hoặc thừa

Manifest là danh sách mong đợi. Với mỗi entry, validator phải kiểm tra file tồn tại và đúng loại. Nếu thiếu một entry, backup không COMPLETE.

File thừa trong thư mục có thể là:

- Log của lần backup.
- File tạm do crash.
- File từ một backup cũ.
- Part không được manifest tham chiếu.
- File bị chép nhầm.

Không tự động thêm file thừa vào backup chỉ vì tên của nó giống pattern. Ghi nhận chúng như unexpected artifacts; cách ly hoặc cleanup theo policy sau khi xác minh ownership.

Nếu protocol quy định thư mục backup chỉ được chứa manifest và các part đã liệt kê, validator có thể từ chối mọi file thừa. Nếu cho phép metadata phụ, manifest cần khai báo namespace/loại file được phép.

## 17. Phân biệt backup đang tạo và backup hoàn tất

Không ghi manifest COMPLETE ngay khi mới tạo thư mục:

~~~text
PREPARING
  |
  +--> write part 0
  +--> force part 0
  +--> verify part 0
  +--> write part 1
  +--> force part 1
  +--> verify part 1
  |
  v
VERIFY_ALL_PARTS
  |
  v
WRITE_COMPLETE_MANIFEST
  |
  v
PUBLISH_BACKUP
  |
  v
COMPLETE
~~~

Backup chỉ được xem là COMPLETE sau khi:

1. Đủ part theo inventory.
2. Mỗi part đã được force theo durability policy.
3. Kích thước và checksum từng part hợp lệ.
4. Tổng size và whole checksum hợp lệ.
5. Manifest cuối đã được ghi và force.
6. Backup catalog hoặc pointer công bố backup đã hoàn tất.

Nếu process crash trước bước cuối, backup vẫn ở staging/PREPARING và không được đưa vào danh sách restore thông thường.

## 18. Công bố manifest cuối cùng

Một quy trình phổ biến:

1. Ghi các part vào thư mục staging riêng.
2. Force và xác minh từng part.
3. Serialize manifest COMPLETE vào file manifest tạm.
4. Force file manifest tạm.
5. Công bố manifest cuối trong staging bằng atomic move theo semantics đã kiểm thử.
6. Force directory metadata nếu nền tảng cung cấp cơ chế cần thiết.
7. Công bố thư mục hoặc backup pointer trong catalog theo protocol atomic đã kiểm thử.
8. Cập nhật catalog backup để trạng thái COMPLETE trở thành commit point.

Nếu dùng atomic move cho cả thư mục, phải xác minh filesystem/provider hỗ trợ semantics cần thiết. Nếu không, dùng backup catalog pointer làm commit point và giữ trạng thái PREPARING cho tới khi pointer được công bố.

Không dựa vào tên thư mục backup để kết luận hoàn tất. Manifest và catalog phải chứng minh trạng thái.

## 19. Kiểm tra manifest cũng cần checksum

Nếu part checksums đúng nhưng manifest bị sửa, validator có thể kiểm tra nhầm tập file hoặc thứ tự sai. Vì vậy, manifest cũng cần integrity protection:

- Canonical serialization để tính digest ổn định.
- SHA-256 của manifest được lưu trong backup catalog hoặc pointer có bảo vệ.
- HMAC nếu writer/reader dùng chung secret.
- Digital signature nếu cần xác minh nguồn backup độc lập.
- Version và giới hạn kích thước manifest.

Không lưu expected manifest digest trong cùng một file mà không có anchor bên ngoài rồi coi nó là bằng chứng xác thực. Kẻ sửa được cả hai vẫn có thể tạo bộ checksum nhất quán giả.

## 20. SHA-256 trong Java

Java cung cấp MessageDigest:

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static MessageDigest newSha256() {
    try {
        return MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException e) {
        throw new IllegalStateException(
                "Môi trường Java không hỗ trợ SHA-256", e);
    }
}
~~~

MessageDigest được cập nhật theo từng chunk. Không cần nạp toàn bộ file vào byte array. Mỗi part phải có digest instance riêng; whole digest có một instance khác được cập nhật theo thứ tự part.

Không chia sẻ một MessageDigest mutable giữa nhiều thread. Nếu kiểm tra song song, mỗi worker dùng digest riêng; kết quả whole-stream vẫn phải được tính theo thứ tự logic hoặc bằng một cấu trúc Merkle được format định nghĩa rõ.

## 21. Kiểm tra song song mà vẫn đúng thứ tự

Các part độc lập có thể được hash song song:

1. Đọc manifest và xác minh index/offset/filename duy nhất.
2. Gửi từng part tới worker riêng để kiểm tra size và per-part digest.
3. Thu kết quả theo index, không theo thứ tự worker hoàn tất.
4. Chỉ khi mọi part pass mới tính hoặc xác minh whole-stream digest theo thứ tự.
5. Giới hạn số worker và tổng byte I/O đồng thời.

Không cập nhật một MessageDigest toàn luồng từ nhiều thread theo thứ tự hoàn tất; thứ tự đó không ổn định. Nếu cần parallel whole-file verification, dùng Merkle tree hoặc digest tree có format và thuật toán được định nghĩa từ đầu.

## 22. Merkle tree cho backup rất lớn

Với backup có hàng nghìn part, có thể dùng Merkle tree:

~~~text
          root hash
          /      \
       H01        H23
      /  \       /  \
    H0   H1     H2   H3
    |    |      |    |
   P0   P1     P2   P3
~~~

Mỗi leaf hash đại diện part; node cha là hash của hai node con theo encoding đã định. Root hash đại diện inventory theo thứ tự.

Merkle tree cho phép xác minh một part cùng proof mà không phải đọc toàn bộ backup. Tuy nhiên:

- Phải định nghĩa cách mã hóa leaf/node để tránh nhập nhằng.
- Phải gắn index và size vào leaf hash nếu cần bảo vệ vị trí và kích thước.
- Phải bảo vệ root hash bằng manifest signature/HMAC hoặc catalog tin cậy.
- Không trộn Merkle root với SHA-256 của luồng nối part; chúng là hai phép tính khác nhau.

Nếu không cần xác minh từng phần độc lập từ xa, per-part SHA-256 cộng whole-stream SHA-256 thường đơn giản hơn.

## 23. So sánh backup với nguồn

Backup checksum chỉ chứng minh bytes khớp với digest được ghi. Để chứng minh backup phản ánh đúng nguồn tại thời điểm snapshot, cần so sánh với metadata được tạo từ cùng snapshot:

- Source generation ID.
- Source manifest digest.
- Source file/segment sizes.
- Source checksums.
- Snapshot watermark hoặc sequence range.
- Backup ID và thời điểm bắt đầu/kết thúc.

Không đọc source đang thay đổi trong lúc backup mà không pin snapshot. Nếu source đổi giữa khi tính checksum và khi copy, backup có thể chứa một tổ hợp bytes không thuộc generation nhất quán nào.

## 24. Đọc backup trong khi upload hoặc copy

Một quy trình copy part:

1. Pin source generation.
2. Đọc source part theo snapshot cố định.
3. Ghi destination staging part.
4. Tính digest từ bytes thực đọc/ghi.
5. Force destination part.
6. Đọc lại destination và xác minh digest nếu policy yêu cầu read-after-write verification.
7. Ghi part metadata vào manifest staging.
8. Chỉ sau khi mọi part hoàn tất mới công bố backup.

Nếu upload từ nhiều worker, mỗi worker cần part index cố định và kết quả phải được gom theo index. Không đánh dấu COMPLETE khi chỉ dựa trên số worker báo thành công; phải kiểm tra inventory và digest.

## 25. Phục hồi khi một part bị lỗi

Nếu một part không khớp:

- Không restore từ backup đó như thể hợp lệ.
- Ghi backup ID, part index, expected size/hash và actual size/hash.
- Kiểm tra có thể truyền lại part từ source snapshot hoặc replica đáng tin hay không.
- Nếu sửa, tạo bản backup mới hoặc generation mới có audit; không sửa âm thầm backup đã công bố.
- Sau khi thay part, tính lại whole-stream digest và manifest integrity.

Nếu nguồn đã mất, có thể thử một bản backup/replica khác có cùng source generation và checksum được xác minh. Không ghép các part từ các backup khác nhau chỉ vì tên và index trùng; phải xác minh source generation, backup lineage và manifest.

## 26. Restore chỉ sau khi verification pass

Quy trình restore:

1. Đọc manifest và xác minh chữ ký/digest của manifest.
2. Xác minh state COMPLETE và format version được hỗ trợ.
3. Kiểm tra part count, index, filename, offset và size.
4. Tính per-part checksum.
5. Tính whole-stream checksum hoặc Merkle root theo format.
6. Kiểm tra encryption key và codec cần thiết.
7. Restore vào root staging riêng.
8. Xác minh dữ liệu sau giải nén/giải mã và các invariant nghiệp vụ.
9. Chạy recovery/index rebuild nếu protocol yêu cầu.
10. Công bố root đã restore theo commit protocol.

Không giải nén trực tiếp đè lên storage hiện hành khi chưa xác minh backup. Nếu restore thất bại ở part cuối, root staging phải được giữ/cách ly để xử lý và CURRENT hiện hành vẫn nguyên vẹn.

## 27. Kiểm tra dữ liệu sau giải mã hoặc giải nén

Checksum có thể được tính ở nhiều tầng:

~~~text
source logical data
       |
       v
serialize / archive
       |
       v
compress
       |
       v
encrypt
       |
       v
split into parts
       |
       v
stored backup bytes
~~~

Nếu per-part SHA-256 được tính trên stored backup bytes, validator phải kiểm tra trước giải mã. Sau đó, giải mã/giải nén và kiểm tra checksum logical data hoặc source manifest nếu có.

Các tầng bảo vệ khác nhau:

- Stored checksum: phát hiện hỏng khi lưu/truyền.
- Authentication tag: xác minh ciphertext và tính xác thực nếu dùng AEAD.
- Logical checksum: xác minh dữ liệu sau giải mã/giải nén.
- Semantic validation: xác minh schema, sequence, count và quan hệ nghiệp vụ.

Không dùng checksum của ciphertext để kết luận plaintext đúng nếu key hoặc codec không đúng.

## 28. Xử lý file thừa và orphan staging

Sau crash có thể còn:

- Part đã ghi nhưng chưa có manifest COMPLETE.
- Manifest PREPARING.
- File tạm khi copy.
- Part ngoài inventory.
- Manifest cuối chưa được catalog công bố.

Không xóa ngay dựa trên tuổi file. Dùng backup ID, transaction state, owner lease và catalog để xác định job còn chạy hay đã abort. Orphan staging chỉ được cleanup sau khi job được xác nhận terminal và không có restore/replication nào tham chiếu.

File thừa trong backup COMPLETE có thể là dấu hiệu can thiệp hoặc lỗi vận hành. Ghi nhận và cách ly theo policy; không tự thêm chúng vào inventory.

## 29. Giới hạn kích thước và chống input bất thường

Manifest là dữ liệu đầu vào, cần giới hạn:

- Maximum manifest bytes.
- Maximum partCount.
- Maximum part size.
- Maximum total size.
- Maximum filename length.
- Chỉ cho phép filename tương đối thuộc thư mục backup.
- Index trong phạm vi hợp lệ.
- Offset/size không âm và không overflow.
- Digest đúng độ dài và encoding.

Không cấp phát array theo sizeBytes của manifest. Dùng stream với buffer cố định. Nếu manifest khai báo hàng tỷ part hoặc size gần Long.MAX_VALUE, từ chối trước khi scan.

## 30. Quan sát và báo cáo kết quả verify

Một báo cáo verify nên ghi:

| Trường | Ví dụ |
|---|---|
| backupId | backup-2026-12-09-001 |
| sourceGeneration | gen-120 |
| expectedPartCount | 4 |
| verifiedPartCount | 4 |
| expectedTotalBytes | 10485760 |
| actualTotalBytes | 10485760 |
| perPartFailures | 0 |
| missingParts | 0 |
| duplicateIndexes | 0 |
| offsetGaps | 0 |
| offsetOverlaps | 0 |
| wholeChecksum | PASS |
| manifestIntegrity | PASS |
| result | VERIFIED |

Metric hữu ích:

- backup_verify_duration.
- backup_parts_expected.
- backup_parts_verified.
- backup_part_size_mismatch.
- backup_part_checksum_failure.
- backup_missing_parts.
- backup_duplicate_parts.
- backup_order_failure.
- backup_total_size_mismatch.
- backup_whole_checksum_failure.
- backup_manifest_auth_failure.

Không ghi toàn bộ nội dung backup vào log. Digest và backup ID thường đủ để điều tra.

## 31. Kiểm thử backup verification

Test nên bao gồm:

- Backup có một part và checksum hợp lệ.
- Backup có nhiều part đúng thứ tự.
- Thiếu part ở đầu, giữa và cuối.
- Part index bị lặp.
- Part index bị nhảy.
- Danh sách manifest bị đảo thứ tự.
- Filename bị lặp.
- Filename có path traversal hoặc absolute path.
- Part bị truncate.
- Part có bytes thừa.
- Kích thước đúng nhưng nội dung sai.
- Checksum part sai.
- Checksum toàn luồng sai dù checksum từng part đúng do thứ tự sai.
- Offset gap và overlap.
- Total size overflow.
- Manifest partCount không khớp danh sách.
- Manifest bị sửa nhưng part không đổi.
- Backup state chưa COMPLETE.
- Backup rỗng theo protocol.
- Backup có file thừa ngoài inventory.
- Crash giữa ghi part và ghi manifest.
- Crash sau manifest nhưng trước catalog publish.
- Restore từ backup đã verify vào root staging.
- Restore thất bại không làm thay đổi CURRENT.

Test phải kiểm tra cả kết quả phân loại và hành vi hệ thống: backup lỗi không được đánh dấu VERIFIED/COMPLETE, restore không được công bố partial data và backup hợp lệ vẫn restore được sau khi process restart.

## 32. Những sai lầm thường gặp

- **Chỉ đếm file trong thư mục:** có thể tính cả file tạm và bỏ sót part bị đổi tên. Dùng manifest inventory.
- **Chỉ kiểm tra tổng dung lượng:** một part thiếu và một part thừa có thể bù kích thước. Kiểm tra từng part.
- **Chỉ kiểm tra per-part checksum:** không chứng minh thứ tự ghép đúng. Kiểm tra whole-stream digest.
- **Dùng thứ tự liệt kê thư mục:** filesystem không cam kết thứ tự. Dùng numeric index.
- **Chỉ dùng tên file:** tên part không chứng minh nội dung. Kiểm tra size và digest.
- **Tính checksum của checksum:** không tương đương checksum của luồng bytes. Định nghĩa rõ Merkle nếu muốn digest tree.
- **Đánh dấu COMPLETE quá sớm:** crash có thể để lại backup thiếu part. Công bố manifest cuối cùng sau verify.
- **Tin manifest không được bảo vệ:** attacker có thể sửa cả inventory và digest. Bảo vệ manifest bằng HMAC/chữ ký hoặc catalog tin cậy.
- **Nạp toàn bộ backup vào heap:** có thể gây OutOfMemoryError. Hash theo stream.
- **Restore trực tiếp vào root hiện hành:** lỗi giữa chừng có thể làm hỏng dữ liệu đang phục vụ. Restore vào staging rồi publish.
- **Ghép part từ nhiều backup tùy tiện:** có thể tạo luồng không thuộc snapshot nào. Kiểm tra source generation và lineage.

## 33. Quy trình vận hành đề xuất

Trước khi công bố một backup:

1. Pin source generation và ghi nhận source manifest digest.
2. Chia dữ liệu thành part theo kích thước mục tiêu.
3. Gán index, offset và tên duy nhất cho mỗi part.
4. Ghi part vào staging và force theo durability policy.
5. Tính kích thước và SHA-256 từng part từ bytes thực tế.
6. Kiểm tra index liên tục, filename duy nhất và offset không gap/overlap.
7. Tính total size bằng phép cộng có kiểm tra overflow.
8. Tính whole-stream digest theo thứ tự index.
9. Tạo manifest PREPARING, sau đó hoàn thiện thành COMPLETE theo protocol.
10. Bảo vệ digest/chữ ký của manifest.
11. Công bố backup qua catalog/pointer.
12. Chỉ sau commit mới giải phóng source pin.
13. Chạy verification độc lập trước khi cho phép restore.
14. Diễn tập restore định kỳ vào root staging riêng.

Khi restore:

1. Xác minh manifest và backup state.
2. Kiểm tra số part, index, offset và filename.
3. Kiểm tra size và checksum từng part.
4. Kiểm tra total size và whole-stream digest.
5. Giải mã/giải nén và xác minh logical data.
6. Restore vào root riêng, chạy recovery và integrity checks.
7. Công bố root mới sau khi toàn bộ xác minh đạt.

## Kết luận

Kiểm tra backup cần kết hợp inventory, kích thước và checksum. Manifest xác định số part, index, offset, tên và size kỳ vọng; validator phát hiện part thiếu, lặp, sai thứ tự, gap, overlap hoặc bị truncate. SHA-256 từng part giúp xác định phần lỗi, còn whole-stream digest xác minh bytes sau khi ghép theo đúng thứ tự. Manifest cũng phải được bảo vệ và chỉ công bố COMPLETE sau khi mọi part đã được ghi, force và xác minh. Restore phải xác minh backup trước, giải mã/giải nén và kiểm tra dữ liệu trong root staging, rồi mới công bố. Nếu bất kỳ phần nào không thể xác minh, không đánh dấu backup hợp lệ và không restore đè lên dữ liệu hiện hành.
