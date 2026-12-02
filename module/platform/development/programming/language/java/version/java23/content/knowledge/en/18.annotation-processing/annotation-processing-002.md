# Phân biệt annotation runtime với annotation processor

Java annotation có thể phục vụ hai thời điểm rất khác nhau. Một annotation runtime được giữ lại để ứng dụng đọc bằng Reflection khi chạy. Annotation processor là chương trình được compiler gọi trong lúc biên dịch để kiểm tra khai báo, báo lỗi hoặc sinh thêm source/resource. Hai cơ chế có thể dùng cùng một annotation, nhưng chúng không phải một tính năng và cũng không thay thế lẫn nhau.

Để chọn đúng cơ chế, cần tách hai câu hỏi:

1. **Annotation được giữ lại đến đâu?** `RetentionPolicy` quyết định annotation chỉ tồn tại trong source, được ghi vào class file hay được giữ để Reflection đọc ở runtime.
2. **Ai xử lý annotation và khi nào?** Reflection được ứng dụng gọi khi chạy; annotation processor được `javac` gọi trong compile-time processing rounds.

Các API trong bài là API chuẩn của JDK 27. `java.lang.annotation` và Reflection thuộc Java SE; `javax.annotation.processing` và `javax.lang.model` thuộc module `java.compiler`. Annotation processing không phải preview và không cần `--enable-preview`.

## 1. Retention policy: SOURCE, CLASS và RUNTIME

`@Retention` là meta-annotation dùng để chọn chính sách lưu annotation. Java có ba giá trị `RetentionPolicy`:

| Chính sách | Sau khi biên dịch | Reflection runtime | Có thể dùng ở compile-time |
| --- | --- | --- | --- |
| `SOURCE` | Compiler loại annotation khỏi binary class file | Không đọc được bằng Reflection | Processor có thể đọc annotation trên source đang được biên dịch |
| `CLASS` | Annotation được ghi vào class file | JVM không bắt buộc giữ để Reflection đọc; API Reflection thông thường không trả về annotation này | Processor có thể đọc annotation trong source hoặc class file đầu vào có lưu annotation |
| `RUNTIME` | Annotation được ghi vào class file và giữ lại cho runtime | Có thể đọc bằng Reflection | Processor cũng có thể xử lý trong lúc biên dịch |

Nếu không ghi `@Retention`, chính sách mặc định là **`CLASS`**. Đây là điểm dễ nhầm: annotation không có `@Retention(RUNTIME)` không có nghĩa là compiler loại bỏ nó khỏi class file.

Ví dụ ba annotation:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
@interface SourceTag {}

@Retention(RetentionPolicy.CLASS)
@Target(ElementType.TYPE)
@interface ClassTag {}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface RuntimeTag {}

@SourceTag
@ClassTag
@RuntimeTag
class SampleService {}
```

Sau khi biên dịch:

- `SourceTag` không được ghi vào binary class file.
- `ClassTag` được ghi vào class file nhưng không được Java Reflection cung cấp ở runtime.
- `RuntimeTag` được ghi vào class file và có thể đọc qua Reflection.

Có thể quan sát phần metadata bằng lệnh:

```bash
javap -v SampleService.class
```

Thông thường `javap -v` hiển thị annotation `RUNTIME` trong `RuntimeVisibleAnnotations` và annotation `CLASS` trong `RuntimeInvisibleAnnotations`. Tên `RuntimeInvisibleAnnotations` là tên attribute trong class file; nó không có nghĩa annotation bị xóa khỏi file. Annotation `SOURCE` không xuất hiện trong các attribute đó.

## 2. Đọc annotation runtime bằng Reflection

Reflection làm việc với metadata mà JVM giữ lại khi chạy. Muốn truy cập annotation bằng các API như `getAnnotation`, `getDeclaredAnnotation` hoặc `getAnnotationsByType`, annotation cần có `RetentionPolicy.RUNTIME`.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@interface RuntimeLabel {
    String value();
}

@RuntimeLabel("payment-service")
class PaymentService {
    @RuntimeLabel("charge")
    public void charge() {
        System.out.println("Charging payment");
    }
}

public class ReadRuntimeAnnotation {
    public static void main(String[] args) throws ReflectiveOperationException {
        Class<PaymentService> type = PaymentService.class;

        RuntimeLabel typeLabel = type.getDeclaredAnnotation(RuntimeLabel.class);
        System.out.println(typeLabel.value());

        Method charge = type.getDeclaredMethod("charge");
        RuntimeLabel methodLabel = charge.getAnnotation(RuntimeLabel.class);
        System.out.println(methodLabel.value());
    }
}
```

Kết quả:

```text
payment-service
charge
```

Một số phương thức Reflection thường dùng:

| API | Ý nghĩa |
| --- | --- |
| `getAnnotation(A.class)` | Lấy annotation kiểu `A` nếu annotation hiện diện theo quy tắc của element; với class annotation có thể xét `@Inherited` |
| `getDeclaredAnnotation(A.class)` | Chỉ lấy annotation khai báo trực tiếp trên element đó |
| `getAnnotations()` | Lấy các annotation hiện diện theo quy tắc của element |
| `getDeclaredAnnotations()` | Lấy các annotation khai báo trực tiếp |
| `getAnnotationsByType(A.class)` | Lấy các annotation kiểu `A`, bao gồm trường hợp repeatable annotation được chứa trong container |

`@Inherited` chỉ ảnh hưởng đến annotation khai báo trên class và việc tra cứu ở subclass. Nó không làm annotation trên method, field hoặc interface tự động được kế thừa. Nếu cần annotation khai báo trực tiếp trên một method, dùng `getDeclaredAnnotation` trên `Method`.

Reflection phù hợp khi ứng dụng cần quyết định hành vi tại runtime, ví dụ framework đọc `@Route`, `@Transactional`, `@JsonProperty` hoặc annotation cấu hình để tạo router, proxy hay serializer. Annotation phải có retention `RUNTIME`; đồng thời code phải gọi Reflection hoặc framework phải thực hiện việc đó. Chỉ thêm `@Retention(RUNTIME)` không tự làm cho annotation có hành vi.

### Vì sao SOURCE và CLASS không đọc được bằng Reflection?

Đoạn kiểm tra sau chỉ tìm thấy `RuntimeTag`:

```java
System.out.println(SampleService.class.isAnnotationPresent(SourceTag.class));
System.out.println(SampleService.class.isAnnotationPresent(ClassTag.class));
System.out.println(SampleService.class.isAnnotationPresent(RuntimeTag.class));
```

Kết quả:

```text
false
false
true
```

`CLASS` vẫn hữu ích khi metadata cần tồn tại trong artifact để công cụ bytecode, compiler hoặc công cụ phân tích class file đọc sau này, nhưng không cần ứng dụng runtime truy cập. `SOURCE` phù hợp với chỉ dẫn chỉ có ý nghĩa trong source/compile-time, chẳng hạn marker cho processor hoặc kiểm tra code generation.

## 3. Annotation processor là gì?

Annotation processor là một thành phần chạy trong tiến trình compiler. Với `javac`, API chuẩn nằm trong:

- `javax.annotation.processing`: `Processor`, `AbstractProcessor`, `ProcessingEnvironment`, `RoundEnvironment`, `Filer`, `Messager`.
- `javax.lang.model`: mô hình phần tử khai báo, kiểu và annotation trong chương trình đang biên dịch.
- `javax.lang.model.element`: `Element`, `TypeElement`, `ExecutableElement`, `VariableElement` và các phần tử ngôn ngữ khác.
- `javax.lang.model.type` và `javax.lang.model.util`: mô hình kiểu và tiện ích phân tích kiểu/phần tử.

Processor không đợi ứng dụng khởi động. Compiler tạo processor, gọi `init(...)`, cung cấp `ProcessingEnvironment`, sau đó gọi `process(...)` theo từng vòng xử lý. Processor có thể:

- Kiểm tra annotation và cấu trúc khai báo, báo lỗi hoặc cảnh báo qua `Messager`.
- Sinh source file mới bằng `Filer.createSourceFile(...)` để compiler xử lý ở vòng tiếp theo.
- Sinh class file hoặc resource bằng các phương thức tương ứng của `Filer`.
- Đọc mô hình khai báo và kiểu qua `Element`, `TypeMirror`, `Elements`, `Types`.

Processor không phải cơ chế Reflection runtime. Nó làm việc trên mô hình chương trình trong compilation environment, trước khi ứng dụng chạy. `javac` cũng không yêu cầu annotation phải có retention `RUNTIME` để processor xử lý annotation trên source đang biên dịch.

## 4. Retention policy ảnh hưởng thế nào đến processor?

Retention và annotation processing là hai trục độc lập:

| Tình huống | Processor có thể đọc? | Reflection runtime có thể đọc? |
| --- | --- | --- |
| `SOURCE` trên source đang được biên dịch | Có | Không |
| `SOURCE` chỉ còn được nhắc đến trong một class file đã biên dịch | Không, vì annotation đã bị loại khỏi binary | Không |
| `CLASS` trên source đang biên dịch hoặc class file đầu vào có annotation | Có | Không qua Java Reflection thông thường |
| `RUNTIME` trên source đang biên dịch hoặc class file đầu vào có annotation | Có | Có |

Processor thường được dùng để xử lý annotation trên source. Khi compiler nhận class file làm đầu vào, processor cũng có thể quan sát annotation `CLASS` hoặc `RUNTIME` được lưu trong class file. Annotation `SOURCE` không thể khôi phục từ class file đã biên dịch vì nó không được ghi vào binary.

Vì vậy:

- Một annotation `SOURCE` vẫn có thể kích hoạt code generation trong lúc biên dịch.
- Một annotation `CLASS` có thể phục vụ công cụ build hoặc bytecode analyzer mà không cần Reflection runtime.
- Một annotation `RUNTIME` có thể phục vụ cả compile-time processor lẫn framework runtime.
- Một annotation `RUNTIME` không tự động có processor; compiler chỉ chạy processor khi được cấu hình và tìm thấy processor phù hợp.

## 5. Vòng đời xử lý annotation của `javac`

Annotation processing diễn ra theo nhiều *round*:

1. **Khởi tạo:** compiler tìm processor được cấu hình, tạo instance qua constructor không tham số và gọi `init(ProcessingEnvironment)` một lần.
2. **Đọc cấu hình:** compiler lấy danh sách annotation processor hỗ trợ, tùy chọn processor hỗ trợ và source version hỗ trợ.
3. **Round đầu:** `RoundEnvironment` cung cấp root elements ban đầu và annotation có mặt trên các phần tử đó.
4. **Xử lý:** compiler gọi `process(annotations, roundEnv)`. Processor có thể kiểm tra phần tử, báo diagnostic và tạo source/resource mới bằng `Filer`.
5. **Round tiếp theo:** nếu processor tạo source mới, compiler đọc source đó và tiếp tục xử lý. Các processor đã được gọi trước đó tiếp tục được gọi ở các round sau.
6. **Round cuối:** khi không còn source mới, compiler gọi processor lần cuối với `roundEnv.processingOver() == true` để processor hoàn tất công việc.
7. **Biên dịch:** trừ khi dùng `-proc:only`, compiler biên dịch source ban đầu cùng source được sinh ra.

Một processor instance được tái sử dụng qua các round trong cùng một lần chạy compiler, không tạo instance mới ở mỗi round. Vì thế, có thể giữ trạng thái cần thiết giữa các round trong field của processor, nhưng cần tránh giả định thứ tự hoặc sự phụ thuộc giữa các processor khác nhau.

### Ý nghĩa giá trị trả về của `process`

`process(...)` trả về `boolean`:

- `true`: processor nhận xử lý các annotation interface được truyền vào; processor khác sẽ không được hỏi xử lý các annotation interface đó trong round này.
- `false`: processor không claim chúng; processor khác vẫn có thể được hỏi xử lý.

Không nên trả `true` một cách tùy tiện nếu processor chỉ quan sát hoặc kiểm tra bổ sung. Với processor chuyên xử lý annotation của chính nó và sinh code tương ứng, trả `true` thường là hợp lý.

## 6. Ví dụ processor tối thiểu: sinh class từ annotation SOURCE

Ví dụ này dùng annotation `@GenerateInfo` có retention `SOURCE`. Khi compiler gặp một class được đánh dấu, processor sinh thêm class `<TênClass>Generated` có phương thức trả về tên kiểu nguồn.

### 6.1. Định nghĩa annotation

File `src/processor/demo/GenerateInfo.java`:

```java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.SOURCE)
@Target(ElementType.TYPE)
public @interface GenerateInfo {}
```

Annotation chỉ cần tồn tại trong source để processor nhận biết; class file của ứng dụng không cần lưu annotation này.

### 6.2. Viết processor

File `src/processor/demo/GenerateInfoProcessor.java`:

```java
package demo;

import java.io.IOException;
import java.io.Writer;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.PackageElement;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.JavaFileObject;

@SupportedAnnotationTypes("demo.GenerateInfo")
public final class GenerateInfoProcessor extends AbstractProcessor {
    @Override
    public SourceVersion getSupportedSourceVersion() {
        return SourceVersion.latestSupported();
    }

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        if (roundEnv.processingOver()) {
            return true;
        }

        for (Element element : roundEnv.getElementsAnnotatedWith(GenerateInfo.class)) {
            if (!(element instanceof TypeElement type)) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "@GenerateInfo chỉ áp dụng cho type",
                        element);
                continue;
            }

            PackageElement packageElement =
                    processingEnv.getElementUtils().getPackageOf(type);
            String packageName = packageElement.isUnnamed()
                    ? ""
                    : packageElement.getQualifiedName().toString();

            String generatedSimpleName = type.getSimpleName() + "Generated";
            String generatedQualifiedName = packageName.isEmpty()
                    ? generatedSimpleName
                    : packageName + "." + generatedSimpleName;

            try {
                JavaFileObject sourceFile = processingEnv.getFiler()
                        .createSourceFile(generatedQualifiedName, type);

                try (Writer writer = sourceFile.openWriter()) {
                    if (!packageName.isEmpty()) {
                        writer.write("package " + packageName + ";\n\n");
                    }

                    writer.write("public final class " + generatedSimpleName + " {\n");
                    writer.write("    public static String sourceType() {\n");
                    writer.write("        return \"" + type.getQualifiedName() + "\";\n");
                    writer.write("    }\n");
                    writer.write("}\n");
                }
            } catch (IOException ex) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "Không thể sinh " + generatedQualifiedName
                                + ": " + ex.getMessage(),
                        element);
            }
        }

        return true;
    }
}
```

Các thành phần chính:

- `@SupportedAnnotationTypes` khai báo annotation processor nhận xử lý.
- `getSupportedSourceVersion()` khai báo source version processor hỗ trợ; `latestSupported()` theo JDK đang chạy.
- `RoundEnvironment` tìm các element có `@GenerateInfo` trong round hiện tại.
- `ProcessingEnvironment.getElementUtils()` đọc package và tên kiểu từ language model.
- `Filer.createSourceFile()` tạo source file mới và liên kết file được sinh với element nguồn.
- `Messager` gửi lỗi gắn với element để compiler hiển thị vị trí phù hợp.

### 6.3. Sử dụng annotation trong ứng dụng

File `src/app/demo/OrderService.java`:

```java
package demo;

@GenerateInfo
public class OrderService {
    public static void main(String[] args) {
        System.out.println(OrderServiceGenerated.sourceType());
    }
}
```

Processor sinh ra source tương đương:

```java
package demo;

public final class OrderServiceGenerated {
    public static String sourceType() {
        return "demo.OrderService";
    }
}
```

File được sinh ra trong compile-time; developer không phải tự viết `OrderServiceGenerated.java`.

### 6.4. Biên dịch và chạy trên JDK 27

Tạo các thư mục output trước, sau đó biên dịch annotation và processor riêng. Dùng `-proc:none` ở bước này để không chạy processor khác ngoài ý muốn khi đang build processor:

```powershell
New-Item -ItemType Directory -Force build\processor-classes, build\classes, build\generated | Out-Null

javac -proc:none -d build\processor-classes `
  src\processor\demo\GenerateInfo.java `
  src\processor\demo\GenerateInfoProcessor.java
```

Tiếp theo, compile ứng dụng và chỉ định processor cần chạy:

```powershell
javac `
  -classpath build\processor-classes `
  --processor-path build\processor-classes `
  -processor demo.GenerateInfoProcessor `
  -s build\generated `
  -d build\classes `
  src\app\demo\OrderService.java
```

Trong đó:

- `-classpath` giúp source ứng dụng nhìn thấy kiểu annotation `GenerateInfo`.
- `--processor-path` chỉ vị trí chứa processor và dependency của processor.
- `-processor` chỉ định chính xác processor được phép chạy.
- `-s` là thư mục chứa source được sinh bởi processor.
- `-d` là thư mục chứa class file được biên dịch, bao gồm class được sinh.

Chạy ứng dụng:

```powershell
java -cp build\classes demo.OrderService
```

Kết quả:

```text
demo.OrderService
```

Không cần `--enable-preview`. Annotation `GenerateInfo` có retention `SOURCE`, nên không cần đưa annotation đó vào runtime classpath của ứng dụng.

## 7. Thay đổi quan trọng từ JDK 23: phải cấu hình annotation processing tường minh

Trước JDK 23, `javac` có thể tự tìm processor trên classpath và chạy annotation processing ngay cả khi người dùng chưa cấu hình rõ. Từ **JDK 23**, hành vi mặc định này đã thay đổi: chỉ có processor nằm trên classpath không còn đủ để tự động kích hoạt annotation processing.

JDK 27 yêu cầu có cấu hình tường minh, ví dụ:

| Tùy chọn | Tác dụng |
| --- | --- |
| `-processor A,B` | Chỉ định rõ processor cần chạy; bỏ qua bước discovery mặc định |
| `--processor-path path` | Chỉ định đường dẫn tìm processor trên classpath-style path; processor có thể được phát hiện qua service provider file |
| `--processor-module-path path` | Chỉ định module path dùng để tìm processor dạng module |
| `-proc:full` | Bật annotation processing và biên dịch trong cùng lần gọi `javac` |
| `-proc:only` | Chỉ chạy annotation processing, không biên dịch source sau đó |
| `-proc:none` | Tắt annotation processing |

Ví dụ ở phần trước dùng `--processor-path` và `-processor`, do đó processor được chỉ định rõ. Nếu muốn dựa trên service discovery, đóng gói file sau trong processor JAR:

```text
META-INF/services/javax.annotation.processing.Processor
```

Nội dung file là tên đầy đủ của processor, mỗi dòng một class:

```text
demo.GenerateInfoProcessor
```

Sau đó cấu hình `--processor-path` để `javac` tìm JAR đó. Nếu dùng `-proc:full`, compiler sẽ thực hiện processing cùng compile và discovery theo đường dẫn processor được cấu hình.

Thay đổi từ JDK 23 giúp tránh việc một thư viện vô tình nằm trên classpath âm thầm chạy processor trong quá trình build. Đây cũng là lý do nên chỉ định processor được tin cậy, thay vì quét một classpath rộng chứa nhiều plugin không liên quan. Với build tool, hãy khai báo annotation processor trong cấu hình processor riêng của Maven/Gradle thay vì chỉ thêm nó như dependency runtime thông thường.

## 8. Khi nào dùng Reflection runtime, khi nào dùng processor?

| Nhu cầu | Cơ chế phù hợp | Retention thường dùng |
| --- | --- | --- |
| Framework đọc route, transaction, serialization khi ứng dụng chạy | Reflection hoặc framework runtime | `RUNTIME` |
| Tạo mã adapter, builder, mapper hoặc metadata source trong lúc compile | Annotation processor | Thường `SOURCE`; có thể `CLASS`/`RUNTIME` nếu cần lưu trong binary |
| Kiểm tra quy tắc khai báo và báo lỗi ngay khi compile | Annotation processor | `SOURCE` hoặc retention phù hợp với loại input |
| Công cụ bytecode đọc marker sau khi compile nhưng ứng dụng không cần đọc | Class-file/bytecode tool | `CLASS` |
| Cùng một annotation vừa dùng để sinh code vừa dùng để cấu hình runtime | Processor và Reflection | `RUNTIME` |
| Annotation chỉ phục vụ tài liệu, không cần code runtime hay processor | Compiler/documentation tool phù hợp | Tùy công cụ; không mặc định chọn `RUNTIME` |

Không cần chọn duy nhất một cơ chế cho toàn bộ dự án. Ví dụ `@Entity` có thể được processor dùng để sinh metamodel trong compile-time và framework ORM đọc bằng Reflection khi runtime; nếu cần cả hai, annotation phải có `RUNTIME` retention và build phải cấu hình processor rõ ràng.

## 9. Những điểm cần tránh

- **Không dùng `RUNTIME` chỉ vì annotation được processor đọc.** Processor có thể đọc annotation `SOURCE` trên source đang compile; hãy chọn retention theo nhu cầu lưu metadata sau biên dịch.
- **Không nghĩ `CLASS` đồng nghĩa với `SOURCE`.** `CLASS` được lưu trong class file; `SOURCE` bị loại khỏi binary.
- **Không nghĩ `RUNTIME` tự chạy processor.** Processor vẫn cần được `javac` cấu hình và phát hiện.
- **Không dựa vào cơ chế tự quét classpath cũ trước JDK 23.** Hãy chỉ định processor/path hoặc cấu hình `-proc` phù hợp.
- **Không dùng API nội bộ của `javac`.** Dùng `javax.annotation.processing` và `javax.lang.model`; tránh phụ thuộc các package nội bộ như `com.sun.tools.javac.*` vì không phải API Java SE ổn định.
- **Không sửa trực tiếp source đầu vào trong processor.** Dùng `Filer` để tạo source/resource mới; compiler quản lý các round tiếp theo.
- **Không sinh trùng cùng một file ở nhiều round.** Theo dõi element đã xử lý nếu processor có khả năng gặp lại đầu vào; `Filer` sẽ báo lỗi nếu cố tạo lại file đã tồn tại.
- **Không claim annotation không thuộc trách nhiệm của processor.** Trả về `false` nếu chỉ quan sát để processor khác có thể xử lý tiếp.

## 10. Trạng thái API và tài liệu tham khảo

| Thành phần | Trạng thái trên JDK 27 |
| --- | --- |
| `RetentionPolicy`, `@Retention`, Reflection annotation APIs | Java SE API ổn định |
| `javax.annotation.processing` | API chuẩn trong module `java.compiler` |
| `javax.lang.model` | API chuẩn trong module `java.compiler` |
| `AbstractProcessor`, `Filer`, `Messager`, `RoundEnvironment` | API chuẩn cho annotation processing |
| JDK 23+ javac processor discovery | Cần cấu hình tường minh; không tự bật chỉ vì processor nằm trên classpath |

- [RetentionPolicy — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/annotation/RetentionPolicy.html) — ý nghĩa `SOURCE`, `CLASS`, `RUNTIME` và mặc định `CLASS`.
- [Retention — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/annotation/Retention.html) — meta-annotation quy định retention policy.
- [AnnotatedElement — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AnnotatedElement.html) — API đọc annotation bằng Reflection.
- [Processor — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Processor.html) — vòng đời processor và giao thức xử lý rounds.
- [AbstractProcessor — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html) — lớp cơ sở để triển khai processor.
- [RoundEnvironment — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html) — root elements, trạng thái round và truy vấn annotation.
- [Filer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Filer.html) — tạo source, class và resource file.
- [Messager — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Messager.html) — báo diagnostic từ processor.
- [The javac Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — cấu hình processor, `-proc`, processor path, module path và processing rounds.
- [JDK 23 Release Notes: Annotation processing in javac disabled by default](https://www.oracle.com/java/technologies/javase/23all-relnotes.html) — thay đổi hành vi mặc định từ JDK 23.
- [Quality Outreach Heads-up — JDK 23 annotation processing policy](https://inside.java/2024/06/18/quality-heads-up/) — giải thích lý do và cách chuyển sang cấu hình tường minh.

Hãy quyết định retention theo nơi cần dùng metadata, sau đó quyết định processor theo công việc cần hoàn thành trước khi chạy ứng dụng. Reflection cần annotation được giữ ở `RUNTIME`; annotation processor cần được compiler cấu hình và có thể làm việc với annotation `SOURCE`, `CLASS` hoặc `RUNTIME` tùy loại đầu vào. Hai cơ chế có thể cùng tồn tại trong một dự án nhưng cần được thiết kế và cấu hình riêng.
