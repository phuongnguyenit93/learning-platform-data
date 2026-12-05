# Cấu trúc agent JAR và thuộc tính Premain-Class

## 1. Java agent khởi động cùng JVM

Java agent là thành phần được JVM nạp để quan sát hoặc tác động có kiểm soát đến quá trình chạy của ứng dụng. Từ Java 5, package java.lang.instrument cung cấp API chuẩn cho startup agent và khả năng làm việc với bytecode của class.

Startup agent được khai báo trong manifest của JAR bằng thuộc tính **Premain-Class**. Khi khởi chạy JVM với tùy chọn **-javaagent**, JVM tìm class này, nạp class và gọi phương thức **premain** trước khi gọi **main** của ứng dụng.

Một agent JAR tối thiểu gồm:

- Class agent có phương thức premain đúng chữ ký.
- Manifest có Premain-Class trỏ đến tên đầy đủ của class agent.
- Các class và dependency mà agent cần trong runtime.

Agent JAR có thể là một JAR thông thường về cấu trúc đóng gói, nhưng vai trò startup agent đến từ manifest và tùy chọn -javaagent, không phải từ tên file hoặc việc JAR có chứa main.

## 2. Cấu trúc thư mục của một agent đơn giản

Ví dụ dự án:

~~~text
startup-agent/
├── src/
│   └── com/
│       └── example/
│           └── agent/
│               └── StartupAgent.java
├── build/
│   ├── classes/
│   └── MANIFEST.MF
└── startup-agent.jar
~~~

Sau khi biên dịch, class agent phải nằm đúng package path bên trong JAR:

~~~text
com/example/agent/StartupAgent.class
META-INF/MANIFEST.MF
~~~

Tên class trong manifest dùng dạng fully qualified class name, ví dụ **com.example.agent.StartupAgent**. Không ghi đường dẫn file .class, không ghi dấu / thay cho dấu chấm và không thêm phần mở rộng .class.

## 3. Viết class có phương thức premain

JVM hỗ trợ hai chữ ký startup entry point:

~~~java
public static void premain(
        String agentArgs,
        java.lang.instrument.Instrumentation instrumentation)

public static void premain(String agentArgs)
~~~

Phương thức hai tham số được ưu tiên nếu agent cung cấp cả hai. Nếu không tìm thấy phương thức hai tham số, JVM tìm phương thức một tham số. Phương thức phải là public static void và nằm trong class được chỉ định bởi Premain-Class.

Ví dụ tối thiểu:

~~~java
package com.example.agent;

import java.lang.instrument.Instrumentation;

public final class StartupAgent {

    private StartupAgent() {
    }

    public static void premain(
            String agentArgs,
            Instrumentation instrumentation) {

        String options = agentArgs == null ? "" : agentArgs;

        System.out.println("[startup-agent] premain invoked");
        System.out.println("[startup-agent] options=" + options);
        System.out.println(
                "[startup-agent] redefine supported="
                + instrumentation.isRedefineClassesSupported());
    }
}
~~~

agentArgs chứa chuỗi tùy chọn được truyền sau dấu = trong -javaagent. Agent tự định nghĩa cú pháp và cách phân tích chuỗi đó; JVM không tự chuyển nó thành map key/value. Nếu không truyền tùy chọn, code nên xử lý trường hợp null hoặc chuỗi rỗng.

Instrumentation là đối tượng JVM cung cấp cho agent. Nó cho biết các khả năng instrumentation được runtime hỗ trợ và cho phép đăng ký transformer hoặc thực hiện một số thao tác với class theo giới hạn API.

## 4. Phương thức một tham số và hai tham số

Nếu agent không cần Instrumentation, có thể khai báo entry point một tham số:

~~~java
public static void premain(String agentArgs) {
    System.out.println("Agent options: " + agentArgs);
}
~~~

Nếu có cả hai overload:

~~~java
public static void premain(String agentArgs) {
    System.out.println("One-argument entry point");
}

public static void premain(
        String agentArgs, Instrumentation instrumentation) {
    System.out.println("Instrumentation entry point");
}
~~~

JVM chọn overload có Instrumentation. Không dựa vào thứ tự khai báo phương thức trong source. Nên chọn một chữ ký phù hợp với nhu cầu để tránh nhầm lẫn khi bảo trì.

Nếu không có phương thức nào đúng chữ ký hoặc class agent không thể được nạp, startup agent thất bại. Nếu premain ném exception không được xử lý, JVM coi việc khởi tạo agent thất bại và quá trình khởi động ứng dụng bị hủy. Vì vậy, premain nên thực hiện khởi tạo ngắn, kiểm tra cấu hình sớm và báo lỗi rõ ràng.

## 5. Khai báo Premain-Class trong manifest

Tạo file MANIFEST.MF:

~~~text
Manifest-Version: 1.0
Premain-Class: com.example.agent.StartupAgent

~~~

Premain-Class là thuộc tính quan trọng để JVM tìm entry point. Manifest phải có dòng trống kết thúc main section. Tên class phải khớp package và class đã đóng gói trong JAR.

Có thể khai báo thêm các capability mà agent cần:

~~~text
Manifest-Version: 1.0
Premain-Class: com.example.agent.StartupAgent
Can-Redefine-Classes: false
Can-Retransform-Classes: false
Can-Set-Native-Method-Prefix: false

~~~

Ba thuộc tính capability có ý nghĩa:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| Can-Redefine-Classes | Agent cần khả năng redefine class đã được nạp |
| Can-Retransform-Classes | Agent cần khả năng retransform class đã được nạp |
| Can-Set-Native-Method-Prefix | Agent cần khả năng đặt prefix cho native method trong một số tình huống instrumentation |

Nếu bỏ qua, giá trị mặc định là không yêu cầu capability tương ứng. Chỉ đặt true khi agent thực sự dùng tính năng đó. Khả năng thực tế còn phụ thuộc JVM; kiểm tra các phương thức isRedefineClassesSupported(), isRetransformClassesSupported() và isNativeMethodPrefixSupported() trước khi sử dụng.

Các capability này phải được yêu cầu trong manifest lúc JVM nạp startup agent. Không thể tùy tiện nâng quyền instrumentation sau khi premain đã bắt đầu.

Lưu ý mốc phiên bản: redefine và transformer startup thuộc nền tảng instrumentation từ Java 5; retransformation và capability Can-Retransform-Classes được bổ sung từ Java 6. Ví dụ đăng ký transformer một tham số ở phần trước tương thích Java 5. Muốn đăng ký transformer có thể được gọi lại khi retransform, dùng overload addTransformer(transformer, true) trên runtime hỗ trợ và chỉ khi manifest yêu cầu capability tương ứng.

## 6. Phân biệt Premain-Class với Main-Class

Hai thuộc tính phục vụ hai cơ chế khác nhau:

| Thuộc tính | Được dùng bởi | Phương thức đích |
| --- | --- | --- |
| Premain-Class | JVM khi JAR được chỉ định bằng -javaagent | premain(...) |
| Main-Class | Launcher khi JAR được chạy bằng java -jar | public static void main(String[] args) |

Một JAR ứng dụng có thể có Main-Class; một agent JAR có Premain-Class. Một JAR có thể khai báo cả hai nếu thật sự cần hai vai trò, nhưng -javaagent vẫn dùng Premain-Class, còn -jar dùng Main-Class.

Không dùng Main-Class thay cho Premain-Class. Nếu JAR chỉ có Main-Class mà được truyền cho -javaagent, JVM không có entry point startup agent hợp lệ.

## 7. Đóng gói agent JAR

Giả sử source nằm tại src/com/example/agent/StartupAgent.java, biên dịch vào thư mục build:

~~~bash
javac -d build/classes src/com/example/agent/StartupAgent.java
~~~

Đóng gói class cùng manifest:

~~~bash
jar cfm startup-agent.jar build/MANIFEST.MF -C build/classes .
~~~

Trong cú pháp trên:

- c: tạo archive mới.
- f: chỉ định tên file JAR.
- m: lấy manifest từ file được cung cấp.
- -C build/classes .: chuyển vào thư mục class output và thêm nội dung của thư mục đó.

Nếu dùng build tool như Maven hoặc Gradle, cấu hình manifest trong phần đóng gói JAR của build tool để artifact được tạo lặp lại được. Dù dùng cách nào, kết quả vẫn phải có META-INF/MANIFEST.MF với Premain-Class chính xác.

## 8. Kiểm tra nội dung JAR và manifest

Sau khi đóng gói, kiểm tra danh sách entry:

~~~bash
jar tf startup-agent.jar
~~~

Kết quả cần có ít nhất:

~~~text
META-INF/
META-INF/MANIFEST.MF
com/
com/example/
com/example/agent/
com/example/agent/StartupAgent.class
~~~

Có thể trích manifest để kiểm tra:

~~~bash
jar xf startup-agent.jar META-INF/MANIFEST.MF
~~~

Mở META-INF/MANIFEST.MF và xác nhận:

- Có Manifest-Version.
- Có Premain-Class.
- Tên class đúng package và class đã đóng gói.
- Các capability chỉ bật khi agent cần.
- Không có dòng manifest bị nối hoặc bị sai do encoding/format.

Manifest JAR tuân theo quy tắc định dạng riêng: mỗi header có dạng Name: Value, header dài được nối bằng dòng tiếp theo bắt đầu bằng một dấu cách. Luôn để dòng trống kết thúc main section. Dùng công cụ jar để tạo hoặc kiểm tra manifest thay vì tự ghép byte archive.

## 9. Khởi chạy ứng dụng với -javaagent

Khi chạy ứng dụng, đặt tùy chọn -javaagent trước -jar hoặc trước tên main class:

~~~bash
java -javaagent:startup-agent.jar -jar application.jar
~~~

Truyền options cho agent bằng dấu =:

~~~bash
java -javaagent:startup-agent.jar=mode=observe,level=basic -jar application.jar
~~~

Trong ví dụ, toàn bộ chuỗi mode=observe,level=basic được đưa vào agentArgs. Agent tự quyết định dấu phẩy, dấu bằng hoặc cú pháp nào có ý nghĩa.

Nếu dùng classpath:

~~~bash
java -javaagent:startup-agent.jar=mode=observe -cp application.jar com.example.app.Main
~~~

Đường dẫn JAR có khoảng trắng cần được quote theo shell đang dùng. Trên Windows, macOS và Linux, quy tắc quote phụ thuộc command shell; mục tiêu là để JVM nhận toàn bộ giá trị đường dẫn như một tham số -javaagent.

## 10. Thứ tự khởi động và nhiều agent

Startup agent chạy trước main của ứng dụng. Đây là thời điểm phù hợp để:

- Đọc cấu hình agent.
- Kiểm tra capability của JVM.
- Đăng ký ClassFileTransformer.
- Khởi tạo bộ đếm, metrics hoặc hook quan sát cần có trước khi class ứng dụng được nạp.

Nếu command line có nhiều tùy chọn -javaagent, JVM gọi premain theo thứ tự các agent được chỉ định. Vì vậy, thứ tự có thể ảnh hưởng đến transformer và các thay đổi bytecode mà agent thực hiện.

Agent nên tránh khởi tạo quá nhiều thành phần nặng trong premain, tránh tạo dependency vòng với application class và không giả định framework logging của ứng dụng đã sẵn sàng. Một lỗi khởi tạo agent có thể ngăn ứng dụng bắt đầu.

## 11. Đăng ký ClassFileTransformer từ premain

Một tác vụ phổ biến của startup agent là đăng ký transformer để quan sát hoặc biến đổi bytecode khi class được nạp:

~~~java
package com.example.agent;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;

public final class StartupAgent {

    private StartupAgent() {
    }

    public static void premain(
            String agentArgs,
            Instrumentation instrumentation) {

        instrumentation.addTransformer(new AuditTransformer());
    }
}
~~~

Transformer phải triển khai ClassFileTransformer. Với ví dụ chỉ quan sát tên class và không sửa bytecode:

~~~java
package com.example.agent;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.IllegalClassFormatException;
import java.security.ProtectionDomain;

public final class AuditTransformer
        implements ClassFileTransformer {

    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer)
            throws IllegalClassFormatException {

        if (className != null
                && className.startsWith("com/example/app/")) {
            System.out.println("[agent] loading " + className);
        }

        return null;
    }
}
~~~

Trả về null có nghĩa transformer không cung cấp bytecode thay thế. Ví dụ này chỉ minh họa vị trí đăng ký và quan sát class; muốn biến đổi bytecode thực tế cần tạo class file hợp lệ và tuân thủ quy tắc verifier của JVM.

Tham số className dùng internal form với dấu /, không phải tên Java có dấu chấm. Không giả định tham số này luôn khác null trong mọi tình huống. Transformer cần xử lý lỗi và tránh làm chậm quá trình nạp class.

## 12. Các capability instrumentation trong manifest

Premain-Class chỉ định entry point; các thuộc tính capability khai báo khả năng agent cần dùng.

### Can-Redefine-Classes

Nếu được bật và JVM hỗ trợ, agent có thể dùng Instrumentation.redefineClasses() để thay bytecode của class đã nạp bằng định nghĩa mới theo giới hạn JVM. Redefinition không cho phép thay đổi tùy ý cấu trúc class, chẳng hạn thêm/xóa field hoặc method instance theo cách không được JVM hỗ trợ.

### Can-Retransform-Classes

Nếu được bật và JVM hỗ trợ, agent có thể yêu cầu Instrumentation.retransformClasses() để chạy lại chuỗi transformer trên class đã nạp. Transformer phải được đăng ký với khả năng retransformation phù hợp.

### Can-Set-Native-Method-Prefix

Capability này hỗ trợ một số kỹ thuật instrumentation liên quan native method. Chỉ yêu cầu khi agent thật sự triển khai chức năng tương ứng; đây không phải thuộc tính cần bật cho agent chỉ quan sát class.

Kiểm tra runtime trước khi dùng:

~~~java
if (instrumentation.isRetransformClassesSupported()) {
    // Có thể thiết kế luồng retransform nếu manifest đã yêu cầu capability.
}

if (instrumentation.isRedefineClassesSupported()) {
    // Có thể thiết kế luồng redefine nếu manifest đã yêu cầu capability.
}
~~~

Không bật tất cả capability theo thói quen. Quyền tối thiểu giúp agent dễ triển khai, giảm rủi ro tương thích và làm rõ chức năng thực sự cần thiết.

## 13. Premain-Class và Agent-Class

Premain-Class dành cho startup agent được nạp bằng -javaagent. Java Instrumentation cũng định nghĩa Agent-Class cho agent được nạp vào một JVM đang chạy thông qua cơ chế attach; entry point của loại đó là agentmain(...).

| Thuộc tính | Thời điểm nạp | Entry point |
| --- | --- | --- |
| Premain-Class | Khi JVM khởi động với -javaagent | premain(...) |
| Agent-Class | Khi một agent được attach vào JVM đang chạy | agentmain(...) |

Hai cơ chế có lifecycle và điều kiện triển khai khác nhau. Bài này tập trung startup agent vì Premain-Class là entry point cần có khi dùng -javaagent. Dynamic attach còn phụ thuộc attach mechanism, quyền của process và chính sách runtime; không thay thế cho cấu hình startup tường minh.

Một JAR có thể khai báo cả hai thuộc tính nếu cần hỗ trợ cả startup lẫn attach, nhưng phải cung cấp đúng cả premain và agentmain với chữ ký được Instrumentation API quy định.

## 14. Dependency và class loading của agent

Agent class phải được JVM nạp qua system class loader. Vì vậy, các class mà agent phụ thuộc phải nhìn thấy được từ loader này.

Các cách đóng gói thường dùng:

- Đóng gói class agent và dependency phù hợp trong cùng JAR theo cấu trúc package hợp lệ.
- Đặt dependency trên classpath của tiến trình theo cách được triển khai kiểm soát.
- Khai báo dependency JAR theo cơ chế manifest/classpath phù hợp nếu môi trường yêu cầu.

JAR lồng bên trong một JAR không tự động trở thành classpath chỉ vì được đóng gói. Nếu agent cần thư viện bên thứ ba, kiểm tra rõ class loader có thể tìm thấy thư viện đó khi premain chạy.

Tránh đóng gói trùng các class thuộc JDK hoặc các API chuẩn như java.lang.instrument. Không cố đưa class thuộc namespace nền tảng vào JAR agent để thay thế class của JDK.

## 15. Chẩn đoán lỗi khi nạp agent

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| JVM báo không tìm thấy agent JAR | Sai đường dẫn hoặc quyền đọc | Kiểm tra đường dẫn truyền cho -javaagent |
| Không tìm thấy Premain-Class | Manifest thiếu thuộc tính hoặc sai tên | Kiểm tra META-INF/MANIFEST.MF |
| Không tìm thấy class agent | Sai package/path hoặc class chưa được đóng gói | Dùng jar tf kiểm tra entry .class |
| Không tìm thấy dependency | Dependency không hiển thị với system class loader | Kiểm tra classpath và cách đóng gói |
| Không tìm thấy premain | Sai chữ ký, thiếu public static hoặc sai tên | Kiểm tra chữ ký một/hai tham số |
| Agent khởi tạo lỗi và JVM dừng | premain ném exception hoặc agent không thể nạp | Đọc lỗi startup và log của agent |
| Capability không được hỗ trợ | JVM không cung cấp capability đã yêu cầu | Kiểm tra manifest và các is...Supported() |
| Transformer không thấy class mong đợi | Class đã được nạp trước khi đăng ký, filter tên sai hoặc class loader khác | Đăng ký sớm, kiểm tra internal class name và loader |
| Chạy java -jar agent.jar báo thiếu main | Agent JAR không có Main-Class | Chạy ứng dụng với -javaagent:agent.jar |

Khi debug, kiểm tra theo thứ tự: command line, file JAR, manifest, class entry, dependency, chữ ký premain, sau đó mới điều tra logic instrumentation.

## 16. Quy trình tạo và kiểm tra startup agent

Một quy trình thực hành:

1. Tạo class agent với public static premain(String, Instrumentation).
2. Biên dịch class và dependency vào output directory.
3. Tạo manifest với Manifest-Version và Premain-Class.
4. Chỉ khai báo capability cần thiết.
5. Đóng gói bằng jar cfm.
6. Kiểm tra jar tf và manifest trong artifact.
7. Chạy ứng dụng với -javaagent:...
8. Xác nhận log trong premain xuất hiện trước log từ main.
9. Kiểm tra agent chạy được trên đúng JDK và môi trường triển khai.

Không đánh giá thành công chỉ dựa trên việc file JAR được tạo. Artifact phải được JVM nạp, entry point phải được gọi và chức năng agent phải hoạt động trong runtime mục tiêu.

## 17. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Thiếu Premain-Class | JVM không tìm được startup entry point | Khai báo trong main manifest section |
| Ghi Premain-Class bằng đường dẫn .class | Không khớp tên class mà JVM cần nạp | Dùng fully qualified class name |
| Đặt sai package path trong JAR | Class loader không tìm thấy agent class | Đóng gói đúng thư mục tương ứng package |
| Chỉ khai báo Main-Class | -javaagent không dùng entry point này | Khai báo Premain-Class riêng |
| Dùng sai chữ ký premain | JVM không gọi được entry point | Dùng public static void với một trong hai chữ ký hợp lệ |
| Cho rằng agentArgs đã được parse thành map | Agent nhận chuỗi thô | Tự định nghĩa parser và validate options |
| Bật tất cả capability | Tăng yêu cầu runtime không cần thiết | Chỉ bật capability agent thực sự dùng |
| Đăng ký transformer quá muộn | Bỏ lỡ các class đã được nạp | Đăng ký ngay trong premain |
| Ném exception từ premain | JVM hủy quá trình khởi động | Validate cấu hình, xử lý lỗi có chủ đích và báo nguyên nhân |
| Dùng dependency chỉ nằm trong nested JAR | System class loader không tự tìm thấy | Đóng gói hoặc cấu hình classpath rõ ràng |
| Nhầm Agent-Class với Premain-Class | Dùng sai lifecycle | Dùng Premain-Class cho -javaagent |

## 18. Bài tập tự kiểm tra

### Bài 1: Vai trò của Premain-Class

Thuộc tính Premain-Class cho JVM biết điều gì?

**Đáp án:** Tên đầy đủ của class startup agent có phương thức premain để JVM gọi khi nạp JAR qua -javaagent.

### Bài 2: Chữ ký được hỗ trợ

Hai chữ ký startup entry point hợp lệ là gì?

**Đáp án:** public static void premain(String, Instrumentation) và public static void premain(String). JVM ưu tiên chữ ký hai tham số nếu có.

### Bài 3: Main-Class

Main-Class có thay thế được Premain-Class khi dùng -javaagent không?

**Đáp án:** Không. Main-Class dành cho launcher java -jar; -javaagent tìm Premain-Class.

### Bài 4: Agent arguments

Với -javaagent:monitor.jar=mode=observe, chuỗi nào được đưa vào agentArgs?

**Đáp án:** Chuỗi mode=observe. Agent tự parse nội dung này.

### Bài 5: Manifest capability

Có nên đặt Can-Retransform-Classes: true cho mọi agent không?

**Đáp án:** Không. Chỉ bật khi agent cần retransform và runtime hỗ trợ capability đó.

### Bài 6: Thứ tự khởi động

premain chạy trước hay sau main của ứng dụng?

**Đáp án:** Trước main. Đây là thời điểm agent có thể đăng ký transformer trước khi phần lớn class ứng dụng được nạp.

### Bài 7: Dynamic attach

Agent-Class và agentmain có thay thế Premain-Class và premain không?

**Đáp án:** Không. Chúng phục vụ dynamic attach vào JVM đang chạy; startup agent dùng Premain-Class và premain.

### Bài 8: Kiểm tra JAR

Hai việc cần kiểm tra sau khi đóng gói agent JAR là gì?

**Đáp án:** Kiểm tra manifest có Premain-Class đúng và kiểm tra class agent thực sự có trong JAR ở package path tương ứng.

## 19. Tài liệu đối chiếu

- [Java SE 25 API — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): API agent, transformer, redefine và retransform.
- [Java SE 25 API — ClassFileTransformer](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): hợp đồng biến đổi class file.
- [Java SE 25 API — Package java.lang.instrument](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html): startup agent, manifest và lifecycle.
- [Java SE 25 Tools — java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): tùy chọn -javaagent.
- [JAR File Specification — Manifest](https://docs.oracle.com/en/java/javase/25/docs/specs/jar/jar.html): cấu trúc JAR và manifest.

**Ghi nhớ:** Startup agent được kích hoạt bằng -javaagent; JVM đọc Premain-Class trong manifest và gọi premain trước main. Đóng gói đúng class path và manifest, kiểm tra dependency, chỉ yêu cầu capability cần thiết, rồi xác minh agent thực sự được nạp trên JDK mục tiêu.
