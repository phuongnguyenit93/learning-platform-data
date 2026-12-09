# Annotation processor và sinh mã ở thời điểm biên dịch

Annotation trong Java lưu metadata trên class, method, field, parameter hoặc kiểu dữ liệu. Metadata chỉ có ý nghĩa khi một thành phần khác đọc và diễn giải nó. Một trong những thành phần đó là **annotation processor**: chương trình chạy trong quá trình biên dịch, đọc annotation và mô hình source do compiler cung cấp, sau đó có thể kiểm tra quy tắc, báo lỗi hoặc sinh thêm source code và resource.

Ví dụ, người viết gắn @GenerateBuilder lên một class. Annotation không tự tạo builder. Annotation processor đọc class đó, kiểm tra cấu trúc và sinh một class Builder tương ứng. Compiler sau đó có thể biên dịch source được sinh cùng với source ban đầu.

Đây là cách dùng metadata để mô tả ý định ở dạng khai báo, còn công cụ build thực hiện phần xử lý lặp lại. Muốn thiết kế đúng, cần phân biệt annotation với processor, thời điểm xử lý với thời điểm chạy ứng dụng, mô hình source với Java Reflection và source được sinh với hành vi runtime.

## 1. Annotation processor làm gì?

Annotation processor là một thành phần Java được compiler gọi trong quá trình annotation processing. Processor có thể:

- Tìm các phần tử source được gắn annotation.
- Đọc tên, kiểu, modifier, method, field và các annotation liên quan.
- Kiểm tra quy ước hoặc ràng buộc ở thời điểm biên dịch.
- Phát diagnostic warning hoặc error gắn với phần tử source.
- Sinh Java source, class file hoặc resource thông qua API được cung cấp.
- Tham gia nhiều processing round khi source mới được sinh ra.

Ví dụ, annotation:

~~~java
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateMetadata {
}
~~~

được dùng trên class:

~~~java
@GenerateMetadata
public class Customer {
}
~~~

Processor có thể đọc metadata này và sinh thêm:

~~~java
public final class CustomerMetadata {
    public static final String TYPE_NAME = "example.Customer";

    private CustomerMetadata() {
    }
}
~~~

CustomerMetadata là source mới được tạo trong build. Compiler có thể biên dịch nó thành bytecode và ứng dụng có thể gọi class đó khi chạy.

Cần phân biệt ba thành phần:

| Thành phần | Vai trò |
|---|---|
| Annotation | Đánh dấu phần tử và lưu metadata |
| Annotation processor | Đọc metadata, kiểm tra hoặc sinh file trong quá trình biên dịch |
| Generated code | Source hoặc resource được tạo; có thể được compiler biên dịch và chương trình sử dụng sau đó |

Annotation không tự chạy processor. Build tool hoặc compiler phải được cấu hình để phát hiện và kích hoạt processor.

## 2. Annotation processing diễn ra ở thời điểm biên dịch

Luồng tổng quát:

~~~text
Java source + annotations
          |
          v
        javac
          |
          v
  Annotation processing
          |
          v
   Annotation processor
       /          \
      v            v
Validation      Generated source
      |            |
      v            v
Diagnostic     Processing round tiếp
                   |
                   v
             Compile source
                   |
                   v
              Bytecode
                   |
                   v
             Runtime program
~~~

Processor chạy trong build process. Nó không cần đợi ứng dụng khởi động và không phải là một phần của request runtime thông thường.

Ví dụ, nếu processor phát hiện một method được đánh dấu @Route nhưng thiếu path hợp lệ, nó có thể phát lỗi compile. Nếu processor sinh một class registry, class đó được biên dịch và có thể được ứng dụng gọi khi chạy.

### 2.1. Compile-time và runtime khác nhau

| Khía cạnh | Annotation processing | Runtime Reflection |
|---|---|---|
| Thời điểm | Khi biên dịch | Khi ứng dụng đang chạy |
| Đầu vào | Source model và annotation metadata | Class metadata đã được nạp |
| API chính | javax.annotation.processing, javax.lang.model | java.lang.reflect, java.lang.annotation |
| Có thể sinh source | Có, qua Filer | Không thuộc cơ chế Reflection thông thường |
| Có thể báo lỗi compile | Có | Không; chỉ có thể báo lỗi khi chạy |
| Retention cần thiết | SOURCE, CLASS hoặc RUNTIME tùy cách processor đọc source | Thông thường cần RUNTIME |
| Kết quả thường gặp | Generated source/resource, diagnostic | Đọc metadata và thực hiện logic runtime |

Processor thường đọc annotation từ source model nên annotation có thể dùng RetentionPolicy.SOURCE. Không cần giữ annotation trong bytecode nếu không có thành phần runtime nào cần đọc nó.

### 2.2. Generated source được compiler xử lý tiếp

Source do processor tạo ra không tự động trở thành bytecode ngay tại thời điểm ghi file. Compiler có thể đưa source đó vào processing round tiếp theo, rồi phân tích và biên dịch theo pipeline của nó.

Nếu processor sinh source có lỗi cú pháp hoặc tham chiếu kiểu không tồn tại, build vẫn thất bại. Sinh file thành công không đồng nghĩa mã sinh ra hợp lệ.

## 3. Định nghĩa annotation làm đầu vào cho processor

Một annotation dành cho code generation thường mô tả rõ vị trí được phép dùng và retention:

~~~java
package example;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.SOURCE)
public @interface GenerateMetadata {
    String category() default "GENERAL";
}
~~~

Sử dụng:

~~~java
package example;

@GenerateMetadata(category = "CUSTOMER")
public class Customer {
    private String id;
    private String displayName;
}
~~~

Annotation này có hai phần:

- Target TYPE: chỉ cho phép gắn vào kiểu khai báo như class, interface, enum, record hoặc annotation type theo quy tắc Java.
- Retention SOURCE: metadata phục vụ xử lý source và không cần tồn tại như runtime annotation trong class file.

Element category cung cấp thông tin bổ sung. Processor có thể đọc giá trị này để sinh constant hoặc kiểm tra quy ước.

### 3.1. Annotation element phải dùng kiểu hợp lệ

Annotation element có thể là kiểu nguyên thủy, String, Class, enum, annotation hoặc mảng của các kiểu được phép. Không thể khai báo tùy ý một List hay object nghiệp vụ.

Ví dụ hợp lệ:

~~~java
public @interface GenerateAdapter {
    Class<?> target();
    String[] interfaces() default {};
    boolean immutable() default false;
}
~~~

Processor cần xử lý cả giá trị tường minh lẫn default. Nếu chỉ đọc những element người dùng viết ra, nó có thể bỏ sót giá trị mặc định. Với mô hình annotation, API Elements cung cấp cách lấy giá trị element bao gồm default thông qua AnnotationMirror.

### 3.2. Metadata nên ổn định và có ý nghĩa rõ

Annotation phù hợp để khai báo những thông tin gắn với source code và tương đối ổn định như:

- Kiểu cần sinh builder hoặc adapter.
- Method cần đăng ký trong registry.
- DTO cần sinh mapper.
- Interface cần kiểm tra quy tắc triển khai.
- Trường cần ánh xạ sang schema.
- API cần sinh metamodel hoặc metadata.

Không nên nhúng dữ liệu động thay đổi theo từng request, secret hoặc danh sách nghiệp vụ lớn vào annotation. Những dữ liệu đó thường phù hợp với cấu hình runtime hoặc database hơn.

## 4. Java language model: processor đọc source như thế nào?

Annotation processor không cần nạp class source bằng Reflection. Compiler cung cấp mô hình ngôn ngữ để processor đọc cấu trúc source, kể cả khi class đó chưa được biên dịch thành bytecode.

API quan trọng nằm trong package javax.lang.model và javax.lang.model.element.

| Kiểu | Đại diện cho |
|---|---|
| Element | Một phần tử trong mô hình source |
| TypeElement | Class, interface, enum, record hoặc annotation type |
| ExecutableElement | Method hoặc constructor |
| VariableElement | Field, parameter, local variable hoặc enum constant |
| TypeParameterElement | Khai báo generic type parameter |
| PackageElement | Package |
| ModuleElement | Module |
| TypeMirror | Một kiểu dữ liệu được tham chiếu |
| AnnotationMirror | Một annotation instance trong mô hình source |
| AnnotationValue | Một giá trị element của annotation |

### 4.1. Element mô tả khai báo, TypeMirror mô tả kiểu

Ví dụ:

~~~java
public class OrderService {
    private OrderRepository repository;

    public Order find(String id) {
        return repository.findById(id);
    }
}
~~~

Processor có thể nhận TypeElement đại diện OrderService. Khi duyệt các enclosed elements:

- Field repository là VariableElement.
- Method find là ExecutableElement.
- Kiểu của field repository được biểu diễn bằng TypeMirror.
- Parameter id cũng là VariableElement.

Sự phân biệt này quan trọng: Element trả lời “đây là khai báo nào?”, còn TypeMirror trả lời “kiểu của khai báo này là gì?”.

### 4.2. Elements và Types hỗ trợ truy vấn mô hình

ProcessingEnvironment cung cấp các tiện ích:

- Elements: tìm type/package, lấy tên đầy đủ, đọc quan hệ phần tử và giá trị annotation.
- Types: kiểm tra assignability, subtype, erasure, generic type và so sánh kiểu.
- Filer: tạo source, class hoặc resource.
- Messager: phát diagnostic.
- Options: đọc tham số processor được cấu hình từ build.

Nên dùng language model thay vì Class.forName hoặc Reflection để phân tích source. Class có thể chưa tồn tại dưới dạng bytecode; Reflection cũng không giữ đầy đủ thông tin source cần cho chẩn đoán và code generation.

### 4.3. Không giả định mọi TypeMirror đều là DeclaredType

Một kiểu có thể là primitive, array, type variable, wildcard, declared type hoặc error type. Processor xử lý generic và type phức tạp cần xét kind của TypeMirror trước khi ép kiểu.

Ví dụ, field List<String> có declared type với type argument String; field T trong class generic có thể là type variable. Nếu processor chỉ xử lý declared type và bỏ qua các dạng khác, nó cần báo lỗi rõ hoặc định nghĩa giới hạn hỗ trợ.

## 5. AbstractProcessor và vòng đời process()

Một processor thường kế thừa AbstractProcessor:

~~~java
@SupportedAnnotationTypes("example.GenerateMetadata")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class GenerateMetadataProcessor
        extends AbstractProcessor {

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        // Inspect annotated elements and optionally generate files.
        return true;
    }
}
~~~

Hai meta-annotation thường dùng:

- @SupportedAnnotationTypes: khai báo tên annotation mà processor quan tâm.
- @SupportedSourceVersion: khai báo phiên bản source Java processor hỗ trợ.

Có thể override các phương thức tương ứng nếu cần cấu hình động.

### 5.1. Tham số process()

process nhận:

- Set<TypeElement> annotations: các annotation type được phát hiện trong round hiện tại và phù hợp với processor.
- RoundEnvironment: thông tin về vòng xử lý, các phần tử được annotation và trạng thái kết thúc round.

Giá trị trả về boolean thể hiện processor có claim các annotation type đã xử lý hay không:

- true: processor tuyên bố đã xử lý các annotation type đó; compiler không cần chuyển chúng cho các processor khác theo cơ chế tiếp tục xử lý.
- false: processor không claim; processor khác có thể tiếp tục xử lý cùng annotation.

Nếu nhiều processor cần phối hợp trên cùng annotation, cần cân nhắc thứ tự, quyền claim và hợp đồng chia sẻ. Không nên trả true một cách tùy tiện nếu processor không thực sự xử lý loại annotation đó.

### 5.2. processingOver và errorRaised

RoundEnvironment có các thông tin:

- processingOver(): cho biết đây có phải round cuối cùng hay không.
- errorRaised(): cho biết round trước đã phát sinh lỗi hay chưa.

Processor có thể dùng chúng để tránh sinh source mới khi processing đã kết thúc hoặc khi build đã có lỗi. Các xử lý tổng hợp cuối cùng có thể cần thực hiện khi processingOver là true, nhưng không nên tiếp tục tạo source để chờ thêm round sau khi compiler đã ở vòng cuối.

### 5.3. Nhiều processing rounds

Một processor có thể sinh source mới. Source đó có thể chứa annotation mà processor hoặc processor khác quan tâm. Compiler có thể bắt đầu round tiếp theo để xử lý các phần tử mới.

Ví dụ:

1. Round 1: processor đọc @GenerateMetadata trên Customer.
2. Processor sinh CustomerMetadata.java.
3. Compiler nhận source mới.
4. Round tiếp theo: các processor có thể đọc metadata trên source mới.
5. Khi không còn source mới, compiler chạy round cuối.

Processor cần tránh sinh cùng một file nhiều lần. Filer sẽ phát hiện nhiều trường hợp tạo file trùng và ném FilerException.

## 6. Sinh file bằng Filer

Filer là API chuẩn để annotation processor tạo source file, class file hoặc resource. Không nên tự ghi vào thư mục source của người dùng bằng FileWriter hoặc thao tác filesystem tùy ý, vì điều đó bỏ qua cơ chế quản lý output của compiler và build tool.

Ví dụ processor tối giản sinh metadata class cho một top-level type:

~~~java
package example.processor;

import example.GenerateMetadata;

import java.io.IOException;
import java.io.Writer;
import java.util.Set;

import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.annotation.processing.SupportedSourceVersion;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.NestingKind;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.JavaFileObject;

@SupportedAnnotationTypes("example.GenerateMetadata")
@SupportedSourceVersion(SourceVersion.RELEASE_17)
public final class GenerateMetadataProcessor
        extends AbstractProcessor {

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        if (roundEnv.processingOver()) {
            return true;
        }

        for (Element element :
                roundEnv.getElementsAnnotatedWith(
                    GenerateMetadata.class)) {

            if (!(element instanceof TypeElement type)
                    || type.getNestingKind() != NestingKind.TOP_LEVEL) {
                processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.ERROR,
                    "@GenerateMetadata chỉ hỗ trợ top-level type.",
                    element
                );
                continue;
            }

            String packageName = processingEnv
                .getElementUtils()
                .getPackageOf(type)
                .getQualifiedName()
                .toString();

            String generatedSimpleName =
                type.getSimpleName() + "Metadata";

            String generatedName = packageName.isEmpty()
                ? generatedSimpleName
                : packageName + "." + generatedSimpleName;

            try {
                JavaFileObject file =
                    processingEnv.getFiler()
                        .createSourceFile(generatedName, type);

                try (Writer writer = file.openWriter()) {
                    if (!packageName.isEmpty()) {
                        writer.write("package " + packageName + ";\n\n");
                    }

                    writer.write("public final class "
                        + generatedSimpleName + " {\n");

                    writer.write("    public static final String TYPE_NAME = \""
                        + escapeJavaString(type.getQualifiedName().toString())
                        + "\";\n");

                    writer.write("    private " + generatedSimpleName
                        + "() {}\n");

                    writer.write("}\n");
                }
            } catch (IOException exception) {
                processingEnv.getMessager().printMessage(
                    Diagnostic.Kind.ERROR,
                    "Không thể sinh " + generatedName
                        + ": " + exception.getMessage(),
                    element
                );
            }
        }

        return true;
    }

    private static String escapeJavaString(String value) {
        return value
            .replace("\\", "\\\\")
            .replace("\"", "\\\"");
    }
}
~~~

Ví dụ tập trung vào cơ chế chính; processor sản phẩm thực tế còn cần kiểm tra package, nested type, tên generated file, annotation value, generic type, collision và tính tương thích build.

### 6.1. createSourceFile và originating elements

createSourceFile nhận tên đầy đủ của class cần tạo và có thể nhận originating elements để chỉ ra những source đã tạo nên file đó.

Thông tin originating element hữu ích cho build tool, incremental compilation và diagnostic. Nếu generated file phụ thuộc vào nhiều source, cần truyền đầy đủ các nguồn liên quan khi API cho phép.

Không nên sinh một class có cùng tên với source hiện có hoặc file đã được processor khác tạo. Filer có thể báo FilerException khi file đã tồn tại trong cùng lần processing.

### 6.2. Generated source nằm trong output của build

Build tool thường đặt source được sinh vào một thư mục riêng như generated-sources/annotations hoặc thư mục tương ứng theo cấu hình. Tên và vị trí cụ thể phụ thuộc compiler và build tool.

Không nên chỉnh sửa generated source bằng tay. Khi build lại, file có thể được sinh lại và ghi đè. Nếu cần thay đổi logic, hãy sửa annotation, processor hoặc source đầu vào.

### 6.3. Sinh resource ngoài Java source

Processor có thể dùng Filer.createResource để tạo resource như metadata, registry hoặc file cấu hình cho bước build tiếp theo.

Resource cũng cần tên và vị trí ổn định. Processor phải tránh ghi trùng, kiểm soát encoding và xác định ai sở hữu file được sinh.

## 7. Báo lỗi và cảnh báo bằng Messager

Processor có thể phát diagnostic gắn với phần tử source:

~~~java
processingEnv.getMessager().printMessage(
    Diagnostic.Kind.ERROR,
    "Tên type phải kết thúc bằng Entity",
    element
);
~~~

Một số mức diagnostic:

- NOTE: thông tin.
- WARNING: cảnh báo có thể tiếp tục build.
- MANDATORY_WARNING: cảnh báo bắt buộc theo quy tắc compiler.
- ERROR: lỗi làm compilation thất bại.

Có thể gắn diagnostic với Element, AnnotationMirror hoặc AnnotationValue để compiler và IDE hiển thị vị trí chính xác hơn.

### 7.1. Validation ở compile-time

Ví dụ annotation yêu cầu class có constructor không tham số:

~~~java
public @interface RegisterHandler {
}
~~~

Processor có thể kiểm tra:

- Phần tử được gắn annotation có phải class phù hợp không.
- Class có abstract hay không.
- Constructor có thể truy cập được không.
- Có constructor không tham số hay không.
- Class có implement interface bắt buộc không.

Nếu không đạt, processor báo lỗi tại class hoặc annotation thay vì đợi ứng dụng chạy rồi mới gặp lỗi khởi tạo.

### 7.2. Diagnostic cần chỉ rõ cách sửa

Thông báo như "Invalid annotation" quá chung. Tốt hơn:

~~~text
@RegisterHandler yêu cầu class triển khai Handler<Order>.
Tìm thấy: Handler<Customer>.
Vị trí: OrderHandler.java, dòng khai báo class.
~~~

Diagnostic tốt nên nói:

- Phần tử nào sai.
- Điều kiện nào không thỏa.
- Giá trị hoặc kiểu đang có.
- Điều kiện mong đợi.
- Cách sửa có thể thực hiện.

## 8. Đọc annotation value và giá trị mặc định

Processor có thể đọc annotation qua Element API hoặc AnnotationMirror. Với xử lý source tổng quát, AnnotationMirror thường giúp tránh phụ thuộc vào việc nạp class annotation.

Ví dụ khái niệm:

~~~java
for (AnnotationMirror mirror : element.getAnnotationMirrors()) {
    Map<? extends ExecutableElement, ? extends AnnotationValue> values =
        processingEnv.getElementUtils()
            .getElementValuesWithDefaults(mirror);

    // Inspect annotation type and all element values.
}
~~~

getElementValuesWithDefaults trả về cả giá trị mặc định. Nếu chỉ dùng mirror.getElementValues(), map có thể chỉ chứa các giá trị được khai báo tường minh.

Đối với annotation element có kiểu Class, giá trị trong mô hình source có thể được biểu diễn dưới dạng TypeMirror thay vì một java.lang.Class đã nạp. Điều này cho phép processor xử lý kiểu chưa được biên dịch.

### 8.1. Đọc nested annotation và array

Annotation element có thể chứa annotation khác hoặc mảng. Processor cần duyệt AnnotationValue tương ứng và xử lý theo loại giá trị. Không nên ép mọi giá trị về String.

Ví dụ:

~~~java
public @interface Mapping {
    FieldMapping[] fields();
}

public @interface FieldMapping {
    String source();
    String target();
}
~~~

Processor sinh mapper từ Mapping cần đọc từng FieldMapping, kiểm tra source và target, sau đó sinh code tương ứng.

### 8.2. Kiểm tra kiểu bằng TypeMirror

Nếu annotation khai báo Class<?> handler(), processor có thể so sánh TypeMirror với interface Handler qua Types.isAssignable hoặc kiểm tra subtype. Cách này phù hợp hơn việc gọi Class.forName vì type có thể chưa được load trong runtime classpath.

## 9. Đăng ký và cấu hình processor trong build

Processor chỉ chạy khi compiler hoặc build tool biết cách tìm và kích hoạt nó. Việc có annotation và class processor trong repository không tự đảm bảo processor sẽ được gọi.

### 9.1. Đăng ký qua service provider

Một processor có thể được đăng ký bằng file:

~~~text
META-INF/services/javax.annotation.processing.Processor
~~~

Nội dung file chứa tên đầy đủ processor:

~~~text
example.processor.GenerateMetadataProcessor
~~~

Cơ chế service loading cho phép compiler hoặc build tool phát hiện processor từ processor path nếu cấu hình hỗ trợ.

### 9.2. Cấu hình tường minh

Có thể chỉ định processor và đường dẫn bằng tùy chọn compiler, ví dụ:

~~~bash
javac \
  -processorpath processor.jar:annotation-api.jar \
  -processor example.processor.GenerateMetadataProcessor \
  -d build/classes \
  -s build/generated-sources \
  src/main/java/example/Customer.java
~~~

Ví dụ trên minh họa ý tưởng; dấu phân cách classpath khác nhau giữa hệ điều hành và build tool. Annotation API phải có mặt ở nơi processor và source compile có thể truy cập theo cấu hình tương ứng.

Cấu hình tường minh giúp kiểm soát processor nào được phép chạy. Điều này cũng hữu ích trong build bảo mật và build tái lập.

### 9.3. Tách artifact annotation và processor

Một cách tổ chức phổ biến:

~~~text
annotation-api/
  src/main/java/example/GenerateMetadata.java

metadata-processor/
  src/main/java/example/processor/GenerateMetadataProcessor.java
  src/main/resources/META-INF/services/...

application/
  src/main/java/example/Customer.java
~~~

Ứng dụng phụ thuộc annotation API ở compile time. Build cấu hình processor artifact trong annotation processor path hoặc cơ chế tương ứng của công cụ.

Việc tách module giúp:

- Annotation nhẹ, không kéo theo toàn bộ processor.
- Ứng dụng runtime không cần processor nếu chỉ dùng generated code.
- Processor có thể được kiểm thử riêng.
- Version của API và processor được quản lý rõ.

### 9.4. Processor path và application classpath khác nhau

Processor là code chạy trong build process. Các dependency của processor cần có trên processor path. Các type mà source ứng dụng tham chiếu cần có trên compile classpath hoặc module path.

Nhầm hai đường dẫn này có thể tạo lỗi "processor not found", lỗi thiếu class khi processor khởi tạo hoặc lỗi source không tìm thấy annotation type.

Cấu hình cụ thể tùy Maven, Gradle, javac và phiên bản JDK. Nên dùng cơ chế annotation processor chuyên biệt của build tool thay vì đưa mọi processor vào classpath ứng dụng một cách không kiểm soát.

## 10. Processor và incremental compilation

Trong dự án lớn, biên dịch lại toàn bộ source mỗi khi một file thay đổi có thể tốn thời gian. Build tool có thể hỗ trợ incremental annotation processing nếu processor mô tả đúng quan hệ giữa input và generated output.

Hai dạng phụ thuộc thường được phân biệt:

- **Isolating processor:** output của một phần tử được sinh từ một phần tử input cụ thể.
- **Aggregating processor:** output tổng hợp phụ thuộc vào nhiều phần tử input, chẳng hạn registry chứa tất cả class có annotation.

Ví dụ:

- Sinh CustomerMetadata chỉ từ Customer: có thể là isolating.
- Sinh AllRoutesRegistry từ tất cả class có @Route: thường là aggregating.

Đây là phân loại mà build tool có thể yêu cầu để biết file nào cần sinh lại khi input thay đổi. Chi tiết khai báo incremental processor phụ thuộc build tool; không phải annotation processing API nào cũng tự suy ra chính xác dependency.

### 10.1. Originating elements phải chính xác

Nếu processor sinh một file từ Customer nhưng không ghi nhận Customer là originating element, build tool có thể không biết file nào cần xóa hoặc tạo lại khi Customer đổi.

Nếu file tổng hợp phụ thuộc nhiều class mà processor chỉ ghi một origin, incremental build có thể giữ kết quả cũ hoặc bỏ sót cập nhật.

### 10.2. Tránh đọc toàn bộ classpath ngoài hợp đồng

Processor aggregating có thể cần tìm nhiều phần tử trong compilation round. Tuy nhiên, quét file hệ thống hoặc đọc trạng thái ngoài build mà không khai báo dependency sẽ làm incremental build khó tin cậy.

Hãy dùng language model và round environment làm nguồn đầu vào chính, ghi rõ option và dependency được hỗ trợ.

## 11. Tính xác định và khả năng tái lập của code generation

Một processor tốt nên sinh cùng output khi nhận cùng source, annotation, processor version, compiler options và môi trường được hỗ trợ.

Nếu processor lấy thời gian hiện tại, số ngẫu nhiên, thứ tự duyệt không ổn định hoặc dữ liệu ngoài không được kiểm soát, generated source có thể khác giữa hai lần build dù source không đổi.

### 11.1. Sắp xếp đầu vào trước khi sinh registry

Giả sử processor sinh danh sách route từ nhiều class. Thứ tự phần tử trong Set hoặc kết quả duyệt không nên được giả định là ổn định. Nếu output phải tái lập, hãy sắp xếp theo tên đầy đủ hoặc một khóa xác định trước khi ghi file.

### 11.2. Không ghi timestamp tùy tiện

Timestamp trong generated source khiến nội dung thay đổi ở mọi build và làm cache/build reproducibility kém hiệu quả. Nếu cần thông tin version, nên dùng build metadata có kiểm soát hoặc ghi ra nơi phù hợp.

### 11.3. Đặt tên và nội dung output ổn định

Processor nên:

- Tạo tên file từ định danh ổn định.
- Escape chuỗi và literal đúng cú pháp Java.
- Sắp xếp member hoặc registry entry theo quy tắc rõ.
- Tránh phụ thuộc đường dẫn tuyệt đối trên máy build.
- Tránh ghi thông tin bí mật hoặc môi trường local.
- Báo lỗi khi output collision thay vì ghi đè âm thầm.

## 12. Các ứng dụng phổ biến của annotation processing

### 12.1. Sinh builder hoặc factory

Một annotation có thể yêu cầu sinh Builder cho class. Processor đọc constructor, field và kiểu, sau đó tạo API builder tương ứng.

Lợi ích là giảm code lặp và giữ quy tắc sinh mã nhất quán. Rủi ro là processor phải xử lý đúng visibility, generic, immutable field, constructor và kiểu lồng nhau.

### 12.2. Sinh mapper hoặc adapter

Annotation có thể mô tả ánh xạ giữa hai DTO:

~~~java
@Mapper
public interface CustomerMapper {
    CustomerDto toDto(Customer source);
}
~~~

Processor đọc method signature, tìm field tương ứng và sinh implementation. Nếu không tìm thấy field hoặc kiểu không tương thích, có thể báo lỗi ngay lúc compile.

Các thư viện mapper thường có quy tắc riêng cho nested object, collection, null, enum và conversion. Cần hiểu semantics của processor thay vì cho rằng annotation tự động ánh xạ mọi kiểu.

### 12.3. Sinh metamodel hoặc query metadata

Processor có thể sinh metamodel cho entity hoặc class domain để query code an toàn hơn về kiểu. Nếu tên field đổi, generated source sẽ được tạo lại và compiler có thể phát hiện query code cũ không còn hợp lệ.

### 12.4. Sinh registry và route table

Processor có thể thu thập class hoặc method được đánh dấu và sinh một registry tĩnh. Runtime không cần quét Reflection trên toàn classpath nếu registry đã được tạo khi build.

Điều này có thể giảm chi phí startup hoặc hỗ trợ môi trường hạn chế Reflection, nhưng registry phải phản ánh đúng tập source đầu vào và cần được sinh lại khi input thay đổi.

### 12.5. Kiểm tra quy ước compile-time

Processor có thể kiểm tra:

- Class được đăng ký phải implement một interface.
- Method route phải có kiểu trả về được hỗ trợ.
- DTO không được chứa kiểu không thể serialize.
- Annotation chỉ được dùng trên class có constructor phù hợp.
- Mapping không được khai báo hai target trùng.
- Một API không được khai báo route conflict.

Những lỗi có thể phát hiện ở compile time thường dễ sửa hơn lỗi chỉ xuất hiện khi ứng dụng chạy.

## 13. Annotation processor không phải runtime plugin

Processor có thể sinh code để runtime sử dụng, nhưng processor không mặc nhiên tồn tại trong ứng dụng sau khi build.

Ví dụ:

~~~text
Build time:
  @GenerateMetadata
       |
       v
  Processor
       |
       v
  CustomerMetadata.java
       |
       v
  CustomerMetadata.class

Runtime:
  Application gọi CustomerMetadata.TYPE_NAME
~~~

Runtime chỉ cần class đã được biên dịch. Processor không cần chạy lại mỗi khi application gọi constant.

Nếu runtime cần đọc annotation trực tiếp, annotation phải có retention phù hợp và ứng dụng phải có code hoặc framework đọc nó. Đó là cơ chế khác với annotation processing.

### 13.1. Generated code có thể thay thế một phần Reflection

Một framework có thể chọn:

- Quét class và đọc annotation bằng Reflection lúc startup.
- Sinh registry hoặc adapter lúc compile.
- Kết hợp code generation và runtime metadata.

Code generation có thể giảm việc quét động, tăng khả năng phát hiện lỗi sớm và giúp môi trường native image dễ xử lý hơn. Nhưng nó làm build phức tạp hơn và cần quản lý output.

Không nên chọn annotation processing chỉ vì nó "nhanh hơn". Hãy xác định chi phí thực tế, khả năng bảo trì, yêu cầu runtime và mức động của hệ thống.

## 14. Giới hạn và rủi ro của annotation processing

### 14.1. Processor chỉ nhìn thấy những gì compilation model cung cấp

Processor không phải công cụ phân tích toàn bộ repository tùy ý. Nó chủ yếu làm việc với các phần tử source và type mà compiler đưa vào processing environment.

Nếu cần phân tích source chưa được đưa vào compilation, hoặc cần thông tin runtime, cần công cụ khác hoặc bước build riêng.

### 14.2. Không sửa source gốc bằng Filer

Filer được thiết kế để tạo output, không phải sửa file source đầu vào. Cố ghi đè source có thể gây lỗi, build không tái lập và làm mất thay đổi của người viết.

Nếu cần refactor source, dùng công cụ migration hoặc source transformation chuyên biệt với quy trình review.

### 14.3. Generated code có thể tạo lỗi khó đọc

Nếu processor sinh code dài, generic phức tạp hoặc nhiều tầng helper, lỗi compile có thể trỏ vào file generated thay vì source annotation ban đầu.

Nên sinh code dễ đọc, có tên ổn định, giữ diagnostic liên kết với originating element và cung cấp thông báo rõ khi đầu vào không hợp lệ.

### 14.4. Processor là code thực thi trong build

Một annotation processor có thể chạy code trong môi trường build. Nó có thể tiêu thụ CPU, đọc file, truy cập mạng nếu được cấp quyền hoặc làm lộ dữ liệu trong log.

Vì vậy, dependency processor cần được xem như build plugin có khả năng thực thi:

- Pin phiên bản và kiểm soát nguồn dependency.
- Review processor trước khi đưa vào build.
- Hạn chế quyền truy cập file, mạng và secret trong CI.
- Ưu tiên build sandbox hoặc môi trường cô lập.
- Không đưa secret vào compiler option nếu có thể xuất hiện trong log.
- Giữ dependency processor tách khỏi runtime classpath khi không cần.

### 14.5. Tương thích JDK và build tool

Processor cần khai báo source version phù hợp. Khi JDK hoặc compiler API thay đổi, processor có thể phát warning, lỗi hoặc cần cập nhật.

Cần kiểm thử trên các phiên bản JDK được hỗ trợ và pin phiên bản plugin build. Không nên giả định processor biên dịch trên một JDK sẽ hoạt động giống hệt trong mọi môi trường.

### 14.6. Tránh phụ thuộc vòng giữa processor và source được sinh

Nếu processor cần một class chỉ được sinh bởi chính nó trước khi có thể chạy, có thể tạo vòng phụ thuộc. Hãy xác định rõ thứ tự module, round và dependency; không nên thiết kế processor cần runtime output để phân tích compile-time input.

## 15. Kiểm thử annotation processor

Kiểm thử processor cần bao phủ source đầu vào, diagnostic, generated output và kết quả compile.

### 15.1. Unit test logic phân tích

Có thể tách phần tính toán thuần khỏi lớp gọi Filer và Messager:

- Quy tắc đặt tên generated class.
- Quy tắc ánh xạ field.
- Kiểm tra type compatibility.
- Chuẩn hóa annotation value.
- Tạo nội dung source.
- Escape string và literal.

Các hàm thuần này có thể kiểm thử độc lập mà không cần chạy compiler.

### 15.2. Compile test với source fixture

Tạo source mẫu:

~~~java
package example;

@GenerateMetadata
public class Customer {
}
~~~

Chạy compiler cùng processor và xác nhận:

- Build thành công.
- File CustomerMetadata.java được sinh.
- Nội dung file có tên type đúng.
- Generated source biên dịch được.
- Bytecode tương ứng xuất hiện trong output.

### 15.3. Test diagnostic khi đầu vào sai

Tạo fixture vi phạm:

~~~java
@GenerateMetadata
public class Outer {
    class Nested {
    }
}
~~~

Nếu processor chỉ hỗ trợ top-level type, test cần xác nhận compiler báo lỗi tại phần tử phù hợp với nội dung rõ ràng.

Các trường hợp nên kiểm tra:

- Annotation đặt sai target.
- Thiếu giá trị bắt buộc.
- Kiểu dữ liệu không tương thích.
- Generated name bị trùng.
- Type generic hoặc nested không được hỗ trợ.
- Source version không tương thích.
- Processor option thiếu hoặc sai.

### 15.4. Test nhiều processing rounds

Tạo một processor hoặc fixture khiến source sinh ra chứa annotation khác. Xác nhận round tiếp theo xử lý đúng và không sinh file lặp vô hạn.

Kiểm tra processor dừng khi processingOver và không tạo output không hợp lệ ở round cuối.

### 15.5. Test clean build và incremental build

Clean build kiểm tra kết quả khi mọi output được tạo từ đầu. Incremental build kiểm tra khi chỉ một số input thay đổi.

Cần xác nhận:

- Source đổi làm generated output liên quan được cập nhật.
- Source bị xóa không để lại generated registry stale.
- Thêm một phần tử mới cập nhật output aggregating.
- Thay đổi một phần tử không làm mất output của phần tử khác.
- Build lặp lại với cùng input tạo output tương đương.

### 15.6. Kiểm thử end-to-end với ứng dụng

Nếu generated code được runtime sử dụng, cần chạy ứng dụng hoặc test integration để xác nhận:

- Class generated được nạp.
- Registry chứa đủ phần tử.
- Mapper chuyển đổi đúng.
- Builder tạo object đúng.
- Route hoặc dependency mapping hoạt động như hợp đồng.

Build thành công chỉ xác nhận compilation; nó chưa chứng minh logic generated code đúng trong mọi tình huống.

## 16. Quy trình thiết kế processor

1. **Xác định metadata cần đọc.** Chỉ rõ annotation nào là đầu vào và phần tử nào được hỗ trợ.
2. **Định nghĩa annotation API.** Chọn target, retention, element, default và semantics.
3. **Xác định phạm vi hỗ trợ.** Class, interface, record, generic, nested type và module nào được phép.
4. **Đọc source bằng language model.** Dùng Element, TypeMirror, Elements và Types thay vì Reflection.
5. **Kiểm tra đầu vào trước khi sinh.** Báo diagnostic tại đúng phần tử khi vi phạm.
6. **Sinh output qua Filer.** Đặt tên ổn định, truyền originating elements và tránh collision.
7. **Xử lý rounds.** Không sinh lặp; nhận biết processingOver và errorRaised.
8. **Cấu hình build.** Đăng ký processor, khai báo dependency và output directory.
9. **Bảo đảm build tái lập.** Sắp xếp đầu vào, kiểm soát option và tránh dữ liệu ngoài không khai báo.
10. **Kiểm thử nhiều tầng.** Unit test, compile test, diagnostic, incremental build và runtime integration.
11. **Quản lý an toàn và version.** Review processor như code thực thi trong CI, pin dependency và kiểm thử JDK hỗ trợ.

## 17. Nguyên tắc ghi nhớ

Annotation processor là chương trình chạy trong quá trình biên dịch để đọc metadata và mô hình source. Nó có thể kiểm tra quy tắc, phát lỗi hoặc sinh source/resource qua Filer. Compiler tiếp tục xử lý generated source trong các processing round rồi tạo bytecode.

Annotation chỉ mô tả metadata; processor mới đọc và diễn giải metadata đó. Generated code là kết quả của build và có thể được ứng dụng sử dụng khi chạy. Cơ chế này khác với Reflection, vốn đọc metadata của class đã được nạp trong runtime.

**Người viết khai báo ý định bằng annotation; processor biến metadata thành kiểm tra hoặc mã được sinh ở thời điểm biên dịch.** Muốn cơ chế đáng tin cậy, hãy dùng language model đúng cách, quản lý rounds và output ổn định, cấu hình build tường minh, kiểm thử generated code và coi processor là một dependency có quyền thực thi trong môi trường build.
