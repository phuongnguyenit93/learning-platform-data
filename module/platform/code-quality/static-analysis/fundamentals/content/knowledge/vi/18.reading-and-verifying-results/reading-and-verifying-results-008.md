# Chọn sửa nguyên nhân, điều chỉnh mô hình hoặc ngoại lệ có chứng cứ

Một cảnh báo phân tích tĩnh Java không tự nói cho nhóm phát triển biết phải **sửa code**, **sửa cách công cụ hiểu code**, hay **chấp nhận một ngoại lệ có lý do**. Ba lựa chọn này có thể làm số cảnh báo trên dashboard giảm như nhau, nhưng tác động tới **tính đúng đắn**, **độ tin cậy của phân tích** và **khả năng phát hiện lỗi tương lai** lại rất khác nhau.

Bài học thuộc chương **Đọc và xác minh kết quả** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Module nghiên cứu phân tích tĩnh mã nguồn và bytecode, luồng điều khiển/luồng dữ liệu, diễn giải trừu tượng, các quy tắc phát hiện lỗi và rủi ro bảo mật, cùng việc nhận diện false positive trong IDE, build và CI. Vì vậy, quyết định xử lý một finding phải dựa trên **ngữ nghĩa Java, hợp đồng API, đường đi khả thi, giới hạn mô hình** và bằng chứng có thể kiểm tra lại — không chỉ dựa trên severity hoặc việc công cụ đã gắn nhãn “bug”.

**Mục tiêu học tập:** sau bài, bạn có thể phân loại một phát hiện thành lỗi đã xác nhận, rủi ro chưa xác minh, false positive có chứng cứ, hoặc cảnh báo quy ước/thiết kế; chọn giữa **fix root cause**, **improve model** và **narrow exception/suppression**; ghi nhận lập luận tái hiện; bảo vệ khả năng phát hiện lỗi trong CI; và tránh “làm báo cáo xanh” bằng cách che các lỗi thực.

## 1. Ba lựa chọn xử lý có nghĩa khác nhau

| Lựa chọn | Thay đổi ở đâu? | Khi nào phù hợp? | Nguy cơ nếu chọn sai |
| --- | --- | --- | --- |
| **Sửa nguyên nhân** (*fix root cause*) | Mã ứng dụng, hợp đồng API, cấu hình thực thi hoặc kiến trúc | Có lỗi/hành vi rủi ro thật cần loại bỏ | Vá triệu chứng, đổi hợp đồng sai hoặc thêm guard không đủ |
| **Điều chỉnh mô hình** (*improve analysis model*) | Cấu hình analyzer, entrypoint, framework/library summary, type/nullness/taint contract, phạm vi scan | Công cụ hiểu **sai hoặc thiếu** hành vi thực, làm kết quả kém chính xác | Khẳng định không đúng về framework hoặc dữ liệu, gây **false negative** |
| **Ngoại lệ có chứng cứ** (*evidence-backed exception*) | Suppression/baseline/waiver giới hạn cho một finding hoặc một quy tắc ở phạm vi hẹp | Phát hiện không hành động được, false positive đã chứng minh, hoặc rủi ro được chấp nhận có chủ sở hữu | Che lỗi tương lai, để ngoại lệ không hết hạn và làm giảm bao phủ |

Ba hướng này không luôn loại trừ nhau. Có thể **sửa lỗi thật** đồng thời **cải thiện summary** để analyzer hiểu API mới; hoặc **tạm chấp nhận ngoại lệ** có hạn cho một rủi ro đã biết trong lúc chờ bản sửa. Nhưng ngoại lệ là một **quyết định quản trị**, không phải bằng chứng hành vi an toàn.

**Nguyên tắc chủ đạo:** quyết định phải giải quyết được câu hỏi: *Điều gì thực sự sai — chương trình, mô hình của công cụ, hay giả định/chuẩn dùng để đánh giá?*

## 2. Bắt đầu bằng phát biểu chính xác của cảnh báo

Trước khi chọn cách xử lý, cần đọc finding theo **thuộc tính** mà rule đang kiểm tra.

Ví dụ:

```text
Rule category: Possible null dereference
Location: CustomerService.displayName(...)
Message: The receiver may be null before calling length()
Path: request -> service -> repository -> String.length()
Confidence: potential / requires review
```

Đây là **mẫu báo cáo minh họa**, không phải log của một engine cụ thể. Nó cho biết một khả năng **receiver có thể null** trong mô hình. Nó chưa khẳng định mọi request đều gây NPE, cũng chưa khẳng định ứng dụng vi phạm hợp đồng.

Một hồ sơ tìm hiểu ban đầu nên có:

- **Rule và loại thuộc tính:** nullness, resource, taint/security, arithmetic, concurrency, style hay metric.
- **Vị trí:** đường dẫn file, method/class, dòng, phiên bản mã/commit và bytecode tương ứng.
- **Nguồn và điểm sử dụng:** phép gán/đầu vào (*source*) nào dẫn tới lệnh nguy hiểm (*sink*) hoặc phép dereference?
- **Đường đi:** branch condition, lời gọi liên thủ tục, exception edge, alias, field/array access.
- **Giả định phân tích:** annotation, entrypoint, classpath, framework binding, dependency version, timeouts.
- **Mức kết luận:** syntactic pattern, may-bug, SAT witness, proof trong mô hình, hay hành vi đã replay.
- **Hợp đồng:** đầu vào nào được phép, trạng thái nào được bảo đảm, exception nào được chấp nhận.

Càng ghi rõ điều kiện, việc phân biệt **bug thực** với **thiếu chính xác của mô hình** càng dễ.

## 3. Phân loại bằng chứng, không chỉ phân loại severity

Một câu hỏi hữu ích là “**Nếu công cụ đúng thì điều gì sẽ xảy ra?**” nhưng phải thêm: “**Những điều kiện nào phải đúng để nó xảy ra?**”

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| **Confirmed defect** | Đường vi phạm thuộc tính/hợp đồng đã được chứng minh hoặc tái hiện đủ căn cứ | Ưu tiên sửa nguyên nhân và thêm kiểm thử hồi quy |
| **Potential defect** | Mô hình có đường lỗi chưa được xác minh | Lần theo nhánh, entrypoint, dữ liệu và hợp đồng |
| **False positive có chứng cứ** | Đã chứng minh đường được báo không khả thi hoặc sai phạm vi/đặc tả | Cải thiện model/rule; nếu chưa thể, suppression hẹp có dẫn chứng |
| **Unknown/inconclusive** | Thiếu source, model, ngân sách hoặc replay không kết luận | Giữ trạng thái chưa xác minh; bổ sung bằng chứng, không tự coi an toàn |
| **Valid style/design finding** | Đúng theo quy ước/ngưỡng nhưng không nhất thiết là bug runtime | Sửa style/refactor nếu hợp lý hoặc chấp nhận ngoại lệ theo chính sách |
| **Accepted risk** | Rủi ro là thật nhưng được tổ chức chấp nhận có điều kiện | Ghi chủ sở hữu, biện pháp giảm thiểu, ngày rà soát và phạm vi rõ ràng |

**Severity** là tác động nếu lỗi xảy ra; **confidence** là mức chắc chắn về bằng chứng; **priority** là quyết định ưu tiên trong bối cảnh dự án. Một finding SQL injection có thể có tác động cao nhưng đường source–sink chưa được xác minh; một finding tên biến sai chuẩn có độ chắc chắn rất cao nhưng tác động runtime thấp.

Không đánh đồng “chưa tái hiện được” với false positive. Những lỗi phụ thuộc concurrency, cấu hình hoặc một đầu vào hiếm có thể rất khó tái hiện. Ngược lại, không bắt buộc mọi lỗi phải có JUnit test nếu đã có **chứng minh đủ mạnh** về ngữ nghĩa và hợp đồng trong phạm vi đó.

## 4. Cây quyết định: sửa, cải thiện mô hình hay ngoại lệ?

```mermaid
flowchart TD
    A["Nhận finding và đọc rule/trace"] --> B{"Thuộc tính và phạm vi rõ chưa?"}
    B -->|Chưa| C["Bổ sung thông tin, giữ trạng thái unknown"]
    B -->|Rồi| D{"Đường vi phạm khả thi và trái hợp đồng?"}
    D -->|Có| E["Sửa nguyên nhân + regression test"]
    D -->|Chưa biết| F["Kiểm tra CFG, alias, entrypoint, test, model"]
    F --> D
    D -->|Không| G{"Do model/rule thiếu chính xác?"}
    G -->|Có| H["Điều chỉnh model, xác minh trên ca dương/âm"]
    G -->|Không hoặc chưa sửa model được| I{"Có bằng chứng và chính sách ngoại lệ?"}
    I -->|Có| J["Suppression/waiver hẹp, có owner và thời điểm rà soát"]
    I -->|Không| C
    H --> K["Chạy lại scan và xem cảnh báo bị mất"]
    E --> K
    J --> K
```

Sơ đồ là **heuristic ra quyết định**, không phải thuật toán có thể tự quyết mọi finding. Ví dụ một bug thật có thể đồng thời xuất phát từ **summary analyzer sai**; khi đó cần vừa sửa implementation vừa nâng model. Và một finding “không trái hợp đồng” chưa chắc nên bỏ qua nếu chính hợp đồng API là điểm yếu bảo mật.

Một câu hỏi kiểm tra rất thực tế: **Sau thay đổi, thứ gì đã trở nên an toàn hơn?** Nếu chỉ số cảnh báo giảm mà hành vi nguy hiểm vẫn còn, đây không phải sửa nguyên nhân.

## 5. Hướng 1 — Sửa nguyên nhân: thay đổi hành vi nguy hiểm

Xét phương thức nhận tên từ một nguồn có thể trả null:

```java
static int displayWidth(String displayName) {
    return displayName.length();
}
```

Nếu hợp đồng cho phép `displayName == null` và quy định độ dài hiển thị mặc định bằng 0, lời gọi `displayWidth(null)` ném `NullPointerException` và là **lỗi tính đúng**.

Sửa theo hợp đồng:

```java
static int displayWidth(String displayName) {
    return displayName == null ? 0 : displayName.length();
}
```

Trường hợp khác: nếu API **không chấp nhận null**, hợp đồng đúng hơn có thể là:

```java
static int displayWidth(String displayName) {
    Objects.requireNonNull(displayName, "displayName");
    return displayName.length();
}
```

Mã này chủ động ném NPE tại guard khi caller vi phạm precondition. Nó **không** biến null thành đầu vào hợp lệ, mà chuyển lỗi về một vị trí rõ ràng và làm đường bình thường sau guard an toàn.

### Sửa đúng nguyên nhân cần biết trách nhiệm

Nếu một repository có hợp đồng luôn trả non-null nhưng đôi khi trả `null` do mapping lỗi, chèn `if (value == null) return ""` ở mọi caller có thể **che hợp đồng bị vi phạm**. Sửa đúng có thể là thay repository, sửa mapping, hoặc đổi API sang `Optional` khi việc vắng mặt dữ liệu là một trường hợp hợp lệ.

Không có một quick fix chung cho mọi NPE: cần biết **null có hợp lệ hay không**, lỗi thuộc caller hay callee, và hành vi mong đợi khi dữ liệu thiếu.

### Ví dụ sửa tận gốc một resource leak

```java
static String firstLine(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    return reader.readLine();
}
```

Nếu phương thức sở hữu `BufferedReader` và phải đóng nó, việc chỉ gọi `reader.close()` sau `return` là không khả thi, và việc chèn `close()` sau `readLine()` mà không xử lý exception vẫn có thể rò rỉ khi đọc lỗi.

Sửa theo contract sở hữu tài nguyên:

```java
static String firstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

`try-with-resources` đóng resource khi rời scope, kể cả đường exception, theo hợp đồng `AutoCloseable`. Đây là **sửa cơ chế quản lý resource**, không phải suppression của rule.

**Giới hạn ví dụ:** `Files`, `Path`, `BufferedReader` và `IOException` thuộc thư viện Java cần import; đoạn trích minh họa logic trọng tâm, không trình bày một file Java hoàn chỉnh có mọi import.

## 6. Kiểm chứng bug fix với cả đường lỗi lẫn đường hợp lệ

Một bản sửa không chỉ cần loại cảnh báo, mà còn phải **giữ hành vi đúng**.

Ví dụ unit test JUnit 5 cho hợp đồng `displayWidth(null) == 0`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class DisplayWidthTest {
    @Test
    void nullNameUsesZeroWidth() {
        assertEquals(0, DisplayNames.displayWidth(null));
    }

    @Test
    void ordinaryNameKeepsLength() {
        assertEquals(3, DisplayNames.displayWidth("Lan"));
    }
}
```

Giả sử `DisplayNames.displayWidth` là phương thức production chứa bản sửa. Test ở trên xác nhận **hai trường hợp cụ thể**, không chứng minh mọi đầu vào có thể có. Nếu bug liên quan SQL, filesystem hoặc framework, cần integration test để chứng minh logic đã xử lý đúng **ở nơi runtime thực sự gọi**.

Sau sửa, hãy:
1. Xác minh **đầu vào gây lỗi cũ** không còn vi phạm hợp đồng.
2. Xác minh **đường hợp lệ** vẫn hoạt động như trước.
3. Xác minh **không phát sinh lỗi mới** (overflow, exception bị nuốt, mất resource, sai semantics).
4. Chạy lại analyzer với cùng rule/config và lưu khác biệt cảnh báo.
5. Gắn test hoặc lập luận chứng minh vào báo cáo triage.

Không nên sửa bằng cách **nuốt mọi exception**:

```java
try {
    return dangerousOperation();
} catch (Exception ignored) {
    return null;
}
```

Nếu hợp đồng không cho phép nuốt exception, cách này có thể chỉ **đổi dạng lỗi**, từ exception dễ nhận diện thành dữ liệu null chảy xa hơn. Nó không phải biện pháp sửa root cause đáng tin.

## 7. Hướng 2 — Điều chỉnh mô hình: lỗi nằm ở cách công cụ hiểu Java

Có trường hợp mã đúng theo hợp đồng nhưng analyzer báo sai vì **mất thông tin**. Ví dụ:

```java
static int width(String text) {
    Objects.requireNonNull(text, "text");
    return text.length();
}
```

Tại đường **trả về bình thường** từ `Objects.requireNonNull(text)`, `text` khác null. Một analyzer không biết postcondition của `Objects.requireNonNull` có thể tiếp tục coi `text` là `MAYBE_NULL` và báo ở `length()`.

Nếu tool hỗ trợ **library summary/model**, cách xử lý tốt là mô tả chính xác:

```text
Objects.requireNonNull(x):

Normal return:
    x != null
    result == x

Exceptional exit:
    if x == null, throws NullPointerException

Side effects:
    no mutation of x or its object by this operation
```

Đây là **tóm tắt khái niệm**, không phải cú pháp cấu hình hợp lệ của một SAST engine cụ thể. Không được sửa source bằng cách thêm một `if (text == null)` thừa chỉ để dập cảnh báo **nếu guard đã đủ và đường được báo là không khả thi**.

### Phải sửa model **đúng với mọi call site**

Một summary mới không nên chỉ làm cảnh báo này biến mất. Cần chạy ít nhất:
- **Ca an toàn:** có `Objects.requireNonNull(x)` trước `x.length()`.
- **Ca nguy hiểm:** dereference `x.length()` **trước** guard khi `x` có thể null.
- **Ca exception:** caller bắt `NullPointerException` từ guard nếu contract cho phép.
- **Ca alias/gán lại:** receiver sau guard có bị gán lại hoặc thay field trước dereference không?

Nếu model gắn `NON_NULL` cho **mọi** biến tên `text`, hoặc quên exceptional edge, nó có thể tạo **false negative** ở chỗ khác. Cải thiện mô hình nghĩa là **tăng đúng đắn**, không phải chỉ làm một dòng hết đỏ.

## 8. Các loại sai lệch mô hình thường gặp

| Thành phần phân tích | Ví dụ thiếu/sai | Biểu hiện | Hướng sửa model |
| --- | --- | --- | --- |
| **Entrypoint/call graph** | Không biết Spring controller, listener, scheduler | Bỏ sót path hoặc đánh giá sai reachable | Khai báo root/extension point, xác minh route và callback |
| **Nullness/API contract** | Không biết `requireNonNull` trả non-null | Possible NPE sau guard đúng | Thêm summary chính xác cả normal/exception |
| **Taint source** | Không gắn `request.getParameter` là untrusted | Không báo dữ liệu tới SQL sink | Bổ sung source model và đường truyền |
| **Taint sink/sanitizer** | Coi mọi tên method `execute` là SQL sink | Báo sai API khác hoặc đánh giá sanitizer sai | Dùng resolved signature và hợp đồng API cụ thể |
| **Heap/alias** | Không biết hai tham chiếu cùng object | Mất đường ghi–đọc field, bỏ taint | Cải thiện points-to và effect summary |
| **Field sensitivity** | Gộp `rawInput` với `safeSql` | SQL an toàn bị coi tainted | Theo dõi riêng field khi model cho phép |
| **Path/flow sensitivity** | Hợp các nhánh bất khả thi | Báo NPE/out-of-range giả | Duy trì path constraints hoặc refine state |
| **Framework lifecycle** | Annotation validator được giả định chạy mọi nơi | Công cụ bỏ qua null/invalid input thực | Mô hình hóa nơi validation thực sự được kích hoạt |
| **Numeric semantics** | Dùng integer toán học cho `int` Java | Bỏ qua overflow hoặc sinh witness sai | Bit-vector/semantics số Java đúng |
| **Concurrency** | Giả định không có thread khác sửa field | Bỏ data race hoặc suy ra state sai | Mô hình shared state, synchronization, happens-before |

**Cần phân biệt lỗi mô hình với giới hạn cố hữu của analyzer.** Một engine có thể **không hỗ trợ** path sensitivity sâu, nhưng việc thiếu khả năng đó không có nghĩa mọi cảnh báo ở nhánh hợp đều sai. Nếu không thể chứng minh cảnh báo là giả, trạng thái vẫn là **unverified**, không phải lý do suppress hàng loạt.

## 9. Ca điển hình: precondition của caller khác trạng thái method-local

Xét helper:

```java
static int at(int[] array, int index) {
    return array[index];
}
```

Phân tích từng method độc lập, với tham số chưa ràng buộc, có thể báo `NullPointerException` hoặc `ArrayIndexOutOfBoundsException`. Nhưng một caller có guard:

```java
static int safeAt(int[] array, int index) {
    if (array == null || index < 0 || index >= array.length) {
        return -1;
    }
    return at(array, index);
}
```

Trên đường gọi từ `safeAt`, `array != null` và `0 <= index < array.length`. Vì vậy, nếu **đây là caller duy nhất trong phạm vi closed-world được chứng minh**, lỗi truy cập qua `at` không khả thi từ root ấy.

Có ba hướng ra quyết định tùy phạm vi:

1. **Sửa nguyên nhân:** nếu `at` là API public cho client ngoài gọi và hợp đồng yêu cầu tự kiểm tra đầu vào, thêm guard hoặc thiết kế hợp đồng rõ ràng.
2. **Điều chỉnh model:** nếu tool chưa truyền ràng buộc từ caller hoặc chưa biết precondition của helper, dùng interprocedural analysis/contract summary có hỗ trợ.
3. **Ngoại lệ hẹp:** nếu analyzer không cải thiện được và đã chứng minh `at` chỉ được gọi qua guard trong một **ứng dụng closed-world cụ thể**, có thể ghi waiver tại finding ấy, kèm bằng chứng về root, call graph và điều kiện.

**Điểm quan trọng:** phương thức không an toàn với đầu vào tùy ý **không tự trở thành an toàn như một API tổng quát** chỉ vì trong một application cụ thể có một caller đã guard. Đừng đưa lời kết luận closed-world sang một thư viện open-world mà không kiểm tra.

## 10. Điều chỉnh mô hình không đồng nghĩa khai báo quá mạnh

Một cách “chữa” cảnh báo thiếu nullness sai:

```text
Assume all values returned by Repository.findName(...) are NON_NULL.
```

Nếu repository có thể trả `null` khi không tìm thấy dữ liệu, giả định trên là **không sound** với ngữ nghĩa thực, khiến analyzer bỏ mất NPE thật ở caller.

Cách làm tốt:
- Đọc hợp đồng JavaDoc/interface và implementation thực.
- Xác nhận các nhánh bình thường/exception và trường hợp vắng mặt.
- Nếu không có giá trị hợp lệ, cân nhắc thay API trả `Optional<String>` hoặc quy định rõ nullness.
- Chỉ đánh dấu `NON_NULL` khi có bằng chứng từ implementation, guard hoặc contract được thực thi.
- Kiểm tra model trên input **không tìm thấy** và input **tìm thấy**.

Các annotation như `@NonNull`, `@NotNull` hoặc framework validation có ý nghĩa **phụ thuộc thư viện, công cụ và đường gọi**. Không nên thêm annotation chỉ để giảm warning nếu implementation không bảo đảm điều kiện ấy.

### Sửa model nên có test âm và dương

Một model `sanitize(x)` được cho là loại taint phải được thử với:
- **Đầu vào đáng ngờ**: sanitizer có thật sự bảo vệ đúng sink/encoding không?
- **Đầu vào hợp lệ**: sanitizer không phá dữ liệu đúng.
- **Ngữ cảnh khác**: kết quả an toàn cho HTML không tự động an toàn cho SQL.
- **Các overload/version**: mọi chữ ký được model có đúng hợp đồng không?

Một rule chạy ít cảnh báo hơn sau khi thêm sanitizer **không đủ chứng minh** việc model đã chính xác.

## 11. Ví dụ bảo mật: sửa lỗi SQL injection, không suppress sink

Xét mã truy vấn bằng JDBC:

```java
void findUser(HttpServletRequest request, Connection connection)
        throws SQLException {
    String name = request.getParameter("name");
    String sql = "SELECT id FROM users WHERE name = '" + name + "'";

    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        // Xử lý kết quả...
    }
}
```

Nếu request cung cấp `name` và query được thực thi như trên, dữ liệu không tin cậy được ghép trực tiếp vào cú pháp SQL. Đây là **nguy cơ bảo mật có căn cứ**; không nên suppress chỉ vì endpoint hiện có kiểm tra authentication. Xác thực người gọi không tự biến input thành chuỗi SQL an toàn.

**Sửa nguyên nhân** với parameterization cho tham số giá trị:

```java
void findUser(HttpServletRequest request, Connection connection)
        throws SQLException {
    String name = request.getParameter("name");
    String sql = "SELECT id FROM users WHERE name = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        try (ResultSet rows = statement.executeQuery()) {
            // Xử lý kết quả...
        }
    }
}
```

Các type `HttpServletRequest` và `Connection` cần dependency/import tương ứng; ví dụ chỉ tập trung vào vị trí dữ liệu vào SQL. `PreparedStatement` với placeholder là giải pháp phù hợp cho **giá trị** trong điều kiện sử dụng đúng, không phải cơ chế cho phép tham số hóa trực tiếp mọi tên bảng/cột.

### Khi nào thay vì sửa SQL, nên sửa model?

Xét:

```java
String sql = "SELECT COUNT(*) FROM users";
try (Statement statement = connection.createStatement();
     ResultSet rows = statement.executeQuery(sql)) {
    // ...
}
```

Nếu công cụ báo SQL injection **chỉ vì thấy `executeQuery`**, không có source hoặc đường dữ liệu chưa tin cậy, vấn đề có thể nằm ở **rule quá rộng** hoặc thiếu taint tracking. Cách cải thiện là phân biệt SQL literal cố định với SQL ghép input bằng symbol/data-flow, thay vì yêu cầu sửa một câu lệnh vốn không có đường injection trong phạm vi đã xét.

Trước khi quyết định false positive, vẫn cần xác minh `sql` không bị thay thế qua alias/call, không phải dữ liệu từ cấu hình có thể bị attacker kiểm soát và lời gọi thuộc đúng API.

## 12. Hướng 3 — Ngoại lệ có chứng cứ là quyết định được quản lý

**Suppression** là yêu cầu công cụ **không báo** một hoặc nhiều finding thuộc phạm vi xác định. Nó có thể có hình thức:
- Annotation hoặc comment cạnh dòng code, khi công cụ hỗ trợ.
- Cấu hình loại trừ một rule tại file/method/path nhất định.
- Baseline cho những finding đã tồn tại.
- Waiver trong hệ thống quản lý cảnh báo, giữ finding nhưng đánh dấu **chấp nhận ngoại lệ**.

**Suppression không sửa code và không sửa model.** Nếu một NPE hoặc SQL injection thực sự tồn tại, sau suppress hành vi runtime vẫn nguyên vẹn.

Một ngoại lệ có chứng cứ nên trả lời:

| Trường | Nội dung nên ghi |
| --- | --- |
| **Finding ID/rule** | Chính xác rule và vị trí phát hiện, ưu tiên fingerprint ổn định |
| **Lý do** | False positive, ngoại lệ style có chủ ý, hoặc rủi ro được chấp nhận |
| **Bằng chứng** | Guard, invariant, call graph, test, API contract, mẫu input hoặc chứng minh |
| **Phạm vi** | Một dòng/method/finding; vì sao không áp cho nơi khác |
| **Chủ sở hữu** | Cá nhân/nhóm chịu trách nhiệm kiểm tra lại |
| **Phiên bản áp dụng** | Commit, Java/analyzer version, framework/config |
| **Điều kiện hết hiệu lực** | Ngày rà soát, thay contract, thay model, thay dependency hoặc entrypoint |
| **Phương án thay thế** | Kế hoạch sửa bug/model, test bao phủ hoặc biện pháp giảm thiểu |

Nhãn “false positive” không nên được dùng chỉ vì “chúng tôi không ưu tiên sửa”. Nếu rủi ro **có thật nhưng được chấp nhận**, ghi rõ là **risk acceptance**, mức ảnh hưởng và biện pháp bù; không báo sai sự thật rằng analyzer đã nhầm.

## 13. Ngoại lệ hẹp tốt hơn tắt rule toàn hệ thống

Giả sử analyzer báo một self-assignment mà đội ngũ chủ động dùng trong mã sinh:

```java
generatedField = generatedField;
```

Một rule về self-assignment có thể đúng về cú pháp, nhưng phần code được tạo tự động bởi generator không sửa thủ công, hoặc có yêu cầu tương thích đặc biệt. Nếu tổ chức đã xác nhận việc giữ nguyên là phù hợp, có thể chọn ngoại lệ **ở đúng tập generated code** cùng nguồn generator và lý do.

**Không nên** tắt rule trên mọi module chỉ vì một file generated có ngoại lệ. Việc tắt rộng có thể che những self-assignment nguy hiểm trong constructor:

```java
final class User {
    private String name;

    User(String name) {
        name = name; // Tham số gán cho chính nó, field vẫn null
    }
}
```

Đây là một lỗi phổ biến; bản sửa đúng là `this.name = name`. Tắt rule toàn dự án sẽ bỏ mất một tín hiệu có ích.

### Ví dụ suppression theo cấu hình khái niệm

```text
Waiver:
  rule: SELF_ASSIGNMENT
  match: generated/schemas/**, specific tool finding fingerprint
  reason: generated code, source generator tracked separately
  evidence: generator version and source template reviewed
  owner: platform-team
  review: when generator version changes
```

Đây là **pseudocode của chính sách**, không phải một file cấu hình hợp lệ cho mọi công cụ. Cú pháp suppression, hỗ trợ fingerprint và mức phạm vi phụ thuộc vào plugin/analyzer đang dùng.

**Nguyên tắc:** khi không thể sửa ngay, che **ít nhất** và **ngắn nhất** có thể, còn lại giữ khả năng phát hiện cảnh báo ở mã mới.

## 14. Rủi ro khi suppression bằng annotation/comment

Một số công cụ hỗ trợ annotation kiểu `@SuppressWarnings` hoặc comment chuyên dụng. Tuy nhiên, **tên key và hiệu lực của suppression phụ thuộc công cụ**; Java compiler không hiểu mọi rule ID của PMD, SpotBugs, Error Prone hay SAST khác theo cùng một cách.

Ví dụ Java `@SuppressWarnings("unchecked")` có ý nghĩa cho cảnh báo unchecked tương ứng của compiler:

```java
@SuppressWarnings("unchecked")
static <T> T unsafeCast(Object value) {
    return (T) value;
}
```

Annotation chỉ làm **giảm cảnh báo** phù hợp; nó **không kiểm tra** rằng cast là an toàn tại runtime. Nếu value sai loại, lỗi `ClassCastException` có thể xuất hiện ở nơi compiler chèn cast hoặc khi giá trị được dùng theo kiểu cụ thể.

Vì vậy, không nên suy luận: “Có `@SuppressWarnings` nên code đã được chứng minh đúng.” Khi cần dùng, hãy:
1. Chỉ suppression trên **phạm vi nhỏ nhất** được công cụ hỗ trợ.
2. Giải thích vì sao mã thỏa hợp đồng hoặc vì sao rủi ro được chấp nhận.
3. Có test hoặc kiểm chứng thích hợp cho nhánh đáng ngờ.
4. Tránh suppress **mọi cảnh báo** ở class/package khi chỉ một lời gọi có ngoại lệ.
5. Rà soát lại khi thay kiểu, generic, dependency hoặc API.

### Không suppress một security finding chỉ vì “không thấy exploit”

Một điểm nhạy cảm như SQL sink hoặc file path từ request có thể có đường khai thác khó kiểm chứng trong môi trường test. Không tìm ra payload thành công **chưa đủ** để kết luận false positive. Cần chứng cứ về **source–sink, validation thực thi, quyền truy cập, đường đi, API contract** và mô hình trước khi giảm cảnh báo.

## 15. Baseline khác với suppression theo lý do

**Baseline** ghi nhận tập finding **đã tồn tại** tại một thời điểm để CI tập trung vào những vấn đề mới. Nó không nói rằng các finding cũ đều là false positive, được chấp nhận về bảo mật hoặc đã sửa.

Phân biệt:

| Cơ chế | Ý nghĩa | Lạm dụng thường gặp |
| --- | --- | --- |
| **Baseline** | “Vấn đề này tồn tại trước thời điểm áp quality gate mới.” | Coi tồn đọng cũ là an toàn hoặc không cần sở hữu |
| **Suppression** | “Đừng báo finding này trong phạm vi quy định.” | Che rộng rule có ích, không có lý do |
| **False-positive disposition** | “Đã chứng minh finding không ứng với lỗi trong phạm vi cụ thể.” | Gắn nhãn khi mới chỉ chưa tái hiện được |
| **Risk acceptance** | “Rủi ro có thật, tổ chức chấp nhận có kiểm soát.” | Dùng như cách thay thế sửa root cause vĩnh viễn |
| **Model correction** | “Sửa giả định/summary để phân tích gần semantics thực hơn.” | Nới giả định quá mạnh khiến false negative |

Một chương trình CI có thể vừa dùng baseline để quản lý nợ cũ, vừa yêu cầu mỗi finding mới có trách nhiệm triage. Nhưng **cảnh báo bảo mật nghiêm trọng trong baseline** vẫn cần quy trình xử lý rủi ro riêng; baseline không nên là “thùng rác” vĩnh viễn.

## 16. Đọc cảnh báo nullness: ba quyết định khác nhau

Xét đoạn mã:

```java
static int readLength(String name) {
    return name.length();
}
```

### Trường hợp A — API chấp nhận null

Hợp đồng nói `null` hợp lệ và trả `0`. Đây là **bug** nếu `name.length()` ném NPE. Sửa code để trả `0` khi null, thêm test null/nonnull.

### Trường hợp B — API yêu cầu non-null, nhưng caller vi phạm

Nếu caller có thể truyền null dù hợp đồng cấm, cần **sửa caller** hoặc cưỡng chế precondition ở biên; không được coi việc thay return của callee một cách tùy tiện là fix chuẩn. Analyzer có thể đúng khi báo ở caller.

### Trường hợp C — API chỉ gọi sau validation, nhưng analyzer không thấy

Nếu mọi đường reachable trong phạm vi ứng dụng qua `Objects.requireNonNull` và không có alias/gán lại, công cụ thiếu precondition hoặc caller context có thể báo **false positive cho workload đó**. Cải thiện model của guard/entrypoint hoặc hợp đồng; suppression hẹp chỉ khi model không thể sửa và phạm vi đã được chứng minh.

**Cùng một dòng `name.length()` có thể dẫn tới ba quyết định đúng khác nhau**. Vì vậy tiêu đề warning **không đủ** để chọn hành động.

## 17. Đọc cảnh báo resource: sở hữu tài nguyên và nhánh exception

Ví dụ:

```java
static String load(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    return reader.readLine();
}
```

Nếu resource được tạo ở đây và không được chuyển quyền sở hữu cho caller, `reader` cần được đóng. Đây là ứng viên **root-cause fix** bằng `try-with-resources`.

Nhưng giả sử một hàm trả resource:

```java
static InputStream openForCaller(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

Nếu **hợp đồng API** rõ rằng caller sở hữu stream trả về và phải đóng, việc không đóng bên trong `openForCaller` là **đúng ý định**: đóng trước khi trả sẽ phá API. Analyzer thiếu mô hình **ownership transfer** có thể báo resource leak giả.

Quyết định có thể là:
- **Sửa code:** khi phương thức thật sự sở hữu tài nguyên và bỏ đóng.
- **Sửa model:** khi contract chuyển quyền sở hữu nhưng tool không hiểu transfer.
- **Ngoại lệ hẹp:** khi model ownership chưa được hỗ trợ và bằng chứng ownership đủ rõ.

**Không sửa “cảnh báo leak” bằng cách luôn đóng trước khi trả**: điều này có thể gây lỗi “stream closed” ở caller. Bằng chứng đúng phải xét **ownership**, không chỉ có hoặc không có lệnh `close` tại một vị trí.

## 18. Đọc cảnh báo số học và điều kiện nhánh

```java
static int costPerItem(int total, int items) {
    if (items <= 0) {
        throw new IllegalArgumentException("items must be positive");
    }
    return total / items;
}
```

Ở đường tới phép chia, `items > 0` nên không có `ArithmeticException` do mẫu số bằng 0. Nếu analyzer vẫn báo “possible divide by zero” tại dòng này, cần xem **điều kiện nhánh và mô hình `int`** trước khi sửa code.

Nếu thiếu guard:

```java
static int costPerItem(int total, int items) {
    return total / items;
}
```

và API cho phép caller truyền 0, đây là **bug/vi phạm hợp đồng** cần sửa nguyên nhân.

Nhưng cần chú ý `int` Java có 32-bit signed overflow, và các phép tính có thể có semantics khác số nguyên toán học. Ví dụ `Integer.MIN_VALUE / -1` có kết quả `Integer.MIN_VALUE` trong Java, không ném lỗi do tràn số nguyên. Một model dùng toán học vô hạn và không đúng semantics Java có thể kết luận sai về overflow; giải pháp là **điều chỉnh mô hình số học**, không thêm guard thiếu căn cứ.

## 19. Khi “không có cảnh báo” chưa phải tín hiệu an toàn

Một thay đổi làm warning biến mất có thể có bốn lý do:

1. **Bug đã được sửa**: thuộc tính vi phạm không còn.
2. **Model chính xác hơn**: một đường không khả thi đã được loại trừ đúng.
3. **Rule bị suppress/tắt**: không còn hiển thị nhưng hành vi không đổi.
4. **Phạm vi phân tích bị thu hẹp sai**: file/module/entrypoint bị bỏ khỏi scan.

Trong bốn trường hợp, chỉ hai trường hợp đầu có thể đại diện cho cải thiện theo hướng mong muốn; trường hợp ba cần quyết định có chứng cứ, trường hợp bốn có nguy cơ **false negative**.

Khi warning count giảm mạnh, hãy kiểm tra:
- Analyzer và phiên bản Java đã thay đổi chưa?
- Có thay classpath, generated code, bytecode artifact, source roots không?
- Entrypoint, callback, reflection, framework model có còn đầy đủ không?
- Rule còn bật không, mức severity và suppression/baseline có thay đổi không?
- Timeout, path-depth, loop-unrolling, memory budget có bị giảm không?
- Những ca lỗi **đã biết** còn bị analyzer phát hiện trong test suite không?

Đây là lý do **regression test cho analyzer/rule model** quan trọng không kém regression test của ứng dụng.

## 20. Sửa code, sửa model và ngoại lệ đều cần thử nghiệm khác nhau

| Hướng xử lý | Bằng chứng tối thiểu nên có | Kiểm tra sau thay đổi |
| --- | --- | --- |
| **Root-cause fix** | Contract, đường lỗi, test hoặc lập luận chứng minh | Lỗi không còn, đường hợp lệ giữ nguyên, scan không sinh vấn đề mới |
| **Model improvement** | API/framework semantics thật và lý do model cũ sai | Ca dương vẫn được phát hiện; ca âm đúng không báo; không mất coverage |
| **Evidence-backed exception** | Giải thích vì sao finding không cần sửa, phạm vi/owner/điều kiện review | Suppression chỉ tác động finding mục tiêu, rule còn hoạt động chỗ khác |
| **Risk acceptance tạm thời** | Rủi ro đã biết, mức ảnh hưởng, biện pháp kiểm soát, người duyệt | Có theo dõi/hạn rà soát; không bị ghi nhầm thành “fixed” |

Một thay đổi model có thể yêu cầu **test âm**: ví dụ code đúng sau `requireNonNull` không báo. Nó cũng cần **test dương**: code dereference trước guard vẫn báo. Nếu chỉ kiểm tra ca âm, việc model vô tình loại bỏ mọi lỗi nullness có thể lọt qua.

Một suppression nên có **smoke test phạm vi**: quy tắc vẫn báo một ví dụ tương tự ở file khác không nằm trong ngoại lệ.

## 21. Một mẫu ghi lại quyết định triage có thể kiểm toán

```text
Finding:
  id: EXAMPLE-JAVA-NULL-017
  source: src/main/java/.../CustomerService.java
  rule: possible-null-dereference
  analyzer_version: <record actual version>
  commit: <record commit hash>

Claim:
  Receiver name may be null at name.length()

Scope and assumptions:
  Entry points: HTTP handlers registered in selected profile
  Java/framework versions: <record actual versions>
  Contract: name is required for normal processing
  Model limitation: analyzer did not propagate requireNonNull guarantee

Evidence:
  Before use: Objects.requireNonNull(name)
  CFG: exceptional branch exits before name.length()
  No later assignment to name
  Reproducer: test null -> throws at guard; nonnull -> returns length

Decision:
  MODEL_CORRECTION (preferred)
  Change summary for Objects.requireNonNull normal/exception paths
  Add regression examples for safe and unsafe null dereference

Owner:
  code-quality-team

Verification:
  Safe sample no longer warns
  Unsafe sample still warns
  Same modules/entrypoints scanned

If model cannot be changed:
  Narrow waiver for exact finding, with review trigger/version
```

Đây là một **mẫu hồ sơ**, không phải format bắt buộc của công cụ cụ thể. Không nên sao chép các dòng “Evidence” như sự thật cho một dự án chưa được kiểm tra. Những chỗ chứa placeholder phải được điền bằng dữ liệu thực trước khi đánh dấu kết quả đã xác minh.

Một báo cáo tốt cần cho người review khác tái tạo được quyết định: **mã nào, quy tắc nào, giả định nào, bằng chứng nào và điều gì đã thay đổi**.

## 22. Phân biệt một ngoại lệ đúng với dấu hiệu đang che lỗi

**Dấu hiệu ngoại lệ đáng tin:**
- Có **chứng minh hoặc test** liên quan trực tiếp tới finding, không chỉ “chưa thấy lỗi”.
- Phạm vi gắn với một rule và một vị trí ổn định.
- Có owner, lý do và điều kiện rà soát lại.
- Không che những ca tương tự chưa được kiểm chứng.
- Sửa model hoặc root cause đã được xem xét trước khi suppress.
- Cơ chế CI vẫn phát hiện các lỗi mới thuộc cùng rule.

**Dấu hiệu cần cảnh giác:**
- “Suppress vì CI phải xanh.”
- “Đây là false positive vì test hiện tại pass.”
- “Mọi output của hệ thống đã được validate” nhưng không chỉ ra đường validation thực.
- “Class này chỉ chạy nội bộ” trong khi API public/plugin có thể gọi.
- “Đã có `@NotNull` nên không thể null” dù annotation không được thực thi/kiểm chứng.
- “Dùng sanitizer” nhưng sanitizer không đúng ngữ cảnh sink.
- Tắt cả rule hoặc bỏ cả module khỏi scan vì một cảnh báo.

Một ngoại lệ thiếu căn cứ có thể khiến chất lượng đo lường **có vẻ tốt hơn** trong khi hệ thống mất lớp bảo vệ.

## 23. Một lỗi thực có thể đi kèm một model sai

Không phải lúc nào chỉ có một lựa chọn.

Ví dụ:
1. API repository thực tế **có thể trả null**, nhưng annotation `@NonNull` khai báo sai.
2. Caller dereference kết quả không guard.
3. Analyzer **tin annotation** nên không báo.

Ở đây:
- **Mã ứng dụng có lỗi** nếu caller được phép gặp kết quả null mà không xử lý.
- **Hợp đồng/annotation sai** cần được sửa để phản ánh behavior hoặc thay implementation giữ lời hứa non-null.
- **Model analyzer** phải kiểm tra implementation/sự nhất quán nếu có khả năng; chỉ tắt rule ở caller sẽ làm tình hình tệ hơn.

Cách xử lý tốt thường gồm **sửa contract và code**, rồi kiểm tra analyzer có nhận diện đúng ca lỗi trước đây. Một model tốt có thể vẫn không chứng minh mọi thứ về framework hoặc native code; kết quả nên ghi rõ giới hạn còn lại.

### “Sửa cảnh báo” không đồng nghĩa “sửa nguyên nhân”

```java
@SuppressWarnings("null")
String name = repository.load();
return name.length();
```

Đây chỉ là ví dụ về **ý tưởng suppression**: key `"null"` có thể không có ý nghĩa với analyzer đang dùng. Dù annotation được công cụ chấp nhận, nó vẫn không thay đổi `name` khi repository trả `null`. Nếu bug thực sự tồn tại, suppression không làm nó biến mất.

Ngược lại, tự thêm `Objects.requireNonNull(name)` cũng không tự bảo đảm behavior nghiệp vụ đúng nếu API lẽ ra phải **xử lý** trường hợp không tìm thấy dữ liệu.

## 24. Chọn chính sách trong IDE, build và CI

Một quy trình nhiều tầng giúp xử lý cảnh báo đúng lúc:

| Tầng | Mục tiêu | Cách áp dụng ba lựa chọn |
| --- | --- | --- |
| **IDE** | Phản hồi nhanh tại vị trí code đang viết | Đọc rule, xem flow, sửa bug rõ ràng; báo thiếu model nếu IDE hiểu sai annotation |
| **Build** | Bảo vệ các hợp đồng kỹ thuật và quy tắc đã ổn định | Fail những vi phạm có độ tin cậy cao; không sửa code để chiều theo rule sai |
| **CI/SAST** | Theo dõi xuyên module, dependency, taint và phát hiện mới | Triage theo risk/confidence; sửa root cause; cập nhật model có regression test; waiver có chủ |
| **Security review** | Đánh giá hậu quả khi source tới sink, quyền truy cập và deployment | Không suppress rủi ro cao chỉ vì chưa tái hiện; cần bằng chứng hoặc quyết định risk acceptance có thẩm quyền |
| **Tech debt review** | Đánh giá smell/style/metric và tồn đọng cũ | Refactor theo thay đổi và giá trị; baseline không được gắn nhãn “đã sửa” |

Những công cụ Java như PMD, SpotBugs, Error Prone và các SAST engine chuyên sâu có **cách định nghĩa rule, config, model và suppression khác nhau**. Vì vậy, một quy trình chuẩn nên giữ nguyên **ý tưởng và tiêu chí**, sau đó chuyển sang cú pháp/khả năng chính xác của tool đang dùng; không giả định một annotation sẽ hoạt động đồng nhất trong mọi engine.

### Quality gate dựa trên rủi ro

Một chính sách hợp lý có thể là:
- **Lỗi đã xác minh nghiêm trọng:** chặn phát hành cho đến khi được sửa hoặc có risk acceptance theo quy trình.
- **Cảnh báo mới có tác động cao nhưng chưa xác minh:** yêu cầu review với bằng chứng, không tự coi false positive.
- **False positive đã chứng minh:** ưu tiên sửa model/rule; nếu không thể, dùng suppression có chứng cứ.
- **Cảnh báo cũ ở baseline:** giữ hồ sơ và kế hoạch xử lý; không nhầm là resolved.
- **Style/smell/metric:** quyết định gate dựa trên giá trị bảo trì và chính sách nhóm, không đồng nhất với bug runtime.

**Đừng dùng “số cảnh báo bằng 0” làm định nghĩa duy nhất của chất lượng.** Một pipeline có thể đạt zero findings bằng cách tắt hết rule, nhưng không còn phát hiện được lỗi nào.

## 25. Thực hành quyết định: ba tình huống tổng hợp

### Tình huống 1: Bug thật trong mã Java

```java
static int average(int total, int count) {
    return total / count;
}
```

Hợp đồng cho phép `count == 0` và quy định phải ném `IllegalArgumentException` với thông điệp rõ ràng. Code thực tế ném `ArithmeticException` khi chia 0.

**Quyết định:** sửa root cause bằng guard `count == 0` trước phép chia, sau đó test đường 0 và đường hợp lệ. **Không** suppress divide-by-zero rule. Đây không chỉ là thay đổi loại exception tùy ý; nó đáp ứng **hợp đồng đã nêu**.

### Tình huống 2: Mô hình nullness thiếu

```java
static int countLetters(String text) {
    Objects.requireNonNull(text, "text");
    return text.length();
}
```

Tool cảnh báo ở `length()` vì không hiểu normal postcondition của `requireNonNull`, dù method không gán lại `text`.

**Quyết định:** nếu xác nhận được nguyên nhân, cải thiện summary/hợp đồng trong analyzer. Với null input, NPE vẫn xảy ra **tại guard**; kết luận đúng là **không có NPE do receiver null ở dòng `length()` trên đường tới nó**, không phải “phương thức không bao giờ ném NPE”.

### Tình huống 3: Ngoại lệ style có lý do

Một đoạn mã sinh từ schema cần giữ tên field để tương thích với một giao thức cũ. Rule naming convention của team báo vi phạm, nhưng đổi tên trong mã sinh không được áp dụng trực tiếp và có thể phá binding.

**Quyết định:** ưu tiên sửa generator/mapping nếu có thể; nếu chưa, dùng ngoại lệ hẹp cho **generated code** cụ thể, ghi generator version, chủ sở hữu và điều kiện rà soát. Không tắt naming rule cho mã ứng dụng thông thường.

### Bảng so sánh quyết định

| Tình huống | Vấn đề nằm ở đâu? | Lựa chọn chính | Dấu hiệu thành công |
| --- | --- | --- | --- |
| Chia 0 trái hợp đồng | Runtime behavior | Sửa code | Guard đúng, test hợp đồng pass, warning liên quan được xử lý |
| Guard đúng nhưng tool chưa hiểu | Model của analyzer | Điều chỉnh model | Ca an toàn hết báo, ca không guard vẫn báo |
| Tên trong mã sinh theo protocol | Ngoại lệ convention hợp lệ | Waiver hẹp hoặc sửa generator | Compatibility được giữ, code thường vẫn bị lint |

## 26. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Tool báo là code chắc chắn sai.” | Warning có thể là nguy cơ, heuristic hoặc xấp xỉ; phải xét chứng cứ và hợp đồng. |
| “Test pass tức warning false positive.” | Test chỉ bao phủ một số input/môi trường; có thể chưa chạm đường lỗi. |
| “Suppress đồng nghĩa đã sửa.” | Chỉ thay báo cáo, không thay hành vi. |
| “Mọi false positive đều cần sửa source.” | Nếu mã đúng nhưng model sai, sửa model thường thích hợp hơn. |
| “Điều chỉnh model để ít warning luôn tốt.” | Model quá mạnh có thể che lỗi thật, tạo false negative. |
| “Một annotation non-null là bằng chứng tuyệt đối.” | Phụ thuộc implementation, công cụ và runtime/framework. |
| “Không có exploit tái hiện nên cảnh báo security sai.” | Có thể chưa đủ input, môi trường hoặc quyền để tái hiện. |
| “Một waiver dùng mãi không sao.” | Mã, dependency, framework và contract thay đổi; ngoại lệ cần được rà soát. |
| “Cảnh báo cũ trong baseline đã giải quyết.” | Baseline chỉ phân loại theo thời điểm, không xóa rủi ro. |
| “Sau fix, tổng warning giảm là đủ.” | Cần giữ detection coverage, test và phạm vi scan không bị thu hẹp sai. |
| “Thêm guard ở mọi nơi luôn là fix tốt.” | Có thể giấu nguyên nhân, đổi contract hoặc phát sinh lỗi mới. |
| “Không thể cải thiện model thì cứ suppress tất cả.” | Giữ trạng thái unknown, giảm phạm vi ngoại lệ và ưu tiên rủi ro. |

## 27. Bài tập tự kiểm tra

**Bài 1 — Chọn hành động theo hợp đồng**

```java
static int size(String value) {
    return value.length();
}
```

Hợp đồng nói `null` là hợp lệ và phải trả 0. Analyzer báo possible NPE. Chọn một trong ba hướng xử lý chính và giải thích.

**Bài 2 — Model sai sau guard**

```java
static int size(String value) {
    Objects.requireNonNull(value);
    return value.length();
}
```

Analyzer báo tại `length()` vì không biết `requireNonNull`. Hãy nêu một test an toàn và một test nguy hiểm để kiểm tra model mới.

**Bài 3 — Chuyển quyền sở hữu tài nguyên**

Một phương thức `open()` trả về `InputStream` do caller có trách nhiệm đóng, nhưng tool báo leak vì không thấy `close()` trong `open()`. Nên sửa code bằng cách đóng trước `return` không? Vì sao?

**Bài 4 — Ngoại lệ naming**

Một file Java được sinh tự động có các tên trường bắt buộc theo schema bên ngoài. Nhóm muốn giữ rule naming cho source tự viết. Hãy đề xuất phạm vi waiver và ba trường thông tin cần lưu.

**Bài 5 — SAT chưa phải kết luận runtime**

Symbolic executor sinh input khiến path constraint dẫn tới division-by-zero và solver trả SAT, nhưng chưa có replay. Có thể đánh dấu “confirmed defect” ngay không? Cần bổ sung những gì?

**Bài 6 — Severity và confidence**

Một scanner báo SQL injection severity High chỉ vì thấy `Statement.executeQuery(sql)`. Trong phương thức, `sql` là literal cố định và không thể bị thay đổi theo mọi đường được mô hình hóa. Quyết định nào phù hợp nếu chứng minh này đúng? Vì sao không sửa bằng prepared statement chỉ để dập warning trong mọi trường hợp?

**Bài 7 — Suppress rộng gây hậu quả**

Một nhóm tắt toàn bộ rule nullness vì một cảnh báo giả. Điều gì có thể xảy ra khi sau đó có một NPE thực ở module khác? Cách làm nào tốt hơn?

**Bài 8 — Application và library khác nhau**

Helper truy cập mảng không tự guard nhưng mọi caller của ứng dụng đang xét đều guard; helper lại nằm trong một thư viện public. Có thể dùng một waiver “không ai gọi sai” cho mọi client không?

**Bài 9 — Kiểm tra lại sau model correction**

Sau khi thêm library summary, số cảnh báo giảm 70%. Những kiểm tra nào giúp biết model tốt hơn thay vì analyzer đã bỏ sót lỗi?

**Bài 10 — Đọc một hồ sơ triage**

Một finding được đánh dấu “false positive” với lý do duy nhất “chưa thấy lỗi trong production 6 tháng”. Bạn có đồng ý không? Nêu loại bằng chứng còn thiếu.

**Bài 11 — Kết hợp hai sửa đổi**

Repository được annotation `@NonNull` nhưng có nhánh `return null`; caller dùng `result.length()` không guard. Analyzer tin annotation nên không báo. Cần xem xét những sửa đổi nào?

**Bài 12 — Chọn quality gate**

CI có 40 naming warnings cũ, 1 SQL injection mới có trace source–sink khả thi và 3 nullness findings còn unknown. Hãy đề xuất thứ tự xử lý, không đánh đồng các loại cảnh báo.

### Gợi ý đáp án

1. **Sửa nguyên nhân**: xử lý `null` để trả 0 và thêm test cả null/non-null. Hợp đồng cho phép null nên không thể chỉ suppress.
2. Ca an toàn: guard rồi dereference phải không báo **tại dereference**. Ca nguy hiểm: `value.length()` **trước guard** với đầu vào có thể null vẫn phải báo.
3. **Không.** Đóng trước `return` phá hợp đồng trả stream dùng được. Nên cải thiện mô hình ownership transfer; khi chưa hỗ trợ, dùng waiver hẹp có dẫn chứng.
4. Giới hạn theo file/khối generated code và finding liên quan, giữ rule ở mã thường. Lưu reason, generator/schema version, owner và điều kiện review.
5. **Chưa.** SAT mới là kết quả solver theo mô hình; cần kiểm tra ngữ nghĩa Java, khả năng tới path, replay nếu có thể, và so với hợp đồng để phân loại bug.
6. Nếu đã chứng minh không có đường taint tới sink trong phạm vi, đây là **false positive của rule quá rộng**; sửa rule/model, sau đó cân nhắc waiver hẹp nếu cần. Prepared statement hữu ích khi có tham số giá trị, nhưng thay code vô điều kiện không giải quyết nguyên nhân rule hiểu sai.
7. Rule tắt sẽ bỏ sót NPE mới (**false negative trong báo cáo**). Nên sửa model hoặc suppress duy nhất finding sai, kèm test rule còn hoạt động ở nơi khác.
8. **Không.** Bảo đảm cho application closed-world không đủ cho client public/open-world. Cần đặc tả và kiểm tra precondition hoặc giữ cảnh báo cho thư viện.
9. Dùng positive/negative regression samples, kiểm tra classpath/module/roots/rule config, path coverage, security source–sink và model version; số cảnh báo giảm không đủ.
10. **Không.** Chưa quan sát được không chứng minh bất khả thi. Cần đường CFG, contract, entrypoint, input constraints, alias/callback và bằng chứng mô hình hoặc test có liên quan.
11. Cần sửa **hợp đồng và implementation/caller** để hành vi khớp; analyzer cũng nên kiểm tra implementation vi phạm annotation và không tin summary sai vô điều kiện. Không chỉ suppress.
12. Ưu tiên xác minh/sửa SQL injection có trace khả thi; phân loại và điều tra 3 finding nullness unknown theo rủi ro; đưa naming warnings cũ vào baseline có kế hoạch chuẩn hóa, không đánh dấu là bug đã sửa.

**Ghi nhớ:** Quyết định sau một cảnh báo phân tích tĩnh phải dựa trên **ngữ nghĩa và chứng cứ**. **Sửa nguyên nhân** khi chương trình vi phạm hợp đồng; **điều chỉnh mô hình** khi analyzer hiểu sai hoặc thiếu hành vi thực; **chấp nhận ngoại lệ có chứng cứ** khi finding không phù hợp hoặc rủi ro được quản lý, với phạm vi hẹp, owner và thời điểm rà soát. Quan trọng hơn số lượng warning là: **các lỗi thật đã được loại bỏ, model còn phát hiện được lỗi tương tự, và mọi ngoại lệ đều có thể giải thích/kiểm toán** trong IDE, build và CI.
