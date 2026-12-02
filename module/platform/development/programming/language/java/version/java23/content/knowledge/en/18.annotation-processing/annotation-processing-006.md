# Annotation processing

## Không dựa vào tự phát hiện processor trên classpath mặc định

Từ **JDK 23**, `javac` không còn tự động tìm và chạy mọi annotation processor nằm trên compile classpath khi người dùng không cấu hình gì. Muốn chạy processor, build phải thể hiện ý định rõ ràng bằng cách chỉ định processor, chỉ định processor path/module path hoặc bật annotation processing bằng `-proc:full` hay `-proc:only`.

Thay đổi này vẫn áp dụng trong **JDK 27**. Đây là thay đổi mặc định của compiler, không phải một preview feature. Mục tiêu là tránh chạy mã processor ngoài dự kiến chỉ vì một dependency bắc cầu đưa processor vào classpath. Annotation processor là mã Java thực thi ngay trong quá trình build, nên cần được xem như một thành phần có thể thực thi mã trong môi trường build.

### 1. Hành vi trước và từ JDK 23

Trước JDK 23, `javac` mặc định tìm processor trên classpath và chạy các processor được phát hiện nếu có annotation phù hợp. Vì thế, một thư viện được thêm vào compile classpath có thể vô tình mang theo processor và làm thay đổi kết quả biên dịch.

Từ JDK 23, annotation processing chỉ chạy khi có cấu hình hoặc yêu cầu tường minh. Nếu không có tùy chọn liên quan đến annotation processing, compiler chỉ biên dịch mã nguồn và không tự quét classpath để chạy processor.

| Phiên bản compiler | Không có tùy chọn annotation processing | Hành vi |
|---|---|---|
| JDK 22 trở xuống | Không cấu hình processor | `javac` mặc định tìm processor trên classpath và có thể chạy chúng. |
| JDK 23 trở lên, gồm JDK 27 | Không cấu hình processor | Annotation processing bị tắt mặc định; compiler chỉ biên dịch. |
| JDK 23 trở lên | Có `--processor-path`, `--processor-module-path`, `-processor`, `-proc:full` hoặc `-proc:only` | Annotation processing được yêu cầu; compiler tìm processor theo cấu hình tương ứng. |

JDK 21 và 22 đã phát cảnh báo khi phát hiện cách dùng annotation processing ngầm theo mặc định, để dự án có thời gian chuẩn bị. JDK 23 thay đổi hành vi mặc định chính thức. Thay đổi này được ghi trong JDK 23 Release Notes, mục `Annotation processing in javac disabled by default` (JDK-8321314).

### 2. Các tùy chọn `javac` cần phân biệt

JDK 27 hỗ trợ ba giá trị chính cho `-proc`:

| Tùy chọn | Ý nghĩa |
|---|---|
| `-proc:none` | Không chạy annotation processor; vẫn biên dịch mã nguồn bình thường. |
| `-proc:only` | Chỉ chạy annotation processing, không thực hiện bước biên dịch cuối cùng. |
| `-proc:full` | Chạy annotation processing rồi biên dịch mã nguồn gốc và mã được sinh ra. |

Trong JDK 23+, nếu không chỉ định một tùy chọn khác yêu cầu annotation processing, mặc định là không xử lý annotation. Các tùy chọn yêu cầu xử lý gồm:

- `--processor-path` hoặc `-processorpath`: chỉ định classpath dùng để tìm processor; đồng thời yêu cầu bật annotation processing.
- `--processor-module-path`: chỉ định module path dùng để tìm processor dạng module; đồng thời yêu cầu bật annotation processing.
- `-processor`: chỉ định tên đầy đủ của processor cần chạy; bỏ qua cơ chế discovery mặc định.
- `-proc:full` hoặc `-proc:only`: bật xử lý annotation theo chế độ được chọn.
- `-proc:none`: tắt xử lý annotation, kể cả khi compile classpath có processor.

Điểm dễ nhầm là JDK 23+ **không xóa khả năng tìm processor trên classpath**. Nếu annotation processing đã được yêu cầu nhưng không có `--processor-path`, `javac` vẫn dùng user classpath làm đường tìm processor dự phòng. Điều đã thay đổi là compiler không tự yêu cầu xử lý annotation chỉ vì tìm thấy processor ở đó.

### 3. Ma trận discovery và đường tìm processor

| Cấu hình | Annotation processing có chạy? | Nơi tìm processor |
|---|---|---|
| Không có tùy chọn annotation processing | Không, từ JDK 23+ | Không tự discovery trên classpath. |
| `--processor-path build/processors` | Có | Chỉ trên processor path đã chỉ định; discovery qua service provider configuration. |
| `--processor-module-path build/processor-modules` | Có | Trên processor module path; module provider được khai báo bằng `provides`. |
| `-processor com.acme.MyProcessor` | Có | Chạy processor được nêu tên; bỏ qua discovery mặc định. |
| `-proc:full` hoặc `-proc:only`, không có processor path | Có | User classpath được dùng làm đường tìm processor; service file vẫn được dùng để discovery. |
| `-proc:none` | Không | Không tìm và không chạy processor. |

Do đó, nếu chỉ thêm `processor.jar` vào `--class-path` rồi gọi `javac` trên JDK 27, processor không tự chạy. Nếu muốn dùng classpath làm đường tìm processor theo cách tương thích cũ, phải yêu cầu rõ bằng `-proc:full` hoặc `-proc:only`; tuy nhiên cách này có thể discovery và gọi mọi processor phù hợp annotation được tìm thấy trên classpath, chứ không giới hạn ở processor mà dự án định dùng.

### 4. `META-INF/services` dùng khi nào?

Khi processor được đóng gói trên classpath, `javac` dùng cơ chế service provider lookup để phát hiện implementation của `javax.annotation.processing.Processor`. Trong JAR của processor cần có file:

```text
META-INF/services/javax.annotation.processing.Processor
```

Nội dung file là tên đầy đủ của từng processor, mỗi tên trên một dòng:

```text
com.acme.processor.EntityMetamodelProcessor
com.acme.processor.ConfigurationProcessor
```

JAR có thể chứa một hoặc nhiều processor. Nếu file service không có trong JAR, hoặc tên class trong file sai, cơ chế tự discovery không tìm thấy implementation đó. Khi cần bỏ qua discovery và chỉ định processor trực tiếp, dùng `-processor`.

Ví dụ cấu trúc một processor JAR:

```text
entity-processor.jar
|-- com/acme/processor/EntityMetamodelProcessor.class
|-- com/acme/processor/ConfigurationProcessor.class
`-- META-INF/services/
    `-- javax.annotation.processing.Processor
```

Processor cần có public no-argument constructor để compiler tạo instance theo hợp đồng `javax.annotation.processing.Processor`. Thông thường processor kế thừa `AbstractProcessor`, khai báo annotation được hỗ trợ và triển khai `process(...)`.

Với processor dạng named module trên `--processor-module-path`, module khai báo provider trong `module-info.java` thay vì dựa vào file service của classpath:

```java
module com.acme.entity.processor {
    requires java.compiler;

    provides javax.annotation.processing.Processor
        with com.acme.processor.EntityMetamodelProcessor;
}
```

Không nhầm `META-INF/services/javax.annotation.processing.Processor` với file service dành cho ứng dụng runtime. Đây là metadata để compiler tìm processor trong lúc biên dịch; processor không tự động được đưa vào runtime classpath của ứng dụng.

### 5. Phân biệt compile classpath và processor path

Hai đường dẫn có vai trò khác nhau, dù đều có thể chứa JAR:

| Đường dẫn | Dùng để làm gì? | Ai sử dụng? |
|---|---|---|
| `--class-path` (`-cp`, `-classpath`) | Tìm class và annotation type mà mã nguồn đang biên dịch tham chiếu đến. | Môi trường phân tích/biên dịch mã nguồn của `javac`. |
| `--processor-path` (`-processorpath`) | Tìm và nạp class processor cùng dependency cần thiết để processor chạy. | Môi trường thực thi của compiler trong lúc annotation processing. |
| `--processor-module-path` | Tìm processor được đóng gói thành module. | Môi trường module dùng để nạp processor. |

`javac` phân biệt compilation environment và runtime environment của chính compiler. Processor chạy trong tiến trình `javac`, vì vậy thư viện mà processor cần để thực thi phải có trên processor path hoặc processor module path. Trong khi đó, annotation type được mã nguồn ứng dụng import và sử dụng phải có trên compile classpath/module path của mã nguồn.

Ví dụ một thư viện có hai phần:

- `acme-annotations.jar`: chứa `@GenerateEntity`, ứng dụng cần nó để biên dịch mã nguồn.
- `acme-processor.jar`: chứa `EntityMetamodelProcessor`, compiler cần nó để chạy annotation processing.

Khi đó, có thể đặt annotation API trên compile classpath và processor trên processor path. Nếu hai phần nằm chung một artifact, vẫn nên khai báo artifact đó ở đúng cả hai cấu hình khi ứng dụng vừa cần import annotation vừa cần chạy processor.

Không nên đặt processor vào `implementation` hoặc compile classpath rồi chờ JDK 23+ tự chạy. Việc có mặt trên compile classpath chỉ có nghĩa compiler có thể tìm các type cần để biên dịch; nó không còn là yêu cầu ngầm bật annotation processing.

### 6. Ví dụ `javac` với service discovery tường minh

Giả sử `entity-processor.jar` đã được build và chứa file `META-INF/services/javax.annotation.processing.Processor` như phần trên. Lệnh sau yêu cầu compiler tìm processor trên đường dẫn đã chỉ định:

```bash
javac \
  --class-path "lib/acme-annotations.jar" \
  --processor-path "build/entity-processor.jar;lib/processor-runtime.jar" \
  -s build/generated-sources \
  -d build/classes \
  src/main/java/com/acme/App.java
```

Trong ví dụ trên:

- `--class-path` cung cấp annotation type mà `App.java` tham chiếu.
- `--processor-path` cung cấp processor JAR và dependency lúc processor chạy.
- `-s` chỉ định thư mục nhận source file được sinh ra.
- `-d` chỉ định thư mục nhận class file.
- Chỉ định `--processor-path` đã là yêu cầu tường minh để chạy annotation processing; không cần thêm `-proc:full` chỉ để bật xử lý.

Ví dụ dùng dấu `;` làm path separator phù hợp Windows. Trên Linux/macOS, thay dấu `;` trong các path list bằng `:`.

Các dấu `\` ở cuối dòng trong những lệnh trên là cú pháp nối dòng của Bash. Trong PowerShell, có thể nhập mỗi lệnh thành một dòng hoặc dùng dấu backtick để nối dòng; giữ nguyên dấu `;` làm path separator trên Windows.

Nếu muốn chỉ định tên processor thay cho service discovery:

```bash
javac \
  --class-path "lib/acme-annotations.jar" \
  --processor-path "build/entity-processor.jar;lib/processor-runtime.jar" \
  -processor com.acme.processor.EntityMetamodelProcessor \
  -s build/generated-sources \
  -d build/classes \
  src/main/java/com/acme/App.java
```

Khi dùng `-processor`, `javac` chạy các class được liệt kê và bỏ qua default discovery. Processor vẫn phải có thể được nạp từ processor path hoặc đường tìm thích hợp. Cách này hữu ích khi muốn khóa chính xác processor được phép chạy trong build.

### 7. Vì sao không nên dùng `-proc:full` để thay cấu hình processor?

`-proc:full` vẫn hợp lệ trên JDK 27. Nó yêu cầu chạy annotation processing rồi biên dịch. Nếu không có processor path riêng, user classpath trở thành đường tìm processor. Vì vậy, nó có thể khôi phục hành vi gần giống trước JDK 23:

```bash
javac -proc:full \
  --class-path "lib/acme-annotations.jar;lib/third-party.jar" \
  -d build/classes \
  src/main/java/com/acme/App.java
```

Lệnh này có thể discovery và gọi các processor phù hợp annotation trên classpath, kể cả processor được mang vào qua dependency bắc cầu mà nhóm phát triển không chủ định sử dụng. Đây là lý do JDK 23 thay đổi mặc định.

Chỉ dùng `-proc:full` khi thực sự muốn cho phép discovery trên classpath và đã kiểm soát toàn bộ dependency trên đó. Với build có yêu cầu bảo mật hoặc tái lập, nên khai báo processor cụ thể bằng processor path/module path và/hoặc `-processor`.

### 8. Cấu hình Maven: phân biệt Compiler Plugin 3.x và 4.x

Thay đổi mặc định đến từ JDK compiler; cách khai báo dependency processor lại phụ thuộc phiên bản Maven Compiler Plugin. Không đồng nhất phiên bản JDK với phiên bản Maven hoặc phiên bản plugin.

#### Maven 3 với Maven Compiler Plugin 3.x

Nhánh plugin 3.x hỗ trợ `<annotationProcessorPaths>` từ phiên bản 3.5. Có thể khai báo processor artifact cùng dependency của nó tại đây:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.16.0</version>
    <configuration>
        <annotationProcessorPaths>
            <path>
                <groupId>com.acme</groupId>
                <artifactId>entity-processor</artifactId>
                <version>${acme.version}</version>
            </path>
        </annotationProcessorPaths>
    </configuration>
</plugin>
```

Nếu muốn chỉ chạy processor cụ thể theo class name, plugin 3.x cũng hỗ trợ `<annotationProcessors>`:

```xml
<configuration>
    <annotationProcessorPaths>
        <path>
            <groupId>com.acme</groupId>
            <artifactId>entity-processor</artifactId>
            <version>${acme.version}</version>
        </path>
    </annotationProcessorPaths>
    <annotationProcessors>
        <annotationProcessor>com.acme.processor.EntityMetamodelProcessor</annotationProcessor>
    </annotationProcessors>
</configuration>
```

`<annotationProcessorPaths>` xác định nơi compiler tìm processor; nếu JAR có service descriptor, discovery có thể tìm các processor được đăng ký ở đó. `<annotationProcessors>` xác định class name cụ thể và bỏ qua discovery mặc định.

Maven Compiler Plugin 3.x cũng có cấu hình `<proc>full</proc>` hoặc property `maven.compiler.proc=full`. Đây là cách yêu cầu xử lý annotation trên compiler, nhưng nếu không khai báo danh sách/path riêng thì có thể mở lại discovery trên compile classpath. Chỉ dùng khi đó là chủ ý của dự án.

#### Maven 4 với Maven Compiler Plugin 4.x

Nhánh Maven Compiler Plugin 4.x chuyển sang khai báo processor như dependency. Cấu hình `<annotationProcessorPaths>` cũ được đánh dấu deprecated và sẽ được thay thế:

```xml
<dependencies>
    <dependency>
        <groupId>com.acme</groupId>
        <artifactId>entity-processor</artifactId>
        <version>${acme.version}</version>
        <type>classpath-processor</type>
    </dependency>
</dependencies>
```

Các loại dependency liên quan:

- `processor`: để plugin tự xác định vị trí phù hợp cho processor.
- `classpath-processor`: đặt processor trên processor classpath.
- `modular-processor`: đặt processor trên processor module path.

Chọn `classpath-processor` hoặc `modular-processor` khi dự án muốn chỉ rõ cách nạp processor. Maven 4 và Compiler Plugin 4.x là nhánh cấu hình mới; không sao chép dependency type này vào cấu hình Maven 3/plugin 3.x cũ. Ngược lại, không nên bắt đầu cấu hình mới trên plugin 4.x bằng `<annotationProcessorPaths>` đã deprecated.

Tại tài liệu hiện hành được tham khảo cho bài này, Maven Compiler Plugin `4.0.0-beta-5` yêu cầu Maven `4.0.0-rc-6`; nhánh plugin 4.x vẫn là bản beta. Nếu dự án đang dùng Maven 3, tiếp tục dùng plugin 3.x tương thích với Maven 3 thay vì nâng riêng cấu hình dependency type của plugin 4.x.

### 9. Cấu hình Gradle: dùng configuration `annotationProcessor`

Gradle Java Plugin tách riêng compile classpath và annotation processor path. Cấu hình `annotationProcessor` là nơi khai báo processor cho source set chính; Gradle không chạy processor chỉ vì một dependency có mặt trên compile classpath.

Ví dụ với Kotlin DSL:

```kotlin
dependencies {
    // Ứng dụng import annotation nên cần annotation API khi biên dịch.
    compileOnly("com.acme:entity-annotations:1.0")

    // Processor chỉ được dùng trong compile task.
    annotationProcessor("com.acme:entity-processor:1.0")

    // Processor cho source set test, nếu test cũng cần xử lý annotation.
    testAnnotationProcessor("com.acme:entity-processor:1.0")
}
```

Nếu cùng một artifact chứa cả annotation API và processor, có thể khai báo artifact đó ở cả `compileOnly` và `annotationProcessor`. Nếu artifact chỉ chứa processor và source không import annotation type từ nó, chỉ cần `annotationProcessor`.

Với Groovy DSL:

```groovy
dependencies {
    compileOnly 'com.acme:entity-annotations:1.0'
    annotationProcessor 'com.acme:entity-processor:1.0'
    testAnnotationProcessor 'com.acme:entity-processor:1.0'
}
```

`annotationProcessor` là configuration dependency; `annotationProcessorPath` trên source set/JavaCompile task là đường dẫn được Gradle chuyển cho compiler. Tên gần giống nhau nhưng một bên dùng để khai báo dependency, bên còn lại là file collection/path mà compile task sử dụng.

Đừng khai báo processor bằng `implementation` hoặc `compileOnly` với kỳ vọng Gradle sẽ tự discovery từ compile classpath. Gradle tách processor path để tránh processor làm mất lợi ích compile avoidance và để kiểm soát rõ mã chạy trong quá trình compile.

### 10. Chẩn đoán khi processor không chạy

Nếu annotation có trong source nhưng code không được sinh, hãy kiểm tra theo thứ tự:

1. **JDK thực sự chạy compiler:** xác định JDK của Maven/Gradle toolchain hoặc `javac` trên PATH. `--release 23` chỉ chọn mức ngôn ngữ/API và bytecode đích; nó không khôi phục chính sách mặc định của compiler JDK 22 nếu compiler thực tế là JDK 27.
2. **Có yêu cầu annotation processing chưa:** từ JDK 23, cần `--processor-path`, `--processor-module-path`, `-processor`, `-proc:full` hoặc `-proc:only`. Kiểm tra có vô tình đặt `-proc:none` hay không.
3. **Processor có ở đúng path không:** JAR processor phải nằm trên processor path/module path mà build tool chuyển cho compiler; chỉ có trên compile classpath là chưa đủ.
4. **Service descriptor có đúng không:** kiểm tra JAR có `META-INF/services/javax.annotation.processing.Processor`, file không rỗng và tên class chính xác.
5. **Đã chọn đúng cách đóng gói chưa:** classpath processor dùng service descriptor; named module processor dùng `provides ... with ...` trong `module-info.java` và processor module path.
6. **Processor có hỗ trợ annotation/source version không:** kiểm tra `@SupportedAnnotationTypes`, `getSupportedAnnotationTypes()`, `@SupportedSourceVersion` và logic `process(...)`.
7. **Dependency của processor có đủ không:** dependency lúc processor chạy phải có trên processor path, kể cả khi chúng không cần cho source code của ứng dụng.

Để quan sát processor và các vòng xử lý, có thể dùng:

```bash
javac \
  --processor-path build/entity-processor.jar \
  -XprintProcessorInfo \
  -XprintRounds \
  -d build/classes \
  src/main/java/com/acme/App.java
```

`-XprintProcessorInfo` hiển thị processor được gọi và annotation mà nó xử lý; `-XprintRounds` hiển thị các vòng annotation processing. Đây là công cụ chẩn đoán của `javac`, không thay thế cấu hình processor path.

### 11. Khai báo tường minh giúp build an toàn và tái lập

Khai báo processor tường minh đem lại một số lợi ích:

- **Giảm thực thi ngoài dự kiến:** một thư viện runtime hoặc compile-time thông thường không vô tình chạy processor chỉ vì nó chứa service descriptor.
- **Kiểm soát dependency:** nhóm phát triển biết processor nào được chạy và phiên bản nào được phép chạy.
- **Tái lập build:** cùng một cấu hình processor path và phiên bản dependency giúp các máy developer và CI dùng cùng tập processor.
- **Tách trách nhiệm:** annotation API phục vụ compile source, processor artifact phục vụ code generation.
- **Dễ điều tra lỗi:** có thể xác định processor nào tạo source file, từ JAR nào và qua cấu hình nào.

Annotation processor chạy trong môi trường build với quyền của tiến trình build. Một processor không tin cậy có thể đọc file, biến môi trường hoặc thực hiện các hành động khác mà tài khoản build được phép. Vì vậy, không đưa processor không rõ nguồn gốc vào processor path; nên khóa phiên bản, kiểm tra nguồn cung cấp và giữ danh sách processor được phép chạy ở mức tối thiểu.

### 12. Trạng thái hiện hành cần nhớ

| Thành phần | Trạng thái/hành vi hiện hành |
|---|---|
| JDK 23+ `javac` | Không chạy annotation processing tự động nếu không có yêu cầu/cấu hình tường minh. |
| JDK 27 `javac` | Hỗ trợ `-proc:none`, `-proc:only`, `-proc:full`, `-processor`, `--processor-path`, `--processor-module-path`; service discovery vẫn được dùng khi compiler được yêu cầu tìm processor. |
| Classpath fallback | Vẫn tồn tại nếu annotation processing đã được yêu cầu và không chỉ định processor path. Không phải hành vi tự động mặc định. |
| Maven 3 + Compiler Plugin 3.x | Dùng `annotationProcessorPaths` và/hoặc `annotationProcessors`. |
| Maven 4 + Compiler Plugin 4.x | Khai báo processor bằng dependency type `processor`, `classpath-processor` hoặc `modular-processor`; `annotationProcessorPaths` đã deprecated. |
| Gradle Java Plugin | Khai báo processor trong `annotationProcessor`/`testAnnotationProcessor`; compile classpath và processor path được tách riêng. |

Khi nâng JDK, hãy kiểm tra compiler JDK và cấu hình build tool thực tế. Đừng dựa vào việc một processor có mặt trong compile classpath để suy ra nó sẽ chạy.

### Tài liệu tham khảo chính thức

- [JDK 23 Release Notes — Annotation processing in javac disabled by default (JDK-8321314)](https://www.oracle.com/java/technologies/javase/23all-relnotes.html)
- [The javac Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Processor — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Processor.html)
- [Quality Outreach: JDK 23 Changes Default Annotation Processing Policy](https://inside.java/2024/06/18/quality-heads-up/)
- [Apache Maven Compiler Plugin 3.16.0 — Annotation Processor Paths](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
- [Apache Maven Compiler Plugin 4.x — Annotation Processors](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html)
- [Apache Maven Compiler Plugin 4.x — compile goal](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/compile-mojo.html)
- [Gradle Java Library Plugin — Declaring an annotation processor](https://docs.gradle.org/current/userguide/java_library_plugin.html#sec:java_library_annotation_processor)
- [Gradle Java Plugin — Source sets and annotationProcessorPath](https://docs.gradle.org/current/userguide/java_plugin.html)
