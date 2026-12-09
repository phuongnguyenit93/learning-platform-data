# Thiết kế công cụ kiểm tra chỉ đọc trước khi sửa tệp

## Mục tiêu của bài học

Trước khi sửa một kho dữ liệu dạng tệp, ứng dụng cần biết trạng thái hiện tại của nó. Một file có thể bị cắt ở cuối, checksum không khớp, index trỏ sai offset, manifest tham chiếu tới segment không tồn tại hoặc hai file thuộc hai generation khác nhau. Nếu bắt đầu sửa ngay, công cụ có thể làm mất bằng chứng về lỗi ban đầu hoặc khiến việc khôi phục khó hơn.

Công cụ kiểm tra chỉ đọc (read-only validation tool) thu thập bằng chứng về trạng thái của dữ liệu mà không thay đổi nội dung kho. Nó giúp operator quyết định có thể tiếp tục, cần backup, cần recovery hay phải dừng để điều tra. Kết quả kiểm tra cũng có thể được dùng làm preflight trước một thao tác ghi có rủi ro.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, công cụ này làm việc với Path, Files, FileChannel, định dạng record, manifest, checksum, index, segment và metadata giao dịch. Thiết kế cần bảo vệ cả tính đúng đắn của phép kiểm tra lẫn tính toàn vẹn của dữ liệu đang được kiểm tra.

Bài học này trình bày:

- Phạm vi và invariant của một công cụ chỉ đọc.
- Kiểm tra đường dẫn, root confinement và symbolic link.
- Xác minh loại file, quyền truy cập, kích thước và metadata.
- Đọc cấu trúc record, frame, checksum và sequence.
- Kiểm tra quan hệ giữa manifest, segment và index.
- Giữ snapshot nhất quán khi writer vẫn hoạt động.
- Phân biệt lỗi, cảnh báo, bỏ qua và kết quả không xác định.
- Thiết kế báo cáo, exit code và chế độ dry-run.
- Java NIO implementation và cách đọc file lớn an toàn.
- Kiểm thử để chứng minh công cụ không sửa dữ liệu.

Các ví dụ Java trong bài dùng Java 11 trở lên.

## 1. Vì sao phải kiểm tra trước khi sửa?

Giả sử một kho có:

~~~text
store/
  CURRENT
  manifests/
    manifest-0042
  segments/
    segment-0017.data
    segment-0018.data
  indexes/
    segment-0017.idx
    segment-0018.idx
~~~

Một thao tác recovery sắp truncate phần đuôi segment-0018.data. Trước khi sửa, cần biết:

- CURRENT có trỏ tới manifest hợp lệ không?
- Manifest có đúng generation và checksum không?
- Segment có tồn tại và là regular file không?
- Frame cuối có thực sự bị cắt hay chỉ đang được writer append?
- Checksum sai ở cuối hay giữa file?
- Index có offset nằm trong phạm vi data không?
- File có thay đổi trong lúc kiểm tra không?
- Có backup hoặc snapshot đáng tin cậy không?

Nếu công cụ truncate trước rồi mới kiểm tra, phần byte bị xóa có thể là bằng chứng duy nhất giúp xác định nguyên nhân. Nếu công cụ tự động sửa checksum mismatch bằng cách bỏ record, nó có thể che giấu corruption hoặc xóa dữ liệu hợp lệ.

Preflight chỉ đọc tạo ra một báo cáo có thể xem xét trước khi thực hiện bất kỳ thay đổi nào.

## 2. Invariant của công cụ chỉ đọc

Công cụ cần có một hợp đồng rõ ràng:

1. Chỉ mở file dữ liệu với quyền đọc.
2. Không tạo, sửa, đổi tên, truncate hoặc xóa file trong kho.
3. Không cập nhật manifest, index, checkpoint, status hoặc lock metadata.
4. Không tự động repair, quarantine hay cleanup.
5. Không chạy command hoặc script được lấy từ nội dung file.
6. Không theo symbolic link ra ngoài root được phép.
7. Giới hạn số byte, số file, thời gian và bộ nhớ được sử dụng.
8. Ghi lại đủ thông tin để operator hiểu kết quả và tái kiểm tra.

Một công cụ chỉ đọc vẫn có thể ghi báo cáo ra stdout hoặc một thư mục báo cáo riêng do operator chỉ định. Nếu yêu cầu nghiêm ngặt là không ghi bất kỳ file nào, chỉ xuất báo cáo qua stdout. Không đặt report output bên trong store đang được kiểm tra.

Quyền mở READ là một lớp bảo vệ. Nếu cần chứng minh mạnh hơn rằng process không thể ghi dữ liệu, hãy chạy công cụ bằng tài khoản hệ điều hành chỉ có quyền đọc hoặc trên snapshot/mount read-only. Java code không thể tự chứng minh rằng toàn bộ process không có quyền ghi ở cấp OS.

## 3. Phân biệt validate, dry-run và repair

Ba chế độ thường bị nhầm:

| Chế độ | Mục đích | Có sửa store không? |
|---|---|---|
| Validate | Đọc và kiểm tra cấu trúc, checksum, metadata, quan hệ file | Không |
| Dry-run | Tính trước những thay đổi một thao tác repair có thể thực hiện | Không |
| Repair | Thực hiện các thay đổi đã được phê duyệt | Có |

Validate trả lời: dữ liệu có hợp lệ theo các invariant đã biết không?

Dry-run trả lời: nếu chạy repair với policy hiện tại thì công cụ dự định làm gì?

Repair trả lời: thực sự áp dụng các thay đổi nào?

Dry-run không tự động đồng nghĩa với read-only nếu implementation vẫn tạo temp file, lock file, journal hoặc cập nhật progress. Cần kiểm tra mọi side effect của code path, không chỉ tên command line.

## 4. Thiết kế giao diện lệnh rõ ràng

Một CLI có thể có các lệnh:

~~~text
store-check validate --root D:/data/store
store-check validate --root D:/data/store --full-hash
store-check validate --root D:/data/store --json
store-check preflight-repair --root D:/data/store --plan repair-plan.json
~~~

Trong đó:

- validate chỉ đọc và trả kết quả.
- full-hash yêu cầu đọc toàn bộ file để tính digest.
- json xuất báo cáo có cấu trúc.
- preflight-repair chỉ mô tả bước repair có thể làm, không thực hiện.

Không dùng một cờ mơ hồ như --fix=false để biểu diễn read-only. Tên command nên làm rõ hành vi. Nếu có command repair riêng, nó cần một workflow phê duyệt và kiểm tra đầu vào khác.

## 5. Chọn root và giới hạn phạm vi

Root là thư mục gốc mà công cụ được phép kiểm tra. Mọi đường dẫn từ manifest hoặc CLI phải nằm trong phạm vi này.

Ví dụ:

~~~text
Allowed root:
  D:/data/store

Allowed:
  D:/data/store/segments/segment-001.data

Rejected:
  D:/data/other/secrets.txt
  D:/data/store/../../outside.txt
  D:/data/store/link-to-outside/secret.txt
~~~

Path.normalize() xử lý các thành phần như dấu chấm và dấu hai chấm tương đối, nhưng không giải quyết symbolic link. Chỉ kiểm tra chuỗi prefix cũng không đủ: root D:/data/store có thể bị nhầm với D:/data/store-backup nếu so sánh chuỗi không đúng ranh giới path.

Hãy dùng Path.startsWith trên các Path đã chuẩn hóa để kiểm tra containment về mặt lexical. Sau đó kiểm tra symbolic link và đường dẫn thực tế theo policy. Với thư mục dữ liệu không tin cậy, cần chống cả race khi một thành phần path bị thay giữa lúc kiểm tra và lúc mở.

## 6. Chặn path traversal và symbolic link

Một file manifest có thể chứa tên như:

~~~text
../../outside/important.dat
~~~

Không nối chuỗi root + tên file rồi mở ngay. Quy trình an toàn hơn:

1. Parse tên thành Path tương đối.
2. Từ chối path tuyệt đối.
3. Từ chối thành phần .. nếu format không cho phép.
4. Resolve dưới root đã chuẩn hóa.
5. Kiểm tra Path.startsWith(root).
6. Kiểm tra các thành phần path theo chính sách symbolic link.
7. Mở file bằng tùy chọn NOFOLLOW_LINKS nếu provider hỗ trợ.
8. Kiểm tra lại file attributes sau khi mở nếu có thể.

Symbolic link ở một thư mục cha có thể đưa đường dẫn ra ngoài root dù đường dẫn cuối trông hợp lệ. Không chỉ kiểm tra file cuối.

Java NIO cung cấp LinkOption.NOFOLLOW_LINKS cho một số thao tác. Với yêu cầu bảo vệ mạnh trước race, xem xét SecureDirectoryStream nếu provider hỗ trợ; nó cho phép thao tác tương đối từ directory handle đã mở. Không phải provider nào cũng hỗ trợ SecureDirectoryStream.

## 7. Kiểm tra từng thành phần đường dẫn

Ví dụ sau kiểm tra lexical containment và từ chối symbolic link trên các thành phần hiện có. Đây là lớp kiểm tra hữu ích, nhưng không thay thế cơ chế mở an toàn trước TOCTOU trên môi trường có tác nhân đồng thời thay đổi thư mục.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path resolveInsideRoot(Path root, Path relative)
        throws IOException {

    // Root do operator chọn; canonicalize nó một lần trước khi resolve input.
    Path normalizedRoot = root.toRealPath();
    if (!Files.isDirectory(normalizedRoot, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Root không phải thư mục hợp lệ");
    }

    if (relative.isAbsolute()) {
        throw new IOException("Chỉ chấp nhận đường dẫn tương đối");
    }

    for (Path part : relative) {
        if (part.toString().equals("..")) {
            throw new IOException("Không chấp nhận path traversal");
        }
    }

    Path candidate = normalizedRoot.resolve(relative).normalize();

    if (!candidate.startsWith(normalizedRoot)) {
        throw new IOException("Đường dẫn nằm ngoài root");
    }

    Path current = normalizedRoot;
    for (Path part : normalizedRoot.relativize(candidate)) {
        current = current.resolve(part);
        if (Files.isSymbolicLink(current)) {
            throw new IOException("Không chấp nhận symbolic link: " + current);
        }
    }

    return candidate;
}
~~~

Trong môi trường đa người dùng hoặc thư mục có thể bị thay đổi đồng thời, kiểm tra xong rồi mới mở vẫn có race. Hãy dùng directory handle/secure traversal nếu có, quyền thư mục hạn chế hoặc snapshot filesystem bất biến.

## 8. Kiểm tra loại file trước khi đọc

Công cụ thường chỉ chấp nhận regular file và directory theo vị trí mong đợi.

Không mở trực tiếp mọi đối tượng filesystem. FIFO, socket, device hoặc symbolic link có thể gây hành vi ngoài dự kiến.

Dùng BasicFileAttributes với NOFOLLOW_LINKS:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static BasicFileAttributes requireRegularFile(Path path)
        throws IOException {

    BasicFileAttributes attrs = Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
    );

    if (!attrs.isRegularFile()) {
        throw new IOException("Đối tượng không phải regular file: " + path);
    }

    if (attrs.isSymbolicLink()) {
        throw new IOException("Không chấp nhận symbolic link: " + path);
    }

    return attrs;
}
~~~

Đối với thư mục, xác minh isDirectory và isSymbolicLink. Không theo link chỉ vì file có extension .dat hoặc .idx.

## 9. Kiểm tra metadata và quyền truy cập

Metadata có thể cung cấp dấu hiệu về vấn đề:

- File size bằng 0 khi format yêu cầu header.
- File nhỏ hơn kích thước header tối thiểu.
- Last modified time thay đổi trong lúc scan.
- File key thay đổi giữa hai lần stat.
- Owner hoặc permission khác policy.
- File có kích thước vượt giới hạn đã cấu hình.

Metadata không chứng minh nội dung hợp lệ. Một file có size đúng vẫn có thể checksum sai; timestamp mới không chứng minh nó đã commit.

Không tự thay permission, owner hoặc timestamp. Công cụ chỉ đọc ghi nhận chúng trong báo cáo nếu có ích.

## 10. Giới hạn kích thước và tài nguyên

Không dùng Files.readAllBytes cho file có kích thước không giới hạn. Một file hỏng có thể khai báo length cực lớn và làm cạn heap.

Đặt giới hạn:

| Giới hạn | Mục đích |
|---|---|
| Max file count | Ngăn scan vô hạn |
| Max file bytes | Tránh xử lý file vượt policy |
| Max record length | Chặn length field bất thường |
| Max manifest entries | Giới hạn metadata đầu vào |
| Max scan duration | Tránh công cụ chạy vô hạn |
| Max issue count | Tránh báo cáo quá lớn |
| Buffer size | Kiểm soát memory |
| Max recursion depth | Tránh cây thư mục quá sâu |

Khi chạm giới hạn, báo INCOMPLETE hoặc LIMIT_EXCEEDED. Không báo PASS nếu chưa kiểm tra hết phạm vi được yêu cầu.

## 11. Kiểm tra framing của record

Một record nhị phân có thể dùng framing:

~~~text
+---------+---------+----------+-----------+---------+
| Magic   | Version | Length   | Payload   | CRC32C  |
+---------+---------+----------+-----------+---------+
~~~

Validator kiểm tra theo thứ tự:

1. Còn đủ byte cho header không?
2. Magic có đúng không?
3. Version có được hỗ trợ không?
4. Length có không âm và dưới giới hạn không?
5. Phép cộng tính frame length có overflow không?
6. File còn đủ byte cho payload và trailer không?
7. CRC32C có khớp không?
8. Payload có hợp lệ theo schema không?
9. LSN/sequence có đúng quy tắc không?

Không cấp phát buffer dựa trên length trước khi kiểm tra giới hạn. Dùng phép toán có kiểm tra tràn hoặc tính trên long.

## 12. Phân biệt tail chưa hoàn chỉnh và corruption

Khi scan append-only log:

- EOF giữa header cuối có thể là partial append.
- EOF giữa payload/trailer cuối có thể là partial append.
- CRC mismatch trong một frame đã đủ chiều dài là corruption hoặc lỗi nội dung.
- Magic sai ở giữa file là lỗi framing.
- Length vượt giới hạn là lỗi format hoặc dữ liệu bị hỏng.

Validator chỉ báo vị trí và loại lỗi. Nó không truncate tail, bỏ qua frame, sửa checksum hoặc ghi lại header.

Một policy có thể phân loại:

| Phát hiện | Mức độ | Kết luận |
|---|---|---|
| EOF giữa frame cuối | Warning hoặc recoverable finding | Tail chưa hoàn chỉnh |
| CRC sai ở frame đủ byte | Error | Corruption cần điều tra |
| Magic sai giữa log | Error | Mất đồng bộ framing |
| Version chưa hỗ trợ | Unsupported | Không đủ thông tin để xác minh |
| Length vượt max | Error | Record không hợp lệ |
| File thay đổi trong lúc scan | Inconclusive | Chạy lại trên snapshot ổn định |

Không gộp mọi lỗi thành một trạng thái INVALID. Operator cần biết có thể sửa bằng truncate tail hay phải restore/điều tra.

## 13. Checksum và hash có mục đích khác nhau

CRC32C nhanh và hữu ích để phát hiện lỗi ngẫu nhiên trong record. SHA-256 hoặc digest mật mã phù hợp để xác minh toàn bộ file với giá trị tham chiếu.

Nhưng hash chỉ có ý nghĩa khi expected digest đến từ nguồn tin cậy. Nếu file và checksum nằm cùng một nơi có thể bị sửa cùng lúc, kẻ tấn công có thể thay cả hai.

Các nguồn tham chiếu có thể gồm:

- Manifest đã được ký hoặc bảo vệ quyền ghi.
- Backup catalog độc lập.
- Metadata được lưu ở hệ thống khác.
- Digest được cung cấp từ kênh tin cậy.
- Merkle root đã được xác thực.

CRC không phải MAC hoặc chữ ký số. Nó không chống được sửa đổi có chủ đích.

## 14. Tính hash theo streaming

Đối với file lớn, tính SHA-256 bằng buffer cố định:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(FileChannel channel) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("SHA-256 không có trong runtime", e);
    }

    ByteBuffer buffer = ByteBuffer.allocate(1024 * 1024);
    long position = 0;

    while (true) {
        buffer.clear();
        int read = channel.read(buffer, position);

        if (read < 0) {
            break;
        }
        if (read == 0) {
            throw new IOException("Đọc file không tiến triển");
        }

        position += read;
        buffer.flip();
        digest.update(buffer);
    }

    return digest.digest();
}
~~~

Hàm trên dùng positional read nên không phụ thuộc channel position dùng chung. Caller phải mở channel READ và bảo đảm file không bị thay đổi trong lúc hash. Nếu file thay đổi đồng thời, digest có thể đại diện cho một hỗn hợp byte từ nhiều thời điểm.

Với file rất lớn, báo tiến độ theo byte và hỗ trợ cancellation. Không giữ toàn bộ nội dung trong heap.

## 15. Kiểm tra digest tham chiếu

Sau khi tính digest, so sánh với digest trong manifest đã được xác minh.

Không coi checksum tự khai trong cùng file là bằng chứng độc lập. Hãy kiểm tra manifest trước, sau đó kiểm tra digest của segment mà manifest tham chiếu.

Nếu manifest không được ký hoặc bảo vệ, báo rõ rằng kết quả chỉ xác minh tính nhất quán nội bộ chứ không xác minh tính xác thực.

## 16. Kiểm tra quan hệ manifest và segment

Một manifest có thể chứa:

~~~text
generation=42
segments=seg-017,seg-018
firstSequence=700001
lastSequence=820000
~~~

Validator cần xác minh:

- Manifest parse được và version được hỗ trợ.
- Generation hợp lệ.
- Danh sách segment không trùng ID.
- Mỗi segment tồn tại trong root.
- Segment ID và header bên trong khớp nhau.
- Sequence range nối tiếp theo policy.
- Digest khớp.
- Không có segment bắt buộc nào bị thiếu.
- CURRENT trỏ tới đúng manifest generation.

Không quét thư mục để tự thêm segment không được manifest tham chiếu. Một file orphan có thể là candidate chưa commit từ lần crash trước.

## 17. Kiểm tra index và offset

Index có thể chứa:

~~~text
key=customer-42
segment=seg-018
offset=1048576
length=128
recordVersion=820
~~~

Validator kiểm tra:

- Segment ID có trong manifest không?
- Offset không âm?
- Length có giới hạn hợp lý?
- offset + length có overflow không?
- Vùng byte có nằm trong data region hợp lệ không?
- Record tại offset có đúng key/version không?
- Checksum record có khớp không?
- Index generation có khớp generation của segment không?

Một index có thể parse được nhưng vẫn trỏ tới record sai. Kiểm tra cấu trúc cần được bổ sung bằng kiểm tra tham chiếu thực tế.

## 18. Kiểm tra cross-file invariants

Nhiều lỗi chỉ xuất hiện khi đối chiếu nhiều file:

- CURRENT trỏ manifest không tồn tại.
- Manifest trỏ segment thiếu.
- Index tham chiếu offset vượt EOF.
- Bloom filter có generation khác data segment.
- Checkpoint LSN vượt durable log end.
- PageLSN vượt durable WAL LSN.
- Sequence range bị gap hoặc overlap ngoài policy.
- Transaction commit marker tham chiếu update record thiếu.
- Backup manifest thiếu một file được snapshot tham chiếu.

Validator cần xây mô hình metadata trong memory hoặc streaming index nhỏ để kiểm tra các quan hệ này. Không sửa file để làm cho các quan hệ trông hợp lệ.

## 19. Kiểm tra nhất quán khi writer đang hoạt động

Nếu writer vẫn ghi, file size và checksum có thể thay đổi trong lúc scan. Validator có thể đọc header cũ, payload mới và trailer chưa được ghi.

Có ba lựa chọn:

1. **Snapshot filesystem:** kiểm tra một snapshot bất biến.
2. **Store read lock:** lấy shared lock theo protocol đã có để writer/rotation không thay đổi tập dữ liệu liên quan.
3. **Best-effort scan:** stat trước và sau, phát hiện thay đổi và báo INCONCLUSIVE.

Không tạo lock file mới trong chế độ chỉ đọc. Chỉ dùng lock artifact đã tồn tại và đúng protocol. FileLock thường advisory; writer không tuân thủ vẫn có thể ghi.

Nếu không thể bảo đảm snapshot nhất quán, không kết luận corruption chỉ từ một lần đọc file đang thay đổi.

## 20. Kiểm tra metadata trước và sau scan

Có thể lấy attributes trước và sau khi đọc:

~~~java
BasicFileAttributes before = Files.readAttributes(
    path,
    BasicFileAttributes.class,
    LinkOption.NOFOLLOW_LINKS
);

// Open READ and scan the file.

BasicFileAttributes after = Files.readAttributes(
    path,
    BasicFileAttributes.class,
    LinkOption.NOFOLLOW_LINKS
);

boolean changed =
    before.size() != after.size()
    || !before.lastModifiedTime().equals(after.lastModifiedTime())
    || !java.util.Objects.equals(before.fileKey(), after.fileKey());
~~~

Nếu changed là true, đánh dấu file unstable và không đưa ra kết luận PASS cho nội dung file đó.

Đây là heuristic. Timestamp có độ phân giải hữu hạn; một số provider không cung cấp fileKey; nội dung có thể thay đổi rồi đổi lại metadata. Snapshot hoặc lock protocol mạnh hơn.

## 21. Không tạo lock file trong validator

Một số chương trình mở lock file với CREATE rồi xin shared lock. Trong validator chỉ đọc, hành vi CREATE là side effect vì có thể tạo file mới.

Nếu store có metadata lock file ổn định từ trước, mở nó READ/WRITE theo protocol có thể vẫn thay đổi metadata hoặc không được filesystem hỗ trợ shared lock. Hãy thiết kế rõ một cơ chế reader lock chỉ đọc phù hợp.

Nếu không có lock artifact sẵn có, hãy dùng snapshot hoặc báo rằng scan không có snapshot guarantee. Không tự tạo lock file rồi gọi công cụ là read-only.

## 22. Báo cáo có cấu trúc

Một report tốt có summary và từng finding:

~~~json
{
  "toolVersion": "1.2",
  "mode": "READ_ONLY",
  "root": "D:/data/store",
  "startedAt": "2026-12-09T04:00:00Z",
  "completedAt": "2026-12-09T04:00:03Z",
  "snapshot": {
    "generation": 42,
    "consistent": true
  },
  "summary": {
    "filesScanned": 18,
    "bytesScanned": 104857600,
    "errors": 0,
    "warnings": 1,
    "inconclusive": 0
  },
  "findings": [
    {
      "code": "TAIL_INCOMPLETE",
      "severity": "WARNING",
      "fileId": "seg-018",
      "offset": 1048576,
      "message": "EOF nằm giữa frame cuối",
      "repairSuggested": "REVIEW_TRUNCATE_TO_LAST_VALID_OFFSET"
    }
  ]
}
~~~

Report không nên tự chạy repairSuggested. Nó chỉ mô tả hướng xử lý để operator xem xét ở workflow riêng.

Tránh ghi payload nhạy cảm vào report. Dùng file ID, offset, LSN, digest và error code thay cho toàn bộ nội dung record.

## 23. Phân biệt ERROR, WARNING và INCONCLUSIVE

Một validator nên phân loại kết quả:

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| PASS | Tất cả kiểm tra bắt buộc hoàn tất và đạt | Manifest, segment, index đều hợp lệ |
| WARNING | Có bất thường được policy cho phép tiếp tục xem xét | Tail cuối chưa hoàn chỉnh |
| ERROR | Phát hiện invariant bị vi phạm | CRC sai ở giữa log |
| INCONCLUSIVE | Không đủ điều kiện để kết luận | File thay đổi trong lúc scan |
| UNSUPPORTED | Format hoặc feature chưa được validator hiểu | Version mới hơn |
| TOOL_FAILURE | Bản thân công cụ không thể hoàn tất | Permission denied, I/O error |

Không biến UNSUPPORTED thành PASS. Không biến INCONCLUSIVE thành ERROR nếu nguyên nhân chỉ là writer đang hoạt động.

## 24. Exit code cho automation

Một quy ước có thể dùng:

| Exit code | Ý nghĩa |
|---:|---|
| 0 | PASS, không có finding |
| 1 | Có ERROR |
| 2 | Có WARNING nhưng không có ERROR |
| 3 | INCONCLUSIVE hoặc UNSUPPORTED |
| 4 | TOOL_FAILURE hoặc lỗi cấu hình |

Nếu script cần phân biệt nhiều trạng thái, dùng JSON report làm nguồn chi tiết và exit code làm tín hiệu tổng quát. Document exit code để CI/operator không hiểu nhầm warning là success.

Không trả code 0 khi công cụ bỏ qua file do permission denied hoặc không đọc được manifest bắt buộc.

## 25. Java: mở file chỉ đọc

Dùng FileChannel với READ và NOFOLLOW_LINKS:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static FileChannel openReadOnly(Path path) throws IOException {
    return FileChannel.open(
        path,
        StandardOpenOption.READ,
        LinkOption.NOFOLLOW_LINKS
    );
}
~~~

NOFOLLOW_LINKS là yêu cầu cho provider khi mở final path component. Vẫn cần kiểm tra các thư mục cha và xử lý TOCTOU. Không thêm CREATE, WRITE, APPEND hoặc TRUNCATE_EXISTING vào options của validator.

## 26. Java: kiểm tra file ổn định trước và sau

Một helper có thể ghi nhận metadata:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static BasicFileAttributes readAttributes(Path path)
        throws IOException {
    return Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
    );
}

static boolean sameObservedFile(
        BasicFileAttributes before,
        BasicFileAttributes after) {

    return before.isRegularFile()
        && after.isRegularFile()
        && before.size() == after.size()
        && before.lastModifiedTime().equals(after.lastModifiedTime())
        && java.util.Objects.equals(before.fileKey(), after.fileKey());
}
~~~

Đây chỉ là kiểm tra phát hiện thay đổi phổ biến. Nó không tạo snapshot và không loại trừ mọi race. Nếu cần kết quả có tính quyết định, dùng snapshot hoặc khóa được writer tôn trọng.

## 27. Java: đọc frame mà không sửa file

Ví dụ sau kiểm tra header và giới hạn length trước khi cấp phát payload. Định dạng minh họa có magic 4 byte, length 4 byte, payload và CRC32C 4 byte.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;

static FrameReadResult readFrame(
        FileChannel channel,
        long offset,
        long fileSize,
        int maxPayloadBytes) throws IOException {

    final int headerBytes = 8;
    final int trailerBytes = 4;

    if (offset < 0 || offset > fileSize) {
        throw new IOException("Offset ngoài phạm vi file");
    }

    long remaining = fileSize - offset;
    if (remaining < headerBytes) {
        return FrameReadResult.incomplete(offset);
    }

    ByteBuffer header = ByteBuffer.allocate(headerBytes)
        .order(ByteOrder.BIG_ENDIAN);

    if (!readFully(channel, header, offset)) {
        return FrameReadResult.incomplete(offset);
    }

    header.flip();
    int magic = header.getInt();
    int length = header.getInt();

    if (magic != EXPECTED_MAGIC) {
        return FrameReadResult.invalid(offset, "BAD_MAGIC");
    }

    if (length < 0 || length > maxPayloadBytes) {
        return FrameReadResult.invalid(offset, "INVALID_LENGTH");
    }

    long frameBytes = (long) headerBytes + length + trailerBytes;
    if (frameBytes > Integer.MAX_VALUE) {
        return FrameReadResult.invalid(offset, "FRAME_TOO_LARGE");
    }
    if (remaining < frameBytes) {
        return FrameReadResult.incomplete(offset);
    }

    ByteBuffer frame = ByteBuffer.allocate((int) frameBytes);
    if (!readFully(channel, frame, offset)) {
        return FrameReadResult.incomplete(offset);
    }

    frame.flip();
    return verifyFrame(frame, offset);
}
~~~

readFully và verifyFrame là helper do format triển khai. Hàm chỉ trả kết quả; nó không truncate phần đuôi, ghi checksum mới hoặc thay đổi file position chung.

## 28. Java: positional read đầy đủ

~~~java
static boolean readFully(
        FileChannel channel,
        ByteBuffer buffer,
        long offset) throws IOException {

    long position = offset;

    while (buffer.hasRemaining()) {
        int read = channel.read(buffer, position);

        if (read < 0) {
            return false;
        }
        if (read == 0) {
            throw new IOException("Đọc không tiến triển");
        }

        position += read;
    }

    return true;
}
~~~

Positional read giúp nhiều validator worker dùng cùng channel mà không tranh chấp channel position. Tuy nhiên, concurrent file mutation vẫn có thể làm kết quả không nhất quán.

Với file lớn, scan tuần tự thường hiệu quả hơn việc seek ngẫu nhiên cho từng record. Index validation có thể cần random access; hãy giới hạn số lookup và gom các offset theo thứ tự để giảm I/O.

## 29. Không để parser trở thành điểm thực thi

Manifest, index hoặc metadata là input không tin cậy. Validator chỉ parse dữ liệu theo schema được định nghĩa.

Không:

- Deserialize Java object tùy ý từ file.
- Thực thi script hoặc command được ghi trong metadata.
- Nạp class theo tên lấy từ file.
- Theo URL hoặc path ngoài root.
- Tự tải schema/plugin từ địa chỉ trong manifest.
- Tin length, count hoặc nesting depth chưa kiểm tra.

Ưu tiên format đơn giản, versioned, có giới hạn kích thước và parser không thực thi code. Nếu dùng JSON/YAML, giới hạn depth, alias, số phần tử và kích thước scalar theo thư viện.

## 30. Phân biệt corruption với format version mới

Validator có thể gặp một version format mà nó chưa hỗ trợ. Đây không nhất thiết là corruption.

Ví dụ:

- Magic sai: có thể là sai file hoặc corruption.
- Version 99 trong khi validator chỉ hiểu tới 3: UNSUPPORTED.
- Version 2 hợp lệ nhưng trường bắt buộc thiếu: INVALID_FORMAT.
- Checksum mismatch: INTEGRITY_ERROR.
- Feature flag chưa biết: UNSUPPORTED_FEATURE.

Không tự diễn giải một version mới bằng parser cũ. Có thể bỏ sót field quan trọng hoặc kết luận sai về tính toàn vẹn.

## 31. Kiểm tra toàn bộ hay lấy mẫu?

Full validation đọc toàn bộ file và tính checksum. Nó tốn I/O nhưng phù hợp trước thao tác sửa lớn hoặc audit định kỳ.

Sample validation đọc một phần file hoặc một số record. Nó nhanh hơn nhưng không thể chứng minh toàn bộ file hợp lệ.

| Phương pháp | Ưu điểm | Giới hạn |
|---|---|---|
| Header-only | Nhanh | Không phát hiện lỗi ở payload |
| Sample records | Chi phí thấp | Có thể bỏ sót corruption |
| Full structural scan | Kiểm tra framing/sequence toàn bộ | Tốn thời gian |
| Full checksum | Xác minh toàn bộ byte với digest tham chiếu | Tốn I/O |
| Cross-file validation | Kiểm tra quan hệ giữa file | Cần snapshot nhất quán |

Report phải ghi rõ validation scope. Không ghi "store healthy" nếu chỉ kiểm tra header hoặc sample.

## 32. Kiểm tra có thể tái lập

Để so sánh hai lần chạy:

- Ghi tool version và format versions.
- Ghi root ID hoặc store ID, không chỉ đường dẫn.
- Ghi manifest generation.
- Ghi thời điểm bắt đầu/kết thúc.
- Ghi file count và byte count.
- Ghi digest của manifest và file đã scan.
- Ghi policy/limit được dùng.
- Ghi snapshot consistency.
- Ghi finding code và offset ổn định.

Không dùng thời gian scan làm định danh duy nhất. Nếu store thay đổi giữa hai lần chạy, kết quả có thể khác một cách hợp lệ.

## 33. Preflight report trước thao tác sửa

Một workflow vận hành có thể là:

~~~text
1. Stop or snapshot writer according to store protocol
2. Run read-only validate
3. Review ERROR/WARNING/INCONCLUSIVE findings
4. Capture backup or immutable snapshot
5. Generate a separate repair plan
6. Review the exact target files and offsets
7. Run repair under exclusive lock
8. Validate again in read-only mode
9. Compare before/after reports and checksums
~~~

Validator không quyết định thay operator rằng có nên sửa. Nó cung cấp bằng chứng để chọn recovery procedure. Repair phải có target list, expected generation, preconditions và rollback/backup strategy.

Nếu kết quả INCONCLUSIVE do writer đang hoạt động, hãy lấy snapshot hoặc chạy lại trong cửa sổ bảo trì. Không dùng một kết quả thiếu ổn định làm căn cứ truncate hoặc replace.

## 34. Kiểm thử chứng minh công cụ không ghi

Test chỉ kiểm tra rằng code không gọi một method write là chưa đủ. Nên kiểm tra byte và metadata trước/sau:

1. Tạo fixture store với file hợp lệ và file lỗi.
2. Tính SHA-256 của mọi file trong fixture.
3. Ghi nhận file count, size, mtime và directory entries.
4. Chạy validator.
5. Tính lại hash và metadata.
6. So sánh toàn bộ kết quả.
7. Xác nhận không có file tạm, lock mới, journal hoặc thư mục mới.
8. Chạy test trên permission read-only để phát hiện đường code vô tình ghi.

Hash trước/sau cho thấy nội dung không đổi; file count và directory listing giúp phát hiện file mới hoặc bị xóa. Timestamp có thể thay đổi do filesystem access-time policy; không nên yêu cầu atime bất biến nếu OS cập nhật atime khi đọc. Có thể ghi nhận điều này như giới hạn của môi trường.

## 35. Kiểm thử phát hiện lỗi

Fixture nên bao gồm:

| Fixture | Kết quả mong đợi |
|---|---|
| Manifest hợp lệ | PASS |
| Manifest checksum sai | ERROR |
| Segment thiếu | ERROR |
| Symbolic link ra ngoài root | ERROR hoặc REJECTED |
| Path traversal trong manifest | ERROR |
| Frame cuối bị cắt | WARNING/INCOMPLETE_TAIL |
| CRC sai giữa file | ERROR |
| Length âm hoặc quá lớn | ERROR |
| Index offset vượt EOF | ERROR |
| PageLSN vượt durable WAL LSN | ERROR |
| Version format mới | UNSUPPORTED |
| File thay đổi trong lúc scan | INCONCLUSIVE |
| Permission denied | TOOL_FAILURE hoặc INCOMPLETE |
| File vượt max size | LIMIT_EXCEEDED |

Kiểm thử parser với fuzzing hoặc property-based tests để tìm length overflow, malformed UTF-8, record count quá lớn và nested metadata bất thường.

## 36. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Gọi validator nhưng tự truncate tail | Công cụ làm thay đổi bằng chứng | Tách validate và repair |
| Dùng normalize để chống mọi symlink | Path có thể thoát root | Kiểm tra component và secure traversal |
| Chỉ so sánh chuỗi prefix | Chấp nhận sibling path ngoài root | Dùng Path.startsWith |
| Dùng readAllBytes cho file lớn | Cạn heap | Streaming với buffer giới hạn |
| Tin checksum nằm cạnh dữ liệu | Kẻ sửa file có thể sửa cả checksum | Dùng digest từ nguồn tin cậy |
| Scan file đang thay đổi rồi báo PASS | Kết luận không nhất quán | Snapshot/lock hoặc INCONCLUSIVE |
| Tạo lock file bằng CREATE | Vi phạm read-only | Dùng artifact có sẵn hoặc snapshot |
| Bỏ qua file không đọc được | Báo PASS sai | ERROR/TOOL_FAILURE rõ ràng |
| Coi unsupported version là corruption | Chẩn đoán sai | Trạng thái UNSUPPORTED riêng |
| Gộp warning với success | Operator bỏ qua tail bất thường | Exit code và severity rõ |
| Parser thực thi metadata | Rủi ro command/code injection | Parser thuần dữ liệu, schema giới hạn |
| Ghi report vào store | Validator tạo side effect | Stdout hoặc report root riêng |

## 37. Quy trình triển khai

Khi xây dựng công cụ kiểm tra chỉ đọc:

1. Định nghĩa root, allowlist file và invariant cần xác minh.
2. Định nghĩa read-only contract và output destination.
3. Chuẩn hóa path, chặn traversal và symbolic link.
4. Chỉ mở regular file bằng READ và NOFOLLOW_LINKS.
5. Giới hạn file count, size, record length, memory và thời gian.
6. Đọc framing, validate length trước allocation và xác minh checksum.
7. Đối chiếu digest với manifest/reference đáng tin cậy.
8. Kiểm tra cross-file references, sequence, index và checkpoint.
9. Dùng snapshot/lock hoặc phát hiện file mutation trong lúc scan.
10. Phân loại PASS, WARNING, ERROR, INCONCLUSIVE và UNSUPPORTED.
11. Xuất report có cấu trúc và exit code ổn định.
12. Kiểm thử byte/hash/metadata trước và sau để chứng minh không sửa store.
13. Chỉ chuyển sang repair qua workflow riêng có backup, lock và approval.

## Checklist thiết kế

Trước khi dùng validator làm preflight cho thao tác sửa, hãy xác nhận:

- Root và phạm vi file được xác định rõ chưa?
- Path traversal và symbolic link có bị chặn không?
- Chỉ regular file được mở không?
- FileChannel có mở bằng READ không?
- Có bất kỳ CREATE, WRITE, APPEND, TRUNCATE hoặc DELETE nào trong code path không?
- Công cụ có tạo lock, temp, journal hoặc report trong store không?
- Length và count có được kiểm tra trước khi cấp phát không?
- Có giới hạn I/O, memory, file count và runtime không?
- Checksum có được đối chiếu với nguồn tin cậy không?
- Manifest, segment, index và WAL có được kiểm tra chéo không?
- File thay đổi trong lúc scan có được phát hiện không?
- Kết quả thiếu snapshot guarantee có được đánh dấu INCONCLUSIVE không?
- Unsupported version có được phân biệt với corruption không?
- Report có ghi rõ full scan hay sample scan không?
- Có test chứng minh hash và directory entries không đổi sau validate không?
- Repair có được tách thành workflow riêng không?

## Kết luận

Công cụ kiểm tra chỉ đọc tạo bằng chứng về tình trạng kho dữ liệu trước khi sửa. Nó cần kiểm tra path, loại file, framing, checksum, manifest, index và quan hệ giữa các generation mà không tạo hoặc thay đổi bất kỳ file nào trong store. Một kết quả đáng tin cậy cũng phải nêu rõ phạm vi scan và snapshot consistency.

Điểm quan trọng là không kết luận PASS khi file thay đổi trong lúc đọc, khi một phần dữ liệu bị bỏ qua hoặc khi format chưa được hỗ trợ. Hãy dùng snapshot hoặc lock protocol phù hợp, giới hạn tài nguyên, phân loại finding rõ ràng và giữ report độc lập với store.

Sau preflight, operator có thể xem xét backup và một repair plan riêng. Validator không tự sửa tail, rebuild index, replace manifest hay xóa file. Tách biệt kiểm tra và sửa giúp giữ lại bằng chứng, giảm thao tác ngoài ý muốn và làm cho quá trình phục hồi có thể kiểm toán.

