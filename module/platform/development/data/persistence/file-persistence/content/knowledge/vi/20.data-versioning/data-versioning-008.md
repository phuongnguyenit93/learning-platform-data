# Di chuyển dữ liệu bằng thế hệ mới thay vì sửa trực tiếp không kiểm chứng

## Mục tiêu của bài học

Khi format dữ liệu thay đổi, ứng dụng có thể cần thêm field, đổi kiểu dữ liệu, chuẩn hóa key, thay cách mã hóa hoặc xây lại index. Cách làm trực tiếp trên file hiện tại có vẻ nhanh: mở file, sửa từng record rồi ghi đè. Nhưng nếu process crash giữa chừng, một phần record có thể ở format mới, phần còn lại ở format cũ. Nếu phép chuyển đổi có lỗi, dữ liệu gốc cũng có thể đã bị mất.

Một cách an toàn hơn là tạo một thế hệ dữ liệu mới (new generation) từ thế hệ cũ. Thế hệ cũ được giữ nguyên làm nguồn đầu vào. Migration đọc một snapshot xác định, chuyển đổi sang thư mục generation mới, xác minh output, rồi công bố generation mới bằng một pointer hoặc manifest duy nhất. Reader mới chuyển sang generation mới sau điểm cutover; reader đang dùng generation cũ có thể tiếp tục đọc cho đến khi kết thúc.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, phương pháp này kết hợp với Path, Files, FileChannel, immutable segments, manifest, checksum, atomic replace, khóa liên tiến trình, backup và crash recovery. Nó giúp việc chuyển đổi có thể kiểm chứng, có thể chạy lại và có đường rollback rõ ràng.

Bài học này trình bày:

- Vì sao không nên sửa trực tiếp dữ liệu duy nhất đang hoạt động.
- Version format, generation và migration plan.
- Snapshot nguồn và tính bất biến của input.
- Tạo staging generation và chuyển đổi theo batch.
- Xử lý writer đang tiếp tục tạo dữ liệu.
- Kiểm tra output trước khi cutover.
- Công bố CURRENT atomically và quản lý reader snapshot.
- Recovery khi migration crash hoặc chạy lại.
- Rollback trước và sau khi có write mới.
- Java NIO patterns, backup, quan sát và kiểm thử.

Các ví dụ Java trong bài dùng Java 11 trở lên.

## 1. Rủi ro khi sửa trực tiếp file đang hoạt động

Giả sử generation hiện tại lưu record như sau:

~~~text
formatVersion=1
customerId=42
fullName=An Nguyen
~~~

Format mới cần tách tên:

~~~text
formatVersion=2
customerId=42
givenName=An
familyName=Nguyen
displayName=An Nguyen
~~~

Nếu migration sửa trực tiếp từng record trong file hiện tại:

1. 10.000 record đầu đã chuyển sang version 2.
2. Process crash ở record 10.001.
3. Các record còn lại vẫn là version 1.
4. Reader không biết phải parse file bằng schema nào.
5. Chạy lại migration có thể xử lý nhầm record đã chuyển hoặc mất dữ liệu do ghi dở.

Nếu file có index, Bloom filter hoặc manifest, việc sửa data mà không đồng bộ metadata còn khiến offset và checksum không khớp.

Vấn đề cốt lõi là file duy nhất vừa là nguồn, vừa là đích của migration. Không có bản gốc bất biến để so sánh hoặc quay lại.

## 2. Mô hình generation bất biến

Thay vì sửa file hiện tại, tổ chức dữ liệu theo generation:

~~~text
store/
  generations/
    gen-000041/
      manifest
      records.dat
      records.idx
    gen-000042/
      manifest
      records.dat
      records.idx
  CURRENT
~~~

gen-000041 là nguồn. Migration tạo gen-000042 riêng biệt. Sau khi output hoàn chỉnh, CURRENT được thay để trỏ tới generation mới.

Các nguyên tắc:

- Generation đã publish không bị sửa tại chỗ bởi migration tiếp theo.
- Migration đọc generation nguồn theo snapshot đã chọn.
- Output được ghi vào generation mới.
- Mỗi generation có manifest, format version và checksum riêng.
- Reader chọn generation qua CURRENT một lần cho mỗi snapshot.
- Generation cũ chỉ được thu hồi sau khi không còn reader, backup hoặc rollback cần nó.

Một generation là một đơn vị logic gồm data, index và metadata cần thiết để reader diễn giải đúng.

## 3. Phân biệt format version và generation ID

Hai khái niệm này không giống nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Format version | Cấu trúc byte/schema của dữ liệu | format 1, format 2 |
| Generation ID | Một bản phát hành dữ liệu cụ thể | gen-000041, gen-000042 |
| Migration version | Phiên bản logic của phép chuyển đổi | migration 7 |
| Application version | Phiên bản chương trình đọc/ghi dữ liệu | app 3.4 |

Nhiều generation có thể cùng format version. Ví dụ một lần compaction tạo gen-43 từ gen-42 nhưng không đổi schema. Ngược lại, migration format có thể tạo generation mới với format version khác.

Manifest nên lưu cả generation ID, format version, migration ID và source generation để có thể truy vết.

## 4. Manifest là hợp đồng đọc dữ liệu

Một manifest có thể chứa:

~~~text
manifestVersion=1
generationId=gen-000042
formatVersion=2
migrationId=migrate-0017
sourceGeneration=gen-000041
recordCount=250000
dataFile=records.dat
indexFile=records.idx
dataSha256=...
indexSha256=...
firstSequence=1
lastSequence=250000
state=PREPARED
~~~

Manifest cho reader biết:

- Cấu trúc dữ liệu cần parse.
- Các file thuộc generation.
- Kích thước, checksum và record count.
- Sequence range hoặc high-water mark.
- Nguồn gốc của generation.
- Generation đã được chuẩn bị hay đã publish.

Không để reader tự suy format từ tên thư mục hoặc thời điểm tạo file. Manifest phải là metadata có version và checksum, được xác minh trước khi mở data.

## 5. Chọn snapshot nguồn

Migration cần một input ổn định. Nếu source generation bất biến, có thể chọn manifest hiện tại và pin generation đó.

Quy trình:

1. Lấy metadata lock ngắn.
2. Đọc CURRENT và xác minh pointer.
3. Đọc manifest nguồn.
4. Xác minh generation và file references.
5. Đăng ký migration pin/lease cho generation nguồn.
6. Ghi lại source generation và high-water mark.
7. Nhả metadata lock.
8. Đọc source ngoài khóa.

Không lấy CURRENT lại giữa lúc migration đang scan. Nếu CURRENT thay đổi, migration vẫn xử lý snapshot nguồn đã chọn.

Nếu dữ liệu nguồn còn active và có thể thay đổi, cần snapshot filesystem, khóa writer trong lúc chụp metadata hoặc một WAL/change log để cố định ranh giới. Không đọc một file đang được append mà không xác định offset snapshot.

## 6. Pin source generation

Generation nguồn phải còn tồn tại suốt migration. Có thể dùng registry trong JVM nếu chỉ một process quản lý. Với nhiều process, dùng lease bền vững hoặc cơ chế pin liên tiến trình.

Ví dụ:

~~~text
store/
  leases/
    gen-000041/
      migration-0017.lease
      reader-uuid-1.lease
~~~

Lease nên chứa generation ID, owner ID, lease ID, thời gian tạo, thời hạn/heartbeat và format version. Cleanup không xóa source nếu migration lease còn hợp lệ.

Nếu process crash, lease có thể còn sót. Recovery phải xác minh owner/expiry theo policy. Không chỉ dựa vào mtime vì process có thể pause lâu hoặc đồng hồ bị điều chỉnh.

## 7. Tạo staging generation

Không ghi trực tiếp vào tên generation đã publish. Dùng một thư mục staging có migration ID duy nhất:

~~~text
store/
  staging/
    migrate-0017/
      records.dat.tmp
      records.idx.tmp
      manifest.tmp
      progress.log
~~~

Staging có thể bị bỏ dở khi crash. Nó chưa phải generation hợp lệ và reader không được tham chiếu tới nó.

Khi migration hoàn tất:

1. Force data và index.
2. Xác minh record count và checksum.
3. Ghi manifest PREPARED.
4. Force manifest.
5. Chuyển staging thành tên generation bất biến hoặc đưa từng file vào vùng generation.
6. Công bố CURRENT sau khi mọi file cần thiết đã tồn tại và xác minh.

Nếu thư mục staging và generations nằm trên cùng filesystem, rename thư mục có thể hữu ích nhưng semantics phụ thuộc provider. Thiết kế cần kiểm tra atomic move support và xử lý trường hợp không có.

## 8. Migration plan phải version hóa

Một migration plan mô tả phép biến đổi:

~~~text
migrationId=migrate-0017
fromFormat=1
toFormat=2
transformVersion=3
sourceGeneration=gen-000041
targetGeneration=gen-000042
status=BUILDING
~~~

Plan nên bất biến sau khi bắt đầu, ngoại trừ trạng thái tiến độ được cập nhật theo protocol.

Nếu code transform thay đổi giữa hai lần chạy cùng migration ID, kết quả có thể khác. Vì vậy, migration ID cần gắn với transform version hoặc artifact/build identity.

Không dùng tên migration chung như latest. Mỗi migration cần định danh duy nhất và có thể truy lại code/schema đã thực hiện.

## 9. Chuyển đổi theo batch

Với dữ liệu lớn, không nạp toàn bộ source vào heap. Đọc và ghi theo batch:

~~~text
Read source records
       |
       v
Decode format 1
       |
       v
Transform to format 2
       |
       v
Validate transformed record
       |
       v
Append to staging output
       |
       v
Update progress/checkpoint
~~~

Mỗi batch có thể ghi:

- Source offset hoặc last source key.
- Source sequence đã xử lý.
- Output offset.
- Số record đọc/ghi.
- Checksum hoặc rolling digest.
- Migration job ID.

Progress marker phải được ghi sau khi output batch tương ứng đã force. Nếu marker được ghi trước output, crash có thể khiến lần chạy sau bỏ qua batch chưa bền vững.

## 10. Migration phải idempotent

Recovery có thể chạy lại migration sau crash. Các thao tác cần có tính lặp an toàn:

- Tên staging generation gắn với migration ID.
- Mỗi output record có source identity hoặc sequence.
- Progress ghi high-water mark đã force.
- Batch retry không append trùng record.
- File đã hoàn chỉnh được xác minh hash trước khi tái sử dụng.
- Manifest chỉ được publish khi mọi artifact hợp lệ.

Có thể chọn hai chiến lược:

1. Xóa staging của job chưa commit rồi chạy lại từ đầu, nếu source vẫn được pin và chi phí chấp nhận được.
2. Resume từ checkpoint đã force và xác minh, nếu format output hỗ trợ nhận biết batch đã hoàn tất.

Không resume chỉ dựa trên một file progress text chưa có checksum hoặc không đồng bộ với output.

## 11. Xử lý record lỗi trong transform

Migration không nên âm thầm bỏ record không parse được. Cần policy rõ:

- Fail fast và dừng generation.
- Ghi quarantine record riêng, có source offset và error code.
- Chuyển đổi bằng fallback có kiểm soát.
- Cho phép operator quyết định sau khi xem report.

Nếu bỏ record, record count và semantics dữ liệu sẽ thay đổi. Điều đó cần được thể hiện trong migration report và được chấp thuận như một thay đổi nghiệp vụ.

Không ghi payload nhạy cảm vào log lỗi. Dùng source ID, offset, key hash và error category.

## 12. Schema evolution và compatibility

Format version mới cần quy định cách ứng dụng cũ và mới tương tác:

| Reader/Writer | Format cũ | Format mới |
|---|---|---|
| App cũ | Đọc/ghi theo hỗ trợ | Có thể không hiểu |
| App mới | Có thể đọc nếu hỗ trợ compatibility | Đọc/ghi theo schema mới |
| Migration tool | Đọc source cũ | Ghi target mới |

Trước cutover, xác nhận mọi instance có thể đọc format mới hoặc đã được nâng cấp. Nếu app cũ vẫn chạy và chỉ hiểu format 1, publish format 2 có thể làm app cũ lỗi ngay.

Một rollout an toàn thường gồm:

1. Triển khai app có khả năng đọc cả format 1 và 2.
2. Giữ writer ở format cũ hoặc bật dual-read.
3. Chạy migration sang format 2.
4. Cutover generation.
5. Chuyển writer sang format 2.
6. Chỉ bỏ hỗ trợ format 1 sau rollback window.

Không giả định reader cũ tự hiểu schema mới.

## 13. Xử lý write mới trong lúc migration

Nếu hệ thống vẫn nhận write trong khi migration đọc source snapshot, cần bảo đảm write phát sinh sau high-water mark không bị mất.

Có ba chiến lược thường gặp:

### Tạm dừng write

Dừng writer, chụp source snapshot, chạy migration, cutover rồi mở write lại. Cách này đơn giản và dễ kiểm chứng nhưng có downtime.

### Replay change log

Ghi nhận các thay đổi mới vào WAL/change log có sequence tăng đơn điệu. Migration tạo base generation đến high-water mark H. Trước cutover, replay mọi change sau H vào generation mới, sau đó khóa writer trong thời gian ngắn để bắt kịp tail và chuyển CURRENT.

### Dual-write có protocol

Writer ghi cả generation cũ và mới. Cách này giảm thời gian cutover nhưng phức tạp: hai write phải có transaction ID, sequence, retry/dedup và recovery chung. Không chỉ gọi hai hàm write độc lập rồi giả định chúng cùng thành công.

Nếu không có change log hoặc dual-write transaction đã được thiết kế, tạm dừng write là phương án dễ bảo đảm nhất.

## 14. Replay delta trước cutover

Với change log, một quy trình có thể là:

1. Chọn source generation và high-water mark H.
2. Pin source.
3. Transform source thành target generation đến H.
4. Trong lúc transform, writer tiếp tục ghi WAL sequence lớn hơn H.
5. Đọc và replay delta theo thứ tự sequence vào target generation.
6. Lặp tới gần tail hiện tại.
7. Lấy writer lock độc quyền.
8. Replay phần delta cuối còn lại.
9. Force target data/index và metadata.
10. Publish CURRENT sang target.
11. Chuyển writer sang target format/generation.
12. Nhả writer lock.

Điểm quan trọng là writer phải ghi change log bền vững theo protocol trước khi ACK. Nếu delta không durable, migration có thể bỏ lỡ write đã được caller xác nhận.

## 15. Cutover là một điểm commit duy nhất

Không thay thế hàng loạt file nguồn tại chỗ. Dùng một pointer như CURRENT:

~~~text
CURRENT:
  generation=gen-000042
  manifest=generations/gen-000042/manifest
  manifestSha256=...
~~~

Cutover:

1. Xác minh generation mới hoàn chỉnh.
2. Ghi CURRENT.tmp trong cùng thư mục control.
3. Force CURRENT.tmp.
4. Đọc lại và xác minh pointer tạm.
5. Atomic replace CURRENT.
6. Từ thời điểm này reader mới chọn generation mới.

Trước bước 5, CURRENT cũ vẫn là nguồn chính. Sau bước 5, CURRENT mới là nguồn chính. Không để reader quyết định generation bằng cách chọn thư mục có tên lớn nhất.

Atomic replace một pointer không tự biến nhiều file thành một transaction; nó hoạt động vì mọi file generation mới đã được ghi và xác minh trước khi pointer tham chiếu tới chúng.

## 16. Reader snapshot trong lúc cutover

Reader phải đọc CURRENT một lần, xác minh manifest rồi giữ generation đó cho cả lượt đọc. Reader đã mở generation cũ trước cutover tiếp tục đọc file cũ.

Ví dụ:

~~~text
Reader A pins gen-000041
Migration publishes gen-000042
Reader B pins gen-000042

Reader A -> continues with gen-000041
Reader B -> reads gen-000042
~~~

Generation cũ chỉ được xóa sau khi không còn reader pin/lease, backup, migration hoặc rollback tham chiếu.

Nếu API phân trang qua nhiều request, continuation token cần mang generation ID hoặc snapshot token. Không đọc trang đầu từ generation 41 rồi trang sau từ generation 42.

## 17. Java: resolve file trong generation

Đường dẫn file từ manifest cần được giới hạn trong generation directory.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path resolveGenerationFile(
        Path generationRoot,
        String fileName) throws IOException {

    Path root = generationRoot.toRealPath();

    Path relative = Path.of(fileName);
    if (relative.isAbsolute()) {
        throw new IOException("File name phải tương đối");
    }

    for (Path part : relative) {
        if (part.toString().equals("..")) {
            throw new IOException("Path traversal bị từ chối");
        }
    }

    Path candidate = root.resolve(relative).normalize();
    if (!candidate.startsWith(root)) {
        throw new IOException("Path nằm ngoài generation");
    }

    Path current = root;
    for (Path part : root.relativize(candidate)) {
        current = current.resolve(part);
        if (Files.isSymbolicLink(current)) {
            throw new IOException("Không chấp nhận symbolic link: " + current);
        }
    }

    Path realCandidate = candidate.toRealPath();
    if (!realCandidate.startsWith(root)) {
        throw new IOException("Đường dẫn thực nằm ngoài generation");
    }
    return realCandidate;
}
~~~

Đây là kiểm tra cơ bản. Nếu thư mục có thể bị thay đổi đồng thời bởi tác nhân không tin cậy, vẫn có TOCTOU giữa check và open. Dùng quyền thư mục phù hợp, snapshot bất biến hoặc SecureDirectoryStream khi provider hỗ trợ.

## 18. Java: ghi file generation bằng temp và force

Ví dụ sau ghi một artifact mới trong staging. File đích chưa được publish cho reader.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeArtifact(
        Path stagingDirectory,
        String fileName,
        byte[] bytes) throws IOException {

    Files.createDirectories(stagingDirectory);

    Path root = stagingDirectory.toRealPath();
    Path relative = Path.of(fileName);
    if (relative.isAbsolute() || relative.getNameCount() != 1
            || relative.toString().equals("..")) {
        throw new IOException("Tên artifact không hợp lệ");
    }

    Path target = root.resolve(relative).normalize();
    if (!target.startsWith(root)) {
        throw new IOException("Target nằm ngoài staging");
    }
    if (Files.exists(target)) {
        throw new IOException("Artifact đã tồn tại");
    }

    Path temporary = Files.createTempFile(root, fileName + "-", ".tmp");
    boolean moved = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("Ghi artifact không tiến triển");
                }
            }
            channel.force(true);
        }

        verifyArtifact(temporary, bytes);

        Files.move(
            temporary,
            target,
            java.nio.file.StandardCopyOption.ATOMIC_MOVE
        );
        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

Trong implementation đầy đủ, fileName phải qua allowlist; target không được tồn tại với nội dung khác. Atomic move phải được kiểm tra trên provider. Nếu provider không hỗ trợ atomic move, không tự hạ cấp mà không có protocol thay thế.

Hàm giả định mỗi staging directory thuộc riêng một migration job và chỉ có một writer sở hữu nó. Việc kiểm tra target chưa tồn tại và move phải được bảo vệ bằng ownership/lock của job; không cho hai worker cùng ghi một artifact name.

## 19. Java: publish CURRENT

Ví dụ này ghi pointer tạm và atomic replace CURRENT. Caller phải giữ metadata lock trong suốt bước publish và chỉ gọi sau khi generation đã force, verify.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishCurrent(
        Path controlDirectory,
        Path currentPath,
        byte[] pointerBytes) throws IOException {

    Files.createDirectories(controlDirectory);

    Path temporary = Files.createTempFile(
        controlDirectory,
        "CURRENT-",
        ".tmp"
    );

    boolean published = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(pointerBytes);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("Ghi pointer không tiến triển");
                }
            }
            channel.force(true);
        }

        verifyPointer(temporary);

        try {
            Files.move(
                temporary,
                currentPath,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException("Không hỗ trợ atomic replace CURRENT", e);
        }

        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

Tạo temp trong cùng thư mục giúp atomic move không đi qua filesystem khác. force(true) trên file không bảo đảm portable rằng directory entry sau rename đã bền vững trên mọi hệ điều hành/filesystem. Durability contract cần được kiểm thử trên môi trường thực tế.

## 20. Migration progress và checkpoint

Một progress file có thể ghi:

~~~text
migrationId=migrate-0017
sourceGeneration=gen-000041
targetGeneration=gen-000042
sourceHighWaterMark=250000
lastProcessedSequence=120000
outputBytes=73400320
batchNumber=24
transformVersion=3
checksum=...
~~~

Progress chỉ có ý nghĩa nếu đồng bộ với output:

1. Ghi hết batch output.
2. Force output.
3. Xác minh boundary/checksum batch.
4. Ghi progress temp.
5. Force progress temp.
6. Atomic replace progress pointer/file.
7. Tiếp tục batch sau.

Nếu crash trước progress commit, recovery có thể đọc lại batch cuối. Nếu output đã được ghi nhưng progress chưa cập nhật, cần nhận diện record đã tồn tại theo sequence/source ID hoặc truncate output về offset đã commit trước khi chạy lại batch.

Không chỉ ghi lastProcessed=120000 sau khi write mà không force data.

## 21. Resume hay restart từ đầu?

Chọn chiến lược theo chi phí và độ phức tạp:

| Chiến lược | Ưu điểm | Rủi ro/chi phí |
|---|---|---|
| Xóa staging và restart | Đơn giản, ít trạng thái tiến độ | Tốn I/O và thời gian |
| Resume từ checkpoint | Nhanh với dữ liệu lớn | Cần output boundary và progress đồng bộ |
| Rebuild từng partition | Khoanh vùng retry | Cần partition identity và manifest riêng |

Nếu source immutable và migration có thể chạy lại trong thời gian chấp nhận được, restart thường an toàn hơn. Nếu resume, checkpoint phải chứa source position, output position, sequence, transform version và checksum.

Không resume staging nếu source generation đã bị thu hồi hoặc transform version đã thay đổi.

## 22. Migration state machine

Một job migration có thể có trạng thái:

~~~text
PLANNED
   |
   v
BUILDING
   |
   v
PREPARED
   |
   v
PUBLISHING
   |
   v
PUBLISHED
   |
   v
RETIRED

BUILDING/PREPARED --error--> FAILED or ABORTED
~~~

Ý nghĩa:

- PLANNED: đã xác định source và target.
- BUILDING: đang transform.
- PREPARED: output đã force và xác minh.
- PUBLISHING: đang thực hiện cutover.
- PUBLISHED: CURRENT đã trỏ target.
- RETIRED: generation cũ đã hết reader/backup/rollback reference.
- FAILED/ABORTED: job không thể tiếp tục theo plan hiện tại.

State transition phải có record bền vững và checksum. Nếu crash trong PUBLISHING, recovery đọc CURRENT để xác định cutover đã commit hay chưa; không chỉ tin state file.

## 23. Recovery khi crash trước cutover

Nếu CURRENT vẫn trỏ source generation:

- Target staging chưa commit, reader tiếp tục dùng source.
- Nếu output batch đã force và progress hợp lệ, có thể resume.
- Nếu staging hỏng hoặc transform version khác, quarantine hoặc xóa theo job policy sau khi xác minh.
- Không publish target chỉ vì thư mục generation mới đã tồn tại.

Source vẫn nguyên vẹn, vì vậy có thể restart migration từ đầu nếu cần.

## 24. Recovery khi crash sau cutover

Nếu CURRENT đã trỏ target generation:

- Cutover đã commit theo protocol.
- Reader mới chọn target.
- Reader cũ có thể vẫn pin source.
- Recovery xác minh target manifest và artifact.
- Hoàn tất state PUBLISHED nếu marker chưa được ghi.
- Không tự động quay CURRENT về source chỉ vì job state còn PUBLISHING.

Nếu target không hợp lệ sau cutover, dừng normal traffic và thực hiện rollback/recovery có kiểm soát. Không xóa source trước khi target đã qua thời gian xác minh và rollback window.

## 25. Rollback trước và sau khi có write mới

Trước khi target nhận write mới, rollback có thể đơn giản là publish CURRENT trỏ lại source generation, nếu source còn nguyên và tương thích với application.

Sau khi target đã nhận write mới, chỉ đổi CURRENT về source sẽ làm mất những write đó. Cần một trong các cách:

- Replay change log ngược hoặc forward sang generation rollback.
- Transform target mới trở lại format cũ nếu phép chuyển đổi có thể đảo ngược.
- Giữ writer ở compatibility mode và ghi delta có thể áp dụng cho cả hai schema.
- Restore backup và chấp nhận data loss theo RPO đã được phê duyệt.

Không tuyên bố rollback an toàn chỉ vì generation cũ còn tồn tại. Cần xét dữ liệu phát sinh sau cutover.

## 26. Đổi format và tính mất mát thông tin

Một migration có thể không đảo ngược được. Ví dụ format 1 lưu một chuỗi tự do, format 2 tách thành hai field và chuẩn hóa whitespace. Sau khi chuẩn hóa, không phải lúc nào cũng khôi phục được byte gốc.

Migration plan cần phân loại:

- Reversible: có phép biến đổi ngược chính xác.
- Reconstructable: có thể tái tạo từ log/source metadata.
- Lossy: một số thông tin bị loại hoặc chuẩn hóa.
- One-way: không có rollback trực tiếp.

Nếu migration lossy, giữ source generation và backup lâu hơn; cần phê duyệt rõ trước khi xóa.

## 27. Kiểm tra output trước publish

Không publish target chỉ vì transform kết thúc. Cần xác minh:

- Mọi input record trong snapshot đã được xử lý hoặc có finding được chấp thuận.
- Record count phù hợp với quy tắc transform.
- Key uniqueness và ordering đúng.
- Format version đúng target.
- Data checksum khớp.
- Index trỏ đúng offset và record.
- Bloom filter được xây từ đúng tập key.
- Sequence/high-water mark liên tục theo policy.
- Manifest references chỉ tới file tồn tại trong generation.
- Không có symbolic link/path traversal.
- Target không phụ thuộc staging path.
- Transform report ghi rõ dropped/quarantined records.

Có thể đọc lại output bằng reader implementation của format mới để kiểm tra tương thích thực tế.

## 28. Cross-generation verification

So sánh source và target theo semantics, không chỉ byte equality.

Ví dụ:

- Tổng số customer ID trước/sau.
- Tổng balance hoặc tổng amount theo nghiệp vụ.
- Số key unique.
- Số record bị quarantine.
- Min/max timestamp.
- Sequence range.
- Null/default conversion count.
- Hash trên canonical representation.
- Quan hệ tham chiếu giữa record.

Với migration thay đổi schema, byte hash của source và target tất nhiên khác nhau. Hãy tạo canonical view hoặc invariant nghiệp vụ có thể so sánh.

Nếu một invariant không bảo toàn do transform có chủ đích, ghi rõ expected delta trong migration plan.

## 29. Backup trước migration

Trước khi bắt đầu migration lớn:

1. Xác định source generation và manifest.
2. Pin source generation.
3. Tạo backup nhất quán gồm manifest và mọi file tham chiếu.
4. Tính/kiểm tra digest sau copy.
5. Ghi backup catalog với generation, format version và sequence range.
6. Thử restore vào root tách biệt.
7. Chỉ sau khi backup xác minh mới bắt đầu migration có rủi ro.

Không copy CURRENT ở một thời điểm rồi copy segment tùy ý sau đó nếu writer/rotation có thể thay đổi tập file. Backup phải pin snapshot hoặc dùng filesystem snapshot.

## 30. Quản lý disk space

Trong thời gian migration, source và target cùng tồn tại. Cần tính dung lượng:

~~~text
requiredSpace =
    sourceRetainedBytes
  + estimatedTargetBytes
  + indexAndFilterBytes
  + stagingAndTempBytes
  + backupReserve
  + safetyMargin
~~~

Nếu thiếu dung lượng, migration có thể dừng giữa chừng và để staging lớn. Kiểm tra free space trước khi bắt đầu, nhưng vẫn xử lý disk full trong lúc ghi vì dung lượng có thể bị process khác sử dụng.

Không xóa source để lấy chỗ khi target chưa publish và backup chưa xác minh. Dùng quota/reservation nếu hệ thống có hỗ trợ.

## 31. Nhiều migration và writer cùng lúc

Không cho hai migration cùng sửa CURRENT mà không có coordinator. Có thể cho phép build song song trên input không chồng lấn, nhưng publish cần kiểm tra source generation vẫn là generation dự kiến.

Trước cutover:

- Reload CURRENT mới nhất.
- Xác minh source generation.
- Xác minh migration job chưa bị supersede.
- Xác minh target vẫn phù hợp với current application/schema.
- Lấy exclusive metadata lock.
- Publish bằng compare-and-swap hoặc pointer generation check.

Nếu CURRENT đã thay đổi bởi một migration khác, job cũ phải abort hoặc rebase. Không publish target được xây từ một source stale.

## 32. Reader và application compatibility trong rollout

Một migration file không chỉ là thao tác offline. Ứng dụng đang chạy có thể có nhiều phiên bản.

Chiến lược expand/contract:

1. Expand: triển khai reader mới có thể đọc format cũ và mới.
2. Migrate: tạo generation mới.
3. Cutover: publish generation mới.
4. Observe: theo dõi lỗi parse, lookup, latency và invariant.
5. Contract: bỏ hỗ trợ format cũ sau rollback window.

Nếu writer cũ không biết format mới, không cho nó tiếp tục ghi vào target sau cutover. Cần nâng cấp writer trước, tạm dừng write hoặc có compatibility layer.

## 33. Quan sát migration

Các metric nên theo dõi:

- Source/target generation.
- Migration ID và transform version.
- Record đã đọc, đã ghi, bị quarantine.
- Bytes đọc/ghi và throughput.
- Batch duration.
- Progress age và ETA.
- Checksum/validation failure.
- Delta backlog và replay lag.
- Thời gian giữ writer lock khi cutover.
- Số reader còn pin source.
- Disk free space và staging size.
- Số lần retry/resume/abort.
- Rollback window còn lại.

Log vận hành cần có migration ID, generation, sequence range, source offset và error code. Không ghi payload nhạy cảm.

## 34. Kiểm thử migration và crash recovery

| Kịch bản | Kết quả mong đợi |
|---|---|
| Crash trước khi tạo staging | CURRENT vẫn source |
| Crash giữa batch | Resume/restart không bỏ hoặc nhân đôi record |
| Crash sau output force, trước progress | Batch được nhận diện hoặc ghi lại idempotently |
| Crash sau progress force | Output tương ứng đã bền vững |
| Transform lỗi một record | Fail/quarantine theo policy, không âm thầm bỏ |
| Disk full | Source vẫn đọc được, target không được publish |
| Crash khi ghi manifest | CURRENT cũ vẫn active |
| Crash trước atomic replace | Reader mới vẫn chọn source |
| Crash sau atomic replace | Reader mới chọn target |
| Reader đang pin source | Source không bị xóa |
| Writer phát sinh delta | Delta sau H được replay trước cutover |
| CURRENT đổi bởi migration khác | Job stale không được publish |
| Target checksum sai | Không cutover |
| Rollback trước write mới | Có thể publish source nếu policy cho phép |
| Rollback sau write mới | Không mất write; cần replay/transform |
| Restore backup | Generation và manifest khớp digest |

Test cần chạy process riêng và fault injection quanh write, force, rename và CURRENT replace. Chỉ unit test transform không đủ để kiểm tra durability.

## 35. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Sửa file nguồn tại chỗ | Crash để lại dữ liệu trộn version | Tạo generation mới |
| Dùng tên folder làm format version | Không truy vết được schema thực | Lưu format version trong manifest |
| Đọc CURRENT nhiều lần trong một request | Trộn generation | Pin một snapshot |
| Build target từ source đang thay đổi | Thiếu hoặc trùng write | Snapshot/high-water mark và delta log |
| Dual-write hai file không transaction | Hai generation lệch nhau | Transaction log chung hoặc tạm dừng write |
| Progress đi trước output force | Bỏ qua batch chưa bền vững | Force output trước progress |
| Publish trước verify | Reader mở generation hỏng | Validate toàn bộ trước cutover |
| Chọn target theo tên lớn nhất | Chọn nhầm staging/orphan | CURRENT là nguồn active |
| Xóa source ngay sau cutover | Mất rollback và reader cũ lỗi | Pin, retention và rollback window |
| Rollback pointer sau write mới | Mất dữ liệu phát sinh | Replay delta hoặc transform ngược |
| Dùng transform version mới để resume job cũ | Output không nhất quán | Gắn transform version vào job |
| Chỉ kiểm tra record count | Giá trị có thể sai dù count đúng | Cross-generation invariants |

## 36. Quy trình triển khai

Khi chuyển dữ liệu sang format/generation mới:

1. Xác định source format, target format và compatibility matrix.
2. Tạo migration ID cùng transform version bất biến.
3. Chọn source snapshot và high-water mark.
4. Pin source generation và backup trước migration.
5. Tạo staging generation riêng.
6. Transform theo batch với giới hạn memory.
7. Force output trước progress/checkpoint.
8. Xây lại index, Bloom filter và metadata.
9. Kiểm tra record count, checksum và cross-generation invariants.
10. Nếu writer vẫn hoạt động, replay delta sau high-water mark.
11. Lấy writer/metadata lock cho cutover ngắn.
12. Xác minh CURRENT/source generation chưa đổi.
13. Publish CURRENT atomically tới target.
14. Chuyển writer/reader theo compatibility policy.
15. Theo dõi target và giữ source trong rollback window.
16. Thu hồi source chỉ khi hết reader, backup, migration và rollback reference.

## Checklist thiết kế

Trước khi bắt đầu migration, hãy xác nhận:

- Source generation có bất biến và được pin không?
- Format version, generation ID và transform version có tách biệt không?
- Migration plan có ID duy nhất và có thể truy vết không?
- Target được ghi trong staging riêng không?
- Batch progress chỉ commit sau output force không?
- Retry có tránh append trùng hoặc bỏ record không?
- Write phát sinh trong migration có được dừng hoặc ghi delta không?
- Có replay delta trước cutover không?
- Reader có pin một generation xuyên suốt lượt đọc không?
- Output data/index/filter có được xác minh đầy đủ không?
- CURRENT có một điểm cutover duy nhất không?
- Source có được giữ cho reader, backup và rollback không?
- Rollback có xét write phát sinh sau cutover không?
- Có đủ disk headroom cho source và target cùng tồn tại không?
- Có crash test trước/sau force và atomic replace không?
- Chỉ xóa source sau khi mọi reference đã hết không?

## Kết luận

Di chuyển dữ liệu bằng generation mới tạo ra ranh giới rõ ràng giữa nguồn đã biết và kết quả đang xây dựng. Source được giữ nguyên; migration tạo output riêng, xác minh data/index/manifest rồi công bố bằng CURRENT. Reader cũ tiếp tục dùng generation cũ, reader mới chuyển sang generation mới sau điểm cutover.

Khi writer vẫn hoạt động, cần một chiến lược rõ ràng: tạm dừng write, replay change log sau high-water mark hoặc dual-write có transaction protocol. Không để update phát sinh biến mất giữa snapshot nguồn và thời điểm publish.

Migration cần có ID, transform version, progress bền vững, checksum, backup và recovery state machine. Rollback chỉ đơn giản trước khi target nhận write mới; sau đó phải bảo toàn delta. Chỉ thu hồi generation cũ khi reader, backup và rollback không còn tham chiếu. Cách làm này giúp thay đổi format có thể kiểm chứng và phục hồi mà không đặt dữ liệu duy nhất vào trạng thái nửa cũ nửa mới.

