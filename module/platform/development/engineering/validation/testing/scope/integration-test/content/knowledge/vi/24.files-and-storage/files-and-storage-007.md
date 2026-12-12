# Quản lý tệp tạm không xung đột giữa nhiều lần chạy

## 1. Vấn đề: một tệp tạm có thể làm hỏng cả bộ integration test

Trong hệ thống học tập, API nhập danh sách học viên có thể nhận tệp CSV, lưu bản tải lên vào vùng tạm, kiểm tra dữ liệu, ghi bản ghi vào database, rồi xóa tệp trung gian. Một bài kiểm thử chạy riêng có thể thành công nhưng thất bại khi hai lớp test, hai tiến trình Gradle hoặc hai CI jobs cùng dùng đường dẫn `/tmp/import.csv` hay `build/tmp/upload.xlsx`.

Các lỗi thường gặp:

- Test A ghi đè fixture của test B vì cả hai sử dụng cùng tên tệp.
- Test B dọn thư mục dùng chung trong khi test A đang đọc hoặc đang xử lý bất đồng bộ.
- Một tiến trình trước bị hủy, để lại tệp cũ; lượt chạy sau đọc nhầm kết quả tồn đọng.
- Một request tạo thành công bản ghi database nhưng xử lý tệp thất bại; rollback database không xóa tệp đã ghi.
- Container không nhìn thấy đường dẫn tạm trên host hoặc đọc tệp từ bind mount thuộc lần chạy khác.
- Windows báo `AccessDeniedException` khi dọn file vì luồng đọc, luồng ghi hoặc process bên ngoài vẫn giữ handle.

Bài học thuộc chương **Tệp và lưu trữ** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Phạm vi là kiểm thử tích hợp tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài, sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để bộ test ổn định trong CI. Mục tiêu cụ thể của bài là **mỗi lần chạy và mỗi test chỉ thao tác trên tài nguyên tệp mà nó sở hữu**, kể cả khi thực thi song song hoặc có retry.

### Kết quả cần đạt

Sau bài này, bạn có thể xác định ranh giới sở hữu thư mục tạm; tạo tên tệp/thư mục không trùng bằng API nguyên tử của hệ điều hành; cấu hình vùng lưu trữ tạm cho Spring; kiểm thử upload/download, cleanup, race condition và retry; xử lý đường dẫn host/container; và chẩn đoán xung đột trong CI.

## 2. Phân biệt các cấp cô lập

| Cấp | Ví dụ | Khi nào cần |
| --- | --- | --- |
| **CI run / job / shard** | Một workflow run, một matrix job | Các job trên cùng runner hoặc volume không giẫm dữ liệu lên nhau |
| **JVM / worker process** | Hai Gradle test workers | Không chia sẻ root hoặc cleanup của tiến trình khác |
| **Test class / Spring context** | `UploadIntegrationIT` | Một ApplicationContext có cấu hình storage root ổn định trong suốt vòng đời |
| **Test method** | `uploadCsv_success` | Fixture và output của từng test không lẫn nhau |
| **Request / operation** | Hai lần upload cùng `report.csv` | Mỗi thao tác có staging file hoặc object key riêng |
| **Container / external storage** | `/tmp` trong container, bucket/prefix MinIO | Làm rõ tài nguyên thuộc namespace nào và ai dọn |

Không thể chỉ chọn một cấp rồi cho rằng mọi cấp khác đã an toàn. Ví dụ: hai method dùng cùng Spring context và cùng storage root vẫn cần **object key riêng**; hai CI shards có cùng tên class vẫn cần **run namespace riêng**.

Nguyên tắc sở hữu:

1. Tạo root dành riêng cho lần chạy hoặc test bằng thao tác nguyên tử, không dựa duy nhất vào timestamp.
2. Mọi fixture, staging file và output đều nằm bên trong root được cấp phát.
3. Dùng tên nghiệp vụ làm metadata, **không dùng trực tiếp tên upload của người dùng làm tên tệp nội bộ**.
4. Gắn trách nhiệm cleanup với chủ sở hữu root; test không bao giờ xóa đường dẫn chung do người khác quản lý.
5. Chờ toàn bộ xử lý bất đồng bộ kết thúc trước khi dọn tài nguyên mà xử lý đó còn cần.

Sơ đồ vòng đời:

```mermaid
flowchart TD
    A["CI run / Test JVM"] --> B["Root riêng do hệ điều hành cấp"]
    B --> C["Workspace test A"]
    B --> D["Workspace test B"]
    C --> E["File staging duy nhất"]
    E --> F["Xử lý API/service và lưu kết quả"]
    F --> G["Assert kết quả và side effect"]
    G --> H["Đóng stream, dừng worker, cleanup A"]
    D --> I["Fixture và output độc lập"]
    I --> J["Cleanup B"]
    H --> K["Dọn root của owner"]
    J --> K
```

## 3. Chiến lược tạo đường dẫn an toàn

### 3.1. Đừng dùng tên cố định hoặc timestamp làm khóa duy nhất

Các cách đặt tên sau dễ gây xung đột:

```text
/tmp/result.csv
build/test-upload/input.csv
/tmp/upload-20261212-113800.csv
shared-runner/artifacts/latest/report.json
```

Timestamp có độ phân giải hữu hạn; hai process có thể tạo cùng tên. `UUID.randomUUID()` hữu ích cho correlation ID hoặc object key, nhưng để **cấp phát thư mục/tệp trên filesystem**, hãy ưu tiên `Files.createTempDirectory` và `Files.createTempFile`: các API này tạo tài nguyên thực tế với tên riêng và báo lỗi nếu có sự cố, thay vì chỉ tính ra một chuỗi đường dẫn rồi hy vọng chưa ai dùng.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class TestWorkspace {
    private TestWorkspace() {}

    public static Path newRunRoot() throws IOException {
        // Hệ điều hành chọn vị trí temp; JDK tạo thư mục duy nhất.
        return Files.createTempDirectory("integration-files-");
    }

    public static Path newOperationDir(Path ownedRoot) throws IOException {
        // Các thao tác cùng root vẫn có directory riêng.
        return Files.createTempDirectory(ownedRoot, "operation-");
    }

    public static Path newStagingFile(Path operationDir) throws IOException {
        return Files.createTempFile(operationDir, "upload-", ".part");
    }
}
```

`Files.createTempDirectory` trả về **thư mục đã tồn tại**. `Files.createTempFile` trả về **tệp đã tồn tại**, vì vậy code ghi tiếp có thể mở nó bằng `WRITE`/`TRUNCATE_EXISTING` nếu cần. Nếu chỉ muốn tạo đích cuối cùng khi chưa tồn tại, dùng `StandardOpenOption.CREATE_NEW` để việc đụng tên thất bại rõ ràng.

### 3.2. Namespace phục vụ truy vết, tính duy nhất phục vụ an toàn

Có thể ghi nhãn `run-<ci-job>-<shard>` để tìm log, nhưng vẫn cần phần tên được tạo duy nhất. Nếu dùng environment variables làm prefix, hãy chuẩn hóa về tập ký tự cho phép, giới hạn chiều dài và loại bỏ dấu phân cách đường dẫn. Không đưa secret, thông tin cá nhân hoặc tên tệp do người dùng kiểm soát vào namespace.

Ví dụ có thể hình dung:

```text
OS temp/
  integration-files-871235660821.../
    operation-290137.../
      upload-7742....part
      result.json
    operation-103558.../
      upload-6601....part
```

Một lỗi nhiều người mắc là khởi tạo `Path root = tempBase.resolve(runId)` rồi gọi `Files.createDirectories(root)`. Hai process dùng chung `runId` có thể cùng sở hữu root đó. Khi cần tạo **root mới**, hãy dùng `createTempDirectory` hoặc cơ chế tạo nguyên tử có kiểm tra xung đột.

## 4. JUnit 5: vùng tạm riêng cho từng test với @TempDir

`@TempDir` của JUnit Jupiter là lựa chọn mặc định hợp lý cho các test có vòng đời filesystem nằm trọn trong một method.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ImportWorkspaceTest {

    @Test
    void twoImportsWithSameOriginalFilenameDoNotConflict(
            @TempDir Path sandbox) throws Exception {

        Path first = Files.createTempDirectory(sandbox, "import-");
        Path second = Files.createTempDirectory(sandbox, "import-");

        // "students.csv" là tên gốc của tệp tải lên,
        // nhưng mỗi lần import ghi vào workspace của mình.
        Path firstFile = first.resolve("students.csv");
        Path secondFile = second.resolve("students.csv");

        Files.writeString(firstFile, "id,name\n1,An\n",
                StandardCharsets.UTF_8);
        Files.writeString(secondFile, "id,name\n2,Binh\n",
                StandardCharsets.UTF_8);

        assertNotEquals(firstFile, secondFile);
        assertEquals("id,name\n1,An\n",
                Files.readString(firstFile, StandardCharsets.UTF_8));
        assertEquals("id,name\n2,Binh\n",
                Files.readString(secondFile, StandardCharsets.UTF_8));
    }
}
```

Trong ví dụ này, JUnit cấp phát `sandbox` và quản lý cleanup sau test. Mỗi lời gọi `createTempDirectory` lại cấp phát thêm một workspace độc lập. Đây là test minh họa quy tắc cấp phát; test tích hợp thật phải đưa các đường dẫn này vào **service/API thực tế** và assert kết quả qua hành vi hệ thống.

**Các điểm cần nhớ về @TempDir:**

- Method parameter `@TempDir Path` giúp mỗi test nhận một vùng tạm riêng và dễ chạy song song.
- `@TempDir` ở field hoặc static field có scope khác; đừng mặc định field được chia sẻ an toàn giữa mọi method hoặc class.
- Nếu service chạy bất đồng bộ sau khi test method trả về, JUnit có thể dọn thư mục khi service vẫn cần nó. Hãy chờ xử lý kết thúc theo signal/timeout trước khi thoát test.
- Cần cấu hình Spring context trỏ vào đường dẫn được biết **ngay lúc tạo ApplicationContext** thì phải dùng mô hình vòng đời khác; method parameter `@TempDir` được cấp quá muộn để đăng ký property tĩnh cho context.
- Không biến `@TempDir` thành cache tĩnh dùng chung nhiều test suites, vì owner và thời điểm cleanup sẽ mơ hồ.

## 5. Spring TestContext: gắn storage root với vòng đời ApplicationContext

Một integration test của Spring thường inject service, controller, repository và client từ ApplicationContext. Nếu service đọc `app.storage.root` khi bean được tạo, phải cấp đường dẫn **trước khi Spring khởi tạo bean**.

Ví dụ dưới đây giả định ứng dụng có bean `LocalFileStore` nhận property `app.storage.root`. Mỗi lớp test có root tạo riêng; `@DynamicPropertySource` cung cấp đường dẫn cho Spring, còn `@DirtiesContext` bảo đảm context dùng đường dẫn đó không được tái sử dụng sau lớp test.

### 5.1. Ví dụ service lưu file thật

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class LocalFileStore {
    private final Path root;

    public LocalFileStore(@Value("${app.storage.root}") String root) throws IOException {
        this.root = Path.of(root).toAbsolutePath().normalize();
        Files.createDirectories(this.root);
    }

    public Path put(String objectId, byte[] bytes) throws IOException {
        // Chỉ chấp nhận một object ID, không chấp nhận path do client gửi.
        if (objectId == null || !objectId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid object ID");
        }

        Path destination = root.resolve(objectId + ".bin");
        Files.write(destination, bytes,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE);
        return destination;
    }

    public byte[] get(String objectId) throws IOException {
        if (objectId == null || !objectId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid object ID");
        }
        return Files.readAllBytes(root.resolve(objectId + ".bin"));
    }
}
```

Ở ứng dụng thật, service cần thêm giới hạn kích thước, kiểm soát quyền truy cập, xử lý đồng thời, chống symlink và hợp đồng khi object đã tồn tại. Mã trên tập trung minh họa đường dẫn được inject và `CREATE_NEW` để **không âm thầm ghi đè**.

### 5.2. Integration test inject service qua Spring

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.UUID;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class LocalFileStoreIT {

    private static final Path ROOT = createOwnedRoot();

    @DynamicPropertySource
    static void storageProperties(DynamicPropertyRegistry registry) {
        registry.add("app.storage.root", () -> ROOT.toString());
    }

    @Autowired
    LocalFileStore store;

    @Test
    void persistsAndReadsBytesFromItsOwnRoot() throws IOException {
        String objectId = "upload_" + UUID.randomUUID().toString().replace("-", "");
        byte[] payload = "student_id,course_id\n42,7\n"
                .getBytes(StandardCharsets.UTF_8);

        Path saved = store.put(objectId, payload);

        assertTrue(saved.startsWith(ROOT));
        assertArrayEquals(payload, store.get(objectId));
        assertArrayEquals(payload, Files.readAllBytes(saved));
    }

    private static Path createOwnedRoot() {
        try {
            return Files.createTempDirectory("local-file-store-it-");
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    @AfterAll
    static void cleanup() throws IOException {
        // Chỉ xóa ROOT do chính class này tạo;
        // bảo đảm không còn background task dùng ROOT.
        Files.walkFileTree(ROOT, new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult visitFile(Path file, BasicFileAttributes attrs)
                    throws IOException {
                Files.delete(file);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult postVisitDirectory(Path dir, IOException exc)
                    throws IOException {
                if (exc != null) {
                    throw exc;
                }
                Files.delete(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }
}
```

Ví dụ áp dụng Spring Boot, JUnit Jupiter và Java 17+. `LocalFileStore` là bean ứng dụng ở mục 5.1. Nếu có nhiều test methods trong class này, các method dùng chung `ROOT` nên cần object ID duy nhất, hoặc cấp workspace con riêng và truyền namespace vào API/service. Khi test thực sự cần root mới cho từng method, cân nhắc tạo context riêng cho mỗi method hoặc thiết kế service nhận workspace/context theo request; đừng thay đổi system property toàn cục giữa các method.

**Bẫy Spring TestContext cache:** context có thể được cache và tái sử dụng giữa các lớp nếu cấu hình bằng nhau. Nếu xóa storage root nhưng bean cũ còn được tái sử dụng, lớp sau nhận đường dẫn không còn tồn tại. `@DirtiesContext(AFTER_CLASS)` trong ví dụ buộc đóng context sau class; chi phí là khởi tạo lại context. Khi cả suite dùng một context dài hạn, hãy sở hữu root theo **vòng đời context** và cô lập theo key/prefix của từng test, thay vì xóa root theo class.

## 6. Vòng đời staging file và xuất bản kết quả

Tệp vừa upload thường chưa phải output cuối cùng. Một quy trình an toàn là:

1. Cấp staging file duy nhất dưới workspace của operation.
2. Ghi hết dữ liệu và đóng output stream.
3. Validate checksum, kích thước, định dạng và business rules.
4. Nếu cần đảm bảo không nhìn thấy dữ liệu ghi dở, chuyển tệp tới tên đích **trong cùng filesystem** bằng atomic move (khi filesystem hỗ trợ).
5. Xóa staging file trong `finally` dù validate hoặc move thất bại.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public Path receive(InputStream source, Path ownedOperationDir, String objectId)
        throws IOException {
    Path staging = Files.createTempFile(ownedOperationDir, "upload-", ".part");
    try {
        try (InputStream input = source;
             var output = Files.newOutputStream(staging)) {
            input.transferTo(output);
        }

        // objectId đã được validate theo allowlist trước khi gọi.
        Path result = ownedOperationDir.resolve(objectId + ".bin");

        // ATOMIC_MOVE chỉ bảo đảm khi provider hỗ trợ và cùng filesystem.
        // Nếu contract yêu cầu tính nguyên tử, test phải phát hiện khi không hỗ trợ.
        try {
            return Files.move(staging, result, StandardCopyOption.ATOMIC_MOVE);
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException("Atomic publish is required", e);
        }
    } finally {
        Files.deleteIfExists(staging);
    }
}
```

Trong thực tế, contract phải định nghĩa xử lý khi đích đã tồn tại. Đừng giả định `ATOMIC_MOVE` có cùng hành vi ghi đè trên mọi provider; nếu cần **create-if-absent** nghiêm ngặt, thiết kế protocol/locking phù hợp và test xung đột rõ ràng. Cũng cần giới hạn kích thước upload để tránh lấp đầy ổ đĩa tạm.

Với file quá lớn, nên streaming thay vì đọc toàn bộ vào bộ nhớ. Để cleanup đáng tin cậy trên Windows, phải đóng stream/channel, tiến trình ngoài và các file handle trước khi xóa.

## 7. Test tải lên đồng thời: kiểm tra sự xung đột thật

Chạy test song song không đủ chứng minh code không ghi đè. Cần một test chủ động tạo áp lực đồng thời trên tài nguyên liên quan.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ConcurrentTempFileIT {

    @Test
    void parallelAllocationsNeverReuseAFile(@TempDir Path root) throws Exception {
        var executor = Executors.newFixedThreadPool(8);
        try {
            List<Callable<Path>> jobs = new ArrayList<>();
            for (int i = 0; i < 64; i++) {
                jobs.add(() -> Files.createTempFile(root, "upload-", ".part"));
            }

            List<Future<Path>> results = executor.invokeAll(
                    jobs, 10, TimeUnit.SECONDS);

            var uniquePaths = new HashSet<Path>();
            for (Future<Path> result : results) {
                assertFalse(result.isCancelled(), "Creation timed out");
                Path path = result.get();
                assertTrue(Files.isRegularFile(path));
                assertTrue(uniquePaths.add(path), "Duplicate temp path");
            }
            assertEquals(64, uniquePaths.size());
        } finally {
            executor.shutdownNow();
        }
    }
}
```

Đây là bài kiểm tra cơ chế cấp phát của filesystem. Với **ứng dụng** thực tế, thay nhiệm vụ tạo file bằng 20–100 yêu cầu gọi API/service cùng lúc, cố ý dùng cùng `originalFilename` nhưng mỗi yêu cầu có correlation/object ID riêng; kiểm tra tất cả nội dung trả về khớp request, không rò rỉ dữ liệu giữa người dùng, không mất file và không ghi đè. Phải chờ các tác vụ kết thúc với timeout rồi cleanup.

JUnit parallel execution có thể bật nhiều lớp/method đồng thời; đừng dựa vào thứ tự test hoặc global mutable field để xác nhận isolation. Nếu test có race cần khóa thật, việc khóa phải đặt trong application code và được test theo yêu cầu nghiệp vụ.

## 8. Testcontainers: phân biệt đường dẫn host và container

Host và container có filesystem namespace riêng. `C:\temp\upload.csv` trên Windows host không đồng nghĩa `/tmp/upload.csv` trong container Linux. Nếu Docker daemon nằm trên máy khác hoặc trong VM, bind mount có thể không thấy host path như ta kỳ vọng.

| Cách cung cấp file | Lợi ích | Giới hạn |
| --- | --- | --- |
| `copyFileToContainer` / `withCopyFileToContainer` | Đưa fixture vào container cụ thể; tránh lệ thuộc mount host | Copy là snapshot, thay đổi trên host không tự đồng bộ |
| Bind mount một **workspace riêng** | Hai bên cùng nhìn dữ liệu trong trường hợp Docker hỗ trợ | Phụ thuộc daemon/OS/quyền và path mapping; không mount cả thư mục dùng chung |
| Tạo file bên trong container | Sát môi trường runtime | Phải tự quản lý cleanup trong container, container có thể bị tái sử dụng |
| Giao tiếp qua API thật (HTTP/S3/FTP) | Kiểm tra đúng boundary ứng dụng | Cần namespace tài nguyên ngoài và policy dọn |

Ví dụ copy fixture vào container sau khi đã start:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.utility.MountableFile;

class ContainerFileIT {

    @Test
    void copiesOwnedFixtureIntoItsOwnContainer(@TempDir Path root)
            throws Exception {
        Path input = root.resolve("payload.txt");
        Files.writeString(input, "integration-test");

        try (GenericContainer<?> container = new GenericContainer<>(
                DockerImageName.parse("alpine:3.20"))
                .withCommand("sleep", "120")) {

            container.start();
            container.copyFileToContainer(
                    MountableFile.forHostPath(input), "/tmp/payload.txt");

            var response = container.execInContainer(
                    "cat", "/tmp/payload.txt");

            assertEquals(0, response.getExitCode());
            assertEquals("integration-test", response.getStdout());
        }
    }
}
```

Đây là ví dụ test boundary giữa host và filesystem container; việc đóng container trong `try-with-resources` thuộc owner test. Khi test tích hợp với S3-compatible storage (ví dụ MinIO), fixture không nằm dưới `@TempDir` trên host mà là object key trong bucket/prefix. Phải cấp prefix duy nhất như `it/<run>/<test>/<uuid>`, chỉ xóa prefix do test sở hữu và tránh dùng một bucket chung với thao tác `delete all`.

**Lưu ý Testcontainers reuse:** nếu dùng container tái sử dụng giữa các lượt chạy, container stop không còn bảo đảm xóa dữ liệu. Cần namespace theo run và cleanup chính xác; kiểm thử với môi trường sạch để phát hiện phụ thuộc vào dữ liệu tồn đọng.

## 9. Fixture, output và tài nguyên ngoài cần cô lập cùng nhau

Một test có thể dùng ba kiểu tài nguyên cùng lúc:

- **Fixture input:** CSV, JSON, ảnh hoặc archive dùng làm dữ liệu nhập.
- **Staging/output:** file tạm do application tạo, bản export, log, báo cáo.
- **State ngoài filesystem:** database row, queue message, object storage key, metadata record.

Nếu chỉ cấp tên riêng cho file nhưng hai test vẫn dùng cùng database ID, test vẫn có thể va chạm. Hãy dùng một `operationId` duy nhất để liên kết record DB, object key, message ID và log; đây là mã correlation, không phải tên đường dẫn đến từ user.

Ví dụ triển khai theo request:

```text
run root: /tmp/integration-files-<unique>
operation: /tmp/integration-files-<unique>/operation-<unique>
uploaded filename: students.csv       (chỉ là metadata)
stored file: operation-<unique>/payload-<unique>.part
database import_id: <uuid>
object storage key: it/<run>/<import-id>/result.json
```

Không assume `@Transactional` rollback sẽ rollback filesystem: file write và database commit là hai cơ chế độc lập. Nếu integration test tạo dữ liệu DB rồi thất bại trước cleanup file, `@AfterEach` hoặc `finally` vẫn phải xử lý file thuộc owner. Nếu quy trình bất đồng bộ, cần đợi transaction của application commit và side effect hoàn tất trước khi xác minh hoặc cleanup.

Đối với test upload qua HTTP, hãy assert bằng API trả metadata/download và kiểm tra bytes/checksum sau khi thao tác hoàn thành; đồng thời assert vùng staging không còn file mồ côi khi hợp đồng yêu cầu. Gọi trực tiếp hàm parser với byte array chỉ kiểm tra parser, chưa kiểm tra Multipart handling, tạo tệp tạm, quyền truy cập hoặc filesystem I/O.

## 10. Cleanup đúng thứ tự, kể cả khi có lỗi

Cleanup là một phần của oracle: không nên để bài test xanh nhưng để lại hàng nghìn file sau mỗi CI run.

Thứ tự phù hợp:

1. Chờ consumer/background job/export task kết thúc hoặc hủy có kiểm soát.
2. Đóng stream, channel, ZIP archive, file lock và process đang mở tệp.
3. Assert side effect cuối cùng; ghi nhận lỗi và đường dẫn tương đối để chẩn đoán.
4. Dọn staging, output và root **do chính test cấp phát**.
5. Nếu cleanup thất bại, báo lỗi rõ để tìm file handle hoặc quyền hạn, tránh nuốt exception.

Với `@TempDir`, JUnit chịu trách nhiệm phần lớn cleanup. Với root tự tạo ở phạm vi class/context hoặc tài nguyên ngoài, dùng `@AfterAll`, lifecycle hook hoặc `try/finally`. API `Files.walkFileTree` mặc định không đi theo symbolic links nếu không chỉ định `FOLLOW_LINKS`, phù hợp khi xóa cây tệp do test sở hữu. Tuy nhiên chỉ cần nhầm `ROOT` sang shared directory là có thể phá dữ liệu khác: **không** dùng xóa đệ quy trên `java.io.tmpdir`, workspace của toàn CI runner hay bucket root.

Nếu CI job bị kill cứng, hook cleanup có thể không chạy. Phòng tuyến bổ sung là runner/job workspace tạm có lifecycle rõ ràng, TTL cho artifact/object theo namespace hoặc job dọn **đúng run đã hết hạn**. Không dùng TTL ngắn đến mức xóa dữ liệu của test còn chạy.

### Phải thử cả nhánh thất bại

Các case kiểm tra cleanup hữu ích:

- Upload quá dung lượng, dữ liệu sai định dạng hoặc checksum mismatch.
- Service báo lỗi giữa lúc ghi file hoặc trước khi đổi tên staging sang đích.
- Database commit/rollback không tương ứng với thời điểm file tồn tại.
- Operation bị timeout/cancel; background worker còn chạy hay không.
- Hai request cùng tên file gốc; một request fail, request còn lại vẫn toàn vẹn.
- Retry cùng request ID: tạo mới, trả lại kết quả cũ hay báo conflict đúng contract.

Với mỗi case, ghi rõ **file nào được phép còn lại** và **file nào bắt buộc bị xóa**. Một số workflow cố ý giữ tệp phục vụ retry hoặc điều tra lỗi; test phải áp dụng retention policy được định nghĩa, thay vì giả định mọi lỗi đều xóa ngay.

## 11. Không để đường dẫn người dùng phá ranh giới workspace

Cô lập test cũng giúp phát hiện lỗi bảo mật và tính đúng đắn:

- Tên file tải lên như `../../other-run/output.csv` hoặc đường dẫn tuyệt đối không được quyết định destination.
- `Path.normalize()` kết hợp `startsWith(root)` là bước kiểm tra từ vựng hữu ích, nhưng **không đủ** nếu kẻ tấn công có thể tạo symlink trong root. Cần chính sách không theo symlink, kiểm soát quyền tạo entry và thao tác filesystem thích hợp.
- Không ghi log toàn bộ đường dẫn tuyệt đối nếu nó chứa thông tin nhạy cảm; log `runId`, `operationId` và đường dẫn tương đối đã được kiểm soát.
- Khi ứng dụng nhận tên file từ HTTP multipart, lưu nguyên tên (đã làm sạch cho hiển thị) như metadata; server tạo object key nội bộ độc lập.
- Dùng `CREATE_NEW` hoặc API cấp phát nguyên tử để tránh lỗi check-then-act (`exists()` rồi `write()`) dưới concurrency.
- Đảm bảo chính sách retention và quyền đọc/ghi phù hợp với cả Linux CI và Windows developer workstation.

Cần test negative cases: cùng tên file, ký tự Unicode, tên rất dài, path traversal, thao tác tạo file đồng thời và quyền thư mục bị từ chối (nếu môi trường kiểm thử kiểm soát được permission). Không tự tạo symlink trong shared/production directory để thử nghiệm.

## 12. Thiết kế phép thử và oracle

| Tình huống | Setup | Hành động | Kết quả cần xác minh |
| --- | --- | --- | --- |
| Hai lần upload trùng tên | Hai operation dirs, cùng `report.csv` | Gửi 2 request | Nội dung/metadata độc lập; không overwrite |
| Hai test chạy song song | Cấp namespace riêng | Chạy đồng thời | Không đọc/cleanup tài nguyên của nhau |
| Retry cùng request | Thông tin retry key hợp lệ | Gửi lại sau timeout | Xử lý theo contract idempotency hoặc conflict |
| Process trước để lại file | Root cũ còn trên runner | Khởi tạo run mới | Không dùng nhầm file cũ; root mới riêng |
| Upload sai định dạng | Fixture invalid | API reject | Không còn staging mồ côi ngoài policy |
| Lỗi khi ghi | Giả lập stream lỗi | Upload | Tài nguyên đang mở được đóng; cleanup đúng |
| File publish | File ghi dở trong staging | Hoàn tất chuyển đích | Consumer chỉ thấy file hoàn chỉnh nếu contract yêu cầu |
| Application + database | DB và file storage thật | Import/export | Cả file và row đúng sau commit |
| Host → container | Fixture dưới root riêng | Copy vào container | Container đọc đúng bytes, không phụ thuộc mount chung |
| Windows/CI cleanup | File đã mở rồi đóng | Cleanup | Không còn handle giữ file, root được dọn |

**Oracle cần đo bằng kết quả hệ thống**, chẳng hạn bytes tải xuống, record đã commit, số file ở workspace và đường dẫn được sinh. Kiểm tra mỗi tên file có UUID không đủ chứng minh service thật đã sử dụng namespace đúng. Với xử lý bất đồng bộ, thay `Thread.sleep` bằng polling có timeout (Awaitility, Future, latch hoặc API job status); chỉ assert sau khi trạng thái hoàn tất.

## 13. Chẩn đoán lỗi CI liên quan đến tệp tạm

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh |
| --- | --- | --- |
| Pass một mình, fail khi chạy suite | Shared filename/root, cleanup chéo | Log namespace/operation ID, so sánh paths |
| File có nội dung của test khác | Reuse filename hoặc object key | Kiểm tra key, root, số process |
| `FileAlreadyExistsException` | Tên đích cố định hoặc retry không idempotent | Xem `CREATE_NEW` và contract về conflict |
| `NoSuchFileException` giữa test | Root bị xóa khi worker còn chạy | Kiểm tra lifecycle, async completion và `@AfterAll` |
| `AccessDeniedException` khi xóa | Windows handle/stream/process chưa đóng | Kiểm tra open resources và stack trace cleanup |
| Application đọc nhầm từ lần chạy cũ | Root tái sử dụng, cache context | In storage root tại context startup |
| Docker không thấy file host | Mount mapping sai hoặc remote daemon | Kiểm tra path trong container; thử copy fixture |
| Cleanup xóa dữ liệu ngoài test | Root không đúng ownership | Kiểm tra path đích và logic recursive delete |
| Hết dung lượng temp trên CI | Leak file, log/artifact lớn, không giới hạn upload | Đo dung lượng theo run, kiểm tra teardown/TTL |
| Test timeout khi chờ file | Job chưa hoàn thành, lỗi listener hoặc query sai key | Kiểm tra job state, correlation ID, exception logs |

Để tái hiện, chạy nhiều lần với concurrency giống CI và cùng filesystem/platform nếu có thể. Log có cấu trúc: test name, run namespace, operation ID, vị trí lưu trữ tương đối, thời điểm tạo/xóa, kết quả cleanup. Tránh phụ thuộc vào thứ tự test hoặc thêm sleep để che race.

## 14. Bài thực hành: nhập CSV an toàn qua nhiều lần chạy

**Bối cảnh:** API `POST /imports` nhận CSV, tạo job ID, ghi tệp vào storage tạm và trả trạng thái. Một worker đọc file, cập nhật PostgreSQL rồi xóa staging sau khi job kết thúc.

**Yêu cầu triển khai:**

1. Cấp root riêng cho từng Spring test context hoặc CI run; cấu hình vào application qua property thay vì hardcode `/tmp`.
2. Dùng job ID/operation ID cho mỗi request; tạo staging file bằng API nguyên tử dưới operation directory.
3. Tạo hai fixture cùng tên gốc `students.csv` với nội dung khác nhau; upload đồng thời qua API thật.
4. Đợi cả hai job hoàn tất bằng timeout; kiểm tra record database theo job ID và dữ liệu đã nhập không bị trộn.
5. Thử lỗi CSV và timeout; kiểm tra staging cleanup hoặc retention theo chính sách.
6. Thử retry cùng idempotency key; xác minh không tạo bản import kép nếu contract yêu cầu idempotency.
7. Chạy bài test trong CI với ít nhất hai workers/shards; xác nhận mỗi worker chỉ dọn dữ liệu của mình.
8. Kiểm tra context cache, transaction commit, file handle và dữ liệu tồn đọng khi test thất bại.

### Given – When – Then minh họa

| Given | When | Then |
| --- | --- | --- |
| Hai request có cùng original filename, khác operation ID | Upload cùng lúc | Mỗi job xử lý đúng bytes của mình |
| Có root cũ từ build trước | Bắt đầu test mới | Root mới không trùng và không đọc file cũ |
| File đang được ghi dở | Consumer tìm output cuối | Chưa thấy partial output nếu publish contract là atomic |
| Parser ném lỗi sau khi tạo staging | Job trả FAILED | Cleanup/retention đúng policy; job khác không bị ảnh hưởng |
| DB ghi thành công nhưng cleanup file fail | Hoàn tất job | Test phát hiện file leak và vẫn phân biệt trạng thái DB |
| Container được start cho test | Copy fixture qua API Testcontainers | Đọc đúng dữ liệu, không phụ thuộc host path hardcoded |

### Câu hỏi tự kiểm tra

1. Vì sao thêm timestamp vào filename chưa đủ để tránh collision?
2. `Files.createTempFile` khác với `root.resolve(UUID...)` ở bước cấp phát thực tế ra sao?
3. Vì sao `@TempDir` của method không thể được lấy trực tiếp làm property cho Spring bean đã khởi tạo?
4. Spring context cache có thể khiến test class kế tiếp dùng đường dẫn storage đã bị xóa như thế nào?
5. Vì sao rollback database không đồng nghĩa rollback file write?
6. Khi hai consumers dùng cùng filesystem path, ai sở hữu cleanup?
7. Bind mount và copy fixture vào container khác nhau ở điểm nào?
8. Cần xác minh những gì ngoài việc hai đường dẫn có tên khác nhau?
9. Vì sao không nên xóa toàn bộ system temp khi test kết thúc?
10. Retry request có thể gây trùng file hoặc duplicate DB row dù test dùng UUID ở staging như thế nào?

## 15. Checklist trước khi đưa vào CI

- [ ] Từng test/run có root hoặc namespace rõ owner và vòng đời.
- [ ] Tên fixture/output được cấp phát bằng API tránh race; không phụ thuộc timestamp duy nhất.
- [ ] Tên file do client gửi không được dùng làm đường dẫn nội bộ không kiểm soát.
- [ ] Có cơ chế tránh ghi đè ngoài ý muốn và contract xử lý đích đã tồn tại.
- [ ] Spring bean nhận storage root qua cấu hình ở thời điểm context startup.
- [ ] Spring TestContext cache và lifecycle xóa root tương thích nhau.
- [ ] Test methods chạy song song không ghi/chạm/cleanup cùng tài nguyên không được chia sẻ.
- [ ] Tài nguyên host, container và object storage có namespace/cleanup riêng.
- [ ] Stream, file handle và background job đóng/kết thúc trước teardown.
- [ ] Test xác minh bytes, side effect DB, file leak và hành vi retry/failure.
- [ ] Cleanup chỉ xóa cây tệp do test sở hữu; không xóa thư mục chung.
- [ ] CI có giới hạn dung lượng, retention và phương án dọn root mồ côi sau job bị kill.
- [ ] Log đủ correlation ID để chẩn đoán mà không lộ dữ liệu nhạy cảm.

## 16. Kết luận

Quản lý tệp tạm trong integration test bắt đầu từ **sở hữu tài nguyên và vòng đời**, chứ không chỉ là thêm UUID vào filename. `@TempDir` giúp cô lập method; `Files.createTempDirectory/createTempFile` cấp phát an toàn trong concurrency; Spring `@DynamicPropertySource` gắn root với ApplicationContext; Testcontainers đòi hỏi phân biệt filesystem host và container. Khi API, database và messaging tham gia luồng xử lý, fixture, tệp tạm, object key và record phải có correlation riêng và được kiểm tra sau khi giao dịch hoặc background task đã hoàn tất.

Một bộ test ổn định trong CI phải chứng minh cả hai điều: kết quả của mỗi lần chạy **không bị dữ liệu lần khác ảnh hưởng**, và cleanup của lần chạy đó **không xóa dữ liệu của ai khác**.
