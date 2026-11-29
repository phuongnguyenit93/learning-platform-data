# Quản lý phiên bản dependency và annotation processor

## 1. Mục tiêu của môi trường thực hành Java hiện đại

Một dự án Java không chỉ phụ thuộc vào **phiên bản JDK**. Kết quả build còn bị chi phối bởi **thư viện trực tiếp**, **thư viện bắc cầu (transitive dependency)**, **compiler plugin**, **annotation processor**, phiên bản Maven/Gradle, repositories và cấu hình của IDE/CI.

Điểm đặc biệt quan trọng khi chuyển từ JDK 21/22 sang **Java 23** là thay đổi **mặc định của `javac` đối với annotation processing**: từ **JDK 23**, trình biên dịch **không tự quét classpath rồi chạy processors nếu không có chỉ thị annotation processing tường minh**. Quyết định này giảm nguy cơ một JAR tình cờ nằm trên classpath có thể chạy mã trong quá trình build. Cơ chế mới **vẫn còn áp dụng trên JDK 24, 25 LTS, 26 và 27**.

Bài này thuộc chương **Môi trường thực hành**, module `JAVA_VERSION_JAVA23`, với đề bài **“Quản lý phiên bản dependency và annotation processor”**. Trong định hướng chung về Javadoc Markdown, công cụ, thư viện và hướng phát triển ngôn ngữ xuất hiện quanh Java 23, mục tiêu không phải duy trì các workaround cũ, mà là tạo **build có thể lặp lại, minh bạch và an toàn** trên JDK hiện hành.

**Nguyên tắc cốt lõi:** Tách rõ **dependency cần để compile**, **dependency cần ở runtime** và **processor chỉ chạy trong build**; pin/review phiên bản, xác định compiler JDK và target `--release`, đồng thời **chỉ cho phép chạy những processors đã được phê duyệt**.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **build JDK**, **target release**, **runtime JDK** và **dependency version**.
2. Biết chính xác annotation processing đã thay đổi từ **JDK 23 / JDK-8321314** như thế nào.
3. Phân biệt `-processor`, `--processor-path`, `--processor-module-path`, `-proc:full`, `-proc:only` và `-proc:none`.
4. Dựng thử một processor đơn giản dùng **`javax.annotation.processing`**, sinh Java source bằng **`Filer`** và chạy có chọn lọc.
5. Cấu hình **Maven 3 + Maven Compiler Plugin 3.x**, nhận biết cách khai báo processor trong **Maven 4 + Compiler Plugin 4.x**.
6. Cấu hình **Gradle `annotationProcessor`**, Java toolchains, dependency locking và dependency verification.
7. Phát hiện **version conflicts**, processor thiếu, generated source cũ, sai classpath hoặc processor không tương thích compiler JDK.
8. Lập checklist kiểm thử CI và kiểm kê supply chain để nâng từ Java 23 lên **JDK 25 LTS/JDK 27**.

## 2. Bốn nhóm phiên bản phải quản lý độc lập

| Thành phần | Ví dụ | Tác động |
| --- | --- | --- |
| **JDK chạy build/compiler** | `javac 25` hoặc `javac 27` | Quy tắc compiler, annotation processing, `jdk.compiler` APIs, bug fixes. |
| **Minimum Java release của artifact** | `javac --release 21` | Ngôn ngữ, Java SE API và class-file target được phép dùng trong **source của sản phẩm**. |
| **Runtime chạy artifact** | JDK 21, 25 LTS, 27 theo compatibility matrix | JVM thực thi, thư viện chuẩn, GC, security/runtime behavior. |
| **Dependencies và build tooling** | MapStruct processor, Maven Compiler Plugin, Gradle wrapper, thư viện nghiệp vụ | Compile/runtime behavior, generated source, transitive versions và security. |

Ví dụ một đội có thể dùng **JDK 25 LTS để biên dịch** thư viện Java vẫn phải chạy trên **JDK 21**:

```bash
java -version
javac -version
javac --release 21 -d build/classes src/com/example/App.java
```

Khi đó:

- JDK 25 điều khiển **`javac` đang chạy** và quy tắc annotation processing từ JDK 23 trở đi vẫn áp dụng.
- `--release 21` ngăn **source ứng dụng** tham chiếu Java SE APIs chỉ được thêm ở JDK 23–25.
- **Annotation processor bản thân nó** chạy như **một chương trình trong quá trình biên dịch**; nó phải tương thích với **JDK/compiler đang chạy**, không chỉ với `--release` của ứng dụng.
- Thành phẩm vẫn cần **integration tests thật trên JDK 21**; `--release` không bảo đảm mọi third-party dependency đều chạy trên Java 21.

**Không đánh đồng:**

- `sourceCompatibility` / `targetCompatibility` với `--release`; `--release` kiểm tra cả **API khả dụng** của release đích.
- `JAVA_HOME` với Java toolchain của Gradle/Maven hoặc JVM của IDE; phải kiểm tra **compiler được chọn thực tế**.
- Cập nhật dependency với cập nhật compiler plugin; chúng có vòng đời và version riêng.
- Đặt version trong một catalog/BOM với **đã khóa toàn bộ graph**; catalog/BOM không tự đảm bảo mọi transitive artifact bất biến.

## 3. Điểm đổi của Java 23: annotation processing không còn tự kích hoạt

### 3.1. Hành vi trước và sau JDK 23

Theo [Oracle JDK 23 Release Notes — JDK-8321314](https://www.oracle.com/java/technologies/javase/23all-relnotes.html):

| Thời điểm | Khi `javac` gặp processor JAR trên user classpath, **không có cờ annotation processing** | Điều cần làm |
| --- | --- | --- |
| **JDK 21–22** | Trước đây compiler có thể **tự phát hiện** processors qua service metadata và thực thi chúng. | Dù có thể chạy, cấu hình tường minh vẫn là hướng tốt để chuẩn bị nâng cấp. |
| **JDK 23** | **Không tự chạy** processor nếu thiếu tùy chọn yêu cầu annotation processing. | Bắt đầu chỉ định processors / processor path / `-proc` thích hợp. |
| **JDK 24–27** | **Tiếp tục chính sách mặc định của JDK 23**. | Duy trì cấu hình rõ ràng, không trông chờ classpath auto-scan. |

**Lý do bảo mật:** Một annotation processor là **mã Java được compiler thực thi trong quá trình build**. Nếu compiler chạy mọi processor tình cờ được phát hiện trên classpath, một dependency có service registration ẩn cũng có thể thực thi mã. Cơ chế mới đòi hỏi **opt-in**.

**Điều không thay đổi:** Java **không loại bỏ annotation processing**. Các API chuẩn **`javax.annotation.processing.Processor`**, `AbstractProcessor`, `ProcessingEnvironment`, `RoundEnvironment`, `Filer` và `javax.lang.model.*` vẫn hoạt động trên JDK mới.

> Không nhầm package `javax.annotation.processing` thuộc **JDK chuẩn** với các namespace `javax.*`/`jakarta.*` của thư viện enterprise. Annotation processor SPI vẫn được gọi là `javax.annotation.processing.Processor`, kể cả khi processor tạo mã cho annotation `jakarta.persistence.*`.

### 3.2. Cách chủ động bật trong `javac`

Theo manpage `javac` JDK 27, annotation processing được yêu cầu khi có **ít nhất một** tùy chọn cấu hình tường minh phù hợp, chẳng hạn:

- `-processor demo.processor.GreetingProcessor`: **chỉ định chính xác lớp processor** cần chạy, bỏ qua cơ chế tự phát hiện danh sách mặc định.
- `--processor-path path` (hoặc `-processorpath path`): đặt **đường tìm processors và dependencies của processor**; khác `-classpath` dùng cho source app.
- `--processor-module-path path`: tìm **processors đóng gói như module**, dùng khi đúng layout/JPMS provider declaration.
- `-proc:only`: chạy annotation processing **mà không thực hiện biên dịch class cuối**.
- `-proc:full`: **chạy annotation processing rồi compile**. Chỉ dùng khi chủ ý chọn processing, không tự coi nó là permission filter.
- `-proc:none`: **không chạy annotation processing**, chỉ compile source.

Các tùy chọn này **không phải preview flags**, không cần `--enable-preview`. Cấu hình processor nên được giới hạn bởi **danh sách lớp được phê duyệt + processor path chỉ chứa artifact đã duyệt**.

### 3.3. Vì sao `-proc:full` đơn lẻ không phải hướng khuyến nghị?

```bash
# Có thể tái tạo hành vi chạy processors được tự phát hiện
# trên classpath: KHÔNG khuyến nghị làm cấu hình mặc định lâu dài.
javac -proc:full -classpath "lib/*" App.java
```

Lệnh này chủ động bật processing nhưng nếu bạn **không chỉ rõ `-processor`** và **không cô lập processor path**, compiler có thể phát hiện **mọi processor JAR trên user classpath**. Rủi ro chính là **processor không được kiểm kê bị thực thi**.

Cách tốt hơn:

```bash
# Đặt thư viện ứng dụng và processor vào những đường riêng.
javac --release 23 \
  -classpath "lib/app-api.jar" \
  --processor-path "processors/approved-processor.jar" \
  -processor com.example.build.ApprovedProcessor \
  -d build/classes \
  src/com/example/App.java
```

Đây là **mẫu cấu hình**, giả định các file/classes nêu trên tồn tại. Nó minh họa **phân quyền đường dẫn và định danh processor**, không phải một dự án demo có sẵn tại workspace.

## 4. Sơ đồ ba classpath quan trọng

```mermaid
flowchart LR
    A["Source Java"] --> B["javac • JDK 23/25/27"]
    C["Compile classpath\nAPI mà source import"] --> B
    D["Processor path\nProcessor + dependencies"] --> E["Approved annotation processor"]
    B --> E
    E --> F["Generated .java\nFiler / SOURCE_OUTPUT"]
    F --> B
    B --> G["Application .class files"]
    G --> H["Runtime JVM"]
    I["Runtime dependencies"] --> H
```

| Đường / scope | Chứa gì? | Có được tự đưa vào artifact runtime? |
| --- | --- | --- |
| **Compile classpath** | API classes/annotations cần để compiler hiểu source. | Không nhất thiết; tùy `implementation`/`compileOnly` hoặc Maven scope. |
| **Processor path** | Annotation processor và **dependencies hỗ trợ processor**. | **Không nên tự đưa vào runtime** chỉ vì processor cần ở build. |
| **Runtime classpath/module path** | Các thư viện ứng dụng thật sự cần khi chạy. | Có, theo đóng gói và deployment. |
| **Test classpath/processor path** | Framework test, test annotation processors. | Không đưa vào sản phẩm trừ yêu cầu tường minh. |

Ví dụ **MapStruct** có phần **API/annotation** `org.mapstruct:mapstruct` để source dùng `@Mapper` và phần **processor** `org.mapstruct:mapstruct-processor` tạo mapper implementation trong build. Chỉ khai báo runtime API mà quên **processor path** có thể khiến mapper implementation **không được sinh**, hoặc runtime phát hiện class implementation còn thiếu.

**Lưu ý:** Một số công cụ như **Lombok** đóng gói annotation definitions và processor **trong cùng JAR**, nên Maven/Gradle có thể cần cùng artifact trên **compile-only** và **processor path**. Hãy đọc tài liệu bản processor thật; không giả định công cụ nào cũng giống MapStruct.

## 5. Quản lý phiên bản dependencies: trực tiếp, bắc cầu và xung đột

### 5.1. Dependency graph là gì?

Giả sử ứng dụng phụ thuộc:

```text
app
├── library-A:2.0
│   └── json-core:3.1
├── library-B:5.0
│   └── json-core:3.4
└── annotation-processor:1.6
    └── processor-helper:2.2
```

Đây là sơ đồ **giả định**. Maven/Gradle phải giải quyết **version của `json-core`** và runtime cần có kết quả thống nhất; processor có graph riêng để chạy trong build.

Rủi ro:

1. **`NoSuchMethodError`/`NoClassDefFoundError`** ở runtime khi API của bản được resolve khác bản lúc compile.
2. **Processor build failures** khi một transitively resolved library của processor không tương thích.
3. **Build không tái lập** khi dùng phiên bản động, SNAPSHOT hoặc repository thay đổi.
4. **Supply-chain compromise** khi artifact bị thay thế hoặc phiên bản chưa được audit.
5. **Test và production resolve khác graph** vì profiles, plugins, repository mirror hoặc platform/OS khác.

**Không dùng cách “thêm version cao nhất” mà bỏ qua tính tương thích**. Chọn version qua BOM/platform khi có, kiểm tra dependency graph và chạy tests theo API thực tế.

### 5.2. Chính sách phiên bản nên có

| Thành phần | Quy tắc khuyến nghị |
| --- | --- |
| Thư viện nghiệp vụ trực tiếp | Dùng **version cụ thể đã duyệt** hoặc BOM được kiểm soát. |
| Processor và processor hỗ trợ | **Pin version cùng hệ sinh thái** (ví dụ MapStruct API/processor). |
| Maven/Gradle plugin | Pin plugin versions; dùng **Maven Wrapper**/`gradlew` khi dự án hỗ trợ. |
| Dependency bắc cầu | Kiểm tra graph, dùng BOM/platform, dependency locking nếu phù hợp. |
| Repository | Nguồn được phê duyệt, HTTPS, checksum/signature verification và policy mirror. |
| Security | Quét vulnerabilities **bao gồm processor/build plugins**, không chỉ runtime JAR. |
| Runtime JDK | Ghi vendor/build/patch level; test trên JDK được triển khai. |
| Test dependencies | Có scope/version riêng; không tự đưa vào final artifact. |

**Phân biệt:**

- **BOM**: đề xuất/điều phối version qua dependency management, **không tự thêm mọi artifact** vào ứng dụng.
- **Version catalog của Gradle**: giúp quản lý coordinates và accessors, **không tự khóa toàn bộ transitive graph**.
- **Dependency locking của Gradle**: ghi **resolved versions** vào lock file cho các configurations được bật, giúp tái lập resolution.
- **Checksum/signature verification**: kiểm tra **artifact identity/integrity**; không đảm bảo mã không có lỗ hổng đã biết.
- **Vulnerability scanning**: kiểm tra security advisories; không tự đảm bảo file tải về đúng publisher/artifact.

## 6. Đọc đúng `--release` và phiên bản của annotation processor

### 6.1. Trường hợp rất dễ nhầm

Một thư viện phải chạy JDK 21, nhưng processor được biên dịch thành bytecode Java 25:

```text
Compiler JVM: JDK 21
Application target: --release 21
Processor JAR: compiled for Java 25
Outcome: processor có thể bị UnsupportedClassVersionError
```

`--release 21` **không thể khiến một JDK 21 JVM chạy class file Java 25**. Muốn processor JAR chạy trên JDK 21, nhà cung cấp processor phải phát hành bản binary tương thích với JDK 21; hoặc đội xây dựng phải nâng **compiler JDK** nếu phù hợp quy trình.

Một cách cấu hình khác:

```text
Compiler JVM: JDK 25
Application target: --release 21
Processor JAR: hỗ trợ chạy trên JDK 25
Outcome: có thể compile source sản phẩm cho Java 21
         nếu generated source và dependencies cũng dùng API 21
```

Sau khi compile, vẫn phải **test artifact trên JDK 21** để xác minh runtime compatibility. Compiler plugins/processor có thể phát sinh code không tuân `--release` nếu dùng cơ chế sinh bytecode trực tiếp, nên không chỉ tin class-file version của source chính.

### 6.2. Nếu ứng dụng cần tính năng Java 25

**Scoped Values** final JDK 25, **Stream Gatherers** final từ JDK 24, **Markdown Javadoc `///`** đã final từ JDK 23. Chọn target theo API thực sự cần:

| Nhu cầu | Minimum target hợp lý |
| --- | --- |
| Chỉ Java SE 21, virtual threads | `--release 21`. |
| Sinh Javadoc Markdown nhưng source ứng dụng vẫn Java 21 | Có thể dùng `javadoc` ≥23 cho comments; bytecode baseline vẫn `--release 21`. |
| Dùng `Stream.gather`/`ClassFile` final | `--release 24` hoặc cao hơn. |
| Dùng `ScopedValue` final / module imports / compact files final | `--release 25` hoặc cao hơn. |
| Dùng preview JDK 27 | `--release 27 --enable-preview` **trong dự án thử nghiệm theo đúng JDK 27**, không làm baseline cho mọi JDK. |

**Annotation processor không phải một preview feature.** Không thêm `--enable-preview` chỉ vì MapStruct, Lombok, Dagger hoặc custom `Processor` không chạy; hãy kiểm tra processor path và version/JDK compatibility.

## 7. Thực hành không cần dependency bên ngoài: tự viết annotation processor

Ví dụ dưới đây dùng **Java SE/JDK APIs chuẩn** và trình bày **bốn file Java**. Mục đích: thấy rõ source annotation, processor thực thi trong compiler và generated source được tạo ra. Để thực hành, người học tạo file ở **thư mục thử nghiệm riêng**; worker chỉ viết tài liệu Markdown đã giao, không tạo file Java trong repository này.

### 7.1. Cấu trúc dự kiến

```text
annotation-demo/
└── src/
    └── demo/
        ├── GenerateGreeting.java
        ├── HelloService.java
        ├── App.java
        └── processor/
            └── GreetingProcessor.java

Build output (tạo khi chạy demo):
build/
├── processor-classes/
├── greeting-processor.jar
├── generated/demo/HelloServiceGreeting.java
└── classes/demo/App.class
```

### 7.2. File `src/demo/GenerateGreeting.java`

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

`RetentionPolicy.SOURCE` phù hợp với annotation **chỉ có ích lúc compile**: nó không cần tồn tại trong file class của ứng dụng. Nó không biến annotation thành processor — vẫn cần `Processor` xử lý.

### 7.3. File `src/demo/processor/GreetingProcessor.java`

```java
package demo.processor;

import demo.GenerateGreeting;
import java.io.IOException;
import java.io.Writer;
import java.util.Set;
import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.annotation.processing.SupportedAnnotationTypes;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.Element;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import javax.tools.JavaFileObject;

@SupportedAnnotationTypes("demo.GenerateGreeting")
public final class GreetingProcessor extends AbstractProcessor {

    @Override
    public SourceVersion getSupportedSourceVersion() {
        // Demo đơn giản, chỉ dùng phần annotation API ổn định.
        // Không có nghĩa mọi future language feature đã được test.
        return SourceVersion.latestSupported();
    }

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {

        if (roundEnv.processingOver()) {
            return true;
        }

        for (Element element : roundEnv
                .getElementsAnnotatedWith(GenerateGreeting.class)) {

            if (!(element instanceof TypeElement type)) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "@GenerateGreeting must target a class",
                        element);
                continue;
            }

            String pkg = processingEnv.getElementUtils()
                    .getPackageOf(type).getQualifiedName().toString();
            String outputSimpleName =
                    type.getSimpleName() + "Greeting";
            String outputName = pkg + "." + outputSimpleName;

            try {
                JavaFileObject generated =
                        processingEnv.getFiler()
                                     .createSourceFile(outputName, type);
                try (Writer writer = generated.openWriter()) {
                    writer.write("package " + pkg + ";\n");
                    writer.write("public final class "
                            + outputSimpleName + " {\n");
                    writer.write("    public static String value() {\n");
                    writer.write("        return \"xin chao\";\n");
                    writer.write("    }\n");
                    writer.write("}\n");
                }
            } catch (IOException e) {
                processingEnv.getMessager().printMessage(
                        Diagnostic.Kind.ERROR,
                        "Cannot generate " + outputName
                                + ": " + e.getMessage(),
                        element);
            }
        }
        return true;
    }
}
```

**Các điểm kỹ thuật:**

- `@SupportedAnnotationTypes` xác định annotation được xử lý; `process(...)` nhận các rounds do compiler cung cấp.
- `processingEnv.getFiler().createSourceFile(...)` là **API đúng để sinh Java source**; không tự ghi vào `src/main/java` bằng file I/O tùy tiện.
- `createSourceFile` kèm **originating element** `type` giúp build tools có thông tin nguồn gốc khi đánh giá incremental processing.
- `roundEnv.processingOver()` báo round cuối; processor không sinh file mới trong round này.
- `SourceVersion.latestSupported()` cho phép demo làm việc với compiler mới khi API xử lý không phụ thuộc cú pháp đặc biệt; **processor sản phẩm phải test với JDK đích**, không tự nhận hỗ trợ mọi release tương lai.
- `getElementsAnnotatedWith(...)` tạo danh sách phần tử đã được compiler phân tích; **không dùng reflection runtime** để dò source code.
- Nếu trùng tên generated file, `Filer` có thể ném `FilerException`; đừng “chữa” bằng cách bỏ qua lỗi hoặc ghi đè output thủ công.

Đây là một processor **cố ý tối giản**, chưa đáp ứng những yêu cầu sản phẩm như generator naming collisions, options, internationalization, robust diagnostics và incremental metadata.

### 7.4. File `src/demo/HelloService.java`

```java
package demo;

@GenerateGreeting
public final class HelloService {}
```

### 7.5. File `src/demo/App.java`

```java
package demo;

public final class App {
    public static void main(String[] args) {
        System.out.println(HelloServiceGreeting.value());
    }
}
```

**`HelloServiceGreeting` không có trong source đầu vào**: processor sẽ sinh `build/generated/demo/HelloServiceGreeting.java`. Ứng dụng phụ thuộc vào file được sinh trước khi compiler kết thúc, nên đây là smoke test tốt cho chính sách annotation processing của JDK 23+.

## 8. Build demo với `javac`: trước/sau khi bật processor

Những lệnh sau dành cho **Bash trên Linux/macOS**. Trên Windows PowerShell, thay ký hiệu nối dòng `\` bằng các lệnh một dòng hoặc dùng PowerShell backtick; đường dẫn `/` có thể được Java tools xử lý nhưng tên thư mục phải đúng thực tế.

### 8.1. Build processor thành JAR độc lập

Trong thư mục `annotation-demo`:

```bash
java -version
javac -version

mkdir -p build/processor-classes build/generated build/classes

javac --release 23 \
  -d build/processor-classes \
  src/demo/GenerateGreeting.java \
  src/demo/processor/GreetingProcessor.java

jar --create \
  --file build/greeting-processor.jar \
  -C build/processor-classes .
```

**Compiler cần là JDK 23+** để chạy `--release 23`. Nếu bạn muốn processor JAR cũng chạy được bằng compiler JDK 21, biên dịch processor bằng **`--release 21`** (và kiểm tra source/API của processor không đòi JDK mới). Java 23 **không phải LTS**; trong hệ thống mới có thể dùng JDK 25 LTS làm compiler và target thích hợp.

Vì lệnh `javac` đầu tiên chỉ biên dịch **annotation + processor class** và không có processor đang được chọn, nó **không tự khởi động chính processor đó**.

### 8.2. Cố tình tắt processing để thấy lỗi

Chạy trên output sạch, trước lần compile thành công:

```bash
javac --release 23 \
  -proc:none \
  -classpath build/greeting-processor.jar \
  -d build/classes \
  src/demo/HelloService.java \
  src/demo/App.java
```

**Kỳ vọng: compile lỗi** tương tự `cannot find symbol: HelloServiceGreeting`. Đây là **negative test chủ đích**, không phải hướng dẫn để làm build ứng dụng thành công. Bỏ `-proc:none` nhưng vẫn không có processor option trên **JDK 23+** cũng sẽ không tự phát hiện/gọi processor theo mặc định.

**Chú ý:** Nếu trước đó `build/classes` hoặc `build/generated` đã chứa file tạo ra từ build cũ, classpath/sourcepath có thể khiến test “thành công giả”. **Dọn output sinh ra của riêng demo** trước khi chạy ca âm; với dự án thật, dùng `mvn clean test` hoặc `./gradlew clean test` trong đúng workspace dự án.

### 8.3. Compile thành công khi chỉ định processor đúng tên

```bash
javac --release 23 \
  -classpath build/greeting-processor.jar \
  --processor-path build/greeting-processor.jar \
  -processor demo.processor.GreetingProcessor \
  -XprintRounds -XprintProcessorInfo \
  -s build/generated \
  -d build/classes \
  src/demo/HelloService.java \
  src/demo/App.java

java -classpath build/classes demo.App
```

Kỳ vọng:

```text
xin chao
```

Output `-XprintRounds`/`-XprintProcessorInfo` còn cho biết những **annotation processing rounds và processor** tham gia; định dạng diagnostic không phải hợp đồng cố định qua JDK versions.

**Vì sao phải có cả `-classpath` lẫn `--processor-path`?**

- `-classpath build/greeting-processor.jar`: giúp **source app** tìm `demo.GenerateGreeting` trong JAR.
- `--processor-path build/greeting-processor.jar`: giúp **compiler** tìm `demo.processor.GreetingProcessor` và dependencies của nó.
- `-processor demo.processor.GreetingProcessor`: **chọn cụ thể processor**, không để compiler tùy ý chạy mọi processor trên path.
- `-s build/generated`: xác định nơi lưu **generated Java source**.
- `-d build/classes`: xác định nơi lưu **compiled class files**.

**Không cần `--enable-preview`** chỉ để dùng annotation processing. Ví dụ dùng hoàn toàn API ổn định của JDK 23–27.

### 8.4. `-proc:only` dùng để kiểm tra generation riêng

```bash
javac --release 23 \
  --processor-path build/greeting-processor.jar \
  -classpath build/greeting-processor.jar \
  -processor demo.processor.GreetingProcessor \
  -proc:only \
  -s build/generated \
  src/demo/HelloService.java
```

Lệnh này chạy **generation** mà **không tạo class output cuối cùng** như pipeline biên dịch thông thường. Có ích để chẩn đoán processor hoặc tách giai đoạn generation khi build tool hỗ trợ; không dùng nó thay thế full compilation của ứng dụng.

**Không làm production build dựa trên `-proc:only` rồi bỏ quên compile generated sources.** Đối với quy trình thông thường, dùng processing + compile trong cùng một task có thể giúp compiler giải quyết các rounds chính xác hơn.

## 9. Processor discovery và module path: biết để chọn, không bật rộng

### 9.1. Service provider discovery

Một processor JAR có thể công bố file:

```text
META-INF/services/javax.annotation.processing.Processor
```

Nội dung ví dụ:

```text
demo.processor.GreetingProcessor
```

Đây là **Java Service Provider configuration**. Nếu không có `-processor`, compiler có thể dựa vào metadata này để **phát hiện processors trên processor path được chỉ định**. Tuy nhiên, bài demo **chủ động dùng `-processor`**, nên **không cần service file** và tránh chạy nhầm processor ngoài danh sách.

Trong dự án sản phẩm, bạn có thể dùng cơ chế service discovery **trên processor path hạn chế**, nhưng vẫn nên có **allowlist tên processor** nếu build tool hỗ trợ. Chỉ đặt processor JAR lên runtime/application classpath không đáp ứng mô hình an toàn JDK 23+.

### 9.2. `--processor-module-path` dùng khi nào?

`--processor-module-path` dùng để tìm **modular annotation processors** được đóng gói và khai báo provider theo **JPMS**, chẳng hạn một module có `provides javax.annotation.processing.Processor with ...;`.

Một source module có thể có:

```java
module demo.processor {
    requires java.compiler;
    provides javax.annotation.processing.Processor
            with demo.processor.GreetingProcessor;
}
```

Đoạn trên **minh họa descriptor** cho một processor module *được đóng gói đúng cách*, không phải phần bổ sung bắt buộc của demo classpath ở mục 7. Nếu tự chuyển demo sang module path, cần điều chỉnh package exports/reads, processor module packaging và đường dẫn classes.

**Không đưa cả `--processor-path` và `--processor-module-path` một cách mù quáng**. Lựa chọn classpath-processor hoặc modular-processor phụ thuộc cách nhà phát hành artifact đóng gói và build system hỗ trợ. Maven 4 có các loại dependency khác nhau để chỉ rõ điều này.

## 10. Maven 3: pin compiler plugin và processors rõ ràng

### 10.1. Ví dụ `pom.xml` với MapStruct

Ví dụ sử dụng **Maven 3** và **Maven Compiler Plugin 3.16.0** (phiên bản plugin hiện có trong tài liệu Apache Maven tháng 11/2026). MapStruct `1.6.3` là một **phiên bản được pin để minh họa**, **không phải tuyên bố đây là bản MapStruct mới nhất**; dự án thực phải xác minh bản được duyệt và tương thích JDK/framework.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>mapstruct-demo</artifactId>
  <version>1.0.0</version>

  <properties>
    <!-- App vẫn hỗ trợ JDK 21 dù compiler dùng JDK 25. -->
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <mapstruct.version>1.6.3</mapstruct.version>
  </properties>

  <dependencies>
    <!-- API/annotations mà source sử dụng. -->
    <dependency>
      <groupId>org.mapstruct</groupId>
      <artifactId>mapstruct</artifactId>
      <version>${mapstruct.version}</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.16.0</version>
        <configuration>
          <release>${maven.compiler.release}</release>
          <!-- Chỉ định processor được phê duyệt theo FQCN. -->
          <annotationProcessors>
            <annotationProcessor>
              org.mapstruct.ap.MappingProcessor
            </annotationProcessor>
          </annotationProcessors>
          <!-- Processor + dependencies ở path riêng. -->
          <annotationProcessorPaths>
            <path>
              <groupId>org.mapstruct</groupId>
              <artifactId>mapstruct-processor</artifactId>
              <version>${mapstruct.version}</version>
            </path>
          </annotationProcessorPaths>
        </configuration>
      </plugin>
    </plugins>
  </build>
</project>
```

**Vì sao không chỉ cấu hình `<proc>full</proc>`?** Cấu hình `<annotationProcessors>` giới hạn **tên processor** được thực thi và `<annotationProcessorPaths>` giới hạn **nguồn processor**. `<proc>full</proc>` một mình có thể tái kích hoạt service discovery rộng, không phải mô hình least privilege.

Chạy dự án thực có source và POM tương ứng:

```bash
./mvnw -version
./mvnw clean verify
./mvnw dependency:tree
```

Nếu dự án **không có Maven Wrapper**, dùng `mvn` phiên bản đã duyệt, **đừng giả định `./mvnw` có trong mọi repository**. Trên Windows, launcher wrapper thường là `mvnw.cmd`.

### 10.2. Cần thêm unit test generated code

Một interface ví dụ:

```java
package com.example;

import org.mapstruct.Mapper;

@Mapper
public interface PersonMapper {
    PersonDto map(Person source);
}
```

`Person` và `PersonDto` ở đây là **các class/record model do ứng dụng cung cấp**, chưa được định nghĩa trong đoạn mã ngắn. Trong build MapStruct thật, hãy tạo chúng, sau đó kiểm tra **generated implementation** `PersonMapperImpl` tại `target/generated-sources/annotations` và test ánh xạ trường, null-handling, conversion.

**Không commit source sinh ra chỉ vì IDE chưa nhận ra class.** Hãy bảo đảm Maven build xử lý annotation trước và IDE import/reload đúng project configuration. Nếu project policy muốn version-control generated sources, cần một quy trình thống nhất để phát hiện drift và cập nhật đồng bộ.

### 10.3. Dependency Management/BOM chưa phải lockfile

Maven `dependencyManagement` và BOM giúp giữ **các version có chủ đích**. Tuy nhiên Maven 3 không tạo lockfile tương đương Gradle dependency locking như một tính năng core. Khi cần tái lập build:

- Pin Maven/compiler/plugin versions và JDK toolchain.
- Dùng **maven-enforcer-plugin** để kiểm tra Java version, plugin versions, release dependencies hoặc **dependencyConvergence** nếu phù hợp.
- Lưu/so sánh output `dependency:tree` và artifact checksums qua cơ chế CI/repository.
- Kiểm soát SNAPSHOT, version ranges và repository mirrors.
- Đánh giá processor path **riêng** ngoài runtime dependency tree.

Không coi BOM là cơ chế ngăn tự động **một artifact cùng coordinates bị thay bytes**; provenance và checksum/signature verification là lớp kiểm soát bổ sung.

## 11. Maven 4: biết cách khai báo processor mới, không bê cấu hình Maven 3

Với **Maven 4 và Maven Compiler Plugin 4.x**, tài liệu Apache Maven hiện hành khuyến nghị biểu diễn processor bằng **dependency type**:

```xml
<!-- Chỉ là phần dependencies trong pom.xml của Maven 4.
     Cần Maven 4 + maven-compiler-plugin 4.x tương thích. -->
<dependencies>
  <dependency>
    <groupId>org.mapstruct</groupId>
    <artifactId>mapstruct</artifactId>
    <version>1.6.3</version>
  </dependency>

  <dependency>
    <groupId>org.mapstruct</groupId>
    <artifactId>mapstruct-processor</artifactId>
    <version>1.6.3</version>
    <type>classpath-processor</type>
  </dependency>
</dependencies>
```

Các loại cần biết:

| Maven 4 dependency type | Ý nghĩa |
| --- | --- |
| **`processor`** | Plugin **tự đoán** nên đặt trên processor classpath hay module path. |
| **`classpath-processor`** | **Chỉ định rõ** dùng processor classpath. |
| **`modular-processor`** | **Chỉ định rõ** dùng processor module path. |

**Ưu tiên loại tường minh** khi biết cách artifact được đóng gói, vì dự đoán từ `processor` có thể không chính xác. Trong Compiler Plugin 4.x, `annotationProcessorPaths` của cách cấu hình Maven 3 đã được **deprecated**; không khuyến nghị đưa cơ chế đó làm mẫu mới cho Maven 4.

**Quan trọng với người học:** Maven 4/plugin 4.x có tiến độ phát hành và yêu cầu tương thích riêng. Đừng chỉ đổi `<type>classpath-processor</type>` trong một POM đang chạy Maven 3 và mong Maven 3 hiểu nó. Hãy **chọn nhánh cấu hình theo công cụ thực tế** và kiểm tra version plugin trước khi chuyển đổi.

**Nguồn đối chiếu:** [Apache Maven Compiler Plugin 4.x — Annotation processors](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html).

## 12. Gradle Kotlin DSL: tách API, processor và toolchain

Gradle cung cấp configuration riêng **`annotationProcessor`**; nó **không tự dùng mọi annotation processor trên `compileClasspath`**. Điều này giúp đặt processors ở classpath phù hợp ngay cả trước/sau thay đổi JDK 23.

### 12.1. Ví dụ `build.gradle.kts`

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        // JDK dùng cho javac/test tasks; cần Gradle version hỗ trợ.
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    // Artifact vẫn hỗ trợ Java 21.
    options.release.set(21)

    // Chỉ chạy processor đã được phê duyệt.
    options.compilerArgs.addAll(
        listOf("-processor", "org.mapstruct.ap.MappingProcessor")
    )
}

dependencies {
    implementation("org.mapstruct:mapstruct:1.6.3")
    annotationProcessor("org.mapstruct:mapstruct-processor:1.6.3")
}

dependencyLocking {
    lockAllConfigurations()
}
```

**Kết quả mong muốn:**

- `implementation` cho compiler/runtime nhìn thấy **`org.mapstruct.Mapper`**.
- `annotationProcessor` đặt **MapStruct processor + transitive support libraries** trên processor path.
- `options.compilerArgs -processor ...` xác định processor cần chạy.
- Toolchain chọn **JDK 25** cho tác vụ phù hợp; `options.release` giới hạn **code của ứng dụng** về Java 21.
- Dependency locking áp dụng cho các configurations được resolve; **phải ghi và commit lock state**, không chỉ thêm block này rồi giả định versions đã khóa.

**Version MapStruct 1.6.3 chỉ là ví dụ có tọa độ hợp lệ**; kiểm tra phiên bản được dự án phê duyệt và JDK/build plugin compatibility tại thời điểm triển khai. Nếu dùng generated sources từ processor khác, thêm processor đó theo đúng path/source set (kể cả `testAnnotationProcessor`).

### 12.2. Chạy và xem graph bằng Gradle Wrapper

```bash
./gradlew --version
./gradlew clean test --info

# Xem processor dependencies và transitive graph.
./gradlew dependencies --configuration annotationProcessor

# Tìm vì sao một version được chọn:
./gradlew dependencyInsight \
  --dependency mapstruct \
  --configuration compileClasspath

# Tạo/ghi lock state cho các configurations được resolve.
./gradlew dependencies --write-locks
```

Lệnh cuối **cần được kiểm tra trong multi-project builds**: task `dependencies` thường xét một project; cần chạy các tasks tương ứng từng subproject để khóa những configurations thực sự dùng. **Commit `gradle.lockfile`** và review diff khi nâng version.

Với Gradle/Kotlin DSL version khác, cần kiểm tra toolchain/JDK compatibility matrix; chạy Gradle daemon trên JDK 25 **không có nghĩa mọi bản Gradle cũ đều hỗ trợ JDK 25**. Giữ wrapper ở phiên bản được vendor/docs xác nhận hỗ trợ compiler JDK mục tiêu.

### 12.3. Generated sources nằm ở đâu?

Trong Gradle Java plugin, mặc định generated Java source thường nằm dưới:

```text
build/generated/sources/annotationProcessor/java/main/
build/generated/sources/annotationProcessor/java/test/
```

Tùy plugin/source set/task và cấu hình output directory, đường dẫn thực có thể khác. Đây là **generated output**, không phải nguồn “bí mật” phải copy vào `src/main/java`. IDE được cấu hình đúng sẽ đánh dấu thư mục generated sources hoặc dùng model từ Gradle import.

**Không dùng “thêm output path vào VCS và chép tay class” làm cách sửa lâu dài**. Sửa dependency configuration/toolchain trước.

## 13. Version catalogs, BOMs và dependency locking của Gradle

### 13.1. Version catalog làm gì?

`gradle/libs.versions.toml` có thể tập trung tọa độ thư viện:

```toml
[versions]
mapstruct = "1.6.3"

[libraries]
mapstruct-api = { module = "org.mapstruct:mapstruct", version.ref = "mapstruct" }
mapstruct-processor = { module = "org.mapstruct:mapstruct-processor", version.ref = "mapstruct" }
```

Trong `build.gradle.kts`:

```kotlin
dependencies {
    implementation(libs.mapstruct.api)
    annotationProcessor(libs.mapstruct.processor)
}
```

**Lợi ích:** cùng một version được dùng nhất quán cho API và processor; dễ review PR nâng library.

**Giới hạn:** version catalog **không tự khóa các transitive dependencies**. Nếu có conflict, Gradle có thể chọn resolved version theo constraints/platform/resolution rules. Xem `dependencyInsight`.

### 13.2. BOM/platform và processor graph

Một dependency BOM có thể điều phối một tập thư viện liên quan, nhưng với processor bạn còn phải xét riêng **processor configuration**. Nếu muốn platform constraints áp dụng cho processor graph, cần cấu hình platform/constraints cho configuration đó theo nhu cầu.

```kotlin
// Ví dụ minh họa: dùng BOM của một nhóm thư viện do dự án chọn.
dependencies {
    implementation(platform("org.example:approved-bom:1.0.0"))
    // Khi cần version alignment trên processor path:
    annotationProcessor(platform("org.example:approved-bom:1.0.0"))
}
```

**Đây là coordinates giả định** để minh họa cấu trúc Gradle, không phải BOM có thể tải về. Trong dự án thật phải thay bằng BOM **có thật và được phê duyệt**; đừng thêm nó nếu thư viện/processor đang dùng không công bố BOM phù hợp.

### 13.3. Dependency locking

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Khi ghi lock state, Gradle có thể tạo `gradle.lockfile` chứa các artifact versions đã resolve trên mỗi configuration. Nên:

1. Ghi lock state từ build environment có repositories đáng tin.
2. Commit file khóa vào VCS.
3. Review **diff của processor versions và transitives** khi upgrade.
4. Chạy CI build từ clean checkout với lock state đã commit.
5. Đánh giá thay đổi vulnerability/license/behavior trước khi chấp thuận cập nhật.
6. Không dùng `1.+`/`latest.release`/`-SNAPSHOT` cho production mà không có quy trình kiểm soát cụ thể.

**Lockfile bảo vệ version resolution, không xác minh byte content.** Kết hợp **dependency verification** để kiểm tra checksums/chữ ký.

### 13.4. Dependency verification

Gradle hỗ trợ file:

```text
gradle/verification-metadata.xml
```

Nội dung metadata có thể gồm checksums/chữ ký artifact. Một quy trình là tạo nó từ môi trường đáng tin rồi commit và áp dụng verify trong CI. **Không chấp nhận mọi checksum mới một cách tự động trong một pull request chưa review**: nếu nguồn bị thay thế, tự duyệt checksum của file độc hại sẽ phá mục tiêu kiểm tra.

Tham khảo [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/securing_dependencies.html) và [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html).

## 14. Annotation processing và generated sources: tránh cache sai

### 14.1. Processing rounds

Một processor có thể chạy nhiều **rounds**:

```mermaid
flowchart TD
    A["javac load input sources"] --> B["Round 1: Processor thấy annotations"]
    B --> C["Filer tạo generated .java"]
    C --> D["Round 2: Compiler thấy generated source"]
    D --> E{"Có source mới?"}
    E -->|"Có"| D
    E -->|"Không"| F["Final processing round"]
    F --> G["Compile classes + package artifact"]
```

Nếu processor tạo file cùng fully-qualified name ở hai rounds hoặc hai processors cùng sinh một type, `FilerException` có thể xuất hiện. **Dùng Filer đúng contract**, quản lý originating elements và chỉ tạo mỗi artifact dự định **một lần**.

### 14.2. Incremental annotation processing của Gradle

Gradle hỗ trợ hai loại processors có metadata phù hợp:

| Phân loại | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Isolating** | Generated output gắn với một annotated element riêng biệt; thay input đó chỉ cần xử lý lại phần liên quan. | Một annotated class sinh một mapper class. |
| **Aggregating** | Processor tổng hợp thông tin từ nhiều elements và tạo output dùng chung. | Registry/metadata aggregate cho toàn module. |
| **Non-incremental / dynamic** | Không công bố/không đáp ứng điều kiện incremental, hoặc chỉ phân loại ở runtime. | Gradle có thể yêu cầu full recompilation. |

Không tự tuyên bố processor ở mục 7 là **Gradle incremental isolating** chỉ vì gọi `createSourceFile(output, originatingElement)`. Với processor thực cần thêm **metadata** trong `META-INF/gradle/incremental.annotation.processors` và tuân tất cả ràng buộc Gradle, bao gồm input access, `Filer`, annotation retention và resource tracking.

**Đo performance, không đoán:** chạy `./gradlew compileJava --info` để xem liệu processor có làm toàn bộ compile bị invalidated; kiểm tra build cache keys, generated output, ABI changes và các inputs ngoài source.

### 14.3. Generated source và clean build

Những triệu chứng thường gặp:

- Build từ `clean` thất bại nhưng incremental build thành công: có khả năng **generated source/class cũ còn tồn tại**.
- IDE compile nhưng CI không: IDE có thể tự bật processing, CI không cấu hình processor.
- CI pass nhưng runtime thiếu generated implementation: processor classpath bị sai hoặc artifact packaging không bao gồm generated `.class`.
- Processor đổi version, generator output khác: incremental cache chưa invalidated đúng hoặc có **ABI/semantics change**.

Checklist:

1. Generated files do **compiler/build tool quản lý** dưới output dir.
2. Clean build trên CI **không phụ thuộc file output từ máy developer**.
3. Test có assertion rằng generated type **tồn tại và hoạt động đúng**.
4. Không dùng bản generated source đã cũ làm fallback thầm lặng.
5. Build cache chỉ được share khi input/toolchain/dependency metadata tương thích.
6. Nếu generated source có timestamp, path cục bộ hoặc hash không ổn định, cải thiện generator để có **deterministic output**.

## 15. Chẩn đoán 10 lỗi thường gặp sau khi đổi JDK hoặc processor

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `cannot find symbol: ...Impl` / `Generated...` | Processor **không chạy** vì JDK 23+ không auto-discover, hoặc processing disabled. | Chỉ định processor path và FQCN processor, kiểm tra `-XprintRounds`. |
| `Annotation processing is disabled` hoặc generated files trống | Build plugin/IDE đặt `-proc:none`, chưa khai báo processor. | Đặt processor ở scope riêng và xác nhận compile args thực tế. |
| `UnsupportedClassVersionError` khi khởi động processor | Processor JAR dùng **class-file version mới hơn compiler JVM**. | Nâng compiler JDK phù hợp hoặc chọn processor build tương thích. |
| `NoClassDefFoundError` bên trong processor | Thiếu **transitive processor dependency** trên processor path. | Đọc stack trace và processor dependency graph, không bừa thêm vào app runtime. |
| `NoSuchMethodError` ở processor hoặc ứng dụng | Version conflict, processor hỗ trợ khác API/SDK, hoặc generated code và runtime libraries lệch. | Xem `dependency:tree`/`dependencyInsight`, pin compatible versions, clean rebuild. |
| `FilerException: Attempt to recreate a file` | Processor sinh cùng type nhiều lần/rounds, hoặc hai processors cùng tạo output. | Sửa generator/round handling, kiểm tra trùng class name và service registrations. |
| Lỗi `IllegalAccessError` với `com.sun.tools.javac.*` | Processor dựa vào **javac internals**, bị ảnh hưởng module encapsulation/JDK update. | Nâng bản processor được vendor hỗ trợ hoặc thay công cụ; không mặc định dùng `--add-opens` rộng lâu dài. |
| Generated class có ở local nhưng không ở CI | IDE bật APT ngầm, CI thiếu processor config hoặc cache stale. | Tái hiện bằng clean build trên cùng wrapper/JDK, kiểm tra outputs. |
| Duplicated generated sources | IDE chạy generator riêng + build tool cũng chạy, hoặc source generated được commit/compile hai lần. | Quy định một pipeline tạo nguồn, chỉnh source roots và output dirs. |
| Processor rất chậm sau khi upgrade | Không tương thích incremental processing, annotation graph tăng hoặc version mới có overhead. | Xem compiler logs, cache behavior, isolating/aggregating metadata và benchmark. |
| `ModuleNotFoundException`/processor not found | Dùng nhầm `--processor-module-path` với classpath JAR, module chưa resolve/khai báo provider. | Kiểm tra JAR descriptor/service metadata, dùng path đúng. |
| Test chạy khi chưa generate mapper | Build ordering sai hoặc test phụ thuộc output build cũ. | Đảm bảo compile task sinh mapper trước test; thêm test từ clean. |

**Đừng sửa bằng “xóa mọi cache vĩnh viễn”**. Có thể clean một lần để **định vị lỗi**, nhưng mục tiêu là khai báo **đúng inputs/outputs và dependencies** để incremental build hoạt động đáng tin.

## 16. Security của annotation processor và dependency supply chain

### 16.1. Processor có quyền làm gì trong quá trình build?

Annotation processor chạy trong **quá trình biên dịch**, không phải trong một sandbox tự động. Nó có thể đọc file mà tiến trình build có quyền truy cập, chạy logic Java, và tùy môi trường có thể dùng network/process APIs. Vì vậy:

- Một JAR processor **là executable build-time code**, không chỉ là metadata để compiler đọc.
- Build chạy trên CI có secrets/credentials có thể làm tăng **supply-chain impact** nếu processor bị xâm nhập.
- `-proc:full` với classpath scan rộng làm giảm khả năng kiểm soát **processor nào được chạy**.
- Pin version và có checksum không thay thế **security review** hoặc vulnerability scanning.
- Không dùng repository không rõ nguồn gốc cho build tooling quan trọng.

### 16.2. Bộ nguyên tắc tối thiểu

1. **Explicit allowlist:** chỉ định processors được phê duyệt bằng `-processor` hoặc cấu hình build tool tương đương.
2. **Isolate processor path:** không để mọi runtime dependency vô tình trở thành processor.
3. **Pin/review versions:** processor, annotations, compiler plugins, wrappers và transitive dependencies.
4. **Verify origin:** nguồn artifact, checksum/signature, license và security advisories.
5. **CI least privilege:** không phát token production cho jobs biên dịch không cần; giới hạn network và workspace access.
6. **Deterministic output:** tránh generator phụ thuộc thời gian, environment secrets hoặc file ngoài declared inputs.
7. **Audit generated code:** generated source vẫn là code ứng dụng, phải test behavior và kiểm tra security.
8. **Review compiler compatibility:** đặc biệt processors gọi `com.sun.tools.javac.*` không phải supported public API của Java SE.
9. **Fail closed:** thiếu processor/expected generated classes thì fail build, không bỏ qua và phát hành artifact thiếu mã.
10. **Quản trị dependency update:** theo dõi CVEs/advisories, nâng có kiểm thử và rollback.

**Không ngụ ý `-proc:none` tự bảo vệ toàn bộ hệ thống build**: Maven/Gradle plugins, scripts và toolchains vẫn có khả năng thực thi mã. Đây là **một lớp defense-in-depth**, không phải sandbox security.

## 17. Ma trận thử nghiệm nâng từ JDK 21 lên JDK 23/25/27

| Test | JDK 21 (baseline) | JDK 23 (thay đổi gốc) | JDK 25 LTS / 27 (hiện hành) |
| --- | --- | --- | --- |
| `javac` không processor flags, processor JAR chỉ có trên classpath | Có thể tự chạy do chính sách cũ. | **Không auto-run**. | **Không auto-run**. |
| `-processor FQCN` + `--processor-path` đúng | Chạy processor được chọn. | Chạy processor được chọn. | Chạy processor được chọn. |
| `-proc:none` | Không processing. | Không processing. | Không processing. |
| `-proc:only` | Chạy generation, không compile class cuối. | Tương tự. | Tương tự. |
| `-proc:full` | Tùy update level JDK 21 có support; không cần dựa mặc định cũ. | Bật processing + compile. | Tiếp tục được hỗ trợ. |
| Toolchain JDK 25 + `--release 21` | Không áp dụng nếu compiler thật sự là 21; dùng JDK25 toolchain. | Chỉ khi compiler version đúng. | Source Java 21 chạy được nếu generated code cũng tương thích. |
| Maven3 `annotationProcessorPaths` + `annotationProcessors` | Explicit processor. | Explicit processor. | Tiếp tục hoạt động khi plugin/JDK tương thích. |
| Gradle `annotationProcessor` | Path riêng. | Path riêng. | Tiếp tục hoạt động với Gradle wrapper hỗ trợ JDK. |
| Compilation thiếu processor & clean output | Có thể sinh class ở baseline do scan cũ. | **Negative test fail** nếu App cần generated class. | Tiếp tục fail nếu không cấu hình. |
| Security test với unapproved processor trên app classpath | Có thể vô tình chạy. | Không auto-run khi không có flags; vẫn phải kiểm soát config explicit. | Vẫn cần allowlist và verification. |

**Đọc ma trận theo mục tiêu di trú:** không khuyến nghị quay lại JDK 21 để dựa vào annotation scan cũ. **Đích đúng là một cấu hình tường minh chạy ổn định trên các compiler JDK hiện hành**. Khi ứng dụng cần JDK 21 runtime, vẫn có thể build bằng JDK 25 và target `--release 21` phù hợp.

### 17.1. CI gates nên có

- **Build reproducibility:** cùng wrapper/JDK/dependency graph/approved repositories cho kết quả có thể kiểm chứng.
- **Processor execution:** log và allowlist xác định chính xác processors đã chạy.
- **Generation correctness:** generated classes tồn tại trong artifact và unit/integration tests dùng chúng pass.
- **No stale output:** `clean test` trên checkout mới pass, không lệ thuộc IDE cache.
- **Compatibility:** compile target release và chạy smoke tests trên **minimum supported runtime JDK**.
- **Security:** quét dependencies/processor/build plugins, kiểm tra provenance và không có secret exposure.
- **Performance:** theo dõi compile times và incremental/cache hit ratios sau nâng processor.
- **Failure handling:** khi annotation processing lỗi phải fail pipeline, không dùng prior outputs/skip tests.

## 18. Quy trình nâng cấp dependencies và processors có kiểm soát

### 18.1. Luồng thực hiện

```mermaid
flowchart TD
    A["Kiểm kê JDK, plugin, dependencies, processors"] --> B["Chọn compiler JDK + --release target"]
    B --> C["Pin/review API + processor versions"]
    C --> D["Tách compile/runtime/processor paths"]
    D --> E["Chỉ định processor allowlist"]
    E --> F["Clean build + inspect generated .java"]
    F --> G["Unit/integration + minimum runtime tests"]
    G --> H["Vulnerability/provenance checks"]
    H --> I["CI + canary, review lock/BOM diffs"]
    I --> J["Release + monitor + rollback"]
```

### 18.2. Checklist từng bước

1. Ghi **JDK build** bằng `java -version`/`javac -version` và build tool wrapper version.
2. Liệt kê source annotations, processor classes, JAR coordinates và owners.
3. Quyết định **minimum supported Java release**; cấu hình `--release` thay vì chỉ chỉnh `source`/`target`.
4. Cập nhật compiler/Gradle/Maven plugins tương thích JDK được chọn.
5. Giữ annotation APIs trên compile path và processors trên **processor path**.
6. Đưa processors vào **allowlist**; không dùng `-proc:full` classpath scan rộng làm giải pháp chính.
7. Pin versions trong POM/version catalog/BOM/platform; review transitive graph.
8. Bật dependency locking/verification hoặc kiểm soát resolution/provenance tương đương.
9. Tạo generated output từ **clean workspace**, xem generated sources và tests; kiểm tra không lẫn file stale.
10. Chạy test với JDK đích (25 LTS/27) và JDK runtime tối thiểu.
11. Xem logs/diagnostics khi đổi processor, đặc biệt `FilerException`, compiler internals và incremental processing.
12. Thực hiện vulnerability/license/security review; hạn chế quyền môi trường build.
13. Cập nhật CI/IDE documentation, đảm bảo developer không phải bật APT bằng thao tác bí mật riêng.
14. Publish release, theo dõi API/serialization/runtime regressions và có cách rollback version đã kiểm chứng.

### 18.3. Khi nào nâng lên JDK 25 LTS thay vì giữ JDK 23?

**JDK 23 không phải LTS**; Java 25 là LTS trong lộ trình hiện hành và Java 27 đã phát hành. Với sản phẩm mới, ưu tiên bản **JDK được nhà cung cấp hỗ trợ** và khả năng tương thích dependencies/processor, không neo production vào 23 chỉ để nghiên cứu thay đổi từ 2024.

Cơ chế **explicit annotation processing của JDK 23** tiếp tục có giá trị trên JDK mới; vì vậy **không cần chạy JDK 23 để áp dụng bài học này**.

## 19. Bài tập thực hành

1. Giải thích vì sao chuyển JDK 21 → 23 có thể khiến `GeneratedMapperImpl` biến mất dù source code không thay đổi.
2. Trong demo mục 7, biên dịch `App.java` với `-proc:none` và output sạch. Phân biệt lỗi **processor không chạy** với lỗi **processor chạy nhưng sinh code sai**.
3. Chạy demo với `-processor demo.processor.GreetingProcessor` và `--processor-path`; tìm file `HelloServiceGreeting.java`.
4. Thêm `-XprintRounds -XprintProcessorInfo`; mô tả vì sao compiler có nhiều annotation processing rounds.
5. Sửa `HelloServiceGreeting` thành tên đã tồn tại, quan sát `FilerException`; nêu cách chọn naming strategy không trùng.
6. Bỏ `-classpath build/greeting-processor.jar` nhưng giữ `--processor-path`; giải thích tại sao application source không tìm `@GenerateGreeting`.
7. Bỏ `--processor-path` nhưng giữ `-processor`; giải thích tại sao compiler có thể tìm sai processor path hoặc không tìm thấy processor.
8. Thử `-proc:only` và kiểm tra generated source có nhưng compiled application class cuối không xuất hiện.
9. Cấu hình Maven 3 với `annotationProcessorPaths` và `annotationProcessors`; kiểm tra MapStruct processor không có trên runtime classpath chỉ vì được khai báo làm processor.
10. So sánh khai báo Maven 3 `annotationProcessorPaths` với Maven 4 `<type>classpath-processor</type>`; tại sao không copy nguyên mẫu giữa hai dòng plugin?
11. Cấu hình Gradle `annotationProcessor`, Java toolchain 25, `options.release=21`; giải thích compile JDK khác minimum runtime JDK.
12. Khai báo cùng MapStruct version trong `libs.versions.toml`; dùng `dependencyInsight` giải thích một conflict giả định.
13. Bật dependency locking, tạo `gradle.lockfile` rồi cố cập nhật dependency mà không cập nhật lock; quan sát CI fail và quy trình review lock diff.
14. Chạy Gradle `compileJava --info` trước/sau khi đổi annotation input; phân biệt isolating/aggregating/non-incremental processors.
15. Thiết kế một pipeline có dependency verification và vulnerability scanning; giải thích tại sao chỉ có checksum không bảo đảm absence of vulnerabilities.
16. Đưa một processor chưa được phê duyệt lên user classpath và chạy `-proc:full` trong môi trường kiểm thử cô lập; phân tích rủi ro chạy code không mong muốn. **Không tải hoặc thực thi JAR không tin cậy thực sự**.
17. Xây matrix JDK 21/23/25/27 và processors compiled for 21/25; nêu các ô có thể phát `UnsupportedClassVersionError`.
18. Viết runbook khi generated mapper có ở máy developer nhưng không có trên CI: kiểm tra compiler args, processor path, generated output và cache.
19. Giải thích vì sao `--enable-preview` không sửa lỗi thiếu processor và vì sao `--release 21` không tự bắt processor chạy trên Java 21.
20. Lập chính sách version/update cho một ứng dụng có MapStruct, Lombok, một Maven plugin và một Gradle subproject; liệt kê owner và test bắt buộc.

## 20. Lỗi suy luận phổ biến cần tránh

| Khẳng định sai | Cách hiểu chính xác |
| --- | --- |
| “Annotation processing bị xóa từ Java 23.” | **Không**. Chỉ **tắt auto-discovery mặc định** khi không cấu hình annotation processing. |
| “Có processor JAR trên classpath thì JDK 27 sẽ tự chạy.” | **Không** nếu không có cờ opt-in; phải cấu hình rõ. |
| “Thêm `-proc:full` là an toàn và đủ.” | Nó có thể chạy **mọi processor tự phát hiện trên classpath** nếu không giới hạn path/allowlist. |
| “`-proc:none` chỉ bỏ warnings.” | Nó **tắt processing hoàn toàn**, có thể làm mất generated sources. |
| “`-proc:only` compile ứng dụng thành công.” | Nó **chỉ processing**, không tạo compiled class output cuối theo pipeline thường. |
| “`--processor-path` thay thế `-classpath` mọi trường hợp.” | Hai đường phục vụ **processor** và **source API** khác nhau. |
| “`-processor` là tên annotation.” | `-processor` nhận **fully qualified processor class name**, không phải annotation name. |
| “Java 25 compiler có `--release 21` thì processor Java 25 chạy trên JDK 21.” | Processor chạy dưới **compiler JVM**; Java 21 runtime chỉ chạy artifact khi tương thích. |
| “BOM hoặc version catalog chắc chắn pin mọi transitive version.” | **Không**. Cần kiểm tra resolved graph/lock state. |
| “Gradle `implementation` tự chạy processor.” | Java plugin có configuration **`annotationProcessor`** riêng. |
| “Processor JAR phải được ship vào runtime.” | Thường **không**; chỉ generated classes và runtime APIs thật sự cần. |
| “Maven 3 hiểu `<type>modular-processor</type>` như Maven 4.” | **Không được giả định**. Cơ chế mới gắn với Maven 4 + Compiler Plugin 4.x. |
| “JDK 23 không LTS nên quy tắc annotation processing hết giá trị.” | **Sai**. Quy tắc từ 23 vẫn có trên JDK 24–27. |
| “Annotation processor luôn incremental trong Gradle.” | Processor phải opt-in/đáp ứng hợp đồng, nếu không full recompilation có thể xảy ra. |
| “Generated sources không cần test vì do tool sinh.” | **Sai**. Đây là mã thực sự được build và có thể mang bug/security regression. |
| “`-Djava.locale.providers=COMPAT` hoặc `--add-opens` là cách sửa chung khi nâng JDK.” | Không liên quan lỗi annotation processing; tránh workaround legacy không có cơ sở. |
| “Chỉ lock versions là đã bảo vệ khỏi artifact bị tráo.” | Cần thêm checksum/signature verification và kiểm soát repositories. |
| “IDE build pass nghĩa là clean CI sẽ pass.” | IDE settings/cache có thể khác; clean CI phải là nguồn kiểm chứng. |

## 21. Nguồn chính thức và ghi nhớ

### 21.1. JDK và annotation processing

- [Oracle JDK 23 Release Notes — Annotation processing disabled by default, JDK-8321314](https://www.oracle.com/java/technologies/javase/23all-relnotes.html): thay đổi cụ thể từ Java 23.
- [Inside Java — Quality Outreach: Changes Default Annotation Processing Policy](https://inside.java/2024/06/18/quality-heads-up/): hướng chuyển đổi từ quét classpath ngầm sang opt-in.
- [Oracle JDK 23 — `javac` manpage](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html): `-proc`, `-processor`, processor paths.
- [Oracle JDK 27 — `javac` manpage](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): cơ chế annotation processing vẫn còn và cú pháp hiện hành.
- [Oracle JDK 27 — `AbstractProcessor`](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html), [`Filer`](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Filer.html), [`RoundEnvironment`](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/RoundEnvironment.html): API chuẩn cho processor, rounds và source generation.
- [Oracle JDK 27 — `SourceVersion`](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/lang/model/SourceVersion.html): hỗ trợ source-version reporting.

### 21.2. Maven và Gradle

- [Apache Maven Compiler Plugin 3.x](https://maven.apache.org/plugins/maven-compiler-plugin/): phiên bản plugin, `annotationProcessors`, `annotationProcessorPaths` và release property.
- [Apache Maven Compiler Plugin 4.x — Annotation processors](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html): `processor`, `classpath-processor` và `modular-processor` với Maven 4.
- [Apache Maven Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): direct/transitive dependencies, scopes, dependency management và BOM.
- [Apache Maven Enforcer — Built-In Rules](https://maven.apache.org/enforcer/enforcer-rules/): Java/plugin version, dependency convergence và upper bound checks.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): source sets, `annotationProcessor` và incremental processing.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `compileOnly`, `implementation` và processor configuration.
- [Gradle — Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): chọn compiler/test JDK tách khỏi Gradle daemon.
- [Gradle — Version Catalogs & Platforms](https://docs.gradle.org/current/userguide/centralizing_catalog_platform.html): phân biệt coordinate centralization và version resolution.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): quản lý resolved transitive versions và lưu lockfiles.
- [Gradle — Securing Dependencies](https://docs.gradle.org/current/userguide/securing_dependencies.html): checksum, signature và vulnerability scanning khác nhau.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): xác minh Gradle wrapper phiên bản được chọn hỗ trợ JDK build/runtime.

### 21.3. Kết luận

**Ghi nhớ:** Từ **JDK 23**, `javac` **không còn tự chạy annotation processors tìm thấy trên classpath khi thiếu chỉ thị annotation processing**. Trên **JDK 23–27**, hãy chủ động đặt processors vào **`--processor-path`** hoặc cấu hình **Maven `annotationProcessorPaths` / Maven 4 processor dependency types / Gradle `annotationProcessor`**, tốt nhất **chỉ định FQCN processor được phê duyệt**. Tách **compiler JDK**, **`--release` của artifact**, **runtime JDK** và **processor/dependency versions**; dùng BOM/catalog để quản lý coordinates nhưng kết hợp **dependency graph, lockfiles, checksum/signature và security review** để thực sự kiểm soát build. Xác minh bằng **clean CI, generated-source smoke tests và integration tests trên runtime tối thiểu**, không khôi phục classpath auto-scan rộng bằng `-proc:full` như một giải pháp bảo trì lâu dài. Java 23 là mốc thay đổi lịch sử; quy tắc tường minh và giảm đặc quyền này **vẫn có giá trị cho Java 25 LTS và Java 27**.
