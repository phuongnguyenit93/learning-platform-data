# PMD và luật cấu trúc, ngữ nghĩa theo khả năng từng luật

Trong dự án Java, một lệnh `pmd check` có thể chỉ ra một khối `catch` rỗng, biến cục bộ không được dùng, phương thức có độ phức tạp cao hoặc một cách sử dụng API dễ gây lỗi. Vì các cảnh báo cùng đến từ **PMD**, người mới học dễ nghĩ rằng chúng đều được chứng minh bằng cùng một thuật toán phân tích luồng dữ liệu. Thực tế không phải vậy.

**PMD là một nền tảng phân tích tĩnh với nhiều rule khác nhau.** Một số rule chỉ cần duyệt **cây cú pháp trừu tượng (AST)**; một số cần hiểu **symbol, kiểu hoặc cách sử dụng tên**; một số đánh giá **thước đo cấu trúc**, và những rule khác có thể tận dụng thêm thông tin ngữ nghĩa được framework cung cấp. Khả năng của **một rule cụ thể** mới quyết định một cảnh báo chứng minh điều gì, chứ không phải chỉ nhãn “PMD”.

Bài thuộc chương **Công cụ Java** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Mục tiêu là hiểu PMD trong bức tranh lớn của phân tích tĩnh mã nguồn/bytecode Java, từ biểu diễn chương trình, độ chính xác của rule, cách đọc false positive cho đến cấu hình IDE, Maven, Gradle và CI.

> **Nguyên tắc trọng tâm:** PMD có thể kiểm tra nhiều loại quy tắc, nhưng **không được suy ra rằng mọi PMD rule đều phân tích luồng điều khiển, luồng dữ liệu liên phương thức, taint hoặc mọi đường thực thi**. Hãy đọc đúng định nghĩa, tiền đề và giới hạn của từng rule.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích PMD phân tích Java chủ yếu từ **source**, dùng parser/AST và các thông tin bổ sung tùy rule.
2. Phân biệt rule **cú pháp/cấu trúc**, **symbol/type-aware**, **heuristic/metric**, và rule có lập luận ngữ nghĩa sâu hơn.
3. Đọc rule ID, mô tả, priority, message, code location và điều kiện áp dụng để biết cảnh báo có nghĩa gì.
4. Viết và cấu hình một ruleset nhỏ cho dự án Java mà không giả định mọi rule đều có độ bao phủ giống nhau.
5. Hiểu giới hạn của PMD đối với **nullness, taint, alias, exception flow, interprocedural analysis** so với các công cụ chuyên biệt.
6. Phân tích false positive, false negative, lỗi phạm vi quét và cách kiểm chứng một rule bằng ví dụ **vi phạm / không vi phạm**.
7. Xây quy trình kiểm tra PMD qua IDE, build và CI có báo cáo, chất lượng gate và chứng cứ thực thi.

## 1. PMD là gì và giải quyết loại vấn đề nào?

**PMD** là hệ sinh thái kiểm tra mã nguồn dựa trên rule. Với Java, nó đọc mã, phân tích cấu trúc và tạo finding theo các quy tắc đã bật. Tùy phiên bản, PMD có thể hỗ trợ nhiều ngôn ngữ và cả khả năng như tìm mã sao chép bằng thành phần riêng **CPD (Copy/Paste Detector)**.

PMD Java thường được dùng để phát hiện:

- **Mẫu code đáng ngờ**: khối `catch` rỗng, xử lý exception thiếu cân nhắc, sử dụng API có nguy cơ.
- **Code không cần thiết**: khai báo hoặc phần mã không được sử dụng theo điều kiện rule.
- **Quy tắc maintainability/design**: method quá phức tạp, số nhánh lớn, cách chia trách nhiệm chưa hợp lý.
- **Style/best practices**: các mẫu viết code gây khó đọc hoặc trái quy ước dự án.
- **Một số mẫu liên quan bảo mật hoặc đa luồng** khi có rule tương ứng.

Điều cần nhấn mạnh: đây là **các nhóm mục đích**, không có nghĩa mọi rule trong nhóm đều hoạt động như một bộ chứng minh an toàn cho mọi lần thực thi.

### 1.1. Nhận diện kết quả PMD

Một finding PMD thường có những đặc tính:

| Trường | Ý nghĩa | Lưu ý khi đọc |
|---|---|---|
| **Rule ID / tên rule** | Xác định chính xác luật phát hiện | Quan trọng hơn tên category |
| **Message** | Mô tả điều kiện mà rule cho là vi phạm | Không luôn là bằng chứng tồn tại bug runtime |
| **Location** | File, dòng/cột hoặc phạm vi AST | Là vị trí rule gắn cảnh báo, không nhất thiết là nguồn lỗi |
| **Priority** | Mức ưu tiên do rule/cấu hình định nghĩa | Không mặc định là xác suất lỗi hoặc CVSS |
| **Rule description** | Tiền đề và mẫu mà rule cần thấy | Cần đọc trước khi kết luận false positive |
| **Configuration/properties** | Ngưỡng, ngoại lệ hoặc tùy chọn rule | Khác cấu hình có thể tạo kết quả khác nhau |

Một chương trình có thể có 0 finding PMD nhưng vẫn tồn tại NPE, SQL injection hoặc deadlock mà **ruleset và mô hình thực tế không phát hiện**.

## 2. PMD khác compiler Java thế nào?

Compiler `javac` có nhiệm vụ chuyển mã Java hợp lệ thành bytecode và phát hiện những lỗi ngôn ngữ/kiểu mà quá trình biên dịch yêu cầu. PMD đọc mã để kiểm tra thêm các **quy tắc chất lượng hoặc mẫu lỗi** không nhất thiết bị Java cấm.

Ví dụ:

```java
final class OrderService {
    void notifyAdmin() {
        try {
            sendNotification();
        } catch (RuntimeException ignored) {
            // Không ghi log, không xử lý, không ném lại.
        }
    }

    private void sendNotification() {
        throw new IllegalStateException("simulated failure");
    }
}
```

Đoạn code có thể **biên dịch**, dù khối `catch` rỗng khiến lỗi bị nuốt. Một rule như **`EmptyCatchBlock`** (nếu được bật và trường hợp khớp điều kiện phiên bản) có thể cảnh báo.

Tuy nhiên, từ “khối catch rỗng” không thể suy ra luôn có **bug nghiệp vụ**. Có trường hợp chương trình được thiết kế để bỏ qua một exception cụ thể; khi đó cần giải thích và kiểm tra hợp đồng, không chỉ sửa để hết cảnh báo.

### 2.1. PMD không thực thi code

Khi PMD duyệt source, nó không cần gọi `notifyAdmin()` hay kích hoạt exception thật. Nó phân tích **biểu diễn của chương trình**. Vì thế:

- Có thể phát hiện mẫu đáng ngờ trên code ít được chạy.
- Không cần bộ input test cụ thể cho mỗi câu lệnh.
- Có thể tạo **false positive** khi một rule dùng heuristic chung nhưng dự án có ngoại lệ hợp lệ.
- Có thể bỏ sót lỗi cần mô hình runtime/heap/call graph mà rule không hỗ trợ.

Phân tích tĩnh và kiểm thử động nên **bổ trợ nhau**, không dùng một kết quả thay thế mọi lớp bằng chứng khác.

## 3. Pipeline khái niệm khi PMD phân tích Java

Luồng xử lý rút gọn:

```text
        [Repository / Java source files]
                       |
              include / exclude
                       v
                [Java parser]
                       |
                       v
        [AST + symbol/type information
              nếu cần và khả dụng]
                       |
                       v
          [Các rule đã cấu hình]
             /        |       \
        AST rule   symbol   metric/API
             \        |       /
                       v
                 [Violations]
                       |
             suppressions/filters
                       v
             [Report: XML/text/...]
                       |
                [Build / CI gate]
```

Các bước trên là **mô hình khái niệm**, không phải cam kết PMD luôn xây đủ CFG, call graph hoặc data-flow state cho mọi rule.

### 3.1. Vì sao AST rất phù hợp với nhiều rule?

AST biểu diễn cấu trúc như:

```text
MethodDeclaration
  └── Block
      └── TryStatement
          ├── TryBlock
          └── CatchClause
              └── Block
                  └── (không có statement)
```

Một rule kiểm tra `catch` rỗng có thể tìm `CatchClause` rồi kiểm tra nội dung block. Nó **không cần chạy chương trình**, không cần lập bản đồ mọi object trên heap để nhận diện cấu trúc ấy.

Tương tự, rule đo độ phức tạp có thể đếm những cấu trúc điều khiển theo một metric xác định. Đây là lợi thế về **tốc độ và khả năng giải thích**, nhưng không biến metric thành bằng chứng lỗi chắc chắn.

### 3.2. Type và symbol bổ sung điều gì?

Xét:

```java
void add(java.util.Set<String> names, String name) {
    names.add(name);
}
```

Nhìn mỗi tên `add` không đủ để biết đây là thao tác trên `Set`, một overload trong lớp tự viết, hay API khác. Thông tin kiểu và symbol giúp rule phân biệt:

- Receiver thuộc class/interface nào?
- Method nào có thể được gọi theo **phân giải tĩnh**?
- Biến nào là local, tham số hay field?
- Hai identifier cùng tên có phải cùng symbol?
- Annotation hoặc contract nào xuất hiện trong source/classpath?

Nhưng có kiểu/symbol **không tự động cho phép** suy ra dữ liệu nhạy cảm truyền qua 10 phương thức hoặc mọi hiệu ứng side-effect ở runtime.

## 4. Bốn mức khả năng của rule: đừng đánh đồng

Có thể xem khả năng theo một phổ, không phải một bậc xếp hạng cứng:

| Mức thông tin | Câu hỏi rule có thể trả lời | Ví dụ về loại rule | Điều chưa được chứng minh |
|---|---|---|---|
| **Cấu trúc AST** | Có một node/cấu trúc cú pháp không? | Khối catch rỗng | Nhánh đó có khả thi không, lỗi có xảy ra không |
| **Symbol / type-aware** | Tham chiếu nào đến symbol, kiểu/API nào? | Local unused, API usage check | Tất cả đường chạy liên phương thức |
| **Metric / heuristic** | Cấu trúc vượt ngưỡng hoặc trông đáng ngờ không? | Cyclomatic complexity, duplicate literals | Chương trình chắc chắn sai |
| **Phân tích ngữ nghĩa sâu** | Trạng thái/data flow thỏa bất biến nào ở điểm sử dụng? | Nullness/taint/typestate rule nếu tool có mô hình phù hợp | Mọi hành vi ngoài mô hình và phạm vi tool |

**Mỗi PMD rule có mức tiền đề khác nhau.** Một rule có thể kết hợp AST và type information hoặc dữ liệu khác. Không suy rằng nó làm **full path-sensitive, context-sensitive, interprocedural analysis** nếu tài liệu/implementation không nói vậy.

### 4.1. Hai câu “ngữ nghĩa” có nghĩa khác nhau

- **Hiểu ngữ nghĩa của API/type**: nhận biết lời gọi thuộc loại API nào, biết receiver có kiểu gì.
- **Chứng minh ngữ nghĩa thực thi**: trên mọi đường tới sink, một biến có thể null không, resource đã được đóng chưa, input có được sanitize đúng không.

Một rule thuộc loại thứ nhất có thể giúp báo lỗi chính xác hơn quy tắc tìm keyword, nhưng chưa đương nhiên đạt mức thứ hai.

## 5. Ví dụ 1 — `EmptyCatchBlock`: phát hiện cấu trúc trước, xét hợp đồng sau

Mẫu:

```java
static void saveQuietly(DataStore store, String key) {
    try {
        store.save(key);
    } catch (IllegalStateException ignored) {
        // Trống: rule có thể xem đây là cách nuốt lỗi.
    }
}
```

Trong ví dụ, `DataStore` là interface giả định của ứng dụng:

```java
interface DataStore {
    void save(String key);
}
```

Nếu rule được bật và khối `catch` thỏa tiêu chí của nó, PMD có thể báo cảnh báo tại `catch`.

**Điều có thể suy ra:** khối catch theo cấu trúc không có câu lệnh thực thi bình thường để xử lý lỗi.

**Điều chưa suy ra:** mọi lần gọi `saveQuietly` đều gặp exception; việc bỏ qua exception chắc chắn trái nghiệp vụ; hay lỗi có làm mất giao dịch.

### 5.1. Phân tích theo từng hợp đồng

- Nếu `save` ném `IllegalStateException` là lỗi phải báo cho caller, nên **ném lại**, bọc có nguyên nhân hoặc xử lý bằng chính sách đã thiết kế.
- Nếu lỗi là trường hợp kỳ vọng được phép bỏ qua, cần **ghi rõ vì sao**, test đúng behavior và xem rule/config hỗ trợ cách biểu đạt này thế nào.
- Nếu code chỉ thêm `System.out.println` để qua rule mà không xử lý lỗi đúng mục đích, cảnh báo có thể hết nhưng **chất lượng nghiệp vụ không tăng**.

Bản sửa minh họa theo hợp đồng không cho phép nuốt lỗi:

```java
static void save(DataStore store, String key) {
    try {
        store.save(key);
    } catch (IllegalStateException failure) {
        throw new IllegalStateException("Cannot save key: " + key, failure);
    }
}
```

Đây là lựa chọn ứng với hợp đồng giả định. Với hệ thống chứa dữ liệu nhạy cảm, nên tránh ghi secret hoặc dữ liệu khách hàng vào thông báo/log.

## 6. Ví dụ 2 — `UnusedLocalVariable`: sử dụng symbol, không chỉ nhìn tên

```java
static int total(int price, int count) {
    int subtotal = price * count;
    int temporary = subtotal + 1;
    return subtotal;
}
```

`temporary` được khai báo và gán nhưng **không có lời đọc sau đó** trong ví dụ. Một rule kiểu **`UnusedLocalVariable`** có thể chỉ ra biến không được dùng, mặc dù code vẫn biên dịch.

### 6.1. Vì sao tìm chuỗi tên biến là không đủ?

```java
final class Names {
    private int value;

    int method(int value) {
        int copy = value;
        {
            int other = copy;
            return other;
        }
    }
}
```

`value` trong `this.value` là field, còn `value` trong tham số là một symbol khác. Những local ở các block cũng có **scope** khác. Một rule phải dựa vào biểu diễn đã parse và tham chiếu symbol hợp lệ, không chỉ đếm số lần chuỗi ký tự xuất hiện trong source.

### 6.2. “Unused” không đồng nghĩa xóa dòng là an toàn

```java
static int compute(Counter counter) {
    int unused = counter.incrementAndGet();
    return 42;
}
```

Biến `unused` có thể không được đọc, nhưng **lời gọi** `incrementAndGet()` có side effect. Xóa cả dòng có thể đổi hành vi. Nếu chỉ cần effect, có thể giữ:

```java
static int compute(Counter counter) {
    counter.incrementAndGet();
    return 42;
}
```

Tùy rule và config, cảnh báo unused local biến mất; nhưng reviewer vẫn phải xác nhận **side effect được mong muốn**. Đây là ví dụ quan trọng: rule giúp tìm dấu hiệu thừa, không chứng minh mọi refactor làm theo gợi ý đều bảo toàn ngữ nghĩa.

## 7. Ví dụ 3 — Complexity là tín hiệu thiết kế, không phải lỗi runtime

```java
static int shippingFee(int zone, boolean express, boolean fragile) {
    int fee = 10;

    if (zone > 3) {
        fee += 20;
    }
    if (express) {
        fee += 15;
    }
    if (fragile) {
        fee += 5;
    }

    return fee;
}
```

Một rule về **Cyclomatic Complexity** tính metric dựa trên các điểm quyết định theo định nghĩa công cụ, có thể xem phương thức có quá nhiều nhánh so với ngưỡng đặt ra không.

### 7.1. Metric có thể thay đổi theo công cụ và phiên bản

Cyclomatic complexity thường liên hệ với:

\[
V(G)=E-N+2P,
\]

trong một mô hình CFG có `E` cạnh, `N` đỉnh và `P` số thành phần liên thông theo giả định tương ứng. Tuy nhiên **rule công cụ thường tính từ cấu trúc chương trình theo quy ước riêng**, có thể khác trong cách xét `switch`, logic boolean ngắn mạch, `catch`, lambda hay pattern matching.

Vì vậy, **đừng tính tay rồi khẳng định điểm PMD chính xác** nếu chưa đối chiếu tài liệu rule và version đang chạy.

### 7.2. Ý nghĩa đúng của finding

- Một method nhiều quyết định có thể **khó hiểu, khó kiểm thử hoặc khó bảo trì**.
- Một method ngắn với độ phức tạp thấp **vẫn có thể bị SQL injection**.
- Một method độ phức tạp cao có thể là logic trạng thái cần thiết, có test tốt và đang được review.
- Hạ metric bằng chia method không cẩn thận có thể tạo coupling hoặc làm mất tính nhất quán nghiệp vụ.

Do đó, complexity rule là **thước đo heuristic** và cần kết hợp code review, không phải kết luận “phương thức này sai”.

## 8. Ví dụ 4 — Dùng API và kiểu có thể giúp rule, nhưng còn giới hạn

```java
static void addName(java.util.Set<String> names, String name) {
    names.add(name);
}
```

`Set.add` trả `boolean` cho biết tập có thay đổi hay không. Bỏ giá trị trả về **có thể hợp lệ** nếu chỉ muốn bảo đảm phần tử hiện diện. Nếu một rule cấm bỏ **mọi non-void return**, nó sẽ tạo nhiều false positive.

Ngược lại:

```java
static String normalize(String raw) {
    raw.trim();             // String là immutable; giá trị mới bị bỏ.
    return raw;
}
```

Với `raw != null`, `trim()` không sửa object `String` gốc; nếu mục tiêu là chuẩn hóa thì phương thức ở ví dụ này **không làm đúng ý định**. Nếu `raw == null`, còn có thể gặp NPE.

Một rule chuyên về **return value của API immutable** cần có hiểu biết về hợp đồng `String.trim()`, không thể suy luận chỉ từ việc method trả `String` hay chỉ tên `trim`.

**Quan trọng:** các ví dụ này minh họa loại thông tin mà rule phân tích tĩnh **có thể** dùng. Không được tuyên bố một PMD ruleset bất kỳ **nhất định báo cả hai trường hợp** nếu chưa kiểm tra rule cụ thể.

## 9. Vì sao PMD không tự đồng nghĩa một analyzer taint liên phương thức?

Xét luồng dữ liệu:

```java
static String fromRequest(String requestValue) {
    return requestValue;
}

static String makeSql(String owner) {
    return "SELECT * FROM users WHERE owner = '" + owner + "'";
}

static java.sql.ResultSet query(
        java.sql.Statement statement, String external)
        throws java.sql.SQLException {
    String value = fromRequest(external);
    String sql = makeSql(value);
    return statement.executeQuery(sql);
}
```

Giả sử `external` nhận input chưa tin cậy từ HTTP. Để chứng minh một đường SQL injection theo mô hình taint, bộ phân tích phải hiểu:

1. `external` là **source**.
2. `fromRequest` trả giá trị đầu vào mà không làm sạch.
3. `makeSql` nối giá trị vào **cấu trúc SQL**.
4. `executeQuery` là **sink** và string được dùng làm SQL statement.
5. Những callee, đường đi và điều kiện runtime là khả thi trong scope.

Đây là phân tích **liên phương thức, theo luồng dữ liệu và ngữ cảnh sink**, khác căn bản với một XPath rule chỉ nhìn thấy có `String` concatenation ở gần `executeQuery`.

### 9.1. Có rule PMD liên quan security không?

PMD có thể có **những rule kiểm tra một số mẫu security hoặc code dễ gây lỗi** tùy ruleset/version. Nhưng **category mang tên “security” không đủ để kết luận công cụ thực hiện taint analysis đầy đủ**. Muốn biết khả năng phát hiện một lỗ hổng cụ thể, phải đọc **tài liệu rule, mã rule, test case và phạm vi đã quét**.

Khi yêu cầu là phân tích source-to-sink rộng, có thể cần công cụ chuyên biệt như **CodeQL, Semgrep với chế độ taint phù hợp, hoặc bộ phân tích security liên phương thức khác**, và vẫn phải xác minh cách cấu hình/call graph/sanitizer của công cụ đó.

### 9.2. Sửa ngữ nghĩa không phải tắt rule

Với JDBC, một hướng xử lý đúng là dùng `PreparedStatement` và bind **giá trị**:

```java
static int countByOwner(
        java.sql.Connection connection, String externalOwner)
        throws java.sql.SQLException {

    String queryText = "SELECT id FROM users WHERE owner = ?";
    int count = 0;

    try (java.sql.PreparedStatement statement =
            connection.prepareStatement(queryText)) {
        statement.setString(1, externalOwner);
        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                count++;
            }
        }
    }

    return count;
}
```

Đoạn này minh họa biện pháp **ngăn input trở thành cú pháp SQL**. Nó không chứng minh mọi thành phần query động đều an toàn (chẳng hạn tên bảng/cột do input quyết định vẫn cần kiểm soát riêng).

## 10. Nullness: rule cục bộ có thể báo, nhưng guard/path mới quyết định

Xem hai phương thức:

```java
static int unsafe(String value) {
    return value.length();
}

static int safe(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Nếu `value` có thể null, `unsafe(null)` có đường NPE. `safe` loại đường null trước khi dereference. Một rule chỉ thấy cú pháp `value.length()` không đủ để phân biệt hai trường hợp.

### 10.1. Mô hình data-flow cần thông tin gì?

Một phân tích nullness mạnh hơn có thể theo dõi:

```text
NULL, NON_NULL, MAYBE_NULL, UNREACHABLE

x = null            -> NULL
x = new Object()    -> NON_NULL nếu cấp phát hoàn tất
x = y               -> chuyển trạng thái theo y
if (x == null)      -> refine true/false edges
x = call()          -> dùng return contract/summary
x.method()          -> kiểm tra state tại program point
```

Đồng thời cần xem:

- `x` là local hay mutable field.
- Guard có **chi phối** dereference không.
- Có lời gọi làm field bị sửa qua alias không.
- Có exceptional edge, dynamic dispatch hoặc thiếu classpath không.
- Có nhánh không khả thi bị giữ trong abstraction không.

Không được mặc định mọi PMD rule NPE đều có đầy đủ cơ chế trên. **Khả năng của rule phải được xác nhận riêng.**

## 11. Resource leak: có `close()` trong method chưa đủ

```java
static int firstByte(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.InputStream in = java.nio.file.Files.newInputStream(path);
    int result = in.read();
    in.close();
    return result;
}
```

Nếu `read()` ném `IOException` sau khi mở stream, `in.close()` không chạy. Một rule phát hiện resource leak trên mọi đường cần xét **exception edges** và quyền sở hữu.

Mẫu sửa khi method sở hữu resource:

```java
static int safeFirstByte(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.InputStream in =
            java.nio.file.Files.newInputStream(path)) {
        return in.read();
    }
}
```

### 11.1. Đừng nhầm các mức bảo đảm

- Rule cấu trúc đơn giản có thể tìm resource tạo ở local và thiếu lời gọi `close()` trong một vùng source.
- Rule type-aware có thể phân biệt một số loại resource và phương thức close.
- Rule nhạy ngoại lệ/ownership có thể phân tích những đường thoát và chuyển quyền.
- Rule theo alias có thể biết `a` và `b` là cùng resource.

Việc PMD có **một rule liên quan resource** không chứng minh rule ấy triển khai đầy đủ cả bốn mức. Cần xem **định nghĩa, thuộc tính cấu hình và ví dụ thử nghiệm của rule**.

### 11.2. Chuyển ownership là một ngoại lệ ngữ nghĩa quan trọng

```java
static java.io.InputStream openForCaller(java.nio.file.Path path)
        throws java.io.IOException {
    return java.nio.file.Files.newInputStream(path);
}
```

Nếu hợp đồng là caller nhận ownership, việc method này không đóng stream **có thể hoàn toàn đúng**. Một rule không mô hình ownership transfer có thể báo false positive. Trước khi suppress, cần xác nhận caller thực sự đóng resource và API contract được ghi rõ.

## 12. Rule theo cấu trúc AST có những điểm mạnh riêng

Một số lỗi rất phù hợp với rule cú pháp:

- Không cho khối `catch` rỗng theo chính sách dự án.
- Không cho những construct bị cấm ở package production.
- Yêu cầu naming/annotation/convention nhất định.
- Cảnh báo dấu hiệu code thừa hoặc nhiều nhánh.
- Kiểm tra một mẫu API có rủi ro rõ ràng nếu phạm vi đủ cụ thể.

Chúng có ưu điểm:

1. **Dễ giải thích**: rule chỉ tới node/lựa chọn cú pháp gây cảnh báo.
2. **Chạy tương đối nhanh** so với phân tích toàn chương trình.
3. **Ít phụ thuộc trạng thái runtime** cho những quy tắc thuần cấu trúc.
4. **Phù hợp review code mới** khi yêu cầu của nhóm được viết thành điều kiện rõ ràng.
5. **Hữu ích trong IDE/build** để ngăn những mẫu khó bảo trì xuất hiện sớm.

Giới hạn:

1. Mẫu cú pháp có thể không tương đương lỗi runtime.
2. Cách viết khác cú pháp có thể tránh rule nhưng cùng rủi ro.
3. Thiếu type/callee/alias có thể tạo false positive hoặc false negative.
4. Một rule cấm rộng có thể áp sai trên code sinh hoặc API có hợp đồng đặc biệt.
5. Một warning dễ hiểu **không tự chứng minh mức tác động bảo mật**.

## 13. Ruleset: lựa chọn luật có chủ đích

PMD cho phép lựa chọn rule thông qua **ruleset**. Với Java, các rule được tổ chức theo category; tên category và rule có thể thay đổi qua các major version, vì thế cần xem **tài liệu của bản PMD thực tế**.

Một ruleset XML tối giản, mang tính ví dụ cho cách tham chiếu những rule được biết trong hệ sinh thái PMD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ruleset name="TeamJavaQuality"
         xmlns="http://pmd.sourceforge.net/ruleset/2.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <description>
        Bộ luật Java chọn lọc để review mã production.
    </description>

    <rule ref="category/java/errorprone.xml/EmptyCatchBlock"/>
    <rule ref="category/java/bestpractices.xml/UnusedLocalVariable"/>
</ruleset>
```

**Chú ý:** Đây là ví dụ minh họa định dạng và cách chỉ định rule. Cần kiểm tra **schema, tên category/rule, mức hỗ trợ Java và cấu hình chính xác của phiên bản đang cài** trước khi dùng. Không tự giả định cú pháp này hợp lệ với mọi bản PMD cũ/mới.

### 13.1. Vì sao chỉ bật rule cần thiết?

Bật quá nhiều rule cùng lúc mà không hiểu ý nghĩa có thể khiến:

- Developer ngập trong warning style ít liên quan.
- Một số rule áp dụng điều kiện trái với kiến trúc hoặc coding convention thực tế.
- Các finding đã tồn tại từ lâu cản trở việc bắt đầu kiểm soát **vi phạm mới**.
- Ngưỡng trùng hoặc rule cùng báo một vấn đề dưới nhiều tên.
- Team suppress rộng, vô tình ẩn cả bug mới.

Một chính sách tốt lựa chọn rule theo **rủi ro**, **tính phù hợp với codebase**, **khả năng giải thích** và **khả năng xử lý**.

### 13.2. Priority khác severity và confidence

Một rule có mức `priority` cao hơn theo cách định nghĩa của PMD **không tự là bug chắc chắn**. Đây là mức ưu tiên/rank được rule hoặc nhóm cấu hình. Severity của lỗ hổng và độ chắc chắn của kết luận là các chiều khác.

Ví dụ: method complexity cao có thể được ưu tiên refactor vì khó bảo trì nhưng vẫn thực thi đúng. Một lỗi NPE mức priority thấp hơn cũng có thể là rủi ro thật ở một đường hiếm.

## 14. Cấu hình property của rule cần dựa theo nghĩa của metric

Một số rule có **properties** để thay đổi ngưỡng hoặc cách kiểm tra. Với complexity, nhóm có thể muốn chỉ cảnh báo khi method có số quyết định vượt một mốc.

Mẫu XML giả định biểu diễn ý tưởng:

```xml
<!-- MINH HỌA VỀ Ý TƯỞNG: property và rule phải kiểm chứng với PMD version. -->
<rule ref="category/java/design.xml/CyclomaticComplexity">
    <properties>
        <property name="methodReportLevel" value="12"/>
    </properties>
</rule>
```

Hãy xác minh tên property, giá trị hợp lệ và cách tính metric theo đúng version; không coi đoạn trên là cấu hình đã được kiểm chứng trên dự án thực.

### 14.1. Quy trình thay ngưỡng đúng

1. Xác định **mục tiêu**: giảm nhiễu của một rule hay phản ánh thay đổi chuẩn kiến trúc?
2. Lấy một **bộ mẫu có nhãn**: vi phạm thật, trường hợp hữu ích và false positive.
3. Thử ngưỡng cũ/mới trên **cùng source/ruleset/version**.
4. Xem finding nào sẽ biến mất, nhất là lỗi thật đang được xử lý.
5. Kiểm tra tác động đến module quan trọng; không chỉ đếm tổng.
6. Đặt gate riêng cho rule nhạy cảm nếu cần.
7. Theo dõi sau thay đổi; có rollback nếu phát hiện bỏ sót.

Đổi ngưỡng không sửa code Java. Nó chỉ đổi **chính sách nhận diện hoặc báo cáo** theo rule.

## 15. Chạy PMD bằng CLI: biết chính xác đầu vào

Ở các bản PMD có giao diện lệnh dạng `pmd check`, một lệnh minh họa:

```bash
pmd check \
  -d src/main/java \
  -R config/pmd/ruleset.xml \
  -f text
```

Ký hiệu `\` xuống dòng phù hợp với các shell kiểu POSIX; ở PowerShell/cmd của Windows, hãy dùng cách xuống dòng của shell hoặc viết một dòng. Với version cũ, cú pháp CLI có thể **khác đáng kể**; không sao chép lệnh khi chưa đối chiếu help của bản đang dùng.

Ý nghĩa về mặt cấu hình:

- `-d` chỉ định nguồn đầu vào cần quét trong ví dụ CLI.
- `-R` chỉ định ruleset.
- `-f` chỉ định kiểu báo cáo.
- Các tùy chọn về encoding, auxiliary classpath, caching, error recovery hoặc output path cần tra ở **version đang cài**.

### 15.1. “Chạy thành công” không đồng nghĩa hoàn tất scope

Một CLI có thể chạy với đúng ruleset nhưng đầu vào `src/main/java` chỉ là một module nhỏ. Nếu code quan trọng nằm tại `gateway/src/main/java`, output `0 violations` không chứng minh gateway an toàn.

Cần ghi:

```text
tool/version       : PMD version in use
language           : Java
source directories : module A, module B, ...
ruleset            : exact file/hash
included units     : expected Java source files
excluded units     : approved exceptions
analysis errors    : parse/type-resolution errors
report             : path + commit/build ID
```

Không dùng **số finding** làm tín hiệu duy nhất của độ hoàn tất.

## 16. PMD trong Gradle: task và source set

Một cách tích hợp phổ biến là dùng plugin PMD của Gradle:

```kotlin
plugins {
    java
    pmd
}

pmd {
    ruleSetFiles = files("config/pmd/ruleset.xml")
    ruleSets = emptyList()
}
```

Đây là **ví dụ Gradle Kotlin DSL** theo ý tưởng cấu hình bộ rule riêng. Các property, cách khai báo và khả năng tương thích toolVersion phải kiểm tra với **Gradle/plugin version thực tế**. Không tự giả định Gradle/PMD đã được cài hoặc source set tùy biến tự động được quét.

Lệnh thường thấy:

```bash
./gradlew pmdMain
./gradlew check
```

Trong multi-project build có thể dùng task của subproject tương ứng:

```bash
./gradlew :gateway:pmdMain
```

Những lệnh này chỉ là **ví dụ**, không được thực thi trong bài. Muốn dùng, cần xác minh plugin đã áp dụng, task tồn tại, đầu vào đúng và `check` có liên kết với task mong muốn.

### 16.1. Những trạng thái task cần phân biệt

| Trạng thái | Ý nghĩa có thể có | Việc xác minh |
|---|---|---|
| `SUCCESS` | Task hoàn tất theo quy ước Gradle/plugin | Đúng file/rule/report chưa? |
| `NO-SOURCE` | Task không có input theo cấu hình | Có đáng lẽ phải có Java source không? |
| `SKIPPED` | Task không thực thi theo lý do build | Có điều kiện `onlyIf`, disable hay profile không? |
| `UP-TO-DATE` | Input/output được coi không đổi | Input fingerprint có đáng tin không? |
| `FROM-CACHE` | Dùng kết quả cache | Cache key có bao gồm ruleset/tool/version/classpath không? |
| `FAILED` | Task lỗi hoặc gate finding bị kích hoạt | Phân biệt vi phạm policy với lỗi công cụ |

**Không có cảnh báo** cộng với `NO-SOURCE` ở module bắt buộc là **INCOMPLETE**, không phải clean.

## 17. PMD trong Maven: plugin và lifecycle

Maven có thể chạy PMD qua **maven-pmd-plugin**. Cấu hình khái niệm:

```xml
<!-- Trích đoạn cấu hình minh họa trong pom.xml. -->
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-pmd-plugin</artifactId>
            <!-- Khóa version plugin theo build policy của dự án. -->
            <configuration>
                <rulesets>
                    <ruleset>config/pmd/ruleset.xml</ruleset>
                </rulesets>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Lệnh có thể dùng trong dự án đã khai báo plugin:

```bash
mvn -B -ntp pmd:check
```

Tùy Maven plugin/version/cấu hình, cần kiểm tra mục tiêu tạo report và mục tiêu check, cách bind execution vào `verify`, và yêu cầu classpath. **`mvn verify` không tự chứng minh PMD đã chạy** nếu plugin/goal chưa được gắn vào lifecycle của các module mong muốn.

### 17.1. Multi-module Maven

Một reactor có thể có:

```text
root-pom/
  api/
  domain/
  persistence/
  gateway/
```

Nếu PMD plugin chỉ cấu hình ở một module, hoặc profile CI loại trừ `gateway`, kết quả `0 violations` của module `api` không nói gì về code gateway.

Hãy kiểm tra:

- Effective POM và profile thực tế của module.
- Plugin goal nào đã chạy, report được tạo tại đâu.
- Scope `main`, `test` và generated code.
- Module nào bị skip hay không có source.
- Ruleset và suppression có đồng nhất với chính sách CI không.

## 18. Source-level PMD và bytecode-level SpotBugs có vai trò bổ sung

Hai công cụ không cùng đơn vị đầu vào chính:

| Tiêu chí | PMD Java | SpotBugs |
|---|---|---|
| **Đầu vào chính** | Java source/AST | JVM bytecode `.class`/`.jar` |
| **Mạnh ở đâu?** | Rule cấu trúc, code-quality, best practice và các mẫu API tùy rule | Bug patterns dựa trên bytecode, luồng/stack/semantics theo detector |
| **Điểm bất lợi thường gặp** | Độ sâu semantic khác nhau theo rule, phụ thuộc AST/type support | Không thấy trực tiếp mọi ý định của source, bytecode/version/classpath quan trọng |
| **Một finding chứng minh gì?** | Điều kiện của **PMD rule cụ thể** | Điều kiện của **SpotBugs detector cụ thể** |
| **Khi nào báo thiếu?** | File không thuộc scope, parser lỗi, rule chưa bật, thiếu thông tin type | Class chưa compile, artifact cũ, thiếu classpath hoặc detector chưa hỗ trợ |

**Không nên khẳng định** SpotBugs luôn chính xác hơn PMD hoặc mọi bug SpotBugs tìm được PMD không tìm được. Hai công cụ có **những rule và trade-off khác nhau**. Độ chính xác thực tế cần đánh giá bằng **bộ mẫu, version, rule configuration và phạm vi**.

### 18.1. PMD cũng khác Checkstyle và Error Prone

- **Checkstyle**: trọng tâm thường là coding conventions, style và kiểm tra cấu trúc.
- **Error Prone**: compiler plugin cho Java, kiểm tra bug patterns trong quá trình biên dịch với thông tin compiler/type.
- **SpotBugs**: phân tích bytecode.
- **PMD**: hệ sinh thái source rule rộng, có AST, các tiện ích symbol/type và những rule khác nhau.
- **Tool taint chuyên biệt**: có thể cần call graph, source/sink/sanitizer modeling và flow tracking.

Phân loại là **hướng tiếp cận nổi bật**, không phải một giới hạn tuyệt đối của tất cả phiên bản hoặc rule. Công cụ có thể mở rộng năng lực qua plugin, rule mới hay các thành phần tích hợp.

## 19. Một rule tìm lỗi cú pháp không tự chứng minh runtime path

Xét:

```java
static int readLength(String text, boolean fallback) {
    String chosen = text;

    if (fallback) {
        chosen = "available";
    }

    if (chosen == null) {
        return 0;
    }

    return chosen.length();
}
```

Một rule chỉ biết `chosen` từng nhận `text` có thể gắn nghi ngờ “có thể null”. Nhưng guard `chosen == null` với `return` bảo đảm **mọi đường tới dereference** đều có `chosen != null` (không có gán lại).

Một phân tích đúng về NPE phải xem **CFG**:

```text
chosen = text
      |
fallback?
 /        \
true      false
 |           |
chosen="available"
 \           /
    join
      |
 chosen == null?
 /           \
true         false
 |             |
return 0    chosen.length()
```

Nếu tool báo NPE ở lệnh cuối nhưng không giữ guard, đó là ứng viên false positive. Không nên kết luận chỉ từ việc trong method có gán `null` hay không.

### 19.1. Field và callback phức tạp hơn local

```java
final class Holder {
    String value;

    int length(Runnable callback) {
        if (value == null) {
            return 0;
        }

        callback.run();
        return value.length();
    }
}
```

`callback` có thể sửa field qua alias; thậm chí một thread khác có thể thay đổi field nếu không có đồng bộ phù hợp. Không được tự chuyển lập luận “local guard là đủ” sang mutable field.

Một static analyzer muốn quyết định trường hợp này có thể cần **heap effect, alias, context và concurrency assumptions**. Đừng đòi một rule AST-only phải chứng minh thuộc tính vượt phạm vi thiết kế của nó.

## 20. Viết rule tùy chỉnh: AST visitor so với XPath rule

PMD cho phép phát triển các rule tùy chỉnh; các cách tiếp cận phổ biến là **viết code rule bằng API của PMD** hoặc dùng **XPath dựa trên AST** khi loại điều kiện phù hợp.

### 20.1. Khi nào XPath phù hợp?

Ví dụ chính sách đội nhóm: “Không để `catch` không có statement trong code production”. Ta có thể hình dung rule XPath tìm những node `CatchClause` có block trống.

Giả mã ý tưởng:

```text
select AST CatchClause nodes
where block contains no executable statements
for each match: emit policy violation
```

Lưu ý: **đây là giả mã**, không phải XPath runnable; tên node, thuộc tính và XPath version phụ thuộc PMD/Java AST đang dùng. Khi viết rule thực, phải xem AST dump của đúng bản PMD và test cả case dương/âm.

Một XPath rule thường phù hợp khi:

- Điều kiện nằm trong **vùng AST cục bộ**.
- Không cần mô hình quá nhiều state qua nhánh hoặc lời gọi.
- Có thể diễn đạt rõ bằng selector và predicate.
- Độ chính xác được kiểm chứng bằng **fixture**.

### 20.2. Khi nào cần rule viết bằng Java?

Khi cần:

- Tích lũy nhiều dữ liệu qua traversal.
- Đối chiếu symbol/type hoặc ngữ cảnh nhiều node.
- Kiểm tra quan hệ phức tạp không thuận tiện với XPath.
- Truy cập API phân tích đặc thù được framework PMD hỗ trợ.

Rule viết bằng Java vẫn chịu giới hạn của **API, language level, metadata và mô hình** của phiên bản PMD. Việc tự tạo rule Java không mặc định có ngay một interprocedural taint engine.

### 20.3. Viết đặc tả rule trước implementation

Một bản đặc tả nên gồm:

```text
Rule name: TeamEmptyCatchPolicy
Purpose: Không nuốt exception ngoài những trường hợp được phép.
Scope: Production Java source, excluded generated sources theo policy.
Positive example: catch block empty, not explicitly approved.
Negative example: catch rethrows with cause, or approved documented handling.
Assumptions: Rule không chứng minh exception chắc chắn xảy ra.
Message: "Không để catch rỗng; xử lý lỗi hoặc giải thích ngoại lệ".
Severity/priority: Theo quy trình review của nhóm.
Tests: Parse modern Java syntax, nested catch, multi-catch, lambda, comments.
False-positive procedure: Review contract then narrow exception.
```

**Rule test không chỉ kiểm tra code khớp mẫu**, mà phải đảm bảo **code đúng không bị báo** và code có biến thể cú pháp nguy hiểm vẫn được phát hiện trong phạm vi có thể.

## 21. Vì sao một rule PMD có thể bị false positive?

### 21.1. Heuristic không tương đương hợp đồng nghiệp vụ

Rule complexity hoặc naming có thể xem code không phù hợp quy ước, nhưng nhóm có lý do chính đáng. Finding khi ấy là **vi phạm chính sách đã cấu hình** nếu đúng; gọi là false positive chỉ hợp lý nếu rule **đánh dấu sai điều kiện** hoặc chính sách được áp không đúng phạm vi.

Phân biệt:

- **True violation, accepted exception**: có vi phạm rule nhưng được phê duyệt.
- **False positive của rule**: code không vi phạm điều kiện thực sự mà rule định kiểm.
- **Policy mismatch**: rule hoạt động đúng như viết nhưng không phù hợp chuẩn đã duyệt.
- **Unknown**: chưa đủ bằng chứng về code, type, model hoặc đường đi.

### 21.2. Thiếu thông tin kiểu hoặc API

Một rule theo tên method `close()` có thể hiểu nhầm việc gọi `close` trên hai object khác nhau là đóng đúng resource. Một rule tìm tên method `validate` có thể coi đó là sanitizer dù implementation chỉ trả boolean.

Phải xem **ý nghĩa API và dữ liệu**, không chỉ tên phương thức.

### 21.3. Ngữ cảnh ngoài phạm vi

Một rule có thể chỉ đọc source file hiện tại, không biết callee hoặc implementation ở dependency khác. Nếu nó giả định callee có side effect hoặc return nullable quá rộng, cảnh báo có thể là false positive. Nếu giả định quá lạc quan, lại có thể bỏ sót lỗi thật.

**Không tự sửa code để thỏa một rule** nếu phép sửa phá contract nghiệp vụ. Cần xác minh cảnh báo trước.

## 22. Vì sao PMD có thể bỏ sót bug thật?

False negative không chỉ do “tool yếu” mà còn do thiết kế rule/scope:

1. **Rule chưa bật** trong ruleset.
2. **Source file không được đưa vào** vì include/exclude hoặc task thiếu.
3. **Parser không hỗ trợ syntax** hoặc có lỗi phân tích.
4. **Thiếu symbol/type/classpath** làm rule không phân giải được API.
5. **Mẫu lỗi không khớp heuristic** dù hành vi nguy hiểm.
6. **Lỗi liên phương thức, alias, exceptional path** vượt năng lực rule cụ thể.
7. **Suppression/baseline/filter** ẩn finding mới.
8. **Task bị SKIPPED/NO-SOURCE** hoặc report được lấy từ cache/artifact khác.
9. **Rule không thiết kế để tìm loại bug ấy**, dù category nghe có vẻ liên quan.

### 22.1. Ví dụ “không có finding” nhưng code vẫn sai

```java
final class PermissionCheck {
    static boolean allowed(String role) {
        return "ADMIN".equals(role);
    }

    static void dangerous(String role) {
        boolean checked = allowed(role);
        System.out.println(checked);
        performSensitiveAction();
    }

    static void performSensitiveAction() {
        // Thao tác giả định có rủi ro.
    }
}
```

Một rule “không bỏ qua return value” có thể không báo vì `checked` đã được dùng để in log. Nhưng **kết quả kiểm tra không chặn** hành động nhạy cảm.

Đây là ví dụ ranh giới: kiểm tra **đã dùng return** và kiểm tra **phân quyền được thực thi đúng** là hai thuộc tính khác nhau. Ngay cả một phân tích tĩnh chạy đầy đủ cũng chỉ có thể kết luận về **những thuộc tính mà rule thực sự mô hình**.

## 23. Phân biệt rule theo mẫu, data-flow analyzer và CPD

PMD còn gắn với **CPD**, công cụ tìm đoạn mã giống nhau (*code clone detection*). Đây là một loại bài toán riêng:

| Thành phần / loại kiểm tra | Câu hỏi | Dữ liệu và giới hạn |
|---|---|---|
| **PMD Java rule** | Có vi phạm quy tắc ở source không? | AST, symbol/type và rule-specific semantics |
| **Data-flow/taint rule chuyên biệt** | Data nguy hiểm tới sink trên đường khả thi nào? | CFG/call graph/summary; giới hạn alias/path/context |
| **CPD** | Hai vùng source có giống nhau theo token/ngưỡng không? | Similarity không chứng minh bug hay cùng hành vi |
| **Architecture rule** | Class/package/module phụ thuộc sai tầng không? | Dependency graph và policy được khai báo |
| **Build dependency analysis** | Artifact nào kéo theo artifact nào? | Manifest/resolution, không phải CFG |

Vì CPD tìm clone, việc **hai method trùng nhau** chưa tự có nghĩa một method gây lỗi runtime. Ngược lại, hai method khác văn bản nhưng đều bị NPE có thể không được CPD nhóm lại.

Một dashboard có thể hiển thị PMD và CPD cạnh nhau; khi đọc finding phải **xem tool/rule type**.

## 24. Triage finding PMD theo phương pháp có bằng chứng

Khi thấy một finding, tránh hai phản ứng cực đoan: **sửa ngay không xem contract** hoặc **suppress ngay vì cho rằng PMD chỉ là style**.

Quy trình đề xuất:

1. **Xác định rule:** tên, category, priority, properties và version.
2. **Đọc mô tả:** rule tìm điều kiện cấu trúc, heuristic hay semantic nào?
3. **Đọc vị trí:** symbol/method/block nào được báo; source thuộc module/ruleset nào?
4. **Xem code xung quanh:** nhánh điều kiện, side effect, exception, API contract, alias.
5. **Tách sự thật khỏi suy luận:** “catch rỗng” có thể đúng cấu trúc, nhưng “data loss chắc chắn” cần bằng chứng khác.
6. **Xác minh positive:** tạo một input/test hoặc chứng minh rule condition khớp.
7. **Xác minh negative:** biến thể an toàn có bị báo nhầm không?
8. **Quyết định:** sửa code, điều chỉnh rule-specific policy, thêm test, hoặc exception hẹp có lý do.
9. **Chạy lại:** compile, test và PMD trên đúng scope; kiểm tra finding cũ, mới.
10. **Kiểm tra completeness:** parse failure, skipped module, stale report, rule disabled.

### 24.1. Bảng triage minh họa

| Rule/nhóm | Câu hỏi khi xem finding | Dạng xử lý tốt |
|---|---|---|
| `EmptyCatchBlock` | Catch có cố tình bỏ exception không? Hậu quả gì? | Xử lý hoặc document rõ, không che cả class |
| `UnusedLocalVariable` | Xóa local có làm mất side effect không? | Refactor bảo toàn hành vi |
| Complexity | Ngưỡng phản ánh maintainability mục tiêu chưa? | Tách trách nhiệm có test, hoặc waiver có lý do |
| API usage | Rule có phân giải đúng API và contract không? | Dùng API đúng, cập nhật rule/model khi cần |
| Resource-related | Ownership, exceptional exit, try-with-resources? | Fix leak thật; false positive cần bằng chứng |
| Security-related | Rule có source/sink/taint semantics hay chỉ mẫu cú pháp? | Bổ sung analysis/test phù hợp và review rủi ro |

## 25. Suppression và baseline: tránh che lỗi mới

Giả sử `InvoiceService.java` có một cảnh báo complexity đã được xem xét và phê duyệt. Nếu để giải quyết nó, nhóm loại cả thư mục `billing/**` khỏi PMD, mọi warning PMD mới trong đó có thể bị bỏ qua.

Một quyết định ngoại lệ hợp lý cần:

- **Rule ID** xác định.
- **Vị trí/logical finding** hẹp nhất mà tool hỗ trợ.
- **Lý do** có bằng chứng, không chỉ “tool noisy”.
- **Owner**, người duyệt, hạn review.
- **Ảnh hưởng tới các rule khác** và code production.
- **Sentinel regression** để một warning mới cùng file/module vẫn được thấy.
- **Khả năng tái thẩm định** khi code, tool hoặc ruleset thay đổi.

### 25.1. Đừng coi suppression là sửa bug

```text
Before:
    Rule X reports one warning at Method A.

After:
    @SuppressWarnings (...) covers entire Class A.
    Dashboard shows zero warnings.
```

Kết quả này **không chứng minh** code Method A đúng hơn, và còn có thể che Method B được thêm sau. Một ngoại lệ quá rộng là **giảm phạm vi quan sát**, không phải tăng mức an toàn.

### 25.2. Baseline cần định danh issue đủ hẹp

Nếu baseline chỉ dùng khóa `(rule, file)`, hai cảnh báo khác nhau trong cùng file có thể bị nhận nhầm là một. Nên dùng logical finding hoặc fingerprint đủ tốt, phân loại ambiguous match và yêu cầu review khi có code change đáng kể.

## 26. CI quality gate: phải kiểm tra phạm vi trước số finding

Một gate đơn giản:

```text
[Build/compile đúng module?]
             |
             v
[PMD task thực sự chạy?]
        /          \
      không         có
       |             |
 INCOMPLETE     [Scope/ruleset đúng?]
                  /        \
                không       có
                 |           |
            INCOMPLETE   [Parse/rule hoàn tất?]
                           /       \
                         không      có
                          |          |
                     INCOMPLETE   [Raw findings]
                                     |
                             [Approved exceptions]
                                     |
                          Policy violations còn?
                               /       \
                              có       không
                              |          |
                             FAIL       PASS
```

Đây là **mô hình thiết kế**, không phải một lệnh PMD dựng sẵn. Cách CI xử lý exit code phụ thuộc tool, plugin và policy.

### 26.1. Thực tế cần kiểm tra

| Tín hiệu | Nếu thiếu thì sao? |
|---|---|
| Commit + artifact provenance | Có thể đọc report của code cũ |
| Source inventory theo module | Có thể bỏ mã quan trọng ngoài include |
| Ruleset/rule IDs | Có thể 0 finding vì rule chưa bật |
| Parser/type resolution errors | Một số rule không có thông tin để chạy đúng |
| Suppression/baseline diff | Finding mới có thể bị ẩn |
| Report số tệp/class, trạng thái task | `NO-SOURCE` hoặc `SKIPPED` có thể bị xem là xanh |
| Quality gate policy | Một report có violation nhưng wrapper vẫn exit 0 |
| Test regression cho fix | Không chứng minh hành vi code được sửa đúng |

Không mặc định **0 findings = PASS**. Chỉ công nhận **PASS cho phạm vi/rule đã khai báo** sau khi chứng minh mọi đơn vị bắt buộc hoàn tất và ngoại lệ hợp lệ.

### 26.2. PMD và test nên hỗ trợ lẫn nhau

- PMD báo khối catch rỗng → test giả lập exception để biết hệ thống xử lý đúng không.
- PMD báo biến unused → test side effects trước/sau refactor.
- PMD báo complexity → review và test các nhánh nghiệp vụ chính.
- PMD không báo NPE → test null input và dùng analyzer nullness phù hợp nếu rủi ro cần.
- PMD không báo SQL injection → kiểm tra JDBC parameter binding và chạy security/taint analysis thích hợp.

Đây là cách dùng **đúng phạm vi** của PMD, tránh kỳ vọng nó thay thế mọi loại kiểm chứng.

## 27. Tình huống tổng hợp: cùng báo cáo “0 PMD violations” nhưng ý nghĩa khác nhau

Giả sử dự án gồm:

```text
shop/
  api/          50 Java production files
  gateway/      35 Java production files
  billing/      45 Java production files
  total/       130 Java production files
```

Chính sách yêu cầu những rule PMD bắt buộc chạy trên cả 130 file. Có ba kết quả giả định:

### 27.1. Lần A — quét hoàn tất

```text
Expected files:               130
Successfully parsed/analyzed: 130
Required rules completed:     yes
New unaccepted findings:        0
Result:                       PASS
```

Phát biểu đúng: 130 file đã được phân tích theo ruleset đã cấu hình và không có finding mới vượt policy. Không có nghĩa mã không có NPE hay SQL injection ngoài khả năng ruleset.

### 27.2. Lần B — module gateway không chạy

```text
Expected files:               130
Analyzed:                      95
Skipped gateway:               35
Reported violations:            0
Result:                 INCOMPLETE
```

Không thể công nhận clean vì những file bắt buộc chưa có kết quả.

### 27.3. Lần C — rule bị disable

```text
Expected files:               130
Analyzed with current rules:   130
Required rule EmptyCatchBlock: DISABLED
Other findings:                 0
Result:                 INCOMPLETE for required policy
```

File có thể được parse đầy đủ nhưng **rule bắt buộc không được thực thi**. Đơn vị coverage nên là **(file/class, rule)** nếu cần xác minh từng rule cụ thể.

### 27.4. Bài học từ tình huống

Ba lần đều có thể hiển thị `0 violations`; chỉ lần A đạt điều kiện **hoàn tất đúng policy**. Lần B thiếu **file scope**, lần C thiếu **rule scope**. Không giải quyết chúng bằng cách đổi priority hoặc thêm suppression.

## 28. Bài tập tự kiểm tra

### Bài 1 — Định vị khả năng rule

Một rule tìm `catch` rỗng bằng AST. Nó có chứng minh mọi exception tại block đó bị ném trong production không? Vì sao?

### Bài 2 — Compiler và PMD

Đoạn code có một biến local được gán rồi không dùng, nhưng Java compile thành công. Điều này có mâu thuẫn không? Loại rule PMD nào có thể báo?

### Bài 3 — Side effect khi xóa code

```java
int unused = counter.incrementAndGet();
return 5;
```

Nếu PMD báo unused local, có thể xóa cả câu lệnh đầu mà chắc chắn giữ nguyên hành vi không? Cách refactor nào thích hợp nếu side effect được yêu cầu?

### Bài 4 — Complexity

Một method có complexity cao. Có thể kết luận method có bug runtime không? Nêu một trường hợp cảnh báo vẫn có giá trị cho maintainability.

### Bài 5 — Nullness qua guard

```java
if (name == null) return 0;
return name.length();
```

Giả sử `name` là local reference không bị gán lại. Một rule báo possible NPE ở dòng cuối cần được kiểm tra bằng lập luận nào?

### Bài 6 — Taint

Một lời gọi `Statement.executeQuery(sql)` dùng string được tạo từ input ngoài qua ba helper method. Vì sao rule chỉ quét cú pháp `executeQuery` tại một method có thể bỏ sót nguy cơ hoặc báo giả? Cần thông tin nào?

### Bài 7 — Resource leak

```java
InputStream in = Files.newInputStream(path);
int result = in.read();
in.close();
return result;
```

Điều kiện nào dẫn tới resource chưa được đóng? Sửa theo nghĩa API nào khi method sở hữu stream?

### Bài 8 — Ruleset

Một nhóm bật rule `EmptyCatchBlock` và `UnusedLocalVariable`. Có thể nói dự án đã được kiểm tra đầy đủ SQL injection và concurrency safety không? Vì sao?

### Bài 9 — Source vs bytecode

PMD source scan `gateway` thành công, nhưng SpotBugs chỉ có class `api`. Có thể kết luận mọi module có kết quả bytecode bug analysis không? Cần kiểm tra gì?

### Bài 10 — Property ngưỡng

Team tăng ngưỡng complexity để giảm warnings. Hành vi chương trình có thay đổi không? Những bằng chứng nào cần trước khi áp dụng toàn dự án?

### Bài 11 — Custom rule

Bạn muốn cấm một mẫu AST đơn giản trong code production. Khi nào XPath có thể đủ? Nêu những trường hợp cần rule Java hoặc một công cụ semantic chuyên biệt hơn.

### Bài 12 — Annotation suppression

Một developer thêm `@SuppressWarnings("all")` lên class có một warning style. Vì sao không nên chấp nhận ngay? PMD có mặc định hiểu key đó không?

### Bài 13 — Scope CI

PMD báo 0 violation, nhưng `gateway:pmdMain` có `NO-SOURCE` trong khi module này có 35 Java files bắt buộc. Gate đúng là gì?

### Bài 14 — Triage

PMD báo một rule mà team chưa biết ý nghĩa. Hãy mô tả tối thiểu năm bước xác minh trước khi quyết định sửa hoặc suppress.

### Bài 15 — Bốn nhóm finding

Phân biệt: `EmptyCatchBlock`, `CyclomaticComplexity`, source-to-SQL taint và CPD duplicate block. Mỗi nhóm cần bằng chứng gì và có đồng nghĩa bug runtime không?

### Gợi ý đáp án

- **Bài 1:** Không. AST cho thấy cấu trúc `catch` trống, không chứng minh exception chắc chắn được ném khi chạy hoặc bỏ exception trái nghiệp vụ.
- **Bài 2:** Không mâu thuẫn. Java cho phép nhiều cấu trúc hợp lệ nhưng không tuân coding guideline. Rule như `UnusedLocalVariable` có thể phát hiện.
- **Bài 3:** Không, vì `incrementAndGet()` có side effect. Nếu cần tăng counter thì giữ `counter.incrementAndGet();` và bỏ local không dùng.
- **Bài 4:** Không. Complexity là tín hiệu số nhánh/khó duy trì; có ích khi method dài, nhiều nhánh, khó bao phủ test, nhưng không chứng minh lỗi runtime.
- **Bài 5:** Nhánh tới `length()` chỉ xảy ra khi `name != null`, local không đổi, nên receiver không null. Kiểm tra CFG, symbol và việc không có phép gán lại.
- **Bài 6:** Cần source, propagation qua helper/return, string construction, sink, sanitization/parameter binding, call graph và đường khả thi.
- **Bài 7:** `read()` ném `IOException` sau khi stream được mở sẽ bỏ qua `close()`. Nếu method sở hữu, dùng `try (InputStream owned = Files.newInputStream(path)) { return owned.read(); }`.
- **Bài 8:** Không. Hai rule kiểm tra những thuộc tính cụ thể, không bao phủ SQL taint và concurrency safety tổng quát.
- **Bài 9:** Không. Input source và bytecode khác nhau, SpotBugs chưa có class gateway; cần kiểm tra build output, task, classpath, module scope.
- **Bài 10:** Không, ngưỡng chỉ đổi cách rule báo. Cần bộ mẫu, mức rủi ro, danh sách finding bị ẩn, quy tắc ưu tiên và thử trên cùng version/scope.
- **Bài 11:** XPath phù hợp điều kiện AST cục bộ. Symbol/type phức tạp có thể cần rule Java; flow-sensitive/interprocedural taint có thể cần engine chuyên biệt.
- **Bài 12:** Scope quá rộng có thể che warning mới. Semantics key `"all"` phụ thuộc compiler/analyzer và version; không mặc định PMD hỗ trợ giống mọi tool.
- **Bài 13:** `INCOMPLETE`: module bắt buộc chưa được phân tích, dù report rỗng. Kiểm tra task wiring, source set và inventory.
- **Bài 14:** Xác định rule/version, đọc mô tả/properties, kiểm tra code và hợp đồng, xác minh đường/AST positive, tìm negative false positive, kiểm tra scope, rồi mới sửa/suppress.
- **Bài 15:** `EmptyCatchBlock` là cấu trúc; `CyclomaticComplexity` là metric; taint cần source–propagation–sink; CPD tìm similarity. Không nhóm nào chỉ nhờ tên đã chứng minh mọi bug runtime.

## 29. Checklist áp dụng PMD đúng cách

- [ ] Hiểu **PMD chủ yếu đọc Java source**, không nhầm với bytecode analyzer.
- [ ] Biết **rule ID, category, priority, properties và version** chính xác.
- [ ] Đã phân biệt **AST pattern, symbol/type information, metric heuristic và semantic analysis**.
- [ ] Không mặc định mọi rule có **CFG, path sensitivity, alias analysis hoặc interprocedural taint**.
- [ ] Ruleset chỉ chứa các luật **phù hợp với tiêu chuẩn và rủi ro của dự án**.
- [ ] Có ví dụ **positive và negative** để kiểm chứng rule/threshold.
- [ ] Khi sửa unused local, đã kiểm tra **side effect** của initializer.
- [ ] Khi sửa empty catch, đã kiểm tra **hợp đồng xử lý lỗi**.
- [ ] Khi xử lý complexity, đã xem đó là **maintainability signal**, không phải bug chắc chắn.
- [ ] Khi gặp warning security/resource, đã đánh giá **source/sink, ownership, exceptional path, scope và khả năng thực tế của rule**.
- [ ] Đã xác minh PMD CLI hoặc plugin Maven/Gradle chạy **đúng source set, module và rule**.
- [ ] Không có `NO-SOURCE`, `SKIPPED` hoặc parser error ngoài dự kiến bị coi là “clean”.
- [ ] Báo cáo gắn đúng **commit, ruleset, Java/PMD version và classpath**.
- [ ] Suppression/baseline **hẹp**, có owner và không che finding mới.
- [ ] PMD được kết hợp với **compiler, test, SpotBugs/taint/architecture analysis** khi rủi ro yêu cầu.
- [ ] CI quality gate phân biệt **PASS/FAIL/INCOMPLETE**, không chỉ đếm violations.

## 30. Tổng kết

**PMD là một tập hợp công cụ và luật phân tích tĩnh; sức mạnh và độ chính xác của nó phải được đánh giá theo từng rule.** Với Java, nhiều rule dựa trên **AST** để nhận diện cấu trúc code, một số cần symbol/type information, một số áp metric/heuristic. Không nên suy rằng vì một cảnh báo đến từ PMD nên công cụ đã chứng minh mọi đường thực thi, mô hình hóa toàn bộ heap hay theo được dữ liệu qua nhiều lời gọi.

Khi đọc PMD finding, hãy xác định **thuộc tính rule thật sự kiểm tra**, bằng chứng code, ngữ cảnh Java và phạm vi tool. Với những thuộc tính đòi hỏi phân tích dữ liệu/trạng thái sâu như taint, alias, NPE liên phương thức hay resource ownership trên đường ngoại lệ, cần xác minh rule tương ứng có đủ năng lực, đồng thời dùng **kiểm thử hoặc công cụ chuyên biệt** khi thích hợp.

Trong IDE, Maven, Gradle và CI, PMD chỉ hữu ích khi được cấu hình đúng **ruleset, source set, module, version, báo cáo và trạng thái hoàn tất**. Một report 0 warning không chứng minh an toàn nếu rule bị tắt, input bị exclude hay task chưa chạy. Đích đến là **cảnh báo hiểu đúng, sửa đúng nguyên nhân và kiểm tra đầy đủ phạm vi đã cam kết**, không phải chỉ làm bảng điều khiển ít cảnh báo hơn.
