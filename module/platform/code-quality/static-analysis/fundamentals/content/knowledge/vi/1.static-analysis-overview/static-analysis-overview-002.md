# Vai trò của phân tích tĩnh trong phát hiện lỗi, kiểm tra hợp đồng và duy trì chất lượng mã

Phân tích tĩnh (*static analysis*) kiểm tra mã nguồn, cây cú pháp hoặc bytecode mà không cần chạy chương trình theo các đầu vào thực tế. Trong một dự án Java, nó giúp nhóm phát hiện sớm những đường đi có thể gây lỗi, kiểm tra các giả định giữa những phần mã và duy trì những quy tắc chất lượng nhất quán qua nhiều lần thay đổi.

Ba vai trò chính có liên hệ chặt chẽ nhưng không đồng nhất:

1. **Phát hiện lỗi:** tìm các mẫu mã hoặc đường thực thi có khả năng dẫn đến lỗi, chẳng hạn dereference giá trị `null`, bỏ quên đóng tài nguyên hoặc đưa dữ liệu người dùng vào câu lệnh SQL.
2. **Kiểm tra hợp đồng:** đối chiếu cách sử dụng API với những điều kiện đã được khai báo hoặc suy ra, chẳng hạn tham số không được `null`, khoảng giá trị hợp lệ và nghĩa vụ đóng tài nguyên.
3. **Duy trì chất lượng:** đưa các quy tắc về tính đúng đắn, bảo mật và khả năng bảo trì vào IDE, quá trình review và CI để hạn chế phát sinh nợ kỹ thuật.

> **Phạm vi:** Bài này tập trung vào *vai trò* của phân tích tĩnh trong quy trình phát triển Java. Các khái niệm luồng điều khiển, luồng dữ liệu và diễn giải trừu tượng được giới thiệu ở mức cần thiết để hiểu tại sao công cụ đưa ra cảnh báo; không giả định rằng mọi công cụ đều chứng minh được mọi thuộc tính của chương trình.

## 1. Phân tích tĩnh quan sát điều gì?

Xét một phương thức Java:

```java
static int countCharacters(String input) {
    if (input == null) {
        System.out.println("Chưa có dữ liệu");
    }
    return input.trim().length();
}
```

Mã biên dịch được, nhưng khi `input == null`, luồng thực thi vẫn đi đến `input.trim()` và gây `NullPointerException`. Công cụ có phân tích luồng điều khiển (*control flow*) và trạng thái null có thể chỉ ra vấn đề mà không cần tạo test với đầu vào `null`.

Để đi từ mã đến cảnh báo, một bộ phân tích thường dùng một hoặc nhiều dạng thông tin:

| Thông tin | Câu hỏi công cụ cố trả lời | Ví dụ |
| --- | --- | --- |
| Cú pháp và cấu trúc (AST) | Mã có vi phạm quy tắc hoặc mẫu đáng ngờ không? | Biểu thức điều kiện thừa, khối `catch` rỗng. |
| Luồng điều khiển (CFG) | Có thể đi đến dòng nào từ nhánh nào? | Dòng gọi phương thức vẫn chạy sau nhánh phát hiện `null`. |
| Luồng dữ liệu | Một giá trị được gán, biến đổi và sử dụng ở đâu? | Dữ liệu từ request đi tới câu SQL. |
| Kiểu, chú giải và hợp đồng | Giá trị có phù hợp với ràng buộc ở vị trí dùng không? | Truyền giá trị có thể `null` cho tham số bắt buộc không null. |
| Bytecode và phụ thuộc | Hành vi hoặc lời gọi API nào xuất hiện sau biên dịch? | Phân tích các lớp `.class` và lời gọi thư viện. |

**Phân biệt ba mức kiểm tra:** trình biên dịch Java từ chối nhiều lỗi kiểu hoặc cú pháp; kiểm tra tĩnh bổ sung có thể tìm các tình huống nguy hiểm mà trình biên dịch chấp nhận; test động thực thi mã trên những trường hợp cụ thể để xác minh hành vi. Ba cách hỗ trợ nhau, không thay thế hoàn toàn nhau.

Một số công cụ Java thường gặp gồm Checkstyle (quy ước mã), PMD (quy tắc và vấn đề bảo trì), SpotBugs (mẫu lỗi trên bytecode), Error Prone (kiểm tra bổ sung khi biên dịch), Checker Framework hoặc NullAway (kiểm tra một số hợp đồng kiểu/null) và các nền tảng như SonarQube (tổng hợp vấn đề và chính sách chất lượng). **Khả năng phát hiện cụ thể phụ thuộc phiên bản, bộ quy tắc và cấu hình**; tên công cụ không bảo đảm rằng mọi cảnh báo minh họa trong bài sẽ tự động xuất hiện.

## 2. Phát hiện lỗi trước khi chúng biểu hiện lúc chạy

### 2.1. Lỗi phụ thuộc đường thực thi

Trong ví dụ `countCharacters`, công cụ phải xét ít nhất hai đường đi:

```text
input == null ?
    Có  -> ghi log -> input.trim() -> lỗi
    Không ---------> input.trim() -> an toàn với điều kiện input không null
```

Có hai cách sửa tùy hợp đồng của API. Nếu `null` là đầu vào không hợp lệ, từ chối rõ ràng:

```java
static int countCharacters(String input) {
    Objects.requireNonNull(input, "input");
    return input.trim().length();
}
```

Nếu `null` có nghĩa là “chưa có dữ liệu”, cần xử lý và **thoát khỏi đường đi đó**:

```java
static int countCharacters(String input) {
    if (input == null) {
        return 0;
    }
    return input.trim().length();
}
```

`Objects.requireNonNull` tạo kiểm tra ở **thời điểm chạy**; nhiều bộ phân tích cũng hiểu rằng sau lời gọi thành công, `input` không còn null. Chọn cách sửa phải dựa trên yêu cầu nghiệp vụ, không chỉ để xóa cảnh báo.

### 2.2. Lỗi vòng đời tài nguyên

```java
static String readFirstLine(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    return reader.readLine();
}
```

`reader` cần được đóng dù đọc thành công hay ném ngoại lệ. Một bộ phân tích theo dõi tài nguyên có thể cảnh báo rằng tài nguyên đã mở không được giải phóng trên mọi đường đi.

```java
static String readFirstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

`try-with-resources` biểu đạt nghĩa vụ đóng một cách tường minh và vẫn xử lý trường hợp có ngoại lệ. Mẫu tư duy tương tự áp dụng cho stream, connection, statement và các tài nguyên có sở hữu rõ ràng; quy tắc cụ thể về ai được phép đóng vẫn phải theo hợp đồng API.

### 2.3. Lỗi bảo mật theo luồng dữ liệu

```java
String email = request.getParameter("email");
String sql = "SELECT id FROM users WHERE email = '" + email + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
```

`email` đến từ nguồn không đáng tin (*source*), được nối vào câu truy vấn và đi tới thao tác thực thi (*sink*). Phân tích luồng dữ liệu có theo dõi dữ liệu không tin cậy (*taint analysis*) có thể phát hiện rủi ro SQL injection nếu hiểu được các API và đường truyền giá trị liên quan.

```java
String email = request.getParameter("email");
String sql = "SELECT id FROM users WHERE email = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);
    try (ResultSet result = statement.executeQuery()) {
        // Xử lý các dòng kết quả ở đây.
    }
}
```

Tham số hóa tách giá trị đầu vào khỏi cấu trúc SQL. Việc tự thêm dấu nháy, thay ký tự hoặc chỉ kiểm tra đầu vào bằng biểu thức chính quy không phải giải pháp tổng quát thay thế prepared statement. Nếu ghép động **tên cột/tên bảng**, placeholder SQL thông thường không áp dụng cho định danh: phải chọn từ danh sách định danh được phép.

### 2.4. Những nhóm lỗi thường được tìm kiếm

| Nhóm vấn đề | Ví dụ điển hình | Giới hạn cần nhớ |
| --- | --- | --- |
| Null và API | Gọi phương thức trên giá trị có thể null; gọi `Optional.get()` khi rỗng. | Cần thông tin về trạng thái và hợp đồng của giá trị. |
| Luồng điều khiển | Nhánh không thể tới, điều kiện luôn đúng/sai, thiếu nhánh thoát. | Độ chính xác giảm khi có reflection, lời gọi động hoặc giả định từ hệ thống bên ngoài. |
| Tài nguyên | Không đóng stream/connection; đóng sai đối tượng sở hữu. | Công cụ phải biết API nào cấp phát và ai chịu trách nhiệm đóng. |
| Bảo mật | SQL injection, dữ liệu không tin cậy đi vào vị trí nhạy cảm. | Không phải mọi scanner quy tắc đều thực hiện taint analysis. |
| Đồng thời | Mẫu khóa không nhất quán, chia sẻ trạng thái mutable nguy hiểm. | Nhiều lỗi phụ thuộc lịch chạy và không thể kết luận chỉ từ mẫu cú pháp. |
| Bảo trì | Mã lặp, điều kiện phức tạp, quy tắc đặt tên không nhất quán. | Đây có thể là rủi ro dài hạn, không có nghĩa chương trình đang sai. |

## 3. Kiểm tra hợp đồng giữa các thành phần

**Hợp đồng phần mềm** (*software contract*) mô tả điều kiện mà một thành phần yêu cầu và điều nó cam kết cung cấp. Trong Java, hợp đồng có thể nằm trong kiểu, chữ ký phương thức, annotation, tài liệu API, kiểm tra lúc chạy hoặc quy tắc do công cụ phân tích cấu hình.

| Thành phần hợp đồng | Ý nghĩa | Ví dụ trong ứng dụng đặt hàng |
| --- | --- | --- |
| Tiền điều kiện (*precondition*) | Điều kiện bên gọi phải bảo đảm trước lời gọi. | `price >= 0`, `percent` trong khoảng `0..100`. |
| Hậu điều kiện (*postcondition*) | Điều kiện phải đúng khi phương thức kết thúc bình thường. | Tiền sau giảm không âm và không lớn hơn giá ban đầu. |
| Bất biến (*invariant*) | Điều kiện luôn phải được giữ tại các điểm quy định. | Số lượng hàng còn lại không âm. |
| Hợp đồng nullability | Giá trị nào được phép null, kết quả nào luôn khác null. | `customerId` bắt buộc có giá trị. |
| Hợp đồng tài nguyên | Thành phần nào tạo, sở hữu, chuyển giao hoặc đóng tài nguyên. | Bên mở `InputStream` chịu trách nhiệm đóng theo tài liệu API. |

Ví dụ, một phương thức biểu đạt tiền điều kiện và cung cấp hậu điều kiện có thể kiểm chứng bằng suy luận:

```java
static int discountedPrice(int price, int percent) {
    if (price < 0) {
        throw new IllegalArgumentException("price must be non-negative");
    }
    if (percent < 0 || percent > 100) {
        throw new IllegalArgumentException("percent must be in 0..100");
    }

    int discount = (int) ((long) price * percent / 100);
    return price - discount;
}
```

Với đầu vào hợp lệ, `0 <= discount <= price`, nên kết quả thuộc đoạn `0..price`. Ép `price` sang `long` trước phép nhân ngăn tràn số ở biểu thức trung gian `int`. Các kiểm tra `if` ở đây **thực thi khi chạy**; một công cụ đủ mạnh có thể suy ra một phần miền giá trị, nhưng scanner thông thường không mặc nhiên chứng minh toàn bộ hậu điều kiện.

### Hợp đồng được kiểm tra ở giai đoạn nào?

- **Lúc biên dịch:** hệ thống kiểu Java bắt lỗi như truyền `String` vào vị trí yêu cầu `int`; `@Override` cũng giúp trình biên dịch kiểm tra phương thức thật sự override.
- **Lúc phân tích tĩnh mở rộng:** công cụ chuyên biệt có thể dựa trên `@NonNull`, `@Nullable` hoặc những annotation tương ứng để phát hiện truyền/gán giá trị trái hợp đồng. Phải cài và bật cơ chế kiểm tra tương thích; chỉ thêm annotation chưa đủ.
- **Lúc chạy:** `Objects.requireNonNull`, `if (...) throw ...`, hoặc ràng buộc Bean Validation được kích hoạt đúng cách mới thực sự kiểm tra giá trị tại runtime. Annotation như `@NotNull` trong Bean Validation không tự biến thành phép chứng minh tĩnh.
- **Qua test:** unit test, integration test và property-based test kiểm chứng hành vi trên dữ liệu được tạo/chọn. Test vẫn cần thiết để xác nhận đặc tả nghiệp vụ và tương tác thực.

Ví dụ minh họa lỗi hợp đồng nullability:

```java
// Ví dụ giả định dự án đã cấu hình checker hiểu @NonNull/@Nullable.
@NonNull String displayName(@Nullable String rawName) {
    return rawName.trim(); // Có thể vi phạm: rawName được phép null.
}
```

Một bộ kiểm tra nullability phù hợp có thể yêu cầu xử lý `rawName == null` trước khi gọi `trim()`. Điều này khác với trình biên dịch Java thuần vốn không diễn giải mọi annotation nullability. Khi thư viện không cung cấp hợp đồng chính xác, nhóm cần bổ sung stub, chú giải hoặc các kiểm tra cục bộ phù hợp thay vì cho rằng công cụ biết toàn bộ ý nghĩa nghiệp vụ.

## 4. Duy trì chất lượng mã trong quá trình phát triển

Lợi ích lớn của phân tích tĩnh xuất hiện khi cùng một bộ quy tắc được áp dụng liên tục: lập trình viên thấy vấn đề gần thời điểm viết mã, reviewer tập trung vào thiết kế và nghiệp vụ, còn CI ngăn các thay đổi mới vi phạm chính sách đã thống nhất.

| Điểm tích hợp | Giá trị đem lại | Thực hành phù hợp |
| --- | --- | --- |
| IDE hoặc trình biên dịch | Phản hồi sớm ngay tại vị trí mã đang sửa. | Hiển thị cảnh báo liên quan; ưu tiên sửa nguyên nhân. |
| Pull request | Phát hiện lỗi trong phạm vi thay đổi dễ xem xét. | Chạy cùng cấu hình chuẩn, chú trọng vấn đề mới. |
| CI | Thực thi quy tắc nhất quán với cả nhóm. | Fail build với nhóm lỗi có mức tin cậy và tác động cao theo chính sách. |
| Theo dõi dài hạn | Biết xu hướng cảnh báo tồn đọng và nợ kỹ thuật. | Gán người phụ trách, ghi lý do ngoại lệ, giảm tồn đọng theo kế hoạch. |

Một pipeline Java thường có chuỗi phản hồi như sau:

```mermaid
flowchart LR
    A[Viết mã trong IDE] --> B[Biên dịch và phân tích tĩnh]
    B --> C[Pull request và code review]
    C --> D[CI: build, test, scan]
    D --> E{Đạt chính sách chất lượng?}
    E -- Có --> F[Sẵn sàng tích hợp]
    E -- Không --> G[Sửa hoặc xử lý cảnh báo có căn cứ]
    G --> A
```

Trong dự án Maven, lệnh `mvn -B verify` có thể chạy các kiểm tra **nếu plugin hoặc bước phân tích đã được cấu hình trong lifecycle**; chỉ chạy lệnh đó không tự động kích hoạt SpotBugs, PMD hay các bộ kiểm tra hợp đồng. Dự án Gradle tương tự: tác vụ `check` chỉ bao gồm các công cụ đã được cấu hình phụ thuộc vào nó. Các phân tích cần máy chủ riêng có thể là một bước CI khác.

Chính sách chất lượng nên ưu tiên **lỗi mới có tác động cao** và những quy tắc nhóm hiểu rõ. Bắt tất cả chỉ số hoặc mọi cảnh báo làm điều kiện chặn ngay từ đầu có thể khiến nhóm tắt công cụ; ngược lại, bỏ qua mọi cảnh báo sẽ làm mất tác dụng của phân tích. Có thể bắt đầu bằng cơ sở hiện trạng (*baseline*) của mã cũ, sau đó yêu cầu phần mã thay đổi không bổ sung lỗi nghiêm trọng.

Các chỉ số nên được diễn giải cùng bối cảnh: số lỗi mới, thời gian xử lý cảnh báo, số cảnh báo được xác nhận là false positive, phạm vi đường mã được phân tích và mức độ tập trung của các vấn đề quan trọng. **Số cảnh báo ít không đồng nghĩa mã an toàn hoặc đúng hoàn toàn.**

## 5. Đọc và xử lý cảnh báo đúng cách

Một cảnh báo hữu ích thường cho biết: quy tắc bị vi phạm, vị trí mã, mức độ tác động, bằng chứng hoặc đường dữ liệu dẫn đến vấn đề và gợi ý sửa. Nếu một công cụ đưa ra đường đi `source -> propagation -> sink`, hãy kiểm tra **toàn bộ chuỗi**, không chỉ dòng cuối cùng.

Quy trình xử lý một cảnh báo:

1. **Xác định điều kiện gây lỗi.** Đầu vào, nhánh điều khiển hoặc trạng thái nào khiến cảnh báo trở thành lỗi thực?
2. **Đối chiếu hợp đồng.** API có cho phép `null`? Ai đóng tài nguyên? Giá trị đã được làm sạch hoặc ràng buộc ở đâu?
3. **Sửa nguyên nhân và xác minh.** Điều chỉnh luồng điều khiển, kiểu, điều kiện bảo vệ hoặc API; thêm test cho trường hợp lỗi khi phù hợp; chạy lại phân tích.
4. **Ghi nhận ngoại lệ có kiểm soát nếu cần.** Nếu công cụ thiếu thông tin nhưng mã an toàn theo một bảo đảm có thể kiểm tra, ghi lý do và giới hạn phạm vi suppress/baseline đến cảnh báo tương ứng.

### False positive và false negative

**False positive** là cảnh báo cho một lỗi không thực sự tồn tại theo điều kiện chạy được bảo đảm. Ví dụ: framework bảo đảm một tham số luôn có giá trị trước khi vào handler, nhưng công cụ không nhận biết cơ chế tiêm phụ thuộc và gắn cờ dereference null. Cần xác thực bảo đảm này bằng tài liệu/cấu hình framework hoặc test phù hợp trước khi suppress. Lựa chọn tốt hơn, nếu khả thi, là cung cấp hợp đồng cho công cụ hiểu.

**False negative** là lỗi tồn tại nhưng không được cảnh báo. Ví dụ: luồng dữ liệu đi qua reflection, native code, thao tác runtime hoặc thư viện mà bộ phân tích không mô hình hóa. Cũng có những công cụ chỉ quét mẫu cú pháp nên không thấy đường truyền dữ liệu phức tạp.

Phân tích tĩnh thường phải cân bằng **độ bao phủ**, **độ chính xác**, **chi phí phân tích** và **thời gian phản hồi**. Vì thế:

- Cảnh báo cần được điều tra, không tự động kết luận chắc chắn có lỗi.
- Không có cảnh báo không phải bằng chứng rằng mã đã được chứng minh đúng.
- Chặn CI nên dựa trên các quy tắc đáng tin và quy trình xử lý ngoại lệ được thống nhất.
- Không nên vô hiệu hóa toàn bộ quy tắc chỉ vì một trường hợp false positive; ưu tiên giới hạn ngoại lệ và giữ nguyên căn cứ.

## 6. Tình huống thực hành: kiểm tra cả lỗi lẫn hợp đồng

Hãy xét API hiển thị nhãn theo khóa:

```java
static String labelOf(Map<String, String> labels, String key) {
    String value = labels.get(key);
    if (value.isEmpty()) {
        return "N/A";
    }
    return value.trim();
}
```

Phương thức này có các giả định ngầm: `labels` phải khác null; `key` hợp lệ; `labels.get(key)` luôn có kết quả khác null. Tuy nhiên, theo hợp đồng `Map.get`, kết quả **có thể là null** khi không tìm thấy khóa (và cũng có thể null với map cho phép lưu giá trị null). Do đó, `value.isEmpty()` có đường đi gây `NullPointerException`. Một bộ phân tích nullability hoặc dataflow thích hợp có thể nêu vấn đề này.

Giả sử yêu cầu nghiệp vụ là “map và key phải khác null; khóa chưa tồn tại hoặc nhãn trống/trắng trả `N/A`”. Có thể viết lại:

```java
static String labelOf(Map<String, String> labels, String key) {
    Objects.requireNonNull(labels, "labels");
    Objects.requireNonNull(key, "key");

    String value = labels.get(key);
    if (value == null || value.isBlank()) {
        return "N/A";
    }
    return value.trim();
}
```

Ở đây, kiểm tra `value == null` đứng trước `value.isBlank()` nên toán tử `||` ngắn mạch bảo đảm nhánh bên phải chỉ chạy khi `value` khác null. Hợp đồng của phương thức cũng rõ ràng hơn: người gọi phải truyền `labels` và `key` khác null, còn phương thức chịu trách nhiệm xử lý khóa thiếu. Ví dụ sử dụng `String.isBlank()` nên áp dụng với Java 11 trở lên.

**Tự kiểm tra hiểu bài:**

1. Nếu `labels` thiếu khóa nhưng không chứa giá trị null, đoạn mã ban đầu có an toàn không? **Không**: `Map.get` vẫn trả null với khóa không tồn tại.
2. Nếu thay `if (value == null || value.isBlank())` bằng `if (value.isBlank() || value == null)`, điều gì xảy ra? **Có thể NPE** vì vế trái được tính trước.
3. Nếu checker không đưa cảnh báo cho đoạn mã ban đầu, có thể khẳng định mã an toàn không? **Không**: còn phụ thuộc khả năng mô hình hóa `Map.get` và cấu hình phân tích.
4. Việc bổ sung `Objects.requireNonNull(key)` có thay thế cho quyết định nghiệp vụ khi khóa thiếu không? **Không**: hai tình huống khác nhau; `key` null là đầu vào không hợp lệ, còn khóa không tồn tại là trường hợp cần xử lý theo đặc tả.

## 7. Nguyên tắc áp dụng vào dự án Java

Khi triển khai phân tích tĩnh cho nhóm phát triển, hãy kiểm tra lần lượt:

- **Mục tiêu rõ ràng:** muốn phát hiện bug, kiểm tra nullability/ownership, theo dõi bảo mật hay chuẩn hóa quy ước mã? Mỗi mục tiêu có thể cần bộ phân tích khác nhau.
- **Hợp đồng đáng tin:** ghi rõ hành vi với đầu vào null, dữ liệu thiếu, ngoại lệ và trách nhiệm đóng tài nguyên; thống nhất annotation và quy tắc giữa các module.
- **Cấu hình nhất quán:** IDE, build và CI dùng quy tắc, mức nghiêm trọng và phạm vi quét được quản lý bằng cấu hình trong repository khi phù hợp.
- **Phản hồi có thể hành động:** cảnh báo quan trọng cần đủ bối cảnh để sửa; quy trình review có cơ chế xác nhận false positive và ngoại lệ có lý do.
- **Xác minh đa lớp:** phối hợp biên dịch, phân tích tĩnh, test, review và kiểm tra bảo mật chuyên sâu. Đặc biệt các thuộc tính nghiệp vụ phức tạp thường không thể suy ra từ mã bằng scanner thông thường.

**Điểm cần nhớ:** phân tích tĩnh biến một phần kiến thức về lỗi và hợp đồng thành phản hồi sớm, có thể lặp lại và tự động hóa. Giá trị thực tế nằm ở chỗ nhóm hiểu mỗi cảnh báo đang dựa trên giả định nào, sửa đúng nguyên nhân, đồng thời dùng quy tắc chất lượng như một phần liên tục của công việc phát triển phần mềm.
