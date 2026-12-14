# Error Prone và kiểm tra trong quá trình biên dịch javac

Khi một chương trình Java chạy qua `javac`, trình biên dịch kiểm tra cú pháp, phân giải tên, kiểu dữ liệu và nhiều ràng buộc của ngôn ngữ. Nhưng **biên dịch thành công không chứng minh chương trình không có lỗi logic**. Ví dụ, Java cho phép gọi `List<String>.contains(123)` vì chữ ký `Collection.contains` nhận `Object`, dù việc so sánh một số nguyên với chuỗi thường không đúng ý định. Java cũng cho phép tạo một ngoại lệ bằng `new IllegalStateException(...)` mà không `throw` nó.

**Error Prone** là bộ công cụ phân tích tĩnh Java tích hợp với quá trình biên dịch **`javac`**. Thay vì chỉ đọc một file sau khi build, Error Prone tận dụng **cây cú pháp đã được javac phân tích, thông tin kiểu và symbol** để chạy các *bug checkers*: những luật tìm cách viết dễ sai, API bị sử dụng nhầm hoặc vi phạm hợp đồng mà hệ kiểu Java thông thường chưa chặn được.

Bài học thuộc chương **Công cụ Java** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mục tiêu là hiểu Error Prone hoạt động ở đâu trong pipeline javac, hình dung cách bug checker phát hiện vấn đề, tổ chức tích hợp Gradle/Maven và CI, điều chỉnh rule và suppression hợp lý, phân biệt chẩn đoán của Error Prone với lỗi biên dịch thuần túy, và đánh giá giới hạn của nó so với các loại phân tích luồng dữ liệu, bytecode, taint, nullness và liên phương thức chuyên sâu.

> **Phạm vi:** Các đoạn cấu hình chỉ nhằm giải thích cơ chế và cần đối chiếu **phiên bản plugin, Error Prone, javac/JDK và build tool** đang dùng trước khi áp dụng. Bài học không khẳng định một cặp phiên bản cụ thể là tương thích trong mọi môi trường.

## 1. Error Prone giải quyết khoảng trống nào của javac?

Xét phương thức Java:

~~~java
import java.util.List;

final class Users {
    static boolean containsUserId(List<String> userIds) {
        return userIds.contains(123);
    }
}
~~~

Đây là code hợp lệ về mặt kiểu của Java: `List` thừa hưởng `contains(Object)`, nên tham số có thể là `Integer`. Tuy nhiên, với một danh sách chỉ chứa mã người dùng là chuỗi, việc tìm `123` thay vì `"123"` dễ là lỗi do lập trình viên nhầm kiểu.

Một checker chuyên biệt có thể nhìn thấy:

1. Receiver của `contains` có kiểu `List<String>`.
2. Tham số thực tế có kiểu `int`, được boxing thành `Integer`.
3. Hai kiểu không có quan hệ tương thích phù hợp với ý định so sánh thông thường.
4. Có thể phát hiện mẫu gọi API đáng ngờ, dù `javac` không xem đó là lỗi kiểu.

Trong Error Prone có nhóm bug checker cho cách sử dụng collection không tương thích, chẳng hạn checker thường được biết đến với tên **`CollectionIncompatibleType`**. Tên, severity mặc định và khả năng áp dụng có thể khác theo phiên bản và cấu hình.

### Biên dịch hợp lệ và đúng ý định là hai mức khác nhau

| Câu hỏi | `javac` thông thường | Error Prone với checker phù hợp |
| --- | --- | --- |
| Cú pháp Java hợp lệ không? | Kiểm tra | Dựa trên kết quả javac |
| Lời gọi có hợp lệ theo chữ ký kiểu không? | Kiểm tra | Tận dụng thông tin kiểu |
| `contains(123)` trên `List<String>` có đáng nghi không? | Thường vẫn cho phép vì `contains(Object)` | Có thể phát warning/error |
| Dữ liệu request có gây SQL injection xuyên nhiều service không? | Không phải mục tiêu chính | Không mặc định có phân tích taint toàn chương trình |
| Mọi đường ngoại lệ và alias có an toàn không? | Không bảo đảm | Chỉ trong phạm vi model của checker được bật |
| Chương trình đã được chạy test chưa? | Không | Không; kiểm tra tại compile time |

Error Prone **không thay thế `javac`**. Nó bổ sung lớp kiểm tra bug pattern vào biên dịch Java sử dụng javac. Những lỗi biên dịch chuẩn, ví dụ gọi phương thức không tồn tại, vẫn thuộc trách nhiệm của javac.

## 2. Error Prone nằm ở đâu trong pipeline biên dịch?

Một cách hình dung:

~~~mermaid
flowchart TD
    A["Nguồn Java .java"] --> B["javac: parse"]
    B --> C["AST và khai báo"]
    C --> D["Phân giải symbol và type attribution"]
    D --> E["Error Prone: bug checkers"]
    E --> F{"Có finding theo rule đang bật?"}
    F -->|Error| G["Compiler/build có thể thất bại"]
    F -->|Warning hoặc không finding| H["Tiếp tục biên dịch theo cấu hình"]
    H --> I["Sinh bytecode .class"]
~~~

Sơ đồ là **mô hình khái niệm**. Thứ tự nội bộ của các bước javac và các điểm Error Prone chạy từng loại checker không nhất thiết tương ứng một pipeline tuần tự tuyệt đối như hình.

### Những thành phần Error Prone tận dụng

- **AST (Abstract Syntax Tree):** cấu trúc `if`, method invocation, phép toán, khai báo và biểu thức.
- **Symbol resolution:** lời gọi trỏ đến method/field/class nào, kể cả khi source chỉ dùng tên ngắn.
- **Java types:** kiểu của biểu thức, type argument của generic và quan hệ kế thừa.
- **Source positions:** vị trí AST giúp đặt diagnostic đúng file/dòng.
- **Compiler context:** một số thông tin ngữ nghĩa mà javac đã xây dựng.

Nhờ đó, Error Prone có thể xây quy tắc **chính xác hơn tìm chuỗi văn bản**. Ví dụ `contains(123)` trong comment không phải method invocation; tên `contains` của class khác không nhất thiết có cùng contract với `java.util.Collection.contains`.

**Điểm giới hạn:** Có thông tin AST và kiểu **không đồng nghĩa** công cụ mặc định thực hiện phân tích toàn bộ call graph, taint xuyên dịch vụ, hoặc chứng minh mọi đường đi của ứng dụng.

## 3. Error Prone là javac plugin, không phải annotation processor thông thường

Dễ nhầm Error Prone với những công cụ chạy khi biên dịch khác.

**javac compiler plugin** được kích hoạt thông qua cơ chế plugin của javac, thường liên quan tùy chọn `-Xplugin:ErrorProne`, và có thể quan sát các cấu trúc compiler đã xử lý.

**Annotation processor** theo cơ chế JSR 269 thường được dùng để đọc annotation và metadata nhằm sinh source, metadata hoặc thực hiện validation ở các vòng processing. Error Prone **không đơn thuần là một annotation processor JSR 269** dù cùng chạy trong giai đoạn build.

| Công nghệ | Đích chính | Ví dụ |
| --- | --- | --- |
| javac | Phân tích/ngữ nghĩa Java, sinh bytecode | Type checking, name resolution |
| Error Prone | Phát hiện bug patterns khi javac biên dịch | Lời gọi collection đáng ngờ, ngoại lệ tạo mà không ném |
| Annotation processor | Xử lý annotation và thường sinh code | Mapper, metamodel, boilerplate |
| Bytecode analyzer | Phân tích class/JAR sau khi biên dịch | Một số kiểu phân tích của SpotBugs |
| Linter source | Kiểm tra cấu trúc, style hoặc rule riêng | Checkstyle, PMD tùy rule |
| Unit/integration test | Chạy code với đầu vào và môi trường | JUnit, testcontainers |

Error Prone có thể cùng tồn tại với annotation processors trong một build, nhưng **phiên bản javac, processor path, plugin classpath và module access** cần được cấu hình đúng. Một số đoạn ví dụ Maven dùng `annotationProcessorPaths` làm đường cung cấp JAR cho compiler; điều đó **không biến Error Prone thành annotation processor**.

### Vì sao phụ thuộc javac là điều quan trọng?

Error Prone tận dụng cả những API/cấu trúc nội bộ của javac. Qua các phiên bản JDK, mức tương thích và cách mở module của `jdk.compiler` có thể thay đổi. Do đó:

- Chọn bản Error Prone **hỗ trợ JDK mà build đang dùng**.
- Chọn bản plugin Gradle/Maven và compiler phù hợp.
- Không copy những chuỗi `--add-exports` hoặc `--add-opens` từ ví dụ cũ một cách máy móc.
- Khi nâng JDK, chạy lại việc biên dịch có Error Prone và kiểm tra cả lỗi khởi động plugin.
- Nếu gặp lỗi module access, phải xác định đó là **vấn đề tích hợp compiler**, không phải một finding về code ứng dụng.

Không phải compiler Java nào cũng tương đương javac: nếu môi trường dùng **Eclipse Compiler for Java (ECJ)** hoặc compiler khác, không nên mặc định `-Xplugin:ErrorProne` hoạt động như trên javac.

## 4. Bug checker là gì?

Một **bug checker** là luật cụ thể tìm một kiểu viết đáng nghi trên cấu trúc Java. Một checker có thể:

1. Chọn những loại nút AST cần quan sát, như `MethodInvocationTree`.
2. Kiểm tra method/symbol được gọi, kiểu generic và các toán hạng.
3. Đối chiếu điều kiện kích hoạt rule.
4. Phát diagnostic: vị trí, thông điệp, severity.
5. Trong một số trường hợp, đề xuất sửa tự động hoặc mô tả thay đổi source.

Ví dụ minh họa cho logic kiểm tra (không phải mã nguồn thật của Error Prone):

~~~text
on MethodInvocationTree call:
    if target == java.util.Collection.contains(Object):
        elementType = generic element type of receiver
        argumentType = type of argument
        if types are incompatible according to this checker:
            report at call site
~~~

Muốn rule đáng tin, phải xử lý **generic wildcard, raw types, overloads, method references, type inference và các trường hợp có chủ đích**. Vì thế một checker dùng hệ kiểu javac không chỉ là phép so khớp tên method.

### Khác nhau giữa một bug pattern và một bằng chứng lỗi tuyệt đối

Cảnh báo `contains(123)` trên `List<String>` là dấu hiệu mạnh về **mismatch ý định**. Nhưng một chương trình có thể chủ động gọi một API theo cách lạ để kiểm tra việc trả `false`, hoặc sử dụng raw collection trong một ranh giới legacy. Vì vậy một finding cần được xác minh dựa trên contract và ngữ cảnh.

Một bug checker có thể cố gắng giảm false positive bằng những điều kiện ngoại lệ; không phải mọi checker đều chứng minh đường runtime lỗi tồn tại.

## 5. Ví dụ 1: so sánh sai kiểu trong collection

~~~java
import java.util.List;

final class UserIds {
    static boolean hasId(List<String> ids, int requestedId) {
        return ids.contains(requestedId);
    }
}
~~~

Ở đây `requestedId` được boxing sang `Integer` khi truyền vào `contains(Object)`, trong khi phần tử thông thường là `String`.

**Hướng sửa khi ý định là mã dạng chuỗi:**

~~~java
import java.util.List;

final class UserIds {
    static boolean hasId(List<String> ids, int requestedId) {
        return ids.contains(Integer.toString(requestedId));
    }
}
~~~

Nhưng nếu hệ thống lưu mã dưới dạng số, sửa đúng có thể là **thay thiết kế API thành `List<Integer>`**, không phải luôn chuyển số thành chuỗi. Đọc finding phải bắt đầu từ **mô hình dữ liệu thật**.

### Chu trình suy luận

~~~mermaid
flowchart LR
    A["ids: List<String>"] --> C["contains(requestedId)"]
    B["requestedId: int/Integer"] --> C
    C --> D["Rule: CollectionIncompatibleType"]
    D --> E["Kiểm tra contract và ý định"]
    E --> F["Sửa loại dữ liệu hoặc biểu thức gọi"]
~~~

**Không khẳng định:** Mỗi project với ví dụ này đều nhận cùng một thông điệp hoặc severity. Điều kiện kiểm tra thực tế phụ thuộc bộ checkers và cách cấu hình của bản Error Prone được sử dụng.

## 6. Ví dụ 2: tạo ngoại lệ nhưng quên throw

~~~java
final class AccountService {
    static void requireValid(boolean valid) {
        if (!valid) {
            new IllegalArgumentException("invalid account");
        }
        performOperation();
    }

    private static void performOperation() {
        // Công việc đáng lẽ không được thực hiện với account sai.
    }
}
~~~

Câu `new IllegalArgumentException(...)` là một **expression statement hợp lệ** trong Java. Nó tạo một object ngoại lệ rồi bỏ giá trị đi; không có `throw`, nên luồng điều khiển vẫn tới `performOperation()`.

Trong Error Prone có checker thường được gọi là **`DeadException`** nhằm phát hiện loại sai lầm này.

Cách sửa:

~~~java
static void requireValid(boolean valid) {
    if (!valid) {
        throw new IllegalArgumentException("invalid account");
    }
    performOperation();
}
~~~

**Khác biệt hành vi rõ ràng:**

| Code | Khi `valid == false` |
| --- | --- |
| `new IllegalArgumentException("invalid");` | Tạo object rồi tiếp tục |
| `throw new IllegalArgumentException("invalid");` | Ném exception và không chạy tiếp theo đường bình thường |

Đây là ví dụ tiêu biểu cho giá trị của phân tích tĩnh trong **giai đoạn biên dịch**: lỗi không vi phạm cú pháp hoặc kiểu, nhưng có một bug pattern rõ về ngữ nghĩa.

## 7. Ví dụ 3: so sánh tham chiếu và giá trị

~~~java
static boolean isAdmin(String role) {
    return role == "ADMIN";
}
~~~

Đối với object Java, `==` so sánh **đồng nhất tham chiếu** chứ không so nội dung. Java có cơ chế intern các string literal nên đoạn code có thể trả kết quả trông đúng với một số input, nhưng không thể dùng làm kiểm tra nội dung ổn định.

Sửa theo yêu cầu so sánh nội dung, đồng thời tránh NPE khi `role` có thể null:

~~~java
static boolean isAdmin(String role) {
    return "ADMIN".equals(role);
}
~~~

Một số bộ Error Prone có kiểm tra cho việc so sánh chuỗi bằng tham chiếu (chẳng hạn tên rule **`StringEquality`** trong những phiên bản có checker tương ứng). Tuy vậy cần xem **tài liệu bộ rule chính xác** để biết checker đó hiện được bật hay không và có những ngoại lệ nào.

**Không nhầm:** `==` vẫn là phép so đúng khi **ý định là so identity**, ví dụ kiểm tra hai reference trỏ chính xác cùng object; không phải mọi `==` trên object là bug.

## 8. Ví dụ 4: kiểm tra equals của đối tượng với chính nó

~~~java
import java.util.Objects;

final class Profile {
    private final String name;

    Profile(String name) {
        this.name = name;
    }

    boolean sameNameAs(Profile other) {
        return Objects.equals(name, name);
    }
}
~~~

Câu `Objects.equals(name, name)` luôn trả `true` (bất kể `name` có null hay không), vì cả hai toán hạng là cùng một giá trị đọc. Rất có thể tác giả muốn so với field của `other`:

~~~java
boolean sameNameAs(Profile other) {
    return other != null && Objects.equals(name, other.name);
}
~~~

Những rule dạng **self-comparison/self-equality** giúp nhận diện sai lầm do copy/paste. Nhưng **không tự suy ra mọi chỗ so một biến với chính nó đều vô nghĩa**: một số phép kiểm tra số học dấu phẩy động hoặc code chuyên biệt có mục đích khác. Cần phân biệt checker cụ thể và semantics Java tương ứng.

### Cách tự xác minh

1. Viết thành mệnh đề mà phép so sánh thực hiện.
2. Xem hai toán hạng có thật sự cùng biểu thức/giá trị không.
3. Đối chiếu ý định logic: so đối tượng hiện tại với `other` hay kiểm tra một thuộc tính đặc biệt?
4. Viết test cho hai profile khác nhau.
5. Sửa expression, không chỉ suppress cảnh báo.

## 9. Compiler diagnostic và Error Prone diagnostic khác nhau thế nào?

Xét ba ví dụ:

~~~java
int count = "three";                 // Lỗi kiểu do javac.
List<String> ids = List.of("1", "2");
boolean found = ids.contains(1);     // Java có thể biên dịch; rule có thể cảnh báo.
new IllegalStateException("oops");   // Java có thể biên dịch; DeadException có thể cảnh báo.
~~~

Khi một build thất bại, có thể do:

- **javac error:** chương trình không hợp lệ theo ngôn ngữ.
- **Error Prone bug checker với severity ERROR:** một vi phạm rule được cấu hình là lỗi khi biên dịch.
- **Lỗi cấu hình plugin:** không nạp được Error Prone, JDK không tương thích, thiếu quyền truy cập module hoặc thiếu class.
- **Annotation processor error:** processor khác phát lỗi trong cùng build.
- **Build tool/CI policy:** bước khác quyết định thất bại dựa trên báo cáo hoặc ngưỡng riêng.

Cần phân biệt **lỗi trong code được tìm ra** với **lỗi hạ tầng của quá trình phân tích**. Không nên chữa một lỗi khởi tạo plugin bằng cách suppress một bug checker trong source.

### Một diagnostic minh họa

~~~text
src/main/java/AccountService.java:5: error: [DeadException]
The exception is created but not thrown.
    new IllegalArgumentException("invalid account");
    `
~~~

Đây là **thông báo được biên soạn để minh họa**, không phải nội dung nguyên văn từ một bản Error Prone xác định. Khi gặp finding thật, hãy lấy **rule ID, vị trí, source snippet và message** từ output của bản đang chạy.

## 10. Cấu trúc và giới hạn của các luật Error Prone

Một số rule có thể được đánh giá dựa chủ yếu trên:

- **Cấu trúc AST:** ví dụ tạo ngoại lệ mà không dùng.
- **Thông tin kiểu:** ví dụ collection chứa phần tử không tương thích.
- **Thông tin symbol/method resolution:** cần biết chính xác API nào được gọi.
- **Annotation và contract của thư viện:** đánh giá giá trị trả về, phương thức thuần túy hoặc ý định API.
- **Suy luận cục bộ:** xét vài phép gán, điều kiện hoặc expression liên quan.

Tuy nhiên Error Prone **không phải là lời hứa về phân tích tổng quát của mọi thuộc tính Java**. Một số hạn chế thường cần xem:

| Khía cạnh | Điều nên kỳ vọng | Điều không được mặc định |
| --- | --- | --- |
| AST và symbol | Thế mạnh chính của Error Prone | Không có đường nào bị mất trong framework runtime |
| Java types | Nhiều bug checker dựa trên type system | Toàn bộ các quy tắc nghiệp vụ đã được kiểm tra |
| Data flow | Một số phép kiểm tra dùng suy luận liên quan | Mọi đường liên phương thức đều được truy |
| Nullness | Có khả năng mở rộng bởi checker/plugin phù hợp | Có sẵn một phân tích nullness toàn ứng dụng với mọi annotation |
| Taint/security | Có thể có rule API/bảo mật cụ thể | Tự động truy mọi source → sink qua mọi module |
| Bytecode | Chạy khi javac biên dịch Java source | Thay thế một bộ quét độc lập trên JAR production |
| Runtime/concurrency | Bắt một số mẫu nguy hiểm | Chứng minh mọi lịch thread và trạng thái runtime an toàn |

Khi mục tiêu là phát hiện SQL injection phức tạp xuyên nhiều service, Error Prone có thể là **một lớp phòng vệ bổ trợ**, không nên coi nó tự thay thế các công cụ SAST/taint chuyên dụng.

## 11. Tích hợp trực tiếp với javac: hiểu cơ chế trước khi cấu hình

Về mặt khái niệm, Error Prone được kích hoạt trong lời gọi javac bằng cơ chế plugin:

~~~text
javac ... -Xplugin:ErrorProne ...
~~~

Trong thực tế cần:

1. JAR Error Prone/core và các dependency cần thiết có mặt ở đúng **compiler/plugin classpath**.
2. Cấu hình sử dụng **javac** và phiên bản JDK tương thích.
3. Các tham số rule được chuyển tới **Error Prone plugin**, không bị javac hiểu nhầm là tùy chọn không biết.
4. Nếu build dùng JDK với module access ràng buộc, cung cấp cấu hình tương thích được hướng dẫn cho **cặp phiên bản**.
5. Build thực sự gọi compiler tích hợp Error Prone cho **source set mong muốn**.

**Lưu ý về cú pháp:** `-Xplugin:ErrorProne` là phần kích hoạt plugin; cách đóng gói, trích dẫn và truyền thêm tùy chọn `-Xep:...` trên dòng lệnh thuần có thể tùy wrapper javac/build tool. Không nên dán một chuỗi ghép tùy tiện rồi coi nó sẽ hoạt động trên mọi JDK; nên dùng plugin Gradle hoặc cấu hình Maven được tài liệu hóa cho đúng version.

### Không chạy code để “chứng minh” chỉ bằng lý thuyết

Một cấu hình compile có thể **biên dịch thành công nhưng Error Prone chưa chạy** nếu plugin không được nạp vào tác vụ thực tế. Khi triển khai, cần có **một mẫu code vi phạm rule đã biết** để xác nhận diagnostic xuất hiện. Thành công khi không có warning chưa đủ xác nhận tích hợp.

## 12. Gradle: một hướng tích hợp phổ biến

Dự án Gradle dùng javac thường có thể sử dụng plugin hệ sinh thái **`net.ltgt.errorprone`** để kết nối Error Prone với tác vụ `JavaCompile`. Ví dụ minh họa **Groovy DSL**:

~~~groovy
plugins {
    id 'java'
    id 'net.ltgt.errorprone' version 'PLUGIN_VERSION'
}

repositories {
    mavenCentral()
}

dependencies {
    errorprone 'com.google.errorprone:error_prone_core:ERROR_PRONE_VERSION'
}

tasks.withType(JavaCompile).configureEach {
    // Các quy tắc và mức severity cần được lựa chọn theo chính sách.
    // Ví dụ, có thể dùng API options.errorprone trong plugin phù hợp.
}
~~~

**Thay `PLUGIN_VERSION` và `ERROR_PRONE_VERSION` bằng các bản phát hành thật tương thích** với Gradle/JDK của dự án. Đoạn trên là **mẫu cấu trúc** chứ không phải build script chạy được nguyên trạng vì placeholder chưa được thay.

Điểm cần hiểu:

- Plugin tạo cơ chế tích hợp với `JavaCompile`.
- Configuration `errorprone` cung cấp artifact Error Prone cho compile task.
- Compiler chạy javac với các tùy chọn do plugin cung cấp.
- Các rule có thể được điều chỉnh ở cấp task/source set.
- Cần xác minh Error Prone thực sự chạy trên `compileJava` và những task khác khi có chính sách tương ứng.

### Cấu hình cấp task: phân biệt main và test

Mẫu minh họa tiếp theo chỉ thể hiện **ý định điều chỉnh**; API chi tiết có thể thay đổi theo phiên bản plugin:

~~~groovy
tasks.named('compileJava', JavaCompile) {
    // Ví dụ với plugin có hỗ trợ cấu hình Error Prone trên JavaCompile.
    options.errorprone.error('CollectionIncompatibleType')
}

// Không nên mặc định tắt mọi rule ở compileTestJava.
// Nếu khác profile, cần có lý do và kiểm thử coverage.
~~~

Khi dự án có source sets hoặc custom compile tasks, không được mặc định `compileJava` đại diện cho mọi Java code được build. Nên xem task nào dùng javac và Error Prone được bật ở task nào.

### Quy trình xác minh tích hợp Gradle

1. Chọn một rule có mẫu vi phạm dễ tái hiện.
2. Biên dịch source set tương ứng.
3. Kiểm tra output có rule ID của Error Prone.
4. Thử sửa mẫu code, chạy lại và xác nhận finding biến mất.
5. Kiểm tra tác vụ compile trong CI sử dụng cùng JDK/plugin/rule settings.
6. Nếu generated source hoặc test source nằm trong phạm vi riêng, xác nhận chính sách từng task.

Không phải lúc nào cũng cần bật tất cả rule ở mức `ERROR` ngay từ ngày đầu; một số nhóm rollout theo baseline và chất lượng tín hiệu của từng rule.

## 13. Maven: cùng ý tưởng nhưng cơ chế classpath khác

Với Maven, tích hợp Error Prone thường đi qua **`maven-compiler-plugin`** và phần cấu hình compiler plugin/classpath phù hợp. Mẫu XML dưới đây **minh họa ý định** chứ không phải POM hoàn chỉnh áp dụng cho mọi version:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <version>COMPATIBLE_COMPILER_PLUGIN_VERSION</version>
  <configuration>
    <compilerArgs>
      <arg>-Xplugin:ErrorProne</arg>
    </compilerArgs>
    <annotationProcessorPaths>
      <path>
        <groupId>com.google.errorprone</groupId>
        <artifactId>error_prone_core</artifactId>
        <version>ERROR_PRONE_VERSION</version>
      </path>
    </annotationProcessorPaths>
  </configuration>
</plugin>
~~~

**Cảnh báo tương thích:** Đây là **khung cấu hình** cho thấy plugin được kích hoạt và artifact được đưa vào một đường classpath liên quan compiler. Khả năng chạy thành công phụ thuộc JDK, phiên bản `maven-compiler-plugin`, cách chạy in-process/fork, `annotationProcessorPaths`, module access và các tùy chọn compiler bổ sung. Trong cấu hình Maven, việc đặt JAR ở `annotationProcessorPaths` có thể được dùng như một cách đưa JAR lên đường nạp của compiler; **Error Prone vẫn là javac plugin, không phải annotation processor JSR 269**.

Nếu dự án sử dụng một giải pháp tích hợp Maven chuyên biệt hoặc quy ước tổ chức khác, cần theo **hướng dẫn của plugin hiện hành** chứ không sao chép nguyên đoạn từ bài học.

### Cần kiểm tra gì ở Maven?

- `mvn compile` có thật sự kích hoạt javac chứa Error Prone không?
- Dependency Error Prone có xuất hiện ở classpath/processor path mà compiler dùng không?
- Compiler process có nhận plugin arguments đúng không?
- JDK dùng bởi Maven có phải JDK được kỳ vọng, hay chỉ là JDK của IDE?
- `mvn test-compile` có được phân tích như `compile` không?
- Các execution của compiler plugin có cấu hình khác nhau cho main và test không?
- Lỗi kiểu “plugin not found” là vấn đề thiết lập, không phải bug checker finding.

## 14. Chọn rule và mức severity

Error Prone cung cấp cơ chế lựa chọn bug checkers và điều chỉnh cách chúng được báo. Một họ tùy chọn thường gặp dùng dạng:

~~~text
-Xep:CheckName:OFF
-Xep:CheckName:WARN
-Xep:CheckName:ERROR
~~~

Đây là **dạng tên tùy chọn của Error Prone**. Cách truyền chúng vào compiler (đặc biệt cách quote/gom argument trong javac trực tiếp hoặc Maven) phải đúng hướng dẫn cho phiên bản đang dùng; không được coi mỗi dòng trên là lệnh shell chạy độc lập.

| Mức | Ý nghĩa ý tưởng | Tác động thường gặp |
| --- | --- | --- |
| **OFF** | Không chạy/không báo checker theo cơ chế tùy chọn đó | Có nguy cơ mất coverage nếu tắt không có lý do |
| **WARN** | Báo vấn đề dưới dạng warning | Có thể vẫn biên dịch thành công |
| **ERROR** | Báo lỗi theo mức chặn biên dịch | Compile task có thể thất bại |
| **Mức mặc định** | Theo bản và cấu hình của checker | Không được tự suy khi chưa xác minh |

Một số checker còn có phân loại khuyến nghị sửa hoặc hướng dẫn riêng; không nên ép mọi công cụ sử dụng cùng ba cấp severity.

### Ví dụ ra quyết định

Với `CollectionIncompatibleType` trên mã mới của production, nhóm có thể chọn mức chặn biên dịch nếu ít false positive và sửa dễ. Với một checker gây nhiều warning trên code legacy, nhóm có thể bắt đầu ở mức warning, triage các trường hợp thực rồi dần tăng mức chặn.

Tuy vậy **không nên chuyển mọi finding sang OFF** chỉ để build xanh: đó là làm giảm số báo cáo bằng cách giảm kiểm tra, không chứng minh lỗi đã được sửa.

## 15. `@SuppressWarnings` và ngoại lệ có kiểm soát

Nhiều checker của Error Prone hỗ trợ suppression theo tên check trong `@SuppressWarnings`. Ví dụ minh họa:

~~~java
import java.util.List;

final class LegacyBridge {
    @SuppressWarnings("CollectionIncompatibleType")
    static boolean legacyContains(List<String> values, Object value) {
        // API legacy intentionally receives an Object; contract được quản lý ở biên.
        return values.contains(value);
    }
}
~~~

Code này mô tả một API legacy có thể nhận `Object` từ caller. Nó **không tự chứng minh suppression hợp lệ**; phải có giải thích rõ rằng method được thiết kế để kiểm tra membership trên collection một cách tổng quát, cùng thông tin về kiểu dữ liệu thực sự có thể xuất hiện.

### Quy tắc suppression tốt

1. Đọc đúng **checker ID** từ diagnostic thực tế.
2. Xác minh bằng chứng và contract.
3. Nếu cần ngoại lệ, giới hạn trong **method/statement/rule** nhỏ nhất mà công cụ cho phép.
4. Ghi lý do kỹ thuật cụ thể, owner hoặc issue cần theo dõi.
5. Xem lại khi nâng Error Prone/JDK hoặc thay API.
6. Không suy rằng code đã an toàn chỉ vì warning biến mất.

**Không phải checker nào cũng hỗ trợ suppression giống nhau**, và nhiều công cụ Java không dùng chung một bộ ID `@SuppressWarnings`. Kiểm tra tài liệu rule và cơ chế thực tế của phiên bản được dùng.

### Vì sao suppression rộng nguy hiểm?

~~~java
// Đây chỉ là ví dụ cho nguy cơ suppression diện rộng.
@SuppressWarnings({"SomeCheck", "AnotherCheck"})
class EntireModuleBridge {
    // Mọi đoạn có hiệu lực suppression theo tool có thể bị che.
}
~~~

Một suppression đặt ở class có thể ảnh hưởng tới nhiều method hơn dự định. Nó có thể che finding mới trong tương lai, làm méo số liệu chất lượng và gây false negative **trong báo cáo nhìn thấy**.

## 16. Không bật rule và bị ẩn warning là hai hiện tượng khác nhau

Giả sử dashboard CI không có finding `CollectionIncompatibleType`. Có ít nhất bốn khả năng:

1. Checker **không được bật** hoặc bị đặt `OFF`.
2. Source **không được compile** trong JavaCompile task chạy Error Prone.
3. Checker đã chạy nhưng **không nhận ra mẫu** do giới hạn logic/kiểu.
4. Finding đã được tạo nhưng **suppressed** hoặc không được hiển thị trong bộ lọc báo cáo.

~~~mermaid
flowchart TD
    A["Source được compile"] --> B{"Error Prone plugin hoạt động?"}
    B -->|Không| X["Không có phân tích Error Prone"]
    B -->|Có| C{"Checker được bật?"}
    C -->|Không| Y["Không có kiểm tra loại này"]
    C -->|Có| D{"Mẫu có khớp?"}
    D -->|Không| Z["Không phát finding"]
    D -->|Có| E{"Có suppression/filter?"}
    E -->|Có| H["Finding bị ẩn hoặc bỏ qua"]
    E -->|Không| F["Diagnostic xuất hiện"]
~~~

Đừng dùng `0 warnings` làm bằng chứng code an toàn khi chưa biết các tầng trên. Error Prone tích hợp tốt vào build nhưng **độ bao phủ vẫn phụ thuộc task, rule và classpath**.

## 17. Error Prone với test source, generated code và compile tasks

Trong dự án nhiều module, cần xác định nơi rule chạy:

| Vùng mã | Câu hỏi cấu hình |
| --- | --- |
| `src/main/java` | Tác vụ `compileJava` có áp Error Prone không? |
| `src/test/java` | `compileTestJava` có phân tích không, và dùng rule profile nào? |
| Generated Java source | Các tệp sinh được đưa vào JavaCompile task nào? |
| `.class` sinh sẵn từ dependency | Error Prone có đang biên dịch source của class ấy không? |
| Submodule/JAR độc lập | Tác vụ Maven/Gradle nào có plugin? |
| IDE incremental compiler | IDE dùng javac Error Prone, hay engine phân tích khác? |

**Mã test** có thể cố ý viết những trường hợp lỗi để test handling; một finding đúng có thể là **expected diagnostic**, không nên gọi nó false positive chỉ vì nằm trong test. Nhưng cũng không nên tắt mọi rule trong test: test có thể rò resource, làm lộ credential trong CI hoặc chứa bug khiến test pass giả.

**Mã sinh** thường được sửa ở schema/template/generator thay vì file output. Tuy nhiên class generated chạy trong production vẫn có thể có bug thật, nên cần hiểu coverage của source và bytecode trước khi loại khỏi checkers.

### Cách triển khai thận trọng

- Giữ một **baseline rule** có ý nghĩa cho main.
- Test có thể có override hẹp theo trường hợp intentional.
- Generated code có thể nới một số rule hình thức gây nhiễu, nhưng không mặc định tắt toàn bộ correctness/security.
- Dùng mẫu test cấu hình để xác nhận một lỗi thật trên main **vẫn được phát hiện** sau mỗi thay đổi profile.
- Nếu CI phân tích bytecode ở bước khác, mô tả rõ lớp kiểm tra bổ sung; không xem nó giống Error Prone.

## 18. Phân biệt Error Prone và SpotBugs/Checkstyle/PMD

Không có công cụ duy nhất phù hợp mọi nhóm lỗi. Một so sánh định hướng:

| Công cụ | Điểm tích hợp thường gặp | Thế mạnh thường thấy | Điều cần bổ sung/kiểm tra |
| --- | --- | --- | --- |
| **Error Prone** | Trong javac compilation | Bug pattern trên AST/symbol/types, phản hồi sớm khi build | Không mặc định có phân tích taint sâu toàn hệ thống |
| **SpotBugs** | Phân tích bytecode sau compile | Tìm nhiều mẫu bug ở mức class/JVM | Cần artifact bytecode và model tương ứng |
| **Checkstyle** | Kiểm tra source/convention | Coding standards, style, một số quy tắc cấu trúc | Không thay thế bug checker ngữ nghĩa sâu |
| **PMD** | Phân tích source theo rule set | Design, maintainability, lỗi code và rule mở rộng | Độ sâu/type resolution tùy rule và cấu hình |
| **Taint/SAST chuyên dụng** | Tùy hệ thống | Source → propagation → sink, cảnh báo bảo mật | Cần trust boundaries, models và kiểm tra đường khả thi |
| **Java tests** | Thực thi chương trình | Hành vi cụ thể theo input và môi trường | Chỉ bao phủ những tình huống được test |

Các mô tả là **định hướng, không phải tuyên bố năng lực cố định cho mọi phiên bản**. Có checkers của Error Prone dùng thông tin data flow, và các công cụ khác cũng có những luật ngữ nghĩa. Hãy so sánh **từng rule và mô hình phân tích**, không chỉ tên sản phẩm.

### Lớp kiểm tra bổ sung nhau

~~~mermaid
flowchart LR
    S["Java source"] --> P["Error Prone + javac"]
    P --> B["Compiled .class"]
    B --> F["Bytecode analysis"]
    S --> T["Source/SAST analysis"]
    F --> C["Tổng hợp findings"]
    T --> C
    P --> C
    C --> R["Triage + fix + tests"]
~~~

Một loại lỗi có thể được phát hiện bởi nhiều tool. Hệ CI cần chống đếm trùng vô lý, nhưng không nên vì sợ trùng mà tắt toàn bộ lớp kiểm tra có tín hiệu tốt.

## 19. Error Prone và NullAway: quan hệ tích hợp cần hiểu đúng

**NullAway** là một công cụ kiểm tra nullness tĩnh trong hệ sinh thái Java, thường có thể tích hợp như một **plugin/checker cho Error Prone**. Đây là phần mở rộng riêng với dependency và cấu hình của nó, không nên mặc định nó đã chạy chỉ vì Error Prone được bật.

Với một nullness checker phù hợp, kiểu hợp đồng:

~~~java
import org.jspecify.annotations.Nullable;

static int length(@Nullable String value) {
    return value.length();
}
~~~

có thể tạo cảnh báo về việc dereference nullable, **nhưng cú pháp/semantics annotation mà checker hiểu phụ thuộc vào công cụ cụ thể**. Ví dụ dùng JSpecify để diễn đạt contract, không có nghĩa mọi cấu hình NullAway mặc định hiểu mọi annotation JSpecify theo cùng cách. Cần đối chiếu hỗ trợ annotation, phạm vi package được đánh dấu, mô hình thư viện và phiên bản.

### Không ngầm coi tất cả bộ phân tích nullness là tương đương

- Một checker có thể theo `@Nullable` và `@NonNull` của một thư viện.
- Một checker khác có default non-null cho package/class.
- Có checker yêu cầu cấu hình tập package được phân tích.
- Một số checker quan tâm implementation, số khác dựa nhiều vào annotation summary.
- `@SuppressWarnings` hoặc external annotations có thể khác ý nghĩa giữa công cụ.

**Đặt đúng câu hỏi:** Error Prone đang chạy checker nào, checker đó hiểu contract nullness nào, và source set nào nằm trong phạm vi? Nếu không có checker nullness phù hợp, việc `javac` + Error Prone compile thành công **không chứng minh không có NPE**.

## 20. Đọc finding Error Prone theo luật, message, vị trí và mức độ

Ví dụ diagnostic minh họa:

~~~text
src/main/java/example/Users.java:5: warning: [CollectionIncompatibleType]
Argument type Integer does not match the element type String.
    return ids.contains(requestedId);
               `
~~~

Lưu ý: lời văn và dấu cột là ví dụ giảng dạy, không phải output chuẩn được cam kết.

Khi triage, ghi:

| Trường | Câu hỏi cần trả lời |
| --- | --- |
| **Rule** | Đây là checker nào? Tài liệu của phiên bản đang dùng nói gì? |
| **Message** | Công cụ phát biểu mismatch gì, với symbol/type nào? |
| **Primary location** | Dấu cảnh báo gắn ở call, biểu thức hay kiểu? |
| **Severity** | ERROR/WARN có được override không? |
| **Evidence** | Danh sách có kiểu gì, đối số có kiểu gì, code có dùng raw type không? |
| **Intent** | Code muốn so ID số hay ID chuỗi? |
| **Fix** | Sửa gọi API, thiết kế kiểu dữ liệu, contract hay checker config? |
| **Scope** | Cảnh báo nằm trong main, test, generated hay library được tự biên dịch? |

### Severity khác confidence

Nếu Error Prone phát finding mức `ERROR`, điều đó thường làm compile fail theo cấu hình. Nó **không tự là xác suất 100% chương trình sẽ crash**. Một bug pattern có thể có ngoại lệ nghiệp vụ.

Tương tự, mức `WARNING` không có nghĩa rủi ro thấp; nó là mức báo cáo/policy của checker. Khi quyết định sửa, cần xét **hành vi thật, độ khả thi, ảnh hưởng, vị trí trong production và bằng chứng của rule**.

## 21. False positive: khi nào cần kiểm tra ngữ cảnh?

Một warning có thể là false positive hoặc ngoại lệ có chủ đích. Ví dụ:

~~~java
static boolean intentionallyRejectsNonString(java.util.List<String> names) {
    return names.contains(Integer.valueOf(42));
}
~~~

Nếu đây là một **test cho hành vi API** được thiết kế có chủ ý để xác minh danh sách không chứa đối tượng khác kiểu, kiểm tra `contains(42)` có thể được viết cố tình. Nhưng trong mã production, mẫu này thường là dấu hiệu nhầm kiểu.

Trước suppression:

1. Xem mục đích của phép kiểm tra và contract.
2. Nếu là test cố ý, đánh dấu **expected behavior** thay vì gọi rule sai.
3. Xem có cách viết test rõ nghĩa hơn mà không cần suppression không.
4. Nếu suppression cần thiết, giới hạn vào đúng method.
5. Theo dõi khi version checkers đổi, vì một số ngoại lệ có thể được xử lý tốt hơn sau nâng cấp.

**Một finding đúng về mẫu cú pháp không nhất thiết là một bug nghiệp vụ.** Đó là lý do Error Prone, dù tích hợp javac, vẫn cần quy trình đọc và xác minh kết quả.

## 22. False negative và giới hạn trong một lần compile

Ngược lại, một lỗi thật có thể không được Error Prone báo vì:

- Chưa có checker cho loại lỗi đó.
- Checker phù hợp bị đặt `OFF`.
- Method/file không nằm trong JavaCompile task đang chạy plugin.
- Source đã chuyển sang dependency JAR nhưng plugin chỉ phân tích source hiện tại.
- Phần code được sinh bởi tool khác sau điểm checker chạy, hoặc không được compiler task này bao phủ.
- Call graph/callback/library effect nằm ngoài khả năng checker.
- Annotation/contract sai hoặc không được nhận diện.
- Rule chưa có model cho API riêng của dự án.
- Một finding bị suppress.
- Lỗi plugin/JDK làm bước phân tích không chạy đúng, nhưng pipeline vẫn thực hiện bước khác.

### Vì sao không báo không đủ kết luận an toàn?

Giả sử code có đường:

~~~java
static String choose(boolean enabled) {
    return enabled ? "ok" : null;
}

static int read(boolean enabled) {
    return choose(enabled).length();
}
~~~

Có thể xảy ra NPE khi `enabled == false`. Nhưng chỉ có lỗi thật chưa đủ để khẳng định bản Error Prone mặc định **chắc chắn** phát hiện xuyên lời gọi `choose`. Phải có checker nullness hoặc bug checker với phạm vi và model thích hợp.

**Error Prone không phải một bộ chứng minh tổng quát về mọi path qua toàn bộ chương trình.** Hãy chọn công cụ/checker bổ sung khi yêu cầu là phân tích nullness liên phương thức, taint bảo mật hoặc typestate tài nguyên sâu.

## 23. Mở rộng bằng checker của tổ chức

Một lợi ích của kiến trúc Error Prone là có thể viết **custom bug checkers** cho những mẫu API hay sai trong codebase, tận dụng AST/symbol/type information từ javac.

Ví dụ một tổ chức muốn cấm gọi:

~~~java
AuditLog.writeRaw(userProvidedText);
~~~

nếu API được quy định chỉ dành cho dữ liệu đã phân loại. Checker có thể:

- Nhận diện chính xác symbol của `AuditLog.writeRaw`.
- Phát diagnostic khi code gọi API bị cấm trong phạm vi cần bảo vệ.
- Đề xuất dùng wrapper đã được duyệt.
- Được chạy trong compile task và chặn code mới theo policy.

**Giới hạn rất quan trọng:** Chỉ nhìn tên `userProvidedText` hoặc AST của lời gọi không chứng minh đối số là dữ liệu chưa tin cậy trong mọi ngữ cảnh. Nếu muốn rule kiểm tra **nguồn dữ liệu từ request qua nhiều helper**, phải xây data-flow/taint model tương ứng hoặc dùng công cụ bổ sung.

### Thiết kế một rule nội bộ có tín hiệu tốt

1. Viết contract API và hiện tượng muốn cấm.
2. Chọn AST node và symbol cần match.
3. Xác định điều kiện loại trừ hợp lệ.
4. Viết positive samples: code phải báo.
5. Viết negative samples: code phải không báo.
6. Kiểm tra trường hợp generic, overload, static import và type inference.
7. Xác định severity, message và fix có thể áp dụng.
8. Thử rule trong CI ở chế độ warning trước khi nâng thành blocking.
9. Theo dõi false positive qua các phiên bản Java và dependency.

Không cần xây một checker phức tạp cho mọi quy tắc dự án. Có những quy tắc style hoặc kiến trúc mà công cụ khác phù hợp hơn về chi phí và bảo trì.

## 24. Suggested fixes và sửa tự động: lợi ích lẫn rủi ro

Một số checker trong Error Prone có thể gợi ý hoặc hỗ trợ **sửa code tự động** theo cơ chế refactoring/patching tương ứng.

Ví dụ một quy tắc có thể đề xuất thay lời gọi dễ nhầm bằng mẫu an toàn hơn. Tuy nhiên:

- Suggested fix có thể thay đổi semantics nếu ý định nghiệp vụ khác với giả định checker.
- Có thể ảnh hưởng import, formatting hoặc expression precedence.
- Không phải checker nào cũng có automated fix.
- Chạy patch hàng loạt cần review và test.
- Cấu hình chạy ở chế độ apply patch phụ thuộc phiên bản và cách tích hợp javac/build tool.

Trong hệ sinh thái Error Prone còn có cơ chế như **Refaster** cho những mẫu chuyển đổi source theo template, nhưng không nên đồng nhất nó với **mọi bug checker đều tự sửa được**.

**Quy trình an toàn:** kiểm tra diff → chạy compile/test → so sánh finding trước/sau → review ý nghĩa API. Không dùng việc warning biến mất sau một fix tự động làm bằng chứng duy nhất rằng chương trình đúng.

## 25. Tạo một thí nghiệm nhỏ để xác minh Error Prone đang chạy

Muốn xác nhận build không chỉ “có dependency Error Prone” mà **thực sự chạy checker**, dùng một mẫu độc lập.

~~~java
import java.util.List;

final class ErrorProneSmoke {
    static boolean shouldBeFlagged() {
        List<String> names = List.of("alice", "bob");
        return names.contains(Integer.valueOf(7));
    }
}
~~~

**Cách thực hiện ở dự án thử nghiệm, không nên giữ mã lỗi trong production:**

1. Tạo source test riêng hoặc nhánh tạm chứa một mẫu checker đã bật.
2. Xác nhận JDK/Gradle/Maven và compiler đã được cấu hình.
3. Chạy compile task chứa mẫu code.
4. Quan sát output có **checker ID** tương ứng hay không.
5. Nếu có finding, thử đổi `contains(Integer.valueOf(7))` thành phép kiểm tra phù hợp ý định, ví dụ `contains("7")`.
6. Chạy lại compile; finding liên quan phải biến mất.
7. Đảm bảo sample được loại khỏi source production sau kiểm tra.

Nếu không xuất hiện finding, kiểm tra từng lớp:

~~~mermaid
flowchart TD
    A["Compile task chạy?"] --> B{"Plugin Error Prone nạp thành công?"}
    B -->|Không| E["Sửa compiler/plugin/JDK integration"]
    B -->|Có| C{"Source được compile và checker enabled?"}
    C -->|Không| F["Sửa scope hoặc rule config"]
    C -->|Có| D{"Mẫu khớp checker phiên bản này?"}
    D -->|Không| G["Đối chiếu rule docs và test fixture"]
    D -->|Có| H["Kiểm tra suppression và report"]
~~~

**Không thay đổi hàng chục option cùng lúc** nếu mục tiêu là xác định nguyên nhân. Hãy bắt đầu từ một rule, một mẫu và một task.

## 26. Từ cục bộ tới CI: thống nhất compiler và rule profile

Giả sử developer dùng JDK A, CI dùng JDK B; hoặc developer compile bằng IDE internal compiler nhưng CI chạy javac + Error Prone. Họ có thể thấy bộ cảnh báo khác nhau.

Một pipeline có thể tổ chức:

~~~text
1. Resolve JDK / toolchain / dependencies
2. Compile source with javac + Error Prone
3. Run unit tests
4. Run additional static analysis, where configured
5. Aggregate findings / check policy
6. Package release artifact
~~~

Đây là thứ tự minh họa, không phải quy định mọi dự án phải build theo cách đó.

### Các yếu tố cần đồng nhất

| Yếu tố | Vì sao quan trọng? |
| --- | --- |
| **JDK/toolchain** | Error Prone phụ thuộc tương thích javac và module access |
| **Error Prone core version** | Tập checkers và behavior có thể thay đổi |
| **Gradle/Maven plugin version** | Cách truyền args và compiler path khác nhau |
| **Source sets/modules** | Không phải task nào cũng được quét |
| **Rule profile / overrides** | Cùng code có thể được báo ở mức khác nhau |
| **Suppression policy** | Finding có thể bị ẩn ở một môi trường |
| **Compiler flags / annotation processing** | Có thể ảnh hưởng symbol, source sinh và behavior |
| **Build caching/incrementality** | Task bị bỏ qua khi inputs không đổi; cần hiểu khi đánh giá smoke test |
| **CI gate policy** | ERROR, WARNING và lỗi công cụ có thể dẫn tới quyết định khác nhau |

**Không nên dùng tên `compileJava` trên log để tự kết luận đã chạy Error Prone**: hãy kiểm tra output, cấu hình task và một smoke test có chủ đích.

## 27. Khi Error Prone làm build thất bại

Một lỗi trong pipeline có thể là:

### A. Bug checker phát finding ở mức ERROR

Ví dụ `DeadException` hoặc checker khác được cấu hình chặn compile. Cách xử lý: đọc rule ID, message, location, xác minh mẫu lỗi, sửa code hoặc ngoại lệ có căn cứ.

### B. Plugin không nạp được

Ví dụ compiler không tìm thấy plugin tên `ErrorProne`. Cách xử lý: kiểm tra dependency/plugin path, Gradle/Maven configuration, compiler task và version.

### C. JDK không tương thích

Lỗi liên quan javac internal APIs, module export hoặc class linkage. Cách xử lý: chọn cặp Error Prone/JDK/Gradle/Maven được hỗ trợ và dùng cấu hình tương thích, không suppress code.

### D. Kết quả khác giữa máy cá nhân và CI

Có thể do source set, cache, JDK, compiler, rule profile hoặc thời điểm generated sources xuất hiện. Cách xử lý: so sánh compiler invocation/task và metadata môi trường.

### E. Annotation processor khác gây lỗi

Error Prone và processor có thể cùng tham gia build. Cần xem stack trace/source of diagnostic; không phải mọi lỗi ở giai đoạn compile đều do Error Prone.

### Mẫu dữ liệu nên giữ khi báo lỗi tích hợp

~~~text
JDK version:
Gradle/Maven version:
Error Prone core version:
Integration plugin version:
Compile task/goal:
Target source set/module:
Compiler arguments:
Full first error message:
Rule ID (nếu có):
Relevant plugin and processor dependencies:
Observed behavior on clean/non-incremental compile:
~~~

Không phải mọi log đều in đầy đủ flags; nếu thiếu dữ liệu, ghi “không được cung cấp” thay vì đoán.

## 28. Rollout theo từng bước cho một codebase legacy

Một codebase lớn có thể có nhiều warning tồn tại từ lâu. Bật đồng loạt mọi checker ở mức ERROR có thể khiến build thất bại hàng loạt, tạo áp lực suppress rộng.

Cách triển khai có thể gồm:

1. **Khảo sát:** xác minh Error Prone chạy trên main, test và các module cần thiết.
2. **Ghi baseline:** số finding theo checker và source set; không chỉ tổng số warning.
3. **Ưu tiên:** chọn checkers có tín hiệu cao, hậu quả thật và chi phí sửa thấp.
4. **Thử warning:** xử lý false positive/model trước khi bật blocking cho checker đó.
5. **Sửa theo nguyên nhân:** gom finding do một API hoặc mẫu helper sai dùng chung.
6. **Quản lý ngoại lệ:** mỗi suppression có lý do, phạm vi nhỏ và owner.
7. **Chặn hồi quy:** tăng mức chặn cho code mới hoặc rule đã ổn định.
8. **Nâng phiên bản có kiểm soát:** chạy so sánh rule behavior trước/sau.
9. **Bổ sung công cụ:** dùng SpotBugs, SAST hoặc nullness checker cho các thuộc tính Error Prone chưa bao phủ.
10. **Đo hiệu quả:** kiểm tra finding thật bị loại, false positive và thời gian compile.

Chính sách rollout phụ thuộc dự án. Một thư viện bảo mật quan trọng có thể yêu cầu gate nghiêm từ đầu; một monorepo legacy cần chia giai đoạn để bảo đảm quá trình không bị gián đoạn.

## 29. Rủi ro của việc chỉ tối ưu số warning

Một nhóm thấy `150 warnings` và muốn về `0` có thể:

- Tắt checkers gây nhiều warning.
- Exclude các module cũ.
- Chỉ compile phần mã mới.
- Thêm `@SuppressWarnings` ở cấp class/package quá rộng.
- Dùng filter chỉ hiển thị ERROR.
- Giữ một JDK không tương thích khiến plugin không chạy đúng.

Những cách này có thể làm **số finding nhìn thấy giảm** mà không sửa lỗi thật.

Một dashboard tốt nên tách:

| Số liệu | Ý nghĩa |
| --- | --- |
| Số compile tasks có Error Prone hoạt động | Coverage của cơ chế tích hợp |
| Số source files/classes thực sự được compile | Phạm vi được xét trong lần chạy |
| Số checkers được bật | Coverage theo loại bug |
| Findings trước suppression/filter | Tín hiệu gốc |
| Findings bị suppress | Nợ ngoại lệ có thể kiểm toán |
| Findings mới theo rule | Hồi quy đang phát sinh |
| Compile failures do rule | Những gate chặn code |
| Lỗi tích hợp/unsupported JDK | Tính hợp lệ của pipeline |

**Không phải Error Prone tự xuất tất cả các trường thống kê này**. Một số cần được ghi từ Gradle/Maven/CI hoặc hệ tổng hợp báo cáo.

## 30. Đọc Error Prone theo lăng kính false positive/false negative

Một finding có thể không hoàn toàn khớp ý định do:

- **False positive hoặc expected diagnostic:** mẫu bị nhận diện nhưng là hành vi cố ý.
- **False negative do checker bị tắt:** rule không được chạy.
- **False negative do code ngoài scope:** nguồn không được javac plugin biên dịch.
- **False negative do model:** checker không theo dõi mối liên hệ qua helper, callback, reflection.
- **False negative do contract sai:** annotation nói non-null nhưng implementation trả null.
- **Khác biệt cấu hình:** source set hoặc IDE không dùng cùng Error Prone profile.

Nên lập một trace triage:

~~~text
Finding / suspected missed bug:
  Rule:
  Source file and method:
  Error Prone version and JDK:
  Compiler task actually analyzed:
  Concrete Java behavior:
  Reason for true/false positive, or missed path:
  Evidence (type, symbol, CFG, contract, test):
  Action (fix, model, rule config, suppression):
~~~

Những thông tin này còn hữu ích khi quyết định **có nên viết custom bug checker** hay chuyển sang công cụ taint/bytecode cho trường hợp cần phân tích sâu hơn.

## 31. Những nhầm lẫn phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “javac build thành công nên không có bug.” | javac kiểm tra tính hợp lệ ngôn ngữ; vẫn có thể có lỗi logic. |
| “Error Prone thay thế javac.” | Error Prone tích hợp vào compile pipeline của javac. |
| “Error Prone chỉ là annotation processor.” | Nó là javac plugin, không đơn thuần là processor JSR 269. |
| “Chỉ cần thêm dependency Error Prone là đã chạy checkers.” | Cần compiler integration, plugin activation và source tasks đúng. |
| “Plugin javac nào cũng chạy trên mọi compiler Java.” | Phải xét javac, JDK và tương thích module APIs. |
| “Error Prone chắc chắn phát hiện mọi SQL injection.” | Không mặc định có toàn bộ phân tích taint toàn chương trình. |
| “Có Error Prone nghĩa là NullAway đã chạy.” | NullAway là tích hợp/checker riêng cần cấu hình phù hợp. |
| “Cùng rule ID ở mọi version luôn báo giống nhau.” | Matcher, severity và fix có thể thay đổi. |
| “Warning ở mức ERROR nghĩa là bug chắc chắn xảy ra.” | Mức chặn compile khác mức chắc chắn của đường runtime. |
| “Tắt rule giúp chất lượng code tốt hơn.” | Nó chỉ làm mất loại chẩn đoán đó. |
| “Test/generated không cần compile-time analysis.” | Còn rủi ro correctness, resource, secret và runtime. |
| “`@SuppressWarnings` sửa được bug.” | Suppression thay đổi cách báo, không thay đổi hành vi. |
| “Không có finding đồng nghĩa Error Prone chạy hoàn chỉnh.” | Cần kiểm tra task, rule enablement, classpath và coverage. |
| “Suggested fix tự động là luôn an toàn.” | Cần review diff, compile và test. |
| “SpotBugs và Error Prone phân tích cùng một artifact.” | Error Prone thường ở source+javac, SpotBugs thường đọc bytecode. |

## 32. Bài tập tự kiểm tra kèm đáp án

### Bài 1. `javac` có từ chối lời gọi không?

~~~java
List<String> ids = List.of("1", "2");
boolean found = ids.contains(1);
~~~

**Hỏi:** Vì sao có thể compile mà vẫn đáng nghi?

**Đáp án:** `contains` nhận `Object`, nên `Integer` là đối số hợp lệ về mặt kiểu Java. Nhưng collection được khai báo chứa `String`, việc so `Integer` có thể là nhầm mô hình dữ liệu. Checker về loại collection không tương thích có thể báo.

### Bài 2. Đã ném ngoại lệ chưa?

~~~java
if (!valid) {
    new IllegalArgumentException("invalid");
}
doWork();
~~~

**Hỏi:** Khi `valid == false`, `doWork()` có được gọi không?

**Đáp án:** Có, nếu không có lỗi nào khác. Câu `new` tạo object exception nhưng không `throw`. Sửa bằng `throw new IllegalArgumentException(...)` nếu ý định là dừng.

### Bài 3. String equality

~~~java
return role == "ADMIN";
~~~

**Hỏi:** Đây là so nội dung hay reference?

**Đáp án:** So reference. Nếu muốn kiểm tra nội dung và `role` có thể null, có thể viết `"ADMIN".equals(role)`.

### Bài 4. Sự khác biệt giữa Java error và Error Prone error

**Hỏi:** `int x = "hello";` và `List<String>.contains(Integer)` là cùng loại lỗi không?

**Đáp án:** Không. Ví dụ đầu vi phạm quy tắc kiểu của Java và bị javac từ chối. Ví dụ sau có thể hợp lệ với Java nhưng đáng ngờ về ý định, được bug checker kiểm tra.

### Bài 5. Chỉ thêm dependency

**Hỏi:** Thêm `error_prone_core` vào dependency có đủ bảo đảm javac chạy Error Prone không?

**Đáp án:** Không. Cần tích hợp compiler/plugin path, kích hoạt plugin và kiểm tra compile task thực tế. Dùng smoke test một bug checker đã bật.

### Bài 6. Maven và annotation processors

**Hỏi:** Vì một mẫu Maven để JAR Error Prone trong `annotationProcessorPaths`, có thể kết luận Error Prone là processor JSR 269 không?

**Đáp án:** Không. Đó có thể là cách bố trí JAR trên đường nạp của compiler; Error Prone hoạt động như javac plugin.

### Bài 7. Build thất bại vì module access

**Hỏi:** Có nên thêm `@SuppressWarnings` vào source để sửa lỗi `IllegalAccessError` khi nạp javac plugin không?

**Đáp án:** Không. Đây là lỗi tích hợp JDK/plugin/module access. Cần đối chiếu cặp version được hỗ trợ và thiết lập compiler, không suppress bug checker.

### Bài 8. OFF so với WARN

**Hỏi:** Đặt một checker thành `OFF` có tương đương giữ checker rồi hạ severity thành `WARN` không?

**Đáp án:** Không. `OFF` làm checker không tạo chẩn đoán theo cơ chế cấu hình; `WARN` giữ chẩn đoán ở mức cảnh báo. Đây là khác biệt về coverage.

### Bài 9. Test fixture cố ý dùng sai API

**Hỏi:** Nếu test của chính analyzer cố tình gọi `contains(123)` trên `List<String>`, finding có là false positive không?

**Đáp án:** Không nhất thiết. Đây có thể là **true positive expected** để kiểm tra rule. Cần dùng expected diagnostics hoặc ngoại lệ phù hợp thay vì nói bộ phân tích phát hiện sai.

### Bài 10. Generated source chạy production

**Hỏi:** Nếu generated Java source bị exclude khỏi Error Prone nhưng class được đóng gói vào production JAR, có thể khẳng định code runtime đã được kiểm tra cùng các rule Error Prone không?

**Đáp án:** Không. Phải xác nhận compile task có phân tích source generated hay không, và có công cụ khác phân tích bytecode/artifact runtime hay không.

### Bài 11. NullAway

**Hỏi:** Bật Error Prone mặc định có chứng minh `@Nullable String` không bị dereference sai không?

**Đáp án:** Không. Cần một checker nullness phù hợp, cấu hình/annotation semantics rõ và phạm vi bao phủ. NullAway là lựa chọn tích hợp riêng, không phải giả định mặc định.

### Bài 12. So sánh hai công cụ

**Hỏi:** Error Prone và SpotBugs khác nhau chủ yếu ở điểm vào nào?

**Đáp án:** Error Prone được tích hợp khi javac biên dịch Java source và tận dụng AST/symbol/type. SpotBugs thường phân tích `.class` bytecode sau biên dịch.

### Bài 13. Severity và certainty

**Hỏi:** Một checker đang ở mức `ERROR` có chứng minh code luôn crash ở runtime không?

**Đáp án:** Không. `ERROR` là mức chẩn đoán làm compile có thể fail theo policy. Khả năng bug thực xảy ra cần xác minh contract và đường chạy.

### Bài 14. Tại sao smoke test cần biến thể đã sửa?

**Hỏi:** Vì sao sau khi xác nhận finding xuất hiện nên sửa mẫu và compile lại?

**Đáp án:** Để chứng minh rule đang phản hồi với chính mẫu vi phạm, giảm khả năng hiểu nhầm lỗi khác trong build là chẩn đoán mong muốn.

### Bài 15. False negative do task

**Hỏi:** `compileJava` chạy Error Prone, nhưng mã lỗi chỉ nằm trong source set test và `compileTestJava` không chạy checkers. Nguyên nhân chính của việc thiếu finding?

**Đáp án:** **Scope/task configuration**. Code test chưa được phân tích bởi tác vụ có Error Prone; tăng độ nhạy của main checker không giúp.

### Bài 16. Cấu hình rule cho monorepo legacy

**Hỏi:** Có nên đặt mọi checker thành ERROR ngay nếu hiện có hàng nghìn findings chưa triage?

**Đáp án:** Không phải lúc nào cũng hợp lý. Cần baseline, ưu tiên checkers có tín hiệu cao, triage false positive, chuyển từng nhóm thành gate chặn regression và giữ ngoại lệ hẹp.

### Bài 17. Checker riêng có đủ cho taint không?

**Hỏi:** Một custom checker match method `AuditLog.writeRaw` có tự chứng minh tham số của mọi lời gọi là dữ liệu không tin cậy không?

**Đáp án:** Không. Nó có thể kiểm tra lời gọi API theo symbol, nhưng chứng minh nguồn taint qua nhiều helper đòi hỏi model/data flow bổ sung.

### Bài 18. `0 warnings` nhưng không biết compiler

**Hỏi:** CI chỉ hiển thị `BUILD SUCCESS`, không có log rule, JDK hoặc JavaCompile task. Có thể khẳng định Error Prone chạy đúng không?

**Đáp án:** Không. Cần kiểm tra compiler integration, source tasks, rule profile và một smoke test có finding kỳ vọng.

## 33. Quy trình nhớ nhanh khi dùng Error Prone

~~~text
1. Xác định JDK và build tool đang dùng javac.
2. Chọn bản Error Prone / integration plugin tương thích.
3. Kết nối plugin với đúng JavaCompile/compiler goal.
4. Chọn checkers và severity theo rủi ro.
5. Dùng một code mẫu để kiểm tra checker thật sự hoạt động.
6. Đọc rule ID, message, source location và ý định API.
7. Sửa code; nếu cần suppression thì giới hạn và ghi lý do.
8. Xác minh coverage main/test/generated và các module.
9. Chạy lại compile, tests và các công cụ bổ trợ cần thiết.
10. Đưa vào CI với baseline, gate và log lỗi tích hợp minh bạch.
~~~

Khi không phát hiện lỗi, phải hỏi: **“Đây là loại bug mà checkers đang bật có khả năng phát hiện, và file này thực sự có được biên dịch bằng Error Prone không?”**. Khi phát finding, phải hỏi: **“Checker đang bắt một bug pattern gì và cách sửa có đúng ý định chương trình không?”**.

## 34. Ghi nhớ

**Error Prone bổ sung các phép kiểm tra bug pattern vào quá trình biên dịch bằng javac**, sử dụng thông tin cú pháp, symbol và kiểu mà compiler đã tính toán. Nó có thể tìm ra những cách viết **Java hợp lệ về mặt ngôn ngữ nhưng đáng nghi về ngữ nghĩa**, như sử dụng collection với đối số sai loại, tạo ngoại lệ mà không ném, hoặc so chuỗi bằng reference khi ý định là so nội dung.

Giá trị thực tế của Error Prone đến từ việc **đặt chẩn đoán ngay trong vòng phản hồi compile** và có thể biến một số loại lỗi thành **điều kiện chặn build**. Nhưng để làm được điều đó phải cấu hình javac plugin, classpath, JDK/toolchain, Gradle/Maven task, source set và checkers đúng cách. Một build thành công hoặc `0 warnings` không tự chứng minh mọi rule đã chạy hay mọi lỗi Java đã được phát hiện.

Khi đọc cảnh báo Error Prone trong IDE, build hoặc CI, hãy phân biệt **lỗi của javac, bug checker finding và lỗi tích hợp công cụ**; xác minh rule, message, location, severity cùng contract API. Kết hợp Error Prone với test, phân tích bytecode, nullness và SAST/taint chuyên dụng theo rủi ro giúp nâng chất lượng mã Java mà không nhầm lẫn giữa **phát hiện mẫu lỗi trong biên dịch** và **chứng minh toàn bộ chương trình an toàn**.
