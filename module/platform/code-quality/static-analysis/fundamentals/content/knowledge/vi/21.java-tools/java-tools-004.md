# SpotBugs và tìm mẫu lỗi trên bytecode

## Mục tiêu học tập

**SpotBugs** là công cụ phân tích tĩnh cho Java, tập trung tìm các mẫu lỗi (*bug patterns*) trong **bytecode đã biên dịch**. Công cụ đọc class file, phân tích cấu trúc và một số đặc tính luồng thực thi, rồi áp dụng detector để phát hiện nguy cơ như null dereference, rò rỉ tài nguyên, sử dụng API sai, lộ trạng thái nội bộ và một số vấn đề bảo mật hoặc đa luồng.

Bài học thuộc chương **Công cụ Java** của module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Nội dung giải thích cách SpotBugs làm việc, cách đọc bug pattern và báo cáo, cách tích hợp vào Maven/Gradle, cách đánh giá false positive/false negative và quản lý suppression trong IDE, build, CI.

Sau bài học, bạn có thể:

1. Giải thích vì sao SpotBugs phân tích **class file và bytecode**, đồng thời phân biệt analysis target với classpath phụ thuộc.
2. Đọc bug pattern ID, priority, category, class, method và source location trong một finding.
3. Hiểu các nhóm detector thường gặp và giới hạn của việc dò mẫu lỗi.
4. Phân tích ví dụ Java về nullness, resource lifecycle, representation exposure và sử dụng API sai.
5. Thiết lập một lượt quét SpotBugs trong Maven hoặc Gradle, xuất báo cáo và đưa quality gate vào CI.
6. Kiểm tra cảnh báo theo đường dữ liệu, hợp đồng và bằng chứng; tránh suppress chỉ để làm báo cáo sạch.

## 1. SpotBugs là gì?

SpotBugs là công cụ mã nguồn mở kế thừa ý tưởng và hệ sinh thái của **FindBugs**. Thay vì chỉ kiểm tra cú pháp hay quy tắc định dạng, nó phân tích **bytecode Java** để tìm những cấu trúc có khả năng vi phạm thuộc tính correctness, resource management, security hoặc concurrency.

Điều này tạo ra một số đặc điểm:

- Có thể phân tích class file mà không cần toàn bộ source code gốc, miễn là có artifact và các kiểu/phụ thuộc cần thiết.
- Nhìn thấy instruction mà compiler tạo ra, bao gồm boxing/unboxing, lời gọi method, nhánh và một số cấu trúc cleanup.
- Có thể phát hiện lỗi ở các đường dữ liệu/luồng điều khiển mà compiler không coi là lỗi cú pháp hay kiểu.
- Kết quả phụ thuộc phiên bản SpotBugs, detector, bytecode, classpath, cấu hình và phạm vi target.

**SpotBugs không chạy ứng dụng để chờ lỗi xảy ra.** Nó suy luận từ cấu trúc chương trình và các mô hình mà công cụ hỗ trợ. Một finding là bằng chứng cần điều tra, không phải chứng nhận rằng exception đã xảy ra trong production.

### 1.1. SpotBugs khác gì compiler và các công cụ Java khác?

| Công cụ/nhóm công cụ | Đầu vào trọng tâm | Mục tiêu điển hình |
| --- | --- | --- |
| **javac** | Source Java và các symbol cần biên dịch | Kiểm tra cú pháp, kiểu, definite assignment và tạo bytecode |
| **SpotBugs** | Bytecode class file và thông tin classpath | Phát hiện bug pattern, lỗi API, một số vấn đề bảo mật và concurrency |
| **Checkstyle** | Source Java | Quy ước định dạng, naming, cấu trúc và style |
| **PMD** | Source/AST theo cấu hình | Mẫu code đáng ngờ, độ phức tạp, design và quy tắc chất lượng |
| **Error Prone** | Quá trình biên dịch Java | Các kiểm tra gắn với compiler và ngữ nghĩa source |
| **Công cụ kiểm tra nullness** | Source, type annotations hoặc bytecode tùy công cụ | Hợp đồng null/non-null và luồng dữ liệu |

Các công cụ này **bổ sung cho nhau**. SpotBugs không thay compiler, test, kiểm tra kiến trúc hay một hệ thống SAST bao phủ mọi nguồn dữ liệu và sink.

## 2. Từ source Java đến bytecode mà SpotBugs phân tích

Pipeline điển hình:

```mermaid
flowchart TD
    S["Source .java"] --> C["javac / build compiler"]
    C --> B["Bytecode .class"]
    B --> A["SpotBugs: nạp analysis targets"]
    CP["Classpath phụ thuộc / JDK types"] --> A
    A --> D["Detector + dataflow / control-flow analysis"]
    D --> F["Bug instances"]
    F --> R["HTML / XML report"]
    R --> Q["Review, triage, CI quality gate"]
```

SpotBugs sử dụng thư viện xử lý bytecode **Apache BCEL** trong quá trình đọc và phân tích class file. Tùy detector, công cụ có thể xét opcode, call site, control-flow graph, dữ liệu trên stack/local, quan hệ giữa method hoặc quy tắc đặc thù của API.

### 2.1. Ví dụ source và bytecode

```java
public final class DivisionExample {
    private DivisionExample() {}

    public static int divide(int numerator, Integer denominator) {
        return numerator / denominator;
    }
}
```

Ở source, người đọc thấy phép chia dùng `Integer denominator`. Compiler phải **auto-unbox** `Integer` thành `int` trước khi thực hiện phép chia. Có hai điều kiện nguy hiểm:

1. Nếu `denominator == null`, auto-unboxing có thể ném `NullPointerException`.
2. Nếu `denominator == 0`, phép chia nguyên có thể ném `ArithmeticException`.

Ở mức bytecode, compiler sinh lệnh tương đương với lời gọi lấy giá trị nguyên từ wrapper và phép chia nguyên. SpotBugs có thể xem những instruction này thay vì chỉ tìm ký tự / trong source.

**Không cần nhớ tên opcode để đọc finding.** Điều cần hiểu là một thao tác nhìn đơn giản ở source có thể chứa nhiều bước runtime và mỗi bước có tiền điều kiện riêng.

### 2.2. Vì sao cần classpath?

Classpath giúp công cụ phân giải kiểu, method, interface, hierarchy và một phần thông tin phụ thuộc. Ví dụ class của ứng dụng gọi:

```java
String value = externalParser.read(input);
```

Để hiểu lời gọi, analyzer cần biết `externalParser` có kiểu gì và method được khai báo ra sao. Tuy nhiên:

- Class trên classpath **không mặc nhiên** là analysis target.
- Một dependency có thể chỉ cung cấp thông tin để resolve lời gọi.
- Phân tích sâu vào implementation thư viện phụ thuộc khả năng, cấu hình và artifact có sẵn.
- Reflection, native method, dynamic plugin và code được nạp sau lúc khởi động có thể không được mô hình hóa đầy đủ.

Vì vậy, khi SpotBugs báo 0 finding, phải xác minh **class nào được quét**, **classpath nào được dùng** và **run có hoàn tất** hay không.

### 2.3. Source line và debug metadata

SpotBugs phân tích bytecode, nhưng báo cáo thường cố ánh xạ finding về tên class, method và dòng source. Việc ánh xạ có thể dựa trên thông tin debug trong class file, chẳng hạn line number table.

Nếu artifact được biên dịch mà thiếu thông tin dòng nguồn:

- Finding vẫn có thể được xác định ở class/method hoặc bytecode location.
- Source line có thể thiếu hoặc kém chính xác.
- Báo cáo có thể trỏ tới vị trí gần đúng thay vì dòng Java người review mong đợi.

Khi điều tra một finding, hãy xác nhận báo cáo và source thuộc **cùng revision/artifact**, không đối chiếu một file source mới với JAR cũ.

## 3. SpotBugs phát hiện bug pattern như thế nào?

Một **bug pattern** mô tả một cấu trúc chương trình có nguy cơ vi phạm một thuộc tính. Detector tìm pattern đó trên bytecode, đôi khi kết hợp luồng điều khiển, luồng dữ liệu và thông tin liên phương thức.

Ví dụ:

- Giá trị có thể null được dùng như object.
- Một stream được mở nhưng không đóng trên đường thoát.
- Một tham chiếu nội bộ bị trả trực tiếp ra bên ngoài.
- Kết quả của method tạo object mới bị bỏ qua.
- Chuỗi SQL không hằng được truyền tới API thực thi truy vấn.

Một detector không nhất thiết giải mọi path condition như một symbolic executor tổng quát. Có detector chủ yếu nhận dạng instruction/call pattern; có detector cần dataflow hoặc call graph. **Mức độ suy luận khác nhau giữa các bug pattern.**

### 3.1. Vòng đời khái niệm của một finding

```text
Bytecode target
    ↓
Nhận diện class, method và instruction
    ↓
Detector tìm cấu trúc đáng chú ý
    ↓
Phân tích dữ liệu/luồng điều khiển cần thiết
    ↓
Tạo BugInstance nếu điều kiện của pattern được thỏa
    ↓
Gắn type, priority, class/method/location
    ↓
Áp dụng suppression/filter và tạo report theo cấu hình
```

Đây là mô hình khái niệm; các detector cụ thể không nhất thiết đi qua đúng một pipeline nội bộ. Điều quan trọng với người dùng là **một finding luôn gắn với bug pattern và bằng chứng ở phạm vi mà detector hỗ trợ**.

## 4. Đọc một finding SpotBugs

Một báo cáo thường cho biết một số trường:

| Trường | Cách hiểu |
| --- | --- |
| **Bug type / pattern ID** | Định danh bug pattern, ví dụ `NP_NULL_ON_SOME_PATH` |
| **Short/long message** | Mô tả ngắn và giải thích chi tiết của detector |
| **Priority** | Mức ưu tiên theo phân loại của SpotBugs |
| **Category** | Nhóm vấn đề như correctness, bad practice, performance, security hoặc concurrency |
| **Class** | Class chứa vị trí bị báo |
| **Method** | Method hoặc constructor liên quan |
| **Source line** | Dòng source được ánh xạ từ bytecode, nếu metadata cho phép |
| **Field/call site** | Field hoặc method call liên quan, tùy pattern |

### 4.1. Pattern ID quan trọng hơn việc chỉ đọc tên cảnh báo

Một số bug pattern ID thường gặp trong tài liệu và báo cáo SpotBugs:

| Pattern ID | Chủ đề thường được kiểm tra | Điều cần xác minh |
| --- | --- | --- |
| `NP_NULL_ON_SOME_PATH` | Có đường có thể dereference null | Nhánh nào làm tham chiếu null tới sink? |
| `EI_EXPOSE_REP` | Method có thể để lộ representation nội bộ | Caller có thể thay đổi trạng thái nội bộ qua reference trả về không? |
| `EI_EXPOSE_REP2` | Constructor/method có thể lưu reference mutable do caller cung cấp | Caller còn giữ alias và có thể sửa object sau đó không? |
| `DLS_DEAD_LOCAL_STORE` | Gán giá trị cho local nhưng giá trị bị ghi đè/bỏ trước khi dùng | Có phải code thừa hay biểu hiện của logic sai? |
| `DM_DEFAULT_ENCODING` | Dùng charset mặc định ở thao tác chuỗi/byte | Hợp đồng dữ liệu có yêu cầu encoding xác định không? |
| `RV_RETURN_VALUE_IGNORED` | Bỏ qua kết quả của method mà kết quả có thể quan trọng | API có trả object mới hoặc kết quả cần dùng không? |
| `OS_OPEN_STREAM` | Mở stream nhưng không được đóng theo pattern detector nhận diện | Ownership và mọi đường thoát đã được xử lý chưa? |
| `SQL_NONCONSTANT_STRING_PASSED_TO_EXECUTE` | Chuỗi SQL không hằng được truyền vào API execute | Dữ liệu không tin cậy có thể ảnh hưởng cú pháp truy vấn không? |

Danh sách trên chỉ là **mẫu đại diện**, không phải toàn bộ detector. Tên pattern, mô tả, khả năng phát hiện và mức ưu tiên có thể thay đổi theo phiên bản; hãy đối chiếu tài liệu của phiên bản SpotBugs đang chạy.

### 4.2. Priority không phải bằng chứng lỗi chắc chắn

SpotBugs phân loại priority để hỗ trợ ưu tiên review. Priority cao không có nghĩa chắc chắn đã xảy ra exploit; priority thấp cũng không chứng minh vấn đề vô hại.

Khi đọc một finding, nên tách:

- **Khả năng có đường vi phạm:** detector có thể chỉ ra đường khả thi hay chỉ một cấu trúc đáng ngờ?
- **Tác động:** nếu xảy ra thì hậu quả về correctness, dữ liệu, bảo mật hoặc availability là gì?
- **Khả năng khai thác/điều kiện:** attacker có kiểm soát input hay cần điều kiện hiếm?
- **Mức ưu tiên của tool:** công cụ dùng quy tắc nào để xếp hạng?

Không thay triage bằng cách sort priority rồi tự động suppress tất cả finding thấp.

## 5. Ví dụ bug pattern: null dereference

```java
public final class NullPathExample {
    private NullPathExample() {}

    public static int length(String value) {
        return value.length();
    }
}
```

Nếu caller truyền null:

```java
NullPathExample.length(null); // NullPointerException
```

Một detector nullness có thể nhận diện tham chiếu có đường null tới lời gọi `length()`. Pattern ID có thể liên quan `NP_NULL_ON_SOME_PATH`, tùy đúng cấu trúc và phiên bản.

### 5.1. Bản sửa có hợp đồng rõ ràng

```java
import java.util.Objects;

public final class NullPathSafe {
    private NullPathSafe() {}

    public static int length(String value) {
        Objects.requireNonNull(value, "value");
        return value.length();
    }
}
```

Bản sửa từ chối đầu vào null ngay tại biên API với thông điệp rõ hơn. Nó **vẫn có thể ném NPE có chủ đích** khi caller vi phạm tiền điều kiện; điều thay đổi là lỗi được phát hiện tại điểm kiểm tra thay vì dereference bất ngờ ở cuối phương thức.

Nếu hợp đồng cho phép giá trị vắng mặt, cần chọn cách xử lý khác, chẳng hạn trả kết quả thể hiện absence hoặc nhánh dự phòng. Không dùng `requireNonNull` như một cách né tránh việc xác định hợp đồng nghiệp vụ.

### 5.2. Đọc trace và điều kiện đường đi

```text
Input: value
Sink: value.length()
Safety requirement: value != null

Nếu value == null:
    đường gọi length() vẫn khả thi
    -> NullPointerException

Sau Objects.requireNonNull(value):
    đường normal tiếp tục chỉ khi value != null
    -> dereference ở dòng tiếp theo được bảo vệ
```

Đừng kết luận một warning là false positive chỉ vì caller hiện tại luôn truyền chuỗi khác null. Hãy kiểm tra **mọi entry point trong phạm vi**, hoặc chứng minh tiền điều kiện của method được bảo đảm.

## 6. Ví dụ bug pattern: representation exposure

Một class có thể vô tình để caller thay đổi trạng thái nội bộ thông qua một collection hoặc array mutable.

### 6.1. Ví dụ có nguy cơ

```java
import java.util.List;

public final class ExposedNames {
    private final List<String> names;

    public ExposedNames(List<String> names) {
        this.names = names;
    }

    public List<String> names() {
        return names;
    }
}
```

Có hai đường alias:

1. Caller giữ list truyền vào constructor và sửa nó sau khi tạo object.
2. Caller lấy list từ `names()` rồi gọi `clear()`, `add()` hoặc thao tác khác.

Vì vậy, trạng thái quan sát được của `ExposedNames` có thể thay đổi ngoài các method mà class kiểm soát. Đây là mẫu liên quan representation exposure; pattern ID thường gặp gồm `EI_EXPOSE_REP2` cho reference đi vào và `EI_EXPOSE_REP` cho reference đi ra.

### 6.2. Ví dụ phòng vệ bằng defensive copy

```java
import java.util.List;
import java.util.Objects;

public final class SafeNames {
    private final List<String> names;

    public SafeNames(List<String> names) {
        this.names = List.copyOf(Objects.requireNonNull(names));
    }

    public List<String> names() {
        return names;
    }
}
```

Trong ví dụ này, phần tử là `String` (immutable), và `List.copyOf` tạo một list không cho sửa qua API list. Caller không thể dùng list đầu vào hoặc list trả về để sửa cấu trúc nội bộ của `SafeNames`.

**List.copyOf không sao chép sâu mọi phần tử.** Nếu phần tử là object mutable, caller vẫn có thể sửa trạng thái phần tử qua alias. Khi cần bất biến sâu, phải sao chép hoặc chuyển đổi cả phần tử theo hợp đồng phù hợp.

### 6.3. Một false positive có thể xảy ra khi nào?

Giả sử code trả:

```java
public List<String> names() {
    return List.copyOf(names);
}
```

Nếu detector không nhận diện được semantics của API copy trong một cấu hình/version cụ thể, nó có thể báo rằng representation bị lộ. Khi triage:

- Xác minh đúng method được báo và đúng pattern ID.
- Kiểm tra phiên bản JDK và bytecode thực tế.
- Xem `List.copyOf` có thật sự tạo snapshot không sửa được trong trường hợp dữ liệu đang dùng không.
- Kiểm tra phần tử có mutable hay không.
- Nếu cần, tạo một test chứng minh caller không thể thay đổi cấu trúc list trả về; test không thay thế việc xem alias của phần tử.

Đây mới là cơ sở đánh giá false positive. Chỉ nói “list là unmodifiable” mà không xét phần tử mutable có thể là kết luận thiếu.

## 7. Ví dụ bug pattern: stream không được đóng

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class StreamLeakExample {
    private StreamLeakExample() {}

    public static String firstLine(Path path) throws IOException {
        BufferedReader reader = Files.newBufferedReader(path);
        return reader.readLine();
    }
}
```

Reader được mở nhưng method thoát mà không đóng. Đường `readLine()` ném exception cũng không có cleanup. Một detector resource pattern có thể báo finding thuộc nhóm `OS_OPEN_STREAM`, tùy API và phiên bản.

### 7.1. Sửa bằng try-with-resources

```java
public static String firstLineSafe(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

Java gọi `close()` khi rời khối try sau khi resource được tạo thành công, kể cả khi thân khối return hoặc ném exception. Khi phân tích bytecode, compiler đã biểu diễn cleanup theo logic tương ứng; detector có thể dựa vào các lời gọi và control-flow đã sinh.

### 7.2. Điều kiện áp dụng và ownership

Không phải mọi method nhận `InputStream` hoặc `Reader` đều phải tự đóng:

```java
static String readBorrowed(BufferedReader reader) throws IOException {
    return reader.readLine();
}
```

Nếu hợp đồng nói method **mượn** resource từ caller, caller vẫn sở hữu và chịu trách nhiệm đóng. Việc callee tự đóng có thể phá hợp đồng. Ngược lại, nếu method tạo resource mới và giữ ownership, nó phải đóng hoặc chuyển giao quyền sở hữu theo hợp đồng rõ ràng.

Khi xem finding, đừng chỉ tìm chữ `close()`. Hãy xác định:

- Ai mở resource?
- Ai sở hữu resource tại từng thời điểm?
- Có chuyển giao cho caller không?
- Đường bình thường và ngoại lệ có cleanup không?
- Detector có nhận diện helper/wrapper thực hiện close không?

## 8. Ví dụ bảo mật: chuỗi SQL không hằng

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

static void unsafeQuery(Connection connection, String owner)
        throws SQLException {
    String sql =
            "SELECT id FROM accounts WHERE owner = '" + owner + "'";
    try (Statement statement = connection.createStatement();
         ResultSet result = statement.executeQuery(sql)) {
        while (result.next()) {
            System.out.println(result.getLong("id"));
        }
    }
}
```

Nếu `owner` đến từ input không tin cậy, phép nối chuỗi có thể cho phép dữ liệu điều khiển cú pháp SQL. Pattern `SQL_NONCONSTANT_STRING_PASSED_TO_EXECUTE` liên quan việc truyền chuỗi SQL không hằng tới API thực thi; **finding không tự chứng minh attacker có thể khai thác**. Người review phải xác định nguồn dữ liệu, đường truyền, sink và cách xử lý.

### 8.1. Sửa bằng PreparedStatement

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void safeQuery(Connection connection, String owner)
        throws SQLException {
    String sql = "SELECT id FROM accounts WHERE owner = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, owner);
        try (ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                System.out.println(result.getLong("id"));
            }
        }
    }
}
```

Tham số `owner` được bind như **giá trị dữ liệu**, không ghép trực tiếp vào cú pháp. Đây là cách đúng cho trường hợp truy vấn có giá trị động.

Lưu ý:

- Placeholder `?` không thay thế tùy ý tên bảng, tên cột hay keyword SQL.
- Identifier động cần thiết kế allowlist và mapping rõ ràng.
- Dùng `PreparedStatement` nhưng vẫn nối input vào chuỗi SQL trước khi prepare thì vẫn có thể có injection.
- SpotBugs có các detector bảo mật cụ thể; nó không phải một hệ thống taint analysis tổng quát có thể chứng minh mọi source-to-sink flow trong mọi framework.

## 9. Nhóm detector và cách đặt câu hỏi khi review

| Nhóm | Ví dụ vấn đề | Câu hỏi của reviewer |
| --- | --- | --- |
| **Correctness** | Null dereference, giá trị trả về sai, điều kiện đáng ngờ | Có đường input/branch cụ thể dẫn tới hành vi sai không? |
| **Bad practice** | Bỏ kết quả quan trọng, xử lý exception quá rộng | API có hợp đồng nào đang bị bỏ qua? |
| **Resource lifecycle** | Stream/connection không được đóng | Ownership và mọi đường exit đã được xử lý chưa? |
| **Performance** | Tạo object không cần thiết, thao tác tốn kém | Có tác động đo được hoặc vòng lặp nóng không? |
| **Security** | SQL không hằng, dữ liệu không an toàn tới sink | Attacker có kiểm soát source và đạt tới sink không? |
| **Multithreaded correctness** | Chia sẻ trạng thái hoặc đồng bộ không phù hợp | Có truy cập xung đột, alias và happens-before nào? |
| **Representation exposure** | Lộ collection/array mutable | Caller có thể thay đổi trạng thái nội bộ không? |

Không phải mọi bug pattern đều có cùng độ sâu phân tích. Một số pattern được nhận diện từ cấu trúc bytecode khá cục bộ; pattern khác cần luồng dữ liệu hoặc thông tin liên phương thức. Khi đánh giá một detector, cần đọc tài liệu của **pattern ID cụ thể**, không suy từ mô tả chung của SpotBugs.

## 10. Chạy SpotBugs trong dự án Gradle

SpotBugs có plugin cho Gradle. Một cách khai báo thường gặp:

```kotlin
plugins {
    java
    id("com.github.spotbugs") version "<plugin-version>"
}
```

Sau khi plugin được cấu hình và project có source set Java, các task theo source set có thể được tạo. Với cấu hình phổ biến, lệnh chạy task main thường là:

```powershell
./gradlew spotbugsMain
```

Task cho test thường có tên tương ứng như `spotbugsTest`, nhưng **tên task, DSL và cách khai báo report phụ thuộc phiên bản plugin và cấu hình project**. Hãy kiểm tra `./gradlew tasks --all` để biết task thực sự tồn tại.

### 10.1. Xác minh task chạy đúng đầu vào

Trước khi tin report:

1. Build đã tạo class file mới nhất từ đúng source revision.
2. Task SpotBugs có target class directories của source set cần quét.
3. Auxiliary classpath đủ để resolve các dependency liên quan.
4. Rule/profile/filter không loại bỏ class hoặc bug pattern đang cần kiểm tra.
5. Task thực sự executed, hoặc kết quả cached/up-to-date được tạo từ input tương đương.
6. Report thuộc đúng lượt chạy, không phải file cũ còn lại.

`./gradlew spotbugsMain` thành công chỉ cho biết task kết thúc theo quy ước của plugin; để biết nó có fail build khi gặp issue hay không, cần kiểm tra cấu hình `ignoreFailures`, task check và quality gate đã cấu hình.

### 10.2. Tạo report HTML/XML

Plugin Gradle SpotBugs hỗ trợ cấu hình report, nhưng cú pháp có thể thay đổi theo phiên bản. Mục tiêu nên có:

- **HTML** cho người review đọc finding và điều hướng.
- **XML** cho CI, dashboard hoặc công cụ tổng hợp.
- Trạng thái run và log đủ để phân biệt report rỗng với task bị skip/incomplete.

Không tự thêm một đoạn DSL từ tài liệu plugin phiên bản khác vào project mà chưa xác minh API tương ứng.

## 11. Chạy SpotBugs trong Maven

SpotBugs có Maven plugin. Trong một project Maven, có thể dùng goal tạo report và goal kiểm tra:

```sh
mvn spotbugs:spotbugs
mvn spotbugs:check
```

Tên goal trên là cách gọi phổ biến của plugin; phiên bản, cấu hình execution và lifecycle binding quyết định thời điểm task được chạy. Với project thực tế, nên pin plugin version, khai báo cấu hình trong `pom.xml` và xác minh report được tạo từ đúng `target/classes`.

Một workflow khái niệm:

```mermaid
flowchart TD
    A["mvn compile"] --> B["Bytecode trong target/classes"]
    B --> C["spotbugs:spotbugs"]
    C --> D["SpotBugs report"]
    D --> E["spotbugs:check / CI policy"]
    E --> F{"Có issue vượt policy?"}
    F -- "Có" --> G["Review / sửa / ngoại lệ có căn cứ"]
    F -- "Không" --> H["Tiếp tục pipeline"]
```

Nếu goal check không fail như kỳ vọng, kiểm tra cấu hình plugin và ngưỡng policy. Một báo cáo có finding nhưng build pass có thể là **hành vi được cấu hình**, không nhất thiết task không chạy.

## 12. Tích hợp vào IDE, build và CI

### 12.1. IDE

SpotBugs có thể được dùng thông qua plugin IDE hoặc thông qua task build chạy từ IDE, tùy hệ sinh thái và phiên bản:

- Chạy trên class file đã biên dịch.
- Giúp developer xem class, method, pattern ID và source line.
- Có thể khác CI nếu JDK, classpath, profile, rule configuration hoặc artifact khác.

Nếu IDE không báo nhưng CI báo, hãy so sánh **đầu vào bytecode, plugin/analyzer version, rule set và suppression**, không chỉ so sánh source text.

### 12.2. Build local

Nên tạo một lệnh nhất quán cho nhóm:

```text
1. Compile source set cần kiểm tra.
2. Chạy SpotBugs trên class target.
3. Xuất HTML/XML report.
4. Đọc finding và xác minh scope.
5. Áp policy: fail, warn hoặc chấp nhận ngoại lệ đã review.
```

Không chạy SpotBugs trên bytecode cũ rồi dùng report đó để đánh giá commit mới. Khi dùng build cache, kiểm tra input/output và version để tránh tái sử dụng artifact không tương ứng.

### 12.3. CI

Một pipeline CI hữu ích:

```text
Checkout commit
    ↓
Setup JDK / toolchain
    ↓
Compile các module/source set
    ↓
Chạy SpotBugs trên class targets
    ↓
Lưu HTML/XML report
    ↓
Đánh giá raw findings + baseline + filters
    ↓
Quality gate và review ngoại lệ
```

Các nguyên tắc:

- Pin phiên bản plugin/analyzer và JDK để kết quả ổn định hơn.
- Quét các module và source set theo phạm vi chính sách.
- Lưu report ngay cả khi task fail, nếu plugin hỗ trợ.
- Phân biệt issue mới với baseline issue cũ.
- Không coi “0 findings” là bằng chứng an toàn nếu task skipped, class target thiếu hoặc rule bị tắt.
- Đặt ngưỡng fail theo policy và mức rủi ro, không chỉ dựa vào tổng số finding.

## 13. Đọc một finding từ báo cáo đến quyết định

Khi SpotBugs báo `EI_EXPOSE_REP`, có thể theo quy trình:

1. Mở bug pattern ID và đọc mô tả đúng phiên bản.
2. Xác định method trả về field nào, field có mutable không.
3. Lần theo alias: caller có thể giữ reference và thay đổi nội dung không?
4. Kiểm tra class có defensive copy, immutable wrapper hoặc ownership contract không.
5. Xác định phạm vi: class/method đã thực sự được quét và không bị exclude?
6. Nếu là false positive, ghi bằng chứng về semantics của copy/ownership và chỉ suppress đúng pattern tại phạm vi nhỏ nhất.
7. Nếu là true positive, sửa bằng defensive copy hoặc thiết kế API phù hợp và thêm test.

### 13.1. Checklist triage tổng quát

| Bước | Câu hỏi |
| --- | --- |
| **Identity** | Bug pattern ID và SpotBugs version nào? |
| **Location** | Class/method/source line có khớp artifact hiện tại? |
| **Path** | Đường thực thi nào tạo điều kiện lỗi? |
| **Contract** | Tiền điều kiện/hậu điều kiện hoặc ownership nào liên quan? |
| **Model** | Dependency, annotation, call graph hay external API có được mô hình hóa? |
| **Scope** | Class có là analysis target, rule có bật và run có hoàn tất? |
| **Evidence** | Có input tái hiện hoặc phản chứng cụ thể? |
| **Decision** | Sửa, bổ sung test/model, giữ ngoại lệ hay suppress? |

## 14. False positive và false negative khi dùng SpotBugs

### 14.1. False positive

Một false positive có thể xuất hiện khi:

- Detector không nhận diện một defensive copy hoặc helper đóng resource.
- Classpath thiếu thông tin cần để hiểu API hoặc implementation.
- Call graph có một implementation không thể được nạp trong cấu hình thực.
- Trạng thái bị gộp quá thô và mất quan hệ giữa các biến.
- Ownership/alias contract không được mô hình hóa.
- Code có hợp đồng hợp lệ nhưng detector chỉ nhận dạng mẫu cú pháp gần đúng.

Không nên kết luận false positive chỉ vì “unit test hiện tại pass”. Cần chứng minh điều kiện báo lỗi không thể xảy ra trong phạm vi đã nêu.

### 14.2. False negative

Một vấn đề có thể bị bỏ sót nếu:

- Class hoặc method không nằm trong analysis target.
- Rule bị tắt, suppression/filter che finding hoặc run chưa hoàn tất.
- Reflection, native code, dynamic loading hoặc plugin runtime không được mô hình hóa.
- Thư viện bên ngoài có side effect hoặc hành vi khác với summary mà analyzer tin.
- Bug pattern không bao phủ API/framework đang sử dụng.
- Một đường lỗi cần điều kiện cấu hình hoặc concurrency không nằm trong giả định của lần quét.

**Không có finding không có nghĩa không có lỗi.** Kết luận phải gắn với target, detector, version, classpath và giả định cụ thể.

### 14.3. Unknown không phải false positive

Nếu thiếu dependency, class file hoặc thông tin runtime, có thể không đủ cơ sở kết luận. Đừng ép mọi finding vào hai nhãn “đúng” hoặc “sai”. Hãy giữ trạng thái **chưa xác minh**, bổ sung bằng chứng hoặc giới hạn rõ tuyên bố.

## 15. Suppression trong SpotBugs

SpotBugs hỗ trợ annotation suppression riêng trong hệ sinh thái của nó, thường dùng `@SuppressFBWarnings`. Ví dụ:

```java
import edu.umd.cs.findbugs.annotations.SuppressFBWarnings;

public final class LegacyAdapter {
    private LegacyAdapter() {}

    @SuppressFBWarnings(
            value = "EI_EXPOSE_REP",
            justification = "API trả về snapshot bất biến đã được kiểm chứng")
    public static java.util.List<String> snapshot(
            java.util.List<String> values) {
        return java.util.List.copyOf(values);
    }
}
```

Đây là ví dụ về cách viết annotation; trước khi dùng trong project cần thêm dependency annotation tương thích với phiên bản SpotBugs, import đúng package và kiểm tra detector thực sự nhận annotation ấy.

### 15.1. Suppression không phải bản sửa

Một suppression hợp lệ cần:

- Bug pattern ID chính xác.
- Phạm vi nhỏ nhất được tool hỗ trợ.
- Lý do có thể kiểm chứng, không chỉ “false positive”.
- Bằng chứng về đường đi, contract, defensive copy hoặc ownership.
- Người chịu trách nhiệm và thời điểm xem lại nếu là accepted risk.

Không suppress một pattern chỉ vì priority thấp. Sau refactor, phải kiểm tra annotation còn cần không và có đang che finding mới trong cùng class/method không.

### 15.2. Exclude filter

SpotBugs hỗ trợ filter để chọn hoặc loại finding theo class, bug pattern và các thuộc tính khác. Một ví dụ filter XML:

```xml
<FindBugsFilter>
    <Match>
        <Class name="com.example.legacy.LegacyAdapter"/>
        <Bug pattern="EI_EXPOSE_REP"/>
    </Match>
</FindBugsFilter>
```

Kiểm tra cú pháp và đường dẫn filter theo đúng phiên bản/plugin. Filter có thể loại finding khỏi báo cáo; nó **không chứng minh class không có vấn đề**, và không nhất thiết có nghĩa class bị loại khỏi mọi bước phân tích nội bộ.

## 16. Kiểm tra bằng test và positive control

Test runtime bổ sung cho phân tích tĩnh, nhưng không thay thế nó.

Ví dụ cho representation exposure:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class SafeNamesTest {
    @Test
    void inputMutationDoesNotChangeStoredList() {
        List<String> input = new ArrayList<>(List.of("An"));
        SafeNames names = new SafeNames(input);

        input.add("Binh");
        assertEquals(List.of("An"), names.names());
    }

    @Test
    void returnedListCannotBeModified() {
        SafeNames names = new SafeNames(List.of("An"));
        assertThrows(UnsupportedOperationException.class,
                () -> names.names().add("Binh"));
    }
}
```

Test xác nhận caller không sửa được cấu trúc list qua hai alias trong ví dụ. Nếu phần tử là object mutable, phải kiểm tra thêm defensive copy của phần tử.

### 16.1. Positive control cho pipeline

Trong fixture riêng, có thể tạo một đoạn code cố ý chứa pattern mà detector dự kiến nhận diện. Ví dụ null dereference:

```java
final class SpotBugsPositiveControl {
    static int unsafe(String value) {
        return value.length();
    }
}
```

Sau đó:

1. Đặt fixture trong source set được compile và quét.
2. Xác nhận class file mới là analysis target.
3. Bật đúng detector/pattern liên quan.
4. Chạy SpotBugs và kiểm tra raw report.
5. Xác nhận finding xuất hiện; nếu không, điều tra scope, classpath, rule và suppression.
6. Giữ fixture trong test tooling hoặc loại khỏi production artifact theo cấu trúc dự án.

Một positive control được phát hiện chỉ chứng minh pipeline nhận diện **mẫu cụ thể đó** trong cấu hình hiện tại; nó không chứng minh mọi bug pattern đều hoạt động hoặc mọi lỗi đều được tìm thấy.

## 17. Đưa SpotBugs vào chính sách chất lượng

Một chính sách hợp lý thường tiến hành theo giai đoạn:

1. **Khởi tạo baseline:** quét phạm vi hiện có, review finding quan trọng và ghi nhận nợ cũ.
2. **Chặn issue mới có rủi ro cao:** bắt đầu với pattern/priority mà nhóm đã hiểu và có quy trình xử lý.
3. **Mở rộng dần:** bổ sung source set, module và category; xem lại false positive.
4. **Quản lý suppression:** yêu cầu lý do, scope nhỏ và review trigger.
5. **Theo dõi chất lượng:** phân tích finding theo pattern/category, thời gian xử lý và issue quay lại.
6. **Nâng phiên bản có kiểm soát:** so sánh detector/rule changes và baseline trước khi áp dụng rộng.

### 17.1. Một ma trận quyết định CI

| Kết quả | Hành động gợi ý |
| --- | --- |
| Finding mới có đường lỗi rõ, tác động cao | Fail gate và yêu cầu sửa/review khẩn |
| Finding mới cần điều tra, chưa rõ đường | Ghi issue, review có thời hạn; không tự động suppress |
| Finding cũ trong baseline | Theo dõi nợ, tránh để issue mới nhập vào baseline mà không review |
| Suppression mới | Yêu cầu pattern ID, lý do và bằng chứng |
| Rule/task skipped hoặc incomplete | Không coi report là lượt quét đầy đủ |
| Không có finding và run hoàn tất | Kết luận chỉ trong phạm vi class/rule/version đã quét |

## 18. Những lỗi thường gặp khi triển khai SpotBugs

| Sai lầm | Hệ quả | Cách tránh |
| --- | --- | --- |
| Quét bytecode cũ | Finding không khớp source mới | Xác minh build artifact và revision |
| Nhầm classpath với target | Nghĩ dependency đã được quét | Kiểm tra class directories/JAR targets |
| Chỉ xem HTML report rỗng | Không biết task skip hoặc filter | Xem log, raw output và trạng thái task |
| Dùng `@SuppressWarnings` cho mọi bug pattern | Suppression không có hiệu lực với SpotBugs | Dùng cơ chế được đúng analyzer hỗ trợ |
| Exclude cả package vì vài false positive | Che issue mới trong package | Thu hẹp theo pattern/class/method |
| Đánh giá chỉ theo priority | Bỏ qua điều kiện khai thác và đường lỗi | Review path, contract và tác động |
| Cho rằng SpotBugs là SAST bao phủ mọi taint flow | Bỏ sót framework hoặc source/sink | Bổ sung công cụ và kiểm tra bảo mật chuyên biệt |
| Chỉ chạy main, bỏ test hoặc module khác | Scope không khớp chính sách | Chạy task cho các source set/module cần thiết |
| Nâng plugin nhưng giữ filter ID cũ | Filter không còn khớp rule mới | Kiểm tra pattern ID và report sau nâng cấp |

## 19. Quy trình review một finding SpotBugs

Khi nhận một finding trong IDE hoặc CI:

1. Ghi **pattern ID, priority, category, class, method và line**.
2. Xác minh report thuộc đúng commit, class file và phiên bản SpotBugs.
3. Đọc mô tả pattern chính thức của phiên bản đang dùng.
4. Xác định giá trị đầu vào và điều kiện nhánh có thể dẫn đến sink.
5. Kiểm tra API contract, ownership, alias, exception path và side effect.
6. Xem classpath và các implementation có thể được gọi.
7. Tìm witness runtime hoặc chứng minh đường cảnh báo không khả thi trong phạm vi.
8. Sửa code/hợp đồng nếu là lỗi thật; nếu không, cải thiện model hoặc suppression nhỏ có justification.
9. Chạy lại đúng task và xem raw report, không chỉ quality gate.
10. Thêm test hồi quy và ghi bằng chứng trong pull request.

### Mẫu ghi chú review

```text
Tool: SpotBugs <version>
Pattern ID:
Priority / category:
Module / class / method:
Source line / bytecode artifact:
Input and path conditions:
Sink / violated contract:
Dependencies and call targets:
Run status / scope:
Finding raw or suppressed:
Verdict: true positive / false positive / inconclusive
Action: code fix / model / suppression / accepted risk
Regression evidence:
```

## 20. Tự kiểm tra

**Câu 1.** SpotBugs phân tích chủ yếu source Java hay bytecode?

**Đáp án:** Bytecode trong class file. Source line có thể được ánh xạ từ metadata của class, nhưng core analysis không chỉ là tìm chuỗi trong source.

**Câu 2.** Vì sao class có trên classpath chưa chứng minh nó là analysis target?

**Đáp án:** Classpath có thể chỉ được dùng để resolve kiểu và lời gọi. Tập target là các class mà SpotBugs chủ động kiểm tra, phụ thuộc task/cấu hình.

**Câu 3.** `NP_NULL_ON_SOME_PATH` gợi ý loại vấn đề nào?

**Đáp án:** Có đường mà một tham chiếu có thể null được dùng tại thao tác đòi hỏi object khác null; cần kiểm tra path và điều kiện cụ thể.

**Câu 4.** `EI_EXPOSE_REP` và `EI_EXPOSE_REP2` thường liên quan điều gì?

**Đáp án:** Lộ representation nội bộ qua reference trả ra hoặc lưu reference mutable do caller cung cấp; cần xét alias và defensive copy.

**Câu 5.** Vì sao `List.copyOf` là biện pháp phù hợp trong ví dụ chứa `String`?

**Đáp án:** Nó tạo list không sửa được qua API list và phần tử `String` là immutable. Với phần tử mutable, nó không tự sao chép sâu.

**Câu 6.** Try-with-resources giúp xử lý đường nào?

**Đáp án:** Gọi `close()` khi thoát khối try sau khi resource tạo thành công, kể cả đường return và exception trong thân khối.

**Câu 7.** `PreparedStatement` có thể thay placeholder cho tên bảng động không?

**Đáp án:** Không. Placeholder bind giá trị dữ liệu; identifier/cấu trúc SQL động cần allowlist và cách thiết kế riêng.

**Câu 8.** `@SuppressWarnings("unchecked")` có mặc nhiên suppress bug pattern của SpotBugs không?

**Đáp án:** Không. Đây là warning key của compiler Java; SpotBugs có cơ chế annotation/filter riêng, ví dụ `@SuppressFBWarnings`, theo phiên bản.

**Câu 9.** Một report không có finding nhưng task bị skip chứng minh điều gì?

**Đáp án:** Không chứng minh class/rule đã được phân tích. Cần kiểm tra task state và scope.

**Câu 10.** Nếu một finding priority thấp, có thể suppress không cần review không?

**Đáp án:** Không. Cần xác minh đường lỗi, tác động, hợp đồng và chính sách; priority chỉ hỗ trợ ưu tiên.

**Câu 11.** Vì sao một false positive cần bằng chứng chứ không chỉ một unit test pass?

**Đáp án:** Unit test chỉ thử các đầu vào đã chọn. Cần chứng minh điều kiện cảnh báo không thể xảy ra trong phạm vi hoặc analyzer đã hiểu thiếu hợp đồng.

**Câu 12.** Positive control được SpotBugs phát hiện chứng minh được gì?

**Đáp án:** Pipeline nhận diện được mẫu cụ thể trong target, cấu hình và phiên bản đó; không chứng minh mọi detector đều đầy đủ.

## Ghi nhớ

- **SpotBugs phân tích bytecode Java** để phát hiện bug pattern; nó không chạy chương trình và không chứng minh mọi đường thực thi an toàn.
- **Pattern ID, priority, category và location** là điểm bắt đầu để đọc finding; phải kiểm tra path, contract, alias và điều kiện áp dụng.
- **Classpath không đồng nghĩa analysis target**; xác minh artifact, task, rule, report và trạng thái hoàn tất.
- **False positive cần phản chứng; false negative có thể đến từ scope, model hoặc giới hạn detector.** Unknown không phải kết luận an toàn.
- Trong **Maven, Gradle, IDE và CI**, pin toolchain, lưu report, quản lý baseline/suppression có lý do và chạy lại đúng phạm vi sau khi sửa.
