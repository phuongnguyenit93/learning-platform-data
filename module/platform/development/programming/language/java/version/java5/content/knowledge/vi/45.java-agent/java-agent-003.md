# premain và khởi chạy bằng -javaagent

## 1. Java agent giải quyết bài toán nào?

Java agent là thành phần được nạp vào cùng tiến trình JVM để quan sát hoặc can thiệp vào quá trình nạp class. Agent có thể đăng ký transformer để đọc bytecode, thay đổi bytecode trước khi JVM định nghĩa class, hoặc dùng các thao tác instrumentation mà JVM cho phép.

Các ứng dụng thực tế gồm profiling, tracing, telemetry, APM, coverage, diagnostic và kiểm tra hoặc biến đổi bytecode mà không sửa source code của ứng dụng.

Cơ chế startup agent dùng tùy chọn `-javaagent` và entry point `premain`. API instrumentation được giới thiệu từ Java 5 và vẫn là nền tảng của nhiều công cụ Java hiện đại.

Agent chạy trong cùng JVM với ứng dụng. Nó có quyền quan sát và thay đổi hành vi rộng, nên cần được đóng gói, cấp quyền triển khai và kiểm thử như một thành phần runtime đáng tin cậy.

## 2. premain chạy ở thời điểm nào?

Khi JVM khởi động với tùy chọn `-javaagent`, JVM khởi tạo môi trường runtime, nạp agent class và gọi method `premain` trước khi gọi method `main` của ứng dụng.

```text
java -javaagent:agent.jar=mode=trace -jar application.jar
             |
             v
       JVM initialization
             |
             v
       Load agent class
             |
             v
          premain()
             |
             v
   Register ClassFileTransformer
             |
             v
       Application main()
             |
             v
      Application workload
```

Vì premain chạy trước main, agent có thể đăng ký transformer trước khi phần lớn class ứng dụng được nạp. Tuy vậy, một số class nền tảng hoặc class cần để khởi tạo agent đã được nạp trước đó; transformer không tự động biến đổi ngược các class đã tồn tại.

Nếu cần tác động lên class đã nạp, phải dùng khả năng redefine/retransform được JVM hỗ trợ và agent đã khai báo trong manifest.

## 3. Hai chữ ký hợp lệ của premain

JVM tìm một trong hai method public static sau trong class được khai báo bởi Premain-Class:

```java
public static void premain(
        String agentArgs,
        java.lang.instrument.Instrumentation instrumentation) {
    // Khởi tạo agent.
}
```

Hoặc dạng đơn giản:

```java
public static void premain(String agentArgs) {
    // Khởi tạo agent không dùng Instrumentation.
}
```

Nếu cả hai method hợp lệ cùng tồn tại, JVM ưu tiên dạng có hai tham số String và Instrumentation. Nếu không có dạng hai tham số, JVM tìm dạng một tham số.

Tên method, kiểu tham số, kiểu trả về và modifier phải đúng. Method không phải constructor, không phải instance method và không được trả về giá trị.

## 4. Instrumentation được truyền vào premain

Đối số `Instrumentation` là handle tới API cho phép agent tương tác với cơ chế instrumentation của JVM:

```java
import java.lang.instrument.Instrumentation;

public final class StartupAgent {
    public static void premain(
            String agentArgs,
            Instrumentation instrumentation) {

        System.out.println("Agent options: " + agentArgs);
        System.out.println("Redefine supported: "
                + instrumentation.isRedefineClassesSupported());
    }
}
```

Đối tượng này do JVM cung cấp. Không tự tạo implementation và không giả định mọi JVM đều hỗ trợ mọi tính năng instrumentation.

Agent có thể dùng Instrumentation để đăng ký ClassFileTransformer, liệt kê class đã nạp, kiểm tra khả năng sửa class và thực hiện các thao tác được runtime cho phép.

## 5. Manifest bắt buộc có Premain-Class

JVM xác định entry point của startup agent từ manifest trong agent JAR. Thuộc tính bắt buộc là `Premain-Class`:

```text
Manifest-Version: 1.0
Premain-Class: com.example.agent.StartupAgent
```

Giá trị là tên đầy đủ của class Java, dùng dấu chấm giữa package và class. Không thêm hậu tố .class, không ghi tên file source và không đặt method name ở đây.

Manifest phải nằm trong JAR dưới đường dẫn chuẩn `META-INF/MANIFEST.MF`. Nếu thiếu Premain-Class hoặc class không thể được nạp, JVM không thể khởi chạy agent.

## 6. Khai báo capability trong manifest

Một số tính năng phải được agent khai báo trước trong manifest:

```text
Manifest-Version: 1.0
Premain-Class: com.example.agent.StartupAgent
Can-Redefine-Classes: true
Can-Retransform-Classes: true
Can-Set-Native-Method-Prefix: false
```

| Thuộc tính | Mục đích |
|---|---|
| `Premain-Class` | Class chứa entry point premain |
| `Can-Redefine-Classes` | Yêu cầu khả năng redefine class đã nạp |
| `Can-Retransform-Classes` | Yêu cầu khả năng retransform class đã nạp |
| `Can-Set-Native-Method-Prefix` | Yêu cầu khả năng đặt prefix cho native method |

Chỉ khai báo capability thực sự cần. JVM/provider vẫn quyết định khả năng hỗ trợ; manifest không thể buộc một VM thiếu tính năng phải cung cấp tính năng đó.

`Can-Retransform-Classes` thuộc cơ chế được bổ sung từ Java 6. Agent chỉ dùng API Java 5 cần tránh gọi method retransform hoặc overload đăng ký transformer có cờ retransform.

## 7. Đóng gói agent JAR

Một agent JAR tối thiểu có cấu trúc:

```text
agent-project/
  src/
    com/example/agent/StartupAgent.java
  classes/
    com/example/agent/StartupAgent.class
  MANIFEST.MF
  agent.jar
```

Tạo JAR bằng công cụ jar:

```text
jar cfm agent.jar MANIFEST.MF -C classes .
```

Lệnh trên tạo agent.jar, dùng MANIFEST.MF làm manifest và đưa nội dung thư mục classes vào archive. Tên class trong manifest phải khớp package/class thực tế.

Nếu agent phụ thuộc thư viện bytecode như ASM hoặc Byte Buddy, dependency phải có mặt trong phạm vi class loader có thể nhìn thấy khi agent chạy. Có thể đóng gói dependency phù hợp vào agent JAR (shading/relocation khi cần) hoặc cấu hình class path theo chiến lược triển khai.

Không để hai phiên bản khác nhau của cùng thư viện instrumentation bị nạp ngẫu nhiên từ classpath của ứng dụng và agent.

## 8. Khởi chạy ứng dụng với -javaagent

Cú pháp tổng quát:

```text
java -javaagent:<agent-jar-path>[=<agent-options>] -jar <application.jar>
```

Ví dụ:

```text
java -javaagent:build/agent.jar=mode=trace,include=com.example -jar app.jar
```

JVM truyền phần nằm sau dấu bằng thành một chuỗi `agentArgs` cho premain. Agent tự định nghĩa cách phân tích chuỗi đó; JVM không tự chuyển nó thành map hoặc danh sách option.

Nếu không có phần options, agentArgs có thể là null. Code nên xử lý null như trường hợp không có cấu hình tùy chọn.

Đường dẫn agent JAR phải tồn tại và JVM phải đọc được. Khi dùng Windows, chú ý dấu cách và cách quote đường dẫn theo shell đang chạy.

## 9. Kết hợp với classpath và main class

Agent có thể được dùng cùng cách khởi chạy classpath:

```text
java -javaagent:agent.jar=mode=metrics -cp "app.jar;lib/*" com.example.Main
```

Trên Unix-like shell, dấu phân cách classpath thường là dấu hai chấm; trên Windows là dấu chấm phẩy. Tùy chọn -javaagent đặt trước tên main class hoặc -jar theo cú pháp launcher.

Agent JAR không thay thế application JAR. Agent được nạp để chạy premain; sau đó JVM vẫn khởi chạy main class hoặc Main-Class của application JAR.

## 10. Nhiều agent trong cùng một JVM

Có thể truyền nhiều tùy chọn -javaagent:

```text
java ^
  -javaagent:security-agent.jar=policy=strict ^
  -javaagent:tracing-agent.jar=sample=0.1 ^
  -javaagent:metrics-agent.jar ^
  -jar app.jar
```

JVM gọi premain của các agent theo thứ tự xuất hiện trên command line, trước khi gọi main của ứng dụng. Mỗi agent có manifest và Premain-Class riêng.

Các agent có thể cùng đăng ký ClassFileTransformer. Kết quả bytecode cuối cùng phụ thuộc thứ tự transformer và cách từng transformer xử lý bytecode do transformer trước tạo ra.

Tránh để các agent cùng biến đổi một class theo các giả định xung đột. Khi có nhiều agent, kiểm tra thứ tự khởi chạy, thứ tự transformer và khả năng tương thích phiên bản thư viện bytecode.

## 11. Ví dụ premain tối thiểu

Một agent có thể ghi log và đăng ký transformer:

```java
package com.example.agent;

import java.lang.instrument.Instrumentation;

public final class StartupAgent {
    public static void premain(
            String agentArgs,
            Instrumentation instrumentation) {

        String options = agentArgs == null ? "" : agentArgs;

        System.out.println("Startup agent active: " + options);

        instrumentation.addTransformer(
                new AuditTransformer());
    }
}
```

`AuditTransformer` sẽ được định nghĩa ở phần tiếp theo. Agent được gọi trước application main nên có thể đăng ký transformer trước khi class nghiệp vụ được nạp.

Không thực hiện công việc nặng trong premain. Nên parse cấu hình, kiểm tra dependency, khởi tạo state tối thiểu và đăng ký transformer; việc kết nối telemetry hoặc tải cấu hình từ xa cần timeout và failure policy rõ ràng.

## 12. ClassFileTransformer làm gì?

`ClassFileTransformer` nhận bytecode class trong quá trình JVM định nghĩa hoặc xử lý class đã nạp theo instrumentation API. Transformer có thể quan sát tên class, class loader và protection domain; đọc bytecode; trả về bytecode mới nếu cần; hoặc trả null để không thay đổi kết quả của transformer ở bước đó.

Chữ ký transform nền tảng từ Java 5:

```java
byte[] transform(
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer)
        throws IllegalClassFormatException;
```

`className` thường dùng internal name với dấu gạch chéo, ví dụ `com/example/Service`. `classBeingRedefined` là null khi class được nạp lần đầu; với thao tác redefine/retransform, tham số này nhận class tương ứng.

## 13. Transformer chỉ quan sát class

Ví dụ transformer chỉ ghi nhận class được nạp và trả về null:

```java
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
                && className.startsWith("com/example/")) {
            System.out.println("Observed class: " + className);
        }

        return null;
    }
}
```

Trả về null nghĩa là transformer này không cung cấp bytecode thay thế. JVM tiếp tục dùng kết quả từ transformer trước đó hoặc bytecode gốc nếu chưa có transformer nào thay đổi.

Không ghi toàn bộ bytecode ra log theo mặc định. Việc đó có thể tạo log rất lớn và làm lộ cấu trúc nội bộ của ứng dụng.

## 14. Biến đổi bytecode cần thư viện phù hợp

Java Instrumentation API không cung cấp API cấp cao để chèn instruction hoặc sửa method body. Nó cung cấp điểm móc ClassFileTransformer và byte array; agent thường dùng thư viện bytecode chuyên dụng để đọc/ghi class file.

Các lựa chọn thường gặp là ASM hoặc Byte Buddy. Chọn version tương thích với bytecode target và JDK chạy agent; đóng gói dependency để tránh xung đột với ứng dụng.

Transformer phải trả về một class file hợp lệ theo format mà JVM chấp nhận. Bytecode sai có thể làm nạp class thất bại với VerifyError, ClassFormatError hoặc lỗi linkage khác.

Không sửa byte array đầu vào tại chỗ. Tạo byte array kết quả mới qua thư viện bytecode và trả về; nếu không cần thay đổi thì trả null.

## 15. Transformer có thể được gọi đồng thời

JVM có thể gọi transformer từ nhiều thread khi nhiều class được nạp đồng thời. Vì vậy, transformer cần được thiết kế thread-safe.

Các nguyên tắc thực tế:

- Không dùng một buffer mutable toàn cục nếu không đồng bộ.
- Không lưu trạng thái theo class name trong map không an toàn.
- Không giả định callback luôn chạy trên main thread.
- Tránh I/O chậm hoặc gọi network trong transform.
- Giới hạn log và metric trong đường nóng.
- Không giữ ClassLoader hoặc Class mạnh ngoài nhu cầu, tránh làm class loader không thể được thu hồi.

Một transformer thường chỉ nên thực hiện công việc xác định từ bytecode đầu vào, dùng state bất biến hoặc cấu trúc đồng bộ phù hợp.

## 16. Tránh đệ quy nạp class và deadlock

Transformer chạy trong quá trình class loading. Nếu transform một class rồi gọi Class.forName để nạp class khác, class đó cũng có thể kích hoạt transformer và tạo chuỗi đệ quy khó kiểm soát.

Không nên nạp lại chính class đang transform, gọi framework lớn chưa khởi tạo từ callback transform, lấy lock toàn cục rồi kích hoạt class loading khác, thực hiện network call hoặc chờ executor trong callback.

Nếu cần dùng thư viện bytecode, loại trừ package của agent và dependency khỏi phạm vi instrument. Kiểm tra class loader và thứ tự khởi tạo để tránh circularity hoặc deadlock.

## 17. Chọn class nào được transform

Không nên transform mọi class trong JVM nếu chỉ cần instrument một package. Lọc theo internal class name:

```java
private boolean shouldTransform(String className) {
    if (className == null) {
        return false;
    }

    return className.startsWith("com/example/service/")
            && !className.startsWith("com/example/service/generated/");
}
```

Tên class trong callback dùng dấu gạch chéo, không phải dấu chấm. Class array hoặc primitive không đi qua transformer như một class file thông thường.

Nên loại trừ package agent, bytecode library, logging và các class nền tảng nếu không có yêu cầu đặc biệt. Instrument quá rộng có thể tăng startup time, CPU, bộ nhớ và nguy cơ tương thích.

## 18. Ý nghĩa của class loader và ProtectionDomain

Transformer nhận `ClassLoader` đang định nghĩa class và `ProtectionDomain` gắn với class đó. Hai giá trị này giúp agent hiểu nguồn nạp và miền bảo vệ của class.

Một class name giống nhau có thể được định nghĩa bởi nhiều class loader khác nhau và trở thành các class runtime khác nhau. Vì vậy không cache chỉ theo className nếu agent cần phân biệt ứng dụng/plugin loader.

Class loader có thể là null với bootstrap loader. Không giả định mọi class đều do system/application class loader nạp.

ProtectionDomain có thể chứa CodeSource và permissions theo mô hình runtime. Dùng thông tin này để chẩn đoán nguồn class, không coi nó là bằng chứng duy nhất về độ tin cậy của code.

## 19. Đăng ký và gỡ transformer

Đăng ký transformer bằng `Instrumentation.addTransformer`:

```java
ClassFileTransformer transformer = new AuditTransformer();

instrumentation.addTransformer(transformer);
```

Muốn dừng transformer, giữ đúng instance đã đăng ký và gọi `removeTransformer`:

```java
boolean removed = instrumentation.removeTransformer(transformer);

if (!removed) {
    System.out.println("Transformer was not registered");
}
```

Không tạo một instance mới của AuditTransformer rồi truyền vào removeTransformer; JVM gỡ theo đối tượng transformer đã đăng ký.

Việc remove không nhất thiết hủy các callback đã bắt đầu trước thời điểm gỡ. Transformer nên có trạng thái shutdown thread-safe và không giả định callback đang chạy sẽ dừng tức thì.

## 20. Redefine class đã được nạp

Instrumentation có thể hỗ trợ thay thế định nghĩa class đã nạp thông qua `redefineClasses` nếu agent khai báo capability và JVM hỗ trợ.

```java
if (instrumentation.isRedefineClassesSupported()) {
    ClassDefinition definition =
            new ClassDefinition(targetClass, replacementBytes);

    instrumentation.redefineClasses(definition);
}
```

`targetClass` là Class đã nạp; `replacementBytes` là bytecode mới tương thích với class đó. Ví dụ chỉ minh họa điều kiện capability, không phải code hoàn chỉnh để tạo replacement bytecode.

Redefinition chịu giới hạn của JVM HotSwap. Thông thường không được thêm/xóa/đổi tên field hoặc method, đổi signature, superclass hay thay đổi cấu trúc class tùy ý. Kiểm tra tài liệu runtime và các lỗi có thể phát sinh.

## 21. Retransform class và khác biệt phiên bản

`retransformClasses` cho phép JVM tạo lại bytecode của class đã nạp qua chuỗi transformer, nếu JVM hỗ trợ và agent khai báo capability tương ứng. API này được bổ sung từ Java 6.

Manifest cần có:

```text
Can-Retransform-Classes: true
```

Khi đăng ký transformer muốn tham gia retransformation, dùng overload có cờ:

```java
instrumentation.addTransformer(transformer, true);
```

Overload này và API retransform không thuộc Java 5 baseline. Trên runtime hiện đại, trước khi gọi phải kiểm tra `isRetransformClassesSupported()`; nếu không được hỗ trợ, thao tác có thể ném UnsupportedOperationException.

Redefine và retransform không đồng nghĩa. Redefine cung cấp class definition mới; retransform yêu cầu JVM chạy lại quy trình biến đổi theo quy tắc của Instrumentation API.

## 22. Capability phải được kiểm tra trước khi dùng

Không chỉ nhìn manifest rồi giả định tính năng hoạt động. Kiểm tra trực tiếp Instrumentation:

```java
System.out.println("Redefine: "
        + instrumentation.isRedefineClassesSupported());

System.out.println("Retransform: "
        + instrumentation.isRetransformClassesSupported());

System.out.println("Native prefix: "
        + instrumentation.isNativeMethodPrefixSupported());
```

Các method capability cho biết JVM hiện tại có hỗ trợ thao tác tương ứng trong cấu hình này hay không. Agent nên báo lỗi khởi tạo rõ ràng nếu một capability bắt buộc không có.

Nếu tính năng là tùy chọn, có thể tiếp tục ở chế độ hạn chế và ghi rõ trong diagnostics. Không âm thầm giả vờ đã instrument class khi thao tác thực tế không diễn ra.

## 23. Xử lý lỗi trong premain

JVM cần agent khởi tạo thành công trước khi chuyển sang main. Nếu premain ném exception không được xử lý, JVM coi việc khởi tạo startup agent thất bại và quá trình khởi động ứng dụng bị hủy.

Có thể phân loại lỗi cấu hình và báo thông tin rõ ràng:

```java
public static void premain(
        String agentArgs,
        Instrumentation instrumentation) {

    try {
        AgentConfig config = AgentConfig.parse(agentArgs);
        validateRuntime(instrumentation, config);
        installTransformers(instrumentation, config);
    } catch (RuntimeException e) {
        System.err.println("Unable to initialize startup agent: "
                + e.getMessage());
        throw e;
    }
}
```

`AgentConfig` và các hàm validate/install là code của ứng dụng agent. Ví dụ minh họa fail-fast; nếu agent có chế độ optional, policy phải quyết định rõ có thể chạy tiếp mà không có instrumentation hay không.

Không nuốt mọi exception rồi tiếp tục như thể agent đã cài thành công. Điều đó làm mất khả năng quan sát và có thể khiến ứng dụng chạy trong trạng thái không đúng policy.

## 24. Phân tích agentArgs an toàn

Chuỗi options sau dấu bằng được truyền nguyên dạng cho premain. Agent tự định nghĩa cú pháp, ví dụ `mode=trace,include=com.example`.

Khi parse options:

- Xử lý null và chuỗi rỗng.
- Từ chối key không biết nếu cấu hình cần strict mode.
- Kiểm tra giá trị enum/boolean/number.
- Giới hạn độ dài chuỗi.
- Không đánh giá nội dung options như script.
- Không tải class hoặc cấu hình tùy ý từ URL không tin cậy.

Không đưa secret vào command line nếu có thể tránh; command line có thể xuất hiện trong process listing hoặc hệ thống quản trị. Dùng secret store/credential mechanism thích hợp và không log agentArgs nguyên vẹn nếu nó có thể chứa thông tin nhạy cảm.

## 25. Agent và class loader của dependency

Agent class được nạp bởi system class loader. Các dependency cần dùng trong premain/transformer phải nhìn thấy được từ class loader đó hoặc được nạp theo chiến lược riêng.

Các vấn đề hay gặp:

- Agent JAR thiếu dependency.
- Phiên bản ASM/Byte Buddy xung đột với thư viện ứng dụng.
- Dependency chỉ có trong child class loader.
- Transformer vô tình instrument chính thư viện bytecode.
- Class loader leak do agent giữ reference tới class/plugin loader đã ngừng dùng.

Có thể đóng gói dependency trong agent JAR và relocate package để giảm xung đột. Nếu cần chia sẻ API với bootstrap-loaded classes, phải cân nhắc append bootstrap search và ranh giới class loader; đây là quyết định kiến trúc, không phải thao tác mặc định.

## 26. Module system trên JDK hiện đại

Từ Java 9, module system đặt thêm ranh giới readability và encapsulation. Một agent vẫn có thể đăng ký transformer, nhưng reflection hoặc truy cập package nội bộ có thể bị module access checks từ chối.

Không giả định agent có quyền truy cập mọi package chỉ vì chạy trong cùng process. Dùng API công khai trước; nếu cần mở package, cấu hình `--add-opens` có phạm vi hẹp hoặc dùng API Instrumentation module phù hợp trên JDK hỗ trợ.

`Instrumentation.redefineModule` được bổ sung từ Java 9. Nó có thể điều chỉnh quan hệ readability/exports/opens theo giới hạn API; không phải cơ chế bỏ qua mọi bảo vệ của JVM.

Không phụ thuộc vào JDK internal API nếu không có lý do mạnh và kế hoạch tương thích, vì các API nội bộ có thể thay đổi hoặc bị đóng trong bản JDK mới.

## 27. premain khác agentmain

Startup agent dùng `premain` và tùy chọn `-javaagent` để chạy trước application main. Dynamic attach agent dùng entry point `agentmain` khi agent được gắn vào JVM đang chạy qua Attach API.

| Đặc điểm | premain | agentmain |
|---|---|---|
| Thời điểm | Khi JVM khởi động | Sau khi JVM đã chạy |
| Cách nạp | `-javaagent` | Attach API/tooling |
| Entry point | `premain` | `agentmain` |
| Class đã nạp | Transformer áp dụng cho class nạp sau; redefine/retransform nếu được hỗ trợ | Thường cần xử lý class đã nạp nếu muốn quan sát chúng |
| Phù hợp | Instrumentation từ đầu tiến trình | Diagnostic/attach khi cần |

Bài này tập trung vào premain. Không nhầm agentmain với một overload khác của premain hoặc tự giả định startup agent có thể attach vào tiến trình khác.

## 28. Hiệu năng và tác động lên ứng dụng

Agent có thể ảnh hưởng đáng kể tới startup time, class loading, CPU, allocation và latency. Mỗi class được transform làm phát sinh chi phí; instrument method quá rộng có thể thêm overhead trên mọi lần gọi.

Nên áp dụng:

- Chỉ instrument package/class cần thiết.
- Tránh reflection và I/O trong callback nóng.
- Cache metadata bất biến có giới hạn.
- Không tạo object/log quá nhiều cho từng method invocation.
- Có sampling hoặc cấu hình bật/tắt instrumentation.
- Đo overhead trước và sau khi bật agent.
- Theo dõi startup time và số class được transform.

Instrumentation nên có mục tiêu rõ ràng. Một agent quan sát toàn bộ JDK và mọi thư viện có thể làm ứng dụng khởi động chậm, thay đổi timing và tạo lỗi tương thích khó tái hiện.

## 29. Bảo mật và vận hành agent

Quyền dùng `-javaagent` tương đương khả năng đưa code vào tiến trình JVM. Chỉ triển khai agent từ nguồn tin cậy và kiểm soát thay đổi theo quy trình release.

Một số kiểm soát cần có:

- Xác minh nguồn gốc và checksum của agent JAR.
- Pin version agent và dependency.
- Giới hạn ai có thể thay đổi JVM startup arguments.
- Không đưa secret vào agentArgs hoặc manifest.
- Bảo vệ endpoint telemetry và dữ liệu agent thu thập.
- Kiểm thử agent với đúng JDK, framework và class loader production.
- Có phương án rollback bằng cách gỡ -javaagent khỏi startup configuration.
- Ghi rõ capability nào thực sự được bật.

Không tải agent từ nguồn không xác thực trong lúc khởi động. Nếu agent không thể khởi tạo, quyết định fail-fast hay optional phải được ghi thành policy và kiểm thử trước.

## 30. Chẩn đoán lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| JVM không tìm thấy Premain-Class | Manifest thiếu hoặc sai tên class | Kiểm tra META-INF/MANIFEST.MF |
| Không nạp được agent class | Class/dependency không thấy bởi system class loader | Kiểm tra JAR và dependency |
| premain không được gọi | Sai cú pháp -javaagent hoặc agent JAR không hợp lệ | Kiểm tra command line và manifest |
| JVM dừng trước main | premain ném exception hoặc agent startup thất bại | Xem stderr/log khởi tạo |
| Transformer không thấy class đã nạp | Transformer chỉ áp dụng cho class nạp sau | Dùng redefine/retransform nếu được hỗ trợ |
| Transformer không chạy | Class bị loại trừ hoặc transformer chưa đăng ký | Kiểm tra filter và thứ tự khởi tạo |
| VerifyError/ClassFormatError | Bytecode kết quả sai | Kiểm tra transformer và version bytecode library |
| ClassNotFoundException trong premain | Thiếu dependency hoặc class loader sai | Đóng gói dependency phù hợp |
| UnsupportedOperationException | Capability không được JVM hỗ trợ hoặc manifest không khai báo | Kiểm tra capability và manifest |
| Startup chậm | Transform quá nhiều class hoặc khởi tạo nặng | Thu hẹp phạm vi, đo và tối ưu |
| Deadlock khi class loading | Transformer gây recursive loading hoặc lock inversion | Tránh nạp class/blocking trong transform |
| Xung đột nhiều agent | Transformer sửa cùng class theo giả định khác nhau | Kiểm tra thứ tự và compatibility |
| Module access exception | Package không mở/export cho agent | Dùng API công khai hoặc cấu hình module hẹp |

## 31. Bài thực hành

**Bối cảnh:** Một service Java cần ghi nhận các class trong package `com.example.service` được nạp lúc startup để hỗ trợ chẩn đoán.

### Bài A — Tạo agent JAR

1. Viết class có `public static void premain(String, Instrumentation)`.
2. Tạo manifest với `Premain-Class`.
3. Đóng gói class vào agent JAR.
4. Kiểm tra manifest trong JAR.
5. Chạy thử với `-javaagent`.

### Bài B — Đăng ký transformer

1. Implement ClassFileTransformer theo chữ ký Java 5.
2. Lọc internal class name bằng dấu gạch chéo.
3. Log class mục tiêu và trả null.
4. Chạy ứng dụng và kiểm tra class được quan sát.
5. Gỡ transformer bằng đúng instance đã đăng ký.

### Bài C — Xử lý options

1. Truyền `mode=trace` qua agentArgs.
2. Xử lý trường hợp options null/rỗng.
3. Parse include package và strict mode.
4. Từ chối cấu hình không hợp lệ.
5. Không log secret hoặc command-line option nhạy cảm.

### Bài D — Capability và class đã nạp

1. Kiểm tra redefine support.
2. Khai báo Can-Redefine-Classes nếu cần.
3. Kiểm tra retransform support trên JDK 6+.
4. Chỉ dùng API tương ứng khi runtime hỗ trợ.
5. Thử lỗi khi capability bị thiếu trong môi trường test.

### Bài E — Kiểm thử vận hành

1. Chạy cùng một ứng dụng có và không có agent.
2. Đo startup time và throughput.
3. Kiểm tra nhiều agent trong cùng JVM.
4. Kiểm tra class loader/dependency conflicts.
5. Thử rollback bằng cách bỏ tùy chọn -javaagent.

**Tiêu chí hoàn thành:** tạo được agent JAR có manifest đúng, premain được gọi trước main, transformer nhận class bytecode, hiểu giới hạn redefine/retransform, xử lý capability và vận hành agent có kiểm soát.

## 32. Ghi nhớ trọng tâm

- `-javaagent` yêu cầu JVM nạp startup agent trước application main.
- Manifest cần thuộc tính `Premain-Class` trỏ tới class chứa entry point.
- JVM ưu tiên `premain(String, Instrumentation)` nếu cả hai chữ ký hợp lệ cùng tồn tại; nếu không thì tìm `premain(String)`.
- `agentArgs` là một chuỗi options; agent tự định nghĩa cách parse và cần xử lý null.
- `Instrumentation` do JVM cung cấp để đăng ký transformer, truy vấn class và dùng capability instrumentation.
- `ClassFileTransformer` nhận bytecode; trả null để giữ kết quả hiện có, trả byte array mới để thay đổi.
- `transform` có thể chạy đồng thời trong quá trình class loading; transformer phải thread-safe và tránh recursive loading/blocking.
- Transformer đăng ký ở premain chủ yếu tác động tới class được nạp sau đó; class đã nạp cần redefine/retransform nếu JVM hỗ trợ.
- Redefine có giới hạn cấu trúc class; retransform là API từ Java 6 và cần manifest capability tương ứng.
- Agent JAR và dependency phải nhìn thấy được từ system class loader.
- Nhiều agent được gọi premain theo thứ tự command line; các transformer có thể tương tác hoặc xung đột.
- Module system từ Java 9 bổ sung ranh giới access; không giả định agent có quyền truy cập mọi package.
- `agentmain` dùng cho dynamic attach; bài này tập trung vào startup `premain`.
- Agent có quyền can thiệp rộng vào JVM; xác minh nguồn gốc, pin version, đo overhead và có rollback.
- Java Instrumentation API và premain được giới thiệu từ Java 5, vẫn là nền tảng của agent hiện đại.

### Tài liệu tham khảo chuẩn

- [Java SE API — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html)
- [Java SE API — ClassFileTransformer](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html)
- [Java SE API — ClassDefinition](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassDefinition.html)
- [Java SE API — IllegalClassFormatException](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/IllegalClassFormatException.html)
- [Java SE API — java.lang.instrument package](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html)
- [Java Instrumentation Specification](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html#package-description)
