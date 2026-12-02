# Tách dependency biên dịch khỏi dependency processor

Annotation processing có hai nhóm dependency thường bị trộn lẫn: thư viện mà source code cần để biên dịch và thư viện dùng để thực thi annotation processor. Chúng phục vụ hai môi trường khác nhau. Nếu khai báo processor như một dependency thông thường của ứng dụng, thư viện processor có thể lọt vào runtime dependency graph, làm tăng kích thước artifact và mở rộng bề mặt tấn công.

Thiết kế nên tách ít nhất ba vai trò:

1. **Annotation API**: annotation type mà source code khai báo hoặc tham chiếu.
2. **Processor implementation và processor runtime dependencies**: mã thực thi lúc compile cùng những thư viện mà chính processor cần để chạy.
3. **Generated-code dependencies**: thư viện mà source được sinh ra tham chiếu và có thể cần khi ứng dụng chạy.

Ba nhóm này đôi khi nằm trong cùng một JAR, nhưng mục đích và vị trí dependency vẫn khác nhau. Bài này dùng hành vi javac JDK 27, Maven Compiler Plugin và Gradle Java Plugin hiện hành; chỉ sử dụng cơ chế ổn định, không cần preview hoặc incubator API.

## 1. Ba môi trường dependency khác nhau

Giả sử ứng dụng dùng annotation **@GenerateMapper**. Processor đọc annotation này và sinh **CustomerMapper.java**. Trong quá trình đó, có thể có ba loại thư viện:

- **mapping-annotations.jar** định nghĩa annotation GenerateMapper.
- **mapping-processor.jar** chứa GenerateMapperProcessor và dùng template-engine.jar để sinh source.
- Source được sinh gọi **mapping-runtime.jar** khi ứng dụng thực thi.

Sơ đồ dependency:

    SOURCE CODE
        |
        +---- annotation API ------------------+
        |                                      |
        +---- application compile libraries    |
                                               v
                                      COMPILE ENVIRONMENT
                                               |
                                               | javac reads symbols
                                               v
                                      ANNOTATION PROCESSOR
                                               ^
                                               |
        PROCESSOR PATH ------------------------+
        |                                      |
        +---- processor implementation        |
        +---- processor runtime dependencies  |
                                               |
                                               v
                                      GENERATED SOURCE
                                               |
                                               +---- compile dependencies
                                               |
                                               +---- generated-code runtime libraries
                                                        |
                                                        v
                                                APPLICATION RUNTIME

| Nhóm | Mục đích | Nơi khai báo |
|---|---|---|
| Annotation API | Cho source và generated source tham chiếu annotation type | Compile classpath/module path |
| Application compile dependencies | Cho source resolve các type nó sử dụng | Compile classpath/module path |
| Processor implementation | Mã được javac nạp và gọi | Processor path hoặc processor module path |
| Processor runtime dependencies | Thư viện mà processor dùng khi thực thi | Cùng processor path/module path |
| Generated-code runtime dependencies | Thư viện được bytecode ứng dụng gọi khi chạy | Runtime dependency graph của ứng dụng |

Điểm quan trọng: **processor path không phải runtime classpath của ứng dụng**. Processor được thực thi bên trong tiến trình compiler. Thư viện chỉ phục vụ processor không cần được đóng gói cùng ứng dụng.

## 2. Annotation API không đồng nghĩa với processor implementation

Một thư viện annotation thường chứa các kiểu annotation và metadata:

    package com.example.mapping;

    import java.lang.annotation.ElementType;
    import java.lang.annotation.Retention;
    import java.lang.annotation.RetentionPolicy;
    import java.lang.annotation.Target;

    @Target(ElementType.TYPE)
    @Retention(RetentionPolicy.SOURCE)
    public @interface GenerateMapper {
    }

Source code sử dụng annotation:

    @GenerateMapper
    public interface CustomerMapper {
        CustomerDto map(Customer source);
    }

Annotation API không cần chứa logic sinh mã. Processor implementation mới là phần thực thi:

    public final class GenerateMapperProcessor
            extends AbstractProcessor {
        // Đọc @GenerateMapper và sinh CustomerMapperImpl.
    }

Tách hai phần thành hai artifact thường là thiết kế tốt:

    mapping-annotations
      └── @GenerateMapper

    mapping-processor
      ├── GenerateMapperProcessor
      └── dependency tới mapping-annotations

Ứng dụng chỉ cần annotation API để biên dịch source. Build khai báo processor riêng trong processor configuration.

### Khi nào annotation type cần có ở runtime?

Chọn scope dựa trên cách ứng dụng sử dụng annotation:

| Retention | Annotation còn ở đâu? | Cách cân nhắc dependency |
|---|---|---|
| SOURCE | Chỉ tồn tại trong source, bị loại khỏi class file | Thường chỉ cần compile-time dependency |
| CLASS | Được ghi vào class file, không có trong reflection runtime thông thường | Thường không cần runtime API nếu không có công cụ runtime đọc metadata |
| RUNTIME | Có thể đọc bằng reflection khi ứng dụng chạy | Cần annotation type trên runtime classpath/module path nếu code hoặc framework đọc annotation lúc chạy |

Nếu annotation xuất hiện trong public API của thư viện và consumer cần type đó khi biên dịch, dependency phải được công bố phù hợp cho compile classpath của consumer. Nếu annotation chỉ dùng nội bộ để sinh mã và không cần reflection, compile-only scope thường đủ.

Không mặc định mọi annotation đều là compile-only. Hãy kiểm tra retention, public signatures, reflection và framework runtime trước khi chọn scope.

## 3. Processor implementation có runtime riêng

Annotation processor triển khai **javax.annotation.processing.Processor** hoặc kế thừa **AbstractProcessor**. javac tạo processor instance, gọi init(...) và process(...) trong tiến trình compiler.

Processor có thể phụ thuộc vào thư viện khác:

    mapping-processor
      ├── mapping-annotations
      ├── template-engine
      ├── code-model
      └── processor-utils

Những thư viện này cần có khi processor chạy. Nếu thiếu, build có thể lỗi ClassNotFoundException hoặc NoClassDefFoundError dù source ứng dụng biên dịch bình thường.

JDK 27 javac phân biệt compilation environment và runtime environment của processor. --class-path và --module-path chủ yếu xác định nơi javac tìm kiểu cho source. Processor implementation cùng dependency runtime được nạp từ --processor-path hoặc --processor-module-path.

Nếu không chỉ định processor path, javac dùng user classpath làm nơi tìm processor khi annotation processing đã được bật. Đó là fallback, không phải cách tách dependency rõ ràng.

## 4. Generated-code dependency là nhóm thứ ba

Một processor có thể dùng thư viện nội bộ để tạo source, nhưng source được sinh lại gọi một thư viện khác lúc chạy.

Ví dụ:

    @GenerateMapper
    public interface CustomerMapper {
        CustomerDto map(Customer source);
    }

Processor sinh:

    public final class CustomerMapperImpl implements CustomerMapper {
        public CustomerDto map(Customer source) {
            return MappingRuntime.copy(source, CustomerDto.class);
        }
    }

Ở đây:

- **template-engine** chỉ được processor dùng khi sinh file.
- **MappingRuntime** được bytecode CustomerMapperImpl gọi khi ứng dụng chạy.
- Vì vậy template-engine thuộc processor path; mapping-runtime thuộc compile dependency của source được sinh và runtime dependency của ứng dụng nếu không được đóng gói/shade theo cách khác.

Đừng đưa thư viện runtime của generated code vào processor path rồi cho rằng source đã được biên dịch đầy đủ. Processor path chỉ giải quyết việc nạp processor, không tự bổ sung thư viện vào compile classpath hoặc runtime classpath của ứng dụng.

## 5. JDK 23 trở lên: khai báo processor tường minh

Trước JDK 23, javac mặc định có thể quét user classpath và chạy các processor tìm thấy. Từ JDK 23, annotation processing bị tắt theo mặc định vì lý do bảo mật. Processing chỉ chạy khi có cấu hình tường minh, chẳng hạn:

- **-processor** để chọn processor.
- **--processor-path** để chỉ định classpath processor.
- **--processor-module-path** để chỉ định module path processor.
- **-proc:full** hoặc **-proc:only** để yêu cầu processing rõ ràng.

**-proc:none** tắt annotation processing. Khi dùng processor, nên khai báo danh sách processor được phép chạy và path riêng để tránh vô tình thực thi processor không mong muốn từ compile dependency.

Ví dụ:

    javac --release 27 ^
      --class-path "lib/mapping-annotations.jar;lib/domain-api.jar" ^
      --processor-path "tools/mapping-processor.jar;tools/template-engine.jar" ^
      -processor com.example.mapping.GenerateMapperProcessor ^
      -s build/generated-sources ^
      -d build/classes ^
      src/main/java/com/example/CustomerMapper.java

Trên Windows, dấu phân cách path list là dấu chấm phẩy. Dấu ^ ở cuối dòng là ký tự nối dòng của Windows cmd.exe; PowerShell có cú pháp nối dòng riêng.

Trong ví dụ:

- Annotation API và domain API nằm trên compile classpath.
- Processor và template engine nằm trên processor path.
- -processor giới hạn processor được chạy.
- -s chỉ định generated source output.
- -d chỉ định class output.
- --release 27 chọn Java API/source target của ứng dụng; nó không biến processor thành dependency runtime của ứng dụng.

## 6. Tổ chức dependency bằng Maven 3 và Maven Compiler Plugin 3.x

Với Maven 3, dependency mà source cần được khai báo trong phần dependencies của project. Processor và dependency của nó được khai báo trong annotationProcessorPaths của Maven Compiler Plugin.

Ví dụ dùng Maven Compiler Plugin 3.16.0:

    <dependencies>
        <!-- Source dùng annotation này; không cần ở runtime -->
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>mapping-annotations</artifactId>
            <version>1.0.0</version>
            <scope>provided</scope>
        </dependency>

        <!-- Source và generated source tham chiếu các model này -->
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>domain-api</artifactId>
            <version>1.0.0</version>
        </dependency>

        <!-- Generated bytecode gọi thư viện này khi chạy -->
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>mapping-runtime</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
                <configuration>
                    <release>27</release>
                    <annotationProcessors>
                        <annotationProcessor>
                            com.example.mapping.GenerateMapperProcessor
                        </annotationProcessor>
                    </annotationProcessors>
                    <annotationProcessorPaths>
                        <path>
                            <groupId>com.example</groupId>
                            <artifactId>mapping-processor</artifactId>
                            <version>1.0.0</version>
                        </path>
                    </annotationProcessorPaths>
                </configuration>
            </plugin>
        </plugins>
    </build>

Trong cấu hình trên:

- mapping-annotations có scope provided nên có trên compile/test classpath nhưng không được đưa vào runtime dependency graph của ứng dụng.
- domain-api là dependency thông thường vì source cần compile và có thể cần các kiểu đó khi chạy.
- mapping-runtime là dependency thông thường vì generated bytecode gọi nó khi thực thi.
- mapping-processor chỉ nằm trong processor path của compiler plugin.
- Dependency bắc cầu của processor được Maven Compiler Plugin giải quyết cho processor path; có thể kiểm soát thêm bằng exclusions khi cần.

### Vì sao không khai báo processor như dependency compile?

Nếu thêm mapping-processor vào dependencies với scope mặc định compile, nó trở thành dependency compile và runtime của project. Điều đó có thể kéo cả template-engine và các thư viện hỗ trợ processor vào runtime graph.

Thay vào đó, dùng annotationProcessorPaths. Nếu processor JAR đồng thời chứa annotation type, khai báo artifact đó ở cả hai vị trí:

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>mapping-processor</artifactId>
            <version>1.0.0</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>

    <configuration>
        <annotationProcessors>
            <annotationProcessor>
                com.example.mapping.GenerateMapperProcessor
            </annotationProcessor>
        </annotationProcessors>
        <annotationProcessorPaths>
            <path>
                <groupId>com.example</groupId>
                <artifactId>mapping-processor</artifactId>
                <version>1.0.0</version>
            </path>
        </annotationProcessorPaths>
    </configuration>

Đây không phải khai báo thừa. Dependency provided phục vụ source compile; annotationProcessorPaths phục vụ việc nạp và chạy processor. Hai khai báo có mục đích khác nhau.

Nếu annotation cần có trong runtime để reflection hoặc framework đọc, không dùng provided một cách máy móc. Hãy chọn scope runtime phù hợp với hợp đồng của ứng dụng.

### Processor dependencies có transitive dependencies

Maven Compiler Plugin thêm các dependency bắc cầu của phần tử trong annotationProcessorPaths vào processor path. Vì vậy, nếu mapping-processor phụ thuộc template-engine, plugin có thể giải quyết thư viện đó cho processor mà không cần thêm template-engine vào dependency thông thường của ứng dụng.

Nếu dependency bắc cầu không cần thiết hoặc có xung đột, cấu hình exclusions ngay trong path entry. Pin version của processor và kiểm tra dependency graph của chính processor.

## 7. Maven 4 và Maven Compiler Plugin 4.x

Maven Compiler Plugin 4.x sử dụng dependency type để biểu diễn vị trí processor. Tài liệu hiện hành của nhánh 4.x vẫn ghi trạng thái beta; hãy kiểm tra phiên bản Maven và plugin thực tế của dự án trước khi áp dụng.

Ví dụ processor dạng classpath:

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>mapping-annotations</artifactId>
            <version>1.0.0</version>
            <scope>provided</scope>
        </dependency>

        <dependency>
            <groupId>com.example</groupId>
            <artifactId>domain-api</artifactId>
            <version>1.0.0</version>
        </dependency>

        <dependency>
            <groupId>com.example</groupId>
            <artifactId>mapping-runtime</artifactId>
            <version>1.0.0</version>
        </dependency>

        <dependency>
            <groupId>com.example</groupId>
            <artifactId>mapping-processor</artifactId>
            <version>1.0.0</version>
            <type>classpath-processor</type>
        </dependency>
    </dependencies>

Nếu processor được đóng gói như named module, dùng:

    <type>modular-processor</type>

Maven 4 cũng hỗ trợ type processor để plugin tự suy đoán classpath hay module path. Tài liệu Maven cảnh báo việc suy đoán không được bảo đảm luôn đúng. Khi biết processor được đóng gói kiểu nào, hãy dùng classpath-processor hoặc modular-processor để thể hiện chính xác.

Với Maven Compiler Plugin 4.x, annotationProcessorPaths đã deprecated và được thay bằng dependency type nói trên. Cấu hình Maven 3/Compiler Plugin 3.x và Maven 4/Compiler Plugin 4.x không nên trộn lẫn.

## 8. Tổ chức dependency bằng Gradle Java Plugin

Gradle Java Plugin có configuration riêng cho processor:

- **compileOnly**: dependency cần khi biên dịch source nhưng không cần trên runtime classpath.
- **implementation**: dependency cần khi compile và runtime nhưng không được công bố như API compile của library.
- **api**: dependency là một phần API mà consumer cần để biên dịch.
- **compileOnlyApi**: dependency chỉ cần cho compile nhưng cũng cần được consumer nhìn thấy khi biên dịch public API.
- **runtimeOnly**: dependency chỉ cần khi chạy.
- **annotationProcessor**: processor được dùng trong lúc biên dịch source.

Ví dụ Kotlin DSL:

    plugins {
        id("java-library")
    }

    dependencies {
        // Annotation chỉ dùng trong source và không đọc ở runtime
        compileOnly("com.example:mapping-annotations:1.0.0")

        // Source và generated source tham chiếu các model này
        implementation("com.example:domain-api:1.0.0")

        // Generated bytecode gọi thư viện này lúc chạy
        implementation("com.example:mapping-runtime:1.0.0")

        // Processor chỉ chạy trong compile task
        annotationProcessor("com.example:mapping-processor:1.0.0")
    }

Ví dụ Groovy DSL:

    plugins {
        id 'java-library'
    }

    dependencies {
        compileOnly 'com.example:mapping-annotations:1.0.0'
        implementation 'com.example:domain-api:1.0.0'
        implementation 'com.example:mapping-runtime:1.0.0'
        annotationProcessor 'com.example:mapping-processor:1.0.0'
    }

Gradle giải quyết dependency bắc cầu của annotationProcessor vào processor path riêng. Dependency processor không được thêm vào compileClasspath hoặc runtimeClasspath chỉ vì nó được khai báo ở configuration này.

### Một artifact chứa cả annotation và processor

Nhiều thư viện phát hành annotation API và processor trong cùng một artifact. Khi source cần annotation nhưng processor chỉ chạy lúc build, khai báo cùng artifact ở hai configuration:

    dependencies {
        compileOnly("org.projectlombok:lombok:1.18.44")
        annotationProcessor("org.projectlombok:lombok:1.18.44")
    }

compileOnly giúp source resolve annotation type. annotationProcessor giúp Gradle đưa processor vào processor path. Chỉ khai báo một trong hai có thể dẫn đến lỗi không tìm thấy annotation hoặc processor không được chạy.

Nếu annotation được đọc bằng reflection ở runtime, thay compileOnly bằng configuration runtime phù hợp, thường là implementation hoặc api tùy public contract.

### Test và custom source set

Processor dùng cho test source nên khai báo riêng:

    dependencies {
        testCompileOnly("com.example:test-annotations:1.0.0")
        testAnnotationProcessor("com.example:test-processor:1.0.0")
    }

Với custom source set tên integrationTest, Java Plugin tạo configuration tương ứng integrationTestAnnotationProcessor. Không đưa processor test vào processor configuration của main source set nếu không cần.

### Named module processor trong Gradle

Gradle Java Plugin chuẩn cung cấp annotationProcessorPath dưới dạng classpath. Đây là cách thông dụng và trực tiếp cho processor JAR chưa modular hóa.

Nếu processor được đóng gói thành named module và cần --processor-module-path, phải cấu hình compiler arguments và module path cho task JavaCompile một cách tường minh. Dùng compilerArgumentProviders hoặc task convention riêng, đồng thời khai báo configuration đó là input của task để Gradle theo dõi dependency, cache và incremental build đúng cách. Không chỉ thêm chuỗi --processor-module-path mà bỏ qua việc khai báo input path, vì build cache có thể không nhận biết processor đã thay đổi.

## 9. Mô hình module khuyến nghị cho dự án lớn

Với dự án có nhiều ứng dụng dùng chung annotation, tách thành các module/artifact riêng giúp tránh kéo processor vào runtime:

    mapping-annotations
      └── module: com.example.mapping.annotations
          └── @GenerateMapper

    mapping-processor
      └── module: com.example.mapping.processor
          ├── requires java.compiler
          ├── requires com.example.mapping.annotations
          └── provides Processor with GenerateMapperProcessor

    customer-service
      ├── compile dependency: mapping-annotations
      ├── processor dependency: mapping-processor
      └── runtime dependency: mapping-runtime

Processor module có thể khai báo service provider:

    module com.example.mapping.processor {
        requires java.compiler;
        requires com.example.mapping.annotations;

        provides javax.annotation.processing.Processor
            with com.example.mapping.processor.GenerateMapperProcessor;
    }

Source module dùng annotation cần đọc module annotation trên module path. Processor module cùng dependency của nó được đặt trên processor module path. Hai module path có vai trò riêng.

Tách artifact cũng cho phép:

- Ứng dụng chỉ dùng annotation mà không phải tải processor.
- Công cụ build kiểm soát rõ mã thực thi.
- Nâng cấp processor độc lập với runtime library.
- Giảm nguy cơ xung đột version giữa dependency lúc compile và runtime.
- Dễ áp dụng dependency verification và allowlist cho processor.

## 10. Scope dependency và retention của annotation

Chọn dependency scope bằng cách xét source, generated code và runtime:

| Trường hợp | Maven | Gradle |
|---|---|---|
| Annotation chỉ cần compile, không dùng runtime | provided | compileOnly |
| Annotation nằm trong public API, consumer cần compile và runtime | compile (mặc định) | api |
| Annotation chỉ cần consumer compile, không cần runtime | Maven không có scope compile-only transitive tương đương; nếu consumer cần type này, phải công bố dependency compile hoặc yêu cầu consumer khai báo riêng | compileOnlyApi |
| Processor implementation | annotationProcessorPaths | annotationProcessor |
| Processor runtime dependency | Transitive dependency trong processor path | Transitive dependency trong annotationProcessor |
| Generated code gọi runtime helper | compile hoặc scope phù hợp | implementation hoặc api tùy public contract |
| Chỉ cần thư viện ở runtime | runtime | runtimeOnly |

Maven provided có mặt trên compile và test classpath nhưng không có trong runtime dependency graph thông thường và không được truyền như compile dependency bắc cầu cho consumer. Gradle compileOnly cũng không được đưa vào runtime classpath. Hai scope này phù hợp khi annotation chỉ phục vụ biên dịch trong project hiện tại.

Nếu thư viện công bố public API có annotation type trong signature hoặc consumer cần annotation để biên dịch source, không được giấu annotation API bằng một scope compile-only không được công bố. Gradle Java Library có compileOnlyApi cho trường hợp này. Maven không có scope tương đương trực tiếp: provided không truyền dependency tới consumer; dùng compile sẽ truyền dependency cả compile lẫn runtime, hoặc yêu cầu consumer khai báo annotation API riêng theo hợp đồng thư viện.

## 11. Kiểm tra processor có lọt vào runtime artifact không

Đừng chỉ nhìn file POM hoặc build script. Hãy kiểm tra runtime dependency graph và artifact triển khai thực tế.

### Maven

Xem runtime dependency graph:

    mvn dependency:tree -Dscope=runtime

Xem effective POM để kiểm tra processor path mà compiler plugin nhận:

    mvn help:effective-pom

annotationProcessorPaths là cấu hình của plugin, không phải dependency runtime thông thường của project. Vì vậy, cần xem cả effective POM/plugin configuration và runtime dependency tree; một lệnh không thay thế lệnh còn lại.

Nếu dùng Spring Boot repackage, Shade Plugin hoặc công cụ đóng gói fat JAR, kiểm tra nội dung artifact sau đóng gói. Maven dependency graph cho biết dependency runtime được giải quyết, còn artifact inspection xác nhận nội dung thực tế đã được đóng gói.

### Gradle

Kiểm tra compile và runtime graph riêng:

    gradlew.bat dependencies --configuration compileClasspath
    gradlew.bat dependencies --configuration annotationProcessor
    gradlew.bat dependencies --configuration runtimeClasspath

Kiểm tra lý do một artifact xuất hiện trong runtime:

    gradlew.bat dependencyInsight --dependency mapping-processor --configuration runtimeClasspath

Processor chỉ nên xuất hiện trong annotationProcessor. Nếu nó xuất hiện trong runtimeClasspath, tìm dependency khai báo nhầm ở implementation, api hoặc một dependency bắc cầu không cần thiết.

Trên Linux/macOS, dùng ./gradlew thay cho gradlew.bat.

## 12. Dependency bắc cầu và xung đột version

Processor có thể phụ thuộc vào thư viện utility, parser, template engine hoặc code model. Nếu những dependency này cũng xuất hiện trong ứng dụng vì một lý do khác, version trên processor path và runtime classpath có thể khác nhau.

Đây không nhất thiết là lỗi: hai môi trường có class loader và mục đích khác nhau. Nhưng cần kiểm tra:

- Processor có vô tình sinh source phụ thuộc vào implementation detail của dependency processor không?
- Generated source có tham chiếu một type chỉ tồn tại trên processor path không?
- Có cùng một thư viện bị khai báo cả trong runtime graph và processor graph với version không tương thích không?
- Processor có ghi resource hoặc generated source phụ thuộc vào version của template engine không?
- Có class name trùng nhau giữa processor dependency và application dependency không?

Generated source chỉ được compile với compile classpath/module path của ứng dụng. Nếu generated source tham chiếu một helper class của processor, helper đó phải được chuyển sang một runtime library riêng và khai báo là dependency ứng dụng.

## 13. Tính tái lập của build

Annotation processor có thể ảnh hưởng nội dung source và resource được sinh. Cùng một source nhưng processor version hoặc processor options khác nhau có thể tạo output khác nhau.

Để build có thể tái lập:

1. Pin version của processor và toàn bộ processor runtime dependencies.
2. Khóa dependency graph theo cơ chế của Maven/Gradle đang sử dụng.
3. Kiểm tra checksum hoặc chữ ký artifact theo dependency verification policy.
4. Cố định JDK/toolchain dùng chạy javac và processor.
5. Ghi lại các option -Akey=value mà processor nhận.
6. Tránh để processor phụ thuộc vào thời gian hệ thống, đường dẫn máy cá nhân, thứ tự file không xác định hoặc network ngoài build.
7. Đưa generated source vào output directory do build tool quản lý.
8. Kiểm tra output sinh ra giữa local build và CI khi nâng processor.

--release 27 xác định source/API và class file target của ứng dụng. Nó không thay thế JDK toolchain dùng để chạy javac, cũng không thay thế việc kiểm tra compatibility của processor runtime. Processor phải tương thích với JDK đang chạy compiler.

## 14. Bảo mật chuỗi cung ứng build

Annotation processor là mã thực thi. Trong lúc build, processor có thể đọc file workspace, truy cập biến môi trường và sử dụng quyền của tiến trình build/CI. Nếu processor hoặc dependency của nó bị thay thế bằng artifact độc hại, hậu quả có thể xảy ra trước khi ứng dụng được đóng gói.

Các biện pháp nên áp dụng:

- Chỉ khai báo processor mà project thực sự cần.
- Dùng processor path riêng thay vì để processor discovery từ toàn bộ compile classpath.
- Khai báo processor name tường minh khi có thể.
- Pin version và xác minh nguồn tải artifact.
- Không dùng dependency snapshot hoặc version động trong build release nếu không có kiểm soát.
- Hạn chế secrets và quyền truy cập network của build agent.
- Review thay đổi version processor như review plugin build hoặc compiler plugin.
- Không đưa processor implementation vào runtime artifact nếu ứng dụng không thực sự gọi nó.

JDK 23 đã thay đổi mặc định javac để không tự động chạy processor tìm thấy trên classpath khi không có cấu hình processing tường minh. Đây là một lớp bảo vệ bổ sung; nó không thay thế việc quản lý nguồn gốc và quyền của processor đã được khai báo.

## 15. Những lỗi thiết kế thường gặp

| Cách khai báo sai | Hệ quả | Cách sửa |
|---|---|---|
| Đặt processor trong Maven dependency scope compile | Processor và dependency bắc cầu lọt vào runtime graph | Dùng annotationProcessorPaths trong Maven 3 hoặc processor dependency type trong Maven 4 |
| Đặt processor vào Gradle implementation | Processor nằm trên compile/runtime dependency graph | Dùng annotationProcessor |
| Chỉ khai báo annotation API trên processor path | Source không resolve được annotation type | Thêm annotation API vào compile classpath/module path |
| Chỉ khai báo processor artifact ở compileOnly | Source nhìn thấy annotation nhưng processor không được chạy | Khai báo thêm ở annotationProcessor |
| Cho rằng processor runtime dependency cũng là generated-code dependency | Runtime thiếu helper mà generated bytecode gọi | Tách runtime helper thành dependency ứng dụng |
| Đưa toàn bộ compile classpath vào processor path | Có thể chạy processor ngoài dự kiến và tăng bề mặt tấn công | Dùng processor path riêng và allowlist |
| Dùng Maven 4 dependency type processor mà không biết loại đóng gói | Plugin có thể suy đoán sai classpath/module path | Chỉ định classpath-processor hoặc modular-processor |
| Dùng Gradle annotationProcessor để mong processor xuất hiện trên compileClasspath | Nhầm lẫn giữa processor runtime và source compile | Khai báo annotation API riêng ở compileOnly/api |
| Không kiểm tra runtime dependency graph | Processor có thể bị đóng gói ngoài ý muốn | Kiểm tra runtimeClasspath hoặc Maven runtime dependency tree |

## 16. Quy trình tách dependency

1. Liệt kê annotation type mà source và generated source tham chiếu.
2. Xác định retention và việc ứng dụng có đọc annotation ở runtime hay không.
3. Xác định processor implementation và toàn bộ thư viện processor cần khi chạy.
4. Xác định thư viện mà generated source hoặc generated bytecode tham chiếu.
5. Đưa annotation API và application/generated-code dependencies vào compile classpath/module path.
6. Đưa processor implementation và processor runtime dependencies vào processor path/module path.
7. Cấu hình Maven annotationProcessorPaths/processor dependency type hoặc Gradle annotationProcessor.
8. Chọn processor tường minh theo JDK 23+; tránh bật processing trên classpath rộng.
9. Kiểm tra runtime dependency graph để bảo đảm processor không xuất hiện ngoài ý muốn.
10. Khóa version, xác minh artifact và kiểm thử generated code trên JDK/toolchain mục tiêu.

## 17. Trạng thái phiên bản và cơ chế hiện hành

| Thành phần | Trạng thái |
|---|---|
| javax.annotation.processing và javax.lang.model | API ổn định trong module java.compiler |
| javac --processor-path và --processor-module-path | Tùy chọn ổn định trong JDK 27 |
| JDK 23+ processor discovery | Phải bật annotation processing tường minh; không dựa vào auto-discovery mặc định cũ |
| Maven Compiler Plugin 3.x | Dùng annotationProcessorPaths và annotationProcessors; ví dụ ở đây dùng 3.16.0 |
| Maven Compiler Plugin 4.x | Dùng dependency type processor, classpath-processor, modular-processor; tài liệu hiện hành vẫn ở nhánh beta |
| Gradle Java Plugin 9.9.3 | Dùng annotationProcessor, testAnnotationProcessor và annotationProcessorPath dạng classpath |
| Preview/incubator API | Không cần cho các cơ chế dependency trong bài |

Không dùng cách khai báo processor tự động trên compile classpath như một cấu hình build hiện đại. Hãy dùng cấu hình processor riêng của build tool và kiểm tra đúng tài liệu theo version plugin đang cài.

## 18. Tài liệu tham khảo

1. [Oracle JDK 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — phân biệt compilation environment và processor runtime, classpath, processor path và processor module path.
2. [Oracle JDK 23 Release Notes — Annotation processing disabled by default](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — thay đổi mặc định JDK 23, JDK-8321314.
3. [Apache Maven Compiler Plugin 3.16.0 — compile goal](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.16.0/compile-mojo.html) — annotationProcessorPaths, annotationProcessors và processor path dependencies.
4. [Apache Maven Compiler Plugin 4.x — Annotation processors](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html) — dependency type processor, classpath-processor, modular-processor.
5. [Gradle 9.9.3 — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — dependency configurations cho compile, runtime và annotation processor.
6. [Gradle 9.9.3 — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html) — api, implementation, compileOnly, compileOnlyApi và cách khai báo annotation processor.
7. [Gradle 9.9.3 — CompileOptions](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.CompileOptions.html) — annotationProcessorPath và compilerArgumentProviders.
8. [Java SE 27 — Processor API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Processor.html) — hợp đồng processor và vòng đời xử lý.
9. [Java SE 27 — RetentionPolicy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/annotation/RetentionPolicy.html) — SOURCE, CLASS và RUNTIME retention.
