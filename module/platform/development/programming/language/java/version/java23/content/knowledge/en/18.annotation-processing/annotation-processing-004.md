# Vai trò -processor, --processor-path và --processor-module-path

Annotation processor là chương trình chạy trong lúc biên dịch để đọc annotation và mô hình kiểu của source code, sau đó kiểm tra hoặc sinh thêm source/class file. Từ JDK 23, javac không còn tự động quét classpath và chạy mọi processor tìm thấy khi người dùng không cấu hình annotation processing. Thay đổi này giúp tránh việc một dependency vô tình đưa mã thực thi vào quá trình build.

Khi cấu hình processor, cần phân biệt ba việc: **chọn processor nào chạy**, **đặt processor và dependency của nó ở đâu**, và **đặt thư viện mà source code cần ở đâu**. Ba câu hỏi này tương ứng với các tùy chọn -processor, --processor-path, --processor-module-path và các classpath/module path dùng cho source.

Các API annotation processing trong javax.annotation.processing và javax.lang.model là API ổn định của module java.compiler. Bài này dùng hành vi javac JDK 27 và các cấu hình Maven/Gradle hiện hành; không cần preview hoặc incubator feature.

## 1. Annotation processor làm gì?

Processor nhận thông tin về source code qua ProcessingEnvironment, RoundEnvironment và các model trong javax.lang.model. Nó có thể:

- Kiểm tra annotation và cấu trúc khai báo.
- Báo lỗi hoặc cảnh báo tại vị trí source cụ thể.
- Sinh thêm source file để javac biên dịch cùng lượt build.
- Sinh resource hoặc metadata phục vụ framework và công cụ build.

Ví dụ, một processor có thể đọc annotation @GenerateBuilder trên class Customer rồi sinh CustomerBuilder.java. Source được sinh có thể tham chiếu các kiểu trong project nên vẫn cần compile classpath hoặc module path của ứng dụng.

### Vòng xử lý (processing rounds)

Annotation processing diễn ra theo nhiều round:

1. javac đọc các source ban đầu và xác định annotation xuất hiện.
2. Processor được khởi tạo và nhận ProcessingEnvironment.
3. javac gọi process(...) cho các annotation processor phù hợp.
4. Nếu processor sinh source mới, javac đưa source đó vào round tiếp theo.
5. Các processor đã được gọi có thể tiếp tục nhận những round sau, kể cả round cuối không còn annotation mới.
6. Khi không còn source mới, processor nhận round cuối với processingOver() bằng true.
7. Với chế độ -proc:full, javac biên dịch source ban đầu cùng source được sinh.

Một processor thường kế thừa AbstractProcessor và khai báo annotation hỗ trợ bằng @SupportedAnnotationTypes. Processor cần public no-argument constructor để compiler tạo instance theo giao thức chuẩn.

## 2. Vì sao JDK 23 yêu cầu bật annotation processing tường minh?

Trước JDK 23, javac có thể tự quét classpath để tìm service provider của javax.annotation.processing.Processor và chạy các processor được tìm thấy ngay cả khi lệnh biên dịch không có tùy chọn annotation processing.

Từ JDK 23, annotation processing chỉ chạy khi có cấu hình tường minh, chẳng hạn:

- -processor để chỉ định class processor.
- --processor-path để chỉ định nơi tìm processor trên classpath.
- --processor-module-path để chỉ định nơi tìm processor dạng module.
- -proc:full hoặc -proc:only để bật processing rõ ràng.

Nếu không có các tùy chọn cấu hình này, javac mặc định biên dịch mà không chạy annotation processor. Đây là thay đổi bảo mật được ghi trong JDK-8321314 và JDK 23 Release Notes.

| Chính sách | Hành vi |
|---|---|
| -proc:none | Chỉ biên dịch, không chạy processor |
| -proc:only | Chạy annotation processing, không biên dịch source sau processing |
| -proc:full | Chạy annotation processing và biên dịch source |
| Không có tùy chọn processing | JDK 23+ không tự động quét và chạy processor |

Không dựa vào hành vi tự động quét classpath của JDK 22 trở về trước. Các build cần annotation processing phải khai báo processor hoặc đường dẫn processor rõ ràng.

### Vì sao thay đổi này quan trọng?

Annotation processor là mã Java được thực thi trong tiến trình biên dịch. Nếu một thư viện thông thường trên compile classpath chứa processor, việc tự động quét và chạy tất cả processor có thể khiến mã ngoài dự kiến thực thi trên máy build hoặc CI.

Vì vậy, hãy:

- Chỉ khai báo processor thực sự cần dùng.
- Đặt processor trên processor path riêng.
- Khóa version và kiểm tra nguồn gốc dependency processor.
- Không bật -proc:full trên toàn bộ classpath nếu không kiểm soát các processor được phát hiện.

## 3. Phân biệt classpath biên dịch và processor path

javac xử lý source trong một compilation environment, còn annotation processor được nạp và chạy trong runtime environment của compiler. Hai môi trường có liên quan nhưng không phải một classpath duy nhất.

| Tùy chọn | Dùng cho | Nội dung thường đặt ở đó |
|---|---|---|
| --class-path / -classpath / -cp | Resolve kiểu mà source và generated source tham chiếu | Annotation API, thư viện ứng dụng, dependency compile |
| --module-path / -p | Resolve các module mà source module yêu cầu | Module ứng dụng và module thư viện |
| --processor-path / -processorpath | Nạp processor dạng classpath | Processor JAR và các thư viện runtime của processor |
| --processor-module-path | Nạp processor dạng named module | Processor module và các module dependency của nó |
| -processor | Chọn chính xác class processor cần chạy | Tên đầy đủ của một hoặc nhiều processor |

**Compile classpath không phải processor path.** Đưa processor JAR vào --class-path chỉ làm JAR đó sẵn có khi javac resolve kiểu source. Nó không phải cách cấu hình rõ ràng để chạy processor trên JDK 23+.

Ngược lại, đặt processor JAR trên --processor-path không tự động làm annotation type trong JAR đó khả dụng cho source code. Nếu source khai báo hoặc tham chiếu annotation, annotation type phải có mặt trên compile classpath hoặc module path phù hợp.

Processor path cũng cần chứa các dependency mà implementation của processor cần khi chạy. Ví dụ, nếu processor dùng thư viện template engine, thư viện đó phải được đưa cùng processor lên processor path.

### Một ví dụ phân tách

Giả sử project có:

    lib/
      domain-annotations.jar
      domain-api.jar
    tools/
      entity-processor.jar
      template-engine.jar

- domain-annotations.jar chứa @GenerateEntity được source sử dụng, nên nằm trên compile classpath.
- domain-api.jar chứa kiểu ứng dụng mà source tham chiếu, nên nằm trên compile classpath.
- entity-processor.jar chứa GenerateEntityProcessor, nên nằm trên processor path.
- template-engine.jar là dependency lúc chạy của processor, nên cũng nằm trên processor path.

Không cần đưa processor JAR vào runtime classpath của ứng dụng chỉ vì nó được dùng lúc biên dịch. Processor thường không được đóng gói cùng ứng dụng.

## 4. Vai trò của -processor

Tùy chọn -processor nhận một hoặc nhiều tên class đầy đủ (fully qualified class name) của annotation processor:

    javac -processor com.example.EntityProcessor source.java

Có thể chỉ định nhiều processor, phân cách bằng dấu phẩy:

    javac -processor com.example.EntityProcessor,com.example.DtoProcessor source.java

Khi dùng -processor, javac bỏ qua quy trình discovery mặc định và chạy danh sách processor đã chỉ định. Điều này giúp build xác định rõ processor nào được phép thực thi.

Tùy chọn này chỉ chọn processor; nó không cung cấp dependency runtime cho processor. Nếu processor không nằm trên classpath mặc định, hãy kết hợp --processor-path hoặc --processor-module-path phù hợp.

Ví dụ chọn processor từ một processor path riêng:

    javac --release 27 ^
      --class-path "lib/domain-annotations.jar;lib/domain-api.jar" ^
      --processor-path "tools/entity-processor.jar;tools/template-engine.jar" ^
      -processor com.example.EntityProcessor ^
      -s build/generated-sources ^
      -d build/classes ^
      src/main/java/com/example/Customer.java

Ví dụ trên dùng ký tự nối dòng ^ của Windows cmd.exe và dấu phân cách path là dấu chấm phẩy. Trong PowerShell, có thể chạy lệnh trên một dòng hoặc dùng ký tự nối dòng riêng của PowerShell. Trên Linux hoặc macOS, dùng dấu hai chấm và có thể viết thành:

    javac --release 27 \
      --class-path "lib/domain-annotations.jar:lib/domain-api.jar" \
      --processor-path "tools/entity-processor.jar:tools/template-engine.jar" \
      -processor com.example.EntityProcessor \
      -s build/generated-sources \
      -d build/classes \
      src/main/java/com/example/Customer.java

Trong lệnh này:

- --release 27 chọn API và cú pháp Java mục tiêu cho source.
- --class-path cung cấp annotation type và thư viện mà source tham chiếu.
- --processor-path cung cấp processor cùng dependency runtime của nó.
- -processor chọn đúng EntityProcessor, không chạy các processor khác tìm thấy.
- -s chỉ định thư mục chứa source được sinh.
- -d chỉ định thư mục class file đầu ra.

Nếu processor được đóng gói đúng chuẩn service provider và muốn discovery tất cả processor được cho phép trên processor path, có thể bỏ -processor. Khi đó javac tìm file service descriptor trong các JAR trên processor path.

## 5. Vai trò của --processor-path

--processor-path chỉ định classpath dùng để tìm và nạp annotation processor không được đóng gói dưới dạng module. Tên ngắn tương thích là -processorpath; trong cấu hình mới nên ưu tiên dạng dài --processor-path.

Nếu không chỉ định processor path, javac dùng user classpath làm nơi tìm processor khi annotation processing đã được bật. Đây là fallback tương thích, không phải cấu hình tốt cho build hiện đại vì processor có thể bị phát hiện từ dependency ứng dụng.

Processor dạng classpath thường được phát hiện thông qua service provider file:

    META-INF/services/javax.annotation.processing.Processor

Nội dung file là tên đầy đủ của các processor, mỗi dòng một tên:

    com.example.EntityProcessor
    com.example.DtoProcessor

JAR processor cần chứa file này để service discovery tìm thấy processor khi không dùng -processor. Nếu dùng -processor để chỉ định class trực tiếp, file service descriptor không cần thiết cho việc chọn processor đó.

### Khi nào dùng processor path?

Dùng --processor-path khi:

- Processor là thư viện JAR thông thường, không phải named module.
- Processor hoặc dependency của nó không thuộc Java module.
- Muốn tách code thực thi lúc compile khỏi thư viện mà source ứng dụng cần.
- Muốn giới hạn tập processor được discovery bằng một đường dẫn riêng.

Không đưa toàn bộ compile classpath vào processor path chỉ để làm cho processor nhìn thấy annotation. Source annotation được phân tích qua compiler model; dependency mà implementation processor trực tiếp cần thì mới phải được đặt trên processor path.

## 6. Vai trò của --processor-module-path

--processor-module-path chỉ định module path dành riêng cho annotation processor được đóng gói thành Java module. Đây là đường dẫn cho processor và các module dependency của processor; nó không thay thế --module-path dùng để resolve module của source ứng dụng.

Một processor module cần khai báo service provider trong module-info.java. Ví dụ:

    module com.example.entity.processor {
        requires java.compiler;

        provides javax.annotation.processing.Processor
            with com.example.entity.processor.EntityProcessor;
    }

Class EntityProcessor triển khai javax.annotation.processing.Processor hoặc kế thừa AbstractProcessor và có public no-argument constructor. Với service provider được khai báo bằng provides, package triển khai không cần export chỉ để ServiceLoader phát hiện processor.

Giả sử source ứng dụng là named module và processor cũng là named module:

    javac --release 27 ^
      --module-path "lib/application-modules" ^
      --processor-module-path "tools/processor-modules" ^
      -proc:full ^
      -s build/generated-sources ^
      -d build/classes ^
      --module-source-path src/modules ^
      -m com.example.application

Trên Linux/macOS, thay dấu phân cách trong từng path list bằng dấu hai chấm.

| Đường dẫn | Thành phần |
|---|---|
| --module-path | Module mà source ứng dụng yêu cầu, ví dụ module annotation API |
| --processor-module-path | Module chứa processor và module dependency của processor |
| --module-source-path | Cấu trúc thư mục source của các module đang biên dịch |

Nếu processor module phụ thuộc vào một module annotation riêng, module đó phải được resolve theo yêu cầu của processor. Nếu source ứng dụng cũng dùng annotation type đó, module annotation vẫn phải được khai báo trong module path của compilation environment.

### Chọn processor path hay processor module path?

| Đặc điểm | --processor-path | --processor-module-path |
|---|---|---|
| Kiểu đóng gói | JAR/classpath thông thường | Named module hoặc module được resolve trên module path |
| Cơ chế discovery phổ biến | META-INF/services/javax.annotation.processing.Processor | provides ... with ... trong module-info.java |
| Dependency processor | Cùng processor classpath | Các module được resolve trên processor module path |
| Cấu hình javac | Phù hợp processor chưa modular hóa | Phù hợp processor đã có module descriptor |

Không dùng --module-path của ứng dụng thay cho --processor-module-path. Hai option có mục đích khác nhau dù cùng dùng cơ chế module.

## 7. Chọn chế độ xử lý bằng -proc

Các chế độ -proc kiểm soát việc javac có chạy processor và có biên dịch source sau processing hay không.

| Tùy chọn | Hành vi | Trường hợp sử dụng |
|---|---|---|
| -proc:none | Tắt annotation processing | Build không cần processor hoặc cần loại bỏ processor discovery |
| -proc:only | Chỉ chạy processor, không biên dịch source | Pipeline code generation riêng, sau đó có bước compile khác |
| -proc:full | Chạy processor rồi biên dịch source | Muốn yêu cầu rõ ràng cả processing và compilation |

Khi đã chỉ định -processor, --processor-path hoặc --processor-module-path, javac đã nhận được cấu hình annotation processing tường minh. -proc:full có thể được dùng để làm ý định processing và compilation dễ nhận biết trong script, nhưng không nên thay thế việc chỉ rõ processor nào được phép chạy.

Không nên dùng -proc:full một mình trên classpath rộng nếu build có nhiều dependency không kiểm soát. Trong trường hợp đó javac có thể discovery và chạy các processor được đăng ký trên classpath. Ưu tiên processor path riêng và danh sách processor tường minh.

## 8. Cấu hình Maven hiện hành

### Maven 3 với Maven Compiler Plugin 3.x

Với Maven 3 và Compiler Plugin 3.x, dùng annotationProcessorPaths để khai báo classpath processor và annotationProcessors để giới hạn class processor được chạy. Ví dụ dưới đây dùng Compiler Plugin 3.16.0:

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>domain-annotations</artifactId>
            <version>1.0.0</version>
            <scope>provided</scope>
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
                            com.example.processor.EntityProcessor
                        </annotationProcessor>
                    </annotationProcessors>
                    <annotationProcessorPaths>
                        <path>
                            <groupId>com.example</groupId>
                            <artifactId>entity-processor</artifactId>
                            <version>1.0.0</version>
                        </path>
                    </annotationProcessorPaths>
                </configuration>
            </plugin>
        </plugins>
    </build>

Ở đây:

- domain-annotations nằm ở compile dependency vì source cần dùng annotation.
- entity-processor nằm trong annotationProcessorPaths để javac nạp processor cùng dependency runtime.
- annotationProcessors tạo danh sách tên class processor và truyền lựa chọn tương ứng cho javac.
- release 27 xác định Java API/source target, độc lập với version của processor.

Nếu processor JAR chứa cả annotation type và processor implementation, có thể cần khai báo artifact đó ở cả dependency compile (thường scope provided) và annotationProcessorPaths. Không giả định processor path tự làm annotation type sẵn có cho source compilation.

### Maven 4 với Maven Compiler Plugin 4.x

Maven Compiler Plugin 4.x đang có nhánh beta trong tài liệu hiện hành. Plugin 4.x giới thiệu dependency type riêng để phân biệt processor classpath và processor module path:

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>entity-processor</artifactId>
            <version>1.0.0</version>
            <type>classpath-processor</type>
        </dependency>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>domain-annotations</artifactId>
            <version>1.0.0</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>

Nếu processor được đóng gói thành module, thay type bằng:

    <type>modular-processor</type>

Maven 4 cũng có type processor để plugin tự suy đoán vị trí classpath hay module path. Tài liệu Maven lưu ý phép suy đoán này không được bảo đảm luôn đúng. Khi biết rõ cách đóng gói, hãy dùng classpath-processor hoặc modular-processor để chỉ định chính xác.

Trong Maven Compiler Plugin 4.x, annotationProcessorPaths đã deprecated và được thay bằng dependency type processor. Với Maven 3 và Compiler Plugin 3.x, annotationProcessorPaths vẫn là cấu hình được hỗ trợ. Không trộn cấu hình dành cho hai major plugin version mà không kiểm tra tài liệu tương ứng.

## 9. Cấu hình Gradle hiện hành

Gradle Java Plugin cung cấp configuration annotationProcessor để khai báo processor cho source set chính. Với test source set, dùng testAnnotationProcessor.

Ví dụ Kotlin DSL:

    plugins {
        java
    }

    dependencies {
        // Annotation type mà source code tham chiếu
        compileOnly("com.example:domain-annotations:1.0.0")

        // Processor được chạy khi compile source
        annotationProcessor("com.example:entity-processor:1.0.0")

        // Processor riêng cho test source, nếu có
        testAnnotationProcessor("com.example:test-processor:1.0.0")
    }

    tasks.withType<JavaCompile>().configureEach {
        options.release.set(27)
        options.compilerArgs.add("-Aentity.mode=strict")
    }

Ví dụ Groovy DSL:

    plugins {
        id 'java'
    }

    dependencies {
        compileOnly 'com.example:domain-annotations:1.0.0'
        annotationProcessor 'com.example:entity-processor:1.0.0'
        testAnnotationProcessor 'com.example:test-processor:1.0.0'
    }

    tasks.withType(JavaCompile).configureEach {
        options.release = 27
        options.compilerArgs.add('-Aentity.mode=strict')
    }

Gradle ánh xạ annotationProcessor vào annotation processor path của JavaCompile; compileClasspath vẫn là đường dẫn riêng cho source. Nếu một artifact chứa cả annotation API và processor, khai báo artifact đó ở cả compileOnly và annotationProcessor khi source cần tham chiếu annotation.

Gradle Java Plugin hiện tài liệu hóa annotationProcessorPath là classpath để nạp và discovery processor. Không nhầm nó với processor module path. Nếu project cần processor dạng named module, javac vẫn có --processor-module-path; cần cấu hình JavaCompile riêng bằng compilerArgumentProvider hoặc task phù hợp, đồng thời khai báo module processor như input của task để dependency tracking và build cache chính xác. Với cấu hình thông thường, classpath processor qua annotationProcessor là cách trực tiếp và được Gradle hỗ trợ sẵn.

Nếu project có module-info.java và dùng processor dạng classpath (ví dụ một processor chưa hỗ trợ chạy như named module), kiểm tra cách Gradle suy luận module path. Tài liệu Java Library Plugin lưu ý một số processor cần compile classpath thay vì module path; trong trường hợp đó có thể đặt java.modularity.inferModulePath = false cho project hoặc compile task liên quan. Chỉ tắt suy luận khi processor yêu cầu, vì cấu hình này cũng ảnh hưởng cách Gradle đặt dependency của source trên classpath/module path.

## 10. Cấu hình tùy chọn processor

Processor có thể nhận tham số riêng qua -Akey=value. javac không diễn giải các option này mà chuyển chúng tới processor.

Ví dụ:

    javac --processor-path tools/entity-processor.jar ^
      -processor com.example.EntityProcessor ^
      -Aentity.package=com.example.generated ^
      -Aentity.nullability=nonnull ^
      -proc:full ^
      src/main/java/com/example/Customer.java

Lệnh nhiều dòng này dùng ký tự nối dòng ^ của Windows cmd.exe; với PowerShell, chạy trên một dòng hoặc dùng ký tự nối dòng của PowerShell.

Trong processor, có thể đọc option bằng:

    processingEnv.getOptions().get("entity.package");

Processor cần khai báo option được hỗ trợ qua @SupportedOptions hoặc getSupportedOptions(). Tên option không nên trùng với option của javac hoặc processor khác trong cùng build.

## 11. Kiểm tra processor nào thực sự được chạy

Khi cấu hình không hoạt động như mong muốn, dùng các tùy chọn chẩn đoán của javac:

    javac -XprintProcessorInfo -XprintRounds ...

- -XprintProcessorInfo in thông tin processor được gọi và annotation mà nó xử lý.
- -XprintRounds in thông tin các processing round.
- -Xlint:processing cảnh báo một số vấn đề trong quá trình annotation processing.

Kiểm tra thêm:

- Processor JAR có META-INF/services/javax.annotation.processing.Processor nếu dùng classpath discovery.
- Tên class trong -processor có đúng fully qualified name và class thực sự nằm trên processor path.
- Dependency runtime của processor có đầy đủ trên processor path.
- Annotation type mà source sử dụng có mặt trên compile classpath hoặc module path.
- Processor có hỗ trợ source version và annotation type của project không.
- Source được sinh có nằm trong thư mục output được build tool quản lý không.

Nếu processor sinh file nhưng source đó không được compile, kiểm tra chế độ -proc:only, thư mục -s, module đích và cấu hình compile tiếp theo. -proc:only cố ý không thực hiện compilation sau processing.

## 12. Các lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| JDK 23+ không sinh code dù JAR processor nằm trong dependencies | Chỉ có compile classpath, không có cấu hình annotation processing tường minh | Khai báo processor path hoặc processor name |
| No processor claimed / processor không được gọi | Service descriptor thiếu, tên processor sai hoặc annotation không nằm trong supported types | Kiểm tra META-INF/services, -processor và annotation được hỗ trợ |
| ClassNotFoundException khi khởi tạo processor | Thiếu dependency runtime trên processor path | Thêm dependency của processor vào đúng processor path |
| Source không tìm thấy annotation type | Annotation API chỉ có trên processor path | Thêm annotation API vào compile classpath/module path |
| Processor chạy ngoài dự kiến | Dùng -proc:full với classpath rộng hoặc fallback discovery | Dùng processor path riêng và -processor để chọn danh sách |
| Processor module không được phát hiện | Dùng --module-path thay vì --processor-module-path hoặc thiếu provides trong module-info | Đưa processor lên processor module path và khai báo service provider |
| Build tool hoạt động khác javac trực tiếp | Plugin chưa truyền đúng processor path hoặc danh sách processor | Xem compiler arguments và cấu hình Maven/Gradle |
| Processor chạy nhưng source sinh ra không compile | Dùng -proc:only hoặc generated source/module output sai | Dùng -proc:full hoặc cấu hình compile phase tiếp theo |

## 13. An toàn và khả năng tái lập của build

Annotation processor thực thi mã Java trong quá trình build. Quyền của nó có thể tương đương tiến trình build, bao gồm đọc file trong workspace, truy cập biến môi trường và tùy môi trường CI có thể truy cập network hoặc credential.

Để build an toàn và tái lập:

1. Khai báo processor tường minh thay vì chạy mọi processor tìm thấy.
2. Tách processor khỏi compile classpath bằng processor path riêng.
3. Pin version và kiểm tra dependency tree của processor.
4. Hạn chế repository và nguồn artifact được phép tải.
5. Tránh dùng processor không rõ nguồn gốc trong build CI có secrets.
6. Ghi lại processor options và JDK/toolchain được dùng để tạo output.
7. Không để processor phụ thuộc vào thứ tự file hoặc trạng thái ngoài build nếu muốn incremental build ổn định.

Tách processor path cũng giúp build tool nhận biết processor riêng và áp dụng cơ chế compile avoidance/incremental compilation tốt hơn.

## 14. Quy trình cấu hình đề xuất

1. Xác định annotation type mà source cần dùng và đặt chúng trên compile classpath hoặc module path.
2. Xác định processor là classpath JAR hay named module.
3. Đặt processor và các dependency runtime của nó trên --processor-path hoặc --processor-module-path tương ứng.
4. Dùng -processor để chọn danh sách class processor khi muốn giới hạn chính xác.
5. Chọn -proc:full nếu cần processing và compilation, hoặc -proc:only nếu chỉ muốn sinh source ở bước riêng.
6. Dùng -s để quản lý generated source và -d cho class output.
7. Cấu hình Maven annotationProcessorPaths/annotationProcessors hoặc Gradle annotationProcessor.
8. Chạy với -XprintProcessorInfo và -XprintRounds khi cần chẩn đoán.
9. Kiểm tra generated source và compile output trên JDK mục tiêu.
10. Pin version và rà soát processor dependency như một phần của chuỗi cung ứng build.

## 15. Tóm tắt lựa chọn

| Mục tiêu | Cấu hình |
|---|---|
| Chạy đúng một class processor | -processor com.example.MyProcessor |
| Nạp processor JAR thông thường | --processor-path path |
| Nạp processor dạng named module | --processor-module-path path |
| Chạy processing và compile source | -proc:full |
| Chỉ sinh source/resource bằng processor | -proc:only |
| Tắt processor hoàn toàn | -proc:none |
| Khai báo processor cho Maven 3 | annotationProcessorPaths và annotationProcessors |
| Khai báo processor cho Maven 4 Compiler Plugin 4.x | dependency type classpath-processor hoặc modular-processor |
| Khai báo processor cho Gradle Java Plugin | annotationProcessor hoặc testAnnotationProcessor |

## 16. Trạng thái phiên bản và tính tương thích

- Annotation Processing API trong javax.annotation.processing và javax.lang.model là API ổn định thuộc module java.compiler.
- JDK 23 thay đổi mặc định của javac: không tự động discovery và chạy processor nếu không có cấu hình tường minh.
- JDK 27 hỗ trợ -processor, --processor-path, --processor-module-path, -proc:none, -proc:only và -proc:full.
- --processor-path có alias -processorpath; dạng dài được ưu tiên trong cấu hình mới.
- Maven Compiler Plugin 3.x hỗ trợ annotationProcessorPaths và annotationProcessors; tài liệu hiện hành của nhánh 3.x là 3.16.0.
- Maven Compiler Plugin 4.x dùng dependency type processor, classpath-processor và modular-processor; tài liệu hiện hành vẫn gắn nhãn beta.
- Gradle Java Plugin 9.9.3 cung cấp annotationProcessorPath dạng classpath cùng các configuration annotationProcessor và testAnnotationProcessor.

Không cần preview flag hoặc incubator module cho các cấu hình annotation processing này. Hãy kiểm tra tài liệu của đúng compiler plugin và Gradle version đang dùng vì cách biểu diễn dependency processor trong build tool có thể khác nhau.

## 17. Tài liệu tham khảo

1. [Oracle JDK 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — -processor, --processor-path, --processor-module-path, -proc và annotation processing rounds.
2. [Oracle JDK 23 Release Notes — Annotation processing in javac disabled by default](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — thay đổi mặc định từ JDK 23 (JDK-8321314).
3. [Oracle Java SE 27 — Processor API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/Processor.html) — vòng đời processor, init, process và service-style discovery.
4. [Oracle Java SE 27 — AbstractProcessor](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/AbstractProcessor.html) — lớp cơ sở cho processor implementation.
5. [Oracle Java SE 27 — ProcessingEnvironment](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/annotation/processing/ProcessingEnvironment.html) — filer, messager, options và model utilities.
6. [Apache Maven Compiler Plugin 3.16.0 — compile goal](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html) — annotationProcessorPaths và annotationProcessors.
7. [Apache Maven Compiler Plugin 4.x — Annotation processors](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/annotation-processor.html) — processor dependency types và lựa chọn classpath/module path.
8. [Gradle 9.9.3 — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — các dependency configuration cho compileClasspath và annotationProcessor.
9. [Gradle 9.9.3 — CompileOptions](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.CompileOptions.html) — annotationProcessorPath và compilerArgs.
