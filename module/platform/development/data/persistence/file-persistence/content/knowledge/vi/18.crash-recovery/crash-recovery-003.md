# Quét và xác định phần dữ liệu hợp lệ có thể sử dụng

Sau khi ứng dụng gặp sự cố, thư mục lưu trữ có thể chứa nhiều loại dữ liệu: tệp đã commit, tệp tạm đang ghi dở, bản sao cũ, journal bị cắt ở cuối, artifact của giao dịch chưa hoàn tất hoặc tệp bị hỏng. Startup recovery cần quét và phân loại những dữ liệu này trước khi cho ứng dụng tiếp tục phục vụ yêu cầu.

Quét phục hồi không chỉ là liệt kê tên tệp. Một tệp có thể tồn tại nhưng sai định dạng; một record có thể có checksum đúng nhưng chưa được commit; một snapshot có thể có đủ tệp nhưng các tệp thuộc những generation khác nhau. Ứng dụng cần kiểm tra theo nhiều lớp và chỉ chọn dữ liệu có bằng chứng đủ mạnh theo giao thức lưu trữ.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Trong khôi phục sau sự cố, việc quét cần kết hợp khám phá an toàn, giới hạn tài nguyên, parse định dạng, kiểm tra toàn vẹn, kiểm tra quan hệ giữa các tệp và xác minh trạng thái commit. Kết quả quét phải có thể giải thích, lặp lại và kiểm thử.

Các ví dụ dùng API Java 11 trở lên; những ví dụ khai báo kiểu record cần Java 16 trở lên. Với Java 11, thay record bằng lớp bất biến có constructor và accessor tương ứng.

## 1. Mục tiêu của một lần quét phục hồi

Một lần quét cần trả lời:

1. Những tệp nào thuộc kho dữ liệu và được phép xem xét?
2. Tệp nào có cấu trúc hợp lệ và có thể đọc hết?
3. Record nào vượt qua kiểm tra checksum, version và quy tắc định dạng?
4. Những record hoặc artifact nào đã được commit theo journal/manifest?
5. Generation nào tạo thành một snapshot nhất quán?
6. Phần dữ liệu nào có thể sử dụng, phần nào chỉ có thể cách ly hoặc cần phục hồi từ backup?
7. Có lỗi truy cập hoặc giới hạn nào khiến kết quả quét chưa đầy đủ?

Không nên gộp tất cả thành một boolean như isValid. Một scan report tốt cần chỉ ra tệp nào được chấp nhận, tệp nào bị từ chối, lý do từ chối và ranh giới dữ liệu hợp lệ cuối cùng.

Quét ban đầu nên là **read-only**. Chỉ sau khi đã có báo cáo và khóa độc quyền, recovery mới thực hiện các thay đổi như truncate tail, rebuild index, publish manifest hoặc cách ly tệp. Việc tách scan khỏi repair giúp tránh sửa dữ liệu trong khi vẫn đang khám phá trạng thái.

## 2. Phân biệt tồn tại, hợp lệ và có thể sử dụng

Ba khái niệm cần được tách riêng:

- **Tồn tại:** filesystem có mục tên tương ứng.
- **Hợp lệ về cấu trúc và toàn vẹn:** nội dung có thể parse, đúng version, length và checksum.
- **Có thể sử dụng:** dữ liệu hợp lệ, đã commit, thuộc generation được chọn, thỏa bất biến nghiệp vụ và không bị một trạng thái mới hơn thay thế.

Ví dụ, một tệp record-TX42.tmp có thể chứa frame hoàn chỉnh và checksum đúng. Tuy nhiên, nếu journal chỉ có BEGIN mà chưa có PREPARED hoặc COMMIT, tệp đó chưa phải dữ liệu đã commit. Tương tự, một manifest có checksum hợp lệ nhưng tham chiếu tới một artifact bị thiếu thì snapshot không thể được sử dụng đầy đủ.

Một quy trình quét cần đưa ra trạng thái chi tiết:

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| DISCOVERED | Tệp được tìm thấy theo quy tắc tên/thư mục | Chuyển sang kiểm tra |
| STRUCTURALLY_VALID | Header, version, length và cấu trúc parse được | Kiểm tra toàn vẹn |
| INTEGRITY_VALID | Checksum/hash hợp lệ | Kiểm tra commit và quan hệ |
| COMMITTED | Có bằng chứng commit hợp lệ | Kiểm tra generation và nghiệp vụ |
| USABLE | Tất cả điều kiện của ứng dụng đều đạt | Có thể đưa vào snapshot phục hồi |
| INCOMPLETE_TAIL | Phần cuối bị cắt hoặc thiếu byte | Xem xét khôi phục prefix |
| CORRUPT | Sai cấu trúc, checksum hoặc bất biến quan trọng | Cách ly/báo lỗi |
| UNCOMMITTED | Dữ liệu hợp lệ nhưng chưa commit | Không công bố cho reader |
| UNKNOWN | Thiếu bằng chứng hoặc lỗi quét khiến kết quả chưa xác định | Giữ lại và điều tra |

Không chuyển INTEGRITY_VALID thành USABLE nếu chưa kiểm tra commit. Checksum chỉ chứng minh byte phù hợp với checksum đang lưu, không chứng minh nghiệp vụ đã quyết định sử dụng chúng.

## 3. Quét theo nhiều lớp

Một pipeline có thể chia thành các lớp:

~~~text
Thư mục kho
    |
    v
1. Khám phá đường dẫn an toàn
    |
    v
2. Kiểm tra loại tệp và giới hạn kích thước
    |
    v
3. Parse header / frame / manifest
    |
    v
4. Kiểm tra checksum và toàn vẹn
    |
    v
5. Đối chiếu journal / commit / generation
    |
    v
6. Kiểm tra bất biến nghiệp vụ
    |
    v
7. Chọn tập dữ liệu có thể sử dụng
    |
    v
Scan report + đề xuất recovery
~~~

Mỗi lớp có thể loại bỏ một ứng viên với lý do cụ thể. Nếu lớp khám phá không đọc được một thư mục, scan report phải ghi rằng kết quả chưa đầy đủ. Không thể tuyên bố kho hoàn toàn hợp lệ khi một phần cây thư mục chưa được kiểm tra.

## 4. Xác định root và phạm vi được phép quét

Bắt đầu bằng một thư mục gốc đã cấu hình rõ ràng. Chuẩn hóa đường dẫn và xác minh nó là thư mục thật theo chính sách của ứng dụng.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path validateStoreRoot(Path configuredRoot) throws IOException {
    Path root = configuredRoot.toAbsolutePath().normalize();

    if (Files.isSymbolicLink(root)) {
        throw new IOException("Thư mục gốc không được là symbolic link");
    }

    if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Thư mục lưu trữ không tồn tại hoặc không hợp lệ");
    }

    return root;
}
~~~

Chuẩn hóa bằng toAbsolutePath().normalize() giúp loại bỏ thành phần dấu chấm và dấu chấm đôi về mặt cú pháp. Nó không tự giải quyết mọi alias filesystem, junction, mount point hoặc symbolic link. Với kho dữ liệu quan trọng, cần kiểm soát quyền sở hữu và quyền ghi của thư mục gốc.

Không quét toàn bộ ổ đĩa hoặc thư mục cha tùy tiện. Giới hạn phạm vi giúp giảm rủi ro đọc nhầm dữ liệu ngoài kho, giảm thời gian startup và tránh thu thập các tệp không liên quan.

## 5. Khám phá tệp bằng Files.walkFileTree

Java NIO.2 cung cấp Files.walkFileTree để duyệt cây thư mục. Mặc định phương thức không theo symbolic link nếu không truyền FOLLOW_LINKS. Với kho dữ liệu, thường nên giữ hành vi mặc định và từ chối các symlink được phát hiện.

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.ArrayList;
import java.util.List;

final class CandidateScanner extends SimpleFileVisitor<Path> {
    private final Path root;
    private final List<Path> candidates = new ArrayList<>();
    private final List<String> errors = new ArrayList<>();

    CandidateScanner(Path root) {
        this.root = root;
    }

    @Override
    public FileVisitResult visitFile(
            Path file, BasicFileAttributes attrs) {
        if (attrs.isSymbolicLink() || !attrs.isRegularFile()) {
            return FileVisitResult.CONTINUE;
        }

        Path relative = root.relativize(file);
        if (isExpectedDataPath(relative)) {
            candidates.add(file);
        }
        return FileVisitResult.CONTINUE;
    }

    @Override
    public FileVisitResult visitFileFailed(
            Path file, IOException error) {
        errors.add(file + ": " + error.getClass().getSimpleName());
        return FileVisitResult.CONTINUE;
    }

    List<Path> candidates() {
        return List.copyOf(candidates);
    }

    List<String> errors() {
        return List.copyOf(errors);
    }

    private boolean isExpectedDataPath(Path relative) {
        String name = relative.getFileName().toString();
        return name.endsWith(".dat")
            || name.endsWith(".log")
            || name.endsWith(".manifest");
    }
}
~~~

Cách sử dụng:

~~~java
CandidateScanner scanner = new CandidateScanner(root);
Files.walkFileTree(root, scanner);

List<Path> files = new ArrayList<>(scanner.candidates());
files.sort(Comparator.comparing(
    path -> root.relativize(path).toString()
));
~~~

Đoạn mã là khung minh họa; ứng dụng cần thêm import cho Comparator và gọi scanner sau khi đã lấy khóa phù hợp hoặc đang quét một snapshot bất biến.

Trong triển khai thật, truyền giới hạn maxDepth cho walkFileTree và bổ sung bộ đếm tổng số tệp/byte. Nếu vượt ngân sách scan, dừng có kiểm soát và đánh dấu báo cáo là incomplete; không âm thầm bỏ qua phần cây chưa quét.

Không nên chấp nhận mọi file chỉ vì phần mở rộng .dat hoặc .log. Bộ lọc tên chỉ là bước khám phá ban đầu. Mỗi ứng viên vẫn phải được xác minh theo schema, magic, version và nội dung.

## 6. Không theo symbolic link và tránh path traversal

Metadata manifest hoặc journal có thể chứa đường dẫn tương đối tới artifact. Không nối trực tiếp một chuỗi chưa xác minh vào root rồi mở tệp.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path resolveArtifact(Path root, String relativeName)
        throws IOException {
    Path normalizedRoot = root.toAbsolutePath().normalize();
    Path relative = Path.of(relativeName);

    if (relative.isAbsolute()) {
        throw new IOException("Artifact path phải là đường dẫn tương đối");
    }

    Path target = normalizedRoot.resolve(relative).normalize();
    if (!target.startsWith(normalizedRoot)) {
        throw new IOException("Artifact path thoát khỏi store root");
    }

    Path current = normalizedRoot;
    for (Path part : normalizedRoot.relativize(target)) {
        current = current.resolve(part);
        if (Files.isSymbolicLink(current)) {
            throw new IOException("Không chấp nhận symbolic link trong artifact path");
        }
    }

    if (!Files.isRegularFile(target, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Artifact không phải regular file");
    }

    return target;
}
~~~

Đây là kiểm tra cần thiết nhưng không loại bỏ hoàn toàn race condition nếu một tiến trình khác có quyền thay đổi thư mục giữa lúc kiểm tra và lúc mở tệp. Với thư mục không đáng tin cậy, cần hạn chế quyền ghi, khóa thư mục và dùng cơ chế mở tương đối an toàn như SecureDirectoryStream khi provider hỗ trợ.

Không cho phép manifest chỉ định đường dẫn tuyệt đối, UNC path, drive khác hoặc đường dẫn có thành phần thoát khỏi root. Không dùng tên tệp từ payload trực tiếp để xóa hoặc ghi đè dữ liệu.

## 7. Giới hạn kích thước và số lượng ứng viên

Một file hỏng có thể khai báo length rất lớn hoặc khiến scanner phải đọc hàng triệu record. Quét phục hồi phải có giới hạn tài nguyên:

- Kích thước tối đa cho mỗi artifact.
- Kích thước tối đa cho header và metadata.
- Kích thước tối đa cho một record.
- Số lượng record hoặc artifact tối đa trong một batch.
- Độ sâu thư mục tối đa.
- Tổng số file được quét.
- Thời gian hoặc ngân sách I/O cho một lần scan.
- Giới hạn bộ nhớ khi tính checksum và parse payload.

Kiểm tra kích thước trước khi cấp phát mảng. Với file lớn, đọc theo block và tính digest theo luồng. Không dùng Files.readAllBytes cho một file có kích thước không được giới hạn.

Kích thước được đọc từ filesystem có thể thay đổi sau khi kiểm tra nếu writer vẫn hoạt động. Vì vậy, giới hạn size cần kết hợp với khóa, snapshot hoặc kiểm tra lại metadata sau khi đọc.

## 8. Xác minh tệp có thay đổi trong lúc quét không

Nếu một writer tiếp tục append trong lúc scanner đọc, scanner có thể thấy kích thước thay đổi giữa các bước. Nếu tệp bị thay thế bằng rename, đường dẫn có thể trỏ tới đối tượng khác sau lần kiểm tra đầu.

Một cách là ghi nhận thuộc tính trước và sau khi kiểm tra:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

record FileStamp(Object fileKey, long size, long modifiedMillis) {}

static FileStamp stamp(Path file) throws IOException {
    BasicFileAttributes attrs = Files.readAttributes(
        file,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
    );

    return new FileStamp(
        attrs.fileKey(),
        attrs.size(),
        attrs.lastModifiedTime().toMillis()
    );
}

static void requireUnchanged(
        FileStamp before, FileStamp after) throws IOException {
    if (before.size() != after.size()
            || before.modifiedMillis() != after.modifiedMillis()
            || (before.fileKey() != null
                && !before.fileKey().equals(after.fileKey()))) {
        throw new IOException("Tệp thay đổi trong lúc scan");
    }
}
~~~

File key có thể không được provider hỗ trợ và timestamp có độ phân giải khác nhau. So sánh stamp là một tín hiệu phát hiện thay đổi, không phải cơ chế khóa. Cách chắc chắn hơn là quét snapshot bất biến hoặc phối hợp khóa với mọi writer.

Với append-only log đang hoạt động, có thể chụp kích thước cuối tại một thời điểm đã đồng bộ với writer rồi chỉ quét tới offset đó. Không quét vượt qua high-water mark đã chốt.

## 9. Parse header và frame theo giới hạn

Sau khi chọn được ứng viên, scanner cần parse định dạng theo schema đã biết. Một frame log thường có:

~~~text
+---------+---------+----------+----------+----------+
| Magic   | Version | Length   | Sequence | Payload  |
+---------+---------+----------+----------+----------+
| 4 bytes | 2 bytes | 4 bytes  | 8 bytes  | N bytes  |
+---------+---------+----------+----------+----------+
| Checksum                                           |
+----------------------------------------------------+
~~~

Trình đọc cần:

1. Kiểm tra đủ byte header trước khi đọc.
2. Kiểm tra magic và version.
3. Kiểm tra length không âm và không vượt giới hạn.
4. Kiểm tra phép cộng offset + header + payload + checksum không overflow.
5. Kiểm tra còn đủ byte trong file.
6. Đọc đủ payload.
7. Tính lại checksum theo đúng phạm vi byte đã định nghĩa.
8. Xác minh sequence và các quy tắc record.
9. Chỉ tăng offset sau khi frame hoàn chỉnh.

Không cấp phát theo length trước khi kiểm tra giới hạn. Khi cộng offset, dùng phép kiểm tra overflow hoặc các so sánh dựa trên fileSize - offset để tránh số nguyên tràn.

## 10. Phân biệt tail bị cắt và corruption ở giữa

Append-only log có thể bị dừng khi đang ghi frame cuối. Scanner cần phân biệt hai trường hợp:

- **Incomplete tail:** EOF xảy ra giữa header, payload hoặc checksum của frame cuối.
- **Corruption ở giữa:** một frame nằm trước các frame khác có magic, version, length hoặc checksum sai.

Với incomplete tail, các frame trước đó có thể vẫn hợp lệ. Recovery có thể giữ valid prefix và cân nhắc truncate phần đuôi dưới khóa độc quyền.

Valid prefix chỉ chứng minh các frame trong prefix vượt qua kiểm tra cấu trúc và toàn vẹn. Nó chưa chắc là committed prefix: cần đối chiếu sequence với journal hoặc commit metadata trước khi công bố các record đó cho nghiệp vụ.

Với corruption ở giữa, không được tự động bỏ qua frame hỏng rồi tiếp tục đọc frame phía sau như thể sequence vẫn liên tục. Record phía sau có thể phụ thuộc vào record bị mất. Cần cách ly log, phục hồi từ backup hoặc áp dụng quy tắc sửa chữa đã được thiết kế rõ.

| Tình huống | Phân loại | Quyết định |
|---|---|---|
| EOF đúng tại ranh giới frame | CLEAN_END | Dùng các frame hợp lệ |
| EOF giữa header cuối | INCOMPLETE_TAIL | Giữ prefix, lên kế hoạch repair |
| EOF giữa payload cuối | INCOMPLETE_TAIL | Giữ prefix, lên kế hoạch repair |
| EOF trước checksum cuối | INCOMPLETE_TAIL | Giữ prefix, lên kế hoạch repair |
| Checksum sai ở frame cuối nhưng đủ byte | CORRUPT_TAIL | Không tự coi là tail bị cắt; kiểm tra chính sách |
| Checksum sai ở frame giữa | CORRUPT_MIDDLE | Dừng scan tin cậy và phục hồi từ nguồn khác |
| Length vượt giới hạn | INVALID_FORMAT | Từ chối frame; không cấp phát payload |
| Sequence bị lặp hoặc nhảy sai quy tắc | SEMANTIC_CORRUPTION | Cách ly hoặc phục hồi theo journal |

Một checksum sai ở frame cuối không tự chứng minh crash khi ghi. Nó cũng có thể là lỗi lưu trữ hoặc thay đổi dữ liệu. Không truncate mù quáng chỉ vì frame lỗi nằm cuối file.

## 11. Ví dụ đọc đủ một vùng byte

FileChannel có thể đọc theo vị trí để scanner không phải thay đổi vị trí dùng chung của channel. Hàm dưới đây đọc đúng số byte yêu cầu hoặc báo EOF:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static ByteBuffer readExactly(
        FileChannel channel, long position, int length)
        throws IOException {
    if (length < 0) {
        throw new IllegalArgumentException("length không hợp lệ");
    }

    ByteBuffer buffer = ByteBuffer.allocate(length);
    long cursor = position;

    while (buffer.hasRemaining()) {
        int count = channel.read(buffer, cursor);

        if (count < 0) {
            throw new EOFException("Frame bị cắt");
        }
        if (count == 0) {
            throw new IOException("Đọc không tiến triển");
        }

        cursor += count;
    }

    buffer.flip();
    return buffer;
}
~~~

Trước khi gọi hàm này với payload, scanner phải kiểm tra length và bảo đảm length nằm trong giới hạn. Hàm dùng mảng trong heap nên phù hợp với vùng nhỏ đã được giới hạn. Với payload lớn, dùng buffer có kích thước cố định và streaming digest.

Không dùng một ByteBuffer dùng chung giữa nhiều thread nếu không có khóa. Mỗi scanner hoặc mỗi thao tác đọc nên sở hữu buffer riêng.

## 12. Kiểm tra checksum và hash

Checksum giúp phát hiện lỗi ngẫu nhiên trong quá trình ghi hoặc lưu trữ. Hash mạnh như SHA-256 giúp định danh nội dung và so sánh artifact. HMAC hoặc chữ ký số cần thiết nếu phải xác thực dữ liệu trước nguy cơ bị sửa có chủ đích.

Một checksum record thường bao phủ:

- Magic và version.
- Length.
- Sequence hoặc transaction ID.
- Payload.

Nếu checksum chỉ bao phủ payload, attacker hoặc lỗi ghi có thể làm thay đổi header mà checksum vẫn khớp. Phạm vi checksum phải được quy định trong format và không thay đổi ngầm giữa các version.

Không so sánh checksum dạng chuỗi tùy ý mà không chuẩn hóa encoding và độ dài. Nếu dùng HMAC để xác thực, phải quản lý khóa tách khỏi thư mục dữ liệu; không lưu secret cạnh chính dữ liệu cần xác thực.

## 13. Xác minh manifest và quan hệ giữa artifact

Một snapshot nhiều tệp chỉ hợp lệ nếu mọi artifact được manifest tham chiếu đều hợp lệ và thuộc cùng một generation.

Ví dụ manifest:

~~~text
snapshotGeneration: 84
transactionId: TX-84
artifacts:
  - path: objects/user-g84.dat
    generation: 84
    length: 1024
    checksum: ...
  - path: objects/roles-g84.dat
    generation: 84
    length: 512
    checksum: ...
  - path: objects/index-g84.dat
    generation: 84
    length: 256
    checksum: ...
~~~

Scanner cần xác minh:

- Manifest parse hoàn chỉnh và có version hỗ trợ.
- Generation và transaction ID hợp lệ.
- Mỗi đường dẫn nằm trong root.
- Mọi artifact tồn tại và đúng loại tệp.
- Length và checksum khớp.
- Generation bên trong artifact khớp manifest.
- Không có hai entry cùng trỏ tới một đường dẫn theo cách format cấm.
- Các quan hệ nghiệp vụ giữa artifact vẫn đúng.

Nếu một artifact thiếu, không chọn snapshot đó chỉ vì hai artifact còn lại hợp lệ. Có thể dùng snapshot generation trước đó nếu tất cả artifact của nó vẫn còn và được xác minh.

## 14. Xác minh trạng thái commit

Một file hợp lệ về cấu trúc và checksum vẫn có thể chưa được commit. Scanner phải đối chiếu journal hoặc commit manifest theo giao thức của kho.

| Journal | Artifact | Kết luận |
|---|---|---|
| BEGIN, không PREPARED | Một phần staging | Giao dịch chưa hoàn tất |
| PREPARED, không COMMIT | Đủ artifact, checksum đúng | Prepared nhưng chưa commit |
| COMMIT hợp lệ | Đủ artifact, checksum đúng | Ứng viên committed |
| COMMIT hợp lệ | Thiếu artifact | Committed data corruption |
| ABORT hợp lệ | Staging còn sót | Không sử dụng; có thể cleanup |
| Journal tail chưa hoàn chỉnh | COMMIT cuối có thể bị cắt | Chưa có bằng chứng commit hợp lệ |

Không suy ra commit từ việc artifact đã được rename vào thư mục objects. Chỉ dùng điểm commit đã được giao thức xác định, chẳng hạn COMMIT record đã force hoặc commit manifest bất biến hợp lệ.

Nếu không thể đọc journal do permission error hoặc I/O error, trạng thái giao dịch là UNKNOWN. Không biến lỗi truy cập thành kết luận rằng transaction chưa commit.

## 15. Chọn generation có thể sử dụng

Có thể tồn tại nhiều snapshot hợp lệ về cấu trúc. Scanner cần chọn một generation theo quy tắc commit và quan hệ cha-con:

1. Đọc journal hoặc manifest commit.
2. Xác định các generation đã commit.
3. Sắp xếp theo sequence/generation được giao thức quy định.
4. Kiểm tra artifact của từng generation.
5. Xác minh base generation hoặc parent generation.
6. Chọn generation mới nhất có đủ bằng chứng và toàn bộ artifact hợp lệ.
7. Nếu generation mới nhất bị hỏng, áp dụng chính sách phục hồi đã định nghĩa thay vì tự động hạ cấp mà không cảnh báo.

Không chọn generation chỉ bằng cách sort tên file hoặc timestamp. Tên snapshot-999 có thể tồn tại nhưng chưa commit. Generation mới hơn cũng có thể là bản thử nghiệm hoặc dữ liệu staging.

Nếu generation mới nhất có COMMIT hợp lệ nhưng artifact bị thiếu, đây là corruption sau commit. Dùng snapshot cũ có thể giúp dịch vụ khởi động ở chế độ degraded, nhưng phải báo rõ dữ liệu mới nhất bị mất và ghi nhận recovery point đã chọn.

## 16. Kiểm tra bất biến nghiệp vụ

Checksum và parse thành công chưa chứng minh dữ liệu có ý nghĩa nghiệp vụ. Scanner có thể cần kiểm tra:

- ID trong record khớp khóa trong tên tệp hoặc manifest.
- Foreign key tham chiếu tới record tồn tại.
- Số lượng entry trong index khớp số record.
- Generation của các tệp liên quan giống nhau.
- Sequence không bị lặp hoặc giảm ngoài quy tắc.
- Trạng thái giao dịch không có chuyển đổi bất hợp lệ.
- Tổng số hoặc checksum tổng của snapshot khớp manifest.
- Giá trị nằm trong miền hợp lệ của schema.

Các kiểm tra nghiệp vụ nên tách khỏi parser byte. Parser trả object có cấu trúc; validator kiểm tra quan hệ và bất biến. Nhờ đó, lỗi format và lỗi logic có mã phân loại riêng.

Không tự sửa một bất biến nghiệp vụ bằng cách đoán giá trị. Nếu index không khớp dữ liệu nguồn, có thể rebuild index nếu index là dữ liệu dẫn xuất; nếu hai tệp đều là nguồn dữ liệu chính, cần quy tắc giải quyết xung đột đã được thiết kế.

## 17. Scan report phải giải thích được quyết định

Kết quả scan nên được lưu trong một đối tượng báo cáo hoặc log vận hành có cấu trúc.

Một báo cáo có thể gồm:

| Trường | Nội dung |
|---|---|
| scanId | Mã lần quét |
| startedAt / completedAt | Thời gian bắt đầu và kết thúc |
| storeGeneration | Generation hoặc high-water mark đã chụp |
| filesDiscovered | Số tệp được phát hiện |
| filesValidated | Số tệp đã kiểm tra hết |
| recordsValid | Số record hợp lệ |
| recordsRejected | Số record bị từ chối |
| incompleteTailOffset | Offset bắt đầu tail chưa hoàn chỉnh |
| committedGeneration | Generation commit mới nhất tìm thấy |
| selectedGeneration | Generation được chọn sử dụng |
| warnings | Cảnh báo và giới hạn |
| errors | Lỗi khiến scan không đầy đủ |
| decision | READY, DEGRADED, RECOVERY_REQUIRED hoặc STOP |

Không ghi payload nhạy cảm vào scan report. Ghi đường dẫn tương đối, transaction ID, sequence, offset và mã lỗi đủ để điều tra.

Nếu có lỗi permission hoặc I/O khi duyệt một thư mục quan trọng, scan report phải đánh dấu scan incomplete. Không trả READY chỉ vì các tệp đã đọc đều hợp lệ.

## 18. Phân biệt lỗi và cảnh báo

Một chính sách rõ ràng giúp startup quyết định có thể phục vụ hay không:

| Kết quả | Mức độ | Hành động gợi ý |
|---|---|---|
| Tệp tạm của giao dịch ABORTED còn sót | Warning | Dọn sau khi xác nhận không được tham chiếu |
| Tail cuối chưa hoàn chỉnh, prefix hợp lệ | Recovery required | Lên kế hoạch truncate dưới khóa độc quyền |
| Tệp cũ không được tham chiếu | Informational | Giữ theo retention hoặc cleanup |
| Một snapshot cũ hợp lệ, snapshot mới nhất chưa commit | Warning/Recovery | Dùng snapshot committed gần nhất theo chính sách |
| Artifact của snapshot COMMITTED bị thiếu | Critical | Không công bố snapshot; phục hồi backup/replica |
| Journal corruption ở giữa | Critical | Dừng tự động recovery hoặc dùng nguồn tin cậy |
| Permission error trên thư mục quan trọng | Critical/Unknown | Không tuyên bố scan đầy đủ |
| Symlink trỏ ra ngoài root | Security finding | Từ chối artifact và ghi nhận |
| Version format mới hơn ứng dụng hỗ trợ | Unsupported | Không ghi đè hoặc tự chuyển đổi dữ liệu |

Không phải mọi warning đều buộc dừng dịch vụ. Tuy nhiên, lỗi làm mất bằng chứng commit hoặc tính toàn vẹn của snapshot cần được xử lý như lỗi nghiêm trọng.

## 19. Cách ly dữ liệu đáng ngờ

Khi cần giữ lại file hỏng để điều tra, có thể chuyển vào thư mục quarantine. Cần thực hiện dưới khóa và lưu metadata về lý do, scan ID, đường dẫn gốc, checksum nếu đọc được và thời điểm cách ly.

Không tự động xóa file chỉ vì parser báo lỗi. Có thể cần dữ liệu đó để phân tích sự cố hoặc phục hồi thủ công.

Quarantine không nên nằm trong cùng tập đường dẫn mà scanner coi là dữ liệu đang hoạt động. Đặt tên và thư mục rõ ràng để lần scan tiếp theo không lặp lại lỗi trên cùng artifact.

Nếu dữ liệu có thể chứa thông tin nhạy cảm, quyền truy cập quarantine cần được giới hạn tương tự hoặc chặt hơn kho chính.

## 20. Khi nào được truncate hoặc sửa dữ liệu?

Scan chỉ xác định phần nào hợp lệ và đề xuất hành động. Repair là một bước riêng.

Có thể truncate tail của append-only log khi:

- Parser xác định rõ offset cuối cùng của frame hoàn chỉnh.
- Journal/format cho phép bỏ phần đuôi chưa hoàn chỉnh.
- Đã lấy khóa writer độc quyền.
- Đã ghi nhận scan report và có backup/quy trình lưu bằng chứng theo chính sách.
- Không có record commit hợp lệ nằm sau offset đó.
- Sau truncate, gọi force theo yêu cầu độ bền.

Không truncate khi:

- Lỗi checksum xảy ra ở giữa log.
- Journal state chưa xác định.
- Có writer khác đang append.
- Không biết offset nào là ranh giới record.
- Tệp thuộc snapshot COMMITTED và chưa có nguồn phục hồi.

Nếu cần sửa index hoặc cache dẫn xuất, rebuild từ nguồn dữ liệu đã xác minh thường an toàn hơn sửa từng entry bằng phỏng đoán.

## 21. Quét đồng thời với tiến trình ghi

Một scanner có thể nhìn thấy dữ liệu đang thay đổi nếu không phối hợp với writer.

Các lựa chọn:

- **Dừng writer:** dùng cho startup recovery trước khi nhận request.
- **Khóa đọc/ghi:** scanner lấy read lock hoặc khóa kho theo giao thức; writer cần write lock.
- **FileLock:** phối hợp các tiến trình trên cùng filesystem.
- **Snapshot bất biến:** writer tạo generation mới; scanner chỉ đọc generation đã commit và không bị sửa.
- **High-water mark:** với append log, writer chốt offset cuối đã ghi/commit và scanner chỉ đọc tới offset đó.

Một khóa JVM không ngăn tiến trình khác. Một FileLock không tự tạo snapshot của nhiều tệp. Với nhiều tiến trình, cần khóa sidecar ổn định và mọi thành phần phải tuân thủ cùng giao thức.

Nếu scanner chạy trong khi file có thể bị thay thế, cần xác minh file identity hoặc dùng snapshot manifest đã mở. Không dựa vào một lần gọi Files.exists trước khi mở file.

## 22. Ví dụ pipeline xác minh ứng viên

Một pipeline có thể mô tả bằng các bước tách biệt:

~~~java
enum ValidationState {
    DISCOVERED,
    STRUCTURALLY_VALID,
    INTEGRITY_VALID,
    COMMITTED,
    USABLE,
    INCOMPLETE_TAIL,
    CORRUPT,
    UNCOMMITTED,
    UNKNOWN
}

record ValidationResult(
    Path relativePath,
    ValidationState state,
    long validBytes,
    String reason
) {}

static ValidationResult validateCandidate(
        Path root, Path candidate) {
    try {
        Path relative = root.relativize(candidate);

        if (!Files.isRegularFile(
                candidate, LinkOption.NOFOLLOW_LINKS)) {
            return new ValidationResult(
                relative, ValidationState.CORRUPT, 0,
                "Không phải regular file"
            );
        }

        long size = Files.size(candidate);
        if (size > MAX_ARTIFACT_BYTES) {
            return new ValidationResult(
                relative, ValidationState.CORRUPT, 0,
                "Vượt giới hạn kích thước"
            );
        }

        ParsedArtifact parsed = parseAndVerify(candidate);

        if (!parsed.structureValid()) {
            return new ValidationResult(
                relative, ValidationState.CORRUPT,
                parsed.validBytes(), parsed.reason()
            );
        }

        if (!parsed.checksumValid()) {
            return new ValidationResult(
                relative, ValidationState.CORRUPT,
                parsed.validBytes(), "Checksum không khớp"
            );
        }

        return new ValidationResult(
            relative, ValidationState.INTEGRITY_VALID,
            parsed.validBytes(), "Chờ đối chiếu commit metadata"
        );
    } catch (IOException ex) {
        return new ValidationResult(
            root.relativize(candidate),
            ValidationState.UNKNOWN,
            0,
            ex.getClass().getSimpleName()
        );
    }
}
~~~

Đây là pseudocode gần với Java; các kiểu ParsedArtifact và hằng MAX_ARTIFACT_BYTES là thành phần do ứng dụng định nghĩa. Trạng thái INTEGRITY_VALID chưa phải USABLE. Một bước tiếp theo phải đối chiếu transaction ID, generation và commit record, sau đó kiểm tra bất biến nghiệp vụ.

Không trả chi tiết exception có thể chứa đường dẫn nhạy cảm hoặc thông tin hệ thống cho caller bên ngoài. Ghi log nội bộ có kiểm soát và đưa mã lỗi ổn định vào scan report.

## 23. Kiểm thử scanner và recovery

Kiểm thử cần bao phủ cả dữ liệu hợp lệ lẫn dữ liệu có hình dạng bất thường.

| Tình huống | Cách tạo | Kết quả cần xác nhận |
|---|---|---|
| Tệp hợp lệ | Tạo artifact theo schema | STRUCTURALLY_VALID và INTEGRITY_VALID |
| Sai magic | Thay byte đầu | CORRUPT |
| Version không hỗ trợ | Ghi version mới hơn | UNSUPPORTED, không ghi đè |
| Length âm hoặc quá lớn | Sửa header | Từ chối trước khi cấp phát |
| Frame cuối bị cắt | Cắt file ở giữa payload | INCOMPLETE_TAIL với offset đúng |
| Checksum sai ở giữa | Thay byte một frame giữa | Dừng tin cậy hoặc quarantine |
| Checksum sai ở tail đủ byte | Thay byte frame cuối | CORRUPT_TAIL, không tự truncate |
| Symlink | Tạo link trong store | Không theo link, ghi security finding |
| Path traversal | Manifest chứa ../ ngoài root | Từ chối đường dẫn |
| File biến đổi khi scan | Writer thay đổi file trong test | Phát hiện stamp đổi hoặc khóa ngăn thay đổi |
| Permission denied | Thu hồi quyền thư mục test | Scan report đánh dấu incomplete |
| Snapshot thiếu artifact | Xóa một file được manifest tham chiếu | Không chọn snapshot đó |
| Generation không khớp | Trộn artifact nhiều generation | Từ chối snapshot |
| Record hợp lệ nhưng chưa commit | Bỏ COMMIT record | UNCOMMITTED |
| Journal corruption | Sửa frame ở giữa journal | Dừng recovery tự động |
| Quá nhiều file | Tạo số lượng vượt giới hạn | Scan dừng có kiểm soát và báo limit |
| Tệp rất lớn | Tạo file vượt max size | Từ chối trước khi nạp vào heap |

Dùng thư mục test riêng và dữ liệu tổng hợp. Không thử truncate, xóa hoặc sửa trên kho production. Dùng fault injection để tạo partial write và thay đổi metadata một cách lặp lại được.

## 24. Vận hành và quan sát

Các chỉ số hữu ích:

- Số file được khám phá.
- Số file được parse và xác minh.
- Số record hợp lệ.
- Số record bị từ chối theo từng nguyên nhân.
- Số tail incomplete và offset bắt đầu.
- Số artifact thiếu hoặc checksum mismatch.
- Generation commit mới nhất và generation được chọn.
- Số orphan staging và file quarantine.
- Thời gian scan theo từng thư mục và tổng thời gian.
- Số lỗi permission, I/O và unsupported version.
- Trạng thái cuối READY, DEGRADED, RECOVERY_REQUIRED hoặc STOP.

Scan report nên có scan ID và generation/high-water mark để có thể so sánh giữa các lần chạy. Không đưa nội dung payload hoặc secret vào metric.

Nếu scanner chọn generation cũ hơn generation commit mới nhất, phải ghi rõ lý do và cảnh báo về dữ liệu bị thiếu hoặc corruption. Không che giấu downgrade trong log thông thường.

## 25. Quy trình startup đề xuất

Một quy trình startup có thể là:

1. Mở root và xác minh quyền, loại tệp, cấu hình.
2. Lấy khóa độc quyền startup/recovery.
3. Chốt snapshot hoặc high-water mark cần quét.
4. Khám phá file ứng viên với giới hạn độ sâu và số lượng.
5. Parse header, frame, manifest và journal.
6. Kiểm tra length, checksum, hash và version.
7. Dựng transaction state và xác minh commit.
8. Kiểm tra quan hệ generation và bất biến nghiệp vụ.
9. Tạo scan report có phân loại và lý do.
10. Chọn snapshot có thể sử dụng theo chính sách.
11. Thực hiện repair riêng nếu được phép và có đủ bằng chứng.
12. Force các thay đổi repair cần thiết.
13. Mở kho cho reader/writer theo manifest đã chọn.
14. Nhả khóa startup khi trạng thái đã ổn định.

Nếu có corruption nghiêm trọng, thiếu artifact đã commit hoặc journal không thể xác minh, không mở kho ở chế độ ghi bình thường. Có thể cung cấp chế độ chỉ đọc hoặc chế độ degraded nếu nghiệp vụ cho phép và trạng thái được công bố rõ ràng.

## 26. Những nguyên tắc cần giữ trong mã nguồn

- Tách khám phá, parse, kiểm tra toàn vẹn, kiểm tra commit và kiểm tra nghiệp vụ.
- Quét trong một root đã xác định, không theo symbolic link ngoài ý muốn.
- Kiểm tra path traversal trước khi mở artifact từ manifest.
- Giới hạn số file, độ sâu, kích thước, length và bộ nhớ.
- Đọc đủ byte và xử lý EOF ở giữa frame.
- Phân biệt incomplete tail với corruption ở giữa log.
- Không coi checksum đúng là bằng chứng commit.
- Không chọn snapshot nếu thiếu một artifact được tham chiếu.
- Không dùng timestamp hoặc thứ tự tên file làm nguồn sự thật commit.
- Quét read-only trước, repair sau dưới khóa độc quyền.
- Dùng generation hoặc high-water mark để có phạm vi scan nhất quán.
- Báo scan incomplete khi có lỗi truy cập.
- Giữ lại dữ liệu không rõ trạng thái; không cleanup theo phỏng đoán.
- Ghi scan report có lý do, offset và transaction ID.
- Kiểm thử bằng dữ liệu lỗi, partial write và crash được mô phỏng.
- Chỉ công bố dữ liệu đã vượt qua tất cả lớp xác minh cần thiết.

Quét phục hồi là quá trình thu thập bằng chứng để xác định dữ liệu nào còn có thể sử dụng. Tệp phải vượt qua kiểm tra cấu trúc và toàn vẹn; record phải thuộc giao dịch đã commit; các artifact phải tạo thành một generation nhất quán và thỏa bất biến nghiệp vụ. Khi scanner tách rõ các lớp này, ghi lại lý do cho từng quyết định và chỉ repair sau khi đã chốt trạng thái dưới khóa phù hợp, ứng dụng có thể phục hồi có kiểm soát thay vì chọn dữ liệu chỉ vì nó còn tồn tại trên đĩa.

