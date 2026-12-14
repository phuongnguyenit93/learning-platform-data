# Giới hạn của phân tích mã so với cấu hình, dependency và điều kiện triển khai

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **khả năng phân tích tĩnh mã nguồn/bytecode** với việc xác nhận **cấu hình runtime, thành phần phụ thuộc và môi trường triển khai** trong một hệ thống Java.
- Xác định **nguồn dữ liệu không tin cậy (source)**, bước biến đổi/kiểm tra, **điểm sử dụng nhạy cảm (sink)** và **ranh giới tin cậy (trust boundary)**; nêu giả định mà công cụ phải biết để kết luận.
- Giải thích vì sao cùng một đoạn mã có thể an toàn với một **cấu hình cụ thể** nhưng không an toàn với cấu hình khác, hoặc bị tác động bởi một **dependency/runtime artifact** khác bản dùng khi phân tích.
- Đánh giá các ví dụ về truy vấn SQL, định tuyến URL, tệp tin, header do proxy chuyển tiếp, quyền cơ sở dữ liệu và giải mã dữ liệu bên ngoài mà không nhầm một biện pháp bảo vệ thành giải pháp cho toàn hệ thống.
- Nhận diện false positive, false negative và kết luận chưa đủ chứng cứ khi analyzer thiếu **configuration model**, **library summary**, classpath, entry point hoặc quyền triển khai.
- Kết hợp **SAST**, **software composition analysis (SCA)**, kiểm tra **SBOM**, secret scanning, IaC/config scanning, kiểm thử tích hợp và giám sát runtime theo một phạm vi có thể kiểm chứng.
- Lập danh sách bằng chứng cần có trước khi ghi một cảnh báo bảo mật là lỗi thật hoặc đóng một finding là đã khắc phục trong IDE, build hay CI.

Đây là bài thuộc chương **Dữ liệu không tin cậy** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun đặt nền tảng về phân tích tĩnh mã nguồn/bytecode Java, CFG, luồng dữ liệu, diễn giải trừu tượng, các quy tắc phát hiện lỗi và nguy cơ bảo mật, đọc cảnh báo/false positive và tích hợp công cụ vào IDE, build, CI. Chủ đề ở đây tập trung vào **ranh giới của bằng chứng**: mã nguồn là một nguồn thông tin quan trọng, nhưng hành vi bảo mật của ứng dụng còn phụ thuộc vào **cái gì được nạp, cấu hình ra sao và chạy trong điều kiện nào**.

> **Nguyên tắc:** “Công cụ không tìm thấy đường dữ liệu nguy hiểm trong mã đã quét” **không đồng nghĩa** “hệ thống triển khai không có đường dữ liệu nguy hiểm”. Ngược lại, một đường nguy hiểm trong mã **cũng cần được đặt đúng ngữ cảnh triển khai** để đánh giá khả năng khai thác và mức ưu tiên.

## 1. Ba lớp sự thật cần tách rời

Khi xem một chương trình Java, nên phân biệt ba lớp:

| Lớp | Thành phần | Ví dụ bằng chứng |
|---|---|---|
| **Mã và phân tích tĩnh** | Câu lệnh Java, bytecode, call graph, ràng buộc nhánh, taint/alias, annotation và method summary | Có đường từ `request.getParameter("id")` tới chuỗi SQL không được bind |
| **Artifact và cấu hình chạy** | JAR được đóng gói/nạp, JDK, dependency và plugin, profile, feature flag, secret, cấu hình network/TLS, property | Một profile bật endpoint quản trị; driver runtime khác thư viện ở thời điểm biên dịch |
| **Điều kiện triển khai** | Reverse proxy, ingress, firewall, IAM, quyền database, mạng egress, DNS, user thực tế, dữ liệu hệ thống, lịch tác vụ | Container có thể kết nối tới mạng nội bộ; tài khoản database được cấp quyền quá rộng |

Ba lớp tác động qua lại:

```text
  Dữ liệu ngoài (HTTP, file, queue, event)
                 |
                 v
          Proxy / Gateway
       (TLS, header, routing)
                 |
                 v
        Ứng dụng Java runtime
       +--------------------+
       | bytecode/JDK/libs  |
       | config / secrets   |
       | validation / auth  |
       +--------------------+
                 |
                 v
       DB / filesystem / API
      (quyền và network policy)

  Static analyzer nhìn rõ một phần các cạnh;
  mỗi phần không thấy cần mô hình hoặc kiểm tra riêng.
```

Một kết luận đáng tin nên có dạng:

> “Với tập entry point `E`, classpath `C`, cấu hình `K` và giả định môi trường `M`, công cụ không tìm thấy luồng vi phạm rule `R` trong phạm vi đã phân tích.”

Phát biểu này **hẹp nhưng kiểm chứng được**; tốt hơn tuyên bố tuyệt đối “ứng dụng an toàn”.

## 2. Dữ liệu không tin cậy là gì? Source, sink và trust boundary

**Dữ liệu không tin cậy** là dữ liệu mà kẻ tấn công hoặc một nguồn ngoài hợp đồng tin cậy có thể tác động, trực tiếp hay gián tiếp. Nguồn dữ liệu không chỉ là ô nhập trên giao diện.

| Source tiềm năng | Ví dụ | Ghi chú |
|---|---|---|
| HTTP/API | Query parameter, header, path, JSON body | Header do client tự gửi thường không đáng tin nếu chưa có cơ chế bảo vệ ở gateway |
| Database hoặc cache | Bản ghi được tạo từ tương tác bên ngoài | Dữ liệu đã lưu không tự trở nên an toàn (*second-order flow*) |
| File, archive | Tên tệp, nội dung upload, metadata | Đường dẫn và cấu trúc archive có thể mang chuỗi ngoài dự kiến |
| Queue/event | Message từ hệ thống khác | Cần phân biệt publisher được xác thực và nội dung payload có được kiểm tra |
| Environment/config | Biến môi trường, command-line argument, mounted config | Có thể bị sửa trong quy trình vận hành hoặc deployment |
| Dependency/plugin | Phản hồi từ SDK, callback, lớp nạp động | Phải xét hợp đồng và nguồn dữ liệu của thư viện |

**Sink** là một thao tác mà dữ liệu đầu vào có thể gây rủi ro nếu không được xử lý theo đúng ngữ cảnh: truy vấn SQL, thực thi lệnh hệ điều hành, xây dựng URL kết nối nội bộ, ghi tệp, template/HTML output, deserialization, đưa vào log chứa thông tin nhạy cảm, hoặc thực hiện hành động phân quyền.

Một mô hình *taint analysis* có thể biểu diễn:

\[
Source \xrightarrow{\text{truyền/biến đổi}} Sink.
\]

Công cụ cần biết **phép biến đổi nào còn giữ tính không tin cậy**, phép nào là ràng buộc hợp lệ cho sink, và source/sink nào thực sự có thể được gọi.

Ví dụ `String.trim()` chỉ xóa khoảng trắng ở hai đầu, **không biến đầu vào thành chuỗi SQL an toàn**. Tương tự, `URLEncoder.encode` là công cụ mã hóa cho **thành phần của form/query** trong ngữ cảnh phù hợp, không phải bằng chứng một URL đích thuộc miền được phép.

### Tính không tin cậy phụ thuộc loại thuộc tính

Chuỗi `"admin"` có thể hoàn toàn phù hợp để hiển thị tên, nhưng không được dùng như một **bằng chứng đã xác thực quyền quản trị**. “Được escape cho HTML” cũng không đồng nghĩa “được phép làm đường dẫn tệp”. Một dữ liệu đã qua sanitizer cho **sink A** có thể vẫn nguy hiểm ở **sink B**.

## 3. Từ source đến sink: mã tĩnh biết được gì?

Xét ví dụ JDBC:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

final class UserLookup {
    static void unsafeFind(String rawId, Connection connection)
            throws SQLException {
        String sql = "SELECT name FROM users WHERE id = '" + rawId + "'";
        try (Statement statement = connection.createStatement();
             ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getString(1));
            }
        }
    }
}
```

Nếu `rawId` đến từ request HTTP chưa được tin cậy, phép nối chuỗi truyền dữ liệu vào cú pháp SQL. **SAST/taint analysis** có thể phát hiện đường này mà không cần biết mật khẩu database hoặc firewall, nếu có mô hình phù hợp cho source và JDBC sink.

Nhưng báo cáo phải phân biệt:

- **Kết luận ở mức mã:** có luồng không tin cậy đi vào việc xây dựng câu lệnh SQL động.
- **Kết luận ở mức triển khai:** database có được truy cập ở endpoint đó không, query có thực thi với tài khoản nào, cơ chế truy cập nào và mức tác động thực tế ra sao.

Các yếu tố triển khai **không làm phép nối chuỗi tự nhiên trở thành một phương pháp phòng ngừa SQL injection đúng**. Chúng ảnh hưởng **khả năng tiếp cận và mức độ tác động**, không thay thế việc tách cú pháp và dữ liệu.

### Sửa ở mức mã

```java
import java.sql.PreparedStatement;

static void safeFind(String rawId, Connection connection)
        throws SQLException {
    String sql = "SELECT name FROM users WHERE id = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, rawId);
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getString(1));
            }
        }
    }
}
```

Khi dùng đúng, **parameter binding** tách giá trị `rawId` khỏi cú pháp SQL cho vị trí tham số này. Tuy nhiên còn phải kiểm tra **quyền truy cập của người dùng đối với bản ghi được hỏi**, quyền của database principal và các truy vấn động khác như tên bảng/cột nếu có.

Đặc biệt, **PreparedStatement không giải quyết lỗi ủy quyền**: một câu truy vấn được bind an toàn vẫn có thể trả dữ liệu của người dùng khác nếu business logic không kiểm tra quyền.

## 4. Cấu hình runtime có thể thay đổi đường lỗi mà source không đổi

Giả sử một tính năng chỉ bật theo feature flag:

```java
final class ExportService {
    private final boolean allowRawName;

    ExportService(boolean allowRawName) {
        this.allowRawName = allowRawName;
    }

    String outputName(String requested) {
        if (allowRawName) {
            return requested;
        }
        return "report.txt";
    }
}
```

Giá trị `allowRawName` đến từ đâu? Có thể là config file, system property, environment variable, remote feature flag hoặc giá trị do dependency injection khởi tạo. Nếu chỉ quét thân `outputName`, công cụ biết có **hai nhánh khả dĩ** nhưng không biết nhánh nào được bật tại production.

Ta có thể mô hình:

\[
PC_{\mathrm{raw}}=(allowRawName=true).
\]

Nếu công cụ giả định mặc định `false` trong khi production bật `true`, nó có thể **bỏ sót đường cần kiểm tra**. Nếu công cụ coi cả hai nhánh khả thi, nó có thể phát cảnh báo dù môi trường được xem xét luôn giữ `false`; đây có thể là **false positive về tính khả đạt trong môi trường đó**, nhưng cảnh báo vẫn có thể hữu ích để ngăn một cấu hình tương lai nguy hiểm.

### Cấu hình là một chiều của tập đầu vào

Khi property phụ thuộc cấu hình `K` và đầu vào yêu cầu `I`, tập hành vi là:

\[
Runs(P, I, K, M),
\]

với `M` biểu diễn môi trường. Một kết luận “an toàn” không nêu `K` có thể đang ẩn giấu giả định rất mạnh: mọi cấu hình hợp lệ đều an toàn, hoặc chỉ một cấu hình đã cố định được kiểm chứng.

### Cẩn thận với mặc định

- Giá trị mặc định trong source có thể bị **override** bởi deployment manifest hoặc môi trường.
- Nhiều profile có thể dùng **thứ tự ưu tiên** cấu hình khác nhau tùy framework.
- Cấu hình nạp động có thể **đổi trong khi ứng dụng đang chạy**.
- Một biến không tồn tại có thể dẫn đến **fallback** khác với giá trị rỗng hoặc giá trị `false`.
- Một server trong cluster có thể nhận giá trị khác server khác.

Không thể suy tất cả các tình huống trên chỉ từ dòng `Boolean.parseBoolean(...)` ở mã đang mở.

## 5. Ví dụ có thể kiểm thử: đường dẫn tệp được tạo từ input và cấu hình

Xét một chức năng ghi báo cáo:

```java
import java.nio.file.Path;

final class ExportPath {
    private final Path exportRoot;

    ExportPath(Path exportRoot) {
        this.exportRoot = exportRoot;
    }

    Path candidate(String requestedName) {
        return exportRoot.resolve(requestedName).normalize();
    }
}
```

Nếu `requestedName` không tin cậy, `Path.resolve(...).normalize()` **không tự bảo đảm** đường kết quả nằm trong thư mục `exportRoot`. Một chuỗi chứa `..` có thể làm ứng viên nằm ngoài root về mặt đường dẫn.

Một bước kiểm tra **lexical containment** cho đường dẫn:

```java
import java.nio.file.Path;

final class CheckedExportPath {
    private final Path normalizedRoot;

    CheckedExportPath(Path root) {
        normalizedRoot = root.toAbsolutePath().normalize();
    }

    Path resolveLexically(String requestedName) {
        Path candidate = normalizedRoot.resolve(requestedName).normalize();
        if (!candidate.startsWith(normalizedRoot)) {
            throw new IllegalArgumentException("Outside export directory");
        }
        return candidate;
    }
}
```

`Path.startsWith(Path)` so sánh **các thành phần đường dẫn**, không chỉ so tiền tố ký tự. Tuy nhiên **đây chưa phải một giải pháp đầy đủ để xử lý tệp không tin cậy trên filesystem thực**:

- `normalize()` không giải quyết **symbolic link**.
- Một thành phần đường dẫn có thể được thay đổi giữa kiểm tra và thao tác ghi (**TOCTOU**).
- Quyền mount, volume container, quyền filesystem và current directory là thông tin triển khai.
- Hệ điều hành và filesystem có thể khác nhau về phân biệt chữ hoa/thường, separator và alias đường dẫn.
- Nếu đầu vào là archive entry, cần xử lý cả quy tắc giải nén, đường dẫn entry, liên kết và giới hạn tài nguyên.

Vì thế, bộ phân tích mã có thể chứng minh rằng **có kiểm tra lexical containment**, nhưng không nên kết luận “an toàn trước mọi symlink và race condition” chỉ dựa trên đoạn code đó. Thiết kế mạnh hơn có thể dùng thư mục an toàn không cho attacker thao tác, API thao tác file tương đối với directory handle nếu hệ thống hỗ trợ, chính sách filesystem và kiểm thử trên nền tảng triển khai.

### Một bộ kiểm thử đơn vị cho logic lexical

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;

class CheckedExportPathTest {
    @Test
    void acceptsSimpleRelativeFileName() {
        Path root = Path.of("exports");
        CheckedExportPath checked = new CheckedExportPath(root);
        Path result = checked.resolveLexically("report.txt");

        assertEquals(
            root.toAbsolutePath().normalize().resolve("report.txt"),
            result
        );
    }

    @Test
    void rejectsLexicalEscape() {
        CheckedExportPath checked =
            new CheckedExportPath(Path.of("exports"));
        assertThrows(
            IllegalArgumentException.class,
            () -> checked.resolveLexically("../outside.txt")
        );
    }
}
```

Hai test này xác nhận **hành vi lexical**, không kiểm chứng an toàn symlink, quyền filesystem hay race của tác vụ ghi thật. Chính cách **đặt tên test theo mức bảo đảm** giúp tránh nhầm một kiểm thử cục bộ với xác nhận an ninh toàn bộ triển khai.

## 6. Dependency: code đang quét có phải code sẽ chạy?

Một dự án Java có nhiều loại dependency:

- **Direct**: khai báo trực tiếp ở build configuration.
- **Transitive**: được kéo vào qua dependency khác.
- **Runtime-only**: chỉ cần khi ứng dụng chạy.
- **Test-only**: chỉ dùng trong kiểm thử.
- **Provided/container-managed**: được runtime hoặc application server cung cấp.
- **Plugin/optional/dynamic**: được chọn, tải hay kích hoạt trong những điều kiện riêng.
- **Shaded/relocated**: được đóng gói vào artifact dưới dạng khác so với tên JAR ban đầu.

SAST có thể biết cách mã của ứng dụng **gọi** thư viện. Nó **không tự động** xác minh tất cả phụ thuộc được nạp trong deployment, lịch sử lỗ hổng của từng bản phát hành hoặc việc một API thư viện nguy hiểm có **thật sự khả đạt** trong runtime.

### Một lời gọi với các phiên bản khác nhau

```java
final class TextAdapter {
    static String clean(String raw) {
        return ExternalSanitizer.clean(raw);
    }
}
```

Đây là **mã giả định** nhằm minh họa một API ngoài: `ExternalSanitizer` không thuộc JDK. Cùng lời gọi `clean` có thể thay đổi nghĩa theo phiên bản thư viện:

| Phiên bản/điều kiện | Mô hình công cụ | Nguy cơ |
|---|---|---|
| Bản được quét và bản runtime trùng khớp, summary chính xác | Biết phép xử lý của `clean` | Có thể phân tích luồng đúng theo giả định |
| Runtime nạp bản khác với bản phân tích | Summary không còn đúng | False positive hoặc false negative |
| Runtime bật một chế độ xử lý khác theo cấu hình | Một summary duy nhất không đủ | Có thể bỏ sót nhánh hành vi |
| SDK gọi native code hoặc truy cập mạng | Mã Java không quan sát đủ side effect | Phải mô hình hoặc kiểm chứng thêm |

**Cảnh báo:** Không nên đánh giá độ an toàn dựa trên **tên** hàm như `clean`, `sanitize` hoặc `validate`. Hiệu quả phụ thuộc **ngữ cảnh sink**, đặc tả và hiện thực thực tế.

### Dependency tree không tương đương danh sách thành phần đã chạy

Một dependency tree lúc build có thể khác classpath thực tế vì:

- conflict resolution chọn phiên bản cuối cùng;
- artifact được đóng gói kiểu fat JAR hoặc shaded JAR;
- application server/classloader cung cấp một bản khác;
- plugin được nạp sau khởi động;
- image hoặc thư viện native mang thành phần không thấy trong danh sách Java compile dependencies.

Do đó nên lưu **danh sách artifact thực tế (kèm phiên bản, hash nếu phù hợp)** của bản triển khai và đối chiếu với kết quả phân tích.

## 7. SCA, SBOM và lỗ hổng dependency: thêm một chiều cần kiểm chứng

**Software Composition Analysis (SCA)** tập trung vào thành phần phụ thuộc và thông tin về những phiên bản có rủi ro đã được nhận diện. **Software Bill of Materials (SBOM)** cung cấp một danh sách có cấu trúc về các thành phần đã được ghi nhận của một artifact/sản phẩm.

Chúng hỗ trợ SAST nhưng không thay thế nhau:

| Câu hỏi | Công cụ thường phù hợp | Giới hạn |
|---|---|---|
| Dữ liệu không tin cậy có đi tới SQL sink? | SAST/taint analysis | Cần source/sink, call graph, models |
| Artifact đang dùng thư viện phiên bản nào? | Build inventory, SCA, SBOM | Phải khớp artifact triển khai thực tế |
| Phiên bản đó có advisory lỗ hổng nào? | SCA/advisory database | Mapping sản phẩm/phiên bản, thông tin và trạng thái có thể đổi |
| Lỗ hổng của thư viện có khả đạt trên đường runtime không? | Reachability analysis và kiểm chứng bổ sung | Reflection, config và input có thể làm sai ước lượng |
| Nếu bị khai thác, ứng dụng có quyền gì? | IAM, runtime, DB, infrastructure review | Không thể suy đầy đủ chỉ từ call graph |

**Có dependency bị gắn advisory không tự chứng minh ứng dụng đang bị khai thác.** Nhưng **không tìm thấy API nguy hiểm trong mã ứng dụng cũng không tự chứng minh dependency an toàn**: lỗ hổng có thể xảy ra trong startup, khi parse dữ liệu của framework, qua callback hoặc trong một code path analyzer chưa thấy.

Khi phân loại một finding của SCA, nên lưu:

1. Tên thành phần và **phiên bản thực tế của artifact**.
2. Advisory/loại lỗ hổng và phạm vi phiên bản bị ảnh hưởng.
3. Module/dependency path đưa thành phần vào ứng dụng.
4. Chức năng liên quan có **được bật và có thể đạt tới** không.
5. Dữ liệu không tin cậy nào có thể kích hoạt đường ảnh hưởng.
6. Biện pháp khắc phục: nâng phiên bản, thay thành phần, tắt chức năng rủi ro hoặc kiểm soát bù theo trường hợp.

Đừng biến kết quả *reachability = not found* thành bằng chứng hình thức rằng lỗ hổng không thể được kích hoạt.

## 8. Reverse proxy và header: ai thực sự được tin?

Một yêu cầu HTTP đi qua reverse proxy hoặc gateway có thể có header chứa thông tin về client ban đầu, ví dụ `X-Forwarded-For` hoặc một cơ chế tương đương. Nhưng **header HTTP có thể được client tự gửi** nếu đường vào không kiểm soát.

Xét một hàm cố ý diễn giải header như bằng chứng:

```java
import java.util.Map;

final class CallerIdentity {
    static boolean isLocalAdmin(Map<String, String> headers) {
        String address = headers.get("X-Forwarded-For");
        return "127.0.0.1".equals(address);
    }
}
```

Đây là **ví dụ anti-pattern**: nếu `headers` chứa giá trị do client kiểm soát, caller có thể tự đặt chuỗi `"127.0.0.1"`. Phép so sánh chuỗi không xác thực người dùng, không chứng minh địa chỉ mạng thật và không thay thế authorization.

Một static analyzer có thể nhận thấy dữ liệu từ header ảnh hưởng quyết định quyền, **nếu** rule có mô hình cho header source và authorization sink. Nhưng nó không thể suy từ thân hàm:

- proxy nào đứng phía trước ứng dụng;
- proxy có xóa/ghi đè header do client gửi không;
- app có thể bị gọi trực tiếp mà bỏ qua proxy không;
- có bao nhiêu hop proxy đáng tin và quy tắc chọn địa chỉ nào;
- xác thực/ủy quyền thực sự được thực hiện ở lớp nào.

### Nguyên tắc phòng ngừa

1. **Không dùng header địa chỉ do người gọi tự khai làm chứng cứ phân quyền.**
2. Chỉ chấp nhận thông tin forwarded từ **proxy đáng tin**, với đường vào ứng dụng được giới hạn phù hợp.
3. Thiết lập danh sách proxy tin cậy và quy tắc xử lý chain theo **framework/ingress cụ thể**.
4. Dùng cơ chế **authentication và authorization độc lập** để quyết định quyền.
5. Kiểm thử cả đường đi qua proxy và mọi đường có thể kết nối trực tiếp tới ứng dụng.

Việc cấu hình “trust forwarded headers” thường mang tính deployment. Một rule không biết topology mạng có thể **báo dư** trong môi trường được khóa chặt, hoặc **bỏ sót** khi tưởng app chỉ truy cập được qua proxy nhưng production mở đường trực tiếp.

## 9. SSRF: kiểm tra URL trong Java chưa đủ nếu không biết mạng thực

Một chức năng nhận URL rồi tự tải nội dung có thể là **server-side request forgery (SSRF)** nếu kẻ tấn công điều khiển được đích kết nối tới tài nguyên không được phép.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

final class RemoteFetcher {
    static String fetch(String rawUrl)
            throws IOException, InterruptedException {
        URI uri = URI.create(rawUrl);
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder(uri).GET().build();
        return client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        ).body();
    }
}
```

Nếu `rawUrl` do user nhập không kiểm soát, đây là một **đường source-to-network sink**. Nó có rủi ro ngay cả khi `URI.create` parse thành công; việc parse **không xác minh URL đích được phép**.

Nhưng mức tác động còn phụ thuộc:

- mạng egress từ container/pod có thể tới những endpoint nào;
- DNS resolver và thứ tự giải tên;
- proxy outbound và quy tắc redirect;
- giao thức được phép và cách runtime xử lý request;
- credentials/trust context mà ứng dụng mang theo;
- môi trường có endpoint nội bộ nhạy cảm hay không.

### Vì sao kiểm tra mỗi hostname chưa đủ?

Ví dụ một chính sách chỉ so `uri.getHost()` với danh sách domain cho phép. Đó có thể là một phần của **allowlist**, nhưng **chưa đủ** để chặn mọi SSRF:

- tên miền có thể giải về các địa chỉ mạng khác nhau theo thời gian;
- redirect có thể dẫn tới đích khác;
- DNS rebinding hoặc thay đổi giữa kiểm tra và kết nối gây sai khác;
- proxy, IPv4/IPv6 và nhiều dạng biểu diễn địa chỉ cần được xử lý nhất quán;
- URL có username, port, scheme hay encoding bất ngờ.

Một phương án bảo vệ theo tầng là **hạn chế đích và giao thức được phép ở ứng dụng**, xử lý redirect/DNS theo mô hình threat cụ thể, và **network egress policy** giới hạn đích không cần thiết. Không nên quảng bá một đoạn `if (host.equals(...))` ngắn là giải pháp chống SSRF hoàn chỉnh.

### Định nghĩa rule ảnh hưởng kết luận

- Rule “URL ngoài được truyền đến HTTP client” có thể báo **possible SSRF**.
- Rule “có cách truy cập endpoint nội bộ nhạy cảm từ production” cần bằng chứng **mạng và triển khai**.

Hai rule này không đồng nhất. Một finding có thể đúng ở tầng dữ liệu nhưng cần thêm xác minh để xác định **khả năng khai thác trong môi trường cụ thể**.

## 10. Transport, TLS, certificate và truststore: phần mã không quyết định tất cả

Một HTTP client dùng HTTPS không tự chứng minh **toàn bộ hệ thống** đã được bảo vệ đúng:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;

final class UpstreamRequest {
    static HttpRequest build() {
        return HttpRequest.newBuilder(
            URI.create("https://service.example.invalid/api")
        ).GET().build();
    }

    static HttpClient client() {
        return HttpClient.newHttpClient();
    }
}
```

Tên miền `example.invalid` là **địa chỉ ví dụ**, không phải dịch vụ thật. Đoạn code cho biết request dự định dùng scheme HTTPS và client chuẩn. Nhưng cần biết thêm:

- runtime JDK/provider và cấu hình truststore;
- có custom `SSLContext`, proxy hoặc policy xác minh certificate nào không;
- endpoint thực tế được cấu hình lại thế nào;
- proxy/TLS termination diễn ra ở đâu;
- lưu lượng sau TLS termination có đi qua mạng đáng tin hay không;
- có kiểm tra danh tính peer và hostname đúng mục tiêu không.

Không nên kết luận “an toàn TLS” chỉ vì chuỗi URL bắt đầu bằng `https://`. Ngược lại, việc tìm thấy HTTP ở đường nội bộ chưa đủ để gán cùng mức độ rủi ro với HTTP trực tiếp qua internet; cần dựa trên **sơ đồ tin cậy và chính sách vận chuyển**.

### Rule liên quan trust configuration

Nếu code cố ý vô hiệu hóa kiểm tra certificate hoặc hostname, đó là dấu hiệu mạnh cần kiểm tra. Nhưng không tìm thấy mẫu code ấy trong repository **không bảo đảm** rằng runtime, reverse proxy và truststore đã được cấu hình đúng.

## 11. Giải mã dữ liệu ngoài: code path, thư viện và policy cùng quyết định rủi ro

Ví dụ một service nhận dữ liệu nhị phân rồi đọc bằng Java serialization:

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.ObjectInputStream;

final class IncomingObject {
    static Object parse(byte[] untrusted)
            throws IOException, ClassNotFoundException {
        try (ObjectInputStream in = new ObjectInputStream(
                new ByteArrayInputStream(untrusted))) {
            return in.readObject();
        }
    }
}
```

Với **bytes không tin cậy**, `ObjectInputStream.readObject()` là một sink cần xem xét nghiêm túc. Hành vi cụ thể còn phụ thuộc:

- những class có trong runtime classpath;
- nội dung stream và đối tượng được tạo;
- các hook deserialization trong những class khả dụng;
- **serialization filter** và policy nếu được cấu hình;
- quyền runtime và các dịch vụ mà quá trình có thể truy cập.

Một checker chỉ nhìn thấy lời gọi `readObject()` có thể phát cảnh báo tổng quát hữu ích. Nhưng nó **chưa chứng minh được một chuỗi khai thác cụ thể**. Ngược lại, bỏ qua lời gọi chỉ vì một class hiện tại “trông đơn giản” có thể nguy hiểm khi dependency thay đổi.

### Lựa chọn thiết kế

- Tránh Java native deserialization đối với dữ liệu từ nguồn không tin cậy nếu không có lý do bắt buộc.
- Ưu tiên **định dạng dữ liệu có schema/kiểu rõ ràng** và thực thi validation theo hợp đồng.
- Nếu phải dùng cơ chế cũ, cân nhắc lọc class, giới hạn tài nguyên, ràng buộc đầu vào và cập nhật dependency trong một mô hình threat cụ thể.
- Không xem việc chuyển sang JSON là **tự động an toàn**: polymorphic type handling, kích thước payload, nested objects và cấu hình parser vẫn có thể tạo rủi ro khác.

## 12. Secret và quyền triển khai: dữ liệu không tin cậy có thể chạm tới điều gì?

Một đoạn code sử dụng secret từ môi trường:

```java
final class Credentials {
    static String apiKey() {
        return System.getenv("UPSTREAM_API_KEY");
    }
}
```

Source code có thể cho biết ứng dụng **đọc** một secret, nhưng **không chứng minh**:

- secret thật được cấp từ đâu, ai có thể đọc/sửa;
- secret có bị ghi vào log, dump, trace hay exception ở đường khác không;
- key có scope nào và được xoay vòng ra sao;
- môi trường test có dùng secret production hay không;
- filesystem, service account và identity của workload có quyền gì.

**Hardcoded secret scanning** và **secrets management review** giải quyết hai mặt khác nhau. Không tìm thấy mật khẩu literal trong mã **không có nghĩa** secrets đã được lưu, cấp phát và vận hành an toàn.

### Quyền hạn cũng thay đổi tác động của bug

Quay lại SQL injection: nếu kẻ tấn công điều khiển được một phần câu SQL, **quyền của tài khoản DB** giới hạn những thao tác có thể thực hiện nhưng không làm câu SQL trở nên đúng. Nếu tài khoản chỉ có quyền cần thiết, mức độ ảnh hưởng có thể thấp hơn tài khoản có quyền quản trị. Cần áp dụng **least privilege** song song với việc sửa injection.

Với SSRF, cùng một đường URL có thể khác hẳn mức rủi ro tùy **network policy** và credentials của workload. Vì thế ưu tiên bảo mật nên dựa trên **đường dữ liệu + khả năng tiếp cận + quyền và tác động**.

## 13. Cấu hình bảo mật do hạ tầng quyết định: ví dụ về hai lớp

Một hệ thống có thể yêu cầu:

> “Chỉ người dùng đã xác thực với vai trò `ADMIN` mới được gọi thao tác xuất dữ liệu.”

Ứng dụng có thể kiểm tra role trong mã:

```java
final class RolePolicy {
    static boolean mayExport(boolean authenticated, String role) {
        return authenticated && "ADMIN".equals(role);
    }
}
```

Phân tích tĩnh có thể kiểm tra phép tính Boolean, đường gọi và nguồn giá trị `role`. Nhưng **ý nghĩa thật** của `authenticated` và `role` phụ thuộc:

- xác thực được thực hiện tại gateway, framework hay service;
- token/session có được xác minh chữ ký, issuer, audience, thời hạn và quyền đúng chính sách không;
- client có thể tự gửi giá trị `role` hay không;
- endpoint còn đường truy cập bypass gateway không;
- quyền export ở tầng object/tenant có cần kiểm tra bổ sung không.

Nếu API đọc trực tiếp `role` từ query parameter rồi truyền vào `mayExport`, attacker kiểm soát được quyết định. Nhưng nếu role đến từ **security principal đã xác minh**, việc bỏ qua quy trình xác thực rồi chỉ nhìn tên biến `role` có thể tạo cảnh báo quá rộng.

### CORS không thay thế authentication/authorization

**CORS** là cơ chế kiểm soát cách trình duyệt cho phép script nguồn khác đọc phản hồi cross-origin. Nó **không phải hàng rào phân quyền chung** cho mọi client HTTP, và không ngăn một client ngoài trình duyệt tự gửi request. Một hệ thống có CORS chặt vẫn phải xác thực, ủy quyền và kiểm tra CSRF khi phù hợp với cơ chế session/cookie của ứng dụng.

Tương tự, firewall hoặc ingress policy không nên được dùng như bằng chứng duy nhất rằng một hàm bỏ qua xác thực có thể an toàn trên mọi đường truy cập.

## 14. Vì sao analyzer dễ bị false positive hoặc false negative khi thiếu ngữ cảnh?

| Thiếu thông tin | Cách công cụ có thể suy | Kết quả tiềm năng |
|---|---|---|
| Feature flag luôn tắt ở phạm vi triển khai được xem xét | Bảo thủ coi cả nhánh bật và tắt đều khả thi | **FP về khả đạt runtime** của môi trường đó, dù vẫn hữu ích cho hardening |
| Feature flag production được bật | Giả định theo default local là tắt | **FN**, bỏ mất đường nguy hiểm |
| Library summary cho `sanitize` | Giả định luôn an toàn với mọi sink | **FN** nếu sanitizer không phù hợp ngữ cảnh |
| Dependency runtime có bản khác | Dùng summary của bản compile-time | **FP/FN**, tùy khác biệt hành vi |
| Reverse proxy đã kiểm soát header | Không có model proxy | Cảnh báo **possible untrusted header** có thể cần xác minh |
| Bypass trực tiếp proxy | Giả định mọi request đã qua proxy đáng tin | **FN**, bỏ sót header giả mạo |
| Network egress bị giới hạn | Giả định URL có thể tới mọi mạng | Cảnh báo **possible SSRF** có thể đánh giá quá mức khả năng khai thác |
| Network egress mở tới tài nguyên nội bộ | Giả định mọi đích nội bộ không thể tới | **FN** về khả năng khai thác |
| Classpath chứa deserialization gadget | Mô hình chỉ mã ứng dụng | Có thể **FN** về đường nguy hiểm |
| Dữ liệu lưu trong DB từng có nguồn ngoài | Coi mọi record DB là trusted | **FN** ở second-order data flow |
| Dữ liệu vượt qua nhiều queue/callback | Không mô hình phương thức/entry point ngoài | **FN** hoặc incomplete |

**Quan trọng:** Kết quả “possible flow” không tự là false positive chỉ vì **một cấu hình test** không kích hoạt nhánh. Phải so sánh finding với **thuộc tính, môi trường, tập đầu vào và lời hứa** của chính rule.

### Một cảnh báo đúng trong code vẫn có thể có rủi ro triển khai thấp

Nếu `rawUrl` đi tới `HttpClient.send`, rule “untrusted URL reaches network sink” có thể đúng. Việc production chặn toàn bộ outbound traffic không làm **quan hệ source-to-sink trong code** biến mất. Nó có thể giảm **exploitable impact** trong deployment.

Ngược lại, nếu rule khẳng định **“đã chứng minh truy cập được mạng nội bộ”**, ta phải có bằng chứng network để coi đó là true positive theo mô tả mạnh hơn. **Định nghĩa rule quyết định cách phân loại.**

## 15. Soundness phải được gắn với những giả định cụ thể

Trong phân tích tĩnh, một phép xấp xỉ bảo thủ có thể giữ mọi trạng thái và đường thực **trong mô hình được nêu**, rồi bổ sung khả năng giả. Với một rule an toàn, nếu trừu tượng hóa không chạm trạng thái lỗi, ta có thể chứng minh an toàn **dưới các giả định tương ứng**.

Vấn đề là **ngữ nghĩa sản phẩm thực** không chỉ có chương trình `P`, mà còn:

\[
Runs(P, A, K, D, M, I),
\]

trong đó:

- `A`: artifact/JDK/dependency thực tế;
- `K`: cấu hình chạy;
- `D`: dữ liệu và trạng thái bên ngoài như DB, cache, file;
- `M`: mạng, quyền, gateway, điều kiện triển khai;
- `I`: những đầu vào và điểm vào hợp lệ.

Một công cụ quét source với `A_0` và `K_0` không thể tự mở rộng kết luận tới mọi `A,K,D,M`. Nếu summary thư viện không mô hình hóa hành vi runtime, chứng minh có thể không còn sound đối với **hệ thực tế** dù công thức được giải đúng.

### Ba mức bằng chứng nên tách ra

| Mức kết luận | Ví dụ | Không nên gọi là |
|---|---|---|
| **Pattern/possible finding** | Dữ liệu từ header đến một nhánh phân quyền | Bug đã khai thác được |
| **Đường dữ liệu và điều kiện khả thi trong mô hình** | Có ràng buộc SAT cho input và config giả định | Lỗi đã tái hiện đúng production |
| **Tái hiện/đo trên artifact và môi trường phù hợp** | Integration test xác nhận request vượt quyền qua đúng gateway và cấu hình | Chứng minh mọi cấu hình trong tương lai đều an toàn/không an toàn |

Sự khác biệt giữa **“không tìm thấy phản ví dụ”** và **“đã chứng minh không có phản ví dụ”** càng quan trọng khi analyzer giới hạn độ sâu call graph, thời gian solver hoặc số đường đi.

## 16. Ma trận kiểm tra bổ sung cho từng lớp

Một quy trình đánh giá bảo mật nhiều lớp nên phối hợp công cụ theo **câu hỏi cần trả lời**, không chọn một scanner rồi gọi kết quả của nó là toàn diện.

| Lớp | Hoạt động kiểm tra | Bằng chứng nên lưu |
|---|---|---|
| **Source & bytecode** | SAST/taint, nullness, path, call graph, unsafe API usage | Rule, source→sink path, phiên bản mã, scope, model |
| **Build/artifact** | Dependency tree, checksum, runtime classpath, SBOM | Tên artifact, phiên bản, commit và digest |
| **Dependency risk** | SCA, advisory triage, policy version | Advisory, affected/fixed range, đường phụ thuộc và quyết định |
| **Config** | Config schema/validation, flag audit, secret reference review | File profile/giá trị đã chuẩn hóa, thứ tự ưu tiên, môi trường |
| **IaC/container** | IaC scan, image scan, permission review, network policy review | Manifest đã triển khai, image digest, IAM/ingress/egress |
| **Integration** | Kiểm thử qua gateway, DB và dependency thực tế | Request/response, config test, assertions, môi trường cô lập |
| **Runtime** | Logging/metrics/tracing an toàn, phát hiện bất thường | Nhật ký tối thiểu, correlation ID, không để lộ dữ liệu nhạy cảm |
| **Quản trị thay đổi** | So sánh bản build với production, theo dõi drift | Release ID, approval, thay đổi quyền/config, người chịu trách nhiệm |

Các hoạt động bổ sung cho nhau:

**SAST** xác định quan hệ trong mã; **SCA/SBOM** xem thành phần; **config/IaC review** xem dự định triển khai; **runtime verification** xem hệ thực tế chạy; **threat modeling** kết nối chúng thành câu hỏi rủi ro cụ thể.

### Khác biệt giữa “scan IaC” và “đo thực tế”

Manifest Kubernetes có thể khai báo network policy, nhưng có thể chưa được áp dụng đúng namespace hoặc bị hạ tầng khác chi phối. Tương tự, một file config được commit không chứng minh chính file đó được nạp tại production. Vì vậy cần **đối chiếu desired state với effective state** khi thuộc tính quan trọng.

## 17. Ví dụ end-to-end: một endpoint xuất dữ liệu khách hàng

Giả sử service nhận tham số `customerId` qua HTTP và đọc DB trước khi ghi báo cáo ra tệp. Đặt thuộc tính:

> “Một người dùng chỉ được đọc/xuất dữ liệu của customer mà họ có quyền; đường dẫn báo cáo không được thoát vùng lưu trữ; dữ liệu đầu vào không được biến thành cú pháp SQL.”

Ba thuộc tính này **khác nhau**:

1. **SQL syntax safety** — bind tham số, không nối chuỗi raw.
2. **Authorization/tenant isolation** — customer được yêu cầu thuộc quyền người đang đăng nhập.
3. **Filesystem containment và quyền ghi** — đích ghi nằm ở vùng cho phép, xử lý symlink và quyền runtime phù hợp.

Một phần mã:

```java
final class ExportRequest {
    final String customerId;
    final String outputName;

    ExportRequest(String customerId, String outputName) {
        this.customerId = customerId;
        this.outputName = outputName;
    }
}

final class RequestChecks {
    static boolean hasFields(ExportRequest request) {
        return request != null
            && request.customerId != null
            && request.outputName != null;
    }
}
```

`hasFields` chỉ xác nhận **sự hiện diện** của trường. Nó **không**:

- chứng minh `customerId` thuộc người dùng đang xác thực;
- chứng minh `outputName` nằm trong thư mục cho phép;
- làm các chuỗi phù hợp cho phép nối SQL;
- chứng minh vai trò/claim của người dùng là thật.

### Đường kiểm tra theo từng lớp

```text
HTTP request (customerId, outputName)
       |
       v
Gateway: identity và forwarding?
       |
       v
Application: validation, authorization?
       |
       +--> JDBC PreparedStatement
       |       |
       |       v
       |   DB principal / tenant policy
       |
       +--> outputName -> Path
               |
               v
         volume / mount / permissions

Ngoài ra: runtime dependency, feature flags,
            audit/logging, error handling.
```

Một scanner phát hiện `PreparedStatement` chỉ có thể gỡ bỏ **một lớp nguy cơ SQL injection** nếu mô hình đúng. Nó không “chứng nhận” endpoint tuân thủ cả ba thuộc tính.

### Checklist xác minh cho case study

| Thuộc tính | Câu hỏi từ code | Bằng chứng ngoài code |
|---|---|---|
| SQL syntax | Có bind param đúng chỗ không? | Driver/runtime và đường truy vấn thật |
| Authorization | `customerId` được so với identity đã xác minh chưa? | Cấu hình gateway/identity provider, tenant model |
| Filesystem | Có kiểm tra đường dẫn, xử lý ghi an toàn? | Symlink/mount/permissions thực tế |
| Dependency | Có dùng parser/driver/gateway client nào? | Runtime SBOM, policy cập nhật |
| Logging | Có log `customerId` hoặc nội dung nhạy cảm? | Cấu hình log, quyền đọc log, retention |
| Độ bao phủ | Endpoint nào được đưa vào call graph? | Route table, feature flag, deployment profile |

Trình tự phân tích tốt là **định nghĩa thuộc tính → xác định đường source-to-sink → liệt kê giả định → thu thập bằng chứng bổ sung → kết luận trong phạm vi**.

## 18. Cách triage một finding khi phần mã và triển khai cho kết quả khác nhau

Giả sử scanner báo:

```text
Rule: USER_CONTROLLED_URL_TO_NETWORK
Location: RemoteFetcher.fetch(String)
Path: request.url -> URI.create -> HttpClient.send
Severity: review required
```

Đây là báo cáo **minh họa**, không phải dữ liệu lấy từ công cụ cụ thể. Quy trình:

1. **Xác định rule:** chỉ báo URL do người dùng điều khiển đến sink, hay khẳng định SSRF khai thác được?
2. **Xác minh source:** người dùng có thể nhập URL, hay chỉ một giá trị có chữ ký/được tạo từ danh sách nội bộ?
3. **Dựng đường thực:** có controller, queue, callback hoặc nhánh nào gọi `fetch` không?
4. **Kiểm tra transformation:** URI parsing, allowlist, redirect, DNS, proxy config và các giới hạn khác.
5. **Đối chiếu runtime artifact:** đúng JDK, HTTP client và dependency version không?
6. **Kiểm tra topology:** egress bị khóa ra sao, có proxy outbound, service metadata hay vùng mạng nội bộ nhạy cảm không?
7. **Thử nghiệm có kiểm soát:** dùng endpoint thử nghiệm do nhóm kiểm soát; không dùng dịch vụ/địa chỉ bên thứ ba không được phép.
8. **Đánh giá rủi ro:** đường source-to-sink có đúng không, có thể đi tới đích ngoài policy không, quyền/tác động nào liên quan?
9. **Lập phương án sửa:** enforce allowed destinations, xử lý redirect/DNS, policy mạng; xác định owner của từng lớp.
10. **Ghi trạng thái:** confirmed, possible, false positive theo **định nghĩa rule**, hoặc chưa đủ bằng chứng.

### Báo cáo cần ghi những gì?

```text
Finding ID/rule:
Thuộc tính cần chứng minh:
Commit/source + binary artifact:
Entry point và nguồn dữ liệu:
Đường dữ liệu source -> sink:
Branch/path/validation:
Classpath/dependency summary:
Runtime config/profile/feature flags:
Gateway/proxy/trust boundary:
Network/IAM/DB/filesystem constraints:
Điều kiện tái hiện trong môi trường được phép:
Kết quả quan sát / giới hạn kiểm chứng:
Phân loại và lý do:
Biện pháp sửa + người phụ trách:
Regression test / IaC/config guard:
```

**Không đưa secret, token sống, mật khẩu, payload chứa dữ liệu cá nhân hay thông tin nội bộ nhạy cảm** vào báo cáo công khai. Dùng giá trị thay thế, mã định danh bản build và bằng chứng đã loại bỏ nội dung nhạy cảm.

## 19. Bài tập tự kiểm tra

Hãy phân biệt **bằng chứng về mã** với **bằng chứng triển khai**. Nếu một câu không có đủ thông tin, câu trả lời tốt là **nêu dữ kiện còn thiếu**, không suy đoán.

### Bài A — Source không đổi, feature flag đổi

Một nhánh xử lý `rawUrl` chỉ chạy khi `enableFetch=true`. IDE quét với default `false`, production bật `true`. Vì sao dựa vào default local để loại nhánh có thể tạo false negative?

### Bài B — PreparedStatement và phân quyền

Một endpoint dùng `PreparedStatement` đúng cách để tìm customer theo `customerId`. Người dùng A có thể đưa ID của customer B và nhận dữ liệu nếu service không kiểm tra quyền. Đây còn là SQL injection không? Vấn đề thuộc lớp nào?

### Bài C — Tên hàm `sanitize`

Một library có hàm `sanitize(String)` nhưng chỉ escape HTML. Caller dùng kết quả nối vào câu SQL. Có thể đánh dấu dữ liệu “đã an toàn” cho SQL sink chỉ vì tên hàm không?

### Bài D — Dependency runtime khác

Một module được quét với library phiên bản X nhưng artifact runtime nạp phiên bản Y có hành vi khác. Điều gì cần kiểm tra trước khi dùng kết luận của analyzer?

### Bài E — Header forwarded

Code lấy `X-Forwarded-For` và cấp quyền admin khi thấy `127.0.0.1`. Nếu app nhận được request trực tiếp từ internet, nguy cơ ở đâu? Nếu chỉ qua proxy đáng tin, còn điều gì phải kiểm chứng?

### Bài F — Path.normalize

`root.resolve(name).normalize()` được dùng trước khi ghi tệp. Có đủ để bảo đảm mọi tệp được ghi ở trong root không? Nêu ít nhất hai yếu tố còn thiếu.

### Bài G — SSRF và network egress

SAST tìm thấy URL do user nhập tới `HttpClient.send`. Production network policy chặn các dải nội bộ. Có thể kết luận chính đường source-to-sink là false positive không? Cần phân biệt những kết luận nào?

### Bài H — HTTPS

Source có `URI.create("https://...")`. Có thể suy ra cấu hình TLS, truststore và TLS termination của deployment đều an toàn không?

### Bài I — SCA và tính khả đạt

Một dependency bị advisory nêu có lỗ hổng, nhưng reachability scan không tìm thấy lời gọi tới API liên quan. Có thể đóng finding mà không kiểm tra runtime version/config/plugin không?

### Bài J — Serialization

Ứng dụng có `ObjectInputStream.readObject` cho dữ liệu bên ngoài. Những dữ kiện phụ thuộc runtime nào ảnh hưởng khả năng đánh giá nguy cơ?

### Bài K — CORS

Một API tin rằng chỉ cần CORS cấu hình chặt là ngăn được tất cả lời gọi HTTP trái phép. Nhận định này đúng không? Vì sao?

### Bài L — Đo lường kết quả CI

CI chạy SAST và SCA không phát cảnh báo mới. Có được viết “hệ thống production không còn lỗ hổng” không? Câu thông báo chính xác hơn là gì?

### Bài M — Second-order data flow

Một chương trình trước đây lưu chuỗi từ HTTP vào database. Một worker về sau đọc chuỗi ấy rồi dùng như một đường dẫn tệp. Nếu scanner coi mọi dữ liệu đọc từ DB là trusted, nguy cơ gì?

### Bài N — Review deployment thay đổi

Không sửa source, nhưng team thay network policy để container có thể gọi một subnet mới. Vì sao kết luận về SSRF impact trước đó cần được xem lại?

### Đáp án và giải thích

| Bài | Đáp án |
|---|---|
| **A** | Phân tích đã **loại đường thật của production** vì dùng sai cấu hình. Nếu đường bật dẫn tới sink nguy hiểm, đó có thể là false negative. Cần phân tích `K` của artifact triển khai. |
| **B** | **Không nhất thiết là SQL injection** nếu giá trị được bind an toàn. Đây là **lỗi authorization/IDOR hoặc kiểm soát truy cập theo đối tượng**, tùy đặc tả. |
| **C** | **Không**. Escape HTML không chứng minh an toàn cho cú pháp SQL; cần phương thức ràng buộc tham số phù hợp và model sink đúng. |
| **D** | Kiểm tra artifact, dependency tree/runtime classpath, version thực, API/summary có thay đổi không, và môi trường nạp library nào. |
| **E** | Client có thể **giả mạo header** nên quyết định admin không đáng tin. Với proxy, cần kiểm chứng proxy trusted, overwrite/strip header, không bypass, và authorization độc lập. |
| **F** | **Không**. Cần kiểm containment và xét symlink, TOCTOU, quyền filesystem/mount; phép normalize thuần không giải quyết hết. |
| **G** | **Không tự động**. Luồng URL tới sink có thể vẫn đúng; egress policy giảm **khả năng tiếp cận/impact** ở môi trường đó. Phải đối chiếu định nghĩa rule. |
| **H** | **Không**. Scheme HTTPS không chứng minh đầy đủ truststore, peer validation, proxy/TLS termination và effective config. |
| **I** | **Không nên** chỉ dựa vào “không tìm thấy lời gọi”. Cần runtime version, cơ chế load, entry point, config, reachability assumptions và advisory scope. |
| **J** | Classpath/deserialization hooks, serialization filters, nội dung stream, dependency version, tài nguyên/quyền runtime và đường caller thực. |
| **K** | **Sai**. CORS chủ yếu điều tiết khả năng trình duyệt cho script cross-origin đọc response; không thay authentication/authorization hoặc CSRF protection thích hợp. |
| **L** | **Không**. Có thể nói “không có finding mới theo rule, artifact, cấu hình và phạm vi SAST/SCA trong lần chạy này”; trạng thái production cần kiểm tra riêng. |
| **M** | Có thể **false negative**: dữ liệu không tin cậy đã được lưu rồi tái xuất hiện tại sink sau nhiều bước (*second-order flow*). |
| **N** | Subnet mới thay đổi **đích có thể truy cập** từ workload. Cùng code SSRF có thể có mức tác động lớn hơn; cần đánh giá lại model deployment và test/policy. |

## 20. Checklist tổng kết

Trước khi khép lại một finding bảo mật liên quan dữ liệu không tin cậy, hãy hỏi:

1. **Thuộc tính chính xác là gì?** SQL syntax safety, authorization, filesystem containment, SSRF, deserialization, secret exposure hay quy ước bảo mật khác?
2. **Source và sink nào được công cụ nhận diện?** Có dữ liệu từ DB, cache, file, queue, callback và config không?
3. **Đường đi có khả thi dưới cấu hình triển khai không?** Feature flag, profile, environment variables và thứ tự override có được xét?
4. **Mã được quét có trùng artifact thực thi không?** JAR, classpath, shaded/plugin/native dependencies, JDK và binary digest.
5. **Library summary có phù hợp phiên bản/semantics không?** “sanitize” và “safe” chỉ là tên gọi nếu chưa biết hợp đồng.
6. **Entry point và trust boundary đã đủ chưa?** Proxy, framework, bypass, message consumer và service-to-service calls.
7. **Mạng/quyền quyết định mức tác động ra sao?** Egress, ingress, DB privileges, IAM, filesystem và secret scope.
8. **Một bộ kiểm tra có bị dùng thay cho toàn hệ thống không?** SAST, SCA, SBOM, IaC scan, runtime tests và threat model bổ sung nhau.
9. **Có bằng chứng về deployment thực tế không?** Effective config, image digest, manifest đã áp dụng, đường kết nối và test môi trường phù hợp.
10. **Finding đang mô tả nguy cơ, đường khả thi hay lỗi đã tái hiện?** Không đánh đồng các mức bằng chứng.
11. **Đã phân loại false positive/negative theo định nghĩa rule chưa?** Một biện pháp giảm impact không nhất thiết làm đường source-to-sink biến mất.
12. **Đã có kế hoạch chống tái phát chưa?** Test, policy-as-code, dependency update, config validation, secret management và giám sát drift.

**Ghi nhớ:** Phân tích mã Java có thể làm rõ **đường dữ liệu, điều kiện nhánh, tác dụng phụ và các điểm sử dụng nguy hiểm**; nhưng độ tin cậy của kết luận bảo mật phụ thuộc cả **cấu hình được nạp, dependency thực tế, quyền của runtime và đường kết nối trong triển khai**. Muốn phân biệt cảnh báo sai với nguy cơ thật, hãy nối **bằng chứng mã nguồn/bytecode** với **artifact, cấu hình và môi trường**, ghi rõ những giả định chưa xác minh và kiểm thử đúng thuộc tính cần bảo vệ. Không một lần quét mã riêng lẻ nào tự thay thế được việc kiểm tra toàn bộ hệ thống đang chạy.
