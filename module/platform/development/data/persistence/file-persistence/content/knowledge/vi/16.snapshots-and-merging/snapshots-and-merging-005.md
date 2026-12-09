# Kiểm tra bản chụp trước khi thay thế bản đang sử dụng

Snapshot là một bản chụp nhất quán của dữ liệu tại một generation xác định. Nó có thể gồm nhiều segment, index, manifest, metadata schema và các tệp phụ trợ. Trước khi thay snapshot đang được sử dụng, ứng dụng phải chứng minh rằng bản mới đầy đủ, có thể đọc được, không chứa tham chiếu sai và tương thích với phiên bản chương trình sẽ mở nó.

Việc một thư mục snapshot tồn tại hoặc một vài tệp có checksum hợp lệ chưa đủ để kết luận snapshot dùng được. Một snapshot có thể thiếu segment, index có thể trỏ ra ngoài tệp, hai tệp có thể thuộc hai generation khác nhau, hoặc dữ liệu hợp lệ về mặt cấu trúc nhưng vi phạm ràng buộc nghiệp vụ. Nếu publish bản như vậy thành active, ứng dụng có thể mất khả năng khởi động hoặc trả về dữ liệu không nhất quán.

Bài này trình bày cách tạo snapshot nhất quán, kiểm tra manifest và từng tệp, xác minh record/index, kiểm tra quy tắc nghiệp vụ và tương thích schema, sau đó publish bằng một active pointer có kiểm soát generation. Quy tắc cốt lõi là chỉ thay đổi điểm active sau khi snapshot đã được xác minh toàn bộ và vẫn dựa trên đúng generation nền.

Các ví dụ dùng record và HexFormat, yêu cầu Java 17 trở lên. CRC32C có từ Java 9.

## 1. Snapshot là một bộ dữ liệu có generation

Một snapshot nên được xem là một đơn vị bất biến, không phải một thư mục chứa các tệp rời rạc. Ví dụ:

~~~text
store/
  snapshots/
    snapshot-000041/
      manifest.json
      segments/
        segment-000101.dat
        segment-000102.dat
      index/
        records.idx
      metadata/
        schema.json
    snapshot-000042/
      manifest.json
      segments/
      index/
      metadata/
  current.manifest
  publish.lock
~~~

snapshot-000041 và snapshot-000042 là hai generation riêng. current.manifest xác định snapshot mà ứng dụng hiện sử dụng. publish.lock là lock file ổn định để các tiến trình phối hợp khi thay đổi active pointer.

Mỗi snapshot nên có:

- Snapshot ID duy nhất.
- Generation tăng đơn điệu trong phạm vi kho.
- Base generation mà snapshot được tạo hoặc merge dựa trên.
- Phiên bản schema và phiên bản định dạng record/index.
- Danh sách đầy đủ các tệp thuộc snapshot.
- Kích thước và checksum của từng tệp.
- Số lượng record hoặc thống kê cần thiết để kiểm tra completeness.
- Trạng thái hoàn tất được công bố sau khi mọi tệp đã được ghi và xác minh.

Snapshot đã publish phải bất biến. Nếu cần sửa dữ liệu, tạo generation mới. Sửa một segment ngay bên trong snapshot đang active làm mất ý nghĩa của checksum, manifest và reader snapshot isolation.

## 2. Manifest mô tả những gì cần được kiểm tra

Manifest là hợp đồng giữa snapshot writer, validator, reader và recovery. Ví dụ minh họa:

~~~json
{
  "formatVersion": 1,
  "snapshotId": "snap-000042",
  "generation": 42,
  "baseGeneration": 41,
  "schemaVersion": 3,
  "createdAt": "2026-12-09T02:15:00Z",
  "files": [
    {
      "path": "segments/segment-000101.dat",
      "size": 1048576,
      "sha256": "..."
    },
    {
      "path": "index/records.idx",
      "size": 81920,
      "sha256": "..."
    },
    {
      "path": "metadata/schema.json",
      "size": 512,
      "sha256": "..."
    }
  ],
  "recordCount": 25000,
  "complete": true
}
~~~

Manifest phải được serialize theo một định dạng có version và parser kiểm soát chặt chẽ. Nếu dùng JSON, cần quy định cách xử lý field bắt buộc, field không biết, số nguyên, Unicode và duplicate property. Không nên dùng parser cho phép duplicate key rồi âm thầm lấy giá trị cuối.

Manifest không nên tự chứa checksum của chính nó vì tạo ra vòng lặp. Có thể lưu checksum manifest trong active pointer, trong một file commit marker riêng hoặc trong metadata được ký. Nếu cần xác thực nguồn tạo snapshot, dùng HMAC/chữ ký số trên biểu diễn canonical; SHA-256 đơn thuần chỉ phát hiện khác biệt so với digest được tin cậy.

complete: true chỉ là một khai báo. Validator vẫn phải xác minh từng file và toàn bộ cấu trúc. Một marker hoàn tất có thể được ghi cuối cùng để recovery phân biệt staging dở dang với snapshot đã đóng, nhưng không thay thế việc kiểm tra nội dung.

## 3. Các lớp kiểm tra snapshot

Nên chia validation thành các lớp độc lập để lỗi được xác định rõ:

| Lớp | Câu hỏi cần trả lời | Ví dụ lỗi |
|---|---|---|
| Identity và format | Snapshot có đúng định dạng và ID hợp lệ? | Magic/version không hỗ trợ |
| Completeness | Có đủ mọi tệp bắt buộc? | Thiếu segment hoặc index |
| File integrity | Kích thước và checksum có khớp? | Tệp bị truncate hoặc đổi byte |
| Structural integrity | Record và index có cấu trúc hợp lệ? | Offset vượt EOF, CRC sai |
| Referential integrity | Mọi tham chiếu có đích hợp lệ? | Index trỏ tới segment không tồn tại |
| Semantic integrity | Dữ liệu có thỏa quy tắc nghiệp vụ? | Trùng ID duy nhất, tổng số dư không cân |
| Generation consistency | Các thành phần có thuộc cùng snapshot? | Manifest mới nhưng index generation cũ |
| Compatibility | Phiên bản ứng dụng có đọc được snapshot? | Schema version mới hơn reader hỗ trợ |
| Publish readiness | Snapshot có thể được kích hoạt an toàn? | Base generation đã thay đổi |

Không nên gộp mọi lỗi thành một kết quả boolean. Báo cáo validation cần chỉ rõ lớp, tệp, record/key liên quan, generation và nguyên nhân để vận hành có thể quyết định retry, rebuild hoặc quarantine.

## 4. Tạo snapshot từ một trạng thái nhất quán

Validator chỉ có thể xác nhận snapshot mà nó nhận được. Nếu snapshot được tạo bằng cách copy từng tệp đang thay đổi trong khi writer tiếp tục ghi, kết quả có thể trộn nhiều thời điểm:

1. Copy segment A ở generation 20.
2. Writer commit generation 21.
3. Copy index mới ở generation 21.
4. Snapshot chứa segment A cũ nhưng index mới trỏ tới record chưa có trong bản copy.

Để tránh điều đó, snapshot cần được tạo từ một điểm nhất quán. Các lựa chọn thường dùng:

- Giữ exclusive lock trong lúc chốt generation và tạo bản sao, nếu thời gian copy chấp nhận được.
- Dùng immutable segments và chụp manifest/index generation đã commit; segment không đổi sau khi seal.
- Dùng filesystem snapshot hoặc volume snapshot có semantics nhất quán đã được xác minh.
- Checkpoint journal/WAL rồi tạo snapshot từ checkpoint generation, giữ lại log cần thiết cho phần thay đổi sau checkpoint.
- Dùng copy-on-write hoặc versioned files để reader và snapshot cùng tham chiếu các đối tượng bất biến.

Files.copy từng tệp không tự tạo một snapshot nguyên tử của cả thư mục. Nếu các tệp có quan hệ với nhau, phải có giao thức đảm bảo chúng thuộc cùng generation.

## 5. Pipeline validate trước khi publish

Một pipeline dễ kiểm tra có thể gồm:

~~~mermaid
flowchart TD
    A[Nhận snapshot staging] --> B[Đóng writer và tạo manifest]
    B --> C[Kiểm tra identity, schema và completeness]
    C --> D[Kiểm tra size và checksum từng file]
    D --> E[Parse record, index và reference]
    E --> F[Kiểm tra quy tắc nghiệp vụ]
    F --> G[Kiểm tra tương thích reader]
    G --> H{Tất cả kiểm tra PASS?}
    H -- Không --> I[Giữ active cũ, quarantine staging]
    H -- Có --> J[Seal snapshot bất biến]
    J --> K[Lấy publish lock và kiểm tra base generation]
    K --> L[Thay active pointer nguyên tử]
    L --> M[Đọc lại active pointer và xác minh]
~~~

Các bước trước publish có thể chạy lâu mà không chặn reader đang dùng snapshot active. Chỉ đoạn kiểm tra base generation và thay active pointer cần được bảo vệ bằng publish lock.

## 6. Xác minh danh sách file và đường dẫn

Manifest thường chứa đường dẫn tương đối. Validator phải từ chối đường dẫn tuyệt đối, thành phần .., symbolic link ngoài dự kiến và loại file không được phép. Không ghép đường dẫn tùy ý rồi mở ngay.

Một số nguyên tắc:

- Root snapshot phải là thư mục staging đã được ứng dụng kiểm soát.
- Mỗi entry phải có đường dẫn tương đối, không rỗng và không chứa traversal.
- Không chấp nhận symbolic link nếu định dạng snapshot không yêu cầu chúng.
- Chỉ chấp nhận regular file cho các artifact được manifest khai báo.
- Kiểm tra mọi file bắt buộc có trong manifest và không có file ngoài danh sách nếu policy yêu cầu snapshot đóng kín.
- Không cho phép hai entry trỏ cùng một file sau normalize.
- Giới hạn số lượng file, tổng byte và độ dài path để tránh tài nguyên cạn kiệt.

Ví dụ kiểm tra đường dẫn tương đối và symlink:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path resolveSnapshotFile(Path snapshotRoot, String relativeName)
        throws IOException {
    if (relativeName == null || relativeName.isBlank()
            || relativeName.indexOf('\\') >= 0
            || relativeName.indexOf(':') >= 0) {
        throw new IOException("Snapshot path is not in canonical portable form");
    }
    Path relative = Path.of(relativeName);
    if (relative.isAbsolute()) {
        throw new IOException("Snapshot path must be relative");
    }
    for (Path part : relative) {
        if (part.toString().equals("..")) {
            throw new IOException("Parent traversal is not allowed");
        }
    }

    Path root = snapshotRoot.toRealPath();
    Path candidate = root.resolve(relative).normalize();
    if (!candidate.startsWith(root)) {
        throw new IOException("Snapshot path escaped its root");
    }

    Path current = root;
    for (Path part : root.relativize(candidate)) {
        current = current.resolve(part);
        if (Files.isSymbolicLink(current)) {
            throw new IOException("Symbolic links are not allowed in snapshots");
        }
    }
    if (!Files.isRegularFile(candidate, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Snapshot artifact is not a regular file");
    }
    return candidate;
}
~~~

Kiểm tra đường dẫn không loại bỏ hoàn toàn race condition nếu một tác nhân khác có quyền sửa staging directory đồng thời. Snapshot staging cần thuộc quyền của service, không cho writer khác sửa sau khi seal; với môi trường có đối thủ cùng quyền, cần cơ chế mở file an toàn theo nền tảng và kiểm soát quyền ở filesystem.

Để manifest portable giữa các hệ điều hành, nên quy định path entry dùng dấu / làm separator. Validator nên từ chối dấu backslash và các dạng path có drive/UNC prefix ngay cả khi đang chạy trên POSIX, sau đó mới chuyển path tương đối sang Path. Điều này tránh một manifest được chấp nhận trên Linux nhưng mang ý nghĩa khác khi được kiểm tra trên Windows.

## 7. Kiểm tra kích thước và checksum theo luồng

Không đọc toàn bộ tệp lớn vào RAM chỉ để tính checksum. Dùng stream theo buffer cố định, so sánh cả kích thước và digest với manifest:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

record FileDigest(long size, String sha256) {}

static FileDigest digestFile(Path file) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException impossible) {
        throw new IllegalStateException("SHA-256 is unavailable", impossible);
    }

    long total = 0;
    byte[] buffer = new byte[64 * 1024];
    try (InputStream input = Files.newInputStream(file)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
            total = Math.addExact(total, count);
        }
    } catch (ArithmeticException overflow) {
        throw new IOException("File size overflow", overflow);
    }
    return new FileDigest(total, HexFormat.of().formatHex(digest.digest()));
}

static void verifyFile(
        Path file,
        long expectedSize,
        String expectedSha256) throws IOException {
    FileDigest actual = digestFile(file);
    if (actual.size() != expectedSize) {
        throw new IOException("Snapshot file size mismatch: " + file);
    }
    if (!actual.sha256().equalsIgnoreCase(expectedSha256)) {
        throw new IOException("Snapshot checksum mismatch: " + file);
    }
}
~~~

SHA-256 phát hiện file khác với digest đã ghi trong manifest. Nếu cả file lẫn manifest đều có thể bị sửa bởi cùng một tác nhân, digest không chứng minh nguồn gốc hoặc tính xác thực. Với yêu cầu chống giả mạo, cần ký manifest hoặc bảo vệ khóa HMAC bằng một miền tin cậy riêng.

## 8. Kiểm tra record và segment

Checksum toàn tệp chỉ cho biết byte có khớp manifest. Validator vẫn cần parse từng segment theo định dạng record:

- Magic và format version đúng.
- Header đầy đủ, length hợp lệ và không vượt giới hạn.
- Key và payload decode theo charset/codec quy định.
- Checksum của từng record hợp lệ.
- Record không bị chồng lấn hoặc tạo khoảng trống trái với format.
- Sequence/transaction marker hợp lệ và không bị lùi ngoài quy tắc.
- EOF nằm đúng ranh giới record hoặc tail dang dở được xử lý theo protocol.
- Record ID và business key đáp ứng uniqueness.

Nếu segment có thể chứa tail chưa commit, snapshot hoàn chỉnh không nên mang theo tail mơ hồ. Writer cần truncate phần chưa commit hoặc ghi metadata commit rõ ràng trước khi snapshot được seal.

Với dữ liệu lớn, validator có thể scan tuần tự từng segment và giữ trạng thái tổng hợp nhỏ thay vì giữ toàn bộ record trong RAM. Có thể chia thành các batch, nhưng mỗi batch phải thuộc cùng generation snapshot.

## 9. Kiểm tra index và tham chiếu chéo

Index thường trỏ tới segment ID, offset và record length. Mỗi entry cần được xác minh:

1. Segment ID tồn tại trong manifest.
2. Offset và length không âm, length lớn hơn 0.
3. Phép cộng offset + length không overflow.
4. End offset không vượt file size của segment.
5. Record header tại offset hợp lệ.
6. Key trong record khớp key của index.
7. Record generation/version tương ứng với entry.
8. Không có duplicate key hoặc duplicate vị trí ngoài quy tắc.

Ngoài kiểm tra từng entry, cần kiểm tra quan hệ giữa các tệp: index generation có khớp manifest không, mọi record hiện hành có được index tham chiếu không, tombstone có ngăn record cũ sống lại không, và mọi reference tới segment đã seal đều tồn tại.

Một snapshot có thể có checksum đúng cho tất cả file nhưng index vẫn trỏ tới offset sai do bug ở writer. Vì vậy, file integrity và referential integrity là hai lớp khác nhau.

## 10. Kiểm tra quy tắc nghiệp vụ

Snapshot hợp lệ về cấu trúc chưa chắc hợp lệ về nghiệp vụ. Validator cần chạy các invariant mà ứng dụng phụ thuộc:

| Nhóm dữ liệu | Ví dụ invariant |
|---|---|
| Định danh | Mỗi business key duy nhất trong một namespace |
| Quan hệ | Mọi foreign reference trỏ tới entity tồn tại hoặc tombstone được chấp nhận |
| Số liệu | Tổng debit bằng tổng credit; tổng chi tiết khớp header |
| Trạng thái | Không có trạng thái chuyển tiếp bị cấm |
| Thứ tự | Sequence không lùi; version mới hơn base theo quy tắc |
| Phân vùng | Mỗi record nằm trong shard tương ứng với canonical key |
| Quyền sở hữu | Mọi record thuộc tenant hoặc namespace hợp lệ |
| Tombstone | Record đã xóa không được khôi phục từ segment cũ |

Các kiểm tra phải dùng cùng quy tắc canonicalization, rounding, timezone và null semantics với ứng dụng. Nếu validator diễn giải dữ liệu khác reader, nó có thể chấp nhận snapshot mà chương trình thực tế không thể sử dụng.

Với invariant tốn kém, có thể chia thành kiểm tra bắt buộc trước publish và kiểm tra sâu định kỳ. Tuy nhiên, không trì hoãn invariant cốt lõi mà nếu vi phạm sẽ làm reader trả sai dữ liệu.

## 11. Kiểm tra schema và tương thích reader

Manifest cần nêu schema version và format version riêng. Schema mô tả cấu trúc logic; format version mô tả cách byte được encode. Hai version này không nhất thiết tăng cùng nhau.

Trước khi publish, kiểm tra:

- Reader hiện tại có hỗ trợ schema version không?
- Có record type hoặc field bắt buộc mà reader không hiểu không?
- Migration đã chạy trên bản sao staging chưa?
- Có thể đọc dữ liệu bằng phiên bản ứng dụng sẽ được deploy không?
- Có downgrade path nếu deploy bị rollback không?
- Các field mới có default an toàn và không đổi semantics cũ không?

Nếu cần migration, thực hiện trên snapshot staging hoặc tạo snapshot generation mới. Không chạy migration trực tiếp trên active snapshot trước khi validation hoàn tất.

Không tự động chấp nhận schema version cao hơn chỉ vì parser bỏ qua field không biết. Một field mới có thể thay đổi semantics quan trọng dù reader cũ vẫn parse được phần còn lại.

## 12. Snapshot tạo từ merge: kiểm tra base generation và conflict

Khi snapshot được tạo bằng cách hợp nhất thay đổi từ nhiều nguồn, cần ghi base generation và nguồn của từng thay đổi. Ví dụ snapshot 42 được tạo từ active generation 40 và một batch thay đổi:

~~~text
active generation: 40
incoming changes: source-A / batch-918
candidate snapshot: 42
baseGeneration: 40
~~~

Validator cần xác minh:

- Candidate thực sự được xây dựng từ base generation đã khai báo.
- Mỗi thay đổi có source ID, sequence hoặc transaction ID để chống áp dụng lặp.
- Hai thay đổi cùng sửa một entity được xử lý theo conflict policy rõ ràng.
- Không có sequence trùng với payload khác.
- Delete/update conflict tuân theo quy tắc tombstone.
- Merge deterministic: cùng input và cùng policy tạo cùng kết quả logic.
- Số lượng record thêm, sửa, xóa khớp thống kê merge.

Nếu active đã chuyển từ generation 40 lên 41 trong lúc candidate được tạo, candidate dựa trên 40 có thể không còn hợp lệ để publish. Có thể merge lại trên base 41 hoặc thực hiện rebase có kiểm tra conflict. Không được chỉ đổi baseGeneration trong manifest để làm candidate có vẻ mới hơn.

## 13. Phân loại conflict khi hợp nhất

Không nên dùng một quy tắc last-writer-wins cho mọi loại dữ liệu. Một số conflict phổ biến:

| Conflict | Cách xử lý cần xác định |
|---|---|
| Hai nguồn cập nhật cùng field | Version check, merge function hoặc yêu cầu giải quyết thủ công |
| Một nguồn xóa, nguồn kia cập nhật | Tombstone precedence hoặc policy khôi phục rõ ràng |
| Hai nguồn tạo cùng business key | So sánh identity và payload; từ chối nếu không phải cùng thao tác idempotent |
| Cùng transaction được gửi lại | Dùng transaction ID để bỏ qua duplicate |
| Sequence bị thiếu hoặc đảo thứ tự | Buffer/replay theo quy tắc hoặc từ chối batch |
| Reference được tạo trước entity đích | Sắp thứ tự merge hoặc kiểm tra tham chiếu ở cuối |
| Schema khác nhau giữa nguồn | Chuyển đổi về schema chuẩn trước khi merge |

Validation phải chạy sau khi merge hoàn tất, vì một tập thay đổi riêng lẻ hợp lệ có thể tạo ra trạng thái tổng hợp không hợp lệ. Ví dụ mỗi nguồn đều thêm một bản ghi hợp lệ nhưng cả hai cùng tạo một unique key.

## 14. Không thay active chỉ vì candidate đã được tạo

Candidate snapshot và active snapshot có vòng đời riêng:

- **Staging:** đang ghi; có thể thiếu file hoặc chứa record chưa hoàn chỉnh.
- **Sealed:** writer đã đóng; manifest và file inventory đã cố định.
- **Validated:** tất cả validation bắt buộc đã PASS cho một base generation cụ thể.
- **Published:** active pointer đã chuyển tới snapshot.
- **Retired:** không còn active nhưng có thể còn reader/backup tham chiếu.
- **Reclaimable:** hết lease/retention và có thể xóa an toàn.

Trạng thái nên được lưu trong manifest/metadata hoặc state machine có thể phục hồi. Không suy ra trạng thái chỉ từ tên thư mục.

## 15. Recheck base generation ngay trước publish

Validation có thể mất vài phút. Trong thời gian đó, một writer khác có thể đã publish generation mới. Do vậy, sau khi lấy publish lock, phải đọc lại active pointer và so sánh generation hiện hành với baseGeneration của candidate.

Quy trình:

1. Validate candidate hoàn toàn bên ngoài publish lock.
2. Seal candidate và ngăn mọi writer sửa nó.
3. Lấy JVM lock và process-level lock trên lock file ổn định.
4. Đọc lại active pointer.
5. Kiểm tra active generation vẫn bằng candidate base generation.
6. Nếu khác, dừng publish và yêu cầu rebase/revalidate.
7. Nếu khớp, ghi active pointer tạm, force nội dung, rồi atomic move.
8. Đồng bộ directory metadata theo cơ chế nền tảng nếu yêu cầu durability sau mất điện bao gồm tên pointer.
9. Đọc lại pointer và xác minh snapshot ID/generation.
10. Nhả lock.

Không giữ publish lock trong suốt quá trình scan checksum và parse toàn bộ snapshot nếu không cần thiết. Việc đó làm reader/writer khác chờ lâu. Candidate bất biến cho phép validate trước; lock chỉ bảo vệ quyết định chuyển active.

## 16. Ví dụ publish active pointer

Ví dụ dưới đây minh họa bước publish sau khi candidate đã được validate và seal. DirectorySync là adapter nền tảng; Java NIO không cung cấp cách đồng bộ thư mục portable cho mọi provider.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.nio.charset.StandardCharsets;

@FunctionalInterface
interface DirectorySync {
    void sync(Path directory) throws IOException;
}

record ActivePointer(
        String snapshotDirectory,
        long generation,
        String manifestSha256) {}

static void publishPointer(
        Path storeRoot,
        Path pointerTemp,
        Path activePointer,
        ActivePointer next,
        long expectedBaseGeneration,
        long actualActiveGeneration,
        DirectorySync directorySync) throws IOException {
    if (actualActiveGeneration != expectedBaseGeneration) {
        throw new IOException("Active generation changed; candidate must be rebased");
    }
    if (next.generation() <= expectedBaseGeneration) {
        throw new IOException("New generation must be greater than its base");
    }

    // PointerCodec phải serialize deterministic và escape/validate field.
    byte[] bytes = PointerCodec.encode(next).getBytes(StandardCharsets.UTF_8);
    try (FileChannel channel = FileChannel.open(
            pointerTemp,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count == 0) {
                throw new IOException("Pointer write made no progress");
            }
        }
        channel.force(true);
    }

    Files.move(
        pointerTemp,
        activePointer,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);

    // Adapter phải được triển khai và kiểm thử theo OS/filesystem thực tế.
    directorySync.sync(storeRoot);
}
~~~

Đoạn code giả định caller đã giữ publish lock xuyên suốt từ lúc đọc actualActiveGeneration đến khi hoàn tất directory sync. pointerTemp và activePointer phải nằm trong cùng thư mục để hỗ trợ atomic move. PointerCodec cần kiểm tra tên snapshot là ID hợp lệ, không chấp nhận đường dẫn tùy ý.

Lưu ý về Java NIO: khi chỉ định ATOMIC_MOVE, các tùy chọn move khác như REPLACE_EXISTING bị bỏ qua theo contract API. Nếu activePointer đã tồn tại, việc provider thay thế target hay báo lỗi là implementation-specific. Adapter phải kiểm thử chính xác hành vi này trên filesystem triển khai; nếu provider không hỗ trợ atomic replacement, cần một protocol pointer khác đã được kiểm chứng thay vì giả định REPLACE_EXISTING luôn có hiệu lực.

Nếu provider không hỗ trợ ATOMIC_MOVE, không âm thầm fallback sang copy rồi delete mà vẫn báo publish nguyên tử. Nếu move đã thành công nhưng directory sync thất bại, pointer mới có thể đã hiển thị trong tiến trình; trạng thái durability sau mất điện chưa được xác nhận. Ghi nhận đây là kết quả chưa rõ durability và dùng generation để reconcile khi recovery.

## 17. Kiểm tra lại sau publish

Sau khi pointer được thay, đọc lại từ đường dẫn active và xác minh:

- Snapshot ID đúng candidate vừa publish.
- Generation đúng generation đã validate.
- Manifest checksum khớp pointer.
- Manifest vẫn chỉ tới các file trong snapshot root.
- Snapshot directory vẫn tồn tại và đã sealed.
- Reader có thể mở snapshot theo đúng đường code production.

Nếu readback thất bại, không được tự động xóa snapshot mới hoặc khôi phục pointer cũ một cách mù quáng. Trước hết cần xác định pointer hiện tại, generation và trạng thái durability. Rollback cũng là một lần publish mới có kiểm soát, cần lock và kiểm tra version.

## 18. Xử lý snapshot không hợp lệ

Khi validation thất bại:

1. Giữ nguyên active pointer hiện tại.
2. Ghi báo cáo lỗi có snapshot ID, generation, lớp validation và artifact liên quan.
3. Đánh dấu candidate là rejected hoặc quarantine.
4. Giữ nguyên file nguồn để điều tra nếu chưa có chính sách retention.
5. Chỉ cleanup sau khi xác định candidate không còn được job hoặc backup tham chiếu.
6. Nếu có thể sửa bằng rebuild, tạo candidate generation mới và chạy lại toàn bộ validation.

Không sửa trực tiếp candidate đã seal rồi giữ lại kết quả validation cũ. Bất kỳ thay đổi byte nào sau validation đều làm mất hiệu lực của kết quả trước đó.

## 19. Rollback và recovery sau crash

Active pointer là điểm chọn snapshot. Recovery phải xử lý các thời điểm crash khác nhau:

| Điểm crash | Trạng thái có thể thấy | Cách phục hồi |
|---|---|---|
| Trong lúc tạo staging | Thư mục thiếu file | Bỏ staging dở dang hoặc tiếp tục theo transaction metadata |
| Sau ghi file nhưng trước manifest | Có artifact chưa được liệt kê | Không coi là snapshot hoàn chỉnh |
| Sau manifest nhưng trước seal | Candidate chưa được đóng | Chạy validation/reseal hoặc quarantine |
| Sau validation nhưng trước publish | Candidate hợp lệ, active cũ | Có thể publish lại nếu base generation vẫn khớp |
| Sau ghi pointer temp | Active cũ, pointer temp còn lại | Xóa hoặc kiểm tra temp; không tự coi là active |
| Sau atomic move, trước directory sync | Pointer mới có thể hiển thị; durability chưa chắc chắn | Đọc pointer, kiểm tra manifest và reconcile generation |
| Sau publish hoàn tất | Active trỏ candidate | Khởi động reader trên generation mới |

Rollback nên tạo một quyết định publish có audit: active generation mới trỏ về snapshot cũ hoặc một snapshot phục hồi được tạo mới. Không ghi đè nội dung snapshot cũ để quay lại.

## 20. Retention và thu hồi snapshot cũ

Snapshot cũ có thể vẫn được reader, backup hoặc tiến trình compaction sử dụng. Không xóa ngay sau khi active pointer chuyển generation.

Trước khi reclaim, kiểm tra:

- Snapshot không còn là active.
- Không có reader lease hoặc handle được quản lý còn tham chiếu.
- Backup retention không cần snapshot đó.
- Không có merge job hoặc validation job đang dùng nó.
- Recovery policy vẫn giữ đủ số generation để rollback.
- Snapshot mới và manifest mới đã được xác minh.

Có thể dùng grace period, reader lease, reference count hoặc immutable object retention. Nếu không có cơ chế theo dõi reader xuyên process, giữ snapshot cũ theo thời gian đủ dài và có quy tắc vận hành rõ; không dựa vào một lần kiểm tra directory listing.

## 21. Kiểm thử validation và publish

Kiểm thử cần bao phủ cả dữ liệu sai lẫn race condition:

| Tình huống | Kết quả mong đợi |
|---|---|
| Thiếu một file manifest yêu cầu | Validation fail, active không đổi |
| File size hoặc SHA-256 sai | Validation fail |
| Manifest có path tuyệt đối hoặc .. | Từ chối path |
| Snapshot chứa symlink không được phép | Validation fail |
| Record CRC sai hoặc EOF giữa record | Validation fail |
| Index trỏ ngoài segment | Validation fail |
| Key trùng hoặc reference mồ côi | Semantic validation fail |
| Schema version không được reader hỗ trợ | Không publish |
| Candidate base generation cũ | Publish conflict, yêu cầu rebase |
| Hai publisher cùng candidate base | Chỉ một publisher thắng; bên còn lại đọc lại active và dừng |
| Crash trước active pointer move | Active cũ tiếp tục được dùng |
| Crash sau move | Recovery xác định generation qua pointer và manifest |
| Directory sync thất bại | Báo trạng thái durability chưa xác nhận |
| Reader đang dùng snapshot cũ | Reader hoàn tất theo lease/grace policy |
| Candidate thay đổi sau validation | Hash/readback phát hiện hoặc quyền filesystem ngăn thay đổi |

Nên có integration test chạy trên filesystem thực tế được hỗ trợ. Unit test cho validator không chứng minh atomic move, directory sync hoặc durability sau mất điện.

## 22. Báo cáo validation và quan sát vận hành

Một validation report nên chứa:

- Snapshot ID, generation và base generation.
- Manifest format/schema version.
- Tổng số file, byte và record đã kiểm tra.
- Số file thiếu/thừa, checksum mismatch và parse error.
- Số index entry hợp lệ, dangling pointer và key mismatch.
- Kết quả semantic invariant và compatibility check.
- Thời gian từng lớp validation.
- Kết quả publish lock, base generation recheck và pointer readback.
- Mã lỗi ổn định để alert và tự động hóa.

Không ghi payload nhạy cảm vào báo cáo. Với lỗi record, log key đã che hoặc hash, cùng segment ID và offset để điều tra.

Theo dõi thời gian validate, tỷ lệ snapshot bị từ chối, số lần rebase, số lỗi checksum, số index pointer hỏng, dung lượng staging và số snapshot đang được giữ bởi reader/backup.

## 23. Checklist trước khi thay snapshot active

- Snapshot được tạo từ một generation nhất quán?
- Tất cả writer đã dừng hoặc snapshot source là immutable/checkpointed?
- Manifest có snapshot ID, generation, base generation và schema version?
- Mọi file bắt buộc có mặt, size và checksum đúng?
- Path tương đối đã được kiểm tra traversal, symlink và file type?
- Record framing, checksum, EOF và sequence đều hợp lệ?
- Index pointer trỏ tới segment/offset/length hợp lệ?
- Key, reference, uniqueness và tombstone thỏa invariant?
- Schema/format tương thích với reader sẽ chạy?
- Merge conflict đã được giải quyết theo policy xác định?
- Candidate đã seal và không thể bị sửa sau validation?
- Base generation có được kiểm tra lại dưới publish lock?
- Active pointer được ghi tạm, force và atomic move?
- Directory metadata được đồng bộ theo yêu cầu nền tảng?
- Pointer đã được đọc lại và xác minh sau publish?
- Snapshot cũ còn được giữ cho reader, backup và rollback?

## Kết luận

Chỉ thay snapshot active sau khi candidate đã được tạo từ một trạng thái nhất quán, seal và vượt qua các lớp kiểm tra identity, completeness, checksum, record/index, tham chiếu, nghiệp vụ và tương thích. Manifest phải gắn các artifact với cùng generation; index cần được kiểm tra bằng cách đọc record thực tế. Vì validation có thể chạy lâu, hãy thực hiện trước publish lock, sau đó lấy khóa, recheck base generation và atomic move active pointer. Nếu base đã thay đổi, candidate cần rebase và validate lại. Giữ snapshot cũ cho reader, backup và rollback; không cleanup chỉ vì pointer đã chuyển. Cách làm này biến publish snapshot thành một quyết định có thể kiểm tra và phục hồi thay vì một thao tác đổi tên thư mục đơn lẻ.
