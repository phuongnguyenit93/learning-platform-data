# Kiểm tra cấu hình annotation processor sau nâng JDK

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích thay đổi từ JDK 23 khiến annotation processing không còn tự động quét classpath như trước.
- Chỉ định rõ processor cần chạy bằng `-processor`, processor classpath hoặc processor module path.
- Phân biệt `-proc:none`, `-proc:only` và `-proc:full`.
- Cấu hình annotation processor trong Maven 3/Compiler Plugin 3.x, Maven 4/Compiler Plugin 4.x và Gradle.
- Phân biệt JDK chạy compiler/processor với phiên bản Java mục tiêu qua `--release`.
- Kiểm tra generated source, tương thích processor và các phụ thuộc của processor.
- Tạo clean CI build có thể tái lập, không phụ thuộc generated source cũ còn sót lại.

## Vì sao cần kiểm tra annotation processor sau khi nâng JDK?

Annotation processor là thành phần chạy trong giai đoạn biên dịch. Nó đọc annotation và mô hình chương trình qua API `javax.annotation.processing` và `javax.lang.model`, sau đó có thể sinh thêm source, class, resource hoặc thông báo lỗi. Các thư viện như Lombok, MapStruct, Dagger, Hibernate Processor và AutoService thường sử dụng cơ chế này.

Từ JDK 23, `javac` thay đổi cách phát hiện và chạy annotation processor vì lý do bảo mật. Trước JDK 23, compiler mặc định quét classpath và chạy các processor tìm thấy. Từ JDK 23 trở đi, nếu build không cấu hình annotation processing một cách tường minh, compiler sẽ không tự chạy processor chỉ vì JAR của nó tình cờ xuất hiện trên compile classpath.

Thay đổi này có hai hệ quả khi nâng JDK:

- **Build cũ có thể ngừng sinh mã:** project vẫn compile nhưng các kiểu được tạo bởi processor như mapper, metamodel hoặc implementation có thể không còn tồn tại.
- **Build cần giới hạn processor được phép chạy:** annotation processor là code thực thi trên máy build. Việc tự động chạy mọi processor được tìm thấy trên classpath có thể cho phép một dependency không mong muốn thực thi mã trong quá trình build.

Vì vậy, sau khi nâng lên JDK 23+, hãy khai báo processor rõ ràng, tách dependency processor khỏi dependency của ứng dụng và xác minh kết quả bằng clean build.

## Quy tắc phát hiện processor từ JDK 23+

JDK 27 `javac` yêu cầu có ít nhất một cấu hình annotation processing rõ ràng trước khi chạy processor. Các cách yêu cầu xử lý annotation gồm:

- `-processor`: chỉ định tên class của processor cần chạy.
- `--processor-path`: chỉ định classpath để tìm processor.
- `--processor-module-path`: chỉ định module path để tìm processor dạng module.
- `-proc:only` hoặc `-proc:full`: bật annotation processing theo chế độ tương ứng.
- `-proc:none`: tắt annotation processing.

Nếu không có tùy chọn nào yêu cầu annotation processing, `javac` chỉ biên dịch source và không tự quét classpath để chạy processor. Đây là khác biệt quan trọng so với hành vi mặc định trước JDK 23.

| Tình huống | Hành vi trên JDK 27 |
|---|---|
| Processor JAR chỉ nằm trong compile classpath, không có cấu hình annotation processing | Không tự chạy processor. |
| Có `--processor-path` | Bật xử lý annotation và tìm processor trên path đã chỉ định. Nếu không có danh sách class cụ thể, provider được phát hiện trên path có thể được chạy. |
| Có `--processor-module-path` | Bật xử lý annotation và tìm processor module trên module path đó. |
| Có `-processor A,B` | Chỉ định processor class cần chạy; tùy chọn này bỏ qua quy trình discovery mặc định. |
| Có `-proc:full` hoặc `-proc:only` nhưng không chỉ định processor cụ thể | Bật xử lý annotation; compiler có thể discovery các processor trên search path mặc định. Không nên dùng cách này thay cho danh sách processor tin cậy. |
| Có `-proc:none` | Không chạy annotation processor. |

Khuyến nghị: khai báo riêng processor path và liệt kê đúng processor class được phép chạy. Chỉ thêm processor dependency vào path mà không kiểm soát danh sách class có thể vẫn chạy nhiều provider được đóng gói trong các dependency đó.

## Phân biệt compile classpath và processor path

Annotation processor chạy trong runtime environment của compiler, còn các kiểu mà processor phân tích thuộc compilation environment của project. Hai môi trường này liên quan nhưng không giống nhau.

| Đường dẫn | Mục đích |
|---|---|
| `--class-path` | Thư viện mà source của ứng dụng cần để biên dịch. |
| `--module-path` | Module mà source của ứng dụng cần để biên dịch. |
| `--processor-path` | Processor và các dependency chạy cùng compiler, theo classpath. |
| `--processor-module-path` | Processor được đóng gói thành module và các module phụ thuộc của nó. |
| `-s` | Thư mục nhận source được processor sinh ra. |
| `-d` | Thư mục nhận class file được compiler tạo ra. |

Không đưa processor vào compile classpath chỉ để compiler tình cờ phát hiện nó. Hãy tách processor khỏi dependency runtime của ứng dụng. Điều này giảm nguy cơ processor bị đóng gói vào artifact ứng dụng và giúp build tool xác định đúng dependency cần chạy trong giai đoạn compile.

### Processor trên classpath

Processor không phải module thường được phát hiện qua service provider file:

```text
META-INF/services/javax.annotation.processing.Processor
```

File này liệt kê tên đầy đủ của các processor class, mỗi tên trên một dòng. Nếu dùng `-processor`, có thể chỉ định trực tiếp class name và bỏ qua discovery mặc định.

Ví dụ biên dịch trên Linux/macOS:

```bash
javac --release 27 \
  --class-path lib/domain-api.jar \
  --processor-path processor/acme-processor.jar:processor/dependency.jar \
  -processor com.acme.codegen.ModelProcessor \
  -s build/generated/sources/annotations \
  -d build/classes \
  src/main/java/com/acme/App.java
```

Ví dụ dùng `:` làm path separator trên Linux/macOS. Trên Windows, các thành phần trong path list được phân tách bằng `;`. Lệnh trên:

- Dùng Java 27 API/language level làm target compile.
- Tìm thư viện ứng dụng trong `lib/domain-api.jar`.
- Tìm processor và dependency của nó trong `processor` path.
- Chỉ chạy `com.acme.codegen.ModelProcessor`.
- Ghi source được tạo vào `build/generated/sources/annotations`.
- Ghi class file vào `build/classes`.

### Processor trên module path

Nếu processor được đóng gói thành named module, dùng `--processor-module-path`. Module descriptor của processor cần cung cấp service:

```java
module com.acme.processor {
    requires java.compiler;

    provides javax.annotation.processing.Processor
        with com.acme.processor.ModelProcessor;
}
```

Ví dụ:

```bash
javac --release 27 \
  --module-path lib/application-modules \
  --processor-module-path processor/modules \
  -s build/generated/sources/annotations \
  -d build/classes \
  src/main/java/com.acme/app/module-info.java \
  src/main/java/com.acme/app/App.java
```

`--module-path` ở đây dành cho module mà source ứng dụng phụ thuộc; `--processor-module-path` dành cho processor module. Không nhầm hai path này. Nếu cần giới hạn chính xác processor module/provider được chạy, kiểm tra cú pháp `-processor` và service declaration theo JDK 27 đang dùng.

## Ba chế độ `-proc`

JDK 27 hỗ trợ ba giá trị:

| Tùy chọn | Hành vi | Trường hợp sử dụng |
|---|---|---|
| `-proc:none` | Chỉ biên dịch, không chạy annotation processing. | Project không dùng processor hoặc cần xác nhận compile độc lập với generated code. |
| `-proc:only` | Chỉ chạy annotation processing, không biên dịch source và generated source sau các round. | Tách bước sinh mã khỏi bước compile trong pipeline chuyên biệt. |
| `-proc:full` | Chạy annotation processing rồi biên dịch source ban đầu cùng source được sinh ra. | Chỉ dùng khi thật sự muốn bật processing và đã kiểm soát processor discovery. |

Ví dụ tắt processor:

```bash
javac -proc:none --release 27 -d build/classes @sources.txt
```

Ví dụ chỉ sinh source:

```bash
javac --release 27 \
  --processor-path processor/acme-processor.jar \
  -processor com.acme.codegen.ModelProcessor \
  -proc:only \
  -s build/generated/sources/annotations \
  @sources.txt
```

Ví dụ xử lý annotation rồi compile trong cùng lượt:

```bash
javac --release 27 \
  --processor-path processor/acme-processor.jar \
  -processor com.acme.codegen.ModelProcessor \
  -proc:full \
  -s build/generated/sources/annotations \
  -d build/classes \
  @sources.txt
```

Khi đã chỉ định `-processor`, `--processor-path` hoặc `--processor-module-path`, annotation processing đã được yêu cầu tường minh; không cần thêm `-proc:full` chỉ để bật lại cơ chế. `-proc:full` hữu ích khi muốn thể hiện rõ ý định xử lý và compile, nhưng nếu không có danh sách processor thì có thể kích hoạt discovery rộng hơn dự kiến.

`-proc:only` không tạo class file cho source được sinh ra. Nếu dùng chế độ này, bước compile sau phải đưa cả source ban đầu và generated source vào compiler với đúng classpath/module path và `--release`.

## Checklist kiểm tra sau nâng JDK

1. **Tìm tất cả processor đang được sử dụng.** Kiểm tra Lombok, MapStruct, Dagger, Hibernate Processor, AutoService, QueryDSL và các processor nội bộ.
2. **Xác định processor class cụ thể.** Không chỉ ghi tên dependency; lấy fully qualified class name của từng processor cần chạy.
3. **Tách dependency annotation khỏi processor.** Annotation được source tham chiếu có thể cần ở compile classpath; processor cần ở processor path.
4. **Kiểm tra classpath hay module path.** Processor dạng classpath dùng `--processor-path`; processor dạng named module dùng `--processor-module-path`.
5. **Khai báo rõ processor.** Dùng `-processor` hoặc cơ chế tương ứng của Maven/Gradle để giới hạn provider được chạy.
6. **Chọn đúng `-proc` mode.** Thường dùng full processing và compile cùng nhau; dùng none khi không cần processor; chỉ dùng only khi pipeline có bước compile riêng.
7. **Kiểm tra JDK chạy compiler.** Processor phải tương thích với JDK/toolchain thực sự thực thi compiler.
8. **Kiểm tra source level và `--release`.** Processor cần hiểu source version của project; source sinh ra cũng phải tương thích target.
9. **Kiểm tra generated source output.** Xác nhận source được sinh đúng thư mục, được compiler đưa vào compile và không phụ thuộc file cũ.
10. **Kiểm tra cả main và test compilation.** Processor cần cho test phải được khai báo trong processor configuration của test source set.
11. **Chạy clean build trên CI.** Xóa output cũ để phát hiện generated source bị thiếu hoặc không tái sinh.
12. **Pin và kiểm soát processor dependency.** Khóa version, kiểm tra checksum/provenance và tránh tự động chạy processor không tin cậy.

## Cấu hình Maven

### Maven 3 với Maven Compiler Plugin 3.x

Trong Maven 3 và Compiler Plugin 3.x, có thể dùng `annotationProcessorPaths` để cung cấp processor classpath và `annotationProcessors` để chỉ định class cụ thể. Ví dụ:

```xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
    <model.processor.version>1.4.0</model.processor.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.15.0</version>
            <configuration>
                <release>${maven.compiler.release}</release>
                <annotationProcessors>
                    <annotationProcessor>
                        com.acme.codegen.ModelProcessor
                    </annotationProcessor>
                </annotationProcessors>
                <annotationProcessorPaths>
                    <path>
                        <groupId>com.acme</groupId>
                        <artifactId>model-processor</artifactId>
                        <version>${model.processor.version}</version>
                    </path>
                </annotationProcessorPaths>
            </configuration>
        </plugin>
    </plugins>
</build>
```

`annotationProcessorPaths` giới hạn nơi Maven Compiler Plugin tìm processor. `annotationProcessors` tạo danh sách processor class cụ thể truyền cho compiler. Nếu processor và annotation API được đóng gói chung một artifact, project vẫn cần dependency compile phù hợp để source tham chiếu annotation; processor path không thay thế compile classpath.

Với plugin 3.x, `annotationProcessorPaths` là cách cấu hình processor classpath. Nếu processor chỉ được cung cấp dưới dạng named module, hãy kiểm tra khả năng truyền `--processor-module-path` của phiên bản plugin đang dùng hoặc cân nhắc Maven Compiler Plugin 4.x với dependency type tương ứng.

### Maven 4 với Maven Compiler Plugin 4.x

Compiler Plugin 4.x chuyển dần khỏi `annotationProcessorPaths` và dùng dependency type để khai báo processor. Các type được tài liệu hóa:

- `classpath-processor`: đặt processor trên processor classpath.
- `modular-processor`: đặt processor trên processor module path.
- `processor`: để plugin tự đoán vị trí; cách đoán không được bảo đảm luôn chính xác.

Ví dụ processor trên classpath:

```xml
<dependencies>
    <dependency>
        <groupId>com.acme</groupId>
        <artifactId>model-processor</artifactId>
        <version>${model.processor.version}</version>
        <type>classpath-processor</type>
    </dependency>
</dependencies>
```

Nếu processor là module:

```xml
<dependencies>
    <dependency>
        <groupId>com.acme</groupId>
        <artifactId>model-processor</artifactId>
        <version>${model.processor.version}</version>
        <type>modular-processor</type>
    </dependency>
</dependencies>
```

Khi dùng Maven Compiler Plugin 4.x, có thể tiếp tục khai báo `<annotationProcessors>` để giới hạn class được chạy. Ưu tiên type cụ thể thay cho `processor` chung khi đã biết processor được đóng gói theo classpath hay module path. Đọc tài liệu đúng phiên bản plugin vì các cấu hình của nhánh 3.x và 4.x không hoàn toàn giống nhau.

## Cấu hình Gradle

Gradle Java Plugin cung cấp configuration riêng `annotationProcessor` cho processor của source set chính. Processor được đặt trên processor path, tách khỏi compile classpath và runtime classpath.

Ví dụ Kotlin DSL:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

dependencies {
    // Annotation mà source của ứng dụng tham chiếu.
    compileOnly("com.acme:model-annotations:1.4.0")

    // Processor chạy trong lúc compile.
    annotationProcessor("com.acme:model-processor:1.4.0")

    // Nếu test source cũng cần processor, khai báo riêng.
    testCompileOnly("com.acme:model-annotations:1.4.0")
    testAnnotationProcessor("com.acme:model-processor:1.4.0")
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 27
}
```

Ví dụ Groovy DSL:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

dependencies {
    compileOnly 'com.acme:model-annotations:1.4.0'
    annotationProcessor 'com.acme:model-processor:1.4.0'

    testCompileOnly 'com.acme:model-annotations:1.4.0'
    testAnnotationProcessor 'com.acme:model-processor:1.4.0'
}

tasks.withType(JavaCompile).configureEach {
    options.release = 27
}
```

Nếu annotation và processor nằm trong cùng một artifact, khai báo artifact đó ở cả `compileOnly` và `annotationProcessor` nếu source cần tham chiếu annotation. Nếu artifact chỉ cung cấp processor và source không tham chiếu type annotation của nó, chỉ cần `annotationProcessor`.

Nếu processor path chứa nhiều provider nhưng chỉ muốn chạy một processor, có thể truyền `-processor` cho task tương ứng:

```kotlin
tasks.named<JavaCompile>("compileJava") {
    options.compilerArgs.addAll(
        listOf("-processor", "com.acme.codegen.ModelProcessor")
    )
}
```

Làm tương tự cho `compileTestJava` nếu test compilation cần danh sách riêng. Không thêm processor dependency vào `implementation` chỉ để kích hoạt discovery. Gradle Java Plugin mô tả `annotationProcessor` là processor classpath; nếu cần processor module path, hãy kiểm tra khả năng hỗ trợ của phiên bản Gradle/compiler đang dùng thay vì giả định `annotationProcessor` tự động tương đương `--processor-module-path`.

## Tương thích giữa processor JDK và phiên bản source đích

Khi nâng JDK, cần phân biệt ba phiên bản/môi trường Java:

- **JDK chạy build tool:** JVM khởi chạy Maven hoặc Gradle daemon. Nó có thể khác JDK dùng để biên dịch.
- **JDK compiler/toolchain:** JDK cung cấp `javac` thực sự dùng cho compile task. Annotation processor được nạp và chạy trong môi trường compiler này; nếu compiler chạy trong process riêng, đó là JDK của process compiler.
- **Phiên bản source/API đích:** được kiểm soát bởi `--release`, `-source`/`-target` hoặc cấu hình tương ứng trong build tool.

Ví dụ, Maven/Gradle daemon có thể chạy trên một JDK, compiler toolchain dùng JDK 27, trong khi source của ứng dụng target Java 17:

```bash
javac --release 17 ...
```

Source ban đầu và source do processor sinh ra phải biên dịch theo Java 17 và API Java 17. Tuy nhiên, processor vẫn chạy bên trong compiler JVM của JDK 27. `--release 17` không chọn JDK compiler, không biến môi trường chạy processor thành JDK 17 và cũng không làm processor binary cũ tự động tương thích với JDK 27.

Trong Gradle, cấu hình `java.toolchain` để chọn JDK compiler; `options.release` chọn API/language level đích. Trong Maven, `maven.compiler.release` cũng chỉ đặt target release; nếu cần compiler JDK cố định khác JDK chạy Maven, hãy cấu hình Maven Toolchains và kiểm tra JDK mà Maven Compiler Plugin thực sự sử dụng.

### Kiểm tra processor binary và dependency

- Processor class và các dependency phải có bytecode mà JDK chạy compiler/toolchain có thể nạp.
- Processor phải tương thích với API `javax.annotation.processing` và `javax.lang.model` mà compiler cung cấp.
- Nếu processor dùng API nội bộ như `com.sun.tools.javac.*`, nâng JDK có thể làm thay đổi hoặc đóng gói module khiến processor lỗi. Ưu tiên phiên bản processor đã công bố hỗ trợ JDK mới; tránh phụ thuộc lâu dài vào API nội bộ.
- Kiểm tra release note của processor và framework tích hợp. Ví dụ Lombok thường cần phiên bản cập nhật để hỗ trợ JDK mới, kể cả khi source project vẫn target một release cũ.
- Nếu processor khai báo `@SupportedSourceVersion` hoặc triển khai `getSupportedSourceVersion()`, giá trị cần phù hợp source version mà project đang biên dịch. Giá trị quá cũ có thể tạo warning hoặc cho thấy processor chưa được cập nhật để hiểu ngôn ngữ mới.

### Kiểm tra source được sinh ra

Processor dùng `Filer` để tạo source. `javac` thực hiện annotation processing theo nhiều round: source mới sinh ra được đưa vào round tiếp theo; processor tiếp tục được gọi cho đến khi không còn source mới. Sau round cuối, trừ khi dùng `-proc:only`, compiler biên dịch source ban đầu và source được sinh ra.

Source được sinh phải:

- Dùng cú pháp được `--release` mục tiêu hỗ trợ.
- Chỉ tham chiếu API có trong release mục tiêu và dependency đã khai báo.
- Được ghi vào generated-source directory mà build tool quản lý.
- Có thể tái tạo từ source/annotation đầu vào, không phụ thuộc file generated cũ còn sót lại.
- Không ghi đè source thủ công hoặc ghi ra ngoài output directory do build tool quản lý.

Ví dụ với `javac`, dùng `-s` để chỉ định generated source directory. Trong Gradle, Java Plugin có `generatedSourceOutputDirectory`; trong Maven Compiler Plugin, generated source thường nằm dưới `target/generated-sources/annotations`.

Nếu processor cần option riêng, truyền qua `-Akey=value`:

```bash
javac --release 27 \
  --processor-path processor/acme-processor.jar \
  -processor com.acme.codegen.ModelProcessor \
  -Amodel.package=com.example.generated \
  -s build/generated/sources/annotations \
  -d build/classes \
  @sources.txt
```

`javac` không diễn giải giá trị `-A`; compiler chuyển option này cho processor. Tên và ý nghĩa key do từng processor định nghĩa.

## Chẩn đoán khi nâng JDK

JDK 27 cung cấp các tùy chọn hữu ích:

| Tùy chọn | Mục đích |
|---|---|
| `-XprintProcessorInfo` | In processor được gọi và annotation set được giao cho processor. |
| `-XprintRounds` | In thông tin từng round của annotation processing. |
| `-Xlint:processing` | Báo các vấn đề liên quan đến annotation processing. |
| `-Akey=value` | Truyền option riêng cho processor. |

Ví dụ:

```bash
javac --release 27 \
  --processor-path processor/acme-processor.jar \
  -processor com.acme.codegen.ModelProcessor \
  -XprintProcessorInfo \
  -XprintRounds \
  -Xlint:processing \
  -s build/generated/sources/annotations \
  -d build/classes \
  @sources.txt
```

Một số lỗi thường gặp:

| Triệu chứng | Nguyên nhân cần kiểm tra |
|---|---|
| Generated class không còn được tạo sau nâng JDK | Build chưa cấu hình `-processor`, processor path/module path hoặc `-proc:only/full`; JDK 23+ không còn tự discovery như trước. |
| `Annotation processor not found` | Sai class name, sai processor path, thiếu transitive dependency hoặc service provider file/module declaration không đúng. |
| Processor không được gọi dù JAR tồn tại | JAR chỉ nằm trong compile classpath mà không có cấu hình annotation processing; hoặc processor không hỗ trợ annotation đang dùng. |
| `NoClassDefFoundError`, `NoSuchMethodError` | Processor/dependency không tương thích với JDK chạy build hoặc các phiên bản dependency xung đột. |
| `IllegalAccessError` hoặc lỗi truy cập `com.sun.tools.javac` | Processor phụ thuộc API nội bộ và không tương thích với cách đóng gói/encapsulation của JDK mới. |
| Generated source có syntax/API không tương thích | Processor sinh code mới hơn `--release` mục tiêu hoặc thiếu dependency compile. |
| Máy developer build được nhưng CI lỗi | JDK/toolchain, processor path, cache, generated source cũ hoặc cấu hình test source set khác nhau. |

## Clean CI build và tính tái lập

Một build có thể chạy thành công trên máy developer chỉ vì generated source từ lần chạy cũ vẫn còn trong `target` hoặc `build`. Clean build giúp phát hiện trường hợp processor không còn chạy nhưng file được tạo từ trước vẫn che giấu lỗi.

Checklist cho CI:

- Pin riêng JDK chạy Maven/Gradle và JDK compiler/toolchain; không dựa vào JDK mặc định của runner.
- Pin phiên bản Maven Compiler Plugin hoặc Gradle Wrapper.
- Pin phiên bản processor và dependency bắc cầu; bật dependency lock/verification phù hợp.
- Khai báo processor riêng, giới hạn đúng class cần chạy và không discovery từ toàn bộ compile classpath.
- Cấu hình processor cho cả main và test source set khi cần.
- Dùng `--release` hoặc cấu hình `options.release`/`maven.compiler.release` nhất quán với runtime mục tiêu.
- Chạy clean build trong CI: `mvn clean verify` hoặc `./gradlew clean build`.
- Kiểm tra generated source được tái tạo đầy đủ sau clean; không dựa vào thư mục generated được commit hoặc lưu lại ngoài build directory.
- Chạy test trên artifact sau khi clean build, không chỉ kiểm tra compilation.
- Nếu cần build đa JDK, tạo matrix cho JDK chạy build tool, JDK compiler/toolchain và target release; kiểm tra processor ở từng compiler JDK được hỗ trợ.
- Lưu compiler arguments hoặc build scan/log cần thiết để có thể xác định processor nào đã chạy khi CI thất bại.

Annotation processor là code thực thi trong build. Chỉ cho phép processor từ nguồn tin cậy, rà soát dependency bắc cầu và không để một dependency runtime thông thường vô tình đưa processor không mong muốn vào processor path.

## Lỗi thường gặp

- **Nghĩ JDK 23+ vẫn tự quét toàn bộ compile classpath:** annotation processing cần được yêu cầu tường minh.
- **Chỉ thêm processor JAR vào `implementation` hoặc compile classpath:** tách nó vào processor path/configuration riêng.
- **Dùng `-proc:full` mà không giới hạn processor:** compiler có thể discovery các processor trên search path; hãy liệt kê processor class tin cậy.
- **Nhầm `--module-path` với `--processor-module-path`:** một path dành cho dependency ứng dụng, path còn lại dành cho processor module.
- **Cho rằng `--release` chọn JDK chạy processor:** processor chạy trên JDK thực thi compiler/toolchain; `--release` chỉ kiểm soát source/API/classfile đích.
- **Quên test processor:** cấu hình `testAnnotationProcessor` hoặc compiler test tương ứng.
- **Giữ generated source cũ trong repository:** clean build có thể không sinh lại chúng; quản lý output generated trong thư mục build.
- **Dùng processor phụ thuộc javac internals:** nâng JDK có thể làm processor hỏng; cập nhật processor hoặc chuyển sang API chuẩn.
- **Không pin processor version:** dependency mới có thể thay đổi output hoặc đưa thêm processor khác vào path.
- **Chỉ chạy incremental build:** chạy clean CI build để phát hiện generated source bị stale hoặc thiếu.

## Kết luận

Từ JDK 23, annotation processing không còn tự động quét classpath nếu build không cấu hình rõ. Khi nâng JDK, hãy khai báo đúng processor class, processor classpath hoặc module path; chọn đúng `-proc` mode; tách processor khỏi dependency ứng dụng và kiểm tra cả main/test compilation. Processor chạy trên JDK thực thi compiler, trong khi `--release` điều khiển source/API mục tiêu và cũng áp dụng cho source được sinh. Maven và Gradle đều có configuration riêng cho processor; chọn cú pháp phù hợp phiên bản build plugin. Cuối cùng, pin processor/toolchain, kiểm tra generated source và chạy clean CI build để phát hiện các lỗi mà cache hoặc output cũ có thể che giấu.

## Tài liệu tham khảo

- [Java SE 27 — The javac Command: Annotation Processing](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html#annotation-processing) — cơ chế discovery, `-processor`, processor path/module path, `-proc` modes, generated source và runtime environment của processor.
- [Java SE 27 API — `Processor`](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Processor.html) — vòng đời processor, processing rounds và các API hỗ trợ.
- [Java SE 27 API — `Filer`](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Filer.html) — tạo source, class và resource trong annotation processing.
- [Apache Maven Compiler Plugin 3.15.0 — `compile`](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.15.0/compile-mojo.html) — `annotationProcessorPaths`, `annotationProcessors`, `proc` và compiler arguments trong nhánh 3.x.
- [Apache Maven Compiler Plugin 4.x — Annotation processors](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html) — dependency type `processor`, `classpath-processor` và `modular-processor`.
- [Gradle User Manual — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html#sec:java_library_declaring_annotation_processor) — configuration `annotationProcessor`, `testAnnotationProcessor` và tách compile-only annotations.
- [Gradle DSL — `CompileOptions`](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.CompileOptions.html) — `annotationProcessorPath`, `generatedSourceOutputDirectory`, `release` và compiler arguments.
