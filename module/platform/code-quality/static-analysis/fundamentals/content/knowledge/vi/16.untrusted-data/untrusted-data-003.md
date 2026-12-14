# Phân biệt luồng giữ nguyên giá trị với lan truyền ảnh hưởng sau biến đổi

Trong phân tích tĩnh bảo mật Java, ta thường nghe câu: **“Dữ liệu không tin cậy đã đi từ source đến sink.”** Nhưng chữ *“đi”* có ít nhất hai nghĩa rất khác nhau:

- Dữ liệu có thể được **sao chép nguyên giá trị**: chuỗi nhận từ HTTP request được gán sang biến khác rồi truyền thẳng vào API.
- Dữ liệu có thể **ảnh hưởng tới kết quả sau một phép biến đổi**: chuỗi bị cắt khoảng trắng, đổi chữ hoa/thường, ghép với chuỗi khác, băm, chuyển thành số, lấy độ dài hoặc dùng để chọn một nhánh. Kết quả có thể không còn chứa nguyên văn đầu vào, nhưng vẫn **phụ thuộc** vào nó.

Không phân biệt hai nghĩa này sẽ dẫn tới hai lỗi ngược chiều. Một bộ phát hiện chỉ tìm **chuỗi nguyên vẹn** có thể bỏ sót đường SQL injection sau các bước chuẩn hóa. Ngược lại, một bộ phát hiện coi **mọi giá trị phụ thuộc dữ liệu đầu vào** đều nguy hiểm ở mọi sink sẽ báo dư, chẳng hạn khi đầu vào chỉ quyết định một **số nguyên độ dài** hoặc lựa chọn giữa **hai câu SQL cố định**.

Bài học thuộc chương **Dữ liệu không tin cậy** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, tập trung vào cách các luật phân tích tĩnh mã nguồn/bytecode Java mô hình hóa luồng dữ liệu và ảnh hưởng thông tin. Phạm vi gồm **dataflow**, **taint analysis**, **biến đổi dữ liệu**, **ảnh hưởng qua điều khiển**, **ngữ cảnh sink**, **false positive/false negative**, và cách đọc cảnh báo khi đưa công cụ vào IDE, build và CI.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **sao chép nguyên giá trị**, **lan truyền tường minh qua biến đổi** và **ảnh hưởng gián tiếp qua điều kiện điều khiển**.
2. Vẽ đồ thị source → phép biến đổi → sink và giải thích nhãn taint truyền qua từng cạnh như thế nào.
3. Nói đúng về các phép `strip`, `toLowerCase`, nối chuỗi, `parseInt`, lấy độ dài, băm, encode/decode và so sánh.
4. Hiểu vì sao **“có nguồn gốc không tin cậy” không tự đồng nghĩa “nguy hiểm cho mọi sink”**, cũng như **“đã biến đổi” không tự đồng nghĩa “đã làm sạch”**.
5. Phân tích ảnh hưởng qua `if`/`switch` và hiểu vì sao một số taint analyzer không theo dõi loại ảnh hưởng này.
6. Xác định điều kiện để validator, sanitizer, encoder hoặc API tham số hóa cho phép hạ rủi ro ở một **ngữ cảnh cụ thể**.
7. Tự phân loại đường ảnh hưởng và kiểm chứng một cảnh báo Java có cơ sở hay là false positive.

## 2. Từ “dữ liệu giữ nguyên” tới “đầu vào vẫn ảnh hưởng kết quả”

### 2.1. Luồng giữ nguyên giá trị (*value-preserving flow*)

Xét:

```java
static void copyAndUse(String input) {
    String a = input;
    String b = a;
    consume(b);
}
```

Ở đây `a` và `b` giữ **cùng nội dung chuỗi** với `input`; vì Java truyền và gán **giá trị của tham chiếu**, cả ba biến còn trỏ cùng đối tượng `String` nếu `input` không null. Luồng này không thay đổi nội dung dữ liệu.

Ta ký hiệu:

\[
b = input.
\]

Nếu `input` là giá trị do người dùng cung cấp và chưa được xác thực/làm sạch, việc sao chép nguyên giá trị không làm mất nguồn gốc không tin cậy. Trong taint analysis:

```text
input: UNTRUSTED
    |
    | assignment (value-preserving)
    v
a: UNTRUSTED
    |
    | assignment (value-preserving)
    v
b: UNTRUSTED
```

**Đừng đồng nhất giá trị với danh tính đối tượng:** `new String(input)` tạo một tham chiếu khác (nếu `input` không null) nhưng có cùng chuỗi ký tự. Về **nội dung** đây là phép sao chép giữ nguyên giá trị; về **alias** hai đối tượng `String` có thể khác nhau. Taint theo nội dung vẫn phải theo sang bản sao.

### 2.2. Lan truyền ảnh hưởng sau biến đổi (*transformed/derived flow*)

```java
static void transformAndUse(String input) {
    String normalized = input.strip();
    String lower = normalized.toLowerCase(java.util.Locale.ROOT);
    consume(lower);
}
```

Ở đây `lower` thường **không bằng** `input`. Ví dụ đầu vào `"  ALICE  "` tạo kết quả `"alice"`. Nhưng kết quả vẫn do đầu vào quyết định:

\[
normalized = \operatorname{strip}(input),\qquad
lower = \operatorname{lowercase}(normalized).
\]

Sơ đồ:

```text
input [UNTRUSTED]
    | strip (transformation)
    v
normalized [input-derived]
    | toLowerCase(Locale.ROOT) (transformation)
    v
lower [input-derived]
```

Nếu chỉ lần theo **danh tính chuỗi nguyên văn**, detector có thể dừng ở `strip()` và bỏ sót luồng vào sink. Nếu lần theo **quan hệ phụ thuộc dữ liệu**, nó có thể giữ nhãn source qua các phép biến đổi.

**Ngoại lệ:** ví dụ giả định `input != null`; nếu null, `input.strip()` gây `NullPointerException` trước khi tới `consume`. Phân tích đường đi đầy đủ cần xử lý cả đường ngoại lệ này.

### 2.3. Ảnh hưởng qua nhánh điều khiển (*implicit/control flow*)

```java
static String selectLabel(String input) {
    boolean privilegedName = "admin".equals(input);
    if (privilegedName) {
        return "special";
    }
    return "ordinary";
}
```

Giá trị trả về là **một trong hai literal cố định**. Không ký tự nào của `input` được chép vào `"special"` hoặc `"ordinary"`, nhưng `input` quyết định **nhánh** và vì thế quyết định kết quả. Đây là **ảnh hưởng thông qua điều khiển**.

Ba loại luồng cần phân biệt:

| Dạng | Quan hệ với đầu vào | Ví dụ | Điều detector cần theo dõi |
| --- | --- | --- | --- |
| **Giữ nguyên giá trị** | Nội dung đầu ra bằng đầu vào | `copy = input` | Phép gán, tham số và return |
| **Biến đổi tường minh** | Đầu ra được tính từ đầu vào | `input.strip()`, `input.length()` | Summary của phép toán, quan hệ đầu vào–kết quả |
| **Ảnh hưởng qua điều khiển** | Đầu vào quyết định nhánh nào gán/trả một giá trị | `if (input.equals("admin")) return "A";` | Điều kiện đường đi, control dependence/`pc` taint |

**Ảnh hưởng** là khái niệm rộng hơn **sao chép nội dung**. Không phải mọi taint analyzer đều theo dõi cả ba dạng; nhiều công cụ bảo mật chủ động tập trung vào **luồng tường minh** để tránh chi phí và cảnh báo dư do implicit flow.

## 3. Phát biểu hình thức: “phụ thuộc” nghĩa là gì?

Giả sử một chương trình xác định đầu ra quan sát được `y = f(x,z)`, trong đó `x` là đầu vào đang xét và `z` đại diện cho các đầu vào còn lại.

Ta nói `y` **có thể phụ thuộc vào** `x` nếu tồn tại hai giá trị hợp lệ `x_1, x_2` và một ngữ cảnh cố định `z` sao cho:

\[
f(x_1,z)\ne f(x_2,z).
\]

Trong mô hình này, thay đổi `x` có thể làm thay đổi `y`. Tuy nhiên, đây là quan hệ **ngữ nghĩa**, có thể đắt hoặc không quyết định được tổng quát đối với chương trình bất kỳ. Các analyzer thường dùng **xấp xỉ phụ thuộc** bằng dataflow, taint, symbolic execution và summary.

Ví dụ:

```java
static int len(String input) {
    return input.length();
}
```

`len("a") = 1` và `len("abcd") = 4` nên kết quả phụ thuộc đầu vào. Nhưng từ độ dài 4 **không thể khôi phục toàn bộ nội dung chuỗi**. Điều này cho thấy:

> **Có phụ thuộc thông tin** không có nghĩa **giữ nguyên mọi byte/character**, **có thể đảo ngược**, hoặc **cùng nguy cơ cho mọi sink**.

### 3.1. Khi biểu thức phụ thuộc về cú pháp nhưng không phụ thuộc về ngữ nghĩa

```java
static int alwaysZero(int input) {
    return input - input;
}
```

Với kiểu `int` Java, phép trừ một giá trị với chính nó cho 0 theo ngữ nghĩa số nguyên hai bù (kể cả phép toán modulo 32 bit). Kết quả **không thay đổi** khi `input` thay đổi, dù AST có hai lần đọc `input`.

Một detector taint chỉ làm `taint(output) = taint(operand1) ∪ taint(operand2)` có thể đánh dấu return là tainted: đó là **xấp xỉ bảo thủ nhưng chưa đủ chính xác**, không phải bằng chứng output thật phụ thuộc input.

```java
static String alwaysFixed(String input) {
    return "constant";
}
```

Trường hợp này còn rõ hơn: output độc lập input vì không có luồng dữ liệu hoặc điều khiển từ `input` tới giá trị trả về, trong mô hình không có hiệu ứng phụ khác.

### 3.2. Hai mục tiêu bảo mật khác nhau có thể cần quan hệ khác nhau

- Với **tính toàn vẹn** (*integrity*), dữ liệu ngoài có thể điều khiển hành vi nào? Ví dụ request có thể chọn quyền truy cập hoặc làm thay đổi câu SQL không?
- Với **tính bí mật** (*confidentiality*), thông tin nhạy cảm có thể ảnh hưởng đầu ra công khai không? Ngay cả một bit `true/false` cũng có thể tiết lộ thông tin.

Một nhãn `UNTRUSTED` cho request và một nhãn `SECRET` cho thông tin riêng tư không phải cùng một chính sách. Cùng phép biến đổi `length()` có thể **không gây SQL injection** khi trở thành chữ số trong một truy vấn đúng ngữ cảnh, nhưng vẫn có thể **rò rỉ độ dài thông tin bí mật** nếu xuất ra công khai.

## 4. Bảng phân loại các phép biến đổi Java thông dụng

Các ví dụ dưới đây giả định đầu vào khác null và lời gọi thành công bình thường, trừ khi có chú thích.

| Biểu thức | Giữ nguyên toàn bộ nội dung? | Kết quả còn phụ thuộc đầu vào? | Lưu ý cho taint/security |
| --- | --- | --- | --- |
| `String b = input` | **Có** | Có | Copy trực tiếp; giữ provenance |
| `new String(input)` | **Có** về ký tự, khác identity | Có | Không mất taint khi copy đối tượng |
| `input.strip()` | **Không đảm bảo** | Có | Bỏ whitespace không phải sanitizer SQL/HTML |
| `input.toLowerCase(Locale.ROOT)` | **Không đảm bảo** | Có | Đổi chữ không chứng minh an toàn |
| `"prefix:" + input` | **Không** (ghép thêm) | Có | Giữ đoạn input; cần theo dõi concat |
| `input.replace("a", "b")` | **Không đảm bảo** | Có hoặc có thể không, theo miền | Đổi ký tự không là phép kiểm tra ngữ cảnh sink |
| `input.substring(0, n)` | Thường **không** | Có | Cần đường chỉ số hợp lệ; giữ phần nội dung |
| `input.length()` | **Không** (trả số) | Có | Chỉ tiết lộ độ dài; không mang cú pháp SQL nguyên bản |
| `input.isEmpty()` | **Không** (trả Boolean) | Có | Truyền một phần thông tin; có thể quyết định nhánh |
| `Integer.parseInt(input)` | **Không** (trả số `int`) | Có khi parse hợp lệ | Bị giới hạn ngữ pháp số; có thể ném `NumberFormatException` |
| `Integer.toString(input.length())` | **Không** | Có | Kết quả chỉ gồm chữ số thập phân không âm |
| `URLEncoder.encode(input, UTF_8)` | **Không đảm bảo** | Có | Encode URL **không** là escape SQL/HTML tổng quát |
| `URLDecoder.decode(input, UTF_8)` | **Không đảm bảo** | Có | Decode có thể làm xuất hiện ký tự đặc biệt |
| `digest(input)`, ví dụ SHA-256 | **Không** | Thường có | Không tự trở thành dữ liệu đáng tin cậy/đã xác thực |
| `"A".equals(input) ? "A" : "B"` | **Không** | Có qua nhánh | Ảnh hưởng điều khiển, không chép ký tự input |
| `input - input` với `int` | **Không** | **Không** về giá trị kết quả | Dataflow cú pháp có thể vẫn gắn taint bảo thủ |

Không phải mọi phép biến đổi luôn thay đổi giá trị: `"abc".strip()` vẫn là `"abc"`. Phân loại đúng là **phép toán có giữ nguyên nội dung cho mọi đầu vào hợp lệ không**, chứ không phải lần chạy này có đổi ký tự hay không.

Đồng thời, một kết quả đã được biến đổi có thể có **ngữ pháp hạn chế**. Nếu chuyển chuỗi sang `int` bằng `Integer.parseInt` thành công rồi dùng một tham số số trong câu SQL đã được thiết kế đúng, giá trị không còn khả năng mang nguyên văn các token SQL như một chuỗi tùy ý. Điều đó khác với tuyên bố input trở thành **đáng tin cậy về nghiệp vụ**: số `-1` hoặc `999999` vẫn có thể vi phạm điều kiện ứng dụng.

## 5. Ví dụ xuyên suốt: dữ liệu HTTP đổi dạng rồi đi vào SQL

Ví dụ sau dùng các API Java Servlet và JDBC; giả định có các import thích hợp (`jakarta.servlet.http.HttpServletRequest`, `java.sql.*` và `java.util.Locale`). Các phương thức `static` được đặt trong một lớp Java. Đầu vào `getParameter` được xem là nguồn **không tin cậy**, vì bên ngoài có thể điều khiển giá trị.

```java
static void findUser(HttpServletRequest request, Connection connection)
        throws SQLException {
    String raw = request.getParameter("name");         // Source S
    if (raw == null) {
        return;
    }

    String copy = raw;                                 // D1: giữ nguyên
    String stripped = copy.strip();                    // D2: biến đổi
    String lower = stripped.toLowerCase(Locale.ROOT);  // D3: biến đổi

    String sql =
            "SELECT id FROM users WHERE name = '" + lower + "'";

    try (Statement stmt = connection.createStatement();
         ResultSet rows = stmt.executeQuery(sql)) {   // Sink K
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}
```

### 5.1. Đường luồng dữ liệu

```mermaid
flowchart TD
    S["HTTP getParameter(name)<br/>SOURCE: UNTRUSTED"] --> A["raw"]
    A -->|"gán trực tiếp"| B["copy"]
    B -->|"strip(): transformed"| C["stripped"]
    C -->|"toLowerCase(): transformed"| D["lower"]
    D -->|"nối chuỗi SQL"| E["sql"]
    E -->|"Statement.executeQuery(sql)"| K["SINK: SQL text"]
```

Tại `D1`, dữ liệu **giữ nguyên nội dung**. Tại `D2` và `D3`, nội dung có thể đổi, nhưng ký tự do người dùng cung cấp vẫn có thể ảnh hưởng đến câu SQL. Việc đổi chữ thường và bỏ khoảng trắng **không tạo ra ranh giới an toàn** cho chuỗi SQL đang được nối thủ công.

Giả sử một taint analyzer chỉ có quy tắc lan truyền:

```text
assignment: taint(target) = taint(source)
```

nhưng **không** có summary cho `String.strip` hay `String.toLowerCase`. Nếu nó mặc định giá trị trả về của lời gọi **không bị taint**, nhãn có thể biến mất tại `D2`, gây **false negative**. Nếu nó coi các lời gọi này có thể trả kết quả phụ thuộc đầu vào, taint có thể đi tiếp đến sink.

### 5.2. Một mô hình lan truyền tường minh

Giả sử nhãn `U` là `UNTRUSTED`:

```text
taint(raw)      = {U}
taint(copy)     = taint(raw)            = {U}
taint(stripped) = taint(copy)           = {U}
taint(lower)    = taint(stripped)       = {U}
taint(sql)      = taint(lower)          = {U}

executeQuery(sql):
    sink expects SQL syntax NOT to be controlled by U
    => Finding candidate
```

**Một finding vẫn cần kiểm tra khả thi và ngữ cảnh.** Có thể có nhánh bảo vệ, validator hoặc API bảo đảm không cho ký tự nguy hiểm đến sink. Trong đoạn mã đang xét không có bằng chứng như vậy. Ví dụ minh họa một đường dữ liệu có nguy cơ injection, không phải kết luận rằng mọi chuỗi đầu vào đều khai thác được.

### 5.3. Sửa bằng ranh giới API phù hợp

Giữ việc chuẩn hóa tên nếu nghiệp vụ cần, nhưng **không nối đầu vào vào cấu trúc SQL**:

```java
static void findUserSafely(
        HttpServletRequest request, Connection connection)
        throws SQLException {
    String raw = request.getParameter("name");
    if (raw == null) {
        return;
    }
    String normalized = raw.strip().toLowerCase(Locale.ROOT);
    String sql = "SELECT id FROM users WHERE name = ?";

    try (PreparedStatement stmt = connection.prepareStatement(sql)) {
        stmt.setString(1, normalized);
        try (ResultSet rows = stmt.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

`normalized` vẫn **có nguồn gốc không tin cậy**; điều thay đổi là cách dữ liệu đi vào **SQL sink**. `PreparedStatement` dùng placeholder và **bind giá trị** để tách dữ liệu tham số khỏi cấu trúc SQL tại vị trí giá trị đó.

Một bộ phân tích ngữ cảnh tốt có thể giữ provenance của `normalized` nhưng không phát cảnh báo SQL injection cho **lối truyền giá trị đã được bind đúng**. **Không** vì thế mà suy ra mọi truy vấn hoặc hệ thống an toàn: định danh bảng/cột, ghép cấu trúc câu lệnh ở nơi khác và phân quyền đều là vấn đề khác.

## 6. Biến đổi dữ liệu không phải là làm sạch dữ liệu

Ba phép thường bị nhầm:

1. **Transformation:** tính một giá trị khác từ đầu vào, ví dụ lowercase, trim, hash, encode.
2. **Validation:** kiểm tra một tính chất/hợp đồng của đầu vào; chỉ chấp nhận hoặc xử lý khi hợp lệ.
3. **Contextual sanitization/encoding:** chuyển dữ liệu thành dạng an toàn **cho một ngữ cảnh đầu ra cụ thể**.

**Parameterization** là cơ chế khác: tách **dữ liệu** khỏi **cấu trúc lệnh**, thay vì tự tạo chuỗi đã được escape bằng phép thay thế ký tự.

| Thao tác | Tác dụng chính | Có tự bảo đảm an toàn SQL/HTML/shell không? |
| --- | --- | --- |
| `strip`/`trim` | Bỏ khoảng trắng đầu/cuối | **Không** |
| `toLowerCase` | Chuyển dạng chữ | **Không** |
| `Base64` encode | Biểu diễn dữ liệu bằng bảng ký tự khác | **Không**; còn có thể decode |
| `SHA-256` hash | Tạo digest từ dữ liệu | **Không** xác thực nguồn và không thay thế phân quyền |
| `URLEncoder` | Encode thành phần của dữ liệu dạng form/query theo quy tắc URL | **Không** an toàn cho SQL/HTML nói chung |
| HTML text escaping | Đổi ký tự điều khiển HTML thành entity trong **HTML text context** | Chỉ phù hợp ngữ cảnh tương ứng; không tự an toàn cho JS/CSS/URL/attribute |
| `Integer.parseInt` | Chỉ chấp nhận chuỗi parse được thành `int` | Hạn chế miền giá trị, nhưng vẫn cần business validation |
| JDBC bind parameter | Tách giá trị khỏi cú pháp SQL | Bảo vệ vị trí giá trị được bind đúng, không thay mọi kiểm soát |

### 6.1. Validator phải kiểm tra đúng tính chất

```java
static int parsePositiveCount(String raw) {
    int count = Integer.parseInt(raw);
    if (count <= 0 || count > 100) {
        throw new IllegalArgumentException("count outside 1..100");
    }
    return count;
}
```

Trên đường trả về bình thường, kết quả thỏa:

\[
1 \leq result \leq 100.
\]

Đây là **hậu điều kiện có căn cứ**, vì phép parse và kiểm tra loại các đầu vào không hợp lệ; nếu `raw` null hoặc không parse được, sẽ có đường ngoại lệ trước `return`. Tuy nhiên, số hợp lệ trong `[1,100]` không chứng minh người dùng **có quyền** thực hiện hành động tương ứng.

Một taint analyzer dựa trên các loại **giá trị được phép** có thể dùng hậu điều kiện này để loại một số cảnh báo liên quan miền số. Không được tự xóa tất cả các nhãn “input-derived” vì nó vẫn được quyết định bởi request.

### 6.2. Encoding và decoding có thể đảo chiều rủi ro

```java
static String decodedName(String encoded) {
    return java.net.URLDecoder.decode(
            encoded, java.nio.charset.StandardCharsets.UTF_8);
}
```

Ví dụ `"..%2Fsecret"` được giải mã thành `"../secret"` trong ngữ cảnh URL form encoding. Nếu code dùng chuỗi đã decode để tạo đường dẫn tệp mà không áp kiểm tra phù hợp, những thành phần đường dẫn đặc biệt có thể xuất hiện **sau phép biến đổi**.

**Không nên áp validator ở dạng được mã hóa rồi bỏ qua dạng được sink diễn giải.** Một luồng như:

```text
HTTP parameter
    -> check encoded representation
    -> URL decode
    -> filesystem path
```

có thể nguy hiểm nếu điều kiện kiểm tra không còn đúng sau decode. Đường an toàn cần xác định **thứ tự canonicalization, validation và sử dụng**, kiểm soát đường dẫn được phép và xét các đặc tính như symbolic link. Chỉ gọi `Path.normalize()` hoặc kiểm tra một chuỗi không đủ để chứng minh mọi đường truy cập filesystem an toàn.

### 6.3. Băm dữ liệu không tự làm mất mọi ảnh hưởng

```java
static byte[] digest(byte[] input) throws Exception {
    return java.security.MessageDigest
            .getInstance("SHA-256")
            .digest(input);
}
```

Digest không giữ nguyên byte đầu vào; về thực hành, SHA-256 được thiết kế để khó đảo ngược hơn các phép mã hóa đơn giản. Nhưng kết quả vẫn **được tính từ đầu vào** và thay đổi theo đầu vào. Với bài toán bảo mật, cần phân biệt:

- Băm không làm một request bên ngoài trở thành **đáng tin về quyền hạn**.
- Digest có thể phù hợp cho một số mục đích đối chiếu toàn vẹn, nhưng **không tự xác thực bên gửi** nếu không có khóa/bằng chứng tin cậy.
- Với dữ liệu bí mật có không gian giá trị nhỏ, một digest công khai vẫn có thể tiết lộ thông tin qua thử đoán; không mặc nhiên xem đây là sanitizer bảo mật dữ liệu.
- Khả năng đưa digest vào một sink cụ thể còn phụ thuộc **dạng biểu diễn** (byte thô, hex, Base64), giao thức và cách sink xử lý.

**Kết luận:** Có biến đổi hoặc khó đảo ngược là một thuộc tính; dữ liệu được tin cậy hay an toàn trong ngữ cảnh sink lại là thuộc tính khác.

## 7. Ảnh hưởng tường minh và ảnh hưởng qua điều khiển

### 7.1. Luồng tường minh sau phép toán

```java
static String prefix(String userName) {
    return "user:" + userName;
}
```

Nội dung `userName` trực tiếp tham gia phép nối chuỗi. Luồng source → `concat` → return là **explicit flow**. String `"user:"` là hằng, nhưng phần còn lại vẫn do đầu vào quyết định.

Một detector chỉ gắn taint khi `return == parameter` sẽ bỏ sót trường hợp này. Nó cần biết `String.concat`, `StringBuilder.append`, `String.format` hoặc bytecode nối chuỗi tương ứng (tùy phiên bản Java/kiểu biên dịch) giữ quan hệ phụ thuộc.

### 7.2. Ảnh hưởng qua control dependence

```java
static String classify(String input) {
    if (input != null && input.startsWith("vip-")) {
        return "priority";
    }
    return "normal";
}
```

Đầu ra luôn thuộc tập literal `{"priority", "normal"}`, nhưng người dùng có thể ảnh hưởng nó bằng cách thay `input`. Với mô hình theo dõi **implicit flow**, nhãn ảnh hưởng của điều kiện có thể lan sang kết quả được gán/trả trong những nhánh bị điều kiện chi phối.

```mermaid
flowchart TD
    A["input: UNTRUSTED"] --> B{"input startsWith vip-?"}
    B -->|"true"| C["return priority (literal)"]
    B -->|"false"| D["return normal (literal)"]
    C --> E["Output phụ thuộc input qua lựa chọn nhánh"]
    D --> E
```

Trong mô hình luồng thông tin, công cụ có thể dùng nhãn **program-counter taint** (`pc-taint`): khi đi qua nhánh phụ thuộc dữ liệu có nhãn, những phép gán hoặc quyết định được nhánh đó kiểm soát có thể mang ảnh hưởng của nhãn.

**Không mặc định mọi công cụ taint Java làm vậy.** Nhiều engine chỉ theo luồng tường minh vì theo dõi mọi control dependence có thể tạo thêm trạng thái và false positive, đặc biệt khi nhiều nhánh lựa chọn giữa những giá trị hằng an toàn cho một sink.

### 7.3. “Có ảnh hưởng” không tự bằng “có injection”

```java
static String queryFor(String input) {
    return "admin".equals(input)
            ? "SELECT id FROM admin_view"
            : "SELECT id FROM public_view";
}
```

Đầu vào ảnh hưởng câu SQL **được chọn**, nhưng hai câu lệnh đều là literal cố định. Không có chuỗi do người dùng cung cấp được nội suy làm token SQL ở ví dụ này; do đó một cảnh báo **SQL injection do nối chuỗi input vào SQL** sẽ thiếu bằng chứng.

Tuy vậy, dùng `input` để chọn `admin_view` có thể gây **lỗi phân quyền** nếu request tự quyết định quyền truy cập. Cần phân biệt:

| Câu hỏi | Điều nên kiểm tra |
| --- | --- |
| **SQL injection?** | Đầu vào có thể thay đổi **cú pháp SQL** theo cách không dự định? |
| **Authorization?** | Người dùng có được phép chọn nguồn dữ liệu/admin view không? |
| **Information flow?** | Đầu ra/nhánh có phụ thuộc vào dữ liệu nguồn không? |

Một analyzer tổng quát có thể gắn nhãn input-derived cho return `queryFor`, nhưng **luật SQL injection theo ngữ cảnh** nên nhìn cả **giá trị khả dĩ** và nguồn gốc. Với tính bí mật, việc xuất ra literal tùy theo bí mật vẫn có thể là lộ thông tin nếu cho quan sát kết quả.

## 8. Data dependency, taint label và sink policy không phải một thứ

Taint analysis thường gắn **nhãn nguồn** vào các giá trị và lan truyền theo một số quy tắc. Một mô hình đơn giản:

```text
taint(CONSTANT)   = ∅
taint(source())   = {UNTRUSTED}
taint(copy(x))    = taint(x)
taint(f(x))       ⊇ taint(x) khi f có thể giữ ảnh hưởng từ x
taint(combine(a,b)) ⊇ taint(a) ∪ taint(b) khi cả hai có thể ảnh hưởng kết quả
```

Đây là **mô hình bảo thủ minh họa**: dấu `⊇` cho phép giữ thêm thông tin. Thực tế, từng `f` cần summary; một số phép toán có thể loại phụ thuộc (ví dụ `x - x`), thêm phụ thuộc qua heap hoặc chỉ tiết lộ một phần thông tin. Nhiều engine lưu nhiều nhãn như `HTTP_INPUT`, `SECRET`, `PATH_SEGMENT` thay vì một bit duy nhất.

### 8.1. Miền trừu tượng nhỏ

Với một nguồn không tin cậy:

```text
CLEAN  ⊑  TAINTED

join(CLEAN, CLEAN)     = CLEAN
join(CLEAN, TAINTED)   = TAINTED
join(TAINTED, TAINTED) = TAINTED
```

`CLEAN` ở đây nghĩa là **chưa thấy nguồn không tin cậy trong mô hình phân tích này**, không phải kết luận tổng quát “giá trị an toàn với mọi sink”. Một mô hình sound phải đặc biệt cẩn trọng với lời gọi chưa biết: không được tự đánh dấu kết quả là clean nếu nó có thể phụ thuộc tham số tainted.

Tại điểm hợp nhánh:

```java
String output;
if (flag) {
    output = requestValue; // UNTRUSTED
} else {
    output = "fixed";      // CLEAN
}
consume(output);
```

Một phân tích path-insensitive thường cho `taint(output) = TAINTED` sau `join`. Đây là kết quả bảo thủ: có nhánh `output` mang dữ liệu nguồn. Nếu `flag` được biết chắc `false`, phân tích path-sensitive có thể loại đường tainted tại điểm sử dụng.

### 8.2. Provenance khác taintedness

Một hệ thống có thể giữ **provenance** (nguồn gốc/dòng phụ thuộc) ngay cả khi sink-specific policy xác nhận đường sử dụng **không nguy hiểm**.

Ví dụ:

```text
userInput: HTTP_INPUT
normalized = strip(userInput): HTTP_INPUT
preparedStatement.setString(1, normalized): HTTP_INPUT

SQL-injection policy:
    bound value is separate from SQL syntax -> no injection finding here
```

Không cần nói `normalized` đã biến thành “trusted”. Đúng hơn là **cách sử dụng** nó đáp ứng một thuộc tính an toàn cụ thể trong mô hình JDBC.

### 8.3. Source, propagator, sanitizer, validator và sink

| Vai trò | Mô tả | Ví dụ |
| --- | --- | --- |
| **Source** | Tạo giá trị có nguồn không tin cậy/nhạy cảm | `HttpServletRequest.getParameter`, biến môi trường nhạy cảm (cho luật confidentiality) |
| **Propagator** | Truyền ảnh hưởng sang giá trị/đối tượng mới | `concat`, `strip`, `StringBuilder.append` |
| **Transformer** | Thay đổi dạng dữ liệu; có thể là propagator | Decode URL, uppercase, hash, parse |
| **Validator** | Áp điều kiện được chấp nhận | `count > 0 && count <= 100` |
| **Sanitizer/encoder** | Bảo vệ ở một ngữ cảnh diễn giải cụ thể | Encode HTML text, escaping đúng ngữ cảnh |
| **Sink** | Nơi dữ liệu được sử dụng theo cách nhạy cảm | SQL execution, shell command, HTML output, file path, log bí mật |

**Không được tự gộp validator/sanitizer vào “hàm khiến mọi taint biến mất”**. Phải chỉ rõ các tính chất mà nó bảo đảm, các nhánh lỗi và sink tương ứng.

## 9. Mô hình biến đổi trong IR, bytecode và phân tích liên phương thức

Phân tích tĩnh Java có thể bắt đầu từ AST hoặc bytecode JVM rồi xây IR và CFG. Dù biểu diễn nào, cần theo dõi **các cạnh phụ thuộc**:

```java
static String makeLabel(String input) {
    String a = input.strip();
    return "[" + a + "]";
}

static void caller(String untrusted) {
    String result = makeLabel(untrusted);
    consume(result);
}
```

Ở caller, một **method summary** có thể nói:

```text
METHOD makeLabel(input):
  on normal return:
      result = "[" + strip(input) + "]"
      result may be derived from input
  exceptional path:
      input == null may cause NullPointerException at strip()
  heap writes:
      no direct writes to caller-visible mutable objects in this method
```

Từ đó detector không cần inline toàn bộ thân `makeLabel` tại mọi điểm gọi mà vẫn biết **return phụ thuộc tham số**. Nếu không biết summary, một engine bảo thủ có thể phải giữ khả năng return bị ảnh hưởng bởi untrusted argument; một engine quá lạc quan xem result là clean sẽ có nguy cơ bỏ sót.

### 9.1. Những vị trí luồng đi qua heap

```java
final class RequestData {
    String value;

    RequestData(String value) {
        this.value = value;
    }
}

static String throughObject(String input) {
    RequestData data = new RequestData(input);
    return data.value.strip();
}
```

Provenance đi theo:

```text
input -> constructor argument
      -> data.value (heap field)
      -> field read
      -> strip result
```

Nếu detector chỉ theo biến local mà không mô hình hóa **ghi/đọc trường**, nó có thể đánh mất nguồn. Phân tích field-insensitive hoặc gộp nhiều object cùng allocation site có thể tạo **false positive** khi taint từ instance này nhiễm sang instance khác.

### 9.2. StringBuilder, collection, array và stream

Các đường quan trọng trong Java:

```java
static String build(String input) {
    StringBuilder b = new StringBuilder();
    b.append("prefix:");
    b.append(input);
    return b.toString();
}
```

Lời gọi `append` có **tác dụng phụ lên trạng thái builder**, còn `toString` chuyển nội dung sang chuỗi kết quả. Một summary chỉ quan tâm **giá trị trả về của `append`** mà không theo dõi **state của receiver** có thể bỏ sót đường input → builder → return.

Tương tự với `List.add`/`get`, mảng, `Map.put`/`get`, `Stream.map`, lambda hoặc callback: bộ phân tích cần đủ thông tin về **alias, heap, lời gọi và nguồn gốc**.

### 9.3. Giới hạn khi phân tích bytecode

Ở bytecode, nối chuỗi có thể được thể hiện bằng các lệnh hoặc cơ chế khác nhau tùy phiên bản Java/JDK. Detector muốn ổn định phải mô hình hóa **ngữ nghĩa thao tác** thay vì phụ thuộc duy nhất vào một dạng source hay một chuỗi lệnh cố định.

Các nguồn làm giảm bao phủ gồm:

- Thư viện không có mã/summary; `native` hoặc reflection.
- Call graph chưa đầy đủ, callback qua framework, dynamic dispatch.
- Heap/alias được gộp quá thô; object có thể bị sửa qua tham chiếu khác.
- Ngoại lệ làm đường đi kết thúc trước sink nhưng analyzer không xét.
- Vòng lặp, đệ quy, path explosion, timeout hoặc cắt độ sâu.
- Concurrency khiến giả định luồng/đọc-ghi tuần tự không còn đủ.

**Kết luận `0 findings` chỉ có ý nghĩa trong phạm vi rule và đường được công cụ thực sự phân tích.**

## 10. Bảng quyết định: khi nào giữ nhãn, khi nào giới hạn nguy cơ?

Giả sử nguồn là `HTTP_INPUT`. Thay vì hỏi “đã transform chưa?”, hãy hỏi theo thứ tự:

1. **Đầu ra có thể phụ thuộc đầu vào không?** Nếu có, cần xem xét propagation.
2. **Phụ thuộc trực tiếp qua phép toán, qua heap hay chỉ qua điều khiển?** Chọn loại analysis phù hợp.
3. **Phép biến đổi tạo ra những giá trị khả dĩ nào?** Có ngữ pháp/cận/định dạng đáng tin không?
4. **Sink đang diễn giải giá trị theo ngữ cảnh nào?** SQL value, SQL syntax, HTML text, shell syntax, filesystem path, authorization, logging?
5. **Có kiểm tra hoặc API tách dữ liệu khỏi cấu trúc không?** Điều kiện đó đã chứng minh trên mọi đường tới sink chưa?
6. **Mô hình đã xét đúng thứ tự encode/decode, ngoại lệ và alias chưa?**

| Luồng | Phụ thuộc input? | Cảnh báo nào có cơ sở? | Vì sao? |
| --- | --- | --- | --- |
| `raw -> copy -> Statement.executeQuery("..."+copy)` | Có, giữ nội dung | SQL injection candidate | Input có thể tham gia cú pháp SQL |
| `raw -> strip -> toLowerCase -> SQL concat` | Có, sau biến đổi | SQL injection candidate | Transform không tách dữ liệu khỏi syntax |
| `raw -> PreparedStatement.setString(1, raw)` với SQL cố định | Có | Không kết luận SQL injection chỉ từ taint này | Value được bind đúng vị trí |
| `raw -> length -> Integer.toString -> SQL concat` | Có, chỉ độ dài | Không đồng nhất với injection chuỗi tùy ý | Kết quả có dạng số thập phân không âm; vẫn phải xét cấu trúc câu lệnh và kiểu sử dụng |
| `raw -> equals -> chọn một trong hai SQL literal` | Có, qua điều khiển | Kiểm tra phân quyền nếu dùng để chọn dữ liệu đặc quyền | Không tự tạo token SQL tùy ý |
| `raw -> URL decode -> file path` | Có | Path traversal candidate | Decode có thể khôi phục thành phần đường dẫn |
| `secret -> length -> public response` | Có | Có thể là information disclosure | Rò rỉ thuộc tính độ dài, tùy chính sách |
| `raw -> Integer.parseInt -> check 1..100 -> int argument` | Có | Không đủ cơ sở kết luận an toàn nghiệp vụ khác | Parser/validator giới hạn miền, không xác thực quyền |

**Một nhãn nguồn có thể bảo toàn qua nhiều phép biến đổi nhưng mức rủi ro phải xét theo từng sink.** Đây là điểm phân biệt quan trọng giữa **phân tích phụ thuộc tổng quát** và **phát hiện lỗ hổng theo ngữ nghĩa ứng dụng**.

## 11. False positive, false negative và bằng chứng cảnh báo

### 11.1. False negative: mất taint sau phép biến đổi

```java
String raw = request.getParameter("name");
String normalized = raw == null ? "" : raw.strip();
String sql = "SELECT * FROM users WHERE name = '" + normalized + "'";
statement.executeQuery(sql);
```

Nếu detector chỉ truyền nhãn qua phép gán trực tiếp và coi `strip()` là hàm tạo giá trị sạch, nó có thể bỏ sót nguy cơ ở dòng `executeQuery`. Cách sửa thuộc về **model propagation** hoặc phân tích thân phương thức, không phải đánh dấu input là clean.

### 11.2. False positive: phụ thuộc nhưng không chứa cú pháp tùy ý

```java
String raw = request.getParameter("n");
int length = raw == null ? 0 : raw.length();
String sql = "SELECT id FROM metrics WHERE length = " + length;
statement.executeQuery(sql);
```

Đầu vào quyết định số `length`, nhưng `length` là một `int` không âm trong đoạn mã này. Việc chuyển số nguyên thành chuỗi thập phân không cho đầu vào chèn chuỗi SQL tùy ý như `' OR ...`. Một rule báo injection chỉ vì **taint đi vào `sql` qua phép cộng chuỗi** có thể là false positive cho **tính chất injection này**, nếu cấu trúc SQL và API đúng như đã nêu.

Vẫn nên dùng `PreparedStatement` để nhất quán và bảo trì; và giá trị số có thể ảnh hưởng truy vấn theo cách nghiệp vụ ngoài mong muốn. Đây **không phải** chứng minh toàn hệ thống an toàn.

### 11.3. Implicit flow và mức bảo đảm

```java
String status = secret.equals(guess) ? "match" : "no-match";
return status;
```

Không có nội dung `secret` được trả nguyên vẹn; tuy vậy output có thể tiết lộ **một bit thông tin** về quan hệ `secret == guess`. Nếu yêu cầu bảo mật là **không tiết lộ bất kỳ ảnh hưởng nào của `secret` lên output**, một detector chỉ theo explicit flow sẽ không đủ.

Tuy nhiên, một luồng implicit flow không phải lúc nào cũng là lỗ hổng: nhiều ứng dụng **cố ý** trả trạng thái xác minh theo một giao thức có kiểm soát. Cần threat model, số lần thử, điều kiện truy cập và chính sách tiết lộ để quyết định rủi ro.

### 11.4. Checklist điều tra một finding

| Câu hỏi | Bằng chứng nên tìm |
| --- | --- |
| **Source là gì?** | Request, file, message, database field, secret? Ai kiểm soát? |
| **Giữ nguyên hay biến đổi?** | Assignment, `concat`, `strip`, decode, parse, hash, so sánh? |
| **Luồng đi qua đâu?** | Return, field, array, collection, builder, summary của method? |
| **Có nhánh điều khiển không?** | Giá trị source dùng trong `if`/`switch` quyết định kết quả? |
| **Sink là gì?** | SQL syntax/value, shell, HTML context, file path, log, quyền truy cập? |
| **Có hợp đồng an toàn không?** | Bind parameter, validator đúng miền, encoder đúng context? |
| **Có đường thật tới sink không?** | Path condition, guard, ngoại lệ, false branch, solver SAT/UNSAT/UNKNOWN? |
| **Kết quả thuộc phiên bản nào?** | Rule, tool, model thư viện, classpath, các đường bị skip? |
| **Hành động phù hợp?** | Sửa code, thêm validation/bind, nâng model, xác minh/suppress hẹp? |

**Đừng gọi false positive chỉ vì chuỗi đã được chuyển thành dạng khác.** Ngược lại, **đừng gọi lỗ hổng chỉ vì có một đường phụ thuộc trừu tượng** nếu đầu vào không thể ảnh hưởng tới cú pháp/ngữ cảnh nguy hiểm ở sink.

## 12. Đưa phép phân biệt này vào IDE, build và CI

Trong **IDE**, cảnh báo có giá trị khi cho thấy không chỉ `source` và `sink` mà còn các bước `strip`, `toLowerCase`, `append` và các nhánh khiến ảnh hưởng tiếp tục. Reviewer cần biết một phép biến đổi đã **giữ taint**, **giảm miền giá trị**, hay được model là **sanitizer đúng ngữ cảnh**.

Trong **build**, cần có source/bytecode, classpath, model và rule phù hợp để phân tích xuyên qua helper hoặc thư viện. `mvn verify` và `gradlew check` chỉ kích hoạt những plugin/tác vụ đã được cấu hình; không tự thực hiện mọi phân tích taint. Khi detector được nâng cấp, cần kiểm tra những **method summary mới** có thay đổi đường nguồn–đích không.

Trong **CI**, nên:

1. Theo dõi findings mới cùng **rule ID, phiên bản analyzer/model và code revision**.
2. Tách **SQL text sink** khỏi **JDBC bound-value API** trong policy/model.
3. Có test hồi quy cho những phép biến đổi chuỗi/đối tượng thường dùng trong dự án.
4. Không tắt toàn bộ propagation để giảm false positive; thay vào đó, tinh chỉnh **ngữ nghĩa sink** và **summary của transform**.
5. Báo rõ những phần không được phân tích, timeout và `UNKNOWN`; không coi chúng là chứng minh an toàn.
6. Kiểm chứng cả trường hợp **biến đổi rồi vẫn nguy hiểm** lẫn **có ảnh hưởng nhưng không thể gây loại injection đang xét**.

### 12.1. Bộ test nhỏ để đánh giá analyzer

| Test | Ví dụ đường luồng | Kỳ vọng có điều kiện |
| --- | --- | --- |
| Direct | `input -> copy -> SQL concat` | Rule SQL injection nên phát hiện nếu input là untrusted |
| Transformed | `input -> strip -> lowercase -> SQL concat` | Không được làm mất provenance vì transform |
| Builder | `input -> append -> toString -> SQL concat` | Phải theo dõi effect trên receiver |
| Bound value | `input -> setString` trong SQL cố định với `?` | Không báo injection chỉ vì giá trị bound có provenance |
| Numeric | `input.length() -> decimal digits -> SQL concat` | Không đánh đồng với chuỗi SQL tùy ý |
| Implicit | `secret -> condition -> literal output` | Phát hiện khi engine/rule cam kết theo dõi implicit information flow |
| Decode | `input -> URL decode -> file path` | Cần kiểm tra dạng cuối sink diễn giải |
| Heap | `input -> object.field -> get -> sink` | Không bỏ luồng qua field và alias |

**Kỳ vọng tùy hợp đồng của rule.** Một detector chỉ tuyên bố phân tích explicit taint có thể không theo dõi test implicit; cần ghi đó là **giới hạn được công bố**, không tự gọi bộ phân tích sai theo một tiêu chí nó chưa cam kết.

## 13. Bài tập có đáp án

### Bài 1. Sao chép giá trị hay biến đổi?

```java
String a = input;
String b = new String(a);
String c = b.strip();
```

**Câu hỏi:** Phép nào giữ nguyên nội dung? Ở bước nào đối tượng tham chiếu có thể khác? Provenance có cần tiếp tục qua `strip()` không?

**Đáp án:** `a = input` là assignment giữ nguyên nội dung và tham chiếu; `new String(a)` tạo đối tượng `String` khác nhưng giữ cùng ký tự, nếu `a` không null. `strip()` có thể đổi nội dung, nhưng `c` vẫn có thể phụ thuộc đầu vào; với propagation bảo thủ, nguồn không tin cậy cần được giữ qua bước đó.

### Bài 2. Biến đổi rồi nối SQL

```java
String normalized = requestValue.toLowerCase(Locale.ROOT);
String sql = "SELECT * FROM t WHERE name = '" + normalized + "'";
statement.executeQuery(sql);
```

**Câu hỏi:** Việc `toLowerCase` có đủ để bỏ cảnh báo SQL injection không?

**Đáp án:** Không. Hàm đổi chữ không tách dữ liệu khỏi cú pháp SQL và không phải sanitizer cho ngữ cảnh này. `normalized` vẫn do request quyết định và được nối trực tiếp vào SQL text. Nên dùng `PreparedStatement` với placeholder ở vị trí giá trị, cùng các điều kiện nghiệp vụ cần thiết.

### Bài 3. Phụ thuộc nhưng không giữ nội dung

```java
int count = input.length();
String printed = Integer.toString(count);
```

**Câu hỏi:** `printed` có giữ nguyên ký tự input không? Nó còn phụ thuộc input không? Có thể dùng kết luận “tainted” để chứng minh SQL injection trong mọi cách sử dụng `printed` không?

**Đáp án:** Không giữ ký tự gốc; nó chỉ biểu diễn **độ dài** bằng chữ số. Giá trị vẫn phụ thuộc input, nhưng không thể chèn chuỗi SQL tùy ý từ nội dung input qua chuyển đổi này. Một luật injection phải xét ngữ pháp/sink thực tế; một luật confidentiality vẫn có thể quan tâm tới việc lộ độ dài.

### Bài 4. Control dependence

```java
static String label(String token) {
    return "vip".equals(token) ? "gold" : "silver";
}
```

**Câu hỏi:** Có copy ký tự token vào return không? Kết quả có bị token ảnh hưởng không? Loại luồng gì?

**Đáp án:** Không copy. Return là một trong hai literal, nhưng được chọn bởi phép so sánh với `token`, nên có **implicit/control flow influence**. Một công cụ chỉ theo luồng tường minh có thể không gắn nhãn; detector bảo mật cần quyết định mục tiêu là SQL injection, phân quyền hay rò rỉ thông tin.

### Bài 5. Dùng validator miền số

```java
static int validated(String input) {
    int value = Integer.parseInt(input);
    if (value < 1 || value > 10) throw new IllegalArgumentException();
    return value;
}
```

**Câu hỏi:** Trên đường trả về bình thường, có thể chứng minh gì? Đã có thể gán “trusted cho mọi sink” chưa?

**Đáp án:** `1 <= result <= 10`. Đây là hậu điều kiện được kiểm tra; parse có thể ném ngoại lệ nếu chuỗi không hợp lệ. Giá trị vẫn bắt nguồn từ input và chưa chứng minh bất kỳ quyền truy cập nào, nên không thể đổi thành nhãn “an toàn với mọi sink”.

### Bài 6. Decode sau khi kiểm tra

```java
String checked = encoded;
if (checked.contains("/")) throw new IllegalArgumentException();
String decoded = URLDecoder.decode(checked, StandardCharsets.UTF_8);
Path target = base.resolve(decoded);
```

**Câu hỏi:** Điều kiện không chứa `"/"` trước decode có chứng minh đường dẫn cuối không có thành phần phân tách không?

**Đáp án:** Không. Chuỗi mã hóa có thể chứa `%2F`, sau URL decode trở thành `/`. Cần xác định dạng chuẩn sau biến đổi, kiểm tra đích theo ranh giới được phép, cân nhắc symlink/canonicalization và không cho rằng guard trước decode vẫn đúng sau decode.

### Bài 7. Taint qua receiver mutable

```java
StringBuilder builder = new StringBuilder();
builder.append(userInput);
String result = builder.toString();
```

**Câu hỏi:** Nếu analyzer chỉ theo return của `append` mà không theo dõi heap/receiver, điều gì có thể xảy ra?

**Đáp án:** Nó có thể mất liên hệ giữa `userInput` và trạng thái nội bộ `builder`, rồi coi `result` là sạch; đó là nguy cơ **false negative** khi `result` đi vào sink. Cần summary/heap effects cho `append` và `toString`.

### Bài 8. Phân loại hai mục tiêu bảo mật

```java
boolean correct = secret.equals(candidate);
return correct ? "yes" : "no";
```

**Câu hỏi:** Vì sao return có thể liên quan confidentiality dù không chứa `secret`?

**Đáp án:** Nó tiết lộ một bit quan hệ “candidate có bằng secret không”. Đó là ảnh hưởng qua điều khiển/Boolean, không phải copy string. Mức rủi ro phụ thuộc threat model và cơ chế kiểm soát số lần thử, truy cập và hợp đồng xác minh. Không đồng nhất mọi trường hợp trả Boolean với lỗ hổng.

### Bài 9. Xác minh một false positive

Một scanner đánh dấu taint ở `sql` sau:

```java
String sql = "SELECT id FROM t WHERE label = ?";
try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setString(1, untrusted);
    ps.executeQuery();
}
```

**Câu hỏi:** Nếu finding nói “user input được nối vào cú pháp SQL”, lời giải thích đó có đúng không?

**Đáp án:** Không. Đầu vào được truyền dưới dạng **giá trị bind** của `PreparedStatement`, còn chuỗi SQL là literal cố định có placeholder. Finding injection dựa vào “nối vào SQL text” thiếu bằng chứng; cần kiểm tra model sink. Tất nhiên, giá trị ngoài vẫn có thể gây lỗi nghiệp vụ hoặc truy vấn dữ liệu không được phép nếu thiếu phân quyền.

### Bài 10. Cùng dependency, khác sink

Một giá trị `length = secret.length()` được:

1. Dùng làm tham số số trong một câu SQL với `PreparedStatement.setInt`.
2. Ghi ra response công khai cho người dùng không có quyền.

**Câu hỏi:** Cả hai có cùng ý nghĩa bảo mật không?

**Đáp án:** Không. Trường hợp 1 thường không cho phép SQL injection qua cú pháp giá trị nếu bind đúng, dù có thể ảnh hưởng logic truy vấn. Trường hợp 2 có thể rò rỉ **độ dài secret** theo chính sách bảo mật và quyền truy cập. Một hệ thống nhãn duy nhất “tainted” chưa đủ để kết luận cả hai sink có cùng mức rủi ro.

## 14. Những sai lầm cần tránh

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Biến đã `strip()` nên không còn dữ liệu người dùng.” | Chuỗi vẫn có thể phụ thuộc nguồn; strip không phải sanitizer SQL. |
| “Cứ đầu ra khác đầu vào là không còn taint.” | Taint có thể truyền qua phép biến đổi, heap và lời gọi. |
| “Một giá trị phụ thuộc request luôn gây injection.” | Phải xét khả năng thay đổi cú pháp/ngữ cảnh sink. |
| “Dùng hash là chứng minh input đáng tin cậy.” | Hash không xác thực nguồn/ủy quyền; còn khả năng ảnh hưởng thông tin. |
| “Nếu chỉ trả true/false thì không lộ gì.” | Một bit vẫn có thể tiết lộ thông tin, tùy threat model. |
| “Taint analyzer nhất thiết theo dõi mọi nhánh `if`.” | Nhiều công cụ chỉ theo explicit flow; phải đọc phạm vi rule. |
| “Sanitizer cho HTML cũng an toàn với SQL.” | Sanitizer/encoder phải đúng context và chính sách sink. |
| “Không thấy cảnh báo nghĩa là mọi phép biến đổi đã an toàn.” | Cần kiểm tra model, source/sink, coverage, timeout và unknown. |

## 15. Tổng kết

1. **Luồng giữ nguyên giá trị** bảo toàn nội dung đầu vào, ví dụ phép gán và truyền tham số không biến đổi.
2. **Luồng sau biến đổi** không nhất thiết giữ nguyên ký tự/đối tượng, nhưng kết quả vẫn có thể phụ thuộc đầu vào; ví dụ `strip`, lowercase, nối chuỗi, length, parse, hash, encode/decode.
3. **Ảnh hưởng qua điều khiển** xảy ra khi nguồn quyết định nhánh hoặc giá trị literal được chọn; không phải mọi taint engine theo dõi dạng này.
4. **Dependency/provenance** và **khả năng khai thác sink** là hai câu hỏi khác nhau. Một giá trị phụ thuộc HTTP input có thể an toàn cho JDBC bound value mà không hề biến thành “trusted cho mọi ngữ cảnh”.
5. **Validation**, **contextual encoding/sanitization** và **parameterization** có chức năng khác nhau; không được xem mọi transformation là sanitizer.
6. Để phát hiện chính xác, analyzer cần mô hình hóa **phép biến đổi, lời gọi, heap, alias, đường điều khiển, ngoại lệ và ngữ nghĩa API**.
7. **False negative** thường đến từ mất taint ở phép biến đổi/lời gọi chưa biết; **false positive** có thể đến từ gộp mọi dạng ảnh hưởng thành cùng một loại nguy cơ.
8. Khi đọc cảnh báo, hãy dựng **source → các cạnh biến đổi/điều khiển → sink → chính sách của sink**, rồi mới quyết định sửa mã, tinh chỉnh model hay suppress.

**Kết luận:** Phân tích dữ liệu không tin cậy không chỉ hỏi “chuỗi ban đầu còn nguyên vẹn không?” mà hỏi **“nguồn đầu vào có thể ảnh hưởng tới điều gì, bằng cơ chế nào, và ảnh hưởng đó có nguy hiểm trong ngữ cảnh sử dụng hay không?”**. Phân biệt luồng giữ nguyên giá trị, lan truyền ảnh hưởng sau biến đổi và ảnh hưởng qua điều khiển là nền tảng để hiểu taint analysis Java, nhận diện cảnh báo đáng tin và tránh cả lỗi bỏ sót lẫn cảnh báo dư khi tích hợp phân tích tĩnh vào IDE, build và CI.
