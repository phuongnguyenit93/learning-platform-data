# Đọc ví dụ vi phạm, ví dụ hợp lệ và điều kiện áp dụng của một luật

## Mục tiêu học tập

Tài liệu về một quy tắc phân tích tĩnh thường đi kèm hai đoạn mã: **ví dụ vi phạm** (*noncompliant/violating example*) và **ví dụ hợp lệ** (*compliant example*). Chúng giúp nhận diện mẫu lỗi, nhưng **không phải toàn bộ định nghĩa của luật**. Muốn áp dụng chính xác cho Java thực tế, phải đọc thêm *phạm vi loại mã*, *hợp đồng API*, *điều kiện đường đi*, *ngoại lệ*, *quyền sở hữu dữ liệu/tài nguyên* và *giới hạn mà analyzer có thể chứng minh*.

Bài thuộc chương **Luật và mẫu lỗi** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, với mục tiêu hiểu phân tích tĩnh trên mã nguồn và bytecode Java, từ CFG và luồng dữ liệu đến diễn giải trừu tượng, phát hiện lỗi/bảo mật, xử lý false positive và đưa rule vào IDE, build, CI.

Sau bài học, bạn có thể:

1. Đọc một rule như một **hợp đồng có điều kiện** thay vì học thuộc một mẫu cú pháp.
2. Phân tích ví dụ vi phạm theo **đường thực thi gây lỗi** và ví dụ hợp lệ theo **bất biến bảo vệ**.
3. Xác định đúng **khi nào rule áp dụng**, khi nào trường hợp nằm ngoài phạm vi, khi nào công cụ không đủ bằng chứng để kết luận.
4. Nhận diện các yếu tố làm thay đổi kết quả: thứ tự lệnh, nhánh ngoại lệ, alias, method summary, ownership, taint source/sink và cấu hình.
5. Phân biệt **true positive**, **false positive**, **false negative** và **chưa được phân tích/không kết luận**.
6. Tạo checklist và bộ ca kiểm thử để đánh giá một cảnh báo rule Java trong IDE, build và CI.

## 1. Đừng nhầm “mẫu trong tài liệu” với “điều kiện kích hoạt luật”

Giả sử tài liệu của một công cụ viết:

> Resource opened but not closed.

Rồi đưa một ví dụ `BufferedReader` không được đóng. Không thể từ đó suy ra luật đơn giản là “hễ thấy `newBufferedReader` mà không có chữ `close` ở cùng phương thức thì báo lỗi”.

Trên thực tế, kết luận phụ thuộc các câu hỏi:

- Tài nguyên đã **được tạo thành công** chưa?
- Phương thức này có **quyền và nghĩa vụ đóng** tài nguyên hay quyền sở hữu đã được chuyển đi?
- Có một **đường thoát bình thường hoặc ngoại lệ** nào mà tài nguyên không được đóng/chuyển giao không?
- Việc đóng có diễn ra **qua helper, wrapper hoặc try-with-resources** không?
- Analyzer có mô hình đúng API và có thấy đường gọi liên phương thức không?

Một ví dụ vi phạm trong tài liệu chỉ chứng minh **một trường hợp** thỏa điều kiện báo lỗi. Một ví dụ hợp lệ chứng minh **một cách** tránh hoặc xử lý vấn đề. Giữa hai ví dụ còn nhiều trường hợp có điều kiện áp dụng khác.

### 1.1. Khung đọc một rule đầy đủ

| Thành phần | Cần rút ra khi đọc | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Tên/ID/phiên bản** | Đúng quy tắc, triển khai và cấu hình nào? | Rule đã đổi ngữ nghĩa giữa hai phiên bản không? |
| **Mục đích** | Loại lỗi hoặc thuộc tính cần bảo đảm | Tránh NPE, leak hay SQL injection? |
| **Phạm vi** | Source, bytecode, file, class, method, kiểu dữ liệu/API | Rule chỉ xét kiểu resource đã biết hay mọi `AutoCloseable`? |
| **Tiền đề áp dụng** | Điều kiện phải có trước khi xét vi phạm | Tài nguyên có thuộc quyền đóng của caller? |
| **Điều kiện vi phạm** | Đường/thao tác nào phá hợp đồng | Có đường đi khả thi tới `readLine` rồi thoát không đóng? |
| **Ví dụ vi phạm** | Trường hợp cụ thể chứng minh vấn đề | Đầu vào nào tạo được đường lỗi? |
| **Ví dụ hợp lệ** | Cách thỏa hợp đồng trong phạm vi đã nêu | Sửa có bao phủ cả đường ngoại lệ không? |
| **Ngoại lệ và chuyển giao** | Trường hợp được chấp nhận dù trông giống mẫu lỗi | Trả resource cho caller có nghĩa vụ đóng có hợp lệ? |
| **Giới hạn phân tích** | Những gì tool không mô hình hóa hoặc không chứng minh được | Có phân tích xuyên method/alias/reflection không? |
| **Cách xử lý cảnh báo** | Sửa code, bổ sung hợp đồng, mô hình, review hay suppress | Có chứng cứ về một đường vi phạm thật không? |

**Severity không phải bằng chứng lỗi đã xảy ra.** Mức độ nghiêm trọng mô tả tác động/ưu tiên theo chính sách của tool; độ tin cậy (*confidence*) và tính khả thi của đường đi là các câu hỏi khác.

## 2. Quy tắc minh họa chính: tài nguyên có thể bị rò rỉ

Ta xây một **rule khái niệm** tên `RESOURCE_NOT_RELEASED` để tập trung vào cách đọc, không gán nó cho một sản phẩm hay ID rule thật. Ý định:

> Nếu một phương thức nhận quyền sở hữu tài nguyên cần đóng, không được rời khỏi phạm vi trách nhiệm trên một đường thực thi khả thi mà chưa thử đóng hoặc chưa chuyển quyền sở hữu hợp lệ.

Một mô tả logic giản lược:

```text
Vi phạm trên đường p nếu:
    acquired(r, p)
    AND callerOwns(r, p)
    AND exitsScope(p)
    AND NOT closedOrTransferredAsContracted(r, p)
```

Đây chỉ là **công thức giảng dạy**: một analyzer cụ thể có thể kiểm tra nghĩa vụ *must-close*, xác minh `close()` trên mọi đường, phân loại resource theo loại API hoặc hỗ trợ ownership annotation riêng.

### 2.1. Ví dụ vi phạm

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ResourceRuleExamples {
    private ResourceRuleExamples() {}

    // Ví dụ vi phạm: resource được mở nhưng không được đóng.
    public static String firstLineUnsafe(Path path) throws IOException {
        BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8);
        return reader.readLine();
    }
}
```

`Files.newBufferedReader` trả về một `BufferedReader` đang mở khi thành công; phía gọi thông thường chịu trách nhiệm đóng tài nguyên này. `readLine()` đọc dữ liệu chứ **không tự động đóng** reader. Khi phương thức trả về, tham chiếu cục bộ `reader` bị bỏ mà không có `close()` hoặc giao thức chuyển giao tài nguyên.

Phân tích từng đường:

| Đường đi | `newBufferedReader` | `readLine` | Có đóng reader? | Đánh giá |
| --- | --- | --- | --- | --- |
| Mở thất bại và ném ngoại lệ | Không trả reader thành công | Không chạy | Không có reader đã nhận quyền sở hữu | Không phải leak của reader này |
| Mở thành công; đọc thành công | Reader đã được cấp phát/mở | Trả dòng hoặc `null` ở EOF | **Không** | **Vi phạm** |
| Mở thành công; đọc ném `IOException` | Reader đã mở | Ném ngoại lệ | **Không** | **Vi phạm trên đường ngoại lệ** |

Không cần biết nội dung chính xác của file để nhận ra đường vi phạm bình thường. Nhưng khi tool báo, vẫn cần xem **API đang dùng có thực sự tạo tài nguyên phải đóng không**, caller có phải owner không, và đường reader rời phạm vi có hợp đồng gì.

### 2.2. Dựng CFG của ví dụ vi phạm

```mermaid
flowchart TD
    E([Entry]) --> O{"Files.newBufferedReader thành công?"}
    O -- "không; IOException" --> NO["Thoát; chưa nhận resource"]
    O -- "có: reader OPEN" --> R{"reader.readLine()"}
    R -- "normal" --> N["Return dòng; reader còn OPEN"]
    R -- "IOException" --> X["Thoát bằng exception; reader còn OPEN"]
    N --> V["Đường có nghĩa vụ đóng chưa được đáp ứng"]
    X --> V
```

**Điểm mấu chốt của luật:** nghĩa vụ bắt đầu sau khi phương thức **nhận được resource đang mở**. Rule không nên yêu cầu đóng một resource chưa hề được tạo thành công.

## 3. Ví dụ hợp lệ: try-with-resources

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class SafeResourceUsage {
    private SafeResourceUsage() {}

    public static String firstLine(Path path) throws IOException {
        try (BufferedReader reader =
                     Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            return reader.readLine();
        }
    }
}
```

`try-with-resources` được Java thiết kế để **gọi `close()` tự động** khi rời khối `try`, kể cả khi thân khối trả về hoặc ném ngoại lệ. Khi code được biên dịch, trình biên dịch sinh logic cleanup tương ứng; vì thế một analyzer trên bytecode có thể quan sát các đường đóng mà mã nguồn chỉ viết một từ khóa `try`.

| Đường | Reader mở thành công? | Có thực thi `close()` khi rời khối? | Kết luận |
| --- | --- | --- | --- |
| Mở thất bại | Không | Không cần đóng resource chưa nhận được | Không vi phạm |
| Đọc thành công và `return` | Có | **Có** | Hoàn thành nghĩa vụ gọi close |
| Đọc ném `IOException` | Có | **Có** khi thoát khối | Hoàn thành nghĩa vụ gọi close |
| `close()` tự ném ngoại lệ | Có | **Có thử gọi** | Cần xét hợp đồng và lỗi khi đóng; không phải “không hề đóng” |

**Phân biệt “thử gọi `close()`” và “đóng thành công”.** Nếu chính `close()` ném ngoại lệ, không thể từ cú pháp try-with-resources suy ra mọi tài nguyên ngoài JVM chắc chắn đã được giải phóng thành công. Nhưng với rule điển hình kiểm tra **đã gọi đóng trên mọi đường**, mẫu mã trên đáp ứng nghĩa vụ. Java còn có cơ chế **suppressed exceptions** khi cả thân `try` và `close` cùng ném lỗi.

### 3.1. Tại sao không chỉ thêm `close()` cuối phương thức?

```java
static String stillUnsafe(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    String line = reader.readLine(); // Có thể ném IOException.
    reader.close();                  // Bị bỏ qua nếu readLine ném.
    return line;
}
```

Đường đọc thành công có đóng, nhưng đường ngoại lệ giữa `readLine()` và `close()` vẫn bỏ qua cleanup. Một **ví dụ hợp lệ** phải xử lý các đường mà rule đang xét, không chỉ minh họa một lần chạy thành công.

Có thể dùng `finally`:

```java
static String usingFinally(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    try {
        return reader.readLine();
    } finally {
        reader.close();
    }
}
```

Với `AutoCloseable`/`Closeable`, `try-with-resources` thường ngắn gọn hơn và xử lý ngoại lệ khi đóng theo ngữ nghĩa chuẩn của Java. Đoạn `finally` trên minh họa ý nghĩa kiểm soát đường thoát, nhưng không đồng nhất hoàn toàn với cơ chế giữ *suppressed exceptions* của try-with-resources.

## 4. Điều kiện áp dụng: không phải mọi mã không gọi `close()` đều vi phạm

Một rule chỉ chính xác khi biết rõ **bên nào chịu trách nhiệm đóng**.

### 4.1. Chuyển quyền sở hữu cho caller

```java
static BufferedReader openForCaller(Path path) throws IOException {
    return Files.newBufferedReader(path);
}
```

Nếu hợp đồng API nói rõ **caller nhận reader và phải đóng**, việc trả resource chưa đóng ở đây là một **chuyển giao quyền sở hữu có chủ đích**, không nhất thiết là leak của phương thức `openForCaller`.

Caller thực hiện trách nhiệm của mình:

```java
static String load(Path path) throws IOException {
    try (BufferedReader reader = openForCaller(path)) {
        return reader.readLine();
    }
}
```

Tuy nhiên, **chỉ dùng lệnh `return` chưa chứng minh quyền sở hữu đã được quản lý an toàn trên toàn ứng dụng**. Cần có hợp đồng rõ ràng ở nơi nhận và đường cleanup thực tế. Một analyzer không hiểu chuyển quyền sở hữu có thể báo false positive tại `openForCaller`; ngược lại, analyzer mặc định “mọi return là chuyển giao an toàn” có thể bỏ sót leak tại caller.

### 4.2. Đối số resource thuộc quyền của caller

```java
static String readFromBorrowed(BufferedReader reader) throws IOException {
    return reader.readLine();
}
```

Ví dụ này **không tự động vi phạm** vì `readFromBorrowed` có thể chỉ **mượn** reader để đọc rồi trả quyền kiểm soát cho caller. Nếu hợp đồng là mượn tài nguyên, phương thức này **không nên tự đóng**: caller còn cần dùng nó sau khi lời gọi kết thúc.

Nhưng nếu API định nghĩa rõ là “nhận ownership rồi phải đóng”, cùng thân hàm trở thành vi phạm. Đó là lý do **mã nguồn giống nhau nhưng điều kiện áp dụng khác nhau** có thể cho kết luận khác nhau.

### 4.3. Không phải mọi `AutoCloseable` có chi phí rò rỉ giống nhau

Một số đối tượng triển khai `AutoCloseable` nhưng `close()` không có hiệu ứng quản lý tài nguyên đáng kể; một số API được framework quản lý vòng đời. Rule thực tế thường dựa vào danh sách API, summary hoặc giao ước framework thay vì mặc định mọi `AutoCloseable` đều tạo leak nghiêm trọng.

Ví dụ:

- **Reader mở file** có thể giữ handle hệ điều hành, cần đóng đúng vòng đời.
- **InputStream được framework cung cấp** có thể do framework sở hữu; đóng tự ý có thể phá giao thức.
- **Reader chỉ dùng dữ liệu trong bộ nhớ** có thể có semantics `close` ít nghiêm trọng hơn; không vì vậy mà được bỏ qua hợp đồng API.

**Không dùng `System.gc()` như giải pháp quản lý tài nguyên.** Garbage collector không cung cấp bảo đảm đóng file handle đúng thời điểm; resource ownership cần được thiết kế tường minh.

## 5. Quy trình đọc đủ ba phần: vi phạm – hợp lệ – điều kiện áp dụng

Đối với `RESOURCE_NOT_RELEASED`, ta có thể lập “hồ sơ rule” sau:

| Câu hỏi | Câu trả lời rút ra từ ví dụ |
| --- | --- |
| **Tài nguyên là gì?** | `BufferedReader` được mở từ file |
| **Khi nào nghĩa vụ bắt đầu?** | Sau khi `Files.newBufferedReader` trả reader đang mở |
| **Ai chịu trách nhiệm?** | Phương thức đang sở hữu reader, trừ khi hợp đồng chuyển giao rõ |
| **Thao tác nguy hiểm?** | Rời phạm vi khi resource còn mở và không được chuyển giao |
| **Đường vi phạm?** | `return` bình thường và đường `readLine` ném ngoại lệ ở bản unsafe |
| **Bất biến của ví dụ hợp lệ?** | Mọi đường rời `try` sau khi nhận reader đều cố gọi `close()` |
| **Trường hợp ngoại lệ hợp lệ?** | Trả resource cho caller theo hợp đồng ownership, hoặc mượn resource không sở hữu |
| **Thông tin analyzer cần?** | API acquisition, CFG/exception edges, lời gọi close/helper, alias và ownership |
| **Bằng chứng khi triage?** | Trace từ open đến exit; có hay không close/transfer trên đường thực |

### 5.1. Một sơ đồ quyết định có thể tái sử dụng

```mermaid
flowchart TD
    A["Gặp cảnh báo của rule"] --> B{"Code có thuộc phạm vi và API rule không?"}
    B -- "Không" --> N["Không áp dụng theo hợp đồng rule"]
    B -- "Có" --> C{"Tiền đề áp dụng có đúng?"}
    C -- "Không" --> N
    C -- "Có" --> D{"Có đường khả thi vi phạm postcondition?"}
    D -- "Có, có bằng chứng" --> V["True positive: sửa lỗi"]
    D -- "Không, chứng minh được" --> F["False positive nếu tool vẫn báo"]
    D -- "Chưa xác định" --> U["Unknown: xem mô hình, giới hạn, thêm bằng chứng"]
    V --> R["Thêm test/contract và kiểm tra hồi quy"]
    F --> R
    U --> R
```

Quy trình này áp dụng được cho nullness, resource leak, security taint, invariant và nhiều rule khác. Tên “true positive” ở đây dành cho trường hợp cảnh báo thực sự mô tả một **đường lỗi khả thi** theo hợp đồng và phạm vi đang được đánh giá, không chỉ vì công cụ in warning.

## 6. Phân biệt ba trường hợp “không bị coi là vi phạm”

Không có cảnh báo có thể bắt nguồn từ những lý do rất khác nhau:

| Trường hợp | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Compliant** | Code nằm trong phạm vi và **thỏa hợp đồng** | Reader đóng bằng try-with-resources trên các đường liên quan |
| **Not applicable** | Điều kiện tiên quyết/phạm vi rule không có | Method chỉ đọc reader **mượn** từ caller theo hợp đồng |
| **Not analyzed / inconclusive** | Tool chưa đủ dữ liệu, chưa chạy rule hoặc chưa kết luận | Callee chứa `close` không nằm trong call graph, hoặc job timeout |

Nếu rule không chạy vì package bị exclude, **đó không phải một chứng minh code hợp lệ**. Ngược lại, một đoạn mã hợp lệ vẫn có thể bị tool báo nếu mô hình của nó thiếu thông tin, tạo **false positive**.

Một ví dụ trong tài liệu công cụ có thể được ghi “Compliant Solution” vì đã sửa hợp đồng tại chỗ. Khi áp dụng vào dự án, phải bảo đảm **đầu vào và điều kiện xung quanh vẫn giống giả định của ví dụ**.

## 7. Bài tập đọc rule thứ hai: null dereference

Để thấy quy trình không phụ thuộc resource, xét một rule khái niệm `POSSIBLE_NULL_DEREFERENCE`:

> Tại một thao tác cần tham chiếu không null, báo nếu có đường thực thi khả thi đến thao tác đó với tham chiếu bằng `null`, theo phạm vi và mô hình được hỗ trợ.

### 7.1. Ví dụ vi phạm

```java
import java.util.Map;

static int lookupLengthUnsafe(Map<String, String> names, String key) {
    String name = names.get(key);
    return name.length();
}
```

Với `names = Map.of()` và `key = "missing"`, `Map.get` trả `null` rồi `name.length()` ném `NullPointerException`. Ta giả định `names` khác null để tập trung vào **kết quả `get`**; nếu `names == null`, lỗi có thể xảy ra sớm hơn.

| Yếu tố rule | Trong ví dụ |
| --- | --- |
| **Nguồn có thể null** | Giá trị trả về từ `Map.get(key)` |
| **Sink đòi non-null** | `name.length()` |
| **Điều kiện đường lỗi** | Key không có mapping hoặc mapping tới null |
| **Phản ví dụ thực** | `Map.of()` và key `"missing"` |
| **Nguyên nhân** | Không kiểm tra kết quả `get` trước dereference |

### 7.2. Ví dụ hợp lệ

```java
static int lookupLength(Map<String, String> names, String key) {
    String name = names.get(key);
    if (name == null) {
        return 0;
    }
    return name.length();
}
```

Tại dòng `return name.length()`, nhánh `name == null` đã thoát, nên đường còn lại có `name != null`. Một analyzer *flow-sensitive* với guard tương ứng có thể suy ra `NON_NULL`.

**Điều kiện áp dụng thay đổi thế nào?**

- Nếu API có tiền điều kiện `names != null`, caller phải thỏa hợp đồng; nếu muốn phương thức tự bảo vệ, cần thêm `Objects.requireNonNull(names)` hoặc hành vi null thích hợp.
- Nếu `Map.get` **được chứng minh** trả non-null cho key này trên tất cả đường tới sink, warning có thể là false positive dù mã không có guard tại chỗ.
- Nếu getter được **gọi lại hai lần** thay vì dùng local `name`, lần gọi sau có thể trả giá trị khác tùy dữ liệu/side effect/đồng thời; một guard trên lần gọi trước không tự bảo vệ lần sau.
- Nếu analyzer thiếu mô hình `Map.get` hoặc không giữ quan hệ giữa nhánh và giá trị, kết luận có thể là *maybe null* hoặc *unknown*.

### 7.3. Một đoạn trông giống hợp lệ nhưng vẫn sai

```java
static int wrongGuard(Map<String, String> names, String key) {
    String name = names.get(key);
    if (name != null || name.length() > 0) {
        return name.length();
    }
    return 0;
}
```

Khi `name == null`, vế trái của `||` là `false`, nên Java **đánh giá vế phải** `name.length() > 0` và ném NPE. Không thể kết luận guard “có kiểm tra null” là hợp lệ nếu **toán tử và thứ tự đánh giá** sai.

Ngược lại, sửa thành `name != null && name.length() > 0` đảm bảo không gọi `length` ở vế phải khi null, nhưng cần xem có muốn trả 0 với chuỗi rỗng hay không: **đúng về null safety không tự chứng minh đúng nghiệp vụ**.

## 8. Bài tập đọc rule thứ ba: dữ liệu không tin cậy đi tới SQL

Một rule bảo mật thường có **tiền đề về nguồn dữ liệu** phức tạp hơn các rule cục bộ. Ta dùng rule khái niệm `TAINTED_SQL_QUERY`:

> Nếu dữ liệu từ nguồn không tin cậy chảy vào phần **cú pháp SQL được thực thi** theo đường chưa được làm an toàn phù hợp, có nguy cơ SQL injection.

### 8.1. Ví dụ vi phạm với nguồn do caller cung cấp

Giả định `userInput` được lấy từ một tham số HTTP mà ứng dụng **không kiểm soát**:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

static void queryUnsafe(Connection connection, String userInput)
        throws SQLException {
    String sql =
            "SELECT id FROM accounts WHERE owner = '" + userInput + "'";
    try (Statement statement = connection.createStatement();
         ResultSet results = statement.executeQuery(sql)) {
        while (results.next()) {
            System.out.println(results.getLong("id"));
        }
    }
}
```

Ở đây, rủi ro không đến từ việc thiếu `close()` vì mã đã dùng try-with-resources. Rủi ro là **dữ liệu có thể điều khiển phần cú pháp SQL** khi ghép chuỗi trước khi thực thi.

Một rule theo dõi taint cần xác định:

```text
Source: tham số HTTP không tin cậy -> userInput
Propagation: userInput -> phép ghép chuỗi -> sql
Sink: Statement.executeQuery(sql)
Safety condition: giá trị không được trộn trực tiếp vào cú pháp SQL
```

Việc `queryUnsafe` chỉ nhận một tham số `String` **chưa tự chứng minh nó đến từ HTTP**. Nếu analyzer không biết đường caller, rule có thể không áp dụng hoặc chỉ báo theo cấu hình giả định đầu vào. Đây là khác biệt giữa **điều kiện áp dụng** và **mẫu cú pháp trông nguy hiểm**.

### 8.2. Ví dụ hợp lệ với truy vấn tham số hóa

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void querySafe(Connection connection, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM accounts WHERE owner = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, userInput);
        try (ResultSet results = statement.executeQuery()) {
            while (results.next()) {
                System.out.println(results.getLong("id"));
            }
        }
    }
}
```

`PreparedStatement` truyền `userInput` như **giá trị tham số** thay vì ghép vào cú pháp SQL. Với cách dùng chuẩn của JDBC và driver đúng, đầu vào không làm biến đổi cấu trúc câu truy vấn qua vị trí tham số đó.

**Điều kiện áp dụng quan trọng:**

- Placeholder `?` dùng cho **giá trị dữ liệu**, không thể tùy tiện thay thế tên bảng/cột hay cấu trúc SQL; identifier động cần thiết kế allowlist thích hợp.
- Dùng `PreparedStatement` nhưng vẫn **nối dữ liệu không tin cậy vào chuỗi SQL trước khi prepare** thì còn nguy cơ.
- “Đầu vào không tin cậy” và “đã được xử lý an toàn cho sink cụ thể” phải được mô hình hóa; một hàm xóa khoảng trắng hoặc thay ký tự bất kỳ không mặc nhiên là sanitizer SQL.
- Rule có thể bị giới hạn bởi call graph, framework, query builder hoặc mô hình thư viện; thiếu cảnh báo không tự là bằng chứng không có SQL injection.

### 8.3. Cùng cú pháp, khác bối cảnh

Nếu một phương thức chỉ dùng **literal SQL hằng** và không ghép dữ liệu người dùng hay dữ liệu đã bị taint, một rule *taint-to-SQL* sẽ không có **nguồn taint khả thi** cho đường đó. Nhưng một rule khác như *query performance* hoặc *SQL correctness* vẫn có thể kiểm tra; “không áp dụng rule A” không nghĩa “mọi rule đều an toàn”.

## 9. So sánh điều kiện áp dụng giữa các họ rule

| Họ rule | Tiền đề | Vi phạm cốt lõi | Ví dụ hợp lệ cần bảo đảm |
| --- | --- | --- | --- |
| **Nullness** | Giá trị có thể null và sẽ bị dereference | Có đường tới sink khi ref null | Guard/contract bảo đảm non-null tại sink |
| **Resource lifecycle** | Tài nguyên đã nhận và thuộc quyền đóng của phạm vi | Có đường thoát không đóng/chuyển giao | Đóng trên các đường liên quan hoặc chuyển ownership đúng |
| **Taint/security** | Có source không tin cậy và đường tới sink | Dữ liệu đi tới sink không qua xử lý an toàn phù hợp | Tham số hóa hoặc sanitizer đúng cho sink |
| **Array bounds** | Có truy cập mảng tại một chỉ số | `index < 0` hoặc `index >= length` trên đường khả thi | Guard `0 <= index < length`, array không null |
| **Numeric range** | Toán tử hoặc API có tiền điều kiện số học | Mẫu số 0, size âm, overflow, sai miền | Chứng minh khoảng giá trị phù hợp kiểu Java |
| **Lock discipline** | Field/trạng thái có giao thức lock | Có đường đọc/ghi không giữ lock đúng | Cùng lock hoặc giao thức đồng bộ tương đương được chứng minh |
| **Ignored result/purity** | Method có kết quả quan trọng và không có side effect mong muốn | Bỏ kết quả mà logic cần giữ | Sử dụng kết quả hoặc chứng minh việc bỏ có chủ đích/hợp đồng phù hợp |

Một số rule chỉ cần kiểm tra **một phương thức**; một số bắt buộc theo dõi nhiều phương thức, heap, alias hoặc môi trường. Đừng áp dụng cùng một checklist kỹ thuật cho mọi họ rule: trước hết đọc **thuộc tính cần chứng minh**.

### 9.1. Ví dụ nhỏ về “kết quả bị bỏ qua”

```java
static String normalizedWrong(String input) {
    input.trim(); // String là immutable; kết quả trim bị bỏ.
    return input;
}

static String normalizedRight(String input) {
    return input.trim();
}
```

Với `input="  abc  "`, bản đầu trả chuỗi còn khoảng trắng, bản sau trả `"abc"`. Ví dụ này giả định `input != null`; nếu `input == null`, cả hai bản đều có nguy cơ NPE.

Rule kiểm tra **bỏ kết quả của method thuần/tạo kết quả mới** có thể phát hiện đoạn `input.trim()`. Nhưng một lời gọi `void` có side effect, chẳng hạn ghi log hoặc `list.add(value)`, không cùng loại. **Điều kiện áp dụng gồm ngữ nghĩa API** chứ không chỉ cú pháp “gọi method mà không gán vào biến”.

## 10. Tìm đúng đường vi phạm: từ mã nguồn tới CFG và trạng thái

Một cách đọc có hệ thống là viết bốn mệnh đề:

```text
Entry conditions:     những gì đúng khi bắt đầu đường đang xét
Path conditions:      những guard cần đúng để đi tới sink
Program state:        dữ liệu, alias, ownership, heap, lock đang như thế nào
Violation condition:  yêu cầu an toàn nào bị phá tại sink/exit
```

Với resource:

```text
Entry: path hợp lệ và mở file thành công
Path: readLine trả về bình thường
State: reader=OPEN, owner=firstLineUnsafe, không chuyển giao
Violation: method exit với resource vẫn OPEN
```

Với nullness:

```text
Entry: names=Map.of(), key="missing"
Path: Map.get trả null
State: name=NULL
Violation: gọi name.length()
```

Với taint:

```text
Entry: userInput đến từ nguồn HTTP không tin cậy
Path: input được ghép trực tiếp vào SQL
State: chuỗi SQL có phần cú pháp chịu ảnh hưởng input
Violation: Statement.executeQuery nhận SQL ghép chuỗi
```

### 10.1. Điều kiện nào là **thật**, điều kiện nào do công cụ xấp xỉ?

Analyzer có thể gộp các nhánh:

```java
static int example(boolean enabled) {
    String name;
    boolean canRead;
    if (enabled) {
        name = "ok";
        canRead = true;
    } else {
        name = null;
        canRead = false;
    }
    return canRead ? name.length() : 0;
}
```

Hai cặp thực là `(canRead=true,name=NON_NULL)` và `(canRead=false,name=NULL)`. Một miền độc lập có thể giữ `canRead∈{true,false}` và `name∈{NULL,NON_NULL}`, từ đó tạo **trạng thái giả** `(true,NULL)` và báo NPE. Nếu kiểm tra toàn bộ đường của ví dụ thì không có nhánh nào dereference null. Đó là cơ chế điển hình của **false positive** do mất tương quan.

Ngược lại, nếu một rule không mô hình hóa `Map.get` có thể trả null và khẳng định non-null sai, nó có thể bỏ sót lỗi thật (**false negative**).

**Báo cáo có đường trace không đồng nghĩa trace khả thi.** Cần kiểm tra các ràng buộc trên đường đó có thể đồng thời đúng theo ngữ nghĩa Java hay chỉ là tổ hợp sinh từ over-approximation.

### 10.2. Mô hình trong source và bytecode có thể khác nhau

Rule AST có thể nhận diện mẫu `try-with-resources`, `&&`/`||` hoặc lời gọi method. Rule bytecode có thể nhìn thấy:

- Các nhánh CFG do compiler sinh.
- Logic `close()` trong `finally` từ try-with-resources.
- Auto-unboxing/boxing, lời gọi `invokevirtual`, `invokeinterface`.
- Các đường ngoại lệ và điều kiện kết thúc phương thức.

Không nên đánh giá một cảnh báo bytecode chỉ từ việc **không nhìn thấy từ khóa `close` trong source**: compiler và analyzer có thể đã biểu diễn cleanup theo cách khác. Ngược lại, một analyzer không có mô hình ownership vẫn có thể nhầm resource thoát qua `return`.

## 11. False positive, false negative và “chưa kết luận”

Hãy phân biệt:

| Kết quả | Diễn giải chính xác | Ví dụ |
| --- | --- | --- |
| **True positive** | Có đường vi phạm khả thi theo hợp đồng mà rule mô tả | Reader được mở rồi thoát không đóng; `Map.get` trả null rồi gọi `length()` |
| **False positive** | Analyzer cảnh báo nhưng đường vi phạm không khả thi/không thuộc điều kiện áp dụng | Reader đã chuyển ownership đúng nhưng tool coi như leak; trạng thái null giả do join |
| **False negative** | Có vi phạm thực nhưng analyzer không báo trong phạm vi kỳ vọng | Summary sai khẳng định helper đã đóng resource |
| **Unknown / inconclusive** | Chưa có bằng chứng đủ để kết luận lỗi hay an toàn | Solver timeout, thiếu mô hình external method |
| **Not analyzed** | Rule không chạy hoặc phần code bị exclude | File không nằm trong build/profile đang quét |

Điểm cần tránh: **không có cảnh báo không chứng minh code hợp lệ** khi rule không chạy, không bao phủ đường liên quan, hoặc mô hình thiếu phần quan trọng. Tương tự, **cảnh báo ở một rule về best practice không nhất thiết mô tả một exception runtime**: nó có thể chỉ ra nguy cơ chất lượng hoặc hợp đồng chưa rõ.

### 11.1. Một phản chứng về false positive cần có gì?

Ví dụ tool báo resource leak tại `openForCaller`. Lời giải thích “tôi biết code đúng” là chưa đủ. Một bằng chứng tốt gồm:

1. **API contract:** method trả resource và chuyển quyền đóng cho caller.
2. **Đường dữ liệu:** return value được caller nhận; không mất tham chiếu trước khi transfer.
3. **Caller cleanup:** trong trường hợp sử dụng liên quan, caller có `try-with-resources` hoặc cleanup tương đương.
4. **Mô hình của rule:** tool chưa theo dõi ownership transfer hoặc phần caller bị ngoài scope.
5. **Giới hạn kết luận:** chỉ khẳng định đường đã phân tích; có caller khác không đóng thì vẫn có lỗi toàn hệ thống.

Nếu thiếu bước (5), một suppression tại callee có thể che một leak ở các nơi sử dụng khác.

### 11.2. Một đường true positive cần kiểm chứng gì?

Với `firstLineUnsafe`:

1. `newBufferedReader` mở thành công.
2. `reader` không được transfer mà chỉ dùng để đọc.
3. Sau khi đọc, phương thức trả về hoặc ném; không gọi close.
4. Đường tồn tại trong chương trình, không bị guard/throw trước acquisition loại bỏ.
5. Vi phạm đúng yêu cầu lifecycle của resource theo hợp đồng API.

Không cần một con số file descriptor bị rò cụ thể trong production để thấy đường vi phạm; ngược lại, kiểm thử nhỏ cũng không thể chứng minh **mọi** nguồn tài nguyên đều được quản lý an toàn.

## 12. Một bộ kiểm thử nhỏ để kiểm chứng hợp đồng đóng tài nguyên

Test đơn vị khó quan sát trực tiếp mọi file handle của hệ điều hành. Ta có thể dùng một resource **theo dõi việc gọi `close`** để minh họa hành vi trên đường bình thường và ngoại lệ.

```java
import java.util.function.Supplier;

final class ResourceContractProbe {
    static final class Probe implements AutoCloseable {
        boolean closed;
        final boolean failOnRead;

        Probe(boolean failOnRead) {
            this.failOnRead = failOnRead;
        }

        String read() {
            if (failOnRead) {
                throw new IllegalStateException("read failed");
            }
            return "ok";
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    // Hợp đồng minh họa: factory tạo resource và phương thức nhận ownership.
    static String unsafe(Supplier<Probe> factory) {
        Probe probe = factory.get();
        return probe.read(); // Không gọi close sau khi nhận ownership.
    }

    static String safe(Supplier<Probe> factory) {
        try (Probe probe = factory.get()) {
            return probe.read();
        }
    }
}
```

JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ResourceRuleTest {
    @Test
    void missingCleanupOnNormalExit() {
        var probe = new ResourceContractProbe.Probe(false);
        assertEquals("ok", ResourceContractProbe.unsafe(() -> probe));
        assertFalse(probe.closed); // Tại thời điểm trả về, close chưa được gọi.
    }

    @Test
    void tryWithResourcesClosesOnNormalExit() {
        var probe = new ResourceContractProbe.Probe(false);
        assertEquals("ok", ResourceContractProbe.safe(() -> probe));
        assertTrue(probe.closed);
    }

    @Test
    void tryWithResourcesClosesOnExceptionalExit() {
        var probe = new ResourceContractProbe.Probe(true);
        assertThrows(IllegalStateException.class,
                () -> ResourceContractProbe.safe(() -> probe));
        assertTrue(probe.closed);
    }

    @Test
    void unprotectedReadFailureSkipsClose() {
        var probe = new ResourceContractProbe.Probe(true);
        assertThrows(IllegalStateException.class,
                () -> ResourceContractProbe.unsafe(() -> probe));
        assertFalse(probe.closed);
    }
}
```

Test kiểm tra **việc gọi `close()` trong một mô hình có kiểm soát**, không thay thế static analysis đối với mọi loại tài nguyên. Mẫu `Supplier<Probe>` chỉ mô phỏng hợp đồng factory **chuyển ownership cho bên gọi**; nếu factory thực tế trả resource cho mượn, không được tự áp dụng kết luận đó.

Đoạn code dùng `var` trong test (Java 10+). Có thể thay bằng kiểu `ResourceContractProbe.Probe` nếu dự án dùng Java thấp hơn. Bài học này chỉ soạn mã minh họa, **không chạy JUnit, build hoặc Content QA**.

## 13. Dùng ma trận ca kiểm tra thay cho một cặp ví dụ duy nhất

Để hiểu điều kiện áp dụng, hãy biến tài liệu rule thành **ma trận kiểm thử** gồm cả trường hợp dương, âm và ngoại lệ:

| Ca | Ngữ cảnh | Kỳ vọng với rule resource khái niệm | Điều cần chứng minh |
| --- | --- | --- | --- |
| A | Mở reader, đọc rồi return, không close | **Vi phạm** | Có đường reader OPEN khi exit |
| B | Mở reader, đọc ném exception, không close | **Vi phạm** | Exception edge bỏ qua cleanup |
| C | Try-with-resources, return bình thường | **Hợp lệ** | Close được gọi khi rời block |
| D | Try-with-resources, thân block ném exception | **Hợp lệ về nghĩa vụ gọi close** | Close vẫn được thử gọi |
| E | Mở thất bại, không nhận reader | **Không phát sinh nghĩa vụ cho reader này** | Acquisition chưa thành công |
| F | Trả reader cho caller nhận ownership | **Có thể hợp lệ** | Hợp đồng transfer và caller xử lý |
| G | Method chỉ đọc reader mượn từ caller | **Không tự động áp dụng nghĩa vụ đóng** | Caller vẫn giữ quyền ownership |
| H | Đóng qua helper hoặc wrapper | **Phụ thuộc semantics** | Helper thực sự đóng cùng resource |
| I | Method có nhiều đường `return`/`throw` | **Phải kiểm tra từng đường** | Không đường nào bỏ sót nghĩa vụ |
| J | Tài nguyên ngoài phạm vi/mô hình analyzer | **Chưa kết luận** | Không nhầm với chứng minh hợp lệ |

Cách viết bộ ca này giúp nhận ra **rule đang kiểm tra điều gì** và chỗ nào chỉ là giả định của công cụ. Khi cấu hình/analyzer được nâng phiên bản, có thể dùng các ca đại diện để kiểm tra thay đổi về khả năng phát hiện và false positive.

### 13.1. Đọc kết quả của nhiều công cụ

Ví dụ một công cụ AST có thể nhận ra try-with-resources nhưng không theo ownership transfer qua callback. Một công cụ bytecode có thể theo được đường cleanup sau biên dịch nhưng chỉ hiểu một tập API nhất định. Một công cụ liên phương thức có thể phân tích helper `closeReader(reader)`, trong khi công cụ nội bộ phương thức chỉ nhìn thấy lệnh gọi không có summary.

**Đừng giả định tất cả công cụ phải đưa ra cùng kết quả.** Cần kiểm tra loại rule, classpath, độ sâu gọi hàm, mô hình thư viện, phiên bản JDK và thông tin mà mỗi công cụ thực sự sử dụng.

## 14. Quy trình triage trong IDE, build và CI

Khi gặp cảnh báo trên code thật:

1. **Đọc đúng rule ID và phiên bản.** Tìm mô tả chính thức của chính rule được kích hoạt, không suy từ một rule khác có tên gần giống.
2. **Chép điều kiện áp dụng thành câu kiểm chứng.** “Resource đã được nhận, mình là owner, và có đường exit chưa close/transfer?” thay vì chỉ “file này thiếu close”.
3. **Xác định phạm vi và artifact.** Phân tích source hay bytecode? JAR và classpath nào đang được quét? Method có nằm trong module đang bật rule?
4. **Dựng CFG rút gọn.** Đánh dấu acquisition, guards, returns, throws, các khối `try/catch/finally`, call site và sink/exit.
5. **Đánh dấu trạng thái theo đường.** Resource `OPEN/CLOSED/TRANSFERRED`; tham chiếu `NULL/NON_NULL`; taint `TRUSTED/UNTRUSTED` tùy rule.
6. **Kiểm tra alias và liên phương thức.** Lệnh đóng có nằm trong helper? Nhiều tham chiếu có trỏ cùng tài nguyên không? Call graph có bỏ đích nào không?
7. **Tìm phản ví dụ hoặc phản chứng.** Có một đường vi phạm thật không, hay điều kiện cảnh báo chỉ tồn tại do phép join/mô hình thiếu thông tin?
8. **Sửa theo hợp đồng.** Dùng try-with-resources, guard non-null, truy vấn tham số hóa hoặc hình thức đúng của từng rule; tránh “đổi code để tắt warning” mà đổi sai hành vi nghiệp vụ.
9. **Thêm kiểm thử biên phù hợp.** Ưu tiên cả đường bình thường lẫn ngoại lệ; test không thay thế bằng chứng trên mọi đường nhưng giúp ngăn hồi quy.
10. **Lưu quyết định và kiểm tra lại.** Ghi rule ID, đường dữ liệu, phạm vi, commit, kết quả đã chứng minh và lý do suppression nếu có.

### Một mẫu ghi chú review hữu ích

```text
Rule: RESOURCE_NOT_RELEASED (minh họa, không phải ID của sản phẩm)
Location: firstLineUnsafe(Path)
Acquisition: Files.newBufferedReader
Ownership: phương thức nhận và giữ reader
Exit paths: normal return; readLine throws IOException
Cleanup on those paths: none
Conclusion: đường vi phạm khả thi theo hợp đồng lifecycle
Fix: try-with-resources
Regression: normal return + exceptional exit
Validation scope: ví dụ Java được mô tả; chưa chạy analyzer cụ thể
```

Trong CI, một issue đã được sửa nên được đối chiếu với **cùng phạm vi quét**, không chỉ so sánh số lượng warning. Nếu issue biến mất vì exclude file hoặc timeout, không thể ghi “đã fix”.

### Khi nào suppress phù hợp?

Chỉ cân nhắc suppression có phạm vi nhỏ sau khi xác minh **rule không áp dụng, analyzer hiểu sai hợp đồng hoặc có phản chứng rõ ràng**. Lời ghi chú cần chỉ ra *vì sao* đường vi phạm không thể xảy ra và *giới hạn* của kết luận.

Không suppress một cảnh báo resource leak chỉ vì “GC sẽ dọn” hoặc một cảnh báo SQL injection chỉ vì “chưa có dữ liệu nguy hiểm trong test”. Những lập luận đó không chứng minh điều kiện an toàn của rule.

## 15. Tự kiểm tra

**Câu 1.** Một rule resource leak có thể định nghĩa chỉ bằng câu “không có `close()` ở cùng phương thức” không?

**Đáp án:** Không. Cần xét acquisition, ownership, đường thoát, cleanup trong helper/try-with-resources và khả năng chuyển quyền sở hữu.

**Câu 2.** Trong `firstLineUnsafe`, đường mở thành công nhưng `readLine` ném `IOException` có liên quan rule không?

**Đáp án:** Có. Phương thức đã nhận reader đang mở, nhưng thoát bằng ngoại lệ mà không gọi close hay chuyển ownership. Đường ngoại lệ cũng có thể vi phạm nghĩa vụ lifecycle.

**Câu 3.** Vì sao `reader.close()` đặt sau `reader.readLine()` chưa đủ?

**Đáp án:** Nếu `readLine()` ném ngoại lệ, `close()` không được chạy. Cần xử lý mọi đường thoát liên quan, chẳng hạn try-with-resources.

**Câu 4.** Khi method trả `BufferedReader` để caller sử dụng, đó luôn là leak?

**Đáp án:** Không. Nếu hợp đồng chuyển ownership cho caller và caller chịu trách nhiệm đóng, return có thể hợp lệ. Phải kiểm tra nơi nhận và hợp đồng, không chỉ cú pháp `return`.

**Câu 5.** Một method nhận `BufferedReader` làm tham số rồi đọc nhưng không đóng có mặc nhiên sai?

**Đáp án:** Không. Nó có thể chỉ mượn reader; nếu caller là owner, việc callee tự đóng có thể phá hợp đồng. Nếu method nhận ownership, kết luận lại khác.

**Câu 6.** Với `Map.get` trả null rồi gọi `name.length()`, tiền đề và sink của rule nullness là gì?

**Đáp án:** Có nguồn kết quả có thể null; sink là `length()` đòi non-null. Một map thiếu key tạo đường gây NPE thực sự.

**Câu 7.** Vì sao `name != null || name.length() > 0` là một guard sai?

**Đáp án:** Khi `name` null, vế trái false và `||` buộc đánh giá vế phải, gây NPE.

**Câu 8.** Trong SQL injection, vì sao method có tham số `String userInput` chưa đủ để khẳng định taint?

**Đáp án:** Cần chứng minh giá trị đến từ nguồn không tin cậy hoặc được đánh dấu là tainted theo mô hình. Kiểu `String` không tự định nghĩa độ tin cậy.

**Câu 9.** `PreparedStatement` có chống mọi trường hợp SQL injection nếu developer vẫn nối tên bảng do người dùng cung cấp vào SQL không?

**Đáp án:** Không. Tham số hóa an toàn cho các **giá trị được bind**; identifier/cú pháp động cần cách kiểm soát riêng, thường là allowlist và kiến trúc query phù hợp.

**Câu 10.** Phân biệt “compliant”, “not applicable” và “not analyzed”.

**Đáp án:** Compliant là mã thuộc phạm vi rule và thỏa hợp đồng; not applicable là không có tiền đề/phạm vi rule; not analyzed là công cụ chưa đánh giá đoạn mã, không thể suy ra an toàn.

**Câu 11.** Nếu analyzer cảnh báo resource leak tại `openForCaller` dù ownership được chuyển đúng, có thể là gì?

**Đáp án:** Có thể là false positive do tool không mô hình hóa transfer, nhưng cần xem caller có thật sự đóng và có caller nào khác vi phạm không.

**Câu 12.** Một warning biến mất khỏi CI sau khi loại trừ package chứa code. Có thể ghi “đã fix” không?

**Đáp án:** Không. Rule không còn phân tích phạm vi đó; phải phân biệt sửa lỗi thật với thay đổi scope hoặc kết quả chưa hoàn tất.

## Ghi nhớ

- **Đọc rule theo ba lớp:** ví dụ vi phạm cho thấy **một đường lỗi**; ví dụ hợp lệ cho thấy **một cách bảo đảm an toàn**; điều kiện áp dụng quy định **khi nào được rút ra kết luận**.
- **Đặt câu hỏi về hợp đồng trước khi kết luận:** resource thuộc quyền ai, dữ liệu có thực sự null/tainted không, thao tác nào là sink, đường ngoại lệ có được xử lý không?
- **Cùng cú pháp có thể có kết luận khác khi ngữ cảnh khác:** return resource để chuyển ownership khác với bỏ rơi resource; đọc resource mượn khác với sở hữu nó.
- **Không có cảnh báo không đồng nghĩa an toàn**, và một cảnh báo chưa chắc là true positive nếu mô hình thiếu đường đi/ownership/call graph.
- Khi đưa rule Java vào **IDE, build và CI**, hãy ghi rõ **rule ID → điều kiện áp dụng → đường vi phạm hoặc phản chứng → cách sửa và kiểm thử**, tránh chỉ sao chép mẫu “sai/đúng” rồi suppress thiếu căn cứ.
