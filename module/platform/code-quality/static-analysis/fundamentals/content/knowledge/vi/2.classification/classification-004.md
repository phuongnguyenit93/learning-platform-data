# Luật cục bộ và luật cần suy luận qua nhiều vị trí

Trong **phân tích tĩnh mã nguồn và bytecode**, không phải cảnh báo nào cũng được tạo ra bằng cùng một cách. Một số luật chỉ cần xem một biểu thức, lời gọi hoặc cấu trúc cú pháp. Những luật khác phải lần theo giá trị qua nhiều câu lệnh, nhánh điều khiển, phương thức hoặc lớp để xác định một hành vi có thể xảy ra.

Đây là một cách **phân loại luật phân tích tĩnh theo phạm vi bằng chứng cần thu thập**. Nó giúp người học hiểu vì sao có cảnh báo xuất hiện gần như tức thì trong IDE, có cảnh báo cần phân tích cả dự án, và vì sao hai công cụ có thể đưa ra kết quả khác nhau với cùng một đoạn mã Java.

Sau bài học, bạn có thể:

- Phân biệt luật cục bộ (*local rule*) với luật cần suy luận qua nhiều vị trí (*non-local/multi-location rule*).
- Nhận ra khi nào chỉ cần mẫu cú pháp, khi nào phải dùng luồng điều khiển, luồng dữ liệu và thông tin lời gọi.
- Đọc cảnh báo kèm đường đi và kiểm tra bằng chứng về `null`, tài nguyên, hợp đồng API hoặc dữ liệu không tin cậy.
- Dự đoán các giới hạn về hiệu năng, false positive, false negative khi triển khai công cụ Java trong IDE, build và CI.

## 1. Phân loại theo phạm vi bằng chứng

**Luật** (*rule*) là một kiểm tra do công cụ định nghĩa. **Vị trí báo lỗi** (*report location*) là nơi công cụ hiển thị cảnh báo. Hai khái niệm không đồng nghĩa: một luật có thể gắn cảnh báo vào đúng một dòng nhưng dùng bằng chứng từ hàng chục dòng và nhiều hàm khác.

| Nhóm luật | Bằng chứng thường cần | Ví dụ | Cơ chế thường dùng |
| --- | --- | --- | --- |
| **Cục bộ theo cú pháp** | Một biểu thức, câu lệnh, cấu trúc AST hoặc vùng mã nhỏ | `catch` rỗng; so sánh nội dung `String` bằng `==` | Duyệt AST, so khớp mẫu, đôi khi kiểm tra kiểu |
| **Qua nhiều vị trí trong một phương thức** | Các câu lệnh và nhánh nằm ở các điểm khác nhau | Kiểm tra `null` nhưng vẫn dereference; mở tài nguyên rồi thoát sớm | Đồ thị luồng điều khiển (CFG), phân tích luồng dữ liệu |
| **Qua nhiều phương thức hoặc lớp** | Giá trị hoặc hợp đồng đi qua lời gọi, trường dữ liệu, API | Dữ liệu request đi qua hàm trung gian đến câu SQL | Call graph, tóm tắt hàm, phân tích liên thủ tục, taint analysis |
| **Quy mô dự án** | Quan hệ nhiều gói, module, phụ thuộc hoặc cấu hình | Vòng phụ thuộc giữa các module; quy tắc phân lớp kiến trúc | Đồ thị phụ thuộc, phân tích biểu tượng hoặc kiến trúc |

Ranh giới **không đơn thuần là số dòng mã**. Hai biểu thức đặt cạnh nhau vẫn có thể cần suy luận về đường đi; một lời gọi duy nhất cũng có thể liên quan đến hợp đồng được định nghĩa trong thư viện khác. Ngoài ra, phân loại này **khác** với phân loại theo mục đích (bug, bảo mật, style, bảo trì) hoặc theo đối tượng phân tích (mã nguồn, bytecode). Một lỗi bảo mật nghiêm trọng có thể bắt đầu từ mẫu cục bộ; một lỗi bảo trì đơn giản có thể cần khảo sát cả dự án.

## 2. Luật cục bộ: nhìn cấu trúc hoặc biểu thức

Luật cục bộ thường đặt điều kiện trên một nút cây cú pháp hoặc một cụm nút gần nhau. Công cụ đọc biểu thức, dạng câu lệnh, loại đối tượng hoặc chữ ký lời gọi rồi kiểm tra một mẫu đã biết. Một số luật cần thông tin kiểu hoặc bảng ký hiệu; điều đó không tự động biến chúng thành luật phân tích luồng dữ liệu.

### Ví dụ 1: so sánh `String` bằng tham chiếu

```java
static boolean isReady(String status) {
    return status == "READY"; // So sánh danh tính đối tượng, không so nội dung.
}
```

Trong Java, `==` trên hai tham chiếu kiểm tra chúng có trỏ đến **cùng đối tượng** hay không. Nếu nghiệp vụ muốn kiểm tra nội dung chuỗi, phép so sánh trên có thể cho kết quả sai với `new String("READY")`. Quy tắc này có thể được phát hiện từ toán tử `==` và việc các toán hạng có kiểu `String`, không nhất thiết phải truy vết cách `status` được tạo ra.

```java
static boolean isReady(String status) {
    return "READY".equals(status); // Đúng với cả trường hợp status == null.
}
```

**Giới hạn:** `==` không sai trong mọi ngữ cảnh. Nó phù hợp khi chủ đích là so sánh danh tính, chẳng hạn hai biến có trỏ đến cùng một đối tượng hay không; với giá trị `enum`, `==` là cách so sánh phổ biến. Vì vậy, luật cần xét kiểu và ý định dùng giá trị, không nên kết luận chỉ dựa trên ký tự `==`.

### Ví dụ 2: khối `catch` trống

```java
try {
    Files.delete(path);
} catch (IOException ignored) {
}
```

Một luật tìm khối `catch` không có lệnh có thể cảnh báo việc ngoại lệ bị bỏ qua. Phát hiện này không cần chứng minh tất cả đường thực thi. Tuy nhiên, có những API mà lỗi “không tồn tại” được chủ động bỏ qua theo yêu cầu nghiệp vụ; lúc ấy lập trình viên cần thể hiện rõ ý định, thường bằng việc bắt đúng loại ngoại lệ hẹp hơn hoặc dùng API phù hợp, thay vì vô hiệu hóa cảnh báo trên toàn dự án.

**Điểm mạnh của luật cục bộ:** phạm vi quét nhỏ, chi phí thấp, thường phản hồi nhanh trong IDE, thông điệp dễ gắn với dòng mã và cách sửa tương đối rõ. **Giới hạn:** mẫu có vẻ nguy hiểm chưa chắc dẫn đến lỗi thực tế; luật không nhìn thấy thông tin nằm ở nơi khác có thể tạo false positive hoặc bỏ sót trường hợp biến đổi phức tạp.

## 3. Luật qua nhiều vị trí trong cùng phương thức

Với những luật này, một dòng mã riêng lẻ chưa cung cấp đủ bằng chứng. Công cụ phải biết giá trị biến có thể là gì tại điểm sử dụng và **đường thực thi nào có thể đi tới đó**.

### Ví dụ 3: kiểm tra `null` nhưng chưa thoát nhánh

```java
static int lengthOfTitle(String title) {
    if (title == null) {
        System.err.println("Thiếu tiêu đề");
    }
    return title.trim().length();
}
```

Cảnh báo NPE xuất hiện tại `title.trim()` nhưng bằng chứng nằm ở cả kiểm tra `title == null`, việc nhánh đó **không `return` hoặc `throw`**, và lệnh gọi `trim()` sau khi hai nhánh nhập lại.

```mermaid
flowchart TD
    A[Nhận title] --> B{title == null?}
    B -- Có --> C[Ghi log]
    B -- Không --> D[Gọi title.trim]
    C --> D
    D --> E[Có thể NPE nếu title null]
```

Công cụ dùng **control-flow graph (CFG)** để tìm các đường đi và dùng thông tin **nullability** để xác định `title` có thể null tại lời gọi. Nếu yêu cầu nghiệp vụ coi `null` là tiêu đề trống:

```java
static int lengthOfTitle(String title) {
    if (title == null) {
        return 0;
    }
    return title.trim().length();
}
```

Sau khi rẽ nhánh, đường tới `trim()` chỉ còn các trường hợp `title != null` (giả sử không có thay đổi phức tạp nào khác đối với giá trị). Cách sửa phải dựa trên hợp đồng nghiệp vụ: có hệ thống cần ném `IllegalArgumentException` thay vì trả `0`.

### Ví dụ 4: đường thoát sớm làm rò rỉ tài nguyên

```java
static int firstByte(Path path, boolean skip) throws IOException {
    InputStream input = Files.newInputStream(path);
    if (skip) {
        return -1; // Có đường thoát không đóng input.
    }
    int result = input.read();
    input.close();
    return result;
}
```

Ngay cả khi `skip == false`, `input.read()` có thể ném `IOException` và bỏ qua `close()`. Muốn phát hiện đầy đủ, luật cần nối các vị trí mở, sử dụng, đóng tài nguyên và các cạnh ngoại lệ trong CFG. Việc chỉ tìm dòng `input.close()` không đủ để chứng minh mọi đường đi đều đóng tài nguyên.

```java
static int firstByte(Path path, boolean skip) throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        if (skip) {
            return -1;
        }
        return input.read();
    }
}
```

`try-with-resources` thể hiện vòng đời tài nguyên rõ ràng hơn. Quy tắc tài nguyên cần hiểu các trường hợp **chuyển giao quyền sở hữu**: nếu hàm trả stream cho người gọi với hợp đồng họ phải đóng, việc hàm tạo stream không tự đóng có thể là chủ đích đúng.

### Ví dụ 5: giá trị được gán ở nhiều nhánh

```java
static int average(int total, boolean emptyMode) {
    int count = 10;
    if (emptyMode) {
        count = 0;
    }
    return total / count; // Có đường đi chia cho 0.
}
```

Luật có phân tích **định nghĩa tới được** (*reaching definitions*) hoặc lan truyền hằng (*constant propagation*) có thể thấy `count` nhận `10` hay `0` tùy nhánh, và `0` vẫn đi tới phép chia. Dòng `return` không tự thể hiện giá trị có thể là `0`; cần liên kết điểm gán và điểm sử dụng.

Một cách xử lý là làm rõ hợp đồng cho `emptyMode`:

```java
static int average(int total, boolean emptyMode) {
    if (emptyMode) {
        throw new IllegalStateException("Không thể tính trung bình khi không có phần tử");
    }
    return total / 10;
}
```

Trong chương trình thực, mẫu chia cho `0` có thể đi qua nhiều phép tính, mảng, trường hoặc kết quả lời gọi hàm. Đó là lý do phân tích luồng dữ liệu cần thiết cho nhiều luật tính đúng đắn.

## 4. Luật qua nhiều phương thức: theo dấu dữ liệu và hợp đồng

Khi nguồn dữ liệu và nơi sử dụng ở hai phương thức khác nhau, công cụ cần hiểu đường truyền **qua lời gọi** (*interprocedural analysis*). Một số bộ phân tích xây dựng đồ thị lời gọi (*call graph*), dùng bản tóm tắt hành vi (*function summaries*), mô hình thư viện và phân tích luồng dữ liệu giữa các phương thức.

### Ví dụ 6: dữ liệu từ HTTP request đến SQL

```java
// Giả sử các lớp HttpServletRequest và JDBC đã được import.
static void handle(HttpServletRequest request, Connection connection)
        throws SQLException {
    String email = request.getParameter("email"); // Nguồn không tin cậy.
    findByEmail(connection, email);                 // Truyền sang hàm khác.
}

static void findByEmail(Connection connection, String email)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE email = '" + email + "'";
    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}
```

Cảnh báo SQL injection được chứng minh bằng chuỗi bằng chứng có thể trải qua nhiều vị trí:

```mermaid
flowchart LR
    A[request.getParameter: source] --> B[Biến email trong handle]
    B --> C[Đối số findByEmail]
    C --> D[Tham số email ở hàm nhận]
    D --> E[Nối chuỗi SQL]
    E --> F[executeQuery: sink]
```

Đây là một ví dụ về **taint analysis**: nguồn (*source*) cung cấp dữ liệu không tin cậy; dữ liệu được truyền/biến đổi (*propagation*); vị trí sử dụng nhạy cảm là *sink*. Một luật chỉ nhìn dòng `executeQuery(sql)` có thể không biết `sql` có được ghép từ request hay không. Một luật chỉ tìm phép nối chuỗi SQL có thể tạo cảnh báo đáng nghi, nhưng không chứng minh nguồn dữ liệu ở đoạn mã cụ thể.

Cách sửa phù hợp là tham số hóa giá trị:

```java
static void findByEmail(Connection connection, String email)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE email = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, email);
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Một công cụ có mô hình JDBC phù hợp có thể coi việc gán giá trị qua `PreparedStatement.setString` là đường sử dụng an toàn cho **giá trị tham số**. Điều này không cho phép tùy ý nối tên bảng hay tên cột: định danh SQL động vẫn cần giới hạn bằng danh sách cho phép. Công cụ phải nhận biết chính xác API và cách dữ liệu đi qua thư viện thì kết quả mới đáng tin cậy.

### Ví dụ 7: hợp đồng trả về qua lời gọi

```java
static String findNickname(Map<String, String> users, String id) {
    return users.get(id); // Map.get có thể trả null nếu không có khóa.
}

static int nicknameLength(Map<String, String> users, String id) {
    return findNickname(users, id).length(); // Có thể NPE.
}
```

Lỗi tiềm ẩn nằm tại lời gọi `.length()` nhưng điều kiện gây lỗi bắt nguồn từ `Map.get` trong hàm khác. Bộ phân tích có thể phát hiện bằng cách đi vào thân `findNickname`, dùng tóm tắt “kết quả có thể null” hoặc đọc một hợp đồng nullability đã được khai báo. **Không nhất thiết phải phân tích toàn bộ thân hàm** nếu có thông tin hợp đồng đủ mạnh và đáng tin.

Ví dụ sửa khi khóa không tồn tại phải trả `0`:

```java
static int nicknameLength(Map<String, String> users, String id) {
    String nickname = findNickname(users, id);
    return nickname == null ? 0 : nickname.length();
}
```

Trong dự án lớn, `findNickname` có thể nằm trong thư viện không có mã nguồn. Khi đó, annotation, bytecode, stub hợp đồng và mô hình API giúp công cụ suy luận; thiếu chúng có thể làm cảnh báo không xuất hiện hoặc kém chính xác. Các annotation như `@Nullable` chỉ hữu ích nếu bộ kiểm tra đang dùng **thực sự hiểu** và thực thi quy ước của chúng.

## 5. Những kỹ thuật tạo nên phạm vi suy luận

Mức độ “cục bộ” của luật liên quan đến lượng thông tin mà bộ phân tích phải xây dựng. Bảng sau giúp đọc tài liệu công cụ và hiểu tại sao một quy tắc cần nhiều thời gian hơn quy tắc khác.

| Kỹ thuật | Cung cấp thông tin gì? | Phù hợp với luật nào? |
| --- | --- | --- |
| AST và mẫu cú pháp | Hình dạng biểu thức, câu lệnh, lời gọi | `catch` rỗng, mẫu so sánh sai, cấu trúc khó bảo trì |
| Phân giải kiểu/ký hiệu | Kiểu thực của biểu thức, định nghĩa được tham chiếu | Phân biệt `String ==` với `enum ==`, kiểm tra API |
| CFG | Nhánh, vòng lặp, cạnh ngoại lệ, khả năng tới một lệnh | Null dereference theo nhánh, mã không thể tới, rò rỉ tài nguyên |
| Dataflow | Trạng thái giá trị tại các điểm chương trình | Giá trị có thể null, có thể bằng `0`, tài nguyên đã đóng hay chưa |
| Diễn giải trừu tượng (*abstract interpretation*) | Tính gần đúng tập trạng thái có thể xảy ra | Miền nullability, khoảng số, trạng thái tài nguyên |
| Call graph và phân tích liên thủ tục | Quan hệ bên gọi/bên nhận, giá trị truyền qua hàm | Hợp đồng trả về, taint giữa các hàm, lỗi xuyên lớp |
| Taint analysis | Nguồn dữ liệu, lan truyền, điểm sử dụng nhạy cảm | SQL injection, một số dạng XSS, command injection |

### Minh họa diễn giải trừu tượng với trạng thái null

Để phân tích mọi chuỗi đầu vào là không thực tế, một bộ phân tích có thể đại diện trạng thái của biến bằng các giá trị trừu tượng:

| Giá trị trừu tượng | Ý nghĩa |
| --- | --- |
| `NULL` | Giá trị được biết là null trên đường đang xét |
| `NON_NULL` | Giá trị được biết là khác null |
| `MAYBE_NULL` | Có đường đi null và có đường đi khác null, hoặc chưa đủ thông tin |

Khi nhập hai đường đi, phép **join** kết hợp thông tin: `NULL ⊔ NON_NULL = MAYBE_NULL`. Đây là mô hình minh họa tối giản; mỗi engine có miền trạng thái và quy tắc truyền trạng thái riêng.

```java
static int normalizedLength(String text) {
    if (text == null) {
        text = "";
    }
    return text.length();
}
```

Trước `if`, `text` có thể ở trạng thái `MAYBE_NULL`. Ở nhánh `text == null`, sau phép gán `text = ""`, trạng thái thành `NON_NULL`; ở nhánh còn lại, `text` cũng `NON_NULL`. Sau khi hai nhánh nhập lại, công cụ đủ khả năng theo dõi luồng sẽ kết luận lời gọi `length()` an toàn đối với `null`.

Trái lại, trong ví dụ `lengthOfTitle`, nhánh null chỉ ghi log nên tại điểm nhập nhánh vẫn phải xét `MAYBE_NULL`.

### Độ nhạy làm thay đổi kết quả

- **Path-sensitive:** phân biệt các điều kiện trên những đường đi; giảm cảnh báo sai khi một nhánh đã kiểm tra giá trị. Phân tích không nhạy đường đi có thể gộp trạng thái sớm hơn.
- **Context-sensitive:** phân biệt các ngữ cảnh gọi cùng một phương thức; giúp xử lý trường hợp một caller truyền giá trị an toàn, caller khác truyền dữ liệu không tin cậy.
- **Field-sensitive:** phân biệt trường của đối tượng thay vì gộp tất cả vào một trạng thái; hữu ích khi một trường đã được khởi tạo còn trường khác chưa.
- **Alias-aware:** theo dõi nhiều biến/tham chiếu trỏ tới cùng đối tượng; quan trọng với thay đổi trạng thái qua helper, collection và cấu trúc mutable.

Các lựa chọn này tạo đánh đổi giữa **độ chính xác, thời gian chạy và bộ nhớ**. Không phải công cụ nào cũng áp dụng tất cả, và ngay trong một công cụ, từng rule có thể dùng engine khác nhau. Sự hiện diện của CFG hoặc call graph cũng không bảo đảm đã mô hình hóa đầy đủ reflection, native code, dynamic dispatch, đồng thời hoặc các thư viện bên ngoài.

## 6. Khi nào một cảnh báo đáng tin? False positive và false negative

Đọc thông điệp nên tách **mẫu được tìm thấy** khỏi **bằng chứng cho lỗi thật**.

### Tình huống A: cảnh báo cục bộ có thể là chủ ý

```java
if (current == cached) {
    // Mục tiêu là biết hai tham chiếu có cùng đối tượng hay không.
}
```

Một luật cấm `==` trên tất cả đối tượng sẽ cho cảnh báo sai. Quy tắc tốt cần giới hạn theo kiểu hoặc mục đích; người review cần kiểm tra hợp đồng chứ không áp dụng máy móc một đề xuất sửa.

### Tình huống B: bảo vệ nằm ở phương thức khác

```java
static String requirePresent(String input) {
    return Objects.requireNonNull(input);
}

static int length(String input) {
    String checked = requirePresent(input);
    return checked.length();
}
```

Nếu engine không hiểu hợp đồng của `Objects.requireNonNull` hoặc không truyền thông tin qua `requirePresent`, nó có thể cho **false positive** rằng `checked` có thể null. Một checker có mô hình hợp đồng phù hợp sẽ hiểu rằng nếu `requirePresent` trả về bình thường thì kết quả không null.

### Tình huống C: lỗi nằm ngoài phạm vi mô hình hóa

Nếu dữ liệu từ HTTP đi qua reflection, thư viện ngoài hoặc một callback mà công cụ không theo dõi rồi mới đến `executeQuery`, scanner giới hạn ở từng phương thức có thể **bỏ sót** (false negative) đường truyền nguy hiểm. Không có cảnh báo không có nghĩa an toàn, và một cảnh báo chỉ là điểm bắt đầu cho việc xác nhận điều kiện thực tế.

Khi xử lý một kết quả, cần hỏi: (1) nguồn hoặc điều kiện ban đầu là gì, (2) có đường thực thi tới vị trí báo lỗi không, (3) dữ liệu được biến đổi hoặc kiểm tra ở đâu, (4) hợp đồng của API có xác nhận giả định của công cụ không, và (5) có thể chứng minh cách sửa loại bỏ nguy cơ không?

## 7. Đọc báo cáo và đưa các nhóm luật vào quy trình Java

Với luật cục bộ, cảnh báo thường chỉ đến biểu thức hoặc lệnh vi phạm. Với luật nhiều vị trí, báo cáo chất lượng có thể hiển thị **source → propagation → sink**, nhánh dẫn đến dereference, hoặc chuỗi mở → sử dụng → thoát mà không đóng tài nguyên. Một số công cụ chỉ hiển thị vị trí cuối và mô tả; khi đó cần tự truy ngược biến/đường gọi hoặc dùng khả năng điều hướng của IDE.

Quy trình xử lý có thể áp dụng cho cả hai nhóm:

1. **Đọc mã luật và mô tả:** phân biệt rule kiểm tra style, maintainability, bug hay security; mức độ nghiêm trọng và độ tin cậy là hai khía cạnh khác nhau.
2. **Xác định phạm vi bằng chứng:** chỉ là cấu trúc tại một dòng, nhiều dòng trong hàm, hay đường gọi xuyên hàm? Đừng chỉ đọc dòng bị gạch dưới.
3. **Xác minh bằng hợp đồng và đầu vào:** kiểm tra nullability, nguồn dữ liệu, kiểu, ownership, nhánh ngoại lệ; dựng tình huống cụ thể có thể tái hiện khi hợp lý.
4. **Sửa đúng nguyên nhân:** sửa phép so sánh, thêm điểm thoát, dùng `try-with-resources`, ràng buộc input hoặc tham số hóa SQL theo tình huống.
5. **Chạy lại và giữ dấu vết:** dùng test để xác minh hành vi, phân tích lại bằng cùng cấu hình; suppress cục bộ khi đã có bằng chứng cảnh báo sai và ghi rõ lý do.

| Nơi chạy | Luật cục bộ | Luật cần suy luận qua nhiều vị trí |
| --- | --- | --- |
| **IDE** | Thường phù hợp để chạy liên tục, phản hồi theo lần gõ/chỉnh sửa | Có thể dùng phân tích trong phương thức hoặc chạy theo yêu cầu; quét liên thủ tục lớn có thể chậm |
| **Build** | Kiểm tra tập trung bằng cấu hình chung | Thu thập bytecode, thông tin phụ thuộc, hợp đồng hoặc phân tích rộng hơn khi công cụ hỗ trợ |
| **CI / pull request** | Bắt lỗi mới và quy ước mã | Chạy scan có đủ ngữ cảnh dự án, ưu tiên vấn đề nghiêm trọng và đường dữ liệu nhạy cảm |

Ví dụ, `mvn -B verify` hoặc `./gradlew check` **chỉ chạy những bộ phân tích đã được cấu hình và gắn vào lifecycle/task graph**. Không thể suy ra rằng lệnh build mặc định tự chạy Checkstyle, PMD, SpotBugs, Error Prone, NullAway hay một hệ thống taint analysis. Từng công cụ có phạm vi phân tích khác nhau; cần xem tài liệu và kiểm chứng cấu hình thực tế của dự án.

Với mã cũ có nhiều cảnh báo, nhóm có thể đặt baseline, chặn **vấn đề mới** thuộc nhóm đáng tin và ảnh hưởng cao, rồi xử lý tồn đọng có kế hoạch. Không nên quy định “mọi cảnh báo đều chặn merge” mà không xét false positive, chi phí chạy và khả năng phản hồi. Đặc biệt, kết quả “zero warnings” không thay thế test, review hoặc đánh giá bảo mật.

## 8. Bài tập nhận diện phạm vi suy luận

Với mỗi tình huống, hãy xác định thông tin tối thiểu cần thiết để đưa ra kết luận có căn cứ.

**Bài 1.** Một phương thức có `catch (Exception e) {}`. Công cụ cảnh báo `catch` rỗng. Đây là loại luật nào? Có thể luôn kết luận chương trình sai không?

**Bài 2.** Trong một hàm, `int denominator = 1;`, sau đó một nhánh gán `denominator = 0;`, cuối hàm có `result / denominator`. Cần phân tích gì?

**Bài 3.** `request.getParameter("name")` ở controller, giá trị truyền qua hai service và cuối cùng được nối vào câu SQL. Cần phân tích gì để xác định đường đi?

**Bài 4.** Một hàm gọi helper kiểm tra null và luôn `throw` nếu null; ở dòng kế tiếp có dereference. Công cụ vẫn báo lỗi null. Có thể thiếu thông tin nào?

**Bài 5.** Cảnh báo được hiển thị tại một dòng `executeQuery(sql)`. Điều đó có chứng tỏ đây là luật cục bộ không?

### Đáp án gợi ý

1. **Luật cục bộ:** có thể phát hiện trên AST của `catch`. Không thể mặc định kết luận lỗi chắc chắn; phải kiểm tra mục đích bỏ qua ngoại lệ và hợp đồng nghiệp vụ.
2. **Luật qua nhiều vị trí trong phương thức:** cần theo dõi phép gán và đường đi tới phép chia, thường bằng CFG kết hợp dataflow/constant propagation.
3. **Luật liên thủ tục:** cần nối source, đối số/tham số qua các lời gọi, phép ghép SQL và sink; taint analysis có mô hình API phù hợp là một cách tiếp cận.
4. **Thông tin hợp đồng và suy luận qua lời gọi:** checker có thể chưa hiểu helper luôn trả giá trị khác null khi kết thúc bình thường.
5. **Không:** vị trí báo lỗi có thể là sink cuối cùng của đường dữ liệu xuyên nhiều hàm. Phải xem bằng chứng và thuật toán của rule.

## 9. Ghi nhớ khi đánh giá một luật phân tích tĩnh

- Phân loại theo **phạm vi bằng chứng**, không theo số dòng bị gạch chân hoặc mức độ nghiêm trọng.
- Luật cục bộ chủ yếu nhận dạng cấu trúc; luật nhiều vị trí cần mô hình luồng điều khiển, luồng dữ liệu, hợp đồng hoặc lời gọi.
- Phân tích trong một phương thức và phân tích liên thủ tục là hai mức mở rộng khác nhau; không mặc định một công cụ hỗ trợ cả hai với mọi quy tắc.
- Khi có nhánh, ngoại lệ, alias, thư viện hoặc framework, phải kiểm tra các giả định và giới hạn của mô hình phân tích.
- Dùng cảnh báo để tìm nguyên nhân có thể kiểm chứng, sửa hành vi và tái chạy công cụ; tránh việc xóa cảnh báo bằng thay đổi làm sai hợp đồng.

**Kết luận:** Luật cục bộ mang lại phản hồi nhanh và dễ giải thích; luật suy luận qua nhiều vị trí có thể phát hiện những rủi ro khó thấy hơn, nhưng đòi hỏi thêm thông tin và nhiều đánh đổi. Hiểu đường đi từ **bằng chứng → kết luận → vị trí cảnh báo** giúp sử dụng các công cụ phân tích tĩnh Java một cách chính xác trong IDE, build và CI.
