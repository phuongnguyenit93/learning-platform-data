# Phân biệt luật, bộ phát hiện, mẫu lỗi và phiên bản triển khai

Trong một báo cáo phân tích tĩnh Java, người học thường thấy một dòng cảnh báo như “có thể dereference `null`”, kèm **mã luật**, **mức độ nghiêm trọng**, **tên công cụ** và **vị trí mã nguồn**. Rất dễ coi tất cả những yếu tố đó là một thứ: “luật của công cụ”. Trên thực tế, cần phân biệt ít nhất bốn khái niệm:

1. **Mẫu lỗi** (*bug pattern*): kiểu sai sót hoặc tình huống đáng ngờ trong chương trình.
2. **Luật** (*rule*): phát biểu có thể kiểm tra về một thuộc tính, chính sách hoặc điều kiện vi phạm.
3. **Bộ phát hiện** (*detector*): thuật toán/cấu phần thực thi việc tìm bằng chứng vi phạm luật.
4. **Phiên bản triển khai** (*implementation version*): một bản cụ thể của mã detector, engine, mô hình thư viện và quy tắc liên quan.

Bốn khái niệm có liên hệ nhưng **không đồng nhất**. Một mẫu lỗi có thể được nhiều luật kiểm tra; nhiều detector có thể phát hiện cùng loại vấn đề bằng những kỹ thuật khác nhau; một detector có thể phục vụ nhiều luật; và một bản nâng cấp công cụ có thể làm thay đổi cảnh báo **dù mã nguồn ứng dụng không đổi**.

Bài học thuộc chương **Luật và mẫu lỗi** của module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mục tiêu là giúp người học đọc cảnh báo Java từ mã nguồn hoặc bytecode, hiểu giới hạn và false positive, đồng thời quản lý quy tắc nhất quán khi tích hợp công cụ vào **IDE, build và CI**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Định nghĩa rõ **bug pattern**, **rule**, **detector** và **implementation version**; phân biệt chúng với *warning instance* và *rule configuration*.
- Vẽ mối quan hệ giữa chính sách phát hiện lỗi, thuật toán phân tích và cảnh báo ở một điểm mã cụ thể.
- Phân tích cùng một mẫu lỗi Java dưới góc nhìn AST, CFG/dataflow, symbolic execution và phân tích liên phương thức.
- Giải thích vì sao mã rule giống nhau không bảo đảm hai phiên bản có cùng mức độ chính xác hoặc phạm vi phát hiện.
- Xây một hồ sơ cảnh báo có đủ rule ID, detector/tool version, cấu hình, bằng chứng và trạng thái xử lý.
- Thiết kế kiểm thử hồi quy, baseline và quality gate tránh nhầm “đổi công cụ” thành “mã bị lỗi mới”.

## 2. Bốn khái niệm cốt lõi

### 2.1. Mẫu lỗi (bug pattern)

**Mẫu lỗi** là một họ tình huống có cấu trúc hoặc ngữ nghĩa chung, thường liên quan đến lỗi runtime, hành vi sai, lỗ hổng bảo mật hoặc nguy cơ bảo trì.

Ví dụ:

| Mẫu lỗi | Tình huống chung | Hậu quả có thể có |
| --- | --- | --- |
| Null dereference | Dùng tham chiếu có thể `null` như một đối tượng | `NullPointerException` |
| Divide by zero | Mẫu số phép chia số nguyên có thể bằng 0 | `ArithmeticException` |
| Resource leak | Tài nguyên được mở nhưng không đóng trên một số đường | Cạn handle, connection, tài nguyên |
| Untrusted data into SQL text | Dữ liệu không tin cậy làm thay đổi cú pháp SQL | SQL injection |
| Inconsistent equality contract | Triển khai `equals` và `hashCode` không nhất quán | Hoạt động bất thường trong hash-based collections |
| Dead store | Ghi một giá trị rồi ghi đè hoặc không bao giờ dùng | Mã dư, dấu hiệu sai ý định |

Một bug pattern là **khái niệm về loại vấn đề**, không tự nó là một thuật toán có thể chạy. Chẳng hạn “null dereference” chưa nói cần kiểm tra theo cú pháp hay theo các đường điều khiển, có phân tích alias không, hay chỉ tìm lỗi chắc chắn xảy ra.

Trong một số công cụ, thuật ngữ *bug pattern* còn được dùng như **kiểu cảnh báo có mã định danh riêng**. Khi đọc tài liệu công cụ, phải xem tên gọi ở đây biểu thị **mẫu lỗi khái niệm** hay **một loại finding cụ thể trong hệ thống đó**.

### 2.2. Luật (rule)

**Luật** phát biểu điều kiện cần kiểm tra và cách diễn giải kết quả. Một luật có thể là:

- **Quy tắc an toàn:** Không dereference tham chiếu `null` tại điểm có thể tới.
- **Quy tắc bảo mật:** Không truyền dữ liệu chưa tin cậy vào ngữ cảnh SQL nguy hiểm.
- **Quy tắc API contract:** Cặp `equals(Object)`/`hashCode()` phải thỏa hợp đồng tương thích.
- **Quy tắc maintainability/style:** Hạn chế một kiểu cấu trúc mã quá phức tạp.

Mỗi luật có thể được mô tả bằng:

```text
Rule:
    identifier       : mã nhận diện trong công cụ
    intent           : tính chất/chính sách được kiểm tra
    detection target : loại điểm mã/đường dữ liệu cần xét
    preconditions    : điều kiện trước khi luật áp dụng
    violation        : điều kiện phát cảnh báo
    scope            : ngôn ngữ, loại file, mã nguồn/bytecode, mô hình
    metadata         : severity, category, rationale, remediation
```

**Rule ID** là tên định danh theo hệ thống của một công cụ. Nó không tự chứng minh thuật toán phát hiện đúng, cũng không nhất thiết tương đương với mã của công cụ khác. Ví dụ `JAVA-NULL-01` trong bài này là **mã minh họa**, không phải mã rule thật của sản phẩm cụ thể.

### 2.3. Bộ phát hiện (detector)

**Detector** là phần triển khai tìm kiếm dấu hiệu hoặc bằng chứng vi phạm. Detector có thể:

- Duyệt **AST** để tìm mẫu cú pháp;
- Duyệt **bytecode/IR** để nhận dạng thao tác hoặc lời gọi;
- Xây **CFG** và chạy dataflow để tính trạng thái `IN/OUT`;
- Dùng **points-to, alias analysis** để theo dõi heap;
- Dùng **symbolic execution + SMT** kiểm tra đường lỗi khả thi;
- Dùng **taint analysis** để tìm luồng dữ liệu từ source đến sink;
- Dùng summary liên phương thức để theo dấu các lời gọi Java.

Ví dụ, một detector nullability có thể biết sau `if (value == null) return` thì `value != null` trên đường còn lại. Một detector chỉ tìm chuỗi `".length()"` trên AST không có đủ thông tin để suy luận điều này.

**Detector là phương tiện; rule là câu hỏi/chính sách.** Một thuật toán không nên bị coi là định nghĩa bất biến của mẫu lỗi. Có thể thay detector mà vẫn giữ ý định của rule, hoặc giữ engine nhưng thay điều kiện mà một rule muốn báo.

### 2.4. Phiên bản triển khai (implementation version)

**Phiên bản triển khai** là phiên bản cụ thể của code và các thành phần làm việc phát hiện. Nó có thể bao gồm:

- Phiên bản **analyzer engine** và các pass xử lý AST, bytecode, CFG;
- Phiên bản **detector/rule package**;
- Phiên bản **mô hình thư viện**, summary và annotations mà detector sử dụng;
- Những bản sửa thuật toán, khả năng phân giải kiểu, khả năng hỗ trợ cú pháp/ngữ nghĩa Java;
- Đôi khi cả phiên bản dependency và chính sách đóng gói đã ảnh hưởng hành vi.

Cần phân biệt:

| Loại phiên bản | Nó kiểm soát gì? |
| --- | --- |
| **Tool/analyzer version** | Engine và hành vi toàn công cụ |
| **Rule pack/detector implementation version** | Các luật và detector có sẵn hoặc logic đã sửa |
| **Configuration/profile version** | Luật nào bật, threshold, severity override, exclusions, budget |
| **Java/JDK/language level** | Mã và ngữ nghĩa cần được phân tích; cú pháp/bytecode có thể thay đổi |
| **Application revision** | Phiên bản mã ứng dụng thực tế được quét |
| **Dependency/library-model version** | Đích gọi, hợp đồng API và bytecode thư viện được dùng |

Một **rule ID có thể giữ nguyên** khi detector được sửa thuật toán. Ngược lại, một công cụ cũng có thể **đổi tên hoặc tách/gộp rule ID** trong bản mới. Không có quy luật chung rằng ID giống nhau là hành vi giống nhau, hoặc ID thay đổi là mục tiêu đã khác.

## 3. Mối quan hệ giữa các đối tượng

Một hình dung khái quát:

```mermaid
flowchart TD
    A["Bug pattern<br/>loại vấn đề khái niệm"] --> B["Rule<br/>điều kiện và ý định kiểm tra"]
    B --> C["Detector<br/>thuật toán tìm bằng chứng"]
    D["Implementation version<br/>engine, detector, model"] --> C
    E["Configuration/profile<br/>bật luật, phạm vi, threshold"] --> C
    F["Application revision<br/>source, bytecode, dependencies"] --> C
    C --> G["Finding/warning instance<br/>vị trí, đường, dữ liệu, severity"]
    G --> H["Review, fix, suppression,<br/>quality gate"]
```

Đây là sơ đồ **khái niệm**, không phải kiến trúc nội bộ bắt buộc của mỗi sản phẩm. Trên thực tế, quan hệ có thể là **nhiều-nhiều**:

1. **Một bug pattern → nhiều rule:** Null dereference có thể được chia thành dereference chắc chắn null, có thể null, trả về null sai hợp đồng, hoặc dereference sau một chuỗi lời gọi.
2. **Một rule → nhiều detector hoặc pass:** Một rule dùng AST để nhận dạng vị trí cần kiểm tra, dataflow để suy ra nullability và library summary để hiểu callee.
3. **Một detector → nhiều loại finding:** Cùng pass taint có thể kiểm tra nhiều sink khác nhau như SQL, shell và log; engine dùng chung, logic luật/metadata có thể tách riêng.
4. **Một bug pattern → nhiều kết quả:** Cùng loại lỗi có thể xuất hiện ở hàng trăm điểm mã trong một bản quét.
5. **Cùng rule qua nhiều phiên bản → tập cảnh báo khác nhau:** Khác biệt xuất phát từ thuật toán, mô hình, cấu hình hoặc giới hạn phân tích.

### 3.1. Rule khác warning instance

Hai dòng cảnh báo:

```text
Rule: JAVA-NULL-01 (minh họa)
Finding F1: UserService.java:42, user.getId()
Finding F2: OrderService.java:87, order.getTotal()
```

có thể thuộc **cùng một rule** nhưng là **hai finding riêng** với các đường điều khiển và nguyên nhân khác nhau. Fix `F1` không tự xóa `F2`; suppress một finding cũng không nên mặc nhiên tắt toàn bộ rule.

### 3.2. Rule khác cấu hình rule

Ví dụ một rule kiểm tra số nhánh quá lớn có thể có threshold `10` hoặc `20`. **Ý định chính sách** của rule giữ nguyên, nhưng kết quả khác vì cấu hình.

Tương tự, luật có thể được đánh dấu `HIGH` trong profile của nhóm A và `MEDIUM` trong profile của nhóm B. **Mức severity không tự chứng minh độ chắc chắn của đường lỗi**; severity thường biểu đạt mức độ tác động/chính sách, còn confidence cho biết chất lượng bằng chứng nếu công cụ có trường riêng.

## 4. Ví dụ xuyên suốt: mẫu lỗi null dereference

Xét Java:

```java
static int length(String input, boolean reset) {
    if (input == null) {
        return 0;
    }
    if (reset) {
        input = null;
    }
    return input.length();
}
```

Đặt:

```text
Bug pattern : Null dereference
Rule intent : Không dereference receiver có thể null ở đường tới lời gọi
Target      : input.length()
```

### 4.1. Detector chỉ dựa cú pháp

Một detector AST đơn giản có thể duyệt các `MethodInvocation` và kiểm tra có xuất hiện `.length()`. Nếu báo cho **mọi** lời gọi có receiver là biến tham chiếu, nó sẽ tạo rất nhiều false positive, vì không biết giá trị `input` tại điểm gọi.

Một heuristic khác có thể tìm xem đã có `if (input == null) return` phía trước rồi **bỏ qua cảnh báo**. Trong ví dụ này, heuristic đó có thể bỏ sót lỗi thật: sau guard, có phép gán `input = null`.

Như vậy, **cùng bug pattern** nhưng detector sơ sài có thể báo dư hoặc bỏ sót.

### 4.2. Detector dùng CFG và nullability dataflow

Một detector nhạy luồng phân tích theo CFG:

```mermaid
flowchart TD
    A["Entry"] --> B{"input == null?"}
    B -->|true| C["return 0"]
    B -->|false| D{"reset?"}
    D -->|true| E["input = null"]
    D -->|false| F["Giữ input != null"]
    E --> G["input.length()"]
    F --> G
```

Đường dẫn gây lỗi là:

```text
input ban đầu != null
AND reset == true
=> gán input = null
=> input.length() dereference null
```

Ví dụ đầu vào `length("hello", true)` ném `NullPointerException`. Nếu detector mô hình hóa đúng phép gán và nhánh, nó có thể phát hiện lỗi thực sự.

### 4.3. Detector symbolic execution

Với ký hiệu đầu vào `I` và `R`, điều kiện đường đi tới trạng thái lỗi là:

\[
\Phi_{\text{error}}=(I\ne null)\land(R=true).
\]

Solver có thể tìm nhân chứng `I = "a", R = true`. Đây là cách tiếp cận **khác về thuật toán** nhưng vẫn nhằm tới **cùng mẫu lỗi null dereference**.

Một engine symbolic có thể phải giới hạn độ sâu hoặc cắt đường khi code phức tạp; vì thế không thể kết luận mọi trình phân tích kiểu này luôn chính xác hơn mọi detector dataflow.

### 4.4. Thông điệp cảnh báo nên nói điều gì?

Một finding hữu ích có thể gồm:

```text
Rule ID       : JAVA-NULL-01   (mã minh họa)
Bug pattern   : Null dereference
Location      : input.length()
Evidence      : reset=true -> input=null -> dereference
Impact        : NullPointerException trên đường lỗi
Confidence    : phù hợp mức bảo đảm của analyzer
Fix hint      : tránh dereference khi reset đã làm input=null
```

Đây không phải cam kết rằng một công cụ cụ thể sẽ hiển thị đủ các trường này. Cần tránh viết thông điệp tuyệt đối “phương thức luôn NPE”: chỉ đường `reset == true` với đầu vào ban đầu khác null mới gây lỗi trong ví dụ.

### 4.5. Sửa theo hợp đồng, không chỉ “làm im rule”

Nếu yêu cầu nghiệp vụ là trả 0 khi `reset`:

```java
static int lengthSafely(String input, boolean reset) {
    if (reset || input == null) {
        return 0;
    }
    return input.length();
}
```

Nhưng nếu `reset` phải thực hiện tác dụng phụ khác, cần sửa theo hợp đồng thực, không chỉ thay return để hết cảnh báo. Một rule phát hiện điều kiện nguy hiểm, **không tự quyết định chính sách nghiệp vụ đúng**.

## 5. Một mẫu lỗi có thể được diễn đạt bằng nhiều luật

Mẫu lỗi null dereference có thể được chia thành các **mức chứng cứ**:

| Rule minh họa | Điều kiện mong muốn | Độ bao phủ/đánh đổi |
| --- | --- | --- |
| `NULL-DEFINITE` | Chứng minh receiver chắc chắn null tại một điểm có thể tới | Ít cảnh báo, có thể bỏ sót các trường hợp chỉ xảy ra trên một nhánh |
| `NULL-POSSIBLE` | Receiver có thể null trên ít nhất một đường trong xấp xỉ | Bao phủ rộng hơn, có thể có đường giả/false positive |
| `NULL-CONTRACT` | Caller truyền null cho API yêu cầu non-null hoặc callee vi phạm hậu điều kiện non-null | Phụ thuộc hợp đồng và độ chính xác liên phương thức |
| `NULL-RESOURCE` | Dùng receiver null ở thao tác liên quan đến tài nguyên | Chuyên biệt cho một nhóm API/mục tiêu |

Các mã trên **chỉ để giải thích**; không phải rule ID thật của một scanner. Một công cụ có thể nhóm tất cả vào một rule, hoặc chia theo cách khác.

Quan trọng hơn, “possible” và “definite” là **hai phát biểu khác nhau**. “Possible” theo một mô hình bảo thủ không phải bằng chứng có đường runtime thực; “definite” ở một điểm có thể tới cần xác minh tính khả thi và mô hình.

## 6. Một detector có thể hỗ trợ nhiều luật

Hãy xét **taint engine** theo dõi một nhãn `UNTRUSTED` qua các hàm:

```java
static String readUserInput(HttpServletRequest request) {
    return request.getParameter("q");
}

static String buildSql(String value) {
    return "SELECT * FROM items WHERE name = '" + value + "'";
}
```

Khi phân tích đường dữ liệu, cùng một engine có thể phát hiện nhiều dạng **source → propagation → sink**:

| Rule minh họa | Source | Sink | Thuộc tính cần kiểm tra |
| --- | --- | --- | --- |
| `TAINT-SQL` | Request parameter | `Statement.executeQuery(String)` | Dữ liệu không tin cậy không được đổi cú pháp SQL |
| `TAINT-SHELL` | Request parameter | API thực thi lệnh shell với chuỗi lệnh | Dữ liệu không tin cậy không được đổi cú pháp shell |
| `TAINT-LOG` | Secret/token | Log sink | Không để lộ bí mật qua log theo chính sách |

**Engine** cung cấp cơ chế lan truyền nhãn và phân giải lời gọi. **Rule** cung cấp tập source/sink/sanitizer, điều kiện vi phạm, mức độ và hướng xử lý. Có thể dùng chung một detector framework nhưng các luật cần **mô hình ngữ cảnh khác nhau**.

### 6.1. Ví dụ SQL injection: nhận diện mẫu lỗi đúng ngữ cảnh

Một cách dùng nguy hiểm nếu `name` đến từ request:

```java
static void lookupBad(Connection connection, String name)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + name + "'";
    try (Statement statement = connection.createStatement();
         ResultSet result = statement.executeQuery(sql)) {
        while (result.next()) {
            System.out.println(result.getLong("id"));
        }
    }
}
```

Một phiên bản thích hợp hơn cho tham số **giá trị**:

```java
static void lookupBound(Connection connection, String name)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        try (ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                System.out.println(result.getLong("id"));
            }
        }
    }
}
```

Để phân biệt hai tình huống, detector phải hiểu **cách tạo câu SQL và cách bind giá trị**. Một regex chỉ tìm từ khóa `executeQuery` không đủ. Nhưng rule này cũng không chứng minh toàn ứng dụng có phân quyền đúng hay không; đó là **thuộc tính khác**.

> Các đoạn mã là phương thức minh họa bên trong một lớp Java, giả định import thích hợp như `java.sql.*` hoặc `jakarta.servlet.http.HttpServletRequest`, cùng nguồn dữ liệu mà mô hình taint đánh dấu là không tin cậy.

### 6.2. Sanitizer không dùng chung tùy ý

Một hàm escape HTML có thể phù hợp với **văn bản HTML**, nhưng không chứng minh đầu vào an toàn khi nội suy vào **SQL** hoặc **shell**. Vì vậy, khi khai báo một rule bảo mật, cần ghi rõ sink và **ngữ cảnh diễn giải**. Một detector taint chính xác về luồng dữ liệu vẫn có thể đưa ra kết luận sai nếu rule dùng sai mô hình sanitizer.

## 7. Phiên bản triển khai có thể thay đổi kết quả như thế nào?

Giả sử:

```text
Application commit: C123
Rule intent       : Không dereference receiver có thể null
Rule ID           : JAVA-NULL-01 (minh họa)
```

Trong **phiên bản A**, detector chỉ phân tích nội bộ một phương thức; ở **phiên bản B**, nó biết thêm summary của `Objects.requireNonNull`; ở **phiên bản C**, nó xử lý tốt hơn alias hoặc đường ngoại lệ.

Với cùng mã ứng dụng, kết quả có thể khác:

| Thay đổi phiên bản | Ảnh hưởng có thể xảy ra |
| --- | --- |
| Sửa lỗi trong transfer function | Loại false positive hoặc tìm lỗi trước đây bị bỏ sót |
| Bổ sung model API Java | Hiểu tốt hơn hành vi nullability/resource/taint |
| Mở rộng hỗ trợ Java syntax/bytecode | Quét được các cấu trúc trước đó bị bỏ qua |
| Thay thuật toán join/widening | Tăng hoặc giảm độ chính xác ở một số CFG |
| Thay context/path sensitivity | Phân biệt thêm caller/đường hoặc tốn chi phí hơn |
| Thay ngưỡng, severity, mặc định bật luật | Thay đổi cảnh báo xuất hiện trong báo cáo |
| Sửa cách xác định vị trí finding | Vị trí dòng/fingerprint có thể đổi dù lỗi cũ |
| Thay cơ chế timeout/budget | Số đường được quét hoặc mức độ “unknown” khác |

**Số cảnh báo tăng** sau nâng cấp không tự chứng minh “code vừa tệ hơn”. Có thể detector mới phát hiện các lỗi đã tồn tại từ trước. **Số cảnh báo giảm** cũng không tự chứng minh code đã an toàn hơn: có thể rule bị tắt, phạm vi quét thu hẹp hoặc timeout.

### 7.1. Rule ID không phải version

Xét hai bản báo cáo:

```text
Run A:
  rule.id = JAVA-NULL-01
  analyzer.version = 1.0
  findings = 12

Run B:
  rule.id = JAVA-NULL-01
  analyzer.version = 2.0
  findings = 8
```

**Không được suy ra** 4 lỗi đã được sửa chỉ từ con số. Cần đối chiếu code revision, detector version, cấu hình, mô hình, số đường/đối tượng đã quét và từng cảnh báo bằng đường chứng cứ.

Các mã và phiên bản trên đều là **dữ liệu giả định**, không phải lịch sử phát hành một sản phẩm cụ thể.

### 7.2. Tên hoặc mã rule có thể thay đổi

Một nhóm phát triển có thể đổi `OLD-NULL` thành `NULL-POSSIBLE` để mô tả chính xác hơn, hoặc tách một rule cũ thành “definite” và “possible”. Khi migrate:

```text
old rule -> new rule mapping
old finding -> new finding correspondence
severity migration
suppression migration
baseline migration
```

Nếu chỉ so sánh hai tập **rule ID** mà không có bảng ánh xạ và đối chiếu theo bằng chứng, CI có thể coi những lỗi cũ thành “mới” hoặc bỏ qua vấn đề thật.

### 7.3. Một bản triển khai gồm nhiều thành phần

Không nên chỉ lưu một string `tool=latest`. Kết quả có thể phụ thuộc:

```text
application revision
build artifact / bytecode / source set
JDK/language target
analyzer engine version
rule package/plugin version
rule configuration/profile
library summaries/models
classpath/dependency versions
runtime/analysis options and budget
```

Khi cần tái hiện cảnh báo, các trường này giúp phân biệt **thay đổi của ứng dụng** với **thay đổi của phép kiểm tra**.

## 8. Viết đặc tả rule sao cho detector có thể được thay thế

Một rule có thể viết theo cấu trúc độc lập với thuật toán:

```yaml
# Đây là ví dụ mô tả, không phải định dạng chuẩn của một công cụ cụ thể.
id: JAVA-NULL-01
title: Potential null dereference
category: correctness
property: "Receiver at a dereference must be non-null on reachable executions"
target: "Java instance method invocation or field access"
evidence: "A reachable path or sound over-approximation allowing null"
scope: "Supported Java semantics and modeled dependencies"
limitations:
  - "Unknown calls may require conservative heap effects"
  - "Unmodeled concurrency is outside the stated scope"
remediation: "Establish a non-null invariant before dereference"
```

**Không có định dạng YAML chung bắt buộc** cho tất cả analyzer; đây là cách suy nghĩ về một đặc tả. Các trường cần viết sao cho không trộn lẫn:

- **Ý định rule:** thuộc tính gì phải đúng;
- **Điều kiện phát finding:** dấu hiệu nào đủ để báo;
- **Loại bằng chứng:** heuristic, đường khả thi, xấp xỉ bảo thủ hay chứng minh chắc chắn;
- **Ràng buộc mô hình:** loại mã Java, thư viện, ngoại lệ, alias, concurrency được hỗ trợ;
- **Hướng khắc phục:** cách khôi phục invariant hoặc hợp đồng, không phải gợi ý vô điều kiện.

### 8.1. Một pseudocode detector đơn giản

Ví dụ detector nullability cấp CFG, diễn đạt bằng mã giả:

```text
for each method:
    cfg = buildControlFlowGraph(method)
    states = runNullabilityDataflow(cfg)

    for each reachable dereference site d:
        receiver = d.receiver
        abstractValue = states.IN[d].valueOf(receiver)

        if abstractValue mayContain NULL:
            emit(ruleId="JAVA-NULL-01",
                 location=d,
                 evidence=pathOrStateExplanation(d))
```

Đây là **một cách triển khai**, không đồng nghĩa mọi detector nullability thực hiện đúng các bước ấy. Engine symbolic có thể thay `states.IN` bằng điều kiện đường đi và truy vấn SMT. Một checker annotation có thể kiểm tra hợp đồng tại điểm gọi mà không chạy dataflow tương đương.

### 8.2. Điều gì thuộc detector, điều gì thuộc rule?

| Thành phần | Thuộc về ý định rule | Thuộc về detector/engine |
| --- | --- | --- |
| “Không dereference null” | Có | Không nhất thiết |
| Chọn kiểm tra `field access` và `method invocation` | Phạm vi rule | Detector nhận dạng vị trí cụ thể |
| Xây CFG | Không quyết định ý định | Có |
| Hàm chuyển trạng thái nullability | Một phần ngữ nghĩa phát hiện | Do engine/detector thực thi |
| Dùng `@NonNull` và model thư viện | Hợp đồng rule cần khai báo | Decoder/model/engine áp dụng |
| Mức severity mặc định | Metadata/chính sách | Công cụ có thể gán/override |
| Tạo path explanation | Yêu cầu chất lượng finding | Detector/reporting hiện thực |

Ranh giới thật có thể khác theo sản phẩm: đôi khi một class detector vừa mã hóa chính sách vừa mã hóa thuật toán. **Phân biệt khái niệm** vẫn giúp review và thay đổi an toàn.

## 9. Từ rule sang finding: dữ liệu nên đi kèm một cảnh báo

Khi một lượt phân tích phát hiện vấn đề, finding cần thông tin đủ để reviewer biết **phát hiện điều gì**, **bằng cách nào** và **ở bản nào**.

| Trường hữu ích | Ý nghĩa |
| --- | --- |
| `ruleId`, `ruleTitle` | Điều kiện/chính sách đang được áp dụng |
| `category`, `severity` | Nhóm vấn đề và mức tác động/chính sách |
| `confidence` hoặc loại bằng chứng (nếu có) | Heuristic, may-reach, confirmed path, v.v. |
| `location` | File, method, class, dòng hoặc bytecode/IR site |
| `sourceTrace`/`pathTrace` | Đường dữ liệu hoặc chuỗi điều kiện dẫn tới lỗi |
| `message`, `remediation` | Mô tả vấn đề và hướng giải quyết |
| `toolVersion`, `rulePackVersion` | Phiên bản hiện thực phép phân tích |
| `config/profile`, `exclusions` | Phạm vi luật và ngưỡng có hiệu lực |
| `revision` và `classpath` | Đối tượng mã thực sự được kiểm tra |
| `fingerprint`/`baselineId` | Liên kết finding qua nhiều lần chạy |
| `reviewStatus` | Mới, xác nhận, false positive, accepted risk, fixed |

Một định dạng báo cáo có thể thiếu nhiều trường; đây là **danh sách các thông tin cần bảo toàn khi quy trình yêu cầu khả năng truy vết**.

### 9.1. Finding không phải “một lỗi chắc chắn”

Một finding có thể mô tả:

- **Lỗi tái hiện được:** có đầu vào cụ thể gây NPE.
- **Lỗi có thể xảy ra theo mô hình:** có nhánh `MAYBE_NULL` nhưng chưa đủ bằng chứng đường thực.
- **Mẫu đáng review:** một API nguy hiểm hoặc heuristic cấu trúc.
- **Vi phạm chính sách:** độ phức tạp, cách đặt tên, tài liệu, v.v.

Phải đọc mức bảo đảm của **rule + detector + implementation version** trước khi diễn giải finding. `severity=HIGH` không tự động biến một cảnh báo heuristic thành chứng minh hình thức.

### 9.2. Vị trí finding có thể dịch khi đổi bản build

Với phân tích bytecode, finding có thể neo vào **instruction offset** hoặc phương thức, rồi map về dòng nguồn nhờ debug metadata. Khi compiler, tối ưu hóa, generated code hoặc cách map thay đổi, dòng báo có thể dịch dù mẫu lỗi không đổi. Đối chiếu bằng **chữ ký phương thức, rule, đoạn mã và trace** thường đáng tin hơn so sánh số dòng đơn thuần.

## 10. Cấu hình và chất lượng rule trong IDE, build, CI

### 10.1. IDE: phản hồi nhanh và bằng chứng ngắn

Trong IDE, người lập trình cần phát hiện sớm vấn đề mới, đôi khi trên mã chưa biên dịch hoàn chỉnh. Detector có thể chạy giới hạn trên file/phương thức, dùng cache hoặc phân tích gia tăng.

Nếu không có cảnh báo trong IDE, kết luận chính xác là **IDE chưa ghi nhận vi phạm theo các luật và phạm vi đang bật**; không chứng minh CI hoặc hệ thống runtime sẽ sạch lỗi.

### 10.2. Build: tái hiện được phép kiểm tra

Một build Java có thể chạy analyzer trên **source**, **bytecode** hoặc cả hai. Muốn báo cáo nhất quán cần:

1. Khóa hoặc ghi lại analyzer và rule pack version.
2. Ghi Java target/JDK, classpath và dependency.
3. Ghi rule profile, exclusions, suppression.
4. Kiểm tra thứ tự task: công cụ đọc bytecode cần class được biên dịch thích hợp.
5. Ghi timeout, lỗi phân tích và phần mã bị bỏ qua.

Lệnh `mvn verify` hoặc `gradlew check` **không tự chạy mọi analyzer**, chỉ các plugin/tác vụ đã được cấu hình.

### 10.3. CI: “báo mới” so với “báo cũ”

Quality gate thường quan tâm cảnh báo mới, mức nghiêm trọng cao hoặc nhóm bảo mật. Nhưng khi upgrade detector:

```text
Before upgrade:
    10 findings (profile A)

After upgrade:
    16 findings (profile B)
```

Để biết có bao nhiêu **lỗi mới do code**, nên:

- So sánh **cùng application commit** bằng hai phiên bản analyzer nếu cần;
- Dùng bản quét baseline cùng rule profile làm chuẩn;
- Phân biệt rule mới bật, detector mới nhìn ra lỗi cũ, rule bị đổi ID và thay đổi severity;
- Đối chiếu bằng vị trí/method/evidence, không chỉ số dòng;
- Rà các suppression đã chuyển phiên bản xem còn đúng phạm vi không.

Nếu CI chỉ “không có finding mới” trên một baseline cũ, điều đó là **chính sách quy trình**; không phải chứng minh toàn dự án không còn lỗi.

## 11. Thiết kế kiểm thử cho detector và cho rule

Để một luật đáng tin qua các phiên bản, nên có **bộ ví dụ nhỏ, cố định và có kỳ vọng rõ ràng**.

### 11.1. Test dương: trường hợp phải phát hiện

```java
static int definitelyThrows(String text) {
    text = null;
    return text.length(); // NPE nếu được gọi và tới dòng này.
}
```

Đây là test đơn giản cho rule null dereference. Có thể kiểm tra detector nhận ra phép gán cuối và lời gọi.

### 11.2. Test âm: trường hợp không nên báo

```java
static int guarded(String text) {
    if (text == null) {
        return 0;
    }
    return text.length(); // An toàn về receiver null.
}
```

Một detector dataflow đúng mô hình nên không báo riêng đường null ở `length()` này.

### 11.3. Test đường nhánh: phải giữ tương quan

```java
static int correlated(boolean flag) {
    String text = null;
    if (flag) {
        text = "ok";
    }
    if (flag) {
        return text.length(); // Không NPE do null.
    }
    return 0;
}
```

Một detector chỉ dùng nullability ba giá trị và hợp nhánh có thể báo dư; nếu phiên bản mới được thiết kế để giữ tương quan `flag ↔ text`, đây là test regression cho precision.

### 11.4. Test bug thật qua lời gọi

```java
static String choose(boolean clear) {
    return clear ? null : "ok";
}

static int lengthThroughCall(boolean clear) {
    return choose(clear).length();
}
```

Khi `clear == true`, NPE xảy ra. Detector chỉ phân tích nội bộ phương thức `lengthThroughCall` nhưng không có summary của `choose` có thể không tìm đủ thông tin; đây là trường hợp kiểm tra khả năng liên phương thức.

### 11.5. Kiểm tra kỳ vọng chính xác theo phiên bản

Một bảng test nên tách:

| Test | Loại | Kỳ vọng tối thiểu | Điều kiện |
| --- | --- | --- | --- |
| `definitelyThrows` | Positive | Finding null dereference | Code được quét |
| `guarded` | Negative | Không finding null dereference ở `length()` | Mô hình guard đúng |
| `correlated` | Precision | Không finding khi rule cam kết xử lý tương quan | Chế độ phân tích tương ứng đã bật |
| `lengthThroughCall` | Interprocedural | Finding nếu callee và đường trả null được mô hình hóa | Call graph/summary đầy đủ |

**Không nên buộc mọi detector ở mọi mức trừu tượng đáp ứng cùng kỳ vọng “zero false positive”**. Kỳ vọng phải được đặt theo **hợp đồng của phiên bản triển khai** và năng lực được công bố. Khi sửa lỗi thuật toán, cập nhật test để kiểm tra cả **recall** (không bỏ sót mẫu đã biết) và **precision** (không báo trường hợp đã chứng minh an toàn).

## 12. Khi nào cảnh báo là false positive, khi nào là lỗi của rule?

Một false positive có thể đến từ nhiều tầng:

| Nguồn | Ví dụ | Cần xử lý ở đâu? |
| --- | --- | --- |
| **Mục tiêu rule quá rộng** | Luật báo mọi phép nối chuỗi là injection | Chỉnh điều kiện rule/source/sink |
| **Detector bỏ qua CFG** | Báo NPE dù có `if (x == null) return` | Nâng thuật toán xử lý nhánh |
| **Join mất tương quan** | Tách hai nhánh rồi gộp `MAYBE_NULL` | Path sensitivity/miền quan hệ nếu có ích |
| **Heap/alias quá thô** | Taint của object khác bị gộp cùng site | Tăng chính xác heap hoặc chứng minh freshness |
| **Summary thư viện sai** | Cho rằng API trả có thể null dù hợp đồng luôn non-null | Sửa library model và test |
| **Rule configuration không đúng ngữ cảnh** | Một sanitizer HTML được khai cho SQL | Sửa cấu hình sanitizer và rà lại nguy cơ |
| **Đường phi thực tế do giả định thiếu** | Bỏ qua một hợp đồng môi trường đáng tin | Ghi rõ và kiểm chứng assumption |

Với false negative cũng vậy: thuật toán có thể bỏ một đường ngoại lệ, call graph không đủ đích gọi, hoặc một phiên bản model gắn `SAFE` nhầm cho dữ liệu chưa kiểm tra.

### 12.1. Không sửa code đúng chỉ để che cảnh báo

Khi thấy false positive, trước tiên xác minh:

1. Có **đường thực thi hợp lệ** theo hợp đồng dẫn đến tình huống lỗi không?
2. Có assignment, lời gọi hoặc alias bị detector bỏ qua không?
3. Có model/API annotation sai hoặc config khác dự kiến không?
4. Cảnh báo xuất hiện lần đầu ở **implementation version** nào?
5. Có test chứng minh invariant không? Có thể cải thiện rule, summary hoặc cấu hình không?

Chỉ sau khi có căn cứ mới suppress ở phạm vi hẹp, gắn lý do và người chịu trách nhiệm. **Suppression là quyết định quy trình**, không phải bằng chứng engine đã chứng minh an toàn.

### 12.2. Khi nào cần sửa rule thay vì detector?

Nếu rule nói “mọi đầu vào chưa tin cậy đi vào chuỗi SQL đều lỗi” mà lại coi `PreparedStatement#setString` là sink nguy hiểm như `Statement.executeQuery(String)`, chính **điều kiện phát hiện/sink model** cần xem lại. Nếu rule đúng nhưng detector **không nhận ra** đường từ request đến SQL vì thiếu summary của helper, vấn đề nằm ở **khả năng thực thi rule**.

Ranh giới không tuyệt đối trong codebase của sản phẩm, nhưng chẩn đoán đúng tầng giúp nhóm bảo trì biết cần thay **policy**, **algorithm**, **model** hay **configuration**.

## 13. So sánh hai công cụ hoặc hai bản công cụ

Không nên so sánh đơn giản “tool A có 100 luật, tool B có 1.000 luật” rồi kết luận tool B tốt hơn. Các bộ rule có thể phân tách ở mức hạt khác nhau: một rule rộng bên A tương đương nhiều rule hẹp bên B.

Một quy trình so sánh có kiểm chứng:

1. Chọn **tập bug pattern/thuộc tính** có giá trị cho dự án, ví dụ NPE, resource leak, SQL injection.
2. Lập **bảng mapping** từ rule ID của mỗi công cụ sang mục tiêu đó; chú ý rule gần giống nhưng không tương đương hoàn toàn.
3. Xác định cùng **application revision, Java target, dependency và test corpus**.
4. Bật phạm vi/quy tắc tương đương nhất có thể, ghi ngoại lệ khác biệt.
5. So sánh từng finding theo **đường chứng cứ, vị trí, nguyên nhân**, không chỉ số lượng.
6. Lấy mẫu xác minh **true positive/false positive** và nếu có, đo lỗi đã biết bị bỏ sót.
7. So sánh **thời gian, bộ nhớ, timeout và coverage**.
8. Ghi **implementation version** để tái hiện các chênh lệch.

### 13.1. Ví dụ bảng đối chiếu *giả định*

| Bug pattern | Tool A rule (minh họa) | Tool B rule (minh họa) | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| Null dereference | `A-NULL` | `B-NULL-POSSIBLE` / `B-NULL-DEFINITE` | “Possible” có cùng ngữ nghĩa với “definite” không? |
| Resource leak | `A-RESOURCE` | `B-CLOSE-PATH` | Có xét ngoại lệ và `finally` không? |
| SQL injection | `A-SQL-TAINT` | `B-SQL-QUERY` | Source/sink/sanitizer/JDBC model có giống không? |
| Dead store | `A-DEAD` | `B-UNUSED-ASSIGN` | Có xét phép ghi có side effect không? |

Tất cả mã trong bảng là **placeholder minh họa**, không phải ID thực tế. Khi so sánh sản phẩm thật, phải dùng metadata/ID đúng của phiên bản đã chạy.

## 14. Ranh giới bảo đảm: rule PASS chưa phải hệ thống an toàn

Giả sử CI bật luật SQL injection và toàn bộ finding đều đã được xử lý. Kết luận thích hợp:

> “Trong phạm vi mã, thư viện và đường dữ liệu được analyzer phiên bản này kiểm tra, không còn cảnh báo từ các rule SQL injection đang bật theo chính sách gate.”

Không được tự diễn giải thành:

> “Ứng dụng chắc chắn không có lỗ hổng bảo mật.”

Các thuộc tính ngoài phạm vi vẫn có thể sai: authorization/IDOR, lộ secret trong log, race condition, cấu hình môi trường, version thư viện nguy hiểm, v.v. Một rule dù được hiện thực tốt cũng chỉ kiểm tra **thuộc tính cụ thể**.

### 14.1. Nếu detector là heuristic

Một detector chỉ so khớp cú pháp và chưa có bảo đảm soundness không thể cho kết luận “không tìm thấy → không có lỗi” với mọi mã Java. Nên nói “không phát hiện mẫu đã định nghĩa trong phạm vi quét”.

### 14.2. Nếu detector bảo thủ sound với một mô hình

Nếu công cụ có chứng minh rằng một lỗi **không thể xảy ra trong xấp xỉ bảo thủ** đối với những đường được mô hình hóa đầy đủ, kết luận “không có lỗi loại này tại vị trí này trong mô hình” có cơ sở mạnh hơn. Nhưng vẫn phải nêu giả định về library, ngoại lệ, heap, concurrency và môi trường.

### 14.3. Nếu engine báo `UNKNOWN` hoặc timeout

Không được gộp `UNKNOWN` vào `PASS` như thể đó là chứng minh an toàn. Cần một trạng thái phân biệt như “chưa phân tích đủ”, hoặc fallback bảo thủ khi chính sách đòi bao phủ.

## 15. Một quy trình quản trị rule hiệu quả

Khi một nhóm Java có nhiều rule, nhiều phiên bản analyzer và một pipeline CI, hãy quản trị chúng như **giao diện kiểm tra có phiên bản**:

### Bước 1. Định danh mục tiêu

Viết rõ bug pattern, lỗi runtime/rủi ro cần ngăn và những tình huống **không** thuộc phạm vi.

### Bước 2. Ghi metadata và hợp đồng rule

Lưu rule ID, rule pack, target ngôn ngữ, severity, mô hình chứng cứ, trường hợp ngoại lệ và hướng sửa.

### Bước 3. Nối rule với detector

Ghi thuật toán hoặc pass nào hiện thực việc kiểm tra, nó cần AST/IR/CFG/heap/call graph/summary gì, và nơi nào dùng heuristic.

### Bước 4. Khóa và kiểm thử phiên bản

Lưu analyzer/rule package/JDK target/profile. Có test positive, negative, branch, alias, exception, interprocedural theo những khả năng đã cam kết.

### Bước 5. Chạy và lưu provenance

Đính kèm application revision, classpath, timestamp, run configuration, skip/timeout và log cần thiết để tái hiện.

### Bước 6. Phân loại finding và xử lý

Xác minh đường chứng cứ, sửa lỗi, chấp nhận rủi ro hoặc suppress hẹp. Giữ lý do xử lý, người review và tình trạng theo vòng đời.

### Bước 7. Nâng cấp có đối chiếu

Chạy thử bản mới trên cùng commit, so mapping rule ID, số finding, false positives, coverage và chi phí; cập nhật baseline/suppression có kiểm soát.

```mermaid
flowchart LR
    A["Bug pattern"] --> B["Rule specification"]
    B --> C["Detector implementation"]
    C --> D["Versioned regression tests"]
    D --> E["IDE / Build / CI scan"]
    E --> F["Finding triage"]
    F --> G["Fix / tune / suppress"]
    G --> H["Upgrade comparison"]
    H --> D
```

## 16. Bài tập thực hành có đáp án

### Bài 1. Phân loại bốn khái niệm

Các mô tả sau thuộc loại nào?

1. “Có thể dereference một tham chiếu null.”
2. “Không cho phép dereference receiver có thể null ở đường tới lời gọi.”
3. “Chạy nullability dataflow trên CFG và phát finding khi trạng thái chứa `NULL`.”
4. “Bản phát hành 2.4 của bộ phân tích đã thay cách xử lý `Objects.requireNonNull`.”

**Đáp án:** (1) **Bug pattern**; (2) **Rule**; (3) **Detector/thuật toán**; (4) **Implementation version/thay đổi phiên bản**. Một bản báo cáo về một dòng `user.getId()` cụ thể sẽ là **finding instance**, không nằm trong bốn mô tả này.

### Bài 2. Cùng rule nhưng khác detector

Một rule null dereference được hiện thực lần đầu bằng regex tìm `".length()"`, lần sau dùng dataflow biết các phép gán và nhánh.

**Câu hỏi:** Rule có nhất thiết phải đổi tên không? Chất lượng cảnh báo có thể thay đổi thế nào?

**Đáp án:** Không nhất thiết. Ý định rule vẫn là tránh dereference null; detector thay kỹ thuật. Dataflow có thể loại nhiều false positive sau guard và tìm đường gán lại thành null mà regex bỏ sót. Nhưng vẫn cần test và kiểm tra mô hình trước khi khẳng định tốt hơn trên mọi chương trình.

### Bài 3. Rule ID có phải định danh một lỗi duy nhất?

Hai finding trong hai phương thức khác nhau có cùng `ruleId=JAVA-NULL-01`.

**Câu hỏi:** Có chắc hai finding là một lỗi cần sửa một lần không?

**Đáp án:** Không. Rule ID định danh loại luật, còn finding có vị trí và đường chứng cứ riêng. Chúng có thể chung nguyên nhân trong một số trường hợp, nhưng không thể suy ra chỉ từ ID.

### Bài 4. Cảnh báo thay đổi khi nâng cấp

Cùng một commit, bản analyzer A có 5 cảnh báo resource leak, bản B có 9.

**Câu hỏi:** Có thể nói B phát hiện “4 lỗi mới do developer viết” không?

**Đáp án:** Không. Code không đổi, nên có thể B mở rộng đường ngoại lệ hoặc thư viện, bật rule khác hoặc thay severity/ID. Cần đối chiếu từng finding, cấu hình, version, phạm vi và test trước khi xác định chênh lệch là lỗi cũ mới được nhận ra, false positive hay thay đổi chính sách.

### Bài 5. Tìm lỗi thật và lỗi giả trong nullability

```java
static int first(String s, boolean clear) {
    if (s == null) return 0;
    if (clear) s = null;
    return s.length();
}

static int second(String s) {
    if (s == null) return 0;
    return s.length();
}
```

**Câu hỏi:** Điều gì cần được phát hiện tại mỗi lời gọi `length()`?

**Đáp án:** Ở `first`, đường `s != null ∧ clear == true` có thể NPE sau phép gán `s = null`, nên có lỗi thật. Ở `second`, đường đến `length()` bảo đảm `s != null`, vì vậy báo null dereference tại điểm ấy sẽ là false positive trong mô hình Java của đoạn mã.

### Bài 6. Cùng taint engine, nhiều rule

Một engine theo dõi `UNTRUSTED` từ HTTP request đến `Statement.executeQuery` và đến API chạy shell command.

**Câu hỏi:** Vì sao không nên coi SQL injection và shell injection là một rule hoàn toàn giống nhau?

**Đáp án:** Chúng có thể dùng chung **cơ chế lan truyền taint**, nhưng sink, cú pháp, sanitizer và hướng xử lý khác nhau. Escape cho HTML hay bind giá trị JDBC không chứng minh an toàn cho shell command. Nên mô tả những rule và model ngữ cảnh tương ứng.

### Bài 7. Finding không đồng nghĩa severity

Một finding mức `HIGH` do heuristic cú pháp và một finding mức `MEDIUM` có đầu vào tái hiện lỗi chắc chắn.

**Câu hỏi:** Chỉ từ severity có thể kết luận finding `HIGH` chắc xảy ra hơn không?

**Đáp án:** Không. Severity chủ yếu phản ánh tác động/chính sách. **Confidence và đường chứng cứ** là chiều khác. Cần xem tính khả thi, mức ảnh hưởng thực tế và môi trường trước khi ưu tiên sửa.

### Bài 8. Baseline khi đổi mã rule

Một bản mới tách `OLD-NULL` thành `NULL-POSSIBLE` và `NULL-DEFINITE`. CI xem mọi finding mang ID mới là “new”.

**Câu hỏi:** Vấn đề gì xảy ra và nên làm gì?

**Đáp án:** Cảnh báo cũ có thể bị phân loại nhầm thành vấn đề mới. Cần mapping ID cũ–mới, đối chiếu finding theo vị trí/trace và migrate suppression/baseline có review, thay vì tự loại hết hoặc chặn tất cả không phân biệt.

### Bài 9. Đặc tả rule quá chung

Một rule bảo mật phát cảnh báo cho **mọi** lời gọi `PreparedStatement.setString` vì cho rằng có chuỗi không tin cậy.

**Câu hỏi:** Sai lầm nằm ở đâu?

**Đáp án:** Rule/sink model không phân biệt giá trị tham số được bind với chuỗi SQL cấu thành cú pháp. Với JDBC `PreparedStatement` dùng placeholder đúng cho vị trí giá trị, bind tách giá trị khỏi cú pháp SQL. Cần sửa điều kiện phát hiện và test, không chỉ hạ severity hoặc suppress toàn bộ.

### Bài 10. Ghi báo cáo có thể tái hiện

Một người ghi: “Quét sạch với rule `JAVA-NULL-01`, dùng tool mới nhất”.

**Câu hỏi:** Còn thiếu những gì để người khác hiểu và tái hiện kết quả?

**Đáp án:** Ít nhất cần application revision, analyzer version cụ thể, rule pack/detector version, rule config, Java target/JDK, phạm vi source/bytecode, classpath/dependencies, exclusions/suppression, timeout/skips và ý nghĩa “sạch” (không finding hay đã chứng minh thuộc tính). `latest` không phải một phiên bản có thể tái hiện.

## 17. Checklist đọc một cảnh báo bất kỳ

Trước khi đưa finding vào backlog hoặc kết luận false positive, tự hỏi:

1. **Bug pattern:** Loại nguy cơ nào được nói tới? Có phải runtime bug, security vulnerability hay policy?
2. **Rule:** Mã luật và điều kiện phát hiện chính xác là gì? Có threshold, severity override hoặc exclusion không?
3. **Detector:** Cần AST, bytecode, dataflow, symbolic, taint, heap/alias hay model thư viện nào?
4. **Evidence:** Có đường dữ liệu, path condition, giá trị, receiver hoặc đích gọi đủ để xác minh không?
5. **Version:** Analyzer, rule pack, model, Java target và application revision nào đã tạo finding?
6. **Scope:** Thành phần/call graph nào được quét; phần nào bị bỏ qua hoặc timeout?
7. **Classification:** Lỗi thật, false positive có chứng minh, chấp nhận rủi ro hay còn chưa xác minh?
8. **Change history:** Cảnh báo xuất hiện do thay code, nâng detector, đổi profile hay migrate rule ID?
9. **Action:** Sửa invariant và nguyên nhân thật, cải thiện detector/rule, hay suppress hẹp có lý do?

## 18. Tổng kết

1. **Bug pattern** mô tả **họ vấn đề**; nó là khái niệm trước khi có mã phát hiện.
2. **Rule** quy định **thuộc tính/điều kiện cần kiểm tra**, ID và metadata/chính sách.
3. **Detector** là **thuật toán hoặc cấu phần thực thi** việc tìm bằng chứng và tạo finding.
4. **Implementation version** xác định **bản mã và mô hình cụ thể** của detector/engine; cùng rule ID vẫn có thể cho kết quả khác khi phiên bản đổi.
5. **Finding instance** là một cảnh báo cụ thể tại một vị trí hoặc đường dữ liệu; nhiều finding có thể thuộc cùng một rule.
6. **Configuration/profile** ảnh hưởng luật bật, ngưỡng, severity, exclusions và ngân sách; phải lưu riêng với implementation version.
7. Để đánh giá chất lượng, cần **positive/negative regression tests**, bằng chứng đường lỗi, đo false positive/negative và so sánh cùng bản mã khi nâng cấp.
8. Một rule đã `PASS` chỉ mang ý nghĩa trong **phạm vi mô hình và chính sách của nó**; không phải bảo đảm toàn hệ thống không có lỗi.

**Kết luận:** Muốn hiểu và quản trị phân tích tĩnh Java, đừng gộp “mẫu lỗi”, “luật”, “bộ phát hiện”, “cảnh báo” và “phiên bản triển khai” thành một nhãn. **Mẫu lỗi nói về điều có thể sai; luật xác định điều cần kiểm tra; detector quyết định cách tìm bằng chứng; phiên bản triển khai quyết định hành vi cụ thể của phép kiểm tra ở một thời điểm.** Phân biệt đúng những tầng này giúp đọc cảnh báo khách quan, xử lý false positive có căn cứ và duy trì kết quả nhất quán khi công cụ được đưa vào IDE, build và CI.
