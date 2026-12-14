# Lựa chọn công cụ theo thuộc tính cần kiểm tra và loại đầu vào

Một dự án Java chạy thành công lệnh build vẫn có thể chứa `NullPointerException`, đường dữ liệu SQL injection, rò rỉ tài nguyên hoặc những đoạn mã rất khó bảo trì. Có nhiều công cụ phân tích tĩnh để tìm các vấn đề ấy, nhưng **không có một công cụ nào tự động phù hợp nhất cho mọi mục tiêu và mọi loại đầu vào**. Một bộ kiểm tra quy ước trên mã nguồn không thay thế được bộ phân tích bytecode; một công cụ phân tích taint không nhất thiết kiểm tra được đúng quy tắc đặt tên; còn việc rà lỗ hổng của thư viện đã khai báo lại thuộc một lớp bằng chứng khác.

Ví dụ, nếu nhóm chỉ có file `.jar` đã biên dịch mà không có source, một bộ phân tích cần trực tiếp đọc **bytecode JVM** sẽ có lợi thế so với công cụ yêu cầu mã nguồn. Nếu mục tiêu là kiểm tra quy ước đặt tên trước khi compile, công cụ làm việc với **AST từ source Java** thường phù hợp hơn. Nếu cần biết dữ liệu từ `HttpServletRequest.getParameter` có thể chảy qua nhiều phương thức tới `Statement.executeQuery` hay không, cần đánh giá **khả năng taint/dataflow liên phương thức và mô hình thư viện**, chứ không chỉ nhìn tên “security scanner”.

Bài học thuộc chương **Công cụ Java** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Trọng tâm là **lựa chọn công cụ theo thuộc tính cần kiểm tra và loại đầu vào**, kết nối nguyên lý phân tích tĩnh mã nguồn/bytecode, CFG, luồng dữ liệu, diễn giải trừu tượng, luật phát hiện bug/security với thực hành triển khai vào **IDE, build và CI**.

> **Nguyên tắc chọn công cụ:** Bắt đầu từ **câu hỏi cần kiểm chứng**, rồi xác định **đầu vào thực sự có sẵn**, **kiểu bằng chứng cần nhận** và **giới hạn của engine**. Không chọn chỉ vì công cụ có nhiều rule, nhiều biểu tượng xanh hoặc báo ít cảnh báo.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt bốn nhóm đầu vào: **Java source/AST**, **source kèm biên dịch**, **class/JAR bytecode**, **metadata dependency/SBOM**, cũng như các trường hợp cần cấu hình runtime và ngữ cảnh thư viện.
2. Ghép những thuộc tính cần kiểm tra như **style, bug pattern, nullability, API contract, resource leak, SQL injection, taint, concurrency, dependency risk** với khả năng phân tích phù hợp.
3. Mô tả đúng vai trò điển hình và các giới hạn cần xác minh của **Checkstyle, PMD, SpotBugs, Error Prone, NullAway, Checker Framework, SonarQube, CodeQL và Semgrep**.
4. Biết vì sao một chương trình biên dịch được chưa chắc đã được quét; vì sao có dependency trên classpath chưa có nghĩa analyzer đã kiểm tra mọi đường trong dependency.
5. Đọc kết quả `0 findings`, `PASS`, `UNKNOWN` và những cảnh báo thiếu model/kiểu với kết luận đúng phạm vi.
6. Thiết kế thử nghiệm nhỏ để so sánh **chất lượng phát hiện, số FP/FN, khả năng giải thích, coverage và chi phí chạy** trước khi chọn bộ công cụ.
7. Xây chiến lược kết hợp IDE, local build, PR CI và quét sâu theo nhu cầu mà không làm mất các ranh giới dữ liệu quan trọng.

## 2. Hai trục độc lập: thuộc tính cần kiểm tra và đầu vào sẵn có

Không thể chọn đúng công cụ nếu chưa tách hai câu hỏi:

- **Thuộc tính (*property*)**: Tôi cần phát hiện hoặc chứng minh điều gì?
- **Đầu vào (*input/artifact*)**: Tôi có mã Java gốc, AST, class đã biên dịch, JAR, cấu hình build, dependency graph, hay chỉ một artifact từ bên ngoài?

### 2.1. Các thuộc tính thường được yêu cầu

| Nhóm thuộc tính | Ví dụ câu hỏi | Bằng chứng cần thiết |
| --- | --- | --- |
| **Style / convention** | Tên class, import, dấu ngoặc, thứ tự phần tử có theo quy ước? | Cấu trúc source/token/AST và rule style |
| **Maintainability** | Có dead code, độ phức tạp cao, cấu trúc lặp lại, API dễ dùng sai? | Source AST, CFG hoặc các heuristic tương ứng |
| **Correctness / bug pattern** | Có phép chia cho 0, NPE, giá trị trả bị bỏ qua, dùng API sai? | Kiểu, luồng điều khiển/dữ liệu, bytecode hoặc compile-time semantics |
| **Nullness / contracts** | Receiver có thể null ở mọi đường tới điểm dùng không? | Kiểu, nullability contracts, flow sensitivity, summaries |
| **Resource lifecycle** | Stream/connection có được đóng đúng cả đường ngoại lệ? | CFG, trạng thái tài nguyên, ownership, exceptional paths |
| **Security / taint** | Input không tin cậy có đến SQL, shell, path hoặc HTML sink nguy hiểm? | Source–propagation–sink, context của sanitizer, call graph |
| **Concurrency** | Có dùng sai lock, shared state, atomicity hoặc thread-safety annotation? | Mô hình luồng, khóa, heap; có thể cần bằng chứng runtime |
| **Dependency risk** | Dự án dùng phiên bản thư viện có advisory/giấy phép/rủi ro supply chain? | Dependency graph, phiên bản thực, metadata/advisories; thường dùng SCA |

Không có một “độ an toàn Java” trừu tượng mà mọi luật đều đo trực tiếp. Một luật báo thiếu dấu ngoặc **không chứng minh** phần mềm có lỗ hổng; một luật tìm SQL injection **không chứng minh** phân quyền tenant đúng.

### 2.2. Các loại đầu vào khác nhau

| Đầu vào | Có những thông tin gì? | Thiếu hoặc khó biết gì? |
| --- | --- | --- |
| **Java source `.java`** | Tên, biểu thức, AST, comment, annotation source, thứ tự mã | Một số kiểu/đích gọi nếu classpath thiếu; generated implementation chưa tạo |
| **Java source + javac/type information** | Kiểu đã giải, overload, symbols, annotations, cây cú pháp đã kiểm tra | Các runtime implementation động, thư viện thiếu model, cấu hình triển khai |
| **Java bytecode `.class`** | Opcode, control flow thực sau biên dịch, descriptors, exception tables, một phần metadata | Comment/source layout, một số annotation không được giữ, runtime reflection/native |
| **JAR + dependency/classpath** | Nhiều class, chữ ký API, bytecode thư viện nếu có | Class được nạp ở runtime có thể khác; không phải mọi JAR đều được phân tích trực tiếp |
| **Build metadata / lockfile / SBOM** | Tọa độ và version dependency, thành phần phần mềm | Không đủ mô tả đường dataflow hay lỗi nghiệp vụ của source |
| **Runtime configuration / deployment manifest** | Các tùy chọn môi trường, quyền và cách chạy được khai báo | Không thể suy mọi trạng thái runtime từ cấu hình tĩnh |

**Chọn sai đầu vào có thể làm một rule có vẻ hoạt động nhưng đưa ra bằng chứng yếu.** Chẳng hạn một nullability checker cần biết chính xác overload và postcondition của thư viện, không chỉ thấy một chuỗi chứa `.length()`.

### 2.3. Sơ đồ quyết định đầu tiên

```mermaid
flowchart TD
    A["Mục tiêu chất lượng"] --> B{"Có loại input nào?"}
    B -->|"Java source"| C["Source AST / javac / semantic analysis"]
    B -->|"Compiled class / JAR"| D["Bytecode analyzer"]
    B -->|"Dependency graph / SBOM"| E["SCA / dependency policy"]
    B -->|"Cả source và build"| F["Kết hợp nhiều phân tích"]
    C --> G["Đánh giá rule, type, CFG, models"]
    D --> G
    F --> G
    E --> H["Đối chiếu advisory, phiên bản, phạm vi sử dụng"]
    G --> I["Kiểm thử TP/FP + coverage + runtime"]
    H --> I
    I --> J["Profile IDE / Build / CI phù hợp"]
```

Sơ đồ là **khung lựa chọn**, không phải bằng chứng rằng mọi công cụ trong một nhóm đều thực hiện tất cả kỹ thuật đã ghi.

## 3. Kiến trúc phân tích: cần loại bằng chứng nào?

### 3.1. Quy tắc cục bộ trên AST

Ví dụ:

```java
public class order_service {
    public void work( ) {
        if (true)
            System.out.println("done");
    }
}
```

Một quy tắc style có thể kiểm tra tên class, formatting hoặc yêu cầu dấu ngoặc cho `if`. Những vấn đề này nằm ngay trong source/token/AST, không cần SMT solver hoặc call graph toàn dự án.

**Loại công cụ phù hợp:** source/style checker hoặc formatter/linter với rule cấu trúc mã. Đừng dùng nó để đưa ra kết luận “không có NPE trong toàn ứng dụng”.

### 3.2. Phân tích CFG và dataflow

```java
static int count(String input, boolean reset) {
    if (input == null) {
        return 0;
    }
    if (reset) {
        input = null;
    }
    return input.length();
}
```

Để phát hiện NPE tại `input.length()`, detector cần hiểu `input != null` sau guard nhưng có thể bị gán lại thành null. Đường lỗi:

```text
input initially != null
AND reset == true
-> input = null
-> input.length() throws NullPointerException
```

Một regex tìm `.length()` hoặc một luật chỉ kiểm tra có guard null phía trước là không đủ. Một phân tích nhạy luồng và nhánh hoặc symbolic execution sẽ phù hợp hơn.

### 3.3. Bytecode và semantics của compiler

```java
static int primitive(Integer value) {
    return value; // Unboxing: có thể NPE nếu value == null.
}
```

Điểm quan trọng là phép **unboxing** từ `Integer` sang `int`. Phân tích từ bytecode có thể nhìn thao tác sau khi compiler hạ biểu thức xuống lời gọi tương ứng, trong khi source analyzer với type information cũng có thể hiểu ngữ nghĩa này.

Không được nói “bytecode luôn chính xác hơn source”: hai bên có ưu điểm khác nhau và **chất lượng kết quả phụ thuộc rule/engine**. Bytecode có thể mất comment và cấu trúc source, còn source-only không phải lúc nào cũng thấy implementation sinh sau compile.

### 3.4. Phân tích liên phương thức và taint

```java
static String normalize(String input) {
    return input == null ? "" : input.strip();
}

static void query(java.sql.Connection conn, String untrusted)
        throws java.sql.SQLException {
    String normalized = normalize(untrusted);
    String sql = "SELECT id FROM users WHERE name = '" + normalized + "'";
    try (java.sql.Statement statement = conn.createStatement()) {
        statement.executeQuery(sql);
    }
}
```

Nếu `untrusted` đến từ nguồn ngoài và `normalize` chỉ xử lý khoảng trắng, nó vẫn có thể ảnh hưởng cú pháp SQL. Một analyzer muốn phát hiện đường này cần mô hình quan hệ:

```text
source -> argument of normalize
       -> return value derived from argument
       -> SQL string concatenation
       -> Statement.executeQuery(String)
```

Cần hỏi **công cụ có thực sự theo luồng qua method hay không**, có summary `String.strip` và JDBC đúng không, cũng như phân biệt `Statement.executeQuery(String)` với giá trị được bind bằng `PreparedStatement`. Tên “taint analyzer” một mình chưa bảo đảm mọi đường liên phương thức hoặc mọi framework đều được hỗ trợ.

## 4. Bản đồ các công cụ Java theo nhóm nhiệm vụ

Đây là **bảng định hướng, không phải bảng xếp hạng**. Khả năng cụ thể, phiên bản Java được hỗ trợ, giấy phép, tích hợp IDE/CI, rule packs và đặc biệt là phân tích liên phương thức có thể thay đổi theo **phiên bản và chế độ triển khai**.

| Công cụ | Đầu vào/điểm tích hợp nổi bật | Mục tiêu thường phù hợp | Không nên mặc định |
| --- | --- | --- | --- |
| **Checkstyle** | Java source và kiểm tra token/AST theo quy tắc | Naming, imports, coding conventions, cấu trúc source | Chứng minh NPE, taint/security hoặc runtime correctness |
| **PMD** | Chủ yếu Java source với AST và các rule phân tích mã | Code smells, maintainability, một số bug patterns và security rules | Mọi rule có dataflow liên phương thức hoặc đủ models |
| **SpotBugs** | Bytecode `.class`/JAR cùng auxiliary classpath | Bug patterns của mã JVM đã biên dịch, API misuse, một số null/resource patterns | Quét toàn diện SQL injection hoặc mọi thư viện theo mặc định |
| **Error Prone** | Phân tích khi `javac` biên dịch Java | Compile-time bug checks, lỗi dùng Java API, phân tích có kiểu | Hoạt động trực tiếp trên JAR không source hoặc là taint engine đầy đủ |
| **NullAway** | Nullness checker tích hợp với Error Prone/javac, cần cấu hình phạm vi mã | Nullability thực dụng trên Java source đã tích hợp | Chứng minh nullness toàn bộ runtime khi thư viện chưa có hợp đồng |
| **Checker Framework** | Type-checking mở rộng trên Java source trong compile | Hợp đồng nullness và các type qualifier/kiểm tra chuyên biệt | Tự hiểu mọi API/annotation mà chưa thiết lập |
| **SonarQube** | Sonar scanner/analysis pipeline, Java source + semantic context và compiled classes khi yêu cầu | Bộ rule hỗn hợp, dashboard, quality profiles, quality gates | Bật server là tự động quét đủ source/bytecode |
| **CodeQL** | Trích xuất chương trình thành database, chạy query | Query cấu trúc và dataflow/taint, security/correctness trên phạm vi được hỗ trợ | Đọc một JAR độc lập là đủ thay cho quá trình extraction |
| **Semgrep** | Source-based scanning, rule pattern và các dạng taint theo engine/chế độ | Rules cụ thể, pattern, dataflow/security checks khi được hỗ trợ | Mọi rule taint tự động liên phương thức/toàn dự án |
| **SCA tools** | Dependency manifests, resolution graph, SBOM, metadata | Known vulnerabilities của dependency, policy/license inventory | Phát hiện trực tiếp NPE hoặc lỗi SQL ghép chuỗi do ứng dụng viết |

Các ví dụ về SCA gồm công cụ rà dependency/advisory và pipeline tạo/đọc SBOM. **SCA bổ trợ SAST**, không phải nhánh thay thế cho mọi loại lỗi trong mã.

### 4.1. Tại sao không thể chỉ đếm số lượng rule?

Một analyzer có thể chia mẫu null dereference thành các rule “definite”, “possible”, “return contract” khác nhau; một analyzer khác dùng một rule nhưng có vài loại evidence. Vì thế **1.000 rule không tự mạnh hơn 100 rule** nếu không xét mức bao phủ những thuộc tính cần bảo vệ.

Cần đánh giá chất lượng evidence theo **từng mục tiêu** và codebase, chứ không đo giá trị bằng số checkbox.

## 5. Checkstyle: khi mục tiêu là quy ước nguồn Java

### 5.1. Điểm phù hợp

Checkstyle thường hữu ích khi muốn kiểm tra:

- Tên lớp, phương thức, biến, hằng;
- Import, dấu ngoặc, quy tắc bố cục và một số cấu trúc cú pháp;
- Những quy ước đồng nhất giữa nhóm;
- Các rule tùy chỉnh dựa trên biểu diễn cây cú pháp của Java.

Ví dụ:

```java
class Customer_service {
    void Process() {
        System.out.println("ok");
    }
}
```

Một bộ quy ước có thể yêu cầu tên class kiểu `CustomerService` và tên method kiểu `process`. Đây là chính sách bảo trì; nó không chứng minh có lỗi runtime.

### 5.2. Điểm hạn chế

Nếu yêu cầu là “thành phần `CustomerService` không thể dereference null ở bất kỳ đường nào”, chọn Checkstyle naming rules không giải quyết thuộc tính ấy. Một cấu hình style báo `PASS` chỉ chứng minh các rule style được bật đã thỏa trên mã nguồn trong scope.

### 5.3. Khi nên chọn

Khi dự án muốn **feedback nhanh, ít chi phí, thống nhất coding conventions**, Checkstyle có thể bổ trợ formatter và code review. Cần quyết định rule nào bắt buộc (ví dụ cấu trúc dễ đọc) và rule nào chỉ mang tính sở thích để tránh tranh luận không đáng có trong CI.

## 6. PMD: cấu trúc mã, maintainability và một số bug patterns

PMD cung cấp các rule trên nguồn Java, phù hợp cho một số vấn đề như code smells, biểu thức dư, cấu trúc lặp lại, độ phức tạp và những mẫu sử dụng mã dễ gây lỗi.

### 6.1. Ví dụ dead assignment

```java
static int calculate() {
    int result = 1;
    result = 2;
    return result;
}
```

Phép gán đầu tiên có thể là **dead store**: giá trị `1` không bao giờ được đọc trước khi bị ghi đè. Đây là tín hiệu code smell hoặc dấu hiệu developer viết sai ý định. Nó không tự chứng minh chương trình sai nghiệp vụ nếu `2` mới là giá trị mong muốn.

### 6.2. Đừng đánh đồng mọi rule PMD với một dataflow theorem

Trong cùng công cụ có thể có rule khá cục bộ dựa AST, rule dùng thêm thông tin luồng dữ liệu, hoặc rule security dựa mẫu. Phải kiểm tra **rule cụ thể** để biết có phân tích heap, exception, taint source–sink hay liên phương thức không.

### 6.3. Đánh giá trước khi áp làm blocker

Một dự án legacy có nhiều mã cũ có thể bật PMD ở chế độ quan sát, đo những findings có thể hành động, rồi áp gate trên **new code**. Không nên đặt mọi maintainability warning ngang với lỗi bảo mật nghiêm trọng.

## 7. SpotBugs: khi đầu vào trọng tâm là bytecode JVM

SpotBugs được thiết kế để tìm bug patterns trong **compiled Java bytecode**, không phải đơn giản là một formatter của source. Cần có class files/JARs và auxiliary classpath phù hợp để phân tích kiểu và các lời gọi liên quan.

### 7.1. Ví dụ bug nhìn thấy qua ngữ nghĩa bytecode

```java
static boolean brokenComparison(String a, String b) {
    return a == b;  // So sánh danh tính tham chiếu, không phải nội dung.
}
```

Với mục tiêu so sánh nội dung `String`, `==` có thể sai ý định; rule về suspicious equality có thể tìm mẫu đáng review. Nhưng trong một số mã, so sánh identity là **cố ý**. Reviewer cần xác minh contract thực, không coi tất cả cảnh báo là lỗi chắc chắn.

### 7.2. Phân tích JAR không cần source gốc, nhưng vẫn cần ngữ cảnh

```text
Input available:
    app-core.jar
    library-a.jar (auxiliary classpath)
    runtime APIs

Analysis target:
    app-core.jar classes

Expected output:
    bug-pattern findings tied to classes/methods/bytecode
```

Không cần source Java để có thể kiểm tra nhiều bug patterns ở bytecode. Nhưng thiếu debug metadata có thể làm vị trí dòng nguồn kém chính xác; thiếu thư viện dẫn đến khó phân giải kiểu/đích gọi; một số đường động khó phân tích.

### 7.3. SpotBugs không tự là một taint/SCA solution hoàn chỉnh

Có các detector và plugin trong hệ sinh thái phục vụ mục tiêu bảo mật, chẳng hạn các rule thuộc hệ sinh thái **FindSecBugs**, nhưng phạm vi khả năng tùy rule và cấu hình. Không được diễn giải “chạy SpotBugs sạch” thành “đã chứng minh không có SQL injection hoặc thư viện có lỗ hổng đã biết”.

### 7.4. Khi nên chọn

Chọn SpotBugs khi codebase có **compiled classes/JAR**, muốn tìm các bug patterns trên artifact, hoặc muốn bổ trợ công cụ source-based bằng góc nhìn bytecode. Cần kiểm tra tương thích JDK/bytecode và phiên bản plugin trước khi áp gate.

## 8. Error Prone, NullAway và Checker Framework: phân tích trong lúc compile

### 8.1. Error Prone: bug checks có ngữ nghĩa javac

Error Prone tích hợp vào bước biên dịch `javac`, sử dụng thông tin kiểu và cây cú pháp đã được compiler xử lý để kiểm tra các mẫu lỗi Java. Điểm mạnh thường là **feedback ngay tại build** và thông tin semantic tốt cho rule kiểm tra API misuse.

```java
static boolean sameName(String a, String b) {
    return a == b; // Có thể sai nếu mong so sánh nội dung.
}
```

Một bug checker có thể đưa ra gợi ý về cách so sánh `String` theo contract, nhưng phải xét code context. Cùng biểu thức `==` không luôn sai khi mục tiêu là so sánh **identity**.

**Giới hạn chọn lựa:** Không thể đưa chỉ một JAR đã biên dịch vào `javac` plugin rồi mong nó phân tích lại thân source không còn. Cần tích hợp đúng build, compiler options và Java/JDK tương thích.

### 8.2. NullAway: chọn khi cần kiểm soát nullability thực dụng

NullAway thường được dùng như checker nullness tích hợp với Error Prone. Dự án phải xác định phạm vi source được áp dụng và các quy ước nullness/annotations tương ứng.

```java
static int unsafeLength(String value) {
    return value.length();
}
```

Nếu caller có thể truyền null, đây là rủi ro. Nhưng một checker nullness chỉ đưa kết luận hữu ích khi biết **hợp đồng tham số** (được phép null hay phải non-null), các caller và mô hình thư viện. Đừng tự suy ra mọi tham số kiểu `String` đều không null trong Java thông thường.

### 8.3. Checker Framework: hợp đồng kiểu rõ ràng

Checker Framework hỗ trợ các **pluggable type systems** trên Java, trong đó có những kiểu qualifier để kiểm tra nullness và những thuộc tính khác tùy checker được chọn/cấu hình.

Ví dụ về ý tưởng hợp đồng:

```java
// Minh họa: tên annotation tùy bộ checker được cấu hình.
@NonNull String normalize(@Nullable String raw);
```

**Không sao chép chú thích này vào dự án khi chưa xác định package/semantics của annotation**. Nó là ví dụ của hậu điều kiện `return != null` với input có thể null. Để bảo đảm, cần chứng minh body của phương thức và các call sites tuân hợp đồng được compiler/analyzer kiểm tra.

### 8.4. So sánh ba công cụ theo quyết định

| Nhu cầu | Hướng lựa chọn |
| --- | --- |
| Bắt các bug patterns phổ biến ngay khi `javac` chạy | Xem xét Error Prone |
| Bổ sung chính sách nullness trên phạm vi Java source đã chú thích/cấu hình | Xem xét NullAway |
| Cần hợp đồng kiểu giàu biểu đạt hoặc nhiều hệ qualifier cụ thể | Xem xét Checker Framework và checker phù hợp |
| Chỉ có compiled JAR không có source/build | Chọn hướng bytecode thay vì coi các checker compile-time là giải pháp trực tiếp |

**Không có nghĩa phải dùng tất cả cùng lúc.** Các checker có thể trùng nhóm cảnh báo; cần đánh giá effort cấu hình, độ chính xác, gánh nặng annotation và khả năng phối hợp trong build.

## 9. SonarQube: nền tảng quản lý chất lượng và rule profiles

SonarQube thường đóng vai trò **hệ thống tập trung** để nhận kết quả phân tích, quản lý issue, rule profile, quality gate và chất lượng theo thời gian. Phân tích mã Java được thực hiện thông qua scanner/analyzer tương ứng; **server/dashboard không tự phân tích một thư mục nếu không có job phù hợp**.

### 9.1. Đầu vào cần kiểm tra

Ở dự án Java, khả năng phân tích semantic có thể cần **compiled classes, dependencies/classpath** và thông tin build, tùy phiên bản/sản phẩm/thiết lập. Phải kiểm tra những file nào được scan, source/test classification và cảnh báo thiếu binary hoặc classpath.

### 9.2. Một quality gate không phải chứng minh tuyệt đối

```text
Example gate:
    no new high-impact findings in configured new-code scope
    AND required scanner job passed
```

Gate `PASS` nghĩa là **chính sách được cấu hình đã thỏa**; không có nghĩa:

- Mọi Java method/bytecode và dependency đều đã được kiểm tra;
- Mọi rule bảo mật có thể có đều được bật;
- Các lỗi tồn đọng trước baseline đã biến mất;
- Runtime permissions, secrets hoặc authorization chắc chắn đúng.

### 9.3. Khi nên chọn

Khi nhóm cần **quản trị nhiều rule và quality gate trên CI**, theo dõi tình trạng issue lâu dài và xây profile cho các module. Có thể vẫn cần công cụ bổ sung cho mục tiêu mà analyzer/rule set hiện tại chưa đủ chính xác hoặc chưa bao phủ.

## 10. CodeQL: khi câu hỏi cần query và luồng dữ liệu chuyên sâu

CodeQL biểu diễn dữ liệu chương trình trong một **database** để truy vấn thuộc tính cấu trúc, quan hệ gọi và những đường dataflow/taint theo mô hình query/library đã hỗ trợ. Với Java, việc tạo database thường liên quan quá trình **extraction** của project/build.

### 10.1. Ví dụ câu hỏi phù hợp

> “Có đường nào từ request parameter qua service/mapper tới vị trí xây SQL string bằng phép nối chuỗi trước khi gọi `Statement.executeQuery(String)` hay không?”

Đây là câu hỏi đòi hỏi:

```text
source modeling
    + call graph / method summaries
    + taint propagation
    + SQL sink semantics
    + branch and validation handling
    -> path evidence / alert
```

Một CodeQL query với dataflow/taint library và model phù hợp **có thể** kiểm tra loại thuộc tính đó. Không có nghĩa mọi query CodeQL đều phân tích taint hoặc mọi framework được mô hình sẵn.

### 10.2. Điều kiện cần trước khi tin kết quả

- Database trích xuất **đúng source/build revision** và module cần kiểm tra;
- Các dependency, JDK target và generated code quan trọng có đủ ngữ cảnh;
- Query suite có bao gồm luật mục tiêu;
- Source/sink/sanitizer models đúng API/version;
- Không bỏ qua extraction error, timeout hoặc đường chưa được mô hình.

### 10.3. Khi nào lựa chọn có giá trị?

Khi yêu cầu có **luồng liên phương thức phức tạp**, cần query có thể tùy chỉnh, hoặc muốn có path explanation có ý nghĩa để review các nguy cơ bảo mật. Phải tính chi phí tạo database và phân tích theo phạm vi; với một rule naming đơn giản, đây có thể không phải giải pháp kinh tế nhất.

## 11. Semgrep: khi cần rule source dễ phát triển và triển khai

Semgrep phù hợp với nhiều tình huống muốn dùng **mẫu mã nguồn** để tìm API usage nguy hiểm, patterns cụ thể của framework hoặc các luồng dữ liệu mà chế độ/engine của phiên bản hỗ trợ.

### 11.1. Pattern rule và taint rule là hai lớp khác

Ví dụ một pattern cục bộ có thể tìm các lời gọi:

```java
Runtime.getRuntime().exec(command);
```

Nhưng **chỉ phát hiện lời gọi `exec` không đủ** để kết luận có command injection. Cần biết `command` có được lấy từ nguồn không tin cậy, cách xử lý command, các API overload và điều kiện runtime.

Một rule taint có thể xem xét nguồn, propagation và sink thay vì chỉ tìm tên API, nhưng **phạm vi liên phương thức, cross-file và ngữ cảnh framework** phụ thuộc engine, cấu hình và sản phẩm; không được tự mặc định.

### 11.2. Khi nên chọn

Khi nhóm muốn tạo rule theo các API **nội bộ hoặc framework cụ thể**, quét source nhanh ở PR, và có test case để xác minh FP/TP. Với mục tiêu chứng minh thuộc tính trên nhiều lời gọi ảo và heap phức tạp, cần pilot thực tế để biết chế độ phân tích đang dùng có đáp ứng không.

## 12. SCA: khi mục tiêu là dependency, không phải lỗi source

Giả sử mã ứng dụng tự viết không có cảnh báo SQL injection, nhưng artifact chạy với một dependency có advisory bảo mật liên quan phiên bản đang dùng.

Hai câu hỏi này khác nhau:

1. **SAST:** Trong các đường mã và rules được quét, có mẫu lỗi/luồng nguy hiểm không?
2. **SCA:** Các dependency và phiên bản có nằm trong tập thành phần được biết có advisory/rủi ro/giấy phép cần quan tâm không?

Ví dụ đầu vào:

```text
Source-based analyzer:
    src/main/java, target/classes, relevant classpath

Dependency analysis:
    resolved dependency graph
    Maven POM / Gradle metadata
    lockfile and/or SBOM (if available)
    advisory sources
```

Một `pom.xml` hoặc file build khai báo phiên bản chưa chắc phản ánh **toàn bộ runtime dependency graph** cuối cùng khi có dependency chuyển tiếp, shading, optional dependency hay overrides. Cần kiểm tra version thực được resolution và artifact phát hành.

SCA phát hiện “dependency version có advisory” **không tự chứng minh đường khai thác thực sự tới được trong ứng dụng**; ngược lại `0 SCA alerts` không chứng minh mã ứng dụng không có NPE/authorization bugs. Hai nguồn bằng chứng bổ trợ nhau.

## 13. Tình huống thực hành 1: chỉ có JAR, không có Java source

### 13.1. Đề bài

Một nhóm được giao kiểm tra `billing-core.jar` và vài JAR dependency, nhưng không có repository source, không có build scripts đầy đủ. Mục tiêu:

- Tìm một số bug patterns runtime có thể nhìn được từ bytecode;
- Xác định dependency versions và các advisory liên quan;
- Cung cấp kết luận trung thực về phần không kiểm tra được.

### 13.2. Hướng lựa chọn

| Hạng mục | Cách tiếp cận |
| --- | --- |
| Correctness/bug patterns trên class files | Dùng công cụ bytecode như SpotBugs nếu đọc được bytecode target |
| Phân giải lời gọi và class hierarchy | Bổ sung auxiliary classpath/JDK phù hợp |
| Dependency known-vulnerability inventory | SCA/SBOM hoặc metadata thực có sẵn |
| Style/naming ở mức source | Không coi source-only style tool là lựa chọn chính nếu không có source |
| Dataflow phức tạp | Chỉ khẳng định khi đã biết tool/rule hỗ trợ qua bytecode và models cần thiết |

### 13.3. Giới hạn phải viết vào báo cáo

```text
Targets analyzed: billing-core.jar classes
Supporting context: selected dependencies and JDK
Unavailable: original source, build-level generated-source provenance
Known limits: runtime configuration, reflection/plugin loading,
              native components, unknown library effects
```

Không được suy ra “100% ứng dụng an toàn” vì một bộ bytecode bug patterns có `0 high findings`. Mục tiêu kiểm tra source style có thể **không thực hiện được** khi thiếu source gốc.

## 14. Tình huống thực hành 2: Java REST API có source và CI

### 14.1. Đề bài

Dịch vụ xử lý khách hàng dùng Java, JDBC, HTTP framework và nhiều mapper do generator tạo. Mục tiêu:

1. Quy ước source thống nhất;
2. Không có NPE rõ ràng trong code production;
3. Giảm SQL injection và lộ secret qua log;
4. Không để connection/stream bị bỏ quên;
5. Kiểm kê dependency có advisory;
6. Thực thi gate trên PR và có quét sâu định kỳ.

### 14.2. Không nên chọn đúng một công cụ vì tên “All-in-one”

Một cách ghép **ví dụ**, chưa phải cấu hình bắt buộc:

| Nhu cầu | Nhóm công cụ nên pilot | Cách xác minh |
| --- | --- | --- |
| Style/import/naming | Checkstyle hoặc cấu hình style phù hợp | Mẫu vi phạm rõ, ít tranh luận |
| Maintainability/API smells | PMD/Sonar rules tương ứng | Review false positives theo tập mã |
| Compile-time Java bug checks | Error Prone | Kiểm tra tích hợp javac và JDK target |
| Nullness contracts | NullAway/Checker Framework hoặc nullability analyzer có models | Positive/negative null tests, caller obligations |
| Bytecode bug patterns | SpotBugs | Có đủ class files và auxiliary classpath |
| SQL taint/security | CodeQL/Semgrep/Sonar security rules hoặc engine khác hỗ trợ mục tiêu | Test đường source → generated mapper → JDBC sink |
| Known-vulnerable dependencies | SCA/SBOM/advisory pipeline | Đối chiếu resolved runtime artifacts |

Không cần chạy tất cả các công cụ trên mọi PR. Có thể chọn tập nhỏ nhất **đủ mục tiêu và vận hành được**, rồi bổ sung nếu phát hiện khoảng trống bằng chứng.

### 14.3. Luồng dữ liệu qua generated code

```mermaid
flowchart TD
    A["HTTP parameter<br/>untrusted source"] --> B["Controller"]
    B --> C["Application service"]
    C --> D["Generated mapper"]
    D --> E["Repository/SQL construction"]
    E --> F["JDBC Statement or PreparedStatement"]
    G["Library models + call graph"] -. "giải thích behavior" .-> D
    G -. "JDBC source/sink semantics" .-> F
```

Nếu rule chỉ nhận input source nhưng **không theo được mapper**, nó có thể bỏ sót đường taint. Nếu tool không phân biệt `PreparedStatement.setString` là **giá trị được bind** với `Statement.executeQuery(String)` nhận **SQL text**, nó có thể báo sai.

### 14.4. Hai cách viết truy vấn cho hai thuộc tính khác nhau

```java
static void unsafe(Connection connection, String raw)
        throws SQLException {
    String sql = "SELECT id FROM customers WHERE name = '" + raw + "'";
    try (Statement stmt = connection.createStatement()) {
        stmt.executeQuery(sql);
    }
}
```

Nếu `raw` do người dùng kiểm soát, đây là trường hợp taint tới SQL syntax cần kiểm tra.

```java
static void bound(Connection connection, String raw)
        throws SQLException {
    String sql = "SELECT id FROM customers WHERE name = ?";
    try (PreparedStatement stmt = connection.prepareStatement(sql)) {
        stmt.setString(1, raw);
        stmt.executeQuery();
    }
}
```

Trong ví dụ thứ hai, `raw` vẫn không tin cậy nhưng được bind ở **vị trí giá trị SQL**, không tự làm thay đổi cú pháp câu lệnh. Cả hai method giả định có `import java.sql.*` hoặc các import tương ứng và được gọi trong lớp Java; vấn đề về quyền người dùng vẫn phải kiểm tra **riêng**.

### 14.5. Từ dữ liệu có sẵn đến lộ trình chạy

```text
Java source + compile classpath
    -> source/static rules and javac bug checks

Production classes + runtime classpath
    -> selected bytecode bug-pattern analysis

Full source/build extraction + models
    -> dataflow/taint security analysis

Resolved dependency inventory
    -> SCA/advisory evaluation

All reports + scope + triage
    -> CI quality gate and backlog
```

Đây là **luồng tổ chức chứng cứ**, không phải cách một công cụ duy nhất mặc nhiên hoạt động.

## 15. Tình huống thực hành 3: thư viện Java công khai và API contracts

Một thư viện Java được nhiều ứng dụng khác nhau gọi, có thể không hề có HTTP endpoint nhưng phải duy trì contract rõ ràng.

### 15.1. Các câu hỏi nên ưu tiên

- Caller truyền null có được không? Có dùng annotation được checker hỗ trợ?
- Giá trị trả có thể null hoặc `Optional.empty()` không?
- Phương thức có ném ngoại lệ đã mô tả không?
- Một mutable object có bị sửa qua alias khi caller không mong đợi?
- `equals`/`hashCode` và việc sử dụng collection có nhất quán?
- Các tài nguyên mà caller truyền vào thuộc quyền đóng của ai?

### 15.2. Ví dụ contract dễ mô hình sai

```java
static String label(String input, String fallback) {
    return java.util.Optional.ofNullable(input).orElse(fallback);
}
```

Nếu cả `input` và `fallback` null, kết quả có thể null. Một mô hình “`Optional.orElse` luôn non-null” sẽ tạo **false negative** ở caller gọi `label(...).length()`.

Ở bài toán này, một checker về nullness/hợp đồng có thể đem lại giá trị lớn hơn một rule chỉ tìm HTTP SQL injection vì thư viện không có entry point tương ứng. Nhưng nếu SDK có các API tạo SQL hoặc shell command, vẫn cần xét những rủi ro đó theo chức năng thật.

### 15.3. Lựa chọn công cụ theo mục tiêu, không theo ngôn ngữ đơn thuần

| Mục tiêu | Lựa chọn để đánh giá |
| --- | --- |
| API nullness contract được kiểm tra khi compile | NullAway/Checker Framework hoặc checker tương đương |
| Bug checks khi compile | Error Prone |
| API misuse/bug patterns trên artifact phân phối | SpotBugs |
| Quy ước public API/source | Checkstyle/PMD rules phù hợp |
| Dependency policy cho artifact | SCA và kiểm kê versions |

Đừng gán `@NonNull` chỉ để làm công cụ im lặng; phải chứng minh body/implementation thực sự thỏa hợp đồng. Một annotation không tự tạo runtime validation nếu framework không áp dụng.

## 16. Tình huống thực hành 4: phân tích những giới hạn của rule

### 16.1. Một cảnh báo NPE có thể là false positive

```java
static int safeByCorrelation(boolean enabled) {
    String s = null;
    if (enabled) {
        s = "ok";
    }
    if (enabled) {
        return s.length();
    }
    return 0;
}
```

Trên đường tới `s.length()`, `enabled` chắc chắn true nên nhánh trước đã gán `"ok"`. Một phân tích gộp trạng thái quá sớm có thể coi `s=MAYBE_NULL` và báo dư. Đây là ví dụ vì sao một tool có rule nullness **không tự bằng** một bằng chứng hoàn hảo cho mọi đường.

### 16.2. Một cảnh báo mất đi có thể là false negative

```java
static int afterPlugin(Box box, Plugin plugin) {
    java.util.Objects.requireNonNull(box);
    java.util.Objects.requireNonNull(box.label);
    plugin.update(box);  // Có thể gán box.label = null.
    return box.label.length();
}
```

Nếu analyzer không thấy implementation của `Plugin.update` và tự coi đó là **no-op**, nó có thể bỏ sót NPE. Ngược lại, nếu nó giả định mọi plugin đều có thể ghi `label`, một runtime chỉ dùng plugin không ghi trường có thể phát sinh cảnh báo dư.

**Dữ liệu cần thiết:** tập callee runtime, summary về heap effects, classpath, alias và đường lỗi. Chọn tool chỉ dựa vào “có rule NPE” bỏ qua phần khó nhất.

### 16.3. Test corpus phải có TP và FP

| Test mẫu | Thuộc tính | Kỳ vọng lý tưởng trong phạm vi cam kết |
| --- | --- | --- |
| Gán `s=null` rồi `s.length()` ở đường reachable | NPE | Phát hiện |
| Guard `if(s==null) return`, sau đó `s.length()` | NPE | Không báo dư tại điểm dùng |
| Hai nhánh cùng điều kiện `enabled` như trên | Path precision | Không báo FP nếu tool cam kết giữ tương quan |
| `input.strip()` rồi ghép trực tiếp vào SQL | Taint propagation | Giữ nguồn qua phép biến đổi |
| `PreparedStatement.setString` vào placeholder cố định | SQL injection policy | Không coi bind value là ghép cú pháp |
| `Plugin.update` ghi `box.label=null` | Heap effects | Không coi unknown call là vô hại |
| Stream không được đóng trên đường ngoại lệ | Resource | Cảnh báo khi rule có mô hình đường đó |

Một rule không cam kết liên phương thức không nhất thiết phải vượt test liên phương thức; kết quả đó phải được ghi là **giới hạn khả năng**, không tự bẻ thành “PASS an toàn”.

## 17. Maven và Gradle: cùng thuộc tính nhưng điểm tích hợp khác nhau

### 17.1. Trước khi cấu hình plugin, xác nhận các nguồn

Với cách tổ chức Java thường gặp:

```text
src/main/java          production source
src/test/java          test source
build/classes/java/main / target/classes      compiled production classes
build/classes/java/test / target/test-classes test classes
build/generated/... / target/generated-sources/...  generated source
Maven/Gradle dependency resolution graph      library inputs
```

Đây là **quy ước**, không phải bảo đảm cho mọi multi-module build. Các module tùy biến có thể có source roots/source sets khác.

### 17.2. Ví dụ Gradle Groovy DSL: kích hoạt hai nhóm source rules

```groovy
plugins {
    id 'java'
    id 'checkstyle'
    id 'pmd'
}

// Cần bổ sung rule config, phiên bản, policies và nguồn phù hợp
// cho dự án thực tế trước khi xem đây là gate hoàn chỉnh.
```

Các plugin nêu trên là lựa chọn quen thuộc cho source style và static rules, nhưng **đoạn cấu hình không kích hoạt** SpotBugs, Error Prone, CodeQL hay SCA. Mỗi công cụ khác cần bước tích hợp riêng tương ứng với phiên bản build.

Các task như `checkstyleMain`, `checkstyleTest` hoặc `pmdMain`, `pmdTest` là những tên thường gặp với Gradle Java plugin tương ứng; cần kiểm tra task graph thực tế thay vì dựa vào tên khi dự án có custom source sets.

### 17.3. Maven: lifecycle không phải danh sách toàn bộ SAST

```text
mvn test
mvn verify
```

Maven thực thi các phase và plugin đã được cấu hình. Một lần `mvn verify` thành công **không tự chứng minh** Checkstyle, PMD, SpotBugs, CodeQL, Semgrep, SCA hoặc NullAway đã chạy.

Nếu dùng bytecode scanner, cần chạy **sau khi class files tồn tại** và cung cấp auxiliary classpath thích hợp. Nếu dùng checker tích hợp `javac`, phải cấu hình trong **bước compile** và xác minh compiler/plugin tương thích.

### 17.4. Cấu trúc pipeline minh họa

```text
1. Resolve dependencies and JDK
2. Generate required production sources
3. Compile production classes
4. Run source / javac / bytecode analyses as configured
5. Compile and run tests
6. Run security dataflow scans or deeper scheduled scans
7. Perform SCA on resolved dependency inventory
8. Import results with tool/rule metadata
9. Triage findings and evaluate quality gate
```

Thứ tự cụ thể phụ thuộc từng analyzer: một số chạy **ngay trong compile**, một số cần build database, một số kiểm tra source trước khi compile. Vì vậy pipeline trên là **sơ đồ logic**, không phải thứ tự task bắt buộc của mọi project.

## 18. Những tiêu chí so sánh công cụ trước khi quyết định

Nên pilot trên **chính codebase** của dự án, không chỉ dựa vào trang giới thiệu sản phẩm.

### 18.1. Câu hỏi về thuộc tính và bằng chứng

- Tool có rule **thực sự tương ứng** với mục tiêu không?
- Detector là AST pattern, CFG/dataflow, symbolic, taint, type checker hay bytecode pattern?
- Có đường giải thích từ source tới sink hoặc trạng thái lỗi không?
- Có hiểu exceptional paths, alias/heap, call graph, reflection, concurrency trong phạm vi yêu cầu không?
- Có phân biệt validator, sanitizer và API bind giá trị đúng ngữ cảnh không?

### 18.2. Câu hỏi về đầu vào và môi trường

- Analyzer cần source, classes, JARs, build log/database hay dependency graph?
- Project dùng Java/JDK và bytecode target phiên bản nào?
- Annotation processors và generated source đã có mặt ở thời điểm scan chưa?
- Test source, runtime dependencies và third-party library bodies có được dùng làm target hoặc context?
- Tool có hỗ trợ framework/các API custom của dự án bằng summary/rule không?

### 18.3. Câu hỏi về vận hành

| Tiêu chí | Cách đo/câu hỏi |
| --- | --- |
| **True positives** | Có phát hiện bộ lỗi đã được chứng minh không? |
| **False positives** | Bao nhiêu cảnh báo có đường giả/contract hiểu sai? |
| **False negatives** | Có bỏ sót lỗi thật trong tập kiểm tra độc lập không? |
| **Thời gian chạy** | Mất bao nhiêu trên PR, full scan, quét theo module? |
| **Bộ nhớ/timeout** | Có hết RAM, path cutoff, unknown mà không báo rõ không? |
| **Actionability** | Reviewer hiểu được đường gây lỗi và gợi ý sửa không? |
| **IDE/build/CI** | Tích hợp có tái hiện được, báo lỗi đúng thời điểm không? |
| **Reporting** | Có rule IDs, source location, trace, suppression, SARIF/API hoặc report export phù hợp? |
| **Versioning** | Có khóa tool, rule pack, model, profile và JDK để chạy lại không? |
| **Quản trị** | Giấy phép, cập nhật, hỗ trợ plugin và chi phí vận hành có phù hợp không? |

### 18.4. Đừng đọc sai precision và recall

Với một tập lỗi có ground truth:

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

Nếu pilot xác minh 60 findings, trong đó 45 đúng và 15 dư, thì **precision trên tập đó** là `45/60 = 75%`. Chưa thể tính recall nếu không có số lỗi thật **bị bỏ sót**. Không được nói tool tìm “75% mọi lỗi của dự án” chỉ từ precision.

### 18.5. Phân biệt severity, rank và confidence giữa các công cụ

Một warning `HIGH` trong tool A không mặc nhiên ngang `Priority 1` trong tool B hoặc `Rank 5` của tool C. Một số trường mô tả tác động, số khác là priority mặc định của rule, độ tin cậy hoặc điểm xếp thứ tự riêng.

**Giữ dữ liệu nguồn và version**, rồi mới xây mapping nội bộ cho quy trình triage. Đừng so số rank liên công cụ như thể chúng cùng một thang.

## 19. Thiết kế quality gate khi dùng nhiều công cụ

### 19.1. Ba loại kết quả không được gộp bừa

```text
SCAN STATUS:
    completed / partial / failed / timeout

FINDINGS:
    rule ID, location, impact, evidence, review status

POLICY DECISION:
    pass / block / needs review / waiver
```

Một scan bị lỗi resolution nhưng không có finding **không tương đương** “phần mềm đã được chứng minh sạch lỗi”. Nếu chính sách yêu cầu quét module thanh toán mà module này bị skip, gate nên phản ánh **incomplete coverage** thay vì dựa duy nhất vào số cảnh báo.

### 19.2. Ví dụ chất lượng gate minh họa

```text
Gate PASS only if:
    all required scan jobs completed successfully
    AND required production targets were available
    AND unresolved/timeout policy is satisfied
    AND no new confirmed critical finding remains unhandled
    AND other required findings have review or approved waiver
```

Đây là **pseudopolicy**, không phải định dạng native của SonarQube, Gradle, GitHub Actions hay một hệ thống khác. Phải chuyển thành cấu hình và workflow thực tế.

### 19.3. Baseline để triển khai trong codebase cũ

Một dự án legacy có thể có hàng nghìn cảnh báo. Cách tiếp cận:

1. Lưu baseline gắn với revision/tool/rule version cụ thể.
2. Triage các vấn đề cũ có impact cao, không tự chấp nhận tất cả.
3. Chặn **lỗi mới** thuộc lớp yêu cầu, giữ backlog cũ có owner.
4. Rà baseline khi nâng công cụ, đổi rule ID/model hoặc thay scope.
5. Duy trì quét sâu để phát hiện ảnh hưởng qua code cũ mà diff-only scan có thể bỏ qua.

### 19.4. Suppression và waiver khác nhau

- **False positive được chứng minh:** sửa model/rule, hoặc suppress **hẹp**, có bằng chứng.
- **Rủi ro thật được chấp nhận tạm:** waiver có owner, người phê duyệt, điều kiện, thời hạn và biện pháp bù.
- **Rule không áp dụng:** exclude theo scope và lý do đã review.
- **Chưa phân tích đủ:** ghi unknown/incomplete, không gán nhãn FP chỉ để gate xanh.

## 20. Lộ trình lựa chọn một bộ công cụ tối thiểu nhưng có ý nghĩa

Một cách triển khai nhiều bước:

```mermaid
flowchart TD
    A["Xác định quality/security goals"] --> B["Liệt kê source, bytecode, dependency inputs"]
    B --> C["Chọn rule/tool candidates theo property"]
    C --> D["Pilot: TP, FP, FN, scope, cost"]
    D --> E{"Có bằng chứng đủ dùng?"}
    E -->|"Không"| F["Sửa classpath, models, rules hoặc đổi tool"]
    F --> D
    E -->|"Có"| G["Thiết kế profiles: IDE / Build / CI / Deep"]
    G --> H["Gate + baseline + triage ownership"]
    H --> I["Quản lý version và đo hiệu quả"]
    I --> C
```

### Bước 1. Chốt 3–5 mục tiêu quan trọng

Ví dụ với backend có database: tránh injection, giảm NPE có tác động, đảm bảo đóng tài nguyên, kiểm soát dependency đã biết có advisory, duy trì code review dễ hiểu.

### Bước 2. Tìm loại đầu vào thật sự có sẵn

Không giả định có source khi chỉ được cung cấp JAR. Không giả định mọi generated implementation đều nằm trong folder `src/main/java`.

### Bước 3. Chọn ít công cụ nhưng đủ loại bằng chứng

Một project có thể chỉ cần một source checker, một bytecode/compile-time correctness checker, một công cụ security dataflow cho đường quan trọng và SCA; không cần số lượng cố định cho mọi tổ chức.

### Bước 4. Thử bằng ví dụ đúng/sai đã biết

Có cases NPE thật, NPE FP do guard, SQL nối chuỗi và SQL bind, resource leak trên exceptional paths, dependency được xác định version. Kiểm tra report có đủ trace, không chỉ màu cảnh báo.

### Bước 5. Chọn cadence theo chi phí

Luật nhẹ ở IDE/PR; luật cần nhiều RAM/đường liên phương thức ở mainline/nightly/release nếu phù hợp yêu cầu rủi ro. Các rủi ro nghiêm trọng không được bỏ mặc chỉ vì quét sâu chạy ngoài PR.

### Bước 6. Duy trì tính tái hiện

Khóa hoặc ghi phiên bản Java, tool, rule packs, classpath, models, profile và application revision. Khi kết quả thay đổi, xác định có phải do code hay do phép kiểm tra.

## 21. Bài tập thực hành có đáp án

### Bài 1. Chỉ có bytecode

Nhóm được giao một file JAR đã biên dịch, không có source. Họ muốn tìm bug patterns như dùng API sai và một số trường hợp null/resource.

**Câu hỏi:** Nên pilot công cụ nào trước và cần thêm đầu vào nào?

**Đáp án:** Nên pilot **bytecode analyzer** như SpotBugs với class/JAR target và classpath/JDK phụ thuộc phù hợp. Source-only style checker không phải lựa chọn đầu tiên khi không có source. Cần xem rule cụ thể và coverage; không suy từ kết quả bytecode `PASS` rằng toàn bộ bảo mật đã được chứng minh.

### Bài 2. Quy ước tên và import

Một đội Java muốn nhất quán class naming, import và quy ước dấu ngoặc ở PR.

**Câu hỏi:** Có cần chạy symbolic execution hay taint analysis toàn dự án không?

**Đáp án:** Không vì mục tiêu ấy. Có thể dùng Checkstyle hoặc công cụ source/style tương đương. Các rule cấu trúc AST thường trực tiếp, nhẹ hơn và dễ giải thích. Nếu dự án còn mục tiêu security khác, phải bổ sung công cụ phù hợp thay vì suy style checker đủ dùng.

### Bài 3. Java source có JDK nhưng thiếu dependency

Analyzer báo `unresolved class` cho service client, sau đó không có findings nào.

**Câu hỏi:** Có nên coi đây là bằng chứng ứng dụng an toàn không?

**Đáp án:** Không. Thiếu classpath/type resolution có thể làm mất đường dataflow và call graph, hoặc tạo false positive. Cần bổ sung dependency/version và chạy lại, hoặc báo scope incomplete theo chính sách.

### Bài 4. Nullness annotation

Thư viện công bố `@NonNull` cho method return, nhưng một implementation trả `null`.

**Câu hỏi:** Vì sao chỉ chọn checker tin annotation chưa đủ?

**Đáp án:** Annotation là **hợp đồng**; nếu implementation vi phạm và không có runtime check, caller vẫn có thể NPE. Cần kiểm tra conformance, call graph và phiên bản. Một hợp đồng sai được tin tuyệt đối có thể tạo false negative.

### Bài 5. SQL taint xuyên mapper

HTTP input đi qua controller → mapper generated → repository rồi bị nối trực tiếp vào SQL text.

**Câu hỏi:** Khi chọn tool bảo mật cần kiểm thử gì?

**Đáp án:** Phải thử mô hình source/sink, khả năng phân tích qua method và generated mapper, cách lan truyền taint, JDBC API semantics và những lớp/đường chưa phân giải. Nếu tool chỉ báo method invocation cục bộ mà không theo luồng, đừng xem nó tương đương phân tích taint liên phương thức.

### Bài 6. PreparedStatement và cảnh báo sai

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, untrustedName);
    ps.executeQuery();
}
```

**Câu hỏi:** Nếu rule báo “untrusted input được ghép vào SQL syntax”, cần kiểm tra gì?

**Đáp án:** Trong ví dụ, SQL text cố định có placeholder và `untrustedName` được **bind ở vị trí giá trị**, không ghép thành cú pháp. Rule/SQL sink model có thể sai. Không vì thế mà kết luận quyền truy cập hoặc business validation đã đúng.

### Bài 7. Maven verify xanh

Một project chạy `mvn verify` thành công nhưng không thấy log scanner, không có cấu hình plugin phân tích tĩnh được xác minh.

**Câu hỏi:** Có thể ghi “đã chạy toàn bộ static analysis” không?

**Đáp án:** Không. Lifecycle chỉ chạy những goals/plugins được cấu hình; cần kiểm tra execution, logs, inputs, rule profile và exit status. Build success không phải bằng chứng SAST/SCA đã hoàn tất.

### Bài 8. Compiler-integrated vs bytecode

Nhóm muốn phát hiện bug API misuse **ngay khi compile Java source**, còn một bộ phận khác chỉ nhận JAR phát hành.

**Câu hỏi:** Vì sao không nên áp cùng một công cụ/đầu vào cho hai nhóm?

**Đáp án:** Nhóm compile có thể đánh giá Error Prone hoặc checker dựa javac để dùng type information và phát hiện sớm. Nhóm JAR nên dùng công cụ đọc bytecode; không có source thì compiler plugin không tự phân tích lại được thân mã. Hai kết quả có thể bổ trợ nhưng không thay thế nhau hoàn toàn.

### Bài 9. Dependency advisory và NPE

SCA báo một JAR có advisory; SpotBugs không báo NPE nào trong app.

**Câu hỏi:** Hai kết quả có mâu thuẫn không?

**Đáp án:** Không. SCA đánh giá thành phần/version và known advisories; SpotBugs kiểm tra bug patterns ở bytecode. Không có NPE finding không bác bỏ advisory, và advisory không tự chứng minh có NPE ở ứng dụng.

### Bài 10. Khả năng của một rule Semgrep

Một rule chỉ so khớp `Runtime.getRuntime().exec(...)` trong source và báo “command injection”.

**Câu hỏi:** Cần thêm bằng chứng nào để kết luận có đường injection thực?

**Đáp án:** Cần xác định đối số lệnh đến từ nguồn không tin cậy hay không, cách lệnh được xây, overload/API và đường tới lời gọi có khả thi không. Một pattern API nguy hiểm là **dấu hiệu cần review**, không tự là chứng minh khai thác.

### Bài 11. Sonar quality gate PASS

Sonar dashboard hiển thị `PASS` cho phần new code, nhưng security issues ở code cũ còn tồn đọng và một module bị exclude.

**Câu hỏi:** Có thể nói mọi lỗi security đã biến mất không?

**Đáp án:** Không. Gate chỉ đánh giá điều kiện/profile/new-code scope được cấu hình. Cần theo dõi issues cũ, module excluded, rule coverage và phần không phân tích.

### Bài 12. Chọn tool cho thư viện Java công khai

Thư viện cần kiểm tra contract nullness và khả năng caller dùng API sai; nó không trực tiếp nhận HTTP request.

**Câu hỏi:** Những công cụ/kiểu phân tích nào nên được ưu tiên?

**Đáp án:** Xem xét checker nullness/type contracts (ví dụ NullAway/Checker Framework khi phù hợp), compile-time bug checks như Error Prone và các bytecode/API misuse rules. Không cần đặt SQL injection HTTP rule làm trọng tâm nếu không có nguồn/sink đó, nhưng vẫn rà các rủi ro đúng chức năng thực.

### Bài 13. Precision và recall

Pilot xác minh 80 findings, trong đó 60 đúng và 20 sai. Nhóm không có bộ lỗi đã biết bị bỏ sót.

**Câu hỏi:** Tính được chỉ số nào?

**Đáp án:** Precision trên tập xác minh là `60/(60+20)=75%`. Chưa tính được recall vì không biết `FN`. Nếu tập 80 findings không đại diện thì không được suy rộng precision này cho mọi rule/mọi module.

### Bài 14. FP do mất tương quan

```java
static int safe(boolean ok) {
    String text = null;
    if (ok) text = "hello";
    if (ok) return text.length();
    return 0;
}
```

**Câu hỏi:** Nếu analyzer báo possible NPE tại `text.length()`, giải thích gì?

**Đáp án:** Đường tới `length()` bắt buộc `ok == true`, do đó lệnh `if` trước đã gán literal non-null. Finding có thể là false positive do hợp nhánh/mất quan hệ. Cần chứng minh theo CFG và cân nhắc khả năng phân tích của rule, không tắt toàn bộ NPE rules.

### Bài 15. Generated source và luật style

Một generator tạo hàng nghìn lớp Java và xuất hiện nhiều lỗi naming. Nhóm muốn exclude toàn bộ generated classes khỏi mọi phân tích.

**Câu hỏi:** Có rủi ro gì và thay thế tốt hơn?

**Đáp án:** Không hiển thị style warnings ở output generated có thể hợp lý, nhưng loại generated code khỏi **dataflow/call graph context** có thể làm mất quan hệ null/taint đi qua mapper. Có thể exclude reporting style trong khi giữ body/summary cho correctness/security theo khả năng công cụ.

### Bài 16. CI nhanh và quét sâu

Một taint analyzer liên phương thức có nhiều giá trị nhưng quét toàn bộ mất quá lâu cho mỗi PR.

**Câu hỏi:** Có thể thiết kế chiến lược nào không đánh đổi toàn bộ bảo mật?

**Đáp án:** Chạy rules nhẹ ở IDE/PR, phân tích sâu theo module/risk hoặc trên mainline/nightly/release, cache/summaries nếu tool hỗ trợ; định nghĩa thời điểm phải hoàn tất quét sâu trước khi phát hành. Ghi rõ coverage và không coi quét nhẹ xanh là chứng minh các đường chưa được kiểm tra an toàn.

## 22. Checklist chọn công cụ trước khi mua hoặc cấu hình

1. **Property:** Cần kiểm tra style, correctness, nullness, taint, resource, concurrency hay dependency risk?
2. **Input:** Có Java source, compiled bytecode, đầy đủ classpath, generated sources, build extraction hay chỉ JAR?
3. **Rule relevance:** Rule thật có tương ứng thuộc tính cần bảo vệ hay chỉ cùng từ khóa?
4. **Semantics:** Có phân biệt overload, normal/exceptional paths, nullability, field/alias và dynamic dispatch không?
5. **Dataflow depth:** Có theo source–sink xuyên phương thức, thư viện và generated mapper không?
6. **Library models:** Có JDK/framework/API contracts và sanitizer context đúng phiên bản không?
7. **Scope:** Production/test/generated/dependencies nào là targets, context hay bị exclude?
8. **Evidence:** Cảnh báo có vị trí, trace, model assumptions và cách xác minh không?
9. **TP/FP/FN:** Có bộ test positive/negative cho chính project không?
10. **Cost:** Thời gian, bộ nhớ, timeout và chi phí triage có phù hợp cadence?
11. **Tool integration:** IDE, compiler, Maven/Gradle, CI và report export có hoạt động theo phiên bản đang dùng không?
12. **Dependency risk:** SCA/SBOM đã được xử lý như nguồn bằng chứng bổ trợ chưa?
13. **Reproducibility:** Có ghi tool/rule/model/JDK/config/application revisions không?
14. **Policy:** Gate, baseline, suppression và risk waiver có owner và tiêu chí minh bạch không?
15. **Limitations:** `PASS` có được phát biểu đúng phạm vi, với timeout/unknown/skips riêng không?

## 23. Tổng kết

1. **Bước chọn đầu tiên là thuộc tính cần kiểm tra**, không phải nhãn sản phẩm. Style, runtime correctness, contracts, taint và dependency advisories là những bài toán khác nhau.
2. **Đầu vào quyết định phương tiện**: source AST, javac/type semantics, class/JAR bytecode, extracted database và dependency metadata có sức mạnh/giới hạn khác nhau.
3. **Checkstyle và nhiều rule PMD** phù hợp cho quy ước nguồn và code smells; **SpotBugs** thiên về bug patterns trên bytecode.
4. **Error Prone, NullAway, Checker Framework** được cân nhắc khi có Java source và môi trường compiler phù hợp, đặc biệt cho bug checks và hợp đồng nullness/type.
5. **SonarQube** có giá trị ở quản trị rule/profile/quality gate; **CodeQL và Semgrep** có thể phục vụ những truy vấn/pattern/dataflow bảo mật theo khả năng, chế độ và phiên bản cụ thể.
6. **SCA** đánh giá dependency/version/advisory, không thay thế SAST để phân tích nullability, SQL concatenation hay logic nghiệp vụ.
7. **Cùng tên rule không bảo đảm cùng độ chính xác**: call graph, alias, library models, path sensitivity, exception, generated code và timeout ảnh hưởng FP/FN.
8. **Một bộ công cụ kết hợp** thường hữu ích hơn một công cụ đa năng dùng sai mục đích, nhưng phải pilot trên codebase thực và tránh tích hợp dư thừa.
9. **IDE/build/CI** cần chọn cadence phù hợp chi phí, giữ analysis context đầy đủ cho các đường quan trọng và lưu raw metadata khi tổng hợp findings.
10. **Kết quả xanh chỉ có giá trị trong scope**, rule set, phiên bản và giả định đã xác minh; không biến `0 issues` thành lời bảo đảm toàn hệ thống an toàn.

**Kết luận:** Lựa chọn công cụ phân tích tĩnh Java là bài toán **ghép đúng câu hỏi với đúng dữ liệu và đúng loại bằng chứng**. Hãy hỏi “muốn kiểm tra thuộc tính gì?”, “có source, bytecode hay dependency metadata?”, “engine có hiểu những lời gọi, đường dữ liệu và mô hình thư viện quan trọng không?”, rồi mới chọn và kết hợp công cụ. Cách tiếp cận ấy giúp phát hiện lỗi thật, giảm false positive, tránh bỏ sót do quét sai phạm vi và xây quy trình IDE, build, CI có thể giải thích và kiểm toán.
