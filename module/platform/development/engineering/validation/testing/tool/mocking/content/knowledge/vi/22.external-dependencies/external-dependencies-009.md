# Đóng gói thao tác tệp, biến môi trường và cấu hình hệ thống

## Mục tiêu học tập

Trong unit test Java, một class có thể chứa logic nghiệp vụ rất đơn giản nhưng vẫn khó kiểm tra vì gọi trực tiếp `Files.writeString(...)`, `System.getenv(...)` hoặc `System.getProperty(...)`. Các API này phụ thuộc vào máy chạy test, quyền truy cập, thư mục làm việc, cấu hình CI và trạng thái chung của tiến trình. Nếu test phải sửa biến môi trường hoặc tạo tệp tại một đường dẫn cố định trên máy thật, lỗi thường không còn nằm riêng trong logic đang kiểm thử.

Trong chương **Phụ thuộc bên ngoài** của module thực hành test double và Mockito, bài này hướng dẫn bạn:

- Nhận diện những lời gọi tới **hệ thống tệp**, **biến môi trường** và **JVM system properties** như các ranh giới cần kiểm soát.
- Dùng **interface/port** để tách quyết định nghiệp vụ khỏi chi tiết đọc cấu hình, đọc/ghi tệp.
- Viết **adapter thật** dùng `java.nio.file.Files`, `System.getenv` và `System.getProperty`, nhưng không gọi chúng trực tiếp trong SUT.
- Viết unit test JUnit 5 + Mockito với `@Mock`, `when(...)`, `verify(...)` và `ArgumentCaptor` mà không cần ghi tệp thật.
- Dùng **fake có trạng thái** để kiểm tra luồng ghi rồi đọc tệp mà không chạm ổ đĩa.
- Dùng `@TempDir` để kiểm thử **adapter NIO thật** trong một thư mục tạm độc lập.
- Tránh rò rỉ cấu hình global giữa các test, phân biệt rõ ranh giới unit test và integration test, đồng thời cân nhắc an toàn đường dẫn.

## 1. Vì sao gọi trực tiếp API bên ngoài làm test khó tin cậy?

Hãy xem mã có vẻ hợp lý:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

final class DirectReportExporter {
    Path export(String reportId, String content) throws IOException {
        String outputDir = System.getenv("REPORT_OUTPUT_DIR");
        if (outputDir == null) {
            outputDir = System.getProperty("report.output.dir");
        }
        Path destination = Path.of(outputDir, reportId + ".txt");
        Files.writeString(destination, content, StandardCharsets.UTF_8);
        return destination;
    }
}
```

Ví dụ trên cố ý **chưa xử lý đầy đủ validation/lỗi** để thể hiện vấn đề thiết kế:

- Test chạy trên máy A có `REPORT_OUTPUT_DIR`, máy B không có nên có thể ném lỗi khi tạo `Path`.
- Nếu thư mục đích chưa tồn tại hoặc không có quyền ghi, test thất bại vì **hạ tầng** thay vì quyết định nghiệp vụ.
- Nếu test tự gọi `System.setProperty` để tạo cấu hình, nó đang sửa **trạng thái global của JVM**, có thể ảnh hưởng test khác.
- Nếu `reportId` chứa `../` hoặc dấu phân tách đường dẫn, đường dẫn đầu ra có thể vượt khỏi thư mục dự kiến.
- Muốn kiểm tra `content` được gửi tới nơi lưu trữ nào, test phải quan sát file thật hoặc thay đổi chi tiết hệ thống tệp.

**Mục tiêu không phải mock `Path`, `Files` hoặc mọi API JDK.** Ta chỉ cần đặt một ranh giới mỏng xung quanh side effect, còn logic chọn cấu hình, kiểm tra `reportId` và tạo tên tệp vẫn được chạy thật trong SUT.

## 2. Phân biệt ba nguồn phụ thuộc

| Nguồn phụ thuộc | API Java thường gặp | Rủi ro trong unit test | Ranh giới có thể trừu tượng hóa |
|---|---|---|---|
| Hệ thống tệp | `Files.readString`, `Files.writeString`, `Files.createDirectories` | I/O, quyền truy cập, dữ liệu tồn đọng, khác biệt nền tảng | `TextStore` |
| Biến môi trường tiến trình | `System.getenv("REPORT_OUTPUT_DIR")` | CI/máy khác nhau, khó đặt lại từ Java theo cách chuẩn | `SettingsSource.environment(...)` |
| JVM system properties | `System.getProperty("report.output.dir")` | Trạng thái global, test chạy song song có thể ảnh hưởng nhau | `SettingsSource.property(...)` |

**Environment variables** và **system properties** không giống nhau. Biến môi trường thường được tiến trình nhận từ hệ điều hành khi khởi chạy; system property là một tập khóa–giá trị trong JVM, có thể truyền bằng `-D...` hoặc đổi bằng `System.setProperty`. Code có thể đặt thứ tự ưu tiên giữa hai nguồn, nhưng đó phải là **quy tắc tường minh** và có test bảo vệ.

## 3. Thiết kế ports: SUT phụ thuộc vào hợp đồng, không phụ thuộc hệ thống

Ta xây service xuất báo cáo với hợp đồng:

1. `reportId` chỉ chứa chữ cái ASCII, chữ số, `_` hoặc `-`; không được chứa `/`, `\\` hay chuỗi thoát thư mục.
2. Nội dung báo cáo không được `null`.
3. Thư mục đầu ra lấy từ biến môi trường `REPORT_OUTPUT_DIR` nếu có giá trị không rỗng.
4. Nếu không có, dùng system property `report.output.dir`.
5. Nếu cả hai không có, báo lỗi **trước khi ghi tệp**.
6. Tạo đường dẫn `<thư-mục>/<reportId>.txt`, chuyển nội dung tới cổng ghi tệp và trả lại đường dẫn đã chọn.

### 3.1. Hai interface mỏng

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.Optional;

interface SettingsSource {
    Optional<String> environment(String key);
    Optional<String> property(String key);
}

interface TextStore {
    String readUtf8(Path path) throws IOException;
    void writeUtf8(Path path, String text) throws IOException;
}
```

`SettingsSource` chỉ trả dữ liệu cấu hình; `TextStore` chỉ thực hiện I/O. Không interface nào chứa quy tắc đặt tên báo cáo. Nhờ vậy, business logic có thể được kiểm thử với **mock/fake**, còn adapter thật được kiểm tra riêng.

### 3.2. Service thật với constructor injection

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.Objects;
import java.util.Optional;

final class ReportService {
    private final SettingsSource settings;
    private final TextStore files;

    ReportService(SettingsSource settings, TextStore files) {
        this.settings = Objects.requireNonNull(settings);
        this.files = Objects.requireNonNull(files);
    }

    Path export(String reportId, String content) throws IOException {
        if (content == null) {
            throw new IllegalArgumentException("Report content is required");
        }
        Path destination = destinationFor(reportId);
        files.writeUtf8(destination, content);
        return destination;
    }

    String preview(String reportId) throws IOException {
        return files.readUtf8(destinationFor(reportId));
    }

    private Path destinationFor(String reportId) {
        if (reportId == null || !reportId.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid report ID");
        }

        Optional<String> envDir = settings.environment("REPORT_OUTPUT_DIR")
            .filter(value -> !value.isBlank());

        String root = envDir.or(
                () -> settings.property("report.output.dir")
                    .filter(value -> !value.isBlank()))
            .orElseThrow(
                () -> new IllegalStateException(
                    "Report output directory is missing"));

        return Path.of(root).resolve(reportId + ".txt").normalize();
    }
}
```

**Điểm cần đọc kỹ:**

- `ReportService` là **SUT thật**, không phải Mockito mock.
- `Optional.or(() -> ...)` chỉ gọi nguồn dự phòng **khi Optional từ môi trường rỗng**. Do đó property không cần được truy vấn nếu env hợp lệ.
- `Path.of(...).resolve(...).normalize()` tạo đường dẫn theo nền tảng Java đang chạy. `normalize()` xử lý các thành phần `.`/`..` về mặt cú pháp, **không** mở tệp hay kiểm tra symlink thực tế.
- `reportId.matches(...)` loại dấu phân tách đường dẫn để giảm nguy cơ tạo tên tệp ngoài ý muốn. Trong production, còn phải xem xét nguồn và tính tin cậy của **cả thư mục cấu hình**.
- Nếu `files.writeUtf8(...)` ném `IOException`, service **truyền tiếp lỗi** cho caller; nó không được tự coi việc xuất báo cáo đã thành công.

```mermaid
flowchart LR
    T["JUnit 5 test"] --> S["ReportService thật"]
    S --> C["SettingsSource port"]
    S --> F["TextStore port"]
    C --> M["Mockito mock hoặc Map fake"]
    F --> N["Mockito mock hoặc in-memory fake"]
    F -. "Production wiring" .-> D["NioTextStore: Files API"]
    C -. "Production wiring" .-> E["JvmSettingsSource: System API"]
```

Trong test service, ta thay **port**. Trong ứng dụng thật, việc wiring các adapter chỉ là quyết định của thành phần khởi tạo ứng dụng; không cần sửa logic `ReportService`.

## 4. Adapter thật cho biến môi trường và system properties

Một adapter nhỏ giúp gom đúng hai API JVM vào một chỗ:

```java
import java.util.Optional;

final class JvmSettingsSource implements SettingsSource {
    @Override
    public Optional<String> environment(String key) {
        return Optional.ofNullable(System.getenv(key));
    }

    @Override
    public Optional<String> property(String key) {
        return Optional.ofNullable(System.getProperty(key));
    }
}
```

Adapter này chưa triển khai logic thứ tự ưu tiên; việc đó nằm ở `ReportService` nên unit test có thể kiểm tra chính sách ưu tiên một cách độc lập.

**Không nên** dùng `Mockito.mockStatic(System.class)` như phản xạ đầu tiên để thay `System.getenv`. Mock các lớp nền tảng JVM có thể bị hạn chế hoặc gây hành vi khó lường; kể cả khi làm được, test vẫn gắn chặt vào cách SUT gọi trực tiếp global API. Inject `SettingsSource` thường đơn giản và rõ hơn.

## 5. Adapter thật cho tệp: Java NIO, không có nghiệp vụ

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

final class NioTextStore implements TextStore {
    @Override
    public String readUtf8(Path path) throws IOException {
        return Files.readString(path, StandardCharsets.UTF_8);
    }

    @Override
    public void writeUtf8(Path path, String text) throws IOException {
        Path parent = path.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }
        Files.writeString(path, text, StandardCharsets.UTF_8);
    }
}
```

Trong Java NIO, overload `Files.writeString(path, text, charset)` mặc định tạo tệp nếu chưa có và ghi đè nội dung tệp đã tồn tại; nó **không bảo đảm atomic write hoặc fsync**. Nếu nghiệp vụ yêu cầu cập nhật không bị dở dang khi crash, cần thiết kế ghi tệp tạm, move/replace và kiểm tra các bảo đảm của file system thực tế.

`NioTextStore` không tự quyết định nên ghi vào thư mục nào, không tự đọc biến môi trường, không tạo ID. Nó chỉ thực hiện hợp đồng I/O, giúp **unit test không phải chạy I/O** nhưng vẫn giữ được một lớp để kiểm tra bằng `@TempDir`.

## 6. Unit test với `@Mock`: biến môi trường được ưu tiên

Đây là một test đầy đủ dùng JUnit 5 và Mockito:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.nio.file.Path;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReportServiceTest {
    @Mock SettingsSource settings;
    @Mock TextStore files;

    private ReportService service;

    @BeforeEach
    void setUp() {
        service = new ReportService(settings, files);
    }

    @Test
    void prefersEnvironmentDirectoryWithoutReadingProperty()
            throws IOException {
        // Given
        when(settings.environment("REPORT_OUTPUT_DIR"))
            .thenReturn(Optional.of("sandbox/reports"));
        Path expected = Path.of(
            "sandbox", "reports", "RPT_42.txt"
        ).normalize();

        // When
        Path actual = service.export("RPT_42", "Doanh thu: 42");

        // Then
        assertEquals(expected, actual);
        verify(files).writeUtf8(expected, "Doanh thu: 42");
        verify(settings).environment("REPORT_OUTPUT_DIR");
        verify(settings, never()).property("report.output.dir");
    }
}
```

Test này **không tạo tệp** tên `sandbox/reports/RPT_42.txt` trên máy. `files` là Mockito mock; `writeUtf8` chỉ được ghi nhận để `verify`.

Lưu ý test không stub `settings.property(...)` vì đường đi env hợp lệ không sử dụng nguồn ấy. Việc stub thừa trong `@BeforeEach` có thể bị `STRICT_STUBS` báo `UnnecessaryStubbingException`; vì vậy, hãy đặt stubbing ở đúng bài test cần nó.

### Vì sao `verify` tại đây hợp lý?

Việc chọn **đường dẫn và nội dung ghi ra tệp** là hợp đồng quan sát được ở ranh giới `TextStore`. `verify(files).writeUtf8(expected, "...")` kiểm tra đúng điều ấy. Ngược lại, yêu cầu test không cần xác minh service đã gọi từng helper tạo tên tệp theo đúng thứ tự nội bộ.

## 7. Test fallback, thiếu cấu hình và input không hợp lệ

Các test sau có thể được bổ sung **trong cùng `ReportServiceTest`** ở mục 6. Chúng dùng các field `settings`, `files` và `service` đã có, nên mỗi đoạn là phương thức test, không phải một class Java độc lập.

### 7.1. Không có biến môi trường: dùng system property

```java
@Test
void fallsBackToSystemProperty() throws IOException {
    when(settings.environment("REPORT_OUTPUT_DIR"))
        .thenReturn(Optional.empty());
    when(settings.property("report.output.dir"))
        .thenReturn(Optional.of("backup/reports"));

    Path result = service.export("MAY", "Bản nháp");

    Path expected = Path.of(
        "backup", "reports", "MAY.txt"
    ).normalize();
    assertEquals(expected, result);
    verify(files).writeUtf8(expected, "Bản nháp");
}
```

Nếu môi trường trả `Optional.of("   ")`, `filter(value -> !value.isBlank())` vẫn loại nó và chuyển sang property. Hãy test thêm khi chính sách coi chuỗi toàn khoảng trắng là thiếu cấu hình.

### 7.2. Không có cấu hình: báo lỗi trước khi ghi

```java
@Test
void rejectsMissingOutputDirectoryWithoutWriting() {
    when(settings.environment("REPORT_OUTPUT_DIR"))
        .thenReturn(Optional.empty());
    when(settings.property("report.output.dir"))
        .thenReturn(Optional.empty());

    IllegalStateException error = assertThrows(
        IllegalStateException.class,
        () -> service.export("MAY", "Report")
    );

    assertEquals(
        "Report output directory is missing",
        error.getMessage()
    );
    verifyNoInteractions(files);
}
```

**Giải thích:** test yêu cầu service không gọi cổng ghi tệp khi chưa biết đích. `verifyNoInteractions(files)` diễn đạt đúng ý định hơn việc chỉ so sánh exception.

### 7.3. `reportId` không an toàn: dừng trước khi đọc cấu hình

```java
@Test
void rejectsPathTraversalStyleReportId() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.export("../secret", "Report")
    );
    verifyNoInteractions(settings, files);
}
```

Đây là một **quy tắc đặt tên rõ ràng**, không phải khẳng định hệ thống đã an toàn trước mọi path traversal. Với file path lấy từ dữ liệu bên ngoài, còn phải xét symbolic links, thư mục gốc không đáng tin, quyền truy cập và điều kiện cạnh tranh giữa kiểm tra và sử dụng.

### 7.4. Nội dung `null`: không side effect

```java
@Test
void rejectsNullContentBeforeReadingSettings() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.export("MAY", null)
    );
    verifyNoInteractions(settings, files);
}
```

Điểm mạnh của các test này là **không cần dữ liệu môi trường thật**. Chúng đưa đúng những giá trị cần thiết qua mock rồi kiểm tra các nhánh nghiệp vụ.

## 8. `ArgumentCaptor`: kiểm tra đường dẫn được tạo bên trong SUT

Đôi khi tên tệp hoặc đường dẫn được tạo qua nhiều bước và ta muốn xem đối số thực tế truyền tới port. Captor rất phù hợp với loại dữ liệu **được SUT tạo mới**.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.nio.file.Path;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReportPathCaptorTest {
    @Mock SettingsSource settings;
    @Mock TextStore files;
    @Captor ArgumentCaptor<Path> targetCaptor;

    @Test
    void capturesFileDestination() throws IOException {
        when(settings.environment("REPORT_OUTPUT_DIR"))
            .thenReturn(Optional.of("reports"));

        ReportService service = new ReportService(settings, files);
        service.export("Q4_2026", "Tổng hợp");

        verify(files).writeUtf8(
            targetCaptor.capture(),
            eq("Tổng hợp")
        );

        assertEquals(
            Path.of("reports", "Q4_2026.txt"),
            targetCaptor.getValue()
        );
    }
}
```

`targetCaptor.capture()` là Mockito argument matcher. Khi cùng lời gọi `verify` có matcher, những đối số còn lại cũng cần matcher, ví dụ `eq("Tổng hợp")`. Nếu có một đường dẫn `expected` rõ ràng, `verify(files).writeUtf8(expected, "Tổng hợp")` còn ngắn hơn; không bắt buộc dùng captor ở mọi test.

**Captor chỉ thấy tham số mock nhận được.** Nó không chứng minh tệp đã tồn tại thật hoặc dữ liệu đã được flush xuống đĩa.

## 9. Đường đi lỗi I/O: mock `IOException` thay vì phá quyền tệp thật

Một unit test có thể kiểm tra cách service phản hồi khi dependency ghi tệp thất bại, không cần làm thư mục thật trở thành read-only:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.nio.file.Path;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReportServiceIOExceptionTest {
    @Mock SettingsSource settings;
    @Mock TextStore files;

    @Test
    void propagatesWriteFailure() throws IOException {
        when(settings.environment("REPORT_OUTPUT_DIR"))
            .thenReturn(Optional.of("out"));
        Path destination = Path.of("out", "R1.txt");
        doThrow(new IOException("disk unavailable"))
            .when(files).writeUtf8(eq(destination), eq("payload"));

        ReportService service = new ReportService(settings, files);
        IOException error = assertThrows(
            IOException.class,
            () -> service.export("R1", "payload")
        );

        assertEquals("disk unavailable", error.getMessage());
        verify(files).writeUtf8(destination, "payload");
    }
}
```

`TextStore.writeUtf8` là phương thức `void`, nên `doThrow(...).when(files).writeUtf8(...)` phù hợp. `IOException` được cho phép vì interface có khai báo `throws IOException`; không tự stub một checked exception không tương thích với chữ ký phương thức.

Ở đây ta xác minh **chính sách truyền tiếp lỗi** của SUT. Muốn biết adapter NIO phản ứng thế nào với ổ đĩa đầy, quyền ghi hoặc file system đặc biệt, cần test phù hợp với môi trường I/O thật.

## 10. Fake có trạng thái: kiểm tra chuỗi ghi rồi đọc mà không dùng ổ đĩa

Với Mockito mock, `files.writeUtf8(...)` mặc định không thực sự lưu gì. Nếu cần test một chuỗi thao tác **ghi rồi đọc lại** và quan sát nội dung, có thể dùng fake in-memory.

```java
import java.io.IOException;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;

final class InMemoryTextStore implements TextStore {
    private final Map<Path, String> contents = new HashMap<>();

    @Override
    public void writeUtf8(Path path, String text) {
        contents.put(path.normalize(), text);
    }

    @Override
    public String readUtf8(Path path) throws IOException {
        String value = contents.get(path.normalize());
        if (value == null) {
            throw new NoSuchFileException(path.toString());
        }
        return value;
    }

    int fileCount() {
        return contents.size();
    }
}
```

Fake này chỉ mô phỏng **nội dung tệp và hành vi ghi đè** trong phạm vi một process; nó không mô phỏng permission, encoding error, directory, file lock hay crash. Với test về việc ghi đúng dữ liệu, nó đơn giản và dễ suy luận hơn một file system thật.

Thêm fake cho cấu hình:

```java
import java.util.Map;
import java.util.Optional;

final class MapSettingsSource implements SettingsSource {
    private final Map<String, String> env;
    private final Map<String, String> properties;

    MapSettingsSource(
            Map<String, String> env,
            Map<String, String> properties) {
        this.env = Map.copyOf(env);
        this.properties = Map.copyOf(properties);
    }

    @Override
    public Optional<String> environment(String key) {
        return Optional.ofNullable(env.get(key));
    }

    @Override
    public Optional<String> property(String key) {
        return Optional.ofNullable(properties.get(key));
    }
}
```

Unit test dùng cả hai fake:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.file.Path;
import java.util.Map;
import org.junit.jupiter.api.Test;

class ReportServiceWithFakesTest {
    @Test
    void writesAndReadsSamePathWithoutRealFile() throws IOException {
        MapSettingsSource settings = new MapSettingsSource(
            Map.of("REPORT_OUTPUT_DIR", "virtual-reports"),
            Map.of("report.output.dir", "unused-fallback")
        );
        InMemoryTextStore files = new InMemoryTextStore();
        ReportService service = new ReportService(settings, files);

        Path first = service.export("MAY", "Lần đầu");
        assertEquals(
            Path.of("virtual-reports", "MAY.txt"),
            first
        );
        assertEquals("Lần đầu", service.preview("MAY"));

        Path second = service.export("MAY", "Đã cập nhật");
        assertEquals(first, second);
        assertEquals("Đã cập nhật", files.readUtf8(first));
        assertEquals(1, files.fileCount());
    }
}
```

Test này bảo vệ hợp đồng **ghi đè theo cùng tên báo cáo**. Fake giữ trạng thái ở hai lần `export`, nên việc so sánh `fileCount()==1` có ý nghĩa. Ngược lại, nếu yêu cầu nghiệp vụ là **không ghi đè**, cả `NioTextStore` và fake cần đổi chính sách theo một hợp đồng mới, chẳng hạn dùng `CREATE_NEW`.

## 11. Kiểm thử adapter NIO thật bằng JUnit 5 `@TempDir`

Không nên dùng mock để chứng minh adapter đã đọc/ghi tệp thật đúng cách. Một phép kiểm thử riêng cho adapter có thể dùng thư mục tạm do JUnit quản lý:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class NioTextStoreTest {
    @TempDir Path tempDir;

    @Test
    void writesAndReadsUtf8InIsolatedDirectory() throws IOException {
        NioTextStore store = new NioTextStore();
        Path destination = tempDir.resolve(
            Path.of("nested", "monthly.txt")
        );

        store.writeUtf8(destination, "Báo cáo tháng Năm");

        assertTrue(Files.exists(destination));
        assertEquals(
            "Báo cáo tháng Năm",
            Files.readString(destination, StandardCharsets.UTF_8)
        );
        assertEquals(
            "Báo cáo tháng Năm",
            store.readUtf8(destination)
        );

        // Quy tắc ghi đè của adapter.
        store.writeUtf8(destination, "Nội dung mới");
        assertEquals("Nội dung mới", store.readUtf8(destination));
    }
}
```

`@TempDir` cung cấp một thư mục tạm được quản lý theo lifecycle JUnit. Test không cần biết đường dẫn cố định như `C:\\temp` hay `/tmp/my-app`, và không phải giả định thư mục dự án có quyền ghi. Khi dùng `@TempDir`, JUnit phụ trách dọn thư mục theo chính sách cleanup của annotation/phiên bản đang dùng.

**Phạm vi bằng chứng:** test này kiểm chứng adapter sử dụng NIO được trong file system thử nghiệm, không chứng minh volume trong container production có quyền ghi, đủ dung lượng hay có cùng bảo đảm về atomic move.

### Khi nào dùng mock, fake hay `@TempDir`?

| Mục đích | Lựa chọn tốt | Bằng chứng thu được |
|---|---|---|
| Service chọn đúng thư mục ưu tiên | Mockito `@Mock SettingsSource` | Quy tắc env > property |
| Service gọi ghi tệp với đúng path/content | `@Mock TextStore`, `verify` hoặc `ArgumentCaptor` | Tương tác ở ranh giới |
| Ghi rồi đọc nhiều lần, kiểm tra trạng thái | `InMemoryTextStore` fake | Hành vi in-memory qua các lời gọi |
| `Files.writeString` ghi UTF-8 và tạo thư mục | Adapter thật + `@TempDir` | I/O thật trong sandbox test |
| Quyền truy cập/volume/container production | Integration/system test đúng môi trường | Hành vi thật của hạ tầng triển khai |

## 12. Không sửa biến môi trường hoặc JVM property global chỉ để chạy unit test

### 12.1. Tránh thao tác biến môi trường trực tiếp

Java không cung cấp API chuẩn, đơn giản và có thể tin cậy để sửa bản đồ mà `System.getenv()` trả về cho toàn bộ tiến trình. Những mẹo reflection hoặc thay map internal của JVM phụ thuộc phiên bản Java, quyền truy cập module và cơ chế chạy test; chúng có thể không hoạt động trong CI.

Thay vào đó:

```java
SettingsSource settings = new MapSettingsSource(
    Map.of("REPORT_OUTPUT_DIR", "virtual-reports"),
    Map.of()
);
```

Ở đây đầu vào cấu hình được **truyền trực tiếp vào test double**. Không cần sửa môi trường của hệ điều hành hay tiến trình.

### 12.2. `System.setProperty` có thể làm bẩn test khác

System properties là trạng thái dùng chung trong JVM. Ví dụ:

```java
System.setProperty("report.output.dir", "tmp-for-one-test");
```

Nếu không khôi phục, test sau có thể nhận cấu hình sai. Nếu nhiều test chạy song song, việc khôi phục bằng `finally` vẫn **không bảo đảm isolation hoàn toàn**, vì một test khác có thể đọc giá trị tạm thời trong khoảng thời gian property bị sửa.

Khi thực sự cần kiểm thử `JvmSettingsSource` đọc một system property, có thể dùng `try/finally` để giảm rò rỉ trong test tuần tự:

```java
String key = "report.output.dir";
String previous = System.getProperty(key);
try {
    System.setProperty(key, "sandbox");
    assertEquals(
        Optional.of("sandbox"),
        new JvmSettingsSource().property(key)
    );
} finally {
    if (previous == null) {
        System.clearProperty(key);
    } else {
        System.setProperty(key, previous);
    }
}
```

Đoạn trên minh họa cleanup trong một method test có các import/fixture phù hợp; **không** phải lời khuyên dùng property mutation cho mọi unit test. Với chạy song song, hãy cô lập quy trình kiểm thử môi trường hoặc chạy test kiểu này theo chính sách phù hợp, thay vì cố giải quyết bằng `reset(mock)`.

### 12.3. Config từ Spring, Docker hoặc CI vẫn cần test ở cấp khác

Nếu ứng dụng dùng Spring `@ConfigurationProperties`, Docker secrets hoặc Kubernetes environment, unit test với `MapSettingsSource` **không chứng minh cấu hình thực đã được bind/inject**. Hãy kiểm tra adapter hoặc cấu hình bằng integration test có môi trường phù hợp. Tách biệt hai loại bằng chứng giúp tránh test vừa chậm, vừa phụ thuộc vào external state.

## 13. Những giới hạn an toàn và độ bền cần hiểu

Đóng gói I/O không tự khiến một ứng dụng an toàn hoặc bền vững. Một số vấn đề nằm ngoài mục tiêu unit test này:

| Vấn đề | Unit test với mock/fake bảo vệ gì? | Cần kiểm tra hoặc thiết kế thêm |
|---|---|---|
| Path traversal | Validation của `reportId` và path truyền qua port | Root đáng tin, symlink, canonical path, quyền truy cập |
| Tệp đang bị tiến trình khác khóa | Cách SUT phản ứng với `IOException` đã stub | Integration test theo file system/OS |
| Ổ đĩa đầy hoặc permission denied | Chính sách lỗi của SUT | Hành vi adapter trên môi trường hạn chế |
| Ghi bị dở dang khi crash | Không được chứng minh bởi `Files.writeString` mock | Atomic replace, fsync và durability |
| Ghi đồng thời cùng tên tệp | Fake tuần tự không đủ | Locking/unique naming/atomic semantics |
| Cấu hình sai theo deployment | Nhánh fallback của SUT | Test profile, env, secret và wiring thật |
| Mất dữ liệu khi dùng fake | Fake chỉ lưu trong memory | Persistence thật và backup/recovery |

Một ví dụ về **nguy cơ path traversal**: nếu bỏ validation `reportId`, chuỗi như `"../another-file"` có thể khiến `resolve` đi ra ngoài thư mục gốc sau `normalize`. Việc gọi `normalize()` **không tự ngăn** đường dẫn đó. Validation chỉ định danh dạng báo cáo hợp lệ; với đầu vào/file path không đáng tin, cần thêm chiến lược giới hạn root và xử lý symlink/TOCTOU theo mô hình đe dọa của hệ thống.

Nếu cấu hình thư mục đầu ra đến từ nguồn không đáng tin, việc `reportId` hợp lệ cũng chưa bảo đảm đích ghi được phép. Không nên dùng test Mockito làm bằng chứng đã áp dụng đúng file permission, sandboxing hoặc chính sách an toàn của container production.

## 14. Các lỗi thường gặp khi dùng Mockito ở ranh giới bên ngoài

| Hiện tượng | Nguyên nhân có thể | Cách giải quyết |
|---|---|---|
| Unit test chỉ PASS trên laptop | SUT đọc `System.getenv` thật hoặc dùng path cố định | Inject `SettingsSource` và mock/fake cấu hình |
| Test FAIL do không có quyền ghi | Test logic phải tạo tệp thật ở đường dẫn cố định | Mock `TextStore` trong unit test; dùng `@TempDir` cho adapter |
| Mock trả `null` bất ngờ ở `Optional` | Stub chưa đúng hoặc giả định default của framework | Stub `Optional.empty()`/`Optional.of(...)` rõ ràng |
| `UnnecessaryStubbingException` | Stub cả env và property dù env đã hợp lệ | Chỉ stub nguồn cần dùng theo từng test |
| `InvalidUseOfMatchersException` | Trộn `capture()` hoặc `any()` với literal trong cùng verify | Dùng `eq(...)` cho những đối số còn lại |
| `verify(files).writeUtf8(...)` PASS nhưng file không tồn tại | `files` là mock, không thực thi I/O | Test adapter `NioTextStore` riêng bằng `@TempDir` |
| Test đụng trạng thái config từ test trước | Có `System.setProperty` mà không cleanup | Ưu tiên injection; trường hợp bắt buộc cần cleanup và isolation |
| Test PASS với tên tệp `../secret` | Thiếu validation ID hoặc matcher quá rộng | Test path traversal, assert đường dẫn đã chọn và không có ghi |
| Fake và adapter khác nhau khi ghi đè | Fake không mô phỏng hợp đồng `TextStore` đã xác định | Kiểm tra chung quy tắc, giữ fake tối giản và rõ ràng |

## 15. Bài tập phát hiện test yếu bằng mutation

Bạn có thể thử thay đổi tạm mã `ReportService`, sau đó chạy các test phù hợp và **khôi phục code đúng**:

**Mutation A — đảo thứ tự ưu tiên cấu hình:**

```diff
- Optional<String> envDir = settings.environment("REPORT_OUTPUT_DIR")
-     .filter(value -> !value.isBlank());
+ Optional<String> envDir = settings.property("report.output.dir")
+     .filter(value -> !value.isBlank());
```

Test `prefersEnvironmentDirectoryWithoutReadingProperty` phải phát hiện vì nguồn cấu hình bị dùng sai hoặc không còn chọn đúng đường dẫn.

**Mutation B — quên validate tên tệp:**

```diff
- if (reportId == null || !reportId.matches("[A-Za-z0-9_-]+")) {
-     throw new IllegalArgumentException("Invalid report ID");
- }
```

Test `rejectsPathTraversalStyleReportId` phải FAIL vì không còn từ chối `"../secret"` trước khi gọi dependency.

**Mutation C — bỏ hành động ghi:**

```diff
- files.writeUtf8(destination, content);
  return destination;
```

Test verify ở mục 6 hoặc test fake ở mục 10 phải FAIL. Điều này chứng minh test bảo vệ **hợp đồng ghi dữ liệu**, thay vì chỉ kiểm tra phương thức trả một `Path` đúng.

## 16. Checklist trước khi hoàn thành unit test

1. **Xác định ranh giới:** đâu là quyết định nghiệp vụ, đâu là thao tác tệp/JVM/global state?
2. **Chọn interface nhỏ:** `SettingsSource` và `TextStore` chỉ chứa các thao tác mà SUT thật sự cần.
3. **Tạo SUT thật:** đừng mock `ReportService` khi đang muốn kiểm tra logic chọn thư mục và đặt tên.
4. **Dùng mock cho kết quả và tương tác:** stub đúng `Optional`, verify path/content tại port.
5. **Dùng fake khi cần chuỗi có trạng thái:** ghi rồi đọc, ghi đè, đếm tệp.
6. **Kiểm tra ngoại lệ và negative path:** thiếu cấu hình, ID không hợp lệ, I/O lỗi thì không được báo thành công.
7. **Không sửa env/property global một cách tùy tiện** để làm unit test chạy được.
8. **Test adapter riêng với `@TempDir`** để kiểm chứng I/O thật trong một thư mục cô lập.
9. **Không suy diễn quá mức:** mock không chứng minh permission, symlink safety, atomicity, crash recovery hoặc cấu hình CI/production.
10. **Chỉ verify những gì thuộc hợp đồng** để test vẫn bền vững khi refactor nội bộ.

## 17. Tự kiểm tra kiến thức

**Câu 1.** Nếu `ReportService` gọi trực tiếp `System.getenv("REPORT_OUTPUT_DIR")`, vì sao test có thể PASS ở máy này nhưng FAIL ở máy khác?

**Đáp án:** Vì biến môi trường là trạng thái của tiến trình/hệ điều hành. Test phụ thuộc cấu hình ngoài thay vì đầu vào do test kiểm soát. Dùng một `SettingsSource` được inject để thử logic lựa chọn giá trị.

**Câu 2.** `verify(files).writeUtf8(path, "data")` PASS khi `files` là Mockito mock chứng minh điều gì?

**Đáp án:** SUT đã gọi mock với path/nội dung khớp. Không chứng minh tệp tồn tại hoặc I/O ghi thành công trên ổ đĩa.

**Câu 3.** Nên dùng công cụ gì để kiểm tra `NioTextStore` thật tạo thư mục và ghi nội dung UTF-8?

**Đáp án:** JUnit 5 `@TempDir` kết hợp `NioTextStore` thật; assert nội dung bằng `Files.readString` hoặc `store.readUtf8`.

**Câu 4.** Vì sao không nên đặt cả stub env và property trong `@BeforeEach` nếu test nào cũng có env hợp lệ?

**Đáp án:** Vì nhánh dự phòng có thể không được dùng; `STRICT_STUBS` có thể báo `UnnecessaryStubbingException`. Stub đúng dữ liệu cần trong từng test.

**Câu 5.** Test cần kiểm tra nhiều lần xuất báo cáo cùng ID ghi đè nội dung và vẫn chỉ còn một tệp. Nên dùng test double nào?

**Đáp án:** `InMemoryTextStore` có trạng thái phù hợp để quan sát dữ liệu giữa các lần gọi. Sau đó vẫn nên kiểm tra adapter thật riêng nếu quy tắc ghi đè là hợp đồng I/O quan trọng.

**Câu 6.** `Path.normalize()` có tự bảo vệ khỏi mọi path traversal và symbolic link attack không?

**Đáp án:** Không. Nó chỉ chuẩn hóa thành phần path theo cú pháp; không xác minh quyền, đích symlink, canonical path hoặc thư mục gốc đáng tin.

**Câu 7.** Vì sao `try/finally` khôi phục system property vẫn chưa đủ để bảo đảm các test chạy song song độc lập?

**Đáp án:** Trong khoảng thời gian property bị đổi, các thread test khác vẫn có thể đọc giá trị tạm thời. Ưu tiên giả lập cấu hình qua dependency hoặc cô lập việc kiểm thử JVM global state.

### Ghi nhớ

- Đóng gói **hệ thống tệp, biến môi trường và system properties** bằng port/adapter nhỏ để unit test không phụ thuộc máy chạy.
- `ReportService` là **SUT thật**; `SettingsSource` và `TextStore` là các ranh giới có thể dùng mock hoặc fake.
- Mockito giúp kiểm tra **đối số và lời gọi** bằng `when`, `verify`, `ArgumentCaptor`; nó không tự ghi tệp thật.
- **Fake có trạng thái** hữu ích cho luồng ghi–đọc/ghi đè; **`@TempDir`** dùng để kiểm tra adapter NIO thật.
- Tránh sửa `System.getenv`/`System.setProperty` global trong unit test; ưu tiên cấu hình được inject tường minh.
- Unit test không thay thế kiểm thử quyền truy cập, symlink, atomicity, crash recovery hoặc cấu hình deployment thực.
- Kiểm chứng **đầu ra và side effect thuộc hợp đồng**, không ràng buộc test vào mọi lời gọi nội bộ của hệ thống.
