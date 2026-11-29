# Kiểm tra mã được sinh, vòng xử lý và lỗi processor

> Cập nhật ngày 29-11-2026 theo API và `javac` của JDK 27. Annotation Processing là API ổn định từ Java 6, không phải preview hay incubator. Thay đổi quan trọng cần nhớ khi dùng JDK hiện đại: từ JDK 23, `javac` không tự động quét classpath để chạy mọi annotation processor nếu không có cấu hình yêu cầu xử lý tường minh.

Annotation processor đọc annotation và mô hình ngôn ngữ của mã nguồn, sau đó có thể tạo source file, class file hoặc resource. `javac` tổ chức công việc thành nhiều *processing round*. Mỗi lần processor tạo source file và đóng writer, compiler có thể đưa source đó vào round kế tiếp. Vòng xử lý kết thúc khi không còn source file mới; sau đó processor được gọi thêm một lần cuối để hoàn tất công việc.

Để processor hoạt động ổn định, cần kiểm soát ba vấn đề: file được sinh ở đâu và có trùng tên không; processor được gọi ở round nào và có phụ thuộc processor khác không; thông báo lỗi có chỉ đúng vị trí và làm build thất bại khi cần không.

## 1. Vòng đời của một lần annotation processing

Một lần biên dịch có annotation processing bắt đầu với các source file và class file đầu vào. Có thể xem chúng như kết quả của một *round 0* ảo. Processor được khởi tạo một lần cho lần chạy đó, sau đó được gọi trong các round phù hợp.

```text
Source/class đầu vào (round 0 ảo)
              |
              v
       Processing round 1
              |
              +-- Processor đọc annotation
              +-- Filer tạo source/class/resource
              +-- Đóng Writer hoặc OutputStream
              |
              v
  Source/class mới được đưa vào round tiếp theo
              |
              v
       Processing round 2
              |
              +-- Processor có thể đọc mã vừa sinh
              +-- Có thể tiếp tục tạo source/class khác
              |
              v
       ... lặp đến khi không có source mới ...
              |
              v
       Round cuối (processingOver = true)
              |
              +-- Processor hoàn tất tác vụ tổng hợp
              +-- Không còn round tiếp theo
              |
              v
       javac biên dịch source ban đầu và source được sinh
```

Các điểm quan trọng:

- `Processor.init(...)`, `getSupportedAnnotationTypes()`, `getSupportedOptions()` và `getSupportedSourceVersion()` được gọi một lần trong một lần chạy processor.
- Cùng một đối tượng processor được dùng qua nhiều round; compiler không tạo processor instance mới cho mỗi round.
- Processor đã được gọi ở round trước có thể tiếp tục được gọi ở các round sau, kể cả khi tập annotation được truyền vào rỗng.
- `RoundEnvironment.getRootElements()` trả về các root element của round hiện tại; thường là top-level type, nhưng cũng có thể là package hoặc module.
- `RoundEnvironment.processingOver()` cho biết round hiện tại là round cuối.
- `RoundEnvironment.errorRaised()` cho biết round trước đã có lỗi được báo hay chưa.

Một processor nên xử lý được tập annotation rỗng. Không nên giả định `process(...)` chỉ được gọi khi có ít nhất một annotation mà processor quan tâm.

## 2. Filer quản lý source, class và resource được sinh

`ProcessingEnvironment.getFiler()` trả về `Filer`, giao diện chuẩn để processor tạo file. Không nên dùng `File`, `Files.writeString(...)` hoặc tự ghép đường dẫn thư mục build để ghi source vào hệ thống file. Khi dùng `Filer`, compiler biết file nào do processor tạo và có thể đưa source/class vào các round phù hợp.

`Filer` phân biệt ba loại output:

| Loại output | API | Mục đích |
| --- | --- | --- |
| Java source | `createSourceFile(...)` | Sinh class, interface, record hoặc `package-info.java` |
| Class file | `createClassFile(...)` | Sinh bytecode `.class` trực tiếp |
| Resource phụ trợ | `createResource(...)` | Sinh metadata, file cấu hình, registry hoặc tài nguyên đi kèm |

Hai vị trí output phổ biến do compiler quản lý:

- `SOURCE_OUTPUT`: thư mục source được sinh, thường cấu hình bằng `javac -s`.
- `CLASS_OUTPUT`: thư mục class/resource, thường cấu hình bằng `javac -d`.

Hai vị trí này có thể trùng hoặc khác nhau tùy công cụ và cấu hình. Không được giả định đường dẫn vật lý của chúng luôn giống nhau giữa IDE, Maven, Gradle và lệnh `javac` trực tiếp.

### Tạo source file

`createSourceFile(...)` nhận tên canonical/fully qualified của type cần khai báo. Ví dụ `demo.CustomerGreeting` sẽ tạo source cho type `demo.CustomerGreeting`. Có thể truyền các `Element` nguồn gốc để công cụ build biết file được sinh từ compilation unit nào.

```java
JavaFileObject source = processingEnv.getFiler().createSourceFile(
        "demo.CustomerGreeting",
        customerElement);

try (Writer writer = source.openWriter()) {
    writer.write("package demo;\n\n");
    writer.write("public final class CustomerGreeting {}\n");
}
```

Việc đóng `Writer` là quan trọng. Source/class file được `Filer` tạo chỉ được đưa vào xử lý ở round tiếp theo sau khi `Writer` hoặc `OutputStream` đã được đóng. Nếu giữ writer mở hoặc quên đóng, compiler chưa thể đọc file hoàn chỉnh cho round kế tiếp.

### Tạo resource

Resource không phải source Java nên không tự tạo thêm processing round. Dùng `createResource(...)` để ghi metadata hoặc file cấu hình vào output location phù hợp:

```java
FileObject resource = processingEnv.getFiler().createResource(
        StandardLocation.CLASS_OUTPUT,
        "",
        "META-INF/greetings/demo/Customer.txt",
        customerElement);

try (Writer writer = new OutputStreamWriter(
        resource.openOutputStream(), StandardCharsets.UTF_8)) {
    writer.write("demo.CustomerGreeting\n");
}
```

`moduleAndPkg` là module/package dùng để xác định vị trí resource; chuỗi rỗng được dùng khi không cần chỉ định package. `relativeName` phải là đường dẫn tương đối hợp lệ, không được chứa segment `.` hoặc `..`. Với build đa module, cần chú ý module đích và cấu hình output location; nếu compiler không suy ra được module phù hợp, `Filer` có thể ném `FilerException`.

### Truyền originating elements

Các đối số `originatingElements` là gợi ý cho công cụ build về nguồn gốc của output. Chúng có granularity ở cấp compilation unit, thường là class/interface, package hoặc module; không phải từng method hay field.

```java
JavaFileObject generated = filer.createSourceFile(
        "demo.CustomerGreeting",
        customerType);
```

Trong ví dụ, `customerType` cho biết source được sinh do type `Customer` gây ra. Công cụ build hỗ trợ incremental processing có thể dùng thông tin này để xác định output nào cần tạo lại hoặc xóa khi input thay đổi. Công cụ không hỗ trợ incremental processing có thể bỏ qua thông tin này; truyền originating elements không tự động làm processor trở thành isolating hoặc aggregating processor theo quy ước riêng của từng build tool.

## 3. Ví dụ processor sinh source và resource

Ví dụ sau minh họa processor nhận `@GenerateGreeting`, sinh một class mới và một resource tương ứng. Ví dụ chỉ xử lý top-level type để tên output dễ dự đoán và không va chạm giữa các nested type có cùng simple name.

Annotation đầu vào:

```java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateGreeting {}
```

Processor:

```java
package demo;

import java.io.IOException;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.util.Set;
import java.util.TreeSet;

import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.FilerException;
import javax.annotation.processing.Messager;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.NestingKind;
import javax.lang.model.element.PackageElement;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.FileObject;
import javax.tools.JavaFileObject;
import javax.tools.StandardLocation;

@SupportedAnnotationTypes("demo.GenerateGreeting")
@SupportedSourceVersion(SourceVersion.RELEASE_27)
public final class GreetingProcessor extends AbstractProcessor {
    private final Set<String> generatedTypes = new TreeSet<>();

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        Messager messager = processingEnv.getMessager();

        if (roundEnv.processingOver()) {
            messager.printMessage(Diagnostic.Kind.NOTE,
                    "GreetingProcessor đã hoàn tất.");
            return false;
        }

        if (roundEnv.errorRaised()) {
            return false;
        }

        TypeElement marker = processingEnv.getElementUtils()
                .getTypeElement("demo.GenerateGreeting");
        if (marker == null) {
            return false;
        }

        for (Element element : roundEnv.getElementsAnnotatedWith(marker)) {
            if (!(element instanceof TypeElement type)) {
                messager.printMessage(Diagnostic.Kind.ERROR,
                        "@GenerateGreeting chỉ áp dụng cho type.", element);
                continue;
            }

            if (type.getNestingKind() != NestingKind.TOP_LEVEL) {
                messager.printMessage(Diagnostic.Kind.ERROR,
                        "Ví dụ này chỉ hỗ trợ top-level type.", type);
                continue;
            }

            PackageElement packageElement =
                    processingEnv.getElementUtils().getPackageOf(type);
            String packageName = packageElement.isUnnamed()
                    ? ""
                    : packageElement.getQualifiedName().toString();

            String generatedSimpleName = type.getSimpleName() + "Greeting";
            String generatedName = packageName.isEmpty()
                    ? generatedSimpleName
                    : packageName + "." + generatedSimpleName;

            if (!generatedTypes.add(generatedName)) {
                messager.printMessage(Diagnostic.Kind.ERROR,
                        "Processor yêu cầu tạo output trùng: " + generatedName,
                        type);
                continue;
            }

            try {
                JavaFileObject source = processingEnv.getFiler()
                        .createSourceFile(generatedName, type);

                try (Writer writer = new OutputStreamWriter(
                        source.openOutputStream(), StandardCharsets.UTF_8)) {
                    if (!packageName.isEmpty()) {
                        writer.write("package " + packageName + ";\n\n");
                    }
                    writer.write("public final class " + generatedSimpleName + " {\n");
                    writer.write("    private " + generatedSimpleName + "() {}\n");
                    writer.write("    public static String sourceType() {\n");
                    writer.write("        return \"" + type.getQualifiedName() + "\";\n");
                    writer.write("    }\n");
                    writer.write("}\n");
                }

                String resourceName = "META-INF/greetings/"
                        + generatedName.replace('.', '/') + ".txt";
                FileObject resource = processingEnv.getFiler().createResource(
                        StandardLocation.CLASS_OUTPUT,
                        "",
                        resourceName,
                        type);

                try (Writer writer = new OutputStreamWriter(
                        resource.openOutputStream(), StandardCharsets.UTF_8)) {
                    writer.write(generatedName);
                    writer.write("\n");
                }
            } catch (FilerException e) {
                messager.printMessage(Diagnostic.Kind.ERROR,
                        "Không thể tạo output trùng hoặc không hợp lệ: "
                                + e.getMessage(),
                        type);
            } catch (IOException e) {
                messager.printMessage(Diagnostic.Kind.ERROR,
                        "Không thể ghi mã được sinh: " + e.getMessage(),
                        type);
            }
        }

        return true;
    }
}
```

Processor có một `TreeSet` để theo dõi tên type đã sinh trong lần chạy hiện tại. `TreeSet` cũng giữ thứ tự ổn định nếu sau này cần tổng hợp các tên output. `Filer` vẫn là lớp bảo vệ cuối cùng chống tạo trùng file; tập hợp trong processor chỉ giúp phát hiện sớm trường hợp lặp do logic của chính processor.

Trong ví dụ:

- `createSourceFile(...)` tạo `CustomerGreeting.java` trong `SOURCE_OUTPUT`.
- `createResource(...)` tạo resource tương ứng dưới `CLASS_OUTPUT/META-INF/greetings/...`.
- Writer được đóng bằng try-with-resources để compiler có thể nhận source ở round kế tiếp.
- `originatingElements` truyền `type` để công cụ build có thể theo dõi quan hệ input/output.
- `FilerException` được bắt riêng vì đây là lỗi thiết kế output; `IOException` xử lý lỗi ghi file khác.
- `processingOver()` chỉ dùng để hoàn tất/log; không cố sinh thêm source để chờ một round không tồn tại.

## 4. Vì sao xuất hiện FilerException?

`FilerException` là `IOException` đặc biệt, cho biết thao tác tạo file vi phạm hợp đồng của `Filer`. Các nguyên nhân thường gặp:

| Nguyên nhân | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Cùng một pathname được tạo nhiều lần trong một lần chạy | Hai element cùng yêu cầu sinh `demo.CustomerGreeting` | Dùng tên output duy nhất; kiểm tra tập tên đã sinh; xác định processor nào sở hữu type đó |
| Hai processor cùng sinh một type | Processor A và B đều tạo `demo.CustomerGreeting` | Thống nhất namespace/hợp đồng output hoặc chỉ để một processor sở hữu type |
| Cố sinh type trùng với input ban đầu | Source đầu vào đã có `demo.CustomerGreeting`, processor lại tạo tên đó | Đổi tên output hoặc dùng thiết kế subclass/decorator thay vì ghi đè class hiện hữu |
| Tạo source và class file cho cùng type/package | `createSourceFile` và `createClassFile` cùng tên | Chỉ chọn một hình thức output cho type đó |
| Tên type, package hoặc module không hợp lệ | Tên không canonical hoặc không suy ra được module đích | Dùng tên fully qualified hợp lệ và cấu hình module/output location rõ ràng |
| Ghi resource trùng đường dẫn | Hai lần gọi `createResource` cùng pathname | Tạo một resource tổng hợp duy nhất hoặc dùng tên resource phân biệt |

Trong một lần chạy annotation processing, một pathname chỉ được tạo một lần. Nếu file đã tồn tại trước lần gọi `create...` đầu tiên, nội dung cũ có thể bị xóa để tạo output mới; những lần tạo tiếp theo cùng pathname trong cùng lần chạy sẽ ném `FilerException`. Vì vậy, thư mục generated output nên do build quản lý và được làm sạch đúng cách. Không ghi source sinh ra trực tiếp vào `src/main/java` hoặc thư mục chứa source do lập trình viên quản lý.

Các source/class đầu vào được xem là đã tạo ở round 0 ảo. Processor không được dùng `Filer` để tạo lại source/class trùng với một input đó. Nếu muốn mở rộng class có sẵn, hãy cân nhắc sinh subclass, factory, adapter hoặc decorator; annotation processing không phải cơ chế ghi đè một class source tùy ý.

### Không dùng Filer để sửa file ngoài cơ chế compiler

Không nên tự tạo `Path` đến `build/generated/...` rồi ghi file bằng `Files.writeString`. Cách đó bỏ qua đăng ký input/output của compiler, không cung cấp originating elements và có thể làm round processing hoặc incremental build không nhận biết được file mới. Dùng `Filer` cho mọi source/class/resource thuộc kết quả annotation processing.

## 5. Dùng Messager để báo lỗi đúng vị trí

`ProcessingEnvironment.getMessager()` trả về `Messager`. Đây là API chuẩn để processor gửi error, warning, mandatory warning và note cho compiler/IDE. Không dùng `System.out.println` hoặc `System.err.println` làm kênh chẩn đoán chính vì công cụ có thể hiển thị diagnostic trong IDE, build server hoặc giao diện khác thay vì console.

Các loại diagnostic phổ biến:

| `Diagnostic.Kind` | Ý nghĩa |
| --- | --- |
| `ERROR` | Lỗi; đánh dấu compilation có lỗi |
| `WARNING` | Cảnh báo có thể bị cấu hình lint xử lý |
| `MANDATORY_WARNING` | Cảnh báo bắt buộc được báo |
| `NOTE` | Thông tin hỗ trợ người dùng |
| `OTHER` | Loại thông báo khác |

Thông báo có thể gắn với `Element` để IDE/compiler định vị declaration. Nếu lỗi nằm ở một annotation value cụ thể, dùng overload có `AnnotationMirror` và `AnnotationValue`:

```java
processingEnv.getMessager().printMessage(
        Diagnostic.Kind.ERROR,
        "timeout phải lớn hơn 0",
        element,
        annotationMirror,
        timeoutValue);
```

Location hint có thể không có hoặc chỉ gần đúng tùy compiler/tool. Dù vậy, gắn diagnostic vào element/annotation vẫn hữu ích hơn thông báo không có vị trí.

### Lỗi validation nên là diagnostic, không phải exception

Nếu người dùng viết annotation sai, processor nên báo lỗi rõ ràng rồi tiếp tục xử lý phần còn lại nếu có thể:

```java
if (timeout <= 0) {
    processingEnv.getMessager().printMessage(
            Diagnostic.Kind.ERROR,
            "timeout phải lớn hơn 0; giá trị hiện tại là " + timeout,
            element);
    continue;
}
```

`Messager` với `ERROR` làm compilation thất bại. Trong round kế tiếp, `RoundEnvironment.errorRaised()` cho biết round trước đã phát sinh lỗi. Processor có thể dừng sinh thêm source để tránh tạo ra mã dựa trên input không hợp lệ.

Chỉ để exception không được xử lý thoát khỏi `process(...)` khi thực sự không thể phục hồi hoặc báo lỗi theo cách có ý nghĩa. Theo hợp đồng `Processor`, exception không được bắt có thể khiến tool ngừng các processor đang hoạt động khác. Với lỗi validation thông thường, dùng `Messager`.

## 6. Xử lý processing rounds đúng cách

Một mẫu điều khiển `process(...)` an toàn thường kiểm tra hai trạng thái trước:

```java
@Override
public boolean process(
        Set<? extends TypeElement> annotations,
        RoundEnvironment roundEnv) {

    if (roundEnv.processingOver()) {
        // Chỉ tổng kết; không tạo source để chờ round kế tiếp.
        return false;
    }

    if (roundEnv.errorRaised()) {
        // Round trước đã có lỗi; tránh sinh thêm mã từ input lỗi.
        return false;
    }

    // Xử lý các annotation và root element của round hiện tại.
    return true;
}
```

`processingOver()` và `errorRaised()` không giống nhau:

- `processingOver() == true`: không có round tiếp theo. Đây là nơi phù hợp để ghi summary/resource tổng hợp cuối cùng nếu cần.
- `errorRaised() == true`: round trước có lỗi. Có thể vẫn còn round hiện tại, nhưng processor nên cân nhắc không sinh thêm output từ dữ liệu không hợp lệ.

Không được tạo source mới trong round cuối với kỳ vọng compiler sẽ xử lý source đó ở round sau. Nếu cần sinh source, hãy thực hiện trước khi `processingOver()` trở thành `true`.

### Tạo source file là điều kiện để mở round tiếp theo

Source/class file do `Filer` tạo được compiler xem xét ở round tiếp theo sau khi writer/output stream đóng. Resource phụ trợ không phải compilation unit nên không tự kích hoạt một round mới.

Nếu processor tạo source có annotation mà processor khác quan tâm, processor đó có thể nhận source ở round kế tiếp. Nếu source được sinh không chứa annotation mà processor nào hỗ trợ, nó vẫn được compiler biên dịch ở cuối quá trình nhưng không nhất thiết làm phát sinh thêm processing round.

## 7. Processor claiming và thứ tự giữa nhiều processor

`process(...)` trả về `boolean` để thông báo processor có claim tập annotation được truyền vào hay không:

- `true`: các annotation trong tập được xem là đã được processor xử lý; tool không tiếp tục tìm processor khác cho những annotation đã claim trong round đó.
- `false`: các annotation vẫn chưa được claim và có thể được processor khác xử lý.

Nếu processor chỉ làm kiểm tra bổ sung, không sở hữu việc xử lý annotation, thường nên trả về `false`. Nếu processor thực sự chịu trách nhiệm xử lý annotation và không muốn processor khác xử lý cùng annotation, trả về `true`.

Processor hỗ trợ wildcard `"*"` cần đặc biệt cẩn thận: nếu trả về `true`, nó claim mọi annotation, kể cả khi tập annotation rỗng. Một processor universal chỉ làm validation bổ sung nên trả về `false` để không ngăn các processor khác hoạt động.

### Không xây dựng phụ thuộc vào thứ tự chạy

Tool xác định processor nào được gọi dựa trên annotation hiện diện, annotation type processor hỗ trợ và kết quả claim. `-processor` giúp chỉ định danh sách processor cần chạy, nhưng không nên xem danh sách đó là một dependency graph đảm bảo processor A luôn nhìn thấy output của processor B trong cùng round.

Các quy tắc an toàn:

- Mỗi processor nên xử lý input độc lập và cho output nhất quán.
- Không dựa vào việc một processor khác đã ghi resource hay source trong cùng round.
- Nếu processor A sinh source cho processor B, hãy để source được đóng và xử lý ở round sau.
- Nếu hai processor có phụ thuộc chặt chẽ hoặc cần thứ tự bắt buộc, tách thành hai lần compile/stage rõ ràng hoặc hợp nhất logic vào một processor.
- Không để hai processor cùng sở hữu một output path hoặc fully qualified type name.

JDK API khuyến nghị processor có tính độc lập, nhất quán, giao hoán theo thứ tự input và không phụ thuộc sự hiện diện của output processor khác. Những đặc tính này giúp processor hoạt động tốt hơn với nhiều tool và build system.

## 8. Khai báo source version mà processor hỗ trợ

`@SupportedSourceVersion` hoặc `Processor.getSupportedSourceVersion()` khai báo phiên bản ngôn ngữ mới nhất mà processor hiểu. Trên JDK 27, có thể dùng `SourceVersion.RELEASE_27` nếu processor thực sự hỗ trợ các cấu trúc ngôn ngữ Java 27.

```java
@SupportedSourceVersion(SourceVersion.RELEASE_27)
public final class GreetingProcessor extends AbstractProcessor {
    // ...
}
```

Nếu processor chỉ hiểu cú pháp Java 21, hãy khai báo `RELEASE_21` thay vì quảng cáo hỗ trợ Java 27 một cách máy móc. Compiler có thể cảnh báo khi source version đang biên dịch mới hơn phiên bản processor hỗ trợ.

`SourceVersion.latestSupported()` trả về source version mới nhất được runtime hiện tại hỗ trợ đầy đủ. Có thể dùng khi processor được thiết kế để chạy theo source version của JDK đang thực thi, nhưng không nên dùng để che giấu việc processor chưa hiểu cú pháp hoặc quy tắc ngôn ngữ mới.

Một điểm cần phân biệt:

- `Processor.getSupportedSourceVersion()` là khả năng ngôn ngữ mà processor tuyên bố hỗ trợ.
- `ProcessingEnvironment.getSourceVersion()` là source version mà compilation hiện tại sử dụng; source/class được sinh phải tuân thủ phiên bản này.
- `javac --release 21` trên JDK 27 vẫn chạy processor trong runtime JDK 27, nhưng source được sinh phải tương thích với Java 21 nếu processor đọc `getSourceVersion()` và tạo mã theo môi trường biên dịch.

Ví dụ, nếu project đặt `--release 21`, đừng sinh record pattern hoặc API chỉ có từ Java 27 rồi kỳ vọng compiler chấp nhận. Processor nên sinh mã theo source level của compilation, không chỉ theo JDK chạy processor.

## 9. Cấu hình javac hiện hành và lựa chọn processor tường minh

Từ JDK 23, `javac` không còn tự động quét classpath để chạy mọi annotation processor khi người dùng không yêu cầu annotation processing. Cần cấu hình xử lý một cách tường minh. Đây là thay đổi bảo mật và tính xác định của build, không phải API preview.

Các tùy chọn chính trong JDK 27:

| Tùy chọn | Công dụng |
| --- | --- |
| `-processor A,B` | Chỉ định tên processor cần chạy; bỏ qua service discovery mặc định |
| `--processor-path` | Đường dẫn classpath chứa processor và dependency của nó |
| `--processor-module-path` | Module path dùng để tìm processor dạng module |
| `-proc:none` | Tắt annotation processing |
| `-proc:only` | Chỉ chạy annotation processing, không biên dịch source sau đó |
| `-proc:full` | Chạy annotation processing rồi biên dịch source ban đầu và source được sinh |
| `-s <dir>` | Chỉ định thư mục source được sinh |
| `-d <dir>` | Chỉ định thư mục class output; resource thường được đặt ở đây |
| `-XprintRounds` | In thông tin các processing round |
| `-XprintProcessorInfo` | In processor và annotation mà processor được yêu cầu xử lý |
| `-Xlint:processing` | Bật cảnh báo liên quan annotation processing |

Nếu chỉ truyền `--processor-path`, `javac` sẽ tìm các processor được đăng ký qua service provider file `META-INF/services/javax.annotation.processing.Processor` trên path đó. Điều này xác định vùng tìm kiếm, không phải allowlist chỉ có một processor. Khi muốn giới hạn chính xác processor được chạy, dùng `-processor` để nêu rõ class name.

Với processor dạng module, dùng `--processor-module-path`. Không đặt processor runtime dependency nhầm vào `--class-path` của source application; compiler phân biệt compilation environment với runtime environment dùng để chạy processor.

### Ví dụ compile có processor tường minh

Giả sử processor và annotation đã được đóng gói trong `build\\greeting-processor.jar`, source ứng dụng nằm trong `src\\app`, chạy trên Windows với JDK 27:

```powershell
javac --release 27 `
  -encoding UTF-8 `
  --class-path build\greeting-processor.jar `
  --processor-path build\greeting-processor.jar `
  -processor demo.GreetingProcessor `
  -proc:full `
  -s build\generated-sources `
  -d build\classes `
  -XprintRounds `
  -XprintProcessorInfo `
  -Xlint:processing `
  src\app\demo\Customer.java
```

Lệnh này chọn processor cụ thể, sinh source vào `build\\generated-sources`, class/resource vào `build\\classes`, đồng thời in log round và processor. Trong dự án thực tế, processor path phải chứa cả dependency runtime của processor. Với processor module, thay `--processor-path` bằng `--processor-module-path` theo cách đóng gói module.

Nếu dùng service discovery, jar processor cần có file `META-INF/services/javax.annotation.processing.Processor` liệt kê tên processor, mỗi dòng một class name. Khi đó có thể cấu hình `--processor-path` và không dùng `-processor`; nhưng cần hiểu rằng mọi processor được đăng ký và phát hiện trên path có thể được chạy nếu annotation phù hợp.

## 10. Tách bước sinh mã và bước biên dịch để kiểm tra

`-proc:only` hữu ích khi muốn xem processor sinh ra gì trước khi compile:

```powershell
javac --release 27 `
  -encoding UTF-8 `
  --class-path build\greeting-processor.jar `
  --processor-path build\greeting-processor.jar `
  -processor demo.GreetingProcessor `
  -proc:only `
  -s build\generated-sources `
  -d build\classes `
  -XprintRounds `
  -XprintProcessorInfo `
  src\app\demo\Customer.java
```

Sau bước này, kiểm tra source/resource được sinh. `-proc:only` không thực hiện bước compile cuối cho toàn bộ source ban đầu và source được sinh. Để xác minh source sinh ra hợp lệ, hãy chạy một bước compile riêng với `-proc:none`, đưa cả source ban đầu và generated source vào danh sách đầu vào. Hoặc dùng `-proc:full` ngay từ đầu để javac tự biên dịch cả hai.

Ví dụ compile tách biệt sau khi đã có generated source:

```powershell
javac --release 27 `
  -encoding UTF-8 `
  -proc:none `
  -d build\classes `
  src\app\demo\Customer.java `
  build\generated-sources\demo\CustomerGreeting.java
```

`-proc:none` ở bước này ngăn processor chạy lần nữa khi mục tiêu chỉ là kiểm tra khả năng biên dịch của source được sinh. Trong dự án có nhiều generated source, build tool nên đưa toàn bộ source output vào compilation input thay vì chỉ liệt kê một file ví dụ.

## 11. Kiểm tra output có thể tái lập

Một processor tốt nên tạo cùng output từ cùng input, processor artifact, option và source version. JDK `Processor` contract cũng khuyến nghị tính consistency: xử lý cùng input tạo cùng output.

Quy trình kiểm tra reproducibility:

1. **Cố định môi trường:** ghi lại vendor/build JDK 27, `--release`, encoding, processor JAR và dependency version.
2. **Làm sạch output:** tạo hai thư mục build độc lập, ví dụ `build\\run-a` và `build\\run-b`; không dùng lại generated source từ lần trước.
3. **Giữ input giống nhau:** dùng cùng source tree, dữ liệu, processor options và thứ tự file cấu hình.
4. **Chạy generation hai lần:** mỗi lần ghi source/resource vào output directory riêng.
5. **So sánh cây file:** so sánh relative path, số lượng file và checksum nội dung; bỏ qua metadata của filesystem như modified time nếu không phải output nghiệp vụ.
6. **Compile output:** biên dịch source sinh ra cùng source ban đầu, rồi chạy test kiểm tra hành vi.
7. **Kiểm tra incremental:** sửa/xóa input, chạy incremental build và so sánh kết quả với clean build để phát hiện output cũ không được dọn hoặc dependency bị thiếu.
8. **Kiểm tra lỗi:** có fixture cho annotation sai, tên output trùng, source version không hỗ trợ và module không xác định được.

### Những nguyên nhân thường làm output không xác định

- Duyệt `Set` hoặc `Map` rồi ghi output mà không sắp xếp thứ tự.
- Sinh tên file hoặc nội dung dựa trên timestamp, UUID ngẫu nhiên, absolute path, username hoặc hostname.
- Dùng charset mặc định của hệ điều hành thay vì UTF-8.
- Dùng line separator phụ thuộc OS trong nội dung mà test so sánh byte-for-byte.
- Phụ thuộc thứ tự chạy của processor khác hoặc thứ tự discovery service provider.
- Dùng dữ liệu global/static tồn tại giữa các lần chạy processor.
- Không truyền originating elements khiến build tool incremental khó xác định dependency.
- Giữ generated output cũ giữa các lần chạy và vô tình compile file không còn được sinh.

Trong processor, nên sắp xếp element theo qualified name trước khi tạo output tổng hợp; dùng `TreeMap`/`TreeSet` khi cần thứ tự ổn định; ghi encoding và newline tường minh; không đưa thông tin máy chạy vào source/resource trừ khi đó là yêu cầu sản phẩm.

## 12. Kiểm thử diagnostic và lỗi processor

Không chỉ kiểm tra build thành công. Cần kiểm tra cả cách processor thất bại:

| Test case | Kết quả mong đợi |
| --- | --- |
| Annotation hợp lệ | Source/resource đúng tên, nội dung ổn định; compile thành công |
| Annotation có giá trị không hợp lệ | `Messager` báo `ERROR` gắn với element/value; javac trả exit code khác 0 |
| Hai input sinh cùng FQCN | Processor phát hiện collision hoặc báo `FilerException` rõ ràng; không âm thầm ghi đè |
| Processor sinh trùng file trong cùng run | `FilerException` được chuyển thành diagnostic có ngữ cảnh |
| Processor nhận source sinh ở round sau | Processor nhìn thấy root element mới ở round kế tiếp nếu annotation phù hợp |
| Round cuối | `processingOver()` là true; không cố sinh source cần round tiếp theo |
| Round trước có lỗi | `errorRaised()` là true ở round sau; processor không tạo thêm mã từ input lỗi |
| Source version mới hơn processor hỗ trợ | Compiler cảnh báo/processor xử lý theo chính sách hỗ trợ được khai báo |
| Không bật annotation processing | Processor không được chạy; compile bình thường nếu source không phụ thuộc generated type |
| Clean build và incremental build | Cùng tập output và nội dung sau khi tính đến input hiện tại |

Đối với diagnostic, nên kiểm tra loại (`ERROR`, `WARNING`), nội dung chính, file/element được gắn và exit code của compiler. Không nên so sánh nguyên văn toàn bộ chuỗi diagnostic nếu toolchain có thể thêm prefix hoặc vị trí hiển thị khác nhau.

## 13. Các lỗi thiết kế thường gặp

- **Sinh output không có tên ổn định:** cùng input nhưng tên class thay đổi theo thứ tự duyệt hoặc timestamp.
- **Sinh lại cùng file ở mọi round:** processor không phân biệt input đã xử lý, gây `FilerException`.
- **Tạo source trong round cuối:** source không còn round tiếp theo để được processor khác xử lý.
- **Ghi file trực tiếp vào source tree:** compiler không quản lý output và build incremental khó làm sạch.
- **Bỏ qua originating elements:** giảm khả năng build tool xác định quan hệ input/output.
- **Trả về `true` không đúng:** vô tình claim annotation khiến processor khác không được xử lý.
- **Dùng wildcard `"*"` rồi claim tất cả:** ngăn các processor validation khác nhận annotation.
- **Ném exception cho lỗi annotation thông thường:** diagnostic thiếu vị trí và có thể ngắt processor khác.
- **Khai báo source version quá cao hoặc quá thấp:** compiler đưa cảnh báo không cần thiết hoặc processor tuyên bố hỗ trợ cú pháp mà nó chưa hiểu.
- **Phụ thuộc processor order:** build chạy khác tool hoặc khác classpath có thể sinh kết quả khác.
- **Không test generated source như source bình thường:** processor chạy thành công nhưng source được sinh có thể sai cú pháp, sai type hoặc thiếu dependency.

## 14. Trạng thái và thay đổi mặc định theo phiên bản

Annotation Processing API ổn định từ Java 6. Các interface `Processor`, `AbstractProcessor`, `Filer`, `Messager`, `RoundEnvironment`, `ProcessingEnvironment` và `SourceVersion` trong JDK 27 không phải preview hoặc incubator.

Thay đổi vận hành đáng chú ý:

| Phiên bản | Hành vi `javac` |
| --- | --- |
| JDK 22 trở về trước | Mặc định có thể tự quét classpath và chạy processor được phát hiện nếu không tắt bằng `-proc:none` |
| JDK 23 trở lên | Annotation processing cần cấu hình hoặc yêu cầu tường minh; nếu không, mặc định không chạy processor |
| JDK 27 | Dùng `-processor`, `--processor-path`, `--processor-module-path`, `-proc:only`, `-proc:full` để điều khiển rõ ràng |

Đổi mặc định từ JDK 23 giúp build không vô tình thực thi processor được kéo vào classpath bởi dependency ngoài dự kiến. Processor là mã Java chạy trong tiến trình compiler, vì vậy cần xem processor JAR như một thành phần thực thi của build: pin version, kiểm tra nguồn cung cấp và chỉ bật processor mà dự án chủ đích sử dụng.

Không nhầm `-proc:full` với allowlist. `-proc:full` yêu cầu chạy annotation processing và compile; nếu không chỉ định processor cụ thể, compiler có thể dùng service discovery trên processor path. Để giới hạn chính xác processor, dùng `-processor` với tên class đã được duyệt.

## Tài liệu tham khảo

- [Oracle Java SE 27 — Processor](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Processor.html)
- [Oracle Java SE 27 — Filer](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Filer.html)
- [Oracle Java SE 27 — FilerException](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/FilerException.html)
- [Oracle Java SE 27 — Messager](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Messager.html)
- [Oracle Java SE 27 — RoundEnvironment](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html)
- [Oracle Java SE 27 — ProcessingEnvironment](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html)
- [Oracle Java SE 27 — SourceVersion](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/lang/model/SourceVersion.html)
- [Oracle JDK 27 — The `javac` Command, Annotation Processing](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Oracle JDK 23 Release Notes — Annotation processing in `javac` disabled by default](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html)
- [Inside Java — JDK 23 changes the default annotation processing policy](https://inside.java/2024/06/18/quality-heads-up/)
