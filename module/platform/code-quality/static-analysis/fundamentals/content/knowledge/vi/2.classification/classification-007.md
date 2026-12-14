# Kiểm tra phong cách, tính đúng, hiệu năng, bảo mật và kiến trúc

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, phân tích tĩnh giúp xem xét mã nguồn và bytecode Java mà không cần thực thi mọi tình huống đầu vào. Công cụ có thể đọc cú pháp, dựng đồ thị luồng điều khiển (control-flow graph, CFG), theo dõi luồng dữ liệu (data-flow), áp dụng diễn giải trừu tượng (abstract interpretation) hoặc đối chiếu mẫu và quy tắc. Tuy nhiên, **“phân tích tĩnh” không phải một nhóm lỗi duy nhất**: cùng cách phân tích có thể phục vụ những mục tiêu khác nhau.

Bài học thuộc chương **Phân loại** này chia quy tắc kiểm tra thành năm nhóm thường gặp: **phong cách mã (style), tính đúng đắn (correctness), hiệu năng (performance), bảo mật (security) và kiến trúc (architecture)**. Việc phân loại giúp người phát triển chọn công cụ, xác định mức ưu tiên, đọc cảnh báo, nhận diện false positive và đặt bước kiểm tra phù hợp trong IDE, build, CI.

## 1. Phân loại theo điều gì?

Nên phân loại một quy tắc theo **thuộc tính chất lượng mà quy tắc muốn bảo vệ**, không chỉ theo tên công cụ hay kỹ thuật bên trong. Một công cụ có thể chứa nhiều nhóm quy tắc; một vấn đề thực tế cũng có thể nằm ở giao điểm của hai hoặc nhiều nhóm.

| Nhóm kiểm tra | Câu hỏi chính | Ví dụ tín hiệu | Mục tiêu xử lý |
| --- | --- | --- | --- |
| **Phong cách** | Mã có tuân thủ quy ước biểu đạt và trình bày không? | Tên biến sai quy ước, định dạng không thống nhất, import thừa | Giảm chi phí đọc, sửa, review và duy trì tính nhất quán |
| **Tính đúng** | Mã có nguy cơ tạo kết quả sai hoặc thất bại không mong muốn không? | Dereference có thể null, nhánh bất khả đạt, dùng sai API, rò rỉ tài nguyên | Ngăn bug và lỗi khi chạy |
| **Hiệu năng** | Cách cài đặt có nguy cơ dùng thời gian/bộ nhớ/tài nguyên không hợp lý không? | Phép tính lặp dư thừa, đối tượng được tạo nhiều lần, mẫu thao tác chi phí lớn | Tìm điểm đáng tối ưu và xác minh bằng đo đạc |
| **Bảo mật** | Dữ liệu không tin cậy hoặc quyền truy cập có thể dẫn tới hành vi nguy hiểm không? | SQL injection, command injection, bí mật nhúng mã, API mã hóa không phù hợp | Giảm khả năng bị khai thác và tác động của lỗ hổng |
| **Kiến trúc** | Phụ thuộc giữa các phần của hệ thống có tuân thủ thiết kế không? | Phụ thuộc ngược tầng, chu trình package, module truy cập API nội bộ | Giữ ranh giới, hướng phụ thuộc và khả năng thay đổi hệ thống |

Ví dụ, quy tắc phát hiện truy vấn SQL nối chuỗi từ dữ liệu HTTP có thể được xếp là **bảo mật** vì nguy cơ injection. Một quy tắc phát hiện việc nối chuỗi trong vòng lặp có thể được xếp là **hiệu năng** nếu quan tâm đến số lần cấp phát. Cả hai đều nhìn thấy phép nối chuỗi nhưng bảo vệ **hai thuộc tính khác nhau**.

### Hai trục không nên trộn lẫn

Phân loại theo mục tiêu ở trên **độc lập tương đối** với:

1. **Dạng đầu vào:** mã nguồn Java, AST, bytecode Java, dependency graph, cấu hình hoặc kết quả build.
2. **Kỹ thuật phân tích:** dò mẫu cú pháp, phân tích kiểu, CFG, data-flow/taint analysis, abstract interpretation, call graph, phân tích quan hệ giữa package/module.

Ví dụ, phát hiện lỗi null có thể dùng luồng điều khiển và dữ liệu; phát hiện SQL injection cần theo dõi nguồn dữ liệu không đáng tin đến điểm nguy hiểm; kiểm tra hướng phụ thuộc của module có thể dựa trên đồ thị import hoặc bytecode. **Không phải mọi rule đều cần phân tích liên thủ tục**: một quy tắc tên lớp chỉ cần cú pháp, trong khi truy vết dữ liệu qua nhiều phương thức đòi mô hình phức tạp hơn.

## 2. Nhóm phong cách (style và conventions)

**Mục tiêu:** mã nhất quán, dễ đọc và dễ bảo trì. Cảnh báo phong cách thông thường là nhận xét về cách viết, không mặc định chứng minh có bug.

Các chủ đề phổ biến gồm tên lớp/phương thức, độ dài dòng, khoảng trắng, sắp xếp import, vị trí dấu ngoặc, khai báo hằng, mức độ phức tạp hoặc các quy ước tổ chức code. Một số rule như “phương thức quá dài” nằm gần ranh giới giữa **phong cách**, **maintainability** và **code smell**: nó chỉ ra rủi ro duy trì chứ không chứng minh kết quả chạy sai.

Ví dụ Java:

```java
class user_service {
    int Get_total(int A,int B){return A+B;}
}
```

Theo một quy ước Java thông dụng, có thể viết rõ hơn:

```java
class UserService {
    int getTotal(int first, int second) {
        return first + second;
    }
}
```

Hai đoạn có cùng phép tính cho các đầu vào `int`; việc đổi tên và định dạng nhằm thống nhất quy ước. **Style không thay thế kiểm tra overflow**: phép cộng `int` trong cả hai đoạn vẫn có thể tràn số theo ngữ nghĩa Java.

**Cách xử lý:** tự động định dạng khi có formatter ổn định, áp dụng quy ước chung cho cả dự án, tránh để nhiều formatter xung đột. Quy tắc phong cách có tính chủ quan cao hơn nhiều quy tắc đúng/sai; cần cân nhắc giá trị đối với nhóm phát triển.

## 3. Nhóm tính đúng đắn (correctness và bug patterns)

**Mục tiêu:** phát hiện hành vi chương trình có thể sai với hợp đồng API, giả định kiểu hoặc điều kiện thực thi. Rule tính đúng thường kiểm tra:

- Khả năng `NullPointerException`, cast không hợp lệ hoặc nhánh logic mâu thuẫn.
- Sử dụng sai `equals`/`hashCode`, so sánh chuỗi bằng `==`, sai phạm vi biến hoặc điều kiện.
- Tài nguyên `InputStream`, `Connection`, `Lock` không được giải phóng đúng cách.
- Nguy cơ lỗi đồng thời như truy cập chia sẻ không an toàn, khóa không được nhả khi có ngoại lệ.
- Lỗi dùng API hoặc giá trị trả về bị bỏ qua khi API yêu cầu xử lý.

Ví dụ về vòng đời tài nguyên:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class ConfigReader {
    String firstLine(Path path) throws IOException {
        BufferedReader reader = Files.newBufferedReader(path);
        return reader.readLine(); // reader không được đóng ở đây
    }
}
```

Nếu phương thức mở thành công rồi trả về hoặc ném ngoại lệ, đối tượng `reader` không được đóng một cách xác định. Cách sửa dễ kiểm chứng:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class ConfigReader {
    String firstLine(Path path) throws IOException {
        try (BufferedReader reader = Files.newBufferedReader(path)) {
            return reader.readLine();
        }
    }
}
```

Rule có thể phát hiện mẫu “mở mà không đóng” trên AST hoặc bytecode, đôi khi cần suy luận nhiều đường đi điều khiển. Với API có cơ chế sở hữu tài nguyên đặc biệt, cảnh báo có thể là **false positive**: chẳng hạn tài nguyên được chuyển giao cho thành phần khác chịu trách nhiệm đóng. Khi đánh giá, cần đọc hợp đồng API và kiểm tra cả đường thành công lẫn đường ngoại lệ.

**Cách xử lý:** ưu tiên đối chiếu đường thực thi, hợp đồng kiểu và test tái hiện. Không sửa mù quáng chỉ để làm mất warning: ví dụ thêm `catch (Exception ignored)` có thể che bug và làm xấu tính đúng đắn.

## 4. Nhóm hiệu năng (performance)

**Mục tiêu:** phát hiện mẫu code **có khả năng** gây chi phí CPU, bộ nhớ, I/O hoặc truy cập mạng/cơ sở dữ liệu không cần thiết.

Ví dụ điển hình là nối chuỗi lặp lại khi xây dựng một chuỗi lớn:

```java
String joinLines(List<String> lines) {
    String result = "";
    for (String line : lines) {
        result = result + line + "\n";
    }
    return result;
}
```

Vì `String` bất biến, phép nối chuỗi qua nhiều vòng lặp có thể tạo chuỗi trung gian và sao chép dữ liệu liên tục; chi phí tăng đáng kể khi tổng độ dài đầu ra lớn. Một lựa chọn thích hợp hơn cho trường hợp này:

```java
String joinLines(List<String> lines) {
    StringBuilder builder = new StringBuilder();
    for (String line : lines) {
        builder.append(line).append('\n');
    }
    return builder.toString();
}
```

Ví dụ minh họa nguyên tắc, không có nghĩa mọi phép dùng `+` đều chậm: trình biên dịch/JVM có thể tối ưu các biểu thức nối chuỗi trong nhiều tình huống. Ngoài ra, code trên giả định `lines` là một danh sách hợp lệ và giữ nguyên ngữ nghĩa nối thêm dấu xuống dòng sau mỗi phần tử.

Một vài kiểu tín hiệu khác: tạo `Pattern` nhiều lần trong vòng lặp, gọi cùng phép tính đắt tiền nhiều lần, truy vấn N+1, đọc tệp lặp, tải nguyên tập dữ liệu lớn thay vì xử lý theo luồng. Không phải công cụ nào cũng suy ra được chi phí thực của truy vấn ORM hoặc mạng chỉ từ bytecode.

**Giới hạn quan trọng:** phát hiện tĩnh cho biết **nguy cơ hiệu năng**, không đo chính xác thời gian chạy. Chi phí còn phụ thuộc kích thước dữ liệu, độ nóng của đường thực thi, tối ưu của JIT, GC và hạ tầng. Trước khi thay đổi thuật toán hoặc cấu trúc dữ liệu, hãy đo bằng benchmark/profiler trên dữ liệu đại diện; so sánh trước và sau để tránh tối ưu sai chỗ.

## 5. Nhóm bảo mật (security)

**Mục tiêu:** tìm cách dữ liệu, thao tác hoặc cấu hình có thể vi phạm thuộc tính bảo mật, như tính bí mật, toàn vẹn và kiểm soát truy cập. Các rule phổ biến phát hiện dữ liệu không tin cậy đi vào **sink** nguy hiểm, thuật toán mã hóa không phù hợp, thông tin nhạy cảm lộ trong log, hoặc phân quyền thiếu kiểm tra tại điểm quan trọng.

Ví dụ SQL injection khi giá trị `name` đến từ người dùng:

```java
String sql = "SELECT id FROM users WHERE name = '" + name + "'";
try (Statement statement = connection.createStatement();
     ResultSet result = statement.executeQuery(sql)) {
    // Xử lý kết quả
}
```

Cách viết này cho phép dữ liệu của `name` tham gia **cú pháp SQL**. Khi dữ liệu không đáng tin và không được xử lý phù hợp, đây là nguy cơ injection. Sử dụng tham số truy vấn:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, name);
    try (ResultSet result = statement.executeQuery()) {
        // Xử lý kết quả
    }
}
```

Để tự phát hiện đường đi từ dữ liệu HTTP đến `executeQuery`, công cụ có thể dùng **taint analysis**:

```text
HTTP request parameter (source)
            |
            v
     Controller / service
            |
            v
   Query-string concatenation
            |
            v
  Statement.executeQuery (sink)
```

Đây là mô hình đơn giản hóa. Analyzer cần nhận diện **source**, **sink**, các bước truyền dữ liệu và thao tác làm dữ liệu trở nên an toàn khi phù hợp. Nếu dữ liệu đi qua reflection, framework, mã ngoài phạm vi hoặc API chưa được mô hình hóa, có thể xảy ra **false negative**. Ngược lại, nếu công cụ không hiểu đầy đủ cách giá trị được làm an toàn, nó có thể cảnh báo **false positive**.

**Chú ý:** `PreparedStatement` tham số hóa **giá trị**; tên bảng và cột được xây động vẫn cần thiết kế riêng, chẳng hạn tập định danh cho phép. Truy vấn tham số hóa không tự giải quyết lỗi phân quyền: người dùng có thể thực hiện truy vấn SQL hợp lệ nhưng vẫn xem được dữ liệu không được phép.

**Cách xử lý:** đánh giá khả năng khai thác theo đường dữ liệu, mức độ lộ tài sản và các biện pháp phòng vệ. Dùng kiểm thử bảo mật, review phân quyền và kiểm tra cấu hình để bổ sung cho kết quả tĩnh.

## 6. Nhóm kiến trúc (architecture và dependency rules)

**Mục tiêu:** kiểm soát quan hệ phụ thuộc và các ranh giới thiết kế trong hệ thống, chẳng hạn:

- Tầng API/controller không truy cập trực tiếp tầng persistence mà phải qua service theo quy ước của dự án.
- Module `domain` không phụ thuộc vào `infrastructure`.
- Các package hoặc module không tạo chu trình phụ thuộc.
- Chỉ một vùng được phép sử dụng API nội bộ, framework cụ thể hoặc lớp được đánh dấu.
- Mỗi bounded context có ranh giới tham chiếu được phép.

Ví dụ cấu trúc có chủ đích:

```text
com.example.api         --> com.example.service
com.example.service     --> com.example.domain
com.example.persistence --> com.example.domain
```

Nếu lớp ở `com.example.domain` lại import `com.example.persistence.SqlUserRepository`, ranh giới “domain không phụ thuộc persistence” bị phá vỡ. Đoạn mã có thể **biên dịch và chạy đúng** mà vẫn vi phạm thiết kế, gây khó test và tăng độ phụ thuộc khi thay đổi.

Quy tắc kiến trúc có thể được biểu diễn dưới dạng phép kiểm tra:

```text
RULE: No class in ..domain.. may depend on ..persistence..
INPUT: class/package dependency graph of compiled Java classes
FAIL WHEN: an edge from domain to persistence is found
```

Đây là **mã giả của một quy tắc**, không phải cú pháp cấu hình của công cụ cụ thể. Trong Java, có thể dùng **ArchUnit** trong test để kiểm tra phụ thuộc ở mức class/package, hoặc dùng **jdeps** để quan sát phụ thuộc của bytecode/module rồi áp quy tắc riêng. Dữ liệu suy ra từ import, bytecode và lời gọi tĩnh có thể không biểu diễn đầy đủ những liên kết động qua reflection hoặc cấu hình runtime.

**Cách xử lý:** đối chiếu với sơ đồ kiến trúc và quyết định thiết kế thực tế. Nếu thay đổi kiến trúc là hợp lệ, cập nhật quy tắc và tài liệu thiết kế có chủ đích; nếu không, sửa hướng phụ thuộc hoặc giới thiệu abstraction phù hợp. Tránh thêm suppression thường trực chỉ vì thay đổi cấu trúc khó thực hiện.

## 7. Tại sao một cảnh báo có thể thuộc nhiều nhóm?

Năm nhóm là **góc nhìn để ưu tiên và xử lý**, không phải những chiếc hộp luôn loại trừ nhau.

| Ví dụ | Nhóm chính thường chọn | Nhóm liên quan | Cần xác minh |
| --- | --- | --- | --- |
| Ghép chuỗi người dùng thành câu SQL | Bảo mật | Tính đúng | Nguồn dữ liệu, cách truy vấn, quyền truy cập |
| Không đóng kết nối cơ sở dữ liệu | Tính đúng | Hiệu năng/độ ổn định | Đường mở/đóng và khả năng cạn connection pool |
| Hàm dài và nhiều nhánh | Phong cách/bảo trì | Tính đúng | Độ phức tạp có che lỗi logic thực tế không |
| Tầng domain gọi trực tiếp adapter database | Kiến trúc | Bảo trì, khả năng kiểm thử | Hướng phụ thuộc có vi phạm nguyên tắc đã thống nhất không |
| Thuật toán xử lý O(n²) ở đường gọi thường xuyên | Hiệu năng | Tính sẵn sàng | Dữ liệu đầu vào, tần suất, đo CPU/latency |
| Sử dụng thư viện mã hóa hoặc API nguy hiểm | Bảo mật | Tính đúng | Ngữ cảnh, thuật toán, cách quản lý khóa và dữ liệu |

Do đó, **mức độ nghiêm trọng không suy ra chỉ từ nhóm**. Một lỗi phong cách đôi khi ngăn merge vì vi phạm chuẩn nhóm, còn một gợi ý hiệu năng có thể được hoãn khi chỉ tác động lên nhánh chạy rất ít. Ngược lại, một lỗ hổng bảo mật dễ khai thác có thể cần xử lý ngay dù số dòng code bị ảnh hưởng nhỏ.

Đừng đánh đồng:

- **Nhóm (category):** vấn đề thuộc thuộc tính chất lượng nào.
- **Severity/impact:** hậu quả có thể nặng đến đâu trong ngữ cảnh hiện tại.
- **Confidence:** bằng chứng của công cụ mạnh đến mức nào và khả năng cảnh báo đúng ra sao.
- **Priority:** khi nào nhóm quyết định sửa, dựa trên rủi ro, phạm vi, chi phí và yêu cầu phát hành.

## 8. Công cụ Java và cách đặt chúng vào quy trình

Các công cụ sau minh họa những **trọng tâm thường gặp**, không đại diện cho toàn bộ tính năng hay bảo đảm phát hiện của từng công cụ:

| Công cụ / cách tiếp cận | Phạm vi thường dùng | Đầu vào/điểm tích hợp thường gặp |
| --- | --- | --- |
| **Checkstyle**, formatter | Quy ước trình bày và phong cách Java | Mã nguồn, IDE, Maven/Gradle, CI |
| **PMD** | Nhiều rule về chất lượng mã, bug pattern và một số dấu hiệu hiệu năng | Mã nguồn, build, CI |
| **SpotBugs** | Bug pattern và các quy tắc mở rộng tương ứng | Bytecode `.class` sau biên dịch, build, CI |
| **Error Prone** | Mẫu lỗi Java có thể phát hiện trong quá trình biên dịch | Java compiler/build |
| **SonarJava/SonarQube** | Quy tắc chất lượng và bảo mật tùy cấu hình, báo cáo và chất lượng cổng | Phân tích dự án, CI và giao diện kết quả |
| **CodeQL/Semgrep** | Các truy vấn hoặc rule, bao gồm kiểm tra luồng dữ liệu cho những loại lỗ hổng được hỗ trợ | Source/code database, CI, review thay đổi |
| **ArchUnit**, **jdeps** | Kiểm thử ranh giới phụ thuộc / xem quan hệ phụ thuộc Java | Test code/bytecode hoặc công cụ JDK |

Trong thực tế, một dự án có thể dùng **formatter và Checkstyle** để phản hồi nhanh, **SpotBugs hoặc Error Prone** cho mẫu bug, bộ rule bảo mật cho luồng dữ liệu, và **ArchUnit** cho luật phân tầng. Mức tích hợp cụ thể phụ thuộc hệ sinh thái build và phiên bản công cụ; cần xem hướng dẫn của phiên bản đang sử dụng trước khi cấu hình.

### Gợi ý tích hợp theo vòng phản hồi

1. **Khi gõ code trong IDE:** chạy formatter, inspection và rule nhanh để sửa vấn đề đơn giản trước khi commit.
2. **Khi build/test cục bộ:** áp dụng quy tắc phong cách, bug pattern và các luật kiến trúc có thể chạy nhanh, nhất quán với CI.
3. **Khi mở pull request:** chạy phân tích trên đúng commit và đủ module liên quan; gắn kết quả với đường dẫn, rule id, severity, bằng chứng và trạng thái job.
4. **Trong CI chuyên sâu hoặc định kỳ:** phân tích bảo mật liên module, phụ thuộc và những bộ rule chi phí cao; xử lý tồn đọng bằng baseline có chủ đích.
5. **Khi đánh giá hiệu năng:** ưu tiên profiler/benchmark để kiểm chứng tác động trong workload đại diện sau khi nhận gợi ý từ phân tích tĩnh.

Một pipeline khái niệm:

```text
Source Java
   |
   +--> Formatter / style checks ------------------+
   |                                               |
   +--> Compile --> Bytecode --> bug patterns ------+--> Report / gate --> Review
   |                     |                         |
   |                     +--> architecture rules ---+
   |
   +--> Security rules / data-flow checks ----------+
   |
   +--> Tests and performance evidence -------------+
```

Không phải công cụ nào cũng bắt buộc chạy đúng theo luồng này: có công cụ làm việc trên source và AST, có công cụ cần classpath hoặc bytecode đã biên dịch, và có công cụ chạy trực tiếp trong compiler. **Kiểm tra job thành công hay bị bỏ qua** quan trọng ngang với việc đọc số cảnh báo.

### Đọc và phân loại một finding

Giả sử CI cho kết quả:

```text
Rule: resource-not-closed
File: ConfigReader.java
Location: method firstLine
Category: correctness
Severity: medium (theo profile của dự án)
Evidence: opened reader may exit without close
```

Thay vì chỉ nhìn nhãn `medium`, hãy kiểm tra:

1. **Quy tắc bảo vệ thuộc tính gì?** Ở đây là đóng tài nguyên đúng vòng đời, nhóm tính đúng.
2. **Đường thực thi nào tạo rủi ro?** Có thể thoát bằng `return` hoặc exception trước `close` không?
3. **Điều kiện và giả định là gì?** Có cơ chế chuyển giao quyền sở hữu hoặc tự động đóng ở nơi khác không?
4. **Mức độ ảnh hưởng thực tế?** Lời gọi có thường xuyên không, tài nguyên có khan hiếm không?
5. **Sửa và xác minh thế nào?** Áp dụng `try-with-resources`, chạy lại rule và kiểm tra test phù hợp.

Với những finding khác, cách trả lời thay đổi: security cần xem đường source → sink và đường khai thác; performance cần benchmark; architecture cần so sánh với ranh giới thiết kế. Không có một cách “fix tất cả warning” áp dụng được cho mọi nhóm.

## 9. Giới hạn của việc phân loại và kết quả công cụ

Phân tích tĩnh là một nguồn bằng chứng quan trọng nhưng không bao phủ toàn bộ hành vi hệ thống:

- **False positive:** công cụ báo một nguy cơ nhưng trong bối cảnh thực tế đường đi đó không thể xảy ra, hoặc thuộc tính vẫn được bảo đảm.
- **False negative:** lỗi thực tồn tại nhưng rule bị tắt, phạm vi thiếu, mô hình không nhận diện được hoặc công cụ không hỗ trợ loại lỗi đó.
- **Phụ thuộc cấu hình:** suppression, rule profile, severity threshold, phiên bản JDK, classpath và phạm vi module có thể làm thay đổi kết quả.
- **Giới hạn runtime:** lưu lượng thực, dữ liệu sản xuất, ngoại lệ từ dịch vụ ngoài, tối ưu JIT và mô hình phân quyền triển khai có thể không hiện diện đầy đủ trong phân tích tĩnh.
- **Chất lượng kiến trúc không hoàn toàn máy móc:** công cụ có thể chứng minh có cạnh phụ thuộc vi phạm quy tắc đã viết; bản thân lựa chọn quy tắc có phù hợp với nghiệp vụ hay không vẫn cần người thiết kế quyết định.

Ngay cả khi tất cả nhóm trả về **0 finding**, kết luận phù hợp là “không có cảnh báo được báo cáo **trong phạm vi và cấu hình đã kiểm tra**”. Đây không phải chứng nhận ứng dụng không còn bug, rủi ro hiệu năng hay lỗ hổng. Cần bổ sung code review, unit/integration test, test bảo mật, đo hiệu năng và review kiến trúc dựa trên yêu cầu.

## 10. Bài tập phân loại và ưu tiên

Hãy gán mỗi tình huống vào **nhóm chính**, nêu nhóm phụ nếu cần, và chọn loại bằng chứng cần kiểm tra trước khi quyết định sửa:

1. Một lớp Java được đặt tên `order_service` trong dự án theo quy ước PascalCase.
2. `InputStream` mở trong phương thức nhưng không đóng ở đường `return` sớm.
3. Một vòng lặp xử lý hàng trăm nghìn phần tử dùng phép nối `String` lặp lại.
4. Tham số HTTP được nối vào câu SQL thực thi qua `Statement`.
5. Tầng domain import trực tiếp lớp triển khai JDBC ở tầng infrastructure, trái với quy tắc dự án.
6. Một phương thức dùng `==` để so sánh nội dung hai đối tượng `String`.
7. Pipeline thông báo “0 findings” nhưng job kiểm tra bảo mật bị bỏ qua khi module không biên dịch được.

**Đáp án tham khảo:**

| Tình huống | Nhóm chính | Việc cần kiểm chứng |
| --- | --- | --- |
| 1 | Phong cách | Quy ước đặt tên và phạm vi áp dụng |
| 2 | Tính đúng | Quyền sở hữu và đường đóng tài nguyên, cả khi có exception |
| 3 | Hiệu năng | Kích thước dữ liệu, chi phí cấp phát, kết quả benchmark |
| 4 | Bảo mật | Nguồn dữ liệu, đường tới sink, tham số hóa và quyền |
| 5 | Kiến trúc | Ranh giới thiết kế, đồ thị phụ thuộc và quyết định kiến trúc |
| 6 | Tính đúng | Ý định so sánh tham chiếu hay giá trị; test theo hợp đồng |
| 7 | Không phải finding “sạch” hợp lệ | Trạng thái job, artifact phân tích và lý do skip; sửa build rồi chạy lại |

Tình huống 2 có thể ảnh hưởng hiệu năng/tính sẵn sàng nếu tài nguyên bị cạn; tình huống 4 cũng có thể gây lỗi tính đúng; tình huống 7 là **vấn đề độ tin cậy của quy trình kiểm tra**, không nên tự gán thành “không có lỗi bảo mật”.

## 11. Tóm tắt kiến thức

- **Phong cách** bảo vệ tính nhất quán; **tính đúng** tìm bug; **hiệu năng** gợi ý chi phí; **bảo mật** tìm đường khai thác/rủi ro; **kiến trúc** bảo vệ ranh giới phụ thuộc.
- **Nhóm của rule, kỹ thuật phân tích, mức nghiêm trọng và độ tin cậy là các khái niệm khác nhau.**
- Cùng một công cụ có thể hỗ trợ nhiều nhóm; cùng một đoạn mã có thể tạo cảnh báo của nhiều nhóm.
- Việc sửa cần theo **bằng chứng của loại rủi ro**: test cho tính đúng, benchmark cho hiệu năng, kiểm tra nguồn–đích dữ liệu cho bảo mật và đồ thị phụ thuộc cho kiến trúc.
- Khi đưa công cụ Java vào **IDE, build và CI**, phải kiểm tra phạm vi, phiên bản, rule profile, trạng thái job và các finding bị ẩn; **0 cảnh báo không đồng nghĩa 0 lỗi**.
