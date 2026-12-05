# ClassDefinition và redefineClasses khi được hỗ trợ

## 1. Thay thế bytecode của một class đã nạp

Khi JVM đã nạp và định nghĩa một class, việc biên dịch lại file class trên đĩa không tự thay đổi định nghĩa đang chạy trong bộ nhớ. Java Instrumentation cung cấp cơ chế **class redefinition** để agent yêu cầu JVM thay thế định nghĩa của class đã nạp bằng bytecode mới.

Hai API trung tâm:

- **ClassDefinition** gắn một đối tượng Class đang tồn tại với mảng byte của file class mới.
- **Instrumentation.redefineClasses(...)** yêu cầu JVM cài đặt định nghĩa mới cho một hoặc nhiều class.

Đây là API chuẩn từ Java 5 và vẫn tồn tại trong JDK hiện đại. Khả năng redefinition là tùy chọn: agent phải khai báo capability trong manifest và JVM phải hỗ trợ. Ứng dụng cần kiểm tra khả năng trước khi thực hiện.

Class redefinition hữu ích cho công cụ debug, hot-fix có kiểm soát, instrumentation và công cụ phát triển. Nó không thay thế quy trình triển khai ứng dụng thông thường: việc thay bytecode có giới hạn về cấu trúc class, không di chuyển trạng thái object và không làm các lời gọi đang chạy chuyển sang bytecode mới giữa chừng.

Sau bài học, bạn có thể:

- Giải thích vai trò của ClassDefinition và Instrumentation.
- Khai báo Can-Redefine-Classes trong manifest agent.
- Kiểm tra capability của JVM trước khi gọi redefinition.
- Chuẩn bị bytecode mới đúng với class đã nạp.
- Thực hiện redefinition cho một class hoặc một nhóm class liên quan.
- Hiểu giới hạn thay đổi cấu trúc, trạng thái object và stack frame đang hoạt động.
- Phân biệt redefinition với class loading và retransformation.

## 2. Vị trí của ClassDefinition trong Java Instrumentation

Agent nhận đối tượng Instrumentation khi JVM khởi chạy agent bằng premain. Từ đối tượng này, agent có thể đăng ký transformer, truy vấn các class đã nạp và yêu cầu redefinition nếu capability được bật.

ClassDefinition là một parameter object đơn giản. Nó không tự đọc file, biên dịch source hay sửa class. Agent phải cung cấp:

1. Đúng đối tượng Class đang được JVM quản lý.
2. Bytecode mới hợp lệ cho chính class đó.

```text
Agent JAR
   |
   | Premain-Class
   | Can-Redefine-Classes: true
   v
JVM gọi premain(String, Instrumentation)
   |
   v
Instrumentation
   |
   +--> isRedefineClassesSupported()
   |
   +--> ClassDefinition(targetClass, newClassBytes)
                 |
                 v
       redefineClasses(definition)
                 |
                 v
       JVM kiểm tra và cài class definition mới
```

Redefinition không tạo một class mới có danh tính khác. JVM thay định nghĩa của class đã chỉ định; các object hiện có vẫn là instance của cùng class đó.

## 3. ClassDefinition chứa những gì?

Constructor chuẩn:

```java
ClassDefinition definition =
        new ClassDefinition(targetClass, replacementClassBytes);
```

Hai thành phần:

| Thành phần | Ý nghĩa |
| --- | --- |
| targetClass | Đối tượng Class đang được nạp và cần thay định nghĩa |
| replacementClassBytes | Byte array chứa class file mới |

Các accessor:

- getDefinitionClass() trả về class đích.
- getDefinitionClassFile() trả về mảng byte class file đã cung cấp.

Constructor không sao chép mảng byte. ClassDefinition giữ tham chiếu tới mảng do caller truyền vào. Vì vậy, agent không nên sửa mảng byte đó trong khi hoặc sau khi dùng nó làm nguồn cho một lần redefinition. Nếu dữ liệu được tái sử dụng hoặc chia sẻ, hãy tạo bản sao riêng.

ClassDefinition có từ Java 5. Nó chỉ đóng gói cặp class/bytecode; việc kiểm tra định dạng, tương thích cấu trúc và cài đặt do JVM thực hiện khi redefineClasses được gọi.

## 4. Điều kiện để JVM cho phép redefinition

Không phải mọi JVM đều hỗ trợ redefinition. Khả năng này phụ thuộc hai điều kiện:

1. Agent JAR khai báo Can-Redefine-Classes: true trong manifest chính.
2. JVM/provider đang chạy hỗ trợ capability đó.

Agent kiểm tra bằng:

```java
if (!instrumentation.isRedefineClassesSupported()) {
    throw new UnsupportedOperationException(
            "This JVM does not support class redefinition");
}
```

Nếu manifest không khai báo capability, mặc định được xem là false. Chỉ gọi redefineClasses sau khi kiểm tra hỗ trợ; nếu không, JVM có thể ném UnsupportedOperationException.

isRedefineClassesSupported() có từ Java 5. Đây là kiểm tra capability chung của JVM. Trên JDK mới hơn, isModifiableClass(Class<?>) còn cho biết một class cụ thể có thể sửa hay không; API đó được bổ sung từ Java 6 và không có trong Java 5.

Không suy ra khả năng redefinition chỉ từ việc code biên dịch thành công. Một API tồn tại trong JDK không có nghĩa mọi runtime hoặc mọi agent manifest đều bật capability tương ứng.

## 5. Manifest của agent

Agent chạy từ đầu JVM cần khai báo Premain-Class. Để yêu cầu redefinition, manifest bổ sung Can-Redefine-Classes:

```text
Manifest-Version: 1.0
Premain-Class: com.example.agent.RedefinitionAgent
Can-Redefine-Classes: true
```

Ý nghĩa:

- Premain-Class chỉ ra class có phương thức premain.
- Can-Redefine-Classes: true yêu cầu JVM cấp capability redefinition cho agent nếu JVM hỗ trợ.

Tên class là binary name, không có đuôi .class. Manifest phải nằm trong phần main attributes của file META-INF/MANIFEST.MF.

Ví dụ trên dùng startup agent qua -javaagent. Cơ chế attach agent sau khi JVM đã chạy là một khả năng khác, phụ thuộc implementation và phiên bản Java; không cần thiết để hiểu API redefinition nền tảng của Java 5.

## 6. Nhận Instrumentation trong premain

Agent nhận Instrumentation qua chữ ký premain(String, Instrumentation):

```java
package com.example.agent;

import java.lang.instrument.Instrumentation;

public final class RedefinitionAgent {
    private static volatile Instrumentation instrumentation;

    public static void premain(
            String agentArgs,
            Instrumentation inst) {
        instrumentation = inst;
    }

    public static Instrumentation getInstrumentation() {
        return instrumentation;
    }
}
```

JVM gọi premain trước khi gọi main của ứng dụng khi agent được nạp bằng -javaagent. Agent nên giữ reference tới Instrumentation nếu cần dùng sau giai đoạn khởi động.

Field được khai báo volatile để các thread đọc được reference đã được agent công bố. Trong hệ thống lớn, nên cung cấp API nội bộ có kiểm soát thay vì cho mọi thành phần truy cập trực tiếp đối tượng instrumentation.

Nếu agent không khởi tạo được hoặc premain ném exception không được xử lý, JVM có thể dừng khởi chạy ứng dụng. Vì vậy, chỉ thực hiện các kiểm tra cần thiết ở startup; các thao tác thay bytecode nên được điều phối qua luồng quản trị có xác thực và logging.

## 7. Bytecode mới phải thuộc đúng class

Bytecode đưa vào ClassDefinition phải mô tả cùng class mà targetClass đại diện:

- Binary name trong file class phải khớp với tên class đích.
- Class file version phải được JVM hiện tại hỗ trợ.
- Class phải tương thích với các giới hạn redefinition.
- Các tham chiếu kiểu và phương thức phải liên kết được trong môi trường class loader của ứng dụng.

Class identity trong JVM gồm binary name và defining class loader. Hai class có cùng tên nhưng được hai class loader khác nhau định nghĩa là hai class khác nhau. Do đó, không thể lấy bytecode của một class cùng tên từ loader khác rồi mặc định dùng được cho class đích.

Đối với class lồng nhau hoặc các class có phụ thuộc chặt, cần kiểm tra toàn bộ thay đổi liên quan. Nếu nhiều class phải được cập nhật đồng bộ, có thể truyền nhiều ClassDefinition trong cùng một lời gọi redefineClasses, miễn tất cả đều đáp ứng điều kiện của JVM.

## 8. Ví dụ đọc bytecode thay thế từ agent JAR

Một cách triển khai có thể đóng gói class file thay thế dưới một resource path riêng trong agent JAR. Đường dẫn resource khác với binary name bên trong class file; bytecode vẫn phải khai báo đúng tên class đích.

Ví dụ helper đọc toàn bộ resource trên Java 5:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

private static byte[] readAll(InputStream input)
        throws IOException {
    ByteArrayOutputStream output =
            new ByteArrayOutputStream();
    byte[] buffer = new byte[4096];
    int count;

    try {
        while ((count = input.read(buffer)) != -1) {
            output.write(buffer, 0, count);
        }
        return output.toByteArray();
    } finally {
        input.close();
    }
}
```

Giả sử agent JAR chứa resource:

```text
replacements/com/example/service/PricePolicy.class
```

Resource này được tạo từ phiên bản mới của class com.example.service.PricePolicy. Không đặt class thay thế vào package/path gốc nếu việc đó khiến class loader nạp nhầm nó như một class độc lập trước khi agent thực hiện redefinition.

Việc đọc resource cần kiểm tra stream không phải null. Agent cũng nên xác minh nguồn artifact, phiên bản build và checksum trước khi dùng bytecode trong production.

Đặt helper readAll trong class agent (ví dụ RedefinitionAgent). Đoạn code ở trên là method của class đó, không phải một khai báo method độc lập ở cấp package.

## 9. Thực hiện redefineClasses cho một class

Ví dụ dưới đây giả định:

- PricePolicy.class đã được ứng dụng nạp.
- Resource thay thế được đóng gói trong agent JAR.
- JVM đã cấp capability redefinition cho agent.

```java
import java.io.InputStream;
import java.lang.instrument.ClassDefinition;
import java.lang.instrument.Instrumentation;

public static void redefinePricePolicy(
        Instrumentation instrumentation)
        throws Exception {

    if (instrumentation == null) {
        throw new IllegalStateException(
                "Instrumentation is not available");
    }

    if (!instrumentation.isRedefineClassesSupported()) {
        throw new UnsupportedOperationException(
                "Class redefinition is not supported");
    }

    Class<?> target =
            com.example.service.PricePolicy.class;

    InputStream stream = RedefinitionAgent.class
            .getResourceAsStream(
                    "/replacements/com/example/service/PricePolicy.class");

    if (stream == null) {
        throw new IllegalStateException(
                "Replacement class resource is missing");
    }

    byte[] replacementBytes = readAll(stream);
    ClassDefinition definition =
            new ClassDefinition(target, replacementBytes);

    instrumentation.redefineClasses(definition);
}
```

Đoạn code minh họa thứ tự kiểm tra và gọi API. Trong triển khai thật, nên xử lý riêng ClassNotFoundException, UnmodifiableClassException, lỗi định dạng class và các lỗi liên kết; đồng thời ghi lại class đích, artifact version và kết quả thao tác.

Không gọi redefinition đồng thời từ nhiều luồng quản trị mà không có cơ chế điều phối. Hai yêu cầu thay bytecode cạnh tranh có thể tạo ra thứ tự triển khai khó dự đoán.

## 10. Thay đổi nào được phép?

Class redefinition tiêu chuẩn được thiết kế chủ yếu để thay đổi phần triển khai method. Các thay đổi cấu trúc sau không được hỗ trợ:

- Thêm, xóa hoặc đổi tên field.
- Thêm, xóa hoặc đổi tên method.
- Thay đổi signature của method.
- Thay đổi quan hệ kế thừa của class.

Các thay đổi về method body, constant pool và một số class-file attributes có thể được chấp nhận nếu thỏa quy tắc JVM TI và không vi phạm giới hạn cụ thể của runtime.

Ví dụ hợp lệ về mặt ý tưởng:

```java
// Bản cũ
public int calculate(int amount) {
    return amount * 2;
}

// Bản mới: giữ nguyên tên và signature
public int calculate(int amount) {
    return amount * 3;
}
```

Ví dụ không phù hợp với redefinition tiêu chuẩn:

```java
// Thêm field mới
private int discountRate;

// Thêm method mới
public void resetDiscount() {
    discountRate = 0;
}
```

Đây là giới hạn quan trọng: redefinition không phải cơ chế nâng cấp schema object. Nếu cần thêm trạng thái, thay đổi constructor, đổi hierarchy hoặc thay hợp đồng public, hãy triển khai phiên bản ứng dụng mới theo quy trình deployment phù hợp.

## 11. Điều gì xảy ra với object đang tồn tại?

Sau khi class được redefine:

- Các instance đã tạo vẫn là instance của cùng class.
- Trạng thái field hiện tại của object được giữ nguyên.
- JVM không chạy lại static initializer hoặc instance initializer chỉ vì redefinition.
- Giá trị static field hiện tại được giữ lại.
- Method invocation mới dùng implementation mới sau khi redefinition hoàn tất.

Vì không thể thêm field mới, agent không thể dùng redefinition để bổ sung một vùng trạng thái mới vào từng object đang tồn tại. Các thay đổi method phải làm việc với cấu trúc field và trạng thái mà object hiện có.

Đây cũng là lý do cần kiểm thử tương thích dữ liệu đang sống. Một method body mới có thể chạy trên object được tạo bởi code cũ, vì vậy phải giữ invariant và ý nghĩa trạng thái tương thích.

## 12. Stack frame đang hoạt động

Nếu một method đang chạy tại thời điểm redefinition, stack frame hiện có tiếp tục thực thi bytecode cũ. Các lời gọi mới tới method đó sẽ dùng bytecode mới.

Ví dụ:

```text
Thread A: đang ở giữa calculate() theo bytecode cũ
                       |
                       | redefineClasses()
                       v
JVM cài method body mới
                       |
Thread A: frame hiện tại tiếp tục bytecode cũ
Thread B: lời gọi calculate() mới dùng bytecode mới
```

Do đó, trong một khoảng thời gian, cùng một method có thể đang được thực thi bởi frame cũ và được gọi mới theo implementation mới. Không giả định thao tác redefinition làm mọi request đang chạy chuyển ngay sang logic mới.

Nếu thay đổi method có ảnh hưởng đến invariant, giao thức đồng bộ hoặc định dạng dữ liệu dùng chung, cần thiết kế sao cho cả lời gọi đang chạy và lời gọi mới đều an toàn trong giai đoạn chuyển tiếp.

## 13. Nhiều class liên quan trong một lần redefinition

redefineClasses nhận một mảng ClassDefinition[]. API cho phép thay một tập class trong cùng thao tác, hữu ích khi class A và class B cần được cập nhật đồng bộ để liên kết với nhau. Dạng mảng dưới đây tương thích trực tiếp với chữ ký API Java 5; nó cũng dùng được với chữ ký varargs trong JDK hiện đại.

Ví dụ:

```java
ClassDefinition first =
        new ClassDefinition(
                OrderPolicy.class,
                orderPolicyBytes);

ClassDefinition second =
        new ClassDefinition(
                TaxPolicy.class,
                taxPolicyBytes);

instrumentation.redefineClasses(
        new ClassDefinition[] { first, second });
```

Nếu thao tác ném exception, JVM không cài một phần tập class rồi để phần còn lại ở trạng thái mới. Theo hợp đồng API, không class nào trong lần gọi đó được redefine khi thao tác thất bại.

Dù vậy, không nên coi đây là giao dịch nghiệp vụ toàn hệ thống. Nó không rollback side effect bên ngoài, không di chuyển dữ liệu, không đồng bộ các request đang chạy và không đảm bảo ứng dụng không quan sát trạng thái chuyển tiếp giữa các method invocation. Hãy giới hạn tập class, kiểm tra bytecode trước và điều phối thao tác vào thời điểm phù hợp.

## 14. Phân biệt redefinition, retransformation và class loading

Ba cơ chế có mục tiêu khác nhau:

| Cơ chế | Dữ liệu đầu vào | Mục đích |
| --- | --- | --- |
| Class loading | Bytecode khi class chưa được định nghĩa trong loader | JVM tạo class definition lần đầu |
| Redefinition | ClassDefinition chứa class đã nạp và bytecode mới | Thay định nghĩa class bằng bộ bytecode do agent cung cấp |
| Retransformation | Danh sách class đã nạp; JVM chạy lại pipeline transformer | Áp dụng lại các transformer theo quy tắc retransformation |

Redefinition phù hợp khi agent đã có class file mới và muốn chỉ định trực tiếp class đích cùng bytecode đó.

Retransformation được bổ sung từ Java 6. Nó dùng retransformClasses() và capability Can-Retransform-Classes; không có trong Java 5. Với nhu cầu biến đổi bytecode theo transformer pipeline trên JDK hiện đại, cần chọn retransformation khi đó là semantics mong muốn thay vì dùng redefinition như một cách thay thế chung.

## 15. Vai trò của ClassFileTransformer khi redefine

ClassFileTransformer có thể được đăng ký để biến đổi class bytes. Trong luồng redefinition, các transformer đã đăng ký được JVM gọi trước khi áp dụng thao tác redefine theo hợp đồng instrumentation.

Điều đó có nghĩa bytecode cuối cùng được kiểm tra/cài đặt có thể đã đi qua transformer của agent khác. Khi nhiều agent cùng tồn tại:

- Phải dự đoán được thứ tự và ảnh hưởng của transformer.
- Không giả định bytecode nạp vào là bytecode cuối cùng được cài.
- Tránh hai agent cùng thay đổi một class theo cách không tương thích.
- Ghi nhận transformer và phiên bản agent trong chẩn đoán.

Đăng ký transformer không đồng nghĩa với redefinition. Transformer xử lý class bytes trong pipeline; ClassDefinition là cách agent chỉ định class và bộ bytecode mới cho API redefinition.

## 16. Lỗi thường gặp và cách xử lý

| Lỗi | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| UnsupportedOperationException | Manifest không yêu cầu capability hoặc JVM không hỗ trợ | Kiểm tra Can-Redefine-Classes và isRedefineClassesSupported() |
| UnmodifiableClassException | Class đích không thể redefine | Xem giới hạn JVM/class; trên JDK mới kiểm tra isModifiableClass() |
| ClassNotFoundException | API Java 5 khai báo exception này khi class đích không tìm thấy | Kiểm tra Class object và loader; tài liệu JDK hiện đại giữ khai báo vì tương thích |
| ClassFormatError | Bytecode sai định dạng | Kiểm tra compiler, class file và bytecode verifier |
| NoClassDefFoundError | Binary name trong bytecode không khớp class đích | Kiểm tra package và tên class |
| UnsupportedClassVersionError | Bytecode được biên dịch cho JDK mới hơn runtime | Biên dịch target phù hợp với JVM đang chạy |
| ClassCircularityError | Định nghĩa mới tạo ra chu trình liên kết class | Kiểm tra quan hệ phụ thuộc và class references |
| LinkageError | Tham chiếu method/type không thể liên kết | Kiểm tra class loader, dependency và signature |
| Không đổi được field/method | Đang cố thay đổi schema class | Chỉ thay đổi method body và phần class-file được phép |
| Request đang chạy vẫn thấy hành vi cũ | Stack frame đã hoạt động trước redefinition | Chờ lời gọi cũ kết thúc; đánh giá giai đoạn chuyển tiếp |
| Static state không reset | Redefinition không chạy lại initializer | Thiết kế migration state riêng nếu cần |
| Class cùng tên vẫn không redefine đúng | Class được định nghĩa bởi class loader khác | Dùng đúng Class object đích |
| Agent không nhận được capability | Thiếu manifest attribute hoặc runtime không hỗ trợ | Kiểm tra manifest đã đóng gói và runtime |
| Lần gọi nhiều class thất bại | Một definition không hợp lệ hoặc class không thể sửa | Xác thực toàn bộ tập trước khi gọi; xử lý lỗi như một thao tác thất bại |

## 17. Quy trình triển khai có kiểm soát

Một quy trình thực tế nên có các bước:

1. Xác định class đích và class loader đang sở hữu nó.
2. Biên dịch phiên bản thay thế từ đúng source revision.
3. Kiểm tra binary name, class file version và dependency.
4. Xác minh bytecode không thay đổi schema ngoài giới hạn.
5. Đóng gói bytecode vào artifact có version và checksum.
6. Xác minh artifact đến từ pipeline tin cậy.
7. Kiểm tra capability redefinition của agent/JVM.
8. Thực hiện thao tác trong cửa sổ vận hành có kiểm soát.
9. Theo dõi exception, log, health metrics và lỗi ứng dụng sau thay đổi.
10. Có kế hoạch phục hồi bằng bytecode phiên bản trước hoặc redeploy instance.

Không tải bytecode tùy ý từ endpoint không tin cậy rồi đưa thẳng vào redefineClasses. Agent có thể thay đổi hành vi của code đang chạy; nguồn bytecode phải được xác thực và phân quyền như một artifact triển khai có đặc quyền.

## 18. Kiểm thử redefinition

Kiểm thử nên chạy trên đúng JDK/provider và cấu hình agent dự kiến triển khai:

- Manifest có Can-Redefine-Classes: true.
- isRedefineClassesSupported() trả về true trên runtime kiểm thử.
- Class đích đã được load trước thao tác.
- Bytecode thay thế có cùng binary name và class loader context phù hợp.
- Method body thay đổi nhưng schema class giữ nguyên.
- Lời gọi mới dùng implementation mới.
- Stack frame đang chạy tiếp tục theo bytecode cũ.
- Static field và instance field giữ trạng thái hiện tại.
- Static initializer không bị chạy lại.
- Bytecode không hợp lệ làm thao tác thất bại.
- Một batch nhiều class không để lại trạng thái redefine một phần khi có lỗi.
- Agent khác có transformer được kiểm thử về tương tác.

Trên JDK 6 trở lên, có thể kiểm tra thêm isModifiableClass() và phân biệt test redefinition với retransformation. Không đưa API chỉ có từ Java 6 vào source cần biên dịch bằng Java 5.

## 19. Khi nào không nên dùng redefinition?

Không dùng redefinition như một cách triển khai thường xuyên nếu thay đổi cần:

- Thêm field hoặc method.
- Thay đổi public API, hierarchy hoặc constructor.
- Chuyển đổi dữ liệu object đang sống.
- Thay đổi cấu hình runtime hoặc resource bên ngoài.
- Đảm bảo tất cả request đang chạy chuyển đồng thời sang logic mới.
- Rollback nghiệp vụ và side effect ngoài JVM.

Trong các tình huống đó, rolling deployment, restart có kiểm soát hoặc cơ chế versioning ở tầng ứng dụng thường dễ dự đoán và kiểm thử hơn. Redefinition phù hợp với thay đổi bytecode hẹp, có kiểm soát, trên các class mà JVM cho phép sửa.

## 20. Nguyên tắc áp dụng trong Java hiện đại

- Dùng ClassDefinition và Instrumentation.redefineClasses() khi cần thay định nghĩa của class đã nạp bằng bytecode được chuẩn bị trước.
- Khai báo Can-Redefine-Classes: true và kiểm tra isRedefineClassesSupported() trước khi gọi.
- Dùng đúng đối tượng Class và bytecode có binary name tương ứng.
- Chỉ thay đổi method body và các phần class-file được JVM cho phép; không thay đổi schema class.
- Ghi nhớ object và static state đang tồn tại được giữ nguyên; initializer không chạy lại.
- Ghi nhớ stack frame đang hoạt động tiếp tục bytecode cũ, còn lời gọi mới dùng bytecode mới.
- Với nhiều class liên quan, truyền toàn bộ ClassDefinition trong cùng một lần gọi và kiểm tra cả tập trước thao tác.
- Phân biệt redefinition với retransformation; retransformation là API Java 6+.
- Kiểm thử trên đúng JVM/provider và có kế hoạch phục hồi.
- Chỉ dùng bytecode từ artifact tin cậy; ghi log và kiểm soát quyền thao tác agent.
- Dùng deployment thông thường khi cần thay đổi cấu trúc hoặc trạng thái ứng dụng.

## Tài liệu tham khảo

- [Java SE 25 API – ClassDefinition](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassDefinition.html) — class đích và class file bytes.
- [Java SE 25 API – Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html) — capability và redefineClasses.
- [Java SE 25 API – java.lang.instrument package](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html) — manifest agent, premain và instrumentation lifecycle.
- [Java SE 8 API – Instrumentation](https://docs.oracle.com/javase/8/docs/api/java/lang/instrument/Instrumentation.html) — giới hạn thay đổi class khi redefinition.
- [Java 5 API – Instrumentation](https://programming.im.ncnu.edu.tw/docs/api/java/lang/instrument/Instrumentation.html) — API baseline của Java 5.
- [JVM Tool Interface – RedefineClasses](https://docs.oracle.com/en/java/javase/25/docs/specs/jvmti.html) — quy tắc JVM-level về class redefinition.
