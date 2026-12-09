# Kiểm tra trạng thái thực sau khi kết quả đổi tên không rõ ràng

Ghi thay thế an toàn thường gồm các bước: tạo tệp tạm, ghi nội dung mới, đồng bộ dữ liệu, rồi đổi tên tệp tạm thành tệp đích. Trong điều kiện bình thường, lời gọi đổi tên trả về thành công hoặc ném ngoại lệ. Nhưng khi tiến trình bị dừng, máy mất kết nối với hệ thống tệp mạng, hoặc lỗi xảy ra đúng lúc công bố, bên gọi có thể không biết phiên bản mới đã trở thành tệp đích hay chưa.

Trong tình huống đó, **không được kết luận rằng đổi tên thất bại chỉ vì nhận IOException**, và cũng không được kết luận thành công chỉ vì tệp tạm biến mất. Cần kiểm tra trạng thái thực của cả tệp đích và tệp tạm, đối chiếu với định danh của phiên bản cũ và phiên bản mới, rồi mới quyết định tiếp tục, xác nhận đã commit hay dừng để phục hồi.

Bài học này tập trung vào cách thiết kế quy trình reconciliation sau kết quả move không rõ ràng trong Java. Mục tiêu là để ứng dụng có thể khởi động lại, kiểm tra lại trạng thái mà không ghi đè nhầm dữ liệu mới hơn, không xóa nhầm bản duy nhất còn hợp lệ và không áp dụng một thay đổi hai lần.

## 1. Vì sao kết quả đổi tên có thể không rõ ràng?

Một thao tác thay thế có thể gặp nhiều thời điểm lỗi:

1. Tệp tạm đã được tạo nhưng chưa ghi xong.
2. Tệp tạm đã ghi xong nhưng chưa được đồng bộ.
3. Tệp tạm đã được force nhưng chưa gọi move.
4. Move đã thay đổi tên trong hệ thống tệp, nhưng tiến trình bị dừng trước khi ghi nhận kết quả.
5. Hệ thống tệp hoặc kết nối trả về lỗi trong khi phía ứng dụng không xác định được thao tác đã được thực hiện tới đâu.
6. Move trả về bình thường, nhưng máy mất điện trước khi metadata thư mục được lưu bền vững theo yêu cầu của nền tảng.

Trường hợp thứ tư và thứ năm đặc biệt quan trọng: ứng dụng có thể mất phản hồi về kết quả, trong khi trạng thái lưu trữ đã thay đổi. Khi tiến trình khởi động lại, nó cần quan sát filesystem thay vì dựa vào biến trong bộ nhớ hoặc thông tin exception cũ.

Một tình huống điển hình:

~~~text
Trước khi thay thế:
  settings.json          -> phiên bản cũ
  settings.json.op-42    -> phiên bản mới đã ghi xong

Ứng dụng gọi move(temp, target).
Kết quả phía caller: IOException hoặc mất phản hồi.

Sau đó có thể quan sát:
  A. settings.json          -> phiên bản mới
     settings.json.op-42    -> không còn

  B. settings.json          -> phiên bản cũ
     settings.json.op-42    -> phiên bản mới

  C. settings.json          -> không tồn tại
     settings.json.op-42    -> phiên bản mới

  D. settings.json          -> nội dung không khớp cũ hoặc mới
     settings.json.op-42    -> trạng thái bất kỳ
~~~

Các trạng thái A, B, C và D đòi hỏi cách xử lý khác nhau. Chỉ kiểm tra tên tệp có tồn tại hay không là chưa đủ.

## 2. Phân biệt atomicity, kết quả API và durability

Ba khái niệm cần được tách biệt:

- **Atomicity của move:** nếu provider hỗ trợ atomic move, thay đổi tên được quan sát như một thao tác nguyên tử theo ngữ nghĩa của hệ thống tệp. Người đọc không nhìn thấy một trạng thái trung gian kiểu sao chép nửa tệp trong namespace.
- **Kết quả API:** lời gọi Files.move trả về bình thường hoặc ném ngoại lệ. Kết quả này là phản hồi của lần gọi trong tiến trình hiện tại.
- **Durability:** thay đổi có còn tồn tại sau crash hoặc mất điện hay không. Điều này phụ thuộc đồng bộ dữ liệu, metadata thư mục, hệ thống tệp, thiết bị và cấu hình lưu trữ.

Atomic move không tự động đồng nghĩa với durability. Một move trả về bình thường không chứng minh mọi metadata liên quan đã được ghi bền vững trước mọi dạng mất điện. Ngược lại, khi caller nhận exception hoặc mất phản hồi, không thể chỉ từ exception suy ra trạng thái cuối của cả hai đường dẫn.

Trong Java NIO, nếu dùng StandardCopyOption.ATOMIC_MOVE, các tùy chọn move khác bị bỏ qua theo hợp đồng API. Nếu đích đã tồn tại, provider quyết định thao tác thay thế hay thất bại. Vì vậy, không nên cho rằng kết hợp ATOMIC_MOVE với REPLACE_EXISTING có cùng hành vi trên mọi provider. Phải kiểm thử hệ thống tệp triển khai và thiết kế cách kiểm tra trạng thái sau move.

Với move không nguyên tử, tài liệu API cảnh báo trạng thái của các tệp sau khi IOException xảy ra không được xác định. Do đó, không được giả định nguồn vẫn còn nguyên, đích chưa thay đổi hoặc chỉ một trong hai đường dẫn tồn tại. Reconciliation phải quan sát cả hai đường dẫn và xác minh nội dung.

Nếu atomic move không được hỗ trợ, Java có thể ném AtomicMoveNotSupportedException. Ứng dụng cần một chính sách rõ ràng: dừng và giữ phiên bản cũ, dùng một giao thức công bố khác đã được thiết kế, hoặc chấp nhận một phương án yếu hơn sau khi đánh giá. Không nên âm thầm chuyển sang copy rồi delete và vẫn tuyên bố thao tác nguyên tử.

## 3. Ghi nhận danh tính của phiên bản trước và phiên bản mới

Để biết một tệp hiện tại là phiên bản nào, cần có thông tin đối chiếu. Trước khi bắt đầu thay thế, hãy ghi nhận:

- **operationId:** định danh duy nhất của lần thay thế, chẳng hạn UUID.
- **targetPath:** đường dẫn đích đã chuẩn hóa.
- **tempPath:** tên tệp tạm riêng cho operationId.
- **oldGeneration:** generation hoặc phiên bản hiện hành trước khi thay thế.
- **newGeneration:** generation dự kiến của nội dung mới.
- **oldDigest:** checksum của nội dung cũ nếu có.
- **newDigest:** checksum mong đợi của nội dung mới.
- **expectedTargetState:** đích đang tồn tại hay chưa tại thời điểm bắt đầu.

Generation nên được ghi bên trong nội dung hoặc trong metadata manifest được bảo vệ theo cùng giao thức. Checksum giúp xác minh byte thực tế. Có thể dùng cả hai: generation cho biết danh tính logic, checksum xác nhận nội dung tương ứng.

Không nên chỉ dùng tên tệp tạm làm bằng chứng. Tệp có thể bị dọn dẹp, đổi tên, tạo lại hoặc trùng tên sau một lần chạy khác. Tên tạm nên chứa operationId và được liên kết với một operation record.

Ví dụ cấu trúc operation record:

~~~json
{
  "operationId": "op-42",
  "target": "data/settings.json",
  "temporary": "data/.settings.json.op-42.pending",
  "oldGeneration": 41,
  "newGeneration": 42,
  "oldSha256": "digest-of-generation-41",
  "newSha256": "digest-of-generation-42",
  "state": "PREPARED"
}
~~~

Đây là dữ liệu minh họa. Trong hệ thống thực tế, operation record phải có version, checksum hoặc cơ chế phát hiện hỏng, quy tắc ghi bền vững và đường dẫn tương đối an toàn dưới root đã cấu hình.

## 4. Trình tự thay thế có thể phục hồi

Một giao thức có thể tổ chức theo các trạng thái:

~~~text
NEW
 |
 v
PREPARED  -- đã ghi ý định, operationId và digest
 |
 v
TEMP_WRITTEN -- đã ghi xong tệp tạm
 |
 v
TEMP_FORCED -- đã force nội dung tệp tạm
 |
 v
MOVE_ATTEMPTED
 |
 +----> COMMITTED -- target đã được xác minh là phiên bản mới
 |
 +----> NEEDS_RECONCILIATION -- chưa thể kết luận
                 |
                 +----> COMMITTED
                 +----> RETRYABLE
                 +----> CONFLICT / MANUAL_RECOVERY
~~~

Các trạng thái trong operation record là gợi ý cho giao thức của ứng dụng. Việc ghi operation record cũng là một thao tác lưu trữ và có thể gặp kết quả không rõ ràng; nó phải có framing, generation, checksum hoặc một journal có thể quét và phục hồi.

Trình tự cơ bản:

1. Lấy khóa độc quyền cho tài nguyên đích hoặc operation.
2. Đọc trạng thái đích hiện tại và xác định oldGeneration/oldDigest.
3. Tạo tên tệp tạm duy nhất trong cùng thư mục với đích.
4. Ghi toàn bộ nội dung mới, gồm newGeneration và checksum hoặc metadata xác minh.
5. Gọi FileChannel.force(true) trên tệp tạm theo yêu cầu độ bền.
6. Ghi operation state cho biết đã sẵn sàng công bố.
7. Gọi Files.move với chính sách move đã chọn.
8. Dù move trả về bình thường hay ném lỗi, kiểm tra trạng thái thực khi cần xác nhận kết quả.
9. Chỉ đánh dấu COMMITTED khi target được xác minh chứa đúng phiên bản mới.
10. Dọn tệp tạm hoặc operation record sau khi trạng thái commit được ghi nhận an toàn theo giao thức.

Giữ khóa trong toàn bộ đoạn kiểm tra, move và reconciliation giúp ngăn một writer hợp tác khác thay đổi target giữa lúc quan sát và quyết định. Nếu tiến trình chết, khóa hệ điều hành thường được giải phóng khi channel đóng; tiến trình phục hồi lấy lại khóa rồi kiểm tra trạng thái từ đầu.

## 5. Không dùng Files.exists làm bằng chứng duy nhất

Files.exists(path) có thể trả về false khi đường dẫn không tồn tại hoặc khi sự tồn tại không thể xác định. Vì thế, false không luôn có nghĩa là tệp chắc chắn không tồn tại. Tương tự, việc gọi exists rồi mới move hoặc mở tệp tạo ra khoảng thời gian mà filesystem có thể thay đổi.

Khi reconciliation, nên đọc thuộc tính và phân biệt rõ:

- NoSuchFileException: đường dẫn không được tìm thấy tại thời điểm thao tác.
- AccessDeniedException: không đủ quyền để xác định hoặc đọc trạng thái.
- IOException khác: lỗi I/O; trạng thái chưa xác định.
- Đối tượng tồn tại nhưng không phải tệp thường: trạng thái bất ngờ cần xử lý.

Ví dụ đọc thuộc tính mà không đi theo symbolic link:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static BasicFileAttributes readRegularFileAttributes(Path path)
        throws IOException {
    BasicFileAttributes attrs;
    try {
        attrs = Files.readAttributes(
                path,
                BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS);
    } catch (NoSuchFileException e) {
        return null;
    }

    if (!attrs.isRegularFile()) {
        throw new IOException("Đường dẫn không phải tệp thường: " + path);
    }
    return attrs;
}
~~~

Ví dụ trả về null chỉ cho trường hợp NoSuchFileException. Các lỗi quyền hoặc I/O khác được truyền lên để caller đánh dấu trạng thái UNKNOWN. Không chuyển AccessDeniedException thành MISSING vì có thể dẫn đến tạo mới hoặc xóa nhầm dữ liệu.

Kiểm tra thuộc tính rồi mở tệp vẫn có thể gặp TOCTOU nếu đối tượng thay đổi giữa hai bước. Khóa chỉ bảo vệ khi mọi writer cùng tuân thủ; quyền thư mục và chính sách vận hành cũng cần ngăn thay đổi không được kiểm soát.

## 6. Xác minh nội dung bằng generation và digest

Khi cần xác định target có phải phiên bản mới hay không, có thể kiểm tra:

1. Đối tượng là tệp thường, không phải symbolic link hoặc thư mục.
2. Header hoặc manifest chứa đúng newGeneration.
3. Kích thước nằm trong miền mong đợi.
4. Checksum của toàn bộ nội dung khớp newDigest.

Kích thước và timestamp hữu ích như bộ lọc nhanh, nhưng không chứng minh nội dung đúng. Hai phiên bản khác nhau có thể có cùng kích thước; timestamp có thể được khôi phục hoặc có độ phân giải thấp.

Nếu tệp lớn, tính SHA-256 phải đọc toàn bộ byte và có thể tốn I/O. Có thể giảm chi phí bằng cách lưu generation trong header và checksum được xác thực trong manifest, nhưng manifest phải được bảo vệ bởi giao thức commit riêng. Khi dữ liệu quan trọng, xác minh digest đầy đủ trước khi xác nhận commit.

Ví dụ tính SHA-256 theo luồng:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(Path path) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("JDK thiếu SHA-256", e);
    }

    byte[] buffer = new byte[64 * 1024];
    try (InputStream input = Files.newInputStream(path)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }
    return digest.digest();
}
~~~

Khi so sánh digest dạng byte, dùng MessageDigest.isEqual:

~~~java
boolean matches = MessageDigest.isEqual(
        sha256(target),
        expectedNewDigest);
~~~

Đoạn so sánh chỉ có ý nghĩa nếu target không bị thay đổi trong lúc hash hoặc sau khi xác minh trước khi ứng dụng công bố trạng thái. Hãy giữ khóa, dùng tệp bất biến hoặc kiểm tra generation lại trong quy trình có kiểm soát.

## 7. Bảng quyết định khi move có kết quả không rõ ràng

Sau khi lấy khóa phục hồi, đọc trạng thái target và temp, rồi đối chiếu với oldDigest và newDigest đã lưu trong operation record:

| Target | Temp | Diễn giải | Hành động |
|---|---|---|---|
| Khớp newDigest | Không tồn tại | Phiên bản mới đã ở đích | Xác nhận COMMITTED |
| Khớp newDigest | Khớp newDigest | Đích mới đã công bố, còn bản tạm dư | Xác nhận COMMITTED; dọn temp sau khi ghi nhận commit |
| Khớp oldDigest | Khớp newDigest | Move chưa được quan sát là commit | Có thể retry sau khi xác minh operation vẫn hiện hành |
| Khớp oldDigest | Không tồn tại | Phiên bản cũ vẫn ở đích, temp không còn | Không đánh dấu thành công; tạo lại temp nếu còn nguồn dữ liệu đáng tin cậy |
| Không tồn tại | Khớp newDigest, trước đó target vốn chưa có | Có thể tiếp tục công bố lần đầu | Retry dưới khóa sau khi xác minh operation |
| Không tồn tại | Khớp newDigest, trước đó target có oldDigest | Trạng thái bất thường; bản cũ đã mất khỏi đường dẫn | Phục hồi từ backup hoặc quy trình recovery đã định nghĩa |
| Khác cả oldDigest và newDigest | Bất kỳ | Có writer khác, sai target hoặc hỏng dữ liệu | Dừng, giữ bằng chứng và báo conflict |
| Không đọc được trạng thái | Bất kỳ | UNKNOWN do quyền hoặc I/O | Không retry, không cleanup; thử lại theo chính sách hoặc yêu cầu can thiệp |

Bảng này giả định digest được xác minh đầy đủ và khóa ngăn writer hợp tác khác thay đổi hai đường dẫn trong lúc kiểm tra. Nếu có nhiều operation nối tiếp, cần so sánh thêm generation để không retry một thao tác đã bị thao tác mới hơn thay thế.

Không nên quyết định chỉ từ sự tồn tại:

- Target tồn tại có thể là phiên bản cũ, phiên bản mới hoặc một tệp khác.
- Temp biến mất có thể do move, cleanup, xóa ngoài ý muốn hoặc một thao tác khác.
- Cả target và temp cùng tồn tại có thể là bản sao, xung đột hoặc kết quả của một move không nguyên tử.
- Cả hai cùng vắng mặt là tình trạng cần phục hồi, không phải bằng chứng rằng dữ liệu chưa từng tồn tại.

## 8. Mã hóa kết quả quan sát thành trạng thái rõ ràng

Một lớp reconciliation nên biểu diễn trạng thái quan sát riêng với trạng thái operation:

~~~java
enum ProbeKind {
    MISSING,
    REGULAR_FILE,
    OTHER
}

enum ReconcileOutcome {
    COMMITTED,
    READY_TO_RETRY,
    READY_TO_PUBLISH,
    TEMPORARY_MISSING,
    CONFLICT
}

final class FileProbe {
    final ProbeKind kind;
    final byte[] digest;

    FileProbe(ProbeKind kind, byte[] digest) {
        this.kind = kind;
        this.digest = digest;
    }
}
~~~

Probe phải trả về MISSING chỉ khi nhận NoSuchFileException. Lỗi quyền, lỗi thiết bị hoặc lỗi mạng cần được truyền thành trạng thái UNKNOWN ở tầng gọi, không ép thành MISSING.

Có thể tạo FileProbe bằng cách đọc thuộc tính không theo symbolic link, rồi mới tính digest cho tệp thường:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static FileProbe probe(Path path) throws IOException {
    final BasicFileAttributes attrs;
    try {
        attrs = Files.readAttributes(
                path,
                BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS);
    } catch (NoSuchFileException e) {
        return new FileProbe(ProbeKind.MISSING, null);
    }

    if (!attrs.isRegularFile()) {
        return new FileProbe(ProbeKind.OTHER, null);
    }
    return new FileProbe(ProbeKind.REGULAR_FILE, sha256(path));
}
~~~

Hàm này chỉ chuyển NoSuchFileException thành MISSING. AccessDeniedException và các lỗi I/O khác được truyền lên để caller đánh dấu UNKNOWN. Vì digest được đọc sau khi lấy thuộc tính, cần giữ khóa và hạn chế quyền sửa thư mục để giảm rủi ro đối tượng bị thay thế giữa hai bước.

Hàm so sánh digest:

~~~java
import java.security.MessageDigest;

static boolean matches(FileProbe probe, byte[] expectedDigest) {
    return probe.kind == ProbeKind.REGULAR_FILE
            && expectedDigest != null
            && MessageDigest.isEqual(probe.digest, expectedDigest);
}
~~~

Hàm phân loại khái quát:

~~~java
static ReconcileOutcome classify(
        FileProbe target,
        FileProbe temp,
        byte[] expectedOldDigest,
        byte[] expectedNewDigest) {

    if (matches(target, expectedNewDigest)) {
        return ReconcileOutcome.COMMITTED;
    }

    boolean targetIsOld = matches(target, expectedOldDigest);
    boolean tempIsNew = matches(temp, expectedNewDigest);

    if (targetIsOld && tempIsNew) {
        return ReconcileOutcome.READY_TO_RETRY;
    }

    if (target.kind == ProbeKind.MISSING
            && expectedOldDigest == null
            && tempIsNew) {
        return ReconcileOutcome.READY_TO_PUBLISH;
    }

    if (targetIsOld && temp.kind == ProbeKind.MISSING) {
        return ReconcileOutcome.TEMPORARY_MISSING;
    }

    return ReconcileOutcome.CONFLICT;
}
~~~

Đây là lõi phân loại minh họa. Trước khi gọi, ứng dụng phải tạo FileProbe bằng thao tác đọc thuộc tính và tính digest, đồng thời xử lý IOException thành UNKNOWN ở tầng cao hơn. Nếu temp có loại đối tượng bất ngờ hoặc digest sai, không được xem nó là temp hợp lệ. Nếu target là OTHER hoặc không khớp hai digest, phải dừng.

## 9. Khi nào được retry move?

Retry chỉ an toàn khi ứng dụng chứng minh được tất cả điều kiện:

- Operation record còn hiệu lực và chưa bị operation mới hơn thay thế.
- Target vẫn ở đúng trạng thái cũ dự kiến hoặc ban đầu không tồn tại.
- Temp chứa đúng nội dung mới theo newGeneration và newDigest.
- Khóa độc quyền vẫn đang được giữ.
- Chính sách move trên provider đã được xác định và kiểm thử.
- Không có side effect nghiệp vụ nào đã được áp dụng hai lần.

Nếu target đã khớp newDigest, không retry; hãy xác nhận commit. Nếu target khác cả phiên bản cũ lẫn mới, không retry vì có thể ghi đè một cập nhật hợp lệ của writer khác.

Một operation cần có tính idempotent. Có thể dùng operationId và generation để khi recovery chạy nhiều lần, cùng một operation chỉ được ghi nhận commit một lần. Các tác vụ hậu commit như cập nhật catalog, phát sự kiện hoặc xóa backup cũng phải có idempotency key hoặc trạng thái riêng.

## 10. Giữ khóa trong lúc reconciliation

Đọc target, đọc temp, so sánh digest và retry là một chuỗi quyết định. Nếu writer khác thay target giữa các bước, kết luận có thể lập tức lỗi thời.

Có thể dùng FileLock trên một lock file riêng:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void withExclusiveOperationLock(
        Path lockPath, IOAction action) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {
        action.run();
    }
}

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}
~~~

Lock file nên nằm trong thư mục được bảo vệ và có tên ổn định cho tài nguyên hoặc operation. Không xóa lock file trong khi tiến trình khác có thể đang mở hoặc khóa nó; xóa rồi tạo lại có thể khiến các tiến trình khóa những đối tượng file khác nhau.

FileLock phối hợp giữa các tiến trình tuân thủ cùng giao thức. Trên nhiều nền tảng khóa có tính advisory; hệ thống tệp mạng có thể có ngữ nghĩa khác. Trong cùng JVM, khóa chồng lấn có thể gây OverlappingFileLockException thay vì chờ như mutex. Dùng thêm ReentrantLock hoặc cơ chế đồng bộ nội bộ nếu nhiều luồng cùng thao tác.

Khóa chỉ có tác dụng nếu mọi writer và recovery worker đều dùng cùng quy tắc. Nếu có chương trình ngoài sửa trực tiếp tệp, cần kiểm soát quyền thư mục hoặc phát hiện conflict bằng generation/digest.

## 11. Journal và operation record cũng cần phục hồi

Nếu operation record được dùng để quyết định recovery, bản thân nó phải đáng tin cậy. Một file JSON ghi đè trực tiếp có thể cũng gặp lỗi ghi dở hoặc kết quả rename không rõ ràng. Có thể chọn:

- Journal append-only có sequence, length, checksum và commit marker.
- Hai bản manifest luân phiên, mỗi bản có generation và checksum.
- Tệp operation riêng theo operationId, được ghi vào tệp tạm rồi công bố; khi đọc phải xác minh nội dung.
- Metadata được nhúng trong header của tệp dữ liệu và một manifest tham chiếu tới generation.

Không để một trạng thái PREPARED chưa được ghi bền vững trở thành bằng chứng duy nhất rằng operation đã bắt đầu. Cũng không ghi COMMITTED trước khi target được xác minh là phiên bản mới.

Một journal có thể mô tả:

| Trạng thái | Ý nghĩa |
|---|---|
| PREPARED | Đã ghi ý định, old/new generation và digest |
| TEMP_READY | Tệp tạm đã ghi và xác minh |
| MOVE_REQUESTED | Đã bắt đầu yêu cầu move |
| COMMITTED | Target đã được xác minh là newGeneration |
| CLEANED | Tệp tạm và dữ liệu tạm đã được xử lý |
| CONFLICT | Trạng thái thực không khớp kỳ vọng |

Recovery phải chấp nhận journal dừng ở bất kỳ trạng thái trung gian nào. Ví dụ, journal có MOVE_REQUESTED nhưng chưa có COMMITTED thì phải kiểm tra target/temp; không được tự động xem là thất bại hoặc thành công.

## 12. Tệp tạm, backup và cleanup

Tệp tạm phải có tên duy nhất và cùng thư mục với target khi quy trình dựa trên atomic rename trong cùng hệ thống tệp. Không tái sử dụng một tên .tmp cố định cho nhiều operation vì tiến trình cũ có thể để lại tệp và tiến trình mới ghi đè lên nó.

Backup phiên bản cũ có thể giúp phục hồi nếu trạng thái target bị mất hoặc không khớp. Tuy nhiên, backup phải được tạo từ một phiên bản nhất quán, xác minh được checksum và giữ lại cho đến khi phiên bản mới được xác nhận theo chính sách durability.

Không cleanup ngay sau IOException. Trước khi xóa temp:

1. Lấy khóa.
2. Đọc operation record.
3. Xác minh target có đúng newGeneration hoặc operation đã được kết luận không commit.
4. Kiểm tra temp có thuộc đúng operationId.
5. Xác nhận không còn recovery task hoặc reader cần tệp đó.
6. Ghi nhận trạng thái cleanup để lần khởi động sau không diễn giải nhầm.

Nếu không đọc được trạng thái do AccessDeniedException hoặc lỗi I/O, giữ lại temp và operation record. Dọn nhầm tệp tạm có thể xóa bản duy nhất chứa nội dung mới.

## 13. Giới hạn của force và đổi tên

FileChannel.force(true) yêu cầu đồng bộ nội dung và metadata của tệp. Nó hữu ích trước khi công bố tệp tạm. Nhưng Java NIO không cung cấp một API portable, thống nhất để đồng bộ metadata của thư mục sau thao tác rename trên mọi hệ điều hành và provider.

Vì vậy:

- Force tệp tạm trước move giúp giảm nguy cơ nội dung mới chưa được ghi xuống thiết bị.
- Atomic move giúp thay đổi namespace không lộ trạng thái copy dở nếu provider hỗ trợ.
- Force không chứng minh metadata thư mục đã bền vững sau mất điện.
- Rename thành công không thay thế việc kiểm tra sau restart nếu yêu cầu độ bền cao.
- Hành vi trên NFS, SMB, volume container hoặc filesystem ảo phải được kiểm thử riêng.

Nếu ứng dụng yêu cầu durability nghiêm ngặt, cần xác định filesystem, mount options, thiết bị và chính sách đồng bộ thực tế. Khi các bảo đảm của file API không đủ, hãy cân nhắc storage engine hoặc cơ sở dữ liệu có giao dịch và quy trình phục hồi được thiết kế cho mức bảo đảm đó.

## 14. Phục hồi sau khi ứng dụng khởi động lại

Một quy trình recovery tổng quát:

1. Ngăn writer mới xử lý target cho tới khi recovery hoàn tất.
2. Lấy khóa độc quyền của operation hoặc tài nguyên.
3. Đọc và xác minh operation record/journal.
4. Kiểm tra target và temp bằng thuộc tính không đi theo symbolic link.
5. Xác minh generation và digest của các tệp có thể đọc.
6. Phân loại trạng thái theo bảng quyết định.
7. Nếu target là phiên bản mới, ghi nhận COMMITTED rồi cleanup temp nếu an toàn.
8. Nếu target là phiên bản cũ và temp là phiên bản mới, quyết định retry theo operation record và chính sách move.
9. Nếu target thiếu, temp thiếu hoặc trạng thái không khớp, chuyển sang backup/recovery chuyên biệt hoặc yêu cầu can thiệp.
10. Chỉ mở lại writer sau khi catalog và target đã nhất quán.

Recovery phải có thể chạy lặp lại. Nếu tiến trình lại bị dừng giữa recovery, lần khởi động kế tiếp phải đọc trạng thái thực và tiếp tục mà không nhân đôi side effect.

## 15. Các tình huống cần kiểm thử

Kiểm thử không chỉ kiểm tra đường đi thành công. Cần tạo lỗi ở từng ranh giới:

- Dừng trước khi tạo temp, giữa lúc ghi temp và sau khi ghi xong.
- Dừng sau force nhưng trước move.
- Move trả về thành công nhưng tiến trình dừng trước khi ghi COMMITTED.
- Move ném IOException; kiểm tra target và temp sau đó.
- Target mới tồn tại trước move và provider có hành vi khác nhau với ATOMIC_MOVE.
- Provider không hỗ trợ atomic move.
- Target là symbolic link, thư mục hoặc tệp có quyền không đọc được.
- Target khớp oldDigest, newDigest hoặc khác cả hai.
- Temp thiếu, bị hỏng, có digest sai hoặc thuộc operationId khác.
- Hai recovery worker hoặc writer cùng tranh khóa.
- Tệp được sửa ngoài giao thức giữa lúc kiểm tra và move.
- Máy khởi động lại sau khi rename nhưng trước khi metadata/journal được xác nhận.
- Lỗi xảy ra khi cleanup temp hoặc backup.

Với mỗi tình huống, xác minh rằng ứng dụng không báo COMMITTED sai, không retry ghi đè một phiên bản mới hơn và không xóa bản duy nhất còn có thể phục hồi.

## 16. Quy trình triển khai đề xuất

Một triển khai có thể chia trách nhiệm thành các thành phần:

| Thành phần | Trách nhiệm |
|---|---|
| ReplaceWriter | Tạo temp, ghi nội dung, force và yêu cầu move |
| OperationJournal | Lưu operationId, generation, digest và trạng thái |
| StateProbe | Đọc thuộc tính, xác định loại tệp và tính digest |
| Reconciler | Phân loại target/temp và quyết định commit, retry hoặc conflict |
| LockManager | Phối hợp các writer và recovery worker |
| CleanupWorker | Dọn temp/backup sau khi operation đã kết thúc |

Không để ReplaceWriter tự kết luận commit chỉ dựa trên việc Files.move ném hay không ném exception. Nó nên trả về một kết quả như COMMITTED, NEEDS_RECONCILIATION hoặc FAILED_BEFORE_MOVE; trạng thái sau move không rõ ràng phải được chuyển cho Reconciler.

Một operation chỉ hoàn tất khi target được xác minh là newGeneration, journal ghi nhận commit theo giao thức, và các tác vụ hậu commit có thể chạy lặp lại an toàn. Nếu không thể xác định trạng thái, giữ dữ liệu và đánh dấu CONFLICT thay vì đoán.

## Kết luận

Khi kết quả đổi tên không rõ ràng, ứng dụng phải kiểm tra trạng thái thực của target và temp. Hãy nhận diện phiên bản cũ và mới bằng operationId, generation và digest; phân biệt MISSING với lỗi quyền/I/O; giữ khóa trong lúc reconciliation; và chỉ retry khi target vẫn ở trạng thái cũ dự kiến, temp đúng nội dung mới và operation chưa bị thay thế. Atomic move giúp bảo vệ tính nguyên tử của namespace khi provider hỗ trợ, còn force và durability cần được đánh giá riêng. Một quy trình recovery idempotent, có journal và kiểm thử crash sẽ giúp ứng dụng quyết định chính xác mà không ghi đè nhầm dữ liệu hoặc xóa mất bản duy nhất còn hợp lệ.
