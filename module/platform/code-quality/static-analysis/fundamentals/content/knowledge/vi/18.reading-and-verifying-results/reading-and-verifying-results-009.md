# Biên dịch, kiểm thử và chạy lại phân tích sau khi sửa

Một công cụ phân tích tĩnh Java báo khả năng `NullPointerException`, rò rỉ tài nguyên hoặc dữ liệu chưa tin cậy tới SQL sink. Lập trình viên sửa mã, cảnh báo biến mất trên IDE và đánh dấu công việc hoàn thành. Nhưng **cảnh báo biến mất chưa đủ chứng minh bản sửa đúng**: mã có thể không biên dịch, hành vi nghiệp vụ có thể bị thay đổi, công cụ có thể đang quét nhầm module hoặc một rule đã bị vô hiệu hóa.

Quy trình đáng tin phải kết hợp ba hoạt động có mục đích khác nhau:

1. **Biên dịch** để xác nhận mã và các phụ thuộc tạo ra artifact hợp lệ với cấu hình Java đã chọn.
2. **Kiểm thử** để kiểm tra hành vi dự kiến, tái hiện lỗi trước sửa và phòng ngừa lỗi hồi quy sau sửa.
3. **Chạy lại phân tích tĩnh** trên đúng đầu vào/ruleset để kiểm tra finding đã được xử lý và không xuất hiện vấn đề mới, đồng thời xác minh lần phân tích **hoàn tất đủ phạm vi**.

Bài này thuộc chương **Đọc và xác minh kết quả** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Nội dung tập trung vào việc biến cảnh báo thành **bằng chứng có thể kiểm chứng**, từ sửa mã nguồn và bytecode Java, xét đường điều khiển–dữ liệu, phân biệt false positive, cho tới triển khai quy trình xác nhận trong IDE, Maven/Gradle và CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Ghi lại trạng thái **trước sửa** đủ chi tiết để đối chiếu với kết quả **sau sửa**.
- Phân biệt bằng chứng từ compiler, unit test, integration test và static analyzer; không đánh đồng chúng.
- Viết kiểm thử hồi quy cho lỗi nullness, tài nguyên, logic kiểm soát truy cập hoặc taint theo hợp đồng thích hợp.
- Chạy lại analyzer với **đúng module, source set, artifact, classpath, rule set** và version cần kiểm tra.
- Diễn giải finding `RESOLVED`, `PERSISTENT`, `NEW`, `SUPPRESSED` và `UNKNOWN/INCOMPLETE`.
- Kiểm tra timeout, skipped file, lỗi parser hoặc report cũ trước khi kết luận bản sửa đã qua quality gate.
- Lập báo cáo xác minh ngắn gọn để reviewer hoặc pipeline CI có thể kiểm toán.

## 1. Thế nào là một bản sửa đã được xác minh?

“Đã sửa” có thể mang ít nhất bốn ý nghĩa:

| Khẳng định | Bằng chứng cần có | Điều **không** chứng minh |
|---|---|---|
| **Mã biên dịch được** | Compiler/build hoàn tất cho đúng target | Không chứng minh hành vi đúng hay hết lỗ hổng |
| **Hành vi kiểm thử đúng** | Các test có oracle phù hợp và chạy thành công | Không bao phủ mọi đầu vào/đường chạy |
| **Finding đã được xử lý** | Phân tích lại cùng rule trên phạm vi đầy đủ; đối chiếu trace và mã mới | Không tự chứng minh mọi lỗi cùng loại đều đã hết |
| **Có thể tích hợp/phát hành theo policy** | Build, test, analyzer và quality gate hợp lệ; các ngoại lệ được duyệt | Không tương đương chứng minh hệ thống không còn rủi ro |

Một bản sửa đáng tin nên giải quyết **nguyên nhân** của cảnh báo, không chỉ làm thông báo biến mất. Nếu đổi một đoạn `x.length()` thành `x == null ? 0 : x.length()`, cần xác nhận trả `0` khi null **phù hợp hợp đồng nghiệp vụ**. Nếu null là input bất hợp lệ cần từ chối, thay bằng mặc định `0` có thể tạo lỗi logic mới dù đã tránh NPE.

### 1.1. Vòng đời xác minh

```text
[Đọc finding và ngữ cảnh]
             |
             v
[Kiểm tra khả thi / tái hiện hoặc chứng minh]
             |
             v
[Đặt kỳ vọng hành vi và điều kiện thành công]
             |
             v
[Viết bản sửa + regression test]
             |
             v
[Biên dịch đúng module/artifact]
             |
             v
[Chạy unit, integration và test liên quan]
             |
             v
[Chạy lại static analyzer cùng phạm vi/ruleset]
             |
             v
[Đối chiếu finding cũ, finding mới, trạng thái hoàn tất]
             |
             v
[Review evidence và quyết định PASS / FAIL / INCOMPLETE]
```

Nếu một bước thất bại, không nên dùng sự thành công của bước khác để “bù” theo cách làm sai ý nghĩa. Ví dụ, unit test xanh **không biến** một rule taint timeout thành kết quả sạch.

## 2. Ghi lại finding gốc trước khi sửa

Không nên bắt đầu bằng việc xóa cảnh báo khỏi code hay dashboard. Trước hết, hãy hiểu công cụ đang kiểm tra **thuộc tính nào** và đã suy ra **đường đi nào**.

Một hồ sơ triage tối thiểu:

| Trường | Ví dụ minh họa | Vì sao cần |
|---|---|---|
| Rule ID và version | `NP_POSSIBLE_NULL_DEREFERENCE`, tool X vN | Tái chạy cùng phép kiểm tra |
| File/class/method | `CustomerLabel.format` | Gắn finding với vị trí chính xác |
| Vị trí và bytecode/source | Dòng dereference hoặc instruction tương ứng | Cảnh báo có thể dịch dòng khi refactor |
| Severity, confidence | `HIGH`, `MEDIUM` theo tool | Phục vụ chính sách xử lý |
| Source/trace | Input nullable → gán → dereference | Kiểm tra đường đi và nguyên nhân |
| Giả định phân tích | Entry point, classpath, contract, nullness model | Giúp xác định false positive |
| Commit và build | Commit SHA, module, JDK/toolchain | Đối chiếu đúng đầu vào |
| Trạng thái lần quét | Hoàn tất, skipped, timeout, lỗi | Tránh so sánh với report thiếu |
| Hợp đồng dự kiến | Null được chấp nhận hay phải từ chối? | Chọn cách sửa đúng nghiệp vụ |

Nếu công cụ chỉ cho một dòng đỏ mà không có trace, cần xem **luồng dữ liệu và điều kiện nhánh** quanh dòng đó. Với cảnh báo nullness, hỏi biến đến từ đâu và có guard không. Với resource leak, hỏi ai sở hữu resource và có đường ngoại lệ bỏ qua `close()` không. Với SQL injection, tìm source, propagation, sink và cách tham số hóa câu truy vấn.

### 2.1. Phân loại trước khi thay đổi

- **Lỗi thật:** có đường thực thi khả thi hoặc vi phạm hợp đồng đã được xác định.
- **False positive có chứng cứ:** đường mà tool giữ là bất khả thi; ví dụ guard, summary hoặc quan hệ biến đã loại trường hợp nguy hiểm.
- **Chưa xác định:** thiếu classpath, hợp đồng, input, entry point hoặc trace để kết luận.
- **Kết quả quét thiếu:** analyzer không chạy đủ, timeout hay bỏ qua tệp; không thể suy luận từ việc không có finding.

Quy trình sửa lỗi thật, tinh chỉnh model cho false positive và khắc phục cấu hình cho quét thiếu **không giống nhau**. Không nên đồng nhất tất cả bằng hành động suppress cảnh báo.

## 3. Tái hiện lỗi trước khi sửa: thiết lập điểm đối chiếu

Một regression test có giá trị hơn khi ta biết nó **thất bại trên mã cũ vì nguyên nhân cần sửa**, sau đó **đạt trên mã mới**.

Đối với lỗi runtime dễ kích hoạt, nên có một ca kiểm thử cụ thể:

1. Xác định input hoặc trạng thái dẫn tới lỗi.
2. Xác định quan sát đúng sau sửa (*test oracle*).
3. Tạo test thất bại trên phiên bản cũ nếu hợp lý và an toàn.
4. Áp dụng bản sửa.
5. Chạy lại cùng test; bảo đảm lỗi cũ không còn xuất hiện.
6. Chạy thêm các ca bình thường và biên để ngăn sửa sai ngữ nghĩa.

**Không phải mọi finding tĩnh đều tái hiện được bằng một test nhỏ.** Với rò rỉ tài nguyên trong một đường exception hiếm, race condition hoặc taint liên phương thức, có thể cần fake resource, fault injection, integration test hoặc lập luận dựa vào CFG. Không tìm được ca test ngay **không đủ để kết luận** cảnh báo sai.

### 3.1. Phân biệt test oracle với “không throw”

Một test kiểu:

```java
service.process(input); // Không có assertion.
```

chỉ cung cấp tín hiệu yếu rằng lời gọi kết thúc mà không ném một ngoại lệ ngoài dự kiến. Nó không xác minh dữ liệu trả về, trạng thái heap, tác động lên cơ sở dữ liệu, resource ownership hay chính sách phân quyền.

Test nên kiểm tra **điều người dùng/contract thật sự cần**, ví dụ giá trị trả về đã chuẩn hóa, stream được đóng, người không có quyền bị từ chối hoặc SQL xử lý input như dữ liệu chứ không phải cú pháp.

## 4. Ví dụ xuyên suốt: sửa cảnh báo nullness đúng hợp đồng

Giả sử API `CustomerLabel.format` dùng để tạo nhãn hiển thị. Hợp đồng nghiệp vụ được chấp nhận là: **input null hoặc chỉ có khoảng trắng được biểu diễn bằng chuỗi rỗng**, còn chuỗi bình thường được loại khoảng trắng đầu/cuối.

### 4.1. Mã trước sửa

```java
package com.example.customer;

public final class CustomerLabel {
    private CustomerLabel() {}

    public static String format(String raw) {
        return raw.trim(); // Possible NPE nếu raw == null.
    }
}
```

Ở đây `raw.trim()` ném `NullPointerException` nếu caller truyền null. Do hợp đồng đã nêu cho phép null, đây là lỗi thực sự. Với `raw = "  Linh  "`, code trả `"Linh"`; chỉ input null gặp lỗi.

### 4.2. Mã sau sửa

```java
package com.example.customer;

public final class CustomerLabel {
    private CustomerLabel() {}

    public static String format(String raw) {
        if (raw == null) {
            return "";
        }
        return raw.trim();
    }
}
```

Guard tạo ra hai đường:

```text
             [raw == null?]
              /         \
            true        false
             |            |
         [return ""]   [raw.trim()]
                          |
                      [return trimmed]
```

Ở nhánh gọi `trim()`, local `raw` chắc chắn khác null. Không có phép gán lại `raw` giữa guard và dereference nên phép sửa loại được NPE này trong mô hình đơn luồng của đoạn code.

**Lưu ý:** nếu hợp đồng là “null phải bị từ chối với thông báo rõ”, một hướng sửa khác có thể dùng `Objects.requireNonNull(raw, "raw")` và xử lý input tại boundary. Cách đó làm precondition rõ hơn, **không có nghĩa null trở thành input hợp lệ**. Lựa chọn phải dựa vào nghiệp vụ chứ không dựa vào việc muốn xóa warning.

### 4.3. Regression test bằng JUnit 5

Ví dụ dành cho dự án đã cấu hình JUnit Jupiter:

```java
package com.example.customer;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

final class CustomerLabelTest {

    @Test
    void nullInputBecomesEmptyLabel() {
        assertEquals("", CustomerLabel.format(null));
    }

    @Test
    void surroundingWhitespaceIsRemoved() {
        assertEquals("Linh", CustomerLabel.format("  Linh  "));
    }

    @Test
    void emptyOrWhitespaceInputStaysEmpty() {
        assertEquals("", CustomerLabel.format(""));
        assertEquals("", CustomerLabel.format("   "));
    }
}
```

Nếu chạy `nullInputBecomesEmptyLabel` trên bản cũ, test thất bại vì NPE; sau sửa, test đạt. Hai test khác bảo vệ hành vi không bị thay đổi ngoài ý muốn.

**Nhưng test đạt vẫn chưa đủ:** còn phải biên dịch đúng module, chạy lại analyzer và kiểm tra các call site khác nếu có method `format` được dùng trong ngữ cảnh với contract khác.

## 5. Biên dịch sau sửa: điều compiler kiểm tra và điều nó không kiểm tra

Compiler Java có thể phát hiện:

- Sai cú pháp, kiểu không tương thích hoặc phương thức không tồn tại.
- Lỗi phạm vi truy cập, abstract/override contract, checked exception chưa xử lý.
- Sai generic type hoặc lỗi do refactor chữ ký công khai.
- Một số vấn đề liên quan annotation processing hoặc compiler plugin được cấu hình.

Compiler **không tự chứng minh**:

- Không có `NullPointerException` trên mọi đường thực thi.
- Tài nguyên luôn đóng đúng ownership.
- Input chưa tin cậy không tới SQL sink.
- Không có bug nghiệp vụ hay race condition.
- Không phát sinh finding mới trong rule set của static analyzer.

### 5.1. Phải biên dịch đúng artifact

Với Maven:

```bash
mvn -B -ntp clean verify
```

Với Gradle:

```bash
./gradlew --no-daemon clean check
```

Đây là **ví dụ lệnh** áp dụng khi dự án có Maven/Gradle, các plugin tương ứng và môi trường đã cấu hình. `verify` và `check` chỉ bao gồm các bước mà build **thực sự gắn vào lifecycle**; không bảo đảm mọi analyzer đều chạy. Các lệnh `clean` cũng có thể tốn thời gian; trên CI thực tế có thể dùng build incremental/cache đáng tin nếu kiểm soát được input và provenance.

Với một module cụ thể trong Gradle multi-project:

```bash
./gradlew --no-daemon :customer:compileJava :customer:test
```

Module `customer` và các task chỉ là minh họa: phải thay bằng tên có trong dự án. Với Maven multi-module, có thể chọn module và các dependency cần thiết theo cấu hình reactor, nhưng không nên suy ra chỉ chạy một module đã xác minh mọi downstream caller có thể bị ảnh hưởng bởi thay đổi public API.

### 5.2. Source code khác bytecode

Một tool như SpotBugs thường phân tích bytecode đã biên dịch. Nếu mới sửa `CustomerLabel.java` mà analyzer vẫn đọc `CustomerLabel.class` cũ, finding có thể:

- **Vẫn tồn tại** vì công cụ nhìn bytecode chưa cập nhật.
- **Biến mất sai** nếu scanner đọc nhầm artifact hoặc thiếu class.
- **Xuất hiện ở dòng khác** do compiler thay đổi bytecode và line-number metadata.

Do đó, với bytecode analysis:

```text
source đã sửa
   -> biên dịch đúng source set
   -> tạo class/JAR tương ứng
   -> analyzer đọc đúng artifact mới
   -> report gắn đúng commit/build
```

Không chỉ xem timestamp của file trong IDE. Đối với class được sinh bởi annotation processor hoặc code generator, phải kiểm tra **các tác vụ sinh mã và compile** đã thực thi đúng thứ tự.

## 6. Kiểm thử sau sửa: chọn bằng chứng phù hợp thuộc tính

Các loại test hỗ trợ kiểm tra các mặt khác nhau:

| Test | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Unit test** | Một method/class có tuân theo contract không? | `format(null)` trả chuỗi rỗng |
| **Boundary test** | Giá trị biên có gây lỗi không? | Null, empty, max length, 0, `Integer.MAX_VALUE` |
| **Integration test** | Các lớp, framework và tài nguyên ngoài tương tác đúng không? | JDBC, REST controller, file I/O, transaction |
| **Negative/security test** | Input không hợp lệ hay không có quyền bị từ chối? | Role không đủ quyền không truy cập endpoint |
| **Exception-path test** | Nếu callee ném, resource/lock/rollback xử lý đúng không? | `read()` thất bại vẫn đóng stream |
| **Property/metamorphic test** | Thuộc tính có đúng trên nhiều input không? | Normalize hai lần không đổi kết quả |
| **Regression test** | Lỗi đã thấy có tái xuất hiện không? | Test ban đầu thất bại trước sửa, đạt sau sửa |

Không phải rule nào cũng yêu cầu đủ mọi loại test. Chọn theo **mẫu lỗi, mức rủi ro và đường thực thi**. Một bug ở class utility có thể kiểm tra mạnh bằng unit test; SQL injection ở persistence layer thường cần kiểm thử tích hợp với driver và cơ sở dữ liệu hoặc một mô hình xác nhận cách bind query.

### 6.1. Test thường chỉ chứng minh một tập hữu hạn ca

Giả sử `format("Linh")` chạy đúng. Ta không thể suy ra `format(null)` đúng. Tương tự, một test không tạo deadlock không chứng minh mọi interleaving giữa các thread đều an toàn.

Khi một static analyzer cảnh báo đường đi hiếm mà không tái hiện được bằng test, nên xem **CFG, summary, alias, điều kiện nhánh, mô hình runtime**. Không được bác cảnh báo chỉ vì “test suite đều xanh”.

### 6.2. Đừng viết test chỉ để khớp bug hiện tại

Nếu nghiệp vụ yêu cầu null bị từ chối, một test `assertEquals("", format(null))` có thể hợp thức hóa một thay đổi sai. Trước khi ghi oracle, hỏi:

1. Input nào hợp lệ theo API?
2. Output và side effects nào được cam kết?
3. Khi có lỗi, API trả default, trả trạng thái lỗi hay ném exception?
4. Những caller nào đang phụ thuộc vào hành vi cũ?
5. Có rủi ro bảo mật nếu biến input bất hợp lệ thành giá trị mặc định không?

Đây là bước tách **sửa bug** khỏi **che triệu chứng**.

## 7. Ví dụ thứ hai: sửa resource leak và test đường ngoại lệ

Xét một phương thức **nhận quyền sở hữu** `InputStream` được truyền vào và đọc byte đầu tiên.

### 7.1. Trước sửa: đóng ở cuối không đủ

```java
import java.io.IOException;
import java.io.InputStream;

final class ByteReader {
    static int firstByte(InputStream owned) throws IOException {
        int value = owned.read(); // Có thể ném IOException.
        owned.close();            // Bị bỏ qua trên đường exception.
        return value;
    }
}
```

Vì `read()` có thể ném, một đường thoát không đi qua `close()`. Nếu contract quy định `ByteReader` sở hữu resource kể từ lúc gọi và phải đóng kể cả khi thất bại, đây là vi phạm.

### 7.2. Sau sửa: try-with-resources

```java
import java.io.IOException;
import java.io.InputStream;

final class ByteReader {
    static int firstByte(InputStream owned) throws IOException {
        try (InputStream in = owned) {
            return in.read();
        }
    }
}
```

Java gọi `close()` khi rời khối `try` trên đường return hoặc exception (với resource đã được khởi tạo thành công và thuộc quản lý của header). Nếu `close()` ném, hành vi ngoại lệ còn tuân theo quy tắc Java, gồm **suppressed exceptions** khi thích hợp.

**Không được áp dụng mẫu này mù quáng cho borrowed input.** Nếu phương thức chỉ *mượn* stream và caller vẫn chịu trách nhiệm đóng, tự đóng ở callee có thể phá contract. Một bản sửa “hết resource leak” về mặt cú pháp nhưng đóng sai chủ sở hữu vẫn có thể gây lỗi.

### 7.3. Test đóng resource khi đọc thất bại

Ví dụ test JUnit 5 với resource giả có thể quan sát trạng thái đóng:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.io.InputStream;

import org.junit.jupiter.api.Test;

final class ByteReaderTest {
    static final class FailingStream extends InputStream {
        boolean closed;

        @Override
        public int read() throws IOException {
            throw new IOException("simulated read failure");
        }

        @Override
        public void close() {
            closed = true;
        }
    }

    @Test
    void closesOwnedStreamWhenReadThrows() {
        FailingStream stream = new FailingStream();

        assertThrows(IOException.class, () -> ByteReader.firstByte(stream));
        assertTrue(stream.closed, "Owned stream must be closed");
    }
}
```

Bài test này có ý nghĩa vì **bản trước sửa sẽ không gọi `close()`** khi `read()` ném; bản sau sửa sẽ gọi. Nó kiểm chứng **hợp đồng của phương thức với fake resource**, không chứng minh mọi driver/file/socket thực tế đều giải phóng hoàn toàn tài nguyên hệ điều hành trong mọi trường hợp.

### 7.4. Test thêm đường bình thường và ownership transfer

Một bộ test đầy đủ hơn nên kiểm tra:

- Đọc thành công cho giá trị byte hợp lệ.
- Trường hợp `read()` trả `-1` (EOF).
- Exception từ `read()` mà vẫn gọi close.
- Đường `close()` ném exception: cách method lan truyền/phân loại lỗi đúng.
- Không đóng sớm nếu API thật sự **chuyển ownership sang caller** chứ không sở hữu bên trong.

Sửa resource thường đòi hỏi cả **data flow của reference** lẫn **exceptional control flow**, vì lời gọi `close()` qua alias hay wrapper có thể kết thúc cùng một nghĩa vụ.

## 8. Ví dụ bảo mật: loại đường taint, không chỉ xóa chuỗi cảnh báo

Giả sử ứng dụng thực hiện truy vấn JDBC với input ngoài:

```java
String owner = requestOwner;
String sql = "SELECT id FROM accounts WHERE owner = '" + owner + "'";
try (java.sql.Statement st = connection.createStatement();
     java.sql.ResultSet rs = st.executeQuery(sql)) {
    // Đọc kết quả.
}
```

Nếu `requestOwner` là input chưa tin cậy và được nối thành cú pháp SQL, đây là mẫu nguy cơ SQL injection.

Một bản sửa đúng hướng là **tham số hóa giá trị**:

```java
String sql = "SELECT id FROM accounts WHERE owner = ?";
try (java.sql.PreparedStatement st = connection.prepareStatement(sql)) {
    st.setString(1, requestOwner);
    try (java.sql.ResultSet rs = st.executeQuery()) {
        // Đọc kết quả.
    }
}
```

### 8.1. Cần kiểm tra điều gì sau sửa?

1. **Biên dịch:** chọn đúng overload JDBC; các checked exception được xử lý.
2. **Unit/integration test:** truy vấn trả đúng dữ liệu với input bình thường, dấu nháy đơn, chuỗi rỗng, Unicode; không làm sai hành vi nghiệp vụ.
3. **Security test:** input chứa ký tự mang ý nghĩa SQL được xử lý như **dữ liệu**, không thay cú pháp truy vấn.
4. **Static analysis:** rule taint có còn đường từ `requestOwner` tới **SQL-string-construction sink** không? Có đúng API prepared statement được nhận diện?
5. **Đường ngoại lệ/tài nguyên:** Statement/ResultSet được đóng đúng khi query hoặc đọc kết quả lỗi?
6. **Scope/report:** analyzer có thực sự quét class DAO, không bị exclude hoặc timeout?

Không nên “sửa” SQL injection bằng cách **đổi tên biến** hoặc suppress rule trên call site; điều đó không đổi data flow. Cũng không nên coi việc kiểm tra một regex tự chế là tương đương prepared statement nếu chưa chứng minh xử lý đúng mọi ngữ cảnh.

### 8.2. Bản sửa có thể làm phát sinh cảnh báo khác

Thay `Statement` bằng `PreparedStatement` là thay đổi API; nếu code tạo statement mà không đóng, có thể phát sinh finding resource leak. Vì vậy, sau sửa phải xem **toàn bộ finding mới trong phạm vi liên quan**, không chỉ tìm xem rule SQL injection cũ đã biến mất hay chưa.

## 9. Thứ tự chạy kiểm tra: nhanh trước, rộng sau

Đối với một bản sửa đơn lẻ, có thể dùng trình tự tiết kiệm chi phí nhưng vẫn đủ chứng cứ:

1. **Compile module bị sửa** để phát hiện lỗi kiểu/syntax sớm.
2. **Chạy regression test liên quan** để kiểm chứng nguyên nhân.
3. **Chạy unit test của module và dependency trực tiếp** bị ảnh hưởng.
4. **Chạy integration/security test** nếu thay đổi chạm database, HTTP, transaction, auth hoặc resource.
5. **Chạy static analyzer trên đúng phạm vi bắt buộc**, gồm các class/module liên quan và rule đầy đủ.
6. **Chạy CI gate chính thức** trước khi xác nhận đã đạt chính sách phát hành.

Không phải lúc nào cũng cần chạy `clean` trên mỗi thao tác local. Nhưng khi nghi ngờ **stale classfile, cache hoặc source set sai**, một lần clean/rebuild có thể giúp xác minh artifact. Trong CI, lựa chọn dùng cache phải gắn với **input fingerprint đáng tin**, không lấy việc tiết kiệm thời gian làm lý do bỏ trạng thái hoàn tất.

### 9.1. Một ví dụ lệnh Gradle

```bash
# Chạy test mục tiêu (nếu module/test tồn tại và đã cấu hình JUnit).
./gradlew --no-daemon :customer:test --tests 'com.example.customer.CustomerLabelTest'

# Chạy các kiểm tra nằm trong lifecycle check của build.
./gradlew --no-daemon clean check

# Chạy task SpotBugs riêng nếu plugin và task này có mặt.
./gradlew --no-daemon :customer:spotbugsMain
```

Lệnh cuối không có sẵn trong mọi dự án. `check` cũng không tự bao gồm mọi plugin. Cần xác định **task analyzer nào đã đăng ký** và liệu task đó thực sự chạy với input hiện tại.

### 9.2. Một ví dụ lệnh Maven

```bash
# Chạy test mục tiêu nếu JUnit/Surefire được cấu hình phù hợp.
mvn -B -ntp -Dtest=CustomerLabelTest test

# Chạy lifecycle đã được project cấu hình tới verify.
mvn -B -ntp clean verify

# Ví dụ gọi SpotBugs check nếu plugin/goal có sẵn trong dự án.
mvn -B -ntp spotbugs:check
```

Tương tự, `verify` chỉ thực hiện plugin goal được liên kết vào lifecycle. Nếu tool cần `spotbugs:spotbugs` để tạo report trước `spotbugs:check` theo cấu hình cụ thể, hoặc goal không khả dụng, phải tuân theo **tài liệu và version của plugin**. Những lệnh trên là mẫu workflow, không phải các lệnh đã được thực thi trong bài học này.

## 10. Chạy lại static analysis: phải tái tạo đúng phép kiểm tra

Cảnh báo biến mất chỉ có ý nghĩa khi hai lần quét **có thể đối chiếu**. Tối thiểu cần giữ hoặc ghi rõ thay đổi của:

| Yếu tố | Vì sao ảnh hưởng so sánh? |
|---|---|
| **Rule ID và ruleset** | Nếu rule bị tắt hoặc đổi điều kiện, finding có thể biến mất mà mã không an toàn hơn |
| **Tool/version** | Thuật toán và mức hỗ trợ Java/bytecode thay đổi theo phiên bản |
| **JDK, compiler, target bytecode** | Tác động đến class format, ngữ nghĩa, phương thức được tạo |
| **Classpath/dependencies** | Thiếu callee hoặc annotation làm thay đổi call graph/summary |
| **Source set, module, include/exclude** | Một file bị bỏ khỏi đầu vào có thể không tạo finding |
| **Annotation và contract** | `@Nullable`, `@CheckReturnValue`, `@MustBeClosed` có thể thay đổi giả định |
| **Entry points và depth/time budget** | Ảnh hưởng khả đạt và việc phân tích có hoàn tất không |
| **Baseline/suppression/severity filter** | Finding có thể vẫn tồn tại nhưng không hiển thị |
| **Commit, report timestamp/cache key** | Tránh dùng nhầm kết quả trước sửa |

### 10.1. Đừng coi cùng tên tool là cùng phép phân tích

Ví dụ, IDE chạy kiểm tra nullness cục bộ, trong khi CI chạy rule taint liên phương thức trên bytecode production. Hai kiểm tra có thể cùng hiện dưới nhãn “static analysis”, nhưng có **input và thuộc tính khác nhau**.

Sau bản sửa, cần chạy lại **chính rule đã tạo finding** và các rule liên quan. Một test IDE xanh không thay thế report của pipeline CI chính thức.

### 10.2. Các giai đoạn xác minh lại

```text
[Source change at commit C2]
           |
           v
[Compile & produce artifact A2]
           |
           v
[Analyzer reads source/bytecode for C2/A2]
           |
           v
[Validate completion and scope]
           |
           v
[Compare findings against C1/A1 baseline]
           |
           v
[Explain resolved, persistent, new and unknown]
```

Nếu report thực tế đọc artifact `A1` cũ, một kết quả khác biệt không thể dùng để đánh giá bản sửa `C2`. Với source analyzer, cũng cần xác nhận file trên working tree/commit được quét là phiên bản mới.

## 11. So sánh trước–sau: biến mất, còn tồn tại, phát sinh mới

Một bản sửa nên được đánh giá dưới góc **differential analysis**:

| Trạng thái | Ý nghĩa | Việc cần làm |
|---|---|---|
| **RESOLVED candidate** | Finding cũ không còn trong report mới hợp lệ | Kiểm tra nguyên nhân đã được sửa, không phải rule/file bị bỏ |
| **PERSISTENT** | Finding cũ vẫn tồn tại hoặc có trace tương đương | Kiểm tra bản sửa chưa đủ, artefact cũ, hoặc tool cần summary |
| **NEW** | Có finding xuất hiện sau thay đổi | Phân loại regression, thay đổi ruleset hay phát hiện mới |
| **MOVED/RENAMED** | Finding đổi vị trí hoặc fingerprint do refactor | Ghép theo rule/trace/symbol, không chỉ số dòng |
| **SUPPRESSED/BASELINED** | Finding được ẩn theo policy | Không coi là đã sửa nguyên nhân |
| **UNKNOWN/INCOMPLETE** | Report không đầy đủ, rule timeout, file bị skip | Không công nhận resolved dựa trên sự vắng mặt |

**Một bản sửa có thể giải quyết finding cũ nhưng tạo finding mới.** Ví dụ thêm `close()` ở một nhánh có thể gây use-after-close ở nhánh khác; thêm guard có thể bỏ qua một bước xác thực; thay query có thể làm sai hành vi với null.

### 11.1. Đừng chỉ so số lượng

```text
Before: 5 findings
After:  5 findings
```

Hai con số bằng nhau **không chứng minh không có tiến bộ**: có thể sửa 2 finding nhưng phát sinh 2 finding khác. Ngược lại:

```text
Before: 5 findings
After:  0 findings
```

không chứng minh cả 5 đã được sửa nếu analyzer sau sửa bị skip hoặc tất cả rule bị tắt.

Nên đối chiếu bằng **rule ID, class/method, logical location, trace/fingerprint**, sau đó kiểm tra riêng những finding khó ghép do đổi tên hoặc di chuyển code.

### 11.2. Cảnh báo “resolved” vẫn cần chứng cứ ngữ nghĩa

Ví dụ bạn thêm:

```java
if (value == null) {
    return 0;
}
```

NPE có thể biến mất, nhưng nếu phương thức theo hợp đồng phải ném `IllegalArgumentException` hoặc ghi audit, đây có thể là sửa sai. **Giải quyết finding tĩnh** và **giữ đúng nghiệp vụ** là hai điều kiện độc lập.

## 12. Xác minh quality gate hoàn tất: PASS, FAIL hay INCOMPLETE?

Một report có `0 findings` chưa đủ để gọi lần quét **clean**. Có thể rule bị timeout hoặc file chứa bug bị loại trừ ngoài ý muốn.

Mô hình gate tối thiểu:

| Gate | Điều kiện | Quyết định |
|---|---|---|
| **PASS** | Analyzer thực sự chạy (hoặc cache hợp lệ); đúng input/rule; hoàn tất đủ; không finding vượt policy | Có thể công nhận đạt kiểm tra |
| **FAIL** | Phân tích đủ và có finding vi phạm policy | Yêu cầu sửa/ngoại lệ được phê duyệt |
| **INCOMPLETE** | Chưa chạy, timeout, skip ngoài dự kiến, classpath/report không hợp lệ hoặc scope thiếu | Không coi là clean; phải điều tra |

Trường hợp vừa có finding vừa incomplete cần lưu **cả hai chiều**: ví dụ `INCOMPLETE + FINDINGS_PRESENT`. Khi triển khai, policy có thể cho pipeline tiếp tục trong một tình huống nhất định, nhưng **không đổi nhãn incomplete thành clean**.

### 12.1. Định nghĩa phạm vi bắt buộc

Gọi:

- `E` là tập đơn vị phân tích **bắt buộc** cho lần kiểm tra (file/class/method hoặc cặp `(unit, rule)`).
- `A` là tập đơn vị **đã phân tích thành công** dưới đúng tool/ruleset.
- `U = E \setminus A` là tập đơn vị chưa có kết quả đầy đủ.

Điều kiện độ bao phủ hoàn tất:

\[
U=\varnothing.
\]

Với `|E|>0`, coverage thực thi là:

\[
C_{\mathrm{execution}} =
\frac{|E\cap A|}{|E|}\times100\%.
\]

Nếu `E` trống ngoài dự kiến, không nên tự kết luận coverage bằng 100%. Cần xác nhận có đúng module/source set và analyzer có nhận được input không.

### 12.2. Ví dụ

```text
Expected required units: 100
Successfully analyzed:  92
Timed out:                3
Unexpectedly skipped:     5
Findings in report:       0
```

Coverage là `92%`; trạng thái là **INCOMPLETE**. Lỗi gốc có thể đã sửa trong 92 đơn vị được kiểm tra, nhưng không thể xác nhận toàn bộ phạm vi rule của dự án đã hoàn tất.

## 13. Build “xanh” có thể chưa chạy static analyzer

Trong Maven/Gradle, cần phân biệt:

- **Compile/test task** được gọi và thành công.
- **Analyzer task** được đăng ký trong plugin nhưng **không được nối vào lifecycle** đang chạy.
- Task báo `SKIPPED` hoặc `NO-SOURCE` vì cấu hình source set.
- Task báo `UP-TO-DATE`/`FROM-CACHE`: có thể hợp lệ nếu cache đúng và được kiểm chứng.
- Analyzer thực thi nhưng chỉ sinh report, còn build **không fail khi có finding** vì không có policy gate.
- Script CI dùng cơ chế cho phép tiếp tục sau lỗi nhưng dashboard vẫn hiển thị job tổng thể xanh.

Một câu lệnh `mvn verify` thành công **không bảo đảm** SpotBugs/PMD/Error Prone/Checkstyle đã chạy, trừ khi build đã tích hợp các plugin tương ứng. Tương tự, `./gradlew check` không tự chạy mọi task tùy biến nếu chưa khai báo dependency vào lifecycle.

### 13.1. Bảng đối chiếu task

| Công việc | Bằng chứng hợp lệ cần kiểm tra |
|---|---|
| Compile Java | Task/goal tương ứng đã chạy; classfile đúng module/version |
| Unit test | Report test có số test, lỗi, skip và tên test liên quan |
| Integration test | Phase/task thực sự chứa suite và môi trường cần thiết |
| Static source scan | Tệp đầu vào, rule ID, trạng thái parser/analysis, report |
| Static bytecode scan | Artifact đúng commit, classpath, detector, completion |
| CI gate | Chính sách severity/baseline và xử lý INCOMPLETE rõ ràng |

Nếu một test suite không chứa test nào và build vẫn `SUCCESS`, đó không phải bằng chứng regression test đã được thực thi.

## 14. Cách xác minh một test thực sự chạy

Đặc biệt khi sửa bug, hãy kiểm tra các số liệu:

```text
Tests discovered:   18
Tests executed:     18
Tests failed:        0
Tests skipped:       0
```

Những con số trên chỉ là **ví dụ report**. Cần xác nhận **test vừa thêm có tên trong report**, không chỉ tổng số test bằng một con số lớn. Một test bị disable, excluded bởi naming pattern hoặc đặt sai source set có thể không chạy mà build vẫn xanh.

### 14.1. Các lỗi phổ biến

- Dùng JUnit 5 nhưng runner/test engine chưa được cấu hình phù hợp.
- Test class nằm sai package/path hoặc task đang lọc tên test khác.
- Maven/Gradle chỉ chạy unit test mà không chạy integration test.
- Test có annotation `@Disabled` hoặc bị skip theo profile.
- Failures bị đánh dấu ignored hoặc job chỉ upload report nhưng không xét kết quả.
- Test dùng data/cấu hình khác với production, không đi tới đường lỗi.
- Test được viết **sau** sửa nhưng chưa bao giờ kiểm chứng nó có fail trên bản lỗi.

Không cần cố tình giữ code lỗi trong release để chứng minh test. Có thể dùng commit trước sửa hoặc một nhánh thử nghiệm biệt lập và lưu bằng chứng regression test đã phát hiện đúng lỗi.

## 15. Kiểm tra thêm các đường exception và side effect sau sửa

Bản sửa có thể thay đổi **thứ tự đánh giá** và **trạng thái heap**; static analysis và test phải xem cả đường bình thường lẫn đường ném.

### 15.1. Ví dụ gán lại kết quả của immutable method

```java
String code = "  admin  ";
code.trim();          // Bỏ kết quả, code vẫn chứa khoảng trắng.
useRoleCode(code);
```

Sửa đúng ý định thường là:

```java
String code = "  admin  ";
code = code.trim();
useRoleCode(code);
```

Nhưng cần kiểm tra `useRoleCode` đang dựa vào **chuỗi gốc** hay **chuỗi chuẩn hóa**. Nếu whitespace có ý nghĩa bảo mật hoặc là một phần của khóa định danh, thay đổi này cần test và review đúng contract. Không nên chỉ sửa vì rule `CheckReturnValue` báo.

### 15.2. Ví dụ gán lại tham chiếu khác sửa đối tượng

```java
Box original = new Box(1);
Box alias = original;
alias = new Box(2);          // Không sửa original.
```

Nếu một bản sửa chuyển từ `alias.value = 2` sang `alias = new Box(2)` để tránh side-effect warning, chương trình đã đổi **object identity và hành vi quan sát qua alias khác**. Test cần kiểm tra trường hợp có nhiều reference đến cùng object.

### 15.3. Đừng để sửa exception flow làm rò tài nguyên

Một patch có thể thêm `catch (IOException e) { return 0; }` nhưng bỏ `close()` ở đường lỗi. Nếu trước đây code ném ra exception, hành vi mới còn có thể che lỗi I/O. Sửa resource bằng `try-with-resources` hoặc một cấu trúc có hợp đồng tương đương thường giúp bảo toàn nghĩa vụ đóng, nhưng **cách diễn giải lỗi** vẫn phải tuân theo nghiệp vụ.

## 16. False positive sau khi sửa: xử lý thế nào?

Đôi khi code thực tế đã an toàn nhưng rule vẫn báo. Nguyên nhân có thể là:

- **Path-insensitive:** công cụ giữ đường null mà guard loại bỏ.
- **Context-insensitive:** trộn trạng thái từ caller an toàn và không an toàn.
- **Alias/heap abstraction quá rộng:** cho rằng object bị sửa ở đường không khả thi.
- **Thiếu method summary:** không hiểu validator, sanitizer hoặc ownership transfer.
- **Dynamic dispatch:** giữ một implementation không thể nhận receiver tại call site.
- **Classpath thiếu:** không phân giải đúng callee, annotation hoặc bytecode.
- **Tool/version không hỗ trợ pattern Java:** mô hình thiếu try-with-resources hoặc compiler-generated code.

### 16.1. Trình tự điều tra

1. Xác nhận **finding vẫn xuất hiện trong report mới hợp lệ**.
2. Đọc source-to-sink trace hoặc state path.
3. Chỉ ra điều kiện cụ thể làm đường báo lỗi bất khả thi.
4. Đối chiếu điều kiện đó với Java runtime semantics và API contract.
5. Kiểm tra tool/version có cách cung cấp annotation, summary, model hoặc suppression chính xác không.
6. Nếu phải suppress, ghi **rule ID, đường dẫn, lý do kỹ thuật, phạm vi nhỏ nhất, người review**.
7. Giữ regression test để chứng minh hành vi mong muốn, nếu có thể.

**Không nên** xóa toàn bộ rule, exclude cả thư mục hoặc ép return/guard giả chỉ để đếm finding giảm. Những thay đổi đó có thể phá khả năng phát hiện lỗi thật ở nơi khác.

### 16.2. Suppression không đồng nghĩa resolved

```text
Finding still exists under current analyzer model.
Suppression applies to this logical site.
Rationale: path condition x != null dominates dereference.
Reviewed by: code owner
```

Thông tin này khác với “công cụ chứng minh không còn lỗi sau khi thay mã”. Nếu sau này CFG, contract hoặc rule thay đổi, cần xem lại suppression; không nên mặc định một ngoại lệ là đúng mãi mãi.

## 17. Nguy cơ false negative do báo cáo rỗng hoặc rule bị tắt

Một trường hợp đặc biệt nguy hiểm là:

```text
Before:
    Possible NPE found in AuthHandler.java

After:
    0 findings
    Task status: SKIPPED
```

Đây **không phải** bằng chứng NPE đã được sửa. Thay đổi cấu hình, loại trừ file hoặc việc không chạy analyzer có thể khiến finding biến mất.

Những câu hỏi cần trả lời:

- `AuthHandler.java` có được phát hiện và phân tích thành công không?
- Rule NPE có được bật ở cùng phiên bản/phạm vi không?
- Có timeout, parse error, unsupported bytecode, unresolved class hoặc internal error không?
- Report có đúng commit mới không, hay là file cached/stale?
- Có baseline/suppression mới che finding không?
- Analyzer có chạy trên `main`, `test` hoặc module thực sự chứa class không?

Một quality gate tốt phải xem **phạm vi và trạng thái hoàn tất** trước rồi mới xem số lượng finding.

## 18. Đối chiếu kết quả trên IDE, local build và CI

Cùng một patch có thể cho ba kết quả khác nhau:

| Nơi | Thường có ưu thế | Hạn chế cần xác minh |
|---|---|---|
| **IDE** | Phản hồi nhanh, hiểu file đang sửa, gợi ý quick fix | Có thể chỉ quét file đang mở, index chưa xong, profile/rule khác CI |
| **Local build** | Biên dịch và test module với cấu hình gần dự án | Có thể thiếu môi trường, profile, dependency hoặc rule gate của CI |
| **CI** | Quy trình chính thức, report lưu theo commit, nhiều module và test | Có thể task bị skip, cache sai, timeout, upload/report lỗi |

Nếu IDE không báo nhưng CI còn báo, hãy xem:

1. CI đang phân tích **source/bytecode nào**?
2. Tool và rule version có giống nhau không?
3. CI có nhìn thấy **caller hoặc implementation** mà IDE chưa phân tích không?
4. CI có dùng classpath/annotation khác không?
5. Finding có bị dịch dòng do compiler hoặc code generation không?

Nếu CI không báo nhưng IDE còn báo, cũng phải xem liệu CI **có quét tệp** và rule tương ứng hay không. Không mặc định nơi có dấu xanh là nơi đúng.

## 19. Kiểm tra tác động lan truyền của một bản sửa

Một thay đổi ở method public, interface hoặc contract có thể ảnh hưởng nhiều caller:

```java
// Trước: trả null khi không tìm thấy.
static User findUser(String id);

// Sau: trả Optional<User> thay vì User nullable.
static java.util.Optional<User> findUser(String id);
```

Chữ ký trên là minh họa thiết kế API; đây là hai phương án thay đổi khác nhau, không phải các khai báo đồng thời trong cùng lớp.

Sau khi đổi, compiler có thể phát hiện caller trực tiếp chưa cập nhật, nhưng vẫn cần kiểm tra:

- Caller dùng `orElseThrow`, `orElse` hoặc `ifPresent` có đúng contract không?
- Đã xử lý null ở boundary và các wrapper liên phương thức chưa?
- Annotation của thư viện có còn nhất quán với API không?
- Serialization, reflection, dependency injection hay code sinh có bị ảnh hưởng?
- Test integration của module sử dụng API đã chạy chưa?
- Static analyzer có phát hiện misuse mới của `Optional.get()` hoặc bỏ qua return không?

### 19.1. Kiểm tra không chỉ một cảnh báo

Khi sửa lỗi resource, cần để ý use-after-close hoặc double-close. Khi sửa nullness, cần để ý silent fallback/authorization bypass. Khi sửa taint, cần để ý API parameter binding và resource cleanup. Khi sửa overflow, cần kiểm tra phạm vi số âm và đầu mút giá trị.

**Một patch tốt có thể giải quyết nhiều warning**, nhưng cũng có thể đổi trạng thái của những rule khác. Vì vậy, sau sửa phải chạy **toàn bộ bộ rule có liên quan**, không chỉ một rule gốc.

## 20. Báo cáo xác minh có thể kiểm toán

Một kết quả bàn giao tốt thường bao gồm:

```text
Change:
    CustomerLabel.format guards null according to documented contract.

Before:
    NPE rule R123, CustomerLabel.format, commit C1.
    Regression test nullInputBecomesEmptyLabel fails on C1.

After:
    Commit C2; Java/JDK and dependency versions recorded.
    Module compilation: PASS.
    Target regression tests: PASS (3 executed; 0 skipped).
    Module test suite: PASS.
    Static analyzer rule R123: complete; original finding absent.
    Related rules: no policy-violating NEW findings.
    Coverage: required units/rules fully analyzed.
    Analyzer errors/timeouts: none affecting required scope.

Decision:
    VERIFIED for declared rules, inputs and release policy.
    Remaining risk: tests and analyzer do not prove all possible behaviors.
```

Đây là **mẫu báo cáo minh họa**, không phải output thật đã chạy. Nó có giá trị vì người review có thể xác minh **đúng phiên bản, đúng test, đúng rule, đúng phạm vi**, thay vì chỉ nhận câu “đã fix”.

### 20.1. Lưu artifact nào?

- Diff mã nguồn liên quan và lý do thay đổi.
- Test mới, báo cáo test và thông tin số test đã thực thi.
- Báo cáo compiler/build và build ID.
- Report analyzer trước/sau hoặc link artifact có provenance.
- Rule set, tool version, source set/module/classpath.
- Danh sách finding `RESOLVED`, `PERSISTENT`, `NEW`.
- Trạng thái `SKIPPED`, `TIMED_OUT`, `ERROR`, baseline/suppression nếu có.
- Quyết định review và những rủi ro chưa giải quyết.

Không bắt buộc lưu mọi log dài vô hạn; cần giữ **đủ bằng chứng tái kiểm tra**, đặc biệt đối với rule security và thay đổi ở ranh giới hệ thống.

## 21. Tình huống tổng hợp: sửa lỗi nhưng CI vẫn không thể công nhận PASS

Giả sử một dịch vụ Java có ba module:

```text
app       : 80 class production
gateway   : 30 class production
billing   : 40 class production
Total     : 150 class production
```

Một cảnh báo NPE ở `gateway.TokenFilter` được sửa bằng guard thích hợp. Test mục tiêu đạt; compile của `gateway` thành công. Tuy nhiên, khi CI chạy lại static analysis:

```text
app:       80/80 class analyzed successfully
gateway:   0/30 class analyzed (task accidentally skipped)
billing:  38/40 class analyzed; 2 rule executions timed out

Total fully analyzed: 118/150
Reported findings:       0
```

Nếu cả 150 class đều là đơn vị bắt buộc cho rule đang xét, coverage thực thi là:

\[
118/150 \times 100\% \approx 78{,}67\%.
\]

Những nhận định đúng:

1. **Bản sửa có thể đã đúng theo compile và regression test**, nhưng chưa được xác minh lại bằng analyzer trên `gateway`.
2. `0 findings` chỉ nói không có finding được báo trong những phần có kết quả.
3. `gateway` bị skip, gồm chính class chứa finding gốc, nên **không thể gọi finding gốc đã resolved bằng static analysis**.
4. Hai đơn vị `billing` timeout làm phạm vi kiểm tra bắt buộc chưa hoàn tất.
5. **Gate cuối là INCOMPLETE**, không phải PASS.

### 21.1. Cần khắc phục thế nào?

- Sửa wiring task/CI để quét `gateway`.
- Xác minh artifact `gateway` mới được compile và đưa vào analyzer.
- Điều tra 2 timeout ở `billing` hoặc áp dụng ngoại lệ có policy rõ ràng.
- Chạy lại trên đúng commit và rule set.
- Đối chiếu report cũ/mới, test, finding và manifest.
- Chỉ khi trạng thái hoàn tất hợp lệ mới đưa ra kết luận theo quality gate.

Trường hợp này minh họa tại sao **biên dịch + test xanh + dashboard không finding** vẫn có thể thiếu một bước xác minh quan trọng.

## 22. Bài tập tự kiểm tra

### Bài 1 — Ba bước xác minh

Một developer sửa `name.trim()` gây NPE. `javac` thành công, JUnit test với input `"abc"` thành công, chưa chạy lại analyzer. Có thể gọi bản sửa đã được xác minh đầy đủ không? Thiếu bằng chứng gì?

### Bài 2 — Test trước và sau sửa

`CustomerLabel.format(null)` ném NPE ở bản cũ, nhưng contract mới quy định trả `""`. Đề xuất hai test: một test tái hiện bug và một test bảo toàn hành vi bình thường. Vì sao cần xác định contract trước khi viết assertion?

### Bài 3 — Bytecode stale

Tool phân tích `.class` vẫn báo finding sau khi file `.java` được sửa. Nêu ít nhất ba điều cần kiểm tra trước khi kết luận patch không hiệu quả.

### Bài 4 — Resource exception path

```java
InputStream in = Files.newInputStream(path);
int b = in.read();
in.close();
return b;
```

Một đường nào khiến stream owned chưa được đóng? Viết bản sửa bằng `try-with-resources` và cách test bằng một `InputStream` giả ném `IOException`.

### Bài 5 — Bỏ kết quả của immutable API

```java
String code = "  ADMIN  ";
code.trim();
checkRole(code);
```

Vì sao `checkRole` vẫn nhận chuỗi có khoảng trắng? Sửa thế nào và cần kiểm tra thêm rủi ro nghiệp vụ nào?

### Bài 6 — Cảnh báo SQL injection

Một PR thay nối chuỗi SQL thành `PreparedStatement`. Cần xác minh những điều gì ở compile, integration test và static analysis? Vì sao việc finding biến mất không đủ?

### Bài 7 — False positive

Rule nullness báo NPE ở `value.length()`, nhưng đường vào đây đã qua `if (value == null) return;` và không có phép gán lại local. Hãy mô tả loại bằng chứng cần ghi trước khi chọn annotation/suppression.

### Bài 8 — Report so sánh

Lần đầu có 6 findings, lần sau vẫn có 6. Có thể có tiến bộ không? Nêu một kịch bản cụ thể và cách đối chiếu đúng.

### Bài 9 — Task bị skip

Sau sửa, tool báo 0 finding nhưng task analyzer của module chứa code bị `NO-SOURCE` ngoài dự kiến. Trạng thái quality gate đúng là gì? Vì sao build xanh không đủ?

### Bài 10 — Test report thiếu

Một CI job báo `Tests: 0, Failures: 0` dù PR thêm 3 JUnit tests. Có thể coi regression tests đã đạt không? Cần kiểm tra đâu?

### Bài 11 — Thay đổi public API

Phương thức đổi từ trả nullable `User` sang `Optional<User>`. Những nhóm caller nào phải được kiểm tra, và cần những kiểm tra nào ngoài compiler?

### Bài 12 — Coverage

Có 120 class/rule unit bắt buộc, 108 hoàn tất, 7 bị skip và 5 timeout. Analyzer báo 0 finding. Tính coverage và nêu kết luận phù hợp.

### Bài 13 — Suppression

Một warning đã biến mất vì thêm suppression đúng vị trí, không đổi implementation. Có thể báo `RESOLVED_BY_CODE_CHANGE` không? Cần ghi trạng thái nào?

### Bài 14 — Quyết định phát hành

Compiler PASS, unit/integration tests PASS, static analyzer có hai critical findings trên phần đã quét và một module mandatory bị skip. Cần giữ những trạng thái nào trong báo cáo và có thể gọi quality gate tổng thể là PASS không?

### Gợi ý đáp án

- **Bài 1:** Chưa. Test chưa kiểm tra input null và chưa có bằng chứng analyzer đã chạy lại đủ phạm vi/rule. Cần test đúng contract, report static analysis mới và kiểm tra không có finding mới.
- **Bài 2:** Test `format(null) == ""` nên fail trên bản cũ và đạt sau sửa; test `format("  Lan  ") == "Lan"` giữ hành vi chuẩn hóa. Nếu contract yêu cầu từ chối null, assertion trả chuỗi rỗng là sai.
- **Bài 3:** Kiểm tra classfile mới có được compile không, đúng module/source set/commit không, analyzer có dùng classpath hoặc cache cũ không, rule/trace có còn đúng logic mới không.
- **Bài 4:** `read()` ném `IOException` trước `close()`. Dùng `try (InputStream owned = Files.newInputStream(path)) { return owned.read(); }`; test với stream giả ghi `closed = true` trong `close()` và ném khi `read()`.
- **Bài 5:** `String` immutable; `trim()` trả kết quả mới chứ không sửa receiver. Sửa `code = code.trim();`. Kiểm tra chuẩn hóa whitespace có được phép theo hợp đồng role/authorization không.
- **Bài 6:** Compile JDBC API/checked exceptions; integration test kết quả query và input đặc biệt; kiểm tra PreparedStatement bind value đúng placeholder; rerun taint rule và kiểm tra resource/exception path cùng scope đầy đủ.
- **Bài 7:** Ghi CFG path, guard chi phối dereference, trạng thái local không đổi, source/trace và cấu hình tool. Suppress chỉ khi đường nguy hiểm thật sự bất khả thi theo ngữ nghĩa Java.
- **Bài 8:** Có. Ví dụ 2 finding cũ được sửa và 2 finding mới xuất hiện. Phải so theo rule ID, method, trace/fingerprint và trạng thái hoàn tất, không chỉ đếm tổng.
- **Bài 9:** `INCOMPLETE`; class bắt buộc chưa được phân tích. Build xanh có thể chỉ là compile/test thành công hoặc wrapper chưa kiểm tra scope.
- **Bài 10:** Không. Kiểm tra JUnit test engine, task, source set, filter tên, profile, `@Disabled` và report số test thực thi.
- **Bài 11:** Direct caller, wrapper, downstream module, reflection/DI/serialization và các điểm sử dụng `Optional`; chạy compile, test behavior, integration test và rule nullness/misuse mới.
- **Bài 12:** `108/120 = 90%`. Gate `INCOMPLETE` vì 12 đơn vị bắt buộc chưa hoàn tất dù report 0 finding.
- **Bài 13:** Không. Ghi `SUPPRESSED` hoặc `ACCEPTED_BY_POLICY`, lý do và người review; nguyên nhân trong mã chưa được chứng minh là đã sửa.
- **Bài 14:** Giữ cả `FINDINGS_PRESENT` (2 critical) và `INCOMPLETE` (module bắt buộc bị skip). Không được gọi PASS; cần xử lý findings và scope thiếu theo release policy.

## 23. Checklist trước khi đánh dấu một warning là đã xử lý

- [ ] Đã ghi **rule ID, trace, location, tool/version và commit trước sửa**.
- [ ] Đã hiểu đường gây lỗi hoặc chứng cứ false positive, không sửa chỉ để xóa thông báo.
- [ ] Đã xác định **hợp đồng hành vi** trước khi chọn guard, default value, exception hoặc API mới.
- [ ] Có regression test có **oracle** rõ ràng; nếu khả thi, test fail trước sửa và pass sau sửa.
- [ ] Đã biên dịch đúng **module/source set/artifact** của patch, kể cả downstream caller khi đổi API.
- [ ] Unit test và integration/security test liên quan **đã thực sự chạy**, không bị skip.
- [ ] Đã kiểm tra đường **normal, return, throw, finally, ownership, alias và side effects** có liên quan.
- [ ] Bytecode analyzer đọc class/JAR **mới**, source analyzer đọc source **đúng commit**.
- [ ] Đã chạy lại **đúng rule và toàn bộ rule liên quan** với classpath/config thích hợp.
- [ ] Report trước/sau được so theo **logical finding/trace**, không chỉ số lượng.
- [ ] Đã phân loại **RESOLVED, PERSISTENT, NEW, SUPPRESSED, UNKNOWN** rõ ràng.
- [ ] Không có timeout, parser error, task `NO-SOURCE` ngoài dự kiến hoặc module/rule bắt buộc bị bỏ qua.
- [ ] Report/cached result khớp **commit, artifact, ruleset và tool version**.
- [ ] Quality gate phân biệt **PASS, FAIL, INCOMPLETE** và giữ findings ngay cả khi một phần phân tích lỗi.
- [ ] Đã lưu **bằng chứng ngắn gọn, kiểm toán được** để reviewer và CI có thể đối chiếu.

## 24. Tổng kết

**Biên dịch, kiểm thử và chạy lại phân tích tĩnh là ba lớp xác minh bổ trợ, không thay thế nhau.** Compiler kiểm tra tính hợp lệ của mã theo ngôn ngữ và build; test kiểm tra hành vi trên những tình huống có oracle; static analyzer suy luận về các khả năng và hợp đồng trên nhiều đường điều khiển/dữ liệu theo mô hình đã cấu hình.

Một bản sửa chỉ nên được coi là **đã xác minh trong phạm vi công bố** khi nguyên nhân finding đã được giải quyết, hành vi nghiệp vụ cần giữ đã được kiểm thử, và analyzer đã chạy lại **đúng mã, đúng artifact, đúng rule, đúng scope** với trạng thái hoàn tất hợp lệ. Nếu warning mất vì suppression, timeout, skipped module hoặc report cũ, đó không phải bằng chứng sửa thành công.

Thực hành tốt nhất là xây một vòng lặp có thể tái hiện: **đọc finding → xác định hợp đồng → tạo regression test → sửa mã → compile → chạy test → rerun analyzer → đối chiếu trace và coverage → review quality gate**. Khi IDE, build và CI đều cung cấp bằng chứng nhất quán, nhóm phát triển vừa giảm lỗi thật, vừa có căn cứ rõ ràng để xử lý false positive mà không che mất những rủi ro còn tồn tại.
