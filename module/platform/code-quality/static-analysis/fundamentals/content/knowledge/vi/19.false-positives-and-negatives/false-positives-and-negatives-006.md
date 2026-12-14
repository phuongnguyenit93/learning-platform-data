# Khác biệt giữa cảnh báo sai và vi phạm thật được dự án chấp thuận

Trong một lần quét phân tích tĩnh Java, hai cảnh báo có thể cùng bị gắn nhãn **“Won't fix”**, cùng không khiến CI thất bại, nhưng có ý nghĩa hoàn toàn khác:

- **Cảnh báo sai (*false positive*):** công cụ khẳng định hoặc nghi ngờ một vi phạm, trong khi bằng chứng cho thấy **vi phạm mà quy tắc muốn phát hiện không tồn tại** trong phạm vi và hợp đồng đã xác định.
- **Vi phạm thật được dự án chấp thuận (*accepted true positive / accepted violation*):** quy tắc đã phát hiện **đúng một vi phạm**; nhóm biết và chủ động **cho phép tồn tại** theo một quyết định được ghi lại. Chấp thuận không biến vi phạm thành an toàn, không làm rule sai và không thay đổi hành vi chương trình.

Bài học thuộc chương **Cảnh báo sai và bỏ sót**, trong module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Chủ đề gắn trực tiếp với phân tích tĩnh mã nguồn/bytecode Java, các luật phát hiện bug và rủi ro bảo mật, cách diễn giải đường luồng điều khiển/luồng dữ liệu, nhận diện false positive, và quản lý kết quả phân tích trong IDE, build, CI.

**Mục tiêu học tập:** bạn sẽ biết đặt đúng câu hỏi trước khi đóng cảnh báo, phân biệt **độ chính xác kỹ thuật của finding** với **quyết định xử lý của dự án**, xác minh ví dụ Java thực, phân loại ngoại lệ, ghi nhận chấp thuận rủi ro có trách nhiệm, và tránh biến chỉ số chất lượng thành đẹp giả bằng cách dán nhãn sai.

## 1. Hai câu hỏi độc lập: “cảnh báo đúng không?” và “chúng ta làm gì?”

Sai lầm phổ biến là dùng một nhãn duy nhất để trả lời đồng thời hai câu hỏi:

1. **Đánh giá tính đúng của phát hiện:** theo ngữ nghĩa Java, hợp đồng API và phạm vi phân tích, vi phạm được rule mô tả **có thật hay không**?
2. **Quyết định xử lý:** nhóm có **sửa ngay**, **lên kế hoạch sửa**, **chấp nhận rủi ro**, **điều chỉnh model**, hay **áp ngoại lệ** không?

Chẳng hạn, nếu phương thức cố tình không đóng một resource dù hợp đồng yêu cầu, một rule phát hiện thiếu đóng có thể **đúng**. Dự án vẫn có thể chấp nhận tồn tại tạm thời vì cần giữ tương thích với bản phát hành; điều đó thay đổi **disposition/quyết định**, không thay đổi **truth/độ đúng** của finding.

Ngược lại, công cụ có thể cảnh báo một `String.length()` là có thể dereference null, nhưng trên mọi đường đi đến lệnh này có một guard đã chứng minh receiver không null. Khi ấy vấn đề nằm ở **giả định hoặc độ chính xác của analyzer**. Không cần “chấp nhận một bug” mà nên làm rõ đây là **false positive tại vị trí ấy** nếu điều kiện đã được kiểm chứng.

| Chiều đánh giá | Câu hỏi | Giá trị ví dụ |
| --- | --- | --- |
| **Technical validity** | Vi phạm theo quy tắc và hợp đồng có tồn tại không? | Confirmed / False positive / Unknown |
| **Actual impact** | Nếu vi phạm có thật, hậu quả gì có thể xảy ra? | NPE, rò rỉ resource, rủi ro SQL, lệch chuẩn tên |
| **Scope** | Kết luận áp dụng ở đâu? | Method, library API, deployment, profile, entrypoint |
| **Disposition** | Tổ chức xử lý thế nào? | Fix now / Fix later / Accept / Model correction / Suppress |
| **Evidence** | Kết luận dựa trên gì? | Trace, contract, CFG, test, proof, artifact/version |
| **Accountability** | Ai chịu trách nhiệm về quyết định? | Reviewer, owner, người phê duyệt, mốc rà soát |

**Cốt lõi:** “False positive” là nhận định về **kết quả của phép phân tích**; “Accepted” là nhận định về **quyết định quản trị/phạm vi rủi ro**.

## 2. Ma trận đơn giản nhưng phải đọc đúng

Giả sử rule muốn tìm **lỗi runtime có thể xảy ra trong phạm vi được định nghĩa**. Ta đặt:

- **Thực tế có lỗi:** tồn tại đường thực thi hợp lệ vi phạm thuộc tính/hợp đồng.
- **Công cụ báo:** analyzer phát ra finding thuộc rule đó.

| Thực tế / Kết quả | **Có finding** | **Không có finding** |
| --- | --- | --- |
| **Có vi phạm thật** | **True positive (TP)**, dù đã sửa, chưa sửa hoặc được chấp thuận | **False negative (FN)** |
| **Không có vi phạm thật** | **False positive (FP)** | **True negative (TN)** |

**Dự án chấp nhận vi phạm thật** vẫn nằm ở ô **TP**. Quyết định “Accepted” không tạo một ô mới trong ma trận đúng/sai của bộ phát hiện. Nó là một **nhãn theo dõi công việc** nằm trên TP.

Ví dụ một rule về **naming convention** phát hiện tên `user_id` không đúng chuẩn `lowerCamelCase` mà nhóm đã công bố. Nếu tên thực sự không khớp quy tắc, **rule đúng theo chính sách**; nhóm có thể cho phép ngoại lệ vì tên trường cần khớp giao thức bên ngoài. Đây là **valid style finding with approved exception**, không phải false positive theo rule style ấy.

**Điều kiện quan trọng:** true/false positive chỉ có nghĩa khi đã xác định **thuộc tính đích**. Một lệnh có nguy cơ NPE khác với một lệnh chắc chắn ném NPE; “khả năng” và “đã xảy ra” là hai mức tuyên bố khác nhau.

## 3. “Cảnh báo” không đồng nghĩa “lỗi đã được chứng minh”

Static analyzer có thể dùng:
- **Mẫu cú pháp/AST:** nhận dạng biểu thức hoặc cấu trúc bất thường.
- **Thông tin kiểu và ký hiệu:** biết Java method/field nào được gọi.
- **CFG và data-flow:** truyền nullness, khoảng giá trị, resource state.
- **Abstract interpretation:** giữ các khả năng bằng miền trừu tượng, thường là **over-approximation**.
- **Symbolic execution:** dùng path constraints tìm input ứng viên.
- **Taint analysis:** truy dữ liệu từ source đến sink.

Nếu công cụ báo **possible NPE**, một trạng thái `MAYBE_NULL` có thể chỉ nói rằng analyzer **chưa loại trừ được** null; chưa có nghĩa đã tìm được input làm NPE xảy ra. Do đó trước khi kết luận TP hay FP, hãy đọc **mức khẳng định của rule**.

| Thông điệp | Có thể khẳng định gì? | Chưa thể khẳng định gì? |
| --- | --- | --- |
| “`==` dùng trên hai biểu thức `String`” | Có phép so sánh reference, nếu type resolution đúng | Lập trình viên chắc chắn muốn so nội dung |
| “Receiver may be null” | Mô hình cho phép trạng thái null tại điểm dùng | Có input thực sự làm NPE ở điểm đó |
| “Source could reach SQL sink” | Có đường source–sink trong mô hình | Đường khả thi và cấu trúc SQL bị tiêm trong runtime |
| “Resource may not be closed” | Có đường hoặc trạng thái ownership không được chứng minh đã đóng | Callee thực sự sở hữu resource và bắt buộc đóng tại đây |
| “Method length > threshold” | Phép đo vượt ngưỡng nếu tool tính đúng | Method đang có bug hoặc bắt buộc phải refactor |

Một finding có thể **chính xác về cấu trúc** nhưng **không chứng minh được kết luận mạnh hơn** mà người đọc tự gán vào nó. Đừng gọi rule false positive chỉ vì báo một **pattern đáng nghi** mà không cam kết đó là bug chắc chắn; phải đọc đúng **contract của chính rule**.

## 4. Ví dụ A — False positive về NPE sau guard

Xét phương thức Java:

```java
import java.util.Objects;

final class Names {
    static int lengthOrFail(String name) {
        Objects.requireNonNull(name, "name");
        return name.length();
    }
}
```

Ngữ nghĩa quan trọng:

1. `Objects.requireNonNull(name)` **ném `NullPointerException`** khi `name == null`.
2. Nếu phương thức này **trả về bình thường**, `name != null`.
3. Không có phép gán lại `name` giữa guard và `name.length()`.
4. Vì vậy lệnh `name.length()` **không thể ném NPE do receiver null** trên đường thực thi tới chính lệnh ấy.

Giả sử analyzer không mô hình hóa hậu điều kiện của `requireNonNull` và vẫn báo:

```text
Possible null dereference at name.length()
```

Khi điều kiện mô tả ở trên được chứng minh đúng, đây là một **false positive ở vị trí `length()`**. Cách xử lý đúng là ưu tiên **sửa library summary/nullness model**, hoặc dùng suppression hẹp có chứng cứ nếu công cụ không hỗ trợ.

**Không được nói:** “Phương thức này không bao giờ ném NPE.” Nếu caller truyền `null`, NPE xảy ra **ở guard**, theo ý đồ fail-fast. Cảnh báo về **NPE toàn phương thức** có thể là đúng, trong khi cảnh báo cụ thể tại `length()` là sai.

### Mô hình tóm tắt cần chính xác

```text
Objects.requireNonNull(x):
  if x == null:
      throw NullPointerException
  otherwise:
      return x; x is non-null on normal continuation
```

Một summary chỉ ghi “phương thức luôn trả non-null và không có exception” sẽ **quá mạnh**, có thể che nhánh exception thật. Sửa false positive không được tạo **false negative**.

## 5. Ví dụ B — Vi phạm NPE thật nhưng dự án cho phép tồn tại

Xét một công cụ nội bộ giả định:

```java
final class DiagnosticFormatter {
    static int width(String label) {
        return label.length();
    }
}
```

Giả định hợp đồng đã được xác nhận của module này là: `label == null` **được phép** và ứng dụng phải trả độ rộng bằng 0. Nhưng thực tế:

```java
DiagnosticFormatter.width(null);
// Ném NullPointerException.
```

Đây là một **vi phạm hợp đồng có thể tái hiện**. Nếu nhóm quyết định giữ mã trong một bản phát hành ngắn hạn do ràng buộc tương thích, với biện pháp caller guard và kế hoạch sửa sau, finding vẫn là **true positive được chấp thuận tạm thời**.

Một disposition có thể là:

```text
Technical status: TRUE_POSITIVE / CONFIRMED
Disposition: ACCEPTED_TEMPORARILY
Reason: legacy diagnostic path; callers currently guard input
Known violation: direct call with null throws NPE contrary to API contract
Compensating control: validated callers in this deployment
Owner: diagnostics-team
Review trigger: next compatibility release or any new public caller
Expiry: explicitly recorded project date
```

Các trường là **mẫu minh họa**, không phải xác nhận một dự án thực. Việc “caller hiện tại có guard” **không chứng minh** helper an toàn nếu nó được xuất ra làm API công khai, bị gọi bằng reflection, hoặc được tái sử dụng ở môi trường khác.

### Vì sao không thể đổi thành false positive?

- **Đầu vào chứng minh:** `null`.
- **Hành vi thực:** NPE.
- **Hợp đồng mong muốn:** trả 0.
- **Chênh lệch:** rõ ràng, dù chưa có khách hàng nào gặp lỗi.
- **Quyết định của nhóm:** không sửa ngay; quyết định không thay đổi bất kỳ bốn dòng chứng cứ nào ở trên.

Nếu dashboard gắn nhãn false positive để loại finding ra khỏi backlog, lịch sử sẽ nói sai rằng **analyzer nhầm**. Người bảo trì tiếp theo có thể tin code an toàn và bỏ qua test biên.

## 6. Hai ví dụ có cùng nhãn “Suppressed” nhưng khác bản chất

So sánh trực tiếp:

| | **False positive** | **True positive được chấp thuận** |
| --- | --- | --- |
| Code minh họa | `requireNonNull(x); x.length();` | `x.length();` dù contract cho phép `null` |
| Lời cảnh báo | “May NPE tại `length()`” | “May NPE tại `length()`” |
| Bằng chứng | Guard chặn null trước điểm dùng | Input `null` gây NPE trái contract |
| Chất lượng phát hiện | Analyzer quá thô hoặc thiếu summary | Analyzer chỉ đúng nguy cơ; có thể xác minh |
| Vi phạm còn trong runtime? | Không, **tại điểm bị báo** trong phạm vi đã chứng minh | Có, trên input vi phạm contract |
| Lý do không sửa code | Code đã đáp ứng contract ở điểm ấy | Quyết định ưu tiên/chấp nhận rủi ro |
| Nhãn kỹ thuật thích hợp | `FALSE_POSITIVE` | `TRUE_POSITIVE` |
| Nhãn quản trị có thể thêm | `MODEL_LIMITATION` / `WAIVED_FP` | `ACCEPTED_RISK` / `KNOWN_DEVIATION` |
| Điều phải rà soát | Model, caller, version, guard | Risk owner, expiry, thay đổi input/caller và biện pháp bù |

**Suppression** là thao tác làm ẩn/giảm báo cáo; nó không cho biết cột nào trong bảng là đúng. Cần lưu **cả verdict lẫn disposition** dù giao diện công cụ chỉ hỗ trợ một trường trạng thái.

## 7. Ví dụ SQL: cảnh báo thừa và rủi ro thật được tạm chấp nhận

### 7.1. SQL cố định bị báo vì rule quá rộng

```java
static long countUsers(Connection connection) throws SQLException {
    String sql = "SELECT COUNT(*) FROM users";

    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        rows.next();
        return rows.getLong(1);
    }
}
```

Đây là ví dụ JDBC cần import `java.sql.*`. `sql` là literal cố định, không mang dữ liệu không tin cậy. Giả sử các đường được phân tích không có phép gán/alias khác ảnh hưởng `sql`, thì **không có đường SQL injection qua đối số của `executeQuery`** tại vị trí này.

Nếu rule khẳng định có SQL injection **chỉ vì dùng `Statement.executeQuery(String)`**, đây có thể là **false positive về lỗ hổng tiêm SQL**. Nhưng nếu rule chỉ khuyên “Tránh API nhận SQL dạng chuỗi” như một **quy ước phòng ngừa**, phát hiện có thể **đúng theo chính sách**. Phải xác định rule kiểm tra **vulnerability** hay **API usage convention** trước khi phân loại.

Không cần sửa một câu truy vấn hằng thành `PreparedStatement` chỉ để đánh lừa một model không phân biệt dữ liệu không tin cậy; tuy nhiên việc dùng API đồng nhất trong codebase có thể là chính sách riêng.

### 7.2. Ghép request input vào SQL là nguy cơ thật

```java
static void findUser(
        HttpServletRequest request,
        Connection connection) throws SQLException {
    String name = request.getParameter("name");
    String sql = "SELECT id FROM users WHERE name = '" + name + "'";

    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        // Đọc kết quả...
    }
}
```

Ở đây nguồn dữ liệu HTTP có thể do người dùng điều khiển và được **ghép trực tiếp** vào cấu trúc SQL. Trong phạm vi route này có thể được gọi và input được truyền tới sink, đó là **mẫu nguy cơ SQL injection có cơ sở**; sự tồn tại của authentication không tự làm input an toàn.

Giải pháp gốc đối với **tham số giá trị** là parameterization:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, name);
    try (ResultSet rows = statement.executeQuery()) {
        // Đọc kết quả...
    }
}
```

Nếu vì ràng buộc triển khai dự án **chưa thể sửa ngay** và có quyết định risk acceptance đúng thẩm quyền, finding **vẫn là một nguy cơ thật**. Nó phải có owner, thời hạn ngắn phù hợp, kế hoạch sửa và biện pháp giảm thiểu được **kiểm chứng**; không nên gắn nhãn false positive hoặc coi việc đăng nhập là lời giải mặc định cho SQL injection.

**Phân biệt mức chứng cứ:** đoạn mã minh họa cho thấy đường nối input vào SQL. Để kết luận mức độ khai thác **ở một bản deploy cụ thể**, cần xác nhận route, quyền, giá trị có thể đến `name`, cấu hình DB và khả năng chạy. Không nên hạ cảnh báo chỉ vì chưa tìm được payload; cũng không nên nói đã có vụ khai thác khi mới có static trace.

## 8. Ví dụ resource: phân biệt ownership transfer và thiếu đóng thật

Một analyzer báo “resource not closed” khi thấy phương thức tạo `InputStream` mà không đóng.

Trường hợp **chuyển quyền sở hữu hợp lệ**:

```java
static InputStream openForCaller(Path file) throws IOException {
    return Files.newInputStream(file);
}
```

Nếu hợp đồng của API là “caller sở hữu và phải đóng stream được trả về”, thì việc **không đóng trước khi return** là đúng. Một rule mặc định mọi phương thức mở resource phải tự đóng có thể cho **false positive** ở method này. Việc sửa bằng `try-with-resources` **ngay bên trong method** sẽ đóng stream trước khi caller đọc, phá hợp đồng.

Trường hợp **vi phạm ownership thật**:

```java
static String readFirstLine(Path file) throws IOException {
    BufferedReader reader = Files.newBufferedReader(file);
    return reader.readLine();
}
```

Nếu method sở hữu reader và không chuyển quyền đóng cho caller, nó có đường hoàn tất mà **không đóng resource**, và cả đường exception cũng không bảo đảm đóng. Đây là một vi phạm hợp đồng quản lý resource cần sửa, ví dụ:

```java
static String readFirstLine(Path file) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(file)) {
        return reader.readLine();
    }
}
```

Một team có thể chấp nhận tạm thời kỹ thuật cũ trong một tool dùng một lần, nhưng **“tiến trình sắp thoát” không đồng nghĩa resource đã được đóng đúng theo contract**. Việc hệ điều hành thu hồi handle khi process kết thúc không phủ nhận sự vi phạm quy tắc đóng resource trước khi kết thúc process.

| | **Ownership transfer** | **Không đóng resource mình sở hữu** |
| --- | --- | --- |
| Ai phải đóng? | Caller theo hợp đồng | Method đang nắm ownership |
| Không đóng trong callee | Có thể hoàn toàn đúng | Thường vi phạm |
| Cảnh báo của rule thiếu ownership model | Có thể false positive | Có thể true positive |
| Nếu chưa sửa ngay | Bổ sung summary/contract hoặc waiver FP hẹp | Chấp nhận rủi ro có hạn, không đổi thành FP |

Để kết luận, phải xem **contract ownership** chứ không chỉ đếm lệnh `close()` trong cùng method.

## 9. Vi phạm quy ước thật được phép ngoại lệ không phải false positive

Xét policy đặt tên:

```text
POLICY:
  Java instance fields must follow lowerCamelCase.
```

Một trường được đặt tên `external_customer_id`:

```java
final class LegacyRecord {
    String external_customer_id;
}
```

Rule naming phát hiện trường này là **đúng theo policy**. Nhưng dự án có thể giữ nguyên vì một hệ thống bên ngoài hoặc bộ ánh xạ cũ phụ thuộc vào tên; điều kiện này cần được kiểm tra chứ không thể mặc định.

Khi được phê duyệt:
- **Kết quả kỹ thuật:** valid convention violation.
- **Disposition:** approved exception due to compatibility.
- **Bằng chứng:** contract ánh xạ/serialization, test tương thích, phiên bản consumer.
- **Phạm vi:** đúng field hoặc lớp, không tắt naming rule toàn project.
- **Review trigger:** thay serializer, schema, giao thức hoặc nâng cấp hệ thống tích hợp.

Không nên tự đổi nhãn thành false positive để tránh hiển thị trong báo cáo. Nếu policy đã **định nghĩa ngoại lệ tường minh** cho các field có annotation mapping, thì cần xem chính logic rule: khi rule không áp điều kiện ngoại lệ đó, finding có thể là **false positive so với chính policy hoàn chỉnh**. Vậy muốn phân loại đúng, hãy đọc **toàn bộ quy tắc, gồm cả ngoại lệ**.

### Metric cũng cần được đọc tương tự

Giả sử method có độ phức tạp chu trình bằng 18 theo định nghĩa analyzer, còn ngưỡng nhóm chọn là 15. Nếu phép đo chính xác, “vượt ngưỡng” là **finding đúng theo policy**, ngay cả khi nhóm chủ động giữ method do các nhánh là bảng xử lý giao thức rõ ràng và được test đầy đủ.

Dự án có thể **chấp nhận vượt ngưỡng** như ngoại lệ thiết kế. Không thể kết luận metric “sai” chỉ vì refactor không mang lại lợi ích. Tuy nhiên, phải bảo đảm công thức/phiên bản tool đã được xác định; hai engine tính complexity khác nhau **chưa tự chứng minh** một engine có bug.

## 10. Khi nào “out of scope” khác “false positive”?

Giả sử có một method khả năng gây NPE thật, nhưng không nằm trên đường chạy của **bản deploy A**. Nhóm đang đánh giá đúng bản deploy A, không phải toàn bộ thư viện.

- Nếu finding khẳng định **lỗi reachable từ các root của deploy A**, và có bằng chứng đầy đủ rằng method không thể được gọi từ root ấy, nó có thể là **false positive theo phạm vi A**, hoặc được gắn nhãn `OUT_OF_SCOPE` nếu hệ quản trị phân biệt.
- Nếu finding chỉ khẳng định **method có đường local dereference null khi nhận input tùy ý**, đó vẫn có thể là **true positive về method-local contract**, dù deploy A không gọi nó.
- Nếu method là **public library API** có client ngoài repository, kết luận “không có caller nội bộ” không chứng minh nó không thể chạy.

Vì vậy, tình trạng **không thuộc phạm vi triển khai đang đánh giá** không phải cái cớ chung để xóa một violation thật.

### Một ví dụ minh họa

```java
public final class LegacyHelper {
    public static int length(String text) {
        return text.length();
    }
}

final class App {
    static int safe(String text) {
        if (text == null) {
            return 0;
        }
        return LegacyHelper.length(text);
    }
}
```

Nếu chỉ phân tích `App.safe` như entrypoint của một ứng dụng closed-world, mọi lời gọi từ đây đến `length` đều truyền non-null. Nhưng `LegacyHelper.length(null)` vẫn gây NPE nếu client bên ngoài gọi trực tiếp. Nhãn đúng phụ thuộc **phạm vi bảo đảm**: ứng dụng đóng, API thư viện hay method độc lập.

**Bất biến cần giữ trong báo cáo:** không chuyển lời kết luận “không reachable trong model hiện tại” thành “không có bug trong mọi môi trường”.

## 11. Phân biệt accepted violation, risk acceptance và “won't fix”

Các nhãn theo dõi dễ gây nhầm:

| Nhãn vận hành | Có thể có nghĩa | Điều không được suy ra |
| --- | --- | --- |
| **Accepted violation** | Nhóm biết rule vi phạm và quyết định giữ | Không có rủi ro, rule sai |
| **Risk accepted** | Rủi ro có thật được chấp nhận theo thẩm quyền | Đã sửa bug, an toàn vô điều kiện |
| **Won't fix** | Không có kế hoạch sửa theo quy trình hiện tại | Đây chắc chắn là FP |
| **False positive** | Vi phạm mà rule nêu không xảy ra trong phạm vi chứng minh | Mọi rule của tool đều kém chính xác |
| **Out of scope** | Finding nằm ngoài phạm vi scan/đánh giá đã nêu | Mã này không thể có lỗi |
| **Not applicable** | Quy tắc không áp dụng cho trường hợp này theo định nghĩa policy | Có lỗi nhưng tạm chấp nhận |
| **Suppressed** | Hiện không báo trong công cụ do cơ chế lọc | Vi phạm biến mất |
| **Resolved / fixed** | Thay đổi đã loại vấn đề mục tiêu và được xác minh | Mọi rủi ro liên quan đã hết |

Một số công cụ chỉ cung cấp `FIXED`, `FALSE_POSITIVE`, `WONT_FIX`. Nếu thiếu trạng thái `ACCEPTED_TRUE_POSITIVE`, hãy ghi **verdict độc lập** trong issue tracker hoặc metadata quản lý ngoại lệ; đừng dùng sai `FALSE_POSITIVE` chỉ vì giao diện không có nhãn tiện lợi.

### “Won't fix” vì không đáng sửa có phải accepted risk?

Không phải lúc nào. Một rule style cảnh báo tên biến có thể là **vi phạm thật nhưng tác động thấp**, được chấp nhận theo ngoại lệ quy ước. Một security finding đã xác nhận là **risk acceptance** đòi hỏi thủ tục, người phê duyệt và trách nhiệm phù hợp. Không nên đặt chúng cùng một cấp phê duyệt hay cùng thời hạn rà soát.

## 12. Evidence: muốn gọi false positive cần chứng minh điều gì?

Một tuyên bố FP có căn cứ thường có cấu trúc:

1. **Rule claim:** cảnh báo mô tả thuộc tính nào bị vi phạm, tại vị trí nào?
2. **Scope:** kết luận áp dụng cho build, entrypoint, thread, framework config, Java version nào?
3. **Premises:** invariant, precondition, contract thư viện và mô hình alias nào được dùng?
4. **Reasoning:** trên mọi đường đi được phép tới vị trí, tại sao sự kiện vi phạm không thể xảy ra?
5. **Cross-check:** test, trace, log, model assertion hoặc review độc lập hỗ trợ gì?
6. **Limitations:** reflection, callback, concurrency, dependency và input nào chưa được bao phủ?

Ví dụ với `Objects.requireNonNull`:

```text
Rule: possible-null-dereference
Location: Names.lengthOrFail, expression name.length()
Scope: Java code shown, normal control flow from method entry
Proof: requireNonNull(name) either throws or returns with name != null
Alias/reassignment: no reassignment of local name before dereference
Conclusion: FP at name.length(), not a claim that method cannot throw NPE
Review trigger: code changes between guard and dereference
```

Nếu chỉ ghi “mọi test pass”, **chưa đủ**. Test chỉ chạy các input cụ thể, không chứng minh mọi đường chưa được test đều an toàn. Tương tự, “không có lỗi trên production trong sáu tháng” không chứng minh lỗi không thể xuất hiện.

### Bằng chứng mạnh và yếu

| Bằng chứng | Giá trị | Giới hạn |
| --- | --- | --- |
| **Lập luận từ Java semantics/guard** | Có thể loại trừ cả một tập trạng thái | Phải xét mọi đường, side effect và assumptions |
| **Proved invariant với model phù hợp** | Chứng minh thuộc tính trong phạm vi | Sai model/thiếu entrypoint có thể phá kết luận |
| **Concrete reproduction của bug** | Xác nhận một hành vi thực xảy ra | Cần đối chiếu hợp đồng để gọi là defect |
| **Unit/integration test pass** | Bảo vệ một số trường hợp đã chạy | Không bảo đảm mọi input hoặc mọi interleaving |
| **Không có exception trong log** | Quan sát workload hiện tại | Không chứng minh không có đường lỗi |
| **“Đây là code legacy”** | Bối cảnh lịch sử | Không chứng minh finding sai hay rủi ro chấp nhận được |
| **Chỉ số cảnh báo đã giảm** | Tín hiệu workflow | Có thể do tắt rule, thiếu artifact hoặc suppression |

Đặc biệt khi lỗi phụ thuộc race/concurrency, việc tái hiện khó là bình thường. Không được dùng “chưa tái hiện” làm bằng chứng FP.

## 13. Evidence: muốn chấp nhận vi phạm thật cần ghi điều gì?

Đối với accepted true positive, câu hỏi không còn “công cụ đúng không?” mà là **“vì sao dự án quyết định chịu rủi ro hoặc giữ ngoại lệ, và trong giới hạn nào?”**

Một quyết định nên có:

| Trường | Nội dung cần thể hiện |
| --- | --- |
| **Technical verdict** | `CONFIRMED_TRUE_POSITIVE`; mô tả vi phạm |
| **Contract/policy breached** | Điều kiện nghiệp vụ, an toàn, bảo mật hoặc quy ước cụ thể |
| **Impact & likelihood** | Hậu quả, điều kiện kích hoạt, khả năng tiếp xúc thực |
| **Rationale** | Lý do sửa ngay chưa khả thi/không phù hợp |
| **Compensating controls** | Guard ở biên, giới hạn truy cập, monitoring, test hoặc quy trình thủ công đã kiểm chứng |
| **Owner & approver** | Chủ sở hữu mã và người có thẩm quyền phê duyệt phù hợp mức rủi ro |
| **Scope** | File, symbol, đường gọi, bản deploy, version hoặc rule liên quan |
| **Expiry/review** | Mốc thời gian và sự kiện kích hoạt rà soát lại |
| **Remediation plan** | Thay đổi dự kiến hoặc điều kiện kết thúc ngoại lệ |
| **Evidence links** | Reproducer, review, contract, ticket và trạng thái follow-up |

Đừng viết “approved by team” mà không xác định **đúng chủ thể chịu trách nhiệm**; đối với rủi ro an ninh hoặc pháp lý có thể cần bộ phận chức năng phụ trách phê duyệt theo chính sách tổ chức.

### Chấp nhận không phải “bảo đảm sẽ không xảy ra”

Một risk acceptance chuẩn thể hiện sự bất định: “Có đường lỗi thật trong điều kiện X; tác động Y; dự án chấp nhận đến mốc Z với biện pháp bù C.” Nó **không** tuyên bố “không còn lỗi vì đã chấp nhận”.

Việc chấp thuận chỉ có giá trị trong **phạm vi đã được duyệt**. Nếu một method được tái sử dụng làm public API hoặc exposed ra HTTP mới, quyết định cũ phải được xem lại.

## 14. Vì sao cách gắn nhãn ảnh hưởng số liệu chất lượng?

Giả sử trong một vòng triage có 20 finding:

- 10 finding là vi phạm thật và sẽ sửa.
- 4 finding là vi phạm thật **được chấp thuận có ghi nhận**.
- 3 finding có bằng chứng là false positive.
- 3 finding còn unknown.

Trong 17 finding đã xác minh (không tính unknown), số TP là `10 + 4 = 14`, FP là `3`. Một phép tính **precision trên phần đã xác minh** là:

\[
Precision_{\text{verified}} = \frac{TP}{TP+FP} = \frac{14}{14+3} \approx 82{,}35\%
\]

Không được đổi 4 finding được chấp thuận thành FP chỉ vì không cần sửa, vì khi đó số đo sẽ thành `10/(10+7)≈58,82%` — **không phản ánh độ chính xác thực** của analyzer. Cũng không nên tự cộng 3 finding unknown vào TP hay FP.

**Lưu ý về mẫu đánh giá:** đây là precision **trên 17 finding đã triage**, không phải ước lượng không chệch cho mọi finding nếu cách chọn mẫu ưu tiên một nhóm dễ xác nhận. Để đo khả năng phát hiện lỗi bị bỏ sót (*recall*), còn cần **những vi phạm thật mà công cụ không báo**, rất khó thu thập nếu không có ground truth/bộ benchmark độc lập.

### Việc “accepted” có làm giảm số bug tồn đọng không?

Có thể tùy dashboard: số ticket mở để sửa giảm, nhưng **số vi phạm thật vẫn còn**. Vì vậy nên tách các chỉ số:
- **Confirmed violations detected** (số vi phạm thật đã phát hiện).
- **Confirmed violations open/unfixed** (số vi phạm thật chưa sửa).
- **Accepted active exceptions** (số vi phạm thật có quyết định chấp thuận còn hiệu lực).
- **False positives validated** (số phát hiện sai đã có chứng cứ).
- **Unknown findings pending review** (chưa phân loại).
- **Suppression coverage** (phạm vi rule bị ẩn và ảnh hưởng đến khả năng phát hiện).

Nếu bảng báo cáo chỉ hiển thị “0 issues” vì tất cả đã accepted/suppressed, nó cần một mục khác hiển thị **known accepted risks** để người ra quyết định không hiểu sai.

## 15. Quy trình triage hai trục

Một quy trình có thể lặp lại gồm **hai pha tách biệt**.

### Pha A — Xác định phát hiện đúng hay sai

1. Đọc rule ID, thông điệp, source/sink và mức kết luận.
2. Xác định thuộc tính/hợp đồng và phạm vi áp dụng.
3. Dựng lại đường đi: CFG, guard, def–use, field/alias, call graph, exception, input.
4. Kiểm tra Java semantics, hợp đồng thư viện, annotation và runtime/framework.
5. Dùng unit/integration test hoặc proof hợp lý để xác minh; ghi lại giới hạn.
6. Gán verdict `TRUE_POSITIVE`, `FALSE_POSITIVE`, hoặc `UNKNOWN`. Với convention/metric, thêm loại thuộc tính để tránh gọi mọi thứ là bug runtime.

### Pha B — Quyết định việc xử lý

7. Nếu TP: đánh giá tác động, trách nhiệm và các lựa chọn fix; lựa chọn `FIX_NOW`, `FIX_PLANNED`, `ACCEPTED` hoặc `RISK_REVIEW`.
8. Nếu FP: ưu tiên cải thiện model/rule; nếu không thể thì dùng waiver hẹp có bằng chứng, và giữ ca test để phát hiện lỗi model tái diễn.
9. Nếu UNKNOWN: giữ trạng thái chờ điều tra; không đổi thành FP chỉ vì hết thời gian.
10. Với mọi nhánh: lưu **owner, điều kiện rà soát, version và tác động CI**; sau sửa/model/suppression phải xác minh rule vẫn phát hiện lỗi tương tự nơi khác.

```mermaid
flowchart TD
    A["Finding từ analyzer"] --> B["Đọc claim và phạm vi"]
    B --> C{"Có đủ bằng chứng?"}
    C -->|Chưa| D["UNKNOWN: tiếp tục điều tra"]
    C -->|Có| E{"Vi phạm tồn tại?"}
    E -->|Không| F["FALSE POSITIVE"]
    E -->|Có| G["TRUE POSITIVE"]
    F --> H["Sửa model / waiver FP hẹp"]
    G --> I{"Được sửa ngay?"}
    I -->|Có| J["Fix + regression test"]
    I -->|Chưa| K["Risk review / approved exception"]
    K --> L["Owner + scope + expiry + controls"]
    H --> M["Chạy lại scan, kiểm tra coverage"]
    J --> M
    L --> M
```

Sơ đồ chỉ thể hiện **đường quyết định**, không thay thế đánh giá bảo mật hoặc quy trình phê duyệt của tổ chức.

## 16. Bẫy “đã có biện pháp bù nên không còn lỗi”

Một dự án có thể bảo vệ một API không an toàn bằng guard ở một tầng khác:

```java
final class Lookup {
    static int length(String text) {
        return text.length();
    }
}

final class Handler {
    static int handle(String text) {
        if (text == null) {
            return 0;
        }
        return Lookup.length(text);
    }
}
```

Nếu `Handler.handle` là **caller duy nhất trong bản deploy đóng** và không có reflection/callback khác, đường từ root này tới `Lookup.length` nhận non-null. Một cảnh báo khẳng định “NPE từ Handler.handle” có thể sai **theo phạm vi đó**.

Nhưng nếu hợp đồng public của `Lookup.length` cho phép null, lỗi method-local vẫn có thật. Nhóm có thể chọn **biện pháp bù caller guard** trong một bản deploy và **chấp nhận rủi ro sử dụng lại**. Việc gắn verdict phải cụ thể:

```text
Application-level reachability:
  No NPE from the proved Handler.handle path.

Library-level contract:
  Lookup.length(null) still throws contrary to assumed nullable contract.

Disposition:
  Scoped accepted violation for public API, or fix API contract/implementation.
```

Kết luận “caller này an toàn” không làm biến mất các trường hợp caller khác. **Đừng dùng một guard cục bộ như chứng minh toàn cục**.

## 17. Chấp nhận vi phạm với giới hạn rõ: cách ra quyết định

Một nhóm thường xem xét ba loại chi phí:

1. **Chi phí và rủi ro sửa ngay:** sửa có phá tương thích, cần migrate dữ liệu hoặc ảnh hưởng đến lịch phát hành không?
2. **Chi phí giữ vi phạm:** khả năng lỗi xảy ra, dữ liệu bị ảnh hưởng, quy mô triển khai, chi phí xử lý sự cố.
3. **Độ hiệu quả của biện pháp bù:** guard, isolation, access control, monitoring hoặc giới hạn input có **thực sự loại/giảm đường rủi ro** không?

Ví dụ một endpoint cũ có thể bị division by zero nếu `count == 0` nhưng hệ thống API gateway hiện đang chặn 0. Nếu gateway rule được kiểm tra và không thể bị bypass trong deploy hiện tại, một quyết định chấp nhận tạm thời có thể có cơ sở về **risk reduction**. Nhưng bản thân method vẫn **không an toàn** nếu caller nội bộ khác có thể gọi nó; sự phụ thuộc vào gateway cũng cần được giám sát và đưa thành precondition rõ ràng.

**Hành vi an toàn hơn vẫn là sửa root cause** khi thích hợp:

```java
static int unitCost(int total, int count) {
    if (count == 0) {
        throw new IllegalArgumentException("count must be nonzero");
    }
    return total / count;
}
```

Điều kiện trước nên khớp hợp đồng; nếu yêu cầu count phải **dương**, guard phải là `count <= 0`. Chỉ chặn zero không bảo đảm mọi giới hạn nghiệp vụ khác.

### Khi nào không nên tự quyết định chấp nhận?

Đối với các finding có rủi ro cao như injection, truy cập trái phép, rò rỉ dữ liệu nhạy cảm, lỗi concurrency ảnh hưởng tính toàn vẹn, **người sửa code không nên tự một mình đóng finding bằng nhãn FP hoặc accepted** khi chưa có đủ thẩm quyền và chứng cứ. Chấp thuận phải tuân theo quy trình rủi ro/bảo mật của tổ chức và các nghĩa vụ hiện hành.

## 18. Cách viết một ngoại lệ không che lỗi tương lai

Một suppression có thể được đặt trong source, cấu hình rule hoặc hệ thống quản lý findings. Dù công cụ hỗ trợ cách nào, một ngoại lệ **đáng tin** cần giới hạn:

- **Một rule chính xác**, không tắt toàn bộ category nếu chỉ một finding.
- **Một symbol/file/vị trí**, không áp toàn project nếu không cần.
- **Một phạm vi bản build/deploy**, nếu biện pháp bù phụ thuộc môi trường.
- **Một lý do kỹ thuật cụ thể**: FP có proof hoặc TP được risk owner chấp nhận.
- **Ngày hoặc sự kiện rà soát lại**: thay dependency, framework, caller, contract hoặc bản phát hành.
- **Kiểm tra hồi quy**: rule vẫn cảnh báo ví dụ cùng loại trong code khác.

Ví dụ một **hồ sơ waiver khái niệm**:

```yaml
finding: "EXAMPLE-NPE-42"
rule: "possible-null-dereference"
verdict: "TRUE_POSITIVE"
disposition: "ACCEPTED_TEMPORARILY"
scope: "LegacyFormatter.width(String)"
reason: "Compatibility dependency; scheduled migration"
evidence: "Reproducer: width(null) throws, contract requires 0"
owner: "diagnostics-team"
approver: "responsible-risk-owner"
review_trigger: "API migration or new caller"
expires_on: "<project-approved-date>"
compensating_control: "All known deployed callers validate non-null"
```

Đây chỉ là **ví dụ định dạng metadata**; nó không phải file cấu hình của một analyzer cụ thể, không chứa thông tin thực của dự án và **không tự có hiệu lực** khi đưa vào CI.

### “Bỏ qua trong build” khác “xóa khỏi mọi báo cáo”

Một CI gate có thể cho phép một finding TP đã được phê duyệt **không làm build fail**, nhưng vẫn **hiển thị trong sổ rủi ro**. Đây thường minh bạch hơn việc xóa hoàn toàn dòng báo cáo.

Nếu CI chỉ cho phép suppression và không có nơi ghi risk acceptance, cần lưu liên kết tới ticket/waiver có thẩm quyền để một dòng bị ẩn **không trở thành rủi ro vô hình**.

## 19. False positive nên dẫn tới điều chỉnh mô hình khi có thể

Một FP lặp lại có thể chỉ ra giới hạn có tính hệ thống của engine. Ví dụ nhiều dòng `x.length()` sau `Objects.requireNonNull(x)` đều bị báo vì model không biết hậu điều kiện của method.

Thay vì suppress từng vị trí:

1. Xác định đúng version/signature của `Objects.requireNonNull`.
2. Thêm hoặc kích hoạt **library summary** đã được kiểm chứng, nếu tool hỗ trợ.
3. Chạy ca **an toàn**: có guard, dereference ở đường normal continuation không được báo sai.
4. Chạy ca **nguy hiểm**: dereference trước guard vẫn phải báo.
5. Kiểm tra nhánh exception vẫn có thể xảy ra khi input null.
6. So sánh số finding và coverage với cấu hình cũ.

Một model được sửa để luôn coi mọi `String` khác null sẽ làm nhiều cảnh báo biến mất, nhưng tạo nguy cơ **false negative**, không phải cải thiện thực sự.

### Khi không thể sửa model

Nếu engine không hỗ trợ custom summary, một FP đã chứng minh có thể nhận waiver hẹp. Điều này khác accepted TP ở trường `verdict`:

```text
verdict = FALSE_POSITIVE
reason = guard proves receiver non-null at the reported dereference
disposition = SUPPRESSED_LOCALLY
review_trigger = analyzer version or guard change
```

Chấp nhận một **ngoại lệ báo cáo cho false positive** không phải chấp nhận một **vi phạm thật**. Cả hai có thể cùng dùng suppression, nhưng hồ sơ không được trộn.

## 20. Quy tắc naming, code smell và phép đo: trường hợp đặc biệt

Không phải finding nào cũng đại diện một lỗi runtime. Với một rule như `MethodLength > 80`:

- Nếu method dài 100 dòng theo đúng công thức, phép đo đúng.
- Nếu dự án cho phép một ngoại lệ cho parser sinh tự động, đây là **accepted policy violation**.
- Nếu rule tính nhầm do tính cả comment trong khi policy đã quy định bỏ comment, đó có thể là **false positive so với rule được công bố**.
- Nếu policy hiện tại không còn yêu cầu ngưỡng 80, phát hiện có thể **không áp dụng**; cần cập nhật policy/rule thay vì ép mọi kết quả là accepted TP.

Với code smell như “God Class”, tính đúng của phát hiện có thể mang tính **heuristic/ngữ cảnh** hơn rule định lượng. Không nên gán “false positive” hay “confirmed bug” chỉ dựa trên việc người review thích thiết kế hiện tại hay không; cần tiêu chí: trách nhiệm lớp, coupling, cohesion, tốc độ thay đổi, testability.

**Mục tiêu của bài này** không phải buộc mọi cảnh báo vào một binary truth đơn giản, mà là dạy bạn **xác định chính xác claim của rule** trước khi đánh giá và không để **disposition** thay thế **evidence**.

## 21. Tác động lên chất lượng CI khi dùng sai nhãn

Giả sử pipeline có một cảnh báo bảo mật thật đã được chấp thuận tạm thời. Hai cách cấu hình:

**Sai về minh bạch:**

```text
Rule: SQL injection
Status: False positive
Build: PASS
Report: No security issue
```

Nếu đường injection vẫn có, báo cáo trên **khai sai technical verdict** và có thể dẫn tới bỏ qua rủi ro khi audit hoặc khi đổi người phụ trách.

**Tốt hơn:**

```text
Rule: SQL injection
Technical verdict: Confirmed true positive
Disposition: Risk accepted temporarily (approved)
Build gate: Scoped exception for this finding
Risk register: Active, with owner and review date
Remediation: Prepared statement migration planned
Controls: Documented and verified, not assumed
```

Kết quả build có thể giống nhau, nhưng mức **truy xuất trách nhiệm** khác hẳn.

### Những chỉ số nên được hiển thị riêng

| Chỉ số | Vì sao cần? |
| --- | --- |
| **Untriaged findings** | Biết số finding còn thiếu bằng chứng |
| **Confirmed actionable defects** | Biết bug cần sửa thực |
| **Accepted true positives** | Không che vi phạm còn tồn tại |
| **Verified false positives** | Đo chi phí cảnh báo sai và nhu cầu nâng model |
| **Resolved by code fix** | Chứng minh đã đổi hành vi/cấu hình để loại bug |
| **Resolved by model improvement** | Đo cải thiện độ chính xác của phân tích |
| **Suppressed count and scope** | Nhìn thấy phần kiểm tra bị ẩn |
| **Expired waivers** | Tránh chấp thuận vô thời hạn |

Không nên đo chất lượng dự án chỉ bằng **tổng số cảnh báo còn hiển thị**. Chỉ số này có thể giảm khi tắt rule, rút gọn entrypoint hoặc thêm suppression rộng mà chất lượng thực đi xuống.

## 22. Kiểm soát thay đổi: điều gì khiến verdict cũ hết hiệu lực?

Một false positive được chứng minh dưới một bộ giả định có thể không còn FP sau khi mã/cấu hình thay đổi.

Ví dụ:
- Có thêm lời gọi giữa `requireNonNull` và `length()` gán lại biến/field mà dereference sử dụng.
- Method được đưa thành API public cho caller ngoài, làm hỏng giả định closed-world.
- Spring profile mới đăng ký thêm handler hoặc bỏ validation ở một đường gọi.
- Thay library version và contract nullness/sanitization khác.
- Code từ single-thread chuyển sang shared mutable state, khiến các invariant không còn được bảo đảm.
- Một suppression/exception cho generated code lan sang source tự viết vì thay layout thư mục.
- Policy naming hoặc metric threshold thay đổi, khiến ngoại lệ không còn cần thiết hoặc không còn đủ phạm vi.

Một accepted TP cũng cần được xét lại khi:
- Mức tiếp xúc tăng (internal endpoint thành internet-facing).
- Dữ liệu xử lý nhạy cảm hơn hoặc số user tăng.
- Biện pháp giảm thiểu bị xóa hoặc không còn hoạt động.
- Mốc sửa đã qua nhưng vi phạm còn tồn tại.
- Kỹ thuật sửa trở nên khả thi với chi phí thấp hơn.

Do đó cần **review trigger** thay vì một câu “đã thảo luận năm ngoái” trong ticket.

## 23. Đọc đúng ba trạng thái: False positive, Accepted, Unknown

Để tránh hai kết luận thiếu trách nhiệm, có thể dùng bộ nhãn tối thiểu:

```text
FALSE_POSITIVE:
  Có chứng cứ rằng claim của rule sai trong scope đã nêu.
  Action: correct model/rule or narrow FP waiver.

TRUE_POSITIVE_ACCEPTED:
  Có chứng cứ violation thật theo contract/policy.
  Action: risk/exception approval, owner, controls, expiry.

UNKNOWN:
  Chưa đủ dữ liệu để xác nhận hoặc bác bỏ violation.
  Action: investigate; do not auto-relabel as false positive.
```

**Unknown không phải một thất bại**: nó biểu thị sự trung thực về giới hạn phân tích. Một warning bảo mật khó tái hiện có thể cần thêm thời gian, test fixture hoặc xác minh môi trường. Việc đánh dấu unknown giữ đường điều tra, thay vì ép vào FP vì không có quyết định sửa ngay.

### Điều gì xảy ra nếu một warning là “đúng rule nhưng sai mục đích chính sách”?

Giả sử rule đặt ngưỡng 80 dòng, nhưng policy mới đã thống nhất ngưỡng 120. Công cụ báo đúng theo **cấu hình cũ**, không đúng theo **chính sách mới**. Hướng xử lý tốt nhất là **cập nhật cấu hình rule** và ghi nguyên nhân thay đổi chính sách; không cần đếm một false positive semantic hay một accepted violation tùy tiện.

Đây là lý do phải lưu **policy version/config** cùng finding.

## 24. Tình huống tổng hợp: cùng một cảnh báo “possible null” qua ba dự án

### Dự án A: thư viện public có contract nullable

```java
public static int size(String value) {
    return value.length();
}
```

Hợp đồng tài liệu nói null hợp lệ, trả 0. `size(null)` gây NPE. **Verdict:** TP. Nếu dự án ghi nhận và chấp nhận đến bản tương thích tiếp theo, **Disposition:** accepted TP, không phải FP.

### Dự án B: ứng dụng với guard trước mỗi lời gọi

```java
static int safeSize(String value) {
    Objects.requireNonNull(value);
    return value.length();
}
```

Finding ở `length()` vẫn cho phép null vì model thiếu hậu điều kiện guard. **Verdict:** FP tại điểm báo theo những đường đang xét. **Disposition:** sửa model hoặc waiver FP hẹp.

### Dự án C: API có annotation nhưng implementation sai

```java
// Giả định @NonNull là annotation được analyzer hỗ trợ.
@NonNull
static String load(boolean found) {
    return found ? "OK" : null;
}
```

Khi `found == false`, implementation trả null, **trái annotation**. Nếu caller dereference theo hợp đồng non-null, có thể xảy ra NPE. Đây là **vi phạm thật**, không phải false positive chỉ vì có `@NonNull`. Nếu analyzer tin annotation mà bỏ qua `return null`, ta còn có **false negative** của việc kiểm tra implementation.

Ba dự án cùng xoay quanh nullness, nhưng khác **hợp đồng**, **model** và **trách nhiệm**. Không thể dựa vào tên rule để chọn disposition.

## 25. Mẫu báo cáo triage hai trường riêng biệt

```text
Finding identity
  rule: <exact rule ID>
  location: <file:line or stable fingerprint>
  analyzed artifact: <commit/build>
  tool/version: <analyzer and rule config>

Claim & scope
  claimed violation: <property>
  contract/policy: <explicit expectation>
  roots/environment: <entrypoints, framework profile>
  constraints: <preconditions and assumptions>

Technical verdict
  category: TRUE_POSITIVE | FALSE_POSITIVE | UNKNOWN
  evidence: <reproducer, trace, proof, contract>
  limitations: <unmodeled reflection, concurrency, API...>

Disposition
  action: FIX | MODEL_CORRECTION | ACCEPT | INVESTIGATE
  reason: <why this action>
  owner / approver: <responsible roles>
  controls / mitigations: <verified measures>
  expiry or review trigger: <date or condition>
  follow-up issue: <link or identifier>

Validation
  application regression test: <result>
  analyzer rule regression test: <result>
  scope / classpath / root unchanged: <yes/no + evidence>
  suppression limited to target: <yes/no + evidence>
```

Không nhập placeholder thành sự thật đã xác minh. Ví dụ nếu chưa kiểm tra call graph, phải ghi “call graph unknown” thay vì khẳng định “không reachable”.

Điều quan trọng nhất trong hồ sơ là **technical verdict và disposition là hai trường độc lập**; nhờ đó người khác có thể biết **đã xử lý rủi ro** hay chỉ **đã thay đổi báo cáo**.

## 26. Quy trình sau disposition để tránh bỏ sót

### Nếu false positive

1. Giữ lại ca chứng minh false positive.
2. Xem có cải thiện type/flow/path/alias/framework model được không.
3. Kiểm tra ca **âm** (cảnh báo giả phải hết).
4. Kiểm tra ca **dương** (lỗi tương tự thật vẫn phải được tìm).
5. Nếu suppression cần thiết, giới hạn đúng rule/location và có review trigger.

### Nếu accepted true positive

1. Giữ hồ sơ **bug/vi phạm thật** và ảnh hưởng.
2. Bảo đảm approval tương xứng với rủi ro.
3. Giới hạn theo bản deploy, API, module và thời hạn.
4. Xác nhận biện pháp bù thực sự hoạt động, bằng test hoặc kiểm tra cấu hình.
5. Giữ visibility trong backlog/risk register ngay cả khi CI không fail.
6. Rà soát lại khi có caller, input, dependency, route, sản phẩm hoặc mức tiếp xúc mới.

### Nếu unknown

1. Ghi rõ thiếu bằng chứng ở bước nào: reachability, model, input, contract hay runtime.
2. Ưu tiên theo impact và khả năng tác động thực.
3. Lập test/harness/trace để bổ sung thông tin.
4. Không đánh dấu accepted TP hoặc FP khi chưa đủ căn cứ kỹ thuật; có thể tách **quyết định vận hành tạm thời** với verdict unknown.

## 27. Bài tập tự kiểm tra

### Bài 1 — Hai nhãn không đồng nghĩa

Một finding về SQL injection có đường source–sink đã xác minh. Nhóm phê duyệt trì hoãn sửa trong một chu kỳ ngắn. Technical verdict và disposition nên là gì?

### Bài 2 — Cảnh báo ở `length()` sau guard

```java
static int calc(String s) {
    Objects.requireNonNull(s);
    return s.length();
}
```

Analyzer báo NPE tại `s.length()`. Hãy giải thích vì sao finding cụ thể có thể là false positive, và vì sao không thể kết luận phương thức không bao giờ ném NPE.

### Bài 3 — Caller guard có đủ?

Một helper public dùng `list.get(index)` mà không kiểm tra chỉ số. Trong app A, mọi caller nội bộ có guard. Có thể đóng mọi cảnh báo về helper là FP cho **thư viện public** không?

### Bài 4 — Mã sinh vi phạm naming

Tên field trong generated code vi phạm `lowerCamelCase` nhưng phải khớp một schema cũ. Rule đã đo đúng tên field. Hãy phân loại finding và đề xuất ngoại lệ.

### Bài 5 — False positive hay đã chấp nhận?

Một phương thức mở `InputStream` rồi trả nó cho caller, theo hợp đồng caller phải đóng. Tool báo resource leak ở callee. Đầu tiên cần kiểm tra điều gì?

### Bài 6 — Chỉ số precision

Có 8 TP cần sửa, 2 TP đã accepted, 5 FP và 5 unknown. Hãy tính precision **trên các finding đã xác minh**, nêu vì sao accepted TP không được cộng vào FP.

### Bài 7 — Không tái hiện được

Một lỗi race hiếm có chưa tái hiện trong test; analyzer báo dựa trên alias và shared state, call graph còn thiếu. Nên đặt verdict gì? Cần bổ sung bằng chứng nào?

### Bài 8 — Rule quá rộng

Analyzer đánh dấu mọi lời gọi `executeQuery(String)` là SQL injection, kể cả literal cố định không phụ thuộc input. Có thể cần sửa gì: source code, model hay policy rule?

### Bài 9 — Hết hạn ngoại lệ

Một accepted TP vì endpoint chỉ dùng nội bộ, nhưng endpoint vừa được công bố cho đối tác bên ngoài. Điều gì phải làm với quyết định cũ?

### Bài 10 — Vi phạm thật nhưng ảnh hưởng thấp

Một method có cyclomatic complexity 17 trong khi ngưỡng nhóm là 15; phép đo đúng. Nhóm giữ method vì đang được kiểm thử tốt và không thường xuyên thay đổi. Đây có phải FP không?

### Bài 11 — Suppression quá rộng

Một engineer tắt toàn bộ rule nullness vì một finding giả. Hậu quả nào có thể xảy ra? Hãy đưa ra phương án khác.

### Bài 12 — Phân biệt “not applicable”

Rule của project quy định naming `lowerCamelCase`, trừ field được đánh dấu là ánh xạ schema do generator sinh. Một field như vậy vẫn bị báo do tool không nhận annotation. Đây là accepted violation hay FP theo **policy đầy đủ**?

### Bài 13 — Bài toán hợp đồng

Một API trả `null` khi không tìm thấy record, nhưng được khai báo `@NonNull` và caller dereference. Công cụ tin annotation nên không báo. Cần sửa điều gì và phân loại thiếu sót nào?

### Bài 14 — Báo cáo quản trị

Dashboard báo “0 warnings” sau khi 6 finding được chuyển sang accepted và 4 finding được suppress do false positive. Câu “ứng dụng không còn lỗi được biết đến” có chính xác không?

### Gợi ý đáp án

1. **Technical verdict: TRUE_POSITIVE**, **disposition: ACCEPTED_TEMPORARILY/RISK_ACCEPTED** với approval, owner, hạn rà soát, biện pháp bù và kế hoạch sửa. Không ghi FP.
2. `requireNonNull` không cho phép chương trình đi tới `length()` với `s == null` trên đường bình thường; finding tại đó có thể FP do model thiếu. Nhưng `calc(null)` vẫn ném NPE ở guard.
3. **Không.** Có thể kết luận an toàn theo caller/entrypoint của app A nếu chứng minh đầy đủ, nhưng helper public vẫn có thể nhận input sai từ client ngoài; phạm vi thư viện khác app A.
4. **Vi phạm policy được chấp thuận** nếu quy tắc không có ngoại lệ đó: true style finding + accepted exception, với evidence schema, generator version và scope hẹp. Không đổi thành FP chỉ vì không muốn rename.
5. Xem **resource ownership contract**: nếu caller sở hữu stream đúng theo API, việc không đóng trong callee là chủ ý; cảnh báo leak có thể FP do model không biết chuyển ownership.
6. TP được xác minh = `8+2=10`, FP = `5`. `Precision = 10/(10+5)=2/3≈66,67%` trên 15 finding đã xác minh. Hai TP accepted vẫn là phát hiện đúng; 5 unknown chưa tính.
7. `UNKNOWN/POTENTIAL` khi chưa xác minh. Cần xem shared object, lock/happens-before, interleavings, runtime trace, khả năng gọi và model concurrency. Không gọi FP chỉ vì chưa tái hiện.
8. Nếu claim của rule là vulnerability và đã chứng minh SQL literal không có taint, đó là FP; nên cải thiện **taint/data-flow model** hoặc giới hạn rule, test cả ca đúng/sai. Nếu rule chỉ là quy ước tránh API, đánh giá theo policy trước.
9. Rà soát lại ngay: phạm vi exposure/entrypoint đã thay đổi, biện pháp bù có thể không còn đủ. Đánh giá lại impact và approval, ưu tiên sửa rủi ro; không giữ waiver cũ một cách tự động.
10. **Không.** Giá trị 17 vẫn đúng và vi phạm ngưỡng 15. Đây là **accepted metric/design exception**, không phải lỗi đo nếu công thức đã đúng.
11. Rule có thể bỏ NPE thật ở code khác → tăng nguy cơ false negative. Sửa model nếu được; nếu không, waiver đúng finding, có evidence và kiểm tra rule vẫn chạy ở nơi khác.
12. Nếu policy **đã loại trừ** field mapping sinh tự động mà tool không thực thi ngoại lệ, finding là **FP so với policy đầy đủ**. Cần sửa cấu hình/rule; không coi là một vi phạm policy đã được chấp nhận.
13. Implementation/API contract mâu thuẫn, caller có nguy cơ NPE thật. Cần sửa API/implementation hoặc caller theo hợp đồng hợp lệ, kiểm chứng annotation. Analyzer bỏ qua đường thật là nguy cơ **false negative**.
14. **Không.** Sáu finding accepted vẫn là vi phạm thật còn tồn tại. Bốn FP có thể được che hợp lệ, nhưng phải hiển thị accepted TP trong risk register/backlog và duy trì phân loại đúng.

**Ghi nhớ:** **False positive** mô tả một cảnh báo **không đúng về vi phạm mà rule muốn phát hiện** trong phạm vi đã chứng minh. **Vi phạm thật được dự án chấp thuận** vẫn là **true positive** — chỉ có **quyết định xử lý** là cho phép tồn tại trong điều kiện xác định. Muốn vận hành static analysis Java tin cậy trong IDE, build và CI, hãy tách **verdict kỹ thuật** khỏi **disposition**, giữ bằng chứng tái hiện hoặc chứng minh, và buộc mọi ngoại lệ thật có **owner, phạm vi, biện pháp bù, thời hạn hoặc trigger rà soát**. Số cảnh báo biến mất không quan trọng bằng việc **biết chính xác lỗi nào đã sửa, lỗi nào thật nhưng vẫn được chấp nhận, và model nào đã được cải thiện**.
