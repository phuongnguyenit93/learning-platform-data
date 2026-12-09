# Đặt ranh giới giữa nghiệp vụ và bộ lưu trữ trên tệp

Ứng dụng Java dùng file để lưu dữ liệu bền vững cần một ranh giới rõ giữa nghiệp vụ và cơ chế lưu trữ. Nghiệp vụ quyết định một tài liệu được tạo, đổi tên, phát hành hay xóa khi nào. Bộ lưu trữ quyết định tài liệu được ánh xạ thành file nào, encode ra byte ra sao, ghi nguyên tử như thế nào, khóa ra sao và khôi phục sau sự cố thế nào.

Nếu lớp nghiệp vụ tự gọi `Files.readAllBytes`, ghép `Path`, bắt `IOException` và tự chọn tên file, chi tiết filesystem sẽ lan khắp ứng dụng. Khi đổi format, thêm checksum, chuyển root hoặc bổ sung journal, nhiều use case phải sửa theo. Ngược lại, nếu adapter file tự quyết định quy tắc nghiệp vụ như quyền phát hành hoặc trạng thái tài liệu, logic sẽ bị khóa vào một implementation lưu trữ.

Bài này xây dựng ranh giới theo hướng dependency inversion: domain giữ quy tắc nghiệp vụ; application layer điều phối use case qua một port; adapter file triển khai port bằng `Path`, `Files`, `FileChannel`, codec và cơ chế durability. Cách tổ chức này giúp kiểm thử từng lớp, thay đổi format có kiểm soát và xác định chính xác phạm vi mà file storage có thể bảo đảm.

Các ví dụ dùng Java 17 trở lên để sử dụng record. Có thể thay record bằng class nếu project dùng Java cũ hơn. Những đoạn code tập trung vào cấu trúc và hợp đồng; các chi tiết OS-specific như force directory, atomic replacement trên target đã tồn tại và semantics của file lock phải được kiểm chứng trên filesystem triển khai.

## 1. Hai loại quyết định cần tách biệt

Một ứng dụng quản lý tài liệu có thể có các quyết định sau:

| Quyết định nghiệp vụ | Quyết định lưu trữ |
|---|---|
| ID tài liệu có hợp lệ không? | ID được ánh xạ thành tên file nào? |
| Tiêu đề có được để trống không? | Chuỗi được encode UTF-8 hay binary? |
| Ai được phép phát hành? | File được tạo trong thư mục nào? |
| Tài liệu có thể chuyển trạng thái nào? | Ghi bằng temp file và atomic move ra sao? |
| Revision nào được phép cập nhật? | So sánh revision và khóa file thế nào? |
| Khi xóa, nghiệp vụ cần giữ tombstone bao lâu? | Tombstone nằm trong file riêng hay journal? |

Domain và application layer sở hữu cột bên trái. File adapter sở hữu cột bên phải. Hợp đồng giữa chúng mô tả ý nghĩa của thao tác, các lỗi có thể xảy ra và mức đảm bảo mà caller được nhận.

`Path`, `Files`, `FileChannel`, `FileLock`, tên file, thư mục staging, byte format và checksum không nên xuất hiện trong entity hoặc use case. Domain không cần biết một tài liệu nằm trong `documents/abc.doc` hay trong một implementation khác.

## 2. Kiến trúc theo lớp và dependency inversion

Một layout nhỏ có thể tổ chức như sau:

~~~text
application/
  RenameDocument.java
  PublishDocument.java
  port/
    DocumentRepository.java

domain/
  Document.java
  DocumentId.java
  DocumentPolicy.java

adapter/
  file/
    FileDocumentRepository.java
    DocumentCodec.java
    BinaryDocumentCodec.java
    AtomicFileWriter.java
    RootLock.java

bootstrap/
  ApplicationConfiguration.java
~~~

Luồng phụ thuộc:

~~~text
       Bootstrap / Dependency Injection
                    |
                    v
            Application Use Case
                    |
                    v
          DocumentRepository port
                    ^
                    |
       FileDocumentRepository adapter
                    |
          Path / Files / FileChannel
                    |
               Filesystem
~~~

Application layer phụ thuộc vào interface `DocumentRepository`. File adapter phụ thuộc vào interface đó để triển khai. Domain không phụ thuộc adapter. Bootstrap là nơi lắp các implementation cụ thể với nhau.

Đây là dependency inversion: policy cấp cao không phụ thuộc chi tiết filesystem. Chi tiết filesystem phụ thuộc vào hợp đồng do application cần.

## 3. Giữ domain model thuần nghiệp vụ

ID nên là value object có quy tắc hợp lệ rõ ràng:

~~~java
import java.util.Objects;
import java.util.UUID;

public record DocumentId(UUID value) {
    public DocumentId {
        Objects.requireNonNull(value, "value");
    }

    public static DocumentId newId() {
        return new DocumentId(UUID.randomUUID());
    }
}
~~~

`DocumentId` không cung cấp `toPath()` hoặc `fileName()`. Việc ánh xạ ID thành pathname là chi tiết của adapter.

Entity có thể chứa trạng thái và hành vi nghiệp vụ:

~~~java
import java.time.Instant;
import java.util.Objects;

public record Document(
        DocumentId id,
        String title,
        String body,
        long revision,
        Instant updatedAt,
        DocumentStatus status) {

    public Document {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(title, "title");
        Objects.requireNonNull(body, "body");
        Objects.requireNonNull(updatedAt, "updatedAt");
        Objects.requireNonNull(status, "status");
        if (title.isBlank()) {
            throw new IllegalArgumentException("Title must not be blank");
        }
        if (revision < 0) {
            throw new IllegalArgumentException("Revision must not be negative");
        }
    }

    public Document rename(String newTitle, Instant now) {
        if (status == DocumentStatus.PUBLISHED) {
            throw new IllegalStateException("Published document cannot be renamed");
        }
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException("Title must not be blank");
        }
        return new Document(id, newTitle, body, revision, now, status);
    }

    public Document withRevision(long nextRevision) {
        return new Document(id, title, body, nextRevision, updatedAt, status);
    }
}
~~~

Trạng thái là một kiểu domain:

~~~java
public enum DocumentStatus {
    DRAFT,
    REVIEW,
    PUBLISHED,
    ARCHIVED
}
~~~

Entity không import `java.nio.file`, không chứa `IOException`, và không biết file đang ở trạng thái temp hay đã được rename. Quy tắc như “không đổi tên tài liệu đã phát hành” thuộc domain; quy tắc như “ghi file mới rồi publish bằng atomic move” thuộc adapter.

## 4. Định nghĩa port bằng ngôn ngữ nghiệp vụ

Repository interface là hợp đồng mà use case cần. Nó nên biểu đạt thao tác trên aggregate, không phơi API filesystem:

~~~java
import java.util.Optional;

public interface DocumentRepository {
    Optional<Document> findById(DocumentId id);

    Document insert(Document document);

    Document update(Document document, long expectedRevision);

    void delete(DocumentId id, long expectedRevision);
}
~~~

Hợp đồng phải được mô tả rõ hơn chữ ký:

- `findById` trả `Optional.empty()` chỉ khi tài liệu thực sự không tồn tại.
- File bị hỏng, không đọc được hoặc sai version phải được báo thành lỗi lưu trữ, không được giả thành “không tìm thấy”.
- `insert` không ghi đè tài liệu cùng ID đã tồn tại.
- `update` chỉ thành công khi revision hiện tại bằng `expectedRevision`.
- `update` trả về entity với revision mới.
- `delete` phải kiểm tra revision để tránh xóa nhầm dữ liệu đã được người khác cập nhật.
- Mỗi thao tác đơn lẻ phải nêu rõ tính nguyên tử và durability contract.

Hợp đồng không nên hứa transaction nhiều aggregate nếu adapter chỉ ghi từng file độc lập. Nếu use case cần cập nhật nhiều aggregate như một đơn vị, phải có transaction protocol riêng hoặc dùng một storage engine hỗ trợ transaction.

## 5. Application layer điều phối use case

Use case chỉ làm việc qua port:

~~~java
import java.time.Clock;
import java.util.Objects;

public final class RenameDocument {
    private final DocumentRepository documents;
    private final Clock clock;

    public RenameDocument(DocumentRepository documents, Clock clock) {
        this.documents = Objects.requireNonNull(documents);
        this.clock = Objects.requireNonNull(clock);
    }

    public Document execute(DocumentId id, String newTitle) {
        Document current = documents.findById(id)
            .orElseThrow(() -> new DocumentNotFoundException(id));

        Document renamed = current.rename(newTitle, clock.instant());
        return documents.update(renamed, current.revision());
    }
}
~~~

`DocumentNotFoundException` là lỗi ở application/domain boundary, ví dụ:

~~~java
public final class DocumentNotFoundException extends RuntimeException {
    public DocumentNotFoundException(DocumentId id) {
        super("Document not found: " + id.value());
    }
}
~~~

Use case không tạo thư mục, không tự retry `IOException`, không chọn encoding và không gọi `Files.move`. Nó chỉ tải aggregate, áp dụng hành vi domain rồi yêu cầu repository cập nhật với revision đã đọc.

Việc kiểm tra revision ở adapter là cần thiết vì giữa `findById` và `update`, một request khác có thể đã ghi revision mới. Đây là optimistic concurrency control. Nếu revision không khớp, adapter báo `ConcurrentDocumentUpdateException`; application có thể trả conflict cho caller để caller tải lại và quyết định.

## 6. Adapter file chuyển đổi giữa aggregate và byte

Adapter có ba trách nhiệm cơ bản:

1. Ánh xạ `DocumentId` sang file trong root đã cấu hình.
2. Chuyển `Document` thành byte và ngược lại.
3. Thực hiện read/write với protocol concurrency và durability đã chọn.

Codec nên tách khỏi repository để format có thể thay đổi mà không làm phình lớp truy cập file:

~~~java
public interface DocumentCodec {
    byte[] encode(Document document) throws RecordEncodingException;

    Document decode(byte[] bytes) throws CorruptRecordException;
}
~~~

Trong ví dụ này, hai exception của codec là unchecked để lỗi format không bị nhầm với lỗi I/O:

~~~java
public final class RecordEncodingException extends RuntimeException {
    public RecordEncodingException(String message, Throwable cause) {
        super(message, cause);
    }
}

public final class CorruptRecordException extends RuntimeException {
    public CorruptRecordException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Codec có thể quản lý:

- Magic bytes và format version.
- Charset hoặc binary field layout.
- Độ dài record và giới hạn kích thước.
- Checksum/hash để phát hiện corruption.
- Quy tắc xử lý field không tương thích.
- Migration từ version cũ sang version mới.

Không dùng Java native object serialization làm format lưu trữ dài hạn nếu chưa có chiến lược kiểm soát schema, compatibility và deserialization. Một format có version rõ ràng dễ kiểm tra và migrate hơn.

## 7. Ánh xạ ID thành Path an toàn

Không dùng trực tiếp tên file do người dùng gửi lên:

~~~java
// Không an toàn nếu userInput có thể chứa ../ hoặc separator.
Path file = root.resolve(userInput + ".doc");
~~~

Thay vào đó, dùng ID đã được xác thực và encoding có tập ký tự giới hạn. Với UUID:

~~~java
import java.io.IOException;
import java.nio.file.Path;

final class DocumentPaths {
    private final Path root;

    DocumentPaths(Path realRoot) {
        this.root = realRoot;
    }

    Path fileFor(DocumentId id) throws IOException {
        String key = id.value().toString();
        Path candidate = root.resolve(key + ".doc").normalize();

        if (!candidate.startsWith(root) || candidate.equals(root)) {
            throw new IOException("Document path escapes storage root");
        }
        return candidate;
    }
}
~~~

UUID string có định dạng cố định nên không cho phép `../` từ input tùy ý. Kiểm tra `normalize()` và `startsWith(root)` vẫn là lớp bảo vệ bổ sung. Nếu ID là chuỗi do người dùng kiểm soát, hãy dùng encoding an toàn như Base64 URL-safe hoặc hash có namespace, đồng thời giữ ID gốc trong record để xác minh.

Path traversal không phải rủi ro duy nhất. Symlink ở chính file đích hoặc trong thư mục con có thể trỏ ra ngoài root; pathname cũng có thể bị thay thế giữa bước kiểm tra và mở file. Adapter nên đọc attributes với `NOFOLLOW_LINKS` và chỉ chấp nhận regular file khi format yêu cầu file thường. Với threat model có kẻ khác ghi được vào storage root, cần kiểm soát quyền thư mục và dùng API directory-relative an toàn như `SecureDirectoryStream` khi provider hỗ trợ. Kiểm tra attributes trước khi mở vẫn có race TOCTOU; quyền truy cập root là lớp bảo vệ quan trọng.

## 8. Cấu hình root lưu trữ ở composition root

Root là cấu hình triển khai, không phải hằng số nằm trong entity:

~~~java
import java.nio.file.Path;
import java.time.Duration;

public record FileStoreSettings(
        Path root,
        Duration lockTimeout,
        int maxRecordBytes,
        boolean createRootIfMissing) {

    public FileStoreSettings {
        if (root == null) {
            throw new IllegalArgumentException("Storage root is required");
        }
        if (lockTimeout == null || lockTimeout.isNegative()) {
            throw new IllegalArgumentException("Invalid lock timeout");
        }
        if (maxRecordBytes <= 0) {
            throw new IllegalArgumentException("Invalid record size limit");
        }
    }
}
~~~

Đọc cấu hình từ environment, file cấu hình hoặc dependency injection framework. Không mặc định lưu dữ liệu production trong thư mục làm việc hiện tại, thư mục classpath, thư mục build hoặc temp directory của hệ điều hành.

Khi khởi tạo adapter:

1. Chuẩn hóa root thành absolute path.
2. Nếu policy cho phép, tạo root nếu chưa tồn tại.
3. Xác minh root là directory.
4. Resolve real path để biết vị trí thực.
5. Kiểm tra quyền đọc/ghi và dung lượng tối thiểu theo yêu cầu ứng dụng.
6. Tạo hoặc kiểm tra các thư mục con cần thiết.
7. Chạy recovery trước khi nhận request.

Nếu cấu hình sai, startup nên fail rõ ràng. Không âm thầm chuyển sang một root khác vì có thể khiến ứng dụng tạo một kho dữ liệu rỗng và ghi nhầm dữ liệu mới.

## 9. Khởi tạo repository và dependency injection

Bootstrap là nơi lắp các lớp:

~~~java
import java.io.IOException;
import java.time.Clock;

public final class ApplicationConfiguration {
    public ApplicationServices create(FileStoreSettings settings)
            throws IOException {
        FileStorageRoot root = FileStorageRoot.open(settings);
        DocumentCodec codec = new VersionedDocumentCodec(
            settings.maxRecordBytes());
        RootLock lock = RootLock.forRoot(root.path(), settings.lockTimeout());
        DocumentRepository documents =
            new FileDocumentRepository(root, codec, lock);

        RenameDocument renameDocument =
            new RenameDocument(documents, Clock.systemUTC());

        return new ApplicationServices(renameDocument, documents);
    }
}
~~~

`FileStorageRoot`, `RootLock`, `VersionedDocumentCodec` và `FileDocumentRepository` là các lớp adapter cụ thể của ứng dụng. `ApplicationServices` là object giữ các use case đã được cấu hình.

Trong ứng dụng dùng Spring hoặc framework DI khác, có thể đăng ký repository thành singleton bean theo root. Tránh tạo nhiều repository instance độc lập cùng quản lý một root nếu lock manager không phối hợp chúng trong cùng JVM. Không dùng static mutable singleton để giấu cấu hình toàn cục.

## 10. Repository triển khai thao tác đọc

Đường đọc nên phân biệt ba kết quả:

- File không tồn tại: `Optional.empty()`.
- File tồn tại và hợp lệ: trả aggregate.
- File tồn tại nhưng không đọc được hoặc không hợp lệ: ném lỗi có ý nghĩa.

Ví dụ phần lõi:

~~~java
import java.io.IOException;
import java.nio.file.LinkOption;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.Optional;

final class FileDocumentReader {
    private final Path root;
    private final DocumentPaths paths;
    private final DocumentCodec codec;

    FileDocumentReader(Path realRoot, DocumentPaths paths, DocumentCodec codec) {
        this.root = realRoot;
        this.paths = paths;
        this.codec = codec;
    }

    Optional<Document> findById(DocumentId id) {
        final Path file;
        try {
            BasicFileAttributes rootAttributes = Files.readAttributes(
                root, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
            if (!rootAttributes.isDirectory() || rootAttributes.isSymbolicLink()) {
                throw new IOException("Storage root is not a managed directory");
            }
            file = paths.fileFor(id);
        } catch (IOException error) {
            throw new StorageAccessException("Storage root is unavailable", error);
        }

        try {
            BasicFileAttributes fileAttributes = Files.readAttributes(
                file, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
            if (!fileAttributes.isRegularFile() || fileAttributes.isSymbolicLink()) {
                throw new CorruptStorageException("Document path is not a regular file");
            }
            byte[] bytes = Files.readAllBytes(file);
            return Optional.of(codec.decode(bytes));
        } catch (NoSuchFileException missing) {
            try {
                Files.readAttributes(root, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
            } catch (IOException rootUnavailable) {
                throw new StorageAccessException("Storage root disappeared", rootUnavailable);
            }
            return Optional.empty();
        } catch (IOException error) {
            throw new StorageAccessException("Cannot read document", error);
        } catch (CorruptRecordException corrupt) {
            throw new CorruptStorageException("Document record is corrupt", corrupt);
        }
    }
}
~~~

Đây là skeleton để minh họa cách map lỗi: xác minh root trước, kiểm tra file với `NOFOLLOW_LINKS` rồi mới đọc byte. Khi nhận `NoSuchFileException`, adapter xác minh root vẫn tồn tại trước khi kết luận record không có. Các bước này giúp phân biệt file vắng mặt với root lỗi, nhưng vẫn không loại bỏ race TOCTOU; quyền thư mục và API directory-relative phù hợp vẫn cần thiết khi có writer không tin cậy.

Không viết:

~~~java
try {
    return Optional.of(readAndDecode(file));
} catch (Exception ignored) {
    return Optional.empty();
}
~~~

Cách này biến permission error, disk failure và corruption thành “không có dữ liệu”, khiến ứng dụng có thể tạo record mới và ghi đè trạng thái cần phục hồi.

## 11. Ghi một aggregate bằng atomic replace

Một thao tác cập nhật một tài liệu có thể dùng safe-replace protocol:

1. Encode aggregate thành byte hoàn chỉnh.
2. Tạo temp file cùng thư mục với target.
3. Ghi hết byte và kiểm tra mọi byte đã được ghi.
4. Force nội dung và metadata file theo durability contract.
5. Đóng file channel.
6. Publish temp file bằng atomic move.
7. Force directory metadata nếu nền tảng hỗ trợ và contract yêu cầu.
8. Dọn temp file còn sót nếu thao tác chưa publish.

Ví dụ writer:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

final class AtomicFileWriter {
    void replace(Path target, byte[] bytes) throws IOException {
        Path absolute = target.toAbsolutePath().normalize();
        Path parent = absolute.getParent();
        if (parent == null) {
            throw new IOException("Target must have a parent");
        }

        Path temp = Files.createTempFile(parent, ".pending-", ".tmp");
        boolean published = false;
        try {
            try (FileChannel channel = FileChannel.open(
                    temp,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) {
                    channel.write(buffer);
                }
                channel.force(true);
            }

            Files.move(
                temp,
                absolute,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
            published = true;
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }
    }
}
~~~

Đây là khung minh họa, không phải cam kết portable về power-loss durability. `ATOMIC_MOVE` có thể không được provider hỗ trợ; khi target đã tồn tại, hành vi thay thế cũng cần được kiểm tra trên filesystem đích. Không âm thầm fallback sang copy rồi coi đó là atomic. Việc force directory entry không có API portable thống nhất cho mọi OS/provider.

Atomic replace cho một file cũng không làm nhiều file trở thành một transaction. Nếu tài liệu và index nằm ở hai file riêng, crash giữa hai lần publish có thể tạo trạng thái lệch. Index dẫn xuất nên có thể rebuild; metadata quan trọng cho commit cần nằm trong một protocol journal/manifest có recovery.

## 12. Kiểm soát cạnh tranh bằng revision và lock

`expectedRevision` ngăn lost update khi hai request cùng đọc một revision:

~~~text
Request A đọc revision 7
Request B đọc revision 7
Request A ghi revision 8
Request B thử ghi với expectedRevision 7
             |
             v
       Concurrent update
~~~

Adapter phải thực hiện đọc revision hiện tại, so sánh và ghi revision mới trong cùng vùng loại trừ. Nếu chỉ kiểm tra revision rồi ghi mà không khóa, hai writer vẫn có thể cùng vượt qua check.

Một root lock có thể phối hợp:

- `ReentrantLock` hoặc cơ chế tương đương để serialize các repository instance trong cùng JVM.
- `FileLock` để phối hợp các process cùng tuân thủ protocol trên filesystem.
- Timeout để ứng dụng không chờ vô hạn.
- Lock order cố định nếu cần nhiều lock để tránh deadlock.

`FileLock` có semantics phụ thuộc OS/provider và thường là advisory. Trong cùng JVM, lock chồng lấn có thể ném `OverlappingFileLockException`; do đó một `FileLock` đơn lẻ không thay thế lock manager trong process. Không được giả định mọi network filesystem triển khai lock giống local disk.

Một giao diện lock có thể trừu tượng hóa chi tiết:

~~~java
import java.io.IOException;

@FunctionalInterface
interface IOCallable<T> {
    T call() throws IOException;
}

interface RootLock {
    <T> T withExclusiveLock(IOCallable<T> operation) throws IOException;
}
~~~

`FileDocumentRepository.update` dùng lock bao quanh cả thao tác kiểm tra revision và publish:

~~~java
Document update(Document candidate, long expectedRevision) {
    try {
        return lock.withExclusiveLock(() -> {
            Document current = readRequired(candidate.id());
            if (current.revision() != expectedRevision) {
                throw new ConcurrentDocumentUpdateException(candidate.id());
            }

            Document next = candidate.withRevision(expectedRevision + 1);
            writeAtomically(next);
            return next;
        });
    } catch (IOException error) {
        throw new StorageAccessException("Cannot update document", error);
    }
}
~~~

`readRequired` và `writeAtomically` là helper nội bộ của adapter. Nếu exception concurrency là unchecked như ví dụ, không map nó thành lỗi I/O. Giữ nguyên loại lỗi để application layer có thể trả conflict đúng nghĩa.

## 13. Xác định transaction boundary

File storage thường có một số mức đảm bảo khác nhau:

| Phạm vi | Có thể bảo đảm bằng gì? |
|---|---|
| Một lần ghi một file | Temp file, force, atomic replace và recovery |
| Nhiều record append trong một journal | Record framing, checksum, sequence và commit marker |
| Một aggregate gồm nhiều file | Manifest/generation hoặc journal protocol |
| Nhiều aggregate trong một nghiệp vụ | Transaction coordinator, WAL/commit protocol hoặc storage engine có transaction |
| File và hệ thống bên ngoài | Outbox/inbox hoặc workflow bù trừ; không có transaction chung tự động |

Không gắn `@Transactional` rồi giả định `Files.write` tự tham gia transaction. Framework transaction chỉ quản lý resource có transaction manager tương ứng.

Nếu một use case phải đổi trạng thái hai tài liệu cùng lúc, có thể dùng journal:

1. Ghi transaction ID và danh sách mutation.
2. Force phần prepare.
3. Ghi commit marker và force.
4. Áp dụng mutation hoặc publish generation mới.
5. Recovery đọc journal để hoàn tất transaction đã commit hoặc loại bỏ transaction chưa commit.

Protocol cần định nghĩa record framing, checksum, sequence, commit point, idempotency và cách dọn journal. Một lần rename atomic không tự tạo transaction nhiều file.

Nếu không cần multi-aggregate transaction, hãy giữ aggregate nhỏ và ghi mỗi aggregate như một đơn vị độc lập. Khi đó application layer có thể biểu đạt rõ từng bước và compensation nếu bước sau thất bại.

## 14. Lỗi lưu trữ và lỗi nghiệp vụ

Không để `IOException` lan xuyên domain. Adapter chuyển lỗi kỹ thuật thành nhóm lỗi mà application có thể xử lý:

| Lỗi adapter | Ý nghĩa ở application |
|---|---|
| File đích không tồn tại trong root hợp lệ | Không tìm thấy aggregate |
| ID đã tồn tại khi insert | Aggregate trùng ID |
| Revision không khớp | Concurrent update |
| Checksum/format không hợp lệ | Storage corruption |
| Permission hoặc disk I/O failure | Storage unavailable |
| Lock timeout | Storage busy / retry có giới hạn |
| Atomic move không hỗ trợ | Storage capability/configuration error |

Ví dụ exception kỹ thuật:

~~~java
public final class StorageAccessException extends RuntimeException {
    public StorageAccessException(String message, Throwable cause) {
        super(message, cause);
    }
}

public final class CorruptStorageException extends RuntimeException {
    public CorruptStorageException(String message) {
        super(message);
    }

    public CorruptStorageException(String message, Throwable cause) {
        super(message, cause);
    }
}

public final class ConcurrentDocumentUpdateException
        extends RuntimeException {
    public ConcurrentDocumentUpdateException(DocumentId id) {
        super("Document changed concurrently: " + id.value());
    }
}
~~~

Adapter giữ `cause` để log và chẩn đoán. Application layer quyết định map thành HTTP 404/409/503 hoặc mã lỗi tương đương. Domain không cần biết HTTP, `AccessDeniedException` hay `FileSystemException`.

## 15. Retry và kết quả ghi không chắc chắn

Không phải mọi lỗi I/O đều có thể retry an toàn. Ví dụ:

- Lỗi trước khi publish: target cũ có thể vẫn là phiên bản hiện hành.
- Lỗi trong lúc move: cần xác định target đang là generation cũ hay mới.
- Publish thành công nhưng process chết trước khi trả response: caller không biết request đã commit hay chưa.
- Disk full: retry ngay có thể chỉ lặp lại cùng lỗi.

Với request có thể gửi lại, dùng operation ID/idempotency key được lưu bền vững cùng kết quả commit. Khi nhận lại cùng key, application trả kết quả đã ghi thay vì tạo mutation thứ hai.

Retry nên có:

- Phân loại transient và permanent error.
- Backoff có giới hạn và jitter.
- Timeout tổng cho request.
- Không retry corruption như lỗi tạm thời.
- Không retry thao tác có kết quả commit chưa rõ nếu không có cách tra cứu idempotency key.
- Metric cho số lần retry và nguyên nhân.

Không biến `IOException` thành `Optional.empty()` hoặc giá trị mặc định. Điều đó có thể làm ứng dụng tưởng record chưa tồn tại và tạo dữ liệu trùng.

## 16. Startup và recovery trước khi nhận request

File store có thể dừng giữa một lần ghi hoặc một transaction. Trình tự startup nên rõ ràng:

1. Đọc và validate cấu hình root.
2. Xác minh quyền và filesystem capability cần thiết.
3. Lấy lock độc quyền trong thời gian recovery.
4. Quét temp file, journal, manifest và generation marker.
5. Replay transaction đã commit hoặc loại bỏ transaction chưa commit theo protocol.
6. Kiểm tra checksum và version của record cần thiết.
7. Rebuild index dẫn xuất nếu thiếu hoặc sai.
8. Ghi checkpoint/recovery completion theo durability contract.
9. Nhả lock recovery và đánh dấu ứng dụng ready.

Nếu phát hiện corruption không thể tự sửa, ứng dụng nên fail startup hoặc chuyển sang read-only/maintenance mode theo policy. Không tự xóa file hỏng rồi tiếp tục như thể store sạch.

Health check nên phân biệt:

- **Liveness:** process còn hoạt động.
- **Readiness:** storage đã mở và recovery hoàn tất.
- **Storage health:** root còn truy cập được, còn dung lượng, lock hoạt động và lỗi I/O gần đây ở mức chấp nhận được.

Không chạy full directory scan hoặc checksum toàn kho trên mỗi health request. Dùng kiểm tra nhẹ định kỳ và tác vụ audit riêng.

## 17. Shutdown và lifecycle của resource

Khi ứng dụng dừng:

1. Ngừng nhận operation mới.
2. Chờ request đang chạy hoàn tất trong giới hạn timeout.
3. Hoàn tất hoặc để recovery xử lý transaction đang dở theo protocol.
4. Force channel/journal cần thiết.
5. Đóng channel, lock, stream và worker.
6. Ghi checkpoint nếu cần.
7. Nhả lock và kết thúc process.

Không xóa temp file, journal hay lock file tùy tiện trong shutdown. Một số file là recovery evidence hoặc lock anchor cần tồn tại qua lần khởi động sau.

Nếu shutdown timeout, để protocol recovery xử lý trạng thái còn lại. Không đánh dấu operation là committed chỉ vì application sắp dừng.

## 18. Backup và cleanup không thuộc entity

Backup, compaction, retention và cleanup là dịch vụ vận hành của storage adapter hoặc application service chuyên biệt. Không đặt `deleteOldFiles()` trong entity `Document`.

Các quy tắc:

- Backup phải lấy snapshot nhất quán theo generation hoặc journal barrier.
- Restore phải vào staging, verify rồi mới publish.
- Cleanup phải kiểm tra legal hold, reference và reader lease nếu có.
- Index dẫn xuất có thể rebuild, nhưng journal/manifest chuẩn không được xóa trước khi checkpoint bền vững.
- Temp file chỉ được xóa nếu không còn là trạng thái recovery cần thiết.
- Mọi cleanup path phải nằm trong managed root và chống symlink/path traversal.

Nếu backup và file đang ghi nằm trong cùng root, không copy tùy tiện một cây đang thay đổi rồi coi đó là snapshot. Cần protocol snapshot rõ ràng.

## 19. Logging, metrics và audit

Application layer biết use case nào đang chạy; adapter biết operation filesystem nào thất bại. Hai lớp có thể phát telemetry khác nhau:

**Application telemetry**

- Use case và kết quả nghiệp vụ.
- Aggregate ID hoặc request ID ở dạng được phép log.
- Conflict do revision mismatch.
- Idempotency replay.
- Thời gian xử lý end-to-end.

**Storage telemetry**

- Read/write latency.
- Bytes đọc/ghi và số record.
- Atomic move failure.
- Force latency.
- Lock wait/timeout.
- Recovery duration và số record replay.
- Corruption/quarantine count.
- Disk free space và quota pressure.

Không log body, secret, nội dung file hoặc absolute path nhạy cảm. Audit trail cho thao tác xóa/phát hành nên ghi actor, operation ID, aggregate ID, revision và kết quả theo policy bảo mật.

## 20. Version hóa format và migration

Format lưu trữ sống lâu hơn một phiên bản ứng dụng. Mỗi record hoặc manifest nên có version:

~~~text
MAGIC | FORMAT_VERSION | PAYLOAD_LENGTH | PAYLOAD | CHECKSUM
~~~

Khi đọc:

1. Kiểm tra magic.
2. Kiểm tra version có được hỗ trợ không.
3. Kiểm tra length nằm trong giới hạn.
4. Đọc đủ payload.
5. Xác minh checksum.
6. Decode thành domain object.

Migration nên có kế hoạch:

- Reader có thể đọc version cũ trong thời gian chuyển đổi.
- Writer chỉ ghi version mới sau khi đã sẵn sàng.
- Backup trước migration.
- Migration có checkpoint và idempotency.
- Không ghi đè file nguồn trước khi file đích đã được xác minh.
- Có thể rollback hoặc restore nếu migration thất bại.

Không để entity chứa `formatVersion` chỉ vì adapter cần version byte. Nếu version có ý nghĩa nghiệp vụ thì đó là một thuộc tính domain; nếu chỉ là schema lưu trữ thì codec/manifest sở hữu.

## 21. Kiểm thử theo ranh giới

Mỗi lớp có loại test phù hợp:

| Lớp | Cách kiểm thử | Điều cần chứng minh |
|---|---|---|
| Domain | Unit test không filesystem | Quy tắc trạng thái và validation |
| Application | Fake repository/port | Use case gọi đúng thao tác, conflict được xử lý |
| File adapter | Contract test với `@TempDir` riêng | Encode/decode, path mapping, atomic write, reopen |
| Storage integration | Filesystem triển khai mục tiêu | Atomic move, lock, permission, force semantics |
| Application integration | Khởi động app với root tạm | Wiring, recovery trước readiness, shutdown |
| Crash test | JVM con và failpoint | Recovery sau process crash |

Một adapter contract test có thể kiểm tra round-trip:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.file.Path;
import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FileDocumentRepositoryTest {
    @Test
    void savesAndReloadsDocument(@TempDir Path root) {
        DocumentCodec codec = new TestDocumentCodec();
        FileDocumentRepository repository =
            FileDocumentRepository.open(root, codec);

        Document original = new Document(
            new DocumentId(UUID.randomUUID()),
            "Thiết kế lưu trữ",
            "Nội dung",
            0,
            Instant.parse("2026-01-01T00:00:00Z"),
            DocumentStatus.DRAFT);

        repository.insert(original);

        FileDocumentRepository reopened =
            FileDocumentRepository.open(root, codec);
        assertEquals(original, reopened.findById(original.id()).orElseThrow());
    }
}
~~~

`TestDocumentCodec` và factory `open` là fixture minh họa; trong dự án dùng codec production hoặc codec test được kiểm soát. Điểm quan trọng là tạo repository mới sau khi insert để kiểm tra dữ liệu được dựng lại từ filesystem, không lấy từ cache của instance cũ.

Ví dụ giả định repository mở và đóng channel theo từng thao tác. Nếu adapter giữ channel, memory map, worker hoặc lock sống lâu, hãy cho nó triển khai `AutoCloseable` và đóng bằng try-with-resources trong test cũng như lifecycle của ứng dụng.

Mỗi test nên có temp root riêng. Không dùng một file cố định trong thư mục project cho toàn bộ suite. Với test nhiều process, các process dùng chung root của một scenario có chủ đích, còn scenario đó vẫn độc lập với test khác.

## 22. Các anti-pattern thường gặp

| Anti-pattern | Hệ quả | Cách sửa |
|---|---|---|
| Entity tự ghép `Path` | Domain phụ thuộc filesystem | Chuyển path mapping vào adapter |
| Use case gọi `Files.write` | Business flow khó test và đổi storage | Dùng repository port |
| Adapter tự quyết định quyền phát hành | Nghiệp vụ bị khóa trong storage | Đưa policy vào domain/application |
| Bắt mọi exception rồi trả empty | Che corruption và disk failure | Phân loại lỗi rõ |
| Một file cho nhiều aggregate nhưng không có journal | Dễ mất cập nhật khi crash | Định nghĩa transaction protocol |
| Gọi `@Transactional` quanh `Files.write` | Tưởng có rollback nhưng thực tế không có | Dùng WAL/manifest hoặc transaction-capable store |
| Dùng ID người dùng làm filename | Path traversal và tên file không portable | ID chuẩn hóa/encoding an toàn |
| Nhiều adapter instance không phối hợp lock | Lost update hoặc lock overlap | Singleton theo root và RootLock chung |
| Ghi trực tiếp lên target | Reader có thể thấy file dở dang | Temp + force + publish |
| Xóa journal ngay sau khi update index | Recovery có thể mất nguồn chuẩn | Checkpoint và retention theo protocol |

## 23. Checklist trước khi đưa file adapter vào production

- Domain không import `java.nio.file` hoặc exception filesystem.
- Application layer chỉ phụ thuộc repository port.
- Port mô tả rõ not-found, conflict, corruption và durability semantics.
- ID mapping không cho phép user-controlled path traversal.
- Root được cấu hình rõ và xác minh lúc startup.
- Codec có format version, length limit và integrity check.
- Write protocol có temp file, force và publish theo contract.
- Atomic move và lock đã được kiểm chứng trên filesystem mục tiêu.
- Revision check nằm trong vùng lock.
- Transaction boundary không hứa quá mức so với protocol thực tế.
- Recovery hoàn tất trước readiness.
- Shutdown đóng resource theo thứ tự.
- Retry có idempotency và phân loại lỗi.
- Backup/restore và cleanup tuân thủ snapshot, hold và recovery dependency.
- Test domain, application, adapter và filesystem integration độc lập.
- Logging/metrics đủ chẩn đoán mà không lộ payload hoặc secret.

## Kết luận

Ranh giới giữa nghiệp vụ và file persistence nằm ở một hợp đồng repository có ngữ nghĩa rõ. Domain giữ entity và quy tắc nghiệp vụ; application layer điều phối use case; file adapter ánh xạ ID thành path, encode/decode, kiểm soát revision, locking, atomic replace và recovery. Root cùng durability policy được cấu hình ở bootstrap. Những thao tác một file có thể dùng safe-replace protocol; thay đổi nhiều file cần journal, manifest hoặc transaction coordinator có recovery. Khi tách đúng trách nhiệm và kiểm thử từng ranh giới, ứng dụng có thể thay đổi format, filesystem hoặc adapter mà không kéo chi tiết lưu trữ vào logic nghiệp vụ.
