# Chọn processor cụ thể và đường dẫn processor

`javac` hỗ trợ annotation processing ngay trong quá trình biên dịch. Khi cần chạy một processor cụ thể, cần xác định hai điều độc lập: **processor nào được chạy** và **javac tìm processor cùng các dependency của nó ở đâu**. JDK 27 cung cấp ba tùy chọn chính:

- `-processor`: chỉ định tên lớp triển khai `javax.annotation.processing.Processor`.
- `--processor-path`: chỉ định class path chứa processor và các thư viện phụ thuộc không theo module.
- `--processor-module-path`: chỉ định module path chứa các processor được đóng gói thành named module.

Từ **JDK 23**, `javac` không còn tự động chạy annotation processor chỉ vì tìm thấy processor trên class path. Phải có cấu hình annotation processing tường minh. Đây là thay đổi bảo mật quan trọng vì processor là mã Java được thực thi ngay trong tiến trình compiler. Bài này dùng cú pháp và hành vi của `javac` trên JDK 27; không dựa vào hành vi ngầm của JDK cũ.

## 1. Phân biệt processor, processor path và module path

Một annotation processor là một class triển khai `Processor` (thường kế thừa `AbstractProcessor`). Processor chạy trong **runtime environment của javac** để phân tích các element của mã nguồn đang biên dịch và có thể tạo source file, class file hoặc resource mới.

Có ba khái niệm cần tách biệt:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Processor name | Cần chạy implementation class nào? | `com.acme.codegen.EntityProcessor` |
| Processor path | Tìm class processor và dependency ở đâu? | `build/processor-libs/` |
| Processor module path | Tìm named module cung cấp processor ở đâu? | `build/processor-modules/` |

Sơ đồ lựa chọn:

~~~mermaid
flowchart TD
    A["Chọn annotation processor"] --> B{"Đóng gói processor theo cách nào?"}
    B -->|"JAR/class không module"| C["--processor-path"]
    B -->|"Named module"| D["--processor-module-path"]
    C --> E{"Chạy processor nào?"}
    D --> E
    E -->|"Chỉ định chính xác"| F["-processor FQCN"]
    E -->|"Tự tìm theo service metadata"| G["Service discovery"]
    F --> H["Annotation processing"]
    G --> H
~~~

Không nhầm `--processor-path` với `--class-path` hoặc `--module-path`:

- `--class-path` / `-cp` chủ yếu cung cấp class và dependency của **mã nguồn ứng dụng đang biên dịch**. Nếu không chỉ định processor path, javac cũng tìm processor trên class path này.
- `--processor-path` cung cấp class và dependency của **processor chạy trong compiler**.
- `--module-path` cung cấp module của **mã nguồn ứng dụng đang biên dịch**.
- `--processor-module-path` cung cấp named module của **processor chạy trong compiler**.

Khi processor cần thư viện phụ thuộc, hãy đặt thư viện đó trên đúng processor path hoặc processor module path. Dependency của processor không tự động trở thành dependency của mã nguồn ứng dụng.

## 2. Chỉ định processor bằng `-processor`

Cú pháp:

~~~shell
javac -processor class1[,class2,class3...] source-files
~~~

Giá trị là **tên đầy đủ của class triển khai processor** (*fully qualified class name*), phân biệt chữ hoa/chữ thường. Có thể chỉ định nhiều class bằng dấu phẩy:

~~~shell
javac -processor com.acme.codegen.EntityProcessor,com.acme.codegen.MapperProcessor src/main/java/com/acme/App.java
~~~

Khi có `-processor`, javac bỏ qua việc tự chọn processor theo discovery mặc định và chỉ chạy các processor được nêu tên. Tùy nơi đặt processor:

- Nếu dùng class-based processor path, javac tải class theo tên được chỉ định từ processor class loader.
- Nếu dùng processor module path, javac tìm các service provider trong các module đã cấu hình rồi chọn provider có tên implementation class khớp với tên được chỉ định.

Ví dụ, với processor module path, `-processor` vẫn nhận `com.acme.codegen.EntityProcessor`; nó **không nhận tên module** như `com.acme.processor`. Module name dùng để định danh module trên module path và khai báo service provider trong `module-info.java`.

### Processor name và module name khác nhau

Giả sử processor có:

- Module name: `com.acme.processor`.
- Processor class: `com.acme.codegen.EntityProcessor`.

Cấu hình đúng khi dùng module path:

~~~shell
javac --processor-module-path build/processor-modules ^
      -processor com.acme.codegen.EntityProcessor ^
      -d build/classes src/main/java/com/acme/App.java
~~~

Không viết:

~~~shell
javac --processor-module-path build/processor-modules ^
      -processor com.acme.processor ^
      -d build/classes src/main/java/com/acme/App.java
~~~

Lệnh sai vì `com.acme.processor` là module name, không phải implementation class name. Cũng không có cú pháp `module-name/class-name` cho giá trị của `-processor`.

Nếu nhiều module trên processor module path cùng cung cấp processor class có cùng fully qualified class name, việc chọn bằng `-processor` không cung cấp một bộ lọc module riêng. Thiết kế processor với implementation class name duy nhất để tránh nhập nhằng.

## 3. Dùng `--processor-path` cho processor trên class path

Dùng `--processor-path` khi processor được đóng gói như class/JAR trên class path, không phải named module.

Cú pháp chuẩn:

~~~shell
javac --processor-path path source-files
~~~

Tên alias một dấu gạch ngang vẫn được hỗ trợ:

~~~shell
javac -processorpath path source-files
~~~

Nên dùng dạng dài `--processor-path` trong cấu hình mới để phân biệt rõ với các tùy chọn class path khác.

Ví dụ:

~~~shell
javac --processor-path "tools/entity-processor.jar;tools/processor-runtime.jar" ^
      -processor com.acme.codegen.EntityProcessor ^
      -d build/classes ^
      src/main/java/com/acme/App.java
~~~

Trong ví dụ Windows Command Prompt:

- `tools/entity-processor.jar` chứa class processor.
- `tools/processor-runtime.jar` chứa dependency mà processor cần lúc chạy.
- `-processor com.acme.codegen.EntityProcessor` chọn chính xác processor.
- `-d build/classes` là nơi đặt class file do compiler tạo.

Trên Windows, các phần tử trong path list được phân cách bằng dấu chấm phẩy `;`. Trên Linux và macOS, dùng dấu hai chấm `:`. Đường dẫn chứa khoảng trắng cần được quote theo shell đang dùng.

### Khi không chỉ định `-processor-path`

Nếu không có `--processor-path` **và cũng không cấu hình `--processor-module-path`**, javac tìm processor trên user class path. User class path là giá trị của `--class-path` / `-cp`, biến môi trường `CLASSPATH` hoặc thư mục hiện hành nếu không cấu hình.

Điều đó có nghĩa một dependency ứng dụng được thêm vào `-cp` có thể đồng thời trở thành nguồn discovery processor nếu annotation processing được yêu cầu. Để build dễ kiểm soát, nên tách processor và dependency của nó ra processor path riêng:

~~~shell
javac --class-path "lib/application-api.jar" ^
      --processor-path "tools/entity-processor.jar;tools/processor-runtime.jar" ^
      -processor com.acme.codegen.EntityProcessor ^
      -d build/classes src/main/java/com/acme/App.java
~~~

Ở đây class path phục vụ type mà `App.java` tham chiếu; processor path phục vụ runtime của `EntityProcessor`.

### Discovery trên class path

Nếu không chỉ định `-processor`, javac có thể tự phát hiện processor qua service provider configuration file:

~~~text
META-INF/services/javax.annotation.processing.Processor
~~~

File này nằm trong JAR processor hoặc thư mục gốc của class path và chứa tên đầy đủ của từng implementation class, mỗi tên một dòng:

~~~text
com.acme.codegen.EntityProcessor
com.acme.codegen.MapperProcessor
~~~

Khi dùng service discovery, không cần liệt kê từng class bằng `-processor`; javac tải các provider được khai báo trên processor path. Nếu muốn chỉ chạy một tập con, hãy dùng `-processor` để nêu rõ implementation class cần chạy.

Nếu processor được chọn tường minh bằng `-processor` trên class path, javac tải class theo tên từ processor class loader; không cần service file chỉ để tìm class đã nêu tên. Tuy nhiên, nếu muốn hỗ trợ discovery tự động thì JAR vẫn phải đóng gói service file đúng vị trí.

## 4. Dùng `--processor-module-path` cho named module

Nếu processor và dependency của nó được đóng gói thành named module, dùng:

~~~shell
javac --processor-module-path path source-files
~~~

Đường dẫn này có thể chứa modular JAR hoặc thư mục các module đã được biên dịch. Module processor phải khai báo service provider trong `module-info.java`.

Ví dụ cấu trúc:

~~~text
processor-src/
└── com.acme.processor/
    ├── module-info.java
    └── com/
        └── acme/
            └── codegen/
                └── EntityProcessor.java
~~~

`module-info.java`:

~~~java
module com.acme.processor {
    requires java.compiler;

    provides javax.annotation.processing.Processor
        with com.acme.codegen.EntityProcessor;
}
~~~

`EntityProcessor.java` là implementation class public có public no-argument constructor để công cụ có thể khởi tạo:

~~~java
package com.acme.codegen;

import javax.annotation.processing.AbstractProcessor;
import javax.annotation.processing.RoundEnvironment;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.TypeElement;
import java.util.Set;

public final class EntityProcessor extends AbstractProcessor {

    public EntityProcessor() {
    }

    @Override
    public Set<String> getSupportedAnnotationTypes() {
        return Set.of("com.acme.annotation.Entity");
    }

    @Override
    public SourceVersion getSupportedSourceVersion() {
        return SourceVersion.latestSupported();
    }

    @Override
    public boolean process(
            Set<? extends TypeElement> annotations,
            RoundEnvironment roundEnv) {
        // Phân tích element và tạo source/resource nếu cần.
        return true;
    }
}
~~~

Biên dịch module processor theo cấu trúc module source path:

~~~shell
javac --module-source-path processor-src ^
      -d build/processor-modules ^
      -m com.acme.processor
~~~

Sau đó dùng module path khi biên dịch ứng dụng:

~~~shell
javac --processor-module-path build/processor-modules ^
      -processor com.acme.codegen.EntityProcessor ^
      -d build/classes ^
      src/main/java/com/acme/App.java
~~~

Tên module `com.acme.processor` được lấy từ khai báo module và được tìm trong `build/processor-modules`. Tên sau `-processor` vẫn là `com.acme.codegen.EntityProcessor`.

### Discovery trên module path

Với named module, service provider được khai báo bằng directive:

~~~java
provides javax.annotation.processing.Processor
    with com.acme.codegen.EntityProcessor;
~~~

Javac dùng service loading trên processor module path để tìm implementation của `javax.annotation.processing.Processor`. Vì vậy:

- Module phải được đặt trên `--processor-module-path`.
- Module descriptor phải khai báo `provides` cho service `javax.annotation.processing.Processor`.
- Processor class phải đáp ứng hợp đồng của `Processor`, bao gồm public no-argument constructor.
- Dependency module mà processor cần trong runtime cũng phải có mặt trên module path tương ứng.

Không dùng `META-INF/services/javax.annotation.processing.Processor` làm cấu hình chính cho named module có module descriptor rõ ràng. Với named module, dùng `provides ... with ...` trong `module-info.java`.

## 5. `-processor` và processor discovery phối hợp thế nào?

Có hai chiến lược:

| Chiến lược | Tùy chọn | Cách chọn processor |
|---|---|---|
| Explicit selection | `-processor A,B` | Chạy implementation class được nêu tên |
| Service discovery | Không chỉ định `-processor`; cấu hình path | Tìm service provider đã đăng ký trên path |

Với class path, service discovery đọc `META-INF/services/javax.annotation.processing.Processor`. Với module path, service discovery dựa vào module descriptor `provides`.

Khi dùng `-processor` cùng `--processor-module-path`, javac vẫn tìm service provider trên module path rồi lọc theo tên implementation class. Vì vậy module descriptor `provides` vẫn cần có mặt.

### Tên processor khác tên annotation mà processor hỗ trợ

Có hai loại tên thường bị nhầm:

1. **Processor implementation name:** tên class được truyền vào `-processor`, ví dụ `com.acme.codegen.EntityProcessor`.
2. **Supported annotation type name:** tên annotation interface mà processor khai báo trong `@SupportedAnnotationTypes` hoặc `getSupportedAnnotationTypes()`, ví dụ `com.acme.annotation.Entity`.

Trong môi trường module, supported annotation type có thể được viết kèm module prefix để phân biệt các annotation cùng tên nằm trong những module khác nhau:

~~~java
@SupportedAnnotationTypes({
    "com.acme.model/com.acme.annotation.Entity"
})
~~~

Module prefix trong chuỗi supported annotation type có dạng `module.name/fully.qualified.Annotation`. Đây là cách processor giới hạn annotation mà nó xử lý; nó không phải cú pháp để chọn processor module trong `-processor`.

## 6. Hành vi annotation processing từ JDK 23

Trước JDK 23, javac có thể tự quét class path và chạy processor tìm thấy ngay cả khi người dùng không truyền tùy chọn annotation processing. Từ JDK 23, hành vi ngầm đó đã bị tắt.

Trên JDK 27, annotation processing được yêu cầu khi có ít nhất một cấu hình tường minh, chẳng hạn:

- `-processor`.
- `--processor-path`.
- `--processor-module-path`.
- `-proc:full`.
- `-proc:only`.

Nếu không có cấu hình như vậy, annotation processing không tự chạy. `-proc:none` chủ động tắt annotation processing ngay cả khi có processor trên path.

### Các giá trị `-proc`

| Tùy chọn | Hành vi |
|---|---|
| `-proc:none` | Biên dịch bình thường, không chạy processor |
| `-proc:only` | Chỉ chạy annotation processing, không biên dịch tiếp source gốc và source được sinh |
| `-proc:full` | Chạy annotation processing rồi biên dịch source gốc và source được sinh |

Nếu có `-processor`, `--processor-path` hoặc `--processor-module-path`, javac đã có cấu hình tường minh để chạy annotation processing và tiếp tục biên dịch theo chế độ đầy đủ nếu không chọn `-proc:only`. Có thể dùng `-proc:full` để làm ý định rõ ràng trong build script.

Ví dụ chỉ chạy processor để kiểm tra source generation:

~~~shell
javac --processor-path tools/entity-processor.jar ^
      -processor com.acme.codegen.EntityProcessor ^
      -proc:only ^
      -s build/generated-sources ^
      src/main/java/com/acme/App.java
~~~

Ví dụ chạy processor và compile kết quả:

~~~shell
javac --processor-path tools/entity-processor.jar ^
      -processor com.acme.codegen.EntityProcessor ^
      -proc:full ^
      -s build/generated-sources ^
      -d build/classes ^
      src/main/java/com/acme/App.java
~~~

Không dựa vào mặc định của JDK 21/22 hoặc ví dụ cũ để suy ra annotation processing sẽ tự chạy trên JDK 27. Cấu hình processor rõ ràng giúp build có thể tái lập và giảm nguy cơ thực thi processor ngoài dự kiến.

## 7. Truyền option riêng cho processor

Tùy chọn `-A` chuyển một key/value tới annotation processor. Javac không diễn giải nội dung option này; processor đọc nó qua `ProcessingEnvironment.getOptions()`.

Ví dụ:

~~~shell
javac --processor-path tools/entity-processor.jar ^
      -processor com.acme.codegen.EntityProcessor ^
      -Aentity.package=com.acme.generated ^
      -Aentity.nullability=explicit ^
      -d build/classes ^
      src/main/java/com/acme/App.java
~~~

Processor đọc giá trị:

~~~java
String packageName = processingEnv.getOptions()
        .getOrDefault("entity.package", "generated");
~~~

Processor nên khai báo các key nó hỗ trợ qua `getSupportedOptions()` hoặc `@SupportedOptions`. Tên option phải là chuỗi identifier phân tách bằng dấu chấm, ví dụ `entity.package`.

Đừng nhầm `-A` với tùy chọn compiler. `-A` dành cho processor; các option như `-d`, `-s`, `--class-path` và `--module-path` được javac xử lý.

## 8. Runtime environment và compilation environment

Annotation processor thực thi trong runtime environment của javac, nhưng phân tích source/type trong compilation environment. Hai môi trường này liên quan nhưng không đồng nhất.

| Thành phần | Dùng cho |
|---|---|
| Processor path / processor module path | Class và dependency mà processor cần để chạy |
| Class path / module path | Type và library mà source đang biên dịch cần tham chiếu |
| `-J<option>` | Chuyển option cho JVM đang chạy javac, không phải để chọn processor |

Ví dụ, nếu processor dùng thư viện `processor-runtime.jar`, thư viện đó phải có trên processor path. Nếu source ứng dụng cũng tham chiếu một thư viện `application-api.jar`, thư viện đó phải có trên class path hoặc module path của compilation.

Nếu processor cần thêm cấu hình cho JVM chạy javac, có thể truyền option cho runtime bằng tiền tố `-J`. Không dùng `-J` thay cho `--processor-path` hoặc `--processor-module-path`.

## 9. Quy trình chọn processor trong dự án

Có thể dùng trình tự sau để cấu hình một build rõ ràng:

1. **Xác định artifact:** processor là class/JAR trên class path hay named module?
2. **Xác định implementation class:** ghi lại fully qualified class name triển khai `Processor`.
3. **Liệt kê dependency runtime:** bảo đảm mọi thư viện mà processor cần đều nằm trên processor path tương ứng.
4. **Chọn cơ chế discovery:** dùng `-processor` nếu muốn chạy một tập class chính xác; dùng service discovery nếu muốn chạy các provider được đăng ký.
5. **Kiểm tra metadata:** class path cần service file khi discovery; named module cần `provides javax.annotation.processing.Processor with ...`.
6. **Bật processing rõ ràng:** dùng một trong các tùy chọn processor/path hoặc `-proc:full`/`-proc:only`.
7. **Chọn output:** dùng `-s` cho generated source và `-d` cho class file.
8. **Đưa dependency ứng dụng vào compilation path:** processor path không thay thế class path/module path của source.
9. **Kiểm tra build sạch:** xóa output cũ, chạy lại compiler và xác nhận processor được gọi đúng một cách có chủ đích.

Ví dụ cấu hình classpath được khuyến nghị khi chỉ muốn chạy một processor:

~~~shell
javac --class-path "lib/application-api.jar" ^
      --processor-path "tools/entity-processor.jar;tools/processor-runtime.jar" ^
      -processor com.acme.codegen.EntityProcessor ^
      -proc:full ^
      -Aentity.package=com.acme.generated ^
      -s build/generated-sources ^
      -d build/classes ^
      src/main/java/com/acme/App.java
~~~

Ví dụ cấu hình module path:

~~~shell
javac --module-path build/application-modules ^
      --processor-module-path build/processor-modules ^
      -processor com.acme.codegen.EntityProcessor ^
      -proc:full ^
      -s build/generated-sources ^
      -d build/classes ^
      --module-source-path app-src ^
      -m com.acme.app
~~~

Ví dụ thứ hai giả định `app-src/com.acme.app/` chứa source của module ứng dụng `com.acme.app`, các processor module đã khai báo `provides` đúng service và dependency của processor đã có trên processor module path. Đường dẫn `--module-path` là module dependency của ứng dụng; `--processor-module-path` là module chạy trong compiler.

## 10. Các lỗi cấu hình thường gặp

- **Dùng module name sau `-processor`:** option cần implementation class name, không phải module name.
- **Dùng `--module-path` để tìm processor:** hãy dùng `--processor-module-path` cho processor module.
- **Đặt processor trên class path nhưng quên service file:** service discovery không thể tìm provider nếu thiếu `META-INF/services/javax.annotation.processing.Processor`. Nếu chọn tường minh bằng `-processor`, class cần tải được từ processor class loader.
- **Đóng gói named module nhưng thiếu `provides`:** service loader không có provider để phát hiện.
- **Chỉ thêm processor JAR vào `-cp` rồi mong nó tự chạy trên JDK 27:** từ JDK 23 phải có cấu hình annotation processing tường minh.
- **Thiếu dependency của processor:** compiler có thể tìm thấy implementation class nhưng thất bại khi khởi tạo hoặc chạy vì thiếu thư viện runtime.
- **Nhầm processor path với compilation path:** dependency của processor và dependency của ứng dụng thuộc hai môi trường khác nhau.
- **Dùng `-proc:none` đồng thời với mong muốn chạy processor:** tùy chọn này chủ động tắt annotation processing.
- **Dùng `-proc:only` nhưng mong có class file ứng dụng:** chế độ này chỉ xử lý annotation, không thực hiện bước compile tiếp theo.
- **Đặt nhầm module prefix trong `@SupportedAnnotationTypes`:** module prefix dùng để giới hạn annotation type; nó không chọn processor implementation.

## 11. Checklist review cấu hình javac

- [ ] Xác định processor là class/JAR trên class path hay named module.
- [ ] Ghi đúng fully qualified implementation class name cho `-processor`.
- [ ] Dùng `--processor-path` cho processor classpath và dependency không module.
- [ ] Dùng `--processor-module-path` cho named processor modules.
- [ ] Với classpath discovery, kiểm tra `META-INF/services/javax.annotation.processing.Processor`.
- [ ] Với module discovery, kiểm tra directive `provides javax.annotation.processing.Processor with ...`.
- [ ] Chọn rõ explicit processor list hoặc service discovery.
- [ ] Có cấu hình annotation processing tường minh trên JDK 23 trở lên.
- [ ] Chọn đúng `-proc:full`, `-proc:only` hoặc `-proc:none`.
- [ ] Đặt dependency ứng dụng trên class path/module path và dependency processor trên processor path/module path tương ứng.
- [ ] Kiểm tra `-A` options và output `-s`/`-d`.
- [ ] Không dựa vào hành vi implicit discovery trước JDK 23.

## Tài liệu tham khảo

- [The javac Command — Java SE 27, Standard Options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [The javac Command — Java SE 27, Annotation Processing](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Processor — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Processor.html)
- [AbstractProcessor — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html)
- [ProcessingEnvironment — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html)
- [JDK 23 Release Notes — Annotation processing in javac disabled by default](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html)
- [Inside.java — JDK 23 changes default annotation processing policy](https://inside.java/2024/06/18/quality-outreach-heads-up/)
- [JDK Compiler source — JavacProcessingEnvironment](https://github.com/openjdk/jdk/blob/master/src/jdk.compiler/share/classes/com/sun/tools/javac/processing/JavacProcessingEnvironment.java)

