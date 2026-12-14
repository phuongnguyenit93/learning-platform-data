# Checkstyle và kiểm tra quy ước trên mã nguồn Java

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta học về phân tích tĩnh mã nguồn và bytecode Java, từ đồ thị luồng điều khiển (CFG), luồng dữ liệu, diễn giải trừu tượng đến các quy tắc phát hiện lỗi và nguy cơ bảo mật. Không phải mọi công cụ phân tích tĩnh đều cần chứng minh hành vi runtime. Một nhóm công cụ quan trọng tập trung vào **quy ước viết mã có thể kiểm tra tự động**: đặt tên, import, dấu cách, cấu trúc block, tài liệu API và một số giới hạn độ phức tạp.

**Checkstyle** là một công cụ Java thuộc nhóm đó. Nó đọc mã nguồn Java, phân tích cấu trúc cú pháp và áp dụng những **check** được cấu hình. Mục tiêu chính là giúp nhóm phát triển giữ một bộ quy ước nhất quán, giảm tranh luận lặp lại trong code review và phát hiện sớm những sai khác với chính sách mã nguồn.

Bài học thuộc chương **Công cụ Java**, với chủ đề **“Checkstyle và kiểm tra quy ước trên mã nguồn Java”**, sẽ giải thích Checkstyle có thể và không thể làm gì, cách một rule cấu hình vào cây `Checker`/`TreeWalker`, cách đọc warning, chạy trên các source set Java, tích hợp Gradle/Maven/IDE/CI và quản lý ngoại lệ có trách nhiệm.

**Điểm mấu chốt:** Một báo cáo Checkstyle `PASS` có nghĩa **những quy tắc đã được cấu hình đã được kiểm tra theo phạm vi và chính sách của lần chạy**; nó không chứng minh mã Java không có `NullPointerException`, SQL injection hay resource leak.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **Checkstyle** thuộc loại kiểm tra nào và phân biệt nó với Java compiler, formatter và công cụ phân tích luồng dữ liệu.
2. Đọc một cấu hình Checkstyle XML có `Checker`, `TreeWalker` và những check cụ thể.
3. Nhận biết các nhóm quy tắc: **naming, imports, whitespace, braces, Javadoc, kích thước và độ phức tạp**.
4. Dự đoán những cảnh báo có thể xuất hiện từ một ví dụ Java và sửa mã đúng quy ước mà không làm đổi nghiệp vụ.
5. Hiểu Checkstyle phân tích **source code/AST** như thế nào và vì sao không nên xem nó như công cụ chứng minh hành vi runtime.
6. Thiết lập cách chạy Checkstyle về mặt khái niệm trong **Gradle**, **Maven**, IDE và CI; biết chỗ nào phải điều chỉnh theo phiên bản.
7. Phân biệt tắt check, giới hạn phạm vi source, lọc báo cáo và suppression; biết cách kiểm chứng rule còn hoạt động.
8. Xây bộ quy ước đủ nhất quán nhưng không tạo quá nhiều nhiễu, đặc biệt cho mã sinh, test và dự án Java đa module.
9. Đọc lỗi cấu hình, vị trí, severity và tình trạng job trước khi kết luận việc kiểm tra thành công.

## 2. Checkstyle là gì và giải quyết vấn đề nào?

Checkstyle đọc tệp nguồn Java, phân tích những thành phần có thể xác định từ source và kiểm tra xem chúng có thỏa **quy ước đã khai báo** không.

Ví dụ những câu hỏi thích hợp với Checkstyle:

- Tên class có tuân mẫu `PascalCase` hay không?
- Tên method/biến có theo quy ước đặt tên của dự án không?
- Có dùng wildcard import `import java.util.*;` khi chính sách cấm không?
- Nhánh `if` có dùng cặp ngoặc nhọn theo chính sách không?
- Một dòng có dài quá giới hạn cấu hình không?
- Có whitespace nhất quán quanh operator và sau dấu phẩy không?
- Tài liệu Javadoc có hiện diện cho những API được quy định không?
- Một method có vượt ngưỡng độ dài hoặc độ phức tạp cấu trúc được cấu hình không?

Checkstyle **không phải một quy chuẩn Java duy nhất**. Cùng một đoạn Java hợp lệ có thể đạt ở dự án A nhưng bị cảnh báo ở dự án B vì hai nhóm chọn chính sách khác nhau.

### 2.1. Các kết quả cần phân biệt

| Kết quả | Ý nghĩa phù hợp |
| --- | --- |
| **Java biên dịch thành công** | Mã thỏa các kiểm tra biên dịch của JDK trong cấu hình hiện tại |
| **Checkstyle đạt** | Các check đang bật không phát hiện vi phạm vượt chính sách/gate tương ứng |
| **Formatter chạy thành công** | Mã đã được biến đổi theo một bộ quy tắc định dạng |
| **Unit tests đạt** | Các test đã chạy và không thất bại |
| **Phân tích nullness/taint đạt** | Không có finding theo rule, phạm vi và giả định của engine cụ thể |
| **Ứng dụng an toàn** | Một phát biểu mạnh hơn rất nhiều; cần chứng cứ riêng cho từng thuộc tính |

Không nên đánh đồng các dòng trong bảng.

### 2.2. Giá trị trong quy trình nhóm

Với một dự án nhiều người cùng sửa code, Checkstyle có thể:

1. Đưa những quy ước lặp lại ra khỏi nhận xét thủ công trong PR.
2. Giúp người mới nhận biết định dạng, cách đặt tên và tổ chức source mong đợi.
3. Phát hiện lệch quy ước tại IDE hoặc build trước khi thay đổi được merge.
4. Duy trì tính nhất quán giữa nhiều module nếu cùng dùng một cấu hình đã duyệt.
5. Tạo kết quả có thể tự động hóa để CI đưa ra trạng thái đạt/không đạt.

Những lợi ích này có giá trị riêng, dù Checkstyle không tự chứng minh mã không có lỗi logic.

## 3. Checkstyle nằm ở đâu trong hệ công cụ phân tích Java?

Trong hệ sinh thái Java, nhiều công cụ có thể được gọi chung là “static analysis”, nhưng mục tiêu và nguồn dữ liệu khác nhau:

| Loại kiểm tra | Câu hỏi chính | Giới hạn cần hiểu |
| --- | --- | --- |
| **Checkstyle** | Source có theo quy ước cú pháp, tài liệu, cấu trúc? | Không mặc nhiên có toàn bộ phân tích giá trị runtime |
| **Java compiler (`javac`)** | Source có hợp lệ và biên dịch được theo JDK/configuration? | Biên dịch được không đồng nghĩa logic đúng |
| **Formatter** | Có thể tự viết lại spacing, indent, line breaks nhất quán? | Không thay thế tất cả naming/Javadoc/rule kiến trúc |
| **AST-oriented linter khác** | Source có các mẫu cần cấm/khuyến nghị không? | Cần xem chính xác tập rule |
| **Bytecode static analyzer** | Có những mẫu bug trong compiled classes không? | Phụ thuộc bytecode, thư viện, rule |
| **Data-flow/taint analyzer** | Dữ liệu hoặc trạng thái nguy hiểm có thể chảy tới sink không? | Phụ thuộc CFG, call graph, summary, độ nhạy |
| **Dependency/security scanner** | Artifact/dependency có vấn đề được ghi nhận không? | Không tự chứng minh source Java an toàn |

Ví dụ, Checkstyle có thể phát hiện một method đặt tên sai và thiếu ngoặc nhọn, nhưng **không nên dùng kết quả Checkstyle để kết luận** rằng method đó không thể ném `NullPointerException` hoặc đưa input không tin cậy vào truy vấn SQL.

### 3.1. Một đoạn mã có thể đúng style nhưng sai chức năng

~~~java
final class PriceCalculator {
    static int averagePrice(int total, int count) {
        return total / count;
    }
}
~~~

Tên method/class và spacing có thể thỏa các quy tắc Checkstyle mẫu. Nhưng lời gọi `averagePrice(100, 0)` ném `ArithmeticException`.

Muốn tìm lỗi này, cần hợp đồng `count != 0`, kiểm thử và/hoặc công cụ phân tích giá trị có liên quan. **Không có cảnh báo Checkstyle không phải bảo đảm không chia cho 0.**

### 3.2. Một đoạn mã sai style vẫn có thể chạy đúng

~~~java
final class user_service {
    static void printValue( int number ){
        if(number > 0)
            System.out.println(number);
    }
}
~~~

Đoạn này có thể biên dịch và chạy theo ý nghĩa đơn giản, nhưng vi phạm nhiều quy ước có thể cấu hình: tên class, khoảng trắng và thiếu cặp `{ }` quanh thân `if`.

**Vi phạm quy ước không đồng nghĩa chương trình không chạy.** Đó vẫn là vấn đề chất lượng mã nếu đội đã thống nhất quy tắc ấy.

## 4. Checkstyle làm việc với mã nguồn Java như thế nào?

Một bức tranh rút gọn:

~~~mermaid
flowchart TD
    A["Tệp .java thuộc phạm vi scan"] --> B["Java lexer/parser của Checkstyle"]
    B --> C["Cấu trúc cú pháp và AST"]
    C --> D["Checker / TreeWalker và các check đã bật"]
    D --> E["Audit events: vị trí, message, severity, check"]
    E --> F["Bộ lọc/suppression và adapter báo cáo"]
    F --> G["Console/XML/HTML hoặc tích hợp IDE, build, CI"]
    H["Cấu hình checkstyle.xml"] --> D
~~~

Đây là sơ đồ **khái niệm**; thứ tự suppression và xuất báo cáo có thể khác theo cách công cụ được cấu hình hoặc tích hợp.

Checkstyle sử dụng những thành phần của Java source và cây cú pháp để chạy nhiều kiểm tra. Nó biết về các token và cấu trúc như:

- `CLASS_DEF`, `METHOD_DEF` và khai báo biến.
- `LITERAL_IF`, `LITERAL_FOR` và các nhánh lệnh.
- `IMPORT`, modifier, parameter, operator và dấu câu.
- Comment, Javadoc hoặc dữ liệu tệp, tùy check.

Một số check hoạt động ở mức **tệp/văn bản**, ví dụ độ dài dòng; số khác cần **AST và token**.

### 4.1. Source-based không cần có nghĩa “chỉ regex”

Checkstyle không đơn thuần tìm tất cả chuỗi `if` bằng regex. Một check cú pháp có thể phân biệt token `if` của câu lệnh với cùng chuỗi nằm trong comment hoặc string literal.

Tuy vậy, **đọc được AST** không đồng nghĩa công cụ dựng tất cả đường chạy, giữ trạng thái trừu tượng cho heap hay chứng minh data-flow liên phương thức như một SAST engine chuyên biệt.

### 4.2. Phạm vi source so với bytecode

Checkstyle chủ yếu phân tích **tệp nguồn Java**. Những lệnh compiler sinh ra, bytecode của thư viện không có source hoặc class tạo lúc runtime **không tự trở thành những source targets của Checkstyle**.

Nếu mục tiêu là kiểm tra code style của SDK chỉ có `.jar` và không có `.java`, không nên giả định Checkstyle có thể khôi phục toàn bộ source rồi áp dụng naming/whitespace như với file gốc. Cần chọn công cụ hoặc phạm vi khác theo mục tiêu.

### 4.3. Phiên bản Java ảnh hưởng parser

Khi dự án dùng cú pháp Java mới, ví dụ record, pattern matching hoặc những dạng switch mới, phải xác minh **phiên bản Checkstyle đang dùng hỗ trợ ngữ pháp Java của source**. Một lỗi parse do phiên bản cũ không phải finding style của mã nghiệp vụ.

## 5. Cây cấu hình: Checker, TreeWalker và check cụ thể

Checkstyle thường đọc một **tệp cấu hình XML**. Trong đó:

- `Checker` là module gốc, điều phối việc kiểm tra và những module hoạt động ở mức tệp.
- `TreeWalker` duyệt cây cú pháp Java cho các check cần AST/token.
- Những `module` con tương ứng với các check hoặc filter được hỗ trợ.
- `property` cung cấp các giá trị cấu hình, như độ dài dòng tối đa.

**Không phải mọi module đều được đặt dưới `TreeWalker`.** Ví dụ `LineLength` được cấu hình trực tiếp dưới `Checker`; những check AST như `MethodName` hoặc `NeedBraces` thường là con của `TreeWalker`.

### 5.1. Cấu hình XML hoàn chỉnh ở mức nhập môn

Đây là **ví dụ cơ bản theo cú pháp Checkstyle**, cần kiểm tra lại với đúng phiên bản Checkstyle mà dự án sử dụng:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">

<module name="Checker">
    <property name="charset" value="UTF-8"/>

    <!-- Check cấp file: không đặt dưới TreeWalker. -->
    <module name="LineLength">
        <property name="max" value="120"/>
    </module>

    <module name="TreeWalker">
        <module name="TypeName"/>
        <module name="MethodName"/>
        <module name="AvoidStarImport"/>
        <module name="UnusedImports"/>
        <module name="NeedBraces"/>
        <module name="WhitespaceAround"/>
    </module>
</module>
~~~

Ví dụ này nêu một bộ quy ước nhỏ, **không phải toàn bộ tập rule** và không mặc định phù hợp mọi dự án.

### 5.2. Cách đọc từng nhóm XML

| Khai báo | Tác dụng khái quát |
| --- | --- |
| `Checker` | Module gốc của cấu hình |
| `charset = UTF-8` | Xác định bộ mã nguồn theo thuộc tính cấu hình |
| `LineLength max = 120` | Kiểm tra giới hạn độ dài dòng theo quy tắc và ngoại lệ được check hỗ trợ |
| `TreeWalker` | Duyệt AST cho những check cú pháp |
| `TypeName` | Quy ước tên kiểu |
| `MethodName` | Quy ước tên method |
| `AvoidStarImport` | Hạn chế import dạng dấu sao |
| `UnusedImports` | Kiểm tra import không được dùng theo khả năng của check |
| `NeedBraces` | Kiểm tra cặp ngoặc nhọn ở những cấu trúc được cấu hình |
| `WhitespaceAround` | Kiểm tra khoảng trắng quanh những token/operator được hỗ trợ |

**Đừng đoán Checkstyle sẽ tự bật một check chỉ vì tên nghe hợp lý.** Check nào hoạt động phụ thuộc cây cấu hình thực sự được nạp, điều kiện của check và phiên bản parser.

### 5.3. XML hợp lệ chưa chắc là cấu hình chạy đúng

Một tệp XML có thể parse như XML nhưng chứa:

- Tên module sai.
- Property không được hỗ trợ bởi phiên bản hiện tại.
- Check đặt sai module cha.
- File suppression không tìm thấy.
- Biểu thức regex không hợp lệ.
- Cấu hình quá rộng không phù hợp Java source level.

Cần xem **exit code và lỗi cấu hình**. Không nên coi việc scanner không sinh finding vì cấu hình không nạp được là một kết quả đạt.

## 6. Các nhóm quy tắc Checkstyle thường dùng

Bảng sau chia theo **mục đích**, không phải tên nhóm chính thức cố định cho mọi phiên bản.

| Nhóm | Check ví dụ | Điều cần xem xét |
| --- | --- | --- |
| **Naming** | `TypeName`, `MethodName`, `MemberName`, `ConstantName` | Quy ước theo loại symbol; khác biệt với generated code |
| **Imports** | `AvoidStarImport`, `UnusedImports`, `CustomImportOrder` | Cấu trúc import có nhất quán? |
| **Whitespace** | `WhitespaceAround`, `WhitespaceAfter`, `NoWhitespaceBefore` | Dấu cách quanh operator, dấu phẩy, token |
| **Block/structure** | `NeedBraces`, `LeftCurly`, `RightCurly` | Ngoặc nhọn và cách viết khối điều khiển |
| **Javadoc** | `MissingJavadocMethod`, `JavadocMethod`, `JavadocType` | Tài liệu API cần áp cho phạm vi nào? |
| **Size/complexity** | `LineLength`, `MethodLength`, `CyclomaticComplexity` | Ngưỡng cảnh báo về khả năng bảo trì |
| **Design/style** | `VisibilityModifier`, `FinalClass` và các check khác | Phù hợp kiến trúc và conventions dự án không? |

Tên check và property có thể thay đổi hoặc yêu cầu cấu hình riêng theo phiên bản Checkstyle; nên xác minh với danh mục check của phiên bản tích hợp khi triển khai.

### 6.1. Naming: convention là hợp đồng của nhóm

~~~java
final class customer_service {
    void CalculateTotal() {
        // ...
    }
}
~~~

Một bộ quy tắc naming phổ biến có thể mong đợi tên class như `CustomerService` và method như `calculateTotal`.

~~~java
final class CustomerService {
    void calculateTotal() {
        // ...
    }
}
~~~

Đổi tên có thể ảnh hưởng code khác, reflection, serialization, API công khai hoặc tên được framework tham chiếu. Vì vậy, **đừng tự động đổi tên public symbol** khi chưa kiểm tra khả năng tương thích; một finding style vẫn cần giải pháp refactor đúng ngữ cảnh.

### 6.2. Imports: dấu sao và import dư

~~~java
import java.util.*;
~~~

Nếu `AvoidStarImport` được bật, import bằng dấu sao có thể bị cảnh báo. Một lựa chọn rõ ràng hơn:

~~~java
import java.util.ArrayList;
import java.util.List;
~~~

`UnusedImports` có thể phát hiện những import không được tham chiếu trong tệp theo cơ chế check. Đây là kiểm tra về source organization, không tự phát hiện security bug.

### 6.3. Whitespace và braces

~~~java
static void show(int value) {
    if(value>0)
        System.out.println(value);
}
~~~

Với bộ rule minh họa ở mục 5, code có thể bị báo vì thiếu khoảng trắng quanh `>` và thiếu ngoặc nhọn cho `if`.

~~~java
static void show(int value) {
    if (value > 0) {
        System.out.println(value);
    }
}
~~~

Hai đoạn có cùng ý nghĩa cho ví dụ đơn giản này, nhưng đoạn thứ hai dễ đọc hơn và thỏa kiểu quy ước đã cấu hình.

### 6.4. Javadoc là vấn đề về phạm vi public API

Ví dụ:

~~~java
public final class Money {
    public int units() {
        return 0;
    }
}
~~~

Một dự án thư viện công khai có thể yêu cầu Javadoc cho public methods; một ứng dụng nội bộ có thể yêu cầu ít hơn. Cần quyết định:

- Có bắt buộc Javadoc cho public/protected methods không?
- Có ngoại lệ cho override, method nhỏ hoặc test không?
- Quy tắc nào kiểm tra **thiếu Javadoc**, quy tắc nào kiểm tra **cấu trúc/nội dung Javadoc**?
- Việc cưỡng chế có dẫn tới comment rỗng chỉ để vượt gate không?

Mục tiêu là tài liệu hữu ích, không phải làm tăng số dòng comment một cách hình thức.

### 6.5. Độ dài và độ phức tạp chỉ là tín hiệu bảo trì

Một method dài hoặc có cyclomatic complexity cao có thể khó kiểm thử, nhưng ngưỡng như `120` ký tự mỗi dòng hay một giới hạn complexity là **chính sách chất lượng**, không phải định lý “vượt ngưỡng thì có bug”.

Không được kết luận method dưới ngưỡng complexity là an toàn về logic hoặc performance; Checkstyle không tự kiểm chứng mọi đường chạy chỉ qua số nhánh.

## 7. Thực hành phân tích một ví dụ Java

Giả sử dự án áp dụng cấu hình ở mục 5, và file có:

~~~java
import java.util.*;

final class order_service {
    static void print_count( int count ){
        if(count>0)
            System.out.println(count);
    }
}
~~~

### 7.1. Các finding dự kiến theo nhóm

| Vị trí/biểu thức | Rule liên quan | Vì sao? |
| --- | --- | --- |
| `import java.util.*;` | `AvoidStarImport` | Wildcard import bị cấm theo cấu hình |
| `order_service` | `TypeName` | Không theo quy ước tên kiểu được check áp dụng |
| `print_count` | `MethodName` | Không theo quy ước tên method |
| `print_count( int count )` | Các check whitespace phù hợp nếu đã bật | Spacing không nhất quán với chính sách |
| `if(count>0)` | `WhitespaceAround` và check whitespace tương ứng | Khoảng trắng quanh operator |
| `if` không có `{ }` | `NeedBraces` | Thân nhánh thiếu ngoặc nhọn |

**Lưu ý kỹ thuật:** Không phải **mọi** lỗi spacing trong bảng đều do `WhitespaceAround` phát hiện. Một số vị trí cần check khác như `WhitespaceAfter`, `ParenPad` hoặc check tương ứng; muốn phát cảnh báo cho dấu cách sau dấu `(`, phải bật check thích hợp. `UnusedImports` có thể còn báo import thừa theo cơ chế check. Bảng chỉ giải thích những quy ước có thể cần xét, không phải output chính xác từng dòng của scanner.

### 7.2. Một phiên bản cải thiện

~~~java
final class OrderService {
    static void printCount(int count) {
        if (count > 0) {
            System.out.println(count);
        }
    }
}
~~~

Đoạn trên loại wildcard import và đặt lại tên/ngoặc theo quy ước thường gặp. Nhưng trước khi merge, người học cần:

1. Kiểm tra file name và package/visibility có phù hợp cấu trúc project không.
2. Xác nhận không có caller hoặc framework phụ thuộc tên method cũ.
3. Biên dịch và chạy test để bảo vệ hành vi.
4. Chạy Checkstyle với **đúng config** để xác minh cảnh báo thật sự được giải quyết.
5. Kiểm tra các rule khác ngoài ví dụ; không khẳng định đoạn code đạt mọi preset chỉ bằng mắt.

### 7.3. Phân biệt sửa style với sửa bug

Một lỗi logic ví dụ:

~~~java
static int divide(int numerator, int divisor) {
    return numerator / divisor;
}
~~~

Code có thể đạt style nhưng vẫn gây lỗi khi `divisor == 0`. Đừng “sửa Checkstyle” bằng cách sửa một phép toán nghiệp vụ không liên quan; muốn kiểm tra logic phải dùng test, hợp đồng và công cụ phân tích phù hợp.

## 8. Tự viết quy ước hay dùng bộ cấu hình có sẵn?

Checkstyle có các cấu hình mẫu theo những phong cách quy ước phổ biến, thường được nhắc tới như **Google Java Style** hoặc **Sun Checks**. Chúng hữu ích để khởi đầu, nhưng không mặc định phù hợp tuyệt đối với mọi codebase hoặc Java version.

### 8.1. Chọn baseline dựa trên mục tiêu

| Chiến lược | Ưu điểm | Điểm cần cân nhắc |
| --- | --- | --- |
| **Dùng preset có sẵn** | Bắt đầu nhanh, có hệ quy ước tương đối đồng bộ | Có thể không hợp code cũ hoặc nhóm |
| **Tự chọn check từ đầu** | Kiểm soát chính sách và mức nhiễu | Tốn công, dễ thiếu tính nhất quán |
| **Preset rồi điều chỉnh có kiểm soát** | Cân bằng giữa chuẩn hóa và thực tế | Cần ghi nhận khác biệt, lý do và version |
| **Chính sách theo từng source set** | Có thể phân biệt main/test/generated | Dễ phân mảnh nếu không thống nhất phần cốt lõi |

Tên preset chỉ nói về **nguồn tham khảo quy ước**. Các chi tiết như giới hạn dòng, phạm vi Javadoc, import order và handling generated code phải được kiểm tra với phiên bản config cụ thể.

### 8.2. Quy tắc được chuẩn hóa cần trả lời những gì?

Ví dụ một quyết định:

~~~text
Policy ID: JAVA-STYLE-IMPORT-001
Goal: No wildcard imports in hand-written production sources
Check: AvoidStarImport
Targets: main source set of owned Java modules
Exceptions: generated sources documented separately
Owner: code-quality team
Validation: positive and negative Java fixtures
Change trigger: Checkstyle upgrade or source policy update
~~~

Đây là **mẫu chính sách**, không phải file cấu hình chạy trực tiếp. Nó giúp giải thích **tại sao** một check được bật và **ở đâu** nó phải được áp dụng.

## 9. Gradle: tích hợp Checkstyle với Java project

Trong dự án Gradle áp dụng Java plugin, plugin `checkstyle` thường cung cấp các task kiểm tra source set như `checkstyleMain` và `checkstyleTest`.

Ví dụ **Groovy DSL minh họa** cho một project Java:

~~~groovy
plugins {
    id 'java'
    id 'checkstyle'
}

checkstyle {
    configFile = rootProject.file('config/checkstyle/checkstyle.xml')
    ignoreFailures = false
}
~~~

Giả định dự án **đã có** tệp cấu hình tại đường dẫn trên. Đây là ví dụ cấu hình, không có nghĩa các tệp ấy tồn tại trong mọi repository.

### 9.1. Các lệnh thường dùng

~~~bash
# Từ thư mục chứa Gradle Wrapper của dự án.
./gradlew checkstyleMain

# Nếu source set test và task tương ứng hiện diện.
./gradlew checkstyleTest

# Thường chạy cả những verification task được nối vào lifecycle check.
./gradlew check
~~~

Đây là **lệnh dành cho người học thực hành trên dự án thật**, không phải bước chạy đã được thực hiện khi biên soạn bài. Trên Windows, dùng wrapper script tương ứng nếu dự án cung cấp.

Với multi-project build, có thể cần chọn project cụ thể, ví dụ:

~~~bash
./gradlew :api:checkstyleMain
./gradlew :domain:checkstyleMain
~~~

**Không suy rằng mọi subproject đã bật plugin** chỉ vì root project đã bật. Xác minh project/module được áp dụng plugin, source set, task graph và kết quả log.

### 9.2. Checkstyle trên từng source set

Các source set thường gặp:

~~~text
src/main/java
src/test/java
src/integrationTest/java  (nếu được định nghĩa thêm)
build/generated/...       (nếu build sinh mã và đăng ký)
~~~

Gradle Java plugin thường tạo main và test; những source set tùy chỉnh như `integrationTest` cần được **khai báo trong build** và phải kiểm tra plugin Checkstyle có tạo task tương ứng không.

Đừng suy rằng vì thư mục `src/integrationTest/java` tồn tại nên đã tự động được quét. Đường source set và task phải được xác minh từ cấu hình Gradle thực tế.

### 9.3. Kiểm soát phiên bản và JDK

Có thể cấu hình phiên bản engine Checkstyle trong Gradle bằng cơ chế của plugin. Trong bài này không cố định một số phiên bản vì lựa chọn phải phụ thuộc:

- Java source level và cú pháp dự án đang dùng.
- Gradle/JDK tương thích.
- Những check/property hiện diện trong version đã chọn.
- Cấu hình suppression và custom checks nếu có.

Đối với CI, nên **pin phiên bản tương thích đã kiểm chứng** thay vì để tool cập nhật không được kiểm soát, vì thay version có thể làm số warning và khả năng parse Java thay đổi.

### 9.4. Không mặc định Checkstyle cần build ra bytecode để kiểm tra style

Phần lớn quy tắc Checkstyle đọc source, không phụ thuộc vào việc đã tạo `.class` như một bytecode analyzer. Tuy nhiên, plugin/task trong build vẫn có dependency graph và cách cấp classpath cụ thể; nếu custom check cần kiểu hoặc dependency riêng, phải xem hướng dẫn engine/plugin. Không nên đánh đồng đầu vào Checkstyle với đầu vào của các công cụ đọc bytecode.

## 10. Maven: tích hợp Checkstyle vào lifecycle

Trong Maven, plugin phổ biến để gọi Checkstyle là **`maven-checkstyle-plugin`**. Có thể cấu hình tệp quy tắc và cho mục tiêu `check` tham gia lifecycle.

Ví dụ **POM rút gọn**:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-checkstyle-plugin</artifactId>
            <!-- Thay placeholder bằng plugin version đã xác minh. -->
            <version>REPLACE_WITH_VERIFIED_VERSION</version>
            <configuration>
                <configLocation>config/checkstyle/checkstyle.xml</configLocation>
                <includeTestSourceDirectory>true</includeTestSourceDirectory>
            </configuration>
            <executions>
                <execution>
                    <id>verify-checkstyle</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>check</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

**Không chép nguyên placeholder phiên bản để chạy.** Đó là chỗ người học cần điền một version thực tế, tương thích với Maven, JDK và chính sách dự án.

Các lệnh thông dụng khi plugin đã cấu hình:

~~~bash
# Chạy goal Checkstyle check trực tiếp.
mvn checkstyle:check

# Chạy lifecycle có goal checkstyle:check được binding ở phase verify.
mvn verify
~~~

Một plugin có thể còn cung cấp goal thiên về **tạo báo cáo** thay vì **fail build theo violation**; cần phân biệt goal được gọi và chính sách fail được cấu hình. Không được suy rằng chỉ tạo XML/HTML report là CI sẽ tự thất bại khi có warning.

### 10.1. Maven reactor và multi-module

Một parent Maven có thể quản lý nhiều modules; plugin cần được **kích hoạt đúng nơi**. Khai báo trong `pluginManagement` chỉ quản lý cấu hình/phiên bản mặc định; nó **không tự kích hoạt plugin cho mọi module** nếu thiếu khai báo/tích hợp cần thiết.

Nếu pipeline chạy với lựa chọn module như `-pl`, cần kiểm tra các module khác có được scan không:

~~~bash
# Ví dụ module-selection; thay api bằng module thật.
mvn -pl api -am verify
~~~

Thành công trên một tập module đã chọn không chứng minh toàn reactor đã được Checkstyle kiểm tra.

### 10.2. Main và test trong Maven

Maven thường dùng `src/main/java` và `src/test/java`, nhưng plugin có cấu hình riêng để include test source và project có thể có generated/custom roots. Cần xác minh **includeTestSourceDirectory**, nguồn do plugin nhận diện và những exclusion áp dụng.

Việc test được **biên dịch** không đồng nghĩa plugin Checkstyle chắc chắn đã áp quy tắc lên test source.

## 11. IDE: phản hồi sớm nhưng không thay thế CI

Nhiều IDE có khả năng tích hợp Checkstyle thông qua plugin hoặc công cụ ngoài, nhưng cách hỗ trợ và vị trí menu khác nhau theo IDE, plugin và phiên bản.

Một workflow hợp lý:

1. Cấu hình IDE dùng **cùng tệp checkstyle.xml** với repository.
2. Xác minh plugin chọn đúng module, source root và Java language level.
3. Mở một tệp thử có một vi phạm dễ thấy, chẳng hạn wildcard import, để xác nhận rule thực sự hoạt động.
4. Sửa warning và chạy lại Checkstyle; quan sát finding biến mất vì code đã được sửa.
5. Vẫn chạy Gradle/Maven/CI với cấu hình chính thức trước khi merge.

### 11.1. Vì sao IDE và CI có thể báo khác nhau?

| Khác biệt | Hệ quả |
| --- | --- |
| **Config XML khác** | Danh sách check, property hoặc severity khác |
| **Engine Checkstyle version khác** | Khác parser Java hoặc hành vi check |
| **Source set/module khác** | Một tệp có thể chỉ được IDE hoặc CI quét |
| **JDK/source level khác** | Lỗi cú pháp hoặc token không được nhận diện |
| **Generated code/exclusion khác** | Số finding thay đổi |
| **Suppression/filter khác** | Một bên thấy, bên kia ẩn finding |
| **File chưa lưu/artifact cũ** | Kết quả không dựa cùng nội dung |
| **Chỉ hiển thị một số severity** | Dashboard/IDE có thể bỏ lọc thông tin |

Khi gặp chênh lệch, hãy so sánh **rule ID, module, path, config file, engine version và trạng thái job** trước khi kết luận một bên sai.

## 12. Đọc một cảnh báo Checkstyle

Một output console minh họa:

~~~text
[ERROR] src/main/java/example/OrderService.java:12:15:
    'if' construct must use '{}'s. [NeedBraces]
~~~

Các thành phần thường gặp:

| Thành phần | Ý nghĩa |
| --- | --- |
| `[ERROR]` | Severity hoặc mức lỗi mà adapter/check công bố |
| `src/main/java/...` | File source được kiểm tra |
| `12:15` | Dòng và cột nếu có |
| Message | Vì sao mã vi phạm check |
| `[NeedBraces]` | Tên/ID check tương ứng trong output minh họa |

**Đây là mẫu báo cáo**, không phải log thật lấy từ dự án. Format chính xác có thể khác giữa CLI, Gradle, Maven hoặc IDE. Có công cụ xuất XML/HTML thay vì một dòng console như trên.

### 12.1. Quy trình xác minh finding

1. Xác định **file, dòng, cột, symbol** thực sự bị báo.
2. Mở cấu hình để xem **check và property** đang có hiệu lực.
3. Phân biệt **mã sai quy ước** với mã sai ngữ nghĩa.
4. Xem có generated source hoặc test code với chính sách riêng không.
5. Sửa đúng quy ước bằng thay đổi tối thiểu và kiểm tra không làm đổi hành vi.
6. Chạy lại cùng scanner/config/source set.
7. Nếu warning vẫn còn, kiểm tra có **một vi phạm khác cùng check** ở cùng file không.
8. Xác nhận chương trình vẫn compile/test tốt nếu refactor liên quan tên public symbol hoặc cấu trúc code.

### 12.2. Cảnh báo naming không nhất thiết sửa bằng rename một phát

Nếu Checkstyle báo tên một method public không theo convention, rename có thể làm hỏng:

- Callers trong module khác.
- Public API binary/source compatibility.
- Reflection hoặc framework convention.
- JSON/XML serialization mapping.
- Script hoặc plugin gọi method theo tên.

Do đó, triage style phải **cân nhắc phạm vi sử dụng**, đặc biệt khi sửa mã legacy.

## 13. Formatter khác Checkstyle

Một **formatter** chủ yếu **viết lại mã** theo luật định dạng; Checkstyle chủ yếu **kiểm tra và báo vi phạm**.

Ví dụ:

~~~java
if(value>0){System.out.println(value);}
~~~

Một formatter Java có thể biến đổi spacing và line breaks thành dạng chuẩn. Checkstyle có thể báo một số vi phạm nếu check phù hợp được bật, nhưng **không mặc định tự sửa source**.

### 13.1. Quy trình tránh xung đột

- Chọn một formatter hoặc quy tắc định dạng được cả nhóm sử dụng.
- Cấu hình Checkstyle **không mâu thuẫn** với formatter (độ dài dòng, import order, indent).
- Dùng formatter cho những thay đổi tự động, Checkstyle cho **quy ước kiểm tra được**.
- Không để CI formatter sửa một kiểu còn Checkstyle yêu cầu một kiểu khác.
- Kiểm tra công cụ formatter có support cú pháp Java của dự án không.

### 13.2. Không phải check nào cũng có autofix an toàn

Việc đổi indent hoặc spacing thường ít rủi ro. Đổi public method name, chia một method dài, sửa Javadoc mô tả contract hoặc đổi cấu trúc logic có thể cần người review và test.

**Thấy warning Checkstyle không có nghĩa nên tự động sửa hàng loạt mà không kiểm chứng.**

## 14. Severity, ngưỡng CI và trạng thái công cụ

Checkstyle có cơ chế severity cho kết quả check, còn Gradle/Maven adapter và CI có thể quyết định **fail build** theo chính sách riêng.

### 14.1. Severity không phải mức nguy hiểm runtime

Một warning kiểu `LineLength` được đánh dấu `error` có thể khiến CI fail vì vi phạm chính sách, nhưng **không có nghĩa dòng dài gây lỗ hổng bảo mật nghiêm trọng**.

Ngược lại, một dòng Java rất đẹp có thể chứa SQL injection thật mà Checkstyle không kiểm tra được.

### 14.2. Bốn tình trạng cần tách

~~~text
CONFIGURATION SUCCESS:
  checkstyle.xml và các custom checks nạp được

ANALYSIS COMPLETED:
  các file mục tiêu được đọc và check chạy xong

POLICY/GATE PASSED:
  không có vi phạm vượt ngưỡng fail được cấu hình

PROGRAM VERIFIED SAFE:
  cần các phương pháp và thuộc tính bảo đảm riêng
~~~

Không được xem **một trong ba trạng thái đầu** là bằng chứng của trạng thái cuối.

### 14.3. Không nuốt lỗi scanner để CI luôn xanh

Nếu plugin không nạp được Checkstyle hoặc không parse được file do Java version mới, job có thể fail vì **lỗi cấu hình/công cụ**. Không nên biến lỗi đó thành “0 style violations” bằng cách bỏ qua task.

Một CI gate tốt phải xác nhận **task thực sự đã chạy** và phân biệt:

- Có violation.
- Tool/configuration failure.
- Target không có file hoặc bị loại.
- Execution skipped.
- Thành công với phạm vi và rule đã xác minh.

## 15. Phạm vi quét: module, source set và generated code

Số finding phụ thuộc không chỉ vào check mà còn vào **tập source thật sự được kiểm tra**.

### 15.1. Ma trận phạm vi minh họa

| Source | Có thể áp Checkstyle? | Chính sách gợi ý |
| --- | --- | --- |
| `src/main/java` | Có | Áp quy tắc cốt lõi của production |
| `src/test/java` | Có | Duy trì conventions, có thể điều chỉnh Javadoc |
| Custom `integrationTest` | Có nếu build/plugin được cấu hình | Xác minh task và source roots |
| `build/generated` hoặc `target/generated-sources` | Tùy build và plugin | Có thể giảm style diagnostics, không vô tình che bug khác |
| Vendor JAR chỉ có `.class` | Không phải source target thông thường của Checkstyle | Dùng công cụ phù hợp nếu cần phân tích bytecode |
| Java source được dùng làm script/tool build | Tùy kiến trúc | Xem có thuộc phạm vi policy không |

### 15.2. Exclusion khác suppression

- **Exclude source:** file không còn là target phân tích của cấu hình tương ứng.
- **Disable check:** rule không chạy theo phạm vi đã tắt.
- **Report filter:** finding có thể vẫn được tạo nhưng không hiển thị ở view.
- **Suppression:** bỏ một rule/finding theo điều kiện hẹp hoặc annotation, tùy engine.

Đừng nói “đã sửa violation” khi thực tế tệp bị loại khỏi scan hoặc check bị tắt.

### 15.3. Generated code cần chính sách riêng

Trong dự án dùng OpenAPI, protobuf, annotation processing hoặc mapper generator, mã sinh có thể không phù hợp naming/Javadoc rules dành cho source viết tay.

Có thể:

1. Tách generated source thành root riêng.
2. Chọn không xuất style findings ở root đó nếu tổ chức cho phép.
3. Giữ mã sinh trong artifact/context cho các công cụ data-flow/taint khác khi cần.
4. Ghi rõ excluded paths và xác nhận scanner thực sự nhận diện chúng.

Việc exclude generated code khỏi **Checkstyle** không nhất thiết có nghĩa loại nó khỏi **mọi công cụ phân tích tĩnh**. Mỗi scanner có input và phạm vi riêng.

## 16. Suppression trong Checkstyle: có điều kiện, không tự bảo đảm

Suppress có nghĩa là **cho phép ngoại lệ** đối với finding hoặc check, không phải sửa logic chương trình.

Checkstyle có các module/cơ chế suppression khác nhau, ví dụ:

- **`SuppressionFilter`**: có thể dùng tệp cấu hình suppression ngoài source.
- **`SuppressionCommentFilter`**: có thể dựa trên marker trong comment khi được cấu hình.
- **`SuppressWarningsHolder`** kết hợp **`SuppressWarningsFilter`**: có thể hỗ trợ annotation `@SuppressWarnings` cho các check theo khả năng và cấu hình của phiên bản đang dùng.
- Các cơ chế lọc theo cấu trúc AST/path khác có thể tồn tại tùy Checkstyle version.

**Không cơ chế nào được xem là tự động có hiệu lực chỉ vì developer đã viết annotation/comment.** Phải bật đúng filter, hiểu phạm vi của nó và kiểm tra output.

### 16.1. Ví dụ cấu hình filter bên ngoài

Trong cấu hình Checkstyle, ý tưởng lắp `SuppressionFilter` ở cấp `Checker`:

~~~xml
<!-- Đoạn minh họa bổ sung vào bên trong Checker. -->
<module name="SuppressionFilter">
    <property
        name="file"
        value="config/checkstyle/suppressions.xml"/>
</module>
~~~

Tệp suppression cần tồn tại tại **đường dẫn mà engine thực sự resolve**, có định dạng hợp lệ và quy tắc match đúng check/path. Trong build đa module, đường dẫn tương đối có thể được tính khác nhau tùy cách plugin chạy; cần xác minh bằng một ca thử.

### 16.2. Ví dụ cấu trúc suppression file

~~~xml
<?xml version="1.0"?>
<!DOCTYPE suppressions PUBLIC
    "-//Checkstyle//DTD SuppressionFilter Configuration 1.2//EN"
    "https://checkstyle.org/dtds/suppressions_1_2.dtd">

<suppressions>
    <!-- Minh họa: bỏ LineLength ở các path chứa generated. -->
    <suppress files=".*generated.*" checks="LineLength"/>
</suppressions>
~~~

**Cảnh báo:** Regex `.*generated.*` rất rộng, có thể match cả đường dẫn không mong muốn. Nó được đưa ra để **minh họa cấu trúc**, không phải mẫu policy nên dùng nguyên xi. Trong dự án thật hãy giới hạn chính xác path, module, check và kiểm thử cả trường hợp cần suppress lẫn trường hợp không được suppress.

### 16.3. Annotation chỉ hoạt động khi có hỗ trợ phù hợp

Ví dụ một annotation Java chuẩn:

~~~java
@SuppressWarnings("deprecation")
static String callOldApi() {
    return LegacyApi.oldMethod();
}
~~~

Đây là ví dụ sử dụng `@SuppressWarnings` cho một category mà compiler Java có thể hiểu. **Không được suy rằng compiler key `"deprecation"` là key suppression Checkstyle.**

Để một annotation suppress check Checkstyle, dự án cần **cấu hình đúng các module liên quan**, dùng key mà phiên bản Checkstyle hỗ trợ và kiểm tra phạm vi áp dụng. Không nên phát biểu `@SuppressWarnings("MagicNumber")` luôn có hiệu lực trên mọi Checkstyle setup.

### 16.4. Khi nào ngoại lệ hợp lý?

- Check không áp dụng cho một mẫu generated source.
- Một finding đã chứng minh **false positive** theo chính sách cấu hình.
- Một đoạn legacy đang được xử lý theo quyết định có owner/hạn xem lại.
- Một ngoại lệ kỹ thuật hẹp có giải thích, được tổ chức phê duyệt.

**Accepted risk khác false positive.** Nếu mã thật vi phạm quy ước nhưng nhóm chấp nhận tạm thời, không được gắn nhãn “Checkstyle sai”; đó là quyết định chính sách.

### 16.5. Những rủi ro của suppression quá rộng

Một suppression cấp class hoặc pattern rộng có thể che vi phạm mới khi code thay đổi. Nên ghi:

~~~text
Check ID:
Affected file/method:
Reason:
Evidence:
Owner:
Review date or trigger:
How to remove suppression:
~~~

Không được dùng suppression như thao tác mặc định để làm sạch dashboard.

## 17. Tạo bộ test cho cấu hình Checkstyle

Một cách đánh giá cấu hình tốt hơn “chạy và thấy không có warning” là tạo **mẫu Java kiểm thử dương/âm**.

### 17.1. Positive control: phải bị cảnh báo

~~~java
import java.util.*;

final class OrderManager {
    static void print(int value) {
        if (value > 0)
            System.out.println(value);
    }
}
~~~

Với `AvoidStarImport` và `NeedBraces` đang bật trên file này, expected findings gồm wildcard import và thiếu ngoặc nhọn quanh body `if`.

### 17.2. Negative control: không được cảnh báo bởi hai check trên

~~~java
final class OrderManager {
    static void print(int value) {
        if (value > 0) {
            System.out.println(value);
        }
    }
}
~~~

Không có wildcard import; `if` có ngoặc nhọn. Điều này không khẳng định code đạt **mọi** check khác hoặc mọi preset.

### 17.3. Kiểm thử suppression riêng

Giả sử một file được suppress `LineLength` có chủ đích:

1. Tạo một dòng vượt giới hạn trong file đó, xác nhận **chỉ đúng check đã chọn** được suppress.
2. Tạo cùng loại vi phạm ở file không thuộc exception, xác nhận nó **vẫn bị báo**.
3. Thêm một vi phạm `NeedBraces` vào file suppress, xác nhận nó **không bị che** bởi suppression dành riêng cho `LineLength`.
4. Kiểm tra log xác nhận file được scan và suppression được nạp.
5. Ghi version của Checkstyle và đường dẫn configuration đang được dùng.

### 17.4. Lưu bộ test trong nơi thích hợp

Bộ ca kiểm thử cấu hình có thể nằm trong module test riêng hoặc thư mục fixture được quản lý, tránh để chính các file cố ý vi phạm làm CI production báo liên tục. Các test cần cho biết **kết quả mong đợi**, không chỉ là một số file sai quy ước.

## 18. Phát hiện và xử lý false positive trong quy ước

Với Checkstyle, “true positive” và “false positive” phụ thuộc **quy tắc style đã thống nhất**. Một dòng dài 140 ký tự có thể là TP của rule `LineLength max=120`, nhưng **không phải bug runtime**.

### 18.1. Một finding hợp lệ về cấu hình vẫn có thể không hữu ích

Ví dụ `LineLength` báo trên một URL hoặc bảng generated rất dài. Nếu check được cấu hình áp dụng file đó, finding có thể **đúng về mặt chính sách**, nhưng đội có thể quyết định **điều chỉnh policy** cho generated/exception.

Đừng gọi nó là FP của engine nếu nó phát hiện đúng điều kiện đã khai báo. Có thể đó là một **policy mismatch**: rule hợp lệ nhưng áp sai nhóm source.

### 18.2. Khi nào thật sự là false positive?

- Check cho rằng có wildcard import trong một source file không hề có wildcard import, sau khi xác minh đúng source/version.
- Một rule áp dụng sai token/ngữ cảnh vì hạn chế parser hoặc phiên bản.
- Một vị trí được suppress đúng nhưng engine không nhận dạng ngoại lệ theo hợp đồng đã cấu hình.
- Một finding mô tả sai quy ước do bug của custom check.

Trước khi phân loại FP, kiểm tra file, line, rule/property, parser version, suppressions và output chưa qua lọc.

### 18.3. False negative có thể đến từ thiếu phạm vi

Nếu Checkstyle quét `src/main/java` nhưng bỏ `src/test/java`, một naming violation trong test sẽ không được báo. Đó là **thiếu bao phủ so với mục tiêu quét test**; nếu job được giao chỉ quét main thì nó ở **ngoài phạm vi chính thức**, không tự là bug của engine.

Tương tự, tắt `NeedBraces` rồi không thấy warning không có nghĩa code không thiếu braces.

## 19. Áp Checkstyle vào CI cho một repository nhiều module

Một quy trình triển khai theo giai đoạn có thể là:

### Giai đoạn A — Xác định phạm vi và chính sách

- Liệt kê module sản phẩm, test, generated source và Java source level.
- Xác định những check cốt lõi mà mọi module viết tay phải tuân thủ.
- Xác định ngoại lệ có bằng chứng, không loại tùy tiện cả module.
- Chọn một Checkstyle engine version tương thích và pin trong build.

### Giai đoạn B — Tạo cấu hình có thể dùng chung

- Đặt cấu hình XML ở nơi được build của các module tham chiếu được.
- Đánh dấu rõ check nào chạy cấp `Checker`, check nào chạy dưới `TreeWalker`.
- Xác minh external suppression files hoặc custom check JAR có thật.
- Thêm positive/negative controls cho một số rule trọng yếu.

### Giai đoạn C — Đưa vào developer feedback

- Cấu hình IDE dùng cùng chính sách khi có thể.
- Chạy task Checkstyle trong Gradle/Maven trước PR.
- Đưa hướng dẫn xử lý những finding phổ biến.
- Sử dụng formatter tự động nếu phù hợp, không dựa vào auto-fix cho mọi check.

### Giai đoạn D — Thiết lập CI gate có ý nghĩa

- Dùng đúng commit, JDK, plugin/tool version và source roots.
- Đảm bảo scanner không bị `SKIPPED` hoặc lỗi cấu hình mà vẫn báo pass.
- Chọn ngưỡng fail có lý do, phân biệt violation với tool failure.
- Theo dõi số file/class/module đã kiểm tra.
- Lưu logs/report nếu môi trường cho phép để review sau này.

### Giai đoạn E — Quản trị legacy findings

Với codebase cũ có nhiều warning, không nhất thiết bật fail gate cho toàn bộ violations ngay lập tức. Có thể:

1. Xây baseline rõ ràng và thống kê nợ cũ.
2. Yêu cầu code mới hoặc phần được sửa tuân quy tắc đã chọn.
3. Giảm dần số ngoại lệ có kế hoạch.
4. Không để baseline trở thành nơi tự động “chấp nhận” mọi warning mới.
5. Kiểm tra định kỳ các rule bị tắt và những source roots bị exclude.

**Tăng tính tuân thủ chính sách** là mục tiêu; số warning giảm vì tắt rule hoặc không scan code **không phải** bằng chứng code đã tốt hơn.

## 20. Đọc kết quả CI: hai lớp câu hỏi

Ví dụ báo cáo minh họa:

~~~text
Build/Checkstyle job: SUCCESS
Selected modules: api, domain, worker
Modules actually analyzed: api, domain
Source sets: main only
Checkstyle violations shown: 0
Suppression file: loaded
Rule configuration: 15 checks
~~~

Dù job success, vẫn còn những vấn đề:

- Module `worker` không có trong danh sách thực quét.
- Source set `test` không thuộc phạm vi.
- `0 violations shown` có thể đã qua suppression/filter.
- Một số check mong đợi có được bật hay không chưa chắc từ số 15.
- Chưa biết tool có phân tích đúng source commit/config tương ứng hay không.

Báo cáo phù hợp hơn là **“không có finding Checkstyle được hiển thị trong phần đã quét”**, đồng thời ghi **worker chưa được kiểm tra**, không phải “toàn repository tuân thủ tuyệt đối”.

### 20.1. Cần quan sát gì trong logs?

| Dấu hiệu | Câu hỏi |
| --- | --- |
| `Unable to create Root Module` | XML/check module có nạp được không? |
| `CheckstyleException` | Cấu hình, file path hoặc version có vấn đề gì? |
| `Unsupported Java syntax` | Source level có được engine hỗ trợ không? |
| `No source files` | Task đang trỏ tới root nào? |
| `0 violations` | Đã xác minh source count và enabled checks chưa? |
| `Suppression loaded` | Có match quá rộng hay sai check ID không? |
| `Task skipped` | Có còn kết quả phân tích mới không? |
| `Ignored failures` | Job pass vì không fail gate dù có violation không? |

Mỗi thông điệp chỉ là **ví dụ về loại tình trạng cần kiểm tra**; tên log chính xác tùy tool/plugin version.

### 20.2. Phân biệt Checkstyle gate với security gate

Một tổ chức có thể yêu cầu:

~~~text
STYLE GATE:
  Checkstyle passed on agreed source sets and rule profile

BUG/SECURITY GATE:
  Bytecode and/or data-flow checks completed
  with appropriate models and thresholds

BUILD/TEST GATE:
  Compilation and tests passed

SCOPE GATE:
  Required modules/artifacts actually scanned
~~~

Không một gate riêng lẻ thay thế ba gate còn lại. Kết quả cần gắn với **phạm vi và thuộc tính**.

## 21. Những sai lầm phổ biến khi học Checkstyle

| Sai lầm | Vì sao sai? | Cách làm đúng |
| --- | --- | --- |
| “Checkstyle không báo thì không có NPE” | Checkstyle không phải nullness proof engine | Dùng test, contract, rule phân tích nullness phù hợp |
| “Mọi module XML đặt trong TreeWalker” | Có check cấp file thuộc Checker | Kiểm tra module parent trong tài liệu check |
| “Formatter sẽ sửa mọi Checkstyle warning” | Naming/Javadoc/design không tự sửa an toàn | Tách format và lint, review thay đổi logic/API |
| “Plugin được bật ở root nghĩa là mọi subproject đã quét” | Multi-project có cấu hình riêng | Kiểm tra task và kết quả từng module |
| “File generated đã exclude khỏi Checkstyle thì không cần phân tích nữa” | Mã sinh vẫn có thể tác động runtime/data-flow | Dùng công cụ khác giữ coverage khi cần |
| “Suppression comment luôn có tác dụng” | Filter phải được bật, key/format đúng | Test suppression cả trường hợp được và không được bỏ |
| “0 violations là kết quả tốt dù task bị skip” | Không có bằng chứng source được kiểm tra | Fail hoặc báo incomplete khi thiếu target |
| “Đổi tên public method không có hậu quả” | Có thể phá API/reflection/framework contract | Refactor đúng, compile/test, xem compatibility |
| “Severity error nghĩa là lỗi bảo mật” | Severity của style là chính sách | Phân biệt policy severity với security impact |
| “Bật hết mọi check sẽ tốt hơn” | Có thể sinh nhiễu và rule mâu thuẫn | Chọn rule có mục tiêu, kiểm chứng trên codebase |
| “Tắt check vì quá nhiều warning là đã sửa code” | Tắt năng lực phát hiện, không sửa source | Lập kế hoạch cải thiện, ngoại lệ có quản trị |

## 22. Bài tập thực hành có đáp án

### Bài A — Tool nào giải quyết câu hỏi nào?

Có hai vấn đề:

1. Method tên `Calculate_total` không tuân quy ước camelCase.
2. Method `total / count` có thể chia cho 0 khi `count == 0`.

**Câu hỏi:** Checkstyle phù hợp kiểm tra vấn đề nào? Cần gì cho vấn đề còn lại?

**Đáp án:** Checkstyle có các check naming để phát hiện vi phạm (1) nếu được bật và cấu hình đúng. Vấn đề (2) là **lỗi runtime/data-flow**, cần validation/hợp đồng/test hoặc phân tích giá trị phù hợp; không xem Checkstyle `PASS` là bằng chứng tránh lỗi chia cho 0.

### Bài B — Đặt module ở đâu?

Cho hai check `LineLength` và `MethodName`.

**Câu hỏi:** Trong cấu hình nhập môn của bài, check nào đặt trực tiếp dưới `Checker`, check nào dưới `TreeWalker`?

**Đáp án:** `LineLength` là check cấp file, đặt dưới `Checker`. `MethodName` cần AST/token, đặt dưới `TreeWalker`. Đặt sai parent có thể khiến cấu hình không khởi tạo đúng.

### Bài C — Đọc code và đoán finding

~~~java
import java.util.*;

final class invoice_service {
    void print( int count ){
        if(count>0)
            System.out.println(count);
    }
}
~~~

**Câu hỏi:** Với `TypeName`, `AvoidStarImport`, `WhitespaceAround` và `NeedBraces` đang bật, những phần nào có khả năng bị báo?

**Đáp án:** Tên `invoice_service`, wildcard import, thiếu khoảng trắng quanh operator `>`, và nhánh `if` không có braces. Spacing quanh dấu ngoặc/tham số có thể cần những check khác ngoài `WhitespaceAround`. Muốn biết output chính xác phải chạy đúng version/config và xem log.

### Bài D — Sau khi sửa bằng formatter

Formatter đã biến:

~~~java
if(value>0){doWork();}
~~~

thành:

~~~java
if (value > 0) {
    doWork();
}
~~~

**Câu hỏi:** Có thể kết luận mọi quy ước đã đạt chưa?

**Đáp án:** Chưa. Formatter xử lý spacing/line breaks, nhưng những check naming, Javadoc, imports và custom policy vẫn có thể phát hiện vấn đề. Cần chạy Checkstyle với config thực.

### Bài E — Checkstyle ở source set nào?

Một dự án Gradle có task `checkstyleMain` và `checkstyleTest`. Pipeline chỉ gọi `checkstyleMain`.

**Câu hỏi:** Có thể kết luận mã `src/test/java` đã đạt Checkstyle không?

**Đáp án:** Không, trừ khi có bằng chứng pipeline khác đã chạy check trên test. Cần gọi task phù hợp hoặc task `check` đã được nối vào checkstyleTest và xác minh log.

### Bài F — Exclude generated code

Nhóm muốn không hiện `LineLength` trên generated mappers, nhưng những lớp đó nằm trong call graph của một security analyzer khác.

**Câu hỏi:** Có nên exclude generated code khỏi mọi công cụ phân tích không?

**Đáp án:** Không. Có thể giảm style diagnostics trong Checkstyle, nhưng cần giữ source/bytecode hoặc model phù hợp cho công cụ data-flow nếu những lớp đó cần trong đường security. Chính sách phải được cấu hình **riêng theo tool và thuộc tính**.

### Bài G — Cảnh báo biến mất sau suppression

Một violation naming đã được suppress ở cấp class. Sau vài tháng, method mới đặt tên sai nhưng không có warning.

**Câu hỏi:** Tại sao? Biện pháp nào phù hợp?

**Đáp án:** Suppression có thể quá rộng và che check mới trong class. Nên dùng ngoại lệ hẹp hơn, có owner và review trigger khi code thay đổi; kiểm thử một positive control để chắc rằng rule vẫn bắt vi phạm ngoài ngoại lệ.

### Bài H — Maven report khác Maven gate

Maven tạo HTML report liệt kê 20 violations, nhưng CI vẫn `PASS`.

**Câu hỏi:** Có nhất thiết plugin lỗi không?

**Đáp án:** Không. Có thể pipeline gọi goal chỉ tạo report hoặc điều kiện fail không gắn với violations. Cần xem goal được chạy (ví dụ `check`), cấu hình fail, lifecycle binding và exit code. **Có report** khác **có gate chặn merge**.

### Bài I — Vì sao 0 warning không đủ?

Một báo cáo ghi:

~~~text
Checkstyle: SUCCESS
Sources analyzed: 0
Rules enabled: 0
Violations: 0
~~~

**Câu hỏi:** Đây có phải bằng chứng code tuân thủ quy ước không?

**Đáp án:** Không. Không có source và không có check được chạy, nên `0 violations` không có giá trị xác minh chính sách. Cần sửa phạm vi, bật rules và chạy lại đúng target.

### Bài J — Chọn policy cho codebase legacy

Dự án có nhiều source cũ, một phần generated, đồng thời cần không cho phép wildcard imports trong mọi code viết tay mới.

**Gợi ý đáp án:** Dùng `AvoidStarImport` trên source viết tay, xác định đúng main/test targets, quản lý nợ cũ qua baseline hoặc lộ trình cải thiện được review, giảm noise generated theo phạm vi phù hợp, và kiểm tra PR/new code không tạo vi phạm mới. Không nên tắt `AvoidStarImport` cho cả repository chỉ vì legacy có nhiều warning.

### Bài K — Giải thích Checkstyle và nullness

~~~java
final class UserService {
    String label(String name) {
        return name.toUpperCase();
    }
}
~~~

**Câu hỏi:** Nếu Checkstyle `PASS`, có thể chứng minh `label(null)` an toàn không?

**Đáp án:** Không. Với `name == null`, lời gọi `toUpperCase()` ném `NullPointerException`. Cần contract/guard/test hoặc nullness checker; Checkstyle không giải quyết thuộc tính đó chỉ vì method được đặt tên đẹp.

### Bài L — Tự xây policy từ một nhu cầu

Đội dự án yêu cầu “class public phải đặt tên theo PascalCase, method theo lowerCamelCase; mọi nhánh if phải có braces; giới hạn dòng 120 ký tự; mã sinh có policy riêng”.

**Bài làm:** Xác định check cần dùng, vị trí cấu hình, source targets, cách test và cách triển khai CI.

**Gợi ý đáp án:** Dùng `TypeName`, `MethodName`, `NeedBraces` dưới `TreeWalker` và `LineLength max=120` dưới `Checker`; tùy convention cần điều chỉnh pattern/name checks cụ thể. Phân biệt main/test/generated roots, tạo mẫu Java dương/âm, pin phiên bản Checkstyle và chạy các task Gradle/Maven tương ứng. Ghi mọi suppression/exclusion có owner và xác nhận cả rule coverage lẫn kết quả thực.

## 23. Quy trình tự thực hành trên một dự án Java

Nếu có một repository Java được phép chỉnh sửa, hãy thực hành theo trình tự sau (không cần dùng cùng build tool với mọi người):

1. **Xác định mục tiêu:** muốn áp naming, imports, braces và line length cho những source roots nào?
2. **Chọn cấu hình:** bắt đầu từ `checkstyle.xml` tối giản ở mục 5, tùy chỉnh phù hợp dự án.
3. **Chọn build integration:** Gradle `checkstyle` plugin hoặc Maven `maven-checkstyle-plugin`, pin phiên bản tương thích.
4. **Kiểm tra đầu vào:** source `main`, `test`, generated code, module và Java version.
5. **Tạo một vi phạm có chủ đích:** chẳng hạn `import java.util.*;` trong tệp thử.
6. **Chạy checker:** xác nhận `AvoidStarImport` được phát hiện đúng.
7. **Sửa source:** thay wildcard import bằng những import được dùng.
8. **Chạy lại:** xác nhận warning biến mất vì thay đổi mã, không phải vì thay đổi scope.
9. **Thử suppression hẹp:** ghi lý do và kiểm tra rule vẫn bắt violation ở nơi khác.
10. **Chạy compile/tests:** xác nhận refactor không làm hỏng API hoặc hành vi.
11. **Đưa vào CI:** bảo đảm task không skip, profile đúng, gate fail khi vi phạm cần chặn.
12. **Lưu chính sách:** document owner, những ngoại lệ và điều kiện review khi nâng version.

Những bước này minh họa phương pháp học; các lệnh Gradle/Maven ở bài dành cho người học dùng trong dự án của họ, **không phải đã được chạy khi biên soạn tài liệu**.

## 24. Ghi nhớ

- **Checkstyle là công cụ kiểm tra quy ước trên source Java**, đặc biệt hữu ích cho naming, imports, whitespace, braces, Javadoc và một số chỉ số cấu trúc.
- Một cấu hình thông dụng gồm **`Checker`** (module gốc), **`TreeWalker`** (duyệt AST) và các check; **`LineLength` không đặt dưới `TreeWalker`**, còn `MethodName`, `NeedBraces` và nhiều check cú pháp ở dưới `TreeWalker`.
- **Checkstyle khác formatter và khác data-flow analyzer.** Code đạt style vẫn có thể NPE, chia cho 0, SQL injection hoặc resource leak.
- **Gradle và Maven** có tích hợp Checkstyle, nhưng phải xác minh plugin, engine version, source set, module, goal/task và điều kiện fail CI thật sự.
- **Suppress, filter, disable và exclude** khác nhau. Cảnh báo biến mất không tự chứng minh mã đã sửa; suppression quá rộng có thể che lỗi style mới.
- **Generated code và legacy code** cần quy tắc phạm vi có chủ đích; không nên làm mất data-flow context của công cụ bảo mật khác chỉ vì muốn giảm style noise.
- **Kiểm tra cả rule coverage lẫn scan completeness:** đúng config, đúng Java source level, đúng file, đúng plugin version và trạng thái task.
- Trong **IDE, build và CI**, hãy dùng Checkstyle để giữ quy ước nhất quán, song kết hợp compiler, test và các công cụ bug/security phù hợp khi cần đánh giá hành vi chương trình.
