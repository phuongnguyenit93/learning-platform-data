# Tách bộ đồng bộ dữ liệu để kiểm thử chính sách độ bền

Một repository lưu dữ liệu bằng file thường phải thực hiện nhiều bước: tạo file tạm, ghi đủ byte, đồng bộ nội dung xuống storage, publish file, rồi đồng bộ metadata thư mục nếu nền tảng hỗ trợ và chính sách yêu cầu. Nếu gọi trực tiếp FileChannel.force() rải rác trong repository, logic lưu trữ sẽ gắn chặt với cách đồng bộ của filesystem. Unit test khó kiểm tra repository đã chọn đúng mức durability, gọi force đúng thời điểm hay xử lý lỗi đồng bộ sau publish như thế nào.

Có thể tách phần đồng bộ dữ liệu thành một dependency riêng, thường gọi là durability synchronizer. Repository chịu trách nhiệm về định dạng record, thứ tự ghi và publish; synchronizer thực hiện thao tác force theo policy; policy mô tả mức bảo đảm mà use case cần. Nhờ dependency injection, test có thể thay synchronizer thật bằng fake để xác minh quyết định và thứ tự thao tác mà không cần giả lập mất điện trong mọi unit test.

Tách synchronizer không làm filesystem bền hơn một cách tự động. Fake chỉ chứng minh repository đã yêu cầu đồng bộ đúng theo hợp đồng. Việc dữ liệu thật sự sống sót sau process crash, OS crash hoặc power loss vẫn cần integration test trên filesystem và phần cứng mục tiêu. Bài học này xây dựng ranh giới đó, các mức durability, thứ tự atomic write, xử lý lỗi và chiến lược kiểm thử phù hợp cho Java file persistence.

## 1. Repository đang làm quá nhiều việc

Một repository đơn giản có thể chứa tất cả thao tác:

~~~java
try (FileChannel channel = FileChannel.open(
        temp, StandardOpenOption.WRITE)) {
    channel.write(ByteBuffer.wrap(bytes));
    channel.force(true);
}
Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
~~~

Đoạn mã ngắn nhưng đang trộn nhiều trách nhiệm:

- Chuyển object thành byte theo format.
- Ghi hết buffer, xử lý short write.
- Chọn force(false) hay force(true).
- Quyết định có cần đồng bộ directory metadata hay không.
- Publish temp file thành target.
- Xác định khi nào operation được xem là committed.
- Xử lý lỗi trước và sau publish.

Khi các quyết định này nằm lẫn trong repository, test thường phải kiểm tra file system side effect để suy ra policy. Khi cần hỗ trợ filesystem khác, repository lại chứa thêm nhánh theo nền tảng.

Tách synchronizer giúp repository nói rõ yêu cầu đồng bộ bằng một interface, còn implementation quyết định cách gọi API nền tảng.

## 2. Phân chia trách nhiệm

Một thiết kế có thể gồm:

~~~text
Application / Domain
        |
        v
  FileRepository
   |         |
   |         +------------------+
   v                            v
RecordCodec              DurabilityPolicy
   |                            |
   v                            v
Serialized bytes        DurabilitySynchronizer
                                |
                    +-----------+-----------+
                    |                       |
                    v                       v
             FileChannel.force       DirectorySyncer
                    |                       |
                    +-----------+-----------+
                                |
                           Filesystem
~~~

Repository điều phối protocol và giữ invariant. Codec chuyển record thành byte và ngược lại. DurabilityPolicy là lựa chọn của ứng dụng hoặc cấu hình store. DurabilitySynchronizer thực hiện force file; DirectorySyncer xử lý việc đồng bộ directory entry nếu nền tảng hỗ trợ.

Không để codec gọi force hoặc tự publish file. Không để synchronizer quyết định record nào hợp lệ hay transaction nào được commit. Mỗi thành phần có một hợp đồng hẹp để có thể kiểm thử độc lập.

## 3. Phân biệt flush, force và publish

Ba khái niệm thường bị gọi chung là “ghi xuống đĩa”, nhưng chúng khác nhau:

| Thao tác | Ý nghĩa |
|---|---|
| Flush buffer | Đẩy byte từ buffer của ứng dụng xuống channel hoặc stream |
| FileChannel.force | Yêu cầu cập nhật file được đẩy qua cache của hệ điều hành đến storage theo semantics của provider |
| Publish/rename | Làm tên file mới trở thành file đang được repository tham chiếu |
| Directory sync | Yêu cầu đồng bộ thay đổi directory entry nếu filesystem/provider hỗ trợ |

Gọi flush trên BufferedOutputStream không tương đương force. Gọi force trên file tạm không tự bảo đảm tên file mới sau rename đã bền vững qua power loss. Publish và durability của directory metadata là các bước riêng.

## 4. Xác định durability contract trước khi viết code

Chính sách phải trả lời:

- Khi API trả thành công, byte nào phải được force?
- Metadata của file có cần được force cùng content không?
- Directory entry sau create/rename/delete có cần được đồng bộ không?
- Nếu provider không hỗ trợ directory sync thì có được tiếp tục không?
- Nếu force thất bại trước publish, repository trả kết quả gì?
- Nếu directory sync thất bại sau publish, operation đã hiển thị nhưng durability chưa được xác nhận thì xử lý ra sao?

Không có một mức policy phù hợp cho mọi file. Cache có thể chấp nhận mất dữ liệu và rebuild. Hồ sơ giao dịch hoặc metadata quan trọng thường cần mức bảo đảm cao hơn. Chọn policy dựa trên hậu quả mất dữ liệu, RPO/RTO và đặc tính storage.

## 5. Các mức đồng bộ file

Java FileChannel.force(boolean metaData) có hai lựa chọn chính:

| Chế độ | Gọi API | Ý nghĩa yêu cầu |
|---|---|---|
| NONE | Không gọi force | Ứng dụng không yêu cầu force qua synchronizer |
| DATA | force(false) | Force nội dung file; metadata không được yêu cầu đầy đủ |
| DATA_AND_METADATA | force(true) | Force nội dung và metadata của file |

NONE không có nghĩa dữ liệu chắc chắn chưa xuống storage; hệ điều hành có thể ghi tự nhiên. Nó chỉ có nghĩa ứng dụng không yêu cầu force qua protocol này.

force(true) không tạo transaction giữa nhiều file và không tự đồng bộ directory entry của file. Trên non-local storage, Java API cũng không đảm bảo byte đã được chuyển đến thiết bị vật lý theo cùng semantics như local storage. Cần xác minh provider và tài liệu filesystem.

## 6. Directory sync là một capability riêng

Sau khi rename temp thành target, directory entry đã thay đổi. Một số nền tảng cho phép mở directory và force channel để tăng bảo đảm cho thay đổi tên file; một số provider không hỗ trợ hoặc có semantics khác.

Java NIO không cung cấp một cách directory sync portable hoạt động đồng nhất trên mọi OS và filesystem. Vì vậy nên biểu diễn capability này qua một interface riêng và chọn implementation đã kiểm thử trên nền tảng đích.

Đừng viết một hàm chung rồi giả định FileChannel.open(directory, READ) luôn hoạt động. Cũng đừng nuốt mọi IOException rồi báo sync thành công. Nếu policy yêu cầu directory sync mà provider không hỗ trợ, startup validation hoặc operation phải từ chối mức guarantee đó.

## 7. Định nghĩa policy có kiểu

Một policy nhỏ có thể dùng enum:

Các ví dụ dùng record và switch arrow; giả định JDK 17 trở lên.

~~~java
enum FileSyncMode {
    NONE,
    DATA,
    DATA_AND_METADATA
}

enum DirectorySyncMode {
    NONE,
    BEST_EFFORT,
    REQUIRED
}

record DurabilityPolicy(
        FileSyncMode fileSync,
        DirectorySyncMode directorySync) {

    DurabilityPolicy {
        if (fileSync == null || directorySync == null) {
            throw new IllegalArgumentException("Sync modes are required");
        }
    }
}
~~~

BEST_EFFORT cho phép provider không hỗ trợ directory sync nhưng phải ghi nhận capability bị thiếu. Chỉ kết quả NOT_SUPPORTED đã được xác định rõ mới được xem là thiếu capability có thể chấp nhận; IOException do permission, media hoặc I/O failure vẫn phải được báo. REQUIRED yêu cầu bước đó phải thành công; nếu không, repository không được tuyên bố durability contract đã đạt.

Policy nên được cấu hình theo loại dữ liệu hoặc operation. Tránh cho từng controller tự truyền boolean force vì dễ tạo ra nhiều mức durability không nhất quán.

## 8. Tách interface synchronizer

Interface chỉ nhận channel đã mở và policy rõ:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;

enum DirectorySyncResult {
    SYNCED,
    NOT_SUPPORTED
}

interface DurabilitySynchronizer {
    void syncFile(FileChannel channel, FileSyncMode mode)
            throws IOException;

    DirectorySyncResult syncDirectory(Path directory)
            throws IOException;
}
~~~

Repository không cần biết implementation dùng FileChannel.force, native API hay một provider-specific mechanism. Interface không nhận byte[] để tránh biến synchronizer thành một nơi ghi file khác.

DirectorySyncResult biểu diễn rõ việc provider không hỗ trợ. IOException vẫn dành cho lỗi I/O thực tế. Không đổi mọi lỗi thành NOT_SUPPORTED vì permission denied hoặc I/O error không phải capability thiếu.

## 9. Implementation cho file channel

Implementation Java NIO cho file sync có thể rất nhỏ:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;

final class NioDurabilitySynchronizer {
    void syncFile(FileChannel channel, FileSyncMode mode)
            throws IOException {
        switch (mode) {
            case NONE -> {
                // No force request.
            }
            case DATA -> channel.force(false);
            case DATA_AND_METADATA -> channel.force(true);
        }
    }
}
~~~

Ví dụ này là bản tối giản chỉ minh họa ánh xạ mode sang FileChannel.force. Khi cần ghép directory sync và test seam cho cờ metadata, dùng DefaultDurabilitySynchronizer ở phần tiếp theo thay cho class tối giản này.

Không gọi force sau khi channel đã đóng. Repository phải giữ channel mở đến khi synchronizer hoàn tất.

## 10. DirectorySyncer theo nền tảng

Tách directory sync thành interface:

~~~java
import java.io.IOException;
import java.nio.file.Path;

interface DirectorySyncer {
    DirectorySyncResult sync(Path directory) throws IOException;
}

final class UnsupportedDirectorySyncer implements DirectorySyncer {
    @Override
    public DirectorySyncResult sync(Path directory) {
        return DirectorySyncResult.NOT_SUPPORTED;
    }
}
~~~

UnsupportedDirectorySyncer phù hợp khi ứng dụng chạy trên provider không có implementation directory sync. Nếu policy là REQUIRED, repository sẽ từ chối báo thành công. Nếu BEST_EFFORT, repository có thể tiếp tục nhưng cần phát metric và warning. Implementation không được biến IOException thông thường thành NOT_SUPPORTED.

Một implementation cụ thể cho OS/provider có thể dùng API được hỗ trợ trên nền tảng đó. Hãy tách implementation này khỏi phần portable và kiểm thử trên đúng filesystem production.

## 11. Ghép hai adapter thành synchronizer

Ví dụ implementation điều phối:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;

@FunctionalInterface
interface ChannelForce {
    void force(FileChannel channel, boolean metadata) throws IOException;
}

final class DefaultDurabilitySynchronizer implements DurabilitySynchronizer {

    private final DirectorySyncer directorySyncer;
    private final ChannelForce channelForce;

    DefaultDurabilitySynchronizer(
            DirectorySyncer directorySyncer,
            ChannelForce channelForce) {
        this.directorySyncer = directorySyncer;
        this.channelForce = channelForce;
    }

    @Override
    public void syncFile(FileChannel channel, FileSyncMode mode)
            throws IOException {
        if (mode == FileSyncMode.NONE) {
            return;
        }
        channelForce.force(
                channel, mode == FileSyncMode.DATA_AND_METADATA);
    }

    @Override
    public DirectorySyncResult syncDirectory(Path directory)
            throws IOException {
        return directorySyncer.sync(directory);
    }
}
~~~

Production có thể inject ChannelForce bằng lambda gọi channel.force(metadata). Khi mode là DATA, cờ metadata là false; DATA_AND_METADATA truyền true. NONE trả về trước khi gọi ChannelForce.

Trong unit test adapter, inject một ChannelForce ghi lại boolean metadata để xác minh hai mode ánh xạ đúng. Test fake synchronizer ở phần sau kiểm tra repository truyền đúng FileSyncMode; đây là hai ranh giới test khác nhau.

Ví dụ kiểm tra mapping bằng ChannelForce fake:

~~~java
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.List;

static void verifyForceModeMapping(
        Path existingTempFile,
        DirectorySyncer directorySyncer) throws Exception {
    List<Boolean> metadataFlags = new ArrayList<>();
    ChannelForce recorder =
            (channel, metadata) -> metadataFlags.add(metadata);
    var synchronizer =
            new DefaultDurabilitySynchronizer(directorySyncer, recorder);

    try (FileChannel channel = FileChannel.open(
            existingTempFile, StandardOpenOption.WRITE)) {
        synchronizer.syncFile(channel, FileSyncMode.DATA);
        synchronizer.syncFile(channel, FileSyncMode.DATA_AND_METADATA);
        synchronizer.syncFile(channel, FileSyncMode.NONE);
    }

    if (!metadataFlags.equals(List.of(false, true))) {
        throw new AssertionError("Unexpected force metadata flags");
    }
}
~~~

Hàm này test mapping của adapter mà không gọi force thật. Trong test suite, existingTempFile nên là file tạm do JUnit tạo và xóa sau test.

## 12. Repository chịu trách nhiệm thứ tự thao tác

Protocol ghi một file mới hoặc thay thế file hiện có thường gồm:

1. Xác thực key và serialize record.
2. Tạo temp file duy nhất trong cùng directory với target.
3. Ghi hết byte, xử lý short write.
4. Force temp file theo FileSyncMode.
5. Đóng channel.
6. Validate checksum/length nếu protocol yêu cầu.
7. Atomic move temp thành target theo provider contract.
8. Sync parent directory nếu policy yêu cầu.
9. Ghi nhận commit và trả Stored.

Thứ tự này quan trọng. Nếu publish trước khi force temp, target có thể trỏ đến dữ liệu chưa được force. Với ATOMIC_MOVE, hành vi khi target đã tồn tại phụ thuộc implementation; repository phải xác minh semantics thay thế target của provider. Nếu trả success trước directory sync trong policy REQUIRED, ứng dụng đã hứa mức durability chưa được xác nhận.

## 13. Ghi hết ByteBuffer

FileChannel.write có thể ghi ít byte hơn số byte còn lại. Không giả định một lần write ghi toàn bộ payload:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, byte[] bytes)
        throws IOException {
    ByteBuffer buffer = ByteBuffer.wrap(bytes);
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written < 0) {
            throw new IOException("Unexpected end while writing");
        }
        if (written == 0) {
            throw new IOException("Write made no progress");
        }
    }
}
~~~

Với blocking FileChannel thông thường, vòng lặp xử lý short write. Nếu dùng channel non-blocking hoặc abstraction khác, cần xử lý trường hợp write trả 0 để tránh busy loop; ví dụ này không phải non-blocking writer.

## 14. Pseudocode của repository với synchronizer

Luồng điều phối có thể viết:

~~~java
Path temp = createTempBeside(target);
boolean published = false;

try {
    try (FileChannel channel = openForWrite(temp)) {
        writeFully(channel, serializedRecord);
        synchronizer.syncFile(channel, policy.fileSync());
    }

    validateTemp(temp, expectedDigest);
    atomicPublish(temp, target);
    published = true;

    if (policy.directorySync() != DirectorySyncMode.NONE) {
        DirectorySyncResult result =
                synchronizer.syncDirectory(target.getParent());

        if (result == DirectorySyncResult.NOT_SUPPORTED
                && policy.directorySync() == DirectorySyncMode.REQUIRED) {
            throw new DirectorySyncRequiredException();
        }
    }

    return Stored.INSTANCE;
} finally {
    if (!published) {
        try {
            deleteTempIfPresent(temp);
        } catch (IOException cleanupFailure) {
            logCleanupFailure(cleanupFailure);
        }
    }
}
~~~

Đây là pseudocode thể hiện thứ tự, các hàm helper và result type phải được triển khai trong repository thực tế. Cleanup thật nên giữ exception gốc và gắn lỗi xóa temp dưới dạng suppressed/logged failure. DirectorySyncRequiredException xảy ra sau publish nên target có thể đã nhìn thấy; không được hiểu nó giống lỗi trước publish. Phần tiếp theo trình bày cách giữ trạng thái này.

## 15. Phân biệt lỗi trước và sau publish

Lỗi force file xảy ra trước publish: target cũ vẫn được giữ nếu protocol chỉ publish sau khi force thành công. Temp có thể được dọn theo policy sau khi xác minh.

Lỗi directory sync xảy ra sau atomic move: target mới có thể đã được publish và reader có thể nhìn thấy nó, nhưng mức durability yêu cầu chưa được xác nhận. Không xóa target mới rồi khôi phục target cũ một cách mù quáng; thao tác đó có thể làm mất dữ liệu hoặc tạo trạng thái khác.

Repository nên trả trạng thái outcome chưa xác định hoặc durability chưa xác nhận, kèm operation ID và stage. Caller reconcile bằng manifest/operation ledger trước khi gửi write mới.

## 16. Mô hình trạng thái ghi

Một write operation có thể theo state machine:

~~~text
NEW
 |
 v
TEMP_CREATED
 |
 v
BYTES_WRITTEN
 |
 v
FILE_SYNCED
 |
 v
PUBLISHED
 |
 v
DIRECTORY_SYNCED
 |
 v
COMMITTED

Failure before PUBLISHED -> NOT_PUBLISHED
Failure after PUBLISHED  -> OUTCOME_OR_DURABILITY_UNKNOWN
~~~

State phải được ghi vào journal/operation ledger nếu ứng dụng cần phục hồi sau process crash. Một biến boolean trong RAM chỉ giúp điều khiển cleanup trong lần chạy hiện tại, không phải recovery record bền vững.

## 17. Không xóa temp nếu operation có thể đang được phục hồi

Cleanup temp cần kiểm tra operation ownership, age, generation và lease. Nếu crash xảy ra sau force nhưng trước publish, temp có thể là ứng viên để resume hoặc bỏ. Không xóa chỉ dựa trên suffix .tmp.

Nếu temp được đặt tên theo operation ID:

- Manifest/journal cho biết temp thuộc operation nào.
- Recovery kiểm tra checksum và trạng thái commit.
- Temp chưa publish có thể được verify rồi tiếp tục hoặc dọn.
- Temp thuộc operation đang active không bị cleanup worker xóa.

Synchronizer không chịu trách nhiệm cleanup; repository và recovery coordinator mới hiểu lifecycle của file.

## 18. Policy theo loại dữ liệu

Ví dụ:

| Loại dữ liệu | File sync | Directory sync | Lý do |
|---|---|---|---|
| Cache có thể rebuild | NONE hoặc DATA | NONE | Chấp nhận mất cache |
| Temp trung gian | DATA khi cần resume | BEST_EFFORT | Tùy chi phí tạo lại |
| Snapshot quan trọng | DATA_AND_METADATA | REQUIRED nếu platform hỗ trợ và contract yêu cầu | Cần bảo vệ nội dung và publish |
| Manifest CURRENT | DATA_AND_METADATA | REQUIRED theo platform contract | Quyết định generation active |
| Debug log | Theo batch hoặc NONE | NONE | Không phải nguồn dữ liệu chính |

Đây là ví dụ, không phải mặc định cho mọi ứng dụng. Nếu platform không hỗ trợ directory sync nhưng policy yêu cầu, phải chọn một kiến trúc hoặc durability contract khác thay vì âm thầm hạ mức.

## 19. Policy là một phần của cấu hình store

Không để mỗi call site tự quyết định mức sync. Đặt policy trong cấu hình theo store hoặc loại record:

~~~yaml
storage:
  durability:
    recordFileSync: DATA_AND_METADATA
    directorySync: REQUIRED
    unsupportedDirectorySync: FAIL_STARTUP
~~~

Tên field chỉ mang tính minh họa. Startup validation cần kiểm tra platform capability trước khi nhận write nếu policy là REQUIRED. Nếu capability chỉ được phát hiện khi gọi API, lần ghi đầu tiên có thể publish rồi mới biết không thể hoàn tất durability contract.

Có thể dùng BEST_EFFORT cho một số workload, nhưng phải phát metric và ghi rõ giới hạn trong operational contract.

## 20. Dependency injection để thay synchronizer trong test

Repository nhận interface qua constructor:

~~~java
final class FileDocumentRepository {
    private final DurabilitySynchronizer synchronizer;
    private final DurabilityPolicy policy;

    FileDocumentRepository(
            DurabilitySynchronizer synchronizer,
            DurabilityPolicy policy) {
        this.synchronizer = synchronizer;
        this.policy = policy;
    }
}
~~~

Production inject DefaultDurabilitySynchronizer cùng DirectorySyncer đã được xác minh. Unit test inject RecordingSynchronizer hoặc FailingSynchronizer.

Không tạo synchronizer bằng new bên trong từng method. Làm vậy khiến test khó thay thế và policy bị phân tán.

## 21. Fake synchronizer để kiểm tra policy

Fake có thể ghi nhận lời gọi:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

final class RecordingSynchronizer implements DurabilitySynchronizer {
    final List<String> events = new ArrayList<>();
    FileSyncMode lastFileMode;

    @Override
    public void syncFile(FileChannel channel, FileSyncMode mode) {
        events.add("file-sync");
        lastFileMode = mode;
    }

    @Override
    public DirectorySyncResult syncDirectory(Path directory) {
        events.add("directory-sync");
        return DirectorySyncResult.SYNCED;
    }
}
~~~

Fake không gọi force thật. Nó giúp kiểm tra repository đã yêu cầu đúng mode và có gọi directory sync khi policy yêu cầu. Không dùng kết quả fake để kết luận dữ liệu đã bền vững trên thiết bị.

## 22. Kiểm tra policy NONE, DATA và DATA_AND_METADATA

Các unit test nên xác minh:

- NONE có thể được truyền vào synchronizer, nhưng không gọi FileChannel.force.
- DATA yêu cầu force(false).
- DATA_AND_METADATA yêu cầu force(true).
- DirectorySyncMode.NONE không gọi directory sync.
- BEST_EFFORT ghi nhận NOT_SUPPORTED nhưng không biến nó thành SYNCED.
- REQUIRED từ chối completion nếu directory sync không hỗ trợ.

Fake synchronizer xác minh repository chuyển đúng mode. ChannelForce fake xác minh adapter ánh xạ DATA thành false và DATA_AND_METADATA thành true. Contract test với FileChannel thật kiểm tra adapter hoạt động trên provider, nhưng việc đọc lại byte không tự chứng minh metadata flag nào đã được truyền.

## 23. Kiểm tra thứ tự force và publish

Một test quan trọng cần xác nhận:

~~~text
write temp
   |
   v
file sync
   |
   v
atomic publish
   |
   v
directory sync
   |
   v
return committed
~~~

Có thể inject publisher hoặc một test observer để ghi event của publish. Một cách khác là fake synchronizer kiểm tra temp đã tồn tại và có đúng size khi syncFile được gọi, sau đó kiểm tra target đã tồn tại khi syncDirectory được gọi.

Không nên chỉ assert cuối cùng target tồn tại. Test đó không phát hiện repository đã publish trước khi force.

## 24. Test lỗi file sync

FailingSynchronizer có thể ném IOException ở file sync:

~~~java
final class FailingFileSynchronizer
        implements DurabilitySynchronizer {

    @Override
    public void syncFile(FileChannel channel, FileSyncMode mode)
            throws IOException {
        throw new IOException("injected file sync failure");
    }

    @Override
    public DirectorySyncResult syncDirectory(Path directory) {
        return DirectorySyncResult.SYNCED;
    }
}
~~~

Assertion:

- Atomic publish không được gọi.
- Target cũ vẫn giữ nguyên.
- Repository không trả Stored.
- Temp được xử lý theo cleanup policy.
- Error report xác định stage FILE_SYNC.

Đây là unit test về control flow. Nó không mô phỏng disk controller hoặc power loss.

## 25. Test directory sync không hỗ trợ

Test hai policy:

| Policy | DirectorySyncer trả về | Kết quả |
|---|---|---|
| BEST_EFFORT | NOT_SUPPORTED | Có thể hoàn tất với warning/capability metric |
| REQUIRED | NOT_SUPPORTED | Không báo durability contract đạt |

Với REQUIRED, nếu target đã publish trước khi nhận NOT_SUPPORTED, kết quả phải thể hiện published-but-unconfirmed. Không được khẳng định target chưa tồn tại.

## 26. Test lỗi directory sync sau publish

Inject IOException ở bước directory sync:

- Xác nhận atomic publish đã xảy ra.
- Xác nhận target mới có thể đọc được trong process hiện tại.
- Repository trả outcome phù hợp như PUBLISHED_DURABILITY_UNCONFIRMED.
- Operation ID được giữ để reconciliation.
- Retry không tạo một logical record mới.

Không tự động rollback target vì directory sync thất bại. Rollback cũng là một thao tác ghi mới và có thể thất bại theo cách tương tự.

## 27. Test durability policy không đồng nghĩa test durability vật lý

Phân biệt các tầng:

| Loại test | Có thể chứng minh | Không thể tự chứng minh |
|---|---|---|
| Unit test với fake | Policy và thứ tự gọi | Byte đã xuống thiết bị |
| Contract test synchronizer thật | Adapter gọi API và xử lý lỗi đúng | Power-loss guarantee của filesystem |
| Integration test filesystem | Semantics trên OS/provider cụ thể | Hành vi mọi môi trường khác |
| Process crash test | Recovery sau process termination | Cache mất do OS/power loss |
| VM/host reset test | Một phần hành vi sau OS reset | Mọi loại hardware failure |
| Hardware power-loss test | Hành vi trên thiết bị và setup thử nghiệm | Mọi thiết bị/storage provider |

Không ghi trong tài liệu vận hành rằng “unit test force passed nên dữ liệu chống mất điện”. Unit test không thể chứng minh điều đó.

## 28. Contract test cho synchronizer thật

Contract test có thể:

1. Tạo file tạm trong thư mục test.
2. Ghi payload qua FileChannel.
3. Gọi synchronizer với DATA hoặc DATA_AND_METADATA.
4. Đóng channel.
5. Mở lại file và xác minh byte.
6. Kiểm tra lỗi được propagate đúng.

Test này xác minh implementation có thể thực hiện API call và file đọc lại được. Nó không thể mô phỏng việc cache thiết bị bị mất ngay sau force.

DirectorySyncer cần contract test riêng trên OS/provider mà ứng dụng hỗ trợ. Nếu không hỗ trợ, test phải xác nhận NOT_SUPPORTED chứ không giả lập thành công.

## 29. Integration test trên filesystem mục tiêu

Chạy test trên cùng loại filesystem, mount options và JDK/provider với production:

- Local NTFS/ext4/XFS/APFS tùy nền tảng được hỗ trợ.
- Persistent volume của container platform.
- NFS/SMB nếu thực tế sử dụng.
- Storage có encryption hoặc caching layer nếu ảnh hưởng durability.

Đo latency force và publish. Một policy mạnh hơn có thể tăng tail latency đáng kể. Cần đặt timeout và capacity budget phù hợp.

## 30. Fault injection tại các ranh giới

Tiêm lỗi sau từng bước:

| Điểm lỗi | Kết quả cần xác minh |
|---|---|
| Sau tạo temp | Không có target mới |
| Giữa ghi payload | Temp partial không được publish |
| Sau ghi, trước force | Target cũ còn nguyên |
| Force file lỗi | Không publish |
| Sau force, trước rename | Recovery nhận biết temp đã force nhưng chưa publish |
| Atomic move lỗi | Target cũ còn nguyên theo provider contract |
| Sau move, trước directory sync | Outcome published nhưng durability chưa xác nhận |
| Directory sync lỗi | Không báo commit chắc chắn nếu policy REQUIRED |
| Sau directory sync, trước ACK | Retry cùng operation ID không duplicate |

Test cần giữ oracle để so sánh logical state sau restart.

## 31. Bảo đảm thứ tự giữa data và manifest

Nếu một generation gồm data file và manifest:

1. Ghi data temp.
2. Force data.
3. Publish data immutable.
4. Ghi manifest temp trỏ đến data mới.
5. Force manifest temp.
6. Publish manifest/CURRENT.
7. Sync directory metadata theo policy.
8. Chỉ lúc này generation mới được coi là active theo contract.

Manifest không được publish trước data. Nếu crash sau publish data nhưng trước manifest, data mới chỉ là orphan candidate và không được reader dùng như active generation.

Synchronizer chỉ force từng file; repository/generation publisher điều phối thứ tự toàn protocol.

## 32. Batching và hiệu năng

Force sau mỗi record có thể rất tốn kém. Một số workload dùng group commit:

- Gom nhiều record vào một batch.
- Ghi đầy đủ batch vào log.
- Force một lần.
- Ghi commit marker/checkpoint.
- Trả kết quả cho các operation trong batch.

Batching thay đổi latency và failure semantics. Nếu process crash trước force, cả batch có thể mất; nếu crash sau force nhưng trước ACK, client có thể retry. Cần idempotency key và recovery marker.

Không hạ policy âm thầm chỉ để tăng throughput. Nếu chuyển từ force mỗi record sang group commit, phải sửa durability contract và test RPO.

## 33. Phân biệt data force và metadata force

DATA có thể phù hợp khi record được append vào file đã có và metadata file không thay đổi theo yêu cầu của workload. DATA_AND_METADATA cần thiết khi kích thước, timestamp hoặc metadata file liên quan đến recovery contract.

force(true) không bảo đảm mọi metadata của parent directory đã durable. Với create/rename/delete, directory sync là concern riêng.

Không suy luận rằng force(false) luôn đủ cho mọi append-only log. Header, file length, allocation và recovery marker có thể cần metadata theo format và filesystem.

## 34. Cấu hình và quan sát policy

Log/metric nên ghi:

- Store ID và loại record.
- FileSyncMode.
- DirectorySyncMode.
- Directory sync capability.
- Force latency.
- Directory sync latency.
- Force failures theo stage.
- Published-but-unconfirmed count.
- Group commit size và flush interval.

Không ghi absolute path, payload hoặc secret trong metric labels. Khi policy REQUIRED không khả dụng, readiness nên fail hoặc store ở read-only theo contract.

## 35. Test migration giữa các policy

Khi thay policy:

- Test config cũ có default tương thích.
- Test config thiếu field.
- Test policy REQUIRED trên provider không hỗ trợ directory sync.
- Test rollout không có instance dùng policy yếu hơn ngoài dự kiến.
- Test backup/restore vẫn giữ durability contract.
- Test group commit thay đổi RPO/RTO.

Nếu các instance chạy rolling deployment và cùng ghi store, chúng phải dùng policy tương thích. Một writer force DATA_AND_METADATA trong khi writer khác bỏ force có thể làm guarantee của store không còn rõ ràng.

## 36. Checklist thiết kế

- Repository không gọi force trực tiếp ở nhiều nơi.
- DurabilitySynchronizer được inject qua interface.
- Directory sync có interface/capability riêng.
- Policy phân biệt NONE, DATA, DATA_AND_METADATA.
- Directory policy phân biệt NONE, BEST_EFFORT, REQUIRED.
- Provider không hỗ trợ không bị giả vờ là đã sync.
- Repository ghi đủ buffer trước khi force.
- Force file xảy ra trước atomic publish.
- Directory sync xảy ra sau publish khi được yêu cầu.
- Lỗi sau publish được phân biệt với lỗi trước publish.
- Operation ID và reconciliation xử lý outcome chưa xác định.
- Fake synchronizer kiểm tra policy và thứ tự gọi.
- Integration test dùng synchronizer thật trên filesystem mục tiêu.
- Crash test phân biệt process crash với OS/power loss.
- Metrics đo latency và failure theo stage.
- Policy thay đổi có review về RPO/RTO và group commit.

Tách bộ đồng bộ dữ liệu giúp repository tập trung vào format, transaction và thứ tự publish, trong khi synchronizer thực hiện yêu cầu force theo durability policy. Fake synchronizer làm cho unit test kiểm tra được mode và trình tự gọi; DirectorySyncer biểu diễn rõ khác biệt giữa các nền tảng. Hãy giữ ranh giới giữa “đã gọi force”, “đã publish” và “đã xác nhận durability”. Lỗi trước publish có thể giữ target cũ; lỗi sau publish cần outcome chưa xác định và reconciliation. Cuối cùng, chỉ integration/crash test trên filesystem mục tiêu mới cung cấp bằng chứng thực tế về semantics của môi trường triển khai.
